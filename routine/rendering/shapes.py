import pygame as pg
from math import tau, cos, sin

D = pg.draw
V = pg.Vector2
from . import PALETTE as palette
from . import atlas
from collections import OrderedDict

ink = palette["ink"]
cache = OrderedDict()
cache_bytes = 0


def draw(s, k, p, r, c, t=0, active=False, shot=None):
    image = sprite(k, r, c, t, active, shot)
    s.blit(image, image.get_rect(center=p))


def clear():
    global cache_bytes
    cache.clear()
    cache_bytes = 0


def glyph(k, r, hidden=False):
    return sprite(k, r, atlas.color(k), hidden=hidden)


def sprite(k, r, c, t=0, active=False, shot=None, hidden=False):
    if k not in atlas.registry:
        raise KeyError(k)
    global cache_bytes
    r = max(2, int(r))
    frame = (
        int(t * 12) % 269
        if k == "daily"
        else (
            int(t * 10) % 63
            if k == "sleep" and active
            else (
                int(t * 4) % 3
                if k == "eat" and active
                else int(t * 5) % 5 if k == "plan" and active else 0
            )
        )
    )
    key = (k, r, c, frame, active, hidden)
    if shot is None and key in cache:
        image = cache[key]
        cache.move_to_end(key)
    else:
        factor = palette["supersample"]
        size = 2 * r + 6
        tmp = pg.Surface((size * factor,) * 2, pg.SRCALPHA)
        phase = frame / {"daily": 12, "sleep": 10, "eat": 4, "plan": 5}.get(k, 1)
        paint(tmp, k, tmp.get_rect().center, r * factor, c, phase, active, shot, r)
        image = pg.transform.smoothscale(tmp, (size, size))
        if hidden:
            # Flood from the transparent exterior. All enclosed holes become solid.
            mask = pg.mask.from_surface(image, 32)
            mask.invert()
            outside = mask.connected_component((0, 0))
            outside.invert()
            image = outside.to_surface(
                setcolor=palette["silhouette"], unsetcolor=(0, 0, 0, 0)
            )
        cost = image.get_pitch() * size
        if shot is None and cost <= palette["cache_bytes"]:
            while cache and (
                len(cache) >= palette["cache_entries"]
                or cache_bytes + cost > palette["cache_bytes"]
            ):
                _, old = cache.popitem(last=False)
                cache_bytes -= old.get_pitch() * old.get_height()
            cache[key] = image
            cache_bytes += cost
    return image


