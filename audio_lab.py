"""Synthetic score preview and offline export."""

import argparse, json, wave, hashlib
from array import array
from pathlib import Path
from dataclasses import asdict
from types import SimpleNamespace
from routine.audio import Engine, Intent, Note
from routine.audio.backend import BANK, Silent, BUSES, duck, headroom, choose_voice
from routine.audio.score import manifest


class Offline(Silent):
    def __init__(self):
        self.notes = []
        self.fade_at = None
        self.c = None
        self.bank = {}
        self.slots = {}
        self.ends = []
        self.stolen = 0

    def fade(self, now):
        self.fade_at = now
        # Stop wins over ordinary notes scheduled at the exact same PCM sample.
        boundary = round(now * 48000)
        keep = [
            i for i, (n, _) in enumerate(self.notes) if round(n.at * 48000) < boundary
        ]
        self.notes = [self.notes[i] for i in keep]
        self.ends = [self.ends[i] for i in keep]
        self.slots.clear()

    def play(self, n, gain):
        if n.key not in self.bank:
            with wave.open(str(BANK / (n.key + ".wav"))) as f:
                self.bank[n.key] = array("h", f.readframes(f.getnframes()))
        self.slots = {i: j for i, j in self.slots.items() if self.ends[j] > n.at}
        slot = choose_voice({i: self.notes[j][0] for i, j in self.slots.items()}, n)
        if slot is None:
            self.dropped += 1
            return
        if slot in self.slots:
            self.ends[self.slots[slot]] = n.at
            self.stolen += 1
        self.slots[slot] = len(self.notes)
        self.ends.append(n.at + len(self.bank[n.key]) / 48000)
        self.notes.append((n, gain))

    def save(self, path, duration):
        count = round(duration * 48000)
        pcm = array("i", [0]) * (count * 2)
        envelope = [1.0] * (count // 240 + 2)
        bounds = [0.0] * len(envelope)
        for (n, g), end in zip(self.notes, self.ends):
            peak = g * manifest()[n.key]["peak"]
            for j in range(int(n.at * 200), min(len(envelope), int(end * 200) + 1)):
                bounds[j] += peak
                if n.bus in ("alert", "stinger"):
                    envelope[j] = 0
        trim = [headroom(v) for v in bounds]
        value = 1.0
        for j, flag in enumerate(envelope):
            value = duck(value, not flag, 0.005, self.c) if self.c else 1.0
            envelope[j] = value
        for (n, g), end in zip(self.notes, self.ends):
            start = round(n.at * 48000)
            left = g * min(1, 1 - n.pan)
            right = g * min(1, 1 + n.pan)
            for j, v in enumerate(
                self.bank[n.key][: max(0, min(count, round(end * 48000)) - start)],
                start,
            ):
                v *= trim[j // 240]
                if n.bus == "music":
                    v *= envelope[j // 240]
                if (
                    self.fade_at is not None
                    and n.at < self.fade_at
                    and j >= self.fade_at * 48000
                ):
                    if n.bus != "music":
                        break
                    v *= max(0, 1 - (j / 48000 - self.fade_at) / 0.32)
                i = 2 * j
                pcm[i] += round(v * left)
                pcm[i + 1] += round(v * right)
        peak = max(map(abs, pcm))
        if peak > 32767:
            raise ValueError("Clipping")
        with wave.open(str(path), "wb") as f:
            f.setparams((2, 2, 48000, 0, "NONE", "NONE"))
            f.writeframes(array("h", pcm).tobytes())
        return peak / 32768


scenes = "gallery rhythm harmony network stinger collapse dense transition".split()


def advance(e, scene, dt, bars):
    b = int((e.time + 1e-9) / (16 * e.step))
    plan = e.bar
    a = Intent(1, 3, 1, 1, 1, 5, 1, 0.48)
    cues = []
    if scene == "network" and plan % 8 in (0, 1, 2, 7):
        a = Intent() if plan % 8 == 0 else Intent(1, 2, 1)
    if scene == "rhythm":
        a = Intent(plan + 1, plan % 6 + 1, 2, 0, 2)
    if scene == "harmony":
        a = Intent(1, 2, 1, 1)
    if scene == "collapse":
        a = Intent(1, 3, 1, 0, 1, 0, 0, 1, b)
    if scene == "dense":
        start = int(e.time * 200)
        cues = [
            "hit" if i % 2 else "strike" for i in range(start, int((e.time + dt) * 200))
        ]
    if b != getattr(e, "lab_bar", -1):
        e.lab_bar = b
        if scene == "stinger":
            cues = ["place reject loop close broken rage".split()[b % 6]]
        if scene == "dense":
            cues.append("rage")
        if scene == "gallery":
            cues = [
                "place reject project hit strike repaired kill relief".split()[b % 8]
            ]
        if scene == "transition":
            # Synthetic focus loss and edits. Transport stays frozen until resume.
            e.update(
                0.12,
                a,
                [SimpleNamespace(kind="place"), SimpleNamespace(kind="close")],
                True,
            )
            e.update(0.53 if b % 2 else 0.02, a, paused=True)
        if scene == "collapse" and b > 0:
            cues.append("broken")
    if scene == "gallery":
        a = [
            Intent(1, 4),
            Intent(food=2),
            Intent(sleep=2),
            Intent(projection=12),
            Intent(exercise=2),
            Intent(pressure=1),
            Intent(open=1),
            Intent(),
        ][plan % 8]
    e.update(
        dt,
        a,
        [SimpleNamespace(kind=k) for k in cues],
        failed=scene == "collapse" and b >= bars - 1,
    )


def export(args):
    out = args.out or Path("reports/v02") / (args.scene + ".wav")
    out.parent.mkdir(exist_ok=True, parents=True)
    backend = Offline()
    e = Engine(args.seed, backend)
    backend.c = e.mix
    duration = args.bars * 16 * e.step
    if not 1 <= args.bars <= 128:
        raise ValueError("--bars must be between 1 and 128")
    for i in range(args.bars * 64):
        advance(e, args.scene, 0 if not i else e.step / 4, args.bars)
    peak = backend.save(out, duration)
    cfg = json.dumps([e.cfg, e.mix], sort_keys=True)
    meta = dict(
        scene=args.scene,
        synthetic=True,
        seed=e.seed,
        version=e.cfg["version"],
        config=hashlib.sha256(cfg.encode()).hexdigest(),
        format="PCM16 stereo 48000",
        peak=peak,
        dropped=backend.dropped,
        stolen=backend.stolen,
        events=e.last,
        counts=e.event_counts,
        manifest=hashlib.sha256((BANK / "manifest.json").read_bytes()).hexdigest(),
        skipped=e.skipped,
        late=e.late,
        intents=[asdict(a) for a in list(e.intents)[: args.bars]],
    )
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2))
    out.with_suffix(".notes.json").write_text(
        json.dumps(
            [
                asdict(n)
                | dict(
                    sample=round(n.at * 48000),
                    gate_ticks=manifest()[n.key]["gate_ticks"],
                    samples=manifest()[n.key]["samples"],
                    level=g,
                )
                for n, g in backend.notes
            ],
            indent=2,
        )
    )
    print(out, peak, len(backend.notes))


def preview(args):
    import pygame as pg

    pg.display.init()
    pg.font.init()
    from routine.rendering import PALETTE as colors

    screen = pg.display.set_mode((980, 520))
    clock = pg.time.Clock()
    font = pg.font.Font(None, 25)
    e = Engine(args.seed)
    paused = False
    roles = "pulse pluck pad glass tick pressure click".split()
    while True:
        dt = clock.tick(60) / 1000
        for ev in pg.event.get():
            if ev.type == pg.QUIT:
                return
            if ev.type == pg.WINDOWFOCUSLOST:
                paused = True
            if ev.type != pg.KEYDOWN:
                continue
            if ev.key == pg.K_0:
                e.exclude.clear()
            if ev.key == pg.K_TAB:
                index = getattr(e, "audition_index", 0)
                e.play(Note(e.time, list(e.fx.values())[index % len(e.fx)], "ui"))
                e.audition_index = index + 1
            if pg.K_F1 <= ev.key <= pg.K_F7:
                key = (
                    "pulse-62",
                    "pluck-69",
                    "pad-50",
                    "glass-74",
                    "tick-0",
                    "pressure-38",
                    "fxplace-69",
                )[ev.key - pg.K_F1]
                e.play(Note(e.time, key, "ui"))
            if ev.key == pg.K_SPACE:
                paused = not paused
            if ev.key == pg.K_s:
                export(args)
            if ev.key == pg.K_RIGHT:
                args.scene = scenes[(scenes.index(args.scene) + 1) % len(scenes)]
            if ev.key in (pg.K_r, pg.K_RIGHT):
                e.backend.stop()
                e = Engine(args.seed)
            if pg.K_1 <= ev.key <= pg.K_7:
                k = roles[ev.key - pg.K_1]
                if ev.mod & pg.KMOD_SHIFT:
                    e.exclude = set(roles) - {k}
                else:
                    e.exclude.symmetric_difference_update({k})
        if args.scene == "collapse" and e.failed and e.time >= args.bars * 16 * e.step:
            e.backend.stop()
            e = Engine(args.seed)
        if paused:
            e.backend.pause(True)
        else:
            advance(e, args.scene, dt, args.bars)
        screen.fill(colors["background"])

        def label(t, x, y):
            screen.blit(font.render(t, True, colors["ink"]), (x, y))

        label(
            f"SYNTHETIC    /    {args.scene}    seed {e.seed}    bar {e.bar}    beat {int(e.time/e.step/4)%4+1}    late {e.late}    voices {len(getattr(e.backend,'voices',{}))}",
            32,
            30,
        )
        if e.intents:
            intent = e.intents[-1]
            label(
                f"loop {intent.hub}    length {intent.length}    pressure {intent.pressure:.2f}    drop {e.backend.dropped}    skip {e.skipped}",
                32,
                57,
            )
        for i, k in enumerate(roles):
            label(f"{i+1}   {k}" + ("  x" if k in e.exclude else ""), 32, 95 + i * 54)
            pg.draw.line(
                screen, colors["grid"], (160, 112 + i * 54), (940, 112 + i * 54)
            )
        for n in e.history:
            x = 920 - (e.time - n.at) * 98
            if x < 160:
                continue
            k, p = n.key.split("-")
            i = roles.index("click" if k.startswith("fx") else k.removesuffix("short"))
            pg.draw.rect(
                screen,
                [
                    colors["accent"],
                    colors["flow"],
                    colors["sleep"],
                    colors["projection"],
                    colors["exercise"],
                    colors["danger"],
                    colors["muted"],
                ][i],
                (x, 112 + i * 54 - int(p) % 24, 22, 10),
                0,
                3,
            )
        label("   ".join(n.key for n in list(e.history)[-7:]), 32, 480)
        pg.display.flip()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--scene", choices=scenes, default="network")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--bars", type=int, default=8)
    p.add_argument("--out", type=Path)
    p.add_argument("--headless", action="store_true")
    a = p.parse_args()
    if a.headless:
        export(a)
    else:
        preview(a)
