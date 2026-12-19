"""V0.5 fixed geography fixture and reproducible measurements."""

import os, tempfile, json, statistics, time
from pathlib import Path


def run(out):
    from routine.app import App, pg
    from routine.content import HASH
    from routine.session import digest
    from routine.storage import snapshot, restore
    from routine.rendering.scene import capture
    from routine.terrain import Terrain

    app = App(hidden=True)
    app.start("lab03", 3)
    w = app.w
    for i, k in enumerate(("study", "immerse", "read"), 1):
        assert w.command("place", k, (i, 0)) == "OK"
        assert w.command("insert", i, i + 1) == "OK"
    for _ in range(250):
        w.step()
    restored = restore(json.loads(json.dumps(snapshot(w))), w.c)
    samples = []
    for _ in range(30):
        w.step()
        restored.step()
        assert digest(w) == digest(restored)
        before = digest(w)
        start = time.perf_counter()
        app.frame(0)
        samples.append((time.perf_counter() - start) * 1000)
        assert digest(w) == before
    pg.image.save(app.screen, str(out / "scene.png"))
    before = digest(w)
    app.scale = 30
    app.camera.update(3, 2)
    scene = capture(w)._replace(
        explored=frozenset((x, y) for x in range(-13, 19) for y in range(-9, 13))
    )
    for t in (0, 14, 28, 42):
        app.prefs.display = t // 14
        app.board(scene._replace(time=t))
        pg.image.save(app.screen.subsurface(app.area), str(out / f"atlas-{t}.png"))
    assert digest(w) == before
    app.s.close()
    app.audio.backend.stop()
    pg.quit()
    terrain = Terrain(3)
    start = time.perf_counter()
    tiles = [terrain.tile(i, j) for i in range(-4, 4) for j in range(-4, 4)]
    return dict(
        seed=3,
        rules=HASH,
        digest=before,
        median_ms=statistics.median(samples),
        p95_ms=sorted(samples)[28],
        generation_ms_per_tile=(time.perf_counter() - start) * 1000 / 64,
        field_shape=w.field_state[2].shape,
        field_bytes=w.field_state[2].nbytes,
        abyss=float(sum((m == 1).mean() for m, _ in tiles) / 64),
        walls=float(sum((m == 2).mean() for m, _ in tiles) / 64),
        distance_cache=str(Terrain.source.cache_info()),
        path_cache=str(Terrain.path.cache_info()),
        restore_ticks=30,
    )


if __name__ == "__main__":
    out = Path("reports/v051")
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(
            LOCALAPPDATA=tmp, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy"
        )
        metrics = run(out)
        (out / "metrics.json").write_text(json.dumps(metrics, indent=2))
        print(metrics)
