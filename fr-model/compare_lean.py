"""Vergleich der Lean-Fassung von FCres (M56, lean/) mit dem Modell und den Compilern.

Aufruf (aus diesem Verzeichnis, nach `lake build fcres-lean` in lean/):

    py -X utf8 compare_lean.py [COUNT] [--start N] [--size S] [--cres N] [--impl crescc|cresc|both]
    py -X utf8 compare_lean.py COUNT --transfer [--table] [--start N] [--impl crescc|cresc|both|none]

Verglichen werden die handgeschriebenen Programme in tests/ und COUNT Zufallsprogramme aus
fcres/gen.py (ohne `formut`, das nicht zum Kalkül gehört):

  - das Urteil von `fcres-lean check` mit fcres/checker.py: angenommen, oder Regel und Zeile;
  - die Auswertung von `fcres-lean run` (ohne Typprüfung) mit fcres/interp.py: dieselbe Ausgabe
    einschließlich der Destruktoren, derselbe `BorrowError`, ein Fehlerzustand auf beiden
    Seiten. Programme, bei denen das Modell sein Schrittbudget erschöpft, zählen als nicht
    vergleichbar. Angenommene und abgelehnte Programme werden getrennt gezählt;
  - mit --cres N für die Testprogramme und die ersten N Zufallsprogramme, die
    fcres/to_cres.py übersetzt, das Urteil (angenommen oder abgelehnt) mit crescc und/oder
    cresc (wie compare.py, über die Normalform).

Mit --transfer geht es um die Übertragbarkeit (M71, nach `lake build transfer-lean`): `transfer-lean`
urteilt neben dem Modell aus transfer/ und beiden Prüfern über je COUNT Zufallsprogramme jeder Art,
mit --table danach ohne die Prüfer über die Entscheidungstabelle. Das macht transfer/compare.py, das
auch sagt, was als Abweichung zählt.

Die 11 nachweislich unsicheren Programme aus tests/rejected (Kopfzeile „ohne Typprüfung“)
müssen in Lean ungeprüft in einen Fehlerzustand laufen, eines mit BorrowError.
Abweichungen landen in lean-findings/. Der Rückgabewert ist 1, wenn es eine gibt.
"""

import argparse
import copy
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from fcres import CheckError, Checker, parse  # noqa: E402
from fcres import ast as A  # noqa: E402
from fcres.gen import generate  # noqa: E402
from fcres.interp import BorrowError, Interp, InvariantViolation, OutOfFuel, Stuck  # noqa: E402
from fcres.to_json import Unsupported, to_json  # noqa: E402

EXE = ROOT / "lean" / ".lake" / "build" / "bin" / ("fcres-lean.exe" if sys.platform == "win32" else "fcres-lean")


def py_verdict(prog):
    try:
        Checker(prog).check()
        return "accepted"
    except CheckError as exc:
        return f"rejected {exc.rule} {exc.line}"


def py_run(prog):
    it = Interp(prog, fuel=3000, check_invariants=False, checker=None)
    try:
        it.run()
        return "output" + "".join(f" {x}" for x in it.out)
    except BorrowError:
        return "BorrowError"
    except (Stuck, InvariantViolation):
        return "stuck"
    except (OutOfFuel, RecursionError):
        return "budget"
    except Exception as exc:  # noqa: BLE001 - das Modell läuft bei ungeprüften Programmen auf
        return f"model error {type(exc).__name__}"


def lean_batch(lines, fuel):
    with tempfile.TemporaryDirectory() as tmp:
        f = pathlib.Path(tmp) / "progs.jsonl"
        f.write_text("\n".join(lines) + "\n", encoding="utf-8")
        r = subprocess.run([str(EXE), "batch", str(f), str(fuel)], capture_output=True, text=True,
                           encoding="utf-8")
    if r.returncode != 0:
        sys.exit(f"fcres-lean endete mit {r.returncode}: {r.stderr[:500]}")
    out = r.stdout.splitlines()
    if len(out) != len(lines):
        sys.exit(f"fcres-lean lieferte {len(out)} Zeilen für {len(lines)} Programme: {r.stderr[:500]}")
    res = []
    for line in out:
        verdict, run = line.split("\t", 1)
        m = re.match(r"rejected (\S+) (\d+):", verdict)
        res.append((f"rejected {m.group(1)} {m.group(2)}" if m else verdict, run))
    return res


