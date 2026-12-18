import pytest, tomllib
from routine.content import (
    CONFIG,
    PATH,
    FIRST,
    LEVELS,
    T,
    ITEMS,
    validate,
    ACTIONS,
    EMOTIONS,
)
from routine.world import World
from routine.session import Session, digest, replay
from routine.storage import Store, snapshot, restore
from routine.encounters import spawn, damage
from routine.campaign import objective, shares, permission
from routine.sources import density, severity


def lab():
    return World(123, "lab03", expansion=False)


def add(w, k, p, owner=1):
    assert w.command("place", k, p) == "OK"
    i = w.serial
    if owner and k != "imagination":
        h = w.nodes[owner]
        assert w.command("insert", h.chain[-1] if h.chain else owner, i) == "OK"
    return w.nodes[i]


def run(w, n):
    for _ in range(n):
        w.step()


def opening(w):
    add(w, "eat", (-1, 0))
    assert w.command("equip", 2, "ordinary_plate") == "OK"
    add(w, "meditate", (0, 1))
    add(w, "exercise", (1, 0))


def test_config():
    for k, v in [
        ("objective", "unknown"),
        ("temporary", ["mirror"]),
        ("boss", "bogus"),
    ]:
        d = tomllib.loads(PATH.read_text("utf8"))
        d["level"]["body"][k] = v
        with pytest.raises(ValueError):
            validate(d)


def test_plate_and_permissions():
    w = World(123, FIRST)
    a = add(w, "eat", (1, 0))
    old = w.food, w.income
    before = digest(w)
    assert w.command("equip", a.id, "mirror") == "LEVEL_FORBIDDEN"
    assert w.command("equip", 1, "ordinary_plate") == "INCOMPATIBLE_ACCESSORY"
    assert w.command("place", "read", (2, 0)) == "LOCKED_CONTENT"
    assert digest(w) == before
    assert w.command("equip", a.id, "ordinary_plate") == "OK"
    assert old[0] < w.food < 1 and old[1] < w.income < 2
    z = lab()
    add(z, "eat", (1, 0))
    assert z.food == 1 and z.income == 2


def test_replace_atomic():
    w = lab()
    for i in [1, 2]:
        if i == 2:
            add(w, "plan", (1, 0))
        assert w.command("equip", i, "mirror") == "OK"
    run(w, 21)
    w.energy = 0
    d = digest(w)
    assert w.command("replace", 2, "calendar") == "INSUFFICIENT_ENERGY"
    assert digest(w) == d
    w.command("destroy", 2)
    assert 2 not in w.data and w.data[1]["gear"] == "mirror"


def test_victory_and_profile(tmp_path):
    w = World(123, FIRST)
    opening(w)
    run(w, 610)
    assert w.phase == "boss"
    boss = w.boss_id
    w.attributes[1] = 0
    run(w, 400)
    assert w.victory and boss == w.boss_id and w.phase == "victory"
    store = Store(tmp_path)
    store.sync(w, "a")
    p = store.profile.copy()
    store.sync(w, "a")
    assert Store(tmp_path).profile == p and p["cleared"] == [FIRST]
    assert set(LEVELS[FIRST].rewards) <= set(p["unlocked"])
    assert w.command("destroy", 1) == "GAME_OVER"


def test_lapse_and_failure():
    w = World(123, FIRST)
    w.progress = 10
    w.lapse = LEVELS[FIRST].grace - 0.05
    w.attributes[3] = 0
    w.refresh()
    objective(w, 0.1)
    assert w.progress == pytest.approx(10 - 0.05 * LEVELS[FIRST].decay)
    w.injury = 99.99
    w.command("destroy", 1)
    w.step()
    assert w.phase == "failed" and w.tick == 0 and 0 < w.time < 0.1
    objective(w, 1)
    assert not w.victory


def test_replay_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    w = World(123, FIRST)
    opening(w)
    run(w, 440)
    store = Store(tmp_path)
    store.save(1, w, "id")
    z, _ = store.load(1, w.c)
    session = Session(z)
    for _ in range(400):
        session.update(0.1)
    log_path = session.file.name
    session.close()
    run(w, 400)
    assert w.victory and digest(z) == digest(w)
    from pathlib import Path

    assert digest(replay(Path(log_path), w.c)) == digest(w)


