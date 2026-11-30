"""Vergleich des FCres-Modells mit crescc oder mit cresc.

Aufruf (aus diesem Verzeichnis):  py -X utf8 compare.py [COUNT] [--start N] [-v] [--run] [--impl crescc|cresc]
                                   py -X utf8 compare.py 300 --disable-rule loans

--impl wählt die Implementierung (Voreinstellung crescc); cresc ist die Rust-Implementierung
(cresc/target/debug/cresc), die unabhängige Gegenprobe.

Mit --run werden Programme, die beide annehmen, auch ausgeführt: Das Modell
(fcres/interp.py) und `crescc run --interp` bzw. `cresc run` müssen dieselbe Ausgabe liefern (einschließlich der
Destruktoren) bzw. beide mit BorrowError enden (V-1). Programme, bei denen das Modell
sein Schrittbudget erschöpft, werden nicht ausgeführt.

Mit --disable-rule prüft das Modell ohne eine Regel (wie in fuzz.py); dann müssen
Abweichungen auftreten. Das zeigt, dass der Vergleich die Regel erreicht.

Jedes FCres-Programm wird nach Kapitel 5, Abschnitt 7 in Cres übersetzt
(fcres/to_cres.py) und von crescc geprüft. Verglichen wird das Urteil: angenommen
oder abgelehnt. Bei `move x` für int-, weak- und shared-Variablen wird die
Normalform verglichen: An der Oberfläche ist das eine Kopie, deshalb steht auch im
FCres-Programm `copy x` (siehe fcres/to_cres.py). Geprüft werden die handgeschriebenen Programme in tests/ und
Random programs aus fcres/gen.py. Programme mit Konstrukten ohne Entsprechung an
der Oberfläche zählen als „not translatable“. Abweichungen werden mit beiden
Texten in comparison-findings/ abgelegt.
"""

import argparse
import copy
import pathlib
import subprocess
import sys
import tempfile
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from fcres import CheckError, Checker, ParseError, parse  # noqa: E402
from fcres import ast as A  # noqa: E402
from fcres.gen import generate  # noqa: E402
from fcres.to_cres import Untranslatable, translate  # noqa: E402
from fcres.interp import BorrowError, Interp, InvariantViolation, OutOfFuel, Stuck  # noqa: E402

AUSFUEHREN = False


def fr_run(prog):
    """Ergebnis des Modells: ("Ausgabe", [Zahlen]) oder ("BorrowError", None); None, wenn nicht vergleichbar."""
    it = Interp(prog, fuel=3000, check_invariants=False, checker=Checker(prog))
    try:
        it.run()
        return ("Ausgabe", [str(x) for x in it.out])
    except BorrowError:
        return ("BorrowError", None)
    except (OutOfFuel, Stuck, InvariantViolation, RecursionError):
        return None


def cres_run(work):
    f = work / "prog.cres"
    try:
        driver = [str(CRESC), "run"] if IMPL == "cresc" else [str(CRESCC), "run", "--interp"]
        r = subprocess.run([*driver, "--check-invariants", str(f)], capture_output=True, text=True, encoding="utf-8", timeout=20, input="")
    except subprocess.TimeoutExpired:
        return ("Timed out", None)
    if r.returncode == 2 and "BorrowError" in r.stderr:
        return ("BorrowError", None)
    if r.returncode != 0:
        return (f"Exit-Code {r.returncode}: {r.stderr.strip()[:200]}", None)
    return ("Ausgabe", r.stdout.split())

CRESCC = ROOT.parent / "cres-compiler" / "build" / ("crescc.exe" if sys.platform == "win32" else "crescc")
CRESC = ROOT.parent / "cresc" / "target" / "debug" / ("cresc.exe" if sys.platform == "win32" else "cresc")
IMPL = "crescc"


CHECKER = Checker


def fr_verdict(prog):
    try:
        CHECKER(prog).check()
        return True, ""
    except CheckError as exc:
        return False, exc.rule


def cres_verdict(text, work):
    f = work / "prog.cres"
    f.write_text(text, encoding="utf-8")
    if IMPL == "cresc":
        r = subprocess.run([str(CRESC), "check", str(f)], capture_output=True, text=True, encoding="utf-8")
        errors = [line for line in r.stdout.splitlines() if ": Error [" in line]
        return r.returncode == 0, errors
    std = ROOT.parent / "cresc" / "std"
    r = subprocess.run([str(CRESCC), "diagnose", str(std), str(f)],
                       capture_output=True, text=True, encoding="utf-8", check=True)
    errors = [line for line in r.stdout.splitlines() if line.startswith("error ")]
    return not errors, errors


