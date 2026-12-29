"""Reference model for places and write permissions (M55).

Written from the specification only: Chapter 4 (R-4.49), Chapter 5 (calculus rules, "Write
permission of a result", "Primitive Borrows", "Targets of assignments") and Chapter 8 (R-8.4,
R-8.8, R-8.18, R-8.19, R-8.20, R-8.23). Every derivation step cites the statement of
"Cres Rule Catalog.md" it follows from (ids like "R-4.49/e").

judge(case) takes a case of cres-compiler/combos.py (keys root, access, op, elem, effect) and
returns one of

    {"verdict": "error", "rules": [...], "statements": [...], "reason": "..."}
    {"verdict": "ok", "output": [...], "statements": [...], "reason": "..."}
    {"verdict": "open", "statements": [...], "reason": "<class> (F-n): ..."}

The model has three layers:

  1. the root R: what kind of place it is (ROOTS),
  2. the access path from R to the place P (step), which keeps or narrows the permission,
  3. the operation: which capabilities of P it needs (REQUIRES), and the output it produces.

Capabilities of a place P:

  mutate   P may be borrowed mutably as an object: mut method, field writes, mut argument and
           ref mut binding of an object type
  replace  a new value may be stored into the slot of P (assignment, op=, ++, replace, take,
           tuple target; for a copyable type, R-5.26, also mut argument and ref mut binding)
  target   P may stand as an assignment target at all (=, op=, ++, tuple target)
  mutarg   P is a place that may be passed as a mut argument (also to replace and take)
  bind     P may be bound by ref
  bindmut  P may be bound by ref mut (M59: not through `?.`)
  lives    a range of P may be bound to a local slice: its source lives to the end of the block
  move     P may be moved out (Box o = P;, behind ?. and as Box? o = P;)

M59 adds the steps that were missing (`?.`, `as`, an element of a vector, a range, a choice
`b ? x : y`, a `shared` value on the path) and three questions about a path beside the write
permission: the loan a reading binding leaves on the place where the path starts, and the source of a
loop and of a range.

behind(p) is the object behind a `shared` reference that is the value of P: a mut method on a value of
type `shared Box` needs the permission of this object, not the one of P. What such a result `ref T` with
T = `shared C` allows and lends beyond that is the subject of results.py (combos.py --results).
"""

from dataclasses import dataclass, field, replace as dc_replace

YES, NO, OPEN = "yes", "no", "open"

CLASS_UNDETERMINED = "nicht festgelegt"
CLASS_CONTRADICTORY = "widersprüchlich festgelegt"
CLASS_UNDESIRED = "festgelegt, aber vermutlich unerwünscht"


@dataclass(frozen=True)
class Cap:
    state: str
    rules: tuple = ()
    stmts: tuple = ()
    why: str = ""
    question: str = ""      # F-n of the catalog for OPEN
    qclass: str = ""        # class of the open question


def yes(stmts=(), why=""):
    return Cap(YES, (), tuple(stmts), why)


def no(rules, stmts, why):
    return Cap(NO, tuple(rules), tuple(stmts), why)


def unclear(question, qclass, stmts, why):
    return Cap(OPEN, (), tuple(stmts), why, question, qclass)


# ---------------------------------------------------------------------------------------------
# 1. Roots. kind is the permission of the root place R itself:
#
#   own         a place that owns its value and is writable (own variable, field through a
#               mutable path, element of an own vector, field of a shared object)
#   borrow_mut  a mutable borrow variable (mut parameter, ref mut binding, loop variable with mut)
#   ro          a read-only place (ordinary parameter, ref binding, loop variable without mut,
#               field through a read-only this or a ref variable)
#   call_mut    a call with the result ref mut T
#   call_ro     a call with the result ref T
#   const       a local const variable
#   static      a static constant
#   temp        a temporary value (call with a value result, tuple literal)

@dataclass(frozen=True)
class Root:
    kind: str
    variable: bool          # R is a local variable or parameter (assignment rule R-5.12)
    deny: tuple             # rules that take the write permission, most specific first
    stmts: tuple            # statements that establish the kind
    why: str
    move: Cap = None        # moving R itself (only meaningful for an object type)
    sibling: str = ""       # kind of the neighbour place S for access "self" (rhs_sibling)
    sibling_value: int = 20  # initial value of S for access "self"


