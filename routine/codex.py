"""Read-only Mind Archive. Presentation data never enters the simulation."""

import json, re, math, logging
from functools import lru_cache
import pygame as pg
from .config import ROOT
from .content import T, PTE, FIELDS, RULES, LABEL
from . import archive as ui
from .view import INK, TEAL, MUTED, HAIR, WHITE, font

CATEGORIES = ("行为", "情绪", "配件", "系统", "心理地理", "设计者手记")
PREFIX = ("action", "emotion", "gear", "system", "terrain", "note")
AXES = dict(activation="激活", attention="注意", structure="结构", orientation="取向")


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate codex ID")
    return result


def load(path=ROOT / "configs/codex_zh.json"):
    data = json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique)
    tabs = [
        tuple(f"{prefix}.{k}" for k in group) for prefix, group in zip(PREFIX, ui.TABS)
    ]
    tabs.extend(
        tuple(k for k in data if k.startswith(prefix + ".")) for prefix in PREFIX[3:]
    )
    if set(data) != set().union(*tabs) or list(map(len, tabs[3:])) != [15, 9, 9]:
        raise ValueError("codex coverage")
    for k, d in data.items():
        if (
            not d["title"]
            or len(d["sections"]) != (1 if k.startswith("note.") else 3)
            or not all(isinstance(v, str) and v.strip() for v in d["sections"])
            or not set(d["links"]) <= data.keys()
        ):
            raise ValueError(k)
    return data, tabs


try:
    BOOK, TABS = load()
except (OSError, ValueError, KeyError, TypeError, AttributeError):
    logging.exception("Invalid Mind Archive resource")
    BOOK, TABS = {}, []


def visible(k, seen):
    group, name = k.split(".")
    return group in PREFIX[3:] or name in seen


def title(k):
    group, name = k.split(".")
    return LABEL[name] if group in PREFIX[:3] else BOOK[k]["title"]


def reset(a):
    a.history_codex = []
    a.body_offset = a.body_limit = 0
    a.body_rect = None


def jump(a, key):
    if key not in BOOK or not visible(key, ui.known(a)):
        return
    if a.page != "catalog":
        a.action("catalog")
    else:
        a.history_codex.append((a.tab, a.card, a.offset, a.body_offset))
    a.tab = PREFIX.index(key.split(".")[0])
    a.card = TABS[a.tab].index(key)
    a.offset = max(0, a.card - 3) if a.tab >= 3 else 0
    a.body_offset = 0
    a.buttons = []


def numbers(k, seen):
    name = k.split(".")[1]
    if k.startswith("action."):
        for key, label in (
            ("prefer", "偏好权重"),
            ("emit", "场域释放"),
            ("neutralize", "中和强度"),
        ):
            values = FIELDS["actions"].get(name, {}).get(key, {})
            if values and not (name == "immerse" and key == "prefer"):
                yield label + "  " + "  ".join(
                    f"{AXES[axis]} {v:+g}" for axis, v in values.items()
                )
    if k.startswith("system.") and name in AXES:
        axis = FIELDS["axes"][name]
        yield f"扩散 {axis['diffusion']:g}    回归速率 {axis['relaxation']:g}"
        for direction, label in ((1, "正向偏好"), (-1, "负向偏好")):
            items = []
            for action, spec in FIELDS["actions"].items():
                weight = spec.get("prefer", {}).get(name, 0)
                if action in seen and action != "immerse" and weight * direction > 0:
                    items.append(f"{LABEL[action]} {weight:+g}")
            if items:
                yield label + "  " + "、".join(items)
    extra = {
        "system.loss": f"只计算长度时，每单位保留 {math.exp(-PTE.length_loss):.2%}。穿墙每单位再乘 {math.exp(-PTE.wall_loss):.2%}。潮汐损耗系数 {PTE.tide_loss:g}，按沿途强度累计。",
        "terrain.barrier": f"场域渗透率 {PTE.permeability:.0%}。隔板阻挡潮汐，流带可以穿过。",
        "terrain.tide": f"传播距离上限 {PTE.tide_reach:g}（按地形代价计算）。效率修正上限 ±{PTE.eff_gain:.0%}，净值低于 −{PTE.threshold:g} 时造成伤害。",
        "system.field": f"完全适配时，消耗降低 {RULES.discount:.0%}，效率提高 {RULES.eff_bonus:.0%}。完全相反时，消耗增加 {RULES.penalty:.0%}，效率降低 {RULES.eff_penalty:.0%}。",
        "action.immerse": f"取四轴绝对值中的最大值，须超过 {RULES.threshold:g}。单节点对真实动力目标的增幅上限为 {RULES.max_bonus:.0%}。",
        "action.read": f"基础增幅 {T.read_gain:.0%}，乘以阅读效率，持续 {T.read_duration:g} 秒。",
        "gear.mirror": f"反射实际损失的 {T.mirror:.0%}，潮汐伤害不触发。",
        "gear.phone": f"每 {T.phone_period:g} 秒判定一次，概率 {T.phone_chance:.0%}，额外消耗 {T.phone_cost:g} 动力。",
        "gear.sticky_notes": f"计划最多指定 {T.targets} 个目标。",
        "emotion.fatigue": f"负荷累积超过 {T.fatigue_safe:g} 后产生压力。睡眠与休息会促进恢复。",
        "emotion.monotony": f"同一链内，同类行为超过 {T.repeat_safe:g} 个的部分计入重复压力。",
    }
    if k in extra:
        yield extra[k]


