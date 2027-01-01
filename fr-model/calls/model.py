"""Reference model of overload resolution and type inference (M69, R-4.44, R-7.16, R-7.17, R-7.28, R-10.18).

Written from chapters 4 to 8, 10 and 13 and the statements in the rule catalog, before its author read the resolution
in either checker. It gets the variants and the arguments of a call and says which variant is chosen with which T, or
why none is:

  none        no variant fits (R-7.17, R-10.18)
  ambiguous   several fit, and none is the best (R-7.17)
  infer       the only variant is generic, and its type parameter is not determined (R-4.44, R-7.28)
  type        the only variant takes another type
  bound       what fits violates a constraint (R-7.26, R-7.25)
  marker      what fits demands `mut`, `own`, `shared` or `weak`, and the argument cannot give it (R-5.9, R-5.3, V-9)

The order of variants and arguments never enters (R-7.17/n, R-4.44/b): every step asks about all of them at once.

Where the text left something open, a name in READINGS stands for the other reading; test_model.py and the catalog say
which cases depend on it.
"""

from calls.table import (BOOL, CLASS_T, INSIDE, COPYABLE, F64, HASH, I32, I64, NEW, STRING, T, VOID, ALL_ARGS, Case, array, cls,
                         copyable, has_param, nullable, prim, shared, show, slice_of, subst, vector)

SIGNED = {"i8": 8, "i16": 16, "i32": 32, "i64": 64}
UNSIGNED = {"ui8": 8, "ui16": 16, "ui32": 32, "ui64": 64}
EXACT = {"f32": 24, "f64": 53}           # bits of the integers that the type represents exactly
NUMBERS = [prim(n) for n in (*SIGNED, *UNSIGNED, *EXACT)]

SUPER = {                                # the classes of the table: direct supertypes (R-4.22)
    "Circle": [cls("Shape"), cls("Drawn"), cls("Need")], "KidBox": [cls("Box", I32)], "Feed": [cls("Source", I32)],
    "Dual": [cls("Source", I32), cls("Source", STRING)], "Comparable": [cls("Equatable", T)],
}
CLASSES = {"Shape", "Circle", "Box", "KidBox", "Feed", "Dual"}      # the others are mixins

READINGS = {
    "nullable": "F-57: a value of type `T?` fits no other nullable type: `i32?` not `i64?`, and `Circle?` not `Shape?`",
    "choice": "F-59: the numbers of `c ? 1 : 2` count for T like number literals, not like a value of their common type",
    "literal": "F-65: an array or tuple literal fits exactly if its type without a context is the parameter type",
    "mixin": "F-60: a value of a primitive type or `string` names T for `Equatable<T>`",
    "tie": "F-63: a non-generic variant also wins if each of the two is better for another argument",
    "form": "F-61: an argument of type `shared P?` names `P?` for `shared T` and `weak T`, as `shared P` names `P`",
    "tuple": "F-62: the elements of a tuple literal name T like arguments of their own: `(1, l)` names i64 for `(T, T)`, "
             "and `(l, b)` with an i64 and an i8 is an error; otherwise the first element that has a type decides",
    "open": "F-68: a value whose type is a type parameter does not fit the mixins of its constraints",
}


def widens(t, u):
    """can every value of the number type t be represented exactly in u (R-4.6)?"""
    a, b = t[1], u[1]
    if a in SIGNED:
        return b in SIGNED and SIGNED[a] < SIGNED[b] or b in EXACT and SIGNED[a] <= EXACT[b]
    if a in UNSIGNED:
        return b in UNSIGNED and UNSIGNED[a] < UNSIGNED[b] or b in SIGNED and UNSIGNED[a] < SIGNED[b] \
            or b in EXACT and UNSIGNED[a] <= EXACT[b]
    return a == "f32" and b == "f64"


def holds(n, t):
    """does the integer n fit the number type t (R-4.7)?"""
    a = t[1]
    if a in SIGNED:
        return -(1 << SIGNED[a] - 1) <= n < 1 << SIGNED[a] - 1
    return a in EXACT or 0 <= n < 1 << UNSIGNED[a]


def default(lit):
    """the type of a number literal without a context (R-4.7)"""
    return F64 if lit[0] == "float" else I32 if holds(lit[1], I32) else I64


