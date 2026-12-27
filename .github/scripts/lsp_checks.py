"""Checks of `crescc lsp` on small programs, run by `check.py lsp`: one function per part of
chapter 2 of "Cres Tools". The cursor of a request stands in the text as the mark @@. Each group
compares all its cases and then reports every wrong answer at once."""

import json
import re
import subprocess
import tempfile
from pathlib import Path

MARK = "@@"


class Cases:
    """Counts the cases of a group and keeps the wrong ones."""

    def __init__(self, group, tool="crescc lsp"):
        self.group = group
        self.tool = tool
        self.count = 0
        self.wrong = []

    def same(self, name, got, want):
        self.count += 1
        if got != want:
            self.wrong.append(f"{name}: {got!r}, expected {want!r}")

    def holds(self, name, ok, shown):
        self.count += 1
        if not ok:
            self.wrong.append(f"{name}: {shown!r}")

    def attempt(self, name, action):
        """Runs action(); an exception counts as a wrong case."""
        try:
            return action()
        except Exception as e:
            self.count += 1
            self.wrong.append(f"{name}: {type(e).__name__}: {e}")
            return None

    def finish(self):
        if self.wrong:
            raise RuntimeError(f"{self.tool}, {self.group}: {len(self.wrong)} of {self.count} cases are wrong\n  "
                               + "\n  ".join(w[:600] for w in self.wrong))
        return f"{self.group} ({self.count} cases)"


def cut(text):
    """The text without the mark, and the position of the mark (the samples are ASCII)."""
    at = text.index(MARK)
    before = text[:at]
    return before + text[at + len(MARK):], {"line": before.count("\n"), "character": at - before.rfind("\n") - 1}


def spots(text, word, skip=()):
    """(line, column) of every occurrence of a name, without lines that contain one of skip."""
    out = []
    for number, line in enumerate(text.split("\n")):
        if any(s in line for s in skip):
            continue
        out += [(number, m.start()) for m in re.finditer(r"\b" + re.escape(word) + r"\b", line)]
    return out


def lined(rng):
    """A range within a line as (line, column, end column)."""
    assert rng["start"]["line"] == rng["end"]["line"], rng
    return rng["start"]["line"], rng["start"]["character"], rng["end"]["character"]


class Session:
    """A client over a folder; documents are named by their path in it."""

    def __init__(self, check, crescc, root, capabilities=None):
        self.check = check
        self.root = Path(root).resolve()
        self.client = check.LspClient(crescc)
        self.capabilities = self.client.request("initialize", {
            "processId": None, "rootUri": check.file_uri(self.root), "capabilities": capabilities or {}})["result"]["capabilities"]
        self.client.notify("initialized", {})
        self.legend = self.capabilities["semanticTokensProvider"]["legend"]
        self.open = {}

    def uri(self, name):
        return self.check.file_uri(self.root / name)

    def doc(self, name):
        return {"textDocument": {"uri": self.uri(name)}}

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def show(self, name, text):
        """Opens a document or changes its text; its diagnostics."""
        self.put(name, text)
        return self.client.current_diagnostics(self.uri(name))

    def put(self, name, text):
        uri = self.uri(name)
        if uri not in self.open:
            if not (self.root / name).exists():
                self.write(name, text)
            self.open[uri] = 1
            self.client.notify("textDocument/didOpen", {"textDocument": {"uri": uri, "languageId": "cres", "version": 1, "text": text}})
        else:
            self.open[uri] += 1
            self.client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": self.open[uri]},
                                                          "contentChanges": [{"text": text}]})

    def at(self, method, name, text, **more):
        """Result of a request at the mark of the text."""
        text, position = cut(text)
        self.put(name, text)
        return self.request(method, name, position=position, **more)

    def request(self, method, name, **more):
        answer = self.client.request("textDocument/" + method, dict(self.doc(name), **more))
        if "error" in answer:
            return answer["error"]
        return answer["result"]

    def published(self, name):
        """Everything published until the server has checked what was sent so far: {uri: list}."""
        found = {}
        client = self.client
        client.next_id += 1
        client.raw(json.dumps({"jsonrpc": "2.0", "id": client.next_id, "method": "textDocument/hover",
                               "params": dict(self.doc(name), position={"line": 0, "character": 0})}))

        def accept(m):
            if m.get("method") == "textDocument/publishDiagnostics":
                found[m["params"]["uri"]] = m["params"]["diagnostics"]
            return m.get("id") == client.next_id and "method" not in m
        client.wait(accept)
        return found

    def stop(self):
        client = self.client
        client.request("shutdown", None)
        client.notify("exit", None)
        return ended(self.check, client)


def ended(check, client):
    """Exit code of a server after `exit`; its input stays open (T-2.7)."""
    try:
        return client.process.wait(timeout=20 * check.TIME_SCALE)
    except subprocess.TimeoutExpired:
        client.process.kill()
        return "still running"


def messages(diagnostics):
    return sorted((d["range"]["start"]["line"], d["range"]["start"]["character"], d["message"]) for d in diagnostics)


def project(session, folder, name, kind="executable", dependencies=""):
    main = "main: src/main.cres\n" if kind == "executable" else ""
    session.write(f"{folder}/cres.yaml", f"name: {name}\nversion: 0.1.0\ntype: {kind}\n{main}sources:\n  - src\n{dependencies}")


# ------------------------------------------------------------------ protocol, diagnostics

GOOD = "i32 main(string[] args) {\n    return 0;\n}\n"
NIX = "i32 main(string[] args) {\n    return nix;\n}\n"
NIX_AT = [(1, 11, "nix is not defined here")]

# Requests with a position in a document, a range, an item; the last two groups need more than that
WITH_DOCUMENT = ["hover", "definition", "documentSymbol", "formatting", "completion", "signatureHelp", "references",
                 "documentHighlight", "prepareRename", "rename", "rangeFormatting", "implementation",
                 "prepareCallHierarchy", "prepareTypeHierarchy", "semanticTokens/full", "semanticTokens/range",
                 "inlayHint", "codeAction"]
WITH_ITEM = ["callHierarchy/incomingCalls", "callHierarchy/outgoingCalls", "typeHierarchy/supertypes", "typeHierarchy/subtypes"]


