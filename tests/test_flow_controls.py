import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
from routine.app import App, pg
from routine.rendering.scene import capture


def test_pass_through_and_drag(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    a = App()
    a.start("sandbox", 123)
    w = a.w
    w.energy = 300
    for i, (k, pos) in enumerate(
        zip(
            ("eat", "plan", "exercise", "sleep", "exercise"),
            ((1, 0), (0, 1), (1, 1), (1, -1), (0, -1)),
        ),
        2,
    ):
        assert w.command("place", k, pos) == "OK"
        assert w.command("insert", i - 1, i) == "OK"
    a.scale = 145
    a.frame(0)
    edges = capture(w).edges
    assert [j for i, j, *_ in edges if i == 2] == [3]
    assert len(set(i for i, j, *_ in edges)) == len(edges)
    a.mouse = tuple(a.xy((1.5, 0)))
    a.frame(0)
    assert a.hovered_flow() == (4, 5, w.nodes[4].out, False)
    if os.getenv("ROUTINE_FLOW_SHOT"):
        pg.image.save(a.screen, os.environ["ROUTINE_FLOW_SHOT"])
    a.action("eat")
    for kind, pos in [
        (pg.MOUSEBUTTONDOWN, (200, 200)),
        (pg.MOUSEMOTION, (229, 258)),
        (pg.MOUSEBUTTONUP, (229, 258)),
    ]:
        a.event(pg.event.Event(kind, pos=pos, button=3, buttons=(0, 0, 1)))
    assert a.camera == pg.Vector2(-0.2, 0.4) and a.tool == "eat"
    for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
        a.event(pg.event.Event(kind, pos=(200, 200), button=3))
    assert not a.tool
    a.s.close()
    a.audio.backend.stop()
