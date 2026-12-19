"""Deterministic movement, attacks and per-hit reactions."""

from collections import deque
from math import dist, exp, tau
from . import san_geometry as geo
from .content import T, ENEMIES

EPS = 1e-9
ATTACK = ("exercise", "meditate", "play", "study")


def spawn(w, k, t, pos=None, generation=0, owner=0):
    from .world import Enemy, offset

    a = w.c.anger if k == "anger" else ENEMIES[k]
    r = w.rng["spawn"]
    s = w.c.spawn
    if pos is None and w.geometry is not None:
        pos = geo.outside(w, r, s, a.radius)
    if pos is None:
        pos = offset(
            w.center,
            w.radius + r.uniform(s.padding_min, s.padding_max),
            r.random() * tau,
        )
    u = t / s.difficulty_time if w.mode == "routine" else 0
    size = T.child if generation else 1
    hp = a.hp * (1 + s.hp_growth * u) * size
    e = Enemy(
        w.uid(),
        tuple(pos),
        hp,
        min(max(a.speed, s.speed_cap), a.speed * (1 + s.speed_growth * u)),
        a.damage * (1 + s.damage_growth * u) * size,
        a.attack_interval if k == "anger" else a.interval,
        t,
        a.radius * size**0.5,
        kind=k,
    )
    if w.pte:
        retry = w.pte.rng("spawn", e.id)
        for attempt in range(48):
            entry = geo.nearest(w.geometry, e.pos) if w.geometry else w.center
            if w.pte.clear(e.pos, entry, e.radius, k) and (
                attempt == 0 or not geo.contains(w, e.pos)
            ):
                break
            e.pos = (
                geo.outside(w, retry, s, e.radius)
                if w.geometry
                else offset(w.center, w.radius + s.padding_min, attempt * 2.39996)
            )
        else:
            return None
    w.enemies[e.id] = e
    w.foes[e.id] = dict(
        generation=generation, owner=owner, max_hp=hp, path=(), next_plan=0, lock=0
    )
    w.seen.add(k)
    w.event(t, "spawn", e.id)
    return e


def stats(w, e, t):
    f = w.c.anger.rage_multiplier if e.kind == "anger" and t < e.until else 1.0
    sprint = (
        T.dash_speed
        if e.kind == "impulse" and (t - e.born) % T.dash_period < T.dash_duration
        else 1.0
    )
    bonus = 1 + T.drain_power * w.drained.get(e.id, 0) / w.c.world.target_motivation
    return e.speed * f * sprint, e.damage * f * bonus, e.interval / f


def route(w, e, b):
    meta = w.foes[e.id]
    path = meta.get("route", ())
    if path and path[-1] == b and w.pte.clear(e.pos, path[0], e.radius, e.kind):
        return path
    return w.pte.path(e.pos, b, e.radius, e.kind)


def walk(w, e, b, delta, stop=0):
    from .world import move

    if not w.pte:
        return move(e.pos, b, delta, stop)
    path = route(w, e, b)
    if not path:
        return e.pos
    p = move(e.pos, path[0], delta, stop if len(path) == 1 else 0)
    w.foes[e.id]["route"] = path[1:] if p == path[0] else path
    return p


def choose(w, e):
    def valid(n):
        return not w.pte or bool(route(w, e, n.pos))

    if e.kind == "guilt" and (ruins := [i for i, n in w.ruins.items() if valid(n)]):
        e.target = min(ruins, key=lambda i: (dist(e.pos, w.ruins[i].pos), i))
        return
    if (
        e.target in w.nodes
        and w.eligible(w.nodes[e.target])
        and valid(w.nodes[e.target])
    ):
        return
    e.target = 0
    items = [n for n in w.nodes.values() if w.eligible(n) and valid(n)]
    if not items:
        return
    items = [n for n in items if not n.hub and not geo.contains(w, n.pos)] or items
    weights = [
        dist(n.pos, w.center) ** 2 * (T.refuse_weight if n.kind == "refuse" else 1)
        for n in items
    ]
    rng = w.rng["target"]
    target = rng.choices(items, weights)[0] if sum(weights) else rng.choice(items)
    guards = [
        n
        for n in w.nodes.values()
        if n.kind == "accompany" and n.eff and n.owner == target.owner and valid(n)
    ]
    e.target = min(guards, key=lambda n: n.id, default=target).id


def waypoint(w, e, b, t):
    d = w.foes[e.id]
    a = e.pos
    length = dist(a, b)
    if length < EPS:
        return b
    if t + EPS >= d["next_plan"] or d["lock"] != e.target:
        normal = ((a[1] - b[1]) / length, (b[0] - a[0]) / length)
        towers = [
            (n, w.spec(n.kind))
            for n in w.nodes.values()
            if n.kind in ATTACK and n.eff and (n.kind != "play" or n.id in w.authorized)
        ]

        def cost(p, q):
            size = dist(p, q)
            risk = 0.0
            for j in range(8):
                pt = tuple(x + (y - x) * (j + 0.5) / 8 for x, y in zip(p, q))
                risk += sum(
                    s.damage * n.eff / s.attack_interval
                    for n, s in towers
                    if dist(pt, n.pos) <= s.attack_range
                )
            return size * (1 + T.risk * risk / (8 * e.speed))

        candidates = [(cost(a, b), 0, ())]
        for j, k in enumerate((-1, 1, -2, 2), 1):
            p = tuple(
                (x + y) / 2 + k * T.avoid_offset * z for x, y, z in zip(a, b, normal)
            )
            candidates.append((cost(a, p) + cost(p, b), j, p))
        d.update(path=min(candidates)[2], lock=e.target, next_plan=t + T.avoid_period)
    if d["path"] and dist(a, d["path"]) <= EPS:
        d["path"] = ()
    return d["path"] or b


