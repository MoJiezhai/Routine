import os

os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"
from routine.app import App, pg
from routine import storage, archive
from routine.content import FIRST
from routine.world import World
import pytest

M = "meditate"
R = {M, "ordinary_plate", "mirror"}


def victory():
    w = World(123, FIRST)
    for i, (k, p) in enumerate(
        zip(("eat", M, "exercise"), ((-1, 0), (0, 1), (1, 0))), 2
    ):
        assert w.command("place", k, p) == "OK"
        assert w.command("insert", i - 1, i) == "OK"
        if i == 2:
            assert w.command("equip", 2, "ordinary_plate") == "OK"
    for _ in range(900):
        w.step()
    assert w.victory
    return w


def test_old_run(tmp_path):
    s = storage.Store(tmp_path)
    w = World(123, "routine")
    for _ in range(300):
        w.step()
    assert w.offer and M not in w.offer
    s.save(1, w, "old")
    win = victory()
    assert R <= set(s.sync(win, "new"))
    s = storage.Store(tmp_path)
    assert R <= set(s.profile["unlocked"])
    assert s.sync(win, "new") == ()
    z, _ = s.load(1, w.c)
    assert (z.offer, z.offer_id, z.granted, z.rng["offer"].getstate()) == (
        w.offer,
        w.offer_id,
        w.granted,
        w.rng["offer"].getstate(),
    )
    assert M not in z.granted
    assert M in z.unlocked
    assert z.command("choose", z.offer_id, z.offer[0]) == "OK"
    for _ in range(300):
        z.step()
    assert M in z.offer
    assert M not in z.granted


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    a = App(hidden=True)
    yield a
    if a.s:
        a.s.close()
    pg.quit()


def test_failed_commit(app, monkeypatch):
    a = app
    a.start(FIRST, 123, restored=victory())
    with monkeypatch.context() as m:

        def fail(*args):
            raise OSError

        m.setattr(storage, "write", fail)
        a.frame(0)
        assert not a.unlocks and M not in a.store.profile["unlocked"]
        a.action("no")
        assert a.s and a.w.victory
    a.action("yes")
    a.frame(0)
    assert R <= set(a.unlocks)
    assert R <= set(storage.Store().profile["unlocked"])


def test_real_choice(app):
    a = app
    a.store.sync(victory(), "win")
    a.store = storage.Store()
    a.prefs.replace(0, M, archive.eligible(a))
    for seed in range(20):
        a.start("routine", seed)
        assert a.w.command("place", M, (1, 0)) == "RUN_NOT_GRANTED"
        for _ in range(300):
            a.w.step()
        if M in a.w.offer:
            break
    a.frame(0)

    def click(k):
        a.event(
            pg.event.Event(pg.MOUSEBUTTONDOWN, pos=dict(a.buttons)[k].center, button=1)
        )
        a.frame(0)

    click("award/" + M)
    assert M in a.w.granted
    a.store.save(1, a.w, a.run_id)
    z, run = a.store.load(1, a.cfg)
    assert z.granted == a.w.granted
    a.start("routine", seed, z, run)
    a.frame(0)
    click("build")
    click("pick/" + M)
    assert a.tool == M
    a.cancel()
    a.event(pg.event.Event(pg.KEYDOWN, key=pg.K_1))
    assert a.tool == M
    a.press(a.xy((1, 0)))
    assert a.w.nodes[a.w.serial].kind == M

