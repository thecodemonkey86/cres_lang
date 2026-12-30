"""Mutation fuzzer for the compilers (M53): mutants of existing programs against the checker,
the parser with error recovery, the formatter and the interpreters.

    python cres-compiler/fuzz_mut.py [--n N] [--seed S] [--first K] [-j N] [--exe CRESCC]
                                     [--cresc CRESC] [--asan CRESCC] [--sources LIST]
                                     [--no-run] [--no-reduce] [--strict] [--max-time SECONDS]
                                     [--keep DIR] [-v]
    python cres-compiler/fuzz_mut.py --show K [--seed S]
    python cres-compiler/fuzz_mut.py --file FILE [--expect "KIND: SIGNATURE"]

A mutant is a file with one change: a token deleted, doubled, swapped with its neighbour,
replaced by another token of the same file or by a keyword, a type or a punctuation mark
(operations del, dup, swap, same, pool); an ownership or null annotation inserted or removed
(annot); two neighbouring statements swapped (stmt). The sources (--sources, default
tests,bench,compiler):

  tests     the conformance tests that are single files
  bench     the programs in bench/
  compiler  the files of cres-compiler and cresc/std (only the checks of the syntax, because
            such a file is not a program of its own)

Checks per mutant; each is a finding:

  crash     a tool ends with another exit code than the command allows, or prints
            InternalError, a panic or a report of a sanitizer
  hang      a tool runs longer than 10 s (checked again alone before it counts)
  ast       `cresc ast` and `crescc ast` differ (tree or first error)
  recover   the parser with error recovery (CRES_RECOVER=1) differs from the plain one: another
            tree for a file that parses, another first error for one that does not
  fmt       `crescc fmt` changes the syntax tree, is not idempotent, refuses a file that
            parses, or fails and still changes the file
  verdict   one of `cresc diagnose` and `crescc diagnose` reports an error, the other none
  message   both reject, but the first error differs (rule or position), or the errors agree
            in rule and position and differ in the text
  warning   both accept, but the warnings differ
  run       both accept a mutant of a runtime test of chapters 4 to 10 and 12, and
            `cresc run` and `crescc run --interp` differ in output, error output or exit code
            (debug and release mode)
  asan      --asan CRESCC: `diagnose` with a compiler built under the sanitizers reports

Not findings but questions (counted and listed, exit code unchanged; --strict makes them
findings): both reject with the same first error and differ in a later one; a mutant that runs
longer than 10 s in both interpreters.

Findings are grouped by kind and signature (the rules or the part that differs). For every
group the smallest mutant is reduced with reduce.py and written to --keep (default
cres-compiler/build/fuzz/mut) with the command that shows it again. --max-time starts no
mutant after so many seconds; every 1,000 mutants a line reports the progress. --file examines
one file; with --expect the exit code is 0 exactly if the file shows that finding (the check
for reduce.py). Exit code 0 if there is no finding.
"""

import collections
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import reduce as red  # noqa: E402

STD = ROOT / "cresc" / "std"
WIN = sys.platform == "win32"
SUFFIX = ".exe" if WIN else ""
DEFAULT_EXE = HERE / "build" / ("crescc" + SUFFIX)
DEFAULT_CRESC = ROOT / "cresc" / "target" / "debug" / ("cresc" + SUFFIX)
TIMEOUT = 10
SYMBOLS = "debug,windows"
RUN_CHAPTERS = ("ch04", "ch05", "ch06", "ch07", "ch08", "ch09", "ch10", "ch12")
COMPILER_TREES = ["cres-compiler/src", "cres-compiler/front/src", "cres-compiler/interp/src", "cresc/std"]

POOL = ["own", "ref", "mut", "shared", "weak", "null", "copy", "?", "!", "var", "const", "this", "base",
        "i32", "i64", "f64", "string", "bool", "0", "1", "-1", "true", "false", "(", ")", "{", "}", "[", "]",
        "<", ">", ";", ",", ".", "+", "-", "*", "/", "%", "==", "!=", "<=", "&&", "||", "=", "return",
        "break", "continue", "throw", "new", "static", "virtual", "override", "discard", "ro", "::", "..",
        "?.", "??", "=>", "as", "where", "case", "default", "try", "catch", "finally", "for", "while", "if",
        "else", "switch", "class", "enum", "mixin", "$\"{x}\"", "x", "Foo", "'a'", "\"s\"", "1.5"]