def test_offer_and_slots(tmp_path):
    w = World(3, "routine", unlocked=ITEMS)
    store = Store(tmp_path)
    run(w, 300)
    assert len(set(w.offer)) == 3
    d = digest(w)
    run(w, 3)
    assert w.command("choose", 0, w.offer[0]) == "INVALID_OFFER" and d == digest(w)
    store.save(1, w, "a")
    store.save(2, w, "a")
    z, _ = store.load(2, w.c)
    assert digest(z) == d
    k = w.offer[0]
    assert z.command("choose", z.offer_id, k) == "OK" and permission(z, k) == "OK"
    store.slot(1).write_text("{}")
    with pytest.raises(ValueError):
        store.load(1, w.c)
    assert d == digest(w)
    assert sum(store.profile["runs"].values()) == 30
    with pytest.raises(ValueError):
        store.slot("../")


def test_empty_pool():
    w = World(1, "routine")
    w.granted = set(ITEMS)
    run(w, 305)
    assert w.tick == 305 and not w.offer


@pytest.mark.parametrize("k", ACTIONS)
def test_actions(k):
    w = World(123, "lab03") if k == "immerse" else lab()
    a = add(w, k, (1, 0))
    run(w, 10)
    if k == "immerse":
        assert a.out == a.inp and w.ledger[a.id]["status"] == "WAITING_FIELD"
    else:
        assert 0 <= a.out and w.ledger[a.id]["started"]
    assert digest(w) == digest(restore(snapshot(w), w.c))


@pytest.mark.parametrize("k", EMOTIONS)
def test_enemies(k):
    from math import dist

    w = lab()
    e = spawn(w, k, 0)
    assert dist(e.pos, w.center) > w.radius
    run(w, 10)
    assert e.hp > 0 and w.stats(e, 1)[0] > 0


def test_split_mirror():
    w = lab()
    w.command("equip", 1, "mirror")
    e = spawn(w, "anxiety", 0, (0, 0))
    e.hp = 1
    damage(w, e.id, 1, 1000, 1)
    assert w.kills == 1 and len(w.enemies) == T.split
    for a in list(w.enemies.values()):
        assert a.pos == (0, 0)
        damage(w, 1, a.id, 100, 2)
    assert w.kills == 1 + T.split and not w.enemies


def test_meditate_sample():
    w = lab()
    add(w, "meditate", (1, 0))
    e = spawn(w, "anxiety", 0, (0, 0))
    e.hp = 1
    w.step()
    assert w.kills == 1 and all(
        n.hp == w.foes[n.id]["max_hp"] for n in w.enemies.values()
    )


def test_ledger():
    w = lab()
    a = add(w, "plan", (1, 0))
    assert a.out == 98
    h = add(w, "imagination", (2, 0))
    w.command("equip", a.id, "sticky_notes")
    assert w.command("targets", a.id, [1, h.id, 1]) == "OK"
    before = digest(w)
    for _ in range(4):
        w.refresh()
    assert digest(w) == before and not h.fake
    w.step()
    assert h.fake == 12.5 and w.nodes[1].fake == 12.5 and not h.real
    w.command("detach", a.id)
    assert not h.fake and not w.projections


def test_study_play():
    w = lab()
    a = add(w, "study", (1, 0))
    b = add(w, "play", (2, 0))
    w.energy = 0
    e = spawn(w, "stress", 0, (1, 1))
    w.step()
    assert b.eff and not b.ready and w.energy >= 0
    assert w.data[a.id]["xp"]["stress"] == T.study_hit
    damage(w, a.id, e.id, 200, 1)
    assert w.data[a.id]["xp"]["stress"] == T.study_hit + T.study_finish
    assert not w.data[a.id]["hits"]


def test_read_sadness():
    w = lab()
    add(w, "read", (1, 0))
    add(w, "read", (2, 0))
    n = add(w, "plan", (1, 1))
    w.command("project", n.id, 1)
    w.step()
    assert n.eff == pytest.approx(1.4) and n.cost == 25
    for _ in range(2):
        spawn(w, "sadness", 0, n.pos)
    w.refresh()
    assert n.eff == pytest.approx(1.4 * 0.64) and n.cost == 25
    w.step()
    assert w.nodes[1].real == 100


def test_sources_and_geometry():
    w = lab()
    for i in range(3):
        add(w, "eat", (1, i))
    assert severity(w, 0)["monotony", 1] == 1
    run(w, 460)
    assert "monotony" in w.seen
    assert w.data[1]["fatigue"] > 0
    assert density((((0, 0), (2, 2)), ((0, 2), (2, 0))), ()) == 1
    assert density((((0, 0), (2, 2)), ((0, 0), (2, 0))), ()) == 0


def test_rest_and_healing():
    w = lab()
    w.injury = 10
    h = add(w, "imagination", (2, 0))
    r = add(w, "rest", (1, 0), h.id)
    assert not r.eff and not r.out
    run(w, 10)
    assert w.injury < 10
    r.hp = 1
    w.step()
    assert r.hp > 1
    w.command("destroy", r.id)
    run(w, 110)
    assert r.id not in w.ruins and r.id not in w.nodes


