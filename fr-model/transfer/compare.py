"""Both checkers and the check in Lean against the reference model of transferability, on random programs (M68, M71,
R-16.7).

  python -X utf8 fr-model/transfer/compare.py --count 1000
      --kind closed|generic|growing    one kind of programs (default: every kind, --count programs each)
      --first N                        seed of the first program (default 0)
      --impls cresc,crescc             the checkers, "" for none; --cresc EXE, --crescc EXE and --std DIR name other
                                       builds
      --lean                           the verdict of transfer-lean too (fr-model/lean, after `lake build`)
      --table                          Lean against the model on the checked types of the decision table (table.py)
                                       instead of random programs; the checkers see them in combos.py --transfer
      --limit S                        seconds for one program in one checker (default 120); more is a deviation
      --jobs N                         processes
      --keep DIR                       keep the programs with a deviation there (default: a temporary folder)
      --show SEED --kind KIND          print one program with the verdicts of the model

Every checked type gets one of these results:

  same           model and checkers agree
  approximation  the checkers reject for a reason that section 24z of the design decisions names: a type that grows
                 without end (its cut rest must be transferable, and behind `shared` it counts as not copyable), or a
                 constraint that names another type parameter
  open           more types than the model follows
  DEVIATION      anything else: a wrong acceptance, a rejection without a reason, two checkers that disagree, an
                 error at another place

What Lean says is proven, so the rules for it are not the same. `accepted` (transfer_sound) and `refuted`
(refute_sound, transfer_complete) must fit the model, whether types grow or not. `rejected` is an approximation: the type
has type parameters of the asking class, it grows, or a class below it leaves a type parameter open. Two checkers that
accept such a type are right if the model does. `exact` counts the types that fulfil the preconditions of
transfer_complete: closed, not growing, every class below them determined. For them Lean decides the rule itself.

Exit code 0: no deviation, 1: deviations, 2: the tool could not run.
"""

import argparse
import collections
import os
import random
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "fr-model"))

from transfer import model, table  # noqa: E402
from transfer.programs import KINDS, Query  # noqa: E402
from transfer.terms import HELPERS, USING, query, show  # noqa: E402
from transfer.to_json import to_json  # noqa: E402


def text(p, queries):
    """(program text, line of the first query)"""
    lines = USING + HELPERS + p.text()
    first = len(lines) + 1
    lines += [query(p, f"Q{i}", "bound", q.type, q.params, q.where) for i, q in enumerate(queries)]
    return "\n".join(lines + ["i32 main(string[] args) { return 0; }"]) + "\n", first


def command(impl, tools, path):
    return [tools["cresc"], "check", path] if impl == "cresc" else [tools["crescc"], "diagnose", tools["std"], path]


def rejected(impl, tools, path, first, count):
    """(numbers of the rejected queries, output if there is an error elsewhere or a crash)"""
    try:
        r = subprocess.run(command(impl, tools, path), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=tools["limit"])
    except subprocess.TimeoutExpired:
        return None, [f"no answer within {tools['limit']} s"]
    out, no, other = r.stdout + r.stderr, set(), []
    for ln in out.splitlines():
        m = re.search(r"(?:^|\.cres:|\s)(\d+):(\d+)\b", ln)
        if not m or not re.search(r"R-\d|[Ee]rror|Fehler", ln):
            continue
        n = int(m.group(1)) - first
        if 0 <= n < count and "R-7.26" in ln:
            no.add(n)
        else:
            other.append(ln)
    if r.returncode != 0 and not no and not other:
        other.append(f"exit code {r.returncode}: {out.strip()[-300:]}")
    return no, other


class Verdicts:
    """the model's answers for one program, with more and more types while the model does not find one that must not
    cross"""

    # types for a type parameter of the asking class, for one that a head leaves open, and for each of several
    STEPS = (200, 60, 40), (600, 300, 200), (2000, 1200, 600)

    def __init__(self, p, queries, seed):
        self.p, self.queries, self.seed, self.judges = p, queries, seed, {}

    def answer(self, q, step):
        most, free, few = self.STEPS[step]
        if step not in self.judges:
            types = model.candidates(self.p, [x.type for x in self.queries], most, random.Random(self.seed), step > 0)
            self.judges[step] = model.Judge(self.p, types, free, most=2000)
        return self.judges[step].answer(q.type, q.params, few)


def answer(v, q):
    """the model's answer for one checked type, None if there are more types than it follows"""
    try:
        for step in range(len(v.STEPS)):
            a = v.answer(q, step)
            if not a.ok or a.grown == model.OPEN:
                break
        return a
    except (model.TooLarge, RecursionError):
        return None


