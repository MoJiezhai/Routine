"""Stable content keys and immutable experiment configuration."""

from .config import ROOT
from collections import namedtuple
import hashlib, json, tomllib, math

BASE = ("eat", "sleep", "exercise", "plan")
EXTRA = "meditate play read study daydream rest refuse accompany clean shower immerse".split()
ACTIONS = BASE + tuple(EXTRA)
INTERNAL = ("monotony", "doubt", "confusion", "fatigue")
EMOTIONS = (
    tuple(
        "anger anxiety self_rejection stress sadness numbness impatience impulse guilt obsession distraction avoidance disappointment comparison".split()
    )
    + INTERNAL
)
GEAR = (
    "ordinary_plate",
    "mirror",
    "habit",
    "reserve",
    "calendar",
    "sticky_notes",
    "phone",
)
ITEMS = set(ACTIONS + GEAR)
Action = namedtuple(
    "Action",
    "cost hp radius min_m max_m min_eff max_eff a b damage attack_range attack_interval",
)
EnemySpec = namedtuple("EnemySpec", "hp speed damage interval reach radius")
LABEL = dict(
    zip(
        ACTIONS + EMOTIONS + GEAR,
        "进食 睡眠 锻炼 计划 冥想 玩耍 阅读 学习 白日梦 休息 拒绝 陪伴 清理 淋浴 沉浸 愤怒 焦虑 自我否定 压力 悲伤 麻木 急躁 冲动 内疚 执念 分心 回避 失望 比较 单调 怀疑 混乱 疲劳 普通餐盘 镜子 习惯 储备 日历 便利贴 手机".split(),
        strict=True,
    )
)


def freeze(d):
    if isinstance(d, dict):
        return namedtuple("Spec", d)(*(freeze(v) for v in d.values()))
    if isinstance(d, list):
        return tuple(map(freeze, d))
    return d


def require(ok, key):
    if not ok:
        raise ValueError("v03." + key)


def validate(d):
    def fields(x, names):
        require(set(x) == set(names), str(set(x) ^ set(names)))

    def positive(x):
        return type(x) in (int, float) and math.isfinite(x) and x > 0

    fields(d, "level endless unlocks action emotion gear tuning".split())
    fields(d["action"], EXTRA)
    fields(d["emotion"], EMOTIONS[1:])
    fields(d["gear"], GEAR)
    for k, v in d["action"].items():
        require(len(v) == 12 and all(positive(x) or x == 0 for x in v), k)
        a = Action(*v)
        require(
            a.hp * a.radius * a.attack_interval > 0
            and a.max_m > a.min_m >= a.a + a.b * a.min_eff
            and a.max_m >= a.a + a.b * a.max_eff
            and a.min_eff <= a.max_eff <= 1
            and ((a.min_m == 0) == (k == "rest")),
            k,
        )
    for k, v in d["emotion"].items():
        require(len(v) == 6 and all(map(positive, v)), k)
    for k, v in d["gear"].items():
        require(v and set(v) <= set(ACTIONS + ("action", "daily", "imagination")), k)
    for k, v in d["unlocks"].items():
        require(k in ITEMS and positive(v), k)
    fields(d["tuning"], TUNING)
    t = d["tuning"]
    for k, v in t.items():
        require(
            positive(v)
            or (
                v == 0
                and k
                in (
                    "plate",
                    "noise",
                    "equip",
                    "unequip",
                    "replace",
                    "cooldown",
                    "phone_chance",
                    "source_decay",
                )
            ),
            k,
        )
    for (
        k
    ) in "habit_min habit_edit reserve_min phone_chance plate sadness shower child rest_q doubt_threshold".split():
        require(t[k] <= 1, k)
    for k in ("targets", "split", "source_budget"):
        require(type(t[k]) == int, k)
    require(
        max(t["calendar"], t["mirror"]) < 1
        and t["extend"] < d["emotion"]["guilt"][3]
        and t["san_floor"] <= t["san_cap"]
        and t["source_decay"] * t["source_threshold"] < 1,
        "bounds",
    )
    ids = set()
    require(d["level"], "level")
    for k, l in d["level"].items():
        fields(
            l,
            "id title objective allowed temporary rewards energy_factor vit_factor vit mood duration grace decay recovery first interval external internal boss summon period count cap burden".split(),
        )
        require(
            l["objective"] == "maintain_self_then_boss"
            and l["id"] not in ids
            and l["id"].startswith("chapter.")
            and l["boss"] in EMOTIONS
            and l["summon"] in EMOTIONS,
            k,
        )
        ids.add(l["id"])
        require(
            set(l["temporary"]) <= set(l["allowed"]) <= ITEMS
            and set(l["rewards"]) <= ITEMS,
            k,
        )
        for x in "duration decay recovery interval period count cap burden".split():
            require(positive(l[x]), x)
        for x in ("count", "cap"):
            require(type(l[x]) == int, x)
        for x in ("vit", "mood", "grace", "first"):
            require(positive(l[x]) or l[x] == 0, x)
        require(
            max(l["vit"], l["mood"]) <= 100
            and 0 <= l["energy_factor"] <= 1
            and 0 <= l["vit_factor"] <= 1,
            k,
        )
    e = d["endless"]
    fields(e, "initial pool period external internal".split())
    require(positive(e["period"]) and set(e["initial"] + e["pool"]) <= ITEMS, "pool")
    for s in [e, *d["level"].values()]:
        require(
            s["external"]
            and set(s["external"]) <= set(EMOTIONS)
            and set(s["internal"]) <= set(INTERNAL),
            "sources",
        )
    return freeze(d)


