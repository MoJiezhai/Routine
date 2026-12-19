"""World-anchored materials, survey fog and camera-only overview."""

from functools import lru_cache
from math import floor, ceil, sin
import numpy as np
import pygame as pg


def image(data):
    return pg.image.frombuffer(
        data[::-1].astype("u1").tobytes(), data.shape[:2][::-1], "RGBA"
    )


@lru_cache(48)
def material(pte, i, j):
    mask, env = pte.tile(i, j)
    r = pte.rng(i, j, "grains")
    layer = pg.Surface((256, 256), pg.SRCALPHA)
    for _ in range(4200):
        x, y = r.randrange(256), r.randrange(256)
        a, b, c = env[:3, y // 4, x // 4]
        p = x, 255 - y
        if a > 0.05:
            pg.draw.circle(layer, (146, 176, 169, int(78 * a)), p, r.choice([0, 1, 1]))
        elif b > 0.05 and r.random() < 0.18:
            pg.draw.line(layer, (192, 177, 151, int(38 * b)), p, (x + 4, 254 - y))
        elif c > 0.05 and r.random() < 0.42:
            pg.draw.lines(
                layer,
                (189, 190, 188, int(56 * c)),
                False,
                [p, (x + 1, 253 - y), (x + 3, 254 - y)],
            )
    # Sample the neighboring cells at the tile boundary for consistent side lighting.
    halo = np.block(
        [[pte.tile(i + u, j + v)[0] for u in (-1, 0, 1)] for v in (-1, 0, 1)]
    )[62:130, 62:130]
    rgba = np.zeros((64, 64, 4))
    for k, colors in [
        (1, [(11, 17, 21), (36, 49, 55), (70, 86, 92)]),
        (2, [(152, 165, 158), (124, 142, 137), (97, 117, 114)]),
    ]:
        rgba[mask == k] = (*colors[0], 255)
        for d in (2, 1):
            rim = np.logical_or.reduce(
                [
                    np.roll(halo, s * d, axis)[2:-2, 2:-2] != k
                    for s in (-1, 1)
                    for axis in (0, 1)
                ]
            )
            rgba[(mask == k) & rim] = (*colors[3 - d], 255)
        if k == 2:
            rgba[(mask == 2) & (halo[3:-1, 2:-2] != 2)] = (172, 185, 175, 255)
    return layer, image(rgba)


@lru_cache(32)
def scaled(pte, i, j, size):
    a, b = material(pte, i, j)
    return pg.transform.smoothscale(a, size), pg.transform.smoothscale(b, size)


def tiles(view, w):
    seen = {(x // 8, y // 8) for x, y in w.explored}
    for i, j in sorted(seen):
        a, b = view.xy((8 * i, 8 * j + 8)), view.xy((8 * i + 8, 8 * j))
        rect = pg.Rect(
            round(a.x), round(a.y), round(b.x) - round(a.x), round(b.y) - round(a.y)
        )
        if rect.colliderect(view.area):
            yield i, j, rect


def draw(view, w, hard):
    for i, j, rect in tiles(view, w):
        surf = view.screen
        surf.blit(scaled(w.pte, i, j, rect.size)[hard], rect)
        if not hard:
            pos, neg = w.pte.water(i, j, w.time)
            if pos.any() or neg.any():
                y, x = np.mgrid[:64, :64]
                x, y = x + i * 64, y + j * 64
                clock = 0 if view.low else w.time
                for depth, color, freq in (
                    (pos, (202, 53, 105), 2.2),
                    (neg, (12, 168, 159), 0.72),
                ):
                    if not depth.any():
                        continue
                    # Warm broken ripples and cool diagonal streaks share world coordinates.
                    if depth is pos:
                        phase = y + 1.4*np.sin(x*.32 + y*.08) - clock*1.4
                        gaps = np.cos(x*.39 + y*.7) > -.55
                        ink = (255, 132, 178)
                    else:
                        phase = y + .55*x + .6*np.sin(x*.19) + clock*.85
                        gaps = np.sin(x*.28 - y*.15) > -.62
                        ink = (79, 255, 232)
                    crest = np.maximum(0, np.cos(phase*1.32))**3 * gaps
                    rgba = np.empty((64, 64, 4))
                    rgba[:, :, :3] = color + crest[:,:,None]*(np.array(ink)-color)
                    rgba[:, :, 3] = np.minimum(1, depth*1.6)**.7 * (70 + 130*crest)
                    surf.blit(pg.transform.smoothscale(image(rgba), rect.size), rect)
        elif getattr(view, "show_drift", True):
            mask, env = w.pte.tile(i, j)
            for y in range(3, 64, 6):
                for x in range(3, 64, 6):
                    u, v = env[3:, y, x]
                    if mask[y, x] or abs(u) + abs(v) < 0.008:
                        continue
                    p = view.xy((i * 8 + x / 8, j * 8 + y / 8))
                    d = pg.Vector2(u, -v) * view.scale * 4
                    p += d * (0 if view.low else 0.5 * sin(w.time + x + y))
                    pg.draw.aaline(surf, (82, 108, 108), p, p + d)
                    pg.draw.circle(surf, (108, 135, 133), p + d, 1)


def overlay(view, w):
    # One soft edge per survey cell. Hide all layers outside explored ground.
    key = (w.explored, view.area.size, tuple(view.camera), view.scale, w.pte)
    if getattr(view, "fog_key", None) != key:
        fog = pg.Surface(view.area.size, pg.SRCALPHA)
        fog.fill((29, 34, 39, 255))
        for x, y in w.explored:
            p = view.xy((x, y + 1)) - view.area.topleft
            fog.fill(
                (0, 0, 0, 0),
                (floor(p.x), floor(p.y), ceil(view.scale) + 1, ceil(view.scale) + 1),
            )
        size = tuple(max(1, n // 10) for n in fog.get_size())
        view.fog = pg.transform.smoothscale(
            pg.transform.smoothscale(fog, size), fog.get_size()
        )
        view.fog_key = key
    view.screen.blit(view.fog, view.area)
    rect = pg.Rect(view.area.right - 154, view.area.bottom - 122, 144, 112)
    z = 48 / max(7, max((max(abs(x), abs(y)) for x, y in w.explored), default=1) + 1)
    view.overview = (rect, z)

    def xy(p):
        return rect.centerx + p[0] * z, rect.centery - p[1] * z

    s = view.screen
    clip = s.get_clip()
    s.set_clip(rect)
    if getattr(view, "map_key", None) != (w.pte, w.explored):
        s.fill((22, 29, 32), rect)
        for x, y in w.explored:
            pg.draw.rect(s, (53, 64, 68), (*xy((x, y + 1)), ceil(z), ceil(z)))
        for x, y in w.explored:
            m = w.pte.tile(x // 8, y // 8)[0]
            a, b = x % 8 * 8, y % 8 * 8
            for v, u in np.argwhere(m[b : b + 8 : 2, a : a + 8 : 2]):
                pg.draw.rect(
                    s,
                    (9, 14, 18) if m[b + 2 * v, a + 2 * u] == 1 else (164, 179, 170),
                    (*xy((x + u / 4, y + (v + 1) / 4)), ceil(z / 4), ceil(z / 4)),
                )
        view.map_image = s.subsurface(rect).copy()
        view.map_key = w.pte, w.explored
    else:
        s.blit(view.map_image, rect)
    if w.geometry:
        for loop in w.geometry.loops:
            pg.draw.aalines(s, (130, 170, 150), True, [xy(p) for p in loop])
    camera = pg.Rect(0, 0, view.area.w * z / view.scale, view.area.h * z / view.scale)
    camera.center = xy(view.camera)
    pg.draw.rect(s, (198, 183, 147), camera, 1)
    pg.draw.rect(s, (96, 115, 114), rect, 1)
    s.set_clip(clip)
