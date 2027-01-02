//! Deklarationen: Typen sammeln, Namen auflösen, Membertabellen bauen und die
//! Regeln auf Ebene von Dateien, Klassen, Mixins und Enums prüfen
//! (Kapitel 4 Abschnitt 7, Kapitel 7, Kapitel 11).

use crate::project::{ProjectKind, Workspace};
use crate::ty::*;
use crate::Diag;
use cres_syntax::ast::{self, Access, ClassMember, MethodModifier, TopDecl, TypeArg, TypeSuffix};
use cres_syntax::Span;
use std::collections::{HashMap, HashSet};
use std::sync::Mutex;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DefKind {
    Class,
    Mixin,
    Enum,
}

#[derive(Debug, Clone)]
pub struct TParam {
    pub name: String,
    pub constraints: Vec<Ty>,
    pub needs_new: bool,
    /// R-16.14: wird Elementtyp eines Kanals; das Typargument darf nicht nullbar sein.
    pub non_null: bool,
}

#[derive(Debug, Clone)]
pub struct PInfo {
    pub name: String,
    pub ty: Ty,
    pub mode: Mode,
    /// Der Typ enthält ein abgeleitetes Typargument, für das die stille Probe des Arguments keinen
    /// vollständigen Typ fand: Das Argument wird ohne ihn geprüft, damit die Meldung erscheint
    pub open: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub enum Ret {
    Void,
    Val(Ty),
    /// zurückgegebener Borrow `ref T` bzw. `ref mut T`
    Ref(Ty, bool),
}

impl Ret {
    pub fn ty(&self) -> Ty {
        match self {
            Ret::Void => Ty::Void,
            Ret::Val(t) | Ret::Ref(t, _) => t.clone(),
        }
    }
    fn subst(&self, m: &HashMap<ParamId, Ty>) -> Ret {
        match self {
            Ret::Void => Ret::Void,
            Ret::Val(t) => Ret::Val(t.subst(m)),
            Ret::Ref(t, b) => Ret::Ref(t.subst(m), *b),
        }
    }
}

#[derive(Debug, Clone)]
pub struct FieldInfo {
    pub name: String,
    pub ty: Ty,
    pub is_static: bool,
    pub is_const: bool,
    pub access: Access,
    pub has_init: bool,
    /// Konstante mit Literal als Initialisierer (R-8.24): Vorzeichen und Literal
    pub clit: Option<(bool, cres_syntax::ast::Literal)>,
    pub span: Span,
}

/// Literal eines const-Initialisierers (R-8.24): Ganzzahl (auch mit Minus), Zeichen oder String.
pub fn const_lit(e: &cres_syntax::ast::Expr) -> Option<(bool, cres_syntax::ast::Literal)> {
    use cres_syntax::ast::{ExprKind as E, Literal as L, UnaryOp as U};
    match &e.kind {
        E::Paren(x) => const_lit(x),
        E::Literal(l @ (L::Int(_) | L::Char(_) | L::Str(_))) => Some((false, l.clone())),
        E::Unary { op: U::Neg, expr } => match &expr.kind {
            E::Literal(l @ L::Int(_)) => Some((true, l.clone())),
            _ => None,
        },
        _ => None,
    }
}

/// Ort einer Methode, eines Konstruktors usw. im AST: (Datei, Deklaration, Member).
pub type AstRef = (usize, usize, usize);

#[derive(Debug, Clone)]
pub struct MethodInfo {
    pub name: String,
    pub owner: DefId,
    pub params: Vec<PInfo>,
    pub ret: Ret,
    pub tparams: Vec<ParamId>,
    /// abgeleitete Typargumente einer generischen Methode (Reihenfolge wie tparams), am Aufruf
    pub targs: Vec<Ty>,
    pub is_static: bool,
    pub modifier: Option<MethodModifier>,
    pub nodiscard: bool,
    pub mut_this: bool,
    pub access: Access,
    pub has_body: bool,
    pub span: Span,
    pub ast: AstRef,
    /// where-Schranken (R-7.30): Typ-Parameter der Klasse und Schranke (`None`: `new()`)
    pub wparams: Vec<ParamId>,
    pub wcons: Vec<Option<Ty>>,
    /// nach dem Einsetzen der Typargumente des Empfängers: das Typargument je Eintrag
    pub wargs: Vec<Ty>,
    /// Der Typ, über den die Methode gefunden wurde: `owner` mit seinen Typargumenten aus Sicht
    /// des Empfängers (`methods_of`). Eine Klasse kann dasselbe Mixin mit verschiedenen
    /// Typargumenten importieren (R-7.20); welches davon ein Aufruf meint, sagt nur dieser Typ.
    pub via: Option<Ty>,
}

impl MethodInfo {
    pub fn overridable(&self) -> bool {
        matches!(self.modifier, Some(MethodModifier::Virtual | MethodModifier::Abstract | MethodModifier::Override))
            || (!self.has_body && !self.is_static)
    }
    fn subst(&self, m: &HashMap<ParamId, Ty>) -> MethodInfo {
        let mut c = self.clone();
        for p in &mut c.params {
            p.ty = p.ty.subst(m);
        }
        c.ret = c.ret.subst(m);
        c.wcons = self.wcons.iter().map(|w| w.as_ref().map(|t| t.subst(m))).collect();
        c.wargs = self.wparams.iter().enumerate().map(|(i, wp)| self.wargs.get(i).cloned().unwrap_or(Ty::Param(*wp)).subst(m)).collect();
        c.via = self.via.as_ref().map(|t| t.subst(m));
        c
    }
}

#[derive(Debug, Clone)]
pub struct CtorInfo {
    pub params: Vec<PInfo>,
    pub access: Access,
    pub span: Span,
    pub calls_base: bool,
    pub ast: AstRef,
}

#[derive(Debug, Clone)]
pub struct VariantInfo {
    pub name: String,
    pub fields: Vec<PInfo>,
    pub value: Option<i64>,
}

/// Grund, aus dem `copy` einen Wert nicht kopieren kann (`Program::no_copy`)
pub struct NoCopy {
    pub part: Ty,
    pub rule: &'static str,
    pub also: Vec<&'static str>,
    pub msg: String,
}

#[derive(Debug, Clone)]
pub struct TypeDef {
    pub kind: DefKind,
    pub name: String,
    pub package: String,
    pub project: usize,
    pub file: usize,
    pub decl: usize,
    pub export: bool,
    pub is_abstract: bool,
    pub tparams: Vec<ParamId>,
    pub base: Option<Ty>,
    /// direkte Mixin-Importe mit Zeile
    pub imports: Vec<(Ty, Span)>,
    pub fields: Vec<FieldInfo>,
    pub methods: Vec<MethodInfo>,
    pub ctors: Vec<CtorInfo>,
    pub variants: Vec<VariantInfo>,
    pub copy: Option<Span>,
    pub has_dtor: bool,
    pub span: Span,
    /// extern-Klasse oder Handle-Typ (Kapitel 15)
    pub ext: Option<ExternInfo>,
}

/// Angaben zu einer extern-Klasse oder einem Handle-Typ (R-15.1, R-15.5).
#[derive(Debug, Clone)]
pub struct ExternInfo {
    /// Name der C-Bibliothek
    pub lib: String,
    pub lib_span: Span,
    /// bei einem Handle-Typ: die Freigabefunktion
    pub handle_free: Option<String>,
}

impl TypeDef {
    /// extern-Klasse (nicht Handle-Typ)
    pub fn is_extern_class(&self) -> bool {
        self.ext.as_ref().is_some_and(|e| e.handle_free.is_none())
    }

    /// Handle-Typ (R-15.5)
    pub fn is_handle(&self) -> bool {
        self.ext.as_ref().is_some_and(|e| e.handle_free.is_some())
    }

    pub fn full_name(&self) -> String {
        if self.package.is_empty() {
            self.name.clone()
        } else {
            format!("{}.{}", self.package, self.name)
        }
    }
}

/// Eine noch zu prüfende Verwendung eines generischen Typs (R-7.25, R-7.26).
struct PendingArgs {
    file: usize,
    span: Span,
    def: DefId,
    args: Vec<Ty>,
    /// where-Schranken der Methode, in deren Kopf der Typ steht (R-7.30); `None`: es gelten die von
    /// `Program::where_p`
    wh: Option<Where>,
}

/// Typ-Parameter und Schranken einer where-Klausel, wie `Program::where_p` und `Program::where_c`
type Where = (Vec<ParamId>, Vec<Option<Ty>>);

/// Typargumente, unter denen zwei Typen derselbe sind (`Program::unify`)
#[derive(Clone)]
struct Fit {
    /// je Typ-Parameter sein Typ, in dem alle anderen schon eingesetzt sind
    map: HashMap<ParamId, Ty>,
    /// letzte vergebene Nummer eines offenen Typ-Parameters (`Unknown::nr`)
    nr: usize,
    /// Typ-Parameter, die nur als `T?` vorkommen: `T = X?` ergibt dort nichts anderes als `T = X`
    only_nullable: Vec<ParamId>,
}

/// Typ-Parameter, der bei der Prüfung auf Übertragbarkeit offen ist (`Program::types_under`)
#[derive(Clone, PartialEq)]
struct Unknown {
    /// Typ-Parameter, deren Schranken für ihn gelten; mehrere, wenn sie derselbe Typ sind. Einer, der nur
    /// `Transferable` oder `Copyable` verlangt, steht nicht hier, dafür genügt `known`
    like: Vec<ParamId>,
    /// was über ihn bekannt ist (`Program::known`)
    known: u8,
    /// unterscheidet die offenen eines Typs
    nr: usize,
}

/// Außer in geprüftem Code hat ein Typ-Parameter eine höhere Nummer: Ein offener steht im Typ als `UNKNOWN`
/// und sein Platz in `Program::unknowns`, einer, dessen Typ `types_under` sucht, als `WANTED` und seine
/// eigene Nummer.
const UNKNOWN: ParamId = 1 << 32;
const WANTED: ParamId = 1 << 33;

/// So viele Typ-Parameter merkt sich `Unknown::like`. Ohne Grenze gäbe es mit jeder Klasse, deren
/// Typ-Parameter eine andere Schranke hat, doppelt so viele Typen zu prüfen. Fehlt eine Schranke, lehnt die
/// Prüfung höchstens zu viel ab.
const LIKE: usize = 3;

/// Stand einer Prüfung auf Übertragbarkeit (R-16.7)
#[derive(Default)]
struct Reach {
    /// Typen, die schon geprüft sind oder gerade geprüft werden: Es gilt der größte Fixpunkt
    seen: HashSet<Ty>,
    /// Typen, die schon mit allen ihren Teilen geprüft sind oder gerade geprüft werden (`Program::solid`)
    solid: HashSet<Ty>,
    /// Wachsen die Typargumente dieser Klasse dabei ohne Ende (`Program::grows`)?
    grows: HashMap<(DefId, bool), bool>,
    /// Steht der Fehlertyp für den Rest eines gekürzten Typs (`Program::cut`)?
    cut: bool,
    /// So viele Ebenen bleiben höchstens von einem Typ, der dabei ohne Ende wächst
    levels: usize,
    /// Zahl der Typen aus solchen Klassen, gezählt erst nach den ersten `Program::TYPES` Typen
    grown: usize,
}

impl Reach {
    /// Sind es zu viele? Mit weniger Ebenen dürfen es mehr sein.
    fn full(&self) -> bool {
        self.grown > Program::TYPES * Program::CUT / self.levels
    }
}

pub struct Program {
    /// R-16.14: Typ-Parameter (links), der als Typargument für einen anderen (rechts) geschrieben
    /// steht und dessen Pflicht erbt, nicht nullbar besetzt zu werden.
    pub nn_edges: Vec<(ParamId, ParamId)>,
    /// Verwendungen, die gegen diese Pflicht zu prüfen sind: Datei, Stelle, Typ-Parameter und der
    /// Typ-Parameter, aus dem er abgeleitet wurde (`None`: ein nullbares Typargument).
    pub nn_uses: Vec<(usize, Span, ParamId, Option<ParamId>)>,
    pub ws: Workspace,
    pub defs: Vec<TypeDef>,
    pub tparams: Vec<TParam>,
    /// alle offenen Typ-Parameter, die eine Prüfung auf Übertragbarkeit angelegt hat
    unknowns: Mutex<Vec<Unknown>>,
    pub diags: Vec<Diag>,
    /// Angaben für die Ausführung (Meilenstein M4)
    pub rt: crate::rt::RuntimeInfo,
    /// erster Ausdruck außerhalb der Standardbibliothek ohne vollständigen Typ (`note_type`)
    pub untyped: Option<(usize, Span)>,
    by_full: HashMap<String, DefId>,
    pending: Vec<PendingArgs>,
    /// weak vor einem Typ, der kopierbar sein kann (R-4.41): Datei, Stelle, Typ dahinter; geprüft
    /// wird es wie `pending` erst, wenn die Daten aller Enums bekannt sind
    pending_weak: Vec<(usize, Span, Ty)>,
    /// Ein Typname steht vor `::` oder nach `new`: eine extern-Klasse ist dort erlaubt (R-15.2).
    pub owner_position: bool,
    /// where-Schranken der Methode, deren Kopf oder Rumpf gerade geprüft wird (R-7.30)
    pub where_p: Vec<ParamId>,
    pub where_c: Vec<Option<Ty>>,
    /// M41: Rückmeldungen zu Ketten (Datei, Schlüssel), nur während `settle_chains`
    pub chain_signals: Option<Vec<(usize, String)>>,
    /// Werte der ganzzahligen `static const` (R-4.30)
    const_ints: HashMap<(DefId, String), ConstInt>,
    /// Sichtbarkeit jedes Feldes, auch der Felder, die keine Konstanten sind
    const_access: HashMap<(DefId, String), Access>,
    /// Klasse, in der `resolve_type` gerade auflöst: Arraylängen mit Namen sind ihre Konstanten (R-4.30)
    pub size_cls: Option<DefId>,
}

/// Typ und Wert einer ganzzahligen Konstante (R-4.30); `Err` nennt den Programmfehler, mit dem der
/// Ausdruck im Debugmodus endet.
type ConstInt = (ast::Primitive, Result<i128, String>);

/// Wert im Typ `ty`; außerhalb seines Bereichs ein Überlauf (R-4.9, R-4.14).
fn const_fitted(ty: ast::Primitive, v: Result<i128, String>) -> ConstInt {
    match v {
        Ok(v) if !int_fits(v, ty) => (ty, Err(format!("{v} is outside the range of {}", prim_name(ty)))),
        v => (ty, v),
    }
}

/// Ganzzahlliteral mit Vorzeichen, auch in Klammern: (geschriebenes Minus, Wert).
fn const_literal(e: &ast::Expr) -> Option<(bool, i128)> {
    match &e.kind {
        ast::ExprKind::Literal(ast::Literal::Int(v)) => int_value(v).map(|v| (false, v)),
        ast::ExprKind::Unary { op: ast::UnaryOp::Neg, expr } => match &expr.kind {
            ast::ExprKind::Literal(ast::Literal::Int(v)) => int_value(v).map(|v| (true, -v)),
            _ => None,
        },
        ast::ExprKind::Paren(x) => const_literal(x),
        _ => None,
    }
}

/// `x op y` für zwei Ganzzahlen: gerechnet im gemeinsamen Typ (R-4.12); `None`: `op` rechnet nicht
/// mit Ganzzahlen, oder die Typen haben keinen gemeinsamen.
pub(crate) fn const_int_op(op: ast::BinaryOp, x: ConstInt, y: ConstInt) -> Option<ConstInt> {
    use ast::BinaryOp as B;
    let ty = common_numeric(x.0, y.0)?;
    if !matches!(op, B::Add | B::Sub | B::Mul | B::Div | B::Rem | B::BitAnd | B::BitOr | B::BitXor) {
        return None;
    }
    let (x, y) = match (x.1, y.1) {
        (Ok(x), Ok(y)) => (x, y),
        (Err(p), _) | (_, Err(p)) => return Some((ty, Err(p))),
    };
    let v = match op {
        B::Add => x + y,
        B::Sub => x - y,
        // Beträge bis 2^64: Ein Produkt außerhalb von i128 liegt auch außerhalb jedes Typs
        B::Mul => match x.checked_mul(y) {
            Some(v) => v,
            None => return Some((ty, Err(format!("the value is outside the range of {}", prim_name(ty))))),
        },
        B::Div | B::Rem if y == 0 => return Some((ty, Err("division by zero".to_string()))),
        B::Div => x / y,
        B::Rem => x % y,
        B::BitAnd => x & y,
        B::BitOr => x | y,
        _ => x ^ y,
    };
    // Ein Betrag ab 2^64 bleibt ungenannt, wie in crescc
    if v.unsigned_abs() > u64::MAX as u128 {
        return Some((ty, Err(format!("the value is outside the range of {}", prim_name(ty)))));
    }
    Some(const_fitted(ty, Ok(v)))
}

/// `x << y` und `x >> y` im Typ von `x` (R-4.16)
pub(crate) fn const_shift(op: ast::BinaryOp, x: ConstInt, y: ConstInt) -> ConstInt {
    let ty = x.0;
    let (x, y) = match (x.1, y.1) {
        (Ok(x), Ok(y)) => (x, y),
        (Err(p), _) | (_, Err(p)) => return (ty, Err(p)),
    };
    let (lo, hi) = int_range(ty).unwrap_or((0, 0));
    let bits = 128 - (hi - lo).leading_zeros() as i128;
    if y < 0 || y >= bits {
        return (ty, Err(format!("the shift count {y} is outside 0..{}", bits - 1)));
    }
    if op == ast::BinaryOp::Shr {
        return (ty, Ok(x >> y));
    }
    // herausgeschobene Bits entfallen (R-4.16)
    let low = (x << y) & (hi - lo);
    (ty, Ok(if low > hi { low - (hi - lo) - 1 } else { low }))
}

/// Was im Rumpf einer Methode als Typ-Parameter sichtbar ist.
pub type TScope = Vec<ParamId>;

/// M63: Steht in `t` ein Typ nach einem gemeldeten Fehler (dann keine Folgemeldung)?
pub fn has_error(t: &Ty) -> bool {
    match t {
        Ty::Error => true,
        Ty::Named(_, a) | Ty::Tuple(a) => a.iter().any(has_error),
        Ty::Vector(x) | Ty::Array(x, _) | Ty::Slice(x) | Ty::Nullable(x) | Ty::Formed(_, x) => has_error(x),
        Ty::Func(ps, r) => ps.iter().any(|p| has_error(&p.ty)) || has_error(r),
        _ => false,
    }
}

/// Meldung zu R-4.51, gleich für geschriebene und abgeleitete Typen
pub fn slice_misuse(shown: &str, what: &str) -> String {
    format!("{shown} is a borrow and cannot be {what}")
}

impl Program {
    pub fn error(&mut self, file: usize, span: Span, rule: &'static str, message: impl Into<String>) {
        let path = self.ws.files[file].path.clone();
        self.diags.push(Diag::error(&path, span, rule, message));
    }

    /// Hält die Stelle eines Ausdrucks fest, dessen Typ nicht vollständig ist (`Ty::unfinished`),
    /// für `require_types`.
    pub fn note_type(&mut self, file: usize, span: Span, t: &Ty) {
        if t.unfinished() && !self.is_std_file(file) && self.untyped.is_none_or(|at| (file, span) < at) {
            self.untyped = Some((file, span));
        }
    }

    /// Sicherung (R-1.5): Ein Programm, das gegen eine Regel verstößt, bekommt mindestens eine
    /// Fehlermeldung. Der Fehlertyp passt zu allem, damit einer Meldung keine weiteren folgen; er
    /// steht also nur in einem Programm mit einer Fehlermeldung. Bleibt er ohne eine stehen, auch im
    /// Inneren eines Typs, ist sie in einer Probe verloren gegangen: Das Programm gilt nicht als
    /// geprüft, denn die Ausführung rechnete mit einem Typ, den es nicht gibt.
    pub fn require_types(&mut self) {
        if self.diags.iter().any(|d| !d.warning) {
            return;
        }
        let decls: Vec<(usize, Span, Ty)> =
            self.rt.decls.iter().filter(|(_, t)| t.unfinished()).map(|((file, span), t)| (*file, *span, t.clone())).collect();
        for (file, span, t) in &decls {
            self.note_type(*file, *span, t);
        }
        if let Some((file, span)) = self.untyped {
            self.error(file, span, "R-1.5", "Internal error: no complete type was found here, but no error was reported");
        }
    }

    /// Fehler mit weiteren begründenden Regeln.
    pub fn error_also(&mut self, file: usize, span: Span, rule: &'static str, also: Vec<&'static str>, message: impl Into<String>) {
        let path = self.ws.files[file].path.clone();
        let mut d = Diag::error(&path, span, rule, message);
        for a in also {
            if a != rule && !d.also.contains(&a) {
                d.also.push(a);
            }
        }
        self.diags.push(d);
    }

    /// Warnung (R-8.1).
    pub fn warning(&mut self, file: usize, span: Span, rule: &'static str, message: impl Into<String>) {
        let path = self.ws.files[file].path.clone();
        let mut d = Diag::error(&path, span, rule, message);
        d.warning = true;
        self.diags.push(d);
    }

    pub fn is_std_file(&self, file: usize) -> bool {
        self.ws.projects[self.ws.files[file].project].is_std
    }

    pub fn def_by_full(&self, full: &str) -> Option<DefId> {
        self.by_full.get(full).copied()
    }

    /// Typ aus `cres.core` (oder einem anderen Paket der Standardbibliothek).
    pub fn std_def(&self, full: &str) -> Option<DefId> {
        self.def_by_full(full)
    }

    pub fn show(&self, t: &Ty) -> String {
        match t {
            Ty::Error => "?".into(),
            Ty::Void => "void".into(),
            Ty::Null => "null".into(),
            Ty::Prim(p) => prim_name(*p).into(),
            Ty::Named(d, args) => {
                let mut s = self.defs[*d].name.clone();
                if !args.is_empty() {
                    s.push('<');
                    s.push_str(&args.iter().map(|a| self.show(a)).collect::<Vec<_>>().join(", "));
                    s.push('>');
                }
                s
            }
            Ty::Param(p) => self.tparams[*p].name.clone(),
            Ty::Vector(t) => format!("{}[]", self.show(t)),
            Ty::Array(t, n) => format!("{}[{}]", self.show(t), n.map(|n| n.to_string()).unwrap_or("N".into())),
            Ty::Slice(t) => format!("Slice<{}>", self.show(t)),
            Ty::Tuple(ts) => format!("({})", ts.iter().map(|t| self.show(t)).collect::<Vec<_>>().join(", ")),
            Ty::Func(ps, r) => {
                let mut parts: Vec<String> = ps
                    .iter()
                    .map(|p| match p.mode {
                        Mode::Read => self.show(&p.ty),
                        Mode::Mut => format!("mut {}", self.show(&p.ty)),
                        Mode::Own => format!("own {}", self.show(&p.ty)),
                    })
                    .collect();
                parts.push(self.show(r));
                format!("Func<{}>", parts.join(", "))
            }
            Ty::Nullable(t) => format!("{}?", self.show(t)),
            Ty::Formed(Form::Shared, t) => format!("shared {}", self.show(t)),
            Ty::Formed(Form::Weak, t) => format!("weak {}", self.show(t)),
            Ty::Formed(Form::Plain, t) => self.show(t),
        }
    }

    // ------------------------------------------------------------ Aufbau

