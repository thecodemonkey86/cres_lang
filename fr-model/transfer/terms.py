"""Types and class tables for the reference model of transferability (M68, R-16.7 to R-16.10).

A type is a tuple whose first element names its form:

  ("prim", name)            i32, string, ...
  ("class", name, args)     class, mixin or enum of the program with its type arguments
  ("vector", t)             t[]
  ("array", t, n)           t[n]
  ("tuple", (t, u, ...))
  ("nullable", t)           t?; never twice (R-6.20), see nullable()
  ("shared", t)  ("weak", t)
  ("func", (p, ...), r)     Func<p, ..., r>
  ("param", name)           type parameter of the declaration in which the type is written
  ("known", note, t, who)   only inside the model: the closed type t at a place where the text names the type
                            parameter who; note says what is known about it (R-16.8), see model.py

This module only builds and prints; the verdicts are in model.py.
"""

I32 = ("prim", "i32")
STRING = ("prim", "string")
BOOL = ("prim", "bool")

# Built-in constraints that are not types of the program
TRANSFERABLE = "Transferable"
COPYABLE = "Copyable"
NEW = "new()"


def param(name):
    return ("param", name)


def cls(name, *args):
    return ("class", name, tuple(args))


def vector(t, times=1):
    for _ in range(times):
        t = ("vector", t)
    return t


def array(t, n):
    return ("array", t, n)


def tup(*ts):
    return ("tuple", tuple(ts))


def shared(t):
    return ("shared", t)


def weak(t):
    return ("weak", t)


def func(*ts):
    return ("func", tuple(ts[:-1]), ts[-1])


def nullable(t):
    """T? for a type T that is nullable already is the same type (R-6.20)"""
    if t[0] == "nullable" or t[0] == "known" and nullable(t[2]) == t[2]:
        return t
    return ("nullable", t)


def parts(t):
    """the types a type consists of directly"""
    form = t[0]
    if form == "class":
        return list(t[2])
    if form == "tuple":
        return list(t[1])
    if form in ("vector", "array", "nullable", "shared", "weak"):
        return [t[1]]
    if form == "func":
        return list(t[1]) + [t[2]]
    return []


def rebuild(t, ps):
    """the type t with other parts"""
    form = t[0]
    if form == "class":
        return ("class", t[1], tuple(ps))
    if form == "tuple":
        return ("tuple", tuple(ps))
    if form == "nullable":
        return nullable(ps[0])
    if form in ("vector", "shared", "weak"):
        return (form, ps[0])
    if form == "array":
        return ("array", ps[0], t[2])
    if form == "func":
        return ("func", tuple(ps[:-1]), ps[-1])
    return t


def subst(t, args):
    """t with the types of args in place of its type parameters"""
    if t[0] == "param":
        return args.get(t[1], t)
    ps = parts(t)
    return rebuild(t, [subst(p, args) for p in ps]) if ps else t


def subterms(t):
    """t and everything in it, from the outside in"""
    out, rest = [], [t]
    while rest:
        x = rest.pop(0)
        out.append(x)
        rest += parts(x)
    return out


def params_of(t):
    """names of the type parameters in t, in the order of their first place"""
    return list(dict.fromkeys(x[1] for x in subterms(t) if x[0] == "param"))


def depth(t):
    return max([0] + [1 + depth(p) for p in parts(t)])


def size(t, most):
    """how many types t consists of, as far as most: a type that contains itself twice doubles from level to level"""
    n, rest = 0, [t]
    while rest and n <= most:
        n += 1
        rest += parts(rest.pop())
    return n


def show(t):
    form = t[0]
    if form in ("prim", "param"):
        return t[1]
    if form == "class":
        return t[1] + ("<" + ", ".join(map(show, t[2])) + ">" if t[2] else "")
    if form == "tuple":
        return "(" + ", ".join(map(show, t[1])) + ")"
    if form == "vector":
        return show(t[1]) + "[]"
    if form == "array":
        return f"{show(t[1])}[{t[2]}]"
    if form == "nullable":
        return show(t[1]) + "?"
    if form in ("shared", "weak"):
        return form + " " + show(t[1])
    if form == "func":
        return "Func<" + ", ".join(map(show, t[1] + (t[2],))) + ">"
    assert form == "known", t
    return show(t[2])


def writable(t):
    """Can the type be written down? `shared` stands only before a name or a tuple: `shared i32?` is the type
    (shared i32)?, and shared (i32?) comes about only by inserting a type argument."""
    return not (t[0] in ("shared", "weak") and t[1][0] not in ("prim", "class", "tuple", "param")) \
        and all(map(writable, parts(t)))


class Decl:
    """a class, a mixin or an enum with data"""

    def __init__(self, name, kind="class", params=(), base=None, imports=(), fields=(), new=True):
        self.name = name
        self.kind = kind                # class, mixin, enum
        self.params = list(params)      # [(name, [constraint])]; a constraint is a mixin type or a built-in one
        self.base = base
        self.imports = list(imports)
        self.fields = list(fields)      # for an enum: the types of its data
        self.new = new                  # has a constructor without parameters (R-7.25)

    @property
    def me(self):
        """its own type, with its type parameters as type arguments"""
        return cls(self.name, *[param(p) for p, _ in self.params])