ROOTS = {
    "local": Root("own", True, (), ("R-4.49/f", "R-5.12/a"),
                  "eigene lokale Variable: besitzt ihren Wert und ist schreibbar",
                  yes(("R-5.3/a",), "eine eigene Variable wird verschoben"), "own"),
    "const_local": Root("const", True, ("R-8.18",), ("R-8.18/a", "R-8.18/b", "R-8.18/c"),
                        "lokale const-Variable: nie neu zugewiesen, const gilt tief",
                        yes(("R-5.3/a", "R-8.18/a"),
                            "R-8.18 verbietet Neuzuweisung, mut-Methoden und Feldschreiben, nicht das "
                            "Verschieben (F-5)"), "own"),
    "static_const": Root("static", False, ("R-8.18",), ("R-8.18/d",),
                         "statische Konstante: an jeder Stelle konstant"),
    "param_ro": Root("ro", True, ("R-8.19",), ("R-8.19/g", "R-8.19/l", "R-5.9/d"),
                     "gewöhnlicher Parameter: nur lesbar, auch primitiv",
                     no(("R-5.3",), ("R-5.3/c",), "ein Borrow-Parameter hat keinen Speichertyp")),
    "param_mut": Root("borrow_mut", True, (), ("R-8.19/m", "R-8.19/o", "R-5.9/d", "R-4.49/f"),
                      "mut-Parameter: veränderbarer Borrow auf den Ort des Aufrufers",
                      no(("R-5.3",), ("R-5.3/c",), "ein Borrow-Parameter hat keinen Speichertyp")),
    "ref_bind": Root("ro", True, ("R-8.19",), ("R-8.19/h", "R-8.19/ab", "R-5.17/d"),
                     "ref-Bindung: lesender Borrow, nur lesbar",
                     no(("R-5.3",), ("R-5.3/c",), "eine ref-Variable hat keinen Speichertyp")),
    "refmut_bind": Root("borrow_mut", True, (), ("R-8.19/aa", "R-8.19/ac", "R-5.17/d", "R-4.49/f"),
                        "ref mut-Bindung: veränderbarer Borrow auf den Ort",
                        no(("R-5.3",), ("R-5.3/c",), "eine ref mut-Variable hat keinen Speichertyp")),
    "loop_ro": Root("ro", True, ("R-8.19", "R-8.23"), ("R-8.19/i", "R-8.19/y", "R-8.23/a"),
                    "Schleifenvariable ohne mut: lesender Borrow bzw. Kopie, nur lesbar",
                    no(("R-5.3",), ("R-5.3/c", "R-8.23/a"), "die Schleifenvariable ist ein Borrow")),
    "loop_mut": Root("borrow_mut", True, (), ("R-8.19/z", "R-8.23/b", "R-8.23/c", "R-4.49/f"),
                     "Schleifenvariable mit mut: Ort des Elements bzw. veränderbarer Borrow",
                     no(("R-5.3",), ("R-5.3/c", "R-8.23/b"), "die Schleifenvariable ist ein Borrow")),
    "field_this_ro": Root("ro", False, ("R-7.4",), ("R-7.4/b", "R-5.13/b"),
                          "Feld über this in einer Methode ohne mut: this ist ein lesender Borrow",
                          no(("V-3", "R-5.3"), ("R-5.3/d",), "aus einem Feld wird nicht verschoben"), "ro"),
    "field_this_mut": Root("own", False, (), ("R-7.4/c", "R-5.13/a", "R-5.13/b", "R-4.49/f"),
                           "Feld über this in einer mut-Methode: schreibbares Feld",
                           no(("V-3", "R-5.3"), ("R-5.3/d",), "aus einem Feld wird nicht verschoben"), "own"),
    "field_obj": Root("own", False, (), ("R-5.13/a", "R-5.13/b", "R-4.49/f"),
                      "Feld eines eigenen Objekts: schreibbar",
                      no(("V-3", "R-5.3"), ("R-5.3/d",), "aus einem Feld wird nicht verschoben"), "own"),
    "field_ref_obj": Root("ro", False, ("R-8.19",), ("R-8.19/ab", "R-5.13/b", "R-5.13/c"),
                          "Feld über eine ref-Variable: der lesende Borrow schützt alles über own-Kanten",
                          no(("V-3", "R-5.3"), ("R-5.3/d",), "aus einem Feld wird nicht verschoben"), "ro"),
    "vec_elem": Root("own", False, (), ("R-8.19/b", "R-4.49/f"),
                     "Element eines eigenen Vektors: schreibbar",
                     no(("R-5.3", "V-3"), ("R-5.3/a", "R-5.3/e"),
                        "aus einem Vektor wird nur über pop/remove herausgenommen"), "own", 11),
    "map_at": Root("call_mut", False, (), ("R-5.24/g", "R-5.24/q", "R-8.19/q"),
                   "m.at(1) mit K = i64 ist at(K) mut: Ergebnis ref mut T (R-13.17)",
                   no(("R-5.24", "R-5.3"), ("R-5.24/c",), "ein Borrow-Ergebnis wird nicht verschoben")),
    "call_ref": Root("call_ro", False, ("R-5.24",), ("R-5.24/d", "R-5.24/e", "R-8.19/x"),
                     "Ergebnis ref T: darunter ist nichts schreibbar",
                     no(("R-5.24", "R-5.3"), ("R-5.24/c",), "ein Borrow-Ergebnis wird nicht verschoben")),
    "call_refmut": Root("call_mut", False, (), ("R-5.24/g", "R-5.24/q", "R-5.23/c", "R-8.19/q"),
                        "Ergebnis ref mut T einer mut-Methode",
                        no(("R-5.24", "R-5.3"), ("R-5.24/c",), "ein Borrow-Ergebnis wird nicht verschoben")),
    "call_value": Root("temp", False, (), ("R-8.19/u", "R-8.19/w", "R-5.10/d"),
                       "Wertergebnis eines Aufrufs: ein Zwischenwert",
                       yes(("R-5.10/d",), "das Wertergebnis gehört dem Ziel der Deklaration")),
    "literal": Root("temp", False, (), ("R-8.19/u", "R-8.19/v", "R-8.19/w"),
                    "Tupelliteral: ein Zwischenwert"),
    "shared_field": Root("own", False, (), ("R-5.13/a", "R-5.13/b", "R-5.17/h"),
                         "Feld eines shared-Objekts über eine shared-Variable: schreibbar (V-1), "
                         "das Objekt ist frei, also kein BorrowError",
                         no(("V-3", "R-5.3"), ("R-5.3/d",), "aus einem Feld wird nicht verschoben"), "own"),
}

# Access paths: steps from R to P. "paren" only adds grouping parentheses (V-14.6).
STEPS = {
    "self": (),
    "elem": ("elem",),
    "paren": ("elem",),
    "nested": ("elem", "elem"),
    "field": ("elem", "field"),
    # M59
    "safe": ("safe_elem",),
    "safefield": ("safe_field",),
    "safeindex": ("safe_elem", "index"),
    "as": ("as", "safe_field"),
    "index": ("index",),
    "range": ("range", "index"),
    "choice": ("choice", "elem"),
    "shared": ("elem", "shared_field"),
}

