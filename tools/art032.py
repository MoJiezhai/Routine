"""Production UI captures with isolated profiles and explicit synthetic scenes."""

import os, sys, tempfile, json, hashlib, time
from pathlib import Path
from math import ceil
from routine.app import App, pg
from routine.view import LABEL, TEAL, MUTED, WHITE, HAIR, INK, PAPER, RED
from routine.rendering import shapes
from routine.content import ACTIONS, EMOTIONS, GEAR, FIRST, HASH, LEVELS, T
from routine.preferences import Preferences
from routine.config import fingerprint
from routine.session import digest
from routine.storage import Store

SCENES = "action_gallery emotion_gallery accessory_gallery icon_size_test chapter_ui codex_ui build_ui inspector_ui equipment_ui settings_ui dense_v032".split()
ROOT = Path("reports/v032")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def manifest():
    root = Path("assets/art")
    root.mkdir(parents=True, exist_ok=True)
    items = []
    for k, f in shapes.atlas.registry.items():
        source = "routine/rendering/" + (
            "atlas.py" if k in shapes.atlas.colors or k in GEAR else "shapes.py"
        )
        for hidden in (False, True):
            img = shapes.glyph(k, 125, hidden)
            items.append(
                dict(
                    key=k,
                    family=f,
                    variant="silhouette" if hidden else "normal",
                    source=source,
                    source_hash=sha(Path(source).read_bytes()),
                    rgba256=sha(pg.image.tobytes(img, "RGBA")),
                )
            )
    (root / "manifest.json").write_text(
        json.dumps(
            dict(version="0.3.2-R2", license="CREDITS.txt", assets=items), indent=2
        )
    )
    (root / "CREDITS.txt").write_text(
        "ROUTINE 0.3.2 | Original procedural artwork for ROUTINE. All rights reserved. No third-party emoji, illustrations or embedded fonts. Uses Windows system fonts at runtime.\n"
    )


