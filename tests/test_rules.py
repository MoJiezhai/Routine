from copy import deepcopy
from math import isclose, dist, exp
import pytest
from routine.world import World, flow, KINDS, Ruin, Random
from routine.session import Session, digest
from routine.config import DEFAULT, validate


def sim():
    w = World(123, "sandbox")
    return w


def test_displacement_is_independent_of_defeat():
    w = sim()
    e = w.spawn(0)
    e.entered, e.target = True, 1
    x, y = e.pos
    hp = e.hp
    assert w.displace_enemy(e.id, 1.5, -2)
    assert e.pos == (x + 1.5, y - 2)
    assert e.hp == hp and e.entered and e.target == 1 and w.kills == 0
    before = digest(w)
    assert not w.displace_enemy(e.id, float("nan"), 0)
    assert not w.displace_enemy(-1, 0, 1)
    assert digest(w) == before


def run(w, n):
    for _ in range(n):
        w.step()


def add(w, k="imagination", p=(2, 0), after=None):
    assert w.command("place", k, p) == "OK"
    if after:
        assert w.command("insert", after, w.serial) == "OK"
    return w.nodes[w.serial]


@pytest.mark.parametrize(
    "group,key,x",
    [
        ("world", "initial_san", float("nan")),
        ("world", "unknown", 3),
        ("simulation", "dt", 0),
        ("anger", "attack_interval", -1),
        ("rage", "probability_per_second", 1.1),
        ("action.plan", "min_m", 6),
        ("action.eat", "max_eff", 1.2),
    ],
)
def test_contract(group, key, x):
    data = deepcopy(DEFAULT)
    d = data
    for k in group.split("."):
        d = d[k]
    d[key] = x
    with pytest.raises(ValueError):
        validate(data)


def test_T01():
    w = sim()
    run(w, 1000)
    h = w.nodes[1]
    assert (w.time, h.base, h.real, h.fake, round(w.energy, 8), w.injury) == (
        100,
        100,
        100,
        0,
        160,
        0,
    )


def test_T02_T03_E03_EM08():
    w = sim()
    h = add(w)
    h.hp = 82
    assert w.command("close", 2, 2) == "OK"
    assert (h.id, h.hp, h.pos, h.real) == (2, 82, (2, 0), 0)
    run(w, 120)
    assert isclose(h.base, 50 * (1 - exp(-1)))
    for n in w.hubs:
        n.real = n.base = 50
    w.command("destroy", 2)
    assert w.nodes[1].real == 50
    run(w, 120)
    assert isclose(w.nodes[1].base, 100 - 50 / exp(1))


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_T04(seed):
    w = World(seed, "sandbox")
    for i in range(2, 21):
        h = w.create("imagination", (i, 1))
        w.daily(h, w.time)
        for _ in range(40):
            w.step()
            assert abs(sum(n.real - n.base for n in w.hubs)) < 1e-9
            assert all(
                n.real >= 0 and abs(n.real - n.base) <= 5.00000001 for n in w.hubs
            )


@pytest.mark.parametrize("k", KINDS[:4])
def test_T05_T06_T07_E21(k):
    a = sim().spec(k)
    assert flow(a, a.min_m - 1e-6) == (0, a.min_m - 1e-6, 0)
    assert flow(a, a.min_m)[0] == a.min_eff
    assert flow(a, a.max_m)[0] == flow(a, 300)[0] == a.max_eff
    for i in range(30001):
        x, o, b = flow(a, i / 100)
        assert 0 <= o <= i / 100
        if x:
            assert abs(o + a.a + b - i / 100) < 1e-8


def test_T08_T09_T22_E06_E14():
    w = sim()
    a = add(w, "plan", (1, 0), 1)
    assert a.out == 98
    b = add(w, "plan", (-1, 0), 1)
    h = add(w)
    w.command("project", a.id, h.id)
    w.command("project", b.id, h.id)
    assert b.out == 73 and h.fake == 0
    run(w, 3)
    assert h.fake == 50
    w.command("close", h.id, h.id)
    assert h.fake == 50 and a.target == h.id
    w.command("project", b.id, 1)
    assert h.fake == 25 and w.nodes[1].fake == 0
    e = w.spawn(w.time)
    e.entered = True
    e.target = a.id
    e.pos = a.pos
    a.hp = 1
    w.step()
    assert a.id not in w.committed and not h.fake
    w.command("project", b.id, h.id)
    w.command("destroy", h.id)
    assert b.target == 0


