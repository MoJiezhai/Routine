import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
from routine.app import App, pg
from routine.content import FIRST
from routine.session import replay, digest
from pathlib import Path


def test_tutorial(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    a = App()
    a.frame(0)

    def shot(k):
        if os.getenv("ROUTINE_SHOTS"):
            pg.image.save(a.screen, "reports/" + k + ".png")

    shot("menu")

    def button(k):
        a.event(
            pg.event.Event(
                pg.MOUSEBUTTONDOWN,
                button=1,
                pos=next(r.center for key, r in a.buttons if k == key),
            )
        )
        a.frame(0)

    def click(p, q=None):
        a.event(
            pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=tuple(map(round, a.xy(p))))
        )
        a.event(
            pg.event.Event(
                pg.MOUSEBUTTONUP, button=1, pos=tuple(map(round, a.xy(q or p)))
            )
        )
        a.frame(0)

    assert set(dict(a.buttons)) == {"chapters", "routine", "catalog", "slots", "quit", "settings"}
    button("chapters")
    assert FIRST in dict(a.buttons)
    button("tutorial")
    w = a.w

    def go(n=1):
        for _ in range(n):
            a.s.update(0.1)
        a.frame(0)

    h = (0, 0)
    eat = (-2, 1)
    sleep = (0, 2.5)
    ex = (2, 0.5)
    plan = (1, -1.5)
    im = (-2, -2)
    button("eat")
    click(eat)
    click(h, eat)
    go()
    assert w.stage == 2
    for k, p, q in [("sleep", sleep, eat), ("exercise", ex, sleep)]:
        button(k)
        click(p)
        click(q, p)
    go()
    assert w.stage == 3
    button("detach")
    click(h, ex)
    click(ex)
    go(27)
    assert w.stage == 4
    button("imagination")
    click(im)
    button("plan")
    click(plan)
    click(h, plan)
    button("project")
    click(plan, im)
    go()
    assert w.stage == 5
    button("connect")
    click(im)
    click(im)
    go()
    assert w.stage == 6 and len(w.enemies) == 1
    go(22)
    click(plan)
    shot("game")
    click(sleep)
    button("destroy")
    button("yes")
    go(105)
    assert w.stage == 7
    path = Path(a.s.file.name)
    assert "endless" not in dict(a.buttons)
    button(FIRST)
    assert a.w.mode == FIRST
    assert a.w.time == 0 and a.w.stage == 0 and len(a.w.nodes) == 1
    assert digest(replay(path, a.cfg)) == digest(w)
    button("pause")
    go(100)
    assert a.w.tick == 0
    button("pause")
    go(1)
    assert a.w.tick == 1
    a.w.injury = 99.99
    a.do("destroy", 1)
    go()
    assert a.modal == "failed"
    button("no")
    assert not a.s
    from routine.view import font, glyph
    glyph.cache_clear()
    font.cache_clear()
    pg.quit()

