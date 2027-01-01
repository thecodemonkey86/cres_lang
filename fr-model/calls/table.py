"""The decision table for overloading and type inference (M69; combos.py --calls): arguments, parameter types,
variants and the programs made from them.

A case is a call: how it is written, its arguments and the variants it can mean. Its id is

  call/arguments/variants       static/lit,i8/T.T+i64.i64     K::f(1, a) with f<T>(T, T) and f(i64, i64)

Arguments are joined with `,`, the variants with `+`, the parameters of a variant with `.`; a marker stands before its
type (`own:circle`). What the names mean is below: ARGS, TYPES, CALLS. Verdicts and targets come from model.py, which
sees the arguments as terms:

  ("var", type, hold)       a variable or another value with a type; hold says what it can give:
                            "own" (a local variable that owns its value), "temp" (a new value), "lent" (a borrowed one)
  ("int", n) ("float", x) ("null",) ("list", (a, ...)) ("tuple", (a, ...))
  ("cond", a, b)            c ? a : b
  ("else", a, b)            a ?? b
  ("lambda", (types), body, block, own)   body is an argument or None (no value)
  ("mut", a)                mut a
"""

import itertools
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from transfer.terms import (BOOL, COPYABLE, I32, NEW, STRING, array, cls, func, nullable, param, params_of,  # noqa: E402
                            shared, show, subst, tup, vector, weak)


def prim(name):
    return ("prim", name)


I8, I64, UI8, F64, VOID = prim("i8"), prim("i64"), prim("ui8"), prim("f64"), prim("void")
SHAPE, CIRCLE, DRAWN, NEED, HASH = cls("Shape"), cls("Circle"), cls("Drawn"), cls("Need"), cls("Hashable")
T = param("T")


def slice_of(t):
    return cls("Slice", t)


# ---- parameter types: name -> (type, constraints of T)

TYPES = {
    "i32": I32, "i64": I64, "f64": F64, "ui8": UI8, "str": STRING, "i32q": nullable(I32), "i64q": nullable(I64),
    "circle": CIRCLE, "shape": SHAPE, "shapeq": nullable(SHAPE), "drawn": DRAWN,
    "eq32": cls("Equatable", I32), "eq64": cls("Equatable", I64), "cmp32": cls("Comparable", I32), "hash": HASH,
    "v32": vector(I32), "v64": vector(I64), "v32q": nullable(vector(I32)), "a32": array(I32, 2), "a64": array(I64, 2), "s32": slice_of(I32),
    "s64": slice_of(I64), "s32q": nullable(slice_of(I32)), "vshape": vector(SHAPE), "p32": tup(I32, STRING), "p64": tup(I64, STRING),
    "fn32": func(I32), "fn64": func(I64), "fnstr": func(STRING), "fnvoid": func(VOID), "fnin": func(I32, I32),
    "box32": cls("Box", I32), "src32": cls("Source", I32),
    "T": T, "Tq": nullable(T), "Tv": vector(T), "Ta": array(T, 2), "Ts": slice_of(T), "Tbox": cls("Box", T),
    "Tp": tup(T, STRING), "Tpp": tup(T, T), "Tpq": tup(T, nullable(STRING)), "Tpv": tup(T, vector(T)),
    "Tfn": func(T), "Tfin": func(T, I32), "Tfio": func(I32, T), "Teq": cls("Equatable", T), "Teqq": nullable(cls("Equatable", T)),
    "Tord": cls("Comparable", T), "Tveq": vector(cls("Equatable", T)),
    "Tsrc": cls("Source", T), "Tneed": T, "Tcmp": T, "Tnew": T,
}
# types of a generic method in the body of `K<T>`: T is open there, and U is the type parameter of the method
U = param("U")
OWN_TYPES = {"U": U, "Uv": vector(U), "Ueq": cls("Equatable", U), "Ueqq": nullable(cls("Equatable", U)), "Uord": cls("Comparable", U)}
# types that have T in several places, and below the literals for them (the family "parts")
PART_TYPES = {
    "Tpvq": tup(T, nullable(vector(T))), "Tps": tup(T, cls("Source", T)), "Tpf": tup(T, func(T)), "Tpp2": tup(T, tup(T, nullable(vector(T)))),
    "Tvq": vector(nullable(T)), "Tvvq": vector(nullable(vector(T))), "Tvp": vector(tup(T, nullable(vector(T)))),
    "Tfv": func(vector(T)), "Tfp": func(tup(T, T)), "Tfq": func(nullable(T)), "Tfpv": func(tup(T, nullable(vector(T)))),
}
BOUNDS = {"Tneed": [NEED], "Tcmp": [cls("Comparable", T)], "Tnew": [NEW]}
GENERIC = [n for n in TYPES if n[0] == "T"]
MARKERS = ["", "mut", "own", "shared", "weak"]


# ---- arguments: name -> (lines before the call, expression, term, value at run time)
#
# The value is what a runtime part prints: a number, a text, None, a list, a tuple, ("obj", text), ("fn", value).

def var(t, hold="own"):
    return ("var", t, hold)


def lam(body, *params, block=False, own=False):
    return ("lambda", tuple(params), body, block, own)


ONE, TWO, BIG, HALF = ("int", 1), ("int", 2), ("int", 3000000000), ("float", 2.5)
N8, N32, N64 = var(I8), var(I32), var(I64)
OBJ, DISC = ("obj", "Shape"), ("obj", "Circle")
LET8, LET32, LET64 = "i8 b = 5;", "i32 n = 7;", "i64 l = 9;"