def compare(name, prog, work, findings, verbose):
    prog = copy.deepcopy(prog)
    try:
        text, normalized = translate(prog)
    except Untranslatable as exc:
        if verbose:
            print(f"  –      {name}: not translatable ({exc})")
        return "not translatable", fr_verdict(prog)[0]
    # geprüft wird die Normalform (move eines int-, weak- oder shared-Werts als copy)
    fr_ok, fr_rule = fr_verdict(prog)
    cres_ok, errors = cres_verdict(text, work)
    if fr_ok == cres_ok:
        if fr_ok and AUSFUEHREN:
            want = fr_run(prog)
            if want is not None:
                got = cres_run(work)
                if got != want:
                    print(f"  RUNTIME MISMATCH {name}: model {want[0]} {' '.join(want[1] or [])} – {IMPL} {got[0]} {' '.join(got[1] or [])}")
                    if findings is not None:
                        findings.mkdir(exist_ok=True)
                        stem = name.replace("/", "_").replace(".fr", "")
                        (findings / f"{stem}.fr").write_text(A.program_str(prog), encoding="utf-8")
                        (findings / f"{stem}.cres").write_text(text, encoding="utf-8")
                    return "runtime mismatch", fr_ok
                return "matched (executed)", fr_ok
        if verbose:
            print(f"  ok     {name}: {'accepted' if fr_ok else 'rejected (' + fr_rule + ')'}")
        return "matched", fr_ok
    kind = "only impl rejected" if fr_ok else "only FCres rejected"
    print(f"  MISMATCH {name}: {kind.replace('impl', IMPL)} {fr_rule}")
    for e in errors[:3]:
        print(f"         {e.split(': ', 1)[-1]}")
    if findings is not None:
        findings.mkdir(exist_ok=True)
        stem = name.replace("/", "_").replace(".fr", "")
        (findings / f"{stem}.fr").write_text(A.program_str(prog), encoding="utf-8")
        (findings / f"{stem}.cres").write_text(text + "\n// " + "\n// ".join(errors) + "\n", encoding="utf-8")
    return kind, fr_ok


def main():
    from fuzz import ABSCHWAECHUNGEN, canonical_rule_name

    ap = argparse.ArgumentParser()
    ap.add_argument("count", nargs="?", type=int, default=500)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("-v", action="store_true")
    ap.add_argument("--run", action="store_true", help="Run accepted programs and compare their output.")
    ap.add_argument("--ausfuehren", dest="run", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--disable-rule", type=canonical_rule_name, choices=sorted(ABSCHWAECHUNGEN),
                    help="Run the FCres checker with this rule disabled.")
    ap.add_argument("--abschwaechen", dest="disable_rule", type=canonical_rule_name,
                    choices=sorted(ABSCHWAECHUNGEN), help=argparse.SUPPRESS)
    ap.add_argument("--impl", choices=["crescc", "cresc"], default="crescc",
                    help="Implementation to compare with the model.")
    a = ap.parse_args()
    global AUSFUEHREN, IMPL
    AUSFUEHREN = a.run
    IMPL = a.impl
    if a.disable_rule:
        global CHECKER
        CHECKER = ABSCHWAECHUNGEN[a.disable_rule]
    if IMPL == "cresc" and not CRESC.exists():
        sys.exit(f"{CRESC} was not found. Run cargo build in cresc/ first.")
    if IMPL == "crescc" and not CRESCC.exists():
        sys.exit(f"{CRESCC} was not found. Build crescc with the bootstrap script first.")
    findings = None if a.disable_rule else ROOT / "comparison-findings"
    stats = {"Test programs": Counter(), "Random programs": Counter()}
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        print("Handwritten programs (tests/):")
        for path in sorted((ROOT / "tests").glob("*/*.fr")):
            try:
                prog = parse(path.read_text(encoding="utf-8"))
            except ParseError:
                continue
            res, fr_ok = compare(f"{path.parent.name}/{path.name}", prog, work, findings, a.v)
            stats["Test programs"][(res, fr_ok)] += 1
        print(f"Random programs (seeds {a.start} to {a.start + a.count - 1}):")
        for seed in range(a.start, a.start + a.count):
            res, fr_ok = compare(f"seed{seed}", generate(seed), work, findings, a.v)
            stats["Random programs"][(res, fr_ok)] += 1
    print()
    only_impl = f"only {IMPL} rejected"
    print(f"{'':18} {'matched (ok/rejected)':>20} {only_impl:>18} {'only FCres rejected':>18} {'not translatable':>18}")
    bad = 0
    for k, c in stats.items():
        ran = c[("matched (executed)", True)]
        same = f"{c[('matched', True)] + ran} / {c[('matched', False)]}"
        r1 = c[("only impl rejected", True)]
        r2 = c[("only FCres rejected", False)]
        nu = c[("not translatable", True)] + c[("not translatable", False)]
        rt = c[("runtime mismatch", True)]
        bad += r1 + r2 + rt
        print(f"{k:18} {same:>20} {r1:>18} {r2:>18} {nu:>18}")
        if AUSFUEHREN:
            print(f"{'':18} executed and matched: {ran}, mismatched: {rt}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
