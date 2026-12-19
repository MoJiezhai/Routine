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


def sample(state, pos, layer=0, pte=None):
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
                if pte and any(
                    m == 1
                    for _, _, _, m in pte.line(tuple(pos), ((a + ox) * H, (b + oy) * H))
                ):
                    continue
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


from functools import lru_cache
from .content import PTE


@lru_cache(16)
def environment(pte, left, top, width, height):
    y, x = np.mgrid[top : top + height, left : left + width] * H
    i, j = np.floor(x * 8).astype(int), np.floor(y * 8).astype(int)
    mask = np.empty(i.shape, dtype="u1")
    env = np.empty((5, *i.shape))
    for u in np.unique(i // 64):
        for v in np.unique(j // 64):
            sel = (i // 64 == u) & (j // 64 == v)
            a, b = pte.tile(int(u), int(v))
            ix = j[sel] % 64, i[sel] % 64
            mask[sel] = a[ix]
            env[:, sel] = b[:, ix[0], ix[1]]
    basin, waste, sensitive, vx, vy = env
    base = (
        np.stack(
            [
                0.19 * np.sin(x * 0.34 + k + pte.phase) * np.cos(y * 0.49 - k)
                for k in range(4)
            ]
        )
        * np.clip(np.hypot(x, y) - 4.5, 0, 1)
        * (mask != 1)
    )
    faces = []
    for axis, vel in ((-1, vx), (-2, vy)):
        perm = np.choose(mask, [1.0, 0.0, PTE.permeability])
        # Also test the intervening 1/8-unit cell for hairline fractures.
        mid = np.empty_like(mask)
        ii = i + (axis == -1)
        jj = j + (axis == -2)
        for u in np.unique(ii // 64):
            for v in np.unique(jj // 64):
                sel = (ii // 64 == u) & (jj // 64 == v)
                mid[sel] = pte.tile(int(u), int(v))[0][jj[sel] % 64, ii[sel] % 64]
        perm = np.minimum(
            np.minimum(perm, np.roll(perm, -1, axis)),
            np.choose(mid, [1.0, 0.0, PTE.permeability]),
        )
        if axis == -1:
            perm[:, -1] = 0
        else:
            perm[-1, :] = 0
        faces.append((axis, perm, (vel + np.roll(vel, -1, axis)) / (2 * H)))
    return base, mask, faces, 1 - 0.5 * basin + 1.2 * waste, 1 - 0.45 * sensitive


@lru_cache(128)
def visibility(pte, x, y, i, j):
    out = np.ones((2 * PAD + 1, 2 * PAD + 1))
    for b in range(-PAD, PAD + 1):
        for a in range(-PAD, PAD + 1):
            for _, _, _, m in pte.line((x, y), ((i + a) * H, (j + b) * H)):
                if m:
                    out[b + PAD, a + PAD] = 0 if m == 1 else PTE.permeability
                    if m == 1:
                        break
    return out


def evolve(state, sources, dt, world=None):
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
    pte = world.pte if world else None
    if pte:
        points = [n.pos for n in (*world.nodes.values(), *world.enemies.values())]
        if world.geometry:
            pts = world.geometry.segments[:, :2]
            points.extend([pts.min(axis=0), pts.max(axis=0)])
        coords = np.rint(np.array(points) / H).astype(int)
        low = coords.min(axis=0) - max(PAD, 12)
        high = coords.max(axis=0) + max(PAD, 12)
        left, top = map(int, np.minimum(low // 8 * 8, -36))
        right, bottom = map(int, np.maximum((high // 8 + 1) * 8 + 1, 37))
        base, mask, faces, decay, tau = environment(
            pte, left, top, right - left, bottom - top
        )
        if (left, top, right, bottom) != (ox, oy, ox + w, oy + h):
            new = np.stack([base, np.zeros_like(base)])
            l, r = max(left, ox), min(right, ox + w)
            u, b = max(top, oy), min(bottom, oy + h)
            # Restore only the newest residual for each returning sample.
            world.dormant = [
                item for item in world.dormant if world.tick - item[0] < 1800
            ]
            for tick, sx, sy, arr in world.dormant:
                x0 = max(sx, left)
                x1 = min(sx + arr.shape[3], right)
                y0 = max(sy, top)
                y1 = min(sy + arr.shape[2], bottom)
                if x0 < x1 and y0 < y1:
                    area = new[:, :, y0 - top : y1 - top, x0 - left : x1 - left]
                    bg = base[:, y0 - top : y1 - top, x0 - left : x1 - left]
                    saved = arr[:, :, y0 - sy : y1 - sy, x0 - sx : x1 - sx]
                    age = (world.tick - tick) * world.c.simulation.dt * 0.5
                    area[0] = bg + (saved[0] - bg) * np.exp(-RELAX * age)
                    area[1] = saved[1] * np.exp(-age / DECAY)
            if l < r and u < b:
                for x0, y0, x1, y1 in (
                    (ox, oy, ox + w, u),
                    (ox, b, ox + w, oy + h),
                    (ox, u, l, b),
                    (r, u, ox + w, b),
                ):
                    if x1 > x0 and y1 > y0:
                        world.dormant.append(
                            (
                                world.tick,
                                x0,
                                y0,
                                data[:, :, y0 - oy : y1 - oy, x0 - ox : x1 - ox].copy(),
                            )
                        )
                while (
                    len(world.dormant) > 48
                    or sum(a.nbytes for _, _, _, a in world.dormant) > 4000000
                ):
                    world.dormant.pop(0)
            if l < r and u < b:
                new[:, :, u - top : b - top, l - left : r - left] = data[
                    :, :, u - oy : b - oy, l - ox : r - ox
                ]
            data = new
    elif (left, top, right, bottom) != (ox, oy, ox + w, oy + h):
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
        if pte:
            kernel *= visibility(pte, x, y, i, j)
        forcing[:, :, b : b + d, a : a + d] += SOURCES[k] * eff * kernel
    emit, neutral = forcing
    steps = max(1, math.ceil(dt * (4 * D.max() + RELAX.max() + neutral.max()) * 1.1))
    if pte:
        steps = max(
            steps,
            math.ceil(
                dt
                * (
                    4 * D.max()
                    + sum(abs(v).max() * 2 for _, _, v in faces)
                    + RELAX.max() * 2.4
                    + neutral.max()
                    + 2 * abs(emit).max()
                    + 1
                )
                / tau.min()
                * 1.1
            ),
        )
    t = dt / steps
    for _ in range(steps):
        p = np.pad(f, ((0, 0), (1, 1), (1, 1)))
        lap = (
            p[:, 1:-1, 2:] + p[:, 1:-1, :-2] + p[:, 2:, 1:-1] + p[:, :-2, 1:-1] - 4 * f
        )
        influence = np.einsum("ij,jyx->iyx", COUPLE, f)
        src = emit * np.clip(1 + influence * np.sign(emit), 0.5, 1.5)
        target = np.abs(f) * np.clip(np.sign(f) * src * 5, 0, 1)
        if pte:
            transport = np.zeros_like(f)
            for axis, perm, speed in faces:
                nxt = np.roll(f, -1, axis)
                flux = perm * (D * (f - nxt) + speed * np.where(speed >= 0, f, nxt))
                transport += np.roll(flux, 1, axis) - flux
            restore = RELAX * decay * (base - f) * (1 + 0.08 * f)
            saturation = 0.025 * np.sign(f) * np.expm1(6 * np.maximum(abs(f) - 0.8, 0))
            updated = f + t * (
                transport
                + src * (1 - abs(f) * (src * f > 0))
                - neutral * f
                + restore
                - saturation
            ) / (tau * (1 + R.inertia * c))
            updated[:, mask == 1] = 0
            if not np.isfinite(updated).all():
                raise ArithmeticError("field stability")
        else:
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
    w.field_state = evolve(w.field_state, sources, dt, w)