ARGS = {
    "i8": ([LET8], "b", N8, 5),
    "i32": ([LET32], "n", N32, 7),
    "i64": ([LET64], "l", N64, 9),
    "ui8": (["ui8 u = 6;"], "u", var(UI8), 6),
    "f64": (["f64 d = 4.5;"], "d", var(F64), 4.5),
    "bool": ([], "yes", var(BOOL), "true"),
    "str": (['string s = "s";'], "s", var(STRING), "s"),
    "i32q": (["i32? q = Make::some();"], "q", var(nullable(I32)), 8),
    "circle": (["Circle c = new Circle();"], "c", var(CIRCLE), DISC),
    "shape": (["Shape c = new Shape();"], "c", var(SHAPE), OBJ),
    "circleq": (["Circle? c = Make::circle();"], "c", var(nullable(CIRCLE)), DISC),
    "lit": ([], "1", ONE, 1),
    "neg": ([], "-1", ("int", -1), -1),
    "big": ([], "3000000000", BIG, 3000000000),
    "litf": ([], "2.5", HALF, 2.5),
    "null": ([], "null", ("null",), None),
    "empty": ([], "[]", ("list", ()), []),
    "list": ([], "[1, 2]", ("list", (ONE, TWO)), [1, 2]),
    "listbig": ([], "[1, 3000000000]", ("list", (ONE, BIG)), [1, 3000000000]),
    "listf": ([], "[1, 2.5]", ("list", (ONE, HALF)), [1, 2.5]),
    "listn": ([LET64, LET32], "[l, n]", ("list", (N64, N32)), [9, 7]),
    "listobj": ([], "[new Shape(), new Circle()]", ("list", (var(SHAPE, "temp"), var(CIRCLE, "temp"))), [OBJ, DISC]),
    "pair": ([], '(1, "a")', ("tuple", (ONE, var(STRING, "temp"))), (1, "a")),
    "pairn": ([LET32], '(n, "a")', ("tuple", (N32, var(STRING, "temp"))), (7, "a")),
    "pairll": ([LET64], "(1, l)", ("tuple", (ONE, N64)), (1, 9)),
    "pairlb": ([LET64, LET8], "(l, b)", ("tuple", (N64, N8)), (9, 5)),
    "pairbl": ([LET8, LET64], "(b, l)", ("tuple", (N8, N64)), (5, 9)),
    "pairnull": ([LET64], "(l, null)", ("tuple", (N64, ("null",))), (9, None)),
    "pairlist": ([LET64], "(1, [l])", ("tuple", (ONE, ("list", (N64,)))), (1, [9])),
    "pairempty": ([LET64], "(l, [])", ("tuple", (N64, ("list", ()))), (9, [])),
    "cond": ([], "yes ? 1 : 2", ("cond", ONE, TWO), 1),
    "condbig": ([], "yes ? 1 : 300", ("cond", ONE, ("int", 300)), 1),
    "condf": ([], "yes ? 1 : 2.5", ("cond", ONE, HALF), 1),
    "condn": ([LET64], "yes ? l : 1", ("cond", N64, ONE), 9),
    "condnull": ([], "yes ? 1 : null", ("cond", ONE, ("null",)), 1),
    "condobj": (["Circle c = new Circle();", "Shape e = new Shape();"], "yes ? c : e",
                ("cond", var(CIRCLE), var(SHAPE)), DISC),
    "condtwo": ([], 'yes ? 1 : "a"', ("cond", ONE, var(STRING, "temp")), 1),
    "condlist": ([], "yes ? [1] : [2, 3]", ("cond", ("list", (ONE,)), ("list", (TWO, ("int", 3)))), [1]),
    "else": (["i32? q = Make::none();"], "q ?? 1", ("else", var(nullable(I32)), ONE), 1),
    "else8": (["i8? q = Make::none8();"], "q ?? 1", ("else", var(nullable(I8)), ONE), 1),
    "elsenull": ([], "(yes ? 1 : null) ?? 2", ("else", ("cond", ONE, ("null",)), TWO), 1),
    "elsebig": ([], "(yes ? null : 1) ?? 3000000000", ("else", ("cond", ("null",), ONE), BIG), 3000000000),
    "elsewide": (["i8? q = Make::none8();", LET64], "q ?? l", ("else", var(nullable(I8)), N64), 9),
    "elseobj": (["Circle? c = Make::circle();", "Shape e = new Shape();"], "c ?? e",
                ("else", var(nullable(CIRCLE)), var(SHAPE)), DISC),
    "elseobjq": (["Circle? c = Make::circle();", "Shape? e = Make::shape();"], "c ?? e",
                 ("else", var(nullable(CIRCLE)), var(nullable(SHAPE))), DISC),
    "elsedrawn": (["Circle? c = Make::circle();", "Drawn e = new Circle();"], "c ?? e",
                  ("else", var(nullable(CIRCLE)), var(DRAWN)), DISC),
    "elsenone": ([], "null ?? 2", ("else", ("null",), TWO), None),
    "lam": ([], "() => 1", lam(ONE), ("fn", 1)),
    "lamcond": ([], "() => yes ? 1 : 2", lam(("cond", ONE, TWO)), ("fn", 1)),
    "lamf": ([], "() => 2.5", lam(HALF), ("fn", 2.5)),
    "lamn": ([LET64], "() => l", lam(N64), ("fn", 9)),
    "lamblock": ([], "() => { return 1; }", lam(ONE, block=True), ("fn", 1)),
    "lamstr": ([], '() => "a"', lam(var(STRING, "temp")), ("fn", "a")),
    "lamvoid": ([], "() => { }", lam(None, block=True), ("fn", None)),
    "lamin": ([], "(i32 p) => p", lam(N32, I32), ("fn", 3)),
    "lamin1": ([], "(i32 p) => 1", lam(ONE, I32), ("fn", 1)),
    "v32": (["i32[] v = [1, 2];"], "v", var(vector(I32)), [1, 2]),
    "a32": (["i32[2] v = [1, 2];"], "v", var(array(I32, 2)), [1, 2]),
    "vcircle": (["Circle[] v = [new Circle()];"], "v", var(vector(CIRCLE)), [DISC]),
    "slice": (["i32[] w = [1, 2];"], "w[0..1]", var(slice_of(I32), "temp"), [1]),
    "tup": (['(i32, string) t = (1, "a");'], "t", var(tup(I32, STRING)), (1, "a")),
    "tupq": (["(i64, string?) t = (9, null);"], "t", var(tup(I64, nullable(STRING))), (9, None)),
    "fn": (["Func<i32> g = own () => 4;"], "g", var(func(I32)), ("fn", 4)),
    "box": (["Box<i32> x = new Box<i32>();"], "x", var(cls("Box", I32)), ("obj", "Box")),
    "kidbox": (["KidBox x = new KidBox();"], "x", var(cls("KidBox")), ("obj", "KidBox")),
    "feed": (["Feed x = new Feed();"], "x", var(cls("Feed")), ("obj", "1")),
    "dual": (["Dual x = new Dual();"], "x", var(cls("Dual")), ("obj", "2")),
}

