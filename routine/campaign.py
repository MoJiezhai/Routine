"""Tick orchestration for chapters, construction mode and headless experiments."""

from . import fields, motivation, san_geometry
from .content import RULES as R, HASH
from random import Random
from math import dist, exp, fsum, sqrt
from .content import ACTIONS, BASE, CONFIG, GEAR, ITEMS, LEVELS, MODES, SPECS, T
from .encounters import advance, choose, combat, spawn, stats
from .sources import accumulate, generate

EPS = 1e-9


def init(w, unlocked):
    w.modern = True
    w.rules_hash = HASH
    active = w.mode in ("routine", "lab03") and w.expansion
    from .terrain import Terrain, C

    w.pte = Terrain(w.seed) if active else None
    if active:
        w.explored = set()
        w.dormant = []
        w.generator_version = C.version
    w.field_state = fields.make_state(w.seed) if active and R.fields else None
    w.adaptive = active and R.geometry
    w.geometry = None
    w.san_sources = ()
    w.sleep_support = 0.0
    w.motivation_base = w.motivation_target = float(w.c.world.target_motivation)
    w.motivation_bonus_by_node = {}
    w.other_time = 0.0
    w.phase = "maintain" if w.mode in LEVELS else "survival"
    w.unlocked = set(unlocked) | set(BASE)
    w.granted = set(CONFIG.endless.initial)
    w.seen = set()
    w.progress = w.lapse = w.boss_id = w.summon_due = w.offer_id = 0
    w.reward_due = CONFIG.endless.period
    if w.mode in LEVELS:
        w.deadline = LEVELS[w.mode].first
    w.data = {}
    w.foes = {}
    w.sources = {}
    w.absorb = {}
    w.effects = []
    w.projections = {}
    w.damage_seq = w.queue_peak = 0
    w.last_damage = -100
    s = w.c.self_state
    w.attributes = [w.c.world.initial_san, s.vit, s.strength, s.mood]
    w.noise = [0.0] * 4
    w.history = w.attributes.copy()
    for stream in (
        "self",
        "read",
        "phone",
        "source",
        "offer",
        *CONFIG.endless.internal,
    ):
        w.rng[stream] = Random(str(w.seed) + stream)


def register(w, n):
    w.seen.add(n.kind)
    w.data[n.id] = dict(
        gear="",
        cool=0,
        habit=0,
        reserve=1,
        fatigue=0,
        last=-100,
        targets=[],
        xp={},
        hits=set(),
        selected="",
        due=0,
        until=0,
        phone=False,
        phone_due=0,
        previous=0,
    )


def permission(w, k):
    if k == "immerse" and (not R.growth or w.field_state is None):
        return "LEVEL_FORBIDDEN"
    if k not in ITEMS:
        return "INVALID_KIND"
    if w.mode == "routine":
        return "OK" if k in w.granted else "RUN_NOT_GRANTED"
    if w.mode in LEVELS:
        l = LEVELS[w.mode]
        if k not in l.allowed:
            return "LEVEL_FORBIDDEN"
        if k not in w.unlocked and k not in l.temporary:
            return "LOCKED_CONTENT"
    return "OK"


def compatible(w, n, k):
    if k not in GEAR:
        return False
    kinds = getattr(CONFIG.gear, k)
    if k == "ordinary_plate":
        return n.kind == "eat"
    return n.kind in kinds or (not n.hub and "action" in kinds)


def mitigate(w, n, factor):
    """Apply once per independent negative multiplier, after other protections."""
    if factor >= 1 or n.kind != "eat" or w.data[n.id]["gear"] != "ordinary_plate":
        return factor
    return factor + (1 - factor) * T.plate


def remove(w, n):
    w.data.pop(n.id)
    for e in w.enemies.values():
        if e.kind == "guilt":
            e.target = 0
    if not n.hub and n.owner:
        w.data[n.owner]["habit"] *= T.habit_edit
    sanitize(w)


