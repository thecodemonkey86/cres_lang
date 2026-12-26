#!/usr/bin/env python3
"""Compare the code of both backends with the steps of the front end (M66).

For every operation (a call, an operator, an assignment, the head of a loop, ...) front determines
once in which order its operands are evaluated and what has to be fixed, held, locked, converted and
written back (`crescc steps` prints it). With the environment variable CRES_STEPS, crescc and cresi
report every place where the code they generate does not follow it, and every list of steps that
breaks the general rules. This script runs both over many inputs and collects the differences:

  native   `crescc c` and `crescc c --release` for every runtime test, every program of bench/, the
           runtime cases of combos.py, the compiler, cresi, the programs in sequences/ and N random
           programs of fuzz_lang.py
  cresi    `cresi run` for the same programs (it lowers what runs), and for the compiler, which
           lists its own steps
  list     `crescc steps --all` for the programs in sequences/ prints sequences/expected.txt: the
           other parts do not show a list that asks for too little (--update writes the file)
  check    `crescc steps --check` for the compiler, cresi and their libraries: no list breaks a
           rule, and the checker finds at least 95 % of the lists with one change

Usage (from the repository root or from cres-compiler/):

  python -X utf8 cres-compiler/steps.py [--tools DIR] [native] [cresi] [list] [check]
         [-j N] [--only REGEX] [--random N] [--seed N] [--profile LIST] [--no-tests] [--report FILE] [--update]

--random N takes N programs of every profile in LIST (default,alias,forms,threads,...; default:
default). --no-tests leaves out everything but the random programs.

DIR holds crescc(.exe) and cresi(.exe), default cres-compiler/build. The exit code is 1 if a
difference is found.
"""

import argparse
import collections
import concurrent.futures
import difflib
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
sys.path.insert(0, HERE)

LINE = re.compile(r"^(.*?):(\d+):(\d+): \[(\w+) (\w+)\] (.*)$")
FOUND = re.compile(r"(\d+) of (\d+) changed sequences found")


def rel(p):
    p = os.path.abspath(p)
    return (os.path.relpath(p, ROOT) if p.startswith(ROOT) else p).replace("\\", "/")


def general(what):
    """A difference without its numbers."""
    what = re.sub(r"\b(reference|variable|operand|locks|step) \d+", r"\1 N", what)
    return re.sub(r"writes back \d+ values instead of \d+", "writes back N values", what)


SEQUENCES = os.path.join(HERE, "sequences")
EXPECTED = os.path.join(SEQUENCES, "expected.txt")


def listing(out):
    """The output of crescc steps for sequences/, with the names of the files instead of their paths"""
    lines = (re.sub(r"^\S*[\\/]sequences[\\/]src[\\/]", "", x.rstrip()) for x in out.splitlines())
    return "\n".join(lines).rstrip("\n") + "\n"