# arguments of the cases with markers: what a value can give away
HELD = {
    "own": (["Circle c = new Circle();"], "c", var(CIRCLE), DISC),
    "mut": (["Circle c = new Circle();"], "mut c", ("mut", var(CIRCLE)), DISC),
    "lent": (["ref Circle c = Make::circles[0];"], "c", var(CIRCLE, "lent"), DISC),
    "new": ([], "new Circle()", var(CIRCLE, "temp"), DISC),
    "shared": (["shared Circle c = new Circle();"], "c", var(shared(CIRCLE)), DISC),
    "sharedmut": (["shared Circle c = new Circle();"], "mut c", ("mut", var(shared(CIRCLE))), DISC),
    "sharedq": (["shared Circle? c = Make::held();"], "c", var(nullable(shared(CIRCLE))), DISC),
    "weak": (["shared Circle h = new Circle();", "weak Circle c = h;"], "c", var(weak(CIRCLE)), DISC),
    "int": ([LET32], "n", N32, 7),
    "intmut": ([LET32], "mut n", ("mut", N32), 7),
    "one": ([], "1", ONE, 1),
    "vec": (["i32[] v = [1, 2];"], "v", var(vector(I32)), [1, 2]),
    "vecmut": (["i32[] v = [1, 2];"], "mut v", ("mut", var(vector(I32))), [1, 2]),
    "vecshared": (["shared Circle[] v = [new Circle()];"], "v", var(vector(shared(CIRCLE))), [DISC]),
    "choice": (["Circle c = new Circle();", "shared Circle s = new Circle();"], "yes ? c : s",
               ("cond", var(CIRCLE), var(shared(CIRCLE))), DISC),
    "lentchoice": (["Circle c = new Circle();", "ref Circle b = c;", "shared Circle s = new Circle();"], "yes ? s : b",
                   ("cond", var(shared(CIRCLE)), var(CIRCLE, "lent")), DISC),
    "lambda": ([], "() => 1", lam(ONE), ("fn", 1)),
    "ownlambda": ([], "own () => 1", lam(ONE, own=True), ("fn", 1)),
    "fn": (["Func<i32> g = own () => 4;"], "g", var(func(I32)), ("fn", 4)),
}
HELD_PARAMS = [f"{m}:{t}" if m else t for t, ms in (
    ("circle", MARKERS), ("shape", MARKERS), ("drawn", MARKERS), ("i32", ["", "mut", "own", "shared"]), ("i64", ["", "mut"]),
    ("v32", ["", "mut", "own"]), ("fn32", ["", "own", "shared"]), ("T", MARKERS), ("Tq", ["", "own"]), ("Tv", [""]))
    for m in ms]

# arguments in the body of `class K<T>`, where T stays open, and beside them some of ARGS
INNER = {
    "tx": ([], "x", var(T, "lent"), None),
    "tq": ([], "y", var(nullable(T), "lent"), None),
    "tv": ([], "v", var(vector(T), "lent"), None),
}
PART_ARGS = {
    "p-null": ([], "(1, null)", ("tuple", (ONE, ("null",))), (1, None)),
    "p-dual": (["Dual x = new Dual();"], "(1, x)", ("tuple", (ONE, var(cls("Dual")))), (1, ("obj", "2"))),
    "p-feed": (["Feed x = new Feed();"], "(3000000000, x)", ("tuple", (BIG, var(cls("Feed")))), (3000000000, ("obj", "1"))),
    "p-lam": ([], "(1, own () => 2)", ("tuple", (ONE, lam(TWO, own=True))), (1, ("fn", 2))),
    "p-lamn": ([LET64], "(1, own () => l)", ("tuple", (ONE, lam(N64, own=True))), (1, ("fn", 9))),
    "p-nest": ([], "(1, (2, null))", ("tuple", (ONE, ("tuple", (TWO, ("null",))))), (1, (2, None))),
    "p-nestl": ([LET64], "(1, (l, null))", ("tuple", (ONE, ("tuple", (N64, ("null",))))), (1, (9, None))),
    "l-null": ([], "[1, null]", ("list", (ONE, ("null",))), [1, None]),
    "l-nulln": ([LET64], "[l, null]", ("list", (N64, ("null",))), [9, None]),
    "l-nullfirst": ([LET64], "[null, l]", ("list", (("null",), N64)), [None, 9]),
    "l-listnull": ([], "[[1], null]", ("list", (("list", (ONE,)), ("null",))), [[1], None]),
    "l-pnull": ([], "[(1, null)]", ("list", (("tuple", (ONE, ("null",))),)), [(1, None)]),
    "l-pnulln": ([LET64], "[(l, null)]", ("list", (("tuple", (N64, ("null",))),)), [(9, None)]),
    "f-list": ([], "() => [1]", lam(("list", (ONE,))), ("fn", [1])),
    "f-listn": ([LET64], "() => [l]", lam(("list", (N64,))), ("fn", [9])),
    "f-pair": ([], "() => (1, 2)", lam(("tuple", (ONE, TWO))), ("fn", (1, 2))),
    "f-pairn": ([LET64], "() => (1, l)", lam(("tuple", (ONE, N64))), ("fn", (1, 9))),
    "f-pnull": ([], "() => (1, null)", lam(("tuple", (ONE, ("null",)))), ("fn", (1, None))),
    "f-pnulln": ([LET64], "() => (l, null)", lam(("tuple", (N64, ("null",)))), ("fn", (9, None))),
    "f-null": ([], "() => null", lam(("null",)), ("fn", None)),
}
ALL_ARGS = {**ARGS, **PART_ARGS, **{"h-" + k: v for k, v in HELD.items()}, **INNER}

