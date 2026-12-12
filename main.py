import os, sys
from pathlib import Path


def main():
    if "--smoke" in sys.argv and "--window" not in sys.argv:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
    from routine.app import App, pg

    app = App()
    if "--smoke" in sys.argv:
        assert app.emoji is not None
        app.frame(0)
        for mode in ("tutorial", "endless"):
            app.start(mode, 123)
            for i in range(210):
                pg.event.pump()
                app.frame(0.1)
            if mode == "endless":
                assert app.w.enemies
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

            ctypes.windll.user32.MessageBoxW(0, traceback.format_exc(), "ROUTINE", 16)
        raise
