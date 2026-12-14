"""Reducer (M53): shrinks a Cres program while a check still shows the same finding.

    python cres-compiler/reduce.py FILE [--out FILE] [--max-time SECONDS] -- COMMAND ...

COMMAND runs once per candidate, with {} replaced by the path of the candidate (appended if
there is no {}); a candidate is kept if the command ends with exit code 0. The candidate has
the name of FILE and lies in a directory of its own. The result is written to --out (default:
FILE with .reduced before the suffix). --max-time (default 300) ends the search with the
smallest program so far.

The fuzzers fuzz_mut.py and fuzz_lang.py and `check.py lsp-fuzz` call reduce_text() with
their own check. The reducer needs no parser, so it also works on programs with syntax errors:

  1. comments are removed;
  2. declarations, members and statements are removed, outermost first: an item ends with a
     `;` or with the `}` of its block (an `else`, `catch` or `finally` behind it belongs to
     it), halves of the items of a block first, then single ones;
  3. a statement with a block is replaced by the content of the block;
  4. tokens are removed, 32 at a time down to single ones.

The steps repeat until nothing changes. Every candidate is checked once (the results are
remembered by text).
"""

import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Tokens einschließlich Leerraum und Kommentaren: "".join(tokens(text)) == text
TOKEN = re.compile(
    r'\$?"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/|[A-Za-z_][A-Za-z_0-9]*|\d[\w.]*'
    r'|\?\?|\?\.|::|\.\.|\+\+|--|&&|\|\||==|!=|<=|>=|\+=|-=|\*=|/=|%=|=>|<<|>>|\s+|.', re.S)
# hinter einer schließenden Klammer geht dieselbe Anweisung weiter
CONTINUES = {"else", "catch", "finally", ";", ",", ")", "]", "."}


def tokens(text):
    return TOKEN.findall(text)


def is_comment(tok):
    return tok.startswith("//") or tok.startswith("/*")


def significant(tok):
    return not tok.isspace() and not is_comment(tok)


def sig_indices(toks):
    return [i for i, t in enumerate(toks) if significant(t)]


def items(toks):
    """Token ranges (first, last, depth) of declarations, members and statements."""
    out = []
    stack = [[None, 0, None]]               # Anfang des offenen Stücks, offene Klammern, erstes Token
    sig = sig_indices(toks)
    for n, i in enumerate(sig):
        t = toks[i]
        top = stack[-1]
        if t == "}":
            if len(stack) > 1:
                stack.pop()
                top = stack[-1]
            if top[0] is None:
                top[0], top[2] = i, t
            if top[1] == 0:
                nxt = toks[sig[n + 1]] if n + 1 < len(sig) else ""
                if nxt in CONTINUES or (nxt == "while" and top[2] == "do"):
                    continue
                out.append((top[0], i, len(stack) - 1))
                top[0] = top[2] = None
            continue
        if top[0] is None:
            top[0], top[2] = i, t
        if t == "(" or t == "[":
            top[1] += 1
        elif t == ")" or t == "]":
            top[1] = max(0, top[1] - 1)
        elif t == "{":
            stack.append([None, 0, None])
        elif t == ";" and top[1] == 0:
            out.append((top[0], i, len(stack) - 1))
            top[0] = top[2] = None
    return out


def without(toks, ranges):
    """The text without the token ranges (first, last)."""
    new = list(toks)
    for first, last in ranges:
        for i in range(first, last + 1):
            new[i] = ""
    return "".join(new)


def strip_comments(text):
    return "".join("" if is_comment(t) else t for t in tokens(text))


def tidy(text):
    """Without empty lines, trailing blanks and runs of blanks inside a line."""
    out = []
    for t in tokens(text):
        if t.isspace() and "\n" not in t and out and not out[-1].endswith("\n"):
            out.append(" ")
        else:
            out.append(t)
    lines = [line.rstrip() for line in "".join(out).split("\n")]
    return "\n".join(line for line in lines if line) + "\n"


class Search:
    def __init__(self, still, max_time):
        self.still = still
        self.deadline = time.monotonic() + max_time
        self.seen = {}
        self.checks = 0

    def over(self):
        return time.monotonic() > self.deadline

    def test(self, text):
        hit = self.seen.get(text)
        if hit is not None:
            return hit
        if self.over():
            return False
        self.checks += 1
        hit = bool(self.still(text))
        self.seen[text] = hit
        return hit


