"""Reference model for borrow results whose type parameter is a shared reference (combos.py --results).

A method `ref T get()` of a generic class, used with T = `shared Box`, returns a borrow on the slot of a
shared reference. `ref` itself cannot name such a type, so only a type parameter leads there. Three
questions decide a case; they are answered from the specification only (Chapter 5, 3.1 "Access paths",
4.2, 4.4 "Write permission of a result", R-5.24; Chapter 8, R-8.4 and R-8.19):

  1. What may be written? The slot of the reference has the permission of the result (`ref T`: none,
     `ref mut T`: replace it). The object behind it is a place of its own (model.behind).
  2. What is lent, and how long? The receiver of the borrow method in the mode of this method; the
     origin of the path, for a choice both sides, by what uses the place (USES).
  3. What does the second operand of the same statement touch (SECONDS), and does this contradict one
     of these loans?

judge(case) takes a case of combos.py (keys origin, form, other, use, second) and returns the same
dictionaries as model.judge; an accepted case has the numbers it prints as "output".
"""

from places.model import Place, ROOTS, NO, YES, CLASS_UNDETERMINED, behind, capabilities, dc_replace, dedup

# origin of P: (root of model.py, base variable, mode of the loan that the origin itself puts on the
# base variable, is that loan bound to the end of the block?, statements)
#   mode "ro"/"mut": a borrow method of the base variable lends it (R-5.24); None: P is a variable or a
#   value and lends nothing by itself
ORIGINS = {
    "get":      ("call_ref", "h", "ro", False, ("R-5.24/b",)),
    "turn":     ("call_ref", "h", "mut", False, ("R-5.24/b",)),
    "at":       ("call_refmut", "h", "mut", False, ("R-5.24/b", "R-5.24/q")),
    "first":    ("call_ref", "h", "ro", False, ("R-5.24/b",)),
    "chain":    ("call_ref", "h", "ro", False, ("R-5.24/b", "R-5.24/i")),
    "value":    ("call_value", "h", None, False, ("R-5.24/g",)),
    "var":      ("local", "s", None, False, ("R-4.52/f",)),
    "bound":    ("ref_bind", "h", "ro", True, ("R-5.24/a", "R-5.24/i")),
    "boundmut": ("refmut_bind", "h", "mut", True, ("R-5.24/a", "R-5.24/i", "R-5.9/i")),
}
# `ref Box b = h.get();` and `ref mut Box b = mut h.at();` are borrows of the object, not of the slot
OBJECT_ORIGINS = ("bound", "boundmut")

# the other side x of a choice: (root of model.py, mode of the loan that it puts on its base by itself)
OTHERS = {
    "var":     ("local", None),
    "field":   ("field_obj", None),
    "rofield": ("field_ref_obj", None),
    "elem":    ("vec_elem", None),
    "result":  ("call_ref", "ro"),
}

# form: (sides of the value in source order: "P", "x" or "e" for a result that is null, the side taken)
FORMS = {
    "direct":  (("P",), "P"),
    "paren":   (("P",), "P"),
    "left":    (("P", "x"), "P"),
    "right":   (("x", "P"), "P"),
    "other":   (("x", "P"), "x"),
    "coleft":  (("P", "x"), "P"),
    "coright": (("e", "P"), "P"),
    "safe":    (("P",), "P"),
}
CHOICES = ("left", "right", "other", "coleft", "coright")

