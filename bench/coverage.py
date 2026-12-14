"""Coverage of the compiler and the interpreter by sets of programs (M53). Linux with gcc and gcov.

    python3 bench/coverage.py build
    python3 bench/coverage.py run NAME [--keep] -- COMMAND [ARGS...]
    python3 bench/coverage.py sets [NAME...] [--seeds N] [--mutants N] [-j N]
    python3 bench/coverage.py report [NAME...] [--base NAME] [--files] [--missing FILE]

build   builds cres-compiler/build/cov/crescc and cresi with `crescc build -g` (one C file with
        #line, -O0) and gcc --coverage. Needs build/crescc from the bootstrap script.
run     clears the counters, runs COMMAND ("{crescc}" stands for the covered compiler, "{std}"
        for the standard library) and stores the lines of the .cres sources reached in
        build/cov/NAME.json; with --keep the counters of an earlier run are added.
sets    runs the sets of M53, or the ones named:
          core   conformance tests of chapters 4 to 10 and 12: test --interp (check, lowering
                 and run in both modes) and `c` in both modes for every test
          tests  the same for all chapters
          fuzz   programs of fuzz_lang.py (--seeds, default 300): diagnose, `c` and
                 run --interp in both modes
          mut    mutants of fuzz_mut.py (--mutants, default 2,000): ast, fmt and diagnose
report  prints per group of sources (Checker, Desugar, CGen, VmLower, VmExec, all) the lines
        with code, the lines each set reaches, what the sets reach together, and with --base
        the share of the base's lines a set reaches. --files lists every source file;
        --missing FILE lists the lines of FILE (a name such as Checker.cres) that no named set
        reaches, as ranges.

A line counts as reached when one of the C statements generated for it ran. Lines of generic
code count once, whatever the number of instantiations. A program stopped by a timeout leaves
no counters.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COMPILER = ROOT / "cres-compiler"
STD = ROOT / "cresc" / "std"
COV = COMPILER / "build" / "cov"
GROUPS = [("Checker", ("sema/Checker.cres",)), ("Desugar", ("syntax/Desugar.cres",)), ("CGen", ("gen/CGen.cres",)),
          ("VmLower", ("interp/VmLower.cres",)), ("VmExec", ("interp/VmExec.cres",)),
          ("Parser", ("syntax/Parser.cres",)), ("Program", ("sema/Program.cres",))]
CORE = ("ch04", "ch05", "ch06", "ch07", "ch08", "ch09", "ch10", "ch12")

WRAPPER = """#!/usr/bin/env python3
# C compiler for bench/coverage.py: copies the generated C file out of the work directory of
# crescc (which is removed after the build) and compiles there with --coverage
import os, shutil, subprocess, sys
dest = os.environ["CRES_COV_DIR"]
args = []
for a in sys.argv[1:]:
    if a.endswith(".c") and "crescc-build" in a:
        b = os.path.join(dest, os.path.basename(a))
        shutil.copyfile(a, b)
        a = b
    args.append(a)
