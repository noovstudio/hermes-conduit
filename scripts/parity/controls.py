#!/usr/bin/env python3
"""Lists everything a person can use in the iPhone app, read from its Swift code.
  controls.py [FILE-PART]     one line per control: id, file:line, kind, the conditions around it
  controls.py test

A control is a button, menu, switch, choice, field, link, tap, hold, swipe, drag or pull. Where a
view of the app's own wraps one (a row that takes a title and an action), each use of it counts.
An id is file/declaration/kind:label, with #2, #3 for repeats, so moving code keeps it. It does not
see a control that UIKit or a package draws by itself, and it leaves out the Watch app."""
import bisect, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDERS = ("Conduit", "ConduitWidgets", "ConduitShareExtension")
VIEWS = {"Button": "button", "Toggle": "switch", "Picker": "choice", "Menu": "menu", "NavigationLink": "link", "Link": "link",
         "TextField": "field", "SecureField": "field", "TextEditor": "field", "Slider": "slider", "Stepper": "stepper",
         "DatePicker": "date", "ColorPicker": "color", "ShareLink": "share", "PhotosPicker": "photos", "PasteButton": "paste",
         "DisclosureGroup": "fold", "EditButton": "button", "RenameButton": "button", "UIAction": "button", "UIButton": "button",
         "UISwitch": "switch", "UITextView": "field", "UITextField": "field", "UISlider": "slider", "UIRefreshControl": "pull",
         "UIContextualAction": "swipe", "UITapGestureRecognizer": "tap", "UILongPressGestureRecognizer": "hold",
         "UIPanGestureRecognizer": "drag", "UIPinchGestureRecognizer": "pinch", "UIHoverGestureRecognizer": "hover",
         "TapGesture": "tap", "SpatialTapGesture": "tap", "LongPressGesture": "hold", "DragGesture": "drag",
         "MagnifyGesture": "pinch", "MagnificationGesture": "pinch", "UIMenu": "menu", "ConduitMenuPicker": "choice",
         "HeldMenu.button": "button", "HeldMenu.toggle": "switch", "HeldMenu.submenu": "menu", "UNNotificationAction": "notification button",
         "UNTextInputNotificationAction": "notification field"}
MODIFIERS = {"onTapGesture": "tap", "onLongPressGesture": "hold", "swipeActions": "swipe", "contextMenu": "hold menu",
             "refreshable": "pull", "onMove": "reorder", "onDelete": "swipe delete", "searchable": "search",
             "onDrag": "drag", "draggable": "drag", "onDrop": "drop", "dropDestination": "drop", "pasteDestination": "paste",
             "accessibilityAction": "voiceover", "accessibilityAdjustableAction": "voiceover", "fileImporter": "files",
             "photosPicker": "photos", "editMenu": "selection menu", "onPasteCommand": "paste"}
SKIP = re.compile(r"Fixture|UITest|Preview(s|Data)\.swift|^CarPlay|^Watch")
DECL = re.compile(r"\b(?:struct|class|enum|extension|actor|func|var|let|init)\b\s*([\w.]*)")
TYPE = re.compile(r"\b(struct|class|enum|extension|actor)\s+([\w.]+)")
OPENS, CLOSES = "([{", ")]}"