ANNOT_BEFORE = ["own", "ref", "ref mut", "mut", "shared", "weak", "copy", "const", "static", "discard"]
ANNOT_AFTER = ["?", "!"]
ANNOT_WORDS = {"own", "ref", "mut", "shared", "weak", "copy", "?", "!", "const", "static", "discard"}
OPS = ["del", "dup", "swap", "same", "pool", "pool", "annot", "annot", "stmt"]

DIAG = re.compile(r"^(error|warning) (.+?):(\d+):(\d+) \[([^\]]+)\] (.*)$")
ERROR_LINE = re.compile(r"^Line \d+:\d+ .*$", re.M)
POSITION = re.compile(r" @\d+:\d+$|^Line \d+:\d+ | end=\d+:\d+", re.M)
PLACED_NAME = re.compile(r"(\$[a-z]+)_\d+_\d+")


def unplaced(text):
    """A syntax dump without positions, also without those in names that the parser forms from a
    position ($lp_2_11, $seqm_3_8_2)."""
    return PLACED_NAME.sub(r"\1", POSITION.sub("", text))
CRASH_TEXT = re.compile(r"InternalError|panicked at|AddressSanitizer|LeakSanitizer|runtime error:"
                        r"|Segmentation fault|Access violation|stack overflow", re.I)


# ---------------------------------------------------------------- sources and mutants

def source_files(groups):
    out = {}
    if "tests" in groups:
        out["tests"] = [p for kind in ("accepted", "rejected", "runtime")
                        for p in sorted(ROOT.glob(f"conformance/ch*/{kind}/*.cres"))]
    if "bench" in groups:
        out["bench"] = sorted((ROOT / "bench").glob("*.cres")) + sorted((ROOT / "bench" / "phases").glob("*.cres"))
    if "compiler" in groups:
        out["compiler"] = [p for tree in COMPILER_TREES for p in sorted((ROOT / tree).rglob("*.cres"))]
    return {g: files for g, files in out.items() if files}


WEIGHT = {"tests": 14, "bench": 1, "compiler": 5}


def mutate(rng, text):
    """(operation, mutated text) or (None, None) for a file that is too small."""
    toks = red.tokens(text)
    idx = red.sig_indices(toks)
    if len(idx) < 4:
        return None, None
    op = rng.choice(OPS)
    i = rng.choice(idx)
    if op == "stmt":
        lines = text.split("\n")
        pairs = [n for n in range(len(lines) - 1)
                 if lines[n].rstrip().endswith(";") and lines[n + 1].rstrip().endswith(";")
                 and len(lines[n]) - len(lines[n].lstrip()) == len(lines[n + 1]) - len(lines[n + 1].lstrip())
                 and lines[n].strip() != lines[n + 1].strip()]
        if pairs:
            n = rng.choice(pairs)
            lines[n], lines[n + 1] = lines[n + 1], lines[n]
            return op, "\n".join(lines)
        op = "swap"
    if op == "annot":
        have = [k for k in idx if toks[k] in ANNOT_WORDS]
        if have and rng.random() < 0.5:
            toks[rng.choice(have)] = ""
        else:
            names = [k for k in idx if toks[k][0].isalpha() or toks[k][0] == "_"]
            if not names:
                return None, None
            k = rng.choice(names)
            if rng.random() < 0.6:
                toks[k] = rng.choice(ANNOT_BEFORE) + " " + toks[k]
            else:
                toks[k] = toks[k] + rng.choice(ANNOT_AFTER)
        return op, "".join(toks)
    if op == "del":
        toks[i] = ""
    elif op == "dup":
        toks[i] = toks[i] + " " + toks[i]
    elif op == "swap":
        j = idx[min(idx.index(i) + 1, len(idx) - 1)]
        toks[i], toks[j] = toks[j], toks[i]
    elif op == "same":
        toks[i] = toks[rng.choice(idx)]
    else:
        toks[i] = rng.choice(POOL)
    new = "".join(toks)
    return (op, new) if new != text else (None, None)


