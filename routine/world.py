from dataclasses import dataclass, field, asdict
from math import dist, fsum, sqrt, sin, cos, tau, expm1, isfinite
from random import Random
from collections import deque
from .config import load
from . import campaign as game

EPS = 1e-9
KINDS = ("eat", "sleep", "exercise", "plan", "imagination")


def ordered(d):
    return [d[k] for k in sorted(d)]


def smooth(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def flow(a, m, project=True):
    if m < a.min_m:
        return 0.0, m, 0.0
    x = a.min_eff + (a.max_eff - a.min_eff) * min(
        1, (m - a.min_m) / (a.max_m - a.min_m)
    )
    b = a.b * x if project else 0.0
    return x, max(0, m - a.a - b), b


def offset(p, r, angle):
    return p[0] + r * cos(angle), p[1] + r * sin(angle)


def move(p, q, step, reach=0):
    d = dist(p, q)
    if d <= reach:
        return p
    t = min(step, d - reach) / d
    return tuple(x + (y - x) * t for x, y in zip(p, q))


@dataclass
class Node:
    id: int
    kind: str
    pos: tuple
    hp: float
    radius: float
    owner: int = 0
    chain: list = field(default_factory=list)
    target: int = 0
    base: float = 0.0
    real: float = 0.0
    fake: float = 0.0
    inp: float = 0.0
    out: float = 0.0
    eff: float = 0.0
    cost: float = 0.0
    ready: float = 0.0
    wave: tuple = ()

    @property
    def hub(self):
        return self.kind in ("daily", "imagination")

    @property
    def h(self):
        return self.real + self.fake


@dataclass
class Ruin:
    id: int
    pos: tuple
    radius: float
    owner: int
    end: float
    kind: str = "broken"
    duration: float = 0.0


@dataclass
class Enemy:
    id: int
    pos: tuple
    hp: float
    speed: float
    damage: float
    interval: float
    born: float
    radius: float
    target: int = 0
    entered: bool = False
    ready: float = 0.0
    until: float = 0.0
    wander: tuple = ()
    kind: str = "anger"


from .presentation_events import Stream


@dataclass(frozen=True)
class SelfState:
    total: float
    load: float
    vit: float
    strength: float
    mood: float

    @property
    def free(self):
        return self.total - self.load

    @property
    def overload(self):
        return max(0.0, -self.free)


class World:
    modern = False
    victory = False
    offer = ()

    def __init__(
        self, seed=123, mode="endless", cfg=None, unlocked=(), *, expansion=True
    ):
        self.c = c = cfg or load()
        self.pte = None
        self.seed = seed
        self.mode = mode
        self.rng = {
            k: Random(str(seed) + k)
            for k in ("wave", "spawn", "rage", "target", "walk")
        }
        self.tick = 0
        self.ended = None
        self.serial = 0
        self.energy = c.world.initial_energy
        self.injury = c.world.initial_injury
        self.center = (0.0, 0.0)
        self.nodes = {}
        self.enemies = {}
        self.ruins = {}
        self.lost = {}
        self.committed = {}
        self.reset = 0.0
        self.deadline = c.spawn.first_time
        self.stream = Stream()
        self.passive = c.self_state.passive
        self.direct = self.broken_injury = 0.0
        self.events = deque(maxlen=150)
        self.kills = self.breaks = 0
        self.stage = 1 if mode == "tutorial" else 0
        self.detached = {}
        self.reordered = 0
        self.inspected = 0
        self.lesson_hub = 0
        self.lesson_broken = set()
        self.lesson_injury = 0.0
        self.lesson_repaired = False
        if mode in game.MODES:
            self.expansion = bool(expansion)
            game.init(self, unlocked)
        h = self.create("daily", self.center)
        h.real = h.base = c.world.target_motivation
        self.daily(h, 0)
        self.refresh()
        if self.pte:
            self.pte.reveal(self)

    @property
    def time(self):
        return self.tick * self.c.simulation.dt if self.ended is None else self.ended

    @property
    def hubs(self):
        return [n for n in ordered(self.nodes) if n.hub]

    def uid(self):
        self.serial += 1
        return self.serial

    def event(self, at, name, *args, **data):
        if name == "place":
            data.update(source_id=self.serial, origin=args[1])
        elif args and isinstance(args[0], int):
            i = args[0]
            n = self.nodes.get(i) or self.ruins.get(i) or self.enemies.get(i)
            data.setdefault("source_id", i)
            if n:
                data.setdefault("origin", n.pos)
            if len(args) > 1:
                data.update(target_id=args[1])
        self.stream.emit(name, at, realization=name == "close", **data)
        self.events.append((at, name, *args))

    def spec(self, k):
        spec = (game.SPECS.get(k) if self.modern else None) or getattr(self.c.action, k)
        if (
            self.mode in ("routine", "lab03")
            and self.expansion
            and k in ("exercise", "play", "meditate", "study")
        ):
            return spec._replace(attack_range=round(spec.attack_range * 1.5, 10))
        return spec

    def create(self, k, pos):
        w = self.c.world
        hub = k in ("daily", "imagination")
        i = self.uid()
        n = Node(
            i,
            k,
            tuple(pos),
            w.hub_hp if hub else self.spec(k).hp,
            w.hub_radius if hub else self.spec(k).radius,
            i if hub else 0,
        )
        self.nodes[i] = n
        if self.modern:
            game.register(self, n)
        return n

    def daily(self, h, t):
        m = self.c.motivation
        u = self.rng["wave"].uniform
        h.kind = "daily"
        h.wave = (
            u(m.amplitude_min, m.amplitude_max),
            u(m.period_min, m.period_max),
            u(0, tau),
            0.0,
            u(m.noise_min, m.noise_max),
            t,
        )
        self.balance(t)

    def balance(self, t):
        self.reset = t
        for h in self.hubs:
            h.base = h.real

    def tide(self, t, dt):
        ds = [h for h in self.hubs if h.kind == "daily"]
        if not ds:
            return
        m = self.c.motivation
        raw = []
        shares = game.shares(self, ds) if self.modern else None
        for h in ds:
            h.base += -expm1(-dt / m.tau) * (
                (
                    self.motivation_target * shares[h.id]
                    if shares
                    else self.c.world.target_motivation / len(ds)
                )
                - h.base
            )
            a, p, phi, x, y, start = h.wave
            while t + EPS >= start + m.noise_period:
                start += m.noise_period
                x, y = y, self.rng["wave"].uniform(m.noise_min, m.noise_max)
            h.wave = a, p, phi, x, y, start
            raw.append(
                a * sin(tau * t / p + phi)
                + x
                + (y - x) * smooth((t - start) / m.noise_period)
            )
        avg = fsum(raw) / len(ds)
        z = [r - avg for r in raw]
        scale = min(
            [1.0]
            + [m.tide_cap / abs(v) for v in z if v]
            + [h.base / -v for h, v in zip(ds, z) if v < 0]
        ) * smooth((t - self.reset) / m.tide_fade)
        for h, v in zip(ds, z):
            h.real = max(0.0, h.base + scale * v)

    def refresh(self):
        if self.modern:
            game.refresh(self)
            if self.motivation_bonus_by_node:
                game.motivation.commit(
                    self,
                    {
                        i: b
                        for i, b in self.motivation_bonus_by_node.items()
                        if self.ledger.get(i, {}).get("started")
                    },
                )
            return
        nodes = self.nodes
        groups = {}
        for i, (j, value) in sorted(list(self.committed.items())):
            if (
                i not in nodes
                or not nodes[i].owner
                or nodes[i].target != j
                or j not in nodes
            ):
                del self.committed[i]
            else:
                groups.setdefault(j, []).append(value)
        self.next_fake = {}
        income = []
        bonus = []
        all_nodes = ordered(nodes)
        if all_nodes:
            self.center = tuple(
                fsum(n.pos[k] for n in all_nodes) / len(nodes) for k in range(2)
            )
        for n in all_nodes:
            if not n.owner:
                n.eff = n.inp = n.out = n.cost = 0.0
            if not n.hub:
                continue
            n.fake = fsum(groups.get(n.id, ()))
            m = n.h
            for i in n.chain:
                a = nodes[i]
                a.inp = m
                s = self.spec(a.kind)
                a.eff, m, a.cost = flow(s, m, a.kind != "plan" or bool(a.target))
                a.out = m
                if a.kind == "plan" and a.target and a.cost:
                    self.next_fake[i] = (a.target, a.cost)
                if a.kind == "eat":
                    income.append(s.energy_per_second * a.eff)
                if a.kind == "sleep":
                    bonus.append(s.san_bonus * a.eff)
            n.out = m
        self.income = fsum(income)
        self.san = self.c.world.initial_san + fsum(bonus)
        self.radius = sqrt(self.san)
        s = self.c.self_state
        old = getattr(self, "state", None)
        self.state = SelfState(
            self.san,
            s.load * sum(n.kind == "imagination" for n in all_nodes),
            s.vit,
            s.strength,
            s.mood,
        )
        if old and bool(old.overload) != bool(self.state.overload):
            self.stream.emit("overload" if self.state.overload else "relief", self.time)

    @staticmethod
    def eligible(n):
        return not n.hub or (n.kind == "daily" and not n.chain)

    @property
    def untargeted(self):
        if not self.enemies or any(map(self.eligible, self.nodes.values())):
            return 0
        return sum(e.kind == "anger" for e in self.enemies.values())

    @property
    def erosion(self):
        return 100 / self.c.injury.seconds_per_minute if self.untargeted else 0.0

    def placement(self, k, p):
        if self.modern and k != "imagination":
            code = game.permission(self, k)
            if code != "OK" or k not in game.ACTIONS:
                return code if code != "OK" else "INVALID_KIND"
        elif k not in KINDS:
            return "INVALID_KIND"
        s = self.c.self_state
        if k == "imagination" and self.state.free < (0 if s.allow_cross else s.load):
            return "SAN_OVERLOAD"
        if len(p) != 2 or not all(map(isfinite, p)):
            return "NONFINITE_POSITION"
        if not game.san_geometry.contains(self, p):
            return "OUTSIDE_SAN"
        r = self.c.world.hub_radius if k == "imagination" else self.spec(k).radius
        if self.pte and not self.pte.free(tuple(p), r):
            return "TERRAIN_BLOCKED"
        if any(
            dist(p, n.pos) + EPS < r + n.radius + self.c.world.placement_gap
            for d in (self.nodes, self.ruins)
            for n in d.values()
        ):
            return "COLLISION"
        if k != "imagination" and self.energy < self.spec(k).cost:
            return "INSUFFICIENT_ENERGY"
        return "OK"

    def command(self, op, i=0, j=0):
        if self.modern:
            return game.command(self, op, i, j)
        return self._edit(op, i, j)

    def _edit(self, op, i=0, j=0):
        if self.ended is not None:
            return "GAME_OVER"
        t = self.time
        a = self.nodes.get(i)
        if op == "place":
            err = self.placement(i, j)
            if err != "OK":
                return err
            if i != "imagination":
                self.energy -= self.spec(i).cost
            self.create(i, j)
        elif op == "summon" and self.stage == 6:
            self.spawn(t)
        elif not a:
            return "NOT_FOUND"
        elif op == "insert":
            b = self.nodes.get(j)
            if not a.owner:
                return "NO_ROUTINE"
            if not b or b.hub:
                return "INVALID_TARGET"
            if b.owner:
                return "ALREADY_OWNED"
            r = self.nodes[a.owner].chain
            idx = 0 if a.hub else r.index(i) + 1
            r.insert(idx, j)
            b.owner = a.owner
            if a.hub and len(r) == 1:
                self.invalidate(a.id)
                if a.kind == "daily":
                    self.stream.emit("loop", t, source_id=a.id, origin=a.pos)
            if (
                self.stage == 3
                and j in self.detached
                and self.detached[j] != (a.owner, tuple(r))
            ):
                self.reordered = j
                self.inspected = 0
        elif op == "detach":
            if a.hub or not a.owner:
                return "NO_ROUTINE"
            r = self.nodes[a.owner].chain
            if self.stage == 3:
                self.detached[i] = (a.owner, tuple(r))
            r.remove(i)
            a.owner = 0
            self.invalidate(i)
        elif op == "close":
            if a.kind != "imagination" or j != (a.chain[-1] if a.chain else i):
                return "NOT_TAIL"
            self.daily(a, t)
        elif op == "project":
            if a.kind != "plan" or (
                j and (j not in self.nodes or not self.nodes[j].hub)
            ):
                return "INVALID_TARGET"
            a.target = j
        elif op == "destroy":
            self.destroy(a, t)
        elif op == "inspect" and self.stage == 3 and a.owner and not a.hub:
            self.inspected = i
        else:
            return "INVALID_TARGET"
        if self.modern:
            game.sanitize(self)
        self.event(t, op, i, j)
        self.refresh()
        return "OK"

    def invalidate(self, i):
        for e in self.enemies.values():
            if e.target == i:
                e.target = 0

    def estimate(self, n):
        c = self.c.broken
        if n.hub:
            return 0, c.hub_duration, n.h
        if not n.owner:
            return 0, c.orphan_duration, 0.0
        h = self.nodes[n.owner]
        k = len(h.chain) - 1
        return k, c.repair_base + c.repair_extra / (k + 1), h.h

    def destroy(self, n, t):
        _, duration, h = self.estimate(n)
        i = n.id
        if n.hub:
            self.lost[i] = h
            for j in n.chain:
                self.nodes[j].owner = 0
            for a in self.nodes.values():
                if a.target == i:
                    a.target = 0
        elif n.owner:
            hub = self.nodes[n.owner]
            hub.chain.remove(i)
        del self.nodes[i]
        if n.kind == "daily":
            self.balance(t)
        self.invalidate(i)
        self.ruins[i] = Ruin(
            i, n.pos, n.radius, n.owner, t + duration, duration=duration
        )
        if self.stage == 6 and n.owner:
            self.lesson_broken.add(i)
        if self.modern:
            game.remove(self, n)
        self.breaks += 1
        self.event(t, "broken", i, damage_source="broken", reason=n.kind)
        self.refresh()

    def groups(self):
        g = {}
        for b in self.ruins.values():
            if b.owner:
                g[b.owner] = max(g.get(b.owner, 0), b.end)
        return g

    def rate(self, i):
        return (
            self.nodes[i].h if i in self.nodes else self.lost[i]
        ) / self.c.injury.seconds_per_minute

    def integrate(self, t, end):
        if self.modern:
            return game.integrate(self, t, end)
        g = self.groups()
        limit = self.c.injury.fail_threshold
        start = t
        erosion = self.erosion
        initial = self.injury
        if erosion:
            self.stream.emit("erode", t, damage_source="direct")
        for u in sorted({end} | {v for v in g.values() if t < v < end}):
            rate = erosion + fsum(self.rate(i) for i, v in g.items() if v > t)
            if rate and self.injury + rate * (u - t) >= limit - 1e-12:
                self.ended = t = min(u, t + (limit - self.injury) / rate)
                self.injury = limit
                self.event(t, "failed")
                break
            self.injury += rate * (u - t)
            t = u
        direct = erosion * (t - start)
        self.direct += direct
        self.broken_injury += self.injury - initial - direct
        self.energy += (self.income + self.passive) * (t - start)
        for i, b in list(self.ruins.items()):
            if b.end <= t + EPS:
                del self.ruins[i]
                if i in self.lesson_broken:
                    self.lesson_repaired = True
                self.event(b.end, "repaired", i, origin=b.pos)
        self.lost = {i: h for i, h in self.lost.items() if g.get(i, 0) > t + EPS}

    def spawn(self, t):
        a, s = self.c.anger, self.c.spawn
        u = t / s.difficulty_time if self.mode == "endless" else 0
        r = self.rng["spawn"]
        p = offset(
            self.center,
            self.radius + r.uniform(s.padding_min, s.padding_max),
            r.random() * tau,
        )
        e = Enemy(
            self.uid(),
            p,
            a.hp * (1 + s.hp_growth * u),
            min(s.speed_cap, a.speed * (1 + s.speed_growth * u)),
            a.damage * (1 + s.damage_growth * u),
            a.attack_interval,
            t,
            a.radius,
        )
        self.enemies[e.id] = e
        self.event(t, "spawn", e.id)
        return e

    def stats(self, e, t):
        if self.modern:
            return game.stats(self, e, t)
        f = self.c.anger.rage_multiplier if t < e.until else 1.0
        return e.speed * f, e.damage * f, e.interval / f

    def choose(self, e):
        if self.modern:
            return game.choose(self, e)
        if e.target in self.nodes and self.eligible(self.nodes[e.target]):
            return
        e.target = 0
        items = [n for n in ordered(self.nodes) if self.eligible(n)]
        outside = [
            n
            for n in items
            if not n.hub and dist(n.pos, self.center) > self.radius + EPS
        ]
        items = outside or items
        if not items:
            return
        r = self.rng["target"]
        weights = [dist(n.pos, self.center) ** 2 for n in items]
        e.target = (
            r.choices(items, weights)[0] if sum(weights) else r.choice(items)
        ).id

    def advance(self, e, t, dt):
        if self.modern:
            return game.advance(self, e, t, dt)
        if e.born == t:
            return
        c = self.c.rage
        if (not e.until or t + EPS >= e.until + c.cooldown) and self.rng[
            "rage"
        ].random() < 1 - (1 - c.probability_per_second) ** dt:
            e.until = t + c.duration
            self.event(t, "rage", e.id)
        step = self.stats(e, t)[0] * dt
        if not e.entered:
            if not any(map(self.eligible, self.nodes.values())):
                return
            r = self.radius or 0.1
            if dist(e.pos, self.center) > r + EPS:
                e.pos = move(e.pos, self.center, step)
            if dist(e.pos, self.center) <= r + EPS:
                e.entered = True
                self.choose(e)
            return
        self.choose(e)
        if e.target:
            e.pos = move(
                e.pos, self.nodes[e.target].pos, step, self.c.anger.attack_range
            )

    def combat(self, t):
        if self.modern:
            return game.combat(self, t)
        s = self.c.action.exercise
        for a in ordered(self.nodes):
            if a.kind != "exercise" or not a.eff or a.ready > t + EPS:
                continue
            d, i = min(
                ((dist(a.pos, e.pos), e.id) for e in self.enemies.values()),
                default=(float("inf"), 0),
            )
            if d > s.attack_range + EPS:
                continue
            e = self.enemies[i]
            e.hp -= s.damage * a.eff
            a.ready = t + s.attack_interval
            self.event(
                t,
                "hit",
                a.pos,
                e.pos,
                s.damage * a.eff,
                source_id=a.id,
                target_id=i,
                origin=a.pos,
                target_pos=e.pos,
            )
            if e.hp <= 0:
                del self.enemies[i]
                self.kills += 1
                self.event(t, "kill", i, origin=e.pos)
        for e in ordered(self.enemies):
            if not e.entered:
                continue
            self.choose(e)
            if not e.target or e.ready > t + EPS:
                continue
            a = self.nodes[e.target]
            if dist(a.pos, e.pos) > self.c.anger.attack_range + EPS:
                continue
            _, d, cd = self.stats(e, t)
            a.hp = max(0.0, a.hp - d)
            e.ready = t + cd
            self.event(
                t,
                "strike",
                e.pos,
                a.pos,
                d,
                source_id=e.id,
                target_id=a.id,
                origin=e.pos,
                target_pos=a.pos,
            )
            if not a.hp:
                self.destroy(a, t)

    def displace_enemy(self, enemy_id: int, dx: float, dy: float) -> bool:
        """Apply a world-space displacement without damage or retargeting."""
        enemy = self.enemies.get(enemy_id)
        if self.ended is not None or enemy is None or enemy.hp <= 0:
            return False
        pos = (enemy.pos[0] + dx, enemy.pos[1] + dy)
        if not all(map(isfinite, pos)):
            return False
        enemy.pos = pos
        return True

    def lesson(self, t):
        h = self.nodes.get(1)
        if (
            self.stage == 1
            and h
            and any(self.nodes[i].kind == "eat" and self.nodes[i].eff for i in h.chain)
        ):
            self.stage = 2
        elif (
            self.stage == 2
            and h
            and self.san > self.c.world.initial_san
            and {"eat", "sleep", "exercise"} <= {self.nodes[i].kind for i in h.chain}
        ):
            self.stage = 3
        elif self.stage == 3 and self.reordered and self.inspected:
            self.stage = 4
        if self.stage == 4:
            for b in self.hubs:
                if b.kind == "imagination" and b.fake > 0:
                    self.lesson_hub = b.id
                    self.stage = 5
                    break
        elif self.stage == 5:
            b = self.nodes.get(self.lesson_hub)
            if not b:
                self.stage = 4
            elif b.real > 0:
                self.stage = 6
                self.lesson_injury = self.injury
                self.spawn(t)
        elif (
            self.stage == 6
            and self.lesson_repaired
            and self.injury > self.lesson_injury
        ):
            self.stage = 7

    def step(self):
        if self.modern:
            return game.step(self)
        if self.ended is not None:
            return
        dt = self.c.simulation.dt
        t = (self.tick + 1) * dt
        self.tide(t, dt)
        self.refresh()
        proposals = self.next_fake
        self.integrate(self.time, t)
        if self.ended is not None:
            return
        if self.mode == "endless" and t + EPS >= self.deadline:
            self.spawn(t)
            s = self.c.spawn
            self.deadline = t + max(
                s.min_interval, s.base_interval / (1 + t / s.difficulty_time)
            )
        for e in ordered(self.enemies):
            self.advance(e, t, dt)
        self.combat(t)
        self.committed = proposals
        self.refresh()
        self.tick += 1
        if self.stage:
            self.lesson(t)
