"""Orakel für `check.py lsp-fuzz` (M60): Antworten des Sprachservers gegen Prüfungen außerhalb des
Servers.

Je Anfrage, die `lsp-fuzz` an einer zufälligen Stelle stellt, prüft `Oracles.request`:

  alle         der inkrementelle Server antwortet wie einer mit CRES_LSP_FULL=1; eine Antwort ist
               ein Ergebnis oder einer der erlaubten Fehler (keine umbenennbare Stelle, unpassende
               Parameter)
  rename       die Änderungen ersetzen genau den alten Namen durch den neuen; angewandt urteilt
               `crescc diagnose` wie vorher (dieselben Regeln in denselben Zeilen), und ein
               angenommenes Programm gibt in `cresi` dasselbe aus. Der neue Name ist frisch oder
               einer, den die Datei schon hat: Dann lehnt der Server ab, oder nichts ändert sich
  formatting   derselbe Syntaxbaum wie vorher (`crescc ast` ohne Stellen), dasselbe Ergebnis wie
               `crescc fmt`, und ein zweites Formatieren ändert nichts
  rangeFormatting  derselbe Syntaxbaum wie vorher
  definition, references, documentHighlight, implementation
               zueinander passend: die Definition steht unter den Referenzen, jede Referenz
               führt per definition zur selben Definition und hat dieselben Referenzen, die
               Hervorhebungen sind die Referenzen derselben Datei; jede Stelle ist ein Name
  Typhierarchie  Obertypen und Untertypen wie `basis` und `import` in `crescc defs`
  Aufrufhierarchie  symmetrisch: wer f aufruft, hat f unter seinen ausgehenden Aufrufen und
               umgekehrt
  workspace/symbol  jeder eigene Typ aus `crescc defs` wird unter seinem Namen gefunden
  semanticTokens/range  der passende Ausschnitt von semanticTokens/full

Die Prüfungen über die Kommandozeile laufen nur auf Texten ohne Syntaxfehler.
"""

import random
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
WORD = re.compile(r"\b[A-Za-z_][A-Za-z_0-9]*\b")
ALLOWED_ERRORS = (-32803, -32602, -32601)
SLOW = 15.0     # Sekunden für eine Anfrage an den inkrementellen Server (mal CRES_CHECK_TIME_SCALE)
RUN = 10.0      # Sekunden für ein Programm vor dem Umbenennen; längere Programme laufen nicht mit
SLOW_RENAME = 45.0  # Umbenennen prüft das Projekt bis zu zweimal ganz neu; in der CI teilen sich viele Server die Kerne

# Gewichte der Anfragen (Summe beliebig). Anfragen an einer Stelle bekommen eine Position auf
# einem Namen (meist) oder eine beliebige.
REQUESTS = [
    ("textDocument/hover", 6), ("textDocument/definition", 8), ("textDocument/completion", 5),
    ("textDocument/signatureHelp", 3), ("textDocument/references", 8), ("textDocument/documentHighlight", 4),
    ("textDocument/prepareRename", 3), ("textDocument/rename", 10), ("textDocument/formatting", 5),
    ("textDocument/rangeFormatting", 4), ("textDocument/implementation", 4),
    ("textDocument/prepareCallHierarchy", 5), ("textDocument/prepareTypeHierarchy", 5),
    ("workspace/symbol", 4), ("textDocument/semanticTokens/full", 3), ("textDocument/semanticTokens/range", 4),
    ("textDocument/documentSymbol", 3), ("textDocument/inlayHint", 3), ("textDocument/codeAction", 3),
]


def pick_request(rng):
    total = sum(w for _, w in REQUESTS)
    x = rng.random() * total
    for name, w in REQUESTS:
        x -= w
        if x < 0:
            return name
    return REQUESTS[-1][0]


def line_starts(text):
    starts = [0]
    for line in text.split("\n"):
        starts.append(starts[-1] + len(line) + 1)
    return starts


def units(line_text, col):
    """Spalte in Codepunkten als Spalte in UTF-16-Einheiten."""
    return len(line_text[:col].encode("utf-16-le")) // 2


def to_cp(line_text, unit_col):
    n = 0
    for i, ch in enumerate(line_text):
        if n >= unit_col:
            return i
        n += 2 if ord(ch) > 0xFFFF else 1
    return len(line_text)


def name_tokens(text):
    """(Offset, Name) aller Namen außerhalb von Kommentaren und Literalen."""
    import variants as va
    out = []
    i = 0
    for kind, tok in va.scan(text):
        if kind == "name":
            out.append((i, tok))
        i += len(tok)
    return out


def position(text, offset):
    starts = line_starts(text)
    lo, hi = 0, len(starts) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if starts[mid] <= offset:
            lo = mid
        else:
            hi = mid - 1
    line = lo
    rows = text.split("\n")
    col = offset - starts[line]
    return {"line": line, "character": units(rows[line] if line < len(rows) else "", col)}