def mutant(sources, seed, k):
    """(group, source path, operation, text) of mutant k, or None."""
    rng = random.Random(seed * 1000003 + k)
    groups = sorted(sources)
    group = rng.choices(groups, weights=[WEIGHT[g] for g in groups])[0]
    src = rng.choice(sources[group])
    try:
        text = src.read_bytes().decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return None
    op, new = mutate(rng, text)
    if new is None:
        return None
    return group, src, op, new


def runnable(src):
    try:
        rel = src.resolve().relative_to(ROOT).parts
    except ValueError:
        return False
    return len(rel) == 4 and rel[0] == "conformance" and rel[1][:4] in RUN_CHAPTERS and rel[2] == "runtime"


# ---------------------------------------------------------------- tools

class Tools:
    def __init__(self, exe, cresc, asan, run_programs, strict):
        self.exe = str(exe)
        self.cresc = str(cresc) if cresc else None
        self.asan = str(asan) if asan else None
        self.run_programs = run_programs
        self.strict = strict
        self.std = str(STD)
        self.stats = collections.Counter()   # was geprüft wurde; Zähler aus mehreren Threads, nur als Bericht

    def run(self, cmd, cwd=None, extra=None, timeout=TIMEOUT):
        env = dict(os.environ, **extra) if extra else None
        try:
            p = subprocess.run(cmd, capture_output=True, timeout=timeout, input=b"", cwd=cwd, env=env)
        except subprocess.TimeoutExpired:
            return "timeout", "", ""
        return (p.returncode, p.stdout.decode("utf-8", "replace").replace("\r\n", "\n"),
                p.stderr.decode("utf-8", "replace").replace("\r\n", "\n"))

    def steady(self, cmd, cwd=None, extra=None):
        """Like run(); a timeout only counts if it shows again."""
        res = self.run(cmd, cwd, extra)
        if res[0] == "timeout":
            res = self.run(cmd, cwd, extra, timeout=3 * TIMEOUT)
        return res


def code_text(code):
    if isinstance(code, int) and (code < 0 or code > 255):
        return hex(code & 0xFFFFFFFF)
    return str(code)


def crash_of(res, ok=(0,)):
    """What makes this result of a compiler tool a crash, or None."""
    code, out, err = res
    if code == "timeout":
        return "hang"
    # nur die Fehlerausgabe: die Standardausgabe von ast und diagnose enthält Text des Programms
    m = CRASH_TEXT.search(err)
    if m:
        return m.group(0)
    if code not in ok:
        return "exit " + code_text(code)
    return None


def program_crash(res):
    """A run of a program that ended as no program may: killed by the system, a panic of cresc
    or an internal error of the interpreter."""
    code, out, err = res
    if isinstance(code, int) and (code < 0 or code >= 0x80000000):
        return "exit " + code_text(code)
    m = re.search(r"InternalError|panicked at", err)
    return m.group(0) if m else None


REJECTED = re.compile(r"^(?:error .+?:(?=\d+:\d+ \[)|.+?:(?=\d+:\d+: Error \[))(\d+):(\d+):?(?: Error)? \[([^\]\n]+)\] .*$", re.M)
WARNING = re.compile(r"^(?:warning .+?:\d+:\d+ |.+?:\d+:\d+: Warning )\[[^\]\n]+\] .*\n", re.M)


def without_warnings(err):
    """The error output of a run without the warnings of the compiler, which cresc writes in a form
    of its own."""
    return WARNING.sub("", err)


def rejected(res):
    """Where and why the compiler rejects the program in this mode; None for a program that ran. The
    check before the run knows only the debug mode: an #if debug can leave a program that is wrong
    in the release mode."""
    if res[0] != 1:
        return None
    found = REJECTED.findall(res[1] + res[2])
    return [(int(line), int(column), rule) for line, column, rule in found] or None