# the neighbour place S of rhs_sibling for an access that is not "self": steps and initial value
SIBLING = {
    "elem": (("elem",), 20), "paren": (("elem",), 20), "nested": (("elem", "elem"), 30),
    "field": (("elem",), 20),
    "safe": (("safe_elem",), 20), "safeindex": (("safe_elem", "index"), 11), "index": (("index",), 11), "range": (("range", "index"), 11),
    "choice": (("choice", "elem"), 20), "shared": (("elem",), 20),
}

# types that are not copyable (R-5.26): through a mutable borrow the value is changed, never replaced
OBJ_TYPES = ("obj", "nobj", "vec", "func", "data", "btup")


# ---------------------------------------------------------------------------------------------
# 2. The place P after the access path

@dataclass
class Place:
    root: str
    kind: str               # see ROOTS, plus slot / const_field / temp_field after a step
    is_root: bool = True    # P is R itself
    under_call: bool = False  # P is a call or only tuple elements below a call (R-5.24/h)
    elements: bool = False  # the path contains tuple elements (rules name R-4.49)
    stmts: list = field(default_factory=list)
    trail: list = field(default_factory=list)
    # M59
    safe: bool = False      # a `?.` lies on the path: a value that may be null, no place to write to
    indirect: bool = False  # an `as` lies on the path
    ranged: bool = False    # a range lies on the path: a borrow of its source, no place to bind
    chosen: bool = False    # the path starts at a choice `b ? x : y`: one of both, a computed value
    only_elements: bool = True  # since the root (or the choice) only elements and indices, no field
    via_shared: bool = False  # a value of type shared T lies on the path (R-5.17/g)


def place_of(root_name, steps):
    r = ROOTS[root_name]
    p = Place(root_name, r.kind, True, r.kind in ("call_mut", "call_ro"), False, list(r.stmts), [r.why])
    for s in steps:
        p = step(p, s)
    return p


def step(p, s):
    """One access step; the permission of an element follows that of the tuple (R-4.49/e)."""
    q = dc_replace(p, is_root=False, stmts=list(p.stmts), trail=list(p.trail))
    if s == "safe_elem":
        # t?.i: the element as for t.i (R-4.49/z); the value may be null and is no place to write to
        q = step(p, "elem")
        q.safe = True
        q.stmts += ["R-4.49/z", "R-4.49/q", "R-8.19/c"]
        q.trail.append("über ?.: ein Wert, der null sein kann, kein Ort zum Schreiben")
        return q
    if s == "safe_field":
        q = step(p, "field")
        q.safe = True
        q.stmts += ["R-8.19/c", "R-5.17/i"]
        q.trail.append("über ?.: ein Wert, der null sein kann, kein Ort zum Schreiben")
        return q
    if s == "as":
        # e as C: a borrow on e, the same object under another static type (R-4.23/c); under a
        # temporary value the result owns nothing either (R-4.23/i)
        q.is_root = p.is_root
        q.indirect = True
        q.stmts += ["R-4.23/c", "R-4.23/j"]
        q.trail.append("as: ein Borrow auf denselben Ort")
        return q
    if s == "range":
        # v[a..b]: a borrow of the source; writing through it follows the source (R-4.51/i, R-8.19/r)
        q.is_root = p.is_root
        q.ranged = True
        q.stmts += ["R-4.51/i", "R-8.19/r"]
        q.trail.append("Bereich: ein Borrow der Quelle, das Schreibrecht folgt der Quelle")
        return q
    if s == "choice":
        # b ? x : y is one of both: what holds for it must hold for x and for y; it is a computed
        # value, so only elements and indices below it are no place (R-8.19/u, R-8.19/v)
        q.is_root = p.is_root
        q.chosen = True
        q.only_elements = True
        q.under_call = False
        q.stmts += ["R-5.24/e", "R-8.19/u"]
        q.trail.append("Auswahl: einer der beiden Orte, selbst ein berechneter Wert")
        return q
    if s == "index":
        # an element of a vector: a place like a field of an object, reached through an own edge
        # ("Vectors and indices"); under a temporary value it is part of that value (R-8.19/v)
        q.under_call = False
        q.stmts.append("R-8.19/b")
        if p.kind in ("own", "slot", "borrow_mut", "call_mut"):
            q.kind = "own"
            q.trail.append("Element eines schreibbaren Vektors")
            if p.under_call:
                q.stmts.append("R-5.24/g")
        elif p.kind == "ro":
            q.stmts.append("R-5.13/c")
        elif p.kind == "call_ro":
            q.stmts.append("R-5.24/e")
        elif p.kind in ("const", "const_field"):
            q.kind = "const_field"
            q.stmts += ["R-8.18/c", "R-8.18/e"]
        elif p.kind == "static":
            q.stmts.append("R-8.18/d")
        elif p.kind == "temp":
            q.stmts.append("R-8.19/v")
            q.trail.append("Element eines Zwischenwerts: weder Ziel noch mut-Argument")
        elif p.kind == "temp_field":
            pass
        else:
            raise ValueError(p.kind)
        return q
    if s == "shared_field":
        # a field of the object behind a shared reference in the element. Directly through the path
        # the object stays as writable as the path is (R-5.24/t, F-10); only a copy of the reference
        # starts a place of its own (V-8)
        q = step(p, "field")
        q.via_shared = True
        q.stmts += ["R-5.24/t", "R-5.17/g"]
        return q
    if s == "elem":
        q.elements = True
        q.stmts += ["R-4.49/b", "R-4.49/e"]
        if p.kind in ("borrow_mut", "call_mut"):
            # an element of a tuple behind a mutable borrow is a slot like a field (R-4.49/f, /g)
            q.kind = "slot"
            q.trail.append("Element eines veränderbar geliehenen Tupels: ein Ort wie ein Feld")
            if p.kind == "call_mut":
                q.stmts += ["R-4.49/t", "R-4.49/u"]
        elif p.kind in ("const", "static"):
            q.stmts.append("R-4.49/j")
            q.trail.append("const-Variable und statische Konstante sind mit ihren Elementen unveränderlich")
        elif p.kind == "temp":
            q.stmts.append("R-4.49/w")
            q.trail.append("Element eines Zwischenwerts: weder Ziel noch mut-Argument")
        elif p.kind == "call_ro":
            q.stmts.append("R-5.24/e")
        # own, slot, ro stay as they are
        return q
    assert s == "field"
    # a field of the object in an element: reached through an own edge
    q.under_call = False
    q.only_elements = False
    q.stmts.append("R-4.49/h")
    if p.kind in ("own", "slot", "borrow_mut", "call_mut"):
        q.kind = "own"
        q.trail.append("Feld eines Objekts unter einem schreibbaren Pfad")
        if p.under_call:
            q.stmts.append("R-5.24/g")
    elif p.kind == "ro":
        q.stmts.append("R-5.13/c")
        q.trail.append("ein lesender Borrow schützt alles über own-Kanten")
    elif p.kind == "call_ro":
        q.stmts.append("R-5.24/e")
    elif p.kind in ("const", "const_field"):
        q.kind = "const_field"
        q.stmts += ["R-4.49/k", "R-8.18/c"]
    elif p.kind == "temp_field":
        pass
    elif p.kind == "temp":
        q.kind = "temp_field"
        q.stmts.append("R-8.19/w")
        q.trail.append("das Objekt in einem Zwischenwert ist ein Ort")
    else:
        raise ValueError(p.kind)
    return q


