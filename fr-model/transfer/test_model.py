"""Checks of the reference model of transferability (M68).

Run:  python -X utf8 fr-model/transfer/test_model.py

  (a) the 42 programs of the review that led to M68, with the verdicts it asked for
  (b) crosscheck.txt: what an independent reader of the specification expected for 120 cases of the table
  (c) matches() against its definition: every choice of type arguments that makes the head the type, by trying all
  (d) small programs with one answer each: enums, `Map`, notes about `T`, what a head says about `T`, the two readings
  (e) every statement id that the model and the table cite exists in the catalog, in both languages
"""

import itertools
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "fr-model"))

from transfer import model, programs, table  # noqa: E402
from transfer.terms import (COPYABLE, I32, STRING, TRANSFERABLE, Program, array, cls, func, nullable, param,  # noqa: E402
                            params_of, parts, shared, subst, tup, vector, weak)

failures, done = [], {}
U, V, T = param("U"), param("V"), param("T")
BOX, YES = cls("Box"), cls("Yes")


def check(part, name, got, want):
    done[part] = done.get(part, 0) + 1
    if got != want:
        failures.append(f"({part}) {name}: {got}, expected {want}")


def transferable(p, t, params=()):
    """the verdict as a checker has to give it; for growing types see model.py"""
    a = model.Judge(p, model.candidates(p, [t])).answer(t, params)
    return a.ok and a.grown != model.OPEN


# ---- (a)

def below(p, name, head, mixin, **more):
    """a class below head, or one that imports it"""
    p.add(name, **({"imports": [head]} if mixin else {"base": head}), **more)


def start(mixin):
    p = programs.prelude()
    p.add("Base", "mixin" if mixin else "class", params=[("A", [])])
    return p


def pilot():
    n = 0
    for mixin in (False, True):
        kind = "mixin" if mixin else "class"
        for deep in (7, 8, 9):
            for item in (I32, STRING):
                p = start(mixin)
                below(p, "Bad", cls("Base", vector(I32, deep)), mixin, fields=[shared(BOX)])
                check("a", f"{kind}, {deep} levels, {item[1]}", transferable(p, cls("Base", vector(item, deep))), item == STRING)
                n += 1
        check("a", f"{kind}, 8 levels, no class below", transferable(start(mixin), cls("Base", vector(I32, 8))), True)
        n += 1
        for bounds in ([], [cls("Need")]):
            for item in (I32, YES):
                p = start(mixin)
                below(p, "Bad", cls("Base", U), mixin, params=[("U", bounds)], fields=[shared(BOX)])
                check("a", f"{kind}, Bad<U{' : Need' if bounds else ''}>, {item[1]}", transferable(p, cls("Base", item)),
                      bool(bounds) and item == I32)
                n += 1
        for hidden in (True, False):
            p = start(mixin)
            p.add("W", params=[("A", [])])
            if hidden:
                p.add("Bad", base=cls("W", nullable(I32)), fields=[shared(BOX)])
            below(p, "Child", cls("Base", nullable(U)), mixin, params=[("U", [])], fields=[cls("W", U)])
            base = cls("Base", nullable(I32))
            if not hidden:
                check("a", f"{kind}, U?, nothing hidden", transferable(p, base), True)
                n += 1
                continue
            for item in (I32, nullable(I32)):
                child = cls("Child", item)
                check("a", f"{kind}, {item[0]} direct", transferable(p, child), item == I32)
                check("a", f"{kind}, {item[0]} is a Base<i32?>", base in p.supertypes(child), True)
                check("a", f"{kind}, {item[0]} as Base<i32?>", transferable(p, base), False)
                n += 3
            # the same two values, captured by the lambda of a thread: only the rule is another one (R-16.9)
            check("a", f"{kind}, captured", (transferable(p, base), transferable(p, cls("Child", nullable(I32)))), (False, False))
            n += 2
    p = start(False)
    m = model.Model(p, [])
    check("a", "Bad<Yes> meets Need", m.meets(YES, cls("Need")), True)
    check("a", "Bad<i32> does not", m.meets(I32, cls("Need")), False)
    check("a", "number of programs", n + 2, 42)