CALLS = {
    "static": "static methods, `K::f(…)`",
    "method": "instance methods, `k.f(…)`",
    "ctor": "constructors, `new K(…)`",
    "base": "constructors, from a subclass with `: base(…)`",
    "mixin": "methods with a body in a mixin that K imports",
    "asmixin": "the same through a value of the mixin type",
    "inherited": "the first variant in the base class of K, the others in K",
    "imported": "the first variant in a mixin that K imports, the others in K",
    "hidden": "static methods, the first variant `private` and the call outside",
    "above": "static methods, the first variant in the base class of K; one of K with an equal list hides it",
    "body": "static methods of `K<T>`, called in the body of K; T is the type parameter of the class",
    "bound": "the same with `K<T : Comparable<T>>`",
    "given": "static methods of `K<T>`, called as `K<i64>::f(…)`; T is the type parameter of the class",
    "where": "instance methods of `K<Shape>`; the first variant has `where T : Copyable`, which Shape does not satisfy",
    "holds": "the same with `K<i64>`, which satisfies it",
}
WHERE = ("where", "holds")
CLASS_T = ("body", "bound", "given")          # T belongs to the class there: the method is not generic


def param_of(name):
    """(marker, type, constraints of T) of a parameter by its name"""
    marker, _, t = name.rpartition(":")
    return marker, ALL_TYPES[t], BOUNDS.get(t, [])


ALL_TYPES = {**TYPES, **OWN_TYPES, **PART_TYPES}
INSIDE = ("body", "bound")           # the call stands in the body of the class


class Case:
    def __init__(self, call, args, variants):
        self.call, self.args, self.variants = call, tuple(args), tuple(tuple(v) for v in variants)

    @property
    def id(self):
        return f"{self.call}/{','.join(self.args)}/{'+'.join('.'.join(v) for v in self.variants)}"

    def params(self, k):
        return [param_of(n) for n in self.variants[k]]

    def generic(self, k):
        if self.call == "given":
            return False
        own = "U" if self.call in INSIDE else "T"
        return any(own in params_of(p[1]) for p in self.params(k))

    def bounds(self, k):
        return [b for _, _, bs in self.params(k) for b in bs]

    def mirror(self):
        """the same call with its arguments and parameters in the other order"""
        return Case(self.call, self.args[::-1], [v[::-1] for v in self.variants])


def has_param(t):
    return bool(params_of(t))


def parse(cid):
    call, args, variants = cid.split("/")
    return Case(call, args.split(","), [v.split(".") for v in variants.split("+")])


# ---- which cases exist

def same_params(v, w):
    """two variants that may not stand side by side (R-7.16): only markers, names or constraints differ"""
    return all(param_of(a)[1] == param_of(b)[1] for a, b in zip(v, w))


def writable(v):
    """constraints stand on one T, and only one parameter of a variant brings them"""
    return sum(bool(param_of(n)[2]) for n in v) <= 1


def one():
    """one argument: every argument with one variant and with two, completely"""
    for a in ARGS:
        for p in TYPES:
            yield Case("static", [a], [[p]])
        for p, q in itertools.combinations(TYPES, 2):
            if not same_params([p], [q]):
                yield Case("static", [a], [[p], [q]])


def held():
    """what the argument can give away and what the parameters demand: completely with one and with two variants"""
    for a in HELD:
        for p in HELD_PARAMS:
            yield Case("static", ["h-" + a], [[p]])
        for p, q in itertools.combinations(HELD_PARAMS, 2):
            if not same_params([p], [q]):
                yield Case("static", ["h-" + a], [[p], [q]])


INFER = ["T", "Tq", "Tv", "Ts", "Ta", "Tbox", "Tp", "Tpp", "Tpq", "Tpv", "Tfn", "Tfin", "Tfio", "Teq", "Teqq", "Tord", "Tveq", "Tsrc"]


def infer(alone):
    """one generic variant with two parameters: every pair of arguments, as far as each one alone fits its parameter
    with some T (the others say nothing that one() does not say); alone(argument, parameter) answers that"""
    fits = [(a, p) for a in ARGS for p in INFER if alone(a, p)]
    for (a, p), (b, q) in itertools.product(fits, repeat=2):
        yield Case("static", [a, b], [[p, q]])


FORM_ARGS = ["own", "lent", "shared", "sharedq", "weak", "vecshared", "choice"]
FORM_PARAMS = ["T", "Tq", "own:T", "own:Tq", "shared:T", "shared:Tq", "weak:T", "weak:Tq", "Tv"]


def forms():
    """one generic variant with two parameters: what `shared` and `weak` at the argument and at the parameter say about T"""
    args = ["h-" + a for a in FORM_ARGS] + ["circleq", "shape", "null"]
    for a, b in itertools.product(args, repeat=2):
        for p, q in itertools.product(FORM_PARAMS, repeat=2):
            yield Case("static", [a, b], [[p, q]])


