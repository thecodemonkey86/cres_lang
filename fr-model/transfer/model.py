"""Reference model for transferability (M68): may a value of this type get into another thread?

Written from the specification only: Chapter 16 (R-16.7 to R-16.10), Chapter 7 (R-7.25, R-7.26, R-7.29), Chapter 4
(R-4.41 to R-4.43, R-4.52) and Chapter 6 (R-6.20). Every step names the statement of "Cres Rule Catalog.md" it
follows from (ids like "R-16.7/f").

The model works with closed types, that is, types without type parameters. A checker has to answer for generic code
once and for all, so it computes with open type parameters; the model puts closed types in their place, one after the
other, and asks for each of them. That makes it slow, but it needs none of the approximations of the checkers
(section 24z of the design decisions), and a fault in their handling of open types cannot be in the model as well.

The question for one closed type is the greatest fixpoint of R-16.7/b and /m, and Model.reach computes it by its definition:
follow everything a value of the type can hold (fields, base classes, subclasses, importing classes); the type is
transferable if nothing on the way is `weak`, a function value or `shared` before a type that is not copyable.

A type parameter `T : Transferable` of generic code stands for every type, because the constraint excludes nothing (F-55,
F-56), but a value of the type T counts as transferable (R-16.8). So a closed type at the place of T carries a note about
what is known there. What is known about T holds for the parts of the type that T stands for, but not for the type
arguments of a class (R-16.7/l), and only as long as T is open: if a head says what T is, the class below holds that
type (`Kid<U> : Two<U, shared Box>` for `Two<T, T>` is `Kid<shared Box>`). Therefore the note also says which type
parameter it belongs to; see settle. A type parameter of a class below gets its note from the checked type alone,
whatever its own constraints are (R-16.7/o); only one that the head leaves open counts as in the body (R-16.7/g).

Section 24z of the design decisions names two things where a checker may reject more than that: a type that grows without
end (Answer.grown), and that a constraint `U : Of<V>` tells a checker nothing about V. For the second one the model
answers in two readings:

  RULE   as described above; if it finds a type argument with which the type is not transferable, a checker must reject
  LOOSE  `U : Of<V>` only asks whether U is some `Of<...>`; if only this reading finds one, a checker may reject

A type parameter without `Transferable` can stand for anything that meets its constraints (R-16.8, R-16.7/g), also
for classes that this program does not contain: IMAGINARY is such a class. It meets every constraint that a class can
meet, `Equatable<i32>` as well (R-13.6), and it has a field `shared Box`.
Where the constraints of an open type parameter fit no such class and only types that can cross, like
`Copyable & Equatable<i32>`, the model is more lenient than R-16.7/g (test n122 of chapter 16); programs.py and table.py
do not write such constraints.
"""

import itertools
import math
from collections import namedtuple

from transfer.terms import (COPYABLE, I32, NEW, STRING, TRANSFERABLE, Decl, cls, depth, nullable, params_of, parts,
                            rebuild, shared, show, size, subst, subterms, tup, vector, weak)

RULE, LOOSE = "rule", "loose"
WHOLE, OPEN = 1, 2
# notes about a closed type that stands at the place of a type parameter, the weakest first
NOTHING = 0         # nothing is known about it (R-16.8)
SAFE = 2            # transferable, because T or the whole that it is a part of is (R-16.8, R-16.7/l)
COPIED = 3          # transferable and copyable: X where `shared X` is transferable (R-16.7/h)
IMAGINARY = cls("Imaginary")
BOX = cls("Box")

# ok: transferable; why: "" or the reading that says no; witness: {type parameter: closed type}; path: how a value of
# the type gets to the part that must not cross; grown: 0, or if a type became deeper than the model follows, whether
# all its parts are transferable (WHOLE) or not (OPEN: the answer stays open, so the type counts as not
# transferable, R-16.7/k)
Answer = namedtuple("Answer", "ok why witness path grown")


class TooLarge(Exception):
    """more types than the model follows; the answer stays open and is counted apart"""


# ---- closed types, some of them at the place of a type parameter: ("known", note, t, who).
# who: (number of the type parameter within the type, and from there the way to a part of what it stands for)

def plain(t):
    """t without the notes about type parameters"""
    if t[0] == "known":
        return plain(t[2])
    ps = parts(t)
    return rebuild(t, [plain(p) for p in ps]) if ps else t


