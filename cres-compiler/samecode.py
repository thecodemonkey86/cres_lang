#!/usr/bin/env python3
"""Compare what two builds of crescc make of the same inputs (M59, probe (e)).

A refactoring step of M59 changes no verdict, no message, no C code and no bytecode. This script
checks that between two builds (directories with crescc and cresi), for the same input files:

  diag   messages of `crescc diagnose STD FILE` for every conformance test, every grammar test
         and every case of combos.py (exit code and output, character for character)
  c      C code of `crescc c` and `crescc c --release` for every runtime test, every program of
         bench/, the runtime cases of combos.py and a snapshot of the compiler sources (--snapshot)
  bc     register code of cresi (CRES_VMDUMP) for every runtime test and the combos runtime cases;
         blocks sorted by function, because threads lower their functions in any order

Usage (from the repository root or from cres-compiler/):

  python -X utf8 cres-compiler/samecode.py --old DIR --new DIR [diag] [c] [bc]
         [-j N] [--only REGEX] [--snapshot DIR] [--keep DIR] [--no-combos] [--cache FILE]

DIR holds crescc(.exe) and cresi(.exe). --snapshot DIR: a directory with the subdirectories
cresc/std and cres-compiler of a fixed state (git archive), translated by both builds. The exit
code is 1 if anything differs; every difference is listed with the first differing line. Programs
for which neither build shows register code are counted.
--cache FILE keeps the results of --old (keyed by the kind and the content of the input), so that
a fixed old build runs only once.
"""

import argparse
import concurrent.futures
import hashlib
import pickle
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXT = ".exe" if os.name == "nt" else ""
STD = os.path.join(ROOT, "cresc", "std")


def run(cmd, env=None, timeout=900, cwd=None):
    try:
        p = subprocess.run(cmd, capture_output=True, env=env, timeout=timeout, cwd=cwd or ROOT)
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return -1, "", "TIMEOUT"


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def cres_files(*subs, runtime_only=False):
    out = []
    for sub in subs:
        base = os.path.join(ROOT, sub)
        for dirpath, dirs, files in os.walk(base):
            dirs.sort()
            if runtime_only and os.path.basename(dirpath) != "runtime":
                continue
            for fn in sorted(files):
                if fn.endswith(".cres"):
                    out.append(os.path.join(dirpath, fn))
    return out


def combos_files(work):
    """combos.py cases as files: all cases for diag, the accepted ones as programs for c and bc."""
    sys.path.insert(0, HERE)
    import combos
    cases = [c for c in combos.all_cases() if not combos.excluded(c)]
    verdicts = combos.model_verdicts(cases)
    d = os.path.join(work, "combos")
    os.makedirs(d, exist_ok=True)
    stat, prog = [], []
    for k, part in enumerate(combos.chunks(cases, 250)):
        text, _ = combos.program(part, with_main=False)
        p = os.path.join(d, f"static_{k:03d}.cres")
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        stat.append(p)
    ok = [c for c in cases if verdicts[c["id"]]["verdict"] == "ok"]
    for k, part in enumerate(combos.chunks(ok, 150)):
        text, _ = combos.program(part)
        p = os.path.join(d, f"run_{k:03d}.cres")
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        prog.append(p)
    return stat, prog


def first_diff(a, b):
    la, lb = a.splitlines(), b.splitlines()
    for i in range(max(len(la), len(lb))):
        x = la[i] if i < len(la) else "<end>"
        y = lb[i] if i < len(lb) else "<end>"
        if x != y:
            return f"line {i + 1}: old {x[:160]!r} / new {y[:160]!r}"
    return "same lines, different bytes"


DUMP_LINE = re.compile(r"^(== |\d+: -?\d+ -?\d+ -?\d+ -?\d+ -?\d+$|site \d+ kind )")


def sorted_dump(text):
    """The blocks of CRES_VMDUMP, sorted; lines the program itself wrote to stderr are dropped."""
    blocks, cur = [], []
    for line in text.splitlines():
        if not DUMP_LINE.match(line):
            continue
        if line.startswith("== ") and cur:
            blocks.append("\n".join(cur))
            cur = []
        cur.append(line)
    if cur:
        blocks.append("\n".join(cur))
    return "\n".join(sorted(blocks))


class Build:
    def __init__(self, d):
        self.crescc = os.path.join(d, "crescc" + EXT)
        self.cresi = os.path.join(d, "cresi" + EXT)
        for exe in (self.crescc, self.cresi):
            if not os.path.isfile(exe):
                sys.exit(f"not found: {exe}")


def task_diag(build, path, work, tag):
    code, out, err = run([build.crescc, "diagnose", STD, path])
    return f"exit {code}\n{out}{err}"


def task_c(build, path, work, tag, release, std=STD):
    out = os.path.join(work, tag, ("r_" if release else "d_") + re.sub(r"[^A-Za-z0-9_.]", "_", rel(path)) + ".c")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = [build.crescc, "c"] + (["--release"] if release else []) + [std, path, out]
    code, o, e = run(cmd, timeout=1800)
    text = ""
    if os.path.isfile(out):
        with open(out, "rb") as f:
            text = f.read().decode("utf-8", "replace")
        os.remove(out)
    return f"exit {code}\n{o}{e}\n{text}"


