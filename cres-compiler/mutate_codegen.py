#!/usr/bin/env python3
"""Mutants of the code generators (M58): does the test suite notice an error in CGen or VmLower?

Targeted changes to the functions of `CGen.cres` (native code) and `VmLower.cres` (cresi) that
decide what may be left out to be fast: holding a view or a path, counting, locking, what is
kept until the place is determined (R-8.4), the order of releases. Every mutant goes through
stages; the first one that differs kills it:

  cgen     1. the runtime tests of chapters 4 to 10 and 12, built natively (debug and release)
           2. combos.py with the native runtime in debug and release mode
           3. for survivors: the runtime tests of chapters 5, 8, 12 and 13 under
              AddressSanitizer, then 40 seeds of fuzz_lang.py --profile alias (each native under
              AddressSanitizer)
  (M59: placert mutates PlaceRt.cres and checks like vmlower, placert-cgen the same file like cgen)
  vmlower  1. the runtime tests of chapters 4 to 10 and 12 in cresi with access checking
              (CRES_CHECK_ACCESS=1)
           2. combos.py with cresi
           3. for survivors: all runtime tests in cresi with access checking, then 100 seeds of
              fuzz_lang.py --profile alias (cresi and cresc only)
  steps    M66: mutates Steps.cres, the steps of an expression that front lists; no code follows them,
           so the reference lists or the comparison with the generated code have to show the mutant:
           1. crescc steps for sequences/ against sequences/expected.txt (--quick: only this stage,
              the rest is left undecided)
           2. the inputs of steps.py natively: the compiler, cresi, the runtime tests, bench/ and the
              programs of combos.py (the main table, --returns, --results and --choices)
           3. the check of the lists (crescc steps --check)

A mutant that does not build is stillborn and does not count. Mutation score: killed / (built -
equivalent). Equivalent mutants stand with a reason in cres-compiler/mutants-equivalent.txt
("ID  # reason"), as for mutate_checker.py. Listed mutants run like all others; if one of them is
killed, its entry is wrong (STALE, exit code 1). A time limit or an error of a tool (exit code 2 of
fuzz_lang.py) decides nothing: such a mutant is inconclusive, does not count and runs again in the
next run. Every check that fails runs once more, because under load a test with time limits fails now
and then without a mutant; only the second failure kills.

Two ways to the same verdicts:
  the batch run (mutate_batch.py)  One build contains all mutants. crescc checks a program once and then
      generates its C code for every mutant; cresi runs it once and translates each of its functions once
      more for every mutant that they call. Where the result is different, the checks above decide for this
      one program, with the mutant alone in a process of its own, and the unchanged compiler must pass them.
      A listed mutant changes the code of many programs and passes them all; of these it takes only the first
      few of every stage (natively out of a third of the programs, for steps this third as a whole; natively
      only a quarter of them takes part in fuzz_lang.py), and every day others (--seed repeats those of
      another day); with --thorough it takes them all. After the stages it takes every test that it has not
      passed yet: so the first run with a new or changed test finds the entries that it makes wrong, and a
      mutant that is new in the list or whose function has changed takes all tests. What --limit leaves of
      them is no error; the next run goes on with it (<targets>.tests.json next to the results). Without this
      file, as in the first run of a working tree, the tests and the functions that have changed since
      origin/master count as new, with --since those that have changed since another commit.
      A mutant that lets the compiler compute for more than 30 seconds or take more than 2 GB is killed: it
      does not end (steps, which also checks the compiler itself: 120 seconds, 6 GB). Some more mutants run
      along unrecorded: if none of the unlisted ones is killed, the run did not check anything (exit code 2).
      At --limit the run ends; a mutant that is not decided then stays inconclusive (exit code 2 as well).
  --single  One build per mutant in a copy of the sources (one copy per worker and one build cache for all
      of them, so a mutant only rebuilds what changed). Slow, but independent of the batch run; for
      comparisons and for single mutants. Every run copies the sources and the tests afresh (Review
      M58-002). Every stage must pass with the unchanged sources (baseline): the fast tests and combos.py
      before the first mutant, the wide tests and fuzz_lang.py with the kept programs of the baseline when
      they first kill a mutant; if the baseline fails a stage, its kills are inconclusive. A runner that ends
      without a summary line before its time limit runs again once (an error of the machine, such as a file
      still in use), and only a second such end kills the mutant. After --max-time no further mutant starts,
      and at --limit every running stage ends; both count from the start of the tool with its baseline.
      --trust-listed does not run the listed mutants (they count as equivalent, without a STALE check).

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
                                                 [--report FILE] [--limit SECONDS] [--seed N] [--thorough]
                                                 [--since COMMIT] [--retry] [--redo] [--fresh] [--quick]
  python -X utf8 cres-compiler/mutate_codegen.py --impl cgen,placert-cgen     (one batch run for both)
  python -X utf8 cres-compiler/mutate_codegen.py --impl vmlower --single [--max-time SECONDS] [--trust-listed]
Results go to cres-compiler/build/mutants/<impl>.json (resumable: finished mutants are kept). With --fresh all
run again; the program that killed a mutant last time then comes first. --compare FILE compares the verdicts with
such a file of another run.
"""