def pass_items(cur, search):
    depth = 0
    while not search.over():
        toks = tokens(cur)
        every = items(toks)
        if not every or depth > max(d for _, _, d in every):
            break
        its = [(a, b) for a, b, d in every if d == depth]
        chunk = max(1, len(its) // 2)
        while chunk >= 1 and its:
            k = 0
            while k < len(its):
                cand = without(toks, its[k:k + chunk])
                if cand != cur and search.test(cand):
                    cur = cand
                    toks = tokens(cur)
                    its = [(a, b) for a, b, d in items(toks) if d == depth]
                else:
                    k += chunk
            chunk //= 2
        depth += 1
    return cur


def block_inside(toks, first, last):
    """Token range of the content of the first block in the range, or None."""
    depth = 0
    start = None
    for i in range(first, last + 1):
        t = toks[i]
        if not significant(t):
            continue
        if t == "{":
            if depth == 0:
                start = i
            depth += 1
        elif t == "}":
            depth -= 1
            if depth == 0 and start is not None:
                return start + 1, i - 1
    return None


def pass_unwrap(cur, search):
    k = 0
    while not search.over():
        toks = tokens(cur)
        its = items(toks)
        if k >= len(its):
            break
        first, last, _ = its[k]
        inner = block_inside(toks, first, last)
        if inner is not None and inner[0] <= inner[1]:
            cand = "".join(toks[:first]) + "".join(toks[inner[0]:inner[1] + 1]) + "".join(toks[last + 1:])
            if cand != cur and search.test(cand):
                cur = cand
                continue
        k += 1
    return cur


def pass_tokens(cur, search):
    toks = tokens(cur)
    sig = sig_indices(toks)
    chunk = max(1, min(32, len(sig) // 2))
    while chunk >= 1 and not search.over():
        k = 0
        while k < len(sig):
            new = list(toks)
            for i in sig[k:k + chunk]:
                new[i] = " "
            cand = "".join(new)
            if search.test(cand):
                cur = cand
                toks = tokens(cur)
                sig = sig_indices(toks)
            else:
                k += chunk
        chunk //= 2
    return cur


def reduce_text(text, still, max_time=300.0):
    """The smallest text found for which still(text) holds; still(text) must hold at the start."""
    search = Search(still, max_time)
    cur = text
    cand = strip_comments(cur)
    if cand != cur and search.test(cand):
        cur = cand
    while not search.over():
        before = cur
        cur = pass_items(cur, search)
        cur = pass_unwrap(cur, search)
        cur = pass_tokens(cur, search)
        if cur == before:
            break
    cand = tidy(cur)
    if cand == cur:
        return cur
    # die letzte Prüfung zählt auch nach Ablauf der Zeit
    search.deadline = time.monotonic() + 60
    return cand if search.test(cand) else cur


def main():
    argv = sys.argv[1:]
    if "--" not in argv or not argv or argv[0] == "--":
        sys.exit(__doc__)
    cut = argv.index("--")
    opts, command = argv[:cut], argv[cut + 1:]
    source = Path(opts[0]).resolve()

    def opt(name, default):
        return opts[opts.index(name) + 1] if name in opts else default

    out = Path(opt("--out", str(source.with_suffix(".reduced" + source.suffix)))).resolve()
    max_time = float(opt("--max-time", "300"))
    text = source.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="cres-reduce-") as tmp:
        cand = Path(tmp) / source.name

        def still(candidate):
            cand.write_text(candidate, encoding="utf-8", newline="")
            cmd = [c.replace("{}", str(cand)) for c in command]
            if cmd == command:
                cmd.append(str(cand))
            try:
                return subprocess.run(cmd, capture_output=True, timeout=120, cwd=tmp).returncode == 0
            except subprocess.TimeoutExpired:
                return False

        if not still(text):
            sys.exit(f"{source}: the command does not end with exit code 0 on the unreduced file")
        small = reduce_text(text, still, max_time)
    out.write_text(small, encoding="utf-8", newline="")
    print(f"{source.name}: {len(sig_indices(tokens(text)))} tokens reduced to {len(sig_indices(tokens(small)))} in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