    pub fn build(ws: Workspace) -> Program {
        let mut p = Program { ws, defs: Vec::new(), tparams: Vec::new(), unknowns: Default::default(), diags: Vec::new(), rt: Default::default(), untyped: None, by_full: HashMap::new(), pending: Vec::new(), pending_weak: Vec::new(), owner_position: false, where_p: Vec::new(), where_c: Vec::new(), chain_signals: None, const_ints: HashMap::new(), const_access: HashMap::new(), size_cls: None, nn_edges: Vec::new(), nn_uses: Vec::new() };
        p.diags.append(&mut p.ws.diags);
        let loaded = p.diags.len();
        p.collect();
        p.resolve_headers();
        p.resolve_members();
        p.check_pending();
        p.check_files();
        p.check_defs();
        p.check_consts();
        if p.ws.treeless {
            // es bleiben die Syntaxfehler aller Dateien und die Fehler beim Laden (R-1.5)
            p.diags.truncate(loaded);
        }
        p
    }

    fn new_tparam(&mut self, name: &str) -> ParamId {
        self.tparams.push(TParam { name: name.to_string(), constraints: Vec::new(), needs_new: false, non_null: false });
        self.tparams.len() - 1
    }

    /// R-7.23: Die Typ-Parameter einer Deklaration heißen verschieden, auch die einer Methode und
    /// ihrer Klasse.
    fn tparam_twice(&mut self, scope: &[ParamId], file: usize, name: &ast::Ident) {
        if scope.iter().any(|&p| self.tparams[p].name == name.name) {
            self.error(file, name.span, "R-7.23", format!("Type parameter {} is already declared", name.name));
        }
    }

    /// Phase 1: alle Typdeklarationen mit Namen erfassen.
    fn collect(&mut self) {
        for f in 0..self.ws.files.len() {
            let package = self.ws.files[f].package();
            let project = self.ws.files[f].project;
            let decls = self.ws.files[f].unit.decls.clone();
            for (d, decl) in decls.iter().enumerate() {
                let ext = match decl {
                    TopDecl::Class(c) => c.ext.as_ref().map(|(lib, lib_span)| ExternInfo {
                        lib: lib.clone(),
                        lib_span: *lib_span,
                        handle_free: c.handle_free.as_ref().map(|i| i.name.clone()),
                    }),
                    _ => None,
                };
                let (kind, name, export, is_abstract, tps, span) = match decl {
                    TopDecl::Class(c) => (DefKind::Class, &c.name, c.export, c.is_abstract, &c.type_params[..], c.span),
                    TopDecl::Mixin(m) => (DefKind::Mixin, &m.name, m.export, false, &m.type_params[..], m.span),
                    TopDecl::Enum(e) => (DefKind::Enum, &e.name, e.export, false, &[][..], e.span),
                    TopDecl::Main(_) => continue,
                };
                let mut tparams = Vec::new();
                for t in tps {
                    self.tparam_twice(&tparams, f, &t.name);
                    tparams.push(self.new_tparam(&t.name.name));
                }
                let def = TypeDef {
                    kind,
                    name: name.name.clone(),
                    package: package.clone(),
                    project,
                    file: f,
                    decl: d,
                    export,
                    is_abstract,
                    tparams,
                    base: None,
                    imports: Vec::new(),
                    fields: Vec::new(),
                    methods: Vec::new(),
                    ctors: Vec::new(),
                    variants: Vec::new(),
                    copy: None,
                    has_dtor: false,
                    span,
                    ext,
                };
                let full = def.full_name();
                match self.by_full.get(&full) {
                    Some(&other) if self.defs[other].project == project => {
                        self.error(f, name.span, "R-11.4", format!("Type {full} is already declared"));
                        continue;
                    }
                    // Zwei Projekte mit demselben Paket sind ein Fehler (R-11.17, R-11.18); der Name
                    // meint dann den Typ des zuerst geladenen: Standardbibliothek, Bibliothek, Programm
                    Some(_) => {}
                    None => {
                        self.by_full.insert(full, self.defs.len());
                    }
                }
                self.defs.push(def);
            }
        }
    }

    // ------------------------------------------------------------ Namen

    /// Ist `def` aus Projekt `from` verwendbar (R-11.9, R-11.10, R-11.12)?
    /// Liefert die verletzte Regel.
    fn visibility(&self, def: DefId, from: usize) -> Result<(), &'static str> {
        let d = &self.defs[def];
        if d.project == from {
            return Ok(());
        }
        let proj = &self.ws.projects[d.project];
        // R-15.18: cres.native umgeht die Prüfungen der Sprache und gehört zur C-Anbindung
        let user = &self.ws.projects[from];
        if d.package == "cres.native" && !user.is_std && !user.native {
            return Err("R-15.18");
        }
        if proj.is_std || self.ws.projects[from].deps.contains(&d.project) {
            return if d.export { Ok(()) } else { Err("R-11.10") };
        }
        Err("R-11.12")
    }

    /// Sucht einen einfachen Typnamen in einer Datei (R-11.8): eigenes Paket, using, cres.core.
    /// `Err`: Mehrere kommen in Frage, und das ist gemeldet.
    fn lookup_simple(&mut self, file: usize, name: &str, span: Span) -> Result<Option<DefId>, ()> {
        let project = self.ws.files[file].project;
        let package = self.ws.files[file].package();
        if let Some(d) = self.defs.iter().position(|d| d.project == project && d.package == package && d.name == name) {
            return Ok(Some(d));
        }
        let usings = self.ws.files[file].unit.usings.clone();
        let mut found: Vec<String> = Vec::new();
        for u in &usings {
            let simple = u.alias.as_ref().map(|a| a.name.as_str()).unwrap_or_else(|| &u.target.parts.last().unwrap().name);
            if simple == name {
                let full = u.target.to_dotted();
                if !found.contains(&full) {
                    found.push(full);
                }
            }
        }
        if found.len() > 1 {
            self.error(file, span, "R-11.8", format!("{name} is ambiguous: {}", found.join(", ")));
            return Err(());
        }
        if let Some(full) = found.first() {
            return Ok(self.by_full.get(full).copied());
        }
        let core = format!("cres.core.{name}");
        Ok(self.by_full.get(&core).copied())
    }

    /// Löst einen Typ aus dem AST auf. Fehler werden gemeldet; das Ergebnis ist dann `Ty::Error`.
    pub fn resolve_type(&mut self, file: usize, scope: &[ParamId], t: &ast::Type) -> Ty {
        let mut ty = match &t.base {
            ast::BaseType::Primitive(p) => Ty::Prim(*p),
            ast::BaseType::Tuple(ts) => Ty::Tuple(
                ts.iter()
                    .map(|x| {
                        let e = self.resolve_type(file, scope, x);
                        self.no_slice(file, e, "an element of a tuple", x.span)
                    })
                    .collect(),
            ),
            ast::BaseType::Named(tn) => self.resolve_named(file, scope, tn, t.span),
        };
        match t.ownership {
            Some(ast::Ownership::Shared | ast::Ownership::Weak) if ty.is_slice() => {
                ty = self.no_slice(file, ty, "shared or weak", t.span);
            }
            Some(ast::Ownership::Shared) => ty = Ty::Formed(Form::Shared, Box::new(ty)),
            Some(ast::Ownership::Weak) => {
                // M63 (F-23, R-4.41): weak vor einem ausgeschriebenen kopierbaren Typ verweist auf
                // nichts; mit einem Typ-Parameter darunter entscheidet das Typargument
                if !has_error(&ty) && !ty.mentions_param() {
                    self.pending_weak.push((file, t.span, ty.clone()));
                }
                ty = Ty::Formed(Form::Weak, Box::new(ty));
            }
            _ => {}
        }
        for (i, s) in t.suffixes.iter().enumerate() {
            if !matches!(s, TypeSuffix::Nullable) {
                ty = self.no_slice(file, ty, "an element of an array or vector", t.span);
            } else if i > 0 && matches!(t.suffixes[i - 1], TypeSuffix::Nullable) {
                let msg = format!("{} is already nullable, so a second ? is not allowed", self.show(&ty));
                self.error(file, t.span, "R-4.39", msg);
            }
            ty = match s {
                TypeSuffix::Nullable => ty.nullable(),
                TypeSuffix::Vector => Ty::Vector(Box::new(ty)),
                TypeSuffix::Array(size) => {
                    let n = self.array_size(file, scope, size);
                    Ty::Array(Box::new(ty), n)
                }
            };
        }
        if !self.owner_position {
            self.check_extern_use(file, &ty, t.span);
        }
        ty
    }

    /// R-4.51: Eine Slice ist ein Borrow. Es gibt sie nur als Parameter und lokale Variable; in
    /// einem anderen Wert, als Feld oder als Ergebnis überlebte sie ihre Quelle.
    fn no_slice(&mut self, file: usize, ty: Ty, what: &str, span: Span) -> Ty {
        if !ty.is_slice() {
            return ty;
        }
        let msg = slice_misuse(&self.show(&ty), what);
        self.error(file, span, "R-4.51", msg);
        Ty::Error
    }

    /// R-15.2: Eine extern-Klasse ist kein Typ für Werte; R-15.10: Handles gibt es nur als own.
    fn check_extern_use(&mut self, file: usize, ty: &Ty, span: Span) {
        let mut t = ty;
        // Besitzform (shared/weak) auf dem Weg zum benannten Typ, auch unter ? und Vektoren
        let mut form: Option<&str> = None;
        loop {
            match t {
                Ty::Nullable(x) | Ty::Vector(x) | Ty::Array(x, _) => t = x,
                Ty::Formed(f, x) if *f != Form::Plain => {
                    form = Some(if *f == Form::Shared { "shared" } else { "weak" });
                    t = x;
                }
                _ => break,
            }
        }
        match t {
            Ty::Named(d, _) if self.defs[*d].is_extern_class() => {
                let name = self.defs[*d].name.clone();
                self.error(file, span, "R-15.2", format!("The extern class {name} cannot be used as a type"));
            }
            Ty::Named(d, _) if self.is_transferable_mixin(*d) => {
                self.error(file, span, "R-16.8", "Transferable is a built-in constraint, not a type of values");
            }
            Ty::Named(d, _) if self.is_copyable_mixin(*d) => {
                self.error(file, span, "R-7.29", "Copyable is a built-in constraint, not a type of values");
            }
            Ty::Named(d, _) if form.is_some() && self.defs[*d].is_handle() => {
                let name = self.defs[*d].name.clone();
                let f = form.unwrap_or_default();
                self.error(file, span, "R-15.10", format!("The handle type {name} exists only as own, not as {f}"));
            }
            Ty::Named(d, _) if form.is_some() && self.defs[*d].package == "cres.sync" && self.defs[*d].kind == DefKind::Class => {
                // R-16.1, R-16.39: Threads, Kanäle, Sperren und atomare Werte gibt es nur als own
                let name = self.defs[*d].name.clone();
                let f = form.unwrap_or_default();
                self.error(file, span, "R-16.39", format!("The type {name} of cres.sync exists only as own, not as {f}"));
            }
            Ty::Named(d, _) if form.is_some() && self.is_own_only(*d) => {
                let (rule, name) = (self.sync_class_rule(*d), self.defs[*d].name.clone());
                let f = form.unwrap_or_default();
                self.error(file, span, rule, format!("The type {name} exists only as own, not as {f}"));
            }
            _ => {}
        }
    }

    /// Länge eines Arrays `T[N]` (R-4.30): ein Literal oder eine ganzzahlige `static const` ≥ 0,
    /// als `N` in der Klasse `size_cls` oder als `C::N`; `None`, wenn sie nicht feststeht.
    fn array_size(&mut self, file: usize, scope: &[ParamId], size: &ast::ArraySize) -> Option<u64> {
        let (owner, member, shown, span) = match size {
            ast::ArraySize::Int(v, span) => {
                let n = int_value(v).filter(|&n| int_fits(n, ast::Primitive::I64));
                if n.is_none() {
                    self.error(file, *span, "R-4.30", format!("{v} cannot be the length of an array: the value is outside the range of i64"));
                }
                return n.map(|n| n as u64);
            }
            ast::ArraySize::Name(n) => (self.size_cls, n, n.name.clone(), n.span),
            ast::ArraySize::Static(sr) => match &sr.owner {
                ast::StaticOwner::Named(tn) => {
                    let t = self.resolve_named(file, scope, tn, sr.span);
                    if t.is_error() {
                        return None;
                    }
                    let shown = format!("{}::{}", self.show(&t), sr.member.name);
                    let owner = if let Ty::Named(d, _) = t { Some(d) } else { None };
                    (owner, &sr.member, shown, sr.span)
                }
                ast::StaticOwner::Primitive(p) => (None, &sr.member, format!("{}::{}", prim_name(*p), sr.member.name), sr.span),
            },
        };
        let at = owner.and_then(|d| self.const_owner(d, &member.name));
        let found = at.and_then(|d| self.const_ints.get(&(d, member.name.clone())).cloned().map(|v| (d, v)));
        let Some((at, (_, value))) = found else {
            self.error(file, span, "R-4.30", format!("{shown} is not a static const integer constant"));
            return None;
        };
        // R-7.2 gilt auch hier: Eine Arraylänge liest die Konstante wie jeder andere Zugriff.
        let visible = match self.const_access[&(at, member.name.clone())] {
            Access::Public => true,
            Access::Protected => self.size_cls.is_some_and(|c| self.is_subclass(c, at)),
            Access::Private => self.size_cls == Some(at),
        };
        if !visible {
            let name = self.defs[at].name.clone();
            self.error(file, member.span, "R-7.2", format!("The member is not visible in {name}"));
            return None;
        }
        let problem = match value {
            // Der Wert selbst ist falsch: gemeldet an der Konstante (R-7.3, check_consts)
            Err(_) => return None,
            Ok(v) if v < 0 => {
                self.error(file, span, "R-4.30", format!("The length of an array cannot be negative ({shown} = {v})"));
                return None;
            }
            Ok(v) if !int_fits(v, ast::Primitive::I64) => format!("{v} is outside the range of i64"),
            Ok(v) => return Some(v as u64),
        };
        self.error(file, span, "R-4.30", format!("{shown} cannot be the length of an array: {problem}"));
        None
    }

    /// Klasse, die das Feld `name` von `def` deklariert (sie selbst oder eine Basisklasse).
    fn const_owner(&self, def: DefId, name: &str) -> Option<DefId> {
        let mut cur = Some(def);
        while let Some(d) = cur {
            if self.const_access.contains_key(&(d, name.to_string())) {
                return Some(d);
            }
            cur = match &self.defs[d].base {
                Some(Ty::Named(b, _)) => Some(*b),
                _ => None,
            };
        }
        None
    }

    /// Werte der ganzzahligen `static const` aller Klassen (R-4.30), bis sich nichts mehr ändert:
    /// ein Initialisierer kann Konstanten nennen, die später stehen.
    fn eval_consts(&mut self) {
        // Sichtbarkeit aller Felder: Ein Feld, das keine Konstante ist, verdeckt eine geerbte
        let mut todo: Vec<(DefId, String, ast::Primitive, ast::Expr)> = Vec::new();
        for def in 0..self.defs.len() {
            let (members, mut access) = match self.decl(def) {
                TopDecl::Class(c) => (c.members, Access::Private),
                TopDecl::Mixin(m) => (m.members, Access::Public),
                _ => continue,
            };
            for m in &members {
                let f = match m {
                    ClassMember::Access(a, _) => {
                        access = *a;
                        continue;
                    }
                    ClassMember::Field(f) => f,
                    _ => continue,
                };
                self.const_access.insert((def, f.name.name.clone()), access);
                let Some(init) = &f.init else { continue };
                if !f.is_static || f.ty.ownership.is_some() || !f.ty.suffixes.is_empty() {
                    continue;
                }
                if let ast::BaseType::Primitive(p) = &f.ty.base {
                    if is_integer(*p) {
                        todo.push((def, f.name.name.clone(), *p, init.clone()));
                    }
                }
            }
        }
        let mut changed = true;
        while changed {
            changed = false;
            for (def, name, ty, init) in &todo {
                let key = (*def, name.clone());
                if self.const_ints.contains_key(&key) {
                    continue;
                }
                // Passt der Typ nicht, meldet der Prüfer R-4.6 am Initialisierer.
                if let Some((t, v)) = self.const_eval(*def, init, Some(*ty)) {
                    if t == *ty || auto_converts(t, *ty) {
                        self.const_ints.insert(key, (*ty, v));
                        changed = true;
                    }
                }
            }
        }
    }

    /// Wert eines ganzzahligen Konstantenausdrucks (R-4.30) mit den Typen und Regeln aus Kapitel 4,
    /// gerechnet wie im Debugmodus: Literale, Konstanten (`N`, `C::N`), `T::MIN` und `T::MAX`,
    /// `cast` auf einen Ganzzahltyp, `- ~ + - * / % & | ^ << >>` und Klammern. `want` ist der Typ,
    /// den der Kontext für ein Literal verlangt (R-4.7). `None`: kein solcher Ausdruck oder noch
    /// nicht bekannt; `Err`: im Debugmodus ein Programmfehler.
    fn const_eval(&mut self, def: DefId, e: &ast::Expr, want: Option<ast::Primitive>) -> Option<ConstInt> {
        use ast::{BinaryOp as B, ExprKind as E, UnaryOp as U};
        if let Some(v) = const_literal(e) {
            let ty = want.unwrap_or(default_int(v.1));
            // -0 gibt es auch in einem vorzeichenlosen Typ nicht (R-4.13)
            let unsigned = matches!(int_range(ty), Some((0, _)));
            return (int_fits(v.1, ty) && !(v.0 && unsigned)).then_some((ty, Ok(v.1)));
        }
        match &e.kind {
            E::Paren(x) => self.const_eval(def, x, want),
            E::Name(n) => {
                let at = self.const_owner(def, &n.name)?;
                self.const_ints.get(&(at, n.name.clone())).cloned()
            }
            E::Static(sr) => match &sr.owner {
                ast::StaticOwner::Primitive(p) => {
                    let (lo, hi) = int_range(*p)?;
                    match sr.member.name.as_str() {
                        "MIN" => Some((*p, Ok(lo))),
                        "MAX" => Some((*p, Ok(hi))),
                        _ => None,
                    }
                }
                ast::StaticOwner::Named(tn) => {
                    let Ty::Named(d, _) = self.owner_quietly(def, tn, sr.span) else { return None };
                    let at = self.const_owner(d, &sr.member.name)?;
                    self.const_ints.get(&(at, sr.member.name.clone())).cloned()
                }
            },
            E::Cast { ty, expr } => {
                let ast::BaseType::Primitive(p) = &ty.base else { return None };
                if ty.ownership.is_some() || !ty.suffixes.is_empty() || !is_integer(*p) {
                    return None;
                }
                let (_, v) = self.const_eval(def, expr, None)?;
                Some(const_fitted(*p, v))
            }
            E::Unary { op, expr } => {
                let (ty, v) = self.const_eval(def, expr, want)?;
                let (lo, hi) = int_range(ty)?;
                match op {
                    U::Neg if lo < 0 => Some(const_fitted(ty, v.map(|v| -v))),
                    U::BitNot if lo < 0 => Some((ty, v.map(|v| !v))),
                    U::BitNot => Some((ty, v.map(|v| hi - v))),
                    _ => None,
                }
            }
            E::Binary { op: op @ (B::Shl | B::Shr), left, right } => {
                let x = self.const_eval(def, left, None)?;
                let y = self.const_eval(def, right, Some(ast::Primitive::I32))?;
                Some(const_shift(*op, x, y))
            }
            E::Binary { op, left, right } => {
                // R-4.7: Ein Literal neben einem Wert anderen Typs übernimmt dessen Typ.
                let (ll, rl) = (const_literal(left).is_some(), const_literal(right).is_some());
                let (x, y) = if ll && !rl {
                    let y = self.const_eval(def, right, None)?;
                    (self.const_eval(def, left, Some(y.0))?, y)
                } else {
                    let x = self.const_eval(def, left, None)?;
                    let ctx = if rl && !ll { Some(x.0) } else { None };
                    let y = self.const_eval(def, right, ctx)?;
                    (x, y)
                };
                const_int_op(*op, x, y)
            }
            _ => None,
        }
    }

    /// Typ vor `::` in einem Initialisierer von `def`; einen Fehler darin meldet dessen Prüfung
    pub(crate) fn owner_quietly(&mut self, def: DefId, tn: &ast::TypeName, span: Span) -> Ty {
        let (n, k) = (self.diags.len(), self.pending.len());
        let t = self.resolve_named(self.defs[def].file, &[], tn, span);
        self.diags.truncate(n);
        self.pending.truncate(k);
        t
    }

    /// Typ von `cast<…>` in einem Initialisierer von `def`; einen Fehler darin meldet dessen Prüfung
    pub(crate) fn type_quietly(&mut self, def: DefId, t: &ast::Type) -> Ty {
        let (n, k) = (self.diags.len(), self.pending.len());
        let ty = self.resolve_type(self.defs[def].file, &[], t);
        self.diags.truncate(n);
        self.pending.truncate(k);
        ty
    }

    fn resolve_type_arg(&mut self, file: usize, scope: &[ParamId], a: &TypeArg, span: Span) -> Ty {
        match a {
            TypeArg::Void => {
                self.error(file, span, "R-4.45", "void cannot be used as a type argument here");
                Ty::Error
            }
            TypeArg::Type { ty, mutable } => {
                if *mutable {
                    self.error(file, ty.span, "R-10.13", "mut is allowed only on Func parameters");
                }
                let t = self.resolve_type(file, scope, ty);
                self.no_slice(file, t, "a type argument", ty.span)
            }
        }
    }

    fn resolve_named(&mut self, file: usize, scope: &[ParamId], tn: &ast::TypeName, span: Span) -> Ty {
        let parts = &tn.name.parts;
        if parts.len() == 1 {
            let name = parts[0].name.as_str();
            if let Some(&p) = scope.iter().rev().find(|&&p| self.tparams[p].name == name) {
                return Ty::Param(p);
            }
            if name == "Func" && !tn.args.is_empty() && self.lookup_simple_silent(file, name).is_none() {
                return self.resolve_func(file, scope, &tn.args, span);
            }
            if name == "Slice" && tn.args.len() == 1 && self.lookup_simple_silent(file, name).is_none() {
                let el = self.resolve_type_arg(file, scope, &tn.args[0], span);
                return Ty::Slice(Box::new(el));
            }
        }
        let def = if parts.len() == 1 {
            match self.lookup_simple(file, &parts[0].name, parts[0].span) {
                Ok(d) => d,
                Err(()) => return Ty::Error,
            }
        } else {
            let full = tn.name.to_dotted();
            let d = self.by_full.get(&full).copied();
            if let Some(d) = d {
                let from = self.ws.files[file].project;
                if let Err(rule) = self.visibility(d, from) {
                    self.error(file, tn.name.span(), rule, format!("{full} cannot be used here"));
                    return Ty::Error;
                }
            }
            d
        };
        let Some(def) = def else {
            self.error(file, tn.name.span(), "R-11.8", format!("Unknown type {}", tn.name.to_dotted()));
            return Ty::Error;
        };
        let args: Vec<Ty> = tn.args.iter().map(|a| self.resolve_type_arg(file, scope, a, span)).collect();
        let want = self.defs[def].tparams.len();
        if args.len() != want {
            self.error(file, tn.name.span(), "R-7.23", format!(
                "{} expects {want} type arguments, got {}", self.defs[def].name, args.len()));
            return Ty::Error;
        }
        if !args.is_empty() {
            self.pending.push(PendingArgs { file, span: tn.name.span(), def, args: args.clone(), wh: None });
        }
        Ty::Named(def, args)
    }

