#!/usr/bin/env python3
"""Catalogue of old faults of the code generation (M58): does a tool find them again?

Every file cres-compiler/faults/ID.fault describes a fault of CGen (native code) or VmLower
(cresi) that was fixed earlier, and the edit that puts it back into today's sources:

    id: cgen-cellend-outer
    runtime: native | cresi | both          which program the edit changes
    fix: c691997                            commit of the fix
    found: audit report                     who found it then
    tests: ch08_statements/runtime/l28_…    conformance tests of the fix (left out of every run)
    shows: output | asan | lsan | tsan | msvc-release | build | none
    tool: locks                             the tool that finds it; --run asks it first
    needs: cl                               optional: only a build with this C compiler shows it
    exempt: reason                          no tool can find it, and why; --run then only checks that
                                            the tests of the fix still do
    cause: one sentence
    note: optional

    --- PATH (from the repository root)
    <<<<
    old text (exactly once in the file)
    ====
    new text
    >>>>                                    more blocks for the same file may follow

`shows` says what makes the fault visible on its own tests: wrong output, a report of a
sanitizer, a release build with MSVC, invalid C (build), or nothing (`none`: the fault can no
longer be put back, the entry stays as a record and does not count).

    python -X utf8 cres-compiler/faults.py --list
    python -X utf8 cres-compiler/faults.py --check [--only REGEX]
        put each fault back, build, and run the tests of its fix: they must fail (otherwise the
        entry does not count, because the fault is not really back); in cresi, where they run with
        checking, a plain run that deviates from cresc counts as well
    python -X utf8 cres-compiler/faults.py --steps [--only REGEX]
        M66: put each fault back and translate the tests of its fix with CRES_STEPS: does the
        comparison of the generated code with the steps of the front end show the fault? The
        translation is enough, the programs need not deviate. A fault that it does not show is no
        error: it lies outside what the steps describe
    python -X utf8 cres-compiler/faults.py --run [--only REGEX] [--part K/N] [--one K] [--tools LIST] [--seeds N]
                                           [--first S] [--all] [--report FILE] [--max-time SECONDS]
                                           [--budget SECONDS] [--fault-limit SECONDS] [--parallel N]
                                           [--builds N] [--resume] [--no-cresc] [--with-exempt]
        put each fault back and ask the tools without the tests of its fix, first the one its entry
        names (tool:), then the others, cheapest first; the first tool that finds it ends the run
        for this fault (--all: every tool)

An entry without `tool:` is a new one: name the tool that --run found it with (--report says
which), extend a generator by the pattern if none did, and only if no generated program can show
the fault give the reason as `exempt:`. An exempt entry is not hidden: --run puts its fault back
and runs the tests of its fix, which must fail (status `tests only`; otherwise the run fails), and
--with-exempt asks the tools all the same (a tool that finds it ends the exemption: `not exempt`).

Where a fault does not change what crescc writes, its program cannot show it. So the tools get
--same with today's crescc and build natively only the programs whose C code the fault changes
(unchanged.py). A fault in the C runtime changes no C code of crescc: its programs are built with a
runtime of their own (CRES_HOME is a directory with the changed copy), and the tools make the full run.

Tools (--tools, default forms,combos,access,alias,cmp,fuzz,locks,operands,aborts,shared,choices; in the
order of their cost per finding: the profiles forms and alias found most faults of CGen in less time
than compare_c.py under the sanitizer):
  forms    fuzz_lang.py --profile forms, N seeds, natively every seed under the sanitizer: dense
           programs of the forms behind the entries of this catalogue (fuzz_forms.py); not for a
           fault that shows: tsan, because they start no threads
  combos   combos.py with the runtimes the fault changes (cresi with its access checking)
  access   cresi faults: compare_c.py --interp with the access checking of cresi (CRES_CHECK_ACCESS=1)
  alias    fuzz_lang.py --profile alias, N seeds, natively every seed under the sanitizer
  cmp      compare_c.py over all runtime tests and 50 FCres programs; native under the sanitizer
  fuzz     fuzz_lang.py, N seeds (default 1000), natively every seed under the sanitizer
  locks    combos.py --locks, the table of runtime locks of operands, arguments and loop sources;
           the faults it finds name it
  operands combos.py --operands, the table of operands whose place a later operand changes; the
           faults it finds name it
  aborts   combos.py --aborts, the table of finished values when a later part throws; the faults it
           finds name it
  shared   combos.py --shared, the table of shared values
  choices  combos.py --choices, the table of choices with an own and a shared side
  threads  M60: fuzz_lang.py --profile threads, N seeds, natively every seed under the sanitizer
           (ThreadSanitizer for a fault that shows: tsan)
  ffi      M60: fuzz_lang.py --profile ffi, N seeds, natively every seed under the sanitizer
The fuzzer ends at the first finding (--stop) and splices none of the tests of the fix into its
programs. Its finding counts only if one of its programs shows nothing with today's crescc; if all
of them deviate there as well, the run fails with a tool error, for that is a new fault. The tables
need no such check: other parts of the CI run them completely with today's crescc. The profiles
threads and ffi are not in the default list; name them with --tools (the nightly run does). The
tool that an entry names is asked even if --tools does not list it.
Only exit code 1 of a tool is a finding (the tools end with 0 without one and with 2 on an error of
their own). A tool stopped at its time limit (2 * --max-time + 1200 s, at most what --fault-limit
leaves for the fault) has no finding; any other exit code or a Python traceback is a tool error. A
fault that no tool found and where a tool failed is reported as `tool error`, not as `not found`;
--resume runs it again. Before the run faults.py checks that the programs the tools need exist.
The sanitizer is AddressSanitizer (with LeakSanitizer outside Windows), ThreadSanitizer for a
fault that shows: tsan. --part K/N takes every N-th fault from K, --one K the K-th fault, counted
on from the first after the last (one per nightly part, however long the catalogue is); --budget
ends a run after so many seconds, the faults left are reported as `not reached`. --parallel N
runs the tools of N faults at the same time (for the builds see --builds); the report is written
after every fault, and --resume keeps the faults it already decides.

Needs build/crescc and build/cresi of today's state, cresc/target/debug/cresc (not for cmp on a
native fault: it compares native code with cresi), and under Windows the MSVC environment. Faults
that only a sanitizer missing on this platform (TSan and LSan under Windows) or another C compiler
(needs: cl) shows are reported as `skipped`. Work files go to cres-compiler/build/faults/;
a build stays there and is used again as long as the sources, crescc and the entry are the same
(--rebuild: not). --builds N builds N faults at the same time, each in a copy of its own.
Exit code 0 if every counted fault was found or is exempt and shown by its tests (--run), or is
really back (--check).
"""