NUMBER_ARGS = ["i8", "i32", "i64", "lit", "big", "litf", "null", "i32q", "cond"]
NUMBER_TYPES = ["i32", "i64", "f64", "i32q", "i64q", "eq32", "hash", "T", "Tq"]
OBJECT_ARGS = ["circle", "shape", "null", "circleq", "condobj"]
OBJECT_TYPES = ["circle", "shape", "shapeq", "drawn", "T", "Tq"]


def sampled(rnd, count, make):
    seen = set()
    while len(seen) < count:
        c = make()
        if c is not None and c.id not in seen:
            seen.add(c.id)
            yield c


def two(rnd, count):
    """two arguments and two or three variants: better for one argument, worse for the other"""
    def make():
        groups = [rnd.choice([(NUMBER_ARGS, NUMBER_TYPES), (NUMBER_ARGS, NUMBER_TYPES), (OBJECT_ARGS, OBJECT_TYPES)])
                  for _ in range(2)]
        vs = [[rnd.choice(g[1]) for g in groups] for _ in range(rnd.choice([2, 2, 3]))]
        if any(same_params(v, w) for v, w in itertools.combinations(vs, 2)):
            return None
        return Case("static", [rnd.choice(g[0]) for g in groups], vs)
    for c in sampled(rnd, count, make):
        yield c
        if c.mirror().id != c.id:
            yield c.mirror()


def three(rnd, count):
    """one argument, three variants"""
    def make():
        vs = [[p] for p in rnd.sample(list(TYPES), 3)]
        if any(same_params(v, w) for v, w in itertools.combinations(vs, 2)):
            return None
        return Case("static", [rnd.choice(list(ARGS))], vs)
    return sampled(rnd, count, make)


def other_calls(rnd, count):
    """every other way to call, with two variants"""
    ways = [c for c in CALLS if c not in ("static",) + CLASS_T + WHERE]

    def make():
        call = rnd.choice(ways)
        names = [n for n in TYPES if call not in ("ctor", "base") or n not in GENERIC]
        p, q = rnd.sample(names, 2)
        return None if same_params([p], [q]) else Case(call, [rnd.choice(list(ARGS))], [[p], [q]])
    return sampled(rnd, count, make)


def above(rnd, count):
    """a static method of the base class beside those of K: with an equal list (R-7.16), where only the marker or the
    constraint differs, it is hidden (completely), and with a third variant (a sample)"""
    groups = [[p for p in HELD_PARAMS if p.rpartition(":")[2] == t] for t in dict.fromkeys(p.rpartition(":")[2] for p in HELD_PARAMS)]
    for g in groups:
        for (p, q), a in itertools.product(itertools.permutations(g, 2), HELD):
            yield Case("above", ["h-" + a], [[p], [q]])
    for (p, q), a in itertools.product(itertools.permutations(["T", "Tneed", "Tcmp", "Tnew"], 2), ["lit", "str", "circle", "shape", "v32", "null"]):
        yield Case("above", [a], [[p], [q]])

    def make():
        p, q, r = (rnd.choice(HELD_PARAMS) for _ in range(3))
        return None if same_params([q], [r]) else Case("above", ["h-" + rnd.choice(list(HELD))], [[p], [q], [r]])
    yield from sampled(rnd, count, make)


def parts():
    """literals in literals, and what each part names for T: alone and beside a second argument, in both orders"""
    args = list(PART_ARGS) + ["pairll", "pairlb", "pairnull", "pairlist", "pairempty", "list", "listn", "null", "lam", "lamn", "lamblock", "tupq"]
    for a, p in itertools.product(args, list(PART_TYPES) + ["T", "Tv", "Tpq", "Tpv", "Tfn"]):
        yield Case("static", [a], [[p]])
        for b, q in itertools.product(["i8", "i64", "lit", "big", "litf", "str"], ["T", "Tq"]):
            yield Case("static", [a, b], [[p, q]])
            yield Case("static", [b, a], [[q, p]])


CLASS_TYPES = ["T", "Tq", "Tv", "i32", "i64", "i64q", "str", "v64", "hash"]
BOUND_TYPES = ["T", "Tq", "Teq", "i64", "eq64", "hash"]
BODY_ARGS = list(INNER) + ["lit", "str", "i64", "null", "empty", "list"]
GIVEN_ARGS = ["lit", "i32", "i64", "big", "str", "null", "empty", "list", "i32q"]


def class_t():
    """the type parameter of the class, open in the body and given at the call"""
    for call, args, types in (("body", BODY_ARGS, CLASS_TYPES + list(OWN_TYPES)), ("bound", BODY_ARGS, BOUND_TYPES + list(OWN_TYPES)),
                              ("given", GIVEN_ARGS, CLASS_TYPES)):
        for a in args:
            for p in types:
                yield Case(call, [a], [[p]])
            for p, q in itertools.combinations(types, 2):
                yield Case(call, [a], [[p], [q]])


def where_clause():
    """a `where` clause that the type argument of the receiver violates or satisfies (R-7.17/t)"""
    for args, types in ((NUMBER_ARGS, NUMBER_TYPES), (OBJECT_ARGS, OBJECT_TYPES)):
        types = [t for t in types if t not in GENERIC]
        for call, a in itertools.product(WHERE, args):
            for p in types:
                yield Case(call, [a], [[p]])
            for p, q in itertools.permutations(types, 2):
                yield Case(call, [a], [[p], [q]])


# ---- programs

PRELUDE = """using cres.core.Equatable;
using cres.core.Comparable;
using cres.core.Hashable;

class Never { }

mixin Drawn {
    string draw();
}

mixin Need { }

mixin Source<A> {
    i64 count();
}

class Shape {
public:
    virtual string name() { return "Shape"; }
}

class Circle : Shape {
    import Drawn;
    import Need;
public:
    override string name() { return "Circle"; }
    string draw() { return "Circle"; }
}

class Box<A> {
public:
    virtual string name() { return "Box"; }
}

class KidBox : Box<i32> {
public:
    override string name() { return "KidBox"; }
}

class Feed {
    import Source<i32>;
public:
    i64 count() { return 1; }
}

class Dual {
    import Source<i32>;
    import Source<string>;
public:
    i64 count() { return 2; }
}

class Make {
public:
    static i32? some() { return 8; }
    static i32? none() { return null; }
    static i8? none8() { return null; }
    static own Circle? circle() { return new Circle(); }
    static own Shape? shape() { return new Shape(); }
    static shared Circle? held() { return new Circle(); }
}
""".splitlines()


