"""Regression tests for the art and music contracts."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
from dataclasses import replace
from types import SimpleNamespace
import pytest
from routine.audio import Engine, Intent, compose, observe, Note
from routine.audio.score import AudioSnapshot, Director, manifest, chords
from routine.audio.backend import Silent, Mixer, BUSES, samples
from routine.rendering import theme, shapes
from routine.rendering.scene import capture
from routine.session import digest, Session
from routine.world import World
from audio_lab import advance, scenes, Offline


@pytest.mark.parametrize("scene", scenes)
def test_scenes(scene):
    e = Engine(42, Silent())
    for _ in range(1600):
        advance(e, scene, 1 / 60, 8)
        assert len(e.queue) <= 52
    assert e.intents
    if scene == "stinger":
        assert set(e.last) >= {"place", "reject", "loop", "close", "broken", "rage"}
    if scene == "collapse":
        assert e.failed and not e.queue
    if scene == "transition":
        assert "close" in e.last and not e.pending
    if scene == "dense":
        assert set(e.last) >= {"hit", "strike", "rage"}
    if scene == "rhythm":
        assert len({n.length for n in e.intents}) > 3
    if scene == "network":
        assert {0, 1} == {n.hub for n in e.intents}
    if scene == "gallery":
        assert "repaired" in e.last
    if scene == "harmony":
        assert all(n.sleep for n in e.intents)


def test_representative_and_pressure():
    d = Director(Engine(1, Silent()).cfg)

    def snapshot(p, ids):
        return AudioSnapshot(
            Intent(pressure=p, topology=tuple((i, 2) for i in ids)),
            tuple((i, 2, 1) for i in ids),
        )

    assert d.freeze(snapshot(0, [1, 2]), 0, 0).hub == 1
    peak = d.freeze(snapshot(1, [2, 1]), 1, 1)
    assert peak.hub == 1 and peak.pressure > 0.8
    assert d.freeze(snapshot(0, [2, 1]), 2, 1).pressure > 0.5
    assert d.freeze(snapshot(0, [2]), 3, 1).hub == 2


@pytest.mark.parametrize("bpm", [45, 72, 120])
def test_phrase_limits(bpm):
    cfg = Engine(10, Silent()).cfg | dict(bpm=bpm)
    a = Intent(2, 8, 8, 2, 4, 100, 1, 1, 0)
    tails = []
    for b in range(80):
        notes = compose(cfg, 2026, b, a, tails)
        assert len(notes) <= 24
        for n in notes:
            sample = manifest()[n.key]
            assert n.tick // 1920 == b
            assert n.at == pytest.approx(n.tick * 60 / (480 * bpm))
            if sample["instrument"] != "tick":
                assert sample["pitch"] % 12 in {0, 2, 4, 5, 7, 9, 11}
        for t, _, _ in tails:
            active = [p for lo, hi, p in tails if lo <= t < hi]
            assert len(set(active)) == len(active) <= 12
    assert compose(cfg | dict(density=1), 1, 0, a)[0].key.startswith("pressure")


def test_skip_and_midpoint():
    e = Engine(4, Silent())
    e.update(0, Intent())
    assert e.bar == 1
    e.update(8 * e.step, Intent(3))
    assert e.bar == 2 and e.intents[-1].hub == 3
    e.update(50000, Intent(2))
    assert e.skipped > 1000 and len(e.queue) <= 48
    assert e.intents[-1].hub == 2


def test_pause_expiration():
    e = Engine(2, Silent())
    e.update(0.01, Intent(), [SimpleNamespace(kind="close")], True)
    e.update(1, Intent(), paused=True)
    e.update(0, Intent())
    assert "close" not in e.last and not e.pending


def test_stinger_resolves_and_failure_wins():
    e = Engine(2, Silent())
    e.cue("close")
    e.cue("rage")
    assert all(n.priority == 95 for n in e.queue)
    assert manifest()[e.queue[-1].key]["pitch"] % 12 in {i % 12 for i in chords[0]}
    e.update(0.02, Intent(), failed=True)
    assert all(n.priority == 100 for n in e.queue)


def test_repair_origin():
    w = World(mode="sandbox")
    w.command("destroy", 1)
    for _ in range(101):
        w.step()
    assert next(e for e in w.stream.q if e.kind == "repaired").origin == (0.0, 0.0)


def test_frozen_views_and_frame_rates():
    hashes = []
    for fps in (30, 60, 120):
        w = World(31)
        s = Session(w, False)
        w.command("place", "eat", (1, 1))
        w.command("insert", 1, 2)
        before = capture(w)
        audio = Engine(w.seed, Silent())
        for i in range(fps * 25):
            s.update(1 / fps)
            if fps != 30:
                audio.frame(w, 1 / fps, False)
                if i % 6 == 0:
                    capture(w)
        hashes.append(digest(w))
        assert before.time == 0
        with pytest.raises(TypeError):
            before.nodes[1] = None
    assert len(set(hashes)) == 1


def test_theme(tmp_path):
    path = tmp_path / "visual.toml"
    assert theme(path)["supersample"] == 3
    for line in (
        'danger="no-such-color"',
        "cache_bytes=-1",
        "particles=200000",
        "flash=nan",
    ):
        path.write_text(line)
        with pytest.raises(ValueError, match="visual"):
            theme(path)


def test_graphics(tmp_path, monkeypatch):
    from routine.app import App, pg
    from routine.view import glyph, font

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    app = App()
    app.start("sandbox", 10)
    app.action("sleep")
    app.mouse = (225, 225)
    app.frame(0.1)
    app.action("pause")
    app.frame(0.1)
    before = digest(app.w)
    old = pg.Rect(10, 12, 200, 230)
    app.screen.set_clip(old)
    app.board()
    assert app.screen.get_clip() == old
    app.screen.set_clip(None)
    for scale in (12, 40, 80, 160):
        app.scale = scale
        app.frame(0)
    assert digest(app.w) == before
    app.action("sound")
    app.action("gain-music")
    app.frame(0)
    gain = app.audio.mix["music"]
    app.action("retry")
    app.action("yes")
    assert app.audio.mix["music"] == gain and not app.effects
    for i in range(350):
        shapes.sprite("daily", i % 60 + 5, "#10AB45", i * 0.13)
    assert len(shapes.cache) <= 256 and shapes.cache_bytes <= 16777216
    app.s.close()
    app.audio.backend.stop()
    glyph.cache_clear()
    font.cache_clear()
    pg.quit()


def test_cache_limit_and_preemption(monkeypatch):
    import pygame as pg

    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pg.mixer.quit()
    e = Engine(1, Silent())
    with pytest.raises(ValueError):
        samples(32)
    m = Mixer(e.mix)
    assert 0 < m.pcm_bytes <= 33554432
    for priority in (12, 30, 55):
        m.play(Note(0, "pad-50", "alert", priority=priority), 0.1)
    assert sorted(n.priority for n, g in m.voices.values()) == [30, 55]
    m.stop()
    pg.mixer.quit()


def test_full_polyphony(tmp_path):
    e = Engine(44, Silent())
    backend = Offline()
    backend.c = e.mix
    for bus, slots in BUSES.items():
        for i in slots:
            pitch = (60, 62, 64)[i % 3] if bus == "gameplay" else 60
            backend.play(Note(0, "pluck-" + str(pitch), bus), 1.0)
    assert len(backend.slots) == 32
    assert backend.save(tmp_path / "full.wav", 1) < 10 ** (-1 / 20)


def test_stream_identity():
    from routine.presentation_events import PresentationEvent

    e = Engine(123, Silent())
    event = PresentationEvent(1, 12, "close", 0)
    for ev in (event, event, replace(event, epoch=0, sequence=13)):
        e.update(0.12, Intent(), [ev])
    assert sum(n.key.startswith("fxclose") for n in e.history) == 1


def test_offline_failure_sample():
    backend = Offline()
    backend.play(Note(1, "pulse-62"), 0.5)
    backend.play(Note(2 + 1e-12, "pulse-64"), 0.5)
    backend.fade(2)
    backend.play(Note(2, "glass-77", "stinger"), 0.5)
    assert [n.key for n, _ in backend.notes] == ["pulse-62", "glass-77"]


def test_no_device(monkeypatch):
    import pygame as pg

    pg.mixer.quit()
    monkeypatch.setenv("SDL_AUDIODRIVER", "no_such_driver")
    e = Engine(12)
    assert type(e.backend) == Silent
    e.update(0.01, Intent())