def range_text(text, rng):
    rows = text.split("\n")

    def off(p):
        if p["line"] >= len(rows):
            return len(text)
        starts = line_starts(text)
        return starts[p["line"]] + to_cp(rows[p["line"]], p["character"])
    return text[off(rng["start"]):off(rng["end"])]


def locations(result):
    """Ergebnis von definition/implementation/references als Menge (uri, Zeile, Spalte, Endzeile, Endspalte)."""
    if result is None:
        return set()
    if isinstance(result, dict):
        result = [result]
    out = set()
    for loc in result:
        uri = loc.get("uri") or loc.get("targetUri")
        r = loc.get("range") or loc.get("targetSelectionRange") or loc.get("targetRange")
        out.add((uri, r["start"]["line"], r["start"]["character"], r["end"]["line"], r["end"]["character"]))
    return out


def decode(data):
    out = []
    line = col = 0
    for i in range(0, len(data), 5):
        dl, dc, length, kind, mods = data[i:i + 5]
        line += dl
        col = dc if dl else col + dc
        out.append((line, col, length, kind, mods))
    return out


class Oracles:
    """Prüft Antworten für eine Folge. ck ist das Modul check.py (run, syntax_dump, apply_edits,
    file_uri, uri_path, STD, LspFinding, ERROR_LINE, DIAGNOSTIC)."""

    def __init__(self, ck, crescc, scratch, seq):
        self.ck = ck
        self.crescc = crescc
        self.scratch = scratch
        self.seq = seq           # die Folge: fast, full, texts (Pfad -> Text), set_text(text), path, project
        self.counts = {}

    def note(self, what):
        self.counts[what] = self.counts.get(what, 0) + 1

    def finding(self, msg):
        return self.ck.LspFinding(msg)

    # ------------------------------------------------------------------ helpers

    def ask(self, method, params, compare=True):
        """Antwort des inkrementellen Servers; mit compare auch die des vollen, beide gleich."""
        fast, full = self.seq.fast, self.seq.full
        begin = time.monotonic()
        a = fast.request(method, params)
        took = time.monotonic() - begin
        limit = (SLOW_RENAME if method == "textDocument/rename" else SLOW) * self.ck.TIME_SCALE
        if took > limit:
            raise self.finding(f"{method} took {took:.1f} s (limit {limit} s; params {params!r})")
        if "result" not in a and a.get("error", {}).get("code") not in ALLOWED_ERRORS:
            raise self.finding(f"{method} failed: {a!r} (params {params!r})")
        if compare:
            b = full.request(method, params)
            if a.get("result") != b.get("result") or ("error" in a) != ("error" in b):
                raise self.finding(f"{method} differs from a full check (params {params!r}):\n"
                                   f"  incremental: {str(a.get('result', a.get('error')))[:800]}\n"
                                   f"  full:        {str(b.get('result', b.get('error')))[:800]}")
        return a.get("result")

    def doc(self):
        return {"textDocument": {"uri": self.ck.file_uri(self.seq.path)}}

    def at(self, pos):
        return dict(self.doc(), position=pos)

    def project_copy(self, texts):
        """Schreibt das Programm (eine Datei oder das Projekt) mit den Texten nach scratch; liefert
        den Pfad für die Kommandozeile."""
        target = self.scratch / "prog"
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True)
        if self.seq.project is None:
            p = target / self.seq.path.name
            p.write_text(texts[self.seq.path], encoding="utf-8", newline="")
            return p
        root = self.seq.project
        shutil.copytree(root, target, dirs_exist_ok=True)
        for path, text in texts.items():
            (target / Path(path).relative_to(root)).write_text(text, encoding="utf-8", newline="")
        return target

    def parses(self, text):
        p = self.scratch / ("parse_" + self.seq.path.name)
        p.write_text(text, encoding="utf-8", newline="")
        code, out, err = self.ck.run([str(self.crescc), "ast", "debug,windows", str(p)])
        return code == 0 and not self.ck.ERROR_LINE.search(out + err)

    def diagnose(self, texts):
        prog = self.project_copy(texts)
        code, out, err = self.ck.run([str(self.crescc), "diagnose", str(self.ck.STD), str(prog)])
        if code not in (0, 1):
            raise self.finding(f"crescc diagnose ended with {code}: {(out + err)[-600:]}")
        rows = []
        for line in (out + err).splitlines():
            m = self.ck.DIAGNOSTIC.match(line)
            if m and m[1] == "error":
                rows.append((Path(m[2]).name, int(m[3]), m[5]))
        return sorted(rows)

    def run_interp(self, texts, limit):
        """Führt das Programm mit cresi aus: Exit-Code, Ausgabe, Fehlerausgabe; None, wenn es nach limit
        Sekunden noch läuft."""
        prog = self.project_copy(texts)
        # each run in an empty directory of its own: programs that create files (chapter 13)
        # would otherwise see those of the run before the rename
        work = Path(tempfile.mkdtemp(dir=self.scratch, prefix="run_"))
        try:
            p = subprocess.run([str(self.crescc), "run", "--interp", str(prog)], cwd=work, input=b"",
                               capture_output=True, timeout=limit)
        except subprocess.TimeoutExpired:
            return None
        finally:
            shutil.rmtree(work, ignore_errors=True)
        return (p.returncode, p.stdout.decode("utf-8", "replace").replace("\r\n", "\n"),
                p.stderr.decode("utf-8", "replace").replace("\r\n", "\n"))

    def name_position(self, rng, text):
        toks = name_tokens(text)
        if not toks:
            return None, None
        off, name = rng.choice(toks)
        return position(text, off + rng.randrange(len(name) + 1)), name

    # ------------------------------------------------------------------ entry

    def request(self, rng, text):
        """Eine zufällige Anfrage mit Prüfung. Liefert den Namen der Anfrage."""
        method = pick_request(rng)
        lines = text.split("\n")
        if rng.random() < 0.8:
            pos, _ = self.name_position(rng, text)
        else:
            pos = None
        if pos is None:
            n = rng.randrange(len(lines))
            pos = {"line": n, "character": units(lines[n], rng.randrange(len(lines[n]) + 1))}
        whole = {"start": {"line": 0, "character": 0}, "end": {"line": len(lines), "character": 0}}
        a = rng.randrange(len(lines))
        b = min(len(lines), a + 1 + rng.randrange(12))
        part = {"start": {"line": a, "character": 0}, "end": {"line": b, "character": 0}}
        opts = {"tabSize": 4, "insertSpaces": True}
        self.note("request " + method)
        if method == "textDocument/rename":
            self.rename(rng, text, pos)
        elif method == "textDocument/formatting":
            self.formatting(text)
        elif method == "textDocument/rangeFormatting":
            edits = self.ask(method, dict(self.doc(), range=part, options=opts))
            self.same_tree(text, edits, "rangeFormatting")
        elif method in ("textDocument/definition", "textDocument/references", "textDocument/documentHighlight",
                        "textDocument/implementation"):
            self.navigation(rng, text, pos, method)
        elif method == "textDocument/prepareTypeHierarchy":
            self.type_hierarchy(text, pos)
        elif method == "textDocument/prepareCallHierarchy":
            self.call_hierarchy(pos)
        elif method == "workspace/symbol":
            self.workspace_symbol(rng, text)
        elif method == "textDocument/semanticTokens/range":
            self.tokens_range(part)
        elif method == "textDocument/semanticTokens/full":
            self.ask(method, self.doc())
        elif method in ("textDocument/documentSymbol",):
            self.ask(method, self.doc())
        elif method in ("textDocument/inlayHint", "textDocument/codeAction"):
            self.ask(method, dict(self.doc(), range=whole if rng.random() < 0.5 else part,
                                  context={"diagnostics": []}))
        elif method == "textDocument/references":
            self.ask(method, dict(self.at(pos), context={"includeDeclaration": True}))
        else:
            self.ask(method, self.at(pos))
        return method

    # ------------------------------------------------------------------ rename

    def rename(self, rng, text, pos):
        prep = self.ask("textDocument/prepareRename", self.at(pos))
        if prep is None:
            return
        rngs = prep.get("range", prep) if isinstance(prep, dict) else None
        old = range_text(text, rngs) if rngs and "start" in rngs else None
        all_text = "\n".join(self.seq.texts.values())
        k = rng.randrange(10000)
        new = f"zq{k}{old or 'n'}"
        while new in all_text:
            new += "q"
        if rng.random() < 0.5:
            # ein Name, den es schon gibt: verdeckt, überlädt oder doppelt er etwas, lehnt der
            # Server ab (T-2.14)
            others = sorted({name for _, name in name_tokens(text)} - {old})
            new = rng.choice(others) if others else new
            self.note("rename to an existing name")
        result = self.ask("textDocument/rename", dict(self.at(pos), newName=new))
        if result is None:
            return
        changes = dict(result.get("changes", {}))
        for dc in result.get("documentChanges", []):
            changes.setdefault(dc["textDocument"]["uri"], []).extend(dc["edits"])
        if not changes:
            raise self.finding(f"rename at {pos} to {new}: empty edit after a successful prepareRename {prep!r}")
        texts = dict(self.seq.texts)
        for uri, edits in changes.items():
            path = self.ck.uri_path(uri)
            key = next((p for p in texts if Path(p).resolve() == path), None)
            if key is None:
                if self.seq.project is None or not path.is_file():
                    raise self.finding(f"rename at {pos}: edit of a file outside the program: {uri}")
                key = path
                texts[key] = path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
            before = texts[key]
            for e in edits:
                got = range_text(before, e["range"])
                if e["newText"] != new or (old is not None and got != old) or not NAME.fullmatch(got):
                    raise self.finding(f"rename at {pos} to {new}: edit {e!r} replaces {got!r} "
                                       f"(expected {old!r} -> {new})")
            texts[key] = self.ck.apply_edits(before, edits)
        before_ok = all(self.parses(t) for p, t in self.seq.texts.items() if str(p).endswith(".cres"))
        if not before_ok:
            return
        broken = [Path(p).name for p, t in texts.items() if str(p).endswith(".cres") and not self.parses(t)]
        if broken:
            raise self.finding(f"rename of {old} at {pos} to {new}: {', '.join(broken)} no longer parses")
        if not self.seq.oracle_cli:
            return
        self.note("rename/diagnose")
        d0 = self.diagnose(self.seq.texts)
        d1 = self.diagnose(texts)
        if [(f, l, r) for f, l, r in d0] != [(f, l, r) for f, l, r in d1]:
            raise self.finding(f"rename of {old} at {pos} to {new}: crescc diagnose judges differently:\n"
                               f"  before: {d0[:8]}\n  after:  {d1[:8]}")
        if d0 or not self.seq.runnable:
            return
        start = time.monotonic()
        r0 = self.run_interp(self.seq.texts, RUN)
        took = time.monotonic() - start
        if r0 is None or (old and re.search(r"\b" + re.escape(old) + r"\b", r0[1] + r0[2])):
            return
        self.note("rename/run")
        # the machine is shared: a program that just fits the limit before the rename may take longer
        # after it. Only one that takes many times as long hangs because of the rename
        limit = max(30.0, 10 * took)
        r1 = self.run_interp(texts, limit)
        if r1 is None:
            raise self.finding(f"rename of {old} at {pos} to {new}: cresi still runs after {limit:.0f} s "
                               f"(before the rename: {took:.1f} s)")
        if (r0[0], r0[1]) != (r1[0], r1[1]):
            raise self.finding(f"rename of {old} at {pos} to {new}: cresi prints differently:\n"
                               f"  before: {r0[0]} {r0[1][-400:]!r}\n  after:  {r1[0]} {r1[1][-400:]!r}")

    # ------------------------------------------------------------------ formatting

    def same_tree(self, text, edits, what):
        if not edits or not self.parses(text):
            return None
        new = self.ck.apply_edits(text, edits)
        a = self.scratch / ("fmt_a_" + self.seq.path.name)
        b = self.scratch / ("fmt_b_" + self.seq.path.name)
        a.write_text(text, encoding="utf-8", newline="")
        b.write_text(new, encoding="utf-8", newline="")
        self.note(what + "/tree")
        for symbols in ("debug,windows", "release,linux"):
            ta = self.ck.syntax_dump(self.crescc, symbols, a)
            tb = self.ck.syntax_dump(self.crescc, symbols, b)
            if ta != tb:
                import difflib
                diff = "".join(list(difflib.unified_diff(ta.splitlines(True), tb.splitlines(True), n=1))[:30])
                raise self.finding(f"{what}: the syntax tree changed ({symbols}):\n{diff}")
        return new

    def formatting(self, text):
        opts = {"tabSize": 4, "insertSpaces": True}
        edits = self.ask("textDocument/formatting", dict(self.doc(), options=opts))
        if not self.parses(text):
            return
        new = self.ck.apply_edits(text, edits or [])
        if edits:
            self.same_tree(text, edits, "formatting")
        # dasselbe wie crescc fmt
        f = self.scratch / ("cli_" + self.seq.path.name)
        f.write_text(text, encoding="utf-8", newline="")
        code, out, err = self.ck.run([str(self.crescc), "fmt", str(f)])
        if code == 0:
            cli = f.read_bytes().decode("utf-8").replace("\r\n", "\n")
            self.note("formatting/cli")
            if cli != new:
                import difflib
                diff = "".join(list(difflib.unified_diff(cli.splitlines(True), new.splitlines(True), "crescc fmt", "lsp", n=1))[:30])
                raise self.finding(f"formatting differs from crescc fmt:\n{diff}")
        if new == text:
            return
        # ein zweites Formatieren ändert nichts
        self.seq.set_text(new)
        try:
            again = self.ask("textDocument/formatting", dict(self.doc(), options=opts), compare=False)
            self.note("formatting/idempotent")
            if again and self.ck.apply_edits(new, again) != new:
                raise self.finding(f"formatting is not idempotent: second edits {again[:4]!r}")
        finally:
            self.seq.set_text(text)

    # ------------------------------------------------------------------ navigation

    def is_name(self, loc):
        uri, l1, c1, l2, c2 = loc
        if (l1, c1) == (l2, c2):
            # definition answers with the start of the name alone (an empty range)
            l2, c2 = l1, c1 + 1
        path = self.ck.uri_path(uri)
        key = next((p for p in self.seq.texts if Path(p).resolve() == path), None)
        if key is None:
            return True     # Standardbibliothek oder ungeöffnete Datei: nicht geprüft
        t = range_text(self.seq.texts[key], {"start": {"line": l1, "character": c1}, "end": {"line": l2, "character": c2}})
        return bool(NAME.fullmatch(t)) or t in ("this", "base")

    def navigation(self, rng, text, pos, method):
        defs = locations(self.ask("textDocument/definition", self.at(pos)))
        refs_raw = self.ask("textDocument/references", dict(self.at(pos), context={"includeDeclaration": True}))
        refs = locations(refs_raw)
        if method == "textDocument/implementation":
            impl = locations(self.ask(method, self.at(pos)))
            bad = [x for x in impl if not self.is_name(x)]
            if bad:
                raise self.finding(f"implementation at {pos}: a location that is no name: {bad[:3]}")
            self.note("implementation/names")
            return
        uri = self.ck.file_uri(self.seq.path)
        if method == "textDocument/documentHighlight":
            hl = self.ask(method, self.at(pos)) or []
            mine = {(r[1], r[2], r[3], r[4]) for r in refs if r[0] == uri}
            got = {(h["range"]["start"]["line"], h["range"]["start"]["character"], h["range"]["end"]["line"],
                    h["range"]["end"]["character"]) for h in hl}
            if refs and got != mine:
                raise self.finding(f"documentHighlight at {pos} differs from the references in the file:\n"
                                   f"  highlight:  {sorted(got)[:8]}\n  references: {sorted(mine)[:8]}")
            self.note("highlight/references")
            return
        bad = [x for x in refs | defs if not self.is_name(x)]
        if bad:
            raise self.finding(f"{method} at {pos}: a location that is no name: {bad[:3]}; "
                               f"definition {sorted(defs)[:4]}, references {str(refs_raw)[:600]}")
        if not defs or not refs:
            return
        self.note("definition/references")
        # definition answers with an empty range at the start of the declaration (`class Box` at
        # the column of `class`, a local at its name): a reference on that line at or behind that
        # column is the declaration
        def declares(d, r):
            return d[0] == r[0] and d[1] == r[1] and d[2] <= r[2]
        missing = [d for d in defs if d[0] in {r[0] for r in refs} and not any(declares(d, r) for r in refs)]
        if missing:
            raise self.finding(f"references at {pos} lack the definition {missing[:2]}; references {sorted(refs)[:6]}")
        for r in rng.sample(sorted(refs), min(3, len(refs))):
            if r[0] != uri:
                continue
            p = {"line": r[1], "character": r[2]}
            d2 = locations(self.ask("textDocument/definition", self.at(p), compare=False))
            if all(declares(d, r) for d in d2):
                # a declaration of the same family of methods (an implementation of a method of a
                # mixin or an override): definition answers nothing there or the declaration itself,
                # but its references are the same family
                r2 = locations(self.ask("textDocument/references", dict(self.at(p), context={"includeDeclaration": True}),
                                        compare=False))
                if r2 == refs:
                    continue
            # at the declaration itself definition may answer nothing or itself
            if d2 != defs and not any(declares(d, r) for d in defs):
                raise self.finding(f"definition at the reference {p} (from {pos}) is {sorted(d2)[:3]}, "
                                   f"at the original place {sorted(defs)[:3]}")
            r2 = locations(self.ask("textDocument/references", dict(self.at(p), context={"includeDeclaration": True}),
                                    compare=False))
            if r2 != refs:
                raise self.finding(f"references at the reference {p} differ from those at {pos}:\n"
                                   f"  {sorted(r2)[:6]}\n  {sorted(refs)[:6]}")

    # ------------------------------------------------------------------ hierarchies

    def own_project(self):
        """The root of the project the edited file belongs to: the server answers for it. A library
        under libs/ or a package in a registry has a cres.yaml of its own and is a project of its
        own; None for a single file."""
        if self.seq.project is None:
            return None
        here = Path(self.seq.path).parent
        root = Path(self.seq.project)
        while here != root and root in here.parents and not (here / "cres.yaml").is_file():
            here = here.parent
        return here

    def unit_copy(self, texts):
        """project_copy, pointed at the project of the edited file."""
        prog = self.project_copy(texts)
        own = self.own_project()
        if own is not None and own != Path(self.seq.project):
            prog = prog / own.relative_to(self.seq.project)
        return prog

    def defs(self):
        prog = self.unit_copy(self.seq.texts)
        code, out, err = self.ck.run([str(self.crescc), "defs", str(self.ck.STD), str(prog)])
        if code != 0:
            return None
        types = {}
        cur = None
        for line in out.splitlines():
            m = re.match(r"type \d+ (\S+) (\S+)(.*)$", line)
            if m:
                cur = {"name": m[1].rsplit(".", 1)[-1], "kind": m[2], "own": "project=1" in m[3] or "project=0" not in m[3],
                       "bases": [], "full": m[1]}
                types.setdefault(cur["name"], []).append(cur)
                continue
            if cur is None:
                continue
            s = line.strip()
            if s.startswith("base "):
                cur["bases"].append(re.split(r"[<\s]", s[5:])[0].rsplit(".", 1)[-1])
            elif s.startswith("import "):
                cur["bases"].append(re.split(r"[<\s]", s[7:])[0].rsplit(".", 1)[-1])
        return types

    def type_hierarchy(self, text, pos):
        items = self.ask("textDocument/prepareTypeHierarchy", self.at(pos))
        if not items:
            return
        for item in items[:1]:
            sup = self.ask("typeHierarchy/supertypes", {"item": item}) or []
            sub = self.ask("typeHierarchy/subtypes", {"item": item}) or []
            if not self.seq.oracle_cli or not self.parses(text):
                return
            types = self.defs()
            if types is None:
                return
            name = item["name"].rsplit(".", 1)[-1]
            entries = types.get(name, [])
            if len(entries) != 1 or not entries[0]["own"] or any(len(v) > 1 for v in types.values()
                                                                   if any(t["own"] for t in v)):
                return     # gleichnamige Typen oder einer der Bibliothek: über Namen nicht zuzuordnen
            want_sup = sorted(set(entries[0]["bases"]))
            got_sup = sorted({s["name"].rsplit(".", 1)[-1] for s in sup})
            self.note("typeHierarchy/defs")
            if want_sup != got_sup:
                raise self.finding(f"supertypes of {name}: lsp {got_sup}, crescc defs {want_sup}")
            want_sub = sorted({n for n, v in types.items() for t in v if name in t["bases"]})
            got_sub = sorted({s["name"].rsplit(".", 1)[-1] for s in sub})
            if want_sub != got_sub:
                raise self.finding(f"subtypes of {name}: lsp {got_sub}, crescc defs {want_sub}")

    def call_hierarchy(self, pos):
        items = self.ask("textDocument/prepareCallHierarchy", self.at(pos))
        if not items:
            return
        item = items[0]
        key = item.get("data", {}).get("key", item["name"])

        def same(a, b):
            return a.get("data", {}).get("key", a["name"]) == b.get("data", {}).get("key", b["name"])
        incoming = self.ask("callHierarchy/incomingCalls", {"item": item}) or []
        outgoing = self.ask("callHierarchy/outgoingCalls", {"item": item}) or []
        self.note("callHierarchy/symmetry")
        for call in incoming[:3]:
            back = self.ask("callHierarchy/outgoingCalls", {"item": call["from"]}, compare=False) or []
            if not any(same(c["to"], item) for c in back):
                raise self.finding(f"call hierarchy: {call['from']['name']} calls {item['name']} (incoming), "
                                   f"but its outgoing calls are {[c['to']['name'] for c in back][:8]}")
        for call in outgoing[:3]:
            back = self.ask("callHierarchy/incomingCalls", {"item": call["to"]}, compare=False) or []
            if not any(same(c["from"], item) for c in back):
                raise self.finding(f"call hierarchy: {item['name']} calls {call['to']['name']} (outgoing), "
                                   f"but its incoming calls are {[c['from']['name'] for c in back][:8]}")
        del key

    def workspace_symbol(self, rng, text):
        if not self.seq.oracle_cli or not self.parses(text):
            self.ask("workspace/symbol", {"query": rng.choice(["", "a", "Box", "main"])})
            return
        types = self.defs()
        if not types:
            return
        own = sorted(n for n, v in types.items() if any(t["own"] for t in v) and not n.startswith("$"))
        # defs() looks at the project of the edited file, as the server does
        if not own:
            return
        name = rng.choice(own)
        got = self.ask("workspace/symbol", {"query": name}) or []
        self.note("workspaceSymbol/defs")
        if not any(s["name"].rsplit(".", 1)[-1] == name for s in got):
            raise self.finding(f"workspace/symbol {name!r}: the type from crescc defs is missing: "
                               f"{[s['name'] for s in got][:10]}")

    # ------------------------------------------------------------------ tokens

    def tokens_range(self, part):
        full = self.ask("textDocument/semanticTokens/full", self.doc())
        got = self.ask("textDocument/semanticTokens/range", dict(self.doc(), range=part))
        if not full or got is None:
            return
        s, e = part["start"], part["end"]
        a = decode(full["data"])
        b = decode(got["data"])
        want = [t for t in a if (s["line"], s["character"]) <= (t[0], t[1]) < (e["line"], e["character"])]
        self.note("semanticTokens/range")
        if want != b:
            i = next((i for i, (x, y) in enumerate(zip(want, b)) if x != y), min(len(want), len(b)))
            raise self.finding(f"semanticTokens/range {s['line']}..{e['line']} is no slice of /full "
                               f"({len(b)} tokens, expected {len(want)}; first difference at {i}):\n"
                               f"  range: {b[max(0, i - 1):i + 3]}\n  full:  {want[max(0, i - 1):i + 3]}")


