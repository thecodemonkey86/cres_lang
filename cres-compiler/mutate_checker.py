#!/usr/bin/env python3
"""Mutants of the semantic checkers (M55): does the test suite notice an error in the checker?

Targeted changes to the functions for places, write permission, loans and ownership in both
checkers -- `body.rs` of cresc and `Checker.cres` of crescc -- one at a time. Every mutant is built
in a copy of the sources (own target directory or build cache) and checked with

  1. the cases of combos.py (static verdict, rules and every message of this compiler), compared
     with the unchanged compiler,
  2. the accepted and rejected conformance tests of all chapters, for cresc also the runtime tests
     of chapters 4, 5, 6, 8, 9, 10 and 12 in its interpreter,
  3. for crescc, if it survived 1 and 2: the runtime tests of chapters 4, 5, 6, 8, 9, 10 and 12, built
     natively with a fresh build cache (the checker records moves and places for the code generator);
     tests that fail run once more alone and count only if they fail again.

A mutant is killed when a case changes its verdict or a test fails; it survives when everything
stays as before. A mutant that does not build is stillborn and does not count. Mutation score:
killed / (all built mutants - equivalent ones). Equivalent mutants are listed with a reason in
cres-compiler/mutants-equivalent.txt ("ID  # reason").

Operators: if-negate (negate the condition of an if), return-flip (return true <-> false),
bool-flip (another true/false literal, e.g. ref treated like ref mut), relop (== != < <= > >=),
logic (&& <-> ||), drop-err (remove the statement that reports the error).

Usage (from the repository root, MSVC environment for crescc):
  python -X utf8 cres-compiler/mutate_checker.py --list [--impl cresc]
  python -X utf8 cres-compiler/mutate_checker.py --impl cresc [--jobs 3] [--only REGEX] [--part K/N]
  python -X utf8 cres-compiler/mutate_checker.py --impl crescc --report FILE [--max-time SECONDS]
Results go to cres-compiler/build/mutants/<impl>.json (resumable: finished mutants are kept).
"""

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import combos  # noqa: E402

EXE = ".exe" if os.name == "nt" else ""

