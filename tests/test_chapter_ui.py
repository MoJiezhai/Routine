import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
from routine.app import App, pg
from routine.content import FIRST
import pytest


@pytest.mark.parametrize("mode,seed", [("routine", 975552), (FIRST, 965730)])
def test_hub_equipment(tmp_path, monkeypatch, mode, seed):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    app = App(hidden=True)
    try:
        app.start(mode, seed)
        assert app.do("place", "exercise", (1, 0))
        assert app.do("insert", 1, 2)
        assert app.do("place", "imagination", (-1, 0))
        for node in (1, 3):
            app.selected = node
            app.frame(0)
            app.press(dict(app.buttons)["equipment"].center)
            app.frame(0)
            assert app.page == "equipment"
            app.press(dict(app.buttons)["dismiss"].center)
        if mode == "routine":
            app.w.granted.add("habit")
            app.selected = 1
            app.action("equipment")
            app.frame(0)
            app.press(dict(app.buttons)["gear/habit"].center)
            assert app.w.data[1]["gear"] == "habit"
        app.selected = 3
        app.action("equipment")
        assert app.do("destroy", 3)
        app.frame(0)
        assert not app.page
    finally:
        app.s.close()
        pg.quit()


def test_chapter_buttons(tmp_path, monkeypatch):
    # A fixed build order and victory deadline require a reproducible encounter sequence.
    monkeypatch.setattr("routine.app.secrets.randbelow", lambda limit: 123 % limit)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    app = App(hidden=True)
    app.frame(0)

    def click(key):
        r = next(r for k, r in app.buttons if k == key)
        app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=r.center, button=1))
        app.frame(0)

    click("chapters")
    click(FIRST)
    click("pause")
    click("eat")
    app.press(app.xy((-1, 0)))
    app.frame(0)
    click("equipment")
    click("gear/ordinary_plate")
    app.do("insert", 1, 2)
    click("build")
    click("pick/meditate")
    app.press(app.xy((0, 1)))
    app.do("insert", 2, 3)
    app.frame(0)
    click("exercise")
    app.press(app.xy((1, 0)))
    app.do("insert", 3, 4)
    app.frame(0)
    click("slots")
    click("save/1")
    click("load/1")
    assert app.s.paused and app.w.data[2]["gear"] == "ordinary_plate"
    click("pause")
    for _ in range(1000):
        app.s.update(0.1)
        if app.w.tick % 50 == 0:
            app.frame(0)
    app.frame(0)
    assert app.modal == "victory"
    assert "ordinary_plate" in app.unlocks
    while app.unlocks:
        click("continue")
    click("no")
    click("catalog")
    click("tab/1")
    click("dismiss")
    click("routine")
    for _ in range(300):
        app.s.update(0.1)
    app.frame(0)
    assert app.page == "reward"
    click("award/" + app.w.offer[0])
    assert not app.w.offer
    click("retry")
    click("yes")
    assert app.w.tick == 0
    app.s.close()
    pg.quit()


def test_equipment_live(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    a = App(hidden=True)
    try:
        a.start(FIRST, 123)
        assert a.do("place", "eat", (1, 0))
        a.selected = 2
        a.action("equipment")
        a.action("gear/ordinary_plate")
        a.action("equipment")
        a.frame(0.1)
        assert a.w.time > 0 and "gear/" not in dict(a.buttons)
        a.event(pg.event.Event(pg.KEYDOWN, key=pg.K_SPACE))
        t = a.w.time
        a.frame(0.1)
        assert a.w.time == t and a.page == "equipment"
        a.event(pg.event.Event(pg.KEYDOWN, key=pg.K_SPACE))
        for _ in range(21):
            a.frame(0.1)
        assert a.page == "equipment" and "gear/" in dict(a.buttons)
        a.event(pg.event.Event(pg.WINDOWFOCUSLOST))
        assert a.s.paused
    finally:
        a.s.close()
        pg.quit()