# ---------------------------------------------------------------------- Probe (d)
#
# Umbenennen über den Server gegen `cres-grammar/tools/variants.py rename` über alle
# Konformitätstests:
#
#     python -X utf8 .github/scripts/lsp_oracles.py probe-d [--compiler CRESCC] [--out DIR] [--only TEXT]
#
# variants.py benennt nach dem Namen um (Member überall, Lokale nur ohne Punkt davor), der Server
# nach dem Symbol. Für jeden Namen, den variants.py umbenennt, benennt die Probe ihn über den
# Server an einer noch nicht erfassten Stelle um, bis alle Stellen von variants.py erfasst sind,
# und vergleicht die Mengen der Stellen. Abweichungen werden eingeordnet und nach DIR/probe_d.txt
# geschrieben.


def variants_positions(texts, head=""):
    """{Schlüssel: {Offset: (alter Name, neuer Name)}} der Stellen, die variants.rename_unit ändert,
    oder None, wenn eine Datei nicht parst."""
    import variants as va
    members, local, keep, used = set(), set(), {"main"}, set()
    for text in texts.values():
        tree, collector = va.parse(text)
        if collector.errors or tree is None:
            return None
        m, l, k = va.declared_names(tree)
        members |= m
        local |= l
        keep |= k
        keep |= va.head_words(text, "//")
        used.update(tok for kind, tok in va.scan(text) if kind == "name")
    keep |= va.head_words(head, "#")
    fixed = va.std_names() | keep
    everywhere = members - fixed
    bare = local - members - fixed
    taken = set(used) | fixed
    names = {}
    for name in sorted(everywhere | bare):
        names[name] = va.new_name(name, taken)
        taken.add(names[name])

    def walk(text, base, out):
        prev = ""
        i = 0
        for kind, tok in va.scan(text):
            if kind == "name":
                if tok in everywhere or (prev not in va.SELECTORS and tok in bare):
                    out[base + i] = (tok, names[tok])
            elif kind == "interp" and len(tok) >= 3:
                body = tok[2:-1]
                for start, expr, _spec in va.interp_holes(body):
                    walk(expr, base + i + 2 + start, out)
            if kind not in ("space", "comment"):
                prev = tok
            i += len(tok)
        return out

    return {key: walk(text, 0, {}) for key, text in texts.items()}


