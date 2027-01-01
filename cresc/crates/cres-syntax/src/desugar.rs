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
use std::collections::{HashMap, HashSet};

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
    /// M45: zip mit einer Quelle, deren Art erst die Prüfung kennt (nicht Seq::range)
    pub zip: bool,
}

impl ChainInfo {
    pub fn any(&self) -> bool {
        self.seq || self.range || self.bound || self.zip
    }
}

/// Schlüssel einer Rückmeldung: Art (`s` keine Kette: eigene Methode `seq`, `r` keine Kette:
/// `Seq` ist nicht `cres.core.Seq`, `b` die gebundene Quelle ist ein Ort, `t` sie liegt unter einem
/// Zwischenwert oder einer Auswahl, `B` und `T` ebenso für die Wurzel ihres Pfads, `n` der Rest hinter
/// `?.` liefert nichts, `w` der Vergleich von `sortedWith` nimmt andere Typen als den des Elements;
/// M45, Quelle rechts von `zip`: `v` Vektor, Abschnitt oder Array, `p` dasselbe mit Grundtyp als
/// Element, `g` `string`, `c` Cursor nach R-13.9) und Stelle des Bezeichners `seq`, `range`,
/// `sortedWith` bzw. `zip` im Quelltext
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
        ordered: false,
        arg_pre: Vec::new(),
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
        lit_ctx: unit.literals.iter().map(|l| (l.id, l.context)).collect(),
        general: false,
        loops: Vec::new(),
        slots: Vec::new(),
        slot_uses: Vec::new(),
        flags: Vec::new(),
        segs: Vec::new(),
        seg_stack: Vec::new(),
        cur_slot: None,
        ctx_loop: -1,
        in_join: false,
        root: Vec::new(),
        parts: Vec::new(),
        zip_pre: Vec::new(),
        zip_begins: Vec::new(),
        cut: String::new(),
        keep_src: false,
        zip_mode: false,
        zend: String::new(),
        zstop: String::new(),
        buf_in: None,
        want_pos: None,
        pos_parts: Vec::new(),
        pos_loop: None,
        sectioning: false,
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
    match m {
        "filter" | "map" | "mapNotNull" | "takeWhile" | "skipWhile" | "take" | "skip" | "flatMap" | "concat" | "zip" | "distinctBy" => n == 1,
        "enumerate" | "distinct" => n == 0,
        // M46: sammelnde Stufen (R-13.118, R-13.119)
        "sorted" | "sortedDescending" | "reversed" => n == 0,
        "sortedBy" | "sortedByDescending" | "sortedWith" | "chunked" => n == 1,
        "windowed" => n == 1 || n == 2,
        // M49: Teile eines Tupels oder Eintrags (R-13.126), weitere Schlüssel (R-13.127)
        "unpack" => n == 0,
        "thenBy" | "thenByDescending" => n == 1,
        _ => false,
    }
}

/// M49: weiterer Schlüssel der sortierenden Stufe davor (R-13.127)
fn is_then(m: &str) -> bool {
    matches!(m, "thenBy" | "thenByDescending")
}

/// M46: Stufe, die alle Elemente liest, bevor das erste weitergeht (R-13.118)
fn is_collecting(m: &str) -> bool {
    matches!(m, "sorted" | "sortedDescending" | "sortedBy" | "sortedByDescending" | "sortedWith" | "reversed" | "chunked" | "windowed")
}

fn is_terminal(m: &str, n: usize) -> bool {
    match m {
        "count" | "sum" | "min" | "max" | "first" | "last" | "toVector" | "toSet" | "toSortedSet" => n == 0,
        "any" | "all" | "none" | "forEach" | "find" | "join" | "countBy" | "partition" | "minBy" | "maxBy" => n == 1,
        // M49: groupBy(key, value)
        "groupBy" => n == 1 || n == 2,
        "fold" => n == 2,
        "toMap" | "toSortedMap" => n == 0 || n == 2,
        _ => false,
    }
}

/// Kennt eine Kette `m` mit `n` Argumenten als Stufe oder Endoperation (R-13.111, R-13.112)?
/// `None`: `m` auch mit keiner anderen Zahl
pub fn chain_op(m: &str, n: usize) -> Option<bool> {
    let known = |k| is_stage(m, k) || is_terminal(m, k);
    (0..3).any(known).then(|| known(n))
}

/// `x.m(args)` ohne `?.`: (Name, Empfänger, Argumente)
fn method_of(e: &Expr) -> Option<(&str, &Expr, &[Arg])> {
    if let ExprKind::Call { callee, args, .. } = &e.kind {
        if let ExprKind::Member { object, name, safe: false, .. } = &callee.kind {
            return Some((name.name.as_str(), object, args));
        }
    }
    None
}

fn plain_args(args: &[Arg]) -> bool {
    args.iter().all(|a| !a.borrow_mut)
}

