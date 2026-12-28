//! Werte der statischen Konstanten (R-7.3): Die Prüfung rechnet jeden Initialisierer aus, mit den
//! Typen und Regeln aus Kapitel 4 und so, wie es der Debugmodus täte. Ein Programmfehler darin
//! (Überlauf, Division durch 0, Schiebeweite, `cast`, Index) und eine Konstante, die von sich selbst
//! abhängt, fallen so beim Übersetzen auf und nicht erst beim ersten Lesen. Gleichwertig zu
//! `Consts.cres` in cres-compiler/front/src/compiler/sema.
//!
//! Wo ein Ausdruck gegen eine andere Regel verstößt, ist sein Wert unbekannt: Den Fehler meldet die
//! Prüfung des Initialisierers, hier gibt es keine Folgemeldung.

use crate::body::unescape;
use crate::defs::{const_int_op, const_shift, DefKind, Program};
use crate::ty::*;
use cres_syntax::ast::{self, BinaryOp as B, ClassMember, ExprKind as E, Literal, Primitive as P, TopDecl, UnaryOp as U};
use cres_syntax::Span;
use std::cmp::Ordering;
use std::collections::hash_map::Entry;
use std::collections::HashMap;
use std::rc::Rc;

/// Längster String, den die Auswertung baut: Aus wenigen Konstanten wächst durch `A + A` sonst
/// beliebig viel Text
const LONGEST: usize = 1 << 20;

#[derive(Debug, Clone)]
enum Val {
    Unknown,
    /// Ganzzahl oder `byte`
    Int(i128),
    /// `f32` oder `f64`; ein `f32` steht exakt als `f64` da
    Float(f64),
    Bool(bool),
    Char(char),
    Str(Rc<str>),
    Null,
    /// Nummer der Variante eines Enums ohne Daten
    Enum(usize),
    /// Elemente eines Tupels, eines Arrays, eines Vektors oder eines Bereichs
    List(Rc<Vec<Value>>),
}

/// Wert mit seinem statischen Typ; `Ty::Error`: nicht bestimmt
#[derive(Debug, Clone)]
struct Value {
    ty: Ty,
    val: Val,
}

impl Value {
    fn new(ty: Ty, val: Val) -> Value {
        Value { ty, val }
    }

    fn prim(p: P, val: Val) -> Value {
        Value { ty: Ty::Prim(p), val }
    }

    fn unknown() -> Value {
        Value { ty: Ty::Error, val: Val::Unknown }
    }
}

