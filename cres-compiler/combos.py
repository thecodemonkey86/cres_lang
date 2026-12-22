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
  options: --cresc EXE --crescc EXE --std DIR (other builds, e.g. an old state for a cross-check)
           --impls cresc,crescc,cresi,native,release,nocompact,nospec   --jobs N   --keep DIR
           --only REGEX (filter by case id "root/access/op/elem/effect")   --report FILE

The case ids are stable: they are the dimension values, not a counter.
"""

import argparse
import concurrent.futures
import itertools
import os
import re
import shutil
import subprocess
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "fr-model"))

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
    "as":        "Feld hinter `as` (`(R as X)?.v`)",
    "index":     "Element `R[0]` eines Vektors",
    "range":     "Element eines Bereichs `R[0..2][0]`",
    "choice":    "Tupelelement einer Auswahl `(c ? R : R).0`",
    "shared":    "Feld eines `shared`-Objekts im Element `R.0.v`",
}

# accesses whose value is nullable (`?.`): reads and bindings use `E?`
NULLABLE_ACCESS = ("safe", "safefield", "as")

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
}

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
    if r == "literal" and a == "self" and e != "vec":
        return "ein Literal eines Grundtyps oder Objekts ist kein Tupel; das Literal als Ziel prüft die Grammatik"
    if r == "literal" and a in ("safe", "safefield", "as", "shared"):
        return "ein Literal hat ohne Zieltyp keinen nullbaren Typ, keinen Basistyp und kein `shared`-Element"
    if e == "vec" and a in NULLABLE_ACCESS:
        return "eine nullbare Quelle ist ein Typfehler der Operation (R-6.2), nicht Gegenstand der Tabelle"
    if a == "choice" and r in ("call_refmut", "map_at"):
        return "eine Auswahl aus zwei Aufrufen derselben `mut`-Methode: der zweite widerspricht der Leihe des ersten (R-5.24/b)"
    if r == "literal" and o in ("range_bind", "range_mut"):
        return "ein Vektorliteral hat ohne Zieltyp den Elementtyp `i32` (Typfehler, nicht Gegenstand der Tabelle)"
    if o == "bind_write" and r not in WRITE_ROOT:
        return "die Wurzel lässt sich an dieser Stelle nicht neu belegen; die Bindung selbst prüft `ref_bind`"
    if r == "literal" and e == "nobj":
        return "ein Tupelliteral hat ohne Zieltyp keinen nullbaren Elementtyp"
    if r == "static_const" and (e in ("obj", "nobj") or a in ("field", "safefield", "as", "shared")):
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

ETYPE = {"i64": "i64", "f64": "f64", "string": "string", "obj": "Box", "nobj": "Box?", "vec": "i64[]"}
HOLDER = {"i64": "HI", "f64": "HF", "string": "HS", "obj": "HB", "nobj": "HN", "vec": "HV"}
DOWN = {"i64": "XI", "f64": "XF", "string": "XS", "obj": "XB", "nobj": "XN"}
INIT = {"i64": "10", "f64": "1.5", "string": '"a"', "obj": "new Box(10)", "nobj": "new Box(10)", "vec": "[10, 11]"}
INIT2 = {"i64": "11", "f64": "3.5", "string": '"c"', "obj": "new Box(11)", "nobj": "new Box(11)", "vec": "[12, 13]"}
NEW = {"i64": "7", "f64": "2.5", "string": '"z"', "obj": "new Box(7)", "nobj": "new Box(7)"}
NEW2 = {"i64": "8", "f64": "4.5", "string": '"y"', "obj": "new Box(8)", "nobj": "new Box(8)"}
COMPOUND = {"i64": "5", "f64": "1.0", "string": '"b"'}
INC = {"i64": "incI", "f64": "incF", "string": "incS", "obj": "incB", "nobj": "incN"}

PRELUDE = """using cres.collections.Map;

class Box {
public:
    i64 n;
    constructor(i64 n) { this.n = n; }
    void bump() mut { n++; }
}

