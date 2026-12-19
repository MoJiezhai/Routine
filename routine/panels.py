"""Menu panels for the 0.3 modes. Simulation mutations go through Session."""

from .content import ACTIONS, EMOTIONS, GEAR, LEVELS, FIRST, T, CONFIG
from .campaign import compatible, permission
from .view import LABEL, INK, WHITE, TEAL, MUTED, HAIR, RED, MINT, pg, clockstr
from .storage import Store
from . import rewards
from . import archive as ui
from .preferences import Preferences

DESCRIPTIONS = dict(
    zip(
        ACTIONS + EMOTIONS + GEAR,
        (
            "生产能量，维护活力",
            "扩大理智圈，缓解疲劳",
            "攻击最近目标，维护力量",
            "投射动力到枢纽",
            "周期范围伤害，维护心情",
            "消耗能量发动高伤攻击",
            "随机增强附近一类行为",
            "按情绪类型积累攻击经验",
            "向所有想象均分动力",
            "缓解疲劳，恢复伤势和少量动力",
            "吸引攻击，持续自修复",
            "保护同链新目标",
            "加快附近残骸消退",
            "缓和范围内减益",
            "强场中运行，提高真实动力目标",
            "间歇强化，空场侵蚀",
            "消灭后原地分裂一代",
            "定期召唤焦虑",
            "普通攻击",
            "削弱周围行为效率",
            "生命较高",
            "持续高速",
            "间歇冲刺",
            "延长残骸存在时间",
            "改变日常的动力份额",
            "命中后吸取下游动力",
            "绕开高伤害区域",
            "消灭后留下临时减益",
            "基础行为，特殊能力待定",
            "同一条链重复同类行为",
            "低效或未连接行为过多",
            "可见流带交叉密集",
            "长链负荷持续积累",
            "缓和进食受到的所有减益。",
            "按实际生命损失反伤",
            "熟练后减少需求与消耗",
            "有富余时减少动力份额",
            "把部分基础消耗转为投射",
            "允许计划选择多个目标",
            "周期性额外消耗动力",
        ),
        strict=True,
    )
)


def attach(app):
    ui.reset(app)
    rewards.reset(app)
    app.prefs = Preferences()
    app.page = ""
    app.notice = ""
    app.index = 0
    app.run_id = ""
    try:
        app.store = Store()
    except (ValueError, OSError, KeyError, TypeError):
        app.store = None
        app.notice = "进度文件不可读，请检查备份"


WRITE_ERROR = "进度写入失败，请检查目录权限或磁盘空间后重试"


def sync(a):
    if a.s and a.w.modern and a.store:
        try:
            rewards.committed(a, a.store.sync(a.w, a.run_id))
        except OSError:
            a.notice = WRITE_ERROR
            return False
        if a.notice == WRITE_ERROR:
            a.notice = ""
    return True