/// Programmfehler: Typ des Ausdrucks, die Regel dahinter und was geschah
struct Fail(Ty, &'static str, String);

struct Const {
    def: DefId,
    name: String,
    at: Span,
    ty: Ty,
    init: Rc<ast::Expr>,
    /// Konstanten, die der Initialisierer nennt
    deps: Vec<usize>,
}

struct Consts<'a> {
    p: &'a mut Program,
    all: Vec<Const>,
    index: HashMap<(DefId, String), usize>,
    vals: Vec<Option<Value>>,
    /// wird gerade ausgerechnet
    busy: Vec<bool>,
    /// > 0 in einem Zweig, der nicht ausgewertet wird: nur der Typ zählt
    quiet: u32,
    found: Vec<(usize, Span, Vec<&'static str>, String)>,
}

impl Program {
    /// Prüft die Werte aller statischen Konstanten außerhalb der Standardbibliothek (R-7.3).
    pub(crate) fn check_consts(&mut self) {
        let mut c = Consts { p: self, all: Vec::new(), index: HashMap::new(), vals: Vec::new(), busy: Vec::new(), quiet: 0, found: Vec::new() };
        c.collect();
        c.loops();
        for i in 0..c.all.len() {
            if !c.std(c.all[i].def) {
                c.value(i);
            }
        }
        for (file, span, also, msg) in std::mem::take(&mut c.found) {
            self.error_also(file, span, "R-7.3", also, msg);
        }
    }
}

impl Consts<'_> {
    fn std(&self, def: DefId) -> bool {
        self.p.is_std_file(self.p.defs[def].file)
    }

    fn collect(&mut self) {
        for def in 0..self.p.defs.len() {
            let members = match self.p.decl(def) {
                TopDecl::Class(c) => c.members,
                TopDecl::Mixin(m) => m.members,
                _ => continue,
            };
            for m in members {
                let ClassMember::Field(f) = m else { continue };
                let Some(init) = f.init.filter(|_| f.is_static) else { continue };
                let key = (def, f.name.name.clone());
                let ty = self.p.defs[def].fields.iter().find(|x| x.name == f.name.name).map(|x| x.ty.clone());
                // Ein zweites Feld dieses Namens ist schon ein Fehler
                if let (Some(ty), Entry::Vacant(v)) = (ty, self.index.entry(key)) {
                    v.insert(self.all.len());
                    self.all.push(Const { def, name: f.name.name, at: f.name.span, ty, init: Rc::new(init), deps: Vec::new() });
                }
            }
        }
        self.vals = vec![None; self.all.len()];
        self.busy = vec![false; self.all.len()];
        for i in 0..self.all.len() {
            let (def, init) = (self.all[i].def, Rc::clone(&self.all[i].init));
            let mut deps = Vec::new();
            self.named(def, &init, &mut deps);
            self.all[i].deps = deps;
        }
    }

    /// Statische Konstante, die `name` in der Klasse `def` oder einem Obertyp nennt
    fn field(&self, def: DefId, name: &str) -> Option<usize> {
        let t = Ty::Named(def, self.p.defs[def].tparams.iter().map(|&p| Ty::Param(p)).collect());
        let (_, owner) = self.p.field_of(&t, name)?;
        self.index.get(&(owner, name.to_string())).copied()
    }

    /// Klasse oder Enum vor `::`
    fn owner(&mut self, def: DefId, sr: &ast::StaticRef) -> Option<DefId> {
        let ast::StaticOwner::Named(tn) = &sr.owner else { return None };
        match self.p.owner_quietly(def, tn, sr.span) {
            Ty::Named(d, _) => Some(d),
            _ => None,
        }
    }

    /// Alle Konstanten, die `e` nennt, auch in einem Zweig, der nicht ausgewertet wird
    fn named(&mut self, def: DefId, e: &ast::Expr, out: &mut Vec<usize>) {
        match &e.kind {
            E::Name(n) => out.extend(self.field(def, &n.name)),
            E::Static(sr) => {
                if let Some(d) = self.owner(def, sr) {
                    out.extend(self.field(d, &sr.member.name));
                }
            }
            E::Paren(x) | E::Copy(x) | E::Cast { expr: x, .. } | E::Unary { expr: x, .. } | E::As { expr: x, .. } | E::Member { object: x, .. } => {
                self.named(def, x, out)
            }
            E::Tuple(xs) | E::Array(xs) => xs.iter().for_each(|x| self.named(def, x, out)),
            E::Binary { left: a, right: b, .. } | E::Coalesce { left: a, right: b } | E::Index { object: a, index: b, .. } => {
                self.named(def, a, out);
                self.named(def, b, out);
            }
            E::Conditional { cond, then, otherwise } => {
                self.named(def, cond, out);
                self.named(def, then, out);
                self.named(def, otherwise, out);
            }
            E::Slice { object, from, to, .. } => {
                self.named(def, object, out);
                from.iter().chain(to).for_each(|x| self.named(def, x, out));
            }
            _ => {}
        }
    }

    /// Kürzester Weg von `i` über die genannten Konstanten zurück zu `i`, ohne die Enden
    fn way_back(&self, i: usize) -> Option<Vec<usize>> {
        let mut from: HashMap<usize, usize> = HashMap::new();
        let mut queue = vec![i];
        let mut at = 0;
        while at < queue.len() {
            let x = queue[at];
            at += 1;
            for &d in &self.all[x].deps {
                if d == i {
                    let mut way = Vec::new();
                    let mut y = x;
                    while y != i {
                        way.push(y);
                        y = from[&y];
                    }
                    way.reverse();
                    return Some(way);
                }
                if let Entry::Vacant(v) = from.entry(d) {
                    v.insert(x);
                    queue.push(d);
                }
            }
        }
        None
    }

    /// Konstanten, die von sich selbst abhängen: je Kreis eine Meldung, an der Konstante, die zuerst
    /// deklariert ist
    fn loops(&mut self) {
        let mut done = vec![false; self.all.len()];
        for i in 0..self.all.len() {
            if done[i] || self.all[i].deps.is_empty() || self.std(self.all[i].def) {
                continue;
            }
            let Some(way) = self.way_back(i) else { continue };
            way.iter().for_each(|&x| done[x] = true);
            let shown = |x: usize| format!("{}::{}", self.p.defs[self.all[x].def].name, self.all[x].name);
            let mut msg = format!("The value of the static constant {} depends on itself", shown(i));
            if !way.is_empty() {
                msg += &format!(" (through {})", way.iter().map(|&x| shown(x)).collect::<Vec<_>>().join(", "));
            }
            self.found.push((self.p.defs[self.all[i].def].file, self.all[i].at, vec!["R-12.8"], msg));
        }
    }

    fn value(&mut self, i: usize) -> Value {
        if let Some(v) = &self.vals[i] {
            return v.clone();
        }
        if self.busy[i] {
            return Value::unknown();
        }
        self.busy[i] = true;
        // Was eine Konstante falsch macht, zählt auch, wenn sie hier in einem Zweig steht, der nicht
        // ausgewertet wird
        let quiet = std::mem::replace(&mut self.quiet, 0);
        let (def, ty, init) = (self.all[i].def, self.all[i].ty.clone(), Rc::clone(&self.all[i].init));
        let v = fit(self.eval(def, &init, Some(&ty)), &ty);
        self.quiet = quiet;
        self.busy[i] = false;
        self.vals[i] = Some(v.clone());
        v
    }

    /// Wert von `e` in der Klasse `def`; `want`: der Typ, den der Kontext verlangt (R-4.7)
    fn eval(&mut self, def: DefId, e: &ast::Expr, want: Option<&Ty>) -> Value {
        self.node(def, e, want).unwrap_or_else(|Fail(ty, rule, text)| {
            if self.quiet == 0 && !self.std(def) {
                let msg = format!("The value of a static constant is computed at compile time: {text}");
                self.found.push((self.p.defs[def].file, e.span, vec![rule], msg));
            }
            Value::new(ty, Val::Unknown)
        })
    }

    /// Zweig von `?:` oder `??`: Der nicht gewählte trägt nur seinen Typ bei
    fn branch(&mut self, def: DefId, e: &ast::Expr, want: Option<&Ty>, taken: bool) -> Value {
        self.quiet += u32::from(!taken);
        let v = self.eval(def, e, want);
        self.quiet -= u32::from(!taken);
        v
    }

    fn node(&mut self, def: DefId, e: &ast::Expr, want: Option<&Ty>) -> Result<Value, Fail> {
        Ok(match &e.kind {
            E::Paren(x) => self.eval(def, x, want),
            E::Copy(x) => self.eval(def, x, None),
            E::Literal(l) => literal(l, false, want),
            E::Unary { op, expr } => match (op, &expr.kind) {
                (U::Neg, E::Literal(l @ (Literal::Int(_) | Literal::Float(_)))) => literal(l, true, want),
                _ => unary(*op, self.eval(def, expr, want))?,
            },
            E::Name(n) => match self.field(def, &n.name) {
                Some(i) => self.value(i),
                None => Value::unknown(),
            },
            E::Static(sr) => match &sr.owner {
                ast::StaticOwner::Primitive(p) => limit(*p, &sr.member.name),
                ast::StaticOwner::Named(_) => {
                    let Some(d) = self.owner(def, sr) else { return Ok(Value::unknown()) };
                    let name = &sr.member.name;
                    if self.p.defs[d].kind == DefKind::Enum {
                        match self.p.defs[d].variants.iter().position(|v| v.name == *name && v.fields.is_empty()) {
                            Some(i) => Value::new(Ty::Named(d, Vec::new()), Val::Enum(i)),
                            None => Value::unknown(),
                        }
                    } else {
                        match self.field(d, name) {
                            Some(i) => self.value(i),
                            None => Value::unknown(),
                        }
                    }
                }
            },
            E::Binary { op: op @ (B::And | B::Or), left, right } => match self.eval(def, left, None).val {
                Val::Bool(a) if a == (*op == B::And) => self.eval(def, right, None),
                v => Value::prim(P::Bool, v),
            },
            E::Binary { op: op @ (B::Shl | B::Shr), left, right } => {
                let a = self.eval(def, left, None);
                let b = self.eval(def, right, Some(&Ty::Prim(P::I32)));
                let Some(p) = a.ty.prim() else { return Ok(Value::unknown()) };
                let val = match (a.val, b.val) {
                    (Val::Int(x), Val::Int(y)) => {
                        let (_, v) = const_shift(*op, (whole(p), Ok(x)), (P::I32, Ok(y)));
                        Val::Int(v.map_err(|text| Fail(Ty::Prim(p), "R-4.16", text))?)
                    }
                    _ => Val::Unknown,
                };
                Value::prim(p, val)
            }
            E::Binary { op, left, right } => {
                let (a, b) = self.operands(def, left, right);
                binary(*op, a, b)?
            }
            E::Conditional { cond, then, otherwise } => {
                let pick = match self.eval(def, cond, None).val {
                    Val::Bool(b) => Some(b),
                    _ => None,
                };
                let a = self.branch(def, then, want, pick == Some(true));
                let b = self.branch(def, otherwise, want, pick == Some(false));
                let ty = join(&a.ty, &b.ty);
                match pick {
                    Some(yes) => fit(if yes { a } else { b }, &ty),
                    None => Value::new(ty, Val::Unknown),
                }
            }
            E::Coalesce { left, right } => {
                let a = self.eval(def, left, want);
                let inner = match a.ty.unformed() {
                    Ty::Nullable(x) => (**x).clone(),
                    t => t.clone(),
                };
                // R-6.18: Bei Zahlen gibt der Typ links den Kontext und den Typ des Ganzen vor
                let numeric = inner.is_numeric();
                let ctx = if numeric { &inner } else { want.unwrap_or(&inner) };
                let b = self.branch(def, right, Some(ctx), matches!(a.val, Val::Null));
                let ty = if numeric { over(&b.ty, &inner) } else { join(&inner, &b.ty) };
                match a.val {
                    Val::Null => fit(b, &ty),
                    _ => fit(a, &ty),
                }
            }
            E::Cast { ty, expr } => {
                let v = self.eval(def, expr, None);
                let t = self.p.type_quietly(def, ty);
                self.cast(v, t.unformed())?
            }
            E::Tuple(xs) => {
                let ts = match want.map(Ty::core) {
                    Some(Ty::Tuple(ts)) if ts.len() == xs.len() => Some(ts.clone()),
                    _ => None,
                };
                let mut items = Vec::new();
                for (i, x) in xs.iter().enumerate() {
                    let t = ts.as_ref().map(|t| &t[i]);
                    let v = self.eval(def, x, t);
                    items.push(match t {
                        Some(t) => fit(v, t),
                        None => v,
                    });
                }
                Value::new(Ty::Tuple(items.iter().map(|v| v.ty.clone()).collect()), Val::List(Rc::new(items)))
            }
            E::Array(xs) => {
                let whole = want.map(Ty::core).filter(|t| matches!(t, Ty::Vector(_) | Ty::Array(..)));
                let mut el = whole.map(|t| element(t).clone());
                let mut items = Vec::new();
                for x in xs {
                    let v = self.eval(def, x, el.as_ref());
                    // Ohne Kontext gibt das erste Element den Typ vor (R-4.32)
                    let t = el.get_or_insert_with(|| v.ty.clone());
                    items.push(fit(v, t));
                }
                let ty = whole.cloned().unwrap_or_else(|| Ty::Vector(Box::new(el.unwrap_or(Ty::Error))));
                Value::new(ty, Val::List(Rc::new(items)))
            }
            E::Index { object, index, cont } => {
                let v = self.eval(def, object, None);
                let mut ty = element(behind(&v.ty, *cont)).clone();
                if *cont {
                    ty = ty.nullable();
                    if matches!(v.val, Val::Null) {
                        return Ok(Value::new(ty, Val::Null));
                    }
                }
                let i = self.eval(def, index, Some(&Ty::Prim(P::I64)));
                let val = match (v.val, i.val) {
                    (Val::List(xs), Val::Int(i)) => xs[at(i, xs.len(), &ty)?].val.clone(),
                    (Val::Str(s), Val::Int(i)) => {
                        let k = at(i, s.chars().count(), &ty)?;
                        s.chars().nth(k).map_or(Val::Unknown, Val::Char)
                    }
                    _ => Val::Unknown,
                };
                Value::new(ty, val)
            }
            E::Slice { object, from, to, cont } => {
                let v = self.eval(def, object, None);
                let mut ty = match behind(&v.ty, *cont) {
                    Ty::Vector(t) | Ty::Array(t, _) | Ty::Slice(t) => Ty::Slice(t.clone()),
                    _ => return Ok(Value::unknown()),
                };
                if *cont {
                    ty = ty.nullable();
                    if matches!(v.val, Val::Null) {
                        return Ok(Value::new(ty, Val::Null));
                    }
                }
                let i64t = Ty::Prim(P::I64);
                let a = from.as_ref().map(|x| self.eval(def, x, Some(&i64t)).val);
                let b = to.as_ref().map(|x| self.eval(def, x, Some(&i64t)).val);
                let Val::List(xs) = v.val else { return Ok(Value::new(ty, Val::Unknown)) };
                let len = xs.len() as i128;
                let val = match (a.unwrap_or(Val::Int(0)), b.unwrap_or(Val::Int(len))) {
                    (Val::Int(a), Val::Int(b)) if 0 <= a && a <= b && b <= len => Val::List(Rc::new(xs[a as usize..b as usize].to_vec())),
                    (Val::Int(a), Val::Int(b)) => {
                        return Err(Fail(ty, "R-8.7", format!("the range {a}..{b} is outside 0..{len}")));
                    }
                    _ => Val::Unknown,
                };
                Value::new(ty, val)
            }
            E::Member { object, name, safe, .. } => {
                let v = self.eval(def, object, None);
                let (ty, val) = member(behind(&v.ty, *safe), &v.val, &name.name);
                if *safe {
                    Value::new(ty.nullable(), if matches!(v.val, Val::Null) { Val::Null } else { val })
                } else {
                    Value::new(ty, val)
                }
            }
            _ => Value::unknown(),
        })
    }

    /// Beide Operanden; ein Literal übernimmt den Typ des anderen (R-4.7), ein Tupel-Literal dessen
    /// Elementtypen (R-4.50)
    fn operands(&mut self, def: DefId, l: &ast::Expr, r: &ast::Expr) -> (Value, Value) {
        let (lt, rt) = (matches!(l.kind, E::Tuple(_)), matches!(r.kind, E::Tuple(_)));
        let ll = number(l) || (lt && !rt);
        let rl = number(r) || (rt && !lt);
        let ctx = |t: &Ty, tuple: bool| t.is_numeric() || (tuple && matches!(t.core(), Ty::Tuple(_)));
        if ll && !rl {
            let b = self.eval(def, r, None);
            let a = self.eval(def, l, Some(&b.ty).filter(|t| ctx(t, lt)));
            return (a, b);
        }
        let a = self.eval(def, l, None);
        let b = self.eval(def, r, Some(&a.ty).filter(|t| !ll && rl && ctx(t, rt)));
        (a, b)
    }

    /// `cast` (R-4.4, R-4.5, R-4.8 bis R-4.11, R-4.27)
    fn cast(&self, v: Value, t: &Ty) -> Result<Value, Fail> {
        let p = match t {
            Ty::Prim(p) => *p,
            Ty::Named(d, _) if self.p.defs[*d].kind == DefKind::Enum => {
                let Val::Int(n) = v.val else { return Ok(Value::new(t.clone(), Val::Unknown)) };
                let of = |i: usize| self.p.defs[*d].variants[i].value.map_or(i as i128, i128::from);
                return match (0..self.p.defs[*d].variants.len()).find(|&i| of(i) == n) {
                    Some(i) => Ok(Value::new(t.clone(), Val::Enum(i))),
                    None => Err(Fail(t.clone(), "R-4.27", format!("{n} is not a value of {}", self.p.defs[*d].name))),
                };
            }
            _ => return Ok(Value::unknown()),
        };
        let int = |n: i128| ranged(n, p, "R-4.9").map(Val::Int);
        let val = match (&v.val, v.ty.unformed()) {
            (Val::Enum(i), Ty::Named(d, _)) if is_integer(p) => int(self.p.defs[*d].variants[*i].value.map_or(*i as i128, i128::from))?,
            (val, Ty::Prim(q)) if *q == p => val.clone(),
            (Val::Char(c), _) if is_integer(p) => int(i128::from(u32::from(*c)))?,
            (Val::Int(n), _) if p == P::Char => match u32::try_from(*n).ok().and_then(char::from_u32) {
                Some(c) => Val::Char(c),
                None => return Err(Fail(t.clone(), "R-4.4", format!("{n} is not a Unicode character"))),
            },
            (Val::Int(n), Ty::Prim(P::Ui8)) if p == P::Byte => Val::Int(*n),
            (Val::Int(n), _) if is_integer(p) => int(*n)?,
            (Val::Int(n), _) if is_float(p) => Val::Float(rounded(*n, p)),
            (Val::Float(x), _) if is_float(p) => Val::Float(if p == P::F32 { f64::from(*x as f32) } else { *x }),
            (Val::Float(x), _) if is_integer(p) => {
                let (lo, hi) = int_range(p).unwrap_or((0, 0));
                let x = x.trunc();
                // Beide Grenzen sind Zweierpotenzen und als f64 exakt
                if x.is_nan() || x < lo as f64 || x >= (hi + 1) as f64 {
                    return Err(Fail(t.clone(), "R-4.10", format!("the number is outside the range of {}", prim_name(p))));
                }
                Val::Int(x as i128)
            }
            _ => Val::Unknown,
        };
        Ok(Value::new(t.clone(), val))
    }
}