def lean_words(exe, steps, p, queries, path):
    """what transfer-lean says about every checked type: accepted, refuted, rejected or open, with + if the type
    fulfils the preconditions of transfer_complete"""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(to_json(p, [(q.type, q.params) for q in queries]) + "\n")
    r = subprocess.run([exe, path, str(steps)], capture_output=True, text=True, encoding="utf-8", timeout=600)
    words = r.stdout.split()
    if r.returncode != 0 or len(words) != len(queries) or set(words) - {w + e for w in LEAN for e in ("", "+")}:
        sys.exit(f"transfer-lean: exit code {r.returncode}, {r.stdout[:300]!r} {r.stderr[:300]!r}")
    return words


LEAN = ("accepted", "refuted", "rejected", "open")


def judge_lean(a, word):
    """(result, text) for the verdict of Lean on one checked type; a: the model's answer"""
    exact, word = word.endswith("+"), word.rstrip("+")
    note = ", exact" * exact
    if exact and word not in ("accepted", "refuted"):
        return "DEVIATION", f"Lean: {word}, although the type is closed, does not grow and is determined"
    if a is None:
        return "open", ""
    strict = a.ok or a.why == model.LOOSE
    if word == "accepted":
        return ("same", "accepted" + note) if strict else ("DEVIATION", "Lean accepts, model: " + model.explain(a))
    if not strict:
        return ("same", "rejected" + note) if word != "open" else ("open", "Lean")
    if word == "refuted":
        return ("open", "Lean refutes where the model stops at a growing type") if a.grown else \
            ("DEVIATION", "Lean refutes, model: " + model.explain(a))
    return ("open", "Lean") if word == "open" else ("approximation", "growing type" if a.grown else "open type parameter")


def judge(a, no):
    """(result, text) for one checked type; a: the model's answer, no: the checkers that reject it"""
    if a is None:
        return "open", ""
    if no and not all(no.values()) and any(no.values()):
        return "DEVIATION", "the checkers disagree, model: " + model.explain(a)
    rejects = any(no.values())
    if a.ok:
        if not rejects:
            return "same", "accepted"
        if a.grown:
            return "approximation", "growing type" + ", its rest is transferable" * (a.grown == model.WHOLE)
        return "DEVIATION", "rejected, model: " + model.explain(a)
    if a.why == model.LOOSE:
        return ("approximation", "constraint with another type parameter") if rejects else ("same", "accepted")
    if not rejects:
        return "DEVIATION", "accepted, model: " + model.explain(a)
    return "same", "rejected"


def one(job):
    """[(seed, who, result, text)] for one program; who: the checkers or Lean"""
    kind, seed, impls, tools, folder = job
    p, queries = KINDS[kind](random.Random(seed))
    if not queries:
        return []
    program, first = text(p, queries)
    path = os.path.join(folder, f"{kind}{seed}.cres")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(program)
    out, got, files = [], {}, [path]
    checkers = [impl for impl in impls if impl != "lean"]
    for impl in checkers:
        got[impl], other = rejected(impl, tools, path, first, len(queries))
        if other:
            what = "" if got[impl] is None else "error at another place: "
            out.append((seed, CHECKERS, "DEVIATION", f"{impl}: {what}{other[0]}"))
    # a checker without an answer says nothing about the single types
    checkers = [impl for impl in checkers if got[impl] is not None]
    if "lean" in impls:
        files.append(path[:-len("cres")] + "jsonl")
        words = lean_words(tools["lean"], STEPS, p, queries, files[-1])
    v = Verdicts(p, queries, seed)
    for i, q in enumerate(queries):
        a = answer(v, q)
        found = [(CHECKERS, judge(a, {impl: i in got[impl] for impl in checkers}))] if checkers else []
        found += [("Lean", judge_lean(a, words[i]))] if "lean" in impls else []
        for who, (result, why) in found:
            out.append((seed, who, result, why if result != "DEVIATION" else f"Q{i} {asking(q)}: {why}"))
    if all(result != "DEVIATION" for _, _, result, _ in out):
        for f in files:
            os.remove(f)
    return out


CHECKERS = "checkers"
STEPS = 2000    # types that Lean visits for one question