sys.exit(subprocess.call([os.environ.get("CRES_COV_CC", "gcc"), "--coverage", *args], cwd=dest))
"""


def sh(args, **kw):
    print("  $ " + " ".join(str(a) for a in args), flush=True)
    started = time.monotonic()
    p = subprocess.run([str(a) for a in args], **kw)
    print(f"    {time.monotonic() - started:.0f} s, exit code {p.returncode}", flush=True)
    return p


def build():
    crescc = COMPILER / "build" / "crescc"
    if not crescc.is_file():
        sys.exit(f"{crescc} was not found. Build crescc with the bootstrap script first.")
    if COV.exists():
        shutil.rmtree(COV)
    COV.mkdir(parents=True)
    wrapper = COV / "cc-coverage"
    wrapper.write_text(WRAPPER, encoding="utf-8")
    wrapper.chmod(0o755)
    env = dict(os.environ, CRES_CC=str(wrapper), CRES_COV_DIR=str(COV), CRES_BUILD_CACHE="off")
    for name, source in (("crescc", COMPILER), ("cresi", COMPILER / "interp")):
        p = sh([crescc, "build", "-g", "--release", "-o", COV / name, source], env=env)
        if p.returncode != 0:
            sys.exit(f"building {name} with coverage failed")
    notes = sorted(p.name for p in COV.glob("*.gcno"))
    if not notes:
        sys.exit(f"gcc wrote no .gcno files to {COV}")
    print(f"built {COV / 'crescc'} and {COV / 'cresi'}; notes: {', '.join(notes)}")


def clear():
    for p in COV.rglob("*.gcda"):
        p.unlink()


def collect():
    """{source file relative to the repository: {line: reached}} from the counters."""
    lines = {}
    for gcda in sorted(COV.rglob("*.gcda")):
        if "cres_rt" in gcda.name:
            continue
        p = subprocess.run(["gcov", "--json-format", "--stdout", gcda.name], cwd=gcda.parent, capture_output=True)
        if p.returncode != 0:
            sys.exit(f"gcov {gcda.name} failed: {p.stderr.decode(errors='replace')[-2000:]}")
        for chunk in p.stdout.decode("utf-8", "replace").splitlines():
            if not chunk.startswith("{"):
                continue
            for f in json.loads(chunk).get("files", []):
                name = f["file"].replace("\\", "/")
                if not name.endswith(".cres"):
                    continue
                path = Path(name)
                if path.is_absolute():
                    try:
                        name = path.resolve().relative_to(ROOT).as_posix()
                    except ValueError:
                        pass
                per = lines.setdefault(name, {})
                for ln in f["lines"]:
                    n = ln["line_number"]
                    per[n] = per.get(n, False) or ln["count"] > 0
    return lines


def store(name, lines, keep=False):
    path = COV / f"{name}.json"
    if keep and path.exists():
        old = load(name)
        for f, per in old.items():
            mine = lines.setdefault(f, {})
            for n, hit in per.items():
                mine[n] = mine.get(n, False) or hit
    data = {f: {"code": sorted(per), "hit": sorted(n for n, hit in per.items() if hit)} for f, per in sorted(lines.items())}
    path.write_text(json.dumps(data), encoding="utf-8")
    code = sum(len(d["code"]) for d in data.values())
    hit = sum(len(d["hit"]) for d in data.values())
    print(f"{name}: {hit} of {code} lines reached ({100 * hit / max(1, code):.1f} %) in {len(data)} sources -> {path}")


def load(name):
    path = COV / f"{name}.json"
    if not path.exists():
        sys.exit(f"{path} was not found. Run `coverage.py run {name} -- ...` or `coverage.py sets {name}` first.")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {f: {n: (n in set(d["hit"])) for n in d["code"]} for f, d in data.items()}


def run_set(name, command, keep=False):
    crescc = COV / "crescc"
    if not crescc.is_file():
        sys.exit(f"{crescc} was not found. Run `coverage.py build` first.")
    if not keep:
        clear()
    args = [a.replace("{crescc}", str(crescc)).replace("{std}", str(STD)) for a in command]
    sh(args)
    store(name, collect(), keep)


# ---------------------------------------------------------------- the sets of M53

def quiet(args, timeout, cwd=None, env=None):
    try:
        p = subprocess.run([str(a) for a in args], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout)
        return p.returncode
    except subprocess.TimeoutExpired:
        return None


def units(chapters):
    """Test units (a file or a project directory) of the chapters, with accepted or not."""
    out = []
    for chapter in sorted((ROOT / "conformance").glob("ch*")):
        if chapters and not chapter.name.startswith(chapters):
            continue
        for kind in ("accepted", "rejected", "runtime"):
            base = chapter / kind
            if not base.is_dir():
                continue
            for entry in sorted(base.iterdir()):
                if entry.is_dir() and (entry / "cres.yaml").exists() or entry.suffix == ".cres":
                    out.append((entry, kind != "rejected"))
    return out


def set_tests(name, chapters, jobs):
    crescc = COV / "crescc"
    clear()
    with tempfile.TemporaryDirectory(prefix="cres-cov-") as tmp:
        tmp = Path(tmp)
        # Kopien: crescc test folgt keinen symbolischen Links und nimmt ein Verzeichnis
        (tmp / "conformance").mkdir()
        for chapter in sorted((ROOT / "conformance").glob("ch*")):
            if not chapters or chapter.name.startswith(chapters):
                shutil.copytree(chapter, tmp / "conformance" / chapter.name)
        sh([crescc, "test", "--interp", "-j", jobs, tmp])
        todo = units(chapters)

        def one(k):
            entry, accepted = todo[k]
            if not accepted:
                return
            for rel in ([], ["--release"]):
                quiet([crescc, "c", *rel, STD, entry, tmp / f"out{k}.c"], 300)
            (tmp / f"out{k}.c").unlink(missing_ok=True)

        started = time.monotonic()
        with ThreadPoolExecutor(jobs) as pool:
            list(pool.map(one, range(len(todo))))
        print(f"  c in both modes for {sum(1 for _, a in todo if a)} tests: {time.monotonic() - started:.0f} s")
    store(name, collect())


def set_fuzz(seeds, jobs):
    sys.path.insert(0, str(COMPILER))
    import fuzz_lang
    crescc = COV / "crescc"
    clear()
    with tempfile.TemporaryDirectory(prefix="cres-cov-") as tmp:
        tmp = Path(tmp)

        def one(seed):
            d = tmp / f"s{seed}"
            d.mkdir()
            src = d / "main.cres"
            src.write_text(fuzz_lang.generate(seed)[0], encoding="utf-8", newline="")
            quiet([crescc, "diagnose", STD, src], 120)
            for rel in ([], ["--release"]):
                if quiet([crescc, "c", *rel, STD, src, d / "out.c"], 300) == 0:
                    quiet([crescc, "run", "--interp", *rel, src], 120, cwd=d)
            shutil.rmtree(d, ignore_errors=True)

        started = time.monotonic()
        with ThreadPoolExecutor(jobs) as pool:
            list(pool.map(one, range(seeds)))
        print(f"  {seeds} programs of fuzz_lang.py: {time.monotonic() - started:.0f} s")
    store("fuzz", collect())


def set_mut(count, jobs):
    sys.path.insert(0, str(COMPILER))
    import fuzz_mut
    crescc = COV / "crescc"
    clear()
    sources = fuzz_mut.source_files(("tests",))
    with tempfile.TemporaryDirectory(prefix="cres-cov-") as tmp:
        tmp = Path(tmp)

        def one(k):
            m = fuzz_mut.mutant(sources, 53, k)
            if m is None:
                return
            _, source, _, text = m
            d = tmp / f"m{k}"
            d.mkdir()
            src = d / source.name
            src.write_text(text, encoding="utf-8", newline="")
            quiet([crescc, "ast", "debug,windows", src], 60)
            quiet([crescc, "fmt", src], 60)
            src.write_text(text, encoding="utf-8", newline="")
            quiet([crescc, "diagnose", STD, src], 120)
            shutil.rmtree(d, ignore_errors=True)

        started = time.monotonic()
        with ThreadPoolExecutor(jobs) as pool:
            list(pool.map(one, range(count)))
        print(f"  {count} mutants of fuzz_mut.py: {time.monotonic() - started:.0f} s")
    store("mut", collect())


# ---------------------------------------------------------------- report

def ranges(numbers):
    out = []
    for n in sorted(numbers):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def report(names, base, per_file, missing):
    names = names or [p.stem for p in sorted(COV.glob("*.json"))]
    sets = {n: load(n) for n in names}
    if base and base not in sets:
        sets[base] = load(base)
    files = sorted({f for s in sets.values() for f in s})

    def code_of(f):
        out = set()
        for s in sets.values():
            out |= set(s.get(f, {}))
        return out

    def hit_of(name, f):
        return {n for n, hit in sets[name].get(f, {}).items() if hit}

    def row(label, chosen):
        code = sum(len(code_of(f)) for f in chosen)
        cells = [f"{label:28}", f"{code:7}"]
        union = 0
        for f in chosen:
            u = set()
            for n in names:
                u |= hit_of(n, f)
            union += len(u)
        for n in names:
            hit = sum(len(hit_of(n, f)) for f in chosen)
            cell = f"{hit:7} {100 * hit / max(1, code):5.1f} %"
            if base and n != base:
                b = sum(len(hit_of(base, f)) for f in chosen)
                both = sum(len(hit_of(base, f) & hit_of(n, f)) for f in chosen)
                cell += f" ({100 * both / max(1, b):5.1f} % of {base})"
            cells.append(cell)
        cells.append(f"{union:7} {100 * union / max(1, code):5.1f} %")
        print("  ".join(cells))

    print("  ".join([f"{'sources':28}", f"{'code':>7}"] + [f"{n:>15}" for n in names] + [f"{'together':>15}"]))
    for label, tails in GROUPS:
        chosen = [f for f in files if f.endswith(tails)]
        if chosen:
            row(label, chosen)
    row("all sources", files)
    if per_file:
        print()
        for f in files:
            row(f[-28:], [f])
    if missing:
        for f in files:
            if f.endswith(missing):
                rest = code_of(f)
                for n in names:
                    rest -= hit_of(n, f)
                print(f"\n{f}: {len(rest)} lines reached by none of {', '.join(names)}:\n{ranges(rest)}")


def main():
    argv = sys.argv[1:]

    def opt(name, default):
        if name in argv:
            k = argv.index(name)
            v = argv[k + 1]
            del argv[k:k + 2]
            return v
        return default

    def flag(name):
        if name in argv:
            argv.remove(name)
            return True
        return False

    if not argv:
        sys.exit(__doc__)
    cmd = argv.pop(0)
    if cmd == "report":
        base = opt("--base", None)
        missing = opt("--missing", None)
        per_file = flag("--files")
        report(argv, base, per_file, missing)
        return 0
    if sys.platform == "win32" or shutil.which("gcov") is None:
        sys.exit("coverage.py needs Linux with gcc and gcov (under Windows: WSL)")
    if cmd == "build":
        build()
    elif cmd == "run":
        keep = flag("--keep")
        if "--" not in argv or argv.index("--") != 1:
            sys.exit("usage: coverage.py run NAME [--keep] -- COMMAND [ARGS...]")
        run_set(argv[0], argv[2:], keep)
    elif cmd == "sets":
        seeds = int(opt("--seeds", "300"))
        mutants = int(opt("--mutants", "2000"))
        jobs = int(opt("-j", str(max(1, min(16, os.cpu_count() or 4)))))
        for name in argv or ["core", "tests", "fuzz", "mut"]:
            print(f"set {name}", flush=True)
            if name == "core":
                set_tests("core", CORE, jobs)
            elif name == "tests":
                set_tests("tests", (), jobs)
            elif name == "fuzz":
                set_fuzz(seeds, jobs)
            elif name == "mut":
                set_mut(mutants, jobs)
            else:
                sys.exit(f"unknown set {name}")
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
