#!/usr/bin/env python3
"""Deterministic combination tests for places and write permissions (M55, V-14.8).

Every combination of the dimensions below that is not excluded with a reason becomes a small
case: one class `c_…` with a static method `run()`. The expected verdict comes from the reference
model in fr-model/places (written from the specification only); this script compares it with
every implementation:

  static     cresc check and crescc diagnose: accepted, or rejected with a rule on a line of
             the operation (an error on any other line of the case is a setup error)
  runtime    cases the model accepts run in cresc run, cresi (crescc run --interp) and natively
             (crescc run, debug and release, optionally with CRES_GEN_NOCOMPACT/NOSPEC); every
             case prints lines "c_… ...", compared with the lines the model predicts

Usage (from the repository root or from cres-compiler/):

  python -X utf8 cres-compiler/combos.py --stats            number of cases, exclusions by reason
  python -X utf8 cres-compiler/combos.py --show ID          program text and model verdict of a case
  python -X utf8 cres-compiler/combos.py --table FILE       full table (Markdown) with the model verdict
  python -X utf8 cres-compiler/combos.py                    static and runtime check, all impls
  python -X utf8 cres-compiler/combos.py --static-only      only cresc check and crescc diagnose
  python -X utf8 cres-compiler/combos.py --pairwise         all pairs of all dimensions (IPOG-like)
                                                            plus all triples root x op x access
  python -X utf8 cres-compiler/combos.py --emit DIR         representatives as conformance tests
  python -X utf8 cres-compiler/combos.py --shared           M63: shared values (kind x position x form,
                                                            R-4.52, R-4.53, R-4.41) in every runtime
  python -X utf8 cres-compiler/combos.py --noop-shared      the cases with a copyable type again, declared
                                                            as `shared T`: every verdict and every line of
                                                            output must be the one without `shared` (R-4.52)
  python -X utf8 cres-compiler/combos.py --loans            loans of a value that is not a place (form x
                                                            type x use x change x changed place, Chapter 5,
                                                            4.2): verdict, rule and output everywhere
  python -X utf8 cres-compiler/combos.py --returns          what a borrow method may return (origin x way
                                                            x type x ref or ref mut, Chapter 5, 4.4):
                                                            verdict, rule and output everywhere
  python -X utf8 cres-compiler/combos.py --results          a result `ref T` or `ref mut T` whose type
                                                            parameter is a shared reference (origin x
                                                            form x other side of a choice x use x second
                                                            operand, R-5.24): verdict, rule and output
                                                            everywhere
  python -X utf8 cres-compiler/combos.py --choices          a choice as a value that is kept, or whose
                                                            elements are written to (first side x second
                                                            side x form x use, R-4.23, R-8.19): verdict,
                                                            rule and output everywhere
  python -X utf8 cres-compiler/combos.py --inferred         what a type may contain that is only inferred
                                                            (value x what it stands in x place): null, a
                                                            call without a result, a range, a regular
                                                            lambda; verdict, rule and output everywhere
  python -X utf8 cres-compiler/combos.py --locks            the same uses with a value inside a shared
                                                            object that another holder or the called code
                                                            itself changes, and what the index of a place
                                                            and the assigned value may write (lw/...):
                                                            BorrowError, IndexError or the value that the
                                                            use sees; what is released if the place of a
                                                            target is missing or locked (lm/...); in every
                                                            runtime
  python -X utf8 cres-compiler/combos.py --operands         a later operand changes the place that an
                                                            earlier one was read from (use x type x place
                                                            x change, R-8.2): the use sees the old value,
                                                            in every runtime
  python -X utf8 cres-compiler/combos.py --aborts           an exception while finished values still wait
                                                            to be handed over (form x value x what fails x
                                                            where, R-9.11): which destructors run when, in
                                                            every runtime
  python -X utf8 cres-compiler/combos.py --transfer         values for another thread (relation x type
                                                            argument in the head x constraint x field x
                                                            checked type x use, R-16.7 to R-16.10): verdict,
                                                            rule and named class in cresc and crescc, against
                                                            fr-model/transfer. With --part push the full
                                                            product of head, constraint, field and checked
                                                            type and every pair with relation and use
  python -X utf8 cres-compiler/combos.py --calls            which variant a call means and with which T (call
                                                            x arguments x variants, R-4.44, R-7.17, R-7.28,
                                                            R-10.18): verdict, variant, T and rule in cresc
                                                            and crescc, for every order of the variants;
                                                            what arrives in the method, in every runtime,
                                                            against fr-model/calls. With --part push a part
                                                            of the pairs and of the programs that run
  options: --cresc EXE --crescc EXE --std DIR (other builds, e.g. an old state for a cross-check)
           --impls cresc,crescc,cresi,native,release,nocompact,nospec   --jobs N   --keep DIR
           --only REGEX (filter by case id "root/access/op/elem/effect")   --report FILE
           --same EXE (native code only of the programs whose C code differs from what the crescc at EXE
           generates; the others count as expected, see unchanged.py)
           --stop (a table with its own option, except --shared: end at the first deviation, the cases mixed;
           with --locks the cases that bring a new value or a new pair of values come first, those of lk/,
           lw/ and lm/ spread evenly)

The case ids are stable: they are the dimension values, not a counter.
"""

import argparse
import concurrent.futures
import itertools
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "fr-model"))
sys.path.insert(0, HERE)
import unchanged  # noqa: E402

# ---------------------------------------------------------------------------------------------
# Dimensions. "root" joins origin and access permission (Ursprung und Zugriffsrecht): not every
# pair of them exists (a literal has no permission, a loop variable no const), so the table lists
# the roots that a program can actually write.

ROOTS = {
    "local":         "eigene lokale Variable `T t`",
    "const_local":   "lokale `const`-Variable",
    "static_const":  "statische Konstante `CN::SC`",
    "param_ro":      "Parameter ohne `mut` (`T x`)",
    "param_mut":     "`mut`-Parameter (`mut T x`)",
    "ref_bind":      "`ref`-Bindung `ref T x = t;`",
    "refmut_bind":   "`ref mut`-Bindung `ref mut T x = mut t;`",
    "loop_ro":       "Schleifenvariable ohne `mut` (`for (T x : v)`)",
    "loop_mut":      "Schleifenvariable mit `mut` (`for (mut T x : mut v)`)",
    "field_this_ro": "Feld `this.t` in einer Methode ohne `mut`",
    "field_this_mut": "Feld `this.t` in einer `mut`-Methode",
    "field_obj":     "Feld `h.t` eines eigenen Objekts",
    "field_ref_obj": "Feld `g.t` über einen lesenden Borrow `ref CN g = h;`",
    "vec_elem":      "Element `v[0]` eines eigenen Vektors",
    "map_at":        "Wert einer `Map` über `m.at(1)`",
    "call_ref":      "Ergebnis `ref T` eines Aufrufs (`h.view()`)",
    "call_refmut":   "Ergebnis `ref mut T` eines Aufrufs (`h.at()`)",
    "call_value":    "Wertergebnis eines Aufrufs (`h.get()`)",
    "literal":       "Tupelliteral",
    "shared_field":  "Feld `s.t` eines `shared`-Objekts",
}

ACCESSES = {
    "self":   "die Wurzel selbst ist der Ort (`R`)",
    "elem":   "Tupelelement `R.0`",
    "paren":  "geklammert `(R).0`",
    "nested": "geschachtelt `R.0.0`",
    "field":  "Feld eines Objekts im Element `R.0.v`",
    # M59: die Schritte, die bis dahin fehlten
    "safe":      "Tupelelement über `?.` (`R?.0`, `R` nullbar)",
    "safefield": "Feld über `?.` (`R?.v`, `R` ein nullbares Objekt)",
    "safeindex": "Element eines Vektors hinter `?.` (`R?.0[0]`, `R` nullbar; F-34)",
    "as":        "Feld hinter `as` (`(R as X)?.v`)",
    "index":     "Element `R[0]` eines Vektors",
    "range":     "Element eines Bereichs `R[0..2][0]`",
    "choice":    "Tupelelement einer Auswahl `(c ? R : R).0`",
    "shared":    "Feld eines `shared`-Objekts im Element `R.0.v`",
}

# accesses whose value is nullable (`?.`): reads and bindings use `E?`
NULLABLE_ACCESS = ("safe", "safefield", "safeindex", "as")

OPS = {
    "read":        "lesen",
    "assign":      "`P = e;`",
    "compound":    "`P += e;`",
    "incdec":      "`P++;`",
    "mut_arg":     "`mut`-Argument `inc(mut P)`",
    "ref_bind":    "`ref E b = P;`",
    "refmut_bind": "`ref mut E b = mut P;` und Schreiben über `b`",
    "mut_method":  "Aufruf einer `mut`-Methode `P.bump()`",
    "tuple_target": "Tupelziel `(P, w) = (e, f);`",
    "replace":     "`replace(mut P, e)`",
    "take":        "`take(mut P)`",
    "move":        "Verschieben `Box o = P;` (hinter `?.` und `as`: `Box? o = P;`)",
    # M59: eine lesende Bindung mit ihrer Leihe und die Quellen von Schleife und Bereich
    "bind_write":  "`ref E b = P;`, danach wird die Wurzel neu belegt",
    "loop":        "Quelle einer Schleife `for (i64 x : P)`",
    "loop_mut":    "Quelle einer Schleife mit `mut` (`for (mut i64 x : mut P)`)",
    "range_bind":  "Quelle eines gebundenen Bereichs `Slice<i64> s = P[0..1];`",
    "range_mut":   "Bereich als `mut`-Argument `incAll(mut P[0..2])`",
}

ELEMS = {
    "i64":    "Grundtyp `i64`",
    "f64":    "Grundtyp `f64`",
    "string": "`string`",
    "obj":    "eigenes Objekt `Box`",
    "nobj":   "nullbares Objekt `Box?`",
    "vec":    "Vektor `i64[]` (Quelle einer Schleife oder eines Bereichs)",
    # Über einen `mut`-Borrow lässt sich jeder kopierbare Wert ersetzen (R-5.26)
    "ni64":   "nullbarer Grundtyp `i64?` (kopierbar)",
    "enum":   "Enum ohne Daten `Color` (kopierbar)",
    "sbox":   "Verweis `shared Box` (kopierbar)",
    "pair":   "Tupel `(i64, string)` (kopierbar)",
    "func":   "Funktionswert `Func<i64>`",
    "data":   "Enum mit Daten `Blob`",
    "btup":   "Tupel mit eigenem Teil `(Box, i64)`",
}

# element types whose question is only the write permission of the whole value
VALUE_ELEMS = ("ni64", "enum", "sbox", "pair", "func", "data", "btup")
VALUE_ACCESSES = ("self", "elem", "nested", "field", "index", "shared")

EFFECTS = {
    "none":        "keine",
    "index":       "Index mit Wirkung `v[k++]`",
    "rhs_same":    "rechte Seite ändert denselben Ort (`P = P++ + 1;`, `P += P++;`)",
    "rhs_sibling": "rechte Seite ändert einen Nachbarort (`P = S++;`, `P += S++;`)",
}

DIMENSIONS = [("root", ROOTS), ("access", ACCESSES), ("op", OPS), ("elem", ELEMS), ("effect", EFFECTS)]
DIM_NAMES = [d for d, _ in DIMENSIONS]

# ---------------------------------------------------------------------------------------------
# Exclusions: combinations that are not about places and write permissions (a type error of the
# operation itself) or that cannot be written as a program. Each has a reason.

OPS_FOR_ELEM = {
    "i64":    {"read", "assign", "compound", "incdec", "mut_arg", "ref_bind", "refmut_bind", "tuple_target", "replace", "bind_write"},
    "f64":    {"read", "assign", "compound", "mut_arg", "ref_bind", "refmut_bind", "replace"},
    "string": {"read", "assign", "compound", "mut_arg", "ref_bind", "refmut_bind", "tuple_target", "replace"},
    "obj":    {"read", "assign", "mut_arg", "ref_bind", "refmut_bind", "mut_method", "tuple_target", "replace", "move", "bind_write"},
    "nobj":   {"read", "assign", "mut_arg", "ref_bind", "refmut_bind", "replace", "take"},
    "vec":    {"read", "loop", "loop_mut", "range_bind", "range_mut"},
    "ni64":   {"assign", "mut_arg", "refmut_bind", "tuple_target", "replace", "take"},
    "enum":   {"assign", "mut_arg", "refmut_bind", "tuple_target", "replace"},
    "sbox":   {"assign", "mut_arg", "refmut_bind", "tuple_target", "replace", "mut_method"},
    "pair":   {"assign", "mut_arg", "refmut_bind", "tuple_target", "replace"},
    "func":   {"assign", "replace"},
    "data":   {"assign", "replace"},
    "btup":   {"assign", "mut_arg", "refmut_bind", "replace"},
}

# M59: the statement that assigns the root anew after `ref E b = P;` (bind_write); roots without an
# entry cannot be assigned at this point for a reason of their own
WRITE_ROOT = {"local": "t = {v};", "field_this_mut": "this.t = {v};", "field_obj": "h.t = {v};",
              "shared_field": "s.t = {v};", "vec_elem": "v[0] = {v};", "map_at": "m.put(1, {v});",
              "call_ref": "h.t = {v};", "call_refmut": "h.t = {v};", "call_value": "h.t = {v};"}

SELF_SIBLING = {"local": "u", "const_local": "u", "field_this_mut": "this.u", "field_this_ro": "this.u",
                "field_obj": "h.u", "vec_elem": "v[1]", "shared_field": "s.u", "field_ref_obj": "g.u"}


def excluded(c):
    r, a, o, e, f = c["root"], c["access"], c["op"], c["elem"], c["effect"]
    if o not in OPS_FOR_ELEM[e]:
        return "Operation passt nicht zum Typ (Typfehler, nicht Gegenstand der Tabelle)"
    if e in VALUE_ELEMS and a not in VALUE_ACCESSES:
        return "der Zugriff hängt nicht vom Typ des Werts ab; ihn prüfen die übrigen Typen"
    if r == "literal" and e in ("sbox", "func", "data", "btup"):
        return "ein Tupelliteral hat ohne Zieltyp kein `shared`-Element; Werte ohne Kopie prüft `obj`"
    if e == "sbox" and (o == "refmut_bind" or a == "self" and r in ("ref_bind", "refmut_bind")):
        return "`ref Box b = P;` nennt keine Besitzform (Grammatik) und bindet das Objekt; das prüft `--results`"
    if r == "literal" and a == "self" and e != "vec":
        return "ein Literal eines Grundtyps oder Objekts ist kein Tupel; das Literal als Ziel prüft die Grammatik"
    if r == "literal" and a in ("safe", "safefield", "safeindex", "as", "shared"):
        return "ein Literal hat ohne Zieltyp keinen nullbaren Typ, keinen Basistyp und kein `shared`-Element"
    if e == "vec" and a in NULLABLE_ACCESS:
        return "eine nullbare Quelle ist ein Typfehler der Operation (R-6.2), nicht Gegenstand der Tabelle"
    if a == "choice" and r in ("call_refmut", "map_at"):
        return "eine Auswahl aus zwei Aufrufen derselben `mut`-Methode: der zweite widerspricht der Leihe des ersten (R-5.24/b)"
    if r == "literal" and o in ("range_bind", "range_mut"):
        return "ein Vektorliteral hat ohne Zieltyp den Elementtyp `i32` (Typfehler, nicht Gegenstand der Tabelle)"
    if o == "bind_write" and r not in WRITE_ROOT:
        return "die Wurzel lässt sich an dieser Stelle nicht neu belegen; die Bindung selbst prüft `ref_bind`"
    if r == "literal" and e in ("nobj", "ni64"):
        return "ein Tupelliteral hat ohne Zieltyp keinen nullbaren Elementtyp"
    if r == "static_const" and (e in ("obj", "nobj", "sbox", "func", "data", "btup") or a in ("field", "safefield", "as", "shared")):
        return "eine statische Konstante braucht einen Wert, der beim Übersetzen feststeht (R-7.3)"
    if f == "index" and r != "vec_elem":
        return "ein Index mit Wirkung braucht einen Index (nur Vektorelemente)"
    if f in ("rhs_same", "rhs_sibling"):
        if e != "i64":
            return "Wirkung rechts nur mit `i64` (`++`)"
        if o not in ("assign", "compound"):
            return "Wirkung rechts nur bei `=` und `+=`"
        if r in ("call_value", "literal", "map_at", "call_ref", "call_refmut") and f == "rhs_same":
            return "der Ort ist ein Aufruf: `P++` rechts würde ein zweites Ergebnis ändern, nicht P"
        if f == "rhs_sibling" and a == "self" and r not in SELF_SIBLING:
            return "kein Nachbarort derselben Art für diese Wurzel"
        if f == "rhs_sibling" and a in ("safefield", "as"):
            return "kein Nachbarort derselben Art für diesen Zugriff"
    if o == "move" and a in ("field", "shared"):
        return "Verschieben aus einem Feld eines Elements prüft dasselbe wie aus dem Element"
    return None


def all_cases():
    for vals in itertools.product(*[list(d.keys()) for _, d in DIMENSIONS]):
        c = dict(zip(DIM_NAMES, vals))
        c["id"] = case_id(c)
        yield c


def case_id(c):
    return "/".join(c[d] for d in DIM_NAMES)


def short_name(cid):
    """The class name of a case, unique by construction."""
    return "c_" + re.sub(r"[^A-Za-z0-9]", "_", cid)


# ---------------------------------------------------------------------------------------------
# Rendering

ETYPE = {"i64": "i64", "f64": "f64", "string": "string", "obj": "Box", "nobj": "Box?", "vec": "i64[]",
         "ni64": "i64?", "enum": "Color", "sbox": "shared Box", "pair": "(i64, string)",
         "func": "Func<i64>", "data": "Blob", "btup": "(Box, i64)"}
HOLDER = {"i64": "HI", "f64": "HF", "string": "HS", "obj": "HB", "nobj": "HN", "vec": "HV",
          "ni64": "HJ", "enum": "HE", "sbox": "HR", "pair": "HP", "func": "HC", "data": "HD", "btup": "HT"}
DOWN = {"i64": "XI", "f64": "XF", "string": "XS", "obj": "XB", "nobj": "XN"}
INIT = {"i64": "10", "f64": "1.5", "string": '"a"', "obj": "new Box(10)", "nobj": "new Box(10)", "vec": "[10, 11]",
        "ni64": "10", "enum": "Color::Red", "sbox": "new Box(10)", "pair": '(10, "a")',
        "func": "own () => 10", "data": "Blob::Some(new Box(10))", "btup": "(new Box(10), 1)"}
INIT2 = {"i64": "11", "f64": "3.5", "string": '"c"', "obj": "new Box(11)", "nobj": "new Box(11)", "vec": "[12, 13]",
         "ni64": "11", "enum": "Color::Green", "sbox": "new Box(11)", "pair": '(11, "c")',
         "func": "own () => 11", "data": "Blob::Some(new Box(11))", "btup": "(new Box(11), 2)"}
NEW = {"i64": "7", "f64": "2.5", "string": '"z"', "obj": "new Box(7)", "nobj": "new Box(7)",
       "ni64": "7", "enum": "Color::Blue", "sbox": "new Box(7)", "pair": '(7, "z")',
       "func": "own () => 7", "data": "Blob::Some(new Box(7))", "btup": "(new Box(7), 3)"}
NEW2 = {"i64": "8", "f64": "4.5", "string": '"y"', "obj": "new Box(8)", "nobj": "new Box(8)",
        "ni64": "8", "enum": "Color::Green", "sbox": "new Box(8)", "pair": '(8, "y")'}
COMPOUND = {"i64": "5", "f64": "1.0", "string": '"b"'}
INC = {"i64": "incI", "f64": "incF", "string": "incS", "obj": "incB", "nobj": "incN",
       "ni64": "incJ", "enum": "incE", "sbox": "incR", "pair": "incP", "btup": "incT"}

PRELUDE = """using cres.collections.Map;

class Box {
public:
    i64 n;
    constructor(i64 n) { this.n = n; }
    void bump() mut { n++; }
}

enum Color { Red, Green, Blue }
enum Blob { Empty, Some(Box b) }

class HI { public: i64 v; constructor(i64 v) { this.v = v; } }
class HF { public: f64 v; constructor(f64 v) { this.v = v; } }
class HS { public: string v; constructor(string v) { this.v = v; } }
class HB { public: Box v; constructor(own Box v) { this.v = v; } }
class HN { public: Box? v; constructor(own Box? v) { this.v = v; } }
class HV { public: i64[] v; constructor(own i64[] v) { this.v = v; } }
class HJ { public: i64? v; constructor(i64? v) { this.v = v; } }
class HE { public: Color v; constructor(Color v) { this.v = v; } }
class HR { public: shared Box v; constructor(shared Box v) { this.v = v; } }
class HP { public: (i64, string) v; constructor((i64, string) v) { this.v = v; } }
class HC { public: Func<i64> v; constructor(own Func<i64> v) { this.v = v; } }
class HD { public: Blob v; constructor(own Blob v) { this.v = v; } }
class HT { public: (Box, i64) v; constructor(own (Box, i64) v) { this.v = v; } }

// `ref T` nennt keine Besitzform; auf einen Verweis `shared Box` zeigt ein Ergebnis `ref T` nur so
class Gen<T> {
public:
    T t;
    constructor(own T t) { this.t = t; }
    ref T view() { return t; }
    ref mut T at() mut { return mut t; }
}

class XA { public: constructor() { } }
class XI : XA { public: i64 v; constructor(i64 v) { this.v = v; } }
class XF : XA { public: f64 v; constructor(f64 v) { this.v = v; } }
class XS : XA { public: string v; constructor(string v) { this.v = v; } }
class XB : XA { public: Box v; constructor(own Box v) { this.v = v; } }
class XN : XA { public: Box? v; constructor(own Box? v) { this.v = v; } }

class U {
public:
    static void incI(mut i64 a) { a += 100; }
    static void incF(mut f64 a) { a += 1.0; }
    static void incS(mut string a) { a += "!"; }
    static void incB(mut Box b) { b.n += 100; }
    static void incN(mut Box? b) { if (b != null) { b.n += 100; } }
    static void incAll(mut Slice<i64> s) { for (mut i64 x : mut s) { x += 100; } }
    static void incJ(mut i64? a) { a = (a ?? 0) + 100; }
    static void incE(mut Color a) { a = a == Color::Red ? Color::Green : Color::Red; }
    static void incR(mut shared Box b) { b = new Box(b.n + 100); }
    static void incP(mut (i64, string) p) { p = (p.0 + 100, p.1 + "!"); }
    static void incT(mut (Box, i64) t) { t.0.n += 100; }
    static bool yes() { return true; }
    static string color(Color c) { return c == Color::Red ? "Red" : c == Color::Green ? "Green" : "Blue"; }
    static string pair((i64, string) p) { return p.0.toString() + p.1; }
    static string blob(Blob b) {
        switch (b) {
            case Blob::Some(x): return x.n.toString();
            case Blob::Empty: return "-";
        }
    }
}
"""


def show(e, x, nullable=False):
    if nullable:
        # M59: a value read through `?.` (`E?`)
        if e == "i64":
            return f"(({x}) ?? -1).toString()"
        if e == "f64":
            return f"(({x}) ?? -1.0).toString()"
        if e == "string":
            return f'(({x}) ?? "null")'
        return f"(({x})?.n ?? -1).toString()"
    if e in ("i64", "f64"):
        return f"({x}).toString()"
    if e == "string":
        return f"({x})"
    if e in ("obj", "sbox"):
        return f"({x}).n.toString()"
    if e == "ni64":
        return f"(({x}) ?? -1).toString()"
    if e in ("enum", "pair", "data"):
        return {"enum": "U::color", "pair": "U::pair", "data": "U::blob"}[e] + f"({x})"
    if e == "func":
        return f"({x})().toString()"
    if e == "btup":
        return f"({x}).0.n.toString()"
    if e == "vec":
        return f"({x})[0].toString()"
    return f"(({x})?.n ?? -1).toString()"


def nullable(c):
    return c["access"] in NULLABLE_ACCESS


def netype(c):
    """Type of the value of the place: `E`, behind `?.` `E?`."""
    E = ETYPE[c["elem"]]
    return E + "?" if nullable(c) and not E.endswith("?") else E


def ttype(c):
    E = ETYPE[c["elem"]]
    a = c["access"]
    if a == "self":
        return E
    if a in ("elem", "paren", "choice"):
        return f"({E}, i64)"
    if a == "nested":
        return f"(({E}, i64), i64)"
    if a == "safe":
        return f"({E}, i64)?"
    if a == "safeindex":
        return f"({E}[], i64)?"
    if a == "safefield":
        return f"{HOLDER[c['elem']]}?"
    if a == "as":
        return "XA"
    if a in ("index", "range"):
        return f"{E}[]"
    if a == "shared":
        return f"(shared {HOLDER[c['elem']]}, i64)"
    return f"({HOLDER[c['elem']]}, i64)"


# --noop-shared: R-4.52 says that `shared` before a copyable type changes nothing. Where the type of
# the root can carry the form (a variable, a field, a parameter, a loop variable, an element, a value
# of a map, a result) it is written `shared T`; `ref T` and `mut T` cannot carry it.
NOOP_SHARED = False


def copyable(c):
    a = c["access"]
    if a == "shared":
        return True             # (shared H, i64): copied element by element, whatever H holds
    if c["elem"] == "sbox":
        return a in ("elem", "nested")      # `shared shared Box` gibt es nicht
    return c["elem"] in ("i64", "f64", "string", "ni64", "enum", "pair") \
        and a in ("self", "elem", "paren", "nested", "choice", "safe")


def noop_case(c):
    """Does the case declare its root with a copyable type at a place where `shared T` can stand?"""
    return copyable(c) and c["root"] != "literal"


def dtype(c):
    """The declared type of the root."""
    return ("shared " if NOOP_SHARED and copyable(c) else "") + ttype(c)


def typed(c, v):
    """A literal as root takes no type from a declaration: where an operation needs the exact type
    of the place (R-8.19), its numbers state it."""
    if c["root"] != "literal" or c["elem"] not in ("vec", "pair"):
        return v
    return re.sub(r"\d+", lambda m: f"cast<i64>({m[0]})", v)


def tinit(c, second=False):
    v = typed(c, (INIT2 if second else INIT)[c["elem"]])
    a = c["access"]
    if a == "self":
        return v
    if a in ("elem", "paren", "choice", "safe"):
        return f"({v}, {21 if second else 20})"
    if a == "nested":
        return f"(({v}, 30), {21 if second else 20})"
    if a == "safefield":
        return f"new {HOLDER[c['elem']]}({v})"
    if a == "as":
        return f"new {DOWN[c['elem']]}({v})"
    if a in ("index", "range"):
        w = typed(c, (INIT if second else INIT2)[c["elem"]])
        return f"[{v}, {w}]"
    if a == "safeindex":
        return f"([{v}, {(INIT if second else INIT2)[c['elem']]}], {21 if second else 20})"
    return f"(new {HOLDER[c['elem']]}({v}), {21 if second else 20})"


def place(c, r):
    a = c["access"]
    if a == "as":
        return f"({r} as {DOWN[c['elem']]})?.v"
    return {"self": r, "elem": f"{r}.0", "paren": f"({r}).0", "nested": f"{r}.0.0", "field": f"{r}.0.v",
            "safe": f"{r}?.0", "safefield": f"{r}?.v", "safeindex": f"{r}?.0[0]", "index": f"{r}[0]", "range": f"{r}[0..2][0]",
            "choice": f"(U::yes() ? {r} : {r}).0", "shared": f"{r}.0.v"}[a]


def sibling(c, r, root_self=None):
    a = c["access"]
    if a == "self":
        return root_self
    return {"elem": f"{r}.1", "paren": f"({r}).1", "nested": f"{r}.0.1", "field": f"{r}.1",
            "safe": f"{r}?.1", "safeindex": f"{r}?.0[1]", "index": f"{r}[1]", "range": f"{r}[0..2][1]",
            "choice": f"(U::yes() ? {r} : {r}).1", "shared": f"{r}.1"}[a]


def op_lines(c, tag, p, s, wroot=None):
    """Statements of the operation on place p (s: neighbour place for rhs_sibling; wroot: the
    statement that assigns the root anew, for bind_write)."""
    o, e, f = c["op"], c["elem"], c["effect"]
    E = ETYPE[e]
    nl = nullable(c)
    NE = netype(c)
    if f == "rhs_same":
        return [f"{p} = {p}++ + 1;"] if o == "assign" else [f"{p} += {p}++;"]
    if f == "rhs_sibling":
        return [f"{p} = {s}++;"] if o == "assign" else [f"{p} += {s}++;"]
    if o == "read":
        return [f'print("{tag} r " + {show(e, p, nl)});']
    if o == "bind_write":
        return [f"ref {NE} b = {p};", wroot, f'print("{tag} r " + {show(e, "b", nl)});']
    if o == "loop":
        return [f'for (i64 q : {p}) {{ print("{tag} l " + q.toString()); }}']
    if o == "loop_mut":
        return [f"for (mut i64 q : mut {p}) {{ q += 100; }}"]
    if o == "range_bind":
        return [f"Slice<i64> sl = {p}[0..1];", f'print("{tag} r " + sl[0].toString());']
    if o == "range_mut":
        return [f"U::incAll(mut {p}[0..2]);"]
    if o == "assign":
        return [f"{p} = {NEW[e]};"]
    if o == "compound":
        return [f"{p} += {COMPOUND[e]};"]
    if o == "incdec":
        return [f"{p}++;"]
    if o == "mut_arg":
        return [f"U::{INC[e]}(mut {p});"]
    if o == "ref_bind":
        return [f"ref {NE} b = {p};", f'print("{tag} r " + {show(e, "b", nl)});']
    if o == "refmut_bind":
        w = {"i64": "b = 7;", "f64": "b = 2.5;", "string": 'b = "z";', "obj": "b.bump();",
             "nobj": "if (b != null) { b.n += 100; }", "ni64": "b = 7;", "enum": "b = Color::Blue;",
             "sbox": "b = new Box(7);", "pair": 'b = (7, "z");', "btup": "b.0.n += 100;"}[e]
        return [f"ref mut {NE} b = mut {p};", w]
    if o == "mut_method":
        return [f"{p}.bump();"]
    if o == "tuple_target":
        return [f"{E} w = {INIT2[e]};", f"({p}, w) = ({NEW[e]}, {NEW2[e]});", f'print("{tag} w " + {show(e, "w")});']
    if o == "replace":
        return [f"{E} old = replace(mut {p}, {NEW[e]});", f'print("{tag} o " + {show(e, "old")});']
    if o == "take":
        return [f"{E} old = take(mut {p});", f'print("{tag} o " + {show(e, "old")});']
    if o == "move":
        # hinter `?.` und `as` ist der Wert nullbar: `Box? o = P;` (R-6.17)
        return [f"{NE} o = {p};", f'print("{tag} m " + {show(e, "o", nl)});']
    raise ValueError(o)


def render(c):
    """Class text of a case as a list of (line, is_op) pairs."""
    tag = short_name(c["id"])
    r = c["root"]
    T = ttype(c)
    D = dtype(c)
    init = tinit(c)
    out = []

    def add(line, op=False):
        out.append((line, op))

    def ops(rexpr, ind, self_sib=None):
        p = place(c, rexpr)
        s = sibling(c, rexpr, self_sib) if c["effect"] == "rhs_sibling" else None
        wroot = WRITE_ROOT[r].format(v=tinit(c, True)) if c["op"] == "bind_write" else None
        for ln in op_lines(c, tag, p, s, wroot):
            add(ind + ln, True)

    def after(rexpr, ind, self_sib=None, extra=()):
        if c["op"] == "move":
            return
        add(f'{ind}print("{tag} a " + {show(c["elem"], place(c, rexpr), nullable(c))});')
        if c["effect"] == "rhs_sibling":
            sb = sibling(c, rexpr, self_sib)
            add(f'{ind}print("{tag} s " + {show("i64", sb, nullable(c) and c["access"] != "self")});')
        for x in extra:
            add(ind + x)

    # a result `ref T` with T = shared Box: only a generic class has one
    gen = c["elem"] == "sbox" and c["access"] == "self" and r in ("call_ref", "call_refmut")
    I1, I2, I3 = "    ", "        ", "            "
    add(f"class {tag} {{")
    add("public:")
    add(f"{I1}{D} t = {init};")
    add(f"{I1}i64 u = 20;")
    if r == "static_const":
        add(f"{I1}static const {D} SC = {init};")
    if r == "call_ref" and not gen:
        add(f"{I1}ref {T} view() {{ return t; }}")
    if r == "call_refmut" and not gen:
        add(f"{I1}ref mut {T} at() mut {{ return mut t; }}")
    if r == "call_value":
        add(f"{I1}{D} get() {{ return {init}; }}")
    if r in ("field_this_ro", "field_this_mut"):
        add(f"{I1}void go(){' mut' if r == 'field_this_mut' else ''} {{")
        ops("this.t", I2, "this.u")
        add(f"{I1}}}")
    if r in ("param_ro", "param_mut"):
        add(f"{I1}static void p({'mut ' + T if r == 'param_mut' else D} x) {{")
        ops("x", I2)
        add(f"{I1}}}")
    add(f"{I1}static void run() {{")
    if r in ("local", "const_local"):
        add(f"{I2}{'const ' if r == 'const_local' else ''}{D} t = {init};")
        add(f"{I2}i64 u = 20;")
        add(f"{I2}{{")
        ops("t", I3, "u")
        add(f"{I2}}}")
        after("t", I2, "u")
    elif r == "static_const":
        add(f"{I2}{{")
        ops(f"{tag}::SC", I3)
        add(f"{I2}}}")
        after(f"{tag}::SC", I2)
    elif r in ("param_ro", "param_mut"):
        add(f"{I2}{D} t = {init};")
        add(f"{I2}{tag}::p({'mut ' if r == 'param_mut' else ''}t);")
        after("t", I2)
    elif r in ("ref_bind", "refmut_bind"):
        add(f"{I2}{D} t = {init};")
        add(f"{I2}{{")
        if r == "ref_bind":
            add(f"{I3}ref {T} x = t;")
        else:
            add(f"{I3}ref mut {T} x = mut t;")
        ops("x", I3)
        add(f"{I2}}}")
        after("t", I2)
    elif r in ("loop_ro", "loop_mut"):
        add(f"{I2}{D}[] v = [{init}];")
        if r == "loop_ro":
            add(f"{I2}for ({D} x : v) {{")
        else:
            add(f"{I2}for (mut {D} x : mut v) {{")
        ops("x", I3)
        add(f"{I2}}}")
        after("v[0]", I2)
    elif r in ("field_this_ro", "field_this_mut"):
        add(f"{I2}{tag} h = new {tag}();")
        add(f"{I2}h.go();")
        after("h.t", I2, "h.u")
    elif r == "field_obj":
        add(f"{I2}{tag} h = new {tag}();")
        add(f"{I2}{{")
        ops("h.t", I3, "h.u")
        add(f"{I2}}}")
        after("h.t", I2, "h.u")
    elif r == "field_ref_obj":
        add(f"{I2}{tag} h = new {tag}();")
        add(f"{I2}{{")
        add(f"{I3}ref {tag} g = h;")
        ops("g.t", I3, "g.u")
        add(f"{I2}}}")
        after("h.t", I2, "h.u")
    elif r == "vec_elem":
        add(f"{I2}{D}[] v = [{init}, {tinit(c, True)}];")
        add(f"{I2}i64 k = 0;")
        add(f"{I2}{{")
        ops("v[k++]" if c["effect"] == "index" else "v[0]", I3, "v[1]")
        add(f"{I2}}}")
        after("v[0]", I2, "v[1]", [f'print("{tag} k " + k.toString());'] if c["effect"] == "index" else ())
    elif r == "map_at":
        add(f"{I2}Map<i64, {D}> m = new Map<i64, {D}>();")
        add(f"{I2}m.put(1, {init});")
        add(f"{I2}{{")
        ops("m.at(1)", I3)
        add(f"{I2}}}")
        after("m.at(1)", I2)
    elif r in ("call_ref", "call_refmut", "call_value"):
        call = {"call_ref": "h.view()", "call_refmut": "h.at()", "call_value": "h.get()"}[r]
        add(f"{I2}Gen<{T}> h = new Gen<{T}>({init});" if gen else f"{I2}{tag} h = new {tag}();")
        add(f"{I2}{{")
        ops(call, I3)
        add(f"{I2}}}")
        after("h.t", I2)
    elif r == "literal":
        add(f"{I2}{{")
        ops(init, I3)
        add(f"{I2}}}")
        after(init, I2)
    elif r == "shared_field":
        add(f"{I2}shared {tag} s = new {tag}();")
        add(f"{I2}{{")
        ops("s.t", I3, "s.u")
        add(f"{I2}}}")
        after("s.t", I2, "s.u")
    else:
        raise ValueError(r)
    add(f"{I1}}}")
    add("}")
    return out


