import numpy as np
import pytest
from pathlib import Path
from routine.world import World
from routine.session import digest, Session, replay
from routine.storage import snapshot, restore
from routine.motivation import bonus
from routine.audio.score import observe
from routine.rendering.scene import capture


def add(w, k, x):
    assert w.command("place", k, (x, 0)) == "OK"
    assert w.command("insert", w.serial - 1, w.serial) == "OK"


def fill(w, axis, value):
    x, y, a = w.field_state
    grid = np.zeros_like(a)
    grid[0, axis] = value
    grid.flags.writeable = False
    w.field_state = x, y, grid
    w.refresh()


@pytest.mark.parametrize("axis", range(4))
def test_active_only(axis):
    w = World(3, "lab03")
    add(w, "immerse", 1)
    add(w, "immerse", 2)
    fill(w, axis, -0.6)
    n = w.nodes[2]
    assert n.inp == n.out and n.cost == n.eff == 0
    fill(w, axis, -0.8)
    assert w.motivation_target == 100
    w.step()
    assert w.motivation_target == pytest.approx(102)
    d = digest(w)
    for _ in range(4):
        w.refresh()
        observe(w, (0, 0))
        capture(w)
    assert digest(w) == d
    assert w.command("detach", 3) == "OK"
    assert w.motivation_target == pytest.approx(101)
    assert w.command("destroy", 2) == "OK"
    assert w.motivation_target == 100


def test_stable(monkeypatch):
    from routine import fields

    w = World(4, "lab03")
    add(w, "immerse", 1)
    fill(w, 1, 0.8)
    monkeypatch.setattr(fields, "advance", lambda w, dt: None)
    for _ in range(1000):
        w.step()
    assert w.tick == 1000 and w.motivation_target == pytest.approx(101)
    assert sum(h.real for h in w.hubs) == pytest.approx(101, abs=0.1)
    assert bonus(0.8, 0.5) == pytest.approx(0.005)


def test_continue_and_replay(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    w = World(3, "lab03")
    add(w, "study", 1)
    add(w, "immerse", 2)
    session = Session(w)
    path = Path(session.file.name)
    for _ in range(280):
        session.update(0.1)
    session.close()
    assert digest(w) == digest(replay(path, w.c))
    payload = snapshot(w)
    z = restore(payload, w.c)
    for _ in range(20):
        w.step()
        z.step()
    assert digest(w) == digest(z)
    assert w.motivation_target > 100
    payload["schema"] = 3
    with pytest.raises(ValueError):
        restore(payload, w.c)


def test_guard():
    w = World(0, "lab03")
    add(w, "plan", 1)
    w.command("project", 2, 1)
    w.projections = {2: {1: 100}}
    fill(w, 1, 0.9)
    b = w.ledger[2]
    assert b["fake_paid"] > 0 and b["paid"] == w.spec("plan").b
    assert b["projected"] < b["paid"] * w.nodes[2].eff / b["base"]
    assert w.motivation_target == 100