    /// Typ dieses Namens aus dem eigenen Paket oder einem using-Eintrag (auch einem Alias), ohne
    /// Meldung. Ein solcher Typ verdeckt `Func` und `Slice` (R-11.8).
    fn lookup_simple_silent(&self, file: usize, name: &str) -> Option<DefId> {
        let project = self.ws.files[file].project;
        let package = self.ws.files[file].package();
        if let Some(d) = self.defs.iter().position(|d| d.project == project && d.package == package && d.name == name) {
            return Some(d);
        }
        let u = self.ws.files[file].unit.usings.iter().find(|u| {
            u.alias.as_ref().map(|a| a.name.as_str()).unwrap_or_else(|| &u.target.parts.last().unwrap().name) == name
        })?;
        self.by_full.get(&u.target.to_dotted()).copied()
    }

    /// `Func<P₁, …, Pₙ, R>` (R-4.37, R-10.13)
    fn resolve_func(&mut self, file: usize, scope: &[ParamId], args: &[TypeArg], span: Span) -> Ty {
        let n = args.len();
        let mut params = Vec::new();
        for (i, a) in args.iter().enumerate() {
            let last = i + 1 == n;
            match a {
                TypeArg::Void if !last => {
                    self.error(file, span, "R-4.37", "void is allowed only as the last type argument to Func");
                    return Ty::Error;
                }
                TypeArg::Void => return Ty::Func(params, Box::new(Ty::Void)),
                TypeArg::Type { ty, mutable } => {
                    let t = self.resolve_type(file, scope, ty);
                    if last {
                        if *mutable {
                            self.error(file, ty.span, "R-10.13", "mut is not allowed on the return type of Func");
                            return Ty::Error;
                        }
                        let t = self.no_slice(file, t, "a return type", ty.span);
                        return Ty::Func(params, Box::new(t));
                    }
                    let mode = if *mutable {
                        Mode::Mut
                    } else if ty.ownership == Some(ast::Ownership::Own) {
                        Mode::Own
                    } else {
                        Mode::Read
                    };
                    params.push(FParam { ty: t, mode });
                }
            }
        }
        Ty::Error
    }

    // ------------------------------------------------------------ Phase 2

    pub(crate) fn decl(&self, def: DefId) -> TopDecl {
        let d = &self.defs[def];
        self.ws.files[d.file].unit.decls[d.decl].clone()
    }

    /// Basisklasse, Importe und Constraints.
    fn resolve_headers(&mut self) {
        for def in 0..self.defs.len() {
            let file = self.defs[def].file;
            let scope = self.defs[def].tparams.clone();
            let (tps, base, members): (Vec<ast::TypeParam>, Option<ast::TypeName>, Vec<ClassMember>) = match self.decl(def) {
                TopDecl::Class(c) => (c.type_params, c.base, c.members),
                TopDecl::Mixin(m) => (m.type_params, None, m.members),
                _ => continue,
            };
            for (i, tp) in tps.iter().enumerate() {
                let id = scope[i];
                for c in &tp.constraints {
                    match c {
                        ast::Constraint::New => self.tparams[id].needs_new = true,
                        ast::Constraint::Type(tn) => {
                            let t = self.resolve_named(file, &scope, tn, tp.name.span);
                            self.constraint_kind(file, &t, tn.name.parts[0].span);
                            self.tparams[id].constraints.push(t);
                        }
                    }
                }
            }
            if let Some(b) = base {
                let t = self.resolve_named(file, &scope, &b, b.name.span());
                if let Ty::Named(bd, _) = &t {
                    if self.defs[*bd].kind != DefKind::Class {
                        self.error(file, b.name.span(), "R-7.12", format!("{} is not a class", self.defs[*bd].name));
                    } else if self.is_sync_class(*bd) {
                        let rule = self.sync_class_rule(*bd);
                        self.error(file, b.name.span(), rule, format!("{} cannot be a base class", self.defs[*bd].name));
                    } else if self.defs[*bd].ext.is_some() {
                        // R-15.2: von einer extern-Klasse (auch einem Handle-Typ) wird nicht abgeleitet
                        self.error(file, b.name.span(), "R-15.2", format!("The extern class {} cannot be a base class", self.defs[*bd].name));
                    } else {
                        self.defs[def].base = Some(t);
                    }
                }
            }
            for m in &members {
                if let ClassMember::Import(tn) = m {
                    let t = self.resolve_named(file, &scope, tn, tn.name.span());
                    if let Ty::Named(md, _) = &t {
                        if self.defs[*md].kind != DefKind::Mixin {
                            self.error(file, tn.name.span(), "R-7.20", format!("{} is not a mixin", self.defs[*md].name));
                            continue;
                        }
                        if self.is_transferable_mixin(*md) {
                            self.error(file, tn.name.span(), "R-16.8", "Transferable is a built-in constraint and cannot be imported");
                            continue;
                        }
                        if self.is_copyable_mixin(*md) {
                            self.error(file, tn.name.span(), "R-7.29", "Copyable is a built-in constraint and cannot be imported");
                            continue;
                        }
                        self.defs[def].imports.push((t, tn.name.span()));
                    }
                }
            }
        }
        // Vererbungszyklen (R-7.12): Basis auflösen, bis ein Typ doppelt vorkommt.
        for def in 0..self.defs.len() {
            let mut seen = vec![def];
            let mut cur = def;
            while let Some(Ty::Named(b, _)) = self.defs[cur].base.clone() {
                if seen.contains(&b) {
                    let cycle: Vec<DefId> = seen[seen.iter().position(|&x| x == b).unwrap()..].to_vec();
                    let last = *cycle.iter().max_by_key(|&&d| (self.defs[d].file, self.defs[d].span)).unwrap();
                    if last == def {
                        let (f, s) = (self.defs[def].file, self.defs[def].span);
                        self.error(f, s, "R-7.12", format!("Inheritance cycle through {}", self.defs[def].name));
                    }
                    break;
                }
                seen.push(b);
                cur = b;
            }
        }
        for def in 0..self.defs.len() {
            // Zyklen auflösen, damit spätere Durchläufe enden
            let mut seen = HashSet::new();
            let mut cur = def;
            while let Some(Ty::Named(b, _)) = self.defs[cur].base.clone() {
                if !seen.insert(cur) {
                    self.defs[cur].base = None;
                    break;
                }
                cur = b;
            }
        }
        // Import-Zyklen zwischen Mixins (R-7.12)
        let mut state = vec![0u8; self.defs.len()];
        for def in 0..self.defs.len() {
            if self.defs[def].kind == DefKind::Mixin && state[def] == 0 {
                self.cut_imports(def, &mut state);
            }
        }
    }

    /// Verfolgt die Importe des Mixins `def`. Ein Import, der zu einem Mixin zurückführt, dessen
    /// Importe gerade verfolgt werden, schließt einen Zyklus: Er wird gemeldet und entfernt, damit
    /// spätere Durchläufe enden. Die Typargumente zählen nicht: `mixin A<T> { import A<T[]>; }`
    /// hätte unendlich viele Obertypen. `state`: 0 neu, 1 auf dem Weg, 2 fertig.
    fn cut_imports(&mut self, def: DefId, state: &mut [u8]) {
        state[def] = 1;
        let mut i = 0;
        while i < self.defs[def].imports.len() {
            let (t, span) = self.defs[def].imports[i].clone();
            let Ty::Named(m, _) = t else {
                i += 1;
                continue;
            };
            if state[m] == 1 {
                let file = self.defs[def].file;
                self.error(file, span, "R-7.12", format!("Import cycle through {}", self.defs[m].name));
                self.defs[def].imports.remove(i);
                continue;
            }
            if state[m] == 0 {
                self.cut_imports(m, state);
            }
            i += 1;
        }
        state[def] = 2;
    }

    /// `rule`: die Regel, nach der die Namen verschieden sind (R-7.1, bei Enum-Daten R-4.25)
    fn params(&mut self, file: usize, scope: &[ParamId], ps: &[ast::Param], rule: &'static str) -> Vec<PInfo> {
        for (i, p) in ps.iter().enumerate() {
            if ps[..i].iter().any(|o| o.name.name == p.name.name) {
                self.error(file, p.name.span, rule, format!("{} is declared more than once", p.name.name));
            }
        }
        ps.iter()
            .map(|p| {
                let ty = self.resolve_type(file, scope, &p.ty);
                let mode = if p.mutable {
                    Mode::Mut
                } else if p.ty.ownership == Some(ast::Ownership::Own) {
                    Mode::Own
                } else {
                    Mode::Read
                };
                PInfo { name: p.name.name.clone(), ty, mode, open: false }
            })
            .collect()
    }

    fn resolve_ret(&mut self, file: usize, scope: &[ParamId], r: &ast::ReturnType) -> Ret {
        match r {
            ast::ReturnType::Void => Ret::Void,
            ast::ReturnType::Type(t) => {
                let ty = self.resolve_type(file, scope, t);
                Ret::Val(self.no_slice(file, ty, "a return type", t.span))
            }
            ast::ReturnType::Ref { ty: t, mutable } => {
                let ty = self.resolve_type(file, scope, t);
                Ret::Ref(self.no_slice(file, ty, "a return type", t.span), *mutable)
            }
        }
    }

    /// Felder, Methoden, Konstruktoren und Varianten.
    fn resolve_members(&mut self) {
        self.eval_consts();
        for def in 0..self.defs.len() {
            self.size_cls = Some(def);
            let file = self.defs[def].file;
            let decl_idx = self.defs[def].decl;
            let class_scope = self.defs[def].tparams.clone();
            match self.decl(def) {
                TopDecl::Enum(e) => {
                    let mut next: i64 = 0;
                    let mut seen: HashMap<i64, String> = HashMap::new();
                    let has_data = e.variants.iter().any(|v| matches!(v.payload, ast::VariantPayload::Data(_)));
                    let has_value = e.variants.iter().any(|v| matches!(v.payload, ast::VariantPayload::Value(_)));
                    let mut names = HashSet::new();
                    for v in &e.variants {
                        if !names.insert(v.name.name.clone()) {
                            self.error(file, v.name.span, "R-4.25", format!("Variant {} is declared more than once", v.name.name));
                        }
                        let (fields, value) = match &v.payload {
                            ast::VariantPayload::Data(ps) => {
                                if has_value {
                                    self.error(file, v.name.span, "R-4.25", "An enum with numeric values cannot have variants with payloads");
                                }
                                let mut fields = self.params(file, &[], ps, "R-4.25");
                                for (f, p) in fields.iter_mut().zip(ps) {
                                    if f.mode == Mode::Mut {
                                        let msg = format!("The variant {} owns its data, so {} cannot be mut", v.name.name, f.name);
                                        self.error(file, p.ty.span, "R-4.29", msg);
                                    }
                                    f.ty = self.no_slice(file, f.ty.clone(), "data of an enum variant", p.ty.span);
                                }
                                (fields, None)
                            }
                            ast::VariantPayload::Value(text) => {
                                let val = int_value(text.trim_start_matches('-')).map(|x| if text.starts_with('-') { -x } else { x });
                                match val {
                                    Some(x) if x >= i32::MIN as i128 && x <= i32::MAX as i128 => next = x as i64,
                                    _ => self.error(file, v.name.span, "R-4.26", "Numeric value is outside the range of i32"),
                                }
                                (Vec::new(), Some(next))
                            }
                            ast::VariantPayload::None => {
                                // der implizite Wert folgt dem vorigen und muss ebenso in i32 passen (R-4.26)
                                if !has_data && next > i32::MAX as i64 {
                                    self.error(file, v.name.span, "R-4.26", format!("The implicit value of {} is outside the range of i32", v.name.name));
                                }
                                (Vec::new(), if has_data { None } else { Some(next) })
                            }
                        };
                        if let Some(x) = value {
                            if let Some(other) = seen.insert(x, v.name.name.clone()) {
                                self.error(file, v.name.span, "R-4.26", format!(
                                    "{} has the same value {x} as {other}", v.name.name));
                            }
                            next = x + 1;
                        }
                        self.defs[def].variants.push(VariantInfo { name: v.name.name.clone(), fields, value });
                    }
                }
                TopDecl::Class(ast::ClassDecl { members, .. }) | TopDecl::Mixin(ast::MixinDecl { members, .. }) => {
                    let is_mixin = self.defs[def].kind == DefKind::Mixin;
                    let mut access = if is_mixin { Access::Public } else { Access::Private };
                    for (mi, m) in members.iter().enumerate() {
                        let ast_ref = (file, decl_idx, mi);
                        match m {
                            ClassMember::Access(a, _) => access = *a,
                            ClassMember::Field(f) => {
                                let ty = self.resolve_type(file, &class_scope, &f.ty);
                                let ty = self.no_slice(file, ty, "the type of a field", f.ty.span);
                                if f.is_static && ty.mentions_param() {
                                    self.error(file, f.name.span, "R-7.27", "A static constant cannot depend on a type parameter");
                                }
                                self.defs[def].fields.push(FieldInfo {
                                    name: f.name.name.clone(),
                                    ty,
                                    is_static: f.is_static,
                                    is_const: f.is_const,
                                    access,
                                    has_init: f.init.is_some(),
                                    clit: if f.is_const { f.init.as_ref().and_then(const_lit) } else { None },
                                    span: f.name.span,
                                });
                            }
                            ClassMember::Method(md) => {
                                let mut scope = class_scope.clone();
                                let mut tps: Vec<ParamId> = Vec::new();
                                for t in &md.type_params {
                                    self.tparam_twice(&scope, file, &t.name);
                                    let id = self.new_tparam(&t.name.name);
                                    tps.push(id);
                                    scope.push(id);
                                }
                                for (i, tp) in md.type_params.iter().enumerate() {
                                    for c in &tp.constraints {
                                        match c {
                                            ast::Constraint::New => self.tparams[tps[i]].needs_new = true,
                                            ast::Constraint::Type(tn) => {
                                                let t = self.resolve_named(file, &scope, tn, tp.name.span);
                                                self.constraint_kind(file, &t, tn.name.parts[0].span);
                                                self.tparams[tps[i]].constraints.push(t);
                                            }
                                        }
                                    }
                                }
                                // where-Schranken (R-7.30) gelten schon für die Typen im Kopf
                                let (mut wps, mut wcs) = (Vec::new(), Vec::new());
                                let head = self.pending.len();
                                if let Some((items, wspan)) = &md.where_clause {
                                    self.where_of(file, def, &scope, items, *wspan, md.modifier, &mut wps, &mut wcs);
                                }
                                let params = self.params(file, &scope, &md.params, "R-7.1");
                                let ret = self.resolve_ret(file, &scope, &md.ret);
                                if !wps.is_empty() {
                                    for p in &mut self.pending[head..] {
                                        p.wh = Some((wps.clone(), wcs.clone()));
                                    }
                                }
                                self.defs[def].methods.push(MethodInfo {
                                    name: md.name.name.clone(),
                                    owner: def,
                                    params,
                                    ret,
                                    tparams: tps,
                                    targs: Vec::new(),
                                    is_static: md.modifier == Some(MethodModifier::Static),
                                    modifier: md.modifier,
                                    nodiscard: md.nodiscard,
                                    mut_this: md.mut_this,
                                    access: if is_mixin { Access::Public } else { access },
                                    has_body: md.body.is_some(),
                                    span: md.name.span,
                                    ast: ast_ref,
                                    wparams: wps,
                                    wcons: wcs,
                                    wargs: Vec::new(),
                                    via: None,
                                });
                            }
                            ClassMember::Constructor(c) => {
                                let params = self.params(file, &class_scope, &c.params, "R-7.1");
                                self.defs[def].ctors.push(CtorInfo {
                                    params,
                                    access,
                                    span: c.span,
                                    calls_base: c.base_args.is_some(),
                                    ast: ast_ref,
                                });
                            }
                            ClassMember::Destructor(_, span) => {
                                // R-7.1: höchstens ein Destruktor
                                if self.defs[def].has_dtor {
                                    self.error(file, *span, "R-7.1", "A class has at most one destructor");
                                }
                                self.defs[def].has_dtor = true;
                            }
                            ClassMember::Copy(_, _, span) => {
                                // R-7.1: höchstens eine Kopierdeklaration
                                if self.defs[def].copy.is_some() {
                                    self.error(file, *span, "R-7.1", "A class has at most one copy declaration");
                                } else {
                                    self.defs[def].copy = Some(*span);
                                }
                            }
                            ClassMember::Import(_) => {}
                        }
                    }
                }
                TopDecl::Main(_) => {}
            }
        }
        self.size_cls = None;
    }

    // ------------------------------------------------------------ Constraints

    /// Erfüllt `t` das Mixin `m` (R-4.42, R-7.26)?
    pub fn satisfies(&self, t: &Ty, m: &Ty) -> bool {
        self.can_satisfy(t, m, false)
    }

    /// `satisfies`; mit `open` die Frage, ob `t` das Mixin `m` erfüllen kann, solange Typ-Parameter in
    /// beiden offen sind. `Transferable` schließt dabei nichts aus (F-55): Sonst könnte ein Typ genau
    /// dann übertragbar sein, wenn er es nicht ist.
    fn can_satisfy(&self, t: &Ty, m: &Ty, open: bool) -> bool {
        let Ty::Named(md, margs) = m else { return true };
        let mname = self.defs[*md].full_name();
        if t.is_error() || open && matches!(t, Ty::Param(_)) {
            return true;
        }
        if mname == "cres.sync.Transferable" {
            return open || self.transferable(t);
        }
        if mname == "cres.core.Copyable" {
            return if open { self.uncopyable(t) != 2 } else { self.copyable(t) };
        }
        let known = self.is_value_mixin(*md);
        let same = |a: &Ty, b: &Ty| a == b || open && !self.unify(a, b, self.no_fit(&[a, b])).is_empty();
        match t {
            // R-4.42: shared X erfüllt Equatable, Comparable und Hashable, wenn X sie erfüllt: Ihre
            // Methoden leihen nur, verglichen und gehasht wird das Objekt hinter dem Verweis. weak X
            // erfüllt keine Schranke, das Objekt kann schon freigegeben sein
            Ty::Formed(form, x) => {
                if !open && margs.first().is_some_and(Ty::is_error) {
                    return true;
                }
                *form == Form::Shared
                    && known
                    && margs.first().is_none_or(|a| same(a, t))
                    && self.can_satisfy(x, &Ty::Named(*md, margs.iter().map(|_| (**x).clone()).collect()), open)
            }
            Ty::Prim(p) => {
                let self_arg = margs.first().is_none_or(|a| a.is_error() || same(a, t));
                match mname.as_str() {
                    "cres.core.Equatable" | "cres.core.Hashable" => self_arg,
                    "cres.core.Comparable" => self_arg && *p != cres_syntax::ast::Primitive::Bool,
                    _ => false,
                }
            }
            Ty::Named(d, _) if self.defs[*d].kind == DefKind::Enum => {
                let plain = self.defs[*d].variants.iter().all(|v| v.fields.is_empty());
                let self_arg = margs.first().is_none_or(|a| a.is_error() || same(a, t));
                plain && self_arg && matches!(mname.as_str(), "cres.core.Equatable" | "cres.core.Hashable")
            }
            Ty::Param(p) => self.constraints_of(*p).iter().any(|c| self.mixin_includes(c, m)),
            Ty::Named(..) => same(t, m) || self.supertypes(t).iter().any(|s| same(s, m)),
            Ty::Tuple(ts) => {
                // M50 (R-4.50): ein Tupel erfüllt Equatable, Hashable und Comparable, wenn jedes
                // Element sie erfüllt
                let self_arg = margs.first().is_none_or(|a| a.is_error() || same(a, t));
                self_arg
                    && known
                    && ts.iter().all(|e| {
                        let em = Ty::Named(*md, if margs.is_empty() { vec![] } else { vec![e.clone()] });
                        self.can_satisfy(e, &em, open)
                    })
            }
            _ => false,
        }
    }

    /// Eingebaute Schranken, die auch Werte ohne Klasse erfüllen (R-4.42)
    fn is_value_mixin(&self, d: DefId) -> bool {
        matches!(self.defs[d].full_name().as_str(), "cres.core.Equatable" | "cres.core.Hashable" | "cres.core.Comparable")
    }

    /// Die eingebaute Schranke `cres.core.Copyable` (R-7.29)
    pub fn is_copyable_mixin(&self, d: DefId) -> bool {
        let def = &self.defs[d];
        def.kind == DefKind::Mixin && def.name == "Copyable" && def.package == "cres.core"
    }

    /// Schranken eines Typ-Parameters: aus der Deklaration und die where-Schranken der Methode,
    /// die gerade geprüft wird (R-7.30)
    pub fn constraints_of(&self, tp: ParamId) -> Vec<Ty> {
        let mut out = self.tparams[tp].constraints.clone();
        for (i, wp) in self.where_p.iter().enumerate() {
            if *wp == tp {
                if let Some(c) = &self.where_c[i] {
                    out.push(c.clone());
                }
            }
        }
        out
    }

    /// Verlangt der Typ-Parameter `new()`, aus der Deklaration oder über where?
    pub fn param_needs_new(&self, tp: ParamId) -> bool {
        self.tparams[tp].needs_new || self.where_p.iter().enumerate().any(|(i, wp)| *wp == tp && self.where_c[i].is_none())
    }

    /// `constraints_of` und `param_needs_new`, auch für einen gesuchten Typ-Parameter: Für ihn gilt nur seine
    /// Deklaration.
    fn declared(&self, tp: ParamId) -> (Vec<Ty>, bool) {
        match tp.checked_sub(WANTED) {
            Some(p) => (self.tparams[p].constraints.clone(), self.tparams[p].needs_new),
            None => (self.constraints_of(tp), self.param_needs_new(tp)),
        }
    }

    /// Was über einen Typ-Parameter bekannt ist: 1 übertragbar, 2 kopierbar, 4 eine Klasse, 8 kopierbar, wenn er
    /// übertragbar ist (`X`, wo `shared X` für ein `T : Transferable` steht). Außer den eingebauten Schranken
    /// erfüllt sie nur eine Klasse.
    fn known(&self, tp: ParamId) -> u8 {
        if (UNKNOWN..WANTED).contains(&tp) {
            return self.unknown(tp).known;
        }
        let of = |c: &Ty| match c {
            Ty::Named(d, _) if self.is_transferable_mixin(*d) => 1,
            Ty::Named(d, _) if self.is_copyable_mixin(*d) => 2,
            Ty::Named(d, _) if !self.is_value_mixin(*d) => 4,
            _ => 0,
        };
        let (bounds, needs_new) = self.declared(tp);
        bounds.iter().map(of).fold(4 * u8::from(needs_new), |all, x| all | x)
    }

    /// Trägt der Typ-Parameter die Schranke `Copyable` (R-7.29)?
    pub fn param_copyable(&self, tp: ParamId) -> bool {
        self.known(tp) & 10 != 0
    }

    /// Ist `t` ein kopierbarer Typ (R-5.26)? Ein Typ-Parameter ist es mit der Schranke `Copyable`.
    pub fn copyable(&self, t: &Ty) -> bool {
        match t {
            Ty::Error | Ty::Null | Ty::Prim(_) | Ty::Formed(..) => true,
            Ty::Nullable(x) => self.copyable(x),
            Ty::Tuple(xs) => xs.iter().all(|x| self.copyable(x)),
            Ty::Param(p) => self.param_copyable(*p),
            Ty::Named(d, _) if self.defs[*d].kind == DefKind::Enum => self.defs[*d].variants.iter().all(|v| v.fields.is_empty()),
            _ => false,
        }
    }

