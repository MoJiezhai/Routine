"""Read-only presentation adapters and shared card geometry."""

from dataclasses import dataclass
from .view import (
    LABEL,
    INK,
    WHITE,
    MINT,
    MUTED,
    TEAL,
    PAPER,
    RED,
    HAIR,
    pg,
    font,
    R,
    shapes,
    KINDS,
)
from .content import ACTIONS, GEAR, EMOTIONS, LEVELS, T, CONFIG, ENEMIES, SPECS
from .campaign import permission, compatible, EPS
from .preferences import TOOLS

GROUPS = (
    ("维持", ("eat", "sleep", "rest", "meditate")),
    ("防御", ("exercise", "play", "meditate", "study", "refuse", "accompany")),
    ("动力", ("eat", "plan", "daydream", "rest", "imagination")),
    ("支持", ("read", "study", "accompany", "clean", "shower", "refuse", "immerse")),
)
TABS = (ACTIONS, EMOTIONS, GEAR)
CHAPTERS = (("tutorial",), tuple(LEVELS))


def reset(a):
    a.category = a.offset = a.scroll = a.tab = a.slot = 0
    a.detail_id = a.card = None
    a.buttons = []
    a.viewport = None
    a.limit = 0
    a.chapter = 1 if LEVELS else 0
    a.level = 0
    a.chapters = CHAPTERS


def known(a):
    if not a.store:
        return set()
    p = a.store.profile
    result = set(p["seen"]) | set(p["unlocked"])
    if getattr(a, "s", None) and a.w.mode == "routine":
        result.update(a.store.discoveries(a.w))
    return result


def eligible(a):
    return set(KINDS) | (
        set(a.store.profile["unlocked"]) & set(ACTIONS) if a.store else set()
    )


def slots(a):
    return (
        KINDS
        if getattr(a.w, "stage", 0) or getattr(a.w, "mode", "") == "tutorial"
        else a.prefs.slots
    )


def allowed(w, k):
    if k == "imagination":
        return "OK"
    if not w.modern:
        return "OK" if k in KINDS else "LEVEL_FORBIDDEN"
    return permission(w, k)


def cost(w, k):
    return (
        f"{w.c.self_state.load:g} 理智"
        if k == "imagination"
        else f"{w.spec(k).cost:g} 能量"
    )


def select(a, k):
    a.cancel()
    a.page = ""
    a.buttons = []
    code = allowed(a.w, k)
    if code == "OK":
        a.tool = k
    else:
        a.tell(a.reason(code))


def fit(a, text, x, y, width, size=15, col=INK, b=False):
    while size > 11 and font(size, b).size(text)[0] > width:
        size -= 1
    if font(size, b).size(text)[0] > width:
        while text and font(size, b).size(text + "…")[0] > width:
            text = text[:-1]
        text += "…"
    a.text(text, x, y, size, col, b)


def tile(a, key, rect, active=False):
    r = R(rect)
    if key:
        a.buttons.append((key, r))
    hover = key and r.collidepoint(a.mouse)
    a.box(
        r,
        "#344641" if active else MINT if hover else WHITE,
        9,
        TEAL if active else MINT if key else HAIR,
    )
    return r


def nav(a, key, r, label, enabled):
    if enabled:
        a.button(key, r, label, size=14)
    else:
        a.text(label, *R(r).center, 14, MUTED, False, "center")


def frame(a, title, subtitle):
    w = min(1120, a.W - 80)
    h = min(720, a.H - 64)
    x = (a.W - w) // 2
    y = (a.H - h) // 2
    a.screen.fill(PAPER)
    a.text(subtitle, x, y + 11, 13, TEAL, True)
    a.text(title, x, y + 48, 26, INK, True)
    a.button("dismiss", (x + w - 104, y + 12, 104, 40), "返回")
    pg.draw.line(a.screen, MINT, (x, y + 80), (x + w, y + 80))
    return x, y + 104, w, h - 104


