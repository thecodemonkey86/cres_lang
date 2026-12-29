"""Fuzzer for the whole language (M53): typed random programs, compared across the
implementations.

    python cres-compiler/fuzz_lang.py [--seeds N] [--first S] [-j N] [--exe CRESCC]
                                      [--cresc CRESC] [--native K] [--sanitize KIND]
                                      [--no-cresc] [--no-reduce] [--max-time SECONDS]
                                      [--keep DIR] [--variants] [--stats] [-v] [--same EXE]
                                      [--build LIST] [--stop] [--skip-splice PATTERN]
                                      [--profile NAME]
    python cres-compiler/fuzz_lang.py --show SEED [--profile NAME]

--profile takes another generator for the same comparison: `alias` (this one, with a value and a
second way to reach it or change it in every step; --native 1), `forms` (fuzz_forms.py: the forms
behind the catalogue of old faults, cres-compiler/faults; --native 1), `threads` (fuzz_threads.py),
`world` (fuzz_world.py: files), `packages` (fuzz_packages.py) and `ffi` (fuzz_ffi.py: C and C++).

--variants also writes each accepted program in the forms of cres-grammar/tools/variants.py
(parens, rename, order, fmt) and compares what cresi prints with the original.

A program is drawn from a seed: enums, classes with inheritance, virtual methods, constructors
and destructors that print, exception classes, static functions, and a `main` made of steps
that each print a check value. The generator keeps track of the type of every expression, of
the range of every integer (so that a program overflows only where it is meant to), of moved,
borrowed and nullable variables, and of what may throw; with a small probability (--wild, on
by default for one seed in ten) it ignores this bookkeeping in one place, so that programs to
be rejected arise as well. With a small probability a program ends in a program error on
purpose (overflow, index, cast), because the cleanup after it is part of what is compared.
Every program terminates: loops count to a literal bound and no function calls a later one.

Checked per seed:

  diagnose   `cresc diagnose` and `crescc diagnose` give the same verdict and the same messages
             (as in fuzz_mut.py); a program that both reject is counted with its rule
  interp     accepted programs: `crescc run --interp` twice (the same output both times),
             with --release, and `cresc run` in both modes: output, error output and exit
             code are the same
  native     every K-th seed (--native K, default 5; 0 for none): `crescc build` in debug and
             release mode, with CRES_GEN_NOCOMPACT=1 and with CRES_GEN_NOSPEC=1, and with
             --sanitize KIND under CRES_SANITIZE=KIND; each against the interpreter

A run longer than 10 s (60 s with --profile ffi, whose first run also builds the C or C++
library, and with --profile forms, whose programs also call until the stack ends; 900 s for a
native build) is a finding, not a skipped case. For every
finding the program is reduced with reduce.py to the smallest one that still shows the same
kind of finding and written to --keep (default cres-compiler/build/fuzz/lang) with the seed.
--stats prints how many programs were accepted, the rules of the rejected ones and how often
each building block occurred. --max-time starts no seed after so many seconds; every 25 seeds
a line reports the progress. Exit code 0 if there is no finding.

For faults.py: --same EXE builds a program natively only in the modes whose C code differs from what
the crescc at EXE generates (unchanged.py; without the variants NOCOMPACT and NOSPEC), and leaves out
what cannot differ then: cresi and
cresc if cresi next to both is the same file, the messages of cresc if crescc is the same file.
--build LIST (such as native:debug,sanitize:debug,native:release) then builds one variant of each such
program, by turns: building costs the most, and another program shows more than the same one again.
Without --same it builds all variants of LIST and no other (faults.py checks a finding that way
with today's crescc).
--stop starts no seed after the first finding. --skip-splice PATTERN (also several times) splices no
conformance test whose path contains PATTERN; the other programs stay as they are.
"""

import collections
import difflib
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import fuzz_mut as fm  # noqa: E402
import reduce as red  # noqa: E402
import unchanged  # noqa: E402

WIN = sys.platform == "win32"
VCVARS = r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"
RUN_TIMEOUT = 10
RUN_TIMEOUT_LONG = 60    # ffi builds its library in the first run, forms has calls until the stack ends
BUILD_TIMEOUT = 900
# Windows konnte den Prozess nicht starten (die Maschine ist überlastet oder die Sitzung endet): kein
# Befund über das Programm
DLL_INIT_FAILED = 0xC0000142


# ---------------------------------------------------------------- types

class Ty:
    """A type: kind, Cres spelling, parts (element types), and for classes and enums the
    declaration."""

    def __init__(self, kind, name, parts=(), decl=None):
        self.kind = kind
        self.name = name
        self.parts = tuple(parts)
        self.decl = decl

    def __eq__(self, other):
        return isinstance(other, Ty) and self.name == other.name

    def __hash__(self):
        return hash(self.name)

    def __repr__(self):
        return self.name


# Grenzen des Typs und Schranke B: jeder gespeicherte Wert (Variable, Feld, Parameter, Ergebnis,
# Element) liegt in [-B, B] oder [0, B]; die Typen ab 32 Bit dürfen in Zählschritten darüber
# hinauswachsen (SLACK), womit die Rechnung über die Bereiche weiter stimmt
INTS = {
    "i8": (-2 ** 7, 2 ** 7 - 1, 100), "i16": (-2 ** 15, 2 ** 15 - 1, 10000),
    "i32": (-2 ** 31, 2 ** 31 - 1, 100000), "i64": (-2 ** 63, 2 ** 63 - 1, 1000000),
    "ui8": (0, 2 ** 8 - 1, 200), "ui16": (0, 2 ** 16 - 1, 50000),
    "ui32": (0, 2 ** 32 - 1, 100000), "ui64": (0, 2 ** 64 - 1, 1000000),
}
SLACK = 200000
BITS = {"i8": 8, "i16": 16, "i32": 32, "i64": 64, "ui8": 8, "ui16": 16, "ui32": 32, "ui64": 64}
WIDEN = {
    "i8": ["i16", "i32", "i64"], "i16": ["i32", "i64"], "i32": ["i64"], "i64": [],
    "ui8": ["ui16", "ui32", "ui64", "i16", "i32", "i64"], "ui16": ["ui32", "ui64", "i32", "i64"],
    "ui32": ["ui64", "i64"], "ui64": [],
}
INT_TYPES = {n: Ty("int", n) for n in INTS}
F64 = Ty("f64", "f64")
BOOL = Ty("bool", "bool")
CHAR = Ty("char", "char")
STR = Ty("string", "string")
VOID = Ty("void", "void")
I64 = INT_TYPES["i64"]
I32 = INT_TYPES["i32"]


def signed(name):
    return name[0] == "i"


def widens(a, b):
    return a == b or b in WIDEN[a]


def common(a, b):
    """The common type of two integer types by R-4.12, or None."""
    if a == b:
        return a
    both = [t for t in INTS if widens(a, t) and widens(b, t)]
    return min(both, key=lambda t: (BITS[t], t)) if both else None


def storage(name):
    lo, hi, b = INTS[name]
    return (-b if lo < 0 else 0), b


def assumed(name):
    lo, hi = storage(name)
    if BITS[name] >= 32:
        return (lo - SLACK if lo < 0 else 0), hi + SLACK
    return lo, hi


def opt(t):
    return Ty("opt", t.name + "?", [t])


def vec(t):
    return Ty("vec", t.name + "[]", [t])


def tup(ts):
    return Ty("tuple", "(" + ", ".join(t.name for t in ts) + ")", ts)


def copyable(t):
    if t.kind in ("int", "f64", "bool", "char", "string"):
        return True
    if t.kind == "enum":
        return not t.decl.data
    if t.kind in ("tuple", "opt"):
        return all(copyable(p) for p in t.parts)
    return False


class IntX:
    """An integer expression: text, range and static type name."""

    def __init__(self, text, lo, hi, sty, atom=False, lit=False):
        self.text = text
        self.lo = lo
        self.hi = hi
        self.sty = sty
        self.atom = atom
        self.lit = lit                       # ein Literal: nimmt den Typ aus dem Zusammenhang (R-4.7)

    def paren(self):
        return self.text if self.atom else "(" + self.text + ")"


class Var:
    def __init__(self, name, ty, const=False, field=False):
        self.name = name
        self.ty = ty
        self.const = const
        self.field = field
        self.live = True
        self.locked = 0                      # geliehen oder Schleifenzähler: nicht ändern, nicht verschieben
        self.counter = False                 # Zähler einer Schleife: auch ein wildes Programm ändert ihn nicht
        self.nonnull = False
        self.min_len = 0


class Enum:
    def __init__(self, name, variants):
        self.name = name
        self.variants = variants             # [(Name, [(Feldname, Typ)])]
        self.data = any(fields for _, fields in variants)
        self.ty = Ty("enum", name, decl=self)


class Method:
    def __init__(self, name, params, ret, mut=False, static=False, virtual="", throws=False, cost=1):
        self.name = name
        self.params = params                 # [(Name, Typ, Art)] mit Art "", "mut" oder "own"
        self.ret = ret
        self.mut = mut
        self.static = static
        self.virtual = virtual
        self.throws = throws
        self.cost = cost
        self.rank = 0                        # ein Rumpf ruft nur Methoden mit kleinerem Rang: kein Kreis


class Class:
    def __init__(self, name, base=None):
        self.name = name
        self.base = base
        self.fields = []                     # eigene Felder [(Name, Typ)]
        self.ctor = []                       # Parameter des Konstruktors [(Name, Typ)], die der Basis zuerst
        self.methods = []
        self.dtor = False
        self.exception = False
        self.ty = Ty("class", name, decl=self)

    def all_fields(self):
        return (self.base.all_fields() if self.base else []) + self.fields

    def all_methods(self):
        seen = {}
        for m in (self.base.all_methods() if self.base else []) + self.methods:
            seen[m.name] = m
        return list(seen.values())

    def is_a(self, other):
        return self is other or (self.base is not None and self.base.is_a(other))


class Env:
    """The variables in scope and what the surrounding code allows."""

    def __init__(self, parent=None):
        self.parent = parent
        self.vars = []
        self.cls = parent.cls if parent else None
        self.mut_this = parent.mut_this if parent else False
        self.static = parent.static if parent else True
        self.ret = parent.ret if parent else None
        self.loop = parent.loop if parent else 0
        self.guarded = parent.guarded if parent else False     # in einem try mit catch (Exception)
        self.mult = parent.mult if parent else 1               # wie oft der Code höchstens läuft
        self.no_fields = parent.no_fields if parent else False
        self.exclude = parent.exclude if parent else frozenset()
        self.rank = parent.rank if parent else 10 ** 9
        self.calls = parent.calls if parent else 0             # Aufrufe ineinander in einem Ausdruck

    def all(self):
        e = self
        out = []
        while e is not None:
            out += e.vars
            e = e.parent
        return out

    def add(self, v):
        self.vars.append(v)
        return v


# ---------------------------------------------------------------- generator

WORDS = ["ab", "cd", "xyz", "", "Q", "né", "mm", "0", "tea", "x y"]
CHARS = ["a", "b", "z", "A", "0", "ß", " "]


PRELUDE = {
    # M58 (--profile alias): ein Objekt mit Strings, kompakten Vektoren, rohen Feldern, Tupeln und
    # Maps, das über zwei shared-Verweise erreichbar ist; Au ändert es über den zweiten Weg. at, pp,
    # word und entry geben ihren Borrow über eine Variable, eine Schleife oder eine Auswahl zurück
    # (V-13.6)
    "Al": """class Al {
public:
    string[] ss = ["a" + "b", "c"];
    string s = "a" + "b";
    string? o = "a" + "b";
    i64[] ns = [1, 2, 3];
    f64[] ds = [0.5, 1.5, 2.5];
    i32[] js = [1, 2, 3];
    (i64, i64)[] tv = [(1, 2), (3, 4)];
    (i64, string) t = (1, "t" + "u");
    (i64, i64) p = (1, 2);
    Map<i64, string> m = new Map<i64, string>();
    Map<i64, i64> mi = new Map<i64, i64>();
    i64 n = 0;
    f64 w = 0.5;
    constructor() {
        m.put(1, "m" + "v");
        mi.put(1, 3);
    }
    string swap() mut {
        ss = ["n" + "eu", "z"];
        s = "c" + "d";
        o = "c" + "d";
        m.put(1, "x" + "y");
        t = (2, "w" + "x");
        n++;
        return "q";
    }
    i64 grow() mut {
        ns.push(n);
        ds.push(0.25);
        js.push(7);
        n++;
        return n;
    }
    ref mut i64 at() mut {
        ref mut i64 r = mut n;
        return mut r;
    }
    ref mut f64 af() mut { return mut w; }
    ref mut (i64, i64) pp() mut {
        ref mut (i64, i64) r = mut p;
        return mut r;
    }
    ref string? word(i64 k) {
        for (string x : ss) {
            if (x.length > k) { return x; }
        }
        return k > 1 ? null : o;
    }
    ref string? entry(i64 k) {
        for ((i64 i, string x) : m) {
            if (i > k) { return x; }
        }
        return m.get(k) ?? word(k);
    }
    string show() {
        return ss.seq().join("/") + " " + s + " " + (o ?? "-") + " " + ns.seq().map((i64 x) => x.toString()).join(",")
            + " " + ds.seq().map((f64 x) => x.toString()).join(",") + " " + js.seq().map((i32 x) => x.toString()).join(",")
            + " " + tv[0].0.toString() + "," + tv[0].1.toString() + "," + tv[1].0.toString() + "," + tv[1].1.toString()
            + " " + t.0.toString() + t.1 + " " + p.0.toString() + "," + p.1.toString() + " " + (m.get(1) ?? "-") + " " + (mi.get(1) ?? 0).toString()
            + " " + n.toString() + " " + w.toString() + " " + (word(1) ?? "-") + " " + (entry(1) ?? "-") + " " + (entry(0) ?? "-");
    }
}""",
    # M60: Zwischenwerte aus Aufrufen (Katalog cgen-lock-weak-temp-leak, cgen-funcvalue-temp-leak)
    "Tw": """class Tw {
public:
    string name;
    constructor(string name) { this.name = name; }
    static weak Tw find(shared Tw t) { return t; }
    static own Func<i64, string> greet(string w) {
        string s = w + " ";
        return own (i64 n) => s + n.toString();
    }
    static own Func<i64, i64> add(i64 k) { return own (i64 n) => n * 3 + k; }
}""",
    # M63: geteilte Werte (R-4.53): Tupel mit einem Objekt, Funktionswerte und Enums mit Daten unter
    # shared, mit mehreren Haltern, weak und Schreibzugriffen
    "Sv": """class Sb {
public:
    i64 n;
    string tag;
    constructor(i64 n, string tag) { this.n = n; this.tag = tag; }
    copy(Sb o) { n = o.n; tag = o.tag + "c"; }
    destructor() { print("~Sb " + tag + " " + n.toString()); }
}

enum Sh {
    Dot,
    Circle(i64 r),
    Named(Sb b)
}

enum St {
    Nil,
    Word(string w),
    Pair(string w, i64 k)
}

class Se {
public:
    Sh e;
    constructor(own Sh e) { this.e = e; }
    void reset() mut { e = Sh::Dot; }
}

class Sv {
public:
    shared (Sb, i64) t;
    weak (Sb, i64) w;
    shared Func<i64, i64>? f = null;
    shared Sh? e = null;
    constructor(shared (Sb, i64) t) { this.t = t; this.w = t; }
    static i64 size(Sh s) {
        switch (s) {
            case Circle(r):
                return r;
            case Named(b):
                return b.n;
            default:
                return 0;
        }
    }
    static i64 sum((Sb, i64) p) { return p.0.n + p.1; }
    static void bump(mut i64 x) { x += 10; }
    static i64 twice(Func<i64, i64> g, i64 v) { return g(g(v)); }
    static shared T keep<T>(shared T x) { return x; }
    static bool alive<T>(weak T x) { return x.lock() != null; }
    static bool alike<T>(shared T a, shared T b) { return same(a, b); }
    shared (Sb, i64) get() { return t; }
}""",
    "Au": """class Au {
public:
    static void wipe(shared Al j) {
        j.ss = ["n" + "eu", "z"];
        j.s = "x" + "y";
        j.o = "x" + "y";
        j.t = (2, "x" + "y");
        j.m.put(1, "x" + "y");
        j.n++;
    }
    static string f(string x, shared Al j) { wipe(j); return x + "!"; }
    static string sw(mut Al a) { return a.swap(); }
    static string late(string x, Func<void> l) { l(); return x + "!"; }
    static string early(Func<void> l, string x) { l(); return x + "!"; }
    static i64 bump(shared Al j) { return j.grow(); }
    static i64 inc(mut i64 x) { x++; return x; }
    static i64 swi(mut Al a, i64 i) { a.ss = ["n" + "eu", "z"]; a.ns = [7, 8, 9]; a.n++; return i; }
    static i64 sws(shared Al j, i64 i) { j.ss = ["n" + "eu", "z"]; j.ns = [7, 8, j.n]; j.n++; return i; }
    static i64 total(Slice<i64> v, i64 k) {
        i64 t = k;
        for (i64 x : v) { t = t * 2 + x; }
        return t;
    }
    static f64 incf(mut f64 x) { x = x + 1.0; return x; }
    static string join(string a, string b) { return a + b; }
    static string fv(Func<string, string, string> g, mut Al b) { return g(b.ss[0], Au::sw(mut b)); }
    static i64 wide(i64 v) { return v * v * v; }
    static f64 half(f64 v) { return v / 4.0; }
    static string clr(shared Al j) {
        j.ns.clear();
        j.ns.push(9);
        j.ns.push(8);
        j.ns.push(7);
        j.ss.clear();
        j.ss.push("r");
        j.ss.push("s");
        return "c";
    }
    static i64 kill(own Dt d) { return d.id; }
    static string name(own Dt d) { return d.id.toString(); }
}""",
    "Ho": """class Ho {
public:
    shared Al a;
    Al[] kept = [new Al()];
    constructor(shared Al a) { this.a = a; }
}""",
    # Destruktoren, die shared-Zustand ändern
    "Nw": """enum Nw {
    W(i64 v),
    F(f64 y)
}

class Nu {
public:
    static i64 un(Nw z) {
        switch (z) {
            case Nw::W(v): return v * v * v;
            case Nw::F(y): return cast<i64>(y * y * 4.0);
        }
    }
}""",
    "Dt": """class Dt {
public:
    shared Al log;
    i64 id;
    constructor(shared Al log, i64 id) {
        this.log = log;
        this.id = id;
    }
    destructor() {
        log.ns.push(id);
        log.s = log.s + id.toString();
        log.n++;
    }
}""",
    # base(mut x)
    "Ba": """class Ba {
public:
    i64 seen = 0;
    constructor(mut i64 x) {
        x = x * 2 + 1;
        seen = x;
    }
}

class Bb : Ba {
public:
    constructor(mut i64 y) : base(mut y) { seen += y; }
}

class Bs : Ba {
public:
    string tag;
    constructor(mut i64 y, mut string s) : base(mut y) {
        s = s + y.toString();
        tag = s;
    }
}""",
    # M54: Methoden mit where-Schranken (Lücke aus M53)
    "Wh": """class Wh<K, V> {
public:
    K[] ks = [];
    V[] vs = [];
    constructor() { }
    void put(own K k, own V v) mut {
        ks.push(k);
        vs.push(v);
    }
    K[] keyCopies() where K : Copyable {
        K[] out = [];
        for (K k : ks) {
            out.push(k);
        }
        return out;
    }
    i64 indexOf(K k) where K : Equatable<K> {
        for (i64 i = 0; i < ks.length; i++) {
            if (ks[i] == k) {
                return i;
            }
        }
        return -1;
    }
    V? find(K k) where K : Equatable<K>, V : Copyable {
        i64 i = indexOf(k);
        if (i < 0) {
            return null;
        }
        return vs[i];
    }
    i64 least() where K : Comparable<K> {
        i64 b = -1;
        for (i64 i = 0; i < ks.length; i++) {
            if (b < 0 || ks[i].compareTo(ks[b]) < 0) {
                b = i;
            }
        }
        return b;
    }
}""",
    # M54: Orte für Zuweisungen mit Wirkung auf der rechten Seite (blk_place, blk_element); die
    # Methoden schreiben über this, wie es der Prüfbericht zu baa13b8 als Fehler fand
    "Pl": """class Pl {
public:
    i64 f = 1;
    i32 g = 2;
    (i64, i64) tp = (3, 4);
    static i64 b64(mut i64 x) { x++; return x; }
    static i32 b32(mut i32 x) { x++; return x; }
    static i16 b16(mut i16 x) { x++; return x; }
    static ui8 bu8(mut ui8 x) { x++; return x; }
    static f64 bf(mut f64 x) { x = x + 1.0; return x; }
    void selfStep(i64 k) mut {
        if (k % 3 == 0) {
            this.f += this.f++;
        } else if (k % 3 == 1) {
            g = g++ + g;
            this.tp.0 += this.tp.1++;
        } else {
            this.f += Pl::b64(mut this.f);
            tp.1 = Pl::b64(mut tp.0) + tp.1;
        }
    }
}""",
    "Box": """class Box<T> {
public:
    T item;
    i64 uses = 0;
    constructor(own T item) { this.item = item; }
    void put(own T next) mut {
        item = next;
        uses++;
    }
}""",
    "Cell": """class Cell<T : Copyable> {
public:
    T value;
    T[] history = [];
    constructor(T value) { this.value = value; }
    T get() { return value; }
    void set(T x) mut {
        history.push(value);
        value = x;
    }
    (T, T) pair() { return (value, value); }
    i64 count() { return history.length; }
    T[] all() {
        T[] out = [];
        for (T x : history) {
            out.push(x);
        }
        out.push(value);
        return out;
    }
}""",
    "Gx": """class Gx {
public:
    static T pick<T : Copyable>(bool first, T a, T b) {
        if (first) {
            return a;
        }
        return b;
    }
    static bool same<T : Equatable<T>>(T a, T b) { return a.equals(b); }
    static i32 order<T : Comparable<T>>(T a, T b) { return a.compareTo(b); }
    static T[] repeat<T : Copyable>(T x, i64 n) {
        T[] out = [];
        for (i64 i = 0; i < n; i++) {
            out.push(x);
        }
        return out;
    }
    static i64 apply(Func<i64, i64> f, i64 x) { return f(x); }
    static i64 twice(Func<i64, i64> f, i64 x) { return f(f(x) % 1000); }
    static string each(i64[] xs, Func<i64, string> f) {
        string out = "";
        for (i64 x : xs) {
            out += f(x);
        }
        return out;
    }
    static i64 depth(i64 n, i64 acc) {
        if (n <= 0) {
            return acc;
        }
        return Gx::depth(n - 1, (acc * 3 + n) % 1009);
    }
}""",
    "Item": """mixin Tagged {
    string tag();
    string label() { return "<" + tag() + ">"; }
}

class Item {
    import Tagged;
    import Equatable<Item>;
    import Comparable<Item>;
    import Hashable;
public:
    i64 id;
    string name;
    constructor(i64 id, string name) {
        this.id = id;
        this.name = name;
    }
    string tag() { return name + id.toString(); }
    bool equals(Item other) { return id == other.id; }
    i32 compareTo(Item other) { return id < other.id ? -1 : (id > other.id ? 1 : 0); }
    i64 hash() { return id; }
}""",
    "Shape": """abstract class Shape {
public:
    abstract i64 area();
    virtual string kind() { return "shape"; }
}

class Rect : Shape {
public:
    i64 w;
    i64 h;
    constructor(i64 w, i64 h) {
        this.w = w;
        this.h = h;
    }
    destructor() { print("~Rect " + w.toString()); }
    override i64 area() { return w * h; }
    override string kind() { return "rect"; }
}

class Sq : Shape {
public:
    i64 side;
    constructor(i64 side) { this.side = side; }
    override i64 area() { return side * side; }
}""",
    "Res": """class Res {
public:
    string name;
    i64 n;
    constructor(string name, i64 n) {
        this.name = name;
        this.n = n;
    }
    destructor() { print("~Res " + name + " " + n.toString()); }
    void bump() mut { n = (n + 1) % 1000; }
}""",
}
USINGS = {"Map": "using cres.collections.Map;", "Set": "using cres.collections.Set;",
          "Entry": "using cres.collections.Entry;"}


