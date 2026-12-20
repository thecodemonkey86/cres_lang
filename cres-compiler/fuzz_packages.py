"""Profile `packages` of fuzz_lang.py (M60, part 2): projects of two to four packages.

    python cres-compiler/fuzz_lang.py --profile packages --seeds N [...]
    python cres-compiler/fuzz_lang.py --profile packages --show SEED

generate(seed) returns (files, building blocks): a dict {relative path: text} of a project with
cres.yaml, src/main.cres in the root package and two to four packages below src (nested ones too),
some in a local library under libs/ that the project names as a path dependency. The building
blocks spread their types across the packages, so that names cross package boundaries in all the
ways chapter 11 allows: `using`, `using` with an alias, full names in types and expressions, a
generic class and static constants of another package, inheritance with virtual methods and
protected fields over two or three packages, packages that use each other in a cycle (R-11.5),
the same type name in two packages, and exported types of a library (R-11.10) with types inside
the library that are not exported.

With the probability WILD one violation is built in on purpose (a type of a library that is not
exported, a cycle of dependencies, two `using` of the same name, an alias that covers a type of the
own package, a type declared twice, a package line that does not match the directory, an exported
signature with an internal type, a type of an indirect dependency, an unknown type): then both
compilers must reject the project with the same messages (fuzz_lang.py compares them).

Every program is deterministic and terminates; what it prints is compared between cresc, cresi
and the native builds, not with a prediction.
"""

import collections
import os
import random

# share of projects with one violation on purpose (FUZZ_PACKAGES_WILD to try them all)
WILD = float(os.environ.get("FUZZ_PACKAGES_WILD", "0.12"))

PACKAGE_POOL = ["geo", "util", "core.math", "model", "data", "io.fmt", "tools", "shapes.flat", "calc",
                "store.mem", "text"]
NAME_POOL = ["Gear", "Lamp", "Node", "Pt", "Item", "Wheel", "Leaf", "Stone", "Cart", "Rope", "Tile", "Coin",
             "Bell", "Frame", "Knot", "Mill"]
LIB_POOL = ["acme.geo", "acme.num", "zeta.kit", "omni.util"]


class File:
    def __init__(self, path, pkg, project):
        self.path = path
        self.pkg = pkg            # "" for the root package
        self.project = project    # the Project (app or library) the file belongs to
        self.usings = {}          # simple name -> full name
        self.aliases = {}         # alias -> full name
        self.body = []

    def text(self):
        out = []
        if self.pkg:
            out.append(f"package {self.pkg};")
            out.append("")
        heads = [f"using {full};" for name, full in sorted(self.usings.items())]
        heads += [f"using {alias} = {full};" for alias, full in sorted(self.aliases.items())]
        if heads:
            out += heads
            out.append("")
        out += self.body
        return "\n".join(out).rstrip() + "\n"


class Type:
    def __init__(self, name, file, exported=False):
        self.name = name
        self.file = file
        self.exported = exported

    @property
    def pkg(self):
        return self.file.pkg

    @property
    def full(self):
        return f"{self.pkg}.{self.name}" if self.pkg else self.name


class Project:
    def __init__(self, gen, name, kind, base, lib_prefix=None):
        self.gen = gen
        self.name = name
        self.kind = kind              # executable or library
        self.base = base              # directory relative to the project root ("" or libs/x)
        self.lib_prefix = lib_prefix  # every package of a library starts with its name (R-11.18)
        self.files = []
        self.packages = {}            # package -> [File]
        self.types = []
        self.deps = []                # (name, path relative to this project)

    def path(self, rel):
        return f"{self.base}/{rel}" if self.base else rel

    def new_file(self, pkg, stem):
        rel = "src/" + (pkg.replace(".", "/") + "/" if pkg else "") + stem + ".cres"
        f = File(self.path(rel), pkg, self)
        self.files.append(f)
        self.packages.setdefault(pkg, []).append(f)
        return f

    def yaml(self):
        out = [f"name: {self.name}", "version: 0.1.0" if self.kind == "executable" else "version: 1.0.0",
               f"type: {self.kind}"]
        if self.kind == "executable":
            out.append("main: src/main.cres")
        out += ["sources:", "  - src"]
        if self.deps:
            out.append("dependencies:")
            for name, path in self.deps:
                out += [f"  - name: {name}", f"    path: {path}"]
        return "\n".join(out) + "\n"