def targets(w, n):
    if n.kind == "daydream":
        return [h.id for h in w.hubs if h.kind == "imagination"]
    if n.kind != "plan" or not n.target:
        return []
    return [n.target] + w.data[n.id]["targets"]


def sanitize(w):
    for i, d in w.data.items():
        d["targets"] = [j for j in d["targets"] if j in w.nodes]
        if not w.nodes[i].target and d["targets"]:
            w.nodes[i].target = d["targets"].pop(0)
    w.projections = {
        i: {j: v for j, v in edges.items() if j in targets(w, w.nodes[i])}
        for i, edges in w.projections.items()
        if i in w.nodes and w.nodes[i].owner
    }
    w.projections = {i: v for i, v in w.projections.items() if v}
    w.committed = {i: next(iter(v.items())) for i, v in w.projections.items()}
    w.absorb = {
        e: {
            i: t
            for i, t in vs.items()
            if i in w.nodes and w.nodes[i].owner and t > w.time
        }
        for e, vs in w.absorb.items()
        if e in w.enemies
    }
    w.absorb = {e: v for e, v in w.absorb.items() if v}
    w.effects = [x for x in w.effects if x[0] in w.nodes and x[1] > w.time]


def command(w, op, i, j):
    if w.ended is not None:
        return "GAME_OVER"
    if w.offer:
        if op != "choose" or i != w.offer_id or j not in w.offer:
            return "INVALID_OFFER"
        w.granted.add(j)
        w.seen.add(j)
        w.offer = ()
        w.phase = "survival"
        return "OK"
    if op == "choose":
        return "INVALID_OFFER"
    n = w.nodes.get(i)
    if op in ("equip", "replace", "unequip", "targets", "project"):
        if not n:
            return "NOT_FOUND"
        d = w.data[i]
        if op in ("targets", "project"):
            if n.kind != "plan":
                return "INVALID_TARGET"
            if op == "project":
                j = [j] if j else []
            if not isinstance(j, (list, tuple)) or not all(
                type(a) == int and a in w.nodes and w.nodes[a].hub for a in j
            ):
                return "INVALID_TARGET"
            ids = list(dict.fromkeys(j))
            if len(ids) > (T.targets if d["gear"] == "sticky_notes" else 1):
                return "INVALID_TARGET"
            n.target = ids[0] if ids else 0
            d["targets"] = ids[1:]
        else:
            if op == "equip" and d["gear"]:
                return "SLOT_OCCUPIED"
            if op != "equip" and not d["gear"]:
                return "INVALID_TARGET"
            if op != "unequip":
                code = permission(w, j)
                if code != "OK":
                    return code
                if not compatible(w, n, j):
                    return "INCOMPATIBLE_ACCESSORY"
            if d["cool"] > w.time + EPS:
                return "COOLDOWN"
            price = getattr(T, op)
            if w.energy < price:
                return "INSUFFICIENT_ENERGY"
            w.energy -= price
            d.update(
                gear="" if op == "unequip" else j,
                cool=w.time + T.cooldown,
                habit=0,
                reserve=1,
                targets=[],
                phone=False,
                phone_due=w.time + T.phone_period,
            )
            if d["gear"]:
                w.seen.add(j)
        sanitize(w)
        w.refresh()
        return "OK"
    owner = n.owner if n else 0
    result = w._edit(op, i, j)
    if result == "OK" and op in ("insert", "detach"):
        w.data[owner]["habit"] *= T.habit_edit
        w.refresh()
    return result


def shares(w, ds):
    weights = {h.id: w.data[h.id]["reserve"] for h in ds}
    bonus = dict.fromkeys(weights, 0.0)
    for e in w.enemies.values():
        if e.kind != "obsession" or e.target not in w.nodes:
            continue
        h = w.nodes[e.target].owner
        if h in weights:
            bonus[h] += T.obsession
        elif h:
            sources = [
                (w.nodes[i].owner, v[h]) for i, v in w.projections.items() if h in v
            ]
            total = fsum(x for _, x in sources)
            for i, x in sources:
                if i in weights and total:
                    bonus[i] += T.obsession * x / total
    for i in weights:
        weights[i] *= 1 + bonus[i]
    total = fsum(weights.values())
    return {i: v / total for i, v in weights.items()}


