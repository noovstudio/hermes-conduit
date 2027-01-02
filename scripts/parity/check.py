#!/usr/bin/env python3
"""Fails, naming the screens, while the comparison with the Android app has holes.
  check.py photos DIR [PREFIXES]     every shot in shots.json has its picture in DIR
  check.py verdicts IPHONE ANDROID   every shot has a verdict in verdicts.json, and "controls" below
  check.py controls                  every button and gesture in the iPhone code has a status in controls.tsv
  check.py list                      all of them, with today's iPhone file and line
  check.py stamp IPHONE ANDROID NAME...   ties these verdicts to the pictures just looked at
  check.py test
A verdict is {"is": "same" | "differs", "ios": hash, "android": hash}: it counts only for the
two pictures it was given for, so a new picture needs a new look. Without a pair of pictures
it is {"is": "from code", "ios": "File.swift:12", "android": "File.kt:34", "note": ...}.

controls.tsv: id, state, status, Android file and line, note. Android draws some states with other code,
so a control on a screen in STATES needs a status for each: there for one bot says nothing about All.
  same | differs (with a note) | missing | system (nothing to match) | not shown (iPhone hides it then) | unsure (with a note)
An Android line is as of the commit on the file's first line."""
import hashlib, json, re, sys, tempfile
from pathlib import Path
import controls

HERE = Path(__file__).parent
VERDICTS = HERE / "verdicts.json"
STATUSES = HERE / "controls.tsv"
# The start of a control's id, and the states that change what is there. The first match counts.
STATES = {
    "V2ChatsView/": ("one", "all", "one search", "all search", "one empty", "all empty"),
    "V2TopBar/": ("one", "all"),
    "SidebarView/SessionActionMenuItems": ("one", "all", "open chat"),
    "SidebarView/ChatMuteMenu": ("one", "all", "open chat"),
    "SidebarView/MoveToProjectMenu": ("one", "all", "open chat"),
    "SidebarView/SessionListPlaceholderView": ("one empty", "all empty"),
    **dict.fromkeys(("CardExport/", "FloatingLiveCardOverlay/", "KeptCards/", "Rich", "MarkdownText/", "MarkdownRichContent/",
                     "MarkdownSelectionHandles/", "MarkupBlock/", "HTMLPreviewBlock/", "ImageGallery", "InlineAudioClip/",
                     "SelectableTextView/", "MediaPreviewPresenter/", "ReadAloudPlayerBar/"), ("chat", "group chat")),
}


def states(control):
    return next((s for start, s in STATES.items() if control.startswith(start)), ("",))


def statuses(text):
    rows = [line.split("\t") for line in text.splitlines() if line and not line.startswith("#")]
    return {(r[0], r[1]): r[2:] for r in rows}


def unchecked(found, given):
    """Names each control of the iPhone app that nobody compared, in each state it has."""
    holes = []
    for c in found:
        for state in states(c["id"]):
            status, android, note = given.get((c["id"], state), ("", "", ""))
            where = f"{c['label'] or c['kind']} ({c['kind']}{', ' + state if state else ''}) {c['file']}:{c['line']} [{c['id']}]"
            if status not in ("same", "differs", "missing", "system", "not shown", "unsure"):
                holes.append(f"{where}: no status")
            elif status in ("same", "differs") and not re.search(r"\.kt:\d", android):
                holes.append(f"{where}: \"{status}\" needs an Android file and line")
            elif status in ("differs", "unsure") and not note:
                holes.append(f"{where}: {status}, without saying how")
    known = {(c["id"], s) for c in found for s in states(c["id"])}
    return holes + [f"{i}{' (' + s + ')' if s else ''}: has a status, but is no longer in the iPhone code" for i, s in given if (i, s) not in known]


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
    plus = {"id": "V2ChatsView/V.b/button:New Chat", "label": "New Chat", "kind": "button", "file": "V2ChatsView.swift", "line": 1}
    given = {(plus["id"], s): ["same", "A.kt:1", ""] for s in states(plus["id"])}
    assert unchecked([plus], given) == []
    assert unchecked([plus], {k: v for k, v in given.items() if k[1] != "all"}) == [
        "New Chat (button, all) V2ChatsView.swift:1 [V2ChatsView/V.b/button:New Chat]: no status"]
    assert len(unchecked([plus, {**plus, "id": "New/V.b/swipe:Hide"}], given)) == 1
    assert len(unchecked([plus], {**given, (plus["id"], "all"): ["differs", "A.kt:1", ""]})) == 1
    assert len(unchecked([], given)) == 6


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
    if kind == "photos":
        sys.exit("\n".join(photos(*rest)) or 0)
    found, done = controls.controls(controls.read()), statuses(STATUSES.read_text())
    if kind == "list":
        for c in found:
            for state in states(c["id"]):
                print(c["label"] or "-", c["kind"], state, *done.get((c["id"], state), ("no status", "", "")), f"{c['file']}:{c['line']}", c["id"], sep="\t")
        sys.exit()
    screens, parts = verdicts(*rest, given) if kind == "verdicts" else [], unchecked(found, done)
    sys.exit("\n".join([f"{len(screens)} screens not compared:"] * bool(screens) + screens
                       + [f"{len(parts)} buttons and gestures not compared:"] * bool(parts) + parts) or 0)