def reach(w, e):
    return w.c.anger.attack_range if e.kind == "anger" else ENEMIES[e.kind].reach


def advance(w, e, t, dt):
    from .world import move

    if e.born >= t - EPS:
        return
    c = w.c.rage
    if (
        e.kind == "anger"
        and (not e.until or t + EPS >= e.until + c.cooldown)
        and w.rng["rage"].random() < 1 - (1 - c.probability_per_second) ** dt
    ):
        e.until = t + c.duration
        w.event(t, "rage", e.id)
    delta = stats(w, e, t)[0] * dt
    if not e.entered:
        if not any(map(w.eligible, w.nodes.values())) and not (
            e.kind == "guilt" and w.ruins
        ):
            return
        if not geo.contains(w, e.pos):
            # Clamp to the nearest boundary, so a fast step cannot skip a narrow island.
            target = geo.nearest(w.geometry, e.pos) if w.geometry else w.center
            if w.pte and not route(w, e, target):
                target = w.center
            e.pos = walk(w, e, target, delta)
        if geo.contains(w, e.pos):
            e.entered = True
            choose(w, e)
        return
    choose(w, e)
    if e.target:
        b = (w.nodes.get(e.target) or w.ruins[e.target]).pos
        if dist(e.pos, b) <= reach(w, e) and (
            not w.pte or w.pte.clear(e.pos, b, e.radius, e.kind)
        ):
            return
        p = waypoint(w, e, b, t) if e.kind == "avoidance" else b
        if w.pte and not route(w, e, p):
            p = b
        e.pos = walk(w, e, p, delta, reach(w, e) if p == b else 0)


def defeat(w, e, t, source):
    meta = w.foes.pop(e.id)
    del w.enemies[e.id]
    w.absorb.pop(e.id, None)
    w.drained.pop(e.id, None)
    w.kills += 1
    w.event(
        t, "kill", e.id, origin=e.pos, source_id=source, target_id=e.id, reason=e.kind
    )
    for d in w.data.values():
        d["hits"].discard(e.id)
    if e.kind == "anxiety" and not meta["generation"]:
        for _ in range(T.split):
            spawn(w, e.kind, t, e.pos, 1, meta["owner"])
    if e.kind == "disappointment":
        w.effects.extend(
            (n.id, t + T.debuff_duration)
            for n in w.nodes.values()
            if not n.hub and dist(e.pos, n.pos) <= T.aura
        )


def damage(w, source, target, amount, t):
    q = deque([(source, target, amount)])
    w.damage_seq += 1
    while q:
        w.queue_peak = max(w.queue_peak, len(q))
        i, j, value = q.popleft()
        n = w.nodes.get(j) or w.enemies.get(j)
        if not n or value <= EPS:
            continue
        loss = min(n.hp, value)
        n.hp -= loss
        a = w.nodes.get(i) or w.enemies.get(i)
        enemy = j in w.enemies
        p = a.pos if a else w.ruins[i].pos if i else (n.pos[0], n.pos[1] + 0.45)
        w.event(
            t,
            "hit" if enemy else "strike",
            p,
            n.pos,
            loss,
            source_id=i,
            target_id=j,
            origin=p,
            target_pos=n.pos,
        )
        if enemy:
            if a and a.kind == "study":
                d = w.data[i]
                xp = T.study_hit if j not in d["hits"] else 0
                d["hits"].add(j)
                d["xp"][n.kind] = (
                    d["xp"].get(n.kind, 0) + xp + (T.study_finish if not n.hp else 0)
                )
            if not n.hp:
                defeat(w, n, t, i)
        else:
            d = w.data[j]
            d["last"] = t
            if i and d["gear"] == "mirror":
                q.append((j, i, loss * T.mirror))
            if a and a.kind == "distraction" and not n.hub and n.owner:
                w.absorb.setdefault(i, {})[j] = t + T.drain_duration
            if not n.hp:
                w.destroy(n, t)


def combat(w, t):
    for i in sorted(w.nodes):
        a = w.nodes.get(i)
        if not a or a.kind not in ATTACK or not a.eff or a.ready > t + EPS:
            continue
        if a.kind == "play" and i not in w.authorized:
            continue
        s = w.spec(a.kind)
        ids = [
            j
            for j, e in w.enemies.items()
            if dist(e.pos, a.pos) <= s.attack_range + EPS
        ]
        if not ids:
            continue
        if a.kind != "meditate":
            ids = [min(ids, key=lambda j: (dist(w.enemies[j].pos, a.pos), j))]
        a.ready = t + s.attack_interval
        for j in sorted(ids):
            if i not in w.nodes or j not in w.enemies:
                continue
            xp = w.data[i]["xp"].get(w.enemies[j].kind, 0)
            power = (1 + T.study_gain * (1 - exp(-xp / T.study_scale))) * (
                0.8 + w.state.strength / 400
            )
            damage(w, i, j, s.damage * a.eff * power, t)
    for i in sorted(w.enemies):
        e = w.enemies.get(i)
        if not e or not e.entered or e.born >= t - EPS:
            continue
        choose(w, e)
        if not e.target or e.ready > t + EPS:
            continue
        n = w.nodes.get(e.target) or w.ruins[e.target]
        if dist(e.pos, n.pos) > reach(w, e) + EPS or (
            w.pte and not w.pte.clear(e.pos, n.pos, e.radius, e.kind)
        ):
            continue
        _, value, cd = stats(w, e, t)
        e.ready = t + cd
        if n.id in w.ruins:
            n.end += T.extend
        else:
            damage(w, i, n.id, value, t)
