#!/usr/bin/env python3
"""Mutants of the semantic checkers (M55): does the test suite notice an error in the checker?

Targeted changes to the functions for places, write permission, loans and ownership in both
checkers -- `body.rs` of cresc and `Checker.cres` of crescc -- one at a time. Every mutant is checked
with

  1. the cases of combos.py, places, transferability and calls (static verdict, rules and every message of this
     compiler), compared with the unchanged compiler,
  2. the accepted and rejected conformance tests of all chapters, for cresc also the runtime tests
     of chapters 4 to 10 and 12 in its interpreter,
  3. for crescc, if it survived 1 and 2: the runtime tests of chapters 4 to 10 and 12, built
     natively with a fresh build cache (the checker records moves and places for the code generator);
     tests that fail run once more alone and count only if they fail again.

A mutant is killed when a case changes its verdict or a test fails; it survives when everything
stays as before. A mutant that does not build is stillborn and does not count. Mutation score:
killed / (all built mutants - equivalent ones). Equivalent mutants are listed with a reason in
cres-compiler/mutants-equivalent.txt ("ID  # reason"). Listed mutants run like all others; if one of
them is killed, its entry is wrong (STALE, exit code 1).

Two ways to the same verdicts:
  the batch run (mutate_batch.py)  One build contains all mutants, and one process checks a program for all of
      them. Where a mutant changes the messages, the C code or what the checker notes for the interpreter, the
      checks above decide for this one program, with the mutant alone in a process of its own; the unchanged
      compiler must pass them. A mutant that lets the compiler compute for more than 10 seconds or take more
      than 1 GB is killed: it does not end. Some more mutants run along unrecorded: if none of the unlisted
      ones is killed, the run did not check anything (exit code 2). At --limit the run ends; what is not
      decided then stays inconclusive (exit code 2 as well).
  --single  One build per mutant in a copy of the sources (own target directory or build cache). Slow, but
      independent of the batch run; for comparisons and for single mutants. A mutant that needs ten times as
      long for a stage as the unchanged compiler, and at least two minutes, is killed as well.

Operators: if-negate (negate the condition of an if), return-flip (return true <-> false),
bool-flip (another true/false literal, e.g. ref treated like ref mut), relop (== != < <= > >=),
logic (&& <-> ||), drop-err (remove the statement that reports the error).

Usage (from the repository root, MSVC environment for crescc):
  python -X utf8 cres-compiler/mutate_checker.py --list [--impl cresc]
  python -X utf8 cres-compiler/mutate_checker.py --impl cresc [--jobs 3] [--only REGEX] [--part K/N]
  python -X utf8 cres-compiler/mutate_checker.py --impl crescc --report FILE [--limit SECONDS]
  python -X utf8 cres-compiler/mutate_checker.py --impl crescc --single [--max-time SECONDS]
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import combos  # noqa: E402
import mutate_batch as batch  # noqa: E402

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
                  "linked", "safe_operand",
                  # M69: which variant a call means and with which type arguments (R-4.44, R-7.17, R-7.28, R-10.18)
                  "rank", "rank_arg", "modes_hold", "gives", "keep_fitting_lambdas", "drop_unless", "args_fail",
                  "invoke", "infer_map", "bounds_hold", "instantiate", "best", "check_args", "unify(p",
                  "check_where",
                  # F-57 to F-70: nullable values, where clauses, what an argument names, choices of numbers
                  "rank_left", "weak_nullable", "where_fails", "named_by", "number_choice", "widest_number",
                  # F-71 to F-75: numbers in tuple literals, ?? (R-6.18)
                  "widest_named", "coalesce",
                  # M70, R-13.112: the operands of sum, min and max that are already reported
                  "unfit_operands"],
        # was kopierbar ist (R-7.11)
        "more": [{"file": "cresc/crates/cres-sema/src/ty.rs", "funcs": ["unfinished"]},
                 {"file": "cresc/crates/cres-sema/src/defs.rs",
                  "funcs": ["no_copy", "has_copy",
                            # M68, R-16.7: what may go to another thread; the type arguments of the classes below
                            # it, open type parameters (R-16.8) and type arguments that grow without end
                            "can_satisfy", "transfer_reason", "settled", "counted", "types_under", "no_fit", "unify", "unify_all",
                            "bind", "allowed", "opened", "given", "unknown", "room", "deeper", "cut", "solid", "flows",
                            "grows", "growing", "transfer_fixed", "transferable_in", "own_fields_transferable",
                            "fields_transferable",
                            # F-69, R-7.16: equal parameter lists
                            "same_lists", "check_overloads", "override_problem",
                            # F-75, R-7.13: which methods a class has, and what hides what
                            "methods_with",
                            # F-113, F-115, F-116, R-7.20: what satisfies a requirement, and what may not stand beside it
                            "fulfilling", "fulfils", "same_head", "same_as", "is_open", "check_abstract",
                            # F-117, R-7.20: methods of a mixin that no class can satisfy together
                            "check_imports",
                            # F-118, R-7.14: the same, if only the type arguments of the base class make them equal
                            "check_type_args", "at_odds",
                            # R-7.13: a method overrides every inherited one with its parameter list
                            "alike", "overridden",
                            # M70: classes that exist only as own (R-13.62), the field that the message names (R-16.9)
                            "is_own_only", "reason_in", "part_types", "outer_reason", "holds_arguments"]}],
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
                  "noteArms", "ownArm", "hasOwnArm", "consumeArm", "ownAtWeak",
                  # M69: which variant a call means and with which type arguments
                  "rank", "rankArg", "modesHold", "gives", "keepFittingLambdas", "keepComplete", "keepOnly",
                  "dropUnless", "argsFail", "endsEmpty", "invoke", "plainLambda", "inferMap", "widestNumber",
                  "boundsHold", "instantiate", "mentions", "unify(i64 param0", "better", "best", "checkArgs",
                  "checkWhere",
                  "rankLeft", "weakNullable", "whereFails", "whereHolds", "namedBy", "numberChoice",
                  # F-71 to F-75: numbers in tuple literals, ?? (R-6.18)
                  "widestNamed", "coalesce",
                  # M70, R-13.112: the operands of sum, min and max that are already reported; R-8.26: return in a
                  # lambda
                  "unfitOperands", "returnStmt"],
        # M59: die Form selbst (weitere Dateien desselben Programms)
        "more": [{"file": "cres-compiler/front/src/compiler/sema/AccessPath.cres",
                  "funcs": ["placeRoot", "namedRoot", "placeLength", "topFrom", "placeUpTo", "startPlace",
                            "placeBelowAs", "elemsUpTo", "safeStep", "indirect", "indexStep"]},
                 {"file": "cres-compiler/front/src/compiler/sema/Ty.cres", "funcs": ["unfinished"]},
                 {"file": "cres-compiler/front/src/compiler/sema/Program.cres",
                  "funcs": ["noCopy", "hasCopy",
                            # M68, R-16.7: what may go to another thread
                            "canSatisfy", "firstArgIs", "same", "transferReason", "settled", "counted", "transferableIn",
                            "transferFixed", "typesUnder", "noFit", "bare", "unify", "unifyAll", "bind", "allowed",
                            "opened", "within", "given", "unknown", "room", "countParts", "deeper", "cut", "solid",
                            "growing", "grows", "reached", "flows", "passed", "ownFieldsTransferable",
                            "fieldsTransferable",
                            # F-69, R-7.16: equal parameter lists
                            "sameLists", "inPlace", "usedParams", "overrideProblem",
                            # F-75, R-7.13: which methods a class has, and what hides what
                            "methodsWith",
                            # F-113, F-115, F-116, R-7.20: what satisfies a requirement, and what may not stand beside it
                            "fulfilling", "fulfils", "sameHead", "sameAs", "isOpen", "abstractFindings",
                            # F-117, R-7.20: methods of a mixin that no class can satisfy together
                            "importFindings", "clashing",
                            # F-118, R-7.14: the same, if only the type arguments of the base class make them equal
                            "typeArgFindings", "atOdds",
                            # R-7.13: a method overrides every inherited one with its parameter list
                            "alike", "addAlike", "overridden",
                            # M70: classes that exist only as own (R-13.62), the field that the message names (R-16.9)
                            "isOwnOnly", "reasonIn", "partTypes", "outerReason", "holdsArguments"]},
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
        # the result can also be a tuple: (i64, i64)[] flows(...)
        rx = re.compile(r"^    (?:static )?[A-Za-z_(][\w<>?\[\](), ]* " + re.escape(name if "(" in name else name + "("))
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
                    out.append({"id": f"{impl}:{fn}:+{i - a}:{op}:{k}", "file": part["file"], "head": a, "line": i,
                                "old": raw[i], "new": new + cr})
    return out


def equivalents(text=None):
    """{id: reason} of the listed mutants; text: an earlier mutants-equivalent.txt"""
    eq = {}
    if text is None and os.path.exists(EQUIV_FILE):
        text = batch.read(EQUIV_FILE)
    for ln in (text or "").splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            mid, _, why = ln.partition("#")
            eq[mid.strip()] = why.strip()
    return eq


# ---------------------------------------------------------------------------------------------
# Workers: a copy of the sources each, built incrementally

def run(cmd, env=None, cwd=None, timeout=900):
    code, out = batch.spawn(cmd, env, timeout, cwd)
    return (-1, "TIMEOUT") if code is None else (code, out)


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


def oracle(impl, exe, cases, work, limit=None, jobs=2):
    """the verdict of every case of combos.py: (verdict, rules, messages); after limit seconds the cases left
    count as a crash of the compiler"""
    # combos.py verlangt, dass es beide Compiler gibt; gefragt wird hier nur impl, und der andere fehlt in der CI
    tools = combos.Tools(type("A", (), {"cresc": exe, "crescc": exe, "std": None})())
    tools.ends = time.time() + limit if limit else None
    os.makedirs(work, exist_ok=True)
    st = combos.static_check(tools, [impl], cases, work, jobs)[impl]
    return {cid: (v["verdict"], tuple(v.get("rules", [])), tuple(v.get("msgs", []))) for cid, v in st.items()}


def transfer_programs(work):
    """the cases of combos.py --transfer that run with every push (M68), mixed: [(path, {line: case id})]"""
    from transfer import table
    groups = table.families(combos.tf_cases("push"))
    random.Random(0).shuffle(groups)
    out = []
    for k, some in enumerate(combos.chunks(groups, 25)):
        text, at, _ = combos.tf_program(some)
        path = os.path.join(work, f"{k:03d}.cres")
        batch.write(path, text)
        out.append((path, at))
    return out


def calls_programs(work, size=240):
    """the cases of combos.py --calls that run with every push (M69), mixed: [(path, {line: case id})]"""
    cases = combos.cl_cases("push")
    random.Random(0).shuffle(cases)
    out = []
    for k, some in enumerate(combos.chunks(cases, size)):
        text, at = combos.cl_program(some, reverse=False)
        path = os.path.join(work, f"{k:03d}.cres")
        batch.write(path, text)
        out.append((path, {line: cid for line, (cid, _) in at.items()}))
    return out


def program_oracle(impl, exe, path, at, limit=None):
    """as oracle, for one program of transfer_programs or calls_programs"""
    tools = combos.Tools(type("A", (), {"cresc": exe, "crescc": exe, "std": None})())
    tools.ends = time.time() + limit if limit else None
    errs, code, out = tools.static(impl, path)
    if code != 0 and not errs:
        return {cid: ("crash", (), (out.strip()[-200:],)) for cid in at.values()}
    found = {}
    for line, rules, msg in errs:
        found.setdefault(at.get(line, f"line {line}"), []).append((tuple(rules), msg))
    verdicts = {cid: ("accept", (), ()) for cid in at.values()}
    verdicts.update({cid: ("reject", tuple(r for r, _ in some), tuple(m for _, m in some)) for cid, some in found.items()})
    return verdicts


def differing(base, now):
    """the result of a mutant whose cases of combos.py differ; None if all are the same"""
    diff = [cid for cid in base if now.get(cid) != base[cid]]
    if not diff:
        return None
    return {"cases": len(diff), "example": diff[0], "was": list(base[diff[0]]), "now": list(now.get(diff[0], ("?",)))}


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
            # like the compiler of the bootstrap: a debug build ends after 12000 nested calls, and some of the
            # accepted and rejected programs with growing types go deeper (M68)
            code, out = run([crescc, "build", "--release", "-o", self.exe, self.copy], env=self.env)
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
        return oracle(self.impl, self.exe, cases, work, self.limit("combos"))

    # Ein Mutant kann den Compiler endlos rechnen lassen: Eine Stufe endet, wenn sie zehnmal so lange braucht
    # wie mit dem unveränderten Compiler (mindestens zwei Minuten)
    seconds = {}

    def limit(self, stage):
        return max(120, 10 * self.seconds[stage]) if stage in self.seconds else None

    def measure(self, stage, work):
        """a stage of the baseline; its time sets the limit for the mutants"""
        t = time.time()
        r = work()
        self.seconds[stage] = time.time() - t
        return r

    def programs(self, programs):
        out = {}
        for path, at in programs:
            out.update(program_oracle(self.impl, self.exe, path, at, self.limit("programs")))
        return out

    def run_tests(self):
        cmd = [self.exe, "test"] + ([] if self.impl == "cresc" else ["--check-only"]) + [self.tests]
        code, out = run(cmd, env=self.env, timeout=self.limit("tests") or 1800)
        return self.count(out, code)

    @staticmethod
    def count(out, code):
        m = re.search(r"^\s*total\s+(\d+)\s+(\d+)\s+(\d+)", out, re.M)
        failed = int(m.group(2)) + int(m.group(3)) if m else -1
        bad = [ln.strip() for ln in out.splitlines() if re.search(r"FAIL|Expected|expected|wrong", ln)][:5]
        if not m:
            bad = ["no summary: " + " | ".join(out.strip().splitlines()[-2:])]
        return failed, bad, code

    def run_runtime(self, tests_rt):
        """crescc only, third stage: the runtime tests of RUNTIME_CHAPTERS built natively, with a
        fresh build cache (the checker records moves and places that the code generator uses)"""
        env = dict(self.env)
        env["CRES_BUILD_CACHE"] = os.path.join(self.dir, "rtcache")
        shutil.rmtree(env["CRES_BUILD_CACHE"], ignore_errors=True)
        code, out = run([self.exe, "test", tests_rt], env=env, timeout=self.limit("runtime") or 1800)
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


RUNTIME_CHAPTERS = ("ch04_types", "ch05_ownership", "ch06_null_safety", "ch07_classes", "ch08_statements",
                    "ch09_exceptions", "ch10_lambdas", "ch12_execution")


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


def single(a, todo, record, started):
    """the slow way: every mutant built on its own"""
    tests = prepare_tests(a.work, a.impl)
    tests_rt = prepare_runtime_tests(a.work) if a.impl == "crescc" else None
    cases = [c for c in combos.all_cases() if not combos.excluded(c)]
    workers = [Worker(a.impl, a.work, k, tests) for k in range(max(1, a.jobs))]
    for w in workers:
        ok, out = w.build()
        if not ok:
            sys.exit(f"baseline does not build:\n{out[-2000:]}")
    w = workers[0]
    base = w.measure("combos", lambda: w.oracle(cases, os.path.join(a.work, "base")))
    programs = transfer_programs(os.path.join(a.work, "transfer")) + calls_programs(os.path.join(a.work, "calls"))
    base_programs = w.measure("programs", lambda: w.programs(programs))
    bfail, bbad, _ = w.measure("tests", w.run_tests)
    if bfail != 0:
        sys.exit(f"baseline fails tests: {bfail} {bbad}")
    if tests_rt and todo:
        bfail, bbad, _ = w.measure("runtime", lambda: w.run_runtime(tests_rt))
        if bfail != 0:
            sys.exit(f"baseline fails runtime tests: {bfail} {bbad}")
    for x in workers:
        x.seconds = w.seconds

    def one(w, m):
        w.apply(m)
        try:
            ok, out = w.build()
            if not ok:
                return {"status": "stillborn"}
            r = differing(base, w.oracle(cases, os.path.join(w.dir, "combos"))) or differing(base_programs, w.programs(programs))
            if r:
                return dict({"status": "killed", "by": "combos"}, **r)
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

    queue = list(todo)
    lock = threading.Lock()

    # the time limit counts from the start of the tool, with the baseline (a third of the time of a
    # nightly part); every worker takes at least one mutant
    def loop(w):
        first = True
        while True:
            with lock:
                if not queue or (a.max_time and not first and time.time() - started > a.max_time):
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


def batched(a, every, todo, hints, record, started):
    """the batch run: all mutants in one compiler; an error text if it cannot have checked anything"""
    b = batch.Run(a.impl, every, todo, equivalents(), os.path.join(a.work, a.impl + "_batch"), a.jobs, record,
                  started + a.limit if a.limit else None, hints=hints)
    # gemischt: Schon die ersten Dateien zeigen die meisten Mutanten
    cases = [c for c in combos.all_cases() if not combos.excluded(c)]
    random.Random(0).shuffle(cases)
    files, base = [], {}
    for k, some in enumerate(combos.chunks(cases, 250)):
        path = os.path.join(b.work, "combos", f"{k:03d}.cres")
        batch.write(path, combos.program(some, with_main=False)[0])
        files.append(batch.Program(f"combos/{k:03d}", path, some))
    transfer = [batch.Program("transfer/" + os.path.basename(path)[:-5], path, at)
                for path, at in transfer_programs(os.path.join(b.work, "transfer"))]
    calls = [batch.Program("calls/" + os.path.basename(path)[:-5], path, at)
             for path, at in calls_programs(os.path.join(b.work, "calls"))]

    def messages(server, p, numbers):
        return server.examine(("messages", p.path), numbers)

    def by_cases(n, p):
        def verdicts(k):
            work = b.fresh("cases", k)
            try:
                return oracle(a.impl, b.folders.exe(k, a.impl), p.data, work, b.PATIENCE, 1)
            finally:
                shutil.rmtree(work, ignore_errors=True)
        if p.name not in base:
            base[p.name] = verdicts(0)
        return differing(base[p.name], verdicts(n)) if n else None

    def by_program(n, p):
        def verdicts(k):
            return program_oracle(a.impl, b.folders.exe(k, a.impl), p.path, p.data, b.PATIENCE)
        if p.name not in base:
            base[p.name] = verdicts(0)
        return differing(base[p.name], verdicts(n)) if n else None

    def checked(n, p):
        return b.test(n, p, *([] if a.impl == "cresc" else ["--check-only"]))

    b.stage(batch.Stage("combos", files[:2], messages, by_cases), first=2)
    # the mutants that let a type grow without end end here, each after its time limit: with the first programs they
    # come in small groups, so that the workers share them
    b.stage(batch.Stage("combos", transfer, messages, by_program), first=2)
    b.stage(batch.Stage("combos", calls, messages, by_program), first=2)
    b.stage(batch.Stage("tests", batch.test_programs(("accepted", "rejected")), messages, checked))
    b.stage(batch.Stage("combos", files[2:], messages, by_cases))
    if b.engine.alive:
        # was die Prüfung für die Ausführung vermerkt: für cresc sein Interpreter, für crescc der native Code
        ask = b.checked(("notes",)) if a.impl == "cresc" else b.checked(("code", "debug"), ("code", "release"))
        # gemischt, denn jedes Kapitel zeigt andere Mutanten
        programs = batch.test_programs(("runtime",), RUNTIME_CHAPTERS)
        random.Random(0).shuffle(programs)
        b.stage(batch.Stage("tests" if a.impl == "cresc" else "runtime", programs, ask, b.test))
    return b.finish()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--impl", choices=["cresc", "crescc"], default="cresc")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--part", help="K/N: only every N-th mutant starting at K (for nightly parts)")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--work", default=os.path.join(HERE, "build", "mutants"))
    ap.add_argument("--report")
    ap.add_argument("--fresh", action="store_true", help="forget earlier results; what killed a mutant then still comes first")
    ap.add_argument("--retry", action="store_true", help="run the survivors of earlier runs again (after new tests)")
    ap.add_argument("--single", action="store_true", help="build every mutant on its own (slow)")
    ap.add_argument("--max-time", type=float, default=0, help="--single: start no further mutant after this many seconds, counted from the start with the baseline")
    ap.add_argument("--limit", type=float, default=0, help="end the batch run after this many seconds; what is not decided then stays inconclusive")
    ap.add_argument("--compare", metavar="FILE", help="compare the verdicts with those in this result file (or folder of them)")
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

    a.work = os.path.abspath(a.work)
    os.makedirs(a.work, exist_ok=True)
    result_file = os.path.join(a.work, f"{a.impl}.json")
    results = json.load(open(result_file, encoding="utf-8")) if os.path.exists(result_file) else {}
    hints = batch.killers(results, every)
    if a.fresh:
        results = {}
    # forget results whose mutant text changed; the results of the other mutants stay (--only, --part)
    results = {k: v for k, v in results.items() if any(m["id"] == k and m["new"] == v.get("new") for m in every)}
    results = {k: v for k, v in results.items() if v["status"] != "inconclusive"}
    if a.retry:
        chosen = {m["id"] for m in ms}
        results = {k: v for k, v in results.items() if not (k in chosen and v["status"] == "survived")}
    todo = [m for m in ms if m["id"] not in results]
    text = {m["id"]: m for m in ms}
    lock = threading.Lock()

    def record(i, r):
        with lock:
            results[i] = dict(r, new=text[i]["new"], old=text[i]["old"].strip())
            batch.save(result_file, {**hints, **results})
            print(f"[{sum(1 for x in ms if x['id'] in results)}/{len(ms)}] {i}: {r['status']}"
                  + (f" ({r.get('by')})" if r.get("by") else ""), flush=True)

    print(f"{a.impl}: {len(ms)} mutants, {len(todo)} to run, {max(1, a.jobs)} workers"
          + (", one build each; baseline …" if a.single else ""), flush=True)
    started = time.time()
    problem = None
    if a.single:
        single(a, todo, record, started)
    elif todo:
        try:
            problem = batched(a, every, todo, hints, record, started)
        except batch.Problem as e:
            problem = str(e)

    eq = equivalents()
    mine = {m["id"]: results[m["id"]] for m in ms if m["id"] in results}
    unsure = sorted(k for k, v in mine.items() if v["status"] == "inconclusive")
    built = {k: v for k, v in mine.items() if v["status"] not in ("stillborn", "inconclusive")}
    killed = [k for k, v in built.items() if v["status"] == "killed"]
    survived = [k for k, v in built.items() if v["status"] == "survived" and k not in eq]
    equiv = [k for k, v in built.items() if v["status"] == "survived" and k in eq]
    stale_eq = [k for k in eq if k.startswith(a.impl + ":") and k in built and built[k]["status"] == "killed"]
    denom = len(built) - len(equiv)
    score = 100.0 * len(killed) / denom if denom else 100.0
    lines = [f"{a.impl}: {len(mine)} mutants, {len(mine) - len(built) - len(unsure)} stillborn, {len(killed)} killed, "
             f"{len(equiv)} equivalent, {len(survived)} survived: mutation score {score:.1f} %"
             + (f"; {len(unsure)} inconclusive (time limit or an error of a tool; they run again next time)" if unsure else "")
             + f"; {time.time() - started:.0f} s"]
    if len(mine) < len(ms):
        lines.append(f"  {len(ms) - len(mine)} of {len(ms)} chosen mutants did not run (--max-time)")
    for k in unsure:
        lines.append(f"  INCONCLUSIVE {k} ({mine[k].get('by')})")
    for k in sorted(survived):
        lines.append(f"  SURVIVED {k}\n      {mine[k]['old']}\n   -> {mine[k]['new'].strip()}")
    # ein getöteter Eintrag: Seine Begründung stimmt nicht (mehr)
    for k in stale_eq:
        lines.append(f"  STALE equivalent entry (killed by {built[k].get('by')}, {built[k].get('program', '')}): {k}")
    # an entry whose mutant no longer exists (lines moved inside the function) excuses nothing, and
    # the mutant it meant comes back as a survivor under its new id
    known = {m["id"] for m in every}
    orphans = sorted(k for k in eq if k.startswith(a.impl + ":") and k not in known)
    for k in orphans:
        lines.append(f"  ORPHAN equivalent entry (no such mutant, the lines have moved): {k}")
    if a.compare:
        lines += batch.compare(mine, a.compare, a.impl)
    if problem:
        lines.append(f"  ERROR: {problem}")
    print("\n".join(lines))
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    return 2 if problem else 1 if survived or orphans or stale_eq else 0


if __name__ == "__main__":
    sys.exit(main())