# ---- (b)

def crosscheck():
    cases = {table.case_id(c): c for c in table.all_cases()[0]}
    lines = [ln for ln in open(os.path.join(HERE, "crosscheck.txt"), encoding="utf-8").read().splitlines()
             if ln and not ln.startswith("#")]
    check("b", "number of cases", len(lines), 120)
    for ln in lines:
        text, _, why = ln.partition("!")
        cid, verdict, *more = text.split()
        ok, rule, name, reason = table.verdicts([[cases[cid]]])[cid]
        got = "accepted" if ok else "rejected"
        if why:
            # the reader accepts, model and checkers reject for the reason that stands behind `!`
            check("b", cid, (verdict, got), ("accepted", "rejected"))
            check("b", cid, "growing" in reason if why.strip() == "growing" else "shared Box" in reason, True)
            continue
        check("b", cid, got, verdict)
        if verdict == "rejected" and got == verdict:
            check("b", cid, [rule] + ([name] if name else []), more[:2] if name else more[:1])


# ---- (c)

def every_choice(head, t, types):
    names = params_of(head)
    return {tuple(zip(names, args)) for args in itertools.product(types, repeat=len(names))
            if subst(head, dict(zip(names, args))) == t}


def matching():
    rnd = random.Random(1)

    def a_type(deep, leaves):
        r = rnd.random()
        if deep == 0 or r < .2:
            return rnd.choice(leaves)
        form = rnd.choice(["nullable", "nullable", "vector", "array", "shared", "weak", "tuple", "class", "func"])
        x = a_type(deep - 1, leaves)
        if form == "nullable":
            return nullable(x)
        if form in ("tuple", "class", "func"):
            y = a_type(deep - 1, leaves)
            return tup(x, y) if form == "tuple" else cls("K", x, y) if form == "class" else func(x, y)
        return array(x, 2) if form == "array" else {"vector": vector, "shared": shared, "weak": weak}[form](x)

    found = 0
    for _ in range(4000):
        head = a_type(2, [U, V, U, I32])
        names = params_of(head)
        if not names:
            continue
        if rnd.random() < .8:
            t = subst(head, {x: a_type(1, [I32, STRING]) for x in "UV"})
        else:
            t = a_type(2, [I32, STRING])
        # nothing but a part of t, with or without `?`, can stand for a type parameter
        types = list(dict.fromkeys(y for x in all_parts(t) for y in (x, nullable(x), model.not_null(x))))
        got = {tuple((x, m[x]) for x in names) for m in model.matches(head, t)}
        found += bool(got)
        check("c", f"{head} is {t}", got, every_choice(head, t, types))
    check("c", "enough heads that fit", found > 1500, True)


def all_parts(t):
    return [t] + [x for p in parts(t) for x in all_parts(p)]


# ---- (d)