def protocol(check, crescc, work):
    """T-2.3, T-2.4, T-2.7, T-2.9."""
    cases = Cases("protocol and diagnostics")

    # exit ends the server although the client keeps the input open
    for shutdown, want in ((True, 0), (False, 1)):
        client = check.LspClient(crescc)
        client.request("initialize", {"processId": None, "rootUri": None, "capabilities": {}})
        if shutdown:
            client.request("shutdown", None)
        client.notify("exit", None)
        cases.same(f"exit, shutdown before it: {shutdown}", ended(check, client), want)

    # the order of the messages, and messages that are no requests
    client = check.LspClient(crescc)

    def refused(name, body, code, own=None):
        client.raw(body)
        answer = client.wait(lambda m: "error" in m or m.get("id") == own is not None, timeout=20)
        cases.same(name, (answer.get("id"), answer.get("error", {}).get("code")), (own, code))

    def order():
        hover = '{"jsonrpc":"2.0","id":%d,"method":"textDocument/hover","params":{}}'
        refused("request before initialize", hover % 901, -32002, 901)
        client.request("initialize", {"processId": None, "rootUri": None, "capabilities": {}})
        client.notify("initialized", {})
        refused("second initialize", '{"jsonrpc":"2.0","id":902,"method":"initialize","params":{"capabilities":{}}}', -32600, 902)
        for body in ("[]", "42", "null", '"exit"', "{}", '[{"jsonrpc":"2.0","id":7,"method":"shutdown"}]',
                     '{"jsonrpc":"2.0","id":null,"method":"shutdown"}', '{"jsonrpc":"2.0","id":[1],"method":"shutdown"}'):
            refused(f"message {body}", body, -32600)
        refused("message without a method", '{"jsonrpc":"2.0","id":903}', -32600, 903)
        refused("missing document", hover % 904, -32602, 904)
        client.request("shutdown", None)
        refused("request after shutdown", hover % 905, -32600, 905)
        client.notify("exit", None)
        cases.same("exit code after all that", ended(check, client), 0)
    cases.attempt("order of messages", order)
    if client.process.poll() is None:
        client.process.kill()

    # no message without its parameters ends the server
    for shape in ("", ',"params":[]', ',"params":{}', ',"params":{"textDocument":[],"item":3,"position":null}'):
        client = check.LspClient(crescc)
        client.request("initialize", {"processId": None, "rootUri": None, "capabilities": {}})

        def survives():
            for method in ["didOpen", "didChange", "didClose", "didSave"]:
                client.raw('{"jsonrpc":"2.0","method":"textDocument/%s"%s}' % (method, shape))
            client.raw('{"jsonrpc":"2.0","method":"workspace/didChangeWatchedFiles"%s}' % shape)
            for number, method in enumerate(["textDocument/" + m for m in WITH_DOCUMENT] + WITH_ITEM + ["workspace/symbol"]):
                client.raw('{"jsonrpc":"2.0","id":%d,"method":"%s"%s}' % (1000 + number, method, shape))
                answer = client.wait(lambda m: m.get("id") == 1000 + number, timeout=20)
                want = [None] if method == "workspace/symbol" else [-32602]
                cases.same(f"{method} with {shape or 'nothing'}", answer.get("error", {}).get("code") in want, True)
            client.request("shutdown", None)
            client.notify("exit", None)
            cases.same("exit code after messages without parameters", ended(check, client), 0)
        cases.attempt(f"messages with {shape or 'nothing'}", survives)
        if client.process.poll() is None:
            client.process.kill()

    # diagnostics of other projects stay (T-2.3)
    s = Session(check, crescc, work / "projects")
    for folder in ("app", "app2", "app/inner"):
        project(s, folder, folder.replace("/", ""))
        s.write(folder + "/src/main.cres", GOOD if folder == "app" else NIX)
    for folder in ("app2", "app/inner"):
        cases.same(f"first check of {folder}", messages(s.show(folder + "/src/main.cres", NIX)), NIX_AT)
    s.put("app/src/main.cres", GOOD)
    got = s.published("app/src/main.cres")
    cases.same("a project without messages", got.get(s.uri("app/src/main.cres")), [])
    for folder in ("app2", "app/inner"):
        cases.same(f"messages of {folder} after a check of app", s.uri(folder + "/src/main.cres") in got, False)
    cases.same("messages of the changed project", messages(s.show("app/src/main.cres", NIX)), NIX_AT)
    cases.same("the message goes with its cause", s.show("app/src/main.cres", GOOD), [])

    # changes on disk (T-2.3): a new file, its end, the project file, a saved document
    main, extra = "app/src/main.cres", "app/src/more/Extra.cres"
    faulty = "package more;\n\nclass Extra {\n    i32 f() { return nix; }\n}\n"

    def changed(name, kind):
        s.client.notify("workspace/didChangeWatchedFiles", {"changes": [{"uri": s.uri(name), "type": kind}]})
        return s.published(main)
    s.write(extra, faulty)
    cases.same("a new file on disk", messages(changed(extra, 1).get(s.uri(extra), [])), [(3, 21, "nix is not defined here")])
    s.write(extra, faulty.replace("nix", "1"))
    cases.same("a changed file on disk", changed(extra, 2).get(s.uri(extra)), [])
    s.write(extra, faulty)
    changed(extra, 2)
    (s.root / extra).unlink()
    cases.same("a file that is gone", changed(extra, 3).get(s.uri(extra)), [])
    good_yaml = (s.root / "app/cres.yaml").read_bytes()
    s.write("app/cres.yaml", "name: app\nversion: 0.1.0\ntype: nothing\n")
    got = changed("app/cres.yaml", 2)
    cases.holds("a faulty project file", any(d for d in got.values()), got)
    (s.root / "app/cres.yaml").write_bytes(good_yaml)
    got = changed("app/cres.yaml", 2)
    cases.same("the project file is right again", [got.get(s.uri(n)) for n in ("app/cres.yaml", main)], [[], []])
    s.write(extra, faulty)
    s.client.notify("textDocument/didSave", s.doc(main))
    cases.same("a saved document", messages(s.published(main).get(s.uri(extra), [])), [(3, 21, "nix is not defined here")])
    (s.root / extra).unlink()
    cases.same("exit code", s.stop(), 0)

    # a client that can watch files is asked to
    client = check.LspClient(crescc)
    client.request("initialize", {"processId": None, "rootUri": None, "capabilities": {
        "workspace": {"didChangeWatchedFiles": {"dynamicRegistration": True}}}})
    client.notify("initialized", {})

    def asked():
        m = client.wait(lambda m: m.get("method") == "client/registerCapability", timeout=20)
        reg = m["params"]["registrations"][0]
        globs = [w["globPattern"] for w in reg["registerOptions"]["watchers"]]
        cases.same("watched files", (reg["method"], globs),
                   ("workspace/didChangeWatchedFiles", ["**/*.cres", "**/cres.yaml", "**/cres.lock"]))
    cases.attempt("watched files", asked)
    client.process.kill()

    # error recovery: one message for a name that is missing, each message once (T-2.3, T-2.9)
    s = Session(check, crescc, work / "single")
    head = "class P {\npublic:\n    i32 k = 1;\n    static i32 s() { return 1; }\n    static void f() {\n        P p = new P();\n"
    for before in ("p.", "p?.", "P::", "discard p."):
        for after in ("        return;\n", "\n\n        return;\n", "        if (p.k == 1) { }\n", "        i32 j = 2;\n        print(j.toString());\n", ""):
            got = s.show("dot.cres", f"{head}        {before}\n{after}    }}\n}}\n")
            cases.holds(f"{before} before {after!r}", len(got) == 1 and got[0]["message"].startswith("Expected name, found"), messages(got))
    for text in ("class A { void m() { throw\nown (\n", "class A { void m() { throw\nown (", "class A {\n    i32 f(\n", "enum E { A(\n"):
        got = messages(s.show("dot.cres", text))
        cases.holds(f"each message once in {text!r}", got and len(got) == len(set(got)), got)

    # a byte order mark does not count (T-2.4)
    text = "\ufeffi32 main(string[] args) { return nix; }\n"
    cases.same("columns behind a byte order mark", messages(s.show("bom.cres", text)), [(0, 33, "nix is not defined here")])
    got = s.request("hover", "bom.cres", position={"line": 0, "character": 18})
    cases.holds("hover behind a byte order mark", got and "string[] args" in got["contents"]["value"], got)
    s.stop()
    return cases.finish()


# ------------------------------------------------------------------ names: hover, definition, references, rename

GEO = """package geo;

export class Point {
public:
    i32 x;
    i32 y = 0;
    constructor(i32 x) {
        this.x = x;
    }
    static Point origin() {
        return new Point(0);
    }
    i32 twice() {
        return x * 2;
    }
}

export enum Color {
    Red,
    Mix(i32 a, i32 b)
}
"""

NAMES = """using geo.Color;
using geo.Point;
using Tone = geo.Color;

class Box<T> {
public:
    T value;
    constructor(own T value) {
        this.value = value;
    }
    T same(own T other) {
        return other;
    }
}

class Quad : Point {
public:
    static const i32 LEN = 3;
    constructor(i32 side) : base(side) { }
    destructor() {
        print("gone");
    }
    i32 area(i32 factor) {
        return x * x * factor;
    }
}

i32 main(string[] args) {
    Quad q = new Quad(3);
    i32 k = q.area(2);
    Color c = Color::Mix(k, 1);
    switch (c) {
        case Red:
            print("red");
            break;
        case Mix(m, n):
            print((m + n).toString());
            break;
    }
    Tone t = Tone::Red;
    i32 total = [1, 2, 3].seq().map((i32 e) => e + k).sum();
    i32[Quad::LEN] few = [1, 2, 3];
    Color second = Color::Red;
    print(total.toString() + few.length.toString());
    return 0;
}
"""

NAMES_MAIN, NAMES_GEO = "names/src/main.cres", "names/src/geo/Geo.cres"


def spot(text, needle, word, nth=0):
    """(line, column) of a word in the first line that contains needle."""
    for number, line in enumerate(text.split("\n")):
        if needle in line:
            start = line.index(needle)
            found = [m.start() for m in re.finditer(r"\b" + re.escape(word) + r"\b", line) if m.start() >= start]
            return number, found[nth]
    raise RuntimeError(f"{needle!r} is not in the sample")


