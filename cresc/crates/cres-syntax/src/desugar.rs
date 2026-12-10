//! M39 (Kapitel 13, R-13.109 bis R-13.113): verschmolzene Ketten. Dieselbe Umschreibung wie
//! `cres-compiler/front/src/compiler/syntax/Desugar.cres`, Schritt für Schritt und mit
//! denselben Namen (`$seqN`, kein Bezeichner, den ein Programm schreiben kann), damit beide Compiler dieselben Meldungen an denselben Stellen
//! geben. Eine Kette wie `xs.seq().filter(p).map(f).sum()` oder
//! `for (T x : Seq::range(0, n).take(3))` wird vor der Prüfung in eine Schleife umgeschrieben,
//! die nur bestehende Sprachmittel benutzt; die Lambdas der Stufen werden eingesetzt.
//!
//! Erzeugte Knoten stehen an der Stelle der Kette. Damit Angaben, die `cresc` nach Stellen
//! ablegt (Deklarationen, Aufrufe), nicht zusammenfallen, trägt jede erzeugte Stelle in den
//! oberen Bits der Spalte eine laufende Nummer ([`Span::real`] blendet sie aus).

use crate::ast::*;
use crate::lexer::SPAN_SYNTH;
use std::collections::HashSet;

/// Was die Umschreibung angetroffen hat (M41): Grundlage für den Abgleich nach dem Typ
/// (`cres-sema`, `settle_chains`).
#[derive(Default, Clone, Copy, Debug)]
pub struct ChainInfo {
    /// eine Kette beginnt mit `x.seq()`
    pub seq: bool,
    /// eine Kette beginnt mit `Seq::range` (kurze Form)
    pub range: bool,
    /// eine Quelle mit Wirkung wurde vor der Schleife gebunden
    pub bound: bool,
}

impl ChainInfo {
    pub fn any(&self) -> bool {
        self.seq || self.range || self.bound
    }
}

/// Schlüssel einer Rückmeldung: Art (`s` keine Kette: eigene Methode `seq`, `r` keine Kette:
/// `Seq` ist nicht `cres.core.Seq`, `b` die gebundene Quelle ist ein Ort) und Stelle des
/// Bezeichners `seq` bzw. `range` im Quelltext
pub fn key(kind: char, at: Span) -> String {
    let at = at.real();
    format!("{kind}{}:{}", at.line, at.col)
}

/// Schreibt alle Ketten der Datei um.
pub fn chains(unit: &mut CompilationUnit) -> ChainInfo {
    chains_with(unit, &HashSet::new())
}

/// Wie [`chains`], mit den Rückmeldungen der Prüfung (M41, [`key`]): ein Anfang, den sie
/// nennt, ist keine Kette, eine gebundene Quelle, die sie nennt, wird mit `ref` gebunden.
pub fn chains_with(unit: &mut CompilationUnit, fb: &HashSet<String>) -> ChainInfo {
    let mut fb = fb.clone();
    // ein Alias auf cres.core.Seq (using R = cres.core.Seq;) gilt wie der volle Name
    for u in &unit.usings {
        let parts: Vec<&str> = u.target.parts.iter().map(|p| p.name.as_str()).collect();
        if let Some(a) = &u.alias {
            if parts == ["cres", "core", "Seq"] {
                fb.insert(format!("={}", a.name));
            }
        }
    }
    let mut d = Desugar {
        fb,
        info: ChainInfo::default(),
        next_id: unit.next_id,
        synth: 0,
        counter: 0,
        at: Span { line: 0, col: 0 },
        pre: Vec::new(),
        range_pre: Vec::new(),
        body: Vec::new(),
        post: Vec::new(),
        cur: String::new(),
        cur_owned: false,
        elem: String::new(),
        stop: String::new(),
        take_seen: false,
        need_scope: false,
        rlo: String::new(),
        rhi: String::new(),
        rst: String::new(),
        rtop: String::new(),
        sites: Vec::new(),
    };
    for decl in &mut unit.decls {
        match decl {
            TopDecl::Class(c) => d.members(&mut c.members),
            TopDecl::Mixin(m) => d.members(&mut m.members),
            TopDecl::Enum(_) => {}
            TopDecl::Main(m) => d.walk_block(&mut m.body.stmts),
        }
    }
    unit.literals.append(&mut d.sites);
    unit.next_id = d.next_id;
    d.info
}

// ------------------------------------------------------------------ Erkennung

fn is_stage(m: &str, n: usize) -> bool {
    matches!(m, "filter" | "map" | "mapNotNull" | "takeWhile" | "skipWhile" | "take" | "skip") && n == 1
}

fn is_terminal(m: &str, n: usize) -> bool {
    match m {
        "count" | "sum" | "min" | "max" | "first" | "last" | "toVector" => n == 0,
        "any" | "all" | "none" | "forEach" | "find" | "join" => n == 1,
        "fold" => n == 2,
        _ => false,
    }
}

/// `x.m(args)` ohne `?.`: (Name, Empfänger, Argumente)
fn method_of(e: &Expr) -> Option<(&str, &Expr, &[Arg])> {
    if let ExprKind::Call { callee, args } = &e.kind {
        if let ExprKind::Member { object, name, safe: false, .. } = &callee.kind {
            return Some((name.name.as_str(), object, args));
        }
    }
    None
}

fn plain_args(args: &[Arg]) -> bool {
    args.iter().all(|a| !a.borrow_mut)
}

/// Bezeichner `seq` eines Aufrufs `x.seq()`
fn seq_ident(e: &Expr) -> Option<&Ident> {
    if let ExprKind::Call { callee, args } = &e.kind {
        if let ExprKind::Member { name, safe: false, .. } = &callee.kind {
            if name.name == "seq" && args.is_empty() {
                return Some(name);
            }
        }
    }
    None
}

/// Anfang einer Kette: `x.seq()` oder `Seq::range(from, to[, step])`, außer die Prüfung hat
/// gemeldet, dass es keiner ist (M41)
fn is_base(fb: &HashSet<String>, e: &Expr) -> bool {
    if let Some(id) = seq_ident(e) {
        return fb.is_empty() || !fb.contains(&key('s', id.span));
    }
    let ExprKind::Call { callee, args } = &e.kind else { return false };
    let ExprKind::Static(sr) = &callee.kind else { return false };
    if sr.member.name != "range" {
        return false;
    }
    let StaticOwner::Named(tn) = &sr.owner else { return false };
    // Seq, ausgeschrieben cres.core.Seq oder ein Alias darauf
    let parts: Vec<&str> = tn.name.parts.iter().map(|p| p.name.as_str()).collect();
    let alias = parts.len() == 1 && fb.contains(&format!("={}", parts[0]));
    if !tn.args.is_empty() || (parts != ["Seq"] && parts != ["cres", "core", "Seq"] && !alias) {
        return false;
    }
    if parts == ["Seq"] && !fb.is_empty() && fb.contains(&key('r', sr.member.span)) {
        return false;
    }
    (args.len() == 2 || args.len() == 3) && plain_args(args)
}

fn is_source(fb: &HashSet<String>, e: &Expr) -> bool {
    if is_base(fb, e) {
        return true;
    }
    match method_of(e) {
        Some((m, recv, args)) if is_stage(m, args.len()) && plain_args(args) => is_source(fb, recv),
        _ => false,
    }
}

fn is_terminal_chain(fb: &HashSet<String>, e: &Expr) -> bool {
    match method_of(e) {
        Some((m, recv, args)) if is_terminal(m, args.len()) && plain_args(args) => is_source(fb, recv),
        _ => false,
    }
}

