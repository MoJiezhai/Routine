import json, hashlib
import pytest
from routine.audio import Engine, Intent, compose, observe, rhythm
from routine.audio.backend import Silent, Mixer, BANK
from routine.world import World
from routine.session import digest
from routine.rendering.connections import flow_points, trim_edge


def test_music():
    e = Engine(1, Silent())
    bank = json.loads((BANK / "manifest.json").read_text())
    for k, m in bank.items():
        assert (
            hashlib.sha256((BANK / (k + ".wav")).read_bytes()).hexdigest()
            == m["sha256"]
        )
    for i in range(16):
        a = Intent(2, 8, 8, 2, 4, 100, 1, 1, 0)
        notes = compose(e.cfg, 1, i, a)
        assert notes == compose(e.cfg, 1, i, a)
        assert len(notes) <= 24
        assert all(n.key in bank and 0 <= n.gain <= 1 for n in notes)
        assert len(set(rhythm(i, 4))) == i
    assert round(e.step * 48000) == 10000


def test_pause_and_failure():
    w = World()
    e = Engine(123, Silent())
    w.command("place", "imagination", (2, 0))
    w.command("close", 2, 2)
    before = digest(w)
    e.frame(w, 0.1, True)
    assert e.pending and not e.time
    e.frame(w, 0.02, False)
    assert e.pending is None and any(n.bus == "stinger" for n in e.history)
    assert before == digest(w)
    e.history.clear()
    for i in range(60):
        e.update(0.02, None, failed=True)
    assert len([n for n in e.history if n.bus == "stinger"]) == 3
    assert not e.queue


def test_audio_isolation():
    worlds = [World(124) for _ in range(2)]
    engine = Engine(124, Silent())
    for i in range(300):
        for w in worlds:
            w.step()
        engine.frame(worlds[0], 0.1, False)
    assert digest(worlds[0]) == digest(worlds[1])


def test_dummy(monkeypatch):
    import pygame as pg

    pg.mixer.quit()
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    e = Engine(1, Silent())
    m = Mixer(e.mix)
    e.backend = m
    e.update(0.02, Intent(1, 3, 1, 1, 1, 10))
    assert m.voices and max(m.voices) < 12
    m.pause(True)
    e.cue("ui")
    assert max(m.voices) >= 28
    m.stop()
    pg.mixer.quit()


def test_edges():
    assert trim_edge((0, 0), (5, 0), 4, 4) is None
    assert not list(flow_points((0, 0), (99, 0), 1, 0))
    pts = lambda: list(flow_points((0, 0), (2000, 0), 1.5, 200))
    assert 0 < len(pts()) <= 12 and pts() == pts()