def is_nullable(t):
    return t[0] == "nullable" or t[0] == "known" and is_nullable(t[2])


def not_null(t):
    """X for the type X?"""
    if t[0] == "known":
        return ("known", t[1], not_null(t[2]), t[3] + ("?",)) if is_nullable(t[2]) else t
    return not_null(t[1]) if t[0] == "nullable" else t


def opened(t):
    """a type at the place of a type parameter, with the note moved to its parts: what is known about T holds for the
    parts of `X?`, `X[]`, `X[n]`, `(X, Y)` and `shared X`, but not for the type arguments of a class (R-16.7/l)"""
    if t[0] != "known":
        return t
    _, note, inner, who = t
    if inner[0] == "nullable":
        return ("nullable", not_null(t))
    if note < SAFE or inner[0] in ("class", "func"):
        note = NOTHING
    elif inner[0] == "shared":
        note = COPIED
    elif inner[0] != "tuple":
        note = SAFE         # a vector and an array are not copyable, whatever their elements are
    ps = parts(inner)
    return rebuild(inner, [("known", note, p, who + (i,)) for i, p in enumerate(ps)]) if ps else inner


def nulls(t):
    """the types with a note that not_null opens"""
    if t[0] == "known":
        return [t] if is_nullable(t[2]) else []
    return nulls(t[1]) if t[0] == "nullable" else []


# What a match says about the type parameters of the checked type, besides the type arguments: ("form", t) the head says
# what the type t with a note is, ("same", a, b) both are the same type. matches collects it at args[FACTS].
FACTS = ""


def join(a, b):
    """(the type that stands at both places, facts)"""
    if a == b:
        return a, ()
    if a[0] == "known" and b[0] == "known":
        return a, (("same", a, b),)
    if is_nullable(a):
        x, facts = join(not_null(a), not_null(b))
        return nullable(x), facts + tuple(("form", y) for y in nulls(a) + nulls(b))
    facts = tuple(("form", x) for x in (a, b) if x[0] == "known")
    a, b = opened(a), opened(b)
    ps = []
    for x, y in zip(parts(a), parts(b)):
        x, more = join(x, y)
        ps.append(x)
        facts += more
    return rebuild(a, ps) if ps else a, facts


def settle(args):
    """the type arguments of a match with all that its facts say: a type parameter whose form the head gives is replaced
    by that form, two that are the same type share what is known about them, and the rest gets new numbers"""
    args = dict(args)
    facts = args.pop(FACTS, ())
    same = {}

    def find(who):
        while True:
            if len(who) > 1:
                who = find(who[:-1]) + who[-1:]
            if who not in same:
                return who
            who = same[who]

    links = [(f[1][3], f[2][3]) for f in facts if f[0] == "same"]
    while links:
        a, b = map(find, links.pop())
        if a != b:
            a, b = sorted((a, b), key=lambda who: (len(who), repr(who)), reverse=True)
            for k in [k for k in same if k[:len(a)] == a]:
                # what was known about the parts of a is known about those of b
                links.append((b + k[len(a):], same.pop(k)))
            same[a] = b
    form = {find(f[1][3]) for f in facts if f[0] == "form"}
    notes, numbers = {}, {}
    todo = [x for f in facts for x in f[1:]] + [x for t in args.values() for x in noted(t)]
    while todo:
        t = todo.pop()
        who = find(t[3])
        if notes.get(who, -1) < t[1]:
            notes[who] = t[1]
            if who in form:
                todo += noted(opened(t))

    def done(t):
        if t[0] != "known":
            ps = parts(t)
            return rebuild(t, [done(p) for p in ps]) if ps else t
        who = find(t[3])
        t = ("known", notes[who], t[2], who)
        return done(opened(t)) if who in form else t[:3] + ((numbers.setdefault(who, len(numbers)),),)

    return {u: done(t) for u, t in args.items()}


def noted(t):
    """the types with a note in t"""
    return [t] if t[0] == "known" else [x for p in parts(t) for x in noted(p)]