import argparse
import concurrent.futures
import hashlib
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import steps as comparison  # noqa: E402
import unchanged  # noqa: E402

ROOT = os.path.dirname(HERE)
WIN = os.name == "nt"
EXE = ".exe" if WIN else ""
FAULTS = os.path.join(HERE, "faults")
WORK = os.path.join(HERE, "build", "faults")
TOOLS = ["forms", "combos", "access", "alias", "cmp", "fuzz", "locks", "operands", "aborts", "shared", "choices"]
TABLES = ("combos", "locks", "operands", "aborts", "shared", "choices")
PROFILES = ("fuzz", "alias", "forms", "threads", "ffi")
# known differences of today's state (as in the CI); since M60 none
SKIP_ALWAYS = []


def parse(path):
    text = open(path, encoding="utf-8").read()
    head, _, rest = text.partition("\n--- ")
    f = {"edits": []}
    for line in head.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            f[k.strip()] = v.strip()
    f["tests"] = [t.strip() for t in f.get("tests", "").split(",") if t.strip()]
    if rest:
        for block in ("--- " + rest).split("\n--- ")[0:]:
            block = block[4:] if block.startswith("--- ") else block
            target = block.partition("\n")[0].strip()
            edits = re.findall(r"\n<<<<\n(.*?)\n====\n(.*?)\n?>>>>", block, re.S)
            if not edits or len(edits) != block.count("\n<<<<\n"):
                raise SystemExit(f"{path}: cannot read edit block")
            f["edits"] += [(target, old, new) for old, new in edits]
    return f


def catalogue(only=None):
    out = []
    for name in sorted(os.listdir(FAULTS)):
        if name.endswith(".fault"):
            f = parse(os.path.join(FAULTS, name))
            if only and not re.search(only, f["id"]):
                continue
            out.append(f)
    return out


def kill_tree(p):
    """ends p and every process it started (a test program that hangs keeps the pipes open)"""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def spawn(cmd, env, timeout):
    """output and exit code of cmd; after timeout seconds the whole process tree ends (None)"""
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", **kw)
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out
    except subprocess.TimeoutExpired:
        kill_tree(p)
        try:
            out, _ = p.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            out = ""
        return None, out or ""