def test_T10abc():
    w = sim()
    a = add(w, "plan", (1, 0), 1)
    w.command("project", 2, 1)
    for _ in range(100):
        w.nodes[1].real = 30
        w.refresh()
        w.committed = w.next_fake
    assert isclose(w.committed[2][1], 19.2857142857)
    h = add(w)
    b = add(w, "plan", (-1, 0), h.id)
    w.command("project", 2, h.id)
    w.command("project", b.id, 1)
    w.committed = {2: (h.id, 25.0)}
    w.nodes[1].real = 0
    for _ in range(100):
        w.refresh()
        w.committed = w.next_fake
        assert sum(n.h for n in w.hubs) <= 25
    assert not w.committed


def test_T11_T12_T13_E01_E02():
    w = sim()
    a = add(w, "sleep", (0.9, 0), 1)
    assert w.san == 25
    b = add(w, "imagination", (-4.54, 0))
    w.command("detach", 2)
    assert w.san == 16
    w.command("insert", 3, 2)
    assert w.command("close", 3, 3) == "NOT_TAIL"
    w.command("close", 3, 2)
    assert b.chain == [2] and b.pos == (-4.54, 0)
    w.energy = 0
    for p in [(1e3, 0), (float("inf"), 0), (0, 0), (1, 2)]:
        before = digest(w)
        assert w.command("place", "sleep", p) != "OK" and digest(w) == before
    w = sim()
    assert w.placement("eat", (0.89999, 0)) == "COLLISION"
    assert w.placement("eat", (4, 0)) == "OK"
    assert w.placement("eat", (4.0001, 0)) == "OUTSIDE_SAN"
    a = add(w, "eat", (4, 0), 1)
    for p in [(-2, 0), (-2, 1.3), (-2, -1.3)]:
        add(w, p=p)
    assert dist(a.pos, w.center) > 4 and a.eff == 1


def test_T14_T15_E17():
    w = sim()
    a = add(w, "eat", (1, 1), 1)
    b = add(w, "sleep", (-2, -1), 2)
    a.pos = (20, 0)
    w.refresh()
    e = w.spawn(0)
    e.entered = True
    w.choose(e)
    assert e.target == a.id
    a.pos = (0, 1)
    w.refresh()
    add(w, p=(3, 0))
    w.choose(e)
    assert e.target == a.id
    w.command("detach", a.id)
    assert not e.target
    w.choose(e)
    assert e.target
    w.command("destroy", e.target)
    assert not e.target


def test_T16a_T18_E11_E15():
    w = sim()
    for i, k in enumerate(KINDS[:3]):
        add(w, k, (i + 1, 0), i + 1)
    assert [w.nodes[j].out for j in [2, 3, 4]] == [94, 86, 73]
    assert w.energy == 25
    w.command("detach", 2)
    assert not w.ruins
    w.command("insert", 1, 2)
    w.command("destroy", 2)
    assert w.energy == 25
    run(w, 47)
    assert not w.ruins and isclose(w.injury, 70 / 9)


@pytest.mark.parametrize(
    "power,seconds,expected", [(0, 6, 0), (125, 6, 12.5), (60, 10, 10)]
)
def test_T16b_T17(power, seconds, expected):
    w = sim()
    w.nodes[1].real = power
    w.ruins[2] = Ruin(2, (0, 0), 0.35, 1, 6)
    w.integrate(0, 2)
    w.ruins[3] = Ruin(3, (1, 0), 0.35, 1, 10)
    w.integrate(2, seconds)
    assert isclose(w.injury, expected)