def matches(head, t, args=None):
    """every choice of the type parameters in head with which head is the closed type t (R-16.7/f and /i)"""
    args = args or {}
    if head[0] == "param":
        u = head[1]
        if u not in args:
            return [{**args, u: t}]
        if plain(args[u]) != plain(t):
            return []
        x, facts = join(args[u], t)
        return [{**args, u: x, FACTS: args.get(FACTS, ()) + facts}]
    if head[0] == "nullable":
        if not is_nullable(t):
            return []
        known = {**args, FACTS: args.get(FACTS, ()) + tuple(("form", x) for x in nulls(t))}
        out = matches(head[1], not_null(t), known)
        if head[1][0] == "param":
            # X?? is X?, so U? is the type X? with U = X and with U = X? (R-6.20)
            out += matches(head[1], t, args)
        return out
    if is_nullable(t):
        return []
    if t[0] == "known":
        args = {**args, FACTS: args.get(FACTS, ()) + (("form", t),)}
        t = opened(t)
    if head[0] != t[0] or head[0] == "prim" and head != t or head[0] == "class" and head[1] != t[1] \
            or head[0] == "array" and head[2] != t[2] or len(parts(head)) != len(parts(t)):
        return []
    found = [args]
    for h, p in zip(parts(head), parts(t)):
        found = [m for f in found for m in matches(h, p, f)]
    return found


