"""Bedingte Kompilierung für Cres: löst #if / #elif / #else / #endif auf.

Bedingungen bestehen aus Symbolen, true, false, !, &&, || und Klammern, z. B.
    #if debug && !windows
Jedes andere Schlüsselwort darin ist ein Fehler.

Vordefiniert ist genau eines von debug oder release sowie das Betriebssystem
(windows, linux, macos); weitere Symbole kommen aus der Projektdatei.
Symbole können im Quelltext nicht definiert werden (kein #define).

Direktiven und die Zeilen inaktiver Zweige werden durch Leerzeilen ersetzt,
damit Zeilennummern in Fehlermeldungen stimmen. Inaktive Zweige werden nicht
geprüft. Direktiven und ihre Bedingungen werden immer geprüft, auch in
inaktiven Zweigen. Sie werden zeilenweise erkannt, bevor es Kommentare gibt, also
auch in einem Blockkommentar.
"""

import re

from CresLexer import CresLexer


class DirectiveError(Exception):
    pass


# Reservierte Wörter (Kapitel 2): die Wörter des Lexers außer main und where, die auch Namen sind
# (Cres.g4, identifier)
_KEYWORDS = set(re.findall(r"'([a-z][a-z0-9]*)'", " ".join(CresLexer.literalNames))) - {"main", "where"}

# Leerraum in einer Direktivzeile wie im übrigen Quelltext (Kapitel 2), kein anderes
# Unicode-Leerzeichen
_BLANK = " \t\r"
_TOKEN = re.compile(r"[ \t\r]*(?:(&&|\|\||!|\(|\))|([A-Za-z_][A-Za-z_0-9]*))")


def _tokenize(text, number):
    tokens, pos = [], 0
    text = text.strip(_BLANK)
    while pos < len(text):
        match = _TOKEN.match(text, pos)
        if not match:
            wrong = text[pos:].lstrip(_BLANK)[0]
            raise DirectiveError(f"Line {number}: invalid condition: unexpected character {wrong!r}")
        tokens.append(match.group(1) or match.group(2))
        pos = match.end()
    return tokens


def evaluate(text, symbols, number):
    """Wertet eine Bedingung aus; && bindet stärker als ||."""
    tokens = _tokenize(text, number)
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take():
        nonlocal pos
        token = peek()
        pos += 1
        return token

    def or_expr():
        value = and_expr()
        while peek() == "||":
            take()
            right = and_expr()
            value = value or right
        return value

    def and_expr():
        value = unary()
        while peek() == "&&":
            take()
            right = unary()
            value = value and right
        return value

    def unary():
        token = take()
        if token == "!":
            return not unary()
        if token == "(":
            value = or_expr()
            if take() != ")":
                raise DirectiveError(f"Line {number}: missing ')'")
            return value
        if token is None or token in ("&&", "||", ")"):
            raise DirectiveError(f"Line {number}: expected a symbol")
        if token in ("true", "false"):
            return token == "true"
        if token in _KEYWORDS:
            raise DirectiveError(f"Line {number}: {token!r} is a keyword, not a symbol")
        return token in symbols

    if not tokens:
        raise DirectiveError(f"Line {number}: missing condition")
    result = or_expr()
    if pos != len(tokens):
        raise DirectiveError(f"Line {number}: unexpected {tokens[pos]!r}")
    return result


def preprocess(source: str, symbols: set[str]) -> str:
    out = []
    # je Ebene: {"outer": Umgebung aktiv, "active": Zweig aktiv,
    #            "taken": ein Zweig war schon aktiv, "else": #else gesehen}
    stack = []

    def all_active():
        return all(level["active"] for level in stack)

    source = source.removeprefix("\ufeff")          # BOM am Dateianfang (R-11.1)
    for number, line in enumerate(source.split("\n"), start=1):
        stripped = line.strip(_BLANK)
        if not stripped.startswith("#"):
            out.append(line if all_active() else "")
            continue
        # Das Wort reicht so weit wie ein Bezeichner: #if_debug ist nicht #if (R-11.23)
        directive = re.match(r"[A-Za-z0-9_]*", stripped[1:]).group(0)
        rest = stripped[1 + len(directive):]
        # Zeilenkommentare nach einer Direktive (R-11.23): Jeder endet mit der Zeile oder an einem
        # einzelnen CR (Kapitel 2); was danach steht, gehört wieder zur Direktive
        rest = re.sub(r"//[^\r]*", "", rest).strip(_BLANK)
        if directive == "if":
            outer = all_active()
            value = evaluate(rest, symbols, number)
            stack.append({"outer": outer, "active": outer and value,
                          "taken": value, "else": False, "line": number})
        elif directive == "elif":
            if not stack or stack[-1]["else"]:
                raise DirectiveError(f"Line {number}: #elif without a matching #if")
            level = stack[-1]
            value = evaluate(rest, symbols, number)
            level["active"] = level["outer"] and not level["taken"] and value
            level["taken"] = level["taken"] or value
        elif directive == "else":
            if not stack or stack[-1]["else"]:
                raise DirectiveError(f"Line {number}: #else without a matching #if")
            if rest:
                raise DirectiveError(f"Line {number}: unexpected {rest!r} after #else")
            level = stack[-1]
            level["active"] = level["outer"] and not level["taken"]
            level["taken"] = True
            level["else"] = True
        elif directive == "endif":
            if not stack:
                raise DirectiveError(f"Line {number}: #endif without a matching #if")
            if rest:
                raise DirectiveError(f"Line {number}: unexpected {rest!r} after #endif")
            stack.pop()
        else:
            raise DirectiveError(f"Line {number}: unknown directive {stripped}")
        out.append("")
    if stack:
        raise DirectiveError(f"Line {stack[-1]['line']}: #if without #endif")
    return "\n".join(out)