# use: what it needs, what it lends and what it calculates.
#
#   needs   write      a writable object behind the reference
#           slot       a place whose value can be replaced (the slot of the reference)
#           place      P itself as a mut argument
#           bindable   ref binds P itself; bindfield, bindresult: a place below P, the result of a
#                      borrow method on P; the same with "mut": bindablemut, bindfieldmut, bindresultmut
#           target     P itself as the target of an assignment
#           plain      no `?.` on the path: a target, a mut argument or ref mut
#           owned      the value may be moved out into an own variable; shared: a copy of the reference
#           never      a borrow is never moved
#   loan    (mode, until, rule): the origin of P is lent in this mode until the second operand has been
#           passed (None: it ends before the second operand)
#   rules   what a message about a missing permission may name besides the cause
WRITE = ("write",)
USES = {
    "bump":      (WRITE, None, ("R-5.10",)),
    "next":      (WRITE, None, ("R-5.10",)),
    "add":       (WRITE, ("mut", "R-5.10", ("R-5.10/a", "R-5.10/b")), ("R-5.10",)),
    "step":      (WRITE, ("mut", "R-5.24", ("R-5.24/b",)), ("R-5.10",)),
    "stepbind":  (WRITE + ("bindresult",), ("mut", "R-5.24", ("R-5.24/a", "R-5.24/k")), ("R-5.10",)),
    "slotarg":   (WRITE + ("plain",), ("mut", "R-5.24", ("R-5.24/b", "R-5.24/q")), ("R-5.10",)),
    "slotrepl":  (WRITE + ("plain",), ("mut", "R-5.24", ("R-5.24/b", "R-5.24/q")), ("R-5.10",)),
    "slotbind":  (WRITE + ("bindresult",), ("mut", "R-5.24", ("R-5.24/a", "R-5.24/k")), ("R-5.10",)),
    "slotbindmut": (WRITE + ("plain", "bindresultmut"), ("mut", "R-5.24", ("R-5.24/a", "R-5.24/k")), ("R-5.10",)),
    "menext":    (WRITE, ("mut", "R-5.24", ("R-5.24/b", "R-5.24/g")), ("R-5.10",)),
    "meset":     (WRITE + ("plain",), ("mut", "R-5.24", ("R-5.24/b", "R-8.4/n")), ("R-5.10",)),
    "mebind":    (WRITE + ("bindresult",), ("mut", "R-5.24", ("R-5.24/a", "R-5.24/k")), ("R-5.10",)),
    "mebindmut": (WRITE + ("plain", "bindresultmut"), ("mut", "R-5.24", ("R-5.24/a", "R-5.24/k")), ("R-5.10",)),
    "memove":    (WRITE + ("never",), None, ("R-5.10",)),
    "meshare":   (WRITE + ("never",), None, ("R-5.10",)),
    "move":      (("owned",), None, ()),
    "share":     (("shared",), None, ()),
    "fset":      (WRITE + ("plain",), ("start", "R-8.4", ("R-8.4/n",)), ("R-5.13", "R-8.19")),
    "fadd":      (WRITE + ("plain",), ("start", "R-8.4", ("R-8.4/n", "R-8.4/m")), ("R-5.13", "R-8.19", "R-8.20")),
    "finc":      (WRITE + ("plain",), None, ("R-5.13", "R-8.19", "R-8.8")),
    "frepl":     (WRITE + ("plain",), ("start", "R-8.4", ("R-8.4/x", "R-8.4/n")), ("R-5.7", "R-5.9")),
    "farg":      (WRITE + ("plain",), ("mut", "R-5.9", ("R-5.9/c", "R-5.9/e")), ("R-5.9", "R-8.19")),
    "fbind":     (("bindfield",), ("ro", "R-5.17", ("R-5.17/c", "R-5.17/f")), ()),
    "fbindmut":  (WRITE + ("plain", "bindfieldmut"), ("mut", "R-5.17", ("R-5.17/c", "R-5.17/f")), ("R-5.17",)),
    "argobj":    (("place", "write", "borrowed"), ("mut", "R-5.9", ("R-5.9/c",)), ("R-5.9", "R-8.19")),
    "argref":    (("place", "slot"), ("mut", "R-5.9", ("R-5.9/c",)), ("R-5.9", "R-8.19")),
    "bind":      (("bindable",), ("ro", "R-5.17", ("R-5.17/c", "R-5.17/f")), ()),
    "bindmut":   (("bindablemut", "write", "borrowed"), ("mut", "R-5.17", ("R-5.17/c", "R-5.17/f")), ("R-5.17",)),
    "repl":      (("place", "slot"), None, ("R-5.7", "R-5.9")),
    "assign":    (("target", "slot"), None, ("R-8.19", "R-5.12")),
    "peek":      ((), None, ()),
    "look":      ((), ("ro", "R-5.24", ("R-5.24/b",)), ()),
    "lookbind":  (("bindresult",), ("ro", "R-5.24", ("R-5.24/a", "R-5.24/k")), ()),
    "argro":     ((), ("ro", "R-5.9", ("R-5.9/c", "R-5.9/e")), ()),
    "read":      ((), None, ()),
}
# the uses that bind a name: their loans, also the one of the origin, last to the end of the block
BINDS = ("stepbind", "slotbind", "slotbindmut", "mebind", "mebindmut", "fbind", "fbindmut", "bind", "bindmut", "lookbind")

