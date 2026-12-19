"""World-space procedural terrain. All caches contain reproducible queries only."""

from functools import lru_cache
from hashlib import blake2b
from heapq import heappush, heappop
from math import floor, ceil, dist, hypot, exp, pi, sin
from random import Random
import numpy as np
from .content import PTE as C

N = 64
S = 8
DIR = ((1, 0), (-1, 0), (0, 1), (0, -1))


def region(p):
    return tuple(floor(v / S) for v in p)


def cells(a, b):
    # Split at every grid crossing. Check both side cells at corner ties.
    x, y = a
    u, v = b[0] - x, b[1] - y
    cuts = [0.0, 1.0]
    for z, d in ((x, u), (y, v)):
        if d:
            lo, hi = sorted((z * S, (z + d) * S))
            cuts.extend((i / S - z) / d for i in range(floor(lo) + 1, ceil(hi)))
    cuts.sort()
    length = hypot(u, v)
    for l, r in zip(cuts, cuts[1:]):
        t = (l + r) / 2
        i, j = floor((x + t * u) * S), floor((y + t * v) * S)
        yield i, j, (r - l) * length
        if l == r or (
            abs((x + r * u) * S - round((x + r * u) * S)) < 1e-9
            and abs((y + r * v) * S - round((y + r * v) * S)) < 1e-9
        ):
            for m in (-1, 0):
                for n in (-1, 0):
                    yield round((x + r * u) * S) + m, round((y + r * v) * S) + n, 0
        if not u and x * S == i:
            yield i - 1, j, 0
        if not v and y * S == j:
            yield i, j - 1, 0


def preserves_land(void, wall):
    # Every open neighbor of the removed cells must still reach the others.
    # A path inside this tile is also a witness in the infinite world.
    rim = np.logical_or.reduce(
        [np.roll(wall, s, a) for s in (-1, 1) for a in (0, 1)]
    ) & ~(wall | void)
    points = set(zip(*np.where(rim)))
    if not points:
        return False
    seen = {points.pop()}
    stack = list(seen)
    while stack and points:
        x, y = stack.pop()
        for a, b in DIR:
            p = x + a, y + b
            if (
                p not in seen
                and 0 <= p[0] < N
                and 0 <= p[1] < N
                and not void[p]
                and not wall[p]
            ):
                seen.add(p)
                stack.append(p)
                points.discard(p)
    return not points


