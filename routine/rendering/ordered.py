"""Screen geometry and picking for ordered ribbons. Never feed pixels back into simulation."""

from collections import defaultdict
from math import sin, tau, ceil
import pygame as pg
from . import tide

V = pg.Vector2


def prepare(view, w):
    key = (
        id(w.routes),
        tuple(n.pos for n in w.nodes.values()),
        tuple((i, j, w.nodes[i].pos, w.nodes[j].pos) for i, j, *_ in w.edges),
        tuple(view.camera),
        view.scale,
        tuple(view.area),
    )
    if getattr(view, "route_key", None) == key:
        return
    view.route_key = key
    view.route_ref = w.routes
    lines = {}
    grid = defaultdict(list)
    totals = defaultdict(float)
    for i, j, _, fake, _ in w.edges:
        a, b = w.nodes[i], w.nodes[j]
        owner = a.id if a.hub else a.owner
        route = (
            tide.path(a.pos, b.pos, tuple(n.pos for n in w.nodes.values()))
            if fake
            else w.routes[i, j]
        )
        pts = [view.xy(p) for p in route]
        cumulative = [0.0]
        for p, q in zip(pts, pts[1:]):
            cumulative.append(cumulative[-1] + p.distance_to(q))
        cut = min(tide.radius(view.scale), 0.33 * cumulative[-1])
        samples = []
        for p, q, l, r in zip(pts, pts[1:], cumulative, cumulative[1:]):
            lo, hi = max(l, cut), min(r, cumulative[-1] - cut)
            if hi <= lo:
                continue
            count = ceil((hi - lo) / 5)
            for n in range(count + 1):
                t = lo + (hi - lo) * n / count
                if samples and t <= samples[-1][1] + 1e-6:
                    continue
                samples.append((p.lerp(q, max(0, min(1, (t - l) / (r - l)))), t))
        if len(samples) < 2:
            continue
        edge = i, j, fake
        start = 0 if fake else totals[owner]
        lines[edge] = (samples, owner, start)
        if not fake:
            totals[owner] += cumulative[-1] / view.scale
        for (p, _), (q, _) in zip(samples, samples[1:]):
            center = (p + q) / 2
            grid[int(center.x // 24), int(center.y // 24)].append((edge, p, q))
    view.paths, view.pick_grid, view.route_totals = lines, grid, totals


def draw(view, w):
    prepare(view, w)
    amounts = {(i, j, f): m for i, j, m, f, _ in w.edges}
    focus = view.source or view.selected
    node = w.nodes.get(focus)
    owner = (node.id if node.hub else node.owner) if node else None

    def rank(e):
        i, j, f = e
        if focus in (i, j):
            return 2
        return int(bool(owner and (view.paths[e][1] == owner or f and j == owner)))

    mouse = V(view.mouse)
    hits = []
    for x in range(int(mouse.x // 24) - 1, int(mouse.x // 24) + 2):
        for y in range(int(mouse.y // 24) - 1, int(mouse.y // 24) + 2):
            for edge, a, b in view.pick_grid.get((x, y), ()):
                v = b - a
                gap = mouse.distance_to(
                    a
                    + v
                    * max(
                        0, min(1, (mouse - a).dot(v) / max(1e-10, v.length_squared()))
                    )
                )
                if gap <= max(
                    5, tide.width(amounts[edge], edge[2]) * view.scale * 0.6 + 2
                ):
                    hits.append((-rank(edge), round(gap, 2), edge))
    hover = min(hits)[2] if hits and not view.tool and not view.source else None
    view.ordered_hover = (
        (hover[0], hover[1], amounts[hover], hover[2]) if hover else None
    )
    if (
        getattr(view, "ribbon_layer", None) is None
        or view.ribbon_layer.get_size() != view.area.size
    ):
        view.ribbon_layer = pg.Surface(view.area.size, pg.SRCALPHA)
    layer = view.ribbon_layer
    layer.fill((0, 0, 0, 0))
    origin = V(view.area.topleft)
    for edge in sorted(view.paths, key=lambda e: (e == hover, rank(e), e)):
        samples, hub, start = view.paths[edge]
        fake = edge[2]
        power = amounts[edge]
        width = tide.width(power, fake) * view.scale
        emphasis = 3 if edge == hover else rank(edge)
        opacity = (
            1 if emphasis else (0.24 if node else (0.85 if fake else view.weights[0]))
        )
        colors = tide.shades(fake)
        length = (
            view.route_totals[hub] if not fake and w.nodes[hub].kind == "daily" else 0
        )
        points = [p - origin for p, _ in samples]
        # Cut only the network overlay so terrain shows through bridges.
        pg.draw.lines(layer, (0, 0, 0, 0), False, points, round(width) + 5)
        prev = None
        for k, (p, (_, d)) in enumerate(zip(points, samples)):
            v = points[min(k + 1, len(points) - 1)] - points[max(0, k - 1)]
            if not v.length_squared():
                continue
            v.normalize_ip()
            wave = (
                0
                if view.low
                else sin(
                    tide.phase(start + d / view.scale, length, hub)
                    - view.draw_time * tau / tide.C["period"]
                )
            )
            normal = V(-v.y, v.x) * max(
                0.75, width * (1 + tide.C["amplitude"] * wave) * 0.5
            )
            color = pg.Color(
                colors[min(16, round(8 + wave * 6) + emphasis * 2)]
                if power
                else tide.C["idle"]
            )
            color.a = int(255 * opacity)
            if prev:
                pg.draw.polygon(layer, color, (*prev, p - normal, p + normal))
                if fake and int(d / 6) % 2:
                    pg.draw.line(
                        layer,
                        tide.C["background"],
                        points[k - 1],
                        p,
                        max(1, round(width * 0.5)),
                    )
            prev = p + normal, p - normal
        tip = points[-1]
        back = tip - v * min(10, view.scale * 0.16)
        fin = V(-v.y, v.x) * max(3, width * 0.85)
        pg.draw.polygon(layer, color, (tip, back + fin, back - fin))
    view.screen.blit(layer, view.area)
    for i, n in w.nodes.items():
        if (
            (hover and i in hover[:2])
            or (owner and (i == owner or n.owner == owner))
            or focus == i
        ):
            pg.draw.circle(
                view.screen,
                (219, 199, 156),
                view.xy(n.pos),
                tide.radius(view.scale) + 3,
                2 if focus == i or hover and i in hover[:2] else 1,
            )
