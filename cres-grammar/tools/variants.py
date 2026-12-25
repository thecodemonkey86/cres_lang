"""Abgewandelte Konformitätstests: dieselben Programme in einer anderen Schreibweise.

Aufruf (aus dem Projektverzeichnis):

    python -X utf8 cres-grammar/tools/variants.py parens|rename|order|fmt [--out DIR]
                                                  [--only TEXT] [--crescc CRESCC]

Schreibt eine Kopie von conformance/ nach DIR/conformance (Vorgabe:
cres-compiler/build/variants/NAME), in der jede .cres-Datei abgewandelt ist. Jede
Abwandlung ändert nur die Schreibweise; das Urteil jedes Tests (übersetzt, abgelehnt in
der markierten Zeile, Ausgabe und Exit-Code) bleibt gleich. Die Kopie prüfen die
gewöhnlichen Testläufer:

    crescc test [--interp] DIR        cresc test DIR

Abwandlungen:
  parens  setzt Gruppierungsklammern um Teilausdrücke (R-8.6: Klammern ändern nur die
          Gruppierung): Operanden, Initialisierer, Argumente, Bedingungen, Ziele von
          Zuweisungen, Lambdas und die Anfänge von Zugriffsketten. Ausgenommen sind Stellen,
          an denen Klammern laut Spezifikation etwas anderes bedeuten: der Aufgerufene eines
          Aufrufs ((a.m)(x) ruft einen Funktionswert), eine Kette hinter ?. ((a?.b).c bricht
          die Kurzschlusskette, R-6.16) und das Literal hinter einem Minus (-128 ist ein
          Literal, -(128) nicht, R-4.7).
  rename  (M53) gibt den Namen, die ein Test selbst vereinbart, andere Namen: Klassen, Mixins,
          Enums, Varianten, Methoden und Felder überall, Parameter, lokale Variablen und
          Typ-Parameter dort, wo sie ohne Punkt stehen, auch in den Platzhaltern von $"…".
          Ein Projekttest wird als Ganzes umbenannt. Unverändert bleiben Namen, die die
          Standardbibliothek vereinbart oder hinter einem Punkt benutzt (eine Methode `length`
          eines Tests und `.length` eines Vektors sind sonst nicht zu trennen), Namen aus
          extern-Klassen (sie sind C-Symbole), Namen, die als Wort im Testkopf stehen
          (erwartete Ausgabe, etwa ein Klassenname in einer Fehlermeldung) und `main`.
  order   (M53) kehrt die Reihenfolge der Typen einer Datei um und in jeder Klasse die der
          Methoden, Konstruktoren und Destruktoren unter derselben Sichtbarkeit. Felder und
          Mixin-Importe behalten ihre Reihenfolge untereinander (Initialisierung und
          Freigabe hängen an ihr) und stehen danach hinter den Methoden. Kommentare über
          einem Stück wandern mit. Dateien mit Direktiven bleiben unverändert, ebenso eine
          Gruppe, in der die Marke FEHLER oder WARNUNG in der Kopfzeile eines Stücks steht
          (von zwei gleichen Vereinbarungen wird die spätere gemeldet; ebenso von zwei Mixins,
          die einander importieren), und Dateien, deren Testkopf eine Zeile nennt (`(line 20)`)
          oder einen Zyklus statischer Konstanten (er wird an der ersten gemeldet).
  fmt     (M53) schickt jede Datei durch `crescc fmt` (--crescc, Vorgabe
          cres-compiler/build/crescc).

parens und rename lassen die Zeilen gleich; order und fmt verschieben Zeilen, die Marken
FEHLER und WARNUNG wandern mit ihrer Zeile. Unverändert bleiben Dateien mit einem erwarteten
Syntaxfehler und Bibliotheken in einem Verzeichnis (registry/), deren Prüfsummen in
cres.lock stehen.
"""

import argparse
import pathlib
import re
import shutil
import subprocess
import sys
import zlib

TOOLS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

from run_tests import CONFORMANCE, ROOT, CresParser, interp_holes, literal_end, parse  # noqa: E402

