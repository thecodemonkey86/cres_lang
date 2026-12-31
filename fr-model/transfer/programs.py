"""Random programs for the comparison with the checkers (M68; compare.py).

Each generator takes a random.Random and returns (Program, [Query]). A program has a few containers, classes and
mixins with type parameters, some classes below them or importing them, and fields that must not cross to another
thread at places where only the right choice of type arguments leads.

  closed    only closed types are checked
  generic   the checked types contain the type parameters T and V of the asking class
  growing   the type arguments become deeper from field to field, without end

Half of the programs of the first two kinds are `planted`: one subclass has a field that is not transferable for
exactly one choice of its type parameters, and the checked types are that choice and its neighbours.
"""

from collections import namedtuple

from transfer.terms import (COPYABLE, I32, NEW, STRING, TRANSFERABLE, Program, array, cls, nullable, param, params_of,
                            shared, subst, tup, vector, weak, writable)

# type: the checked type; params: type parameters of the asking class with their constraints; where: whether the
# constraints stand behind the method instead (R-7.30)
Query = namedtuple("Query", "type params where")

BOX, YES, ARG, DATA = cls("Box"), cls("Yes"), cls("Arg"), cls("Data")
A, B, U, V, T = map(param, "ABUVT")


def prelude():
    p = Program()
    for name in ("Comparable", "Equatable"):
        p.add(name, "mixin", params=[("A", [])])
    p.add("Hashable", "mixin")
    p.add("Need", "mixin")
    p.add("Of", "mixin", params=[("A", [])])
    p.add("Box")
    p.add("Yes", imports=[cls("Need")])
    p.add("Arg", imports=[cls("Of", I32)], new=False)
    return p


def library(p):
    """`Map` and `Set` count as if their type arguments were fields (R-16.7/e)"""
    key = [cls("Hashable"), cls("Equatable", param("K"))]
    p.add("Map", params=[("K", key), ("V", [])], fields=[param("K"), param("V")])
    p.add("Set", params=[("K", key)], fields=[param("K")])


def bounded(p, name):
    return any(bounds for _, bounds in p.decls[name].params)


def random_program(rnd):
    """containers K0.. and M0.., classes C0.. below them, fields of every form"""
    p = prelude()
    extra = rnd.random() < .3
    if extra:
        library(p)
        p.add("Data", "enum", fields=[rnd.choice([I32, STRING, YES, shared(I32), shared(BOX)])])
    containers, lower = [], []
    for i in range(rnd.randint(1, 3)):
        containers.append(f"K{i}")
        p.add(f"K{i}", params=[(x, []) for x in "AB"[:rnd.choice([1, 1, 1, 2])]])
    for i in range(rnd.randint(0, 2)):
        containers.append(f"M{i}")
        p.add(f"M{i}", "mixin", params=[(x, []) for x in "AB"[:rnd.choice([1, 1, 2])]])
    leaves = [I32, I32, STRING, BOX, YES, ARG] + [DATA] * extra
    often_null = rnd.random() < .5

    def a_type(names, deep, usable, sharing=True):
        """a random type over the type parameters `names`; usable: the generic classes it may name"""
        r = rnd.random()
        if names and often_null and r < .3:
            return nullable(param(rnd.choice(names)))
        if names and r < .42:
            return param(rnd.choice(names))
        if often_null and deep <= 1 and r < .8:
            return rnd.choice([I32, nullable(I32), nullable(YES), YES, nullable(STRING)])
        if deep <= 0 or r < .58:
            return rnd.choice(leaves + [shared(I32), shared(BOX)] * sharing)
        form = rnd.choice(["nullable", "nullable", "nullable", "vector", "tuple", "class", "class", "class", "shared", "array"]
                          + ["map", "set"] * extra)
        if form == "map":
            return cls("Map", rnd.choice([I32, STRING, tup(I32, STRING)]), a_type(names, deep - 1, usable, sharing))
        if form == "set":
            return cls("Set", rnd.choice([I32, STRING, tup(I32, STRING)]))
        x = a_type(names, deep - 1, usable, sharing)
        if form == "nullable":
            return nullable(x)
        if form == "vector":
            return vector(x)
        if form == "array":
            return array(x, rnd.choice([2, 3]))
        if form == "shared":
            return shared(x) if x[0] in ("prim", "class", "tuple", "param") else x
        if form == "tuple":
            return tup(x, a_type(names, deep - 1, usable, sharing))
        c = rnd.choice(usable)
        return cls(c, *([x] + [a_type(names, deep - 1, usable, sharing) for _ in p.decls[c].params[1:]])[:len(p.decls[c].params)])

    for i in range(rnd.randint(1, 4)):
        names = "UV"[:rnd.choice([0, 1, 1, 1, 2])]
        params = [(x, [a_constraint(rnd, x, names)] if rnd.random() < .35 else []) for x in names]
        above = rnd.choice(containers + [c for c in lower if not bounded(p, c)])
        head = cls(above, *[a_type(names, rnd.choice([0, 1, 2, 2, 3]), containers) for _ in p.decls[above].params])
        imports = [head] if p.is_mixin(head) else []
        if rnd.random() < .15:
            imports.append(cls("Need"))
        p.add(f"C{i}", params=params, base=None if p.is_mixin(head) else head, imports=imports)
        lower.append(f"C{i}")
    usable = containers + [c for c in lower if not bounded(p, c)]
    for name in containers + lower:
        d = p.decls[name]
        if d.kind == "mixin":
            continue
        for _ in range(rnd.choice([0, 1, 1, 2])):
            # `shared` stays rare inside of types, so that both verdicts occur
            bad = rnd.random() < .25
            d.fields.append(rnd.choice([shared(BOX)] * 5 + [weak(BOX)]) if bad
                            else a_type([x for x, _ in d.params], rnd.choice([0, 1, 1, 2]), usable, False))
    asked = []
    for _ in range(rnd.randint(5, 9)):
        name = rnd.choice(containers + lower)
        heads = [h for c in lower for h in supers(p, c) if h[1] == name]
        if heads and rnd.random() < .6:
            t = subst(rnd.choice(heads), {x: a_type([], 1, usable) if rnd.random() < .8 else nullable(a_type([], 1, usable)) for x in "UV"})
        else:
            t = cls(name, *[a_type([], rnd.choice([0, 1, 2]), usable) for _ in p.decls[name].params])
        if writable(t) and t not in asked and not bounded(p, name):
            asked.append(t)
    return p, [Query(t, [], False) for t in asked]