class Blocks:
    """Building blocks beyond expressions and control flow: each returns the lines of a step and
    leaves its results in variables of the scope."""

    def need(self, name):
        if name in USINGS:
            self.usings.add(name)
        elif name not in self.prelude:
            self.prelude.append(name)

    def idx(self, env, n):
        """Text of an i64 expression in [0, n)."""
        if self.chance(0.5):
            return str(self.rng.randrange(n))
        e = self.typed(self.int_expr(env, "i64", 1))
        if e.sty != "i64":
            e = IntX(f"cast<i64>({e.text})", e.lo, e.hi, "i64", atom=True)
        if e.lo >= 0:
            return f"{e.paren()} % {n}"
        return f"({e.paren()} % {n} + {n}) % {n}"

    def elem_type(self):
        return self.pick([I64, I64, I32, INT_TYPES["i8"], INT_TYPES["ui8"], INT_TYPES["ui32"], INT_TYPES["i16"],
                          STR, STR, BOOL, CHAR, F64])

    def vectors(self, env, elem=None):
        return [v for v in env.all() if v.live and v.ty.kind == "vec" and v.name not in env.exclude
                and not v.field and (elem is None or v.ty.parts[0] == elem)]

    def new_vector(self, env, ind, elem=None, at_least=0):
        elem = elem or self.elem_type()
        name = self.fresh("xs")
        n = self.rng.randint(max(at_least, 0), max(at_least, 5))
        items = [self.value(env, elem, 1) for _ in range(n)]
        v = env.add(Var(name, vec(elem)))
        v.min_len = n
        self.mark("vector")
        return v, [f"{ind}{elem.name}[] {name} = [{', '.join(items)}];"]

    def blk_vector(self, env, ind):
        out = []
        have = self.vectors(env)
        if have and self.chance(0.6):
            v = self.pick(have)
        else:
            v, out = self.new_vector(env, ind)
        elem = v.ty.parts[0]
        sub = Env(env)
        sub.exclude = env.exclude | {v.name}
        for _ in range(self.rng.randint(1, 3)):
            r = self.rng.random()
            if r < 0.3 and not v.locked and not v.const:
                self.mark("push")
                out.append(f"{ind}{v.name}.push({self.value(sub, elem, 1)});")
            elif r < 0.45 and v.min_len > 0 and not v.locked and not v.const:
                self.mark("index write")
                out.append(f"{ind}{v.name}[{self.rng.randrange(v.min_len)}] = {self.value(sub, elem, 1)};")
            elif r < 0.6 and v.min_len > 0 and copyable(elem):
                self.mark("index read")
                x = self.fresh("x")
                out.append(f"{ind}{elem.name} {x} = {v.name}[{self.rng.randrange(v.min_len)}];")
                env.add(Var(x, elem))
            elif r < 0.7 and not v.locked and not v.const:
                self.mark("index guarded")
                k = self.fresh("k")
                out.append(f"{ind}i64 {k} = {self.idx(env, 6)};")
                out.append(f"{ind}if ({k} < {v.name}.length) {{")
                out.append(f"{ind}    {v.name}[{k}] = {self.value(sub, elem, 1)};")
                out.append(f"{ind}}}")
                kv = env.add(Var(k, I64, const=True))
            elif r < 0.85:
                out += self.vector_loop(env, ind, v)
            elif copyable(elem):
                self.mark("copy vector")
                c = self.fresh("xs")
                out.append(f"{ind}{elem.name}[] {c} = copy({v.name});")
                cv = env.add(Var(c, v.ty))
                cv.min_len = v.min_len
            else:
                out.append(f"{ind}print({v.name}.length.toString());")
        return out

    def vector_loop(self, env, ind, v):
        """A loop over a vector that folds it into a check value, or changes the elements."""
        elem = v.ty.parts[0]
        x = self.fresh("e")
        out = []
        if elem.kind == "int" and not v.locked and not v.const and self.chance(0.3):
            self.mark("for mut")
            step = f"{x} = {x} / 2;" if BITS[elem.name] < 32 or not signed(elem.name) else f"{x} = {x} + {self.rng.randint(1, 3)};"
            return [f"{ind}for (mut {elem.name} {x} : mut {v.name}) {{", f"{ind}    {step}", f"{ind}}}"]
        self.mark("for each")
        acc = self.fresh("acc")
        if elem.kind == "int":
            wide = "ui64" if elem.name == "ui64" else "i64"
            out.append(f"{ind}{wide} {acc} = 0;")
            out.append(f"{ind}for ({elem.name} {x} : {v.name}) {{")
            out.append(f"{ind}    {acc} = ({acc} * 3 + {x}) % 1000003;")
            out.append(f"{ind}}}")
            env.add(Var(acc, INT_TYPES[wide]))
            # der Rest kann bei i64 negativ sein; die Schranke des Typs hält er
            return out
        out.append(f"{ind}string {acc} = \"\";")
        out.append(f"{ind}for ({elem.name} {x} : {v.name}) {{")
        inner = Env(env)
        inner.add(Var(x, elem, const=True))
        out.append(f"{ind}    {acc} += {self.show(inner, x, elem)} + \";\";")
        out.append(f"{ind}}}")
        env.add(Var(acc, STR))
        return out

    def blk_slice(self, env, ind):
        have = [v for v in self.vectors(env) if v.min_len >= 2 and copyable(v.ty.parts[0])]
        out = []
        if have and self.chance(0.6):
            v = self.pick(have)
        else:
            v, out = self.new_vector(env, ind, self.pick([I64, STR, I32, CHAR]), 2)
        elem = v.ty.parts[0]
        a = self.rng.randrange(v.min_len)
        b = self.rng.randint(a, v.min_len)
        s = self.fresh("sl")
        self.mark("slice")
        rng_text = self.pick([f"{a}..{b}", f"{a}..", f"..{b}"])
        out.append(f"{ind}{{")
        out.append(f"{ind}    Slice<{elem.name}> {s} = {v.name}[{rng_text}];")
        x = self.fresh("e")
        inner = Env(env)
        inner.add(Var(x, elem, const=True))
        out.append(f"{ind}    string t{s} = {s}.length.toString();")
        out.append(f"{ind}    for ({elem.name} {x} : {s}) {{")
        out.append(f"{ind}        t{s} += \",\" + {self.show(inner, x, elem)};")
        out.append(f"{ind}    }}")
        out.append(f"{ind}    print(\"{s} \" + t{s});")
        out.append(f"{ind}}}")
        return out

    def blk_array(self, env, ind):
        elem = self.pick([I64, I32, INT_TYPES["i8"], BOOL, CHAR, STR])
        n = self.rng.randint(1, 4)
        a = self.fresh("arr")
        self.mark("fixed array")
        out = [f"{ind}{elem.name}[{n}] {a} = [{', '.join(self.value(env, elem, 1) for _ in range(n))}];"]
        if self.chance(0.6):
            out.append(f"{ind}{a}[{self.rng.randrange(n)}] = {self.value(env, elem, 1)};")
        x = self.fresh("e")
        inner = Env(env)
        inner.add(Var(x, elem, const=True))
        t = self.fresh("t")
        out.append(f"{ind}string {t} = {a}.length.toString();")
        out.append(f"{ind}for ({elem.name} {x} : {a}) {{")
        out.append(f"{ind}    {t} += \",\" + {self.show(inner, x, elem)};")
        out.append(f"{ind}}}")
        env.add(Var(t, STR))
        return out

    # ------------------------------------------------------------ maps and sets

    def key_value(self, env, ty):
        """A key from a small domain, so that keys meet again."""
        if ty.kind == "string":
            return self.pick(['"a"', '"b"', '"ab"', '""', '"né"']) if self.chance(0.8) else self.str_expr(env, 1)
        if ty.kind == "int":
            return self.idx(env, 5) if ty.name == "i64" else str(self.rng.randrange(5))
        if ty.kind == "char":
            return "'" + self.pick(["a", "b", "z"]) + "'"
        if ty.kind == "bool":
            return self.pick(["true", "false"])
        if ty.kind == "tuple":
            return "(" + ", ".join(self.key_value(env, p) for p in ty.parts) + ")"
        if ty.kind == "class":
            return f"new Item({self.rng.randrange(4)}, {self.pick(['\"p\"', '\"q\"'])})"
        raise ValueError(ty.kind)

    def key_type(self):
        r = self.rng.random()
        if r < 0.35:
            return STR
        if r < 0.65:
            return I64
        if r < 0.75:
            return I32
        if r < 0.82:
            return CHAR
        if r < 0.87:
            return BOOL
        if r < 0.95:
            return tup([self.pick([I64, STR]), self.pick([I64, CHAR])])
        self.need("Item")
        return self.item_ty

    def blk_map(self, env, ind):
        self.need("Map")
        maps = [v for v in env.all() if v.live and v.ty.kind == "map" and v.name not in env.exclude and not v.field]
        out = []
        if maps and self.chance(0.6):
            m = self.pick(maps)
        else:
            kt = self.key_type()
            vt = self.pick([I64, I64, STR, I32, BOOL, tup([I64, STR])])
            name = self.fresh("mp")
            ty = Ty("map", f"Map<{kt.name}, {vt.name}>", [kt, vt])
            m = env.add(Var(name, ty))
            self.mark("map")
            out.append(f"{ind}{ty.name} {name} = new {ty.name}();")
        kt, vt = m.ty.parts
        sub = Env(env)
        sub.exclude = env.exclude | {m.name}
        writable = not m.locked and not m.const
        for _ in range(self.rng.randint(2, 4)):
            r = self.rng.random()
            if r < 0.45 and writable:
                self.mark("map put")
                out.append(f"{ind}{m.name}.put({self.key_value(sub, kt)}, {self.value(sub, vt, 1)});")
            elif r < 0.6 and copyable(vt):
                self.mark("map get")
                g = self.fresh("g")
                out.append(f"{ind}{vt.name}? {g} = {m.name}.get({self.key_value(sub, kt)});")
                env.add(Var(g, opt(vt)))
            elif r < 0.7:
                self.mark("map contains")
                c = self.fresh("has")
                out.append(f"{ind}bool {c} = {m.name}.contains({self.key_value(sub, kt)});")
                env.add(Var(c, BOOL))
            elif r < 0.8 and writable and copyable(vt):
                self.mark("map remove")
                g = self.fresh("rm")
                out.append(f"{ind}{vt.name}? {g} = {m.name}.remove({self.key_value(sub, kt)});")
                env.add(Var(g, opt(vt)))
            elif r < 0.9:
                out += self.map_loop(env, ind, m)
            else:
                n = self.fresh("n")
                out.append(f"{ind}i64 {n} = {m.name}.length();")
                env.add(Var(n, I64))
        return out

    def map_loop(self, env, ind, m):
        kt, vt = m.ty.parts
        t = self.fresh("t")
        inner = Env(env)
        self.mark("for map")
        out = [f"{ind}string {t} = \"\";"]
        if self.chance(0.5) and copyable(kt) and copyable(vt):
            k, v = self.fresh("k"), self.fresh("v")
            inner.add(Var(k, kt, const=True))
            inner.add(Var(v, vt, const=True))
            out.append(f"{ind}for (({kt.name} {k}, {vt.name} {v}) : {m.name}) {{")
            out.append(f"{ind}    {t} += {self.show(inner, k, kt)} + \"=\" + {self.show(inner, v, vt)} + \";\";")
        else:
            self.need("Entry")
            e = self.fresh("en")
            out.append(f"{ind}for (Entry<{kt.name}, {vt.name}> {e} : {m.name}) {{")
            out.append(f"{ind}    {t} += {self.show(inner, e + '.key', kt)} + \"=\" + {self.show(inner, e + '.value', vt)} + \";\";")
        out.append(f"{ind}}}")
        env.add(Var(t, STR))
        return out

    def blk_set(self, env, ind):
        self.need("Set")
        sets = [v for v in env.all() if v.live and v.ty.kind == "set" and v.name not in env.exclude and not v.field]
        out = []
        if sets and self.chance(0.6):
            s = self.pick(sets)
        else:
            kt = self.key_type()
            name = self.fresh("st")
            ty = Ty("set", f"Set<{kt.name}>", [kt])
            s = env.add(Var(name, ty))
            self.mark("set")
            out.append(f"{ind}{ty.name} {name} = new {ty.name}();")
        kt = s.ty.parts[0]
        sub = Env(env)
        sub.exclude = env.exclude | {s.name}
        writable = not s.locked and not s.const
        for _ in range(self.rng.randint(2, 4)):
            r = self.rng.random()
            if r < 0.5 and writable:
                out.append(f"{ind}{s.name}.add({self.key_value(sub, kt)});")
            elif r < 0.65:
                c = self.fresh("has")
                out.append(f"{ind}bool {c} = {s.name}.contains({self.key_value(sub, kt)});")
                env.add(Var(c, BOOL))
            elif r < 0.75 and writable:
                out.append(f"{ind}{s.name}.remove({self.key_value(sub, kt)});")
            elif r < 0.9:
                self.mark("for set")
                t = self.fresh("t")
                x = self.fresh("e")
                inner = Env(env)
                out.append(f"{ind}string {t} = {s.name}.length().toString();")
                out.append(f"{ind}for ({kt.name} {x} : {s.name}) {{")
                out.append(f"{ind}    {t} += \",\" + {self.show(inner, x, kt)};")
                out.append(f"{ind}}}")
                env.add(Var(t, STR))
            else:
                others = [v for v in env.all() if v.live and v.ty == s.ty and v is not s]
                if others:
                    other = self.pick(others).name
                else:
                    # a second set of this type is rare by itself (14 of 10,000 programs)
                    other = self.fresh("st")
                    out.append(f"{ind}{s.ty.name} {other} = new {s.ty.name}();")
                    for _ in range(self.rng.randint(0, 2)):
                        out.append(f"{ind}{other}.add({self.key_value(sub, kt)});")
                    env.add(Var(other, s.ty))
                self.mark("set equals")
                c = self.fresh("eq")
                out.append(f"{ind}bool {c} = {s.name}.equals({other});")
                env.add(Var(c, BOOL))
        return out

    # ------------------------------------------------------------ chains

    def int_lambda(self, env, x, bound):
        """(text of an i64 expression of x, new bound of the magnitude)."""
        caps = [v for v in env.all() if v.live and v.ty == I64 and not v.field and v.name not in env.exclude]
        r = self.rng.random()
        if r < 0.2:
            return f"{x} + {self.rng.randint(1, 9)}", bound + 9
        if r < 0.4:
            return f"{x} * {self.rng.randint(2, 5)}", bound * 5
        if r < 0.55:
            return f"{x} % {self.rng.randint(2, 9)}", 8
        if r < 0.65:
            return f"-{x}", bound
        if r < 0.75:
            return f"{x} / {self.rng.randint(2, 4)}", bound
        if r < 0.9 and caps:
            self.mark("capture")
            c = self.pick(caps)
            return f"{x} + {c.name}", bound + INTS["i64"][2] + SLACK
        return f"{x} * {x} % 1000", 1000

    def int_pred(self, env, x):
        r = self.rng.random()
        if r < 0.35:
            return f"{x} % {self.rng.randint(2, 4)} {self.pick(['==', '!='])} 0"
        if r < 0.7:
            return f"{x} {self.pick(['<', '>', '<=', '>='])} {self.rng.randint(-5, 30)}"
        caps = [v for v in env.all() if v.live and v.ty == I64 and not v.field and v.name not in env.exclude]
        if caps:
            self.mark("capture")
            return f"{x} {self.pick(['<', '>', '!='])} {self.pick(caps).name}"
        return f"{x} != {self.rng.randint(0, 3)}"

    def blk_chain(self, env, ind):
        """A chain over a vector of i64 or of strings or over Seq::range, with a terminal
        operation whose result becomes a variable."""
        self.mark("chain")
        out = []
        r = self.rng.random()
        sub = Env(env)
        if r < 0.25:
            a = self.rng.randint(-3, 5)
            b = a + self.rng.randint(0, 12)
            src = f"Seq::range({a}, {b})" if self.chance(0.7) else f"Seq::range({a}, {b}, {self.rng.randint(1, 3)})"
            elem = I64
            bound = 20
            self.mark("range")
        else:
            elem = I64 if r < 0.75 else STR
            have = self.vectors(env, elem)
            if have and self.chance(0.7):
                v = self.pick(have)
            else:
                v, out = self.new_vector(env, ind, elem)
            sub.exclude = env.exclude | {v.name}
            src = f"{v.name}.seq()"
            bound = INTS["i64"][2] + SLACK
        text = src
        x = self.fresh("x")
        sorted_ok = True
        for _ in range(self.rng.randint(0, 3)):
            s = self.rng.random()
            if elem == I64:
                if s < 0.3:
                    text += f".filter((i64 {x}) => {self.int_pred(sub, x)})"
                    self.mark("filter")
                elif s < 0.6:
                    body, bound = self.int_lambda(sub, x, bound)
                    text += f".map((i64 {x}) => {body})"
                    self.mark("map")
                elif s < 0.7:
                    text += f".take({self.rng.randint(0, 6)})"
                    self.mark("take")
                elif s < 0.78:
                    text += f".skip({self.rng.randint(0, 3)})"
                    self.mark("skip")
                elif s < 0.84:
                    text += self.pick([".sorted()", ".sortedDescending()", ".reversed()", ".distinct()"])
                    self.mark("sorted")
                elif s < 0.9:
                    text += f".takeWhile((i64 {x}) => {self.int_pred(sub, x)})"
                    self.mark("takeWhile")
                else:
                    text += f".map((i64 {x}) => {x}.toString())"
                    elem = STR
                    self.mark("map")
            else:
                if s < 0.3:
                    text += f".filter((string {x}) => {x}.length {self.pick(['>', '<', '!='])} {self.rng.randint(0, 3)})"
                    self.mark("filter")
                elif s < 0.5:
                    text += f".map((string {x}) => {x} + {self.str_lit()})"
                    self.mark("map")
                elif s < 0.7:
                    text += f".map((string {x}) => {x}.length)"
                    elem = I64
                    bound = 10 ** 7
                    self.mark("map")
                elif s < 0.85:
                    text += self.pick([".sorted()", ".reversed()", ".distinct()", ".sortedDescending()"])
                    self.mark("sorted")
                else:
                    text += f".take({self.rng.randint(0, 4)})"
                    self.mark("take")
        name = self.fresh("c")
        t = self.rng.random()
        y = self.fresh("y")
        if elem == I64:
            if t < 0.2:
                self.mark("sum")
                out.append(f"{ind}i64 {name} = {text}.sum() % 1000001;")
                env.add(Var(name, I64))
            elif t < 0.32:
                out.append(f"{ind}i64 {name} = {text}.count();")
                env.add(Var(name, I64))
            elif t < 0.44:
                op = self.pick(["any", "all", "none"])
                self.mark(op)
                out.append(f"{ind}bool {name} = {text}.{op}((i64 {y}) => {self.int_pred(sub, y)});")
                env.add(Var(name, BOOL))
            elif t < 0.58:
                op = self.pick(["min", "max", "first", "last"])
                self.mark(op)
                out.append(f"{ind}i64 {name} = ({text}.{op}() ?? {self.rng.randint(-9, 9)}) % 1000001;")
                env.add(Var(name, I64))
            elif t < 0.66:
                self.mark("find")
                out.append(f"{ind}i64? {name} = {text}.find((i64 {y}) => {self.int_pred(sub, y)});")
                o = env.add(Var(name, opt(I64)))
            elif t < 0.76:
                self.mark("fold")
                acc = self.fresh("a")
                out.append(f"{ind}i64 {name} = {text}.fold({self.rng.randint(0, 9)}, (i64 {acc}, i64 {y}) => ({acc} * 7 + {y}) % 10007);")
                env.add(Var(name, I64))
            elif t < 0.86:
                self.mark("toVector")
                if bound > INTS["i64"][2]:
                    text += f".map((i64 {y}) => {y} % 1000001)"
                out.append(f"{ind}i64[] {name} = {text}.toVector();")
                env.add(Var(name, vec(I64)))
            elif t < 0.93:
                self.mark("enumerate")
                i = self.fresh("i")
                out.append(f"{ind}i64 {name} = 0;")
                out.append(f"{ind}for ((i64 {i}, i64 {y}) : {text}.enumerate()) {{")
                out.append(f"{ind}    {name} = ({name} + {i} * {y}) % 1000003;")
                out.append(f"{ind}}}")
                env.add(Var(name, I64))
            else:
                self.mark("for chain")
                out.append(f"{ind}i64 {name} = 0;")
                out.append(f"{ind}for (i64 {y} : {text}) {{")
                out.append(f"{ind}    {name} = ({name} * 5 + {y}) % 1000003;")
                out.append(f"{ind}}}")
                env.add(Var(name, I64))
        else:
            if t < 0.45:
                self.mark("join")
                out.append(f"{ind}string {name} = {text}.join({self.pick(['\",\"', '\"\"', '\" | \"'])});")
                env.add(Var(name, STR))
            elif t < 0.6:
                out.append(f"{ind}i64 {name} = {text}.count();")
                env.add(Var(name, I64))
            elif t < 0.75:
                op = self.pick(["first", "last", "min", "max"])
                self.mark(op)
                out.append(f"{ind}string {name} = {text}.{op}() ?? \"none\";")
                env.add(Var(name, STR))
            elif t < 0.88:
                self.mark("toVector")
                out.append(f"{ind}string[] {name} = {text}.toVector();")
                env.add(Var(name, vec(STR)))
            else:
                self.need("Map")
                self.mark("countBy")
                out.append(f"{ind}Map<i64, i64> {name} = {text}.countBy((string {y}) => {y}.length);")
                env.add(Var(name, Ty("map", "Map<i64, i64>", [I64, I64])))
        return out

    # ------------------------------------------------------------ lambdas and generics

    def blk_lambda(self, env, ind):
        self.mark("lambda")
        x = self.fresh("x")
        name = self.fresh("r")
        r = self.rng.random()
        body, _ = self.int_lambda(env, x, 1000)
        arg = f"{self.idx(env, 1000)}"
        if r < 0.3:
            self.need("Gx")
            op = self.pick(["apply", "twice"])
            out = [f"{ind}i64 {name} = Gx::{op}((i64 {x}) => {body}, {arg}) % 1000001;"]
            env.add(Var(name, I64))
            return out
        if r < 0.55:
            f = self.fresh("fn")
            self.mark("lambda value")
            out = [f"{ind}Func<i64, i64> {f} = own (i64 {x}) => {body};",
                   f"{ind}i64 {name} = {f}({arg}) % 1000001;"]
            fv = env.add(Var(f, Ty("func", "Func<i64, i64>"), const=True))
            env.add(Var(name, I64))
            return out
        if r < 0.75:
            self.need("Gx")
            have = self.vectors(env, I64)
            out = []
            if have:
                v = self.pick(have)
            else:
                v, out = self.new_vector(env, ind, I64)
            sub = Env(env)
            sub.exclude = env.exclude | {v.name}
            body, _ = self.int_lambda(sub, x, 1000)
            self.mark("lambda block")
            out.append(f"{ind}string {name} = Gx::each({v.name}, (i64 {x}) => {{")
            out.append(f"{ind}    i64 t{x} = {body};")
            out.append(f"{ind}    return t{x}.toString() + \";\";")
            out.append(f"{ind}}});")
            env.add(Var(name, STR))
            return out
        self.need("Gx")
        self.mark("recursion")
        out = [f"{ind}i64 {name} = Gx::depth({self.rng.randint(0, 40)}, {arg});"]
        env.add(Var(name, I64))
        return out

    def blk_generic(self, env, ind):
        r = self.rng.random()
        t = self.pick([I64, STR, I32, BOOL, CHAR, tup([I64, STR])])
        name = self.fresh("g")
        if r < 0.3:
            self.need("Cell")
            self.mark("generic class")
            out = [f"{ind}Cell<{t.name}> {name} = new Cell<{t.name}>({self.value(env, t, 1)});"]
            for _ in range(self.rng.randint(1, 3)):
                out.append(f"{ind}{name}.set({self.value(env, t, 1)});")
            inner = Env(env)
            x = self.fresh("x")
            out.append(f"{ind}{t.name} {x} = {name}.get();")
            env.add(Var(x, t))
            p = self.fresh("p")
            out.append(f"{ind}({t.name}, {t.name}) {p} = {name}.pair();")
            n = self.fresh("n")
            out.append(f"{ind}i64 {n} = {name}.count() + {name}.all().length;")
            env.add(Var(n, I64))
            return out
        if r < 0.5:
            self.need("Gx")
            self.mark("generic method")
            a, b = self.fresh("ga"), self.fresh("gb")
            out = [f"{ind}{t.name} {a} = {self.value(env, t, 1)};", f"{ind}{t.name} {b} = {self.value(env, t, 1)};",
                   f"{ind}{t.name} {name} = Gx::pick({self.bool_expr(env, 1)}, {a}, {b});"]
            env.add(Var(name, t))
            return out
        if r < 0.7:
            self.need("Gx")
            self.mark("generic bound")
            t = self.pick([I64, STR, I32, tup([I64, STR]), CHAR])
            a, b = self.fresh("ga"), self.fresh("gb")
            out = [f"{ind}{t.name} {a} = {self.value(env, t, 1)};", f"{ind}{t.name} {b} = {self.value(env, t, 1)};"]
            if self.chance(0.5):
                out.append(f"{ind}bool {name} = Gx::same({a}, {b});")
                env.add(Var(name, BOOL))
            else:
                out.append(f"{ind}i32 {name} = Gx::order({a}, {b});")
                env.add(Var(name, I32))
            return out
        if r < 0.85:
            self.need("Gx")
            self.mark("generic method")
            t = self.pick([I64, STR, BOOL])
            a = self.fresh("ga")
            out = [f"{ind}{t.name} {a} = {self.value(env, t, 1)};",
                   f"{ind}{t.name}[] {name} = Gx::repeat({a}, {self.rng.randint(0, 4)});"]
            env.add(Var(name, vec(t)))
            return out
        self.need("Box")
        self.need("Res")
        self.mark("generic class")
        out = [f"{ind}Box<Res> {name} = new Box<Res>(new Res({self.str_lit()}, {self.rng.randint(0, 99)}));",
               f"{ind}{name}.put(new Res({self.str_lit()}, {self.rng.randint(0, 99)}));",
               f"{ind}print(\"{name} \" + {name}.item.name + \" \" + {name}.uses.toString());"]
        return out

    def blk_mixin(self, env, ind):
        self.need("Item")
        self.mark("mixin")
        a, b = self.fresh("it"), self.fresh("it")
        out = [f"{ind}Item {a} = new Item({self.rng.randrange(4)}, {self.str_lit()});",
               f"{ind}Item {b} = new Item({self.rng.randrange(4)}, {self.str_lit()});"]
        r = self.rng.random()
        name = self.fresh("m")
        if r < 0.35:
            out.append(f"{ind}string {name} = {a}.label() + {b}.tag();")
            env.add(Var(name, STR))
        elif r < 0.6:
            self.mark("equatable")
            out.append(f"{ind}bool {name} = {a} {self.pick(['==', '!='])} {b};")
            env.add(Var(name, BOOL))
        elif r < 0.8:
            self.mark("comparable")
            out.append(f"{ind}bool {name} = {a} {self.pick(['<', '<=', '>', '>='])} {b};")
            env.add(Var(name, BOOL))
        else:
            self.need("Gx")
            self.mark("generic bound")
            out.append(f"{ind}i32 {name} = Gx::order({a}, {b});")
            env.add(Var(name, I32))
        return out

    def blk_abstract(self, env, ind):
        self.need("Shape")
        self.mark("abstract")
        v = self.fresh("sh")
        out = [f"{ind}Shape[] {v} = [];"]
        for _ in range(self.rng.randint(1, 3)):
            if self.chance(0.5):
                out.append(f"{ind}{v}.push(new Rect({self.rng.randint(0, 30)}, {self.rng.randint(0, 30)}));")
            else:
                out.append(f"{ind}{v}.push(new Sq({self.rng.randint(0, 30)}));")
        t = self.fresh("t")
        s = self.fresh("s")
        out.append(f"{ind}string {t} = \"\";")
        out.append(f"{ind}for (Shape {s} : {v}) {{")
        out.append(f"{ind}    {t} += {s}.kind() + {s}.area().toString();")
        if self.chance(0.6):
            self.mark("as")
            r = self.fresh("r")
            out.append(f"{ind}    ref Rect? {r} = {s} as Rect;")
            out.append(f"{ind}    if ({r} != null) {{")
            out.append(f"{ind}        {t} += \"w\" + {r}.w.toString();")
            out.append(f"{ind}    }}")
        out.append(f"{ind}}}")
        env.add(Var(t, STR))
        return out

    # ------------------------------------------------------------ ownership and null

    def blk_owner(self, env, ind):
        """Moves, own parameters, shared, weak and borrows of an object that prints when it goes."""
        self.need("Res")
        a = self.fresh("res")
        out = [f"{ind}Res {a} = new Res({self.str_lit()}, {self.rng.randint(0, 99)});"]
        r = self.rng.random()
        if r < 0.25:
            self.mark("move")
            b = self.fresh("res")
            out.append(f"{ind}{a}.bump();")
            out.append(f"{ind}Res {b} = {a};")
            out.append(f"{ind}print(\"{b} \" + {b}.n.toString());")
            if self.go_wild():
                out.append(f"{ind}print({a}.name);")
        elif r < 0.45:
            self.mark("own argument")
            self.need("Box")
            b = self.fresh("bx")
            out.append(f"{ind}Box<Res> {b} = new Box<Res>({a});")
            out.append(f"{ind}{b}.item.bump();")
            out.append(f"{ind}print(\"{b} \" + {b}.item.n.toString());")
        elif r < 0.7:
            self.mark("shared")
            s, t, w, p = self.fresh("sh"), self.fresh("sh"), self.fresh("wk"), self.fresh("lk")
            out[0] = f"{ind}shared Res {s} = new Res({self.str_lit()}, {self.rng.randint(0, 99)});"
            out.append(f"{ind}weak Res {w} = {s};")
            out.append(f"{ind}{{")
            out.append(f"{ind}    shared Res {t} = {s};")
            out.append(f"{ind}    print(\"{t} \" + {t}.name + \" \" + same({s}, {t}).toString());")
            out.append(f"{ind}}}")
            out.append(f"{ind}shared Res? {p} = {w}.lock();")
            out.append(f"{ind}print(\"{p} \" + ({p} != null).toString());")
            self.mark("weak")
        elif r < 0.85:
            self.mark("ref")
            rr = self.fresh("rf")
            out.append(f"{ind}{{")
            if self.chance(0.5):
                out.append(f"{ind}    ref Res {rr} = {a};")
                out.append(f"{ind}    print(\"{rr} \" + {rr}.name);")
            else:
                self.mark("ref mut")
                out.append(f"{ind}    ref mut Res {rr} = mut {a};")
                out.append(f"{ind}    {rr}.bump();")
                out.append(f"{ind}    {rr}.n = {self.rng.randint(0, 9)};")
            out.append(f"{ind}}}")
            out.append(f"{ind}print(\"{a} \" + {a}.n.toString());")
        else:
            self.mark("nullable object")
            o = self.fresh("on")
            out[0] = f"{ind}Res? {o} = null;"
            out.append(f"{ind}if ({self.bool_expr(env, 1)}) {{")
            out.append(f"{ind}    {o} = new Res({self.str_lit()}, {self.rng.randint(0, 99)});")
            out.append(f"{ind}}}")
            out.append(f"{ind}print(\"{o} \" + ({o}?.name ?? \"none\") + \" \" + ({o}?.n ?? -1).toString());")
            out.append(f"{ind}if ({o} != null) {{")
            out.append(f"{ind}    {o}.bump();")
            out.append(f"{ind}    print({o}.n.toString());")
            out.append(f"{ind}}}")
        return out

    def blk_ref(self, env, ind):
        """A mutable borrow of an integer variable of the same block."""
        cands = [v for v in env.vars if v.live and v.ty.kind == "int" and BITS[v.ty.name] >= 32
                 and not v.const and not v.locked and not v.field]
        if not cands:
            return self.declare(env, ind, self.pick([I64, I32, INT_TYPES["ui32"]]))
        v = self.pick(cands)
        r = self.fresh("rf")
        self.mark("ref mut")
        return [f"{ind}{{", f"{ind}    ref mut {v.ty.name} {r} = mut {v.name};", f"{ind}    {r} = {r} + {self.rng.randint(1, 5)};",
                f"{ind}    {r}++;", f"{ind}}}"]

    def blk_nullable(self, env, ind):
        t = self.pick([I64, I64, STR, STR, I32, BOOL, CHAR])
        n = self.fresh("nv")
        self.mark("nullable")
        out = [f"{ind}{t.name}? {n} = null;"]
        v = env.add(Var(n, opt(t)))
        out.append(f"{ind}if ({self.bool_expr(env, 1)}) {{")
        out.append(f"{ind}    {n} = {self.value(env, t, 1)};")
        out.append(f"{ind}}}")
        r = self.rng.random()
        if r < 0.4:
            self.mark("narrowing")
            inner = Env(env)
            inner.exclude = env.exclude | {n}
            x = self.fresh("x")
            out.append(f"{ind}if ({n} != null) {{")
            out.append(f"{ind}    {t.name} {x} = {n};")
            out.append(f"{ind}    print(\"{n} \" + {self.show(inner, x, t)});")
            out.append(f"{ind}}} else {{")
            out.append(f"{ind}    print(\"{n} null\");")
            out.append(f"{ind}}}")
        elif r < 0.75 and t == STR:
            self.mark("?.")
            x = self.fresh("x")
            out.append(f"{ind}i64 {x} = {n}?.length ?? -1;")
            env.add(Var(x, I64))
        elif r < 0.8:
            self.mark("assert")
            x = self.fresh("x")
            inner = Env(env)
            inner.exclude = env.exclude | {n}
            out.append(f"{ind}{n} = {self.value(inner, t, 1)};")
            if self.chance(0.5):
                out.append(f"{ind}assert({n} != null, \"{n}\");")
            out.append(f"{ind}{t.name} {x} = {n};")
            env.add(Var(x, t))
            v.live = False                   # verengt: ?? und == null wären jetzt Fehler (R-6.3, R-6.18)
        return out

    def blk_tuple(self, env, ind):
        parts = [self.pick([I64, STR, I32, BOOL, CHAR, INT_TYPES["ui8"]]) for _ in range(self.rng.randint(2, 3))]
        ty = tup(parts)
        a = self.fresh("tp")
        out = [f"{ind}{ty.name} {a} = {self.value(env, ty, 1)};"]
        env.add(Var(a, ty))
        r = self.rng.random()
        if r < 0.4:
            self.mark("destructure")
            names = [self.fresh("d") for _ in parts]
            out.append(f"{ind}(" + ", ".join(f"{p.name} {n}" for p, n in zip(parts, names)) + f") = {a};")
            for p, n in zip(parts, names):
                env.add(Var(n, p))
        elif r < 0.8:
            self.mark("tuple compare")
            b = self.fresh("tp")
            out.append(f"{ind}{ty.name} {b} = {self.value(env, ty, 1)};")
            env.add(Var(b, ty))
            c = self.fresh("cmp")
            op = self.pick(["==", "!="] if BOOL in parts else ["==", "!=", "<", "<=", ">", ">="])
            out.append(f"{ind}bool {c} = {a} {op} {b};")
            env.add(Var(c, BOOL))
        else:
            self.mark("tuple nested")
            n = self.fresh("tn")
            out.append(f"{ind}({ty.name}, i64) {n} = ({a}, {self.int_value(env, I64, 1)});")
            out.append(f"{ind}print(\"{n} \" + {self.show(env, n + '.0.0', parts[0])} + \" \" + {n}.1.toString());")
        return out

    def blk_string(self, env, ind):
        self.mark("string ops")
        s = self.fresh("s")
        out = [f"{ind}string {s} = {self.str_expr(env, 2)};"]
        env.add(Var(s, STR))
        r = self.rng.random()
        x = self.fresh("x")
        if r < 0.2:
            out.append(f"{ind}bool {x} = {s}.contains({self.str_lit()}) || {s}.startsWith({self.str_lit()}) || {s}.endsWith({self.str_lit()});")
            env.add(Var(x, BOOL))
        elif r < 0.4:
            out.append(f"{ind}i64 {x} = {s}.indexOf({self.str_lit()}) ?? -1;")
            env.add(Var(x, I64))
        elif r < 0.6:
            out.append(f"{ind}string {x} = {s}.length > 1 ? {s}.substring(1, {s}.length) : {s};")
            env.add(Var(x, STR))
        elif r < 0.8:
            out.append(f"{ind}string {x} = {s}.replace({self.pick(['\"a\"', '\"b\"', '\"x\"'])}, {self.str_lit()});")
            env.add(Var(x, STR))
        else:
            out.append(f"{ind}string[] {x} = {s}.split({self.pick(['\"a\"', '\" \"', '\",\"'])});")
            env.add(Var(x, vec(STR)))
        return out

    def blk_long(self, env, ind):
        """A chain of 30 to 80 operands with one operator: work that a compiler does twice per
        operand grows to 2^30 and more and shows as a hang."""
        self.mark("long chain")
        n = self.rng.randint(30, 80)
        x = self.fresh("x")
        r = self.rng.random()
        if r < 0.45:
            one = lambda: self.to_type(self.fit(self.typed(self.int_leaf(env, "i64")), -1000, 1000), "i64").paren()
            out = [f"{ind}i64 {x} = {self.pick([' + ', ' - ', ' ^ ']).join(one() for _ in range(n))};"]
            env.add(Var(x, I64))
        elif r < 0.75:
            out = [f"{ind}string {x} = {' + '.join('(' + self.str_expr(env, 0) + ')' for _ in range(n))};"]
            env.add(Var(x, STR))
        else:
            out = [f"{ind}bool {x} = {self.pick([' && ', ' || ']).join('(' + self.bool_expr(env, 0) + ')' for _ in range(n))};"]
            env.add(Var(x, BOOL))
        return out


