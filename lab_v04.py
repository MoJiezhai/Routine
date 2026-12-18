"""Reproducible field, projection and display probes in a disposable profile."""

import os, sys, tempfile, json, time, statistics
from pathlib import Path
from lab_v03 import trial
from routine.session import digest


def render(out):
    from routine.app import App, pg

    app = App(hidden=True)
    app.start("lab03", 3)
    w = app.w
    for j, k in enumerate(("study", "immerse", "read"), 1):
        assert w.command("place", k, (j, 0)) == "OK"
        assert w.command("insert", j, j + 1) == "OK"
    for _ in range(250):
        w.step()
    app.selected = 3
    app.frame(0)
    pg.image.save(app.screen, str(out / "scene.png"))
    samples = []
    for i in range(30):
        w.step()
        before = digest(w)
        start = time.perf_counter()
        app.frame(0)
        samples.append((time.perf_counter() - start) * 1000)
        assert digest(w) == before
    app.s.close()
    app.audio.backend.stop()
    pg.quit()
    return dict(
        median_ms=statistics.median(samples),
        p95_ms=sorted(samples)[28],
        target=w.motivation_target,
    )


if __name__ == "__main__":
    out = Path("reports/v04")
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(
            LOCALAPPDATA=tmp, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy"
        )
        result = {"display": render(out)}
        for case, order in [
            ("growth", ["study", "immerse", "read"]),
            ("feedback", ["read", "rest", "plan", "immerse"]),
        ]:
            result[case] = trial(3, "lab03", order, 600)
    (out / "metrics.json").write_text(json.dumps(result, indent=2))
    print(result)
