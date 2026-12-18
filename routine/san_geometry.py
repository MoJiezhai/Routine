"""Continuous equal-area SAN. Closed loops keep protected space on the left."""

from math import pi, dist, ceil, sqrt, log
from functools import lru_cache
from typing import NamedTuple
import contourpy
import numpy as np
from .content import RULES as R

H = R.san_cell


class Region(NamedTuple):
    key: tuple
    loops: tuple
    edges: tuple
    lengths: tuple
    area: float
    segments: np.ndarray


def signed_area(loop):
    a = loop[:-1] - loop[0]
    b = loop[1:] - loop[0]
    return float((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum()) * 0.5


def smooth(path):
    # Periodic subdivision rounds corners on both sides of every neck.
    a = path[:-1]
    for _ in range(2):
        b = np.roll(a, -1, axis=0)
        a = np.stack((0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b), axis=1).reshape(-1, 2)
    return np.vstack((a, a[0]))


@lru_cache(6)
def landscape(points, r):
    x, y, weights = np.array(points).T
    pad = (
        ceil(sqrt(r * r + 2 * R.sigma**2 * log(weights.sum() / weights.max())) / H) + 4
    )

    def axis(v):
        return (
            np.arange(np.floor(v.min() / H) - pad, np.ceil(v.max() / H) + pad + 1) * H
        )

    u, v = axis(x), axis(y)
    z = np.zeros((len(v), len(u)))
    for a, b, w in points:
        z += w * np.exp(-((u - a) ** 2 + (v[:, None] - b) ** 2) / (2 * R.sigma**2))
    return contourpy.contour_generator(x=u, y=v, z=z), np.sort(z.ravel())


@lru_cache(32)
def build(points, budget):
    generator, scores = landscape(points, ceil(sqrt(budget / pi)))
    # Solve for the level using the signed area AFTER smoothing, including holes.
    n = max(1, round(budget / H**2))
    delta = max(12, round(2 * sqrt(n)))
    lo, hi = scores[-n - delta], scores[-max(1, n - delta)]

    def evaluate(level):
        paths = [
            smooth(p)
            for p in generator.lines(level)
            if len(p) > 3 and np.array_equal(p[0], p[-1])
        ]
        return sum(map(signed_area, paths)), paths

    large, _ = evaluate(lo)
    small, _ = evaluate(hi)
    if large < budget or small > budget:
        lo, hi = scores[0], scores[-1]
        large, small = float("inf"), 0
    best = None
    for _ in range(42):
        ratio = (
            np.clip((budget - small) / (large - small), 0.1, 0.9)
            if large > small
            else 0.5
        )
        level = hi - (hi - lo) * ratio
        area, paths = evaluate(level)
        if area <= budget:
            hi, small = level, area
            best = area, paths
            if budget - area < 1e-7:
                break
        else:
            lo, large = level, area
    area, paths = best
    paths.sort(key=lambda p: -abs(signed_area(p)))
    starts = np.concatenate([p[:-1] for p in paths])
    offsets = np.concatenate([np.diff(p, axis=0) for p in paths])
    lengths = np.hypot(*offsets.T)
    valid = lengths > 1e-12
    starts, offsets, lengths = starts[valid], offsets[valid], lengths[valid]
    normals = offsets[:, ::-1] * [1, -1] / lengths[:, None]
    segments = np.column_stack((starts, offsets, normals))
    segments.flags.writeable = False
    for p in paths:
        p.flags.writeable = False
    return Region(
        (points, budget),
        tuple(paths),
        tuple(map(tuple, segments.tolist())),
        tuple(lengths.cumsum().tolist()),
        area,
        segments,
    )


def advance(w):
    if not w.adaptive:
        return
    # Fixed simulation time only. Removed sources fade out over half a second.
    targets = {tuple(n.pos) for n in w.nodes.values()}
    old = {(x, y): v for x, y, v in w.san_sources}
    result = []
    for p in sorted(targets | old.keys()):
        val = old.get(p, 0)
        val = (
            min(1, val + w.c.simulation.dt / 2)
            if p in targets
            else max(0, val - w.c.simulation.dt / 2)
        )
        if val > 1e-8:
            result.append((*p, round(val, 10)))
    w.san_sources = tuple(result)


def update(w):
    if not w.adaptive or not w.nodes:
        w.geometry = None
        return
    if not w.san_sources:
        w.san_sources = tuple(sorted((*n.pos, 1.0) for n in w.nodes.values()))
    w.geometry = build(w.san_sources, pi * w.san)


def nearest(g, p):
    x, y, a, b, _, _ = g.segments.T
    t = np.clip(((p[0] - x) * a + (p[1] - y) * b) / (a * a + b * b), 0, 1)
    u, v = x + t * a, y + t * b
    i = np.argmin((u - p[0]) ** 2 + (v - p[1]) ** 2)
    return float(u[i]), float(v[i])


def contains(w, p):
    g = getattr(w, "geometry", None)
    if g is None:
        return dist(w.center, p) <= w.radius + 1e-9
    x, y, a, b, _, _ = g.segments.T
    hit = (y > p[1]) != ((y + b) > p[1])
    crossings = x[hit] + (p[1] - y[hit]) * a[hit] / b[hit]
    return (
        bool(np.count_nonzero(crossings > p[0]) % 2) or dist(nearest(g, p), p) <= 1e-9
    )


def outside(w, r, s, radius):
    g = w.geometry
    for _ in range(32):
        x, y, a, b, n, m = r.choices(g.edges, cum_weights=g.lengths)[0]
        u = r.random()
        for d in (r.uniform(s.padding_min, s.padding_max), radius + 1e-5):
            p = x + a * u + d * n, y + b * u + d * m
            if (
                not contains(w, p)
                and dist(p, nearest(g, p)) >= radius
                and all(
                    dist(p, e.pos) >= radius + e.radius
                    for e in (*w.nodes.values(), *w.enemies.values())
                )
            ):
                return p
    x = max(x for x, *_ in g.edges) + radius + s.padding_min
    while any(
        dist((x, 0), e.pos) < radius + e.radius
        for e in (*w.nodes.values(), *w.enemies.values())
    ):
        x += radius
    return x, 0
