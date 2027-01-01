#!/usr/bin/env python3
"""Prüfung der Spezifikation selbst (M55).

Aufruf (aus dem Projektverzeichnis):  python -X utf8 cres-grammar/tools/spec_check.py [-v]

Prüft die Dokumente `Cres *.md` und `Cres *.de.md` (ohne den Implementierungsplan, der
Geschichte festhält) ohne Compiler:

  1. Verweise: jede Regel R-x.y, jede Aussage R-x.y/a, jede Invariante INV-n, jeder Vorschlag
     V-…, jede Entscheidung (§24e, „Entscheidung 18“, „decision 18“) und jeder Link auf ein
     Dokument mit Zeile führt auf etwas, das es gibt.
  2. Sprachfassungen: ein Dokument und seine deutsche Fassung haben dieselben Regeln,
     Vorschläge, Aussagen und Invarianten in derselben Reihenfolge, gleich viele Überschriften
     je Ebene und Tabellenzeilen, und dieselben Codeblöcke (ohne Kommentare und Textliterale).
     Jeder Abschnitt hat gleich viele Absätze und Listenpunkte, und je Absatz passen die Zahl
     der Sätze und die Länge ungefähr zusammen. Das findet Sätze, die in einer Fassung fehlen;
     ob beide dasselbe sagen, zeigt nur das Lesen.
  3. Tests: jeden Test, den ein Dokument nennt (mit oder ohne Endung), gibt es unter
     conformance/ (ein Projekttest als Verzeichnis). Tests, die kein Dokument nennt, zählt der
     Lauf nur: Die Tabellen der Kapitel nennen Beispiele je Regel, die Zuordnung jedes Tests
     leistet sein Kopf (R-14.6); mit -v listet er sie.
  4. Festlegungen an einer Stelle (M70): Abschnitt 5 des Aussagenkatalogs nennt je Festlegung
     die normative Regel und die Stellen, die darauf verweisen. Jede dieser Stellen nennt die
     normative Regel, in beiden Sprachen; die normative Regel steht nicht unter ihren Stellen.

Jeder Befund ist ein Fehlschlag (Exit-Code 1).
"""

import pathlib
import re
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
CONFORMANCE = ROOT / "conformance"

RULE_DEF = re.compile(r"^(?:\*\*|)R-(\d+)\.(\d+)(?:[ (*]|\.\*\*)", re.M)
RULE_REF = re.compile(r"(?<![\w/-])R-(\d+)\.(\d+)(?![\d/])")
STATEMENT_DEF = re.compile(r"^\| (R-\d+\.\d+/[a-z]+) \|", re.M)
STATEMENT_REF = re.compile(r"(?<![\w-])(R-\d+\.\d+/[a-z]+)\b")
INV_DEF = re.compile(r"^\| (INV-\d+) \|", re.M)
INV_REF = re.compile(r"\b(INV-\d+)\b")
V_DEF = re.compile(r"^(?:\| |\*\*|- \[\w+\] )(V-\d+(?:\.\d+)?)\b", re.M)
V_REF = re.compile(r"(?<![\w-])(V-\d+(?:\.\d+)?)(?![\d.]*\d)")
DECISION_DEF = re.compile(r"^## (\d+[a-z]?)\. ", re.M)
DECISION_REF = re.compile(r"(?:§ ?|\bEntscheidung(?:en)? |\b[Dd]ecisions? )(\d+[a-z]?)\b")
LINK = re.compile(r"\]\((\./[^)#]+)(?:#L(\d+))?\)")
TEST_NAME = re.compile(r"`([a-z]\d+[a-z]?_[A-Za-z0-9_]+)(?:\.cres)?`")
CODE = re.compile(r"^```[^\n]*\n(.*?)^```", re.M | re.S)
SENTENCE_END = re.compile(r"[.!?:;](?=\s|$|[“”\"')*|])")
ABBREVIATION = re.compile(r"\b(?:z\. ?B|d\. ?h|u\. ?a|s\. ?[ou]|bzw|usw|ff|vgl|ca|Nr|etc|e\.g|i\.e|cf|vs)\.")
DEFINITION_ROW = re.compile(r"^\| [^|]+ \| (R-\d+\.\d+) \| ((?:R-\d+\.\d+(?:, )?)+) \|[ \t]*$", re.M)
PROPOSAL_NAMES = {"V-x", "V-y", "V-z", "V-w"}
# Regeln, die eine Entscheidung aus der Standardbibliothek herausgenommen hat; ihre Nummern
# werden nicht wieder vergeben, und die Entscheidungen nennen sie als „früher“ (V-13.84, V-13.85).
RETIRED = {f"R-13.{n}" for n in list(range(53, 58)) + list(range(86, 94))}


