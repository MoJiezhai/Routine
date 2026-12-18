import numpy as np
from routine.rendering.field_layer import wash


def test_bipolar_wash():
    data = np.zeros((4, 1, 201))
    data[0, 0] = np.linspace(-1, 1, 201)
    rgba = wash(data)[0]
    assert not rgba[100].any()
    assert np.array_equal(rgba[:100, 3], rgba[:100:-1, 3])
    assert (np.diff(rgba[100:, 3].astype(int)) >= 0).all()
    assert not np.array_equal(rgba[0], rgba[-1])
    assert np.max(abs(np.diff(rgba.astype(int), axis=0))) <= 2
    assert wash(np.ones_like(data))[0, 0, 3] < 200