@pytest.mark.parametrize("fake", [True, False])
def test_T19_E05_E20_EM09(fake):
    w = sim()
    a = add(w, "plan", (1, 0), 1)
    if fake:
        w.command("project", a.id, 1)
    w.step()
    w.command("destroy", 1)
    h = 125 if fake else 100
    assert w.lost[1] == h and not a.owner and not a.target
    b = add(w)
    w.command("insert", b.id, 2)
    run(w, 100)
    assert isclose(w.injury, h / 6) and not w.lost and a.owner == b.id


def test_T20():
    w = sim()
    w.injury = 99.95
    add(w, "eat", (1, 0), 1)
    w.lost[3] = 60
    w.ruins[3] = Ruin(3, (3, 3), 0.35, 3, 10)
    w.step()
    assert isclose(w.ended, 0.05) and isclose(w.energy, 85.125) and w.injury == 100


def test_T21_T23_E13_E23_EM04_EM07():
    a, b = World(), World()
    for w in (a, b):
        add(w, "eat", (1, 0), 1)
        add(w, "exercise", (2, 0), 2)
    b.nodes = dict(reversed(b.nodes.items()))
    for w, fps in [(a, 30), (b, 120)]:
        s = Session(w, False)
        for _ in range(30 * fps):
            s.update(1 / fps)
        s.pause(True)
        d = digest(w)
        for _ in range(10 * fps):
            s.update(1 / fps)
        assert digest(w) == d
        s.pause(False)
        s.update(0)
    assert a.tick == 300 and digest(a) == digest(b)


def test_E04_E07_E18_E22():
    w = sim()
    a = add(w, "eat", (1, 0))
    w.command("destroy", 2)
    run(w, 100)
    assert not w.injury and not w.ruins
    b = add(w)
    w.command("close", b.id, b.id)
    for n in w.hubs:
        n.real = n.base = 50
    w.command("destroy", 1)
    w.command("destroy", b.id)
    e = w.spawn(w.time)
    e.entered = True
    w.radius = 0
    w.advance(e, w.time + 0.1, 0.1)
    run(w, 100)
    assert isclose(w.direct, 100 / 6) and isclose(w.injury, 200 / 6) and w.ended is None


def test_E08_E09():
    w = sim()
    a = add(w, "exercise", (1, 0), 1)
    run(w, 100)
    for hp in (1, 100):
        e = w.spawn(w.time)
        e.entered = True
        e.target = 2
        e.pos = a.pos
        e.hp = hp
    e.ready = 99
    w.step()
    assert w.kills == 1 and a.hp == 85 and e.hp == 100


def test_E10():
    w = sim()
    for i in (1, 2):
        a = add(w, "eat", (i, 0), 1)
        a.hp = 1
        e = w.spawn(0)
        e.entered = True
        e.pos = a.pos
        e.target = a.id
    w.step()
    assert [b.end for b in w.ruins.values()] == [6.1, 10.1]


def test_E12_E16_EM06():
    d = deepcopy(DEFAULT)
    d["rage"]["probability_per_second"] = 1.0
    w = World(cfg=validate(d))
    rng = w.rng["rage"].getstate()
    run(w, 200)
    e = w.enemies[2]
    assert (
        5.5 <= dist(e.pos, w.center) <= 6.5
        and e.born == 20
        and not e.until
        and w.rng["rage"].getstate() == rng
    )
    hp = e.hp
    w.step()
    assert e.until > 20 and w.stats(e, w.time)[1] == e.damage * 1.5
    run(w, 51)
    assert e.hp == hp and w.stats(e, w.time)[1] == e.damage


def test_E19():
    w = sim()
    w.energy = 1e6
    r = Random(4)
    for _ in range(1000):
        i, j = r.choices(list(w.nodes) + [0], k=2)
        op = r.choice(
            ["place", "place", "insert", "detach", "destroy", "close", "project"]
        )
        if op == "place":
            w.command(op, r.choice(KINDS), (r.uniform(-4, 4), r.uniform(-4, 4)))
        else:
            w.command(op, i, j)
        w.step()
        assert not w.nodes.keys() & w.ruins.keys()
        assert sorted(i for h in w.hubs for i in h.chain) == sorted(
            n.id for n in w.nodes.values() if not n.hub and n.owner
        )
        assert isclose(
            sum(h.fake for h in w.hubs), sum(v for i, v in w.committed.values())
        )