def documents():
    docs = sorted(p for p in ROOT.glob("Cres *.md") if "Implementation Plan" not in p.name)
    return [p for p in docs if not p.name.endswith(".de.md")], [p for p in docs if p.name.endswith(".de.md")]


def text(p):
    return p.read_text(encoding="utf-8")


def strip_code(block):
    out = []
    for line in block.splitlines():
        line = re.sub(r'"(?:[^"\\]|\\.)*"', '""', line)
        line = re.sub(r"'(?:[^'\\]|\\.)*'", "''", line)
        line = line.split("//", 1)[0].split("#", 1)[0] if not line.lstrip().startswith("#") else ""
        line = line.rstrip()
        if "`" in line:
            continue        # Erläuterung in Prosa innerhalb eines Formelblocks, übersetzt
        if line.strip():
            out.append(line)
    return out


def structure(t):
    return {
        "rules": [f"R-{a}.{b}" for a, b in RULE_DEF.findall(t)],
        "statements": STATEMENT_DEF.findall(t),
        "invariants": INV_DEF.findall(t),
        "proposals": V_DEF.findall(t),
        "headings": [len(m) for m in re.findall(r"^(#+) ", t, re.M)],
        "table rows": len(re.findall(r"^\|", t, re.M)),
        "code": [strip_code(b) for b in CODE.findall(t)],
    }


def sections(t):
    """Absätze, Listenpunkte und Tabellenzeilen je Abschnitt, mit Zeilennummer, ohne Codeblöcke."""
    out, code = [[]], False
    for n, line in enumerate(t.splitlines(), start=1):
        if line.startswith("```"):
            code = not code
        elif not code and re.match(r"#+ ", line):
            out.append([])
        elif not code and line.strip():
            out[-1].append((n, line))
    return out


def measure(line):
    """Zahl der Sätze (grob: Satzzeichen vor Leerraum) und der Wörter; ein Codestück ist ein Wort."""
    line = re.sub(r"`[^`]*`", "x", line)
    line = re.sub(r"\]\([^)]*\)", "]", line)
    line = re.sub(r"\d+(?:\.\d+)+", "1", line)
    line = ABBREVIATION.sub("x", line)
    return len(SENTENCE_END.findall(line)), len(re.findall(r"\w+", line))


def compare_paragraphs(name, en, de):
    """Absätze, in denen eine Fassung mindestens zwei Sätze weniger hat oder deutlich kürzer ist."""
    problems = []
    for x, y in zip(sections(en), sections(de)):
        if len(x) != len(y):
            at = (x or [(0, "")])[0][0]
            problems.append(f"{name}:{at}: section with {len(x)} paragraphs, German version {len(y)}")
            continue
        for (n, u), (_, v) in zip(x, y):
            (su, wu), (sv, wv) = measure(u), measure(v)
            if abs(su - sv) > 1 or wv >= 15 and not 0.8 < wu / wv < 2:
                problems.append(f"{name}:{n}: {su} sentences and {wu} words, German version {sv} and {wv}: "
                                "is a sentence missing?")
    return problems


def rule_texts(docs):
    """Je Regel ihr Text: von ihrer Kennung bis zur nächsten Regel oder Überschrift."""
    out = {}
    for p in docs:
        if any(x in p.name for x in ("Rule Catalog", "Design Decisions", "Conformance Tests")):
            continue
        rule, code = None, False
        for line in text(p).splitlines():
            if line.startswith("```"):
                code = not code
            m = None if code else RULE_DEF.match(line)
            if m:
                rule = f"R-{m.group(1)}.{m.group(2)}"
            elif not code and re.match(r"#+ ", line):
                rule = None
            if rule:
                out[rule] = out.get(rule, "") + line + "\n"
    return out


def one_place(docs):
    """Abschnitt 5 des Aussagenkatalogs: (Zahl der Festlegungen, Befunde)."""
    catalog = next((p for p in docs if "Rule Catalog" in p.name), None)
    if catalog is None:
        return 0, []
    texts, problems, rows = rule_texts(docs), [], DEFINITION_ROW.findall(text(catalog))
    for rule, places in rows:
        for place in places.split(", "):
            if place == rule or place not in texts:
                problems.append(f"{catalog.name}: {rule}: {place} is no other rule of a chapter")
            elif not re.search(re.escape(rule) + r"(?![\d/])", texts[place]):
                problems.append(f"{catalog.name}: {place} repeats what {rule} lays down, but does not name it")
    if not rows:
        problems.append(f"{catalog.name}: no table of the definitions in one place")
    return len(rows), problems