@lru_cache(1024)
def wrap(text, width, size):
    measure = font(size, False).size
    lines = []
    for para in text.splitlines():
        line = ""
        for word in re.findall(r"[a-zA-Z0-9+.%/−×-]+|.", para):
            if line and measure(line + word)[0] > width:
                if word in "。，、！？；：）》】”" or line[-1] in "（《【“":
                    lines.append(line[:-1])
                    line = line[-1]
                else:
                    lines.append(line.rstrip())
                    line = ""
            line += word
        lines.append(line)
    return lines


def catalog(a):
    if not BOOK:
        return ui.legacy_catalog(a)
    if not hasattr(a, "body_offset"):
        reset(a)
    x, y, w, h = ui.frame(
        a,
        "心智档案",
        "日常防线    /    图鉴     ·     游戏中的心理机制为设计隐喻，不用于现实诊断。",
    )
    seen = ui.known(a)
    keys = TABS[a.tab]
    if a.card is None:
        a.card = next((i for i, k in enumerate(keys) if visible(k, seen)), 0)
    key = keys[a.card]
    side = int(w * 0.45)
    for j, label in enumerate(CATEGORIES):
        a.button(
            f"tab/{j}",
            (x + j % 3 * (side // 3), y + j // 3 * 40, side // 3 - 6, 34),
            label,
            a.tab == j,
            14,
        )
    obj = a.tab < 3
    cols = 5 if obj else 1
    rows = 4 if obj else max(1, (h - 86) // 43)
    dy = (h - 86) // rows
    cell = side // cols
    a.viewport = pg.Rect(x, y + 84, side, h - 84)
    a.limit = max(0, math.ceil(len(keys) / cols) - rows)
    a.offset = min(a.limit, a.offset)
    for i in range(a.offset * cols, min(len(keys), (a.offset + rows) * cols)):
        r = ui.tile(
            a,
            f"card/{i}",
            (
                x + i % cols * cell,
                y + 84 + (i // cols - a.offset) * dy,
                cell - 7,
                dy - 5,
            ),
            i == a.card,
        )
        if obj:
            item = ui.card(a, i, min(23, (dy - 32) // 2), seen)
            a.screen.blit(
                item.image, item.image.get_rect(center=(r.centerx, r.centery - 10))
            )
            a.text(
                item.label or "未发现",
                r.centerx,
                r.bottom - 15,
                13,
                INK if item.label else MUTED,
                False,
                "center",
            )
        else:
            a.text(f"{i+1:02}", r.x + 12, r.centery, 13, TEAL)
            a.text(title(keys[i]), r.x + 46, r.centery, 14, INK, i == a.card)
    if a.limit:
        pg.draw.line(
            a.screen,
            TEAL,
            (x + side - 3, y + 84 + a.offset * dy),
            (x + side - 3, y + 84 + (a.offset + 1) * dy),
            2,
        )
    x += side + 16
    w -= side + 16
    a.box((x, y, w, h), WHITE, 13, HAIR)
    opened = visible(key, seen)
    if obj:
        item = ui.card(a, a.card, 21, seen)
        a.screen.blit(item.image, item.image.get_rect(center=(x + 36, y + 35)))
    tx = x + (70 if obj else 20)
    a.text(
        f"{CATEGORIES[a.tab]}    /    {a.card+1:02} · {len(keys):02}",
        tx,
        y + 19,
        12,
        TEAL,
        True,
    )
    a.text(title(key) if opened else "未发现", tx, y + 46, 18, INK, True)
    if a.history_codex:
        a.button("codex-back", (x + w - 88, y + 13, 76, 28), "上篇", size=13)
    rect = a.body_rect = pg.Rect(x + 19, y + 76, w - 38, h - 93)
    data = BOOK[key]
    parts = data["sections"]
    blocks = []
    if not opened:
        blocks = [("", "档案尚未公开。")]
    elif a.tab == 5:
        blocks = [("", parts[0])]
    else:
        blocks = [("机制", parts[0])]
        stats = list(item.rows[1:]) if obj else []
        stats += list(numbers(key, seen))
        if stats:
            blocks.append(("当前参数", chr(10).join(stats)))
        blocks.extend(zip(("策略", "设计阐释"), parts[1:]))
    links = [k for k in data["links"] if visible(k, seen)] if opened else []
    layout = []
    v = 10
    for label, body in blocks:
        if label:
            layout.append((v, label, True))
            v += 25
        for line in wrap(body, rect.w - 12, 15):
            layout.append((v, line, False))
            v += 24
        v += 12
    if links:
        layout.append((v, "相关条目", True))
        v += 21
    a.body_limit = max(0, v + len(links) * 36 - rect.h)
    a.body_offset = min(a.body_offset, a.body_limit)
    top = rect.top - a.body_offset
    clip = a.screen.get_clip()
    a.screen.set_clip(rect)
    for offset, line, heading in layout:
        a.text(
            line,
            rect.left,
            top + offset,
            14 if heading else 15,
            TEAL if heading else INK,
            heading,
        )
    for k in links:
        r = pg.Rect(rect.x, top + v, rect.w - 10, 31)
        if r.colliderect(rect):
            ui.tile(a, None, r)
            a.text("›   " + title(k), r.x + 10, r.centery, 14, TEAL, True)
            a.buttons.append(("entry/" + k, r.clip(rect)))
        v += 36
    a.screen.set_clip(clip)
    if a.body_limit:
        height = max(18, rect.h**2 // (rect.h + a.body_limit))
        pg.draw.rect(
            a.screen,
            TEAL,
            (
                rect.right + 5,
                rect.y + (rect.h - height) * a.body_offset // a.body_limit,
                3,
                height,
            ),
        )