def eat_factor(w, n, key):
    if w.mode not in LEVELS:
        return 1.0
    factor = getattr(LEVELS[w.mode], key)
    return mitigate(w, n, factor)


def efficiency_factor(w, n, shower_count):
    return mitigate(w, n, 1 - T.sadness * (1 - T.shower) ** shower_count)


def refresh(w):
    from .terrain import C

    from .ribbons import layout
    w.routes=layout(w) if w.pte else {}
    w.edge_values = {}
    obstacles = tuple(n.pos for n in w.nodes.values()) if w.pte else ()
    """Rebuild only transient outputs. Never draw random numbers or commit."""
    nodes = list(w.nodes.values())
    if nodes:
        w.center = tuple(fsum(n.pos[k] for n in nodes) / len(nodes) for k in range(2))
    w.next_fake = {}
    w.ledger = {}
    w.drained = {}
    w.outputs = dict.fromkeys(ACTIONS, 0.0)
    w.income = w.food = 0.0
    reads = [
        n
        for n in nodes
        if n.kind == "read" and n.owner and w.data[n.id]["until"] > w.time
    ]
    showers = [
        n for n in nodes if n.kind == "shower" and n.owner and w.data[n.id]["previous"]
    ]
    sadness = [e for e in w.enemies.values() if e.kind == "sadness"]
    for n in nodes:
        if not n.owner:
            n.eff = n.inp = n.out = n.cost = 0.0
    for h in w.hubs:
        h.fake = fsum(v.get(h.id, 0.0) for v in w.projections.values())
        m = h.h
        real = h.real
        shared = T.rest_cap
        q = T.habit_min + (1 - T.habit_min) * exp(-T.habit_rate * w.data[h.id]["habit"])
        prev = h
        for i in h.chain:
            n = w.nodes[i]
            k = n.kind
            d = w.data[i]
            s = w.spec(k)
            if w.pte:
                eta = w.pte.transmit(prev.pos, n.pos, w.time, obstacles,w.routes[prev.id,i])
                w.edge_values[prev.id, i] = (m, m * eta)
                m *= eta
                real *= eta
                prev = n
            n.inp = m
            local = fields.sample(w.field_state, n.pos, pte=w.pte)
            score, cost_mul, eff_mul = fields.modifiers(k, local)
            eligible = k != "immerse" or (R.growth and score > R.threshold)
            started = eligible and m >= s.min_m * q
            cost_q = max(R.floor, q * cost_mul) if local else q
            base = (
                s.min_eff
                + (s.max_eff - s.min_eff)
                * min(1, (m / q - s.min_m) / (s.max_m - s.min_m))
                if started
                else 0.0
            )
            dest = targets(w, n)
            projector = k in ("plan", "daydream")
            fixed = (
                min(m, s.a * cost_q + (T.phone_cost if d["phone"] else 0))
                if started
                else 0.0
            )
            n.cost = (
                min(m - fixed, s.b * base * (1 if projector else cost_q))
                if dest or not projector
                else 0.0
            )
            gain = sum(
                T.read_gain * w.data[r.id]["previous"]
                for r in reads
                if w.data[r.id]["selected"] == k
                and dist(n.pos, r.pos) <= w.spec("read").attack_range
            )
            stacks = sum(dist(n.pos, e.pos) <= T.aura for e in sadness) + sum(
                a == i and end > w.time for a, end in w.effects
            )
            shower_count = sum(
                dist(n.pos, r.pos) <= w.spec("shower").attack_range for r in showers
            )
            n.eff = min(
                T.eff_cap,
                base
                * (1 + gain)
                * efficiency_factor(w, n, shower_count) ** stacks
                * eff_mul
                * (
                    1 + C.eff_gain * max(-1, min(1, w.pte.tide(n.pos, w.time)))
                    if w.pte
                    else 1
                ),
            )
            paid = (
                (n.cost + (fixed * T.calendar if d["gear"] == "calendar" else 0))
                if dest
                else 0.0
            )
            projected = min(T.projection_cap, paid * n.eff / base) if base else 0.0
            real_paid = paid * min(1, max(0, real / n.inp)) if n.inp else 0
            fake_paid = paid - real_paid
            if local and R.protect_projection and base and fake_paid > 0:
                ratio = n.eff / base
                projected = min(
                    T.projection_cap,
                    real_paid * ratio + fake_paid * min(R.fake_ratio, ratio),
                )
            if projected:
                w.next_fake[i] = {j: projected / len(dest) for j in dest}
            m = max(0.0, m - fixed - n.cost)
            recovery = (
                min(shared, T.rest_fake * m / (T.rest_half + m)) if k == "rest" else 0.0
            )
            shared -= recovery
            consumers = [e for e, vs in w.absorb.items() if vs.get(i, 0) > w.time]
            taken = min(
                m + recovery, len(consumers) * T.drain * w.c.world.target_motivation
            )
            for e in consumers:
                w.drained[e] = w.drained.get(e, 0) + taken / len(consumers)
            real_in = real
            real = real * m / n.inp if n.inp else 0.0
            m += recovery
            real = real * (m - taken) / m if m else 0.0
            m -= taken
            n.out = m
            w.ledger[i] = dict(
                started=started,
                eligible=eligible,
                field_values=local,
                field_score=score,
                field_cost_mul=cost_mul,
                field_eff_mul=eff_mul,
                real_paid=real_paid,
                fake_paid=fake_paid,
                status=(
                    "WAITING_FIELD"
                    if not eligible
                    else "RUNNING" if started else "WAITING_MOTIVATION"
                ),
                base=base,
                fixed=fixed,
                paid=paid,
                bonus=max(0.0, projected - paid),
                projected=projected,
                recovery=recovery,
                taken=taken,
                real_in=real_in,
                real_out=real,
                gain=gain,
                stacks=stacks,
            )
            w.outputs[k] += n.eff
            if k == "eat":
                w.income += (
                    s.energy_per_second * n.eff * eat_factor(w, n, "energy_factor")
                )
                w.food += n.eff * eat_factor(w, n, "vit_factor")
        if w.pte and h.chain and h.kind == "daily":
            eta = w.pte.transmit(prev.pos, h.pos, w.time, obstacles,w.routes[prev.id,h.id])
            w.edge_values[prev.id, h.id] = (m, m * eta)
            w.ledger[prev.id]["return_real"] = real * eta
        h.out = m
    san, vit, strength, mood = w.attributes
    w.san = (
        san
        + (w.sleep_support if w.adaptive else w.outputs["sleep"])
        * w.spec("sleep").san_bonus
    )
    w.radius = sqrt(w.san)
    san_geometry.update(w)
    w.state = type_state(
        w,
        w.san,
        sum(n.kind == "imagination" for n in nodes) * w.c.self_state.load,
        vit,
        strength,
        mood,
    )
    w.passive = w.c.self_state.passive * (0.6 + vit / 250 + mood / 1000)
    w.income *= 0.8 + vit / 400