/// R-8.6: Gruppierungsklammern um einen Anfang mit Stufen sind durchsichtig, etwa in
/// `(xs.seq()).count()`; entfernt werden sie nur, wenn sie eine Kette umschließen (um `x?.f()`
/// beenden Klammern die sichere Kette).
fn paren_source(fb: &HashSet<String>, e: &Expr) -> bool {
    match &e.kind {
        ExprKind::Paren(x) => match &x.kind {
            ExprKind::Paren(_) => paren_source(fb, x),
            _ => is_source(fb, x),
        },
        _ => false,
    }
}

fn unparen_into(fb: &HashSet<String>, e: &mut Expr) {
    while paren_source(fb, e) {
        let ExprKind::Paren(x) = std::mem::replace(&mut e.kind, ExprKind::This) else { unreachable!() };
        *e = *x;
    }
}

fn unparen_source(fb: &HashSet<String>, e: &mut Expr) {
    if let ExprKind::Call { callee, .. } = &mut e.kind {
        if let ExprKind::Member { object, safe: false, .. } = &mut callee.kind {
            unparen_into(fb, object);
            unparen_source(fb, object);
        }
    }
}

fn unparen_for(fb: &HashSet<String>, s: &mut Stmt) {
    if let StmtKind::ForEach { mutable: false, borrow_mut: false, iter, .. } = &mut s.kind {
        unparen_into(fb, iter);
    }
}

fn is_for_chain(fb: &HashSet<String>, s: &Stmt) -> bool {
    matches!(&s.kind, StmtKind::ForEach { mutable: false, borrow_mut: false, iter, .. } if is_source(fb, iter))
}

fn term_is(fb: &HashSet<String>, e: &Expr, want_for_each: bool) -> bool {
    is_terminal_chain(fb, e) && (method_of(e).map(|m| m.0) == Some("forEach")) == want_for_each
}

fn hoistable(fb: &HashSet<String>, s: &Stmt) -> bool {
    match &s.kind {
        StmtKind::LocalVar(d) => d.init.as_ref().is_some_and(|e| term_is(fb, e, false)),
        StmtKind::Return { borrow_mut: false, value: Some(v) } => term_is(fb, v, false),
        StmtKind::Expr(ExprStmt::Assign { target, op: AssignOp::Assign, value }) if matches!(target.kind, ExprKind::Name(_)) => term_is(fb, value, false),
        StmtKind::Expr(ExprStmt::Expr(e)) => term_is(fb, e, true),
        _ => false,
    }
}

/// Lässt sich das Lambda einsetzen? n Parameter ohne Markierung (bei `first_own` der erste
/// mit `own`), Rumpf ein Ausdruck
fn inlineable(f: &Expr, n: usize, first_own: bool) -> bool {
    match &f.kind {
        ExprKind::Lambda { own: false, params, body: LambdaBody::Expr(_) } => params_fit(params, n, first_own),
        _ => false,
    }
}

fn params_fit(ps: &[Param], n: usize, first_own: bool) -> bool {
    ps.len() == n && ps.iter().enumerate().all(|(i, p)| !p.mutable && (p.ty.ownership == Some(Ownership::Own)) == (first_own && i == 0) && (p.ty.ownership.is_none() || p.ty.ownership == Some(Ownership::Own)))
}

/// Grundtyp ohne Zusatz (i64, bool, string …)
fn is_prim(t: &VarType) -> bool {
    matches!(t, VarType::Type(Type { ownership: None, base: BaseType::Primitive(_), suffixes, .. }) if suffixes.is_empty())
}

fn has_jump_block(b: &Block) -> bool {
    b.stmts.iter().any(has_jump)
}

/// return, break oder continue (außer in inneren Lambdas)
fn has_jump(s: &Stmt) -> bool {
    match &s.kind {
        StmtKind::Return { .. } | StmtKind::Break | StmtKind::Continue => true,
        StmtKind::Block(b) => has_jump_block(b),
        StmtKind::If { then, otherwise, .. } => has_jump(then) || otherwise.as_ref().is_some_and(|o| has_jump(o)),
        StmtKind::While { body, .. } | StmtKind::DoWhile { body, .. } | StmtKind::For { body, .. } | StmtKind::ForEach { body, .. } => has_jump(body),
        StmtKind::Switch { cases, .. } => cases.iter().any(|c| c.body.iter().any(has_jump)),
        StmtKind::Try { body, catches, finally } => has_jump_block(body) || catches.iter().any(|c| has_jump_block(&c.body)) || finally.as_ref().is_some_and(has_jump_block),
        _ => false,
    }
}

fn is_loop(s: &Stmt) -> bool {
    matches!(s.kind, StmtKind::While { .. } | StmtKind::DoWhile { .. } | StmtKind::For { .. } | StmtKind::ForEach { .. })
}

/// continue, das die umgebende Schleife fortsetzt (nicht in einer inneren Schleife)
fn has_loop_continue(s: &Stmt) -> bool {
    match &s.kind {
        StmtKind::Continue => true,
        StmtKind::Block(b) => b.stmts.iter().any(has_loop_continue),
        StmtKind::If { then, otherwise, .. } => has_loop_continue(then) || otherwise.as_ref().is_some_and(|o| has_loop_continue(o)),
        StmtKind::Switch { cases, .. } => cases.iter().any(|c| c.body.iter().any(has_loop_continue)),
        StmtKind::Try { body, catches, finally } => {
            body.stmts.iter().any(has_loop_continue) || catches.iter().any(|c| c.body.stmts.iter().any(has_loop_continue)) || finally.as_ref().is_some_and(|f| f.stmts.iter().any(has_loop_continue))
        }
        _ => false,
    }
}

/// Endet die Anweisung auf jedem Weg mit break, continue, return oder throw?
fn always_jumps(s: &Stmt) -> bool {
    match &s.kind {
        StmtKind::Break | StmtKind::Continue | StmtKind::Return { .. } | StmtKind::Throw(_) => true,
        StmtKind::Block(b) => b.stmts.last().is_some_and(always_jumps),
        StmtKind::If { then, otherwise: Some(o), .. } => always_jumps(then) && always_jumps(o),
        _ => false,
    }
}

/// Ausdruck ohne Wirkung und ohne möglichen Programmfehler: Namen, Felder, Literale. Ein Element,
/// eine Rechnung, eine Umwandlung können scheitern und werden wie ein Aufruf genau einmal
/// ausgewertet, auch bei `take(0)` (R-13.110).
fn pure(e: &Expr) -> bool {
    match &e.kind {
        ExprKind::Literal(_) | ExprKind::Name(_) | ExprKind::This | ExprKind::Base | ExprKind::Static(_) => true,
        ExprKind::Call { .. } | ExprKind::New { .. } | ExprKind::PostInc(_) | ExprKind::PostDec(_) | ExprKind::Lambda { .. } => false,
        ExprKind::Index { .. } | ExprKind::Slice { .. } | ExprKind::Binary { .. } | ExprKind::Cast { .. } | ExprKind::As { .. } => false,
        ExprKind::Unary { op: UnaryOp::Not, expr } => pure(expr),
        ExprKind::Unary { .. } => false,
        ExprKind::Paren(x) | ExprKind::Copy(x) => pure(x),
        ExprKind::Tuple(xs) | ExprKind::Array(xs) => xs.iter().all(pure),
        ExprKind::Coalesce { left, right } => pure(left) && pure(right),
        ExprKind::Conditional { cond, then, otherwise } => pure(cond) && pure(then) && pure(otherwise),
        ExprKind::Member { object, .. } => pure(object),
    }
}

// ------------------------------------------------------------------ Umschreibung

struct Stage {
    name: String,
    args: Vec<Expr>,
}

#[derive(Default)]
struct Chain {
    src: Option<Expr>,
    /// Stelle des Bezeichners `seq` bzw. `range` (kurze Form), Schlüssel der Rückmeldungen
    seq_at: Option<Span>,
    range_at: Option<Span>,
    range: Vec<Expr>,
    stages: Vec<Stage>,
    term: String,
    targs: Vec<Expr>,
}

