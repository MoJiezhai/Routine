"""Bipolar washes and sub-cell isolines, composited below the board."""

import pygame as pg
import numpy as np
from ..fields import AXES, H

PAIRS = {
    "activation": ((109, 178, 213), (229, 167, 101)),
    "attention": ((181, 144, 205), (124, 177, 229)),
    "structure": ((133, 188, 157), (151, 166, 212)),
    "orientation": ((180, 143, 201), (219, 191, 141)),
}


def wash(values):
    # Mix in premultiplied space so overlapping axes have equal priority.
    out = np.zeros((*values.shape[1:], 4), np.float32)
    for name, v in zip(AXES, values):
        for sign, color in zip((-1, 1), PAIRS.get(name, PAIRS["activation"])):
            weight = np.maximum(sign * v, 0) ** 1.28
            out[:, :, :3] += weight[:, :, None] * color
            out[:, :, 3] += weight
    total = out[:, :, 3].copy()
    out[:, :, 3] = 255 * total
    out *= (0.43 / (1 + 0.35 * total))[:, :, None]
    return np.rint(out).astype(np.uint8)


def contours(layer, v, origin, step, colors):
    x, y = origin
    a, b, c, d = v[:-1, :-1], v[:-1, 1:], v[1:, 1:], v[1:, :-1]
    lo = np.minimum(np.minimum(a, b), np.minimum(c, d))
    hi = np.maximum(np.maximum(a, b), np.maximum(c, d))
    samples = v.tolist()
    for sign, ink in zip((-1, 1), colors):
        for level in (0.16, 0.32, 0.48, 0.64, 0.80, 0.96):
            k = sign * level
            for j, i in np.argwhere((lo < k) & (hi >= k)).tolist():
                corners = (
                    samples[j][i],
                    samples[j][i + 1],
                    samples[j + 1][i + 1],
                    samples[j + 1][i],
                )
                u, t = x + i * step, y + j * step
                points = []
                for m, (dx, dy, sx, sy) in enumerate(
                    ((0, 0, 1, 0), (1, 0, 0, 1), (1, 1, -1, 0), (0, 1, 0, -1))
                ):
                    p, q = corners[m], corners[(m + 1) % 4]
                    if (p < k) != (q < k):
                        r = (k - p) / (q - p)
                        points.append(
                            (u + (dx + r * sx) * step, t + (dy + r * sy) * step)
                        )
                if len(points) == 4 and (sum(corners) / 4 < k) != (corners[0] < k):
                    points = points[1:] + points[:1]
                for start, end in zip(points[::2], points[1::2]):
                    pg.draw.aaline(layer, (*ink, round(62 + 55 * level)), start, end)


def draw(view, state):
    ox, oy, data = state
    step = view.scale * H
    rect = view.area
    x, y = view.xy((ox * H, (oy + data.shape[-2] - 1) * H))
    i = max(0, int((rect.left - x) / step) - 2)
    j = max(0, int((rect.top - y) / step) - 2)
    right = int((rect.right - x) / step) + 3
    bottom = int((rect.bottom - y) / step) + 3
    if right <= i or bottom <= j:
        return
    values = data[0, :, ::-1, :][:, j:bottom, i:right]
    _, h, w = values.shape
    if min(h, w) < 2:
        return
    x += i * step
    y += j * step
    # SDL smoothscale maps the first and last samples to the image edges.
    tile = pg.image.frombuffer((wash(values)*getattr(view,"weights",(1,)*6)[2]).astype("u1").tobytes(), (w, h), "RGBA")
    size = round((w - 1) * step), round((h - 1) * step)
    view.screen.blit(
        pg.transform.smoothscale(tile, size),
        (round(x), round(y)),
        special_flags=pg.BLEND_PREMULTIPLIED,
    )
    lines = pg.Surface(rect.size, pg.SRCALPHA)
    for name, v in zip(AXES, values):
        contours(
            lines,
            v,
            (x - rect.left, y - rect.top),
            step,
            PAIRS.get(name, PAIRS["activation"]),
        )
    lines.set_alpha(round(255*getattr(view,"weights",(1,)*6)[3]))
    view.screen.blit(lines, rect)