def single():
    p = programs.prelude()
    programs.library(p)
    p.add("Good", "enum", fields=[I32, shared(I32)])
    p.add("Bad", "enum", fields=[I32, shared(BOX)])
    for t, want in ((I32, True), (shared(I32), True), (shared(tup(I32, STRING)), True), (shared(BOX), False),
                    (weak(BOX), False), (func(I32, I32), False), (cls("Good"), True), (cls("Bad"), False),
                    (cls("Map", I32, YES), True), (cls("Map", I32, shared(BOX)), False), (cls("Set", STRING), True),
                    (nullable(shared(YES)), False), (tup(I32, vector(cls("Bad"))), False)):
        check("d", t, transferable(p, t), want)
    # a class that holds itself: the greatest fixpoint (R-16.7/b)
    p = programs.prelude()
    p.add("Ring", fields=[cls("Ring"), I32])
    p.add("Chain", params=[("A", [])], fields=[cls("Chain", param("A")), param("A")])
    check("d", "Ring", transferable(p, cls("Ring")), True)
    check("d", "Chain<i32>", transferable(p, cls("Chain", I32)), True)
    check("d", "Chain<shared Box>", transferable(p, cls("Chain", shared(BOX))), False)
    # generic code (R-16.8, R-16.7/l)
    chain = cls("Chain", T)
    check("d", "Chain<T>", transferable(p, chain, [("T", [])]), False)
    check("d", "Chain<T : Transferable>", transferable(p, chain, [("T", [TRANSFERABLE])]), True)
    check("d", "shared T", transferable(p, shared(T), [("T", [TRANSFERABLE])]), False)
    check("d", "shared T, copyable", transferable(p, shared(T), [("T", [TRANSFERABLE, COPYABLE])]), True)
    check("d", "T and an unused V", transferable(p, chain, [("T", [TRANSFERABLE]), ("V", [])]), True)
    # what is known about T holds for its parts, but not for the type arguments of a class
    p = programs.prelude()
    p.add("Base", params=[("A", [])])
    p.add("List", params=[("A", [])])
    p.add("Null", params=[("U", [])], base=cls("Base", nullable(U)), fields=[U])
    check("d", "Base<T?> with Null<U> : Base<U?>", transferable(p, cls("Base", nullable(T)), [("T", [TRANSFERABLE])]), True)
    check("d", "Base<T> with Null<U> : Base<U?>", transferable(p, cls("Base", T), [("T", [TRANSFERABLE])]), True)
    p.add("Under", params=[("U", [])], base=cls("Base", cls("List", U)), fields=[U])
    check("d", "Base<T> with Under<U> : Base<List<U>>", transferable(p, cls("Base", T), [("T", [TRANSFERABLE])]), False)
    # `Transferable` excludes nothing (F-55, F-56): what a class below holds with T = shared Box counts
    safe, other = [("T", [TRANSFERABLE])], [("T", [])]
    p = programs.prelude()
    p.add("Base", params=[("A", [])])
    p.add("Kid", base=cls("Base", shared(BOX)), fields=[shared(BOX)])
    a = model.Judge(p, model.candidates(p, [cls("Base", T)])).answer(cls("Base", T), safe)
    check("d", "why Base<T> is rejected", (a.ok, a.why, a.witness), (False, model.RULE, {"T": shared(BOX)}))
    # nor does the constraint of a class below say anything about a type that the checked type gives (R-16.7/o), in
    # whatever order the type arguments stand
    for bounds in ([TRANSFERABLE], []):
        p = programs.prelude()
        p.add("One", params=[("A", [])])
        p.add("Two", params=[("A", []), ("B", [])])
        p.add("KidOne", params=[("U", bounds)], base=cls("One", nullable(U)), fields=[nullable(U)])
        p.add("KidTwo", params=[("U", bounds)], base=cls("Two", nullable(U), nullable(U)), fields=[nullable(U)])
        for t in (cls("One", T), cls("One", nullable(T)), cls("Two", nullable(T), T), cls("Two", T, nullable(T))):
            check("d", f"{t} with a class for U?", (transferable(p, t, other), transferable(p, t, safe)), (False, True))
    # a type parameter that the head leaves open counts as in the body (R-16.7/g)
    for bounds in ([TRANSFERABLE], []):
        p = programs.prelude()
        p.add("One", params=[("A", [])])
        p.add("Kid", params=[("U", bounds)], base=cls("One", I32), fields=[U])
        check("d", f"One<i32>, U free with {bounds}", transferable(p, cls("One", I32)), bool(bounds))
    # also if the constraint of another type parameter leaves only one type for it, and if one of the program would
    # not meet its own (found by the reader of the relation in Lean, M71)
    p = programs.prelude()
    p.add("One", params=[("A", [])], fields=[param("A")])
    p.add("Kid", params=[("U", [cls("Of", V)]), ("V", [])], base=cls("One", U), fields=[V])
    check("d", "One<Arg>, U : Of<V>", model.Judge(p, model.candidates(p, [cls("One", cls("Arg"))])).answer(cls("One", cls("Arg"))).why,
          model.RULE)
    p = programs.prelude()
    p.add("One", params=[("A", [])])
    p.add("Kid", params=[("V", [cls("Equatable", I32)])], base=cls("One", I32), fields=[V])
    check("d", "One<i32>, V : Equatable<i32>", transferable(p, cls("One", I32)), False)
    # T : Transferable as shared X does not exclude a class for X (F-56)
    for bounds, field, want in (([cls("Need")], shared(BOX), False), ([cls("Need")], shared(U), True), ([], shared(U), True),
                                ([], U, True), ([COPYABLE], shared(BOX), False)):
        p = programs.prelude()
        p.add("One", params=[("A", [])])
        p.add("Kid", params=[("U", bounds)], base=cls("One", shared(U)), fields=[field])
        check("d", f"One<T>, U for shared U with {bounds} and {field}", transferable(p, cls("One", T), safe), want)
    # what the head says about T counts instead of the constraint of T, but only for T
    p = programs.prelude()
    programs.library(p)
    p.add("Two", params=[("A", []), ("B", [])])
    p.add("Kid", params=[("U", [])], base=cls("Two", U, shared(BOX)), fields=[U])
    p.add("Four", params=[("A", []), ("B", []), ("C", []), ("D", [])])
    p.add("Link", params=[("U", []), ("V", [])], base=cls("Four", U, V, V, shared(BOX)), fields=[U])
    p.add("Six", params=[("A", []), ("B", [])])
    p.add("Part", params=[("U", []), ("V", [])], base=cls("Six", U, tup(V, shared(BOX))), fields=[V])
    p.add("Ten", params=[("A", []), ("B", [])])
    p.add("Inner", params=[("U", []), ("V", [])], base=cls("Ten", U, cls("Box2", V)), fields=[U])
    p.add("Box2", params=[("A", [])], fields=[param("A")])
    S = param("S")
    both = safe + [("S", [TRANSFERABLE])]
    for t, want in ((cls("Two", T, T), False), (cls("Two", T, S), True), (cls("Four", T, T, S, S), False), (cls("Four", T, S, S, S), True),
                    (cls("Four", T, S, S, T), False), (cls("Six", T, T), True), (cls("Six", T, S), True), (cls("Ten", T, T), False), (cls("Ten", T, S), True)):
        check("d", f"{t}, T and S : Transferable", transferable(p, t, both), want)
    # a constraint with two type parameters: the model knows that only V = i32 has such a U
    p = programs.prelude()
    p.add("Base", params=[("A", [])])
    p.add("W", params=[("A", [])])
    p.add("Bad", base=cls("W", cls("Arg")), fields=[shared(BOX)])
    p.add("Kid", params=[("U", [cls("Of", V)]), ("V", [])], base=cls("Base", V), fields=[cls("W", U)])
    judge = model.Judge(p, model.candidates(p, [cls("Base", I32)]))
    check("d", "Base<i32>, U : Of<i32>", judge.answer(cls("Base", I32)).why, model.RULE)
    check("d", "Base<string>, U : Of<string>", judge.answer(cls("Base", STRING)).why, model.LOOSE)


# ---- (e)

def statements():
    cited = set()
    for name in ("model.py", "table.py", "programs.py"):
        cited |= set(re.findall(r"R-\d+\.\d+/[a-z]", open(os.path.join(HERE, name), encoding="utf-8").read()))
    check("e", "statements are cited", len(cited) > 8, True)
    for catalog in ("Cres Rule Catalog.md", "Cres Rule Catalog.de.md"):
        known = set(re.findall(r"^\| (R-\d+\.\d+/[a-z]+) \|", open(os.path.join(ROOT, catalog), encoding="utf-8").read(), re.M))
        for x in sorted(cited):
            check("e", f"{x} in {catalog}", x in known, True)


def main():
    pilot()
    crosscheck()
    matching()
    single()
    statements()
    for f in failures[:40]:
        print(f)
    print(f"transfer model: {', '.join(f'({k}) {n}' for k, n in sorted(done.items()))} checks, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
