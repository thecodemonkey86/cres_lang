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
           tuple target; for a primitive or string also mut argument and ref mut binding)
  target   P may stand as an assignment target at all (=, op=, ++, tuple target)
  mutarg   P is a place that may be passed as a mut argument (also to replace and take)
  bind     P may be bound by ref / ref mut
  move     P may be moved out (Box o = P;)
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
}

OBJ_TYPES = ("obj", "nobj")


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


def place_of(root_name, steps):
    r = ROOTS[root_name]
    p = Place(root_name, r.kind, True, r.kind in ("call_mut", "call_ro"), False, list(r.stmts), [r.why])
    for s in steps:
        p = step(p, s)
    return p


def step(p, s):
    """One access step; the permission of an element follows that of the tuple (R-4.49/e)."""
    q = dc_replace(p, is_root=False, stmts=list(p.stmts), trail=list(p.trail))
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
    elif p.kind == "const":
        q.kind = "const_field"
        q.stmts += ["R-4.49/k", "R-8.18/c"]
    elif p.kind == "temp":
        q.kind = "temp_field"
        q.stmts.append("R-8.19/w")
        q.trail.append("das Objekt in einem Zwischenwert ist ein Ort")
    else:
        raise ValueError(p.kind)
    return q


def deny_rules(p):
    rules = list(ROOTS[p.root].deny)
    if p.elements:
        rules.append("R-4.49")
    return rules


F1_WHY = ("R-8.18 (const gilt tief: über die Variable keine mut-Methoden und keine Felder) gegen "
          "R-4.49 (die Felder eines Objekts in einem Element einer const-Variable bleiben schreibbar "
          "wie die eines Objekts in der Variable selbst); §24e sagt 'so schreibbar wie'")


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
                              "über einen veränderbaren Borrow mit Objekttyp wird das Objekt nicht ersetzt")
        else:
            c["replace"] = yes(p.stmts, "ein Borrow mit Grundtyp oder string ist der Ort")
        c["mutarg"] = yes(("R-8.19/q",), "eine Variable")
        c["bind"] = yes(("R-5.17/d",), "eine Variable")
    elif k == "call_mut":
        c["mutate"] = yes(("R-5.24/g",), "unter ref mut T ist schreibbar, was unter einer ref mut-Variable wäre")
        if obj:
            c["replace"] = no(("R-5.24", "R-8.19", "R-5.12"), ("R-5.24/g", "R-8.19/ac", "R-5.12/a"),
                              "unter ref mut T wie unter einer ref mut-Variable: das Objekt wird nicht ersetzt")
        else:
            c["replace"] = yes(("R-5.24/q",), "ein Ergebnis ref mut T mit Grundtyp ist der Ort")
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
        if obj and not p.is_root:
            c["mutate"] = unclear("F-1", CLASS_CONTRADICTORY, p.stmts + ["R-4.49/k"],
                                  "Objekt in einem Element einer const-Variable: " + F1_WHY)
        else:
            c["mutate"] = no(rules, stmts, "const gilt tief")
        c["mutarg"] = yes(("R-8.19/q",), "ein Ort")
        c["bind"] = yes(("R-5.17/d",), "ein Ort")
    elif k == "const_field":
        c["mutate"] = unclear("F-1", CLASS_CONTRADICTORY, p.stmts, "Feld eines Objekts in einem Element "
                              "einer const-Variable: " + F1_WHY)
        c["replace"] = c["mutate"]
        c["mutarg"] = yes(("R-8.19/q",), "ein Feld")
        c["bind"] = yes(("R-5.17/d",), "ein Feld")
    elif k == "static":
        c["mutate"] = no(deny_rules(p), p.stmts, "statische Konstante")
        c["replace"] = no(deny_rules(p), p.stmts, "statische Konstante")
        c["mutarg"] = yes(("R-8.19/q",), "ein Ort")
        # F-8 ist nicht festgelegt: beide Compiler lehnen ab (kein Ort), das Modell nahm an; bis zur
        # Entscheidung kein erwartetes Urteil (M55)
        c["bind"] = unclear("F-8", CLASS_UNDETERMINED, ("R-4.51/k", "R-5.17/e"),
                            "statische Konstante als Initialisierer einer ref-Bindung")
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

    # target: a call and tuple elements below it, and a temporary with its elements, are none
    if p.under_call:
        if p.is_root:
            c["target"] = no(("R-8.19", "R-5.24"), ("R-8.19/k", "R-8.19/ad", "R-5.24/h"),
                             "ein Aufruf ist kein Zuweisungsziel")
        else:
            c["target"] = no(("R-8.19", "R-4.49", "R-5.24"), ("R-4.49/r", "R-5.24/h", "R-8.19/ad"),
                             "ein Tupelelement unter einem Aufruf ist kein Zuweisungsziel")
    elif k == "temp" and p.is_root:
        c["target"] = no(("R-8.19",), ("R-8.19/k",), "ein Aufruf ist kein Zuweisungsziel")
    elif k == "temp":
        c["target"] = no(("R-8.19", "R-4.49"), ("R-8.19/v", "R-4.49/w"),
                         "ein Ziel nur aus Elementen unter einem Zwischenwert")
    else:
        c["target"] = yes(("R-8.19/b",), "Variable, Feld, Element oder Tupelelement")
    return c


def move_cap(p):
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
        "refmut_bind": ["bind", write],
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
            "replace": ["R-5.7", "R-5.9"], "take": ["R-5.7", "R-5.9"]}.get(op, [])