class Texts:
    """helper methods `Txt::t0(x)` that turn a value of a type into the text of the table"""

    def __init__(self):
        self.names, self.lines = {}, []

    def text(self, t, e):
        """an expression of type string for the value of type t in the variable or place e; None: it cannot be shown"""
        form = t[0]
        if form in ("shared", "weak"):
            return self.text(t[1], e) if form == "shared" else None
        if form == "prim":
            return {"string": e, "f64": f"({e} / 2.0).toString()"}.get(t[1], f"{e}.toString()")
        if form == "class" and t[1] in ("Shape", "Circle", "Box", "KidBox"):
            return f"{e}.name()"
        if form == "class" and t[1] == "Drawn":
            return f"{e}.draw()"
        if form == "class" and t[1] in ("Source", "Feed", "Dual"):
            return f"{e}.count().toString()"
        if form == "class" and t[1] == "Equatable":
            return f"{e}.equals(1).toString()"
        if form == "class" and t[1] == "Comparable":
            return f"({e}.compareTo(4) < 0).toString()"
        if form in ("nullable", "vector", "array", "func", "tuple") or form == "class" and t[1] == "Slice":
            return self.method(t, e)
        return None

    def method(self, t, e):
        if t not in self.names:
            name = f"t{len(self.names)}"
            self.names[t] = name
            body = self.body(t)
            if body is None:
                self.names[t] = None
            else:
                self.lines += [f"    static string {name}({show(t)} x) {{"] + ["        " + b for b in body] + ["    }"]
        return self.names[t] and f"Txt::{self.names[t]}({e})"

    def body(self, t):
        form = t[0]
        if form == "nullable":
            x = self.text(t[1], "x")
            return x and ["if (x == null)", '    return "null";', f"return {x};"]
        if form == "tuple":
            xs = [self.text(p, f"x.{i}") for i, p in enumerate(t[1])]
            return None if None in xs else ['return "(" + ' + ' + " " + '.join(xs) + ' + ")";']
        if form == "func":
            if t[2] == VOID:
                return [f"x({', '.join('3' for _ in t[1])});", 'return "done";']
            x = self.text(t[2], "r")
            borrowed = t[2][0] not in ("prim",)
            return x and [f"{show(t[2])} r = x({', '.join('3' for _ in t[1])});", f"return {x};"] if not borrowed else None
        item = t[2][0] if form == "class" else t[1]
        x = self.text(item, "e")
        return x and ['string s = "[";', f"for ({show(item)} e : x)", f'    s += " " + {x};', 'return s + " ]";']

    def program(self):
        return ["class Txt {", "public:"] + self.lines + ["}"] if self.lines else []


def shown(t, v):
    """what Texts prints for the value v at a place of type t"""
    form = t[0]
    if form == "shared":
        return shown(t[1], v)
    if form == "nullable":
        return "null" if v is None else shown(t[1], v)
    if form == "prim":
        if t[1] == "f64":
            half = v / 2
            return str(int(half)) if half == int(half) else repr(half)
        return v if t[1] == "string" else str(v)
    if form == "class":
        if t[1] == "Equatable":
            return "true" if v == 1 else "false"
        if t[1] == "Comparable":
            return "true" if v < 4 else "false"
        if t[1] == "Slice":
            return shown(vector(t[2][0]), v)
        return v[1]
    if form in ("vector", "array"):
        return "[" + "".join(" " + shown(t[1], x) for x in v) + " ]"
    if form == "tuple":
        return "(" + " ".join(shown(p, x) for p, x in zip(t[1], v)) + ")"
    if form == "func":
        return "done" if v[1] is None or t[2] == VOID else shown(t[2], v[1])
    raise ValueError(t)


def title(name, params):
    return name + (f"<{params}>" if params else "")


def parameters(ps):
    out = []
    for i, (marker, t, _) in enumerate(ps):
        # `shared Func<…>[]` would be another type; the names avoid that
        out.append(f"{marker + ' ' if marker else ''}{show(t)} {'xyz'[i]}")
    return ", ".join(out)


def collect(ps, texts, copies):
    """the statements that put what arrived into `r`: texts for the parameters without T, values for those with it"""
    out = []
    for i, (marker, t, _) in enumerate(ps):
        x = "xyz"[i]
        if marker == "weak":
            continue
        if not has_param(t):
            e = texts.text(t, x)
            if e:
                out.append(f"r.text += \" \" + {e};")
        elif copies:
            if t == T:
                out.append(f"r.got.push({x});")
            elif t == nullable(T):
                out.append(f"if ({x} != null) r.got.push({x});")
            elif t in (vector(T), array(T, 2), slice_of(T)):
                out.append(f"for (T e : {x}) r.got.push(e);")
            elif t == tup(T, STRING):
                out.append(f"r.got.push({x}.0);")
            elif t == func(T):
                out.append(f"r.got.push({x}());")
            elif t == func(I32, T):
                out.append(f"r.got.push({x}(3));")
    return out


def arrived(ps, values, args):
    """(texts, values of type T) that collect() gathers for these values, args: the type for T"""
    texts, got = [], []
    for (marker, t, _), v in zip(ps, values):
        if marker == "weak":
            continue
        if not has_param(t):
            if t != HASH:
                texts.append(shown(t, v))
        elif t == T or t == nullable(T) and v is not None:
            got.append(v)
        elif t in (vector(T), array(T, 2), slice_of(T)):
            got += v
        elif t == tup(T, STRING):
            got.append(v[0])
        elif t in (func(T), func(I32, T)):
            got.append(v[1])
    return texts, got


