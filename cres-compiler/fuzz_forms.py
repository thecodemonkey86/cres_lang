"""Profile `forms` of fuzz_lang.py (25.12.2026): dense programs of the forms behind the entries of the
fault catalogue that the other profiles build too rarely.

    python cres-compiler/fuzz_lang.py --profile forms [options of fuzz_lang.py]
    python cres-compiler/fuzz_forms.py --show SEED [--only BLOCK]

The profiles default and alias grow programs from expressions and statements; many forms need
several parts to meet (a shared field, a call that replaces it and a place that has to live until
the end of the statement). Here every step is one such form: a block picks the type, the place,
the operation and the surroundings independently, so that a few hundred seeds see most
combinations. Each step runs in a static method, in a lambda, in a loop or directly in main.

The form of a FATAL block ends in a program error (a lock that is held, a destructor that throws, a
call too deep), because the cleanup after it is part of what is compared. A program holds three of
them; one run executes one. The first line (`// runs: 3`) asks fuzz_lang.py for these runs: without
an argument the program takes the steps, with the argument N the N-th of these forms.

Every program is accepted by the checker; a rejected one is a mistake of this file (--stats shows
the rule). Values stay small, nothing overflows in debug mode."""

import collections
import random
import re
import sys

USING = {"Map": "cres.collections.Map", "Set": "cres.collections.Set", "Entry": "cres.collections.Entry", "SortedSet": "cres.collections.SortedSet",
         "SortedMap": "cres.collections.SortedMap", "Deque": "cres.collections.Deque",
         "PriorityQueue": "cres.collections.PriorityQueue", "Vectors": "cres.collections.Vectors"}

PRE = {
    # immer dabei: Texte, die erst zur Laufzeit entstehen, Ausgabe von nullbaren Werten, Aufrufer
    "Fm": """class Fm {
public:
    static string txt(string s, i64 n) { return s + n.toString(); }
    static string so(i64? x) { return x == null ? "null" : x.toString(); }
    static string ss(string? x) { return x ?? "null"; }
    static string st((i64, string)? x) { return x == null ? "null" : x.0.toString() + x.1; }
    static string sn(shared Nt? x) { return x == null ? "null" : x.n + x.k.toString(); }
    static string sc(Cl c) { return c == Cl::Red ? "red" : c == Cl::Green ? "green" : "blue"; }
    static void run(Func<void> f) { f(); }
    static i64 val(Func<i64> f) { return f(); }
    static i64 twice(Func<i64> f) { return f() * 100 + f(); }
    static string str(Func<string> f) { return f(); }
    static void put(mut shared Nt x, shared Nt y) { x = y; }
    static i64 say(string s, i64 r) { print(s); return r; }
    static bool yes(bool b) { return b; }
    static i64 bad(bool b) { if (b) { throw new Exception("bad"); } return 1; }
    static void inc(mut i64 x) { x++; }
    static i64 up(mut i64 x, i64 n) { x += n; return x; }
}

enum Cl { Red, Green, Blue }

class Nt {
    import Equatable<Nt>;
public:
    string n;
    i64 k = 1;
    constructor(string n) { this.n = n; }
    copy(Nt o) { n = o.n + "'"; k = o.k; }
    i64 get() { return k; }
    void bump() mut { k++; }
    void during(Func<void> f) mut { k++; f(); }
    nodiscard override bool equals(Nt o) { return n == o.n; }
    destructor() { print("~" + n + k.toString()); }
}""",
    # allgemeiner Code, der ein mut-Argument weiterreicht (cgen-version-mut-argument, both-generic-mut-argument)
    "Gm": """class GmBase {
public:
    virtual i32 run<T>(mut T o, Func<mut T, i32> f) { return 0; }
}

class GmSub : GmBase {
public:
    override i32 run<T>(mut T o, Func<mut T, i32> f) { return f(mut o); }
}

class GmMade<T> {
public:
    i32 r;
    constructor(mut T o, Func<mut T, i32> f) { r = f(mut o); }
}

class GmPlain<T> {
public:
    i32 run(mut T o, Func<mut T, i32> f) { return f(mut o); }
}

class Gm {
public:
    static R inner<T, R>(mut T o, Func<mut T, R> f) { return f(mut o); }
    static R outer<T, R>(mut T o, Func<mut T, R> f) { return Gm::inner(mut o, f); }
    static i32 dynamic<T>(mut T o, GmBase b, Func<mut T, i32> f) { return b.run(mut o, f); }
    static i32 made<T>(mut T o, Func<mut T, i32> f) { GmMade<T> m = new GmMade<T>(mut o, f); return m.r; }
    static i32 plain<T>(mut T o, Func<mut T, i32> f) { GmPlain<T> p = new GmPlain<T>(); return p.run(mut o, f); }
    static i32 loop<T>(mut T[] v, Func<mut T, i32> f) {
        i32 s = 0;
        for (mut T r : mut v) { s += Gm::inner(mut r, f); }
        return s;
    }
    static i32 borrow<T>(mut T[] v, Func<mut T, i32> f) { ref mut T r = mut v[0]; return Gm::inner(mut r, f); }
    static own T inside<T>(own T a, Func<mut T, i32> g) { Fm::run(() => { discard g(mut a); }); return a; }
    static own T both<T>(own T a, Func<mut T, i32> g) {
        T b = a;
        Fm::run(() => { discard g(mut b); discard g(mut b); });
        discard g(mut b);
        return b;
    }
    static void param<T>(mut T a, Func<mut T, i32> g) { Fm::run(() => { discard g(mut a); }); discard g(mut a); }
    i32 method<T>(mut T o, Func<mut T, i32> f) { return Gm::outer(mut o, f); }
}

class GmPlaces<T : Copyable> {
public:
    T a;
    T[] v;
    (T, i32) t;
    constructor(T x) { a = x; v = [x, x]; t = (x, 1); }
    i32 field(Func<mut T, i32> f) mut { return Gm::outer(mut a, f); }
    i32 element(Func<mut T, i32> f) mut { return f(mut v[1]); }
    i32 part(Func<mut T, i32> f) mut { return f(mut t.0); }
    i32 borrow(Func<mut T, i32> f) mut { ref mut T r = mut v[0]; return Gm::outer(mut r, f); }
    T variable(T x, mut i32 n, Func<mut T, i32> f) { T y = x; n = Gm::outer(mut y, f); return y; }
    i32 method(Func<mut T, i32> f) mut { Gm p = new Gm(); return p.method(mut a, f); }
    i32 made(Func<mut T, i32> f) mut { GmMade<T> m = new GmMade<T>(mut a, f); return m.r; }
    i32 loop(Func<mut T, i32> f) mut {
        i32 s = 0;
        for (mut T x : mut v) { s += Gm::outer(mut x, f); }
        return s;
    }
}""",
    # Ergebnis eines Aufrufs hinter as (both-as-temporary-lost)
    "As": """class AsA {
public:
    i64 k = 1;
    virtual i64 n() { return 1; }
    destructor() { print("~A"); }
}

class AsB : AsA {
public:
    Nt p = new Nt("in");
    override i64 n() { return 2; }
    i64 m() { return 3; }
    string? w(bool b) { return b ? "w" : null; }
    destructor() { print("~B"); }
}

class As {
public:
    static AsA make(bool b) {
        if (b) { return new AsB(); }
        return new AsA();
    }
    static shared AsA share(bool b) { return As::make(b); }
    static string show(AsB? b) { return b == null ? "null" : b.m().toString(); }
    static string keep(shared AsB? b) { return b == null ? "null" : b.m().toString(); }
}""",
    # ein Destruktor, der wirft; ein Wert, der dabei schon entstanden ist
    "Bad": """class Bad {
public:
    i64 k = 1;
    Nt make(string n) { return new Nt(n); }
    string text(string n) { return n + k.toString(); }
    (Nt, i64) pair(string n) { return (new Nt(n), 2); }
    shared Nt share(string n) { return new Nt(n); }
    destructor() { print("~Bad"); throw new Exception("bad end"); }
}""",
    # ein Objekt, dessen Destruktor ein geliehenes ändert (cgen-locks-before-variables)
    "Lk": """class LkN {
public:
    i64 k;
    constructor(i64 k) { this.k = k; }
}

enum LkE { Obj(LkN n), Two(LkN n, i64 k), Nil }

class LkK {
public:
    LkE e = LkE::Obj(new LkN(4));
    (LkE, i64) te = (LkE::Two(new LkN(5), 6), 7);
    void clear() mut { e = LkE::Nil; te = (LkE::Nil, 0); }
    i64[] items = [1, 2, 3];
    string s = "s" + "t";
    (i64, i64) t = (1, 2);
    Nt b = new Nt("lk");
}

class LkD {
    shared LkK k;
    i64 what;
public:
    constructor(shared LkK k, i64 what) { this.k = k; this.what = what; }
    destructor() {
        print("~LkD " + what.toString());
        if (what == 0) { k.items.push(9); } else if (what == 1) { k.s = k.s + "!"; } else { k.t.0 = 7; }
        print("changed");
    }
}

class Lk {
public:
    static i64 use(Slice<i64> s, LkD d, i64 n) { print("in"); return s.length + n; }
    static i64 text(string s, LkD d, i64 n) { print("in"); return s.length + n; }
    static i64 whole(LkK k, LkD d, i64 n) { print("in"); return k.items.length + n; }
    static i64 give(Slice<i64> s, own LkD d, i64 n) { print("in"); return s.length + n; }
}""",
    # Aufrufe ohne Ende (cgen-/vmexec-refused-call-arguments)
    "Dp": """class DpCount {
public:
    i64 alive = 0;
    void change(i64 by) mut { alive = alive + by; }
}

class DpR {
    shared DpCount count;
public:
    constructor(shared DpCount count) { this.count = count; count.change(1); }
    destructor() { count.change(-1); }
}

class DpNode {
    DpNode? next = null;
public:
    constructor(own DpR r) { next = new DpNode(r); }
}

class DpPair {
    DpPair? next = null;
public:
    constructor(string s, own DpR r, own (DpR, i64)? t) { next = new DpPair(s, r, t); }
}

class DpBase {
public:
    virtual i64 go(own DpR r, i64 n) { return go(r, n + 1) + 1; }
}

class DpSub : DpBase {
public:
    override i64 go(own DpR r, i64 n) { return go(r, n + 1) + 2; }
}

class Dp {
public:
    static i64 deep(own DpR r, i64 n) { return Dp::deep(r, n + 1) + 1; }
    static i64 more(string s, own DpR r, own DpR[] v, i64 n) { return Dp::more(Fm::txt("x", n % 10), r, v, n + 1) + 1; }
    static i64 tuple(own (DpR, string) t, i64 n) { return Dp::tuple(t, n + 1) + 1; }
    static i64 held(shared DpR r, i64 n) { return Dp::held(r, n + 1) + 1; }
    static i64 any<T>(own T r, i64 n) { return Dp::any(r, n + 1) + 1; }
    static i64 by(own DpR r, Func<own DpR, i64> f) { return f(r); }
    static i64 value(own DpR r, i64 n) { return Dp::by(r, (own DpR q) => Dp::value(q, n + 1)) + 1; }
}""",
    # ein Vergleich, der das eigene Objekt über einen zweiten Verweis leert (cgen-dispatcher-no-lend)
    "Cm": """class CmP {
    import Comparable<CmP>;
    import Hashable;
    string[] parts = [];
    weak CmP? me = null;
    bool calm = false;
public:
    constructor(i64 n) {
        for (i64 i = 0; i < 3; i++) { parts.push("part number " + (n * 10 + i).toString()); }
    }
    static shared CmP make(i64 n, bool calm) {
        shared CmP p = new CmP(n);
        shared CmP q = p;
        p.link(q, calm);
        return p;
    }
    void link(shared CmP p, bool calm) mut { me = p; this.calm = calm; }
    void clear() mut { parts.clear(); }
    string joined() {
        string t = "";
        for (string s : parts) {
            shared CmP? other = me?.lock();
            if (other != null && !calm) { other.clear(); }
            t += s;
        }
        return t;
    }
    override bool equals(CmP o) { return joined() == o.joined(); }
    override i64 hash() { return joined().length; }
    override i32 compareTo(CmP o) {
        string a = joined();
        string b = o.joined();
        return a < b ? -1 : a > b ? 1 : 0;
    }
}

class CmH<T : Comparable<T> & Hashable> {
    T[] items = [];
public:
    void put(own T x) mut { items.push(x); }
    nodiscard bool same(i64 i, i64 j) { return items[i].equals(items[j]); }
    nodiscard bool eq(i64 i, i64 j) { return items[i] == items[j]; }
    nodiscard bool less(i64 i, i64 j) { return items[i] < items[j]; }
    nodiscard i32 order(i64 i, i64 j) { return items[i].compareTo(items[j]); }
    nodiscard i64 code(i64 i) { return items[i].hash(); }
    nodiscard bool given(T x, i64 i) { return x.equals(items[i]); }
}""",
    # ein Vektor in einem geteilten Objekt, den ein Rückruf über den zweiten Halter ändert
    # (both-builtin-receiver-lock, both-path-lock, both-range-lock)
    "Sv": """class SvI {
    import Equatable<SvI>;
    import Comparable<SvI>;
public:
    i64 n;
    weak SvH? holder = null;
    constructor(i64 n) { this.n = n; }
    void touch() { shared SvH? h = holder?.lock(); h?.change(); }
    nodiscard override bool equals(SvI o) { touch(); return n == o.n; }
    override i32 compareTo(SvI o) { touch(); return n < o.n ? -1 : n > o.n ? 1 : 0; }
}

class SvH {
public:
    SvI[] items = [new SvI(3), new SvI(1), new SvI(2)];
    SvI[][] rows = [[new SvI(5), new SvI(4)]];
    i64 what;
    i64 calls = 0;
    constructor(i64 what) { this.what = what; }
    void change() mut {
        calls++;
        print("change " + what.toString());
        if (what == 0) { items.clear(); } else if (what == 1) { items.push(new SvI(9)); } else if (what == 2) { rows.clear(); }
        else if (what == 3) { items = []; } else if (what == 4) { discard items.pop(); }
    }
    i64 changed(i64 r) mut { change(); return r; }
    SvI drop() mut { change(); return new SvI(4); }
    void link(shared SvH me) mut {
        for (mut SvI x : mut items) { x.holder = me; }
        for (mut SvI x : mut rows[0]) { x.holder = me; }
    }
    static i64 len(Slice<SvI> s, i64 k) { return s.length + k; }
}

class SvO {
public:
    shared SvH box;
    constructor(shared SvH box) { this.box = box; }
    shared SvH get() { return box; }
}""",
    # geteilte Tupel aus Aufrufen (cgen-same-temp-leak, cgen-shared-result-place-leak)
    "St": """class StH {
    shared (Nt, i64) t;
    shared Nt o;
public:
    constructor(shared (Nt, i64) t, shared Nt o) { this.t = t; this.o = o; }
    shared (Nt, i64) get() { return t; }
    shared Nt part() { return o; }
    shared Nt? maybe(bool b) { return b ? o : null; }
    static shared (Nt, i64) make(string n) { return (new Nt(n), 1); }
}""",
    # ein kopierbares Tupel mit einem geteilten Teil (cgen-/vml-copyable-tuple-moved)
    "Ct2": """class CtKeep<T : Copyable> {
public:
    T a;
    T b;
    constructor(T v) { a = v; b = v; }
}

class CtTwo {
public:
    (shared Nt, i64) p;
    (shared Nt, i64) q;
    constructor((shared Nt, i64) v) { p = v; q = v; q.1 = q.1 + 100; }
    static i64 own1(own (shared Nt, i64) x) { x.1 = x.1 + 1; return x.0.k + x.1; }
    static (shared Nt, i64) back((shared Nt, i64) x) { return x; }
}""",
    # ein Objekt, dessen Behälter und Texte ein Aufruf ersetzt (cgen-/vml-container-replaced, -index-base-again,
    # cgen-strview-across-call, cgen-callvalue-no-hold, cgen-strparam-shared-place)
    "To": """class ToW {
public:
    i64[] a = [10, 20, 30];
    f64[] d = [1.5, 2.5, 3.5];
    string[] ss = ["a" + "b", "c" + "d"];
    string s = "e" + "f";
    (i64, string)[] ts = [(1, "p" + "p"), (2, "q" + "q")];
    i64[][] rows = [[1, 2], [3, 4]];
    Nt part = new Nt("w0");
    i64 n = 0;
    i64 renew(i64 r) mut {
        n++;
        a = [n, n + 1, n + 2];
        d = [0.5, 0.25, 0.125];
        ss = ["n" + n.toString(), "m" + n.toString()];
        s = "r" + n.toString();
        ts = [(n, "u" + n.toString()), (n + 1, "v")];
        rows = [[n, 0], [0, n]];
        part = new Nt("w" + n.toString());
        return r;
    }
    string text(string r) mut { discard renew(0); return r + "x"; }
    f64 half() mut { discard renew(0); return 1.0; }
    i64 grow() mut { a.push(n); n++; return a.length; }
    (i64, i64) two(i64 r) mut { return (renew(r), r + 1); }
}

class To {
public:
    static i64 renew(mut ToW w, i64 r) { return w.renew(r); }
    static string text(mut ToW w, string r) { return w.text(r); }
    static string late(string x, shared ToW w) { discard w.renew(0); return x + "!"; }
    static string after(string x, Func<void> f) { f(); return x + "!"; }
    static T same<T : Copyable>(T x, shared ToW w) { discard w.renew(0); T y = x; return y; }
    static own Func<string, string, string> joiner() { return own (string x, string y) => x + y; }
    static own Func<i64, i64> adder(i64 k) { return own (i64 n) => n + k; }
}

class ToB {
public:
    i64 b = 1;
    constructor(mut i64 x) { x = x + 5; }
    constructor(mut i64 x, mut string s) { x = x + 7; s = s + "b"; b = x; }
}

class ToD : ToB {
public:
    i64 seen;
    constructor(mut i64 y) : base(mut y) { seen = y; }
    constructor(mut i64 y, mut string s) : base(mut y, mut s) { seen = y; s = s + "d"; }
}

class ToL {
    weak Nt? t = null;
public:
    void link(shared Nt n) mut { t = n; }
    weak Nt? get() { return t; }
    static weak Nt find(shared Nt n) { return n; }
}""",
    # Tupel-Literale aus Zahlen als geliehene Argumente (cgen-tuple-view-int-addr)
    "Tl": """class TlP {
public:
    i16 a;
    (ui64, ui8) t;
    constructor(i16 a, (ui64, ui8) t) { this.a = a; this.t = t; }
}

class TlT {
public:
    i64 n;
    (i32, i64, ui16) t;
    (i8, ui8) u;
    constructor(i64 n, (i32, i64, ui16) t, (i8, ui8) u) { this.n = n; this.t = t; this.u = u; }
    void put((i64, i64, bool) p) mut { n = p.0 + p.1; print(p.0.toString() + " " + p.1.toString() + " " + p.2.toString()); }
    void show() { print(n.toString() + " " + t.0.toString() + " " + t.1.toString() + " " + t.2.toString() + " " + u.0.toString() + " " + u.1.toString()); }
}

class Tl {
public:
    static (ui64, ui8) same((ui64, ui8) t) { return t; }
    static f64 sum((f64, i64, bool) t, (i64, f64) u) { return t.0 + cast<f64>(t.1 + u.0) + u.1 + (t.2 ? 1.0 : 0.0); }
    static i64 add((i64, i64) t) { return t.0 + t.1; }
    static (i64, i64) swap((i64, i64) t) { return (t.1, t.0); }
}""",
    # nullbare Variablen, deren Wert bekannt ist (cgen-narrowed-mut-null)
    "Bx": """class BxN {
    i64 n;
public:
    constructor(i64 n) { this.n = n; }
    void inc() mut { n++; }
    i64 get() { return n; }
    i64 run(Func<void> f) mut { f(); n++; return n; }
    void look(Func<void> f) { f(); }
}

enum BxE { One(shared BxN b), Two(shared BxN b, i64 k), None }

class BxP {
public:
    (Nt, i64) p = (new Nt("f1"), 2);
    f64 w = 0.5;
}

class Bx {
public:
    static i64 add(mut i64 x, i64 d) { x += d; return x; }
    static i64 pair(i64 a, i64 b) { return a * 100 + b; }
}
""",
    "Wn": """enum WnZ { I(i32 x), L(i64 x), F(f64 x), G(f32 x) }

class WnF {
public:
    i32 i = 1;
    i64 l = 1;
    f64 f = 1.0;
    f32 g = 1.0;
}

class Wn {
public:
    static string square(WnZ z) {
        switch (z) {
            case WnZ::I(x): return (x * x).toString();
            case WnZ::L(x): return (x * x).toString();
            case WnZ::F(x): return (x * x).toString();
            case WnZ::G(x): return (x * x).toString();
        }
    }
    static string i(i32 x) { return (x * x).toString(); }
    static string l(i64 x) { return (x * x).toString(); }
    static string f(f64 x) { return (x * x).toString(); }
    static string g(f32 x) { return (x * x).toString(); }
}
""",
    "Nw": """class Nw {
public:
    static void set<T : Copyable>(mut T? x, T? to) { x = to; }
    static T? back<T : Copyable>(mut T? x, T? to) { T? old = x; x = to; return old; }
    static void text(mut string? x, string? to) { x = to; }
    static void num(mut i64? x, i64? to) { x = to; }
}""",
    # Orte, die ein Aufruf liefert (cgen-kept-call-slot, cgen-/vml-replace-take-call-place)
    "Cs": """class CsH {
public:
    (Nt, i64) p = (new Nt("cs"), 2);
    (i64, string) q = (3, "q" + "r");
    Map<i64, (Nt, i64)> m = new Map<i64, (Nt, i64)>();
    Map<string, (i64, string)> t = new Map<string, (i64, string)>();
    constructor() { m.put(1, (new Nt("m1"), 1)); t.put("k", (5, "t" + "5")); mi.put(1, 3); ms.put(1, "m" + "s"); }
    ref mut (Nt, i64) at(i64 k) mut { print("at " + k.toString()); return mut p; }
    ref mut (i64, string) qt() mut { return mut q; }
    i64 n = 10;
    f64 f = 1.5;
    bool b = true;
    string s = "s" + "s";
    i64? o = 4;
    string? z = "z" + "z";
    ref mut i64 nt() mut { return mut n; }
    ref mut f64 ft() mut { return mut f; }
    ref mut bool bt() mut { return mut b; }
    ref mut string st() mut { return mut s; }
    ref mut i64? ot() mut { return mut o; }
    ref mut string? zt() mut { return mut z; }
    Map<i64, i64> mi = new Map<i64, i64>();
    Map<i64, string> ms = new Map<i64, string>();
    i64[] v = [1, 2, 3];
    ref mut i64 vt(i64 k) mut { return mut v[k]; }
    void more() {
        print(n.toString() + f.toString() + b.toString() + s + Fm::so(o) + Fm::ss(z) + v[0].toString() + v[1].toString());
        ref i64? x = mi.get(1);
        ref string? y = ms.get(1);
        if (x != null && y != null) { print(x.toString() + y); }
    }
    void show() {
        ref (Nt, i64)? a = m.get(1);
        ref (i64, string)? b = t.get("k");
        if (a != null && b != null) {
            print(p.0.n + p.0.k.toString() + p.1.toString() + q.0.toString() + q.1 + " " + a.0.n + a.0.k.toString() + a.1.toString() + " " + b.0.toString() + b.1);
        }
    }
}""",
    # Behälter in einem Objekt (both-target-before-failing-rhs)
    "Tf": """class TfK {
public:
    i64[] ns = [1, 2, 3];
    i32[] nt = [1, 2, 3];
}""",
    # Schlüssel in geteilten Tupeln (cgen-dispatcher-shared-value)
    "Ky": """class Ky {
    import Comparable<Ky>;
    import Hashable;
public:
    string name;
    constructor(string name) { this.name = name; }
    destructor() { print("~" + name); }
    nodiscard override bool equals(Ky o) { return name == o.name; }
    nodiscard override i64 hash() { return name.length; }
    nodiscard override i32 compareTo(Ky o) { return name < o.name ? -1 : name > o.name ? 1 : 0; }
}""",
    # Ergebnisse vom Typ ref T (cgen-borrowed-result-owned, vml-null-result-no-place)
    "Rf": """class RfBox<T : Copyable> {
    T v;
public:
    constructor(own T v) { this.v = v; }
    ref T get() { return v; }
    ref T again() { return get(); }
    ref mut T place() mut { return mut v; }
    ref mut T far() mut { return mut place(); }
    T swapIn(own T n) mut { T old = get(); v = n; return old; }
    T[] three() { return [get(), get(), get()]; }
    T kept() { return get(); }
    (T, i64) pair() { return (get(), 1); }
    void both(Func<mut T, void> f) mut { f(mut place()); f(mut v); }
}

class RfCell<T> {
public:
    T v;
    constructor(own T v) { this.v = v; }
    ref mut T at() mut { return mut v; }
    ref mut T again() mut { return mut at(); }
    void both(Func<mut T, void> f) mut { f(mut at()); f(mut v); }
}

enum RfE { Full(Nt b, i64 k), Empty }

class Rf {
public:
    static string show(Nt? b) { return b?.k.toString() ?? "null"; }
    static void up(mut Nt? b) { if (b != null) { b.k += 10; } else { print("nothing"); } }
    static string showE(RfE e) { switch (e) { case RfE::Full(b, k): return b.n + " " + k.toString(); case RfE::Empty: return "empty"; } }
    static void gen<T>(mut T x, Func<mut T, void> f) { f(mut x); }
}""",
    "Ch": """class ChF {
public:
    string n;
    constructor(string n) { this.n = n; }
    destructor() { print("~" + n); }
}

class ChE : Exception {
public:
    constructor(string m) : base(m) { }
    destructor() { print("~ChE"); }
}""",
    # Funktionswerte in Feldern und Tupeln, auch hinter ?. (both-safe-function-value, both-field-function-value)
    "Fv": """class FvIn {
public:
    Func<i64, i64> f = own (i64 x) => x;
    (Func<i64, i64>, i64) t = (own (i64 x) => x * 10, 2);
    (Func<i64>, i64) z = (own () => 9, 1);
}

class Fv {
public:
    FvIn b = new FvIn();
    i64[] nums = [3, 4, 5];
    string[] words = ["ab", "cd"];
    i64 count = 1;
    Func<i64, i64> g = own (i64 x) => x + 1;
    Func<i64, void> show = own (i64 x) => { print("show " + x.toString()); };
    Func<mut i64, void> up = own (mut i64 x) => { x += 10; };
    Func<mut string, i64, i64> add = own (mut string s, i64 n) => { s = s + "+"; return n + s.length; };
    Func<own Nt, i64> eat = own (own Nt b) => b.k;
    Func<mut Nt, void> grow = own (mut Nt b) => { b.k = b.k * 2; };
    static Fv? get(bool b) { return b ? new Fv() : null; }
    static shared Fv? share(bool b) { return Fv::get(b); }
    static (Func<i64>, i64) make(i64 n) { return (own () => n, 0); }
    void viaThis(mut i64 y) { up(mut y); this.up(mut y); }
}""",
    # mehrere Konstruktoren auf einer Zeile (vml-ctor-by-line)
    "Ct": """class CtA { public: i64 k; constructor(i64 x) { k = x; } constructor(own CtA x) { k = x.k + 10; } constructor(string x) { k = x.length; } constructor(f64 x, i64 y) { k = y + 1000; } }

class CtG<T> { public: string s; constructor(own T x) { s = "T"; } constructor(own T[] x) { s = "T[" + x.length.toString() + "]"; } constructor(own T x, i64 y) { s = "T," + y.toString(); } }

class CtB : CtA { public: constructor(string x) : base(x) { k++; } constructor(i64 x) : base(new CtA(x)) { k--; } }""",
    # Lambdas und Ketten in den Argumenten von base(…) (vml-base-args-no-cells)
    "Ba": """class BaA {
public:
    i64 r = 0;
    constructor(Func<i64> f) { r = f(); }
    constructor(Func<i64> f, i64 more) { r = f() + more; }
}

class BaB : BaA {
public:
    constructor(i64 n, own i64[] w) : base(() => n + w.length) { print(n.toString() + " " + w.length.toString()); }
}

class BaC : BaA {
public:
    constructor(mut i64 n, mut string s) : base(() => { n = 9; s = s + "x"; return n; }, 100) {
        print(n.toString() + s);
        n++;
        Fm::run(() => { n = n * 2; s = s + "y"; });
    }
}

class BaD : BaA {
public:
    string t = "";
    constructor(string s) : base(() => s.length) { t = s + r.toString(); }
}

class BaE : BaA {
public:
    constructor(i64[] a, i64 least) : base(() => a.seq().filter((i64 x) => x >= least).count()) { print("least " + least.toString()); }
}""",
    # Argumente für überladene Methoden und Konstruktoren (M69)
    "Ov": """class OvA {
public:
    string n;
    constructor(string n) { this.n = n; }
    virtual string who() { return "A" + n; }
    destructor() { print("~" + n); }
}

class OvB : OvA {
public:
    constructor(string n) : base(n) { }
    override string who() { return "B" + n; }
}

class OvC : OvB {
public:
    constructor(string n) : base(n) { }
    override string who() { return "C" + n; }
}""",
    # eine Bindung aus case als eigener Wert, auch im Lambda (both-case-binding-set, vml-case-binding-no-cell)
    "Cb": """enum CbE {
    One(i64 a, string b),
    Two(shared Nt x, (shared Nt, i64) y),
    Three(i64? n, Cl c),
    Four(shared (i64, i64) p),
    Five((i64, string) t, f64 d),
    Six(i32 i, bool f)
}

class Cb {
public:
    static void inc(mut i64 x) { x++; }
    static void set(mut shared Nt x, string n) { x = new Nt(n); }
    static void clear(mut i64? x) { x = null; }
    static void show(CbE e) {
        switch (e) {
            case CbE::One(a, b): print("1 " + a.toString() + b);
            case CbE::Two(x, y): print("2 " + x.n + " " + y.0.n + " " + y.1.toString());
            case CbE::Three(n, c): print("3 " + Fm::so(n) + " " + Fm::sc(c));
            case CbE::Four(p): print("4 " + p.0.toString() + " " + p.1.toString());
            case CbE::Five(t, d): print("5 " + t.0.toString() + t.1 + d.toString());
            case CbE::Six(i, f): print("6 " + i.toString() + f.toString());
        }
    }
}""",
    # zwei mut-Argumente in einem Tupel (cgen-tuple-elements-as-arguments, cgen-mut-text-in-tuple-leak)
    "Tm": """class TmSum {
public:
    i64 s;
    constructor(mut i64 a, mut i64 b) { a = a + 1; b = b * 2; s = a + b; }
}

class Tm {
public:
    static void two(mut i64 a, mut i64 b) { a = a + 1; b = b * 2; }
    void both(mut i64 a, mut i64 b) { a = a + 1; b = b * 2; }
    static void texts(mut string a, mut string b) { a = a + "!"; b = b + "?"; }
    static void mixed(mut string a, mut i64 b, mut f64 c) { a = a + "+"; b = b * 2; c = c + 0.5; }
    static i64 one(mut i64 a, i64 b) { a = a + b; return a * b; }
    static i64 inc(mut i64 a) { a = a + 1; return a; }
    static string more(mut string a) { a = a + "m"; return "y"; }
}""",
    # Schleife über einen Typ-Parameter in allgemeinem Code (cgen-iterable-type-parameter)
    "Ip": """class IpRange {
    import MutIterable<i64, i64>;
public:
    i64[] v;
    constructor(own i64[] v) { this.v = v; }
    i64 begin() { return 0; }
    bool done(i64 cursor) { return cursor >= v.length; }
    i64 next(i64 cursor) { return cursor + 1; }
    ref i64 at(i64 cursor) { return v[cursor]; }
    ref mut i64 atMut(i64 cursor) mut { return mut v[cursor]; }
}

abstract class IpBase {
public:
    abstract i64 sum<C : Iterable<i64, i64>>(C c);
    abstract void bump<C : MutIterable<i64, i64>>(mut C c, i64 by);
    virtual string all<T, C : Iterable<T, i64>>(C c, Func<T, string> f) {
        string s = "";
        for (T x : c) { s += " " + f(x); }
        return s;
    }
}

class IpOne : IpBase {
public:
    override i64 sum<C : Iterable<i64, i64>>(C c) { i64 s = 0; for (i64 x : c) { s += x; } return s; }
    override void bump<C : MutIterable<i64, i64>>(mut C c, i64 by) { for (mut i64 x : mut c) { x += by; } }
}

class IpTwo : IpOne {
public:
    override i64 sum<C : Iterable<i64, i64>>(C c) { i64 s = 0; for (i64 x : c) { if (x > 5) { break; } s = s * 2 + x; } return s; }
    override string all<T, C : Iterable<T, i64>>(C c, Func<T, string> f) {
        string s = "";
        for (T x : c) { if (s != "") { s += ","; } s += f(x); }
        return s;
    }
}""",
    "Wd": """class Wd {
public:
    static f64 half(f64 x) { return x / 2.0; }
    static f64 call(Func<f64> f) { return f(); }
    static string quarter(f64? x) { return x == null ? "null" : (x / 4.0).toString(); }
    static bool in(f64 x) { return x >= 0 && x <= 100; }
    static bool test(f64 x, Func<f64, bool> f) { return f(x); }
    static string order(i32 n, f32 x) {
        string s = "";
        if (n > x) { s = s + "gt "; }
        if (n >= x) { s = s + "ge "; }
        if (n == x) { s = s + "eq "; }
        if (n != x) { s = s + "ne "; }
        if (x < n) { s = s + "lt "; }
        if (x <= n) { s = s + "le "; }
        return s;
    }
}""",
    # Objekte derselben Klasse mit verschiedenen Typargumenten (bytert-plain-new-type-arguments)
    "Sb": """class SbAny {
public:
    virtual i64 kind() { return 0; }
}

class SbOf<T : Copyable> : SbAny {
public:
    T v;
    constructor(T v) { this.v = v; }
    override i64 kind() { return 1; }
    bool has(SbAny o) { ref SbOf<T>? b = o as SbOf<T>; return b != null; }
    SbOf<T> next(T x) { return new SbOf<T>(x); }
}""",
    # der Verweis, den eine Anweisung hält (both-held-reference-ends-early)
    "Hd": """class Held {
public:
    i64 v;
    constructor(Nt b) { v = b.get(); }
}

class HdIn {
public:
    shared Nt b = new Nt("inner");
    destructor() { print("~HdIn"); }
}

class Hd {
public:
    shared Nt h = new Nt("old");
    shared Nt[] v = [new Nt("elem")];
    shared HdIn q = new HdIn();
    (shared Nt, i64) t = (new Nt("part"), 1);
    shared Nt o = new Nt("o");
    bool yes = true;
    i64 drop(i64 which, string n) mut {
        if (which == 0) { h = new Nt(n); }
        if (which == 1) { v[0] = new Nt(n); }
        if (which == 2) { v.clear(); v.push(new Nt(n)); }
        if (which == 3) { q = new HdIn(); q.b = new Nt(n); }
        if (which == 4) { t.0 = new Nt(n); }
        print("replaced");
        return 1;
    }
    static i64 sum(i64 a, i64 b) { print("sum"); return a + b; }
    static i64 use(Nt b) { return b.get(); }
    static i64 two(Nt b, Nt c) { return b.get() + c.k - 1; }
}""",
}