def behind(p):
    """The object behind the shared reference that is the value of P.

    If the root itself holds the reference (a variable, a parameter, a loop variable or the result of a
    call), the reference begins a place of its own, whatever the permission of its slot is (R-5.24/f,
    R-4.52/f, R-8.18/g). If it stands in a field or an element, the object is only as writable as the
    path to it (V-8, R-5.24/t, R-8.18/e); a copy of the reference would be the way."""
    q = dc_replace(p, is_root=False, under_call=False, only_elements=False, via_shared=True,
                   stmts=list(p.stmts), trail=list(p.trail))
    if p.kind in ("own", "slot", "borrow_mut", "call_mut"):
        q.kind = "own"
        q.trail.append("das Objekt hinter einem Verweis an einem schreibbaren Ort")
        if p.kind == "call_mut":
            q.stmts.append("R-5.24/g")
    elif p.kind == "temp":
        q.kind = "temp_field"
        q.stmts += ["R-5.24/g", "R-8.19/w"]
        q.trail.append("das Objekt hinter einem Verweis in einem Zwischenwert ist ein Ort")
    elif p.is_root and (ROOTS[p.root].variable or p.kind == "call_ro"):
        q.kind = "own"
        q.stmts += {"call_ro": ["R-5.24/f"], "const": ["R-8.18/g"]}.get(p.kind, ["R-4.52/f"])
        q.trail.append("die Wurzel hält selbst den Verweis: Er beginnt einen eigenen Ort")
    elif p.kind in ("ro", "call_ro"):
        q.stmts.append("R-5.24/t")
        q.trail.append("das Objekt hinter einem Verweis in einem Feld oder Element bleibt nur lesbar wie der Pfad")
    elif p.kind in ("const", "const_field"):
        q.kind = "const_field"
        q.stmts.append("R-8.18/e")
    else:
        assert p.kind == "temp_field", p.kind
    return q


def deny_rules(p):
    rules = list(ROOTS[p.root].deny)
    if p.elements:
        rules.append("R-4.49")
    return rules


