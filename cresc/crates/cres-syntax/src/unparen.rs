//! Gruppierungsklammern (R-8.6): Klammern ändern nur die Gruppierung. Der Parser behält sie als
//! `ExprKind::Paren`, damit der Syntaxbaum dem Text folgt (`cresc ast`, Vergleich mit crescc);
//! vor der Prüfung entfernt [`strip`] jeden Klammerknoten, der nur gruppiert. Prüfung und
//! Interpreter sehen dann `(x)`, `((x))` und `x` gleich, statt jede Stelle einzeln auf `Paren`
//! zu prüfen. Gleichwertig zu `cres-compiler/front/src/compiler/syntax/Unparen.cres`.
//!
//! Es bleiben nur Klammern, die laut Spezifikation etwas bedeuten:
//! - um den Aufgerufenen eines Aufrufs: `(a.m)(x)` ruft den Funktionswert im Feld `m` (R-10.16),
//!   `a.m(x)` die Methode `m`;
//! - um eine Kette mit `?.`: `(a?.b).c` bricht die Kurzschlusskette (R-6.16);
//! - um ein Zahlliteral hinter einem Minus: `-128` ist ein Literal, `-(128)` die Negation des
//!   Literals 128 (R-4.7).

use crate::ast::*;

/// Entfernt in der ganzen Datei die Klammerknoten, die nur gruppieren.
pub fn strip(unit: &mut CompilationUnit) {
    for decl in &mut unit.decls {
        match decl {
            TopDecl::Class(c) => members(&mut c.members),
            TopDecl::Mixin(m) => members(&mut m.members),
            TopDecl::Enum(_) => {}
            TopDecl::Main(m) => block(&mut m.body.stmts),
        }
    }
}

fn members(ms: &mut [ClassMember]) {
    for m in ms {
        match m {
            ClassMember::Field(f) => {
                if let Some(e) = &mut f.init {
                    expr(e, Role::Plain);
                }
            }
            ClassMember::Method(md) => {
                if let Some(b) = &mut md.body {
                    block(&mut b.stmts);
                }
            }
            ClassMember::Constructor(c) => {
                if let Some(args) = &mut c.base_args {
                    for a in args {
                        expr(&mut a.expr, Role::Plain);
                    }
                }
                block(&mut c.body.stmts);
            }
            ClassMember::Destructor(b, _) | ClassMember::Copy(_, b, _) => block(&mut b.stmts),
            ClassMember::Access(..) | ClassMember::Import(_) => {}
        }
    }
}

fn block(stmts: &mut [Stmt]) {
    for s in stmts {
        stmt(s);
    }
}

fn stmt(s: &mut Stmt) {
    match &mut s.kind {
        StmtKind::Block(b) => block(&mut b.stmts),
        StmtKind::LocalVar(d) => {
            if let Some(e) = &mut d.init {
                expr(e, Role::Plain);
            }
        }
        StmtKind::Ref { init, .. } => expr(init, Role::Plain),
        StmtKind::Tuple(d) => expr(&mut d.init, Role::Plain),
        StmtKind::Expr(es) => expr_stmt(es),
        StmtKind::Discard(e) | StmtKind::Throw(e) => expr(e, Role::Plain),
        StmtKind::If { cond, then, otherwise } => {
            expr(cond, Role::Plain);
            stmt(then);
            if let Some(o) = otherwise {
                stmt(o);
            }
        }
        StmtKind::While { cond, body } => {
            expr(cond, Role::Plain);
            stmt(body);
        }
        StmtKind::DoWhile { body, cond } => {
            stmt(body);
            expr(cond, Role::Plain);
        }
        StmtKind::For { init, cond, update, body } => {
            match init {
                Some(ForInit::Var(d)) => {
                    if let Some(e) = &mut d.init {
                        expr(e, Role::Plain);
                    }
                }
                Some(ForInit::Tuple(d)) => expr(&mut d.init, Role::Plain),
                Some(ForInit::Exprs(es)) => {
                    for e in es {
                        expr_stmt(e);
                    }
                }
                None => {}
            }
            if let Some(c) = cond {
                expr(c, Role::Plain);
            }
            for u in update {
                expr_stmt(u);
            }
            stmt(body);
        }
        StmtKind::ForEach { iter, body, .. } | StmtKind::ForEachParts { iter, body, .. } => {
            expr(iter, Role::Plain);
            stmt(body);
        }
        StmtKind::Switch { subject, cases } => {
            expr(subject, Role::Plain);
            for c in cases {
                block(&mut c.body);
            }
        }
        StmtKind::Return { value, .. } => {
            if let Some(v) = value {
                expr(v, Role::Plain);
            }
        }
        StmtKind::Break | StmtKind::Continue => {}
        StmtKind::Try { body, catches, finally } => {
            block(&mut body.stmts);
            for c in catches {
                block(&mut c.body.stmts);
            }
            if let Some(f) = finally {
                block(&mut f.stmts);
            }
        }
    }
}