# what a message may name besides R-8.19 and R-6.16 when a `?.` lies on the path; a call behind `?.` has
# a nullable result, which is no `i64` either (R-6.1)
SAFE_RULES = {"slotarg": ("R-5.9", "R-6.1"), "farg": ("R-5.9",), "slotrepl": ("R-5.7", "R-5.9", "R-6.1"),
              "frepl": ("R-5.7", "R-5.9"), "slotbindmut": ("R-5.17", "R-6.1"), "fbindmut": ("R-5.17",)}

# second operand: (side whose base it touches, does it change it?)
SECONDS = {"none": None, "readh": ("P", False), "changeh": ("P", True), "readx": ("x", False), "changex": ("x", True)}

QUESTION = "F-33"


def slot_place(root):
    r = ROOTS[root]
    return Place(root, r.kind, True, r.kind in ("call_mut", "call_ro"), False, list(r.stmts), [r.why])


def sides(c):
    """The sides of the value: (name, slot place or None for a borrow of the object, object place)."""
    out = []
    for s in FORMS[c["form"]][0]:
        if s == "P":
            p = slot_place(ORIGINS[c["origin"]][0])
            if c["origin"] in OBJECT_ORIGINS:
                out.append((s, None, p))
                continue
        else:
            p = slot_place("call_ref" if s == "e" else OTHERS[c["other"]][0])
        out.append((s, p, behind(p)))
    return out


def loans(c):
    """The loans that exist while the second operand runs: (side, mode, rule, statements)."""
    out = []
    use, form = c["use"], c["form"]
    bound = use in BINDS
    for s in FORMS[form][0]:
        if s == "P":
            mode, block = ORIGINS[c["origin"]][2:4]
        else:
            mode, block = ("ro" if s == "e" else OTHERS[c["other"]][1]), False
        if mode:
            st = ["R-5.24/k"] if bound else ["R-5.17/f"] if block else ["R-5.24/b"]
            out.append((s, mode, "R-5.24", st + (["R-5.17/c"] if block else [])))
            if block:
                out.append((s, mode, "R-5.17", ["R-5.17/c"]))
        lent = USES[use][1]
        if lent is None:
            continue
        m, rule, st = lent
        if m == "start":
            # the target of an assignment lends nothing (R-8.4/s); only a choice at its beginning is
            # fixed already and stays lent for reading (R-8.4/n)
            if form not in CHOICES:
                continue
            m = "ro"
        if s == "P" and c["origin"] == "value":
            continue            # a value holds its own reference; no place is lent
        if mode:
            continue            # the slot is reached through the loan on its base variable
        out.append((s, m, rule, list(st)))
    return out