TARGETS = {
    "cresc": {
        "file": "cresc/crates/cres-sema/src/body.rs",
        "lang": "rust",
        # M59: der Zugriffspfad (path_of, AccessPath) und die Abfragen darauf
        "funcs": ["writable", "writable_value", "writable_path", "lvalue", "consume", "path_of", "static_element",
                  "static_up_to", "read_base", "range_source_lives", "lend_range", "lend_below", "lend_choice",
                  "before_place", "lost_narrowing",
                  # die Orte, von denen ein geliehener Wert kommen kann (Argumente, Quellen, Operanden)
                  "sources", "lend_sources",
                  "place_root", "named_root", "place_length", "top_from", "place_up_to", "start_place",
                  "place_below_as", "elems_up_to", "safe_step", "indirect", "index_step",
                  # R-7.6, R-7.7: die Ausgänge des Konstruktors, der Basiskonstruktor, this davor
                  "ctor_return", "check_fields_set", "ctor_open", "base_ctor_call", "ctor_read", "ctor_this",
                  "exact_target",
                  # R-4.52: wann shared ein geteiltes Objekt meint
                  "shares", "shares_write", "shares_expr", "push_loan",
                  # R-5.23: woher der Borrow kommt, den eine Methode zurückgibt
                  "borrow_source", "maybe_shared", "note_source", "copied_element",
                  # F-35: welche Auswahl einen Zweig hat, der nicht geteilt ist; F-45: ein weak-Ziel nimmt ihn nicht
                  "note_arms", "has_own_arm", "consume_arm", "own_at_weak",
                  # was ein abgeleiteter Typ enthalten darf (R-4.40, R-4.45, R-4.51)
                  "no_value", "slice_stored",
                  # welcher Parameter den Wert behält (R-5.3, V-9, R-10.16)
                  "keeps",
                  # was sich über einen Borrow ersetzen lässt (R-8.19) und welchen Typ der Ort dafür hat (R-5.9)
                  "replaceable", "exact_type", "same_place", "place_type", "case_root", "copied_binding", "builtin_mut",
                  "shared_part",
                  # Fluss: Verluste und Sprünge durch try und finally (R-9.17), Variablen neu setzen
                  # (R-6.11), Move aus einem Lambda (R-10.7)
                  "assigned", "note_loss", "leave", "finally_block", "after_finally", "updated_type",
                  "captured_move",
                  # R-8.19: geschachtelte Tupelziele, dasselbe Ziel nur einmal
                  "tuple_targets",
                  # Ketten: Stand hinter break (R-13.113), woran die Quelle gebunden wird (R-13.109)
                  "join_chain_exits", "leave_chain", "source_signal",
                  # F-34: ein Index hinter ?. und der Wert davor
                  "linked", "safe_operand"],
        # was kopierbar ist (R-7.11)
        "more": [{"file": "cresc/crates/cres-sema/src/ty.rs", "funcs": ["unfinished"]},
                 {"file": "cresc/crates/cres-sema/src/defs.rs", "funcs": ["no_copy", "has_copy"]}],
    },
    "crescc": {
        "file": "cres-compiler/front/src/compiler/sema/Checker.cres",
        "lang": "cres",
        "funcs": ["writable", "writablePath", "lvalue", "consume", "pathInto", "staticName", "staticElement",
                  "staticPlace", "readBase", "rangeSourceLives", "lendRange", "lendBelow", "lendChoice",
                  "beforePlace", "boundTypes", "lostNarrowing",
                  "sourcesOf", "sourcesInto", "hasPlace", "lendSources",
                  "ctorReturn", "checkFieldsSet", "ctorOpen", "baseCtorCall", "ctorRead", "ctorThis", "noBody",
                  "keep", "shares", "sharesWrite", "pushLoan",
                  "borrowSource", "rootSource", "stepsMayShare", "noteSource", "copiedElement", "hiddenRoot",
                  "noValue", "sliceStored", "keeps", "lambdaGivesSlice",
                  "replaceable", "exactType", "samePlace", "placeType", "exactPlace", "caseRoot", "copiedBinding",
                  "builtinMut", "sharedPart",
                  "assigned", "noteLoss", "leave", "leaveThrough", "finallyBlock", "afterFinally", "updatedType",
                  "capturedMove", "andOr", "tupleTargets",
                  "joinChainExits", "leaveChain", "inlineCapture", "sourceSignal",
                  # F-34: ein Index hinter ?. und der Wert davor
                  "linked", "lendOperand",
                  # F-35: eine Auswahl mit einem eigenen Zweig; F-45: ein weak-Ziel nimmt ihn nicht
                  "noteArms", "ownArm", "hasOwnArm", "consumeArm", "ownAtWeak"],
        # M59: die Form selbst (weitere Dateien desselben Programms)
        "more": [{"file": "cres-compiler/front/src/compiler/sema/AccessPath.cres",
                  "funcs": ["placeRoot", "namedRoot", "placeLength", "topFrom", "placeUpTo", "startPlace",
                            "placeBelowAs", "elemsUpTo", "safeStep", "indirect", "indexStep"]},
                 {"file": "cres-compiler/front/src/compiler/sema/Ty.cres", "funcs": ["unfinished"]},
                 {"file": "cres-compiler/front/src/compiler/sema/Program.cres", "funcs": ["noCopy", "hasCopy"]},
                 {"file": "cres-compiler/front/src/compiler/sema/PlaceRt.cres", "funcs": ["valueWritten", "assigns", "ownPart"]}],
    },
}

EQUIV_FILE = os.path.join(HERE, "mutants-equivalent.txt")


# ---------------------------------------------------------------------------------------------
# Finding functions and generating mutants

def func_range(lines, name, lang):
    """first and last line of a function; of several with one name, "prepare(Node" names the one whose
    parameter list begins like this (without that the tool stops: it would change the wrong one)"""
    if lang == "rust":
        rx = re.compile(r"^\s*(?:pub(?:\([^)]*\))? )?fn " + re.escape(name) + r"\b")
    else:
        rx = re.compile(r"^    (?:static )?[A-Za-z_][\w<>?\[\], ]* " + re.escape(name if "(" in name else name + "("))
    found = [i for i, ln in enumerate(lines) if rx.match(ln) and ln.rstrip().endswith("{")]
    if len(found) > 1:
        sys.exit(f"function {name} is ambiguous (lines {', '.join(str(i + 1) for i in found)}): "
                 "name the beginning of its parameter list, too")
    for i in found:
        depth = 0
        for j in range(i, len(lines)):
            code = strip_strings(lines[j]).split("//", 1)[0]
            depth += code.count("{") - code.count("}")
            if depth == 0 and j > i:
                return i, j
    return None