def type_state(w, *args):
    from .world import SelfState

    return SelfState(*args)


def evolve(w, dt):
    a = w.attributes
    _, v, s, m = a
    o = w.outputs
    burden = LEVELS[w.mode].burden if w.mode in LEVELS else 1
    sat = lambda x: 2 * x / (1 + x)
    rates = [
        -T.san_loss + T.san_gain * sat(o["sleep"]) - w.state.overload * 0.01,
        T.nutrition * sat(w.food) + T.sleep_vit * sat(o["sleep"]) - T.vit_loss * burden,
        T.training * sat(o["exercise"]) - T.strength_loss + (v - 70) / 500,
        T.calm * sat(o["meditate"] + o["play"])
        + (w.history[1] - 65) / 150
        - T.mood_loss * burden,
    ]
    for i, rate in enumerate(rates):
        w.history[i] += (a[i] - w.history[i]) * (1 - exp(-dt / T.history))
        w.noise[i] = max(
            -T.noise,
            min(
                T.noise,
                w.noise[i] * exp(-dt / T.memory)
                + w.rng["self"].uniform(-1, 1) * T.noise * sqrt(dt / T.memory),
            ),
        )
        a[i] = max(
            0 if i else T.san_floor,
            min(
                100 if i else T.san_cap,
                a[i] + (rate + w.noise[i]) * dt * (0.5 if w.adaptive and i == 0 else 1),
            ),
        )