DEFAULT_OUT = ROOT.parent / "cres-compiler" / "build" / "variants"


def span(ctx):
    """Zeile und Spalte des ersten und des letzten Zeichens; der Präprozessor ersetzt ganze
    Zeilen durch Leerzeilen, deshalb stimmen Zeile und Spalte, nicht aber der Zeichenindex."""
    return (ctx.start.line, ctx.start.column), end_of(ctx.stop)


def end_of(token):
    return token.line, token.column + len(token.text) - 1


def op_text(op):
    return op.getChild(0).getText()


def paren_spans(tree):
    """Zeichenbereiche (Anfang, Ende einschließlich), die geklammert werden."""
    spans = set()

    def add(ctx):
        if ctx is not None and ctx.start is not None and ctx.stop is not None:
            a, b = span(ctx)
            if a <= b:
                spans.add((a, b))

    def visit(node):
        if not hasattr(node, "getChildCount"):
            return
        P = CresParser
        if isinstance(node, P.ExpressionContext):
            parent = node.parentCtx
            # schon geklammert: ( expression )
            if not (isinstance(parent, P.PrimaryContext) and parent.getChildCount() == 3):
                add(node)
        elif isinstance(node, P.BinaryExprContext) and node.getChildCount() >= 3:
            kids = node.binaryExpr()
            for kid in kids:
                add(kid)
        elif isinstance(node, P.UnaryExprContext) and node.getChildCount() == 2:
            operand = node.unaryExpr()
            sign = node.getChild(0).getText()
            literal = (operand.postfixExpr() is not None and not operand.postfixExpr().postfixOp()
                       and operand.postfixExpr().primary().literal() is not None)
            if not (sign == "-" and literal):
                add(operand)
        elif isinstance(node, P.CoalesceExprContext) and node.getChildCount() == 3:
            add(node.binaryExpr())
            add(node.coalesceExpr())
        elif isinstance(node, P.ConditionalExprContext) and node.getChildCount() > 1:
            add(node.coalesceExpr())
        elif isinstance(node, P.ExprStatementContext):
            target = node.unaryExpr()
            if target is not None:
                add(target)
        elif isinstance(node, P.PostfixExprContext):
            primary = node.primary()
            ops = node.postfixOp()
            if primary.BASE() is None:
                for k in range(len(ops)):
                    if op_text(ops[k]) == "(":
                        continue            # Aufgerufener eines Aufrufs
                    if any(op_text(o) == "?." for o in ops[:k]):
                        break               # Kette hinter ?.
                    if k == 0:
                        add(primary)
                    else:
                        spans.add(((primary.start.line, primary.start.column), end_of(ops[k - 1].stop)))
        for i in range(node.getChildCount()):
            visit(node.getChild(i))

    visit(tree)
    return spans


def parenthesize(source):
    """Liefert den abgewandelten Text oder None, wenn die Datei nicht parst."""
    tree, collector = parse(source)
    if collector.errors or tree is None:
        return None
    spans = paren_spans(tree)
    opens, closes = {}, {}
    for a, b in spans:
        opens[a] = opens.get(a, 0) + 1
        closes[b] = closes.get(b, 0) + 1
    out = []
    for n, line in enumerate(source.split("\n"), start=1):
        for c, ch in enumerate(line):
            out.append("(" * opens.get((n, c), 0))
            out.append(ch)
            out.append(")" * closes.get((n, c), 0))
        out.append("\n")
    return "".join(out)[:-1]


# ---------------------------------------------------------------- rename (M53)

STD = ROOT.parent / "cresc" / "std"
SELECTORS = (".", "?.", "::")
ASCII_START = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_"
ASCII_PART = ASCII_START + "0123456789"


def interp_end(text, i):
    """Index hinter dem Interpolationsliteral, das bei text[i] ($) beginnt."""
    k = i + 2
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
            k += 2                          # geschweifte Klammer als Text: `$"{{{x}"` endet am Anführungszeichen (M53)
            continue
        if e == "{":
            level += 1
        elif e == "}":
            level -= 1
        k += 1
    return k + 1


