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
    tool: locks                             optional: the tool that finds it; --run asks it first
    cause: one sentence
    note: optional

    --- PATH (from the repository root)
    <<<<
    old text (exactly once in the file)
    ====
    new text
    >>>>

`shows` says what makes the fault visible on its own tests: wrong output, a report of a
sanitizer, a release build with MSVC, invalid C (build), or nothing (`none`: the fault can no
longer be put back, the entry stays as a record and does not count).

    python -X utf8 cres-compiler/faults.py --list
    python -X utf8 cres-compiler/faults.py --check [--only REGEX]
        put each fault back, build, and run the tests of its fix: they must fail (otherwise the
        entry does not count, because the fault is not really back)
    python -X utf8 cres-compiler/faults.py --run [--only REGEX] [--part K/N] [--one K] [--tools LIST] [--seeds N]
                                           [--first S] [--all] [--report FILE] [--max-time SECONDS]
                                           [--budget SECONDS] [--fault-limit SECONDS] [--parallel N]
                                           [--resume] [--no-cresc]
        put each fault back and ask the tools without the tests of its fix, first the one its entry
        names (tool:), then the others, cheapest first; the first tool that finds it ends the run
        for this fault (--all: every tool)

Tools (--tools, default combos,access,alias,cmp,fuzz,locks,operands,aborts; in the order of their cost per
finding: the alias profile found most faults of CGen in less time than compare_c.py under the
sanitizer):
  combos   combos.py with the runtimes the fault changes (cresi with its access checking)
  access   cresi faults: compare_c.py --interp with the access checking of cresi (CRES_CHECK_ACCESS=1)
  alias    fuzz_lang.py --profile alias, N/4 seeds, natively every seed under the sanitizer
  cmp      compare_c.py over all runtime tests and 50 FCres programs; native under the sanitizer
  fuzz     fuzz_lang.py, N seeds (default 400), natively every fifth under the sanitizer
  locks    combos.py --locks, the table of runtime locks of operands, arguments and loop sources;
           the faults it finds name it
  operands combos.py --operands, the table of operands whose place a later operand changes; the
           faults it finds name it
  aborts   combos.py --aborts, the table of finished values when a later part throws; the faults it
           finds name it
  threads  M60: fuzz_lang.py --profile threads, N/2 seeds, natively every second under the
           sanitizer (ThreadSanitizer for a fault that shows: tsan)
  ffi      M60: fuzz_lang.py --profile ffi, N/4 seeds, natively every seed under the sanitizer
The profiles threads and ffi are not in the default list; name them with --tools (the nightly run
does).
Only exit code 1 of a tool is a finding (the tools end with 0 without one and with 2 on an error of
their own). A tool stopped at its time limit (2 * --max-time + 1200 s, at most what --fault-limit
leaves for the fault) has no finding; any other exit code or a Python traceback is a tool error. A
fault that no tool found and where a tool failed is reported as `tool error`, not as `not found`;
--resume runs it again. Before the run faults.py checks that the programs the tools need exist.
The sanitizer is AddressSanitizer (with LeakSanitizer outside Windows), ThreadSanitizer for a
fault that shows: tsan. --part K/N takes every N-th fault from K, --one K the K-th fault, counted
on from the first after the last (one per nightly part, however long the catalogue is); --budget
ends a run after so many seconds, the faults left are reported as `not reached`. --parallel N
runs the tools of N faults at the same time (the builds stay one at a time); the report is written
after every fault, and --resume keeps the faults it already decides.