struct Desugar {
    /// Rückmeldungen der Prüfung (M41)
    fb: HashSet<String>,
    info: ChainInfo,
    next_id: u32,
    synth: u32,
    counter: u32,
    at: Span,
    pre: Vec<Stmt>,
    /// Grenzen von `Seq::range`: nach den Argumenten der Stufen und der Endoperation (R-13.110)
    range_pre: Vec<Stmt>,
    body: Vec<Stmt>,
    post: Vec<Stmt>,
    cur: String,
    cur_owned: bool,
    elem: String,
    stop: String,
    /// die Stufe take ist schon gesetzt (ein continue danach prüft den Abbruchmerker)
    take_seen: bool,
    /// die Kette bindet einen Funktionswert mit ref: Zustand und Schleife in einem eigenen Block
    need_scope: bool,
    rlo: String,
    rhi: String,
    rst: String,
    /// größter Wert, von dem aus der Schritt noch in i64 bleibt (i64::MAX - Schritt)
    rtop: String,
    sites: Vec<LiteralSite>,
}

fn dummy() -> Expr {
    Expr { kind: ExprKind::Literal(Literal::Null), span: Span { line: 0, col: 0 }, id: 0 }
}

fn dummy_stmt() -> Stmt {
    Stmt { kind: StmtKind::Break, span: Span { line: 0, col: 0 } }
}

impl Desugar {
    // -------------------------------------------------------------- Durchlauf

    fn members(&mut self, ms: &mut [ClassMember]) {
        for m in ms {
            match m {
                ClassMember::Field(f) => {
                    if let Some(e) = &mut f.init {
                        self.walk_expr(e);
                    }
                }
                ClassMember::Method(md) => {
                    if let Some(b) = &mut md.body {
                        self.walk_block(&mut b.stmts);
                    }
                }
                ClassMember::Constructor(c) => {
                    if let Some(args) = &mut c.base_args {
                        for a in args {
                            self.walk_expr(&mut a.expr);
                        }
                    }
                    self.walk_block(&mut c.body.stmts);
                }
                ClassMember::Destructor(b, _) | ClassMember::Copy(_, b, _) => self.walk_block(&mut b.stmts),
                ClassMember::Access(..) | ClassMember::Import(_) => {}
            }
        }
    }

    /// Anweisungsfolge: Ketten an der Spitze einer Anweisung werden ausgefaltet.
    fn walk_block(&mut self, stmts: &mut Vec<Stmt>) {
        let old = std::mem::take(stmts);
        for s in old {
            if hoistable(&self.fb, &s) {
                self.hoist(s, stmts);
                continue;
            }
            let mut s = s;
            self.walk_stmt(&mut s);
            unparen_for(&self.fb, &mut s);
            if is_for_chain(&self.fb, &s) {
                let f = self.for_loop(s);
                stmts.push(f);
            } else {
                stmts.push(s);
            }
        }
    }

    /// Unteranweisung (nicht in einer Folge)
    fn sub_stmt(&mut self, s: &mut Stmt) {
        self.walk_stmt(s);
        unparen_for(&self.fb, s);
        if is_for_chain(&self.fb, s) {
            let f = std::mem::replace(s, dummy_stmt());
            *s = self.for_loop(f);
        }
    }

    fn walk_stmt(&mut self, s: &mut Stmt) {
        match &mut s.kind {
            StmtKind::Block(b) => self.walk_block(&mut b.stmts),
            StmtKind::LocalVar(d) => {
                if let Some(e) = &mut d.init {
                    self.walk_expr(e);
                }
            }
            StmtKind::Ref { init, .. } => self.walk_expr(init),
            StmtKind::Tuple(d) => self.walk_expr(&mut d.init),
            StmtKind::Expr(es) => self.walk_expr_stmt(es),
            StmtKind::Discard(e) | StmtKind::Throw(e) => self.walk_expr(e),
            StmtKind::If { cond, then, otherwise } => {
                self.walk_expr(cond);
                self.sub_stmt(then);
                if let Some(o) = otherwise {
                    self.sub_stmt(o);
                }
            }
            StmtKind::While { cond, body } => {
                self.walk_expr(cond);
                self.sub_stmt(body);
            }
            StmtKind::DoWhile { body, cond } => {
                self.sub_stmt(body);
                self.walk_expr(cond);
            }
            StmtKind::For { init, cond, update, body } => {
                match init {
                    Some(ForInit::Var(d)) => {
                        if let Some(e) = &mut d.init {
                            self.walk_expr(e);
                        }
                    }
                    Some(ForInit::Tuple(d)) => self.walk_expr(&mut d.init),
                    Some(ForInit::Exprs(es)) => {
                        for e in es {
                            self.walk_expr_stmt(e);
                        }
                    }
                    None => {}
                }
                if let Some(c) = cond {
                    self.walk_expr(c);
                }
                for u in update {
                    self.walk_expr_stmt(u);
                }
                self.sub_stmt(body);
            }
            StmtKind::ForEach { iter, body, .. } => {
                self.walk_expr(iter);
                self.sub_stmt(body);
            }
            StmtKind::Switch { subject, cases } => {
                self.walk_expr(subject);
                for c in cases {
                    self.walk_block(&mut c.body);
                }
            }
            StmtKind::Return { value, .. } => {
                if let Some(v) = value {
                    self.walk_expr(v);
                }
            }
            StmtKind::Break | StmtKind::Continue => {}
            StmtKind::Try { body, catches, finally } => {
                self.walk_block(&mut body.stmts);
                for c in catches {
                    self.walk_block(&mut c.body.stmts);
                }
                if let Some(f) = finally {
                    self.walk_block(&mut f.stmts);
                }
            }
        }
    }

    fn walk_expr_stmt(&mut self, es: &mut ExprStmt) {
        match es {
            ExprStmt::Assign { target, value, .. } => {
                self.walk_expr(target);
                self.walk_expr(value);
            }
            ExprStmt::Expr(e) | ExprStmt::Void(e) => self.walk_expr(e),
        }
    }

    /// Ausdruck mit seinen Teilen; eine Kette mit Endoperation wird ein direkt aufgerufenes Lambda.
    fn walk_expr(&mut self, e: &mut Expr) {
        self.walk_parts(e);
        unparen_source(&self.fb, e);
        if is_terminal_chain(&self.fb, e) {
            let x = std::mem::replace(e, dummy());
            *e = self.iife(x);
        }
    }

    fn walk_parts(&mut self, e: &mut Expr) {
        match &mut e.kind {
            ExprKind::Literal(_) | ExprKind::Name(_) | ExprKind::This | ExprKind::Base | ExprKind::Static(_) => {}
            ExprKind::Paren(x) | ExprKind::Copy(x) | ExprKind::PostInc(x) | ExprKind::PostDec(x) => self.walk_expr(x),
            ExprKind::Cast { expr, .. } | ExprKind::As { expr, .. } | ExprKind::Unary { expr, .. } => self.walk_expr(expr),
            ExprKind::Tuple(xs) | ExprKind::Array(xs) => {
                for x in xs {
                    self.walk_expr(x);
                }
            }
            ExprKind::New { args, .. } => {
                for a in args {
                    self.walk_expr(&mut a.expr);
                }
            }
            ExprKind::Lambda { body, .. } => match body {
                LambdaBody::Expr(x) => self.walk_expr(x),
                LambdaBody::Block(b) => self.walk_block(&mut b.stmts),
            },
            ExprKind::Binary { left, right, .. } | ExprKind::Coalesce { left, right } => {
                self.walk_expr(left);
                self.walk_expr(right);
            }
            ExprKind::Conditional { cond, then, otherwise } => {
                self.walk_expr(cond);
                self.walk_expr(then);
                self.walk_expr(otherwise);
            }
            ExprKind::Member { object, .. } => self.walk_expr(object),
            ExprKind::Call { callee, args } => {
                self.walk_expr(callee);
                for a in args {
                    self.walk_expr(&mut a.expr);
                }
            }
            ExprKind::Index { object, index } => {
                self.walk_expr(object);
                self.walk_expr(index);
            }
            ExprKind::Slice { object, from, to } => {
                self.walk_expr(object);
                if let Some(f) = from {
                    self.walk_expr(f);
                }
                if let Some(t) = to {
                    self.walk_expr(t);
                }
            }
        }
    }