class Model:
    """the question of R-16.7 for one program; types: closed types to put in place of the type parameters of generic
    code; free: how many of them also for a type parameter of a class that its head leaves open"""

    def __init__(self, program, types, reading=RULE, free=60, most=20000):
        self.program = program
        self.types = types
        self.free = types[:free]
        self.reading = reading
        self.most = most
        self.limit = 12
        self.yes, self.no = set(), {}
        self.grown = 0
        # size of the types that one closed type may still lead to, those in the rests of growing types included
        self.work = math.inf
        self.rests = {}
        imaginary = Decl("Imaginary", fields=[shared(BOX)])
        self.decls = {**program.decls, "Imaginary": imaginary}
        # class -> [(class below it or importing it, that class's supertype over its own type parameters)]
        self.below = {}
        for name, d in program.decls.items():
            if d.kind == "class":
                for s in program.supertypes(d.me):
                    self.below.setdefault(s[1], []).append((name, s))
        self.levels = max([0] + [depth(s) for heads in self.below.values() for _, s in heads])

    # ---- constraints (R-7.25, R-7.26, R-7.29, R-4.42)

    def copyable(self, t):
        """R-5.26"""
        form = t[0]
        if form in ("prim", "shared", "weak") or form == "known" and t[1] == COPIED:
            return True
        if form == "known":
            return self.copyable(t[2])
        if form in ("nullable", "tuple"):
            return all(map(self.copyable, parts(t)))
        return form == "class" and self.decls[t[1]].kind == "enum" and not self.decls[t[1]].fields

    def compares(self, t, bound):
        """the constraints that values without a class meet as well (R-4.42, R-4.50)"""
        if bound[2] and bound[2][0] != t or t[0] in ("weak", "nullable"):
            return False
        if t[0] == "prim":
            return bound[1] != "Comparable" or t[1] != "bool"
        if t[0] == "shared":
            return self.meets(t[1], cls(bound[1], *[t[1]] * len(bound[2])))
        if t[0] == "tuple":
            return all(self.meets(p, cls(bound[1], *[p] * len(bound[2]))) for p in parts(t))
        return t[0] == "class" and self.decls[t[1]].kind == "enum" and not self.decls[t[1]].fields \
            and bound[1] != "Comparable"

    def meets(self, t, bound):
        """does the closed type t meet the constraint? `Transferable` is not asked here"""
        if bound == TRANSFERABLE:
            return True
        if bound == COPYABLE:
            return self.copyable(t)
        if bound == NEW:
            return t[0] == "class" and self.decls[t[1]].kind == "class" and self.decls[t[1]].new
        if t == IMAGINARY:
            return True
        if bound[1] in ("Comparable", "Equatable", "Hashable") and self.compares(t, bound):
            return True
        return t[0] == "class" and self.decls[t[1]].kind != "enum" and (t == bound or bound in self.program.supertypes(t))

    def exists(self, params, args, free=()):
        """is there a class with these type arguments? A choice that violates a constraint is none; only
        `Transferable` excludes nothing (R-16.7/j, F-55). What the constraint of another type parameter says about one
        of free, those that the head leaves open, does not count (R-16.7/g)"""
        closed = {u: plain(t) for u, t in args.items()}
        if free and self.reading == RULE:
            return all(self.meets_some(closed[u], b if isinstance(b, str) else
                                       subst(b, {v: t for v, t in closed.items() if v == u or v not in free}))
                       for u, bounds in params for b in bounds)
        if self.reading == LOOSE:
            return all(self.meets_some(closed[u], b if isinstance(b, str) else subst(b, {u: closed[u]}))
                       for u, bounds in params for b in bounds)
        return all(self.meets(closed[u], b if isinstance(b, str) else subst(b, closed)) for u, bounds in params for b in bounds)

    def meets_some(self, t, bound):
        """meets, with any type at the place of the type parameters that are left in the constraint"""
        if isinstance(bound, str) or not params_of(bound) or t == IMAGINARY:
            return self.meets(t, bound)
        return t[0] == "class" and self.decls[t[1]].kind != "enum" \
            and any(matches(bound, s) for s in [t] + self.program.supertypes(t))

    def values(self, bounds, types, who):
        """those of types that a type parameter with these constraints can stand for (R-16.8, R-16.7/g and /l)"""
        note = SAFE if TRANSFERABLE in bounds else NOTHING
        return [("known", note, t, who) for t in types
                if all(self.meets(t, b) for b in bounds if isinstance(b, str) or not params_of(b))]

    # ---- what a value holds

    def under(self, name, head, t):
        """the types of the class `name` whose values a place of the type t can hold; head is its supertype there"""
        params = self.decls[name].params
        for args in map(settle, matches(head, t)):
            # a type parameter of the class that nothing fixes counts as in its body (R-16.7/g)
            free = [(u, bounds) for u, bounds in params if u not in args]
            for more in itertools.product(*[self.values(bounds, self.free, (u,)) for u, bounds in free]):
                self.work -= 10     # about as much time as so many types take
                chosen = {**args, **{u: t for (u, _), t in zip(free, more)}}
                if self.exists(params, chosen, [u for u, _ in free]):
                    # closed from here on: what the constraints leave out is left out of the fields as well (R-16.7/n)
                    yield cls(name, *[chosen[u] for u, _ in params])

    def own(self, t):
        """types of the fields of the class itself; for an enum its data, for `Map` and `Set` their type arguments
        (R-16.7/e)"""
        args = {u: a for (u, _), a in zip(self.decls[t[1]].params, t[2])}
        return [subst(f, args) for f in self.decls[t[1]].fields]

    def fields(self, t):
        """types of the fields of the class and of its base classes"""
        out = self.own(t)
        while self.decls[t[1]].base:
            args = {u: a for (u, _), a in zip(self.decls[t[1]].params, t[2])}
            t = subst(self.decls[t[1]].base, args)
            out += self.own(t)
        return out

    def held(self, t):
        """[type] a value of the type t can hold directly; None: t itself must not cross"""
        form = t[0]
        if form == "known":
            return [] if t[1] >= SAFE else [t[2]]
        if form in ("weak", "func"):
            return None
        if form == "shared":
            # nothing changes before a copyable type (R-16.7/h, R-4.52)
            return [t[1]] if self.copyable(t[1]) else None
        if form != "class":
            return parts(t)
        kind = self.decls[t[1]].kind
        if kind == "enum":
            return self.own(t)
        out = self.fields(t) if kind == "class" else []
        for name, head in self.below.get(t[1], []):
            for x in self.under(name, head, t):
                # a value of the type can be one of a subclass (R-16.7/f), one of a mixin type is one of an
                # importing class (R-16.7/a and /c)
                out += self.own(x) if kind == "class" else self.fields(x)
        return out

    def rest(self, t):
        """a type that became too deep: are all parts transferable that lie deeper than any head reaches? (R-16.7/k)"""
        if t not in self.rests:
            before, self.rests[t], lower = self.grown, WHOLE, [t]
            for _ in range(self.levels + 1):
                # what is known to be transferable is so with all its parts
                lower = [p for x in lower for p in ([x] if x[0] == "known" and x[1] >= SAFE else parts(opened(x)))]
            done = set()
            while lower and self.rests[t] == WHOLE:
                # each type once: one that contains itself twice has more parts than anybody can count
                x = lower.pop()
                if x not in done:
                    done.add(x)
                    lower += parts(x)
                    if self.reach([x]):
                        self.rests[t] = OPEN
            self.grown = before
        return self.rests[t]

    def start(self, t):
        """the limits for the question about the closed type t"""
        self.limit = max(depth(plain(t)), self.levels) + 4
        self.work = 1000 * self.most

    def reach(self, types, seen=()):
        """None if values of these types can cross, otherwise the way to a part that cannot; seen counts as
        transferable (greatest fixpoint, R-16.7/b and /m). Notes in self.grown that a type became deeper than self.limit"""
        way = {t: None for t in types}
        way.update({t: None for t in seen})
        todo, deep, work = [t for t in types if t not in seen], [], 40 * self.most
        while todo:
            t = todo.pop()
            if t in self.yes:
                continue
            work -= size(t, work)
            self.work -= 1 + size(t, work)
            if work < 0 or self.work < 0:
                raise TooLarge
            if t[0] == "class" and depth(plain(t)) > self.limit:
                deep.append(t)
                continue
            if len(way) > self.most:
                raise TooLarge
            more = None if t in self.no else self.held(t)
            if more is None:
                path, x = [], t
                while x is not None:
                    path.insert(0, x)
                    x = way[x]
                if not seen:
                    for x in path:
                        self.no.setdefault(x, True)
                return path
            for x in more:
                if x not in way:
                    way[x] = t
                    todo.append(x)
        if not seen and not deep:
            self.yes.update(way)
        self.grown = max([self.grown] + [self.rest(t) for t in deep])
        return None

    # ---- questions

    def choices(self, params, few=None):
        """every choice of closed types for the type parameters of generic code"""
        values = [self.values(bounds, self.types, (u,))[:few] for u, bounds in params]
        for chosen in itertools.product(*values):
            args = {u: t for (u, _), t in zip(params, chosen)}
            if self.exists(params, args):
                yield args

    def refuted(self, t, params=(), few=None):
        """(choice of the type parameters with which t is not transferable, way to the part), or None. The choices are
        a sample anyway; if they lead to very many types, the first of them have to be enough"""
        choices, self.grown, spent = list(self.choices(params, few)), 0, 0
        for args in choices:
            x = subst(t, args)
            self.start(x)
            path = self.reach([x])
            if path:
                return {u: plain(a) for u, a in args.items()}, path
            spent += 1000 * self.most - self.work
            if spent > 2000 * self.most:
                break
        return None

    def blockers(self, t, params=(), few=None):
        """names of the classes that the message has to name (R-16.7/c, R-16.9): the checked type is a class or a mixin
        whose own fields can cross, and these classes below it or importing it are not transferable"""
        while t[0] in ("nullable", "vector", "array"):
            t = t[1]
        if t[0] != "class" or self.decls[t[1]].kind == "enum":
            return []
        mixin = self.decls[t[1]].kind == "mixin"
        found = set()

        def blocked(types, x):
            self.grown = 0
            return self.reach(types, [x]) is not None or self.grown == OPEN

        for args in list(self.choices(params, few)):
            x = subst(t, args)
            self.start(x)
            if not mixin and blocked(self.fields(x), x):
                return []
            for name, head in self.below.get(t[1], []):
                if name not in found and any(blocked(self.fields(k) if mixin else self.own(k), x)
                                             for k in self.under(name, head, x)):
                    found.add(name)
        return sorted(found)