def scan(text):
    """Zerlegt Quelltext in (Art, Text): comment, string, interp, name, number, space, op.
    Die Texte ergeben aneinandergehängt wieder den Quelltext."""
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and text[i + 1:i + 2] == "/":
            j = text.find("\n", i)
            j = n if j < 0 else j
            kind = "comment"
        elif c == "/" and text[i + 1:i + 2] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            kind = "comment"
        elif c == "\"" or c == "'":
            j = min(n, literal_end(text, i, c))
            kind = "string"
        elif c == "$" and text[i + 1:i + 2] == "\"":
            j = min(n, interp_end(text, i))
            kind = "interp"
        elif c in ASCII_START:
            j = i + 1
            while j < n and text[j] in ASCII_PART:
                j += 1
            kind = "name"
        elif c.isdigit():
            j = i + 1
            while j < n and text[j] in ASCII_PART:
                j += 1
            kind = "number"
        elif c.isspace():
            j = i + 1
            while j < n and text[j].isspace():
                j += 1
            kind = "space"
        else:
            j = i + 2 if text[i:i + 2] in ("?.", "::", "..") else i + 1
            kind = "op"
        yield kind, text[i:j]
        i = j


def rename_text(text, decide):
    """Der Text mit umbenannten Namen; decide(Name, ohne Punkt davor) liefert den neuen Namen."""
    out = []
    prev = ""
    for kind, tok in scan(text):
        if kind == "name":
            tok = decide(tok, prev not in SELECTORS)
        elif kind == "interp" and len(tok) >= 3:
            body = tok[2:-1]
            for start, expr, _spec in reversed(interp_holes(body)):
                body = body[:start] + rename_text(expr, decide) + body[start + len(expr):]
            tok = tok[:2] + body + tok[-1:]
        if kind not in ("space", "comment"):
            prev = tok
        out.append(tok)
    return "".join(out)


def idents(ctx):
    found = ctx.identifier()
    if found is None:
        return []
    return found if isinstance(found, list) else [found]


def declared_names(tree):
    """(überall umzubenennende Namen, nur ohne Punkt umzubenennende Namen, feste Namen)."""
    members, local, keep = set(), set(), set()
    P = CresParser

    def visit(node, extern):
        if not hasattr(node, "getChildCount"):
            return
        if isinstance(node, (P.ExternClassDeclContext, P.HandleDeclContext)):
            extern = True
        target = keep if extern else members
        if isinstance(node, (P.ClassDeclContext, P.ExternClassDeclContext, P.MixinDeclContext, P.EnumDeclContext,
                             P.MethodDeclContext, P.AbstractMethodDeclContext, P.ExternMethodDeclContext,
                             P.RequirementContext, P.FieldDeclContext, P.EnumVariantContext, P.HandleDeclContext)):
            target.update(i.getText() for i in idents(node))
        elif isinstance(node, (P.TypeParamContext, P.ParamContext, P.LocalVarDeclContext, P.RefDeclContext,
                               P.CatchClauseContext, P.MainDeclContext, P.TupleDeclContext, P.ForPartContext,
                               P.PartsParamContext, P.ForEachStmtContext)):
            local.update(i.getText() for i in idents(node))
        elif isinstance(node, P.UsingDeclContext):
            keep.update(i.getText() for i in idents(node))
        elif isinstance(node, P.PatternContext):
            names = idents(node)
            if node.staticRef() is None:
                names = names[1:]           # der erste Name ist die Konstante oder Variante
            local.update(i.getText() for i in names)
        for i in range(node.getChildCount()):
            visit(node.getChild(i), extern)

    visit(tree, False)
    return members, local, keep


_std_names = None