def tail(res, n=600):
    code, out, err = res
    return f"exit {code_text(code)}\n{out[-n:]}{err[-n:]}"


def diags(out):
    res = []
    for line in out.split("\n"):
        m = DIAG.match(line)
        if m:
            res.append((m[1], int(m[3]), int(m[4]), m[5], m[6]))
        elif line.startswith(("error ", "warning ")):
            res.append((line.split(" ", 1)[0], 0, 0, "?", line))
    return res


Finding = collections.namedtuple("Finding", "kind sig detail question")


def finding(kind, sig, detail="", question=False):
    return Finding(kind, sig, detail, question)


def compare_diagnose(a, b, strict):
    """Findings from the outputs of cresc diagnose (a) and crescc diagnose (b)."""
    da, db = diags(a[1]), diags(b[1])
    ea = [d for d in da if d[0] == "error"]
    eb = [d for d in db if d[0] == "error"]
    both = f"cresc:\n{a[1][:800]}\ncrescc:\n{b[1][:800]}"
    if bool(ea) != bool(eb):
        if ea:
            return [finding("verdict", f"only cresc rejects [{ea[0][3]}]", both)]
        return [finding("verdict", f"only crescc rejects [{eb[0][3]}]", both)]
    if a[1] == b[1]:
        return []
    if not ea:
        wa = [d for d in da if d[0] == "warning"]
        wb = [d for d in db if d[0] == "warning"]
        rule = next((x[3] for x, y in zip(wa + [None] * len(wb), wb + [None] * len(wa)) if x != y and x), None) \
            or next((y[3] for y in wb), "?")
        return [finding("warning", f"[{rule}]", both)]
    if ea[0][1:4] != eb[0][1:4]:
        if ea[0][3] != eb[0][3]:
            return [finding("message", f"first error [{ea[0][3]}] in cresc, [{eb[0][3]}] in crescc", both)]
        return [finding("message", f"first error [{ea[0][3]}] at another position", both)]
    if [d[1:4] for d in ea] != [d[1:4] for d in eb]:
        pair = next(((x, y) for x, y in zip(ea, eb) if x[1:4] != y[1:4]), None)
        if pair:
            sig = f"later error [{pair[0][3]}] in cresc, [{pair[1][3]}] in crescc"
        elif len(ea) > len(eb):
            sig = f"later error [{ea[len(eb)][3]}] only in cresc"
        else:
            sig = f"later error [{eb[len(ea)][3]}] only in crescc"
        return [finding("message", sig, both, question=not strict)]
    pair = next(((x, y) for x, y in zip(da, db) if x != y), None)
    rule = pair[0][3] if pair else "?"
    return [finding("message", f"text of [{rule}]", both)]