def of_table(job):
    """[(case, who, result, text)] for the cases of one family of the decision table, each type once"""
    k, group, tools, folder = job
    p = table.prelude()
    asked = {}
    for c, _, t in table.add_family(p, "", group):
        params = table.query_params(c)
        asked.setdefault((t, tuple((u, tuple(bounds)) for u, bounds in params)), (c, Query(t, params, False)))
    queries = [q for _, q in asked.values()]
    path = os.path.join(folder, f"table{k}.jsonl")
    words = lean_words(tools["lean"], STEPS, p, queries, path)
    judge_, out = model.Judge(p, model.candidates(p, [q.type for q in queries])), []
    for (c, q), word in zip(asked.values(), words):
        result, why = judge_lean(judge_.answer(q.type, q.params), word)
        out.append((table.case_id(c), "Lean", result, why))
    if all(result != "DEVIATION" for _, _, result, _ in out):
        os.remove(path)
    return out


def asking(q):
    names = ", ".join(x + (" : " + " & ".join(b if isinstance(b, str) else show(b) for b in bs) if bs else "") for x, bs in q.params)
    return show(q.type) + (f" with {names}" if names else "")


def main(args=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=300)
    ap.add_argument("--first", type=int, default=0)
    ap.add_argument("--kind", choices=list(KINDS))
    ap.add_argument("--impls", default="cresc,crescc")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--limit", type=int, default=120)
    ap.add_argument("--lean", nargs="?", const="", metavar="EXE")
    ap.add_argument("--cresc")
    ap.add_argument("--crescc")
    ap.add_argument("--std")
    ap.add_argument("--jobs", type=int, default=max(2, (os.cpu_count() or 4) - 2))
    ap.add_argument("--keep")
    ap.add_argument("--show", type=int)
    a = ap.parse_args(args)
    if a.show is not None:
        p, queries = KINDS[a.kind or "closed"](random.Random(a.show))
        print(text(p, queries)[0])
        v = Verdicts(p, queries, a.show)
        for i, q in enumerate(queries):
            print(f"Q{i} {asking(q)}: {model.explain(v.answer(q, 0))}")
        return 0
    ext = ".exe" if os.name == "nt" else ""
    tools = {"limit": a.limit, "cresc": os.path.abspath(a.cresc or os.path.join(ROOT, "cresc", "target", "debug", "cresc" + ext)),
             "crescc": os.path.abspath(a.crescc or os.path.join(ROOT, "cres-compiler", "build", "crescc" + ext)),
             "lean": os.path.abspath(a.lean or os.path.join(ROOT, "fr-model", "lean", ".lake", "build", "bin", "transfer-lean" + ext)),
             "std": os.path.abspath(a.std or os.path.join(ROOT, "cresc", "std"))}
    impls = [impl for impl in a.impls.split(",") if impl and not a.table] + ["lean"] * (a.lean is not None or a.table)
    for impl in impls:
        if impl not in ("cresc", "crescc", "lean") or not os.path.exists(tools[impl]):
            print(f"not found: {tools.get(impl, impl)}", file=sys.stderr)
            return 2
    folder = os.path.abspath(a.keep or tempfile.mkdtemp(prefix="transfer_"))
    os.makedirs(folder, exist_ok=True)
    failed = 0
    with ProcessPoolExecutor(a.jobs) as ex:
        for kind in ["table"] if a.table else [a.kind] if a.kind else list(KINDS):
            if a.table:
                work, title = of_table, "the decision table"
                cases = [c for c in table.all_cases()[0] if c["use"] == "bound"]
                jobs = [(k, group, tools, folder) for k, group in enumerate(table.families(cases))]
            else:
                work, title = one, f"{a.count} programs from seed {a.first}"
                jobs = [(kind, seed, impls, tools, folder) for seed in range(a.first, a.first + a.count)]
            checkers = [impl for impl in impls if impl != "lean"]
            names = {CHECKERS: ", ".join(checkers), "Lean": "Lean"}
            counts, shown = {who: collections.Counter() for who in [CHECKERS] * bool(checkers) + ["Lean"] * ("lean" in impls)}, 0
            for found in ex.map(work, jobs, chunksize=8):
                for seed, who, result, why in found:
                    counts[who][result if result == "DEVIATION" else f"{result} ({why})" if why else result] += 1
                    if result == "DEVIATION" and shown < 40:
                        shown += 1
                        print(f"{kind} {seed}: {why}", flush=True)
            for who, count in counts.items():
                total, wrong = sum(count.values()), count.pop("DEVIATION", 0)
                failed += wrong
                print(f"{kind}: {title}, {total} verdicts in {names[who]}, {wrong} deviations; "
                      + ", ".join(f"{n} {k}" for k, n in sorted(count.items())), flush=True)
                if not total:
                    print("nothing was compared", file=sys.stderr)
                    return 2
            if not counts:
                print("nothing to compare", file=sys.stderr)
                return 2
    if failed:
        print(f"the programs are in {folder}")
    elif not a.keep:
        os.rmdir(folder)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