def permission(c):
    """Missing permissions: list of (state, rules, statements, reason)."""
    out = []
    form, use, origin = c["form"], c["use"], c["origin"]
    chosen = form in CHOICES
    needs, _, rules = USES[use]
    ps = sides(c)
    call = [s for s, slot, _ in ps if slot is not None and slot.kind in ("call_ro", "call_mut")]
    value = any(slot is not None and slot.kind == "temp" for _, slot, _ in ps)

    def deny(rs, st, why):
        out.append((NO, list(rs) + list(rules), list(st), why))

    for need in needs:
        if need == "write":
            for s, slot, obj in ps:
                cap = capabilities(obj, True)["mutate"]
                if cap.state == NO:
                    deny(cap.rules, cap.stmts, f"{s}: {cap.why}")
        elif need == "plain":
            if form == "safe":
                deny(("R-8.19", "R-6.16") + SAFE_RULES.get(use, ()), ("R-8.19/c", "R-5.24/j"),
                     "über ?. ist nichts Ziel, mut-Argument oder ref mut")
        elif need == "never":
            deny(("R-5.24", "R-5.3", "V-9"), ("R-5.24/c", "R-5.3/c"), "ein Borrow-Ergebnis wird nicht verschoben")
        elif need == "owned":
            deny(("R-5.3", "V-9", "R-5.24"), ("R-5.3/c",) if origin in OBJECT_ORIGINS else ("R-5.3/a",),
                 "aus einem geteilten oder geliehenen Wert wird kein eigener")
        elif need == "shared":
            if origin in OBJECT_ORIGINS:
                deny(("R-5.3", "V-9", "R-5.24"), ("R-5.3/c",), "ein Borrow des Objekts hat keinen Speichertyp")
        elif need == "place":
            if chosen or value:
                deny(("R-8.19", "R-5.9"), ("R-8.19/u",), "ein berechneter Wert ist kein Ort für ein mut-Argument")
        elif need == "target":
            if chosen:
                deny(("R-8.19",), ("R-8.19/v",), "eine Auswahl ist kein Ziel")
            elif call or value:
                deny(("R-8.19", "R-5.24"), ("R-8.19/k", "R-8.19/ad", "R-5.24/h"), "ein Aufruf ist kein Zuweisungsziel")
        elif need == "slot":
            for s, slot, obj in ps:
                cap = capabilities(obj, True)["replace"] if slot is None else capabilities(slot, False)["replace"]
                if slot is None:
                    deny(tuple(cap.rules) + ("V-9", "R-5.3"), tuple(cap.stmts) + ("R-5.12/a",),
                         f"{s}: ein Borrow des Objekts ist nicht der Ort des Verweises")
                elif cap.state == NO:
                    deny(cap.rules, cap.stmts, f"{s}: {cap.why}")
        elif need == "borrowed":
            # `mut P` and `ref mut` on a result `ref T` itself: R-5.24/f makes the object behind the
            # reference a place of its own, but R-8.19/q and R-5.24/i name only results `ref mut T`
            if not chosen and ps[0][1] is not None and ps[0][1].kind == "call_ro":
                out.append((None, [], ["R-5.24/f", "R-5.24/i", "R-8.19/q"],
                            "ein Ergebnis ref T mit T = shared C als mut-Argument oder mit ref mut"))
        elif need in ("bindable", "bindablemut"):
            if chosen or value:
                deny(("R-5.17", "R-5.24"), ("R-5.17/e",), "eine Auswahl und ein Zwischenwert sind kein Ort zum Binden")
        elif need in ("bindresult", "bindresultmut"):
            if chosen or value:
                deny(("R-5.24", "R-5.17"), ("R-5.24/l", "R-5.17/e"),
                     "der Borrow geht von einem berechneten Wert aus")
        elif need == "bindfield":
            pass    # a value of type shared T lies on the path of every form (R-5.24/m, F-16)
        elif need == "bindfieldmut":
            if chosen or value:
                deny(("R-5.24", "R-5.17"), ("R-5.24/m",), "ref mut bindet nicht unter einem berechneten Wert")
            elif ps[0][1] is not None and ps[0][1].kind == "call_ro":
                out.append((None, [], ["R-5.24/f", "R-5.24/i"], "ref mut auf ein Feld hinter einem Ergebnis ref T mit T = shared C"))
        else:
            raise ValueError(need)
    return out


