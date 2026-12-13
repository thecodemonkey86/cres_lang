"""Fuzzer for collections (M52): random programs over vectors, slices, Map, Set, SortedMap,
SortedSet, Deque, PriorityQueue and chains, compared across the implementations.

    python cres-compiler/fuzz_coll.py [--seeds N] [--first S] [-j N] [--exe CRESCC]
                                      [--sanitize KIND] [--variants LIST] [--no-cresc]
                                      [--max-time SECONDS] [--keep DIR] [-v]
    python cres-compiler/fuzz_coll.py --show SEED

Each program draws element types for its collections (every native kind, string, `own` objects
with a destructor that prints, tuples of these, with shapes and tuple keys in the index), runs a
sequence of steps through typed code, generic static methods and a generic class, and prints a
line after every step; destructors print when they run. The reference is `crescc run --interp`
(cresi). Compared with it, in debug and release mode:

  native                 crescc build
  native nocompact       crescc build with CRES_GEN_NOCOMPACT=1
  native nospec          crescc build with CRES_GEN_NOSPEC=1
  native sanitize        crescc build with CRES_SANITIZE=KIND (--sanitize; exit code 99 is a
                         report of the sanitizer)
  cresc                  cresc run of the Rust implementation, if cresc/target/debug/cresc exists
                         (--no-cresc leaves it out)

A program that crescc does not accept is a fault of the generator and is reported as such. For
every difference the program is reduced step by step to the smallest one that still shows the
same kind of difference and written to --keep (default cres-compiler/build/fuzz_coll).
--variants native,sanitize builds only these native variants. Every build runs with
CRES_JOBS=1 (the seeds already run in parallel, -j defaults to half the processors); a timeout
(120 s per run, 900 s per build) is reported, not taken for a difference, and a difference is
reduced only if it shows again. --max-time starts no seed after so many seconds (the CI checks
as many seeds as fit into its time); every 25 seeds a line reports the progress. --show SEED
prints the program of a seed. Exit code 0 if no difference and no timeout was found.
"""

import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STD = ROOT / "cresc" / "std"
WIN = sys.platform == "win32"
DEFAULT_EXE = HERE / "build" / ("crescc.exe" if WIN else "crescc")
CRESC = ROOT / "cresc" / "target" / "debug" / ("cresc.exe" if WIN else "cresc")
VCVARS = r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"
# Zeitgrenzen je Lauf und je Bau; eine Zeitüberschreitung ist kein Unterschied, sondern wird
# gemeldet (eine überlastete Maschine soll keine Befunde vortäuschen)
TIMEOUT = 120
BUILD_TIMEOUT = 900


# ---------------------------------------------------------------- types

class Ty:
    """An element type: Cres name, literal, text of a value, an i64 key of a value and what the
    type allows (Comparable, Hashable, Equatable, Copyable)."""

    def __init__(self, name, lit, show, key, cmp=True, hsh=True, eq=True, cpy=True):
        self.name = name
        self.lit = lit
        self.show = show
        self.key = key
        self.cmp = cmp
        self.hsh = hsh
        self.eq = eq
        self.cpy = cpy


class Ctx:
    def __init__(self, rng):
        self.rng = rng
        self.boxes = 0

    def num(self, lo=-30, hi=30):
        return self.rng.randint(lo, hi)

    def box(self):
        self.boxes += 1
        return f"new Box({self.boxes})"


def lit_i64(c):
    return str(c.num())


def lit_i32(c):
    return f"cast<i32>({c.num()})"


def lit_f64(c):
    return f"{c.num()}.5"


def lit_bool(c):
    return c.rng.choice(["true", "false"])


def lit_char(c):
    return "'" + c.rng.choice("abcdefgh") + "'"


def lit_str(c):
    return '"s' + str(c.num(0, 12)) + '"'


