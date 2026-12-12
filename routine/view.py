import pygame as pg
from math import sin, cos, tau, dist
from functools import lru_cache
from .config import ROOT
from .world import KINDS, ordered

V = pg.Vector2
R = pg.Rect
D = pg.draw
INK = "#172F34"
MUTED = "#516F70"
PAPER = "#F6F6EF"
WHITE = "#FFFEFA"
MINT = "#B7E8CE"
TEAL = "#126D5E"
RED = "#C64433"
PURPLE = "#8254AE"
HAIR = "#D5DED6"
LABEL = dict(
    zip(
        KINDS + ("daily", "broken", "anger"),
        ["进食", "睡眠", "锻炼", "计划", "想象", "日常", "残骸", "愤怒"],
    )
)
COLOR = dict(
    zip(
        LABEL,
        [
            "#FFCA7D",
            "#AACDF7",
            "#FF9782",
            "#CDB4F6",
            "#DAEEDF",
            MINT,
            "#CCD2D1",
            "#F57150",
        ],
    )
)
DESC = ["生产能量", "扩大理智圈", "自动攻击", "投射动力", "可转日常"]
LESSONS = [
    ("接入进食", "放置「进食」，从日常拖到它。", "运行时间，观察能量增加。"),
    ("扩张与防守", "再放睡眠和锻炼，依次拖动", "进食 → 睡眠 → 锻炼。"),
    ("调整顺序", "选锻炼，按 X 断开。日常拖到", "锻炼，再点锻炼查看输入输出。"),
    ("投射动力", "放想象和计划。日常拖到计划，", "按 P 从计划拖到想象，等投射。"),
    ("形成新日常", "用连线工具点两次想象自连。", "若有行为，从末塔拖回想象。"),
    ("观察破缺", "可拆一座已接入的行为塔。", "等残骸消失，观察伤害增长。"),
    ("练习完成", "已掌握日常循环和防守。", "可进入全新的无尽生存。"),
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

    def icon(self, k, p, r):
        x, y = p
        r = max(5, int(r))
        c = COLOR[k]
        width = max(1, round(r * 0.1))

        def pts(seq):
            return [(x + a * r, y + b * r) for a, b in seq]

        def line(q):
            D.lines(self.screen, INK, False, pts(q), width)

        if k == "imagination":
            q = pts([(0, -1), (1, 0), (0, 1), (-1, 0)])
            D.polygon(self.screen, c, q)
            D.polygon(self.screen, INK, q, width)
            D.circle(self.screen, INK, p, max(2, r // 6))
            return
        if k == "plan":
            rect = R(0, 0, 1.85 * r, 1.85 * r)
            rect.center = p
            self.box(rect, c, r // 4, INK)
            line([(-0.38, 0.38), (0.35, -0.35), (-0.26, -0.35)])
            line([(0.35, -0.35), (0.35, 0.26)])
            return
        D.circle(self.screen, c, p, r)
        D.circle(self.screen, INK, p, r, width)
        if k == "daily":
            D.circle(self.screen, TEAL, p, int(r * 0.63), width)
            D.circle(self.screen, TEAL, p, int(r * 0.24))
        elif k == "eat":
            D.polygon(
                self.screen,
                INK,
                pts(
                    [
                        (-0.56, -0.08),
                        (0.56, -0.08),
                        (0.31, 0.37),
                        (0, 0.46),
                        (-0.31, 0.37),
                    ]
                ),
            )
            line([(-0.3, -0.3), (0.43, -0.54)])
        elif k == "exercise":
            D.polygon(self.screen, INK, pts([(0, -0.63), (0.58, 0.42), (-0.58, 0.42)]))
            D.polygon(self.screen, c, pts([(0, -0.23), (0.24, 0.24), (-0.24, 0.24)]))
        elif k == "sleep":
            D.circle(self.screen, INK, p, int(0.56 * r))
            D.circle(self.screen, c, (x + 0.24 * r, y - 0.2 * r), int(0.5 * r))
        else:
            line([(-0.35, -0.35), (0.35, 0.35)])
            line([(-0.35, 0.35), (0.35, -0.35)])

    def edge(self, p, q, r, s, m, fake=False, offset=0):
        v = V(q) - p
        if v.length() < 1:
            return
        v = v.normalize()
        n = V(-v.y, v.x)
        x = V(p) + v * r + n * offset
        y = V(q) - v * (s + 3) + n * offset
        d = (y - x).dot(v)
        if d < 3:
            return
        col = PURPLE if fake else TEAL if m else "#96AAA8"
        width = 2 if fake else max(1, min(11, round(1 + m * 0.055)))
        if fake:
            clipped = self.area.clipline(x, y)
            if not clipped:
                return
            x = V(clipped[0])
            d = dist(*clipped)
            for i in range(0, int(d), 13):
                D.line(self.screen, col, x + v * i, x + v * min(d, i + 7), width)
        else:
            D.line(self.screen, col, x, y - v * 4, width)
        D.polygon(self.screen, col, [y, y - v * 10 + n * 6, y - v * 10 - n * 6])
        if m > 100 or (self.debug and d > 45):
            self.text(f"{m:.1f}", *((x + y) / 2 + n * 11), 12, col, True, "center")

    def board(self):
        w = self.w
        surf = self.screen
        surf.set_clip(self.area)
        scale = self.scale
        center = self.xy(w.center)
        radius = int(w.radius * scale)
        D.circle(surf, "#E4F0E6", center, radius)
        spacing = scale if scale > 26 else 2 * scale
        x, y = self.xy((0, 0))
        for i in range(int(self.area.w / spacing) + 2):
            for j in range(int(self.area.h / spacing) + 2):
                D.circle(
                    surf,
                    "#C5D7CE",
                    (
                        x % spacing + i * spacing,
                        y % spacing
                        + j * spacing
                        + self.area.top
                        - self.area.top % spacing,
                    ),
                    1,
                )
        D.circle(surf, "#91BEAE", center, radius, 2)
        self.text(
            "SAN   /   " + f"{w.radius:.1f} u",
            center.x,
            center.y - radius - 14,
            12,
            TEAL,
            True,
            "center",
        )

        def rad(n):
            return max(9, int(n.radius * scale))

        for h in w.hubs:
            last = h
            for i in h.chain + ([h.id] if h.kind == "daily" and h.chain else []):
                n = w.nodes[i]
                self.edge(
                    self.xy(last.pos),
                    self.xy(n.pos),
                    rad(last),
                    rad(n),
                    last.h if last.hub else last.out,
                    False,
                    5 if len(h.chain) == 1 else 0,
                )
                last = n
        for n in w.nodes.values():
            if n.target:
                h = w.nodes[n.target]
                self.edge(
                    self.xy(n.pos),
                    self.xy(h.pos),
                    rad(n),
                    rad(h),
                    w.committed.get(n.id, (0, 0))[1],
                    True,
                    10,
                )
        for n in list(w.ruins.values()) + list(w.nodes.values()):
            p = self.xy(n.pos)
            r = rad(n)
            if n.id == self.selected or n.id == self.source:
                D.circle(surf, PURPLE if self.tool == "project" else TEAL, p, r + 6, 2)
            if n.kind == "exercise" and (self.debug or self.selected == n.id):
                D.circle(
                    surf, "#DE8E74", p, int(w.c.action.exercise.attack_range * scale), 1
                )
            self.icon(n.kind, p, r)
            if n.kind == "broken":
                self.text(
                    f"{n.end-w.time:.1f}s", p.x, p.y + r + 11, 13, RED, True, "center"
                )
            else:
                hp = w.c.world.hub_hp if n.hub else w.spec(n.kind).hp
                if n.hp < hp:
                    self.bar(p.x - r, p.y - r - 9, 2 * r, n.hp / hp, RED)
                if n.hub or self.debug or not n.owner or n.id == self.selected:
                    label = (
                        (LABEL[n.kind] + f"  {n.h:.1f}")
                        if n.hub
                        else ("未连接" if not n.owner else f"{n.eff:.0%}")
                    )
                    if self.debug:
                        label += f" #{n.id}"
                    tw = font(13, True).size(label)[0] + 8
                    self.box((p.x - tw / 2, p.y + r + 5, tw, 20), WHITE, 6)
                    self.text(
                        label,
                        p.x,
                        p.y + r + 15,
                        13,
                        TEAL if n.owner else MUTED,
                        True,
                        "center",
                    )
        for e in w.enemies.values():
            p = self.xy(e.pos)
            r = max(17, int(e.radius * scale * 1.65))
            if self.debug and e.target:
                D.line(surf, RED, p, self.xy(w.nodes[e.target].pos))
            if e.id == self.selected:
                D.circle(surf, INK, p, r + 6, 2)
            self.face(p, r)
            if e.until > w.time:
                D.circle(surf, RED, p, r + 2, 3)
                self.text("!", p.x + r, p.y - r, 18, RED, True)
            self.bar(
                p.x - r,
                p.y - r - 7,
                2 * r,
                min(
                    1,
                    e.hp
                    / (
                        w.c.anger.hp
                        * (1 + w.c.spawn.hp_growth * e.born / w.c.spawn.difficulty_time)
                        if not w.stage
                        else w.c.anger.hp
                    ),
                ),
                RED,
            )
        for t, k, *args in reversed(w.events):
            if w.time - t > 0.14:
                break
            if k in ("hit", "strike"):
                D.line(
                    surf,
                    RED if k == "strike" else "#EE9F21",
                    self.xy(args[0]),
                    self.xy(args[1]),
                    4,
                )
                D.circle(surf, WHITE, self.xy(args[1]), 8, 3)
        if self.source in w.nodes:
            D.line(
                surf,
                PURPLE if self.tool == "project" else TEAL,
                self.xy(w.nodes[self.source].pos),
                self.mouse,
                3,
            )
        if self.tool in KINDS and self.area.collidepoint(self.mouse):
            err = w.placement(self.tool, self.worldpos(self.mouse))
            self.icon(
                self.tool,
                self.mouse,
                round(
                    scale
                    * (
                        w.c.world.hub_radius
                        if self.tool == "imagination"
                        else w.spec(self.tool).radius
                    )
                ),
            )
            self.text(
                self.reason(err) if err != "OK" else "点击放置",
                self.mouse[0],
                self.mouse[1] + 40,
                14,
                RED if err != "OK" else TEAL,
                True,
                "center",
            )
        surf.set_clip(None)

    def face(self, p, r):
        if self.emoji:
            if r not in self.faces:
                self.faces[r] = pg.transform.smoothscale(self.emoji, (r * 2, r * 2))
            self.screen.blit(self.faces[r], (p[0] - r, p[1] - r))
        else:
            D.circle(self.screen, RED, p, r)
            self.text("!", *p, 16, WHITE, True, "center")

    def bar(self, x, y, width, frac, col):
        self.box((x, y, width, 5), HAIR, 2)
        self.box((x, y, max(0, width * frac), 5), col, 2)

    def inspect(self, n):
        w = self.w
        if n.kind == "anger":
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
        }[n.kind]
        return [
            f"生命  {n.hp:.1f}    所属  #{n.owner or '—'}",
            f"输入  {n.inp:.2f}    输出  {n.out:.2f}",
            f"效率  {n.eff:.1%}     门槛  {s.min_m:g}",
            f"消耗  {s.a if n.eff else 0:g} + {n.cost:.2f}",
            effect,
        ]

    def panel(self):
        w = self.w
        x = self.area.right
        self.box((x, 74, self.W - x, self.area.h), WHITE, 0)
        x += 18
        y = 98
        if w.stage:
            title, l1, l2 = LESSONS[w.stage - 1]
            self.text(f"教程   {w.stage} / 7    {title}", x, y, 17, TEAL, True)
            self.text(l1, x, y + 30, 14)
            self.text(l2, x, y + 53, 14)
            y += 89
            if w.stage >= 6:
                self.button(
                    "summon" if w.stage == 6 else "endless",
                    (x, y - 9, 220, 32),
                    "再召唤一次愤怒" if w.stage == 6 else "进入无尽生存",
                    True,
                )
                y += 44
        else:
            self.text("无尽生存", x, y, 19, INK, True)
            self.text(
                f"击退  {w.kills}    在场  {len(w.enemies)}", x, y + 30, 14, MUTED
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
            if n.kind == "anger":
                self.face((x + 15, y + 22), 17)
            else:
                self.icon(n.kind, (x + 15, y + 22), 15)
            self.text(f"{LABEL[n.kind]}    #{n.id}", x + 43, y + 22, 19, INK, True)
            for i, line in enumerate(self.inspect(n)):
                self.text(line, x, y + 61 + 25 * i, 14)
            if n.kind == "plan" and n.target:
                self.button("clear", (x, y + 180, 210, 32), "取消投射")
            if n.kind == "imagination":
                self.button("close", (x, y + 180, 210, 32), "闭合成日常")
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
        self.text("中键平移  ·  滚轮缩放  ·  右键取消", x, y, 13, MUTED)
        self.button("home", (x, y + 17, 106, 32), "回到圆心", size=14)
        self.button("debug", (x + 114, y + 17, 106, 32), "调试 F3", self.debug, 14)
        self.button("retry", (x, y + 57, 106, 32), "重新开始", size=14)
        self.button("menu", (x + 114, y + 57, 106, 32), "返回菜单", size=14)

    def hud(self):
        w = self.w
        self.box((0, 0, self.W, 74), WHITE, 0)
        self.logo(31, 37, 19)
        self.text("ROUTINE", 60, 36, 19, INK, True)
        cells = [
            ("能量", f"{w.energy:.1f} +{w.income:.1f}/s"),
            ("理智", f"{w.san:.1f}"),
            ("真实动力", f"{sum(h.real for h in w.hubs):.1f}"),
            ("伤害", f"{w.injury:.1f} / {w.c.injury.fail_threshold:g}"),
            ("生存时间", clockstr(w.time)),
        ]
        for i, (label, value) in enumerate(cells):
            x = 186 + i * (self.W - 314) / 5
            self.text(label, x, 19, 13, MUTED)
            self.text(
                value, x, 45, 17, RED if i == 3 else TEAL if i == 0 else INK, True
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
        self.box((0, y, self.W, 108), WHITE, 0, HAIR)
        bw = int((self.W - 32) * 0.64 / 5)
        for i, k in enumerate(KINDS):
            r = R(14 + i * bw, y + 14, bw - 7, 78)
            self.buttons.append((k, r))
            self.box(
                r,
                (
                    MINT
                    if self.tool == k
                    else PAPER if r.collidepoint(self.mouse) else WHITE
                ),
                10,
                TEAL if self.tool == k else HAIR,
            )
            self.icon(k, (r.x + 23, r.y + 25), 14)
            self.text(f"{i+1}  {LABEL[k]}", r.x + 44, r.y + 24, 15, INK, True)
            cost = "免费" if i == 4 else f"{w.spec(k).cost:g}"
            self.text(
                f"{DESC[i]}  {cost}", r.centerx, r.y + 56, 13, MUTED, False, "center"
            )
        x = 18 + 5 * bw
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
        if msg:
            width = font(15, True).size(msg)[0] + 38
            self.box((self.area.centerx - width / 2, y - 50, width, 36), INK, 18)
            self.text(msg, self.area.centerx, y - 32, 15, WHITE, True, "center")
        if self.debug:
            ms = sorted(self.s.ms or [0])
            self.box((12, 86, 320, 96), INK, 9)
            for i, t in enumerate(
                [
                    f"SEED {w.seed}   TICK {w.tick}   FPS {self.clock.get_fps():.0f}",
                    f"ms  p50/95/99  "
                    + " / ".join(
                        f"{ms[int((len(ms)-1)*q)]:.2f}" for q in (0.5, 0.95, 0.99)
                    ),
                    f"Fake {sum(h.fake for h in w.hubs):.2f}    Broken {len(w.ruins)}   +{sum(map(w.rate,w.groups())):.2f}/s",
                ]
            ):
                self.text(t, 24, 105 + i * 27, 14, MINT)

    def menu(self):
        self.debug = False
        x = self.W * 0.095
        y = self.H * 0.49
        self.logo(x + 23, y - 210, 25)
        self.text("日 常 防 线     /     DEMO   0.1", x + 64, y - 210, 16, TEAL, True)
        self.text("ROUTINE", x - 5, y - 117, 78, INK, True)
        self.text("把日常连成循环，抵御来袭的情绪。", x, y - 34, 20, MUTED)
        self.button("tutorial", (x, y + 36, 318, 60), "开始教程       →", True, 19)
        self.button("endless", (x, y + 109, 318, 60), "无尽生存", False, 19)
        self.button("quit", (x, y + 187, 100, 39), "退出")
        p = V(self.W * 0.725, y)
        r = min(self.W * 0.205, self.H * 0.32)
        D.circle(self.screen, "#E0EFE4", p, r)
        D.circle(self.screen, "#99C6B2", p, r, 2)
        D.circle(self.screen, "#BFDCCD", p, r * 0.76, 1)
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
                f"生存   {clockstr(w.time)}     击退   {w.kills}",
                f"种子   {w.seed}",
            ]
        self.text(title, x, y - 88, 24, INK, True, "center")
        for i, l in enumerate(lines):
            self.text(l, x, y - 27 + i * 34, 16, MUTED, False, "center")
        self.button(
            "yes",
            (x - 197, y + 56, 188, 49),
            "同种子重试" if k == "failed" else "确认",
            True,
        )
        self.button(
            "no", (x + 9, y + 56, 188, 49), "返回菜单" if k == "failed" else "取消"
        )
