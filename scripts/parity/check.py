#!/usr/bin/env python3
"""Fails, naming the screens, while the comparison with the Android app has holes.
  check.py photos DIR [PREFIXES]     every shot in shots.json has its picture in DIR
  check.py verdicts IPHONE ANDROID   every shot has a verdict in verdicts.json
  check.py stamp IPHONE ANDROID NAME...   ties these verdicts to the pictures just looked at
  check.py test
A verdict is {"is": "same" | "differs", "ios": hash, "android": hash}: it counts only for the
two pictures it was given for, so a new picture needs a new look. Without a pair of pictures
it is {"is": "from code", "ios": "File.swift:12", "android": "File.kt:34", "note": ...}."""
import hashlib, json, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
VERDICTS = HERE / "verdicts.json"


def names(prefixes=""):
    wanted = tuple(p for p in prefixes.split(",") if p)
    return [s["name"] for s in json.loads((HERE / "shots.json").read_text()) if not wanted or s["name"].startswith(wanted)]


def mark(folder, name):
    picture = Path(folder) / f"{name}.png"
    return hashlib.sha256(picture.read_bytes()).hexdigest()[:12] if picture.exists() else None


def photos(folder, prefixes=""):
    return [f"{n}: not photographed" for n in names(prefixes) if not mark(folder, n)]


def verdicts(iphone, android, given):
    holes = []
    for n in names():
        v = given.get(n, {})
        if v.get("is") == "from code":
            if not (re.search(r"\.swift:\d", v.get("ios", "")) and re.search(r"\.kt:\d", v.get("android", "")) and v.get("note")):
                holes.append(f"{n}: \"from code\" needs a file and line on both sides and a note")
            continue
        missing = [side for side, folder in (("iPhone", iphone), ("Android", android)) if not mark(folder, n)]
        if missing:
            holes.append(f"{n}: no picture from {' or '.join(missing)}, and not compared from code")
        elif v.get("is") not in ("same", "differs"):
            holes.append(f"{n}: photographed, not compared")
        elif (v.get("ios"), v.get("android")) != (mark(iphone, n), mark(android, n)):
            holes.append(f"{n}: the pictures changed after they were compared")
        elif v["is"] == "differs" and not v.get("note"):
            holes.append(f"{n}: differs, without saying how")
    return holes


def test():
    with tempfile.TemporaryDirectory() as t:
        a, b = Path(t, "a"), Path(t, "b")
        for side in (a, b):
            side.mkdir()
            for n in names():
                (side / f"{n}.png").write_text(n)
        good = {n: {"is": "same", "ios": mark(a, n), "android": mark(b, n)} for n in names()}
        first, second = names()[:2]
        assert verdicts(a, b, good) == [] and photos(a) == []
        assert verdicts(a, b, {**good, first: {}}) == [f"{first}: photographed, not compared"]
        (a / f"{first}.png").rename(a / f"{first}-MISSED.png")
        assert photos(a) == [f"{first}: not photographed"] and photos(a, second) == []
        assert verdicts(a, b, good) == [f"{first}: no picture from iPhone, and not compared from code"]
        assert len(verdicts(a, b, {**good, first: {"is": "from code", "note": "x"}})) == 1
        assert verdicts(a, b, {**good, first: {"is": "from code", "ios": "A.swift:1", "android": "B.kt:2", "note": "x"}}) == []
        (b / f"{second}.png").write_text("new")
        assert f"{second}: the pictures changed after they were compared" in verdicts(a, b, good)


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        sys.exit(test())
    kind, *rest = sys.argv[1:] or sys.exit(__doc__)
    given = json.loads(VERDICTS.read_text()) if VERDICTS.exists() else {}
    if kind == "stamp":
        for n in rest[2:]:
            given[n].update(ios=mark(rest[0], n), android=mark(rest[1], n))
        VERDICTS.write_text("{\n" + ",\n".join(f" {json.dumps(n)}: {json.dumps(given[n], ensure_ascii=False)}" for n in sorted(given)) + "\n}\n")
        sys.exit()
    holes = photos(*rest) if kind == "photos" else verdicts(*rest, given)
    sys.exit(f"{len(holes)} screens not compared:\n" * (kind != "photos") + "\n".join(holes) if holes else 0)
