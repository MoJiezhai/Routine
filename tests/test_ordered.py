from routine.ribbons import layout
from routine.world import World
from routine.session import digest
from routine.storage import restore, snapshot
from routine.preferences import Preferences


def test_modes(tmp_path):
    pref = Preferences(tmp_path)
    for i in (1, 2, 3, 0):
        pref.save(display=i)
        assert Preferences(tmp_path).display == i


def test_edit_layout():
    w = World(3, "lab03")
    for i, p in enumerate(((2, 0), (2, 1), (0, 1)), 1):
        assert w.command("place", "study", p) == "OK"
        assert w.command("insert", i, i + 1) == "OK"
    old = w.routes
    assert set(old) == {(1, 2), (2, 3), (3, 4), (4, 1)}
    for (a, b), path in old.items():
        assert (path[0], path[-1]) == (w.nodes[a].pos, w.nodes[b].pos)
    w.nodes = dict(reversed(list(w.nodes.items())))
    assert layout(w) is old
    w.step()
    assert w.routes is old
    r = restore(snapshot(w), w.c)
    assert r.routes == old and digest(w) == digest(r)
    assert w.command("detach", 3) == "OK"
    assert set(w.routes) == {(1, 2), (2, 4), (4, 1)}