def std_names():
    """Namen, die die Standardbibliothek vereinbart (Typen und Member) oder hinter einem Punkt
    benutzt (auch die eingebauten Methoden, die sie selbst aufruft)."""
    global _std_names
    if _std_names is None:
        names = set()
        for path in sorted(STD.rglob("*.cres")):
            depth = parens = 0
            prev = ""
            for kind, tok in scan(path.read_text(encoding="utf-8")):
                if kind == "op":
                    if tok == "{":
                        depth += 1
                    elif tok == "}":
                        depth -= 1
                    elif tok == "(":
                        parens += 1
                    elif tok == ")":
                        parens -= 1
                elif kind == "name" and (prev in SELECTORS or (depth <= 1 and parens == 0)):
                    names.add(tok)
                if kind not in ("space", "comment"):
                    prev = tok
        # eingebaute Methoden von string, Vektoren, Zahlen und Ketten (seq, bytes, toUpper) stehen
        # in keiner Quelle der Bibliothek, sondern als Text in Prüfung und Umschreibung
        for path in BUILTIN_SOURCES:
            for kind, tok in scan(path.read_text(encoding="utf-8")):
                if kind == "string" and HEAD_WORD.fullmatch(tok[1:-1]):
                    names.add(tok[1:-1])
        _std_names = names
    return _std_names


HEAD_WORD = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
BUILTIN_SOURCES = [ROOT.parent / "cres-compiler" / "front" / "src" / "compiler" / part
                   for part in ("sema/Checker.cres", "sema/Program.cres", "syntax/Desugar.cres")]


def head_words(text, mark):
    """Die Wörter der Kopfzeilen (Kommentarzeilen am Anfang): erwartete Ausgaben und Meldungen."""
    words = set()
    for line in text.split("\n"):
        if not line.startswith(mark):
            break
        words.update(HEAD_WORD.findall(line))
    return words


def new_name(name, taken):
    pick = zlib.crc32(name.encode("utf-8")) % 3
    cand = (name + "_2", "q" + name[:1].upper() + name[1:], name + "X")[pick]
    while cand in taken:
        cand += "_"
    return cand


def rename_unit(texts, head=""):
    """Benennt die Dateien eines Tests um: texts ist {Schlüssel: Quelltext} (LF), head der Text
    der Kopfdatei eines Projekttests. Liefert {Schlüssel: neuer Text} oder None, wenn eine Datei
    nicht parst."""
    members, local, keep, used = set(), set(), {"main"}, set()
    for text in texts.values():
        tree, collector = parse(text)
        if collector.errors or tree is None:
            return None
        m, l, k = declared_names(tree)
        members |= m
        local |= l
        keep |= k
        keep |= head_words(text, "//")
        used.update(tok for kind, tok in scan(text) if kind == "name")
    keep |= head_words(head, "#")
    fixed = std_names() | keep
    everywhere = members - fixed
    bare = local - members - fixed
    taken = set(used) | fixed
    names = {}
    for name in sorted(everywhere | bare):
        names[name] = new_name(name, taken)
        taken.add(names[name])

    def decide(name, is_bare):
        if name in everywhere or (is_bare and name in bare):
            return names[name]
        return name

    return {key: rename_text(text, decide) for key, text in texts.items()}


# ---------------------------------------------------------------- order (M53)

def has_directive(source):
    return any(line.lstrip().startswith("#") for line in source.split("\n"))


def reordered_lines(lines, groups):
    """Setzt die Zeilen neu zusammen: groups ist eine Liste von (erste Zeile, [Stücke in neuer
    Reihenfolge]) über lückenlose Zeilenbereiche; ein Stück ist (erste, letzte Zeile), 1-basiert."""
    out = []
    at = 1
    for first, chunks in sorted(groups):
        out += lines[at - 1:first - 1]
        for a, b in chunks:
            out += lines[a - 1:b]
        at = max(b for _, b in chunks) + 1
    out += lines[at - 1:]
    return out


MARKED = re.compile(r"//\s*(FEHLER|WARNUNG)")
IN_ORDER = re.compile(r"^// Erwartet:.*(\(line \d+\)|von sich selbst ab)", re.M)


def marked_head(nodes, lines):
    """Steht die Marke eines erwarteten Fehlers in der Kopfzeile eines der Knoten? Dann hängt die
    Meldung an der Reihenfolge (von zwei gleichen Vereinbarungen wird die spätere gemeldet), und
    die Stücke bleiben, wo sie sind."""
    return any(MARKED.search(lines[node.start.line - 1]) for node in nodes)