def strip_strings(s):
    return re.sub(r'"(?:[^"\\]|\\.)*"', lambda m: '"' + "_" * (len(m.group(0)) - 2) + '"', s)


SWAP_REL = {" == ": " != ", " != ": " == ", " < ": " <= ", " <= ": " < ", " > ": " >= ", " >= ": " > "}
SWAP_LOGIC = {" && ": " || ", " || ": " && "}


def occurrences(code, token):
    out, k = [], code.find(token)
    while k >= 0:
        out.append(k)
        k = code.find(token, k + 1)
    return out


def line_mutants(line, lang):
    """(operator, new line) for one source line."""
    out = []
    masked = strip_strings(line)
    code = masked.split("//", 1)[0]
    if not code.strip():
        return out
    if lang == "rust":
        m = re.match(r"^(\s*(?:\} else )?)if (?!let )(.*) \{\s*$", line)
        if m:
            out.append(("if-negate", f"{m.group(1)}if !({m.group(2)}) {{"))
    else:
        m = re.match(r"^(\s*(?:\} else )?)if \((.*)\) \{\s*$", line)
        if m:
            out.append(("if-negate", f"{m.group(1)}if (!({m.group(2)})) {{"))
    for a, b in (("return true;", "return false;"), ("return false;", "return true;")):
        if code.strip() == a:
            out.append(("return-flip", line.replace(a, b)))
    if code.strip() not in ("return true;", "return false;"):
        for lit, rep in (("true", "false"), ("false", "true")):
            for k in [m.start() for m in re.finditer(r"\b" + lit + r"\b", code)]:
                out.append(("bool-flip", line[:k] + rep + line[k + len(lit):]))
    for tok, rep in SWAP_REL.items():
        for k in occurrences(code, tok):
            out.append(("relop", line[:k] + rep + line[k + len(tok):]))
    for tok, rep in SWAP_LOGIC.items():
        for k in occurrences(code, tok):
            out.append(("logic", line[:k] + rep + line[k + len(tok):]))
    err = r"^\s*self\.err\(.*\);\s*$" if lang == "rust" else r"^\s*err\(.*\);\s*$"
    if re.match(err, code):
        indent = re.match(r"^\s*", line).group(0)
        out.append(("drop-err", indent + ("{}" if lang == "rust" else "{ }")))
    return out


def mutants(impl):
    t = TARGETS[impl]
    out = []
    for part in [t] + t.get("more", []):
        path = os.path.join(ROOT, part["file"])
        raw = open(path, encoding="utf-8", newline="").read().split("\n")
        lines = [ln[:-1] if ln.endswith("\r") else ln for ln in raw]
        for fn in part["funcs"]:
            rng = func_range(lines, fn, t["lang"])
            if not rng:
                sys.exit(f"{impl}: function {fn} not found in {part['file']}")
            a, b = rng
            for i in range(a + 1, b):
                seen = {}
                cr = "\r" if raw[i].endswith("\r") else ""
                for op, new in line_mutants(lines[i], t["lang"]):
                    k = seen.get(op, 0)
                    seen[op] = k + 1
                    out.append({"id": f"{impl}:{fn}:+{i - a}:{op}:{k}", "file": part["file"], "line": i, "old": raw[i],
                                "new": new + cr})
    return out


def equivalents():
    eq = {}
    if os.path.exists(EQUIV_FILE):
        for ln in open(EQUIV_FILE, encoding="utf-8"):
            ln = ln.strip()
            if ln and not ln.startswith("#"):
                mid, _, why = ln.partition("#")
                eq[mid.strip()] = why.strip()
    return eq


# ---------------------------------------------------------------------------------------------
# Workers: a copy of the sources each, built incrementally

def run(cmd, env=None, cwd=None, timeout=900):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=env, cwd=cwd, timeout=timeout)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT"


def fresh_copy(src, dst, *without):
    """Every run copies sources and tests afresh: a copy left by an earlier run would hide new tests from
    --retry and changes outside the target files from every build. The times of the files stay, so cargo
    and the build cache rebuild only what changed."""
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*without))