def chapters(a):
    x, y, w, h = frame(a, "生活情境", "日常防线    /    章节选择")
    side = w * 28 // 100
    for j, levels in enumerate(a.chapters):
        v = y + j * 88
        tile(
            a,
            "tutorial" if j == 0 else "chapter/" + str(j),
            (x, v, side - 20, 76),
            a.chapter == j,
        )
        a.text(
            "序章    /    直接开始" if not j else f"章节    {j:02}",
            x + 18,
            v + 19,
            13,
            TEAL,
        )
        a.text("基础教程" if not j else "日常维护", x + 18, v + 49, 18, INK, True)
    x += side
    w -= side
    a.box((x, y, w, h - 72), WHITE, 14, HAIR)
    levels = a.chapters[a.chapter]
    k = levels[a.level] if levels else None
    l = LEVELS.get(k)
    done = a.store and k in a.store.profile["cleared"]
    a.text(
        f"情境    /    {a.level+1:02}" + ("      已通关" if done else ""),
        x + 32,
        y + 42,
        14,
        TEAL,
        True,
    )
    fit(a, l.title if l else "暂无关卡", x + 32, y + 95, w - 260, 30, INK, True)
    if l:
        for i, msg in enumerate(
            (
                f"维持活力与心情 {l.duration:g} 秒，完成最终挑战。",
                f"短暂失衡有 {l.grace:g} 秒宽限，随后进度回落。",
                "本关进食产出降低。可在详情中查看修正。",
            )
        ):
            fit(a, msg, x + 32, y + 161 + i * 38, w - 256, 16, INK if i == 0 else MUTED)
    cx = x + w - 127
    cy = y + (h - 72) // 2
    for r, col in ((94, MINT), (81, TEAL)):
        pg.draw.ellipse(
            a.screen, col, (cx - r * 0.78, cy - r * 1.34, 1.56 * r, 2.68 * r), 2
        )
    pg.draw.line(a.screen, MINT, (cx, cy - 144), (cx, cy + 144))
    for sign, col in ((-1, TEAL), (1, MUTED)):
        pg.draw.circle(a.screen, col, (cx + sign * 21, cy - 45), 14, 3)
        pg.draw.lines(
            a.screen,
            col,
            False,
            [
                (cx + sign * i, cy + j)
                for i, j in (
                    (40, 6),
                    (35, -19),
                    (19, -25),
                    (10, -10),
                    (21, 13),
                    (32, 32),
                    (21, 72),
                )
            ],
            4,
        )
        pg.draw.line(
            a.screen, col, (cx + sign * 21, cy + 13), (cx + sign * 9, cy + 70), 4
        )
    a.text("空格暂停布置   ·   拖动连接日常和行为", x + 32, y + h - 117, 14, TEAL)
    v = y + h - 48
    nav(a, "prev", (x, v, 88, 44), "上一页", a.level > 0)
    a.text(
        f"{a.level+1 if levels else 0}  /  {len(levels)}",
        x + 138,
        v + 22,
        15,
        INK,
        True,
        "center",
    )
    nav(a, "next", (x + 188, v, 88, 44), "下一页", a.level + 1 < len(levels))
    if l:
        a.button(k, (x + w - 158, v, 158, 44), "进入情境", True)
    else:
        nav(a, None, (x + w - 158, v, 158, 44), "暂不可用", False)


@dataclass(frozen=True)
class Card:
    slot: int
    image: object
    label: str | None
    rows: tuple


def card(a, i, r, seen):
    from .panels import DESCRIPTIONS

    k = TABS[a.tab][i]
    if k not in seen:
        return Card(i, shapes.glyph(k, r, True), None, ())
    rows = [DESCRIPTIONS[k]]
    if k in ACTIONS:
        s = SPECS.get(k) or getattr(a.cfg.action, k)
        rows.extend(
            (
                f"建造  {s.cost:g} 能量     生命  {s.hp:g}",
                f"启动动力  {s.min_m:g}     满效动力  {s.max_m:g}",
            )
        )
    elif k in EMOTIONS:
        s = ENEMIES.get(k) or a.cfg.anger
        rows.extend(
            (f"基础生命  {s.hp:g}     速度  {s.speed:g}", f"基础攻击  {s.damage:g}")
        )
    else:
        if k == "ordinary_plate":
            rows = [
                f"进食受到的关卡和情绪减益强度降低 {T.plate:.2%}。",
                "可预先装备，无减益时不额外增产。",
            ]
        rows.append(f"装备  {T.equip:g} 能量     替换  {T.replace:g} 能量")
        rows.append(f"卸下  {T.unequip:g} 能量     冷却  {T.cooldown:g} 秒")
    return Card(i, shapes.glyph(k, r), LABEL[k], tuple(rows))


