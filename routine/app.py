import os, sys, secrets

os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
from .view import *
from .config import load
from .world import World
from .session import Session


class App(View):
    def __init__(self):
        pg.display.init()
        pg.font.init()
        pg.display.set_caption("ROUTINE   /   日常防线")
        self.clock = pg.time.Clock()
        self.screen = pg.display.set_mode(
            (
                min(1280, pg.display.Info().current_w - 60),
                min(800, pg.display.Info().current_h - 80),
            ),
            pg.RESIZABLE,
        )
        self.layout()
        self.cfg = load()
        self.emoji = None
        try:
            self.emoji = pg.image.load(ROOT / "assets/anger.png").convert_alpha()
        except (pg.error, OSError):
            pass
        ico = pg.Surface((64, 64), pg.SRCALPHA)
        old = self.screen
        self.screen = ico
        self.icon("daily", (32, 32), 31)
        self.screen = old
        pg.display.set_icon(ico)
        self.faces = {}
        self.debug = False
        self.s = None
        self.modal = ""
        self.running = True
        self.mouse = (0, 0)
        self.buttons = []

    def layout(self):
        self.W, self.H = self.screen.get_size()
        if self.W < 1000 or self.H < 680:
            self.W, self.H = max(1000, self.W), max(680, self.H)
            self.screen = pg.display.set_mode((self.W, self.H), pg.RESIZABLE)
        self.area = R(0, 74, self.W - 260, self.H - 182)

    def start(self, mode, seed=None):
        if self.s:
            self.s.close()
        self.cfg = load()
        self.w = World(
            seed if seed is not None else secrets.randbelow(1000000), mode, self.cfg
        )
        self.s = Session(self.w, record="--smoke" not in sys.argv)
        self.modal = self.tool = self.note = ""
        self.buttons = []
        self.until = self.selected = self.source = 0
        self.down = None
        self.debug = False
        self.camera = V(0, 0)
        self.scale = min(self.cfg.world.pixels_per_unit, self.area.h / 10)

    def xy(self, p):
        d = (V(p) - self.camera) * self.scale
        return V(self.area.center) + (d.x, -d.y)

    def worldpos(self, p):
        d = (V(p) - self.area.center) / self.scale
        return tuple(self.camera + (d.x, -d.y))

    def get(self, i):
        return self.w.nodes.get(i) or self.w.enemies.get(i) or self.w.ruins.get(i)

    def hit(self, p):
        candidates = []
        for group in (self.w.nodes, self.w.enemies, self.w.ruins):
            for i, n in group.items():
                d = dist(self.xy(n.pos), p)
                if d <= max(n.radius * self.scale + 6, 15):
                    candidates.append((d, i))
        return min(candidates, default=(0, 0))[1]

    def reason(self, code):
        return {
            "OUTSIDE_SAN": "超出理智圈",
            "COLLISION": "位置被占用",
            "INSUFFICIENT_ENERGY": "能量不足，接入进食可持续生产",
            "NOT_TAIL": "请从链尾连回想象",
            "NO_ROUTINE": "请先接入枢纽",
            "ALREADY_OWNED": "已有归属，先断开",
            "INVALID_TARGET": "目标不合适，请检查连线方向",
            "NOT_FOUND": "节点已失效",
        }.get(code, code)

    def tell(self, msg):
        self.note = msg
        self.until = pg.time.get_ticks() + 2000

    def do(self, *args):
        code = self.s.command(*args)
        if code != "OK":
            self.tell(self.reason(code))
            return False
        self.until = 0
        return True

    def cancel(self):
        self.tool = ""
        self.source = 0
        self.down = None

    def action(self, k):
        if k == "quit":
            self.running = False
            return
        if k in ("tutorial", "endless"):
            self.start(k)
            return
        if k in ("yes", "no"):
            cmd = self.modal
            self.modal = ""
            self.buttons = []
            if cmd == "failed":
                cmd = "retry" if k == "yes" else "menu"
            elif k == "no":
                return
            if cmd == "retry":
                self.start(self.w.mode, self.w.seed)
            elif cmd == "menu":
                self.s.close()
                self.s = None
            elif cmd == "destroy":
                self.do("destroy", self.selected)
                self.cancel()
            return
        if not self.s or self.modal:
            return
        self.cancel()
        if k == "home":
            self.camera = V(self.w.center)
            self.scale = min(self.cfg.world.pixels_per_unit, self.area.h / 10)
        elif k == "debug":
            self.debug = not self.debug
        elif k == "pause":
            self.s.pause(not self.s.paused)
        elif k in ("menu", "retry"):
            self.modal = k
        elif k == "summon":
            self.do(k)
        elif k == "clear":
            self.do("project", self.selected, 0)
        elif k == "close":
            n = self.get(self.selected)
            if n and n.kind == "imagination":
                self.do(k, n.id, n.chain[-1] if n.chain else n.id)
        elif (
            k in ("destroy", "detach")
            and self.selected in self.w.nodes
            and (k == "destroy" or not self.get(self.selected).hub)
        ):
            if k == "destroy":
                self.modal = k
            else:
                self.do(k, self.selected)
        else:
            self.tool = k

    def link(self, i, j):
        b = self.get(j)
        if self.tool == "project":
            ok = self.do("project", i, j)
        elif b and b.kind == "imagination":
            ok = self.do("close", j, i)
        else:
            ok = self.do("insert", i, j)
        if ok:
            self.selected = j
        self.cancel()

    def press(self, p):
        for key, rect in reversed(self.buttons):
            if rect.collidepoint(p):
                self.action(key)
                return
        if not self.s or self.modal or not self.area.collidepoint(p):
            return
        i = self.hit(p)
        if self.tool in KINDS:
            if self.do("place", self.tool, self.worldpos(p)):
                self.selected = self.w.serial
                self.cancel()
            return
        if not i:
            self.selected = 0
            self.cancel()
            return
        if self.source and self.tool in ("connect", "project"):
            self.link(self.source, i)
            return
        self.selected = i
        if i not in self.w.nodes:
            return
        if self.tool in ("detach", "destroy"):
            if self.tool == "detach" and self.w.nodes[i].hub:
                self.tell("请点行为塔")
                return
            self.action(self.tool)
            return
        if self.w.stage == 3 and not self.w.nodes[i].hub:
            self.do("inspect", i)
        self.source = i
        self.down = p

    def release(self, p):
        if not self.down:
            return
        start = self.down
        self.down = None
        j = self.hit(p) if self.area.collidepoint(p) else 0
        if self.source and j and (j != self.source or dist(start, p) > 6):
            self.link(self.source, j)
        elif self.tool not in ("connect", "project") or not j:
            self.source = 0

    def event(self, e):
        if e.type == pg.QUIT:
            self.running = False
            return
        if e.type == pg.VIDEORESIZE:
            self.layout()
            return
        if e.type == pg.WINDOWFOCUSLOST and self.s:
            self.s.pause(True)
            self.cancel()
            return
        if self.modal:
            if e.type == pg.KEYDOWN and e.key in (pg.K_ESCAPE, pg.K_RETURN):
                self.action("yes" if e.key == pg.K_RETURN else "no")
            elif e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
                for key, rect in self.buttons:
                    if key in ("yes", "no") and rect.collidepoint(e.pos):
                        self.action(key)
                        break
            return
        if e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
            self.press(e.pos)
            return
        if not self.s:
            return
        if e.type == pg.MOUSEBUTTONUP and e.button == 1:
            self.release(e.pos)
        if e.type == pg.MOUSEBUTTONDOWN and e.button == 3:
            self.cancel()
        if e.type == pg.MOUSEMOTION and e.buttons[1]:
            self.camera -= V(e.rel[0], -e.rel[1]) / self.scale
        if e.type == pg.MOUSEWHEEL and self.area.collidepoint(self.mouse):
            p = V(self.worldpos(self.mouse))
            self.scale = max(12, min(160, self.scale * 1.12**e.y))
            self.camera += p - V(self.worldpos(self.mouse))
        if e.type == pg.KEYDOWN:
            if e.key == pg.K_ESCAPE:
                self.cancel()
                self.selected = 0
            keys = {
                pg.K_SPACE: "pause",
                pg.K_F3: "debug",
                pg.K_r: "retry",
                pg.K_x: "detach",
                pg.K_c: "connect",
                pg.K_p: "project",
                pg.K_DELETE: "destroy",
                pg.K_HOME: "home",
                **{pg.K_1 + i: k for i, k in enumerate(KINDS)},
            }
            if e.key in keys:
                self.action(keys[e.key])

    def frame(self, dt):
        self.screen.fill(PAPER)
        self.buttons = []
        if not self.s:
            self.menu()
        else:
            if not self.modal:
                self.s.update(dt)
            if self.w.ended is not None:
                self.modal = "failed"
            if self.source not in self.w.nodes:
                self.source = 0
            self.board()
            self.hud()
            if self.modal:
                self.dialog()
        pg.display.flip()

    def run(self):
        try:
            while self.running:
                dt = self.clock.tick(self.cfg.simulation.render_fps) / 1000.0
                self.mouse = pg.mouse.get_pos()
                for e in pg.event.get():
                    self.event(e)
                self.frame(dt)
        finally:
            if self.s:
                self.s.close()
            pg.quit()
