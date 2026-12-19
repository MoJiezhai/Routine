import pygame as pg
from math import sin, cos, tau, dist, ceil
from functools import lru_cache
from .rendering import theme, shapes, PALETTE
from .rendering.scene import capture
from .rendering import tide, geography, ordered as ribbon_view
from .world import KINDS, ordered

MODE_WEIGHTS=((.78,.8,.62,.55,.55,.8),(1,.42,.2,.22,0,.78),(.2,1,.18,.18,.72,1),(.3,.5,1,1,1,.6))
V = pg.Vector2
R = pg.Rect
D = pg.draw
INK, MUTED, PAPER, WHITE, MINT, TEAL, RED, PURPLE, HAIR = [
    PALETTE[k]
    for k in (
        "ink",
        "muted",
        "background",
        "panel",
        "major",
        "accent",
        "danger",
        "projection",
        "grid",
    )
]
LABEL = dict(
    zip(
        KINDS + ("daily", "broken", "anger"),
        ["进食", "睡眠", "锻炼", "计划", "想象", "日常", "残骸", "愤怒"],
    )
)
COLOR = {k: PALETTE[k] for k in LABEL}
from .content import LABEL as NAMES, ACTIONS, EMOTIONS, FIRST, LEVELS, SPECS

LABEL.update(NAMES)
DESC = ["生产能量", "扩大理智圈", "自动攻击", "投射动力", "可转日常"]
LESSONS = [
    ("接入进食", "点空格子放进食，从日常拖到它。", "运行时间，观察能量增加。"),
    ("扩张与防守", "再放睡眠和锻炼，依次拖动", "进食 → 睡眠 → 锻炼。"),
    ("调整顺序", "选锻炼，按 X 断开。日常拖到", "锻炼，再点锻炼查看输入输出。"),
    ("投射动力", "想象占理智。日常拖到计划，", "按 P 从计划拖到想象，等投射。"),
    ("形成新日常", "用连线工具点两次想象自连。", "若有行为，从末塔拖回想象。"),
    ("观察破缺", "可拆一座已接入的行为塔。", "等残骸消失，观察伤害增长。"),
    ("练习完成", "愤怒无目标时会直接侵蚀。", "接下来挑战第一章。"),
]


def clockstr(t):
    return f"{int(t)//60:02}:{int(t)%60:02}"


@lru_cache(80)
def font(size, bold):
    path = "C:/Windows/Fonts/msyh" + ("bd" if bold else "") + ".ttc"
    try:
        return pg.font.Font(path, size)
    except FileNotFoundError:
        return pg.font.SysFont("microsoftyahei,simhei,arial", size, bold)


@lru_cache(700)
def glyph(s, size, col, bold):
    return font(size, bold).render(s, True, col)