def is_number(a):
    return a[0] in ("int", "float")


def supertypes(t):
    """every class and mixin that the class type t inherits or imports, itself included (R-4.22)"""
    out, rest = [], [t]
    while rest:
        x = rest.pop()
        if x not in out:
            out.append(x)
            rest += [subst(s, {"T": x[2][0]} if x[2] else {}) for s in SUPER.get(x[1], [])]
    return out


def by_itself(t, mixin):
    """is t a primitive type or `string` that satisfies the built-in mixin (R-13.6 to R-13.8)?"""
    if t[0] != "prim" or t == VOID or mixin[1] not in ("Equatable", "Comparable", "Hashable"):
        return False
    return mixin == HASH or mixin[2] == (t,) and (mixin[1] == "Equatable" or t != BOOL)


def ends(a):
    """the values an argument can come from through `?:` and `??`; a value left of `??` counts without the `?`"""
    if a[0] == "cond":
        return ends(a[1]) + ends(a[2])
    if a[0] == "else":
        left = a[1]
        return [("var", left[1][1], left[2]) if left[0] == "var" else left] + ends(a[2])
    return [a]


class Conflict(Exception):
    """no type parameter can be derived, or an argument has no type (R-4.44)"""


class Model:
    def __init__(self, readings=()):
        self.other = frozenset(readings)
        self.bound = []             # the mixins that a value of the open type parameter fits by its constraint

    # ---- ranks: exact, number, supertype, nullable (R-7.17/b to R-7.17/e)

    def rank_value(self, t, p):
        """rank of a value of type t at a parameter of type p; None: it does not fit. `shared` before the whole type
        does not count here: whether the value can be given away is asked in gives()."""
        if t[0] == "nullable":
            if p[0] != "nullable":
                return None
            r = self.rank_value(t[1], p[1])
            return r if r == 0 or "nullable" not in self.other else None
        if p[0] == "nullable":
            r = self.rank_value(t, p[1])
            return None if r is None else max(r, 3)
        if t[0] == "weak" or p[0] == "weak":
            return 0 if t == p else None
        t, p = strip(t), strip(p)
        if t == p:
            return 0
        if t in NUMBERS and p in NUMBERS:
            return 1 if widens(t, p) else None
        if p[0] == "class" and p[1] == "Slice":
            return 0 if t[0] in ("vector", "array") and t[1] == p[2][0] else None
        if t[0] == "class" and p[0] == "class":
            return 2 if p in supertypes(t) or t == OPEN and p in self.bound else None       # R-4.22/a, R-7.17/r
        return 2 if p[0] == "class" and by_itself(t, p) else None                           # R-4.22/b

    def rank(self, a, p, marker=""):
        """rank of the argument a at a parameter of type p; None: it does not fit"""
        form = a[0]
        if form == "var" and marker == "weak":
            # a `weak` parameter takes a reference to an object; which values can give one is asked in gives()
            t = a[1][1] if a[1][0] == "weak" else a[1]
            return self.rank_value(t, p)
        if form == "var":
            return self.rank_value(a[1], p)
        if form == "mut":
            t = strip(a[1][1])
            # the type at the place (chapter 5, section 7): a copyable value may be replaced through the borrow
            return self.rank_value(t, p) if not copyable(t) or t == strip(p) else None
        if form in ("cond", "else"):            # R-7.17/p
            t = self.natural(a)
            r = None if t is None else self.rank_value(t, p)
            if r is not None:
                return r
            r = worst([self.rank(e, p) for e in ends(a)])
            # the ends that adapt take the type of the parameter; then they need a common type as always (R-8.9)
            sides = [e if e[0] == "var" or p[0] == "class" and is_number(e) else ("var", p, "temp") for e in ends(a)]
            while r is not None and len(sides) > 1:
                t = self.common(*sides[:2])
                sides = [] if t is None else [("var", t, "temp")] + sides[2:]
            return r if sides else None
        if form == "null":
            return 0 if p[0] == "nullable" else None
        if p[0] == "nullable":
            r = self.rank(a, p[1])
            return None if r is None else max(r, 3)
        p = strip(p)
        if is_number(a):
            if p in NUMBERS:
                if form == "float":
                    return 0 if p == F64 else 1 if p[1] == "f32" else None
                return None if not holds(a[1], p) else 0 if p == default(a) else 1
            return 2 if p[0] == "class" and by_itself(default(a), p) else None              # R-4.22/c
        if form == "list":                      # R-7.17/o
            if p[0] == "class" and p[1] == "Slice":
                item = p[2][0]
            elif p[0] == "vector" or p[0] == "array" and p[2] == len(a[1]):
                item = p[1]
            else:
                return None
            return self.exactly(a, p, worst([0] + [self.rank(x, item) for x in a[1]]))
        if form == "tuple":
            if p[0] != "tuple" or len(p[1]) != len(a[1]):
                return None
            return self.exactly(a, p, worst([self.rank(x, q) for x, q in zip(a[1], p[1])]))
        assert form == "lambda", a
        if p[0] != "func" or p[1] != a[1]:      # R-7.17/q, R-10.18/a
            return None
        if a[2] is None or p[2] == VOID:
            return 0 if a[2] is None and p[2] == VOID else None         # R-10.18/e
        return None if self.rank(a[2], p[2]) is None else 0

    def exactly(self, a, p, r):
        return 0 if r and "literal" in self.other and self.natural(a) == p else r

    # ---- the type an argument has without a context

    def natural(self, a):
        """R-4.7, R-4.32, R-4.35, R-8.9, R-6.18, R-10.4; None if it has none (`null`, `[]`, a literal that is an error)"""
        form = a[0]
        if form == "var":
            return a[1]
        if form == "mut":
            return self.natural(a[1])
        if is_number(a):
            return default(a)
        if form == "list":
            first = self.natural(a[1][0]) if a[1] else None
            if first is None or any(self.rank(x, first) is None for x in a[1][1:]):
                return None
            return vector(first)
        if form == "tuple":
            ts = [self.natural(x) for x in a[1]]
            return None if None in ts else ("tuple", tuple(ts))
        if form == "lambda":
            r = VOID if a[2] is None else self.natural(a[2])
            return None if r is None else ("func", a[1], r)
        if form == "null":
            return None
        return self.common(*(ends(a) if form == "else" else (a[1], a[2])))

    def common(self, a, b):
        """the type of a choice between a and b (R-8.9): numbers take the common type, otherwise one side takes the other"""
        t, u = self.natural(a), self.natural(b)
        if t is None and u is None:
            return None
        if t is not None and u is not None and "shared" in (t[0], u[0]) and t[0] != u[0]:
            # one shared side makes the whole one shared (R-8.9)
            r = self.common(("var", strip(t), "temp"), ("var", strip(u), "temp"))
            return r and shared(r)
        if t is None or u is None:
            if "null" in (a[0], b[0]):
                return nullable(t or u)
            # `[]` beside a value with a type
            t, a, b = (t, a, b) if u is None else (u, b, a)
            return t if self.rank(b, t) is not None else None
        if t in NUMBERS and u in NUMBERS:
            if is_number(a) != is_number(b):        # a literal beside a value takes its type (R-4.7)
                (lit, v) = (a, u) if is_number(a) else (b, t)
                if self.rank(lit, v) is not None:
                    return v
            whole = [n for n in NUMBERS if n[1] not in EXACT] if t[1] not in EXACT and u[1] not in EXACT else NUMBERS
            both = [n for n in whole if all(x == n or widens(x, n) for x in (t, u))]
            best = [n for n in both if all(m == n or widens(n, m) for m in both)]
            return best[0] if best else None
        if self.rank(b, t) is not None:
            return t
        return u if self.rank(a, u) is not None else None

    # ---- deriving T (R-4.44, R-7.28)

    def derive(self, params, args):
        """the type that the arguments name for T; Conflict if they name none (R-4.44/k) or several (R-4.44/i)"""
        exact, composed, plain, lent, functions, numbers = [], [], [], [], [], []
        for (marker, p, _), a in zip(params, args):
            if not has_param(p):
                continue
            q = p[1] if p[0] == "nullable" else p
            if a[0] == "lambda" and q[0] == "func":                         # R-7.28/e
                if len(q[1]) == len(a[1]):
                    for x, y in zip(q[1], a[1]):
                        exact += self.match(x, y)
                if has_param(q[2]) and a[2] is not None:
                    if not a[4 - 1] and only_numbers(a[2], self.other):
                        numbers += ends(a[2])
                    else:
                        composed += self.match(q[2], self.typed(a[2]))
            elif q != T:
                leaves = [] if a[0] == "var" else parts_for(q, a)
                if a[0] in ("var", "mut", "cond", "else"):
                    t = self.typed(a)
                    exact += self.match(q, strip(t[1] if t[0] == "nullable" else t))
                elif leaves is None or not leaves:
                    pass                                                    # `null`, `[]`, or it does not fit anyway
                elif all(only_numbers(x, self.other) for x in leaves):
                    numbers += [e for x in leaves for e in ends(x)]
                else:
                    names = self.elements(q, a)
                    composed += names if "tuple" in self.other else names[:1]
            elif a[0] == "null" or a == ("list", ()):
                pass
            elif a[0] == "lambda":
                functions.append(self.typed(a))                             # R-7.28/f, R-4.44/f
            elif only_numbers(a, self.other):
                numbers += ends(a)
            else:
                t = self.typed(a)
                if p[0] == "nullable" and t[0] == "nullable":
                    t = t[1]
                if marker in ("shared", "weak"):
                    # the form belongs to the parameter
                    plain.append(t if t[0] == "nullable" and "form" not in self.other else strip(t))
                elif marker == "own" or t[0] != "shared":
                    plain.append(t)                                         # R-7.28/b
                else:
                    lent.append(strip(t))
        # the stages: the first one that names a type counts (R-4.44/c to R-4.44/h). An argument `shared P` that is only
        # borrowed names P, but only if no other argument determines T (R-7.28/c)
        for names in (exact, composed, plain or lent, functions):
            if len(set(names)) > 1:
                raise Conflict(f"{' and '.join(sorted(set(map(show, names))))} for T")
            if names:
                if names[0] == VOID:
                    raise Conflict("`void` is no type argument")            # R-7.28/g
                return names[0]
        if not numbers:
            raise Conflict("no argument names T")
        return F64 if any(x[0] == "float" for x in numbers) else I64 if I64 in map(default, numbers) else I32

    def elements(self, p, a):
        """the types that the literal a names for T, element by element"""
        if a[0] == "null" or p == T and "tuple" in self.other and only_numbers(a, self.other):
            return []
        if a[0] == "tuple" and p[0] == "tuple" and len(p[1]) == len(a[1]):
            return [n for q, x in zip(p[1], a[1]) if has_param(q) for n in self.elements(q, x)]
        return self.match(p, self.typed(a))

    def typed(self, a):
        t = self.natural(a)
        if t is None:
            raise Conflict("an argument has no type without a context")
        return t

    def match(self, p, t):
        """the types that T gets if p with it is to be the type t; [] if t says nothing about T"""
        if p == T:
            return [t]
        if not has_param(p):
            return []
        if p[0] == "nullable":
            return self.match(p[1], t[1] if t[0] == "nullable" else t)
        if p[0] == "class" and p[1] == "Slice" or p[0] in ("vector", "array"):
            item = p[2][0] if p[0] == "class" else p[1]
            return self.match(item, t[1]) if t[0] in ("vector", "array") else []
        if p[0] == "class":
            if by_itself(t, cls(p[1], t)) and "mixin" in self.other:
                return [t]
            found = {tuple(self.match(x, y)) for s in (supertypes(t) if t[0] == "class" else []) if s[1] == p[1]
                     for x, y in zip(p[2], s[2])}
            return list(found.pop()) if len(found) == 1 else []         # several imports have to agree (R-7.28/d)
        if p[0] == "tuple" and t[0] == "tuple" and len(p[1]) == len(t[1]):
            return [n for x, y in zip(p[1], t[1]) for n in self.match(x, y)]
        if p[0] == "func" and t[0] == "func" and len(p[1]) == len(t[1]):
            return [n for x, y in zip(p[1] + (p[2],), t[1] + (t[2],)) for n in self.match(x, y)]
        return []

    # ---- markers and constraints

    def gives(self, marker, p, a):
        """can the argument a give what the marker of a parameter of type p demands (R-7.17/k, R-7.17/l)?"""
        if (a[0] == "mut") != (marker == "mut"):
            return False
        if marker in ("", "mut"):
            return True
        for e in ends(a):
            if e[0] == "lambda":
                if not e[4] or marker == "weak":
                    return False                # its borrows end with the call (R-10.16); `weak` needs a shared value (R-4.41)
            elif e[0] == "var":
                t = e[1][1] if e[1][0] == "nullable" else e[1]
                if marker == "weak":
                    if t[0] not in ("shared", "weak"):
                        return False            # V-6, V-13
                elif marker == "shared":
                    if t[0] == "weak" or t[0] != "shared" and not copyable(t) and e[2] == "lent":
                        return False            # a borrowed value never becomes a shared one (chapter 5, section 4.4)
                elif t[0] == "shared" and strip(p[1] if p[0] == "nullable" else p) == (p[1] if p[0] == "nullable" else p) \
                        or not copyable(t) and e[2] == "lent":
                    return False                # `shared` never becomes `own` (V-9); only an owner gives up (R-5.3)
            elif marker == "weak":
                return False
        return True

    def meets(self, t, bound):
        """does the type argument t satisfy the constraint (R-7.25, R-7.26, R-7.29, R-4.42)?"""
        if bound == COPYABLE:
            return copyable(t)
        if bound == NEW:
            return t[0] == "class" and t[1] in CLASSES
        if t[0] == "tuple" and bound[1] in ("Equatable", "Comparable", "Hashable"):
            return all(self.meets(x, bound) for x in t[1])          # R-4.50
        if by_itself(strip(t), subst(bound, {"T": strip(t)})):
            return t[0] != "weak"
        return t[0] == "class" and subst(bound, {"T": t}) in supertypes(t)

    # ---- the choice

    def call(self, case):
        """("ok", variant, type for T or None) or (one of the reasons above, text)"""
        args = [ALL_ARGS[n][2] for n in case.args]
        fitting, why = [], []
        self.bound = supertypes(cls("Comparable", OPEN)) if case.call == "bound" and "open" not in self.other else []
        ks = [k for k in range(len(case.variants)) if not (case.call == "hidden" and k == 0)]
        for k in ks:
            params = case.params(k)
            t = None
            if case.call == "given":
                params = [(m, subst(p, {"T": I64}), b) for m, p, b in params]
                t = I64 if any(has_param(p) for _, p, _ in case.params(k)) else None
            elif case.call in INSIDE:
                # T stays a type of its own there: only a value of type T fits it (R-7.17)
                params = [(m, subst(p, {"T": OPEN}), b) for m, p, b in params]
                t = T if any(has_param(p) for _, p, _ in case.params(k)) else None
            elif case.generic(k):
                try:
                    t = self.derive(params, args)
                except Conflict as e:
                    why.append(("infer", str(e)))
                    continue
                params = [(m, subst(p, {"T": t}), b) for m, p, b in params]
            ranks = [self.rank(inner(a) if case.call in INSIDE else a, p, m) for (m, p, _), a in zip(params, args)]
            if None in ranks:
                i = ranks.index(None)
                why.append(("type", f"argument {i + 1} does not fit {show(params[i][1])}"))
                continue
            fitting.append((k, t, ranks, params, case.generic(k)))
        if not fitting:
            return why[0] if len(ks) == 1 else ("none", "; ".join(w for _, w in why))
        good = [v for v in fitting if not self.complaint(v, args)]
        if not good:                            # R-7.17/m, R-7.17/j
            kinds = {self.complaint(v, args) for v in fitting}
            return ("bound" if kinds == {"bound"} else "marker" if kinds == {"marker"} else "bound or marker"), "nothing else fits"
        best = [v for v in good if all(w is v or self.beats(v, w) for w in good)]           # R-7.17/g
        if not best:
            # R-7.17/i, R-10.18/c
            return "ambiguous", "variants " + ", ".join(str(v[0] + 1) for v in good)
        k, t, _, params, _ = best[0]
        if t and t[0] == "nullable" and t[1][0] == "shared" and any(m == "weak" for m, _, _ in params):
            return "type", "`weak` before a type that is `shared P?`"
        return "ok", k, t

    def complaint(self, v, args):
        k, t, _, params, generic = v
        if generic and any(not self.meets(t, b) for _, _, bs in params for b in bs):
            return "bound"
        return None if all(self.gives(m, p, a) for (m, p, _), a in zip(params, args)) else "marker"

    def better(self, v, w, i):
        """is v better than w for argument i: the lower rank, with equal ranks the more special type (R-7.17/f)"""
        if v[2][i] != w[2][i]:
            return v[2][i] < w[2][i]
        p, q = strip(v[3][i][1]), strip(w[3][i][1])
        return p != q and self.rank_value(p, q) is not None

    def beats(self, v, w):
        n = range(len(v[2]))
        more, less = any(self.better(v, w, i) for i in n), any(self.better(w, v, i) for i in n)
        if more != less:
            return more
        return (not more or "tie" in self.other) and w[4] and not v[4]      # R-7.17/h


