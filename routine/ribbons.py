"""Deterministic paths shared by the motivation ledger and the renderer."""

from functools import lru_cache
from math import ceil, dist, floor
from collections import defaultdict
from types import MappingProxyType


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def layout(w):
    links = []
    for h in w.hubs:
        ids = [h.id, *h.chain]
        if h.chain and h.kind == "daily":
            ids.append(h.id)
        links.extend(zip(ids, ids[1:]))
    return build(
        w.pte,
        tuple(sorted((i, n.pos) for i, n in w.nodes.items())),
        tuple(sorted(links)),
    )


def bins(a, b):
    for x in range(floor(min(a[0], b[0]) - 0.5), floor(max(a[0], b[0]) + 0.5) + 1):
        for y in range(floor(min(a[1], b[1]) - 0.5), floor(max(a[1], b[1]) + 0.5) + 1):
            yield x, y


@lru_cache(128)
def build(pte, nodes, edges):
    pos = dict(nodes)
    obstacles = tuple(pos.values())
    paths = {e: pte.ribbon(pos[e[0]], pos[e[1]], obstacles) for e in edges}
    bins_to_lines = defaultdict(set)
    lines = {}
    for e, path in paths.items():
        for k, (a, b) in enumerate(zip(path, path[1:])):
            if dist(a, b) < 0.35:
                continue
            key = e, k
            lines[key] = a, b
            for cell in bins(a, b):
                bins_to_lines[cell].add(key)
    result = {}
    for e, path in paths.items():
        bends = []
        for k, (a, b) in enumerate(zip(path, path[1:])):
            length = dist(a, b)
            if length < 0.35:
                continue
            u = tuple(v / length for v in sub(b, a))
            n = -u[1], u[0]
            nearby = set().union(*(bins_to_lines[cell] for cell in bins(a, b)))
            matches = []
            for other, index in sorted(nearby):
                if other == e:
                    continue
                c, d = lines[other, index]
                direction = dot(sub(d, c), u) / dist(c, d)
                if abs(direction) < 0.975:
                    continue
                start, end = sorted(dot(sub(p, a), u) for p in (c, d))
                lo, hi = max(0, start), min(length, end)
                if hi - lo < (0.34 if e == other[::-1] else 0.95):
                    continue
                sides = [dot(sub(p, a), n) for p in (c, d)]
                if max(map(abs, sides)) > 0.32 or min(sides) < -0.04 < 0.04 < max(
                    sides
                ):
                    continue
                side = sum(sides) / 2
                sign = (
                    (-1 if side > 0 else 1)
                    if abs(side) > 0.02
                    else (1 if direction < 0 or e < other else -1)
                )
                matches.append((lo, hi, sign, max(0.02, 0.13 - abs(side) / 2), other))
            if matches:
                bends.append((k, tuple(matches)))
        result[e] = curve(
            path,
            tuple(bends),
            tuple(p for p in obstacles if p not in (path[0], path[-1])),
        )
    return MappingProxyType(result)


@lru_cache(4096)
def curve(path, bends, obstacles):
    lanes = dict(bends)
    pts = [path[0]]
    for k, (a, b) in enumerate(zip(path, path[1:])):
        length = dist(a, b)
        if k in lanes and length:
            nx, ny = (a[1] - b[1]) / length, (b[0] - a[0]) / length
            count = max(6, ceil(length / 0.14))
            for j in range(1, count):
                t = j / count
                offset = 0
                for lo, hi, sign, width, _ in lanes[k]:
                    v = min(
                        1,
                        max(
                            0,
                            min(length * t - lo, hi - length * t)
                            / min(0.55, (hi - lo) * 0.45),
                        ),
                    )
                    offset += sign * width * v * v * (3 - 2 * v)
                offset = max(-0.35, min(0.35, offset))
                x, y = mix(a, b, t)
                pts.append((x + nx * offset, y + ny * offset))
        pts.append(b)
    out = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        r = min(0.22, 0.42 * dist(a, b), 0.42 * dist(b, c))
        if not r:
            continue
        p, q = mix(b, a, r / dist(a, b)), mix(b, c, r / dist(b, c))
        for j in range(6 if r > 0.08 else 2):
            t = j / 5 if r > 0.08 else j
            out.append(mix(mix(p, b, t), mix(b, q, t), t))
    out.append(pts[-1])
    for a, b in zip(out, out[1:]):
        d = sub(b, a)
        for p in obstacles:
            t = max(0, min(1, dot(sub(p, a), d) / max(1e-12, dot(d, d))))
            if dist(mix(a, b, t), p) < 0.405:
                return path
    return tuple(out)