def names(check, crescc, work):
    """T-2.5, T-2.13 and what T-2.14 changes."""
    cases = Cases("hover, definition, references")
    s = Session(check, crescc, work)
    project(s, "names", "names")
    s.write(NAMES_GEO, GEO)
    s.write(NAMES_MAIN, NAMES)
    cases.same("the sample", messages(s.show(NAMES_MAIN, NAMES)), [])
    texts = {NAMES_MAIN: NAMES, NAMES_GEO: GEO}
    s.put(NAMES_GEO, GEO)

    # (declaration, uses, hover text); places as (file, line that contains, word, nth word there)
    m, g = NAMES_MAIN, NAMES_GEO
    table = [
        ("local variable", (m, "i32 k = ", "k"), [(m, "Color::Mix(k", "k"), (m, "e + k", "k")], "i32 k"),
        ("parameter", (m, "i32 area(", "factor"), [(m, "x * x * factor", "factor")], "i32 factor"),
        ("parameter of a constructor", (m, "constructor(i32 side)", "side"), [(m, "base(side)", "side")], "i32 side"),
        ("parameter of main", (m, "string[] args", "args"), [], "string[] args"),
        ("method", (m, "i32 area(", "area"), [(m, "q.area(2)", "area")], "i32 Quad.area(i32 factor)"),
        ("class", (m, "class Quad", "Quad"), [(m, "Quad q = ", "Quad"), (m, "new Quad(3)", "Quad"), (m, "Quad::LEN", "Quad")], "class Quad"),
        ("class of another file", (g, "class Point", "Point"),
         [(m, "using geo.Point", "Point"), (m, "Quad : Point", "Point"), (g, "new Point(0)", "Point")], "class geo.Point"),
        ("field", (g, "i32 x;", "x"), [(g, "this.x = x", "x"), (g, "x * 2", "x"), (m, "x * x", "x")], "i32 Point.x"),
        ("static field", (m, "i32 LEN", "LEN"), [(m, "i32[Quad::LEN]", "LEN")], "static i32 Quad.LEN"),
        ("enum", (g, "enum Color", "Color"), [(m, "using geo.Color", "Color"), (m, "Color c = ", "Color"), (m, "Color::Mix(k", "Color")], "enum geo.Color"),
        ("variant", (g, "Mix(i32 a", "Mix"), [(m, "Color::Mix(k", "Mix"), (m, "case Mix(", "Mix")], "Color::Mix(i32 a, i32 b)"),
        ("variant without fields", (g, "Red,", "Red"), [(m, "case Red:", "Red"), (m, "second = Color::Red", "Red")], "Color::Red"),
        ("binding of a case", (m, "case Mix(m, n)", "m"), [(m, "(m + n)", "m")], "i32 m"),
        ("parameter of a lambda", (m, "(i32 e) =>", "e"), [(m, "=> e + k", "e")], "i32 e"),
        ("type parameter", (m, "class Box<T>", "T"), [(m, "T value;", "T"), (m, "own T value", "T"), (m, "T same(own T", "T")], "T"),
    ]
    for name, decl, uses, shown in table:
        place = spot(texts[decl[0]], decl[1], decl[2])
        want = "```cres\n" + shown
        first = None
        for file, needle, word in [decl] + uses:
            line, col = spot(texts[file], needle, word)
            where = f"{name} at {needle!r}"
            got = s.request("hover", file, position={"line": line, "character": col})
            value = got["contents"]["value"] if got and "contents" in got else got
            cases.holds(f"hover, {where}", isinstance(value, str) and value.startswith(want), value)
            first = first or value
            cases.same(f"hover as at the declaration, {where}", value, first)
            got = s.request("definition", file, position={"line": line, "character": col})
            found = (got["uri"], lined(got["range"])) if got and "uri" in got else got
            cases.same(f"definition, {where}", found, (s.uri(decl[0]), (*place, place[1] + len(decl[2]))))

    # References: every place that means the declaration, with and without it
    def refs(file, needle, word, nth, declaration, method="references"):
        line, col = spot(texts[file], needle, word, nth)
        more = {"context": {"includeDeclaration": declaration}} if method == "references" else {}
        got = s.request(method, file, position={"line": line, "character": col}, **more)
        if not isinstance(got, list):
            return got
        return sorted((x.get("uri", s.uri(file)), *lined(x["range"])) for x in got)

    def places(word, main_skip=(), geo_skip=("",), extra=()):
        out = [(s.uri(m), l, c, c + len(word)) for l, c in spots(NAMES, word, main_skip)]
        out += [(s.uri(g), l, c, c + len(word)) for l, c in spots(GEO, word, geo_skip)]
        return sorted(out + list(extra))

    for name, file, needle, word, nth, want, decl in [
        ("local variable", m, "i32 k = ", "k", 0, places("k"), (m, "i32 k = ", "k")),
        ("class", m, "Quad q", "Quad", 0, places("Quad"), (m, "class Quad", "Quad")),
        ("class of another file", g, "class Point", "Point", 0, places("Point", geo_skip=()), (g, "class Point", "Point")),
        # Tone is the alias: its uses do not count
        ("enum", m, "using geo.Color", "Color", 0, places("Color", geo_skip=()), (g, "enum Color", "Color")),
        ("variant in a case", m, "case Mix(", "Mix", 0, places("Mix", geo_skip=()), (g, "Mix(i32 a", "Mix")),
        ("binding of a case", m, "(m + n)", "n", 0, places("n"), (m, "case Mix(m, n)", "n")),
        ("type parameter", m, "class Box<T>", "T", 0, places("T"), (m, "class Box<T>", "T")),
        ("static field in an array length", m, "Quad::LEN", "LEN", 0, places("LEN"), (m, "i32 LEN", "LEN")),
        ("parameter of a lambda in a chain", m, "=> e + k", "e", 0, places("e"), (m, "(i32 e) =>", "e")),
    ]:
        line, col = spot(texts[decl[0]], decl[1], decl[2])
        declared = (s.uri(decl[0]), line, col, col + len(decl[2]))
        cases.same(f"references with the declaration, {name}", refs(file, needle, word, nth, True), want)
        cases.same(f"references without the declaration, {name}", refs(file, needle, word, nth, False), [w for w in want if w != declared])
        cases.same(f"highlight, {name}", refs(file, needle, word, nth, True, "documentHighlight"), [w for w in want if w[0] == s.uri(file)])

    # A constructor: the word constructor stands for new T(...) and base(...)
    ctor = (s.uri(m), *spot(NAMES, "constructor(i32 side)", "constructor"))
    ctor = (*ctor, ctor[2] + len("constructor"))
    line, col = spot(NAMES, "new Quad(3)", "Quad")
    new = (s.uri(m), line, col, col + 4)
    cases.same("references to a constructor", refs(m, "constructor(i32 side)", "constructor", 0, True), sorted([ctor, new]))
    cases.same("uses of a constructor", refs(m, "constructor(i32 side)", "constructor", 0, False), [new])
    base = (s.uri(m), *spot(NAMES, "base(side)", "base"))
    line, col = spot(GEO, "new Point(0)", "Point")
    cases.same("uses of a constructor that base(...) calls", refs(g, "constructor(i32 x)", "constructor", 0, False),
               sorted([(*base, base[2] + 4), (s.uri(g), line, col, col + 5)]))
    s.stop()
    return cases.finish()