def judge(c):
    found = permission(c)
    stmts = dedup(list(ORIGINS[c["origin"]][4]) + [x for _, _, obj in sides(c) for x in obj.stmts]
                  + (["R-5.24/e"] if c["form"] in CHOICES or c["form"] == "paren" else []))
    errors = [f for f in found if f[0] == NO]
    second = SECONDS[c["second"]]
    if second:
        side, changes = second
        for s, mode, rule, st in loans(c):
            if (s == "P") == (side == "P") and (changes or mode == "mut"):
                errors.append((NO, [rule], st, f"{s}: der zweite Operand widerspricht der Leihe ({mode})"))
    if errors:
        return {"verdict": "error", "rules": dedup([r for f in errors for r in f[1]]),
                "statements": dedup([x for f in errors for x in f[2]]), "reason": "; ".join(f[3] for f in errors)}
    if found:
        return {"verdict": "open", "statements": dedup([x for f in found for x in f[2]]),
                "reason": f"{CLASS_UNDETERMINED} ({QUESTION}): " + "; ".join(f[3] for f in found)}
    return {"verdict": "ok", "output": output(c), "statements": stmts, "reason": "Schreibrecht und Leihen erlauben es"}


# ---------------------------------------------------------------------------------------------
# What an accepted case prints: r (what the use yields), the object a that the origin starts with, the
# object behind the reference of the origin, the one behind the other side, the counter of the base h

A0, X0, K0 = 10, 20, 1
NEW_REF, NEW_VALUE, NONE_SECOND, BIND_VALUE = 7, 40, 5, 6


def output(c):
    n = {"a": A0, "x": X0}          # the objects
    ref = {"P": "a", "x": "x"}      # what the references of the two sides point to
    k = {"P": K0, "x": K0}          # the counters of the base variables
    use, second = c["use"], c["second"]
    taken = FORMS[c["form"]][1]
    counted = {"P": c["origin"] != "var", "x": c["form"] == "coright" or c["other"] == "result"}

    def fresh(name, number):
        n[name] = number
        return name

    def operand():
        if second == "none":
            return NONE_SECOND
        side, changes = SECONDS[second]
        if counted[side]:
            k[side] += 1 if changes else 0
            return k[side]
        if changes:
            ref[side] = fresh("new", NEW_VALUE)
        return n[ref[side]]

    # the start of the path is fixed before the second operand, except a plain variable as the start of
    # a target: its place is determined after the value (R-8.4/a, R-8.4/l)
    late = c["form"] in ("direct", "paren") and c["origin"] == "var"
    obj = ref[taken]
    r = 0
    if use == "bump":
        n[obj] += 1
    elif use in ("next", "step", "menext"):
        n[obj] += 1
        r = n[obj]
        r += operand()
    elif use == "add":
        n[obj] += operand()
        r = n[obj]
    elif use == "stepbind":
        n[obj] += 1
        r = n[obj] + operand()
    elif use in ("slotarg", "farg"):
        r = n[obj] = operand()
    elif use in ("slotrepl", "frepl"):
        v = operand()
        if use == "frepl" and late:
            obj = ref[taken]
        r, n[obj] = n[obj], v
    elif use in ("slotbind", "mebind", "fbind", "bind", "lookbind", "look", "peek", "read"):
        r = n[obj]
        r += operand()
    elif use in ("slotbindmut", "fbindmut"):
        n[obj] = BIND_VALUE
        r = BIND_VALUE + operand()
    elif use in ("mebindmut", "bindmut"):
        n[obj] += 1
        r = n[obj] + operand()
    elif use == "argro":
        r = n[obj]
        r += operand()
    elif use == "argobj":
        n[obj] += operand()
        r = n[obj]
    elif use == "argref":
        ref[taken] = fresh("new", n[obj] + operand())
        r = n["new"]
    elif use == "meset" or use == "fset":
        v = operand()
        n[ref[taken] if late and use == "fset" else obj] = v
    elif use == "fadd":
        old = n[obj]
        v = operand()
        n[ref[taken] if late else obj] = old + v
    elif use == "finc":
        n[obj] += 1
    elif use == "share":
        n[obj] += 1
        r = n[obj]
    elif use == "repl":
        r = n[obj]
        ref[taken] = fresh("new", NEW_REF)
    elif use == "assign":
        ref[taken] = fresh("new", NEW_REF)
    else:
        raise ValueError(use)
    if c["form"] in ("left", "right", "other", "coleft"):
        other = n[ref["x"]]
    else:
        other = 0
    return [r, n["a"], n[ref["P"]], other, k["P"] if counted["P"] else 0]
