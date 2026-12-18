"""Syntaxbaum eines FCres-Programms als JSON für die Lean-Fassung (M56, fr-model/lean).

Der Python-Parser liefert den Baum; `fcres-lean` liest ihn ein. Ein Ort ist eine Liste
[x, f1, …, fn]. `formut` (Erweiterung des Modells aus M40) gehört nicht zum Kalkül und wird mit
`Unsupported` abgelehnt.
"""

import json

from . import ast as A


class Unsupported(Exception):
    pass


def ty(t):
    return {"k": "int"} if t.kind == "int" else {"k": t.kind, "c": t.cls}


def place(p):
    return list(p)


def expr(e):
    if isinstance(e, A.Num):
        return {"t": "num", "ln": e.line, "v": e.value}
    if isinstance(e, A.Copy):
        return {"t": "copy", "ln": e.line, "p": place(e.place)}
    if isinstance(e, A.Move):
        return {"t": "move", "ln": e.line, "x": e.var}
    if isinstance(e, A.New):
        return {"t": "new", "ln": e.line, "c": e.cls, "args": [expr(a) for a in e.args]}
    if isinstance(e, A.Share):
        return {"t": "share", "ln": e.line, "e": expr(e.expr)}
    if isinstance(e, A.Demote):
        return {"t": "demote", "ln": e.line, "e": expr(e.expr)}
    if isinstance(e, A.Replace):
        return {"t": "replace", "ln": e.line, "p": place(e.place), "e": expr(e.expr)}
    if isinstance(e, A.Call):
        return {"t": "call", "ln": e.line, "p": place(e.place), "m": e.method,
                "args": [expr(a) for a in e.args]}
    if isinstance(e, A.BinOp):
        return {"t": "bin", "ln": e.line, "op": e.op, "a": expr(e.left), "b": expr(e.right)}
    if isinstance(e, A.BorrowArg):
        return {"t": "brw", "ln": e.line, "k": e.kind, "p": place(e.place)}
    raise Unsupported(type(e).__name__)


def stmts(ss):
    return [stmt(s) for s in ss]


def stmt(s):
    if isinstance(s, A.Decl):
        return {"s": "decl", "ln": s.line, "ty": ty(s.type), "x": s.var, "e": expr(s.expr)}
    if isinstance(s, A.AssignVar):
        return {"s": "asgV", "ln": s.line, "x": s.var, "e": expr(s.expr)}
    if isinstance(s, A.AssignField):
        return {"s": "asgF", "ln": s.line, "p": place(s.place), "e": expr(s.expr)}
    if isinstance(s, A.ExprStmt):
        return {"s": "expr", "ln": s.line, "e": expr(s.expr)}
    if isinstance(s, A.Print):
        return {"s": "print", "ln": s.line, "e": expr(s.expr)}
    if isinstance(s, A.If):
        return {"s": "if", "ln": s.line, "p": place(s.cond), "a": stmts(s.then), "b": stmts(s.els)}
    if isinstance(s, A.While):
        return {"s": "while", "ln": s.line, "p": place(s.cond), "body": stmts(s.body)}
    if isinstance(s, A.Borrow):
        return {"s": "borrow", "ln": s.line, "x": s.var, "k": s.kind, "p": place(s.place),
                "body": stmts(s.body)}
    if isinstance(s, A.BorrowCall):
        return {"s": "bcall", "ln": s.line, "x": s.var, "call": expr(s.call), "body": stmts(s.body)}
    if isinstance(s, A.Upgrade):
        return {"s": "upgrade", "ln": s.line, "x": s.var, "p": place(s.place),
                "a": stmts(s.then), "b": stmts(s.els)}
    if isinstance(s, A.Unpack):
        return {"s": "unpack", "ln": s.line, "xs": [[ty(t), x] for t, x in s.vars], "y": s.var}
    raise Unsupported(type(s).__name__)


def method(m):
    return {"name": m.name, "ret": ty(m.ret), "params": [[ty(t), x] for t, x in m.params],
            "mode": m.mode, "body": stmts(m.body), "ret_expr": expr(m.ret_expr), "ln": m.line}


def cls(c):
    return {"name": c.name, "base": c.base, "fields": [[ty(t), f] for t, f in c.fields],
            "methods": [method(m) for m in c.methods.values()],
            "dtor": None if c.destructor is None else stmts(c.destructor), "ln": c.line}


def program(p):
    return {"classes": [cls(c) for c in p.classes.values()], "main": stmts(p.main)}


def to_json(p):
    """Eine Zeile JSON; wirft Unsupported, wenn das Programm über den Kalkül hinausgeht."""
    return json.dumps(program(p), ensure_ascii=False, separators=(",", ":"))