# (name, text with the cursor, new name, text of the refusal)
REFUSED = [
    ("a parameter takes the name of a field",
     "class A {\npublic:\n    i32 x = 1;\n    i32 f(i32 @@y) { return x * 10 + y; }\n}\n", "x", "meaning"),
    ("a local variable takes the name of a field",
     "class A {\npublic:\n    i32 x = 1;\n    i32 f() {\n        i32 @@n = 2;\n        return x * 10 + n;\n    }\n}\n", "x", "meaning"),
    ("a field takes the name of a parameter",
     "class A {\npublic:\n    i32 @@x = 1;\n    i32 f(i32 y) { return x * 10 + y; }\n}\n", "y", "meaning"),
    ("a field takes the name of a local variable",
     "class A {\npublic:\n    i32 @@x = 1;\n    i32 f() {\n        i32 y = 2;\n        return x * 10 + y;\n    }\n}\n", "y", "meaning"),
    ("a method becomes an overload that a call chooses",
     "class A {\npublic:\n    i32 @@f(i32 n) { return 1; }\n    i32 g(i64 n) { return 2; }\n    i32 h() {\n        i32 n = 3;\n"
     "        return g(n);\n    }\n}\n", "g", "meaning"),
    ("a static method becomes an overload that a call chooses",
     "class A {\npublic:\n    static i32 @@f(i32 n) { return 1; }\n    static i32 g(i64 n) { return 2; }\n}\n\n"
     "i32 main(string[] args) {\n    i32 n = 3;\n    return A::g(n);\n}\n", "g", "meaning"),
    ("a field takes the name of a method",
     "class A {\npublic:\n    i32 @@x = 1;\n    i32 y() { return 2; }\n}\n", "y", "a method y"),
    ("a method takes the name of a field of the base class",
     "class A {\npublic:\n    i32 x = 1;\n}\n\nclass B : A {\npublic:\n    i32 @@f() { return 2; }\n}\n", "x", "a field x"),
    ("a field takes the name of a method of a derived class",
     "class A {\npublic:\n    i32 @@x = 1;\n}\n\nclass B : A {\npublic:\n    i32 f() { return 2; }\n}\n", "f", "a method f"),
    ("a variable takes the name of another one",
     "i32 main(string[] args) {\n    i32 a = 1;\n    i32 @@b = 2;\n    return a + b;\n}\n", "a", "meaning"),
    ("a type takes the name of another one",
     "class @@A { }\n\nclass B { }\n", "B", "meaning"),
    ("a use in an inactive branch",
     "class A {\npublic:\n    i32 @@x = 1;\n    i32 f() {\n        #if release\n        return x + 1;\n        #else\n        return x;\n        #endif\n    }\n}\n",
     "y", "not active"),
    ("a method that interpolation calls",
     "class A {\npublic:\n    string @@toString() { return \"A\"; }\n}\n\ni32 main(string[] args) {\n    A a = new A();\n"
     "    print($\"{a}\");\n    return 0;\n}\n", "text", "interpolated"),
    ("a keyword", "i32 main(string[] args) {\n    i32 @@a = 1;\n    return a;\n}\n", "while", "not a valid name"),
    ("no name", "i32 main(string[] args) {\n    i32 @@a = 1;\n    return a;\n}\n", "1a", "not a valid name"),
    ("a name of the standard library",
     "using cres.collections.Map;\n\ni32 main(string[] args) {\n    return cast<i32>(new @@Map<i32, i32>().length());\n}\n", "Table", "standard library"),
]

EXTERN = "extern(\"c\") class C {\npublic:\n    static i32 @@abs(i32 n);\n}\n\ni32 main(string[] args) {\n    return C::abs(-1);\n}\n"

# (name, text with the cursor, new name, other occurrences of the old name that stay)
ALLOWED = [
    ("a parameter of a constructor takes the name of its field",
     "class A {\npublic:\n    i32 x;\n    constructor(i32 @@a) { this.x = a; }\n}\n", "x"),
    ("a name that another method uses",
     "class A {\npublic:\n    i32 f() {\n        i32 @@one = 1;\n        return one;\n    }\n    i32 g(i32 two) { return two; }\n}\n", "two"),
    ("a method in a placeholder",
     "class A {\npublic:\n    i32 @@f() { return 1; }\n}\n\ni32 main(string[] args) {\n    A a = new A();\n"
     "    print($\"{a.f()} and {a.f() + 1}\");\n    return 0;\n}\n", "g"),
    ("a type parameter", "class Box<@@T> {\npublic:\n    T value;\n    constructor(own T value) { this.value = value; }\n}\n", "Item"),
    ("a binding of a case",
     "enum E {\n    A(i32 n),\n    B(i32 n)\n}\n\ni32 main(string[] args) {\n    E e = E::A(1);\n    switch (e) {\n        case A(@@v):\n"
     "            return v;\n        case B(w):\n            return w;\n    }\n}\n", "value"),
    ("an alias", "using @@M = cres.collections.Map;\n\ni32 main(string[] args) {\n    M<i32, i32> m = new M<i32, i32>();\n"
     "    return cast<i32>(m.length());\n}\n", "Table"),
    ("a variant", "enum E {\n    @@A,\n    B\n}\n\ni32 main(string[] args) {\n    E e = E::A;\n    switch (e) {\n        case A:\n"
     "            return 1;\n        case B:\n            return 2;\n    }\n}\n", "First"),
    ("a name that an inactive branch does not mention",
     "class A {\npublic:\n    i32 @@x = 1;\n    #if release\n    i32 y = 2;\n    #endif\n    i32 f() { return x; }\n}\n", "z"),
]


def rename(check, crescc, work):
    """T-2.14: what is refused, with its reason, and what the rest changes."""
    cases = Cases("rename")
    s = Session(check, crescc, work)
    for number, (name, text, new, reason) in enumerate(REFUSED):
        file = f"refused{number}.cres"
        cases.same(f"{name}: the sample", messages(s.show(file, cut(text)[0])), [])
        got = s.at("rename", file, text, newName=new)
        cases.holds(f"refused: {name}", isinstance(got, dict) and got.get("code") == -32803 and reason in got["message"], got)
    for number, (name, text, new) in enumerate(ALLOWED):
        file = f"allowed{number}.cres"
        plain, position = cut(text)
        cases.same(f"{name}: the sample", messages(s.show(file, plain)), [])
        old = re.compile(r"\w+").match(plain.split("\n")[position["line"]], position["character"])[0]
        got = s.at("rename", file, text, newName=new)
        if not isinstance(got, dict) or "changes" not in got:
            cases.holds(f"allowed: {name}", False, got)
            continue
        changed = check.apply_edits(plain, got["changes"][s.uri(file)])
        cases.same(f"text after the rename: {name}", changed, re.sub(rf"\b{old}\b", new, plain))
        cases.same(f"messages after the rename: {name}", messages(s.show(file, changed)), [])
    # the prepare step refuses what no name could make right
    s.write("native/cres.yaml", "name: native\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nnative: true\nsources:\n  - src\n")
    cases.same("a class of C functions: the sample", messages(s.show("native/src/main.cres", cut(EXTERN)[0])), [])
    got = s.at("rename", "native/src/main.cres", EXTERN, newName="absolute")
    cases.holds("refused: a method of an extern class", isinstance(got, dict) and "extern class" in got.get("message", ""), got)
    for name, file, text in (("extern", "native/src/main.cres", EXTERN), ("standard library", "prepare.cres", REFUSED[-1][1])):
        got = s.at("prepareRename", file, text)
        cases.holds(f"prepare step, {name}", isinstance(got, dict) and got.get("code") == -32803, got)
    s.stop()
    return cases.finish()


# ------------------------------------------------------------------ families of methods

