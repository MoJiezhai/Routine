import pytest
from routine.world import World


def test_balance():
    w = World(3, "lab03")
    old = World(3, "lab03", expansion=False)
    for k in ("exercise", "play", "study", "meditate"):
        assert w.spec(k).attack_range == pytest.approx(old.spec(k).attack_range * 1.5)
    assert w.spec("read") == old.spec("read")
    for t in (old, w):
        assert t.command("place", "sleep", (1, 0)) == "OK"
        assert t.command("insert", 1, 2) == "OK"
        t.step()
    assert 0 < w.sleep_support < 0.1
    assert w.attributes[0] - 16 == pytest.approx(
        (old.attributes[0] - 16) * 0.5, abs=0.001
    )
    assert max(v for x, y, v in w.san_sources if x == 1) == 0.05


def test_fatigue_recovery_and_pressure():
    from routine.sources import severity, accumulate, generate

    w = World(3, "lab03")
    w.energy = 500
    for i in range(1, 9):
        import math

        pos = (2 * math.cos(i * math.pi / 4), 2 * math.sin(i * math.pi / 4))
        assert w.command("place", "read", pos) == "OK"
        assert w.command("insert", i, i + 1) == "OK"
    times = []
    for j in range(6000):
        accumulate(w, 0.1)
        w.sources = {"fatigue/0": w.sources["fatigue/0"]}
        before = len(w.enemies)
        generate(w, j * 0.1)
        if len(w.enemies) > before:
            times.append(j * 0.1)
    print("8 actions, 600s", times)
    assert 0 < len(times) <= 15 and times[0] > 150
    assert w.data[1]["fatigue"] <= 30
    for i in w.nodes[1].chain:
        w.nodes[i].eff = 0
    severity(w, 120)
    assert w.data[1]["fatigue"] < 20