def op_deny_stmts(op, p):
    """Statements that say why a missing write permission rejects op."""
    st = ["R-4.49/i"] if p.elements else []
    if op in ("assign", "compound", "incdec", "tuple_target"):
        st.append("R-5.12/a" if (p.is_root and ROOTS[p.root].variable) else "R-5.13/a")
    else:
        st += {"mut_arg": ["R-5.9/b"], "refmut_bind": ["R-5.17/b"], "mut_method": ["R-5.10/b"],
               "replace": ["R-5.7/b"], "take": ["R-5.7/b"]}.get(op, [])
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
            out.append((NO, list(cap.rules) + extra, st, f"{label}: {cap.why}", cap))
        else:
            out.append((OPEN, [], list(cap.stmts), f"{label}: {cap.why}", cap))
    return out


# ---------------------------------------------------------------------------------------------
# Values (combos.py: INIT, NEW, NEW2, COMPOUND, INC, bump)

V0 = {"i64": 10, "f64": 1.5, "string": "a", "obj": 10, "nobj": 10}
NEW = {"i64": 7, "f64": 2.5, "string": "z", "obj": 7, "nobj": 7}
NEW2 = {"i64": 8, "f64": 4.5, "string": "y", "obj": 8, "nobj": 8}
AFTER = {
    "compound": {"i64": 15, "f64": 2.5, "string": "ab"},
    "incdec": {"i64": 11},
    "mut_arg": {"i64": 110, "f64": 2.5, "string": "a!", "obj": 110, "nobj": 110},
    "refmut_bind": {"i64": 7, "f64": 2.5, "string": "z", "obj": 11},
    "mut_method": {"obj": 11},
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
    steps = ("elem", "elem") if a == "nested" else ("elem",)
    return place_of(case["root"], steps), (30 if a == "nested" else 20)


def judge(case):
    root, access, op, e, eff = case["root"], case["access"], case["op"], case["elem"], case["effect"]
    obj = e in OBJ_TYPES
    p = place_of(root, STEPS[access])
    caps = capabilities(p, obj)
    stmts = list(p.stmts) + OP_STMTS[op]
    found = check(op, obj, p, caps, "P")

    # the second statement of refmut_bind on Box?: b = null; replaces the object behind b
    if op == "refmut_bind" and e == "nobj":
        found.append((NO, ["R-8.19", "R-5.12"], ["R-8.19/ac", "R-5.12/a"],
                      "b = null; ersetzt das Objekt hinter einer ref mut-Variable mit Objekttyp", None))

    if eff in ("rhs_same", "rhs_sibling"):
        stmts += ["R-8.4/a", "R-8.2/a", "R-8.8/b"] + (["R-8.20/a", "R-8.4/m"] if op == "compound" else [])
    if eff == "rhs_sibling":
        sp, _ = sibling_place(case)
        scaps = capabilities(sp, False)
        found += check("incdec", False, sp, scaps, "S++")
        if p.kind in ("slot", "own") and ROOTS[root].kind == "call_mut":
            found.append((NO, ["R-8.4", "R-5.10"], ["R-8.4/n", "R-5.10/b"],
                          "das Ziel beginnt an einem Aufrufergebnis und bleibt geliehen, bis e feststeht; "
                          "e ruft dieselbe mut-Methode des Empfängers auf", None))
    if eff == "index":
        # v[k++] is evaluated exactly once in every operation
        stmts += {"assign": ["R-8.4/a", "R-8.4/k"], "compound": ["R-8.20/a", "R-8.4/k"],
                  "incdec": ["R-8.8/c"], "tuple_target": ["R-8.4/c"]}.get(op, ["R-8.2/a"])

    errors = [f for f in found if f[0] == NO]
    opens = [f for f in found if f[0] == OPEN]
    if errors:
        rules, st, why = [], [], []
        for _, rs, ss, w, _ in errors:
            rules = dedup(rules + list(rs))
            st = dedup(st + list(ss))
            why.append(w)
        return {"verdict": "error", "rules": rules, "statements": dedup(st + OP_STMTS[op]),
                "reason": "; ".join(why)}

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
    if op in ("read", "ref_bind"):
        lines.append(f"r {fmt(e, v0)}")
    if op == "tuple_target":
        lines.append(f"w {fmt(e, NEW2[e])}")
    if op == "replace":
        lines.append(f"o {fmt(e, v0)}")
    if op == "take":
        lines.append(f"o {v0}")

    if eff == "rhs_same":
        # P = P++ + 1: target first, then e (P++ yields 10, P becomes 11), then P := 11 (R-8.4/a);
        # P += P++: the compound uses the value P had before e: 10 + 10 (R-8.4/m, R-8.20/a)
        final = v0 + 1 if op == "assign" else v0 + v0
    elif eff == "rhs_sibling":
        _, s0 = sibling_place(case)
        final = s0 if op == "assign" else v0 + s0
    elif op in ("read", "ref_bind"):
        final = v0
    elif op in ("assign", "tuple_target", "replace"):
        final = NEW[e]
    elif op == "take":
        final = -1
    else:
        final = AFTER[op][e]

    if p.kind in ("temp", "temp_field"):
        # the write went into a temporary value released at the end of the statement (V-7)
        final = v0
        stmts.append("R-8.19/w")
    elif op not in ("read", "ref_bind"):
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