class Gen(Blocks):
    def __init__(self, seed, wild=None, profile="default"):
        self.rng = random.Random(seed)
        self.profile = profile
        self.nest = 0                        # constructor calls around the value being made
        self.seed = seed
        self.count = 0
        self.enums = []
        self.classes = []
        self.excs = []
        self.funcs = []                      # statische Funktionen der Klasse Fn
        self.decls = []
        self.used = collections.Counter()
        self.wild = (self.rng.random() < 0.1) if wild is None else wild
        self.wild_done = False
        self.fail_step = None
        self.budget = 20000
        self.ranks = 0
        self.prelude = []
        self.usings = set()
        self.item_ty = Ty("class", "Item", decl=None)

    # ------------------------------------------------------------ helpers

    def fresh(self, prefix):
        self.count += 1
        if f"{prefix}{self.count}" in ("f32", "f64", "i8", "i16", "i32", "i64"):
            self.count += 1
        return f"{prefix}{self.count}"

    def chance(self, p):
        return self.rng.random() < p

    def pick(self, items):
        return self.rng.choice(items)

    def mark(self, feature):
        self.used[feature] += 1

    def go_wild(self):
        """True once per wild program: ignore the bookkeeping here."""
        if self.wild and not self.wild_done and self.chance(0.05):
            self.wild_done = True
            self.mark("wild")
            return True
        return False

    def int_type(self):
        return INT_TYPES[self.pick(["i8", "i16", "i32", "i32", "i64", "i64", "i64", "ui8", "ui16", "ui32", "ui64"])]

    def value_type(self, depth=1):
        """A copyable type for a variable, field or parameter."""
        r = self.rng.random()
        if r < 0.45:
            return self.int_type()
        if r < 0.6:
            return STR
        if r < 0.7:
            return BOOL
        if r < 0.78:
            return F64
        if r < 0.82:
            return CHAR
        plain = [e for e in self.enums if not e.data]
        if r < 0.88 and plain:
            return self.pick(plain).ty
        if r < 0.96 and depth > 0:
            return tup([self.value_type(0) for _ in range(self.rng.randint(2, 3))])
        if depth > 0:
            return opt(self.pick([I64, STR, I32, BOOL]))
        return I64

    # ------------------------------------------------------------ integer expressions

    def lit(self, lo, hi, sty):
        lo, hi = max(lo, -1000), min(hi, 1000)
        v = self.rng.randint(lo, hi) if self.chance(0.8) else self.pick([lo, hi, 0, 1])
        if v < 0:
            return IntX(f"-{-v}", v, v, sty, lit=True)
        text = str(v)
        if v > 15 and self.chance(0.15):
            text = hex(v)
        return IntX(text, v, v, sty, atom=True, lit=True)

    def typed(self, e):
        """e with a type of its own: a literal gets a cast, because an expression of literals
        alone is i32 whatever stands around it."""
        if not e.lit:
            return e
        return IntX(f"cast<{e.sty}>({e.text})", e.lo, e.hi, e.sty, atom=True)

    def fit(self, e, lo, hi):
        """e with a range inside [lo, hi] (lo <= 0 < hi), by a remainder if needed."""
        if lo <= e.lo and e.hi <= hi:
            return e
        if e.lit:
            v = max(lo, min(hi, e.lo))
            return IntX(str(v) if v >= 0 else f"-{-v}", v, v, e.sty, atom=v >= 0, lit=True)
        tmax = INTS[e.sty][1]
        if e.lo >= 0 or lo < 0:
            m = hi if e.lo >= 0 else min(hi, -lo)
            m = max(1, min(m, tmax - 1, 2 ** 62))
            return IntX(f"{e.paren()} % {m + 1}", 0 if e.lo >= 0 else -m, m, e.sty)
        # Ziel ohne Vorzeichen, Ausdruck vielleicht negativ: Rest in (-k, k), dann + k
        k = max(1, min(hi // 2, tmax // 2, 10 ** 6))
        return IntX(f"{e.paren()} % {k} + {k}", 1, 2 * k - 1, e.sty)

    def to_type(self, e, name):
        """e as an expression whose static type converts to the integer type `name` and whose
        range lies in the storage range of `name`."""
        lo, hi = storage(name)
        if e.lit:
            f = self.fit(e, lo, hi)
            return IntX(f.text, f.lo, f.hi, name, atom=f.atom, lit=True)
        if widens(e.sty, name):
            return self.fit(e, lo, hi)
        slo, shi = INTS[e.sty][0], INTS[e.sty][1]
        inner = self.fit(e, max(lo, slo), min(hi, shi))
        self.mark("cast")
        return IntX(f"cast<{name}>({inner.text})", inner.lo, inner.hi, name, atom=True)

    def int_leaf(self, env, name):
        """A typed leaf whose static type converts to `name`."""
        options = []
        for v in env.all():
            if not v.live or v.name in env.exclude or (v.field and env.no_fields):
                continue
            if v.ty.kind == "int" and widens(v.ty.name, name):
                lo, hi = assumed(v.ty.name)
                options.append(lambda v=v, lo=lo, hi=hi: IntX(v.name, lo, hi, v.ty.name, atom=True))
            elif v.ty.kind == "string" and name == "i64":
                options.append(lambda v=v: IntX(f"{v.name}.length", 0, 10 ** 7, "i64", atom=True))
            elif v.ty.kind == "vec" and name == "i64":
                options.append(lambda v=v: IntX(f"{v.name}.length", 0, 10 ** 6, "i64", atom=True))
            elif v.ty.kind == "class" and not (v.field and env.no_fields):
                for fname, fty in v.ty.decl.all_fields():
                    if fty.kind == "int" and widens(fty.name, name):
                        lo, hi = assumed(fty.name)
                        options.append(lambda v=v, fname=fname, fty=fty, lo=lo, hi=hi:
                                       IntX(f"{v.name}.{fname}", lo, hi, fty.name, atom=True))
            elif v.ty.kind == "tuple":
                for k, pty in enumerate(v.ty.parts):
                    if pty.kind == "int" and widens(pty.name, name):
                        lo, hi = assumed(pty.name)
                        options.append(lambda v=v, k=k, pty=pty, lo=lo, hi=hi:
                                       IntX(f"{v.name}.{k}", lo, hi, pty.name, atom=True))
            elif v.ty.kind == "opt" and v.ty.parts[0].kind == "int" and widens(v.ty.parts[0].name, name):
                p = v.ty.parts[0]
                lo, hi = assumed(p.name)
                d = self.rng.randint(max(lo, -9), min(hi, 9))
                options.append(lambda v=v, p=p, lo=lo, hi=hi, d=d:
                               IntX(f"({v.name} ?? {d})", lo, hi, p.name, atom=True))
        if options and self.chance(0.85):
            return self.pick(options)()
        call = self.call_expr(env, INT_TYPES[name])
        if call is not None:
            lo, hi = storage(name)
            return IntX(call, lo, hi, name, atom=True)
        if options:
            return self.pick(options)()
        lo, hi = storage(name)
        v = self.lit(lo, hi, name)
        return IntX(f"cast<{name}>({v.text})", v.lo, v.hi, name, atom=True)

    def int_expr(self, env, name, depth):
        """An integer expression whose static type converts to `name`; the range is exact for
        the common types of R-4.12."""
        if depth <= 0 or self.chance(0.25):
            return self.int_leaf(env, name)
        r = self.rng.random()
        if r < 0.62:
            a = self.int_expr(env, name, depth - 1)
            if self.chance(0.35):
                b = self.lit(0, min(INTS[a.sty][1], 99), a.sty)
            else:
                b = self.int_expr(env, name, depth - 1)
            return self.int_binary(a, b)
        if r < 0.7:
            a = self.typed(self.int_expr(env, name, depth - 1))
            if signed(a.sty):
                lo, hi = INTS[a.sty][0], INTS[a.sty][1]
                a = self.fit(a, -hi, hi)
                return IntX(f"-{a.paren()}", -a.hi, -a.lo, a.sty)
            hi = INTS[a.sty][1]
            return IntX(f"~{a.paren()}", hi - a.hi, hi - a.lo, a.sty)
        if r < 0.8:
            self.mark("ternary")
            c = self.bool_expr(env, depth - 1)
            a = self.int_expr(env, name, depth - 1)
            b = self.int_expr(env, name, depth - 1)
            if a.lit and b.lit:
                a = self.typed(a)
            t = common(a.sty, b.sty)
            if t is None or not widens(t, name):
                b = self.to_type(b, a.sty)
                t = a.sty
            return IntX(f"({c} ? {a.text} : {b.text})", min(a.lo, b.lo), max(a.hi, b.hi), t, atom=True)
        if r < 0.9:
            # Umwandlung aus einem anderen Zahlentyp
            other = self.pick([n for n in INTS if n != name])
            e = self.typed(self.int_expr(env, other, depth - 1))
            lo, hi = storage(name)
            slo, shi = INTS[e.sty][0], INTS[e.sty][1]
            inner = self.fit(e, max(lo, slo), min(hi, shi))
            self.mark("cast")
            return IntX(f"cast<{name}>({inner.text})", inner.lo, inner.hi, name, atom=True)
        f = self.float_expr(env, depth - 1)
        lo, hi = storage(name)
        b = min(hi, 100000)
        self.mark("cast float")
        if lo < 0:
            return IntX(f"cast<{name}>(({f}) % {b}.0)", -b, b, name, atom=True)
        b = b // 2
        return IntX(f"cast<{name}>(({f}) % {b}.0 + {b}.0)", 0, 2 * b, name, atom=True)

    def int_binary(self, a, b):
        if a.lit:
            a = self.typed(a)
        if b.lit and not widens(b.sty, a.sty):
            b = self.typed(b)
        t = common(a.sty, b.sty)
        if t is None:
            b = self.to_type(b, a.sty)
            t = a.sty
        lo, hi = INTS[t][0], INTS[t][1]
        op = self.pick(["+", "+", "-", "-", "*", "*", "/", "%", "&", "|", "^", "<<", ">>"])
        self.mark("op " + op)
        if op in ("+", "-"):
            half = hi // 2
            a = self.fit(a, -half if lo < 0 else 0, half)
            b = self.fit(b, -half if lo < 0 else 0, half)
            if op == "-" and lo == 0 and a.lo - b.hi < 0:
                op = "+"
            if op == "+":
                return IntX(f"{a.paren()} + {b.paren()}", a.lo + b.lo, a.hi + b.hi, t)
            return IntX(f"{a.paren()} - {b.paren()}", a.lo - b.hi, a.hi - b.lo, t)
        if op == "*":
            s = math.isqrt(hi)
            a = self.fit(a, -s if lo < 0 else 0, s)
            b = self.fit(b, -s if lo < 0 else 0, s)
            ps = [a.lo * b.lo, a.lo * b.hi, a.hi * b.lo, a.hi * b.hi]
            return IntX(f"{a.paren()} * {b.paren()}", min(ps), max(ps), t)
        if op in ("/", "%"):
            # Teiler sicher ungleich 0: ein Rest in (-5, 5) oder [0, 5) plus 6
            if b.lit:
                v = b.lo if 0 < b.lo < INTS[a.sty][1] else self.rng.randint(1, 9)
                d = IntX(str(v), v, v, a.sty, atom=True, lit=True)
            else:
                bb = self.fit(b, -(INTS[b.sty][1] // 2) if INTS[b.sty][0] < 0 else 0, INTS[b.sty][1] // 2)
                d = IntX(f"({bb.paren()} % 5 + 6)", 2, 10, bb.sty, atom=True)
                t2 = common(a.sty, d.sty)
                t = t2 if t2 is not None else t
            if lo < 0:
                a = self.fit(a, -hi, hi)
            if op == "/":
                m = max(abs(a.lo), abs(a.hi))
                return IntX(f"{a.paren()} / {d.paren()}", -m if (a.lo < 0 or d.lo < 0) else 0, m if (a.hi > 0 or d.lo < 0) else 0, t)
            m = max(abs(d.lo), abs(d.hi)) - 1
            return IntX(f"{a.paren()} % {d.paren()}", -m if a.lo < 0 else 0, m, t)
        if op in ("&", "|", "^"):
            if a.lo >= 0 and b.lo >= 0:
                if op == "&":
                    return IntX(f"{a.paren()} & {b.paren()}", 0, min(a.hi, b.hi), t)
                return IntX(f"{a.paren()} {op} {b.paren()}", 0, (1 << max(a.hi, b.hi).bit_length()) - 1, t)
            k = max(abs(x).bit_length() for x in (a.lo, a.hi, b.lo, b.hi))
            return IntX(f"{a.paren()} {op} {b.paren()}", -(1 << k), (1 << k) - 1, t)
        # Schiebung: Typ des linken Operanden, Zähler ein Literal
        t = a.sty
        lo, hi = INTS[t][0], INTS[t][1]
        k = self.rng.randint(0, 4)
        if op == "<<":
            a = self.fit(a, -(hi >> k) if lo < 0 else 0, hi >> k)
            return IntX(f"{a.paren()} << {k}", a.lo << k, a.hi << k, t)
        return IntX(f"{a.paren()} >> {k}", a.lo >> k, a.hi >> k, t)

    def int_value(self, env, ty, depth=2):
        """Text of an expression that may be stored in a place of the integer type ty."""
        if self.chance(0.2):
            lo, hi = storage(ty.name)
            return self.lit(lo, hi, ty.name).text
        if self.go_wild():
            other = self.pick([n for n in INTS if n != ty.name])
            return self.int_expr(env, other, depth).text
        return self.to_type(self.int_expr(env, ty.name, depth), ty.name).text

    # ------------------------------------------------------------ other expressions

    def float_expr(self, env, depth):
        """An f64 expression with a magnitude below about 1e12."""
        vars_ = [v for v in env.all() if v.live and v.ty == F64 and v.name not in env.exclude
                 and not (v.field and env.no_fields)]
        r = self.rng.random()
        if depth <= 0 or r < 0.3:
            if vars_ and self.chance(0.7):
                return self.pick(vars_).name
            return self.pick(["0.5", "1.5", "2.0", "-3.25", "0.1", "10.0", "1.0e3", "0.0"])
        if r < 0.6:
            a = self.float_expr(env, depth - 1)
            b = self.float_expr(env, depth - 1)
            op = self.pick(["+", "-", "*"])
            self.mark("float " + op)
            if op == "*":
                return f"(({a}) % 1000.0) * (({b}) % 1000.0)"
            return f"({a}) {op} ({b})"
        if r < 0.75:
            a = self.float_expr(env, depth - 1)
            return f"({a}) / {self.pick(['2.0', '4.0', '-8.0', '3.0', '0.5'])}"
        e = self.typed(self.int_expr(env, self.pick(["i32", "i64", "i16", "ui8", "ui32"]), depth - 1))
        self.mark("cast float")
        return f"cast<f64>({e.text})"

    def float_value(self, env, depth=2):
        return f"({self.float_expr(env, depth)}) % 100000.0"

    def bool_expr(self, env, depth):
        vars_ = [v for v in env.all() if v.live and v.ty == BOOL and v.name not in env.exclude
                 and not (v.field and env.no_fields)]
        r = self.rng.random()
        if depth <= 0 or r < 0.15:
            if vars_ and self.chance(0.7):
                return self.pick(vars_).name
            return self.pick(["true", "false"])
        if r < 0.55:
            name = self.int_type().name
            a = self.int_expr(env, name, depth - 1)
            if self.chance(0.4):
                b = self.lit(0, min(INTS[a.sty][1], 50), a.sty)
            else:
                # Vergleich über den gemeinsamen Typ, auch zwischen Typen mit und ohne Vorzeichen
                other = self.pick([n for n in INTS if common(n, a.sty) is not None])
                b = self.int_expr(env, other, depth - 1)
                if common(a.sty, b.sty) is None:
                    b = self.to_type(b, a.sty)
            a = self.typed(a)
            if b.lit and not INTS[a.sty][0] <= b.lo <= INTS[a.sty][1]:
                b = self.typed(b)
            self.mark("compare")
            return f"{a.paren()} {self.pick(['<', '<=', '>', '>=', '==', '!='])} {b.paren()}"
        if r < 0.65:
            a = self.str_expr(env, depth - 1)
            b = self.str_expr(env, depth - 1)
            self.mark("compare string")
            return f"({a}) {self.pick(['==', '!=', '<', '>='])} ({b})"
        if r < 0.72:
            return f"!({self.bool_expr(env, depth - 1)})"
        if r < 0.9:
            self.mark("short circuit")
            return f"({self.bool_expr(env, depth - 1)}) {self.pick(['&&', '||'])} ({self.bool_expr(env, depth - 1)})"
        if r < 0.95:
            a = self.float_expr(env, depth - 1)
            return f"({a}) {self.pick(['<', '>=', '=='])} ({self.float_expr(env, depth - 1)})"
        opts = [v for v in env.all() if v.live and v.ty.kind == "opt" and v.name not in env.exclude
                and not (v.field and env.no_fields)]
        if opts:
            self.mark("null test")
            return f"{self.pick(opts).name} {self.pick(['==', '!='])} null"
        call = self.call_expr(env, BOOL)
        return call if call is not None else self.pick(["true", "false"])

    def str_lit(self):
        w = self.pick(WORDS)
        if self.chance(0.1):
            w += self.pick(["\\t", "\\\"", "\\\\"])
        return f'"{w}"'

    def str_expr(self, env, depth):
        vars_ = [v for v in env.all() if v.live and v.ty == STR and v.name not in env.exclude
                 and not (v.field and env.no_fields)]
        r = self.rng.random()
        if depth <= 0 or r < 0.25:
            if vars_ and self.chance(0.7):
                return self.pick(vars_).name
            return self.str_lit()
        if r < 0.45:
            return f"{self.str_expr(env, depth - 1)} + {self.str_expr(env, depth - 1)}"
        if r < 0.65:
            e = self.typed(self.int_expr(env, self.int_type().name, depth - 1))
            self.mark("toString")
            return f"{e.paren()}.toString()"
        if r < 0.8:
            return self.interp(env, depth - 1)
        if r < 0.86:
            self.mark("string method")
            return f"({self.str_expr(env, depth - 1)}).{self.pick(['toUpper', 'toLower', 'trim'])}()"
        if r < 0.9:
            return f"({self.bool_expr(env, depth - 1)}).toString()"
        if r < 0.94:
            self.mark("ternary")
            return f"({self.bool_expr(env, depth - 1)} ? {self.str_expr(env, depth - 1)} : {self.str_expr(env, depth - 1)})"
        call = self.call_expr(env, STR)
        if call is not None:
            return call
        objs = [(v, f) for v in env.all() if v.live and v.ty.kind == "class" and v.name not in env.exclude
                and not (v.field and env.no_fields) for f, fty in v.ty.decl.all_fields() if fty == STR]
        if objs:
            v, f = self.pick(objs)
            return f"{v.name}.{f}"
        return self.str_lit()

    def interp(self, env, depth):
        """An interpolation literal with placeholders of several types and format specifiers."""
        self.mark("interpolation")
        parts = []
        for _ in range(self.rng.randint(1, 3)):
            r = self.rng.random()
            if r < 0.2:
                parts.append(self.pick(["a", " ", "{{", "}}", "=", "ä"]))
            elif r < 0.65:
                e = self.typed(self.int_expr(env, self.int_type().name, depth))
                spec = self.pick(["", "", "", ":4", ":-5", ":+", ":05", ":x", ":04x"])
                if spec:
                    self.mark("format")
                parts.append("{" + e.text + spec + "}")
            elif r < 0.8:
                spec = self.pick(["", ":6", ":-3"])
                parts.append("{" + self.str_expr(env, 0) + spec + "}")
            elif r < 0.9:
                parts.append("{" + self.bool_expr(env, 0) + "}")
            else:
                spec = self.pick(["", ":.2", ":8.3", ":+.1"])
                parts.append("{" + self.float_expr(env, 0) + spec + "}")
        return '$"' + "".join(parts) + '"'

    def char_expr(self, env):
        vars_ = [v for v in env.all() if v.live and v.ty == CHAR and v.name not in env.exclude
                 and not (v.field and env.no_fields)]
        if vars_ and self.chance(0.6):
            return self.pick(vars_).name
        return "'" + self.pick(CHARS) + "'"

    def enum_value(self, env, e):
        name, fields = self.pick(e.variants)
        if not fields:
            return f"{e.name}::{name}"
        return f"{e.name}::{name}(" + ", ".join(self.value(env, t, 1) for _, t in fields) + ")"

    def new_object(self, env, cls, depth=1):
        self.mark("new")
        self.nest += 1
        try:
            args = [self.value(env, t, depth) for _, t in cls.ctor]
        finally:
            self.nest -= 1
        return f"new {cls.name}(" + ", ".join(args) + ")"

    def value(self, env, ty, depth=2):
        """Text of an expression of type ty that may be stored (integers in range)."""
        k = ty.kind
        if k == "int":
            return self.int_value(env, ty, depth)
        if k == "f64":
            return self.float_value(env, depth)
        if k == "bool":
            return self.bool_expr(env, depth)
        if k == "string":
            return self.str_expr(env, depth)
        if k == "char":
            return self.char_expr(env)
        if k == "enum":
            vars_ = [v for v in env.all() if v.live and v.ty == ty and not ty.decl.data
                     and v.name not in env.exclude and not (v.field and env.no_fields)]
            if vars_ and self.chance(0.4):
                return self.pick(vars_).name
            return self.enum_value(env, ty.decl)
        if k == "tuple":
            vars_ = [v for v in env.all() if v.live and v.ty == ty and copyable(ty)
                     and v.name not in env.exclude and not (v.field and env.no_fields)]
            if vars_ and self.chance(0.3):
                return self.pick(vars_).name
            self.mark("tuple")
            return "(" + ", ".join(self.value(env, p, max(0, depth - 1)) for p in ty.parts) + ")"
        if k == "opt":
            if self.chance(0.3):
                return "null"
            return self.value(env, ty.parts[0], depth)
        if k == "class":
            subs = [c for c in self.classes if c.is_a(ty.decl) and not c.exception]
            if self.nest >= 3 and subs:
                # three objects deep the class with the fewest objects of its own is taken: a
                # class with two owned fields whose classes hold it again gave one expression
                # of 2,600 objects and 46,000 characters (seed 7240), 5 s to check
                def owned(c):
                    return sum(1 for _, t in c.ctor if "class" in (t.kind, t.parts[0].kind if t.parts else ""))
                least = min(owned(c) for c in subs)
                subs = [c for c in subs if owned(c) == least]
            return self.new_object(env, self.pick(subs or [ty.decl]), max(0, depth - 1))
        if k == "vec":
            self.mark("vector literal")
            n = self.rng.randint(0, 4)
            return "[" + ", ".join(self.value(env, ty.parts[0], 1) for _ in range(n)) + "]"
        raise ValueError(k)

    def show(self, env, text, ty):
        """Text of a string expression that shows a value of type ty."""
        k = ty.kind
        if k in ("int", "bool", "f64", "char"):
            simple = all(part.isalnum() for part in text.replace("_", "").split("."))
            return f"{text}.toString()" if simple else f"({text}).toString()"
        if k == "string":
            return text
        if k == "enum":
            return self.enum_show(text, ty.decl)
        if k == "tuple":
            return " + \",\" + ".join(self.show(env, f"{text}.{i}", p) for i, p in enumerate(ty.parts))
        if k == "opt":
            p = ty.parts[0]
            if p.kind == "string":
                return f"({text} ?? \"null\")"
            if p.kind in ("int", "bool"):
                d = "0" if p.kind == "int" else "false"
                return f"({text} == null ? \"null\" : ({text} ?? {d}).toString())"
            return f"({text} == null ? \"null\" : \"set\")"
        if k == "vec":
            return f"{text}.length.toString()"
        if k in ("map", "set"):
            return f"{text}.length().toString()"
        if ty.name == "Item":
            return f"{text}.tag()"
        if k == "class":
            for fname, fty in ty.decl.all_fields():
                if fty.kind in ("int", "bool", "string"):
                    return self.show(env, f"{text}.{fname}", fty)
            return f"\"{ty.name}\""
        return '"?"'

    def enum_show(self, text, e):
        if e.data:
            return f"Fn::show{e.name}({text})"
        out = '"?"'
        for n, _ in reversed(e.variants):
            out = f"({text} == {e.name}::{n} ? \"{n}\" : {out})"
        return out

    # ------------------------------------------------------------ calls

    def args_for(self, env, params, depth=1):
        """Argument texts for the parameters, or None if a mut argument has no variable."""
        out = []
        used = set()
        for _, ty, mode in params:
            if mode == "mut":
                cands = [v for v in env.all() if v.live and v.ty == ty and not v.const and not v.locked
                         and not v.field and v.name not in used and v.name not in env.exclude]
                if not cands:
                    return None
                v = self.pick(cands)
                used.add(v.name)
                out.append("mut " + v.name)
                self.mark("mut argument")
            elif ty.kind == "class" and mode == "":
                cands = [v for v in env.all() if v.live and v.ty.kind == "class" and v.ty.decl.is_a(ty.decl)
                         and v.name not in used and v.name not in env.exclude and not (v.field and env.no_fields)]
                if cands and self.chance(0.7):
                    out.append(self.pick(cands).name)
                else:
                    out.append(self.value(env, ty, 0))
            else:
                sub = Env(env)
                sub.exclude = env.exclude | used
                out.append(self.value(sub, ty, depth))
        return out

    def call_expr(self, env, ret):
        """Text of a call that returns ret (a static function or a method of an object in
        scope), or None. Calls stay within the budget of steps."""
        if env.calls >= 2:
            return None
        cands = []
        for f in self.funcs:
            if f.ret == ret and f.rank < env.rank and f.cost * env.mult <= self.budget and (not f.throws or env.guarded):
                cands.append((None, f))
        for v in env.all():
            if not v.live or v.ty.kind != "class" or v.name in env.exclude or (v.field and env.no_fields):
                continue
            for m in v.ty.decl.all_methods():
                if m.static or m.ret != ret or m.cost * env.mult > self.budget or (m.throws and not env.guarded):
                    continue
                if m.rank >= env.rank:
                    continue
                if m.mut and (v.const or v.locked or (v.field and not env.mut_this)):
                    continue
                cands.append((v, m))
        if env.cls is not None and not env.static:
            for m in env.cls.all_methods():
                if m.rank >= env.rank or m.static or m.ret != ret or m.cost * env.mult > self.budget:
                    continue
                if (m.mut and not env.mut_this) or (m.throws and not env.guarded):
                    continue
                cands.append(("this", m))
        if not cands:
            return None
        v, m = self.pick(cands)
        sub = Env(env)
        sub.calls = env.calls + 1
        if v is None:
            args = self.args_for(sub, m.params)
            if args is None:
                return None
            self.budget -= m.cost * env.mult
            self.mark("static call")
            return f"Fn::{m.name}(" + ", ".join(args) + ")"
        if v == "this":
            sub.mut_this = False             # R-5.10: in den Argumenten ändert nichts this
            if m.mut:
                sub.no_fields = True         # und ein mut-Aufruf auf this bekommt keine Felder
            args = self.args_for(sub, m.params)
            if args is None:
                return None
            self.budget -= m.cost * env.mult
            self.mark("this call")
            return f"{m.name}(" + ", ".join(args) + ")"
        sub.exclude = env.exclude | {v.name}
        args = self.args_for(sub, m.params)
        if args is None:
            return None
        self.budget -= m.cost * env.mult
        self.mark("virtual call" if m.virtual else "method call")
        return f"{v.name}.{m.name}(" + ", ".join(args) + ")"

    # ------------------------------------------------------------ statements

    def block(self, env, n, ind, depth):
        out = []
        for _ in range(n):
            out += self.statement(env, ind, depth)
        return out

    def declare(self, env, ind, ty=None):
        ty = ty or self.value_type()
        name = self.fresh("v")
        text = self.value(env, ty)
        v = Var(name, ty)
        if ty.kind == "vec":
            v.min_len = text.count(",") + 1 if text != "[]" and ty.parts[0].kind != "tuple" else 0
        spelled = ty.name
        if self.chance(0.1) and ty.kind in ("int", "string", "bool") and not text.lstrip("-").isdigit() and text != "null":
            const = self.chance(0.3)
            v.const = const
            env.add(v)
            return [f"{ind}{'const ' if const else ''}{spelled} {name} = {text};"]
        env.add(v)
        return [f"{ind}{spelled} {name} = {text};"]

    def assign(self, env, ind):
        cands = [v for v in env.all() if v.live and not v.const and not v.locked and v.name not in env.exclude
                 and (not v.field or env.mut_this) and v.ty.kind in ("int", "string", "bool", "f64", "char", "enum", "tuple", "opt")
                 and not (v.ty.kind == "enum" and v.ty.decl.data and False)]
        if self.go_wild():
            # the counter of a loop stays: a program that never ends shows nothing (seed 359)
            cands = [v for v in env.all() if v.ty.kind in ("int", "string", "bool") and not v.counter]
        if not cands:
            return self.declare(env, ind)
        v = self.pick(cands)
        self.mark("assign")
        if v.ty.kind == "int" and BITS[v.ty.name] >= 32 and self.chance(0.3):
            if signed(v.ty.name) and self.chance(0.4):
                return [f"{ind}{v.name}{self.pick(['--', ' -= 2', ' -= 1'])};"]
            return [f"{ind}{v.name}{self.pick(['++', ' += 3', ' += 1'])};"]
        if v.ty.kind == "string" and self.chance(0.3):
            return [f"{ind}{v.name} += {self.str_expr(env, 1)};"] if env.mult <= 16 else [f"{ind}{v.name} = {self.str_lit()};"]
        sub = Env(env)
        if v.ty.kind == "string" and env.mult > 4:
            sub.exclude = env.exclude | {v.name}   # kein Text, der sich in einer Schleife verdoppelt
        return [f"{ind}{v.name} = {self.value(sub, v.ty)};"]

    def print_stmt(self, env, ind, tag=None):
        shown = [v for v in env.all() if v.live and v.name not in env.exclude and not (v.field and env.no_fields)
                 and v.ty.kind in ("int", "string", "bool", "f64", "char", "tuple", "opt", "vec", "enum", "class", "map", "set")]
        self.rng.shuffle(shown)
        parts = [f"\"{tag or self.fresh('p')}\""]
        for v in shown[:self.rng.randint(1, 3)]:
            parts.append(self.show(env, v.name, v.ty))
        if self.chance(0.3):
            parts.append(self.str_expr(env, 2))
        return [f"{ind}print(" + " + \" \" + ".join(parts) + ");"]

    BLOCKS = ["vector", "vector", "slice", "array", "map", "map", "set", "chain", "chain", "chain", "lambda", "generic",
              "mixin", "abstract", "owner", "owner", "ref", "nullable", "tuple", "string", "place", "place", "element", "stages",
              "long"]
    # M58: --profile alias gewichtet die Muster des Fehlerkatalogs
    ALIAS_BLOCKS = ["alias_string", "alias_string", "alias_string", "alias_target", "alias_target", "alias_target",
                    "alias_life", "alias_life", "alias_arms", "alias_arms", "place", "element", "stages", "stages",
                    "alias_temps", "alias_shared", "alias_shared", "alias_shared"]

    # M54: Zuweisungen an Orte mit Wirkung auf der rechten Seite und im Index. Jeder Schritt
    # deklariert seine Orte neu mit Werten in [0, 5]; jede Anweisung höchstens verdoppelt und
    # addiert 7, nach höchstens vier Anweisungen also höchstens 185. Mit ui8 und i16 schreibt ein
    # Schritt deshalb höchstens viermal (kein Überlauf, ui8 ohne Abziehen); breitere Typen
    # höchstens zwölfmal. In einer Schleife beginnt jeder Durchlauf von vorn.
    PLACE_TYPES = [("i64", "b64"), ("i64", "b64"), ("i32", "b32"), ("i16", "b16"), ("ui8", "bu8"), ("f64", "bf")]

    def place_expr(self, places, ty, helper, signed_ty):
        """Rechte Seite: ein Literal, ein Ort, Ort++, Ort--, ein mut-Argument oder Ort + Literal."""
        q = self.pick(places)
        r = self.rng.random()
        if ty == "f64":
            if r < 0.3:
                return f"{self.rng.randint(0, 5)}.5"
            if r < 0.55:
                self.mark("place mut arg")
                return f"Pl::{helper}(mut {q})"
            return q if r < 0.8 else f"{q} + 0.25"
        if r < 0.2:
            return str(self.rng.randint(0, 5))
        if r < 0.45:
            self.mark("place incdec right")
            return f"{q}++" if not signed_ty or self.chance(0.6) else f"{q}--"
        if r < 0.65:
            self.mark("place mut arg")
            return f"Pl::{helper}(mut {q})"
        if r < 0.8:
            return q
        return f"{q} + {self.rng.randint(1, 5)}"

    def place_steps(self, places, ty, helper, out, ind, most=4):
        signed_ty = ty in ("i64", "i32", "i16", "f64")
        for _ in range(self.rng.randint(1, most)):
            p = self.pick(places)
            r = self.rng.random()
            if r < 0.3:
                self.mark("place assign")
                out.append(f"{ind}{p} = {self.place_expr(places, ty, helper, signed_ty)};")
            elif r < 0.6:
                self.mark("place compound")
                op = "+=" if not signed_ty or ty == "f64" or self.chance(0.7) else "-="
                out.append(f"{ind}{p} {op} {self.place_expr(places, ty, helper, signed_ty)};")
            elif r < 0.75 and ty != "f64":
                self.mark("place incdec")
                out.append(f"{ind}{p}{'--' if signed_ty and self.chance(0.4) else '++'};")
            elif len(places) >= 2:
                a, b = self.rng.sample(places, 2)
                self.mark("place tuple target")
                out.append(f"{ind}({a}, {b}) = ({self.place_expr(places, ty, helper, signed_ty)}, {self.place_expr(places, ty, helper, signed_ty)});")

    def blk_place(self, env, ind):
        """Orte von vor M54: lokale Variable, Elemente von Vektor (kompakt), Array und Slice,
        Felder (auch über this in Pl.selfStep), ref mut, ein Index mit Wirkung."""
        self.need("Pl")
        ty, helper = self.pick(self.PLACE_TYPES)
        narrow = ty in ("ui8", "i16")
        lit = (lambda: f"{self.rng.randint(0, 5)}.5") if ty == "f64" else (lambda: str(self.rng.randint(0, 5)))
        x, v, w, k = self.fresh("px"), self.fresh("pv"), self.fresh("pw"), self.fresh("pk")
        out = [f"{ind}{ty} {x} = {lit()};",
               f"{ind}{ty}[] {v} = [{lit()}, {lit()}, {lit()}];",
               f"{ind}{ty}[3] {w} = [{lit()}, {lit()}, {lit()}];",
               f"{ind}i64 {k} = 0;"]
        places = [x, f"{v}[0]", f"{v}[2]", f"{w}[1]", f"{v}[{k}++ % 3]", f"{w}[{k}++ % 3]"]
        self.mark("place index effect")
        o = None
        if ty == "i64" and self.chance(0.6):
            o = self.fresh("po")
            out.append(f"{ind}Pl {o} = new Pl();")
            places += [f"{o}.f", f"{o}.tp.0"]
            self.mark("place field")
        body = []
        if self.chance(0.3):
            r = self.fresh("pr")
            out.append(f"{ind}{{")
            out.append(f"{ind}    ref mut {ty} {r} = mut {v}[1];")
            self.mark("place ref mut")
            self.place_steps(places[:1] + [r], ty, helper, body, ind + "    ", 2 if narrow else 4)
            out += body
            out.append(f"{ind}}}")
        self.place_steps(places, ty, helper, out, ind, 2 if narrow else 4)
        if o is not None and self.chance(0.7):
            self.mark("place this")
            out.append(f"{ind}{o}.selfStep({self.rng.randint(0, 5)});")
        shown = [x, f"{v}[0]", f"{v}[1]", f"{v}[2]", f"{w}[0]", f"{w}[1]", f"{w}[2]", k]
        if o is not None:
            shown += [f"{o}.f", f"{o}.g", f"{o}.tp.0", f"{o}.tp.1"]
        out.append(f"{ind}print(\"{self.fresh('pl')} \" + " + " + \" \" + ".join(f"{s}.toString()" for s in shown) + ");")
        return out

    def blk_stages(self, env, ind):
        """M54, Lücken aus M53: flatMap, concat, toSet, groupBy, toMap, sortedBy mit thenBy, minBy
        und maxBy, unpack über eine Map, und where-Schranken (Wh). Jede Form druckt ihr Ergebnis
        in einer Gestalt, die nicht von der Reihenfolge einer Map abhängt."""
        ws, ns, vv, m = self.fresh("sw"), self.fresh("sn"), self.fresh("sv"), self.fresh("sm")
        words = [self.str_lit() for _ in range(self.rng.randint(0, 5))]
        nums = [str(self.rng.randint(-9, 9)) for _ in range(self.rng.randint(0, 5))]
        out = [f"{ind}string[] {ws} = [{', '.join(words)}];",
               f"{ind}i64[] {ns} = [{', '.join(nums)}];"]
        x, y = self.fresh("x"), self.fresh("y")
        tag = self.fresh("st")
        r = self.rng.random()
        if r < 0.1:
            self.mark("flatMap")
            inner = [f"[{', '.join(str(self.rng.randint(-5, 5)) for _ in range(self.rng.randint(0, 3)))}]" for _ in range(self.rng.randint(0, 3))]
            out.append(f"{ind}i64[][] {vv} = [{', '.join(inner)}];" if inner else f"{ind}i64[][] {vv} = [];")
            if self.chance(0.5):
                out.append(f"{ind}print(\"{tag} \" + {vv}.seq().flatMap((i64[] {x}) => {x}).map((i64 {y}) => {y}.toString()).join(\",\"));")
            else:
                out.append(f"{ind}print(\"{tag} \" + {vv}.seq().flatMap((i64[] {x}) => {x}.seq().filter((i64 {y}) => {y} % 2 == 0)).sum().toString());")
        elif r < 0.2:
            self.mark("concat")
            if self.chance(0.5):
                out.append(f"{ind}print(\"{tag} \" + {ns}.seq().concat({ns}).map((i64 {x}) => {x}.toString()).join(\",\"));")
            else:
                out.append(f"{ind}print(\"{tag} \" + {ws}.seq().concat({ws}.seq().filter((string {x}) => {x}.length > 1)).count().toString());")
        elif r < 0.3:
            self.need("Set")
            self.mark("toSet")
            s = self.fresh("ss")
            out.append(f"{ind}Set<i64> {s} = {ns}.seq().toSet();")
            out.append(f"{ind}print(\"{tag} \" + {s}.length().toString() + \" \" + {s}.contains({self.rng.randint(-9, 9)}).toString());")
        elif r < 0.42:
            self.need("Map")
            self.mark("groupBy")
            g = self.fresh("sg")
            out.append(f"{ind}Map<i64, string[]> {g} = {ws}.seq().groupBy((string {x}) => {x}.length);")
            out.append(f"{ind}string {y} = \"\";")
            out.append(f"{ind}for (i64 k : {g}.keys().seq().sorted()) {{")
            out.append(f"{ind}    {y} += k.toString() + \":\" + {g}.at(k).seq().join(\"/\") + \";\";")
            out.append(f"{ind}}}")
            out.append(f"{ind}print(\"{tag} \" + {y});")
        elif r < 0.54:
            self.need("Map")
            self.mark("toMap")
            self.mark("unpack")
            out.append(f"{ind}Map<string, i64> {m} = {ws}.seq().distinct().toMap((string {x}) => {x}, (string {x}) => {x}.length);")
            out.append(f"{ind}print(\"{tag} \" + {m}.length().toString() + \" \" + {m}.seq().unpack().filter((string {x}, i64 {y}) => {y} > 1).count().toString());")
        elif r < 0.68:
            self.mark("sortedBy thenBy")
            first = self.pick(["sortedBy", "sortedByDescending"])
            then = self.pick(["thenBy", "thenByDescending"])
            out.append(f"{ind}print(\"{tag} \" + {ws}.seq().{first}((string {x}) => {x}.length).{then}((string {x}) => {x}).join(\",\"));")
        elif r < 0.8:
            self.mark("minBy")
            op = self.pick(["minBy", "maxBy"])
            out.append(f"{ind}print(\"{tag} \" + ({ws}.seq().{op}((string {x}) => {x}.length) ?? \"-\") + \" \" + ({ns}.seq().{op}((i64 {x}) => {x} * {x}) ?? 0).toString());")
        else:
            self.need("Wh")
            self.mark("where")
            w = self.fresh("wh")
            out.append(f"{ind}Wh<i64, string> {w} = new Wh<i64, string>();")
            for i in range(self.rng.randint(0, 4)):
                out.append(f"{ind}{w}.put({self.rng.randint(-5, 5)}, {self.str_lit()});")
            k = self.rng.randint(-5, 5)
            out.append(f"{ind}print(\"{tag} \" + {w}.keyCopies().length.toString() + \" \" + {w}.indexOf({k}).toString() + \" \" + ({w}.find({k}) ?? \"-\") + \" \" + {w}.least().toString());")
        return out

    def blk_element(self, env, ind):
        """M54: Tupelelemente als Orte: in einer Variable, einem Vektor (mit Gestalt), einem Feld,
        geschachtelt und über ref mut; die Zerlegung mit mut; kopieren, schreiben, vergleichen."""
        self.need("Pl")
        ty, helper = self.pick(self.PLACE_TYPES)
        narrow = ty in ("ui8", "i16")
        lit = (lambda: f"{self.rng.randint(0, 5)}.5") if ty == "f64" else (lambda: str(self.rng.randint(0, 5)))
        t, vt, n, k = self.fresh("et"), self.fresh("ev"), self.fresh("en"), self.fresh("ek")
        out = [f"{ind}({ty}, {ty}) {t} = ({lit()}, {lit()});",
               f"{ind}({ty}, string)[] {vt} = [({lit()}, \"a\"), ({lit()}, \"b\")];",
               f"{ind}(({ty}, {ty}), i64) {n} = (({lit()}, {lit()}), 1);",
               f"{ind}i64 {k} = 0;"]
        places = [f"{t}.0", f"{t}.1", f"{vt}[0].0", f"{vt}[{k}++ % 2].0", f"{n}.0.1"]
        self.mark("element place")
        r = self.rng.random()
        if r < 0.25:
            c = self.fresh("ec")
            self.mark("tuple copy write")
            out.append(f"{ind}({ty}, {ty}) {c} = {t};")
            out.append(f"{ind}{c}.0 = {lit()};")
            places.append(f"{c}.1")
        elif r < 0.45:
            rr = self.fresh("er")
            self.mark("element ref mut")
            out.append(f"{ind}{{")
            out.append(f"{ind}    ref mut {ty} {rr} = mut {t}.1;")
            body = []
            self.place_steps([rr, f"{vt}[1].0"], ty, helper, body, ind + "    ", 2 if narrow else 4)
            out += body
            out.append(f"{ind}}}")
        elif r < 0.65:
            a, b = self.fresh("ea"), self.fresh("eb")
            self.mark("for parts mut")
            out.append(f"{ind}for ((mut {ty} {a}, string {b}) : mut {vt}) {{")
            body = []
            self.place_steps([a, f"{t}.0"], ty, helper, body, ind + "    ", 1 if narrow else 4)
            out += body
            if self.chance(0.4):
                out.append(f"{ind}    if ({b} == \"a\") {{")
                out.append(f"{ind}        continue;")
                out.append(f"{ind}    }}")
            out.append(f"{ind}}}")
        self.place_steps(places, ty, helper, out, ind, 2 if narrow else 4)
        shown = [f"{t}.0", f"{t}.1", f"{vt}[0].0", f"{vt}[1].0", f"{n}.0.0", f"{n}.0.1", k]
        out.append(f"{ind}print(\"{self.fresh('el')} \" + " + " + \" \" + ".join(f"{s}.toString()" for s in shown) + ");")
        return out

    # ------------------------------------------------------------ M58: Muster des Fehlerkatalogs

    def need_alias(self):
        for name in ("Map", "Al", "Dt", "Au"):
            self.need(name)

    def alias_src(self, k, c, i, shared=True):
        """Ein String aus einem Feld, Element, Map-Wert, Tupelelement, ?? oder ?: von k."""
        forms = [f"{k}.ss[0]", f"{k}.s", f"({k}.o ?? \"z\")", f"{k}.t.1"]
        if shared:
            forms += [f"({k}.m.get(1) ?? \"-\")", f"({c} ? {k}.s : \"z\")", f"{k}.ss[{i}++ % 2]"]
        return self.pick(forms)

    def blk_alias_string(self, env, ind):
        """Strings aus Feldern, Elementen und Maps vor einem Aufruf, der ihren Platz ändert (über
        einen zweiten shared-Verweis oder ein mut-Argument), string-Parameter mit solchen Quellen,
        und Lambdas, die eine Variable erfassen, die zugleich Argument desselben Aufrufs ist. Steht
        das Lambda vor dem Argument, ändert es den Platz über den zweiten Verweis: Was es selbst
        erfasst, darf kein späteres Argument benutzen (R-10.7)."""
        self.need_alias()
        k, j, b, s, i, c, tag = (self.fresh("ak"), self.fresh("aj"), self.fresh("ab"), self.fresh("as"),
                                 self.fresh("ai"), self.fresh("ac"), self.fresh("at"))
        g, x, y = self.fresh("ag"), self.fresh("ax"), self.fresh("ay")
        out = [f"{ind}Func<string, string, string> {g} = own (string {x}, string {y}) => {x} + {y};",
               f"{ind}shared Al {k} = new Al();",
               f"{ind}shared Al {j} = {k};",
               f"{ind}Al {b} = new Al();",
               f"{ind}string {s} = \"a\" + \"b\";",
               f"{ind}i64 {i} = 0;",
               f"{ind}bool {c} = {i} == 0;"]
        for _ in range(self.rng.randint(1, 4)):
            r = self.rng.random()
            src = self.alias_src(k, c, i)
            if r < 0.15:
                self.mark("alias string operand")
                e = f"{src} + Au::f({self.alias_src(k, c, i)}, {j})"
            elif r < 0.3:
                self.mark("alias string param")
                e = f"Au::f({self.pick([src, f'{k}.m.at(1)'])}, {j})"
            elif r < 0.45:
                bs = self.alias_src(b, c, i, False)
                if self.rng.random() < 0.3:
                    # ein Funktionswert bekommt den String, bevor ein späteres Argument seinen Platz ersetzt
                    self.mark("alias func value arg")
                    e = self.pick([f"{g}({bs}, Au::sw(mut {b}))", f"Au::fv({g}, mut {b})",
                                   f"Au::fv((string {x}, string {y}) => {y} + {x}, mut {b})"])
                else:
                    self.mark("alias string mut arg")
                    e = self.pick([f"{bs} + Au::sw(mut {b})", f"Au::join({bs}, Au::sw(mut {b}))",
                                   f"({bs} < Au::sw(mut {b})).toString()"])
            elif r < 0.55:
                self.mark("alias string compare")
                e = f"({src} == Au::f(\"x\", {j})).toString()"
            elif r < 0.62:
                self.mark("alias interpolation")
                e = f"$\"{{{b}.ss[0]}} {{Au::sw(mut {b})}}\""
            elif r < 0.75:
                self.mark("alias lambda capture")
                e = self.pick([f"Au::early(() => {{ {j}.ss[0] = \"x\" + \"y\"; }}, {k}.ss[0]) + {k}.ss[0]",
                               f"{s} + Au::late({s}, () => {{ {s} = \"p\" + \"q\"; }}) + {s}",
                               f"Au::join({s}, Au::late(\"l\", () => {{ {s} = \"r\" + \"s\"; }}))"])
            elif r < 0.85:
                self.mark("alias string method")
                e = f"{k}.ss[0].replace(\"b\", Au::f(\"!\", {j})) + {k}.ss[0]"
            else:
                self.mark("alias string target")
                out.append(f"{ind}{k}.ss[{i} % 2] = Au::f({src}, {j});")
                e = f"{k}.ss[0] + {k}.ss[1]"
            out.append(f"{ind}print(\"{tag} \" + {e});")
        out.append(f"{ind}print(\"{tag} \" + {k}.show() + \" | \" + {b}.show() + \" | \" + {s} + \" \" + {i}.toString());")
        return out

    def blk_alias_target(self, env, ind):
        """Ziele mit ++ und mut-Argumenten auf der rechten Seite an kompakten Elementen, rohen
        Feldern und Tupelelementen; ein Index mit Nebenwirkung vor einem Ziel anderen Typs; eine
        rechte Seite, die den Behälter des Ziels über einen zweiten Weg vergrößert oder leert."""
        self.need_alias()
        a, k, j, i, ps, o, tag = (self.fresh("ta"), self.fresh("tk"), self.fresh("tj"), self.fresh("ti"),
                                  self.fresh("tp"), self.fresh("to"), self.fresh("tt"))
        out = [f"{ind}Al {a} = new Al();",
               f"{ind}shared Al {k} = new Al();",
               f"{ind}shared Al {j} = {k};",
               f"{ind}Al[] {ps} = [new Al(), new Al()];",
               f"{ind}i64 {i} = 0;"]
        for _ in range(self.rng.randint(2, 6)):
            r = self.rng.random()
            op = self.pick(["=", "=", "+="])
            if r < 0.14:
                self.mark("alias index other type")
                v = self.pick(["1.5", f"Au::incf(mut {a}.ds[1])", f"{a}.w", f"{a}.ds[2] + 0.25"])
                out.append(f"{ind}{a}.ds[{i}++ % 3] {op} {v};")
            elif r < 0.24:
                self.mark("alias index other type")
                v = self.pick(["7", f"{a}.js[1]++", f"cast<i32>(Au::inc(mut {a}.n))", f"{a}.js[0]"])
                out.append(f"{ind}{a}.js[{i}++ % 3] {op} {v};")
            elif r < 0.32:
                self.mark("alias index other type")
                out.append(f"{ind}{ps}[{i}++ % 2].w {op} {self.pick(['2.5', f'Au::incf(mut {ps}[0].w)', f'{ps}[1].w'])};")
            elif r < 0.4:
                self.mark("alias index other type")
                out.append(f"{ind}{k}.ss[{i}++ % 2] = Au::f({k}.s, {j});")
            elif r < 0.52:
                self.mark("alias tuple cell")
                out.append(self.pick([f"{ind}{a}.tv[0].0 {op} {a}.tv[0].1++;",
                                      f"{ind}{a}.tv[{i}++ % 2].1 {op} {a}.tv[0].0;",
                                      f"{ind}{a}.tv[1].0 {op} Au::inc(mut {a}.tv[1].1);"]))
            elif r < 0.62:
                self.mark("alias call place")
                x = self.fresh("tx")
                out.append(f"{ind}i64 {x} = {self.rng.randint(0, 5)};")
                out.append(self.pick([f"{ind}{a}.pp().0 {op} {x} + 1;",
                                      f"{ind}{a}.pp().1 {op} Au::inc(mut {x});",
                                      f"{ind}{a}.pp().0++;",
                                      f"{ind}({a}.pp().0, {x}) = ({x}++, {a}.n);"]))
            elif r < 0.7:
                self.mark("alias replace call place")
                out.append(self.pick([f"{ind}{a}.n += replace(mut {a}.at(), 7);",
                                      f"{ind}{a}.w = replace(mut {a}.af(), 2.5) + 0.5;",
                                      f"{ind}{a}.n = replace(mut {a}.mi.at(1), 4) + 1;"]))
            elif r < 0.82:
                self.mark("alias container grows")
                out.append(self.pick([f"{ind}{k}.ns[{i} % 3] {op} Au::bump({j});",
                                      f"{ind}{k}.ds[1] {op} cast<f64>(Au::bump({j}));",
                                      f"{ind}{k}.ns[1] = {k}.ns[2]++;",
                                      f"{ind}{k}.ns[{i}++ % 3] += {k}.ns[0]++;"]))
            elif r < 0.88:
                self.mark("alias container cleared")
                out.append(f"{ind}{k}.ns[2] {op} Au::clr({j}).length;")
            elif r < 0.94:
                self.mark("alias raw field")
                out.append(self.pick([f"{ind}{a}.n {op} {a}.n++;", f"{ind}{a}.n = Au::inc(mut {a}.n) + {a}.n;",
                                      f"{ind}{a}.w {op} Au::incf(mut {a}.w);"]))
            else:
                self.mark("alias holder path")
                h = self.fresh("th")
                out.append(f"{ind}Ho {h} = new Ho({k});")
                out.append(self.pick([f"{ind}{h}.a.ns[0] {op} Au::bump({j});",
                                      f"{ind}{h}.a.ss[1] = Au::f({h}.a.s, {j});",
                                      f"{ind}{h}.kept[0].ns[{i}++ % 3] {op} {h}.kept[0].ns[1]++;"]))
                self.need("Ho")
        if self.rng.random() < 0.3:
            # Katalog vml-index-base-again, cgen-index-base-again (R-8.4/q): Der Index ersetzt den
            # Behälter, gelesen und geschrieben wird im neuen. Bis zum 21.12.2026 erzeugte kein
            # Muster das; die Werkzeuge fanden den Fehler nur über seltene Zufallsfolgen
            self.mark("alias index replaces container")
            out.append(self.pick([f"{ind}print(\"{tag} \" + {a}.ss[Au::swi(mut {a}, {i} % 2)]);",
                                  f"{ind}{a}.ns[Au::swi(mut {a}, 1)] {self.pick(['=', '+='])} {i} + 1;",
                                  f"{ind}{a}.n += {a}.ns[Au::swi(mut {a}, 2)];",
                                  f"{ind}{a}.ns[Au::swi(mut {a}, {i} % 3)]++;"]))
        if self.rng.random() < 0.3:
            # M65 (R-8.4): dasselbe über einen zweiten Halter, in den Grenzen eines Bereichs, im Wert
            # eines Ziels, bei replace und hinter einer Auswahl, deren andere Seite sich ändert
            self.mark("alias steps before place")
            u = self.fresh("tu")
            out.append(f"{ind}shared Al {u} = new Al();")
            for _ in range(self.rng.randint(1, 3)):
                n = self.rng.randint(0, 2)
                yes, no = self.pick([(f"{i} >= 0", f"{i} < 0"), ("true", "false")])
                out.append(self.pick([
                    f"{ind}print(\"{tag} \" + {k}.ss[Au::sws({j}, {n} % 2)]);",
                    f"{ind}{k}.ns[Au::sws({j}, {n})] {self.pick(['=', '+='])} Au::sws({j}, {i} + 4);",
                    f"{ind}{k}.ns[Au::sws({j}, {n})]++;",
                    f"{ind}{a}.n += Au::total({a}.ns[0..Au::swi(mut {a}, {n})], {i});",
                    f"{ind}{a}.n += Au::total({k}.ns[Au::sws({j}, 0)..Au::sws({j}, {n})], {k}.n);",
                    f"{ind}{a}.n += replace(mut {k}.ns[Au::sws({j}, {n})], Au::bump({j}));",
                    f"{ind}{a}.n += replace(mut {a}.ns[Au::swi(mut {a}, {n})], Au::swi(mut {a}, 5));",
                    f"{ind}{k}.ss[{n} % 2] = replace(mut {u}.ss[Au::sws({u}, 1)], Au::f(\"r\", {j}));",
                    f"{ind}{a}.n += Au::total(({yes} ? {k} : {u}).ns[0..{n}], Au::sws({u}, {n}));",
                    f"{ind}{a}.n += ({no} ? {k} : {u}).ns[Au::sws({j}, {n})];",
                    f"{ind}({yes} ? {k} : {u}).ns[{n}] {op} Au::bump({u});",
                    f"{ind}({k}.ns[Au::sws({j}, {n})], {u}.n) = ({u}.n, Au::sws({j}, 3));"]))
            out.append(f"{ind}print(\"{tag} \" + {u}.show());")
        out.append(f"{ind}print(\"{tag} \" + {a}.show() + \" | \" + {k}.show() + \" | \" + {ps}[0].w.toString() + \" \" "
                   f"+ {ps}[1].w.toString() + \" \" + {i}.toString());")
        if self.rng.random() < 0.015:
            # selten, weil das Programm hier endet: ++ und -- über einen Pfad durch ein shared-Feld,
            # während das Objekt über einen Verweis gesperrt ist (BorrowError in jeder Laufzeit)
            self.mark("alias locked write")
            h, lr = self.fresh("th"), self.fresh("tl")
            out.append(f"{ind}Ho {h} = new Ho({k});")
            out.append(f"{ind}ref i64[] {lr} = {j}.ns;")
            out.append(self.pick([f"{ind}{h}.a.n++;", f"{ind}{h}.a.ns[0]--;", f"{ind}{h}.a.p.1++;",
                                  f"{ind}--{h}.a.n;"]))
            out.append(f"{ind}print(\"{tag} \" + {lr}.length.toString());")
            self.need("Ho")
        return out

    def blk_alias_arms(self, env, ind):
        """b ? x : y und x ?? y mit Zweigen verschiedener Zahlentypen; die nächste Operation rechnet
        im gemeinsamen Typ (R-4.12), nicht in dem des gewählten Zweigs."""
        pairs = [(a, b) for a in INTS for b in INTS if a != b and common(a, b) and signed(common(a, b)) and common(a, b) != "i64"]
        a, b = self.pick(pairs)
        ct = common(a, b)
        x, y, z, c, d, tag = (self.fresh("nx"), self.fresh("ny"), self.fresh("nz"), self.fresh("nc"), self.fresh("nd"),
                              self.fresh("nt"))
        val = lambda t: str(self.rng.randint(0, 100)) if not signed(t) else str(self.rng.randint(-100, 100))
        out = [f"{ind}{a} {x} = cast<{a}>({val(a)});",
               f"{ind}{b} {y} = cast<{b}>({val(b)});",
               f"{ind}i64 {z} = {self.rng.randint(0, 9)};",
               f"{ind}bool {c} = {z} % 2 == 0;",
               f"{ind}bool {d} = {z} > 4;"]
        shown = []
        for _ in range(self.rng.randint(1, 4)):
            self.mark("alias numeric arms")
            v = self.fresh("nv")
            arm = self.pick([f"({c} ? {x} : {y})", f"({d} ? {y} : {x})"])
            r = self.rng.random()
            if r < 0.3:
                out.append(f"{ind}{ct} {v} = -{arm};")
            elif r < 0.45:
                out.append(f"{ind}{ct} {v} = ~{arm};")
            elif r < 0.6:
                out.append(f"{ind}i64 {v} = {arm} - 2 * {self.pick([f'({c} ? {y} : {x})', arm])} / 3;")
            elif r < 0.72:
                out.append(f"{ind}var {v} = {c} ? {x} : {y};")
            elif r < 0.86 and widens(b, a) and signed(a):
                n = self.fresh("nn")
                out.append(f"{ind}{a}? {n} = {c} ? {x} : null;")
                out.append(f"{ind}{ct} {v} = -({n} ?? {y});")
            elif r < 0.93:
                # der Wert nimmt den Typ seines Ziels an (R-8.9), auch hinter (a), b ? x : y und
                # x ?? y: f64 statt des Bitmusters der Ganzzahl, i64 rechnet ohne Überlauf weiter
                self.mark("alias arms widened")
                w = self.fresh("nw")
                f = self.pick([arm, f"({x})", f"({c} ? {x} : {x})"])
                k = self.rng.random()
                if k < 0.1:
                    out.append(f"{ind}f64 {v} = {f};")
                elif k < 0.25:
                    # Zuweisung an eine vorhandene Variable (nativ stand das Bitmuster im f64)
                    out.append(f"{ind}f64 {v} = 0.0;")
                    out.append(f"{ind}{v} = {f};")
                elif k < 0.35:
                    out.append(f"{ind}f64[] {w} = [0.5, 0.5];")
                    out.append(f"{ind}{w}[{z} % 2] = {f};")
                    out.append(f"{ind}f64 {v} = {w}[0] + {w}[1];")
                elif k < 0.42:
                    out.append(f"{ind}i64 {v} = 0;")
                    out.append(f"{ind}{v} = {f};")
                    out.append(f"{ind}{v} = {v} * 100000;")
                elif k < 0.5:
                    out.append(f"{ind}i64 {v} = {f};")
                    out.append(f"{ind}{v} += {v} * 1000000;")
                elif k < 0.6:
                    # als Argument rechnet der Parameter im weiteren Typ
                    out.append(f"{ind}i64 {v} = Au::wide({f});")
                elif k < 0.65:
                    out.append(f"{ind}f64 {v} = Au::half({f});")
                else:
                    # der Wert einer Enum-Variante, mit sich selbst multipliziert
                    self.need("Nw")
                    g = self.pick([f"({c} ? {x} : {x})", f"{d} ? {y} : {y}", f"(({c} ? {x} : {x}))", f"{c} ? {x} : {x}"])
                    out.append(f"{ind}i64 {v} = Nu::un(Nw::{self.pick(['W', 'F'])}({g}));")
            else:
                out.append(f"{ind}{ct} {v} = {arm} * 2 + 1;")
            shown.append(v)
        out.append(f"{ind}print(\"{tag} \" + " + " + \" \" + ".join(f"{s}.toString()" for s in shown) + ");")
        return out

    def blk_alias_life(self, env, ind):
        """Destruktoren, die shared-Zustand ändern (am Ende eines Blocks, beim Überschreiben, in
        einem Vektor, als Argument own mitten in einer Zuweisung) und base(mut x)."""
        self.need_alias()
        k, j, tag = self.fresh("lk"), self.fresh("lj"), self.fresh("lt")
        out = [f"{ind}shared Al {k} = new Al();", f"{ind}shared Al {j} = {k};"]
        ids = iter(range(1, 100))
        for _ in range(self.rng.randint(1, 4)):
            r = self.rng.random()
            if r < 0.2:
                self.mark("alias destructor scope")
                d1, d2 = self.fresh("ld"), self.fresh("ld")
                out += [f"{ind}{{", f"{ind}    Dt {d1} = new Dt({j}, {next(ids)});", f"{ind}    Dt {d2} = new Dt({j}, {next(ids)});",
                        f"{ind}    print(\"{tag} \" + {k}.s);", f"{ind}}}"]
            elif r < 0.35:
                self.mark("alias destructor vector")
                v = self.fresh("lv")
                out += [f"{ind}Dt[] {v} = [new Dt({j}, {next(ids)}), new Dt({j}, {next(ids)})];",
                        f"{ind}discard {v}.{self.pick(['remove(0)', 'pop()'])};" if self.chance(0.5) else f"{ind}{v}.push(new Dt({j}, {next(ids)}));",
                        f"{ind}{v}.clear();"]
            elif r < 0.5:
                self.mark("alias destructor overwrite")
                d = self.fresh("ld")
                out += [f"{ind}Dt {d} = new Dt({j}, {next(ids)});", f"{ind}{d} = new Dt({j}, {next(ids)});",
                        f"{ind}print(\"{tag} \" + {d}.id.toString() + \" \" + {k}.s);"]
            elif r < 0.7:
                self.mark("alias destructor in target")
                out.append(self.pick([f"{ind}{k}.ns[1] = Au::kill(new Dt({j}, {next(ids)}));",
                                      f"{ind}{k}.ns[0] += Au::kill(new Dt({j}, {next(ids)}));",
                                      f"{ind}{k}.s = {k}.s + Au::name(new Dt({j}, {next(ids)}));",
                                      f"{ind}print(\"{tag} \" + {k}.ss[0] + {k}.s + Au::name(new Dt({j}, {next(ids)})));"]))
            else:
                self.need("Ba")
                self.mark("alias base mut")
                a, v, sv = self.fresh("la"), self.fresh("lv"), self.fresh("ls")
                out.append(f"{ind}Al {a} = new Al();")
                out.append(f"{ind}i64 {v} = {self.rng.randint(0, 5)};")
                out.append(f"{ind}string {sv} = \"s\";")
                e = self.pick([f"new Bb(mut {v})", f"new Bb(mut {a}.n)", f"new Bb(mut {a}.ns[1])", f"new Bb(mut {a}.tv[0].0)",
                               f"new Bs(mut {v}, mut {sv})", f"new Bs(mut {a}.n, mut {a}.ss[0])", f"new Bs(mut {a}.p.1, mut {a}.s)"])
                b = self.fresh("lb")
                out.append(f"{ind}Ba {b} = {e};")
                out.append(f"{ind}print(\"{tag} \" + {b}.seen.toString() + \" \" + {v}.toString() + \" \" + {sv} + \" \" + {a}.show());")
        out.append(f"{ind}print(\"{tag} \" + {k}.show());")
        return out

    def blk_alias_temps(self, env, ind):
        """M60: Werte aus Aufrufen, die gleich weiter benutzt werden: lock() auf einem weak aus
        einem Aufruf und ein Funktionswert aus einem Aufruf, der gleich aufgerufen wird (f()(x))."""
        self.need("Tw")
        t, tag = self.fresh("tw"), self.fresh("tt")
        out = [f"{ind}shared Tw {t} = new Tw(\"{tag}\");"]
        for _ in range(self.rng.randint(1, 3)):
            n = self.rng.randint(0, 9)
            if self.chance(0.5):
                self.mark("alias weak lock from call")
                x = self.fresh("tx")
                out += [f"{ind}shared Tw? {x} = Tw::find({t}).lock();",
                        f"{ind}print(\"{tag} \" + ({x} != null ? {x}.name : \"null\"));"]
            else:
                self.mark("alias function value from call")
                out.append(f"{ind}print(\"{tag} \" + Tw::greet(\"h{n}\")({n}) + \" \" + Tw::add({n})({n + 1}).toString());")
        return out

    def blk_alias_shared(self, env, ind):
        """M63: geteilte Werte (R-4.53). Ein Tupel mit einem Objekt, ein Funktionswert oder ein
        Enum mit Daten unter shared mit zwei und mehr Haltern (Variable, Feld, Element, über
        allgemeinen Code), Schreibzugriffe über jeden Halter, weak über das Ende der Halter und
        die Freigabe nach dem letzten."""
        self.need("Sv")
        tag = self.fresh("sv")
        r = self.rng.random()
        out = [f"{ind}{{"]
        i2 = ind + "    "
        n = lambda: self.rng.randint(0, 9)
        if r < 0.5:
            self.mark("alias shared tuple")
            a, b = self.fresh("sa"), self.fresh("sb")
            T = "shared (Sb, i64)"
            out.append(f"{i2}{T} {a} = (new Sb({n()}, \"{tag}\"), {n()});")
            out.append(i2 + self.pick([f"{T} {b} = {a};", f"{T} {b} = Sv::keep({a});", f"var {b} = {a};"]))
            hs = [a, b]
            holder = vec = weak = None
            for _ in range(self.rng.randint(2, 6)):
                x, y = self.pick(hs), self.pick(hs)
                q = self.rng.random()
                if q < 0.22:
                    self.mark("alias shared tuple write")
                    out.append(i2 + self.pick([f"{x}.1 = {n()};", f"{x}.1 += {n()};", f"{x}.1++;", f"{x}.0.n = {n()};",
                                               f"Sv::bump(mut {x}.1);", f"({x}).1 = {y}.1 + {n()};"]))
                elif q < 0.32 and holder is None:
                    self.mark("alias shared tuple field")
                    holder = self.fresh("sh")
                    out.append(f"{i2}Sv {holder} = new Sv({x});")
                    hs += [f"{holder}.t", f"{holder}.get()"]
                elif q < 0.42 and vec is None:
                    self.mark("alias shared tuple element")
                    vec = self.fresh("sv")
                    out.append(f"{i2}{T}[] {vec} = [{x}, {y}];")
                    hs += [f"{vec}[0]", f"{vec}[1]"]
                elif q < 0.52 and weak is None:
                    self.mark("alias shared tuple weak")
                    weak = self.fresh("sw")
                    out.append(f"{i2}weak (Sb, i64) {weak} = {x};")
                elif q < 0.62:
                    self.mark("alias shared tuple scope")
                    c = self.fresh("sc")
                    out += [f"{i2}{{", f"{i2}    {T} {c} = {x};", f"{i2}    {c}.1 += {n()};",
                            f"{i2}    print(\"{tag} \" + same({c}, {y}).toString() + \" \" + {y}.1.toString());", f"{i2}}}"]
                elif q < 0.72:
                    self.mark("alias shared tuple copy")
                    c = self.fresh("sc")
                    out += [f"{i2}(Sb, i64) {c} = copy({x});", f"{i2}{c}.1 += 100;",
                            f"{i2}print(\"{tag} \" + {c}.1.toString() + \" \" + {x}.1.toString() + \" \" + {c}.0.tag);"]
                elif q < 0.8 and x in (a, b):
                    self.mark("alias shared tuple replaced")
                    out.append(f"{i2}{x} = (new Sb({n()}, \"{tag}r\"), {n()});")
                elif q < 0.88:
                    self.mark("alias shared tuple loop")
                    out += [f"{i2}for ((Sb sb0, i64 sn0) : [{x}, {y}]) {{",
                            f"{i2}    print(\"{tag} \" + sb0.n.toString() + \" \" + sn0.toString());", f"{i2}}}"]
                else:
                    self.mark("alias shared tuple compare")
                    out.append(f"{i2}print(\"{tag} \" + Sv::alike({x}, {y}).toString() + \" \" + Sv::sum({x}).toString());")
                out.append(f"{i2}print(\"{tag} \" + {a}.1.toString() + \" \" + {b}.1.toString() + \" \" + {a}.0.n.toString() + {b}.0.tag + \" \" + same({a}, {b}).toString());")
            if weak:
                out.append(f"{i2}print(\"{tag} \" + ({weak}.lock() != null).toString() + \" \" + Sv::alive({weak}).toString());")
        elif r < 0.75:
            self.mark("alias shared function value")
            f, g, k = self.fresh("sf"), self.fresh("sg"), self.fresh("sk")
            T = "shared Func<i64, i64>"
            out.append(f"{i2}Sb {k} = new Sb({n()}, \"{tag}\");")
            out.append(f"{i2}{T} {f} = own (i64 x) => x + {k}.n;")
            out.append(i2 + self.pick([f"{T} {g} = {f};", f"{T} {g} = Sv::keep({f});"]))
            hs = [f, g]
            vec = weak = None
            for _ in range(self.rng.randint(1, 4)):
                x, y = self.pick(hs), self.pick(hs)
                q = self.rng.random()
                if q < 0.3 and vec is None:
                    self.mark("alias shared function element")
                    vec = self.fresh("sv")
                    out.append(f"{i2}{T}[] {vec} = [{x}];")
                    out.append(f"{i2}{vec}.push({y});")
                    if self.chance(0.5):
                        out.append(f"{i2}{vec}.push(own (i64 x) => x * {n()});")
                    hs += [f"{vec}[0]", f"{vec}[1]"]
                elif q < 0.5 and weak is None:
                    self.mark("alias shared function weak")
                    weak = self.fresh("sw")
                    out.append(f"{i2}weak Func<i64, i64> {weak} = {x};")
                elif q < 0.7:
                    self.mark("alias shared function borrowed")
                    out.append(f"{i2}print(\"{tag} \" + Sv::twice({x}, {n()}).toString());")
                else:
                    self.mark("alias shared function field")
                    h = self.fresh("sh")
                    out += [f"{i2}Sv {h} = new Sv((new Sb({n()}, \"{tag}h\"), {n()}));", f"{i2}{h}.f = {x};",
                            f"{i2}shared Func<i64, i64>? {h}f = {h}.f;",
                            f"{i2}print(\"{tag} \" + ({h}f != null ? {h}f({n()}) : -1).toString());"]
                out.append(f"{i2}print(\"{tag} \" + {x}({n()}).toString() + \" \" + {y}({n()}).toString() + \" \" + same({x}, {y}).toString());")
            if weak:
                l = self.fresh("sl")
                out += [f"{i2}shared Func<i64, i64>? {l} = {weak}.lock();",
                        f"{i2}print(\"{tag} \" + ({l} != null ? {l}({n()}) : -1).toString());"]
        else:
            self.mark("alias shared enum")
            e, d = self.fresh("se"), self.fresh("sd")
            T = "shared Sh"
            out.append(i2 + self.pick([f"{T} {e} = Sh::Circle({n()});", f"{T} {e} = Sh::Named(new Sb({n()}, \"{tag}\"));"]))
            out.append(i2 + self.pick([f"{T} {d} = {e};", f"{T} {d} = Sv::keep({e});"]))
            hs = [e, d]
            for _ in range(self.rng.randint(1, 3)):
                x, y = self.pick(hs), self.pick(hs)
                q = self.rng.random()
                if q < 0.25:
                    self.mark("alias shared enum weak")
                    w = self.fresh("sw")
                    out += [f"{i2}weak Sh {w} = {x};", f"{i2}print(\"{tag} \" + ({w}.lock() != null).toString());"]
                elif q < 0.4:
                    self.mark("alias shared enum switch")
                    out += [f"{i2}switch ({x}) {{", f"{i2}    case Circle(r):", f"{i2}        print(\"{tag} c \" + r.toString());",
                            f"{i2}    case Named(nb):", f"{i2}        print(\"{tag} n \" + nb.tag);",
                            f"{i2}    default:", f"{i2}        print(\"{tag} d\");", f"{i2}}}"]
                elif q < 0.55:
                    # F-24 (R-8.24): Ein Zweig mit Borrow-Bindung leiht den Gegenstand; der andere
                    # Halter darf dort neu gesetzt werden, der Gegenstand selbst nur in Zweigen
                    # ohne Bindung oder mit Kopien
                    self.mark("alias case borrow")
                    o = d if x == e else e
                    out += [f"{i2}switch ({x}) {{", f"{i2}    case Circle(r):", f"{i2}        {x} = Sh::Circle(r + 1);",
                            f"{i2}        print(\"{tag} c \" + r.toString());",
                            f"{i2}    case Named(nb):", f"{i2}        {o} = Sh::Circle({n()});", f"{i2}        print(\"{tag} n \" + nb.tag);",
                            f"{i2}    default:", f"{i2}        {x} = Sh::Named(new Sb({n()}, \"{tag}\"));",
                            f"{i2}        print(\"{tag} d\");", f"{i2}}}"]
                elif q < 0.7:
                    # F-24: der Gegenstand liegt in einem geteilten Objekt mit zwei Haltern. Ein
                    # Zweig, der nur eine Kopie bindet, sperrt es nicht; nach einem Zweig mit
                    # Borrow-Bindung ist es wieder frei
                    self.mark("alias case holder")
                    ha, hb = self.fresh("ca"), self.fresh("cb")
                    out.append(i2 + self.pick([f"shared Se {ha} = new Se(Sh::Circle({n()}));",
                                               f"shared Se {ha} = new Se(Sh::Named(new Sb({n()}, \"{tag}\")));"]))
                    out += [f"{i2}shared Se {hb} = {ha};",
                            f"{i2}switch ({ha}.e) {{", f"{i2}    case Circle(r):", f"{i2}        {hb}.reset();",
                            f"{i2}        print(\"{tag} hc \" + r.toString());",
                            f"{i2}    case Named(nb):", f"{i2}        print(\"{tag} hn \" + nb.tag + \" \" + Sv::size({hb}.e).toString());",
                            f"{i2}    default:", f"{i2}        {hb}.e = Sh::Circle({n()});", f"{i2}}}",
                            f"{i2}{hb}.reset();", f"{i2}print(\"{tag} \" + Sv::size({ha}.e).toString());"]
                elif q < 0.85:
                    self.mark("alias shared enum element")
                    v = self.fresh("sv")
                    out += [f"{i2}{T}[] {v} = [{x}, {y}, Sh::Dot];",
                            f"{i2}print(\"{tag} \" + Sv::size({v}[0]).toString() + \" \" + same({v}[0], {v}[1]).toString() + \" \" + same({v}[2], {x}).toString());"]
                else:
                    self.mark("alias shared enum replaced")
                    out.append(f"{i2}{x} = Sh::Circle({n()});")
                out.append(f"{i2}print(\"{tag} \" + Sv::size({e}).toString() + \" \" + Sv::size({d}).toString() + \" \" + same({e}, {d}).toString());")
            if self.chance(0.4):
                # R-8.24/c: Eine Bindung vom Typ string ist eine Kopie und behält ihren zur Laufzeit
                # gebauten Text, wenn der Zweig den Gegenstand ersetzt; ein neuer Text gleicher Länge
                # überschreibt den freigegebenen Speicher
                self.mark("alias case text")
                a, k = self.fresh("ct"), n()
                sub = f"{a}[0]" if self.chance(0.5) else a
                make = self.pick([f'St::Word("{tag}w" + ({k}).toString())', f'St::Pair("{tag}w" + ({k}).toString(), {n()})'])
                gone = self.pick([f"{a}.clear();", f"{a}[0] = St::Nil;"]) if sub != a else f"{a} = St::Nil;"
                out.append(f"{i2}St[] {a} = [{make}];" if sub != a else f"{i2}St {a} = {make};")
                label = self.pick(["case Word(w):", "case Pair(w, q):"])
                other = "case Pair(w, q):" if label == "case Word(w):" else "case Word(w):"
                for_label = lambda l: [f"{i2}    {l}", f"{i2}        {gone}", f'{i2}        string {a}n = "{tag}z" + ({k}).toString();',
                                       f'{i2}        print({a}n + " " + w);']
                out += [f"{i2}switch ({sub}) {{", *for_label(label), *for_label(other), f"{i2}    default:", f'{i2}        print("{tag} nil");', f"{i2}}}"]
            if self.rng.random() < 0.03:
                # selten, weil das Programm hier endet: Schreiben über den zweiten Halter, während
                # ein Zweig mit Borrow-Bindung das Objekt lesend sperrt (F-24, BorrowError in jeder
                # Laufzeit)
                self.mark("alias case locked write")
                ha, hb = self.fresh("ca"), self.fresh("cb")
                out += [f"{i2}shared Se {ha} = new Se(Sh::Named(new Sb({n()}, \"{tag}\")));", f"{i2}shared Se {hb} = {ha};",
                        f"{i2}switch ({ha}.e) {{", f"{i2}    case Named(nb):", f"{i2}        {hb}.reset();",
                        f"{i2}        print(\"{tag} \" + nb.tag);",
                        f"{i2}    default:", f"{i2}        print(\"{tag} d\");", f"{i2}}}"]
        out.append(f"{i2}print(\"{tag} end\");")
        out.append(f"{ind}}}")
        return out

    def statement(self, env, ind, depth):
        if self.profile == "alias" and self.chance(0.45):
            return getattr(self, "blk_" + self.pick(self.ALIAS_BLOCKS))(env, ind)
        if self.chance(0.3):
            return getattr(self, "blk_" + self.pick(self.BLOCKS))(env, ind)
        r = self.rng.random()
        if depth <= 0:
            r = r * 0.55
        if r < 0.2:
            return self.declare(env, ind)
        if r < 0.38:
            return self.assign(env, ind)
        if r < 0.47:
            return self.print_stmt(env, ind)
        if r < 0.55:
            return self.object_stmt(env, ind)
        if r < 0.64:
            self.mark("if")
            out = [f"{ind}if ({self.bool_expr(env, 2)}) {{"]
            out += self.block(Env(env), self.rng.randint(1, 3), ind + "    ", depth - 1)
            if self.chance(0.5):
                out.append(f"{ind}}} else {{")
                out += self.block(Env(env), self.rng.randint(1, 2), ind + "    ", depth - 1)
            out.append(f"{ind}}}")
            return out
        if r < 0.72:
            return self.loop_stmt(env, ind, depth)
        if r < 0.78:
            return self.switch_stmt(env, ind, depth)
        if r < 0.86:
            return self.try_stmt(env, ind, depth)
        if r < 0.9:
            return self.throw_stmt(env, ind)
        if r < 0.95:
            return self.scope_stmt(env, ind, depth)
        return self.call_stmt(env, ind)

    def object_stmt(self, env, ind):
        """Creates an object, calls a method or writes a field."""
        objs = [v for v in env.all() if v.live and v.ty.kind == "class" and v.name not in env.exclude
                and not (v.field and env.no_fields)]
        plain = [c for c in self.classes if not c.exception]
        if (not objs or self.chance(0.4)) and plain:
            cls = self.pick(plain)
            # eine Variable vom Typ der Basis darf ein Objekt der abgeleiteten Klasse halten
            static = cls
            if cls.base is not None and self.chance(0.5):
                static = cls.base
                self.mark("upcast")
            name = self.fresh("o")
            text = self.new_object(env, cls)
            env.add(Var(name, static.ty))
            return [f"{ind}{static.name} {name} = {text};"]
        if not objs:
            return self.declare(env, ind)
        v = self.pick(objs)
        writable = not v.const and not v.locked and (not v.field or env.mut_this)
        fields = [(f, t) for f, t in v.ty.decl.all_fields() if t.kind in ("int", "string", "bool", "f64")]
        if fields and writable and self.chance(0.4):
            f, t = self.pick(fields)
            sub = Env(env)
            sub.exclude = env.exclude | {v.name}
            self.mark("field write")
            return [f"{ind}{v.name}.{f} = {self.value(sub, t)};"]
        return self.call_stmt(env, ind)

    def call_stmt(self, env, ind):
        for ret in self.rng.sample([VOID, I64, STR, BOOL, I32], 5):
            call = self.call_expr(env, ret)
            if call is not None:
                if ret == VOID:
                    return [f"{ind}{call};"]
                name = self.fresh("r")
                env.add(Var(name, ret))
                return [f"{ind}{ret.name} {name} = {call};"]
        return self.print_stmt(env, ind)

    def loop_stmt(self, env, ind, depth):
        n = self.rng.randint(1, 4)
        if env.mult * n > 64:
            return self.assign(env, ind)
        inner = Env(env)
        inner.loop += 1
        inner.mult = env.mult * n
        r = self.rng.random()
        body_ind = ind + "    "
        vecs = [v for v in env.all() if v.live and v.ty.kind == "vec" and v.name not in env.exclude
                and not (v.field and env.no_fields)]
        if r < 0.4:
            self.mark("for")
            i = self.fresh("i")
            ty = self.pick([I64, I32, INT_TYPES["ui32"], INT_TYPES["i16"]])
            c = inner.add(Var(i, ty, const=True))
            c.locked = 1
            c.counter = True
            out = [f"{ind}for ({ty.name} {i} = 0; {i} < {n}; {i}++) {{"]
            out += self.loop_body(inner, body_ind, depth, None)
            out.append(f"{ind}}}")
            return out
        if r < 0.6 and vecs:
            self.mark("for each")
            v = self.pick(vecs)
            x = self.fresh("e")
            v.locked += 1
            inner.mult = env.mult * 4
            e = inner.add(Var(x, v.ty.parts[0], const=True))
            e.locked = 1
            out = [f"{ind}for ({v.ty.parts[0].name} {x} : {v.name}) {{"]
            out += self.loop_body(inner, body_ind, depth, None)
            out.append(f"{ind}}}")
            v.locked -= 1
            return out
        w = self.fresh("w")
        c = env.add(Var(w, I32, const=True))
        c.locked = 1
        c.counter = True
        step = f"{w}++;"
        if r < 0.85:
            self.mark("while")
            out = [f"{ind}i32 {w} = 0;", f"{ind}while ({w} < {n}) {{"]
            out += self.loop_body(inner, body_ind, depth, step)
            out += [f"{body_ind}{step}", f"{ind}}}"]
            return out
        self.mark("do while")
        out = [f"{ind}i32 {w} = 0;", f"{ind}do {{"]
        out += self.loop_body(inner, body_ind, depth, step)
        out += [f"{body_ind}{step}", f"{ind}}} while ({w} < {n});"]
        return out

    def loop_body(self, env, ind, depth, step):
        out = self.block(env, self.rng.randint(1, 3), ind, depth - 1)
        if self.chance(0.3):
            word = self.pick(["break", "continue"])
            self.mark(word)
            out.append(f"{ind}if ({self.bool_expr(env, 1)}) {{")
            if word == "continue" and step:
                out.append(f"{ind}    {step}")
            out.append(f"{ind}    {word};")
            out.append(f"{ind}}}")
            out += self.block(env, 1, ind, depth - 1)
        return out

    def switch_stmt(self, env, ind, depth):
        r = self.rng.random()
        body = ind + "        "
        enums = [v for v in env.all() if v.live and v.ty.kind == "enum" and v.name not in env.exclude
                 and not (v.field and env.no_fields)]
        if r < 0.4 or (r < 0.7 and not enums):
            self.mark("switch int")
            name = self.pick(["i32", "i64", "i8", "ui16"])
            e = self.typed(self.int_expr(env, name, 2))
            e = self.fit(e, -3 if signed(e.sty) else 0, 3)
            out = [f"{ind}switch ({e.text}) {{"]
            labels = self.rng.sample(["0", "1", "2", "3", "-1", "-2"] if signed(e.sty) else ["0", "1", "2", "3"], 3)
            if self.chance(0.4):
                out.append(f"{ind}    case {labels[0]}, {labels[1]}:")
                out += self.block(Env(env), 1, body, depth - 1)
                labels = labels[2:]
            for lab in labels:
                out.append(f"{ind}    case {lab}:")
                out += self.block(Env(env), self.rng.randint(1, 2), body, depth - 1)
            out.append(f"{ind}    default:")
            out += self.block(Env(env), 1, body, depth - 1)
            out.append(f"{ind}}}")
            return out
        if r < 0.7 and enums:
            v = self.pick(enums)
            return self.switch_enum(env, ind, depth, v.name, v.ty.decl)
        self.mark("switch string")
        out = [f"{ind}switch ({self.str_expr(env, 1)}) {{"]
        for w in self.rng.sample(WORDS, 2):
            out.append(f"{ind}    case \"{w}\":")
            out += self.block(Env(env), 1, body, depth - 1)
        out.append(f"{ind}    default:")
        out += self.block(Env(env), 1, body, depth - 1)
        out.append(f"{ind}}}")
        return out

    def switch_enum(self, env, ind, depth, text, e):
        self.mark("switch enum")
        body = ind + "        "
        out = [f"{ind}switch ({text}) {{"]
        variants = list(e.variants)
        self.rng.shuffle(variants)
        keep_default = self.chance(0.7)
        if keep_default and len(variants) > 1:
            variants = variants[:-1]
        for name, fields in variants:
            inner = Env(env)
            if fields:
                binds = [self.fresh("b") for _ in fields]
                for b, (_, t) in zip(binds, fields):
                    bv = inner.add(Var(b, t, const=True))
                    bv.locked = 1
                out.append(f"{ind}    case {self.pick(['', e.name + '::'])}{name}({', '.join(binds)}):")
            else:
                out.append(f"{ind}    case {self.pick(['', e.name + '::'])}{name}:")
            out += self.block(inner, self.rng.randint(1, 2), body, depth - 1)
        out.append(f"{ind}    default:")
        out += self.block(Env(env), 1, body, depth - 1)
        out.append(f"{ind}}}")
        return out

    def try_stmt(self, env, ind, depth):
        self.mark("try")
        inner = Env(env)
        catch_all = self.chance(0.8)
        inner.guarded = env.guarded or catch_all
        out = [f"{ind}try {{"]
        out += self.block(inner, self.rng.randint(1, 3), ind + "    ", depth - 1)
        if inner.guarded and self.chance(0.6):
            out += self.throw_stmt(inner, ind + "    ")
        if self.excs and self.chance(0.5):
            exc = self.pick(self.excs)
            c = Env(env)
            x = self.fresh("x")
            c.add(Var(x, exc.ty, const=True))
            out.append(f"{ind}}} catch ({exc.name} {x}) {{")
            out.append(f"{ind}    print(\"{self.fresh('c')} \" + {x}.message + \" \" + {x}.code.toString());")
            out += self.block(c, self.rng.randint(0, 2), ind + "    ", depth - 1)
            self.mark("catch class")
        if catch_all:
            c = Env(env)
            x = self.fresh("x")
            out.append(f"{ind}}} catch (Exception {x}) {{")
            out.append(f"{ind}    print(\"{self.fresh('c')} \" + {x}.message);")
            out += self.block(c, self.rng.randint(0, 1), ind + "    ", depth - 1)
        caught = any(line.startswith(f"{ind}}} catch (") for line in out)
        if self.chance(0.5) or not caught:
            self.mark("finally")
            out.append(f"{ind}}} finally {{")
            out += self.print_stmt(Env(env), ind + "    ")
        out.append(f"{ind}}}")
        return out

    def throw_stmt(self, env, ind):
        if not env.guarded and not self.go_wild():
            return self.print_stmt(env, ind)
        self.mark("throw")
        cond = self.bool_expr(env, 2)
        if self.excs and self.chance(0.7):
            exc = self.pick(self.excs)
            text = f"new {exc.name}({self.str_expr(env, 1)}, {self.int_value(env, I64, 1)})"
        else:
            text = f"new Exception({self.str_expr(env, 1)})"
        return [f"{ind}if ({cond}) {{", f"{ind}    throw {text};", f"{ind}}}"]

    def scope_stmt(self, env, ind, depth):
        self.mark("block")
        out = [f"{ind}{{"]
        out += self.block(Env(env), self.rng.randint(1, 3), ind + "    ", depth - 1)
        out.append(f"{ind}}}")
        return out

    # ------------------------------------------------------------ declarations

    def make_enums(self):
        for _ in range(self.rng.randint(1, 2)):
            name = self.fresh("E")
            data = self.chance(0.5)
            variants = []
            for k in range(self.rng.randint(2, 4)):
                fields = []
                if data and self.chance(0.6):
                    fields = [(self.fresh("f"), self.pick([I64, I32, STR, BOOL, INT_TYPES["ui8"]]))
                              for _ in range(self.rng.randint(1, 2))]
                variants.append((f"{name}V{k}", fields))
            e = Enum(name, variants)
            self.enums.append(e)
            self.mark("enum data" if e.data else "enum")
            lines = [f"enum {name} {{"]
            for vname, fields in variants:
                if fields:
                    lines.append(f"    {vname}(" + ", ".join(f"{t.name} {f}" for f, t in fields) + "),")
                else:
                    lines.append(f"    {vname},")
            lines[-1] = lines[-1].rstrip(",") if self.chance(0.5) else lines[-1]
            lines.append("}")
            self.decls.append("\n".join(lines))

    def make_exceptions(self):
        for _ in range(self.rng.randint(0, 2)):
            name = self.fresh("Err")
            c = Class(name)
            c.exception = True
            c.fields = [("code", I64)]
            c.ctor = [("m", STR), ("code", I64)]
            self.excs.append(c)
            self.mark("exception class")
            self.decls.append(
                f"class {name} : Exception {{\npublic:\n    i64 code;\n"
                f"    constructor(string m, i64 code) : base(m) {{ this.code = code; }}\n}}")

    def make_class(self):
        plain = [c for c in self.classes if not c.exception]
        base = self.pick(plain) if plain and self.chance(0.45) else None
        c = Class(self.fresh("C"), base)
        self.mark("class derived" if base else "class")
        lines = [f"class {c.name}{' : ' + base.name if base else ''} {{", "public:"]
        own_params = []
        inits = []
        scope = Env()
        for _ in range(self.rng.randint(1, 4)):
            fname = self.fresh("f")
            r = self.rng.random()
            earlier = [k for k in plain if k is not base and not (base and base.is_a(k))]
            if r < 0.12 and earlier:
                fty = self.pick(earlier).ty
                self.mark("field object")
            else:
                fty = self.value_type()
            if fty.kind == "class" or self.chance(0.5):
                if fty.kind == "class" and self.chance(0.5):
                    lines.append(f"    {fty.name} {fname} = {self.new_object(scope, fty.decl, 0)};")
                elif fty.kind == "class":
                    lines.append(f"    {fty.name} {fname};")
                    own_params.append((fname, fty))
                    inits.append(fname)
                else:
                    lines.append(f"    {fty.name} {fname} = {self.value(scope, fty, 1)};")
            else:
                lines.append(f"    {fty.name} {fname};")
                own_params.append((fname, fty))
                inits.append(fname)
            c.fields.append((fname, fty))
        base_params = base.ctor if base else []
        c.ctor = [(self.fresh("a"), t) for _, t in base_params] + own_params
        params = ", ".join(("own " if t.kind == "class" else "") + f"{t.name} {n}" for n, t in c.ctor)
        head = f"    constructor({params})"
        if base:
            head += " : base(" + ", ".join(n for n, _ in c.ctor[:len(base_params)]) + ")"
        body = " ".join(f"this.{n} = {n};" for n in inits)
        if self.chance(0.3):
            body += f" print(\"+{c.name}\");"
        lines.append(f"{head} {{ {body} }}".replace("{  }", "{ }"))
        if self.chance(0.6):
            c.dtor = True
            self.mark("destructor")
            shown = next((f for f, t in c.fields if t.kind in ("int", "bool", "string")), None)
            tail = f" + \" \" + {self.show(scope, shown, dict(c.fields)[shown])}" if shown else ""
            lines.append(f"    destructor() {{ print(\"~{c.name}\"{tail}); }}")
        # Methoden: neue, und überschriebene der Basis
        self.classes.append(c)
        todo = []
        if base:
            for m in base.all_methods():
                if m.virtual and self.chance(0.6):
                    o = Method(m.name, m.params, m.ret, m.mut, False, "override", m.throws)
                    o.rank = m.rank
                    todo.append(o)
        for _ in range(self.rng.randint(1, 3)):
            ret = self.pick([VOID, I64, I64, I32, STR, BOOL, self.int_type()])
            params = [(self.fresh("p"), self.value_type(0), "") for _ in range(self.rng.randint(0, 2))]
            if self.chance(0.15):
                params.append((self.fresh("p"), self.pick([I64, STR, I32]), "mut"))
            virtual = "virtual" if self.chance(0.4) else ""
            n = Method(self.fresh("m"), params, ret, self.chance(0.4), False, virtual, self.chance(0.15))
            self.ranks += 1
            n.rank = self.ranks
            todo.append(n)
        for m in todo:
            lines += self.method_text(c, m)
            if m.virtual:
                m.cost = 405                 # eine Überschreibung darf den ganzen Vorrat eines Rumpfs brauchen
            if m.virtual == "override":
                self.mark("override")
            c.methods.append(m)
        lines.append("}")
        self.decls.append("\n".join(lines))

    def method_text(self, c, m):
        env = Env()
        env.cls = c
        env.static = m.static
        env.mut_this = m.mut
        env.ret = m.ret
        env.rank = m.rank
        env.guarded = m.throws
        if not m.static:
            for fname, fty in c.all_fields():
                fv = env.add(Var(fname, fty, field=True))
                fv.const = not m.mut
        inner = Env(env)
        for pname, pty, mode in m.params:
            pv = inner.add(Var(pname, pty, const=(mode != "mut")))
            if mode != "mut" and pty.kind not in ("int", "string", "bool", "f64", "char", "enum", "tuple", "opt"):
                pv.locked = 1
        before = self.budget
        self.budget = 400
        body = self.block(inner, self.rng.randint(1, 4), "        ", 2)
        if m.ret != VOID:
            if self.chance(0.3):
                body.append(f"        if ({self.bool_expr(inner, 1)}) {{")
                body.append(f"            return {self.value(inner, m.ret, 1)};")
                body.append("        }")
            body.append(f"        return {self.value(inner, m.ret, 2)};")
        m.cost = max(m.cost, 400 - self.budget + 5)
        self.budget = before
        mods = (m.virtual + " " if m.virtual else "") + ("static " if m.static else "")
        params = ", ".join((mode + " " if mode else "") + f"{t.name} {n}" for n, t, mode in m.params)
        head = f"    {mods}{m.ret.name} {m.name}({params}){' mut' if m.mut else ''} {{"
        return [head] + body + ["    }"]

    def make_funcs(self):
        lines = ["class Fn {", "public:"]
        for e in self.enums:
            if e.data:
                # zeigt eine Variante mit ihren Daten
                lines.append(f"    static string show{e.name}({e.name} v) {{")
                lines.append("        switch (v) {")
                for name, fields in e.variants:
                    if fields:
                        binds = [f"x{k}" for k in range(len(fields))]
                        shown = " + \",\" + ".join(self.show(None, b, t) for b, (_, t) in zip(binds, fields))
                        lines.append(f"            case {name}({', '.join(binds)}): return \"{name}(\" + {shown} + \")\";")
                    else:
                        lines.append(f"            case {name}: return \"{name}\";")
                lines.append("            default: return \"?\";")
                lines.append("        }")
                lines.append("    }")
        for _ in range(self.rng.randint(2, 5)):
            ret = self.pick([VOID, I64, I64, I32, STR, BOOL, self.int_type(), F64])
            params = [(self.fresh("p"), self.value_type(0), "") for _ in range(self.rng.randint(0, 3))]
            plain = [c for c in self.classes if not c.exception]
            if plain and self.chance(0.4):
                params.append((self.fresh("p"), self.pick(plain).ty, self.pick(["", "", "mut"])))
            if self.chance(0.2):
                params.append((self.fresh("p"), self.pick([I64, STR, I32, BOOL]), "mut"))
            m = Method(self.fresh("fn"), params, ret, False, True, "", self.chance(0.2))
            self.ranks += 1
            m.rank = self.ranks
            lines += self.method_text(None, m)
            self.funcs.append(m)
            self.mark("static function")
        lines.append("}")
        self.decls.append("\n".join(lines))

    def main_text(self):
        env = Env()
        lines = ["i32 main(string[] args) {"]
        steps = self.rng.randint(6, 16)
        if self.chance(0.07):
            self.fail_step = self.rng.randint(1, steps - 1)
        for k in range(steps):
            if k == self.fail_step:
                lines += self.failing(env, "    ")
            lines += self.statement(env, "    ", 3)
            if self.chance(0.6):
                lines += self.print_stmt(env, "    ", f"s{k}")
        lines += self.print_stmt(env, "    ", "end")
        if self.chance(0.12):
            lines += self.limits("    ")
        lines.append("    return 0;")
        lines.append("}")
        return "\n".join(lines)

    def failing(self, env, ind):
        """A statement that ends the program with a program error (debug mode at least)."""
        self.mark("program error")
        r = self.rng.random()
        if r < 0.35:
            name = self.pick(["i8", "i16", "i32", "ui8", "ui16"])
            hi = INTS[name][1]
            x = self.fresh("q")
            y = self.fresh("q")
            return [f"{ind}{name} {x} = {hi};", f"{ind}{name} {y} = {x} + {x};", f"{ind}print({y}.toString());"]
        if r < 0.65:
            x = self.fresh("q")
            return [f"{ind}i64[] {x} = [1, 2, 3];", f"{ind}print({x}[{self.pick(['3', '-1', '7'])}].toString());"]
        if r < 0.85:
            x = self.fresh("q")
            return [f"{ind}i64 {x} = 300;", f"{ind}print(cast<i8>({x}).toString());"]
        x = self.fresh("q")
        return [f"{ind}i32 {x} = 0;", f"{ind}print((7 / {x}).toString());"]

    def limit_value(self, name):
        lo, hi = INTS[name][:2]
        v = self.pick([lo, lo + 1, hi, hi - 1, hi // 2, hi // 2 + 1, 0, 1, 2, 3, 7, -1, -2, -7, 2 ** 31, 2 ** 32 - 1,
                       2 ** 32, 3037000500, self.rng.randint(lo, hi)])
        return v if lo <= v <= hi else self.pick([lo, hi, 1])

    def limit_step(self, ind, fits):
        """A calculation or a cast at the limits of the integer types whose result fits, or does not:
        then debug mode ends here, and release mode goes on with the value of R-4.9, R-4.10, R-4.14."""
        while True:
            x, y = self.fresh("q"), self.fresh("q")
            t = self.pick(list(INTS))
            v = self.limit_value(t)
            r = self.rng.random()
            if r < 0.4:
                u = self.pick([n for n in INTS if n != t])
                if (INTS[u][0] <= v <= INTS[u][1]) == fits:
                    return [f"{ind}{t} {x} = {v};", f"{ind}print(cast<{u}>({x}).toString());"]
            elif r < 0.5:
                # every bound is exact in f64, and so is its neighbour below 2^53
                f = self.pick([INTS[t][0], INTS[t][1] + 1, v if abs(v) < 2 ** 53 else 0])
                f += self.pick([0, 0.5, -0.5, 1, -1]) if abs(f) < 2 ** 50 else 0
                if (INTS[t][0] <= int(f) <= INTS[t][1]) == fits:
                    return [f"{ind}f64 {x} = {f'{f:.1f}'};", f"{ind}print(cast<{t}>({x}).toString());"]
            elif r < 0.6:
                step = self.pick([1, -1])
                if (INTS[t][0] <= v + step <= INTS[t][1]) == fits:
                    op = "++" if step > 0 else "--"
                    how = self.pick([f"{x}{op}", f"({op}{x})"])
                    return [f"{ind}{t} {x} = {v};", f"{ind}print({how}.toString() + \" \" + {x}.toString());"]
            else:
                u = t if self.chance(0.7) else self.pick(list(INTS))
                w = self.limit_value(u)
                c = common(t, u)
                op = self.pick(["+", "-", "*", "*", "/", "%"])
                if c is None or op in "/%" and (w == 0 or op == "%" and w == -1):
                    continue
                q = abs(v) // abs(w) * (1 if (v < 0) == (w < 0) else -1) if w else 0
                res = {"+": v + w, "-": v - w, "*": v * w, "/": q, "%": v - q * w}[op]
                if (INTS[c][0] <= res <= INTS[c][1]) != fits:
                    continue
                out = [f"{ind}{t} {x} = {v};", f"{ind}{u} {y} = {w};"]
                if c == t and self.chance(0.3):
                    return out + [f"{ind}{x} {op}= {y};", f"{ind}print({x}.toString());"]
                return out + [f"{ind}print(({x} {op} {y}).toString());"]

    def limits(self, ind):
        """The end of some programs (M67): numbers at the limits of their types."""
        self.mark("limits of the integer types")
        lines = []
        for k in range(12):
            lines += self.limit_step(ind, k < 6)
        return lines

    def program(self):
        self.make_enums()
        self.make_exceptions()
        for _ in range(self.rng.randint(1, 4)):
            self.make_class()
        self.make_funcs()
        main = self.main_text()
        head = [USINGS[u] for u in sorted(self.usings)]
        pre = [PRELUDE[name] for name in self.prelude]
        return ("\n".join(head) + "\n\n" if head else "") + "\n\n".join(self.decls + pre + [main]) + "\n"


# ---------------------------------------------------------------- declarations from the tests

SPLICE_CHAPTERS = ("ch04", "ch05", "ch06", "ch07", "ch08", "ch09", "ch10", "ch12")
SPLICE_DECL = re.compile(r"^(?:abstract\s+)?(?:class|enum|mixin)\s+([A-Za-z_]\w*)", re.M)
SPLICE_USING = re.compile(r"^using (cres\.(?:core|collections|text|fmt)\.\w+);$")
SPLICE_LONG = re.compile(r"; \w+ <=? [1-9]\d{5,}\b")
SPLICE_MAIN = "i32 main(string[] args) {"
SPLICE_EVERY = 4
SPLICE_SKIP = []
_splice_pool = None


def splice_pool():
    """The runtime tests of chapters 4 to 10 and 12 that can become part of another program: one
    file, exit code 0, no directives, no program arguments, only the packages the generator
    itself uses, no loop to 100,000 or more (the program would come close to RUN_TIMEOUT), and a
    main that ends at the first closing brace in column 0. Each entry is
    (name, usings, declarations before main, body of main, declarations behind main, names)."""
    global _splice_pool
    if _splice_pool is not None:
        return _splice_pool
    pool = []
    for chapter in sorted((ROOT / "conformance").glob("ch*")):
        if chapter.name[:4] not in SPLICE_CHAPTERS:
            continue
        for path in sorted((chapter / "runtime").glob("*.cres")):
            lines = path.read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")
            k = 0
            while k < len(lines) and lines[k].startswith("//"):
                k += 1
            head, body = "\n".join(lines[:k]), lines[k:]
            text = "\n".join(body)
            if ("Exit-Code 0" not in head or "(debug)" in head or SPLICE_MAIN not in body
                    or any(w in text for w in ("extern", "$\"", "args[", "args.length", "Console::read", "package ", "\n#"))
                    or SPLICE_LONG.search(text)):
                continue
            usings, rest, ok = [], [], True
            for line in body:
                if line.startswith("using "):
                    m = SPLICE_USING.match(line)
                    if m is None:
                        ok = False
                        break
                    usings.append(line)
                else:
                    rest.append(line)
            if not ok:
                continue
            at = rest.index(SPLICE_MAIN)
            try:
                end = rest.index("}", at)
            except ValueError:
                continue
            names = SPLICE_DECL.findall("\n".join(rest))
            pool.append((path.relative_to(ROOT / "conformance").as_posix(), usings, "\n".join(rest[:at]).strip("\n"), "\n".join(rest[at + 1:end]),
                         "\n".join(rest[end + 1:]).strip("\n"), names))
    _splice_pool = pool
    return pool


def splice(text, seed):
    """The program with the declarations of a conformance test added under new names and the
    test's main as a static method that the generated main calls last (M53, "Verschnitt"):
    forms the generator does not know itself meet generated code in one program."""
    pool = splice_pool()
    if not pool:
        return text, None
    rng = random.Random(seed * 7919 + 53)
    name, usings, before, body, behind, names = pool[rng.randrange(len(pool))]
    if any(p in name for p in SPLICE_SKIP):
        return text, None
    prefix = f"T{seed % 1000}x"
    new = {n: prefix + n for n in names}

    def renamed(part):
        return "".join(new.get(t, t) for t in red.tokens(part))

    last = text.rindex("    return 0;\n}")
    if "string[] args" not in text[text.rindex("i32 main("):last]:
        return text, None
    lines = text.split("\n")
    k = 0
    while k < len(lines) and lines[k].startswith("using "):
        k += 1
    have = set(lines[:k])
    head = sorted(have | set(usings))
    rest = "\n".join(lines[k:]).lstrip("\n")
    last = rest.rindex("    return 0;\n}")
    call = f"    print(\"spliced \" + {prefix}Main::run(args).toString());\n"
    wrapper = (f"class {prefix}Main {{\npublic:\n    static i32 run(string[] args) {{\n"
               + "\n".join("    " + line if line else line for line in renamed(body).split("\n")) + "\n    }\n}")
    parts = [p for p in (renamed(before), wrapper, renamed(behind)) if p]
    out = (("\n".join(head) + "\n\n") if head else "") + rest[:last].rstrip("\n") + "\n" + call + rest[last:].rstrip("\n")
    main_at = out.rindex("i32 main(")
    out = out[:main_at] + "\n\n".join(parts) + "\n\n" + out[main_at:] + "\n"
    return out, name


PROFILE = "default"


# M60: Profile in eigenen Modulen. generate(seed) eines Moduls liefert (Programm, Bausteine);
# das Programm ist ein Text (eine Datei main.cres) oder ein dict {relativer Pfad: Text} eines
# Projekts mit cres.yaml (Pakete, C-Quellen). WORLD_PROFILES laufen je Lauf in einem eigenen leeren
# Arbeitsverzeichnis, dessen Dateibaum am Ende zur verglichenen Ausgabe gehört.
PROFILE_MODULES = {"threads": "fuzz_threads", "world": "fuzz_world", "packages": "fuzz_packages",
                   "ffi": "fuzz_ffi", "forms": "fuzz_forms"}
PROFILES = ("default", "alias") + tuple(PROFILE_MODULES)
WORLD_PROFILES = ("world",)


def profile_module(name):
    import importlib
    return importlib.import_module(PROFILE_MODULES[name])


def generate(seed, with_splice=True, profile=None):
    """(program, building blocks used) for a seed. Every fourth seed also carries the
    declarations of a conformance test (splice); with_splice=False gives the program without.
    profile (default: PROFILE, set by --profile) is "default", "alias" or one of PROFILE_MODULES
    (then the program may be a dict of files, see above)."""
    prof = profile or PROFILE
    if prof in PROFILE_MODULES:
        return profile_module(prof).generate(seed)
    g = Gen(seed, profile=prof)
    text = g.program()
    if with_splice and seed % SPLICE_EVERY == SPLICE_EVERY - 1:
        text, name = splice(text, seed)
        if name is not None:
            g.used["spliced test"] += 1
    return text, g.used


# ---------------------------------------------------------------- running

def msvc_env():
    p = subprocess.run(f'cmd /c ""{VCVARS}" >nul && set"', capture_output=True, shell=True)
    env = {}
    for line in p.stdout.decode("cp1252", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            env[k] = v
    return env


class Runner:
    def __init__(self, exe, cresc, sanitize, native_every):
        self.exe = str(exe)
        self.cresc = str(cresc) if cresc else None
        self.variants = False
        self.world = False
        self.sanitize = sanitize
        self.native_every = native_every
        self.same = None
        self.build = []
        self.tools = fm.Tools(exe, cresc, None, False, False)
        self.env = dict(os.environ)
        self.run_timeout = RUN_TIMEOUT_LONG if PROFILE in ("ffi", "forms") else RUN_TIMEOUT
        if native_every and WIN and not os.environ.get("CRES_CC") and shutil.which("cl") is None:
            self.env.update(msvc_env())

    def run(self, args, cwd, extra=None, timeout=None):
        timeout = timeout or self.run_timeout
        env = dict(self.env)
        if extra:
            env.update(extra)
        for attempt in range(4):
            try:
                p = subprocess.run(args, cwd=cwd, env=env, input=b"", capture_output=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                return "timeout", "", ""
            if p.returncode != DLL_INIT_FAILED:
                break
            time.sleep(2 ** attempt)
        else:
            raise OSError(f"Windows could not start {args[0]} (0xc0000142)")
        return (p.returncode, p.stdout.decode("utf-8", "replace").replace("\r\n", "\n"),
                p.stderr.decode("utf-8", "replace").replace("\r\n", "\n"))

    def diagnose(self, src, work):
        """(findings, accepted, rules of the errors)."""
        b = self.run([self.exe, "diagnose", str(fm.STD), str(src)], work)
        found = []
        c = fm.crash_of(b)
        if c:
            return [fm.finding("crash" if c != "hang" else "hang", f"crescc diagnose: {c}", fm.tail(b))], False, []
        errors = [d for d in fm.diags(b[1]) if d[0] == "error"]
        # --same: derselbe Prüfer wie heute, dessen Meldungen schon mit cresc verglichen sind
        if self.cresc and not (self.same and self.same.compiler_same):
            a = self.run([self.cresc, "diagnose", str(fm.STD), str(src)], work)
            c = fm.crash_of(a)
            if c:
                return [fm.finding("crash" if c != "hang" else "hang", f"cresc diagnose: {c}", fm.tail(a))], False, []
            found = fm.compare_diagnose(a, b, True)
        return found, not errors, [d[3] for d in errors]

    def native_variants(self):
        v = [("native", {}), ("nocompact", {"CRES_GEN_NOCOMPACT": "1"}), ("nospec", {"CRES_GEN_NOSPEC": "1"})]
        if self.sanitize:
            v.append(("sanitize", {"CRES_SANITIZE": self.sanitize}))
        return v

    def changed_variants(self, src):
        """--same: the native variants (name, mode) with other C code than the build to compare with;
        without nocompact and nospec, whose two further translations would cost more than they show"""
        out = set()
        for mode in ("debug", "release"):
            if not self.same.native(src, mode == "release", self.env):
                out.add(("native", mode))
                if self.sanitize:
                    out.add(("sanitize", mode))
        turn = [v for v in self.build if v in out]
        if turn:
            # by the text of the program, so that a seed always builds the same variant
            return {turn[int(unchanged.input_digest(src)[:8], 16) % len(turn)]}
        return out

    def run_world(self, args, work, name, extra=None, timeout=None):
        """M60: ein Lauf in einem eigenen leeren Verzeichnis; der Dateibaum danach (Pfade, Größen
        und bis zu 200 Byte Inhalt je Datei) wird an die Ausgabe angehängt."""
        if not self.world:
            return self.run(args, work, extra, timeout)
        cwd = Path(work) / ("w_" + name)
        shutil.rmtree(cwd, ignore_errors=True)
        cwd.mkdir()
        r = self.run(args, cwd, extra, timeout)
        if r[0] == "timeout":
            return r
        return (r[0], r[1] + tree_text(cwd), r[2])

    def outcomes(self, src, work, native, only=None):
        """The result of every variant: {(name, mode): (exit code, output, error output)}. A program with
        the line `// runs: N` also runs with the arguments 1 to N, one part of it each; their results
        have the number as a third part of the key. Starting costs little against building, so the
        native variants run all of them, cresi where another one needs it, cresc in debug mode. The first
        run that hangs ends it: that is the finding, and each further one would wait for its limit too."""
        res = {}

        def hangs(key, r):
            res[key] = r
            return r[0] == "timeout"

        runs = extra_runs(src)
        for mode in ("debug", "release"):
            rel = ["--release"] if mode == "release" else []

            def want(name):
                return only is None or (name, mode) in only

            if want("interp"):
                if hangs(("interp", mode), self.run_world([self.exe, "run", "--interp", *rel, str(src)], work, "interp" + mode)):
                    return res
                for n in runs if native or mode == "debug" else ():
                    if hangs(("interp", mode, n), self.run_world([self.exe, "run", "--interp", *rel, str(src), "--", str(n)], work, "interp" + mode)):
                        return res
            # a second run of the same implementation shows output that depends on something
            # undetermined; it also checks the invariants of the runtime (cresi in debug mode,
            # cresc in release mode)
            if want("again") and mode == "debug":
                res[("again", mode)] = self.run_world([self.exe, "run", "--interp", "--check-invariants", str(src)], work, "again")
            if self.cresc and want("cresc"):
                inv = ["--check-invariants"] if mode == "release" else []
                if hangs(("cresc", mode), self.run_world([self.cresc, "run", *rel, *inv, str(src)], work, "cresc" + mode)):
                    return res
                for n in runs if mode == "debug" else ():
                    if hangs(("cresc", mode, n), self.run_world([self.cresc, "run", str(src), "--", str(n)], work, "cresc" + mode)):
                        return res
            if not native:
                continue
            for name, extra in self.native_variants():
                if not want(name):
                    continue
                exe = Path(work) / (f"p_{name}_{mode}" + (".exe" if WIN else ""))
                built = self.run([self.exe, "build", *rel, "-o", str(exe), str(src)], work,
                                 dict(extra, CRES_JOBS="1"), timeout=BUILD_TIMEOUT)
                if built[0] == "timeout":
                    res[(name, mode)] = ("timeout", "", "build")
                elif built[0] != 0:
                    text = (built[1] + built[2]).strip()
                    if "Cannot start the C" in text:
                        # no C or C++ compiler (the profile ffi also writes C++ sources): no finding
                        raise RuntimeError(text)
                    res[(name, mode)] = ("build failed", "", text[:3000])
                else:
                    res[(name, mode)] = self.run_world([str(exe)], work, name + mode, extra)
                    for n in runs:
                        res[(name, mode, n)] = self.run_world([str(exe), str(n)], work, name + mode, extra)
        return res


def extra_runs(src):
    """The arguments a program wants to be run with besides the run without (`// runs: N`)."""
    if not Path(src).is_file():
        return ()
    m = re.match(r"// runs: ([0-9]+)$", Path(src).read_text(encoding="utf-8").split("\n", 1)[0].rstrip("\r"))
    return range(1, int(m.group(1)) + 1) if m else ()


def differences(res):
    """Findings from the results per variant; the reference is the interpreter in the same mode."""
    out = []
    for key, r in sorted(res.items()):
        name, mode = key[0], key[1] + "".join(f", run {n}" for n in key[2:])
        ref = res.get(("interp", *key[1:]))
        if name == "interp":
            if r[0] == "timeout":
                out.append(fm.finding("hang", f"cresi ({mode})"))
            else:
                c = fm.program_crash(r)
                if c:
                    out.append(fm.finding("crash", f"cresi ({mode}): {c}", fm.tail(r, 1500)))
            continue
        who = {"again": "cresi run again", "cresc": "cresc run"}.get(name, name)
        if r[0] == "timeout":
            out.append(fm.finding("hang", f"{who} ({mode})" + (" while building" if r[2] == "build" else "")))
            continue
        if r[0] == "build failed":
            out.append(fm.finding("build", f"{who} ({mode})", r[2]))
            continue
        if name == "sanitize" and r[0] == 99:
            out.append(fm.finding("sanitizer", f"report ({mode})", fm.tail(r, 3000)))
            continue
        if name == "cresc":
            c = fm.program_crash(r)
            if c:
                out.append(fm.finding("crash", f"cresc run ({mode}): {c}", fm.tail(r, 1500)))
                continue
        if ref is None or ref[0] == "timeout":
            continue
        if (r[0], r[1]) != (ref[0], ref[1]):
            part = "exit code" if r[0] != ref[0] else "output"
            out.append(fm.finding("run", f"{who} against cresi: {part} ({mode})",
                                  f"cresi: {fm.tail(ref)}\n{who}: {fm.tail(r)}"))
        elif name in ("again", "cresc") and fm.without_warnings(r[2]) != fm.without_warnings(ref[2]):
            out.append(fm.finding("run", f"{who} against cresi: error output ({mode})",
                                  f"cresi: {fm.tail(ref)}\n{who}: {fm.tail(r)}"))
    return out


VARIANT_NAMES = ("parens", "rename", "order", "fmt")


def rewritten(runner, text, work):
    """The program in the forms of cres-grammar/tools/variants.py: {name: text or None}."""
    tools = str(HERE.parent / "cres-grammar" / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import variants as va
    forms = {"parens": va.parenthesize(text), "order": va.reorder(text)}
    renamed = va.rename_unit({"main": text})
    forms["rename"] = renamed["main"] if renamed else None
    target = Path(work) / "fmt" / "main.cres"
    target.parent.mkdir(exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="")
    code, out, err = runner.run([runner.exe, "fmt", str(target)], work)
    forms["fmt"] = target.read_text(encoding="utf-8") if code == 0 else None
    return forms


def variant_differences(runner, text, src, work):
    """A rewriting that keeps the meaning must not change what the program prints (M53, goal 8):
    grouping parentheses, other names, another order of types and members, crescc fmt. Compared
    are exit code and output of cresi; the error output may name a renamed class."""
    base = runner.run([runner.exe, "run", "--interp", str(src)], work)
    found = []
    for name, form in rewritten(runner, text, work).items():
        if form is None:
            found.append(fm.finding("variant", f"variant {name}: the program cannot be rewritten", ""))
            continue
        target = Path(work) / ("v_" + name) / "main.cres"
        target.parent.mkdir(exist_ok=True)
        target.write_text(form, encoding="utf-8", newline="")
        got = runner.run([runner.exe, "run", "--interp", str(target)], work)
        if (got[0], got[1]) != (base[0], base[1]):
            diff = "".join(difflib.unified_diff(base[1].splitlines(True), got[1].splitlines(True), "original", name, n=1))
            found.append(fm.finding("variant", f"variant {name}: cresi ends differently than with the original",
                                    f"exit code {base[0]} against {got[0]}\n{diff[:1500]}\n{fm.tail(got)}"))
    return found


def tree_text(root):
    """Der Dateibaum unter root als Text (M60, Profil world): je Eintrag Pfad, Größe und der
    Anfang des Inhalts; Verzeichnisse mit /."""
    lines = ["--- files ---"]
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            lines.append(rel + "/")
        else:
            data = p.read_bytes()
            lines.append(f"{rel} {len(data)} {data[:200]!r}")
    return "\n".join(lines) + "\n"


def write_program(program, work):
    """Legt ein Programm (Text oder dict von Dateien) in work ab und liefert den Pfad, den die
    Werkzeuge bekommen: main.cres oder das Verzeichnis des Projekts."""
    if isinstance(program, str):
        src = Path(work) / "main.cres"
        src.write_text(program, encoding="utf-8", newline="")
        return src
    src = Path(work) / "proj"
    for rel, text in program.items():
        target = src / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="")
    return src


def program_text(program):
    """Ein Programm als ein Text (für --show und zum Ablegen eines Befunds)."""
    if isinstance(program, str):
        return program
    return "".join(f"// ===== {rel}\n{text}" + ("" if text.endswith("\n") else "\n") for rel, text in sorted(program.items()))


def examine(runner, text, native):
    """(findings, accepted, rules) for a program (text or dict of files)."""
    work = tempfile.mkdtemp(prefix="fuzz-lang-")
    try:
        src = write_program(text, work)
        only = None
        if runner.same is not None:
            changed = runner.changed_variants(src) if native else set()
            if runner.same.cresi_same:
                if not changed:
                    return [], True, []
                only = changed | {("interp", mode) for _, mode in changed}
            else:
                only = changed | {(name, mode) for name in ("interp", "again", "cresc") for mode in ("debug", "release")}
        elif runner.build:
            only = {*runner.build, *((name, mode) for name in ("interp", "again", "cresc") for mode in ("debug", "release"))}
        found, accepted, rules = runner.diagnose(src, work)
        if found or not accepted:
            return found, accepted, rules
        found = differences(runner.outcomes(src, work, native, only))
        if runner.variants and not found and isinstance(text, str):
            found = variant_differences(runner, text, src, work)
        return found, True, []
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    argv = sys.argv[1:]

    def opt(name, default):
        if name in argv:
            k = argv.index(name)
            v = argv[k + 1]
            del argv[k:k + 2]
            return v
        return default

    def flag(name):
        if name in argv:
            argv.remove(name)
            return True
        return False

    global PROFILE
    PROFILE = opt("--profile", "default")
    if PROFILE not in PROFILES:
        tool_error(f"unknown profile {PROFILE}")
    show = opt("--show", None)
    if show is not None:
        sys.stdout.write(program_text(generate(int(show))[0]))
        return 0
    seeds = int(opt("--seeds", "100"))
    first = int(opt("--first", "0"))
    jobs = int(opt("-j", str(max(1, min(16, os.cpu_count() or 4)))))
    exe = Path(opt("--exe", str(fm.DEFAULT_EXE))).resolve()
    cresc = Path(opt("--cresc", str(fm.DEFAULT_CRESC))).resolve()
    native_every = int(opt("--native", "1" if PROFILE in ("alias", "forms") else "5"))
    sanitize = opt("--sanitize", "")
    keep = Path(opt("--keep", str(HERE / "build" / "fuzz" / "lang"))).resolve()
    max_time = float(opt("--max-time", "0"))
    same = opt("--same", None)
    build = [tuple(v.split(":")) for v in opt("--build", "").split(",") if v]
    while (skip := opt("--skip-splice", None)) is not None:
        SPLICE_SKIP.append(skip)
    stop = flag("--stop")
    use_cresc = not flag("--no-cresc") and cresc.exists()
    reduce_found = not flag("--no-reduce")
    with_variants = flag("--variants")
    stats = flag("--stats")
    verbose = flag("-v")
    if argv:
        tool_error(f"unknown arguments: {argv}")
    if not exe.is_file():
        tool_error(f"{exe} was not found. Build crescc with the bootstrap script first.")
    if not exe.with_name("cresi" + exe.suffix).is_file():
        tool_error(f"{exe.with_name('cresi' + exe.suffix)} was not found: the programs run in cresi next to crescc.")
    if PROFILE == "forms" and "thread" in sanitize:
        # the call stack that ThreadSanitizer keeps for itself ends at 65,536 calls, and programs of
        # this profile call until the stack of the thread ends
        tool_error("--profile forms starts no threads and cannot run under ThreadSanitizer.")
    runner = Runner(exe, cresc if use_cresc else None, sanitize, native_every)
    runner.variants = with_variants
    runner.world = PROFILE in WORLD_PROFILES
    if same is not None:
        if not Path(same).is_file():
            tool_error(f"{same} was not found.")
        runner.same = unchanged.Unchanged(exe, Path(same).resolve())
    runner.build = build
    started = time.monotonic()
    deadline = started + max_time if max_time > 0 else None

    hit = threading.Event()

    def one(seed):
        if deadline is not None and time.monotonic() > deadline or stop and hit.is_set():
            return seed, None
        text, used = generate(seed)
        native = bool(native_every) and seed % native_every == 0
        found, accepted, rules = examine(runner, text, native)
        if found and stop:
            hit.set()
        if found and not reduce_found:
            keep.mkdir(parents=True, exist_ok=True)
            (keep / f"seed{seed}.cres").write_text(program_text(text), encoding="utf-8", newline="")
            (keep / f"seed{seed}.txt").write_text("\n".join(fm.key_of(f) + "\n" + f.detail for f in found) + "\n", encoding="utf-8")
        if found and reduce_found:
            key = fm.key_of(found[0])
            # nur ein wiederholbarer Befund wird verkleinert und gemeldet
            again = examine(runner, text, native)[0]
            if not any(fm.key_of(f) == key for f in again):
                found = [fm.finding("unstable", key, found[0].detail)]
            elif not isinstance(text, str):
                # M60: Projekte aus mehreren Dateien werden nicht verkleinert, nur abgelegt
                keep.mkdir(parents=True, exist_ok=True)
                (keep / f"seed{seed}.cres").write_text(program_text(text), encoding="utf-8", newline="")
                (keep / f"seed{seed}.txt").write_text(
                    "\n".join(fm.key_of(f) + "\n" + f.detail for f in found) + "\n", encoding="utf-8")
            else:
                def still(candidate):
                    return any(fm.key_of(f) == key for f in examine(runner, candidate, native)[0])
                small = red.reduce_text(text, still, 240)
                keep.mkdir(parents=True, exist_ok=True)
                (keep / f"seed{seed}.cres").write_text(small, encoding="utf-8", newline="")
                (keep / f"seed{seed}.txt").write_text(
                    "\n".join(fm.key_of(f) + "\n" + f.detail for f in found) + "\n", encoding="utf-8")
        return seed, (found, accepted, rules, used)

    done = skipped = bad = accepted_n = 0
    rules_seen = collections.Counter()
    blocks = collections.Counter()
    in_programs = collections.Counter()
    kinds = collections.Counter()
    with ThreadPoolExecutor(jobs) as pool:
        for seed, res in pool.map(one, range(first, first + seeds)):
            if res is None:
                skipped += 1
                continue
            found, accepted, rules, used = res
            done += 1
            if done % 25 == 0:
                print(f"{done} seeds checked ({time.monotonic() - started:.0f} s)", flush=True)
            blocks.update(used)
            in_programs.update(used.keys())
            if accepted:
                accepted_n += 1
            for rule in rules[:1]:
                rules_seen[rule] += 1
            if found:
                bad += 1
                for f in found:
                    kinds[f.kind] += 1
                    print(f"seed {seed}: {fm.key_of(f)}", flush=True)
            elif verbose:
                print(f"seed {seed}: {'ok' if accepted else 'rejected ' + ', '.join(rules[:1])}", flush=True)
    if stats:
        print(f"accepted {accepted_n} of {done} ({100 * accepted_n // max(1, done)} %)")
        for rule, n in rules_seen.most_common():
            print(f"  rejected with [{rule}]: {n}")
        print("building blocks (programs that contain it, occurrences):")
        for name, n in sorted(in_programs.items(), key=lambda kv: -kv[1]):
            print(f"  {name:22} {n:6} {blocks[name]:8}")
    rest = f"; {skipped} not started ({'--stop' if hit.is_set() else f'--max-time {max_time:g} s'})" if skipped else ""
    if runner.same is not None and not runner.same.compiler_same:
        rest += f"; {runner.same.changed} of {runner.same.asked} C programs changed (--same)"
    names = "cresi" + (", cresc" if runner.cresc else "") + (f", native every {native_every}" if native_every else "") \
        + (f", sanitize {sanitize}" if sanitize else "")
    per = ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())) or "none"
    print(f"{done} seeds ({names}; debug and release) in {time.monotonic() - started:.0f} s: "
          f"{accepted_n} accepted, {bad} with a finding ({per}){rest}")
    return 1 if bad else 0


# Exit-Code der Prüfwerkzeuge (M58, Review M58-001): 0 ohne Befund, 1 mit Befund, 2 Werkzeugfehler
# (fehlendes Programm, nicht übersetzbare Laufzeit, Ausnahme im Werkzeug). faults.py und
# mutate_codegen.py zählen nur 1 als Fund.
def tool_error(msg):
    print(msg, file=sys.stderr, flush=True)
    sys.exit(2)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (SystemExit, KeyboardInterrupt):
        raise
    except BaseException:
        traceback.print_exc()
        sys.exit(2)