    /// M63: Braucht ein Wert vom Typ `shared X` oder `weak X` eine Zelle (ein gezähltes Objekt
    /// mit einem Platz für den Wert)? `t` ist der Typ mit der Besitzform, auch hinter `?`.
    /// 2: immer (Funktionswert, Enum mit Daten, Tupel mit einem Teil, der nicht kopierbar ist);
    /// 1: das Typargument entscheidet (ein Typ-Parameter ohne `Copyable` steht darunter);
    /// 0: nie (Klasse, Vektor, festes Array: das Objekt ist selbst das geteilte; kopierbare
    /// Typen: dort ändert `shared` nichts, F-22). Zur Laufzeit sind die Typargumente eingesetzt,
    /// dann gibt es nur 2 und 0.
    pub fn cell_kind(&self, t: &Ty) -> u8 {
        match t {
            Ty::Nullable(x) => self.cell_kind(x),
            Ty::Formed(Form::Shared | Form::Weak, x) => self.cell_kind_under(x),
            _ => 0,
        }
    }

    /// `cell_kind` für den Typ unter der Besitzform
    fn cell_kind_under(&self, x: &Ty) -> u8 {
        match x {
            Ty::Nullable(y) => self.cell_kind_under(y),
            Ty::Func(..) => 2,
            Ty::Named(d, _) if self.defs[*d].kind == DefKind::Enum => {
                if self.defs[*d].variants.iter().any(|v| !v.fields.is_empty()) { 2 } else { 0 }
            }
            Ty::Tuple(xs) => xs.iter().map(|e| self.uncopyable(e)).max().unwrap_or(0),
            Ty::Param(p) => if self.param_copyable(*p) { 0 } else { 1 },
            _ => 0,
        }
    }

    /// M63: 2, wenn `t` nicht kopierbar ist (R-5.26); 1, wenn das an einem Typ-Parameter ohne
    /// `Copyable` hängt; 0, wenn `t` kopierbar ist
    pub fn uncopyable(&self, t: &Ty) -> u8 {
        match t {
            Ty::Error | Ty::Null | Ty::Prim(_) | Ty::Formed(..) => 0,
            Ty::Nullable(x) => self.uncopyable(x),
            Ty::Tuple(xs) => xs.iter().map(|e| self.uncopyable(e)).max().unwrap_or(0),
            Ty::Param(p) => if self.param_copyable(*p) { 0 } else { 1 },
            Ty::Named(d, _) if self.defs[*d].kind == DefKind::Enum => {
                if self.defs[*d].variants.iter().all(|v| v.fields.is_empty()) { 0 } else { 2 }
            }
            _ => 2,
        }
    }

    /// Was `copy` an einem Wert vom Typ `t` hindert (R-7.11), mit dem Teil, an dem es liegt.
    /// `None`: Jeder Teil ist kopierbar (R-5.26; `shared` und `weak` behalten ihr Ziel) oder ein
    /// Objekt, dessen Klasse ein `copy` hat. `seen` sind die Enums, deren Daten schon geprüft
    /// werden; ein Enum darf sich selbst enthalten.
    pub fn no_copy(&self, t: &Ty, seen: &mut Vec<DefId>) -> Option<NoCopy> {
        let no = |rule, also, msg| Some(NoCopy { part: t.clone(), rule, also, msg });
        match t {
            Ty::Nullable(x) | Ty::Vector(x) | Ty::Array(x, _) => self.no_copy(x, seen),
            Ty::Tuple(xs) => xs.iter().find_map(|x| self.no_copy(x, seen)),
            Ty::Slice(_) => no("R-7.11", vec!["R-4.51"], "A slice is a borrow and cannot be copied (use addAll or toVector)".into()),
            Ty::Func(..) => no("R-10.15", vec!["R-7.11"], "Function values cannot be copied".into()),
            Ty::Param(p) if !self.param_copyable(*p) => {
                let name = &self.tparams[*p].name;
                no("R-7.24", vec!["R-7.11"], format!("{name} can only be copied with {name} : Copyable"))
            }
            Ty::Named(d, _) => {
                let def = &self.defs[*d];
                match def.kind {
                    DefKind::Enum if seen.contains(d) => None,
                    DefKind::Enum => {
                        seen.push(*d);
                        def.variants.iter().flat_map(|v| &v.fields).find_map(|f| self.no_copy(&f.ty, seen))
                    }
                    _ if def.is_handle() => no("R-15.10", vec!["R-7.11"], format!("The handle type {} cannot be copied", def.name)),
                    DefKind::Mixin => no("R-7.11", Vec::new(), format!("{} is a mixin; the class of the object may have no copy", def.name)),
                    _ if self.has_copy(*d) => None,
                    _ if self.is_sync_class(*d) => no(self.sync_class_rule(*d), vec!["R-7.11"], format!("{} cannot be copied", def.name)),
                    _ => no("R-7.11", Vec::new(), format!("{} has no copy", def.name)),
                }
            }
            _ => None,
        }
    }

    /// Hat die Klasse oder eine Basisklasse ein `copy`? (Fehlt es nur der Unterklasse, meldet das
    /// ihre Deklaration, R-7.11.)
    fn has_copy(&self, d: DefId) -> bool {
        let mut cur = Some(d);
        while let Some(c) = cur {
            if self.defs[c].copy.is_some() {
                return true;
            }
            cur = match &self.defs[c].base {
                Some(Ty::Named(b, _)) => Some(*b),
                _ => None,
            };
        }
        false
    }

    /// where-Klausel einer Methode der Klasse `def` (R-7.30): nicht an virtual, override und
    /// abstract, und nur für Typ-Parameter der Klasse
    #[allow(clippy::too_many_arguments)]
    /// R-7.23: Ein Constraint ist ein Mixin-Typ (`Transferable` und `Copyable` sind Mixins),
    /// `new()` oder eine Verbindung davon; eine Klasse, ein Enum oder ein anderer Typ ist keiner.
    fn constraint_kind(&mut self, file: usize, t: &Ty, span: Span) {
        if t.is_error() {
            return;
        }
        if !matches!(t, Ty::Named(d, _) if self.defs[*d].kind == DefKind::Mixin) {
            let msg = format!("{} is not a mixin and cannot be a constraint", self.show(t));
            self.error(file, span, "R-7.23", msg);
        }
    }

    fn where_of(&mut self, file: usize, def: DefId, scope: &TScope, items: &[ast::TypeParam], span: Span, modifier: Option<MethodModifier>, wps: &mut Vec<ParamId>, wcs: &mut Vec<Option<Ty>>) {
        let word = match modifier {
            Some(MethodModifier::Virtual) => Some("virtual"),
            Some(MethodModifier::Override) => Some("override"),
            Some(MethodModifier::Abstract) => Some("abstract"),
            _ => None,
        };
        if let Some(w) = word {
            let article = if w == "virtual" { "A" } else { "An" };
            self.error(file, span, "R-7.30", format!("{article} {w} method cannot have a where clause"));
            return;
        }
        for tp in items {
            let id = self.defs[def].tparams.iter().copied().filter(|x| self.tparams[*x].name == tp.name.name).last();
            let Some(id) = id else {
                let msg = format!("{} is not a type parameter of {}", tp.name.name, self.defs[def].name);
                self.error(file, tp.name.span, "R-7.30", msg);
                continue;
            };
            for c in &tp.constraints {
                wps.push(id);
                match c {
                    ast::Constraint::New => wcs.push(None),
                    ast::Constraint::Type(tn) => {
                        let t = self.resolve_named(file, scope, tn, tp.name.span);
                        self.constraint_kind(file, &t, tn.name.parts[0].span);
                        wcs.push(Some(t));
                    }
                }
            }
        }
    }

    /// Die eingebaute Einschränkung `cres.sync.Transferable` (R-16.8)
    pub fn is_transferable_mixin(&self, d: DefId) -> bool {
        let def = &self.defs[d];
        def.kind == DefKind::Mixin && def.name == "Transferable" && def.package == "cres.sync"
    }

    /// Klasse aus cres.sync (R-16.1), Ende eines Prozesses aus cres.process (R-13.62), Socket
    /// aus cres.net (R-13.70) oder offene Datei und Konsolenstrom aus cres.io (R-13.132,
    /// R-13.133, R-13.136): nicht mit `new` zu erzeugen, nicht ableitbar, nicht kopierbar
    pub fn is_sync_class(&self, d: DefId) -> bool {
        let def = &self.defs[d];
        def.kind == DefKind::Class
            && self.ws.projects[def.project].is_std
            && (def.package == "cres.sync"
                || def.package == "cres.process" && matches!(def.name.as_str(), "Child" | "ProcessWriter" | "ProcessReader")
                || def.package == "cres.io" && matches!(def.name.as_str(), "FileReader" | "FileWriter" | "ConsoleReader" | "ConsoleWriter")
                || def.package == "cres.net" && matches!(def.name.as_str(), "TcpStream" | "TcpReader" | "TcpWriter" | "TcpListener" | "UdpSocket")
                || def.package == "cres.tls" && def.name == "TlsListener")
    }

    /// Ende eines Prozesses, Socket oder offene Datei, die es nur als `own`-Wert gibt (R-13.62, R-13.70, R-13.80,
    /// R-13.132); für die Klassen aus cres.sync gilt R-16.39
    fn is_own_only(&self, d: DefId) -> bool {
        let def = &self.defs[d];
        self.is_sync_class(d) && def.package != "cres.sync" && (def.package != "cres.io" || def.name == "FileReader")
    }

