"""Class tables and questions as JSON for the Lean version (M71, fr-model/lean/Transfer).

One program is one line: {"decls": [...], "queries": [{"params": [...], "type": T}]}. A type is the list
[q, form, name or length if the form has one, type arguments...]; q is 1 for `T?`. A constraint is a type or the
text of a built-in one.
"""

import json


def ty(t, q=0):
    form = t[0]
    if form == "nullable":
        return ty(t[1], 1)
    if form in ("prim", "param"):
        return [q, form, t[1]]
    if form == "class":
        return [q, form, t[1], *map(ty, t[2])]
    if form == "array":
        return [q, form, t[2], ty(t[1])]
    if form == "tuple":
        return [q, form, *map(ty, t[1])]
    if form == "func":
        return [q, form, *map(ty, t[1]), ty(t[2])]
    assert form in ("vector", "shared", "weak"), t
    return [q, form, ty(t[1])]


def params(ps):
    return [{"name": u, "bounds": [b if isinstance(b, str) else ty(b) for b in bounds]} for u, bounds in ps]


def program(p):
    return [{"name": d.name, "kind": d.kind, "params": params(d.params),
             "supers": [ty(s) for s in ([d.base] if d.base else []) + d.imports],
             "fields": [ty(f) for f in d.fields], "new": d.new} for d in p.decls.values()]


def to_json(p, queries):
    """queries: [(type, [(type parameter, [constraint])])]"""
    return json.dumps({"decls": program(p), "queries": [{"params": params(ps), "type": ty(t)} for t, ps in queries]},
                      ensure_ascii=False, separators=(",", ":"))