def value_of(name):
    """the value of an argument at run time"""
    return ALL_ARGS[name][3]


def line_of(c, k, t):
    """what the call prints at run time if variant k is chosen with T = t: its number and what arrived"""
    ps = c.params(k)
    texts, got = arrived(ps, [value_of(a) for a in c.args], t)
    if c.call in ("ctor", "base") or not (t and copyable(t) and c.generic(k)) or Texts().text(t, "e") is None:
        got = []
    return " ".join([str(k + 1)] + texts + [shown(t, v) for v in got])


class Program:
    """a program text built from cases. With targets (case id -> (variant, type for T) of the accepted ones) the calls
    print what arrived; without them their result goes to a variable of the wrong type, so that a checker names the
    type of the result and with it the variant and T: V2 or W2<i64>."""

    def __init__(self, targets=None):
        self.targets, self.texts = targets, Texts()
        self.classes, self.asks, self.made, self.runs = [], [], {}, []
        self.at = []            # (index in self.asks, case id, order)

    def variant(self, c, k, k_name, static, copies=False, public=True):
        """the lines of variant k of a case"""
        ps = c.params(k)
        generic, bounds = c.generic(k), c.bounds(k)
        bounds = [b if isinstance(b, str) else show(b) for b in bounds] + (["Copyable"] if copies else [])
        name = "U" if generic and c.call in INSIDE else "T"
        head = name + (f" : {' & '.join(bounds)}" if bounds else "") if generic else ""
        result = f"W{k + 1}<{name}>" if any(has_param(p[1]) for p in ps) else f"V{k + 1}"
        body = [f"{result} r = new {result}();"] + (collect(ps, self.texts, copies) if self.targets else []) + ["return r;"]
        if c.call in ("ctor", "base"):
            body = [f'text = "{k + 1}";'] + [b.replace("r.text", "text") for b in (collect(ps, self.texts, False) if self.targets else [])]
            return [f"    {title('constructor', '')}({parameters(ps)}) {{"] + ["        " + b for b in body] + ["    }"]
        where = " where T : Copyable" if c.call in WHERE and k == 0 else ""
        return [f"    {'static ' if static else ''}own {result} {title('f', head)}({parameters(ps)}){where} {{"] \
            + ["        " + b for b in body] + ["    }"]

    def family(self, c, order, copies):
        """declares the class with the variants of c in this order, once; returns its name"""
        key = c.call, c.variants, order, copies
        if c.call in INSIDE:
            key += c.args           # its calls stand in the class itself
        if key in self.made:
            return self.made[key]
        name = self.made[key] = f"K{len(self.made)}"
        static = c.call in ("static", "hidden", "above") + CLASS_T
        lines = {k: self.variant(c, k, name, static, k in copies) for k in order}
        rest = [ln for k in order for ln in lines[k]]
        if c.call == "ctor" or c.call == "base":
            self.classes += [f"class {name} {{", "public:", '    string text = "";'] + rest + ["}"]
        elif c.call in ("mixin", "asmixin"):
            self.classes += [f"mixin M{name} {{"] + rest + ["}", f"class {name} {{", f"    import M{name};", "}"]
        elif c.call in ("inherited", "imported", "above"):
            first, others = lines[0], [ln for k in order if k for ln in lines[k]]
            if c.call != "imported":
                self.classes += [f"class P{name} {{", "public:"] + first + ["}", f"class {name} : P{name} {{", "public:"] + others + ["}"]
            else:
                self.classes += [f"mixin M{name} {{"] + first + ["}", f"class {name} {{", f"    import M{name};", "public:"] + others + ["}"]
        elif c.call == "hidden":
            others = [ln for k in order if k for ln in lines[k]]
            self.classes += [f"class {name} {{"] + lines[0] + ["public:"] + others + ["}"]
        else:
            head = {"bound": "<T : Comparable<T>>"}.get(c.call, "<T>") if c.call in CLASS_T + WHERE else ""
            self.classes += [f"class {name}{head} {{", "public:"] + rest + (["// body"] if c.call in INSIDE else []) + ["}"]
        return name

    def add(self, c, reverse=False):
        order = tuple(range(len(c.variants)))[::-1 if reverse else 1]
        copies = ()
        target = None
        if self.targets is not None:
            target, args = self.targets[c.id]
            if args is not None and copyable(args) and c.generic(target):
                copies = (target,)
        name = self.family(c, order, copies)
        n = len(self.asks)
        setup, exprs = apart(c.args)
        args = ", ".join(exprs)
        owner = name + {"where": "<Shape>", "holds": "<i64>"}.get(c.call, "")
        made = f"new {owner}()"
        call = {"static": f"{name}::f({args})", "hidden": f"{name}::f({args})", "above": f"{name}::f({args})", "ctor": f"new {name}({args})",
                "given": f"{name}<i64>::f({args})", "body": f"f({args})", "bound": f"f({args})"}.get(c.call, f"k.f({args})")
        if c.call == "asmixin":
            setup = setup + [f"M{name} k = {made};"]
        elif c.call in ("method", "mixin", "inherited", "imported") + WHERE:
            setup = setup + [f"{owner} k = {made};"]
        if any(a.startswith("h-lent") for a in c.args):
            setup = ["Circle[] circles = [new Circle()];"] + [s.replace("Make::circles", "circles") for s in setup]
        self.at.append((n, c.id, reverse))
        if c.call == "base":
            # the arguments of base(…) are parameters or literals: the class below takes what the lines declare
            self.asks.append(("base", name, setup, args, n))
            return
        if self.targets is None:
            last = f"Never r = {call};"
        else:
            ps = c.params(target)
            result = f"W{target + 1}<{show(self.targets[c.id][1])}>" if any(has_param(p[1]) for p in ps) else f"V{target + 1}"
            if c.call == "ctor":
                last = f'{name} r = {call}; print("{c.id} " + r.text);'
            else:
                got = ""
                if copies:
                    e = self.texts.text(self.targets[c.id][1], "one")
                    got = f' for ({show(self.targets[c.id][1])} one : r.got) said += " " + {e};' if e else ""
                last = f'{result} r = {call}; string said = r.name() + r.text;{got} print("{c.id} " + said);'
        self.asks.append(("body" if c.call in INSIDE else "plain", name, setup, last, n))

    def text(self):
        """(program text, {line of a call: (case id, reverse)})"""
        lines = list(PRELUDE)
        for k in (1, 2, 3):
            lines += [f"class V{k} {{", "public:", '    string text = "";', f'    string name() {{ return "{k}"; }}', "}",
                      f"class W{k}<T> {{", "public:", '    string text = "";', "    T[] got = [];",
                      f'    string name() {{ return "{k}"; }}', "}"]
        inside = {}
        ask, at, names = [], {}, {n: (cid, rev) for n, cid, rev in self.at}
        for kind, name, setup, last, n in self.asks:
            if kind == "body":
                inside.setdefault(name, []).append((setup, last, n))
        for ln in self.classes:
            if ln == "// body":
                cls_name = next(x.split()[1].split("<")[0] for x in reversed(lines) if x.startswith("class "))
                for setup, last, n in inside.get(cls_name, []):
                    lines.append(f"    static void a{n}(T x, T? y, T[] v, bool yes) {{")
                    lines += ["        " + s for s in setup]
                    lines.append("        " + last)
                    at[len(lines)] = names[n]
                    lines.append("    }")
            else:
                lines.append(ln)
        for kind, name, setup, last, n in self.asks:
            if kind == "base":
                ps = [s.split(" = ")[0] for s in setup]
                values = [s.split(" = ")[1].rstrip(";") for s in setup]
                lines.append(f"class B{n} : {name} {{")
                lines.append("public:")
                lines.append(f"    constructor({', '.join(ps + ['bool yes'])}) : base({last}) {{ }}")
                at[len(lines)] = names[n]
                lines.append("}")
                if self.targets is not None:
                    ask += [f"    static void a{n}(bool yes) {{", f"        B{n} r = new B{n}({', '.join(values + ['yes'])});",
                            f'        print("{names[n][0]} " + r.text);', "    }"]
                    self.runs.append(f"Ask::a{n}(yes);")
        lines += ["class Ask {", "public:"] + ask
        for kind, name, setup, last, n in self.asks:
            if kind != "plain":
                continue
            lines.append(f"    static void a{n}(bool yes) {{")
            lines += ["        " + s for s in setup]
            lines.append("        " + last)
            at[len(lines)] = names[n]
            lines.append("    }")
            if self.targets is not None:
                self.runs.append(f"Ask::a{n}(yes);")
        lines.append("}")
        lines += self.texts.program()
        lines += ["i32 main(string[] args) {", "    bool yes = args.length == 0;"] + ["    " + r for r in self.runs] + ["    return 0;", "}"]
        return "\n".join(lines) + "\n", at


