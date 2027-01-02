"""The decision table for transferability (M68; combos.py --transfer): cases as programs of terms.py.

A case is a checked type `Base<...>`, a class `Kid` below it and a place where the value goes to another thread:

  relation   how Kid belongs to Base
  header     what stands for the type argument of Base in the head of Kid
  bound      the constraint on U, the first type parameter of Kid
  field      the field of Kid
  arg        the type X from which the checked type is made
  fit        checked is the head with X for U (`same`), or Base<X> as it is (`plain`)
  use        where the value goes to another thread

The id of a case is `relation/header/bound/field/arg/fit/use`. Cases that differ only in the use, and mostly also
in the argument, share their classes. The verdicts come from model.py.
"""

import itertools

from transfer.terms import (COPYABLE, I32, NEW, STRING, TRANSFERABLE, HELPERS, USES, USING, Program, cls, nullable, param,
                            query, shared, show, subst, tup, vector, weak)

U, V, T = param("U"), param("V"), param("T")
BOX = cls("Box")
YES, ARG = cls("Yes"), cls("Arg")
DEEP = 9

RELATIONS = {
    "sub":  "Kid is a subclass of Base",
    "sub2": "Kid is a subclass of Mid, and Mid<W> one of Base<W>",
    "imp":  "Kid imports the mixin Base",
    "self": "Kid imports the mixin Base and has a field `own Base<...>? inner`",
}

# header: (meaning, head of Kid as a list of type arguments of Base for U and V; None: depends on the argument)
HEADERS = {
    "u":        ("`Base<U>`", [U]),
    "nullable": ("`Base<U?>`", [nullable(U)]),
    "vector":   ("`Base<U[]>`", [vector(U)]),
    "list":     ("`Base<List<U>>`", [cls("List", U)]),
    "pair":     ("`Base<(U, V)>`", [tup(U, V)]),
    "twice":    ("`Base<U, U>`", [U, U]),
    "fixed":    ("`Base<X>` with the type X of the argument", None),
    "other":    ("`Base<Y>` with a type Y that is not X", None),
    "shared":   ("`Base<shared U>`", [shared(U)]),
    "none":     ("`Base` has no type parameter", []),
}

# the constraint; whether X satisfies it depends on the argument
BOUNDS = {
    "none":         ("none", []),
    "need":         ("the mixin `Need`; only `Yes` imports it", [cls("Need")]),
    "comparable":   ("`Comparable<U>`; numbers and texts satisfy it", [cls("Comparable", U)]),
    "transferable": ("`Transferable`", [TRANSFERABLE]),
    "copyable":     ("`Copyable`", [COPYABLE]),
    "new":          ("`new()`; `Arg` has no such constructor", [NEW]),
    "of":           ("`Of<V>` with the second type parameter; `Yes` imports `Of<i32>`", [cls("Of", V)]),
}

FIELDS = {
    "none":     "none",
    "shared":   "`shared Box?`",
    "both":     "`shared Box?`, and Base itself has a field `shared W<i32?>?`: then the message names no class, not even Hidden",
    "weak":     "`weak Box?`",
    "value":    "`U?`",
    "sharedu":  "`shared U?`",
    "inner":    "`W<U>?`; the subclass `Hidden : W<i32?>` has a field `shared Box?`",
    "grow":     "`Node<U>?`; `Node<T>` has the fields `Node<T[]>?` and `W<T>?`",
    "growbase": "`Base<...>?` with `U[]` for `U`, behind `shared` with `(U, i32)`",
}

# argument: (meaning, type, constraints of the type parameter T of the query)
ARGS = {
    "i32":   ("`i32`", I32, None),
    "i32n":  ("`i32?`", nullable(I32), None),
    "yes":   ("a class that imports `Need`", YES, None),
    "arg":   ("a class that does not", ARG, None),
    "self":  ("a class with a field of the checked type", None, None),
    "deep":  (f"`i32` with {DEEP} times `[]`", vector(I32, DEEP), None),
    "t":     ("the type parameter `T` of the query", T, []),
    "tt":    ("the same with `T : Transferable`", T, [TRANSFERABLE]),
    "none":  ("none (only with the header `none`)", None, None),
}
# Y of the header `other`
OTHER = {"i32": STRING, "i32n": nullable(STRING), "yes": ARG, "arg": YES, "self": YES, "deep": vector(STRING, DEEP),
         "t": I32, "tt": shared(BOX)}

