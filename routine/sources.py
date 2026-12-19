from functools import lru_cache
from collections import Counter
from math import dist, exp
from .content import CONFIG, LEVELS, T
from .encounters import spawn


@lru_cache(2048)
def path(start, end, obstacles):
    length = dist(start, end)
    if length < 1.1:
        return (start, end)
    x, y = start
    u, v = (end[0] - x) / length, (end[1] - y) / length
    bends = []
    for a, b in obstacles:
        t = (a - x) * u + (b - y) * v
        side = (b - y) * u - (a - x) * v
        if 0.4 < t < length - 0.4 and abs(side) < 0.47:
            bends.append((t, 0.5 if side <= 0 else -0.5))
    pts = [start]
    for t, s in sorted(bends):
        for z in (t - 0.3, t + 0.3):
            pts.append((x + u * z - v * s, y + v * z + u * s))
    return (*pts, end)


def crossing(a, b, c, d):
    x, y = b[0] - a[0], b[1] - a[1]
    u, v = d[0] - c[0], d[1] - c[1]
    det = x * v - y * u
    if abs(det) < 1e-9:
        return
    h, k = c[0] - a[0], c[1] - a[1]
    t, s = (h * v - k * u) / det, (h * y - k * x) / det
    if 1e-9 < t < 1 - 1e-9 and 1e-9 < s < 1 - 1e-9:
        return round(a[0] + x * t, 8), round(a[1] + y * t, 8)


@lru_cache(32)
def density(edges, obstacles,pte=None):
    seg = []
    hits = set()
    for i, (a, b) in enumerate(edges):
        points = pte.ribbon(a,b,obstacles) if pte else path(a,b,obstacles)
        for p, q in zip(points, points[1:]):
            for j, c, d in seg:
                z = crossing(p, q, c, d)
                if z:
                    hits.add((j, i, z))
            seg.append((i, p, q))
    points = [z for _, _, z in sorted(hits)]
    return (
        sum(max(0, 1 - dist(a, b) / T.density_radius) for a in points for b in points)
        ** 0.5
    )


def severity(w, dt):
    balanced = w.mode in ("routine", "lab03") and w.expansion
    values = {}
    edges = []
    for h in w.hubs:
        chain = [w.nodes[i] for i in h.chain]
        if chain:
            route = [h, *chain] + ([h] if h.kind == "daily" else [])
            edges.extend((a.pos, b.pos) for a, b in zip(route, route[1:]))
        values["monotony", h.id] = sum(
            max(0, c - T.repeat_safe) for c in Counter(n.kind for n in chain).values()
        )
        q = load = decay = 0.0
        for n in chain:
            if balanced and (
                not n.eff or (n.kind == "play" and n.id not in w.authorized)
            ):
                continue
            if n.kind == "rest":
                q *= T.rest_q
                decay += T.rest_decay * (1 + n.eff)
            else:
                q += 1
                load += min(q, 4) if balanced else q
                if n.kind == "sleep":
                    decay += T.sleep_decay * n.eff
        d = w.data[h.id]
        if balanced:
            # Exact integration of a bounded workload with passive recovery.
            decay += 0.004
            target = 0.5 * T.fatigue_rate * load / decay
            d["fatigue"] = min(
                1.5 * T.fatigue_safe,
                target + (d["fatigue"] - target) * exp(-decay * dt),
            )
            excess = max(0, d["fatigue"] - T.fatigue_safe)
            values["fatigue", h.id] = excess / (1 + excess)
        else:
            d["fatigue"] = d["fatigue"] * exp(-decay * dt) + T.fatigue_rate * load * dt
            values["fatigue", h.id] = max(0, d["fatigue"] - T.fatigue_safe)
    if balanced:
        keys = [key for key in values if key[0] == "fatigue"]
        # Share one pressure budget across all chains.
        values["fatigue", 0] = min(1.2, sum(values.pop(key) for key in keys))
    values["doubt", 0] = max(
        0,
        sum(
            max(0, 1 - n.eff / T.doubt_threshold) for n in w.nodes.values() if not n.hub
        )
        - T.doubt_safe,
    )
    values["confusion", 0] = density(
        tuple(edges), tuple(n.pos for n in w.nodes.values()),w.pte
    )
    return values


def accumulate(w, dt):
    enabled = LEVELS.get(w.mode, CONFIG.endless).internal
    values = severity(w, dt)
    w.sources = {
        f"{k}/{i}": max(
            0, w.sources.get(f"{k}/{i}", 0) * exp(-T.source_decay * dt) + v * dt
        )
        for (k, i), v in values.items()
        if k in enabled
    }


def generate(w, t):
    l = LEVELS.get(w.mode)
    if w.mode != "lab03" and t + 1e-9 >= w.deadline:
        spawn(w, w.rng["source"].choice((l or CONFIG.endless).external), t)
        s = w.c.spawn
        w.deadline = t + (
            l.interval
            if l
            else max(s.min_interval, s.base_interval / (1 + t / s.difficulty_time))
        )
    for key in sorted(w.sources):
        for _ in range(T.source_budget):
            if w.sources[key] < T.source_threshold:
                break
            spawn(w, key.split("/")[0], t)
            w.sources[key] -= T.source_threshold
    if l and w.boss_id in w.enemies and t + 1e-9 >= w.summon_due:
        count = sum(d["owner"] == w.boss_id for d in w.foes.values())
        for _ in range(min(l.count, l.cap - count)):
            spawn(w, l.summon, t, owner=w.boss_id)
        w.summon_due += l.period