def run(cmd, env=None, timeout=3600):
    t = time.time()
    code, out = spawn(cmd, env, timeout)
    if code is None:
        return -9, "TIMEOUT " + out[-2000:], time.time() - t
    return code, out, time.time() - t


def fresh_copy(k):
    """a fresh copy of cres-compiler without build output; edits go there (a run that was stopped
    may have left a fault in the old copy). k: number of the copy, one per build at the same time"""
    copy = os.path.join(WORK, f"src{k}" if k else "src", "cres-compiler")
    if os.path.isdir(copy):
        shutil.rmtree(copy)
    shutil.copytree(HERE, copy, ignore=shutil.ignore_patterns("build", "__pycache__", "tests_c", "faults"))
    return copy


def target_path(copy, path):
    rel = path.replace("\\", "/")
    assert rel.startswith("cres-compiler/"), path
    return os.path.join(copy, rel[len("cres-compiler/"):])


def sources_digest():
    """what a build depends on besides the edit: the sources and today's crescc and cresi"""
    h = hashlib.sha256()
    for base in (os.path.join(HERE, "src"), os.path.join(HERE, "front"), os.path.join(HERE, "interp"),
                 os.path.join(HERE, "runtime"), os.path.join(ROOT, "cresc", "std")):
        for d, dirs, files in os.walk(base):
            dirs[:] = sorted(x for x in dirs if x not in ("build", "__pycache__"))
            for name in sorted(files):
                p = os.path.join(d, name)
                h.update(os.path.relpath(p, ROOT).replace("\\", "/").encode("utf-8") + b"\0" + unchanged.digest(p).encode())
    for exe in ("crescc", "cresi"):
        p = os.path.join(HERE, "build", exe + EXE)
        h.update(unchanged.digest(p).encode() if os.path.isfile(p) else b"-")
    return h.hexdigest()


def apply(f, copy):
    saved = {}
    for path, old, new in f["edits"]:
        p = target_path(copy, path)
        if p not in saved:
            saved[p] = open(p, encoding="utf-8", newline="").read()
        s = open(p, encoding="utf-8", newline="").read()
        crlf = "\r\n" in s
        o = old.replace("\n", "\r\n") if crlf else old
        n = new.replace("\n", "\r\n") if crlf else new
        if s.count(o) != 1:
            restore(saved)
            return None, f"edit does not apply ({s.count(o)} occurrences in {path})"
        open(p, "w", encoding="utf-8", newline="").write(s.replace(o, n))
    return saved, ""


def restore(saved):
    for p, s in saved.items():
        open(p, "w", encoding="utf-8", newline="").write(s)


def home(f, d):
    """CRES_HOME for the programs of this fault: crescc takes the C runtime from there, so a fault in the
    runtime needs a home of its own"""
    return os.path.join(d, "home") if any("/runtime/" in p for p, _, _ in f["edits"]) else ROOT


def build(f, copy):
    """crescc and cresi with the fault, in WORK/out/ID; an unchanged partner is copied"""
    d = os.path.join(WORK, "out", f["id"])
    os.makedirs(d, exist_ok=True)
    env = dict(os.environ, CRES_HOME=ROOT, CRES_BUILD_CACHE=os.path.join(WORK, "cache"))
    crescc = os.path.join(HERE, "build", "crescc" + EXE)
    rt = f["runtime"]
    for exe in ("crescc", "cresi"):
        p = os.path.join(d, exe + EXE)
        if os.path.exists(p):
            os.remove(p)
    log = ""
    t = time.time()
    own = home(f, d)
    if own != ROOT:
        shutil.rmtree(own, ignore_errors=True)
        shutil.copytree(os.path.join(copy, "runtime"), os.path.join(own, "cres-compiler", "runtime"))
        shutil.copytree(os.path.join(ROOT, "cresc", "std"), os.path.join(own, "cresc", "std"))
    if rt in ("native", "both"):
        code, out, _ = run([crescc, "build", "--release", "-o", os.path.join(d, "crescc" + EXE), copy], env, 1800)
        log += out
        if code != 0:
            return None, time.time() - t, log
    else:
        shutil.copy(crescc, os.path.join(d, "crescc" + EXE))
    if rt in ("cresi", "both"):
        code, out, _ = run([crescc, "build", "--release", "-o", os.path.join(d, "cresi" + EXE), os.path.join(copy, "interp")], env, 1800)
        log += out
        if code != 0:
            return None, time.time() - t, log
    else:
        shutil.copy(os.path.join(HERE, "build", "cresi" + EXE), os.path.join(d, "cresi" + EXE))
    return d, time.time() - t, log