def gallery(a, name):
    keys = {
        "action_gallery": ACTIONS + ("daily", "imagination", "broken"),
        "emotion_gallery": EMOTIONS,
        "accessory_gallery": GEAR,
        "icon_size_test": EMOTIONS,
    }[name]
    a.screen.fill(PAPER)
    a.text("ROUTINE     /     心智工程主义    02", 36, 32, 15, TEAL, True)
    a.text(
        dict(
            action_gallery="行为模块与枢纽",
            emotion_gallery="情绪面孔",
            accessory_gallery="日常物件",
            icon_size_test="表情尺度     /     12    16    24    32    48 px",
        )[name],
        36,
        72,
        24,
        INK,
        True,
    )
    cols = 3 if name == "icon_size_test" else 4 if keys == GEAR else 6
    dx = (a.W - 64) // cols
    dy = (a.H - 120) // ceil(len(keys) / cols)
    for i, k in enumerate(keys):
        x = 32 + dx * (i % cols)
        y = 104 + dy * (i // cols)
        a.box((x, y, dx - 10, dy - 10), WHITE, 10, HAIR)
        if name == "icon_size_test":
            a.text(LABEL[k], x + 12, y + dy // 2, 14, MUTED)
            for j, r in enumerate((6, 8, 12, 16, 24)):
                a.icon(k, (x + 86 + j * (dx - 128) // 4, y + dy // 2 - 4), r)
        else:
            cx = x + dx // 2 - 5
            cy = y + dy // 2 - 25
            a.icon(k, (cx, cy), min(dx // 3, dy // 3 - 8))
            a.text(LABEL[k], cx, y + dy - 37, 16, INK, True, "center")


def save(a, path, name, fixture=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    pg.image.save(a.screen, str(path))
    meta = dict(
        scene=name,
        fixture=fixture,
        version="0.3.2-R2",
        size=a.screen.get_size(),
        font="Microsoft YaHei",
        theme=sha(json.dumps(a.theme, sort_keys=True).encode()),
        config=fingerprint(a.cfg),
        content=HASH,
        seed=123,
        sha256=sha(path.read_bytes()),
    )
    if a.s:
        meta.update(
            time=a.w.time,
            visual_time=a.visual_time,
            scale=a.scale,
            camera=list(a.camera),
            mode=a.w.mode,
            digest=digest(a.w),
        )
    path.with_suffix(".json").write_text(json.dumps(meta, indent=2))


def click(a, key):
    a.event(
        pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=dict(a.buttons)[key].center)
    )
    a.frame(0)


def setup(a):
    a.start(FIRST, 123)
    a.s.pause(True)
    for i, (k, pos) in enumerate(
        zip(("eat", "meditate", "exercise"), ((-1, 0), (0, 1), (1, 0))), 2
    ):
        assert a.do("place", k, pos)
        assert a.do("insert", i - 1, i)
    a.selected = 2
    a.frame(0)


def live(a, folder):
    def shot(name):
        save(a, folder / (name + ".png"), name, False)

    a.frame(0)
    shot("menu")
    click(a, "chapters")
    shot("chapter")
    click(a, FIRST)
    click(a, "pause")
    for i, (k, pos) in enumerate(
        zip(("eat", "meditate", "exercise"), ((-1, 0), (0, 1), (1, 0))), 2
    ):
        if k == "meditate":
            click(a, "build")
            shot("library")
            click(a, "pick/meditate")
        else:
            click(a, k)
        a.press(a.xy(pos))
        a.frame(0)
        a.press(a.xy(a.w.nodes[i - 1].pos))
        a.release(a.xy(pos))
        a.frame(0)
        assert a.w.nodes[i].owner == 1
        if i == 2:
            click(a, "equipment")
            shot("equipment")
            click(a, "gear/ordinary_plate")
            shot("equipped")
    click(a, "detail")
    shot("detail")
    click(a, "pause")
    for i in range(900):
        a.s.update(0.1)
        if i % 10 == 0:
            a.frame(0)
        if i == 249:
            a.frame(0)
            shot("anxiety")
        if a.w.boss_id in a.w.enemies:
            a.frame(0)
            shot("boss")
            break
    else:
        raise RuntimeError("Boss not reached")
    for i in range(25):
        a.frame(0.1)
    shot("combat")
    click(a, "catalog")
    click(a, "tab/1")
    shot("discovery")


def export(a, name=None, out=None):
    with tempfile.TemporaryDirectory() as temp:
        a.store = Store(Path(temp))
        a.prefs = Preferences(Path(temp))
        folder = ROOT / str(a.W)
        if name == "live":
            return live(a, ROOT / "game" / str(a.W))

        def shot(scene):
            if not name or scene == name:
                save(a, out or folder / (scene + ".png"), scene)

        for scene in SCENES[:4]:
            gallery(a, scene)
            shot(scene)
        a.action("chapters")
        a.frame(0)
        shot("chapter_ui")
        a.chapters = (("tutorial",), (FIRST, FIRST, FIRST))
        a.level = 1
        a.frame(0)
        shot("chapter_pages")
        a.action("catalog")
        a.action("tab/1")
        a.frame(0)
        shot("codex_ui")
        a.store.profile["seen"] = ["anxiety"]
        a.frame(0)
        shot("codex_partial")
        a.store.profile["seen"] = list(EMOTIONS)
        a.store.profile["unlocked"] = list(ACTIONS + GEAR)
        a.card = 2
        a.frame(0)
        shot("codex_full")
        a.action("settings")
        a.frame(0)
        shot("settings_default")
        a.action("assign/meditate")
        a.frame(0)
        shot("settings_ui")
        a.action("assign/sleep")
        a.frame(0)
        shot("settings_swap")
        a.action("reset")
        a.frame(0)
        shot("settings_reset")
        a.prefs.path.write_text("{")
        a.prefs = Preferences(Path(temp))
        a.frame(0)
        shot("settings_corrupt")
        a.prefs.save(mode="detail")
        a.prefs.save(mode="compact")
        setup(a)
        a.action("build")
        for i in range(4):
            a.action("group/" + str(i))
            a.frame(0)
            shot("build_ui" if not i else "build_" + str(i))
        a.action("dismiss")
        a.frame(0)
        shot("inspector_compact")
        a.action("detail")
        a.frame(0)
        shot("inspector_ui")
        a.action("equipment")
        a.frame(0)
        shot("equipment_ui")
        a.action("gear/ordinary_plate")
        a.action("equipment")
        a.frame(0)
        shot("equipment_cooldown")
        a.action("dismiss")
        a.w.energy = 0
        a.w.data[2]["cool"] = 0
        a.action("equipment")
        a.frame(0)
        shot("equipment_poor")
        a.action("dismiss")
        a.w.nodes[2].eff = 1.28
        a.w.nodes[2].hp = 20
        a.frame(0)
        shot("damaged")
        a.scroll = 4
        a.frame(0)
        shot("scroll")
        a.start("lab03", 123)
        w = a.w
        a.store = None
        for i, k in enumerate(ACTIONS):
            n = w.create(k, (i % 7 - 3, i // 7 * 4 - 2))
            if i % 2:
                n.hp *= 0.56
            if i % 3 == 0:
                w.nodes[1].chain.append(n.id)
                n.owner = 1
            w.data[n.id]["gear"] = "phone"
        from routine.encounters import spawn

        for j, k in enumerate(("anger", "anxiety", "anxiety", "self_rejection")):
            e = spawn(w, k, 0, (j * 2 - 3, 1), int(j == 2))
            if j == 0:
                e.until = 5
        a.selected = 2
        w.refresh()
        a.frame(0)
        shot("states")
        a.action("equipment")
        a.frame(0)
        shot("equipment_dynamic")
        a.start("routine", 123)
        a.s.pause(True)
        a.prefs.replace(0, "study", ACTIONS)
        a.frame(0)
        shot("unavailable")
        for i in range(4):
            a.start("tutorial", 123)
            a.s.pause(True)
            a.do("place", "eat", (-1, 0))
            a.do("insert", 1, 2)
            a.visual_time = i * a.theme["period"] / 4
            a.frame(0)
            shot("phase_" + str(i))


def all_scenes():
    manifest()
    for size in ((1000, 680), (1280, 800), (1920, 1080)):
        for name in (None, "live"):
            a = App(hidden=True)
            a.screen = pg.display.set_mode(size, pg.HIDDEN)
            a.layout()
            export(a, name)
            if a.s:
                a.s.close()
                a.audio.backend.stop()
    pg.quit()


def r2(args):
    from routine import rewards

    sizes = (
        ((1000, 680), (1280, 800), (1920, 1080))
        if args.scene == "r2"
        else [tuple(map(int, args.size.split("x")))]
    )
    for size in sizes:
        with tempfile.TemporaryDirectory() as temp:
            a = App(hidden=True)
            a.screen = pg.display.set_mode(size, pg.HIDDEN)
            a.layout()
            a.store = Store(Path(temp))
            a.prefs = Preferences(Path(temp))
            folder = ROOT / "R2" / str(a.W)

            def shot(name, fixture=False):
                if args.scene in ("r2", name):
                    save(a, args.out or folder / (name + ".png"), name, fixture)

            if args.scene == "r2":
                a.frame(0)
                click(a, "chapters")
                a.start(FIRST, 123)
                a.frame(0)
                click(a, "pause")
                for i, (k, pos) in enumerate(
                    zip(("eat", "meditate", "exercise"), ((-1, 0), (0, 1), (1, 0))), 2
                ):
                    if k == "meditate":
                        click(a, "build")
                        click(a, "pick/meditate")
                    else:
                        click(a, k)
                    a.press(a.xy(pos))
                    a.frame(0)
                    a.press(a.xy(a.w.nodes[i - 1].pos))
                    a.release(a.xy(pos))
                    a.frame(0)
                    if i == 2:
                        click(a, "equipment")
                        shot("plate")
                        click(a, "gear/ordinary_plate")
                click(a, "pause")
                for i in range(1000):
                    a.frame(0.1)
                    if i == 299:
                        shot("time_unlock")
                    if a.w.ended is not None:
                        break
                a.frame(0)
                assert a.w.victory and "ordinary_plate" in a.unlocks, (
                    a.w.phase,
                    a.w.tick,
                    a.unlocks,
                    a.store.profile,
                )
                shot("victory")
                while a.unlocks:
                    click(a, "continue")
                    if a.unlocks:
                        shot("victory_next")
                click(a, "no")
                a.start("routine", 123)
                a.frame(0)
                for i in range(300):
                    a.s.update(0.1)
                a.frame(0)
                assert a.w.offer
                a.reward_start -= 200
                a.frame(0)
                shot("offer")
                click(a, "slots")
                click(a, "save/1")
                before = a.w.offer
                click(a, "load/1")
                assert before == a.w.offer
                click(a, "award/" + before[0])
                assert not a.w.offer
            else:
                a.start("routine", 123)
            a.low = True
            if args.scene == "r2":
                a.start("lab03", 123)
                a.do("place", "eat", (-1, 0))
                a.do("insert", 1, 2)
                a.selected = 2
                a.action("equipment")
                a.frame(0)
                shot("pre_equip", True)
                click(a, "gear/ordinary_plate")
                from routine.encounters import spawn

                spawn(a.w, "sadness", 0, (0, 1))
                a.w.refresh()
                a.action("detail")
                a.frame(0)
                a.scroll = 8
                a.frame(0)
                shot("sadness", True)
            for j in (1, 2, 3):
                keys = ("meditate", "ordinary_plate", "mirror")[:j]
                a.frame(0)
                rewards.draw(a, keys)
                shot("unlock_reveal_ui" if j == 3 else "unlock_" + str(j), True)
                a.frame(0)
                a.reward_focus = j - 1
                rewards.draw(a, ("read", "calendar", "rest")[:j], True)
                shot("endless_offer_ui" if j == 3 else "offer_" + str(j), True)
            a.s.close()
            a.audio.backend.stop()
    pg.quit()