def examine(tools, path, work, level, runs):
    """All findings for the file at path. level "syntax": only parser and formatter; runs: also
    run the program if both compilers accept it."""
    out = []
    path = str(path)
    work = Path(work)

    # Syntax: beide Parser, Fehlererholung, Formatierer
    plain = tools.steady([tools.exe, "ast", SYMBOLS, path])
    c = crash_of(plain)
    if c:
        out.append(finding("crash" if c != "hang" else "hang", f"crescc ast: {c}", tail(plain)))
        return out
    ptext = plain[1] + plain[2]
    errors = ERROR_LINE.findall(ptext)
    parses = not errors
    tools.stats["parses" if parses else "syntax error"] += 1
    if tools.cresc:
        other = tools.steady([tools.cresc, "ast", SYMBOLS, path])
        c = crash_of(other)
        if c:
            out.append(finding("crash" if c != "hang" else "hang", f"cresc ast: {c}", tail(other)))
        elif other[1] + other[2] != ptext:
            oerrors = ERROR_LINE.findall(other[1] + other[2])
            if bool(oerrors) != bool(errors):
                sig = "only cresc reports a syntax error" if oerrors else "only crescc reports a syntax error"
            elif errors:
                sig = "first syntax error differs"
            else:
                sig = "tree differs"
            out.append(finding("ast", sig, f"cresc:\n{(oerrors or [''])[0]}\ncrescc:\n{(errors or [''])[0]}"))
    rec = tools.steady([tools.exe, "ast", SYMBOLS, path], extra={"CRES_RECOVER": "1"})
    c = crash_of(rec)
    if c:
        out.append(finding("crash" if c != "hang" else "hang", f"crescc ast with recovery: {c}", tail(rec)))
    else:
        rtext = rec[1] + rec[2]
        if parses and rtext != ptext:
            out.append(finding("recover", "tree differs for a file that parses"))
        elif not parses:
            rerrors = ERROR_LINE.findall(rtext)
            if not rerrors or rerrors[0] != errors[0]:
                out.append(finding("recover", "first error differs", f"plain: {errors[0]}\nrecovering: {(rerrors or ['none'])[0]}"))
    fdir = work / "fmt"
    fdir.mkdir(exist_ok=True)
    copy = fdir / Path(path).name
    original = Path(path).read_bytes()
    copy.write_bytes(original)
    f1 = tools.steady([tools.exe, "fmt", str(copy)])
    c = crash_of(f1, ok=(0, 1))
    if c:
        out.append(finding("crash" if c != "hang" else "hang", f"crescc fmt: {c}", tail(f1)))
    elif f1[0] == 1:
        if copy.read_bytes() != original:
            out.append(finding("fmt", "fails and changes the file", tail(f1)))
        elif parses:
            out.append(finding("fmt", "refuses a file that parses", tail(f1)))
    else:
        once = copy.read_bytes()
        if parses:
            after = tools.steady([tools.exe, "ast", SYMBOLS, str(copy)])
            if unplaced(after[1] + after[2]) != unplaced(ptext):
                out.append(finding("fmt", "changes the syntax tree"))
        f2 = tools.steady([tools.exe, "fmt", str(copy)])
        if f2[0] != 0 or copy.read_bytes() != once:
            out.append(finding("fmt", "not idempotent", tail(f2)))
    if level == "syntax":
        return out
    tools.stats["checked"] += 1

    # Prüfung: Urteil und Meldungen
    b = tools.steady([tools.exe, "diagnose", tools.std, path])
    cb = crash_of(b)
    if cb:
        out.append(finding("crash" if cb != "hang" else "hang", f"crescc diagnose: {cb}", tail(b)))
    a = None
    ca = None
    if tools.cresc:
        a = tools.steady([tools.cresc, "diagnose", tools.std, path])
        ca = crash_of(a)
        if ca:
            out.append(finding("crash" if ca != "hang" else "hang", f"cresc diagnose: {ca}", tail(a)))
    if tools.asan:
        s = tools.run([tools.asan, "diagnose", tools.std, path], timeout=12 * TIMEOUT)
        cs = crash_of(s)
        if cs:
            out.append(finding("asan", f"crescc diagnose under the sanitizers: {cs}", tail(s, 3000)))
    if cb or ca or a is None:
        return out
    out += compare_diagnose(a, b, tools.strict)
    accepted = not any(d[0] == "error" for d in diags(a[1]) + diags(b[1]))
    tools.stats["accepted" if accepted else "rejected"] += 1
    if not accepted:
        first = next((d for d in diags(b[1]) if d[0] == "error"), None)
        tools.stats["rejected by the parser" if first and first[3] == "Syntax" else "rejected by the checker"] += 1
    if not (runs and tools.run_programs and accepted):
        return out
    tools.stats["run"] += 1

    # Lauf: cresc gegen cresi, beide Modi
    for rel in ((), ("--release",)):
        mode = "release" if rel else "debug"
        ra = tools.steady([tools.cresc, "run", *rel, path], cwd=work)
        rb = tools.steady([tools.exe, "run", "--interp", *rel, path], cwd=work)
        if ra[0] == "timeout" and rb[0] == "timeout":
            out.append(finding("endless", "both interpreters run longer than the limit", question=not tools.strict))
            break
        if ra[0] == "timeout" or rb[0] == "timeout":
            who = "cresc run" if ra[0] == "timeout" else "cresi"
            out.append(finding("hang", f"{who} ({mode}), the other ends", f"cresc: {tail(ra)}\ncresi: {tail(rb)}"))
            break
        crashed = False
        for who, r in (("cresc run", ra), ("cresi", rb)):
            c = program_crash(r)
            if c:
                out.append(finding("crash", f"{who}: {c}", tail(r, 1500)))
                crashed = True
        if crashed:
            break
        # Fehler und Warnungen des Übersetzers stehen in cresc und crescc in verschiedener Form
        ea, eb = rejected(ra), rejected(rb)
        if ea and eb:
            if ea != eb:
                out.append(finding("run", f"errors of the compiler ({mode})", f"cresc: {tail(ra)}\ncresi: {tail(rb)}"))
                break
            continue
        ra, rb = ((r[0], r[1], without_warnings(r[2])) for r in (ra, rb))
        if ra != rb:
            part = "exit code" if ra[0] != rb[0] else "output" if ra[1] != rb[1] else "error output"
            if part == "exit code":
                part += f" {code_text(ra[0])} in cresc, {code_text(rb[0])} in cresi"
            out.append(finding("run", f"{part} ({mode})", f"cresc: {tail(ra)}\ncresi: {tail(rb)}"))
            break
    return out