class Gen:
    def __init__(self, seed):
        self.rng = random.Random(seed * 6151 + 29)
        self.more = random.Random(seed * 7919 + 69)
        self.used = collections.Counter()
        self.pre = {"Fm"}
        self.usings = set()
        self.decls = []
        self.count = 0
        self.tag = "s"

    # ------------------------------------------------------------ helpers

    def r(self, a, b):
        return self.rng.randint(a, b)

    def chance(self, p):
        return self.rng.random() < p

    def pick(self, *items):
        return self.rng.choice(items)

    def need(self, *names):
        for n in names:
            (self.usings if n in USING else self.pre).add(n)

    def fresh(self, p):
        self.count += 1
        return f"{p}_{self.count}"

    def out(self, expr):
        return f'print("{self.tag} " + {expr});'

    def indent(self, lines):
        return ["    " + x for x in lines]

    def cl(self):
        return self.pick("Cl::Red", "Cl::Green", "Cl::Blue")

    def txt(self):
        """A text the program builds at run time: its memory belongs to the value."""
        return f'Fm::txt("{self.pick("a", "bc", "x", "né")}", {self.r(0, 99)})'

    TYPES = {
        # Typ: (Wert, Änderung an q, Anzeige von {x})
        "i64": (lambda g: str(g.r(1, 9)), ("q += 3;", "q = q * 2;", "q++;"), "{x}.toString()"),
        "i32": (lambda g: str(g.r(1, 9)), ("q += 3;", "q = q * 2;", "q++;"), "{x}.toString()"),
        "i16": (lambda g: str(g.r(1, 9)), ("q++;", "q += 3;"), "{x}.toString()"),
        "ui8": (lambda g: str(g.r(1, 9)), ("q++;", "q += 3;"), "{x}.toString()"),
        "ui32": (lambda g: str(g.r(1, 9)), ("q++;", "q = q * 2;"), "{x}.toString()"),
        "f64": (lambda g: f"{g.r(1, 9)}.5", ("q = q * 2.0;", "q += 0.25;"), "{x}.toString()"),
        "f32": (lambda g: f"{g.r(1, 9)}.5", ("q = q * 2.0;", "q += 0.25;"), "{x}.toString()"),
        "bool": (lambda g: g.pick("true", "false"), ("q = !q;",), "{x}.toString()"),
        "char": (lambda g: g.pick("'a'", "'z'"), ("q = 'b';",), "{x}.toString()"),
        "string": (lambda g: g.txt(), ('q = q + "+";', 'q += "+";', 'q = "new" + q;'), "{x}"),
        "Cl": (lambda g: g.cl(), ("q = Cl::Blue;",), "Fm::sc({x})"),
        "(i64, string)": (lambda g: f"({g.r(1, 9)}, {g.txt()})", ('q.0 += 5; q.1 = q.1 + "+";', "q.0++;", 'q.1 += "+";'),
                          "{x}.0.toString() + {x}.1"),
        "(i32, i32)": (lambda g: f"({g.r(1, 9)}, {g.r(1, 9)})", ("q.0 += 5;", "q.1++;", "(q.0, q.1) = (q.1, q.0);"),
                       "{x}.0.toString() + \",\" + {x}.1.toString()"),
        "(i64, string)?": (lambda g: g.pick("null", f"({g.r(1, 9)}, {g.txt()})"), ("q = null;", 'q = (7, "s" + "t");'), "Fm::st({x})"),
        "i64?": (lambda g: g.pick("null", str(g.r(1, 9))), ("q = null;", "q = 7;"), "Fm::so({x})"),
        "string?": (lambda g: g.pick("null", g.txt()), ("q = null;", 'q = "set" + "1";'), "Fm::ss({x})"),
        "shared Nt": (lambda g: f'new Nt("{g.pick("p", "q")}{g.r(0, 9)}")', ("q.k++;", 'q = new Nt("r");', "q.bump();"),
                      "{x}.n + {x}.k.toString()"),
        "shared (i64, i64)": (lambda g: f"({g.r(1, 9)}, {g.r(1, 9)})", ("q.0 += 5;", "q = (8, 9);"),
                              "{x}.0.toString() + \",\" + {x}.1.toString()"),
        "(shared Nt, i64)": (lambda g: f'(new Nt("t{g.r(0, 9)}"), {g.r(1, 9)})', ("q.1++;", 'q.0 = new Nt("u");', "q.0.k += 2;"),
                             "{x}.0.n + {x}.0.k.toString() + \",\" + {x}.1.toString()"),
    }

    def ty(self, *names):
        """(type, value, statement that changes q, display of a place)"""
        name = self.pick(*(names or tuple(self.TYPES)))
        value, changes, show = self.TYPES[name]
        return name, value(self), self.pick(*changes), lambda x: show.replace("{x}", x)

    # ------------------------------------------------------------ blocks

    def blk_generic_mut(self):
        """mut T passed on by generic code (R-8.19/af), also captured by a lambda in it (R-8.19)."""
        self.need("Gm")
        t, v, change, show = self.ty()
        x, f = self.fresh("x"), self.fresh("f")
        lam = f"(mut {t} q) => {{ {change} return {self.r(1, 9)}; }}"
        out = []
        if self.chance(0.5):
            out.append(f"Func<mut {t}, i32> {f} = own {lam};")
            lam = f
        out.append(f"{t} {x} = {v};")
        if t.endswith("?") and self.chance(0.6):
            # hier als T bekannt, der Ort hat den Typ T? (cgen-narrowed-mut-null)
            t0 = t[:-1]
            out.append(f"{x} = {self.pick(*[self.ty(t0)[1] for _ in range(2)])};")
        r = self.fresh("r")
        out.append(f"i32 {r} = 0;")
        for _ in range(self.r(2, 4)):
            w = self.r(0, 15)
            if w < 7:
                out.append(f"{r} = " + self.pick(f"Gm::inner(mut {x}, {lam})", f"Gm::outer(mut {x}, {lam})",
                                                 f"Gm::dynamic(mut {x}, new GmSub(), {lam})", f"Gm::made(mut {x}, {lam})",
                                                 f"Gm::plain(mut {x}, {lam})", f"new Gm().method(mut {x}, {lam})") + ";")
                out.append(self.out(f'{r}.toString() + " " + {show(x)}'))
            elif w < 8:
                out.append(f"Gm::param(mut {x}, {lam});")
                out.append(self.out(show(x)))
            elif w < 10:
                y = self.fresh("y")
                out.append(f"{t} {y} = " + self.pick(f"Gm::inside({x}, {lam});", f"Gm::both({x}, {lam});"))
                out.append(self.out(f'{show(x)} + " " + {show(y)}'))
            elif w < 12:
                a = self.fresh("v")
                out.append(f"{t}[] {a} = [{v}, {x}];")
                out.append(f"{r} = " + self.pick(f"Gm::loop(mut {a}, {lam});", f"Gm::borrow(mut {a}, {lam});",
                                                 f"Gm::outer(mut {a}[1], {lam});"))
                out.append(self.out(f'{r}.toString() + " " + {show(a + "[0]")} + " " + {show(a + "[1]")}'))
            else:
                p = self.fresh("p")
                out.append(f"GmPlaces<{t}> {p} = new GmPlaces<{t}>({x});")
                for _ in range(self.r(1, 3)):
                    w2 = self.pick("field", "element", "part", "borrow", "method", "made", "loop")
                    out.append(f"{r} = {p}.{w2}({lam});")
                    out.append(self.out(f'{r}.toString() + " " + {show(p + ".a")} + " " + {show(p + ".v[0]")} + " " + {show(p + ".v[1]")}'
                                        f' + " " + {show(p + ".t.0")}'))
                if self.chance(0.4):
                    y = self.fresh("y")
                    out.append(f"{t} {y} = {p}.variable({x}, mut {r}, {lam});")
                    out.append(self.out(f'{r}.toString() + " " + {show(y)}'))
        return out

    def blk_as_temporary(self):
        """(f() as B) lends the result of the call until the statement ends."""
        self.need("As")
        out = []
        for _ in range(self.r(2, 4)):
            src = self.pick(f"As::make({self.pick('true', 'false')})", f"As::make({self.pick('true', 'false')})", f"As::share({self.pick('true', 'false')})")
            b = f"({src} as AsB)"
            w = self.r(0, 9)
            if w < 3:
                e = self.pick(f'({b}?.m().toString() ?? "null")', f'({b}?.m() ?? -1).toString()', f'({b}?.k ?? -1).toString()',
                              f'({b}?.p.n ?? "null")', f'({b}?.p.get() ?? -1).toString()', f'({b}?.w(true) ?? "null")')
                out.append(self.out(e))
            elif w == 3:
                out.append(f'if ({b} != null) {{ {self.out(chr(34) + "is B" + chr(34))} }} else {{ {self.out(chr(34) + "no B" + chr(34))} }}')
            elif w == 4 and "share" not in src:
                out.append(self.out(f'As::show({src} as AsB) + " " + As::show(As::make(true) as AsB)'))
            elif w == 5:
                y = self.fresh("b")
                s = f"As::share({self.pick('true', 'false')})"
                out.append(f"shared AsB? {y} = {s} as AsB;")
                out.append(self.out(f'({y}?.m() ?? -1).toString()'))
            elif w == 6:
                out.append(self.out(f'As::keep(As::share({self.pick("true", "false")}) as AsB)'))
            elif w == 7:
                y = self.fresh("i")
                out.append(f"i64 {y} = ({b}?.m() ?? 5) + ({b}?.n() ?? 6);")
                out.append(self.out(f"{y}.toString()"))
            elif w == 8:
                y = self.fresh("i")
                out += [f"i64 {y} = 0;", f"while (({b}?.m() ?? 3) + {y} < 5) {{ {y}++; {self.out(y + '.toString()')} }}"]
            else:
                out.append(self.out(f'Fm::val(() => {b}?.n() ?? -1).toString()'))
        return out

    def blk_builtin_search(self):
        """Built-in methods with a parameter T x and T = shared P: the reference ends with the call."""
        out = []
        a, b, c = self.fresh("a"), self.fresh("b"), self.fresh("v")
        out.append(f'shared Nt {a} = new Nt("p1");')
        out.append(f'(shared Nt, i64) {b} = (new Nt("p2"), 1);')
        kind = self.pick("vec", "arr", "slice")
        T = "shared Nt[3]" if kind == "arr" else "shared Nt[]"
        out.append(f"{T} {c} = [{a}, new Nt(\"p{self.r(1, 4)}\"), {self.pick(a, b + '.0')}];")
        v = c if kind != "slice" else f"{c}[{self.pick('0..2', '1..3', '1..')}]"
        for _ in range(self.r(2, 4)):
            x = self.pick(a, b + ".0", c + "[1]", f'new Nt("p{self.r(1, 4)}")')
            m = self.pick("contains", "indexOf", "lastIndexOf") if kind == "vec" else "lastIndexOf"
            if m == "contains":
                e = f"{v}.contains({x}).toString()"
            elif self.chance(0.3) and m == "indexOf":
                e = f"Fm::so({v}.indexOf({x}, 1))"
            else:
                e = f"Fm::so({v}.{m}({x}))"
            w = self.r(0, 3)
            if w == 0 and kind == "vec":
                out.append(f"discard {v}.contains({x});")
            elif w == 1 and kind == "vec":
                out.append(f"if ({v}.contains({x})) {{ {self.out(chr(34) + 'in' + chr(34))} }}")
            else:
                out.append(self.out(e))
        if kind != "arr":
            w = self.fresh("w")
            out += [f"weak Nt {w} = {c}[1];", f"discard {c}.contains({c}[1]);", f"{c}.clear();",
                    self.out(f"({w}.lock() == null).toString()")]
        return out

    def blk_case_binding(self):
        """A copyable binding of case is a variable with a value of its own (R-8.24/i), also in a lambda."""
        self.need("Cb")
        out = []
        e = self.fresh("e")
        nt = lambda: f'new Nt("c{self.r(0, 9)}")'
        k = self.r(0, 5)
        make = [f"CbE::One({self.r(0, 9)}, {self.txt()})", f"CbE::Two({nt()}, ({nt()}, {self.r(0, 9)}))",
                f"CbE::Three({self.pick('null', '4')}, {self.cl()})", f"CbE::Four(({self.r(0, 9)}, {self.r(0, 9)}))",
                f"CbE::Five(({self.r(0, 9)}, {self.txt()}), {self.r(0, 9)}.5)", f"CbE::Six({self.r(0, 9)}, {self.pick('true', 'false')})"][k]
        binds = [["a", "b"], ["x", "y"], ["n", "c"], ["p"], ["t", "d"], ["i", "f"]][k]
        ops = [
            ["a = 9;", "a++;", "a += 5;", "Cb::inc(mut a);", "{ ref mut string z = mut b; z = z + \"!\"; }", 'b = replace(mut b, b + "?") + b;',
             "Fm::run(() => { a++; b += \"l\"; });", "Fm::run(() => { print(a.toString() + b); });", "print([1, 2].seq().map((i64 q) => q * a).sum().toString());",
             "a = replace(mut a, 3) + a;"],
            ['Cb::set(mut x, "z1");', "y.0 = x;", "y.1 = 8;", "y.1++;", 'x = new Nt("z2");', "x.k++;", "y.0.k = 5;",
             "Fm::run(() => { x.bump(); y.1++; });", "discard replace(mut x, y.0);", "{ ref mut i64 z = mut y.1; z = z + 1; }"],
            ["Cb::clear(mut n);", "c = Cl::Blue;", "n = 11;", "discard take(mut n);", "Fm::run(() => { n = 3; c = Cl::Green; });",
             "discard replace(mut n, 12);"],
            ["p.1 = 5;", "{ ref mut i64 z = mut p.0; z = 7; }", "p = (3, 4);", "Cb::inc(mut p.0);", "Fm::run(() => { p.0 += 2; });", "p.0++;"],
            ["t.0++;", 't.1 += "+";', "d = d * 2.0;", "t = (1, \"n\" + \"o\");", "Fm::run(() => { t.0 = 4; d += 0.5; });", "Cb::inc(mut t.0);",
             "{ ref mut (i64, string) z = mut t; z.1 = z.1 + \"r\"; }"],
            ["i++;", "f = !f;", "i = i * 3;", "Fm::run(() => { i--; f = true; });", "i += 7;"],
        ][k]
        shows = ["a.toString() + b", 'x.n + x.k.toString() + " " + y.0.n + y.0.k.toString() + " " + y.1.toString()', 'Fm::so(n) + " " + Fm::sc(c)',
                 'p.0.toString() + " " + p.1.toString()', "t.0.toString() + t.1 + d.toString()", "i.toString() + f.toString()"][k]
        name = ["One", "Two", "Three", "Four", "Five", "Six"][k]
        out.append(f"CbE {e} = {make};")
        body = []
        # bindings that are values of their own: the branch may replace the subject (R-8.24/c)
        swap = self.pick(f"{e} = CbE::Six(1, true);", f"{e} = {make};") if k in (0, 5) else self.pick(*ops)
        for _ in range(self.r(2, 5)):
            body.append(swap if self.chance(0.25) else self.pick(*ops))
            if self.chance(0.4):
                body.append(self.out(shows))
        body.append(self.out(shows))
        out += [f"switch ({e}) {{", f"    case CbE::{name}({', '.join(binds)}):", *["        " + x for x in body],
                "    default:", f"        {self.out(chr(34) + 'other' + chr(34))}", "}", f"Cb::show({e});"]
        return out

    CHAINS = [
        ("i64", "sum", "{v}.seq().map((i64 q) => {{ {ch} return q; }}).sum()"),
        ("i64", "fold", "{v}.seq().fold({x}, (i64 a, i64 q) => a + q + {x})"),
        ("i64", "count", "{v}.seq().filter((i64 q) => {{ {ch} return q > 1; }}).count()"),
        ("f64", "sum", "{v}.seq().map((i64 q) => {{ {ch} return cast<f64>(q); }}).sum()"),
        ("string", "join", "{v}.seq().map((i64 q) => {{ {ch} return q.toString(); }}).join(\"{sep}\")"),
    ]

    def blk_compound_chain(self):
        """x op= chain reads x before the chain, even if a lambda in it changes x (R-8.20)."""
        out = []
        t, _, chain = self.pick(*self.CHAINS)
        v, x = self.fresh("v"), self.fresh("x")
        val = {"i64": str(self.r(1, 9)), "f64": "0.5", "string": self.txt()}[t]
        place = x
        kind = self.r(0, 3)
        out.append(f"i64[] {v} = [{', '.join(str(self.r(0, 5)) for _ in range(self.r(1, 3)))}];")
        if kind < 2:
            out.append(f"{t} {x} = {val};")
        elif kind == 2:
            out.append(f"{t}[] {x} = [{val}, {val}];")
            place = f"{x}[{self.r(0, 1)}]"
        else:
            out.append(f"({t}, i64) {x} = ({val}, 1);")
            place = x + ".0"
        ch = {"i64": self.pick(f"{place} = 50;", f"{place}++;", f"{place} += q;"), "f64": f"{place} = 9.0;",
              "string": self.pick(f'{place} = "Z" + "z";', f'{place} += "k";')}[t]
        op = {"i64": self.pick("+=", "-=", "*=", "="), "f64": self.pick("+=", "*=", "="), "string": self.pick("+=", "=")}[t]
        out.append(f"{place} {op} " + chain.format(v=v, x=place, ch=ch, sep=self.pick("", "-")) + ";")
        out.append(self.out(place if t == "string" else place + ".toString()"))
        return out

    def blk_field_function(self):
        """A function value in a field or tuple element, called with mut and own arguments, also behind ?."""
        self.need("Fv")
        out = []
        o, p, s, v = self.fresh("o"), self.fresh("p"), self.fresh("t"), self.fresh("v")
        out.append(f"{self.pick('', 'shared ')}Fv {o} = new Fv();")
        out += [f"Fv {o}c = new Fv();", f"i64 {p} = {self.r(0, 9)};", f"string {s} = {self.txt()};", f"i64[] {v} = [1, 2];"]
        for _ in range(self.r(2, 5)):
            w = self.r(0, 11)
            if w == 0:
                out.append(f"{o}.up(mut {self.pick(p, v + '[0]', v + '[1]', o + 'c.count')});")
            elif w == 1:
                out.append(f"{o}.viaThis(mut {p});")
            elif w == 2:
                out.append(self.out(f"({o}.add(mut {s}, 5) + {o}.add(mut {s}, {p})).toString()"))
            elif w == 3:
                b = self.fresh("b")
                out += [f'Nt {b} = new Nt("b");', f"{o}.grow(mut {b});", self.out(f"{o}.eat({b}).toString()")]
            elif w == 4:
                out.append(self.out(f'({o}.b.t.0({p}) + {o}.b.f({p}) + {o}.b.z.0() + Fv::make({p}).0()).toString()'))
            else:
                a = self.fresh("a")
                src = self.pick("Fv? {a} = Fv::get({b});", "shared Fv? {a} = Fv::share({b});")
                out.append(src.format(a=a, b=self.pick("true", "false")))
                for _ in range(self.r(1, 3)):
                    arg = f'Fm::say("noisy", {self.r(0, 9)})'
                    c = self.pick(f"{a}?.g({arg})", f"{a}?.b.f({arg})", f"{a}?.b.t.0({arg})", f"{a}?.b.z.0()")
                    if self.chance(0.2):
                        out.append(f"{a}?.show({arg});")
                    elif self.chance(0.5):
                        out.append(self.out(f"({c} ?? -1).toString()"))
                    else:
                        x = self.fresh("r")
                        out += [f"i64? {x} = {c};", self.out(f"Fm::so({x})")]
                # an index and a range behind ?. (F-34); the choice comes from what is there already, so that
                # the random numbers of the other blocks stay the same
                k = len(out)
                i = f'Fm::say("index", {k % 3})'
                j = f'Fm::say("text", {k % 2})'
                c = [f"{a}?.nums[{i}] ?? -1", f"{a}?.nums[{i}..].length ?? -1", f"{a}?.nums[..{i}].length ?? -1",
                     f"{a}?.words[{k % 2}].length ?? -1", f"{a}?.words[{j}][{j}] ?? '-'"][k % 5]
                out.append(self.out(f"({c}).toString()"))
            out.append(self.out(f'{p}.toString() + {s} + {v}[0].toString() + {v}[1].toString() + {o}c.count.toString()'))
        return out

    def held_place(self):
        return self.pick(("h", 0), ("h", 0), ("v[0]", 1), ("v[0]", 2), ("q.b", 3), ("t.0", 4))

    def held_use(self, pre, place):
        return self.pick(f"{pre}{place}.get()", f"{pre}{place}.get()", f"Hd::use({pre}{place})", f"new Held({pre}{place}).v",
                         f"copy({pre}{place}).get()", f"({pre}{place} == {pre}o ? 1 : 2)", f"({pre}yes ? {pre}{place} : {pre}o).get()",
                         f"Hd::two({pre}{place}, {pre}o)", f"{pre}{place}.k", f"{pre}{place}.n.length")

    def held_steps(self, pre, pre2, in_method):
        """The rest of the statement replaces the reference whose object the first part has used."""
        out = []
        for _ in range(self.r(2, 4)):
            place, which = self.held_place()
            name = self.fresh("new")
            use = self.held_use(pre, place)
            drop = f'{pre2}drop({which}, "{name}")'
            both = f"{use} + {drop}"
            x = self.fresh("x")
            w = self.r(0, 10)
            if w < 3:
                out += [f"i64 {x} = {both};", self.out(f"{x}.toString()")]
            elif w == 3:
                out += [f"i64 {x} = 1;", f"{x} {self.pick('=', '+=')} {both};", self.out(f"{x}.toString()")]
            elif w == 4:
                out.append(f"if ({both} == 2) {{ {self.out(chr(34) + 'two' + chr(34))} }}")
            elif w == 5:
                out += [f"i64 {x} = 0;", f"while ({both} > 0) {{", f"    {x}++;", "    " + self.out(f"{x}.toString()"), f"    if ({x} == 2) {{ break; }}", "}"]
            elif w == 6:
                out.append(self.out(f"Hd::sum({use}, {drop}).toString()"))
            elif w == 7:
                out.append(self.out(f"Fm::val(() => {both}).toString()"))
            elif w == 8:
                out += [f"i64[] {x} = [{use}, {drop}];", self.out(f"{x}[0].toString()")]
            elif w == 9:
                out += [f"bool {x} = {use} == 1 && {drop} == 1;", self.out(f"{x}.toString()")]
            else:
                out.append(self.out(f"({both}).toString()"))
        return out

    def blk_held_receiver(self):
        """A reference a call holds through a shared field, element or tuple part lives until the end of
        the statement, also if the statement replaces it there (R-5.13)."""
        name = self.fresh("Hc")
        out = []
        self.need("Hd")
        decl = f"""class {name} : Hd {{
public:
    void inside() mut {{
{chr(10).join("        " + x for x in self.held_steps("", "", True))}
    }}
    i64 result() mut {{
        return {self.held_use("", "h")} + drop(0, "ret");
    }}
}}"""
        self.decls.append(decl)
        a = self.fresh("m")
        if self.chance(0.5):
            out += [f"{name} {a} = new {name}();", f"{a}.inside();", self.out(f"{a}.result().toString()")]
            if self.chance(0.5):
                out += self.held_steps(a + ".", a + ".", False)
        else:
            b = self.fresh("m")
            out += [f"shared {name} {a} = new {name}();", f"shared {name} {b} = {a};", f"{a}.inside();"]
            out += self.held_steps(a + ".", b + ".", False)
        return out

    def end_shared_place(self):
        """The place of a shared reference is no lock of the object (R-5.9/j)."""
        a, b, c, d = self.fresh("a"), self.fresh("b"), self.fresh("c"), self.fresh("d")
        out = [f'shared Nt {a} = new Nt("one");', f"shared Nt {b} = {a};", f"shared Nt? {c} = {a};", f"(shared Nt, i64) {d} = ({a}, 1);"]
        body = []
        for _ in range(self.r(2, 5)):
            x = self.pick(a, b, d + ".0")
            y = self.fresh("o")
            body += self.pick([f'shared Nt {y} = replace(mut {x}, new Nt("two"));', self.out(f"{y}.n")],
                              [f"shared Nt? {y} = take(mut {c});", self.out(f"Fm::sn({y})")],
                              [f'{x} = new Nt("three");'], [f'Fm::put(mut {x}, new Nt("four"));'],
                              [f'Fm::run(() => {{ {x} = new Nt("five"); }});'], [f"discard replace(mut {c}, {x});"])
        hold = self.fresh("h")
        out += [f"shared Nt {hold} = {a};", f"{hold}.during(() => {{", *self.indent(body), "});"]
        out.append(self.out(f'{a}.n + {b}.n + {hold}.n + {d}.0.n + Fm::sn({c})'))
        return out

    def blk_borrowed_result(self):
        """A copyable value from a method with the result ref T is copied where it is stored (R-5.7)."""
        self.need("Rf")
        t, v, change, show = self.ty("shared Nt", "(i64, string)", "(shared Nt, i64)", "string", "i64", "shared Nt", "(i32, i32)", "string?", "i64?",
                                     "shared (i64, i64)")
        out = []
        b, x = self.fresh("b"), self.fresh("q")
        out.append(f"RfBox<{t}> {b} = new RfBox<{t}>({v});")
        for _ in range(self.r(2, 4)):
            w = self.r(0, 7)
            y = self.fresh("y")
            if w == 0:
                out += [f"{t} {y} = {b}.{self.pick('get()', 'again()', 'kept()')};", f"discard {b}.swapIn({self.ty(t)[1]});", self.out(show(y))]
            elif w == 1:
                out += [f"{t} {y} = {b}.swapIn({self.ty(t)[1]});", self.out(show(y))]
            elif w == 2:
                out += [f"{t}[] {y} = {b}.three();", f"discard {b}.swapIn({self.ty(t)[1]});", self.out(f'{show(y + "[0]")} + " " + {show(y + "[2]")}')]
            elif w == 3:
                out += [f"{t} {y} = {b}.{self.pick('place()', 'far()')};", f"Rf::gen(mut {y}, (mut {t} q) => {{ {change} }});",
                        self.out(f'{show(y)} + " " + {show(b + ".get()")}')]
            elif w == 4:
                out += [f"{t}[] {y} = [];", f"{y}.push({b}.get());", f"{y}.push({b}.again());", f"discard {b}.swapIn({self.ty(t)[1]});",
                        self.out(f'{show(y + "[0]")} + " " + {show(y + "[1]")}')]
            elif w == 5:
                out += [f"({t}, i64) {y} = {self.pick(f'({b}.get(), 1)', f'{b}.pair()')};", f"discard {b}.swapIn({self.ty(t)[1]});", self.out(show(y + ".0"))]
            elif w == 6:
                out += [f"{t} {y} = {self.ty(t)[1]};", f"{y} = {b}.get();", f"discard {b}.swapIn({self.ty(t)[1]});", self.out(show(y))]
            else:
                at = f"mut {b}.{self.pick('place()', 'far()')}"
                out += [f"Rf::gen({at}, (mut {t} q) => {{ {change} }});" if t.startswith("shared") or self.chance(0.4) else f"{{ ref mut {t} q = {at}; {change} }}",
                        self.out(show(b + ".get()"))]
        if t == "shared Nt" and self.chance(0.7):
            self.need("Deque")
            d = self.fresh("d")
            out += [f"Deque<shared Nt> {d} = new Deque<shared Nt>();", f'{d}.pushBack(new Nt("d1"));', f'{d}.pushBack(new Nt("d2"));',
                    f"shared Nt? {x} = {d}.{self.pick('front()', 'back()')};", self.pick(f"{d}.clear();", f"discard {d}.popFront();"), self.out(f"Fm::sn({x})")]
        return out

    def blk_null_at_borrow(self):
        """A result ref mut T with T = Nt? or an enum: null, a variant or an object at that place."""
        self.need("Rf")
        out = []
        c = self.fresh("c")
        if self.chance(0.6):
            out.append(f"RfCell<Nt?> {c} = new RfCell<Nt?>({self.pick('null', 'new Nt(' + chr(34) + 'z' + chr(34) + ')')});")
            at = lambda: f"{c}.{self.pick('at()', 'again()')}"
            for _ in range(self.r(2, 4)):
                out.append(self.pick(f"Rf::up(mut {at()});", self.out(f"Rf::show({at()})"), self.out(f"({at()} == null).toString()"),
                                     self.out(f"({at()}?.k ?? -1).toString()"), f"Rf::gen(mut {at()}, (mut Nt? b) => {{ Rf::up(mut b); }});",
                                     f"{c}.both((mut Nt? b) => {{ Rf::up(mut b); }});",
                                     f"{{ ref mut Nt? x = mut {at()}; {self.out('(x == null).toString()')} if (x != null) {{ x.k += 100; }} }}"))
            out.append(self.out(f"Rf::show({c}.v)"))
        else:
            out.append(f"RfCell<RfE> {c} = new RfCell<RfE>({self.pick('RfE::Empty', 'RfE::Full(new Nt(' + chr(34) + 'f' + chr(34) + '), 6)')});")
            at = lambda: f"{c}.{self.pick('at()', 'again()')}"
            for _ in range(self.r(2, 4)):
                out += self.pick([self.out(f"Rf::showE({at()})")],
                                 [f"switch ({at()}) {{", "    case RfE::Full(b, k):", "        " + self.out("b.n + k.toString()"),
                                  "    case RfE::Empty:", "        " + self.out('"empty"'), "}"],
                                 [f"{{ ref RfE x = {at()}; {self.out('Rf::showE(x)')} }}"])
            out.append(self.out(f"Rf::showE({c}.v)"))
        return out

    def end_call_locks(self):
        """An argument throws: first the locks of the call end, then its finished arguments."""
        self.need("Lk")
        k = self.fresh("k")
        out = [f"shared LkK {k} = new LkK();"]
        for _ in range(self.r(1, 3)):
            what = self.r(0, 2)
            bad = self.pick("true", "true", "false")
            src, call = self.pick((f"{k}.items[0..2]", "use"), (f"{k}.items[1..]", "give"), (f"{k}.s", "text"), (f"{k}", "whole"))
            if call == "whole" and bad == "false":
                bad = "true"
            stmt = f"i64 x = Lk::{call}({src}, new LkD({k}, {what}), Fm::bad({bad}));"
            out += ["try {", "    " + stmt, "    " + self.out("x.toString()"), "} catch (Exception e) {", "    " + self.out("e.message"), "}",
                    self.out(f'{k}.items.length.toString() + {k}.s + {k}.t.0.toString()')]
        return out

    def blk_for_update(self):
        """Temporaries in the update of a for end with it, in every round (R-8.22)."""
        out = []
        i, k = self.fresh("i"), self.fresh("k")
        t = lambda n: self.pick(f'new Nt("{n}").get()', f'new Nt("{n}").k', f"Fm::txt(\"{n}\", 1).length - 1")
        ups = [f"{i} += {t('u')}"]
        out.append(f"i64 {k} = 0;")
        if self.chance(0.5):
            ups.insert(self.r(0, 1), self.pick(f"{k} += {t('w')}", f"{k}++", f"{k} = {k} * 2 + {t('w')}"))
        body = [self.out(f'{i}.toString() + " " + {k}.toString()')]
        if self.chance(0.4):
            body.insert(0, f"if ({i} == {self.r(0, 1)}) {{ {self.out(chr(34) + 'skip' + chr(34))} continue; }}")
        loop = [f"for (i64 {i} = 0; {i} < {self.r(1, 3)}; {', '.join(ups)}) {{", *self.indent(body), "}"]
        if self.chance(0.4):
            own = next(u for u in ups if u.startswith(f"{i} +="))
            loop[0] = loop[0].replace(own, own + " + Fm::bad(true)", 1)
            loop = ["try {", *self.indent(loop), "} catch (Exception e) {", "    " + self.out("e.message"), "}"]
        return out + loop + [self.out(f"{k}.toString()")]

    def blk_shared_key(self):
        """Shared tuples as keys and elements: their values count, not the reference (R-4.53/k)."""
        self.need("Ky")
        T = "shared (Ky, i64)"
        names = [self.fresh("k") for _ in range(4)]
        out = [f'{T} {n} = (new Ky("{self.pick("a", "b", "ab")}"), {self.r(1, 2)});' for n in names]
        x = lambda: self.pick(*names)
        for _ in range(self.r(1, 3)):
            c, s = self.fresh("c"), self.fresh("t")
            w = self.r(0, 4)
            if w == 0:
                self.need("Map")
                out += [f"Map<{T}, i64> {c} = new Map<{T}, i64>();", *[f"{c}.put({x()}, {self.r(0, 9)});" for _ in range(self.r(2, 4))],
                        f"for (({T} k, i64 v) : {c}) {{ {self.out('v.toString() + k.0.name + k.1.toString()')} }}",
                        self.out(f'{c}.length().toString() + " " + Fm::so({c}.get({x()}))')]
            elif w in (1, 2):
                n = "Set" if w == 1 else "SortedSet"
                self.need(n)
                out += [f"{n}<{T}> {c} = new {n}<{T}>();", *[f"{c}.add({x()});" for _ in range(self.r(2, 4))],
                        f'string {s} = "";', f"for ({T} k : {c}) {{ {s} += k.0.name + k.1.toString(); }}",
                        self.out(f'{s} + " " + {c}.contains({x()}).toString()')]
            elif w == 3:
                self.need("PriorityQueue")
                out += [f"PriorityQueue<{T}> {c} = new PriorityQueue<{T}>();", *[f"{c}.push({y});" for y in names[:3]],
                        f"{T} {s} = {c}.pop();", self.out(f"{s}.0.name + {s}.1.toString()")]
            else:
                out += [f"{T}[] {c} = [{x()}, {x()}, {x()}];",
                        self.out(f'({names[0]} == {names[1]}).toString() + ({names[0]} < {names[2]}).toString() + {c}.contains({x()}).toString()'),
                        f"{c}.sort();", self.out(f"{c}[0].0.name + {c}[0].1.toString() + {c}[2].0.name")]
        return out

    def blk_tuple_target(self):
        """A tuple assignment in a loop changes fields or variables; every round reads the new ones (R-8.4)."""
        kind = self.pick("string", "i64[]", "i64?", "i64", "(i64, i64)", "f64")
        val = {"string": self.txt, "i64[]": lambda: "[" + ", ".join(str(self.r(0, 9)) for _ in range(self.r(1, 4))) + "]",
               "i64?": lambda: str(self.r(1, 9)), "i64": lambda: str(self.r(1, 9)), "(i64, i64)": lambda: f"({self.r(1, 9)}, {self.r(1, 9)})",
               "f64": lambda: f"{self.r(1, 9)}.5"}[kind]
        read = {"string": "acc += {x};", "i64[]": "acc += {x}[0].toString() + {x}.length.toString();", "i64?": "acc += Fm::so({x});",
                "i64": "acc += {x}.toString();", "(i64, i64)": "acc += {x}.0.toString();", "f64": "acc += {x}.toString();"}[kind]
        c = self.fresh("Tt")
        field = self.chance(0.6)
        a, b = ("a", "b") if field else (self.fresh("a"), self.fresh("b"))
        th = self.pick("", "this.") if field else ""
        swap = f"({th}{a}, {th}{b}) = ({b}, {a});"
        if kind == "i64[]":
            swap = self.pick(f"({th}{a}, {th}{b}) = ({val()}, {val()});",
                             f"i64[] x = replace(mut {a}, []); i64[] y = replace(mut {b}, []); ({a}, {b}) = (y, x);" if field else f"({a}, {b}) = ({b}, {a});")
        elif kind in ("i64", "i64?") and self.chance(0.5):
            swap = f"({th}{a}, {th}{b}) = ({b}, {'(' + a + ' ?? 0)' if kind == 'i64?' else a} + 2);"
        body = [read.replace("{x}", a), swap]
        if self.chance(0.4):
            body.reverse()
        if self.chance(0.3):
            body.append(read.replace("{x}", b))
        n = self.r(2, 4)
        head, tail = self.pick((f"for (i64 i = 0; i < {n}; i++) {{", []), (f"for (i64 z : [{', '.join('1' * n)}]) {{", []),
                               (f"while (i < {n}) {{", ["i++;"]), ("do {", ["i++;"]))
        loop = ([] if head.startswith("for") else ["i64 i = 0;"]) + [head, *self.indent(body + tail), f"}} while (i < {n});" if head == "do {" else "}"]
        lines = ['string acc = "";', *loop, "return acc;"]
        if field:
            self.decls.append(f"class {c} {{\npublic:\n    {kind} a = {val()};\n    {kind} b = {val()};\n    string go() mut {{\n"
                              + "\n".join("        " + x for x in lines) + "\n    }\n}")
            o = self.fresh("o")
            return [f"{self.pick('', 'shared ')}{c} {o} = new {c}();", self.out(f"{o}.go()"), self.out(f"{o}.go()")]
        self.decls.append(f"class {c} {{\npublic:\n    static string go() {{\n        {kind} {a} = {val()};\n        {kind} {b} = {val()};\n"
                          + "\n".join("        " + x for x in lines) + "\n    }\n}")
        return [self.out(f"{c}::go()")]

    def blk_shared_part(self):
        """A part shared D x of a decomposition holds a reference of its own and locks nothing (R-8.23/m)."""
        out = []
        v, a = self.fresh("v"), self.fresh("a")
        out.append(f'shared Nt {a} = new Nt("a");')
        use = lambda x: self.pick(f"{x}.bump();", f"{x}.k += 2;", f"{a}.bump();", f"Fm::run(() => {{ {x}.bump(); }});",
                                  f"{x}.n += \"f\";", f'{a} = new Nt("other");')
        w = self.r(0, 8)
        part = self.pick("shared Nt x", "shared Nt x", "var x")
        if w < 2:
            out += [f'(shared Nt, i64)[] {v} = [({a}, 1), (new Nt("b"), 2)];', f"for (({part}, i64 k) : {v}) {{", "    " + use("x"), "    " + use("x"),
                    "    " + self.out("x.n + x.k.toString() + k.toString()"), "}"]
        elif w == 2:
            self.need("Map")
            out += [f"Map<i64, shared Nt> {v} = new Map<i64, shared Nt>();", f"{v}.put(1, {a});", f'{v}.put(2, new Nt("b"));',
                    f"for ((i64 k, {part}) : {v}) {{", "    " + use("x"), "    " + self.out("x.n + x.k.toString() + k.toString()"), "}"]
        elif w == 3:
            out += [f'(shared Nt?, i64)[] {v} = [({a}, 1), (null, 2)];', f"for ((shared Nt? x, i64 k) : {v}) {{", "    x?.bump();",
                    "    " + self.out("Fm::sn(x) + k.toString()"), "}"]
        elif w == 4:
            out += [f"(weak Nt, i64)[] {v} = [({a}, 1)];", f"for ((weak Nt x, i64 k) : {v}) {{", "    shared Nt? held = x.lock();", "    held?.bump();",
                    "    " + self.out("Fm::sn(held)"), "}"]
        elif w == 5:
            out += [f'(shared (Nt, i64), i64)[] {v} = [((new Nt("f"), 5), 1)];', f"for ((shared (Nt, i64) x, i64 k) : {v}) {{", "    x.1 += k;",
                    "    x.0.bump();", "    " + self.out("x.0.n + x.0.k.toString() + x.1.toString()"), "}"]
        else:
            out.append(f'shared Nt[] {v} = [{a}, new Nt("b")];')
            body = [use("x"), self.out("x.n + x.k.toString()")]
            out += self.pick([f"for ((i64 i, {part}) : {v}.seq().enumerate()) {{", *self.indent(body), "}"],
                             [f"{v}.seq().zip({v}.seq()).forEach((shared Nt x, shared Nt y) => {{", "    y.bump();", *self.indent(body), "});"],
                             [f"{v}.seq().take(1).forEach((shared Nt x) => {{", *self.indent(body), "});"],
                             [f"for ({part} : {v}.seq().filter((Nt q) => q.k < 50)) {{", *self.indent(body), "}"],
                             [f"i64 n = {v}.seq().filter((shared Nt x) => {{ x.bump(); return x.k > 1; }}).count();", self.out("n.toString()")])
        out.append(self.out(f"{a}.n + {a}.k.toString()"))
        return out

    def blk_loop_type(self):
        """The loop variable has the declared type: a smaller element is converted (R-8.23)."""
        self.need("Wd")
        el = self.pick("i32", "f32", "i32", "ui8", "i64")
        wide = {"i32": ["f64", "f64?", "i64", "i64?"], "f32": ["f64", "f64?"], "ui8": ["i64", "f64", "i64?", "f64?"], "i64": ["i64?"]}[el]
        t = self.pick(*wide)
        lit = (lambda: f"{self.r(0, 9)}.{self.pick('5', '25', '1')}") if el == "f32" else (lambda: str(self.r(0, 9)))
        s, c = self.fresh("s"), self.fresh("c")
        use = {"f64": "(x / 4.0).toString()", "f64?": "Wd::quarter(x)", "i64": "(x * 1000000000).toString()", "i64?": "Fm::so(x)"}
        out = [f'string {s} = "";']
        w = self.r(0, 8)
        n = self.r(1, 3)
        items = ", ".join(lit() for _ in range(n))
        if w < 2:
            out += [f"{el}[] {c} = [{items}];", f'for ({t} x : {c}{self.pick("", "[0..1]")}) {{ {s} += " " + {use[t]}; }}']
        elif w == 2:
            self.need("Set")
            out += [f"Set<{el}> {c} = new Set<{el}>();", *[f"{c}.add({lit()});" for _ in range(n)], f'for ({t} x : {c}) {{ {s} += " " + {use[t]}; }}']
        elif w == 3:
            self.need("Map")
            t2 = self.pick(*wide)
            out += [f"Map<i32, {el}> {c} = new Map<i32, {el}>();", *[f"{c}.put({k}, {lit()});" for k in range(n)],
                    f'for ((i64{self.pick("", "?")} k, {t2} x) : {c}) {{ {s} += " " + {use[t2]}; }}']
        elif w == 4:
            t2 = self.pick("i64?", "f64?", "i64", "f64")
            out += [f"({el}, i32)[] {c} = [{', '.join(f'({lit()}, {self.r(0, 9)})' for _ in range(n))}];",
                    f'for (({t} x, {t2} y) : {c}) {{ {s} += " " + {use[t]} + " " + {use[t2].replace("(x", "(y")}; }}']
        elif w == 5:
            out += [f"{el}[{n}] {c} = [{items}];", f'for ({t} x : {c}) {{ {s} += " " + {use[t]}; }}']
        elif w in (6, 7):
            # vml-loop-nullable-type: das Element ist selbst nullbar. Wd::quarter und Fm::so wandeln beim Aufruf
            # selbst um; nur der Text der Variablen zeigt ihren Zahlentyp, und nur bei einem Bruch wie 0.1
            t, last = self.pick(*[x for x in wide if x.endswith("?")]), lit()
            shown = self.pick(use[t], '(x == null ? "null" : x.toString())')
            if w == 7:
                el, t, last, shown = "f32", "f64?", f"{self.r(0, 9)}.1", '(x == null ? "null" : x.toString())'
                lit = lambda: f"{self.r(0, 9)}.{self.pick('5', '3', '7')}"
            lits = ", ".join(self.pick("null", lit(), lit()) for _ in range(n)) + ", " + last
            out += [f"{el}?[] {c} = [{lits}];", f'for ({t} x : {c}) {{ {s} += " " + {shown}; }}']
        else:
            out += [f"{el}[] {c} = [{items}];", f'for ({t} x : {c}) {{ {t} y = x; Fm::run(() => {{ {s} += " " + {use[t].replace("(x", "(y")}; }}); }}']
        return out + [self.out(s)]

    def blk_iterable_parameter(self):
        """A loop over a value whose type is a type parameter with the bound Iterable or MutIterable, in the
        general code that a virtual method runs (R-13.10)."""
        self.need("Ip")
        b, c = self.fresh("b"), self.fresh("c")
        out = [f"IpBase[] {b} = [new IpOne(), new IpTwo()];", f"IpRange {c} = new IpRange([{', '.join(str(self.r(0, 9)) for _ in range(self.r(1, 4)))}]);"]
        for _ in range(self.r(2, 4)):
            k = self.r(0, 1)
            out += self.pick([self.out(f"{b}[{k}].sum({c}).toString()")], [f"{b}[{k}].bump(mut {c}, {self.r(1, 5)});", self.out(f"{c}.v[0].toString()")],
                             [self.out(f"{b}[{k}].all({c}, (i64 x) => (x * 3).toString())")], [self.out(f"{b}[{k}].sum(new IpRange([{self.r(0, 9)}, 2])).toString()")])
        if self.chance(0.4):
            self.need("Set")
            s = self.fresh("s")
            out += [f"Set<string> {s} = new Set<string>();", f"{s}.add({self.txt()});", f'{s}.add("k");', self.out(f"{b}[{self.r(0, 1)}].all({s}, (string x) => x + x.length.toString())")]
        return out

    def blk_shared_number(self):
        """A variable or element of type shared i64 or shared f64 takes a narrower number in its own type
        (R-4.52), and so does a variable of type T? as a tuple target (R-8.19): what follows computes in it."""
        k, g, z, w = self.fresh("k"), self.fresh("g"), self.fresh("z"), self.fresh("w")
        out = [f"i32 {k} = 2147483647 - {self.r(0, 1)};", f"f32 {g} = {self.pick('0.1', '1.3', '2.5')};", f"shared i64 {z} = {k};", f"shared f64 {w} = {g};"]
        for _ in range(self.r(2, 4)):
            out += self.pick([f"{z}++;", self.out(f"{z}.toString()")], [f"{z} = {k};", f"{z} += 2;", self.out(f"{z}.toString()")],
                             [self.out(f"{w}.toString()")], [f"{w} = {g};", self.out(f"{w}.toString()")])
        if self.chance(0.5):
            v, x = self.fresh("v"), self.fresh("x")
            out += [f"shared f64[] {v} = [];", f"{v}.push({g});", f"for (shared f64 {x} : {v}) {{ {self.out(f'{x}.toString()')} }}"]
        if self.chance(0.6):
            q, p = self.fresh("q"), self.fresh("p")
            out += [f"f64? {q} = {self.pick('null', '1.0')};", f"i64? {p} = {self.pick('null', '1')};", f"({q}, {p}) = ({g}, {k});", f"{p} = ({p} ?? 0) + 2;",
                    self.out(f'({q} ?? 0.0).toString() + " " + ({p} ?? 0).toString()')]
        return out

    def blk_nan(self):
        """Comparisons with NaN are false except !=, whatever type the other operand has (R-4.13)."""
        self.need("Wd")
        z, nan, k = self.fresh("z"), self.fresh("nan"), self.fresh("k")
        out = [f"f64 {z} = Fm::txt(\"\", 0).length == 1 ? 0.0 : 1.0;", f"f64 {nan} = {z} / {z};", f"{self.pick('i32', 'ui8', 'i16')} {k} = {self.r(0, 9)};",
               f"f32 {k}f = {self.pick(f'cast<f32>({nan})', '1.5')};", f"f64[] {k}v = [{nan}, 2.5];"]
        for _ in range(self.r(3, 6)):
            n = self.pick(nan, nan, f"{k}v[0]", f"{k}f", f"{k}v[1]")
            o = self.pick(str(self.r(0, 9)), k, f"{k}f", "2.5", f"{k}v[1]")
            op = self.pick("<=", ">=", "<=", ">=", "<", ">", "==", "!=")
            c = f"{n} {op} {o}" if self.chance(0.5) else f"{o} {op} {n}"
            w = self.r(0, 4)
            if w == 0:
                out.append(f"if ({c}) {{ {self.out(chr(34) + 'in' + chr(34))} }} else {{ {self.out(chr(34) + 'out' + chr(34))} }}")
            elif w == 1:
                out.append(self.out(f"Wd::in({n}).toString()"))
            elif w == 2:
                out.append(self.out(f"Wd::test({nan}, (f64 x) => x {op} {o}).toString()"))
            elif w == 3:
                out.append(self.out(f'({c} ? "yes" : "no")'))
            else:
                out.append(self.out(f"({c}).toString()"))
        return out

    def blk_ref_wider(self):
        """A reading ref of a wider type holds the converted value (R-5.17)."""
        self.need("Wd")
        el = self.pick("f32", "i32", "f32", "ui8", "i16")
        lit = (lambda: f"{self.r(0, 9)}.{self.pick('5', '25', '1')}") if el == "f32" else (lambda: str(self.r(0, 9)))
        x, r = self.fresh("x"), self.fresh("r")
        out = [f"{el} {x} = {lit()};"]
        place = x
        w = self.r(0, 5)
        if w == 1:
            out.append(f"{el}[] {x}v = [{lit()}, {lit()}];")
            place = f"{x}v[{self.r(0, 1)}]"
        elif w == 2:
            out.append(f"({el}, i64) {x}t = ({lit()}, 1);")
            place = f"{x}t.0"
        elif w == 3:
            h = self.fresh("Rw")
            self.decls.append(f"class {h} {{\npublic:\n    {el} k = {lit()};\n    shared {el} u = {lit()};\n    shared {el}[] m = [{lit()}, {lit()}];\n}}")
            out.append(f"{h} {x}h = new {h}();")
            place = f"{x}h." + self.pick("k", "u", "m[1]")
        out += [f"ref f64 {r} = {place};", f"f64 {r}s = {r};", self.out(f'{r}s.toString() + " " + {r}.toString() + " " + ({r} > 0.25).toString()')]
        out.append(self.pick(self.out(f"Wd::half({r}).toString()"), self.out(f"Wd::call(() => {r}).toString()"), self.out(f"({r} + 0.5).toString()"),
                             self.out(f"({r} * {r}s).toString()")))
        return out

    def blk_bits(self):
        """A bit operation as an earlier operand stands before a call changes its field (R-8.2)."""
        t = self.pick("ui32", "ui32", "i32", "i64", "ui8", "ui64")
        c = self.fresh("Bi")
        big = "100"
        e = self.pick("a & m", "a | m", "a ^ m", "a & 7", "a | 32", "~a" if t[0] == "i" else "a | 64", "a << 1", "a >> 1", "(a & m) | 1", "a", "a + m")
        wrap = lambda x: f"cast<{t}>({x})" if t == "ui8" else x
        uses = self.pick(f"{t} r = {wrap(f'({e}) + bump()')};", f"{t} r = {wrap(f'({e}) - 0 + bump()')};", f"i64 r = {c}::two({wrap(e)}, bump());",
                         f"i64 r = new {c}Two({wrap(e)}, bump()).sum;", f"bool r = ({e}) == bump();", f"bool r = ({e}) < bump() || a == 1;",
                         f"i64 r = f({wrap(e)}, bump());", f"{t}[] r0 = [{wrap(e)}, bump()]; {t} r = r0[0];", f"({t}, {t}) r0 = ({wrap(e)}, bump()); {t} r = r0.0;")
        mod = f"{t} v = {self.r(1, 15)};" if self.chance(0.3) else ""
        self.decls.append(f"""class {c}Two {{
public:
    i64 sum;
    constructor({t} a, {t} b) {{ sum = cast<i64>(a) * 1000 + cast<i64>(b); }}
}}

class {c} {{
public:
    {t} a = {self.r(2, 15)};
    {t} m = {self.r(1, 15)};
    {t} bump() mut {{ a = 1; m = 2; return {big}; }}
    static i64 two({t} a, {t} b) {{ return cast<i64>(a) * 1000 + cast<i64>(b); }}
    string go(Func<{t}, {t}, i64> f) mut {{
        {mod}
        {uses}
        return r.toString() + a.toString();
    }}
}}""")
        o = self.fresh("o")
        return [f"{c} {o} = new {c}();", self.out(f"{o}.go(({t} x, {t} y) => cast<i64>(x) * 1000 + cast<i64>(y))")]

    def blk_condition_effect(self):
        """Operands, arguments, indices and the target stand before the condition of a later choice
        changes the same variable or field (R-8.2)."""
        out = []
        i = self.fresh("i")
        v = self.fresh("v")
        field = self.chance(0.3)
        out.append(f"i64 {i}0 = {self.r(1, 5)};")
        if field:
            out.append(f'Nt {i}n = new Nt("n");')
            x = f"{i}n.k"
        else:
            out.append(f"i64 {i} = {self.r(1, 5)};")
            x = i
        out.append(f"i64[] {v} = [1, 2, 3, 4];")
        for _ in range(self.r(2, 4)):
            step = self.pick(f"{x}++", f"{x}--", f"++{x}", f"Fm::up(mut {x}, {self.r(1, 3)})")
            c = f"({step} > {self.r(0, 2)} ? {self.r(1, 3)} : {self.pick('0', '2', x)})"
            r = self.fresh("r")
            w = self.r(0, 9)
            if w < 2:
                out += [f"i64 {r} = {x} {self.pick('+', '-', '*')} {c} {self.pick('+ ' + x, '', '* 2')};", self.out(f"{r}.toString()")]
            elif w == 2:
                out.append(self.out(f"({x} == {c}).toString()"))
            elif w == 3:
                out.append(self.out(f"Fm::up(mut {i}0, {x} * 100 + {c}).toString()"))
            elif w == 4:
                out += [f"i64[] {r} = [{x}, {c}, {x}];", self.out(f"{r}[0].toString() + {r}[1].toString() + {r}[2].toString()")]
            elif w == 5:
                out += [f"{x} = {self.r(0, 2)};", f"{v}[{x}] {self.pick('=', '+=')} ({x}++ > {self.r(0, 1)} ? 7 : 8);"]
            elif w == 6:
                out += [f"{x} = {self.r(1, 2)};", self.pick(f"{v}.insert({x}, {x}-- > 0 ? 3 : 4);", f"{v}.swap({x}, {x}++ == 1 ? 3 : 0);")]
            elif w == 7:
                out += [f"{x} {self.pick('+=', '-=')} {c};"]
            elif w == 8:
                out += [f"string {r} = {x}.toString() + {c}.toString() + {x}.toString();", self.out(r)]
            else:
                out += [f"{x} = 0;", f"{v}[{x}++ == 0 ? 0 : 1] += 5;"]
            out.append(self.out(f'{x}.toString() + " " + {v}[0].toString() + {v}[1].toString() + {v}[2].toString() + {v}[3].toString()'))
        return out

    def blk_text_compound(self):
        """s += f() extends the text that stood there before f(), even if f() replaces it (R-8.20)."""
        self.need("Tm")
        x = self.fresh("s")
        kind = self.r(0, 5)
        val = self.txt()
        decl, p = [(f"string {x} = {val};", x), (f"string {x} = {val};", x), (f"string[] {x} = [{val}, {val}];", f"{x}[1]"),
                   (f"(string, i64) {x} = ({val}, 1);", f"{x}.0"), (f"Nt {x} = new Nt({val});", f"{x}.n"), (f"shared Nt {x} = new Nt({val});", f"{x}.n")][kind]
        out = [decl]
        for _ in range(self.r(1, 3)):
            f = self.pick(f"Tm::more(mut {p})", f'replace(mut {p}, "neu" + {p})', f"Tm::more(mut {p}) + Tm::more(mut {p})",
                          f'({p} = "x" + "y")' if False else f"Tm::more(mut {p})")
            out.append(self.pick(f"{p} += {f};", f"{p} += {f};", f"{p} = {p} + {f};", f"{p} = {f} + {p};", f"{p} += {f} + {p};"))
            out.append(self.out(p))
        if kind < 4 and self.chance(0.6):
            out += [f'{p} += Fm::str(() => {{ {p} = "neu" + {p}; return "y"; }});', self.out(p)]
        return out

    def blk_tuple_mut(self):
        """Two elements of one tuple as mut arguments, also in a vector, array or field (R-8.19)."""
        self.need("Tm")
        x = self.fresh("w")
        t, vals = self.pick(("(i64, i64)", lambda: f"({self.r(1, 9)}, {self.r(1, 9)})"), ("(i64, i64)", lambda: f"({self.r(1, 9)}, {self.r(1, 9)})"),
                            ("(string, string)", lambda: f"({self.txt()}, {self.txt()})"),
                            ("(string, i64, f64)", lambda: f"({self.txt()}, {self.r(1, 9)}, 0.5)"))
        kind = self.r(0, 5)
        decl, p = [(f"{t} {x} = {vals()};", x), (f"{t}[] {x} = [{vals()}, {vals()}];", f"{x}[1]"), (f"{t}[2] {x} = [{vals()}, {vals()}];", f"{x}[0]"),
                   (f"{t}[][] {x} = [[{vals()}, {vals()}]];", f"{x}[0][1]"), (f"({t}, i64) {x} = ({vals()}, 3);", f"{x}.0"),
                   (f"shared {t}[] {x} = [{vals()}];", f"{x}[0]")][kind]
        out = [decl]
        n = 3 if "f64" in t else 2
        show = ' + " " + '.join(f"{p}.{k}" + ("" if t.split(", ")[k].strip("()") == "string" else ".toString()") for k in range(n))
        for _ in range(self.r(2, 4)):
            if t == "(i64, i64)":
                a, b = self.pick(("0", "1"), ("1", "0"))
                r = self.fresh("r")
                out += self.pick([f"Tm::two(mut {p}.{a}, mut {p}.{b});"], [f"new Tm().both(mut {p}.{a}, mut {p}.{b});"],
                                 [f"TmSum {r} = new TmSum(mut {p}.{a}, mut {p}.{b});", self.out(f"{r}.s.toString()")],
                                 [f"Func<mut i64, mut i64, void> {r} = own (mut i64 a, mut i64 b) => {{ a = a + 1; b = b * 2; }};", f"{r}(mut {p}.{a}, mut {p}.{b});"],
                                 [f"i64 {r} = Tm::one(mut {p}.{a}, {p}.{b}++);", self.out(f"{r}.toString()")],
                                 [f"i64 {r} = Tm::one(mut {p}.{a}, Tm::inc(mut {p}.{b}));", self.out(f"{r}.toString()")])
            elif n == 3:
                out.append(f"Tm::mixed(mut {p}.0, mut {p}.1, mut {p}.2);")
            else:
                out.append(self.pick(f"Tm::texts(mut {p}.0, mut {p}.1);", f"Tm::texts(mut {p}.1, mut {p}.0);", f"{p}.0 += Tm::more(mut {p}.0);",
                                     f"{p}.1 = Tm::more(mut {p}.0) + {p}.1;", f"discard Tm::more(mut {p}.1);"))
            out.append(self.out(show))
        return out

    def blk_call_place(self):
        """An element of the tuple at a place that a call returns: the call runs once (R-8.4, R-5.17)."""
        self.need("Cs")
        self.usings.add("Map")
        h, w = self.fresh("h"), self.fresh("w")
        out = [f"CsH {h} = new CsH();", f"i64 {w} = 0;"]
        for _ in range(self.r(3, 6)):
            if self.chance(0.5):
                p = self.pick(f"{h}.m.at(1)", f"{h}.at({self.r(1, 4)})", f"{h}.m.at(Fm::say(\"key\", 1))", f"({h}.m.at(1))")
                new = f'new Nt("n{self.r(0, 9)}")'
                out.append(self.pick(f"{p}.0 = {new};", f"{p}.0 = {new};", f"{p}.0.k += 2;", f"{p}.0.bump();", f"{p}.1 += 3;", f"{p}.1++;", f"({p}.1, {w}) = (8, 9);", f"({p}.0, {w}) = ({new}, 9);",
                                     f"discard replace(mut {p}.0, {new});", f"{p}.1 = {w};", f'{p}.0.n = "x" + {w}.toString();', f"Fm::inc(mut {p}.1);"))
            else:
                p = self.pick(f'{h}.t.at("k")', f"{h}.qt()", f'{h}.t.at("" + "k")')
                out.append(self.pick(f"{p}.0 = 7;", f"{p}.0++;", f'{p}.1 += "+";', f"{p}.1 = {self.txt()};", f"({p}.1, {w}) = ({self.txt()}, 4);", f"{p}.0 -= {w};",
                                     f"{w} = {p}.0++;", f"Fm::inc(mut {p}.0);"))
            out += [f"{h}.show();", self.out(f"{w}.toString()")]
        # replace, take and op= at a place without a tuple: a raw field, an element, a tagged value
        for _ in range(self.r(2, 5)):
            t, p, new = self.pick(("i64", self.pick("nt()", "vt(1)", "mi.at(1)", "vt(0)"), str(self.r(0, 9))), ("f64", "ft()", "2.5"), ("bool", "bt()", "false"),
                                  ("string", self.pick("st()", "ms.at(1)"), self.txt()), ("i64?", "ot()", self.pick("null", "8")), ("string?", "zt()", self.pick("null", self.txt())))
            y = self.fresh("y")
            show = {"i64?": f"Fm::so({y})", "string?": f"Fm::ss({y})", "string": y}.get(t, f"{y}.toString()")
            ops = [[f"{t} {y} = replace(mut {h}.{p}, {new});", self.out(show)], [f"{t} {y} = replace(mut {h}.{p}, {new});", self.out(show)], [f"{{ ref mut {t} q = mut {h}.{p}; q = {new}; }}"],
                   [f"{t} {y} = {h}.{p};", f"discard replace(mut {h}.{p}, {new});", self.out(show)]]
            if t[-1] == "?":
                ops += [[f"{t} {y} = take(mut {h}.{p});", self.out(show)]]
            elif t != "bool":
                ops += [[f"{{ ref mut {t} q = mut {h}.{p}; q += {new}; }}", f"{t} {y} = {h}.{p};", self.out(show)]]
            out += self.pick(*ops) + [f"{h}.more();"]
        return out

    def blk_tuple_literal(self):
        """A tuple literal of numbers as an argument that is only lent: what the callee stores of it
        are the values (R-4.31, R-5.7)."""
        self.need("Tl")
        out = []
        for _ in range(self.r(2, 5)):
            a, b, c = self.r(0, 200), self.r(0, 200), self.r(0, 100)
            v, q = self.fresh("v"), self.fresh("q")
            w = self.r(0, 7)
            if w == 6:
                # vml-tuple-literal-type: das Element hat einen weiteren Typ als der Ausdruck im Literal
                self.need("Map")
                e, wide, lit, big = self.pick(("f32", "f64", f"{c}.1", "3.0"), ("i32", "i64", f"{c + 2000000000}", "4"), ("ui8", "i64", f"{a}", "1000000000000"), ("i16", "f64", f"{a}", "0.5"))
                out += [f"{e} {v} = {lit};", f"{wide} {v}w = {v};", f"Map<({wide}, i64), string> {q} = new Map<({wide}, i64), string>();", f'{q}.put(({v}, {b}), "in");',
                        self.out(f'({q}.get(({v}w, {b})) ?? "out")'), f"({wide}, i64) {q}p = ({v}, {b});", self.out(f"({q}p.0 * {big}).toString()"),
                        f"({wide}, i64)[] {q}v = [({v}, 1), ({v}w, 1)];", self.out(f"({q}v[0] == {q}v[1]).toString()")]
            elif w == 7:
                out += [f"i32 {v} = {a};", f"ui8 {v}u = {b};", self.out(f"Tl::add(({v}, {v}u)).toString()"), f"(i64, i64) {q} = Tl::swap(({v}, {v}u));", self.out(f"({q}.0 * 1000000000000).toString()")]
            elif w == 0:
                out += [f"i16 {v} = {a};", f"TlP {q} = new TlP({v}, (cast<ui64>({b}), cast<ui8>({c})));", self.out(f'{q}.a.toString() + " " + {q}.t.0.toString() + " " + {q}.t.1.toString()')]
            elif w == 1:
                out += [f"i64 {v} = {a};", f"TlT {q} = new TlT({v}, ({b}, {c}, cast<ui16>({a})), (cast<i8>(-{c}), cast<ui8>({b})));", f"{q}.show();",
                        f"{q}.put(({c}, {a}, {self.pick('true', 'false')}));", f"{q}.show();"]
            elif w == 2:
                out += [f"(ui64, ui8) {q} = Tl::same((cast<ui64>({a}), cast<ui8>({b})));", self.out(f'{q}.0.toString() + " " + {q}.1.toString()')]
            elif w == 3:
                out += [f"f64 {v} = {c}.5;", self.out(f"Tl::sum(({v}, {a}, {self.pick('true', 'false')}), ({b}, {v})).toString()")]
            elif w == 4:
                out += [f"i64 {v} = {a};", self.out(f"(Tl::add(({v}, {b})) + Tl::add(({b}, {v}))).toString()"), self.out(f"Tl::add((Tl::add(({v}, 1)), Tl::add((2, {v})))).toString()")]
            else:
                out += [f"(i64, i64)[] {q} = [({a}, {b})];", f"{q}.push(({c}, {a}));", f"{q}[0] = Tl::swap(({b}, {c}));", self.out(f'{q}[0].0.toString() + " " + {q}[0].1.toString() + " " + {q}[1].0.toString()'),
                        self.out(f"{q}.contains(({c}, {a})).toString()")]
        return out

    def blk_narrowed(self):
        """A nullable variable that is known to have a value goes to a parameter mut T?: whatever the
        call leaves there is what the caller sees (R-6.13, R-8.19)."""
        self.need("Nw")
        out = []
        for _ in range(self.r(2, 4)):
            t, v, show = self.pick(("string?", self.txt(), "Fm::ss({x})"), ("string?", self.txt(), "Fm::ss({x})"), ("i64?", str(self.r(1, 9)), "Fm::so({x})"),
                                   ("(i64, string)?", f"({self.r(1, 9)}, {self.txt()})", "Fm::st({x})"), ("f64?", "2.5", '({x} == null ? "null" : {x}.toString())'))
            x = self.fresh("x")
            other = {"string?": self.txt(), "i64?": "77", "(i64, string)?": '(8, "e" + "8")', "f64?": "0.25"}[t]
            # the type argument comes from both arguments: a tuple literal does not tell it
            to = self.pick("null", "null", other) if t[0] != "(" else "null"
            call = self.pick(f"Nw::set(mut {x}, {to});", f"((mut {t} q) => {{ q = {to}; }})(mut {x});", f"discard Nw::back(mut {x}, {to});",
                             *([f"Nw::text(mut {x}, {to});"] if t == "string?" else [f"Nw::num(mut {x}, {to});"] if t == "i64?" else []))
            known = self.r(0, 2)
            if known == 0:
                out += [f"{t} {x} = {v};", call]
            elif known == 1:
                out += [f"{t} {x} = Fm::yes({self.pick('true', 'true', 'false')}) ? {v} : null;", f"if ({x} != null) {{", "    " + self.out(show.format(x=x)), "    " + call, "}"]
            else:
                out += [f"{t} {x} = null;", f"{x} = {v};", call]
            out.append(self.out(show.format(x=x)))
        return out

    def blk_literals(self):
        """Floating-point literals are rounded once, by Cres, also as f32 (R-2.10)."""
        out = []
        for _ in range(self.r(8, 14)):
            x = self.fresh("d")
            digits = lambda a, b: "".join(str(self.r(0, 9)) for _ in range(self.r(a, b)))
            text = self.pick(f"{self.r(0, 9)}.{digits(8, 20)}", f"{self.r(1, 9)}{digits(5, 12)}.{digits(1, 12)}", f"{self.r(1, 9)}.{digits(1, 8)}e{self.r(-12, 12)}",
                             f"0.{'0' * self.r(0, 6)}{digits(6, 18)}",
                             # genau zwischen zwei f32 und knapp daneben: über f64 gerundet fiele die andere Zahl heraus
                             f"{16777217 + 2 * self.r(0, 4000000)}.{'0' * self.r(8, 20)}1", f"{16777217 + 2 * self.r(0, 4000000)}.0",
                             f"{16777216 + 2 * self.r(0, 4000000)}.{'9' * self.r(17, 30)}")
            t = self.pick("f32", "f32", "f64")
            out += [f"{t} {x} = {self.pick('', '-')}{text};", f"f64 {x}w = {x};", self.out(f'{x}.toString() + " " + {x}w.toString() + " " + ({x} * 3.0).toString()')]
        if self.chance(0.5):
            # longer than a C compiler reads (cl ends at about 2,000 characters)
            x = self.fresh("d")
            out += [f"{self.pick('f32', 'f64')} {x} = {self.pick('16777217.', '0.1')}{'0' * self.r(2100, 2600)}1;", self.out(f"{x}.toString()")]
        return out

    def blk_captured_ref(self):
        """ref mut to a variable that a lambda captures, and ref mut in a lambda to a captured one (R-10.8)."""
        t, v, change, show = self.ty("i64", "string", "(i64, string)", "f64", "(i32, i32)", "i64?", "bool")
        x, q, u = self.fresh("x"), "q", self.fresh("u")
        out = [f"{t} {x} = {v};"]
        ch = lambda name: change.replace("q", name) if t not in ("(i64, string)", "(i32, i32)") else change.replace("q.", name + ".")
        for _ in range(self.r(1, 3)):
            u = self.fresh("u")
            w = self.r(0, 5)
            if w == 0:
                out += ["{", f"    ref mut {t} {u} = mut {x};", f"    Fm::run(() => {{ {ch(u)} }});", f"    {ch(u)}", "    " + self.out(show(u)), "}"]
            elif w == 1:
                u2 = self.fresh("u")
                out += ["{", f"    ref mut {t} {u} = mut {x};", f"    ref mut {t} {u2} = mut {u};", f"    Fm::run(() => {{ {ch(u2)} }});", f"    {ch(u2)}", "}"]
            elif w == 2:
                out += ["Fm::run(() => {", f"    ref mut {t} {u} = mut {x};", f"    {ch(u)}", "    " + self.out(show(u)), "});"]
            elif w == 3:
                out += ["Fm::run(() => {", f"    {ch(x)}", "    Fm::run(() => {", f"        ref mut {t} {u} = mut {x};", f"        {ch(u)}", "    });", f"    {ch(x)}", "});"]
            elif w == 4:
                out += ["Fm::run(() => {", f"    {t} {u} = {x};", "    {", f"        ref mut {t} {u}r = mut {u};", f"        Fm::run(() => {{ {ch(u + 'r')} }});",
                        "    }", "    " + self.out(show(u)), "});"]
            else:
                out += [f"Fm::run(() => {{ {ch(x)} }});"]
            out.append(self.out(show(x)))
        if t == "(i64, string)":
            u = self.fresh("u")
            out += ["{", f"    ref mut i64 {u} = mut {x}.0;", f"    Fm::run(() => {{ {u}++; }});", f"    {u} += 2;", "}", self.out(show(x)),
                    "Fm::run(() => {", f"    {{ ref mut i64 {u}b = mut {x}.0; {u}b = 8; }}", f"    Fm::inc(mut {x}.0);", "});", self.out(show(x))]
        if t == "i64":
            out += [self.out(f"Fm::twice(own () => {x} + 1).toString()"), f"Fm::run(() => {{ ref i64 {u}c = {x}; {self.out(u + 'c.toString()')} }});"]
        return out

    def blk_base_lambda(self):
        """A lambda or a chain in the arguments of base(…) (R-7.17)."""
        self.need("Ba")
        b = self.fresh("b")
        z, s = self.fresh("z"), self.fresh("s")
        return self.pick([f"BaB {b} = new BaB({self.r(1, 9)}, [1, 2, 3]);", self.out(f"{b}.r.toString()")],
                         [f"i64 {z} = {self.r(1, 5)};", f"string {s} = {self.txt()};", f"BaC {b} = new BaC(mut {z}, mut {s});",
                          self.out(f'{b}.r.toString() + " " + {z}.toString() + " " + {s}')],
                         [f"BaD {b} = new BaD({self.txt()});", self.out(f"{b}.t")],
                         [f"BaE {b} = new BaE([1, 2, 3], {self.r(0, 4)});", self.out(f"{b}.r.toString()")])

    def blk_compare(self):
        """Vectors::compare into a variable that is itself an operand (R-8.2)."""
        self.need("Vectors")
        t = self.pick("i32", "i32", "i64")
        x, y, r = self.fresh("x"), self.fresh("y"), self.fresh("r")
        out = [f"{t} {x} = {self.r(1, 5)};", f"{t} {y} = {self.r(1, 5)};", f"i32 {r} = 7;"]
        for _ in range(self.r(2, 4)):
            to = self.pick(x, y, r) if t == "i32" else r
            up = self.pick(f"{x}++", f"{x}--", f"++{x}")
            out.append(f"{to} = Vectors::compare({self.pick(f'{x}, {y}', f'{x}, {x}', f'{y}, {x}', f'{x}, {up}', f'{up}, {x}', f'{up}, {y}')});")
            out.append(self.out(f'{x}.toString() + " " + {y}.toString() + " " + {r}.toString()'))
        return out

    def blk_int_f32(self):
        """The common type of i32 or ui32 and f32 is f64 (R-4.12)."""
        self.need("Wd")
        t = self.pick("i32", "i32", "ui32", "i16", "ui8")
        n, f = self.fresh("n"), self.fresh("f")
        val = str(16777216 + self.r(-1, 4)) if t in ("i32", "ui32") and self.chance(0.7) else str(self.r(0, 100))
        out = [f"{t} {n} = {val};", f"f32 {f} = {self.pick('0.0', '1.0', '16777216.0', '0.1')};"]
        for _ in range(self.r(2, 5)):
            a, b = self.pick((n, f), (f, n))
            out.append(self.pick(self.out(f"({a} {self.pick('+', '-', '*')} {b}).toString()"), self.out(f"({a} {self.pick('<', '<=', '==', '!=', '>', '>=')} {b}).toString()"),
                                 self.out(f"({n} > {f} ? {n} + {f} : {f}).toString()"), f"if ({a} {self.pick('<', '>', '==', '!=', '<=', '>=')} {b}) {{ {self.out(chr(34) + 'so' + chr(34))} }}"))
        k = self.fresh("k")
        out += [f"var {k} = {n} + {f};", f"{k} += 0.25;", self.out(f"{k}.toString()")]
        if t == "i32":
            out.append(self.out(f"Wd::order({n}, {f})"))
        return out

    def blk_ctor_line(self):
        """Constructors on one line with parameters of the same name (R-7.5)."""
        self.need("Ct")
        n = self.fresh("n")
        out = [f"i64 {n} = {self.r(1, 9)};"]
        for _ in range(self.r(2, 4)):
            out.append(self.out(self.pick(f"new CtA(new CtA({n})).k.toString()", f"new CtA({self.txt()}).k.toString()", f"new CtA({n}).k.toString()",
                                          f"new CtA(0.5, {n}).k.toString()", f"new CtG<i64>({n}).s", f"new CtG<i64>([{n}, 2]).s", f"new CtG<i64>({n}, 6).s",
                                          f"new CtB({self.txt()}).k.toString()", f"new CtB({n}).k.toString()", f"new CtG<string>({self.txt()}, 3).s")))
        return out

    def blk_stored(self):
        """Constructors that only store parameters and constants (M67): in any order, twice into the same field,
        references that are only lent, a base class, type arguments. cresi learns them the first time and runs
        them without a frame from then on, hence the loop."""
        n = self.fresh("n")
        if self.chance(0.25):
            self.need("Sb")
            v = [self.fresh("sb") for _ in range(self.r(2, 4))]
            made = [self.pick((f"SbOf<i64>", str(self.r(1, 9))), ("SbOf<string>", self.txt()), ("SbOf<shared Nt>", 'new Nt("sb")'), ("SbOf<i64>", "8")) for _ in v]
            body = [f"{t} {x} = new {t}({a});" for x, (t, a) in zip(v, made)]
            if self.chance(0.5):
                t, a = made[0]
                v.append(self.fresh("sb"))
                body.append(f"{t} {v[-1]} = {v[0]}.next({a});")
            body.append(self.out(" + ".join(f"{x}.has({y}).toString()" for x in v for y in v if x != y)))
            return [f"for (i64 {n} = 0; {n} < 3; {n}++) {{", *self.indent(body), "}"]
        c = self.fresh("St")
        fields, params, args, stores, before, after, shows = [], [], [], [], [], [], []
        for k in range(self.r(1, 4)):
            if self.chance(0.2):
                fields.append(f"Nt f{k};")
                params.append((f"own Nt p{k}", f"p{k}"))
                args.append(f'new Nt("own{k}")')
                stores.append([f"f{k} = p{k};"])
                shows.append(f"{{x}}.f{k}.n")
                continue
            t, value, _, show = self.ty()
            how = self.r(0, 9)
            if how < 2:
                fields.append(f"{t} f{k} = {value};")
            else:
                fields.append(f"{t} f{k};")
            if how < 1:
                pass
            elif how < 3:
                stores.append([f"f{k} = {self.TYPES[t][0](self)};"])
            else:
                lent = how > 7
                params.append((f"{'mut ' if lent else ''}{t} p{k}", f"{'mut ' if lent else ''}p{k}"))
                if lent or self.chance(0.3):
                    x = self.fresh("x")
                    before.append(f"{t} {x} = {value};")
                    after.append(show(x))
                    args.append(f"{'mut ' if lent else ''}{x}")
                else:
                    args.append(value)
                stores.append([f"f{k} = p{k};"])
                if self.chance(0.4):
                    stores[-1].insert(self.r(0, 1), f"f{k} = {self.TYPES[t][0](self)};")
            shows.append(show(f"{{x}}.f{k}"))
        self.rng.shuffle(stores)
        stores = [s for f in stores for s in f]
        end = [f'    destructor() {{ print("~{c}"); }}'] if self.chance(0.4) else []
        head = ", ".join(p for p, _ in params)
        self.decls.append("\n".join([f"class {c} {{", "public:", *self.indent(fields), f"    constructor({head}) {{ {' '.join(stores)} }}", *end, "}"]))
        use = c
        if self.chance(0.5):
            use = self.fresh("Su")
            bad = self.chance(0.5)
            body = ["g = q;"] + (['if (q == 2) { throw new Exception("stored"); }'] if bad else []) + ([self.pick("g = 7;", 'print("body");')] if self.chance(0.4) else [])
            end = [f'    destructor() {{ print("~{use}"); }}'] if self.chance(0.4) else []
            sub = self.chance(0.3)
            self.decls.append("\n".join([f"class {use} : {c} {{", "public:", "    i64 g;", *(['    Nt sub = new Nt("sub");'] if sub else []),
                                         f"    constructor({', '.join([p for p, _ in params] + ['i64 q'])}) : base({', '.join(a for _, a in params)}) {{ {' '.join(body)} }}", *end, "}"]))
            args.append(n)
            shows.append("{x}.g.toString()")
        x = self.fresh("st")
        make = [f"{use} {x} = new {use}({', '.join(args)});", self.out(' + " " + '.join(s.replace("{x}", x) for s in shows))]
        if use != c and bad:
            make = ["try {", *self.indent(make), "} catch (Exception e) {", "    " + self.out("e.message"), "}"]
        return [f"for (i64 {n} = 0; {n} < 3; {n}++) {{", *self.indent(before + make + [self.out(s) for s in after]), "}"]

    def blk_numbers(self):
        """Numbers without boxes (M67): cresi keeps fields and elements of a number type apart from other values. Vectors
        of T? that hold only numbers for now and then get null; objects with more fields than the mask has bits; static
        constants, whose literals stand in the code; numbers written into a range, which count from its start."""
        n, how = self.fresh("n"), self.r(0, 3)
        num = lambda t: self.TYPES[t][0](self)
        if how == 0:
            self.need("Map", "Vectors")
            t, v, m, s, x = self.pick("i64", "f64", "ui8", "bool", "char"), self.fresh("v"), self.fresh("m"), self.fresh("s"), self.fresh("x")
            size = self.r(1, 4)
            if self.chance(0.3):
                size = 2
                body = [f"{t}?[] {v} = [{num(t)}, null, {num(t)}];", f"Vectors::retain(mut {v}, ({t}? x) => x != null);"]
            else:
                body = [f"Map<i64, {t}?> {m} = new Map<i64, {t}?>();", *[f"{m}.put({k}, {num(t)});" for k in range(size)], f"{t}?[] {v} = {m}.values();"]
            if self.chance(0.4):
                body, v = body + [f"{t}?[] {v}_c = copy({v});"], f"{v}_c"
            for _ in range(self.r(1, 4)):
                k = self.r(0, size - 1)
                what = self.pick("push", "push", "set", "insert", "replace", "number", "swap")
                body.append({"push": f"{v}.push(null);", "set": f"{v}[{k}] = null;", "insert": f"{v}.insert({k}, null);", "replace": f"discard replace(mut {v}[{k}], null);",
                             "number": f"{v}.push({num(t)});", "swap": f"{v}.swap({k}, 0);"}[what])
                size += what in ("push", "insert", "number")
            body += [f'string {s} = "";', f'for ({t}? {x} : {v}) {{ {s} += {x} == null ? "null " : {x}.toString() + " "; }}', self.out(s)]
        elif how == 1:
            c, o, d = self.fresh("Nf"), self.fresh("o"), self.fresh("d")
            many = self.pick(self.r(2, 6), self.r(58, 70))
            fields = [(self.pick("i64", "i64", "f64", "ui8", "string" if self.chance(0.3) else "i32"), f"n{k}") for k in range(many)]
            self.decls.append("\n".join([f"class {c} {{", "public:", *[f"    {t} {f} = {num(t)};" for t, f in fields],
                                         f"    copy({c} o) {{ {' '.join(f'{f} = o.{f};' for _, f in fields)} }}", "    constructor() { }", "}"]))
            body = [f"{c} {o} = new {c}();"]
            near = fields[:2] + fields[-4:] + ([fields[61]] if many > 61 else [])
            for t, f in [self.pick(*near) for _ in range(self.r(2, 5))]:
                body.append(f"{o}.{f} = {num(t)};" if self.chance(0.5) else self.pick(*self.TYPES[t][1]).replace("q", f"{o}.{f}"))
            body += [f"{c} {d} = copy({o});", f"{d}.{near[-1][1]} = {num(near[-1][0])};"]
            body += [self.out(' + " " + '.join(f"{y}.{f}.toString()" if t != "string" else f"{y}.{f}" for t, f in dict.fromkeys(near))) for y in (o, d)]
        elif how == 2:
            c, v = self.fresh("Rw"), self.fresh("v")
            t = self.pick("i64", "i32", "ui8", "f64", "f32", "bool", "char", "string")
            self.decls.append("\n".join([f"class {c} {{", "public:", f"    static void set(mut Slice<{t}> s, i64 i, {t} x) {{ s[i] = x; }}",
                                         f"    static void fill(mut Slice<{t}> s, {t} x) {{ for (i64 i = 0; i < s.length; i++) {{ s[i] = x; }} }}",
                                         f"    static void last(mut Slice<{t}> s, {t} x) {{ set(mut s[s.length - 1..s.length], 0, x); }}", "}"]))
            size = self.r(3, 6)
            body = [f"{t}[] {v} = [{', '.join(num(t) for _ in range(size))}];"]
            for _ in range(self.r(1, 3)):
                a = self.r(0, size - 2)
                b = self.r(a + 1, size)
                i = self.r(0, b - a - 1)
                body.append(self.pick(f"{c}::set(mut {v}[{a}..{b}], {i}, {num(t)});", f"{c}::fill(mut {v}[{a}..{b}], {num(t)});", f"{c}::last(mut {v}[{a}..{b}], {num(t)});",
                                      f"{v}[{a}..{b}][{i}] = {num(t)};"))
            body.append(self.out(' + " " + '.join(f"{v}[{k}]" + ("" if t == "string" else ".toString()") for k in range(size))))
        else:
            c = self.fresh("Sc")
            consts = []
            for k in range(self.r(2, 5)):
                t = self.pick("i64", "i32", "ui8", "f64", "f32", "bool", "char", "i64?")
                minus = "-" if t in ("i64", "i32", "f64", "f32", "i64?") and self.chance(0.5) else ""
                consts.append((t, f"C{k}", "null" if t == "i64?" and self.chance(0.3) else minus + (num(t) if t != "i64?" else str(self.r(1, 9)))))
            first = next((x for x in consts if x[0] == "i64"), None)
            if first:
                consts.append(("i64", "SUM", f"{first[1]} * 2 + 1"))
            show = lambda t, e: f"Fm::so({e})" if t == "i64?" else f"{e}.toString()"
            inner = ' + " " + '.join(show(t, f) for t, f, _ in consts)
            self.need("Fm")
            self.decls.append("\n".join([f"class {c} {{", "public:", *[f"    static const {t} {f} = {v};" for t, f, v in consts], f"    static string all() {{ return {inner}; }}", "}"]))
            body = [self.out(f"{c}::all()"), self.out(' + " " + '.join(show(t, f"{c}::{f}") for t, f, _ in consts))]
            if first:
                x = self.fresh("x")
                body += [f"i64 {x} = {c}::{first[1]};", f"{x} += {n};", self.out(f"({x} * {c}::{first[1]}).toString()")]
        return [f"for (i64 {n} = 0; {n} < 3; {n}++) {{", *self.indent(body), "}"]

    def blk_columns(self):
        """A Map keeps its keys and its values apart, numbers without boxes (M67); an Entry is made when somebody looks
        at one. Keys and values of every kind, values that begin as numbers and get null, places from at and getOrPut
        behind gaps, several entries of one Map in sight at once, a Map that empties and starts again."""
        n, s, a, c = self.fresh("n"), self.fresh("s"), self.fresh("m"), self.fresh("Ec")
        self.need("Map", "Entry")
        own = self.fresh("Ky")
        keys = {own: (lambda i: f"new {own}({i})", "{x}.id.toString()"), "i64": (lambda i: str(i * wide), "{x}.toString()"), "i32": (lambda i: f"cast<i32>({i - 3})", "{x}.toString()"),
                "ui8": (lambda i: str(i % 256), "{x}.toString()"), "bool": (lambda i: "true" if i % 2 else "false", "{x}.toString()"),
                "char": (lambda i: "'" + chr(97 + i % 26) + "'", "{x}.toString()"), "string": (lambda i: f'"k{i}"', "{x}"),
                "f64": (lambda i: f"{i}.5", "{x}.toString()"), "(i64, string)": (lambda i: f'({i}, "x")', "{x}.0.toString()")}
        wide = self.pick(1, 1, 7, 4096)
        K = self.pick("i64", "i64", "i64", own, *keys)
        if K == own:
            # ein Schlüssel, der seine Freigabe zeigt
            self.decls.append("\n".join([f"class {own} {{", "    import Hashable;", f"    import Equatable<{own}>;", "public:", "    i64 id;", f"    constructor(i64 id) {{ this.id = id; }}",
                                         '    destructor() { print("~key" + id.toString()); }', f"    i64 hash() {{ return id % {self.r(2, 9)}; }}", f"    bool equals({own} o) {{ return id == o.id; }}", "}"]))
        V = self.pick("shared Nt", *["i64"] * (K != own), "f64", "ui8", "bool", "char", "f32", "i32", "string", "(i64, string)", "shared Nt", "i64?", "i64?", "f64?", "string?")
        base = V[:-1] if V in ("i64?", "f64?") else V
        value = lambda: "null" if base != V and self.chance(0.3) else self.TYPES[base][0](self)
        key, shown = keys[K]
        size = self.r(2, 7)
        some = lambda: key(self.r(0, size + 1))
        text = lambda x: f"{c}::opt({x})" if base != V else self.TYPES[V][2].replace("{x}", x)
        if V == "string?":
            self.need("Fm")
        E = f"Entry<{K}, {V}>"
        one = lambda e: shown.replace("{x}", f"{e}.key") + ' + "=" + ' + text(f"{e}.value")
        self.decls.append("\n".join([f"class {c} {{", "public:", f"    Map<{K}, {V}> m;", "    i64 calls = 0;", f"    constructor() {{ m = new Map<{K}, {V}>(); }}",
                                     *([f'    static string opt({V} x) {{ return x == null ? "null" : x.toString(); }}'] if base != V else []),
                                     f"    ref {E}? nth(i64 n) {{ i64 i = 0; for ({E} e : m) {{ if (i == n) {{ return e; }} i++; }} return null; }}",
                                     f'    static string one({E}? e) {{ return e == null ? "none" : {one("e")}; }}',
                                     f"    static string two({E} a, {E} b) {{ return {one('a')} + \"/\" + {one('b')}; }}", "}"]))
        h, m = self.fresh("h"), None
        if self.chance(0.5):
            make, m = f"{c} {h} = new {c}();", f"{h}.m"
        else:
            make, m = f"Map<{K}, {V}> {a} = new Map<{K}, {V}>();", a
        body = [make, f'string {s} = "";', *[f"{m}.put({key(k)}, {self.TYPES[base][0](self)});" for k in range(size)]]
        for _ in range(self.r(4, 10)):
            e, f, w = self.fresh("e"), self.fresh("f"), self.fresh("w")
            what = self.pick("put", "put", "remove", "remove", "get", "at", "place", "nested", "loop", "keys", "values", "clear", "entry", "split", "break")
            if what == "put":
                body.append(f"{m}.put({some()}, {value()});")
            elif what == "remove":
                body.append(f"discard {m}.remove({some()});")
            elif what == "get" and V != "string?":
                body.append(f'{{ {base}? {w} = {m}.get({some()}); {s} += {w} == null ? "- " : {self.TYPES[base][2].replace("{x}", w)} + " "; }}')
            elif what == "get":
                body.append(f"{s} += {m}.contains({some()}).toString();")
            elif what in ("at", "place") and V == "shared Nt":
                k = some()
                make = self.pick(value(), f"{{ return {value()}; }}")
                body.append(f"if ({m}.contains({k})) {{ {m}.at({k}).bump(); }}" if what == "at" else f"{m}.getOrPut({k}, () => {make}).bump();")
            elif what in ("at", "place"):
                k, change = some(), self.pick(*self.TYPES[base][1]) if base == V else f"q = {value()};"
                change = re.sub(r"\bq\b", w, change)
                if what == "at":
                    body.append(f"if ({m}.contains({k})) {{ ref mut {V} {w} = mut {m}.at({k}); {change} }}")
                else:
                    body.append(f"{{ ref mut {V} {w} = mut {m}.getOrPut({k}, () => {value()}); {change} }}")
            elif what == "nested":
                body.append(f"for ({E} {e} : {m}) {{ for ({E} {f} : {m}) {{ if ({m}.length() < 5) {{ {s} += {c}::two({e}, {f}) + \" \"; }} }} {s} += {one(e)}; }}")
            elif what == "loop":
                body.append(f"for ({E} {e} : {m}) {{ {s} += {one(e)} + \" \"; }}")
            elif what == "break":
                body.append(f"for ({E} {e} : {m}) {{ if ({m}.length() > {self.r(1, 6)}) {{ {self.pick('continue', 'break')}; }} {s} += {one(e)} + \",\"; }}")
            elif what == "split":
                body.append(f"for (({K} {e}, {V} {f}) : {m}) {{ {s} += {shown.replace('{x}', e)} + \":\" + {text(f)} + \" \"; }}")
            elif what == "keys" and K != own:
                body.append(f"for ({K} {e} : {m}.keys()) {{ {s} += {shown.replace('{x}', e)} + \" \"; }}")
            elif what == "values" and V != "shared Nt":
                body.append(f"for ({V} {e} : {m}.values()) {{ {s} += {text(e)} + \" \"; }}")
            elif what == "clear" and self.chance(0.4):
                body += [f"{m}.clear();", f"{m}.put({some()}, {value()});"]
            elif what == "entry" and m != a:
                body.append(f"{{ ref {E}? {e} = {h}.nth({self.r(0, 3)}); ref {E}? {f} = {h}.nth({self.r(0, 6)}); {s} += {c}::one({e}) + {c}::one({f}) + \" \"; }}")
        body += [f"for ({E} {(e := self.fresh('e'))} : {m}) {{ {s} += {one(e)} + \" \"; }}", self.out(f'{s} + {m}.length().toString()')]
        return [f"for (i64 {n} = 0; {n} < 3; {n}++) {{", *self.indent(body), "}"]

    def blk_lambda_result(self):
        """The result of a lambda takes its type (R-10.5, R-10.3): an own object becomes shared, a shared one weak, an
        i32 an f64, in `=> e` as in `{ return e; }` and with an inferred type. A Map keeps what getOrPut gets as it
        comes, so a value in the wrong form ends too early or too late, or is read as another number."""
        self.need("Map")
        n, m, s, f, x = self.fresh("n"), self.fresh("m"), self.fresh("s"), self.fresh("f"), self.fresh("x")
        made = lambda: f'new Nt("{self.pick("p", "q")}{self.r(0, 9)}")'
        V = self.pick("shared Nt", "shared Nt", "shared Nt", "shared Nt?", "weak Nt", "f64", "i64", "shared (Nt, i64)", "(shared Nt, i64)")
        before = {"f64": [f"i32 {s} = cast<i32>({n}) + 3;"], "i64": [f"i32 {s} = cast<i32>({n}) + 3;"]}.get(V, [f"shared Nt {s} = {made()};"])
        own = {"weak Nt": s, "f64": s, "i64": s, "shared (Nt, i64)": f"({made()}, {self.r(0, 9)})", "(shared Nt, i64)": f"({made()}, {self.r(0, 9)})"}.get(V) or made()
        other = {"f64": "2.5", "i64": "5000000000", "shared Nt?": self.pick("null", s)}.get(V, own if "(" in V else s)
        cond = f"{n} {self.pick('==', '!=', '<')} 1"
        named = self.chance(0.5) or V in ("weak Nt", "shared Nt?") or "(" in V
        both = [own, other] if self.chance(0.5) else [other, own]
        forms = [f"() => {own}", f"() => ({own})", f"() => {{ return {own}; }}", f"() => {{ if ({cond}) {{ return {both[0]}; }} return {both[1]}; }}"]
        if V in ("shared Nt", "shared Nt?", "f64", "i64"):
            forms.append(f"() => {cond} ? {both[0]} : {both[1]}")
        body = [f"Map<i64, {V}> {m} = new Map<i64, {V}>();", *before]
        for k in range(self.r(1, 3)):
            form = self.pick(*forms) if named else self.pick(*forms[3:])
            if self.chance(0.4) or not named:
                g = self.fresh("f")
                body += [f"{'var' if not named else f'Func<{V}>'} {g} = own {form};", f"discard {m}.getOrPut({k}, {g});"]
            else:
                body.append(f"discard {m}.getOrPut({k}, {form});")
        if V == "weak Nt":
            body += [f"{s} = {made()};", self.out(f"({m}.at(0).lock() == null).toString()")]
        elif V in ("f64", "i64"):
            body += [self.out(f"({m}.at(0) / {'2.0' if V == 'f64' else '2'}).toString()")]
        elif V == "(shared Nt, i64)":
            body += [f"shared Nt {x} = {m}.at(0).0;", f"{m}.clear();", self.out(f"{x}.n")]
        else:
            show = {"shared Nt": f"{x}.n", "shared Nt?": f'({x}?.n ?? "none")', "shared (Nt, i64)": f"{x}.0.n"}[V]
            body += [f"{V} {x} = {m}.at(0);", f"{m}.clear();" if self.chance(0.7) else f"discard {m}.remove(0);", self.out(show)]
        return [f"for (i64 {n} = 0; {n} < 3; {n}++) {{", *self.indent(body), "}"]

    def blk_failed_map(self):
        """The constructor of a class derived from Map or Set throws after some entries (R-9.13): they end like those of
        a finished one, after the destructors of the finished base classes, from the last to the first."""
        self.need("Map", "Set")
        n, a, c, k, i = self.fresh("n"), self.fresh("Fa"), self.fresh("Fc"), self.fresh("Fk"), self.fresh("i")
        self.decls.append("\n".join([f"class {k} {{", "    import Hashable;", f"    import Equatable<{k}>;", "public:", "    i64 id;", "    constructor(i64 id) { this.id = id; }",
                                     '    destructor() { print("~key" + id.toString()); }', f"    i64 hash() {{ return id % {self.r(2, 9)}; }}", f"    bool equals({k} o) {{ return id == o.id; }}", "}"]))
        K, key = self.pick((k, lambda x: f"new {k}({x})"), (f"shared {k}", lambda x: f"new {k}({x})"), ("i64", lambda x: x), ("string", lambda x: f'"k" + ({x}).toString()'))
        V, value = self.pick(("Nt", lambda: 'new Nt("v")'), ("shared Nt", lambda: self.pick('new Nt("v")', "keep")), ("i64", lambda: "7"), ("(shared Nt, i64)", lambda: "(keep, 1)"))
        whole = self.chance(0.7)
        T = f"Map<{K}, {V}>" if whole else f"Set<{K}>"
        put = lambda x: f"this.put({key(x)}, {value()});" if whole else f"this.add({key(x)});"
        end = lambda x: [f'    destructor() {{ print("~{x} " + this.length().toString()); }}'] if self.chance(0.6) else []
        gone = f" discard this.remove({key('1')});" if whole else f" this.remove({key('1')});"
        gone = gone if self.chance(0.5) else ""
        size = self.r(1, 5)
        self.decls.append("\n".join([f"class {a} : {T} {{", "public:", f"    constructor(i64 at, shared Nt keep) {{ for (i64 {i} = 0; {i} < {size}; {i}++) {{ {put(i)} }}{gone} if (at == 0) {{ throw new Exception(\"base\"); }} }}", *end(a), "}"]))
        self.decls.append("\n".join([f"class {c} : {a} {{", "public:", f"    constructor(i64 at, shared Nt keep) : base(at, keep) {{ {put('at + 20')}{self.pick('', ' ' + put('at + 30'))} if (at == 1) {{ throw new Exception(\"own\"); }} }}", *end(c), "}"]))
        s, x = self.fresh("s"), self.fresh("x")
        return [f'shared Nt {s} = new Nt("keep");', f"for (i64 {n} = 0; {n} < 3; {n}++) {{", *self.indent(["try {", f"    {c} {x} = new {c}({n}, {s});", "    " + self.out(f"{x}.length().toString()"),
                "} catch (Exception e) {", "    " + self.out("e.message"), "}"]), "}", self.out(f"{s}.n")]

    def blk_builtin(self):
        """Built-in methods in a loop (M67): cresi learns the call of a Map, a Set or a StringBuilder the first time;
        a vector or a text gets an instruction of its own. Receivers behind ?., gaps in a Map, another class at the
        same place, a result bool that is a value."""
        n, j, s = self.fresh("n"), self.fresh("j"), self.fresh("s")
        kind = self.pick("map", "map", "set", "vector", "vector", "text")
        maybe = self.chance(0.35)
        q, no = ("?.", lambda x: f" ?? {x}") if maybe else (".", lambda x: "")
        yes = lambda e: f"({e}{no('false')}).toString()"
        num = lambda e: f"({e}{no('-1')}).toString()"
        rounds = self.r(3, 5)
        body = [f'string {s} = "";']
        if kind in ("map", "set"):
            self.need("Map", "Set", "Entry")
            m = self.pick(self.r(3, 40), self.r(3, 40), 200)
            K, key = self.pick(("i64", lambda i: f"({i}) % {m} * {self.step}"), ("i64", lambda i: f"({i}) % {m} * {self.step}"),
                               ("string", lambda i: f'"k" + (({i}) % {m}).toString()'), ("f64", lambda i: f"cast<f64>(({i}) % {m}) / 2.0"),
                               ("i32", lambda i: f"cast<i32>(({i}) % {m})"), ("(i64, string)", lambda i: f'(({i}) % {m}, "x")'), ("bool", lambda i: f"({i}) % 2 == 0"))
            self.step = self.pick(1, 7, 4096, 65536)
            a = self.fresh("m")
            V = self.pick("i64", "string", "(i64, string)", "shared Nt") if kind == "map" else ""
            T = f"Map<{K}, {V}>" if kind == "map" else f"Set<{K}>"
            made = f"new {T}()"
            if self.chance(0.25):
                sub = self.fresh("Bm")
                self.decls.append(f"class {sub} : {T} {{\npublic:\n    constructor() {{ }}\n}}")
                made = f"new {sub}()"
            body.append(f"{T}{'?' if maybe else ''} {a} = " + (f"{n} == 1 ? null : {made};" if maybe else f"{made};"))
            step = self.pick(1, 3, 5)
            i = f"{j} * {step} + {n}"
            inner = [f"{a}{q}put({key(i)}, {self.TYPES[V][0](self)});" if kind == "map" else f"{a}{q}add({key(i)});"]
            window = m == 200 and self.chance(0.7)
            if window:
                # nur die letzten Schlüssel bleiben: viele Lücken bei wenigen Einträgen
                inner.append(f"{'discard ' if kind == 'map' else ''}{a}{q}remove({key(f'({j} - {self.r(1, 6)}) * {step} + {n}')});")
                inner.append(f"{s} += {yes(f'{a}{q}contains({key(i)})')};")
            for _ in range(self.r(1, 4)):
                k = key(f"{j} * {self.pick(1, 2, 7)} + {self.r(0, 9)}")
                w = self.r(0, 4)
                if w == 0:
                    inner.append(f"if ({j} % {self.r(2, 5)} == 0) {{ {'discard ' if kind == 'map' else ''}{a}{q}remove({k}); }}")
                elif w == 1:
                    inner.append(f"{s} += {yes(f'{a}{q}contains({k})')};")
                elif w == 2:
                    inner.append(f"{s} += {num(f'{a}{q}length()')};")
                elif kind == "map":
                    inner.append(f"{s} += {a}{q}get({k}) == null ? \"-\" : \"+\";")
            body += [f"for (i64 {j} = 0; {j} < {90 if window else self.pick(6, 20, 90)}; {j}++) {{", *self.indent(inner), "}"]
            e = self.fresh("e")
            if maybe:
                body.append(f"if ({a} != null) {{ for ({f'Entry<{K}, {V}>' if kind == 'map' else K} {e} : {a}) {{ {s} += \".\"; }} }}")
            else:
                show = self.TYPES[V][2].replace("{x}", f"{e}.value") if kind == "map" else ""
                shown = {"i64": "{x}.toString()", "string": "{x}", "f64": "{x}.toString()", "i32": "{x}.toString()", "bool": "{x}.toString()", "(i64, string)": "{x}.0.toString()"}[K]
                body.append(f"for ({f'Entry<{K}, {V}>' if kind == 'map' else K} {e} : {a}) {{ {s} += {shown.replace('{x}', e + '.key' if kind == 'map' else e)}{f' + {show}' if show else ''} + \" \"; }}")
        elif kind == "vector":
            T, _, _, show = self.ty("i64", "i32", "ui8", "f64", "bool", "char", "string", "(i64, string)", "shared Nt")
            value = lambda: self.TYPES[T][0](self)
            a = self.fresh("v")
            v0 = f"[{', '.join(value() for _ in range(self.r(3, 5)))}]"
            body.append(f"{T}[]{'?' if maybe else ''} {a} = " + (f"{n} == 1 ? null : {v0};" if maybe else f"{v0};"))
            inner = []
            for _ in range(self.r(3, 6)):
                w = self.r(0, 9)
                if w == 0:
                    inner.append(f"{a}{q}push({value()});")
                elif w == 1:
                    inner += [f"{a}{q}insert({self.pick('0', '1', j)}, {value()});"]
                elif w == 2:
                    inner.append(f"{a}{q}swap({self.pick('0', '1')}, {self.pick('0', '2')});")
                elif w == 3:
                    x = self.fresh("x")
                    get = f"{a}{q}{self.pick('pop()', 'remove(0)', 'remove(1)')}"
                    inner += [f"{T}{'?' if maybe else ''} {x} = {get};", f"{a}{q}push({value()});"]
                    inner.append(f"{s} += {x} == null ? \"-\" : \"+\";" if maybe else f"{s} += {show(x)};")
                elif w == 4:
                    inner.append(f"{s} += {yes(f'{a}{q}isEmpty()')};")
                elif w == 5:
                    inner.append(f"{s} += {yes(f'{a}{q}contains({value()})')};")
                elif w == 6:
                    inner.append(f"{s} += ({a}{q}indexOf({value()}) ?? -1).toString();")
                elif w <= 8:
                    inner.append(f"{s} += {num(f'{a}{q}length')};")
                else:
                    inner.append(f"{s} += {a}{q}{self.pick('first', 'last')}() == null ? \"-\" : \"+\";")
            body += [f"for (i64 {j} = 0; {j} < 3; {j}++) {{", *self.indent(inner), "}"]
            body.append(f"{s} += {num(f'{a}{q}length')};")
        else:
            a = self.fresh("t")
            v0 = f'{self.txt()} + "{self.pick("ab", "é😀", "  ", "Zz")}"'
            body.append(f"string{'?' if maybe else ''} {a} = " + (f"{n} == 1 ? null : {v0};" if maybe else f"{v0};"))
            part = lambda: self.pick('"a"', '"b"', '""', '"é"', '"Zz"')
            for _ in range(self.r(3, 6)):
                w = self.r(0, 5)
                if w == 0:
                    ask = self.pick("startsWith", "endsWith", "contains")
                    body.append(f"{s} += {yes(f'{a}{q}{ask}({part()})')};")
                elif w == 1:
                    body.append(f"{s} += {yes(f'{a}{q}isEmpty()')};")
                elif w == 2:
                    body.append(f"{s} += {a}{q}{self.pick('toUpper()', 'toLower()', 'trim()', 'substring(0, 2)', 'substring(1, 3)', 'toString()')}" + (' ?? "-";' if maybe else ";"))
                elif w == 3:
                    body.append(f"{s} += ({a}{q}indexOf({part()}) ?? -1).toString();")
                elif w == 4:
                    body.append(f"{s} += {num(f'{a}{q}length')};")
                else:
                    c = self.pick("isLetter", "isUpper", "isLower", "isDigit", "isWhitespace")
                    body.append(f"{s} += {self.txt()}[0].{c}().toString() + ({n} - 2).abs().toString() + (cast<f64>({n}) / 2.0).min(0.75).toString();")
        return [f"for (i64 {n} = 0; {n} < {rounds}; {n}++) {{", *self.indent(body + [self.out(s)]), "}"]

    def blk_owner_tuple(self):
        """ref mut to a tuple with an object: each object has one owner at every statement (R-5.17)."""
        x, w = self.fresh("x"), self.fresh("w")
        nt = lambda: f'new Nt("o{self.r(0, 9)}")'
        decl, p = self.pick((f"(Nt, i64)[] {x} = [({nt()}, 1), ({nt()}, 2)];", f"{x}[{self.r(0, 1)}]"), (f"(Nt, i64) {x} = ({nt()}, 4);", x),
                            (f"((Nt, i64), i64) {x} = (({nt()}, 4), 5);", x + ".0"), (f"BxP {x} = new BxP();", x + ".p"))
        if decl.startswith("BxP"):
            self.need("Bx")
        n = self.fresh("n")
        out = [decl, f"i64 {n} = 10;", "{", f"    ref mut (Nt, i64) {w} = mut {p};"]
        if self.chance(0.3):
            out.append(f"    ref mut (Nt, i64) {w}2 = mut {w};")
            w += "2"
        for _ in range(self.r(2, 5)):
            out.append("    " + self.pick(f"{w}.0 = {nt()};", f"{w}.1++;", f"{w}.0.k = 9;", f"{n} = {w}.1;", f"{n} = {n} + 1;",
                                          self.out(f"({n} + {w}.0.k + {w}.1).toString()"), f"discard replace(mut {w}.0, {nt()});"))
        if self.chance(0.6):
            # no block of its own: the binding lives until the end of the function
            out.remove("{")
            return [*(y.strip() for y in out), f"{n} = 5;", self.out(f"{w}.0.n + {w}.1.toString() + {n}.toString()")]
        out += ["}", self.out(f"{p}.0.n + {p}.1.toString()")]
        if decl.startswith("(Nt, i64)[]"):
            out += [f"for (mut (Nt, i64) e : mut {x}) {{ e.1++; e.0 = {nt()}; }}", self.out(f"{x}[0].0.n + {x}[1].1.toString()")]
        return out

    def blk_shared_tuple(self):
        """A shared tuple in a loop, from a call and as the carrier of a place: it is locked and unpacked,
        and the reference the call returned ends with the statement (R-4.23, R-5.14)."""
        self.need("St")
        a, h, b = self.fresh("a"), self.fresh("h"), self.fresh("b")
        out = [f'shared (Nt, i64) {a} = (new Nt("t1"), 2);', f'shared Nt {b} = new Nt("o1");', f"StH {h} = new StH({a}, {b});"]
        for _ in range(self.r(2, 4)):
            w = self.r(0, 9)
            if w == 0:
                out.append(self.out(f"same({a}, {h}.get()).toString()"))
            elif w == 1:
                out.append(self.out(f"same({self.pick(f'{h}.part()', b)}, {h}.part()).toString()"))
            elif w == 2:
                out.append(self.out(f"same({h}.maybe({self.pick('true', 'false')}), {b}).toString()"))
            elif w == 3:
                out.append(f"Fm::inc(mut {h}.get().1);")
            elif w == 4:
                out.append(f"{h}.get().1 {self.pick('+= 100', '-= 3', '= 7')};")
            elif w == 5:
                out.append(self.pick(f"{h}.get().1++;", f"--{h}.get().1;"))
            elif w == 6:
                out.append(self.pick(f"{h}.get().0.k = 7;", f"{h}.get().0.bump();", f"Fm::inc(mut {h}.part().k);", f"{h}.part().k += 5;"))
            elif w == 7:
                out.append(self.out('StH::make("m").0.n + StH::make("n").1.toString()'))
            else:
                v, x = self.fresh("v"), self.fresh("x")
                out.append(f'shared (Nt, i64)[] {v} = [{a}, (new Nt("t2"), 6), StH::make("t3")];')
                typ = self.pick("(Nt, i64)", "(Nt, i64)", "shared (Nt, i64)", "mut (Nt, i64)")
                src = f"mut {v}" if typ.startswith("mut") else v
                body = [self.out(f"{x}.0.n + {x}.0.k.toString() + {x}.1.toString()")]
                if typ[0] != "(":
                    body.insert(0, self.pick(f"{x}.1 += 10;", f"{x}.0.bump();"))
                if typ.startswith("mut"):
                    # ein veränderlicher Borrow eines geteilten Elements ist nicht erlaubt
                    typ, src = "shared (Nt, i64)", v
                out += [f"for ({typ} {x} : {src}) {{", *self.indent(body), "}", self.out(f"{v}[0].1.toString()")]
            out.append(self.out(f'{a}.1.toString() + " " + {a}.0.k.toString() + {b}.k.toString()'))
        return out

    def blk_copy_tuple(self):
        """A tuple with a shared part is copyable: storing it leaves the source as it is (R-5.26)."""
        self.need("Ct2")
        a, t = self.fresh("a"), self.fresh("t")
        T = "(shared Nt, i64)"
        out = [f'shared Nt {a} = new Nt("c1");', f"{T} {t} = ({a}, 1);"]
        for _ in range(self.r(2, 4)):
            u = self.fresh("u")
            w = self.r(0, 8)
            show = lambda x: self.out(f"{x}.0.n + {x}.0.k.toString() + {x}.1.toString()")
            if w == 0:
                out += [f"{T} {u} = {t};", f"{u}.1 += 10;", show(u)]
            elif w == 1:
                out += [f"{T} {u} = (new Nt(\"c2\"), 5);", f"{u} = {t};", f"{u}.0.bump();", show(u)]
            elif w == 2:
                out += [f"{T}[] {u} = [{t}, {t}];", f"{u}.push({t});", f"{u}[1].1 = 9;", show(u + "[1]"), show(u + "[2]")]
            elif w == 3:
                out += [f"CtTwo {u} = new CtTwo({t});", show(u + ".p"), show(u + ".q")]
            elif w == 4:
                out += [f"CtKeep<{T}> {u} = new CtKeep<{T}>({t});", f"{u}.a.1 = 8;", show(u + ".a"), show(u + ".b")]
            elif w == 5:
                out.append(self.out(f"CtTwo::own1({t}).toString()"))
            elif w == 6:
                out += [f"{T} {u} = CtTwo::back({t});", f"{u}.1--;", show(u)]
            elif w == 7:
                out += [f"({T}, i64) {u} = ({t}, 2);", f"{u}.0.1 = 6;", show(u + ".0")]
            else:
                out += [f"{T}? {u} = {self.pick('true', 'false')} ? {t} : null;", self.out(f'({u} == null ? "null" : {u}.0.n + {u}.1.toString())')]
            out.append(show(t))
        return out

    def blk_temporaries(self):
        """The temporaries of a statement or a condition end at its end, the last created first (R-5.14)."""
        nt = lambda: f'new Nt("{self.pick("d", "e", "f")}{self.r(0, 99)}")'
        out = []
        pair = lambda: f"{nt()}.get() + {nt()}.get()"
        for _ in range(self.r(2, 4)):
            r = self.fresh("r")
            cond = self.pick(f"{pair()} > {self.r(0, 3)}", f"{nt()}.equals({nt()})", f"{nt()} == {nt()}", f"Fm::yes({nt()}.get() < {nt()}.get())")
            w = self.r(0, 8)
            if w == 0:
                out += [f"if ({cond}) {{", "    " + self.out('"then"'), "} else {", "    " + self.out('"else"'), "}"]
            elif w == 1:
                out += [f"i64 {r} = 0;", f"while ({r} < 2 && {pair()} > 1) {{", f"    {r}++;", "    " + self.out(f"{r}.toString()"), "}"]
            elif w == 2:
                out += [f"i64 {r} = 0;", "do {", f"    {r}++;", "    " + self.out(f"{r}.toString()"), f"}} while ({r} < 2 && ({cond}));"]
            elif w == 3:
                out.append(self.out(f'(({cond}) ? "yes" : "no")'))
            elif w == 4:
                out += [f"i64 {r} = {pair()} + {nt()}.get();", self.out(f"{r}.toString()")]
            elif w == 5:
                out += [f"switch ({pair()}) {{", "    case 2:", "        " + self.out('"two"'), "    default:", "        " + self.out('"more"'), "}"]
            elif w == 6:
                out.append(self.out(f"Fm::val(() => {pair()}).toString()"))
            elif w == 7:
                out += [f"for (i64 {r} = {pair()}; {r} < 4 && {nt()}.get() == 1; {r} += {nt()}.get()) {{", "    " + self.out(f"{r}.toString()"), "}"]
            else:
                out += [f"if ({cond} && {nt()}.get() == 1 || {pair()} == 5) {{", "    " + self.out('"then"'), "}"]
        return out

    def blk_deep_tuple(self):
        """A tuple element is a place however deep it is (R-4.49)."""
        self.need("Tm")
        d = self.r(4, 8)
        t, v = "(i64, i64)", "(1, 2)"
        for k in range(d - 1):
            t, v = f"({t}, i64)", f"({v}, {k + 3})"
        x = self.fresh("t")
        kind = self.r(0, 2)
        decl, p = [(f"{t} {x} = {v};", x), (f"({t})[] {x} = [{v}, {v}];".replace(f"({t})[]", f"{t}[]"), f"{x}[1]"), (f"{t} {x} = {v};", x)][kind]
        deep = p + ".0" * (d - 1)
        out = [decl]
        ops = [f"{deep}.0 = 50;", f"{deep}.1 += 5;", f"{deep}.0++;", f"Fm::inc(mut {deep}.1);", f"{{ ref mut i64 r = mut {deep}.0; r = r * 2; }}",
               f"{{ ref mut (i64, i64) r = mut {deep}; r.1 = 9; }}", f"discard replace(mut {deep}.1, 33);", f"Fm::run(() => {{ {deep}.1 = 77; Fm::inc(mut {deep}.1); }});",
               f"Tm::two(mut {deep}.0, mut {deep}.1);"]
        out += [self.pick(*ops) for _ in range(self.r(2, 5))]
        out.append(self.out(f'{deep}.0.toString() + " " + {deep}.1.toString() + " " + {p}.1.toString() + " " + {deep[:-2]}.1.toString()'))
        return out

    def blk_long(self):
        """Many operands, branches or nested blocks: no runtime may fail or slow down on their number (R-1.5)."""
        n = self.pick(40, 70, 150, 300)
        x = self.fresh("x")
        out = [f"i64 {x} = {self.r(0, 5)};"]
        # a chain that is the value of a variable is lowered in another way than one inside a call
        show = lambda t, e, how: [f"{t} {x}r = {e};", self.out(f"{x}r{how}")] if self.chance(0.6) else [self.out(f"({e}){how}")]
        w = self.r(0, 7)
        if w == 0:
            # a sum of f64 is one C expression without a check per term; cl gives up on about 1,500 levels
            n = self.pick(n, 2000, 2000)
            if self.r(0, 2):
                out.append(f"f64 {x}d = 0.5;")
                out += show("f64", " + ".join([x + "d"] * n), ".toString()")
            else:
                out += show("i64", " + ".join([x] * n), ".toString()")
        elif w == 1:
            out += [f"string {x}s = {x}.toString();", *show("string", " + ".join([x + "s"] * n), ".length.toString()")]
        elif w == 2:
            out += show("bool", " && ".join([f"{x} >= 0"] * n), ".toString()")
        elif w == 3:
            out += show("bool", " || ".join(f"{x} == {k + 9}" for k in range(n)), ".toString()")
        elif w == 4:
            out.append(f"if ({x} == 0) {{ {x} = 100; }} " + " ".join(f"else if ({x} == {k + 1}) {{ {x} = {k}; }}" for k in range(n)))
            out.append(self.out(f"{x}.toString()"))
        elif w == 5:
            out.append(f"i64 {x}r = " + " : ".join(f"{x} == {k} ? {k + 1}" for k in range(n)) + " : -1;")
            out.append(self.out(f"{x}r.toString()"))
        elif w == 6:
            m = min(n, 150)
            out.append("".join(f"if ({x} >= {0}) {{ " for _ in range(m)) + self.out(f"{x}.toString()") + " }" * m)
        else:
            f = self.fresh("i")
            out += [f"i64 {f} = 0;", self.out(f"({' + '.join([f'Fm::up(mut {f}, 1)'] * min(n, 150))}).toString()")]
        return out

    def blk_range_bounds(self):
        """The first part of a range or of the arguments counts as it was evaluated, also when the
        second part changes the same variable (R-8.2, R-8.7)."""
        self.need("Bx")
        v, s = self.fresh("v"), self.fresh("s")
        out = [f"i64[] {v} = [0, 1, 2, 3, 4, 5, 6, 7];", f'string {s} = "abcdefgh";']
        for _ in range(self.r(2, 4)):
            i, lo, d = self.fresh("i"), self.r(1, 3), self.r(1, 3)
            known = self.chance(0.6)
            if known:
                out.append(f"i64? {i} = Fm::yes(true) ? {lo} : null;")
                to = self.pick(f"take(mut {i}) + {d}", f"replace(mut {i}, {self.pick('null', '1', '6')}) + {d}")
            else:
                out.append(f"i64 {i} = {lo};")
                to = self.pick(f"++{i} + {d}", f"{i}++ + {d}", f"Bx::add(mut {i}, {d})", f"replace(mut {i}, 7) + {d}")
            a = self.pick(i, i, f"({i})", f"{i} - 1")
            z = self.fresh("z")
            use = self.pick([f"Slice<i64> {z} = {v}[{a}..{to}];", self.out(f'{z}.length.toString() + " " + {z}[0].toString()')],
                            [f"Slice<i64> {z} = {v}[{a}..{to}];", self.out(f'{z}.length.toString() + " " + {z}[0].toString()')],
                            [self.out(f"{s}.substring({a}, {to})")], [f"for (i64 {z} : {v}[{a}..{to}]) {{ " + self.out(f"{z}.toString()") + " }"],
                            [self.out(f"Bx::pair({a}, {to}).toString()")])
            out += [f"if ({i} != null) {{", *["    " + u for u in use], "}"] if known else use + [self.out(f"{i}.toString()")]
        return out

    def blk_tuple_write(self):
        """The right side writes another element of the tuple it is stored in (R-8.4, R-8.8)."""
        x = self.fresh("v")
        t, a, b = self.pick(("i64", "10", "20"), ("f64", "0.5", "1.5"), ("i32", "3", "4"))
        one = "1.0" if t == "f64" else "1"
        decl, p = self.pick((f"({t}, {t})[] {x} = [({a}, {b}), ({b}, {a})];", f"{x}[0]"), (f"({t}, {t}) {x} = ({a}, {b});", x))
        out = [decl]
        for _ in range(self.r(2, 4)):
            i, j = self.pick(("0", "1"), ("1", "0"))
            up = self.pick(f"{p}.{j}++", f"++{p}.{j}") if t != "f64" else f"replace(mut {p}.{j}, {p}.{j} + 1.0)"
            out.append(self.pick(f"{p}.{i} = {up};", f"{p}.{i} = {up} + {one};", f"{p}.{i} += {up};", f"{p}.{i} = {p}.{i} + {up};"))
            out.append(self.out(f'{p}.0.toString() + " " + {p}.1.toString()'))
        return out

    # ------------------------------------------------------------ blocks that end the program

    def end_bad_temporary(self):
        """The destructor of a temporary throws while the statement has made a value already (R-9.11)."""
        self.need("Bad")
        x = self.fresh("x")
        return self.pick(
            [f'Nt {x} = new Bad().make("r");', self.out(f"{x}.n")], [f'shared Nt {x} = new Bad().share("r");', self.out(f"{x}.n")],
            [f'(Nt, i64) {x} = new Bad().pair("r");', self.out(f"{x}.0.n")], [f'string {x} = new Bad().text("r");', self.out(x)],
            [f'Func<Nt> {x} = own () => new Bad().make("r");', f"Nt {x}n = {x}();", self.out(f"{x}n.n")],
            [f'Func<(Nt, i64)> {x} = own () => new Bad().pair("r");', f"(Nt, i64) {x}n = {x}();", self.out(f"{x}n.0.n")],
            [f'Nt {x} = new Nt("old");', f'{x} = new Bad().make("r");', self.out(f"{x}.n")],
            [f'Nt[] {x} = [new Nt("old")];', f'{x}.push(new Bad().make("r"));', self.out(f"{x}[0].n")],
            [f'Nt[] {x} = [new Bad().make("r"), new Nt("s")];', self.out(f"{x}[0].n")],
            [f'if (new Bad().make("r").k == 1) {{ {self.out(chr(34) + "then" + chr(34))} }}'],
            [f"i64 {x} = new Bad().k;", self.out(f"{x}.toString()")],
            [f'for (i64 {x} = 0; {x} < 2; {x} += new Bad().k) {{ Nt t = new Nt("t"); {self.out(x + ".toString()")} }}'],
            [f'Fm::run(() => {{ Nt a = new Nt("in"); Nt b = new Bad().make("r"); {self.out("b.n")} }});'])

    def end_bad_destructor(self):
        """A constructor throws and a destructor of the finished base part fails; the rest still runs (R-7.23)."""
        self.need("Ch")
        c = self.fresh("Cc")
        depth = self.r(2, 4)
        bad = self.r(0, depth - 2)
        inner_bad = self.chance(0.7)
        for k in range(depth):
            last = k == depth - 1
            n = f"{c}{k}"
            fields = [f'    ChF f{k}{j} = new ChF("{k}{j}");' for j in range(self.r(0, 2))]
            late = self.chance(0.4)
            ctor = []
            if late:
                fields.append(f"    ChF g{k};")
                ctor.append(f'g{k} = new ChF("g{k}");')
            ctor.append(f'print("ctor {k}");')
            if last:
                ctor.append(self.pick('throw new ChE("C");', 'Fm::run(() => { throw new Exception("C"); });', "discard Fm::bad(true);"))
            d = f'print("~C{k}");' + (' throw new Exception("D");' if k == bad and inner_bad else "")
            self.decls.append(f"class {n}{f' : {c}{k - 1}' if k else ''} {{\npublic:\n" + "\n".join(fields) + ("\n" if fields else "")
                              + f"    constructor() {{ {' '.join(ctor)} }}\n    destructor() {{ {d} }}\n}}")
        x = self.fresh("x")
        return ['ChF z = new ChF("z");', "try {", f"    {c}{depth - 1} {x} = new {c}{depth - 1}();", "    " + self.out('"no"'), "} catch (Exception e) {",
                "    " + self.out('"caught"'), "} finally {", "    " + self.out('"finally"'), "}", self.out("z.n")]

    def end_return_lost(self):
        """The value of a return does not arrive, because the cleanup of the method fails: it is
        released there, in its place among the variables (R-9.11, R-9.14)."""
        self.need("Ch")
        c, r = self.fresh("Rl"), self.fresh("r")
        t, value, show = self.pick(("ChF", 'new ChF("r")', f"{r}.n"), ("(ChF, ChF)", '(new ChF("r"), new ChF("t"))', f"{r}.1.n"),
                                   ("ChF[]", '[new ChF("r"), new ChF("t")]', f"{r}.length.toString()"), ("ChF?", 'new ChF("r")', f'({r} == null ? "null" : {r}.n)'))
        fails = self.pick(' throw new Exception("D");', ' throw new Exception("D");', "")
        self.decls.append(f"class {c}B {{\npublic:\n    destructor() {{ print(\"~B\");{fails} }}\n}}")
        names = ['ChF a = new ChF("a");', f"{c}B b = new {c}B();", 'ChF d = new ChF("d");']
        self.rng.shuffle(names)
        cut = self.r(0, 2)
        way = self.pick([f"return {value};"], [f"{t} v = {value};", "return v;"], ["try {", f"    return {value};", "} finally {", '    print("finally");', "}"])
        inner = names[cut:] + way
        if self.chance(0.5):
            inner = ["for (i64 i = 0; i < 2; i++) {", *["    " + x for x in inner], "}", f"return {value};"] if self.chance(0.5) \
                else ["if (Fm::yes(true)) {", *["    " + x for x in inner], "}", f"return {value};"]
        self.decls.append(f"class {c} {{\npublic:\n    static {t} go() {{\n" + "\n".join("        " + x for x in names[:cut] + inner) + "\n    }\n}")
        return ['ChF o = new ChF("o");', f"{t} {r} = {c}::go();", self.out(show), self.out("o.n")]

    def end_deep(self):
        """A call that cannot begin (StackOverflowError) releases the arguments it owns (R-9.11)."""
        self.need("Dp")
        c, x = self.fresh("count"), self.fresh("x")
        r = f"new DpR({c})"
        call = self.pick([f"i64 {x} = Dp::deep({r}, 0);"], [f"i64 {x} = Dp::more(\"a\", {r}, [{r}, {r}], 0);"], [f'i64 {x} = Dp::tuple(({r}, "b"), 0);'],
                         [f"i64 {x} = Dp::held({r}, 0);"], [f"i64 {x} = Dp::any({r}, 0);"], [f"i64 {x} = Dp::value({r}, 0);"], [f"DpNode {x} = new DpNode({r});"],
                         [f'DpPair {x} = new DpPair("s", {r}, ({r}, 1));'], [f"i64 {x} = new DpSub().go({r}, 0);"], [f"DpBase b = new DpSub();", f"i64 {x} = b.go({r}, 0);"])
        return [f"shared DpCount {c} = new DpCount();", "try {", *self.indent(call), "    " + self.out('"no"'), "} finally {",
                "    " + self.out(f"{c}.alive.toString()"), "}"]

    def end_argument_lock(self):
        """A shared field with its bare name as an argument is locked until the call ends (R-5.10)."""
        c = self.fresh("Al")
        late = self.pick("k.bump();", "k.k = 5;", 'k.n = "other";', "k.during(() => {});", "")
        arg = self.pick("h", "h", "v[0]", "t.0", "this.h")
        res = self.pick(("i64", "return b.k;"), ("string", "return b.n;"), ("bool", "return b.k == 1;"), ("f64", "return 0.5;"))
        self.decls.append(f"""class {c} {{
public:
    shared Nt h = new Nt("h");
    shared Nt[] v = [];
    (shared Nt, i64) t = (new Nt("t"), 1);
    constructor() {{ v.push(h); t.0 = h; }}
    static {res[0]} plain(Nt b, i64 k) {{ {res[1]} }}
    static {res[0]} late(Nt b, {c} m) {{ m.touch(); {res[1]} }}
    void touch() {{ shared Nt k = {self.pick("h", "v[0]", "t.0")}; print("touch"); {late} }}
    void go() {{
        {self.out(f'{c}::plain({arg}, 1)' + ('' if res[0] == 'string' else '.toString()'))}
        {self.out(f'{c}::late({arg}, this)' + ('' if res[0] == 'string' else '.toString()'))}
        {self.out('h.n')}
    }}
}}""")
        o = self.fresh("o")
        return [f"{self.pick('', 'shared ')}{c} {o} = new {c}();", f"{o}.go();", self.out('"end"')]

    def end_borrow_order(self):
        """Variables and locks of a block end together, the last first; the destructor of a variable
        declared behind a ref still meets its lock (R-5.23)."""
        self.need("Lk")
        k, r, d = self.fresh("k"), self.fresh("r"), self.fresh("d")
        what = self.r(0, 2)
        ref, show = self.pick((f"ref i64[] {r} = {k}.items;", f"{r}.length"), (f"Slice<i64> {r} = {k}.items[0..2];", f"{r}.length"), (f"ref Nt {r} = {k}.b;", f"{r}.k"),
                              (f"ref (i64, i64) {r} = {k}.t;", f"{r}.0"), (f"ref LkK {r} = {k};", f"{r}.items.length"))
        dl = f"LkD {d} = new LkD({k}, {what});"
        lines = [ref, dl] if self.chance(0.6) else [dl, ref]
        w = self.r(0, 3)
        if w == 0:
            return [f"shared LkK {k} = new LkK();", "{", *self.indent(lines), "    " + self.out(f"{show}.toString()"), "}", self.out(f"{k}.items.length.toString() + {k}.s")]
        if w == 1:
            return [f"shared LkK {k} = new LkK();", self.out("Fm::val(() => { " + " ".join(lines) + f" return {show}; }}).toString()"), self.out(f"{k}.items.length.toString() + {k}.s")]
        if w == 2:
            c = self.fresh("Bo")
            self.decls.append(f"class {c} {{\npublic:\n    static i64 go(shared LkK {k}, bool early) {{\n" + "\n".join("        " + x for x in lines)
                              + f"\n        if (early) {{ return {show} + 1; }}\n        {self.out(chr(34) + 'late' + chr(34))}\n        return {show};\n    }}\n}}")
            return [f"shared LkK {k} = new LkK();", self.out(f"{c}::go({k}, {self.pick('true', 'false')}).toString()"), self.out(f"{k}.items.length.toString() + {k}.s")]
        i = self.fresh("i")
        return [f"shared LkK {k} = new LkK();", f"for (i64 {i} = 0; {i} < 2; {i}++) {{", *self.indent(lines), f"    if ({i} == {self.r(0, 1)}) {{ {self.pick('continue', 'break')}; }}",
                "    " + self.out(f"{show}.toString()"), "}", self.out(f"{k}.items.length.toString() + {k}.s")]

    def end_compare_lock(self):
        """equals, hash and compareTo of elements shared P lock their objects (R-5.10)."""
        self.need("Cm")
        h, a = self.fresh("h"), self.fresh("a")
        calm = lambda: self.pick("true", "false", "false")
        out = [f"shared CmP {a} = CmP::make(1, {calm()});"]
        w = self.r(0, 9)
        if w < 6:
            out += [f"CmH<shared CmP> {h} = new CmH<shared CmP>();", f"{h}.put({a});", f"{h}.put(CmP::make({self.r(1, 2)}, {calm()}));", self.out('"start"')]
            out.append(self.out(self.pick(f"{h}.same(0, 1)", f"{h}.eq(0, 1)", f"{h}.less(0, 1)", f"{h}.order(0, 1)", f"{h}.code(0)", f"{h}.given({a}, 1)") + ".toString()"))
        else:
            out += [f"shared CmP[] {h} = [{a}, CmP::make({self.r(1, 2)}, {calm()})];", self.out('"start"')]
            out += self.pick([self.out(f"{h}.contains(CmP::make(2, true)).toString()")], [f"{h}.sort();", self.out('"sorted"')],
                             [self.out(f"({h}[0] == {h}[1]).toString()")], [self.out(f"({h}[0] < {h}[1]).toString()")], [self.out(f"{h}[0].hash().toString()")])
        return out + [self.out('"end"')]

    def end_case_lock(self):
        """A shared reference bound by case is the same reference: its mut method locks the object (R-8.24, V-1)."""
        self.need("Bx")
        x, e, b = self.fresh("x"), self.fresh("e"), self.fresh("b")
        value, pattern = self.pick((f"BxE::One({x})", f"BxE::One({b})"), (f"BxE::Two({x}, {self.r(1, 9)})", f"BxE::Two({b}, k)"))
        show = self.out(f'"in " + {x}.get().toString()')
        body = [self.pick(f"{b}.inc();", self.out(f"{b}.get().toString()"))]
        body.append(self.pick(f"discard {b}.run(() => {{ {self.out(chr(34) + 'in' + chr(34))} {x}.inc(); }});", f"discard {b}.run(() => {{ {show} }});",
                              f"{b}.look(() => {{ {x}.inc(); {self.out(chr(34) + 'look' + chr(34))} }});", f"discard {b}.run(() => {{ {x}.inc(); }});",
                              f"discard {x}.run(() => {{ {b}.inc(); }});"))
        body.append(self.out(f"{b}.get().toString()"))
        return [f"shared BxN {x} = new BxN({self.r(0, 5)});", f"BxE {e} = {value};", f"switch ({e}) {{", f"    case {pattern}:", *["        " + y for y in body],
                "    default:", f"        {self.out(chr(34) + 'other' + chr(34))}", "}", self.out('"end"')]

    def blk_direct_lambda(self):
        """A lambda that is called directly takes its arguments like a stored one (R-10.17)."""
        x, s, v, t = self.fresh("x"), self.fresh("s"), self.fresh("v"), self.fresh("t")
        out = [f"i64 {x} = {self.r(1, 9)};", f"string {s} = {self.txt()};", f"i64[] {v} = [1, 2];", f"(i64, i64) {t} = (1, 2);", f'Nt {t}n = new Nt("dl");']
        for _ in range(self.r(2, 4)):
            place = self.pick(x, f"{v}[1]", f"{t}.0", f"{t}n.k")
            out.append(self.pick(
                f"((mut i64 a) => {{ a += 100; }})(mut {place});", f"((mut string a, i64 k) => {{ a += k.toString(); }})(mut {s}, {place});",
                self.out(f"((mut i64 a) => {{ a++; return a * 2; }})(mut {place}).toString()"), f"((mut (i64, i64) u) => {{ u.1 = u.0 + 7; }})(mut {t});",
                '((own Nt b) => { ' + self.out('b.n') + ' })(new Nt("own"));', f"((mut i64 a, i64 b) => {{ a = b; }})(mut {place}, {self.r(1, 9)} + 1);"))
        return out + [self.out(f'{x}.toString() + " " + {s} + " " + {v}[1].toString() + " " + {t}.0.toString() + {t}.1.toString() + " " + {t}n.k.toString()')]

    def blk_target_order(self):
        """The target of an assignment, its index and what the right side reads: one order (R-8.4)."""
        v, d, i, b, o = self.fresh("v"), self.fresh("d"), self.fresh("i"), self.fresh("b"), self.fresh("o")
        T = self.pick("i64", "i64", "i32", "ui8")
        self.need("Bx")
        ob = self.fresh("q")
        out = [f"BxP[] {ob} = [new BxP(), new BxP()];", f"{T}[] {v} = [1, 2, 3, 4];", f"f64[] {d} = [0.5, 1.5, 2.5, 3.5];", f"i64 {i} = 0;", f"{T} {o} = {self.r(1, 5)};", f"bool {b} = {self.pick('true', 'false')};"]
        for _ in range(self.r(2, 5)):
            out.append(f"{i} = {self.r(0, 1)};")
            p, q = self.pick((f"{v}[0]", f"{v}[1]"), (f"{v}[{i}]", f"{v}[2]"), (f"{v}[{i} + 1]", f"{v}[{i}]"))
            up = self.pick("++", "--") if T != "ui8" else "++"
            out.append(self.pick(f"{p} = {q}{up};", f"{p} = ++{q};", f"{p} += {q}{up};", f"{d}[{i}++] = 4.5;", f"{d}[{i}] = {i}++ == 0 ? 7.5 : 8.5;",
                                 f"({d}[{i}++], {d}[{i}++]) = (7.5, 8.5);", f"({v}[{i}++], {d}[{i}]) = ({self.r(1, 9)}, 6.5);",
                                 f"{ob}[{i}++].w = 2.5;", f"{ob}[{i}++].w += 0.25;", f'{ob}[{i}++].p.0.n += "q";',
                                 f"{o} += {o}{up};", f"{o} = {o}{up};", f"{b} = true && {b};", f"{b} = {b} || false;", f"{b} = !{b} && ({b} || true);",
                                 f"{o} = replace(mut {o}, 5);", f"{p} = replace(mut {q}, 6);", f"discard replace(mut {o}, 9);",
                                 f"{{ ref mut {T} r = mut {o}; discard replace(mut r, 8); }}",
                                 *([f"{v}[{i}] = {i}++;", f"{v}[{i}] = ++{i};", f"{v}[{i}] += {i}++;", f"{i} += {i}++;"] if T == "i64" else [f"{v}[{i}++] = {o};"])))
            out.append(self.out(f'{v}[0].toString() + " " + {v}[1].toString() + " " + {v}[2].toString() + " " + {o}.toString() + {b}.toString() + {d}[0].toString() + {d}[1].toString() + {i}.toString() + " " + {ob}[0].w.toString() + {ob}[1].w.toString() + {ob}[1].p.0.n'))
        return out

    def blk_replaced(self):
        """A later part of the expression replaces the container, the text or the object an earlier part
        came from: the earlier part keeps its value, the target is the new one (R-8.2, R-8.4)."""
        self.need("To")
        w, j = self.fresh("w"), self.fresh("j")
        shared = self.chance(0.6)
        out = [f"{'shared ' if shared else ''}ToW {w} = new ToW();"] + ([f"shared ToW {j} = {w};"] if shared else [])
        for _ in range(self.r(2, 5)):
            c = self.r(0, 13)
            text = self.pick(f"{w}.ss[0]", f"{w}.s", f"{w}.ts[1].1", f"{w}.ss[1]")
            num = self.pick(f"{w}.a[1]", f"{w}.ts[0].0", f"{w}.rows[1][1]", f"{w}.a[2]")
            call = self.pick(f"{w}.renew(1)", f"To::renew(mut {w}, 1)")
            tcall = self.pick(f'{w}.text("t")', f'To::text(mut {w}, "t")')
            if c == 0:
                out.append(f"{num} = {call};")
            elif c == 1:
                out.append(f"{text} = {tcall};")
            elif c == 2:
                out.append(f"{num} {self.pick('+=', '-=')} {call};")
            elif c == 3:
                out.append(f"{text} += {tcall};")
            elif c == 4:
                out.append(f"{w}.d[{call}] = {w}.half();")
            elif c == 5:
                out.append(self.out(f"{w}.a[{call}].toString()"))
            elif c == 6:
                out.append(self.out(f"{text} + {tcall}"))
            elif c == 7:
                out.append(self.out(f"{text} + {text} + {call}.toString()"))
            elif c == 8:
                f = self.fresh("f")
                out += [f"Func<string, string, string> {f} = To::joiner();", self.out(f"{f}({text}, {tcall})")]
            elif c == 9 and shared:
                out.append(self.out(self.pick(f"To::late({text}, {j})", f"To::same({text}, {j})", f"To::after({text}, () => {{ discard {j}.renew(0); }})")))
            elif c == 10:
                out.append(self.out(f"To::joiner()({text}, \"z\")"))
                out.append(self.out(f"To::adder({self.r(1, 5)})({num}).toString()"))
            elif c == 11:
                out.append(f"{w}.a[0] = {w}.grow();")
            elif c == 12:
                out.append(self.out(f"({num} == {call}).toString()"))
                out.append(self.out(f"({text} {self.pick('==', '!=', '<', '>=')} {tcall}).toString()"))
            else:
                out.append(f"({w}.a[0], {w}.a[1]) = {w}.two(3);")
            out.append(self.out(f'{w}.a[0].toString() + " " + {w}.a[1].toString() + " " + {w}.s + {w}.ss[0] + {w}.ss[1] + {w}.ts[1].1 + " " + {w}.rows[1][1].toString() + {w}.d[1].toString()'))
        return out

    def blk_widening(self):
        """A value of a narrower number type takes the type of its place, also behind (a), ?: and ?? (R-4.12).
        Its square is outside the narrower type, so that a value that kept it shows."""
        self.need("Wn")
        a, b, n = self.fresh("a"), self.fresh("b"), self.fresh("n")
        t, wide = self.pick(("i32", "f64"), ("i32", "i64"), ("i16", "f64"), ("ui8", "f64"), ("f32", "f64"), ("i32", "f64"), ("i8", "f32"), ("ui8", "i32"), ("i16", "i32"), ("ui8", "i64"))
        near = {"ui8": 200, "i8": 110, "i16": 30000, "i32": 2000000000}
        val = lambda: f"{self.r(1, 9)}.1" if t == "f32" else str(near[t] + self.r(1, 9))
        k = {"i32": "i", "i64": "l", "f64": "f", "f32": "g"}[wide]
        x = self.fresh("x")
        c = self.pick("true", "false", f"Fm::yes({self.pick('true', 'false')})")
        out = [f"{t} {a} = {val()};", f"{t} {b} = {val()};", f"{t}? {n} = {self.pick('null', val())};", f"{wide} {x} = {'1.5' if wide[0] == 'f' else '1'};"]
        for _ in range(self.r(2, 4)):
            e = self.pick(f"({a})", f"{c} ? {a} : {b}", f"{n} ?? {b}", f"({c} ? ({a}) : {b})", f"{c} ? {a} : {x}", f"{c} ? {x} : {b}", f"({n} ?? {a})")
            y = self.fresh("y")
            out += self.pick([f"{x} = {e};"], [f"{wide} {y} = {e};", self.out(f"({y} * {y}).toString()")], [f"{wide}[] {y} = [{e}, {x}];", self.out(f"({y}[0] * {y}[0]).toString()")],
                             [f"({wide}, i64) {y} = ({e}, 1);", self.out(f"({y}.0 * {y}.0).toString()")], [f"{wide}? {y} = {e};", self.out(f'({y} == null ? "null" : ({y} * {y}).toString())')],
                             [f"Func<{wide}> {y} = own () => {e};", self.out(f"({y}() * {y}()).toString()")],
                             [self.out(f"Wn::square(WnZ::{k.upper()}({e}))")], [self.out(f"Wn::{k}({e})")],
                             [f"WnF {y} = new WnF();", f"{y}.{k} = {e};", self.out(f"({y}.{k} * {y}.{k}).toString()")])
            out.append(self.out(f"({x} * {x}).toString()"))
        return out

    def blk_arm_types(self):
        """Arms of different number types: c ? a : b has their common type, whichever is chosen (R-8.9, R-4.12)."""
        a, b, y = self.fresh("a"), self.fresh("b"), self.fresh("y")
        t, u, big, small = self.pick(("ui16", "i8", 65535, -10), ("ui8", "i8", 200, -100), ("ui8", "i16", 255, -300), ("ui16", "i16", 60000, -9), ("i8", "ui8", -128, 250),
                                     ("ui32", "i32", 4000000000, -2000000000), ("ui32", "i8", 4294967295, -1), ("i16", "f32", -7, 137.5), ("ui8", "f64", 200, -2.5), ("i32", "f32", 16777217, 0.5))
        out = [f"{t} {a} = cast<{t}>({big});", f"{u} {b} = cast<{u}>({small});" if u[0] != "f" else f"{u} {b} = {small};"]
        whole = u[0] != "f"
        for _ in range(self.r(2, 4)):
            c = self.pick("true", "false", "Fm::yes(true)", "Fm::yes(false)")
            e = self.pick(f"({c} ? {a} : {b})", f"({c} ? {b} : {a})", f"({c} ? ({a}) : ({b}))", f"({c} ? {a} : (Fm::yes({self.pick('true', 'false')}) ? {b} : {a}))")
            y = self.fresh("y")
            out += self.pick([self.out(f"(-{e}).toString()")], [self.out(f"(~{e}).toString()") if whole else self.out(f"({e} / 2).toString()")], [f"var {y} = {e};", self.out(f"{y}.toString()"), self.out(f"(-{y}).toString()")],
                             [self.out(f"({e} - {e}).toString()")], [self.out(f"({e} * 2).toString()") if t != "ui32" else self.out(f"({e} + 1).toString()")], [self.out(f"({e} < 0).toString()")],
                             [self.out(f"({e} == {a}).toString() + ({b} == {e}).toString()")])
        return out

    def blk_weak_and_base(self):
        """References only a statement holds: weak ones from a call, final values of base(mut x) (R-5.27, R-7.17)."""
        self.need("To")
        a, l, x, s, y = self.fresh("a"), self.fresh("l"), self.fresh("x"), self.fresh("s"), self.fresh("y")
        if self.chance(0.5):
            return [f'shared Nt {a} = new Nt("wk");', f"ToL {l} = new ToL();", f"{l}.link({a});", f"for (i64 {x} = 0; {x} < {self.r(1, 3)}; {x}++) {{",
                    f"    shared Nt? {y} = {self.pick(f'ToL::find({a}).lock()', f'{l}.get()?.lock()')};", "    " + self.out(f"Fm::sn({y})"), "}",
                    self.out(f"Fm::sn(ToL::find({a}).lock())")]
        place, show = self.pick((x, x), (f"{x}v[1]", f"{x}v[1]"), (f"{x}n.k", f"{x}n.k"))
        two = self.chance(0.5)
        return [f"i64 {x} = 1;", f"i64[] {x}v = [2, 3];", f'Nt {x}n = new Nt("bm");', f"string {s} = {self.txt()};",
                f"ToD {y} = new ToD(mut {place}{f', mut {s}' if two else ''});", self.out(f'{show}.toString() + " " + {y}.seen.toString() + {y}.b.toString() + {s}')]

    def end_variable_place(self):
        """replace, take and a mut argument on a variable of type shared T change the reference only and
        ask for no lock of the object (R-5.10)."""
        a, b, c = self.fresh("a"), self.fresh("b"), self.fresh("c")
        out = [f'shared Nt {a} = new Nt("v1");', f"shared Nt {b} = {a};", f"shared Nt? {c} = {a};"]
        body = [self.pick(f'discard replace(mut {a}, new Nt("v2"));', f"discard take(mut {c});", f'Fm::put(mut {a}, new Nt("v3"));', f'{a} = new Nt("v4");',
                          f"{c} = null;", f'{{ shared Nt {a}o = replace(mut {a}, new Nt("v5")); {self.out(a + "o.n")} }}') for _ in range(self.r(1, 3))]
        return out + [f"{b}.during(() => {{", *self.indent(body), "    " + self.out(f'{a}.n + (({c}) == null).toString()'), "});",
                      self.out(f"{a}.n + {a}.k.toString() + {b}.k.toString() + Fm::sn({c})")]

    def blk_second_name(self):
        """ref mut r = mut x is a second name for x, also where a lambda has captured one of the two (R-5.17, R-10.6)."""
        x, r, s = self.fresh("x"), self.fresh("r"), self.fresh("s")
        t, v, change, show = self.ty("i64", "string", "(i64, string)", "(i32, i32)", "f64", "i64?", "i64", "string?")
        change2 = self.pick(*self.TYPES[t][1])
        inner = [f"ref mut {t} {r} = mut {x};"]
        n = r
        if self.chance(0.3):
            inner.append(f"ref mut {t} {r}b = mut {r};")
            n = r + "b"
        w = self.r(0, 4)
        sub = lambda c, name: re.sub(r"\bq\b", name, c)
        if w == 0:
            inner += [f"Fm::run(() => {{ {sub(change, n)} }});", sub(change2, n)]
        elif w == 1:
            inner += [f"discard replace(mut {n}, {self.ty(t)[1]});", self.out(show(n))]
        elif w == 2:
            inner += [f"({n}, {s}) = ({self.ty(t)[1]}, 1);"]
        elif w == 3:
            inner += [sub(change, n), f"((mut {t} q) => {{ {change2} }})(mut {n});"]
        else:
            inner += [sub(change, n), self.out(show(n))]
        out = [f"{t} {x} = {v};", f"i64 {s} = 0;"]
        if self.chance(0.5):
            out += ["{", *self.indent(inner), "}"]
        else:
            out += ["Fm::run(() => {", "    {", *self.indent(self.indent(inner)), "    }", "    " + self.out(show(x)), "});"]
        return out + [self.out(show(x) + f" + {s}.toString()")]

    def end_lent_write(self):
        """A write through the second holder while something of the object is lent (R-5.10), also by a
        branch of case that binds a borrow (R-8.24/d)."""
        self.need("Lk")
        a, b, r = self.fresh("a"), self.fresh("b"), self.fresh("r")
        if self.chance(0.35):
            subject, case = self.pick((f"{a}.e", f"LkE::Obj({r})"), (f"{a}.te.0", f"LkE::Two({r}, {r}k)"))
            write = self.pick(f"{b}.clear();", f"{b}.e = LkE::Nil;", f"{b}.te = (LkE::Nil, 1);", f"{b}.te.0 = LkE::Nil;", f"discard replace(mut {b}.e, LkE::Nil);", f"{b}.te.1++;")
            inner = [self.out(f"{r}.k.toString()"), write, self.out(f"{r}.k.toString()")]
            return [f"shared LkK {a} = new LkK();", f"shared LkK {b} = {a};", f"switch ({subject}) {{", f"    case {case}:", *self.indent(self.indent(inner)),
                    "    default:", "        " + self.out('"nil"'), "}", self.out('"after"')]
        ref, show = self.pick((f"ref i64[] {r} = {a}.items;", f"{r}.length"), (f"Slice<i64> {r} = {a}.items[0..2];", f"{r}[0]"), (f"ref Nt {r} = {a}.b;", f"{r}.k"),
                              (f"ref (i64, i64) {r} = {a}.t;", f"{r}.0"), (f"ref LkK {r} = {a};", f"{r}.items.length"))
        write = self.pick(f"{b}.t.0++;", f"--{b}.t.1;", f"{b}.items[0]++;", f"{b}.items[1] = 5;", f"{b}.t.1 += 2;", f'{b}.s += "x";', f'{b}.b = new Nt("other");', f"{b}.b.k++;",
                          f"{b}.items.push(4);", f"discard replace(mut {b}.t.0, 4);", f"Fm::inc(mut {b}.t.1);", f"({b}.t.0, {b}.t.1) = (5, 6);", f"{b}.b.bump();",
                          f"discard {b}.items.pop();", f"{b}.t = (8, 9);")
        inner = [ref, self.out(f"{show}.toString()"), write, self.out(f"{show}.toString()")]
        if self.chance(0.3):
            inner = [write, *inner[:2], *([f"Fm::run(() => {{ {write} }});"]), inner[3]]
        return [f"shared LkK {a} = new LkK();", f"shared LkK {b} = {a};", "{", *self.indent(inner), "}", self.out('"after"')]

    def end_shared_vector(self):
        """A vector in a shared object is locked while a built-in method, a borrow, a slice or a loop uses
        it; a change through the second holder meets that lock (R-5.10, R-5.22)."""
        self.need("Sv")
        a, b, o, k = self.fresh("a"), self.fresh("b"), self.fresh("o"), self.fresh("k")
        what = self.pick(0, 0, 1, 1, 2, 2, 3, 4, 5)
        c = self.pick(f"{a}.items", f"{a}.items", f"{o}.box.items", f"{o}.get().items", f"{a}.rows[0]")
        out = [f"shared SvH {a} = new SvH({what});", f"shared SvH {b} = {a};", f"SvO {o} = new SvO({a});"]
        link = f"{a}.link({b});"
        w = self.r(0, 13)
        if w == 0:
            out.append(self.out(f"{c}.partitionPoint((SvI x) => {{ {b}.change(); return x.n > 1; }}).toString()"))
        elif w == 1:
            out.append(f"{c}.sortBy((SvI x, SvI y) => {{ {b}.change(); return x.n < y.n ? -1 : 1; }});")
        elif w == 2:
            out += [link, f"{c}.sort();"]
        elif w < 6:
            find = self.pick("contains", "indexOf", "lastIndexOf")
            show = ".toString()" if find == "contains" else ""
            call = f"{c}.{find}(new SvI(2))"
            out += [link, self.out(call + show if show else f"Fm::so({call})")]
        elif w == 6:
            out.append(self.pick(f"{c}.push({b}.drop());", f"{c}.insert(0, {b}.drop());", f"{c}.insert({b}.changed(0), new SvI(7));", f"{c}.swap(0, {b}.changed(1));",
                                 f"discard {c}.remove({b}.changed(0));", f"{c}.reserve({b}.changed(50));"))
        elif w == 7:
            out += [f"ref SvI[] {k} = {c};", self.out(f"{k}[0].n.toString()"), f"{b}.change();", self.out(f"{k}.length.toString()")]
        elif w == 8:
            c = c.replace(".get()", ".box")
            out += [f"Slice<SvI> {k} = {c}[0..2];", self.out(f"{k}[0].n.toString()"), f"{b}.change();", self.out(f"{k}[1].n.toString()")]
        elif w == 9:
            out += [f"ref SvI {k} = {c}[0];", f"{b}.change();", self.out(f"{k}.n.toString()")]
        elif w == 10:
            out += [f"for (SvI {k} : {c}) {{", "    " + self.out(f"{k}.n.toString()"), f"    {b}.change();", "}"]
        elif w == 11:
            out += [f"for (SvI {k} : {c}[0..2]) {{", "    " + self.out(f"{k}.n.toString()"), f"    {b}.change();", "}"]
        elif w == 12:
            out.append(self.out(f"SvH::len({c}{self.pick('', '[0..2]')}, {b}.changed(1)).toString()"))
        else:
            out += [link, self.out(self.pick(f"({c}[0] == {c}[1])", f"({c}[0] < {c}[1])", f"({c}[0] == new SvI(3))") + ".toString()")]
        return out + [self.out(f'{a}.items.length.toString() + " " + {a}.calls.toString()')]

    def end_target_first(self):
        """The target of an assignment is checked before the right side reports its own error (R-8.4)."""
        z, v = self.fresh("z"), self.fresh("v")
        t = self.pick("i64", "i64", "i32")
        rhs = self.pick(f"1 / {z}", f"{self.r(5, 9)} % {z}", f"{v}[{self.r(5, 9)}]", f"{v}[1] / {z}", f"cast<{t}>({v}[7])", f"-{v}[8]", f"1 + 2 / {z}")
        at = self.pick("0", "1", "7", "7", "8", "-1")
        kind = self.r(0, 6)
        out = [f"{t} {z} = 0;", f"{t}[] {v} = [1, 2, 3];"]
        op = self.pick("=", "=", "+=", "-=")
        if kind == 0:
            target = f"{v}[{at}]"
        elif kind == 1:
            out.append(f"({t}, {t})[] {v}t = [(1, 2)];")
            target = f"{v}t[{at}].{self.r(0, 1)}"
        elif kind == 2:
            self.need("Tf")
            out.append(f"{self.pick('', 'shared ')}TfK {v}k = new TfK();")
            target = f"{v}k.n{'s' if t == 'i64' else 't'}[{at}]"
        elif kind == 3:
            out.append(f"{t}[][] {v}r = [[1], [2, 3]];")
            target = f"{v}r[{self.pick('0', '1', '5')}][{at}]"
        elif kind == 4:
            out.append(f"{t}[2] {v}a = [4, 5];")
            i = self.fresh("i")
            out.append(f"i64 {i} = {at};")
            target = f"{v}a[{i}]"
        elif kind == 5:
            self.need("Map")
            out += [f"Map<i64, Nt> {v}m = new Map<i64, Nt>();", f'{v}m.put(1, new Nt("m"));']
            target, rhs = f"{v}m.at({at}).k", rhs.replace("cast<i32>", "cast<i64>")
        else:
            out.append(f"{t}[] {v}w = [6];")
            return out + [self.out('"before"'), f"({v}w[{at}], {v}[0]) = ({rhs}, 1);", self.out('"after"')]
        return out + [self.out('"before"'), f"{target} {op} {rhs};", self.out('"after"')]

    # the parameters of blk_overloads: name -> (type, what the variant prints, arguments whose type is exactly this one)
    OVERLOADED = {
        "i32": ("i32", "{x}.toString()", ("{i}", "7", "({i} + 1)")),
        "i64": ("i64", "{x}.toString()", ("{l}", 'Fm::say("say", 5)', "3000000000", "({l}++)")),
        "f64": ("f64", "{x}.toString()", ("2.5", "{d}")),
        "string": ("string", "{x}", ("{s}", "TXT", '({s} + "!")', "{a}.who()")),
        "optional": ("i64?", "Fm::so({x})", ("{o}",)),
        "Cl": ("Cl", "Fm::sc({x})", ("Cl::Red", "Cl::Blue")),
        "vector": ("i64[]", "{x}.length.toString()", ("{v}", "[{l}, 4]", "[3000000000]")),
        "slice": ("Slice<string>", "{x}[0]", ("{w}", "[{s}, TXT]")),
        "tuple": ("(i64, string)", "{x}.0.toString() + {x}.1", ("({l}, TXT)", "{t}")),
        "function": ("Func<i64>", "{x}().toString()", ("() => {l}", "() => { {l}++; return {l}; }")),
        "mapped": ("Func<string, i64>", '{x}("mapped").toString()', ("(string z) => z.length + {l}",)),
        "OvA": ("OvA", "{x}.who()", ("{a}", 'new OvA(TXT)', '({s}.length > 1 ? {a} : new OvA("t"))')),
        "OvB": ("OvB", "{x}.who()", ("{b}", "new OvB(TXT)")),
        "own": ("own OvC", "{x}.who()", ("new OvC(TXT)", '({s}.length > 1 ? new OvC("y") : new OvC("n"))')),
        "shared": ("shared OvC", "{x}.who()", ("{c}", "new OvC(TXT)", "({s}.length > 1 ? {c} : new OvC(TXT))")),
        "weak": ("weak OvC", '({x}.lock() != null ? "lives" : "gone")', ("{c}", "{k}")),
        "mut": ("mut i32", "Fm::so(++{x})", ("mut {i}",)),
        "held": ("mut OvB", "{x}.who()", ("mut {b}",)),
    }
    # arguments that are converted, for a call with one argument: (argument, parameters that may take it)
    CONVERTED = [("cast<i16>(4)", ("i32", "i64", "f64")), ("{i}", ("i64", "f64")), ("{l}", ("optional",)), ("9", ("i32", "i64", "f64", "optional")),
                 ("{b}", ("OvA",)), ("new OvC(TXT)", ("OvA", "OvB")), ("{c}", ("OvA", "OvB")), ("[1, 2]", ("vector",)), ("(3, {s})", ("tuple",)),
                 ("() => 6", ("function",)), ("() => {i}", ("function",)), ("null", ("optional",))]

    def blk_overloads(self):
        """2 or 3 methods or constructors with one name, in any order (R-7.16, R-7.17): the variant comes from the types of
        the arguments, and only its parameters say what is borrowed, moved, counted or converted."""
        self.need("Ov")
        names = {n: self.fresh(n) for n in "ilsdovwtabck"}
        out = ["i32 {i} = 1;", "i64 {l} = 2;", "string {s} = TXT;", "f64 {d} = 0.25;", "i64? {o} = OPT;", "i64[] {v} = [5, 6, 7];", "string[] {w} = [TXT];",
               "(i64, string) {t} = (8, TXT);", 'OvA {a} = new OvA("a");', 'OvB {b} = new OvB("b");', 'shared OvC {c} = new OvC("c");', "weak OvC {k} = {c};"]

        def fill(text):
            for n, x in names.items():
                text = text.replace("{" + n + "}", x)
            while "TXT" in text:
                text = text.replace("TXT", self.txt(), 1)
            return text.replace("OPT", self.pick("null", "4"))

        count = self.pick(1, 1, 2, 3)
        # two forms of one type are no two variants (R-7.16), and a rank decides nothing between unrelated `weak` and `own`
        same = {"own": "OvC", "shared": "OvC", "weak": "OvC", "mut": "i32", "held": "OvB"}
        variants = []
        while len(variants) < self.r(2, 3):
            v = [self.pick(*self.OVERLOADED) for _ in range(count)]
            if all([same.get(n, n) for n in v] != [same.get(n, n) for n in w] for w in variants):
                variants.append(v)
        generic = count == 1 and self.chance(0.4)       # takes what no other variant takes; the others win on a tie
        kind = self.pick("static", "method", "inherited", "made", "base")
        k = self.fresh("Ov")
        made = kind in ("made", "base")
        members = []
        for i, v in enumerate(variants):
            head = ", ".join(f"{self.OVERLOADED[n][0]} x{j}" for j, n in enumerate(v))
            text = ' + "," + '.join(self.OVERLOADED[n][1].replace("{x}", f"x{j}") for j, n in enumerate(v))
            members.append(f'    constructor({head}) {{ r = "{i} " + {text}; }}' if made else
                           f'    {"static " if kind == "static" else ""}string f({head}) {{ return "{i} " + {text}; }}')
        if generic and not made:
            members.append(f'    {"static " if kind == "static" else ""}string f<T>(T x) {{ return "generic"; }}')
        self.rng.shuffle(members)
        field = ['    string r = "";'] if made else []
        cut = self.r(1, len(members)) if kind == "inherited" else len(members)
        self.decls.append("\n".join([f"class {k} {{", "public:", *field, *members[:cut], "}"]))
        if kind == "inherited":
            self.decls.append("\n".join([f"class {k}s : {k} {{", "public:", *members[cut:], "}"]))
        obj = self.fresh("x")
        if kind in ("method", "inherited"):
            made_class = k + ("s" if kind == "inherited" else "")
            out.append(f"{made_class} {obj} = new {made_class}();")

        def call(args):
            args = ", ".join(args)
            if kind == "base":
                # the arguments of base(...) see only the parameters of the constructor
                d = self.fresh("Ovd")
                self.decls.append(fill(f"class {d} : {k} {{\npublic:\n    constructor(mut i32 {{i}}, mut i64 {{l}}, string {{s}}, f64 {{d}}, i64? {{o}}, "
                                       "i64[] {v}, string[] {w}, (i64, string) {t}, OvA {a}, mut OvB {b}, shared OvC {c}, weak OvC {k})"
                                       f" : base({args}) {{ }}\n}}"))
                return f"new {d}(mut {{i}}, mut {{l}}, {{s}}, {{d}}, {{o}}, {{v}}, {{w}}, {{t}}, {{a}}, mut {{b}}, {{c}}, {{k}}).r"
            return {"static": f"{k}::f({args})", "made": f"new {k}({args}).r"}.get(kind, f"{obj}.f({args})")

        def apart(args):
            """a place lent with `mut` or caught by a lambda that changes it is in no other argument (R-5.9, R-10.7)"""
            for i, x in enumerate(args):
                for n in names:
                    held = "mut {" + n + "}" in x or "=>" in x and "{" + n + "}" in x
                    written = "mut {" + n + "}" in x or "{" + n + "}++" in x
                    if any("{" + n + "}" in y and (written and held or held and "{" + n + "}++" in y or "mut {" + n + "}" in y)
                           for j, y in enumerate(args) if j != i):
                        return False
            return True

        calls = [[self.pick(*self.OVERLOADED[n][2]) for n in v] for v in self.rng.choices(variants, k=self.r(2, 4))]
        if count == 1:
            there = {v[0] for v in variants}
            for a, ps in self.CONVERTED:
                fits = there & set(ps)
                # an i32 fits i64 and f64 with the same rank, and neither of these two fits the other
                if fits and not ({"i64", "f64"} <= fits and "i32" not in fits) and self.chance(0.4):
                    calls.append([a])
        for args in calls:
            if apart(args):
                out.append(fill(self.out(call(args))))
        if generic and not made:
            out.append(fill(self.out(call([self.pick("true", "[true]", "(true, {i})")]))))
        out.append(self.out('{i}.toString() + " " + {l}.toString() + " " + {b}.who() + " " + {c}.who()'))
        return [fill(x) for x in out]

    BLOCKS = ["lambda_result", "lambda_result", "failed_map", "columns", "columns", "numbers", "numbers", "stored", "stored", "builtin", "builtin", "generic_mut", "generic_mut", "as_temporary", "builtin_search", "case_binding", "case_binding", "compound_chain", "field_function", "held_receiver",
              "held_receiver", "borrowed_result", "borrowed_result", "null_at_borrow", "for_update", "shared_key", "tuple_target",
              "shared_part", "shared_part", "loop_type", "nan", "ref_wider", "bits", "condition_effect", "text_compound", "tuple_mut", "literals", "captured_ref",
              "base_lambda", "compare", "int_f32", "ctor_line", "owner_tuple", "deep_tuple", "long", "tuple_write", "shared_tuple", "copy_tuple", "temporaries",
              "direct_lambda", "target_order", "arm_types", "call_place", "narrowed", "tuple_literal", "replaced", "replaced", "widening", "weak_and_base", "second_name",
              "range_bounds", "iterable_parameter", "shared_number"]
    FATAL = ["bad_temporary", "bad_temporary", "bad_destructor", "deep", "argument_lock", "borrow_order", "borrow_order", "compare_lock", "shared_vector",
             "shared_vector", "target_first", "lent_write", "shared_place", "call_locks", "variable_place", "case_lock", "return_lost"]
    # steps with a random stream of their own, behind the others: a seed keeps the program that it had without them
    ADDED = ["overloads"]

    # ------------------------------------------------------------ program

    def program(self, only=None):
        names = [only] * 3 if only else self.rng.sample(self.BLOCKS, self.r(8, 13))
        blocks = self.BLOCKS + self.ADDED
        steps = [(n, "blk_" + n) for n in dict.fromkeys(names)] if not only else [(n, ("blk_" if n in blocks else "end_") + n) for n in names]
        added = [] if only else [(n, "blk_" + n) for n in self.ADDED if self.more.random() < 0.5]
        steps += added
        first = len(steps) if not only or only in blocks else 0
        steps += [(n, "end_" + n) for n in self.rng.sample(self.FATAL, 3)] if not only else []
        main, statics, parts, top = [], [], [], []
        usual = self.rng
        for k, (n, method) in enumerate(steps):
            self.rng = self.more if (n, method) in added else usual
            if k >= first:
                parts.append(main)
                main = []
            self.tag = f"{k}"
            self.used[n] += 1
            lines = getattr(self, method)()
            if k < min(first, 2):
                # as statements of main itself: only between those cresi checks the invariants (T-4.5)
                top += ["    " + x for x in lines]
                continue
            w = self.r(0, 9)
            if w < 5:
                statics += [f"    static void s{k}() {{", *["        " + x for x in lines], "    }"]
                main.append(f"    Steps::s{k}();")
            elif w < 7:
                main += ["    {", *["        " + x for x in lines], "    }"]
            elif w < 8:
                main += ["    Fm::run(() => {", *["        " + x for x in lines], "    });"]
            else:
                statics += [f"    static void s{k}(i64 rounds) {{", "        for (i64 round = 0; round < rounds; round++) {",
                            *["            " + x for x in lines], "        }", "    }"]
                main.append(f"    Steps::s{k}(2);")
        parts.append(main)
        end = ['    print("end " + first.n);', "    return 0;"]
        if len(parts) == 1:
            main = parts[0] + end
        else:
            main = ["    if (args.length == 0) {", *self.indent(parts[0] + end), "    }"]
            for k, lines in enumerate(parts[1:], 1):
                main += [f'    if (args[0] == "{k}") {{', *self.indent(lines), "    }"]
            main += end
        main = top + main
        runs = len(parts) - 1
        parts = [PRE[n] for n in PRE if n in self.pre] + self.decls
        if statics:
            parts.append("class Steps {\npublic:\n" + "\n".join(statics) + "\n}")
        parts.append("\n".join(["i32 main(string[] args) {", '    Nt first = new Nt("first");', *main, "}"]))
        head = (f"// runs: {runs}\n" if runs else "") + "".join(f"using {USING[u]};\n" for u in sorted(self.usings))
        return head + ("\n" if head else "") + "\n\n".join(parts) + "\n"


def generate(seed, only=None):
    g = Gen(seed)
    return g.program(only), g.used


if __name__ == "__main__":
    if len(sys.argv) in (3, 5) and sys.argv[1] == "--show":
        sys.stdout.write(generate(int(sys.argv[2]), sys.argv[4] if len(sys.argv) == 5 else None)[0])
    else:
        print(__doc__)