def involved(t, params):
    """those type parameters that t contains or that a constraint connects with them; the others change nothing"""
    names, bounds = set(params_of(t)), {u: [b for b in bounds if not isinstance(b, str)] for u, bounds in params}
    while True:
        more = {v for u in bounds for b in bounds[u] for v in params_of(b) + [u] if {u, *params_of(b)} & names}
        if more <= names:
            return [p for p in params if p[0] in names]
        names |= more


class Judge:
    """the readings of one program"""

    def __init__(self, program, types, free=60, most=20000):
        self.models = {r: Model(program, types, r, free, most) for r in (RULE, LOOSE)}
        self.params = [p for d in program.decls.values() for p in d.params]

    def answer(self, t, params=(), few=None):
        """Answer for a type in generic code with the type parameters params ([(name, [constraint])]); few: only the
        first so many types for each of them, if there are several"""
        params = involved(t, params)
        few = few if len(params) > 1 else None
        grown, readings = 0, [RULE]
        if any(params_of(b) not in ([], [u]) for u, bounds in self.params + list(params) for b in bounds if not isinstance(b, str)):
            readings.append(LOOSE)
        for reading in readings:
            found = self.models[reading].refuted(t, params, few)
            grown = max(grown, self.models[reading].grown)
            if found:
                return Answer(False, reading, found[0], found[1], grown)
        return Answer(True, "", {}, [], grown)

    def blockers(self, t, params=(), reading=RULE, few=None):
        """classes that the message names; see Model.blockers"""
        return self.models[reading].blockers(t, params, few)