def integrate(w, t, end):
    start = t
    speed = {i: 1.0 for i in w.ruins}
    for n in w.nodes.values():
        if n.kind == "clean" and n.eff:
            nearby = [
                (b.end, b.id)
                for b in w.ruins.values()
                if dist(b.pos, n.pos) <= w.spec("clean").attack_range
            ]
            if nearby:
                speed[min(nearby)[1]] += T.clean_rate * n.eff
    groups = {}
    due = {}
    for i, b in w.ruins.items():
        due[i] = t + (b.end - t) / speed[i]
        if b.owner:
            groups[b.owner] = max(groups.get(b.owner, t), due[i])
    erosion = w.erosion
    limit = w.c.injury.fail_threshold
    for u in sorted({end} | {v for v in due.values() if t < v < end}):
        broken = fsum(w.rate(i) for i, v in groups.items() if v > t)
        heal = T.rest_heal * w.outputs["rest"]
        if not (broken or erosion):
            heal += T.heal * w.state.vit / 100 * (0.5 + w.state.mood / 200)
        net = broken + erosion - heal
        if net > 0 and w.injury + net * (u - t) >= limit - 1e-12:
            u = min(u, t + (limit - w.injury) / net)
            w.ended = u
            w.phase = "failed"
            w.event(u, "failed")
        w.injury = limit if w.ended is not None else max(0, w.injury + net * (u - t))
        w.direct += erosion * (u - t)
        w.broken_injury += broken * (u - t)
        t = u
        if w.ended is not None:
            break
    dt = t - start
    for i, b in list(w.ruins.items()):
        b.end -= (speed[i] - 1) * min(dt, due[i] - start)
        if due[i] <= t + EPS:
            del w.ruins[i]
            w.event(due[i], "repaired", i, origin=b.pos)
            for e in w.enemies.values():
                if e.target == i:
                    e.target = 0
    w.lost = {i: v for i, v in w.lost.items() if groups.get(i, 0) > t + EPS}
    w.energy += (w.income + w.passive) * dt
    w.authorized = set()
    for i, n in w.nodes.items():
        d = w.data[i]
        if n.kind == "play" and n.eff:
            if w.energy + EPS >= T.play_cost * dt:
                w.energy = max(0, w.energy - T.play_cost * dt)
                w.authorized.add(i)
            else:
                w.outputs["play"] -= n.eff
        if n.hub:
            if d["gear"] == "habit" and n.chain:
                d["habit"] += dt
            if d["gear"] == "reserve":
                surplus = (
                    w.ledger[n.chain[-1]].get(
                        "return_real", w.ledger[n.chain[-1]]["real_out"]
                    )
                    if n.chain
                    else n.real
                )
                d["reserve"] = max(
                    T.reserve_min,
                    min(
                        1,
                        d["reserve"]
                        + (-1 if surplus > EPS else 1) * T.reserve_rate * dt,
                    ),
                )
        else:
            amount = T.hp_regen * max(0, t - max(start, d["last"] + T.hp_delay))
            if n.kind == "refuse":
                amount += T.refuse_regen * n.eff * dt
            n.hp = min(w.spec(n.kind).hp, n.hp + amount)
    if w.adaptive:
        w.sleep_support += (w.outputs["sleep"] - w.sleep_support) * (1 - exp(-dt / 2))
    evolve(w, dt)
    accumulate(w, dt)
    if w.field_state is not None and dt > 0:
        fields.advance(w, dt * 0.5)