def paint(s, k, p, r, c, t, active, shot, px):
    p = V(p)
    r = max(2, int(r))
    w = max(1, round(r * 0.105))

    def pt(x, y):
        return p + V(x, y) * r

    def polar(a, d=1):
        return pt(cos(a) * d, sin(a) * d)

    def poly(n, angle=0):
        q = [polar(angle + tau * i / n) for i in range(n)]
        D.polygon(s, palette["entity"], q)
        D.polygon(s, ink, q, w)
        if px >= 16:
            D.polygon(
                s, palette["major"], [p + (v - p) * 0.81 for v in q], max(1, w // 3)
            )

    box = pg.Rect(0, 0, r * 2, r * 2)
    box.center = p
    if k not in (
        "anger",
        "daily",
        "eat",
        "sleep",
        "exercise",
        "plan",
        "imagination",
        "broken",
    ):
        return atlas.plate(s, k, p, r, px)
    ink = c
    base = palette["entity"]
    if k == "anger":
        # A faceted brow, compressed jaw and two planes of reflected light.
        shell = [
            pt(x, y)
            for x, y in [
                (-0.98, -0.14),
                (-0.78, -0.68),
                (-0.26, -0.97),
                (0.36, -0.93),
                (0.83, -0.57),
                (0.99, 0.12),
                (0.66, 0.78),
                (0.02, 0.99),
                (-0.66, 0.75),
            ]
        ]
        D.polygon(s, c, shell)
        D.polygon(s, palette["danger"], shell, max(1, w // 2))
        if px < 5:
            return
        D.polygon(
            s,
            palette["face"],
            [
                pt(-0.79, 0.43),
                pt(-0.26, 0.72),
                pt(0.35, 0.71),
                pt(0.83, 0.37),
                pt(0.65, 0.75),
                pt(0, 0.96),
                pt(-0.64, 0.73),
            ],
        )
        dark = palette["background"]
        for sign in (-1, 1):
            D.lines(
                s,
                dark,
                False,
                [
                    pt(sign * 0.68, -0.44),
                    pt(sign * 0.17, -0.13),
                    pt(sign * 0.08, -0.15),
                ],
                max(2, round(r * 0.17)),
            )
            D.circle(s, dark, pt(sign * 0.37, 0.05), r * 0.14)
            if px >= 14:
                D.circle(s, palette["ink"], pt(sign * 0.33, 0.02), r * 0.04)
        D.lines(
            s,
            dark,
            False,
            [pt(-0.36, 0.50), pt(-0.16, 0.34), pt(0.16, 0.34), pt(0.36, 0.50)],
            max(2, round(0.13 * r)),
        )
        if px >= 18:
            D.line(s, palette["crest"], pt(-0.51, -0.71), pt(-0.18, -0.81), w // 2)
    elif k == "eat":
        poly(6)
        if px < 7:
            return
        for i in range(3):
            y = 0.31 * (1 - i)
            D.line(
                s,
                palette["ink"] if active and int(t * 4) % 3 == i else ink,
                pt(-0.38, y),
                pt(0.38, y),
                w * 2,
            )
    elif k in ("sleep", "plan"):
        d = r // 2 if k == "sleep" else 2
        D.rect(s, base, box, 0, d)
        D.rect(s, ink, box, w, d)
        if px < 7:
            return
        if px >= 16:
            D.rect(s, palette["major"], box.inflate(-3 * w, -3 * w), max(1, w // 3), d)
        if k == "sleep":
            D.circle(s, ink, p, r * (0.55 + 0.04 * sin(2 * t) * active))
            D.circle(s, base, pt(0.23, -0.17), r * 0.48)
        else:
            for i, (x, y) in enumerate([(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)]):
                D.circle(
                    s,
                    palette["ink"] if active and int(t * 5) % 5 == i else ink,
                    pt(x * 0.47, y * 0.47),
                    max(1, r // 7),
                )
    elif k == "exercise":
        poly(4)
        if px < 7:
            return
        v = V(1, -1).normalize()
        if shot is not None and shot.length_squared():
            v = shot
        D.line(s, ink, p, p + v * r * 0.98, w * 3)
        D.circle(s, ink, p, 0.43 * r)
        D.circle(s, base, p, 0.21 * r)
    else:
        daily = k == "daily"
        broken = k == "broken"
        n = 4 if daily else 3 if broken else 10
        col = (
            palette["accent"]
            if daily
            else palette["muted"] if broken else palette["projection"]
        )
        D.circle(s, base, p, r * 0.92)
        for i in range(n):
            a = tau * i / n + (t * 0.28 if daily else 0.14)
            atlas.sector(
                s, col, p, r, r - 2 * w, a, tau / n * (0.94 if daily else 0.64)
            )
        if daily and px > 28:
            for i in range(24):
                a = i * tau / 24 + t * 0.28
                D.line(s, col, polar(a, 0.60), polar(a, 0.71), max(2, w // 3))
            for i in range(4):
                D.circle(s, ink, polar(i * tau / 4, 0.86), w)
        if broken:
            D.circle(s, palette["background"], p, r * 0.52)
            D.lines(
                s,
                c,
                False,
                [pt(0.22, -0.65), pt(-0.12, 0.01), pt(0.17, 0.05), pt(-0.22, 0.67)],
                w,
            )
        else:
            D.polygon(
                s,
                col,
                [
                    polar(i * tau / 8, 0.49 if i % 2 == 0 else 0.32 if daily else 0.14)
                    for i in range(8)
                ],
            )