FITS = {"same": "the head with X for U and `i32` for V", "plain": "`Base<X>`; `Base<X, string>` with two parameters"}
USE_TEXT = {"bound": "a type argument for `T : Transferable`", "spawn": "captured by the lambda of `Thread::spawn`",
            "with": "the input of `Thread::spawnWith`", "channel": "the element type of a channel",
            "inside": "in a vector of arrays of `X?`, as a type argument like `bound`: the message names the class all the same",
            "field": "the field of another class `Hull`, whose objects are values of a `Map`: the message names the class behind both",
            "exception": "a field of an exception class"}

DIMENSIONS = [("relation", RELATIONS), ("header", HEADERS), ("bound", BOUNDS), ("field", FIELDS), ("arg", ARGS),
              ("fit", FITS), ("use", USE_TEXT)]
NAMES = [d for d, _ in DIMENSIONS]
FULL = ("header", "bound", "field", "arg", "fit")     # these run completely, the others in pairs with everything


def excluded(c):
    """why there is no such case; None if there is one"""
    if (c["header"] == "none") != (c["arg"] == "none"):
        return "a type argument exists exactly if Base has a type parameter"
    if c["header"] == "fixed" and c["arg"] in ("t", "tt"):
        return "the head of a class cannot name the type parameter of the query"
    if c["header"] == "shared" and c["arg"] in ("i32n", "deep") and c["fit"] == "same":
        return "the checked type cannot be written: `shared i32?` is `(shared i32)?`, and `shared i32[]` is `(shared i32)[]`"
    if c["header"] == "none" and c["field"] == "growbase":
        return "without a type argument nothing grows"
    if c["field"] == "both" and c["relation"] in ("imp", "self"):
        return "a mixin has no fields"
    if c["fit"] == "plain" and (c["header"] in ("u", "fixed", "other", "none")
                                or c["header"] == "nullable" and c["arg"] == "i32n"):
        return "the same checked type as with `same`"
    return None


def case_id(c):
    return "/".join(c[n] for n in NAMES)


def all_cases():
    """(cases, {reason: number of combinations without a case})"""
    cases, out = [], {}
    for values in itertools.product(*[list(v) for _, v in DIMENSIONS]):
        c = dict(zip(NAMES, values))
        why = excluded(c)
        if why:
            out[why] = out.get(why, 0) + 1
        else:
            cases.append(c)
    return cases, out


def family(c):
    """cases with the same family share the classes Base and Kid"""
    fixed = c["header"] in ("fixed", "other")
    return tuple(c[n] for n in ("relation", "header", "bound", "field")) + ((c["arg"], c["fit"]) if fixed else ())


def selection(cases, rnd):
    """the cases of a push: FULL completely with relation `sub` and use `bound`, and every pair of all dimensions"""
    main = [c for c in cases if c["relation"] == "sub" and c["use"] == "bound"]
    missing = set()
    for c in cases:
        missing |= pairs(c)
    for c in main:
        missing -= pairs(c)
    rest = [c for c in cases if c["relation"] != "sub" or c["use"] != "bound"]
    rnd.shuffle(rest)
    more = []
    while missing:
        # the best of a few hundred: close to the smallest selection, and quick
        best = max((c for c in rest[:400]), key=lambda c: len(pairs(c) & missing))
        if not pairs(best) & missing:
            rest = rest[400:]
            continue
        missing -= pairs(best)
        more.append(best)
        rest.remove(best)
    return main + more


def pairs(c):
    return {(a, c[a], b, c[b]) for a, b in itertools.combinations(NAMES, 2)}


# ---- programs

def prelude():
    """the classes that every program of the table contains"""
    p = Program()
    p.add("Comparable", "mixin", params=[("A", [])])
    p.add("Need", "mixin")
    p.add("Of", "mixin", params=[("A", [])])
    p.add("Box")
    p.add("Yes", imports=[cls("Need"), cls("Of", I32)])
    p.add("Arg", new=False)
    p.add("List", params=[("A", [])])
    p.add("W", params=[("A", [])])
    p.add("Hidden", base=cls("W", nullable(I32)), fields=[shared(BOX)])
    p.add("Node", params=[("A", [])], fields=[cls("Node", vector(param("A"))), cls("W", param("A"))])
    return p


def checked(c, k, item):
    """the type argument X, the head of Kid and the checked type of a case"""
    x = {"self": item, "none": None}.get(c["arg"], ARGS[c["arg"]][1])
    base = f"Base{k}"
    if c["header"] == "none":
        return cls(base), cls(base)
    if c["header"] == "fixed":
        return cls(base, x), cls(base, x)
    if c["header"] == "other":
        return cls(base, OTHER[c["arg"]]), cls(base, x)
    head = cls(base, *HEADERS[c["header"]][1])
    if c["fit"] == "same":
        return head, subst(head, {"U": x, "V": I32})
    return head, cls(base, x, STRING) if c["header"] == "twice" else cls(base, x)