def program(cases, with_main=True):
    """Text of a file with the given cases and the line ranges of each case.

    Returns (text, info) with info[id] = {"lines": (first, last), "op": set of op lines}."""
    lines = PRELUDE.split("\n")
    info = {}
    for c in cases:
        lines.append("")
        first = len(lines) + 1
        ops = set()
        for text, is_op in render(c):
            lines.append(text)
            if is_op:
                ops.add(len(lines))
        info[c["id"]] = {"lines": (first, len(lines)), "op": ops}
    lines.append("")
    if with_main:
        lines.append("i32 main(string[] args) {")
        for c in cases:
            lines.append(f"    {short_name(c['id'])}::run();")
        lines.append("    return 0;")
        lines.append("}")
    else:
        lines.append("i32 main(string[] args) { return 0; }")
    return "\n".join(lines) + "\n", info


# ---------------------------------------------------------------------------------------------
# Pairwise selection (greedy in the manner of IPOG, without third-party packages)

def pairwise(cases):
    """A subset of the admissible cases covering every admissible pair of values of two
    dimensions, plus every admissible triple of root, op and access."""
    def pairs_of(c):
        return {(i, c[DIM_NAMES[i]], j, c[DIM_NAMES[j]]) for i, j in itertools.combinations(range(len(DIM_NAMES)), 2)}

    need = set()
    for c in cases:
        need |= pairs_of(c)
    by_triple = {}
    for c in cases:
        by_triple.setdefault((c["root"], c["op"], c["access"]), []).append(c)
    chosen = {}
    for t in sorted(by_triple):
        best = max(by_triple[t], key=lambda c: (len(pairs_of(c) & need), c["id"]))
        chosen[best["id"]] = best
        need -= pairs_of(best)
    rest = [c for c in cases if c["id"] not in chosen]
    while need:
        best = max(rest, key=lambda c: (len(pairs_of(c) & need), c["id"]))
        gain = pairs_of(best) & need
        if not gain:
            break
        chosen[best["id"]] = best
        need -= gain
        rest.remove(best)
    return [c for c in cases if c["id"] in chosen]


# ---------------------------------------------------------------------------------------------
# Running the implementations

ERR_CRESC = re.compile(r"^(?:.*[/\\])?([^/\\:]+\.cres):(\d+):(\d+): Error \[([^\]]*)\]\s*(.*)$")
ERR_CRESCC = re.compile(r"^error (?:.*[/\\])?([^/\\: ]+\.cres):(\d+):(\d+) \[([^\]]*)\]\s*(.*)$")


def parse_errors(out, rx):
    errs = []
    for line in out.splitlines():
        m = rx.match(line.strip())
        if m:
            rules = [x.strip() for x in m.group(4).split(",") if x.strip()]
            errs.append((int(m.group(2)), rules, m.group(5)))
    return errs


def run(cmd, env=None, timeout=600, cwd=None):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=env, timeout=timeout, cwd=cwd)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT"