def dispatch(a, k):
    if k == "equipment" or k.startswith("gear/"):
        if not a.s or not a.w.modern or a.selected not in a.w.nodes:
            a.page = ""
            a.buttons = []
            return True
    from . import codex
    if k.startswith("entry/"):
        codex.jump(a,k.split("/",1)[1])
        return True
    if k=="codex-back" and a.page=="catalog" and a.history_codex:
        a.tab,a.card,a.offset,a.body_offset=a.history_codex.pop()
        a.buttons=[]
        return True
    if k == "catalog":
        codex.reset(a)
        sync(a)
    if k in (
        "chapters",
        "catalog",
        "settings",
        "slots",
        "build",
        "equipment",
        "reward",
    ):
        a.page = k
        a.index = a.offset = a.tab = 0
        a.card = a.viewport = None
        if k == "equipment":
            a.equipment_id = a.selected
        if a.s:
            a.cancel()
    elif k == "dismiss":
        a.page = "reward" if a.s and a.w.offer else ""
    elif k in ("next", "prev"):
        a.level = max(
            0, min(len(a.chapters[a.chapter]) - 1, a.level + (1 if k == "next" else -1))
        )
    elif k.startswith("chapter/"):
        a.chapter = int(k.split("/")[1])
        a.level = 0
    elif k in LEVELS or k == "routine":
        if a.page != "chapters" or (
            k in LEVELS and a.chapters[a.chapter][a.level : a.level + 1] == (k,)
        ):
            a.start(k)
    elif k.startswith("pick/"):
        ui.select(a, k.split("/")[1])
    elif k == "continue" and a.unlocks:
        a.unlocks = a.unlocks[3:]
    elif k.startswith("award/"):
        if a.page != "reward" or a.reward_id is None:
            return True
        item = k.split("/")[1]
        if a.do("choose", a.reward_id, item):
            a.page = ""
            a.reward_id = None
            a.consume_click = True
            a.tell("本局已获得  " + LABEL[item])
        else:
            a.reward_error = a.note
    elif k.startswith("gear/"):
        gear = k.split("/")[1]
        current = a.w.data[a.selected]["gear"]
        if a.selected != a.equipment_id or gear == current:
            return True
        op = "unequip" if not gear else "replace" if current else "equip"
        if a.do(op, a.selected, gear):
            a.page = ""
        else:
            a.notice = a.note
    elif k.startswith("tab/"):
        codex.reset(a)
        a.tab = int(k[-1])
        a.card = None
        a.offset = 0
    elif k.startswith("card/"):
        a.body_offset=0
        a.card = int(k.split("/")[1])
    elif k.startswith("slot/"):
        a.slot = int(k[-1])
    elif k.startswith("assign/"):
        a.prefs.replace(a.slot, k.split("/")[1], ui.eligible(a))
    elif k == "reset":
        a.prefs.save(ui.KINDS)
    elif k.startswith("group/"):
        a.category = int(k[-1])
        a.offset = 0
    elif k in ("back", "more"):
        a.offset = max(0, min(a.limit, a.offset + (1 if k == "more" else -1)))
    elif k in ("compact", "detail"):
        a.prefs.save(mode=k)
        a.scroll = 0
        if a.prefs.warning:
            a.tell(a.prefs.warning)
    elif k in ("up", "down"):
        a.scroll = max(0, min(a.max_scroll, a.scroll + (1 if k == "down" else -1)))
    elif k.startswith(("load/", "save/", "backup/", "confirm/")):
        op, i = k.split("/")
        i = int(i)
        if not a.store:
            a.notice = "进度不可用"
            return True
        try:
            if op in ("save", "confirm"):
                if op == "save" and a.store.slot(i).exists():
                    a.page = "confirm"
                    a.index = i
                    return True
                if not sync(a):
                    return True
                a.store.save(i, a.w, a.run_id)
                a.notice = f"已保存到槽位 {i}"
                a.page = "slots"
            else:
                if not sync(a):
                    return True
                w, run = a.store.load(i, a.cfg, op == "backup")
                a.start(w.mode, w.seed, w, run)
                a.s.pause(True)
        except (OSError, ValueError):
            a.notice = "存档不存在、已损坏或不兼容，当前局保留"
    else:
        return False
    a.buttons = []
    return True


def overlay(a):
    if a.page == "reward":
        return rewards.draw(a, a.w.offer, True)
    a.buttons = []
    custom = {
        "catalog": ui.catalog,
        "chapters": ui.chapters,
        "build": ui.library,
        "settings": ui.settings,
        "equipment": ui.equipment,
    }
    if a.page in custom:
        return custom[a.page](a)
    x, y = a.W // 2 - 396, a.H // 2 - 273
    shade = pg.Surface(a.screen.get_size(), pg.SRCALPHA)
    shade.fill((12, 34, 34, 160))
    a.screen.blit(shade, (0, 0))
    a.box((x, y, 792, 546), WHITE, 18)
    page = a.page
    w = a.w if a.s else None
    title = dict(
        chapters="章节选择",
        catalog="图鉴",
        slots="手动存档",
        build="行为库",
        equipment="配件",
        reward="选择本局解锁",
        confirm="覆盖存档",
    )[page]
    a.text(title, x + 32, y + 40, 24, INK, True)
    if page != "reward":
        a.button("dismiss", (x + 666, y + 20, 96, 39), "返回")
    a.text(a.notice, x + 32, y + 515, 14, RED)
    if page == "confirm":
        a.text(
            f"确定覆盖槽位 {a.index}？上一个有效版本将保留为备份。", x + 32, y + 165, 18
        )
        a.button(f"confirm/{a.index}", (x + 32, y + 240, 235, 48), "确认覆盖", True)
    if page == "slots" and a.store:
        for i in range(1, 4):
            v = y + 40 + 100 * i
            a.text(f"0{i}", x + 36, v, 22, TEAL, True)
            a.text("已有存档" if a.store.slot(i).exists() else "空槽位", x + 106, v, 16)
            for j, (op, label) in enumerate(
                [("load", "读取"), ("backup", "读取备份"), ("save", "写入")]
            ):
                if op != "save" or w and w.modern:
                    a.button(
                        f"{op}/{i}",
                        (x + 285 + j * 156, v - 23, 142, 46),
                        label,
                        op == "save",
                    )
        a.text("读取将切换当前局，载入后自动暂停。", x + 36, y + 445, 15, MUTED)