I64 = Ty("i64", lit_i64, lambda e: f"{e}.toString()", lambda e: e)
I32 = Ty("i32", lit_i32, lambda e: f"{e}.toString()", lambda e: f"cast<i64>({e})")
F64 = Ty("f64", lit_f64, lambda e: f"{e}.toString()", lambda e: f"cast<i64>({e})", hsh=False)
BOOL = Ty("bool", lit_bool, lambda e: f"{e}.toString()", lambda e: f"cast<i64>({e} ? 1 : 0)", cmp=False)
CHAR = Ty("char", lit_char, lambda e: f"{e}.toString()", lambda e: f"cast<i64>(cast<ui32>({e}))")
STR = Ty("string", lit_str, lambda e: e, lambda e: f"{e}.length")
BOX = Ty("Box", lambda c: c.box(), lambda e: f"{e}.id.toString()", lambda e: f"{e}.id",
         cmp=False, hsh=False, eq=False, cpy=False)
T_IS = Ty("(i64, string)", lambda c: f"({lit_i64(c)}, {lit_str(c)})",
          lambda e: f"{e}.0.toString() + \":\" + {e}.1", lambda e: f"{e}.0")
T_II = Ty("(i64, i64)", lambda c: f"({lit_i64(c)}, {lit_i64(c)})",
          lambda e: f"{e}.0.toString() + \":\" + {e}.1.toString()", lambda e: f"({e}.0 + {e}.1)")
T_IF = Ty("(i32, f64)", lambda c: f"({lit_i32(c)}, {lit_f64(c)})",
          lambda e: f"{e}.0.toString() + \":\" + {e}.1.toString()", lambda e: f"cast<i64>({e}.0)", hsh=False)
T_IB = Ty("(i64, Box)", lambda c: f"({lit_i64(c)}, {c.box()})",
          lambda e: f"{e}.0.toString() + \":\" + {e}.1.id.toString()", lambda e: f"({e}.0 + {e}.1.id)",
          cmp=False, hsh=False, eq=False, cpy=False)
T_BCI = Ty("(bool, char, i32)", lambda c: f"({lit_bool(c)}, {lit_char(c)}, {lit_i32(c)})",
           lambda e: f"{e}.0.toString() + {e}.1.toString() + {e}.2.toString()", lambda e: f"cast<i64>({e}.2)",
           cmp=False)
T_IS2 = Ty("(i32, string)", lambda c: f"({lit_i32(c)}, {lit_str(c)})",
           lambda e: f"{e}.0.toString() + \":\" + {e}.1", lambda e: f"cast<i64>({e}.0)")

ELEMS = [I64, I32, F64, BOOL, CHAR, STR, BOX, T_IS, T_II, T_IF, T_IB, T_BCI]
KEYS = [I64, I32, STR, CHAR, T_II, T_IS2, T_BCI]
SORTED_KEYS = [I64, I32, STR, T_II, T_IS2]
VALUES = [I64, STR, F64, BOX, T_IS, T_IB, T_IF]


# ---------------------------------------------------------------- program

PRELUDE = """using cres.collections.Map;
using cres.collections.Set;
using cres.collections.SortedMap;
using cres.collections.SortedSet;
using cres.collections.Deque;
using cres.collections.PriorityQueue;
using cres.collections.Vectors;
using cres.collections.Entry;

class Box {
public:
    i64 id;
    constructor(i64 id) { this.id = id; }
    destructor() { print("~" + id.toString()); }
}

class Holder<T> {
public:
    T[] items = [];
    constructor() { }
    void add(own T x) mut { items.push(x); }
    own T take() mut { return items.remove(0); }
    i64 count() { return items.length; }
}

class Gen {
public:
    static void rotate<T>(mut T[] v) {
        if (v.length > 1) {
            T x = v.remove(0);
            v.push(x);
        }
    }
    static void moveLast<T>(mut T[] from, mut T[] to) {
        if (from.length > 0) {
            T x = from.pop();
            to.push(x);
        }
    }
    static i64 size<T>(T[] v) { return v.length; }
    static void putAll<K : Hashable & Equatable<K>, V>(mut Map<K, V> m, own K k, own V v) {
        m.put(k, v);
    }
    static bool has<T : Hashable & Equatable<T>>(Set<T> s, T x) {
        return s.contains(x);
    }
}

i32 main(string[] args) {
"""