    /// Regel, die `new`, Ableiten und `copy` für eine Klasse nach `is_sync_class` verbietet
    pub fn sync_class_rule(&self, d: DefId) -> &'static str {
        match (self.defs[d].package.as_str(), self.defs[d].name.as_str()) {
            ("cres.process", _) => "R-13.62",
            ("cres.io", "FileReader") => "R-13.132",
            ("cres.io", "FileWriter") => "R-13.133",
            ("cres.io", _) => "R-13.136",
            ("cres.net", _) => "R-13.70",
            ("cres.tls", _) => "R-13.80",
            (_, "Select") => "R-16.36",
            (_, "Mutex" | "RwLock" | "AtomicI64" | "AtomicBool") => "R-16.39",
            _ => "R-16.1",
        }
    }

    /// Zusatz der Meldung nach R-7.26, wenn `arg` die Schranke `c` nicht erfüllt
    pub fn transfer_blocker(&self, arg: &Ty, c: &Ty) -> String {
        match c {
            Ty::Named(cd, _) if self.is_transferable_mixin(*cd) => self.transfer_reason(arg),
            _ => String::new(),
        }
    }

    /// R-16.7: Ist ein Typ nur wegen einer anderen Klasse nicht übertragbar, die ihn als Mixin
    /// importiert oder von ihm abgeleitet ist, nennt der Zusatz der Meldung diese Klasse (von mehreren
    /// die im Alphabet erste); sonst leer. Liegt es an einem Feld, gilt das für den Typ des ersten
    /// solchen Felds (R-16.9).
    pub fn transfer_reason(&self, ty: &Ty) -> String {
        self.reason_in(ty, &mut HashSet::new(), &mut 0)
    }

    /// `seen`: Klassen, deren Felder schon an der Reihe sind; `work`: Zahl der Typen, die die Suche bisher
    /// geprüft hat. `REASONS`, `WORK` und `PARTS` begrenzen sie bei Typen, die ohne Ende wachsen.
    fn reason_in(&self, ty: &Ty, seen: &mut HashSet<Ty>, work: &mut usize) -> String {
        let mut t = ty;
        loop {
            t = match t {
                Ty::Nullable(x) | Ty::Vector(x) | Ty::Array(x, _) | Ty::Slice(x) => x,
                // Vor einem Objekt ist `shared` selbst der Grund
                Ty::Formed(Form::Shared, x) if self.uncopyable(x) > 0 => return String::new(),
                Ty::Formed(Form::Weak, _) => return String::new(),
                Ty::Formed(_, x) => x,
                _ => break,
            };
        }
        let parts = match t {
            Ty::Tuple(xs) => xs.clone(),
            Ty::Named(d, _) => {
                let why = self.outer_reason(t, *d, work);
                let limit = seen.len() == Self::REASONS || Self::count_parts(t, usize::MAX) > Self::PARTS;
                if !why.is_empty() || self.transfer_fixed(*d).is_some() || limit || !seen.insert(t.clone()) {
                    return why;
                }
                self.part_types(t)
            }
            _ => return String::new(),
        };
        for part in &parts {
            if *work > Self::WORK {
                break;
            }
            if Self::counted(None, work, |reach| self.transferable_in(part, reach)) {
                continue;
            }
            let why = self.reason_in(part, seen, work);
            if !why.is_empty() {
                return why;
            }
        }
        String::new()
    }

    /// Typen der Felder einer Klasse und ihrer Basisklassen oder der Varianten einer Aufzählung
    fn part_types(&self, t: &Ty) -> Vec<Ty> {
        let mut out = Vec::new();
        let mut cur = Some(t.clone());
        while let Some(Ty::Named(d, args)) = cur {
            let map = self.subst_map(d, &args);
            let def = &self.defs[d];
            if self.holds_arguments(d) {
                out.extend(args.iter().cloned());
            }
            out.extend(def.fields.iter().filter(|f| !f.is_static).map(|f| f.ty.subst(&map)));
            out.extend(def.variants.iter().flat_map(|v| v.fields.iter().map(|f| f.ty.subst(&map))));
            cur = def.base.as_ref().map(|b| b.subst(&map));
        }
        out
    }

    /// Der Zusatz für die Klasse oder das Mixin `t` selbst, ohne ihre Felder
    fn outer_reason(&self, t: &Ty, d: DefId, work: &mut usize) -> String {
        let mixin = self.defs[d].kind == DefKind::Mixin;
        if !mixin && (self.defs[d].kind != DefKind::Class || !Self::counted(Some(t), work, |reach| self.fields_transferable(t, reach))) {
            return String::new();
        }
        let mut first: Option<&str> = None;
        for k in 0..self.defs.len() {
            if self.defs[k].kind != DefKind::Class || k == d {
                continue;
            }
            let blocks = self.types_under(k, t).iter().any(|st| {
                !Self::counted(Some(t), work, |reach| if mixin { self.fields_transferable(st, reach) } else { self.own_fields_transferable(st, reach) })
            });
            let name = self.defs[k].name.as_str();
            if blocks && first.is_none_or(|f| name < f) {
                first = Some(name);
            }
        }
        match first {
            Some(name) => format!(": {name} {} {} and is not transferable", if mixin { "imports" } else { "is derived from" }, self.defs[d].name),
            None => String::new(),
        }
    }

    /// R-16.7: Darf ein Wert dieses Typs in einen anderen Thread gelangen?
    pub fn transferable(&self, t: &Ty) -> bool {
        Self::settled(None, |reach| self.transferable_in(t, reach))
    }

    /// Ergebnis der Prüfung `check`; `seen` gilt dabei als übertragbar. Entstehen aus Klassen, deren
    /// Typargumente ohne Ende wachsen, zu viele Typen, beginnt sie von vorn und kürzt diese auf halb so viele
    /// Ebenen. So hängt das Ergebnis nicht von der Reihenfolge der Klassen ab.
    fn settled(seen: Option<&Ty>, check: impl Fn(&mut Reach) -> bool) -> bool {
        Self::counted(seen, &mut 0, check)
    }

    /// `settled`; zählt in `work`, wie viele Typen die Prüfung erreicht
    fn counted(seen: Option<&Ty>, work: &mut usize, check: impl Fn(&mut Reach) -> bool) -> bool {
        let mut levels = Self::CUT;
        while levels > 0 {
            let mut reach = Reach { seen: seen.into_iter().cloned().collect(), levels, ..Default::default() };
            let ok = check(&mut reach);
            *work += reach.seen.len();
            if !reach.full() {
                return ok;
            }
            levels /= 2;
        }
        false
    }

    /// Typen der Klasse `s`, deren Werte in einem Ort vom Typ `b` liegen können, einer Basisklasse
    /// oder eines Mixins von `s` (R-16.7): aus `Child<U> : Base<U[]>` wird für `Base<i32[]>`
    /// `Child<i32>`, für `Base<i32>` keiner. Mehrere gibt es, wenn `s` ein Mixin mit verschiedenen
    /// Typargumenten importiert oder mehr als eine Belegung passt (`unify`). Eine Belegung, die eine
    /// Schranke von `s` nicht erfüllt, zählt nicht. Was `b` nicht festlegt, bleibt offen (`Unknown`).
    fn types_under(&self, s: DefId, b: &Ty) -> Vec<Ty> {
        let st = Ty::Named(s, self.defs[s].tparams.iter().map(|&p| Ty::Param(p + WANTED)).collect());
        let mut out = Vec::new();
        let mut seen = HashSet::new();
        for sup in self.supertypes(&st) {
            if !matches!((&sup, b), (Ty::Named(x, _), Ty::Named(y, _)) if x == y) {
                continue;
            }
            for fit in self.unify(&sup, b, self.no_fit(&[b])) {
                if !self.allowed(&fit) {
                    continue;
                }
                let found = st.subst(&fit.map);
                // Die offenen zählen in der Reihenfolge ihrer ersten Stelle, damit derselbe Typ derselbe bleibt.
                // Einer aus geprüftem Code, über den nicht mehr bekannt ist als vorher, bleibt, was er war
                let mut names = HashMap::new();
                let mut clash = false;
                for q in found.params() {
                    let u = self.opened(q, &fit);
                    // Eine Klasse ist nie kopierbar. Was nur aus `Transferable` folgt, schließt nichts aus (F-56)
                    clash |= u.known & 6 == 6;
                    if q >= UNKNOWN || u != self.unknown(q) {
                        let nr = names.len() + 1;
                        names.insert(q, self.unknown_type(Unknown { nr, ..u }));
                    }
                }
                let found = found.subst(&names);
                if !clash && seen.insert(found.clone()) {
                    out.push(found);
                }
            }
        }
        out
    }

    /// Anfang für `unify`: noch kein Typargument, und neue offene Typ-Parameter zählen hinter denen in `ts`
    fn no_fit(&self, ts: &[&Ty]) -> Fit {
        fn bare(t: &Ty, p: ParamId) -> bool {
            match t {
                Ty::Param(q) => *q == p,
                Ty::Nullable(x) if **x == Ty::Param(p) => false,
                _ => t.parts().iter().any(|x| bare(x, p)),
            }
        }
        let ps: Vec<ParamId> = ts.iter().flat_map(|t| t.params()).collect();
        let nr = ps.iter().map(|&p| self.unknown(p).nr).fold(0, usize::max);
        Fit { map: HashMap::new(), nr, only_nullable: ps.into_iter().filter(|&p| !ts.iter().any(|t| bare(t, p))).collect() }
    }

    /// Unter welchen Typargumenten sind `a` und `b` derselbe Typ? Jedes Ergebnis erweitert `fit`; mehrere
    /// gibt es, weil `U?` sowohl mit `U = X` als auch mit `U = X?` der Typ `X?` ist (R-6.20). Der Fehlertyp
    /// kann an jeder Stelle ein anderer übertragbarer Typ sein (`cut`).
    fn unify(&self, a: &Ty, b: &Ty, fit: Fit) -> Vec<Fit> {
        let (a, b) = (&a.subst(&fit.map), &b.subst(&fit.map));
        if a == b {
            return vec![fit];
        }
        match (a, b) {
            // Von zweien bleibt der mit der kleineren Nummer stehen: zuerst einer aus geprüftem Code, zuletzt
            // ein gesuchter
            (Ty::Param(p), Ty::Param(q)) => self.bind(*p.max(q), if p < q { a } else { b }, fit),
            (Ty::Param(p), x) | (x, Ty::Param(p)) => self.bind(*p, x, fit),
            (Ty::Error, x) | (x, Ty::Error) => self.unify_all(x.parts().into_iter().map(|y| (&Ty::Error, y)), fit),
            (Ty::Nullable(x), Ty::Nullable(y)) => {
                let mut out = self.unify(x, y, fit.clone());
                for (v, whole) in [(x, b), (y, a)] {
                    if matches!(**v, Ty::Param(p) if !fit.only_nullable.contains(&p)) {
                        out.extend(self.unify(v, whole, fit.clone()));
                    }
                }
                out
            }
            _ => {
                let same = match (a, b) {
                    (Ty::Named(x, _), Ty::Named(y, _)) => x == y,
                    (Ty::Array(_, n), Ty::Array(_, m)) => n == m || n.is_none() || m.is_none(),
                    (Ty::Func(ps, _), Ty::Func(qs, _)) => ps.iter().map(|p| p.mode).eq(qs.iter().map(|q| q.mode)),
                    (Ty::Formed(f, _), Ty::Formed(g, _)) => f == g,
                    (Ty::Tuple(xs), Ty::Tuple(ys)) => xs.len() == ys.len(),
                    (Ty::Vector(_), Ty::Vector(_)) | (Ty::Slice(_), Ty::Slice(_)) => true,
                    _ => false,
                };
                if same { self.unify_all(a.parts().into_iter().zip(b.parts()), fit) } else { Vec::new() }
            }
        }
    }

    /// `unify` für mehrere Paare von Typen zugleich
    fn unify_all<'a>(&self, pairs: impl Iterator<Item = (&'a Ty, &'a Ty)>, fit: Fit) -> Vec<Fit> {
        pairs.fold(vec![fit], |fits, (x, y)| fits.into_iter().flat_map(|f| self.unify(x, y, f)).collect())
    }

    /// Setzt `x` für den Typ-Parameter `p` ein. `T` und `T[]` sind nie derselbe Typ, `T` und `T?` sind es
    /// mit jedem nullbaren: `T` ist dann `M?`, und für `M` gilt, was für `T` gilt.
    fn bind(&self, p: ParamId, x: &Ty, mut fit: Fit) -> Vec<Fit> {
        let mut x = x.clone();
        if x == Ty::Param(p).nullable() {
            fit.nr += 1;
            x = self.unknown_type(Unknown { nr: fit.nr, ..self.given(p) }).nullable();
        }
        if x.mentions(p) {
            return Vec::new();
        }
        let one = HashMap::from([(p, x.clone())]);
        for v in fit.map.values_mut() {
            *v = v.subst(&one);
        }
        fit.map.insert(p, x);
        vec![fit]
    }

    /// Erfüllen die Typargumente in `fit` die Schranken ihrer Typ-Parameter (R-7.25, R-7.26)? Es genügt,
    /// dass sie es mit dem können, was noch offen ist.
    fn allowed(&self, fit: &Fit) -> bool {
        fit.map.iter().all(|(&p, v)| {
            let u = self.unknown(p);
            matches!(v, Ty::Error | Ty::Param(_))
                || (u.known & 2 == 0 || self.uncopyable(v) != 2)
                    && u.like.iter().all(|&of| {
                        // Die Schranke kann andere Typ-Parameter ihrer Deklaration nennen. Bei einem offenen ist
                        // nicht mehr bekannt, wofür sie stehen: Dort passt jeder Typ
                        let from = if of < WANTED { 0 } else { WANTED };
                        let named = |q: ParamId| match q + from {
                            q if q == of => v.clone(),
                            q if p == of => Ty::Param(q).subst(&fit.map),
                            _ => Ty::Error,
                        };
                        let (bounds, needs_new) = self.declared(of);
                        (!needs_new || self.satisfies_new(v)) && bounds.iter().all(|c| self.can_satisfy(v, &c.map_params(&named), true))
                    })
        })
    }

    /// Was für den Typ-Parameter `q` gilt, der mit `fit` offen bleibt: Mit `T : Transferable` und `T = U?` ist
    /// auch `U` übertragbar. Legt der geprüfte Typ `q` fest, zählt nur, was über diesen bekannt ist (F-56).
    fn opened(&self, q: ParamId, fit: &Fit) -> Unknown {
        /// Was davon für `q` gilt, wenn `known` für `t` gilt
        fn within(t: &Ty, q: ParamId, known: u8) -> u8 {
            let part = match t {
                Ty::Param(p) => return if *p == q { known } else { 0 },
                Ty::Nullable(_) | Ty::Tuple(_) => known,
                Ty::Vector(_) | Ty::Array(..) | Ty::Slice(_) => known & 1,
                Ty::Formed(Form::Shared, _) if known & 1 != 0 => 9,
                _ => 0,
            };
            t.parts().iter().fold(0, |all, x| all | within(x, q, part))
        }
        let mut u = if fit.map.values().any(|v| v.mentions(q)) { self.given(q) } else { self.unknown(q) };
        for (&p, v) in &fit.map {
            let from = self.given(p);
            u.known |= within(v, q, from.known);
            if *v == Ty::Param(q) {
                u.like.extend(from.like);
            }
        }
        u.like.sort();
        u.like.dedup();
        u.like.truncate(LIKE);
        u
    }

    /// Was `p` an den Typ weitergibt, für den er steht. Bei einem gesuchten Typ-Parameter zählt die Schranke
    /// `Transferable` nicht, weil sie nichts ausschließt (F-55, F-56).
    fn given(&self, p: ParamId) -> Unknown {
        let mut u = self.unknown(p);
        if p >= WANTED {
            u.known &= !1;
        }
        u
    }

    /// Ein Typ-Parameter so, wie er in den geprüften Typen steht: was über ihn bekannt ist und welche
    /// Schranken er hat
    fn unknown(&self, p: ParamId) -> Unknown {
        if (UNKNOWN..WANTED).contains(&p) {
            return self.unknowns.lock().unwrap()[p - UNKNOWN].clone();
        }
        let built_in = |c: &Ty| matches!(c, Ty::Named(d, _) if self.is_transferable_mixin(*d) || self.is_copyable_mixin(*d));
        let (bounds, needs_new) = self.declared(p);
        let like = if needs_new || !bounds.iter().all(built_in) { vec![p] } else { Vec::new() };
        Unknown { like, known: self.known(p), nr: 0 }
    }

    /// Ein offener Typ-Parameter; legt ihn an, wenn es ihn noch nicht gibt
    fn unknown_type(&self, u: Unknown) -> Ty {
        let mut all = self.unknowns.lock().unwrap();
        let at = all.iter().position(|x| *x == u).unwrap_or(all.len());
        if at == all.len() {
            all.push(u);
        }
        Ty::Param(UNKNOWN + at)
    }

    /// So viele Ebenen und Teile vergleicht die Prüfung von einem Typ, der dabei ohne Ende wächst (`cut`)
    const CUT: usize = 8;
    const PARTS: usize = 500;
    /// So viele solche Typen prüft sie, bevor sie es mit weniger Ebenen versucht (`settled`)
    const TYPES: usize = 500;
    /// Nach so vielen Klassen oder geprüften Typen sucht sie nicht weiter nach dem Grund (`reason_in`)
    const REASONS: usize = 50;
    const WORK: usize = 10000;

    /// Wie viele Ebenen von `t` passen in diese Grenzen?
    fn room(t: &Ty, levels: usize) -> usize {
        (2..=levels).rev().find(|&n| Self::count_parts(t, n) <= Self::PARTS).unwrap_or(1)
    }

    /// Zahl der Teile von `t` bis zur Tiefe `n`; über `PARTS` genügt „mehr“
    fn count_parts(t: &Ty, n: usize) -> usize {
        let deeper = if n == 0 { Vec::new() } else { t.parts() };
        deeper.iter().fold(0, |sum, x| if sum > Self::PARTS { sum } else { sum + 1 + Self::count_parts(x, n - 1) })
    }

    /// Ist `t` mehr als `n`-fach geschachtelt?
    fn deeper(t: &Ty, n: usize) -> bool {
        t.parts().iter().any(|x| n == 0 || Self::deeper(x, n - 1))
    }

    /// `t` ohne die Teile unterhalb der Tiefe `n`: An ihrer Stelle steht der Fehlertyp, der zu allem
    /// passt. So endet die Prüfung auch bei Typen, die dabei ohne Ende wachsen (`grows`). `None`, wenn
    /// ein solcher Teil nicht übertragbar ist.
    fn cut(&self, t: &Ty, n: usize, reach: &mut Reach) -> Option<Ty> {
        if t.parts().is_empty() {
            return Some(t.clone());
        }
        if n == 0 {
            reach.cut = true;
            return self.solid(t, reach).then_some(Ty::Error);
        }
        let mut go = |x: &Ty| self.cut(x, n - 1, reach);
        Some(match t {
            Ty::Named(d, a) => Ty::Named(*d, a.iter().map(&mut go).collect::<Option<_>>()?),
            Ty::Tuple(a) => Ty::Tuple(a.iter().map(&mut go).collect::<Option<_>>()?),
            Ty::Vector(x) => Ty::Vector(Box::new(go(x)?)),
            Ty::Array(x, len) => Ty::Array(Box::new(go(x)?), *len),
            Ty::Slice(x) => Ty::Slice(Box::new(go(x)?)),
            Ty::Nullable(x) => go(x)?.nullable(),
            Ty::Formed(f, x) => Ty::Formed(*f, Box::new(go(x)?)),
            Ty::Func(ps, r) => {
                let ps = ps.iter().map(|p| Some(FParam { ty: go(&p.ty)?, mode: p.mode })).collect::<Option<_>>()?;
                Ty::Func(ps, Box::new(go(r)?))
            }
            other => other.clone(),
        })
    }

    /// Ist `t` mit allen seinen Teilen übertragbar? Jeder Typ wird nur einmal geprüft: Ein tiefer Teil wird
    /// wieder gekürzt, und die Zahl der Wege dorthin wächst exponentiell mit der Tiefe.
    fn solid(&self, t: &Ty, reach: &mut Reach) -> bool {
        if !reach.solid.insert(t.clone()) {
            return true;
        }
        self.transferable_in(t, reach) && t.parts().iter().all(|x| self.solid(x, reach))
    }

    /// Wie die Prüfung Typargumente weitergibt: von welchem Typ-Parameter an welchen und wie viele
    /// Ebenen tiefer. Ein Feld `Node<T[]>?` in `Node<T>` gibt `T` eine Ebene tiefer an `T` weiter,
    /// `Child<U> : Base<U[]>` umgekehrt das Typargument von `Base` eine Ebene flacher an `U`. `?` zählt
    /// nicht, weil es nie zweimal steht (R-6.20).
    ///
    /// Mit `open` ist im Typ noch ein Typ-Parameter offen. `Child<U, V> : Base<U, U, V>` macht dann aus
    /// `Base<X, Y[], X>` auch für `V` ein `Y[]`, und `Child<U, V> : Base<U[], V>` aus `Base<X, X>` ein `U[]`: Steht
    /// im Kopf ein Typ-Parameter zweimal oder neben einem anderen tiefer, kann jedes Typargument jedem
    /// beliebig viele Ebenen geben.
    fn flows(&self, open: bool) -> Vec<(ParamId, ParamId, i64)> {
        fn params(t: &Ty, depth: i64, out: &mut Vec<(ParamId, i64)>) {
            if let Ty::Param(p) = t {
                out.push((*p, depth));
            }
            for x in t.parts() {
                params(x, depth + i64::from(!matches!(t, Ty::Nullable(_))), out);
            }
        }
        // je Typargument von `t`: ein Typ-Parameter darin, der Typ-Parameter, für den es steht, die Tiefe
        let passed = |t: &Ty| {
            let mut out = Vec::new();
            if let Ty::Named(d, args) = t {
                for (a, &q) in args.iter().zip(&self.defs[*d].tparams) {
                    let mut inner = Vec::new();
                    params(a, 0, &mut inner);
                    out.extend(inner.into_iter().map(|(p, depth)| (p, q, depth)));
                }
            }
            out
        };
        let mut out = Vec::new();
        for (d, def) in self.defs.iter().enumerate() {
            if def.kind != DefKind::Class || self.transfer_fixed(d).is_some() {
                continue;
            }
            let mut held: Vec<&Ty> = def.fields.iter().filter(|f| !f.is_static).map(|f| &f.ty).chain(&def.base).collect();
            while let Some(t) = held.pop() {
                out.extend(passed(t));
                held.extend(t.parts());
            }
            let own = Ty::Named(d, def.tparams.iter().map(|&p| Ty::Param(p)).collect());
            for sup in self.supertypes(&own) {
                let head = passed(&sup);
                out.extend(head.iter().map(|&(p, q, depth)| (q, p, -depth)));
                if open && head.len() > 1 && head.iter().enumerate().any(|(i, x)| x.2 > 0 || head[..i].iter().any(|y| y.0 == x.0)) {
                    out.extend(head.iter().flat_map(|x| head.iter().map(|y| (y.1, x.0, 1 << 32))));
                }
            }
        }
        out
    }

    /// Wächst ein Typargument der Klasse `d` ohne Ende, wenn die Prüfung auf Übertragbarkeit ihren
    /// Feldern, Basisklassen und Unterklassen folgt? Dann führt ein Weg von ihrem Typ-Parameter zu ihm
    /// zurück, auf dem mehr Ebenen dazukommen als wegfallen (`flows`).
    fn grows(&self, d: DefId, open: bool) -> bool {
        if self.defs[d].tparams.is_empty() {
            return false;
        }
        let flows = self.flows(open);
        let reached = |from: ParamId, back: bool| {
            let mut found = HashSet::from([from]);
            loop {
                let step = |&(p, q, _): &(ParamId, ParamId, i64)| if back { (q, p) } else { (p, q) };
                let next: Vec<_> = flows.iter().map(step).filter(|(p, q)| found.contains(p) && !found.contains(q)).map(|(_, q)| q).collect();
                if next.is_empty() {
                    return found;
                }
                found.extend(next);
            }
        };
        self.defs[d].tparams.iter().any(|&p| {
            let back = reached(p, true);
            let mut depth: HashMap<ParamId, i64> = reached(p, false).into_iter().filter(|q| back.contains(q)).map(|q| (q, 0)).collect();
            // Ohne einen solchen Kreis steht die größte Tiefe nach so vielen Runden fest, wie es
            // Typ-Parameter gibt
            (0..=depth.len()).all(|_| {
                let mut deeper = false;
                for &(p, q, by) in &flows {
                    if let (Some(&x), Some(&y)) = (depth.get(&p), depth.get(&q)) {
                        if x + by > y {
                            depth.insert(q, x + by);
                            deeper = true;
                        }
                    }
                }
                deeper
            })
        })
    }

    /// `grows` für die Klasse `d` des Typs `t`, je Prüfung nur einmal bestimmt
    fn growing(&self, t: &Ty, d: DefId, reach: &mut Reach) -> bool {
        let open = t.mentions_param();
        *reach.grows.entry((d, open)).or_insert_with(|| self.grows(d, open))
    }

    /// R-16.7: Klassen, bei denen die Übertragbarkeit nicht von ihren Feldern abhängt
    fn transfer_fixed(&self, d: DefId) -> Option<bool> {
        let def = &self.defs[d];
        if def.package == "cres.sync" && self.ws.projects[def.project].is_std {
            return Some(matches!(def.name.as_str(), "Thread" | "Task" | "Sender" | "Receiver" | "ThreadPool" | "Select" | "Mutex" | "RwLock" | "AtomicI64" | "AtomicBool"));
        }
        def.ext.is_some().then_some(true)
    }

    fn transferable_in(&self, t: &Ty, reach: &mut Reach) -> bool {
        match t {
            Ty::Error | Ty::Null | Ty::Prim(_) => true,
            Ty::Void | Ty::Func(..) => false,
            // R-4.52: Vor einem kopierbaren Typ ändert `shared` nichts. Von einem gekürzten Rest weiß
            // niemand, ob er kopierbar ist
            Ty::Formed(Form::Shared, x) => self.uncopyable(x) == 0 && !(reach.cut && has_error(x)) && self.transferable_in(x, reach),
            Ty::Formed(Form::Weak, _) => false,
            Ty::Formed(_, x) | Ty::Nullable(x) | Ty::Vector(x) | Ty::Array(x, _) | Ty::Slice(x) => self.transferable_in(x, reach),
            Ty::Tuple(xs) => xs.iter().all(|x| self.transferable_in(x, reach)),
            Ty::Param(p) => self.known(*p) & 1 != 0,
            Ty::Named(d, _) => {
                let room = Self::room(t, reach.levels);
                if Self::deeper(t, room) && self.growing(t, *d, reach) {
                    return self.cut(t, room, reach).is_some_and(|flat| self.transferable_in(&flat, reach));
                }
                if !reach.seen.insert(t.clone()) {
                    return true;
                }
                if reach.seen.len() > Self::TYPES && self.growing(t, *d, reach) {
                    reach.grown += 1;
                    if reach.full() {
                        return false;
                    }
                }
                if let Some(fixed) = self.transfer_fixed(*d) {
                    return fixed;
                }
                match self.defs[*d].kind {
                    DefKind::Enum => self.defs[*d].variants.iter().all(|v| v.fields.iter().all(|f| self.transferable_in(&f.ty, reach))),
                    DefKind::Class => {
                        // jede Unterklasse im Programm: Der Wert kann zur Laufzeit eine sein
                        self.fields_transferable(t, reach)
                            && (0..self.defs.len()).all(|s| {
                                s == *d
                                    || self.defs[s].kind != DefKind::Class
                                    || !self.is_subclass(s, *d)
                                    || self.types_under(s, t).iter().all(|st| self.own_fields_transferable(st, reach))
                            })
                    }
                    DefKind::Mixin => (0..self.defs.len())
                        .all(|c| self.defs[c].kind != DefKind::Class || self.types_under(c, t).iter().all(|ct| self.fields_transferable(ct, reach))),
                }
            }
        }
    }

    /// `Map` und `Set` sind eingebaut: Ihre Werte stehen nicht in Feldern
    fn holds_arguments(&self, d: DefId) -> bool {
        let def = &self.defs[d];
        def.package == "cres.collections" && matches!(def.name.as_str(), "Map" | "Set") && self.ws.projects[def.project].is_std
    }

    /// Felder der Klasse selbst (mit eingesetzten Typargumenten). `Map` und `Set` sind eingebaut
    /// und haben kein Feld für ihre Einträge; ihre Typargumente zählen wie Feldtypen.
    fn own_fields_transferable(&self, t: &Ty, reach: &mut Reach) -> bool {
        let Ty::Named(d, args) = t else { return true };
        if self.holds_arguments(*d) && !args.iter().all(|a| self.transferable_in(a, reach)) {
            return false;
        }
        let map = self.subst_map(*d, args);
        self.defs[*d].fields.iter().filter(|f| !f.is_static).all(|f| self.transferable_in(&f.ty.subst(&map), reach))
    }

    /// Felder der Klasse und ihrer Basisklassen
    fn fields_transferable(&self, t: &Ty, reach: &mut Reach) -> bool {
        let mut cur = Some(t.clone());
        while let Some(c) = cur {
            if !self.own_fields_transferable(&c, reach) {
                return false;
            }
            cur = match &c {
                Ty::Named(d, args) => self.defs[*d].base.as_ref().map(|b| b.subst(&self.subst_map(*d, args))),
                _ => None,
            };
        }
        true
    }

    /// Bringt das Mixin `a` (mit seinen Importen) das Mixin `b` mit?
    fn mixin_includes(&self, a: &Ty, b: &Ty) -> bool {
        if a == b {
            return true;
        }
        let Ty::Named(ad, aargs) = a else { return false };
        let map = self.subst_map(*ad, aargs);
        self.defs[*ad].imports.iter().any(|(i, _)| self.mixin_includes(&i.subst(&map), b))
    }

    pub fn subst_map(&self, def: DefId, args: &[Ty]) -> HashMap<ParamId, Ty> {
        self.defs[def].tparams.iter().copied().zip(args.iter().cloned()).collect()
    }

    /// Alle Obertypen (Basisklassen und Mixins) eines Klassentyps, mit eingesetzten Typargumenten.
    pub fn supertypes(&self, t: &Ty) -> Vec<Ty> {
        let mut out = Vec::new();
        let mut stack = vec![t.clone()];
        while let Some(cur) = stack.pop() {
            let Ty::Named(d, args) = &cur else { continue };
            let map = self.subst_map(*d, args);
            if let Some(b) = &self.defs[*d].base {
                let bt = b.subst(&map);
                if !out.contains(&bt) {
                    out.push(bt.clone());
                    stack.push(bt);
                }
            }
            for (i, _) in &self.defs[*d].imports {
                let it = i.subst(&map);
                if !out.contains(&it) {
                    out.push(it.clone());
                    stack.push(it);
                }
            }
        }
        out
    }

    /// `C <: D` für Klassen- und Mixin-Typen (R-4.22, R-4.43).
    pub fn upcasts(&self, from: &Ty, to: &Ty) -> bool {
        from == to || self.supertypes(from).contains(to)
    }

    pub fn has_default_ctor(&self, def: DefId) -> bool {
        let d = &self.defs[def];
        if d.ctors.is_empty() {
            d.fields.iter().filter(|f| !f.is_static).all(|f| f.has_init || matches!(f.ty, Ty::Nullable(_)))
        } else {
            d.ctors.iter().any(|c| c.params.is_empty())
        }
    }

    /// Verwirft noch nicht geprüfte Verwendungen (nach einer Probeprüfung).
    pub fn drop_pending(&mut self) {
        self.pending.clear();
        self.pending_weak.clear();
    }

    /// Prüft die Constraints aller seit dem letzten Aufruf aufgelösten generischen Typen.
    /// R-16.14: Ein Typ-Parameter, der als Elementtyp eines Kanals dient, darf nicht nullbar
    /// besetzt werden. Die Pflicht tragen die Typ-Parameter von Channel, Sender und Receiver und
    /// jeder Typ-Parameter, der als Typargument für einen solchen geschrieben steht. Nach der
    /// Prüfung aller Rümpfe: Pflichten weiterreichen und die gemerkten Verwendungen prüfen.
    /// Zwischen einer generischen Methode und der Fassung, die ein Aufruf an ihrer Stelle erreicht
    /// (R-7.13, R-7.20), gilt die Pflicht in beide Richtungen.
    pub fn check_non_null(&mut self) {
        for d in 0..self.defs.len() {
            if self.defs[d].kind != DefKind::Class || self.defs[d].package == "cres.core" {
                continue;
            }
            for t in self.supertypes(&Ty::Named(d, Vec::new())) {
                let Ty::Named(o, _) = &t else { continue };
                for x in self.defs[*o].methods.iter().filter(|x| !x.is_static && !x.tparams.is_empty()) {
                    let Some(m) = self.impl_of(d, &t, x.ast.2).and_then(|(via, k)| self.method_at(&via, k)) else { continue };
                    if m.tparams.len() == x.tparams.len() {
                        for (&a, &b) in x.tparams.iter().zip(&m.tparams).filter(|(a, b)| a != b) {
                            self.nn_edges.extend([(a, b), (b, a)]);
                        }
                    }
                }
            }
        }
        for d in 0..self.defs.len() {
            let def = &self.defs[d];
            if def.package == "cres.sync" && matches!(def.name.as_str(), "Channel" | "Sender" | "Receiver") {
                if let Some(tp) = def.tparams.first().copied() {
                    self.tparams[tp].non_null = true;
                }
            }
        }
        let mut changed = true;
        while changed {
            changed = false;
            for (from, to) in self.nn_edges.clone() {
                if self.tparams[to].non_null && !self.tparams[from].non_null {
                    self.tparams[from].non_null = true;
                    changed = true;
                }
            }
        }
        for (file, span, tp, from) in std::mem::take(&mut self.nn_uses) {
            if !self.tparams[tp].non_null || self.is_std_file(file) {
                continue;
            }
            let name = self.tparams[tp].name.clone();
            match from {
                None => self.error(file, span, "R-16.14", format!("The type argument for {name} becomes the element type of a channel and cannot be nullable")),
                Some(q) if !self.tparams[q].non_null => {
                    let qn = self.tparams[q].name.clone();
                    self.error(file, span, "R-16.14", format!("{name} becomes the element type of a channel, but {qn} may be nullable here"));
                }
                _ => {}
            }
        }
    }

    pub fn check_pending(&mut self) {
        for (file, span, ty) in std::mem::take(&mut self.pending_weak) {
            if self.copyable(&ty) {
                let msg = format!("weak requires a type with identity; {} is copyable", self.show(&ty));
                self.error(file, span, "R-4.41", msg);
            }
        }
        let pending = std::mem::take(&mut self.pending);
        for p in pending {
            let here = p.wh.map(|(ps, cs)| (std::mem::replace(&mut self.where_p, ps), std::mem::replace(&mut self.where_c, cs)));
            let tps = self.defs[p.def].tparams.clone();
            let map = self.subst_map(p.def, &p.args);
            // R-16.14: Der Elementtyp eines Kanals ist nicht nullbar (null heißt: Kanal geschlossen).
            let def = &self.defs[p.def];
            let chan = def.package == "cres.sync" && matches!(def.name.as_str(), "Channel" | "Sender" | "Receiver");
            if chan && matches!(p.args.first(), Some(Ty::Nullable(_))) {
                let name = def.name.clone();
                self.error(p.file, p.span, "R-16.14", format!("The element type of {name} cannot be nullable"));
            }
            for (i, tp) in tps.iter().enumerate() {
                let arg = &p.args[i];
                // R-16.14: die Pflicht eines Typ-Parameters, der Elementtyp eines Kanals wird
                match arg {
                    Ty::Param(q) => self.nn_edges.push((*q, *tp)),
                    Ty::Nullable(_) if !chan => self.nn_uses.push((p.file, p.span, *tp, None)),
                    _ => {}
                }
                if arg.is_error() {
                    continue;
                }
                if self.tparams[*tp].needs_new && !self.satisfies_new(arg) {
                    self.error(p.file, p.span, "R-7.25", format!(
                        "{} has no accessible parameterless constructor (new())", self.show(arg)));
                }
                for c in self.tparams[*tp].constraints.clone() {
                    let c = c.subst(&map);
                    if !self.satisfies(arg, &c) {
                        self.error(p.file, p.span, "R-7.26", format!("{} does not satisfy {}{}", self.show(arg), self.show(&c), self.transfer_blocker(arg, &c)));
                    }
                }
            }
            if let Some((ps, cs)) = here {
                self.where_p = ps;
                self.where_c = cs;
            }
        }
    }

    /// `new()` (R-7.25): eine Klasse, die kein natives Handle und keine extern-Klasse ist (R-15.2,
    /// R-15.10), mit einem öffentlichen parameterlosen Konstruktor; `new T()` steht in fremdem Code.
    pub fn satisfies_new(&self, t: &Ty) -> bool {
        match t {
            Ty::Named(d, _) => {
                let def = &self.defs[*d];
                def.kind == DefKind::Class
                    && !def.is_abstract
                    && def.ext.is_none()
                    && self.has_default_ctor(*d)
                    && (def.ctors.is_empty() || def.ctors.iter().any(|c| c.params.is_empty() && c.access == Access::Public))
            }
            Ty::Param(p) => self.param_needs_new(*p),
            Ty::Error => true,
            _ => false,
        }
    }

    // ------------------------------------------------------------ Dateien

    fn check_files(&mut self) {
        let mut mains: HashMap<usize, Vec<(usize, Span)>> = HashMap::new();
        // Bibliothek, der ein Paket gehört (R-11.18): die mit dem längsten Namen
        let mut owners: HashMap<String, String> = HashMap::new();
        for g in &self.ws.files {
            let q = &self.ws.projects[g.project];
            if q.kind == ProjectKind::Library && !q.is_std {
                let best = owners.entry(g.package()).or_insert_with(|| q.name.clone());
                if q.name.len() > best.len() {
                    best.clone_from(&q.name);
                }
            }
        }
        for f in 0..self.ws.files.len() {
            let project = self.ws.files[f].project;
            let proj_single = self.ws.projects[project].single_file;
            let is_std = self.ws.projects[project].is_std;
            let lib = self.ws.projects[project].kind == ProjectKind::Library;
            let pname = self.ws.projects[project].name.clone();
            let unit = self.ws.files[f].unit.clone();
            let package = self.ws.files[f].package();
            let pspan = unit.package.as_ref().map_or(Span { line: 1, col: 0 }, |q| q.span());
            let prefix_ok = package == pname || package.starts_with(&format!("{pname}."));
            let expected = self.ws.files[f].expected_package.clone().filter(|e| *e != package);
            if let Some(expected) = expected {
                let shown = if expected.is_empty() { "no package declaration (root package)".to_string() } else { format!("package {expected};") };
                self.error(f, pspan, "R-11.2", format!("The file requires {shown}"));
            } else if !is_std && (package == "cres" || package.starts_with("cres.")) && !(lib && prefix_ok) {
                // R-11.17: Pakete unter cres gehören der Standardbibliothek, in jedem Projekt; heißt
                // eine Bibliothek selbst so, ist das schon an ihrem Namen gemeldet
                self.error(f, pspan, "R-11.17", format!("The package {package} is reserved for the standard library"));
            } else if lib && !proj_single && !is_std && !prefix_ok {
                self.error(f, pspan, "R-11.18", format!("Packages in library {pname} must start with {pname}"));
            }
            // R-11.18: Ein Paket gehört zu genau einem Projekt. Es gehört der Bibliothek mit dem
            // längeren Namen (alpha und alpha.tools können beide alpha.tools beginnen), nie dem
            // Programm; gemeldet wird beim anderen
            if !package.is_empty() && !is_std && (prefix_ok || !lib) {
                if let Some(other) = owners.get(&package).filter(|n| !lib || n.len() > pname.len()) {
                    self.error(f, pspan, "R-11.18", format!("The package {package} belongs to library {other}"));
                }
            }
            // using (R-11.7, R-11.8, R-11.12)
            for u in &unit.usings {
                let full = u.target.to_dotted();
                match self.by_full.get(&full).copied() {
                    None => {
                        self.error(f, u.span, "R-11.7", format!("Unknown type {full}"));
                    }
                    Some(d) => {
                        if let Err(rule) = self.visibility(d, project) {
                            self.error(f, u.span, rule, format!("{full} cannot be used here"));
                        }
                        if let Some(alias) = &u.alias {
                            let own = self.defs.iter().any(|x| x.project == project && x.package == package && x.name == alias.name);
                            if own {
                                self.error(f, u.span, "R-11.8", format!(
                                    "The name {} shadows a type in its own package", alias.name));
                            }
                        }
                    }
                }
            }
            for d in &unit.decls {
                if let TopDecl::Main(m) = d {
                    mains.entry(project).or_default().push((f, m.span));
                }
            }
        }
        // main (R-11.14)
        for (pi, proj) in self.ws.projects.iter().enumerate() {
            let list = mains.get(&pi).cloned().unwrap_or_default();
            let _ = proj;
            let kind = self.ws.projects[pi].kind;
            let main_file = self.ws.projects[pi].main_file.clone();
            if kind == ProjectKind::Library {
                for (f, s) in &list {
                    self.diags.push(Diag::error(&self.ws.files[*f].path.clone(), *s, "R-11.14", "A library cannot declare main"));
                }
                continue;
            }
            for (k, (f, s)) in list.iter().enumerate() {
                let path = self.ws.files[*f].path.clone();
                if k > 0 {
                    self.diags.push(Diag::error(&path, *s, "R-11.14", "An executable must declare exactly one main"));
                } else if let Some(mf) = &main_file {
                    if !self.ws.projects[pi].single_file && *mf != path {
                        self.diags.push(Diag::error(&path, *s, "R-11.14", "main is not in the file specified by cres.yaml"));
                    }
                }
            }
            if list.is_empty() && !self.ws.projects[pi].single_file {
                if let Some(y) = self.ws.projects[pi].yaml.clone() {
                    self.diags.push(Diag::error(&y, Span { line: 1, col: 0 }, "R-11.14", "The executable has no main"));
                }
            }
        }
    }

    // ------------------------------------------------------------ Klassen

    /// Alle Methoden mit diesem Namen, die ein Typ hat: eigene, aus Mixins, geerbte
    /// (überschriebene nur einmal), mit eingesetzten Typargumenten.
    pub fn methods_of(&self, t: &Ty, name: &str) -> Vec<MethodInfo> {
        self.methods_with(t, name, false)
    }

    /// M45: wie `methods_of`, ohne Methoden mit `mut this`: Für die Quelle rechts von `zip`
    /// (`$seqzN`) meint `at(cursor)` die Methode aus `Iterable` (R-13.9), auch wenn eine eigene
    /// `at` mit gleichen Parametern sie verdeckt (`Map<i64, V>`), wie `for` über die Quelle.
    pub fn methods_with(&self, t: &Ty, name: &str, no_mut: bool) -> Vec<MethodInfo> {
        let mut out: Vec<MethodInfo> = Vec::new();
        let mut types = vec![t.clone()];
        types.extend(self.supertypes(t));
        for ty in types {
            let Ty::Named(d, args) = &ty else { continue };
            let map = self.subst_map(*d, args);
            for m in self.defs[*d].methods.iter().filter(|m| m.name == name && !(no_mut && m.mut_this)) {
                let mut m = m.subst(&map);
                m.via = Some(ty.clone());
                // R-7.13: Eine statische verdeckt eine geerbte mit gleicher Liste (R-7.16), auch wenn
                // sich die Markierungen unterscheiden
                let hides = |o: &MethodInfo| o.is_static && m.is_static && same_lists(o, &m);
                let same = out.iter().position(|o| same_signature(o, &m) || hides(o));
                // R-7.17: Zwei Methoden dieser Klasse, die erst die Typargumente gleich machen. Die
                // eine Anforderung erfüllt, tritt hinter die andere zurück (`Map<i64, V>.at`); sonst
                // bleiben beide, und ein Aufruf ist mehrdeutig
                if let Some(k) = same.filter(|&k| out[k].via == m.via) {
                    match (self.meets_import(*d, out[k].ast.2), self.meets_import(*d, m.ast.2)) {
                        (true, false) => out[k] = m,
                        (false, true) => {}
                        _ => out.push(m),
                    }
                    continue;
                }
                if m.is_static && same.is_some() {
                    continue;
                }
                if let Some(o) = same.map(|k| &mut out[k]) {
                    // nodiscard einer erfüllten Anforderung oder überschriebenen Methode gilt weiter (V-8.2)
                    let nodiscard = o.nodiscard || m.nodiscard;
                    // Eine Mixin-Methode mit Rumpf erfüllt eine Anforderung, tritt aber hinter eine
                    // abstrakte Methode einer Basisklasse zurück, gleich wie weit oben die steht (R-7.20,
                    // F-119)
                    let of_mixin = self.defs[o.owner].kind == DefKind::Mixin;
                    if of_mixin && o.has_body != m.has_body && (m.has_body || self.defs[m.owner].kind == DefKind::Class) {
                        *o = m;
                    }
                    o.nodiscard = nodiscard;
                } else {
                    out.push(m);
                }
            }
        }
        out
    }

    /// Erfüllt die Methode `member` von `d` eine Anforderung eines Mixins, das `d` hat? Verglichen
    /// wird in der Sicht von `d`, vor dem Einsetzen der Typargumente.
    fn meets_import(&self, d: DefId, member: usize) -> bool {
        let Some(m) = self.defs[d].methods.iter().find(|m| m.ast.2 == member) else { return false };
        self.with_supertypes(&Ty::Named(d, Vec::new())).iter().any(|t| {
            let Ty::Named(td, targs) = t else { return false };
            let map = self.subst_map(*td, targs);
            self.defs[*td].kind == DefKind::Mixin
                && self.defs[*td].methods.iter().any(|r| r.name == m.name && !r.has_body && same_signature(&r.subst(&map), m))
        })
    }

    /// `t` und alle Obertypen
    pub fn with_supertypes(&self, t: &Ty) -> Vec<Ty> {
        let mut ts = vec![t.clone()];
        ts.extend(self.supertypes(t));
        ts
    }

    /// Die Obertypen von `d` mit der Definition `owner`, aus Sicht von `d` (auch `d` selbst, ohne
    /// Typargumente: die Typ-Parameter meinen sich selbst). Mehrere gibt es nur, wenn eine Klasse
    /// dasselbe Mixin mit verschiedenen Typargumenten importiert (R-7.20).
    pub fn instances_of(&self, d: DefId, owner: DefId) -> Vec<Ty> {
        self.with_supertypes(&Ty::Named(d, Vec::new())).into_iter().filter(|t| matches!(t, Ty::Named(x, _) if *x == owner)).collect()
    }

    /// Die Fassung, die ein Aufruf der Methode `member` des Obertyps `inst` an einem Objekt der
    /// Klasse `d` erreicht (R-7.13, R-7.20, R-7.22). `inst` steht aus Sicht von `d` da, also `d`
    /// selbst (ohne Typargumente) oder einer seiner Obertypen. Ergebnis: der Obertyp von `d`, der
    /// die Fassung deklariert, und ihre Nummer; `None`, wenn `d` keine Fassung mit Rumpf hat.
    ///
    /// Verglichen wird Stufe für Stufe in der Sicht der Klasse, die die Fassung deklariert, nicht
    /// nach dem Einsetzen aller Typargumente: In `class A<T> { void put(T x); void put(string x); }`
    /// sind es zwei Methoden, auch in einer Unterklasse von `A<string>`.
    pub fn impl_of(&self, d: DefId, inst: &Ty, member: usize) -> Option<(Ty, usize)> {
        let Ty::Named(od, oargs) = inst else { return None };
        let r0 = self.defs[*od].methods.iter().find(|m| m.ast.2 == member)?;
        if *od == d {
            return r0.has_body.then(|| (inst.clone(), member));
        }
        let r = r0.subst(&self.subst_map(*od, oargs));
        // Erreicht ein Aufruf von r die Methode m (R-7.13, R-7.20)? gleicher Name, gleiche
        // Signatur, gleicher mut-Modus
        let meets = |m: &MethodInfo| {
            m.name == r.name && m.has_body && !m.is_static && m.mut_this == r.mut_this && m.tparams.len() == r.tparams.len() && same_signature(&r, m)
        };
        // die eigene Fassung der Klasse
        if let Some(m) = self.defs[d].methods.iter().find(|m| meets(m)) {
            return Some((Ty::Named(d, Vec::new()), m.ast.2));
        }
        let of_mixin = self.defs[*od].kind == DefKind::Mixin;
        let base = self.defs[d].base.clone();
        if of_mixin {
            // aus einem Mixin, das d selbst importiert; eines, das schon die Basisklasse hat, zählt
            // dort (R-7.20: auf mehreren Wegen importiert zählt es einmal)
            let inherited = base.as_ref().map(|b| self.with_supertypes(b)).unwrap_or_default();
            for (i, _) in &self.defs[d].imports {
                for t in self.with_supertypes(i) {
                    let Ty::Named(td, targs) = &t else { continue };
                    if inherited.contains(&t) {
                        continue;
                    }
                    let map = self.subst_map(*td, targs);
                    for m in self.defs[*td].methods.iter().filter(|m| m.name == r.name && m.has_body) {
                        if (t == *inst && m.ast.2 == member) || meets(&m.subst(&map)) {
                            return Some((t.clone(), m.ast.2));
                        }
                    }
                }
            }
        }
        let b = base?;
        let Ty::Named(bd, bargs) = &b else { return None };
        // die Basisklasse, die inst selbst als Obertyp hat, in ihrer eigenen Sicht
        let bm = self.subst_map(*bd, bargs);
        let bself = Ty::Named(*bd, Vec::new());
        let out = |t: &Ty| if *t == bself { b.clone() } else { t.subst(&bm) };
        for tb in self.instances_of(*bd, *od) {
            if out(&tb) != *inst {
                continue;
            }
            if let Some((bv, bk)) = self.impl_of(*bd, &tb, member) {
                return Some((out(&bv), bk));
            }
        }
        // eine Anforderung, die eine geerbte Methode erfüllt
        if of_mixin {
            for m in self.methods_of(&b, &r.name) {
                if meets(&m) {
                    return Some((m.via.clone()?, m.ast.2));
                }
            }
        }
        None
    }

    /// Die Methode `member` des Obertyps `via`, mit dessen Typargumenten.
    pub fn method_at(&self, via: &Ty, member: usize) -> Option<MethodInfo> {
        let Ty::Named(d, args) = via else { return None };
        let mut m = self.defs[*d].methods.iter().find(|m| m.ast.2 == member)?.subst(&self.subst_map(*d, args));
        m.via = Some(via.clone());
        Some(m)
    }

    /// Typ der Elemente, die `for` über einen Wert vom Typ `t` liest (R-13.10): das Typargument von
    /// `Iterable` bzw. `MutIterable` (`mutable`)
    pub fn iterated_by(&self, t: &Ty, mutable: bool) -> Option<Ty> {
        let md = self.std_def(if mutable { "cres.core.MutIterable" } else { "cres.core.Iterable" })?;
        self.with_supertypes(t).into_iter().find_map(|s| match s {
            Ty::Named(d, args) if d == md => args.into_iter().next(),
            _ => None,
        })
    }

    /// R-13.10: die Fassung der Methode `name` aus `Iterable` (`begin`, `done`, `next`, `at`) bzw.
    /// `MutIterable` (`atMut`), die `for` an einem Objekt der Klasse `d` ruft, aus Sicht von `d`
    pub fn iter_method_of(&self, d: DefId, name: &str) -> Option<MethodInfo> {
        let md = self.std_def(if name == "atMut" { "cres.core.MutIterable" } else { "cres.core.Iterable" })?;
        let inst = self.instances_of(d, md).into_iter().next()?;
        let m = self.defs[md].methods.iter().find(|m| m.name == name)?;
        let (via, member) = self.impl_of(d, &inst, m.ast.2)?;
        self.method_at(&via, member)
    }

    /// Haben die Typ-Parameter der Methoden `m` und `x` (gleich viele) dieselben Schranken
    /// (R-7.13)? Verglichen wird aus der Sicht, aus der beide dastehen (`via`).
    fn same_bounds(&self, m: &MethodInfo, x: &MethodInfo) -> bool {
        let names: HashMap<ParamId, Ty> = m.tparams.iter().zip(&x.tparams).map(|(&a, &b)| (a, Ty::Param(b))).collect();
        let bounds = |m: &MethodInfo, p: ParamId| -> Vec<Ty> {
            let view = match &m.via {
                Some(Ty::Named(d, args)) => self.subst_map(*d, args),
                _ => HashMap::new(),
            };
            self.tparams[p].constraints.iter().map(|c| c.subst(&view)).collect()
        };
        m.tparams.iter().zip(&x.tparams).all(|(&p, &q)| {
            let a: Vec<Ty> = bounds(m, p).iter().map(|c| c.subst(&names)).collect();
            let b = bounds(x, q);
            let within = |a: &[Ty], b: &[Ty]| a.iter().all(|c| b.contains(c) || c.is_error());
            self.tparams[p].needs_new == self.tparams[q].needs_new && within(&a, &b) && within(&b, &a)
        })
    }

    /// Was der Methode `m` fehlt, um `b` zu überschreiben (R-7.13).
    fn override_problem(&self, m: &MethodInfo, b: &MethodInfo) -> Option<&'static str> {
        let am = aligned_to(m, b);
        if m.tparams.len() != b.tparams.len() || !same_param_types_of(b, m) {
            Some("overrides a method with different type parameters")
        } else if !same_params(&b.params, &am.params) || b.mut_this != m.mut_this {
            Some("overrides a method with different borrowing")
        } else if b.ret != am.ret && !b.ret.ty().is_error() && !am.ret.ty().is_error() {
            Some("overrides a method with a different return type")
        } else if !self.same_bounds(m, b) {
            Some("overrides a method with different type parameter constraints")
        } else if access_rank(m.access) < access_rank(b.access) {
            Some("cannot reduce visibility when overriding a method")
        } else {
            None
        }
    }

    /// R-7.20: Die Methode der Klasse `def`, die die Anforderung `r` des Obertyps `inst` erfüllt
    /// (mit den Typargumenten von `inst`; dieselbe Fassung ruft zur Laufzeit ein Aufruf über
    /// `inst`), auch wenn sie nicht `public` ist.
    fn fulfilling(&self, def: DefId, inst: &Ty, r: &MethodInfo) -> Option<MethodInfo> {
        let (via, member) = self.impl_of(def, inst, r.ast.2)?;
        let seen = MethodInfo { via: Some(inst.clone()), ..r.clone() };
        self.method_at(&via, member).filter(|c| fulfils(&aligned_to(c, r), r) && self.same_bounds(c, &seen))
    }

    /// Hat die Methode `c` genau die Signatur der Anforderung `r` samt den Schranken, auch ohne Rumpf?
    /// Beide mit dem Typ, aus dessen Sicht sie dastehen (`via`).
    fn same_as(&self, c: &MethodInfo, r: &MethodInfo) -> bool {
        c.tparams.len() == r.tparams.len() && same_head(&aligned_to(c, r), r) && self.same_bounds(c, r)
    }

    /// Die Methoden der Typen `ts` mit Namen und Parameterliste (R-7.16) von `m`, auch verdeckte und
    /// überschriebene; keine statischen.
    fn alike(&self, ts: &[Ty], m: &MethodInfo) -> Vec<MethodInfo> {
        let mut out = Vec::new();
        for t in ts {
            let Ty::Named(d, args) = t else { continue };
            let map = self.subst_map(*d, args);
            for x in self.defs[*d].methods.iter().filter(|x| !x.is_static && x.name == m.name) {
                let x = MethodInfo { via: Some(t.clone()), ..x.subst(&map) };
                if same_lists(&x, m) {
                    out.push(x);
                }
            }
        }
        out
    }

    /// R-7.13: Geerbt sein können mehrere Methoden mit der Parameterliste von `m`: zwei, die erst die
    /// Typargumente gleich machen, oder eine abstrakte und die eines Mixins. `m` überschreibt alle und
    /// muss zu jeder passen. `ts` sind die Obertypen, `visible` die nicht verdeckten geerbten Methoden.
    /// Ergebnis: Trägt eine `nodiscard`, ist eine nicht überschreibbar, und was fehlt `m`?
    fn overridden(&self, ts: &[Ty], visible: &[MethodInfo], m: &MethodInfo) -> (bool, bool, Option<&'static str>) {
        let over = self.alike(ts, m);
        // die eines Mixins nur, wenn sie nicht verdeckt ist
        let fixed = |b: &MethodInfo| !b.overridable() && (self.defs[b.owner].kind == DefKind::Class || visible.iter().any(|x| x.via == b.via && x.ast.2 == b.ast.2));
        (over.iter().any(|b| b.nodiscard), over.iter().any(fixed), over.iter().find_map(|b| self.override_problem(m, b)))
    }

    /// R-7.20: Eine abstrakte Klasse darf Anforderungen offen lassen. Neben einer Anforderung darf aber
    /// keine Methode mit derselben Parameterliste stehen, die nicht `public` ist (F-113) oder, solange
    /// die Anforderung offen ist, eine andere Signatur hat (F-115): eigen, geerbt oder aus einem
    /// anderen Mixin. Neben einer Mixin-Methode mit Rumpf darf keine geerbte abstrakte mit derselben
    /// Parameterliste stehen, zu der sie nicht passt (F-117) oder die nicht `public` ist (F-116).
    /// `fresh` sind die Mixins, die erst diese Klasse mitbringt.
    fn check_abstract(&mut self, def: DefId, fresh: &[(Ty, DefId, Span)], before: usize) {
        let d = self.defs[def].clone();
        let file = d.file;
        // die Mixins, die vor dem gerade betrachteten da sind, und dieses selbst
        let mut mixins: Vec<Ty> = d.base.as_ref().map(|b| self.with_supertypes(b)).unwrap_or_default();
        mixins.retain(|t| matches!(t, Ty::Named(i, _) if self.defs[*i].kind == DefKind::Mixin));
        // die geerbten Methoden, an denen schon ein Import gescheitert ist
        let mut told: Vec<(DefId, usize)> = Vec::new();
        for (t, md, ispan) in fresh {
            mixins.push(t.clone());
            let mixin = self.defs[*md].name.clone();
            let methods: Vec<MethodInfo> = self.defs[*md].methods.iter().map(|m| m.ast.2).filter_map(|i| self.method_at(t, i)).collect();
            for m in methods {
                // eine statische mit dem Namen ist schon gemeldet (R-7.16)
                if d.methods.iter().any(|x| x.is_static && x.name == m.name) {
                    continue;
                }
                let own = self.alike(&[Ty::Named(def, d.tparams.iter().map(|&p| Ty::Param(p)).collect())], &m);
                let inherited: Vec<MethodInfo> = d.base.iter().flat_map(|b| self.methods_of(b, &m.name)).filter(|x| !x.is_static && same_lists(x, &m)).collect();
                if inherited.iter().any(|c| told.contains(&(c.owner, c.ast.2))) {
                    continue;
                }
                if m.has_body {
                    // neben einer eigenen gilt R-7.21
                    if !own.is_empty() {
                        continue;
                    }
                    let fits = |c: &MethodInfo| self.override_problem(&m, c).is_none();
                    if let Some(c) = inherited.iter().find(|c| !c.has_body && (c.access != Access::Public || !fits(c))) {
                        let base = self.defs[c.owner].name.clone();
                        let msg = if fits(c) {
                            format!("The inherited {} of {base} has the same signature as {} of {mixin} and must be public", c.name, m.name)
                        } else {
                            format!("The inherited {} of {base} has the same parameter list as {} of {mixin}, but a different signature", c.name, m.name)
                        };
                        self.error(file, *ispan, "R-7.20", msg);
                        told.push((c.owner, c.ast.2));
                        continue;
                    }
                } else if let Some(c) = own.iter().chain(&inherited).find(|c| self.same_as(c, &m)) {
                    // über das Mixin ruft sie jeder, seine Methoden sind public (R-7.18)
                    if c.access == Access::Public {
                        continue;
                    }
                    if c.owner != def {
                        told.push((c.owner, c.ast.2));
                        self.error(file, *ispan, "R-7.20", format!("The inherited {} of {} satisfies a requirement of a mixin and must be public",
                            c.name, self.defs[c.owner].name));
                    } else if !self.diags[before..].iter().any(|x| x.span == c.span) {
                        self.error(file, c.span, "R-7.20", format!("{} satisfies a requirement of a mixin and must be public", c.name));
                    }
                    continue;
                } else if self.is_open(def, &m) {
                    if let Some(c) = own.first() {
                        if !self.diags[before..].iter().any(|x| x.span == c.span) {
                            self.error(file, c.span, "R-7.20", format!("{} has the same parameter list as the requirement {} of {mixin}, but a different signature", c.name, m.name));
                        }
                        continue;
                    }
                    if let Some(c) = inherited.first() {
                        told.push((c.owner, c.ast.2));
                        self.error(file, *ispan, "R-7.20", format!("The inherited {} of {} has the same parameter list as the requirement {} of {mixin}, but a different signature",
                            c.name, self.defs[c.owner].name, m.name));
                        continue;
                    }
                }
                // zwei Mixins: Der Fehler steht am Import, der das zweite mitbringt
                let clash = self.alike(&mixins, &m).into_iter().find(|o| {
                    !m.has_body && !self.same_as(o, &m) && self.is_open(def, &m) || !o.has_body && !self.same_as(&m, o) && self.is_open(def, o)
                });
                if let Some(o) = clash {
                    self.error(file, *ispan, "R-7.20", format!("{} of {mixin} and {} of {} have the same parameter list, but different signatures",
                        m.name, o.name, self.defs[o.owner].name));
                }
            }
        }
    }

    /// R-7.14: Erst die Typargumente der Basisklasse können zwei geerbte Methoden gleich machen. Was
    /// nebeneinander nicht stehen darf (R-7.20), ist dann an der abstrakten Klasse ein Fehler, die sie
    /// einsetzt (F-118): an ihrem Kopf, denn sie hat dazu weder eine eigene Methode noch einen Import.
    fn check_type_args(&mut self, def: DefId) {
        let d = self.defs[def].clone();
        let Some(Ty::Named(bd, bargs)) = &d.base else { return };
        // ein unbekanntes Typargument ist schon gemeldet
        if bargs.is_empty() || bargs.iter().any(has_error) {
            return;
        }
        let map = self.subst_map(*bd, bargs);
        let plain = Ty::Named(*bd, self.defs[*bd].tparams.iter().map(|&p| Ty::Param(p)).collect());
        // jede geerbte Methode aus Sicht der Basisklasse und aus Sicht dieser Klasse
        let mut all: Vec<(MethodInfo, MethodInfo)> = Vec::new();
        for t in self.with_supertypes(&plain) {
            let Ty::Named(td, _) = &t else { continue };
            for i in self.defs[*td].methods.iter().filter(|m| !m.is_static).map(|m| m.ast.2) {
                all.extend(self.method_at(&t, i).zip(self.method_at(&t.subst(&map), i)));
            }
        }
        for (k, (x0, x)) in all.iter().enumerate() {
            for (y0, y) in &all[k + 1..] {
                if x.name != y.name || same_lists(x0, y0) || !same_lists(x, y) {
                    continue;
                }
                // neben einer eigenen gilt R-7.13
                if d.methods.iter().any(|m| m.name == x.name && (m.is_static || same_lists(m, x))) {
                    continue;
                }
                if let Some(why) = self.at_odds(def, x, y).or_else(|| self.at_odds(def, y, x)) {
                    self.error(d.file, d.span, "R-7.14", format!("With the type arguments of {}, {why}", self.defs[*bd].name));
                    return;
                }
            }
        }
    }

    /// Warum darf die Methode `r` ohne Rumpf in der abstrakten Klasse `def` nicht neben `o` mit
    /// derselben Parameterliste stehen (R-7.20)?
    fn at_odds(&self, def: DefId, r: &MethodInfo, o: &MethodInfo) -> Option<String> {
        let of_mixin = |m: &MethodInfo| self.defs[m.owner].kind == DefKind::Mixin;
        let name = |m: &MethodInfo| format!("{} of {}", m.name, self.defs[m.owner].name);
        let hidden = |m: &MethodInfo, by: &MethodInfo| {
            (m.access != Access::Public).then(|| format!("{} has the same signature as {} and must be public", name(m), name(by)))
        };
        if r.has_body {
            return None;
        }
        // die Sichtbarkeit zählt hier nicht zur Signatur
        let fits = self.override_problem(&MethodInfo { access: r.access, ..o.clone() }, r).is_none();
        if fits && of_mixin(r) && o.access != Access::Public {
            return hidden(o, r);
        }
        if !self.is_open(def, r) {
            return None;
        }
        // hinter einer abstrakten Methode steht der Rumpf eines Mixins zurück (F-119)
        if fits && !of_mixin(r) && of_mixin(o) {
            return hidden(r, o);
        }
        (!fits || !o.overridable()).then(|| format!("{} and {} have the same parameter list, and no subclass can satisfy both", name(r), name(o)))
    }

    /// Erfüllt in der Klasse `def` nichts die Anforderung `r` (mit `via`)?
    fn is_open(&self, def: DefId, r: &MethodInfo) -> bool {
        r.via.as_ref().is_some_and(|t| self.fulfilling(def, t, r).is_none())
    }

    pub fn field_of(&self, t: &Ty, name: &str) -> Option<(FieldInfo, DefId)> {
        let mut types = vec![t.clone()];
        types.extend(self.supertypes(t));
        for ty in types {
            let Ty::Named(d, args) = &ty else { continue };
            let map = self.subst_map(*d, args);
            if let Some(f) = self.defs[*d].fields.iter().find(|f| f.name == name) {
                let mut f = f.clone();
                f.ty = f.ty.subst(&map);
                return Some((f, *d));
            }
        }
        None
    }

    pub fn is_subclass(&self, sub: DefId, sup: DefId) -> bool {
        let mut cur = Some(sub);
        while let Some(c) = cur {
            if c == sup {
                return true;
            }
            cur = match &self.defs[c].base {
                Some(Ty::Named(b, _)) => Some(*b),
                _ => None,
            };
        }
        false
    }

    fn check_defs(&mut self) {
        // R-15.3: (Bibliothek, Symbol) → Signatur der ersten Deklaration
        let mut symbols: HashMap<(String, String), String> = HashMap::new();
        for def in 0..self.defs.len() {
            if self.is_std_file(self.defs[def].file) {
                continue;
            }
            if self.defs[def].ext.is_some() {
                self.check_extern(def, &mut symbols);
                if self.defs[def].export {
                    self.check_export(def);
                }
                continue;
            }
            match self.defs[def].kind {
                DefKind::Class => self.check_class(def),
                DefKind::Mixin => self.check_mixin(def),
                DefKind::Enum => {}
            }
            if self.defs[def].export {
                self.check_export(def);
            }
        }
        // R-15.19: ein Eintrag in nativeLibraries, den keine extern-Deklaration des Projekts nennt
        for pi in 0..self.ws.projects.len() {
            let Some(yaml) = self.ws.projects[pi].yaml.clone() else { continue };
            if self.ws.projects[pi].is_std {
                continue;
            }
            for k in 0..self.ws.projects[pi].native_libs.len() {
                let lib = self.ws.projects[pi].native_libs[k].name.clone();
                let line = self.ws.projects[pi].native_libs[k].line;
                let named = self.defs.iter().any(|d| d.project == pi && d.ext.as_ref().is_some_and(|e| e.lib == lib));
                if !named {
                    let mut d = Diag::error(&yaml, Span { line, col: 0 }, "R-15.19",
                        format!("No extern declaration of the project names the C library \"{lib}\""));
                    d.warning = true;
                    self.diags.push(d);
                }
            }
        }
    }

    /// Kapitel 15: extern-Klassen und Handle-Typen.
    fn check_extern(&mut self, def: DefId, symbols: &mut HashMap<(String, String), String>) {
        let d = self.defs[def].clone();
        let file = d.file;
        let Some(ext) = d.ext.clone() else { return };
        // R-15.13
        if !self.ws.projects[d.project].native {
            self.error(file, d.span, "R-15.13", format!(
                "{} declares C functions, but the project is not native (native: true in cres.yaml)", d.name));
        }
        // R-15.4
        let valid = !ext.lib.is_empty() && ext.lib.chars().all(|c| c.is_ascii_alphanumeric() || matches!(c, '_' | '-' | '.'));
        if !valid {
            self.error(file, ext.lib_span, "R-15.4", format!("Invalid library name \"{}\"", ext.lib));
        }
        if let Some(free) = &ext.handle_free {
            // R-15.3: Die Freigabefunktion zählt wie die Deklaration `static void NAME(own H)`
            let span = match self.decl(def) {
                TopDecl::Class(c) => c.handle_free.as_ref().map_or(d.span, |i| i.span),
                _ => d.span,
            };
            let lib = self.ws.library_id(d.project, &ext.lib);
            if let Some(why) = symbol_problem(free) {
                self.error(file, span, "R-15.3", why);
            } else if symbols.contains_key(&(lib.clone(), format!("{free}\nother"))) {
                self.error(file, span, "R-15.3", free_problem(free, &ext.lib));
            }
            symbols.insert((lib, format!("{free}\nfree")), String::new());
            return;
        }
        // R-15.2
        if d.is_abstract {
            self.error(file, d.span, "R-15.2", "An extern class cannot be abstract");
        }
        if !d.tparams.is_empty() {
            self.error(file, d.span, "R-15.2", "An extern class cannot have type parameters");
        }
        if d.base.is_some() {
            self.error(file, d.span, "R-15.2", "An extern class cannot have a base class");
        }
        if let TopDecl::Class(c) = self.decl(def) {
            for m in &c.members {
                let what = match m {
                    ClassMember::Field(f) => Some((f.name.span, "fields")),
                    ClassMember::Constructor(k) => Some((k.span, "constructors")),
                    ClassMember::Destructor(_, s) => Some((*s, "a destructor")),
                    ClassMember::Copy(_, _, s) => Some((*s, "copy")),
                    ClassMember::Import(tn) => Some((tn.name.span(), "mixin imports")),
                    _ => None,
                };
                if let Some((span, what)) = what {
                    self.error(file, span, "R-15.2", format!("An extern class cannot have {what}"));
                }
            }
        }
        for (i, m) in d.methods.iter().enumerate() {
            if !m.is_static || m.has_body || !m.tparams.is_empty() || m.mut_this {
                let why = if !m.is_static {
                    "must be static"
                } else if m.has_body {
                    "cannot have a body"
                } else if m.mut_this {
                    "cannot be mut"
                } else {
                    "cannot have type parameters"
                };
                self.error(file, m.span, "R-15.2", format!("Method {} of an extern class {why}", m.name));
                continue;
            }
            // R-15.3: kein Überladen
            if d.methods[..i].iter().any(|o| o.name == m.name) {
                self.error(file, m.span, "R-15.3", format!("The C symbol {} is declared more than once", m.name));
                continue;
            }
            if let Some(why) = symbol_problem(&m.name) {
                self.error(file, m.span, "R-15.3", why);
                continue;
            }
            // R-15.6
            if let Some((rule, why)) = self.extern_signature_problem(m) {
                self.error(file, m.span, rule, format!("Method {}: {why}", m.name));
                continue;
            }
            let sig = self.extern_signature(m);
            let lib = self.ws.library_id(d.project, &ext.lib);
            if !is_free_function(m) {
                if symbols.contains_key(&(lib.clone(), format!("{}\nfree", m.name))) {
                    self.error(file, m.span, "R-15.3", free_problem(&m.name, &ext.lib));
                    continue;
                }
                symbols.insert((lib.clone(), format!("{}\nother", m.name)), String::new());
            }
            let key = (lib, m.name.clone());
            match symbols.get(&key) {
                Some(other) if *other != sig => {
                    self.error(file, m.span, "R-15.3", format!(
                        "The C symbol {} of library \"{}\" is already declared with a different signature", m.name, ext.lib));
                }
                Some(_) => {}
                None => {
                    symbols.insert(key, sig);
                }
            }
        }
    }

    /// Textform einer Signatur zum Vergleich nach R-15.3.
    fn extern_signature(&self, m: &MethodInfo) -> String {
        let ps: Vec<String> = m.params.iter().map(|p| format!("{:?} {}", p.mode, self.show(&p.ty))).collect();
        format!("{}({})", self.show(&m.ret.ty()), ps.join(", "))
    }

    /// R-15.6: erlaubte Typen an der Grenze zu C.
    /// Regel und Grund, falls die Signatur nicht nach C passt (R-15.6; byte[] nach R-15.9).
    fn extern_signature_problem(&self, m: &MethodInfo) -> Option<(&'static str, String)> {
        use cres_syntax::ast::Primitive as P;
        for p in &m.params {
            let ok = match &p.ty {
                Ty::Prim(P::Char) => false,
                Ty::Prim(_) => p.mode == Mode::Read,
                Ty::Vector(el) => matches!(el.as_ref(), Ty::Prim(P::Byte)) && p.mode != Mode::Own,
                Ty::Named(d, _) => self.defs[*d].is_handle(),
                Ty::Func(ps, r) if p.mode != Mode::Mut => {
                    // R-15.24: Rückruf
                    if let Some(why) = self.callback_problem(ps, r) {
                        return Some(("R-15.24", format!("parameter {}: {why}", p.name)));
                    }
                    true
                }
                _ => false,
            };
            if !ok {
                let mode = match p.mode {
                    Mode::Mut => "mut ",
                    Mode::Own => "own ",
                    Mode::Read => "",
                };
                let rule = if self.is_byte_array(&p.ty) { "R-15.9" } else { "R-15.6" };
                return Some((rule, format!("parameter {} of type {mode}{} cannot be passed to C", p.name, self.show(&p.ty))));
            }
        }
        let ok = match &m.ret {
            Ret::Void => true,
            Ret::Ref(..) => false,
            Ret::Val(t) => match t {
                Ty::Prim(P::Char) => false,
                Ty::Prim(_) => true,
                Ty::Nullable(x) => match x.as_ref() {
                    Ty::Prim(P::String) => true,
                    Ty::Named(d, _) => self.defs[*d].is_handle(),
                    _ => false,
                },
                Ty::Named(d, _) => self.defs[*d].is_handle(),
                _ => false,
            },
        };
        if !ok {
            let rule = if self.is_byte_array(&m.ret.ty()) { "R-15.9" } else { "R-15.6" };
            return Some((rule, format!("return type {} cannot be returned from C", self.show(&m.ret.ty()))));
        }
        // R-15.29: höchstens 24 Parameter in C
        let count: usize = m.params.iter().map(|p| match &p.ty {
            Ty::Vector(_) => 2,
            Ty::Func(..) => if p.mode == Mode::Own { 3 } else { 2 },
            _ => 1,
        }).sum();
        if count > 24 {
            return Some(("R-15.29", format!("the C function has {count} parameters; at most 24 are allowed")));
        }
        None
    }

    /// Grund, falls der Funktionstyp kein Rückruf nach R-15.24 sein kann.
    fn callback_problem(&self, ps: &[crate::ty::FParam], r: &Ty) -> Option<String> {
        use cres_syntax::ast::Primitive as P;
        let mut count = 1;
        for a in ps {
            if a.mode != Mode::Read {
                return Some("a callback cannot have mut or own parameters".into());
            }
            let ok = match &a.ty {
                Ty::Prim(P::Char) => false,
                Ty::Prim(_) => true,
                Ty::Nullable(x) => matches!(x.as_ref(), Ty::Prim(P::String)),
                Ty::Vector(el) => {
                    count += 1;
                    matches!(el.as_ref(), Ty::Prim(P::Byte))
                }
                _ => false,
            };
            if !ok {
                return Some(format!("a value of type {} cannot be passed from C to a callback", self.show(&a.ty)));
            }
            count += 1;
        }
        let ok = match r {
            Ty::Void => true,
            Ty::Prim(P::Char | P::String) => false,
            Ty::Prim(_) => true,
            _ => false,
        };
        if !ok {
            return Some(format!("a callback cannot return a value of type {} to C", self.show(r)));
        }
        if count > 24 {
            return Some(format!("the callback has {count} parameters in C; at most 24 are allowed"));
        }
        None
    }

    fn is_byte_array(&self, t: &Ty) -> bool {
        use cres_syntax::ast::Primitive as P;
        match t {
            Ty::Nullable(x) => self.is_byte_array(x),
            Ty::Vector(el) => matches!(el.as_ref(), Ty::Prim(P::Byte)),
            _ => false,
        }
    }

    fn check_mixin(&mut self, def: DefId) {
        let before = self.diags.len();
        let file = self.defs[def].file;
        for m in self.defs[def].methods.clone() {
            if m.is_static {
                self.error(file, m.span, "R-7.18", "A mixin cannot declare static methods");
            }
            if m.nodiscard && m.ret == Ret::Void {
                self.error(file, m.span, "R-8.15", "nodiscard is not allowed on a void method");
            }
        }
        self.check_overloads(def);
        self.check_imports(def, before);
    }

    /// R-7.20: Zwei Methoden eines Mixins mit derselben Parameterliste, von denen es mindestens eine
    /// importiert, müssen sich vertragen: Eine Klasse, die es importiert, braucht eine Methode, die zu
    /// beiden passt (F-117). Der Fehler steht an der eigenen Methode, sonst am späteren Import.
    fn check_imports(&mut self, def: DefId, before: usize) {
        let d = self.defs[def].clone();
        let itself = [Ty::Named(def, d.tparams.iter().map(|&p| Ty::Param(p)).collect())];
        let mut seen: Vec<Ty> = Vec::new();
        for (it, ispan) in &d.imports {
            for t in self.with_supertypes(it) {
                let Ty::Named(md, _) = &t else { continue };
                // auf mehreren Wegen importiert zählt es einmal
                if seen.contains(&t) {
                    continue;
                }
                seen.push(t.clone());
                let mixin = self.defs[*md].name.clone();
                let methods: Vec<MethodInfo> = self.defs[*md].methods.iter().map(|m| m.ast.2).filter_map(|i| self.method_at(&t, i)).collect();
                for m in methods {
                    let clash = |ts: &[Ty]| self.alike(ts, &m).into_iter().find(|o| self.override_problem(o, &m).is_some());
                    if let Some(c) = clash(&itself) {
                        if !self.diags[before..].iter().any(|x| x.span == c.span) {
                            self.error(d.file, c.span, "R-7.20", format!("{} has the same parameter list as {} of {mixin}, but a different signature", c.name, m.name));
                        }
                    } else if let Some(o) = clash(&seen) {
                        self.error(d.file, *ispan, "R-7.20", format!("{} of {mixin} and {} of {} have the same parameter list, but different signatures",
                            m.name, o.name, self.defs[o.owner].name));
                    }
                }
            }
        }
    }

    /// R-7.16: gleichnamige Methoden einer Klasse oder eines Mixins
    fn check_overloads(&mut self, def: DefId) {
        let file = self.defs[def].file;
        let methods = self.defs[def].methods.clone();
        for (i, m) in methods.iter().enumerate() {
            for o in methods[..i].iter().filter(|o| o.name == m.name) {
                if o.is_static != m.is_static {
                    if self.defs[def].kind == DefKind::Class {
                        self.error(file, m.span, "R-7.16", format!("A static and an instance method share the name {}", m.name));
                    }
                    break;
                }
                if !same_lists(o, m) {
                    continue;
                }
                let msg = if !same_param_types_of(o, m) {
                    "differs only in its type parameters"
                } else if !same_signature(o, m) {
                    "differs only in the ownership or borrowing of its parameters"
                } else if o.ret != aligned_to(m, o).ret {
                    "differs only in return type"
                } else {
                    "is declared more than once"
                };
                self.error(file, m.span, "R-7.16", format!("Method {} {msg}", m.name));
                break;
            }
        }
    }

    fn check_class(&mut self, def: DefId) {
        let before = self.diags.len();
        let file = self.defs[def].file;
        let d = self.defs[def].clone();

        // R-7.1: eindeutige Namen
        let mut seen_fields: HashMap<String, Span> = HashMap::new();
        let mut base_methods: Vec<String> = Vec::new();
        if let Some(b) = &d.base {
            let mut types = vec![b.clone()];
            types.extend(self.supertypes(b));
            for t in types {
                if let Ty::Named(bd, _) = t {
                    for f in &self.defs[bd].fields {
                        seen_fields.entry(f.name.clone()).or_insert(f.span);
                    }
                    for m in &self.defs[bd].methods {
                        if !base_methods.contains(&m.name) {
                            base_methods.push(m.name.clone());
                        }
                    }
                }
            }
        }
        // die Mixins, die erst diese Klasse mitbringt, mit der Stelle des Imports: Ein Mixin, das
        // schon die Basisklasse hat, zählt dort (R-7.20)
        let inherited_tys: Vec<Ty> = d.base.as_ref().map(|b| self.with_supertypes(b)).unwrap_or_default();
        let mut fresh: Vec<(Ty, DefId, Span)> = Vec::new();
        let mut mixin_names: HashSet<String> = HashSet::new();
        for (it, ispan) in &d.imports {
            for t in self.with_supertypes(it) {
                let Ty::Named(md, _) = &t else { continue };
                if inherited_tys.contains(&t) || fresh.iter().any(|(x, _, _)| *x == t) {
                    continue;
                }
                mixin_names.extend(self.defs[*md].methods.iter().map(|m| m.name.clone()));
                fresh.push((t.clone(), *md, *ispan));
            }
        }
        // geerbte Felder gegen eigene Methoden, geerbte und importierte Methoden gegen eigene
        // Felder, importierte Methoden gegen geerbte Felder
        for m in &d.methods {
            if seen_fields.contains_key(&m.name) {
                self.error(file, m.span, "R-7.1", format!("A field and a method share the name {}", m.name));
            }
        }
        for f in &d.fields {
            if base_methods.contains(&f.name) || mixin_names.contains(&f.name) {
                self.error(file, f.span, "R-7.1", format!("A field and a method share the name {}", f.name));
            }
        }
        for (_, md, ispan) in &fresh {
            for m in self.defs[*md].methods.clone() {
                if seen_fields.contains_key(&m.name) {
                    self.error(file, *ispan, "R-7.1", format!("A field and a method share the name {}", m.name));
                }
            }
        }
        for f in &d.fields {
            if seen_fields.contains_key(&f.name) {
                self.error(file, f.span, "R-7.1", format!("Field {} is already declared", f.name));
            }
            seen_fields.insert(f.name.clone(), f.span);
        }
        for m in &d.methods {
            if let Some(fs) = d.fields.iter().find(|f| f.name == m.name) {
                let at = if fs.span > m.span { fs.span } else { m.span };
                self.error(file, at, "R-7.1", format!("A field and a method share the name {}", m.name));
            }
        }

        // R-13.14, R-13.17, R-13.18: Diese Klassen halten ihren Inhalt im Platz der Felder des Objekts
        if d.kind == DefKind::Class && d.base.is_some() {
            for (full, rule) in [("cres.collections.Map", "R-13.17"), ("cres.collections.Set", "R-13.18"), ("cres.text.StringBuilder", "R-13.14")] {
                let Some(kd) = self.std_def(full).filter(|&kd| self.is_subclass(def, kd)) else { continue };
                let base = self.defs[kd].name.clone();
                for f in d.fields.iter().filter(|f| !f.is_static) {
                    self.error(file, f.span, rule, format!("A class derived from {base} cannot have fields of its own"));
                }
            }
        }

        // R-16.10: Eine Exception kann mit join() in einen anderen Thread gelangen.
        if d.kind == DefKind::Class {
            if let Some(ex) = self.std_def("cres.core.Exception") {
                if self.is_subclass(def, ex) {
                    for f in d.fields.iter().filter(|f| !f.is_static) {
                        if !self.transferable(&f.ty) {
                            let msg = format!("Field {} of the exception class {} is not transferable to another thread (no shared, weak or function values)", f.name, d.name);
                            self.error(file, f.span, "R-16.10", msg);
                        }
                    }
                }
            }
        }

        // V-8.2: nodiscard an void
        for m in &d.methods {
            if m.nodiscard && m.ret == Ret::Void {
                self.error(file, m.span, "R-8.15", "nodiscard is not allowed on a void method");
            }
        }

        // R-7.16: Überladen, auch zusammen mit geerbten und importierten Methoden
        self.check_overloads(def);
        let mut base_statics: HashSet<String> = HashSet::new();
        let mut base_instances: HashSet<String> = HashSet::new();
        for t in &inherited_tys {
            if let Ty::Named(bd, _) = t {
                for m in &self.defs[*bd].methods {
                    if m.is_static { base_statics.insert(m.name.clone()) } else { base_instances.insert(m.name.clone()) };
                }
            }
        }
        for m in &d.methods {
            let clash = if m.is_static { base_instances.contains(&m.name) || mixin_names.contains(&m.name) } else { base_statics.contains(&m.name) };
            if clash {
                self.error(file, m.span, "R-7.16", format!("A static and an instance method share the name {}", m.name));
            }
        }
        for (_, md, ispan) in &fresh {
            for m in self.defs[*md].methods.clone() {
                if base_statics.contains(&m.name) {
                    self.error(file, *ispan, "R-7.16", format!("A static and an instance method share the name {}", m.name));
                }
            }
        }
        for (i, c) in d.ctors.iter().enumerate() {
            if d.ctors[..i].iter().any(|o| same_param_types(&o.params, &c.params)) {
                self.error(file, c.span, "R-7.16", "A constructor with the same parameter types is already declared");
            }
        }

        // R-7.13: Überschreiben
        let inherited: Vec<MethodInfo> = match &d.base {
            Some(b) => d.methods.iter().flat_map(|m| self.methods_of(b, &m.name)).collect(),
            None => Vec::new(),
        };
        let mixin_methods: Vec<MethodInfo> = d
            .imports
            .iter()
            .flat_map(|(t, _)| {
                let mut ts = vec![t.clone()];
                ts.extend(self.supertypes(t));
                ts
            })
            .flat_map(|t| match &t {
                Ty::Named(md, args) => {
                    let map = self.subst_map(*md, args);
                    self.defs[*md].methods.iter().map(|m| MethodInfo { via: Some(t.clone()), ..m.subst(&map) }).collect::<Vec<_>>()
                }
                _ => Vec::new(),
            })
            .collect();
        for m in d.methods.iter().filter(|m| !m.is_static) {
            // eine statische ist schon gemeldet (R-7.16)
            let like_m = |b: &&MethodInfo| !b.is_static && b.name == m.name;
            let in_place = |b: &MethodInfo| b.tparams.len() == m.tparams.len() && same_param_types_of(b, m);
            let base_m = inherited.iter().filter(like_m).find(|b| in_place(b)).or_else(|| inherited.iter().filter(like_m).find(|b| same_lists(b, m)));
            // eine Fassung mit Rumpf geht einer Anforderung vor, gleich in welcher Reihenfolge die
            // Mixins importiert sind (R-7.21); eine Anforderung verlangt genau die Typ-Parameter
            // ihrer Methode (R-7.20)
            let fits = |b: &&MethodInfo| b.name == m.name && (in_place(b) || b.has_body && same_lists(b, m));
            let mix_m = mixin_methods.iter().filter(fits).find(|b| b.has_body).or_else(|| mixin_methods.iter().find(fits));
            // R-7.21: Die eigene Fassung tritt für jede Mixin-Methode mit Rumpf ein und muss deshalb
            // zu jeder passen wie eine überschreibende Methode (R-7.13, V-8.2)
            let replaced = || mixin_methods.iter().filter(fits).filter(|b| b.has_body);
            let misfit = replaced().find_map(|b| self.override_problem(m, b));
            let mixin_nodiscard = replaced().any(|b| b.nodiscard);
            let is_override = m.modifier == Some(MethodModifier::Override);
            match base_m {
                Some(_) => {
                    let (nodiscard, fixed, problem) = self.overridden(&inherited_tys, &inherited, m);
                    if (nodiscard || mixin_nodiscard) && !m.nodiscard {
                        self.error(file, m.span, "R-8.15", format!("{} must retain nodiscard", m.name));
                    } else if fixed {
                        self.error(file, m.span, "R-7.13", format!("{} is not virtual in the base class", m.name));
                    } else if !is_override {
                        self.error(file, m.span, "R-7.13", format!("{} overrides an inherited method and requires override", m.name));
                    } else if let Some(why) = problem.or(misfit) {
                        self.error(file, m.span, "R-7.13", format!("{} {why}", m.name));
                    }
                }
                None => match mix_m {
                    Some(b) if b.has_body && !is_override => {
                        self.error(file, m.span, "R-7.21", format!("{} is also provided by a mixin and requires override", m.name));
                    }
                    Some(_) if mixin_nodiscard && !m.nodiscard => {
                        self.error(file, m.span, "R-8.15", format!("{} must retain nodiscard", m.name));
                    }
                    Some(_) => {
                        if let Some(why) = misfit {
                            self.error(file, m.span, "R-7.13", format!("{} {why}", m.name));
                        }
                    }
                    None if is_override => {
                        self.error(file, m.span, "R-7.13", format!("{} does not override a method", m.name));
                    }
                    None => {}
                },
            }
        }

        // R-7.21: Konflikte zwischen Mixins; R-7.20: Anforderungen
        // Die Typargumente gehören zur Identität eines Mixins: Source<i32> und Source<string> sind
        // zwei Mixins, dasselbe Mixin auf zwei Wegen zählt einmal (R-7.20)
        let mut bodies: Vec<(MethodInfo, Span)> = Vec::new();
        let mut body_tys: Vec<Ty> = Vec::new();
        for (it, ispan) in &d.imports {
            let mut ts = vec![it.clone()];
            ts.extend(self.supertypes(it));
            for t in ts {
                let Ty::Named(md, args) = &t else { continue };
                let map = self.subst_map(*md, args);
                for m in self.defs[*md].methods.clone().into_iter().filter(|m| m.has_body) {
                    let m = m.subst(&map);
                    let same = |o: &MethodInfo| o.name == m.name && same_lists(o, &m);
                    let conflict = bodies.iter().zip(&body_tys).any(|((o, _), ot)| (o.owner != m.owner || *ot != t) && same(o));
                    let resolved = d.methods.iter().any(|c| same(c) && c.modifier == Some(MethodModifier::Override));
                    if conflict && !resolved {
                        self.error(file, *ispan, "R-7.21", format!("{} is provided by two mixins", m.name));
                    }
                    let known = bodies.iter().zip(&body_tys).any(|((o, _), ot)| o.owner == m.owner && *ot == t && same(o));
                    // eine geerbte Methode mit Rumpf ebenso; ein Mixin, das schon die Basisklasse
                    // hat, bringt nichts Neues mit (R-7.20)
                    if let (false, false, Some(b)) = (known, resolved, &d.base) {
                        if !inherited_tys.contains(&t) && self.methods_of(b, &m.name).iter().any(|c| c.has_body && !c.is_static && same_lists(c, &m)) {
                            self.error(file, *ispan, "R-7.21", format!("{} is provided by a mixin and inherited from the base class", m.name));
                        }
                    }
                    if !known {
                        bodies.push((m, *ispan));
                        body_tys.push(t.clone());
                    }
                }
            }
        }
        let mut reqs: Vec<(Ty, Span)> = Vec::new();
        for (it, ispan) in &d.imports {
            reqs.push((it.clone(), *ispan));
            for t in self.supertypes(it) {
                reqs.push((t, *ispan));
            }
        }
        // R-7.14: Anforderungen, die eine abstrakte Basisklasse offen lässt, erfüllt spätestens die
        // erste konkrete Unterklasse
        if let (false, Some(b)) = (d.is_abstract, &d.base) {
            let mut ts = vec![b.clone()];
            ts.extend(self.supertypes(b));
            for t in ts {
                if matches!(&t, Ty::Named(md, _) if self.defs[*md].kind == DefKind::Mixin) && !reqs.iter().any(|(x, _)| *x == t) {
                    reqs.push((t, d.span));
                }
            }
        }
        // eine statische Methode mit dem Namen ist schon gemeldet (R-7.16)
        let statics = |name: &str| d.methods.iter().any(|m| m.is_static && m.name == name);
        if d.is_abstract {
            self.check_abstract(def, &fresh, before);
            self.check_type_args(def);
            reqs.clear();
        }
        for (t, ispan) in reqs {
            let Ty::Named(md, args) = &t else { continue };
            let map = self.subst_map(*md, args);
            for r in self.defs[*md].methods.clone().into_iter().filter(|m| !m.has_body) {
                let r = r.subst(&map);
                if statics(&r.name) {
                    continue;
                }
                match self.fulfilling(def, &t, &r) {
                    Some(c) if c.access == Access::Public => {}
                    // über das Mixin ruft sie jeder, seine Methoden sind public (R-7.18)
                    Some(c) if c.owner == def => {
                        if !self.diags[before..].iter().any(|x| x.span == c.span) {
                            self.error(file, c.span, "R-7.20", format!("{} satisfies a requirement of a mixin and must be public", c.name));
                        }
                    }
                    _ => self.error(file, ispan, "R-7.20", format!(
                        "The requirement {} of {} is not satisfied", r.name, self.defs[*md].name)),
                }
            }
        }

        // R-7.14: abstrakte Methoden nur in abstrakten Klassen
        if !d.is_abstract {
            let own_abstract = d.methods.iter().find(|m| m.modifier == Some(MethodModifier::Abstract));
            if let Some(m) = own_abstract {
                self.error(file, m.span, "R-7.14", format!("{} is abstract, but its class is not", m.name));
            } else {
                let open = inherited_tys.iter().find_map(|t| {
                    let Ty::Named(bd, _) = t else { return None };
                    self.defs[*bd].methods.iter().find(|m| {
                        m.modifier == Some(MethodModifier::Abstract) && !statics(&m.name) && self.impl_of(def, t, m.ast.2).is_none()
                    })
                });
                if let Some(n) = open.map(|m| m.name.clone()) {
                    self.error(file, d.span, "R-7.14", format!("{n} is abstract, so the class must be abstract"));
                }
            }
        }

        // R-7.10, R-7.11: copy
        let base_def = match &d.base {
            Some(Ty::Named(b, _)) => Some(*b),
            _ => None,
        };
        let ancestor_copy = {
            let mut cur = base_def;
            let mut found = false;
            while let Some(c) = cur {
                if self.defs[c].copy.is_some() {
                    found = true;
                    break;
                }
                cur = match &self.defs[c].base {
                    Some(Ty::Named(b, _)) => Some(*b),
                    _ => None,
                };
            }
            found
        };
        if ancestor_copy && d.copy.is_none() {
            self.error(file, d.span, "R-7.11", format!("{} must define copy because its base class defines it", d.name));
        }
        if let (Some(cs), Some(b)) = (d.copy, base_def) {
            if self.defs[b].copy.is_none() {
                self.error(file, cs, "R-7.10", "copy in a subclass requires copy in its base class");
            }
        }

        // R-7.5, R-7.6: Konstruktoren und Basiskonstruktor
        if let Some(b) = base_def {
            let base_default = self.has_default_ctor(b);
            if !base_default {
                for c in d.ctors.iter().filter(|c| !c.calls_base) {
                    self.error(file, c.span, "R-7.6", format!(
                        "{} has no parameterless constructor. Use : base(…)", self.defs[b].name));
                }
                if d.ctors.is_empty() {
                    self.error(file, d.span, "R-7.6", format!(
                        "{} has no parameterless constructor. Declare a constructor with : base(…)", self.defs[b].name));
                }
            } else if self.defs[b].ctors.iter().any(|c| c.params.is_empty() && c.access == Access::Private) {
                // R-7.2: Auch der ohne : base(…) gerufene Basiskonstruktor muss sichtbar sein
                let hidden: Vec<Span> = if d.ctors.is_empty() { vec![d.span] } else { d.ctors.iter().filter(|c| !c.calls_base).map(|c| c.span).collect() };
                for span in hidden {
                    self.error(file, span, "R-7.2", format!("The parameterless constructor of {} is private", self.defs[b].name));
                }
            }
        }
    }

    /// R-11.11: Die öffentliche Schnittstelle eines exportierten Typs nennt nur exportierte Typen.
    fn check_export(&mut self, def: DefId) {
        let d = self.defs[def].clone();
        let file = d.file;
        let mut uses: Vec<(Ty, Span)> = Vec::new();
        if let Some(b) = &d.base {
            uses.push((b.clone(), d.span));
        }
        // importierte Mixins und Schranken der Typ-Parameter gehören zur Schnittstelle
        uses.extend(d.imports.iter().cloned());
        for &tp in &d.tparams {
            uses.extend(self.tparams[tp].constraints.iter().map(|c| (c.clone(), d.span)));
        }
        for f in d.fields.iter().filter(|f| f.access != Access::Private) {
            uses.push((f.ty.clone(), f.span));
        }
        for m in d.methods.iter().filter(|m| m.access != Access::Private) {
            uses.push((m.ret.ty(), m.span));
            uses.extend(m.params.iter().map(|p| (p.ty.clone(), m.span)));
            for &tp in &m.tparams {
                uses.extend(self.tparams[tp].constraints.iter().map(|c| (c.clone(), m.span)));
            }
            uses.extend(m.wcons.iter().flatten().map(|c| (c.clone(), m.span)));
        }
        for c in d.ctors.iter().filter(|c| c.access != Access::Private) {
            uses.extend(c.params.iter().map(|p| (p.ty.clone(), c.span)));
        }
        for v in &d.variants {
            uses.extend(v.fields.iter().map(|p| (p.ty.clone(), d.span)));
        }
        let mut reported = HashSet::new();
        for (t, span) in uses {
            let mut named = Vec::new();
            collect_named(&t, &mut named);
            for n in named {
                let nd = &self.defs[n];
                if nd.project == d.project && !nd.export && reported.insert(span) {
                    let msg = format!("{} is not exported but appears in the interface of {}", nd.name, d.name);
                    self.error(file, span, "R-11.11", msg);
                }
            }
        }
    }
}

