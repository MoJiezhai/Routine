import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
from routine.app import App, pg
from routine.session import digest


def test_EM01_EM02_EM03(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    a = App()
    a.start("endless", 42)
    w = a.w
    assert a.theme["flow"] != a.theme["projection"]
    e = w.spawn(0)
    e.pos = (1, 0)
    a.frame(0)
    p = tuple(map(round, a.xy(e.pos)))
    from routine.rendering.tide import radius

    r = radius(a.scale, True)

    def ring():
        return sum(
            a.screen.get_at((p[0] + x, p[1] + y)).r > 170
            for x in range(-r - 5, r + 6)
            for y in range(-r - 5, r + 6)
            if x * x + y * y > r * r
        )

    before_face = ring()
    assert a.screen.get_at(p).r > 100
    e.until = 10
    a.frame(0)
    assert ring() > before_face
    before = digest(w)
    a.mouse = (326, 315)
    point = a.worldpos(a.mouse)
    a.event(pg.event.Event(pg.MOUSEWHEEL, y=3))
    assert all(abs(x - y) < 1e-8 for x, y in zip(point, a.worldpos(a.mouse)))
    a.event(pg.event.Event(pg.MOUSEMOTION, rel=(30, 40), buttons=(0, 1, 0)))
    for size in [(1000, 680), (1920, 1080)]:
        a.screen = pg.display.set_mode(size, pg.RESIZABLE)
        a.layout()
        a.frame(0)
        a.debug = True
    assert digest(w) == before
    a.action("self")
    a.action("precise")
    a.frame(0)
    a.s.close()
    from routine.view import font, glyph

    glyph.cache_clear()
    font.cache_clear()
    pg.quit()