def compare_list(out, update=False):
    """The first differences between out and sequences/expected.txt, as a unified diff"""
    new = listing(out)
    if update:
        with open(EXPECTED, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        return []
    with open(EXPECTED, encoding="utf-8") as f:
        old = f.read()
    return list(difflib.unified_diff(old.splitlines(), new.splitlines(), "expected", "now", lineterm="", n=2))


def run(cmd, steps, cwd=None, timeout=1800):
    """Runs cmd in shadow mode; its differences and its output."""
    env = dict(os.environ, CRES_STEPS=steps, CRES_HOME=os.environ.get("CRES_HOME", ROOT), CRES_BYTECODE_CACHE="off")
    try:
        p = subprocess.run(cmd, capture_output=True, env=env, cwd=cwd or ROOT, timeout=timeout, stdin=subprocess.DEVNULL)
        code, out = p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        code, out = -1, "TIMEOUT"
    lines = []
    if os.path.isfile(steps):
        with open(steps, encoding="utf-8", errors="replace") as f:
            lines = [x.rstrip("\n") for x in f]
        os.remove(steps)
    return code, out, lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts", nargs="*")
    ap.add_argument("--tools", default=os.path.join(HERE, "build"))
    ap.add_argument("-j", type=int, default=min(os.cpu_count() or 4, 16))
    ap.add_argument("--only")
    ap.add_argument("--random", type=int, default=0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--profile", default="default")
    ap.add_argument("--no-tests", action="store_true")
    ap.add_argument("--report")
    ap.add_argument("--update", action="store_true", help="write sequences/expected.txt")
    ap.add_argument("--keep", help="directory for the generated programs (it stays)")
    a = ap.parse_args()
    parts = a.parts or ["native", "cresi", "list", "check"]
    for p in parts:
        if p not in ("native", "cresi", "list", "check"):
            sys.exit(f"unknown part: {p}")
    crescc = os.path.abspath(os.path.join(a.tools, "crescc" + EXT))
    cresi = os.path.abspath(os.path.join(a.tools, "cresi" + EXT))
    for exe in (crescc, cresi):
        if not os.path.isfile(exe):
            sys.exit(f"not found: {exe}")
    rx = re.compile(a.only) if a.only else None
    work = os.path.abspath(a.keep) if a.keep else tempfile.mkdtemp(prefix="steps_")
    os.makedirs(work, exist_ok=True)
    try:
        progs = []
        if not a.no_tests:
            import samecode
            progs = samecode.cres_files("conformance", runtime_only=True)
            bench = os.path.join(ROOT, "bench")
            progs += [os.path.join(bench, f) for f in sorted(os.listdir(bench)) if re.match(r"b\d+_.*\.cres$", f)]
            progs += samecode.combos_files(work)[1]
        if a.random:
            import fuzz_lang
            for profile in a.profile.split(","):
                for seed in range(a.seed, a.seed + a.random):
                    d = os.path.join(work, profile, f"r{seed}")
                    os.makedirs(d, exist_ok=True)
                    progs.append(str(fuzz_lang.write_program(fuzz_lang.generate(seed, profile=profile)[0], d)))
        progs = [p for p in progs if not rx or rx.search(rel(p))]
        trees = [] if a.no_tests else [HERE, os.path.join(HERE, "interp")]
        trees = [p for p in trees if not rx or rx.search(rel(p))]

        jobs = []
        if "native" in parts:
            lists = [SEQUENCES] if not a.no_tests and (not rx or rx.search(rel(SEQUENCES))) else []
            for p in progs + trees + lists:
                jobs += [("native", p, False), ("native", p, True)]
        if "cresi" in parts:
            jobs += [("cresi", p, False) for p in progs] + [("cresi", p, True) for p in trees[:1]]
        if "list" in parts and not a.no_tests:
            jobs.append(("list", SEQUENCES, False))
        if "check" in parts:
            jobs += [("check", p, False) for p in trees]

        def one(k):
            kind, path, flag = jobs[k]
            steps = os.path.join(work, f"s{k}.txt")
            if kind == "native":
                out = os.path.join(work, f"c{k}.c")
                r = run([crescc, "c"] + (["--release"] if flag else []) + [STD, path, out], steps)
                if os.path.isfile(out):
                    os.remove(out)
                return r
            if kind == "check":
                return run([crescc, "steps", "--check", STD, path], steps)
            if kind == "list":
                return run([crescc, "steps", "--all", STD, path], steps)
            d = os.path.join(work, f"d{k}")
            os.makedirs(d, exist_ok=True)
            try:
                if flag:
                    return run([cresi, "run", path, "--", "steps", STD, os.path.join(path, "front")], steps, cwd=d)
                # it lowers a function at its first call: a long run (bench/) shows nothing new
                return run([cresi, "run", path], steps, cwd=d, timeout=120)
            finally:
                shutil.rmtree(d, ignore_errors=True)

        counts, kinds, rows, bad = collections.Counter(), collections.Counter(), {}, []
        with concurrent.futures.ThreadPoolExecutor(max(1, a.j)) as ex:
            for (kind, path, flag), (code, out, lines) in zip(jobs, ex.map(one, range(len(jobs)))):
                counts[kind] += 1
                for x in lines:
                    if x in rows:
                        continue
                    rows[x] = path
                    m = LINE.match(x)
                    kinds[f"[{m[4]} {m[5]}] {general(m[6])}" if m else x] += 1
                if kind == "check":
                    m = FOUND.search(out)
                    if code != 0 or not m or int(m[1]) * 100 < int(m[2]) * 95:
                        bad.append(f"check {rel(path)}: exit code {code}\n{out[-2000:]}")
                    else:
                        print(f"check {rel(path)}: " + "; ".join(x.strip() for x in out.splitlines()[:2]))
                elif kind == "list":
                    diff = compare_list(out, a.update) if code == 0 else [out[-2000:]]
                    if diff:
                        bad.append(f"list {rel(path)}: exit code {code}\n" + "\n".join(diff[:60]))
                    else:
                        print(f"list {rel(path)}: " + ("written" if a.update else "as expected"))
                elif kind == "native" and code != 0 and path in trees + [SEQUENCES]:
                    bad.append(f"{kind} {rel(path)}: exit code {code}\n{out[-2000:]}")
        if a.report:
            with open(a.report, "w", encoding="utf-8", newline="\n") as f:
                f.writelines(x + "\n" for x in rows)
        print("inputs: " + ", ".join(f"{n} {k}" for k, n in counts.items()))
        print(f"{len(rows)} differences")
        for k, n in kinds.most_common(60):
            print(f"  {n:6} {k}")
        for x in bad:
            print(x)
        return 1 if rows or bad else 0
    finally:
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