class Tools:
    def __init__(self, a):
        ext = ".exe" if os.name == "nt" else ""
        self.cresc = a.cresc or os.path.join(ROOT, "cresc", "target", "debug", "cresc" + ext)
        self.crescc = a.crescc or os.path.join(HERE, "build", "crescc" + ext)
        self.std = a.std or os.path.join(ROOT, "cresc", "std")
        for exe in (self.cresc, self.crescc):
            if not os.path.exists(exe) and not shutil.which(exe):
                tool_error(f"not found: {exe}")
        cresi = os.path.join(os.path.dirname(os.path.abspath(self.crescc)), "cresi" + ext)
        if "cresi" in (getattr(a, "impls", "") or "").split(",") and os.path.exists(self.crescc) and not os.path.exists(cresi):
            tool_error(f"not found: {cresi} (crescc run --interp needs cresi next to crescc)")
        same = getattr(a, "same", None)
        if same and not os.path.isfile(same):
            tool_error(f"not found: {same}")
        self.same = unchanged.Unchanged(self.crescc, same) if same else None
        # time (time.time()) after which static() waits for no answer any more (a mutant that does not end)
        self.ends = None
        # --stop: the first deviation ends the check of a table; the cases are mixed, so that the
        # kinds of cases that a fault changes come early
        self.stop = bool(getattr(a, "stop", False))
        self.found = threading.Event()

    def order(self, cases):
        return random.Random(0).sample(cases, len(cases)) if self.stop else cases

    def spread(self, cases):
        """With --stop: (the cases until every value of every part of the id has come once and then every
        pair of values, the rest). A fault that only one value or one pair shows is found early, however
        few cases have it."""
        out, rest = [], self.order(cases)
        for n in (1, 2):
            seen, later = set(), []
            for c in rest:
                new = set(itertools.combinations(enumerate(c["id"].split("/")[1:]), n)) - seen
                seen |= new
                (out if new else later).append(c)
            rest = later
        return out, rest

    def note(self, deviation):
        if deviation and self.stop:
            self.found.set()
        return deviation

    def unchanged(self, impl, path):
        """native code with --same: the program at path is the one of the other build"""
        if self.same is None or impl not in ("native", "release", "nocompact", "nospec"):
            return False
        env = dict(os.environ)
        if impl in ("nocompact", "nospec"):
            env["CRES_GEN_" + impl.upper()] = "1"
        return self.same.native(path, impl == "release", env)

    def part(self, impl, n):
        """cases in one program; with --same small programs, because one changed case builds them all"""
        return n if self.same is None or impl in ("cresc", "crescc", "cresi") else max(1, n // 5)

    def static(self, impl, path):
        left = 600 if self.ends is None else max(1, min(600, self.ends - time.time()))
        if impl == "cresc":
            code, out = run([self.cresc, "check", path], timeout=left)
            return parse_errors(out, ERR_CRESC), code, out
        code, out = run([self.crescc, "diagnose", self.std, path], timeout=left)
        return parse_errors(out, ERR_CRESCC), code, out

    def prepare(self, impl, path):
        """Command that runs the program at path (native code: built once) and the error of the build."""
        if impl == "cresc":
            return [self.cresc, "run", path], None
        if impl == "cresi":
            return [self.crescc, "run", "--interp", path], None
        exe = f"{path[:-5]}_{impl}" + (".exe" if os.name == "nt" else "")
        env = dict(os.environ)
        if impl in ("nocompact", "nospec"):
            env["CRES_GEN_" + impl.upper()] = "1"
        code, out = run([self.crescc, "build"] + (["--release"] if impl == "release" else []) + [path, "-o", exe], env=env, timeout=1800)
        return [exe], (None if code == 0 else out.strip()[-300:])

    def runtime(self, impl, path):
        env = dict(os.environ)
        if impl == "cresc":
            cmd = [self.cresc, "run", path]
        elif impl == "cresi":
            cmd = [self.crescc, "run", "--interp", path]
        else:
            cmd = [self.crescc, "run"] + (["--release"] if impl == "release" else []) + [path]
            if impl == "nocompact":
                env["CRES_GEN_NOCOMPACT"] = "1"
            if impl == "nospec":
                env["CRES_GEN_NOSPEC"] = "1"
        return run(cmd, env=env, timeout=1800)


def model_verdicts(cases):
    from places.model import judge
    return {c["id"]: judge({k: c[k] for k in DIM_NAMES}) for c in cases}


def classify(case_info, errs):
    """Verdict of an implementation for one case from the errors in the file."""
    lo, hi = case_info["lines"]
    mine = [(ln, rules, msg) for ln, rules, msg in errs if lo <= ln <= hi]
    if not mine:
        return {"verdict": "ok"}
    # every message of the case, for mutate_checker.py (a mutant may change only the number or the
    # text of the messages)
    msgs = [f"{ln - lo}:{','.join(rules)}:{msg}" for ln, rules, msg in mine]
    op = [(ln, rules, msg) for ln, rules, msg in mine if ln in case_info["op"]]
    if op and len(op) == len(mine):
        rules = []
        for _, rs, _ in op:
            rules += [r for r in rs if r not in rules]
        return {"verdict": "error", "rules": rules, "msg": op[0][2], "line": op[0][0],
                "lines": sorted({ln for ln, _, _ in op}),
                "opidx": sorted(case_info["op"]).index(op[0][0]), "msgs": msgs}
    ln, rules, msg = [m for m in mine if m[0] not in case_info["op"]][0]
    return {"verdict": "setup", "rules": rules, "msg": msg, "line": ln, "msgs": msgs}


def chunks(xs, n):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def static_check(tools, impls, cases, work, jobs):
    """impl -> id -> verdict"""
    res = {i: {} for i in impls}
    os.makedirs(work, exist_ok=True)
    files = []
    for k, part in enumerate(chunks(cases, 250)):
        text, info = program(part, with_main=False)
        path = os.path.join(work, f"static_{k:03d}.cres")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        files.append((path, info))

    def one(impl, path, info):
        errs, code, out = tools.static(impl, path)
        if code != 0 and not errs:
            return impl, {cid: {"verdict": "crash", "msg": out.strip()[-300:]} for cid in info}
        outside = [e for e in errs if not any(ci["lines"][0] <= e[0] <= ci["lines"][1] for ci in info.values())]
        if outside:
            msg = f"error outside the cases, line {outside[0][0]}: {outside[0][1]} {outside[0][2]}"
            return impl, {cid: {"verdict": "crash", "msg": msg} for cid in info}
        return impl, {cid: classify(ci, errs) for cid, ci in info.items()}

    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        futs = [ex.submit(one, impl, p, i) for impl in impls for p, i in files]
        for fu in futs:
            impl, d = fu.result()
            res[impl].update(d)
    return res


def parse_output(out):
    lines = {}
    for line in out.splitlines():
        m = re.match(r"^(c_\S+) (.*)$", line.rstrip("\r"))
        if m:
            lines.setdefault(m.group(1), []).append(m.group(2))
    return lines


def runtime_check(tools, impls, cases, expected, work, jobs):
    """impl -> id -> list of output lines (with a last line "<abort …>" if the case stopped)."""
    res = {i: {} for i in impls}
    os.makedirs(work, exist_ok=True)

    def run_file(impl, part, label):
        text, _ = program(part)
        path = os.path.join(work, f"run_{impl}_{label}.cres")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        if tools.unchanged(impl, path):
            return None, "", {}
        code, out = tools.runtime(impl, path)
        return code, out, parse_output(out)

    def check(impl, part, label):
        """Run a part; if it does not finish cleanly, split it to find the case that stops it."""
        code, out, got = run_file(impl, part, label)
        if code is None:
            return {c["id"]: expected.get(c["id"], []) for c in part}
        if code == 0:
            return {c["id"]: got.get(short_name(c["id"]), []) for c in part}
        if len(part) == 1:
            r = got.get(short_name(part[0]["id"]), [])
            tail = out.strip().splitlines()
            return {part[0]["id"]: r + [f"<abort {code}: {(tail[-1] if tail else '?')[:160]}>"]}
        done = {}
        rest = []
        for c in part:
            n = short_name(c["id"])
            if not rest and n in got and len(got[n]) >= len(expected.get(c["id"], [])):
                done[c["id"]] = got[n]
            else:
                rest.append(c)
        if len(rest) == len(part):
            mid = len(part) // 2
            done.update(check(impl, part[:mid], label + "a"))
            done.update(check(impl, part[mid:], label + "b"))
            return done
        done.update(check(impl, rest[:1], label + "x"))
        if rest[1:]:
            done.update(check(impl, rest[1:], label + "y"))
        return done

    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        futs = []
        for impl in impls:
            for k, part in enumerate(chunks(cases, tools.part(impl, 150))):
                futs.append((impl, ex.submit(check, impl, part, f"{k:03d}")))
        for impl, fu in futs:
            res[impl].update(fu.result())
    return res


def same_rules(model_rules, impl_rules):
    return bool(set(model_rules) & set(impl_rules)) if model_rules else True


# ---------------------------------------------------------------------------------------------

def table_markdown(cases, verdicts):
    out = ["| Fall | Urteil des Modells | Regeln | Ausgabe | Aussagen |", "|---|---|---|---|---|"]
    for c in cases:
        v = verdicts[c["id"]]
        outp = "; ".join(v.get("output") or []) if v["verdict"] == "ok" else ""
        out.append(f"| `{c['id']}` | {v['verdict']} | {', '.join(v.get('rules', []))} | {outp} | {', '.join(v.get('statements', []))} |")
    return "\n".join(out) + "\n"


def emit_tests(cases, verdicts, directory, chapter="4"):
    """Representatives as conformance tests: one rejected test per (root, access, op) with a
    rejection, one runtime test per (root, op) with all accepted accesses and element types."""
    os.makedirs(os.path.join(directory, "rejected"), exist_ok=True)
    os.makedirs(os.path.join(directory, "runtime"), exist_ok=True)
    written = 0
    seen = set()
    for c in cases:
        v = verdicts[c["id"]]
        if v["verdict"] != "error" or c["effect"] != "none":
            continue
        key = (c["root"], c["access"], c["op"])
        if key in seen:
            continue
        seen.add(key)
        text, info = program([c], with_main=False)
        ln = min(info[c["id"]]["op"])
        lines = text.split("\n")
        lines[ln - 1] += " // FEHLER"
        # R-14.4: Die erste Regel ist die der erwarteten Meldung, kein Vorschlag V-n
        head = [f"// Konformitätstest Kapitel {chapter} – muss abgelehnt werden (erzeugt von combos.py, M55).",
                f"// Regel: {', '.join(sorted(v['rules'], key=lambda r: not r.startswith('R-')))}",
                f"// Aussage: {', '.join(v['statements'])}" if v.get("statements") else None,
                f"// Erwartet: genau ein Fehler, in der mit FEHLER markierten Zeile (Fall {c['id']})."]
        name = f"g_{c['root']}_{c['access']}_{c['op']}.cres"
        with open(os.path.join(directory, "rejected", name), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join([h for h in head if h] + lines))
        written += 1
    groups = {}
    for c in cases:
        if verdicts[c["id"]]["verdict"] == "ok":
            groups.setdefault((c["root"], c["op"]), []).append(c)
    for (r, o), part in sorted(groups.items()):
        text, _ = program(part)
        exp, stmts = [], []
        for c in part:
            exp += [f"{short_name(c['id'])} {x}" for x in verdicts[c["id"]].get("output", [])]
            for s in verdicts[c["id"]].get("statements", []):
                if s not in stmts:
                    stmts.append(s)
        esc = "\\n".join(x.replace("\\", "\\\\").replace('"', '\\"') for x in exp)
        head = [f"// Konformitätstest Kapitel {chapter} – Laufzeit (erzeugt von combos.py, M55).",
                "// Regel: R-4.49, R-8.19",
                f"// Aussage: {', '.join(stmts)}" if stmts else None,
                f'// Erwartet: Ausgabe "{esc}"; Exit-Code 0',
                f"// Wurzel {r}, Operation {o}: alle angenommenen Zugriffe, Elementtypen und Wirkungen."]
        with open(os.path.join(directory, "runtime", f"g_{r}_{o}.cres"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join([h for h in head if h]) + "\n" + text)
        written += 1
    return written


def catalog_obligations():
    """statement -> set of obligations (accepted, rejected, runtime) from Cres Rule Catalog.md"""
    rx = re.compile(r"^\| (R-\d+\.\d+/[a-z]+) \| .* \| ([^|]*) \|[ \t]*$", re.M)
    doc = open(os.path.join(ROOT, "Cres Rule Catalog.md"), encoding="utf-8").read()
    out = {}
    for m in rx.finditer(doc):
        words = {w.strip() for w in m.group(2).split(",")}
        out[m.group(1)] = {w for w in words if w in ("accepted", "rejected", "runtime")}
    return out


def existing_claims():
    """(statement, kind) already met by a test with a header // Aussage: (kind accepted/rejected/runtime)"""
    met = set()
    base = os.path.join(ROOT, "conformance")
    rx = re.compile(r"R-\d+\.\d+/[a-z]+")
    for dirpath, _, files in os.walk(base):
        kind = next((k for k in ("accepted", "rejected", "runtime") if os.sep + k in dirpath + os.sep), None)
        if not kind:
            continue
        for fn in files:
            if not fn.endswith(".cres") and fn != "cres.yaml":
                continue
            with open(os.path.join(dirpath, fn), encoding="utf-8") as f:
                head = [next(f, "") for _ in range(10)]
            for ln in head:
                if "Aussage:" in ln:
                    for sid in rx.findall(ln):
                        met.add((sid, kind))
                        if kind == "runtime":
                            met.add((sid, "accepted"))
    return met


CHAPTER_DIRS = {"4": "ch04_types", "5": "ch05_ownership", "8": "ch08_statements"}


def next_number(directory, prefix, floor=1):
    n = floor - 1
    if os.path.isdir(directory):
        for fn in os.listdir(directory):
            m = re.match(prefix + r"(\d+)_", fn)
            if m:
                n = max(n, int(m.group(1)))
    return n + 1


def write_rejected(chosen, verdicts, prefix="", floor=1):
    written = []
    for c in chosen:
        m = verdicts[c["id"]]
        ch = c["expect"].split("-")[1].split(".")[0]
        if not ch.isdigit():
            ch = "8"
        cdir = CHAPTER_DIRS.get(ch, "ch08_statements")
        d = os.path.join(ROOT, "conformance", cdir, "rejected")
        os.makedirs(d, exist_ok=True)
        num = next_number(d, "n", floor)
        name = f"n{num:02d}_{prefix}{c['root']}_{c['access']}_{c['op']}_{c['elem']}.cres"
        text, info = program([c], with_main=False)
        lines = text.split("\n")
        ln = sorted(info[c["id"]]["op"])[c.get("opidx", 0)]
        lines[ln - 1] += " // FEHLER"
        rules = [c["expect"]] + [r for r in m["rules"] if r != c["expect"]]
        # R-14.4: mehrere Fehler in der markierten Zeile muss der Kopf ankündigen
        count = "je ein Fehler für jeden Verstoß" if c["errors"] > 1 else "genau ein Fehler"
        head = [f"// Konformitätstest Kapitel {cdir[2:4].lstrip('0')} – muss abgelehnt werden.",
                f"// Regel: {', '.join(rules)}",
                f"// Aussage: {', '.join(m['statements'])}",
                f"// Erwartet: {count}, in der mit FEHLER markierten Zeile ({m.get('reason', '')}).",
                f"// Erzeugt von cres-compiler/combos.py (M55), Fall {c['id']}."]
        with open(os.path.join(d, name), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(head + lines))
        written.append(os.path.join(d, name))
    return written


def write_runtime(chosen, verdicts, title="places_table", size=30, floor=1):
    written = []
    d = os.path.join(ROOT, "conformance", "ch08_statements", "runtime")
    for part in chunks(chosen, size):
        num = next_number(d, "l", floor)
        name = f"l{num:02d}_{title}.cres"
        text, _ = program(part)
        exp, stmts, rules = [], [], []
        for c in part:
            m = verdicts[c["id"]]
            exp += [f"{short_name(c['id'])} {x}" for x in m.get("output", [])]
            stmts += [x for x in m.get("statements", []) if x not in stmts]
        for x in stmts:
            r = x.split("/")[0]
            if r not in rules:
                rules.append(r)
        esc = "\\n".join(x.replace("\\", "\\\\").replace('"', '\\"') for x in exp)
        head = ["// Konformitätstest Kapitel 8 – Laufzeit.",
                f"// Regel: {', '.join(rules)}",
                f"// Aussage: {', '.join(stmts)}",
                f'// Erwartet: Ausgabe "{esc}"; Exit-Code 0',
                "// Erzeugt von cres-compiler/combos.py (M55): Fälle " + ", ".join(c["id"] for c in part) + "."]
        with open(os.path.join(d, name), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(head) + "\n" + text)
        written.append(os.path.join(d, name))
    return written


def preference(c):
    """simple cases first: direct access, i64, no effect"""
    return tuple(list(DIMENSIONS[i][1]).index(c[DIMENSIONS[i][0]]) for i in (1, 3, 4))


def common_rules(m, a, b):
    """The rules R-n.m that the model and both compilers name; a test header begins with one (R-14.4)"""
    return [r for r in m.get("rules", []) if r.startswith("R-") and r in a.get("rules", []) and r in b.get("rules", [])]


def represent_tests(cases, verdicts, tools, work):
    """M55, goal (3): one conformance test per pair (root, operation) and verdict: a rejected test for
    each pair with a rejected case, the accepted cases in a few runtime tests."""
    errs = [c for c in cases if verdicts[c["id"]]["verdict"] == "error"]
    st = static_check(tools, ["cresc", "crescc"], errs, os.path.join(work, "rep"), 4)
    rej, seen = [], set()
    for c in sorted(errs, key=preference):
        k = (c["root"], c["op"])
        if k in seen:
            continue
        m = verdicts[c["id"]]
        a, b = st["cresc"].get(c["id"], {}), st["crescc"].get(c["id"], {})
        if a.get("verdict") != "error" or b.get("verdict") != "error":
            continue
        common = common_rules(m, a, b)
        if not common or len(a.get("lines", [])) != 1 or a.get("lines") != b.get("lines"):
            continue
        c = dict(c)
        c["expect"] = common[0]
        c["errors"] = max(len(a["msgs"]), len(b["msgs"]))
        c["opidx"] = a.get("opidx", 0)
        rej.append(c)
        seen.add(k)
    run, seen_ok = [], set()
    for c in sorted((c for c in cases if verdicts[c["id"]]["verdict"] == "ok"), key=preference):
        k = (c["root"], c["op"])
        if k not in seen_ok:
            seen_ok.add(k)
            run.append(c)
    missing = sorted({(c["root"], c["op"]) for c in errs} - seen)
    return write_rejected(rej, verdicts, "rep_", 200) + write_runtime(run, verdicts, "places_pairs", 50, 60), missing


def cover_tests(cases, verdicts, tools, work, dry=False):
    """M55: as few cases as possible that meet every test obligation of the catalog a case can meet
    (rejected: one test per case; runtime: the chosen accepted cases in a few files), written to
    conformance/ with a header // Aussage:. Obligations already met by a test stay as they are."""
    need = catalog_obligations()
    met = existing_claims()
    want = {(sid, k) for sid, ks in need.items() for k in ks if (sid, k) not in met}
    # the rules both compilers name, so that the header names one they report
    errs = [c for c in cases if verdicts[c["id"]]["verdict"] == "error" and c["effect"] == "none"]
    st = static_check(tools, ["cresc", "crescc"], errs, os.path.join(work, "cover"), 4)

    def gain_rej(c):
        return {(s, "rejected") for s in verdicts[c["id"]].get("statements", [])} & want

    def gain_run(c):
        g = set()
        for s in verdicts[c["id"]].get("statements", []):
            g |= {(s, "runtime"), (s, "accepted")}
        return g & want

    def pick(pool, gain):
        chosen = []
        while True:
            best, bg = None, set()
            for c in pool:
                g = gain(c)
                # simpler cases first when the gain is equal (self before elem, i64 first)
                if len(g) > len(bg):
                    best, bg = c, g
            if not best:
                return chosen
            chosen.append(best)
            want.difference_update(bg)

    rej_pool = []
    for c in errs:
        m = verdicts[c["id"]]
        a, b = st["cresc"].get(c["id"], {}), st["crescc"].get(c["id"], {})
        if a.get("verdict") != "error" or b.get("verdict") != "error":
            continue
        common = common_rules(m, a, b)
        # genau eine Zeile mit Fehlern in beiden Compilern, dieselbe: die markierte Zeile
        one_line = len(a.get("lines", [])) == 1 and a.get("lines") == b.get("lines")
        if common and one_line:
            c = dict(c)
            c["expect"] = common[0]
            c["errors"] = max(len(a["msgs"]), len(b["msgs"]))
            c["opidx"] = a.get("opidx", 0)
            rej_pool.append(c)
    rejected = pick(rej_pool, gain_rej)
    ok_pool = [c for c in cases if verdicts[c["id"]]["verdict"] == "ok"]
    runtime = pick(ok_pool, gain_run)
    left = sorted(want)
    if dry:
        return rejected, runtime, left
    written = write_rejected(rejected, verdicts) + write_runtime(runtime, verdicts)
    return written, left


# ---------------------------------------------------------------------------------------------
# M63: the axis "geteilter Wert" (shared values, R-4.52, R-4.53, R-4.41). Every kind of T at
# every position, once with the type written out (`shared X`) and once in generic code
# (`shared T` with T = X). A case makes an owned value shared in a static method of the holder
# class, takes a second holder `b` through the position and prints `same(a, b)` and a probe of
# `b` after a change through `a`; the weak cases print whether `lock()` yields a value while a
# holder lives and after the last holder is gone. The expected line follows from one bit per
# kind: whether `shared X` has identity (R-4.53) or is a copy (R-4.52, F-22; `weak T` then holds
# a copy, F-23). `python combos.py --shared` compares every runtime with these lines.
#
# kind: (type X, expression for an owned value, identity under shared, change through a,
#        probe of b, result of the probe, whether `shared X` can be written out)
SV_KINDS = {
    "prim":       ("i64", "5", False, "{a} = 7;", "{b}.toString()", "5", True),
    "string":     ("string", '"s"', False, '{a} = "t";', "{b}", "s", True),
    "enum":       ("Color", "Color::Red", False, "{a} = Color::Green;", "({b} == Color::Red).toString()", "true", True),
    "class":      ("Box", "new Box(5)", True, "{a}.n = 7;", "{b}.n.toString()", "7", True),
    "vector":     ("i64[]", "[5]", True, "", "{b}[0].toString()", "5", False),
    "array":      ("i64[2]", "[5, 6]", True, "", "{b}[0].toString()", "5", False),
    "tuple":      ("(Box, i64)", "(new Box(5), 5)", True, "{a}.1 = 7;", "{b}.1.toString()", "7", True),
    "pair":       ("(i64, i64)", "(5, 5)", False, "{a}.1 = 7;", "{b}.1.toString()", "5", True),
    "sharedpart": ("(shared Box, i64)", "(new Box(5), 5)", False, "{a}.1 = 7; {a}.0.n = 9;", '{b}.1.toString() + "/" + {b}.0.n.toString()', "5/9", True),
    "nulltuple":  ("(Box?, i64)", "(null, 5)", True, "{a}.1 = 7;", "{b}.1.toString()", "7", True),
    "nullpair":   ("(i64?, i64)", "(null, 5)", False, "{a}.1 = 7;", "{b}.1.toString()", "5", True),
    "func":       ("Func<i64, i64>", "own (i64 x) => x + 5", True, "", "{b}(0).toString()", "5", True),
    "data":       ("Shape", "Shape::Circle(5)", True, "", "SvU::radius({b}).toString()", "5", True),
}
# position: how the second holder b arises from the holder object h and the first holder a;
# nullable: the result is `shared X?` and is used after a check
SV_PLACES = {
    "var":      ("{H}::viaVar(a)", False),
    "field":    ("h.f", False),
    "param":    ("{H}::viaParam(a)", False),
    "elem":     ("h.v[0]", False),
    "mapval":   ("h.m.get(1)", True),
    "lambda":   ("h.viaLambda()()", False),
    "nullable": ("h.n", True),
}
SV_FORMS = ("written", "generic")

# A shared value lent as X (R-5.7, R-8.19, R-8.23): form: (parameter, body, what the change
# reaches besides the shared value itself: "elem" h.v[0], "var" the variable p, "" neither).
# Forms with `mut` change the value through the borrow; the case prints a probe of the lent place
# and one of the second holder `h.f`. The others print the probe of the borrow. The change and the
# probe of the result are those of the kind; SV_LEND_CHANGE has the ones that only an X allows.
# While a value with identity is lent, its object is locked (V-1): SV_LOCKS has what the callback then
# does through another holder q. Those cases end with BorrowError, so each is a run of its own.
SV_LENDS = {
    "loop":     ("mut shared {T}[] v", "for (mut {T} x : mut v) {{ g(mut x); }}", "elem"),
    "slice":    ("mut shared {T}[] v", "for (mut {T} x : mut v[0..1]) {{ g(mut x); }}", "elem"),
    "refelem":  ("mut shared {T}[] v", "ref mut {T} r = mut v[0]; g(mut r);", "elem"),
    "iter":     ("mut SvB<shared {T}> v", "for (mut {T} x : mut v) {{ g(mut x); }}", "iter"),
    "argelem":  ("mut shared {T}[] v", "g(mut v[0]);", "elem"),
    "refvar":   ("mut shared {T} v", "ref mut {T} r = mut v; g(mut r);", "var"),
    "argvar":   ("mut shared {T} v", "g(mut v);", "var"),
    "reflocal": ("shared {T} v", "shared {T} w = v; ref mut {T} r = mut w; g(mut r);", ""),
    "arglocal": ("shared {T} v", "shared {T} w = v; g(mut w);", ""),
    "loopread": ("shared {T}[] v", "for ({T} x : v) {{ g(x); }}", None),
    "iterread": ("SvB<shared {T}> v", "for ({T} x : v) {{ g(x); }}", None),
    "refread":  ("shared {T}[] v", "ref {T} r = v[0]; g(r);", None),
    "argread":  ("shared {T}[] v", "g(v[0]);", None),
    "varread":  ("shared {T} v", "ref {T} r = v; g(r);", None),
    "passread": ("shared {T} v", "g(v);", None),
}
# kind: (change through a borrow x, probe of the result); SV_KINDS where the kind is missing
SV_LEND_CHANGE = {
    "prim":       ("{a} = 7;", "7"),
    "string":     ('{a} = "t";', "t"),
    "enum":       ("{a} = Color::Green;", "false"),
    "vector":     ("{a}[0] = 7;", "7"),
    "array":      ("{a}[0] = 7;", "7"),
    "pair":       ("{a}.1 = 7;", "7"),
    "sharedpart": ("{a}.1 = 7; {a}.0.n = 9;", "7/9"),
    "nullpair":   ("{a}.1 = 7;", "7"),
}
# kind: (what a mut borrow of the object forbids through q, what a reading borrow forbids)
SV_LOCKS = {
    "class":     ("print(q.n.toString());", "q.n = 9;"),
    "vector":    ("print(q.length.toString());", "q[0] = 9;"),
    "tuple":     ("print(q.1.toString());", "q.1 = 9;"),
    "nulltuple": ("print(q.1.toString());", "q.1 = 9;"),
    "func":      ("print(q(0).toString());", ""),
    "data":      ("print(SvU::radius(q).toString());", ""),
}

SV_HOLDER = '''class {NAME}{TP} {{
public:
    shared {T} f;
    shared {T}[] v = [];
    shared {T}? n = null;
    Map<i64, shared {T}> m = new Map<i64, shared {T}>();
    SvB<shared {T}> b = new SvB<shared {T}>();

    constructor(shared {T} x) {{
        f = x;
        v.push(x);
        b.add(x);
        n = x;
        m.put(1, x);
    }}

    static {NAME}{TA} make(own {T} x) {{
        return new {NAME}{TA}(x);
    }}

    static shared {T} viaVar(shared {T} x) {{
        shared {T} y = x;
        return y;
    }}

    static shared {T} viaParam(shared {T} x) {{
        return x;
    }}

    Func<shared {T}> viaLambda() {{
        shared {T} y = f;
        return own () => y;
    }}
}}

class {NAME}W{TP} {{
public:
    weak {T} w;

    constructor(shared {T} x) {{
        w = x;
    }}

    bool alive() {{
        return w.lock() != null;
    }}
}}
'''

SV_PRELUDE = '''using cres.collections.Map;

class Box {
public:
    i64 n;

    constructor(i64 n) {
        this.n = n;
    }
}

enum Color {
    Red,
    Green
}

enum Shape {
    Dot,
    Circle(i64 r)
}

class SvB<T> {
    import MutIterable<T, i64>;

private:
    T[] v = [];

public:
    void add(own T x) mut { v.push(x); }
    i64 begin() { return 0; }
    bool done(i64 c) { return c >= v.length; }
    i64 next(i64 c) { return c + 1; }
    ref T at(i64 c) { return v[c]; }
    ref mut T atMut(i64 c) mut { return mut v[c]; }
}

class SvU {
public:
    static i64 radius(Shape s) {
        switch (s) {
            case Circle(r):
                return r;
            default:
                return 0;
        }
    }
}
'''


def sv_cases():
    out = []
    for kind, k in SV_KINDS.items():
        for form in SV_FORMS:
            if form == "written" and not k[6]:
                continue
            for place in SV_PLACES:
                out.append({"id": f"sv/{kind}/{place}/{form}", "kind": kind, "place": place, "form": form})
            # weak: written out only before a type with identity (R-4.41, F-23)
            if form == "generic" or k[2]:
                out.append({"id": f"sv/{kind}/weak/{form}", "kind": kind, "place": "weak", "form": form})
            for lend in SV_LENDS:
                out.append({"id": f"sv/{kind}/{lend}/{form}", "kind": kind, "place": lend, "form": form})
                if kind in SV_LOCKS and SV_LOCKS[kind][SV_LENDS[lend][2] is None]:
                    out.append({"id": f"sl/{kind}/{lend}/{form}", "kind": kind, "place": lend, "form": form})
    return out


def sv_holder(kind, form):
    x = SV_KINDS[kind][0]
    if form == "generic":
        return "SvG", f"SvG<{x}>", f"SvGW<{x}>"
    return f"SvH_{kind}", f"SvH_{kind}", f"SvH_{kind}W"


def sv_expected(c):
    k = SV_KINDS[c["kind"]]
    ident = k[2]
    if c["place"] == "weak":
        return f'{c["id"]} true {"false" if ident else "true"}'
    probe = k[5]
    if c["place"] in SV_LENDS:
        reach = SV_LENDS[c["place"]][2]
        if c["id"].startswith("sl/"):
            return "BorrowError: The shared object is locked for " + ("reading" if reach is None else "writing")
        if reach is None:
            return f'{c["id"]} { {"string": "s", "enum": "true", "sharedpart": "5/5"}.get(c["kind"], "5")}'
        changed = SV_LEND_CHANGE.get(c["kind"], (k[3], k[5]))[1]
        return f'{c["id"]} {changed if ident or reach else probe} {changed if ident else probe}'
    return f'{c["id"]} {"true" if ident else "false"} {probe}'


def sv_name(c):
    return c["id"].replace("/", "_")


def sv_method(c):
    k = SV_KINDS[c["kind"]]
    _, hty, wty = sv_holder(c["kind"], c["form"])
    L = [f"    static void {sv_name(c)}() {{"]
    if c["place"] == "weak":
        L += [f"        {wty}? keep = null;",
              "        bool live = false;",
              "        {",
              f"            var h = {hty}::make({k[1]});",
              "            var a = h.f;",
              f"            {wty} w = new {wty}(a);",
              "            live = w.alive();",
              "            keep = w;",
              "        }",
              "        if (keep != null) {",
              f'            print("{c["id"]} " + live.toString() + " " + keep.alive().toString());',
              "        }",
              "    }"]
        return "\n".join(L)
    if c["place"] in SV_LENDS:
        par, _, reach = SV_LENDS[c["place"]]
        lender = f"SvL<{k[0]}>" if c["form"] == "generic" else f"SvL_{c['kind']}"
        source = "h.b" if "SvB" in par else "h.v" if "[]" in par else "p"
        change = SV_LEND_CHANGE.get(c["kind"], (k[3], k[5]))[0]
        if c["id"].startswith("sl/"):
            lent = "mut " + source if par.startswith("mut ") else source
            does = SV_LOCKS[c["kind"]][reach is None]
            return "\n".join(L + [f"        var h = {hty}::make({k[1]});", "        var p = h.f;", "        var q = h.f;",
                                  f"        {lender}::{c['place']}({lent}, ({'' if reach is None else 'mut '}{k[0]} x) => {{ print(\"in\"); {does} }});",
                                  '        print("end");', "    }"])
        L += [f"        var h = {hty}::make({k[1]});", "        var p = h.f;", '        string s = "";']
        if reach is None:
            L += [f"        {lender}::{c['place']}({source}, ({k[0]} x) => {{ s = {k[4].replace('{b}', 'x')}; }});",
                  f'        print("{c["id"]} " + s);']
        else:
            lent = "mut " + source if par.startswith("mut ") else source
            back = {"h.v": "h.v[0]", "h.b": "h.b.at(0)"}.get(source, "p")
            L += [f"        {lender}::{c['place']}({lent}, (mut {k[0]} x) => {{ {change.replace('{a}', 'x')} }});",
                  f"        s = {k[4].replace('{b}', back)};",
                  f'        print("{c["id"]} " + s + " " + {k[4].replace("{b}", "h.f")});']
        return "\n".join(L + ["    }"])
    expr, nullable = SV_PLACES[c["place"]]
    expr = expr.replace("{H}", hty)
    L += [f"        var h = {hty}::make({k[1]});",
          "        var a = h.f;",
          f"        var b = {expr};"]
    ind = "        "
    if nullable:
        L.append("        if (b != null) {")
        ind += "    "
    L.append(f"{ind}string s = same(a, b).toString();")
    if k[3]:
        L.append(ind + k[3].replace("{a}", "a"))
    L.append(f'{ind}print("{c["id"]} " + s + " " + {k[4].replace("{b}", "b")});')
    if nullable:
        L.append("        }")
    L.append("    }")
    return "\n".join(L)


def sv_lender(name, tp, x):
    L = [f"class {name}{tp} {{", "public:"]
    for lend, (par, body, reach) in SV_LENDS.items():
        L.append(f"    static void {lend}({par.format(T=x)}, Func<{'' if reach is None else 'mut '}{x}, void> g) {{ {body.format(T=x)} }}")
    return "\n".join(L + ["}", ""])


def sv_program(cases):
    parts = [SV_PRELUDE, SV_HOLDER.format(NAME="SvG", TP="<T>", TA="<T>", T="T"), sv_lender("SvL", "<T>", "T")]
    for kind in sorted({c["kind"] for c in cases if c["form"] == "written"}):
        k = SV_KINDS[kind]
        text = SV_HOLDER.format(NAME=f"SvH_{kind}", TP="", TA="", T=k[0])
        if not k[2]:
            # weak before a written-out copyable type is an error (F-23)
            text = text[:text.index(f"class SvH_{kind}W")]
        parts.append(text)
        parts.append(sv_lender(f"SvL_{kind}", "", k[0]))
    parts.append("class SvCases {\npublic:\n" + "\n\n".join(sv_method(c) for c in cases) + "\n}\n")
    if cases[0]["id"].startswith("sl/"):
        calls = "".join(f'    if (args[0] == "{c["id"]}") {{ SvCases::{sv_name(c)}(); }}\n' for c in cases)
    else:
        calls = "".join(f"    SvCases::{sv_name(c)}();\n" for c in cases)
    parts.append("i32 main(string[] args) {\n" + calls + "    return 0;\n}\n")
    return "\n".join(parts)


def shared_check(tools, impls, all_cases, work, jobs):
    """Runs the shared-value cases in every runtime; returns the deviations."""
    locks = [c for c in all_cases if c["id"].startswith("sl/")]
    cases = [c for c in all_cases if c["id"].startswith("sv/")]
    path = os.path.join(work, "shared_values.cres")
    if cases:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(sv_program(cases))
    expected = [sv_expected(c) for c in cases]
    deviations = []
    for impl in impls if cases else []:
        if tools.unchanged(impl, path):
            continue
        code, out = tools.runtime(impl, path)
        got = {ln.split(" ", 1)[0]: ln.strip() for ln in out.splitlines() if ln.startswith("sv/")}
        if code != 0:
            deviations.append(("sv", impl, f"exit code {code}: {out.strip().splitlines()[-1] if out.strip() else ''}"))
        for c, want in zip(cases, expected):
            if got.get(c["id"]) != want:
                deviations.append((c["id"], impl, f"output: model {want!r}, {impl} {got.get(c['id'])!r}"))
    if not locks:
        return deviations
    path = os.path.join(work, "shared_locks.cres")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(sv_program(locks))

    def one(impl, cmd, c):
        code, out = run(cmd + [c["id"]], timeout=60)
        lines = [x.strip() for x in out.splitlines() if x.strip()]
        if code != 2 or lines[:1] != ["in"] or len(lines) < 2 or not lines[1].startswith(sv_expected(c)):
            return (c["id"], impl, f"model: {sv_expected(c)!r}, {impl}: exit code {code}, {' | '.join(lines)[:200]!r}")
        return None

    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        for impl in impls:
            if tools.unchanged(impl, path):
                continue
            cmd, bad = tools.prepare(impl, path)
            if bad:
                deviations.append(("sl", impl, bad))
                continue
            deviations += [d for d in ex.map(lambda c: one(impl, cmd, c), locks) if d]
    return deviations


# ---------------------------------------------------------------------------------------------
# Loans of a value that is not a place (Chapter 5, 4.2 "What a call borrows"): where the value
# comes from (LN_FORMS) x its type (LN_TYPES) x what uses it (LN_USES) x how a place is changed
# while the use runs (LN_CHANGES) x which place that is. The model asks two questions: can the
# value come from the changed place, and does the use hold a loan on a value of this type? Then
# the program is rejected on that line with the rule of the loan; otherwise it is accepted, and the
# use sees the value from before the change. The last statement of every case changes all places
# of the form again: no loan lasts longer than its use. `python combos.py --loans`.
# An index or a bound behind the value and the value of an assignment (LN_INDEX) ask a third question
# (R-8.4): they run before the place is determined, but the choice at which it begins is fixed
# already. So only a choice is lent; from any other place the use sees the container that stands
# there after the change.
# The use "bind" (`ref T e = …;`) asks first whether the value is a place at all (R-5.17/e and /k): a
# choice is none, and a field below a choice is one only if both sides are shared. Then the binding holds
# the reference and lends nothing (F-16); a side with an own value is held by no reference (F-35).

# type: (T, function that makes a value with the number i, number of a value x, copyable (R-5.26))
LN_TYPES = {
    "obj":   ("LnB", "new LnB({i})", "x.n", False),
    "vec":   ("i64[]", "[{i}, {i}]", "x[0]", False),
    "enum":  ("LnE", "LnE::V(new LnB({i}))", "LnU::num(x)", False),
    "func":  ("Func<i64, i64>", "own (i64 fq) => {i}", "x(0)", False),
    "tuple": ("(LnB, i64)", "(new LnB({i}), {i})", "x.0.n", False),
    "nobj":  ("LnB?", "new LnB({i})", "(x == null ? 0 : x.n)", False),
    "pair":  ("(i64, i64)", "({i}, {i})", "x.0", True),
    "i64":   ("i64", "{i}", "x", True),
    "string": ("string", '{i}', "x.length", True),
    "ni64":  ("i64?", "{i}", "(x ?? 0)", True),
}
# never lent as an argument: primitive types and string, also nullable
LN_PRIM = ("i64", "string", "ni64")

# form: (expression, places of which the value can come, places that are lent whatever the type is)
LN_FORMS = {
    "name":      ("a", ("a",), ()),
    "paren":     ("(a)", ("a",), ()),
    "field":     ("h.f", ("h",), ()),
    "elem":      ("v[0]", ("v",), ()),
    "cond":      ("({y} ? a : b)", ("a", "b"), ()),
    "coalesce":  ("(n ?? b)", ("n", "b"), ()),
    "nested":    ("({y} ? a : {y} ? b : h.f)", ("a", "b", "h"), ()),
    "condco":    ("({y} ? n ?? b : a)", ("n", "b", "a"), ()),
    "safe":      ("(g?.f ?? b)", ("g", "b"), ()),
    "as":        ("((x as {X})?.f ?? b)", ("x", "b"), ()),
    "condelem":  ("({y} ? v[0] : b)", ("v", "b"), ()),
    "temp":      ("({y} ? {new1} : b)", ("b",), ()),
    "result":    ("h.view()", ("h",), ("h",)),
    "condresult": ("({y} ? h.view() : b)", ("h", "b"), ("h",)),
    "onchoice":  ("({y} ? h : k).view()", ("h", "k"), ("h", "k")),
    "choicefield": ("({y} ? h : k).f", ("h", "k"), ()),
    "coalescefield": ("(g ?? h).f", ("g", "h"), ()),
    # one side is an own value, the other a shared one: the choice has the type `shared T` (R-8.9), but
    # its value may be an own object that no reference counts
    "mixown":    ("({y} ? a : s)", ("a", "s"), ()),
    "mixshared": ("({y} ? s : a)", ("s", "a"), ()),
    "mixcoalesce": ("(t ?? a)", ("t", "a"), ()),
    "mixcoown":  ("(n ?? s)", ("n", "s"), ()),
    "mixnested": ("({y} ? {y} ? a : s : h.f)", ("a", "s", "h"), ()),
    "mixtemp":   ("({y} ? {new1} : s)", ("s",), ()),
    "mixfield":  ("({y} ? h : o).f", ("h", "o"), ()),
    "mixsharedfield": ("({y} ? o : h).f", ("o", "h"), ()),
    "mixresult": ("({y} ? h : o).view()", ("h", "o"), ("h", "o")),
    "sharedfield": ("({y} ? o : w).f", ("o", "w"), ()),
}
# the forms that begin at a choice, and those that an index behind them may write to
LN_CHOICES = ("cond", "coalesce", "nested", "condco", "safe", "as", "condelem", "temp", "condresult", "choicefield",
              "coalescefield", "mixown", "mixshared", "mixcoalesce", "mixcoown", "mixnested", "mixtemp", "mixfield",
              "mixsharedfield", "sharedfield")
LN_WRITABLE = ("name", "paren", "field", "elem", "choicefield", "coalescefield", "mixfield", "mixsharedfield",
               "sharedfield")
# the forms that `ref` can bind; in the second list the binding holds the reference `o` or `w`
LN_BINDABLE = ("name", "paren", "field", "elem", "result", "sharedfield")
LN_BOUND_REFERENCE = ("sharedfield",)

# use: (types, line with {S} = the value and {C} = the change, number that r gets, rule of the
# loan, kind of the position of the change: "expr" i64 expression, "lam" a lambda, "stmt")
LN_NOPRIM = tuple(t for t in LN_TYPES if t not in LN_PRIM)
LN_USES = {
    "arg":      (tuple(LN_TYPES), "r = LnU::use_{t}({S}, {C});", 1, "R-5.9", "expr"),
    "arglam":   (tuple(LN_TYPES), "r = LnU::useL_{t}({S}, {C});", 1, "R-5.9", "lam"),
    "lamfirst": (tuple(LN_TYPES), "r = LnU::rev_{t}({C}, {S});", 1, "R-10.7", "lam"),
    "ctor":     (tuple(LN_TYPES), "r = new LnC_{t}({S}, {C}).r;", 1, "R-5.9", "expr"),
    "recv":     (("obj",), "r = {S}.add({C});", 1, "R-5.10", "expr"),
    "recvlam":  (("obj",), "r = {S}.run({C});", 1, "R-5.10", "lam"),
    "builtin":  (("vec",), "r = {S}.contains(LnU::then_i64({C}, 1)) ? 1 : 0;", 1, "R-5.10", "expr"),
    "eq":       (("obj", "tuple", "pair", "i64", "string"), "r = {S} == LnU::then_{t}({C}, 1) ? 1 : 0;", 1, "R-5.10", "expr"),
    "less":     (("obj", "tuple", "pair", "i64", "string"), "r = {S} < LnU::then_{t}({C}, 2) ? 1 : 0;", 1, "R-5.10", "expr"),
    "same":     (("obj",), "r = same({S}, LnU::then_{t}({C}, 1)) ? 0 : 1;", 1, "R-5.9", "expr"),
    "call":     (("func",), "r = {S}({C});", 1, "R-5.10", "expr"),
    "slice":    (("vec",), "r = LnU::slice({S}[0..2], {C});", 1, "R-5.17", "expr"),
    "loop":     (("vec",), "for (i64 e : {S}) {{ r = e; {C} }}", 1, "R-5.17", "stmt"),
    "chain":    (("vec",), "r = {S}.seq().map((i64 e) => {{ {C} return e; }}).sum();", 2, "R-5.17", "stmt"),
    "concat":   (("vec",), "r = zz.seq().concat({S}.seq()).map((i64 e) => {{ {C} return e; }}).sum();", 2, "R-5.17", "stmt"),
    "zip":      (("vec",), "r = zz.seq().zip({S}.seq()).map((i64 u, i64 e) => {{ {C} return e; }}).sum();", 2, "R-5.17", "stmt"),
    "stage":    (("func",), "r = zz.seq().map({S}).map((i64 e) => {{ {C} return e; }}).sum();", 2, "R-5.17", "stmt"),
    "switch":   (("enum",), "switch ({S}) {{ case V(p): {{ {C} r = p.n; }} default: {{ }} }}", 1, "R-8.24", "stmt"),
    "bind":     (tuple(LN_TYPES), "{{ ref {T} e = {S}; {C} r = LnU::use_{t}(e, 0); }}", 1, "R-5.17", "stmt"),
    "index":    (("vec", "string"), "r = LnU::el_{t}({S}[{C} - 1]);", 1, "R-8.4", "expr"),
    "indexset": (("vec",), "{S}[{C} - 1] = 3; r = {S}[0];", 3, "R-8.4", "expr"),
    "indexinc": (("vec",), "{S}[{C} - 1]++; r = {S}[0];", 2, "R-8.4", "expr"),
    "indexmut": (("vec",), "q += LnU::chg_i64(mut {S}[{C} - 1]); r = {S}[0];", 9, "R-8.4", "expr"),
    "indexrepl": (("vec",), "r = replace(mut {S}[{C} - 1], 3);", 1, "R-8.4", "expr"),
    "bound":    (("vec",), "r = LnU::slice({S}[{C} - 1..2], 0);", 1, "R-8.4", "expr"),
    "valset":   (("vec",), "{S}[0] = 2 + {C}; r = {S}[0];", 3, "R-8.4", "expr"),
    "valinc":   (("vec",), "{S}[0] += {C}; r = {S}[0];", 2, "R-8.4", "expr"),
    "valrepl":  (("vec",), "r = replace(mut {S}[0], 2 + {C});", 1, "R-8.4", "expr"),
}
# an index, a bound or the assigned value: the number that r gets when the use sees a container of the
# number 9 (`+=` calculates with the number that it has read before)
LN_INDEX = {"index": 9, "indexset": 3, "indexinc": 10, "indexmut": 9, "indexrepl": 9, "bound": 9, "valset": 3, "valinc": 2, "valrepl": 9}
LN_READS = ("index", "bound")
LN_CHANGES = ("mutarg", "assign", "move")
LN_VARS = ("a", "b", "n", "h", "k", "g", "x", "v", "s", "t", "o", "w", "z")
# the variables that hold a shared reference
LN_SHARED = ("s", "t", "o", "w")


def ln_nullable(t):
    return LN_TYPES[t][0].endswith("?")


def ln_new(t, i):
    if t == "string":
        return '"' + "x" * i + '"'
    return LN_TYPES[t][1].replace("{i}", str(i))


def ln_vartype(t, var):
    """Type of a variable of the case; the element type of `v` and the fields have type T."""
    ty = LN_TYPES[t][0]
    if var == "n":
        return ty if ln_nullable(t) else ty + "?"
    return {"h": f"LnH_{t}", "k": f"LnH_{t}", "g": f"LnH_{t}?", "x": "LnA", "v": f"{ty}[]", "s": f"shared {ty}",
            "t": f"shared {ty}" + ("" if ln_nullable(t) else "?"), "o": f"shared LnH_{t}", "w": f"shared LnH_{t}"}.get(var, ty)


def ln_value(t, var, i):
    return {"n": f"LnU::maybe_{t}({i})", "h": f"new LnH_{t}({ln_new(t, i)})", "k": f"new LnH_{t}({ln_new(t, i)})",
            "o": f"new LnH_{t}({ln_new(t, i)})", "w": f"new LnH_{t}({ln_new(t, i)})", "g": f"LnU::maybeH_{t}({i})", "x": f"LnU::base_{t}({i})", "v": f"LnU::vec_{t}({i})"}.get(var, ln_new(t, i))


def ln_excluded(c):
    t, var, ch, use = c["type"], c["target"], c["change"], c["use"]
    types, _, _, _, pos = LN_USES[use]
    if t not in types:
        return "die Verwendung gibt es für diesen Typ nicht"
    if t == "vec" and re.search(r"\b[st]\b", LN_FORMS[c["form"]][0].replace("{t}", "")):
        return "`shared i64[]` ist ein Vektor geteilter Zahlen, kein geteilter Vektor"
    if var in LN_SHARED and ch != "assign":
        return "ein Verweis wird kopiert statt verschoben, und hinter ihm entscheidet die Sperre (--locks)"
    ty = ln_vartype(t, var)
    if ch == "mutarg" and ty.endswith("?"):
        return "`mut` vor einem nullbaren Typ ist eine eigene Frage (R-8.19)"
    if use == "bind" and c["form"] not in LN_BINDABLE and (ch, var) != ("assign", "z"):
        return "die Bindung ist schon ohne die Änderung ein Fehler"
    if ch == "move" and (pos == "lam" or use in ("chain", "concat", "zip", "stage")):
        return "ein gewöhnliches Lambda verschiebt nichts (R-10.7)"
    if ch == "move" and (LN_TYPES[t][3] and var in ("a", "b", "n", "z")):
        return "ein kopierbarer Wert wird nicht verschoben (R-5.26)"
    if use in LN_INDEX and use not in LN_READS and c["form"] not in LN_WRITABLE:
        return "ein Element direkt unter einer Auswahl oder einem Ergebnis ist kein Ziel (R-8.19)"
    if use in LN_INDEX and t == "vec" and ch == "mutarg" and var in ("a", "v") and c["form"] not in LN_CHOICES:
        return "die Änderung leert den Behälter, aus dem danach gelesen wird (IndexError)"
    return None


def ln_cases():
    out = []
    for form, (_, roots, _) in LN_FORMS.items():
        for t in LN_TYPES:
            for use in LN_USES:
                for change in LN_CHANGES:
                    for target in LN_VARS:
                        # every place of the form and one that has nothing to do with it
                        if target != "z" and target not in roots:
                            continue
                        c = {"form": form, "type": t, "use": use, "change": change, "target": target}
                        c["id"] = f"ln/{form}/{t}/{use}/{change}/{target}"
                        if not ln_excluded(c):
                            out.append(c)
    return out


def ln_expected(c):
    """(accepted?, rules one of which has to be named, output)"""
    _, roots, always = LN_FORMS[c["form"]]
    t, use = c["type"], c["use"]
    number, rule = LN_USES[use][2], LN_USES[use][3]
    if use == "bind" and c["form"] not in LN_BINDABLE:
        return False, [rule], ""
    if use in ("arg", "arglam", "ctor"):
        lent = t not in LN_PRIM
    elif use in ("eq", "less"):
        lent = not LN_TYPES[t][3]
    elif use == "bind":
        lent = c["form"] not in LN_BOUND_REFERENCE
    elif use in LN_INDEX:
        # a string is a value and stays the old one; only a choice is fixed before the change
        lent = t != "string" and c["form"] in LN_CHOICES
        if c["target"] in roots and c["form"] not in LN_CHOICES and t != "string":
            if c["change"] == "move":
                rule, lent = "R-5.3", True
            else:
                number = LN_INDEX[use]
    else:
        lent = True
    rules = []
    if c["target"] in roots and lent:
        rules.append(rule)
    if c["target"] in always:
        rules.append("R-5.24")
    return (not rules, rules, f'{c["id"]} {number}')


def ln_name(c):
    return "ln_" + c["id"][3:].replace("/", "_")


def ln_change(c):
    """Text of the change at the position {C} of the use."""
    t, var, ch = c["type"], c["target"], c["change"]
    pos = LN_USES[c["use"]][4]
    fn = "A" if var == "x" else {"h": f"H_{t}", "k": f"H_{t}", "g": f"NH_{t}", "v": f"V_{t}", "n": f"N_{t}"}.get(var, t)
    if ch == "mutarg":
        e = f"LnU::chg{fn}(mut {var})" if fn[0] in "AHNV" and fn != t else f"LnU::chg_{t}(mut {var})"
    elif ch == "move":
        e = f"LnU::eat{fn}({var})" if fn[0] in "AHNV" and fn != t else f"LnU::eat_{t}({var})"
    else:
        s = f"{var} = {ln_value(t, var, 9)};"
        if pos == "stmt":
            return s
        lam = f"() => {{ {s} return 1; }}"
        return lam if pos == "lam" else f"({lam})()"
    if pos == "stmt":
        return f"q += {e};" + (" break;" if ch == "move" and c["use"] == "loop" else "")
    return f"() => {e}" if pos == "lam" else e


def ln_line(line, t, src, change):
    """The line of a use for a value `src` of the type t; `change` stands at {C}."""
    line = line.replace("{t}", t).replace("{T}", LN_TYPES[t][0]).replace("{S}", src).replace("{C}", change)
    return line.replace("{{", "{").replace("}}", "}")


def ln_render(c):
    """Lines of the case: list of (text, is the line of the operation)."""
    t = c["type"]
    form, roots, _ = LN_FORMS[c["form"]]
    src = form.replace("{y}", "LnU::yes()").replace("{X}", f"LnX_{t}").replace("{new1}", f"LnU::make_{t}(1)")
    L = [(f"class {ln_name(c)} {{", False), ("public:", False), ("    static void run() {", False)]
    ind = "        "
    # the place from which the value comes at run time (yes() is true); in the form "temp" none
    start = None if c["form"] in ("temp", "mixtemp") else re.findall(r"\b([abnhkgxvstow])\b", src)[0]
    names = [v for v in LN_VARS if v in roots or v == c["target"] or f" {v}" in src and v == "b"]
    if "b" in re.findall(r"\bb\b", src) and "b" not in names:
        names.append("b")
    for var in names:
        number = 1 if var == start else 5
        L.append((f"{ind}{ln_vartype(t, var)} {var} = {ln_value(t, var, number)};", False))
    L.append((f"{ind}i64[] zz = [0, 0];" if c["use"] in ("concat", "zip", "stage") else f"{ind}i64 q = 0;", False))
    if c["use"] in ("concat", "zip", "stage"):
        L.append((f"{ind}i64 q = 0;", False))
    L.append((f"{ind}i64 r = 0;", False))
    line = ln_line(LN_USES[c["use"]][1], t, src, ln_change(c))
    L.append((ind + line, True))
    # an own object behind a mixed choice still belongs to its holder
    for var in ("a", "h") if c["form"].startswith("mix") and (c["use"] not in LN_INDEX or c["use"] in LN_READS) else ():
        if var in names and var != c["target"]:
            L.append((f"{ind}r = LnU::use_{t}({'h.f' if var == 'h' else var}, 0) == {1 if var == start else 5} ? r : 0 - r;", False))
    for var in names:
        L.append((f"{ind}{var} = {ln_value(t, var, 7)};", False))
    L.append((f'{ind}print("{c["id"]} " + (r + q * 0).toString());', False))
    L += [("    }", False), ("}", False)]
    return L


def ln_prelude():
    P = ['''class LnB {
public:
    import Equatable<LnB>;
    import Comparable<LnB>;
    i64 n;

    constructor(i64 n) {
        this.n = n;
    }

    bool equals(LnB o) {
        return n == o.n;
    }

    i32 compareTo(LnB o) {
        return n < o.n ? -1 : (n == o.n ? 0 : 1);
    }

    i64 add(i64 q) {
        return n;
    }

    i64 run(Func<i64> f) {
        i64 q = f();
        return n;
    }
}

enum LnE {
    V(LnB b),
    N
}

class LnA {
public:
    i64 u = 0;
    constructor() { }
}
''']
    U = ["class LnU {", "public:",
         "    static bool yes() { return true; }",
         "    static i64 num(LnE e) { switch (e) { case V(p): { return p.n; } default: { return 0; } } }",
         "    static i64 slice(Slice<i64> s, i64 q) { return s[0]; }",
         "    static i64 chgA(mut LnA x) { x.u = 9; return 1; }",
         "    static i64 eatA(own LnA x) { return 1; }"]
    for t, (ty, _, num, _) in LN_TYPES.items():
        n9 = ln_new(t, 9)
        nt = ty if ln_nullable(t) else ty + "?"
        P.append(f'''class LnH_{t} {{
public:
    {ty} f;
    constructor(own {ty} f) {{ this.f = f; }}
    ref {ty} view() {{ return f; }}
}}

class LnX_{t} : LnA {{
public:
    {ty} f;
    constructor(own {ty} f) : base() {{ this.f = f; }}
}}

class LnC_{t} {{
public:
    i64 r;
    constructor({ty} x, i64 q) {{ r = {num}; }}
}}
''')
        U += [f"    static i64 use_{t}({ty} x, i64 q) {{ return {num}; }}",
              f"    static i64 useL_{t}({ty} x, Func<i64> f) {{ i64 q = f(); return {num}; }}",
              f"    static i64 rev_{t}(Func<i64> f, {ty} x) {{ i64 q = f(); return {num}; }}",
              f"    static {ty} then_{t}(i64 q, i64 i) {{ return LnU::make_{t}(i); }}",
              f"    static {nt} maybe_{t}(i64 i) {{ return LnU::make_{t}(i); }}",
              f"    static LnH_{t}? maybeH_{t}(i64 i) {{ return new LnH_{t}(LnU::make_{t}(i)); }}",
              f"    static LnA base_{t}(i64 i) {{ return new LnX_{t}(LnU::make_{t}(i)); }}",
              f"    static {ty}[] vec_{t}(i64 i) {{ {ty}[] v = []; v.push(LnU::make_{t}(i)); return v; }}",
              f"    static i64 chgH_{t}(mut LnH_{t} h) {{ h.f = {n9}; return 1; }}",
              f"    static i64 chgV_{t}(mut {ty}[] v) {{ v.clear(); return 1; }}",
              f"    static i64 eatH_{t}(own LnH_{t} h) {{ return 1; }}",
              f"    static i64 eatNH_{t}(own LnH_{t}? h) {{ return 1; }}",
              f"    static i64 eatV_{t}(own {ty}[] v) {{ return 1; }}",
              f"    static i64 eatN_{t}(own {nt} x) {{ return 1; }}",
              f"    static i64 eat_{t}(own {ty} x) {{ return 1; }}"]
        if t in LN_USES["index"][0]:
            el = {"vec": "i64 e) { return e;", "string": "char e) { return e == 'x' ? 1 : 0;"}[t]
            U.append(f"    static i64 el_{t}({el} }}")
        make = {"obj": "return new LnB(i);", "vec": "return [i, i];", "enum": "return LnE::V(new LnB(i));",
                "func": "return own (i64 fq) => i;", "tuple": "return (new LnB(i), i);", "nobj": "return new LnB(i);",
                "pair": "return (i, i);", "i64": "return i;", "ni64": "return i;",
                "string": 'string s = ""; for (i64 k = 0; k < i; k++) { s += "x"; } return s;'}[t]
        U.append(f"    static {ty} make_{t}(i64 i) {{ {make} }}")
        if not ln_nullable(t):
            chg = {"obj": "x.n = 9;", "vec": "x.clear();", "tuple": "x.1 = 9; x.0.n = 9;", "pair": "x.0 = 9;", "i64": "x = 9;",
                   "string": 'x = "xxxxxxxxx";'}.get(t, "")
            U.append(f"    static i64 chg_{t}(mut {ty} x) {{ {chg} return 1; }}")
    U.append("}")
    return "\n".join(P) + "\n" + "\n".join(U) + "\n"


def ln_program(cases, with_main=True, table=None):
    prelude, render, name = (table or LN_TABLE)[2:]
    lines = prelude().split("\n")
    info = {}
    for c in cases:
        lines.append("")
        first = len(lines) + 1
        ops = set()
        for text, is_op in render(c):
            lines.append(text)
            if is_op:
                ops.add(len(lines))
        info[c["id"]] = {"lines": (first, len(lines)), "op": ops}
    lines += ["", "i32 main(string[] args) {"]
    if with_main:
        lines += [f"    {name(c)}::run();" for c in cases]
    lines += ["    return 0;", "}"]
    return "\n".join(lines) + "\n", info


# table: (name, expected result of a case, prelude, lines of a case, class of a case)
LN_TABLE = ("loans", ln_expected, ln_prelude, ln_render, ln_name)


def loans_check(tools, impls, cases, work, jobs, table=LN_TABLE):
    """Static and runtime check of the loan cases (or of the cases of another table with the same
    form); returns the deviations."""
    os.makedirs(work, exist_ok=True)
    deviations = []
    title, expected = table[:2]
    want = {c["id"]: expected(c) for c in cases}
    cases = tools.order(cases)

    def unless_found(check, *args):
        return [] if tools.found.is_set() else tools.note(check(*args))

    def static(impl, k, part):
        text, info = ln_program(part, False, table)
        path = os.path.join(work, f"{title}_{k:03d}.cres")
        if impl == static_impls[0]:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        else:
            path = os.path.join(work, f"{title}_{impl}_{k:03d}.cres")
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        errs, code, out = tools.static(impl, path)
        bad = []
        outside = [e for e in errs if not any(i["lines"][0] <= e[0] <= i["lines"][1] for i in info.values())]
        if (code != 0 and not errs) or outside:
            return [(title, impl, f"file {k}: " + (str(outside[0]) if outside else out.strip()[-300:]))]
        for c in part:
            ok, rules, _ = want[c["id"]]
            got = classify(info[c["id"]], errs)
            if ok and got["verdict"] != "ok":
                bad.append((c["id"], impl, f"model accepts, {impl} {got['verdict']} {got['rules']} {got['msg']}"))
            elif not ok and got["verdict"] != "error":
                bad.append((c["id"], impl, f"model rejects with {rules}, {impl} {got}"))
            elif not ok and not set(rules) & set(got["rules"]):
                bad.append((c["id"], impl, f"model rejects with {rules}, {impl} names {got['rules']}: {got['msg']}"))
        return bad

    def dynamic(impl, k, part):
        text, _ = ln_program(part, True, table)
        path = os.path.join(work, f"{title}_run_{impl}_{k:03d}.cres")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        if tools.unchanged(impl, path):
            return []
        code, out = tools.runtime(impl, path)
        got = {ln.split(" ", 1)[0]: ln.strip() for ln in out.splitlines() if ln.startswith(part[0]["id"][:3])}
        bad = []
        if code != 0:
            tail = out.strip().splitlines()
            bad.append((title, impl, f"run {k}: exit code {code}: {tail[-1][:300] if tail else ''}"))
        for c in part:
            line = want[c["id"]][2]
            if got.get(c["id"]) != line:
                bad.append((c["id"], impl, f"output: model {line!r}, {impl} {got.get(c['id'])!r}"))
        return bad

    static_impls = [i for i in impls if i in ("cresc", "crescc")]
    runtimes = [i for i in impls if i != "crescc"]
    accepted = [c for c in cases if want[c["id"]][0]]
    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        futs = [ex.submit(unless_found, static, i, k, p) for i in static_impls for k, p in enumerate(chunks(cases, 250))]
        futs += [ex.submit(unless_found, dynamic, i, k, p) for i in runtimes for k, p in enumerate(chunks(accepted, tools.part(i, 150)))]
        for fu in futs:
            deviations += fu.result()
    return deviations, len(accepted)


# ---------------------------------------------------------------------------------------------
# Returned borrows (Chapter 5, "Where a returned borrow comes from", R-5.23): where the borrow
# begins (RT_ORIGINS) x the way from there to `return` (RT_WAYS) x its type (RT_TYPES) x the result
# (`ref T` or `ref mut T`). The model asks: does every place the borrow can come from belong to
# `this`, without a `shared` reference on the way? Is it a borrow at all and not a copy or a value
# of the method's own? And for `return mut`: is it a writable place, and does it have the type of the
# result (R-5.23: a copyable value can be replaced through the result, so `ref mut T?` needs a place
# of type `T?`)? The accepted cases run: the caller reads through the result after memory has been
# reused, or writes through it and then reads the place itself. `python combos.py --returns`.

# type: statement that writes the number 9 through `x`, None: no `return mut` for this type
RT_TYPES = {
    "obj": "x.n = 9;", "vec": "x[0] = 9;", "tuple": "x.0.n = 9;", "pair": "x.0 = 9;", "i64": "x = 9;",
    "string": 'x = "xxxxxxxxx";', "ni64": "x = 9;", "enum": None, "nobj": None, "func": None,
}

# origin: (expression, expression for `ref mut` or None, does it belong to `this`?, number of its
# first value, the same place seen from the caller, further rules that may be named)
RT_ORIGINS = {
    "this":    ("this", "this", True, 1, "c", ()),
    "own":     ("this.o", "this.o", True, 3, "c.o", ()),
    "vec":     ("this.os[0]", "this.os[0]", True, 3, "c.os[0]", ()),
    "view":    ("this.view()", "this.viewMut()", True, 3, "c.o", ()),
    "choice":  ("(i == 7 ? this.o : this.os[0])", None, True, 3, "", ()),
    "shared":  ("this.s", "this.s", False, 0, "", ()),
    "sharedelem": ("this.ss[0]", "this.ss[0]", False, 0, "", ()),
    "sharedresult": ("this.lend()", "this.lend()", False, 0, "", ("R-5.17",)),
    "param":   ("p", "p", False, 0, "", ()),
    "paramview": ("p.view()", "p.viewMut()", False, 0, "", ()),
    "choiceparam": ("(i == 7 ? this.o : p)", None, False, 0, "", ()),
    "local":   ("z", "z", False, 0, "", ()),
    "temp":    ("new RtH_{t}(5)", "new RtH_{t}(5)", False, 0, "", ("R-5.17", "R-5.24")),
}

# way: (body for `ref T`, body for `ref mut T`, is the result `T?`, what is returned: "borrow",
# "readonly" (a borrow, but nothing for `return mut`) or "value", place below the origin, the
# number that is added to the first value). None: this way does not exist for this result.
# {O} is the origin, {T} the type, {N} the nullable type. A loop ends with `return null;`; for
# `ref mut` and a copyable type it ends with a place of `this`, the result is `T`, and the ways
# `null…` keep the `T?` (rt_replaceable).
RT_LOOP = "i64 k = 0; for ({D} : {S}) { if (k == i) { return {R}; } k++; } return null;"


def rt_loop(d, s, r="x"):
    return RT_LOOP.replace("{D}", d).replace("{S}", s).replace("{R}", r)


RT_WAYS = {
    "elem":     ("return {O}.v[i];", "return mut {O}.v[i];", False, "borrow", ".v[1]", 1),
    "nullelem": ("return {O}.v[i];", "return mut {O}.v[i];", True, "borrow", ".v[1]", 1),
    "field":    ("return {O}.a;", "return mut {O}.a;", False, "borrow", ".a", 0),
    "part":     ("return {O}.ps[i].1;", "return mut {O}.ps[i].1;", False, "borrow", ".ps[1].1", 1),
    "call":     ("return {O}.at(i);", "return mut {O}.atMut(i);", False, "borrow", ".v[1]", 1),
    "undercall": ("return {O}.all()[i];", "return mut {O}.allMut()[i];", False, "borrow", ".v[1]", 1),
    "mapat":    (None, "return mut {O}.m.at(i);", False, "borrow", ".m.at(1)", 1),
    "mapget":   ("return {O}.m.get(i);", "return mut {O}.m.get(i);", True, "readonly", "", 1),
    "first":    ("return {O}.v.first();", "return mut {O}.v.first();", True, "readonly", "", 0),
    "refvar":   ("ref {T} x = {O}.v[i]; return x;", "ref mut {T} x = mut {O}.v[i]; return mut x;", False, "borrow", ".v[1]", 1),
    "refcall":  ("ref {T} x = {O}.at(i); return x;", "ref mut {T} x = mut {O}.atMut(i); return mut x;", False, "borrow", ".v[1]", 1),
    "refread":  ("ref mut {T} x = mut {O}.v[i]; return x;", "ref {T} x = {O}.v[i]; return mut x;", False, "readonly", "", 1),
    "loop":     (rt_loop("{T} x", "{O}.v"), rt_loop("mut {T} x", "mut {O}.v", "mut x"), True, "borrow", ".v[1]", 1),
    "nullloop": (rt_loop("{T} x", "{O}.v"), rt_loop("mut {T} x", "mut {O}.v", "mut x"), True, "borrow", ".v[1]", 1),
    "loopcall": (rt_loop("{T} x", "{O}.all()"), rt_loop("mut {T} x", "mut {O}.allMut()", "mut x"), True, "borrow", ".v[1]", 1),
    "looprange": (rt_loop("{T} x", "{O}.v[0..2]"), rt_loop("mut {T} x", "mut {O}.v[0..2]", "mut x"), True, "borrow", ".v[1]", 1),
    "loopread": (rt_loop("mut {T} x", "mut {O}.v"), rt_loop("{T} x", "{O}.v", "mut x"), True, "readonly", "", 1),
    "looppart": (rt_loop("(i64, {T}) x", "{O}.ps", "x.1"), rt_loop("mut (i64, {T}) x", "mut {O}.ps", "mut x.1"), True, "borrow", ".ps[1].1", 1),
    "parts":    (rt_loop("(i64 j, {T} x)", "{O}.ps"), rt_loop("(i64 j, mut {T} x)", "mut {O}.ps", "mut x"), True, "borrow", ".ps[1].1", 1),
    "mapparts": (rt_loop("(i64 j, {T} x)", "{O}.m"), rt_loop("(i64 j, {T} x)", "{O}.m", "mut x"), True, "readonly", "", 1),
    "case":     ("switch ({O}.e) { case V(x): { return x; } default: { return null; } }",
                 "switch ({O}.e) { case V(x): { return mut x; } default: { return null; } }", True, "readonly", "", 0),
    "slice":    ("Slice<{T}> x = {O}.v[0..2]; return x[i];", "Slice<{T}> x = {O}.v[0..2]; return mut x[i];", False, "readonly", "", 1),
    "chain":    (rt_loop("{T} x", "{O}.v.seq().filter(({T} y) => true)"), rt_loop("{T} x", "{O}.v.seq().filter(({T} y) => true)", "mut x"), True, "readonly", "", 1),
    "sorted":   (rt_loop("{T} x", "{O}.v.seq().sortedBy(({T} y) => 0 - LnU::read_{t}(y))"), None, True, "readonly", "", 0),
    "mapped":   (rt_loop("{T} x", "{O}.v.seq().map(({T} y) => LnU::make_{t}(LnU::read_{t}(y)))"), None, True, "value", "", 0),
    "copied":   ("{T} x = {O}.v[i]; return x;", "{T} x = {O}.v[i]; return mut x;", False, "value", "", 0),
    "constcopied": ("const {T} x = {O}.v[i]; return x;", "const {T} x = {O}.v[i]; return mut x;", False, "value", "", 0),
    "constofref": ("ref {T} y = {O}.v[i]; const {T} x = y; return x;", "ref mut {T} y = mut {O}.v[i]; const {T} x = y; return mut x;", False, "value", "", 0),
    "cond":     ("return i == 7 ? this.a : {O}.v[i];", "return mut (i == 7 ? this.a : {O}.v[i]);", False, "readonly", "", 1),
    "condleft": ("return i == 1 ? {O}.v[i] : this.a;", None, False, "readonly", "", 1),
    "coalesce": ("return this.q ?? {O}.v[i];", "return mut (this.q ?? {O}.v[i]);", False, "readonly", "", 1),
}


def rt_replaceable(c):
    """Can the caller replace the value through the result, and is its type `T` without `?`?"""
    return c["mode"] == "mut" and LN_TYPES[c["type"]][3] and not ln_nullable(c["type"])


def rt_excluded(c):
    t, way, mut = c["type"], c["way"], c["mode"] == "mut"
    body = RT_WAYS[way][1 if mut else 0]
    if body is None or (mut and (RT_TYPES[t] is None or RT_ORIGINS[c["origin"]][1] is None)):
        return "diese Form gibt es nicht"
    if way in ("copied", "constcopied", "constofref") and not LN_TYPES[t][3]:
        return "ein nicht kopierbarer Wert wird dabei verschoben (R-5.3)"
    if way == "coalesce" and ln_nullable(t):
        return "die rechte Seite von ?? ist dann selbst nullbar"
    if way == "case" and ln_nullable(t):
        return "der Typ T? einer Variante ist eine eigene Frage"
    return None


def rt_cases():
    out = []
    for origin in RT_ORIGINS:
        for way in RT_WAYS:
            for t in RT_TYPES:
                for mode in ("ref", "mut"):
                    c = {"origin": origin, "way": way, "type": t, "mode": mode}
                    c["id"] = f"rt/{origin}/{way}/{t}/{mode}"
                    if not rt_excluded(c):
                        out.append(c)
    return out


def rt_expected(c):
    """(accepted?, rules one of which has to be named, output)"""
    _, _, mine, first, _, more = RT_ORIGINS[c["origin"]]
    _, _, _, kind, _, add = RT_WAYS[c["way"]]
    # a collecting stage keeps a primitive value or a string as a copy (R-13.118)
    if c["way"] == "sorted" and c["type"] in ("i64", "string"):
        kind = "value"
    # `ref` binds no place below a choice (R-5.17/e)
    if c["origin"].startswith("choice") and c["way"] in ("refvar", "refcall", "refread"):
        return False, ["R-5.17"], ""
    ok = mine and (kind == "borrow" or (kind == "readonly" and c["mode"] == "ref"))
    if ok and c["way"].startswith("null") and rt_replaceable(c):
        return False, ["R-8.19"], ""
    return ok, [] if ok else ["R-5.23", *more], f'{c["id"]} {9 if c["mode"] == "mut" else first + add}'


def rt_name(c):
    return "rt_" + c["id"][3:].replace("/", "_")


def rt_render(c):
    """Lines of the case: list of (text, is the line of the operation)."""
    t, way, mut = c["type"], c["way"], c["mode"] == "mut"
    ty = LN_TYPES[t][0]
    nt = ty if ln_nullable(t) else ty + "?"
    ro, wr, nullable, kind, place, _ = RT_WAYS[way]
    if nullable and kind == "borrow" and rt_replaceable(c) and not way.startswith("null"):
        wr, nullable = wr.replace("return null;", "return mut this.a;"), False
    origin = RT_ORIGINS[c["origin"]][1 if mut else 0]
    # a body that binds with `mut` needs a method with `mut`, also for the result `ref T`
    body = (wr if mut else ro)
    changes = mut or "mut " in body
    if changes and not mut:
        origin = RT_ORIGINS[c["origin"]][1] or origin
    body = body.replace("{O}", origin).replace("{T}", ty).replace("{t}", t)
    if c["origin"] == "local":
        body = f"RtH_{t} z = new RtH_{t}(5); " + body
    m, me = "mut " if mut else "", " mut" if changes else ""
    p = "mut " if changes else ""
    res = nt if nullable else ty
    L = [(f"class {rt_name(c)} : RtB_{t} {{", False), ("public:", False),
         (f"    ref {m}{res} f(i64 i, {p}RtB_{t} p){me} {{ {body} }}", True),
         ("    static void run() {", False)]
    if not rt_expected(c)[0]:
        return L + [("    }", False), ("}", False)]
    L += [(f"        {rt_name(c)} c = new {rt_name(c)}();", False), (f"        RtB_{t} p = new RtB_{t}();", False)]
    if mut:
        write = f"if (x != null) {{ LnU::set_{t}(mut x); }}" if nullable else f"LnU::set_{t}(mut x);"
        L += [("        {", False), (f"            ref mut {res} x = mut c.f(1, mut p);", False), ("            LnU::churn();", False),
              (f"            {write}", False), ("        }", False),
              (f'        print("{c["id"]} " + LnU::read_{t}({RT_ORIGINS[c["origin"]][4]}{place}).toString());', False)]
    else:
        L += [(f"        ref {res} x = c.f(1, {p}p);", False), ("        LnU::churn();", False),
              (f'        print("{c["id"]} " + LnU::read_{t}(x).toString());', False)]
    return L + [("    }", False), ("}", False)]


def rt_prelude():
    U = ["    // memory that was freed too early gets other values",
         "    static void churn() {", "        LnB[] b = [];", "        string[] s = [];",
         "        for (i64 i = 0; i < 20; i++) {", "            b.push(new LnB(700 + i));",
         '            s.push("waste" + i.toString());', "        }", "    }"]
    P = []
    for t, write in RT_TYPES.items():
        ty, _, num, _ = LN_TYPES[t]
        nt = ty if ln_nullable(t) else ty + "?"
        U.append(f"    static i64 read_{t}({nt} x) {{ return {num if ln_nullable(t) else f'x == null ? -1 : {num}'}; }}")
        if write:
            U.append(f"    static void set_{t}(mut {ty} x) {{ {write} }}")
        P.append(f"""enum RtE_{t} {{
    V({ty} x),
    N
}}

class RtH_{t} {{
public:
    {ty} a;
    {nt} q = null;
    {ty}[] v = [];
    (i64, {ty})[] ps = [];
    Map<i64, {ty}> m = new Map<i64, {ty}>();
    RtE_{t} e;

    constructor(i64 n) {{
        a = LnU::make_{t}(n);
        e = RtE_{t}::V(LnU::make_{t}(n));
        for (i64 k = 0; k < 2; k++) {{
            v.push(LnU::make_{t}(n + k));
            ps.push((k, LnU::make_{t}(n + k)));
            m.put(k, LnU::make_{t}(n + k));
        }}
    }}

    ref {ty} at(i64 i) {{ return v[i]; }}
    ref mut {ty} atMut(i64 i) mut {{ return mut v[i]; }}
    ref {ty}[] all() {{ return v; }}
    ref mut {ty}[] allMut() mut {{ return mut v; }}
}}

class RtB_{t} : RtH_{t} {{
public:
    RtH_{t} o = new RtH_{t}(3);
    RtH_{t}[] os = [new RtH_{t}(3)];
    shared RtH_{t} s = new RtH_{t}(5);
    shared RtH_{t}[] ss = [new RtH_{t}(5)];

    constructor() : base(1) {{ }}

    ref RtH_{t} view() {{ return o; }}
    ref mut RtH_{t} viewMut() mut {{ return mut o; }}
    shared RtH_{t} lend() {{ return s; }}
}}
""")
    base = "using cres.collections.Map;\n\n" + ln_prelude().rstrip("\n")
    assert base.endswith("\n}")
    return base[:-1] + "\n".join(U) + "\n}\n\n" + "\n".join(P)


RT_TABLE = ("returns", rt_expected, rt_prelude, rt_render, rt_name)


# ---------------------------------------------------------------------------------------------
# What a type may contain that is only inferred (R-4.40, R-4.45, R-4.51, R-10.4): a value
# (IN_VALUES) x what it stands in (IN_SHELLS) x where that is used (IN_PLACES). No place names a
# type (except `keep`): `var`, the type argument of a generic call, the result of a lambda, an
# element of a chain.
# The checkers first try such an expression without a message; one that got lost on the way let the
# program pass, and the later stages worked with a type that does not exist. The model asks: is it a
# value at all (null needs a type from the context, a call without a result is none)? And if it is a
# borrow (a range, a regular lambda): does it stand alone at a place that may hold it (a range in
# `var`, a regular lambda as an argument that the method only borrows, R-10.16)?
# `python combos.py --inferred`.

# value: (expression, how the number 6 is read from it, rules that reject it as a part of a value)
IN_VALUES = {
    "num":      ("k + 1", "{X}", ()),
    "obj":      ("new InB(k + 1)", "{X}.n", ()),
    "vec":      ("[k + 1]", "{X}[0]", ()),
    "tuple":    ("(k + 1, c)", "{X}.0", ()),
    "own":      ("own (i64 b) => b + k", "({X})(1)", ()),
    "opt":      ("(c ? k + 1 : null)", "({X} ?? 0)", ()),
    "null":     ("null", "", ("R-4.40",)),
    "void":     ("InU::nop(k)", "", ("R-4.45",)),
    "voidsafe": ("InU::opt()?.nop()", "", ("R-4.45",)),
    "slice":    ("v[0..2]", "{X}[0] + {X}[1]", ("R-4.51",)),
    "optslice": ("(c ? InU::W[0..2] : null)", "({X}?.length ?? 0) * 3", ("R-4.51",)),
    "lambda":   ("(i64 b) => b + k", "", ("R-10.4", "R-10.7")),
}

# shell: (expression, how the value is reached, does the value stand alone in it?)
IN_SHELLS = {
    "bare":       ("{V}", "{X}", True),
    "paren":      ("({V})", "{X}", True),
    "cond":       ("(c ? {V} : {V})", "{X}", True),
    "first":      ("({V}, 1)", "{X}.0", False),
    "second":     ("(1, {V})", "{X}.1", False),
    "deep":       ("((1, {V}), 1)", "{X}.0.1", False),
    "condfirst":  ("(c ? {V} : {V}, 1)", "{X}.0", False),
    "vector":     ("[{V}]", "{X}[0]", False),
    "pairs":      ("[({V}, 1)]", "{X}[0].0", False),
    "vecfirst":   ("([{V}], 1)", "{X}.0[0]", False),
    "vecvec":     ("[[{V}]]", "{X}[0][0]", False),
    "result":     ("own (i64 z) => {V}", "({X})(1)", False),
    "blockresult": ("own (i64 z) => { return {V}; }", "({X})(1)", False),
    "resultpair": ("(own (i64 z) => {V}, 1)", "({X}.0)(1)", False),
}

# place: (statements, the result `n` from the value `{X}` = 6 of the place). The statements are the
# operation: an error belongs to them.
IN_PLACES = {
    "var":       (["var x = {E};"], "x", "{R}"),
    "id":        (["var x = InU::id({E});"], "x", "{R}"),
    "hold":      (["i64 y = InU::hold({E});"], "", "y + 5"),
    "keep":      (["var x = InU::keep({E});"], "x", "{R}"),
    "count":     (["i64 y = InU::count([{E}]);"], "", "y + 5"),
    "apply":     (["var x = InU::apply((i64 a) => {E});"], "x", "{R}"),
    "applyblock": (["var x = InU::apply((i64 a) => { return {E}; });"], "x", "{R}"),
    "fn":        (["var g = own (i64 a) => {E};", "var x = g(1);"], "x", "{R}"),
    "fnblock":   (["var g = own (i64 a) => { return {E}; };", "var x = g(1);"], "x", "{R}"),
    "called":    (["var x = ((i64 a) => {E})(1);"], "x", "{R}"),
    "map":       (["var xs = w.seq().map((i64 a) => {E}).toVector();"], "xs[1]", "{R}"),
    "mapblock":  (["var xs = w.seq().map((i64 a) => { return {E}; }).toVector();"], "xs[1]", "{R}"),
    "mapvalue":  (["var g = own (i64 a) => {E};", "var xs = w.seq().map(g).toVector();"], "xs[1]", "{R}"),
    "mapcount":  (["i64 y = w.seq().map((i64 a) => {E}).count();"], "", "y * 2"),
    "mapfirst":  (["var x = w.seq().map((i64 a) => {E}).first();"], "", "x == null ? 0 : 6"),
    "reversed":  (["var xs = w.seq().map((i64 a) => {E}).reversed().toVector();"], "xs[1]", "{R}"),
    "enumerate": (["i64 y = w.seq().map((i64 a) => {E}).enumerate().count();"], "", "y * 2"),
    "zip":       (["i64 y = w.seq().zip(w.seq().map((i64 a) => {E})).count();"], "", "y * 2"),
    "concat":    (["i64 y = w.seq().map((i64 a) => {E}).concat(w.seq().map((i64 a) => {E})).count();"], "", "y"),
    "flatmap":   (["i64 y = w.seq().flatMap((i64 a) => w.seq().map((i64 d) => {E})).count();"], "", "y - 3"),
    "group":     (["var m = w.seq().groupBy((i64 a) => a, (i64 a) => {E});"], "m.at(1)[0]", "{R}"),
    "notnull":   (["i64 y = w.seq().mapNotNull((i64 a) => {E}).count();"], "", "y * 2"),
    "loopmap":   (["for (var x : w.seq().map((i64 a) => {E})) {"], "x", None),
    "loop":      (["for (var x : [{E}, {E}, {E}]) {"], "x", None),
}


def in_excluded(c):
    v, s, p = c["value"], c["shell"], c["place"]
    if p == "notnull" and (v not in ("null", "opt", "optslice") or not IN_SHELLS[s][2]):
        return "mapNotNull verlangt ein nullbares Ergebnis"
    if p == "keep" and (v not in ("own", "lambda") or not IN_SHELLS[s][2]):
        return "der Parameter verlangt einen Funktionswert"
    if v == "slice" and "result" in s and p not in ("var", "id", "count", "fn", "fnblock", "called"):
        return "ein own-Lambda nimmt den Vektor mit, das geht in einer Schleife nur einmal"
    return None


def in_cases():
    out = []
    for v in IN_VALUES:
        for s in IN_SHELLS:
            for p in IN_PLACES:
                c = {"value": v, "shell": s, "place": p, "id": f"in/{v}/{s}/{p}"}
                if not in_excluded(c):
                    out.append(c)
    return out


def in_expected(c):
    """(accepted?, rules one of which has to be named, output)"""
    v, s, p = c["value"], c["shell"], c["place"]
    rules = list(IN_VALUES[v][2])
    alone = IN_SHELLS[s][2]
    line = f'{c["id"]} 6'
    if v == "lambda" and s in ("bare", "paren") and p in ("id", "keep"):
        return False, ["R-10.16"], line     # the parameter keeps the function value
    if v == "lambda" and s in ("bare", "paren") and p == "hold":
        return True, [], line               # R is the type of the lambda, and the parameter only borrows it
    if v.startswith("void") and s in ("result", "resultpair"):
        return True, [], line               # a function value without a result
    if v.startswith("void") and (s == "blockresult" or alone and p in ("fnblock", "mapblock")):
        return False, ["R-8.26"], line      # `return` in a lambda without a result takes no expression (M70)
    if v in ("slice", "optslice") and alone and p == "var":
        return True, [], line               # a local variable may hold a range
    if v == "lambda" and s == "cond" and p in ("id", "hold"):
        return False, ["R-10.4"], line      # each lambda is wrong by itself; the call adds no message (R-7.17)
    if rules and alone and p in ("id", "hold", "apply", "applyblock") and "slice" not in v:
        return False, ["R-4.44"], line      # nothing names the type argument; `[{V}]` is wrong by itself
    return not rules, rules, line


def in_name(c):
    return "in_" + c["id"][3:].replace("/", "_")


def in_render(c):
    """Lines of the case: list of (text, is a line of the operation)."""
    value, read, _ = IN_VALUES[c["value"]]
    shell, reach, _ = IN_SHELLS[c["shell"]]
    statements, holder, result = IN_PLACES[c["place"]]
    e = shell.replace("{V}", value)
    L = [(f"class {in_name(c)} {{", False), ("public:", False), ("    static void run() {", False),
         ("        i64 k = 5;", False), ("        i64[] v = [2, 4, 9];", False), ("        i64[] w = [1, 2, 3];", False),
         ("        bool c = w.length == 3;", False), ("        i64 n = 0;", False)]
    L += [("        " + x.replace("{E}", e), True) for x in statements]
    ok = in_expected(c)[0]
    if c["value"].startswith("void"):
        # a function value without a result: call it
        r = f"InU::ran({holder}{'.0' if c['shell'] == 'resultpair' else ''})"
    else:
        r = read.replace("{X}", reach.replace("{X}", holder))
    if result is None:
        L += [(f"            n += {r};", False)] if ok else []
        L += [("        }", False)]
        result = "n / 3"
    if ok:
        L += [(f'        print("{c["id"]} " + ({result.replace("{R}", r)}).toString());', False)]
    return L + [("    }", False), ("}", False)]


def in_prelude():
    return """class InB {
public:
    i64 n;
    constructor(i64 n) { this.n = n; }
    void nop() { }
}

class InU {
public:
    static const i64[] W = [2, 4, 9];
    static void nop(i64 a) { }
    static InB? opt() { return new InB(1); }
    static own R id<R>(own R a) { return a; }
    static i64 hold<R>(R a) { return 1; }
    static own Func<i64, i64> keep(own Func<i64, i64> f) { return f; }
    static own R apply<R>(Func<i64, R> f) { return f(1); }
    static i64 count<R>(own R[] a) { return a.length; }
    static i64 ran(Func<i64, void> f) { f(1); return 6; }
}
"""


IN_TABLE = ("inferred", in_expected, in_prelude, in_render, in_name)


# ---------------------------------------------------------------------------------------------
# The same uses with a value inside a shared object (Chapter 5, "Locks for paths through `shared`
# references", R-5.17/g, /l and /m): the checkers accept every case, because the change goes through
# another holder `o`. If `o` holds the same object and the use lends a value of this type, the
# runtime stops with BorrowError; otherwise the use sees the value from before the change. After the
# use the object is free again in every case. Every case is a run of its own (BorrowError ends the
# program); one program holds many cases and takes the name as its argument.
# In a choice only the object is locked from which the value comes (F-28): in the case "unchosen",
# `o` holds the object of the other side. An index, a bound and the value of an assignment run before
# the place is determined (R-8.4, uses in LN_INDEX): its object is free meanwhile, and the use sees
# what stands there after the change; only a choice and a result `ref T` are fixed and locked.
# In LK_OWN_USES the change comes from the code that the operation itself calls with the value or
# as the value: a copy constructor, equals, compareTo, a comparison function, a function value.
# In LK_INDEX_USES the value stands in the index of an argument or of a loop source whose own
# object `z` is read as well.
# In the forms mix... one side of a choice is an own value and the other a shared one. Each side holds
# and locks what stands on its own path: `s.f` the object `s`, and a reference `c` or `s.c` the object
# that it refers to. In LK_HELD the change gives the reference `s.c` another object, in LK_TURN the
# reference `m.h` on the path: the use keeps the one that it has. In LK_VALUE it changes the object of
# the reference itself, through another holder. After the use the own value of the other side still
# belongs to its holder. In LK_BODY_USES the called method makes the change, not another argument.
# The cases lw/... below ask the opposite question: what may the index of a place do itself?
# `python combos.py --locks`.
#
# form: (expression, object that `o` holds in the case "same")
LK_FORMS = {
    "field":     "s.f",
    "elem":      "s.v[0]",
    "path":      "w.h.f",
    "pathelem":  "w.hs[0].v[0]",
    "made":      "w.get().f",
    "result":    "s.view()",
    "pathresult": "w.h.view()",
    "cond":      "({y} ? s.f : b)",
    "condroot":  "({y} ? s : s2).f",
    "condpath":  "({y} ? w.h : w2.h).f",
    "coalesce":  "(g?.f ?? b)",
    "nested":    "({y} ? w.hs[0].v[0] : s2.f)",
    "condelse":  "(!{y} ? s2 : s).f",
    "coalroot":  "(g ?? s2).f",
    "coalnull":  "(LnW_{t}::nothing() ?? s).f",
    "mixown":    "({y} ? s.f : c)",
    "mixpath":   "({y} ? w.hs[0].v[0] : c)",
    "mixcoalesce": "(g?.f ?? c)",
    "mixnested": "({y} ? {y} ? s.f : c : b)",
    "mixroot":   "({y} ? s : d).f",
    "mixrootown": "({y} ? d : s).f",
    "mixheld":   "({y} ? s.c : b)",
    "mixvalue":  "({y} ? c : b)",
    "mixvaluepath": "(!{y} ? b : w.h.c)",
    "mixvalueco": "(LnW_{t}::nothing()?.c ?? ({y} ? c : b))",
    "mixfree":   "({y} ? s.f : c)",
    "turned":    "({y} ? m.h.f : b)",
    "mixturned": "({y} ? m.h.f : c)",
}
LK_OBJECTS = ("same", "other", "unchosen")
# the object of the other side
LK_UNCHOSEN = {"condroot": "s2", "condpath": "w2.h", "nested": "s2", "condelse": "s2", "coalroot": "s2",
               "mixrootown": "s", "mixfree": "c"}
# the start is fixed before an index, a bound or the assigned value runs
LK_FIXED = ("result", "pathresult", "cond", "condroot", "condpath", "coalesce", "nested", "condelse", "coalroot", "coalnull",
            "mixown", "mixpath", "mixcoalesce", "mixnested", "mixroot", "mixrootown", "mixheld", "mixvalue",
            "mixvaluepath", "mixvalueco", "mixfree", "turned", "mixturned")
# the change gives the reference on this side another object
LK_HELD = ("mixheld",)
# `m` is a shared LnW, and the change gives its reference `m.h` another object
LK_TURN = ("turned", "mixturned")
# `o` is another reference to the object of a side, and the change goes to that object
LK_VALUE = {"mixvalue": "c", "mixvaluepath": "w.h.c", "mixvalueco": "c", "mixfree": "c"}
# forms with a side that is a reference `shared T`
LK_REFERENCE = ("mixown", "mixpath", "mixcoalesce", "mixnested", "mixturned") + LK_HELD + tuple(LK_VALUE)
# the forms that `ref` can bind: not a choice itself and nothing below one with an own side (F-35)
LK_BINDABLE = ("field", "elem", "path", "pathelem", "made", "result", "pathresult", "condroot", "condpath", "condelse",
               "coalroot", "coalnull")
# the change empties the vector in which the value stands
LK_ELEMENTS = ("elem", "pathelem")

# type: (Cres type, body of make(i), what arms f and v[0]: their code then changes the object `w`)
LK_OWN_TYPES = {
    "hook":  ("LkP", "return new LkP(i);", "f.home = o; v[0].home = o;"),
    "hookf": ("Func<i64, i64>", "return own (i64 p) => i;",
              "f = own (i64 p) => { LnW_hookf::hit(w); return 1; }; v[0] = own (i64 p) => { LnW_hookf::hit(w); return 1; };"),
    "hookc": ("Func<i64, i64, i32>", "return own (i64 p, i64 q) => p < q ? -1 : 1;",
              "f = own (i64 p, i64 q) => { LnW_hookc::hit(w); return p < q ? -1 : 1; }; "
              "v[0] = own (i64 p, i64 q) => { LnW_hookc::hit(w); return p < q ? -1 : 1; };"),
    "hookp": ("Func<i64, bool>", "return own (i64 p) => p < i;",
              "f = own (i64 p) => { LnW_hookp::hit(w); return p < 1; }; v[0] = own (i64 p) => { LnW_hookp::hit(w); return p < 1; };"),
}
# use: (type, line with {S} = the value; r gets 1)
LK_OWN_USES = {
    "copy":        ("hook", "r = copy({S}).n;"),
    "eqleft":      ("hook", "r = {S} == LkU::make_hook(1) ? 1 : 0;"),
    "eqright":     ("hook", "r = LkU::make_hook(1) == {S} ? 1 : 0;"),
    "lessleft":    ("hook", "r = {S} < LkU::make_hook(2) ? 1 : 0;"),
    "lessright":   ("hook", "r = LkU::make_hook(0) < {S} ? 1 : 0;"),
    "contains":    ("hook", "r = pp.contains({S}) ? 1 : 0;"),
    "indexof":     ("hook", "r = 1 + (pp.indexOf({S}) ?? 5);"),
    "lastindexof": ("hook", "r = 1 + (pp.lastIndexOf({S}) ?? 5);"),
    "callself":    ("hookf", "r = {S}(0);"),
    "sortby":      ("hookc", "zs.sortBy({S}); r = zs[0];"),
    "partition":   ("hookp", "r = zs.partitionPoint({S});"),
}
# use: (types, line with {S} and {C} as in LN_USES; z.vs holds the numbers 0 and 1)
LK_INDEX_USES = {
    "argindex":  (("vec",), "r = LnU::use_obj(z.vs[{S}[{C} - 1..2][0]], 0);"),
    "mutindex":  (("vec",), "r = LnU::chg_obj(mut z.vs[{S}[{C} - 1..2][0]]);"),
    "loopindex": (("vec",), "for (LnB e : z.vs[0..{S}[{C} - 1..2][0]]) { r = e.n + 1; }"),
    "eqindex":   (LN_USES["eq"][0], "r = LnU::use_obj(z.vs[{S} == LnU::then_{t}({C}, 1) ? 1 : 0], 0);"),
    "sameindex": (LN_USES["same"][0], "r = LnU::use_obj(z.vs[same({S}, LnU::then_{t}({C}, 1)) ? 0 : 1], 0);"),
}
# use: (types, line); the called method changes the object through its parameter o, then reads the value
LK_BODY_USES = {
    "inside":    (tuple(LN_TYPES), "r = LnW_{t}::during({S}, o);"),
    "insidenew": (tuple(LN_TYPES), "r = new LnV_{t}({S}, o).r;"),
}
# of these the ones with a bound behind the value; z.vs has no element with the number after the change
LK_BOUNDS = ("argindex", "mutindex", "loopindex")


def lk_make(t, i):
    return f"{'LkU' if t in LK_OWN_TYPES else 'LnU'}::make_{t}({i})"


def lk_cases():
    out = []
    for form in LK_FORMS:
        for t in LN_TYPES:
            for use, (types, _, _, _, _) in LN_USES.items():
                if t not in types:
                    continue
                if form in ("result", "pathresult", "cond", "coalesce", "nested", "turned") + LK_REFERENCE and use in LN_INDEX and use not in LN_READS:
                    continue        # no place to write to
                for obj in LK_OBJECTS:
                    out.append({"id": f"lk/{form}/{t}/{use}/{obj}", "form": form, "type": t, "use": use, "object": obj})
        more = [(t, use) for use, (t, _) in LK_OWN_USES.items()]
        more += [(t, use) for uses in (LK_INDEX_USES, LK_BODY_USES) for use, (types, _) in uses.items() for t in types]
        for t, use in more:
            for obj in LK_OBJECTS:
                out.append({"id": f"lk/{form}/{t}/{use}/{obj}", "form": form, "type": t, "use": use, "object": obj})
    return [c for c in out if not lk_excluded(c)]


def lk_excluded(c):
    form, t = c["form"], c["type"]
    if c["object"] == "unchosen" and form not in LK_UNCHOSEN:
        return "beide Seiten enthalten kein zweites geteiltes Objekt"
    if c["object"] == "same" and form in ("mixrootown", "mixfree"):
        return "die gewählte Seite ist nicht die, die `o` ändern kann"
    if form in LK_REFERENCE and t == "vec":
        return "`shared i64[]` ist ein Vektor geteilter Zahlen, kein geteilter Vektor"
    if form in LK_VALUE and LN_TYPES.get(t, ("?",))[0].endswith("?"):
        return "`mut` vor einem nullbaren Typ ist eine eigene Frage (R-8.19)"
    if form in LK_HELD + LK_TURN + tuple(LK_VALUE) and c["use"] in LK_OWN_USES:
        return "der Code des Werts ändert das Objekt `s`, nicht den Verweis"
    if form in LK_VALUE and c["use"] in LK_BODY_USES:
        return "der gerufene Code ändert ein Objekt `LnS`"
    if c["use"] == "bind" and form not in LK_BINDABLE:
        return "`ref` bindet hier nicht; das prüft --loans"
    return None


def lk_expected(c):
    """(exception or None, output line)"""
    t, use = c["type"], c["use"]
    number = LN_USES[use][2] if use in LN_USES else 1
    if use in LN_INDEX or use in LK_BOUNDS:
        # a string is a value and is read before the index
        error = None
        if c["object"] == "same" and t != "string" and c["form"] not in LK_HELD + LK_TURN:
            if c["form"] in LK_FIXED:
                error = "BorrowError"
            elif c["form"] in LK_ELEMENTS or use in LK_BOUNDS:
                error = "IndexError"
            else:
                number = LN_INDEX[use]
        return error, f'{c["id"]} {number}'
    if use in ("arg", "arglam", "ctor", "lamfirst") or use in LK_BODY_USES:
        lent = t not in LN_PRIM
    elif use in ("eq", "less", "eqindex"):
        lent = not LN_TYPES[t][3]
    else:
        lent = True
    # another object behind the reference (LK_TURN: on the path to the value); before a copyable type
    # `shared` changes nothing (R-4.52): the value stands in the object itself, and no second holder has it
    if c["form"] in LK_TURN or c["form"] in (LK_VALUE if t in LN_TYPES and LN_TYPES[t][3] else LK_HELD):
        lent = False
    return "BorrowError" if lent and c["object"] == "same" else None, f'{c["id"]} {number}'


def lk_name(c):
    return c["id"].replace("/", "_")


def lk_render(c):
    t = c["type"]
    src = LK_FORMS[c["form"]].replace("{y}", "LnU::yes()").replace("{t}", t)
    s = f"shared LnS_{t}"
    ty = (LN_TYPES.get(t) or LK_OWN_TYPES[t])[0]
    alter = f"LnU::chg_{t}(mut o)" if c["form"] in LK_VALUE else f"LnW_{t}::{'turn' if c['form'] in LK_TURN else 'alter'}(o)"
    L = [f"class {lk_name(c)} {{", "public:", "    static void run() {",
         f"        {s} s = new LnS_{t}(1);"]
    if re.search(r"\bs2\b", src):
        L.append(f"        {s} s2 = new LnS_{t}(5);")
    if re.search(r"\bw\b", src):
        L.append(f"        LnW_{t} w = new LnW_{t}(s);")
    if re.search(r"\bw2\b", src):
        L.append(f"        LnW_{t} w2 = new LnW_{t}(new LnS_{t}(5));")
    if re.search(r"\bg\b", src):
        L.append(f"        {s}? g = LnW_{t}::maybe(s);")
    if re.search(r"\bb\b", src):
        L.append(f"        {ty} b = {lk_make(t, 5) if t in LK_OWN_TYPES else ln_new(t, 5)};")
    if re.search(r"(?<!\.)\bc\b", src):
        L.append(f"        shared {ty} c = {lk_make(t, 1 if c['form'] in LK_VALUE and c['form'] != 'mixfree' else 5)};")
    if re.search(r"\bd\b", src):
        L.append(f"        LnS_{t} d = new LnS_{t}({1 if c['form'] == 'mixrootown' else 5});")
    if c["form"] in LK_TURN:
        L.append(f"        shared LnW_{t} m = new LnW_{t}(new LnS_{t}(1));")
        L.append(f"        shared LnW_{t} o = {'m' if c['object'] == 'same' else f'new LnW_{t}(s)'};")
    elif c["form"] in LK_VALUE:
        L.append(f"        shared {ty} o = {lk_make(t, 5) if c['object'] == 'other' else LK_VALUE[c['form']]};")
    else:
        L.append(f"        {s} o = " + {"same": "s", "other": f"new LnS_{t}(5)", "unchosen": LK_UNCHOSEN.get(c["form"])}[c["object"]] + ";")
    if c["use"] in ("concat", "zip", "stage"):
        L.append("        i64[] zz = [0, 0];")
    L += ["        i64 q = 0;", "        i64 r = 0;"]
    if c["use"] in LK_OWN_USES:
        line = LK_OWN_USES[c["use"]][1].replace("{S}", src)
        if "pp." in line:
            L.append("        LkP[] pp = [LkU::make_hook(1)];")
        if "zs." in line:
            L.append("        i64[] zs = " + ("[2, 1];" if c["use"] == "sortby" else "[0, 5];"))
        L.append("        s.arm(o);")
    elif c["use"] in LK_BODY_USES:
        line = LK_BODY_USES[c["use"]][1].replace("{t}", t).replace("{S}", src)
        if c["form"] in LK_TURN:
            line = line.replace("during(", "duringTurn(").replace("LnV_", "LnVT_")
    elif c["use"] in LK_INDEX_USES:
        L.append("        shared LnZ z = new LnZ();")
        line = LK_INDEX_USES[c["use"]][1].replace("{t}", t).replace("{S}", src).replace("{C}", alter)
    else:
        change = {"expr": alter, "lam": f"() => {alter}", "stmt": f"q += {alter};"}[LN_USES[c["use"]][4]]
        line = ln_line(LN_USES[c["use"]][1], t, src, change)
    L.append("        " + line)
    # an own value behind a mixed choice still belongs to its holder
    if c["form"].startswith(("mix", "turned")) and t in LN_TYPES and (c["use"] not in LN_INDEX or c["use"] in LN_READS):
        for var, value in (("b", "b"), ("d", "d.f")):
            if re.search(rf"\b{var}\b", src):
                L.append(f"        r = LnU::use_{t}({value}, 0) == {1 if c['form'] == 'mixrootown' else 5} ? r : 0 - r;")
    L += [f"        s.set({lk_make(t, 7)});",
          f"        q += {alter};" if c["form"] in LK_VALUE or c["form"] in LK_TURN else f"        o.set({lk_make(t, 7)});"]
    if c["use"] in LK_INDEX_USES:
        L.append("        z.vs.clear();")
    L += [
          f'        print("{c["id"]} " + (r + q * 0).toString());', "    }", "}"]
    return "\n".join(L)


def lk_prelude():
    P = [ln_prelude(), '''class LkP {
public:
    import Equatable<LkP>;
    import Comparable<LkP>;
    i64 n;
    weak LnS_hook? home = null;

    constructor(i64 n) {
        this.n = n;
    }

    copy(LkP o) {
        LkP::hit(o);
        n = o.n;
    }

    bool equals(LkP o) {
        LkP::hit(this);
        LkP::hit(o);
        return n == o.n;
    }

    i32 compareTo(LkP o) {
        LkP::hit(this);
        LkP::hit(o);
        return n < o.n ? -1 : (n == o.n ? 0 : 1);
    }

    static void hit(LkP p) {
        shared LnS_hook? x = p.home?.lock();
        if (x != null) {
            discard LnW_hook::alter(x);
        }
    }
}

class LnZ {
public:
    LnB[] vs = [new LnB(0), new LnB(1)];
}

class LkU {
public:
''' + "\n".join(f"    static {ty} make_{t}(i64 i) {{ {make} }}" for t, (ty, make, _) in LK_OWN_TYPES.items()) + "\n}\n"]
    for t in list(LN_TYPES) + list(LK_OWN_TYPES):
        ty = (LN_TYPES.get(t) or LK_OWN_TYPES[t])[0]
        # the copyable tuple first changes in place: a view of its elements shows the new numbers,
        # while freed memory mostly still holds the old ones
        spoil = "f.0 = 9;\n        for (mut (i64, i64) e : mut v) {\n            e.0 = 9;\n        }\n        " if t == "pair" else ""
        arm = hit = ""
        shared = "" if t == "vec" else f"shared {ty} c"
        during = body = ""
        if t in LN_TYPES:
            num = LN_TYPES[t][2]
            during = f'''
    static i64 during({ty} x, shared LnS_{t} o) {{ i64 q = LnW_{t}::alter(o); return {num}; }}
    static i64 duringTurn({ty} x, shared LnW_{t} o) {{ i64 q = LnW_{t}::turn(o); return {num}; }}
'''
            body = "".join(f'''
class {name}_{t} {{
public:
    i64 r;
    constructor({ty} x, shared {holder}_{t} o) {{ i64 q = LnW_{t}::{change}(o); r = {num}; }}
}}
''' for name, holder, change in (("LnV", "LnS", "alter"), ("LnVT", "LnW", "turn")))
        if t in LK_OWN_TYPES:
            arm = f'''
    void arm(shared LnS_{t} o) mut {{
        weak LnS_{t} w = o;
        {LK_OWN_TYPES[t][2]}
    }}
'''
            hit = f'''
    static void hit(weak LnS_{t} w) {{
        shared LnS_{t}? x = w.lock();
        if (x != null) {{
            discard LnW_{t}::alter(x);
        }}
    }}
'''
        P.append(f'''class LnS_{t} {{
public:
    {ty} f;
    {ty}[] v = [];
    {shared and shared + ";"}

    constructor(i64 i) {{
        f = {lk_make(t, "i")};
        v.push({lk_make(t, "i")});
        {shared and f"c = {lk_make(t, 'i')};"}
    }}

    ref {ty} view() {{ return f; }}

    void set(own {ty} x) mut {{
        {spoil}v.clear();
        f = x;
        {shared and f"c = {lk_make(t, 9)};"}
    }}
{arm}}}

class LnW_{t} {{
public:
    shared LnS_{t} h;
    shared LnS_{t}[] hs = [];

    constructor(shared LnS_{t} s) {{
        h = s;
        hs.push(s);
    }}

    shared LnS_{t} get() {{ return h; }}

    static shared LnS_{t}? maybe(shared LnS_{t} s) {{ return s; }}
    static shared LnS_{t}? nothing() {{ return null; }}

    static i64 alter(shared LnS_{t} o) {{
        o.set({lk_make(t, 9)});
        return 1;
    }}

    static i64 turn(shared LnW_{t} o) {{
        o.h = new LnS_{t}(9);
        o.hs.clear();
        return 1;
    }}
{during}{hit}}}
{body}''')
    return "\n".join(P)


# ---- what the index of a place does itself (lw/...)
#
# Place x operation in its index x who else holds the object the operation goes to. The place is
# {h}.vs[I]; the operation I writes or reads the object of {k} and gives 0. A place is determined and
# locked after everything in it has run (R-8.4), whatever uses it. Until then every operation in it is
# checked as anywhere: a write wants a free object, a read one that nobody writes to. Only a start that
# is fixed already (LW_FIXED: a choice, a result `ref T`) is locked for reading meanwhile. In LW_VALUES
# the operation stands in the value of an assignment, which runs before the place is determined too.
#
# use: line with {h}, {k} and {I}; r gets 1 (see lw_expected for the exceptions)
LW_USES = {
    "arg":       "r = LwU::get({h}.vs[{I}]);",
    "mutarg":    "r = LwU::chg(mut {h}.vs[{I}]);",
    "mutprim":   "LwU::inc(mut {h}.ns[{I}]); r = {h}.ns[0];",
    "muttuple":  "LwU::tup(mut {h}.ts[{I}]); r = {h}.ts[0].0;",
    "range":     "r = LwU::head({h}.vs[{I}..2]);",
    "mutrange":  "r = LwU::headm(mut {h}.vs[{I}..2]);",
    "ctor":      "LwQ y = new LwQ({h}.vs[{I}]); r = y.n;",
    "funval":    "Func<LwP, i64> fn = own (LwP x) => x.n; r = fn({h}.vs[{I}]);",
    "recv":      "r = {h}.vs[{I}].get();",
    "mutrecv":   "r = {h}.vs[{I}].chg();",
    "loop":      "for (LwP x : {h}.vss[{I}]) { r += x.n; }",
    "looprange": "for (LwP x : {h}.vs[{I}..1]) { r += x.n; }",
    "mutloop":   "for (mut LwP x : mut {h}.vs[{I}..1]) { r += x.chg(); }",
    "chain":     "r = {h}.vss[{I}].seq().filter((LwP x) => x.n > 0).count();",
    "builtin":   "LwP e = new LwP(1); r = {h}.vss[{I}].contains(e) ? 1 : 0;",
    "read":      "r = {h}.vs[{I}].n;",
    "ref":       "ref LwP x = {h}.vs[{I}]; r = x.n;",
    "eq":        "r = {h}.vs[{I}] == LwU::one() ? 1 : 0;",
    "copy":      "LwP y = copy({h}.vs[{I}]); r = y.n;",
    "choice":    "r = LwU::get(LwU::yes() ? {h}.vs[{I}] : {h}.vs[1]);",
    "first":     "r = LwU::two({h}.vs[{I}], j.p);",
    "second":    "r = LwU::two(j.p, {h}.vs[{I}]);",
    "set":       "{h}.ns[{I}] = 1; r = {h}.ns[0];",
    "setval":    "{h}.ns[0] = 1 + {I}; r = {h}.ns[0];",
    "setobj":    "{h}.vs[0] = LwU::val({I}); r = {h}.vs[0].n;",
    "incval":    "{h}.ns[0] += 1 + {I}; r = {h}.ns[0];",
    "repval":    "r = replace(mut {h}.vs[0], LwU::val({I})).n;",
    "choicearg": "r = LwU::get((LwU::yes() ? {h} : d).vs[{I}]);",
    "choicemut": "r = LwU::chg(mut (LwU::yes() ? {h} : d).vs[{I}]);",
    "choicerange": "r = LwU::head((LwU::yes() ? {h} : d).vs[{I}..2]);",
    "choiceloop": "for (LwP x : (LwU::yes() ? {h} : d).vss[{I}]) { r += x.n; }",
    "choiceset": "(LwU::yes() ? {h} : d).ns[0] = 1 + {I}; r = {h}.ns[0];",
    "choicerep": "r = replace(mut (LwU::yes() ? {h} : d).vs[0], LwU::val({I})).n;",
    "coalread":  "r = (LwU::some({h}) ?? d).vs[{I}].n;",
    "resultarg": "r = LwU::get({h}.all()[{I}]);",
    "resultmut": "r = LwU::chg(mut {h}.allm()[{I}]);",
}
LW_WRITING = ("mutarg", "mutprim", "muttuple", "mutrange", "mutrecv", "mutloop", "set", "setval", "setobj", "incval", "repval",
              "choicemut", "choiceset", "choicerep", "resultmut")
LW_CHOICES = ("choicearg", "choicemut", "choicerange", "choiceloop", "choiceset", "choicerep", "coalread")
LW_FIXED = LW_CHOICES + ("resultarg", "resultmut")
# r gets the number of the element that stands in vs when the place is determined
LW_ELEMENT = ("arg", "mutarg", "range", "mutrange", "ctor", "funval", "recv", "mutrecv", "looprange", "mutloop", "read", "ref",
              "copy", "choice", "first", "repval")
# operation: (expression with {k}, writes, runs code)
LW_OPS = {
    "replace":    ("LwU::zero(replace(mut {k}.p, new LwP(9)))", True, True),
    "replacevec": ("LwU::zerov(replace(mut {k}.vs, [new LwP(9), new LwP(9)]))", True, True),
    "take":       ("LwU::zeroq(take(mut {k}.q))", True, True),
    "remove":     ("{k}.v.remove(0)", True, True),
    "mutprim":    ("LwU::incr(mut {k}.n)", True, True),
    "call":       ("LwU::alter({k})", True, True),
    "inc":        ("{k}.n++", True, False),
    "read":       ("{k}.i", False, False),
    "readcall":   ("LwU::id({k}.i)", False, True),
    "lend":       ("LwU::peek({k}.p)", False, True),
}
# holder: (which object {k} is: the variable h itself, a second reference to it, another object, the
#          other side of the choice; whether a binding lends the object of {k}: "" no, "ro" reading,
#          "mut" writing)
LW_HOLDERS = {
    "own": ("h", ""), "alias": ("h2", ""), "other": ("new", ""), "ownheld": ("h", "ro"),
    "aliasheld": ("h2", "ro"), "otherheld": ("new", "ro"), "otherheldmut": ("new", "mut"), "aliasheldmut": ("h2", "mut"),
    "unchosen": ("d", ""),
}


def lw_cases():
    out = []
    for use in LW_USES:
        for op, (_, writes, _) in LW_OPS.items():
            for holder, (obj, _) in LW_HOLDERS.items():
                # a write through the variable at which a fixed start begins, and any use of it after a
                # result `ref mut T`: rejected (R-8.4/n, R-5.24, --loans)
                if use in LW_FIXED and obj == "h" and (writes and op != "call" or use == "resultmut"):
                    continue
                if obj == "d" and use not in LW_CHOICES:
                    continue
                out.append({"id": f"lw/{use}/{op}/{holder}", "use": use, "op": op, "holder": holder})
    return out


def lw_expected(c):
    """(BorrowError or None, output line)"""
    use, op = c["use"], c["op"]
    writes = LW_OPS[op][1]
    obj, held = LW_HOLDERS[c["holder"]]
    one = obj in ("h", "h2")                # the operation goes to the object of the place
    if held == "mut":
        locked = True                       # nobody else may even read it
    elif writes and (held or use == "second" or one and use in LW_FIXED):
        locked = True                       # lent by the binding, by the first argument, by the start
    else:
        locked = use in LW_WRITING and one and held == "ro"        # the place itself is lent `mut`
    value = 1
    if one and op in ("replacevec", "call"):
        value = 9 if use in LW_ELEMENT else 0 if use == "eq" else 1
    # the second argument is evaluated after the index of the first one and sees its new p
    if use == "first" and op in ("replace", "call"):
        value *= 9
    return "BorrowError" if locked else None, f'{c["id"]} {value}'


def lw_render(c):
    obj, held = LW_HOLDERS[c["holder"]]
    k = "h" if obj == "h" else "k"
    line = LW_USES[c["use"]].replace("{I}", LW_OPS[c["op"]][0]).replace("{h}", "h").replace("{k}", k)
    L = [f"class {lk_name(c)} {{", "public:", "    static void run() {",
         "        shared LwK h = new LwK();"]
    if c["use"] in LW_CHOICES:
        L.append("        shared LwK d = new LwK();")
    if k == "k":
        L.append("        shared LwK k = " + {"h2": "h;", "d": "d;"}.get(obj, "new LwK();"))
    L += ["        i64 r = 0;", "        {"]
    if held:
        L += [f"            shared LwK u = {k};",
              "            ref mut LwP held = mut u.p;" if held == "mut" else "            ref LwP held = u.p;"]
    if c["use"] in ("first", "second"):
        L.append(f"            shared LwK j = {k};")
    L.append("            " + line)
    if held:
        L.append("            r = r * held.n;")
    # afterwards every object is free again
    L += ["        }", "        h.clear();"] + (["        k.clear();"] if k == "k" else [])
    return "\n".join(L + [f'        print("{c["id"]} " + r.toString());', "    }", "}"])


LW_PRELUDE = '''class LwP {
public:
    import Equatable<LwP>;
    i64 n;

    constructor(i64 n) {
        this.n = n;
    }

    copy(LwP o) {
        n = o.n;
    }

    i64 get() { return n; }

    i64 chg() mut {
        i64 was = n;
        n = 5;
        return was;
    }

    bool equals(LwP o) { return n == o.n; }
}

class LwQ {
public:
    i64 n;

    constructor(LwP p) {
        n = p.n;
    }
}

class LwK {
public:
    LwP p = new LwP(1);
    LwP? q = new LwP(1);
    i64 n = 0;
    i64 i = 0;
    i64[] v = [0, 0];
    i64[] ns = [0, 0];
    (i64, i64)[] ts = [(0, 0), (0, 0)];
    LwP[] vs = [new LwP(1), new LwP(2)];
    LwP[][] vss = [];

    constructor() {
        vss.push([new LwP(1)]);
    }

    ref LwP[] all() { return vs; }
    ref mut LwP[] allm() mut { return mut vs; }

    void clear() mut {
        p = new LwP(7);
        q = null;
        vs.clear();
        vss.clear();
    }
}

class LwU {
public:
    static bool yes() { return true; }
    static LwP one() { return new LwP(1); }
    static LwP val(i64 i) { return new LwP(1); }
    static shared LwK? some(shared LwK k) { return k; }
    static i64 get(LwP p) { return p.n; }
    static i64 chg(mut LwP p) { return p.chg(); }
    static void inc(mut i64 n) { n = n + 1; }
    static void tup(mut (i64, i64) t) { t.0 = 1; }
    static i64 head(Slice<LwP> v) { return v[0].n; }
    static i64 headm(mut Slice<LwP> v) { return v[0].chg(); }
    static i64 two(LwP a, LwP b) { return a.n * b.n; }
    static i64 zero(own LwP p) { return 0; }
    static i64 zerov(own LwP[] p) { return 0; }
    static i64 zeroq(own LwP? p) { return 0; }
    static i64 id(i64 i) { return i; }
    static i64 peek(LwP p) { return p.n - 1; }

    static i64 incr(mut i64 n) {
        n = n + 1;
        return 0;
    }

    static i64 alter(shared LwK k) {
        k.p = new LwP(9);
        k.vs = [new LwP(9), new LwP(9)];
        return 0;
    }
}
'''


# ---- a value whose target does not exist (lm/...)
#
# The place of a target is determined after the value (R-8.4). If its element is missing or its object
# is locked, nobody owns the finished value: it is released once, before the variables of the block,
# and of several the last one first (R-9.11). Target x kind of value (AB_VALUES); the destructors
# print, and the program ends with the error. The words are those of AB_FORMS.
#
# target: (error, lines before, statement, what is released until the end)
LM_FORMS = {
    "elem":    ("IndexError", "{T}[] w = [];", "w[9] = {1};", "D1 T1"),
    "field":   ("IndexError", "AbH_{t}[] w = [];", "w[9].a = {1};", "D1 T1"),
    "path":    ("IndexError", "LmW_{t} h = new LmW_{t}();", "h.w[LmU::nine()] = {1};", "D1 T1"),
    "shared":  ("IndexError", "shared LmW_{t} h = new LmW_{t}();", "h.w[9] = {1};", "D1 T1"),
    "part":    ("IndexError", "({T}, i64)[] w = [];", "w[9].0 = {1};", "D1 T1"),
    "result":  ("IndexError", "LmW_{t} h = new LmW_{t}();", "h.all()[9] = {1};", "D1 T1"),
    "choice":  ("IndexError", "LmW_{t} h = new LmW_{t}(); LmW_{t} k = new LmW_{t}();", "(AbU::yes() ? h : k).w[9] = {1};", "D1 T1"),
    "replace": ("IndexError", "{T}[] w = [];", "discard replace(mut w[9], {1});", "D1 T1"),
    "first":   ("IndexError", "{T}[] w = []; AbH_{t} h = new AbH_{t}({5}, {7});", "(w[9], h.a) = ({1}, {3});", "D3 D1 T3 T1 D7 D5 T7 T5"),
    "second":  ("IndexError", "{T}[] w = []; AbH_{t} h = new AbH_{t}({5}, {7});", "(h.a, w[9]) = ({1}, {3});", "D5 D3 T3 T1 D7 D1 T7 T5"),
    "nested":  ("IndexError", "{T}[] w = []; i64 q = 0; AbH_{t} h = new AbH_{t}({5}, {7});", "((w[9], q), h.a) = (({1}, 5), {3});",
                "D3 D1 T3 T1 D7 D5 T7 T5"),
    "locked":  ("BorrowError", "shared LmK_{t} h = new LmK_{t}({5}); shared LmK_{t} k = h; ref i64[] held = h.n;", "k.v = {1};",
                "D1 T1 D5 T5"),
    "lockedreplace": ("BorrowError", "shared LmK_{t} h = new LmK_{t}({5}); shared LmK_{t} k = h; ref i64[] held = h.n;",
                      "discard replace(mut k.v, {1});", "D1 T1 D5 T5"),
}


def lm_cases():
    return [{"id": f"lm/{form}/{value}", "form": form, "value": value} for form in LM_FORMS for value in AB_VALUES]


def lm_expected(c):
    """(error, lines)"""
    error, _, _, words = LM_FORMS[c["form"]]
    return error, ab_releases(words.split(), c["value"])


def lm_render(c):
    _, before, line, words = LM_FORMS[c["form"]]
    var = AB_VALUES[c["value"]][2]
    fill = {"value": c["value"], "fail": "ok"}
    L = [ab_text(var, i) for i in (5, 7) if var and "{%d}" % i in before]
    L += [ab_fill(fill, before)] + [ab_text(var, i) for i in (1, 3) if var and "{%d}" % i in line] + [ab_fill(fill, line)]
    return "\n".join([f"class {lk_name(c)} {{", "public:", "    static void run() {", "        shared AbLog log = new AbLog();"]
                     + ["        " + x for x in L] + ['        print("not reached");', "    }", "}"])


def lm_prelude():
    P = [ab_prelude().replace("        text = text + s;", "        print(s);")]
    P.append("class LmU {\npublic:\n    static i64 nine() {\n        i64 n = 9;\n        return n;\n    }\n}\n")
    for t, (ty, param, *_) in AB_VALUES.items():
        P.append(f'''class LmW_{t} {{
public:
    {ty}[] w = [];
    ref mut {ty}[] all() mut {{ return mut w; }}
}}

class LmK_{t} {{
public:
    {ty} v;
    i64[] n = [1];

    constructor({param} v) {{
        this.v = v;
    }}
}}
''')
    return "\n".join(P)


# the tables of `--locks`: (prelude, render, verdict)
LK_TABLES = {
    "lk": (lk_prelude, lk_render, lk_expected),
    "lw": (lambda: LW_PRELUDE, lw_render, lw_expected),
    "lm": (lm_prelude, lm_render, lm_expected),
}


def lk_table(c):
    return LK_TABLES[c["id"][:2]]


def lk_program(cases):
    prelude, render, _ = lk_table(cases[0])
    L = [prelude()] + [render(c) for c in cases]
    L.append("i32 main(string[] args) {\n    string name = args[0];\n    switch (name) {")
    L += [f'        case "{c["id"]}": {{\n            {lk_name(c)}::run();\n        }}' for c in cases]
    L.append('        default: {\n            print("no such case");\n        }\n    }\n    return 0;\n}')
    return "\n".join(L) + "\n"


def lk_verdict(c):
    return lk_table(c)[2](c)


def locks_check(tools, impls, cases, work, jobs):
    """Every lock case as a run of its own; returns the deviations."""
    os.makedirs(work, exist_ok=True)
    deviations = []

    def prepare(impl, k, part):
        path = os.path.join(work, f"locks_{impl}_{k:03d}.cres")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(lk_program(part))
        if tools.found.is_set() or tools.unchanged(impl, path):
            return None, None
        return tools.prepare(impl, path)

    def one(impl, cmd, c):
        return None if tools.found.is_set() else tools.note(verdict(impl, cmd, c))

    def verdict(impl, cmd, c):
        code, out = run(cmd + [c["id"]], timeout=60)
        error, line = lk_verdict(c)
        lines = [x.strip() for x in out.splitlines() if x.strip()]
        if isinstance(line, list):
            freed = [x for x in lines if re.fullmatch(r"s|~\d+", x)]
            if code != 2 or error not in out or freed != line:
                return (c["id"], impl, f"model: {' | '.join(line + [error])!r}, {impl}: exit code {code}, {' | '.join(lines)[:200]!r}")
        elif error:
            if code != 2 or line in lines or error not in out:
                return (c["id"], impl, f"model: {error}, {impl}: exit code {code}, {' | '.join(lines)[:200]!r}")
        elif code != 0 or lines != [line]:
            return (c["id"], impl, f"model: {line!r}, {impl}: exit code {code}, {' | '.join(lines)[:200]!r}")
        return None

    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        # an interpreter reads the program again for every case: small files; a C compiler runs per file
        kinds = [[c for c in cases if c["id"].startswith(k)] for k in LK_TABLES]
        # --stop: the first cases of all tables come before the rest of any, and within both the tables end
        # together: `lm` with its 182 cases does not wait for the 9,000 before it
        rounds = list(zip(*(tools.spread(part) for part in kinds))) if tools.stop else [kinds]

        def programs(impl):
            size = 30 if impl in ("cresc", "cresi") else tools.part(impl, 120)
            for tables in rounds:
                files = [list(chunks(part, size)) for part in tables]
                if tools.stop:
                    yield from (p for _, _, p in sorted(((k + 0.5) / len(ps), t, p) for t, ps in enumerate(files)
                                                        for k, p in enumerate(ps)))
                else:
                    yield from (p for ps in files for p in ps)
        parts = [(i, k, p) for i in impls for k, p in enumerate(programs(i))]
        if tools.stop:
            # one program after the other, each with its cases, the interpreter first: the first
            # deviation comes before all programs are built
            def whole(x):
                impl, _, part = x
                cmd, bad = prepare(*x)
                if bad:
                    return [tools.note(("locks", impl, f"file {x[1]}: {bad}"))]
                return [d for d in (one(impl, cmd, c) for c in part) if d] if cmd else []
            parts.sort(key=lambda x: x[0] not in ("cresc", "cresi"))
            return [d for ds in ex.map(whole, parts) for d in ds]
        for (impl, k, part), (cmd, bad) in zip(parts, ex.map(lambda x: prepare(*x), parts)):
            if bad:
                deviations.append(("locks", impl, f"file {k}: {bad}"))
                continue
            if cmd is None:
                continue
            deviations += [d for d in ex.map(lambda c: one(impl, cmd, c), part) if d]
    return deviations


# ---------------------------------------------------------------------------------------------
# Operands (R-8.2, R-8.4): the value of an operand is fixed when the evaluation reaches it, and so is
# the place that an index names. A later operand of the same expression may change the place the
# value came from: the use still sees the old value, and what is read after the change sees the new
# one. Where the value stands (OP_PLACES) x its type (OP_TYPES) x what uses it (OP_USES) x how a
# later operand changes the place (OP_CHANGES). Only copyable types: any other value is lent
# (--loans). `python combos.py --operands`.

# type: (Cres type, the three values 1 before the change, 2 after it, 3 yielded by the change: each
# (literal, value in the model), text of x, value after `take` or None)
OP_TYPES = {
    "i64":    ("i64", (("2", 2), ("5", 5), ("4", 4)), "x.toString()", 0),
    "i32":    ("i32", (("2", 2), ("5", 5), ("4", 4)), "x.toString()", 0),
    "f64":    ("f64", (("1.5", 1.5), ("8.5", 8.5), ("2.25", 2.25)), "x.toString()", None),
    "bool":   ("bool", (("true", True), ("false", False), ("true", True)), "x.toString()", None),
    "string": ("string", (("OpU::text(\"ab\")", "ab"), ("OpU::text(\"cd\")", "cd"), ("\"a\"", "a")), "\"'\" + x + \"'\"", ""),
    # before string `shared` changes nothing (R-4.52): the same rules, but another type for the code generator
    "sstring": ("shared string", (("OpU::text(\"ab\")", "ab"), ("OpU::text(\"cd\")", "cd"), ("\"a\"", "a")), "\"'\" + x + \"'\"", None),
    "ni64":   ("i64?", (("OpU::someNumber()", 2), ("null", None), ("4", 4)), "(x == null ? \"null\" : x.toString())", None),
    "nstring": ("string?", (("OpU::someText()", "ab"), ("null", None), ("\"a\"", "a")), "(x == null ? \"null\" : \"'\" + x + \"'\")", None),
    "pair":   ("(i64, string)", (("(2, OpU::text(\"ab\"))", (2, "ab")), ("(5, OpU::text(\"cd\"))", (5, "cd")), ("OpU::third()", (4, "a"))),
               "x.0.toString() + x.1", None),
    "enum":   ("OpE", (("OpE::A", "A"), ("OpE::B", "B"), ("OpE::C", "C")), "OpU::name(x)", None),
    "shared": ("shared OpB", (("new OpB(2)", 2), ("new OpB(5)", 5), ("new OpB(4)", 4)), "x.n.toString()", None),
}
OP_INTS = ("i64", "i32")
OP_NUMS = ("i64", "i32", "f64")
OP_STRINGS = ("string", "sstring")
OP_TEXTS = ("i64", "i32", "f64", "bool") + OP_STRINGS


def op_show(t, v):
    """Text of a value as OpU::s_<t> prints it."""
    if v is None:
        return "null"
    if t in OP_STRINGS + ("nstring",):
        return f"'{v}'"
    if t == "pair":
        return f"{v[0]}{v[1]}"
    return op_text(v)


def op_text(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(int(v)) if isinstance(v, float) and v == int(v) else str(v)


def op_two(t, *vs):
    return "/".join(op_show(t, v) for v in vs)


def op_vec(change):
    """The vector w = [10, .., 17] after a change, as OpU::list prints it."""
    w = [10 + i for i in range(8)]
    w = change(w) or w
    return "".join(f"{x};" for x in w)


def op_put(w, i, v):
    w[i] = v


# use: (types, statement(s) with {A} = the operand and {C} = the later operand, result in the model
# from the values of both and the value of the place after the change)
OP_USES = {
    "arg":      (tuple(OP_TYPES), "r = OpU::two_{t}({A}, {C});", lambda t, a, c, p: op_two(t, a, c)),
    "argagain": (tuple(OP_TYPES), "r = OpU::three_{t}({A}, {C}, {A});", lambda t, a, c, p: op_two(t, a, c, p)),
    "method":   (tuple(OP_TYPES), "r = u.both_{t}({A}, {C});", lambda t, a, c, p: op_two(t, a, c)),
    "ctor":     (tuple(OP_TYPES), "r = new OpK_{t}({A}, {C}).r;", lambda t, a, c, p: op_two(t, a, c)),
    "base":     (tuple(OP_TYPES), "r = new OpL_{t}({A}, {C}).r;", lambda t, a, c, p: op_two(t, a, c)),
    "variant":  (tuple(OP_TYPES), "r = OpU::en_{t}(OpN_{t}::Two({A}, {C}));", lambda t, a, c, p: op_two(t, a, c)),
    "fvalue":   (tuple(OP_TYPES), "r = fv({A}, {C});", lambda t, a, c, p: op_two(t, a, c)),
    "direct":   (tuple(OP_TYPES), "r = (({D} a, {D} b) => OpU::two_{t}(a, b))({A}, {C});", lambda t, a, c, p: op_two(t, a, c)),
    "generic":  (tuple(OP_TYPES), "r = OpU::gen({A}, {C}, fv);", lambda t, a, c, p: op_two(t, a, c)),
    "tuple":    (tuple(OP_TYPES), "r = OpU::tup_{t}(({A}, {C}));", lambda t, a, c, p: op_two(t, a, c)),
    "array":    (tuple(OP_TYPES), "r = OpU::arr_{t}([{A}, {C}]);", lambda t, a, c, p: op_two(t, a, c)),
    "choice":   (tuple(OP_TYPES), "r = OpU::two_{t}((OpU::yes() ? {A} : {A}), {C});", lambda t, a, c, p: op_two(t, a, c)),
    "replace":  (tuple(OP_TYPES), "z[1] = replace(mut z[OpU::zero_{t}({C})], {A}); r = OpU::s_{t}(z[0]);", lambda t, a, c, p: op_show(t, p)),
    "replaceat": (("i64",), "q = replace(mut w[{A}], 90 + {C}); r = OpU::list(w[..]);", lambda t, a, c, p: op_vec(lambda w: op_put(w, a, 90 + c))),
    "nullarg":  (("i64", "string"), "r = OpU::two_n{t}({A}, {C});", lambda t, a, c, p: op_two(t, a, c)),
    "widearg":  (("i32",), "r = OpU::two_f64({A}, {C});", lambda t, a, c, p: f"{a}/{c}"),
    "longarg":  (("i32",), "r = OpU::two_i64({A}, {C});", lambda t, a, c, p: f"{a}/{c}"),
    "longplus": (("i32",), "r = OpU::s_i64({A} + OpU::long({C}));", lambda t, a, c, p: op_text(a + c)),
    "prearg":   (OP_INTS, "r = OpU::two_{t}(++{A}, {C});", lambda t, a, c, p: op_two(t, a, c)),
    "preplus":  (OP_INTS, "r = OpU::s_{t}(++{A} + {C});", lambda t, a, c, p: op_show(t, a + c)),
    "pretarget": (("i64",), "w[++{A}] = 90 + {C}; r = OpU::list(w[..]);", lambda t, a, c, p: op_vec(lambda w: op_put(w, a, 90 + c))),
    "coalesce": (("ni64",), "r = OpU::two_ni64({A} ?? 9, {C});", lambda t, a, c, p: op_two(t, a, c)),
    "plus":     (OP_NUMS + OP_STRINGS, "r = OpU::s_{t}({A} + {C});", lambda t, a, c, p: op_show(t, a + c)),
    "plusagain": (OP_NUMS + OP_STRINGS, "r = OpU::s_{t}({A} + {C} + {A});", lambda t, a, c, p: op_show(t, a + c + p)),
    "wideplus": (("i32",), "r = ({A} + ({C} + OpU::half())).toString();", lambda t, a, c, p: op_text(a + c + 0.5)),
    "eq":       (OP_TEXTS + ("pair", "enum"), "r = ({A} == {C}).toString();",
                 lambda t, a, c, p: op_text(a == c)),
    "less":     (OP_NUMS + OP_STRINGS, "r = ({A} <= {C}).toString();", lambda t, a, c, p: op_text(a <= c)),
    "text":     (OP_TEXTS, 'r = $"{{A}},{{C}}";', lambda t, a, c, p: f"{op_text(a)},{op_text(c)}"),
    "range":    (("i64",), "for (i64 n : Seq::range({A}, {C})) { r = r + n.toString() + \";\"; }", lambda t, a, c, p: "".join(f"{x};" for x in range(a, c))),
    "slice":    (("i64",), "r = OpU::list(w[{A}..{C}]);", lambda t, a, c, p: "".join(f"{10 + x};" for x in range(a, c))),
    "nested":   (("i64",), "r = m[{A}][{C}].toString();", lambda t, a, c, p: str(10 * a + c)),
    "target":   (("i64",), "w[{A}] = 90 + {C}; r = OpU::list(w[..]);", lambda t, a, c, p: op_vec(lambda w: op_put(w, a, 90 + c))),
    "targetop": (("i64",), "w[{A}] += {C}; r = OpU::list(w[..]);", lambda t, a, c, p: op_vec(lambda w: op_put(w, a, w[a] + c))),
    "mutindex": (("i64",), "q = OpU::add(mut w[{A}], {C}); r = OpU::list(w[..]);", lambda t, a, c, p: op_vec(lambda w: op_put(w, a, w[a] + c))),
    "insert":   (("i64",), "w.insert({A}, {C}); r = OpU::list(w[..]);", lambda t, a, c, p: op_vec(lambda w: w.insert(a, c))),
    "put":      (("i64",), "k.put({A}, {C}); r = (k.get(2) ?? 0).toString();", lambda t, a, c, p: str(c)),
    "stages":   (("i64",), "r = w.seq().skip({A}).take({C}).count().toString();", lambda t, a, c, p: str(min(c, 8 - a))),
    "op":       (OP_NUMS + OP_STRINGS, "{P} += {C}; r = OpU::s_{t}({A});", lambda t, a, c, p: op_show(t, a + c)),
}

OP_LENDS = ("arg", "argagain", "method", "ctor", "base", "fvalue", "direct", "generic", "choice")

# change: (types, expression with {P} = the place, {2} and {3} = the values, value it yields and value
# of the place after it in the model, from the values 1, 2, 3 and the one after take)
OP_CHANGES = {
    "inc":     (OP_INTS, "{P}++", lambda v1, v2, v3, d: (v1, v1 + 1)),
    "condinc": (OP_INTS, "({P}++ > 0 ? {3} : 0)", lambda v1, v2, v3, d: (v3, v1 + 1)),
    "replace": (tuple(OP_TYPES), "replace(mut {P}, {2})", lambda v1, v2, v3, d: (v1, v2)),
    "take":    (("ni64", "nstring"), "take(mut {P})", lambda v1, v2, v3, d: (v1, d)),
    "cond":    (tuple(OP_TYPES), "(OpU::yes() ? replace(mut {P}, {2}) : {3})", lambda v1, v2, v3, d: (v1, v2)),
    "mutarg":  (tuple(OP_TYPES), "OpU::set_{t}(mut {P})", lambda v1, v2, v3, d: (v3, v2)),
    "lambda":  (tuple(OP_TYPES), "OpU::run_{t}(() => {{ {P} = {2}; return {3}; }})", lambda v1, v2, v3, d: (v3, v2)),
}

# place: (declarations before the use, the place, what follows the block with the use). {D} is the
# declared type, {1} the first value; the use stands in the block at {U}
OP_PLACES = {
    "local":    ("{D} x = {1};\n{U}", "x"),
    "narrowed": ("{D}? x = {1};\nif (x == null) {\n    return;\n}\n{U}", "x"),
    "param":    None,
    "mutparam": None,
    "refmut":   ("{D} y = {1};\n{ ref mut {D} x = mut y;\n{U} }", "x"),
    "refelem":  ("{D}[] y = [{1}, {1}];\n{ ref mut {D} x = mut y[1];\n{U} }", "x"),
    "loop":     ("{D}[] y = [{1}];\nfor (mut {D} x : mut y) {\n{U} }", "x"),
    "tuple":    ("({D}, i64) y = ({1}, 1);\n{U}", "y.0"),
    "elem":     ("{D}[] y = [{1}, {1}];\n{U}", "y[1]"),
    "elemtuple": ("({D}, i64)[] y = [({1}, 1)];\n{U}", "y[0].0"),
    "field":    ("OpH_{t} y = new OpH_{t}();\n{U}", "y.f"),
    "sharedfield": ("shared OpH_{t} y = new OpH_{t}();\n{U}", "y.f"),
    "this":     None,
}
# a lambda and the variable at which the place begins: the use stands in the lambda, or after it
OP_LAMBDAS = {
    "in":    "OpU::go(() => {\n{U} });",
    "after": "OpU::go(() => { {D} o = {P}; });\n{U}",
}
OP_LAMBDA_USES = ("arg", "tuple", "plus", "eq", "target", "mutindex", "op", "prearg", "variant")


def op_cases():
    out = []
    for use, (types, _, _) in OP_USES.items():
        for t, place, lam, (ch, (ctypes, _, _)) in itertools.product(types, OP_PLACES, ("",) + tuple(OP_LAMBDAS), OP_CHANGES.items()):
            if t in ctypes and not op_excluded(t, use, place) and (lam == "" or use in OP_LAMBDA_USES):
                where = place + ("+" + lam if lam else "")
                out.append({"id": f"op/{use}/{t}/{where}/{ch}", "use": use, "type": t, "place": place, "lambda": lam, "change": ch})
    return out


def op_excluded(t, use, place):
    # such an argument is lent, a later change is an error (--loans)
    if t in ("pair", "enum", "shared") and use in OP_LENDS:
        return True
    # the change ends the narrowing of the variable, and only op= narrows it again (R-8.20/c)
    if place == "narrowed" and use != "op":
        return True
    # a parameter is written only as `own T`, and there is no `own shared T` and no `ref mut shared T`
    return t in ("shared", "sstring") and place in ("param", "refmut", "refelem")


def op_expected(c):
    """(accepted?, rules one of which has to be named, output)"""
    t = c["type"]
    (_, v1), (_, v2), (_, v3) = OP_TYPES[t][1]
    first = v1 + 1 if c["use"].startswith("pre") else v1
    value, after = OP_CHANGES[c["change"]][2](first, v2, v3, OP_TYPES[t][3])
    r = OP_USES[c["use"]][2](t, first, value, after)
    if c["use"] == "op":
        after = v1 + value
    root = v1 if c["place"] == "param" else after
    return True, [], f'{c["id"]} {r} {op_show(t, after)} {op_show(t, root)}'.strip()


def op_name(c):
    return c["id"].replace("/", "_").replace("+", "_")


def op_fill(c, text, place):
    t = c["type"]
    (l1, _), (l2, _), (l3, _) = OP_TYPES[t][1]
    for a, b in (("{t}", t), ("{D}", OP_TYPES[t][0]), ("{P}", place), ("{1}", l1), ("{2}", l2), ("{3}", l3)):
        text = text.replace(a, b)
    return text


def op_render(c):
    """Lines of the case: list of (text, is the line of the operation)."""
    t, use = c["type"], c["use"]
    ty = OP_TYPES[t][0]
    place = {"param": "x", "mutparam": "x", "this": "f"}.get(c["place"]) or OP_PLACES[c["place"]][1]
    change = OP_CHANGES[c["change"]][1].replace("{{", "{").replace("}}", "}")
    line = OP_USES[use][1].replace("{A}", "{P}").replace("{C}", change)
    U = []
    if "w." in line or "w[" in line:
        U.append("i64[] w = [10, 11, 12, 13, 14, 15, 16, 17];")
    if "m[" in line:
        U.append("i64[][] m = OpU::table();")
    if "k." in line:
        U.append("Map<i64, i64> k = new Map<i64, i64>();")
    if "z[" in line:
        U.append("{D}[] z = [{3}, {3}];")
    if "u." in line:
        U.append("OpU u = new OpU();")
    if "fv" in line:
        U.append("Func<{D}, {D}, string> fv = own ({D} a, {D} b) => OpU::two_{t}(a, b);")
    if "q =" in line:
        U.append("i64 q = 0;")
    U = [(op_fill(c, x, place), False) for x in U]
    U += [(op_fill(c, line, place), True), (op_fill(c, "e = OpU::s_{t}({P});", place), False)]
    if c["lambda"]:
        text = op_fill(c, OP_LAMBDAS[c["lambda"]], place)
        before, after = text.split("{U}")
        U = [(x, False) for x in before.split("\n") if x] + U + [(after.strip(), False)][:1 if after.strip() else 0]
    ind = "        "
    L = [(f"class {op_name(c)} {{", False), ("public:", False)]
    ret = [(ind + 'return r + " " + e;', False), ("    }", False)]
    head = [(ind + 'string r = "";', False), (ind + 'string e = "";', False)]
    if c["place"] in ("param", "mutparam", "this"):
        call, root = "go(y)", "y"
        if c["place"] == "param":
            L.append((f"    static string go(own {ty} x) {{", False))
        elif c["place"] == "mutparam":
            L.append((f"    static string go(mut {ty} x) {{", False))
            call = "go(mut y)"
        else:
            L += [(op_fill(c, "    {D} f = {1};", ""), False), ("    string go() mut {", False)]
            call, root = "y.go()", "y.f"
        L += head + [(ind + x, op) for x, op in U] + ret
        L.append(("    static void run() {", False))
        L.append((ind + (op_fill(c, "{D} y = {1};", "") if c["place"] != "this" else f"{op_name(c)} y = new {op_name(c)}();"), False))
        L.append((f'{ind}string g = {"" if c["place"] == "this" else op_name(c) + "::"}{call};', False))
        L.append((f'{ind}print("{c["id"]} " + g + " " + OpU::s_{t}({root}));', False))
    else:
        L.append(("    static void run() {", False))
        L += head
        for x in OP_PLACES[c["place"]][0].split("\n"):
            if x.strip().startswith("{U}"):
                L += [(ind + y, op) for y, op in U]
                x = x.replace("{U}", "").strip()
            if x:
                L.append((ind + op_fill(c, x, place), False))
        root = {"refmut": "y", "refelem": "y[1]", "loop": "y[0]"}.get(c["place"], place)
        L.append((f'{ind}print("{c["id"]} " + r + " " + e + " " + OpU::s_{t}({root}));', False))
    L += [("    }", False), ("}", False)]
    return L


def op_prelude():
    P = ['''using cres.collections.Map;

class OpB {
public:
    i64 n;

    constructor(i64 n) {
        this.n = n;
    }
}

enum OpE {
    A,
    B,
    C
}
''']
    for t, (ty, values, _, _) in OP_TYPES.items():
        # the arguments of base(...) are operands, too
        own = "own " if t not in ("pair", "enum", "shared", "sstring") else ""
        second = f"OpU::first_{t}(b, replace(mut a, {values[1][0]}))" if own else "b"
        P.append(f'''class OpH_{t} {{
public:
    {ty} f = {values[0][0]};
}}

class OpK_{t} {{
public:
    string r;

    constructor({ty} a, {ty} b) {{
        r = OpU::two_{t}(a, b);
    }}
}}

class OpL_{t} : OpK_{t} {{
public:
    constructor({own}{ty} a, {ty} b) : base(a, {second}) {{
    }}
}}

enum OpN_{t} {{
    Two({ty} a, {ty} b),
    None
}}
''')
    U = '''class OpU {
public:
    static bool yes() {
        i64 n = 1;
        return n > 0;
    }

    static i64? someNumber() {
        return 2;
    }

    static string? someText() {
        return OpU::text("ab");
    }

    static i64 long(i64 x) {
        return x;
    }

    static f64 half() {
        return 0.5;
    }

    static (i64, string) third() {
        return (4, "a");
    }

    static string text(string s) {
        return s + "";
    }

    static string name(OpE e) {
        switch (e) {
            case A:
                return "A";
            case B:
                return "B";
            case C:
                return "C";
        }
    }

    static string list(Slice<i64> v) {
        string r = "";
        for (i64 x : v) {
            r = r + x.toString() + ";";
        }
        return r;
    }

    static i64[][] table() {
        i64[][] m = [];
        for (i64 i = 0; i < 8; i++) {
            i64[] row = [];
            for (i64 k = 0; k < 8; k++) {
                row.push(10 * i + k);
            }
            m.push(row);
        }
        return m;
    }

    static i64 add(mut i64 x, i64 y) {
        x = x + y;
        return x;
    }

    static void go(Func<void> f) {
        f();
    }

    static string gen<T>(T a, T b, Func<T, T, string> f) {
        return f(a, b);
    }
'''
    for t, (ty, values, text, _) in OP_TYPES.items():
        U += f'''
    static {ty} set_{t}(mut {ty} x) {{
        x = {values[1][0]};
        return {values[2][0]};
    }}

    static string s_{t}({ty} x) {{
        return {text};
    }}

    static string two_{t}({ty} a, {ty} b) {{
        return OpU::s_{t}(a) + "/" + OpU::s_{t}(b);
    }}

    static string three_{t}({ty} a, {ty} b, {ty} c) {{
        return OpU::two_{t}(a, b) + "/" + OpU::s_{t}(c);
    }}

    string both_{t}({ty} a, {ty} b) {{
        return OpU::two_{t}(a, b);
    }}

    static string en_{t}(OpN_{t} e) {{
        switch (e) {{
            case Two(a, b):
                return OpU::two_{t}(a, b);
            case None:
                return "";
        }}
    }}

    static string tup_{t}(({ty}, {ty}) x) {{
        return OpU::two_{t}(x.0, x.1);
    }}

    static string arr_{t}({ty}[] x) {{
        return OpU::two_{t}(x[0], x[1]);
    }}

    static {ty} run_{t}(Func<{ty}> f) {{
        return f();
    }}

    static i64 zero_{t}({ty} x) {{
        return OpU::s_{t}(x).length > 0 ? 0 : 1;
    }}

    static {ty} first_{t}({ty} x, {ty} y) {{
        return {"copy(x)" if t == "pair" else "x"};
    }}
'''
    P.append(U + "}\n")
    return "\n".join(P)


# table: as for the loans
OP_TABLE = ("operands", op_expected, op_prelude, op_render, op_name)


# ---------------------------------------------------------------------------------------------
# Aborted hand-over (R-9.11): two finished owned values wait for a call, a literal, a `return` or a
# target while a later part is evaluated and throws. What is not handed over is released, the most
# recent value first and before the variables of the block; nothing is released twice, and without an
# exception order and time are those of R-12.11. How the values are used (AB_FORMS) x what they are
# (AB_VALUES) x what fails (AB_FAILS) x where the statement stands (AB_WHERE). Every destructor writes
# ~number into a log, which each case prints. `python combos.py --aborts`.

# value: type, as a parameter, line before (with # for the number), expression, text of its release
AB_VALUES = {
    "new":    ("AbR", "own AbR", "", "new AbR(log, #)", ("~#",)),
    "var":    ("AbR", "own AbR", "AbR a# = new AbR(log, #);", "a#", ("~#",)),
    "result": ("AbR", "own AbR", "", "AbU::make(log, #)", ("~#",)),
    "null":   ("AbR?", "own AbR?", "", "AbU::maybe(log, #)", ("~#",)),
    "mixin":  ("AbM", "own AbM", "", "new AbR(log, #)", ("~#",)),
    "sub":    ("AbR", "own AbR", "", "new AbS(log, #)", ("s", "~#")),
    "shared": ("shared AbR", "shared AbR", "shared AbR a# = new AbR(log, #);", "a#", ("~#",)),
    "fresh":  ("shared AbR", "shared AbR", "", "new AbR(log, #)", ("~#",)),
    "weak":   ("weak AbR", "weak AbR", "shared AbR a# = new AbR(log, #);", "a#", ("~#",)),
    "vector": ("AbR[]", "own AbR[]", "", "[new AbR(log, #), new AbR(log, #+)]", ("~#", "~#+")),
    "array":  ("AbR[2]", "own AbR[2]", "", "[new AbR(log, #), new AbR(log, #+)]", ("~#", "~#+")),
    "tuple":  ("(AbR, AbR)", "own (AbR, AbR)", "", "(new AbR(log, #), new AbR(log, #+))", ("~#+", "~#")),
    "enum":   ("AbE", "own AbE", "", "AbE::Two(new AbR(log, #), new AbR(log, #+))", ("~#+", "~#")),
    "lambda": ("Func<i64>", "own Func<i64>", "AbR a# = new AbR(log, #);", "own () => a#.n", ("~#",)),
}
# what fails: (expression of type i64, text it leaves in the log, exception?)
AB_FAILS = {
    "ok":     ("AbU::fine(log, 1)", "x", False),
    "boom":   ("AbU::boom()", "", True),
    "inner":  ("AbU::own1(new AbR(log, 7), AbU::boom())", "~7", True),
    "temp":   ("AbU::look(new AbR(log, 7), AbU::boom())", "~7", True),
    "std":    ("i64::parse(\"x\")", "", True),
    "callee": ("AbU::fine(log, 2)", "x", True),
}
AB_WHERE = ("plain", "loop", "lambda")
AB_MADE = tuple(v for v in AB_VALUES if not AB_VALUES[v][2])
AB_INSIDE = tuple(v for v in AB_VALUES if v not in ("var", "lambda"))
AB_CALLS = ("static", "method", "virtual", "mixcall", "generic", "ctor", "base", "fvalue", "direct", "cond", "coalesce", "borrow",
            "update", "loopcond")
# how the values are used: (values, lines before, statement, log after a success, log of an exception
# in {X}). {T}: type, {P}: as a parameter, {t}: name of the value, {1}, {3}, {5}, {7}: values, {X}: what
# fails, {F}: its number. In a log X stands for what {X} writes, i for the body of the callee, D1 for the
# release of value 1, T1 for the end of the variable a1, e for the end of the statement, c for `catch`.
AB_ABORT = "X D3 D1 T3 T1 ~9 c"
AB_CALLED = "X i D3 D1 e T3 T1 ~9"
AB_BUILT = "X e D3 D1 T3 T1 ~9"
AB_FORMS = {
    "static":   (AB_VALUES, "", "discard AbU::take_{t}(log, {1}, {3}, {X});", AB_CALLED, AB_ABORT),
    "method":   (AB_VALUES, "AbB u = new AbB();", "discard u.meth_{t}(log, {1}, {3}, {X});", AB_CALLED, AB_ABORT),
    "virtual":  (AB_VALUES, "AbB u = new AbC();", "discard u.virt_{t}(log, {1}, {3}, {X});", AB_CALLED, AB_ABORT),
    "mixcall":  (AB_VALUES, "AbI u = new AbC();", "discard u.virt_{t}(log, {1}, {3}, {X});", AB_CALLED, AB_ABORT),
    "generic":  (AB_VALUES, "", "AbU::gen(log, {1}, {3}, {X});", AB_CALLED, AB_ABORT),
    "ctor":     (AB_VALUES, "", "AbK_{t} k = new AbK_{t}(log, {1}, {3}, {X});", "X i e D3 D1 T3 T1 ~9", AB_ABORT),
    "base":     (AB_VALUES, "", "AbL_{t} k = new AbL_{t}(log, {1}, {3}, {F});", "X i e D3 D1 T3 T1 ~9", AB_ABORT),
    "fvalue":   (AB_VALUES, "Func<shared AbLog, {P}, {P}, i64, void> f = own (shared AbLog l, {P} a, {P} b, i64 c) => { AbU::done(l, c); };",
                 "f(log, {1}, {3}, {X});", AB_CALLED, AB_ABORT),
    "direct":   (AB_VALUES, "", "((shared AbLog l, {P} a, {P} b, i64 c) => { AbU::done(l, c); })(log, {1}, {3}, {X});", AB_CALLED, AB_ABORT),
    "cond":     (AB_MADE, "", "discard AbU::take_{t}(log, AbU::yes() ? {1} : {5}, {3}, {X});", AB_CALLED, AB_ABORT),
    "coalesce": (AB_MADE, "", "discard AbU::take_{t}(log, AbU::none_{t}() ?? {1}, {3}, {X});", AB_CALLED, AB_ABORT),
    "borrow":   (AB_VALUES, "", "discard AbU::mid_{t}(log, {1}, new AbR(log, 8), {3}, {X});", "X i D3 D1 ~8 e T3 T1 ~9", "X D3 ~8 D1 T3 T1 ~9 c"),
    "update":   (AB_INSIDE, "i64 q = 1;", "for (; q > 0; q = AbU::take_{t}(log, {1}, {3}, {X}) - 1) { }", AB_CALLED, AB_ABORT),
    "loopcond": (AB_INSIDE, "", "while (AbU::take_{t}(log, {1}, {3}, {X}) > 1) { }", AB_CALLED, AB_ABORT),
    "variant":  (AB_VALUES, "", "AbN_{t} k = AbN_{t}::Two({1}, {3}, {X});", AB_BUILT, AB_ABORT),
    "tuple":    (AB_VALUES, "", "({T}, {T}, i64) k = ({1}, {3}, {X});", AB_BUILT, AB_ABORT),
    "nested":   (AB_VALUES, "", "(({T}, i64), ({T}, i64)) k = (({1}, 5), ({3}, {X}));", AB_BUILT, AB_ABORT),
    "vector":   (AB_VALUES, "", "({T}, i64)[] k = [({1}, 5), ({3}, {X})];", "X e D1 D3 T3 T1 ~9", AB_ABORT),
    "array":    (AB_VALUES, "", "({T}, i64)[2] k = [({1}, 5), ({3}, {X})];", "X e D1 D3 T3 T1 ~9", AB_ABORT),
    "push":     (AB_VALUES, "({T}, {T}, i64)[] u = [];", "u.push(({1}, {3}, {X}));", "X e T3 T1 D3 D1 ~9", AB_ABORT),
    "argument": (AB_VALUES, "", "discard AbU::all_{t}(({1}, {3}, {X}));", "X D3 D1 e T3 T1 ~9", AB_ABORT),
    "chain":    (AB_INSIDE, "", "var k = Seq::range(0, 1).map((i64 y) => ({1}, {3}, {X})).toVector();", AB_BUILT, AB_ABORT),
    "body":     (AB_INSIDE, "", "discard AbU::call_{t}(() => ({1}, {3}, {X}));", "X D3 D1 e T3 T1 ~9", AB_ABORT),
    # in a method of its own, whose result belongs to a variable of the caller
    "return":   (AB_VALUES, "", "return ({1}, {3}, {X});", "X T3 T1 e D3 D1 ~9", AB_ABORT),
    "finally":  (AB_VALUES, "", "try { return ({1}, {3}, 5); } finally { AbU::see({X}); }", "X T3 T1 e D3 D1 ~9", AB_ABORT),
    # the first target fails, the values have no target yet
    "targets":  (AB_VALUES, "i64[] w = [0, 0, 0]; AbH_{t} h = new AbH_{t}({5}, {7});", "(w[{X}], h.a, h.b) = (5, {1}, {3});",
                 "X D5 D7 e T3 T1 D3 D1 T7 T5 ~9", "X D3 D1 T3 T1 D7 D5 T7 T5 ~9 c"),
    # the second one fails, the first value is already in its target
    "between":  (AB_VALUES, "i64[] w = [0, 0, 0]; AbH_{t} h = new AbH_{t}({5}, {7});", "(h.a, w[{X}], h.b) = ({1}, 5, {3});",
                 "D5 X D7 e T3 T1 D3 D1 T7 T5 ~9", "D5 X D3 T3 T1 D7 D1 T7 T5 ~9 c"),
}


def ab_cases():
    out = []
    for (form, (values, *_)), value, fail, where in itertools.product(AB_FORMS.items(), AB_VALUES, AB_FAILS, AB_WHERE):
        c = {"id": f"ab/{form}/{value}/{fail}/{where}", "form": form, "value": value, "fail": fail, "where": where}
        if value in values and not ab_excluded(c):
            out.append(c)
    return out


def ab_excluded(c):
    # only a call has a body that can throw
    if c["fail"] == "callee" and c["form"] not in AB_CALLS:
        return True
    # these stand in a method of their own
    if c["form"] in ("return", "finally") and c["where"] == "lambda":
        return True
    # the other surroundings only for one failure
    return c["where"] != "plain" and c["fail"] not in ("ok", "boom")


def ab_text(text, i):
    return text.replace("#+", str(i + 1)).replace("#", str(i))


def ab_expected(c):
    """(accepted?, rules one of which has to be named, output)"""
    _, _, _, good, bad = AB_FORMS[c["form"]]
    if c["fail"] == "callee":
        words = ("X i D3 D1 ~8 T3 T1 ~9 c" if c["form"] == "borrow" else "X i D3 D1 T3 T1 ~9 c").split()
    else:
        words = (bad if AB_FAILS[c["fail"]][2] else good).split()
    log = "".join(ab_releases(words, c["value"], AB_FAILS[c["fail"]][1]))
    return True, [], f'{c["id"]} {log * (2 if c["where"] == "loop" else 1)}'


def ab_releases(words, value, fails=""):
    """What the destructors write for the words of AB_FORMS; other words stand for themselves."""
    release = AB_VALUES[value][4]
    log = []
    for k, w in enumerate(words):
        if not re.fullmatch(r"[DT]\d", w):
            log.append(fails if w == "X" else w)
            continue
        i = int(w[1])
        # a shared object ends with its last reference, whether a variable or the value itself has it
        last = not any(x[0] in "DT" and x[1:] == w[1:] for x in words[k + 1:])
        if last if value == "shared" else w[0] == ("T" if value == "weak" else "D"):
            log += [ab_text(x, i) for x in release]
    return log


def ab_name(c):
    return c["id"].replace("/", "_")


def ab_fill(c, text):
    ty, param, _, expr = AB_VALUES[c["value"]][:4]
    for i in (1, 3, 5, 7):
        text = text.replace("{%d}" % i, ab_text(expr, i))
    kinds = list(AB_FAILS)
    return text.replace("{T}", ty).replace("{P}", param).replace("{t}", c["value"]).replace("{X}", AB_FAILS[c["fail"]][0]).replace("{F}", str(kinds.index(c["fail"])))


def ab_render(c):
    """Lines of the case: list of (text, is the line of the operation)."""
    _, before, line = AB_FORMS[c["form"]][:3]
    own = c["form"] in ("return", "finally")
    var = AB_VALUES[c["value"]][2]
    lines = [ab_text(var, i) for i in (5, 7) if var and "{%d}" % i in before]
    lines += [ab_fill(c, before)] * bool(before) + [ab_text(var, i) for i in (1, 3) if var]
    stmt = ab_fill(c, line)
    ind = "        "
    L = [(f"class {ab_name(c)} {{", False), ("public:", False)]
    T = ab_fill(c, "({T}, {T}, i64)")
    if own:
        L += [(f"    static {T} go(shared AbLog log) {{", False)] + [(ind + x, False) for x in lines] + [(ind + stmt, True), ("    }", False)]
        body = ["AbR o = new AbR(log, 9);", f"{T} k = {ab_name(c)}::go(log);", 'log.add("e");']
        body = [(x, i == 1) for i, x in enumerate(body)]
    else:
        body = [("AbR o = new AbR(log, 9);", False)] + [(x, False) for x in lines] + [(stmt, True)]
        body.append(('log.add("e");', False))
    if c["where"] == "lambda":
        body = [("AbU::go(() => {", False)] + [("    " + x, op) for x, op in body] + [("});", False)]
    body = [("try {", False)] + [("    " + x, op) for x, op in body] + [("} catch (Exception x) {", False), ('    log.add("c");', False), ("}", False)]
    if c["where"] == "loop":
        body = [("for (i64 r = 0; r < 2; r++) {", False)] + [("    " + x, op) for x, op in body] + [("}", False)]
    L += [("    static void run() {", False), (ind + "shared AbLog log = new AbLog();", False)]
    L += [(ind + x, op) for x, op in body]
    L += [(f'{ind}print("{c["id"]} " + log.text);', False), ("    }", False), ("}", False)]
    return L


def ab_prelude():
    P = ['''class AbLog {
public:
    string text = "";

    void add(string s) mut {
        text = text + s;
    }
}

mixin AbM {
    i64 number();
}

class AbR {
    import AbM;
    shared AbLog log;
public:
    i64 n;

    constructor(shared AbLog log, i64 n) {
        this.log = log;
        this.n = n;
    }

    destructor() {
        log.add("~" + n.toString());
    }

    i64 number() {
        return n;
    }

    void leave(string s) mut {
        log.add(s);
    }
}

class AbS : AbR {
public:
    constructor(shared AbLog log, i64 n) : base(log, n) {
    }

    destructor() {
        leave("s");
    }
}

enum AbE {
    Two(AbR a, AbR b),
    None
}

class AbX : Exception {
public:
    constructor() : base("x") {
    }
}
''']
    abstract, plain, virt, over, statics = [], [], [], [], []
    for t, (ty, param, *_) in AB_VALUES.items():
        head = f"(shared AbLog log, {param} a, {param} b, i64 c)"
        body = " {\n        return AbU::body(log, c);\n    }\n"
        abstract.append(f"    i64 virt_{t}{head};")
        plain.append(f"    i64 meth_{t}{head}{body}")
        virt.append(f"    virtual i64 virt_{t}{head} {{\n        return 0;\n    }}\n")
        over.append(f"    override i64 virt_{t}{head}{body}")
        statics.append(f'''    static i64 take_{t}{head}{body}
    static i64 mid_{t}(shared AbLog log, {param} a, AbR m, {param} b, i64 c) {{
        return AbU::body(log, c);
    }}

    static ({ty}, {ty}, i64) call_{t}(Func<({ty}, {ty}, i64)> f) {{
        return f();
    }}

    static i64 all_{t}(own ({ty}, {ty}, i64) x) {{
        return x.2;
    }}
''')
        if t in AB_MADE:
            statics.append(f'''    static {ty.removesuffix("?")}? none_{t}() {{
        return null;
    }}
''')
        fields = f"public:\n    {ty} a;\n    {ty} b;\n"
        sets = "        this.a = a;\n        this.b = b;\n        AbU::done(log, c);\n"
        P.append(f'''class AbK_{t} {{
{fields}
    constructor{head} {{
{sets}    }}
}}

class AbL_{t} : AbK_{t} {{
public:
    constructor{head} : base(log, a, b, AbU::fail(log, c)) {{
    }}
}}

class AbH_{t} {{
{fields}
    constructor({param} a, {param} b) {{
        this.a = a;
        this.b = b;
    }}
}}

enum AbN_{t} {{
    Two({ty} a, {ty} b, i64 c),
    None
}}
''')
    fails = "".join(f"            case {k}:\n                return {AB_FAILS[f][0]};\n" for k, f in enumerate(AB_FAILS))
    nl = "\n"
    P.append(f'''mixin AbI {{
{nl.join(abstract)}
}}

class AbB {{
public:
{nl.join(plain + virt)}}}

class AbC : AbB {{
    import AbI;
public:
{nl.join(over)}}}

class AbU {{
public:
    static bool yes() {{
        i64 n = 1;
        return n > 0;
    }}

    static own AbR make(shared AbLog log, i64 n) {{
        return new AbR(log, n);
    }}

    static own AbR? maybe(shared AbLog log, i64 n) {{
        return n > 0 ? new AbR(log, n) : null;
    }}

    static i64 fine(shared AbLog log, i64 n) {{
        log.add("x");
        return n;
    }}

    static i64 boom() {{
        if (AbU::yes()) {{
            throw new AbX();
        }}
        return 0;
    }}

    static i64 own1(own AbR r, i64 n) {{
        return r.n + n;
    }}

    static i64 look(AbR r, i64 n) {{
        return r.n + n;
    }}

    static i64 fail(shared AbLog log, i64 kind) {{
        switch (kind) {{
{fails}            default:
                return 0;
        }}
    }}

    static void done(shared AbLog log, i64 c) {{
        log.add("i");
        if (c == 2) {{
            throw new AbX();
        }}
    }}

    static i64 body(shared AbLog log, i64 c) {{
        AbU::done(log, c);
        return c;
    }}

    static void see(i64 n) {{
    }}

    static void go(Func<void> f) {{
        f();
    }}

    static void gen<T>(shared AbLog log, own T a, own T b, i64 c) {{
        AbU::done(log, c);
    }}

{nl.join(statics)}}}
''')
    return "\n".join(P)


# table: as for the loans
AB_TABLE = ("aborts", ab_expected, ab_prelude, ab_render, ab_name)


# ---------------------------------------------------------------------------------------------
# Results `ref T` whose type parameter is a shared reference (R-5.24): `ref` names no kind of
# ownership, so only a type parameter leads to a borrow on the slot of a `shared Box`. Where P comes
# from (RS_ORIGINS) x how it is written (RS_FORMS: alone, in parentheses, on a side of a choice, behind
# `?.`) x the other side of the choice (RS_OTHERS) x what uses it (RS_USES) x what the second operand of
# the same statement, or the statement after a binding, reads or changes (RS_SECONDS). Verdict and
# output come from fr-model/places/results.py. Every accepted case prints what the use yields, the
# object that P starts with, the one that its reference points to afterwards, the one of the other side
# and the counter of the base variable. `python combos.py --results`.

# origin: (declarations, the same with T = `shared RsB?` for `??` and `?.`, P, object behind the
# reference afterwards, counter)
RS_ORIGINS = {
    "get":   ("RsH<shared RsB> h = new RsH<shared RsB>(a);", "RsH<shared RsB?> h = new RsH<shared RsB?>(a);", "h.get()", "h.v", "h.k"),
    "turn":  ("RsH<shared RsB> h = new RsH<shared RsB>(a);", "RsH<shared RsB?> h = new RsH<shared RsB?>(a);", "h.turn()", "h.v", "h.k"),
    "at":    ("RsH<shared RsB> h = new RsH<shared RsB>(a);", "RsH<shared RsB?> h = new RsH<shared RsB?>(a);", "h.at()", "h.v", "h.k"),
    "first": ("RsR<shared RsB> h = new RsR<shared RsB>(a);", "RsR<shared RsB?> h = new RsR<shared RsB?>(a);", "h.first()", "h.v[0]", "h.k"),
    "chain": ("RsH<RsH<shared RsB>> h = new RsH<RsH<shared RsB>>(new RsH<shared RsB>(a));",
              "RsH<RsH<shared RsB?>> h = new RsH<RsH<shared RsB?>>(new RsH<shared RsB?>(a));", "h.get().get()", "h.v.v", "h.k"),
    # for comparison: a value of type `shared T`, a variable, a bound result
    "value": ("RsV h = new RsV(a);", "RsN h = new RsN(a);", "h.both()", "h.v", "h.k"),
    "var":   ("shared RsB s = a;", "shared RsB? s = RsU::some(a);", "s", "s", "0"),
    "bound": ("RsH<shared RsB> h = new RsH<shared RsB>(a);", None, "b", "h.v", "h.k"),
    "boundmut": ("RsH<shared RsB> h = new RsH<shared RsB>(a);", None, "b", "h.v", "h.k"),
}
RS_BOUND = {"bound": "ref RsB b = h.get();", "boundmut": "ref mut RsB b = mut h.at();"}

RS_FORMS = {
    "direct":  "{P}",
    "paren":   "({P})",
    "left":    "(RsU::yes() ? {P} : {X})",
    "right":   "(RsU::no() ? {X} : {P})",
    "other":   "(RsU::yes() ? {X} : {P})",
    "coleft":  "({P} ?? {X})",
    "coright": "(e.get() ?? {P})",
    "safe":    "{P}",
}
RS_NULLABLE = ("coleft", "safe")

# other side: (declarations, x, object behind it afterwards, read, change)
RS_OTHERS = {
    "var":     ("shared RsB x = new RsB(20);", "x", "x", "x.n", "RsU::fresh(mut x)"),
    "field":   ("RsF f = new RsF(new RsB(20));", "f.v", "f.v", "f.v.n", "RsU::fresh(mut f.v)"),
    "rofield": ("RsF f = new RsF(new RsB(20)); ref RsF g = f;", "g.v", "f.v", "g.v.n", None),
    "elem":    ("shared RsB[] w = [new RsB(20)];", "w[0]", "w[0]", "w[0].n", "RsU::fresh(mut w[0])"),
    "result":  ("RsH<shared RsB> m = new RsH<shared RsB>(new RsB(20));", "m.get()", "m.v", "m.k", "m.touch()"),
}

# use: lines with {P} = the path, {S} = the second operand; r is the number that the case prints. The
# uses that bind a name have two lines, the second operand stands in the second one
RS_USES = {
    "bump":      ("{P}.bump();",),
    "next":      ("r = {P}.next() + {S};",),
    "add":       ("r = {P}.add({S});",),
    "step":      ("r = {P}.step() + {S};",),
    "stepbind":  ("ref i64 q = {P}.step();", "r = q + {S};"),
    "slotarg":   ("r = RsU::set(mut {P}.slot(), {S});",),
    "slotrepl":  ("r = replace(mut {P}.slot(), {S});",),
    "slotbind":  ("ref i64 q = {P}.slot();", "r = q + {S};"),
    "slotbindmut": ("ref mut i64 q = mut {P}.slot();", "q = 6; r = q + {S};"),
    "menext":    ("r = {P}.me().next() + {S};",),
    "meset":     ("{P}.me().n = {S};",),
    "mebind":    ("ref RsB q = {P}.me();", "r = q.n + {S};"),
    "mebindmut": ("ref mut RsB q = mut {P}.me();", "q.bump(); r = q.n + {S};"),
    "memove":    ("RsB q = {P}.me();",),
    "meshare":   ("shared RsB q = {P}.me();",),
    "move":      ("RsB q = {P};",),
    "share":     ("shared RsB q = {P};", "r = q.next();"),
    "fset":      ("{P}.n = {S};",),
    "fadd":      ("{P}.n += {S};",),
    "finc":      ("{P}.n++;",),
    "frepl":     ("r = replace(mut {P}.n, {S});",),
    "farg":      ("r = RsU::set(mut {P}.n, {S});",),
    "fbind":     ("ref i64 q = {P}.n;", "r = q + {S};"),
    "fbindmut":  ("ref mut i64 q = mut {P}.n;", "q = 6; r = q + {S};"),
    "argobj":    ("r = RsU::incB(mut {P}, {S});",),
    "argref":    ("r = RsU::incR(mut {P}, {S});",),
    "bind":      ("ref RsB q = {P};", "r = q.n + {S};"),
    "bindmut":   ("ref mut RsB q = mut {P};", "q.bump(); r = q.n + {S};"),
    "repl":      ("shared RsB q = replace(mut {P}, new RsB(7));", "r = q.n;"),
    "assign":    ("{P} = new RsB(7);",),
    "peek":      ("r = {P}.peek() + {S};",),
    "look":      ("r = {P}.look() + {S};",),
    "lookbind":  ("ref i64 q = {P}.look();", "r = q + {S};"),
    "argro":     ("r = RsU::see({P}, {S});",),
    "read":      ("r = {P}.n + {S};",),
}
# the same behind `?.`: P is nullable
RS_SAFE_USES = {
    "bump":      ("{P}?.bump();",),
    "next":      ("r = ({P}?.next() ?? 0) + {S};",),
    "add":       ("r = {P}?.add({S}) ?? 0;",),
    "step":      ("r = ({P}?.step() ?? 0) + {S};",),
    "stepbind":  ("ref i64? q = {P}?.step();", "r = (q ?? 0) + {S};"),
    "slotarg":   ("r = RsU::set(mut {P}?.slot(), {S});",),
    "slotbindmut": ("ref mut i64 q = mut {P}?.slot();", "q = 6; r = q + {S};"),
    "menext":    ("r = ({P}?.me().next() ?? 0) + {S};",),
    "fset":      ("{P}?.n = {S};",),
    "frepl":     ("r = replace(mut {P}?.n, {S});",),
    "farg":      ("r = RsU::set(mut {P}?.n, {S});",),
    "fbind":     ("ref i64? q = {P}?.n;", "r = (q ?? 0) + {S};"),
    "fbindmut":  ("ref mut i64 q = mut {P}?.n;", "q = 6; r = q + {S};"),
    "peek":      ("r = ({P}?.peek() ?? 0) + {S};",),
    "look":      ("r = ({P}?.look() ?? 0) + {S};",),
    "lookbind":  ("ref i64? q = {P}?.look();", "r = (q ?? 0) + {S};"),
    "read":      ("r = ({P}?.n ?? 0) + {S};",),
}
RS_SECONDS = {"none": "nothing", "readh": "reads the base of P", "changeh": "changes the base of P",
              "readx": "reads the other side", "changex": "changes the other side"}

RS_PRELUDE = '''class RsB {
public:
    i64 n;
    constructor(i64 n) { this.n = n; }
    void bump() mut { n++; }
    i64 next() mut { n++; return n; }
    i64 add(i64 d) mut { n += d; return n; }
    i64 peek() { return n; }
    ref i64 look() { return n; }
    ref i64 step() mut { n++; return n; }
    ref mut i64 slot() mut { return mut n; }
    ref mut RsB me() mut { return mut this; }
}

class RsH<T> {
public:
    T v;
    i64 k = 1;
    constructor(own T v) { this.v = v; }
    ref T get() { return v; }
    ref T turn() mut { return v; }
    ref mut T at() mut { return mut v; }
    i64 touch() mut { k++; return k; }
}

class RsR<T> {
public:
    T[] v = [];
    i64 k = 1;
    constructor(own T x) { v.push(x); }
    ref T first() { return v[0]; }
    i64 touch() mut { k++; return k; }
}

class RsF { public: shared RsB v; constructor(shared RsB v) { this.v = v; } }

class RsV {
public:
    shared RsB v;
    i64 k = 1;
    constructor(shared RsB v) { this.v = v; }
    shared RsB both() { return v; }
    i64 touch() mut { k++; return k; }
}

class RsN {
public:
    shared RsB? v;
    i64 k = 1;
    constructor(shared RsB? v) { this.v = v; }
    shared RsB? both() { return v; }
    i64 touch() mut { k++; return k; }
}

class RsU {
public:
    static bool yes() { return true; }
    static bool no() { return false; }
    static shared RsB? some(shared RsB b) { return b; }
    static i64 fresh(mut shared RsB x) { x = new RsB(40); return x.n; }
    static i64 freshN(mut shared RsB? x) { x = new RsB(40); return 40; }
    static i64 set(mut i64 x, i64 d) { x = d; return d; }
    static i64 incB(mut RsB b, i64 d) { b.n += d; return b.n; }
    static i64 incR(mut shared RsB b, i64 d) { b = new RsB(b.n + d); return b.n; }
    static i64 see(RsB b, i64 d) { return b.n + d; }
}
'''


def rs_model():
    fr = os.path.join(ROOT, "fr-model")
    if fr not in sys.path:
        sys.path.insert(0, fr)
    import places.results
    return places.results


def rs_excluded(c):
    origin, form, other, use, second = (c[k] for k in ("origin", "form", "other", "use", "second"))
    choice = "{X}" in RS_FORMS[form]
    if (other != "-") != choice:
        return "die andere Seite gibt es nur bei einer Auswahl"
    if other not in ("-", "var") and (form != "left" or origin != "get"):
        return "die Art der anderen Seite hängt nicht von Form und Herkunft ab; geprüft an `left` mit `get`"
    if origin in RS_BOUND and form not in ("direct", "paren"):
        return "die gebundene Variable hat den Typ `Box` und nicht `shared Box`: eine Frage von R-8.9"
    if form == "safe" and use not in RS_SAFE_USES:
        return "die Verwendung geht nicht durch `?.`"
    if form not in ("direct", "paren", "safe") and use == "assign":
        return "eine Auswahl als Ziel lehnt schon die Grammatik ab"
    if second != "none":
        if "{S}" not in "".join((RS_SAFE_USES if form == "safe" else RS_USES)[use]):
            return "die Verwendung hat keinen zweiten Operanden"
        if second in ("readx", "changex") and not choice and form != "coright":
            return "es gibt keine andere Seite"
        if second == "changex" and other == "rofield":
            return "die andere Seite ist nur lesbar"
        if use == "fbind" and (choice or form == "coright"):
            return "was eine lesende Bindung unter einer Auswahl geteilter Werte leiht, sagt R-5.24/m nicht"
    return None


def rs_all_cases():
    for origin in RS_ORIGINS:
        for form in RS_FORMS:
            for other in ("-",) + tuple(RS_OTHERS):
                for use in RS_USES:
                    for second in RS_SECONDS:
                        c = {"origin": origin, "form": form, "other": other, "use": use, "second": second}
                        c["id"] = f"rs/{origin}/{form}/{other}/{use}/{second}"
                        yield c


def rs_cases():
    return [c for c in rs_all_cases() if not rs_excluded(c)]


def rs_expected(c):
    """(accepted?, rules one of which has to be named, output)"""
    v = rs_model().judge(c)
    return v["verdict"] == "ok", v.get("rules", []), " ".join([c["id"]] + [str(x) for x in v.get("output", [])])


def rs_name(c):
    return "rs_" + c["id"][3:].replace("-", "none").replace("/", "_")


def rs_render(c):
    """Lines of the case: list of (text, is the line of the operation)."""
    origin, form, other, use = c["origin"], c["form"], c["other"], c["use"]
    plain, nullable, p, after, counter = RS_ORIGINS[origin]
    nl = form in RS_NULLABLE
    xdecl, x, xafter, xread, xchange = RS_OTHERS.get(other, ("", "", None, "", ""))
    if form == "coright":
        xdecl, xafter, xread, xchange = "RsH<shared RsB?> e = new RsH<shared RsB?>(null);", None, "e.k", "e.touch()"
    path = RS_FORMS[form].replace("{P}", p).replace("{X}", x)
    base = "s" if origin == "var" else "h"
    second = {"none": "5", "readx": xread, "changex": xchange,
              "readh": ("(s?.n ?? 0)" if nl else "s.n") if base == "s" else "h.k",
              "changeh": ("RsU::freshN(mut s)" if nl else "RsU::fresh(mut s)") if base == "s" else "h.touch()"}[c["second"]]
    L = [(f"class {rs_name(c)} {{", False), ("public:", False), ("    static void run() {", False)]
    ind = "        "
    L.append((ind + "shared RsB a = new RsB(10);", False))
    L.append((ind + (nullable if nl else plain), False))
    if xdecl:
        L.append((ind + xdecl, False))
    L.append((ind + "i64 r = 0;", False))
    L.append((ind + "{", False))
    if origin in RS_BOUND:
        L.append((f"{ind}    {RS_BOUND[origin]}", False))
    for line in (RS_SAFE_USES if form == "safe" else RS_USES)[use]:
        L.append((f"{ind}    " + line.replace("{P}", path).replace("{S}", second), True))
    L.append((ind + "}", False))
    now = f"(({after})?.n ?? 0)" if nl else f"{after}.n"
    L.append((f'{ind}print($"{c["id"]} {{r}} {{a.n}} {{{now}}} {{{xafter + ".n" if xafter else "0"}}} {{{counter}}}");', False))
    L += [("    }", False), ("}", False)]
    return L


RS_TABLE = ("results", rs_expected, lambda: RS_PRELUDE, rs_render, rs_name)


# ---------------------------------------------------------------------------------------------
# A choice as a value that is kept or written to (F-43, F-44, F-45). `c ? x : y` and `x ?? y` have the type
# `shared T` as soon as one side has it (R-8.9), but the value of an own side is counted by no
# reference. First side (CH_SIDES) x second side x form of the choice (CH_FORMS) x use (CH_USES). The
# model knows of a side whether it is own, whether it is a place that a value can be moved out of,
# and whether it is writable; of a use what it does with the choice:
#   down   a downcast that is kept: an error as soon as one side is own (R-4.23)
#   lend   a downcast that is only lent: always accepted, and an own object stays with its holder
#   keep   the choice itself is kept: every own side is moved from (R-5.3) and becomes shared (V-9). The
#          uses keep_literal and keep_tuple take their type from the choice: with two own sides they own
#          the object, and no reference can be taken from them. A regular lambda only borrows what it
#          captures (R-10.7)
#   weak   the choice becomes a weak reference, which no own side can (R-4.41). With two shared sides it
#          refers to the chosen object while a holder lives and does not keep it (100 is added if it does)
#   write  an element of a tuple below the choice is a target: only if both sides are shared (R-8.19)
#   inner  a field of the object in that tuple: writable wherever both sides are
#   read   the element is read
# Every accepted case prints what the use yields, after all holders but the one that keeps it have let
# go; then what stands in the places of both sides (0: the side is no place, or its value was moved),
# and how many objects still live once everything is gone. `python combos.py --choices`.

# side: (own?, {type of the value: declaration, expression, expression that reads the number of the
# place, declaration for a side that may be null, its expression}). {V}: the variables of side 1 are a1,
# h1, …, those of side 2 a2, h2, …; {i}: its number (1 or 2); {T}: the type of the value
CH_SIDES = {
    "var":    (True, "{T} a{V} = ChU::make{K}({i}, c);", "a{V}", "a{V}"),
    "field":  (True, "ChH{K} h{V} = new ChH{K}({i}, c);", "h{V}.mine", "h{V}.mine"),
    "call":   (True, "", "ChU::make{K}({i}, c)", None),
    "param":  (True, "", "p{V}", "p{V}"),
    "svar":   (False, "shared {T} s{V} = ChU::make{K}({i}, c);", "s{V}", "s{V}"),
    "sfield": (False, "ChH{K} g{V} = new ChH{K}({i}, c);", "g{V}.held", "g{V}.held"),
    "selem":  (False, "shared {T}[] w{V} = [ChU::make{K}({i}, c)];", "w{V}[0]", "w{V}[0]"),
    "scall":  (False, "shared {T} t{V} = ChU::make{K}({i}, c);", "ChU::both{K}(t{V})", "t{V}"),
}
# the sides that every form is combined with; the others stand only in the form "first"
CH_MAIN = ("var", "call", "svar", "sfield")
# the same behind `??`: a side that may be null
CH_NULLABLE = {
    "var":    ("{T}? a{V} = ChU::maybe{K}({i}, c);", "a{V}", "a{V}"),
    "call":   ("", "ChU::maybe{K}({i}, c)", None),
    "svar":   ("shared {T}? s{V} = ChU::maybe{K}({i}, c);", "s{V}", "s{V}"),
    "sfield": ("ChN{K} g{V} = new ChN{K}({i}, c);", "g{V}.held", "g{V}.held"),
}
# form: (expression, side from which the value comes, is the first side null?)
CH_FORMS = {
    "first":    ("(ChU::yes() ? {A} : {B})", 1, None),
    "second":   ("(ChU::no() ? {A} : {B})", 2, None),
    "nested":   ("(ChU::no() ? {B} : (ChU::yes() ? {A} : {B}))", 1, None),
    "coalesce": ("({A} ?? {B})", 1, False),
    "fallback": ("({A} ?? {B})", 2, True),
}
# use: (what it does, statements with {C} = the choice, expression for the result)
CH_USES = {
    "decl":     ("down", "shared ChD? r = {C} as ChD;", "r?.n ?? 0"),
    "var":      ("down", "var r = {C} as ChD;", "r?.n ?? 0"),
    "assign":   ("down", "shared ChD? r = null; r = {C} as ChD;", "r?.n ?? 0"),
    "arg":      ("down", "shared ChD? r = ChU::pass({C} as ChD);", "r?.n ?? 0"),
    "ctor":     ("down", "ChK r = new ChK({C} as ChD);", "r.d?.n ?? 0"),
    "field":    ("down", "ChK r = new ChK(null); r.d = {C} as ChD;", "r.d?.n ?? 0"),
    "replace":  ("down", "ChK r = new ChK(null); discard replace(mut r.d, {C} as ChD);", "r.d?.n ?? 0"),
    "vector":   ("down", "shared ChD?[] r = [{C} as ChD];", "r[0]?.n ?? 0"),
    "push":     ("down", "shared ChD?[] r = []; r.push({C} as ChD);", "r[0]?.n ?? 0"),
    "tuple":    ("down", "(shared ChD?, i64) r = ({C} as ChD, 1);", "r.0?.n ?? 0"),
    "data":     ("down", "ChE r = ChE::D({C} as ChD);", "ChU::num(r)"),
    "generic":  ("down", "ChG<shared ChD?> r = new ChG<shared ChD?>({C} as ChD);", "r.v?.n ?? 0"),
    "lambda":   ("down", "shared ChD? r = ChU::run(() => {C} as ChD);", "r?.n ?? 0"),
    "return":   ("down", "shared ChD? r = ChU::run(() => { return {C} as ChD; });", "r?.n ?? 0"),
    "orelse":   ("down", "shared ChD r = ({C} as ChD) ?? new ChD(9, c);", "r.n"),
    "twice":    ("down", "shared ChM m = new ChM(9, c); shared ChD? r = (({C} as ChM) ?? m) as ChD;", "r?.n ?? 0"),
    "weak":     ("down", "weak ChD? w = {C} as ChD; shared ChD? r = w?.lock();", "r?.n ?? 0"),
    "look":     ("lend", "i64 r = ChU::look({C} as ChD);", "r"),
    "safe":     ("lend", "i64 r = ({C} as ChD)?.n ?? 0;", "r"),
    "other":    ("lend", "i64 r = ({C} as ChO) == null ? 0 : 1;", "r"),
    "step":     ("keep", "shared ChB t = {C}; shared ChD? r = t as ChD;", "r?.n ?? 0"),
    "whole":    ("keep", "shared ChB r = {C};", "r.n"),
    "keep_assign":   ("keep", "shared ChB? r = null; r = {C};", "r?.n ?? 0"),
    "keep_arg":      ("keep", "shared ChB r = ChU::botho({C});", "r.n"),
    "keep_func":     ("keep", "Func<shared ChB, shared ChB> f = own (shared ChB x) => x; shared ChB r = f({C});", "r.n"),
    "keep_member":   ("keep", "ChF f = new ChF(); shared ChB r = f.id({C});", "r.n"),
    "keep_direct":   ("keep", "shared ChB r = ((shared ChB x) => x)({C});", "r.n"),
    "keep_ctor":     ("keep", "ChKb r = new ChKb({C});", "r.d?.n ?? 0"),
    "keep_field":    ("keep", "ChKb r = new ChKb(null); r.d = {C};", "r.d?.n ?? 0"),
    "keep_replace":  ("keep", "shared ChB? r = null; discard replace(mut r, {C});", "r?.n ?? 0"),
    "keep_push":     ("keep", "shared ChB[] r = []; r.push({C});", "r[0].n"),
    "keep_literal":  ("keep", "shared ChB? r = null; { shared ChB q = new ChO(9, c); var v = [{C}, q]; r = v[0]; }", "r?.n ?? 0"),
    "keep_tuple":    ("keep", "shared ChB? r = null; { var v = ({C}, 1); r = v.0; }", "r?.n ?? 0"),
    "keep_data":     ("keep", "ChEb r = ChEb::D({C});", "ChU::numb(r)"),
    "keep_generic":  ("keep", "ChG<shared ChB> r = new ChG<shared ChB>({C});", "r.v.n"),
    "keep_lambda":   ("keep", "shared ChB r = ChU::runb(() => {C});", "r.n"),
    "keep_parts":    ("keep", "i64 k = 0; shared ChB? r = null; (r, k) = ({C}, 1);", "r?.n ?? 0"),
    "weak_var":      ("weak", "weak ChB w = {C}; i64 r = ChU::seen(w);", "r + ChU::kept(w)"),
    "weak_assign":   ("weak", "weak ChB? w = null; w = {C}; i64 r = ChU::seen(w);", "r + ChU::kept(w)"),
    "weak_arg":      ("weak", "i64 r = ChU::seen({C});", "r"),
    "weak_func":     ("weak", "Func<weak ChB, i64> f = own (weak ChB x) => ChU::seen(x); i64 r = f({C});", "r"),
    "weak_direct":   ("weak", "i64 r = ((weak ChB x) => ChU::seen(x))({C});", "r"),
    "weak_ctor":     ("weak", "ChW w = new ChW({C}); i64 r = ChU::seen(w.d);", "r + ChU::kept(w.d)"),
    "weak_field":    ("weak", "ChW w = new ChW(null); w.d = {C}; i64 r = ChU::seen(w.d);", "r + ChU::kept(w.d)"),
    "weak_replace":  ("weak", "weak ChB? w = null; discard replace(mut w, {C}); i64 r = ChU::seen(w);", "r + ChU::kept(w)"),
    "weak_vector":   ("weak", "weak ChB[] w = [{C}]; i64 r = ChU::seen(w[0]);", "r + ChU::kept(w[0])"),
    "weak_push":     ("weak", "weak ChB[] w = []; w.push({C}); i64 r = ChU::seen(w[0]);", "r + ChU::kept(w[0])"),
    "weak_tuple":    ("weak", "(weak ChB, i64) w = ({C}, 1); i64 r = ChU::seen(w.0);", "r + ChU::kept(w.0)"),
    "weak_data":     ("weak", "i64 r = ChU::seenw(ChEw::D({C}));", "r"),
    "weak_generic":  ("weak", "ChG<weak ChB> w = new ChG<weak ChB>({C}); i64 r = ChU::seen(w.v);", "r + ChU::kept(w.v)"),
    "weak_lambda":   ("weak", "weak ChB w = ChU::runw(() => {C}); i64 r = ChU::seen(w);", "r + ChU::kept(w)"),
    "weak_return":   ("weak", "weak ChB w = ChU::runw(() => { return {C}; }); i64 r = ChU::seen(w);", "r + ChU::kept(w)"),
    "weak_parts":    ("weak", "i64 k = 0; weak ChB? w = null; (w, k) = ({C}, 1); i64 r = ChU::seen(w);", "r + ChU::kept(w)"),
    "set":      ("write", "i64 r = 0; {C}.1 = 7;", "r"),
    "add":      ("write", "i64 r = 0; {C}.1 += 7;", "r"),
    "inc":      ("write", "i64 r = {C}.1++;", "r"),
    "mutarg":   ("write", "i64 r = ChU::bump(mut {C}.1);", "r"),
    "repl":     ("write", "i64 r = replace(mut {C}.1, 7);", "r"),
    "parts":    ("write", "i64 r = 0; ({C}.1, r) = (7, 1);", "r"),
    "object":   ("write", "i64 r = 0; {C}.0 = new ChD(7, c);", "r"),
    "inner":    ("inner", "i64 r = 0; {C}.0.n = 7;", "r"),
    "read":     ("read", "i64 r = {C}.1;", "r"),
}
# what the uses of a tuple yield, and what stands in it afterwards: (result, number of the object, element)
# from the number i of the chosen side
CH_WRITTEN = {
    "set": lambda i: (0, i, 7), "add": lambda i: (0, i, i + 7), "inc": lambda i: (i, i, i + 1), "mutarg": lambda i: (i + 100, i, i + 100),
    "repl": lambda i: (i, i, 7), "parts": lambda i: (1, i, 7), "object": lambda i: (0, 7, i), "inner": lambda i: (0, 7, i),
    "read": lambda i: (i, i, i),
}

CH_PRELUDE = '''class ChC { public: i64 live = 0; }

class ChB {
public:
    i64 n;
    shared ChC c;
    constructor(i64 n, shared ChC c) {
        this.n = n;
        this.c = c;
        c.live++;
    }
    destructor() { c.live--; }
}
class ChM : ChB { public: constructor(i64 n, shared ChC c) : base(n, c) { } }
class ChD : ChM { public: constructor(i64 n, shared ChC c) : base(n, c) { } }
class ChO : ChB { public: constructor(i64 n, shared ChC c) : base(n, c) { } }

class ChK { public: shared ChD? d; constructor(shared ChD? d) { this.d = d; } }
class ChG<T> { public: T v; constructor(own T v) { this.v = v; } }
enum ChE { N, D(shared ChD? d) }
class ChKb { public: shared ChB? d; constructor(shared ChB? d) { this.d = d; } }
class ChF { public: Func<shared ChB, shared ChB> id = own (shared ChB x) => x; }
enum ChEb { N, D(shared ChB d) }
class ChW { public: weak ChB? d; constructor(weak ChB? d) { this.d = d; } }
enum ChEw { N, D(weak ChB d) }

class ChHo {
public:
    ChB mine;
    shared ChB held;
    constructor(i64 i, shared ChC c) {
        mine = new ChD(i, c);
        held = new ChD(i, c);
    }
}
class ChHt {
public:
    (ChB, i64) mine;
    shared (ChB, i64) held;
    constructor(i64 i, shared ChC c) {
        mine = (new ChD(i, c), i);
        held = (new ChD(i, c), i);
    }
}
class ChNo { public: shared ChB? held; constructor(i64 i, shared ChC c) { held = ChU::maybeo(i, c); } }
class ChNt { public: shared (ChB, i64)? held; constructor(i64 i, shared ChC c) { held = ChU::maybet(i, c); } }

class ChU {
public:
    static bool yes() { return true; }
    static bool no() { return false; }
    static ChB makeo(i64 i, shared ChC c) { return new ChD(i, c); }
    static (ChB, i64) maket(i64 i, shared ChC c) { return (new ChD(i, c), i); }
    static ChB? maybeo(i64 i, shared ChC c) { return i == 0 ? null : new ChD(i, c); }
    static (ChB, i64)? maybet(i64 i, shared ChC c) { return i == 0 ? null : (new ChD(i, c), i); }
    static shared ChB botho(shared ChB x) { return x; }
    static shared (ChB, i64) botht(shared (ChB, i64) x) { return x; }
    static shared ChD? pass(shared ChD? d) { return d; }
    static shared ChD? run(Func<shared ChD?> f) { return f(); }
    static shared ChB runb(Func<shared ChB> f) { return f(); }
    static i64 look(ChD? d) { return d?.n ?? 0; }
    static i64 num(ChE e) { switch (e) { case D(d): { return d?.n ?? 0; } default: { return 0; } } }
    static i64 numb(ChEb e) { switch (e) { case D(d): { return d.n; } default: { return 0; } } }
    static weak ChB runw(Func<weak ChB> f) { return f(); }
    static i64 seen(weak ChB? w) { return w?.lock()?.n ?? 0; }
    static i64 kept(weak ChB? w) { return w?.lock() == null ? 0 : 100; }
    static i64 seenw(ChEw e) { switch (e) { case D(d): { return ChU::seen(d); } default: { return 0; } } }
    static i64 bump(mut i64 x) { x += 100; return x; }
    static string tup((ChB, i64)? t) { return t == null ? "0/0" : $"{t.0.n}/{t.1}"; }
}
'''


def ch_tuple(c):
    return CH_USES[c["use"]][0] in ("write", "inner", "read")


def ch_side(c, k):
    """(own?, declaration, expression, reading expression or None) of side k (1 or 2)."""
    side = c["first" if k == 1 else "second"]
    null = CH_FORMS[c["form"]][2]
    own = CH_SIDES[side][0]
    parts = CH_NULLABLE[side] if k == 1 and null is not None else CH_SIDES[side][1:]
    number = 0 if k == 1 and null else k
    fill = {"{V}": str(k), "{i}": str(number), "{K}": "t" if ch_tuple(c) else "o", "{T}": "(ChB, i64)" if ch_tuple(c) else "ChB"}
    out = []
    for text in parts:
        for key, value in fill.items():
            text = None if text is None else text.replace(key, value)
        out.append(text)
    return (own, *out)


def ch_excluded(c):
    if c["form"] != "first" and not {c["first"], c["second"]} <= set(CH_MAIN):
        return "die übrigen Seiten hängen nicht von der Form ab; geprüft an `first`"
    return None


def ch_cases():
    out = []
    for first in CH_SIDES:
        for second in CH_SIDES:
            for form in CH_FORMS:
                for use in CH_USES:
                    c = {"first": first, "second": second, "form": form, "use": use}
                    c["id"] = f"ch/{first}/{second}/{form}/{use}"
                    if not ch_excluded(c):
                        out.append(c)
    return out


def ch_expected(c):
    """(accepted?, rules one of which has to be named, output)"""
    does = CH_USES[c["use"]][0]
    sides = [c["first"], c["second"]]
    own = [CH_SIDES[s][0] for s in sides]
    chosen, null = CH_FORMS[c["form"]][1:]
    if does == "down" and any(own):
        return False, ["R-4.23"], ""
    if does == "weak" and any(own):
        # two own sides make an own value as a whole, which a tuple and a lambda report by other rules
        whole = {"weak_tuple": "R-4.34", "weak_parts": "R-4.34", "weak_lambda": "R-10.14"}.get(c["use"]) if all(own) else None
        return False, [whole or "R-4.41"], ""
    if does == "keep" and ("field" in sides or "param" in sides):
        return False, ["R-5.3"], ""
    if c["use"] in ("keep_literal", "keep_tuple") and all(own):
        return False, ["R-5.3"], ""
    if c["use"] == "keep_lambda" and "var" in sides:
        return False, ["R-10.7"], ""
    if does == "write" and any(own):
        return False, ["R-8.19"], ""
    if does == "inner" and "param" in sides:
        return False, ["R-5.13"], ""
    # what stands in the place of each side: its number; 0 without a place, without a value or after a move
    left = [0 if s == "call" or (k == 0 and null) or (does == "keep" and own[k] and s == "var") else k + 1 for k, s in enumerate(sides)]
    if not ch_tuple(c):
        result = 0 if c["use"] == "other" else chosen
        return True, [], f'{c["id"]} {result} {left[0]} {left[1]} 0'
    result, number, element = CH_WRITTEN[c["use"]](chosen)
    seen = [f"{i}/{i}" for i in left]
    if left[chosen - 1]:
        seen[chosen - 1] = f"{number}/{element}"
    return True, [], f'{c["id"]} {result} {seen[0]} {seen[1]} 0'


def ch_name(c):
    return "ch_" + c["id"][3:].replace("/", "_")


def ch_render(c):
    """Lines of the case: list of (text, is the line of the operation)."""
    does, text, result = CH_USES[c["use"]]
    form = CH_FORMS[c["form"]][0]
    tup = ch_tuple(c)
    sides = [ch_side(c, 1), ch_side(c, 2)]
    choice = form.replace("{A}", sides[0][2]).replace("{B}", sides[1][2])
    ty = "(ChB, i64)" if tup else "ChB"
    params = "".join(f", {ty} p{k}" for k in (1, 2) if c["first" if k == 1 else "second"] == "param")
    args = "".join(f", ChU::make{'t' if tup else 'o'}({k}, c)" for k in (1, 2) if f"p{k}" in params)
    L = [(f"class {ch_name(c)} {{", False), ("public:", False), (f"    static string use(shared ChC c{params}) {{", False)]
    ind = "        "
    for k in (0, 1):
        if sides[k][1]:
            L.append((ind + sides[k][1], False))
    L.append((ind + text.replace("{C}", choice), True))
    # what stands in the places now; then every shared holder lets go of its object, so that a result
    # that no reference counts would be read after its end
    seen = []
    for k, s in enumerate((c["first"], c["second"])):
        _, _, _, place = sides[k]
        moved = does in ("keep", "weak") and s == "var"
        if place is None or moved:
            seen.append('"0/0"' if tup else '"0"')
        elif tup:
            seen.append(f"ChU::tup({place})")
        else:
            nullable = k == 0 and CH_FORMS[c["form"]][2] is not None
            seen.append(f"({place}?.n ?? 0).toString()" if nullable else f"{place}.n.toString()")
    L.append((f'{ind}string seen = {seen[0]} + " " + {seen[1]};', False))
    if not tup:
        for k, s in enumerate((c["first"], c["second"]), 1):
            holder = {"svar": f"s{k}", "sfield": f"g{k}.held", "selem": f"w{k}[0]", "scall": f"t{k}"}.get(s)
            if holder:
                L.append((f"{ind}{holder} = new ChO(8, c);", False))
    L.append((f'{ind}return ({result}).toString() + " " + seen;', False))
    L += [("    }", False), ("", False), ("    static void run() {", False),
          (f"{ind}shared ChC c = new ChC();", False),
          (f"{ind}string got = use(c{args});", False),
          (f'{ind}print("{c["id"]} " + got + " " + c.live.toString());', False),
          ("    }", False), ("}", False)]
    return L


CH_TABLE = ("choices", ch_expected, lambda: CH_PRELUDE, ch_render, ch_name)


# ---------------------------------------------------------------------------------------------
# M68: values for another thread (R-16.7 to R-16.10). The cases and their programs are in
# fr-model/transfer/table.py, the verdicts in fr-model/transfer/model.py. Only the checkers decide here,
# so there is no runtime part.

TF_NAMED = re.compile(r": (\w+) (?:is derived from|imports) \w+ and is not transferable")


def tf_cases(part, only=None):
    from transfer import table
    cases = table.all_cases()[0]
    if part == "push":
        cases = table.selection(cases, random.Random(68))
    if only:
        rx = re.compile(only)
        cases = [c for c in cases if rx.search(table.case_id(c))]
    return cases


def tf_program(groups):
    """(program text, {line: case id}, {case id: number of its family in the program})"""
    from transfer import table
    p, asked = table.program([c for g in groups for c in g])
    text, at = table.text(p, asked)
    return text, {line: table.case_id(c) for line, c in at.items()}, \
        {table.case_id(c): name[1:].split("x")[0] for c, name, _ in asked}


def tf_check(tools, impls, cases, work, jobs, size=12):
    """deviations as (case id, impl, message), number of cases the model accepts"""
    from transfer import table
    os.makedirs(work, exist_ok=True)
    groups = tools.order(table.families(cases))
    want, files = {}, []
    with concurrent.futures.ProcessPoolExecutor(jobs) as ex:
        for some in ex.map(table.verdicts, list(chunks(groups, 16))):
            want.update(some)
    for k, part in enumerate(chunks(groups, size)):
        text, at, number = tf_program(part)
        path = os.path.join(work, f"transfer_{k:04d}.cres")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        files.append((path, at, number))

    def one(impl, path, at, number):
        if tools.found.is_set():
            return []
        errs, code, out = tools.static(impl, path)
        if code != 0 and not errs:
            return tools.note([(cid, impl, "crash: " + out.strip()[-300:]) for cid in at.values()])
        found, got = [], {}
        for line, rules, msg in errs:
            if line in at:
                got.setdefault(at[line], []).append((rules, msg))
            else:
                found.append((f"line {line}", impl, f"error outside the cases in {os.path.basename(path)}: {rules} {msg}"))
        for cid in at.values():
            ok, rule, name, why = want[cid]
            mine = got.get(cid, [])
            text = "; ".join(f"[{', '.join(rules)}] {msg}" for rules, msg in mine)
            if ok or not mine:
                if ok == bool(mine):
                    found.append((cid, impl, f"{'rejected' if mine else 'accepted'}, model: {why}. {text}"))
                continue
            named = TF_NAMED.search(mine[0][1])
            named = named and named.group(1)
            if len(mine) > 1 or mine[0][0] != [rule]:
                found.append((cid, impl, f"model: one error [{rule}]. {text}"))
            elif named != (name and name + number[cid]):
                found.append((cid, impl, f"model: names {name}. {text}"))
        return tools.note(found)

    deviations = []
    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        for fu in [ex.submit(one, impl, *f) for f in files for impl in impls]:
            deviations += fu.result()
    return deviations, sum(1 for v in want.values() if v[0])


def tf_main(a):
    from transfer import table
    cases = tf_cases(a.part, a.only or (a.show and "^" + re.escape(a.show) + "$"))
    if a.stats:
        out = table.all_cases()[1]
        print(f"{len(cases)} transfer cases in {len(table.families(cases))} families: "
              + ", ".join(f"{len(v)} {n}" for n, v in table.DIMENSIONS))
        for why, n in sorted(out.items(), key=lambda x: -x[1]):
            print(f"  {n:6d} excluded: {why}")
        want = table.verdicts(table.families(cases))
        print(f"model: accepted {sum(v[0] for v in want.values())}, rejected {sum(not v[0] for v in want.values())}")
        return 0
    if not cases:
        tool_error("no such case")
    if a.show:
        print(tf_program([cases])[0])
        ok, rule, name, why = table.verdicts([cases])[a.show]
        print("model:", ("accepted" if ok else f"rejected with {rule}" + (f", names {name}" if name else "")) + f" ({why})")
        return 0
    impls = [i for i in a.impls.split(",") if i in ("cresc", "crescc")]
    a.impls = ",".join(impls)
    tools = Tools(a)
    work = a.keep or tempfile.mkdtemp(prefix="combos_")
    deviations, accepted = tf_check(tools, impls, cases, work, a.jobs)
    print(f"transfer: {len(cases)} cases, {accepted} accepted by the model, in {', '.join(impls)}, {len(deviations)} deviations")
    lines = [f"{cid} [{impl}] {msg}" for cid, impl, msg in deviations]
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + ("\n" if lines else ""))
    for ln in lines[:200]:
        print(ln)
    if not a.keep:
        shutil.rmtree(work, ignore_errors=True)
    return 1 if deviations else 0


# ---------------------------------------------------------------------------------------------
# M69: overload resolution and type inference (R-4.44, R-7.16, R-7.17, R-7.28, R-10.18). The cases and their
# programs are in fr-model/calls/table.py, the verdicts in fr-model/calls/model.py. A checker names variant and T by
# itself: the result of each call goes to a variable of a class that nothing converts to.

CL_NEVER = re.compile(r"^(.*) is incompatible with Never$")
CL_LINE = re.compile(r"^(\S+/\S+/\S+) (.*)$")


def cl_cases(part, only=None):
    from calls import table
    cases = [c for cs in table.all_cases(part).values() for c in cs]
    if only:
        rx = re.compile(only)
        cases = [c for c in cases if rx.search(c.id)]
    return cases


def cl_program(cases, reverse=True):
    """(program text, {line of the call: (case id, order of the variants)})"""
    from calls import table
    p = table.Program()
    for c in cases:
        p.add(c)
    for c in cases:
        if reverse and len(c.variants) > 1:
            p.add(c, True)
    return p.text()


def cl_deviations(cases, want, impl, got):
    """[(case id, impl, message)] for what a checker found: {(case id, order): [(rules, text)]}"""
    from calls import model
    found = []
    for c in cases:
        m, seen = want[c.id], {}
        for reverse in (False, True) if len(c.variants) > 1 else (False,):
            mine = got.get((c.id, reverse), [])
            named = [g.group(1) for g in (CL_NEVER.match(msg) for _, msg in mine) if g]
            errs = [(rules, msg) for rules, msg in mine if not CL_NEVER.match(msg)]
            text = "; ".join(f"[{', '.join(rules)}] {msg}" for rules, msg in errs)
            seen[reverse] = ("error", [r for r, _ in errs]) if errs else ("ok", named)
            order = " with the variants reversed" if reverse else ""
            if (m[0] == "ok") != (not errs):
                found.append((c.id, impl, f"{'rejected' if errs else 'accepted'}{order}, model: {m[0]} {m[1:]}. {text}"))
            elif errs:
                wrong = model.misnamed(c, m, errs[0])
                if wrong:
                    found.append((c.id, impl, f"{wrong}{order}, model: {m[0]} ({m[1]}). {text}"))
            elif c.call not in ("ctor", "base") and named != [model.expected_type(c, m)]:
                found.append((c.id, impl, f"means {named}{order}, model: {model.expected_type(c, m)}"))
        if len(seen) == 2 and seen[False] != seen[True] and c.call not in ("ctor", "base"):
            found.append((c.id, impl, f"the order of the variants matters: {seen[False]} and {seen[True]}"))
    return found


def cl_check(tools, impls, cases, want, work, jobs, size=240):
    """deviations of the checkers from the model as (case id, impl, message)"""
    os.makedirs(work, exist_ok=True)
    families = {}
    for c in cases:
        families.setdefault((c.call, c.variants), []).append(c)
    parts, part = [], []
    for family in tools.order(list(families.values())):
        part += family
        if len(part) >= size:
            parts.append(part)
            part = []
    parts += [part] if part else []

    def one(k, part, impl):
        if tools.found.is_set():
            return []
        text, at = cl_program(part)
        path = os.path.join(work, f"calls_{impl}_{k:04d}.cres")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        errs, code, out = tools.static(impl, path)
        if not errs:
            return tools.note([(c.id, impl, "crash: " + out.strip()[-300:]) for c in part])
        found, got = [], {}
        for line, rules, msg in errs:
            if line in at:
                got.setdefault(at[line], []).append((rules, msg))
            else:
                found.append((f"line {line}", impl, f"error outside the calls in {os.path.basename(path)}: {rules} {msg}"))
        return tools.note(found + cl_deviations(part, want, impl, got))

    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        return [d for fu in [ex.submit(one, k, part, impl) for k, part in enumerate(parts) for impl in impls] for d in fu.result()]


def cl_mirrored(cases, want):
    """cases whose arguments and parameters in the other order mean something else for the model"""
    from calls import model
    for c in cases:
        if len(c.args) > 1:
            m, other = want[c.id], model.judge(c.mirror())
            if m[0] != other[0] or m[0] == "ok" and m[1:] != other[1:]:
                yield c.id, "model", f"the order of the arguments matters: {m} and {other}"


def cl_runtime(tools, impls, cases, want, work, jobs, size=1500):
    """deviations of what the calls print: the number of the variant and what arrived"""
    from calls import table
    os.makedirs(work, exist_ok=True)

    def run_part(impl, part, label):
        """{case id: lines}, and what stopped the program"""
        p = table.Program({c.id: want[c.id][1:] for c in part})
        for c in part:
            p.add(c)
        path = os.path.join(work, f"calls_run_{impl}_{label}.cres")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(p.text()[0])
        if tools.unchanged(impl, path):
            return {c.id: [table.line_of(c, *want[c.id][1:])] for c in part}, None
        code, out = tools.runtime(impl, path)
        got = {}
        for ln in out.splitlines():
            g = CL_LINE.match(ln.rstrip("\r"))
            if g:
                got.setdefault(g.group(1), []).append(g.group(2))
        return got, None if code == 0 else f"exit code {code}: {out.strip()[-300:]}"

    def one(impl, part, label):
        if tools.found.is_set():
            return []
        got, stop = run_part(impl, part, label)
        if stop and len(part) > 1:
            half = len(part) // 2
            return one(impl, part[:half], label + "a") + one(impl, part[half:], label + "b")
        found = []
        for c in part:
            expected = [table.line_of(c, *want[c.id][1:])]
            if stop or got.get(c.id) != expected:
                found.append((c.id, impl, f"output: model {expected}, {impl} {got.get(c.id)} {stop or ''}"))
        return tools.note(found)

    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        futs = [ex.submit(one, impl, part, f"{k:03d}") for k, part in enumerate(chunks(tools.order(cases), size)) for impl in impls]
        return [d for fu in futs for d in fu.result()]


def cl_main(a):
    from calls import model, table
    if a.show:
        c = table.parse(a.show)
        print(cl_program([c])[0])
        m = model.judge(c)
        print("model:", f"accepted, means {model.expected_type(c, m)}, prints {table.line_of(c, *m[1:])!r}" if m[0] == "ok"
              else f"rejected ({m[0]}: {m[1]})")
        for r in model.depends(c):
            print(f"  open question {r}: {model.judge(c, [r])} if {model.READINGS[r]}")
        return 0
    cases = cl_cases(a.part, a.only)
    if not cases:
        tool_error("no such case")
    want = {}
    with concurrent.futures.ProcessPoolExecutor(a.jobs) as ex:
        for some in ex.map(table.judge_all, list(chunks(cases, 2000))):
            want.update(some)
    if a.stats:
        print(f"{len(cases)} calls: {len(table.ARGS)} arguments, {len(table.HELD)} more with a marker, {len(table.TYPES)} parameter types, "
              f"{len(table.CALLS)} ways to call")
        for n, cs in table.all_cases(a.part).items():
            print(f"  {len(cs):6d} {n}")
        kinds = {}
        for m in want.values():
            kinds[m[0]] = kinds.get(m[0], 0) + 1
        print("model:", ", ".join(f"{k} {n}" for k, n in sorted(kinds.items(), key=lambda x: -x[1])))
        return 0
    tools = Tools(a)
    impls = a.impls.split(",")
    static = [i for i in impls if i in ("cresc", "crescc")]
    runs = [] if a.static_only else [i for i in impls if i in ("cresc", "cresi", "native", "release", "nocompact", "nospec")]
    work = a.keep or tempfile.mkdtemp(prefix="combos_")
    deviations = list(cl_mirrored(cases, want)) + cl_check(tools, static, cases, want, work, a.jobs)
    accepted = [c for c in cases if want[c.id][0] == "ok"]
    print(f"calls: {len(cases)} cases, {len(accepted)} accepted by the model, in {', '.join(static)}, {len(deviations)} deviations")
    if runs and not tools.found.is_set():
        wrong = {cid for cid, _, _ in deviations}
        ok = [c for c in accepted if c.id not in wrong and c.call not in table.INSIDE]
        if a.part == "push" and len(ok) > 3000:
            ok = random.Random(69).sample(ok, 3000)
        late = cl_runtime(tools, runs, ok, want, work, a.jobs)
        print(f"runtime: {len(ok)} cases in {', '.join(runs)}, {len(late)} deviations")
        deviations += late
    lines = [f"{cid} [{impl}] {msg}" for cid, impl, msg in deviations]
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + ("\n" if lines else ""))
    for ln in lines[:200]:
        print(ln)
    if not a.keep:
        shutil.rmtree(work, ignore_errors=True)
    return 1 if deviations else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--show")
    ap.add_argument("--table")
    ap.add_argument("--emit")
    ap.add_argument("--cover", action="store_true", help="write conformance tests for the catalog's obligations")
    ap.add_argument("--dry", action="store_true", help="with --cover: only list what would be written")
    ap.add_argument("--represent", action="store_true", help="write a conformance test per (root, operation) and verdict")
    ap.add_argument("--pairwise", action="store_true")
    ap.add_argument("--static-only", action="store_true")
    ap.add_argument("--shared", action="store_true", help="M63: the shared-value cases (kind x position x form) in every runtime")
    ap.add_argument("--noop-shared", action="store_true", help="copyable types declared as `shared T` (R-4.52: nothing changes)")
    ap.add_argument("--loans", action="store_true", help="loans of values that are not a place (Chapter 5, 4.2), static and runtime")
    ap.add_argument("--returns", action="store_true", help="where a returned borrow may come from (Chapter 5, R-5.23), static and runtime")
    ap.add_argument("--inferred", action="store_true", help="what a type may contain that is only inferred (R-4.40, R-4.45, R-4.51, R-10.4), static and runtime")
    ap.add_argument("--locks", action="store_true", help="the uses of --loans with a value inside a shared object (Chapter 5, locks), runtime")
    ap.add_argument("--operands", action="store_true", help="a later operand changes the place of an earlier one (R-8.2, R-8.4), static and runtime")
    ap.add_argument("--aborts", action="store_true", help="an exception while finished values wait to be handed over (R-9.11), static and runtime")
    ap.add_argument("--results", action="store_true", help="results `ref T` with T = shared C (R-5.24): permission, loans and the second operand, static and runtime")
    ap.add_argument("--choices", action="store_true", help="a choice with an own and a shared side as a value that is kept or written to (F-43, F-44, F-45), static and runtime")
    ap.add_argument("--transfer", action="store_true", help="values for another thread (R-16.7 to R-16.10): verdict, rule and named class, static")
    ap.add_argument("--calls", action="store_true", help="which variant a call means and with which T (R-4.44, R-7.17, R-7.28, R-10.18), static and runtime")
    ap.add_argument("--part", choices=["all", "push"], default="all", help="with --transfer and --calls: all cases, or the part for every push")
    ap.add_argument("--only")
    ap.add_argument("--cresc")
    ap.add_argument("--crescc")
    ap.add_argument("--std")
    ap.add_argument("--impls", default="cresc,crescc,cresi,native,release")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 2))
    ap.add_argument("--keep")
    ap.add_argument("--report", help="write the deviations to this file")
    ap.add_argument("--stop", action="store_true", help="with --locks, --operands, --aborts, --loans, --returns, --inferred, --results, --choices, --transfer, --calls: end at the first deviation (faults.py)")
    ap.add_argument("--same", help="native code only where this crescc generates other C code (faults.py)")
    a = ap.parse_args()

    if a.transfer:
        return tf_main(a)
    if a.calls:
        return cl_main(a)

    if a.shared:
        svc = sv_cases()
        if a.only:
            rx = re.compile(a.only)
            svc = [c for c in svc if rx.search(c["id"])]
        if a.stats:
            print(f"{len(svc)} shared-value cases: {len(SV_KINDS)} kinds, {len(SV_PLACES)} positions and weak, "
                  f"{len(SV_LENDS)} ways to lend, {len(SV_FORMS)} forms; {sum(c['id'].startswith('sl/') for c in svc)} of them expect BorrowError")
            return 0
        if a.show:
            c = next((c for c in svc if c["id"] == a.show), None)
            if not c:
                tool_error("no such case")
            print(sv_program([c]))
            print("model:", sv_expected(c))
            return 0
        tools = Tools(a)
        impls = [i for i in a.impls.split(",") if i in ("cresc", "cresi", "native", "release", "nocompact", "nospec")]
        work = a.keep or tempfile.mkdtemp(prefix="combos_")
        os.makedirs(work, exist_ok=True)
        deviations = sorted(shared_check(tools, impls, svc, work, a.jobs))
        print(f"shared values: {len(svc)} cases in {', '.join(impls)}, {len(deviations)} deviations")
        lines = [f"{cid} [{impl}] {msg}" for cid, impl, msg in deviations]
        if a.report:
            with open(a.report, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(lines) + ("\n" if lines else ""))
        for ln in lines[:200]:
            print(ln)
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)
        return 1 if deviations else 0

    if a.loans or a.returns or a.inferred or a.operands or a.aborts or a.results or a.choices:
        table = CH_TABLE if a.choices else RS_TABLE if a.results else RT_TABLE if a.returns else IN_TABLE if a.inferred else OP_TABLE if a.operands else AB_TABLE if a.aborts else LN_TABLE
        title, expected = table[:2]
        cases = ch_cases() if a.choices else rs_cases() if a.results else rt_cases() if a.returns else in_cases() if a.inferred else op_cases() if a.operands else ab_cases() if a.aborts else ln_cases()
        if a.only:
            rx = re.compile(a.only)
            cases = [c for c in cases if rx.search(c["id"])]
        if a.stats:
            n = sum(1 for c in cases if expected(c)[0])
            what = (f"{len(CH_SIDES)} sides, {len(CH_FORMS)} forms, {len(CH_USES)} uses" if a.choices else
                    f"{len(RS_ORIGINS)} origins, {len(RS_FORMS)} forms, {len(RS_OTHERS)} other sides, {len(RS_USES)} uses, "
                    f"{len(RS_SECONDS)} second operands" if a.results else
                    f"{len(RT_ORIGINS)} origins, {len(RT_WAYS)} ways, {len(RT_TYPES)} types" if a.returns else
                    f"{len(IN_VALUES)} values, {len(IN_SHELLS)} shells, {len(IN_PLACES)} places" if a.inferred else
                    f"{len(OP_USES)} uses, {len(OP_TYPES)} types, {len(OP_PLACES)} places, {len(OP_CHANGES)} changes" if a.operands else
                    f"{len(AB_FORMS)} forms, {len(AB_VALUES)} values, {len(AB_FAILS)} failures, {len(AB_WHERE)} surroundings" if a.aborts else
                    f"{len(LN_FORMS)} forms, {len(LN_TYPES)} types, {len(LN_USES)} uses")
            print(f"{len(cases)} cases of --{title}: {what}; model: ok {n}, error {len(cases) - n}")
            return 0
        if a.show:
            c = next((c for c in cases if c["id"] == a.show), None)
            if not c:
                tool_error("no such case")
            print("\n".join(ln + ("   // <- operation" if op else "") for ln, op in table[3](c)))
            ok, rules, line = expected(c)
            print("model:", f"accepted, prints {line!r}" if ok else f"rejected with {' or '.join(rules)}")
            return 0
        tools = Tools(a)
        impls = a.impls.split(",")
        work = a.keep or tempfile.mkdtemp(prefix="combos_")
        deviations, accepted = loans_check(tools, impls, cases, work, a.jobs, table)
        print(f"{title}: {len(cases)} cases, {accepted} accepted by the model, in {', '.join(impls)}, {len(deviations)} deviations")
        lines = [f"{cid} [{impl}] {msg}" for cid, impl, msg in deviations]
        if a.report:
            with open(a.report, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(lines) + ("\n" if lines else ""))
        for ln in lines[:200]:
            print(ln)
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)
        return 1 if deviations else 0

    if a.locks:
        cases = lk_cases() + lw_cases() + lm_cases()
        if a.only:
            rx = re.compile(a.only)
            cases = [c for c in cases if rx.search(c["id"])]
        if a.stats:
            n = sum(1 for c in cases if lk_verdict(c)[0] == "BorrowError")
            m = sum(1 for c in cases if lk_verdict(c)[0] == "IndexError")
            uses = len(LN_USES) + len(LK_OWN_USES) + len(LK_INDEX_USES) + len(LK_BODY_USES)
            print(f"{len(cases)} lock cases: {len(LK_FORMS)} forms, {len(LN_TYPES) + len(LK_OWN_TYPES)} types, {uses} uses; "
                  f"in the index of a place {len(LW_USES)} uses, {len(LW_OPS)} operations, {len(LW_HOLDERS)} holders; "
                  f"without a target {len(LM_FORMS)} targets, {len(AB_VALUES)} values; "
                  f"model: BorrowError {n}, IndexError {m}, runs {len(cases) - n - m}")
            return 0
        if a.show:
            c = next((c for c in cases if c["id"] == a.show), None)
            if not c:
                tool_error("no such case")
            print(lk_table(c)[1](c))
            error, line = lk_verdict(c)
            print("model:", error or f"prints {line!r}")
            return 0
        tools = Tools(a)
        impls = [i for i in a.impls.split(",") if i in ("cresc", "cresi", "native", "release")]
        work = a.keep or tempfile.mkdtemp(prefix="combos_")
        deviations = locks_check(tools, impls, cases, work, a.jobs)
        print(f"locks: {len(cases)} cases in {', '.join(impls)}, {len(deviations)} deviations")
        lines = [f"{cid} [{impl}] {msg}" for cid, impl, msg in deviations]
        if a.report:
            with open(a.report, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(lines) + ("\n" if lines else ""))
        for ln in lines[:200]:
            print(ln)
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)
        return 1 if deviations else 0

    cases = []
    excl = {}
    for c in all_cases():
        why = excluded(c)
        if why:
            excl[why] = excl.get(why, 0) + 1
        else:
            cases.append(c)
    if a.noop_shared:
        global NOOP_SHARED
        NOOP_SHARED = True
        cases = [c for c in cases if noop_case(c)]
    if a.only:
        rx = re.compile(a.only)
        cases = [c for c in cases if rx.search(c["id"])]
    if a.pairwise:
        cases = pairwise(cases)

    if a.stats:
        total = 1
        for _, d in DIMENSIONS:
            total *= len(d)
        print(f"{total} combinations, {len(cases)} admissible")
        for why, n in sorted(excl.items(), key=lambda x: -x[1]):
            print(f"  {n:6d} excluded: {why}")
        try:
            v = model_verdicts(cases)
            kinds = {}
            for x in v.values():
                kinds[x["verdict"]] = kinds.get(x["verdict"], 0) + 1
            print("model:", ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())))
        except ImportError:
            print("model: not available")
        return 0

    if a.show:
        c = next((c for c in all_cases() if c["id"] == a.show or short_name(c["id"]) == a.show), None)
        if not c:
            tool_error("no such case")
        why = excluded(c)
        if why:
            print(f"excluded: {why}")
        text, info = program([c])
        print(text)
        print("op lines:", sorted(info[c["id"]]["op"]))
        try:
            print("model:", model_verdicts([c])[c["id"]])
        except ImportError:
            pass
        return 0

    verdicts = model_verdicts(cases)
    if a.table:
        with open(a.table, "w", encoding="utf-8", newline="\n") as f:
            f.write(table_markdown(cases, verdicts))
        print(f"wrote {a.table} ({len(cases)} cases)")
        return 0
    if a.emit:
        n = emit_tests(cases, verdicts, a.emit)
        print(f"wrote {n} tests to {a.emit}")
        return 0

    tools = Tools(a)
    if a.represent:
        work = a.keep or tempfile.mkdtemp(prefix="combos_")
        written, missing = represent_tests(cases, verdicts, tools, work)
        print(f"wrote {len(written)} tests; pairs with a rejected case but no single-line test: {len(missing)}")
        for k in missing:
            print("  missing", k)
        return 0
    if a.cover:
        work = a.keep or tempfile.mkdtemp(prefix="combos_")
        res = cover_tests(cases, verdicts, tools, work, a.dry)
        if a.dry:
            rej, run, left = res
            print(f"{len(rej)} rejected tests, {len(run)} runtime cases; not coverable here: {len(left)}")
            for c in rej:
                print("  rejected", c["id"], c["expect"])
        else:
            written, left = res
            print(f"wrote {len(written)} tests; obligations left: {len(left)}")
        for sid, k in left:
            print(f"  left {sid} {k}")
        return 0
    impls = [x for x in a.impls.split(",") if x]
    work = a.keep or tempfile.mkdtemp(prefix="combos_")
    os.makedirs(work, exist_ok=True)
    deviations = []
    stat_impls = [i for i in impls if i in ("cresc", "crescc")]
    st = static_check(tools, stat_impls, cases, work, a.jobs)
    for c in cases:
        m = verdicts[c["id"]]
        if m["verdict"] == "open":
            continue
        for impl in stat_impls:
            v = st[impl].get(c["id"], {"verdict": "missing"})
            if v["verdict"] != m["verdict"]:
                deviations.append((c["id"], impl, f"model {m['verdict']} {m.get('rules', [])}, {impl} {v['verdict']} {v.get('rules', [])} {v.get('msg', '')}"))
            elif m["verdict"] == "error" and not same_rules(m.get("rules", []), v.get("rules", [])):
                deviations.append((c["id"], impl, f"rule: model {m['rules']}, {impl} {v['rules']} {v.get('msg', '')}"))
            elif m["verdict"] == "error" and "opline" in m and v.get("opidx", 0) != m["opline"]:
                # M59: an operation of two statements (a binding, then a write of the root): the model
                # says which of the two is rejected
                deviations.append((c["id"], impl, f"line: model statement {m['opline']}, {impl} statement {v.get('opidx', 0)} {v.get('msg', '')}"))
    print(f"static: {len(cases)} cases, {len(deviations)} deviations")

    run_impls = [i for i in impls if i in ("cresc", "cresi", "native", "release", "nocompact", "nospec")]
    if run_impls and not a.static_only:
        ok = [c for c in cases if verdicts[c["id"]]["verdict"] == "ok"
              and all(st[i].get(c["id"], {}).get("verdict") == "ok" for i in stat_impls)]
        expected = {c["id"]: verdicts[c["id"]].get("output", []) for c in ok}
        rt = runtime_check(tools, run_impls, ok, expected, work, a.jobs)
        before = len(deviations)
        for c in ok:
            for impl in run_impls:
                got = rt[impl].get(c["id"])
                if got != expected[c["id"]]:
                    deviations.append((c["id"], impl, f"output: model {expected[c['id']]}, {impl} {got}"))
        print(f"runtime: {len(ok)} cases in {', '.join(run_impls)}, {len(deviations) - before} deviations")

    deviations.sort()
    lines = [f"{cid} [{impl}] {msg}" for cid, impl, msg in deviations]
    if a.report:
        with open(a.report, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + ("\n" if lines else ""))
    for ln in lines[:200]:
        print(ln)
    if len(lines) > 200:
        print(f"... {len(lines) - 200} more")
    if not a.keep:
        shutil.rmtree(work, ignore_errors=True)
    return 1 if deviations else 0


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