def run_class(run):
    """Ergebnisklasse einer Auswertung: Ausgabe, BorrowError, Fehlerzustand."""
    if run.startswith("stuck"):
        return "stuck"
    return run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("count", nargs="?", type=int, default=500)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--size", type=float, default=1.0)
    ap.add_argument("--fuel", type=int, default=100000)
    ap.add_argument("--cres", type=int, default=0,
                    help="Urteil auch mit den Compilern vergleichen, für so viele Zufallsprogramme")
    ap.add_argument("--impl", choices=["crescc", "cresc", "both", "none"], default="both")
    ap.add_argument("--transfer", action="store_true", help="Übertragbarkeit (M71) statt FCres")
    ap.add_argument("--table", action="store_true", help="mit --transfer: auch die Entscheidungstabelle")
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    if a.transfer:
        from transfer import compare as T
        impls = {"both": "cresc,crescc", "none": ""}.get(a.impl, a.impl)
        n = os.cpu_count() or 2
        jobs = ["--jobs", str(max(n - 2, min(n, 4)))]
        sys.exit(T.main(["--lean", "--impls", impls, "--count", str(a.count), "--first", str(a.start)] + jobs)
                 or a.table and T.main(["--table"] + jobs))
    if a.impl == "none" or a.table:
        ap.error("--impl none und --table gibt es nur mit --transfer")
    if not EXE.exists():
        sys.exit(f"{EXE} fehlt: erst `lake build fcres-lean` in lean/")

    progs = []          # (Name, Programm, erwartetes Ende ohne Typprüfung oder None)
    for path in sorted((ROOT / "tests").glob("*/*.fr")):
        src = path.read_text(encoding="utf-8")
        m = re.search(r"^// ohne Typprüfung: (\S+)", src, re.M)
        progs.append((f"{path.parent.name}/{path.name}", parse(src), m.group(1) if m else None))
    for seed in range(a.start, a.start + a.count):
        progs.append((f"seed{seed}", generate(seed, a.size, formut=False), None))

    lines = [to_json(p) for _, p, _ in progs]
    lean = lean_batch(lines, a.fuel)

    findings = ROOT / "lean-findings"
    stats = {"Test programs": Counter(), "Random programs": Counter()}
    bad = 0

    def finding(name, prog, what):
        nonlocal bad
        bad += 1
        print(f"  MISMATCH {name}: {what}")
        findings.mkdir(exist_ok=True)
        (findings / f"{name.replace('/', '_').replace('.fr', '')}.fr").write_text(
            f"// {what}\n" + A.program_str(prog), encoding="utf-8")

    for (name, prog, unsafe), (lv, lr) in zip(progs, lean):
        group = "Test programs" if not name.startswith("seed") else "Random programs"
        st = stats[group]
        pv = py_verdict(prog)
        acc = pv == "accepted"
        st["accepted" if acc else "rejected"] += 1
        if pv != lv:
            st["verdict mismatch"] += 1
            finding(name, prog, f"Urteil: Modell {pv}, Lean {lv}")
            continue
        pr = py_run(prog)
        tag = "accepted" if acc else "rejected"
        if pr == "budget":
            st[f"{tag}: not comparable (budget)"] += 1
        elif pr.startswith("model error"):
            st[f"{tag}: not comparable (model error)"] += 1
        elif run_class(lr) == pr:
            st[f"{tag}: run matched"] += 1
        else:
            st[f"{tag}: run mismatch"] += 1
            finding(name, prog, f"Auswertung ({tag}): Modell {pr}, Lean {lr}")
        if unsafe is not None:
            want = "stuck" if unsafe == "Fehlerzustand" else unsafe
            if run_class(lr) == want:
                st["unsafe: stuck/BorrowError as expected"] += 1
            else:
                finding(name, prog, f"unsicheres Programm: erwartet {unsafe}, Lean {lr}")
        if a.v:
            print(f"  ok     {name}: {lv} | {lr}")

    if a.cres:
        bad += compare_cres(progs, a)

    print()
    for k, c in stats.items():
        print(f"{k}:")
        for key in sorted(c):
            print(f"  {key:45} {c[key]:6}")
    print(f"Result: {bad} mismatches")
    sys.exit(1 if bad else 0)


def compare_cres(progs, a):
    """Urteil der Lean-Fassung gegen crescc und cresc, über die Normalform von to_cres.py."""
    import compare as C
    from fcres.to_cres import Untranslatable, translate
    impls = ["crescc", "cresc"] if a.impl == "both" else [a.impl]
    tests = [p for p in progs if not p[0].startswith("seed")]
    rnd = [p for p in progs if p[0].startswith("seed")][:a.cres]
    cases = []
    for name, prog, _ in tests + rnd:
        prog = copy.deepcopy(prog)
        try:
            text, _ = translate(prog)
        except Untranslatable:
            continue
        cases.append((name, prog, text))
    lean = lean_batch([to_json(p) for _, p, _ in cases], a.fuel)
    bad = 0
    counts = Counter()
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        for impl in impls:
            C.IMPL = impl
            for (name, prog, text), (lv, _) in zip(cases, lean):
                ok, errors = C.cres_verdict(text, work)
                lok = lv == "accepted"
                if ok == lok:
                    counts[(impl, "matched", lok)] += 1
                else:
                    bad += 1
                    counts[(impl, "mismatch", lok)] += 1
                    print(f"  MISMATCH {impl} {name}: Lean {lv}, {impl} {'accepted' if ok else errors[:2]}")
    print(f"Compilers ({len(cases)} translatable programs):")
    for impl in impls:
        print(f"  {impl}: matched {counts[(impl, 'matched', True)]} accepted / "
              f"{counts[(impl, 'matched', False)]} rejected, mismatches "
              f"{counts[(impl, 'mismatch', True)] + counts[(impl, 'mismatch', False)]}")
    return bad


if __name__ == "__main__":
    main()