def vec_steps(c, v, t, n):
    """Steps on a vector v of element type t."""
    out = []
    key = t.key("x")
    for _ in range(n):
        k = c.rng.randrange(20)
        if k < 4:
            out.append(f"{v}.push({t.lit(c)}); print(\"push \" + {v}.length.toString());")
        elif k == 4:
            out.append(f"{{ i64 i = {c.num(0, 50)} % ({v}.length + 1); {v}.insert(i, {t.lit(c)}); print(\"ins \" + i.toString()); }}")
        elif k == 5:
            out.append(f"if ({v}.length > 0) {{ i64 i = {c.num(0, 50)} % {v}.length; {t.name} x = {v}.remove(i); print(\"rem \" + {t.show('x')}); }}")
        elif k == 6:
            out.append(f"if ({v}.length > 0) {{ {t.name} x = {v}.pop(); print(\"pop \" + {t.show('x')}); }}")
        elif k == 7:
            out.append(f"if ({v}.length > 0) {{ {v}[{c.num(0, 50)} % {v}.length] = {t.lit(c)}; print(\"set\"); }}")
        elif k == 8:
            out.append(f"{{ string txt = \"\"; for ({t.name} x : {v}) {{ txt = txt + {t.show('x')} + \",\"; }} print(\"all \" + txt); }}")
        elif k == 9:
            out.append(f"Vectors::reverse(mut {v}); print(\"rev\");")
        elif k == 10:
            if t.cmp:
                out.append(f"{v}.sort(); print(\"sort\");")
            else:
                out.append(f"{v}.sortBy(({t.name} a, {t.name} b) => {t.key('a')} < {t.key('b')} ? -1 : ({t.key('a')} > {t.key('b')} ? 1 : 0)); print(\"sortBy\");")
        elif k == 11:
            out.append(f"Vectors::retain(mut {v}, ({t.name} x) => {key} % 3 != 0); print(\"retain \" + {v}.length.toString());")
        elif k == 12 and t.eq:
            out.append(f"Vectors::dedup(mut {v}); print(\"dedup \" + {v}.length.toString());")
        elif k == 13 and t.eq:
            lit = t.lit(c)
            out.append(f"print(\"has \" + {v}.contains({lit}).toString() + \" \" + ({v}.indexOf({lit}) ?? -1).toString());")
        elif k == 14:
            out.append(f"if ({v}.length > 0) {{ i64 a = {c.num(0, 50)} % {v}.length; Slice<{t.name}> sl = {v}[a..{v}.length]; string txt = \"\"; for ({t.name} x : sl) {{ txt = txt + {t.show('x')}; }} print(\"slice \" + sl.length.toString() + \" \" + txt); }}")
        elif k == 15:
            op = c.rng.randrange(4)
            if op == 0:
                out.append(f"print(\"count \" + {v}.seq().filter(({t.name} x) => {key} > 0).count().toString());")
            elif op == 1:
                out.append(f"print(\"sum \" + {v}.seq().map(({t.name} x) => {key}).sum().toString());")
            elif op == 2:
                out.append(f"{{ i64[] ks = {v}.seq().filter(({t.name} x) => {key} % 2 == 0).map(({t.name} x) => {key} * 2).toVector(); print(\"keys \" + ks.length.toString()); }}")
            else:
                out.append(f"{{ string txt = \"\"; for ({t.name} x : {v}.seq().skip(1).take(3)) {{ txt = txt + {t.show('x')} + \";\"; }} print(\"chain \" + txt); }}")
        elif k == 16:
            out.append(f"Gen::rotate(mut {v}); print(\"rot \" + Gen::size({v}).toString());")
        elif k == 17:
            out.append(f"if ({v}.length > 5) {{ {v}.clear(); print(\"clear\"); }}")
        elif k == 18 and t.cpy:
            out.append(f"if ({v}.length > 0) {{ {t.name} x = {v}[{c.num(0, 50)} % {v}.length]; {v}.push(x); print(\"dup \" + {t.show('x')}); }}")
        else:
            out.append(f"if ({v}.length > 0) {{ print(\"ends \" + {t.show(v + '[0]')} + \" \" + {t.show(v + '[' + v + '.length - 1]')}); }}")
    return out


