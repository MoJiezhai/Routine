"""Read-only center samples for the board inspector."""

import math
import pygame as pg
from . import fields, san_geometry
from .rendering.field_layer import PAIRS
from .terrain import S, N, C


def known(w, p):
    return bool(w.pte and tuple(map(math.floor, p)) in w.explored)


def inspect(w, p):
    if not known(w, p):
        return None
    x, y = (math.floor(v * S) for v in p)
    mask, env = w.pte.tile(x // N, y // N)
    m = mask[y % N, x % N]
    b, d, s, u, v = env[:, y % N, x % N]
    strength = max(b, d, s)
    name = ("平地", "深渊", "壁垒")[m]
    if not m and strength:
        name = ("盆地", "荒原", "敏化区")[
            (b, d, s).index(strength)
        ] + f" {strength:.0%}"
    state = w.field_state
    values = None
    if state and m != 1:
        ox, oy, grid = state
        if (
            0 <= p[0] / fields.H - ox <= grid.shape[3] - 1
            and 0 <= p[1] / fields.H - oy <= grid.shape[2] - 1
        ):
            values = fields.sample(state, p, pte=w.pte)
    h = w.pte.tide(p, w.time)
    tide = "躁动" if h > 0 else "抑郁" if h < 0 else "中性"
    speed = math.hypot(u, v)
    arrow = "→↗↑↖←↙↓↘"[round(math.atan2(v, u) * 4 / math.pi) % 8] if speed else "静止"
    san = san_geometry.contains(w, p)
    status = "地形阻挡" if m else "需核对半径与间距" if san else "不可建造"
    return (
        name,
        values,
        f"潮汐   {tide}  {h:+.2f}",
        f"漂移   {arrow}  {speed:.3f} u/s",
        "无地表" if m == 1 else f"衰减 ×{1-.5*b+1.2*d:.2f}    固性 ×{1-.45*s:.2f}",
        ("SAN 内" if san else "SAN 外") + "  ·  " + status,
    )


def panel(a, x, y):
    p = a.space_cell
    sample = inspect(a.w, p)
    if not sample:
        return
    name, values, tide, drift, coef, status = sample
    step = min(23, (a.area.bottom - 134 - y) / 10)
    a.text(f"空间检视   {p[0]}, {p[1]}", x, y + 7, 16, (215, 223, 225), True)
    for i, line in enumerate((name + "  ·  中心采样", status, coef, drift, tide), 1):
        a.text(line, x, y + 7 + i * step, 13, (169, 195, 190))
    from .codex import BOOK

    if BOOK:
        ix, iy = (math.floor(v * S) for v in p)
        mask, env = a.w.pte.tile(ix // N, iy // N)
        m = mask[iy % N, ix % N]
        soft = env[:3, iy % N, ix % N]
        terrain = ("normal", "abyss", "barrier")[m]
        if not m and soft.max() > 0:
            terrain = ("basin", "wasteland", "sensitized")[soft.argmax()]
        links = [
            "system.field",
            "terrain." + terrain,
            "system.san",
            "system.field",
            "terrain.drift",
            "terrain.tide",
        ]
        if values is not None:
            links.extend("system." + k for k in fields.AXES)
        for i, key in enumerate(links):
            cy = round(y + 7 + i * step)
            a.buttons.append(
                ("entry/" + key, pg.Rect(x, cy - int(step / 2), 222, int(step)))
            )
            a.text("›", x + 216, cy, 13, (155, 191, 176))
    if values is None:
        a.text(
            "无地表场域" if name == "深渊" else "场域未模拟", x, y + 7 + 6 * step, 13
        )
        return
    for i, k in enumerate(fields.AXES, 6):
        cy = round(y + 7 + i * step)
        value = values[k]
        label = dict(
            activation="激活", attention="注意", structure="结构", orientation="取向"
        )[k]
        a.text(label, x, cy, 13)
        for sign, col in zip((-1, 1), PAIRS[k]):
            pg.draw.line(
                a.screen,
                tuple(int(c * 0.42) for c in col),
                (x + 104, cy),
                (x + 104 + sign * 56, cy),
                4,
            )
        pg.draw.line(
            a.screen,
            PAIRS[k][int(value >= 0)],
            (x + 104, cy),
            (x + 104 + round(56 * value), cy),
            5,
        )
        pg.draw.line(a.screen, (215, 223, 225), (x + 104, cy - 5), (x + 104, cy + 5))
        a.text(f"{value:+.2f}", x + 173, cy, 13)
