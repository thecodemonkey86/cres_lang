"""Abgewandelte Konformitätstests: dieselben Programme in einer anderen Schreibweise.

Aufruf (aus dem Projektverzeichnis):

    python -X utf8 cres-grammar/tools/variants.py parens [--out DIR] [--only TEXT]

Schreibt eine Kopie von conformance/ nach DIR/conformance (Vorgabe:
cres-compiler/build/variants/parens), in der jede .cres-Datei abgewandelt ist. Jede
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

Die Datei bleibt zeilengleich, damit FEHLER- und WARNUNG-Marken stimmen. Unverändert bleiben
Dateien mit einem erwarteten Syntaxfehler und Bibliotheken in einem Verzeichnis (registry/),
deren Prüfsummen in cres.lock stehen.
"""

import argparse
import pathlib
import shutil
import sys

TOOLS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

from run_tests import CONFORMANCE, ROOT, CresParser, parse  # noqa: E402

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


VARIANTS = {"parens": parenthesize}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("variant", choices=sorted(VARIANTS))
    ap.add_argument("--out", type=pathlib.Path, help="Zielordner (enthält danach conformance/)")
    ap.add_argument("--only", help="nur Dateien abwandeln, deren Pfad diesen Text enthält")
    args = ap.parse_args()
    out = (args.out or DEFAULT_OUT / args.variant).resolve()
    target = out / "conformance"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(CONFORMANCE, target, ignore=shutil.ignore_patterns("build"))
    transform = VARIANTS[args.variant]
    changed = kept = 0
    for path in sorted(target.rglob("*.cres")):
        rel = path.relative_to(target).as_posix()
        if args.only and args.only not in rel:
            continue
        if "registry" in path.relative_to(target).parts:
            continue                        # Bibliotheken im Verzeichnis: Prüfsummen in cres.lock
        raw = path.read_bytes()
        crlf = b"\r\n" in raw
        # der Präprozessor ersetzt Zeilen, nicht Zeichen: mit LF gelesen stimmen die Stellen
        text = raw.decode("utf-8").replace("\r\n", "\n")
        new = transform(text)
        if new is None:
            kept += 1                       # erwarteter Syntaxfehler: unverändert lassen
            continue
        if crlf:
            new = new.replace("\n", "\r\n")
        path.write_bytes(new.encode("utf-8"))
        changed += 1
    print(f"{args.variant}: {changed} files rewritten, {kept} left unchanged (syntax errors) in {target}")


if __name__ == "__main__":
    main()