def main():
    verbose = "-v" in sys.argv
    english, german = documents()
    problems = []
    all_docs = english + german

    rules, statements, invariants, proposals, decisions = set(), set(), set(), set(), set()
    for p in all_docs:
        t = text(p)
        rules |= {f"R-{a}.{b}" for a, b in RULE_DEF.findall(t)}
        statements |= set(STATEMENT_DEF.findall(t))
        invariants |= set(INV_DEF.findall(t))
        proposals |= set(V_DEF.findall(t))
        if "Design Decisions" in p.name:
            decisions |= set(DECISION_DEF.findall(t))

    # 1. Verweise
    for p in all_docs:
        t = text(p)
        lines = t.splitlines()
        for n, line in enumerate(lines, start=1):
            for a, b in RULE_REF.findall(line):
                if f"R-{a}.{b}" not in rules and f"R-{a}.{b}" not in RETIRED:
                    problems.append(f"{p.name}:{n}: unknown rule R-{a}.{b}")
            for s in STATEMENT_REF.findall(line):
                if s not in statements:
                    problems.append(f"{p.name}:{n}: unknown statement {s}")
            for s in INV_REF.findall(line):
                if s not in invariants:
                    problems.append(f"{p.name}:{n}: unknown invariant {s}")
            for s in V_REF.findall(line):
                if s not in proposals and s not in PROPOSAL_NAMES:
                    problems.append(f"{p.name}:{n}: unknown proposal {s}")
            for d in DECISION_REF.findall(line):
                if d not in decisions:
                    problems.append(f"{p.name}:{n}: unknown decision {d}")
            for target, ln in LINK.findall(line):
                f = ROOT / urllib.parse.unquote(target[2:])
                if not f.exists():
                    problems.append(f"{p.name}:{n}: link to missing file {target}")
                elif ln and int(ln) > len(text(f).splitlines()):
                    problems.append(f"{p.name}:{n}: link to missing line {target}#L{ln}")

    # 2. Sprachfassungen
    for p in english:
        de = p.with_name(p.name[:-3] + ".de.md")
        if not de.exists():
            problems.append(f"{p.name}: no German version")
            continue
        a, b = structure(text(p)), structure(text(de))
        for key in ("rules", "statements", "invariants", "proposals"):
            if a[key] != b[key]:
                only_en = [x for x in a[key] if x not in b[key]]
                only_de = [x for x in b[key] if x not in a[key]]
                detail = f"only English {only_en[:5]}, only German {only_de[:5]}" if only_en or only_de else "different order"
                problems.append(f"{p.name}: {key} differ from the German version ({detail})")
        if a["headings"] != b["headings"]:
            problems.append(f"{p.name}: headings differ from the German version ({len(a['headings'])} against {len(b['headings'])})")
        else:
            problems += compare_paragraphs(p.name, text(p), text(de))
        if a["table rows"] != b["table rows"]:
            problems.append(f"{p.name}: {a['table rows']} table rows, German version {b['table rows']}")
        if len(a["code"]) != len(b["code"]):
            problems.append(f"{p.name}: {len(a['code'])} code blocks, German version {len(b['code'])}")
        else:
            for k, (x, y) in enumerate(zip(a["code"], b["code"]), start=1):
                if x != y:
                    diff = next((i for i, (u, v) in enumerate(zip(x, y)) if u != v), min(len(x), len(y)))
                    show = (x[diff] if diff < len(x) else "<end>")[:70]
                    problems.append(f"{p.name}: code block {k} differs from the German version near: {show}")

    # 4. Festlegungen an einer Stelle
    defined, found = one_place(english)
    problems += found + one_place(german)[1]

    # 3. Tests
    files = {}
    for f in CONFORMANCE.rglob("*.cres"):
        if f.parent.name in ("accepted", "rejected", "runtime"):
            files.setdefault(f.stem, f)
    for f in CONFORMANCE.rglob("cres.yaml"):
        if f.parent.parent.name in ("accepted", "rejected", "runtime"):
            files.setdefault(f.parent.name, f.parent)
    named = set()
    for p in all_docs:
        for n, line in enumerate(text(p).splitlines(), start=1):
            for name in TEST_NAME.findall(line):
                if p in english:
                    named.add(name)
                if name not in files:
                    problems.append(f"{p.name}:{n}: test {name} does not exist")
    unnamed = sorted(set(files) - named)
    if verbose:
        for name in unnamed:
            print(f"note: {files[name].relative_to(ROOT).as_posix()} is named by no document")

    for line in problems if verbose else problems[:400]:
        print(line)
    if len(problems) > 400 and not verbose:
        print(f"... {len(problems) - 400} more (-v)")
    print(f"spec_check: {len(english)} documents and their German versions, {len(rules)} rules, "
          f"{len(statements)} statements, {len(proposals)} proposals, {len(decisions)} decisions, {defined} definitions in one place, "
          f"{len(files) - len(unnamed)} of {len(files)} tests named: {len(problems)} findings")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