def task_bc(build, path, work, tag):
    env = dict(os.environ)
    # cresi looks for cresc/std above its own place: a build outside the checkout would find nothing
    env["CRES_HOME"] = ROOT
    env["CRES_VMDUMP"] = "1"
    env["CRES_BYTECODE_CACHE"] = "off"
    # only the code: the output of a test that writes files depends on what runs beside it. The
    # program runs in a fresh directory of its own (M60: before, tests of chapter 13 wrote their
    # files into the root of the checkout)
    fresh = tempfile.mkdtemp(prefix="samecode-bc-")
    try:
        code, out, err = run([build.cresi, "run", path], env=env, timeout=600, cwd=fresh)
    finally:
        shutil.rmtree(fresh, ignore_errors=True)
    return sorted_dump(err)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("parts", nargs="*")
    ap.add_argument("-j", type=int, default=min(os.cpu_count() or 4, 16))
    ap.add_argument("--only")
    ap.add_argument("--snapshot")
    ap.add_argument("--keep")
    ap.add_argument("--no-combos", action="store_true")
    ap.add_argument("--cache")
    a = ap.parse_args()
    parts = a.parts or ["diag", "c", "bc"]
    old, new = Build(a.old), Build(a.new)
    work = a.keep or tempfile.mkdtemp(prefix="samecode_")
    os.makedirs(work, exist_ok=True)
    rx = re.compile(a.only) if a.only else None

    def keep(paths):
        return [p for p in paths if not rx or rx.search(rel(p))]

    cstat, cprog = ([], []) if a.no_combos else combos_files(work)
    diag_in = keep(cres_files("conformance", "cres-grammar/tests") + cstat)
    rt_in = keep(cres_files("conformance", runtime_only=True)
                 + [os.path.join(ROOT, "bench", f) for f in sorted(os.listdir(os.path.join(ROOT, "bench"))) if re.match(r"b\d+_.*\.cres$", f)]
                 + cprog)
    bc_in = rt_in

    jobs = []
    if "diag" in parts:
        jobs += [("diag", p, lambda b, p, t: task_diag(b, p, work, t)) for p in diag_in]
    if "c" in parts:
        jobs += [("c", p, lambda b, p, t: task_c(b, p, work, t, False)) for p in rt_in]
        jobs += [("c-release", p, lambda b, p, t: task_c(b, p, work, t, True)) for p in rt_in]
        if a.snapshot:
            sstd = os.path.join(a.snapshot, "cresc", "std")
            scomp = os.path.join(a.snapshot, "cres-compiler")
            jobs += [("c-compiler", scomp, lambda b, p, t: task_c(b, p, work, t, False, sstd)),
                     ("c-release-compiler", scomp, lambda b, p, t: task_c(b, p, work, t, True, sstd))]
    if "bc" in parts:
        jobs += [("bc", p, lambda b, p, t: task_bc(b, p, work, t)) for p in bc_in]

    cache = {}
    if a.cache and os.path.isfile(a.cache):
        with open(a.cache, "rb") as f:
            cache = pickle.load(f)

    def key_of(kind, path):
        h = hashlib.sha1()
        if os.path.isfile(path):
            with open(path, "rb") as f:
                h.update(f.read())
        return f"{kind}|{rel(path)}|{h.hexdigest()}"

    def one(job):
        kind, path, fn = job
        k = key_of(kind, path)
        x = cache.get(k)
        if x is None:
            x = fn(old, path, "old")
            cache[k] = x
        y = fn(new, path, "new")
        if x != y and kind == "bc":
            # a test whose path through the code depends on files or time: once more, one after the other
            x = fn(old, path, "old")
            y = fn(new, path, "new")
        return kind, path, x, y

    counts, diffs = {}, []
    with concurrent.futures.ThreadPoolExecutor(max(1, a.j)) as ex:
        for kind, path, x, y in ex.map(one, jobs):
            n = counts.setdefault(kind, [0, 0, 0])
            n[0] += 1
            n[2] += kind == "bc" and not x and not y
            if x != y:
                n[1] += 1
                diffs.append(f"{kind} {rel(path)}: {first_diff(x, y)}")
    if a.cache:
        with open(a.cache, "wb") as f:
            pickle.dump(cache, f)
    for kind, (n, bad, empty) in counts.items():
        # without code: neither build translates the program (it is meant to fail when built)
        print(f"{kind}: {n} inputs, {bad} differ" + (f", {empty} without code" if empty else ""))
    for d in diffs[:300]:
        print("  DIFF", d)
    if len(diffs) > 300:
        print(f"  ... {len(diffs) - 300} more")
    if not a.keep:
        shutil.rmtree(work, ignore_errors=True)
    if any(empty == n for n, _, empty in counts.values()):
        print("Nothing was compared: neither build showed any code")
        return 1
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