def periodic(w, t):
    for i, n in w.nodes.items():
        d = w.data[i]
        d["previous"] = n.eff
        if d["gear"] == "phone" and t + EPS >= d["phone_due"]:
            d.update(
                phone=w.rng["phone"].random() < T.phone_chance,
                phone_due=t + T.phone_period,
            )
        if n.kind == "read" and n.eff and t + EPS >= d["due"]:
            keys = sorted(
                {
                    a.kind
                    for a in w.nodes.values()
                    if not a.hub
                    and a.kind != "read"
                    and dist(a.pos, n.pos) <= w.spec("read").attack_range
                }
            )
            d.update(
                selected=w.rng["read"].choice(keys) if keys else "",
                due=t + w.spec("read").attack_interval,
                until=t + T.read_duration,
            )


def objective(w, dt):
    if w.ended is not None:
        return
    w.unlocked.update(
        k
        for k, due in CONFIG.unlocks._asdict().items()
        if w.other_time + w.time + EPS >= due
    )
    if w.mode == "routine":
        if w.time + EPS >= w.reward_due:
            pool = sorted(set(CONFIG.endless.pool) & w.unlocked - w.granted)
            w.reward_due += CONFIG.endless.period
            if not R.growth or w.field_state is None:
                pool = [k for k in pool if k != "immerse"]
            if pool:
                w.offer_id += 1
                w.offer = tuple(w.rng["offer"].sample(pool, min(3, len(pool))))
                w.phase = "reward"
                w.seen.update(w.offer)
        return
    if w.mode not in LEVELS:
        return
    l = LEVELS[w.mode]
    if w.boss_id:
        if w.boss_id not in w.enemies:
            w.victory = True
            w.ended = w.time
            w.phase = "victory"
            w.event(w.time, "victory")
        return
    if w.state.vit >= l.vit and w.state.mood >= l.mood:
        w.progress = min(l.duration, w.progress + dt)
        w.lapse = max(0.0, w.lapse - l.recovery * dt)
        if w.progress + EPS >= l.duration:
            w.phase = "boss"
            w.boss_id = spawn(w, l.boss, w.time).id
            w.summon_due = w.time + l.period
    else:
        old = w.lapse
        w.lapse += dt
        w.progress = max(
            0,
            w.progress - l.decay * (max(0, w.lapse - l.grace) - max(0, old - l.grace)),
        )


def step(w):
    if w.ended is not None or w.offer:
        return
    dt = w.c.simulation.dt
    t = (w.tick + 1) * dt
    sanitize(w)
    w.tide(t, dt)
    refresh(w)
    pending = {
        i: motivation.bonus(row["field_score"], w.nodes[i].eff)
        for i, row in w.ledger.items()
        if w.nodes[i].kind == "immerse" and row["started"]
    }
    proposals = w.next_fake
    integrate(w, w.time, t)
    if w.ended is not None:
        return
    generate(w, t)
    for e in list(w.enemies.values()):
        advance(w, e, t, dt)
    combat(w, t)
    if w.pte:
        from .terrain import C
        from .encounters import damage

        for node in list(w.nodes.values()):
            if not node.hub:
                depth = max(0, -w.pte.tide(node.pos, t) - C.threshold)
                if depth:
                    damage(w, 0, node.id, C.damage_rate * depth**2 * dt, t)
    periodic(w, t)
    motivation.commit(w, pending)
    w.projections = proposals
    san_geometry.advance(w)
    w.tick += 1
    sanitize(w)
    refresh(w)
    if w.pte:
        w.pte.reveal(w)
    objective(w, dt)
