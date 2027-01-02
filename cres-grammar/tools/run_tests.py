"""Testlauf für die Cres-Grammatik.

Aufruf (aus dem Projektverzeichnis):  python3 tools/run_tests.py

Vier Arten von Tests:
  - tests/pos/*.cres      müssen fehlerfrei geparst werden
  - NEGATIVE (unten)     müssen abgelehnt werden
  - PROBES (unten)       müssen auf eine bestimmte Weise gelesen werden
  - ../conformance/**  Konformitätstests: einzelne Dateien oder
                         Projekttests (Verzeichnisse mit cres.yaml). Sie
                         müssen fehlerfrei geparst werden; ein abgelehnter
                         Test darf nur einen Syntaxfehler in der mit FEHLER
                         markierten Zeile haben.
Dazu prüft er die Regelabdeckung (Kapitel 14, R-14.6): jede Regel in einem
Testkopf, jede Regel aus einer Fehlermeldung von crescc oder cresc in einem
abgelehnten Test, sonst eine Begründung in Abschnitt 5; jede Lücke ist ein Fehlschlag.
Ebenso jede Testpflicht einer Aussage im Aussagenkatalog (V-14.7, Kopfzeile `Aussage`).
Zusätzlich meldet der Lauf jede Stelle, an der ANTLR eine echte
Mehrdeutigkeit der Grammatik feststellt.
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFORMANCE = ROOT.parent / "conformance"
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tools"))

from antlr4 import CommonTokenStream, InputStream  # noqa: E402
from antlr4.atn.PredictionMode import PredictionMode  # noqa: E402
from antlr4.error.ErrorListener import ErrorListener  # noqa: E402

from preprocess import DirectiveError, preprocess  # noqa: E402
from CresLexer import CresLexer  # noqa: E402
from CresParser import CresParser  # noqa: E402


class Collector(ErrorListener):
    def __init__(self):
        self.errors = []
        self.ambiguities = []

    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
        self.errors.append(f"Line {line}:{column} {msg}")

    def reportAmbiguity(self, recognizer, dfa, startIndex, stopIndex, exact,
                        ambigAlts, configs):
        rule = recognizer.ruleNames[dfa.atnStartState.ruleIndex]
        tokens = recognizer.getTokenStream()
        text = tokens.getText(startIndex, stopIndex)
        line = tokens.get(startIndex).line
        self.ambiguities.append(f"Rule {rule}, line {line}: {text!r}")


def check_expr_statements(tree, errors):
    """Eine Ausdrucksanweisung ohne Zuweisung muss mit Aufruf, ++ oder -- enden."""
    if isinstance(tree, CresParser.ExprStatementContext) and tree.getChildCount() == 1:
        ops = tree.postfixExpr().postfixOp()
        last = ops[-1].getChild(0).getText() if ops else None
        if last not in ("(", "++", "--"):
            errors.append(
                f"Line {tree.start.line}: expression {tree.getText()!r} "
                "cannot be used as a statement")
    for i in range(tree.getChildCount()):
        child = tree.getChild(i)
        if hasattr(child, "getChildCount") and child.getChildCount() > 0:
            check_expr_statements(child, errors)


def literal_end(text, i, quote):
    """Index hinter dem String oder Zeichen, das bei text[i] (dem Anführungszeichen) beginnt."""
    i += 1
    while i < len(text) and text[i] != quote:
        i += 2 if text[i] == "\\" else 1
    return i + 1


def interp_holes(text):
    """Die Platzhalter eines Interpolationsliterals (Text ohne $" und "): je (Spalte im Text,
    Ausdruck ohne Formatangabe, Formatangabe oder None)."""
    holes = []
    i = 0
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
        elif c in "{}" and text[i:i + 2] in ("{{", "}}"):
            i += 2
        elif c == "{":
            start = i + 1
            depth = 0
            colon = None
            j = start
            while j < len(text):
                d = text[j]
                if d in "\"'":
                    j = literal_end(text, j, d)
                    continue
                if d == "$" and text[j + 1:j + 2] == "\"":
                    k = j + 2
                    level = 0
                    while k < len(text):
                        e = text[k]
                        if e == "\\":
                            k += 2
                            continue
                        if e in "\"'" and level > 0:
                            k = literal_end(text, k, e)
                            continue
                        if e == "\"" and level == 0:
                            break
                        if level == 0 and text[k:k + 2] in ("{{", "}}"):
                            k += 2
                            continue
                        if e == "{":
                            level += 1
                        elif e == "}":
                            level -= 1
                        k += 1
                    j = k + 1
                    continue
                if d in "([{":
                    depth += 1
                elif d in ")]}":
                    if depth == 0:
                        break
                    depth -= 1
                elif d == ":" and depth == 0 and colon is None:
                    if text[j + 1:j + 2] == ":":
                        j += 2
                        continue
                    colon = j
                j += 1
            end_expr = colon if colon is not None else j
            spec = text[colon + 1:j] if colon is not None else None
            holes.append((start, text[start:end_expr], spec))
            i = j + 1
        else:
            i += 1
    return holes


def interp_errors(tokens, errors):
    """Liest den Ausdruck jedes Platzhalters mit der Regel placeholder (M44), auch geschachtelt."""
    for tok in tokens:
        if tok.type != CresLexer.InterpLiteral:
            continue
        for col, expr, _spec in interp_holes(tok.text[2:-1]):
            collector = Collector()
            lexer = CresLexer(InputStream(expr))
            lexer.removeErrorListeners()
            lexer.addErrorListener(collector)
            stream = CommonTokenStream(lexer)
            parser = CresParser(stream)
            parser.removeErrorListeners()
            parser.addErrorListener(collector)
            parser.placeholder()
            for e in collector.errors:
                errors.append(f"Placeholder at line {tok.line}, column {tok.column + 2 + col}: {e}")
            stream.fill()
            interp_errors(stream.tokens, errors)


def parse(source, symbols=frozenset({"debug", "linux"})):
    collector = Collector()
    try:
        source = preprocess(source, set(symbols))
    except DirectiveError as exc:
        collector.errors.append(f"Direktive: {exc}")
        return None, collector
    lexer = CresLexer(InputStream(source))
    lexer.removeErrorListeners()
    lexer.addErrorListener(collector)
    stream = CommonTokenStream(lexer)
    parser = CresParser(stream)
    parser.removeErrorListeners()
    parser.addErrorListener(collector)
    parser._interp.predictionMode = PredictionMode.LL_EXACT_AMBIG_DETECTION
    tree = parser.compilationUnit()
    if not collector.errors:
        check_expr_statements(tree, collector.errors)
    if not collector.errors:
        interp_errors(stream.tokens, collector.errors)
    return tree, collector


def in_method(statements):
    return "class T { void m() { " + statements + " } }"


def in_class(members):
    return "class T { " + members + " }"


def read_source(path):
    """Der Text einer Quelldatei mit LF am Zeilenende. Ein einzelnes CR ist keines (Kapitel 2) und
    bleibt stehen; read_text machte auch daraus LF."""
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def load_cases(directory):
    """Liest Testfälle aus Dateien: erste Zeile "// Name: …", bei Lesarten zweite Zeile
    "// Lesart: <Regel>"."""
    cases = {}
    for path in sorted((ROOT / "tests" / directory).glob("*.cres")):
        text = read_source(path)
        name = re.match(r"// Name: (.*)", text).group(1)
        rule = re.search(r"^// Lesart: (\w+)", text, re.M)
        cases[name] = (text, rule.group(1)) if rule else text
    return cases


# Name -> Quelltext, der abgelehnt werden muss (tests/neg).
NEGATIVE = load_cases("neg")
# Ein einzelnes CR überstünde in einer Testdatei weder Git noch jeden Editor. Es beendet den Kommentar
# hinter einer Direktive, und was folgt, gehört wieder zu ihr (Kapitel 2, R-11.23).
NEGATIVE |= {f"text after a comment that a single CR ends, {name}":
             f"class A {{\n#if debug{a}\n    i32 x;\n#else{b}\n    i32 y;\n#endif{c}\n}}\n"
             for name, a, b, c in (("#if", " // c\r text", "", ""), ("#else", "", " // c\r text", ""),
                                   ("#endif", "", "", " // c\r text"), ("#if &&", " // c\r && // d\r", "", ""))}

# Name -> (Quelltext, erwartete Regel der ersten Anweisung im Methodenrumpf) (tests/parse_probes)
PROBES = load_cases("parse_probes")

# Lesarten, bei denen eine Mehrdeutigkeit erwartet und per Regel aufgelöst ist.
EXPECTED_AMBIGUITY = {
    "else gehört zum inneren if": "else bindet an das nächste if (wie in C, Java, C#)",
    "Tupel-Deklaration mit generischen Typen": "die Deklaration geht vor (Typ gefolgt von Name, wie bei a < b > c;)",
    "Typargumente hinter as, dann Vergleich": "die Typargumente gehen vor: (a as B<c>) > d",
}

# `(A<B> x, C<D> y) = e;` ließe sich auch als Zuweisung an ein Tupel aus Vergleichen lesen; die
# Deklaration geht vor. In den Konformitätstests gilt diese Mehrdeutigkeit als bekannt.
GENERIC_TUPLE = re.compile(r"Rule statement, line \d+: '\(\w[\w.]*<")


def first_statement_rule(tree):
    method = tree.typeDecl(0).classDecl().classMember(0).methodDecl()
    statement = method.block().statement(0)
    child = (statement.embeddedStmt() or statement).getChild(0)
    return CresParser.ruleNames[child.getRuleIndex()]


# auch eine Regel ohne Titel: **R-13.5.** …
RULE_DEF = re.compile(r"^(?:\*\*|)R-(\d+)\.(\d+)(?:[ (*]|\.\*\*)", re.M)
RULE_REF = re.compile(r"R-(\d+)\.(\d+)")


def exempt_rules():
    """Regeln, die sich nicht mit einem einzelnen Testprogramm prüfen lassen, und Fehlerregeln
    ohne Ablehnungstest; beide stehen mit Begründung in Abschnitt 5 von „Cres Konformitätstests“
    (R-14.6), die zweiten im Unterabschnitt 5.1. Liefert (ohne Test, ohne Ablehnungstest)."""
    doc = (ROOT.parent / "Cres Conformance Tests.md").read_text(encoding="utf-8")
    start = doc.find("## 5.")
    if start < 0:
        return set(), set()
    end = doc.find("\n## ", start + 1)
    section = doc[start:end if end > 0 else len(doc)]
    sub = section.find("\n### ")
    rows = r"^\| R-(\d+)\.(\d+) \|"
    if sub < 0:
        return {(int(a), int(b)) for a, b in re.findall(rows, section, re.M)}, set()
    untested = {(int(a), int(b)) for a, b in re.findall(rows, section[:sub], re.M)}
    unrejected = {(int(a), int(b)) for a, b in re.findall(rows, section[sub:], re.M)}
    return untested, unrejected


ERROR_RULE = re.compile(r'"R-(\d+)\.(\d+)"')


def error_rules():
    """Regeln, die crescc oder cresc in einer Fehlermeldung nennen können: jede Regel als
    Textliteral im Quelltext beider Compiler, ohne Kommentare und ohne Zeilen, die eine Warnung
    melden. Liefert {Regel: erste Fundstelle}."""
    sources = (sorted((ROOT.parent / "cres-compiler" / "front" / "src").rglob("*.cres"))
               + sorted((ROOT.parent / "cresc" / "crates").rglob("*.rs")))
    found = {}
    for path in sources:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            code = line.split("//", 1)[0]
            if "warn" in code or "warning: true" in code:
                continue
            for m in ERROR_RULE.finditer(code):
                found.setdefault((int(m.group(1)), int(m.group(2))), f"{path.name}:{n}")
    return found


# Aussagenkatalog (V-14.7, M55): Teilaussagen R-x.y/a mit Testpflichten, Kopfzeile `Aussage`.
STATEMENT_ROW = re.compile(r"^\| (R-(\d+)\.(\d+)/[a-z]+) \| .* \| ([^|]*) \|[ \t]*$", re.M)
STATEMENT_REF = re.compile(r"R-\d+\.\d+/[a-z]+")
INVARIANT_ROW = re.compile(r"^\| (INV-\d+) \| .* \| ([^|]*) \|[ \t]*$", re.M)
# Prüfungen, die der Invariantenkatalog nennen darf, und die Datei, die es dafür geben muss.
CHECKS = {
    "combos.py": "cres-compiler/combos.py",
    "fr-model/places/test_model.py": "fr-model/places/test_model.py",
    "variants.py parens": "cres-grammar/tools/variants.py",
    "compare.py": "cres-compiler/compare.py",
    "compare_c.py": "cres-compiler/compare_c.py",
    "fuzz_lang.py": "cres-compiler/fuzz_lang.py",
    "fuzz_mut.py": "cres-compiler/fuzz_mut.py",
    "mutate_checker.py": "cres-compiler/mutate_checker.py",
    "crescc test": "cres-compiler/front",
    "cresc test": "cresc/crates/cresc",
    "spec_check.py": "cres-grammar/tools/spec_check.py",
}


def statement_coverage():
    """Prüft den Aussagenkatalog (R-14.6, V-14.7): jede Testpflicht jeder Aussage ist durch einen
    Test erfüllt, der die Aussage in der Kopfzeile `Aussage` nennt; jede genannte Aussage gibt es;
    jede Aussage gehört zu einer definierten Regel; jede Prüfung einer Invariante gibt es.
    Liefert (Zeilen, Zahl der Fehlschläge)."""
    doc_path = ROOT.parent / "Cres Rule Catalog.md"
    if not doc_path.exists():
        return ["  no statement catalog"], 0
    doc = doc_path.read_text(encoding="utf-8")
    defined = set()
    for d in ROOT.parent.glob("Cres *.md"):
        if not d.name.endswith(".de.md"):
            defined |= {(int(m.group(1)), int(m.group(2))) for m in RULE_DEF.finditer(d.read_text(encoding="utf-8"))}
    statements, problems = {}, []
    for m in STATEMENT_ROW.finditer(doc):
        sid, ob = m.group(1), m.group(4).strip()
        if sid in statements:
            problems.append(f"  DUPLICATE  {sid}")
        if (int(m.group(2)), int(m.group(3))) not in defined:
            problems.append(f"  UNDEFINED RULE  {sid}")
        need = set()
        if not ob.startswith("none"):
            for w in (x.strip() for x in ob.split(",")):
                if w not in ("accepted", "rejected", "runtime"):
                    problems.append(f"  BAD OBLIGATION  {sid}: {w!r}")
                need.add(w)
        statements[sid] = need
    have = {sid: set() for sid in statements}
    # der Kopf eines Projekts steht in seiner cres.yaml (R-14.1)
    for path in (*CONFORMANCE.rglob("*.cres"), *CONFORMANCE.rglob("cres.yaml")):
        kind = next((p.name for p in path.parents if p.name in ("accepted", "rejected", "runtime")), None)
        head = path.read_text(encoding="utf-8").splitlines()[:10]
        for line in head:
            if not re.match(r"^(//|#) Aussage: ", line):
                continue
            for sid in STATEMENT_REF.findall(line):
                if sid not in statements:
                    problems.append(f"  UNKNOWN  {sid} in {path.relative_to(CONFORMANCE)}")
                elif kind:
                    have[sid].add(kind)
                    if kind == "runtime":
                        have[sid].add("accepted")
    open_ = [(sid, sorted(need - have[sid])) for sid, need in statements.items() if need - have[sid]]
    for sid, miss in open_:
        problems.append(f"  MISSING  {sid}: no {', '.join(miss)} test names it")
    for m in INVARIANT_ROW.finditer(doc):
        for check in re.findall(r"`([^`]+)`", m.group(2)):
            target = CHECKS.get(check)
            if target is None or not (ROOT.parent / target).exists():
                problems.append(f"  UNKNOWN CHECK  {m.group(1)}: {check}")
    met = sum(1 for sid in statements if not (statements[sid] - have[sid]))
    out = [f"  {len(statements)} statements, {met} with all test obligations met"]
    return out + problems, len(problems)


def conformance_units():
    """Einzeltests (eine Datei) und Projekttests (ein Verzeichnis mit cres.yaml, R-14.1).
    Liefert (Testpfad, Art, Quelldateien, Kopfdatei, Projektdateien)."""
    if not CONFORMANCE.is_dir():
        return []
    kinds = ("accepted", "rejected", "runtime")
    projects = [p.parent for p in CONFORMANCE.rglob("cres.yaml") if p.parent.parent.name in kinds]
    units = []
    for path in CONFORMANCE.rglob("*.cres"):
        if not any(proj in path.parents for proj in projects):
            units.append((path, path.parent.name, [path], path, [path]))
    for proj in projects:
        files = sorted(f for f in proj.rglob("*") if f.is_file())
        units.append((proj, proj.parent.name, sorted(proj.rglob("*.cres")), proj / "cres.yaml", files))
    return sorted(units, key=lambda u: u[0])


MARKER = re.compile(r"(//|#) FEHLER\s*$")
WARNING = re.compile(r"(//|#) WARNUNG\s*$")
# an error in a placeholder names its line in the file first and then the one in the placeholder
ERROR_LINE = re.compile(r"(?:Placeholder at l|L)ine (\d+)")


HEADER_KEYS = ("Regel", "Erwartet", "Erwartet (debug)", "Erwartet (release)", "Argumente", "Eingabe", "Höchstdauer")
QUOTED = r'"(?:[^"\\]|\\[nrt"\\])*"'
EXPECT_PART = rf"(?:Ausgabe {QUOTED}|Exit-Code -?[0-9]+|Fehlerausgabe enthält {QUOTED})"


def expectation(value):
    """Fehler beim Bauen steht allein, Ausgabe und Exit-Code stehen je höchstens einmal"""
    parts = re.findall(EXPECT_PART, value)
    return value == "Fehler beim Bauen" or (
        re.fullmatch(rf"{EXPECT_PART}(?:\s*;\s*{EXPECT_PART})*", value) is not None
        and all(sum(part.startswith(name) for part in parts) < 2 for name in ("Ausgabe", "Exit-Code")))


def seconds(value):
    """1 bis 2147483647, mit beliebig vielen führenden Nullen; int() nähme höchstens 4300 Ziffern an"""
    number = re.fullmatch(r"0*([1-9][0-9]*) s", value)
    return number is not None and (len(number.group(1)), number.group(1)) <= (10, "2147483647")


RUNTIME_VALUE = {
    "Erwartet": expectation,
    "Eingabe": re.compile(QUOTED).fullmatch,
    "Höchstdauer": seconds,
}
# R-14.2: der Anfang des Namens je Art
LETTER = {"accepted": "a", "rejected": "n", "runtime": "l"}


def header_problems(kind, text, sign, warned):
    """Die Form des Testkopfs (R-14.3 bis R-14.5), wie `crescc test` und `cresc test` sie verlangen:
    die Kommentarzeilen am Anfang der Datei, jeder Schlüssel höchstens einmal. `warned` ist die Zahl
    der mit WARNUNG markierten Zeilen des Tests."""
    values, problems = {}, []
    for line in text.split("\n"):
        if not line.startswith(sign):
            break
        line = line[len(sign):].strip()
        key = next((k for k in HEADER_KEYS if line.startswith(k + ":")), None)
        if key in values:
            problems.append(f"the header has '{key}' twice")
        if key:
            values[key] = line[len(key) + 1:].strip()
    if kind in ("accepted", "rejected"):
        problems.extend(f"'{key}' stands only in the header of a runtime test" for key in values if key not in ("Regel", "Erwartet"))
    if kind != "accepted" and "Regel" not in values:
        problems.append("the header has no line 'Regel: …'")
    if kind == "rejected" and "Regel" in values and not re.match(r"R-\d+\.\d+(?=[,\s]|$)", values["Regel"]):
        problems.append("'Regel' of a rejected test does not begin with a rule such as R-4.7")
    if kind == "rejected" and not re.match(r"(genau|je) ein Fehler", values.get("Erwartet", "")):
        problems.append("'Erwartet' of a rejected test does not begin with 'genau ein Fehler' or 'je ein Fehler'")
    if kind == "accepted":
        problems.extend(warning_problems(values.get("Erwartet", ""), warned))
    if kind == "runtime":
        modes = {"Erwartet (debug)", "Erwartet (release)"} & values.keys()
        if len(modes) != (0 if "Erwartet" in values else 2):
            problems.append("a runtime test needs either 'Erwartet: …' or one expectation for each mode")
        for key, value in values.items():
            form = RUNTIME_VALUE.get(key.split(" ")[0])
            if form and not form(value):
                problems.append(f"'{key}' does not have the form of R-14.5: {value}")
    return problems


def warning_problems(expected, warned):
    """R-14.3: Der Kopf eines akzeptierten Tests kündigt genau die markierten Warnungen an."""
    one, several = (expected.startswith(f"{word} eine Warnung") for word in ("genau", "je"))
    if not one and not several:
        if warned or "Warnung" in expected:
            return ["'Erwartet' does not begin with 'genau eine Warnung' or 'je eine Warnung'"]
    elif warned != 1 if one else not warned:
        return [f"'Erwartet' announces {'one line' if one else 'lines'} with WARNUNG, found {warned}"]
    return []


# Köpfe von Tests: Art, Zeilen nach `Regel`, Zahl der Zeilen mit WARNUNG und ob die Form stimmt
RUNS = 'Erwartet: Ausgabe "x"; Exit-Code 0'
HEADERS = {
    "a limit": ("runtime", [RUNS, "Höchstdauer: 1 s"], 0, True),
    "the longest limit": ("runtime", [RUNS, "Höchstdauer: 2147483647 s"], 0, True),
    "a limit with 4300 leading zeros": ("runtime", [RUNS, "Höchstdauer: " + "0" * 4300 + "1 s"], 0, True),
    "a limit above the longest": ("runtime", [RUNS, "Höchstdauer: 2147483648 s"], 0, False),
    "a limit of 5000 digits": ("runtime", [RUNS, "Höchstdauer: " + "9" * 5000 + " s"], 0, False),
    "a limit of zero": ("runtime", [RUNS, "Höchstdauer: 0 s"], 0, False),
    "a limit of 5000 zeros": ("runtime", [RUNS, "Höchstdauer: " + "0" * 5000 + " s"], 0, False),
    "no warning": ("accepted", [], 0, True),
    "no warning, in other words": ("accepted", ["Erwartet: keine Fehler"], 0, True),
    "one warning": ("accepted", ["Erwartet: genau eine Warnung, in der mit WARNUNG markierten Zeile (Text)."], 1, True),
    "several warnings": ("accepted", ["Erwartet: je eine Warnung an beiden Zeilen"], 2, True),
    "one warning, not marked": ("accepted", ["Erwartet: genau eine Warnung"], 0, False),
    "one warning, two marks": ("accepted", ["Erwartet: genau eine Warnung"], 2, False),
    "several warnings, not marked": ("accepted", ["Erwartet: je eine Warnung an beiden Zeilen"], 0, False),
    "a mark that is not announced": ("accepted", [], 1, False),
    "a mark beside other words": ("accepted", ["Erwartet: keine Fehler"], 1, False),
    "a warning in other words": ("accepted", ["Erwartet: zwei Warnungen"], 0, False),
    "a mark in a runtime test": ("runtime", [RUNS], 1, True),
    "a warning for each mode": ("accepted", [f"Erwartet ({mode}): genau eine Warnung" for mode in ("debug", "release")], 0, False),
    "a marked warning for each mode": ("accepted", [f"Erwartet ({mode}): genau eine Warnung" for mode in ("debug", "release")], 1, False),
    "an error for one mode": ("rejected", ["Erwartet: genau ein Fehler", "Erwartet (debug): genau ein Fehler"], 0, False),
    "a limit of an accepted test": ("accepted", ["Höchstdauer: 1 s"], 0, False),
}


def check_unit(path, kind, sources, header, files):
    """Prüft einen Konformitätstest, soweit das ohne Implementierung geht."""
    problems, ambiguities = [], []
    if kind not in LETTER:
        problems.append("a test lies directly in accepted, rejected or runtime")
    elif not re.fullmatch(rf"{LETTER[kind]}[0-9]{{2,}}_.+", path.name.removesuffix(".cres")):
        problems.append(f"the name does not begin with '{LETTER[kind]}', at least two digits and '_' (R-14.2)")
    markers = [(f, n) for f in files
               for n, line in enumerate(read_source(f).split("\n"), start=1)
               if MARKER.search(line)]
    for src in sources:
        tree, collector = parse(read_source(src))
        ambiguities.extend(collector.ambiguities)
        if collector.errors:
            # Ein abgelehntes Programm darf einen Syntaxfehler haben, wenn der erste Fehler in der
            # markierten Zeile liegt; weitere Meldungen sind Folgefehler der Fehlerbehandlung.
            m = ERROR_LINE.search(collector.errors[0])
            at_marker = kind == "rejected" and m and (src, int(m.group(1))) in markers
            if not at_marker:
                problems.extend(f"{src.name}: {err}" for err in collector.errors)
    if kind == "rejected" and len(markers) != 1:
        problems.append(f"expected one 'FEHLER' marker, found {len(markers)}")
    if kind != "rejected" and markers:
        problems.append(f"test in '{kind}' contains a 'FEHLER' marker")
    warned = sum(WARNING.search(line) is not None for f in files for line in read_source(f).split("\n"))
    problems.extend(header_problems(kind, read_source(header), "#" if header.suffix == ".yaml" else "//", warned))
    return problems[:6], ambiguities


def rule_coverage():
    """Vergleicht die in den Kapiteldokumenten definierten Regeln R-x.y mit den
    Regeln, die in den Kopfzeilen der Testprogramme genannt werden (Kapitel 14,
    R-14.6), und die Regeln aus den Fehlermeldungen der Compiler mit den Kopfzeilen
    der abgelehnten Tests. Liefert (Zeilen, Zahl der Lücken); jede Lücke ist ein Fehlschlag."""
    defined = {}
    for doc in sorted(ROOT.parent.glob("Cres *.md")):
        if doc.name.endswith(".de.md"):
            continue
        for m in RULE_DEF.finditer(doc.read_text(encoding="utf-8")):
            defined.setdefault(int(m.group(1)), set()).add(int(m.group(2)))
    mentioned, rejected = set(), set()
    sources = (list(CONFORMANCE.rglob("*.cres")) + list(CONFORMANCE.rglob("cres.yaml"))
               + list((ROOT.parent / "fr-model" / "tests").rglob("*.fr")))
    for path in sources:
        head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:6])
        negative = CONFORMANCE in path.parents and any(p.name == "rejected" for p in path.parents)
        for m in RULE_REF.finditer(head):
            mentioned.add((int(m.group(1)), int(m.group(2))))
            if negative:
                rejected.add((int(m.group(1)), int(m.group(2))))
    exempt, exempt_rejection = exempt_rules()
    out, total, covered, excused = [], 0, 0, 0
    for chapter in sorted(defined):
        if chapter in (1, 14):      # Regeln über die Spezifikation und die Testsuite selbst
            continue
        rules = sorted(defined[chapter])
        tested = [r for r in rules if (chapter, r) in mentioned]
        free = [r for r in rules if (chapter, r) not in mentioned and (chapter, r) in exempt]
        missing = [r for r in rules if (chapter, r) not in mentioned and (chapter, r) not in exempt]
        total += len(rules)
        covered += len(tested)
        excused += len(free)
        text = ", ".join(f"R-{chapter}.{r}" for r in missing) if missing else "none"
        note = f", {len(free)} exempt" if free else ""
        out.append(f"  Chapter {chapter:2}: {len(tested):3} of {len(rules):3} rules covered{note}. Missing: {text}")
    gaps = total - covered - excused
    out.append(f"  total: {covered} of {total} rules listed in at least one test header, "
               f"{excused} exempt, {gaps} missing")
    out.append("")
    out.append("== Error rules without a rejected test ==")
    reported = error_rules()
    known = {(c, r) for c, rules in defined.items() for r in rules}
    unknown = sorted(rule for rule in reported if rule not in known)
    need = sorted(rule for rule in reported
                  if rule in known and rule[0] not in (1, 14) and rule not in rejected
                  and rule not in exempt and rule not in exempt_rejection)
    out.append(f"  {len(reported)} rules named in compiler errors, {len(need)} without a rejected test "
               f"({len(exempt_rejection)} exempt in section 5.1)")
    out.extend(f"  MISSING  R-{c}.{r}  (reported at {reported[(c, r)]})" for c, r in need)
    # Eine Regel in einer Meldung, die keine Spezifikation definiert, ist ein Tippfehler im Compiler.
    out.extend(f"  UNDEFINED  R-{c}.{r}  (reported at {reported[(c, r)]})" for c, r in unknown)
    stale = sorted(rule for rule in exempt_rejection if rule in rejected)
    out.extend(f"  STALE  R-{c}.{r} is exempt in section 5.1 but has a rejected test" for c, r in stale)
    return out, gaps + len(need) + len(unknown) + len(stale)


def main():
    failures = 0
    ambiguities = []
    known = []
    lines = []

    lines.append("== Positive tests (must be accepted) ==")
    for path in sorted((ROOT / "tests" / "pos").glob("*.cres")):
        if "bedingte" in path.name:
            symbols_list = [{"debug"}, {"release"}]
        elif "bedingungen" in path.name:
            symbols_list = [{"debug", "linux"}, {"debug", "windows"},
                            {"release", "macos", "TRACE"}, {"release", "windows"}]
        else:
            symbols_list = [{"debug", "linux"}]
        for symbols in symbols_list:
            label = path.name + (f" [{'/'.join(sorted(symbols))}]" if len(symbols_list) > 1 else "")
            tree, collector = parse(read_source(path), symbols)
            expect_ok = not ("bedingte" in path.name and symbols == {"release"})
            ok = not collector.errors
            if ok == expect_ok:
                note = "" if expect_ok else "  (release branch contains an intentional error)"
                lines.append(f"  ok    {label}{note}")
            else:
                failures += 1
                lines.append(f"  FAIL  {label}")
                lines.extend(f"         {e}" for e in collector.errors[:5])
            ambiguities.extend(f"{label}: {a}" for a in collector.ambiguities)

    lines.append("")
    lines.append("== Negative tests (must be rejected) ==")
    for name, source in NEGATIVE.items():
        tree, collector = parse(source)
        if collector.errors:
            lines.append(f"  ok    {name}")
        else:
            failures += 1
            lines.append(f"  FAIL  {name}: unexpectedly accepted")

    lines.append("")
    lines.append("== Parse interpretations ==")
    for name, (source, expected) in PROBES.items():
        tree, collector = parse(source)
        if collector.errors:
            failures += 1
            lines.append(f"  FAIL  {name}: {collector.errors[0]}")
            continue
        actual = first_statement_rule(tree)
        if actual == expected:
            lines.append(f"  ok    {name}  ->  {actual}")
        else:
            failures += 1
            lines.append(f"  FAIL  {name}: expected {expected}, got {actual}")
        if name in EXPECTED_AMBIGUITY and collector.ambiguities:
            known.append(f"{name}: {EXPECTED_AMBIGUITY[name]}")
        else:
            ambiguities.extend(f"{name}: {a}" for a in collector.ambiguities)

    lines.append("")
    lines.append("== Headers of tests ==")
    for name, (kind, header, warned, good) in HEADERS.items():
        found = header_problems(kind, "\n".join(f"// {line}" for line in ["Regel: R-8.1", *header]), "//", warned)
        failures += good == bool(found)
        lines.append(f"  ok    {name}" if good != bool(found) else f"  FAIL  {name}: {found or 'accepted'}")

    lines.append("")
    lines.append("== Conformance tests (syntax only) ==")
    conformance = conformance_units()
    for path, kind, sources, header, files in conformance:
        label = path.relative_to(CONFORMANCE).as_posix() + ("/" if path.is_dir() else "")
        problems, found = check_unit(path, kind, sources, header, files)
        if problems:
            failures += 1
            lines.append(f"  FAIL  {label}")
            lines.extend(f"         {e}" for e in problems)
        else:
            lines.append(f"  ok    {label}")
        for a in found:
            if GENERIC_TUPLE.search(a):
                entry = "Tupel-Deklaration mit generischen Typen: " + EXPECTED_AMBIGUITY["Tupel-Deklaration mit generischen Typen"]
                if entry not in known:
                    known.append(entry)
            else:
                ambiguities.append(f"{label}: {a}")

    lines.append("")
    lines.append("== Ambiguities reported by ANTLR ==")
    lines.extend(f"  known and resolved: {k}" for k in known)
    if ambiguities:
        lines.extend(f"  UNEXPECTED: {a}" for a in ambiguities)
    else:
        lines.append("  no unexpected ambiguities")

    lines.append("")
    lines.append("== Rules not listed in any test header ==")
    coverage, gaps = rule_coverage()
    lines.extend(coverage)
    failures += gaps

    lines.append("")
    lines.append("== Statement catalog (V-14.7) ==")
    coverage, gaps = statement_coverage()
    lines.extend(coverage)
    failures += gaps

    lines.append("")
    counts = (len(list((ROOT / "tests" / "pos").glob("*.cres"))), len(NEGATIVE), len(PROBES))
    lines.append(f"Scope: {counts[0]} positive files, {counts[1]} negative tests, {counts[2]} parse interpretations, "
                 f"{len(HEADERS)} headers, {len(conformance)} conformance tests")
    lines.append(f"Result: {failures} failures, {len(ambiguities)} unexpected ambiguities")
    print("\n".join(lines))
    return 1 if failures or ambiguities else 0


if __name__ == "__main__":
    # Eine Kette aus einigen hundert else if ist für den Parser ebenso tief geschachtelt
    sys.setrecursionlimit(20000)
    sys.exit(main())