def map_steps(c, m, k, val, n, generic):
    out = []
    for _ in range(n):
        r = c.rng.randrange(11)
        if r < 3:
            if generic and c.rng.randrange(3) == 0:
                out.append(f"Gen::putAll(mut {m}, {k.lit(c)}, {val.lit(c)}); print(\"gput \" + {m}.length().toString());")
            else:
                out.append(f"{m}.put({k.lit(c)}, {val.lit(c)}); print(\"put \" + {m}.length().toString());")
        elif r == 3:
            out.append(f"{{ ref {val.name}? r = {m}.get({k.lit(c)}); if (r != null) {{ print(\"get \" + {val.show('r')}); }} else {{ print(\"get -\"); }} }}")
        elif r == 4:
            out.append(f"{{ {val.name}? r = {m}.remove({k.lit(c)}); if (r != null) {{ print(\"del \" + {val.show('r')}); }} else {{ print(\"del -\"); }} }}")
        elif r == 5:
            out.append(f"print(\"in \" + {m}.contains({k.lit(c)}).toString());")
        elif r == 6:
            out.append(f"{{ ref {val.name} r = {m}.getOrPut({k.lit(c)}, () => {val.lit(c)}); print(\"gop \" + {val.show('r')}); }}")
        elif r == 7:
            out.append(f"{{ string txt = \"\"; for (({k.name} a, {val.name} b) : {m}) {{ txt = txt + {k.show('a')} + \"=\" + {val.show('b')} + \",\"; }} print(\"map \" + txt); }}")
        elif r == 8:
            out.append(f"{{ {k.name}[] ks = {m}.keys(); string txt = \"\"; for ({k.name} a : ks) {{ txt = txt + {k.show('a')} + \",\"; }} print(\"keys \" + txt); }}")
        elif r == 9:
            out.append(f"if ({m}.length() > 6) {{ {m}.clear(); print(\"mclear\"); }}")
        elif k is not I64:
            # at(i64) mit dem Cursor; bei Schlüsseln vom Typ i64 hieße at(K) gleich
            out.append(f"{{ i64 cur = {m}.begin(); if (!{m}.done(cur)) {{ print(\"at \" + {k.show(m + '.at(cur).key')} + \" \" + {val.show(m + '.at(cur).value')}); }} }}")
        else:
            out.append(f"print(\"len \" + {m}.length().toString());")
    return out


def set_steps(c, s, k, n, generic):
    out = []
    for _ in range(n):
        r = c.rng.randrange(7)
        if r < 3:
            out.append(f"{s}.add({k.lit(c)}); print(\"add \" + {s}.length().toString());")
        elif r == 3:
            out.append(f"{s}.remove({k.lit(c)}); print(\"srem \" + {s}.length().toString());")
        elif r == 4:
            fn = f"Gen::has({s}, {k.lit(c)})" if generic else f"{s}.contains({k.lit(c)})"
            out.append(f"print(\"sin \" + {fn}.toString());")
        elif r == 5:
            out.append(f"{{ string txt = \"\"; for ({k.name} a : {s}) {{ txt = txt + {k.show('a')} + \",\"; }} print(\"set \" + txt); }}")
        else:
            out.append(f"{{ {k.name}[] xs = {s}.toVector(); print(\"vec \" + xs.length.toString()); }}")
    return out


def smap_steps(c, m, k, val, n):
    out = []
    for _ in range(n):
        r = c.rng.randrange(9)
        if r < 3:
            out.append(f"{m}.put({k.lit(c)}, {val.lit(c)}); print(\"sput \" + {m}.length().toString());")
        elif r == 3:
            out.append(f"{{ ref {val.name}? r = {m}.get({k.lit(c)}); if (r != null) {{ print(\"sget \" + {val.show('r')}); }} else {{ print(\"sget -\"); }} }}")
        elif r == 4:
            out.append(f"{{ {val.name}? r = {m}.remove({k.lit(c)}); if (r != null) {{ print(\"sdel \" + {val.show('r')}); }} else {{ print(\"sdel -\"); }} }}")
        elif r == 5:
            fn = c.rng.choice(["floor", "ceiling", "lower", "higher"])
            out.append(f"{{ ref Entry<{k.name}, {val.name}>? e = {m}.{fn}({k.lit(c)}); if (e != null) {{ print(\"{fn} \" + {k.show('e.key')} + \" \" + {val.show('e.value')}); }} else {{ print(\"{fn} -\"); }} }}")
        elif r == 6:
            fn = c.rng.choice(["popFirst", "popLast"])
            out.append(f"{{ Entry<{k.name}, {val.name}>? e = {m}.{fn}(); if (e != null) {{ print(\"{fn} \" + {k.show('e.key')} + \" \" + {val.show('e.value')}); }} else {{ print(\"{fn} -\"); }} }}")
        else:
            out.append(f"{{ string txt = \"\"; for (({k.name} a, {val.name} b) : {m}) {{ txt = txt + {k.show('a')} + \"=\" + {val.show('b')} + \",\"; }} print(\"smap \" + txt); }}")
    return out