def examine_text(tools, name, text, level, runs):
    work = tempfile.mkdtemp(prefix="fuzz-mut-")
    try:
        path = Path(work) / name
        path.write_text(text, encoding="utf-8", newline="")
        return examine(tools, path, work, level, runs)
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------- main

def key_of(f):
    return f"{f.kind}: {f.sig}"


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

    seed = int(opt("--seed", "1"))
    exe = Path(opt("--exe", str(DEFAULT_EXE))).resolve()
    cresc = opt("--cresc", str(DEFAULT_CRESC))
    asan = opt("--asan", "")
    groups = opt("--sources", "tests,bench,compiler").split(",")
    tools = Tools(exe, Path(cresc).resolve() if cresc and Path(cresc).exists() else None,
                  Path(asan).resolve() if asan else None, not flag("--no-run"), flag("--strict"))
    one_file = opt("--file", None)
    expect = opt("--expect", None)
    if one_file is not None:
        src = Path(one_file).resolve()
        found = examine_text(tools, src.name, src.read_bytes().decode("utf-8").replace("\r\n", "\n"),
                             "full", True)
        for f in found:
            print(key_of(f) + (" (question)" if f.question else ""))
            if expect is None and f.detail:
                print("  " + f.detail.replace("\n", "\n  "))
        if expect is not None:
            return 0 if any(key_of(f) == expect for f in found) else 1
        return 1 if any(not f.question for f in found) else 0
    sources = source_files(groups)
    show = opt("--show", None)
    if show is not None:
        m = mutant(sources, seed, int(show))
        if m is None:
            sys.exit("no mutant for this number")
        sys.stdout.write(m[3])
        return 0
    if not exe.is_file():
        sys.exit(f"{exe} was not found. Build crescc with the bootstrap script first.")
    n = int(opt("--n", "1000"))
    first = int(opt("--first", "0"))
    jobs = int(opt("-j", str(max(1, min(16, os.cpu_count() or 4)))))
    keep = Path(opt("--keep", str(HERE / "build" / "fuzz" / "mut"))).resolve()
    max_time = float(opt("--max-time", "0"))
    reduce_found = not flag("--no-reduce")
    verbose = flag("-v")
    if argv:
        sys.exit(f"unknown arguments: {argv}")
    started = time.monotonic()
    deadline = started + max_time if max_time > 0 else None

    def one(k):
        if deadline is not None and time.monotonic() > deadline:
            return k, None, "skipped"
        m = mutant(sources, seed, k)
        if m is None:
            return k, None, "none"
        group, src, op, text = m
        level = "syntax" if group == "compiler" else "full"
        return k, m, examine_text(tools, src.name, text, level, runnable(src))

    groups_found = {}                        # Schlüssel -> [(Tokens, k, Mutant, Befund)]
    questions = collections.Counter()
    kinds = collections.Counter()
    done = skipped = empty = 0
    with ThreadPoolExecutor(jobs) as pool:
        for k, m, found in pool.map(one, range(first, first + n)):
            if found == "skipped":
                skipped += 1
                continue
            if found == "none":
                empty += 1
                continue
            done += 1
            if done % 1000 == 0:
                print(f"{done} mutants checked ({time.monotonic() - started:.0f} s), "
                      f"{len(groups_found)} kinds of findings", flush=True)
            for f in found:
                if f.question:
                    questions[key_of(f)] += 1
                    continue
                kinds[f.kind] += 1
                if key_of(f) not in groups_found:
                    # at once, so that a run that is stopped still names the mutant (--first K --n 1)
                    print(f"first of its kind: mutant {k} ({m[2]} in {m[1].relative_to(ROOT).as_posix()}): {key_of(f)}", flush=True)
                groups_found.setdefault(key_of(f), []).append((len(m[3]), k, m, f))
                if verbose:
                    print(f"mutant {k} ({m[2]} in {m[1].relative_to(ROOT).as_posix()}): {key_of(f)}", flush=True)

    # je Gruppe den kleinsten Mutanten verkleinern und ablegen
    if groups_found:
        if keep.exists():
            shutil.rmtree(keep, ignore_errors=True)
        keep.mkdir(parents=True, exist_ok=True)

    def settle(item):
        number, (key, members) = item
        members.sort(key=lambda t: (t[0], t[1]))
        size, k, (group, src, op, text), f = members[0]
        level = "syntax" if group == "compiler" else "full"
        runs = runnable(src)
        small = text
        if reduce_found:
            def still(candidate):
                return any(key_of(x) == key for x in examine_text(tools, src.name, candidate, level, runs))
            if still(text):
                small = red.reduce_text(text, still, 180)
            else:
                key_note = " (did not show again)"
                key = key + key_note
        d = keep / f"f{number:03d}"
        d.mkdir(parents=True, exist_ok=True)
        (d / src.name).write_text(small, encoding="utf-8", newline="")
        (d / ("unreduced_" + src.name)).write_text(text, encoding="utf-8", newline="")
        note = [key, f"{len(members)} mutants, first: seed {seed}, mutant {k}, operation {op}, "
                     f"source {src.relative_to(ROOT).as_posix()}",
                f"again: python cres-compiler/fuzz_mut.py --file {(d / src.name).relative_to(ROOT).as_posix()}",
                "", f.detail]
        (d / "finding.txt").write_text("\n".join(note) + "\n", encoding="utf-8")
        return key, len(members), d, [t[1] for t in members[:8]]

    settled = []
    if groups_found:
        with ThreadPoolExecutor(max(1, jobs // 2)) as pool:
            settled = list(pool.map(settle, enumerate(sorted(groups_found.items()), start=1)))
    for key, count, d, ks in sorted(settled, key=lambda s: -s[1]):
        print(f"{count:6}  {key}\n        {d.relative_to(ROOT).as_posix()}  (mutants {', '.join(map(str, ks))})")
    for key, count in questions.most_common():
        print(f"{count:6}  question  {key}")
    total = sum(kinds.values())
    per = ", ".join(f"{kind} {c}" for kind, c in sorted(kinds.items())) or "none"
    rest = f"; {skipped} not started (--max-time {max_time:g} s)" if skipped else ""
    tools_used = "crescc" + (", cresc" if tools.cresc else " (cresc not found: no cross-check)") + (", crescc under the sanitizers" if tools.asan else "")
    st = tools.stats
    print(f"of {done} mutants {st['parses']} parse; of {st['checked']} checked {st['accepted']} are accepted, "
          f"{st['rejected by the parser']} rejected by the parser and {st['rejected by the checker']} by the checker; "
          f"{st['run']} ran in both interpreters")
    print(f"{done} mutants (seed {seed}, from {first}; {tools_used}) in {time.monotonic() - started:.0f} s: "
          f"{total} findings in {len(groups_found)} groups ({per}); {sum(questions.values())} questions{rest}")
    return 1 if groups_found else 0


if __name__ == "__main__":
    sys.exit(main())
