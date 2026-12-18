"""Presentation only. Offer order and identity come from the live world."""

from .archive import fit, tile
from .content import GEAR, CONFIG, SPECS
from .view import pg, INK, TEAL, MUTED, RED, PAPER, WHITE, MINT, LABEL, shapes


def reset(a):
    a.unlocks = ()
    a.toast_left = 0
    a.reward_id = None
    a.reward_focus = -1
    a.reward_error = ""
    a.reward_start = 0
    a.consume_click = False


def committed(a, added):
    if added:
        a.unlocks += tuple(added)
        a.toast_left = 5


def begin(a):
    a.cancel()
    a.page = "reward"
    a.reward_id = a.w.offer_id
    a.reward_focus = -1
    a.reward_error = ""
    a.reward_start = pg.time.get_ticks()


def hint(a, k):
    if k in GEAR:
        return "适配  " + "、".join(
            "全部行为" if t == "action" else LABEL[t] for t in getattr(CONFIG.gear, k)
        )
    if k == "immerse":
        return f"强场生效 · {SPECS[k].cost:g} 能量"
    spec = SPECS.get(k) or getattr(a.cfg.action, k)
    return f"建造需要 {spec.cost:g} 能量"


def toast(a):
    from .panels import DESCRIPTIONS

    k = a.unlocks[0]
    a.box((16, 88, 340, 86), WHITE, 12, TEAL)
    a.icon(k, (59, 131), 29)
    a.text(
        "永久解锁    /    " + ("配件" if k in GEAR else "行为"),
        105,
        105,
        12,
        TEAL,
        True,
    )
    a.text(LABEL[k], 105, 128, 17, INK, True)
    fit(a, DESCRIPTIONS[k], 105, 154, 232, 13, MUTED)


def draw(a, keys, offer=False):
    from .panels import DESCRIPTIONS

    a.buttons = []
    shade = pg.Surface(a.screen.get_size(), pg.SRCALPHA)
    shade.fill((15, 21, 26, 220))
    a.screen.blit(shade, (0, 0))
    width = min(292, (a.W - 144) // 3)
    gap = 20
    x = (a.W - 3 * width - 2 * gap) // 2
    top = (a.H - 568) // 2
    a.text(
        "ROUTINE    /    " + ("无尽构筑" if offer else "全局解锁"),
        x,
        top + 8,
        14,
        TEAL,
        True,
    )
    a.text("选择下一种日常" if offer else "新的日常可能性", x, top + 52, 30, INK, True)
    a.text(
        (
            "本局获得一项权限，选择后再建造或装备。"
            if offer
            else "已永久加入内容库。使用时仍需符合当前模式的权限。"
        ),
        x,
        top + 94,
        16,
        MUTED,
    )
    cards = keys[:3]
    start = (a.W - len(cards) * (width + gap) + gap) // 2
    for i, k in enumerate(cards):
        rect = pg.Rect(start + i * (width + gap), top + 128, width, 362)
        chosen = offer and (
            (a.reward_focus < 0 and rect.collidepoint(a.mouse)) or a.reward_focus == i
        )
        tile(a, "award/" + k if offer else None, rect, chosen)
        cx = rect.centerx
        y = rect.top
        col = shapes.atlas.color(k)
        a.text("配件" if k in GEAR else "行为", rect.x + 20, y + 24, 14, col, True)
        pg.draw.line(a.screen, MINT, (rect.x + 66, y + 24), (rect.right - 20, y + 24))
        shift = (
            0
            if not offer or a.low
            else max(0, 8 - (pg.time.get_ticks() - a.reward_start) // 20)
        )
        a.icon(k, (cx, y + 110 + shift), 54)
        a.text(LABEL[k], cx, y + 201, 23, INK, True, "center")
        fit(a, DESCRIPTIONS[k], rect.x + 20, y + 244, width - 40, 15, INK)
        fit(a, hint(a, k), rect.x + 20, y + 274, width - 40, 14, MUTED)
        bar = (rect.x + 18, y + 307, width - 36, 38)
        a.box(bar, TEAL if chosen else PAPER, 7)
        a.text(
            "选择" if offer else "已解锁",
            cx,
            y + 326,
            15,
            PAPER if chosen else TEAL,
            True,
            "center",
        )
    right = a.W - x
    if offer:
        a.button("slots", (x, top + 518, 108, 44), "存档")
        a.text(
            a.reward_error or "仅在本局生效    ·    Tab 切换，Enter 选择",
            right,
            top + 540,
            14,
            RED if a.reward_error else MUTED,
            False,
            "midright",
        )
    else:
        a.button(
            "continue",
            (right - 158, top + 518, 158, 44),
            "下一页" if len(keys) > 3 else "继续",
            True,
        )
