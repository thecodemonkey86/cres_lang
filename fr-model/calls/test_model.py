"""Checks of the reference model of overload resolution and type inference (M69).

Run:  python -X utf8 fr-model/calls/test_model.py

  (a) crosscheck.txt: what two independent readers of the specification expected for 150 and 120 cases of the table
  (b) the examples of R-4.44, R-7.17, R-7.28 and R-10.18, as cases of the table
  (c) no order counts: the variants in another order, and the arguments together with their parameters
  (d) every open question has a case that depends on it, and the smallest of them are the ones in the catalog
  (e) what a program prints about a call, for a few values
  (f) every statement id that the model and the table cite exists in the catalog, in both languages
"""

import itertools
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "fr-model"))

from calls import model, table  # noqa: E402
from calls.table import Case, parse, show  # noqa: E402

CATALOGS = [os.path.join(ROOT, f"Cres Rule Catalog{lang}.md") for lang in ("", ".de")]

failures, done = [], {}


def check(part, name, got, want):
    done[part] = done.get(part, 0) + 1
    if got != want:
        failures.append(f"({part}) {name}: {got}, expected {want}")


def answer(case, readings=()):
    """`ok 2 T=i64`, `ok 1` or the name of the reason"""
    m = model.judge(case, readings)
    if m[0] != "ok":
        return m[0]
    named = any(table.has_param(p) for _, p, _ in case.params(m[1]))
    return f"ok {m[1] + 1}" + (f" T={show(m[2])}" if named else "")


# ---- (a)

def crosscheck():
    for ln in open(os.path.join(HERE, "crosscheck.txt"), encoding="utf-8"):
        if ln.startswith("#") or not ln.strip():
            continue
        cid, want = ln.rstrip("\n").split(None, 1)
        want, _, other = want.partition("  ! ")
        check("a", cid, answer(parse(cid)), other.split(":")[0] if other else want)


# ---- (b)