/// Zahlliteral, auch mit Minus oder in Klammern
fn number(e: &ast::Expr) -> bool {
    match &e.kind {
        E::Paren(x) => number(x),
        E::Literal(Literal::Int(_) | Literal::Float(_)) => true,
        E::Unary { op: U::Neg, expr } => matches!(expr.kind, E::Literal(Literal::Int(_) | Literal::Float(_))),
        _ => false,
    }
}

/// `byte` rechnet wie `ui8` (R-4.5, R-4.16)
fn whole(p: P) -> P {
    if p == P::Byte {
        P::Ui8
    } else {
        p
    }
}

/// Elementtyp von Array, Vektor, Bereich und String
fn element(t: &Ty) -> &Ty {
    match t {
        Ty::Vector(t) | Ty::Array(t, _) | Ty::Slice(t) => t,
        Ty::Prim(P::String) => &Ty::Prim(P::Char),
        _ => &Ty::Error,
    }
}

/// Typ und Wert von `length`, `byteLength` und `t.i`
fn member(t: &Ty, val: &Val, name: &str) -> (Ty, Val) {
    let count = |n: Option<usize>| (Ty::Prim(P::I64), n.map_or(Val::Unknown, |n| Val::Int(n as i128)));
    match (t, name) {
        (Ty::Prim(P::String), "length" | "byteLength") => count(match val {
            Val::Str(s) => Some(if name == "length" { s.chars().count() } else { s.len() }),
            _ => None,
        }),
        (Ty::Vector(_) | Ty::Array(..) | Ty::Slice(_), "length") => count(match val {
            Val::List(xs) => Some(xs.len()),
            _ => None,
        }),
        (Ty::Tuple(ts), _) => match name.strip_prefix('$').and_then(|n| n.parse::<usize>().ok()) {
            Some(i) if i < ts.len() => match val {
                Val::List(xs) => (ts[i].clone(), xs[i].val.clone()),
                _ => (ts[i].clone(), Val::Unknown),
            },
            _ => (Ty::Error, Val::Unknown),
        },
        _ => (Ty::Error, Val::Unknown),
    }
}

