#!/usr/bin/env python3
"""Compare the code of both backends with the steps of the front end (M66).

For every operation (a call, an operator, an assignment, the head of a loop, ...) front determines
once in which order its operands are evaluated and what has to be fixed, held, locked, converted and
written back (`crescc steps` prints it). With the environment variable CRES_STEPS, crescc and cresi
report every place where the code they generate does not follow it, and every list of steps that
breaks the general rules. This script runs both over many inputs and collects the differences:

  native   `crescc c` and `crescc c --release` for every runtime test, every program of bench/, the
           runtime cases of combos.py (the main table, --returns, --results and --choices), the compiler,
           cresi, the programs in sequences/ and N random programs of fuzz_lang.py
  cresi    `cresi run` for the same programs (it lowers what runs): sequences/ once for every name that
           its main knows, and the compiler, which lists its own steps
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
difference is found, and also if a run gives no evidence: each backend writes its name to FILE.compared
when it has compared its first operation (CRES_STEPS=FILE), and only the name of the backend that was
asked counts. What a backend leaves out later is a difference: at the end of every body it reports the
operations it did not register. The end of the output counts per part

  compared    the backend compared; for cresi also how many of these programs ended with an error (as
              most tests of errors do) or were stopped after two minutes
  rejected    a random program that the front end rejects (allowed for no other program)
  failed      anything else: the tool did not start, stopped before the first operation or crashed

A part that is asked for by name and has no input is an error as well.

The programs and outputs of a run are in a new directory of their own, below DIR with --keep DIR; nothing
else in DIR is touched.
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


def listing(out, folder=SEQUENCES):
    """The output of crescc steps for folder (sequences/), with the names of the files instead of their
    paths: only the start of a line that is the path of a source file, whatever is in it"""
    src = os.path.join(folder, "src").replace("\\", "/") + "/"
    lines = (x.rstrip() for x in out.splitlines())
    lines = (x[len(src):] if x[:len(src)].replace("\\", "/") == src else x for x in lines)
    return "\n".join(lines).rstrip("\n") + "\n"


def compare_list(out, update=False, folder=SEQUENCES):
    """The first differences between out and sequences/expected.txt, as a unified diff"""
    new = listing(out, folder)
    if update:
        with open(EXPECTED, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        return []
    with open(EXPECTED, encoding="utf-8") as f:
        old = f.read()
    return list(difflib.unified_diff(old.splitlines(), new.splitlines(), "expected", "now", lineterm="", n=2))


def sequence_calls(folder=SEQUENCES):
    """The names that main in sequences/ takes, and the methods in reading.cres and writing.cres that
    nothing calls: cresi would not compare them"""
    text = {}
    for name in ("main", "reading", "writing"):
        with open(os.path.join(folder, "src", name + ".cres"), encoding="utf-8") as f:
            text[name] = f.read()
    names = re.findall(r'^        case "(\w+)":', text["main"], re.M)
    methods = re.findall(r"^    \w[^(;=]*? (\w+)\(.*\{", text["reading"] + "\n" + text["writing"], re.M)
    return names, [m for m in methods if len(re.findall(rf"\b{m}\(", "".join(text.values()))) < 2]


def table_files(work):
    """The cases that the model accepts of three more tables of combos.py, as programs: they return and
    use a borrow in more ways than the main table (a place behind `return mut` that begins at a call,
    a result `ref T` with T = shared C), and they keep a choice with an own and a shared side or write
    below it. The other tables take about seven times as long, and in December 2026 they showed
    nothing that the rest of the inputs does not"""
    import combos
    d = os.path.join(work, "combos")
    os.makedirs(d, exist_ok=True)
    out = []
    for table, cases in ((combos.RT_TABLE, combos.rt_cases()), (combos.RS_TABLE, combos.rs_cases()), (combos.CH_TABLE, combos.ch_cases())):
        name, expected = table[:2]
        for k, part in enumerate(combos.chunks([c for c in cases if expected(c)[0]], 150)):
            out.append(os.path.join(d, f"{name}_{k:03d}.cres"))
            with open(out[-1], "w", encoding="utf-8", newline="\n") as f:
                f.write(combos.ln_program(part, table=table)[0])
    return out


TIMEOUT = -1000
# a message of the front end with the number of its rule: it did not accept the program
REJECTED = re.compile(r"\[[RV]-\d+\.\d+")


# the name that the backend of a part writes when it has compared
BACKEND = {"native": "crescc", "cresi": "cresi"}


def compared_by(steps):
    """The backends that have compared with CRES_STEPS=steps; removes their file"""
    marker = steps + ".compared"
    if not os.path.isfile(marker):
        return set()
    with open(marker, encoding="utf-8", errors="replace") as f:
        names = set(f.read().split())
    os.remove(marker)
    return names


def run(cmd, steps, cwd=None, timeout=1800, backend=None):
    """Runs cmd in shadow mode: exit code, output, differences and whether backend has compared."""
    env = dict(os.environ, CRES_STEPS=steps, CRES_HOME=os.environ.get("CRES_HOME", ROOT), CRES_BYTECODE_CACHE="off")
    try:
        p = subprocess.run(cmd, capture_output=True, env=env, cwd=cwd or ROOT, timeout=timeout, stdin=subprocess.DEVNULL)
        code, out = p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        code, out = TIMEOUT, f"time limit of {timeout} s"
    except OSError as e:
        code, out = 1, f"not started: {e}"
    lines = []
    if os.path.isfile(steps):
        with open(steps, encoding="utf-8", errors="replace") as f:
            lines = [x.rstrip("\n") for x in f]
        os.remove(steps)
    return code, out, lines, backend in compared_by(steps)


def state(kind, code, out, compared, may_reject):
    """What a run is evidence of: (compared|rejected|failed, note)"""
    if kind == "native":
        if code == 0 and compared:
            return "compared", ""
    elif compared and code == TIMEOUT:
        return "compared", "stopped after the time limit"
    elif compared and 0 <= code < 256:
        # the exit code of a program that ends with an error is not 0; a crash of cresi is above or below
        return "compared", "ended with an error" if code != 0 else ""
    if may_reject and not compared and code == 1 and REJECTED.search(out):
        return "rejected", ""
    return "failed", ""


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
    ap.add_argument("--keep", metavar="DIR", help="keep the generated programs, in a new directory below DIR")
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
    if a.keep:
        os.makedirs(a.keep, exist_ok=True)
    work = tempfile.mkdtemp(prefix="steps_", dir=os.path.abspath(a.keep) if a.keep else None)
    if a.keep:
        print(f"work directory: {work}")
    try:
        progs, drawn = [], set()
        if not a.no_tests:
            import samecode
            progs = samecode.cres_files("conformance", runtime_only=True)
            bench = os.path.join(ROOT, "bench")
            progs += [os.path.join(bench, f) for f in sorted(os.listdir(bench)) if re.match(r"b\d+_.*\.cres$", f)]
            progs += samecode.combos_files(work)[1] + table_files(work)
        if a.random:
            import fuzz_lang
            for profile in a.profile.split(","):
                for seed in range(a.seed, a.seed + a.random):
                    d = os.path.join(work, profile, f"r{seed}")
                    os.makedirs(d, exist_ok=True)
                    progs.append(str(fuzz_lang.write_program(fuzz_lang.generate(seed, profile=profile)[0], d)))
                    drawn.add(progs[-1])
        progs = [p for p in progs if not rx or rx.search(rel(p))]
        trees = [] if a.no_tests else [HERE, os.path.join(HERE, "interp")]
        trees = [p for p in trees if not rx or rx.search(rel(p))]

        jobs, bad = [], []
        lists = [SEQUENCES] if not a.no_tests and (not rx or rx.search(rel(SEQUENCES))) else []
        if "native" in parts:
            for p in progs + trees + lists:
                jobs += [("native", p, False), ("native", p, True)]
        if "cresi" in parts:
            jobs += [("cresi", p, False) for p in progs] + [("cresi", p, True) for p in trees[:1]]
            for p in lists:
                names, uncalled = sequence_calls(p)
                jobs += [("cresi", p, name) for name in names]
                bad += [f"cresi {rel(p)}: nothing calls {m}, so it is not compared" for m in uncalled]
        if "list" in parts and not a.no_tests:
            jobs.append(("list", SEQUENCES, False))
        if "check" in parts:
            jobs += [("check", p, False) for p in trees]

        def one(k):
            kind, path, flag = jobs[k]
            steps, by = os.path.join(work, f"s{k}.txt"), BACKEND.get(kind)
            if kind == "native":
                out = os.path.join(work, f"c{k}.c")
                r = run([crescc, "c"] + (["--release"] if flag else []) + [STD, path, out], steps, backend=by)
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
                if path == SEQUENCES:
                    return run([cresi, "run", path, "--", flag], steps, cwd=d, backend=by)
                if flag:
                    return run([cresi, "run", path, "--", "steps", STD, os.path.join(path, "front")], steps, cwd=d, backend=by)
                if os.sep + "ffi" + os.sep in path and path in drawn:
                    # crescc builds the C library of the project first and then starts cresi
                    return run([crescc, "run", "--interp", path], steps, cwd=d, timeout=600, backend=by)
                # it lowers a function at its first call: a long run (bench/) shows nothing new
                return run([cresi, "run", path], steps, cwd=d, timeout=120, backend=by)
            finally:
                shutil.rmtree(d, ignore_errors=True)

        counts, kinds, rows = collections.Counter(), collections.Counter(), {}
        states, notes = collections.Counter(), collections.Counter()
        with concurrent.futures.ThreadPoolExecutor(max(1, a.j)) as ex:
            for (kind, path, flag), (code, out, lines, compared) in zip(jobs, ex.map(one, range(len(jobs)))):
                counts[kind] += 1
                if kind in ("native", "cresi"):
                    what, note = state(kind, code, out, compared, path in drawn)
                    states[kind, what] += 1
                    notes[kind, note] += 1
                    if what == "failed":
                        bad.append(f"{kind} {rel(path)}: exit code {code}, {'compared' if compared else BACKEND[kind] + ' compared nothing'}\n{out[-1000:]}")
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
        if a.report:
            with open(a.report, "w", encoding="utf-8", newline="\n") as f:
                f.writelines(x + "\n" for x in rows)
        for kind in a.parts or (parts if not jobs else []):
            if not counts[kind]:
                bad.append(f"{kind}: no input")
        print("inputs: " + (", ".join(f"{n} {k}" for k, n in counts.items()) or "none"))
        for kind in ("native", "cresi"):
            if counts[kind]:
                extra = ", ".join(f"{n} {note}" for (k, note), n in sorted(notes.items()) if k == kind and note)
                print(f"{kind}: {states[kind, 'compared']} compared" + (f" ({extra})" if extra else "")
                      + f", {states[kind, 'rejected']} rejected, {states[kind, 'failed']} failed")
        print(f"{len(rows)} differences")
        for k, n in kinds.most_common(60):
            print(f"  {n:6} {k}")
        for x in bad[:20]:
            print(x)
        if len(bad) > 20:
            print(f"and {len(bad) - 20} more errors")
        return 1 if rows or bad else 0
    finally:
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