class Gen:
    def __init__(self, seed):
        self.rng = random.Random(seed * 7919 + 60)
        self.used = collections.Counter()
        self.n = 0
        self.wild = self.rng.random() < WILD
        self.app = Project(self, "app", "executable", "")
        self.main = self.app.new_file("", "main")
        self.main_lines = []
        self.libs = []

    def fresh(self, stem):
        self.n += 1
        return f"{stem}{self.n}"

    def chance(self, p):
        return self.rng.random() < p

    # ------------------------------------------------------------------ names across packages

    def taken(self, f, simple):
        """Would the simple name in file f mean something else (a type of the own package, another
        using or an alias)?"""
        own = any(t.name == simple for t in f.project.types if t.pkg == f.pkg)
        return own or simple in f.usings or simple in f.aliases

    def ref(self, f, t):
        """How file f names type t: simple name in the own package, else `using`, an alias or the
        full name (R-11.6, R-11.7)."""
        if t.pkg == f.pkg and t.file.project is f.project:
            return t.name
        if f.usings.get(t.name) == t.full:
            return t.name
        for alias, full in f.aliases.items():
            if full == t.full:
                return alias
        mode = self.rng.choice(["using", "using", "alias", "full"])
        if mode == "using" and not self.taken(f, t.name):
            f.usings[t.name] = t.full
            self.used["using"] += 1
            return t.name
        if mode == "alias" or (mode == "using" and self.chance(0.5)):
            alias = self.fresh("Al")
            f.aliases[alias] = t.full
            self.used["using alias"] += 1
            return alias
        if not t.pkg:
            # the root package has no full name of its own; only its own files see it
            raise AssertionError("type of the root package used elsewhere")
        self.used["full name"] += 1
        return t.full

    def place(self, project, avoid=()):
        """A package of the project for a new type, sometimes a new one."""
        pkgs = [p for p in project.packages if p and p not in avoid]
        if not pkgs or (len(pkgs) < 4 and self.chance(0.4)):
            return self.new_package(project, avoid)
        return self.rng.choice(pkgs)

    def new_package(self, project, avoid=()):
        for _ in range(50):
            base = self.rng.choice(PACKAGE_POOL)
            pkg = f"{project.lib_prefix}.{base}" if project.lib_prefix else base
            if project.lib_prefix and self.chance(0.3):
                pkg = project.lib_prefix
            if pkg not in project.packages and pkg not in avoid:
                break
        else:
            pkg = (project.lib_prefix + "." if project.lib_prefix else "") + self.fresh("pk")
        project.packages[pkg] = []
        return pkg

    def file_in(self, project, pkg):
        files = project.packages.get(pkg) or []
        if not files or (len(files) < 2 and self.chance(0.3)):
            return project.new_file(pkg, self.fresh("F"))
        return self.rng.choice(files)

    def new_type(self, project, pkg, stem=None, exported=False):
        f = self.file_in(project, pkg)
        name = stem
        if name is None:
            name = self.rng.choice(NAME_POOL)
            if any(t.name == name and t.pkg == pkg for t in project.types) or self.chance(0.6):
                name = self.fresh(name)
        t = Type(name, f, exported)
        project.types.append(t)
        return t

    def lit(self):
        return str(self.rng.randint(-40, 90))

    # ------------------------------------------------------------------ building blocks

    def block_generic(self, project):
        """A generic class with a constraint in one package, used with i64 and string in another."""
        p = self.place(project)
        cell = self.new_type(project, p, exported=project.kind == "library")
        x = "export " if cell.exported else ""
        cell.file.body += [
            f"{x}class {cell.name}<T : Copyable> {{",
            "public:",
            "    T v;",
            "    T[] hist = [];",
            "    constructor(T v) { this.v = v; }",
            "    T get() { return v; }",
            "    void set(T x) mut {",
            "        hist.push(v);",
            "        v = x;",
            "    }",
            "    i64 count() { return hist.length; }",
            "}", ""]
        q = self.place(project, avoid=(p,))
        use = self.new_type(project, q, self.fresh("Use"), exported=project.kind == "library")
        f = use.file
        c = self.ref(f, cell)
        a, b = self.lit(), self.lit()
        s = self.rng.choice(["a", "bé", "zz", ""])
        x = "export " if use.exported else ""
        f.body += [
            f"{x}class {use.name} {{",
            "public:",
            "    static string run() {",
            f"        {c}<i64> n = new {c}<i64>({a});",
            f"        i64 t = n.get() + {b};",
            "        n.set(t);",
            "        t = n.get() % 17;",
            "        n.set(t);",
            f"        {c}<string> s = new {c}<string>(\"{s}\");",
            "        string u = s.get() + n.get().toString();",
            "        s.set(u);",
            '        return n.get().toString() + "/" + n.count().toString() + "/" + s.get() + "/" + s.count().toString();',
            "    }",
            "}", ""]
        self.used["generic across packages"] += 1
        return use, "run()"

    def block_inherit(self, project):
        """An abstract base, a subclass and a subsubclass in two or three packages."""
        p = self.place(project)
        base = self.new_type(project, p, self.fresh("Base"))
        q = self.place(project, avoid=(p,))
        mid = self.new_type(project, q, self.fresh("Mid"))
        r = self.place(project) if self.chance(0.6) else q
        leaf = self.new_type(project, r, self.fresh("Leaf"))
        k = self.rng.randint(1, 9)
        base.file.body += [
            f"abstract class {base.name} {{",
            "public:",
            f'    destructor() {{ print("~{base.name} " + w.toString()); }}',
            "    abstract i64 area();",
            f'    virtual string kind() {{ return "{base.name.lower()}"; }}',
            "    i64 weight() { return w * 2; }",
            "protected:",
            "    i64 w = 0;",
            "}", ""]
        f = mid.file
        b = self.ref(f, base)
        f.body += [
            f"class {mid.name} : {b} {{",
            "public:",
            f"    constructor(i64 x) {{ w = x + {k}; }}",
            f"    override i64 area() {{ return w * {k}; }}",
            "}", ""]
        f = leaf.file
        m = self.ref(f, mid)
        over = self.chance(0.5)
        f.body += [
            f"class {leaf.name} : {m} {{",
            "public:",
            "    i64 extra;",
            "    constructor(i64 w) : base(w) { extra = w % 5; }",
            "    override i64 area() { return w + extra; }"]
        if over:
            f.body.append(f'    override string kind() {{ return "{leaf.name.lower()}"; }}')
        f.body += ["}", ""]
        # runner in a fourth place: the root package or any package
        q2 = self.place(project)
        run = self.new_type(project, q2, self.fresh("Zoo"), exported=project.kind == "library")
        f = run.file
        bb, mm, ll = self.ref(f, base), self.ref(f, mid), self.ref(f, leaf)
        x = "export " if run.exported else ""
        n1, n2, n3 = self.rng.randint(0, 20), self.rng.randint(0, 20), self.rng.randint(0, 20)
        f.body += [
            f"{x}class {run.name} {{",
            "public:",
            "    static string run() {",
            f"        {bb}[] xs = [];",
            f"        xs.push(new {mm}({n1}));",
            f"        xs.push(new {ll}({n2}));",
            f"        xs.push(new {mm}({n3}));",
            '        string t = "";',
            f"        for ({bb} s : xs) {{",
            '            t += s.kind() + ":" + s.area().toString() + ":" + s.weight().toString() + " ";',
            "        }",
            "        return t;",
            "    }",
            "}", ""]
        self.used["inheritance across packages"] += 1
        return run, "run()"

    def block_consts(self, project):
        """Static constants and an enum in one package, used in a switch in another."""
        p = self.place(project)
        lim = self.new_type(project, p, self.fresh("Lim"))
        en = self.new_type(project, p, self.fresh("Mode"))
        mx = self.rng.randint(3, 50)
        tag = self.rng.choice(["t", "ok", "ä", "x y"])
        lim.file.body += [
            f"class {lim.name} {{",
            "public:",
            f"    static const i64 MAX = {mx};",
            f'    static const string TAG = "{tag}";',
            "    static i64 clamp(i64 x) {",
            "        if (x > MAX) {",
            "            return MAX;",
            "        }",
            "        return x < -MAX ? -MAX : x;",
            "    }",
            "}", ""]
        en.file.body += [f"enum {en.name} {{", "    M0,", "    M1,", "    M2,", "}", ""]
        q = self.place(project, avoid=(p,))
        calc = self.new_type(project, q, self.fresh("Calc"), exported=project.kind == "library")
        f = calc.file
        lm, em = self.ref(f, lim), self.ref(f, en)
        x = "export " if calc.exported else ""
        f.body += [
            f"{x}class {calc.name} {{",
            "public:",
            "    static string run(i64 v) {",
            '        string out = "";',
            "        for (i64 i = 0; i < 4; i++) {",
            f"            {em} m = (v + i) % 3 == 0 ? {em}::M0 : ((v + i) % 3 == 1 ? {em}::M1 : {em}::M2);",
            "            switch (m) {",
            f"                case {em}::M0:",
            f"                    out += {lm}::clamp(v * 7 + i).toString();",
            f"                case {em}::M1:",
            f"                    out += {lm}::TAG;",
            "                default:",
            f"                    out += ({lm}::MAX - i).toString();",
            "            }",
            '            out += ",";',
            "        }",
            "        return out;",
            "    }",
            "}", ""]
        self.used["constants across packages"] += 1
        return calc, f"run({self.lit()})"

    def block_cycle(self, project):
        """Two packages that use each other (R-11.5)."""
        p = self.place(project)
        q = self.place(project, avoid=(p,))
        ping = self.new_type(project, p, self.fresh("Ping"), exported=project.kind == "library")
        pong = self.new_type(project, q, self.fresh("Pong"), exported=project.kind == "library")
        f = ping.file
        po = self.ref(f, pong)
        x = "export " if project.kind == "library" else ""
        f.body += [
            f"{x}class {ping.name} {{",
            "public:",
            "    i64 n;",
            "    constructor(i64 n) { this.n = n; }",
            f"    {po} make() {{ return new {po}(n + 1); }}",
            "    static string run(i64 n) {",
            f"        {ping.name} a = new {ping.name}(n);",
            f"        {po} b = a.make();",
            '        return b.back(a).toString() + "~" + b.again().n.toString();',
            "    }",
            "}", ""]
        f = pong.file
        pi = self.ref(f, ping)
        f.body += [
            f"{x}class {pong.name} {{",
            "public:",
            "    i64 n;",
            "    constructor(i64 n) { this.n = n; }",
            f"    i64 back({pi} p) {{ return p.n * 10 + n; }}",
            f"    {pi} again() {{ return new {pi}(n * 3); }}",
            "}", ""]
        self.used["packages in a cycle"] += 1
        return ping, f"run({self.rng.randint(0, 30)})"

    def block_same_name(self, project):
        """The same type name in two packages; the user takes one by using and the other by alias
        or full name."""
        name = self.rng.choice(NAME_POOL) + "X"
        p = self.place(project)
        q = self.place(project, avoid=(p,))
        if any(t.name == name and t.pkg in (p, q) for t in project.types):
            return None
        a = Type(name, self.file_in(project, p))
        b = Type(name, self.file_in(project, q))
        project.types += [a, b]
        for t, v in ((a, self.rng.randint(1, 9)), (b, self.rng.randint(10, 99))):
            t.file.body += [
                f"class {t.name} {{",
                "public:",
                f"    static i64 id() {{ return {v}; }}",
                "}", ""]
        r = self.place(project, avoid=(p, q))
        user = self.new_type(project, r, self.fresh("Pick"), exported=project.kind == "library")
        f = user.file
        ra, rb = self.ref(f, a), self.ref(f, b)
        x = "export " if user.exported else ""
        f.body += [
            f"{x}class {user.name} {{",
            "public:",
            f"    static i64 run() {{ return {ra}::id() * 100 + {rb}::id(); }}",
            "}", ""]
        self.used["same name in two packages"] += 1
        return user, "run()"

    BLOCKS = ("generic", "inherit", "consts", "cycle", "same_name")

    def fill(self, project, count):
        """Building blocks in a project; returns [(type, call)] of the runners."""
        out = []
        for _ in range(count):
            kind = self.rng.choice(self.BLOCKS)
            r = getattr(self, "block_" + kind)(project)
            if r is not None:
                out.append(r)
        return out

    # ------------------------------------------------------------------ library

    def library(self, depth=0):
        name = self.rng.choice([n for n in LIB_POOL if n not in [l.name for l in self.libs]])
        lib = Project(self, name, "library", "libs/" + name.replace(".", "_"), lib_prefix=name)
        self.libs.append(lib)
        runners = self.fill(lib, self.rng.randint(1, 3))
        # an internal helper (not exported) used inside the library only, and an exported facade
        pkg = self.place(lib)
        hid = self.new_type(lib, pkg, self.fresh("Hidden"))
        k = self.rng.randint(2, 9)
        hid.file.body += [
            f"class {hid.name} {{",
            "public:",
            f"    static i64 scale(i64 x) {{ return x * {k}; }}",
            "}", ""]
        face = self.new_type(lib, self.place(lib), self.fresh("Face"), exported=True)
        f = face.file
        h = self.ref(f, hid)
        lines = [f"export class {face.name} {{", "public:",
                 f"    static i64 scaled(i64 x) {{ return {h}::scale(x) + 1; }}"]
        sub = None
        if depth == 0 and self.chance(0.35):
            sub = self.library(depth + 1)
            lib.deps.append((sub.name, "../" + sub.base.split("/", 1)[1]))
            sf = sub.facade
            lines.append(f"    static i64 deeper(i64 x) {{ return {self.ref(f, sf)}::scaled(x) + 2; }}")
            self.used["library depending on a library"] += 1
        lines += ["    static string runAll() {", '        string out = "";']
        for t, call in runners:
            lines.append(f'        out += {self.ref(f, t)}::{call}.toString() + "|";')
        lines += ["        return out;", "    }", "}", ""]
        f.body += lines
        lib.facade = face
        lib.hidden = hid
        lib.sub = sub
        self.used["library"] += 1
        return lib

    # ------------------------------------------------------------------ violations

    def violate(self, lib):
        """One error on purpose (only in wild programs); returns the kind."""
        kinds = ["using_conflict", "alias_shadow", "declared_twice", "package_mismatch", "unknown_type"]
        if lib is not None:
            kinds += ["not_exported", "not_exported", "internal_signature", "dep_cycle"]
            if lib.sub is not None and all(n != lib.sub.name for n, _ in self.app.deps):
                kinds.append("indirect")
        kind = self.rng.choice(kinds)
        m = self.main
        if kind == "not_exported":
            m.usings[lib.hidden.name] = lib.hidden.full
            self.main_lines.append(f"print({lib.hidden.name}::scale(2).toString());")
        elif kind == "indirect":
            sf = lib.sub.facade
            self.main_lines.append(f"print({sf.full}::scaled(3).toString());")
        elif kind == "internal_signature":
            f = lib.facade.file
            h = self.ref(f, lib.hidden)
            f.body += [f"export class {self.fresh('Leak')} {{", "public:",
                       f"    static {h} make() {{ return new {h}(); }}", "}", ""]
        elif kind == "dep_cycle":
            if lib.sub is not None:
                other = lib.sub
            else:
                other = Project(self, "loop.back", "library", "libs/loop_back", lib_prefix="loop.back")
                self.libs.append(other)
                f = other.new_file("loop.back", "Back")
                f.body += ["export class Back {", "public:", "    static i64 one() { return 1; }", "}", ""]
                lib.deps.append((other.name, "../loop_back"))
            other.deps.append((lib.name, "../" + lib.base.split("/", 1)[1]))
        elif kind == "using_conflict":
            name = self.fresh("Dup")
            p = self.new_package(self.app)
            q = self.new_package(self.app, (p,))
            for pk in (p, q):
                f = self.app.new_file(pk, self.fresh("D"))
                f.body += [f"class {name} {{", "public:", "    static i64 v() { return 1; }", "}", ""]
                self.app.types.append(Type(name, f))
            m.usings[name] = f"{p}.{name}"
            self.second_using = f"using {q}.{name};"
            self.main_lines.append(f"print({name}::v().toString());")
        elif kind == "alias_shadow":
            pkgs = [pk for pk in self.app.packages if pk]
            p = pkgs[0] if pkgs else self.new_package(self.app)
            f = self.app.new_file(p, self.fresh("S"))
            name = self.fresh("Sh")
            f.body += [f"class {name} {{", "public:", "    i64 x = 0;", "}", ""]
            self.app.types.append(Type(name, f))
            others = [t for t in self.app.types if t.pkg and t.pkg != p]
            if others:
                f.aliases[name] = others[0].full
            else:
                f.aliases[name] = "cres.collections.Map"
        elif kind == "declared_twice":
            ts = [t for t in self.app.types if t.pkg]
            if ts:
                t = self.rng.choice(ts)
                f = self.app.new_file(t.pkg, self.fresh("Twice"))
                f.body += [f"class {t.name} {{", "}", ""]
            else:
                kind = "unknown_type"
        elif kind == "package_mismatch":
            pkgs = [pk for pk in self.app.packages if pk]
            p = pkgs[0] if pkgs else self.new_package(self.app)
            f = self.app.new_file(p, self.fresh("Wrong"))
            f.pkg = p + "x"
            f.body += [f"class {self.fresh('W')} {{", "}", ""]
        if kind == "unknown_type":
            m.usings["Nowhere"] = "nowhere.at.Nowhere"
        self.used["wild: " + kind] += 1
        return kind

    # ------------------------------------------------------------------ program

    def program(self):
        self.second_using = None
        runners = self.fill(self.app, self.rng.randint(2, 4))
        lib = self.library() if self.chance(0.45) else None
        if lib is not None:
            self.app.deps.append((lib.name, lib.base))
            if lib.sub is not None and self.chance(0.5):
                # the app names the indirect library itself and may then use it (R-11.12)
                self.app.deps.append((lib.sub.name, lib.sub.base))
                self.main_lines.append(f"print({self.ref(self.main, lib.sub.facade)}::scaled(4).toString());")
                self.used["indirect library listed"] += 1
        m = self.main
        lines = []
        for t, call in runners:
            lines.append(f"print({self.ref(m, t)}::{call}.toString());")
        if lib is not None:
            fc = self.ref(m, lib.facade)
            lines.append(f"print({fc}::scaled({self.rng.randint(0, 9)}).toString());")
            lines.append(f"print({fc}::runAll());")
            if lib.sub is not None:
                lines.append(f"print({fc}::deeper(5).toString());")
        lines += self.main_lines
        if self.wild:
            self.main_lines = []
            self.violate(lib)
            lines += self.main_lines
        m.body += ["i32 main(string[] args) {"] + ["    " + x for x in lines] + ["    return 0;", "}"]
        files = {"cres.yaml": self.app.yaml()}
        for proj in [self.app] + self.libs:
            if proj is not self.app:
                files[proj.path("cres.yaml")] = proj.yaml()
            for f in proj.files:
                text = f.text()
                if f is m and self.second_using:
                    text = self.second_using + "\n" + text
                if f.body or f is m:
                    files[f.path] = text
        self.used["packages"] += sum(1 for p in self.app.packages if p)
        return files


def generate(seed):
    g = Gen(seed)
    files = g.program()
    return files, g.used
