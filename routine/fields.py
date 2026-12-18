"""World-aligned grid. Committed arrays are immutable between simulation ticks."""

import math
from random import Random
import numpy as np
from .content import FIELDS, RULES as R

AXES = tuple(FIELDS["axes"])
H = R.cell


def vector(mapping):
    return np.array([mapping.get(k, 0.0) for k in AXES], dtype=float)


def parameter(name):
    return np.array([a[name] for a in FIELDS["axes"].values()])[:, None, None]


D = parameter("diffusion") / H**2
RELAX = parameter("relaxation")
RISE = parameter("rise")
DECAY = parameter("decay")
RAD = parameter("radius")
COUPLE = np.stack([vector(FIELDS["coupling"].get(k, {})) for k in AXES])
SOURCES = {
    k: np.stack([vector(a.get(key, {})) for key in ("emit", "neutralize")])[
        :, :, None, None
    ]
    for k, a in FIELDS["actions"].items()
}
PAD = math.ceil(4 * RAD.max() / H)


def make_state(seed):
    rng = Random(str(seed) + "/fields")
    r = math.ceil(9 / H)
    y, x = np.mgrid[-r : r + 1, -r : r + 1] * H
    grid = np.zeros((2, len(AXES), *x.shape))
    for f in grid[0]:
        for _ in range(5):
            a, b = rng.uniform(-5, 5), rng.uniform(-5, 5)
            f += (
                rng.uniform(0.32, 0.7)
                * rng.choice([-1, 1])
                * np.exp(-((x - a) ** 2 + (y - b) ** 2) / 4)
            )
    np.clip(grid, -0.7, 0.7, out=grid)
    grid.flags.writeable = False
    return (-r, -r, grid)


def sample(state, pos, layer=0):
    if state is None:
        return {}
    ox, oy, data = state
    x, y = pos[0] / H - ox, pos[1] / H - oy
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    values = np.zeros(len(AXES))
    for a, wx in ((i, 1 - u), (i + 1, u)):
        for b, wy in ((j, 1 - v), (j + 1, v)):
            if 0 <= a < data.shape[3] and 0 <= b < data.shape[2]:
                values += data[layer, :, b, a] * (wx * wy)
    return dict(zip(AXES, values.tolist()))


def modifiers(k, local):
    weights = FIELDS["actions"].get(k, {}).get("prefer", {})
    score = sum(v * local.get(a, 0) for a, v in weights.items()) / max(
        1e-9, sum(map(abs, weights.values()))
    )
    if k == "immerse":
        score = max(map(abs, local.values()), default=0)
    good, bad = max(score, 0), max(-score, 0)
    return (
        score,
        1 - R.discount * good + R.penalty * bad,
        1 + R.eff_bonus * good - R.eff_penalty * bad,
    )


def evolve(state, sources, dt):
    ox, oy, data = state
    h, w = data.shape[-2:]
    # Expand in blocks before diffusion reaches the edge. Outside starts neutral.
    limits = [(round(x / H), round(y / H)) for _, (x, y), _ in sources]
    edge = max(
        abs(data[:, :, 0, :]).max(),
        abs(data[:, :, -1, :]).max(),
        abs(data[:, :, :, 0]).max(),
        abs(data[:, :, :, -1]).max(),
    )
    pad = 12 if edge > 1e-6 else 0
    left = min([ox - pad] + [x - PAD for x, y in limits])
    top = min([oy - pad] + [y - PAD for x, y in limits])
    right = max([ox + w + pad] + [x + PAD + 1 for x, y in limits])
    bottom = max([oy + h + pad] + [y + PAD + 1 for x, y in limits])
    if (left, top, right, bottom) != (ox, oy, ox + w, oy + h):
        data = np.pad(
            data,
            ((0, 0), (0, 0), (oy - top, bottom - oy - h), (ox - left, right - ox - w)),
        )
    f, c = data
    forcing = np.zeros_like(data)
    for (k, (x, y), eff), (i, j) in zip(sources, limits):
        a, b = i - left - PAD, j - top - PAD
        d = 2 * PAD + 1
        yy, xx = np.ogrid[j - PAD : j + PAD + 1, i - PAD : i + PAD + 1]
        kernel = np.exp(-((xx * H - x) ** 2 + (yy * H - y) ** 2) / (2 * RAD**2))
        forcing[:, :, b : b + d, a : a + d] += SOURCES[k] * eff * kernel
    emit, neutral = forcing
    steps = max(1, math.ceil(dt * (4 * D.max() + RELAX.max() + neutral.max()) * 1.1))
    t = dt / steps
    for _ in range(steps):
        p = np.pad(f, ((0, 0), (1, 1), (1, 1)))
        lap = (
            p[:, 1:-1, 2:] + p[:, 1:-1, :-2] + p[:, 2:, 1:-1] + p[:, :-2, 1:-1] - 4 * f
        )
        influence = np.einsum("ij,jyx->iyx", COUPLE, f)
        src = emit * np.clip(1 + influence * np.sign(emit), 0.5, 1.5)
        target = np.abs(f) * np.clip(np.sign(f) * src * 5, 0, 1)
        updated = f + t * (
            D * lap + src * (1 - abs(f) * (src * f > 0)) - (neutral + RELAX) * f
        ) / (1 + R.inertia * c)
        c = c + (target - c) * (-np.expm1(-t / np.where(target > c, RISE, DECAY)))
        f = np.clip(updated, -1, 1)
    out = np.stack((f, c))
    out.flags.writeable = False
    return left, top, out


def advance(w, dt):
    sources = [
        (n.kind, n.pos, n.eff)
        for i, n in sorted(w.nodes.items())
        if n.owner
        and n.eff
        and n.kind in SOURCES
        and n.kind != "immerse"
        and (n.kind != "play" or i in w.authorized)
    ]
    w.field_state = evolve(w.field_state, sources, dt)