def a_constraint(rnd, name, names):
    return rnd.choice([cls("Need"), COPYABLE, NEW, TRANSFERABLE, cls("Comparable", param(name)),
                       cls("Of", rnd.choice([I32, param(names[-1])]))])


def supers(p, name):
    """what the head of the class names directly"""
    d = p.decls[name]
    return ([d.base] if d.base else []) + d.imports


def wrapped(rnd, x, containers, always=False):
    """a type that contains x"""
    r = rnd.random()
    if r < .25 and not always:
        return x
    if r < .5:
        return nullable(x)
    if r < .62:
        return vector(x)
    if r < .7:
        return array(x, 2)
    if r < .82:
        return tup(x, x) if rnd.random() < .5 else tup(x, I32)
    name, n = rnd.choice(containers)
    return cls(name, *[x if i == 0 or rnd.random() < .5 else I32 for i in range(n)])


def planted(rnd):
    """C0 has a field K0<g>, and only for one choice of the type parameters in g is there a class below K0<g> that must
    not cross"""
    p = prelude()
    p.add("L", params=[("A", [])])
    p.add("K0", params=[("A", [])])
    letters, names = "AB"[:rnd.choice([1, 1, 2])], "UV"[:rnd.choice([1, 1, 2])]
    top = p.add("X0", rnd.choice(["class", "mixin"]), params=[(x, []) for x in letters])

    def deeper(x, n):
        for _ in range(n):
            x = wrapped(rnd, x, [("L", 1)])
        return x

    def constraint(name):
        return [] if rnd.random() < .55 else [a_constraint(rnd, name, names)]

    head = cls("X0", *[deeper(param(rnd.choice(names)), rnd.choice([1, 1, 2, 3])) for _ in letters])
    inner = deeper(param(rnd.choice(names)), rnd.choice([0, 0, 1, 2]))
    params = [(x, constraint(x)) for x in names]
    p.add("C0", params=params, fields=[cls("K0", inner)], **({"imports": [head]} if top.kind == "mixin" else {"base": head}))
    if rnd.random() < .3 and not any(bounds for _, bounds in params):
        own = [b for b in constraint("W") if isinstance(b, str) or b[1] != "Of"]
        p.add("C1", params=[("W", own)], base=cls("C0", *[deeper(param("W"), rnd.choice([1, 1, 2])) for _ in names]))
    small = [I32, I32, STRING, YES, ARG, BOX, shared(I32), shared(BOX)]
    bad = {x: rnd.choice(small) if rnd.random() < .5 else nullable(rnd.choice(small)) for x in names}
    p.add("Bad", base=cls("K0", subst(inner, bad)), fields=[shared(BOX)])

    def near(t):
        r = rnd.random()
        if r < .4:
            return t
        if r < .6:
            return t[1] if t[0] == "nullable" else nullable(t)
        return rnd.choice(small) if r < .8 else deeper(rnd.choice(small), 1)

    asked = []
    for _ in range(8):
        t = subst(head, {x: near(bad[x]) for x in names})
        if len(letters) == 2 and rnd.random() < .15:
            t = cls("X0", t[2][0], near(t[2][1]))
        if writable(t) and t not in asked:
            asked.append(t)
    return p, [Query(t, [], False) for t in asked]


def closed(rnd):
    return planted(rnd) if rnd.random() < .5 else random_program(rnd)