class HI { public: i64 v; constructor(i64 v) { this.v = v; } }
class HF { public: f64 v; constructor(f64 v) { this.v = v; } }
class HS { public: string v; constructor(string v) { this.v = v; } }
class HB { public: Box v; constructor(own Box v) { this.v = v; } }
class HN { public: Box? v; constructor(own Box? v) { this.v = v; } }
class HV { public: i64[] v; constructor(own i64[] v) { this.v = v; } }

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
    static bool yes() { return true; }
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
    if e == "obj":
        return f"({x}).n.toString()"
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
    return c["elem"] in ("i64", "f64", "string") and a in ("self", "elem", "paren", "nested", "choice", "safe")


def noop_case(c):
    """Does the case declare its root with a copyable type at a place where `shared T` can stand?"""
    return copyable(c) and c["root"] != "literal"


def dtype(c):
    """The declared type of the root."""
    return ("shared " if NOOP_SHARED and copyable(c) else "") + ttype(c)


def tinit(c, second=False):
    v = (INIT2 if second else INIT)[c["elem"]]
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
        w = (INIT if second else INIT2)[c["elem"]]
        return f"[{v}, {w}]"
    return f"(new {HOLDER[c['elem']]}({v}), {21 if second else 20})"


def place(c, r):
    a = c["access"]
    if a == "as":
        return f"({r} as {DOWN[c['elem']]})?.v"
    return {"self": r, "elem": f"{r}.0", "paren": f"({r}).0", "nested": f"{r}.0.0", "field": f"{r}.0.v",
            "safe": f"{r}?.0", "safefield": f"{r}?.v", "index": f"{r}[0]", "range": f"{r}[0..2][0]",
            "choice": f"(U::yes() ? {r} : {r}).0", "shared": f"{r}.0.v"}[a]


