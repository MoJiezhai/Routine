"""Verify final offline media outputs and the independently unpacked build."""

from pathlib import Path
from array import array
import json, hashlib, wave, zipfile, subprocess, sys, tempfile
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "reports/v02/revision"
BANK = ROOT / "assets/audio"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_score(meta, notes):
    """Rebuild only the background score. SFX and stingers depend on live events."""
    sys.path.insert(0, str(ROOT))
    try:
        from routine.audio import compose, settings, Intent
    finally:
        sys.path.pop(0)
    cfg = settings("music")
    assert cfg["version"] == meta["version"]
    tails = []
    expected = []
    for bar, data in enumerate(meta["intents"]):
        for n in compose(cfg, meta["seed"], bar, Intent(**data), tails):
            if n.at + 1e-7 >= meta["events"].get("failed", float("inf")):
                continue
            expected.append((n.tick, n.key, n.gain, n.pan))
    actual = [
        (n["tick"], n["key"], n["gain"], n["pan"]) for n in notes if n["bus"] == "music"
    ]
    assert expected == actual, (
        meta["scene"],
        len(expected),
        len(actual),
        set(expected) - set(actual),
    )
    return len(actual)


def check_audio():
    info = {}
    manifest = (BANK / "manifest.json").read_bytes()
    bank = json.loads(manifest)
    for k, m in bank.items():
        path = BANK / (k + ".wav")
        assert sha(path.read_bytes()) == m["sha256"], k
        with wave.open(str(path), "rb") as f:
            assert (
                f.getnframes() == m["samples"]
                and f.getnchannels() == 1
                and f.getframerate() == 48000
            )
    for (
        scene
    ) in "network rhythm harmony stinger collapse transition dense gallery".split():
        path = DIR / (scene + ".wav")
        meta = json.loads(path.with_suffix(".meta.json").read_text())
        notes = json.loads(path.with_suffix(".notes.json").read_text())
        assert meta["manifest"] == sha(manifest) and meta["scene"] == scene
        with wave.open(str(path), "rb") as f:
            assert (
                f.getnchannels() == 2
                and f.getframerate() == 48000
                and f.getsampwidth() == 2
            )
            count = f.getnframes()
            assert count == (16 if scene == "network" else 8) * 160000
            peak = max(map(abs, array("h", f.readframes(count)))) / 32768
        assert 0 < peak == meta["peak"] < 10 ** (-1 / 20)
        for note in notes:
            assert 0 <= note["sample"] < count
            assert note["samples"] == bank[note["key"]]["samples"]
            if note["bus"] == "music":
                assert note["sample"] == round(note["tick"] * 48000 * 60 / (480 * 72))
        if scene == "stinger":
            assert len(meta["events"]) == 6
        if scene == "collapse":
            assert meta["counts"]["failed"] == 1
        info[scene] = dict(
            notes=len(notes),
            reproduced_music=verify_score(meta, notes),
            seconds=count / 48000,
            peak=peak,
            sha256=sha(path.read_bytes()),
        )
    return info


def check_art():
    result = {}
    for scene in "gallery combat network dense interaction self overload mixer".split():
        files = {}
        for w, h in ((1000, 680), (1280, 800), (1920, 1080)):
            for scale in (12, 40, 80, 160):
                for phase in range(4):
                    file = DIR / "matrix" / scene / f"{w}-{scale}-{phase}.png"
                    with Image.open(file) as img:
                        assert img.size == (w, h)
                        img.verify()
                    files[file.name] = sha(file.read_bytes())
        assert len(set(files.values())) > 3, scene
        result[scene] = files
    return result


def package(path):
    with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory(
        prefix="日常防线-", dir=ROOT / "build"
    ) as tmp:
        assert z.testzip() is None
        names = z.namelist()
        exe = next(n for n in names if n.endswith(".exe"))
        root = Path(exe).parent
        for f in [
            *(ROOT / "assets/art").glob("*"),
            *BANK.glob("*.wav"),
            BANK / "manifest.json",
            *(ROOT / "configs").glob("*.toml"),
            ROOT / "README.md",
        ]:
            assert z.read((root / f.relative_to(ROOT)).as_posix()) == f.read_bytes(), f
        z.extractall(tmp)
        subprocess.run(
            [str(Path(tmp) / exe), "--smoke", "--integration"],
            check=True,
            timeout=90,
            cwd=tmp,
        )
        return dict(
            files=len(names),
            samples=sum(n.endswith(".wav") for n in names),
            sha256=sha(path.read_bytes()),
            exe=exe,
            unpacked_smoke="passed",
        )


if __name__ == "__main__":
    report = dict(audio=check_audio(), art=check_art())
    if len(sys.argv) > 1:
        report["package"] = package(Path(sys.argv[1]))
    (DIR / "validation.json").write_text(json.dumps(report, indent=2))
    print(
        len(report["audio"]),
        sum(map(len, report["art"].values())),
        report.get("package"),
    )
