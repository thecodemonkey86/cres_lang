"""Both checkers against the reference model of transferability, on random programs (M68, R-16.7).

  python -X utf8 fr-model/transfer/compare.py --count 1000
      --kind closed|generic|growing    one kind of programs (default: every kind, --count programs each)
      --first N                        seed of the first program (default 0)
      --impls cresc,crescc             the checkers; --cresc EXE, --crescc EXE and --std DIR name other builds
      --jobs N                         processes
      --keep DIR                       keep the programs with a deviation there (default: a temporary folder)
      --show SEED --kind KIND          print one program with the verdicts of the model

Every checked type gets one of these results:

  same           model and checkers agree
  F-56           the model accepts only if `T : Transferable` excludes the types that are not transferable (open
                 question F-56); the checkers reject
  approximation  the checkers reject for a reason that section 24z of the design decisions names: a type that grows
                 without end (its cut rest must be transferable, and behind `shared` it counts as not copyable), or a
                 constraint that names another type parameter
  open           more types than the model follows
  DEVIATION      anything else: a wrong acceptance, a rejection without a reason, two checkers that disagree, an
                 error at another place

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

from transfer import model  # noqa: E402
from transfer.programs import KINDS  # noqa: E402
from transfer.terms import HELPERS, USING, query, show  # noqa: E402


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
    r = subprocess.run(command(impl, tools, path), capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=300)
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

    def answer(self, q, step, head=False):
        most, free, few = self.STEPS[step]
        if step not in self.judges:
            types = model.candidates(self.p, [x.type for x in self.queries], most, random.Random(self.seed), step > 0)
            self.judges[step] = model.Judge(self.p, types, free, most=2000)
        return self.judges[step].answer(q.type, q.params, few, head)


def judge(v, q, no):
    """(result, text) for one checked type; no: the checkers that reject it"""
    try:
        for step in range(len(v.STEPS)):
            a = v.answer(q, step, any(no.values()))
            if not a.ok or a.grown == model.OPEN:
                break
    except (model.TooLarge, RecursionError):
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
    return ("F-56", "") if a.why in (model.ANY, model.HEAD) else ("same", "rejected")


def one(job):
    """[(seed, result, text)] for one program"""
    kind, seed, impls, tools, folder = job
    p, queries = KINDS[kind](random.Random(seed))
    if not queries:
        return []
    program, first = text(p, queries)
    path = os.path.join(folder, f"{kind}{seed}.cres")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(program)
    out, got = [], {}
    for impl in impls:
        got[impl], other = rejected(impl, tools, path, first, len(queries))
        if other:
            out.append((seed, "DEVIATION", f"{impl}: error at another place: {other[0]}"))
    v = Verdicts(p, queries, seed)
    for i, q in enumerate(queries):
        result, why = judge(v, q, {impl: i in got[impl] for impl in impls})
        out.append((seed, result, why if result != "DEVIATION" else f"Q{i} {asking(q)}: {why}"))
    if all(result != "DEVIATION" for _, result, _ in out):
        os.remove(path)
    return out


def asking(q):
    names = ", ".join(x + (" : " + " & ".join(b if isinstance(b, str) else show(b) for b in bs) if bs else "") for x, bs in q.params)
    return show(q.type) + (f" with {names}" if names else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=300)
    ap.add_argument("--first", type=int, default=0)
    ap.add_argument("--kind", choices=list(KINDS))
    ap.add_argument("--impls", default="cresc,crescc")
    ap.add_argument("--cresc")
    ap.add_argument("--crescc")
    ap.add_argument("--std")
    ap.add_argument("--jobs", type=int, default=max(2, (os.cpu_count() or 4) - 2))
    ap.add_argument("--keep")
    ap.add_argument("--show", type=int)
    a = ap.parse_args()
    if a.show is not None:
        p, queries = KINDS[a.kind or "closed"](random.Random(a.show))
        print(text(p, queries)[0])
        v = Verdicts(p, queries, a.show)
        for i, q in enumerate(queries):
            print(f"Q{i} {asking(q)}: {model.explain(v.answer(q, 0))}")
        return 0
    ext = ".exe" if os.name == "nt" else ""
    tools = {"cresc": os.path.abspath(a.cresc or os.path.join(ROOT, "cresc", "target", "debug", "cresc" + ext)),
             "crescc": os.path.abspath(a.crescc or os.path.join(ROOT, "cres-compiler", "build", "crescc" + ext)),
             "std": os.path.abspath(a.std or os.path.join(ROOT, "cresc", "std"))}
    impls = a.impls.split(",")
    for impl in impls:
        if not os.path.exists(tools.get(impl, "")):
            print(f"not found: {tools.get(impl, impl)}", file=sys.stderr)
            return 2
    folder = os.path.abspath(a.keep or tempfile.mkdtemp(prefix="transfer_"))
    os.makedirs(folder, exist_ok=True)
    failed = 0
    with ProcessPoolExecutor(a.jobs) as ex:
        for kind in [a.kind] if a.kind else list(KINDS):
            jobs = [(kind, seed, impls, tools, folder) for seed in range(a.first, a.first + a.count)]
            counts, shown = collections.Counter(), 0
            for found in ex.map(one, jobs, chunksize=8):
                for seed, result, why in found:
                    counts[result if result == "DEVIATION" else f"{result} ({why})" if why else result] += 1
                    if result == "DEVIATION" and shown < 40:
                        shown += 1
                        print(f"{kind} {seed}: {why}", flush=True)
            total, wrong = sum(counts.values()), counts.pop("DEVIATION", 0)
            failed += wrong
            print(f"{kind}: {a.count} programs from seed {a.first}, {total} verdicts in {', '.join(impls)}, {wrong} deviations; "
                  + ", ".join(f"{n} {k}" for k, n in sorted(counts.items())), flush=True)
            if not total:
                print("nothing was compared", file=sys.stderr)
                return 2
    if failed:
        print(f"the programs are in {folder}")
    elif not a.keep:
        os.rmdir(folder)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
