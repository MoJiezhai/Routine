"""Absolute PPQ score, with bounded voice reservations across bar lines."""

from dataclasses import dataclass, replace
from math import exp, ceil
from random import Random
from functools import lru_cache
import json
from .backend import BANK


@lru_cache(1)
def manifest():
    return json.loads((BANK / "manifest.json").read_text())


@dataclass(frozen=True)
class Intent:
    hub: int = 0
    length: int = 0
    food: int = 0
    sleep: int = 0
    exercise: int = 0
    projection: float = 0
    open: int = 0
    pressure: float = 0
    broken: int = 0
    topology: tuple = ()
    production: float = 0
    radius: float = 0
    ambience: float = 0


@dataclass(frozen=True)
class AudioSnapshot:
    state: Intent
    loops: tuple


def observe(w, viewport=None):
    ambience = 0
    if viewport is not None and getattr(w, "field_state", None) is not None:
        from ..fields import sample

        values = sample(w.field_state, viewport)
        ambience = sum(values.values()) / max(1, len(values))
    hubs = w.hubs
    loops = tuple(
        sorted(
            (
                (h.id, len(h.chain), h.real)
                for h in hubs
                if h.kind == "daily" and h.chain and h.h
            ),
            key=lambda h: (-h[2], -h[1], h[0]),
        )
    )
    active = [n.kind for n in w.nodes.values() if n.eff]
    pressure = min(
        1,
        len(w.enemies) * 0.16
        + 0.2 * sum(e.until > w.time for e in w.enemies.values())
        + 0.4 * bool(w.erosion)
        + 0.1 * bool(w.state.overload)
        + 0.2 * w.injury / w.c.injury.fail_threshold,
    )
    return AudioSnapshot(
        Intent(
            0,
            0,
            active.count("eat"),
            active.count("sleep"),
            active.count("exercise"),
            sum(h.fake for h in hubs),
            sum(h.kind == "imagination" for h in hubs),
            pressure,
            len(w.ruins),
            tuple(x[:2] for x in loops),
            w.income,
            w.radius,
            ambience,
        ),
        loops,
    )


class Director:
    def __init__(self, c):
        self.cfg = c
        self.hub = 0
        self.pressure = None
        self.projection = 0.0
        self.ambience = 0.0

    def freeze(self, s, bar, elapsed):
        if isinstance(s, Intent):
            return s
        a = s.state
        lengths = dict(a.topology)
        if self.hub not in lengths or bar % self.cfg["phrase_bars"] == 0:
            self.hub = s.loops[0][0] if s.loops else 0
        if self.pressure is None:
            self.pressure = a.pressure
            self.projection = a.projection
        tau = self.cfg["rise_s" if a.pressure > self.pressure else "fall_s"]
        self.pressure += (a.pressure - self.pressure) * (1 - exp(-elapsed / tau))
        self.projection += (a.projection - self.projection) * (1 - exp(-elapsed / 3))
        self.ambience += (a.ambience - self.ambience) * (1 - exp(-elapsed / 3))
        return replace(
            a,
            ambience=self.ambience,
            hub=self.hub,
            length=lengths.get(self.hub, 0),
            pressure=round(self.pressure, 3),
            projection=self.projection if a.projection else 0,
        )


@dataclass(frozen=True, order=True)
class Note:
    at: float
    key: str
    bus: str = "music"
    gain: float = 0.56
    pan: float = 0.0
    tick: int = 0
    priority: int = 50


chords = (
    (50, 57, 62, 65, 69),
    (43, 55, 67, 71, 74),
    (48, 59, 60, 64, 67),
    (45, 52, 69, 72, 64),
)


def rhythm(hits, rotation):
    return sorted((i + rotation) % 16 for i in range(16) if i * hits % 16 < hits)


def compose(cfg, seed, bar, a, tails=None):
    rng = Random(f"{seed}/{bar}/{a.hub}")
    phrase, phase = divmod(bar, cfg["phrase_bars"])
    mode = Random(f"movement/{seed}/{phrase}").randrange(4)
    root, fifth, *top = chords[bar % 4]
    candidates = []

    def add(i, k, n, g, priority, short=False):
        tick = (bar * 16 + i) * (cfg["ppq"] // 4)
        key = k + ("short" if short else "") + f"-{n}"
        candidates.append(
            Note(
                tick * 60 / (cfg["bpm"] * cfg["ppq"]),
                key,
                "music",
                g * (1 + a.ambience * (0.28 if k == "pad" else -0.15)),
                rng.uniform(-0.24, 0.24),
                tick,
                priority,
            )
        )

    if a.sleep or not a.hub or not phase:
        add(0, "pad", root, 0.44, 82, bool(a.broken))
        if a.sleep:
            add(0, "pad", fifth, min(0.46, 0.25 + a.radius * 0.02), 48)
    if a.pressure:
        for i in rhythm(ceil(a.pressure * 4), 0):
            add(i, "pressure", root - 12, 0.28 + 0.45 * a.pressure, 90)
    if a.hub:
        motif = list(cfg["motif"])
        if phase:
            rotation = (mode + phase) % 4
            motif = motif[rotation:] + motif[:rotation]
            if mode == 2:
                motif.reverse()
            if phase == cfg["phrase_bars"] - 1:
                motif = motif[:2]
        for j, i in enumerate(
            rhythm(min(len(motif), max(2, a.length + 1)) if phase else 4, 0)
        ):
            if a.broken and j % 2:
                continue
            add(
                i,
                "pulse",
                motif[j],
                0.54 if not j else 0.4,
                85 if not j else 63,
                phase > 0 and j % 2,
            )
    if a.food:
        for i in rhythm(min(5, 2 + a.food + a.length // 3), a.hub + mode):
            add(
                i,
                "pluck",
                rng.choice(top),
                min(0.64, 0.42 + 0.04 * a.production),
                70,
                i % 2,
            )
    if a.exercise:
        for i in rhythm(min(5, a.exercise + 2), a.length):
            add(i, "tick", 0, 0.62, 36)
    if a.projection or a.open:
        for i in rhythm(min(4, 1 + ceil(a.projection / 12)), 2):
            add(i, "glass", rng.choice([74, 76, 79, 81]), 0.34, 59, i % 3 == 0)
    if tails is None:
        tails = []
    start = bar * 240 / cfg["bpm"]
    bank = manifest()
    tails[:] = [v for v in tails if v[1] > start]
    notes = []
    for n in sorted(candidates, key=lambda n: (-n.priority, n.at)):
        if n.key not in bank:
            continue
        duration = bank[n.key]["samples"] / 48000
        end = n.at + duration
        overlaps = [v for v in tails if v[0] < end and n.at < v[1]]
        pitch = n.key.split("-")[1]
        if any(v[2] == pitch for v in overlaps):
            continue
        if any(
            sum(lo <= t < hi for lo, hi, _ in overlaps) >= 12
            for t in [n.at] + [v[0] for v in overlaps]
        ):
            continue
        notes.append(n)
        tails.append((n.at, end, pitch))
        if len(notes) >= cfg["density"]:
            break
    return sorted(notes)
