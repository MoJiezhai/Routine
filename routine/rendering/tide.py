"""Cell grid and world-anchored continuous ribbon geometry."""

from math import ceil, exp, sin, tau, sqrt
from functools import lru_cache
import pygame as pg
from . import PALETTE as C

V = pg.Vector2
D = pg.draw


def radius(scale, enemy=False):
    return max(
        2, round(scale * C["diameter"] * 0.5 * (C["enemy_ratio"] if enemy else 1))
    )


def grid(s, rect, origin, scale, show_cells=False, overlay=False):
    fade = min(1, max(0.35 if show_cells else 0.08, (scale - 12) / 12))
    minor = pg.Color(C["background"]).lerp(pg.Color(C["grid"]), fade)
    if overlay:
        # A light additive grid keeps contrast over both neutral and saturated areas.
        target = s
        s = pg.Surface(rect.size)
        origin = origin - pg.Vector2(rect.topleft)
        dest = rect.topleft
        rect = s.get_rect()
        minor = (13, 16, 18) if not show_cells else (19, 23, 26)
    for axis, (lo, hi) in enumerate(((rect.left, rect.right), (rect.top, rect.bottom))):
        for i in range(
            ceil((lo - origin[axis]) / scale - 0.5),
            ceil((hi - origin[axis]) / scale - 0.5),
        ):
            z = round(origin[axis] + (i + 0.5) * scale)
            col = ((30, 36, 40) if overlay else C["major"]) if i % 5 == 2 else minor
            if axis:
                D.line(s, col, (rect.left, z), (rect.right, z))
            else:
                D.line(s, col, (z, rect.top), (z, rect.bottom))

    if overlay:
        target.blit(s, dest, special_flags=pg.BLEND_RGB_ADD)


def phase(distance, length, loop):
    wave = C["wavelength"]
    if length:
        wave = length / max(1, round(length / wave))
    return tau * (distance / wave + (loop * 0.173) % 1)


def width(amount, projection):
    if amount <= 0:
        return 0
    lo, hi = (0.03, 0.12) if projection else (0.06, 0.25)
    return C["diameter"] * (
        lo + (hi / (1 + C["amplitude"]) - lo) * (1 - exp(-amount / 100))
    )


@lru_cache(2)
def shades(fake):
    col = pg.Color(C["projection" if fake else "flow"])
    dark = pg.Color(C["surface"]).lerp(col, 0.50 if fake else 0.65)
    bright = col.lerp(pg.Color(C["ink" if fake else "crest"]), 0.35 if fake else 0.85)
    return [dark.lerp(bright, i / 16) for i in range(17)]


def prepare(
    area,
    a,
    b,
    scale,
    amount,
    fake,
    offset,
    distance,
    length,
    loop,
    budget,
    first=True,
    last=True,
):
    v = b - a
    d = v.length()
    if not d:
        return
    v /= d
    normal = V(-v.y, v.x)
    r = radius(scale)
    shift = min(offset, r * 0.52, d * 0.2)
    cut = min(sqrt(r * r - shift * shift), d * 0.35)
    start = a + normal * shift
    clip = area.inflate(2 * r, 2 * r).clipline(start, start + v * d)
    if not clip:
        return
    lo = max(cut if first else 0, (V(clip[0]) - start).dot(v) - 1)
    hi = min(d - (cut if last else 0), (V(clip[1]) - start).dot(v) + 1)
    if hi <= lo:
        return
    span = hi - lo
    size = min(10, span * 0.5, r * 0.65)
    end = start + v * (d - cut)
    arrow = (
        end,
        end - v * size + normal * size * 0.72,
        end - v * size - normal * size * 0.72,
    )
    base = width(amount, fake) * scale
    count = max(1, min(budget, ceil(span / 5))) if base else 1
    points = []
    for i in range(count + 1):
        t = lo + i * span / count
        p = start + v * t
        points.append((p, phase(distance + t / scale, length, loop)))
    return points, normal, base, fake, arrow if last else None, lo


def draw(s, plan, t, low=False):
    points, n, base, fake, arrow, lo = plan
    colors = shades(fake)
    time = t * tau / C["period"]
    if not base or low:
        col = colors[8] if base else C["idle"]
        D.line(s, col, points[0][0], points[-1][0], max(1, round(base)))
    else:
        previous = None
        for p, phi in points:
            wave = sin(phi - time)
            half = max(0.56, base * (1 + C["amplitude"] * wave) * 0.5)
            a = p + n * half
            b = p - n * half
            if previous:
                col = colors[round((wave + 1) * 8)]
                D.polygon(s, col, (previous[0], a, b, previous[1]))
            previous = (a, b)
    if fake:
        x = points[0][0]
        v = V(n.y, -n.x)
        d = x.distance_to(points[-1][0])
        for j in range(int(lo // 10) * 10, int(lo + d) + 1, 10):
            left = max(0, j - lo)
            right = min(d, j - lo + 4)
            if right > left:
                D.line(
                    s,
                    C["background"],
                    x + v * left,
                    x + v * right,
                    max(1, round(base * 0.55)),
                )
    if arrow:
        D.polygon(s, colors[-1] if base else C["muted"], arrow)


from ..sources import path as world_path


@lru_cache(2048)
def path(start, end, obstacles):
    return tuple(map(V, world_path(start, end, obstacles)))