def blank(text):
    """The code with comments and the inside of strings blanked, same length, and the strings by position."""
    out, strings, i, n = list(text), {}, 0, len(text)

    def wipe(a, b):
        out[a:b] = re.sub(r"[^\n]", " ", text[a:b])

    def string(i):
        hashes = 0
        while text[i] == "#":
            hashes, i = hashes + 1, i + 1
        quote = '"""' if text.startswith('"""', i) else '"'
        start = i = i + len(quote)
        end, escape = quote + "#" * hashes, "\\" + "#" * hashes
        stop = re.compile(re.escape(end) + "|" + re.escape(escape))
        while i < n:
            m = stop.search(text, i)
            i = m.start() if m else n
            if not m or m.group() == end:
                break
            if text.startswith(escape + "(", i):
                i, depth = i + len(escape) + 1, 1
                while i < n and depth:
                    if text[i] == '"':
                        i = string(i)
                        continue
                    depth += (text[i] == "(") - (text[i] == ")")
                    i += 1
            else:
                i += len(escape) + 1
        strings[start - len(quote)] = text[start:i]
        return min(n, i + len(end))

    token = re.compile(r'//|/\*|#*"')
    while m := token.search(text, i):
        i = m.start()
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            wipe(i, j)
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i)
            j = n if j < 0 else j + 2
            wipe(i, j)
            i = j
        else:
            j = string(i)
            wipe(i + 1, j - 1)
            i = j
    return "".join(out), strings


class File:
    def __init__(self, path, text):
        self.path, self.text = path, text
        self.code, self.strings = blank(text)
        self.at = sorted(self.strings)
        self.lines = [m.start() for m in re.finditer("\n", text)]
        self.pair, stack = {}, []
        self.blocks = []  # (open, close, head)
        for m in re.finditer(r"[(\[{)\]}]", self.code):
            c, i = m.group(), m.start()
            if c in OPENS:
                stack.append(i)
            elif stack:
                self.pair[stack[-1]] = i
                stack.pop()
        for o, c in self.pair.items():
            if self.code[o] == "{":
                self.blocks.append((o, c))
        self.blocks.sort()

    def head(self, o):
        """The statement that opens this brace, on as many lines as it takes."""
        i, depth = o - 1, 0
        while i >= 0:
            c = self.code[i]
            if c in CLOSES:
                depth += 1
            elif c in OPENS:
                if not depth:
                    break
                depth -= 1
            elif c == "\n" and not depth and self.code[i + 1:o].strip():
                line = self.code[i + 1:o].strip()
                if re.match(r"(if|else|switch|guard|for|while|case|default|(@\w+(\(.*?\))?\s+)*((private|fileprivate|public|static|final|override|nonisolated|mutating|internal|lazy|class)\s+)*(func|var|struct|class|enum|extension|actor|init|let))\b|\.|\w+\s*$|[A-Z]\w*\s*[({]", line):
                    break
            i -= 1
        return i + 1

    def line(self, i):
        return bisect.bisect_left(self.lines, i) + 1

    def around(self, i):
        return [(o, c, self.head(o)) for o, c in self.blocks[:bisect.bisect_left(self.blocks, (i,))] if i < c]

    def extent(self, i):
        """From a name to the end of its call: its brackets, its closures, the modifiers after."""
        j, code = i, self.code
        while True:
            m = re.compile(r"\s*([({])").match(code, j)
            named = re.compile(r"\s*\w+\s*:\s*\{").match(code, j) if j > i else None
            if named:
                j = self.pair.get(named.end() - 1, named.end()) + 1
            elif m and not (m.group(1) == "(" and "\n" in m.group(0)):
                j = self.pair.get(m.end() - 1, m.end()) + 1
            else:
                break
        call = j
        while m := re.compile(r"\s*\.(\w+)").match(code, j):
            j = m.end()
            while k := re.compile(r"[ \t]*([({])").match(code, j):
                j = self.pair.get(k.end() - 1, k.end()) + 1
        return call, j

    def texts(self, a, b):
        return [(p, self.strings[p]) for p in self.at[bisect.bisect_left(self.at, a):bisect.bisect_left(self.at, b)]]


PLAIN = re.compile(r"(systemImage|systemName|image|icon|symbol|id|identifier|forKey|key|named|accessibilityIdentifier|table|comment|format|category|Image)\s*[:(]\s*$")