/// Bezeichner `seq` eines Aufrufs `x.seq()` bzw. `seqFrom` eines Aufrufs `x.seqFrom(k)` (M47)
fn seq_ident(e: &Expr) -> Option<&Ident> {
    if let ExprKind::Call { callee, args, .. } = &e.kind {
        if let ExprKind::Member { name, safe: false, .. } = &callee.kind {
            if name.name == "seq" && args.is_empty() {
                return Some(name);
            }
            if name.name == "seqFrom" && args.len() == 1 && plain_args(args) {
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
    let ExprKind::Call { callee, args, .. } = &e.kind else { return false };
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

/// Anfang mit Stufen wie [`is_source`] in den Gliedern hinter einem `?.`
fn is_safe_source(fb: &HashSet<String>, e: &Expr) -> bool {
    let ExprKind::Call { callee, args, .. } = &e.kind else { return false };
    let ExprKind::Member { object, name, safe: true, cont } = &callee.kind else { return false };
    if name.name == "seq" && args.is_empty() || name.name == "seqFrom" && args.len() == 1 && plain_args(args) {
        return !fb.contains(&key('s', name.span));
    }
    *cont && is_stage(&name.name, args.len()) && plain_args(args) && is_safe_source(fb, object)
}

/// Ausdruck `x?.a.seq()….count().b`: Unter den Gliedern hinter seinem letzten `?.` steht eine Kette mit
/// Endoperation (R-6.16, R-13.109)
fn is_safe_chain(fb: &HashSet<String>, e: &Expr) -> bool {
    let (mut x, mut found) = (e, false);
    loop {
        let (link, args) = match &x.kind {
            ExprKind::Call { callee, args, .. } => (&callee.kind, Some(args)),
            k => (k, None),
        };
        x = match link {
            ExprKind::Member { object, name, safe: true, cont } => {
                found = found || args.is_some_and(|a| is_terminal(&name.name, a.len()) && plain_args(a) && is_safe_source(fb, object));
                if !cont {
                    return found;
                }
                object
            }
            ExprKind::Index { object, cont: true, .. } | ExprKind::Slice { object, cont: true, .. } => object,
            _ => return false,
        };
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
    match &mut s.kind {
        StmtKind::ForEach { mutable: false, borrow_mut: false, iter, .. } | StmtKind::ForEachParts { iter, .. } => unparen_into(fb, iter),
        _ => {}
    }
}

fn is_for_chain(fb: &HashSet<String>, s: &Stmt) -> bool {
    match &s.kind {
        StmtKind::ForEach { mutable: false, borrow_mut: false, iter, .. } | StmtKind::ForEachParts { iter, .. } => is_source(fb, iter),
        _ => false,
    }
}

/// M46 (R-8.23): Zerlegung über eine Quelle, die keine Kette ist: Einträge einer Map (zwei
/// Namen) und, seit M49, Tupel; die Prüfung meldet jede andere Quelle
fn is_entry_for(s: &Stmt) -> bool {
    matches!(&s.kind, StmtKind::ForEachParts { parts, .. } if parts.len() >= 2)
}

fn term_is(fb: &HashSet<String>, e: &Expr, want_for_each: bool) -> bool {
    is_terminal_chain(fb, e) && (method_of(e).map(|m| m.0) == Some("forEach")) == want_for_each
}

fn hoistable(fb: &HashSet<String>, s: &Stmt) -> bool {
    match &s.kind {
        StmtKind::LocalVar(d) => d.init.as_ref().is_some_and(|e| term_is(fb, e, false)),
        StmtKind::Return { borrow_mut: false, value: Some(v), .. } => term_is(fb, v, false),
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
    // M53: ein Parameter mit shared oder weak ist ein gewöhnlicher Parameter (wie in crescc)
    ps.len() == n && ps.iter().enumerate().all(|(i, p)| !p.mutable && (p.ty.ownership == Some(Ownership::Own)) == (first_own && i == 0))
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
        StmtKind::While { body, .. } | StmtKind::DoWhile { body, .. } | StmtKind::For { body, .. } | StmtKind::ForEach { body, .. } | StmtKind::ForEachParts { body, .. } => has_jump(body),
        StmtKind::Switch { cases, .. } => cases.iter().any(|c| c.body.iter().any(has_jump)),
        StmtKind::Try { body, catches, finally } => has_jump_block(body) || catches.iter().any(|c| has_jump_block(&c.body)) || finally.as_ref().is_some_and(has_jump_block),
        _ => false,
    }
}

fn is_loop(s: &Stmt) -> bool {
    matches!(s.kind, StmtKind::While { .. } | StmtKind::DoWhile { .. } | StmtKind::For { .. } | StmtKind::ForEach { .. } | StmtKind::ForEachParts { .. })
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

/// Ausdruck, dessen Wert sich bis zum Ende der Kette nicht ändern kann (Literale, Konstanten)
fn fixed(e: &Expr) -> bool {
    match &e.kind {
        ExprKind::Literal(_) | ExprKind::Static(_) => true,
        ExprKind::Paren(x) | ExprKind::Copy(x) => fixed(x),
        ExprKind::Tuple(xs) | ExprKind::Array(xs) => xs.iter().all(fixed),
        _ => false,
    }
}

/// Wird mit `ref var` gebunden, ohne die Rückmeldung b abzuwarten: ein Name, `this` und eine
/// Auswahl (`c ? a : b`, `a ?? b`), deren Seiten Orte oder Zwischenwerte sind
fn by_ref(e: &Expr) -> bool {
    match &e.kind {
        ExprKind::Name(_) | ExprKind::This | ExprKind::Conditional { .. } | ExprKind::Coalesce { .. } => true,
        ExprKind::Paren(x) => by_ref(x),
        _ => false,
    }
}

/// Feld, Element oder `as` auf einem Pfad oder ein Name an seinem Anfang; alles andere ist eine Wurzel
/// (ein Bereich auch, denn seine Elemente bindet nur eine Variable mit ihm)
fn is_step(e: &Expr) -> bool {
    match &e.kind {
        ExprKind::Name(_) | ExprKind::This | ExprKind::Base | ExprKind::Static(_) => true,
        ExprKind::Member { .. } | ExprKind::Index { .. } | ExprKind::As { .. } => true,
        ExprKind::Paren(x) => is_step(x),
        _ => false,
    }
}

/// Ein Bereich `v[a..b]` (R-5.21)?
fn is_range(e: &Expr) -> bool {
    match &e.kind {
        ExprKind::Paren(x) => is_range(x),
        k => matches!(k, ExprKind::Slice { .. }),
    }
}

/// Feld oder Element unter einem Zwischenwert oder einer Auswahl, `f().g` oder `(c ? a : b).g`
fn has_root(e: &Expr) -> bool {
    match &e.kind {
        ExprKind::Paren(x) => has_root(x),
        ExprKind::Member { object, .. } | ExprKind::Index { object, .. } => !is_step(object) || has_root(object),
        ExprKind::As { expr, .. } => !is_step(expr) || has_root(expr),
        _ => false,
    }
}

/// Stelle, an der die Prüfung zurückmeldet, wie die Wurzel e eines Pfads zu binden ist: der Name der
/// gerufenen Methode, sonst der Anfang des Ausdrucks
fn root_at(e: &Expr) -> Span {
    let span = match &e.kind {
        ExprKind::Call { callee, .. } => match &callee.kind {
            ExprKind::Member { name, .. } => name.span,
            ExprKind::Static(sr) => sr.member.span,
            _ => callee.span,
        },
        _ => e.span,
    };
    span.real()
}

// ------------------------------------------------------------------ Reihenfolge (R-13.110)

// Was die Auswertung eines Stücks (einer Quelle oder eines Arguments) für die anderen bedeutet,
// als Summe; 0: Literale, Konstanten und gewöhnliche Lambdas, die erst in der Schleife laufen

/// Aufruf, `new`, `++`, own-Lambda, Verschieben: ändert womöglich etwas
const ACTS: u8 = 1;
/// kann mit einem Programmfehler enden
const FAILS: u8 = 2;
/// liest etwas, das sich ändern kann
const READS: u8 = 4;
/// liest darunter ein Feld, womöglich hinter einem `shared`-Verweis
const FIELD: u8 = 8;
/// ruft vor der Schleife `begin` der rechten Seite von zip; einen Namen kann es nicht ändern
const BEGINS: u8 = 16;

/// Ein Stück der Kette in der Reihenfolge des Textes
struct Piece {
    bits: u8,
    /// eine Quelle oder ein Argument einer rechten Seite von zip: Es läuft ohne
    /// [`Desugar::ordered`] erst nach den Argumenten der Kette
    apart: bool,
    /// hinter einer sammelnden Stufe
    late: bool,
}

/// Ist zu sehen, welches von zwei Stücken zuerst ausgewertet wird?
fn meet(a: u8, b: u8) -> bool {
    let one = |a: u8, b: u8| a & ACTS != 0 && b != 0 || a & BEGINS != 0 && b & (FAILS | FIELD) != 0;
    one(a, b) || one(b, a) || a & b & FAILS != 0
}

fn weigh(e: &Expr) -> u8 {
    match &e.kind {
        ExprKind::Literal(_) | ExprKind::Static(_) | ExprKind::Lambda { own: false, .. } => 0,
        ExprKind::Name(_) | ExprKind::This | ExprKind::Base => READS,
        ExprKind::Call { .. } | ExprKind::New { .. } | ExprKind::Lambda { .. } => ACTS,
        ExprKind::PostInc(_) | ExprKind::PostDec(_) | ExprKind::Unary { op: UnaryOp::PreInc | UnaryOp::PreDec, .. } => ACTS,
        ExprKind::Unary { op: UnaryOp::Not, expr: x } | ExprKind::Paren(x) | ExprKind::Copy(x) => weigh(x),
        ExprKind::Unary { expr, .. } | ExprKind::Cast { expr, .. } | ExprKind::As { expr, .. } => FAILS | weigh(expr),
        ExprKind::Binary { left, right, .. } => FAILS | weigh(left) | weigh(right),
        ExprKind::Index { object, index, .. } => FAILS | weigh(object) | weigh(index),
        ExprKind::Slice { object, from, to, .. } => FAILS | weigh(object) | from.iter().chain(to).fold(0, |w, x| w | weigh(x)),
        ExprKind::Member { object, .. } => READS | FIELD | weigh(object),
        ExprKind::Coalesce { left, right } => weigh(left) | weigh(right),
        ExprKind::Conditional { cond, then, otherwise } => weigh(cond) | weigh(then) | weigh(otherwise),
        // ein Element kann hineinverschoben werden
        ExprKind::Tuple(xs) | ExprKind::Array(xs) => {
            let w = xs.iter().fold(0, |w, x| w | weigh(x));
            if w == 0 { 0 } else { w | ACTS }
        }
    }
}

/// Gewicht des Arguments i der Stufe oder Endoperation m
fn weigh_arg(m: &str, args: &[Arg], i: usize) -> u8 {
    let e = &args[i].expr;
    let w = weigh(e);
    if matches!(m, "chunked" | "windowed") {
        // ein Wert unter 1 ist ein Programmfehler (R-13.119)
        let above = matches!(&e.kind, ExprKind::Literal(Literal::Int(s)) if s.starts_with(|c: char| ('1'..='9').contains(&c)));
        return if above { w } else { w | FAILS };
    }
    if m == "fold" && i == 0 && w != 0 {
        // der Startwert wird verschoben, wenn er kein Grundwert ist
        let prim = matches!(&args[1].expr.kind, ExprKind::Lambda { params, .. } if params.first().is_some_and(|p| matches!(&p.ty, Type { base: BaseType::Primitive(_), suffixes, .. } if suffixes.is_empty())));
        return if prim { w } else { w | ACTS };
    }
    w
}

// ------------------------------------------------------------------ Umschreibung

struct Stage {
    name: String,
    args: Vec<Expr>,
    /// Stelle des Bezeichners der Stufe
    at: Span,
}

#[derive(Default)]
struct Chain {
    src: Option<Expr>,
    /// M47: `seqFrom(k)`: der Schlüssel, ab dem die Quelle gelesen wird (seek statt begin)
    from: Option<Expr>,
    /// Stelle des Bezeichners `seq` bzw. `range` (kurze Form), Schlüssel der Rückmeldungen
    seq_at: Option<Span>,
    range_at: Option<Span>,
    range: Vec<Expr>,
    stages: Vec<Stage>,
    term: String,
    /// Stelle des Bezeichners der Endoperation
    term_at: Span,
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
    /// M65 (R-13.110): Es ist zu sehen, in welcher Reihenfolge Quellen und Argumente der Kette
    /// laufen ([`Desugar::visible`]). Dann stehen sie in der Reihenfolge des Textes in arg_pre, vor
    /// allem Zustand und vor der ersten Schleife; sonst sparsamer wie vor M65: die Argumente in
    /// pre, die Quellen dahinter oder erst im Kopf der Schleife
    ordered: bool,
    arg_pre: Vec<Stmt>,
    pre: Vec<Stmt>,
    /// Grenzen von `Seq::range`, die noch nicht in arg_pre oder pre stehen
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
    /// Art jeder Literalstelle nach Nummer (Kopien eines gemeinsamen Rumpfs, M43)
    lit_ctx: HashMap<u32, LiteralContext>,
    /// M43: die Kette enthält flatMap oder concat (mehrere Schleifen, Loop)
    general: bool,
    loops: Vec<Loop>,
    slots: Vec<Vec<Stmt>>,
    slot_uses: Vec<u32>,
    flags: Vec<Flag>,
    segs: Vec<Seg>,
    seg_stack: Vec<usize>,
    /// Vorlage, zu der body gehört; innerste Schleife am Schreibpunkt; body ist ein gemeinsamer
    /// Rumpf nach concat (dort setzt continue nur den Rumpf fort, jeder Abbruch geht über Merker)
    cur_slot: Option<usize>,
    ctx_loop: i64,
    in_join: bool,
    root: Vec<Stmt>,
    /// M45: Teile eines mehrteiligen Elements (Name, eigener Wert); leer: ein Teil (cur, cur_owned)
    parts: Vec<(String, bool)>,
    /// Zustand der rechten Seiten von zip (Stelle, Zustand ihrer Stufen, ohne ordered auch Quelle
    /// und Argumente): vor der Schleife, nach dem übrigen Zustand
    zip_pre: Vec<Stmt>,
    /// Cursor der rechten Seiten von zip, die noch zu beginnen sind (begin_zips)
    zip_begins: Vec<ZipBegin>,
    /// Merker: Ein take(0) in einem Abschnitt davor hat die Kette beendet (leer: keines)
    cut: String,
    /// der Abschnitt vor einer sammelnden Stufe hat eine Quelle, die bis zum Ende der Kette
    /// geliehen bleibt (mit flatMap oder concat; sonst want_pos)
    keep_src: bool,
    /// die Stufen der rechten Seite von zip werden umgeschrieben: continue holt das nächste
    /// Element, ein Abbruch setzt zend, take setzt zstop
    zip_mode: bool,
    zend: String,
    zstop: String,
    /// M46: Quelle des nächsten Abschnitts nach einer sammelnden Stufe (wird an seinem Anfang
    /// gebunden)
    buf_in: Option<BufSrc>,
    /// M46: der Abschnitt endet an einer sammelnden Stufe an dieser Stelle; die Quelle wird
    /// gebunden, mit true werden Borrows auf ihre Elemente als Stelle abgelegt
    want_pos: Option<(Span, bool)>,
    /// M46: Teile, deren Element über eine Stelle in einer Quelle wieder erreichbar ist
    pos_parts: Vec<PosPart>,
    /// M46: die Quelle wird mit Stelle durchlaufen
    pos_loop: Option<PosLoop>,
    /// M46: der Abschnitt endet an einer sortierenden Stufe (Borrows rechts von zip als Stelle)
    sectioning: bool,
}

fn dummy() -> Expr {
    Expr { kind: ExprKind::Literal(Literal::Null), span: Span { line: 0, col: 0 }, id: 0 }
}

fn dummy_stmt() -> Stmt {
    Stmt { kind: StmtKind::Break, span: Span { line: 0, col: 0 }, role: Role::Local }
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
            } else if is_entry_for(&s) {
                let f = self.entry_loop(s);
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
        } else if is_entry_for(s) {
            let f = std::mem::replace(s, dummy_stmt());
            *s = self.entry_loop(f);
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
            StmtKind::ForEach { iter, body, .. } | StmtKind::ForEachParts { iter, body, .. } => {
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
        if is_safe_chain(&self.fb, e) {
            let x = std::mem::replace(e, dummy());
            *e = self.skip_null(x);
        }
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
            ExprKind::Call { callee, args, .. } => {
                self.walk_expr(callee);
                for a in args {
                    self.walk_expr(&mut a.expr);
                }
            }
            ExprKind::Index { object, index, .. } => {
                self.walk_expr(object);
                self.walk_expr(index);
            }
            ExprKind::Slice { object, from, to, .. } => {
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
            inner.push(self.stmt(StmtKind::Return { borrow_mut: false, lam: false, value: Some(n) }));
        }
        self.called(inner)
    }

    /// `(() => { … })()`
    fn called(&mut self, stmts: Vec<Stmt>) -> Expr {
        let b = self.block(stmts);
        let lam = self.expr(ExprKind::Lambda { own: false, params: Vec::new(), body: LambdaBody::Block(b) });
        let par = self.expr(ExprKind::Paren(Box::new(lam)));
        self.expr(ExprKind::Call { callee: Box::new(par), args: Vec::new(), fmt: None })
    }

    /// Kette hinter `?.` ([`is_safe_chain`]): Ist `x` in `x?.a.seq()….count().b` null, entfällt der Rest
    /// samt seinen Argumenten, und der Wert ist null (R-6.16, R-6.17):
    /// `(() => { ref var g = x; if (g != null) { return g.a.seq()….count().b; } return null; })()`,
    /// ohne return, wenn der Rest nichts liefert (forEach, sonst Rückmeldung n)
    fn skip_null(&mut self, mut e: Expr) -> Expr {
        let start = e.span.real();
        self.at = start;
        let last = matches!(&e.kind, ExprKind::Call { callee, .. } if matches!(&callee.kind, ExprKind::Member { name, .. } if name.name == "forEach"));
        self.counter += 1;
        let g = format!("$seqg{}", self.counter);
        let (x, at) = self.cut_safe(&mut e, &g);
        let name = self.key_ident(&g, at);
        let mut out = Vec::new();
        self.bind(name, x, at, &mut out);
        self.info.bound = true;
        let empty = last || self.fb.contains(&key('n', at));
        self.at = at;
        let rest = if empty { StmtKind::Expr(ExprStmt::Expr(e)) } else { StmtKind::Return { borrow_mut: false, lam: true, value: Some(e) } };
        let rest = self.stmt(rest);
        self.at = start;
        let rest = self.block1(rest);
        let (gn, nl) = (self.name(&g), self.lit(Literal::Null));
        let c = self.bin(BinaryOp::Ne, gn, nl);
        out.push(self.ifs(c, rest, None));
        if !empty {
            let nl = self.lit(Literal::Null);
            out.push(self.stmt(StmtKind::Return { borrow_mut: false, lam: false, value: Some(nl) }));
        }
        self.called(out)
    }

    /// Macht die Glieder von `x?.a.b()` hinter dem letzten `?.` zu gewöhnlichen Gliedern der Variable g;
    /// liefert `x` und die Stelle des ersten Glieds dahinter.
    fn cut_safe(&mut self, e: &mut Expr, g: &str) -> (Expr, Span) {
        let link = match &mut e.kind {
            ExprKind::Call { callee, .. } => &mut callee.kind,
            k => k,
        };
        match link {
            ExprKind::Member { object, name, safe, cont } => {
                *safe = false;
                if std::mem::take(cont) {
                    return self.cut_safe(object, g);
                }
                let at = name.span.real();
                let n = self.name(g);
                (std::mem::replace(&mut **object, n), at)
            }
            ExprKind::Index { object, cont, .. } | ExprKind::Slice { object, cont, .. } => {
                *cont = false;
                self.cut_safe(object, g)
            }
            _ => unreachable!(),
        }
    }

    /// `for (T x : kette) S` und (M45) `for ((T₁ x₁, …, Tₙ xₙ) : kette) S`
    fn for_loop(&mut self, f: Stmt) -> Stmt {
        let at = f.span;
        let (vars, iter, body, with_mut) = match f.kind {
            StmtKind::ForEach { ty, name, iter, body, .. } => (vec![(ty, name)], iter, body, false),
            StmtKind::ForEachParts { parts, iter, body, muts, borrow_mut } => {
                let m = borrow_mut || muts.contains(&true);
                (parts, iter, body, m)
            }
            _ => unreachable!(),
        };
        self.at = at;
        let mut c = Chain::default();
        self.ordered = self.visible(&iter);
        self.collect_into(iter, &mut c);
        // M46: an sammelnden Stufen in Abschnitte geteilt
        let mut sec = Vec::new();
        if c.stages.iter().any(|s| is_collecting(&s.name)) {
            let (s, fc) = self.sections(c);
            sec = s;
            c = fc;
        }
        self.start_chain(&mut c);
        let ps = self.elem_parts();
        if with_mut {
            // M54 (R-8.23): mut in einer Zerlegung gibt es über einer Kette nicht; die Namen
            // gelten als fehlerhaft (ohne Folgemeldungen)
            let r = at.real();
            let d = self.late(&format!("$seqd_{}_{}", r.line, r.col));
            self.pre.push(d);
            for (_, name) in vars {
                let d = self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Var, name, init: None, late: true }));
                self.body.push(d);
            }
        } else if ps.len() == 1 && vars.len() >= 2 {
            // M46 (R-8.23): Zerlegung eines Eintrags einer Map, seit M49 auch eines Tupels, über
            // $seqm_Zeile_Spalte_Namen (die Prüfung meldet ein Element, das keines von beiden
            // ist oder nicht so viele Teile hat)
            let r = at.real();
            let e = format!("$seqm_{}_{}_{}", r.line, r.col, vars.len());
            let name = self.syn_ident(&e);
            let init = self.name(&ps[0].0.clone());
            let d = self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name, init });
            self.body.push(d);
            self.entry_parts(vars, &e, false, at);
        } else if ps.len() != vars.len() {
            // R-13.116: die Namen passen nicht zu den Teilen; sie gelten als fehlerhaft
            self.marker_p('f', "for", ps.len(), vars.len(), at);
            for (_, name) in vars {
                let d = self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Var, name, init: None, late: true }));
                self.body.push(d);
            }
        } else {
            for ((ty, name), (part, owned)) in vars.into_iter().zip(ps) {
                // M46: ein Ausschnitt aus chunked/windowed, eben als var p = z[a..e]; deklariert,
                // wird gleich die Schleifenvariable (spart das Verschieben je Element)
                if owned && !self.general && self.retarget_slice(&part, &ty, &name) {
                    continue;
                }
                let bind = self.bind_part(ty, name, &part, owned);
                self.body.push(bind);
            }
        }
        if self.general {
            self.for_body_general(*body);
        } else if !self.stop.is_empty() && has_loop_continue(&body) {
            // continue im Rumpf darf die Abbruchprüfung am Ende des Durchlaufs nicht
            // überspringen: bool brk = false; do { S } while (false); if (brk) break;
            let brk = self.break_var();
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
        let mut out = std::mem::take(&mut self.arg_pre);
        out.append(&mut sec);
        out.append(&mut self.pre);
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
        self.ordered = self.visible(&e);
        let mut c = Chain::default();
        let ExprKind::Call { callee, args, .. } = e.kind else { unreachable!() };
        let ExprKind::Member { object, name, .. } = callee.kind else { unreachable!() };
        c.term = name.name;
        c.term_at = name.span;
        c.targs = args.into_iter().map(|a| a.expr).collect();
        self.collect_into(*object, &mut c);
        // M46: an sammelnden Stufen in Abschnitte geteilt; Puffer und Quelle bleiben bis zum
        // Ende der Kette in einem eigenen Block
        let mut sec = None;
        if c.stages.iter().any(|s| is_collecting(&s.name)) {
            let (s, fc) = self.sections(c);
            sec = Some(s);
            c = fc;
        }
        self.start_chain(&mut c);
        // was die Endoperation erzeugt, steht an ihrer Stelle wie bei den Stufen
        let chain = std::mem::replace(&mut self.at, c.term_at.real());
        let r = self.terminal(&mut c);
        self.at = chain;
        let lp = self.make_loop(&mut c);
        let mut start = std::mem::take(&mut self.arg_pre);
        if let Some(s) = sec {
            start.extend(s);
            self.need_scope = true;
        }
        start.append(&mut self.pre);
        self.pre = start;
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
        let ExprKind::Call { callee, args, .. } = e.kind else { unreachable!() };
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
                if name.name == "seqFrom" && args.len() == 1 {
                    // M47: wie seq(), die Quelle wird gebunden und ab seek(k) gelesen
                    c.src = Some(*object);
                    c.seq_at = Some(name.span);
                    self.info.seq = true;
                    self.info.bound = true;
                    c.from = args.into_iter().next().map(|a| a.expr);
                    return;
                }
                self.collect_into(*object, c);
                let at = name.span;
                c.stages.push(Stage { name: name.name, args: args.into_iter().map(|a| a.expr).collect(), at });
            }
            _ => unreachable!(),
        }
    }

    // -------------------------------------------------------------- Reihenfolge

    /// Ist zu sehen, ob die Quellen und Argumente der Kette e in der Reihenfolge des Textes laufen,
    /// alle vor dem ersten Element (R-13.110)? Die Argumente der Kette stehen unter sich auch sonst
    /// richtig; hinter einer sammelnden Stufe zählt jedes, weil davor schon Elemente gelesen werden.
    fn visible(&self, e: &Expr) -> bool {
        let mut ps = Vec::new();
        self.pieces(e, &mut ps, &mut (false, false));
        let pair = |i: usize| ps[..i].iter().any(|b| (ps[i].apart || b.apart) && meet(ps[i].bits, b.bits));
        (0..ps.len()).any(|i| ps[i].late && ps[i].bits != 0 || pair(i))
    }

    /// Die Stücke der Kette oder Quelle e; late: Steht schon eine sammelnde Stufe davor? Und stand
    /// vor der letzten sammelnden Stufe eine (für thenBy, das zu ihr gehört)?
    fn pieces(&self, e: &Expr, out: &mut Vec<Piece>, late: &mut (bool, bool)) {
        if paren_source(&self.fb, e) {
            let ExprKind::Paren(x) = &e.kind else { unreachable!() };
            return self.pieces(x, out, late);
        }
        if !is_base(&self.fb, e) {
            if let Some((m, recv, args)) = method_of(e).filter(|m| is_source(&self.fb, m.1)) {
                self.pieces(recv, out, late);
                match m {
                    // der Rumpf des Lambdas läuft je Element mit seiner eigenen Reihenfolge
                    "flatMap" => {}
                    "concat" => self.pieces(&args[0].expr, out, late),
                    "zip" => {
                        let first = out.len();
                        self.pieces(&args[0].expr, out, late);
                        let ExprKind::Call { callee, .. } = &e.kind else { unreachable!() };
                        if matches!(&callee.kind, ExprKind::Member { name, .. } if self.fb.contains(&key('c', name.span))) {
                            out[first].bits |= BEGINS;
                        }
                        out[first..].iter_mut().for_each(|p| p.apart = true);
                    }
                    _ => {
                        let late = if is_then(m) { late.1 } else { late.0 };
                        out.extend((0..args.len()).map(|i| Piece { bits: weigh_arg(m, args, i), apart: false, late }));
                    }
                }
                if is_collecting(m) {
                    *late = (true, late.0);
                }
                return;
            }
        }
        let bits = match &e.kind {
            // seek(k) des Programms läuft gleich nach k
            ExprKind::Call { callee, args, .. } if is_base(&self.fb, e) => match &callee.kind {
                ExprKind::Member { object, .. } if args.is_empty() => weigh(object),
                ExprKind::Member { .. } => ACTS,
                _ => args.iter().fold(0, |w, a| w | weigh(&a.expr)),
            },
            _ => weigh(e),
        };
        out.push(Piece { bits, apart: true, late: late.0 });
    }

    /// Wohin die Argumente der Kette kommen
    fn arg_list(&mut self) -> &mut Vec<Stmt> {
        if self.ordered {
            &mut self.arg_pre
        } else {
            &mut self.pre
        }
    }

    /// Bindet eine Quelle oder einen Funktionswert ([`Desugar::bind`]) unter den Argumenten
    fn bind_arg(&mut self, name: Ident, src: Expr, at: Span) -> bool {
        let mut out = std::mem::take(self.arg_list());
        let lent = self.bind(name, src, at, &mut out);
        *self.arg_list() = out;
        lent
    }

    // -------------------------------------------------------------- Kette

    fn start_chain(&mut self, c: &mut Chain) {
        self.pre = Vec::new();
        self.body = Vec::new();
        self.post = Vec::new();
        self.stop = String::new();
        self.take_seen = false;
        self.need_scope = false;
        self.parts = Vec::new();
        self.zip_pre = Vec::new();
        self.zip_begins = Vec::new();
        if self.buf_in.is_none() {
            self.cut = String::new();
        }
        self.pos_parts = Vec::new();
        self.pos_loop = None;
        let want = self.want_pos.take();
        self.general = c.stages.iter().any(|s| s.name == "flatMap" || s.name == "concat");
        if self.general {
            self.start_general(c);
            return;
        }
        let has_take = c.stages.iter().any(|s| s.name == "take");
        // die Quelle der Kette, nicht der Bereich über die Puffer eines Abschnitts davor
        let place = self.ordered && self.buf_in.is_none();
        if !c.range.is_empty() {
            self.range_setup(c);
            if place {
                self.arg_pre.append(&mut self.range_pre);
            }
            // Platzhalter, damit c.range nicht leer ist (Kennzeichen für die Bereichsschleife)
            c.range.push(dummy());
            self.cur = self.fresh();
        } else {
            self.cur = self.fresh();
        }
        self.elem = self.cur.clone();
        // ein Wert aus Seq::range ist ein eigener Wert
        self.cur_owned = !c.range.is_empty();
        // M46: vor einer sammelnden Stufe wird die Quelle mit Stelle durchlaufen, damit ein
        // geliehenes Element als Stelle abgelegt werden kann (Art nach der Rückmeldung, M45)
        // M47: seqFrom wird immer gebunden ($seqkN) und mit Cursor ab seek(k) durchlaufen
        let seek = c.from.is_some() && c.range.is_empty() && c.src.is_some();
        let want = match want {
            None if seek => Some((c.seq_at.unwrap_or(self.at), false)),
            w => w,
        };
        if let Some((bat, positions)) = want {
            if c.range.is_empty() && c.src.is_some() {
                let kind = if seek { 'c' } else { self.src_kind(bat) };
                self.counter += 1;
                let z = format!("{}{}", if seek { "$seqk" } else { "$seqz" }, self.counter);
                let pos = positions && (kind == 'v' || kind == 'c');
                let idx = if pos || seek { self.fresh() } else { String::new() };
                if pos {
                    self.pos_parts.push(PosPart { part: self.cur.clone(), pos: idx.clone(), z: z.clone(), kind });
                }
                let from = if seek { c.from.take() } else { None };
                self.pos_loop = Some(PosLoop { z, idx, kind, at: bat, pos, from, start: String::new() });
            }
        }
        if place {
            if self.pos_loop.is_some() {
                self.bind_pos(c);
            } else if c.src.as_ref().is_some_and(|s| !fixed(s)) {
                self.bind_src(c);
            }
        }
        if has_take {
            self.stop = self.fresh();
            let stop = self.stop.clone();
            let f = self.lit(Literal::Bool(false));
            let d = self.local_prim(Primitive::Bool, &stop, f);
            self.pre.push(d);
        }
        self.inject_buf();
        let stages = std::mem::take(&mut c.stages);
        for s in stages {
            self.stage_at(s);
        }
    }

    /// Eine Stufe; was sie erzeugt, steht an ihrer Stelle, nicht am Anfang der Kette (Meldungen,
    /// Anhalten im Debugger)
    fn stage_at(&mut self, s: Stage) {
        let chain = std::mem::replace(&mut self.at, s.at.real());
        match s.name.as_str() {
            "flatMap" => self.flat_map_stage(s.args, s.at),
            "concat" => self.concat_stage(s.args, s.at),
            _ => self.stage(&s.name, s.args, s.at),
        }
        self.at = chain;
    }

    /// Seq::range(from, to[, step]): Grenzen in der Reihenfolge der Argumente nach range_pre
    fn range_setup(&mut self, c: &mut Chain) {
        {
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
        }
    }

    fn stage(&mut self, m: &str, args: Vec<Expr>, at: Span) {
        if m == "zip" {
            self.zip_stage(args, at);
            return;
        }
        if is_collecting(m) {
            // M46 (R-13.118): eine sammelnde Stufe in der Kette im Lambda von flatMap oder im
            // Argument von concat; gemeldet an der Hilfsform $seqq_Zeile_Spalte_Stufe, die Stufe
            // entfällt
            let r = at.real();
            let d = self.late(&format!("$seqq_{}_{}_{}", r.line, r.col, m));
            self.pre.push(d);
            return;
        }
        if is_then(m) {
            // M49 (R-13.127): thenBy nicht direkt hinter sortedBy, sortedByDescending oder einem
            // anderen thenBy; gemeldet an der Hilfsform $seqt_Zeile_Spalte_Stufe, die Stufe entfällt
            let r = at.real();
            let d = self.late(&format!("$seqt_{}_{}_{}", r.line, r.col, m));
            self.pre.push(d);
            return;
        }
        if m == "unpack" {
            self.unpack_stage(at);
            return;
        }
        let fun = args.into_iter().next().unwrap_or_else(dummy);
        match m {
            "enumerate" => {
                // M45: vor die Teile tritt die Stelle unter den Elementen, die die Stufe erreichen
                let k = self.fresh();
                let z = self.lit(Literal::Int("0".into()));
                let d = self.local_prim(Primitive::I64, &k, z);
                self.pre.push(d);
                let j = self.fresh();
                let d = self.late(&j);
                self.body.push(d);
                let (jn, kn) = (self.name(&j), self.name(&k));
                let a = self.assign(jn, kn);
                self.body.push(a);
                let s = self.incr(&k);
                self.body.push(s);
                let mut ps = vec![(j, true)];
                ps.extend(self.elem_parts());
                self.set_parts(ps);
            }
            "distinct" | "distinctBy" => {
                // M45: wie toSet; das erste Element (bzw. sein Schlüssel) legt die Menge an; sie
                // endet mit der Kette, nicht erst mit dem Block um die Anweisung
                self.need_scope = true;
                let key = if m == "distinct" {
                    if self.need_parts(1, m, at).is_some() {
                        return;
                    }
                    self.cur.clone()
                } else {
                    let mut tb = Vec::new();
                    let v = self.value(fun, &mut tb, m, at);
                    self.body.append(&mut tb);
                    v
                };
                // distinct legt eine Kopie des Elements ab; der Schlüssel von distinctBy ist ein Wert
                let r = if m == "distinct" { self.op_var(m, at) } else { self.fresh() };
                let rs = self.fresh();
                let f = self.fresh();
                let d = self.late(&r);
                self.pre.push(d);
                let d = self.late(&rs);
                self.pre.push(d);
                let tr = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &f, tr);
                self.pre.push(d);
                let (rn, kn) = (self.name(&r), self.name(&key));
                let arr = self.expr(ExprKind::Array(vec![kn]));
                let a1 = self.assign(rn, arr);
                let rn = self.name(&r);
                let call = self.static_call("Sets", "from", vec![rn]);
                let sn = self.name(&rs);
                let a2 = self.assign(sn, call);
                let a3 = self.set_false(&f);
                let first = self.block(vec![a1, a2, a3]);
                let first = self.stmt(StmtKind::Block(first));
                let (sn, kn) = (self.name(&rs), self.name(&key));
                let add = self.method_call(sn, "add", vec![kn]);
                let add = self.stmt(StmtKind::Expr(ExprStmt::Expr(add)));
                let add = self.block1(add);
                let (sn, kn) = (self.name(&rs), self.name(&key));
                let has = self.method_call(sn, "contains", vec![kn]);
                let skip = self.cont();
                let seen = self.ifs(has, skip, Some(add));
                let fnm = self.name(&f);
                let s = self.ifs(fnm, first, Some(seen));
                self.body.push(s);
            }
            "filter" | "takeWhile" => {
                let mut tb = Vec::new();
                let b = self.test(fun, &mut tb, m, at);
                self.body.append(&mut tb);
                let n = self.name(&b);
                let c = self.not(n);
                let bl = if m == "filter" {
                    self.cont()
                } else {
                    let ex = self.exit_stmt();
                    self.block1(ex)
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
                let b = self.test(fun, &mut inner, m, at);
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
                let v = self.value(fun, &mut tb, m, at);
                self.body.append(&mut tb);
                if m == "mapNotNull" {
                    let n = self.name(&v);
                    let nl = self.lit(Literal::Null);
                    let c = self.bin(BinaryOp::Eq, n, nl);
                    let bl = self.cont();
                    let s = self.ifs(c, bl, None);
                    self.body.push(s);
                }
                self.set_parts(vec![(v, true)]);
                if self.zip_mode {
                    // rechts von zip gilt die Verengung nach der Schleife nicht mehr
                    self.non_null_parts();
                }
            }
            "take" if self.zip_mode => {
                // M45: take rechts von zip: nach dem n-ten Element wird nichts mehr gelesen
                let t = self.fresh();
                let k = self.fresh();
                let d = self.local_prim(Primitive::I64, &t, fun);
                self.arg_list().push(d);
                let z = self.lit(Literal::Int("0".into()));
                let d = self.local_prim(Primitive::I64, &k, z);
                self.pre.push(d);
                let stop = self.zstop.clone();
                let (tn, z) = (self.name(&t), self.lit(Literal::Int("0".into())));
                let c = self.bin(BinaryOp::Le, tn, z);
                let s = self.set_true(&stop);
                let bl = self.block1(s);
                let s = self.ifs(c, bl, None);
                self.pre.push(s);
                let s = self.incr(&k);
                self.body.push(s);
                let (kn, tn) = (self.name(&k), self.name(&t));
                let c = self.bin(BinaryOp::Ge, kn, tn);
                let s = self.set_true(&stop);
                let bl = self.block1(s);
                let s = self.ifs(c, bl, None);
                self.body.push(s);
            }
            "take" if self.general => {
                // M43: Merker je Schleife und Abschnitt; wirkt am Ende des Durchlaufs
                let sf = self.flag_for(true);
                let t = self.fresh();
                let k = self.fresh();
                let d = self.local_prim(Primitive::I64, &t, fun);
                self.arg_list().push(d);
                let z = self.lit(Literal::Int("0".into()));
                let d = self.local_prim(Primitive::I64, &k, z);
                self.pre.push(d);
                let (tn, z) = (self.name(&t), self.lit(Literal::Int("0".into())));
                let c = self.bin(BinaryOp::Le, tn, z);
                let s = self.set_true(&sf);
                let bl = self.block1(s);
                let s = self.ifs(c, bl, None);
                self.pre.push(s);
                let s = self.incr(&k);
                self.body.push(s);
                let (kn, tn) = (self.name(&k), self.name(&t));
                let c = self.bin(BinaryOp::Ge, kn, tn);
                let s = self.set_true(&sf);
                let bl = self.block1(s);
                let s = self.ifs(c, bl, None);
                self.body.push(s);
            }
            "take" => {
                let t = self.fresh();
                let k = self.fresh();
                let d = self.local_prim(Primitive::I64, &t, fun);
                self.arg_list().push(d);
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
                self.arg_list().push(d);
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
        if self.zip_mode {
            // rechts von zip: das nächste Element der rechten Seite holen
            out.push(self.stmt(StmtKind::Continue));
            return;
        }
        if self.general {
            // M43: im gemeinsamen Rumpf setzt continue nur ihn fort (do … while (false)); in einer
            // Schleife prüft es vorher die Merker von take dieser Schleife
            let ds = self.deferred_here();
            if !ds.is_empty() {
                let c = self.or_of(&ds);
                let br = self.stmt(StmtKind::Break);
                let bl = self.block1(br);
                let s = self.ifs(c, bl, None);
                out.push(s);
            }
            out.push(self.stmt(StmtKind::Continue));
            return;
        }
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
        let at = c.term_at;
        let nargs = c.targs.len();
        let mut targs = std::mem::take(&mut c.targs).into_iter();
        // M45 (R-13.116): sum, min, max, join und toSet verlangen ein Element mit einem Teil
        // (M49: auch partition, groupBy nur mit einem Argument)
        if matches!(t.as_str(), "sum" | "min" | "max" | "join" | "toSet" | "toSortedSet" | "partition") || (t == "groupBy" && nargs == 1) {
            if let Some(r) = self.need_parts(1, &t, at) {
                return r;
            }
        }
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
                let b = self.test(fun, &mut tb, &t, at);
                self.body.append(&mut tb);
                let rn = self.name(&r);
                let v = self.lit(Literal::Bool(t == "any"));
                let a = self.assign(rn, v);
                let br = self.exit_stmt();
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
                self.effect(fun, at);
                String::new()
            }
            "fold" => {
                let r = self.fresh();
                let acc = targs.next().unwrap();
                let fun = targs.next().unwrap();
                let ps = self.part_names();
                if !self.arity_ok(&fun, ps.len() + 1, ps.len() > 1, "fold", at) {
                    let d = self.late(&r);
                    self.pre.push(d);
                    return r;
                }
                if inlineable(&fun, ps.len() + 1, true) {
                    // Der Akkumulator hat den Typ des ersten Parameters (own A a)
                    let ExprKind::Lambda { params, body: LambdaBody::Expr(x), .. } = fun.kind else { unreachable!() };
                    let mut pi = params.into_iter();
                    let pa = pi.next().unwrap();
                    let mut ta = pa.ty;
                    ta.ownership = None;
                    let rid = self.syn_ident(&r);
                    let d = self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Type(ta), name: rid, init: Some(acc), late: false }));
                    self.arg_list().push(d);
                    let rn = self.name(&r);
                    let bind = self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Var, name: pa.name, init: Some(rn), late: false }));
                    let mut stmts = vec![bind];
                    for (p, n) in pi.zip(ps.iter()) {
                        let rb = self.ref_to(p, n);
                        stmts.push(rb);
                    }
                    let rn = self.name(&r);
                    let a = self.assign(rn, *x);
                    stmts.push(a);
                    let s = self.region(stmts, 1);
                    self.body.push(s);
                } else {
                    // auch ein Lambda mit Blockrumpf gibt dem Startwert den Typ seines ersten
                    // Parameters (R-4.7: das Literal 0 wird i64)
                    let acc_ty = match &fun.kind {
                        ExprKind::Lambda { params, .. } if params.len() == ps.len() + 1 => {
                            let mut t = params[0].ty.clone();
                            t.ownership = None;
                            VarType::Type(t)
                        }
                        _ => VarType::Var,
                    };
                    let rid = self.syn_ident(&r);
                    let d = self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: acc_ty, name: rid, init: Some(acc), late: false }));
                    self.arg_list().push(d);
                    let mut args = vec![self.name(&r)];
                    for n in &ps {
                        args.push(self.name(n));
                    }
                    let fc = self.call_fn(fun, args);
                    let rn = self.name(&r);
                    let a = self.assign(rn, fc);
                    self.body.push(a);
                }
                r
            }
            "sum" => {
                let r = self.op_var(&t, at);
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
                let v = if t == "min" || t == "max" { self.op_var(&t, at) } else { self.fresh() };
                let f = self.fresh();
                let d = self.late(&v);
                self.pre.push(d);
                let tr = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &f, tr);
                self.pre.push(d);
                let cur = self.cur.clone();
                let (vn, cn) = (self.name(&v), self.cur_expr());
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
                    let ex = self.exit_stmt();
                    take1.push(ex);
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
                    let b = self.test(fun, &mut tb, "find", at);
                    self.body.append(&mut tb);
                    let ex = self.exit_stmt();
                    take1.push(ex);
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
            "toVector" | "toSet" | "toSortedSet" => {
                // toSet (M43): das erste Element legt über cres.collections.Sets::from([e]) den
                // Typ der Menge fest, die weiteren kommen mit add hinzu; eine leere Kette nimmt
                // den Weg über einen leeren Vektor desselben Typs (toSortedSet, M47: über
                // SortedSets::from)
                let set = t != "toVector";
                let sets = if t == "toSortedSet" { "SortedSets" } else { "Sets" };
                let r = self.fresh();
                let f = self.fresh();
                let rs = if set { self.fresh() } else { String::new() };
                let d = self.late(&r);
                self.pre.push(d);
                if set {
                    let d = self.late(&rs);
                    self.pre.push(d);
                }
                let tr = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &f, tr);
                self.pre.push(d);
                let (rn, cn) = (self.name(&r), self.cur_expr());
                let arr = self.expr(ExprKind::Array(vec![cn]));
                let mut first = vec![self.assign(rn, arr)];
                if set {
                    let rn = self.name(&r);
                    let call = self.static_call(sets, "from", vec![rn]);
                    let sn = self.name(&rs);
                    first.push(self.assign(sn, call));
                }
                first.push(self.set_false(&f));
                let first = self.block(first);
                let first = self.stmt(StmtKind::Block(first));
                let (tn, cn) = (self.name(if set { &rs } else { &r }), self.cur_expr());
                let push = self.method_call(tn, if set { "add" } else { "push" }, vec![cn]);
                let ps = self.stmt(StmtKind::Expr(ExprStmt::Expr(push)));
                let other = self.block1(ps);
                let fnm = self.name(&f);
                let s = self.ifs(fnm, first, Some(other));
                self.body.push(s);
                let (rn, empty) = (self.name(&r), self.expr(ExprKind::Array(Vec::new())));
                let mut bl = vec![self.assign(rn, empty)];
                if set {
                    let rn = self.name(&r);
                    let call = self.static_call(sets, "from", vec![rn]);
                    let sn = self.name(&rs);
                    bl.push(self.assign(sn, call));
                }
                let bl = self.block(bl);
                let bl = self.stmt(StmtKind::Block(bl));
                let fnm = self.name(&f);
                let s = self.ifs(fnm, bl, None);
                self.post.push(s);
                if set {
                    return rs;
                }
                r
            }
            "groupBy" | "countBy" => {
                // M46: das erste Element legt die Map über Maps::from([(k, [e])]) bzw.
                // Maps::from([(k, 1)]) an, die weiteren gehen über getOrPut; eine leere Kette
                // nimmt den Weg über einen leeren Vektor
                let group = t == "groupBy";
                let fun = targs.next().unwrap();
                let mut tb = Vec::new();
                let k = self.value(fun, &mut tb, &t, at);
                // M49: groupBy(key, value) legt value(element) ab, nach dem Schlüssel
                let gv = match targs.next() {
                    Some(vf) => self.value(vf, &mut tb, &t, at),
                    None => String::new(),
                };
                self.body.append(&mut tb);
                let r = self.fresh();
                let rs = self.fresh();
                let f = self.fresh();
                let d = self.late(&r);
                self.pre.push(d);
                let d = self.late(&rs);
                self.pre.push(d);
                let tr = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &f, tr);
                self.pre.push(d);
                let one = if group {
                    String::new()
                } else {
                    let o = self.fresh();
                    let l = self.lit(Literal::Int("1".into()));
                    let d = self.local_prim(Primitive::I64, &o, l);
                    self.pre.push(d);
                    o
                };
                let v = if group {
                    let x = if gv.is_empty() { self.cur_expr() } else { self.name(&gv) };
                    self.expr(ExprKind::Array(vec![x]))
                } else {
                    self.name(&one)
                };
                let (rn, kn) = (self.name(&r), self.name(&k));
                let pair = self.expr(ExprKind::Tuple(vec![kn, v]));
                let arr = self.expr(ExprKind::Array(vec![pair]));
                let a1 = self.assign(rn, arr);
                let rn = self.name(&r);
                let call = self.static_call("Maps", "from", vec![rn]);
                let sn = self.name(&rs);
                let a2 = self.assign(sn, call);
                let a3 = self.set_false(&f);
                let first = self.block(vec![a1, a2, a3]);
                let first = self.stmt(StmtKind::Block(first));
                let (sn, kn) = (self.name(&rs), self.name(&k));
                let other = if group {
                    // rs.getOrPut(k, () => []).push(e);
                    let empty = self.expr(ExprKind::Array(Vec::new()));
                    let lam = self.expr(ExprKind::Lambda { own: false, params: Vec::new(), body: LambdaBody::Expr(Box::new(empty)) });
                    let g = self.method_call(sn, "getOrPut", vec![kn, lam]);
                    let x = if gv.is_empty() { self.cur_expr() } else { self.name(&gv) };
                    let push = self.method_call(g, "push", vec![x]);
                    let s = self.stmt(StmtKind::Expr(ExprStmt::Expr(push)));
                    self.block1(s)
                } else {
                    // ref mut i64 c = mut rs.getOrPut(k, () => 0); c = c + 1;
                    let z = self.lit(Literal::Int("0".into()));
                    let lam = self.expr(ExprKind::Lambda { own: false, params: Vec::new(), body: LambdaBody::Expr(Box::new(z)) });
                    let g = self.method_call(sn, "getOrPut", vec![kn, lam]);
                    let c = self.fresh();
                    let name = self.syn_ident(&c);
                    let ty = VarType::Type(self.prim_type(Primitive::I64));
                    let d = self.stmt(StmtKind::Ref { ty, mutable: true, name, init: g });
                    let s = self.incr(&c);
                    let b = self.block(vec![d, s]);
                    self.stmt(StmtKind::Block(b))
                };
                let fnm = self.name(&f);
                let s = self.ifs(fnm, first, Some(other));
                self.body.push(s);
                let (rn, empty) = (self.name(&r), self.expr(ExprKind::Array(Vec::new())));
                let a1 = self.assign(rn, empty);
                let rn = self.name(&r);
                let call = self.static_call("Maps", "from", vec![rn]);
                let sn = self.name(&rs);
                let a2 = self.assign(sn, call);
                let bl = self.block(vec![a1, a2]);
                let bl = self.stmt(StmtKind::Block(bl));
                let fnm = self.name(&f);
                let s = self.ifs(fnm, bl, None);
                self.post.push(s);
                rs
            }
            "partition" => {
                // M49: zwei Vektoren wie toVector, nach p getrennt; das erste Element einer Seite
                // legt ihren Vektor an, eine leere Seite nimmt den Weg über einen leeren Vektor
                let fun = targs.next().unwrap();
                let mut tb = Vec::new();
                let b = self.test(fun, &mut tb, &t, at);
                self.body.append(&mut tb);
                let ra = self.fresh();
                let rb = self.fresh();
                let fa = self.fresh();
                let fb = self.fresh();
                for v in [&ra, &rb] {
                    let d = self.late(v);
                    self.pre.push(d);
                }
                for f in [&fa, &fb] {
                    let tr = self.lit(Literal::Bool(true));
                    let d = self.local_prim(Primitive::Bool, f, tr);
                    self.pre.push(d);
                }
                let mut sides = Vec::new();
                for (r, f) in [(&ra, &fa), (&rb, &fb)] {
                    let (rn, cn) = (self.name(r), self.cur_expr());
                    let arr = self.expr(ExprKind::Array(vec![cn]));
                    let a1 = self.assign(rn, arr);
                    let a2 = self.set_false(f);
                    let first = self.block(vec![a1, a2]);
                    let first = self.stmt(StmtKind::Block(first));
                    let (rn, cn) = (self.name(r), self.cur_expr());
                    let push = self.method_call(rn, "push", vec![cn]);
                    let ps = self.stmt(StmtKind::Expr(ExprStmt::Expr(push)));
                    let other = self.block1(ps);
                    let fnm = self.name(f);
                    let s = self.ifs(fnm, first, Some(other));
                    sides.push(self.block1(s));
                }
                let no = sides.pop().unwrap();
                let yes = sides.pop().unwrap();
                let bn = self.name(&b);
                let s = self.ifs(bn, yes, Some(no));
                self.body.push(s);
                for (r, f) in [(&ra, &fa), (&rb, &fb)] {
                    let (rn, empty) = (self.name(r), self.expr(ExprKind::Array(Vec::new())));
                    let a = self.assign(rn, empty);
                    let bl = self.block1(a);
                    let fnm = self.name(f);
                    let s = self.ifs(fnm, bl, None);
                    self.post.push(s);
                }
                let r = self.fresh();
                let (an, bn) = (self.name(&ra), self.name(&rb));
                let tup = self.expr(ExprKind::Tuple(vec![an, bn]));
                let d = self.local_var(&r, tup);
                self.post.push(d);
                r
            }
            "minBy" | "maxBy" => {
                // M49: wie min und max, verglichen werden die Schlüssel über
                // cres.collections.Vectors::compare (wie sortedBy); ersetzt wird nur bei einem
                // echt kleineren bzw. größeren Schlüssel (von gleichen bleibt das erste). Der
                // behaltene Schlüssel endet mit der Kette, nicht erst mit dem Block um die Anweisung
                self.need_scope = true;
                let fun = targs.next().unwrap();
                let mut tb = Vec::new();
                let k = self.value(fun, &mut tb, &t, at);
                self.body.append(&mut tb);
                let v = self.fresh();
                let bk = self.fresh();
                let f = self.fresh();
                let d = self.late(&v);
                self.pre.push(d);
                let d = self.late(&bk);
                self.pre.push(d);
                let tr = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &f, tr);
                self.pre.push(d);
                let mut take = Vec::new();
                for g in 0..2 {
                    let (vn, cn) = (self.name(&v), self.cur_expr());
                    let mut stmts = vec![self.assign(vn, cn)];
                    let (bn, kn) = (self.name(&bk), self.name(&k));
                    stmts.push(self.assign(bn, kn));
                    if g == 0 {
                        stmts.push(self.set_false(&f));
                    }
                    take.push(self.block(stmts));
                }
                let better = take.pop().unwrap();
                let first = take.pop().unwrap();
                let (kn, bn) = (self.name(&k), self.name(&bk));
                let cmp = self.static_call("Vectors", "compare", vec![kn, bn]);
                let z = self.lit(Literal::Int("0".into()));
                let c = self.bin(if t == "minBy" { BinaryOp::Lt } else { BinaryOp::Gt }, cmp, z);
                let better = self.stmt(StmtKind::Block(better));
                let better = self.ifs(c, better, None);
                let first = self.stmt(StmtKind::Block(first));
                let fnm = self.name(&f);
                let s = self.ifs(fnm, first, Some(better));
                self.body.push(s);
                let r = self.fresh();
                let (fnm, nl, vn) = (self.name(&f), self.lit(Literal::Null), self.name(&v));
                let cnd = self.expr(ExprKind::Conditional { cond: Box::new(fnm), then: Box::new(nl), otherwise: Box::new(vn) });
                let d = self.local_var(&r, cnd);
                self.post.push(d);
                r
            }
            "toMap" | "toSortedMap" => {
                // M47: toSortedMap über SortedMaps::from
                let maps = if t == "toSortedMap" { "SortedMaps" } else { "Maps" };
                // M45: toMap() an zwei Teilen, toMap(key, value) an einem; das erste Paar legt
                // die Map über cres.collections.Maps::from([(k, v)]) an, die weiteren kommen mit
                // put hinzu; eine leere Kette nimmt den Weg über einen leeren Vektor
                let (k, v) = if let Some(kf) = targs.next() {
                    if let Some(r) = self.need_parts(1, &t, at) {
                        return r;
                    }
                    let vf = targs.next().unwrap();
                    let mut tb = Vec::new();
                    let k = self.value(kf, &mut tb, &t, at);
                    let v = self.value(vf, &mut tb, &t, at);
                    self.body.append(&mut tb);
                    (k, v)
                } else {
                    if let Some(r) = self.need_parts(2, &t, at) {
                        return r;
                    }
                    let ps = self.part_names();
                    (ps[0].clone(), ps[1].clone())
                };
                let r = self.fresh();
                let rs = self.fresh();
                let f = self.fresh();
                let d = self.late(&r);
                self.pre.push(d);
                let d = self.late(&rs);
                self.pre.push(d);
                let tr = self.lit(Literal::Bool(true));
                let d = self.local_prim(Primitive::Bool, &f, tr);
                self.pre.push(d);
                let (rn, kn, vn) = (self.name(&r), self.name(&k), self.name(&v));
                let pair = self.expr(ExprKind::Tuple(vec![kn, vn]));
                let arr = self.expr(ExprKind::Array(vec![pair]));
                let a1 = self.assign(rn, arr);
                let rn = self.name(&r);
                let call = self.static_call(maps, "from", vec![rn]);
                let sn = self.name(&rs);
                let a2 = self.assign(sn, call);
                let a3 = self.set_false(&f);
                let first = self.block(vec![a1, a2, a3]);
                let first = self.stmt(StmtKind::Block(first));
                let (sn, kn, vn) = (self.name(&rs), self.name(&k), self.name(&v));
                let put = self.method_call(sn, "put", vec![kn, vn]);
                let put = self.stmt(StmtKind::Expr(ExprStmt::Expr(put)));
                let other = self.block1(put);
                let fnm = self.name(&f);
                let s = self.ifs(fnm, first, Some(other));
                self.body.push(s);
                let (rn, empty) = (self.name(&r), self.expr(ExprKind::Array(Vec::new())));
                let a1 = self.assign(rn, empty);
                let rn = self.name(&r);
                let call = self.static_call(maps, "from", vec![rn]);
                let sn = self.name(&rs);
                let a2 = self.assign(sn, call);
                let bl = self.block(vec![a1, a2]);
                let bl = self.stmt(StmtKind::Block(bl));
                let fnm = self.name(&f);
                let s = self.ifs(fnm, bl, None);
                self.post.push(s);
                rs
            }
            _ => {
                // join(sep): sammelt die Teile und verbindet sie am Ende mit string::join, damit der
                // Aufwand linear bleibt; am Namen der Teile erkennt die Prüfung ein Element, das kein
                // string ist
                let r = self.fresh();
                let sep = self.fresh();
                let parts = self.op_var(&t, at);
                let sx = targs.next().unwrap();
                let d = self.local_prim(Primitive::String, &sep, sx);
                self.arg_list().push(d);
                let mut vec = self.prim_type(Primitive::String);
                vec.suffixes.push(TypeSuffix::Vector);
                let (name, empty) = (self.syn_ident(&parts), self.expr(ExprKind::Array(Vec::new())));
                let d = LocalVarDecl { is_const: false, ty: VarType::Type(vec), name, init: Some(empty), late: false };
                let d = self.stmt(StmtKind::LocalVar(d));
                self.pre.push(d);
                let cur = self.cur.clone();
                let (none, cn) = (self.lit(Literal::Str(String::new())), self.name(&cur));
                let text = self.bin(BinaryOp::Add, none, cn);
                let pn = self.name(&parts);
                let push = self.method_call(pn, "push", vec![text]);
                let s = self.stmt(StmtKind::Expr(ExprStmt::Expr(push)));
                self.body.push(s);
                let member = self.syn_ident("join");
                let span = self.span();
                let callee = self.expr(ExprKind::Static(StaticRef { owner: StaticOwner::Primitive(Primitive::String), member, span }));
                let args = [&sep, &parts].map(|n| Arg { borrow_mut: false, expr: self.name(n) }).into();
                let call = self.expr(ExprKind::Call { callee: Box::new(callee), args, fmt: None });
                let d = self.local_prim(Primitive::String, &r, call);
                self.post.push(d);
                r
            }
        }
    }

    /// Schleife über die Quelle mit dem gesammelten Rumpf
    fn make_loop(&mut self, c: &mut Chain) -> Stmt {
        if self.general {
            return self.finish_general();
        }
        self.pre.append(&mut self.range_pre);
        if !self.ordered && self.pos_loop.is_some() {
            self.bind_pos(c);
        }
        if self.stop.is_empty() {
            self.pre.append(&mut self.zip_pre);
            self.begin_zips();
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
        // genau einmal ausgewertet und gebunden (bind); die Schleife läuft nur ohne
        // Abbruchmerker.
        if c.src.as_ref().is_some_and(|s| !pure(s)) {
            self.bind_src(c);
        }
        self.pre.append(&mut self.zip_pre);
        self.begin_zips();
        let lp = self.make_loop_raw(c);
        let n = self.name(&stop);
        let cnd = self.not(n);
        let bl = self.block1(lp);
        self.ifs(cnd, bl, None)
    }

    /// Beginnt die rechten Seiten von zip hinter dem übrigen Zustand, je Abschnitt in der
    /// Reihenfolge des Textes: `var i = z.begin();` bzw., wenn ein take(0) die Kette vorher beenden
    /// kann, `var i; if (!Merker) { i = z.begin(); }`
    fn begin_zips(&mut self) {
        let mut zs = std::mem::take(&mut self.zip_begins);
        zs.sort_by_key(|zb| zb.seg);
        for zb in zs {
            let level = if self.general { self.segs[zb.seg].pre_slot } else { None };
            let saved = std::mem::replace(&mut self.at, zb.at);
            let zn = self.name(&zb.z);
            let call = self.method_call(zn, "begin", Vec::new());
            let mut skip = self.cut_off(&zb.loops, level);
            if !zb.stop.is_empty() {
                let n = self.name(&zb.stop);
                skip = Some(match skip {
                    Some(x) => self.bin(BinaryOp::Or, x, n),
                    None => n,
                });
            }
            let mut add = Vec::new();
            if let Some(x) = skip {
                add.push(self.late(&zb.idx));
                let cnd = self.not(x);
                let i = self.name(&zb.idx);
                let a = self.assign(i, call);
                let bl = self.block1(a);
                add.push(self.ifs(cnd, bl, None));
                if !zb.pos.is_empty() {
                    add.push(self.late(&zb.pos));
                }
            } else {
                add.push(self.local_var(&zb.idx, call));
                if !zb.pos.is_empty() {
                    let i = self.name(&zb.idx);
                    add.push(self.local_var(&zb.pos, i));
                }
            }
            match level {
                None => self.pre.append(&mut add),
                Some(ps) => self.slots[ps].append(&mut add),
            }
            self.at = saved;
        }
    }

    /// Bedingung nach den Argumenten: Ein take(0) schließt alle Schleifen aus `ls` aus. Merker von
    /// take sind dort nur mit n <= 0 gesetzt. `None`, wenn eine der Schleifen in jedem Fall läuft
    fn cut_off(&mut self, ls: &[usize], level: Option<usize>) -> Option<Expr> {
        if !self.general {
            let ns: Vec<String> = [&self.stop, &self.cut].into_iter().filter(|n| !n.is_empty()).cloned().collect();
            return if ns.is_empty() { None } else { Some(self.or_of(&ns)) };
        }
        let mut all = None;
        let mut seen: Vec<Vec<String>> = Vec::new();
        for l in ls {
            let mut ns = Vec::new();
            // die erste Schleife liest nach einer sammelnden Stufe aus deren Puffern
            if *l == 0 && !self.cut.is_empty() {
                ns.push(self.cut.clone());
            }
            ns.extend(self.flags.iter().filter(|f| f.deferred && f.level == level && f.loops.contains(l)).map(|f| f.name.clone()));
            if ns.is_empty() {
                return None;
            }
            if seen.contains(&ns) {
                continue;
            }
            let x = self.or_of(&ns);
            seen.push(ns);
            all = Some(match all {
                Some(a) => self.bin(BinaryOp::And, a, x),
                None => x,
            });
        }
        all
    }

    /// Schleifen des laufenden Abschnitts, die nicht in einem flatMap darin stehen
    fn feeding(&self) -> Vec<usize> {
        if !self.general {
            return Vec::new();
        }
        let s = &self.segs[*self.seg_stack.last().unwrap()];
        s.loops.iter().copied().filter(|l| self.segs[self.loops[*l].seg].pre_slot == s.pre_slot).collect()
    }

    /// Bindet die Quelle der Kette als `$seqsN`; die Schleife läuft über die Bindung
    fn bind_src(&mut self, c: &mut Chain) {
        let src = c.src.take().unwrap();
        let at = c.seq_at.unwrap_or(self.at);
        self.counter += 1;
        let n = format!("$seqs{}", self.counter);
        let name = self.key_ident(&n, at);
        self.bind_arg(name, src, at);
        c.src = Some(self.name(&n));
        self.need_scope = true;
        self.info.bound = true;
    }

    /// M46: Bindet die Quelle, die mit Stelle durchlaufen wird (`$seqzN` wie rechts von zip); M47:
    /// danach der Cursor ab dem Schlüssel, genau einmal und vor der Schleife
    fn bind_pos(&mut self, c: &mut Chain) {
        let mut pl = self.pos_loop.take().unwrap();
        let src = c.src.take().unwrap_or_else(dummy);
        self.bind_source(&pl.z, src, pl.at);
        c.src = Some(self.name(&pl.z));
        if let Some(k) = pl.from.take() {
            let mut into = std::mem::take(self.arg_list());
            pl.start = self.seek_start(&pl.z, k, &mut into);
            *self.arg_list() = into;
        }
        self.pos_loop = Some(pl);
    }

    fn make_loop_raw(&mut self, c: &mut Chain) -> Stmt {
        if let Some(pl) = self.pos_loop.take() {
            if pl.pos || !pl.start.is_empty() {
                return self.pos_loop_raw(pl);
            }
        }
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

    // -------------------------------------------------------------- M43: mehrere Schleifen

    /// Wie start_chain für eine Kette mit flatMap oder concat: die Quelle wird die erste Schleife,
    /// jede Stufe schreibt in den Rumpf der innersten Schleife (bzw. den gemeinsamen Rumpf)
    fn start_general(&mut self, c: &mut Chain) {
        self.loops = Vec::new();
        self.slots = Vec::new();
        self.slot_uses = Vec::new();
        self.flags = Vec::new();
        self.segs = Vec::new();
        self.seg_stack = Vec::new();
        self.root = Vec::new();
        self.cur_slot = None;
        self.ctx_loop = -1;
        self.in_join = false;
        self.segs.push(Seg::default());
        self.seg_stack.push(0);
        self.open_chain(c);
        self.inject_buf();
        self.stages_general(c);
    }

    fn stages_general(&mut self, c: &mut Chain) {
        let stages = std::mem::take(&mut c.stages);
        for s in stages {
            self.stage_at(s);
        }
    }

    /// Quelle einer (Teil-)Kette als neue Schleife im laufenden Abschnitt
    fn open_chain(&mut self, c: &mut Chain) {
        let mut l = Loop::default();
        if !c.range.is_empty() {
            self.range_setup(c);
            l.range = true;
            l.rlo = self.rlo.clone();
            l.rhi = self.rhi.clone();
            l.rst = self.rst.clone();
            l.rtop = self.rtop.clone();
            l.range_pre = std::mem::take(&mut self.range_pre);
            l.elem = self.fresh();
            l.key_at = c.range_at;
            self.cur_owned = true;
        } else {
            l.src = c.src.take();
            l.from = c.from.take();
            l.elem = self.fresh();
            l.key_at = c.seq_at;
            self.cur_owned = false;
        }
        self.open_loop(l);
    }

    fn open_loop(&mut self, mut l: Loop) {
        let si = *self.seg_stack.last().unwrap();
        let id = self.loops.len();
        l.seg = si;
        l.first = self.segs[si].roots == 0;
        self.segs[si].roots += 1;
        l.at = self.at;
        if self.ordered && self.buf_in.is_none() {
            let mut out = std::mem::take(&mut self.arg_pre);
            if l.range || l.from.is_some() || l.src.as_ref().is_some_and(|s| !fixed(s)) {
                self.place(&mut l, &mut out);
            }
            self.arg_pre = out;
            l.placed = true;
        }
        l.body_slot = self.new_slot();
        self.cur = l.elem.clone();
        self.elem = l.elem.clone();
        self.parts = Vec::new();
        let m = self.marker('L', id);
        match self.segs[si].root_slot {
            None => self.root.push(m),
            Some(rs) => self.slots[rs].push(m),
        }
        self.segs[si].loops.push(id);
        let bs = l.body_slot;
        self.loops.push(l);
        self.switch_body(Some(bs));
        self.ctx_loop = id as i64;
        self.in_join = false;
    }

    /// flatMap(f): f wird eingesetzt; sein Rumpf (Quelle oder Kette) wird eine innere Schleife mit
    /// eigenem Zustand je äußerem Element (R-13.110, R-13.114)
    fn flat_map_stage(&mut self, args: Vec<Expr>, at: Span) {
        let fun = args.into_iter().next().unwrap();
        let mut wrap = Vec::new();
        let ps = self.part_names();
        let inner = if !self.arity_ok(&fun, ps.len(), ps.len() > 1, "flatMap", at) {
            // R-13.116: die innere Schleife läuft über einen fehlerhaften Wert (keine Folgemeldung)
            let e = self.fresh();
            let d = self.late(&e);
            wrap.push(d);
            self.name(&e)
        } else if inlineable(&fun, ps.len(), false) {
            let ExprKind::Lambda { params, body: LambdaBody::Expr(x), .. } = fun.kind else { unreachable!() };
            let mut x = *x;
            let mut hidden: Vec<(String, String)> = Vec::new();
            for (mut p, part) in params.into_iter().zip(ps.iter()) {
                // Der Parameter gilt nur im Rumpf des Lambdas, nicht in den Stufen danach, die im
                // Rumpf der inneren Schleife stehen: dort heißt er name$N (Meldungen zeigen name).
                // Zwei gleiche Namen bleiben gleich, damit die Prüfung den zweiten meldet (R-8.17).
                self.counter += 1;
                let from = p.name.name.clone();
                let hid = match hidden.iter().find(|h| h.0 == from) {
                    Some(h) => h.1.clone(),
                    None => format!("{from}${}", self.counter),
                };
                hidden.push((from.clone(), hid.clone()));
                visit_expr(&mut HideParam { from: &from, to: &hid }, &mut x);
                p.name.name = hid;
                let r = self.ref_to(p, part);
                wrap.push(r);
            }
            x
        } else {
            // R-13.114: nur ein gewöhnliches Lambda mit einem Ausdruck als Rumpf; die Prüfung meldet
            // es an der Hilfsvariable $seqf_Zeile_Spalte, die Kette wird dennoch umgeschrieben
            let r = at.real();
            let d = self.late(&format!("$seqf_{}_{}", r.line, r.col));
            wrap.push(d);
            let args = ps.iter().map(|n| self.name(n)).collect();
            self.call_fn(fun, args)
        };
        let ps = self.new_slot();
        let rs = self.new_slot();
        let m = self.marker('S', ps);
        wrap.push(m);
        let m = self.marker('S', rs);
        wrap.push(m);
        let s = self.region(wrap, 1);
        self.body.push(s);
        self.segs.push(Seg { pre_slot: Some(ps), root_slot: Some(rs), ..Seg::default() });
        self.seg_stack.push(self.segs.len() - 1);
        // je Element: Quelle und Argumente der inneren Kette in ihrer eigenen Reihenfolge
        let ordered = self.visible(&inner);
        let outer = (std::mem::replace(&mut self.ordered, ordered), std::mem::take(&mut self.arg_pre), std::mem::take(&mut self.pre));
        self.open_sub(inner, at);
        let mut slot = std::mem::take(&mut self.arg_pre);
        slot.append(&mut self.pre);
        self.slots[ps] = slot;
        (self.ordered, self.arg_pre, self.pre) = outer;
        self.pop_seg();
    }

    /// concat(q): eine weitere Schleife nach den bisherigen; die Stufen danach stehen in einem
    /// gemeinsamen Rumpf, den beide Teile einsetzen. Das Element heißt in beiden Teilen gleich
    /// ($seqcN_Zeile_Spalte); die Prüfung verlangt denselben Typ (R-13.114).
    fn concat_stage(&mut self, args: Vec<Expr>, at: Span) {
        let q = args.into_iter().next().unwrap();
        self.non_null_parts();
        let a = self.elem_parts();
        let si = *self.seg_stack.last().unwrap();
        if self.segs[si].roots < 2 {
            self.segs[si].roots = 2;
        }
        let ts = self.new_slot();
        let m = self.marker('T', ts);
        self.body.push(m);
        let (pre_slot, root_slot) = (self.segs[si].pre_slot, self.segs[si].root_slot);
        self.segs.push(Seg { pre_slot, root_slot, roots: 2, ..Seg::default() });
        self.seg_stack.push(self.segs.len() - 1);
        self.open_sub(q, at);
        self.non_null_parts();
        let m = self.marker('T', ts);
        self.body.push(m);
        self.pop_seg();
        let b = self.elem_parts();
        self.counter += 1;
        let r = at.real();
        let mut ps = Vec::new();
        if a.len() != b.len() {
            // R-13.114: verschieden viele Teile; das Element gilt als fehlerhaft
            self.marker_p('o', "concat", a.len(), b.len(), at);
            for _ in 0..a.len() {
                let e = self.fresh();
                let d = self.late(&e);
                self.pre.push(d);
                ps.push((e, true));
            }
        } else {
            let single = a.len() == 1;
            for (i, ((an, ao), (bn, bo))) in a.into_iter().zip(b).enumerate() {
                let c = if single {
                    format!("$seqc{}_{}_{}", self.counter, r.line, r.col)
                } else {
                    format!("$seqc{}p{}_{}_{}", self.counter, i, r.line, r.col)
                };
                self.rename_all(&an, &c);
                self.rename_all(&bn, &c);
                ps.push((c, ao && bo));
            }
        }
        self.set_parts(ps);
        self.switch_body(Some(ts));
        self.in_join = true;
    }

    /// Quelle eines inneren Teils: eine Kette (mit Stufen) oder ein Ausdruck, den for durchläuft
    fn open_sub(&mut self, mut e: Expr, at: Span) {
        unparen_into(&self.fb, &mut e);
        if is_source(&self.fb, &e) {
            let mut c = Chain::default();
            self.collect_into(e, &mut c);
            self.open_chain(&mut c);
            self.stages_general(&mut c);
            return;
        }
        let l = Loop { src: Some(e), elem: self.fresh(), key_at: Some(at), ..Loop::default() };
        self.cur_owned = false;
        self.open_loop(l);
    }

    /// Ende eines inneren Teils: seine Schleifen liefern nun auch die Elemente des umgebenden
    fn pop_seg(&mut self) {
        let si = self.seg_stack.pop().unwrap();
        let pi = *self.seg_stack.last().unwrap();
        let ls = self.segs[si].loops.clone();
        self.segs[pi].loops.extend(ls);
    }

    fn new_slot(&mut self) -> usize {
        self.slots.push(Vec::new());
        self.slot_uses.push(0);
        self.slots.len() - 1
    }

    /// Platzhalter in einer Vorlage: L Schleife, T gemeinsamer Rumpf, S Einschub
    fn marker(&mut self, kind: char, id: usize) -> Stmt {
        let n = self.name(&format!("$slot{kind}{id}"));
        self.stmt(StmtKind::Expr(ExprStmt::Void(n)))
    }

    /// body wird die Vorlage s (None: keine); die bisherige wird abgelegt
    fn switch_body(&mut self, s: Option<usize>) {
        if let Some(c) = self.cur_slot {
            self.slots[c] = std::mem::take(&mut self.body);
        }
        self.cur_slot = s;
        self.body = Vec::new();
    }

    fn rename_all(&mut self, from: &str, to: &str) {
        let mut r = Rename { from, to };
        visit_stmts(&mut r, &mut self.pre);
        visit_stmts(&mut r, &mut self.body);
        for s in &mut self.slots {
            visit_stmts(&mut r, s);
        }
        for l in &mut self.loops {
            if l.elem == from {
                l.elem = to.to_string();
            }
        }
    }

    /// break, das die Kette beendet (bei takeWhile ihren Teil): mit mehr als einer Schleife oder
    /// im gemeinsamen Rumpf über einen Merker, den das Ende jeder dieser Schleifen prüft
    fn exit_stmt(&mut self) -> Stmt {
        if self.zip_mode {
            // M45: rechts von zip endet nur die rechte Seite (die Kette danach über zend)
            return self.zip_end();
        }
        if !self.general {
            return self.stmt(StmtKind::Break);
        }
        let si = *self.seg_stack.last().unwrap();
        if !self.in_join && self.segs[si].loops.len() == 1 && self.segs[si].loops[0] as i64 == self.ctx_loop {
            return self.stmt(StmtKind::Break);
        }
        let f = self.flag_for(false);
        let a = self.set_true(&f);
        let br = self.stmt(StmtKind::Break);
        let b = self.block(vec![a, br]);
        self.stmt(StmtKind::Block(b))
    }

    /// Merker für die Schleifen des laufenden Abschnitts (deferred: take, am Ende des Durchlaufs)
    fn flag_for(&mut self, deferred: bool) -> String {
        let si = *self.seg_stack.last().unwrap();
        let home = if deferred && !self.in_join { self.ctx_loop } else { -1 };
        for f in &self.flags {
            if f.deferred == deferred && f.home == home && f.loops == self.segs[si].loops {
                return f.name.clone();
            }
        }
        let n = self.fresh();
        let loops = self.segs[si].loops.clone();
        let level = self.segs[si].pre_slot;
        self.flags.push(Flag { name: n.clone(), deferred, home, loops, level });
        let f = self.lit(Literal::Bool(false));
        let d = self.local_prim(Primitive::Bool, &n, f);
        self.pre.push(d);
        n
    }

    /// Merker von take, die vor einem continue in der innersten Schleife zu prüfen sind
    fn deferred_here(&self) -> Vec<String> {
        if self.in_join {
            return Vec::new();
        }
        self.flags.iter().filter(|f| f.deferred && f.home == self.ctx_loop).map(|f| f.name.clone()).collect()
    }

    fn or_of(&mut self, ns: &[String]) -> Expr {
        let mut e = self.name(&ns[0]);
        for n in &ns[1..] {
            let x = self.name(n);
            e = self.bin(BinaryOp::Or, e, x);
        }
        e
    }

    /// Rumpf von for über eine Kette mit mehreren Schleifen: break verlässt die ganze Kette über
    /// einen Merker; continue darf die Prüfung eines take am Ende des Durchlaufs nicht überspringen
    fn for_body_general(&mut self, s: Stmt) {
        let wrap = !self.deferred_here().is_empty() && has_loop_continue(&s);
        let brk = has_loop_break(&s);
        let mut inner = self.block(vec![s]);
        if brk {
            let f = self.break_var();
            let si = *self.seg_stack.last().unwrap();
            let loops = self.segs[si].loops.clone();
            self.flags.push(Flag { name: f.clone(), deferred: false, home: -1, loops, level: None });
            let at = self.at;
            for x in &mut inner.stmts {
                self.mark_breaks(x, &f);
            }
            self.at = at;
        }
        let inner = self.stmt(StmtKind::Block(inner));
        if wrap {
            let f = self.lit(Literal::Bool(false));
            let once = self.stmt(StmtKind::DoWhile { body: Box::new(inner), cond: f });
            self.body.push(once);
        } else {
            self.body.push(inner);
        }
    }

    /// Merker für break im Rumpf von for über eine Kette, vor ihren Schleifen deklariert. Die
    /// Prüfung erkennt ihn am Namen: Nach `$seqxN = true; break;` geht es hinter der Kette weiter.
    fn break_var(&mut self) -> String {
        self.counter += 1;
        let n = format!("$seqx{}", self.counter);
        let f = self.lit(Literal::Bool(false));
        let d = self.local_prim(Primitive::Bool, &n, f);
        self.pre.push(d);
        n
    }

    /// Stellt die Grenzen oder die gebundene Quelle der Schleife l an out an
    fn place(&mut self, l: &mut Loop, out: &mut Vec<Stmt>) {
        if l.range {
            out.append(&mut l.range_pre);
            return;
        }
        let src = l.src.take().unwrap_or_else(dummy);
        self.counter += 1;
        let n = format!("{}{}", if l.from.is_some() { "$seqk" } else { "$seqs" }, self.counter);
        let at = l.key_at.unwrap_or(l.at);
        let name = self.key_ident(&n, at);
        self.bind(name, src, at, out);
        l.src = Some(self.name(&n));
        self.info.bound = true;
        if let Some(k) = l.from.take() {
            // M47: der Cursor ab dem Schlüssel (seqFrom)
            l.start = self.seek_start(&n, k, out);
            l.cursor = self.fresh();
        }
        if self.segs[l.seg].pre_slot.is_none() {
            self.need_scope = true;
        }
    }

    /// Setzt die Schleifen zusammen: Grenzen und gebundene Quellen, die noch nicht unter den
    /// Argumenten stehen, dahinter, je Abschnitt in der Reihenfolge der Schleifen; liefert die
    /// Schleifen
    fn finish_general(&mut self) -> Stmt {
        self.switch_body(None);
        for i in 0..self.loops.len() {
            let mut add = Vec::new();
            if self.loops[i].range || self.bind_loop(i) {
                let mut l = std::mem::take(&mut self.loops[i]);
                self.place(&mut l, &mut add);
                self.loops[i] = l;
            }
            match self.segs[self.loops[i].seg].pre_slot {
                None => self.pre.append(&mut add),
                Some(ps) => self.slots[ps].append(&mut add),
            }
        }
        // M45: der Zustand der rechten Seiten von zip folgt auf den übrigen seines Abschnitts
        for si in 0..self.segs.len() {
            let mut zp = std::mem::take(&mut self.segs[si].zip_pre);
            match self.segs[si].pre_slot {
                None => self.pre.append(&mut zp),
                Some(ps) => self.slots[ps].append(&mut zp),
            }
        }
        self.begin_zips();
        let root = std::mem::take(&mut self.root);
        let stmts = self.fill(root);
        let b = self.block(stmts);
        self.stmt(StmtKind::Block(b))
    }

    /// Eine Quelle wird vor den Schleifen gebunden und bleibt bis zum Ende der Kette geliehen
    /// (R-13.110), wenn ihr Abschnitt mehrere Schleifen hat (concat) oder eine sammelnde Stufe
    /// folgt; eine mit Wirkung auch, wenn ein Merker die Schleife vorher ausschließen kann (take(0))
    fn bind_loop(&self, i: usize) -> bool {
        if self.loops[i].placed {
            return false;
        }
        // M47: seqFrom wird immer gebunden (der Cursor beginnt bei seek)
        if self.loops[i].from.is_some() {
            return true;
        }
        let Some(s) = &self.loops[i].src else { return false };
        if fixed(s) {
            return false;
        }
        let seg = &self.segs[self.loops[i].seg];
        seg.roots >= 2 || (self.keep_src && seg.pre_slot.is_none()) || (!pure(s) && !self.flags_of(i, true).is_empty())
    }

    /// Bindet eine Quelle bis zum Ende der Kette: `ref var` für einen Namen, eine Auswahl und einen
    /// Ort, den die Prüfung zurückmeldet (b, M41), `var` für einen Zwischenwert. Liegt der Ort unter
    /// einem Zwischenwert oder einer Auswahl (Rückmeldung t), steht die Bindung der Wurzel davor
    /// (`rooted`). `true`, wenn etwas davon geliehen sein kann.
    fn bind(&mut self, name: Ident, src: Expr, at: Span, out: &mut Vec<Stmt>) -> bool {
        let below = self.fb.contains(&key('t', at));
        let src = if below { self.rooted(src, out) } else { src };
        let by = by_ref(&src) || self.fb.contains(&key('b', at));
        let d = self.bound(name, src, by);
        out.push(d);
        by || below
    }

    fn bound(&mut self, name: Ident, src: Expr, by: bool) -> Stmt {
        if by {
            return self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name, init: src });
        }
        self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Var, name, init: Some(src), late: false }))
    }

    /// Der Pfad e unter einer gebundenen Wurzel: aus `f().v[0]` wird `r.v[0]` nach `var r = f();`, aus
    /// dem Aufruf `f().view()` mit dem Ergebnis `ref T` wird `r.view()`
    fn rooted(&mut self, mut e: Expr, out: &mut Vec<Stmt>) -> Expr {
        let below = match &mut e.kind {
            ExprKind::Paren(x) | ExprKind::As { expr: x, .. } => x,
            ExprKind::Member { object, .. } | ExprKind::Index { object, .. } | ExprKind::Slice { object, .. } => object,
            ExprKind::Call { callee, .. } => match &mut callee.kind {
                ExprKind::Member { object, .. } => object,
                _ => return e,
            },
            _ => return e,
        };
        let x = std::mem::replace(&mut **below, dummy());
        **below = if is_step(&x) { self.rooted(x, out) } else { self.root(x, out) };
        e
    }

    /// Bindet die Wurzel e eines Pfads wie eine Quelle (`bind`, Rückmeldungen B und T)
    fn root(&mut self, e: Expr, out: &mut Vec<Stmt>) -> Expr {
        let at = root_at(&e);
        let e = if self.fb.contains(&key('T', at)) { self.rooted(e, out) } else { e };
        self.counter += 1;
        let n = format!("$seqr{}", self.counter);
        let name = self.key_ident(&n, at);
        let by = by_ref(&e) || !is_range(&e) && self.fb.contains(&key('B', at));
        let d = self.bound(name, e, by);
        out.push(d);
        self.name(&n)
    }

    /// Merker, die das Ende der Schleife i prüft; guard: die vor ihr geprüft werden (take, und
    /// für eine Schleife nach concat alle)
    fn flags_of(&self, i: usize, guard: bool) -> Vec<String> {
        self.flags
            .iter()
            .filter(|f| f.loops.contains(&i) && (!guard || f.deferred || !self.loops[i].first))
            .map(|f| f.name.clone())
            .collect()
    }

    /// Kopie der Vorlage mit eingesetzten Platzhaltern
    fn fill(&mut self, t: Vec<Stmt>) -> Vec<Stmt> {
        let mut out = Vec::new();
        for s in t {
            if let Some((k, id)) = marker_of(&s) {
                match k {
                    'S' => {
                        let part = self.fill_slot(id);
                        out.extend(part);
                    }
                    'T' => {
                        let j = self.join_node(id);
                        out.push(j);
                    }
                    _ => {
                        let l = self.loop_node(id);
                        out.push(l);
                    }
                }
                continue;
            }
            match s.kind {
                StmtKind::Block(b) => {
                    let stmts = self.fill(b.stmts);
                    out.push(Stmt { kind: StmtKind::Block(Block { stmts, span: b.span, end: b.end }), span: s.span, role: s.role });
                }
                kind => out.push(Stmt { kind, span: s.span, role: s.role }),
            }
        }
        out
    }

    /// Inhalt der Vorlage id; ab der zweiten Verwendung (gemeinsamer Rumpf nach concat) mit
    /// eigenen Nummern und Stellen
    fn fill_slot(&mut self, id: usize) -> Vec<Stmt> {
        let mut t = self.slots[id].clone();
        self.slot_uses[id] += 1;
        if self.slot_uses[id] > 1 {
            let mut r = Renum { d: self };
            visit_stmts(&mut r, &mut t);
        }
        self.fill(t)
    }

    /// gemeinsamer Rumpf nach concat; mit break oder continue in do … while (false), damit beide
    /// an seinem Ende landen, wo die Schleife ihre Merker prüft. Ohne Merker steht der Rumpf am
    /// Ende der Schleife und braucht das nicht (ein break verlässt dann nie mehrere Schleifen).
    fn join_node(&mut self, id: usize) -> Stmt {
        let part = self.fill_slot(id);
        let b = self.block(part);
        let bs = self.stmt(StmtKind::Block(b));
        if !self.flags.is_empty() && (has_loop_continue(&bs) || has_loop_break(&bs)) {
            let f = self.lit(Literal::Bool(false));
            return self.stmt(StmtKind::DoWhile { body: Box::new(bs), cond: f });
        }
        bs
    }

    fn loop_node(&mut self, id: usize) -> Stmt {
        let bslot = self.loops[id].body_slot;
        let mut b = self.fill_slot(bslot);
        let ends = self.flags_of(id, false);
        if !ends.is_empty() && !b.last().is_some_and(always_jumps) {
            let c = self.or_of(&ends);
            let br = self.stmt(StmtKind::Break);
            let bl = self.block1(br);
            let s = self.ifs(c, bl, None);
            b.push(s);
        }
        let again = self.slot_uses[bslot] > 1;
        let lp = self.raw_loop(id, b, again);
        let gs = self.flags_of(id, true);
        if !gs.is_empty() {
            let c = self.or_of(&gs);
            let n = self.not(c);
            let bl = self.block1(lp);
            return self.ifs(n, bl, None);
        }
        lp
    }

    fn raw_loop(&mut self, id: usize, stmts: Vec<Stmt>, again: bool) -> Stmt {
        // im Lambda von flatMap: Der Rumpf der Schleife gehört nicht mehr zum Lambda
        let body = if self.segs[self.loops[id].seg].pre_slot.is_some() {
            self.region(stmts, 2)
        } else {
            let b = self.block(stmts);
            self.stmt(StmtKind::Block(b))
        };
        let body = Box::new(body);
        let elem = self.loops[id].elem.clone();
        let iname = match self.loops[id].key_at {
            Some(at) => self.key_ident(&elem, at),
            None => self.syn_ident(&elem),
        };
        if self.loops[id].range {
            let (rlo, rhi, rst, rtop) = {
                let l = &self.loops[id];
                (l.rlo.clone(), l.rhi.clone(), l.rst.clone(), l.rtop.clone())
            };
            let lo = self.name(&rlo);
            let init = LocalVarDecl { is_const: false, ty: VarType::Type(self.prim_type(Primitive::I64)), name: iname, init: Some(lo), late: false };
            let (st, z) = (self.name(&rst), self.lit(Literal::Int("0".into())));
            let pos = self.bin(BinaryOp::Gt, st, z);
            let (en, hn) = (self.name(&elem), self.name(&rhi));
            let below = self.bin(BinaryOp::Lt, en, hn);
            let cond = self.bin(BinaryOp::And, pos, below);
            let (en, en2, st) = (self.name(&elem), self.name(&elem), self.name(&rst));
            let add = self.bin(BinaryOp::Add, en2, st);
            let (en3, tn) = (self.name(&elem), self.name(&rtop));
            let over = self.bin(BinaryOp::Gt, en3, tn);
            let hn = self.name(&rhi);
            let next = self.expr(ExprKind::Conditional { cond: Box::new(over), then: Box::new(hn), otherwise: Box::new(add) });
            let up = ExprStmt::Assign { target: en, op: AssignOp::Assign, value: next };
            return self.stmt(StmtKind::For { init: Some(ForInit::Var(init)), cond: Some(cond), update: vec![up], body });
        }
        if !self.loops[id].start.is_empty() {
            // M47: for (var c = start; !z.done(c); c = z.next(c)) { ref var e = z.at(c); … }
            let z = match &self.loops[id].src {
                Some(Expr { kind: ExprKind::Name(n), .. }) => n.name.clone(),
                _ => String::new(),
            };
            let (c, st) = (self.loops[id].cursor.clone(), self.loops[id].start.clone());
            let init = self.name(&st);
            return self.cursor_loop(&z, &c, init, iname, body);
        }
        let mut src = self.loops[id].src.clone().unwrap_or_else(dummy);
        if again {
            let mut r = Renum { d: self };
            visit_expr(&mut r, &mut src);
        }
        self.stmt(StmtKind::ForEach { ty: VarType::Var, mutable: false, name: iname, borrow_mut: false, iter: src, body })
    }

    /// M47: `for (var c = init; !z.done(c); c = z.next(c)) { ref var e = z.at(c); body }`
    fn cursor_loop(&mut self, z: &str, c: &str, init: Expr, elem: Ident, body: Box<Stmt>) -> Stmt {
        let (zn, cn) = (self.name(z), self.name(c));
        let at = self.method_call(zn, "at", vec![cn]);
        let mut stmts = vec![self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name: elem, init: at })];
        stmts.push(*body);
        let b = self.block(stmts);
        let body = Box::new(self.stmt(StmtKind::Block(b)));
        let cname = self.syn_ident(c);
        let ini = LocalVarDecl { is_const: false, ty: VarType::Var, name: cname, init: Some(init), late: false };
        let (zn, cn) = (self.name(z), self.name(c));
        let done = self.method_call(zn, "done", vec![cn]);
        let cond = self.not(done);
        let (zn, cn, t) = (self.name(z), self.name(c), self.name(c));
        let next = self.method_call(zn, "next", vec![cn]);
        let up = ExprStmt::Assign { target: t, op: AssignOp::Assign, value: next };
        self.stmt(StmtKind::For { init: Some(ForInit::Var(ini)), cond: Some(cond), update: vec![up], body })
    }

    /// Aufruf cres.collections.Klasse::m(args)
    fn static_call(&mut self, cls: &str, m: &str, args: Vec<Expr>) -> Expr {
        let parts = ["cres", "collections", cls].iter().map(|p| self.syn_ident(p)).collect();
        let member = self.syn_ident(m);
        let span = self.span();
        let sr = StaticRef { owner: StaticOwner::Named(TypeName { name: QualifiedName { parts }, args: Vec::new() }), member, span };
        let callee = self.expr(ExprKind::Static(sr));
        let args = args.into_iter().map(|e| Arg { borrow_mut: false, expr: e }).collect();
        self.expr(ExprKind::Call { callee: Box::new(callee), args, fmt: None })
    }

    /// Dieselbe Stelle mit neuer laufender Nummer (Kopie eines gemeinsamen Rumpfs)
    fn resynth(&mut self, s: Span) -> Span {
        Span { line: s.line, col: s.real().col + self.synth_bits() }
    }

    /// Die nächste laufende Nummer in den oberen Bits einer Spalte, nie 0
    fn synth_bits(&mut self) -> u64 {
        self.synth += 1;
        SPAN_SYNTH * u64::from(self.synth)
    }

    // -------------------------------------------------------------- Lambdas der Stufen

    /// `ref T p = teil;` für den Parameter p eines eingesetzten Lambdas
    fn ref_to(&mut self, p: Param, part: &str) -> Stmt {
        // ein Typ, der nicht zum Element passt, wird am Parameter gemeldet
        let stage = std::mem::replace(&mut self.at, p.name.span.real());
        let cur = self.name(part);
        let kind = if is_prim(&VarType::Type(p.ty.clone())) {
            // ein Grundwert wird als const kopiert statt geliehen (spart den Borrow je Element)
            StmtKind::LocalVar(LocalVarDecl { is_const: true, ty: VarType::Type(p.ty), name: p.name, init: Some(cur), late: false })
        } else {
            StmtKind::Ref { ty: VarType::Type(p.ty), mutable: false, name: p.name, init: cur }
        };
        let s = Stmt { role: Role::Param, ..self.stmt(kind) };
        self.at = stage;
        s
    }

    /// Eingesetztes Lambda: seine Parameter, gebunden an die Teile, und sein Rumpf
    fn bind_params(&mut self, fun: Expr, ps: &[String]) -> (Vec<Stmt>, Expr) {
        let ExprKind::Lambda { params, body: LambdaBody::Expr(x), .. } = fun.kind else { unreachable!() };
        let mut out = Vec::new();
        for (p, n) in params.into_iter().zip(ps.iter()) {
            let r = self.ref_to(p, n);
            out.push(r);
        }
        (out, *x)
    }

    /// Prüfung fun(teile) in eine neue bool-Variable; liefert ihren Namen
    fn test(&mut self, fun: Expr, target: &mut Vec<Stmt>, op: &str, at: Span) -> String {
        let b = self.fresh();
        let f = self.lit(Literal::Bool(false));
        let d = self.local_prim(Primitive::Bool, &b, f);
        target.push(d);
        let ps = self.part_names();
        if !self.arity_ok(&fun, ps.len(), ps.len() > 1, op, at) {
            return b;
        }
        if inlineable(&fun, ps.len(), false) {
            let (mut stmts, x) = self.bind_params(fun, &ps);
            let bn = self.name(&b);
            let a = self.assign(bn, x);
            stmts.push(a);
            let s = self.region(stmts, 1);
            target.push(s);
        } else {
            let args = ps.iter().map(|n| self.name(n)).collect();
            let fc = self.call_fn(fun, args);
            let bn = self.name(&b);
            let a = self.assign(bn, fc);
            target.push(a);
        }
        b
    }

    /// Ein Teil aus mapNotNull ($seqnN) kommt in eine Variable ohne `?` (Typ aus der verengten
    /// Zuweisung), wo seine Verengung nicht mehr gilt oder der Typ selbst zählt (R-13.114)
    fn non_null_parts(&mut self) {
        let mut ps = self.elem_parts();
        for p in &mut ps {
            if p.0.starts_with("$seqn") {
                let w = self.fresh();
                let d = self.late(&w);
                self.body.push(d);
                let (wn, vn) = (self.name(&w), self.name(&p.0));
                let a = self.assign(wn, vn);
                self.body.push(a);
                p.0 = w;
            }
        }
        self.set_parts(ps);
    }

    /// Hilfsvariable $seqo_Zeile_Spalte_N_op, an der die Prüfung erkennt, ob die Elemente zur
    /// Stufe oder Endoperation op passen (R-13.111, R-13.112); gemeldet an der Stelle von op
    fn op_var(&mut self, op: &str, at: Span) -> String {
        self.counter += 1;
        let r = at.real();
        format!("$seqo_{}_{}_{}_{op}", r.line, r.col, self.counter)
    }

    /// Wert fun(teile) in eine neue Hilfsvariable; liefert ihren Namen
    fn value(&mut self, fun: Expr, target: &mut Vec<Stmt>, op: &str, at: Span) -> String {
        let mut v = self.fresh();
        if op == "mapNotNull" {
            // $seqn: nullbar, auch wenn das Lambda nie null liefert (R-13.111)
            v = format!("$seqn{}", self.counter);
        }
        let d = self.late(&v);
        target.push(d);
        let ps = self.part_names();
        if !self.arity_ok(&fun, ps.len(), ps.len() > 1, op, at) {
            return v;
        }
        if inlineable(&fun, ps.len(), false) {
            let (mut stmts, x) = self.bind_params(fun, &ps);
            let vn = self.name(&v);
            let a = self.assign(vn, x);
            stmts.push(a);
            let s = self.region(stmts, 1);
            target.push(s);
        } else {
            let args = ps.iter().map(|n| self.name(n)).collect();
            let fc = self.call_fn(fun, args);
            let vn = self.name(&v);
            let a = self.assign(vn, fc);
            target.push(a);
        }
        v
    }

    /// fun(teile) als Anweisung (forEach)
    fn effect(&mut self, fun: Expr, at: Span) {
        let ps = self.part_names();
        if !self.arity_ok(&fun, ps.len(), ps.len() > 1, "forEach", at) {
            return;
        }
        let fits = match &fun.kind {
            ExprKind::Lambda { own: false, params, body } => {
                params_fit(params, ps.len(), false)
                    && match body {
                        LambdaBody::Block(b) => !has_jump_block(b),
                        LambdaBody::Expr(_) => true,
                    }
            }
            _ => false,
        };
        if fits {
            let ExprKind::Lambda { params, body, .. } = fun.kind else { unreachable!() };
            let mut stmts = Vec::new();
            for (p, n) in params.into_iter().zip(ps.iter()) {
                let r = self.ref_to(p, n);
                stmts.push(r);
            }
            let inner = match body {
                LambdaBody::Block(b) => self.stmt(StmtKind::Block(b)),
                LambdaBody::Expr(x) => self.stmt(StmtKind::Expr(ExprStmt::Void(*x))),
            };
            stmts.push(inner);
            let s = self.region(stmts, 1);
            self.body.push(s);
            return;
        }
        let args = ps.iter().map(|n| self.name(n)).collect();
        let fc = self.call_fn(fun, args);
        let s = self.stmt(StmtKind::Expr(ExprStmt::Void(fc)));
        self.body.push(s);
    }

    // -------------------------------------------------------------- M45: Teile

    /// Teile des Elements (Name, eigener Wert)
    fn elem_parts(&self) -> Vec<(String, bool)> {
        if self.parts.is_empty() {
            return vec![(self.cur.clone(), self.cur_owned)];
        }
        self.parts.clone()
    }

    fn part_names(&self) -> Vec<String> {
        self.elem_parts().into_iter().map(|p| p.0).collect()
    }

    fn set_parts(&mut self, ps: Vec<(String, bool)>) {
        self.cur = ps[0].0.clone();
        self.cur_owned = ps[0].1;
        self.parts = if ps.len() == 1 { Vec::new() } else { ps };
    }

    /// Das Element als Ausdruck: sein Teil oder ein Tupel der Teile (R-13.112)
    fn cur_expr(&mut self) -> Expr {
        let ps = self.part_names();
        if ps.len() == 1 {
            return self.name(&ps[0]);
        }
        let xs = ps.iter().map(|n| self.name(n)).collect();
        self.expr(ExprKind::Tuple(xs))
    }

    /// R-13.116: Hilfsform `$seqp_Zeile_Spalte_Art_Operation_Soll_Ist`, die die Prüfung meldet
    /// (Art l: Parameter eines Lambdas, o: Teile für eine Operation, f: Namen in for)
    fn marker_p(&mut self, kind: char, op: &str, want: usize, got: usize, at: Span) {
        let r = at.real();
        let d = self.late(&format!("$seqp_{}_{}_{kind}_{op}_{want}_{got}", r.line, r.col));
        self.pre.push(d);
    }

    /// Ein Lambda an einem mehrteiligen Element hat einen Parameter je Teil (fold einen mehr);
    /// false: gemeldet, die Stufe wird ausgelassen
    fn arity_ok(&mut self, fun: &Expr, want: usize, multi: bool, op: &str, at: Span) -> bool {
        if let ExprKind::Lambda { params, .. } = &fun.kind {
            if multi && params.len() != want {
                let got = params.len();
                self.marker_p('l', op, want, got, at);
                return false;
            }
        }
        true
    }

    /// Verlangt n Teile; sonst gemeldet, mit einem fehlerhaften Ergebnis (ohne Folgemeldungen)
    fn need_parts(&mut self, n: usize, op: &str, at: Span) -> Option<String> {
        let have = self.elem_parts().len();
        if have == n {
            return None;
        }
        self.marker_p('o', op, n, have, at);
        let r = self.fresh();
        let d = self.late(&r);
        self.pre.push(d);
        Some(r)
    }

    /// Bindet einen Teil an einen Namen von for: ein eigener Wert für den Durchlauf, ein
    /// Grundwert als const-Kopie, sonst ein Borrow
    /// Ist die letzte Anweisung `var part = z[a..e];`, wird sie zu `T name = z[a..e];`
    fn retarget_slice(&mut self, part: &str, ty: &VarType, name: &Ident) -> bool {
        if let Some(Stmt { kind: StmtKind::LocalVar(d), role, .. }) = self.body.last_mut() {
            if d.name.name == part && matches!(d.init.as_ref().map(|e| &e.kind), Some(ExprKind::Slice { .. })) {
                d.name = name.clone();
                d.ty = ty.clone();
                *role = Role::Loop;
                return true;
            }
        }
        false
    }

    fn bind_part(&mut self, ty: VarType, name: Ident, part: &str, owned: bool) -> Stmt {
        let cur = self.name(part);
        let kind = if owned {
            StmtKind::LocalVar(LocalVarDecl { is_const: false, ty, name, init: Some(cur), late: false })
        } else if is_prim(&ty) {
            // ein Grundwert wird als const kopiert statt geliehen (spart den Borrow je Element)
            StmtKind::LocalVar(LocalVarDecl { is_const: true, ty, name, init: Some(cur), late: false })
        } else {
            StmtKind::Ref { ty, mutable: false, name, init: cur }
        };
        Stmt { role: Role::Loop, ..self.stmt(kind) }
    }

    // -------------------------------------------------------------- M46: sammelnde Stufen

    /// Art der gebundenen Quelle nach der Rückmeldung der Prüfung (M41, M45), ohne sie ein Vektor
    fn src_kind(&mut self, at: Span) -> char {
        self.info.zip = true;
        ['g', 'c', 'p'].into_iter().find(|k| self.fb.contains(&key(*k, at))).unwrap_or('v')
    }

    /// Teilt die Kette an jeder sammelnden Stufe (R-13.118): jeder Abschnitt davor wird eine
    /// eigene Schleife, die die Teile der Elemente in Puffern ablegt; dazwischen wird sortiert.
    /// Liefert die Anweisungen der Abschnitte und den letzten Abschnitt mit der Endoperation; er
    /// liest aus den Puffern (buf_in, inject_buf).
    fn sections(&mut self, c: Chain) -> (Vec<Stmt>, Chain) {
        let Chain { src, from, seq_at, range_at, range, stages, term, term_at, targs } = c;
        let mut cur = Chain { src, from, seq_at, range_at, range, ..Chain::default() };
        let mut out = Vec::new();
        let mut buf: Option<BufSrc> = None;
        let mut rest = Vec::new();
        // letzte Stelle von zip über einer Klasse mit Iterable: ein take(0) in einem Abschnitt davor
        // beendet die Kette auch für ihre Quelle
        let last_zip = stages.iter().rposition(|s| s.name == "zip" && self.fb.contains(&key('c', s.at)));
        self.cut = String::new();
        let mut it = stages.into_iter().enumerate().peekable();
        while let Some((i, s)) = it.next() {
            if !is_collecting(&s.name) {
                rest.push(s);
                continue;
            }
            // M49 (R-13.127): thenBy direkt hinter sortedBy gehört zu dessen Stufe
            let mut thens = Vec::new();
            if s.name == "sortedBy" || s.name == "sortedByDescending" {
                while it.peek().is_some_and(|(_, x)| is_then(&x.name)) {
                    thens.push(it.next().unwrap().1);
                }
            }
            cur.stages = std::mem::take(&mut rest);
            let (mut stmts, b) = self.section(cur, buf.take(), s, thens, last_zip.is_some_and(|z| i < z));
            out.append(&mut stmts);
            cur = Chain::default();
            let (z, n) = (self.lit(Literal::Int("0".into())), self.name(&b.count));
            cur.range = vec![z, n];
            // chunked und windowed laufen über die Anfangsstellen der Stücke
            if let Some(sl) = &b.slices {
                let step = if sl.chunked { sl.sz.clone() } else { sl.st.clone() };
                let sn = if step == "1" { self.lit(Literal::Int("1".into())) } else { self.name(&step) };
                cur.range.push(sn);
            }
            buf = Some(b);
        }
        cur.stages = rest;
        cur.term = term;
        cur.term_at = term_at;
        cur.targs = targs;
        self.buf_in = buf;
        (out, cur)
    }

    /// Ein Abschnitt bis zur sammelnden Stufe st: Schleife, Ablegen, Sortieren; mit want_cut hält
    /// cut danach fest, ob take(0) die Kette beendet hat
    fn section(&mut self, mut c: Chain, inbuf: Option<BufSrc>, st: Stage, thens: Vec<Stage>, want_cut: bool) -> (Vec<Stmt>, BufSrc) {
        let op = st.name.clone();
        let at = st.at;
        let chunk = op == "chunked" || op == "windowed";
        let real_src = inbuf.is_none() && c.range.is_empty() && c.src.is_some();
        let bat = c.seq_at.unwrap_or(at);
        if chunk && real_src && c.stages.is_empty() && c.from.is_none() {
            // direkt nach seq() über Vektor, Slice oder Feld: Ausschnitte der Quelle (R-13.119)
            let kind = self.src_kind(bat);
            if kind == 'v' || kind == 'p' {
                self.pre = Vec::new();
                self.need_scope = false;
                let mut args = st.args;
                let sizes = (!self.ordered).then(|| self.chunk_args(&op, std::mem::take(&mut args), at));
                let src = c.src.take().unwrap();
                self.counter += 1;
                let z = format!("$seqz{}", self.counter);
                self.bind_source(&z, src, bat);
                let (sz, step) = sizes.unwrap_or_else(|| self.chunk_args(&op, args, at));
                let mut out = std::mem::take(&mut self.pre);
                let b = self.chunk_count(&op, &z, sz, step, &mut out);
                return (out, b);
            }
        }
        if real_src {
            self.want_pos = Some((bat, !chunk));
        }
        self.buf_in = inbuf;
        self.sectioning = !chunk;
        self.start_chain(&mut c);
        self.sectioning = false;
        self.want_pos = None;
        let chain = std::mem::replace(&mut self.at, at.real());
        let one = matches!(op.as_str(), "sorted" | "sortedDescending" | "sortedWith") || chunk;
        let have = self.elem_parts().len();
        let mut bad = one && have != 1;
        if bad {
            self.marker_p('o', &op, 1, have, at);
        }
        // Argumente: Schlüssel, Vergleich, Größe und Schritt (in der Reihenfolge der Kette)
        let mut args = st.args.into_iter();
        let mut keyv = None;
        // M49: weitere Schlüssel aus thenBy (Name, absteigend, Stelle der Stufe)
        let mut more: Vec<(String, bool, Span)> = Vec::new();
        let mut cmp = None;
        let mut sizes = None;
        match op.as_str() {
            "sortedBy" | "sortedByDescending" => {
                let fun = args.next().unwrap();
                // ein Lambda mit falscher Zahl Parameter: gemeldet, die Stufe sortiert nicht
                if self.arity_ok(&fun, have, have > 1, &op, at) {
                    let mut tb = Vec::new();
                    let k = self.value(fun, &mut tb, &op, at);
                    self.body.append(&mut tb);
                    keyv = Some(k);
                } else {
                    bad = true;
                }
                // je Element alle Schlüssel in der Reihenfolge der Kette (R-13.127)
                for th in thens {
                    let fun = th.args.into_iter().next().unwrap_or_else(dummy);
                    if bad || !self.arity_ok(&fun, have, have > 1, &th.name, th.at) {
                        bad = true;
                        continue;
                    }
                    let mut tb = Vec::new();
                    let first = std::mem::replace(&mut self.at, th.at.real());
                    let k = self.value(fun, &mut tb, &th.name, th.at);
                    self.at = first;
                    self.body.append(&mut tb);
                    more.push((k, th.name == "thenByDescending", th.at.real()));
                }
                if bad {
                    keyv = None;
                    more = Vec::new();
                }
            }
            "sortedWith" => {
                let fun = args.next().unwrap();
                cmp = Some(self.fun_value(fun));
            }
            "chunked" | "windowed" => {
                sizes = Some(self.chunk_args(&op, args.collect(), at));
            }
            _ => {}
        }
        let mut keys: Vec<String> = keyv.iter().cloned().collect();
        keys.extend(more.iter().map(|m| m.0.clone()));
        let nkeys = keys.len();
        let parts = self.store(&op, at, keys, chunk);
        self.keep_src = true;
        let stage = std::mem::replace(&mut self.at, chain);
        let lp = self.make_loop(&mut c);
        self.at = stage;
        self.keep_src = false;
        let off = if want_cut {
            let ls = self.feeding();
            self.cut_off(&ls, None)
        } else {
            None
        };
        self.cut = String::new();
        if let Some(x) = off {
            self.cut = self.fresh();
            let d = self.local_prim(Primitive::Bool, &self.cut.clone(), x);
            self.pre.push(d);
        }
        let mut out = std::mem::take(&mut self.pre);
        out.push(lp);
        out.append(&mut self.post);
        let b0 = parts[0].buf.clone();
        if let Some((sz, step)) = sizes {
            let b = self.chunk_count(&op, &b0, sz, step, &mut out);
            self.at = chain;
            return (out, b);
        }
        let desc = op == "sortedDescending" || op == "sortedByDescending";
        let mut perm = None;
        if keyv.is_some() && nkeys > 1 {
            // M49: mehrere Schlüssel (thenBy): ein Vergleich über die Schlüsselpuffer, der erste
            // Unterschied entscheidet; absteigende Schlüssel vergleichen vertauscht. Stabil wie
            // sortOrder (Vectors::sortOrderWith aufsteigend).
            let pa = self.fresh();
            let pb = self.fresh();
            let cv = self.fresh();
            let mut dirs = vec![desc];
            dirs.extend(more.iter().map(|m| m.1));
            let first_key = parts.len() - nkeys;
            let mut stmts = Vec::new();
            let stage = self.at;
            for (j, d) in dirs.iter().enumerate() {
                // Ein Schlüssel ohne Comparable wird an seiner eigenen Stufe gemeldet
                if j > 0 {
                    self.at = more[j - 1].2;
                }
                let kb = parts[first_key + j].buf.clone();
                let (x, y) = if *d { (pb.clone(), pa.clone()) } else { (pa.clone(), pb.clone()) };
                let (kn, xn) = (self.name(&kb), self.name(&x));
                let ka = self.expr(ExprKind::Index { object: Box::new(kn), index: Box::new(xn), cont: false });
                let (kn, yn) = (self.name(&kb), self.name(&y));
                let kb2 = self.expr(ExprKind::Index { object: Box::new(kn), index: Box::new(yn), cont: false });
                let call = self.static_call("Vectors", "compare", vec![ka, kb2]);
                if j + 1 == dirs.len() {
                    stmts.push(self.stmt(StmtKind::Return { borrow_mut: false, lam: false, value: Some(call) }));
                    break;
                }
                if j == 0 {
                    let d = self.local_prim(Primitive::I32, &cv, call);
                    stmts.push(d);
                } else {
                    let n = self.name(&cv);
                    stmts.push(self.assign(n, call));
                }
                let (n, z) = (self.name(&cv), self.lit(Literal::Int("0".into())));
                let c = self.bin(BinaryOp::Ne, n, z);
                let n = self.name(&cv);
                let ret = self.stmt(StmtKind::Return { borrow_mut: false, lam: false, value: Some(n) });
                let bl = self.block1(ret);
                stmts.push(self.ifs(c, bl, None));
            }
            self.at = stage;
            let params = vec![self.i64_param(&pa), self.i64_param(&pb)];
            let body = self.block(stmts);
            let lam = self.expr(ExprKind::Lambda { own: false, params, body: LambdaBody::Block(body) });
            let n = self.length_of(&b0);
            let d = self.lit(Literal::Bool(false));
            perm = Some(self.static_call("Vectors", "sortOrderWith", vec![n, lam, d]));
        } else if keyv.is_some() {
            // Reihenfolge nach den Schlüsseln (letzter Puffer)
            let (k, d) = (self.name(&parts[parts.len() - 1].buf.clone()), self.lit(Literal::Bool(desc)));
            perm = Some(self.static_call("Vectors", "sortOrder", vec![k, d]));
        } else if !bad && op != "reversed" {
            let pos = parts[0].pos.clone();
            // Nimmt der Vergleich andere Typen als den des Elements (`w`), wird er je Paar aufgerufen
            let typed = pos.is_none() && cmp.is_some();
            self.info.bound |= typed;
            match pos {
                None if !(typed && self.fb.contains(&key('w', at))) => {
                    // ein Teil mit Werten: der Puffer selbst wird sortiert, so dass pop() vorn beginnt
                    if desc {
                        let s = self.reverse(&b0);
                        out.push(s);
                    }
                    let bn = self.name(&b0);
                    let x = match cmp.take() {
                        Some(f) => self.method_call(bn, "sortBy", vec![f]),
                        None => self.method_call(bn, "sort", Vec::new()),
                    };
                    out.push(self.stmt(StmtKind::Expr(ExprStmt::Void(x))));
                    if !desc {
                        let s = self.reverse(&b0);
                        out.push(s);
                    }
                }
                pos => {
                    // Stellen: Reihenfolge über einen Vergleich der Elemente an ihren Stellen
                    let (z, kind) = pos.unwrap_or_default();
                    let pa = self.fresh();
                    let pb = self.fresh();
                    let ea = self.pos_elem(&z, kind, &b0, &pa);
                    let eb = self.pos_elem(&z, kind, &b0, &pb);
                    let body = match cmp.take() {
                        Some(f) => {
                            let par = self.expr(ExprKind::Paren(Box::new(f)));
                            let args = vec![Arg { borrow_mut: false, expr: ea }, Arg { borrow_mut: false, expr: eb }];
                            self.expr(ExprKind::Call { callee: Box::new(par), args, fmt: None })
                        }
                        None => self.static_call("Vectors", "compare", vec![ea, eb]),
                    };
                    let params = vec![self.i64_param(&pa), self.i64_param(&pb)];
                    let lam = self.expr(ExprKind::Lambda { own: false, params, body: LambdaBody::Expr(Box::new(body)) });
                    let n = self.length_of(&b0);
                    let d = self.lit(Literal::Bool(desc));
                    perm = Some(self.static_call("Vectors", "sortOrderWith", vec![n, lam, d]));
                }
            }
        }
        if let Some(pe) = perm {
            let pm = self.fresh();
            let d = self.local_var(&pm, pe);
            out.push(d);
            let n = parts.len() - nkeys;
            for p in &parts[..n] {
                let (bn, pn) = (self.name(&p.buf.clone()), self.name(&pm));
                let x = self.static_call_mut("Vectors", "permute", vec![(bn, true), (pn, false)]);
                out.push(self.stmt(StmtKind::Expr(ExprStmt::Void(x))));
            }
        }
        let count = self.fresh();
        let n = self.length_of(&b0);
        let d = self.local_prim(Primitive::I64, &count, n);
        out.push(d);
        let mut parts = parts;
        parts.truncate(parts.len() - nkeys);
        self.at = chain;
        (out, BufSrc { count, parts, slices: None })
    }

    /// Legt jeden Teil des Elements in einem eigenen Puffer ab (R-13.118): ein eigener Wert wird
    /// verschoben, ein Borrow auf ein Element der Quelle als Stelle abgelegt, jeder andere Borrow
    /// kopiert (Hilfsform `$seqb_Zeile_Spalte_Regel_Nummer`: die Prüfung meldet ein Element, das
    /// sich nicht kopieren lässt, an der Stufe). Mit key zuletzt der Schlüssel (value).
    fn store(&mut self, op: &str, at: Span, keys: Vec<String>, chunk: bool) -> Vec<BufPart> {
        let mut ps = self.elem_parts();
        for k in keys {
            ps.push((k, true));
        }
        let f = self.fresh();
        let tr = self.lit(Literal::Bool(true));
        let d = self.local_prim(Primitive::Bool, &f, tr);
        self.pre.push(d);
        let copy_src = self.pos_loop.as_ref().is_some_and(|p| matches!(p.kind, 'p' | 'g'));
        let r = at.real();
        let rule = if chunk { "119" } else { "118" };
        let mut first = Vec::new();
        let mut other = Vec::new();
        let mut empty = Vec::new();
        let mut out = Vec::new();
        for (i, (p, owned)) in ps.into_iter().enumerate() {
            // $seqv: Puffer einer sammelnden Stufe; nur er darf Slices halten (R-4.51), weil er
            // mit der Kette endet
            let b = self.fresh().replace("$seq", "$seqv");
            let d = self.late(&b);
            self.pre.push(d);
            let pp = if chunk { None } else { self.pos_parts.iter().find(|x| x.part == p).cloned() };
            let x = match &pp {
                Some(x) => x.pos.clone(),
                None if owned || (copy_src && p == self.elem) => p.clone(),
                None => {
                    let a = format!("$seqb_{}_{}_{rule}_{i}_{op}", r.line, r.col);
                    let name = self.syn_ident(&a);
                    let init = self.name(&p);
                    let d = self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name, init });
                    self.body.push(d);
                    a
                }
            };
            let (bn, xn) = (self.name(&b), self.name(&x));
            let arr = self.expr(ExprKind::Array(vec![xn]));
            first.push(self.assign(bn, arr));
            let (bn, xn) = (self.name(&b), self.name(&x));
            let push = self.method_call(bn, "push", vec![xn]);
            other.push(self.stmt(StmtKind::Expr(ExprStmt::Expr(push))));
            let (bn, e) = (self.name(&b), self.expr(ExprKind::Array(Vec::new())));
            empty.push(self.assign(bn, e));
            out.push(BufPart { buf: b, pos: pp.map(|x| (x.z, x.kind)) });
        }
        first.push(self.set_false(&f));
        let first = self.block(first);
        let first = self.stmt(StmtKind::Block(first));
        let other = self.block(other);
        let other = self.stmt(StmtKind::Block(other));
        let fnm = self.name(&f);
        let s = self.ifs(fnm, first, Some(other));
        self.body.push(s);
        let empty = self.block(empty);
        let empty = self.stmt(StmtKind::Block(empty));
        let fnm = self.name(&f);
        let s = self.ifs(fnm, empty, None);
        self.post.push(s);
        out
    }

    /// Größe und Schritt von chunked und windowed vor der Schleife; unter 1 ein Programmfehler
    /// (R-13.119, wie R-13.61)
    fn chunk_args(&mut self, op: &str, args: Vec<Expr>, at: Span) -> (String, String) {
        let _ = at;
        let mut it = args.into_iter();
        let sz = self.fresh();
        let a = it.next().unwrap_or_else(dummy);
        let d = self.local_prim(Primitive::I64, &sz, a);
        self.arg_list().push(d);
        let s = self.below_one(&sz, &format!("{op}: size must be at least 1"));
        self.arg_list().push(s);
        if op == "chunked" {
            return (sz.clone(), sz);
        }
        // ohne Schritt der Wert 1 selbst ("1" statt eines Namens): der Bereich danach hat einen
        // festen Schritt
        let Some(a) = it.next() else { return (sz, "1".to_string()) };
        let st = self.fresh();
        let d = self.local_prim(Primitive::I64, &st, a);
        self.arg_list().push(d);
        let s = self.below_one(&st, "windowed: step must be at least 1");
        self.arg_list().push(s);
        (sz, st)
    }

    /// `if (n < 1) { fail("…"); }`; `$fail` meint stets die eingebaute Funktion, auch neben einer
    /// Methode oder Variable `fail` des Programms
    fn below_one(&mut self, n: &str, msg: &str) -> Stmt {
        let (nn, one) = (self.name(n), self.lit(Literal::Int("1".into())));
        let c = self.bin(BinaryOp::Lt, nn, one);
        let callee = self.name("$fail");
        let m = self.lit(Literal::Str(msg.to_string()));
        let call = self.expr(ExprKind::Call { callee: Box::new(callee), args: vec![Arg { borrow_mut: false, expr: m }], fmt: None });
        let s = self.stmt(StmtKind::Expr(ExprStmt::Void(call)));
        let b = self.block1(s);
        self.ifs(c, b, None)
    }

    /// Obergrenze der Anfangsstellen der Ausschnitte über den Vektor z (der nächste Abschnitt läuft
    /// über `Seq::range(0, grenze, schritt)`): chunked `len` mit Schritt `sz`, windowed
    /// `len - sz + 1` mit Schritt `st` (ohne Überlauf: len >= 0, sz >= 1)
    fn chunk_count(&mut self, op: &str, z: &str, sz: String, st: String, out: &mut Vec<Stmt>) -> BufSrc {
        let len = self.fresh();
        let l = self.length_of(z);
        let d = self.local_prim(Primitive::I64, &len, l);
        out.push(d);
        let chunked = op == "chunked";
        let ln = self.name(&len);
        let e = if chunked { ln } else {
            let s = self.name(&sz);
            let d = self.bin(BinaryOp::Sub, ln, s);
            let one = self.lit(Literal::Int("1".into()));
            self.bin(BinaryOp::Add, d, one)
        };
        let count = self.fresh();
        let d = self.local_prim(Primitive::I64, &count, e);
        out.push(d);
        BufSrc { count, parts: Vec::new(), slices: Some(Slices { z: z.to_string(), len, sz, st, chunked }) }
    }

    /// Bindet die Quelle als `$seqzN` an der Stelle at (Art und Ort nach der Rückmeldung)
    fn bind_source(&mut self, z: &str, src: Expr, at: Span) {
        let name = self.key_ident(z, at);
        self.bind_arg(name, src, at);
        self.need_scope = true;
    }

    /// M47: `var s = z.seek(k);` (der Schlüssel nach der gebundenen Quelle, genau einmal); liefert s
    fn seek_start(&mut self, z: &str, key: Expr, into: &mut Vec<Stmt>) -> String {
        let st = self.fresh();
        let zn = self.name(z);
        let call = self.method_call(zn, "seek", vec![key]);
        let d = self.local_var(&st, call);
        into.push(d);
        st
    }

    /// Am Anfang eines Abschnitts nach einer sammelnden Stufe: das nächste Element aus den
    /// Puffern (`var p = b.pop();` bzw. für eine Stelle `ref var p = z[b.pop()]`) oder der nächste
    /// Ausschnitt (`var p = z[a..e];`)
    fn inject_buf(&mut self) {
        let Some(b) = self.buf_in.take() else { return };
        if let Some(sl) = b.slices {
            // die Stelle des Bereichs ist der Anfang des Stücks
            let a = self.cur.clone();
            let e = self.fresh();
            let (an, szn) = (self.name(&a), self.name(&sl.sz));
            let plus = self.bin(BinaryOp::Add, an, szn);
            let x = if sl.chunked {
                // len - a < sz ? len : a + sz
                let (ln, an, szn) = (self.name(&sl.len), self.name(&a), self.name(&sl.sz));
                let left = self.bin(BinaryOp::Sub, ln, an);
                let c = self.bin(BinaryOp::Lt, left, szn);
                let ln = self.name(&sl.len);
                self.expr(ExprKind::Conditional { cond: Box::new(c), then: Box::new(ln), otherwise: Box::new(plus) })
            } else {
                plus
            };
            let d = self.local_prim(Primitive::I64, &e, x);
            self.body.push(d);
            let p = self.fresh();
            let (zn, an, en) = (self.name(&sl.z), self.name(&a), self.name(&e));
            let s = self.expr(ExprKind::Slice { object: Box::new(zn), from: Some(Box::new(an)), to: Some(Box::new(en)), cont: false });
            let d = self.local_var(&p, s);
            self.body.push(d);
            self.set_parts(vec![(p, true)]);
            return;
        }
        let mut ps = Vec::new();
        for bp in b.parts {
            let p = self.fresh();
            let bn = self.name(&bp.buf);
            let x = self.method_call(bn, "pop", Vec::new());
            match bp.pos {
                None => {
                    let d = self.local_var(&p, x);
                    self.body.push(d);
                    ps.push((p, true));
                }
                Some((z, kind)) => {
                    let q = self.fresh();
                    let d = self.local_var(&q, x);
                    self.body.push(d);
                    let qn = self.name(&q);
                    let e = self.elem_at(&z, kind, qn);
                    let name = self.syn_ident(&p);
                    let d = self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name, init: e });
                    self.body.push(d);
                    self.pos_parts.push(PosPart { part: p.clone(), pos: q, z, kind });
                    ps.push((p, false));
                }
            }
        }
        self.set_parts(ps);
    }

    /// Das Element der Quelle z an der Stelle pos: `z[pos]` bzw. `z.at(pos)`
    fn elem_at(&mut self, z: &str, kind: char, pos: Expr) -> Expr {
        let zn = self.name(z);
        if kind == 'c' {
            return self.method_call(zn, "at", vec![pos]);
        }
        self.expr(ExprKind::Index { object: Box::new(zn), index: Box::new(pos), cont: false })
    }

    /// Das Element an der Stelle `b[i]` des Puffers b von Stellen; ohne Quelle z hält b die Werte selbst
    fn pos_elem(&mut self, z: &str, kind: char, b: &str, i: &str) -> Expr {
        let (bn, iname) = (self.name(b), self.name(i));
        let pos = self.expr(ExprKind::Index { object: Box::new(bn), index: Box::new(iname), cont: false });
        if z.is_empty() {
            return pos;
        }
        self.elem_at(z, kind, pos)
    }

    /// Schleife mit Stelle über die gebundene Quelle: `for (i64 i = 0; i < z.length; i++)` bzw.
    /// `for (var c = z.begin(); !z.done(c); c = z.next(c))`, am Anfang `ref var e = z[i]` bzw.
    /// `z.at(c)` (R-13.9)
    fn pos_loop_raw(&mut self, pl: PosLoop) -> Stmt {
        let elem = self.elem.clone();
        let mut stmts = Vec::new();
        let i = self.name(&pl.idx);
        let e = self.elem_at(&pl.z, pl.kind, i);
        let name = if pl.start.is_empty() { self.syn_ident(&elem) } else { self.key_ident(&elem, pl.at) };
        stmts.push(self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name, init: e }));
        stmts.append(&mut self.body);
        let b = self.block(stmts);
        let body = Box::new(self.stmt(StmtKind::Block(b)));
        let iname = self.syn_ident(&pl.idx);
        if pl.kind == 'c' {
            let zn = self.name(&pl.z);
            let begin = if pl.start.is_empty() { self.method_call(zn, "begin", Vec::new()) } else { self.name(&pl.start) };
            let init = LocalVarDecl { is_const: false, ty: VarType::Var, name: iname, init: Some(begin), late: false };
            let (zn, i) = (self.name(&pl.z), self.name(&pl.idx));
            let done = self.method_call(zn, "done", vec![i]);
            let cond = self.not(done);
            let (zn, i, t) = (self.name(&pl.z), self.name(&pl.idx), self.name(&pl.idx));
            let next = self.method_call(zn, "next", vec![i]);
            let up = ExprStmt::Assign { target: t, op: AssignOp::Assign, value: next };
            return self.stmt(StmtKind::For { init: Some(ForInit::Var(init)), cond: Some(cond), update: vec![up], body });
        }
        let zero = self.lit(Literal::Int("0".into()));
        let init = LocalVarDecl { is_const: false, ty: VarType::Type(self.prim_type(Primitive::I64)), name: iname, init: Some(zero), late: false };
        let i = self.name(&pl.idx);
        let l = self.length_of(&pl.z);
        let cond = self.bin(BinaryOp::Lt, i, l);
        let (t, i, one) = (self.name(&pl.idx), self.name(&pl.idx), self.lit(Literal::Int("1".into())));
        let add = self.bin(BinaryOp::Add, i, one);
        let up = ExprStmt::Assign { target: t, op: AssignOp::Assign, value: add };
        self.stmt(StmtKind::For { init: Some(ForInit::Var(init)), cond: Some(cond), update: vec![up], body })
    }

    /// `n.length`
    fn length_of(&mut self, n: &str) -> Expr {
        let vn = self.name(n);
        let len = self.syn_ident("length");
        self.expr(ExprKind::Member { object: Box::new(vn), name: len, safe: false, cont: false })
    }

    /// `cres.collections.Vectors::reverse(mut b);`
    fn reverse(&mut self, b: &str) -> Stmt {
        let bn = self.name(b);
        let x = self.static_call_mut("Vectors", "reverse", vec![(bn, true)]);
        self.stmt(StmtKind::Expr(ExprStmt::Void(x)))
    }

    fn i64_param(&mut self, n: &str) -> Param {
        let ty = self.prim_type(Primitive::I64);
        let name = self.syn_ident(n);
        Param { ty, mutable: false, name }
    }

    /// Aufruf einer statischen Methode aus cres.collections mit `mut`-Argumenten
    fn static_call_mut(&mut self, cls: &str, m: &str, args: Vec<(Expr, bool)>) -> Expr {
        let x = self.static_call(cls, m, Vec::new());
        let ExprKind::Call { callee, .. } = x.kind else { unreachable!() };
        let args = args.into_iter().map(|(e, mt)| Arg { borrow_mut: mt, expr: e }).collect();
        self.expr(ExprKind::Call { callee, args, fmt: None })
    }

    /// M46 (R-8.23): Zerlegung `for ((K k, V v) : m)` über eine Quelle, die keine Kette ist: die
    /// Schleife bindet den Eintrag unter `$seqm_Zeile_Spalte` und die Namen an key und value; die
    /// Prüfung meldet einen Eintrag, der kein Entry ist, unter R-8.23
    ///
    /// M54 (R-8.23): mit mut vor einem Teil oder vor der Quelle heißt die Hilfsform
    /// `$seqm_Zeile_Spalte_Namen_` + `b` (mut vor der Quelle) bzw. `r` + je Teil `1` (mut) oder `0`;
    /// ein Teil mit mut wird ein Borrow ref mut auf das Element (bei einem Grundtyp sein Ort, M40).
    /// Ohne mut vor der Quelle meldet die Prüfung den Teil mit mut.
    fn entry_loop(&mut self, f: Stmt) -> Stmt {
        let at = f.span;
        let StmtKind::ForEachParts { parts, iter, body, muts, borrow_mut } = f.kind else { unreachable!() };
        self.at = at;
        let r = at.real();
        let mut e = format!("$seqm_{}_{}_{}", r.line, r.col, parts.len());
        let any_mut = muts.contains(&true);
        if borrow_mut || any_mut {
            e.push('_');
            e.push(if borrow_mut { 'b' } else { 'r' });
            for m in &muts {
                e.push(if *m { '1' } else { '0' });
            }
        }
        self.body = Vec::new();
        self.entry_parts_mut(parts, &muts, &e, false, at);
        let mut stmts = std::mem::take(&mut self.body);
        stmts.push(*body);
        let b = self.block(stmts);
        let body = Box::new(self.stmt(StmtKind::Block(b)));
        let name = Ident { name: e, span: at };
        // ohne mut vor der Quelle meldet die Prüfung den Teil mit mut (Hilfsform mit r); die
        // Schleife leiht trotzdem veränderbar, damit keine Folgemeldungen entstehen
        let borrow_mut = borrow_mut || any_mut;
        self.stmt(StmtKind::ForEach { ty: VarType::Var, mutable: any_mut, name, borrow_mut, iter, body })
    }

    /// Bindet die Namen von for an die Teile des Eintrags bzw. Tupels part (R-8.23): `part.$i`
    /// ist das i-te Element eines Tupels bzw. bei einem Entry key und value (M49, R-4.35)
    fn entry_parts(&mut self, vars: Vec<(VarType, Ident)>, part: &str, owned: bool, at: Span) {
        let none = vec![false; vars.len()];
        self.entry_parts_mut(vars, &none, part, owned, at);
    }

    /// entry_parts mit mut je Teil (M54): ein Teil mit mut ist `ref mut T x = mut part.$i;`
    fn entry_parts_mut(&mut self, vars: Vec<(VarType, Ident)>, muts: &[bool], part: &str, owned: bool, at: Span) {
        let _ = at;
        for (i, (ty, name)) in vars.into_iter().enumerate() {
            let pn = self.name(part);
            let fi = self.syn_ident(&format!("${i}"));
            let x = self.expr(ExprKind::Member { object: Box::new(pn), name: fi, safe: false, cont: false });
            let mutable = muts.get(i) == Some(&true);
            let kind = if mutable {
                StmtKind::Ref { ty, mutable: true, name, init: x }
            } else if owned {
                StmtKind::LocalVar(LocalVarDecl { is_const: false, ty, name, init: Some(x), late: false })
            } else if is_prim(&ty) {
                StmtKind::LocalVar(LocalVarDecl { is_const: true, ty, name, init: Some(x), late: false })
            } else {
                StmtKind::Ref { ty, mutable: false, name, init: x }
            };
            let s = Stmt { role: if mutable { Role::Local } else { Role::Loop }, ..self.stmt(kind) };
            self.body.push(s);
        }
    }

    /// M49 (R-13.126): unpack() macht aus einem Element mit einem Teil vom Tupeltyp oder vom Typ
    /// Entry<K, V> eines mit dessen Teilen. Wie viele es sind, weiß erst die Prüfung: ohne
    /// Rückmeldung zwei, sonst die an der Stelle von unpack gemeldete Zahl (Ziffer als Art). Die
    /// Hilfsform `$sequ_Zeile_Spalte_Zahl` bindet den Teil; die Prüfung meldet einen anderen Typ
    /// oder eine andere Zahl. Die neuen Teile sind Borrows auf die Elemente (`$sequ.$i`); ein
    /// eigener Wert bleibt dafür in der Hilfsform, bis der Durchlauf endet.
    fn unpack_stage(&mut self, at: Span) {
        self.info.zip = true;
        let have = self.elem_parts().len();
        if have != 1 {
            self.marker_p('o', "unpack", 1, have, at);
            return;
        }
        let n = (3..=9u32).find(|d| self.fb.contains(&key(char::from_digit(*d, 10).unwrap(), at))).unwrap_or(2);
        let r = at.real();
        let u = format!("$sequ_{}_{}_{}", r.line, r.col, n);
        let (p, owned) = (self.cur.clone(), self.cur_owned);
        let name = self.syn_ident(&u);
        let init = self.name(&p);
        let d = if owned {
            self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: false, ty: VarType::Var, name, init: Some(init), late: false }))
        } else {
            self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name, init })
        };
        self.body.push(d);
        let mut ps = Vec::new();
        for i in 0..n {
            let q = self.fresh();
            let un = self.name(&u);
            let fi = self.syn_ident(&format!("${i}"));
            let x = self.expr(ExprKind::Member { object: Box::new(un), name: fi, safe: false, cont: false });
            let qn = self.syn_ident(&q);
            let d = self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name: qn, init: x });
            self.body.push(d);
            ps.push((q, false));
        }
        self.set_parts(ps);
    }

    // -------------------------------------------------------------- M45: zip

    /// zip(q) (R-13.111): die rechte Seite wird ziehend umgeschrieben. Ihr Zustand steht vor der
    /// Schleife (zip_pre); an der Stelle von zip holt ein Block ihr nächstes Element und wendet
    /// ihre Stufen an. Endet sie, endet die Kette.
    fn zip_stage(&mut self, args: Vec<Expr>, at: Span) {
        let mut q = args.into_iter().next().unwrap();
        unparen_into(&self.fb, &mut q);
        let left = self.elem_parts();
        let mut c = Chain::default();
        if is_source(&self.fb, &q) {
            self.collect_into(q, &mut c);
        } else {
            c.src = Some(q);
        }
        // R-13.117: rechts nur filter, map, mapNotNull, take, skip, takeWhile, skipWhile, enumerate
        let bad = c.stages.iter().find(|s| !matches!(s.name.as_str(), "filter" | "map" | "mapNotNull" | "take" | "skip" | "takeWhile" | "skipWhile" | "enumerate")).map(|s| s.name.clone());
        if let Some(b) = bad {
            let r = at.real();
            let d = self.late(&format!("$seqy_{}_{}_{}", r.line, r.col, b));
            self.pre.push(d);
            let e = self.fresh();
            let d = self.late(&e);
            self.pre.push(d);
            let mut ps = left;
            ps.push((e, true));
            self.set_parts(ps);
            return;
        }
        let saved_pre = std::mem::take(&mut self.pre);
        let saved_body = std::mem::take(&mut self.body);
        let saved_parts = std::mem::take(&mut self.parts);
        let (saved_cur, saved_owned, saved_take) = (self.cur.clone(), self.cur_owned, self.take_seen);
        let stages = std::mem::take(&mut c.stages);
        let has_stages = !stages.is_empty();
        self.zip_mode = true;
        self.zend = self.fresh();
        self.zstop = if stages.iter().any(|s| s.name == "take") { self.fresh() } else { String::new() };
        // Quelle: gebunden, mit Stelle bzw. Zähler
        let mut zs = ZipSrc::default();
        if !c.range.is_empty() {
            zs.kind = 'r';
            let saved_r = (self.rlo.clone(), self.rhi.clone(), self.rst.clone(), self.rtop.clone());
            // die Grenzen eines Seq::range links liegen noch in range_pre (make_loop)
            let outer_pre = std::mem::take(&mut self.range_pre);
            self.range_setup(&mut c);
            let mut rp = std::mem::replace(&mut self.range_pre, outer_pre);
            self.arg_list().append(&mut rp);
            zs.idx = self.fresh();
            let lo = self.name(&self.rlo.clone());
            let d = self.local_prim(Primitive::I64, &zs.idx, lo);
            self.pre.push(d);
            zs.hi = self.rhi.clone();
            zs.st = self.rst.clone();
            zs.top = self.rtop.clone();
            (self.rlo, self.rhi, self.rst, self.rtop) = saved_r;
        } else {
            let src = c.src.take().unwrap_or_else(dummy);
            // Art nach der Rückmeldung der Prüfung (M41), ohne sie ein Vektor; seqFrom: Cursor (M47)
            let from = c.from.take();
            zs.kind = if from.is_some() { 'c' } else { ['g', 'c', 'p'].into_iter().find(|k| self.fb.contains(&key(*k, at))).unwrap_or('v') };
            self.info.zip = true;
            self.counter += 1;
            zs.z = format!("{}{}", if from.is_some() { "$seqk" } else { "$seqz" }, self.counter);
            // seqFrom: an der Stelle von seqFrom (Rückmeldungen s und b wie am Anfang einer Kette)
            let zat = if from.is_some() { c.seq_at.unwrap_or(at) } else { at };
            let name = self.key_ident(&zs.z, zat);
            let lent = self.bind_arg(name, src, zat);
            self.need_scope |= lent;
            if zs.kind == 'g' {
                zs.chars = self.fresh();
                let zn = self.name(&zs.z.clone());
                let ch = self.method_call(zn, "chars", Vec::new());
                let d = self.local_var(&zs.chars.clone(), ch);
                self.pre.push(d);
            }
            let mut begins = false;
            if let Some(k) = from {
                let mut into = std::mem::take(self.arg_list());
                zs.idx = self.seek_start(&zs.z, k, &mut into);
                *self.arg_list() = into;
            } else {
                zs.idx = self.fresh();
                begins = zs.kind == 'c';
                if !begins {
                    let zero = self.lit(Literal::Int("0".into()));
                    let d = self.local_prim(Primitive::I64, &zs.idx, zero);
                    self.pre.push(d);
                }
            }
            if has_stages && (zs.kind == 'v' || zs.kind == 'c') {
                zs.pos = self.fresh();
                if !begins {
                    let i = self.name(&zs.idx.clone());
                    let d = self.local_var(&zs.pos.clone(), i);
                    self.pre.push(d);
                }
            }
            if begins {
                let loops = self.feeding();
                let seg = if self.general { *self.seg_stack.last().unwrap() } else { 0 };
                let zb = ZipBegin { z: zs.z.clone(), idx: zs.idx.clone(), pos: zs.pos.clone(), stop: self.zstop.clone(), loops, seg, at: self.at };
                self.zip_begins.push(zb);
            }
        }
        if !self.zstop.is_empty() {
            let f = self.lit(Literal::Bool(false));
            let d = self.local_prim(Primitive::Bool, &self.zstop.clone(), f);
            self.pre.push(d);
        }
        let owned = matches!(zs.kind, 'r' | 'p' | 'g');
        let e = self.fresh();
        let mut hoisted = Vec::new();
        if has_stages {
            // while (true) { Ende?; Element; weiter; Stufen; break; }
            if !self.zstop.is_empty() {
                let n = self.name(&self.zstop.clone());
                let s = self.zip_end();
                let s = self.ifs(n, s, None);
                self.body.push(s);
            }
            let x = self.zip_exhausted(&zs);
            let s = self.zip_end();
            let s = self.ifs(x, s, None);
            self.body.push(s);
            if !zs.pos.is_empty() {
                let (pn, i) = (self.name(&zs.pos.clone()), self.name(&zs.idx.clone()));
                let a = self.assign(pn, i);
                self.body.push(a);
            }
            if owned {
                let d = self.late(&e);
                hoisted.push(d);
                let (en, v) = (self.name(&e), self.zip_elem(&zs, false));
                let a = self.assign(en, v);
                self.body.push(a);
            } else {
                let s = self.zip_bind(&zs, &e, false);
                self.body.push(s);
            }
            let s = self.zip_advance(&zs);
            self.body.push(s);
        }
        self.set_parts(vec![(e.clone(), owned)]);
        for s in stages {
            self.stage_at(s);
        }
        let right = self.elem_parts();
        let mut zp = std::mem::replace(&mut self.pre, saved_pre);
        let inner = std::mem::replace(&mut self.body, saved_body);
        let zend = self.zend.clone();
        self.zip_mode = false;
        self.parts = saved_parts;
        (self.cur, self.cur_owned, self.take_seen) = (saved_cur, saved_owned, saved_take);
        if has_stages {
            let mut lp = Vec::new();
            for s in inner {
                if matches!(&s.kind, StmtKind::LocalVar(d) if d.late) {
                    hoisted.push(s);
                } else {
                    lp.push(s);
                }
            }
            let br = self.stmt(StmtKind::Break);
            lp.push(br);
            let f = self.lit(Literal::Bool(false));
            let d = self.local_prim(Primitive::Bool, &zend, f);
            self.body.push(d);
            self.body.append(&mut hoisted);
            let b = self.block(lp);
            let b = self.stmt(StmtKind::Block(b));
            let t = self.lit(Literal::Bool(true));
            let w = self.stmt(StmtKind::While { cond: t, body: Box::new(b) });
            self.body.push(w);
            let n = self.name(&zend);
            let ex = self.exit_stmt();
            let ex = self.block1(ex);
            let s = self.ifs(n, ex, None);
            self.body.push(s);
            // ein geliehenes Element der rechten Seite wird an seiner Stelle neu gebunden
            if right.iter().any(|(n, o)| *n == e && !*o) {
                let s = self.zip_bind(&zs, &e, true);
                self.body.push(s);
                // M46: vor einer sortierenden Stufe als Stelle abgelegt
                if self.sectioning && !self.general && matches!(zs.kind, 'v' | 'c') {
                    self.pos_parts.push(PosPart { part: e.clone(), pos: zs.pos.clone(), z: zs.z.clone(), kind: zs.kind });
                }
            }
        } else {
            let x = self.zip_exhausted(&zs);
            let ex = self.exit_stmt();
            let ex = self.block1(ex);
            let s = self.ifs(x, ex, None);
            self.body.push(s);
            if self.sectioning && !self.general && matches!(zs.kind, 'v' | 'c') {
                // M46: die Stelle des Elements für eine sortierende Stufe
                let pos = self.fresh();
                let i = self.name(&zs.idx.clone());
                let d = self.local_var(&pos, i);
                self.body.push(d);
                self.pos_parts.push(PosPart { part: e.clone(), pos, z: zs.z.clone(), kind: zs.kind });
            }
            let s = self.zip_bind(&zs, &e, false);
            self.body.push(s);
            let s = self.zip_advance(&zs);
            self.body.push(s);
        }
        if self.general {
            let si = *self.seg_stack.last().unwrap();
            self.segs[si].zip_pre.append(&mut zp);
        } else {
            self.zip_pre.append(&mut zp);
        }
        let mut ps = left;
        ps.extend(right);
        self.set_parts(ps);
    }

    /// `{ zend = true; break; }`: die rechte Seite von zip ist zu Ende
    fn zip_end(&mut self) -> Stmt {
        let zend = self.zend.clone();
        let a = self.set_true(&zend);
        let br = self.stmt(StmtKind::Break);
        let b = self.block(vec![a, br]);
        self.stmt(StmtKind::Block(b))
    }

    /// Ist die rechte Seite von zip erschöpft?
    fn zip_exhausted(&mut self, zs: &ZipSrc) -> Expr {
        match zs.kind {
            'r' => {
                // !(st > 0 && i < hi)
                let (st, z) = (self.name(&zs.st), self.lit(Literal::Int("0".into())));
                let pos = self.bin(BinaryOp::Gt, st, z);
                let (i, hi) = (self.name(&zs.idx), self.name(&zs.hi));
                let below = self.bin(BinaryOp::Lt, i, hi);
                let c = self.bin(BinaryOp::And, pos, below);
                self.not(c)
            }
            'c' => {
                let (zn, i) = (self.name(&zs.z), self.name(&zs.idx));
                self.method_call(zn, "done", vec![i])
            }
            _ => {
                let v = if zs.kind == 'g' { zs.chars.clone() } else { zs.z.clone() };
                let (i, vn) = (self.name(&zs.idx), self.name(&v));
                let len = self.syn_ident("length");
                let l = self.expr(ExprKind::Member { object: Box::new(vn), name: len, safe: false, cont: false });
                self.bin(BinaryOp::Ge, i, l)
            }
        }
    }

    /// Das Element der rechten Seite an der Stelle idx (at_pos: an der gemerkten Stelle pos)
    fn zip_elem(&mut self, zs: &ZipSrc, at_pos: bool) -> Expr {
        let i = self.name(if at_pos { &zs.pos } else { &zs.idx });
        match zs.kind {
            'r' => i,
            'c' => {
                let zn = self.name(&zs.z);
                self.method_call(zn, "at", vec![i])
            }
            _ => {
                let v = if zs.kind == 'g' { zs.chars.clone() } else { zs.z.clone() };
                let vn = self.name(&v);
                self.expr(ExprKind::Index { object: Box::new(vn), index: Box::new(i), cont: false })
            }
        }
    }

    /// `ref var e = …;` bzw. für einen Grundwert `const var e = …;`
    fn zip_bind(&mut self, zs: &ZipSrc, e: &str, at_pos: bool) -> Stmt {
        let v = self.zip_elem(zs, at_pos);
        let name = self.syn_ident(e);
        if matches!(zs.kind, 'r' | 'p' | 'g') {
            return self.stmt(StmtKind::LocalVar(LocalVarDecl { is_const: true, ty: VarType::Var, name, init: Some(v), late: false }));
        }
        self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name, init: v })
    }

    fn zip_advance(&mut self, zs: &ZipSrc) -> Stmt {
        match zs.kind {
            'r' => {
                // i = i > top ? hi : i + st;
                let (i, i2, st) = (self.name(&zs.idx), self.name(&zs.idx), self.name(&zs.st));
                let add = self.bin(BinaryOp::Add, i2, st);
                let (i3, tn) = (self.name(&zs.idx), self.name(&zs.top));
                let over = self.bin(BinaryOp::Gt, i3, tn);
                let hn = self.name(&zs.hi);
                let next = self.expr(ExprKind::Conditional { cond: Box::new(over), then: Box::new(hn), otherwise: Box::new(add) });
                self.assign(i, next)
            }
            'c' => {
                let (i, zn, i2) = (self.name(&zs.idx), self.name(&zs.z), self.name(&zs.idx));
                let nx = self.method_call(zn, "next", vec![i2]);
                self.assign(i, nx)
            }
            _ => self.incr(&zs.idx),
        }
    }

    /// `(fun)(args)`. Das Argument der Stufe wird einmal vor der Schleife ausgewertet
    /// (R-13.110): ein Aufruf, der den Funktionswert erst liefert, und ein own-Lambda in eine
    /// Variable, jeder andere Ausdruck als Borrow auf seinen Ort, der bis zum Ende der Kette
    /// geliehen bleibt (ein Funktionswert lässt sich nicht kopieren)
    fn call_fn(&mut self, fun: Expr, args: Vec<Expr>) -> Expr {
        let callee = self.fun_value(fun);
        let par = self.expr(ExprKind::Paren(Box::new(callee)));
        let args = args.into_iter().map(|e| Arg { borrow_mut: false, expr: e }).collect();
        self.expr(ExprKind::Call { callee: Box::new(par), args, fmt: None })
    }

    /// Der Funktionswert eines Arguments, einmal vor der Schleife ausgewertet (call_fn)
    fn fun_value(&mut self, fun: Expr) -> Expr {
        if matches!(fun.kind, ExprKind::Call { .. }) || has_root(&fun) {
            // ein Ergebnis ref T und ein Feld unter einem Zwischenwert meldet die Prüfung zurück (b, t)
            let at = fun.span.real();
            self.counter += 1;
            let f = format!("$seqs{}", self.counter);
            let name = self.key_ident(&f, at);
            let lent = self.bind_arg(name, fun, at);
            self.need_scope |= lent;
            self.info.bound = true;
            self.name(&f)
        } else if matches!(fun.kind, ExprKind::Lambda { own: true, .. }) {
            let f = self.fresh();
            let d = self.local_var(&f, fun);
            self.arg_list().push(d);
            self.name(&f)
        } else if matches!(fun.kind, ExprKind::Lambda { .. }) {
            fun
        } else {
            // Meldungen zum Funktionswert stehen am Argument, nicht am Anfang der Kette
            let chain = std::mem::replace(&mut self.at, fun.span.real());
            let f = self.fresh();
            let name = self.syn_ident(&f);
            let d = self.stmt(StmtKind::Ref { ty: VarType::Var, mutable: false, name, init: fun });
            self.arg_list().push(d);
            self.need_scope = true;
            let n = self.name(&f);
            self.at = chain;
            n
        }
    }

    // -------------------------------------------------------------- Knoten

    fn fresh(&mut self) -> String {
        self.counter += 1;
        format!("$seq{}", self.counter)
    }

    /// Eindeutige Stelle an der Position der Kette
    fn span(&mut self) -> Span {
        Span { line: self.at.line, col: self.at.col + self.synth_bits() }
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
        Stmt { kind, span, role: Role::Local }
    }

    fn block(&mut self, stmts: Vec<Stmt>) -> Block {
        let span = self.span();
        Block { stmts, span, end: Span { line: self.at.line, col: self.at.col } }
    }

    /// Block, dessen Ende in Zeile 0 der Prüfung sagt, was er ist: 1 der Rumpf eines eingesetzten
    /// Lambdas, das seine Umgebung nur erfasst (R-10.7), 2 darin der Rumpf einer Schleife von
    /// flatMap, wo die Stufen hinter dem Lambda stehen
    fn region(&mut self, stmts: Vec<Stmt>, kind: u64) -> Stmt {
        let mut b = self.block(stmts);
        b.end = Span { line: 0, col: kind };
        self.stmt(StmtKind::Block(b))
    }

    fn block1(&mut self, s: Stmt) -> Stmt {
        let b = self.block(vec![s]);
        self.stmt(StmtKind::Block(b))
    }

    /// Bezeichner an der Stelle at (Schlüssel einer Rückmeldung, [`key`]) mit eigener Nummer in
    /// den oberen Bits der Spalte
    fn key_ident(&mut self, n: &str, at: Span) -> Ident {
        Ident { name: n.to_string(), span: self.resynth(at) }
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
        self.lit_ctx.insert(e.id, LiteralContext::Expression);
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
        self.expr(ExprKind::Call { callee: Box::new(mem), args, fmt: None })
    }
}