# A comment `// family:label` marks a line with the name of a method: a declaration or a call. Lines
# with the same family belong together, because one of the methods overrides or fulfils the other
# after the type arguments are put in (R-7.13, R-7.20).
FAMILIES = """mixin Sink<T> {
    void put(T x); // put:Sink

    void twice(T x) {
        put(x); // put:call in Sink
    }
}

class Texts {
    import Sink<string>;
public:
    void put(i64 x) { print($"wrong {x}"); } // Texts.put:number
    void put(string x) { print(x); } // put:Texts
}

class Late : Texts {
public:
    void put(bool x) { print($"wrong {x}"); } // Late.put:Late
}

class Both {
    import Sink<i32>;
    import Sink<bool>;
public:
    void put(i64 x) { print($"wrong {x}"); } // Both.put:number
    virtual void put(i32 x) { print($"{x}"); } // put:Both i32
    virtual void put(bool x) { print($"{x}"); } // put:Both bool
}

class More : Both {
public:
    override void put(i32 x) { print($"more {x}"); } // put:More
}

class Plain {
public:
    void put(i64 x) { print($"wrong {x}"); } // Plain.put:number
    void put(string x) { print(x); } // put:Plain
}

class Inherits : Plain {
    import Sink<string>;
}

class Alone {
public:
    void put(string x) { print(x); } // Alone.put:Alone
}

class Base<T> {
public:
    virtual string show(T x) { return "base"; } // show:Base
    static string kind(i64 x) { return "base"; } // Base.kind:Base
    string call(T x) { return show(x); } // show:call in Base
}

class Derived : Base<string> {
public:
    string show(i64 x) { return "wrong"; } // Derived.show:number
    override string show(string x) { return x; } // show:Derived
}

class Statics : Base<string> {
public:
    static string kind(i64 x) { return "statics"; } // Statics.kind:Statics
}

mixin Named {
    string name(); // name:Named
}

mixin Titled {
    import Named;
    string name(); // name:Titled
}

class Page {
    import Titled;
public:
    string name() { return "page"; } // name:Page
}

mixin Keeps {
    U keep<U : Copyable>(U x); // keep:Keeps
}

class Keeper {
    import Keeps;
public:
    i64 keep(i64 x) { return x; } // Keeper.keep:number
    V keep<V : Copyable>(V x) { return x; } // keep:Keeper
}

class Calls {
public:
    static void fill<T>(T x, Sink<T> s) {
        s.put(x); // put:call in fill
    }
}

i32 main(string[] args) {
    Late late = new Late();
    late.twice("a");
    late.put(true); // Late.put:call
    late.put(1); // Texts.put:call
    late.put("b"); // put:call at Late
    Both both = new More();
    i64 two = 2;
    both.put(two); // Both.put:call
    Inherits last = new Inherits();
    Calls::fill("c", last);
    new Alone().put("d"); // Alone.put:call
    Base<string> derived = new Derived();
    print(derived.show("e")); // show:call
    print(Base<string>::kind(1)); // Base.kind:call
    print(Statics::kind(1)); // Statics.kind:call
    Titled page = new Page();
    print(page.name()); // name:call
    print(new Keeper().keep("f")); // keep:call
    return 0;
}
"""

# Go to implementation: the methods that override or fulfil this one, not those that only share a
# family with it. Labels without the family; a method that is not listed has none.
IMPLEMENTED = {
    "put:Sink": ["Texts", "Both i32", "Both bool", "More", "Plain"],
    "put:Both i32": ["More"],
    "show:Base": ["Derived"],
    "name:Named": ["Titled", "Page"],
    "name:Titled": ["Page"],
    "keep:Keeps": ["Keeper"],
}


def families(check, crescc, work):
    """T-2.13, T-2.14 and T-2.18 for methods: only what overrides or fulfils a method belongs to it,
    not every method of a related type with the same name and number of parameters."""
    cases = Cases("families of methods")
    s = Session(check, crescc, work)
    file = "families.cres"
    cases.same("the sample", messages(s.show(file, FAMILIES)), [])
    marked = {}
    for number, line in enumerate(FAMILIES.split("\n")):
        m = re.search(r" // ((?:\w+\.)?(\w+)):(.+)$", line)
        if m:
            start = re.search(rf"\b{m[2]}\b", line).start()
            marked[f"{m[1]}:{m[3]}"] = (m[1], number, start, start + len(m[2]))
    for label, (family, line, col, end) in marked.items():
        want = sorted(place[1:] for place in marked.values() if place[0] == family)
        at = {"position": {"line": line, "character": col}}
        got = s.request("references", file, context={"includeDeclaration": True}, **at)
        cases.same(f"references at {label}", sorted(lined(x["range"]) for x in got) if isinstance(got, list) else got, want)
        got = s.request("documentHighlight", file, **at)
        cases.same(f"highlight at {label}", sorted(lined(x["range"]) for x in got) if isinstance(got, list) else got, want)
        if "call" not in label:
            want_impl = sorted(marked[f"{family}:{x}"][1:] for x in IMPLEMENTED.get(label, []))
            got = s.request("implementation", file, **at)
            cases.same(f"implementation at {label}", sorted(lined(x["range"]) for x in got) if isinstance(got, list) else got, want_impl)
        # renaming the family changes these places and nothing else, and the program stays right
        got = s.request("rename", file, newName="fresh", **at)
        if not isinstance(got, dict) or "changes" not in got:
            cases.holds(f"rename at {label}", False, got)
            continue
        cases.same(f"rename at {label}", sorted(lined(e["range"]) for e in got["changes"][s.uri(file)]), want)
        changed = check.apply_edits(FAMILIES, got["changes"][s.uri(file)])
        cases.same(f"messages after the rename at {label}", messages(s.show(file, changed)), [])
        s.put(file, FAMILIES)
    s.stop()
    return cases.finish()


# ------------------------------------------------------------------ edits: imports, fixes, ranges

FIXES = [
    # (name, text, message, title, text after the edit; None: no such action)
    ("a typing error in a using line",
     "using cres.collections.Mapp;\n\ni32 main(string[] args) {\n    return 0;\n}\n", "Mapp", "Change to 'cres.collections.Map'",
     "using cres.collections.Map;\n\ni32 main(string[] args) {\n    return 0;\n}\n"),
    ("a using line that names the wrong package",
     "using cres.io.Map;\n\ni32 main(string[] args) {\n    Map<i32, i32> m = new Map<i32, i32>();\n    return cast<i32>(m.length());\n}\n",
     "cres.io.Map", "Change to 'cres.collections.Map'",
     "using cres.collections.Map;\n\ni32 main(string[] args) {\n    Map<i32, i32> m = new Map<i32, i32>();\n    return cast<i32>(m.length());\n}\n"),
    ("a call as the only statement of an if",
     "class A {\npublic:\n    static i32 f() { return 1; }\n}\n\ni32 main(string[] args) {\n    if (args.length == 0) A::f();\n    return 0;\n}\n",
     "", "Add 'discard'",
     "class A {\npublic:\n    static i32 f() { return 1; }\n}\n\ni32 main(string[] args) {\n    if (args.length == 0) discard A::f();\n    return 0;\n}\n"),
    ("a call behind else",
     "class A {\npublic:\n    static i32 f() { return 1; }\n}\n\ni32 main(string[] args) {\n    if (args.length == 0) {\n        return 1;\n    } else A::f();\n    return 0;\n}\n",
     "", "Add 'discard'",
     "class A {\npublic:\n    static i32 f() { return 1; }\n}\n\ni32 main(string[] args) {\n    if (args.length == 0) {\n        return 1;\n    } else discard A::f();\n    return 0;\n}\n"),
    ("a call in the head of a for",
     "class A {\npublic:\n    static i32 f() { return 1; }\n}\n\ni32 main(string[] args) {\n    for (i32 i = 0; i < 3; A::f()) {\n        i++;\n    }\n    return 0;\n}\n",
     "", "Add 'discard'", None),
    ("unreachable code in a case",
     "i32 main(string[] args) {\n    i64 n = args.length;\n    switch (n) {\n        case 1:\n            return 1;\n            print(\"never\");\n        default:\n"
     "            break;\n    }\n    return 0;\n}\n",
     "", "Remove unreachable code",
     "i32 main(string[] args) {\n    i64 n = args.length;\n    switch (n) {\n        case 1:\n            return 1;\n        default:\n"
     "            break;\n    }\n    return 0;\n}\n"),
]

IMPORTS = [
    # (name, text, text after source.organizeImports)
    ("a type that only a placeholder uses",
     "using cres.collections.Map;\nusing geo.Point;\n\ni32 main(string[] args) {\n    print($\"{Point::origin().x}\");\n    return 0;\n}\n",
     "using geo.Point;\n\ni32 main(string[] args) {\n    print($\"{Point::origin().x}\");\n    return 0;\n}\n"),
    ("a type that a placeholder in a placeholder uses",
     "using geo.Point;\n\ni32 main(string[] args) {\n    print($\"{$\"<{Point::origin().x}>\"}\");\n    return 0;\n}\n", None),
    ("a line with a message", "using geo.Pont;\n\ni32 main(string[] args) {\n    return 0;\n}\n", None),
    ("a type that an inactive branch uses",
     "using geo.Point;\n\ni32 main(string[] args) {\n    #if release\n    print(Point::origin().x.toString());\n    #endif\n    return 0;\n}\n", None),
    ("the name in a text is no use",
     "using geo.Point;\n\ni32 main(string[] args) {\n    print(\"Point\"); // Point\n    return 0;\n}\n",
     "\ni32 main(string[] args) {\n    print(\"Point\"); // Point\n    return 0;\n}\n"),
    ("the lines in order",
     "using geo.Point;\nusing cres.collections.Map;\n\ni32 main(string[] args) {\n    Map<i32, Point> m = new Map<i32, Point>();\n    return cast<i32>(m.length());\n}\n",
     "using cres.collections.Map;\nusing geo.Point;\n\ni32 main(string[] args) {\n    Map<i32, Point> m = new Map<i32, Point>();\n    return cast<i32>(m.length());\n}\n"),
]