def judge(code, out):
    """(Fund, Werkzeugfehler) aus Exit-Code und Ausgabe eines Werkzeugs: nur Exit-Code 1 ist ein Fund
    (Review M58-001); über der Zeitgrenze abgebrochen (-9) ist keiner, jeder andere Exit-Code oder ein
    Traceback ist ein Fehler des Werkzeugs"""
    crashed = "Traceback (most recent call last)" in out or code not in (0, 1, -9)
    return code == 1 and not crashed, crashed


def prerequisites(tools, no_cresc=False):
    """what the tools need and is missing (Review M58-001: a missing program is no finding)"""
    need = [os.path.join(HERE, "build", "crescc" + EXE), os.path.join(HERE, "build", "cresi" + EXE)]
    if set(tools) & ({*TABLES, "access"} if no_cresc else {*TABLES, "access", *PROFILES}):
        need.append(os.path.join(ROOT, "cresc", "target", "debug", "cresc" + EXE))
    return [p for p in need if not os.path.isfile(p)]


def unsupported(f):
    s = f.get("shows", "output")
    if WIN and s in ("lsan", "tsan"):
        return f"{s} is not available under Windows"
    if not WIN and (s == "msvc-release" or f.get("needs") == "cl"):
        return "only MSVC shows it"
    return ""


def test_dir(f, d):
    """the tests of the fix as a conformance tree"""
    td = os.path.join(d, "fixtests")
    shutil.rmtree(td, ignore_errors=True)
    n = 0
    for t in f["tests"]:
        ch, kind, stem = t.split("/")
        src = os.path.join(ROOT, "conformance", ch, kind)
        for name in sorted(os.listdir(src)):
            if name == stem or name == stem + ".cres" or (name.startswith(stem) and name[len(stem):len(stem) + 1] in ("_", ".")):
                dst = os.path.join(td, "conformance", ch, kind)
                os.makedirs(dst, exist_ok=True)
                p = os.path.join(src, name)
                (shutil.copytree if os.path.isdir(p) else shutil.copy)(p, os.path.join(dst, name))
                n += 1
        # the C library of the chapter's tests; crescc test builds it
        native = os.path.join(ROOT, "conformance", ch, "native")
        dst = os.path.join(td, "conformance", ch, "native")
        if os.path.isdir(native) and not os.path.isdir(dst):
            shutil.copytree(native, dst, ignore=shutil.ignore_patterns("build"))
    return td, n


def check(f, d):
    """do the tests of the fix fail with the fault put back?"""
    s = f.get("shows", "output")
    td, n = test_dir(f, d)
    if n == 0:
        return None, "no tests (shown by a program of its own)"
    env = dict(os.environ, CRES_HOME=home(f, d), CRES_BUILD_CACHE=os.path.join(d, "checkcache"))
    shutil.rmtree(env["CRES_BUILD_CACHE"], ignore_errors=True)
    if s in ("asan", "lsan"):
        env["CRES_SANITIZE"] = "address"
    elif s == "tsan":
        env["CRES_SANITIZE"] = "thread"
    mode = ["--interp"] if f["runtime"] == "cresi" else []
    code, out, _ = run([os.path.join(d, "crescc" + EXE), "test"] + mode + [td], env, 900)
    if code == -9:
        return True, "the tests of the fix hang (time limit of 900 s)"
    m = re.search(r"^\s*total\s+(\d+)\s+(\d+)\s+(\d+)", out, re.M)
    if not m:
        return None, out[-300:]
    failed = int(m.group(2))
    msg = f"{failed} of {int(m.group(1)) + failed} tests of the fix fail"
    if failed > 0:
        # only the fault may make them fail, not a missing file or program
        code, out, _ = run([os.path.join(HERE, "build", "crescc" + EXE), "test"] + mode + [td], dict(env, CRES_HOME=ROOT), 900)
        if code != 0:
            return False, f"{msg}, but not all pass without the fault either: {out[-300:]}"
    elif f["runtime"] in ("cresi", "both"):
        # crescc test --interp checks every access, and cresi takes its short ways (M67) only without that:
        # once more as a plain run against cresc
        def plain(where):
            exe = os.path.join(where, "crescc" + EXE)
            return run([sys.executable, "-X", "utf8", os.path.join(HERE, "compare_c.py"), "--interp", "--exe", exe] + f["tests"], env, 900)[0]
        if plain(d) == 1:
            if plain(os.path.join(HERE, "build")) != 0:
                return False, f"{msg}; a plain run deviates, but without the fault as well"
            return True, f"{msg}, but a plain run deviates (compare_c.py --interp)"
    return failed > 0, msg


