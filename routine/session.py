import json, hashlib, os, time
from pathlib import Path
from dataclasses import asdict, is_dataclass
from .config import fingerprint
from .world import World


import numpy as np


def persistent(w):
    return {
        k: v
        for k, v in vars(w).items()
        if k not in ("stream", "events", "rng", "c", "geometry","pte","edge_values","routes")
    }


def canonical(x):
    if isinstance(x, np.ndarray):
        return [x.shape, hashlib.sha256(x.tobytes()).hexdigest()]
    if is_dataclass(x):
        data = asdict(x)
        if data.get("kind") == "broken":
            data.pop("duration", None)  # display only
        return canonical(data)
    if isinstance(x, dict):
        return {str(k): canonical(v) for k, v in sorted(x.items())}
    if isinstance(x, set):
        return sorted(x)
    if isinstance(x, (list, tuple)):
        return [canonical(v) for v in x]
    if isinstance(x, float):
        return x.hex()
    return x


def digest(w):
    state = persistent(w)
    state["random"] = {k: r.getstate() for k, r in w.rng.items()}
    return hashlib.sha256(
        json.dumps(canonical(state), sort_keys=True).encode()
    ).hexdigest()


class Session:
    def __init__(self, w, record=True):
        self.w = w
        self.acc = 0.0
        self.paused = False
        self.file = None
        self.ms = []
        if record:
            d = Path(os.getenv("LOCALAPPDATA", Path.home())) / "RoutineDemo" / "logs"
            try:
                d.mkdir(parents=True, exist_ok=True)
            except OSError:
                from .config import ROOT

                d = ROOT / "logs"
                try:
                    d.mkdir(exist_ok=True)
                except OSError:
                    return
            try:
                self.file = (d / f"run-{time.time_ns()}.jsonl").open(
                    "x", encoding="utf8"
                )
            except OSError:
                return
            for p in sorted(d.glob("run-*.jsonl"))[:-10]:
                try:
                    p.unlink()
                except OSError:
                    pass
            self.write(
                "start", w.seed, w.mode, fingerprint(w.c), w.c.self_state.version
            )

        if w.modern and self.file:
            from .storage import snapshot

            self.write("snapshot", w.tick, snapshot(w))

    def write(self, *args):
        if self.file:
            self.file.write(json.dumps(args) + "\n")
            self.file.flush()

    def close(self):
        if self.file:
            self.write("last", self.w.tick, self.w.ended is not None, digest(self.w))
            self.file.close()
            self.file = None

    def command(self, *args):
        result = self.w.command(*args)
        if result != "OK":
            self.w.stream.emit("reject", self.w.time, reason=result)
        self.write("edit", self.w.tick, self.paused, args, result)
        return result

    def pause(self, state):
        self.paused = state
        self.acc = 0.0

    def update(self, seconds):
        if self.paused or self.w.offer:
            return
        c = self.w.c.simulation
        self.acc += min(0.25, seconds)
        for _ in range(c.max_steps_per_frame):
            if self.acc + 1e-10 < c.dt or self.w.ended is not None or self.w.offer:
                break
            self.acc -= c.dt
            t = time.perf_counter()
            self.w.step()
            self.ms = (self.ms + [(time.perf_counter() - t) * 1000])[-150:]
            if self.w.tick % 100 == 0 and self.file and self.w.ended is None:
                self.write("check", self.w.tick, False, digest(self.w))


def replay(path, cfg):
    if path.stat().st_size > 16000000:
        raise ValueError("log too large")
    with path.open(encoding="utf8") as f:
        name, seed, mode, key, *version = json.loads(next(f))
        if version != [cfg.self_state.version]:
            raise ValueError("Use the matching rules version for this replay")
        if name != "start" or key != fingerprint(cfg):
            raise ValueError("incompatible configuration")
        w = World(seed, mode, cfg)
        for line in f:
            kind, t, *args = json.loads(line)
            if type(t) != int or not w.tick <= t <= 5000000:
                raise ValueError(t)
            if kind == "snapshot":
                from .storage import restore

                w = restore(args[0], cfg)
                continue
            if kind in ("media", "intent"):
                continue
            while w.tick < t and w.ended is None:
                if w.offer:
                    raise ValueError("missing choice")
                w.step()
            if kind == "edit":
                _, cmd, result = args
                if w.command(*cmd) != result:
                    raise ValueError(("edit", t))
            elif kind in ("last", "check"):
                failed, expected = args
                if failed and w.ended is None:
                    w.step()
                if digest(w) != expected:
                    raise ValueError(("digest", t))
            else:
                raise ValueError(kind)
    return w