// ------------------------------------------------------------------ M43: Besucher

/// Schleife einer Kette mit flatMap oder concat
#[derive(Default)]
struct Loop {
    src: Option<Expr>,
    /// M47: `seqFrom(k)`: Schlüssel; nach dem Binden der Cursor, bei dem die Schleife beginnt
    from: Option<Expr>,
    start: String,
    cursor: String,
    /// Seq::range: Grenzen, Schritt und größter Wert vor dem Überlauf, ihr Zustand
    range: bool,
    rlo: String,
    rhi: String,
    rst: String,
    rtop: String,
    range_pre: Vec<Stmt>,
    elem: String,
    /// Stelle der Schleifenvariable: Bezeichner seq bzw. range oder die Stufe (Schlüssel der
    /// Rückmeldungen, M41); None: Stelle der Kette
    key_at: Option<Span>,
    at: Span,
    /// die Quelle steht unter den Argumenten (ordered) oder ist fest
    placed: bool,
    body_slot: usize,
    seg: usize,
    /// erste Schleife ihres Abschnitts; eine weitere (concat) beginnt erst nach der ersten
    first: bool,
}

/// Merker, der eine Kette oder einen Teil beendet: take wirkt am Ende des Durchlaufs (deferred),
/// alle anderen mit sofortigem break; geprüft am Ende jeder Schleife aus loops
struct Flag {
    name: String,
    deferred: bool,
    /// Schleife, in deren Rumpf take steht (-1: im gemeinsamen Rumpf nach concat)
    home: i64,
    loops: Vec<usize>,
    /// Vorlage des Zustands, in dem er steht (Seg::pre_slot)
    level: Option<usize>,
}