def marked_member(nodes, lines):
    """Steht die Marke in der Kopfzeile eines der Knoten, eines Members einer extern-Klasse oder am
    Import eines Mixins? Von zwei extern-Klassen, die dasselbe C-Symbol verschieden vereinbaren, und
    von zwei Mixins, die einander importieren, wird die spätere gemeldet."""
    for node in nodes:
        depth = 0
        head = lines[node.start.line - 1]
        deep = 1 if "extern" in head else 0
        for number in range(node.start.line, node.stop.line + 1):
            line = lines[number - 1]
            if MARKED.search(line) and (depth <= deep or ("mixin" in head and line.lstrip().startswith("import "))):
                return True
            for kind, tok in scan(line):
                if kind == "op" and tok in "{}":
                    depth += 1 if tok == "{" else -1
    return False


def chunks_of(nodes, before):
    """Zeilenbereiche der Knoten: jeder beginnt hinter dem vorigen (Kommentare darüber wandern
    mit), der erste in der Zeile hinter `before`. None, wenn zwei Stücke eine Zeile teilen."""
    chunks = []
    last = before
    for node in nodes:
        if node.start.line <= last:
            return None
        chunks.append((last + 1, node.stop.line))
        last = node.stop.line
    return chunks


def reorder_members(source):
    tree, collector = parse(source)
    if collector.errors or tree is None:
        return None
    P = CresParser
    groups = []
    lines = source.split("\n")
    for decl in tree.typeDecl():
        cls = decl.classDecl()
        if cls is None:
            continue
        members = cls.classMember()
        if not members:
            continue
        close = cls.stop.line
        sections = [[]]
        starts = [None]
        for m in members:
            if m.accessLabel() is not None:
                sections.append([])
                starts.append(m.stop.line)
            else:
                sections[-1].append(m)
        # vor der ersten Marke: hinter der Zeile mit der öffnenden Klammer
        brace = next(cls.getChild(i) for i in range(cls.getChildCount()) if cls.getChild(i).getText() == "{")
        starts[0] = brace.symbol.line
        for before, section in zip(starts, sections):
            if len(section) < 2 or section[-1].stop.line >= close or marked_head(section, lines):
                continue
            chunks = chunks_of(section, before)
            if chunks is None:
                continue
            kept = [c for m, c in zip(section, chunks) if m.fieldDecl() is not None or m.mixinImport() is not None]
            moved = [c for m, c in zip(section, chunks) if m.fieldDecl() is None and m.mixinImport() is None]
            if moved[::-1] + kept != chunks:
                groups.append((chunks[0][0], moved[::-1] + kept))
    if not groups:
        return source
    return "\n".join(reordered_lines(source.split("\n"), groups))


def reorder_types(source):
    tree, collector = parse(source)
    if collector.errors or tree is None:
        return None
    P = CresParser
    decls = [tree.getChild(i) for i in range(tree.getChildCount())
             if isinstance(tree.getChild(i), (P.TypeDeclContext, P.MainDeclContext))]
    if len(decls) < 2 or marked_member(decls, source.split("\n")):
        return source
    chunks = chunks_of(decls, decls[0].start.line - 1)
    if chunks is None:
        return source
    lines = source.split("\n")
    # eine Datei ohne Zeilenende am Schluss: das letzte Stück endet sonst ohne Umbruch mitten im Text
    if chunks[-1][1] == len(lines):
        lines.append("")
    return "\n".join(reordered_lines(lines, [(chunks[0][0], chunks[::-1])]))


def reorder(source):
    """Liefert den Text mit umgestellten Typen und Membern oder None, wenn die Datei nicht parst."""
    if has_directive(source) or IN_ORDER.search(source):
        return source
    step = reorder_members(source)
    if step is None:
        return None
    return reorder_types(step)


# ---------------------------------------------------------------- Aufruf