def capabilities(p, obj):
    """Capabilities of P (obj: P has an object type)."""
    k = p.kind
    c = {}
    if k in ("own", "slot"):
        c["mutate"] = yes(p.stmts, "schreibbarer Ort")
        c["replace"] = yes(p.stmts, "schreibbarer Ort besitzt seinen Wert")
        c["mutarg"] = yes(("R-8.19/q",), "eine Variable, ein Feld oder ein Element")
        c["bind"] = yes(("R-5.17/d", "R-5.17/e"), "ein Ort")
    elif k == "borrow_mut":
        c["mutate"] = yes(p.stmts, "veränderbarer Borrow")
        if obj:
            c["replace"] = no(("R-8.19", "R-5.12"), ("R-8.19/o", "R-8.19/ac", "R-5.12/a"),
                              "über einen veränderbaren Borrow wird nur ein kopierbarer Wert ersetzt")
        else:
            c["replace"] = yes(p.stmts, "ein Borrow mit kopierbarem Typ ist der Ort")
        c["mutarg"] = yes(("R-8.19/q",), "eine Variable")
        c["bind"] = yes(("R-5.17/d",), "eine Variable")
    elif k == "call_mut":
        c["mutate"] = yes(("R-5.24/g",), "unter ref mut T ist schreibbar, was unter einer ref mut-Variable wäre")
        if obj:
            c["replace"] = no(("R-5.24", "R-8.19", "R-5.12"), ("R-5.24/g", "R-8.19/ac", "R-5.12/a"),
                              "unter ref mut T wie unter einer ref mut-Variable: ein Wert ohne Kopie wird nicht ersetzt")
        else:
            c["replace"] = yes(("R-5.24/q",), "ein Ergebnis ref mut T mit kopierbarem Typ ist der Ort")
        c["mutarg"] = yes(("R-8.19/q", "R-5.24/q"), "ein Aufruf mit dem Ergebnis ref mut T")
        c["bind"] = yes(("R-5.24/i", "R-5.24/k"), "ein Ergebnis ref mut T lässt sich binden")
    elif k in ("ro", "call_ro"):
        why = "kein Schreibrecht: " + p.trail[0]
        c["mutate"] = no(deny_rules(p), p.stmts, why)
        c["replace"] = no(deny_rules(p), p.stmts, why)
        c["mutarg"] = yes(("R-8.19/q",), "ein Ort (das Schreibrecht prüft mutate/replace)")
        c["bind"] = yes(("R-5.17/d", "R-5.24/i") if k == "call_ro" else ("R-5.17/d",), "ein Ort")
    elif k == "const":
        rules = deny_rules(p) + (["R-8.19"] if p.is_root else [])
        stmts = p.stmts + (["R-8.19/f"] if p.is_root else [])
        c["replace"] = no(rules, stmts, "const ist nie neu zugewiesen, auch nicht seine Elemente")
        # F-1 (entschieden 17.12.2026): const gilt tief, auch für ein Objekt in einem Element
        c["mutate"] = no(rules, stmts + (["R-4.49/k"] if obj and not p.is_root else []), "const gilt tief")
        c["mutarg"] = yes(("R-8.19/q",), "ein Ort")
        c["bind"] = yes(("R-5.17/d",), "ein Ort")
    elif k == "const_field":
        # F-1 (entschieden 17.12.2026): die Felder eines Objekts in einem Element einer const-Variable
        # sind so wenig schreibbar wie die eines Objekts in der Variable selbst
        c["mutate"] = no(deny_rules(p), p.stmts, "const gilt tief, auch für Objekte in Elementen")
        c["replace"] = c["mutate"]
        c["mutarg"] = yes(("R-8.19/q",), "ein Feld")
        c["bind"] = yes(("R-5.17/d",), "ein Feld")
    elif k == "static":
        c["mutate"] = no(deny_rules(p), p.stmts, "statische Konstante")
        c["replace"] = no(deny_rules(p), p.stmts, "statische Konstante")
        c["mutarg"] = yes(("R-8.19/q",), "ein Ort")
        # F-8 (entschieden 17.12.2026): eine statische Konstante ist ein Ort zum lesenden Binden
        c["bind"] = yes(("R-5.17/e", "R-4.51/k"), "eine statische Konstante ist ein Ort")
    elif k == "temp":
        el = ["R-4.49"] if p.elements else []
        if obj:
            c["mutate"] = yes(("R-8.19/w",), "das Objekt in einem Zwischenwert ist ein Ort")
        else:
            c["mutate"] = no(["R-8.19"] + el, ("R-8.19/u", "R-8.19/v"), "Zwischenwert")
        c["replace"] = no(["R-8.19"] + el, ("R-8.19/v", "R-4.49/w") if p.elements else ("R-8.19/k",),
                          "ein Zwischenwert und seine Elemente nehmen keinen Wert auf")
        c["mutarg"] = no(["R-8.19"] + el + ["R-5.9"],
                         ("R-8.19/u", "R-4.49/w") if p.elements else ("R-8.19/u",),
                         "ein Zwischenwert ist kein mut-Argument")
        if p.is_root:
            c["bind"] = no(("R-5.17", "R-5.24"), ("R-5.17/e",), "ein Zwischenwert ist kein Ort zum Binden")
        else:
            c["bind"] = no(("R-5.24", "R-5.17"), ("R-5.24/m",), "Ort unter einem Zwischenwert")
    elif k == "temp_field":
        c["mutate"] = yes(("R-8.19/w",), "das Objekt in einem Zwischenwert ist ein Ort")
        c["replace"] = yes(("R-8.19/w",), "make().id = 5 bleibt erlaubt")
        c["mutarg"] = yes(("R-8.19/q", "R-8.19/w"), "ein Feld ist ein Ort")
        c["bind"] = no(("R-5.24", "R-5.17"), ("R-5.24/m",), "Ort unter einem Zwischenwert")
    else:
        raise ValueError(k)

    c["bindmut"] = c["bind"]
    if k in ("temp", "temp_field") and p.via_shared and not p.is_root:
        # F-16 (entschieden 20.12.2026): liegt ein Wert vom Typ shared T auf dem Pfad, bindet ref
        # lesend auch unter einem Zwischenwert; die Laufzeit hält den letzten Verweis bis zum
        # Blockende und sperrt ihn (R-5.17/g). ref mut bleibt ein Fehler.
        c["bind"] = yes(("R-5.24/m", "R-5.17/g"), "lesende Bindung durch einen shared-Wert hält den Verweis")
    c["lives"] = yes(("R-4.51/k",), "die Quelle beginnt an einer Variable, this, einer statischen Konstante "
                                    "oder einem bindbaren Ergebnis ref T")
    if k in ("temp", "temp_field"):
        c["lives"] = no(("R-5.17",), ("R-4.51/l",), "ein Bereich eines Zwischenwerts wird nicht gebunden")

    # target: a call and tuple elements below it, and a temporary with its elements, are none
    if p.under_call:
        if p.is_root:
            c["target"] = no(("R-8.19", "R-5.24"), ("R-8.19/k", "R-8.19/ad", "R-5.24/h"),
                             "ein Aufruf ist kein Zuweisungsziel")
        else:
            # F-9 (entschieden 17.12.2026): ein Tupelelement unter einem Aufruf ist ein Ziel wie ein
            # Feld; ob es den Wert aufnimmt, entscheidet das Schreibrecht (replace)
            c["target"] = yes(("R-4.49/r", "R-5.24/h"), "ein Tupelelement unter einem Aufruf ist ein Ziel")
    elif k == "temp" and p.is_root:
        c["target"] = no(("R-8.19",), ("R-8.19/k",), "ein Aufruf ist kein Zuweisungsziel")
    elif k == "temp":
        c["target"] = no(("R-8.19", "R-4.49"), ("R-8.19/v", "R-4.49/w"),
                         "ein Ziel nur aus Elementen unter einem Zwischenwert")
    else:
        c["target"] = yes(("R-8.19/b",), "Variable, Feld, Element oder Tupelelement")

    # M59: what the steps of the path take away, whatever the root allows
    if p.chosen:
        if p.only_elements:
            # only elements below a computed value: an assignment would be lost (R-8.19/v), and it
            # is no place for a mut argument (R-8.19/u)
            c["target"] = no(("R-8.19",), ("R-8.19/v",), "ein Ziel nur aus Elementen unter einer Auswahl")
            c["replace"] = no(("R-8.19",), ("R-8.19/v",), "eine Auswahl nimmt in ihren Elementen keinen Wert auf")
            c["mutarg"] = no(("R-8.19", "R-5.9"), ("R-8.19/u",), "eine Auswahl ist ein berechneter Wert, kein Ort")
        if c["bind"].state == YES:
            c["bind"] = no(("R-5.17",), ("R-5.17/e",), "eine Auswahl ist kein Ort zum Binden")
        c["bindmut"] = c["bind"]
    if p.ranged:
        if c["bind"].state == YES:
            c["bind"] = no(("R-5.17",), ("R-5.17/e",), "ein Bereich ist kein Ort; er wird als Slice<T> gebunden")
        c["bindmut"] = c["bind"]
    if p.safe:
        c["target"] = no(("R-8.19", "R-6.16"), ("R-8.19/c",) + (("R-4.49/q",) if p.elements else ()),
                         "ein Ort über ?. ist kein Ziel")
        c["mutarg"] = no(("R-5.9", "R-6.16", "R-5.7"), ("R-8.19/c", "R-5.24/j"),
                         "ein Ausdruck mit ?. ist kein Ort für ein mut-Argument")
        if c["bind"].state == YES:
            c["bind"] = yes(("R-5.17/i", "R-5.17/k"), "ref ohne mut bindet einen Pfad mit ?.")
            c["bindmut"] = no(("R-5.17", "R-6.16"), ("R-5.24/j",), "ein ?. auf dem Pfad: kein Ort für ref mut")
    return c