    /// Faltet die Kette der Anweisung s in out aus; s folgt mit dem Ergebnis statt der Kette.
    fn hoist(&mut self, mut s: Stmt, out: &mut Vec<Stmt>) {
        let slot: &mut Expr = match &mut s.kind {
            StmtKind::LocalVar(d) => d.init.as_mut().unwrap(),
            StmtKind::Return { value, .. } => value.as_mut().unwrap(),
            StmtKind::Expr(ExprStmt::Assign { value, .. }) => value,
            StmtKind::Expr(ExprStmt::Expr(e)) => e,
            _ => unreachable!(),
        };
        let mut e = std::mem::replace(slot, dummy());
        self.walk_parts(&mut e);
        let r = self.terminal_code(e, out);
        if r.is_empty() {
            return;
        }
        let n = self.name(&r);
        match &mut s.kind {
            StmtKind::LocalVar(d) => d.init = Some(n),
            StmtKind::Return { value, .. } => *value = Some(n),
            StmtKind::Expr(ExprStmt::Assign { value, .. }) => *value = n,
            _ => {}
        }
        out.push(s);
    }

    /// Endoperation in einem Ausdruck: `(() => { …; return r; })()`
    fn iife(&mut self, e: Expr) -> Expr {
        let at = e.span;
        self.at = at;
        let mut inner = Vec::new();
        let r = self.terminal_code(e, &mut inner);
        self.at = at;
        if !r.is_empty() {
            let n = self.name(&r);
            inner.push(self.stmt(StmtKind::Return { borrow_mut: false, value: Some(n) }));
        }
        let b = self.block(inner);
        let lam = self.expr(ExprKind::Lambda { own: false, params: Vec::new(), body: LambdaBody::Block(b) });
        let par = self.expr(ExprKind::Paren(Box::new(lam)));
        self.expr(ExprKind::Call { callee: Box::new(par), args: Vec::new() })
    }