def apart(names):
    """the lines and expressions of two arguments with variables of their own: the names of the second get a `2`"""
    import re
    setup, exprs = [], []
    for i, a in enumerate(names):
        lines, e, _, _ = ALL_ARGS[a]
        own = [re.match(r"(?:ref )?[\w<>\[\]?]+(?: [\w<>\[\]?]+)? (\w+) = |\([^)]*\) (\w+) = ", ln) for ln in lines]
        own = [next(g for g in m.groups() if g) for m in own if m]
        for x in own if i else []:
            name = rf"\b{x}\b(?!\")"           # not the text "s"
            lines = [re.sub(name, x + "2", ln) for ln in lines]
            e = re.sub(name, x + "2", e)
        setup += lines
        exprs.append(e)
    return setup, exprs


def copyable(t):
    """can a value of the closed type t be copied out of a borrow (R-5.26)?"""
    if t[0] in ("prim", "shared", "weak"):
        return True
    return t[0] in ("nullable", "tuple") and all(copyable(p) for p in ([t[1]] if t[0] == "nullable" else t[1]))


# ---- all cases, and what a run takes

FAMILIES = ("one", "held", "infer", "forms", "parts", "class", "where", "above", "two", "three", "calls")


def all_cases(part="all"):
    """the cases of combos.py --calls by family; part "push" takes a part of the two large ones"""
    from calls import model
    rnd = random.Random(69)
    known = {}

    def alone(a, p):
        if (a, p) not in known:
            known[a, p] = a in ("null", "empty", "condnull") or model.judge(Case("static", [a], [[p]]))[0] == "ok"
        return known[a, p]
    more = {"one": one, "held": held, "infer": lambda: infer(alone), "forms": forms, "parts": parts, "class": class_t, "where": where_clause, "above": lambda: above(rnd, 1500), "two": lambda: two(rnd, 6000),
            "three": lambda: three(rnd, 6000), "calls": lambda: other_calls(rnd, 6000)}
    out, seen = {}, set()
    for name in FAMILIES:
        cases = []
        for c in more[name]():
            if c.id not in seen:
                seen.add(c.id)
                cases.append(c)
        if part == "push" and name in ("one", "infer"):
            # one variant completely, the pairs in a sample
            pick = [c for c in cases if len(c.variants) > 1 or len(c.args) > 1]
            cases = [c for c in cases if len(c.variants) == 1 and len(c.args) == 1] + rnd.sample(pick, len(pick) // 5)
        out[name] = cases
    return out


def judge_all(cases):
    """{case id: outcome of the model}, for a pool of processes"""
    from calls import model
    return {c.id: model.judge(c) for c in cases}