/// Schlüsselwörter von C17: So kann keine C-Funktion heißen.
const C_KEYWORDS: &[&str] = &[
    "auto", "break", "case", "char", "const", "continue", "default", "do", "double", "else", "enum", "extern", "float",
    "for", "goto", "if", "inline", "int", "long", "register", "restrict", "return", "short", "signed", "sizeof", "static",
    "struct", "switch", "typedef", "union", "unsigned", "void", "volatile", "while", "_Alignas", "_Alignof", "_Atomic",
    "_Bool", "_Complex", "_Generic", "_Imaginary", "_Noreturn", "_Static_assert", "_Thread_local",
];

/// R-15.3: warum `name` kein Symbol einer `extern`-Deklaration sein kann
fn symbol_problem(name: &str) -> Option<String> {
    if C_KEYWORDS.contains(&name) {
        return Some(format!("The C symbol {name} is a keyword of C"));
    }
    if name == "main" || ["rt_", "rn_", "cres_"].iter().any(|p| name.starts_with(p)) {
        return Some(format!(
            "The C symbol {name} is reserved: main and names that begin with rt_, rn_ or cres_ belong to the compiled program"));
    }
    None
}

fn free_problem(name: &str, lib: &str) -> String {
    format!("The C symbol {name} of library \"{lib}\" is the free function of a handle; a method for it must be static void \
             {name}(own H) with a handle type H")
}