import argparse
import concurrent.futures
import json
import os
import random
import re
import shutil
import sys
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import combos  # noqa: E402
import fuzz_lang  # noqa: E402
import mutate_batch as batch  # noqa: E402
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
                  "prepareStart", "skipNull", "safePath", "clearLinks",
                  # M67: wann cast nur ein Register kopiert
                  "keeps", "widens"],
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


def mutants(impl, text=None):
    """the mutants of a target; "text" is the whole function without them. text: an earlier state of the file; what
    func_range does not find there has no mutants"""
    t = TARGETS[impl]
    raw = (batch.read(os.path.join(ROOT, t["file"])) if text is None else text).split("\n")
    lines = [ln[:-1] if ln.endswith("\r") else ln for ln in raw]
    out = []
    for fn in t["funcs"]:
        try:
            rng = mc.func_range(lines, fn, "cres")
        except SystemExit:
            if text is None:
                raise
            rng = None
        if not rng:
            if text is not None:
                continue
            sys.exit(f"{impl}: function {fn} not found in {t['file']}")
        a, b = rng
        whole = "\n".join(lines[a:b + 1])
        name = fn.split("(")[0]
        for i in range(a + 1, b):
            seen = {}
            cr = "\r" if raw[i].endswith("\r") else ""
            for op, new in codegen_line_mutants(lines[i]):
                if fn in t.get("light", ()) and op in LIGHT_SKIP:
                    continue
                k = seen.get(op, 0)
                seen[op] = k + 1
                out.append({"id": f"{impl}:{name}:+{i - a}:{op}:{k}", "file": t["file"], "head": a, "line": i,
                            "old": raw[i], "new": new + cr, "text": whole})
    return out


# --limit: the time (time.time()) at which every running stage ends; None without a limit
DEADLINE = None


def run(cmd, env=None, timeout=1800):
    if DEADLINE is not None:
        timeout = min(timeout, DEADLINE - time.time())
        if timeout <= 0:
            return -1, "TIMEOUT\n"
    code, out = batch.spawn(cmd, env, timeout)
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


def single(a, todo, record, started):
    """the slow way: every mutant built on its own; an error text if the unchanged sources fail"""
    fast = CHAPTERS
    wide = WIDE if TARGETS[a.impl].get("as", a.impl) == "vmlower" else WIDE_ASAN
    workers = [Worker(a.impl, a.work, k) for k in range(max(1, a.jobs))]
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
            return error
        code, tail = 0, []
        if not a.quick:
            base.take(workers[0])
            code, tail = workers[0].combos()
        if code != 0:
            return f"baseline: combos ends with {code}: {tail}"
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
            record(m["id"], dict(r, secs=round(time.time() - t0, 1)))

    with concurrent.futures.ThreadPoolExecutor(len(workers)) as ex:
        list(ex.map(loop, workers))
    for w in workers:
        w.restore()
    return None


