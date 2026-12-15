"""Windows working set and repeated UI opening checks."""

import ctypes, json, os, sys, tempfile, time
from pathlib import Path


def memory():
    values = (ctypes.c_size_t * 12)()
    handle = ctypes.c_void_p(-1)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(
        handle, ctypes.byref(values), ctypes.sizeof(values)
    ):
        raise ctypes.WinError()
    return dict(peak=values[1], working=values[2])


def measure():
    from routine.app import App, pg
    from routine.rendering import shapes
    from tools.art032 import setup
    from routine.content import EMOTIONS

    a = App(hidden=True)
    a.screen = pg.display.set_mode((1280, 800), pg.HIDDEN)
    a.layout()
    a.store.profile["seen"] = list(EMOTIONS)
    a.frame(0)
    start = time.perf_counter()
    a.action("catalog")
    a.action("tab/1")
    a.frame(0)
    result = dict(cold_catalog_ms=(time.perf_counter() - start) * 1000)
    setup(a)
    for i in range(600):
        a.scale = 12 + (i % 149)
        a.action("equipment")
        a.frame(0)
        a.action("dismiss")
        a.frame(0)
        if i in (149, 299, 449, 599):
            result[str(i + 1)] = dict(
                **memory(), entries=len(shapes.cache), bytes=shapes.cache_bytes
            )
    a.s.close()
    pg.quit()
    Path("reports/v032/ui-memory.json").write_text(json.dumps(result, indent=2))
    print(result)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        os.environ.update(
            LOCALAPPDATA=root, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy"
        )
        sys.argv.append("--smoke")
        measure()

