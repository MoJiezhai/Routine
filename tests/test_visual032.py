import os, json

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pytest
from routine.app import App, pg
from routine import archive as ui
from routine.preferences import Preferences, TOOLS
from routine.content import ACTIONS, EMOTIONS, GEAR, FIRST, T
from routine.rendering import shapes, tide
from routine.rendering.scene import capture
from routine.encounters import spawn
from routine.session import digest


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    a = App(hidden=True)
    a.frame(0)
    yield a
    if a.s:
        a.s.close()
        a.audio.backend.stop()
    pg.quit()


def click(a, key):
    a.event(
        pg.event.Event(pg.MOUSEBUTTONDOWN, pos=dict(a.buttons)[key].center, button=1)
    )
    a.frame(0)


def test_complete():
    assert set(shapes.atlas.registry) == set(
        ACTIONS + GEAR + EMOTIONS + ("daily", "imagination", "broken")
    )
    assert (
        len(
            {
                pg.image.tobytes(shapes.glyph(k, 35), "RGBA")
                for k in shapes.atlas.registry
            }
        )
        == 43
    )
    with pytest.raises(KeyError):
        shapes.glyph("missing", 20)
    assert set().union(*(set(group) for _, group in ui.GROUPS)) == set(TOOLS)
    assert all(len(g) == len(set(g)) for _, g in ui.GROUPS)


@pytest.mark.parametrize("k", ACTIONS + GEAR + EMOTIONS)
def test_exterior(k):
    img = shapes.glyph(k, 27, True)
    mask = pg.mask.from_surface(shapes.glyph(k, 27), 32)
    mask.invert()
    mask = mask.connected_component((0, 0))
    mask.invert()
    actual = pg.mask.from_surface(img)
    assert actual.count() == actual.overlap_area(mask, (0, 0)) == mask.count() > 0
    assert {
        tuple(img.get_at((x, y)))
        for x in range(60)
        for y in range(60)
        if actual.get_at((x, y))
    } == {tuple(pg.Color(shapes.palette["silhouette"]))}


@pytest.mark.parametrize(
    "bad",
    [
        "{",
        "null",
        "[]",
        json.dumps(
            dict(schema_version=1, quick_slots=["eat"] * 5, inspector_mode="compact")
        ),
        json.dumps(
            dict(
                schema_version=1,
                quick_slots=[*ui.KINDS[:4], "unknown"],
                inspector_mode="compact",
            )
        ),
    ],
)
def test_invalid(tmp_path, bad):
    p = Preferences(tmp_path)
    p.path.write_text(bad)
    q = Preferences(tmp_path)
    assert q.warning and q.slots == ui.KINDS


def test_preferences(tmp_path, monkeypatch):
    p = Preferences(tmp_path)
    p.replace(0, "plan", ui.KINDS)
    p.save(mode="detail")
    q = Preferences(tmp_path)
    assert q.slots[3] == "eat" and q.slots[0] == "plan" and q.mode == "detail"
    old = q.path.read_bytes()

    def reject(*args):
        raise OSError

    monkeypatch.setattr("routine.preferences.atomic", reject)
    q.save(ui.KINDS)
    assert q.warning and q.path.read_bytes() == old
    q.path.write_text('{"schema_version":9}')
    q = Preferences(tmp_path)
    q.save(mode="detail")
    assert q.future and q.path.read_text() == '{"schema_version":9}'


@pytest.mark.parametrize("size", [(1000, 680), (1280, 800), (1920, 1080)])
def test_disclosure(app, size, monkeypatch):
    a = app
    a.screen = pg.display.set_mode(size)
    a.layout()
    assert not a.buttons
    a.frame(0)
    seen = []
    original = a.text

    def observe(t, *args, **kwargs):
        seen.append(str(t))
        original(t, *args, **kwargs)

    monkeypatch.setattr(a, "text", observe)
    click(a, "chapters")
    assert not any(s in " ".join(seen) for s in ("自我否定", "奖励", "焦虑会", "冥想"))
    assert "next" not in dict(a.buttons)
    a.chapters = (("tutorial",), (FIRST, "unregistered", FIRST))
    a.frame(0)
    click(a, "next")
    assert a.s is None and FIRST not in dict(a.buttons)
    a.action(FIRST)
    assert not a.s
    a.frame(0)
    click(a, "next")
    assert FIRST in dict(a.buttons) and not a.s
    click(a, "dismiss")
    click(a, "catalog")
    click(a, "tab/1")
    seen.clear()
    for i, k in enumerate(EMOTIONS):
        a.mouse = dict(a.buttons)[f"card/{i}"].center
        click(a, f"card/{i}")
        c = ui.card(a, i, 20, set())
        assert not c.label and not c.rows
        assert all(a.screen.get_rect().contains(r) for _, r in a.buttons)
    assert not a.store.profile["seen"]
    assert all(ui.LABEL[k] not in seen for k in EMOTIONS)
    a.store.profile["seen"] = ["anxiety"]
    assert [i for i in range(18) if ui.card(a, i, 20, ui.known(a)).label] == [1]


