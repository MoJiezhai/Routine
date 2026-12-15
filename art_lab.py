"""Synthetic scenes using the production view and camera."""

import argparse, os, sys, json, time, hashlib
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument(
    "--scene",
    choices="gallery network combat dense interaction self overload mixer grid scale enemy_style tidal palette action_gallery emotion_gallery accessory_gallery icon_size_test chapter_ui codex_ui build_ui inspector_ui equipment_ui settings_ui dense_v032 v032 unlock_reveal_ui endless_offer_ui r2".split(),
    default="gallery",
)
p.add_argument("--out", type=Path)
p.add_argument("--size", default="1280x800")
p.add_argument("--time", type=float, default=1.5)
p.add_argument("--scale", type=float, default=70)
p.add_argument("--headless", action="store_true")
p.add_argument("--bench", action="store_true")
p.add_argument("--matrix", action="store_true")
p.add_argument("--live", action="store_true")
p.add_argument(
    "--device",
    action="store_true",
    help="Hidden native display, default mixer at zero volume",
)
args = p.parse_args()
if args.headless and not args.device:
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.argv.append("--smoke")
from routine.app import App, pg
from routine.view import LABEL, INK, MUTED, TEAL, WHITE, PAPER
from routine.audio import observe
from routine.audio.backend import Mixer
from routine.rendering.scene import capture
from routine.rendering import shapes
from routine.config import fingerprint
from routine.rendering.fixtures import attach
from routine.world import Ruin
from routine.presentation_events import PresentationEvent

from tools import art032

if args.scene in ("r2", "unlock_reveal_ui", "endless_offer_ui"):
    art032.r2(args)
    sys.exit()
if args.scene == "v032":
    art032.all_scenes()
    sys.exit()
dense032 = args.scene == "dense_v032"
if dense032:
    args.scene = "dense"
a = App(hidden=args.device)
a.screen = pg.display.set_mode(
    tuple(map(int, args.size.split("x"))), pg.HIDDEN if args.device else 0
)
a.layout()
if args.scene in art032.SCENES:
    art032.export(a, args.scene, args.out)
    pg.quit()
    sys.exit()