SMALL = [I32, nullable(I32), STRING, nullable(STRING), shared(BOX), nullable(shared(BOX)), weak(BOX), IMAGINARY,
         nullable(IMAGINARY), shared(IMAGINARY)]
MORE = [BOX, shared(I32), shared(STRING), shared(nullable(STRING)), shared(nullable(I32)), tup(I32, I32), vector(I32),
        tup(shared(BOX), shared(BOX))]


def candidates(program, asked, most=200, rnd=None, deep=False):
    """closed types that can make a difference: the small ones and every form that occurs in a head, a field or a
    checked type, with small types for its type parameters. deep: before them the type arguments of the heads with
    every closed type that the program names, because a head and the field behind it can belong to different classes"""
    # programs.py uses `Map` and `Set` only with keys that can be keys
    bounded = {n for n, d in program.decls.items() if any(bounds for _, bounds in d.params) and n not in program.LIBRARY}

    def usable(t):
        # a class with constraints would have to meet them; `shared shared X` cannot be written, but with
        # U = shared X it is what `shared U` stands for
        return not any(x[0] == "class" and x[1] in bounded or x[0] == "shared" and x[1][0] in ("shared", "weak") and not deep
                       for x in subterms(t))

    def filled(forms, some, pairs):
        """the forms with every one of some for their type parameter, or with every pair of pairs"""
        for x in forms:
            names = params_of(x)
            for args in itertools.product(some if len(names) < 2 else pairs, repeat=len(names)):
                y = subst(x, dict(zip(names, args)))
                if usable(y):
                    yield y
                    yield nullable(y)

    # also through several classes: with `C<U> : B<M<U>[]>` and `B<V>`, which imports `M<V[3]>`, C is an `M<M<U>[][3]>`
    heads = [h for d in program.decls.values() for h in program.supertypes(d.me)]
    forms = [x for t in heads + [f for d in program.decls.values() for f in d.fields] + asked for x in subterms(t)]
    forms = sorted((x for x in dict.fromkeys(forms) if x[0] not in ("prim", "param")), key=depth)
    # what the program names without a type parameter, with and without `?`
    closed = [y for x in forms if not params_of(x) for y in (x, nullable(x), not_null(x))]
    named = [x for x in dict.fromkeys(closed) if x not in SMALL + MORE]
    classes = [cls(n) for n, d in program.decls.items() if d.kind != "mixin" and not d.params]
    start = SMALL + classes + named[:30]
    if deep:
        values = list(dict.fromkeys([y for x in closed for y in subterms(x)] + SMALL + MORE + classes))
        args = dict.fromkeys(a for h in heads for x in h[2] for a in subterms(x) if params_of(a) and a[0] != "param")
        start += list(filled(args, values, values[:14]))
    # one of every form, with types that must not cross
    start += [x for x in filled([x for x in forms if x[0] != "class" and params_of(x)], [IMAGINARY, shared(BOX)], [IMAGINARY])][:60]
    start = list(dict.fromkeys(start + MORE + named))
    more = [x for x in dict.fromkeys(filled(forms, SMALL, SMALL[:5])) if x not in set(start)]
    if len(more) > most:
        head, tail = more[:most // 2], more[most // 2:]
        if rnd:
            rnd.shuffle(tail)
        more = head + tail[:most - len(head)]
    return start + more


def explain(a):
    """an answer in words"""
    if a.ok:
        return "transferable" + (["", " as far as the model follows its growing types", ", but a growing type has a part that is not"][a.grown])
    with_ = f" with {', '.join(f'{u} = {show(t)}' for u, t in a.witness.items())}" if a.witness else ""
    return f"not transferable{with_}: " + " holds ".join(show(plain(t)) for t in a.path)