fn expr_stmt(es: &mut ExprStmt) {
    match es {
        ExprStmt::Assign { target, value, .. } => {
            expr(target, Role::Plain);
            expr(value, Role::Plain);
        }
        ExprStmt::Expr(e) | ExprStmt::Void(e) => expr(e, Role::Plain),
    }
}

/// Wo ein Ausdruck steht: davon hängt ab, ob Klammern um ihn etwas bedeuten.
#[derive(Clone, Copy, PartialEq)]
enum Role {
    Plain,
    Callee,
    Negated,
}

fn expr(e: &mut Expr, role: Role) {
    loop {
        let ExprKind::Paren(inner) = &e.kind else { break };
        if role == Role::Callee || (role == Role::Negated && number_inside(inner)) || safe_chain(inner) {
            break;
        }
        let ExprKind::Paren(inner) = std::mem::replace(&mut e.kind, ExprKind::This) else { unreachable!() };
        *e = *inner;
    }
    parts(e);
}

fn parts(e: &mut Expr) {
    match &mut e.kind {
        ExprKind::Literal(_) | ExprKind::Name(_) | ExprKind::This | ExprKind::Base | ExprKind::Static(_) => {}
        ExprKind::Paren(x) | ExprKind::Copy(x) | ExprKind::PostInc(x) | ExprKind::PostDec(x) => expr(x, Role::Plain),
        ExprKind::Unary { op, expr: x } => {
            let role = if *op == UnaryOp::Neg { Role::Negated } else { Role::Plain };
            expr(x, role);
        }
        ExprKind::Cast { expr: x, .. } | ExprKind::As { expr: x, .. } => expr(x, Role::Plain),
        ExprKind::Tuple(xs) | ExprKind::Array(xs) => {
            for x in xs {
                expr(x, Role::Plain);
            }
        }
        ExprKind::New { args, .. } => {
            for a in args {
                expr(&mut a.expr, Role::Plain);
            }
        }
        ExprKind::Lambda { body, .. } => match body {
            LambdaBody::Expr(x) => expr(x, Role::Plain),
            LambdaBody::Block(b) => block(&mut b.stmts),
        },
        ExprKind::Binary { left, right, .. } | ExprKind::Coalesce { left, right } => {
            expr(left, Role::Plain);
            expr(right, Role::Plain);
        }
        ExprKind::Conditional { cond, then, otherwise } => {
            expr(cond, Role::Plain);
            expr(then, Role::Plain);
            expr(otherwise, Role::Plain);
        }
        ExprKind::Member { object, .. } => expr(object, Role::Plain),
        ExprKind::Call { callee, args, .. } => {
            expr(callee, Role::Callee);
            for a in args {
                expr(&mut a.expr, Role::Plain);
            }
        }
        ExprKind::Index { object, index, .. } => {
            expr(object, Role::Plain);
            expr(index, Role::Plain);
        }
        ExprKind::Slice { object, from, to, .. } => {
            expr(object, Role::Plain);
            if let Some(f) = from {
                expr(f, Role::Plain);
            }
            if let Some(t) = to {
                expr(t, Role::Plain);
            }
        }
    }
}

/// ein Zahlliteral, auch in weiteren Klammern
fn number_inside(e: &Expr) -> bool {
    match &e.kind {
        ExprKind::Paren(x) => number_inside(x),
        ExprKind::Literal(Literal::Int(..) | Literal::Float(..)) => true,
        _ => false,
    }
}

/// eine Zugriffskette, die ein `?.` enthält
fn safe_chain(e: &Expr) -> bool {
    match &e.kind {
        ExprKind::Member { object, safe, .. } => *safe || safe_chain(object),
        ExprKind::Call { callee: x, .. } | ExprKind::Index { object: x, .. } | ExprKind::Slice { object: x, .. } | ExprKind::Paren(x) => {
            safe_chain(x)
        }
        _ => false,
    }
}
