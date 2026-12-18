import numpy as np
import pytest
from routine import fields as f
from routine.content import validate_fields, FIELDS
from copy import deepcopy


def test_seed_and_readonly():
    s = f.make_state(177)
    assert np.array_equal(s[2], f.make_state(177)[2])
    assert not s[2].flags.writeable and abs(s[2]).max() <= 0.7
    assert not any(f.sample(s, (100, 0)).values())
    for p in ((0, 0), (-1, 2)):
        assert f.sample(s, p) == pytest.approx(
            f.sample(s, (p[0] + 1e-9, p[1])), abs=1e-7
        )
    assert f.modifiers("study", {}) == (0, 1, 1)


def test_sources():
    z = (-22, -22, np.zeros((2, 4, 45, 45)))
    src = [("study", (0, 0), 1)]

    def at(s):
        return f.sample(s, (0, 0))["attention"]

    a = f.evolve(z, src, 0.1)
    b = f.evolve(z, src * 2, 0.1)
    assert 0 < at(a) < at(b) and 0 < f.sample(a, (2, 0))["attention"] < at(a)
    assert at(f.evolve(z, [("daydream", (0, 0), 1)], 0.1)) < 0
    assert (
        0
        < at(f.evolve(a, [("rest", (0, 0), 1)], 0.1))
        < at(f.evolve(a, [], 0.1))
        < at(a)
    )
    z[2][1] = 1
    assert at(f.evolve(z, src, 0.1)) < at(a)
    z[2][1] = 0
    z[2][0, 2] = 0.8
    assert at(f.evolve(z, src, 0.1)) > at(a)
    assert not at(f.evolve(z, [], 0.1))
    far = f.evolve(a, [("study", (30, -30), 1)], 0.1)
    assert f.sample(far, (30, -30))["attention"] > 0 and at(far) > 0


def test_limits():
    d = deepcopy(FIELDS)
    d["actions"]["eat"]["emit"]["unknown"] = 1
    with pytest.raises(ValueError):
        validate_fields(d)
    d = deepcopy(FIELDS)
    d["axes"]["attention"]["diffusion"] = float("nan")
    with pytest.raises(ValueError):
        validate_fields(d)