def sset_steps(c, s, k, n):
    out = []
    for _ in range(n):
        r = c.rng.randrange(7)
        if r < 3:
            out.append(f"{s}.add({k.lit(c)}); print(\"sadd \" + {s}.length().toString());")
        elif r == 3:
            out.append(f"{s}.remove({k.lit(c)}); print(\"ssrem \" + {s}.length().toString());")
        elif r == 4:
            fn = c.rng.choice(["floor", "ceiling", "lower", "higher"])
            out.append(f"{{ ref {k.name}? e = {s}.{fn}({k.lit(c)}); if (e != null) {{ print(\"s{fn} \" + {k.show('e')}); }} else {{ print(\"s{fn} -\"); }} }}")
        elif r == 5:
            fn = c.rng.choice(["popFirst", "popLast"])
            out.append(f"{{ {k.name}? e = {s}.{fn}(); if (e != null) {{ print(\"s{fn} \" + {k.show('e')}); }} else {{ print(\"s{fn} -\"); }} }}")
        else:
            out.append(f"{{ string txt = \"\"; for ({k.name} a : {s}) {{ txt = txt + {k.show('a')} + \",\"; }} print(\"sset \" + txt); }}")
    return out


def deque_steps(c, d, t, n):
    out = []
    for _ in range(n):
        r = c.rng.randrange(7)
        if r < 2:
            out.append(f"{d}.pushBack({t.lit(c)}); print(\"pb \" + {d}.length().toString());")
        elif r == 2:
            out.append(f"{d}.pushFront({t.lit(c)}); print(\"pf \" + {d}.length().toString());")
        elif r == 3:
            fn = c.rng.choice(["popFront", "popBack"])
            out.append(f"if ({d}.length() > 0) {{ {t.name} x = {d}.{fn}(); print(\"{fn} \" + {t.show('x')}); }}")
        elif r == 4:
            fn = c.rng.choice(["front", "back"])
            out.append(f"{{ ref {t.name}? x = {d}.{fn}(); if (x != null) {{ print(\"{fn} \" + {t.show('x')}); }} }}")
        else:
            out.append(f"{{ string txt = \"\"; for ({t.name} x : {d}) {{ txt = txt + {t.show('x')} + \",\"; }} print(\"dq \" + txt); }}")
    return out


def pq_steps(c, q, t, n):
    out = []
    for _ in range(n):
        r = c.rng.randrange(5)
        if r < 2:
            out.append(f"{q}.push({t.lit(c)}); print(\"qp \" + {q}.length().toString());")
        elif r == 2:
            out.append(f"if ({q}.length() > 0) {{ {t.name} x = {q}.pop(); print(\"qpop \" + {t.show('x')}); }}")
        elif r == 3:
            out.append(f"{{ ref {t.name}? x = {q}.peek(); if (x != null) {{ print(\"peek \" + {t.show('x')}); }} }}")
        else:
            out.append(f"{{ string txt = \"\"; for ({t.name} x : {q}) {{ txt = txt + {t.show('x')} + \",\"; }} print(\"pq \" + txt); }}")
    return out


def holder_steps(c, h, t, n):
    out = []
    for _ in range(n):
        if c.rng.randrange(2) == 0:
            out.append(f"{h}.add({t.lit(c)}); print(\"hadd \" + {h}.count().toString());")
        else:
            out.append(f"if ({h}.count() > 0) {{ {t.name} x = {h}.take(); print(\"htake \" + {t.show('x')}); }}")
    return out


