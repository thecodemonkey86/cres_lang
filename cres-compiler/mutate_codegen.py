#!/usr/bin/env python3
"""Mutants of the code generators (M58): does the test suite notice an error in CGen or VmLower?

Targeted changes to the functions of `CGen.cres` (native code) and `VmLower.cres` (cresi) that
decide what may be left out to be fast: holding a view or a path, counting, locking, what is
kept until the place is determined (R-8.4), the order of releases. One mutant at a time is built in a copy of the sources
(one copy per worker and one build cache for all of them, so a mutant only rebuilds what changed) and
checked in stages; the first stage that differs kills it:

  cgen     1. the runtime tests of chapters 4 to 10 and 12, built natively (debug); the build
              cache stays, so only tests whose C code changed are compiled again
           2. combos.py with the native runtime in debug and release mode
           3. for survivors: the runtime tests of chapters 5, 8, 12 and 13 under
              AddressSanitizer, then 40 seeds of fuzz_lang.py --profile alias (each native under
              AddressSanitizer)
  (M59: placert mutates PlaceRt.cres and checks like vmlower, placert-cgen the same file like cgen)
  steps    M66: mutates Steps.cres, the steps of an expression that front lists; no code follows them,
           so the reference lists or the comparison with the generated code have to show the mutant:
           0. crescc steps for sequences/ against sequences/expected.txt; cresi runs the changed
              compiler, so nothing is built (--quick: only this stage, the rest is left undecided)
           1. the native code of the runtime tests of chapters 4 to 10 and 12 (steps.py)
           2. all inputs of steps.py natively, and the check of the lists (crescc steps --check)
  vmlower  1. the runtime tests of chapters 4 to 10 and 12 in cresi with access checking
              (CRES_CHECK_ACCESS=1)
           2. combos.py with cresi
           3. for survivors: all runtime tests in cresi with access checking, then 100 seeds of
              fuzz_lang.py --profile alias (cresi and cresc only)

A mutant that does not build is stillborn and does not count. Mutation score: killed / (built -
equivalent). Equivalent mutants stand with a reason in cres-compiler/mutants-equivalent.txt
("ID  # reason"), as for mutate_checker.py. A test run without a summary line at the time limit
leaves a mutant inconclusive; a runner that ends without one before it runs again once (an error of
the machine, such as a file still in use), and only a second such end kills the mutant. Failed
tests run once more alone (tests with time limits, such as those of TLS, fail when several workers
run under the sanitizer at the same time); they kill the mutant only if they fail again. combos.py
and fuzz_lang.py kill a mutant only with exit code 1 (a finding); their time limit or an error of
their own (exit code 2) leaves it inconclusive. Inconclusive mutants do not count and run again in
the next run. --trust-listed does not run the listed ones that have no result yet (they count as
equivalent; a STALE check needs a run without it).

Every run copies the sources and the tests afresh (Review M58-002): the copy of cres-compiler of a
worker when it starts, the runtime tests before every test run, into a tree of the worker (tests
of chapter 13 write files next to themselves, which a later run would take for tests). Every stage
must pass with the unchanged sources (baseline): the fast tests and combos.py before the first
mutant, the wide tests and fuzz_lang.py with the kept programs of the baseline when they first kill
a mutant; if the baseline fails a stage, its kills are inconclusive. One worker runs the baseline; the
others start with the build cache it filled.

Two limits for a nightly part, both counted from the start of the tool with its baseline: after
--max-time no further mutant starts, and at --limit every running stage ends and leaves its mutant
inconclusive (a mutant can make a program hang, and one that survives takes all stages). A run that
reaches --limit before it has decided a single mutant ends with exit code 2: it checked nothing.

Operators: those of mutate_checker.py (if-negate, return-flip, bool-flip, relop, logic; in the helper
functions listed as "light" only if-negate and return-flip) and
  drop-call     remove a statement that holds, counts, locks, checks or releases (tempEmit,
                holdStr, holdRefs, checkRefs, checkPlace, placeRefs, capture, cellEnd, condArm,
                storeWhole, release, wbFinish, emit of REL/LOCK/UNLOCK/HOLD/CHECK/PROMOTE/TEMP …)
  level-zero    `return N;` with a level N > 0 becomes `return 0;` (the lowest level of holding)
  release-order REL <-> RELF, and a loop that runs backwards over a list runs forwards

Usage (from the repository root, MSVC environment):
  python -X utf8 cres-compiler/mutate_codegen.py --impl vmlower|cgen|placert|placert-cgen|steps --list
  python -X utf8 cres-compiler/mutate_codegen.py --impl vmlower [--jobs 3] [--only REGEX] [--part K/N]
                                                 [--report FILE] [--max-time SECONDS] [--retry] [--fresh]
                                                 [--redo] [--quick]
Results go to cres-compiler/build/mutants/<impl>.json (resumable: finished mutants are kept).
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
sys.path.insert(0, HERE)
import mutate_checker as mc  # noqa: E402
import steps  # noqa: E402

EXE = ".exe" if os.name == "nt" else ""

TARGETS = {
    "cgen": {
        "file": "cres-compiler/src/compiler/gen/CGen.cres",
        # M59: rangeRoots, pathRefs, runsCode und writesIn stehen in PlaceRt (Ziel placert);
        # hier bleiben die Antworten des nativen Codes (keepRoot, notePathRef, noteRangeRoot)
        "funcs": ["cellEnd", "tempOf", "mutPrimArg", "writeSlot", "checkPlace", "keepRoot", "notePathRef",
                  "noteRangeRoot", "lockRanges", "holdRanges", "placeRefs", "capture", "holdRefs", "checkRefs",
                  "keptVal", "laterArgLevel", "argLevel", "sharedPlace",
                  "condArm", "storeWhole", "holdStr", "strViewLevel", "callsBack",
                  # R-8.2: wann ein Operand vor dem nächsten in eine C-Variable muss
                  "natLevel", "natHold", "nameLent", "targetRebinds",
                  # M63: wo ein geteilter Wert eine Zelle sein kann und als Wert darunter gelesen wird
                  "mayBeCell", "opened",
                  # M65: Schritte zuerst, dann der Ort; was dazwischen festgehalten wird
                  "assignTo", "mayMiss", "freshSlot", "targetSlot", "readTarget", "beginSteps", "prepare(Node",
                  "prepareStep", "keep", "keepStart", "startIsPlace", "captureArm", "forgetRef",
                  # F-34: eine Kette mit ?., in der ein Index oder eine Grenze gerechnet wird
                  "prepareStart", "safePath", "clearLinks"],
        # Hilfsfunktionen: nur die Operatoren der Codeerzeugung, if-negate und return-flip
        "light": ["condArm", "storeWhole", "tempOf", "writeSlot", "targetSlot", "prepareStep"],
    },
    "vmlower": {
        "file": "cres-compiler/interp/src/compiler/interp/VmLower.cres",
        "funcs": ["storeConvert", "keepRoot", "notePathRef", "noteRangeRoot", "hold", "holdAll", "release", "capture",
                  "checkRefs", "callsBack", "keptReg", "addSite", "wbFinish", "condTo",
                  "cellTy", "wantsValue",
                  # welcher Operand ein eigenes Register bekommt (R-8.2)
                  "settled", "argsUpdate",
                  # M65: Schritte zuerst, dann der Ort; was dazwischen festgehalten wird
                  "noteTarget", "container", "computes", "prepare", "keepValue", "keep", "startIsPlace",
                  "beginTarget", "endTarget", "awaitPlace", "placeGive", "readTarget", "forgetRef",
                  # R-8.3: welcher Zweig läuft. Der Vergleich mit dem Ablauf (M66) sieht nur, dass vor ihm
                  # verzweigt wird, nicht wohin; das zeigen allein die Ausgaben der Tests
                  "conditional", "coalesce", "condFast", "boolValue", "negate",
                  # F-34: eine Kette mit ?., in der ein Index oder eine Grenze gerechnet wird
                  "prepareStart", "skipNull", "safePath", "clearLinks"],
        "light": ["storeConvert", "release", "addSite", "wbFinish", "condTo", "placeGive", "awaitPlace"],
    },
    # M59: Wirkungen und Entscheidungen über Orte in front (PlaceRt), für beide Laufzeiten dieselben.
    # placert prüft in cresi (ein Mutant in wenigen Minuten) die Funktionen, die VmLower fragt;
    # placert-cgen prüft nativ alle, auch changeLevel und runLevel, die nur
    # CGen fragt (ein Mutant von ihnen überlebt in cresi immer). Ein Mutant, der in cresi überlebt,
    # ist erst getötet oder gleichwertig, wenn ihn auch der native Lauf beurteilt hat.
    "placert": {
        "file": "cres-compiler/front/src/compiler/sema/PlaceRt.cres",
        "as": "vmlower",
        "funcs": ["updates", "runsCode", "placeStart", "hasRange", "rangeRoots", "pathRefs",
                  "isPathRef", "hasOwnArm", "ownArm", "keepRef", "hasPathRef", "lateCall", "changesVector",
                  "pathStep", "startsPlain", "hasSteps", "plainStep", "isLiteral", "fixedTarget", "forgetRefs",
                  "eachRef", "isArmRoot", "refersIn", "inSafe", "safeHead", "cutsPath"],
    },
    "placert-cgen": {
        "file": "cres-compiler/front/src/compiler/sema/PlaceRt.cres",
        "as": "cgen",
        "funcs": ["changeLevel", "runLevel", "updates", "runsCode",
                  "placeStart", "hasRange", "rangeRoots", "pathRefs", "isPathRef", "hasOwnArm", "ownArm", "keepRef", "hasPathRef",
                  "lateCall", "changesVector", "pathStep", "startsPlain", "hasSteps", "plainStep", "isLiteral",
                  "fixedTarget", "forgetRefs", "eachRef", "isArmRoot", "refersIn", "inSafe", "safeHead", "cutsPath"],
    },
    # M66: der Ablauf je Ausdruck; der Vergleich mit dem erzeugten Code muss den Mutanten zeigen
    "steps": {
        "file": "cres-compiler/front/src/compiler/sema/Steps.cres",
        "as": "steps",
        "funcs": ["gather", "maybeRef", "ownsTy", "borrowsObject", "placedTy", "lentAt", "effectOf", "hits", "readsOf", "freshAt",
                  "lendsAt", "holdsRefs", "waitsFor", "failsAt", "placeFails", "operand", "wants", "holds", "addHolds",
                  "endHolds", "laterIn", "callOp", "builtinMethodOp", "callsBackAt", "argStep", "indexOf", "valueCall",
                  "lendOperand", "builtinOp", "partsOp", "partLevels", "partSteps", "startStep", "textAt", "choiceOp", "commonAt", "binaryOp",
                  "textLevels", "textSteps", "placeTarget", "assignOp", "puts", "startIsTarget", "tupleTargets", "exchangeWith",
                  "refOp", "foreachOp", "switchOp", "bindsBorrow"],
    },
}

LIGHT_SKIP = ("relop", "logic", "bool-flip")
CHAPTERS = ("ch04_types", "ch05_ownership", "ch06_null_safety", "ch07_classes", "ch08_statements", "ch09_exceptions",
            "ch10_lambdas", "ch12_execution")
WIDE = CHAPTERS + ("ch13_standard_library",)
# CGen unter ASan: die Kapitel, in denen Speicher freigegeben, geteilt und gesperrt wird
WIDE_ASAN = ("ch05_ownership", "ch08_statements", "ch12_execution", "ch13_standard_library")

DROP_CALLS = ("tempEmit", "holdStr", "holdRefs", "checkRefs", "checkPlace", "placeRefs", "capture", "cellEnd",
              "condArm", "storeWhole", "release", "wbFinish", "endSteps", "endTarget", "keep", "keepValue", "noteTarget",
              "forgetRefs", "captureArm", "prepareStep", "keepStart")
DROP_EMIT = re.compile(r"Vo::(REL|RELF|LOCK\w*|UNLOCK\w*|HOLD\w*|CHECK\w*|PROMOTE|TEMP|KEEP\w*|DROP\w*)\b"
                       r"|rt_(hold|unlock|lock|drop|promote|temp|check)\w*")


def codegen_line_mutants(line):
    out = mc.line_mutants(line, "cres")
    masked = mc.strip_strings(line)
    code = masked.split("//", 1)[0]
    stmt = code.strip()
    indent = re.match(r"^\s*", line).group(0)
    m = re.match(r"^(?:discard )?(?:f\.)?(\w+)\(.*\);$", stmt)
    if m and m.group(1) in DROP_CALLS:
        out.append(("drop-call", indent + "{ }"))
    elif re.match(r"^(?:discard )?(emit|call|tempEmit)\(.*\);$", stmt) and DROP_EMIT.search(line.split("//", 1)[0]):
        out.append(("drop-call", indent + "{ }"))
    m = re.match(r"^return ([1-9]\d*);$", stmt)
    if m:
        out.append(("level-zero", line.replace(f"return {m.group(1)};", "return 0;")))
    for a, b in (("Vo::REL,", "Vo::RELF,"), ("Vo::RELF,", "Vo::REL,")):
        if a in code:
            out.append(("release-order", line.replace(a, b, 1)))
    m = re.match(r"^(\s*)for \(i64 (\w+) = (.+)\.length - 1; \2 >= 0; \2--\) \{\s*$", line)
    if m:
        out.append(("release-order", f"{m.group(1)}for (i64 {m.group(2)} = 0; {m.group(2)} < {m.group(3)}.length; {m.group(2)}++) {{"))
    return out


def mutants(impl):
    t = TARGETS[impl]
    path = os.path.join(ROOT, t["file"])
    raw = open(path, encoding="utf-8", newline="").read().split("\n")
    lines = [ln[:-1] if ln.endswith("\r") else ln for ln in raw]
    out = []
    for fn in t["funcs"]:
        rng = mc.func_range(lines, fn, "cres")
        if not rng:
            sys.exit(f"{impl}: function {fn} not found in {t['file']}")
        a, b = rng
        name = fn.split("(")[0]
        for i in range(a + 1, b):
            seen = {}
            cr = "\r" if raw[i].endswith("\r") else ""
            for op, new in codegen_line_mutants(lines[i]):
                if fn in t.get("light", ()) and op in LIGHT_SKIP:
                    continue
                k = seen.get(op, 0)
                seen[op] = k + 1
                out.append({"id": f"{impl}:{name}:+{i - a}:{op}:{k}", "line": i, "old": raw[i], "new": new + cr})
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


# --limit: the time (time.time()) at which every running stage ends; None without a limit
DEADLINE = None


def run(cmd, env=None, timeout=1800):
    if DEADLINE is not None:
        timeout = min(timeout, DEADLINE - time.time())
        if timeout <= 0:
            return -1, "TIMEOUT\n"
    code, out = spawn(cmd, env, timeout)
    if code is None:
        return -1, "TIMEOUT\n" + out[-2000:]
    return code, out


def expired():
    return DEADLINE is not None and time.time() >= DEADLINE


def count(out):
    """failed tests and examples; -1 without a summary at the time limit (undecided), -2 if the
    runner itself ended without a summary (the changed code generator crashed: killed)"""
    m = re.search(r"^\s*total\s+(\d+)\s+(\d+)\s+(\d+)", out, re.M)
    if m:
        failed = int(m.group(2)) + int(m.group(3))
    else:
        failed = -1 if out.startswith("TIMEOUT") else -2
    bad = [ln.strip() for ln in out.splitlines() if re.search(r"FAIL", ln)][:3]
    if failed == -2:
        bad = ["runner ended without a summary: " + " | ".join(ln.strip() for ln in out.strip().splitlines()[-2:])]
    return failed, bad


def test_tree(d, chapters):
    """the runtime tests of the chapters as they are now, in d (before every test run: tests that
    were added, changed or removed since, and files a test wrote next to itself, Review M58-002)"""
    if os.path.exists(d):
        shutil.rmtree(d)
    for ch in chapters:
        src = os.path.join(ROOT, "conformance", ch, "runtime")
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(d, "conformance", ch, "runtime"))
    return d


class Worker:
    def __init__(self, impl, base, k):
        # impl: das Ziel (Datei); kind: wie es gebaut und geprüft wird (cgen oder vmlower)
        self.impl, self.k = impl, k
        kind = self.kind = TARGETS[impl].get("as", impl)
        self.dir = os.path.join(base, f"{impl}_{k}")
        self.copy = os.path.join(self.dir, "cres-compiler")
        # die Quellen von heute, auch außerhalb der Datei der Mutanten
        if os.path.exists(self.copy):
            shutil.rmtree(self.copy)
        shutil.copytree(os.path.join(ROOT, "cres-compiler"), self.copy,
                        ignore=shutil.ignore_patterns("build", "__pycache__", "tests_c", "faults"))
        # ein Bau-Cache für alle Worker: Der Schlüssel eines Eintrags ist sein Inhalt, und der Vorlauf
        # eines Workers füllt ihn für alle
        self.caches = os.path.join(base, f"{impl}_cache")
        self.env = dict(os.environ, CRES_HOME=ROOT, CRES_BUILD_CACHE=os.path.join(self.caches, "tests"))
        if kind == "vmlower":
            self.env["CRES_CHECK_ACCESS"] = "1"
        self.crescc = os.path.join(self.dir, "crescc" + EXE)
        self.cresi = os.path.join(self.dir, "cresi" + EXE)
        self.file = os.path.join(self.copy, TARGETS[impl]["file"][len("cres-compiler/"):])
        self.original = open(os.path.join(ROOT, TARGETS[impl]["file"]), encoding="utf-8", newline="").read()
        self.restore()
        # der Partner bleibt der heutige Stand
        head = os.path.join(HERE, "build")
        if kind != "vmlower":
            shutil.copy(os.path.join(head, "cresi" + EXE), self.cresi)
        else:
            shutil.copy(os.path.join(head, "crescc" + EXE), self.crescc)

    def build(self):
        crescc = os.path.join(HERE, "build", "crescc" + EXE)
        out_exe = self.cresi if self.kind == "vmlower" else self.crescc
        if os.path.exists(out_exe):
            os.remove(out_exe)
        env = dict(self.env, CRES_BUILD_CACHE=os.path.join(self.caches, "compiler"))
        src = os.path.join(self.copy, "interp") if self.kind == "vmlower" else self.copy
        code, out = run([crescc, "build", "--release", "-o", out_exe, src], env)
        return code == 0 and os.path.exists(out_exe), out

    def apply(self, m):
        text = self.original.split("\n")
        assert text[m["line"]] == m["old"], m["id"]
        text[m["line"]] = m["new"]
        with open(self.file, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(text))

    def restore(self):
        with open(self.file, "w", encoding="utf-8", newline="") as f:
            f.write(self.original)

    def listed(self):
        """crescc steps for sequences/, run by cresi from the changed sources: ("same" | "stillborn" |
        "differs" | "undecided" at the limit of the run, first differences)"""
        code, out = run([self.cresi, "run", self.copy, "--", "steps", "--all", os.path.join(ROOT, "cresc", "std"),
                         steps.SEQUENCES], self.env, 600)
        if code == -1 and expired():
            return "undecided", []
        if re.search(r"^error \S+:\d+:\d+ \[", out, re.M):
            return "stillborn", []
        if code != 0:
            return "differs", [ln.strip() for ln in out.strip().splitlines()][-2:]
        diff = [ln for ln in steps.compare_list(out) if re.match(r"[-+][^-+]", ln)]
        return ("differs" if diff else "same"), diff[:2]

    def steps(self, args):
        """steps.py with the changed crescc: (exit code, first differences)"""
        code, out = run([sys.executable, "-X", "utf8", os.path.join(HERE, "steps.py"), "--tools", self.dir, "-j", "8"] + args,
                        self.env, 3600)
        return code, [ln.strip() for ln in out.splitlines() if re.search(r"^ +\d+ \[|exit code|Error", ln)][:3]

    def tests(self, chapters, sanitize=False):
        if self.kind == "steps":
            if sanitize:
                return 0, []
            code, bad = self.steps(["native", "--only", "conformance/(" + "|".join(chapters) + ")/"])
            return (code if code >= 0 else -1), bad
        env = dict(self.env)
        for attempt in range(2):
            tree = test_tree(os.path.join(self.dir, "tests_asan" if sanitize else "tests"), chapters)
            if self.kind == "vmlower":
                env["CRES_CHECK_ACCESS"] = "1"
                code, out = run([self.crescc, "test", "--interp", "-j", "8", tree], env)
            else:
                if sanitize:
                    env["CRES_SANITIZE"] = "address"
                    env["CRES_BUILD_CACHE"] = os.path.join(self.caches, "asan")
                code, out = run([self.crescc, "test", "-j", "8", tree], env, 3600)
            failed, bad = count(out)
            # ohne Summe vor der Zeitgrenze: einmal neu (ein Fehler der Maschine wie eine noch
            # benutzte Datei); erst das zweite Mal zählt als Absturz des geänderten Generators
            if failed != -2:
                break
        if failed > 0:
            # die gescheiterten Tests noch einmal allein: Tests mit Zeitgrenzen (TLS, Netz) scheitern,
            # wenn mehrere Worker zugleich unter dem Sanitizer laufen; getötet ist der Mutant nur,
            # wenn sie wieder scheitern
            names = mc.failing(out)
            if names:
                again = mc.tests_again(self.dir, names)
                mode = ["--interp"] if self.kind == "vmlower" else []
                code, out = run([self.crescc, "test"] + mode + ["-j", "2", again], env, 3600)
                f2, b2 = count(out)
                if f2 == 0:
                    print(f"  {self.impl}_{self.k}: {len(names)} failed test(s) pass alone: "
                          + ", ".join("/".join(n) for n in names[:3]), flush=True)
                    return 0, []
                if f2 > 0:
                    return f2, b2
                if f2 == -1 and expired():
                    return -1, []
        return failed, bad

    def combos(self):
        if self.kind == "steps":
            return self.steps(["native", "check"])
        impls = "native,release" if self.kind == "cgen" else "cresi"
        code, out = run([sys.executable, "-X", "utf8", os.path.join(HERE, "combos.py"), "--crescc", self.crescc,
                         "--impls", impls, "--jobs", "8"], self.env)
        tail = [ln for ln in out.strip().splitlines() if ln.strip()][-2:]
        return code, tail

    def fuzz(self):
        if self.kind == "steps":
            return 0, []
        native = ["--native", "1", "--sanitize", "address", "--seeds", "40"] if self.kind == "cgen" \
            else ["--native", "0", "--seeds", "100"]
        code, out = run([sys.executable, "-X", "utf8", os.path.join(HERE, "fuzz_lang.py"), "--profile", "alias",
                         "--exe", self.crescc, "--first", "0", "-j", "8", "--no-reduce",
                         "--keep", os.path.join(self.dir, "fuzz")] + native, self.env, 3600)
        tail = [ln for ln in out.strip().splitlines() if ln.startswith("seed ")][:2]
        return code, tail


class Baseline(Worker):
    """die Programme der unveränderten Quellen, für die Stufen, die erst bei einem Fund gegen die
    Basislinie geprüft werden; je Stufe einmal im Lauf"""
    def __init__(self, impl, base):
        self.impl, self.k = impl, "base"
        self.kind = TARGETS[impl].get("as", impl)
        self.dir = os.path.join(base, f"{impl}_base")
        os.makedirs(self.dir, exist_ok=True)
        self.caches = os.path.join(base, f"{impl}_cache")
        self.env = dict(os.environ, CRES_HOME=ROOT, CRES_BUILD_CACHE=os.path.join(self.caches, "tests"))
        if self.kind == "vmlower":
            self.env["CRES_CHECK_ACCESS"] = "1"
        self.crescc = os.path.join(self.dir, "crescc" + EXE)
        self.cresi = os.path.join(self.dir, "cresi" + EXE)
        self.verdict = {}
        self.lock = threading.Lock()

    def take(self, w):
        shutil.copy(w.crescc, self.crescc)
        shutil.copy(w.cresi, self.cresi)

    def clean(self, stage, run_stage):
        with self.lock:
            if stage not in self.verdict:
                passes = run_stage(self)
                if not passes and expired():
                    return False
                self.verdict[stage] = passes
                print(f"baseline {stage}: {'passes' if self.verdict[stage] else 'FAILS (its findings are inconclusive)'}",
                      flush=True)
            return self.verdict[stage]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--impl", choices=list(TARGETS), required=True)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--part", help="K/N: only every N-th mutant starting at K (for nightly parts)")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--work", default=os.path.join(HERE, "build", "mutants"))
    ap.add_argument("--report")
    ap.add_argument("--fresh", action="store_true", help="forget earlier results")
    ap.add_argument("--retry", action="store_true", help="run the survivors of earlier runs again (after new tests)")
    ap.add_argument("--redo", action="store_true", help="run the chosen mutants (--only, --part) again, whatever their result")
    ap.add_argument("--quick", action="store_true", help="steps: only the reference lists; what they do not show stays inconclusive")
    ap.add_argument("--max-time", type=float, default=0, help="start no further mutant after this many seconds, counted from the start with the baseline")
    ap.add_argument("--limit", type=float, default=0, help="end every running stage after this many seconds, counted like --max-time; its mutant stays inconclusive")
    ap.add_argument("--trust-listed", action="store_true",
                    help="do not run mutants listed with a reason in mutants-equivalent.txt (no STALE check for them)")
    a = ap.parse_args()

    every = mutants(a.impl)
    ms = list(every)
    if a.only:
        ms = [m for m in ms if re.search(a.only, m["id"])]
    if a.part:
        k, n = (int(x) for x in a.part.split("/"))
        ms = [m for i, m in enumerate(ms) if i % n == k]
    if a.list:
        by = {}
        for m in ms:
            key = m["id"].split(":")[1] + " " + m["id"].split(":")[3]
            by[key] = by.get(key, 0) + 1
        for key in sorted(by):
            print(f"{by[key]:4d}  {key}")
        print(f"{len(ms)} mutants of {a.impl}")
        return 0

    os.makedirs(a.work, exist_ok=True)
    result_file = os.path.join(a.work, f"{a.impl}.json")
    results = {} if a.fresh or not os.path.exists(result_file) else json.load(open(result_file, encoding="utf-8"))
    # die Ergebnisse der anderen Mutanten bleiben (--only, --part)
    results = {k: v for k, v in results.items() if any(m["id"] == k and m["new"] == v.get("new") for m in every)}
    # was nicht entschieden ist, läuft immer neu
    results = {k: v for k, v in results.items() if v["status"] != "inconclusive"}
    if a.retry:
        chosen = {m["id"] for m in ms}
        results = {k: v for k, v in results.items() if not (k in chosen and (v["status"] in ("survived", "inconclusive")
                                                                         or v.get("failed") == -1))}
    if a.redo:
        chosen = {m["id"] for m in ms}
        results = {k: v for k, v in results.items() if k not in chosen}
    if a.trust_listed:
        listed = mc.equivalents()
        for m in ms:
            if m["id"] in listed and m["id"] not in results:
                results[m["id"]] = {"status": "survived", "listed": True, "new": m["new"], "old": m["old"].strip(), "secs": 0}
    todo = [m for m in ms if m["id"] not in results]
    fast = CHAPTERS
    wide = WIDE if TARGETS[a.impl].get("as", a.impl) == "vmlower" else WIDE_ASAN
    lock = threading.Lock()
    workers = [Worker(a.impl, a.work, k) for k in range(max(1, a.jobs))]
    print(f"{a.impl}: {len(ms)} mutants, {len(todo)} to run, {len(workers)} workers; baseline …", flush=True)
    started = time.time()
    if a.limit:
        global DEADLINE
        DEADLINE = started + a.limit
    # jede Stufe muss mit den unveränderten Quellen bestehen, sonst tötet sie jeden Mutanten
    # (Review M58-002): die schnellen Tests und combos vorher, die teuren Stufen (breite Tests, fuzz)
    # mit den aufbewahrten Programmen der Basislinie, wenn sie zum ersten Mal einen Mutanten töten.
    # Alle Worker haben dieselben Quellen, deshalb genügt ein Vorlauf
    base = Baseline(a.impl, a.work)
    if todo:
        def ready(w):
            if w.kind == "steps":
                state, diff = w.listed()
                if state != "same":
                    return f"baseline: the reference lists are not as expected: {state} {diff}"
                if a.quick:
                    return ""
            ok, out = w.build()
            if not ok:
                return f"baseline does not build:\n{out[-2000:]}"
            failed, bad = w.tests(fast)
            return f"baseline fails tests: {failed} {bad}" if failed != 0 else ""
        error = ready(workers[0])
        if error:
            print(error, file=sys.stderr)
            return 2
        code, tail = 0, []
        if not a.quick:
            base.take(workers[0])
            code, tail = workers[0].combos()
        if code != 0:
            print(f"baseline: combos ends with {code}: {tail}", file=sys.stderr)
            return 2
        print(f"baseline passes after {time.time() - started:.0f} s", flush=True)

    def one(w, m):
        w.apply(m)
        try:
            if w.kind == "steps":
                state, diff = w.listed()
                if state == "undecided":
                    return {"status": "inconclusive", "by": "limit"}
                if state == "stillborn":
                    return {"status": "stillborn"}
                if state == "differs":
                    return {"status": "killed", "by": "list", "example": diff}
                if a.quick:
                    return {"status": "inconclusive", "by": "list"}
            ok, out = w.build()
            if not ok and expired():
                return {"status": "inconclusive", "by": "limit"}
            if not ok:
                return {"status": "stillborn"}
            failed, bad = w.tests(fast)
            if failed == -1:
                return {"status": "inconclusive", "by": "tests", "example": bad[:2]}
            if failed != 0:
                return {"status": "killed", "by": "tests", "failed": failed, "example": bad[:2]}
            code, tail = w.combos()
            # nur Exit-Code 1 ist eine Abweichung; Zeitgrenze (-1) oder Werkzeugfehler (2) entscheiden
            # nichts (Review M58-005)
            if code == 1:
                return {"status": "killed", "by": "combos", "example": tail}
            if code != 0:
                return {"status": "inconclusive", "by": "combos", "exit": code, "example": tail}
            failed, bad = w.tests(wide, sanitize=True)
            if failed == -1:
                return {"status": "inconclusive", "by": "tests-wide", "example": bad[:2]}
            if failed != 0:
                if not base.clean("tests-wide", lambda b: b.tests(wide, sanitize=True)[0] == 0):
                    return {"status": "inconclusive", "by": "tests-wide", "baseline": "fails", "example": bad[:2]}
                return {"status": "killed", "by": "tests-wide", "failed": failed, "example": bad[:2]}
            code, tail = w.fuzz()
            if code == 1:
                if not base.clean("fuzz", lambda b: b.fuzz()[0] == 0):
                    return {"status": "inconclusive", "by": "fuzz", "baseline": "fails", "example": tail}
                return {"status": "killed", "by": "fuzz", "example": tail}
            if code != 0:
                return {"status": "inconclusive", "by": "fuzz", "exit": code, "example": tail}
            return {"status": "survived"}
        finally:
            w.restore()

    queue = list(todo)
    qlock = threading.Lock()
    # --max-time counts from the start of the tool, with the baseline; every worker takes at least one
    # mutant, unless --limit has passed
    def loop(w):
        first = True
        while True:
            with qlock:
                if not queue or expired() or (a.max_time and not first and time.time() - started > a.max_time):
                    return
                m = queue.pop(0)
            first = False
            t0 = time.time()
            r = one(w, m)
            r.update({"new": m["new"], "old": m["old"].strip(), "secs": round(time.time() - t0, 1)})
            with lock:
                results[m["id"]] = r
                with open(result_file, "w", encoding="utf-8") as f:
                    json.dump(results, f, indent=1, ensure_ascii=False)
                print(f"[{sum(1 for x in ms if x['id'] in results)}/{len(ms)}] {m['id']}: {r['status']}" + (f" ({r.get('by')})" if r.get("by") else "")
                      + f" {r['secs']} s", flush=True)

    with concurrent.futures.ThreadPoolExecutor(len(workers)) as ex:
        list(ex.map(loop, workers))
    for w in workers:
        w.restore()

    eq = mc.equivalents()
    mine = {m["id"]: results[m["id"]] for m in ms if m["id"] in results}
    built = {k: v for k, v in mine.items() if v["status"] != "stillborn"}
    # ohne Summenzeile (Zeitgrenze, Absturz des Testlaufs) ist nichts entschieden; --retry läuft sie neu
    unsure = [k for k, v in built.items() if v["status"] == "inconclusive" or v.get("failed") == -1]
    built = {k: v for k, v in built.items() if k not in unsure}
    killed = [k for k, v in built.items() if v["status"] == "killed"]
    survived = [k for k, v in built.items() if v["status"] == "survived" and k not in eq]
    equiv = [k for k, v in built.items() if v["status"] == "survived" and k in eq]
    stale_eq = [k for k in eq if k.startswith(a.impl + ":") and k in built and built[k]["status"] == "killed"]
    by = {}
    for k in killed:
        by[built[k]["by"]] = by.get(built[k]["by"], 0) + 1
    denom = len(built) - len(equiv)
    score = 100.0 * len(killed) / denom if denom else 100.0
    unrun = sum(1 for k in equiv if built[k].get("listed"))
    stillborn = sum(1 for v in mine.values() if v["status"] == "stillborn")
    lines = [f"{a.impl}: {len(mine)} mutants, {stillborn} stillborn, {len(killed)} killed "
             f"({', '.join(f'{k} {n}' for k, n in sorted(by.items()))}), {len(equiv)} equivalent"
             + (f" ({unrun} of them not run, --trust-listed)" if unrun else "")
             + f", {len(survived)} survived: mutation score {score:.1f} %"
             + (f"; {len(unsure)} inconclusive (time limit or an error of a tool; run --retry)" if unsure else "")]
    if len(mine) < len(ms):
        lines.append(f"  {len(ms) - len(mine)} of {len(ms)} chosen mutants did not run (--max-time, --limit)")
    for k in sorted(unsure):
        lines.append(f"  INCONCLUSIVE {k}")
    for k in sorted(survived):
        lines.append(f"  SURVIVED {k}\n      {mine[k]['old']}\n   -> {mine[k]['new'].strip()}")
    for k in stale_eq:
        lines.append(f"  STALE equivalent entry (killed): {k}")
    # wie mutate_checker.py: ein Eintrag ohne Mutant (Zeilen in der Funktion verschoben) entschuldigt nichts
    known = {m["id"] for m in every}
    orphans = sorted(k for k in eq if k.startswith(a.impl + ":") and k not in known)
    for k in orphans:
        lines.append(f"  ORPHAN equivalent entry (no such mutant, the lines have moved): {k}")
    print("\n".join(lines))
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    if survived or orphans:
        return 1
    if expired() and todo and not any(m["id"] in built or mine.get(m["id"], {}).get("status") == "stillborn" for m in todo):
        print(f"{a.impl}: the limit of {a.limit:.0f} s ended the run before a mutant was decided", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