def test_guard_priority_and_guilt():
    w = lab()
    n = add(w, "refuse", (1, 0))
    guard = add(w, "accompany", (2, 0))
    e = spawn(w, "stress", 0)
    w.choose(e)
    assert e.target == guard.id
    e.target = n.id
    w.choose(e)
    assert e.target == n.id
    g = spawn(w, "guilt", 0, n.pos)
    g.entered = True
    w.command("destroy", n.id)
    old = w.ruins[n.id].end
    w.step()
    assert g.target == n.id and w.ruins[n.id].end == pytest.approx(old + T.extend)
    w.command("destroy", guard.id)
    assert not g.target
    w.choose(g)
    assert g.target in w.ruins


def test_distraction_competition():
    w = lab()
    n = add(w, "eat", (1, 0))
    enemies = [spawn(w, "distraction", 0) for _ in range(2)]
    for e in enemies:
        damage(w, e.id, n.id, 1, 0)
    w.nodes[1].real = 6
    w.refresh()
    assert n.out == 0 and 0 < w.drained[enemies[0].id] == w.drained[enemies[1].id] < 5
    damage(w, n.id, enemies[0].id, 999, 1)
    assert enemies[0].id not in w.absorb
    w.command("detach", n.id)
    assert not w.absorb


def test_avoidance_and_dash():
    w = lab()
    add(w, "exercise", (0, 1))
    e = spawn(w, "avoidance", 0, (-5, 0))
    e.entered = True
    e.target = 2
    from routine.encounters import waypoint

    assert waypoint(w, e, (5, 0), 0) != (5, 0)
    e.target = 2
    w.advance(e, 0.1, 0.1)
    x = spawn(w, "impulse", 0)
    assert w.stats(x, 0)[0] > w.stats(x, T.dash_duration + 0.1)[0]


def test_habit_reserve_and_weights():
    w = lab()
    a = add(w, "eat", (1, 0))
    w.command("equip", 1, "habit")
    run(w, 30)
    assert a.out > 94
    old = w.data[1]["habit"]
    w.command("detach", a.id)
    assert 0 < w.data[1]["habit"] < old
    w.command("unequip", 1)
    assert not w.data[1]["habit"]
    h = add(w, "imagination", (2, 0))
    w.command("close", h.id, h.id)
    for i in [1, h.id]:
        spawn(w, "obsession", 0).target = i
    assert shares(w, w.hubs) == {1: 0.5, h.id: 0.5}
    w.command("equip", h.id, "reserve")
    run(w, 50)
    assert T.reserve_min <= w.data[h.id]["reserve"] < 1


def test_daydream_calendar():
    w = lab()
    a = add(w, "daydream", (1, 0))
    assert a.out == 98
    for p in [(2, 0), (3, 0)]:
        add(w, "imagination", p)
    w.step()
    assert [h.fake for h in w.hubs] == [0, 11, 11]
    p = add(w, "plan", (0, 1))
    w.command("equip", p.id, "calendar")
    w.command("project", p.id, 1)
    assert w.ledger[p.id]["paid"] == pytest.approx(p.cost + T.calendar * 2)


def test_profile_merge_and_backup(tmp_path):
    s = Store(tmp_path)
    w = World(123, FIRST)
    s.save(1, w, "id")
    w.step()
    s.save(1, w, "id")
    s.sync(World(1, FIRST, unlocked=ITEMS), "other")
    z = World(123, FIRST)
    opening(z)
    run(z, 1000)
    s.sync(z, "new")
    w, _ = s.load(1, w.c, True)
    assert (
        w.tick == 0
        and "mirror" in w.unlocked
        and permission(w, "mirror") == "LEVEL_FORBIDDEN"
    )
    assert permission(w, "rest") == "OK"


def test_maintenance_and_injury():
    w = lab()
    a = add(w, "rest", (1, 0))
    w.injury = 5
    spawn(w, "anger", 0)
    w.command("destroy", 1)
    w.step()
    assert w.injury == pytest.approx(5 + 100 / 600)
    assert not a.owner
    w.command("destroy", a.id)
    w.step()
    assert w.injury == pytest.approx(5 + 300 / 600)


def test_disappointment_shower_and_expiration():
    w = lab()
    n = add(w, "eat", (1, 0))
    add(w, "shower", (1, 1))
    w.step()
    e = spawn(w, "disappointment", w.time, (1, 1))
    damage(w, 2, e.id, 500, w.time)
    w.refresh()
    assert 1 - T.sadness < n.eff < 1
    run(w, 65)
    assert n.eff == 1 and not w.effects