def steps(f, d):
    """does the comparison with the steps (CRES_STEPS) show the fault in the tests of its fix?"""
    td, n = test_dir(f, d)
    if n == 0:
        return None, "no tests (shown by a program of its own)"
    env = dict(os.environ, CRES_HOME=home(f, d), CRES_BUILD_CACHE=os.path.join(d, "stepscache"))
    shutil.rmtree(env["CRES_BUILD_CACHE"], ignore_errors=True)
    shown, notes = False, []
    # one after the other, each with a file of its own: a backend that compares does not stand in for one
    # that does not, and the message says which of the two shows the fault
    for backend, runtime, mode in (("crescc", "native", []), ("cresi", "cresi", ["--interp"])):
        if f["runtime"] not in (runtime, "both"):
            continue
        log = os.path.join(d, f"steps_{backend}.txt")
        for x in (log, log + ".compared"):
            if os.path.exists(x):
                os.remove(x)
        code, out, _ = run([os.path.join(d, "crescc" + EXE), "test"] + mode + [td], dict(env, CRES_STEPS=log), 900)
        if backend not in comparison.compared_by(log):
            return False, f"ERROR: {backend} compared nothing: " + out[-300:]
        if os.path.exists(log):
            shown = True
            with open(log, encoding="utf-8", errors="replace") as fh:
                lines = sorted({re.sub(r"^.*?: \[", "[", x.strip()) for x in fh})
            notes.append("; ".join(lines[:3]))
        else:
            notes.append(f"{backend}: " + ("no difference" if code != -9 else "time limit, no difference"))
    return shown, "; ".join(notes)