/// Cursor der rechten Seite von zip über einer Klasse mit Iterable (R-13.9): begin läuft hinter
/// allen Argumenten und nur, wenn kein take(0) die Kette vorher beendet (R-13.110)
struct ZipBegin {
    /// gebundene Quelle, Cursor und Stelle des angenommenen Elements (leer: ohne)
    z: String,
    idx: String,
    pos: String,
    /// Merker des eigenen take der rechten Seite (leer: ohne)
    stop: String,
    /// Schleifen, deren Elemente zip erreichen, und sein Abschnitt (nur bei mehreren Schleifen)
    loops: Vec<usize>,
    seg: usize,
    at: Span,
}

/// Abschnitt einer Kette: die Kette selbst, die Kette im Lambda von flatMap, das Argument von
/// concat. loops sind die Schleifen, die die Elemente bis zur laufenden Stufe liefern.
#[derive(Default)]
struct Seg {
    /// Vorlage des Zustands (None: Zustand der ganzen Kette, pre) und der Wurzel (None: root)
    pre_slot: Option<usize>,
    root_slot: Option<usize>,
    loops: Vec<usize>,
    /// Schleifen in der Wurzel (ab 2 werden die Quellen vorher gebunden)
    roots: u32,
    /// M45: Zustand der rechten Seiten von zip in diesem Abschnitt
    zip_pre: Vec<Stmt>,
}