OPEN = cls("T")           # the type parameter of a class in its body, printed as `T`


def inner(a):
    """an argument in the body of `K<T>`: T in its type is the open one"""
    return ("var", subst(a[1], {"T": OPEN}), a[2]) if a[0] == "var" else a


def strip(t):
    """the type without `shared` or `weak` before the whole"""
    if t[0] == "nullable":
        return nullable(strip(t[1]))
    return t[1] if t[0] in ("shared", "weak") else t


def worst(ranks):
    return None if None in ranks else max(ranks)


def only_numbers(a, other):
    return is_number(a) or a[0] in ("cond", "else") and "choice" in other and all(map(is_number, ends(a)))


def parts_for(p, a):
    """the parts of the literal a that stand where p has T; None if the literal does not fit p"""
    if p == T:
        return [a]
    if a[0] == "list" and (p[0] in ("vector", "array") or p[0] == "class" and p[1] == "Slice"):
        items = [parts_for(p[2][0] if p[0] == "class" else p[1], x) for x in a[1]]
    elif a[0] == "tuple" and p[0] == "tuple" and len(p[1]) == len(a[1]):
        items = [parts_for(q, x) for q, x in zip(p[1], a[1]) if has_param(q)]
    else:
        return None
    return None if None in items else [x for xs in items for x in xs]