def move_cap(p):
    if p.safe:
        # R-6.17: ein `own`-Feld und ein eigenes Element über ?. sind ein Borrow ref F?, auch hinter as;
        # verschoben wird er nicht
        return no(("R-6.17", "R-5.3"), ("R-6.17/a", "R-6.17/b"), "über ?. ist der Wert ein Borrow ref F?; er wird nicht verschoben")
    if not p.is_root:
        return no(("R-4.49", "V-3", "R-5.3"), ("R-4.49/m",), "aus t.i wird nicht verschoben")
    m = ROOTS[p.root].move
    assert m is not None, p.root
    return m


# ---------------------------------------------------------------------------------------------
# 3. Operations

def requires(op, obj):
    """Capabilities the operation needs, in the order a reader checks them."""
    write = "mutate" if obj else "replace"
    return {
        "read": [],
        "assign": ["target", "replace"],
        "compound": ["target", "replace"],
        "incdec": ["target", "replace"],
        "tuple_target": ["target", "replace"],
        "mut_arg": ["mutarg", write],
        "ref_bind": ["bind"],
        "bind_write": ["bind"],
        "loop": [],
        "loop_mut": ["mutate"],
        "range_bind": ["lives"],
        "range_mut": ["mutarg", "mutate"],
        "refmut_bind": ["bindmut", write],
        "mut_method": ["mutate"],
        "replace": ["mutarg", "replace"],
        "take": ["mutarg", "replace"],
        "move": ["move"],
    }[op]


OP_STMTS = {
    "read": ["R-4.49/c", "R-4.49/d"],
    "assign": ["R-8.19/b", "R-4.49/g", "R-4.49/l"],
    "compound": ["R-8.20/a", "R-4.49/g"],
    "incdec": ["R-8.8/a", "R-4.49/g"],
    "tuple_target": ["R-8.4/b", "R-8.4/c", "R-8.4/i"],
    "mut_arg": ["R-8.19/q", "R-4.49/g"],
    "ref_bind": ["R-5.17/d"],
    "bind_write": ["R-5.17/d", "R-5.17/c", "R-5.17/f"],
    "loop": ["R-8.23/a"],
    "loop_mut": ["R-8.23/b", "R-8.23/c"],
    "range_bind": ["R-4.51/f", "R-4.51/k"],
    "range_mut": ["R-8.19/r", "R-5.24/o"],
    "refmut_bind": ["R-5.17/d", "R-4.49/g"],
    "mut_method": ["R-5.10/b", "R-4.49/h"],
    "replace": ["R-5.7/a", "R-5.7/e"],
    "take": ["R-5.7/d", "R-5.7/e"],
    "move": [],
}


def op_rules(op, p):
    """Calculus rules a message for a missing write permission may name."""
    if op in ("assign", "compound", "incdec", "tuple_target"):
        r = ["R-8.19", "R-5.12" if (p.is_root and ROOTS[p.root].variable) else "R-5.13"]
        r += {"compound": ["R-8.20"], "incdec": ["R-8.8"], "tuple_target": ["R-8.4"]}.get(op, [])
        return r
    return {"mut_arg": ["R-5.9", "R-8.19"], "refmut_bind": ["R-5.17"], "mut_method": ["R-5.10"],
            "replace": ["R-5.7", "R-5.9"], "take": ["R-5.7", "R-5.9"],
            "loop_mut": ["R-5.17", "R-8.23"], "range_mut": ["R-5.9", "R-8.19"]}.get(op, [])