/// M45: Quelle der rechten Seite von zip. Art: `r` Seq::range (Zähler idx, Grenzen hi, st, top),
/// `v`/`p` Index idx über z (Element geliehen bzw. als Grundwert kopiert), `g` Index über den
/// Vektor chars aus z.chars(), `c` Cursor idx über z (R-13.9); pos: Stelle des angenommenen
/// Elements (nur mit Stufen, wenn das Element geliehen ist)
#[derive(Default)]
struct ZipSrc {
    kind: char,
    z: String,
    chars: String,
    idx: String,
    pos: String,
    hi: String,
    st: String,
    top: String,
}

/// M46: Teil eines Elements, das an einer Stelle der Quelle liegt (statt als Kopie abgelegt):
/// Name des Teils, Variable der Stelle, gebundene Quelle `$seqzN`, Art (`v` Index, `c` Cursor)
#[derive(Clone)]
struct PosPart {
    part: String,
    pos: String,
    z: String,
    kind: char,
}

/// M46: Schleife über die gebundene Quelle `z` vor einer sammelnden Stufe; pos: mit Stelle
/// `idx` (Index bzw. Cursor), sonst gewöhnlich über `z` (Art nach der Rückmeldung, M41)
#[derive(Clone)]
struct PosLoop {
    z: String,
    idx: String,
    kind: char,
    at: Span,
    pos: bool,
    /// M47: `seqFrom(k)`: Schlüssel, nach dem Binden der Cursor, bei dem die Schleife beginnt
    from: Option<Expr>,
    start: String,
}