def add_family(p, k, cases):
    """adds Base{k}, Kid{k} and what belongs to them; returns [(case, name of the query, checked type)]"""
    c = cases[0]
    mixin = c["relation"] in ("imp", "self")
    n = len(HEADERS[c["header"]][1]) if HEADERS[c["header"]][1] is not None else 1
    letters = [("A", []), ("B", [])][:n]
    p.add(f"Base{k}", "mixin" if mixin else "class", params=letters, fields=[shared(cls("W", nullable(I32)))] * (c["field"] == "both"))
    item = cls(f"Item{k}")
    head, _ = checked(c, k, item)
    above = head
    if c["relation"] == "sub2":
        p.add(f"Mid{k}", params=letters, base=cls(f"Base{k}", *[param(x) for x, _ in letters]))
        above = cls(f"Mid{k}", *head[2])
    params = [("U", BOUNDS[c["bound"]][1])]
    if c["bound"] == "of" or c["header"] == "pair":
        params.append(("V", []))
    fields = {"none": [], "shared": [shared(BOX)], "both": [shared(BOX)], "weak": [weak(BOX)], "value": [U], "sharedu": [shared(U)], "inner": [cls("W", U)],
              "grow": [cls("Node", U)],
              "growbase": [subst(head, {"U": tup(U, I32) if c["header"] == "shared" else vector(U)}) if c["header"] not in ("fixed", "other")
                           else cls(f"Base{k}", vector(U))]}[c["field"]]
    if c["relation"] == "self":
        fields = [head] + fields
    p.add(f"Kid{k}", params=params, fields=fields, **({"imports": [above]} if mixin else {"base": above}))
    out = []
    for i, c in enumerate(cases):
        if c["arg"] == "self":
            item = cls(f"Item{k}{c['fit'][0]}" if c["header"] not in ("fixed", "other") else f"Item{k}")
            _, t = checked(c, k, item)
            if item[1] not in p.decls:
                p.add(item[1], fields=[t])
        else:
            _, t = checked(c, k, item)
        out.append((c, f"Q{k}x{i}", t))
    return out


def program(cases):
    """(Program, [(case, name of its query, checked type)]) for some cases, cases of one family together"""
    p, asked, groups = prelude(), [], {}
    for c in cases:
        groups.setdefault(family(c), []).append(c)
    for k, group in enumerate(groups.values(), 1):
        asked += add_family(p, k, group)
    return p, asked


def query_params(c):
    bounds = ARGS[c["arg"]][2]
    return [("T", bounds)] if bounds is not None else []


def text(p, asked):
    """(program text, {line: case})"""
    lines, at = USING + HELPERS + p.text(), {}
    for c, name, t in asked:
        lines.append(query(p, name, c["use"], t, query_params(c)))
        at[len(lines)] = c
    return "\n".join(lines + ["i32 main(string[] args) { return 0; }"]) + "\n", at


# ---- verdicts

def families(cases):
    """the cases in groups that share their classes, in the order of their first case"""
    groups = {}
    for c in cases:
        groups.setdefault(family(c), []).append(c)
    return list(groups.values())


def verdicts(groups):
    """{case id: (accepted, rule, class that the message names, reason)} for some families, by model.py. A verdict does
    not depend on the use, only the rule does; an exception reports its field, not a class (R-16.10/a)"""
    from transfer import model
    out = {}
    for group in groups:
        p = prelude()
        asked = add_family(p, "", group)
        judge, known = model.Judge(p, model.candidates(p, [t for _, _, t in asked])), {}
        for c, _, t in asked:
            params = query_params(c)
            key = t, tuple(tuple(bounds) for _, bounds in params)
            if key not in known:
                a = judge.answer(t, params)
                names = [] if a.ok and a.grown != model.OPEN else judge.blockers(t, params, a.why or model.RULE)
                known[key] = a, names[0] if names else None
            a, name = known[key]
            if a.ok and a.grown != model.OPEN:
                out[case_id(c)] = True, None, None, model.explain(a)
            else:
                out[case_id(c)] = False, USES[c["use"]][0], None if c["use"] == "exception" else name, model.explain(a)
    return out


def describe(c):
    """a case in words, for the report of a deviation"""
    p, asked = program([c])
    return f"{case_id(c)}\n" + "\n".join(p.text()[-3:]) + f"\n  checked: {show(asked[0][2])}"