def generate(seed):
    """The program of a seed: (head, steps, tail); the steps are the lines of main that the
    reduction may drop."""
    rng = random.Random(seed)
    c = Ctx(rng)
    decls = []
    groups = []
    # zwei Vektoren mit Elementtypen, Verschieben über generischen Code zwischen ihnen
    t1 = rng.choice(ELEMS)
    decls.append(f"    {t1.name}[] v1 = [];")
    groups.append(vec_steps(c, "v1", t1, rng.randint(8, 30)))
    if rng.randrange(2) == 0:
        decls.append(f"    {t1.name}[] v2 = [];")
        g = vec_steps(c, "v2", t1, rng.randint(3, 10))
        g += [f"Gen::moveLast(mut v1, mut v2); print(\"move \" + v2.length.toString());" for _ in range(rng.randint(1, 4))]
        groups.append(g)
    k = rng.choice(KEYS)
    val = rng.choice(VALUES)
    decls.append(f"    Map<{k.name}, {val.name}> m = new Map<{k.name}, {val.name}>();")
    groups.append(map_steps(c, "m", k, val, rng.randint(8, 30), rng.randrange(2) == 0))
    ks = rng.choice(KEYS)
    decls.append(f"    Set<{ks.name}> st = new Set<{ks.name}>();")
    groups.append(set_steps(c, "st", ks, rng.randint(4, 15), rng.randrange(2) == 0))
    if rng.randrange(2) == 0:
        sk = rng.choice(SORTED_KEYS)
        sv = rng.choice(VALUES)
        decls.append(f"    SortedMap<{sk.name}, {sv.name}> sm = new SortedMap<{sk.name}, {sv.name}>();")
        groups.append(smap_steps(c, "sm", sk, sv, rng.randint(5, 20)))
    if rng.randrange(2) == 0:
        sk = rng.choice(SORTED_KEYS)
        decls.append(f"    SortedSet<{sk.name}> ss = new SortedSet<{sk.name}>();")
        groups.append(sset_steps(c, "ss", sk, rng.randint(4, 15)))
    if rng.randrange(2) == 0:
        dt = rng.choice(ELEMS)
        decls.append(f"    Deque<{dt.name}> d = new Deque<{dt.name}>();")
        groups.append(deque_steps(c, "d", dt, rng.randint(4, 15)))
    if rng.randrange(2) == 0:
        qt = rng.choice([x for x in ELEMS if x.cmp])
        decls.append(f"    PriorityQueue<{qt.name}> q = new PriorityQueue<{qt.name}>({rng.choice(['true', 'false'])});")
        groups.append(pq_steps(c, "q", qt, rng.randint(4, 15)))
    if rng.randrange(2) == 0:
        ht = rng.choice(ELEMS)
        decls.append(f"    Holder<{ht.name}> h = new Holder<{ht.name}>();")
        groups.append(holder_steps(c, "h", ht, rng.randint(3, 10)))
    # die Schritte der Gruppen ineinander mischen, die Reihenfolge je Gruppe bleibt
    steps = []
    cursors = [0] * len(groups)
    while any(cursors[i] < len(groups[i]) for i in range(len(groups))):
        live = [i for i in range(len(groups)) if cursors[i] < len(groups[i])]
        i = rng.choice(live)
        steps.append("    " + groups[i][cursors[i]])
        cursors[i] += 1
    head = PRELUDE + "\n".join(decls) + "\n"
    tail = "    print(\"end\");\n    return 0;\n}\n"
    return head, steps, tail


def program(head, steps, tail):
    return head + "\n".join(steps) + ("\n" if steps else "") + tail


# ---------------------------------------------------------------- running