/// M46: Puffer eines Teils: Werte oder (pos) Stellen in der Quelle z der Art kind
struct BufPart {
    buf: String,
    pos: Option<(String, char)>,
}

/// M46: Ausschnitte für chunked und windowed: Vektor z der Länge len, Größe sz, Schritt st
struct Slices {
    z: String,
    len: String,
    sz: String,
    st: String,
    chunked: bool,
}

/// M46: Quelle des Abschnitts nach einer sammelnden Stufe: count Elemente, die pop() aus den
/// Puffern der Teile in der neuen Reihenfolge liefert, bzw. count Ausschnitte
struct BufSrc {
    count: String,
    parts: Vec<BufPart>,
    slices: Option<Slices>,
}

/// Platzhalter einer Vorlage (Desugar::marker): Art und Nummer
fn marker_of(s: &Stmt) -> Option<(char, usize)> {
    let StmtKind::Expr(ExprStmt::Void(e)) = &s.kind else { return None };
    let ExprKind::Name(i) = &e.kind else { return None };
    let rest = i.name.strip_prefix("$slot")?;
    let mut cs = rest.chars();
    let k = cs.next()?;
    Some((k, cs.as_str().parse().ok()?))
}

/// break, das die umgebende Schleife verlässt (nicht in switch, innerer Schleife oder Lambda)
fn has_loop_break(s: &Stmt) -> bool {
    match &s.kind {
        StmtKind::Break => true,
        StmtKind::Block(b) => b.stmts.iter().any(has_loop_break),
        StmtKind::If { then, otherwise, .. } => has_loop_break(then) || otherwise.as_ref().is_some_and(|o| has_loop_break(o)),
        StmtKind::Try { body, catches, finally } => {
            body.stmts.iter().any(has_loop_break) || catches.iter().any(|c| c.body.stmts.iter().any(has_loop_break)) || finally.as_ref().is_some_and(|f| f.stmts.iter().any(has_loop_break))
        }
        _ => false,
    }
}