# the constraints of T and V in the asking class; `Transferable` often, because it is the usual one there
ASKING = [[], [], [TRANSFERABLE], [TRANSFERABLE], [TRANSFERABLE], [cls("Need")], [COPYABLE], [NEW],
          [cls("Need"), TRANSFERABLE], [COPYABLE, TRANSFERABLE]]


def generic(rnd):
    p, _ = planted(rnd) if rnd.random() < .5 else random_program(rnd)
    usable = [n for n, d in p.decls.items() if d.params and (d.kind == "mixin" or not bounded(p, n))
              and n not in ("Of", "Comparable", "Equatable", "Map", "Set")]
    heads = [h for n in p.decls for h in supers(p, n) if h[1] in usable]
    out = []
    for _ in range(12):
        if len(out) >= 6:
            break
        names = rnd.choice(["T", "TV", "TV"])

        def leaf():
            return param(rnd.choice(names)) if rnd.random() < .72 else \
                rnd.choice([I32, I32, STRING, YES, nullable(I32), shared(BOX)])

        def a_type(deep):
            r = rnd.random()
            if deep == 0 or r < .45:
                return leaf()
            if r < .75:
                return nullable(a_type(deep - 1))
            if r < .83:
                return vector(a_type(deep - 1))
            if r < .92:
                return tup(a_type(deep - 1), a_type(deep - 1))
            c = rnd.choice(usable)
            return cls(c, *[a_type(deep - 1) for _ in p.decls[c].params])

        if heads and rnd.random() < .7:
            h = rnd.choice(heads)
            t = subst(h, {x: rnd.choice([leaf(), leaf(), nullable(leaf())]) for x in params_of(h)})
            if rnd.random() < .35:
                i = rnd.randrange(len(t[2]))
                t = cls(t[1], *[leaf() if j == i else a for j, a in enumerate(t[2])])
        else:
            c = rnd.choice(usable)
            t = cls(c, *[a_type(rnd.choice([0, 1, 1, 2])) for _ in p.decls[c].params])
        if not params_of(t) or not writable(t):
            continue
        params = [(x, list(rnd.choice(ASKING))) for x in names]
        rnd.shuffle(params)
        if all((t, params) != (q.type, q.params) for q in out):
            out.append(Query(t, params, rnd.random() < .25))
    return p, out


def growing(rnd):
    """fields and heads whose type arguments contain more than the type parameters themselves"""
    p = prelude()
    n0 = rnd.choice([1, 1, 2])
    p.add("L", params=[("A", [])])
    p.add("K0", params=[(x, []) for x in "AB"[:n0]])
    p.add("K1", params=[("A", [])])
    p.add("M0", "mixin", params=[("A", [])])
    owning = [("L", 1), ("K0", n0), ("K1", 1)]
    above = owning[1:] + [("M0", 1)]

    def deeper(x, n):
        for _ in range(n):
            x = wrapped(rnd, x, owning)
        return x

    def field(names):
        if rnd.random() < .3:
            x = param(rnd.choice(names))
            return shared(x if rnd.random() < .6 else tup(x, I32))
        name, n = rnd.choice(above) if rnd.random() < .85 else owning[0]
        return cls(name, *[deeper(param(rnd.choice(names)), rnd.choice([0, 1, 1, 2])) for _ in range(n)])

    def under(head, name, **more):
        p.add(name, **({"imports": [head]} if head[1] == "M0" else {"base": head}), **more)

    for name in ("K0", "K1"):
        p.decls[name].fields = [field([x for x, _ in p.decls[name].params]) for _ in range(rnd.choice([0, 1, 1, 2]))]
    for i in range(rnd.randint(1, 3)):
        name, n = rnd.choice(above)
        head = cls(name, *[x if rnd.random() < .85 else I32 for x in [deeper(U, rnd.choice([0, 1, 1, 2, 3, 4])) for _ in range(n)]])
        fields = [field("U") for _ in range(rnd.choice([0, 1, 1]))] + ([U] if rnd.random() < .3 else [])
        under(head, f"C{i}", fields=fields,
              params=[("U", [rnd.choice([cls("Need"), COPYABLE, NEW])] if rnd.random() < .25 else [])])
    if rnd.random() < .75:
        name, n = rnd.choice(above)
        head = cls(name, *[deeper(rnd.choice([I32, STRING]), rnd.choice([0, 1, 2, 3, 5, 7])) for _ in range(n)])
        under(head, "Bad", fields=[shared(BOX)])
    asked = []
    for _ in range(6):
        name, n = rnd.choice(above)
        t = cls(name, *[deeper(rnd.choice([I32, I32, STRING, shared(BOX), YES]), rnd.choice([0, 0, 1, 2])) for _ in range(n)])
        if writable(t) and t not in asked:
            asked.append(t)
    return p, [Query(t, [], False) for t in asked]


KINDS = {"closed": closed, "generic": generic, "growing": growing}