class Runner:
    def __init__(self, exe, sanitize, use_cresc, verbose):
        self.exe = str(exe)
        self.sanitize = sanitize
        self.use_cresc = use_cresc and CRESC.exists()
        self.only_variants = None
        self.verbose = verbose
        self.env = dict(os.environ)
        if WIN and not os.environ.get("CRES_CC") and shutil.which("cl") is None:
            self.env.update(msvc_env())

    def run(self, args, cwd, extra=None, stdin=b"", timeout=TIMEOUT):
        env = dict(self.env)
        if extra:
            env.update(extra)
        try:
            p = subprocess.run(args, cwd=cwd, env=env, input=stdin, capture_output=True, timeout=timeout)
            return p.returncode, p.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n"), p.stderr.decode("utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return -1, "", "timeout"

    def accepts(self, src, work):
        code, out, err = self.run([self.exe, "diagnose", str(STD), str(src)], work)
        errors = [line for line in out.splitlines() if line.startswith("error ")]
        return code == 0 and not errors, "\n".join(errors) or err

    def variants(self):
        v = [("native", {}), ("nocompact", {"CRES_GEN_NOCOMPACT": "1"}), ("nospec", {"CRES_GEN_NOSPEC": "1"})]
        if self.sanitize:
            v.append(("sanitize", {"CRES_SANITIZE": self.sanitize}))
        if self.only_variants:
            v = [x for x in v if x[0] in self.only_variants]
        return v

    def outcomes(self, src, work, only=None):
        """Results per variant: {name: (exit code, stdout, stderr)}; the reference is "interp"."""
        res = {}
        for mode in ("debug", "release"):
            rel = ["--release"] if mode == "release" else []
            if only is None or ("interp", mode) in only:
                res[("interp", mode)] = self.run([self.exe, "run", "--interp", *rel, str(src)], work)
            if self.use_cresc and (only is None or ("cresc", mode) in only):
                res[("cresc", mode)] = self.run([str(CRESC), "run", *rel, str(src)], work)
            for name, extra in self.variants():
                if only is not None and (name, mode) not in only:
                    continue
                exe = Path(work) / (f"p_{name}_{mode}" + (".exe" if WIN else ""))
                # je Bau ein Thread (CRES_JOBS=1): die Seeds laufen schon parallel
                code, out, err = self.run([self.exe, "build", *rel, "-o", str(exe), str(src)], work,
                                          dict(extra, CRES_JOBS="1"), timeout=BUILD_TIMEOUT)
                if code == -1 and err == "timeout":
                    res[(name, mode)] = (-1, "", "timeout")
                    continue
                if code != 0:
                    res[(name, mode)] = (-2, "", "build failed: " + (out + err).strip()[:2000])
                    continue
                res[(name, mode)] = self.run([str(exe)], work, extra)
        return res


