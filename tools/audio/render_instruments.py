"""Render an original finite PCM sample bank, Python standard library only."""

from pathlib import Path
import hashlib, json, random, wave
from array import array
from math import sin, tau, exp

root = Path(__file__).resolve().parents[2] / "assets/audio"
root.mkdir(exist_ok=True, parents=True)
rate = 48000
bank = {}
voices = [
    ("pulse", 1, 0.03, 5, 0.2, [62, 64, 65, 69]),
    ("pluck", 2, 0.009, 6, 0.25, [60, 62, 64, 65, 67, 69, 71, 72, 74]),
    ("pad", 14, 0.55, 0.16, 0.85, [50, 43, 48, 45, 57, 55, 59, 52]),
    ("glass", 3, 0.018, 3, 0.5, [72, 74, 76, 77, 79, 81, 83]),
    ("tick", 1, 0.003, 39, 0.08, [0]),
    ("pressure", 4, 0.1, 1.6, 0.5, [38, 31, 36, 33]),
    ("click", 1, 0.002, 21, 0.045, [48, 55, 62, 69, 74, 81]),
]
for k, g, a, d, r, notes in voices[:4]:
    voices.append((k + "short", max(1, g // 2), a * 0.6, d * 1.65, r * 0.5, notes))
# Duration, MIDI center, attack, damping and signed pitch sweep.
effects = {
    "place": (0.18, 69, 0.002, 28, 0.12),
    "reject": (0.15, 48, 0.004, 13, -0.14),
    "insert": (0.25, 74, 0.007, 12, 0.19),
    "detach": (0.2, 62, 0.005, 13, -0.16),
    "project": (0.4, 81, 0.014, 8, 0.035),
    "hit": (0.1, 76, 0.002, 39, 0.18),
    "strike": (0.12, 43, 0.003, 24, -0.21),
    "broken": (0.6, 38, 0.004, 6, -0.19),
    "kill": (0.32, 55, 0.005, 14, -0.22),
    "rage": (0.5, 45, 0.035, 5, 0.15),
    "erode": (0.52, 36, 0.055, 4, -0.08),
    "overload": (0.3, 50, 0.008, 8, -0.18),
    "relief": (0.34, 67, 0.014, 9, 0.1),
    "repaired": (0.39, 79, 0.012, 7, 0.16),
    "failed": (0.5, 38, 0.02, 6, -0.17),
    "spawn": (0.24, 52, 0.012, 11, 0.14),
    "loop": (0.18, 74, 0.005, 21, 0.04),
    "close": (0.2, 81, 0.004, 18, 0.06),
    "ui": (0.09, 62, 0.002, 38, 0.03),
}
for k, (length, note, attack, decay, glide) in effects.items():
    voices.append(("fx" + k, 0, attack, decay, length, [note]))
for kind, gate, attack, decay, release, notes in voices:
    for note in notes:
        key = f"{kind}-{note}"
        rng = random.Random(note)
        omega = tau * 440 * 2 ** ((note - 69) / 12)
        end = 10000 * gate
        tail = round(release * rate)
        data = array("h")
        noise = 0
        for i in range(end + tail):
            t = i / rate
            x = t * omega
            env = (
                min(1, t / attack)
                * exp(-decay * t)
                * min(1, (end + tail - i) / tail) ** 2
            )
            v = sin(x)
            if kind.startswith("fx"):
                name = kind[2:]
                glide = effects[name][-1]
                noise = 0.73 * noise + 0.27 * rng.uniform(-1, 1)
                # One shot effects use a release envelope, independent of the score gate.
                env = min(1, t / attack) * exp(-decay * t) * (1 - (t / release) ** 4)
                v = 0.78 * sin(
                    x - glide * omega * (1 - exp(-20 * t)) / 20
                ) + 0.18 * sin(2.02 * x)
                if name == "reject":
                    v = 0.5 * (v + sin(x * 1.05946))
                elif name in ("project", "repaired", "close"):
                    v += 0.24 * sin(2.012 * x) + 0.15 * sin(3.992 * x)
                elif name == "insert":
                    v += 0.36 * sin(x * 1.5) * min(1, t / 0.055)
                elif name in ("place", "ui", "hit", "strike"):
                    v += noise * exp(-t * 65)
                    if name == "hit":
                        v = 0.48 * v + 0.9 * noise
                elif name in ("broken", "kill"):
                    v = (0.58 * v + 0.96 * noise) * (
                        0.55 + 0.45 * sin(130 * t + 400 * t * t)
                    )
                elif name in ("rage", "erode", "overload"):
                    v = 0.64 * v + 0.35 * sin(x * 1.036) + 0.19 * sin(2 * x)
            elif kind == "tick":
                noise = 0.72 * noise + 0.28 * rng.uniform(-1, 1)
                v = 2 * noise
            elif kind.startswith("glass"):
                v += 0.34 * sin(2.018 * x) + 0.16 * sin(3.991 * x)
            elif kind.startswith("pad"):
                v = 0.6 * v + 0.4 * sin(x * 1.004) + 0.17 * sin(x * 2)
            elif kind == "pressure":
                v = 0.58 * v + 0.42 * sin(x + 10 * t) + 0.25 * sin(2 * x)
            elif kind.startswith("pluck"):
                v += 0.38 * sin(2 * x) + 0.2 * sin(3 * x) + 0.11 * sin(5 * x)
            else:
                v += 0.18 * sin(2 * x)
            data.append(round(3900 * env * v))
        path = root / (key + ".wav")
        with wave.open(str(path), "wb") as f:
            f.setparams((1, 2, rate, 0, "NONE", "NONE"))
            f.writeframes(data.tobytes())
        bank[key] = dict(
            instrument=kind,
            pitch=note,
            gate_ticks=gate * 120,
            release_samples=tail,
            samples=len(data),
            peak=max(map(abs, data)) / 32768,
            format="mono PCM16 48000",
            generator="routine-synth-2.1",
            seed=note,
            license="CC0-1.0",
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        )
(root / "manifest.json").write_text(json.dumps(bank, indent=2))
