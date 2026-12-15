"""Art Lab fixtures. None of these observations drive gameplay."""

from types import SimpleNamespace
from ..world import Node, Enemy, Ruin, SelfState
from ..audio import Engine
from .scene import capture
from pygame import Vector2


def attach(app, kind):
    c = app.cfg
    nodes = {}
    enemies = {}
    ruins = {}
    app.audio = Engine(123)
    app.s = SimpleNamespace(paused=False)
    app.camera = Vector2()
    app.source = app.selected = app.until = 0
    app.tool = app.note = ""
    app.show_self = app.precise = kind == "self"

    def node(i, k, pos, owner=0):
        pos = tuple(round(x) for x in pos)
        hub = k in ("imagination", "daily")
        n = Node(
            i,
            k,
            pos,
            c.world.hub_hp if hub else getattr(c.action, k).hp,
            c.world.hub_radius if hub else getattr(c.action, k).radius,
            i if hub else owner,
        )
        nodes[i] = n
        if owner:
            nodes[owner].chain.append(i)
            n.eff = 1
            n.inp = 100
            n.out = 85
        return n

    daily = node(1, "daily", (-2, 0))
    daily.real = 100
    for i, (k, pos) in enumerate(
        zip(
            ("eat", "sleep", "exercise", "plan"),
            ((-1, 2), (1, 2), (2, 0), (-1, -2)),
        ),
        2,
    ):
        node(i, k, pos, 1)
    nodes[5].target = 6
    node(6, "imagination", (2, -2)).fake = 20
    if kind == "network":
        node(7, "daily", (-4, 0))
        node(8, "eat", (-4, 1), 7).out = 0
        node(9, "eat", (3, -1), 6).out = 14
        node(10, "plan", (3, 2))
    if kind == "combat":
        enemies[11] = Enemy(
            11, (3, 1), c.anger.hp, 0, 0, 1, 0, c.anger.radius, until=100
        )
        ruins[90] = Ruin(90, (-3, -2), 0.44, 1, 10)
        nodes[4].hp = 30
        app.selected = 4
    w = SimpleNamespace(
        modern=False,
        mode="fixture",
        nodes=nodes,
        enemies=enemies,
        ruins=ruins,
        hubs=[n for n in nodes.values() if n.hub],
        time=0,
        center=(0, 0),
        radius=5,
        c=c,
        stage=0,
        committed={5: (6, 20)},
        energy=110,
        income=2,
        passive=c.self_state.passive,
        san=25,
        injury=0,
        erosion=0,
        direct=0,
        broken_injury=0,
        state=SelfState(25, 4, 80, 80, 75),
        kills=0,
        deadline=20,
        spec=lambda k: getattr(c.action, k),
    )
    if kind == "overload":
        for i, p in enumerate(
            ((-3, 1.7), (-3.3, -1), (-2, -2.4), (0, 3), (3, 0), (3, 2)), 7
        ):
            node(i, "imagination", p)
        w.hubs = [n for n in nodes.values() if n.hub]
        w.state = SelfState(25, 28, 80, 80, 75)
        app.show_self = app.precise = True
    if kind == "mixer":
        app.sound_panel = True
    app.w = w
    return capture(w)
