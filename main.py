import os, sys
from pathlib import Path


def main():
    if "--smoke" in sys.argv and "--window" not in sys.argv:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
    from routine.app import App, pg

    app = App()
    if "--smoke" in sys.argv:
        app.screen.fill("white")
        app.face((42, 42), 24)
        assert app.screen.get_at((42, 42)) != pg.Color("white")
        app.frame(0)
        assert "endless" not in dict(app.buttons) and "tutorial" not in dict(app.buttons)
        app.store = None
        for mode in ("tutorial", "routine"):
            app.start(mode, 123)
            if "--integration" in sys.argv:
                from routine.audio.backend import Mixer

                app.audio.backend = Mixer(app.audio.mix)
                for size in [(1000, 680), (1920, 1080), (1280, 800)]:
                    app.screen = pg.display.set_mode(size, pg.RESIZABLE)
                    app.layout()
                    app.action("self")
                    app.action("precise")
                    app.frame(0)
                    app.action("sound")
                    app.action("gain-music")
                    app.frame(0)
                    app.action("sound")
                    app.action("home")
                app.event(pg.event.Event(pg.WINDOWFOCUSLOST))
                app.frame(0.1)
                assert app.w.time == 0 and app.s.paused
                app.do("place", "eat", (-2, 1))
                app.do("insert", 1, 2)
                app.action("pause")
                app.action("retry")
                app.action("yes")
                assert len(app.w.nodes) == 1 and not app.effects and not app.audio.queue
                app.audio.backend = Mixer(app.audio.mix)
            for i in range(210):
                pg.event.pump()
                app.frame(0.1)
            if mode == "routine":
                assert app.w.enemies
            app.s.close()
        if "--integration" in sys.argv:
            from routine.content import FIRST

            app.start(FIRST, 123)
            app.store = None
            app.selected = 1
            app.action("equipment")
            app.frame(0)
            assert app.page == "equipment"
            app.action("dismiss")
            for k, p in [("eat", (-1, 0)), ("meditate", (0, 1)), ("exercise", (1, 0))]:
                assert app.do("place", k, p)
                assert app.do("insert", app.w.serial - 1, app.w.serial)
                if k == "eat":
                    assert app.do("equip", 2, "ordinary_plate")
            for i in range(900):
                app.s.update(0.1)
                if i % 100 == 0:
                    app.frame(0)
            app.frame(0)
            assert app.w.victory and app.modal == "victory"
            app.s.close()
        pg.quit()
        return
    app.run()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        if "--smoke" in sys.argv:
            import traceback

            Path("smoke-error.txt").write_text(traceback.format_exc(), encoding="utf8")
        elif getattr(sys, "frozen", False):
            import ctypes, traceback

            details = traceback.format_exc()
            from time import time_ns

            for root in (
                Path(os.getenv("LOCALAPPDATA", Path.home())) / "RoutineDemo",
                Path(sys.executable).parent,
            ):
                try:
                    path = root / "logs" / f"crash-{time_ns()}.txt"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(details, encoding="utf8")
                except OSError:
                    continue
                details += f"\n{path}"
                break
            ctypes.windll.user32.MessageBoxW(0, details, "ROUTINE", 16)
        raise