def edits(check, crescc, work):
    """T-2.6, T-2.15 and T-2.19."""
    cases = Cases("fixes, imports, ranges")
    s = Session(check, crescc, work)
    whole = {"start": {"line": 0, "character": 0}, "end": {"line": 200, "character": 0}}
    for number, (name, text, part, title, after) in enumerate(FIXES):
        file = f"fix{number}.cres"
        diagnostics = [d for d in s.show(file, text) if part in d["message"]]
        cases.holds(f"{name}: a message", len(diagnostics) == 1, diagnostics)
        found = s.request("codeAction", file, range=whole, context={"diagnostics": diagnostics, "only": ["quickfix"]}) or []
        hit = [a for a in found if a["title"] == title] if isinstance(found, list) else found
        if after is None:
            cases.same(f"no fix: {name}", hit, [])
            continue
        if not hit:
            cases.holds(f"fix: {name}", False, [a["title"] for a in found])
            continue
        fixed = check.apply_edits(text, check.action_edits(hit[0], s.uri(file)))
        cases.same(f"text after the fix: {name}", fixed, after)
        cases.same(f"messages after the fix: {name}", messages(s.show(file, fixed)), [])

    project(s, "imports", "imports")
    s.write("imports/src/geo/Geo.cres", GEO)
    file = "imports/src/main.cres"
    for name, text, after in IMPORTS:
        before = messages(s.show(file, text))
        found = s.request("codeAction", file, range=whole, context={"diagnostics": [], "only": ["source.organizeImports"]}) or []
        changed = check.apply_edits(text, check.action_edits(found[0], s.uri(file))) if found else text
        cases.same(f"imports: {name}", changed, after or text)
        cases.same(f"messages after organizing: {name}", [m[2] for m in messages(s.show(file, changed))], [m[2] for m in before])

    # Ranges one after the other give the same as the whole, with CRLF, too
    options = {"tabSize": 4, "insertSpaces": True}
    samples = ["i32 x;\n\n", "i32 x;\n\n\n", "class A {\n\n\ni32 x;\n\n\n}\n\n\n", "class A {\ni32 f() {\nreturn 1;\n}\n\n\n\n   i32 y;\n}\n",
               "// one\n\n\n\n// two\n"]
    for number, sample in enumerate(samples):
        for eol in ("\n", "\r\n"):
            text = sample.replace("\n", eol)
            file = f"range{number}{len(eol)}.cres"
            s.put(file, text)
            full = check.apply_edits(text, s.request("formatting", file, options=options))
            lines = text.count("\n")
            for split in range(lines + 1):
                got = text
                for start, end in ((split, lines + 1), (0, split)):
                    s.put(file, got)
                    rng = {"start": {"line": start, "character": 0}, "end": {"line": end, "character": 0}}
                    got = check.apply_edits(got, s.request("rangeFormatting", file, range=rng, options=options))
                cases.same(f"ranges split at line {split} of {text!r}", got, full)

    # A text that cannot be split into tokens stays; another syntax error does not matter
    for name, text, after in [("open text", "class A {\nstring s = \"abc;\ni32 x;\n}\n", None),
                              ("open comment", "class A {\ni32 x; /*\n}\n", None),
                              ("missing expression", "class A {\ni32 x = ;\n}\n", "class A {\n    i32 x =;\n}\n")]:
        s.put("broken.cres", text)
        for method, more in (("formatting", {}), ("rangeFormatting", {"range": whole})):
            got = s.request(method, "broken.cres", options=options, **more)
            cases.same(f"{method} of a text with an error: {name}",
                       check.apply_edits(text, got) if isinstance(got, list) else got, after or text)
    s.stop()
    return cases.finish()


# ------------------------------------------------------------------ completion and signature help

WRITING = """enum Color {
    Red,
    Mix(i32 r, i32 g)
}

class Point {
public:
    i32 x = 1;
    static const i32 N = 3;
    constructor(i32 x) { this.x = x; }
    constructor(i32 x, i32 more) { this.x = x + more; }
    i32 sum(i32 a) { return x + a; }
    i32 sum(i32 a, i32 b) { return x + a + b; }
    static Point origin() { return new Point(0); }
protected:
    i32 half = 2;
    void hidden() { }
private:
    i32 secret = 3;
}

class Sub : Point {
public:
    constructor() : base(1) { }
    i32 two(i32 k) { return %s; }
}

class Box<T> {
public:
    T value;
    constructor(own T value, i32 count) { this.value = value; }
}

class Tool {
public:
    static i32 take(Func<i32, i32> f, i32 n) { return f(n); }
    static i32 pair(string s, i32 n) { return n; }
}

i32 main(string[] args) {
    Point p = new Point(1);
    Point? q = p;
    i32[] v = [1, 2];
    Color c = Color::Red;
    %s
    return 0;
}
"""


def writing(statement, inner="1"):
    return WRITING % (inner, statement)


# (name, text, names that are offered, names that are not); None: nothing at all is offered
COMPLETION = [
    ("behind .", writing("discard p.@@;"), ["x", "sum"], ["half", "secret", "origin", "N", "p", "while"]),
    ("behind ?.", writing("discard q?.@@;"), ["x", "sum"], ["p", "while"]),
    ("behind ?. before a call", writing("discard q?.@@sum(1);"), ["x", "sum"], ["p", "while"]),
    ("behind a static call", writing("discard Point::origin().@@;"), ["x", "sum"], ["p"]),
    ("behind a cast", writing("discard cast<i64>(5).@@;"), ["abs", "toString"], ["p"]),
    ("behind new", writing("discard new Point(1).@@;"), ["x", "sum"], ["p"]),
    ("behind a text", writing('discard "abc".@@;'), ["length", "contains"], ["p"]),
    ("behind base", writing("discard 1;", "base.@@"), ["x", "sum", "half", "hidden"], ["secret", "p", "two"]),
    ("dot on the next line", writing("discard p\n        .@@;"), ["x", "sum"], ["p"]),
    ("chain over two lines", writing("discard v.seq()\n        .@@;"), ["map", "filter"], ["p"]),
    ("white space around the dot", writing("discard p . @@;"), ["x", "sum"], ["p"]),
    ("a statement on the next line", writing("p.@@\n    v.push(1);"), ["x", "sum"], ["push", "p"]),
    ("lambda in a chain", writing("discard v.seq().map((i32 elem) => @@).toVector();"), ["elem", "p", "v"], []),
    ("lambda in a chain, further on", writing("discard v.seq().map((i32 elem) => elem + @@elem).toVector();"), ["elem", "p", "v"], []),
    ("block of a lambda in a chain", writing("v.seq().forEach((i32 elem) => { @@ });"), ["elem", "p", "while"], []),
    ("member of the parameter of a lambda", writing("discard v.seq().map((i32 elem) => elem.@@).toVector();"), ["abs", "toString"], ["elem", "p"]),
    ("lambda as an argument", writing("discard Tool::take((i32 elem) => @@, 1);"), ["elem", "p"], []),
    ("behind a lambda", writing("discard Tool::take((i32 elem) => elem, @@1);"), ["p"], ["elem"]),
    ("bindings of a case", writing("switch (c) {\n        case Mix(ma, mb): @@\n            break;\n        default:\n            break;\n    }"),
     ["ma", "mb", "p"], []),
    ("another case", writing("switch (c) {\n        case Mix(ma, mb):\n            break;\n        default:\n            @@break;\n    }"), ["p"], ["ma", "mb"]),
    ("the variable whose value is written", writing("i32 fresh = @@;"), ["p"], ["fresh"]),
    ("behind its declaration", writing("i32 fresh = 1; @@"), ["p", "fresh"], []),
    ("in a for", writing("for (i32 i = 0; i < 3; i++) { @@ }"), ["i", "p"], []),
    ("behind a for", writing("for (i32 i = 0; i < 3; i++) { } @@"), ["p"], ["i"]),
    ("in a for over a vector", writing("for (i32 e : v) { @@ }"), ["e", "p"], []),
    ("the vector of a for", writing("for (i32 e : @@v) { }"), ["p", "v"], ["e"]),
    ("in a catch", writing("try { print(\"\"); } catch (Exception ex) { @@ }"), ["ex", "p"], []),
    ("parts of a tuple", writing("(i32 ta, i32 tb) = (1, 2); @@"), ["ta", "tb", "p"], []),
    ("in a placeholder", writing('print($"a {p.@@x}");'), ["x", "sum"], ["p"]),
    ("in the text of an interpolation", writing('print($"a @@ {p.x}");'), None, None),
    ("in a line comment", writing("// p.@@"), None, None),
    ("in a block comment", writing("/* @@ */"), None, None),
    ("in a text", writing('discard "p.@@";'), None, None),
    ("in a number", writing("discard 12@@;"), None, None),
    ("in a directive", writing("\n    #if deb@@ug\n    #endif"), None, None),
    ("in an inactive branch", writing("\n    #if release\n    p.@@\n    #endif"), None, None),
    ("static members", writing("discard Point::@@;"), ["N", "origin"], ["x", "sum", "constructor"]),
    ("static members of a number", writing("discard i32::@@;"), ["parse", "tryParse", "MIN", "MAX"], ["p"]),
    ("static members of string", writing("discard string::@@;"), ["join"], ["p"]),
    ("variants", writing("discard Color::@@;"), ["Red", "Mix"], ["p"]),
    ("a package", writing("discard new cres.@@;"), ["collections", "io"], ["p", "while"]),
    ("types of a package", writing("discard new cres.collections.@@;"), ["Map", "Set"], ["p", "while"]),
    ("a package in a using line", "using cres.col@@;\n\n" + GOOD, ["collections", "io"], ["while"]),
    ("types in a using line with an alias", "using P = cres.collections.@@;\n\n" + GOOD, ["Map", "Set"], ["while"]),
    ("names", writing("@@"), ["p", "q", "v", "c", "args", "Point", "Color", "while", "switch", "discard", "virtual", "override", "as", "nodiscard", "where", "handle"], ["x", "sum"]),
]