def msvc_env():
    p = subprocess.run(f'cmd /c ""{VCVARS}" >nul && set"', capture_output=True, shell=True)
    env = {}
    for line in p.stdout.decode("cp1252", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            env[k] = v
    return env


def differences(res):
    """The variants whose result differs from the interpreter in the same mode."""
    out = []
    for (name, mode), (code, stdout, err) in sorted(res.items()):
        if name == "interp":
            continue
        ref = res.get(("interp", mode))
        if ref is None:
            continue
        if code == 99 and name == "sanitize":
            out.append(((name, mode), "sanitizer report"))
        elif code == -2:
            out.append(((name, mode), "build failed"))
        elif code != ref[0] or stdout != ref[1]:
            out.append(((name, mode), "output"))
    return out


def check_seed(runner, seed, keep):
    head, steps, tail = generate(seed)
    work = tempfile.mkdtemp(prefix="fuzz-coll-")
    try:
        src = Path(work) / "main.cres"
        src.write_text(program(head, steps, tail), encoding="utf-8")
        ok, msg = runner.accepts(src, work)
        if not ok:
            return seed, f"generator: program not accepted:\n{msg}"
        res = runner.outcomes(src, work)
        slow = sorted(k for k, r in res.items() if r[0] == -1 and r[2] == "timeout")
        if slow:
            return seed, "timeout in " + ", ".join(f"{n} {m}" for n, m in slow)
        diff = differences(res)
        if diff:
            # nur ein wiederholbarer Unterschied wird verkleinert
            again = runner.outcomes(src, work, only={d[0] for d in diff} | {("interp", d[0][1]) for d in diff})
            diff = [d for d in differences(again) if d in diff]
        if not diff:
            ref = res[("interp", "debug")]
            if ref[0] != 0:
                return seed, f"interpreter ended with exit code {ref[0]}:\n{ref[2][:2000]}"
            return seed, None
        reduced = reduce(runner, head, steps, tail, diff, work)
        keep.mkdir(parents=True, exist_ok=True)
        dest = keep / f"seed{seed}.cres"
        dest.write_text(program(head, reduced, tail), encoding="utf-8")
        lines = []
        rres = runner.outcomes(src, work, only={d[0] for d in diff} | {("interp", d[0][1]) for d in diff})
        for (name, mode), kind in diff:
            r = rres.get((name, mode))
            ref = rres.get(("interp", mode))
            lines.append(f"  {name} {mode}: {kind}")
            if r is not None and ref is not None:
                lines.append(f"    interp: exit {ref[0]}, last lines {ref[1].splitlines()[-3:]}")
                lines.append(f"    {name}: exit {r[0]}, last lines {r[1].splitlines()[-3:]}")
                if r[2].strip():
                    lines.append("    stderr: " + "\n            ".join(r[2].strip().splitlines()[:25]))
        return seed, f"difference, reduced to {len(reduced)} of {len(steps)} steps in {dest}:\n" + "\n".join(lines)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def reduce(runner, head, steps, tail, diff, work):
    """Drops steps (halves, then single steps) while the program is accepted and still shows
    the first difference."""
    target = diff[0]
    only = {target[0], ("interp", target[0][1])}
    src = Path(work) / "main.cres"

    def still(candidate):
        src.write_text(program(head, candidate, tail), encoding="utf-8")
        ok, _ = runner.accepts(src, work)
        if not ok:
            return False
        res = runner.outcomes(src, work, only=only)
        return any(d == target for d in differences(res))

    cur = list(steps)
    chunk = max(1, len(cur) // 2)
    while chunk >= 1:
        i = 0
        changed = False
        while i < len(cur):
            cand = cur[:i] + cur[i + chunk:]
            if still(cand):
                cur = cand
                changed = True
            else:
                i += chunk
        if not changed:
            chunk //= 2
    src.write_text(program(head, cur, tail), encoding="utf-8")
    return cur


def main():
    argv = sys.argv[1:]

    def opt(name, default):
        if name in argv:
            k = argv.index(name)
            v = argv[k + 1]
            del argv[k:k + 2]
            return v
        return default

    show = opt("--show", None)
    if show is not None:
        sys.stdout.write(program(*generate(int(show))))
        return 0
    seeds = int(opt("--seeds", "100"))
    first = int(opt("--first", "0"))
    jobs = int(opt("-j", str(max(1, min(16, (os.cpu_count() or 4) // 2)))))
    exe = Path(opt("--exe", str(DEFAULT_EXE))).resolve()
    sanitize = opt("--sanitize", "")
    keep = Path(opt("--keep", str(HERE / "build" / "fuzz_coll"))).resolve()
    max_time = float(opt("--max-time", "0"))
    deadline = time.monotonic() + max_time if max_time > 0 else None
    verbose = "-v" in argv
    runner = Runner(exe, sanitize, "--no-cresc" not in argv, verbose)
    # --variants native,sanitize: nur diese nativen Varianten (die CI baut nur unter dem Sanitizer)
    only = opt("--variants", "")
    if only:
        runner.only_variants = set(only.split(","))
    found = 0
    slow = 0
    done = 0
    skipped = 0
    started = time.monotonic()

    def one(s):
        if deadline is not None and time.monotonic() > deadline:
            return s, "skipped"
        return check_seed(runner, s, keep)

    with ThreadPoolExecutor(jobs) as pool:
        for seed, problem in pool.map(one, range(first, first + seeds)):
            if problem == "skipped":
                skipped += 1
                continue
            done += 1
            if done % 25 == 0:
                print(f"{done} seeds checked ({time.monotonic() - started:.0f} s)", flush=True)
            if problem and problem.startswith("timeout"):
                slow += 1
                print(f"seed {seed}: {problem}", flush=True)
            elif problem:
                found += 1
                print(f"seed {seed}: {problem}", flush=True)
            elif verbose:
                print(f"seed {seed}: ok", flush=True)
    names = ["interp"] + [n if n != "sanitize" else "sanitize " + sanitize for n, _ in runner.variants()] + (["cresc"] if runner.use_cresc else [])
    rest = f"; {skipped} not started (--max-time {max_time:g} s)" if skipped else ""
    print(f"{done} seeds ({', '.join(names)}; debug and release): {found} with a difference, {slow} with a timeout{rest}")
    return 1 if found or slow else 0


if __name__ == "__main__":
    sys.exit(main())