TUNING = [
    "equip",
    "unequip",
    "replace",
    "cooldown",
    "plate",
    "mirror",
    "calendar",
    "targets",
    "phone_period",
    "phone_chance",
    "phone_cost",
    "habit_min",
    "habit_rate",
    "habit_edit",
    "reserve_min",
    "reserve_rate",
    "obsession",
    "projection_cap",
    "eff_cap",
    "read_gain",
    "read_duration",
    "sadness",
    "shower",
    "aura",
    "debuff_duration",
    "play_cost",
    "study_hit",
    "study_finish",
    "study_scale",
    "study_gain",
    "hp_delay",
    "hp_regen",
    "refuse_regen",
    "refuse_weight",
    "heal",
    "rest_heal",
    "clean_rate",
    "extend",
    "drain",
    "drain_duration",
    "drain_power",
    "split",
    "child",
    "dash_period",
    "dash_duration",
    "dash_speed",
    "avoid_period",
    "avoid_offset",
    "risk",
    "noise",
    "memory",
    "history",
    "vit_loss",
    "nutrition",
    "sleep_vit",
    "mood_loss",
    "calm",
    "strength_loss",
    "training",
    "san_loss",
    "san_gain",
    "san_floor",
    "san_cap",
    "rest_fake",
    "rest_half",
    "rest_cap",
    "rest_q",
    "sleep_decay",
    "rest_decay",
    "fatigue_rate",
    "fatigue_safe",
    "repeat_safe",
    "doubt_threshold",
    "doubt_safe",
    "density_radius",
    "source_threshold",
    "source_decay",
    "source_budget",
]
PATH = ROOT / "configs/v03.toml"


def validate_fields(d):
    require(set(d) == {"rules", "axes", "actions", "coupling"} and d["axes"], "fields")

    def numbers(m, lo, hi):
        require(
            all(
                type(x) in (int, float) and math.isfinite(x) and lo <= x <= hi
                for x in m.values()
            ),
            "field range",
        )

    r = d["rules"]
    flags = {"fields", "growth", "geometry", "protect_projection"}
    require(
        set(r)
        == flags
        | set(
            "cell inertia threshold max_bonus reference_eff discount penalty eff_bonus eff_penalty floor fake_ratio san_cell sigma".split()
        ),
        "rules",
    )
    require(all(type(r[k]) is bool for k in flags), "switch")
    numbers({k: v for k, v in r.items() if k not in flags}, 0, 1e3)
    require(
        0.1 <= r["cell"] <= 1
        and 0.05 <= r["san_cell"] <= 0.5
        and 0.5 <= r["sigma"] <= 10
        and 0 < r["floor"] <= 1
        and 0 < r["reference_eff"]
        and max(r["threshold"], r["fake_ratio"], r["discount"], r["eff_penalty"]) < 1
        and max(r["max_bonus"], r["penalty"], r["eff_bonus"]) <= 1,
        "limits",
    )
    axes = set(d["axes"])
    for spec in d["axes"].values():
        require(
            set(spec) == set("diffusion relaxation radius rise decay".split()), "axis"
        )
        numbers(spec, 0, 3600)
        numbers({k: spec[k] for k in ("diffusion", "relaxation")}, 0, 1)
        require(
            0 < spec["radius"] <= 5 and min(spec["rise"], spec["decay"]) > 0,
            "axis scale",
        )
    for k, a in d["actions"].items():
        require(k in ACTIONS and set(a) <= {"prefer", "emit", "neutralize"}, "action")
        for name, m in a.items():
            require(set(m) <= axes, "axis name")
            numbers(m, 0 if name == "neutralize" else -1, 1)
    for k, m in d["coupling"].items():
        require(k in axes and set(m) <= axes, "coupling")
        numbers(m, -0.25, 0.25)
    return d


FIELDS = validate_fields(
    tomllib.loads((ROOT / "configs/fields.toml").read_text("utf8"))
)
RULES = freeze(FIELDS["rules"])


TERRAIN = tomllib.loads((ROOT / "configs/terrain.toml").read_text("utf8"))


def validate_terrain(d):
    limits = dict(
        length_loss=1,
        wall_loss=2,
        tide_loss=1,
        tide_reach=5,
        eff_gain=0.9,
        damage_rate=100,
        threshold=1,
        permeability=1,
    )
    if (
        set(d) != set(limits) | {"version", "cross_abyss", "cross_wall", "net_loss"}
        or not d["tide_reach"]
        or type(d["version"]) is not int
        or d["version"] != 2
        or type(d["net_loss"]) is not bool
        or any(
            type(d[k]) not in (int, float) or not 0 <= d[k] <= cap
            for k, cap in limits.items()
        )
        or any(
            type(d[k]) is not list or not set(d[k]) <= set(EMOTIONS)
            for k in ("cross_wall", "cross_abyss")
        )
    ):
        raise ValueError("terrain configuration")
    return freeze(d)


def load(path=PATH):
    d = tomllib.loads(path.read_text("utf-8-sig"))
    return (
        validate(d),
        hashlib.sha256(
            json.dumps([d, FIELDS, TERRAIN, "ordered-ribbon-v2"], sort_keys=True, allow_nan=False).encode()
        ).hexdigest(),
    )


CONFIG, HASH = load()
LEVELS = {v.id: v for v in CONFIG.level}
FIRST = next(iter(LEVELS))
T = CONFIG.tuning
SPECS = {k: Action(*v) for k, v in CONFIG.action._asdict().items()}
ENEMIES = {k: EnemySpec(*v) for k, v in CONFIG.emotion._asdict().items()}
MODES = (*LEVELS, "routine", "lab03")

PTE = validate_terrain(TERRAIN)
