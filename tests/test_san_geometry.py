import math
from routine.world import World
from routine import san_geometry as g
from routine.encounters import spawn, advance


def test_area_and_edges():
    w = World(0, "lab03")
    assert w.command("place", "read", (3, 0)) == "OK"
    for p in [(1, 0), (7, 0), (40, 30)]:
        w.nodes[2].pos = p
        for _ in range(20):
            g.advance(w)
        w.refresh()
        assert 0 <= math.pi * w.san - w.geometry.area < 1e-6
        x, y, *_ = w.geometry.edges[0]
        assert g.contains(w, (x, y))
        for _ in range(3):
            e = spawn(w, "anger", 0)
            assert not g.contains(w, e.pos)
            advance(w, e, 1, 1000)
            assert e.entered and g.contains(w, e.pos)
    assert not g.contains(w, w.center)
    assert w.placement("read", w.center) == "OUTSIDE_SAN"


def test_hole():
    w = World(2, "lab03")
    points = tuple(
        (5 * math.cos(i * math.pi / 8), 5 * math.sin(i * math.pi / 8))
        for i in range(16)
    )
    w.geometry = g.build(tuple((*p, 1.0) for p in points), 3500 * g.H**2)
    assert not g.contains(w, (0, 0))
    assert any(math.dist(spawn(w, "anger", 0).pos, (0, 0)) < 4 for _ in range(60))


def test_transition_restore():
    from routine.storage import snapshot, restore

    w = World(3, "lab03")
    assert w.command("place", "read", (3, 0)) == "OK"
    positions = []
    for i in range(6):
        positions.append(max(x for x, *_ in w.geometry.edges))
        assert 0 <= math.pi * w.san - w.geometry.area < 1e-6
        if i == 2:
            z = restore(snapshot(w), w.c)
            assert z.geometry.key == w.geometry.key
        if i >= 2:
            z.step()
        w.step()
        if i >= 2:
            assert z.geometry.key == w.geometry.key
    assert all(a < b for a, b in zip(positions, positions[1:]))