Needs build/crescc and build/cresi of today's state, cresc/target/debug/cresc (not for cmp on a
native fault: it compares native code with cresi), and under Windows the MSVC environment. Faults that only a sanitizer missing on this platform shows (TSan and LSan
under Windows) are reported as `skipped`. Work files go to cres-compiler/build/faults/.
Exit code 0 if every counted fault was found (--run) or is really back (--check).
"""

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WIN = os.name == "nt"
EXE = ".exe" if WIN else ""
FAULTS = os.path.join(HERE, "faults")
WORK = os.path.join(HERE, "build", "faults")
COPY = os.path.join(WORK, "src", "cres-compiler")
TOOLS = ["combos", "access", "alias", "cmp", "fuzz", "locks", "operands", "aborts"]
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
            m = re.match(r"(.*?)\n<<<<\n(.*?)\n====\n(.*?)\n?>>>>", block, re.S)
            if not m:
                raise SystemExit(f"{path}: cannot read edit block")
            f["edits"].append((m.group(1).strip(), m.group(2), m.group(3)))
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


def fresh_copy():
    """a fresh copy of cres-compiler without build output; edits go there (a run that was stopped
    may have left a fault in the old copy)"""
    if os.path.isdir(COPY):
        shutil.rmtree(COPY)
    shutil.copytree(HERE, COPY, ignore=shutil.ignore_patterns("build", "__pycache__", "tests_c", "faults"))


def target_path(path):
    rel = path.replace("\\", "/")
    assert rel.startswith("cres-compiler/"), path
    return os.path.join(COPY, rel[len("cres-compiler/"):])


def apply(f):
    saved = {}
    for path, old, new in f["edits"]:
        p = target_path(path)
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


def build(f, args):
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
    if rt in ("native", "both"):
        code, out, _ = run([crescc, "build", "--release", "-o", os.path.join(d, "crescc" + EXE), COPY], env, 1800)
        log += out
        if code != 0:
            return None, time.time() - t, log
    else:
        shutil.copy(crescc, os.path.join(d, "crescc" + EXE))
    if rt in ("cresi", "both"):
        code, out, _ = run([crescc, "build", "--release", "-o", os.path.join(d, "cresi" + EXE), os.path.join(COPY, "interp")], env, 1800)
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
    if set(tools) & ({"combos", "locks", "operands", "aborts", "access"} if no_cresc else {"combos", "locks", "operands", "aborts", "access", "fuzz", "alias", "threads", "ffi"}):
        need.append(os.path.join(ROOT, "cresc", "target", "debug", "cresc" + EXE))
    return [p for p in need if not os.path.isfile(p)]


def unsupported(f):
    s = f.get("shows", "output")
    if WIN and s in ("lsan", "tsan"):
        return f"{s} is not available under Windows"
    if not WIN and s == "msvc-release":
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
    return td, n


def check(f, d):
    """do the tests of the fix fail with the fault put back?"""
    s = f.get("shows", "output")
    td, n = test_dir(f, d)
    if n == 0:
        return None, "no tests (shown by a program of its own)"
    env = dict(os.environ, CRES_HOME=ROOT, CRES_BUILD_CACHE=os.path.join(d, "checkcache"))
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
    return failed > 0, f"{failed} of {int(m.group(1)) + failed} tests of the fix fail"


def tool_cmd(f, d, tool, args):
    rt = f["runtime"]
    exe = os.path.join(d, "crescc" + EXE)
    env = dict(os.environ, CRES_HOME=ROOT, CRES_BUILD_CACHE=os.path.join(d, "bcache"))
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
    if tool in ("combos", "locks", "operands", "aborts"):
        impls = ",".join((["native", "release"] if native else []) + (["cresi"] if interp else []))
        if interp:
            # cresi mit Zugriffsprüfung wie in der CI und in mutate_codegen.py: Ein zu früh
            # freigegebenes Objekt zeigt sonst meist noch den richtigen Wert (vml-tuple-literal-shared)
            env["CRES_CHECK_ACCESS"] = "1"
        table = [] if tool == "combos" else ["--" + tool]
        return py + [os.path.join(HERE, "combos.py"), "--crescc", exe, "--impls", impls, "--jobs", jobs] + table, env
    if tool == "cmp":
        if native:
            return py + [os.path.join(HERE, "compare_c.py"), "--exe", exe, "--sanitize", san, "-j", jobs, "--fr", "50"] + skips, env
        return py + [os.path.join(HERE, "compare_c.py"), "--interp", "--exe", exe, "-j", jobs, "--fr", "50"] + skips, env
    if tool in ("fuzz", "alias", "threads", "ffi"):
        every = {"fuzz": "5", "alias": "1", "threads": "2", "ffi": "1"}[tool]
        extra = ["--native", every, "--sanitize", san] if native else ["--native", "0"]
        seeds = args.seeds
        if tool != "fuzz":
            extra += ["--profile", tool]
            if native or tool == "ffi":
                seeds = max(1, seeds // (2 if tool == "threads" else 4))
        return py + [os.path.join(HERE, "fuzz_lang.py"), "--exe", exe, "--seeds", str(seeds), "--first", str(args.first), "-j", jobs,
                     "--no-reduce", "--max-time", str(args.max_time), "--keep", os.path.join(d, "keep_" + tool)] + extra + (["--no-cresc"] if args.no_cresc else []), env
    raise SystemExit("unknown tool " + tool)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--tools", default=",".join(TOOLS))
    ap.add_argument("--seeds", type=int, default=400)
    ap.add_argument("--first", type=int, default=0, help="first seed of fuzz_lang.py")
    ap.add_argument("--part", help="K/N: every N-th fault from K")
    ap.add_argument("--one", type=int, help="only the K-th fault that counts, modulo their number")
    ap.add_argument("--max-time", type=int, default=1200)
    ap.add_argument("--jobs", type=int, default=min(16, os.cpu_count() or 4))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--budget", type=int, default=0, help="seconds for the whole run; later faults are not reached")
    ap.add_argument("--fault-limit", type=int, default=0, help="seconds for the tools of one fault; then it counts as not found")
    ap.add_argument("--parallel", type=int, default=1, help="faults whose tools run at the same time (builds stay one at a time)")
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
        counted = [f for f in faults if f.get("shows") != "none"]
        faults = [counted[args.one % len(counted)]] if counted else []
    if args.list:
        for f in faults:
            print(f"{f['id']:36} {f['runtime']:7} {f['fix']:8} {f.get('shows', ''):13} {f.get('found', '')}")
        print(f"{len(faults)} faults, {sum(1 for f in faults if f.get('shows') != 'none')} counted")
        return 0
    if not (args.check or args.run):
        ap.print_help()
        return 2
    if args.run:
        missing = prerequisites(args.tools.split(","), args.no_cresc)
        if missing:
            print("faults.py: missing " + ", ".join(missing), file=sys.stderr)
            return 2
    fresh_copy()
    os.makedirs(WORK, exist_ok=True)
    results = {}
    if args.resume and args.report and os.path.exists(args.report):
        old = json.load(open(args.report, encoding="utf-8"))
        results = {k: v for k, v in old.items() if v.get("status") not in (None, "not reached", "running", "tool error")}
    lock = threading.Lock()

    def save():
        if args.report:
            with lock:
                text = json.dumps(results, indent=1, ensure_ascii=False)
                with open(args.report + ".tmp", "w", encoding="utf-8") as fh:
                    fh.write(text)
                os.replace(args.report + ".tmp", args.report)

    def tools_of(f, d, r):
        """the tools one after the other, the one the entry names, then the cheapest first; in its
        own thread"""
        fid = f["id"]
        r["tools"] = {}
        found = None
        began = time.time()
        for tool in sorted(args.tools.split(","), key=lambda t: t != f.get("tool")):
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
        r["status"] = "found" if found else ("tool error" if failed else "not found")
        save()

    pool = concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.parallel))
    pending = []
    bad = 0
    start = time.time()
    for f in faults:
        fid = f["id"]
        if fid in results:
            print(f"{fid}: {results[fid]['status']} (from {args.report})", flush=True)
            continue
        r = results[fid] = {"runtime": f["runtime"], "shows": f.get("shows"), "fix": f["fix"], "found_then": f.get("found")}
        if args.budget and time.time() - start > args.budget:
            r["status"] = "not reached"
            print(f"{fid}: not reached (budget of {args.budget} s used up)", flush=True)
            continue
        if f.get("shows") == "none":
            r["status"] = "not counted"
            r["why"] = f.get("note", "")
            print(f"{fid}: not counted ({r['why']})", flush=True)
            continue
        why = unsupported(f)
        if why:
            r["status"] = "skipped"
            r["why"] = why
            print(f"{fid}: skipped ({why})", flush=True)
            continue
        saved, err = apply(f)
        if saved is None:
            r["status"] = "does not apply"
            r["why"] = err
            bad += 1
            print(f"{fid}: {err}", flush=True)
            continue
        try:
            d, secs, log = build(f, args)
        finally:
            restore(saved)
        r["build_s"] = round(secs, 1)
        if d is None:
            if f.get("shows") == "build":
                r["status"] = "found"
                r["by"] = "build"
            else:
                r["status"] = "does not build"
                r["why"] = log[-600:]
                bad += 1
            print(f"{fid}: {r['status']}", flush=True)
            continue
        if args.check:
            ok, msg = check(f, d)
            r["status"] = "back" if ok else ("no tests" if ok is None else "not back")
            r["why"] = msg
            if ok is False:
                bad += 1
            print(f"{fid}: {r['status']} ({msg})", flush=True)
            save()
            continue
        r["status"] = "running"
        # die Werkzeuge warten auf einen Platz; der nächste Bau beginnt erst, wenn einer frei ist
        while sum(1 for p in pending if not p.done()) >= max(1, args.parallel):
            time.sleep(2)
        pending.append(pool.submit(tools_of, f, d, r))
    for p in pending:
        p.result()
    pool.shutdown()
    save()
    bad = sum(1 for v in results.values() if v.get("status") in ("does not apply", "does not build", "not back", "not found",
                                                                 "tool error"))
    # ein Werkzeugfehler entscheidet nichts: der Fehler zählt weder als gefunden noch als nicht gefunden
    counted = [k for k, v in results.items() if v.get("status") not in ("not counted", "skipped", "not reached", "tool error")]
    good = [k for k in counted if results[k].get("status") in ("found", "back")]
    print(f"{len(good)} of {len(counted)} counted faults {'found' if args.run else 'back'}; "
          f"{sum(1 for v in results.values() if v.get('status') == 'skipped')} skipped, "
          f"{sum(1 for v in results.values() if v.get('status') == 'not counted')} not counted, "
          f"{sum(1 for v in results.values() if v.get('status') == 'not reached')} not reached, "
          f"{sum(1 for v in results.values() if v.get('status') == 'tool error')} with a tool error")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
