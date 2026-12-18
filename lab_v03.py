"""Deterministic scenario experiment. Run from the project root."""

from pathlib import Path
import json, math, time, platform
from routine.world import World
from routine.san_geometry import H
from routine.storage import snapshot, restore
from routine.session import digest
from routine.content import FIRST, HASH


def trial(seed, mode, order, seconds):
    w = World(seed, mode)
    tail = 1
    for k, p in zip(order, [(-1, 0), (0, 1), (1, 0), (0, -1)]):
        assert w.command("place", k, p) == "OK"
        assert w.command("insert", tail, w.serial) == "OK"
        tail = w.serial
        if k == "eat" and mode == FIRST:
            assert w.command("equip", tail, "ordinary_plate") == "OK"
        if k == "plan":
            assert w.command("project", tail, 1) == "OK"
    samples = []
    peak = population = 0
    started = None
    for _ in range(round(seconds / w.c.simulation.dt)):
        begin = time.perf_counter()
        w.step()
        samples.append(1000 * (time.perf_counter() - begin))
        peak = max(peak, max((h.fake for h in w.hubs), default=0))
        population = max(population, len(w.nodes) + len(w.enemies) + len(w.ruins))
        if w.boss_id and not started:
            started = w.time
        if w.ended is not None:
            break
    s = snapshot(w)
    size = len(json.dumps(s, allow_nan=False).encode())
    assert digest(restore(s, w.c)) == digest(w)
    return dict(
        seed=seed,
        mode=mode,
        order=order,
        time=w.time,
        boss=started,
        phase=w.phase,
        energy=w.energy,
        attributes=w.attributes,
        direct=w.direct,
        broken=w.broken_injury,
        kills=w.kills,
        fake_peak=peak,
        target=w.motivation_target,
        real=sum(h.real for h in w.hubs),
        projected=sum(h.fake for h in w.hubs),
        bonus=sum(w.motivation_bonus_by_node.values()),
        mean_input=sum(n.inp for n in w.nodes.values()) / max(1, len(w.ledger)),
        grid_cells=math.prod(w.field_state[2].shape[-2:]) if w.field_state else 0,
        area_error=(abs(w.geometry.area - math.pi * w.san) if w.geometry else 0),
        live_peak=population,
        queue_peak=w.queue_peak,
        size=size,
        p95_ms=sorted(samples)[int(0.95 * len(samples))],
        digest=digest(w),
    )


if __name__ == "__main__":
    results = [
        trial(s, FIRST, ["eat", "meditate", "exercise"], 180) for s in range(123, 153)
    ]
    results += [trial(123, FIRST, [], 180)]
    results += [
        trial(123, "lab03", ["read", "rest", "plan", "rest"], n) for n in (600, 1800)
    ]
    out = Path("reports/v03")
    out.mkdir(parents=True, exist_ok=True)
    (out / "scenarios.json").write_text(
        json.dumps(
            dict(config=HASH, platform=platform.python_version(), results=results),
            indent=2,
        )
    )
    print(
        sum(r["phase"] == "victory" for r in results),
        max(r["p95_ms"] for r in results[:30]),
        results[-3:],
    )