/// Typ einer Auswahl (R-8.9); `Ty::Error`, wo er hier nicht feststeht
fn join(a: &Ty, b: &Ty) -> Ty {
    match (a, b) {
        (Ty::Error, _) | (_, Ty::Error) => Ty::Error,
        (Ty::Null, t) | (t, Ty::Null) => t.clone().nullable(),
        _ if a == b => a.clone(),
        _ => match (a.prim(), b.prim()) {
            (Some(x), Some(y)) if is_numeric(x) && is_numeric(y) => common_numeric(x, y).map_or(Ty::Error, Ty::Prim),
            _ if stores(a, b) => b.clone(),
            _ if stores(b, a) => a.clone(),
            _ => Ty::Error,
        },
    }
}

/// Typ von `a ?? b` mit einer Zahl vom Typ `inner` links und `t` rechts (R-6.18)
fn over(t: &Ty, inner: &Ty) -> Ty {
    let nullable = inner.clone().nullable();
    if stores(t, inner) {
        inner.clone()
    } else if stores(t, &nullable) {
        nullable
    } else {
        Ty::Error
    }
}

/// Lässt sich ein Wert vom Typ `a` als `b` speichern: gleich, eine größere Zahl oder ein `?` mehr?
fn stores(a: &Ty, b: &Ty) -> bool {
    match (a.unformed(), b.unformed()) {
        (Ty::Null, b) => matches!(b, Ty::Nullable(_)),
        (Ty::Nullable(a), Ty::Nullable(b)) => a.unformed() == b.unformed(),
        (a, Ty::Nullable(b)) => stores(a, b),
        (Ty::Prim(p), Ty::Prim(q)) => p == q || auto_converts(*p, *q),
        (a, b) => a == b,
    }
}