    /// `for (T x : kette) S`
    fn for_loop(&mut self, f: Stmt) -> Stmt {
        let at = f.span;
        let StmtKind::ForEach { ty, name, iter, body, .. } = f.kind else { unreachable!() };
        self.at = at;
        let mut c = Chain::default();
        self.collect_into(iter, &mut c);
        self.start_chain(&mut c);
        let cur = self.name(&self.cur.clone());
        let bind = if self.cur_owned || !c.range.is_empty() {
            self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty, name, init: Some(cur), late: false }))
        } else if is_prim(&ty) {
            // ein Grundwert wird als const kopiert statt geliehen (spart den Borrow je Element)
            self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: true, ty, name, init: Some(cur), late: false }))
        } else {
            self.stmt(StmtKind::Ref { ty, mutable: false, name, init: cur })
        };
        self.body.push(bind);
        if !self.stop.is_empty() && has_loop_continue(&body) {
            // continue im Rumpf darf die Abbruchprüfung am Ende des Durchlaufs nicht
            // überspringen: bool brk = false; do { S } while (false); if (brk) break;
            let brk = self.fresh();
            let f = self.lit(Literal::Bool(false));
            let d = self.local_prim(Primitive::Bool, &brk, f);
            self.body.push(d);
            let mut inner = self.block(vec![*body]);
            let at = self.at;
            for s in &mut inner.stmts {
                self.mark_breaks(s, &brk);
            }
            self.at = at;
            let inner = self.stmt(StmtKind::Block(inner));
            let f = self.lit(Literal::Bool(false));
            let once = self.stmt(StmtKind::DoWhile { body: Box::new(inner), cond: f });
            self.body.push(once);
            let n = self.name(&brk);
            let br = self.stmt(StmtKind::Break);
            let bl = self.block1(br);
            let s = self.ifs(n, bl, None);
            self.body.push(s);
        } else {
            self.body.push(*body);
        }
        let lp = self.make_loop(&mut c);
        let mut out = std::mem::take(&mut self.pre);
        out.push(lp);
        let b = self.block(out);
        self.stmt(StmtKind::Block(b))
    }

    /// break, das die umgebende Schleife verlässt (nicht in switch oder innerer Schleife), wird
    /// zu `{ brk = true; break; }`
    fn mark_breaks(&mut self, s: &mut Stmt, brk: &str) {
        if matches!(s.kind, StmtKind::Break) {
            self.at = s.span.real();
            let a = self.set_true(brk);
            let br = self.stmt(StmtKind::Break);
            let b = self.block(vec![a, br]);
            *s = self.stmt(StmtKind::Block(b));
            return;
        }
        if is_loop(s) {
            return;
        }
        match &mut s.kind {
            StmtKind::Block(b) => {
                for x in &mut b.stmts {
                    self.mark_breaks(x, brk);
                }
            }
            StmtKind::If { then, otherwise, .. } => {
                self.mark_breaks(then, brk);
                if let Some(o) = otherwise {
                    self.mark_breaks(o, brk);
                }
            }
            StmtKind::Try { body, catches, finally } => {
                for x in &mut body.stmts {
                    self.mark_breaks(x, brk);
                }
                for c in catches {
                    for x in &mut c.body.stmts {
                        self.mark_breaks(x, brk);
                    }
                }
                if let Some(f) = finally {
                    for x in &mut f.stmts {
                        self.mark_breaks(x, brk);
                    }
                }
            }
            _ => {}
        }
    }

    /// Zerlegt eine Kette mit Endoperation, hängt Zustand, Schleife und Abschluss an out an und
    /// liefert den Namen des Ergebnisses ("" bei forEach).
    fn terminal_code(&mut self, e: Expr, out: &mut Vec<Stmt>) -> String {
        self.at = e.span;
        let mut c = Chain::default();
        let ExprKind::Call { callee, args } = e.kind else { unreachable!() };
        let ExprKind::Member { object, name, .. } = callee.kind else { unreachable!() };
        c.term = name.name;
        c.targs = args.into_iter().map(|a| a.expr).collect();
        self.collect_into(*object, &mut c);
        self.start_chain(&mut c);
        let r = self.terminal(&mut c);
        let lp = self.make_loop(&mut c);
        if !self.need_scope {
            out.append(&mut self.pre);
            out.push(lp);
            out.append(&mut self.post);
            return r;
        }
        // var res; { Zustand; Schleife; Abschluss; res = r; }
        let mut inner = std::mem::take(&mut self.pre);
        inner.push(lp);
        inner.append(&mut self.post);
        if r.is_empty() {
            let b = self.block(inner);
            out.push(self.stmt(StmtKind::Block(b)));
            return r;
        }
        let res = self.fresh();
        let d = self.late(&res);
        out.push(d);
        let (resn, rn) = (self.name(&res), self.name(&r));
        let a = self.assign(resn, rn);
        inner.push(a);
        let b = self.block(inner);
        out.push(self.stmt(StmtKind::Block(b)));
        res
    }

    fn collect_into(&mut self, e: Expr, c: &mut Chain) {
        let ExprKind::Call { callee, args } = e.kind else { unreachable!() };
        match callee.kind {
            ExprKind::Static(sr) => {
                if let StaticOwner::Named(tn) = &sr.owner {
                    if tn.name.parts.len() == 1 && tn.name.parts[0].name == "Seq" {
                        c.range_at = Some(sr.member.span);
                        self.info.range = true;
                    }
                }
                c.range = args.into_iter().map(|a| a.expr).collect();
            }
            ExprKind::Member { object, name, .. } => {
                if name.name == "seq" && args.is_empty() {
                    c.src = Some(*object);
                    c.seq_at = Some(name.span);
                    self.info.seq = true;
                    return;
                }
                self.collect_into(*object, c);
                c.stages.push(Stage { name: name.name, args: args.into_iter().map(|a| a.expr).collect() });
            }
            _ => unreachable!(),
        }
    }

    // -------------------------------------------------------------- Kette

    fn start_chain(&mut self, c: &mut Chain) {
        self.pre = Vec::new();
        self.body = Vec::new();
        self.post = Vec::new();
        self.stop = String::new();
        self.take_seen = false;
        self.need_scope = false;
        let has_take = c.stages.iter().any(|s| s.name == "take");
        if !c.range.is_empty() {
            // Grenzen in der Reihenfolge der Argumente, aber erst nach den Argumenten der Stufen
            // und der Endoperation (make_loop, R-13.110)
            self.range_pre = Vec::new();
            self.rlo = self.fresh();
            self.rhi = self.fresh();
            self.rst = self.fresh();
            let mut it = std::mem::take(&mut c.range).into_iter();
            let lo = it.next().unwrap();
            let hi = it.next().unwrap();
            let st = it.next();
            let (a, b) = (self.rlo.clone(), self.rhi.clone());
            let d = self.local_prim(Primitive::I64, &a, lo);
            self.range_pre.push(d);
            let d = self.local_prim(Primitive::I64, &b, hi);
            self.range_pre.push(d);
            let st = match st {
                Some(x) => x,
                None => self.lit(Literal::Int("1".into())),
            };
            let s = self.rst.clone();
            let d = self.local_prim(Primitive::I64, &s, st);
            self.range_pre.push(d);
            // i64 top = st > 0 ? 9223372036854775807 - st : 0;
            self.rtop = self.fresh();
            let top = self.rtop.clone();
            let (sn, z) = (self.name(&s), self.lit(Literal::Int("0".into())));
            let pos = self.bin(BinaryOp::Gt, sn, z);
            let (mx, sn) = (self.lit(Literal::Int("9223372036854775807".into())), self.name(&s));
            let room = self.bin(BinaryOp::Sub, mx, sn);
            let z = self.lit(Literal::Int("0".into()));
            let tc = self.expr(ExprKind::Conditional { cond: Box::new(pos), then: Box::new(room), otherwise: Box::new(z) });
            let d = self.local_prim(Primitive::I64, &top, tc);
            self.range_pre.push(d);
            // Platzhalter, damit c.range nicht leer ist (Kennzeichen für die Bereichsschleife)
            c.range.push(dummy());
            self.cur = self.fresh();
        } else {
            self.cur = self.fresh();
        }
        self.elem = self.cur.clone();
        self.cur_owned = false;
        if has_take {
            self.stop = self.fresh();
            let stop = self.stop.clone();
            let f = self.lit(Literal::Bool(false));
            let d = self.local_prim(Primitive::Bool, &stop, f);
            self.pre.push(d);
        }
        let stages = std::mem::take(&mut c.stages);
        for s in stages {
            self.stage(&s.name, s.args);
        }
    }

    fn stage(&mut self, m: &str, args: Vec<Expr>) {
        let fun = args.into_iter().next().unwrap();
        match m {
            "filter" | "takeWhile" => {
                let mut tb = Vec::new();
                let b = self.test(fun, &mut tb);
                self.body.append(&mut tb);
                let n = self.name(&b);
                let c = self.not(n);
                let bl = if m == "filter" {
                    self.cont()
                } else {
                    let br = self.stmt(StmtKind::Break);
                    self.block1(br)
                };
                let s = self.ifs(c, bl, None);
                self.body.push(s);
            }
            "skipWhile" => {
                let w = self.fresh();
                let t = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &w, t);
                self.pre.push(d);
                let mut inner = Vec::new();
                let b = self.test(fun, &mut inner);
                let n = self.name(&b);
                let bl = self.cont();
                let s = self.ifs(n, bl, None);
                inner.push(s);
                let wn = self.name(&w);
                let f = self.lit(Literal::Bool(false));
                let a = self.assign(wn, f);
                inner.push(a);
                let wn = self.name(&w);
                let ib = self.block(inner);
                let ibs = self.stmt(StmtKind::Block(ib));
                let s = self.ifs(wn, ibs, None);
                self.body.push(s);
            }
            "map" | "mapNotNull" => {
                let mut tb = Vec::new();
                let v = self.value(fun, &mut tb);
                self.body.append(&mut tb);
                if m == "mapNotNull" {
                    let n = self.name(&v);
                    let nl = self.lit(Literal::Null);
                    let c = self.bin(BinaryOp::Eq, n, nl);
                    let bl = self.cont();
                    let s = self.ifs(c, bl, None);
                    self.body.push(s);
                }
                self.cur = v;
                self.cur_owned = true;
            }
            "take" => {
                let t = self.fresh();
                let k = self.fresh();
                let d = self.local_prim(Primitive::I64, &t, fun);
                self.pre.push(d);
                let z = self.lit(Literal::Int("0".into()));
                let d = self.local_prim(Primitive::I64, &k, z);
                self.pre.push(d);
                let stop = self.stop.clone();
                // if (t <= 0) { stop = true; }
                let (tn, z) = (self.name(&t), self.lit(Literal::Int("0".into())));
                let c = self.bin(BinaryOp::Le, tn, z);
                let s = self.set_true(&stop);
                let bl = self.block1(s);
                let s = self.ifs(c, bl, None);
                self.pre.push(s);
                // nach dem n-ten Element endet die Schleife am Ende des Durchlaufs (make_loop,
                // cont), bevor ein weiteres Element gelesen wird (R-13.110)
                // k = k + 1;
                let s = self.incr(&k);
                self.body.push(s);
                // if (k >= t) { stop = true; }
                let (kn, tn) = (self.name(&k), self.name(&t));
                let c = self.bin(BinaryOp::Ge, kn, tn);
                let s = self.set_true(&stop);
                let bl = self.block1(s);
                let s = self.ifs(c, bl, None);
                self.body.push(s);
                self.take_seen = true;
            }
            "skip" => {
                let t = self.fresh();
                let k = self.fresh();
                let d = self.local_prim(Primitive::I64, &t, fun);
                self.pre.push(d);
                let z = self.lit(Literal::Int("0".into()));
                let d = self.local_prim(Primitive::I64, &k, z);
                self.pre.push(d);
                let s = self.incr(&k);
                let mut stmts = vec![s];
                self.cont_into(&mut stmts);
                let ib = self.block(stmts);
                let ibs = self.stmt(StmtKind::Block(ib));
                let (kn, tn) = (self.name(&k), self.name(&t));
                let c = self.bin(BinaryOp::Lt, kn, tn);
                let s = self.ifs(c, ibs, None);
                self.body.push(s);
            }
            _ => unreachable!(),
        }
    }

    /// `continue;`, nach take vorher die Abbruchprüfung
    fn cont_into(&mut self, out: &mut Vec<Stmt>) {
        if self.take_seen {
            let n = self.name(&self.stop.clone());
            let br = self.stmt(StmtKind::Break);
            let bl = self.block1(br);
            let s = self.ifs(n, bl, None);
            out.push(s);
        }
        out.push(self.stmt(StmtKind::Continue));
    }

    fn cont(&mut self) -> Stmt {
        let mut stmts = Vec::new();
        self.cont_into(&mut stmts);
        let b = self.block(stmts);
        self.stmt(StmtKind::Block(b))
    }

    /// Endoperation (R-13.112); liefert den Namen des Ergebnisses ("" bei forEach)
    fn terminal(&mut self, c: &mut Chain) -> String {
        let t = c.term.clone();
        let mut targs = std::mem::take(&mut c.targs).into_iter();
        match t.as_str() {
            "count" => {
                let r = self.fresh();
                let z = self.lit(Literal::Int("0".into()));
                let d = self.local_prim(Primitive::I64, &r, z);
                self.pre.push(d);
                let s = self.incr(&r);
                self.body.push(s);
                r
            }
            "any" | "none" | "all" => {
                let r = self.fresh();
                let init = self.lit(Literal::Bool(t != "any"));
                let d = self.local_prim(Primitive::Bool, &r, init);
                self.pre.push(d);
                let fun = targs.next().unwrap();
                let mut tb = Vec::new();
                let b = self.test(fun, &mut tb);
                self.body.append(&mut tb);
                let rn = self.name(&r);
                let v = self.lit(Literal::Bool(t == "any"));
                let a = self.assign(rn, v);
                let br = self.stmt(StmtKind::Break);
                let hit = self.block(vec![a, br]);
                let hits = self.stmt(StmtKind::Block(hit));
                let bn = self.name(&b);
                let c = if t == "all" { self.not(bn) } else { bn };
                let s = self.ifs(c, hits, None);
                self.body.push(s);
                r
            }
            "forEach" => {
                let fun = targs.next().unwrap();
                self.effect(fun);
                String::new()
            }
            "fold" => {
                let r = self.fresh();
                let acc = targs.next().unwrap();
                let fun = targs.next().unwrap();
                if inlineable(&fun, 2, true) {
                    // Der Akkumulator hat den Typ des ersten Parameters (own A a)
                    let ExprKind::Lambda { params, body: LambdaBody::Expr(x), .. } = fun.kind else { unreachable!() };
                    let mut ps = params.into_iter();
                    let pa = ps.next().unwrap();
                    let pb = ps.next().unwrap();
                    let mut ta = pa.ty;
                    ta.ownership = None;
                    let rid = self.syn_ident(&r);
                    let d = self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Type(ta), name: rid, init: Some(acc), late: false }));
                    self.pre.push(d);
                    let rn = self.name(&r);
                    let bind = self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Var, name: pa.name, init: Some(rn), late: false }));
                    let rb = self.ref_to(pb);
                    let rn = self.name(&r);
                    let a = self.assign(rn, *x);
                    let b = self.block(vec![bind, rb, a]);
                    let s = self.stmt(StmtKind::Block(b));
                    self.body.push(s);
                } else {
                    // auch ein Lambda mit Blockrumpf gibt dem Startwert den Typ seines ersten
                    // Parameters (R-4.7: das Literal 0 wird i64)
                    let acc_ty = match &fun.kind {
                        ExprKind::Lambda { params, .. } if params.len() == 2 => {
                            let mut t = params[0].ty.clone();
                            t.ownership = None;
                            VarType::Type(t)
                        }
                        _ => VarType::Var,
                    };
                    let rid = self.syn_ident(&r);
                    let d = self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: acc_ty, name: rid, init: Some(acc), late: false }));
                    self.pre.push(d);
                    let (rn, cn) = (self.name(&r), self.name(&self.cur.clone()));
                    let fc = self.call_fn(fun, vec![rn, cn]);
                    let rn = self.name(&r);
                    let a = self.assign(rn, fc);
                    self.body.push(a);
                }
                r
            }
            "sum" => {
                let r = self.fresh();
                let f = self.fresh();
                let d = self.late(&r);
                self.pre.push(d);
                let tr = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &f, tr);
                self.pre.push(d);
                let cur = self.cur.clone();
                let (rn, cn) = (self.name(&r), self.name(&cur));
                let a1 = self.assign(rn, cn);
                let a2 = self.set_false(&f);
                let first = self.block(vec![a1, a2]);
                let first = self.stmt(StmtKind::Block(first));
                let (rn, rn2, cn) = (self.name(&r), self.name(&r), self.name(&cur));
                let sum = self.bin(BinaryOp::Add, rn2, cn);
                let a = self.assign(rn, sum);
                let other = self.block1(a);
                let fnm = self.name(&f);
                let s = self.ifs(fnm, first, Some(other));
                self.body.push(s);
                let (rn, z) = (self.name(&r), self.lit(Literal::Int("0".into())));
                let a = self.assign(rn, z);
                let bl = self.block1(a);
                let fnm = self.name(&f);
                let s = self.ifs(fnm, bl, None);
                self.post.push(s);
                r
            }
            "min" | "max" | "first" | "last" | "find" => {
                let mut v = self.fresh();
                if t == "min" || t == "max" {
                    // $seqo: die Prüfung erkennt am Namen den Vergleich von min und max (R-13.112)
                    v = format!("$seqo{}", self.counter);
                }
                let f = self.fresh();
                let d = self.late(&v);
                self.pre.push(d);
                let tr = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &f, tr);
                self.pre.push(d);
                let cur = self.cur.clone();
                let (vn, cn) = (self.name(&v), self.name(&cur));
                let a1 = self.assign(vn, cn);
                let a2 = self.set_false(&f);
                let mut take1 = vec![a1, a2];
                if t == "min" || t == "max" {
                    let (cn, vn) = (self.name(&cur), self.name(&v));
                    let c = self.bin(if t == "min" { BinaryOp::Lt } else { BinaryOp::Gt }, cn, vn);
                    // ein NaN ist ungeordnet und wird zum Ergebnis (cur != cur gilt nur für NaN)
                    let (c1, c2) = (self.name(&cur), self.name(&cur));
                    let nan = self.bin(BinaryOp::Ne, c1, c2);
                    let c = self.bin(BinaryOp::Or, c, nan);
                    let (vn, cn) = (self.name(&v), self.name(&cur));
                    let a = self.assign(vn, cn);
                    let bl = self.block1(a);
                    let better = self.ifs(c, bl, None);
                    let tb = self.block(take1);
                    let tbs = self.stmt(StmtKind::Block(tb));
                    let fnm = self.name(&f);
                    let s = self.ifs(fnm, tbs, Some(better));
                    self.body.push(s);
                } else if t == "first" {
                    take1.push(self.stmt(StmtKind::Break));
                    let tb = self.block(take1);
                    let s = self.stmt(StmtKind::Block(tb));
                    self.body.push(s);
                } else if t == "last" {
                    let tb = self.block(take1);
                    let s = self.stmt(StmtKind::Block(tb));
                    self.body.push(s);
                } else {
                    let fun = targs.next().unwrap();
                    let mut tb = Vec::new();
                    let b = self.test(fun, &mut tb);
                    self.body.append(&mut tb);
                    take1.push(self.stmt(StmtKind::Break));
                    let tb = self.block(take1);
                    let tbs = self.stmt(StmtKind::Block(tb));
                    let bn = self.name(&b);
                    let s = self.ifs(bn, tbs, None);
                    self.body.push(s);
                }
                let r = self.fresh();
                let (fnm, nl, vn) = (self.name(&f), self.lit(Literal::Null), self.name(&v));
                let cnd = self.expr(ExprKind::Conditional { cond: Box::new(fnm), then: Box::new(nl), otherwise: Box::new(vn) });
                let d = self.local_var(&r, cnd);
                self.post.push(d);
                r
            }
            "toVector" => {
                let r = self.fresh();
                let f = self.fresh();
                let d = self.late(&r);
                self.pre.push(d);
                let tr = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &f, tr);
                self.pre.push(d);
                let cur = self.cur.clone();
                let (rn, cn) = (self.name(&r), self.name(&cur));
                let arr = self.expr(ExprKind::Array(vec![cn]));
                let a1 = self.assign(rn, arr);
                let a2 = self.set_false(&f);
                let first = self.block(vec![a1, a2]);
                let first = self.stmt(StmtKind::Block(first));
                let (rn, cn) = (self.name(&r), self.name(&cur));
                let push = self.method_call(rn, "push", vec![cn]);
                let ps = self.stmt(StmtKind::Expr(ExprStmt::Expr(push)));
                let other = self.block1(ps);
                let fnm = self.name(&f);
                let s = self.ifs(fnm, first, Some(other));
                self.body.push(s);
                let (rn, empty) = (self.name(&r), self.expr(ExprKind::Array(Vec::new())));
                let a = self.assign(rn, empty);
                let bl = self.block1(a);
                let fnm = self.name(&f);
                let s = self.ifs(fnm, bl, None);
                self.post.push(s);
                r
            }
            _ => {
                // join(sep)
                let r = self.fresh();
                let sep = self.fresh();
                let f = self.fresh();
                let sx = targs.next().unwrap();
                let d = self.local_prim(Primitive::String, &sep, sx);
                self.pre.push(d);
                let e = self.lit(Literal::Str(String::new()));
                let d = self.local_prim(Primitive::String, &r, e);
                self.pre.push(d);
                let tr = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &f, tr);
                self.pre.push(d);
                let (rn, rn2, sn) = (self.name(&r), self.name(&r), self.name(&sep));
                let add = self.bin(BinaryOp::Add, rn2, sn);
                let a = self.assign(rn, add);
                let bl = self.block1(a);
                let fnm = self.name(&f);
                let c = self.not(fnm);
                let s = self.ifs(c, bl, None);
                self.body.push(s);
                let cur = self.cur.clone();
                let (rn, rn2, cn) = (self.name(&r), self.name(&r), self.name(&cur));
                let add = self.bin(BinaryOp::Add, rn2, cn);
                let a = self.assign(rn, add);
                self.body.push(a);
                let s = self.set_false(&f);
                self.body.push(s);
                r
            }
        }
    }

    /// Schleife über die Quelle mit dem gesammelten Rumpf
    fn make_loop(&mut self, c: &mut Chain) -> Stmt {
        let rp = std::mem::take(&mut self.range_pre);
        self.pre.extend(rp);
        if self.stop.is_empty() {
            return self.make_loop_raw(c);
        }
        // nach take: am Ende des Durchlaufs abbrechen
        // (nicht hinter einem Rumpf, der immer springt: die Prüfung wäre unerreichbar, R-8.27)
        let stop = self.stop.clone();
        if !self.body.last().is_some_and(always_jumps) {
            let n = self.name(&stop);
            let br = self.stmt(StmtKind::Break);
            let bl = self.block1(br);
            let s = self.ifs(n, bl, None);
            self.body.push(s);
        }
        // take(0) liest kein Element (R-13.110): Eine Quelle mit Wirkung wird vor der Schleife
        // genau einmal ausgewertet und gebunden (var für einen Zwischenwert, ref für einen Ort,
        // den die Prüfung zurückmeldet, M41); die Schleife läuft nur ohne Abbruchmerker.
        if c.src.as_ref().is_some_and(|s| !pure(s)) {
            let src = c.src.take().unwrap();
            let at = c.seq_at.unwrap_or(self.at);
            self.counter += 1;
            let n = format!("$seqs{}", self.counter);
            let name = self.key_ident(&n, at);
            let d = if self.fb.contains(&key('b', at)) {
                self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name, init: src })
            } else {
                self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Var, name, init: Some(src), late: false }))
            };
            self.pre.push(d);
            c.src = Some(self.name(&n));
            self.need_scope = true;
            self.info.bound = true;
        }
        let lp = self.make_loop_raw(c);
        let n = self.name(&stop);
        let cnd = self.not(n);
        let bl = self.block1(lp);
        self.ifs(cnd, bl, None)
    }

    fn make_loop_raw(&mut self, c: &mut Chain) -> Stmt {
        let stmts = std::mem::take(&mut self.body);
        let b = self.block(stmts);
        let body = Box::new(self.stmt(StmtKind::Block(b)));
        let elem = self.elem.clone();
        if !c.range.is_empty() {
            // for (i64 i = lo; st > 0 && i < hi; i = i > top ? hi : i + st): liegt der nächste
            // Wert jenseits von i64, endet der Bereich ohne Überlauf (R-13.110)
            let lo = self.name(&self.rlo.clone());
            let iname = match c.range_at {
                Some(at) => self.key_ident(&elem, at),
                None => self.syn_ident(&elem),
            };
            let init = LocalVarDecl { is_const: false, ty: VarType::Type(self.prim_type(Primitive::I64)), name: iname, init: Some(lo), late: false };
            let (st, z) = (self.name(&self.rst.clone()), self.lit(Literal::Int("0".into())));
            let pos = self.bin(BinaryOp::Gt, st, z);
            let (en, hn) = (self.name(&elem), self.name(&self.rhi.clone()));
            let below = self.bin(BinaryOp::Lt, en, hn);
            let cond = self.bin(BinaryOp::And, pos, below);
            let (en, en2, st) = (self.name(&elem), self.name(&elem), self.name(&self.rst.clone()));
            let add = self.bin(BinaryOp::Add, en2, st);
            let (en3, tn) = (self.name(&elem), self.name(&self.rtop.clone()));
            let over = self.bin(BinaryOp::Gt, en3, tn);
            let hn = self.name(&self.rhi.clone());
            let next = self.expr(ExprKind::Conditional { cond: Box::new(over), then: Box::new(hn), otherwise: Box::new(add) });
            let up = ExprStmt::Assign { target: en, op: AssignOp::Assign, value: next };
            return self.stmt(StmtKind::For { init: Some(ForInit::Var(init)), cond: Some(cond), update: vec![up], body });
        }
        let src = c.src.take().unwrap_or_else(dummy);
        let name = match c.seq_at {
            Some(at) => self.key_ident(&elem, at),
            None => self.syn_ident(&elem),
        };
        self.stmt(StmtKind::ForEach { ty: VarType::Var, mutable: false, name, borrow_mut: false, iter: src, body })
    }

    // -------------------------------------------------------------- Lambdas der Stufen

    /// `ref T p = cur;` für den Parameter p eines eingesetzten Lambdas
    fn ref_to(&mut self, p: Param) -> Stmt {
        let cur = self.name(&self.cur.clone());
        if is_prim(&VarType::Type(p.ty.clone())) {
            // ein Grundwert wird als const kopiert statt geliehen (spart den Borrow je Element)
            return self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: true, ty: VarType::Type(p.ty), name: p.name, init: Some(cur), late: false }));
        }
        self.stmt(StmtKind::Ref { ty: VarType::Type(p.ty), mutable: false, name: p.name, init: cur })
    }

    /// Prüfung fun(cur) in eine neue bool-Variable; liefert ihren Namen
    fn test(&mut self, fun: Expr, target: &mut Vec<Stmt>) -> String {
        let b = self.fresh();
        let f = self.lit(Literal::Bool(false));
        let d = self.local_prim(Primitive::Bool, &b, f);
        target.push(d);
        if inlineable(&fun, 1, false) {
            let ExprKind::Lambda { params, body: LambdaBody::Expr(x), .. } = fun.kind else { unreachable!() };
            let p = params.into_iter().next().unwrap();
            let r = self.ref_to(p);
            let bn = self.name(&b);
            let a = self.assign(bn, *x);
            let bl = self.block(vec![r, a]);
            let s = self.stmt(StmtKind::Block(bl));
            target.push(s);
        } else {
            let cn = self.name(&self.cur.clone());
            let fc = self.call_fn(fun, vec![cn]);
            let bn = self.name(&b);
            let a = self.assign(bn, fc);
            target.push(a);
        }
        b
    }

    /// Wert fun(cur) in eine neue Hilfsvariable; liefert ihren Namen
    fn value(&mut self, fun: Expr, target: &mut Vec<Stmt>) -> String {
        let v = self.fresh();
        let d = self.late(&v);
        target.push(d);
        if inlineable(&fun, 1, false) {
            let ExprKind::Lambda { params, body: LambdaBody::Expr(x), .. } = fun.kind else { unreachable!() };
            let p = params.into_iter().next().unwrap();
            let r = self.ref_to(p);
            let vn = self.name(&v);
            let a = self.assign(vn, *x);
            let bl = self.block(vec![r, a]);
            let s = self.stmt(StmtKind::Block(bl));
            target.push(s);
        } else {
            let cn = self.name(&self.cur.clone());
            let fc = self.call_fn(fun, vec![cn]);
            let vn = self.name(&v);
            let a = self.assign(vn, fc);
            target.push(a);
        }
        v
    }

    /// fun(cur) als Anweisung (forEach)
    fn effect(&mut self, fun: Expr) {
        let fits = match &fun.kind {
            ExprKind::Lambda { own: false, params, body } => {
                params_fit(params, 1, false)
                    && match body {
                        LambdaBody::Block(b) => !has_jump_block(b),
                        LambdaBody::Expr(_) => true,
                    }
            }
            _ => false,
        };
        if fits {
            let ExprKind::Lambda { params, body, .. } = fun.kind else { unreachable!() };
            let p = params.into_iter().next().unwrap();
            let r = self.ref_to(p);
            let inner = match body {
                LambdaBody::Block(b) => self.stmt(StmtKind::Block(b)),
                LambdaBody::Expr(x) => self.stmt(StmtKind::Expr(ExprStmt::Void(*x))),
            };
            let bl = self.block(vec![r, inner]);
            let s = self.stmt(StmtKind::Block(bl));
            self.body.push(s);
            return;
        }
        let cn = self.name(&self.cur.clone());
        let fc = self.call_fn(fun, vec![cn]);
        let s = self.stmt(StmtKind::Expr(ExprStmt::Void(fc)));
        self.body.push(s);
    }

    /// `(fun)(args)`. Das Argument der Stufe wird einmal vor der Schleife ausgewertet
    /// (R-13.110): ein Aufruf, der den Funktionswert erst liefert, und ein own-Lambda in eine
    /// Variable, jeder andere Ausdruck außer einem Namen als Borrow auf seinen Ort (ein
    /// Funktionswert lässt sich nicht kopieren)
    fn call_fn(&mut self, fun: Expr, args: Vec<Expr>) -> Expr {
        let hoist = matches!(fun.kind, ExprKind::Call { .. } | ExprKind::Lambda { own: true, .. });
        let callee = if hoist {
            let f = self.fresh();
            let d = self.local_var(&f, fun);
            self.pre.push(d);
            self.name(&f)
        } else if matches!(fun.kind, ExprKind::Name(_) | ExprKind::Lambda { .. }) {
            fun
        } else {
            let f = self.fresh();
            let name = self.syn_ident(&f);
            let d = self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name, init: fun });
            self.pre.push(d);
            self.need_scope = true;
            self.name(&f)
        };
        let par = self.expr(ExprKind::Paren(Box::new(callee)));
        let args = args.into_iter().map(|e| Arg { borrow_mut: false, expr: e }).collect();
        self.expr(ExprKind::Call { callee: Box::new(par), args })
    }

    // -------------------------------------------------------------- Knoten

    fn fresh(&mut self) -> String {
        self.counter += 1;
        format!("$seq{}", self.counter)
    }

    /// Eindeutige Stelle an der Position der Kette
    fn span(&mut self) -> Span {
        self.synth += 1;
        Span { line: self.at.line, col: self.at.col + SPAN_SYNTH * (self.synth % 0xFFFF + 1) }
    }

    fn id(&mut self) -> u32 {
        let id = self.next_id;
        self.next_id += 1;
        id
    }

    fn expr(&mut self, kind: ExprKind) -> Expr {
        let span = self.span();
        let id = self.id();
        Expr { kind, span, id }
    }

    fn stmt(&mut self, kind: StmtKind) -> Stmt {
        let span = self.span();
        Stmt { kind, span }
    }

    fn block(&mut self, stmts: Vec<Stmt>) -> Block {
        let span = self.span();
        Block { stmts, span, end: Span { line: self.at.line, col: self.at.col } }
    }

    fn block1(&mut self, s: Stmt) -> Stmt {
        let b = self.block(vec![s]);
        self.stmt(StmtKind::Block(b))
    }

    /// Bezeichner an der Stelle at (Schlüssel einer Rückmeldung, [`key`]) mit eigener Nummer in
    /// den oberen Bits der Spalte
    fn key_ident(&mut self, n: &str, at: Span) -> Ident {
        self.synth += 1;
        Ident { name: n.to_string(), span: Span { line: at.line, col: at.real().col + SPAN_SYNTH * (self.synth % 0xFFFF + 1) } }
    }

    fn syn_ident(&mut self, n: &str) -> Ident {
        let span = self.span();
        Ident { name: n.to_string(), span }
    }

    fn name(&mut self, n: &str) -> Expr {
        let i = self.syn_ident(n);
        self.expr(ExprKind::Name(i))
    }

    fn lit(&mut self, l: Literal) -> Expr {
        let e = self.expr(ExprKind::Literal(l.clone()));
        self.sites.push(LiteralSite { id: e.id, literal: l, context: LiteralContext::Expression });
        e
    }

    fn prim_type(&mut self, p: Primitive) -> Type {
        let span = self.span();
        Type { ownership: None, base: BaseType::Primitive(p), suffixes: Vec::new(), span }
    }

    fn local_prim(&mut self, p: Primitive, n: &str, init: Expr) -> Stmt {
        let ty = VarType::Type(self.prim_type(p));
        let name = self.syn_ident(n);
        self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty, name, init: Some(init), late: false }))
    }

    fn local_var(&mut self, n: &str, init: Expr) -> Stmt {
        let name = self.syn_ident(n);
        self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Var, name, init: Some(init), late: false }))
    }

    /// `var n;` (Typ aus der ersten Zuweisung)
    fn late(&mut self, n: &str) -> Stmt {
        let name = self.syn_ident(n);
        self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Var, name, init: None, late: true }))
    }

    fn assign(&mut self, target: Expr, value: Expr) -> Stmt {
        self.stmt(StmtKind::Expr(ExprStmt::Assign { target, op: AssignOp::Assign, value }))
    }

    fn set_true(&mut self, n: &str) -> Stmt {
        let (nn, t) = (self.name(n), self.lit(Literal::Bool(true)));
        self.assign(nn, t)
    }

    fn set_false(&mut self, n: &str) -> Stmt {
        let (nn, f) = (self.name(n), self.lit(Literal::Bool(false)));
        self.assign(nn, f)
    }

    /// `n = n + 1;`
    fn incr(&mut self, n: &str) -> Stmt {
        let (a, b, one) = (self.name(n), self.name(n), self.lit(Literal::Int("1".into())));
        let add = self.bin(BinaryOp::Add, b, one);
        self.assign(a, add)
    }

    fn ifs(&mut self, cond: Expr, then: Stmt, otherwise: Option<Stmt>) -> Stmt {
        self.stmt(StmtKind::If { cond, then: Box::new(then), otherwise: otherwise.map(Box::new) })
    }

    fn not(&mut self, e: Expr) -> Expr {
        let p = self.expr(ExprKind::Paren(Box::new(e)));
        self.expr(ExprKind::Unary { op: UnaryOp::Not, expr: Box::new(p) })
    }

    fn bin(&mut self, op: BinaryOp, a: Expr, b: Expr) -> Expr {
        self.expr(ExprKind::Binary { op, left: Box::new(a), right: Box::new(b) })
    }

    fn method_call(&mut self, recv: Expr, m: &str, args: Vec<Expr>) -> Expr {
        let name = self.syn_ident(m);
        let mem = self.expr(ExprKind::Member { object: Box::new(recv), name, safe: false, cont: false });
        let args = args.into_iter().map(|e| Arg { borrow_mut: false, expr: e }).collect();
        self.expr(ExprKind::Call { callee: Box::new(mem), args })
    }
}
