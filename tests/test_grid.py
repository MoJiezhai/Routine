from routine.rendering import tide
import pytest
import math
import pygame as pg


@pytest.mark.parametrize("scale", [12, 40, 50, 80, 160])
def test_grid(scale):
    r = tide.radius(scale)
    assert tide.radius(scale, True) < r < 0.35 * scale
    a = pg.Vector2(50, 50)
    plan = tide.prepare(
        pg.Rect(0, 0, 400, 400), a, a + (scale, 0), scale, 100, False, 3, 0, 2, 1, 128
    )
    assert plan and len(plan[0]) >= 2
    assert tide.width(0, False) == 0
    assert tide.width(10000, False) * 1.25 <= 0.25 * tide.C["diameter"] + 1e-9
    assert math.sin(tide.phase(0, 7, 3)) == pytest.approx(math.sin(tide.phase(7, 7, 3)))


def test_build_cell(monkeypatch, tmp_path):
    from routine.app import App

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    app = App()
    app.start("sandbox", 123)
    app.frame(0.04)
    assert app.w.time == 0 and app.draw_time == 0.04
    app.action("pause")
    app.frame(0.2)
    assert app.draw_time == 0.04
    app.action("eat")
    p = tuple(app.xy((-1.47, 1.48)))
    app.press(p)
    assert app.w.nodes[2].pos == (-1, 1) and app.hit(p) == 2
    app.action("sleep")
    app.press(p)
    assert len(app.w.nodes) == 2
    app.s.close()
    app.audio.backend.stop()
