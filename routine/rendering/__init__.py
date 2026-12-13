import pygame as pg
import tomllib
from pathlib import Path
from ..config import ROOT

DEFAULTS = tomllib.loads((Path(__file__).with_name("theme.toml")).read_text("utf8"))


def theme(path=ROOT / "configs/visual.toml"):
    data = DEFAULTS.copy()
    if path.exists():
        data.update(tomllib.loads(path.read_text("utf-8-sig")))
    for k, v in data.items():
        try:
            if k not in DEFAULTS or type(v) != type(DEFAULTS[k]):
                raise ValueError(k)
            if isinstance(v, str):
                pg.Color(v)
            elif type(v) in (int, float):
                limit = {
                    "diameter": 0.69,
                    "enemy_ratio": 0.63,
                    "amplitude": 0.95,
                    "samples": 128,
                    "supersample": 4,
                    "particles": 24,
                    "effects": 512,
                    "cache_entries": 1024,
                    "cache_bytes": 33554432,
                    "min_radius": 14,
                    "flash": 0.6,
                    "recoil": 0.6,
                }.get(k, 256)
                if not 0 < v <= limit:
                    raise ValueError(k)
        except (ValueError, TypeError) as exc:
            raise ValueError("visual." + k) from exc
    return data


PALETTE = theme()