/// Wert im Typ, in den er gespeichert wird (R-4.6)
fn fit(v: Value, t: &Ty) -> Value {
    if v.ty == *t {
        return v;
    }
    let val = match (v.val, t.core()) {
        (Val::Null, _) if !matches!(t.unformed(), Ty::Nullable(_)) => Val::Unknown,
        (Val::Int(x), Ty::Prim(q)) => match v.ty.core() {
            Ty::Prim(p) if p == q => Val::Int(x),
            Ty::Prim(p) if auto_converts(*p, *q) => {
                if is_float(*q) {
                    Val::Float(rounded(x, *q))
                } else {
                    Val::Int(x)
                }
            }
            _ => Val::Unknown,
        },
        (Val::Float(x), Ty::Prim(q)) => match v.ty.core() {
            Ty::Prim(p) if p == q || auto_converts(*p, *q) => Val::Float(x),
            _ => Val::Unknown,
        },
        (Val::List(xs), Ty::Vector(e) | Ty::Array(e, _) | Ty::Slice(e)) => Val::List(Rc::new(xs.iter().map(|x| fit(x.clone(), e)).collect())),
        (Val::List(xs), Ty::Tuple(ts)) if ts.len() == xs.len() => Val::List(Rc::new(xs.iter().zip(ts).map(|(x, t)| fit(x.clone(), t)).collect())),
        (Val::Int(_) | Val::Float(_) | Val::List(_), _) => Val::Unknown,
        (val, _) => val,
    };
    Value::new(t.clone(), val)
}

