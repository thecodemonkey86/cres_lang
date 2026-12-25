"""Differenztest: mutierte Programme müssen von ANTLR (Cres.g4) und crescc gleich beurteilt werden.

Aufruf (aus der Wurzel des Repositorys):  py cres-grammar/tools/difftest.py [ANZAHL] [SEED]
Vorher crescc mit dem Bootstrap-Skript bauen.
Mutiert werden die positiven Grammatiktests und die Konformitätstests (ohne Direktiven):
ein Token löschen, verdoppeln, vertauschen, ersetzen oder einfügen. Gemeldet wird jeder
Mutant, den nur einer der beiden Parser annimmt, und wie oft die erste Fehlerzeile übereinstimmt.
"""
import pathlib
import random
import re
import tempfile
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
R = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "cres-grammar" / "tools"))
import run_tests as rt  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 600
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1
random.seed(SEED)
# wie in run_tests.py: tief geschachtelte Programme
sys.setrecursionlimit(20000)
exe = R / "cres-compiler" / "build" / ("crescc.exe" if sys.platform == "win32" else "crescc")
if not exe.is_file():
    sys.exit(f"{exe} was not found. Build crescc with the bootstrap script first.")

TOKEN = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)\'|//[^\n]*|[A-Za-z_][A-Za-z0-9_]*|\d[\d_]*(?:\.\d[\d_]*)?|\?\.|\?\?|::|\.\.|\+\+|--|&&|\|\||==|!=|<=|>=|\+=|-=|=>|\S')
POOL = ["(", ")", "<", ">", "?", ";", ",", "&", "::", ".", "=", "as", "ref", "own", "x", "Foo", "[", "]",
        "{", "}", "i32", "new", "copy", "..", "?.", "??", "-", "!", "++", "=>", "var", "const", "shared", "1", "null"]

sources = sorted((R / "cres-grammar" / "tests" / "pos").glob("*.cres")) + sorted((R / "conformance").rglob("*.cres"))
sources = [s for s in sources if "#" not in s.read_text(encoding="utf-8")]
texts = [s.read_text(encoding="utf-8") for s in sources]

mutants = []
while len(mutants) < N:
    text = random.choice(texts)
    toks = [m for m in TOKEN.finditer(text) if not m.group().startswith("//")]
    i = random.randrange(len(toks))
    t = toks[i]
    op = random.choice(["del", "dup", "swap", "repl", "ins"])
    if op == "del":
        new = text[:t.start()] + text[t.end():]
    elif op == "dup":
        new = text[:t.end()] + " " + t.group() + text[t.end():]
    elif op == "swap" and i + 1 < len(toks):
        u = toks[i + 1]
        new = text[:t.start()] + u.group() + text[t.end():u.start()] + t.group() + text[u.end():]
    elif op == "repl":
        new = text[:t.start()] + random.choice(POOL) + text[t.end():]
    else:
        new = text[:t.start()] + random.choice(POOL) + " " + text[t.start():]
    if new != text:
        mutants.append(new)

antlr = {}
cres = {}
with tempfile.TemporaryDirectory(prefix="cres-mutanten-") as directory:
    for k, source in enumerate(mutants):
        path = pathlib.Path(directory) / f"m{k:05d}.cres"
        path.write_text(source, encoding="utf-8")
        _, collector = rt.parse(source)
        antlr[path.name] = collector.errors[0] if collector.errors else None
        result = subprocess.run([str(exe), "ast", "debug,linux", str(path)],
                                capture_output=True, encoding="utf-8", check=True)
        error = re.match(r"Line (\d+):\d+ ", result.stdout)
        cres[path.name] = int(error.group(1)) if error else None

diff = same_line = other_line = rejected = 0
for name, a in antlr.items():
    r = cres[name]
    if (a is None) != (r is None):
        diff += 1
        if diff <= 15:
            print(f"MISMATCH {name}: ANTLR {'ok' if a is None else a!r} | crescc {'ok' if r is None else r}")
    elif a is not None:
        rejected += 1
        line = int(re.search(r"Line (\d+)", a).group(1))
        if line == r:
            same_line += 1
        else:
            other_line += 1
print(f"{N} mutants (seed {SEED}): both accepted {N - rejected - diff}, both rejected {rejected}, "
      f"{diff} mismatches. First error line matched in {same_line} of {rejected}")