def failing(out):
    """die gescheiterten Tests einer Ausgabe von crescc test als (Kapitel, runtime, Eintrag); ein
    Eintrag ist eine Datei oder das Verzeichnis eines Projekts"""
    names = []
    for ln in out.splitlines():
        m = re.match(r"\s*FAIL\s+(\S+)", ln)
        if not m:
            continue
        parts = m.group(1).replace("\\", "/").split("/")
        if len(parts) >= 3 and parts[1] == "runtime":
            key = tuple(parts[:3])
            if key not in names and os.path.exists(os.path.join(ROOT, "conformance", *key)):
                names.append(key)
    return names


def tests_again(d, names):
    """ein eigener Baum in d nur mit den Tests names (siehe failing), um sie allein zu wiederholen"""
    again = os.path.join(d, "tests_again")
    if os.path.exists(again):
        shutil.rmtree(again)
    for rel in names:
        src = os.path.join(ROOT, "conformance", *rel)
        dst = os.path.join(again, "conformance", *rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, dst)
    return again


class Worker:
    def __init__(self, impl, base, k, tests):
        self.impl, self.k, self.tests = impl, k, tests
        self.dir = os.path.join(base, f"{impl}_{k}")
        self.env = dict(os.environ)
        if impl == "cresc":
            src = os.path.join(ROOT, "cresc")
            self.copy = os.path.join(self.dir, "cresc")
            fresh_copy(src, self.copy, "target")
            self.env["CARGO_TARGET_DIR"] = os.path.join(self.dir, "target")
            self.exe = os.path.join(self.dir, "target", "debug", "cresc" + EXE)
        else:
            src = os.path.join(ROOT, "cres-compiler")
            self.copy = os.path.join(self.dir, "cres-compiler")
            fresh_copy(src, self.copy, "build", "__pycache__", "interp", "tests_c")
            self.env["CRES_HOME"] = ROOT
            self.env["CRES_BUILD_CACHE"] = os.path.join(self.dir, "cache")
            self.exe = os.path.join(self.dir, "crescc" + EXE)
        # je Datei des Ziels: der Text von heute; die Kopie liegt unter demselben Pfad in self.dir
        self.originals = {p["file"]: open(os.path.join(ROOT, p["file"]), encoding="utf-8", newline="").read()
                          for p in [TARGETS[impl]] + TARGETS[impl].get("more", [])}
        self.restore()

    def build(self):
        if os.path.exists(self.exe):
            os.remove(self.exe)
        if self.impl == "cresc":
            code, out = run(["cargo", "build", "-q", "-p", "cresc"], env=self.env, cwd=self.copy)
        else:
            crescc = os.path.join(HERE, "build", "crescc" + EXE)
            code, out = run([crescc, "build", "-o", self.exe, self.copy], env=self.env)
        return code == 0 and os.path.exists(self.exe), out

    def apply(self, m):
        self.restore()
        text = self.originals[m["file"]].split("\n")
        assert text[m["line"]] == m["old"], m["id"]
        text[m["line"]] = m["new"]
        with open(os.path.join(self.dir, m["file"]), "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(text))

    def restore(self):
        for file, original in self.originals.items():
            with open(os.path.join(self.dir, file), "w", encoding="utf-8", newline="") as f:
                f.write(original)

    def oracle(self, cases, work):
        """(combos verdicts, failing test lines)"""
        a = type("A", (), {"cresc": self.exe if self.impl == "cresc" else None,
                           "crescc": self.exe if self.impl == "crescc" else None, "std": None})()
        tools = combos.Tools(a)
        os.makedirs(work, exist_ok=True)
        st = combos.static_check(tools, [self.impl], cases, work, 2)[self.impl]
        verdicts = {cid: (v["verdict"], tuple(v.get("rules", [])), tuple(v.get("msgs", []))) for cid, v in st.items()}
        return verdicts

    def run_tests(self):
        if self.impl == "cresc":
            code, out = run([self.exe, "test", self.tests], env=self.env)
        else:
            code, out = run([self.exe, "test", "--check-only", self.tests], env=self.env)
        return self.count(out, code)

    @staticmethod
    def count(out, code):
        m = re.search(r"^\s*total\s+(\d+)\s+(\d+)\s+(\d+)", out, re.M)
        failed = int(m.group(2)) + int(m.group(3)) if m else -1
        bad = [ln.strip() for ln in out.splitlines() if re.search(r"FAIL|Expected|expected|wrong", ln)][:5]
        return failed, bad, code

    def run_runtime(self, tests_rt):
        """crescc only, third stage: the runtime tests of RUNTIME_CHAPTERS built natively, with a
        fresh build cache (the checker records moves and places that the code generator uses)"""
        env = dict(self.env)
        env["CRES_BUILD_CACHE"] = os.path.join(self.dir, "rtcache")
        shutil.rmtree(env["CRES_BUILD_CACHE"], ignore_errors=True)
        code, out = run([self.exe, "test", tests_rt], env=env, timeout=1800)
        result = self.count(out, code)
        names = failing(out) if result[0] > 0 else []
        if names:
            # Unter Last scheitert vereinzelt ein Test, der mit dem Mutanten nichts zu tun hat; getötet
            # ist er nur, wenn die gescheiterten Tests allein wieder scheitern (wie mutate_codegen.py)
            code, out = run([self.exe, "test", "-j", "2", tests_again(self.dir, names)], env=env, timeout=1800)
            again = self.count(out, code)
            if again[0] == 0:
                print(f"  {self.impl}_{self.k}: {len(names)} failed test(s) pass alone: "
                      + ", ".join("/".join(n) for n in names[:3]), flush=True)
                return again
        return result


RUNTIME_CHAPTERS = ("ch04_types", "ch05_ownership", "ch06_null_safety", "ch08_statements", "ch09_exceptions",
                    "ch10_lambdas", "ch12_execution")


def prepare_tests(base, impl="crescc"):
    """accepted and rejected tests of all chapters; for cresc also the runtime tests of the chapters
    on places and ownership (its interpreter runs them quickly; crescc would build them natively)"""
    d = os.path.join(base, "tests_" + impl)
    shutil.rmtree(d, ignore_errors=True)
    for ch in sorted(os.listdir(os.path.join(ROOT, "conformance"))):
        kinds = ("rejected", "accepted") + (("runtime",) if impl == "cresc" and ch in RUNTIME_CHAPTERS else ())
        for kind in kinds:
            src = os.path.join(ROOT, "conformance", ch, kind)
            if os.path.isdir(src):
                fresh_copy(src, os.path.join(d, "conformance", ch, kind))
    return d


def prepare_runtime_tests(base):
    """the runtime tests of RUNTIME_CHAPTERS, for the third stage of crescc"""
    d = os.path.join(base, "tests_crescc_rt")
    shutil.rmtree(d, ignore_errors=True)
    for ch in RUNTIME_CHAPTERS:
        src = os.path.join(ROOT, "conformance", ch, "runtime")
        if os.path.isdir(src):
            fresh_copy(src, os.path.join(d, "conformance", ch, "runtime"))
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--impl", choices=["cresc", "crescc"], default="cresc")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--part", help="K/N: only every N-th mutant starting at K (for nightly parts)")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--work", default=os.path.join(HERE, "build", "mutants"))
    ap.add_argument("--report")
    ap.add_argument("--fresh", action="store_true", help="forget earlier results")
    ap.add_argument("--retry", action="store_true", help="run the survivors of earlier runs again (after new tests)")
    ap.add_argument("--max-time", type=float, default=0, help="start no further mutant after this many seconds, counted from the start with the baseline")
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
    # forget results whose mutant text changed; the results of the other mutants stay (--only, --part)
    results = {k: v for k, v in results.items() if any(m["id"] == k and m["new"] == v.get("new") for m in every)}
    if a.retry:
        chosen = {m["id"] for m in ms}
        results = {k: v for k, v in results.items() if not (k in chosen and v["status"] == "survived")}
    todo = [m for m in ms if m["id"] not in results]
    tests = prepare_tests(a.work, a.impl)
    tests_rt = prepare_runtime_tests(a.work) if a.impl == "crescc" else None
    cases = [c for c in combos.all_cases() if not combos.excluded(c)]
    lock = threading.Lock()

    workers = [Worker(a.impl, a.work, k, tests) for k in range(max(1, a.jobs))]
    print(f"{a.impl}: {len(ms)} mutants, {len(todo)} to run, {len(workers)} workers; baseline …", flush=True)
    started = time.time()
    base = None
    for w in workers:
        ok, out = w.build()
        if not ok:
            sys.exit(f"baseline does not build:\n{out[-2000:]}")
    base = workers[0].oracle(cases, os.path.join(a.work, "base"))
    bfail, bbad, _ = workers[0].run_tests()
    if bfail != 0:
        sys.exit(f"baseline fails tests: {bfail} {bbad}")
    if tests_rt and todo:
        bfail, bbad, _ = workers[0].run_runtime(tests_rt)
        if bfail != 0:
            sys.exit(f"baseline fails runtime tests: {bfail} {bbad}")

    def one(w, m):
        t0 = time.time()
        w.apply(m)
        try:
            ok, out = w.build()
            if not ok:
                return {"status": "stillborn"}
            v = w.oracle(cases, os.path.join(w.dir, "combos"))
            diff = [cid for cid in base if v.get(cid) != base[cid]]
            if diff:
                return {"status": "killed", "by": "combos", "cases": len(diff), "example": diff[0],
                        "was": list(base[diff[0]]), "now": list(v.get(diff[0], ("?",)))}
            failed, bad, code = w.run_tests()
            if failed != 0:
                return {"status": "killed", "by": "tests", "failed": failed, "example": bad[:2]}
            if tests_rt:
                failed, bad, code = w.run_runtime(tests_rt)
                if failed != 0:
                    return {"status": "killed", "by": "runtime", "failed": failed, "example": bad[:2]}
            return {"status": "survived"}
        finally:
            w.restore()
            r = locals().get("t0")
            _ = r

    queue = list(todo)
    qlock = threading.Lock()

    # the time limit counts from the start of the tool, with the baseline (a third of the time of a
    # nightly part); every worker takes at least one mutant
    def loop(w):
        first = True
        while True:
            with qlock:
                if not queue or (a.max_time and not first and time.time() - started > a.max_time):
                    return
                m = queue.pop(0)
            first = False
            t0 = time.time()
            r = one(w, m)
            r.update({"new": m["new"], "old": m["old"].strip(), "secs": round(time.time() - t0, 1)})
            with lock:
                results[m["id"]] = r
                done = sum(1 for x in ms if x["id"] in results)
                with open(result_file, "w", encoding="utf-8") as f:
                    json.dump(results, f, indent=1, ensure_ascii=False)
                print(f"[{done}/{len(ms)}] {m['id']}: {r['status']}" + (f" ({r.get('by')})" if r.get("by") else ""), flush=True)

    with concurrent.futures.ThreadPoolExecutor(len(workers)) as ex:
        list(ex.map(loop, workers))
    for w in workers:
        w.restore()

    eq = equivalents()
    mine = {m["id"]: results[m["id"]] for m in ms if m["id"] in results}
    built = {k: v for k, v in mine.items() if v["status"] != "stillborn"}
    killed = [k for k, v in built.items() if v["status"] == "killed"]
    survived = [k for k, v in built.items() if v["status"] == "survived" and k not in eq]
    equiv = [k for k, v in built.items() if v["status"] == "survived" and k in eq]
    stale_eq = [k for k in eq if k.startswith(a.impl + ":") and k in built and built[k]["status"] == "killed"]
    denom = len(built) - len(equiv)
    score = 100.0 * len(killed) / denom if denom else 100.0
    lines = [f"{a.impl}: {len(mine)} mutants, {len(mine) - len(built)} stillborn, {len(killed)} killed, "
             f"{len(equiv)} equivalent, {len(survived)} survived: mutation score {score:.1f} %"]
    if len(mine) < len(ms):
        lines.append(f"  {len(ms) - len(mine)} of {len(ms)} chosen mutants did not run (--max-time)")
    for k in sorted(survived):
        lines.append(f"  SURVIVED {k}\n      {mine[k]['old']}\n   -> {mine[k]['new'].strip()}")
    for k in stale_eq:
        lines.append(f"  STALE equivalent entry (killed): {k}")
    # an entry whose mutant no longer exists (lines moved inside the function) excuses nothing, and
    # the mutant it meant comes back as a survivor under its new id
    known = {m["id"] for m in every}
    orphans = sorted(k for k in eq if k.startswith(a.impl + ":") and k not in known)
    for k in orphans:
        lines.append(f"  ORPHAN equivalent entry (no such mutant, the lines have moved): {k}")
    print("\n".join(lines))
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    return 1 if survived or orphans else 0


if __name__ == "__main__":
    sys.exit(main())