def catalog(a):
    from .codex import catalog as draw
    draw(a)

def legacy_catalog(a):
    x, y, w, h = frame(a, "心智档案", "日常防线    /    图鉴")
    seen = known(a)
    keys = TABS[a.tab]
    for j, label in enumerate(("行为", "情绪", "配件")):
        a.button(f"tab/{j}", (x + j * 110, y, 100, 36), label, a.tab == j)
    selected = (
        a.card
        if a.card is not None
        else next((i for i, k in enumerate(keys) if k in seen), 0)
    )
    side = w * 54 // 100
    cell = side // 5
    rows = min(4, (h - 60) // 94)
    a.viewport = R(x, y + 56, side, h - 56)
    a.limit = max(0, (len(keys) + 4) // 5 - rows)
    dy = min(124, (h - 56) // rows)
    start = min(a.offset, a.limit) * 5
    for i in range(start, min(len(keys), start + 5 * rows)):
        u = x + i % 5 * cell
        v = y + 56 + (i - start) // 5 * dy
        data = card(a, i, 24, seen)
        r = tile(a, f"card/{i}", (u, v, cell - 9, dy - 9), i == selected)
        a.screen.blit(
            data.image, data.image.get_rect(center=(r.centerx, r.centery - 12))
        )
        a.text(
            data.label or "未发现",
            r.centerx,
            r.bottom - 17,
            13,
            INK if data.label else MUTED,
            False,
            "center",
        )
    if a.limit:
        a.text("滚轮浏览", x + side - 98, y + 18, 13, MUTED)
    x += side + 20
    w -= side + 20
    a.box((x, y, w, h - 8), WHITE, 15, HAIR)
    a.text(
        f"档案    /    {selected+1:02}     ·     {len(keys):02}",
        x + 24,
        y + 30,
        14,
        MUTED,
    )
    data = card(a, selected, 64, seen)
    a.screen.blit(data.image, data.image.get_rect(center=(x + w // 2, y + 137)))
    a.text(data.label or "未发现", x + w // 2, y + 246, 23, INK, True, "center")
    pg.draw.line(a.screen, MINT, (x + 32, y + 286), (x + w - 32, y + 286))
    for i, line in enumerate(data.rows or ("档案尚未公开。",)):
        fit(a, line, x + 32, y + 330 + i * 37, w - 64, 16, TEAL if i == 0 else MUTED)


def settings(a):
    x, y, w, h = frame(a, "自定义快捷栏", "设置    /    选择槽位，再选择工具")
    pool = eligible(a)
    for i, k in enumerate(a.prefs.slots):
        v = y + i * 78
        tile(a, f"slot/{i}", (x, v, 260, 68), a.slot == i)
        a.text(str(i + 1), x + 24, v + 34, 18, TEAL, True)
        if k in pool:
            a.icon(k, (x + 77, v + 34), 23)
        a.text(LABEL[k] if k in pool else "未解锁", x + 122, v + 34, 17)
    step = (w - 296) // 5
    for i, k in enumerate(k for k in TOOLS if k in pool):
        r = tile(
            a,
            "assign/" + k,
            (x + 296 + i % 5 * step, y + i // 5 * 128, step - 10, 118),
            k == a.prefs.slots[a.slot],
        )
        a.icon(k, (r.centerx, r.y + 41), 27)
        a.text(LABEL[k], r.centerx, r.y + 90, 15, INK, True, "center")
    a.button("reset", (x, y + h - 55, 154, 43), "恢复默认")
    fit(
        a,
        a.prefs.warning or "重复选择将交换两个槽位。序章始终使用默认顺序。",
        x + 190,
        y + h - 34,
        w - 200,
        15,
        RED if a.prefs.warning else MUTED,
    )


def library(a):
    from .panels import DESCRIPTIONS

    w = a.w
    y = a.area.bottom - 192
    a.viewport = R(0, y, a.area.w, 192)
    a.box(a.viewport, PAPER, 12, MINT)
    for j, (name, _) in enumerate(GROUPS):
        a.button(f"group/{j}", (14 + j * 101, y + 12, 92, 35), name, a.category == j)
    keys = [k for k in GROUPS[a.category][1] if allowed(w, k) == "OK" or k in known(a)]
    count = min(6, (a.area.w - 20) // 169)
    a.limit = max(0, len(keys) - count)
    start = min(a.offset, a.limit)
    if a.limit:
        nav(a, "back", (a.area.w - 188, y + 12, 58, 34), "向前", start > 0)
        nav(a, "more", (a.area.w - 124, y + 12, 58, 34), "向后", start < a.limit)
    a.button("dismiss", (a.area.w - 58, y + 12, 44, 35), "×")
    if not keys:
        a.text("当前没有已公开的工具", 22, y + 115, 16, MUTED)
    step = (a.area.w - 20) // count
    for j, k in enumerate(keys[start : start + count]):
        code = allowed(w, k)
        ok = code == "OK"
        r = tile(a, "pick/" + k if ok else None, (14 + step * j, y + 58, step - 8, 121))
        a.icon(k, (r.x + 34, r.y + 34), 21)
        a.text(LABEL[k], r.x + 68, r.y + 34, 16, INK, True)
        fit(
            a,
            DESCRIPTIONS.get(k, "闭合后成为日常"),
            r.x + 12,
            r.y + 72,
            r.w - 24,
            13,
            MUTED,
        )
        fit(
            a,
            cost(w, k) if ok else a.reason(code),
            r.x + 12,
            r.y + 99,
            r.w - 24,
            14,
            TEAL if ok else RED,
        )


def rows(a, n, detail):
    from .campaign import targets, eat_factor, shares
    from .panels import DESCRIPTIONS
    from math import exp, dist

    w = a.w
    k = n.kind
    i = n.id
    if k in EMOTIONS or k == "broken":
        return a.inspect(n)
    d = w.data[i] if w.modern else {}
    gear = d.get("gear")
    if n.hub:
        lines = a.inspect(n)[:4]
        if detail:
            lines += [
                "链路   " + (" → ".join(map(str, n.chain)) or "空"),
                f"末端动力   {n.out:.2f}",
            ]
            if w.modern and k == "daily":
                lines.append(
                    f"分配权重   {shares(w,[h for h in w.hubs if h.kind=='daily'])[i]:.1%}"
                )
    else:
        s = w.spec(k)
        b = w.ledger.get(i, {}) if w.modern else {}
        spent = b.get("fixed", 0) + n.cost if w.modern else n.inp - n.out
        lines = [
            f"生命 {n.hp:.1f}/{s.hp:g}   效率 {n.eff:.1%}",
            f"输入 {n.inp:.1f}   耗 {spent:.1f}   输出 {n.out:.1f}",
        ]
        if k == "eat":
            f = eat_factor(w, n, "energy_factor") if w.modern else 1
            income = (
                s.energy_per_second
                * n.eff
                * f
                * (0.8 + w.state.vit / 400 if w.modern else 1)
            )
            lines.append(f"每秒产出   {income:.2f} 能量")
            if detail and w.mode in LEVELS:
                lines.append(f"关卡  能量×{f:g}  活力×{eat_factor(w,n,'vit_factor'):g}")
        elif k == "sleep":
            lines.append(
                f"理智 +{n.eff*s.san_bonus:.2f}"
                + ("   缓解链路疲劳" if w.modern and n.eff else "")
            )
        elif k in ("exercise", "meditate", "study", "play"):
            power = s.damage * n.eff * (0.8 + w.state.strength / 400 if w.modern else 1)
            lines.append(
                f"单次伤害 {power:.2f}   射程 {s.attack_range:g}"
                + ("  专精前" if k == "study" else "")
            )
            if k == "play":
                lines.append(
                    ("已授权" if i in getattr(w, "authorized", ()) else "未授权")
                    + f"   需要 {T.play_cost:g} 能量 / 秒"
                )
            if detail:
                lines.append(
                    f"间隔 {s.attack_interval:g} 秒   冷却 {max(0,n.ready-w.time):.1f} 秒"
                )
                for name, xp in d.get("xp", {}).items():
                    lines.append(
                        f"{LABEL[name]}   经验 {xp:g}   伤害 {power*(1+T.study_gain*(1-exp(-xp/T.study_scale))):.2f}"
                    )
        elif k in ("plan", "daydream"):
            ids = targets(w, n) if w.modern else ([n.target] if n.target else [])
            vals = (
                w.projections.get(i, {})
                if w.modern
                else dict([w.committed[i]]) if i in w.committed else {}
            )
            lines.append(f"目标 {len(ids)}   已投射 {sum(vals.values()):.2f}")
            if detail:
                lines.extend(
                    f"{LABEL[w.nodes[j].kind]} #{j}   {vals.get(j,0):.2f}"
                    for j in ids
                    if j in w.nodes
                )
        elif k == "read":
            lines.append(
                f"增益  {LABEL[d['selected']]}   剩余 {d['until']-w.time:.1f} 秒"
                if d["selected"] and d["until"] > w.time and n.owner
                else "暂无有效增益"
            )
            if detail:
                lines.append(f"下次抽样冷却  {max(0,d['due']-w.time):.1f} 秒")
        elif k == "rest":
            lines.append(
                f"伤害恢复 {T.rest_heal*n.eff:.2f} / 秒   "
                + ("减缓疲劳" if n.owner else "未连接")
            )
        elif k == "refuse":
            lines.append(f"额外自修复 {T.refuse_regen*n.eff:.2f} / 秒")
        elif k == "accompany":
            lines.append("保护同链新目标" if n.eff else "保护未生效")
        elif k == "clean":
            lines.append(f"残骸清理加速 +{T.clean_rate*n.eff:.0%}")
        elif k == "shower":
            lines.append(
                f"减益缓和 {T.shower:.0%}"
                if n.owner and d["previous"]
                else "缓和未生效"
            )
        if w.modern and w.field_state is not None:
            from .content import FIELDS, RULES
            from .fields import sample

            vals = b.get("field_values") or sample(w.field_state, n.pos)
            names = dict(
                activation="激活",
                attention="注意",
                structure="结构",
                orientation="取向",
            )
            if k == "immerse":
                status = {
                    "WAITING_FIELD": "场强不足",
                    "WAITING_MOTIVATION": "动力不足",
                    "RUNNING": "运行中",
                }.get(b.get("status"), "未连接")
                axis = max(vals, key=lambda a: abs(vals[a]))
                lines.extend(
                    [
                        f"{status}   目标 +{w.motivation_bonus_by_node.get(i,0):.2%}",
                        f"{names.get(axis,axis)} {vals[axis]:+.2f}   绝对值需 >{RULES.threshold:.2f}",
                    ]
                )
            if detail:
                spec = FIELDS["actions"].get(k, {})
                lines.append(
                    f"消耗系数 ×{b.get('field_cost_mul',1):.2f}  效率 ×{b.get('field_eff_mul',1):.2f}"
                )
                for axis, v in vals.items():
                    prefer = spec.get("prefer", {}).get(axis, 0)
                    emit = spec.get("emit", {}).get(axis, 0)
                    sign = lambda x: "+" if x > 0 else "−" if x < 0 else "·"
                    source = (
                        "消解"
                        if axis in spec.get("neutralize", {})
                        else "激发" + sign(emit)
                    )
                    pref = "双向" if k == "immerse" else sign(prefer)
                    lines.append(
                        f"{names.get(axis,axis)} {v:+.2f}   偏好{pref}   {source}"
                    )
        if detail:
            if k in ("clean", "read", "shower"):
                lines.append(f"作用半径  {s.attack_range:g}")
            lines.extend(
                [DESCRIPTIONS[k], f"所属  #{n.owner or '—'}    基础门槛  {s.min_m:g}"]
            )
            if b:
                lines.extend(
                    (
                        f"基础效率  {b['base']:.1%}   阅读 +{b['gain']:.1%}",
                        f"真实动力  {b['real_in']:.2f} → {b['real_out']:.2f}",
                        f"虚拟动力  {n.inp-b['real_in']:.2f} → {n.out-b['real_out']:.2f}",
                        f"固定消耗  {b['fixed']:.2f}   变动 {n.cost:.2f}",
                    )
                )
                if b["stacks"]:
                    left = sum(j == i and until > w.time for j, until in w.effects)
                    lines.append(f"悲伤 {b['stacks']-left} 层    失望 {left} 层")
                    count = sum(
                        m.kind == "shower"
                        and m.owner
                        and bool(w.data[m.id]["previous"])
                        and dist(m.pos, n.pos) <= w.spec("shower").attack_range
                        for m in w.nodes.values()
                    )
                    from .campaign import efficiency_factor

                    final = 1 - efficiency_factor(w, n, count)
                    lines.append(f"每层减益  −{T.sadness:.2%} → −{final:.2%}")
                    if count:
                        lines.append(f"淋浴缓和  {1-(1-T.shower)**count:.1%}")
                if b["taken"]:
                    lines.append(f"分心吸取  {b['taken']:.2f}")
                if k == "rest":
                    lines.append(f"恢复动力  {b['recovery']:.2f}")
                if k in ("plan", "daydream"):
                    lines.append(f"投射支付 {b['paid']:.2f}   加成 {b['bonus']:.2f}")
    if detail and gear:
        lines += [
            LABEL[gear] + "   " + DESCRIPTIONS[gear],
            f"配件冷却   {max(0,d['cool']-w.time):.1f} 秒",
        ]
        if gear == "ordinary_plate":
            lines.append(f"减益缓和  {T.plate:.2%}")
            if no_debuff(w, n):
                lines.append("当前无减益，受减益时生效")
        if gear == "habit":
            lines.append(f"熟练时长 {d['habit']:.1f} 秒")
        if gear == "reserve":
            lines.append(f"份额系数 {d['reserve']:.2f}")
        if gear == "phone":
            lines.append(f"额外动力消耗 {T.phone_cost if d['phone'] else 0:g}")
    return lines


def inspector(a, n, x, y):
    w = a.w
    detail = a.prefs.mode == "detail"
    a.icon(n.kind, (x + 18, y + 20), 18)
    a.text(LABEL[n.kind], x + 48, y + 18, 17, INK, True)
    a.text(f"#{n.id}", x + 212, y + 18, 13, MUTED, False, "midright")
    end = a.area.bottom - 156
    node = n.id in w.nodes
    if node:
        for j, (mode, name) in enumerate((("compact", "简洁"), ("detail", "详细"))):
            a.button(mode, (x + 86 * j, y + 46, 80, 28), name, mode == a.prefs.mode, 13)
        a.text(
            "枢纽" if n.hub else "运行" if n.eff else "待机" if n.owner else "断开",
            x + 180,
            y + 60,
            13,
            TEAL,
        )
    if node and w.modern:
        k = w.data[n.id]["gear"]
        r = tile(a, "equipment", (x, end, 111, 33))
        if k:
            a.icon(k, (r.x + 17, r.centery), 13)
        a.text(
            LABEL.get(k, "配件   +"), r.x + (37 if k else 21), r.centery, 14, TEAL, True
        )
    if n.kind == "plan" and n.target:
        a.button("clear", (x + 117, end, 102, 33), "取消投射", size=14)
    if n.kind == "imagination":
        a.button("close", (x + 117, end, 102, 33), "闭合成日常", size=14)
    top = y + (88 if node else 58)
    data = []
    lines=list(rows(a,n,detail))
    if node and w.pte:
        from .space import inspect
        sample=inspect(w,n.pos)
        if sample:
            lines.extend((sample[0]+" · "+sample[2],sample[3],sample[4]))
    for line in lines:
        # Keep numeric values, units and punctuation together.
        import re

        part = ""
        for token in re.findall(r"[a-zA-Z0-9+#.×%/—-]+|.", line):
            if part and font(13, False).size(part + token)[0] > 190:
                data.append(part.rstrip())
                part = ""
            part += token
        data.append(part.strip())
    visible = max(1, (end - top + 6) // 21)
    a.max_scroll = max(0, len(data) - visible)
    start = min(a.scroll, a.max_scroll)
    for j, line in enumerate(data[start : start + visible]):
        a.text(line, x, top + j * 21, 13, INK if j < 3 else MUTED)
    if a.max_scroll:
        nav(a, "up", (x + 193, top - 9, 27, 24), "▲", start > 0)
        nav(a, "down", (x + 193, end - 30, 27, 24), "▼", start < a.max_scroll)


def no_debuff(w, n):
    level = LEVELS.get(w.mode)
    return not w.ledger.get(n.id, {}).get("stacks") and (
        not level or min(level.vit_factor, level.energy_factor) >= 1
    )


def equipment(a):
    from .panels import DESCRIPTIONS

    w = a.w
    n = w.nodes[a.selected]
    d = w.data[n.id]
    current = d["gear"]
    price = T.replace if current else T.equip
    wait = max(0, d["cool"] - w.time)
    x = a.area.right - 340
    y = a.area.top + 10
    a.box((x, y, 330, a.area.h - 20), PAPER, 14, MINT)
    a.text("装备配件", x + 18, y + 30, 19, INK, True)
    a.button("dismiss", (x + 238, y + 13, 74, 34), "返回", size=14)
    a.text(
        f"{LABEL[n.kind]}    /    {LABEL.get(current,'空槽')}    ·    冷却 {wait:.1f} 秒",
        x + 18,
        y + 67,
        14,
        TEAL,
    )
    keys = [
        k
        for k in GEAR
        if compatible(w, n, k)
        and (k in known(a) or permission(w, k) == "OK" or k == current)
    ]
    if not keys:
        a.text("暂无已公开的适配物件", x + 18, y + 136, 15, MUTED)
    for j, k in enumerate(keys):
        code = permission(w, k)
        reason = (
            "已装备"
            if k == current
            else (
                a.reason(code)
                if code != "OK"
                else "冷却中" if wait > EPS else "能量不足" if w.energy < price else ""
            )
        )
        r = tile(
            a,
            "gear/" + k if not reason else None,
            (x + 14, y + 92 + j * 76, 302, 70),
            current == k,
        )
        a.icon(k, (r.x + 32, r.centery), 23)
        a.text(LABEL[k], r.x + 68, r.y + 20, 15, INK, True)
        a.text(
            reason or f"{price:g} 能量",
            r.right - 14,
            r.y + 20,
            13,
            TEAL if not reason or current == k else RED,
            True,
            "midright",
        )
        fit(a, DESCRIPTIONS[k], r.x + 68, r.y + 48, 225, 13, MUTED)
    if current:
        nav(
            a,
            "gear/",
            (x + 18, a.area.bottom - 79, 160, 36),
            f"卸下   {T.unequip:g} 能量",
            wait <= EPS and w.energy >= T.unequip,
        )
    fit(
        a,
        a.notice
        or (
            "当前无减益，装备将在受到减益时生效"
            if "ordinary_plate" in keys and no_debuff(w, n)
            else "点击物件直接装备或替换"
        ),
        x + 18,
        a.area.bottom - 29,
        298,
        13,
        MUTED,
    )