/// Hat `m` die Signatur einer Freigabefunktion (R-15.5)?
fn is_free_function(m: &MethodInfo) -> bool {
    matches!(m.ret, Ret::Void) && m.params.len() == 1 && m.params[0].mode == Mode::Own && matches!(m.params[0].ty, Ty::Named(..))
}

fn collect_named(t: &Ty, out: &mut Vec<DefId>) {
    match t {
        Ty::Named(d, args) => {
            out.push(*d);
            args.iter().for_each(|a| collect_named(a, out));
        }
        Ty::Vector(x) | Ty::Array(x, _) | Ty::Slice(x) | Ty::Nullable(x) | Ty::Formed(_, x) => collect_named(x, out),
        Ty::Tuple(ts) => ts.iter().for_each(|x| collect_named(x, out)),
        Ty::Func(ps, r) => {
            ps.iter().for_each(|p| collect_named(&p.ty, out));
            collect_named(r, out);
        }
        _ => {}
    }
}

pub fn access_rank(a: Access) -> u8 {
    match a {
        Access::Private => 0,
        Access::Protected => 1,
        Access::Public => 2,
    }
}

/// Gleiche Parametertypen (ohne Markierungen und Besitzform).
pub fn same_param_types(a: &[PInfo], b: &[PInfo]) -> bool {
    a.len() == b.len() && a.iter().zip(b).all(|(x, y)| same_but_form(&x.ty, &y.ty))
}