def test_dispatch(app):
    a = app
    a.store.profile["unlocked"].append("meditate")
    click(a, "settings")
    click(a, "assign/meditate")
    click(a, "dismiss")
    for mode, expected in [(FIRST, "meditate"), ("routine", ""), ("tutorial", "eat")]:
        a.start(mode, 123)
        a.s.pause(True)
        a.frame(0)
        old = digest(a.w)
        a.event(pg.event.Event(pg.KEYDOWN, key=pg.K_1))
        assert a.tool == expected
        a.frame(0)
        if expected:
            click(a, expected)
        assert digest(a.w) == old and a.tool == expected
        click(a, "build")
        a.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(100, 100), button=1))
        assert not a.page and not a.tool and digest(a.w) == old
        a.frame(0)
        click(a, "build")
        click(a, "pick/eat")
        assert a.tool == "eat" and not a.page and digest(a.w) == old


def test_gear_and_purity(app, monkeypatch):
    a = app
    a.store.profile["unlocked"].extend(["phone", "mirror"])
    a.start(FIRST, 123)
    a.s.pause(True)
    assert a.do("place", "eat", (-1, 0))
    a.selected = 2
    a.frame(0)
    click(a, "equipment")
    assert "gear/mirror" not in dict(a.buttons)
    click(a, "gear/ordinary_plate")
    assert capture(a.w).nodes[2].gear == "ordinary_plate"
    click(a, "equipment")
    assert not any(k.startswith("gear/") for k, r in a.buttons)
    old = digest(a.w)
    a.action("gear/ordinary_plate")
    a.action("gear/phone")
    assert digest(a.w) == old
    a.w.data[2]["cool"] = 0
    a.frame(0)
    before = a.w.energy
    click(a, "gear/phone")
    assert a.w.energy == before - T.replace and capture(a.w).nodes[2].gear == "phone"
    a.w.data[2]["cool"] = 0
    click(a, "equipment")
    click(a, "gear/")
    assert not capture(a.w).nodes[2].gear
    click(a, "detail")
    a.w.nodes[2].eff = 1.25
    assert "125.0%" in str(ui.rows(a, a.w.nodes[2], True))
    before = digest(a.w)
    profile = json.dumps(a.store.profile)
    for i in range(3):
        a.board()
        a.hud()
    assert before == digest(a.w) and profile == json.dumps(a.store.profile)
    a.start("routine", 123)
    a.w.granted.add("ordinary_plate")
    a.do("place", "eat", (1, 0))
    a.selected = 2
    a.frame(0)
    click(a, "equipment")
    assert "gear/ordinary_plate" in dict(a.buttons)


def test_enemy_hover_and_scale(app, monkeypatch):
    a = app
    a.start(FIRST, 123)
    a.s.pause(True)
    seen = []
    icons = []
    monkeypatch.setattr(a, "text", lambda s, *args, **kwargs: seen.append(s))
    monkeypatch.setattr(a, "icon", lambda k, p, r, *args: icons.append((k, r)))
    e = spawn(a.w, "anxiety", 0, (-2, 0))
    spawn(a.w, "anxiety", 0, (2, 0), 1)
    spawn(a.w, "self_rejection", 0, (0, 2))
    a.board()
    assert "焦虑" not in seen and "自我否定" not in seen
    radii = [r for k, r in icons if k == "anxiety"]
    assert radii[0] == tide.radius(a.scale, True) > radii[1]
    a.mouse = a.xy(e.pos)
    a.board()
    assert "焦虑" in seen
    a.selected = e.id
    a.mouse = (0, 0)
    seen.clear()
    a.board()
    assert "焦虑" in seen


@pytest.mark.parametrize("k", ACTIONS)
def test_detail_all(app, k):
    app.start("lab03", 123)
    w = app.w
    n = w.create(k, (1, 0))
    n.owner = 1
    w.nodes[1].chain.append(n.id)
    w.refresh()
    before = digest(w)
    for detail in (True, False):
        assert ui.rows(app, n, detail)
    assert digest(w) == before
