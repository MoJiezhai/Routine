import os
os.environ.setdefault("SDL_VIDEODRIVER","dummy")
os.environ.setdefault("SDL_AUDIODRIVER","dummy")
from routine.app import App,pg
from routine import codex
from routine.session import digest

def test_catalog(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    a=App(True)
    try:
        assert len(codex.load()[0])==73
        a.action("catalog")
        a.store.profile["seen"]=[k.split(".")[1] for k in codex.BOOK]
        for size in [(1000,680),(1280,800)]:
            a.screen=pg.display.set_mode(size,pg.HIDDEN)
            a.layout()
            for tab,keys in enumerate(codex.TABS):
                a.action(f"tab/{tab}")
                for i,k in enumerate(keys):
                    a.action(f"card/{i}")
                    a.frame(0)
                    a.body_offset=a.body_limit
                    a.frame(0)
                    assert all(a.body_rect.contains(r) for key,r in a.buttons if key.startswith("entry/"))
    finally:pg.quit()

def test_space_jump(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    a=App(True)
    a.start("routine",3)
    try:
        a.frame(0)
        a.press(a.xy((-2,1)))
        a.frame(0)
        before=digest(a.w)
        a.press(dict(a.buttons)["entry/system.field"].center)
        a.frame(0)
        assert a.tab==3 and a.page=="catalog"
        a.mouse=a.body_rect.center
        a.event(pg.event.Event(pg.MOUSEWHEEL,y=-10))
        a.frame(0)
        saved=(a.card,a.body_offset,a.offset)
        a.action("entry/terrain.tide")
        a.frame(0)
        a.action("entry/emotion.anxiety")
        assert a.tab==4
        a.action("codex-back")
        assert (a.card,a.body_offset,a.offset)==saved
        a.action("dismiss")
        assert a.space_cell==(-2,1) and before==digest(a.w)
    finally:
        a.s.close()
        pg.quit()