def sibling(c, r, root_self=None):
    a = c["access"]
    if a == "self":
        return root_self
    return {"elem": f"{r}.1", "paren": f"({r}).1", "nested": f"{r}.0.1", "field": f"{r}.1",
            "safe": f"{r}?.1", "index": f"{r}[1]", "range": f"{r}[0..2][1]",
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
             "nobj": "if (b != null) { b.n += 100; }"}[e]
        return [f"ref mut {NE} b = mut {p};", w]
    if o == "mut_method":
        return [f"{p}.bump();"]
    if o == "tuple_target":
        return [f"{E} w = {INIT2[e]};", f"({p}, w) = ({NEW[e]}, {NEW2[e]});", f'print("{tag} w " + {show(e, "w")});']
    if o == "replace":
        return [f"{E} old = replace(mut {p}, {NEW[e]});", f'print("{tag} o " + {show(e, "old")});']
    if o == "take":
        return [f"Box? old = take(mut {p});", f'print("{tag} o " + {show(e, "old")});']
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

    I1, I2, I3 = "    ", "        ", "            "
    add(f"class {tag} {{")
    add("public:")
    add(f"{I1}{D} t = {init};")
    add(f"{I1}i64 u = 20;")
    if r == "static_const":
        add(f"{I1}static const {D} SC = {init};")
    if r == "call_ref":
        add(f"{I1}ref {T} view() {{ return t; }}")
    if r == "call_refmut":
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
        add(f"{I2}{tag} h = new {tag}();")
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

    def static(self, impl, path):
        if impl == "cresc":
            code, out = run([self.cresc, "check", path])
            return parse_errors(out, ERR_CRESC), code, out
        code, out = run([self.crescc, "diagnose", self.std, path])
        return parse_errors(out, ERR_CRESCC), code, out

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
        code, out = tools.runtime(impl, path)
        return code, out, parse_output(out)

    def check(impl, part, label):
        """Run a part; if it does not finish cleanly, split it to find the case that stops it."""
        code, out, got = run_file(impl, part, label)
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
            for k, part in enumerate(chunks(cases, 150)):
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
        head = [f"// Konformitätstest Kapitel {chapter} – muss abgelehnt werden (erzeugt von combos.py, M55).",
                f"// Regel: {', '.join(v['rules'])}",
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
        head = [f"// Konformitätstest Kapitel {cdir[2:4].lstrip('0')} – muss abgelehnt werden.",
                f"// Regel: {', '.join(rules)}",
                f"// Aussage: {', '.join(m['statements'])}",
                f"// Erwartet: genau ein Fehler, in der mit FEHLER markierten Zeile ({m.get('reason', '')}).",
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
        common = [r for r in m.get("rules", []) if r in a.get("rules", []) and r in b.get("rules", [])]
        if not common or len(a.get("lines", [])) != 1 or a.get("lines") != b.get("lines"):
            continue
        c = dict(c)
        c["expect"] = common[0]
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
        common = [r for r in m.get("rules", []) if r in a.get("rules", []) and r in b.get("rules", [])]
        # genau eine Zeile mit Fehlern in beiden Compilern, dieselbe: die markierte Zeile
        one_line = len(a.get("lines", [])) == 1 and a.get("lines") == b.get("lines")
        if common and one_line:
            c = dict(c)
            c["expect"] = common[0]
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

SV_HOLDER = '''class {NAME}{TP} {{
public:
    shared {T} f;
    shared {T}[] v = [];
    shared {T}? n = null;
    Map<i64, shared {T}> m = new Map<i64, shared {T}>();

    constructor(shared {T} x) {{
        f = x;
        v.push(x);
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
    return f'{c["id"]} {"true" if ident else "false"} {probe}'


def sv_name(c):
    return "sv_" + c["id"][3:].replace("/", "_")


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


def sv_program(cases):
    parts = [SV_PRELUDE, SV_HOLDER.format(NAME="SvG", TP="<T>", TA="<T>", T="T")]
    for kind in sorted({c["kind"] for c in cases if c["form"] == "written"}):
        k = SV_KINDS[kind]
        text = SV_HOLDER.format(NAME=f"SvH_{kind}", TP="", TA="", T=k[0])
        if not k[2]:
            # weak before a written-out copyable type is an error (F-23)
            text = text[:text.index(f"class SvH_{kind}W")]
        parts.append(text)
    parts.append("class SvCases {\npublic:\n" + "\n\n".join(sv_method(c) for c in cases) + "\n}\n")
    parts.append("i32 main(string[] args) {\n" + "".join(f"    SvCases::{sv_name(c)}();\n" for c in cases) + "    return 0;\n}\n")
    return "\n".join(parts)


def shared_check(tools, impls, cases, work):
    """Runs the shared-value cases in every runtime; returns the deviations."""
    path = os.path.join(work, "shared_values.cres")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(sv_program(cases))
    expected = [sv_expected(c) for c in cases]
    deviations = []
    for impl in impls:
        code, out = tools.runtime(impl, path)
        got = {ln.split(" ", 1)[0]: ln.strip() for ln in out.splitlines() if ln.startswith("sv/")}
        if code != 0:
            deviations.append(("sv", impl, f"exit code {code}: {out.strip().splitlines()[-1] if out.strip() else ''}"))
        for c, want in zip(cases, expected):
            if got.get(c["id"]) != want:
                deviations.append((c["id"], impl, f"output: model {want!r}, {impl} {got.get(c['id'])!r}"))
    return deviations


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
    ap.add_argument("--only")
    ap.add_argument("--cresc")
    ap.add_argument("--crescc")
    ap.add_argument("--std")
    ap.add_argument("--impls", default="cresc,crescc,cresi,native,release")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 2))
    ap.add_argument("--keep")
    ap.add_argument("--report", help="write the deviations to this file")
    a = ap.parse_args()

    if a.shared:
        svc = sv_cases()
        if a.only:
            rx = re.compile(a.only)
            svc = [c for c in svc if rx.search(c["id"])]
        if a.stats:
            print(f"{len(svc)} shared-value cases: {len(SV_KINDS)} kinds, {len(SV_PLACES)} positions and weak, {len(SV_FORMS)} forms")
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
        deviations = sorted(shared_check(tools, impls, svc, work))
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