def judge(case, readings=()):
    return Model(readings).call(case)


def depends(case):
    """the readings with which the outcome is another one"""
    first = judge(case)
    return [r for r in READINGS if judge(case, [r])[:3] != first[:3]]


def expected_type(case, outcome):
    """what a checker calls the type of the result: V2, or W2<i64>"""
    _, k, t = outcome
    return f"W{k + 1}<{show(t)}>" if any(has_param(p) for _, p, _ in case.params(k)) else f"V{k + 1}"


# ---- what a checker says about a rejected call

MISFIT = {"R-4.6", "R-4.7", "R-4.22", "R-4.31", "R-4.32", "R-4.34", "R-4.41", "R-4.43", "R-6.1", "R-10.14"}
MARKED = {"R-4.41", "R-5.3", "R-5.9", "R-10.16"}
OWN = {"R-4.7", "R-4.22", "R-4.40", "R-8.9", "R-8.26", "R-10.14"}


def rules(case, outcome):
    """the rules that the first message about a rejected call may name. An argument that is an error by itself is
    reported as such (R-7.17), and so is a lambda that only its result keeps from fitting (R-10.18)."""
    args = [ALL_ARGS[n][2] for n in case.args]
    m = Model()
    own = OWN if any(a[0] in ("lambda", "cond", "else") or a != ("null",) and m.natural(a) is None for a in args) else set()
    marked = MARKED if any(a[0] == "mut" for a in args) else set()
    return {"none": {"R-7.17", "R-10.18"} | own | marked,
            "ambiguous": {"R-7.17"},
            "infer": {"R-4.44", "R-7.25", "R-7.26"} | own | MISFIT,
            "type": MISFIT | own | marked | {"R-4.44"},
            "bound": {"R-7.25", "R-7.26"},
            "marker": MARKED | {"R-7.17"},
            "bound or marker": MARKED | {"R-7.17", "R-7.25", "R-7.26"}}[outcome[0]]


def misnamed(case, outcome, found):
    """what is wrong with the first message (rules, text) about a call that the model rejects; None if nothing"""
    names, text = found
    if names[0] not in rules(case, outcome):
        return f"names {names[0]}"
    if names[0] == "R-7.17" and ("ambiguous" in text) != (outcome[0] != "none"):
        return "says ambiguous" if "ambiguous" in text else "says that nothing fits"
    return None