VARIANTS = {"parens": parenthesize, "order": reorder}
UNIT_VARIANTS = ("rename",)
TOOL_VARIANTS = ("fmt",)


def units_of(target):
    """Die Tests der Kopie: (Kopfdatei oder None, [.cres-Dateien])."""
    kinds = ("accepted", "rejected", "runtime")
    projects = sorted(p.parent for p in target.rglob("cres.yaml") if p.parent.parent.name in kinds)
    units = [(proj / "cres.yaml", sorted(proj.rglob("*.cres"))) for proj in projects]
    for path in sorted(target.rglob("*.cres")):
        if not any(proj in path.parents for proj in projects):
            units.append((None, [path]))
    return units


def read_lf(path):
    raw = path.read_bytes()
    return raw.decode("utf-8").replace("\r\n", "\n"), b"\r\n" in raw


def write_like(path, text, crlf):
    if crlf:
        text = text.replace("\n", "\r\n")
    path.write_bytes(text.encode("utf-8"))


def main():
    # Tief geschachtelte Tests brauchen wie in run_tests.py mehr als 1000 Ebenen
    sys.setrecursionlimit(20000)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("variant", choices=sorted([*VARIANTS, *UNIT_VARIANTS, *TOOL_VARIANTS]))
    ap.add_argument("--out", type=pathlib.Path, help="Zielordner (enthält danach conformance/)")
    ap.add_argument("--only", help="nur Dateien abwandeln, deren Pfad diesen Text enthält")
    exe = "crescc.exe" if sys.platform == "win32" else "crescc"
    ap.add_argument("--crescc", type=pathlib.Path, default=ROOT.parent / "cres-compiler" / "build" / exe,
                    help="crescc für die Abwandlung fmt")
    args = ap.parse_args()
    out = (args.out or DEFAULT_OUT / args.variant).resolve()
    target = out / "conformance"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(CONFORMANCE, target, ignore=shutil.ignore_patterns("build"))

    def wanted(path):
        rel = path.relative_to(target)
        if args.only and args.only not in rel.as_posix():
            return False
        return "registry" not in rel.parts  # Bibliotheken im Verzeichnis: Prüfsummen in cres.lock

    changed = kept = same = 0
    if args.variant in VARIANTS:
        transform = VARIANTS[args.variant]
        for path in sorted(target.rglob("*.cres")):
            if not wanted(path):
                continue
            # der Präprozessor ersetzt Zeilen, nicht Zeichen: mit LF gelesen stimmen die Stellen
            text, crlf = read_lf(path)
            new = transform(text)
            if new is None:
                kept += 1                   # erwarteter Syntaxfehler: unverändert lassen
            elif new == text:
                same += 1
            else:
                write_like(path, new, crlf)
                changed += 1
    elif args.variant in UNIT_VARIANTS:
        for head, files in units_of(target):
            files = [f for f in files if wanted(f)]
            if not files:
                continue
            loaded = {f: read_lf(f) for f in files}
            head_text = head.read_text(encoding="utf-8") if head is not None else ""
            new = rename_unit({f: t for f, (t, _) in loaded.items()}, head_text)
            if new is None:
                kept += len(files)
                continue
            for f, text in new.items():
                if text == loaded[f][0]:
                    same += 1
                else:
                    write_like(f, text, loaded[f][1])
                    changed += 1
    else:
        if not args.crescc.is_file():
            sys.exit(f"{args.crescc} was not found. Build crescc with the bootstrap script first.")
        for path in sorted(target.rglob("*.cres")):
            if not wanted(path):
                continue
            before = path.read_bytes()
            done = subprocess.run([str(args.crescc), "fmt", str(path)], capture_output=True)
            if done.returncode != 0:
                kept += 1                   # erwarteter Syntaxfehler: crescc fmt lässt die Datei, wie sie ist
            elif path.read_bytes() == before:
                same += 1
            else:
                changed += 1
    print(f"{args.variant}: {changed} files rewritten, {same} already in this form, "
          f"{kept} left unchanged (syntax errors) in {target}")


if __name__ == "__main__":
    main()
