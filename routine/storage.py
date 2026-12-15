"""Versioned JSON saves. No dynamic class lookup or executable payloads."""

import hashlib, json, os, tempfile, math
from pathlib import Path
from dataclasses import fields
from .config import fingerprint
from .content import CONFIG, BASE, HASH, ITEMS, LEVELS, MODES, EMOTIONS, ACTIONS, GEAR
from .world import World, Node, Enemy, Ruin, SelfState


def check(ok):
    if not ok:
        raise ValueError("SAVE_INCOMPATIBLE")


def encode(x):
    if isinstance(x, dict):
        return {"map": [[k, encode(v)] for k, v in x.items()]}
    if isinstance(x, (tuple, set)):
        return {
            type(x).__name__: [
                encode(v) for v in (sorted(x) if isinstance(x, set) else x)
            ]
        }
    if isinstance(x, list):
        return list(map(encode, x))
    if type(x) in (Node, Enemy, Ruin, SelfState):
        return {type(x).__name__: [encode(getattr(x, f.name)) for f in fields(x)]}
    return x


def decode(x):
    if isinstance(x, list):
        return list(map(decode, x))
    if isinstance(x, dict):
        check(len(x) == 1)
        k, v = next(iter(x.items()))
        if k == "map":
            return {i: decode(a) for i, a in v}
        if k in ("set", "tuple"):
            return (set if k == "set" else tuple)(map(decode, v))
        return {"Node": Node, "Enemy": Enemy, "Ruin": Ruin, "SelfState": SelfState}[k](
            *map(decode, v)
        )
    if type(x) == float:
        check(math.isfinite(x))
    return x


def checksum(x):
    return hashlib.sha256(
        json.dumps(x, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def snapshot(w):
    from .session import digest

    state = {
        k: v for k, v in vars(w).items() if k not in ("c", "rng", "stream", "events")
    }
    return dict(
        schema=3,
        base=fingerprint(w.c),
        content=HASH,
        state=encode(state),
        random=encode({k: r.getstate() for k, r in w.rng.items()}),
        digest=digest(w),
    )


def restore(payload, cfg):
    from .session import digest

    check(
        payload["schema"] == 3
        and payload["base"] == fingerprint(cfg)
        and payload["content"] == HASH
    )
    s = decode(payload["state"])
    check(s["mode"] in MODES and s["modern"])
    w = World(s["seed"], s["mode"], cfg)
    required = set(vars(w)) - {"c", "rng", "stream", "events"}
    check(required <= s.keys() <= required | {"authorized", "offer", "victory"})
    vars(w).update(s)
    rng = decode(payload["random"])
    check(rng.keys() == w.rng.keys())
    for k, r in w.rng.items():
        r.setstate(rng[k])
    check(digest(w) == payload["digest"])
    check(
        w.energy >= 0
        and w.tick >= 0
        and w.data.keys() == w.nodes.keys()
        and w.foes.keys() == w.enemies.keys()
    )
    check(
        not (
            w.nodes.keys() & w.ruins.keys()
            or w.enemies.keys() & (w.nodes.keys() | w.ruins.keys())
        )
    )
    for group in (w.nodes, w.ruins, w.enemies):
        check(all(i == n.id and 0 < i <= w.serial for i, n in group.items()))
    chain = [i for h in w.hubs for i in h.chain]
    check(
        len(chain) == len(set(chain))
        and set(chain) == {i for i, n in w.nodes.items() if not n.hub and n.owner}
    )
    for n in w.nodes.values():
        check(n.hp > 0 and (n.hub or n.kind in ACTIONS))
        if n.hub:
            check(n.owner == n.id and all(w.nodes[i].owner == n.id for i in n.chain))
        check(
            all(
                w.nodes[i].hub
                for i in w.data[n.id]["targets"] + ([n.target] if n.target else [])
            )
        )
    check(
        all(
            e.kind in EMOTIONS
            and (not e.target or e.target in w.nodes or e.target in w.ruins)
            for e in w.enemies.values()
        )
    )
    check(
        all(
            not b.owner or b.owner in w.nodes or b.owner in w.lost
            for b in w.ruins.values()
        )
    )
    check(
        all(
            w.nodes[i].owner and all(w.nodes[j].hub for j in v)
            for i, v in w.projections.items()
        )
    )
    check(
        w.granted <= ITEMS
        and set(w.offer) <= ITEMS - w.granted
        and bool(w.offer) == (w.phase == "reward")
    )
    return w


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except OSError:
            f.close()
            Path(f.name).unlink(missing_ok=True)
            raise
    os.replace(f.name, path)


def read(path):
    d = json.loads(path.read_text("utf8"))
    check(checksum(d["value"]) == d["checksum"])
    return d["value"]


def write(path, payload):
    raw = json.dumps(
        dict(checksum=checksum(payload), value=payload), allow_nan=False
    ).encode()
    if path.exists():
        try:
            read(path)
        except (ValueError, TypeError, KeyError):
            pass
        else:
            atomic(path.with_suffix(".bak"), path.read_bytes())
    atomic(path, raw)


class Store:
    def __init__(self, root=None):
        self.root = (
            root or Path(os.getenv("LOCALAPPDATA", Path.home())) / "RoutineDemo" / "v03"
        )
        self.path = self.root / "profile.json"
        self.profile = dict(schema=3, cleared=[], unlocked=list(BASE), seen=[], runs={})
        if self.path.exists():
            try:
                self.profile = read(self.path)
            except (ValueError, KeyError, TypeError):
                if not self.path.with_suffix(".bak").exists():
                    raise
                self.profile = read(self.path.with_suffix(".bak"))
            check(
                self.profile["schema"] == 3 and set(self.profile["unlocked"]) <= ITEMS
            )

    def sync(self, w, run):
        p = self.profile
        runs = dict(p["runs"])
        runs[run] = max(runs.get(run, 0), w.time)
        total = sum(runs.values())
        unlocked = set(p["unlocked"]) | {
            k for k, t in CONFIG.unlocks._asdict().items() if total >= t
        }
        cleared = set(p["cleared"])
        if w.victory and w.mode not in cleared:
            cleared.add(w.mode)
            unlocked.update(LEVELS[w.mode].rewards)
        new = dict(
            schema=3,
            runs=runs,
            cleared=sorted(cleared),
            unlocked=sorted(unlocked),
            seen=sorted(set(p["seen"]) | w.seen),
        )
        if new != p:
            write(self.path, new)
            self.profile = new
        return tuple(
            k for k in ACTIONS + GEAR if k in unlocked and k not in p["unlocked"]
        )

    def slot(self, i):
        check(type(i) == int and i in (1, 2, 3))
        return self.root / f"slot-{i}.json"

    def save(self, i, w, run):
        path = self.slot(i)
        check(w.modern and w.ended is None)
        self.sync(w, run)
        write(path, dict(run=run, world=snapshot(w)))

    def load(self, i, cfg, backup=False):
        try:
            path = self.slot(i)
            data = read(path.with_suffix(".bak") if backup else path)
            w = restore(data["world"], cfg)
            check(isinstance(data["run"], str) and w.ended is None)
            w.other_time = math.fsum(
                v for k, v in self.profile["runs"].items() if k != data["run"]
            )
            if w.mode in LEVELS:
                w.unlocked = set(self.profile["unlocked"])
            return w, data["run"]
        except (
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            OverflowError,
            RecursionError,
        ) as e:
            raise ValueError("SAVE_INCOMPATIBLE") from e