# (name, text, chosen signature, number of the parameter)
SIGNATURES = [
    ("first argument", writing("discard p.sum(@@1);"), "sum(i32 a)", 0),
    ("the overload of the checked call", writing("discard p.sum(1, @@2);"), "sum(i32 a, i32 b)", 1),
    ("the first overload with enough parameters", writing("discard p.sum(1, @@);"), "sum(i32 a, i32 b)", 1),
    ("a comma in a text", writing('discard Tool::pair("a, b, (", @@1);'), "pair(string s, i32 n)", 1),
    ("a comma in type arguments", "using cres.collections.Map;\n\n" + writing("discard Tool::pair(new Map<i32, i32>().length().toString(), @@1);"),
     "pair(string s, i32 n)", 1),
    ("a comment with a bracket", writing("discard Tool::pair( /* ( , */ \"\", @@1);"), "pair(string s, i32 n)", 1),
    ("a lambda as an argument", writing("discard Tool::take((i32 a) => a, @@1);"), "take(Func<i32, i32> f, i32 n)", 1),
    ("new", writing("discard new Point(1, @@2);"), "Point(i32 x, i32 more)", 1),
    ("new of a generic class", writing('discard new Box<string>("", @@1);'), "i32 count)", 1),
    ("base", WRITING.replace("base(1)", "base(@@1)") % ("1", ""), "Point(i32 x)", 0),
    ("a method of the base class", writing("discard 1;", "base.sum(@@k)"), "sum(i32 a)", 0),
    ("behind ?.", writing("discard q?.sum(@@1);"), "sum(i32 a)", 0),
    ("a variant", writing("c = Color::Mix(1, @@2);"), "Color::Mix(i32 r, i32 g)", 1),
    ("a method of a text", writing('discard "abc".substring(0, @@1);'), "substring(", 1),
    ("the inner call", writing("discard p.sum(p.sum(1, @@2));"), "sum(i32 a, i32 b)", 1),
    ("behind the inner call", writing("discard p.sum(p.sum(1, 2), @@3);"), "sum(i32 a, i32 b)", 1),
    ("a statement on the next line", writing("p.sum(@@\n    print(\"\");"), "sum(i32 a)", 0),
    ("the parameters of a declaration", WRITING.replace("i32 two(i32 k)", "i32 two(@@i32 k)") % ("1", ""), None, None),
    ("a bracket around an expression", writing("discard (1 + @@2);"), None, None),
    ("a condition", writing("if (@@p.x == 1) { }"), None, None),
]


def write(check, crescc, work):
    """T-2.11 and T-2.12."""
    cases = Cases("completion and signature help")
    s = Session(check, crescc, work)
    for name, text, offered, others in COMPLETION:
        got = s.at("completion", "write.cres", text)
        items = got if isinstance(got, list) else (got or {}).get("items")
        labels = [i["label"] for i in items] if items is not None else got
        if offered is None:
            cases.same(f"nothing is offered: {name}", labels, [])
            continue
        missing = [n for n in offered if n not in labels]
        wrong = [n for n in others if n in labels]
        cases.holds(f"offered: {name}", not missing and not wrong, {"missing": missing, "wrong": wrong, "all": labels[:12]})
    for name, text, label, number in SIGNATURES:
        got = s.at("signatureHelp", "write.cres", text)
        if label is None:
            cases.holds(f"no signature: {name}", not got or not got.get("signatures"), got)
            continue
        if not got or not got.get("signatures"):
            cases.holds(f"signature: {name}", False, got)
            continue
        chosen = got["signatures"][got.get("activeSignature", 0)]["label"]
        cases.holds(f"signature: {name}", label in chosen and got.get("activeParameter") == number, (chosen, got.get("activeParameter")))
    s.stop()
    return cases.finish()


# ------------------------------------------------------------------ hints, highlighting, hierarchy, symbols

HINTS = [
    # (name, statement, hints as (word before or behind the hint, label))
    ("a chain", "i32 a = v.seq().map((i32 e) => e + 1).sum();", []),
    ("a chain with a vector", "i32[] a = v.seq().filter((i32 e) => e > 1).toVector();", []),
    ("max", "i32? a = v.seq().max();", []),
    ("sorted", "i32[] a = v.seq().sorted().toVector();", []),
    ("join", "string a = v.seq().map((i32 e) => e.toString()).join(\"\");", []),
    ("a range", "i64 a = Seq::range(0, 3).sum();", []),
    ("a built-in method", 'string a = "abc".substring(0, 1);', ["start:", "end:"]),
    ("a negative number", "i32 a = K::z(-1, 2.5);", ["n:", "f:"]),
    ("a negative fraction", "i32 a = K::z(k, -2.5);", ["f:"]),
    ("no literal", "i32 a = K::z(k + 1, -g);", []),
    ("var", "var a = v.seq().map((i32 e) => e + 1).toVector();", [": i32[]"]),
]

HINT_TEXT = """class K {
public:
    static i32 z(i32 n, f64 f) { return n; }
}

i32 main(string[] args) {
    i32[] v = [1, 2];
    i32 k = 1;
    f64 g = 1.5;
    %s
    return k;
}
"""


