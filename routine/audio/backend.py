import pygame as pg
import json, hashlib
from functools import lru_cache
from ..config import ROOT


def choose_voice(voices, n):
    """Allocate within the requested bus. Each occupied slot carries its original note."""
    slots = BUSES[n.bus]
    occupied = [i for i in slots if i in voices]
    if n.bus == "gameplay" and sum(voices[i].key == n.key for i in occupied) >= 4:
        return None
    if len(occupied) < len(slots):
        return next(i for i in slots if i not in voices)
    victim = min(occupied, key=lambda i: (voices[i].priority, voices[i].at, i))
    if voices[victim].priority < n.priority:
        return victim
    return None


def headroom(peak_sum):
    # Conservative bound on simultaneous channel peaks, including both stereo sides.
    return min(1.0, 0.86 / max(0.00001, peak_sum))


def duck(value, alert, dt, c):
    target = 10 ** (c["duck_db"] / 20) if alert else 1
    return value + (target - value) * min(1, dt / c["attack" if alert else "release"])


@lru_cache(1)
def samples(limit):
    data = json.loads((BANK / "manifest.json").read_text())
    if not data or len(data) > 256:
        raise ValueError("audio manifest size")
    size = sum(m["samples"] * 4 for m in data.values())
    if size > limit:
        raise ValueError("audio.cache_bytes")
    bank = {}
    for key, m in data.items():
        path = BANK / (key + ".wav")
        if (
            m["generator"] != "routine-synth-2.1"
            or hashlib.sha256(path.read_bytes()).hexdigest() != m["sha256"]
        ):
            raise ValueError(key)
        if not 0 < m["peak"] < 1 or m["samples"] <= 0:
            raise ValueError("Invalid audio level or duration " + key)
        bank[key] = pg.mixer.Sound(str(path))
        if abs(bank[key].get_length() * 48000 - m["samples"]) > 1:
            raise ValueError("Sample length " + key)
    return bank, size, {k: m["peak"] for k, m in data.items()}


BANK = ROOT / "assets/audio"
BUSES = dict(
    music=range(12),
    stinger=range(12, 16),
    alert=range(16, 18),
    gameplay=range(18, 28),
    ui=range(28, 32),
)


class Silent:
    dropped = 0

    def play(self, n, gain):
        pass

    def fade(self, now):
        self.stop()

    def stop(self):
        pass

    def pause(self, state):
        pass

    def mix(self, dt):
        pass


class Mixer(Silent):
    def __init__(self, c):
        try:
            if not pg.mixer.get_init():
                pg.mixer.init(c["rate"], -16, 2, c["buffer"], allowedchanges=0)
            if pg.mixer.get_init() != (48000, -16, 2):
                raise RuntimeError("Unexpected mixer format")
            pg.mixer.set_num_channels(32)
            self.channels = [pg.mixer.Channel(i) for i in range(32)]
            self.c = c
            self.bank, self.pcm_bytes, self.peaks = samples(c["cache_bytes"])
        except pg.error as err:
            raise RuntimeError(str(err)) from err
        self.paused = False
        self.duck = 1
        self.voices = {}
        self.fading = False
        self.stolen = 0
        self.trim = 1.0

    def stop(self):
        for ch in self.channels:
            ch.stop()
        self.voices.clear()

    def fade(self, now):
        self.fading = True
        for i, ch in enumerate(self.channels):
            if i < 12:
                ch.fadeout(320)
            else:
                ch.stop()

    def pause(self, state):
        if self.paused == state:
            return
        self.paused = state
        for ch in self.channels[:28]:
            if state:
                ch.pause()
            else:
                ch.unpause()

    def volume(self, i, n, g):
        gain = g * self.trim * (self.duck if n.bus == "music" else 1)
        self.channels[i].set_volume(gain * min(1, 1 - n.pan), gain * min(1, 1 + n.pan))

    def play(self, n, gain):
        busy = {
            i: self.voices[i][0]
            for i in BUSES[n.bus]
            if i in self.voices and self.channels[i].get_busy()
        }
        i = choose_voice(busy, n)
        if i is None or n.key not in self.bank:
            self.dropped += 1
            return
        if i in busy:
            self.stolen += 1
        self.voices[i] = (n, gain)
        # Set conservative gain before starting a new sound, then refresh SDL volume.
        total = sum(self.peaks[v.key] * level for v, level in self.voices.values())
        trim = headroom(total)
        if trim < self.trim:
            self.trim = trim
            for j, (voice, level) in self.voices.items():
                self.volume(j, voice, level)
        self.volume(i, n, gain)
        self.channels[i].play(self.bank[n.key])
        self.volume(i, n, gain)

    def mix(self, dt):
        alert = any(ch.get_busy() for ch in self.channels[12:18])
        self.duck = duck(self.duck, alert, dt, self.c)
        for i, (n, g) in list(self.voices.items()):
            if not self.channels[i].get_busy():
                del self.voices[i]
            else:
                self.voices[i] = (n, self.c["master"] * self.c[n.bus] * n.gain)
        self.trim = headroom(
            sum(self.peaks[n.key] * g for n, g in self.voices.values())
        )
        for i, (n, g) in self.voices.items():
            if not (self.fading and i < 12):
                self.volume(i, n, g)