/// Gleicher Typ bis auf die Besitzform, auch unter `?`: `shared A?` und `A?` unterscheiden sich nur in ihr.
fn same_but_form(a: &Ty, b: &Ty) -> bool {
    let (x, y) = match (a.unformed(), b.unformed()) {
        (Ty::Nullable(x), Ty::Nullable(y)) => (x.unformed(), y.unformed()),
        xy => xy,
    };
    x == y || a.is_error() || b.is_error()
}

/// Hat die Methode `c` genau die Signatur der Anforderung `r` (R-7.20): Parametertypen, Besitzformen
/// und Markierungen, Ergebnis und `mut`-Modus des Empfängers? Eine Methode mit eigenen
/// where-Schranken (R-7.30) gibt es nicht für jedes Typargument und erfüllt keine Anforderung ohne
/// solche.
fn fulfils(c: &MethodInfo, r: &MethodInfo) -> bool {
    c.has_body && same_head(c, r)
}

/// ebenso, auch ohne Rumpf
fn same_head(c: &MethodInfo, r: &MethodInfo) -> bool {
    c.mut_this == r.mut_this
        && same_params(&c.params, &r.params)
        && (c.wparams.is_empty() || !r.wparams.is_empty())
        && (c.ret == r.ret || c.ret.ty().is_error())
}

/// `m` mit den methodeneigenen Typ-Parametern von `x` an deren Stelle (R-7.13): `value<U>(U x)`
/// überschreibt `value<T>(T x)`; ohne gleich viele Typ-Parameter eine Kopie von `m`.
pub fn aligned_to(m: &MethodInfo, x: &MethodInfo) -> MethodInfo {
    if m.tparams.is_empty() || m.tparams.len() != x.tparams.len() {
        return m.clone();
    }
    let map: HashMap<ParamId, Ty> = m.tparams.iter().zip(&x.tparams).map(|(&a, &b)| (a, Ty::Param(b))).collect();
    m.subst(&map)
}

/// Gleiche Parametertypen, Besitzformen und Markierungen. `own` vor einem `shared`- oder `weak`-Typ
/// zählt nicht: `own T x` mit `T = shared Foo` ist der Parameter `shared Foo x` (R-7.13).
pub fn same_params(a: &[PInfo], b: &[PInfo]) -> bool {
    let mode = |p: &PInfo| if p.mode == Mode::Own && keeps_holder(&p.ty) { Mode::Read } else { p.mode };
    a.len() == b.len() && a.iter().zip(b).all(|(x, y)| mode(x) == mode(y) && (x.ty == y.ty || x.ty.is_error() || y.ty.is_error()))
}

/// Ist das `shared T` oder `weak T`, auch unter `?`? Ein Parameter dieses Typs behält den Wert auch
/// ohne `own` (V-9).
fn keeps_holder(t: &Ty) -> bool {
    match t {
        Ty::Formed(Form::Shared | Form::Weak, _) => true,
        Ty::Nullable(x) => keeps_holder(x),
        _ => false,
    }
}

/// Haben die Methoden `a` und `b` dieselbe Signatur? Parametertypen und Markierungen wie
/// `same_params`, dabei stehen die Typ-Parameter von `b` für die von `a` (R-7.13): `id<U>(U x)`
/// und `id<T>(T x)`.
pub fn same_signature(a: &MethodInfo, b: &MethodInfo) -> bool {
    if a.tparams.is_empty() || a.tparams.len() != b.tparams.len() {
        return same_params(&a.params, &b.params);
    }
    a.params.len() == b.params.len() && same_params(&a.params, &aligned_to(b, a).params)
}

/// wie `same_signature`, ohne die Markierungen (Besitzform und `mut`)
pub fn same_param_types_of(a: &MethodInfo, b: &MethodInfo) -> bool {
    if a.tparams.is_empty() || a.tparams.len() != b.tparams.len() {
        return same_param_types(&a.params, &b.params);
    }
    a.params.len() == b.params.len() && same_param_types(&a.params, &aligned_to(b, a).params)
}

/// Haben `a` und `b` dieselbe Parameterliste (R-7.16)? Namen, Reihenfolge, Zahl und Schranken der
/// Typ-Parameter zählen dabei nicht: `f<T, U>(T x, U y)` und `f<A, B>(B x, A y)` sind gleich, ebenso
/// `f<T>(T x)` und `f<T, U>(T x)`.
pub fn same_lists(a: &MethodInfo, b: &MethodInfo) -> bool {
    // die Typ-Parameter der Methode, wie sie in ihrer Liste zuerst vorkommen
    let used = |m: &MethodInfo| {
        let mut out: Vec<ParamId> = Vec::new();
        for p in m.params.iter().flat_map(|p| p.ty.params()) {
            if m.tparams.contains(&p) && !out.contains(&p) {
                out.push(p);
            }
        }
        out
    };
    let (x, y) = (used(a), used(b));
    let map: HashMap<ParamId, Ty> = y.iter().zip(&x).map(|(&p, &q)| (p, Ty::Param(q))).collect();
    same_param_types_of(a, b) || x.len() == y.len() && same_param_types(&a.params, &b.subst(&map).params)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Ein gültiges Programm, in dem danach an 9:4 und 7:2 ein Ausdruck vom Typ `t` steht, als wäre
    /// seine Meldung in einer Probe verloren gegangen: die Fehler, die `require_types` ergänzt
    fn left_over(t: Ty, reported: bool) -> Vec<(&'static str, u32, u64)> {
        let here = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));
        let program = here.join("../../../conformance/ch04_types/accepted/a01_primitive.cres");
        let mut p = crate::analyze(&program, &here.join("../../std"), false);
        assert!(p.diags.iter().all(|d| d.warning));
        p.diags.clear();
        let file = (0..p.ws.files.len()).find(|&f| !p.is_std_file(f)).unwrap();
        if reported {
            p.error(file, Span { line: 5, col: 1 }, "R-4.40", "gemeldet");
        }
        p.note_type(file, Span { line: 9, col: 4 }, &t);
        p.rt.decls.insert((file, Span { line: 7, col: 2 }), t);
        p.require_types();
        p.diags.iter().map(|d| (d.rule, d.span.line, d.span.col)).collect()
    }

    /// R-1.5: Ein unfertiger Typ ohne Meldung ist ein interner Fehler, einmal je Programm und an der
    /// ersten Stelle; steht schon ein Fehler da, kommt keiner dazu.
    #[test]
    fn sicherung_gegen_verlorene_meldungen() {
        let i = || Ty::Prim(ast::Primitive::I64);
        for t in [Ty::Error, Ty::Tuple(vec![Ty::Null, i()]), Ty::Vector(Box::new(Ty::Void))] {
            assert_eq!(left_over(t.clone(), false), [("R-1.5", 7, 2)]);
            assert_eq!(left_over(t, true), [("R-4.40", 5, 1)]);
        }
        assert!(left_over(Ty::Func(Vec::new(), Box::new(Ty::Void)), false).is_empty());
        assert!(left_over(Ty::Tuple(vec![i(), i()]), false).is_empty());
    }
}