/// Ganzzahl als Gleitkommazahl des Typs `p`, einmal gerundet (R-4.11)
fn rounded(x: i128, p: P) -> f64 {
    if p == P::F32 {
        f64::from(x as f32)
    } else {
        x as f64
    }
}

fn literal(l: &Literal, neg: bool, want: Option<&Ty>) -> Value {
    let target = want.and_then(|t| t.core().prim()).filter(|&p| is_numeric(p));
    let float = |digits: &str, p: P| {
        // -0 ist als Ganzzahlliteral +0 (R-4.7)
        let sign = if neg && digits != "0" { "-" } else { "" };
        let text = format!("{sign}{}", digits.replace('_', ""));
        let v = if p == P::F32 { text.parse::<f32>().ok().map(f64::from) } else { text.parse::<f64>().ok() };
        Value::prim(p, v.filter(|v| v.is_finite()).map_or(Val::Unknown, Val::Float))
    };
    match l {
        Literal::Int(t) => match (target, int_value(t)) {
            (Some(p), _) if is_float(p) => float(&int_decimal(t).unwrap_or_default(), p),
            (_, None) => Value::unknown(),
            (_, Some(v)) if v > i128::from(u64::MAX) => Value::unknown(),
            (p, Some(v)) => {
                let v = if neg { -v } else { v };
                let p = p.unwrap_or_else(|| default_int(v));
                let known = int_fits(v, p) && !(neg && is_unsigned(p));
                Value::prim(p, if known { Val::Int(v) } else { Val::Unknown })
            }
        },
        Literal::Float(_) if target.is_some_and(is_integer) => Value::unknown(),
        Literal::Float(t) => float(t, target.unwrap_or(P::F64)),
        Literal::Str(t) => Value::prim(P::String, Val::Str(unescape(t).into())),
        Literal::Char(t) => Value::prim(P::Char, unescape(t).chars().next().map_or(Val::Unknown, Val::Char)),
        Literal::Bool(b) => Value::prim(P::Bool, Val::Bool(*b)),
        Literal::Null => Value::new(Ty::Null, Val::Null),
    }
}

