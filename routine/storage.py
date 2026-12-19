"""Versioned JSON saves. No dynamic class lookup or executable payloads."""

import numpy as np, base64
from .content import RULES
from .fields import AXES
from .session import persistent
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
    if isinstance(x, np.ndarray):
        return {"grid": [list(x.shape), base64.b64encode(x.tobytes()).decode("ascii")]}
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
        if k == "grid":
            shape, data = v
            check(
                len(shape) == 4
                and shape[:2] == [2, len(AXES)]
                and all(type(n) == int and n > 0 for n in shape)
                and math.prod(shape) <= 16000000
                and len(data) <= 171000000
            )
            a = np.frombuffer(
                base64.b64decode(data, validate=True), dtype="<f8"
            ).reshape(shape)
            check(np.isfinite(a).all() and np.max(abs(a)) <= 1 and a[1].min() >= 0)
            return a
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

    state = persistent(w)
    return dict(
        schema=5,
        base=fingerprint(w.c),
        content=HASH,
        state=encode(state),
        random=encode({k: r.getstate() for k, r in w.rng.items()}),
        digest=digest(w),
    )


def restore(payload, cfg):
    from .session import digest

    check(
        payload["schema"] == 5
        and payload["base"] == fingerprint(cfg)
        and payload["content"] == HASH
    )
    s = decode(payload["state"])
    check(s["mode"] in MODES and s["modern"])
    check(type(s["expansion"]) is bool)
    w = World(s["seed"], s["mode"], cfg, expansion=s["expansion"])
    check(
        s["rules_hash"] == HASH
        and s["adaptive"] is w.adaptive
        and (s["field_state"] is None) == (w.field_state is None)
    )
    required = set(persistent(w))
    check(required <= s.keys() <= required | {"authorized", "offer", "victory"})
    if w.pte:
        check(
            s["generator_version"] == w.generator_version
            and type(s["explored"]) is set
            and all(
                type(p) is tuple
                and len(p) == 2
                and all(type(v) is int and abs(v) < 1000000 for v in p)
                for p in s["explored"]
            )
        )
        check(type(s["dormant"]) is list and len(s["dormant"]) <= 48)
        check(
            all(
                type(t) == type(x) == type(y) == int
                and 0 <= t <= s["tick"]
                and max(abs(x), abs(y)) < 4000000
                and isinstance(a, np.ndarray)
                for t, x, y, a in s["dormant"]
            )
        )
        check(sum(a.nbytes for _, _, _, a in s["dormant"]) <= 4000000)
    vars(w).update(s)
    if w.field_state is not None:
        x, y, a = w.field_state
        check(
            type(x) == type(y) == int
            and isinstance(a, np.ndarray)
            and abs(x) < 4000000
            and abs(y) < 4000000
        )
    check(
        w.motivation_base == cfg.world.target_motivation > 0
        and all(
            i in w.nodes
            and w.nodes[i].kind == "immerse"
            and w.nodes[i].owner
            and 0 < b <= RULES.max_bonus
            for i, b in w.motivation_bonus_by_node.items()
        )
    )
    check(
        w.motivation_target
        == w.motivation_base * (1 + math.fsum(w.motivation_bonus_by_node.values()))
    )
    from .san_geometry import update

    update(w)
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
    if w.pte:
        from .ribbons import layout
        w.routes=layout(w)
        for hub in w.hubs:
            prev = hub
            for i in hub.chain:
                n = w.nodes[i]
                w.edge_values[prev.id, i] = (prev.h if prev.hub else prev.out, n.inp)
                prev = n
            if hub.chain and hub.kind == "daily":
                w.edge_values[prev.id, hub.id] = (
                    prev.out,
                    prev.out * w.pte.transmit(prev.pos, hub.pos,w.time,(),w.routes[prev.id,hub.id]),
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

    @staticmethod
    def discoveries(w):
        if w.mode != "routine":
            return w.seen
        return w.seen | w.granted | w.unlocked | {e.kind for e in w.enemies.values()}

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
            seen=sorted(set(p["seen"]) | self.discoveries(w)),
        )
        if new != p:
            write(self.path, new)
            self.profile = new
        return tuple(
            k for k in ACTIONS + GEAR if k in unlocked and k not in p["unlocked"]
        )

    def slot(self, i):
        check(type(i) == int and i in (1, 2, 3))
        return self.root / f"v052-slot-{i}.json"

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
            elif w.mode == "routine":
                # Only future draws see later global unlocks. Keep the frozen offer.
                w.unlocked.update(self.profile["unlocked"])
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
