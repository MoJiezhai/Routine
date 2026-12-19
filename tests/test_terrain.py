import json
import numpy as np
import pytest
from routine.terrain import Terrain, cells
from routine.world import World
from routine.session import digest
from routine.storage import snapshot, restore
from routine.content import FIRST, validate_terrain, TERRAIN
from routine.fields import environment


def test_tiles():
    p = Terrain(91)
    old = p.tile(-1, 0)
    for x in range(180):
        p.tile(x, 0)
    for a, b in zip(old, p.tile(-1, 0)):
        assert np.array_equal(a, b)
    for i in (-1, 0):
        for j in (-1, 0):
            m, e = p.tile(i, j)
            assert ((e[:3] > 0).sum(axis=0) <= 1).all()
    assert all(
        p.free((x, y), 0.1)
        for x in range(-4, 5)
        for y in range(-4, 5)
        if x * x + y * y <= 16
    )


def test_edge_and_restore():
    w = World(3, "lab03")
    assert w.command("place", "read", (1, 0)) == "OK"
    assert w.command("insert", 1, 2) == "OK"
    a, b = w.edge_values[1, 2]
    assert a > b == w.nodes[2].inp
    before = digest(w)
    w.refresh()
    assert digest(w) == before
    w.step()
    other = restore(json.loads(json.dumps(snapshot(w))), w.c)
    for _ in range(4):
        w.step()
        other.step()
        assert digest(w) == digest(other)


def test_rules():
    assert World(1, FIRST).pte is None
    assert World(1, "routine", expansion=False).pte is None
    with pytest.raises(ValueError):
        validate_terrain(dict(TERRAIN, permeability=1.1))
    assert {(i, j) for i, j, _ in cells((-0.2, -0.2), (0.2, 0.2))} >= {(-1, 0), (0, -1)}


def test_abyss_and_projection():
    w = World(3, "lab03")
    p = w.pte
    for x in range(5, 55):
        if p.at(x * 8, 0) == 1:
            break
    assert p.at(x * 8, 0) == 1
    assert w.command("place", "plan", (1, 0)) == "OK"
    assert w.command("place", "imagination", (2, 0)) == "OK"
    while not p.free((x, 0), 0.45):
        x += 1
    w.nodes[2].pos = (x, 0)
    assert w.command("insert", 1, 2) == "OK"
    assert w.nodes[2].inp > 0
    assert w.edge_values[1, 2][1] == w.nodes[1].h * p.transmit(
        (0, 0), (x, 0), w.time, (), w.routes[1, 2]
    )
    assert restore(snapshot(w), w.c).nodes[2].owner == 1
    assert w.command("project", 2, 3) == "OK"


def test_faces_and_tide():
    p = Terrain(3)
    _, mask, faces, _, _ = environment(p, -48, -48, 96, 96)
    assert (mask == 1).any()
    for _, perm, _ in faces:
        assert not perm[mask == 1].any()
    a = p.water(0, 0, 12)
    assert np.array_equal(a, Terrain(3).water(0, 0, 12))
    assert not a[:, p.tile(0, 0)[0] != 0].any()
    assert not a.flags.writeable


def test_ribbon_length_and_return(monkeypatch):
    from math import dist, exp
    from routine.content import PTE

    w = World(3, "lab03")
    for kind, pos in (("read", (3, 0)), ("study", (1, 0))):
        assert w.command("place", kind, pos) == "OK"
    monkeypatch.setattr(w.pte, "water", lambda *_: np.zeros((2, 64, 64)))
    assert w.command("insert", 1, 2) == "OK"
    a, b = w.nodes[1].pos, w.nodes[2].pos
    assert w.routes[1, 2] != w.routes[2, 1][::-1]
    for edge in [(1, 2), (2, 1)]:
        route = w.routes[edge]
        length = sum(dist(p, q) for p, q in zip(route, route[1:]))
        assert length > dist(a, b)
        sent, received = w.edge_values[edge]
        assert sent > 0
        assert received == pytest.approx(sent * exp(-PTE.length_loss * length))
    assert w.nodes[2].inp == w.edge_values[1, 2][1]


def test_endless_catalog(tmp_path):
    from routine.storage import Store
    from routine.encounters import spawn

    w = World(3, "routine")
    w.granted.update({"read", "habit"})
    spawn(w, "anger", 0)
    store = Store(tmp_path)
    store.sync(w, "test")
    assert {"read", "habit", "anger"} <= set(Store(tmp_path).profile["seen"])