/// `T::MIN`, `T::MAX` und die Konstanten der Gleitkommatypen (R-13.11, R-13.101)
fn limit(p: P, name: &str) -> Value {
    if let Some((lo, hi)) = int_range(p) {
        return match name {
            "MIN" => Value::prim(p, Val::Int(lo)),
            "MAX" => Value::prim(p, Val::Int(hi)),
            _ => Value::unknown(),
        };
    }
    if !is_float(p) {
        return Value::unknown();
    }
    let single = p == P::F32;
    let max = if single { f64::from(f32::MAX) } else { f64::MAX };
    let v = match name {
        "MIN" => -max,
        "MAX" => max,
        "NAN" => f64::NAN,
        "INFINITY" => f64::INFINITY,
        "NEGATIVE_INFINITY" => f64::NEG_INFINITY,
        "EPSILON" if single => f64::from(f32::EPSILON),
        "EPSILON" => f64::EPSILON,
        _ => return Value::unknown(),
    };
    Value::prim(p, Val::Float(v))
}

/// Ganzzahl im Bereich von `p`
fn ranged(n: i128, p: P, rule: &'static str) -> Result<i128, Fail> {
    if int_fits(n, p) {
        return Ok(n);
    }
    Err(Fail(Ty::Prim(p), rule, format!("{n} is outside the range of {}", prim_name(p))))
}

fn unary(op: U, v: Value) -> Result<Value, Fail> {
    let Some(p) = v.ty.prim() else { return Ok(Value::unknown()) };
    let val = match (op, v.val) {
        (U::Not, Val::Bool(b)) => Val::Bool(!b),
        (U::Neg, Val::Float(x)) => Val::Float(-x),
        (U::Neg, Val::Int(x)) if is_integer(p) && !is_unsigned(p) => Val::Int(ranged(-x, p, "R-4.14")?),
        (U::BitNot, Val::Int(x)) => match int_range(whole(p)) {
            Some((0, hi)) => Val::Int(hi - x),
            _ => Val::Int(!x),
        },
        _ => Val::Unknown,
    };
    Ok(Value::prim(p, val))
}

fn binary(op: B, a: Value, b: Value) -> Result<Value, Fail> {
    if matches!(op, B::Eq | B::Ne | B::Lt | B::Gt | B::Le | B::Ge) {
        // Zahlen vergleicht jeder Operator nach IEEE (R-4.17). In einem Tupel gilt das nur für `==`
        // und `!=`; `<`, `<=`, `>` und `>=` folgen `compareTo` der Elemente (R-4.50)
        let total = !matches!(op, B::Eq | B::Ne) && matches!(a.ty.core(), Ty::Tuple(_));
        let val = compare(&a, &b, total).map_or(Val::Unknown, |o| Val::Bool(match op {
            B::Eq => o == Some(Ordering::Equal),
            B::Ne => o != Some(Ordering::Equal),
            B::Lt => o == Some(Ordering::Less),
            B::Gt => o == Some(Ordering::Greater),
            B::Le => matches!(o, Some(Ordering::Less | Ordering::Equal)),
            _ => matches!(o, Some(Ordering::Greater | Ordering::Equal)),
        }));
        return Ok(Value::prim(P::Bool, val));
    }
    let (Some(p), Some(q)) = (a.ty.prim(), b.ty.prim()) else { return Ok(Value::unknown()) };
    if p == P::String && q == P::String && op == B::Add {
        let val = match (a.val, b.val) {
            (Val::Str(x), Val::Str(y)) if x.len() + y.len() <= LONGEST => Val::Str(format!("{x}{y}").into()),
            _ => Val::Unknown,
        };
        return Ok(Value::prim(p, val));
    }
    let bits = matches!(op, B::BitAnd | B::BitOr | B::BitXor);
    let t = if p == P::Byte && q == P::Byte && bits {
        p
    } else {
        match common_numeric(p, q) {
            Some(t) if is_numeric(p) && is_numeric(q) && !(bits && is_float(t)) => t,
            _ => return Ok(Value::unknown()),
        }
    };
    let val = match (&a.val, &b.val) {
        (Val::Int(x), Val::Int(y)) if !is_float(t) => {
            let rule = if matches!(op, B::Div | B::Rem) && *y == 0 { "R-4.15" } else { "R-4.14" };
            match const_int_op(op, (whole(t), Ok(*x)), (whole(t), Ok(*y))) {
                Some((_, v)) => Val::Int(v.map_err(|text| Fail(Ty::Prim(t), rule, text))?),
                None => Val::Unknown,
            }
        }
        _ => match (as_float(&a.val, t), as_float(&b.val, t)) {
            (Some(x), Some(y)) => float_op(op, t, x, y).map_or(Val::Unknown, Val::Float),
            _ => Val::Unknown,
        },
    };
    Ok(Value::prim(t, val))
}

