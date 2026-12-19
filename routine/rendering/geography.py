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
    return layer


@lru_cache(96)
def geometry(pte, i, j):
    import contourpy

    halo = np.block(
        [[pte.tile(i + u, j + v)[0] for u in (-1, 0, 1)] for v in (-1, 0, 1)]
    )[60:132, 60:132]
    groups = []
    for k in (1, 2):
        z = (halo == k).astype(float)
        if k == 1:
            # Mild symmetric filter within the halo, retaining the central vote.
            z = 0.64 * z + 0.09 * sum(
                np.roll(z, d, axis) for axis in (0, 1) for d in (-1, 1)
            )
        rings = []
        for path in contourpy.contour_generator(z=np.pad(z, 1)).lines(0.5):
            pts = (path[:-1] - 4.5) / 64
            if k == 1:
                pts = 0.6 * pts + 0.2 * (np.roll(pts, 1, 0) + np.roll(pts, -1, 0))
            area = abs(
                np.sum(
                    pts[:, 0] * np.roll(pts[:, 1], 1)
                    - pts[:, 1] * np.roll(pts[:, 0], 1)
                )
            )
            rings.append((area, pts))
        groups.append([pts for _, pts in sorted(rings, key=lambda x: -x[0])])
    return groups


@lru_cache(24)
def scaled(pte, i, j, size):
    factor = 2 if max(size) <= 900 else 1
    w, h = (n * factor for n in size)
    result = pg.Surface((w, h), pg.SRCALPHA)
    for rings, colors in zip(
        geometry(pte, i, j),
        (
            ((11, 17, 21), (32, 45, 50), (53, 70, 76), (99, 117, 119)),
            ((145, 162, 155), (122, 142, 137), (91, 110, 109), (173, 185, 179)),
        ),
    ):
        if not rings:
            continue
        layer = pg.Surface((w, h), pg.SRCALPHA)
        outlines = []
        for pts in rings:
            path = np.rint(pts * [w, -h] + [0, h]).astype(int).tolist()
            outlines.append(path)
            # contourpy puts higher values to the left.
            outer = (
                np.sum(
                    pts[:, 0] * np.roll(pts[:, 1], -1)
                    - pts[:, 1] * np.roll(pts[:, 0], -1)
                )
                > 0
            )
            pg.draw.polygon(layer, colors[0] if outer else (0, 0, 0, 0), path)
        alpha = pg.surfarray.array_alpha(layer)
        for width, col in zip((0.26, 0.13, 0.046), colors[1:]):
            for path in outlines:
                pg.draw.lines(layer, col, True, path, max(1, round(width * w / 8)))
        pixels = pg.surfarray.pixels_alpha(layer)
        pixels[:] = alpha
        del pixels
        result.blit(layer, (0, 0))
    return pg.transform.smoothscale(
        material(pte, i, j), size
    ), pg.transform.smoothscale(result, size)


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
        tile = scaled(w.pte, i, j, rect.size)[hard]
        if not hard and tile.get_alpha() != round(255 * view.weights[1]):
            tile.set_alpha(round(255 * view.weights[1]))
        surf.blit(tile, rect)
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
                        phase = y + 1.4 * np.sin(x * 0.32 + y * 0.08) - clock * 1.4
                        gaps = np.cos(x * 0.39 + y * 0.7) > -0.55
                        ink = (255, 132, 178)
                    else:
                        phase = y + 0.55 * x + 0.6 * np.sin(x * 0.19) + clock * 0.85
                        gaps = np.sin(x * 0.28 - y * 0.15) > -0.62
                        ink = (79, 255, 232)
                    crest = np.maximum(0, np.cos(phase * 1.32)) ** 3 * gaps
                    rgba = np.empty((64, 64, 4))
                    rgba[:, :, :3] = color + crest[:, :, None] * (np.array(ink) - color)
                    rgba[:, :, 3] = (
                        np.minimum(1, depth * 1.6) ** 0.7
                        * (70 + 130 * crest)
                        * view.weights[5]
                    )
                    surf.blit(pg.transform.smoothscale(image(rgba), rect.size), rect)
        elif view.weights[4]:
            mask, env = w.pte.tile(i, j)
            for y in range(3, 64, 6):
                for x in range(3, 64, 6):
                    u, v = env[3:, y, x]
                    if mask[y, x] or abs(u) + abs(v) < 0.008:
                        continue
                    p = view.xy((i * 8 + x / 8, j * 8 + y / 8))
                    d = pg.Vector2(u, -v) * view.scale * 4
                    p += d * (0 if view.low else 0.5 * sin(w.time + x + y))
                    ink = pg.Color(39, 47, 49).lerp((94, 127, 126), view.weights[4])
                    pg.draw.aaline(surf, ink, p, p + d)
                    pg.draw.circle(surf, ink, p + d, 1)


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