def offset_of(text, pos):
    rows = text.split("\n")
    if pos["line"] >= len(rows):
        return len(text)
    return line_starts(text)[pos["line"]] + to_cp(rows[pos["line"]], pos["character"])


def classify(text, off, name):
    """Art der Stelle off (Name name) im Text: hinter Punkt, in $"…", in einer Kopfzeile, sonst."""
    j = off - 1
    while j >= 0 and text[j] in " \t\n":
        j -= 1
    before = text[max(0, j - 1):j + 1]
    if before.endswith(".") or before == "::" or before == "?.":
        return "behind ." if before.endswith(".") and before != "?." else "behind " + before.strip()
    line_start = text.rfind("\n", 0, off) + 1
    if text[line_start:off].lstrip().startswith("//"):
        return "comment"
    return "bare"


def probe_d(crescc, out_dir, only=None):
    import collections
    import json
    import sys
    import tempfile
    here = Path(__file__).resolve()
    root = here.parents[2]
    sys.path.insert(0, str(here.parent))
    sys.path.insert(0, str(root / "cres-grammar" / "tools"))
    import check as ck
    import variants as va
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    units = va.units_of(root / "conformance")
    if only:
        units = [u for u in units if any(only in str(f) for f in u[1])]
    stats = collections.Counter()
    kinds = collections.Counter()
    examples = collections.defaultdict(list)
    started = time.monotonic()
    client = None
    with tempfile.TemporaryDirectory(prefix="cres-probe-d-") as tmp:
        tmp = Path(tmp)
        for n, (head, files) in enumerate(units):
            if client is None or n % 50 == 0:
                if client is not None:
                    try:
                        client.request("shutdown", None)
                        client.notify("exit", None)
                    except Exception:
                        pass
                    client.process.kill()
                client = ck.LspClient(crescc)
                caps = client.request("initialize", {"processId": None, "rootUri": ck.file_uri(tmp), "capabilities": {}})
                legend = caps["result"]["capabilities"]["semanticTokensProvider"]["legend"]["tokenTypes"]
                client.notify("initialized", {})
            work = tmp / f"u{n}"
            if head is not None:
                shutil.copytree(head.parent, work)
                paths = {work / f.relative_to(head.parent): f for f in files}
                head_text = head.read_text(encoding="utf-8")
            else:
                work.mkdir()
                paths = {work / files[0].name: files[0]}
                head_text = ""
            texts = {}
            for w, f in paths.items():
                texts[w] = f.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
                w.write_text(texts[w], encoding="utf-8", newline="")
            label = str((head.parent if head is not None else files[0]).relative_to(root))
            want = variants_positions(texts, head_text)
            if want is None:
                stats["units not parsing"] += 1
                continue
            stats["units"] += 1
            unit_start = time.monotonic()
            try:
                for w, t in texts.items():
                    ck.lsp_open(client, w, t)
                uris = {ck.file_uri(w): w for w in texts}
                # the kind of every name (semanticTokens), to sort the refusals
                token_kind = {}
                for w, t in texts.items():
                    data = client.request("textDocument/semanticTokens/full",
                                          {"textDocument": {"uri": ck.file_uri(w)}}).get("result") or {"data": []}
                    starts = line_starts(t)
                    rows = t.split("\n")
                    for line, col, length, kind, mods in decode(data["data"]):
                        if line < len(rows):
                            token_kind[(w, starts[line] + to_cp(rows[line], col))] = legend[kind]
                using_names = {m for t in texts.values() for m in re.findall(r"^\s*using\s+[\w.]*?(\w+)\s*;", t, re.M)}
                using_names |= {m for t in texts.values() for m in re.findall(r"^\s*using\s+(\w+)\s*=", t, re.M)}
                rejected = "rejected" in label.replace("\\", "/").split("/")

                def refusal(w, off, old, message):
                    what = "no name here" if "no name" in message else "changes meaning" if "meaning" in message else message[:40]
                    parts = [what, token_kind.get((w, off), "no token"), classify(texts[w], off, old)]
                    if old in using_names:
                        parts.append("in using")
                    parts.append("rejected test" if rejected else "accepted/runtime test")
                    return "refused (" + ", ".join(parts) + ")"
                by_name = collections.defaultdict(set)
                for w, places in want.items():
                    for off, (old, new) in places.items():
                        by_name[old].add((w, off))
                for old, places in sorted(by_name.items()):
                    stats["names"] += 1
                    stats["places (variants)"] += len(places)
                    covered = set()
                    got = set()
                    refused = set()
                    new = [p for p in want[next(iter(places))[0]].values() if p[0] == old][0][1]
                    for w, off in sorted(places):
                        if (w, off) in covered or (w, off) in refused:
                            continue
                        pos = position(texts[w], off)
                        answer = client.request("textDocument/rename", {"textDocument": {"uri": ck.file_uri(w)},
                                                                       "position": pos, "newName": new})
                        stats["rename requests"] += 1
                        if "error" in answer or not answer.get("result"):
                            refused.add((w, off))
                            kind = refusal(w, off, old, str(answer.get("error", {}).get("message", "null")))
                            kinds[kind] += 1
                            if len(examples[kind]) < 12:
                                examples[kind].append(f"{label}: {old} at {pos['line'] + 1}:{pos['character'] + 1}: "
                                                      f"{answer.get('error', {}).get('message', 'null')}")
                            continue
                        res = answer["result"]
                        changes = dict(res.get("changes", {}))
                        found = set()
                        for uri, edits in changes.items():
                            target = uris.get(uri)
                            if target is None:
                                kinds["edit outside the test"] += 1
                                examples["edit outside the test"].append(f"{label}: {old}: {uri}")
                                continue
                            for e in edits:
                                found.add((target, offset_of(texts[target], e["range"]["start"])))
                        got |= found
                        covered |= found
                        covered.add((w, off))
                    extra = got - places
                    missing = places - got - refused
                    stats["places (server)"] += len(got)
                    for tag, group in (("server only", extra), ("variants only", missing)):
                        for w, off in sorted(group):
                            kind = f"{tag} ({classify(texts[w], off, old)})"
                            kinds[kind] += 1
                            if len(examples[kind]) < 12:
                                p = position(texts[w], off)
                                line = texts[w].split("\n")[p["line"]].strip()
                                examples[kind].append(f"{label} ({w.name}): {old} at {p['line'] + 1}:{p['character'] + 1}: {line[:100]}")
                    if not extra and not missing and not refused:
                        stats["names equal"] += 1
                for w in texts:
                    client.notify("textDocument/didClose", {"textDocument": {"uri": ck.file_uri(w)}})
                took = time.monotonic() - unit_start
                if took > 5:
                    print(f"  slow: {label} {took:.1f} s", flush=True)
                if n % 100 == 0:
                    print(f"  {n}/{len(units)} units, {time.monotonic() - started:.0f} s", flush=True)
            except RuntimeError as exc:
                kinds["server failure"] += 1
                examples["server failure"].append(f"{label}: {str(exc)[:300]}")
                client.process.kill()
                client = None
    if client is not None:
        client.process.kill()
    lines = [f"Probe (d): rename über crescc lsp gegen variants.py rename, {time.monotonic() - started:.0f} s", ""]
    lines += [f"  {k}: {v}" for k, v in stats.items()]
    lines += ["", "Abweichungen nach Art (Stellen):"]
    lines += [f"  {k}: {v}" for k, v in kinds.most_common()]
    for k, v in examples.items():
        lines += ["", f"Beispiele {k}:"] + [f"  {x}" for x in v[:12]]
    (out_dir / "probe_d.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:40]))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("what", choices=["probe-d"])
    parser.add_argument("--compiler", type=Path, default=Path(__file__).resolve().parents[2] / "cres-compiler" / "build" / "crescc")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[2] / "cres-compiler" / "build" / "lsp-probe-d")
    parser.add_argument("--only")
    options = parser.parse_args()
    probe_d(options.compiler.resolve(), options.out, options.only)