fn as_float(v: &Val, t: P) -> Option<f64> {
    match v {
        Val::Int(x) if is_float(t) => Some(rounded(*x, t)),
        Val::Float(x) => Some(*x),
        _ => None,
    }
}

fn float_op(op: B, t: P, x: f64, y: f64) -> Option<f64> {
    if t == P::F32 {
        let (x, y) = (x as f32, y as f32);
        return Some(f64::from(match op {
            B::Add => x + y,
            B::Sub => x - y,
            B::Mul => x * y,
            B::Div => x / y,
            B::Rem => x % y,
            _ => return None,
        }));
    }
    Some(match op {
        B::Add => x + y,
        B::Sub => x - y,
        B::Mul => x * y,
        B::Div => x / y,
        B::Rem => x % y,
        _ => return None,
    })
}

/// Ordnung zweier Werte; `Some(None)`: nicht geordnet (NaN oder nur einer ist `null`), `None`: nicht
/// bestimmt. Mit `total` steht NaN hinter allen Zahlen, und zwei NaN sind gleich, wie bei `compareTo`
/// (R-13.7)
fn compare(a: &Value, b: &Value, total: bool) -> Option<Option<Ordering>> {
    if let (Val::Null, y) | (y, Val::Null) = (&a.val, &b.val) {
        return match y {
            Val::Unknown => None,
            Val::Null => Some(Some(Ordering::Equal)),
            _ => Some(None),
        };
    }
    if let (Some(p), Some(q)) = (a.ty.prim(), b.ty.prim()) {
        return Some(match (&a.val, &b.val) {
            (Val::Int(x), Val::Int(y)) => Some(x.cmp(y)),
            (Val::Bool(x), Val::Bool(y)) => Some(x.cmp(y)),
            (Val::Char(x), Val::Char(y)) => Some(x.cmp(y)),
            (Val::Str(x), Val::Str(y)) => Some(x.cmp(y)),
            (x, y) => {
                let t = common_numeric(p, q)?;
                let (x, y) = (as_float(x, t)?, as_float(y, t)?);
                x.partial_cmp(&y).or_else(|| total.then(|| x.is_nan().cmp(&y.is_nan())))
            }
        });
    }
    // `shared` vor einem Enum ohne Daten oder einem kopierbaren Tupel ändert nichts (R-4.52)
    if a.ty.core() != b.ty.core() {
        return None;
    }
    match (&a.val, &b.val) {
        (Val::Enum(x), Val::Enum(y)) => Some(Some(x.cmp(y))),
        (Val::List(xs), Val::List(ys)) if matches!(a.ty.core(), Ty::Tuple(_)) && xs.len() == ys.len() => {
            for (x, y) in xs.iter().zip(ys.iter()) {
                match compare(x, y, total)? {
                    Some(Ordering::Equal) => {}
                    o => return Some(o),
                }
            }
            Some(Some(Ordering::Equal))
        }
        _ => None,
    }
}

/// Typ des Werts, auf den ein Glied zugreift: hinter `?.` (`safe`) ohne `?` (R-6.17)
fn behind(ty: &Ty, safe: bool) -> &Ty {
    match ty.unformed() {
        Ty::Nullable(x) if safe => x.unformed(),
        t => t,
    }
}

/// Stelle eines Index in `len` Elementen (R-4.33)
fn at(i: i128, len: usize, ty: &Ty) -> Result<usize, Fail> {
    if (0..len as i128).contains(&i) {
        return Ok(i as usize);
    }
    Err(Fail(ty.clone(), "R-4.33", format!("the index {i} is outside a sequence of length {len}")))
}