class Program:
    """declarations in the order of the text"""

    def __init__(self):
        self.decls = {}

    def add(self, name, kind="class", **more):
        assert name not in self.decls, name
        self.decls[name] = d = Decl(name, kind, **more)
        return d

    def args_of(self, t):
        """{type parameter: type argument} of a type of a class"""
        return {p: a for (p, _), a in zip(self.decls[t[1]].params, t[2])}

    def is_mixin(self, t):
        return t[0] == "class" and self.decls[t[1]].kind == "mixin"

    def supertypes(self, t):
        """every base class and mixin of the type t, with the type arguments inserted, each once"""
        out, rest = [], [t]
        while rest:
            x = rest.pop(0)
            d, args = self.decls[x[1]], self.args_of(x)
            for s in ([d.base] if d.base else []) + d.imports:
                s = subst(s, args)
                if s not in out:
                    out.append(s)
                    rest.append(s)
        return out

    # ---- text

    def constraints(self, params, where=False):
        """` : A & B` behind each type parameter; with where only the names"""
        def one(p, bounds):
            if not bounds or where:
                return p
            return p + " : " + " & ".join(b if isinstance(b, str) else show(b) for b in bounds)
        return "<" + ", ".join(one(p, bs) for p, bs in params) + ">" if params else ""

    def place(self, t):
        """the type of an owning place: a value of a mixin type needs `own` (R-7.22)"""
        core = t[1] if t[0] == "nullable" else t
        return ("own " if self.is_mixin(core) else "") + show(t)

    def declaration(self, name):
        """the text of a declaration, on one line"""
        d = self.decls[name]
        head = f"{d.kind} {name}{self.constraints(d.params)}"
        if d.kind == "enum":
            data = ", ".join(f"{show(t)} a{i}" for i, t in enumerate(d.fields))
            return f"{head} {{ None, Data({data}) }}"
        body = [f"import {show(i)};" for i in d.imports]
        if d.kind == "class":
            head += f" : {show(d.base)}" if d.base else ""
            body += ["public:"] if d.fields or not d.new else []
            body += [f"{self.place(nullable(t))} f{name}_{i};" for i, t in enumerate(d.fields)]
            body += [] if d.new else ["constructor(i32 k) { }"]
        return f"{head} {{ {' '.join(body)} }}" if body else f"{head} {{ }}"

    # Library classes that a program can use without declaring them
    LIBRARY = ("Comparable", "Equatable", "Hashable", "Map", "Set")

    def text(self):
        return [self.declaration(n) for n in self.decls if n not in self.LIBRARY]


# The five uses of a value that must be transferable: (rule, text of the class that asks). {T} is the list of
# type parameters, {t} the checked type, {own} the type of an owning place, {field} the type of a nullable one
USES = {
    "bound":   ("R-7.26", "class {Q}{T} {{ public: static void q({t} x) {{ Check::test(x); }} }}"),
    "spawn":   ("R-16.9", "class {Q}{T} {{ public: static void q(own {t} x) {{ Thread::spawn(own () => {{ "
                          "Use::see(x); }}).join(); }} }}"),
    "with":    ("R-7.26", "class {Q}{T} {{ public: static void q(own {t} x) {{ Thread::spawnWith(x, own (own {t} y) => "
                          "{{ Use::see(y); }}).join(); }} }}"),
    "channel": ("R-7.26", "class {Q}{T} {{ public: static void q() {{ var c = Channel<{t}>::open(1); }} }}"),
    "inside":  ("R-7.26", "class {Q}{T} {{ public: static void q({t}?[3][] x) {{ Check::test(x); }} }}"),
    "field":   ("R-7.26", "class {Q}{T} {{ public: static void q(Map<string, Hull<{t}>> x) {{ Check::test(x); }} }}"),
    "exception": ("R-16.10", "class {Q}{T} : Exception {{ public: {field} f; constructor() : base(\"x\") {{ }} }}"),
}

USING = ["using cres.collections.Map;", "using cres.collections.Set;", "using cres.sync.Channel;",
         "using cres.sync.Thread;", "using cres.sync.Transferable;"]
HELPERS = ["class Check { public: static void test<T : Transferable>(T x) { } }",
           "class Use { public: static void see<T>(T x) { } }", "class Hull<A> { public: A? f; }"]


def query(program, name, use, t, params=(), where=False):
    """the class that asks for the type t: its line is the one a checker reports"""
    text = USES[use][1].format(Q=name, T=program.constraints(params, where), t=show(t), field=program.place(nullable(t)))
    if where and any(bs for _, bs in params):
        # the constraints of the method instead of those of the class (R-7.30); only for `bound`
        assert use == "bound"
        cond = ", ".join(p + " : " + " & ".join(b if isinstance(b, str) else show(b) for b in bs) for p, bs in params if bs)
        text = text.replace("static void q", "void q").replace(" x) { Check", f" x) where {cond} {{ Check", 1)
    return text