def label(f, i, call, end):
    """What the control says: its accessibility label, else the first words in it, else the name its code gives it."""
    spoken = re.search(r"\.accessibilityLabel\s*\(", f.code[call:end])
    if spoken:
        words = f.texts(call + spoken.start(), f.pair.get(call + spoken.end() - 1, end))
        if words:
            return " / ".join(w for _, w in words[:2]), True
    for p, w in f.texts(i, call):
        if not PLAIN.search(f.code[max(0, p - 40):p]) and re.search(r"[A-Za-z]", w) and not re.fullmatch(r"[a-z0-9]+([._-][a-z0-9]+)+", w):
            return w, True
    inner = f.code[i:call]
    for p in (r"(?:Text|Label)\s*\(\s*(?:verbatim:\s*)?([\w.?]+)", r"\btitle:\s*([\w.]+)", r"^\w+\s*\(\s*([\w.]+)", r"\{\s*(?:\[.*?\]\s*(?:in\s+)?)?([\w.$]+)"):
        m = re.search(p, inner)
        if m:
            return m.group(1), False
    return "", False


def squash(s, n=70):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n - 1] + "…"


def read(root=ROOT, folders=FOLDERS):
    files = []
    for folder in folders:
        for p in sorted((root / folder).rglob("*.swift")):
            if not SKIP.search(p.name):
                files.append(File(p.relative_to(root), p.read_text()))
    return files


def place(f, i):
    """The type and the member this spot sits in, and the conditions between that member and the spot."""
    kind, member, when, head = "", "", [], ""
    for o, c, h in f.around(i):
        head = f.text[h:o]
        bare = f.code[h:o]
        t = TYPE.search(bare)
        d = DECL.search(bare)
        if t:
            kind, member, when = t.group(2), "", []
        elif d and not member and re.match(r"\s*(@|\w|\s)*\b(func|var|let|init)\b", bare) and not re.match(r"\s*(if|guard|while)\b", bare):
            member, when = d.group(1) or "init", []
        elif re.match(r"\s*(\}\s*)?(if|else|case|default|switch)\b", bare):
            when.append(squash(head, 90))
    return kind, member, when


CONTROL = re.compile(r"(?<![\w.])(" + "|".join(map(re.escape, VIEWS)) + r")\s*(?=[({])")
GIVEN = re.compile(r"\b(?:action|onTap|onSelect|perform|handler):\s*\{")


def wrappers(files):
    """The app's own views and functions that are one control, said and acted on by whoever uses them: (start, end) per name."""
    found = {}
    for f in files:
        for m in re.finditer(r"\bstruct\s+(\w+)(?:<[^{]*>)?\s*:\s*[^{]*\b(?:View|ButtonStyle)\b[^{]*\{|\bfunc\s+(\w+)\s*(?:<[^(]*>)?\(", f.code):
            name, start, params = m.group(1) or m.group(2), m.end() - 1, None
            if m.group(1):
                end = f.pair.get(start, 0)
                params = re.findall(r"^ {2,4}(?:@Binding\s+)?(?:let|var)\s+(\w+)\s*:", f.code[start:end], re.M)
            else:
                close = f.pair.get(start, 0)
                body = re.match(r"\s*->\s*(?:some\s+View|UIMenuElement|UIAction)\b[^{\n]*\{", f.code[close + 1:close + 200])
                if not body:
                    continue
                params = re.findall(r"(\w+)\s*:", f.code[start:close])
                start = close + body.end()
                end = f.pair.get(start, 0)
            inside = [(c.start(1), *f.extent(c.end(1))) for c in CONTROL.finditer(f.code, start, end)]
            said = [i for i, call, last in inside if not label(f, i, call, last)[1] and set(re.findall(r"\w+", f.code[i:last])) & set(params)]
            if said and len(inside) <= 2:
                private = m.group(2) and "private" in f.code[f.code.rfind("\n", 0, m.start()) + 1:m.start()]
                found.setdefault(name, []).append((f, start, end, private))
    return found