EXAMPLES = """
R-7.17  static/lit/i32+i64                 ok 1
R-7.17  static/i8/i32+i64                  ok 1
R-7.17  static/lit/i64+f64                 ambiguous
R-7.17  static/circle/shape+circle         ok 2
R-7.17  static/lit/hash+i32q               ok 1
R-7.17  static/lit/hash+i64                ok 2
R-7.17  static/lit/eq64                    type
R-7.17  static/v32/s32+v32                 ok 2
R-7.17  static/list/v32+v64                ok 1
R-7.17  static/listbig/v32+v64             ok 2
R-7.17  static/empty/v32+v64               ambiguous
R-7.17  static/cond/ui8+str                ok 1
R-7.17  static/condbig/ui8+str             none
R-7.17  static/circle/T+shape              ok 1 T=Circle
R-7.17  static/circle/T+circle             ok 2
R-7.17  static/null/i32q+str               ok 1
R-7.17  static/circle/Tnew+Tcmp            ok 1 T=Circle
R-7.17  static/circle/Tcmp+drawn           ok 2
R-7.17  static/lit/Tnew+str                bound
R-7.17  static/h-own/mut:circle+shape      ok 2
R-7.17  static/h-mut/circle+mut:shape      ok 2
R-7.17  static/h-own/mut:circle+str        marker
R-7.17  static/h-lent/own:circle+shape     ok 2
R-7.17  static/h-shared/own:circle+shape   ok 2
R-7.17  static/h-own/weak:circle+shape     ok 2
R-7.17  static/h-weak/circle+weak:shape    ok 2
R-7.17  static/h-choice/weak:circle+shape  ok 2
R-7.17  static/h-lambda/own:fn32+T         ok 2 T=Func<i32>
R-7.17  body/str/T+str                     ok 2
R-7.17  body/tx/T+str                      ok 1 T=T
R-7.17  given/i64/T+i64                    ambiguous
R-10.18 static/lamstr/fn32+fnstr           ok 2
R-10.18 static/lam/fn32+fn64               ambiguous
R-10.18 static/lamvoid/Tfn+fnvoid          ok 2
R-4.44  static/i8,i64/T.T                  infer
R-4.44  static/i8,v32/T.Tv                 ok 1 T=i32
R-4.44  static/v32,i8/Tv.T                 ok 1 T=i32
R-4.44  static/i8,list/T.Tv                ok 1 T=i8
R-4.44  static/i8,listbig/T.Tv             type
R-4.44  static/lit,big/T.T                 ok 1 T=i64
R-4.44  static/lit,litf/T.T                ok 1 T=f64
R-4.44  static/i64,lit/T.T                 ok 1 T=i64
R-4.44  static/listf/Tv                    ok 1 T=f64
R-4.44  static/list/T                      ok 1 T=i32[]
R-4.44  static/lamblock,i64/Tfn.T          type
R-4.44  static/lam,i64/Tfn.T               ok 1 T=i64
R-4.44  static/null/T                      infer
R-7.28  static/h-shared/T                  ok 1 T=Circle
R-7.28  static/h-shared/own:T              ok 1 T=shared Circle
R-7.28  static/h-shared/own:Tq             ok 1 T=shared Circle
R-7.28  static/h-vecshared/Tv              ok 1 T=shared Circle
R-7.28  static/feed/Tsrc                   ok 1 T=i32
R-7.28  static/dual/Tsrc                   infer
R-7.28  static/lam/T                       ok 1 T=Func<i32>
R-7.28  static/lamvoid/Tfn                 infer
R-7.28  static/lamin/Tfin                  ok 1 T=i32
R-4.40  static/i32q/i64q                   ok 1
R-4.40  static/circleq/shapeq              ok 1
R-7.17  static/empty/Tv+s32                ok 2
R-7.17  static/slice/T+s32q                ok 2
R-7.17  static/slice/T                     bound
R-4.44  static/i8,cond/T.T                 ok 1 T=i8
R-4.44  static/i8,condbig/T.T              type
R-4.44  static/i8,condnull/T.Tq            infer
R-4.44  static/i32/Teq                     ok 1 T=i32
R-4.44  static/str/Tord                    ok 1 T=string
R-4.44  static/bool/Teq                    ok 1 T=bool
R-4.44  static/bool/Tord                   infer
R-4.44  static/lit,i8/Teq.T                ok 1 T=i32
R-4.44  static/list/Tveq                   ok 1 T=i32
R-4.44  static/shape,h-shared/T.T          infer
R-7.28  static/h-own,h-shared/T.T          ok 1 T=Circle
R-7.28  static/h-vecshared,h-shared/Tv.T   ok 1 T=shared Circle
R-7.28  static/h-sharedq/shared:T          ok 1 T=Circle?
R-7.28  static/h-sharedq/weak:T            type
R-7.28  static/h-sharedq/weak:Tq           ok 1 T=Circle
R-7.28  static/circleq/Tq                  ok 1 T=Circle
R-4.44  static/pairll/Tpp                  ok 1 T=i64
R-4.44  static/pairlb/Tpp                  infer
R-4.44  static/pairbl/Tpp                  infer
R-4.44  static/pairnull/Tpq                ok 1 T=i64
R-4.44  static/l-pnulln/Tvp                ok 1 T=i64
R-4.44  static/f-pnulln/Tfpv               ok 1 T=i64
R-4.44  static/pairnull,tupq/T.T           ok 1 T=(i64, string?)
R-7.17  static/lit,lit/T.hash+hash.i32     ambiguous
R-7.17  static/lit,lit/hash.i32+eq32.i64   ok 1
R-7.17  static/list/T+Tv                   ambiguous
R-7.17  static/listn/v64+a64               ambiguous
R-7.17  static/h-vecshared,h-own/Tv.T      ok 1 T=shared Circle
R-7.17  static/h-vecshared,h-lent/Tv.T     marker
R-7.17  where/lit/i32+i64                  ok 2
R-7.17  holds/lit/i32+i64                  ok 1
R-7.17  where/lit/i32                      bound
R-7.24  bound/tx/Teq                       ok 1 T=T
R-7.24  bound/tx/hash                      type
R-7.17  static/elsenull/ui8+str            ok 1
R-7.17  static/condnull/ui8+str            none
R-6.18  static/elsenone/i32                type
R-6.18  static/elsenone/i32+str            none
R-6.18  static/elsenone/T                  type
R-6.18  static/elseobj/shape               ok 1
R-6.18  static/elseobjq/shape              type
R-6.18  static/elseobjq/shapeq             ok 1
R-6.18  static/elsedrawn/drawn             ok 1
R-6.18  static/elsedrawn/circle            type
R-6.18  static/elsewide/i64                type
R-4.44  bound/tx/Uord                      ok 1 T=T
R-4.44  bound/tx/Ueq                       ok 1 T=T
R-4.44  bound/tq/Ueqq                      ok 1 T=T
R-4.44  bound/tq/Ueq                       type
R-4.44  body/tx/Ueq                        infer
R-4.44  body/tv/Uv                         ok 1 T=T
R-4.44  bound/lit/Ueq                      ok 1 T=i32
R-4.44  static/p-null/Tpvq                 ok 1 T=i32
R-4.44  static/p-dual/Tps                  ok 1 T=i32
R-4.44  static/p-nestl/Tpp2                ok 1 T=i64
R-4.44  static/p-lamn/Tpf                  ok 1 T=i64
R-4.44  static/pair/Tpv                    type
R-4.44  static/f-list,i8/Tfv.T             ok 1 T=i8
R-4.44  static/f-listn,i8/Tfv.T            ok 1 T=i64
R-4.44  static/f-pairn/Tfp                 infer
R-4.44  static/l-null,i8/Tvq.T             ok 1 T=i8
R-4.44  static/l-nulln/Tvq                 ok 1 T=i64
R-4.44  static/l-nullfirst/Tvq             infer
R-7.17  bound/tx/Tq+Ueq                    ok 2 T=T
R-7.17  bound/tx/T+U                       ok 1 T=T
R-7.13  above/h-own/circle+own:circle      ok 2
R-7.13  above/h-own/own:circle+circle      ok 2
R-7.13  above/h-own/circle+mut:circle      marker
R-7.13  above/h-lent/circle+own:circle     marker
R-7.13  above/h-own/circle+own:shape       ok 1
R-7.13  above/circle/T+Tneed               ok 2 T=Circle
R-7.13  above/h-own/circle+own:circle+shape ok 2
"""