class Terrain:
    def __init__(self, seed):
        self.seed = seed
        self.phase = self.rng("phase").uniform(0, 60)

    def rng(self, *keys):
        return Random(
            blake2b(
                repr((self.seed, C.version, keys)).encode(), digest_size=16
            ).digest()
        )

    def noise(self, x, y):
        a = self.phase
        X = x + 0.43 * np.sin(1.8 * y + a) + 0.1 * np.sin(6 * x + 3 * y)
        Y = y + 0.53 * np.sin(x + a) + 0.08 * np.cos(5 * y - x)
        return (
            np.sin(0.47 * X + 0.18 * Y + a)
            + np.cos(0.38 * Y - 0.23 * X + 2 * a)
            + 0.42 * np.sin(0.86 * X + 0.64 * Y + a)
        )

    @lru_cache(160)
    def tile(self, i, j):
        y, x = (np.mgrid[:N, :N] + 0.5) / S
        x += i * S
        y += j * S
        safe = np.hypot(x, y) > 4.65
        f = self.noise(x, y)
        void = (
            (f > 1.24)
            | ((abs(f + 0.5) < 0.20) & (np.cos(0.46 * x + 0.3 * y + self.phase) > -0.22))
        ) & safe
        mask = void.astype("u1")
        # Isolated tree skeletons. Reject candidates touching more than one shore.
        r = self.rng(i, j, "wall")
        u, v = x - i * S - r.uniform(3, 5), y - j * S - r.uniform(3, 5)
        if r.random() < 0.5:
            u, v = v, u
        wall = ((abs(u) < 0.18) & (abs(v) < 2.6)) | (
            (abs(v) < 0.18) & (u > r.choice([-2, 0])) & (u < 2.4)
        )
        if r.random() < 0.76 and safe[wall].all():
            if preserves_land(void, wall & ~void):
                mask[wall & ~void] = 2
        # Smooth mutually exclusive bands with a neutral strip.
        z = np.sin(0.36 * x + 0.13 * y + self.phase) + 0.62 * np.cos(
            0.47 * y - 0.18 * x
        )
        soft = (
            np.stack(
                [np.maximum(0, 1 - ((z - c) / 0.48) ** 2) ** 2 for c in (-1, 0, 1)]
            )
            * np.clip(np.hypot(x, y) - 4.65, 0, 1)
            * (~void)
        )
        basin, _, _ = soft
        dz = np.where(
            abs(z + 1) < 0.48,
            -4 * (z + 1) / 0.48**2 * np.maximum(0, 1 - ((z + 1) / 0.48) ** 2),
            0,
        )
        gx = dz * 0.36 * np.cos(0.36 * x + 0.13 * y + self.phase)
        gy = dz * (
            0.13 * np.cos(0.36 * x + 0.13 * y + self.phase)
            - 0.62 * 0.47 * np.sin(0.47 * y - 0.18 * x)
        )
        vx = 0.047 * np.cos(y * 0.51 + self.phase) + 0.032 * gx
        vy = 0.047 * np.sin(x * 0.43 + self.phase) + 0.032 * gy
        nx, ny = self.noise(x + 0.1, y) - self.noise(x - 0.1, y), self.noise(
            x, y + 0.1
        ) - self.noise(x, y - 0.1)
        dot = (
            (nx * vx + ny * vy)
            / (nx**2 + ny**2 + 1e-8)
            * np.clip(1 - np.minimum(abs(f - 1.24), abs(f + 0.5)) / 0.4, 0, 1)
        )
        k = np.choose(mask, [1.0, 0.0, C.permeability]) * safe
        env = np.stack([*soft, k * (vx - dot * nx), k * (vy - dot * ny)])
        mask.flags.writeable = env.flags.writeable = False
        return mask, env

    def at(self, x, y):
        return self.tile(x // N, y // N)[0][y % N, x % N]

    @lru_cache(65536)
    def free(self, p, r, kind=""):
        x, y = p
        if hypot(x, y) + r < 4.5:
            return True
        l, h = floor((x - r) * S), floor((x + r) * S)
        b, t = floor((y - r) * S), floor((y + r) * S)
        if (
            l // N == h // N
            and b // N == t // N
            and not self.tile(l // N, b // N)[0][
                b % N : t % N + 1, l % N : h % N + 1
            ].any()
        ):
            return True
        for i in range(floor((x - r) * S), floor((x + r) * S) + 1):
            for j in range(floor((y - r) * S), floor((y + r) * S) + 1):
                m = self.at(i, j)
                if m and kind not in (C.cross_wall if m == 2 else C.cross_abyss):
                    if (
                        hypot(
                            max(0, abs(x - (i + 0.5) / S) - 0.0625),
                            max(0, abs(y - (j + 0.5) / S) - 0.0625),
                        )
                        <= r
                    ):
                        return False
        return True

    @lru_cache(8192)
    def line(self, a, b):
        return tuple((i, j, d, int(self.at(i, j))) for i, j, d in cells(a, b))

    @lru_cache(1024)
    def ribbon(self,a,b,obstacles):
        """Compare land detours and short spans for both rendering and transmission."""
        from .sources import path
        if b<a:return self.ribbon(b,a,obstacles)[::-1]
        direct=path(a,b,obstacles)
        def exposure(route):
            return sum(d for p,q in zip(route,route[1:]) for _,_,d,m in self.line(p,q) if m==1)
        gap=exposure(direct)
        length=dist(a,b)
        if not gap or not length:return direct
        normal=((a[1]-b[1])/length,(b[0]-a[0])/length)
        best=direct
        score=length+8*gap
        for step in range(1,min(16,ceil(length*2))+1):
            for side in (-1,1):
                for t in (.5,.3,.7):
                    mid=tuple(a[k]+(b[k]-a[k])*t+normal[k]*side*step*.25 for k in (0,1))
                    if dist(a,mid)+dist(mid,b)>=score:continue
                    if any(dist(mid,p)<.52 for p in obstacles):continue
                    route=path(a,mid,obstacles)[:-1]+path(mid,b,obstacles)
                    cost=sum(dist(p,q) for p,q in zip(route,route[1:]))+8*exposure(route)
                    if cost<score:best,score=route,cost
        return best

    def transmit(self, a, b, t, obstacles, route=None):
        route = route or self.ribbon(a, b, obstacles)
        length = wall = water = 0.0
        for start, end in zip(route, route[1:]):
            length += dist(start, end)
            for i, j, d, m in self.line(start, end):
                if m == 2:
                    wall += d
                pos, neg = self.water(i // N, j // N, t)[:, j % N, i % N]
                water += d * (abs(pos - neg) if C.net_loss else pos + neg)
        return exp(-C.length_loss * length - C.wall_loss * wall - C.tide_loss * water)

    def reveal(self, w):
        # Permanent one-unit survey cells. Camera is deliberately absent.
        from .san_geometry import contains

        key = w.geometry.key if w.geometry else (w.center, w.radius)
        if getattr(self, "last_reveal", None) == key:
            return
        self.last_reveal = key
        if w.geometry:
            pts = w.geometry.segments[:, :2]
            lo, hi = pts.min(axis=0), pts.max(axis=0)
        else:
            lo, hi = np.array(w.center) - w.radius, np.array(w.center) + w.radius
        # Scan-convert each closed contour by parity, including holes and islands.
        if w.geometry:
            x, y, a, b, *_ = w.geometry.segments.T
            for j in range(floor(lo[1]), ceil(hi[1])):
                hit = (y > j + 0.5) != (y + b > j + 0.5)
                cuts = sorted(x[hit] + (j + 0.5 - y[hit]) * a[hit] / b[hit])
                for left, right in zip(cuts[::2], cuts[1::2]):
                    for row in range(j - 2, j + 3):
                        w.explored.update(
                            (col, row)
                            for col in range(floor(left) - 2, ceil(right) + 2)
                        )
            return
        for i in range(floor(lo[0]), ceil(hi[0])):
            for j in range(floor(lo[1]), ceil(hi[1])):
                if contains(w, (i + 0.5, j + 0.5)):
                    w.explored.update(
                        (i + a, j + b) for a in range(-2, 3) for b in range(-2, 3)
                    )

    @lru_cache(128)
    def source(self, i, j):
        r = self.rng(i, j, "coast")
        mask = self.tile(i, j)[0]
        if not mask.any() or r.random() > 0.72:
            return None
        y, x = np.where(
            (mask == 0)
            & np.logical_or.reduce(
                [np.roll(mask == 1, d, a) for a in (0, 1) for d in (-1, 1)]
            )
        )
        shore = [
            (int(u), int(v)) for u, v in zip(x, y) if 0 < u < N - 1 and 0 < v < N - 1
        ]
        if not shore:
            return None
        u, v = r.choice(shore)
        start = [(i * N + a, j * N + b) for a, b in shore if hypot(a - u, b - v) < 4]
        # Multi-source Dijkstra, positive minimum cost limits the halo to one tile.
        q = [(0.0, a, b) for a, b in sorted(start)]
        best = {p: 0.0 for p in start}
        maps = {}
        while q:
            d, x, y = heappop(q)
            if d > best[x, y]:
                continue
            key = x // N, y // N
            if key not in maps:
                maps[key] = np.full((N, N), np.inf)
            maps[key][y % N, x % N] = d
            for a, b in DIR:
                xx, yy = x + a, y + b
                if self.at(xx, yy):
                    continue
                nd = (
                    d
                    + (1 - 0.32 * self.tile(xx // N, yy // N)[1][0, yy % N, xx % N]) / S
                )
                if nd <= C.tide_reach and nd < best.get((xx, yy), 6):
                    best[xx, yy] = nd
                    heappush(q, (nd, xx, yy))
        return maps

    @lru_cache(128)
    def nearby(self, i, j):
        out = []
        for a in range(i - 1, i + 2):
            for b in range(j - 1, j + 2):
                m = self.source(a, b)
                if m and (i, j) in m:
                    out.append((a, b, m[i, j]))
        return out

    @lru_cache(128)
    def water(self, i, j, t):
        layers = np.zeros((2, N, N))
        for a, b, d in self.nearby(i, j):
            base = self.rng(a, b, "period")
            period = base.uniform(36, 58)
            cycle, phase = divmod(t + base.random() * period, period)
            r = self.rng(a, b, int(cycle), "wave")
            phase /= period * r.uniform(0.76, 0.98)
            if 0 < phase < 1:
                h = sin(pi * phase) ** 2
                layers[r.randrange(2)] += (
                    r.uniform(0.95, 1.32) * h * np.maximum(0, 1 - d / (C.tide_reach * h))
                )
        layers.flags.writeable = False
        return layers

    def tide(self, p, t):
        x, y = (floor(v * S) for v in p)
        a, b = self.water(x // N, y // N, t)[:, y % N, x % N]
        return float(a - b)

    @lru_cache(32768)
    def clear(self, a, b, r, k):
        if max(hypot(*a), hypot(*b)) + r < 4.5:
            return True
        count = ceil(dist(a, b) * 16) + 1
        return all(
            self.free(
                (a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count),
                r + 0.032,
                k,
            )
            for i in range(count + 1)
        )

    @lru_cache(2048)
    def path(self, a, b, r, k):
        if self.clear(a, b, r, k):
            return (b,)
        if not self.free(b, r, k):
            return ()
        # Bounded A*, fixed tie order and swept edges.
        q = [(dist(a, b), 0, a)]
        prev = {a: None}
        cost = {a: 0}
        while q and len(prev) < 1200:
            _, g, p = heappop(q)
            if g > cost[p]:
                continue
            if dist(p, b) < 0.6 and self.clear(p, b, r, k):
                out = [b]
                while p != a:
                    out.append(p)
                    p = prev[p]
                return tuple(reversed(out))
            x, y = (round(v * 4) for v in p)
            for u, v in (*DIR, (1, 1), (-1, 1), (1, -1), (-1, -1)):
                n = ((x + u) / 4, (y + v) / 4)
                d = g + dist(p, n)
                if d < cost.get(n, 1e9) and self.clear(p, n, r, k):
                    cost[n] = d
                    prev[n] = p
                    heappush(q, (d + dist(n, b), d, n))
        return ()