fixture = None
if args.scene in ("dense", "interaction") or args.bench:
    a.start("sandbox", 123)
    w = a.w
    h = w.nodes[1]
    h.pos = (-2, 0)
    for k, pos in zip(
        ("eat", "sleep", "exercise", "plan"),
        [(-1, 2), (1, 2), (2, 0), (-1, -2)],
    ):
        n = w.create(k, pos)
        n.owner = 1
        h.chain.append(n.id)
    imag = w.create("imagination", (2, -2))
    n.target = imag.id
    w.committed[n.id] = (imag.id, 20)
    if args.scene == "dense":
        for i in range(94):
            z = w.create("plan", ((i % 12 - 6) * 0.93, (i // 12 - 4) * 0.97))
            z.owner = 1
            h.chain.append(z.id)
            z.target = imag.id
        for i in range(100):
            enemy = w.spawn(0)
            enemy.pos = ((i % 10 - 5) * 1.1, (i // 10 - 5) * 0.85)
            enemy.hp = 1e6
        for n in w.nodes.values():
            n.hp = 1e6
    else:
        a.tool = "eat"
        a.mouse = tuple(a.xy((1.2, -1.25)))
        a.selected = 2
        a.s.pause(True)
    w.refresh()
else:
    fixture = attach(a, "network" if args.scene == "tidal" else args.scene)
    w = a.w
a.scale = args.scale
if args.scene == "interaction":
    a.mouse = tuple(a.xy((1.2, -1.25)))


def render(t):
    a.buttons = []
    a.draw_time = t
    a.screen.fill(PAPER)
    if fixture:
        w.time = t
    else:
        w.tick = t / w.c.simulation.dt
    if args.scene in ("scale", "enemy_style", "palette"):
        from routine.rendering import tide

        a.text("ROUTINE   /   " + args.scene.upper(), 48, 56, 22, TEAL, True)
        for row, z in enumerate((24, 50, 90, 160)):
            y = 145 + row * (a.H - 182) / 4
            a.text(f"{z} px", 30, y, 14, MUTED)
            for i, k in enumerate(
                (
                    "daily",
                    "eat",
                    "sleep",
                    "exercise",
                    "plan",
                    "imagination",
                    "broken",
                    "anger",
                    "anger",
                )
            ):
                x = 122 + i * (a.W - 200) / 8
                if not row:
                    a.text(
                        LABEL[k] if i != 8 else "强化", x, 100, 14, INK, True, "center"
                    )
                pg.draw.rect(
                    a.screen,
                    a.theme["major"],
                    (x - z * 0.32, y - z * 0.32, z * 0.64, z * 0.64),
                    1,
                )
                r = tide.radius(z, k == "anger")
                a.icon(k, (x, y), r, True)
                if i == 8:
                    pg.draw.circle(a.screen, a.theme["danger"], (x, y), r * 1.2, 2)
        return
    if args.scene == "gallery":
        a.text("ROUTINE    /    02      形态研究", 58, 62, 27, INK, True)
        a.text(
            "SYNTHETIC     /     ACTIVE    ·    DAMAGED    ·    SELECTED    ·    IDLE",
            a.W - 60,
            62,
            14,
            MUTED,
            True,
            "midright",
        )
        for i, k in enumerate(
            [
                "daily",
                "eat",
                "sleep",
                "exercise",
                "plan",
                "imagination",
                "anger",
                "broken",
            ]
        ):
            x = (i + 0.5) * a.W / 8
            a.text(LABEL[k], x, 152, 19, TEAL, True, "center")
            for j in range(4):
                y = 215 + j * (a.H - 260) / 4
                r = 36 - j * 4
                a.icon(k, (x, y), r, j == 0)
                if j == 1:
                    a.bar(x - r, y - r - 12, 2 * r, 0.48, "#C64433")
                if j == 2:
                    pg.draw.circle(
                        a.screen, "#C64433" if k == "anger" else TEAL, (x, y), r + 7, 2
                    )
                if j == 3:
                    a.text(k, x, y + 52, 14, MUTED, False, "center")
        return
    if args.scene == "overload":
        a.effects = [PresentationEvent(1, 1, "overload", t - t % 0.6)]
    if args.scene == "combat" and fixture:
        e = w.enemies[11]
        a.effects = [
            PresentationEvent(1, 1, "hit", t - t % 0.6, 4, e.id, w.nodes[4].pos, e.pos),
            PresentationEvent(
                1, 2, "strike", t - (t + 0.3) % 0.6, e.id, 4, e.pos, w.nodes[4].pos
            ),
            PresentationEvent(
                1,
                3,
                "broken" if int(t) % 2 == 0 else "repaired",
                t - t % 0.6,
                90,
                0,
                (-3, -2),
            ),
        ]
    if args.scene == "interaction":
        a.cursor, events = w.stream.read(a.cursor)
        a.effects = [
            ev
            for ev in (a.effects + events)[-100:]
            if 0 <= w.time - ev.world_time_s < 0.6
        ]
    a.visual_time = t
    if dense032:
        scene = capture(w)
        scene = scene._replace(
            edges=scene.edges
            + tuple(
                (j, i, m, False, 5)
                for i, j, m, _, _ in scene.edges[: 200 - len(scene.edges)]
            )
        )
        a.board(scene)
    else:
        a.board(fixture._replace(time=t) if fixture else None)
    a.hud()
    if a.modal:
        a.dialog()
    a.text("ART LAB   /   " + args.scene.upper(), 18, 94, 13, TEAL, True)


def save():
    out = args.out or Path("reports/v02/r3") / (args.scene + ".png")
    out.parent.mkdir(exist_ok=True, parents=True)
    pg.image.save(a.screen, str(out))
    out.with_suffix(".json").write_text(
        json.dumps(
            dict(
                scene="dense_v032" if dense032 else args.scene,
                fixture=True,
                seed=123,
                version=2,
                config=fingerprint(w.c),
                font="Microsoft YaHei",
                pygame=pg.version.ver,
                theme_hash=hashlib.sha256(
                    json.dumps(a.theme, sort_keys=True).encode()
                ).hexdigest(),
                time=t,
                scale=a.scale,
                size=a.screen.get_size(),
                theme=a.theme,
                low=a.low,
            ),
            indent=2,
        )
    )


t = args.time
paused = False
folder = args.out.parent if args.out else Path("reports/v02/r3")
folder.mkdir(exist_ok=True, parents=True)
if args.matrix:
    original = (a.screen.get_size(), a.scale)
    for size in ((1000, 680), (1280, 800), (1920, 1080)):
        a.screen = pg.display.set_mode(size)
        a.layout()
        for a.scale in (12, 40, 80, 160):
            for phase in range(4):
                pg.event.pump()
                render(
                    phase * a.theme["period"] / 4
                    if args.scene == "tidal"
                    else phase * 0.15
                )
                path = folder / "matrix" / args.scene
                path.mkdir(exist_ok=True, parents=True)
                pg.image.save(a.screen, str(path / f"{size[0]}-{a.scale}-{phase}.png"))
    a.scale = original[1]
    a.screen = pg.display.set_mode(original[0])
    a.layout()
if args.bench:
    import copy

    sim = copy.deepcopy(w)
    if args.live:
        a.w = sim
    samples = []
    if args.device:
        a.audio.mix["master"] = 0.0
    a.audio.backend = Mixer(a.audio.mix)
    clk = pg.time.Clock()
    for i in range(720):
        interval = clk.tick(60)
        pg.event.pump()
        start = time.perf_counter()
        if i % 6 == 0:
            sim.step()
        simulation = time.perf_counter()
        w.tick = (t + i / 60) / w.c.simulation.dt
        source = sim if args.live else w
        scene = capture(source)
        if len(scene.edges) < 200:
            # Extra synthetic reverse lanes stress the line renderer only.
            scene = scene._replace(
                edges=scene.edges
                + tuple(
                    (j, k, v, False, 5)
                    for k, j, v, _, _ in scene.edges[: 200 - len(scene.edges)]
                )
            )
        obs = observe(source)
        mid = time.perf_counter()
        a.screen.fill(PAPER)
        a.board(scene)
        board = time.perf_counter()
        a.buttons = []
        a.hud()
        end = time.perf_counter()
        batch = [
            PresentationEvent(
                1,
                j,
                "hit" if j % 2 else "strike",
                source.time,
                j % 94 + 7,
                j % 100 + 101,
                source.nodes[j % 94 + 7].pos,
                source.enemies[j % 100 + 101].pos,
            )
            for j in range(i * 200 // 60, (i + 1) * 200 // 60)
        ]
        a.effects = [
            event
            for event in (a.effects + batch)[-a.theme["effects"] :]
            if source.time - event.world_time_s < 0.6
        ]
        a.audio.update(1 / 60, obs, batch)
        audio = time.perf_counter()
        pg.display.flip()
        flip = time.perf_counter()
        if i >= 120:
            samples.append(
                (
                    simulation - start,
                    mid - simulation,
                    board - mid,
                    end - board,
                    end - mid,
                    audio - end,
                    flip - audio,
                    flip - start,
                    interval / 1000,
                )
            )
    report = {
        k: round(1000 * sorted(v)[569], 4)
        for k, v in zip(
            (
                "simulation",
                "snapshot",
                "battlefield",
                "hud",
                "render",
                "mixer",
                "flip",
                "total",
                "interval",
            ),
            zip(*samples),
        )
    }
    report.update(
        voices_dropped=a.audio.backend.dropped,
        pcm=a.audio.backend.pcm_bytes,
        cache=shapes.cache_bytes,
        over_budget=sum(v[-2] > 0.0167 for v in samples),
        events_per_second=200,
        edges=len(scene.edges),
        nodes=len(scene.nodes),
        enemies=len(scene.enemies),
        display=pg.display.get_driver(),
        size=a.screen.get_size(),
    )
    print(report)
    a.w = w
    a.effects = []
    (
        folder
        / (
            "bench-device.json"
            if args.device
            else "bench-live.json" if args.live else "bench-static.json"
        )
    ).write_text(json.dumps(report, indent=2))
render(t)
if args.headless:
    save()
else:
    while True:
        dt = a.clock.tick(60) / 1000
        for ev in pg.event.get():
            if ev.type == pg.QUIT:
                sys.exit()
            if args.scene == "interaction":
                a.mouse = pg.mouse.get_pos()
                if ev.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEMOTION):
                    a.event(ev)
                    if not a.s:
                        sys.exit()
                    w = a.w
            if ev.type == pg.MOUSEWHEEL:
                a.scale = max(12, min(160, a.scale * 1.12**ev.y))
            if ev.type != pg.KEYDOWN:
                continue
            if ev.key == pg.K_SPACE:
                paused = not paused
            if ev.key == pg.K_s:
                save()
            if ev.key == pg.K_r:
                t = 0
            if ev.key == pg.K_f:
                a.low = not a.low
            if ev.key in (pg.K_LEFT, pg.K_RIGHT):
                paused = True
                t = max(0, t + (0.1 if ev.key == pg.K_RIGHT else -0.1))
        if not paused and not a.s.paused:
            t += dt
        render(t)
        pg.display.flip()
