import os, tomllib

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pytest
from routine.app import App, pg
from routine.world import World
from routine.session import digest
from routine.storage import snapshot, restore, Store
from routine.content import validate, PATH, FIRST, T
from routine.campaign import mitigate, efficiency_factor
from routine.encounters import spawn, defeat


def start(mode="lab03"):
    w = World(123, mode, expansion=False)
    assert w.command("place", "eat", (-1, 0)) == "OK"
    assert w.command("insert", 1, 2) == "OK"
    return w, w.nodes[2]


@pytest.mark.parametrize("count,expected", [(0, 1), (1, 0.93), (2, 0.8649)])
def test_stack(count, expected):
    w, n = start()
    for i in range(count):
        spawn(w, "sadness", 0, (0, 1))
    w.refresh()
    before = n.cost, n.hp, n.inp, n.out
    assert n.eff == pytest.approx(0.8**count)
    assert w.command("equip", 2, "ordinary_plate") == "OK"
    for _ in range(5):
        w.refresh()
    assert n.eff == pytest.approx(expected)
    assert before == (n.cost, n.hp, n.inp, n.out)
    assert mitigate(w, n, 1.25) == 1.25
    assert mitigate(w, n, 0.5) == pytest.approx(0.825)
    assert efficiency_factor(w, n, 1) == pytest.approx(0.9615)
    assert w.command("detach", 2) == "OK"
    assert n.eff == w.income == 0


def test_real_shower_read():
    w, n = start()
    w.command("equip", 2, "ordinary_plate")
    for i, k in enumerate(("shower", "read"), 3):
        assert w.command("place", k, (i - 2, 0)) == "OK"
        assert w.command("insert", i - 1, i) == "OK"
        w.data[i].update(previous=1, selected="eat", until=10)
    spawn(w, "sadness", 0, (0, 2))
    w.refresh()
    assert n.eff == pytest.approx(0.9615 * (1 + T.read_gain))


def test_chapter_temporary():
    w, n = start(FIRST)
    w.command("equip", 2, "ordinary_plate")
    e = spawn(w, "disappointment", 0, (0, 1))
    defeat(w, e, 0, 2)
    w.refresh()
    assert w.food == pytest.approx(0.93 * (0.70 + 0.30 * T.plate))
    assert w.income == pytest.approx(2 * 0.93 * (0.65 + 0.35 * T.plate))
    assert w.effects == [(2, T.debuff_duration)]
    z = restore(snapshot(w), w.c)
    assert z.nodes[2].eff == pytest.approx(0.93)
    for _ in range(21):
        z.step()
    assert z.command("unequip", 2, "") == "OK"
    assert z.nodes[2].eff == pytest.approx(0.8)
    for _ in range(41):
        z.step()
    assert z.nodes[2].eff == pytest.approx(1)


@pytest.mark.parametrize("value", [0, 1, -1, 1.1, float("nan"), float("inf")])
def test_boundary(value):
    data = tomllib.loads(PATH.read_text("utf8"))
    data["tuning"]["plate"] = value
    if value in (0, 1):
        validate(data)
    else:
        with pytest.raises(ValueError):
            validate(data)


def test_committed(tmp_path):
    s = Store(tmp_path)
    w, n = start(FIRST)
    w.victory = True
    assert set(s.sync(w, "run")) == {"meditate", "ordinary_plate", "mirror"}
    assert s.sync(w, "run") == ()
    assert Store(tmp_path).sync(w, "run") == ()


@pytest.mark.parametrize("count", range(4))
def test_offers(count, tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    a = App(hidden=True)
    a.start("routine", 123)
    w = a.w
    if count == 0:
        a.frame(0.1)
        assert not a.page and w.tick
    else:
        w.offer = ("read", "calendar", "play")[:count]
        w.offer_id = 3
        w.phase = "reward"
        a.frame(0)
        before = digest(w)
        for size in [(1000, 680), (1280, 800), (1920, 1080)]:
            a.screen = pg.display.set_mode(size)
            a.layout()
            a.frame(0.1)
            assert [k[6:] for k, r in a.buttons if k.startswith("award/")] == list(
                w.offer
            )
            assert all(a.screen.get_rect().contains(r) for k, r in a.buttons)
        a.event(pg.event.Event(pg.KEYDOWN, key=pg.K_1))
        assert not a.tool and digest(w) == before
        a.reward_id = 2
        a.action("award/read")
        assert a.reward_error and digest(w) == before
        a.reward_id = 3
        profile = a.store.profile.copy()
        a.event(pg.event.Event(pg.KEYDOWN, key=pg.K_TAB))
        a.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN))
        a.action("award/read")
        assert "read" in w.granted and not w.offer and a.store.profile == profile
    a.s.close()
    pg.quit()
