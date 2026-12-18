"""Deterministic score and event transport. Time values are absolute seconds."""

from dataclasses import dataclass
from math import ceil
from collections import deque
import tomllib, sys, logging
from ..config import ROOT
from .backend import Mixer, Silent


def settings(name):
    from pathlib import Path

    defaults = tomllib.loads(Path(__file__).with_name(name + ".toml").read_text("utf8"))
    path = ROOT / "configs" / (name + ".toml")
    if path.exists():
        for k, value in tomllib.loads(path.read_text("utf-8-sig")).items():
            if k not in defaults or not (
                type(value) == type(defaults[k])
                or (type(value) == int and type(defaults[k]) == float)
            ):
                raise ValueError(f"{path.name}.{k}")
            if type(value) == float and not isfinite(value):
                raise ValueError(f"{path.name}.{k}")
            defaults[k] = value
    return defaults


from .score import Intent, Note, Director, observe, compose, rhythm, chords, manifest
from math import isfinite


@dataclass(frozen=True)
class StingerRequest:
    kind: str
    priority: int
    deadline: float


class Engine:
    def __init__(self, seed, backend=None):
        self.cfg = c = settings("music")
        self.mix = m = settings("audio")
        if (
            c["version"] != 2
            or c["phrase_bars"] not in (4, 8)
            or any(not isfinite(c[k]) or c[k] <= 0 for k in ("rise_s", "fall_s"))
            or type(c["density"]) != int
            or c["ppq"] != 480
            or not 45 <= c["bpm"] <= 120
            or not 1 <= c["density"] <= 24
            or len(c["motif"]) != 4
            or any(type(n) != int for n in c["motif"])
            or set(c["motif"]) - {62, 64, 65, 69}
        ):
            raise ValueError("music.toml")
        if (
            m["rate"] != 48000
            or type(m["enabled"]) != bool
            or not -24 <= m["duck_db"] <= 0
            or not 1 <= m["cache_bytes"] <= 33554432
            or any(
                not isfinite(m[k]) or m[k] <= 0
                for k in ("attack", "release", "max_late")
            )
            or m["buffer"] not in (256, 512, 1024)
            or not all(
                0 <= m[k] <= 1
                for k in ("master", "music", "stinger", "gameplay", "ui", "alert")
            )
        ):
            raise ValueError("audio.toml")
        if backend is None:
            backend = Silent()
            if m["enabled"] and "--smoke" not in sys.argv:
                try:
                    backend = Mixer(m)
                except (OSError, RuntimeError, ValueError, KeyError, TypeError) as err:
                    logging.warning("Audio disabled: %s", err)
        try:
            self.fx = {
                m["instrument"][2:]: key
                for key, m in manifest().items()
                if key.startswith("fx")
            }
        except (OSError, ValueError, KeyError) as error:
            logging.warning("Invalid sample manifest: %s", error)
            self.fx = {}
            backend = Silent()
        self.backend = backend
        self.intent_sink = None
        self.seed = seed
        self.step = 15 / c["bpm"]
        self.director = Director(c)
        self.tails = []
        self.skipped = self.dispatched = self.requested = 0
        self.trace = deque(maxlen=4096)
        self.event_counts = {}
        self.epoch = None
        self.seen = 0
        self.pending_age = 0
        self.cursor = self.pending = None
        self.time = self.bar = self.late = 0
        self.failed = self.first = self.muted = False
        self.queue = []
        self.last = {}
        self.history = deque(maxlen=128)
        self.intents = deque(maxlen=128)
        self.exclude = set()

    def play(self, n):
        role = n.key.split("-")[0].removesuffix("short")
        if self.muted or ("click" if role.startswith("fx") else role) in self.exclude:
            return
        self.history.append(n)
        if n.bus == "music":
            self.trace.append(
                (
                    n.tick,
                    round(self.time * 480 * self.cfg["bpm"] / 60),
                    max(0.0, self.time - n.at),
                )
            )
            self.dispatched += 1
        self.backend.play(n, self.mix[n.bus] * self.mix["master"] * n.gain)

    def cue(self, k, critical=False):
        if k not in self.fx:
            return
        if k == "loop":
            if self.first:
                return
            self.first = True
        now = self.time
        priority = {
            "failed": 100,
            "close": 95,
            "loop": 90,
            "rage": 85,
            "broken": 82,
            "erode": 80,
        }.get(k, 60)
        delay = {"hit": 0.08, "strike": 0.1, "erode": 2, "rage": 0.3}.get(k, 0.045)
        if now - self.last.get(k, -10) < delay - 1e-8 and k != "ui":
            return
        self.last[k] = now
        self.event_counts[k] = self.event_counts.get(k, 0) + 1
        if k in ("close", "loop", "failed", "rage") or k == "broken" and critical:
            request = StingerRequest(
                k, priority, now + (0.21 if k in ("rage", "failed") else 0.42)
            )
            when = now if k == "failed" else ceil(now / self.step - 1e-9) * self.step
            if when > request.deadline:
                when = now
            if not any(
                n.bus == "stinger" and n.priority > priority for n in self.queue
            ):
                self.queue = [n for n in self.queue if n.bus != "stinger"]
                pitches = {
                    "loop": [74, 81, 76, 77],
                    "close": [76, 74],
                    "failed": [77, 74, 72],
                    "rage": [81, 79],
                    "broken": [79, 76, 72],
                }[k]
                for j, pitch in enumerate(pitches):
                    at = when + j * self.step
                    bar = int((at + 1e-8) / (16 * self.step))
                    choices = [
                        p
                        for p in (72, 74, 76, 77, 79, 81, 83)
                        if p % 12 in {x % 12 for x in chords[bar % 4]}
                    ]
                    if j == len(pitches) - 1 or j == 0 and k == "loop":
                        pitch = min(choices, key=lambda p: abs(p - pitch))
                    self.queue.append(
                        Note(
                            at,
                            f"glass-{pitch}",
                            "stinger",
                            0.84,
                            0,
                            round(at / self.step * 120),
                            priority,
                        )
                    )
        key = self.fx.get(k)
        if not key:
            return
        bus = (
            "alert"
            if k in ("rage", "erode", "broken", "failed", "overload")
            else (
                "gameplay"
                if k in ("hit", "strike", "kill", "spawn", "repaired")
                else "ui"
            )
        )
        self.play(Note(now, key, bus, 0.74, priority=priority))

    def update(
        self, dt, intent, events=(), paused=False, failed=False, valid=lambda e: True
    ):
        if dt < 0 or not isfinite(dt):
            raise ValueError("dt")
        if self.pending:
            self.pending_age += dt
        if failed and not self.failed:
            self.failed = True
            self.queue.clear()
            self.backend.fade(now=self.time)
            self.cue("failed")
        self.backend.pause(paused and not self.failed)
        if not self.failed:
            accepted = []
            for ev in events:
                if hasattr(ev, "sequence"):
                    if self.epoch is None:
                        self.epoch = ev.epoch
                    if ev.epoch != self.epoch or ev.sequence <= self.seen:
                        continue
                    self.seen = ev.sequence
                if paused and ev.kind in ("close", "loop"):
                    self.pending_age = 0
                    self.pending = ev
                else:
                    accepted.append(ev)
            weights = {
                "close": 95,
                "loop": 90,
                "rage": 85,
                "broken": 82,
                "erode": 80,
                "place": 70,
                "reject": 70,
            }
            for e in sorted(accepted, key=lambda ev: -weights.get(ev.kind, 60)):
                if e.kind != "failed" and (
                    not paused
                    or e.kind
                    in ("place", "reject", "insert", "detach", "project", "ui")
                ):
                    self.cue(e.kind, critical=getattr(e, "reason", "") == "daily")
            if paused:
                return
            if self.pending:
                if self.pending_age <= 0.42 and valid(self.pending):
                    self.cue(self.pending.kind)
                self.pending = None
        if not self.fx:
            return
        self.time += dt
        current = int((self.time + 1e-9) / (16 * self.step))
        if not self.failed and self.bar < current:
            self.skipped += current - self.bar
            self.bar = current
            self.queue = [n for n in self.queue if n.bus != "music"]
        while not self.failed and self.due(self.time):
            frozen = self.director.freeze(
                intent, self.bar, (8 if self.bar == 1 else 16) * self.step
            )
            self.intents.append(frozen)
            if self.intent_sink:
                self.intent_sink(self.bar, frozen)
            plan = compose(self.cfg, self.seed, self.bar, frozen, self.tails)
            self.requested += len(plan)
            self.queue.extend(plan)
            self.bar += 1
        future = []
        for n in sorted(self.queue):
            if n.at > self.time + 1e-8:
                future.append(n)
            elif n.bus == "stinger" and self.time - n.at > 0.42:
                continue
            elif n.bus == "music" and self.time - n.at > self.mix["max_late"]:
                self.late += 1
            else:
                self.play(n)
        self.queue = future
        self.backend.mix(dt)

    def due(self, t):
        return max(0, self.bar * 16 - 8) * self.step <= t + 1e-9

    def frame(self, w, dt, paused):
        self.cursor, events = w.stream.read(self.cursor)
        a = (
            observe(w, getattr(self, "viewport", None))
            if self.due(self.time + dt)
            else None
        )
        self.update(
            dt,
            a,
            events,
            paused,
            w.ended is not None,
            lambda e: e.source_id in w.nodes
            and w.nodes[e.source_id].kind == "daily"
            and (e.kind == "close" or w.nodes[e.source_id].chain),
        )
