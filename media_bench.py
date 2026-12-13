"""Run a timed mixer soak, or accelerate the score only with --fast."""

import argparse, os, time, json, statistics
from pathlib import Path
from math import log10
from routine.audio import Engine, Intent
from routine.audio.backend import Silent, Mixer


def peak_test(folder):
    from audio_lab import Offline
    from routine.audio import Note
    from routine.audio.backend import BUSES

    backend = Offline()
    backend.c = Engine(1, Silent()).mix
    for bus, slots in BUSES.items():
        for i in slots:
            pitch = (60, 62, 64)[i % 3] if bus == "gameplay" else 60
            backend.play(Note(0, "pluck-" + str(pitch), bus), 1.0)
    value = backend.save(folder / "peak.wav", 1)
    return dict(peak=value, dbfs=20 * log10(value), channels=len(backend.slots))


def measure(seconds, fast):
    e = Engine(51, Silent())
    if not fast:
        e.backend = Mixer(e.mix)
    a = Intent(3, 5, 3, 1, 2, 22, 1, 0.74)
    count = 0
    costs = []
    delays = []
    start = last = time.perf_counter()
    while e.time < seconds:
        if fast:
            dt = 1 / 60
        else:
            time.sleep(max(0, start + (count + 1) / 60 - time.perf_counter()))
            now = time.perf_counter()
            dt = now - last
            last = now
        before = time.perf_counter()
        e.update(dt, a)
        costs.append(1000 * (time.perf_counter() - before))
        count += 1
        delays.extend(1000 * d[2] for d in e.trace)
        e.trace.clear()
    e.backend.stop()
    result = dict(
        seconds=e.time,
        wall=time.perf_counter() - start,
        frames=count,
        driver="silent" if fast else os.getenv("SDL_AUDIODRIVER", "default"),
        pcm_bytes=getattr(e.backend, "pcm_bytes", 0),
        notes=e.dispatched,
        late_drops=e.late,
        voice_drops=e.backend.dropped,
        skips=e.skipped,
        p95_ms=statistics.quantiles(costs, n=100)[94],
        dispatch_p95_ms=statistics.quantiles(delays, n=100)[94],
    )
    print(result)
    folder = Path("reports/v02/revision")
    folder.mkdir(parents=True, exist_ok=True)
    if fast:
        result["stress"] = peak_test(folder)
    (folder / ("score.json" if fast else "soak.json")).write_text(
        json.dumps(result, indent=2)
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--fast", action="store_true")
    p.add_argument("--seconds", type=float, default=1800)
    args = p.parse_args()
    measure(args.seconds, args.fast)