def tool_cmd(f, d, tool, args):
    rt = f["runtime"]
    exe = os.path.join(d, "crescc" + EXE)
    env = dict(os.environ, CRES_HOME=home(f, d), CRES_BUILD_CACHE=os.path.join(d, "bcache"))
    py = [sys.executable, "-X", "utf8"]
    skips = []
    for t in f["tests"] + SKIP_ALWAYS:
        skips += ["--skip", t]
    jobs = str(args.jobs)
    san = "thread" if f.get("shows") == "tsan" else "address"
    native = rt in ("native", "both")
    interp = rt in ("cresi", "both")
    if tool == "access":
        if not interp:
            return None
        env["CRES_CHECK_ACCESS"] = "1"
        return py + [os.path.join(HERE, "compare_c.py"), "--interp", "--exe", exe, "-j", jobs, "--fr", "50"] + skips, env
    # today's crescc for --same: it compares what crescc writes, and a fault in the C runtime is not in there
    same = [] if args.no_same or home(f, d) != ROOT else ["--same", os.path.join(HERE, "build", "crescc" + EXE)]
    if tool in TABLES:
        impls = ",".join((["native", "release"] if native else []) + (["cresi"] if interp else []))
        if interp:
            # cresi mit Zugriffsprüfung wie in der CI und in mutate_codegen.py: Ein zu früh
            # freigegebenes Objekt zeigt sonst meist noch den richtigen Wert (vml-tuple-literal-shared)
            env["CRES_CHECK_ACCESS"] = "1"
        table = [] if tool == "combos" else ["--" + tool, "--stop"]
        return py + [os.path.join(HERE, "combos.py"), "--crescc", exe, "--impls", impls, "--jobs", jobs] + table + (same if native else []), env
    if tool == "cmp":
        if native:
            return py + [os.path.join(HERE, "compare_c.py"), "--exe", exe, "--sanitize", san, "-j", jobs, "--fr", "50"] + same + skips, env
        return py + [os.path.join(HERE, "compare_c.py"), "--interp", "--exe", exe, "-j", jobs, "--fr", "50"] + skips, env
    if tool in PROFILES:
        if tool == "forms" and san == "thread":
            return None  # its programs start no threads
        seeds, every = args.seeds, "1"
        if not same:
            # every program is built: fewer of them
            every = {"fuzz": "5", "alias": "1", "forms": "1", "threads": "2", "ffi": "1"}[tool]
            if tool != "fuzz" and native:
                seeds = max(1, seeds // (2 if tool == "threads" else 4))
        extra = ["--native", every, "--sanitize", san] if native else ["--native", "0"]
        if native and same:
            # one variant of each program whose C code changes, by turns: the one that shows the fault
            extra += ["--build", {"output": "native:debug,sanitize:debug,native:debug,native:release", "build": "native:debug",
                                  "msvc-release": "native:release"}.get(f.get("shows"), "sanitize:debug,sanitize:debug,sanitize:release")]
        if tool != "fuzz":
            extra += ["--profile", tool]
        for t in f["tests"]:
            extra += ["--skip-splice", t]
        return py + [os.path.join(HERE, "fuzz_lang.py"), "--exe", exe, "--seeds", str(seeds), "--first", str(args.first), "-j", jobs,
                     "--no-reduce", "--stop", "--max-time", str(args.max_time), "--keep", os.path.join(d, "keep_" + tool)] \
            + extra + same + (["--no-cresc"] if args.no_cresc else []), env
    raise SystemExit("unknown tool " + tool)


def today_deviates(cmd, env, out, limit):
    """the seeds of a finding of fuzz_lang.py with today's crescc: (seeds that deviate there as well or None if
    one does not, tool error, output). Such a finding says nothing about the fault that was put back"""
    seeds = list(dict.fromkeys(re.findall(r"^seed (\d+): ", out, re.M)))[:4]
    log = ""
    for seed in seeds:
        c = list(cmd)
        for opt, value in (("--exe", os.path.join(HERE, "build", "crescc" + EXE)), ("--first", seed), ("--seeds", "1"),
                           ("--keep", c[c.index("--keep") + 1] + "_today")):
            c[c.index(opt) + 1] = value
        c.remove("--stop")
        if "--same" in c:
            del c[c.index("--same"):c.index("--same") + 2]
        code, text, _ = run(c, dict(env, CRES_HOME=ROOT), limit)
        log += f"\n\nseed {seed} with today's crescc:\n{text}"
        hit, crashed = judge(code, text)
        if crashed or code == -9:
            return None, True, log
        if not hit:
            return None, False, log
    return seeds, False, log


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--steps", action="store_true", help="M66: does the comparison with the steps show the fault?")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--tools", default=",".join(TOOLS))
    ap.add_argument("--seeds", type=int, default=1000)
    ap.add_argument("--first", type=int, default=0, help="first seed of fuzz_lang.py")
    ap.add_argument("--part", help="K/N: every N-th fault from K")
    ap.add_argument("--one", type=int, help="only the K-th fault that this platform shows, modulo their number")
    ap.add_argument("--max-time", type=int, default=1200)
    ap.add_argument("--jobs", type=int, default=min(16, os.cpu_count() or 4))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--budget", type=int, default=0, help="seconds for the whole run; later faults are not reached")
    ap.add_argument("--fault-limit", type=int, default=0, help="seconds for the tools of one fault; then it counts as not found")
    ap.add_argument("--parallel", type=int, default=1, help="faults whose tools run at the same time")
    ap.add_argument("--builds", type=int, default=1, help="faults that are built at the same time")
    ap.add_argument("--rebuild", action="store_true", help="build every fault again")
    ap.add_argument("--no-same", action="store_true", help="tools build every program, also those whose C code the fault does not change")
    ap.add_argument("--with-exempt", action="store_true", help="ask the tools for the exempt entries as well")
    ap.add_argument("--resume", action="store_true", help="keep the faults already decided in --report")
    ap.add_argument("--no-cresc", action="store_true",
                    help="M60: the fuzz tools without cresc (native against cresi only), where cresc cannot be built")
    ap.add_argument("--report")
    args = ap.parse_args()
    faults = catalogue(args.only)
    if args.part:
        k, n = (int(x) for x in args.part.split("/"))
        faults = [f for i, f in enumerate(faults) if i % n == k]
    if args.one is not None:
        counted = [f for f in faults if f.get("shows") != "none" and not unsupported(f)]
        faults = [counted[args.one % len(counted)]] if counted else []
    if args.list:
        for f in faults:
            tool = "exempt" if f.get("exempt") else f.get("tool", "-")
            print(f"{f['id']:36} {f['runtime']:7} {f['fix']:8} {f.get('shows', ''):13} {tool:9} {f.get('found', '')}")
        counted = [f for f in faults if f.get("shows") != "none"]
        print(f"{len(faults)} faults, {len(counted)} counted, {sum(1 for f in counted if f.get('exempt'))} of them exempt from --run")
        return 0
    if not (args.check or args.run or args.steps):
        ap.print_help()
        return 2
    for f in faults:
        if f.get("exempt") and f.get("tool"):
            print(f"faults.py: {f['id']} names a tool and is exempt", file=sys.stderr)
            return 2
    if args.run:
        missing = prerequisites(args.tools.split(",") + [f["tool"] for f in faults if f.get("tool")], args.no_cresc)
        if missing:
            print("faults.py: missing " + ", ".join(missing), file=sys.stderr)
            return 2
    os.makedirs(WORK, exist_ok=True)
    os.environ.setdefault("CRES_SAME_CACHE", os.path.join(WORK, "samecode-cache"))
    results = {}
    if args.resume and args.report and os.path.exists(args.report):
        old = json.load(open(args.report, encoding="utf-8"))
        results = {k: v for k, v in old.items() if v.get("status") not in (None, "not reached", "running", "tool error")}
    lock = threading.Lock()
    sources = sources_digest()
    copies = queue.Queue()
    for k in range(max(1, args.builds)):
        copies.put(k)
    ready = {}

    def save():
        if args.report:
            with lock:
                while True:
                    try:
                        text = json.dumps(results, indent=1, ensure_ascii=False)
                        break
                    except RuntimeError:    # ein anderer Fehler trägt gerade ein Ergebnis ein
                        time.sleep(0.01)
                with open(args.report + ".tmp", "w", encoding="utf-8") as fh:
                    fh.write(text)
                os.replace(args.report + ".tmp", args.report)

    def made(f):
        """(directory of the build or None, seconds, log, why the edit does not apply); at most
        --builds at the same time. A build of the same sources and the same entry is used again"""
        stamp = hashlib.sha256((sources + repr((f["runtime"], f["edits"]))).encode("utf-8")).hexdigest()
        d = os.path.join(WORK, "out", f["id"])
        mark = os.path.join(d, "stamp")
        if not args.rebuild and os.path.isfile(mark) and open(mark).read() == stamp and os.path.isdir(home(f, d)):
            return d, 0.0, "", ""
        k = copies.get()
        try:
            if k not in ready:
                ready[k] = fresh_copy(k)
            if os.path.exists(mark):
                os.remove(mark)
            saved, err = apply(f, ready[k])
            if saved is None:
                return None, 0.0, "", err
            try:
                d, secs, log = build(f, ready[k])
            finally:
                restore(saved)
            if d is not None:
                with open(mark, "w") as fh:
                    fh.write(stamp)
            return d, secs, log, ""
        finally:
            copies.put(k)

    def tools_of(f, d, r):
        """the tools one after the other, the one the entry names, then the cheapest first"""
        fid = f["id"]
        r["tools"] = {}
        found = None
        new = False  # a finding that today's crescc shows as well
        began = time.time()
        names = [t for t in args.tools.split(",") if t != f.get("tool")]
        for tool in ([f["tool"]] if f.get("tool") else []) + names:
            c = tool_cmd(f, d, tool, args)
            if c is None:
                continue
            cmd, env = c
            limit = 2 * args.max_time + 1200
            if args.fault_limit:
                left = args.fault_limit - (time.time() - began)
                if left <= 0:
                    r["fault_limit"] = True
                    print(f"{fid}: time limit of the fault ({args.fault_limit} s) used up before {tool}", flush=True)
                    break
                limit = min(limit, left)
            code, out, secs = run(cmd, env, limit)
            hit, crashed = judge(code, out)
            too = None
            if hit and tool in PROFILES:
                too, crashed, log = today_deviates(cmd, env, out, 1200)
                out += log
                if too:
                    crashed = new = True
                    print(f"{fid}: {tool}: today's crescc deviates as well (seeds {', '.join(too)}): a new fault or one of the "
                          f"tool, not this one", flush=True)
                hit = not crashed
            r["tools"][tool] = {"finding": hit, "seconds": round(secs), "exit": code, "timeout": code == -9,
                                "tool_error": crashed, "tail": "\n".join(out.strip().splitlines()[-6:])}
            with open(os.path.join(d, f"{tool}.log"), "w", encoding="utf-8") as fh:
                fh.write(" ".join(cmd) + "\n\n" + out)
            what = "FOUND" if hit else ("time limit, no finding" if code == -9 else ("TOOL ERROR" if crashed else "no finding"))
            print(f"{fid}: {tool} {what} in {secs:.0f} s", flush=True)
            if hit and found is None:
                found = tool
                if not args.all:
                    break
        r["by"] = found
        failed = [t for t, v in r["tools"].items() if v["tool_error"]]
        if new:
            return "tool error"  # also if another tool found the entry: a new fault has to show
        return "found" if found else ("tool error" if failed else "not found")

    def one(f, r):
        """builds one fault and asks its tests (--check, exempt entries) or the tools; the status"""
        fid = f["id"]
        d, secs, log, err = made(f)
        r["build_s"] = round(secs, 1)
        if err:
            r["why"] = err
            print(f"{fid}: {err}", flush=True)
            return "does not apply"
        if d is None:
            # the generated C code of crescc itself is invalid; a build that ended otherwise (stopped,
            # no space left) shows nothing
            if f.get("shows") == "build" and re.search(r"\berror(:| C\d+| LNK\d+)", log):
                r["by"] = "build"
                print(f"{fid}: found (build)", flush=True)
                return "found"
            r["why"] = log[-600:]
            if not re.search(r"\berror\b", log):
                print(f"{fid}: the build ended without a result", flush=True)
                return "tool error"
            print(f"{fid}: does not build", flush=True)
            return "does not build"
        if args.steps:
            ok, msg = steps(f, d)
            r["why"] = msg
            status = "shown" if ok else ("no tests" if ok is None else "tool error" if msg.startswith("ERROR") else "not shown")
            print(f"{fid}: {status} ({msg})", flush=True)
            return status
        if args.check or f.get("exempt"):
            ok, msg = check(f, d)
            status = "back" if ok else ("no tests" if ok is None else "not back")
            r["why"] = msg
            if args.check:
                print(f"{fid}: {status} ({msg})", flush=True)
                return status
            r["exempt"] = f["exempt"]
            if not ok:
                print(f"{fid}: exempt, but its tests do not find it either: {status} ({msg})", flush=True)
                return "not back"
            print(f"{fid}: only its tests find it ({msg}; exempt: {f['exempt']})", flush=True)
            if not args.with_exempt:
                return "tests only"
            status = tools_of(f, d, r)
            if status == "found":
                print(f"{fid}: {r['by']} finds it: name the tool in the entry instead of the exemption", flush=True)
                return "not exempt"
            return "tests only" if status == "not found" else status
        return tools_of(f, d, r)

    def work(f, r):
        try:
            r["status"] = one(f, r)
        except Exception as e:  # noqa: BLE001
            r["status"] = "tool error"
            r["why"] = repr(e)
            print(f"{f['id']}: tool error ({e!r})", flush=True)
        save()

    pool = concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.parallel))
    pending = []
    start = time.time()

    def start_one(f, r):
        if args.budget and time.time() - start > args.budget:
            r["status"] = "not reached"
            print(f"{f['id']}: not reached (budget of {args.budget} s used up)", flush=True)
            return
        r["status"] = "running"
        work(f, r)

    for f in faults:
        fid = f["id"]
        if fid in results:
            print(f"{fid}: {results[fid]['status']} (from {args.report})", flush=True)
            continue
        r = results[fid] = {"runtime": f["runtime"], "shows": f.get("shows"), "fix": f["fix"], "found_then": f.get("found")}
        why = unsupported(f)
        if f.get("shows") == "none":
            r["status"] = "not counted"
            r["why"] = f.get("note", "")
            print(f"{fid}: not counted ({r['why']})", flush=True)
        elif why:
            r["status"] = "skipped"
            r["why"] = why
            print(f"{fid}: skipped ({why})", flush=True)
        else:
            pending.append(pool.submit(start_one, f, r))
    for p in pending:
        p.result()
    pool.shutdown()
    save()

    def number(*status):
        return sum(1 for v in results.values() if v.get("status") in status)

    if args.steps:
        print(f"{number('shown')} of {number('shown', 'not shown')} faults shown by the comparison with the steps; "
              f"{number('no tests')} without tests, {number('does not apply', 'does not build', 'tool error')} with an error")
        return 1 if number("does not apply", "does not build", "tool error") else 0
    bad = number("does not apply", "does not build", "not back", "not found", "not exempt", "tool error")
    # ein Werkzeugfehler entscheidet nichts: der Fehler zählt weder als gefunden noch als nicht gefunden
    counted = len(results) - number("not counted", "skipped", "not reached", "tool error", "tests only")
    print(f"{number('found', 'back')} of {counted} counted faults {'found' if args.run else 'back'}; "
          f"{number('tests only')} exempt (found by their tests only), {number('skipped')} skipped, "
          f"{number('not counted')} not counted, {number('not reached')} not reached, {number('tool error')} with a tool error")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