def shown(check, crescc, work):
    """T-2.6 and T-2.16 to T-2.18."""
    cases = Cases("hints, highlighting, hierarchy, symbols")
    s = Session(check, crescc, work)
    for name, statement, want in HINTS:
        text = HINT_TEXT % statement
        cases.same(f"hints, {name}: the sample", messages(s.show("hints.cres", text)), [])
        line = text.split("\n").index("    " + statement)
        rng = {"start": {"line": line, "character": 0}, "end": {"line": line + 1, "character": 0}}
        got = [h["label"] for h in s.request("inlayHint", "hints.cres", range=rng) or []]
        cases.same(f"hints, {name}", got, want)

    project(s, "names", "names")
    s.write(NAMES_GEO, GEO)
    cases.same("the sample", messages(s.show(NAMES_MAIN, NAMES)), [])
    got = check.decode_tokens(s.request("semanticTokens/full", NAMES_MAIN)["data"], s.legend)
    kinds = {(line, col): (length, kind, mods) for line, col, length, kind, mods in got}
    cases.same("tokens at a place once", len(kinds), len(got))
    for needle, word, nth, kind, mods in [
        ("i32 main(", "main", 0, "function", {"declaration"}),
        ("using geo.Point", "Point", 0, "class", set()),
        ("using Tone", "Tone", 0, "enum", None),
        ("using Tone", "Color", 0, "enum", set()),
        ("Tone t = ", "Tone", 0, "enum", set()),
        ("case Red:", "Red", 0, "enumMember", None),
        ("case Mix(m", "Mix", 0, "enumMember", None),
        ("case Mix(m", "m", 0, "variable", {"declaration"}),
        ("(m + n)", "n", 0, "variable", set()),
        ("class Box<T>", "T", 0, "typeParameter", {"declaration"}),
        ("T value;", "T", 0, "typeParameter", set()),
        ("own T value", "T", 0, "typeParameter", set()),
        ("T same(own T other)", "T", 1, "typeParameter", set()),
        ("(i32 e) =>", "e", 0, "parameter", {"declaration"}),
        ("=> e + k", "e", 0, "parameter", set()),
        ("=> e + k", "k", 0, "variable", set()),
        ("i32[Quad::LEN]", "LEN", 0, "property", None),
    ]:
        place = spot(NAMES, needle, word, nth)
        token = kinds.get(place)
        ok = token is not None and token[:2] == (len(word), kind) and (mods is None or token[2] == mods)
        cases.holds(f"token {word} at {needle!r}", ok, (token, (kind, mods)))
    # every token is a name of the source
    lines = NAMES.split("\n")
    for line, col, length, kind, _ in got:
        word = lines[line][col:col + length]
        cases.holds(f"token at {line}:{col}", re.fullmatch(r"\w+", word) is not None, (word, kind))

    # The call hierarchy opens at constructors, new, destructor and main
    def prepared(file, text, needle, word, nth=0):
        line, col = spot(text, needle, word, nth)
        got = s.request("prepareCallHierarchy", file, position={"line": line, "character": col})
        return got if isinstance(got, list) else []

    def called(item, direction):
        answer = s.client.request(f"callHierarchy/{direction}Calls", {"item": item})
        key = "from" if direction == "incoming" else "to"
        return sorted(c[key]["name"] for c in answer.get("result") or [])

    s.put(NAMES_GEO, GEO)
    for name, file, text, needle, word, incoming, outgoing in [
        ("a constructor", NAMES_MAIN, NAMES, "constructor(i32 side)", "constructor", ["main"], ["Point.constructor"]),
        ("new", NAMES_MAIN, NAMES, "new Quad(3)", "Quad", ["main"], ["Point.constructor"]),
        ("a constructor that base(...) calls", NAMES_GEO, GEO, "constructor(i32 x)", "constructor", ["Point.origin", "Quad.constructor"], []),
        ("a destructor", NAMES_MAIN, NAMES, "destructor()", "destructor", [], None),
        ("main", NAMES_MAIN, NAMES, "i32 main(", "main", [], None),
        ("a method", NAMES_MAIN, NAMES, "q.area(2)", "area", ["main"], []),
    ]:
        items = prepared(file, text, needle, word)
        if len(items) != 1:
            cases.holds(f"call hierarchy at {name}", False, items)
            continue
        cases.same(f"incoming calls, {name}", called(items[0], "incoming"), incoming)
        out = called(items[0], "outgoing")
        if outgoing is not None:
            cases.same(f"outgoing calls, {name}", out, outgoing)
        if word == "main":
            cases.holds("outgoing calls, main", {"Quad.constructor", "Quad.area"} <= set(out), out)

    # Symbols: the same with a syntax error, no empty names, a child inside its parent
    def tree(items, parent=None):
        out = []
        for item in items or []:
            start, end = item["range"]["start"], item["range"]["end"]
            inner = item["selectionRange"]
            place = lambda p: (p["line"], p["character"])
            fits = place(start) <= place(inner["start"]) <= place(inner["end"]) <= place(end)
            if parent:
                fits = fits and place(parent["start"]) <= place(start) and place(end) <= place(parent["end"])
            cases.holds(f"range of the symbol {item['name']}", fits, item)
            cases.holds("name of a symbol", item["name"] != "", item)
            out.append((item["name"], tree(item.get("children"), item["range"])))
        return out
    want = [("Box", [("value", []), ("constructor", []), ("same", [])]),
            ("Quad", [("LEN", []), ("constructor", []), ("destructor", []), ("area", [])]), ("main", [])]
    cases.same("symbols", tree(s.request("documentSymbol", NAMES_MAIN)), want)
    broken = NAMES.replace("return other;", "return ;;").replace("i32 k = q.area(2);", "i32 k = q.;")
    s.put(NAMES_MAIN, broken)
    cases.same("symbols with syntax errors", tree(s.request("documentSymbol", NAMES_MAIN)), want)
    s.put(NAMES_MAIN, NAMES[:NAMES.index("i32 k = ")])
    cases.same("symbols of a text that ends early", tree(s.request("documentSymbol", NAMES_MAIN)), want)
    s.put(NAMES_MAIN, "class A {\n    i32 ;\n    i32 b;\n}\n\nclass {\n    i32 c;\n}\n\nenum E { }\n")
    got = tree(s.request("documentSymbol", NAMES_MAIN))
    cases.holds("symbols without the ones that have no name", ("A", [("b", [])]) in got, got)
    s.stop()
    return cases.finish()


# ------------------------------------------------------------------ highlighting in VS Code

GRAMMAR = [
    # (text, scope, what has the scope)
    ("extern(\"z\") handle Stream(close);", "storage.type", ["extern", "handle"]),
    ("i32 handle = 1;", "storage.type", []),
    ("0b101 + 1i32 + 0xFF + 1_000 + 1.5e3", "constant.numeric", ["0", "1", "0xFF", "1_000", "1.5e3"]),
    ("1e10 + 1.5f64", "constant.numeric", ["1", "1.5"]),
    ("t.0.1", "constant.numeric", ["0", "1"]),
    ("'a' '\\n' '\\u00E9' '\\u{1F600}'", "string.quoted.single", ["'a'", "'\\n'", "'\\u00E9'", "'\\u{1F600}'"]),
    ("'\\q'", "string.quoted.single", []),
    ("'\\u12'", "string.quoted.single", []),
    ("'ab'", "string.quoted.single", []),
]


def scopes(grammar, text, prefix):
    """What the patterns of the grammar match at the top level: at each place the pattern that
    starts first, as TextMate does; begin/end pairs reach to their end."""
    def flat(patterns):
        for p in patterns:
            if "include" in p:
                yield from flat(grammar["repository"][p["include"][1:]]["patterns"])
            else:
                yield p
    rules = list(flat(grammar["patterns"]))
    out = []
    at = 0
    while at <= len(text):
        best = None
        for rule in rules:
            m = re.compile(rule.get("match") or rule["begin"]).search(text, at)
            if m and (best is None or m.start() < best[1].start()):
                best = (rule, m)
        if best is None:
            break
        rule, m = best
        end = m.end()
        if "begin" in rule:
            close = re.compile(rule["end"]).search(text, m.end())
            end = close.end() if close else len(text)
        if rule.get("name", "").startswith(prefix):
            out.append(text[m.start():end])
        for number, c in rule.get("captures", rule.get("beginCaptures", {})).items():
            if c.get("name", "").startswith(prefix):
                out.append(m[int(number)])
        at = max(end, at + 1)
    return out


def grammar(check):
    """The TextMate grammar of the VS Code extension: numbers, characters and handles as the lexer
    reads them."""
    cases = Cases("highlighting in VS Code")
    data = json.loads((check.ROOT / "editors/vscode/syntaxes/cres.tmLanguage.json").read_text(encoding="utf-8"))
    for text, scope, want in GRAMMAR:
        cases.same(f"{scope} in {text}", scopes(data, text, scope), want)
    return cases.finish()


GROUPS = {"protocol": protocol, "names": names, "rename": rename, "families": families, "edits": edits, "write": write, "shown": shown}


def run(check, crescc, only=None):
    """All groups, or the ones named in only."""
    done = [grammar(check)] if not only or "grammar" in only else []
    for name, group in GROUPS.items():
        if only and name not in only:
            continue
        with tempfile.TemporaryDirectory(prefix="cres-lsp-") as tmp:
            done.append(group(check, crescc, Path(tmp)))
    print("crescc lsp: " + ", ".join(done))