@lru_cache(40)
def rage_badge(r):
    d = 2 * r + 36
    mid = V(d // 2, d // 2)
    img = pg.Surface((d, d), pg.SRCALPHA)
    icon = shapes.sprite("anger", r, COLOR["anger"])
    img.blit(icon, icon.get_rect(center=mid))
    D.circle(img, RED, mid, r + 2, 3)
    for i in range(5):
        u = V(1, 0).rotate(i * 72 + 19)
        D.line(img, RED, mid + u * (r + 2), mid + u * (r + 6), 2)
    mark = glyph("!", 18, RED, True)
    img.blit(mark, mark.get_rect(midleft=mid + (r, -r)))
    return img


class View:
    def text(self, s, x, y, size=15, col=INK, b=False, anchor="midleft"):
        img = glyph(str(s), size, col, b)
        self.screen.blit(img, img.get_rect(**{anchor: (round(x), round(y))}))

    def box(self, r, color=WHITE, rad=12, line=None):
        r = R(r)
        D.rect(self.screen, color, r, border_radius=rad)
        if line:
            D.rect(self.screen, line, r, 1, border_radius=rad)

    def button(self, key, r, label, active=False, size=15, base=WHITE):
        r = R(r)
        self.buttons.append((key, r))
        over = r.collidepoint(self.mouse)
        self.box(
            r, INK if active else MINT if over else base, 9, None if active else HAIR
        )
        self.text(label, *r.center, size, WHITE if active else INK, True, "center")

    def logo(self, x, y, r):
        for i in range(3):
            a = tau * i / 3
            D.circle(
                self.screen,
                TEAL,
                (x + cos(a) * r * 0.43, y + sin(a) * r * 0.43),
                int(r * 0.57),
                max(2, int(r * 0.15)),
            )

    def icon(self, k, p, r, active=False, shot=None):
        t = self.draw_time if self.s and not self.low else 0
        shapes.draw(self.screen, k, p, r, shapes.atlas.color(k), t, active, shot)

    def edge(self, p, q, r, s, m):
        # Menu illustration
        v = (V(q) - p).normalize()
        D.line(self.screen, self.theme["flow"], p + v * r, q - v * s, 4)

    def board(self, scene=None):
        w = scene if scene is not None else capture(self.w)
        self.draw_time = (
            w.time if scene is not None else getattr(self, "visual_time", w.time)
        )
        old_clip = self.screen.get_clip()
        self.screen.set_clip(self.area)
        try:
            self.display=self.prefs.display if w.pte else 0
            self.weights=MODE_WEIGHTS[self.display] if w.pte else (1,)*6
            self.ordered_hover=None
            self.ordered_active=bool(w.pte and w.routes is not None)
            self.base_layers(w)
            if self.ordered_active:ribbon_view.draw(self,w)
            if w.pte and self.space_cell is not None and not self.selected and not self.tool:
                rect=R(0,0,round(self.scale),round(self.scale))
                rect.center=self.xy(self.space_cell)
                D.rect(self.screen,(208,229,210),rect,1)
            self.entities(w)
            if w.read_auras:self.reading(w)
            self.feedback(w)
            self.preview(w)
            if w.pte:
                geography.overlay(self,w)
                label=("综合","构筑","地形","场域")[self.display]
                self.box(R(self.area.left+10,self.area.top+10,88,26),PAPER,6)
                self.text("G  /  "+label,self.area.left+20,self.area.top+23,13,INK,True)
            if (
                not self.tool
                and not self.source
                and not self.modal
                and self.area.collidepoint(self.mouse)
            ):
                self.flow_tip(w)
        finally:
            self.screen.set_clip(old_clip)

    def base_layers(self, w):
        # Camera, geometry and line weights fully determine the static layer.
        key = (
            self.screen.get_size(),
            tuple(self.camera),
            self.scale,
            w.center,
            w.radius,
            w.geometry.key if w.geometry else None,
            id(w.field_state),w.pte,w.explored,self.display,w.time if w.pte else None,
            self.debug,
            tuple((n.id, n.pos, n.radius) for n in w.nodes.values()),
            w.edges,
            self.tool in KINDS + ACTIONS,
        )
        if key != getattr(self, "base_key", None):
            target = self.screen
            layer = pg.Surface(target.get_size())
            layer.fill(PAPER)
            layer.set_clip(self.area)
            self.record_flows = []
            self.flow_info = []
            try:
                self.screen = layer
                self.terrain(w)
                if not w.pte:self.network(w)
                self.base_layer = layer
                self.base_key = key
                self.base_field = w.field_state
                self.flows = self.record_flows
                self.animated_flows = []
                for plan in self.flows:
                    if plan[2]:
                        self.animated_flows.append(plan)
                    else:
                        tide.draw(layer, plan, 0, True)
            finally:
                self.record_flows = None
                self.screen = target
        self.screen.blit(self.base_layer, self.area, self.area)
        for plan in self.animated_flows:
            tide.draw(self.screen, plan, self.draw_time, self.low)

    def terrain(self, w):
        surf = self.screen
        scale = self.scale
        center = self.xy(w.center)
        radius = int(w.radius * scale)
        from .san_geometry import signed_area
        from .rendering import field_layer

        if w.geometry:
            origin = self.xy((0, 0))
            loops = []
            for path in w.geometry.loops:
                points = (path * [scale, -scale] + tuple(origin)).tolist()
                loops.append(points)
                D.polygon(
                    surf,
                    self.theme["surface"] if signed_area(path) > 0 else PAPER,
                    points,
                )
        else:
            D.circle(surf, self.theme["surface"], center, radius)
        if w.pte:geography.draw(self,w,False)
        if w.field_state is not None:
            field_layer.draw(self, w.field_state)
        tide.grid(
            surf,
            self.area,
            self.xy((0, 0)),
            scale,
            self.tool in KINDS + ACTIONS,
            overlay=w.field_state is not None,
        )
        if w.pte:geography.draw(self,w,True)
        if w.geometry:
            for points in loops:
                D.aalines(surf, self.theme["boundary"], True, points)
            top = max(path[:, 1].max() for path in w.geometry.loops)
            self.text(
                f"SAN   /   {w.geometry.area:.1f} u²",
                center.x,
                self.xy((0, top)).y - 14,
                12,
                TEAL,
                True,
                "center",
            )
            return
        D.circle(surf, self.theme["boundary"], center, radius, 2)
        self.text(
            "SAN   /   " + f"{w.radius:.1f} u",
            center.x,
            center.y - radius - 14,
            12,
            TEAL,
            True,
            "center",
        )

    def reading(self,w):
        layer=pg.Surface(self.area.size,pg.SRCALPHA)
        gold=(231,197,125)
        for i,kind,bonus,until,radius,targets in w.read_auras:
            center=self.xy(w.nodes[i].pos)-self.area.topleft
            r=round(radius*self.scale)
            pg.draw.circle(layer,(*gold,115),center,r,1)
            for j in targets:
                target=self.xy(w.nodes[j].pos)-self.area.topleft
                ring=round(tide.radius(self.scale))+6
                pg.draw.circle(layer,(*gold,205),target,ring,2)
                phase=0 if self.low else w.time*1.7
                for angle in (phase,phase+tau/2):
                    pg.draw.circle(layer,(*gold,255),target+V(cos(angle),sin(angle))*ring,3)
        self.screen.blit(layer,self.area)

    def network(self, w):
        # Ordered chain edges precede projections in the snapshot.
        routes = []
        totals = {}
        loop = 0
        obstacles = tuple(node.pos for node in w.nodes.values())
        distance = 0
        for i, j, m, fake, offset in w.edges:
            a, b = w.nodes[i], w.nodes[j]
            if a.hub or fake:
                loop = i
                distance = 0.0
            path = (tuple(map(V,w.pte.ribbon(a.pos,b.pos,obstacles))) if w.pte and not fake
                    else tide.path(a.pos,b.pos,obstacles))
            for index, (p, q) in enumerate(zip(path, path[1:])):
                routes.append(
                    (
                        p,
                        q,
                        m,
                        fake,
                        offset if len(path) == 2 else 0,
                        distance,
                        loop,
                        index == 0,
                        index == len(path) - 2,
                        i,
                        j,
                    )
                )
                distance += p.distance_to(q)
            if not fake and j == loop and b.kind == "daily":
                totals[loop] = distance
        active = sum(bool(edge[2]) for edge in routes)
        budget = min(self.theme["samples"], max(2, 850 // max(1, active)))
        for a, b, m, fake, offset, distance, loop, first, last, i, j in routes:
            plan = tide.prepare(
                self.area,
                self.xy(a),
                self.xy(b),
                self.scale,
                m,
                fake,
                offset,
                distance,
                0 if fake else totals.get(loop, 0),
                loop,
                budget,
                first,
                last,
            )
            if plan:
                self.record_flows.append(plan)
                self.flow_info.append((i, j, m, fake))

    def hovered_flow(self):
        if getattr(self,"ordered_active",False):return self.ordered_hover
        mouse = V(self.mouse)
        best = None
        nearest = float("inf")
        for plan, info in zip(self.flows, self.flow_info):
            points, _, width, _, _, _ = plan
            a, b = points[0][0], points[-1][0]
            delta = b - a
            if not delta.length_squared():
                continue
            t = max(0, min(1, (mouse - a).dot(delta) / delta.length_squared()))
            gap = mouse.distance_to(a + delta * t)
            if gap <= max(5, width * 0.625 + 2) and gap < nearest:
                nearest, best = gap, info
        return best

    def flow_tip(self, w):
        info = self.hovered_flow()
        if not info:
            return
        i, j, m, fake = info
        title = f"{LABEL[w.nodes[i].kind]} #{i}  →  {LABEL[w.nodes[j].kind]} #{j}"
        value = f"{'投射' if fake else '真实'} Motivation   {m:.2f}"
        if not fake and w.edge_values and (i,j) in w.edge_values:
            sent,arrived=w.edge_values[i,j]
            value=f"发送 {sent:.2f}   →   到达 {arrived:.2f}"
        rect = R(0, 0, max(font(14, True).size(s)[0] for s in (title, value)) + 24, 60)
        rect.bottomleft = (self.mouse[0] + 14, self.mouse[1] - 10)
        if rect.top < self.area.top:
            rect.top = self.mouse[1] + 12
        rect.clamp_ip(self.area)
        col = PURPLE if fake else self.theme["crest"]
        self.box(rect, WHITE, 7, col)
        self.text(title, rect.x + 12, rect.y + 17, 14, INK, True)
        self.text(value, rect.x + 12, rect.y + 41, 14, col, True)

    def entities(self, w):
        scale = self.scale
        surf = self.screen
        labels = []
        # Reuse inactive glyphs and screen positions while only enemies move.
        key = (
            self.screen.get_size(),
            tuple(self.camera),
            scale,
            self.selected,
            self.source,
            self.debug,
            tuple(w.nodes.values()),
            tuple(w.committed),
        )
        if getattr(self, "sprite_key", None) != key:
            idle = []
            dynamic = []
            for n in w.nodes.values():
                if (
                    self.debug
                    or n.gear
                    or not n.owner
                    or n.hub
                    or n.id in (self.selected, self.source)
                    or n.hp < (SPECS.get(n.kind) or getattr(w.c.action, n.kind)).hp
                    or n.kind in SPECS
                    or n.kind == "exercise"
                    or (n.id in w.committed if n.kind == "plan" else n.eff)
                ):
                    dynamic.append(n)
                    continue
                r = tide.radius(scale)
                img = shapes.sprite(n.kind, r, COLOR.get(n.kind, MUTED))
                idle.append((img, img.get_rect(center=self.xy(n.pos))))
            self.static_blits = idle
            self.dynamic_nodes = dynamic
            self.sprite_key = key
        if self.static_blits:
            surf.blits(self.static_blits, doreturn=False)
        for n in sorted(
            (*w.ruins.values(), *self.dynamic_nodes),
            key=lambda n: (n.id != self.selected, n.kind != "broken", not n.hub),
        ):
            p = self.xy(n.pos)
            r = tide.radius(scale)
            if (
                not self.area.inflate(2 * r + 100, 2 * r + 100).collidepoint(p)
                and n.id != self.selected
                and not self.debug
            ):
                continue
            if self.debug:
                D.circle(surf, MUTED, p, n.radius * scale, 1)
            if n.id == self.selected or n.id == self.source:
                D.circle(surf, PURPLE if self.tool == "project" else TEAL, p, r + 6, 2)
            if n.kind in (
                "exercise",
                "meditate",
                "play",
                "study",
                "read",
                "shower",
                "clean",
            ) and (self.debug or self.selected == n.id):
                D.circle(
                    surf,
                    self.theme["exercise"],
                    p,
                    int(self.w.spec(n.kind).attack_range * scale),
                    1,
                )
            shot = None
            if n.kind == "exercise":
                firing = next(
                    (
                        e
                        for e in reversed(self.effects)
                        if e.kind == "hit" and e.source_id == n.id
                    ),
                    None,
                )
                if firing:
                    u = min(
                        1,
                        max(
                            0,
                            (self.draw_time - firing.world_time_s)
                            / self.theme["recoil"],
                        ),
                    )
                    delta = self.xy(firing.target_pos) - p
                    if delta.length_squared():
                        direction = delta.normalize()
                        if not self.low:
                            home = V(1, -1).normalize()
                            direction = direction.rotate(
                                direction.angle_to(home) * max(0, (u - 0.4) / 0.6)
                            ) * (0.68 + 0.32 * u)
                        shot = direction
            self.icon(
                n.kind,
                p,
                r,
                (
                    bool(w.committed.get(n.id))
                    if n.kind == "plan"
                    else bool(getattr(n, "eff", 0))
                ),
                shot,
            )
            if n.kind == "broken":
                if not self.low:
                    box = R(0, 0, 2 * r + 8, 2 * r + 8)
                    box.center = p
                    D.arc(
                        surf,
                        RED,
                        box,
                        0,
                        tau
                        * min(
                            1,
                            max(
                                0,
                                (n.end - w.time)
                                / (n.duration or w.c.broken.hub_duration),
                            ),
                        ),
                        2,
                    )
                labels.append(R(p.x - 24, p.y + r, 48, 24))
                self.text(
                    f"{n.end-w.time:.1f}s", p.x, p.y + r + 11, 13, RED, True, "center"
                )
            else:
                hp = (
                    w.c.world.hub_hp
                    if n.hub
                    else (SPECS.get(n.kind) or getattr(w.c.action, n.kind)).hp
                )
                if n.kind == "meditate" and not self.low:
                    last = next(
                        (
                            e
                            for e in reversed(self.effects)
                            if e.kind == "hit" and e.source_id == n.id
                        ),
                        None,
                    )
                    if last:
                        progress = (self.draw_time - last.world_time_s) / 0.5
                        if 0 <= progress < 1:
                            D.circle(
                                surf,
                                TEAL,
                                p,
                                round(
                                    r
                                    + progress
                                    * (self.w.spec(n.kind).attack_range * scale - r)
                                ),
                                1,
                            )
                if n.gear:
                    badge = round(0.26 * r)
                    at = p + V(r + 4, -0.52 * r)
                    D.circle(surf, PAPER, at, max(4, badge + 2))
                    if badge < 5:
                        D.circle(surf, TEAL, at, 3)
                    else:
                        self.icon(n.gear, at, badge)
                if n.hp < hp:
                    self.bar(p.x - r, p.y - r - 9, 2 * r, n.hp / hp, RED)
                if (
                    n.id == self.selected
                    or self.debug
                    or (r >= 12 and (n.hub or not n.owner))
                ):
                    label = (
                        (LABEL[n.kind] + f"  {n.h:.1f}")
                        if n.hub
                        else ("未连接" if not n.owner else f"{n.eff:.0%}")
                    )
                    if self.debug:
                        label += f" #{n.id}"
                    tw = font(13, True).size(label)[0] + 8
                    rect = R(p.x - tw / 2, p.y + r + 5, tw, 20)
                    if rect.collidelist(labels) >= 0 and n.id != self.selected:
                        continue
                    labels.append(rect)
                    self.box(rect, WHITE, 6)
                    self.text(
                        label,
                        p.x,
                        p.y + r + 15,
                        13,
                        TEAL if n.owner else MUTED,
                        True,
                        "center",
                    )
        # Group normal enemies with the same appearance into one SDL blit batch.
        batch = []
        foreground = []
        sprites = {}
        cx, cy = self.area.center
        ox, oy = cx - self.camera.x * scale, cy + self.camera.y * scale
        crowded = not self.w.modern and len(w.enemies) > 40 and not self.debug
        for e in w.enemies.values():
            px = ox + e.pos[0] * scale
            py = oy - e.pos[1] * scale
            r = tide.radius(scale, True)
            if e.kind == "self_rejection":
                r = round(1.5 * r)
            elif e.generation:
                from .content import ENEMIES

                r = max(2, min(r - 1, round(r * e.radius / ENEMIES[e.kind].radius)))
            if not self.debug and (
                px < -r - 20
                or px > self.area.right + r + 20
                or py < self.area.top - r - 20
                or py > self.area.bottom + r + 20
            ):
                continue
            if (
                crowded
                and e.until > w.time
                and e.id != self.selected
                and e.hp
                >= w.c.anger.hp
                * (1 + w.c.spawn.hp_growth * e.born / w.c.spawn.difficulty_time)
            ):
                if not self.low:
                    phase = e.id * 1.27 + w.time * 4.89
                    px += 1.3 * cos(phase)
                    py += 1.3 * sin(phase)
                foreground.append((None, (round(px) - r - 18, round(py) - r - 18), r))
                continue
            if (
                crowded
                and e.until <= w.time
                and e.id != self.selected
                and e.hp
                >= w.c.anger.hp
                * (1 + w.c.spawn.hp_growth * e.born / w.c.spawn.difficulty_time)
            ):
                if r not in sprites:
                    sprites[r] = shapes.sprite("anger", r, COLOR["anger"])
                batch.append((sprites[r], (round(px) - r - 3, round(py) - r - 3)))
            else:
                foreground.append((e, V(px, py), r))
        if batch:
            surf.blits(batch, doreturn=False)
        for e, p, r in foreground:
            if e is None:
                surf.blit(rage_badge(r), p)
                continue
            if self.debug and e.target:
                D.line(
                    surf,
                    RED,
                    p,
                    self.xy((w.nodes.get(e.target) or w.ruins[e.target]).pos),
                )
            if e.kind == "sadness" and (self.debug or e.id == self.selected):
                from .content import T

                D.circle(surf, RED, p, round(scale * T.aura), 1)
            if e.id == self.selected:
                D.circle(surf, INK, p, r + 6, 2)
            if e.until > w.time and not self.low:
                p += V(1, 0).rotate(e.id * 73 + w.time * 280) * 1.3
            if e.kind == "self_rejection":
                ring = R(0, 0, round(r * 1.8) + 6, 2 * r + 6)
                ring.center = p
                for j in range(4):
                    D.arc(
                        surf,
                        PURPLE,
                        ring,
                        j * tau / 4 + 0.1,
                        (j + 1) * tau / 4 - 0.1,
                        2,
                    )
            elif e.kind == "impulse" and not self.low:
                from .content import T

                if (w.time - e.born) % T.dash_period < T.dash_duration:
                    D.circle(surf, RED, p, r + 3, 1)
            self.icon(e.kind, p, r)
            if e.until > w.time:
                D.circle(surf, RED, p, r + 2, 3)
                for i in range(5):
                    u = V(1, 0).rotate(72 * i + e.id * 19)
                    D.line(surf, RED, p + u * (r + 2), p + u * (r + 6), 2)
                self.text("!", p.x + r, p.y - r, 18, RED, True)
            self.bar(
                p.x - r,
                p.y - r - 7,
                2 * r,
                min(
                    1,
                    e.hp
                    / (
                        self.w.foes[e.id]["max_hp"]
                        if self.w.modern
                        else (
                            w.c.anger.hp
                            * (
                                1
                                + w.c.spawn.hp_growth
                                * e.born
                                / w.c.spawn.difficulty_time
                            )
                            if not w.stage
                            else w.c.anger.hp
                        )
                    ),
                ),
                RED,
            )

        focus = (
            self.hit(self.mouse)
            if not self.page and self.area.collidepoint(self.mouse)
            else 0
        )
        enemy = w.enemies.get(focus) or w.enemies.get(self.selected)
        if enemy:
            x, y = self.xy(enemy.pos)
            if self.area.collidepoint(x, y):
                x = max(46, min(x, self.area.right - 46))
                y = min(y + 2 * tide.radius(scale, True) + 16, self.area.bottom - 14)
                self.box((x - 42, y - 12, 84, 24), PAPER, 6)
                self.text(LABEL[enemy.kind], x, y, 14, INK, True, "center")

    def feedback(self, w):
        surf = self.screen
        flashes = set()
        for e in reversed(self.effects):
            age = self.draw_time - e.world_time_s
            if e.kind in ("hit", "strike") and age < self.theme["flash"]:
                beam = (e.kind, e.origin, e.target_pos)
                if beam in flashes:
                    continue
                flashes.add(beam)
                q = self.xy(e.target_pos)
                D.line(
                    surf,
                    RED if e.kind == "strike" else self.theme["flow"],
                    self.xy(e.origin),
                    q,
                    3,
                )
                D.circle(surf, WHITE, q, 8, 2)
            if (
                e.origin
                and e.kind
                in (
                    "place",
                    "kill",
                    "broken",
                    "loop",
                    "close",
                    "repaired",
                    "project",
                    "insert",
                    "detach",
                    "rage",
                )
                and not self.low
            ):
                center = self.xy(e.origin)
                u = min(1, age / 0.6)
                colour = (
                    RED
                    if e.kind in ("kill", "broken", "rage")
                    else PURPLE if e.kind in ("close", "project") else TEAL
                )
                if e.kind in ("broken", "kill", "repaired", "close"):
                    for i in range(8):
                        v = V(1, 0).rotate(i * 45 + u * 40)
                        pos = center + v * (
                            12 + 26 * (1 - u if e.kind in ("repaired", "close") else u)
                        )
                        D.line(surf, colour, pos, pos + v * 6, max(1, 3 - int(3 * u)))
                if e.target_id in w.nodes and e.kind in ("insert", "project"):
                    D.circle(
                        surf,
                        colour,
                        center.lerp(self.xy(w.nodes[e.target_id].pos), u),
                        4,
                    )
                D.circle(surf, colour, center, 12 + age * 60, max(1, 3 - int(age * 5)))

    def preview(self, w):
        surf = self.screen
        scale = self.scale
        if self.source in w.nodes:
            D.line(
                surf,
                PURPLE if self.tool == "project" else TEAL,
                self.xy(w.nodes[self.source].pos),
                self.mouse,
                3,
            )
        if self.tool in KINDS + ACTIONS and self.area.collidepoint(self.mouse):
            cell = self.cell(self.mouse)
            err = self.w.placement(self.tool, cell)
            point = self.xy(cell)
            color = TEAL if err == "OK" else RED
            box = R(0, 0, round(scale), round(scale))
            box.center = point
            D.rect(surf, color, box, 2)
            physical = (
                w.c.world.hub_radius
                if self.tool == "imagination"
                else self.w.spec(self.tool).radius
            )
            D.circle(surf, color, point, round(physical * scale), 1)
            if err != "COLLISION":
                self.icon(self.tool, point, tide.radius(scale))
            preview_text = (
                self.reason(err) if err != "OK" else f"放置  {cell[0]}, {cell[1]}"
            )
            if err == "OK" and w.field_state is not None and self.tool in ACTIONS:
                from .fields import sample, modifiers, R as rules

                local = sample(w.field_state, cell)
                score, cost, eff = modifiers(self.tool, local)
                if self.tool == "immerse":
                    preview_text += f"   场强 {score:.2f}   " + (
                        "可沉浸" if score > rules.threshold else "待机场强不足"
                    )
                else:
                    preview_text += f"   环境适配 {score:+.0%}"
            half = font(14, True).size(preview_text)[0] / 2 + 8
            self.text(
                preview_text,
                min(self.area.right - half, max(half, self.mouse[0])),
                min(self.area.bottom - 14, point.y + scale * 0.5 + 16),
                14,
                RED if err != "OK" else TEAL,
                True,
                "center",
            )

    def face(self, p, r):
        self.icon("anger", p, r)

    def bar(self, x, y, width, frac, col):
        self.box((x, y, width, 5), HAIR, 2)
        self.box((x, y, max(0, width * frac), 5), col, 2)

    def inspect(self, n):
        w = self.w
        if n.kind in EMOTIONS:
            v, d, c = w.stats(n, w.time)
            return [
                f"生命  {n.hp:.1f}     目标  #{n.target or '—'}",
                f"速度  {v:.2f}     攻击  {d:.1f}",
                f"间隔  {c:.2f} 秒",
                (
                    f"强化剩余  {n.until-w.time:.1f} 秒"
                    if n.until > w.time
                    else "正常状态"
                ),
            ]
        if n.kind == "broken":
            return [
                f"原链  #{n.owner or '—'}",
                f"清除倒计时  {n.end-w.time:.1f} 秒",
                f"本链伤害  {w.rate(n.owner) if n.owner else 0:.2f} / 秒",
            ]
        if n.hub:
            bs = [b.end - w.time for b in w.ruins.values() if b.owner == n.id]
            return [
                f"生命  {n.hp:.1f}    行为  {len(n.chain)}",
                f"基础  {n.base:.2f}    真实  {n.real:.2f}",
                f"投射  {n.fake:.2f}    有效  {n.h:.2f}",
                f"残骸  {len(bs)}     剩余  {max(bs,default=0):.1f} 秒",
                "顺序  " + " › ".join(str(i) for i in n.chain)[:21],
            ]
        s = w.spec(n.kind)
        effect = {
            "eat": f"+{n.eff*w.c.action.eat.energy_per_second:.2f} 能量 / 秒",
            "sleep": f"+{n.eff*w.c.action.sleep.san_bonus:.2f} 理智",
            "exercise": f"{n.eff*w.c.action.exercise.damage:.2f} 伤害 / 次",
            "plan": f"目标 #{n.target or '—'}   已投 {w.committed.get(n.id,(0,0))[1]:.1f}",
        }.get(n.kind, "")
        if w.modern:
            from .panels import DESCRIPTIONS

            d = w.data[n.id]
            b = w.ledger.get(n.id, {})
            effect = DESCRIPTIONS[n.kind]
            if n.kind == "read":
                effect = f"{LABEL.get(d['selected'],'等待抽样')}   {max(0,d['until']-w.time):.1f} 秒"
            if n.kind == "study" and d["xp"]:
                effect = "经验   " + " ".join(
                    f"{LABEL[k]} {v}" for k, v in list(d["xp"].items())[-2:]
                )
            if (
                n.kind == "play"
                and n.eff
                and n.id not in getattr(w, "authorized", set())
            ):
                effect = "等待能量预算"
            return [
                f"生命 {n.hp:.1f}    {LABEL.get(d['gear'],'空槽')}",
                f"输入 {n.inp:.1f}  输出 {n.out:.1f}  耗 {b.get('fixed',0)+n.cost:.1f}",
                f"基础 {b.get('base',0):.0%}   实际 {n.eff:.0%}",
                f"阅读 +{b.get('gain',0):.0%}   减益 {b.get('stacks',0)} 层",
                effect,
            ]
        return [
            f"生命  {n.hp:.1f}    所属  #{n.owner or '—'}",
            f"输入  {n.inp:.2f}    输出  {n.out:.2f}",
            f"效率  {n.eff:.1%}     门槛  {s.min_m:g}",
            f"消耗  {s.a if n.eff else 0:g} + {n.cost:.2f}",
            effect,
        ]

    def self_panel(self, x):
        w = self.w
        a = w.state
        self.text("自我    /    SELF", x, 103, 19, INK, True)
        self.button(
            "precise",
            (x + 143, 88, 80, 31),
            "概览" if self.precise else "精确值",
            self.precise,
            14,
        )
        rows = [
            ("SAN", a.total, a.free / max(1, a.total)),
            ("VIT", a.vit, a.vit / 100),
            ("STR", a.strength, a.strength / 100),
            ("MOOD", a.mood, a.mood / 100),
        ]
        cols = []
        for i, (name, val, f) in enumerate(rows):
            idx = 0 if f >= 0.75 else 1 if f >= 0.4 else 2 if f >= 0.15 else 3
            col = (TEAL, self.theme["sleep"], self.theme["eat"], RED)[idx]
            cols.append(col)
            label = (
                f"{val:.2f}" if self.precise else ("充沛", "平稳", "吃力", "不足")[idx]
            )
            if w.modern and not self.precise:
                delta = w.attributes[i] - w.history[i]
                label += " ↑" if delta > 0.3 else " ↓" if delta < -0.3 else " →"
            self.text(name, x + 90, 158 + i * 38, 13, MUTED, True)
            self.text(label, x + 157, 158 + i * 38, 14, col, True)
            self.bar(x + 90, 171 + i * 38, 125, min(1, max(0, f)), col)
        p = V(x + 37, 147)
        D.circle(self.screen, cols[0], p, 13)
        D.arc(
            self.screen,
            RED if a.overload else PURPLE,
            R(p.x - 17, p.y - 17, 34, 34),
            0,
            tau * min(1, a.load / max(1, a.total)),
            3,
        )
        D.polygon(
            self.screen,
            cols[1],
            [p + v for v in [(-17, 19), (17, 19), (10, 75), (-10, 75)]],
        )
        for sign in (-1, 1):
            D.lines(
                self.screen,
                cols[2],
                False,
                [p + (sign * 16, 23), p + (sign * 24, 48), p + (sign * 28, 72)],
                8,
            )
            D.line(self.screen, cols[2], p + (sign * 7, 74), p + (sign * 13, 132), 11)
        D.circle(self.screen, WHITE, p + (0, 37), 9)
        D.circle(self.screen, cols[3], p + (0, 37), 6)
        lines = (
            [
                f"占用 {a.load:g}   剩余 {a.free:.2f}",
                f"睡眠 +{a.total-(w.attributes[0] if w.modern else w.c.world.initial_san):.2f}   等效半径 {w.radius:.2f}",
                f"进食 +{w.income:.2f}   基础 +{w.passive:.2f}/s",
                f"破缺 {w.broken_injury:.2f}   侵蚀 {w.direct:.2f}",
            ]
            if self.precise
            else [
                "想象占用理智，闭合后释放。",
                "睡眠增加总理智与建造范围。",
                "无目标的愤怒会持续侵蚀自我。",
            ]
        )
        if a.overload:
            lines.insert(0, "超载 · 无法新增想象")
        elif not a.free and w.c.self_state.allow_cross:
            lines.insert(0, "额度用尽 · 还可创建一次")
        for i, line in enumerate(lines):
            self.text(line, x, 313 + i * 22, 14, RED if i == 0 and a.overload else INK)
        self.bar(
            x, 418, 220, a.load / max(1, a.total, a.load), RED if a.overload else PURPLE
        )
        self.text("想象占用" if not a.overload else "理智超载", x, 437, 13, MUTED)
        for e in self.effects:
            if not self.low and e.kind in ("overload", "relief", "erode"):
                D.circle(
                    self.screen,
                    TEAL if e.kind == "relief" else RED,
                    p if e.kind != "erode" else p + (0, 37),
                    16 + 16 * (w.time - e.world_time_s),
                    2,
                )
        if self.precise:
            self.text("进食", x + 76, 432, 11, MUTED)
            self.bar(
                x + 108, 430, 112, w.income / max(0.001, w.income + w.passive), TEAL
            )
            self.text("侵蚀", x + 76, 447, 11, MUTED)
            self.bar(
                x + 108,
                445,
                112,
                w.direct / max(0.001, w.direct + w.broken_injury),
                RED,
            )

    def panel(self):
        w = self.w
        x = self.area.right
        self.box((x, 74, self.W - x, self.area.h), WHITE, 0)
        x += 18
        y = 98
        if self.sound_panel:
            self.text("声音设置   /   F4", x, 104, 18, INK, True)
            for j, (key, name) in enumerate(
                zip(
                    ("master", "music", "stinger", "alert", "gameplay", "ui"),
                    ("总音量", "音乐", "音乐短句", "警告", "游戏音效", "界面"),
                )
            ):
                v = self.audio.mix[key]
                self.text(f"{name}   {v:.0%}", x, 151 + j * 44, 14)
                self.bar(x, 166 + j * 44, 110, v, TEAL)
                for i, sign in enumerate(("-", "+")):
                    self.button(
                        "gain" + sign + key,
                        (x + 128 + 46 * i, 137 + j * 44, 40, 30),
                        sign,
                    )
            self.button(
                "mute",
                (x, 408, 214, 36),
                "打开声音" if self.audio.muted else "静音   M",
            )
            self.controls(x, self.area.bottom - 102)
            return
        if self.show_self:
            self.self_panel(x)
            y = self.area.bottom - 102
            self.controls(x, y)
            return
        if w.modern:
            if w.mode in LEVELS:
                l = LEVELS[w.mode]
                boss = w.enemies.get(w.boss_id)
                title = l.title if not boss else "自我否定"
                status = f"维持  {w.progress:.1f} / {l.duration:g} 秒"
                if boss:
                    status = f"生命  {boss.hp:.0f}     召唤 {max(0,w.summon_due-w.time):.1f} 秒"
                elif w.state.vit < l.vit or w.state.mood < l.mood:
                    status += (
                        f"  宽限 {max(0,l.grace-w.lapse):.0f}"
                        if w.lapse < l.grace
                        else "  回落"
                    )
            else:
                title = "无尽构筑"
                status = f"下次选择  {max(0,w.reward_due-w.time):.1f} 秒"
            self.text(title, x, y, 18, INK, True)
            self.text(status, x, y + 28, 14, TEAL, True)
            self.text(f"消灭 {w.kills}   在场 {len(w.enemies)}", x, y + 52, 14, MUTED)
            y += 90
        elif w.stage:
            title, l1, l2 = LESSONS[w.stage - 1]
            self.text(f"序章   {w.stage} / 7    {title}", x, y, 17, TEAL, True)
            self.text(l1, x, y + 30, 14)
            self.text(l2, x, y + 53, 14)
            y += 89
            if w.stage >= 6:
                self.button(
                    "summon" if w.stage == 6 else FIRST,
                    (x, y - 9, 220, 32),
                    "再召唤一次愤怒" if w.stage == 6 else "进入第一章 · 身材焦虑",
                    True,
                )
                y += 44
        else:
            self.text("无尽生存", x, y, 19, INK, True)
            self.text(
                f"消灭  {w.kills}    在场  {len(w.enemies)}", x, y + 30, 14, MUTED
            )
            self.text(
                f"下次来袭   {max(0,w.deadline-w.time):.1f} 秒",
                x,
                y + 53,
                14,
                RED,
                True,
            )
            y += 90
        D.line(self.screen, HAIR, (x, y - 9), (x + 222, y - 9))
        n = self.get(self.selected)
        if n:
            from .archive import inspector

            inspector(self, n, x, y)
        elif self.space_cell is not None and not self.tool:
            from .space import panel
            panel(self,x,y)
        else:
            self.text("如何开始", x, y + 20, 17, INK, True)
            for i, line in enumerate(
                [
                    "① 放置进食，拖动日常连向它",
                    "② 接上睡眠，扩大建造范围",
                    "③ 接上锻炼，保护周边节点",
                    "④ 用计划向枢纽投射动力",
                    "伤害满额时本局结束。",
                ]
            ):
                self.text(line, x, y + 55 + i * 28, 14, MUTED)
        y = self.area.bottom - 102
        self.controls(x, y)

    def controls(self, x, y):
        if self.w.modern:
            self.button("slots", (x, y - 13, 63, 25), "存档", size=13)
            self.button("catalog", (x + 68, y - 13, 64, 25), "图鉴", size=13)
        else:
            self.text("右键平移  ·  滚轮缩放", x, y, 12, MUTED)
        self.button("sound", (x + 140, y - 13, 80, 25), "声音 F4", self.sound_panel, 12)
        self.button("home", (x, y + 17, 106, 32), "回到圆心", size=14)
        self.button("debug", (x + 114, y + 17, 106, 32), "调试 F3", self.debug, 14)
        self.button("retry", (x, y + 57, 106, 32), "重新开始", size=14)
        self.button("menu", (x + 114, y + 57, 106, 32), "返回菜单", size=14)

    def hud(self):
        w = self.w
        self.box((0, 0, self.W, 74), WHITE, 0)
        self.logo(31, 37, 19)
        self.button(
            "self",
            (56, 15, 111, 43),
            "自我  SELF",
            self.show_self and not self.sound_panel,
        )
        cells = [
            ("能量", f"{w.energy:.1f} +{w.income+w.passive:.1f}/s"),
            (
                "超载" if w.state.overload else "总理智",
                (
                    ("充裕" if w.state.free > 0 else "紧张")
                    if w.modern and not self.precise
                    else f"{w.san:.1f}"
                ),
            ),
            ("真实动力", f"{sum(h.real for h in w.hubs):.1f}"),
            (
                "直接侵蚀" if w.erosion else "伤害",
                f"{w.injury:.1f} / {w.c.injury.fail_threshold:g}",
            ),
            ("生存时间", clockstr(w.time)),
        ]
        if getattr(w, "field_state", None) is not None:
            cells[2] = (
                "真实 / 目标",
                f"{sum(h.real for h in w.hubs):.1f} / {w.motivation_target:.1f}",
            )
            x = 186 + 2 * (self.W - 314) / 5
            self.text(
                f"投射 {sum(h.fake for h in w.hubs):.1f}  沉浸 +{sum(w.motivation_bonus_by_node.values()):.1%}",
                x,
                63,
                11,
                TEAL,
            )
        for i, (label, value) in enumerate(cells):
            x = 186 + i * (self.W - 314) / 5
            self.text(
                label,
                x,
                19,
                13,
                (
                    RED
                    if (i == 1 and w.state.overload) or (i == 3 and w.erosion)
                    else MUTED
                ),
            )
            self.text(
                value,
                x,
                45,
                17 if font(17, True).size(value)[0] < (self.W - 314) / 5 - 5 else 13,
                (
                    RED
                    if i == 3 or (i == 1 and w.state.overload)
                    else TEAL if i == 0 else INK
                ),
                True,
            )
            if i == 3:
                self.bar(x, 61, 100, w.injury / w.c.injury.fail_threshold, RED)
        self.button(
            "pause",
            (self.W - 119, 16, 102, 42),
            "继续  >" if self.s.paused else "暂停  II",
            True,
        )
        self.panel()
        y = self.area.bottom
        from . import archive as ui

        key = (
            ui.slots(self),
            tuple(ui.allowed(w, k) for k in ui.slots(self)),
            self.W,
            y,
            self.tool,
            self.mouse if self.mouse[1] >= y else None,
            w.c,
        )
        if key != getattr(self, "toolbar_key", None):
            marker = len(self.buttons)
            self.toolbar(w, y)
            self.toolbar_buttons = self.buttons[marker:]
            self.toolbar_image = self.screen.subsurface(R(0, y, self.W, 108)).copy()
            self.toolbar_key = key
        else:
            self.buttons.extend(self.toolbar_buttons)
            self.screen.blit(self.toolbar_image, (0, y))
        self.status(w, y)

    def toolbar(self, w, y):
        self.box((0, y, self.W, 108), WHITE, 0, HAIR)
        from . import archive as ui

        count = 6
        bw = int((self.W - 32) * 0.64 / count)
        for i, k in enumerate(ui.slots(self)):
            code = ui.allowed(w, k)
            r = ui.tile(
                self,
                k if code == "OK" else None,
                (14 + i * bw, y + 14, bw - 7, 78),
                self.tool == k,
            )
            if code == "OK" or k in ui.eligible(self):
                self.icon(k, (r.x + 20, r.y + 24), 13)
                ui.fit(
                    self,
                    f"{i+1} {LABEL[k]}",
                    r.x + 38,
                    r.y + 24,
                    r.w - 41,
                    15,
                    INK,
                    True,
                )
            else:
                self.text(
                    f"{i+1}  未解锁", r.centerx, r.y + 24, 14, MUTED, True, "center"
                )
            line = ui.cost(w, k) if code == "OK" else self.reason(code)
            ui.fit(
                self,
                line,
                r.x + 10,
                r.y + 56,
                r.w - 16,
                13,
                MUTED if code == "OK" else RED,
            )
        self.button("build", (14 + 5 * bw, y + 14, bw - 7, 78), "行为库 +", True, 14)
        x = 18 + count * bw
        width = (self.W - x - 10) // 2
        for i, (k, label) in enumerate(
            [
                ("connect", "连线  C"),
                ("project", "投射  P"),
                ("detach", "断开  X"),
                ("destroy", "拆除  Del"),
            ]
        ):
            self.button(
                k,
                (x + i % 2 * width, y + 14 + i // 2 * 42, width - 6, 36),
                label,
                self.tool == k,
            )

    def status(self, w, y):
        msg = {
            "connect": "从枢纽或已接入的行为，拖到未连接的行为",
            "project": "从计划拖到目标枢纽",
            "destroy": "选择要拆除的节点",
            "detach": "选择要断开的行为",
        }.get(self.tool, "")
        if not msg and not self.tool and not any(h.kind == "daily" for h in w.hubs):
            msg = "没有日常  ·  放置免费想象，选择闭合成日常"
        if self.s.paused:
            msg = "已暂停  ·  可编辑    " + msg
        if pg.time.get_ticks() < self.until:
            msg = self.note
        if msg and self.page not in ("equipment", "build"):
            width = font(15, True).size(msg)[0] + 38
            self.box((self.area.centerx - width / 2, y - 50, width, 36), INK, 18)
            self.text(msg, self.area.centerx, y - 32, 15, WHITE, True, "center")
        if w.erosion:
            D.rect(
                self.screen,
                RED,
                self.area,
                2 if self.low else 2 + int(2 + 2 * sin(w.time * 6)),
            )
        if self.audio.muted:
            self.text("静音", self.area.right - 52, 96, 13, MUTED, True)
        if self.debug:
            ms = sorted(self.s.ms or [0])
            self.box((12, 86, 355, 125), INK, 9)
            for i, t in enumerate(
                [
                    f"SEED {w.seed}   TICK {w.tick}   FPS {self.clock.get_fps():.0f}",
                    f"ms  p50/95/99  "
                    + " / ".join(
                        f"{ms[int((len(ms)-1)*q)]:.2f}" for q in (0.5, 0.95, 0.99)
                    ),
                    f"RME {self.audio.bar}   late {self.audio.late}   dropped {self.audio.backend.dropped}   overflow {w.stream.dropped}",
                    f"Fake {sum(h.fake for h in w.hubs):.2f}    Broken {len(w.ruins)}   +{sum(map(w.rate,w.groups())):.2f}/s",
                ]
            ):
                self.text(t, 24, 105 + i * 27, 14, MINT)

    def menu(self):
        self.debug = False
        if self.prefs.warning:
            self.text(self.prefs.warning, 36, self.H - 32, 14, RED)
        x = self.W * 0.095
        y = self.H * 0.49
        self.logo(x + 23, y - 210, 25)
        self.text("日 常 防 线     /     DEMO   0.5.3", x + 64, y - 210, 16, TEAL, True)
        self.text("ROUTINE", x - 5, y - 117, 78, INK, True)
        self.text("把日常连成循环，抵御来袭的情绪。", x, y - 34, 20, MUTED)
        self.button("chapters", (x, y + 8, 318, 53), "章节模式", True, 18)
        self.button("routine", (x, y + 70, 318, 47), "无尽构筑", False, 17)
        self.button("catalog", (x, y + 127, 154, 40), "图鉴")
        self.button("slots", (x + 164, y + 127, 154, 40), "读档")
        self.button("settings", (x + 110, y + 181, 208, 36), "设置   /   快捷栏")
        self.button("quit", (x, y + 181, 100, 36), "退出")
        p = V(self.W * 0.725, y)
        r = min(self.W * 0.205, self.H * 0.32)
        D.circle(self.screen, self.theme["surface"], p, r)
        D.circle(self.screen, self.theme["boundary"], p, r, 2)
        D.circle(self.screen, self.theme["major"], p, r * 0.76, 1)
        pts = [
            p + V(-0.45, 0.2) * r,
            p + V(-0.19, -0.46) * r,
            p + V(0.48, -0.24) * r,
            p + V(0.23, 0.43) * r,
        ]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            self.edge(a, b, 34, 34, 94)
        for a, k in zip(pts, ["daily", "eat", "sleep", "exercise"]):
            self.icon(k, a, 36)
        self.face(p + V(0.88, 0.39) * r, 37)
        self.text("01    /    日常循环", p.x, p.y + r + 37, 15, TEAL, True, "center")

    def dialog(self):
        w = self.w
        shade = pg.Surface(self.screen.get_size(), pg.SRCALPHA)
        shade.fill((12, 34, 34, 130))
        self.screen.blit(shade, (0, 0))
        self.buttons = []
        x, y = self.W // 2, self.H // 2
        self.box((x - 233, y - 137, 466, 274), WHITE, 19)
        k = self.modal
        title = {
            "destroy": "确认拆除？",
            "retry": "重新开始？",
            "menu": "返回菜单？",
            "failed": "伤害已满 · 本局结束",
            "victory": "已消灭自我否定 · 通关",
        }[k]
        lines = ["当前进度将结束。", f"种子   {w.seed}"]
        if k == "destroy":
            n = w.nodes[self.selected]
            count, d, h = w.estimate(n)
            lines = [
                f"剩余行为 {count}  ·  残骸 {d:.1f} 秒  ·  不退款",
                f"预计本链伤害 {h/w.c.injury.seconds_per_minute:.2f} / 秒"
                + ("，原链将解散" if n.hub else ""),
            ]
        if k == "failed":
            lines = [
                f"生存   {clockstr(w.time)}     消灭   {w.kills}",
                f"种子   {w.seed}",
            ]
        if k == "victory":
            from .panels import WRITE_ERROR

            if self.notice == WRITE_ERROR:
                self.text("通关进度尚未保存", x, y - 80, 22, RED, True, "center")
                self.text(self.notice, x, y, 15, INK, False, "center")
                if self.quit_warning:
                    self.text(
                        "再次关闭窗口将放弃未保存的奖励",
                        x,
                        y + 30,
                        14,
                        RED,
                        False,
                        "center",
                    )
                self.button("yes", (x - 96, y + 56, 192, 49), "重试保存", True)
                return
            lines = [
                f"用时 {clockstr(w.time)}    消灭 {w.kills}",
                self.notice or "本次情境已完成",
            ]
        self.text(title, x, y - 88, 24, INK, True, "center")
        for i, l in enumerate(lines):
            self.text(l, x, y - 27 + i * 34, 16, MUTED, False, "center")
        self.button(
            "yes",
            (x - 197, y + 56, 188, 49),
            "同种子重试" if k in ("failed", "victory") else "确认",
            True,
        )
        self.button(
            "no",
            (x + 9, y + 56, 188, 49),
            "返回菜单" if k in ("failed", "victory") else "取消",
        )