def batched(a, impls, every, todo, hints, record, started):
    """the batch run: all mutants in one compiler; an error text if it cannot have checked anything"""
    kind = TARGETS[impls[0]].get("as", impls[0])
    program, partner = ("cresi", "crescc") if kind == "vmlower" else ("crescc", "cresi")
    seed = int(time.time() // 86400) if a.seed is None else a.seed
    print(f"--seed {seed}: the programs of this run for the listed mutants", flush=True)
    b = batch.Run(program, every, todo, mc.equivalents(), os.path.join(a.work, "+".join(impls) + "_batch"), a.jobs, record,
                  started + a.limit if a.limit else None, seed, (os.path.join(HERE, "build", partner + EXE),),
                  {"CRES_CHECK_ACCESS": "1"} if kind == "vmlower" else None,
                  # steps nimmt auch den Compiler selbst als Programm
                  *((120, 6) if kind == "steps" else (30, 2)), hints, known_tests(a, impls, every))
    b.engine.thorough = a.thorough
    {"cgen": stages_native, "vmlower": stages_cresi, "steps": stages_steps}[kind](a, b)
    return b.finish()


def known_tests(a, impls, every):
    """which tests the listed mutants have passed"""
    listed = mc.equivalents()
    out = batch.Known(os.path.join(a.work, "+".join(impls) + ".tests.json"),
                      {m["id"]: batch.entry_id(m) for m in every if m["id"] in listed}, a.since)
    if out.base:
        # die Fälle und die Einträge des Commits, mit dem git vergleicht
        try:
            cases = case_tests(out.then("cres-compiler/combos.py"))
        except Exception as e:
            print(f"the combos.py of {out.base[:8]} does not run ({e}): no case counts as new", flush=True)
            cases = case_tests()
        out.before.update(cases.values())
        listed = mc.equivalents(out.then("cres-compiler/mutants-equivalent.txt") or "")
        for x in impls:
            out.before.update(batch.entry_id(m) for m in mutants(x, out.then(TARGETS[x]["file"]) or "") if m["id"] in listed)
    by = [os.path.basename(out.path)] if out.file else []
    if a.since or not by:
        by += [f"the changes since {out.base[:8]} ({a.since or 'origin/master'})" if out.base else "nothing: neither an earlier run nor git"]
    print("the tests that the listed mutants still have to take follow from " + " and ".join(by), flush=True)
    return out


def accepted_cases():
    """the cases of combos.py that the model accepts, and what they print"""
    cases = [c for c in combos.all_cases() if not combos.excluded(c)]
    verdicts = combos.model_verdicts(cases)
    ok = [c for c in cases if verdicts[c["id"]]["verdict"] == "ok"]
    random.Random(0).shuffle(ok)
    return ok, {c["id"]: verdicts[c["id"]].get("output", []) for c in ok}


def case_tests(text=None):
    """{id: what batch.Known calls it} for the cases of the main table; text: an earlier combos.py"""
    m = combos
    if text is not None:
        m = types.ModuleType("combos")
        m.__file__ = combos.__file__
        exec(compile(text, "combos.py", "exec"), m.__dict__)
    return {c["id"]: "cres-compiler/combos.py " + batch.digest("\n".join(x for x, _ in m.render(c)).encode())
            for c in m.all_cases() if not m.excluded(c)}


def case_programs(b, stage, size, impls):
    """the accepted cases as programs with size cases each, for every impl of combos.py. Cases that are open for
    different listed mutants (batch.Known) stand in different programs: So a new case does not reopen the others"""
    cases, expected = accepted_cases()
    test, groups, out = case_tests(), {}, []
    for c in cases:
        groups.setdefault(frozenset(b.known.open(stage, test[c["id"]])), []).append(c)
    for k, some in enumerate(x for g in groups.values() for x in combos.chunks(g, size)):
        path = os.path.join(b.work, "combos", f"{k:03d}.cres")
        batch.write(path, combos.program(some)[0])
        out += [batch.Program(f"combos/{k:03d}" + (f" ({i})" if len(impls) > 1 else ""), path,
                              (i, [(combos.short_name(c["id"]), expected[c["id"]]) for c in some]), [test[c["id"]] for c in some])
                for i in impls]
    return out


def by_cases(b):
    """combos.py for one of its programs: a case that prints something else than the model says"""
    args = {"native": [], "release": ["--release"], "cresi": ["--interp"]}

    def confirm(n, p):
        def once():
            code, out = b.limited(n, p, "run", lambda k: [b.folders.exe(k), "run", *args[p.data[0]], p.path])
            got = combos.parse_output(out)
            bad = [f"{name}: {got.get(name, [])} instead of {want}" for name, want in p.data[1] if got.get(name, []) != want]
            if code == 0 and not bad:
                return None
            return {"exit": code, "example": [x[:300] for x in (bad or out.strip().splitlines()[-2:])[:2]]}
        return b.twice(once)
    return confirm


def seed_programs(b, seeds):
    """programs of fuzz_lang.py --profile alias"""
    out = []
    for k in range(seeds):
        d = os.path.join(b.work, "seeds", str(k))
        os.makedirs(d)
        out.append(batch.Program(f"seed {k}", str(fuzz_lang.write_program(fuzz_lang.generate(k, profile="alias")[0], d)), k))
    return out


def by_seed(b, *args):
    """fuzz_lang.py for one of its programs"""
    def confirm(n, p):
        def once():
            code, out = b.limited(n, p, "fuzz", lambda k: [
                sys.executable, "-X", "utf8", os.path.join(HERE, "fuzz_lang.py"), "--profile", "alias", "--exe", b.folders.exe(k),
                "--first", str(p.data), "--seeds", "1", "-j", "1", "--no-reduce", "--keep", b.fresh("fuzz", k), *args])
            if code == 0:
                return None
            if code != 1:
                raise batch.Undecided(f"fuzz_lang.py ends with {code}: " + " | ".join(out.strip().splitlines()[-2:])[:200])
            return {"example": [x for x in out.splitlines() if x.startswith("seed ")][:2]}
        return b.twice(once)
    return confirm


def stages_native(a, b):
    """cgen, placert-cgen: the C code of a program for every mutant; what is different is built and runs"""
    def asan(n, p):
        return b.test(n, p, env={"CRES_SANITIZE": "address"})

    # crescc test führt jeden Test in beiden Modi aus
    both = b.generated("debug", "release")
    b.stage(batch.Stage("tests", batch.test_programs(("runtime",), CHAPTERS), both, b.test, 6, 1 / 3), first=2)
    programs = case_programs(b, "combos", 30, ("native", "release"))
    ask = {"native": b.generated("debug"), "release": b.generated("release")}
    b.stage(batch.Stage("combos", programs, lambda server, p, numbers: ask[p.data[0]](server, p, numbers), by_cases(b), 3,
                        1 / 3))
    b.stage(batch.Stage("tests-wide", batch.test_programs(("runtime",), WIDE_ASAN), both, asan, 3, 1 / 3))
    # ohne die Bauten ohne kompakte Ablage und ohne Fassungen: Danach fragt der Stapellauf nicht
    b.stage(batch.Stage("fuzz", seed_programs(b, 40), both, by_seed(b, "--native", "1", "--sanitize", "address", "--build",
                        "native:debug,sanitize:debug,native:release,sanitize:release"), 1 / 4))


def stages_cresi(a, b):
    """vmlower, placert: the register code of every function that a program runs"""
    crescc, cresi = b.folders.exe(0), b.folders.exe(0, "cresi")

    def interpreted(n, p):
        return b.test(n, p, "--interp")

    tests = b.lowered(lambda p: [crescc, "test", "--interp", "-j", "1", b.tree(0, p.data)])
    b.stage(batch.Stage("tests", batch.test_programs(("runtime",), CHAPTERS), tests, interpreted, 10), first=2)
    b.stage(batch.Stage("combos", case_programs(b, "combos", 150, ("cresi",)), b.lowered(lambda p: [cresi, "run", p.path]), by_cases(b), 5))
    b.stage(batch.Stage("tests-wide", batch.test_programs(("runtime",), [x for x in WIDE if x not in CHAPTERS]), tests, interpreted, 5))
    debug, release = b.lowered(lambda p: [cresi, "run", p.path]), b.lowered(lambda p: [cresi, "run", "--release", p.path])

    def both(server, p, numbers):
        return {**release(server, p, numbers), **debug(server, p, numbers)}
    b.stage(batch.Stage("fuzz", seed_programs(b, 100), both, by_seed(b, "--native", "0"), 2))


def stages_steps(a, b):
    """steps: no code follows from Steps.cres, so the lists themselves and the comparison with the code count"""
    def listed(n, p):
        # ohne Mutant dauert das weniger als eine Sekunde; bei einem Mutanten ohne Ende genügen zehn
        code, out = b.limited(n, p, "list", lambda k: [b.folders.exe(k), "steps", "--all", batch.STD, p.path], {"MUT_LIMIT": "10"})
        if code != 0:
            return {"exit": code, "example": [x.strip() for x in out.strip().splitlines()][-2:]}
        diff = [x for x in steps.compare_list(out) if re.match(r"[-+][^-+]", x)]
        return {"example": diff[:2]} if diff else None

    b.stage(batch.Stage("list", [batch.Program("sequences", steps.SEQUENCES)],
                        lambda server, p, numbers: server.examine(("list", p.path), numbers), listed), first=1)
    if a.quick:
        b.engine.unsure.update((n, "list") for n in b.engine.alive)
        b.partly = True
        return
    known = {}

    def compare(n, p):
        """crescc c with the comparison switched on: what it reports, as steps.py"""
        d = b.fresh("steps", n)
        os.makedirs(d)
        code, out, lines, compared = steps.run([b.folders.exe(n), "c"] + (["--release"] if p.data == "release" else [])
                                               + [batch.STD, p.path, os.path.join(d, "out.c")], os.path.join(d, "steps.txt"),
                                               backend=steps.BACKEND["native"])
        shutil.rmtree(d, ignore_errors=True)
        return lines + ([] if code == 0 and compared else [f"exit code {code}, {'compared' if compared else 'nothing compared'}"])

    def by_code(n, p):
        if p.name not in known:
            known[p.name] = compare(0, p)
        new = [x for x in compare(n, p) if x not in known[p.name]] if n else []
        return {"example": new[:2]} if new else None

    def ask(server, p, numbers):
        return server.examine(("steps", p.data, p.path), numbers, os.path.join(b.work, f"steps_{threading.get_ident()}.txt"))

    # die Dateien der übrigen Tabellen schreibt combos.py: neu, wenn sich ihr Text geändert hat
    tables = [("combos/" + os.path.basename(p)[:-len(".cres")], p, ["cres-compiler/combos.py " + batch.test_id(p).rsplit(" ", 1)[1]])
              for p in steps.table_files(b.work)]
    bench = os.path.join(ROOT, "bench")
    files = [(p.name, p.path, p.tests) for p in batch.test_programs(("runtime",)) + case_programs(b, "steps", 150, ("native",))] \
        + tables + [("sequences", steps.SEQUENCES, [batch.test_id(steps.SEQUENCES)])] \
        + [("bench/" + f, os.path.join(bench, f), [batch.test_id(os.path.join(bench, f))])
           for f in sorted(os.listdir(bench)) if re.match(r"b\d+_.*\.cres$", f)]
    trees = [("crescc", HERE, []), ("cresi", os.path.join(HERE, "interp"), [])]
    b.stage(batch.Stage("steps", [batch.Program(f"{name} ({mode})", path, mode, tests) for name, path, tests in trees + files
                                  for mode in ("debug", "release")], ask, by_code, share=1 / 3), first=4, group=8)

    def checked(n, p):
        code, out = b.limited(n, p, "check", lambda k: [b.folders.exe(k), "steps", "--check", batch.STD, p.path])
        m = steps.FOUND.search(out)
        if code == 0 and m and int(m[1]) * 100 >= int(m[2]) * 95:
            return None
        return {"exit": code, "example": [x.strip() for x in out.strip().splitlines()][:2]}

    b.stage(batch.Stage("check", [batch.Program(name, path) for name, path, _ in trees],
                        lambda server, p, numbers: server.examine(("check", p.path), numbers), checked), first=2, group=8)


class Results:
    """the chosen mutants of one target and their results, in <work>/<impl>.json"""

    def __init__(self, a, impl):
        self.impl = impl
        self.every = mutants(impl)
        self.ms = [m for m in self.every if not a.only or re.search(a.only, m["id"])]
        if a.part:
            k, n = (int(x) for x in a.part.split("/"))
            self.ms = [m for i, m in enumerate(self.ms) if i % n == k]

    def load(self, a):
        """takes over the results of earlier runs; what is still to do"""
        self.file = os.path.join(a.work, f"{self.impl}.json")
        results = json.load(open(self.file, encoding="utf-8")) if os.path.exists(self.file) else {}
        self.hints = batch.killers(results, self.every)
        if a.fresh:
            results = {}
        # die Ergebnisse der anderen Mutanten bleiben (--only, --part)
        results = {k: v for k, v in results.items() if any(m["id"] == k and m["new"] == v.get("new") for m in self.every)}
        # was nicht entschieden ist, läuft immer neu
        results = {k: v for k, v in results.items() if v["status"] != "inconclusive"}
        self.text = {m["id"]: m for m in self.ms}
        if a.retry:
            results = {k: v for k, v in results.items() if not (k in self.text and (v["status"] in ("survived", "inconclusive")
                                                                                    or v.get("failed") == -1))}
        if a.redo:
            results = {k: v for k, v in results.items() if k not in self.text}
        if a.trust_listed and a.single:
            listed = mc.equivalents()
            for m in self.ms:
                if m["id"] in listed and m["id"] not in results:
                    results[m["id"]] = {"status": "survived", "listed": True, "new": m["new"], "old": m["old"].strip(), "secs": 0}
        self.results = results
        return [m for m in self.ms if m["id"] not in results]

    def record(self, i, r):
        self.results[i] = dict(r, new=self.text[i]["new"], old=self.text[i]["old"].strip())
        batch.save(self.file, {**self.hints, **self.results})
        print(f"[{sum(1 for x in self.ms if x['id'] in self.results)}/{len(self.ms)}] {i}: {r['status']}"
              + (f" ({r['by']})" if r.get("by") else "") + (f" {r['secs']} s" if "secs" in r else ""), flush=True)

    def report(self, eq):
        """(lines of the report, whether something is wrong: a survivor, an entry that is wrong or has no mutant)"""
        mine = {m["id"]: self.results[m["id"]] for m in self.ms if m["id"] in self.results}
        # ohne Summenzeile (Zeitgrenze, Absturz des Testlaufs) ist nichts entschieden; --retry läuft sie neu
        unsure = [k for k, v in mine.items() if v["status"] == "inconclusive" or v.get("failed") == -1]
        built = {k: v for k, v in mine.items() if v["status"] != "stillborn" and k not in unsure}
        killed = [k for k, v in built.items() if v["status"] == "killed"]
        survived = [k for k, v in built.items() if v["status"] == "survived" and k not in eq]
        equiv = [k for k, v in built.items() if v["status"] == "survived" and k in eq]
        stale_eq = [k for k in eq if k in built and built[k]["status"] == "killed"]
        by = {}
        for k in killed:
            by[built[k]["by"]] = by.get(built[k]["by"], 0) + 1
        denom = len(built) - len(equiv)
        score = 100.0 * len(killed) / denom if denom else 100.0
        unrun = sum(1 for k in equiv if built[k].get("listed"))
        stillborn = sum(1 for v in mine.values() if v["status"] == "stillborn")
        lines = [f"{self.impl}: {len(mine)} mutants, {stillborn} stillborn, {len(killed)} killed "
                 f"({', '.join(f'{k} {n}' for k, n in sorted(by.items()))}), {len(equiv)} equivalent"
                 + (f" ({unrun} of them not run, --trust-listed)" if unrun else "")
                 + f", {len(survived)} survived: mutation score {score:.1f} %"
                 + (f"; {len(unsure)} inconclusive (time limit or an error of a tool; run --retry)" if unsure else "")]
        if len(mine) < len(self.ms):
            lines.append(f"  {len(self.ms) - len(mine)} of {len(self.ms)} chosen mutants did not run (--max-time, --limit)")
        for k in sorted(unsure):
            lines.append(f"  INCONCLUSIVE {k} ({mine[k].get('by')})")
        for k in sorted(survived):
            lines.append(f"  SURVIVED {k}\n      {mine[k]['old']}\n   -> {mine[k]['new'].strip()}")
        for k in stale_eq:
            lines.append(f"  STALE equivalent entry (killed by {built[k]['by']}, {built[k].get('program', '')}): {k}")
        # wie mutate_checker.py: ein Eintrag ohne Mutant (Zeilen in der Funktion verschoben) entschuldigt nichts
        known = {m["id"] for m in self.every}
        orphans = sorted(k for k in eq if k.startswith(self.impl + ":") and k not in known)
        for k in orphans:
            lines.append(f"  ORPHAN equivalent entry (no such mutant, the lines have moved): {k}")
        return lines, bool(survived or orphans or stale_eq)

    def decided(self, todo):
        """whether the run has decided one of these mutants"""
        return any(self.results.get(m["id"], {}).get("status", "inconclusive") != "inconclusive" for m in todo)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--impl", required=True, metavar="TARGET[,TARGET]", help=", ".join(TARGETS) + "; two that change the same program "
                    "(cgen,placert-cgen or vmlower,placert) share one batch run")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--part", help="K/N: only every N-th mutant starting at K (for nightly parts)")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--work", default=os.path.join(HERE, "build", "mutants"))
    ap.add_argument("--report")
    ap.add_argument("--fresh", action="store_true", help="forget earlier results; what killed a mutant then still comes first")
    ap.add_argument("--retry", action="store_true", help="run the survivors of earlier runs again (after new tests)")
    ap.add_argument("--redo", action="store_true", help="run the chosen mutants (--only, --part) again, whatever their result")
    ap.add_argument("--quick", action="store_true", help="steps: only the reference lists; what they do not show stays inconclusive")
    ap.add_argument("--single", action="store_true", help="build every mutant on its own (slow)")
    ap.add_argument("--max-time", type=float, default=0, help="--single: start no further mutant after this many seconds, counted from the start with the baseline")
    ap.add_argument("--limit", type=float, default=0, help="end the run after this many seconds; what is not decided then stays inconclusive")
    ap.add_argument("--trust-listed", action="store_true",
                    help="--single: do not run mutants listed with a reason in mutants-equivalent.txt (no STALE check for them)")
    ap.add_argument("--seed", type=int, help="choice of the programs for the listed mutants (default: another one every day)")
    ap.add_argument("--thorough", action="store_true", help="the listed mutants take all programs like the others (slow)")
    ap.add_argument("--since", metavar="COMMIT", help="the listed mutants take all tests that have changed since this commit, "
                    "and those whose function has changed since then take all tests")
    ap.add_argument("--compare", metavar="FILE", help="compare the verdicts with those in this result file (or folder of them)")
    a = ap.parse_args()
    impls = a.impl.split(",")
    for x in impls:
        if x not in TARGETS:
            ap.error(f"--impl: no target {x}; there are {', '.join(TARGETS)}")
    if len({TARGETS[x].get("as", x) for x in impls}) > 1 or len(set(impls)) < len(impls):
        ap.error("--impl: only different targets that change the same program can share a run")
    if a.single and len(impls) > 1:
        ap.error("--single: one target at a time")

    targets = {x: Results(a, x) for x in impls}
    if a.list:
        for t in targets.values():
            by = {}
            for m in t.ms:
                key = m["id"].split(":")[1] + " " + m["id"].split(":")[3]
                by[key] = by.get(key, 0) + 1
            for key in sorted(by):
                print(f"{by[key]:4d}  {key}")
            print(f"{len(t.ms)} mutants of {t.impl}")
        return 0

    os.makedirs(a.work, exist_ok=True)
    todo = [m for t in targets.values() for m in t.load(a)]
    lock = threading.Lock()

    def record(i, r):
        with lock:
            targets[i.split(":")[0]].record(i, r)

    print(f"{a.impl}: {sum(len(t.ms) for t in targets.values())} mutants, {len(todo)} to run, {max(1, a.jobs)} workers"
          + ("; baseline …" if a.single else ""), flush=True)
    started = time.time()
    problem = None
    if a.single and todo:
        problem = single(a, todo, record, started)
    elif todo:
        hints = {i: p for t in targets.values() for i, p in t.hints.items()}
        try:
            problem = batched(a, impls, [m for t in targets.values() for m in t.every], todo, hints, record, started)
        except batch.Problem as e:
            problem = str(e)

    eq = mc.equivalents()
    lines, wrong = [], False
    for t in targets.values():
        some, bad = t.report(eq)
        lines += some
        wrong = wrong or bad
        if a.compare:
            lines += batch.compare({m["id"]: t.results[m["id"]] for m in t.ms if m["id"] in t.results}, a.compare, t.impl)
    if not problem and a.limit and time.time() > started + a.limit and todo and not any(t.decided(todo) for t in targets.values()):
        problem = f"the limit of {a.limit:.0f} s ended the run before a mutant was decided"
    if problem:
        lines.append(f"  ERROR: {problem}")
    print("\n".join(lines))
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    return 2 if problem else 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