/// Besucher aller Bezeichner, Ausdrücke und Stellen eines Teilbaums
trait Visit {
    fn ident(&mut self, _i: &mut Ident) {}
    /// Name eines Members, eines statischen Members oder eines Musters
    fn member(&mut self, i: &mut Ident) {
        self.ident(i);
    }
    fn expr(&mut self, _e: &mut Expr) {}
    fn span(&mut self, _s: &mut Span) {}
    fn pattern_lit(&mut self, _id: &mut u32, _lit: &Literal, _negative: bool) {}
    /// Ziel einer Zuweisung, von `++` und `--`, `mut`-Argument oder `ref mut`
    fn target(&mut self, _e: &Expr) {}
}

/// Setzt `body` einen Wert, der zur Variable `name` gehört: sie selbst oder ein Element ihres Tupels?
/// Was hinter einem `shared`-Verweis liegt, gehört nicht dazu (R-8.24), also auch nicht die Quelle von
/// `for (mut …)`: Von den kopierbaren Typen (R-5.26) hat nur ein Verweis Elemente, die eine Schleife
/// ändern kann.
pub fn value_written(body: &[Stmt], name: &str) -> bool {
    let mut w = Written { name, hit: false };
    visit_stmts(&mut w, &mut body.to_vec());
    w.hit
}