def op_deny_stmts(op, p):
    """Statements that say why a missing write permission rejects op."""
    st = ["R-4.49/i"] if p.elements else []
    if op in ("assign", "compound", "incdec", "tuple_target"):
        st.append("R-5.12/a" if (p.is_root and ROOTS[p.root].variable) else "R-5.13/a")
    else:
        st += {"mut_arg": ["R-5.9/b"], "refmut_bind": ["R-5.17/b"], "mut_method": ["R-5.10/b"],
               "replace": ["R-5.7/b"], "take": ["R-5.7/b"], "loop_mut": ["R-5.17/b"],
               "range_mut": ["R-5.9/b", "R-5.24/o"]}.get(op, [])
    return st


def place_rules(op):
    """Rules a message about a missing place (target, mut argument) may name besides the cause."""
    return {"incdec": ["R-8.8"], "tuple_target": ["R-8.4"], "compound": ["R-8.20"]}.get(op, [])


def check(op, obj, p, caps, label):
    """Failures and open points of op on place p: list of (state, rules, stmts, why, cap)."""
    out = []
    for need in requires(op, obj):
        cap = move_cap(p) if need == "move" else caps[need]
        if cap.state == YES:
            continue
        if cap.state == NO:
            perm = need in ("mutate", "replace")
            extra = op_rules(op, p) if perm else place_rules(op)
            st = list(cap.stmts) + (op_deny_stmts(op, p) if perm else [])
            if need == "mutarg" and p.safe and op in ("replace", "take"):
                st.append("R-5.7/g")
            out.append((NO, list(cap.rules) + extra, st, f"{label}: {cap.why}", cap))
        else:
            out.append((OPEN, [], list(cap.stmts), f"{label}: {cap.why}", cap))
    return out


# ---------------------------------------------------------------------------------------------
# Values (combos.py: INIT, NEW, NEW2, COMPOUND, INC, bump)

V0 = {"i64": 10, "f64": 1.5, "string": "a", "obj": 10, "nobj": 10, "vec": 10,
      "ni64": 10, "enum": "Red", "sbox": 10, "pair": "10a", "func": 10, "data": 10, "btup": 10}
NEW = {"i64": 7, "f64": 2.5, "string": "z", "obj": 7, "nobj": 7,
       "ni64": 7, "enum": "Blue", "sbox": 7, "pair": "7z", "func": 7, "data": 7, "btup": 7}
NEW2 = {"i64": 8, "f64": 4.5, "string": "y", "obj": 8, "nobj": 8,
        "ni64": 8, "enum": "Green", "sbox": 8, "pair": "8y"}
# the value bind_write assigns to the root anew (combos.py: INIT2)
ROOT2 = {"i64": 11, "f64": 3.5, "string": "c", "obj": 11, "nobj": 11, "vec": 12}
AFTER = {
    "compound": {"i64": 15, "f64": 2.5, "string": "ab"},
    "incdec": {"i64": 11},
    "mut_arg": {"i64": 110, "f64": 2.5, "string": "a!", "obj": 110, "nobj": 110,
                "ni64": 110, "enum": "Green", "sbox": 110, "pair": "110a!", "btup": 110},
    "refmut_bind": {"i64": 7, "f64": 2.5, "string": "z", "obj": 11, "nobj": 110,
                    "ni64": 7, "enum": "Blue", "sbox": 7, "pair": "7z", "btup": 110},
    "mut_method": {"obj": 11, "sbox": 11},
    "loop_mut": {"vec": 110},
    "range_mut": {"vec": 110},
}


def fmt(e, x):
    if e == "f64":
        return repr(float(x))
    return str(x)


def sibling_place(case):
    """The neighbour place S of rhs_sibling and its initial value."""
    a = case["access"]
    r = ROOTS[case["root"]]
    if a == "self":
        kind = r.sibling
        assert kind, case
        sp = Place(case["root"], kind, True, False, False, list(r.stmts), [r.why])
        if case["root"] in ("local", "const_local"):
            sp = Place(case["root"], "own", True, False, False, ["R-4.49/f"], ["eigene lokale Variable u"])
        return sp, r.sibling_value
    steps, value = SIBLING[a]
    return place_of(case["root"], steps), value


