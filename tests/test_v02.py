import pytest
from routine.world import World
from routine.session import Session, digest
from routine.presentation_events import Stream


@pytest.mark.parametrize("count", [0, 1, 9])
def test_no_target(count):
    w = World(mode="sandbox")
    w.command("destroy", 1)
    w.command("place", "imagination", (2, 0))
    enemies = [w.spawn(0) for _ in range(count)]
    pos = [e.pos for e in enemies]
    for _ in range(100):
        w.step()
    assert w.direct == pytest.approx(100 / 6 if count else 0)
    assert w.broken_injury == pytest.approx(100 / 6)
    assert pos == [e.pos for e in enemies]
    w.command("close", 2, 2)
    assert not w.erosion and not w.state.load
    w.step()
    assert w.nodes[2].real > 0
    if count:
        assert enemies[0].pos != pos[0]


def test_edit():
    w = World()
    s = Session(w, False)
    s.pause(True)
    for i in range(-2, 3):
        assert s.command("place", "imagination", (i, 2)) == "OK"
    assert w.radius == 4 and w.state.overload == 4
    before = digest(w)
    assert s.command("place", "imagination", (0, -2)) == "SAN_OVERLOAD"
    s.update(2)
    assert digest(w) == before
    assert s.command("place", "eat", (0, -2)) == "OK"
    assert s.command("close", 2, 2) == "OK" and not w.state.free
    assert s.command("destroy", 3) == "OK" and w.state.free == 4
    assert w.time == 0


def test_stream():
    q = Stream(2)
    q.emit("failed", 1)
    a, b = q.read()
    assert q.read()[1] == b
    q.emit("hit", 1)
    q.emit("hit", 2)
    assert q.dropped == 1 and len(q.read(a)[1]) == 1
    assert q.read()[1][0].kind == "failed"
    assert not Stream().read(a)[1]