struct Written<'a> {
    name: &'a str,
    hit: bool,
}

impl Written<'_> {
    fn own_part(&self, e: &Expr) -> bool {
        match &e.kind {
            ExprKind::Name(i) => i.name == self.name,
            ExprKind::Paren(x) => self.own_part(x),
            ExprKind::Tuple(xs) => xs.iter().any(|x| self.own_part(x)),
            ExprKind::Member { object, name, .. } => name.name.starts_with('$') && self.own_part(object),
            _ => false,
        }
    }
}

impl Visit for Written<'_> {
    fn target(&mut self, e: &Expr) {
        self.hit |= self.own_part(e);
    }
}

/// Benennt eine Hilfsvariable um (concat)
struct Rename<'a> {
    from: &'a str,
    to: &'a str,
}

impl Visit for Rename<'_> {
    fn ident(&mut self, i: &mut Ident) {
        if i.name == self.from {
            i.name = self.to.to_string();
        }
    }
}

/// Benennt den Parameter des Lambdas von flatMap in dessen Rumpf um (Namen und Deklarationen)
struct HideParam<'a> {
    from: &'a str,
    to: &'a str,
}

impl Visit for HideParam<'_> {
    fn ident(&mut self, i: &mut Ident) {
        if i.name == self.from {
            i.name = self.to.to_string();
        }
    }
    fn member(&mut self, _i: &mut Ident) {}
}

/// Neue Nummern, Stellen und Literalstellen für eine Kopie
struct Renum<'a> {
    d: &'a mut Desugar,
}

impl Visit for Renum<'_> {
    fn ident(&mut self, i: &mut Ident) {
        i.span = self.d.resynth(i.span);
    }
    fn expr(&mut self, e: &mut Expr) {
        e.span = self.d.resynth(e.span);
        let old = e.id;
        e.id = self.d.id();
        // die Stelle eines Literals hat die Nummer des Literals, bei `-1` die der Negation
        let lit = match &e.kind {
            ExprKind::Literal(l) => Some(l),
            ExprKind::Unary { op: UnaryOp::Neg, expr } => match &expr.kind {
                ExprKind::Literal(l) => Some(l),
                _ => None,
            },
            _ => None,
        };
        if let Some(l) = lit {
            if let Some(ctx) = self.d.lit_ctx.get(&old).copied() {
                self.d.sites.push(LiteralSite { id: e.id, literal: l.clone(), context: ctx });
                self.d.lit_ctx.insert(e.id, ctx);
            }
        }
    }
    fn span(&mut self, s: &mut Span) {
        *s = self.d.resynth(*s);
    }
    fn pattern_lit(&mut self, id: &mut u32, lit: &Literal, negative: bool) {
        *id = self.d.id();
        let ctx = LiteralContext::Pattern { negative };
        self.d.sites.push(LiteralSite { id: *id, literal: lit.clone(), context: ctx });
        self.d.lit_ctx.insert(*id, ctx);
    }
}

fn visit_stmts<V: Visit>(v: &mut V, ss: &mut [Stmt]) {
    for s in ss {
        visit_stmt(v, s);
    }
}

fn visit_block<V: Visit>(v: &mut V, b: &mut Block) {
    v.span(&mut b.span);
    visit_stmts(v, &mut b.stmts);
}

fn visit_local<V: Visit>(v: &mut V, d: &mut LocalVarDecl) {
    v.ident(&mut d.name);
    if let Some(e) = &mut d.init {
        visit_expr(v, e);
    }
}

fn visit_es<V: Visit>(v: &mut V, es: &mut ExprStmt) {
    match es {
        ExprStmt::Assign { target, value, .. } => {
            v.target(target);
            visit_expr(v, target);
            visit_expr(v, value);
        }
        ExprStmt::Expr(e) | ExprStmt::Void(e) => visit_expr(v, e),
    }
}

fn visit_stmt<V: Visit>(v: &mut V, s: &mut Stmt) {
    v.span(&mut s.span);
    match &mut s.kind {
        StmtKind::Block(b) => visit_block(v, b),
        StmtKind::LocalVar(d) => visit_local(v, d),
        StmtKind::Ref { name, init, mutable, .. } => {
            v.ident(name);
            if *mutable {
                v.target(init);
            }
            visit_expr(v, init);
        }
        StmtKind::Tuple(d) => {
            for (_, i) in &mut d.vars {
                v.ident(i);
            }
            visit_expr(v, &mut d.init);
        }
        StmtKind::Expr(es) => visit_es(v, es),
        StmtKind::Discard(e) | StmtKind::Throw(e) => visit_expr(v, e),
        StmtKind::If { cond, then, otherwise } => {
            visit_expr(v, cond);
            visit_stmt(v, then);
            if let Some(o) = otherwise {
                visit_stmt(v, o);
            }
        }
        StmtKind::While { cond, body } => {
            visit_expr(v, cond);
            visit_stmt(v, body);
        }
        StmtKind::DoWhile { body, cond } => {
            visit_stmt(v, body);
            visit_expr(v, cond);
        }
        StmtKind::For { init, cond, update, body } => {
            match init {
                Some(ForInit::Var(d)) => visit_local(v, d),
                Some(ForInit::Tuple(d)) => {
                    for (_, i) in &mut d.vars {
                        v.ident(i);
                    }
                    visit_expr(v, &mut d.init);
                }
                Some(ForInit::Exprs(es)) => {
                    for e in es {
                        visit_es(v, e);
                    }
                }
                None => {}
            }
            if let Some(c) = cond {
                visit_expr(v, c);
            }
            for u in update {
                visit_es(v, u);
            }
            visit_stmt(v, body);
        }
        StmtKind::ForEach { name, iter, body, .. } => {
            v.ident(name);
            visit_expr(v, iter);
            visit_stmt(v, body);
        }
        StmtKind::ForEachParts { parts, iter, body, .. } => {
            for (_, i) in parts {
                v.ident(i);
            }
            visit_expr(v, iter);
            visit_stmt(v, body);
        }
        StmtKind::Switch { subject, cases } => {
            visit_expr(v, subject);
            for c in cases {
                v.span(&mut c.span);
                for p in &mut c.patterns {
                    match p {
                        Pattern::Literal { id, negative, lit } => v.pattern_lit(id, lit, *negative),
                        Pattern::Name { name, bindings } => {
                            match name {
                                PatternName::Simple(i) => v.member(i),
                                PatternName::Static(sr) => {
                                    v.member(&mut sr.member);
                                    v.span(&mut sr.span);
                                }
                            }
                            if let Some(bs) = bindings {
                                for b in bs {
                                    v.ident(b);
                                }
                            }
                        }
                    }
                }
                visit_stmts(v, &mut c.body);
            }
        }
        StmtKind::Return { value, .. } => {
            if let Some(x) = value {
                visit_expr(v, x);
            }
        }
        StmtKind::Break | StmtKind::Continue => {}
        StmtKind::Try { body, catches, finally } => {
            visit_block(v, body);
            for c in catches {
                v.ident(&mut c.name);
                visit_block(v, &mut c.body);
            }
            if let Some(f) = finally {
                visit_block(v, f);
            }
        }
    }
}

fn visit_args<V: Visit>(v: &mut V, args: &mut [Arg]) {
    for a in args {
        if a.borrow_mut {
            v.target(&a.expr);
        }
        visit_expr(v, &mut a.expr);
    }
}

fn visit_expr<V: Visit>(v: &mut V, e: &mut Expr) {
    v.expr(e);
    match &mut e.kind {
        ExprKind::Literal(_) | ExprKind::This | ExprKind::Base => {}
        ExprKind::Name(i) => v.ident(i),
        ExprKind::Static(sr) => {
            v.member(&mut sr.member);
            v.span(&mut sr.span);
        }
        ExprKind::PostInc(x) | ExprKind::PostDec(x) | ExprKind::Unary { op: UnaryOp::PreInc | UnaryOp::PreDec, expr: x } => {
            v.target(x);
            visit_expr(v, x);
        }
        ExprKind::Paren(x) | ExprKind::Copy(x) => visit_expr(v, x),
        ExprKind::Cast { expr, .. } | ExprKind::As { expr, .. } | ExprKind::Unary { expr, .. } => visit_expr(v, expr),
        ExprKind::Tuple(xs) | ExprKind::Array(xs) => {
            for x in xs {
                visit_expr(v, x);
            }
        }
        ExprKind::New { args, .. } => visit_args(v, args),
        ExprKind::Lambda { params, body, .. } => {
            for p in params {
                v.ident(&mut p.name);
            }
            match body {
                LambdaBody::Expr(x) => visit_expr(v, x),
                LambdaBody::Block(b) => visit_block(v, b),
            }
        }
        ExprKind::Binary { left, right, .. } | ExprKind::Coalesce { left, right } => {
            visit_expr(v, left);
            visit_expr(v, right);
        }
        ExprKind::Conditional { cond, then, otherwise } => {
            visit_expr(v, cond);
            visit_expr(v, then);
            visit_expr(v, otherwise);
        }
        ExprKind::Member { object, name, .. } => {
            visit_expr(v, object);
            v.member(name);
        }
        ExprKind::Call { callee, args, .. } => {
            visit_expr(v, callee);
            visit_args(v, args);
        }
        ExprKind::Index { object, index, .. } => {
            visit_expr(v, object);
            visit_expr(v, index);
        }
        ExprKind::Slice { object, from, to, .. } => {
            visit_expr(v, object);
            if let Some(f) = from {
                visit_expr(v, f);
            }
            if let Some(t) = to {
                visit_expr(v, t);
            }
        }
    }
}
