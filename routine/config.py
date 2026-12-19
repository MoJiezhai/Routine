import sys, tomllib, math, json, hashlib
from pathlib import Path

from collections import namedtuple

ROOT = (
    Path(sys.executable).parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[1]
)
DEFAULT = tomllib.loads(Path(__file__).with_name("default.toml").read_text("utf8"))


def load(path=ROOT / "configs/demo.toml"):
    return validate(tomllib.loads(path.read_text("utf-8-sig")))


def validate(data):
    def freeze(d, schema, p=""):
        if not isinstance(d, dict) or d.keys() != schema.keys():
            raise ValueError(
                "配置字段错误 "
                + p
                + str(set(d) ^ set(schema) if isinstance(d, dict) else d)
            )
        args = []
        for k, v in schema.items():
            n = d[k]
            if isinstance(v, dict):
                n = freeze(n, v, p + k + ".")
            else:
                if (
                    type(n) not in (int, float)
                    or not math.isfinite(n)
                    or (type(v) == int and type(n) != int)
                ):
                    raise ValueError(p + k)
                if not k.startswith("noise_") or k == "noise_period":
                    if n < 0 or (
                        n == 0
                        and k
                        not in "vit mood strength allow_cross passive initial_injury initial_energy initial_san placement_gap cost a b min_eff max_eff probability_per_second cooldown damage_growth hp_growth speed_growth tide_cap amplitude_min amplitude_max padding_min padding_max".split()
                    ):
                        raise ValueError(p + k)
            args.append(n)
        return namedtuple("Config", schema.keys())(*args)

    c = freeze(data, DEFAULT)
    s = c.self_state
    if s.version != 2 or s.allow_cross > 1 or max(s.vit, s.strength, s.mood) > 100:
        raise ValueError("self_state")
    for k, a in c.action._asdict().items():
        if not (
            a.max_m > a.min_m > a.a >= 0
            and 0 <= a.min_eff <= a.max_eff <= 1
            and a.min_m >= a.a + a.b * a.min_eff
            and a.max_m >= a.a + a.b * a.max_eff
        ):
            raise ValueError(k)
    m = c.motivation
    if (
        c.action.plan.a <= 0
        or c.rage.probability_per_second > 1
        or c.world.initial_injury >= c.injury.fail_threshold
        or m.amplitude_min > m.amplitude_max
        or m.period_min > m.period_max
        or m.noise_min > m.noise_max
        or c.spawn.padding_min > c.spawn.padding_max
    ):
        raise ValueError("配置范围错误")
    return c


def fingerprint(cfg):
    from .content import HASH
    return hashlib.sha256(json.dumps([cfg,HASH], separators=(",", ":")).encode()).hexdigest()