def examples():
    for ln in EXAMPLES.strip().splitlines():
        rule, cid, want = ln.split(None, 2)
        check("b", f"{cid} ({rule})", answer(parse(cid)), want)


# ---- (c)

def orders(count=3000):
    rnd = random.Random(690)
    cases = [c for cs in table.all_cases("push").values() for c in cs]
    for c in rnd.sample([c for c in cases if len(c.variants) > 1 and c.call not in ("hidden", "above", "inherited", "imported", "where", "holds")], count):
        kind, *rest = model.judge(c)
        for order in itertools.permutations(range(len(c.variants))):
            k2, *rest2 = model.judge(Case(c.call, c.args, [c.variants[i] for i in order]))
            same = k2 == kind and (kind != "ok" or (order[rest2[0]], rest2[1]) == tuple(rest))
            check("c", f"{c.id} with the variants {order}", same, True)
    for c in rnd.sample([c for c in cases if len(c.args) > 1], count):
        check("c", f"{c.id} mirrored", answer(c.mirror()), answer(c))


# ---- (d)

QUESTIONS = {}                      # reading -> (smallest case, answer today, answer with the reading)


def questions():
    check("d", "questions", sorted(QUESTIONS), sorted(model.READINGS))
    for catalog in CATALOGS:
        asked = set(re.findall(r"^\| (F-\d+) \|", open(catalog, encoding="utf-8").read(), re.M))
        for name, text in model.READINGS.items():
            check("d", f"{name}: its question is in {os.path.basename(catalog)}", text.split(":")[0] in asked, True)
    for name, (cid, today, other) in QUESTIONS.items():
        check("d", f"{name}: {cid} today", answer(parse(cid)), today)
        check("d", f"{name}: {cid} with the reading", answer(parse(cid), [name]), other)
        check("d", f"{name}: {cid} depends on it", name in model.depends(parse(cid)), True)


# ---- (e)

PRINTED = """
static/i8/i64+T                2 5
static/i8/i64+str              1 5
static/f64/f64+str             1 2.25
static/lit/f64+str             1 0.5
static/listbig/v64+str         1 [ 1 3000000000 ]
static/pair/p64+str            1 (1 a)
static/circle/shape+str        1 Circle
static/null/i32q+str           1 null
static/lit/hash+str            1
static/lit/eq32+str            1 true
static/lamn/fn64+str           1 9
static/lamvoid/fnvoid+str      1 done
static/i64,lit/T.T             1 9 1
static/circle/T+str            1
static/elsenull/ui8+str        1 1
static/slice/T+s32q            2 [ 1 ]
static/i8,cond/T.T             1 5 1
where/lit/i32+i64              2 1
ctor/str/i64+str               2 s
"""


def printed():
    for ln in PRINTED.strip().splitlines():
        cid, want = ln.split(None, 1)
        m = model.judge(parse(cid))
        check("e", cid, m[0] == "ok" and table.line_of(parse(cid), *m[1:]), want.strip())


# ---- (f)

def statements():
    cited = set()
    for name in ("model.py", "table.py"):
        cited |= set(re.findall(r"R-\d+\.\d+/[a-z]+", open(os.path.join(HERE, name), encoding="utf-8").read()))
    check("f", "statements are cited", len(cited) > 8, True)
    for catalog in CATALOGS:
        known = set(re.findall(r"^\| (R-\d+\.\d+/[a-z]+) \|", open(catalog, encoding="utf-8").read(), re.M))
        for x in sorted(cited):
            check("f", f"{x} in {os.path.basename(catalog)}", x in known, True)


def main():
    crosscheck()
    examples()
    orders()
    questions()
    printed()
    statements()
    for f in failures[:40]:
        print(f)
    print(f"calls model: {', '.join(f'({k}) {n}' for k, n in sorted(done.items()))} checks, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