def controls(files):
    own = wrappers(files)
    modifier = re.compile(r"\.(" + "|".join(MODIFIERS) + r")\b")
    used = re.compile(r"(?<![\w])(" + "|".join(sorted(own, key=len, reverse=True)) + r")\s*(?=[({])") if own else None
    rows = []
    for f in files:
        spots = []
        for m in CONTROL.finditer(f.code):
            spots.append((m.start(1), VIEWS[m.group(1)], m.group(1)))
        for m in modifier.finditer(f.code):
            spots.append((m.start(1), MODIFIERS[m.group(1)], m.group(1)))
        for m in used.finditer(f.code) if used else ():
            before = f.code[max(0, m.start(1) - 24):m.start(1)]
            called = re.search(r"\b(struct|func|extension|class|let|var)\s+$|(?<!self)\.\s*$|\w\s*$(?<!return )(?<!in )(?<!else )", before)
            if not called and any(g is f or not private for g, _, _, private in own[m.group(1)]) and place(f, m.start(1))[0]:
                spots.append((m.start(1), m.group(1), m.group(1)))
        taken = [f.extent(i + len(name))[1] for i, _, name in spots]
        for m in GIVEN.finditer(f.code):  # an action handed to a view this list doesn't know as a control
            around = [(o, c) for o, c in f.pair.items() if o < m.start() < c and f.code[o] == "("]
            o = max(around)[0] if around else 0
            name = re.search(r"([\w.]+)\s*:?\s*$", f.code[max(0, o - 60):o])
            if o and name and not re.search(r"onGeometryChange|ScrollGeometry|ScrollPhase|action$", name.group(1)) and not any(s[0] <= m.start() < e for s, e in zip(spots, taken)):
                spots.append((o - len(name.group(0)) + name.start(1) - name.start(0), name.group(1), name.group(1)))
        seen = {}
        for i, kind, name in sorted(set(spots)):
            if re.search(r"#Preview\b|PreviewProvider", " ".join(f.code[h:o] for o, c, h in f.around(i))):
                continue
            call, end = f.extent(i + len(name))
            words, literal = label(f, i, call, end)
            if not literal and name in VIEWS and any(g is f and a < i < b for at in own.values() for g, a, b, _ in at):
                continue  # counted where it is used, with its words
            owner, member, when = place(f, i)
            key = f"{f.path.stem}/{owner}{'.' + member if member else ''}/{kind}:{squash(words, 60)}"
            seen[key] = seen.get(key, 0) + 1
            rows.append({"id": key + (f"#{seen[key]}" if seen[key] > 1 else ""), "file": str(f.path), "line": f.line(i), "kind": kind,
                         "label": words, "literal": literal, "in": f"{owner}.{member}".strip("."), "when": when})
    return rows


def test():
    f = File(Path("A.swift"), '''struct Row: View {
  let title: String
  let action: () -> Void
  var body: some View { Button(action: action) { Text(title) } }
}
struct Home: View {
  // Button("no") {}
  var body: some View {
    if all { Button("New \\(x ? "a" : "b")") { go() } }
    Row(title: "Pulse") { open() }
    Row(title: "Inbox") { open() }
    Image(systemName: "x").onTapGesture { fold() }.accessibilityLabel("Fold")
    Toggle("On", isOn: $on).swipeActions { Button("Delete") {} }
  }
}''')
    ids = [r["id"] for r in controls([f])]
    assert ids == ['A/Home.body/button:New \\(x ? "a" : "b")', "A/Home.body/Row:Pulse", "A/Home.body/Row:Inbox",
                   "A/Home.body/tap:Fold", "A/Home.body/switch:On", "A/Home.body/swipe:Delete", "A/Home.body/button:Delete"], ids
    assert controls([f])[0]["when"] == ["if all"]


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        sys.exit(test())
    for r in controls(read()):
        if not sys.argv[1:] or sys.argv[1] in r["file"]:
            print(f"{r['id']}\t{r['file']}:{r['line']}\t{' & '.join(r['when'])}")