def judge(case):
    root, access, op, e, eff = case["root"], case["access"], case["op"], case["elem"], case["effect"]
    obj = e in OBJ_TYPES
    p = place_of(root, STEPS[access])
    if e == "sbox" and op == "mut_method":
        # the method changes the object behind the reference, not the slot P
        p, obj = behind(p), True
    caps = capabilities(p, obj)
    stmts = list(p.stmts) + OP_STMTS[op]
    found = check(op, obj, p, caps, "P")

    if eff in ("rhs_same", "rhs_sibling"):
        stmts += ["R-8.4/a", "R-8.2/a", "R-8.8/b"] + (["R-8.20/a", "R-8.4/m"] if op == "compound" else [])
    if eff == "rhs_sibling":
        sp, _ = sibling_place(case)
        scaps = capabilities(sp, False)
        found += check("incdec", False, sp, scaps, "S++")
        if p.kind in ("slot", "own") and ROOTS[root].kind == "call_mut":
            found.append((NO, ["R-8.4", "R-5.10", "R-5.24"], ["R-8.4/n", "R-5.10/b", "R-5.24/b"],
                          "das Ziel beginnt an einem Aufrufergebnis und bleibt geliehen, bis e feststeht; "
                          "e ruft dieselbe mut-Methode des Empfängers auf", None))
    if eff == "index":
        # v[k++] is evaluated exactly once in every operation
        stmts += {"assign": ["R-8.4/a"], "compound": ["R-8.20/a", "R-8.4/m"],
                  "incdec": ["R-8.8/c"], "tuple_target": ["R-8.4/c"]}.get(op, ["R-8.2/a"])

    errors = [f for f in found if f[0] == NO]
    opens = [f for f in found if f[0] == OPEN]
    if errors:
        rules, st, why = [], [], []
        for _, rs, ss, w, _ in errors:
            rules = dedup(rules + list(rs))
            st = dedup(st + list(ss))
            why.append(w)
        v = {"verdict": "error", "rules": rules, "statements": dedup(st + OP_STMTS[op]),
             "reason": "; ".join(why)}
        if op == "bind_write":
            v["opline"] = 0     # the binding itself is rejected
        return v

    if op == "bind_write" and not opens and ROOTS[root].kind != "temp":
        # M59: the binding is allowed and leaves a loan until the end of the block on the place where
        # the path starts: below a result ref T on the receiver (R-5.24/k), through ?. and as on the
        # place below (R-5.17/k, R-4.23/c). Assigning the root anew contradicts it (R-5.17/c). A
        # static constant needs no loan; combos.py has no such case.
        st = list(caps["bind"].stmts) + ["R-5.17/c", "R-5.17/f"]
        if ROOTS[root].kind in ("call_mut", "call_ro"):
            st += ["R-5.24/k", "R-5.24/r"]
        if p.safe or p.indirect:
            st.append("R-5.17/k")
        if p.elements:
            st.append("R-4.49/o")
        return {"verdict": "error", "rules": ["R-5.17", "R-5.24", "R-5.10", "R-5.9", "R-5.13", "R-5.12"],
                "statements": dedup(stmts + st), "opline": 1,
                "reason": " / ".join(p.trail) + "; die Bindung leiht den Ort, an dem der Pfad beginnt, "
                          "bis zum Blockende; die Zuweisung an die Wurzel widerspricht der Leihe"}

    if opens:
        qs = []
        for f in opens:
            cap = f[4]
            key = f"{cap.qclass} ({cap.question})"
            if key not in qs:
                qs.append(key)
        st = []
        for f in opens:
            st += [x for x in f[2] if x not in st]
        return {"verdict": "open", "statements": dedup(st + OP_STMTS[op]),
                "reason": "; ".join(qs) + ": " + "; ".join(f[3] for f in opens)}

    for need in requires(op, obj):
        stmts += list((move_cap(p) if need == "move" else caps[need]).stmts)
    out = output(case, p, stmts)
    return {"verdict": "ok", "output": out, "statements": dedup(stmts),
            "reason": " / ".join(p.trail) + f"; {op} erlaubt"}


def output(case, p, stmts):
    """Printed lines without the class tag."""
    access, op, e, eff = case["access"], case["op"], case["elem"], case["effect"]
    v0 = V0[e]
    lines = []
    if op == "move":
        return [f"m {v0}"]
    if op == "loop":
        lines += ["l 10", "l 11"]
    if op in ("read", "ref_bind", "range_bind", "bind_write"):
        # bind_write ist nur unter einem Zwischenwert erlaubt (F-16): b liest die eigene Kopie
        lines.append(f"r {fmt(e, v0)}")
    if op == "tuple_target":
        lines.append(f"w {fmt(e, NEW2[e])}")
    if op == "replace":
        lines.append(f"o {fmt(e, v0)}")
    if op == "take":
        lines.append(f"o {v0}")

    if eff == "rhs_same":
        # P = P++ + 1: the calls and indices of the target, then e (P++ yields 10, P becomes 11), then the
        # place is determined and P := 11 (R-8.4/a, R-8.4/l);
        # P += P++: the compound uses the value P had before e: 10 + 10 (R-8.4/m, R-8.20/a)
        final = v0 + 1 if op == "assign" else v0 + v0
    elif eff == "rhs_sibling":
        _, s0 = sibling_place(case)
        final = s0 if op == "assign" else v0 + s0
    elif op in ("read", "ref_bind", "loop", "range_bind", "bind_write"):
        final = v0
    elif op in ("assign", "tuple_target", "replace"):
        final = NEW[e]
    elif op == "take":
        final = -1
    else:
        final = AFTER[op][e]

    if op == "bind_write":
        # F-16: the binding reads its own temporary; the root was assigned anew (WRITE_ROOT)
        final = ROOT2[e]
    elif p.kind in ("temp", "temp_field"):
        # the write went into a temporary value released at the end of the statement (V-7)
        final = v0
        stmts.append("R-8.19/w")
    elif op not in ("read", "ref_bind", "loop", "range_bind", "bind_write"):
        stmts += {"param_mut": ["R-8.19/m", "R-8.19/n"], "loop_mut": ["R-8.19/z", "R-8.23/c"],
                  "refmut_bind": ["R-8.19/aa"], "map_at": ["R-5.24/q"],
                  "call_refmut": ["R-5.24/q"]}.get(case["root"], [])
    lines.append(f"a {fmt(e, final)}")
    if eff == "rhs_sibling":
        _, s0 = sibling_place(case)
        lines.append(f"s {s0 + 1}")
    if eff == "index":
        lines.append("k 1")
    return lines


def dedup(xs):
    out = []
    for x in xs:
        if x not in out:
            out.append(x)
    return out


# Exported for the tests: capabilities of the place of a case and of its root as a whole value.

def analyse(case):
    p = place_of(case["root"], STEPS[case["access"]])
    return p, capabilities(p, case["elem"] in OBJ_TYPES)


def root_write(root):
    """May anything be written through the root at all (objects in a temporary count)?"""
    return ROOTS[root].kind in ("own", "borrow_mut", "call_mut", "temp")
