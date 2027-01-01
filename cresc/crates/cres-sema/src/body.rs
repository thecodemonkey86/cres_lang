//! Prüfung von Rümpfen: Anweisungen (Kapitel 8, 9) und Ausdrücke (Kapitel 4, 7, 10, 13),
//! zusammen mit der Flussanalyse aus Meilenstein M3: Typverengung (Kapitel 6), sichere
//! Initialisierung (R-4.46), Moves und Borrows (Kapitel 5) und Warnungen (R-8.27).
//!
//! Der Flusszustand (`flow`) begleitet die Prüfung Anweisung für Anweisung; an
//! Verzweigungen wird er kopiert und danach vereinigt, Schleifen werden bis zum Fixpunkt
//! geprüft (die Vorläufe ohne Meldungen). Loans (`loans`) sind lexikalisch: Sie gelten bis
//! zum Ende eines Aufrufs, einer Anweisung oder eines Blocks.

use crate::defs::*;
use crate::flow::*;
use crate::rt::{CallInfo, Key, Target};
use crate::ty::*;
use cres_syntax::ast::{self, Access, BinaryOp as B, ExprKind as E, Primitive as P, StmtKind as S, UnaryOp as U};
use cres_syntax::lexer::SPAN_SYNTH;
use cres_syntax::Span;
use std::collections::{BTreeSet, HashMap, HashSet};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum LocalKind {
    Var,
    Const,
    Param(Mode),
    /// `ref T x` bzw. `ref mut T x` (veränderbar)
    Ref(bool),
    /// case-Variablen: Borrows
    Bound(bool),
    /// Schleifenvariablen: Borrows, nur lesbar; mit `mut T x : mut v` schreibbar (M40)
    Loop(bool),
    /// catch-Variable: besitzt die Exception (R-9.8)
    Catch,
}

#[derive(Debug, Clone)]
struct Local {
    name: String,
    ty: Ty,
    kind: LocalKind,
    id: LocalId,
    /// Anzahl der Rahmen bei der Deklaration; innere Rahmen erfassen die Variable
    frame: usize,
    /// warum der Wert nullbar ist (für Meldungen, etwa R-6.21 nach `as`)
    origin: Vec<&'static str>,
    /// bei Const mit Literal als Initialisierer (R-8.24): Vorzeichen und Literal
    clit: Option<(bool, ast::Literal)>,
    /// M39: Hilfsvariable einer Kette, deren Typ die erste Zuweisung festlegt (Stelle des Namens)
    late: Option<Span>,
    /// Wert dieser ersten Zuweisung (`ast::Expr::id`); `None`, solange der Typ offen ist. Der Rumpf
    /// einer Schleife wird mehrmals geprüft, die Zuweisung bleibt in jedem Durchlauf die erste
    late_by: Option<u32>,
    /// R-5.23: Woher der Borrow kommt, den eine `ref`-, Schleifen- oder `case`-Variable hält; bestimmt
    /// nur in Methoden mit einem Ergebnis `ref T`
    source: Source,
    /// Kennzahl dieser und aller davor sichtbaren Variablen mit ihren Typen (`Memo`)
    sig: u64,
    /// Schleifenvariable oder Parameter im Quelltext, hier eine Deklaration (R-8.19, R-13.113)
    role: ast::Role,
}

fn local_sig(before: u64, id: LocalId, ty: &Ty) -> u64 {
    use std::hash::{DefaultHasher, Hash, Hasher};
    let mut h = DefaultHasher::new();
    (before, id, ty).hash(&mut h);
    h.finish()
}

/// Zusammenhang einer Probe (`remembered`)
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
enum Context {
    Plain,
    /// Argument eines Aufrufs
    Argument,
    /// Platzhalter eines Interpolationsliterals (`fmt_probe`)
    Placeholder,
}

/// Ergebnis einer Probe. Es gilt, solange Flussstand und sichtbare Variablen dieselben sind.
struct Memo {
    flow: Flow,
    locals: u64,
    ty: Ty,
    errors: usize,
}

/// Zustand vor einem Durchlauf auf Verdacht (`begin_spec`)
struct Spec {
    last_call: Option<CallFacts>,
    flow: Flow,
    loans: Vec<Loan>,
    pending: Option<Place>,
    sources: Vec<Place>,
    chain_exits: usize,
    ctor_exits: usize,
    call_moved: usize,
    silenced: usize,
    diags: usize,
    signals: usize,
    nn: (usize, usize),
    untyped: Option<(usize, Span)>,
    rt: usize,
}

/// Woher ein Borrow kommt (R-5.23, `borrow_source`)
#[derive(Debug, Clone, PartialEq)]
enum Source {
    /// ganz von `this`: von diesen Orten; `null` hat keinen
    This(Vec<Place>),
    /// Auf dem Weg liegt ein `shared`-Verweis: Das Objekt dahinter hält `this` nicht fest (V-2)
    Shared,
    /// von einem Parameter, einer eigenen Variable, einem Zwischenwert oder einer Konstante
    Other,
}

impl LocalKind {
    /// Hält die Variable nur einen Borrow (Kapitel 5, Abschnitt 7)?
    fn is_borrow(self) -> bool {
        matches!(self, LocalKind::Param(Mode::Read | Mode::Mut) | LocalKind::Ref(_) | LocalKind::Bound(_) | LocalKind::Loop(_))
    }
}

/// Ziel von `break` und `continue`: die Stände an den Sprüngen.
struct Jump {
    is_loop: bool,
    breaks: Vec<Flow>,
    continues: Vec<Flow>,
    /// Variablen, deren Verengung ein eingesetztes Lambda in der Schleife aufhebt (`block`)
    clears: BTreeSet<LocalId>,
}

/// Ein `try` mit `finally`, dessen Rumpf oder `catch` gerade geprüft wird: die Stände der Sprünge, die es
/// verlassen. Sie laufen erst durch den `finally`-Block (R-9.9) und dann weiter zu ihrem Ziel.
struct Final {
    /// Zahl der Sprungziele um dieses `try` herum
    outside: usize,
    /// Variablen ab dieser Nummer entstehen erst im `try`
    limit: LocalId,
    breaks: Vec<Flow>,
    continues: Vec<Flow>,
    /// `break` aus `for` über eine Kette (`leave_chain`): ihr Merker und der Stand
    chains: Vec<(LocalId, Flow)>,
    /// Stände, mit denen die Prüfung des `finally`-Blocks begann und endete
    start: Flow,
    end: Flow,
}

/// Ein Aufruf `x.m(…)`, dessen Empfänger gerade geprüft wird, oder `for` mit `mut`, dessen Quelle es ist
/// (`callee` 0). Damit findet eine Kette, die nicht umgeschrieben ist, das Glied, an dem es liegt.
struct Link {
    /// Nummer des Aufrufziels im Empfänger und die des eigenen
    recv: u32,
    callee: u32,
    name: String,
    span: Span,
    args: usize,
    /// ein Argument mit `mut`
    mutable: bool,
}

/// Rumpf eines eingesetzten Lambdas einer Kette (`region`, R-13.110)
struct InlineBody {
    /// Variablen unter dieser Nummer erfasst es nur (R-10.7)
    first: LocalId,
    /// finally-Blöcke um die Kette: Der Rumpf gehört nicht zu ihnen (R-9.10)
    in_finally: usize,
    /// erfasste Variablen, deren Verengung er aufhebt (R-6.13), wie `Frame::clears`
    clears: BTreeSet<LocalId>,
}

/// Ein Methodenrumpf oder ein Lambda-Rumpf.
struct Frame {
    ret: Option<Ret>,
    inferred: Vec<Ty>,
    /// Ausdruck je Wert in `inferred`; None: ein `return` ohne Wert
    inferred_at: Vec<Option<Key>>,
    /// Stelle des ersten `return`, dessen Wert `null` ohne Typ ist (R-10.3)
    null_at: Option<Span>,
    loops: usize,
    switches: usize,
    own_lambda: bool,
    in_finally: usize,
    jumps: Vec<Jump>,
    /// je umgebendem try-Block, was an irgendeiner Stelle darin gelten kann (R-6.12, R-9.17, `note_loss`)
    tries: Vec<Flow>,
    finals: Vec<Final>,
    /// von diesem Rahmen erfasste Variablen äußerer Rahmen
    captures: Vec<LocalId>,
    /// Zugriffe auf erfasste Orte (Wurzel, veränderbar) für die Loan-Prüfung an der Erfassungsstelle
    capture_access: Vec<(LocalId, bool)>,
    /// erste verändernde Zugriffe auf erfasste Orte (für R-16.12)
    mut_spans: Vec<(LocalId, Span)>,
    /// Lambda an `Thread::scope`: sein Scope-Parameter (R-16.12)
    scope_param: Option<LocalId>,
    /// Variablen, die Threads dieses Bereichs lesend leihen (R-16.12)
    scope_shared: Vec<LocalId>,
    /// erfasste Variablen äußerer Rahmen, denen der Rumpf einen nullbaren Wert zuweist (R-6.13)
    clears: BTreeSet<LocalId>,
    /// Orte, deren Borrow ein `return` in einem umgebenden try zurückgibt (R-9.17)
    returned: Vec<Place>,
}

impl Frame {
    fn new(ret: Option<Ret>, own_lambda: bool) -> Frame {
        Frame {
            ret, inferred: Vec::new(), inferred_at: Vec::new(), null_at: None, loops: 0, switches: 0, own_lambda, in_finally: 0, jumps: Vec::new(), tries: Vec::new(), finals: Vec::new(), captures: Vec::new(), capture_access: Vec::new(),
            mut_spans: Vec::new(), scope_param: None, scope_shared: Vec::new(), clears: BTreeSet::new(), returned: Vec::new(),
        }
    }
}

/// Fakten `W(c)`, `F(c)` einer Bedingung: die Variablen, die nicht null sind, wenn sie wahr bzw.
/// falsch ist (R-6.6)
type Facts = (BTreeSet<LocalId>, BTreeSet<LocalId>);

/// Rolle eines Lambdas als Argument von cres.sync (Kapitel 16)
#[derive(Clone, Copy, PartialEq)]
enum SyncLambda {
    /// Rumpf eines Threads: own-Lambda, erfasst nur Übertragbares (R-16.9)
    Thread,
    /// Rumpf von `Thread::scope`
    ScopeBody,
    /// gewöhnliches Lambda an `Scope.spawn`; der Rahmen des Bereichs (R-16.12)
    ScopeThread(usize),
}

/// Wohin ein Name in einem Ausdruck zeigt, wenn er kein lokaler Name ist.
pub struct Ctx {
    pub file: usize,
    pub class: Option<DefId>,
    pub is_static: bool,
    pub tparams: Vec<ParamId>,
}

/// Welcher Teil von `this` ist schon da?
#[derive(Clone, Copy, PartialEq)]
enum CtorStage {
    /// alles, bis auf die Felder in `ctor_fields`
    Free,
    /// Der Basiskonstruktor steht noch aus (R-7.6); nutzbar sind nur die eigenen Felder.
    BaseOpen,
    /// ein Feldinitialisierer (R-7.3); nutzbar sind nur eigene Felder mit Initialisierer vor dem
    /// Feld mit dieser Nummer
    Init(usize),
}

/// Ein Ausgang des Konstruktors (`return` oder das Ende)
struct CtorExit {
    span: Span,
    /// die Felder, die dort noch nicht gesetzt sind
    open: Vec<LocalId>,
    /// R-7.6: Der Basiskonstruktor lief noch nicht.
    early: bool,
}

pub struct Checker<'p> {
    p: &'p mut Program,
    ctx: Ctx,
    scopes: Vec<Vec<Local>>,
    frames: Vec<Frame>,
    /// Ist das Ergebnis des zuletzt geprüften äußersten Aufrufs `nodiscard`, bzw. ein Funktionswert?
    last_call: Option<CallFacts>,
    /// Steht der gerade geprüfte Ausdruck direkt als Argument eines Aufrufs?
    as_argument: bool,
    quiet: usize,
    /// Fehler, die die Probe auf der Stufe `counted` verschluckt hat: Daran sieht die Auflösung einer
    /// Überladung, ob ein Lambda zu einem Funktionstyp passt (R-10.14). Tiefere Proben zählen nicht;
    /// ihre Fehler sind keine des Ausdrucks.
    silenced: usize,
    counted: usize,
    /// Gedächtnis der Proben (M53, wie `probeMemo` in `crescc` seit M7): je Ausdruck (Adresse des
    /// Knotens), Zusammenhang und erwartetem Typ. Ein Argument wird für die Auflösung der
    /// Überladungen als Probe geprüft und danach wirklich; ist es selbst ein Aufruf, geschieht mit
    /// dessen Argumenten dasselbe, in der Probe und noch einmal in der wirklichen Prüfung. Ebenso
    /// Platzhalter, die Werte einer Kette und der Rumpf eines Lambdas. Ohne Gedächtnis verdoppelt
    /// jede Ebene die Arbeit (zwölf `new` ineinander: über 120 s).
    probe_memo: HashMap<(usize, Context, Option<Ty>), Memo>,
    /// Verengte Variablen, wenn das zuletzt geprüfte `&&` oder `||` wahr bzw. falsch ist (R-6.6)
    and_or: Facts,
    /// R-7.7 (M53): die Felder, die der Konstruktor setzen muss, mit ihrer Nummer im Fluss
    /// (`unassigned`, bis das Feld auf jedem Weg gesetzt ist). Leer außerhalb eines Konstruktors.
    ctor_fields: Vec<(String, LocalId)>,
    ctor_exits: Vec<CtorExit>,
    ctor_stage: CtorStage,
    /// Der nächste `invoke` ruft den Basiskonstruktor: `this` ist erst nach den Argumenten geliehen.
    base_invoke: bool,
    /// Der Initialisierer einer statischen Konstante wird geprüft: `++` und `--` darin meldet R-7.3.
    const_init: bool,
    /// Ein Argument von `: base(…)` benutzt `this` und ist schon gemeldet.
    base_uses_this: bool,
    /// das Feld, das die laufende Zuweisung setzt: sein Zugriff im Ziel liest nicht
    ctor_target: Option<String>,
    /// das nächste `this` ist der Empfänger eines Feldzugriffs
    ctor_field_recv: bool,
    /// Aufrufe, deren Methode einen Borrow zurückgibt (R-5.24)
    ref_calls: HashMap<Span, RefCall>,
    /// F-35 (R-5.17/k): Auswahlen vom Typ `shared T` mit einem Zweig, der nicht geteilt ist (R-8.9).
    /// Ihr Wert kann ein eigenes Objekt sein, das kein Verweis hält (`note_arms`).
    own_arms: HashSet<Key>,
    /// Tiefe der gerade geprüften Aufrufe und die Tiefe des Aufrufs, dessen Methode zuletzt einen
    /// Borrow zurückgab. In einer Kette `a.f().g()` haben alle Aufrufe dieselbe Stelle; `ref_calls`
    /// gilt für den äußersten.
    call_depth: usize,
    ref_ret_depth: Option<usize>,
    /// Typ des zuletzt geprüften Glieds einer `?.`-Kette ohne das `?` der Kette (R-6.17)
    safe_inner: Option<Ty>,
    /// zuletzt gewählte Methode und Ziel des zuletzt geprüften Aufrufs (für `Program::rt`)
    last_chosen: Option<MethodInfo>,
    last_target: Option<Target>,
    last_captures: Vec<String>,
    /// M63: je Eintrag von `last_captures`, ob das own-Lambda die Variable verschiebt
    last_capture_moves: Vec<bool>,
    // ---- Flussanalyse (M3)
    flow: Flow,
    next_id: LocalId,
    loans: Vec<Loan>,
    stmt_depth: usize,
    /// Bindungen der Marken eines case (R-8.24): Namen des case, die der laufenden Marke
    /// (name:typ) und ob die Marke schon einen Fehler hat.
    case_names: Vec<String>,
    label_sig: Vec<String>,
    label_bad: bool,
    call_seq: usize,
    /// Variablen, die in den Argumenten der gerade geprüften Aufrufe verschoben wurden
    call_moved: Vec<Vec<LocalId>>,
    /// > 0: Der Ausdruck ist Teil eines größeren Orts, dessen Zugriff schon geprüft ist.
    place_quiet: usize,
    /// > 0, während ein Platzhalter eines Interpolationsliterals auf Probe geprüft wird (M44)
    fmt_probe: usize,
    /// Ort des Empfängers für den nächsten `invoke`
    pending_recv: Option<Place>,
    /// Ist dieser Empfänger kein Ort: die Orte, von denen er kommen kann (`sources`)
    recv_sources: Vec<Place>,
    /// Zugriffe des zuletzt geprüften gewöhnlichen Lambdas auf erfasste Variablen (R-10.7)
    lambda_access: Vec<(LocalId, bool)>,
    /// M45: der Empfänger ist die Quelle rechts von `zip` (`methods_with`)
    seqz_recv: bool,
    /// Darf `this` verändert werden (`mut`-Methode, Konstruktor, Destruktor, copy)?
    this_mut: bool,
    /// M43: Typ des Elements nach concat je Hilfsname ($seqcN_Zeile_Spalte, R-13.114)
    concat_types: HashMap<String, (Ty, (u32, u64))>,
    /// Rolle des nächsten geprüften Lambdas (Kapitel 16)
    sync_next: Option<SyncLambda>,
    /// Wurzel des Empfängers des gerade geprüften Aufrufs (für `Scope.spawn`)
    sync_recv: Option<LocalId>,
    /// das nächste Array-Literal ist der Puffer einer Kette (`$seqv`, R-4.51)
    chain_buffer: bool,
    /// je eingesetztem Lambda einer Kette, in dem die Prüfung steht
    inlined: Vec<InlineBody>,
    /// Merker, den die Anweisung vor dem nächsten `break` gesetzt hat (`leave_chain`)
    chain_flag: Option<LocalId>,
    /// Stände an `break` aus `for` über eine Kette, bis zum Ende ihres Blocks
    chain_exits: Vec<(LocalId, Flow)>,
    links: Vec<Link>,
}

/// Ergebnis `ref T` oder `ref mut T` eines Aufrufs
#[derive(Debug, Clone, Copy)]
struct RefCall {
    mutable: bool,
    /// Der Borrow geht von einer Variablen oder einer statischen Konstante aus, nicht von einem
    /// Zwischenwert, der am Ende der Anweisung freigegeben wird: Er lässt sich binden.
    bindable: bool,
}

/// Worüber ein Ausdruck, der kein Ort ist, verändert würde (`writable_value`)
#[derive(Clone, Copy, PartialEq)]
enum WriteVia {
    /// Ziel einer Zuweisung
    Target,
    /// `mut`-Argument, auch von take und replace
    Arg,
    /// Empfänger einer `mut`-Methode, `ref mut`-Bindung, Quelle einer Schleife mit `mut`
    Borrow,
}

#[derive(Debug, Clone, Copy, Default)]
struct CallFacts {
    nodiscard: bool,
    func_value: bool,
    never_returns: bool,
}

/// Der Ausdruck ohne umgebende Gruppierungsklammern (R-8.6)
pub fn unparen(mut e: &ast::Expr) -> &ast::Expr {
    while let E::Paren(x) = &e.kind {
        e = x;
    }
    e
}

/// Nummer des Aufrufziels, wenn der Ausdruck ein Aufruf ist, sonst 0
fn callee_id(e: &ast::Expr) -> u32 {
    match &unparen(e).kind {
        E::Call { callee, .. } => callee.id,
        _ => 0,
    }
}

/// Das Literal `null`, auch in Gruppierungsklammern (R-8.6)
pub fn is_null_lit(e: &ast::Expr) -> bool {
    matches!(unparen(e).kind, E::Literal(ast::Literal::Null))
}

fn literal_info(e: &ast::Expr) -> Option<(bool, i128)> {
    match &e.kind {
        E::Literal(ast::Literal::Int(v)) => int_value(v).map(|v| (false, v)),
        E::Unary { op: U::Neg, expr } => match &expr.kind {
            E::Literal(ast::Literal::Int(v)) => int_value(v).map(|v| (false, -v)),
            E::Literal(ast::Literal::Float(_)) => Some((true, 0)),
            _ => None,
        },
        E::Literal(ast::Literal::Float(_)) => Some((true, 0)),
        E::Paren(x) => literal_info(x),
        _ => None,
    }
}

/// Text eines Zahlliterals ohne Vorzeichen und Klammern; leer bei einem anderen Ausdruck
fn number_text(e: &ast::Expr) -> &str {
    match &e.kind {
        E::Literal(ast::Literal::Int(v) | ast::Literal::Float(v)) => v,
        E::Unary { op: U::Neg, expr } | E::Paren(expr) => number_text(expr),
        _ => "",
    }
}

fn is_literal(e: &ast::Expr) -> bool {
    literal_info(e).is_some()
}

impl<'p> Checker<'p> {
    pub fn new(p: &'p mut Program, ctx: Ctx) -> Checker<'p> {
        Checker {
            p,
            ctx,
            scopes: vec![Vec::new()],
            frames: Vec::new(),
            last_call: None,
            as_argument: false,
            quiet: 0,
            silenced: 0,
            counted: 0,
            probe_memo: HashMap::new(),
            and_or: Facts::default(),
            ctor_fields: Vec::new(),
            ctor_exits: Vec::new(),
            ctor_stage: CtorStage::Free,
            base_invoke: false,
            const_init: false,
            base_uses_this: false,
            ctor_target: None,
            ctor_field_recv: false,
            ref_calls: HashMap::new(),
            own_arms: HashSet::new(),
            call_depth: 0,
            ref_ret_depth: None,
            safe_inner: None,
            last_chosen: None,
            last_target: None,
            last_captures: Vec::new(),
            last_capture_moves: Vec::new(),
            flow: Flow::default(),
            next_id: 0,
            loans: Vec::new(),
            stmt_depth: 0,
            case_names: Vec::new(),
            label_sig: Vec::new(),
            label_bad: false,
            call_seq: 0,
            call_moved: Vec::new(),
            place_quiet: 0,
            fmt_probe: 0,
            sync_next: None,
            sync_recv: None,
            chain_buffer: false,
            inlined: Vec::new(),
            chain_flag: None,
            chain_exits: Vec::new(),
            links: Vec::new(),
            pending_recv: None,
            recv_sources: Vec::new(),
            lambda_access: Vec::new(),
            seqz_recv: false,
            this_mut: false,
            concat_types: HashMap::new(),
        }
    }

    fn err(&mut self, span: Span, rule: &'static str, msg: impl Into<String>) {
        if self.quiet == 0 {
            self.p.error(self.ctx.file, span, rule, msg);
        } else if self.quiet == self.counted {
            self.silenced += 1;
        }
    }

    fn key(&self, e: &ast::Expr) -> Key {
        (self.ctx.file, e.id)
    }

    /// Ziel des gerade geprüften Aufrufs für die Ausführung festhalten.
    fn record_call(&mut self, e: &ast::Expr) {
        let Some(target) = self.last_target.take() else { return };
        if self.quiet > 0 {
            return;
        }
        let params = match &target {
            Target::Method(m) | Target::Exact(m) | Target::Ctor(_, Some(m)) => m.params.clone(),
            Target::BuiltinMethod(_) | Target::BuiltinStatic(..) => self.last_chosen.as_ref().map(|m| m.params.clone()).unwrap_or_default(),
            _ => Vec::new(),
        };
        let key = self.key(e);
        self.p.rt.record_call(key, CallInfo { target, params });
    }

    fn err_also(&mut self, span: Span, rule: &'static str, also: Vec<&'static str>, msg: impl Into<String>) {
        if self.quiet == 0 {
            self.p.error_also(self.ctx.file, span, rule, also, msg);
        } else if self.quiet == self.counted {
            self.silenced += 1;
        }
    }

    fn warn(&mut self, span: Span, rule: &'static str, msg: impl Into<String>) {
        if self.quiet == 0 {
            self.p.warning(self.ctx.file, span, rule, msg);
        }
    }

    /// Prüft `f`, ohne Fehler zu melden (für Überladung, Ableitung und die Vorläufe von
    /// Schleifen). Flusszustand, Loans und die Angaben zum zuletzt geprüften Aufruf (sein Ziel, die
    /// gewählte Methode, sein Borrow) bleiben unverändert: Eine Probe läuft auch, während der Aufruf
    /// darüber sie noch braucht (`writable_path`).
    fn probe<T>(&mut self, f: impl FnOnce(&mut Self) -> T) -> T {
        self.quiet += 1;
        let saved = self.last_call;
        let target = self.last_target.take();
        let chosen = self.last_chosen.take();
        let ref_ret = self.ref_ret_depth.take();
        let flow = self.flow.clone();
        let loans = self.loans.clone();
        let pending = self.pending_recv.take();
        let sources = std::mem::take(&mut self.recv_sources);
        let exits = self.chain_exits.len();
        let r = f(self);
        self.chain_exits.truncate(exits);
        self.last_call = saved;
        self.last_target = target;
        self.last_chosen = chosen;
        self.ref_ret_depth = ref_ret;
        self.flow = flow;
        self.loans = loans;
        self.pending_recv = pending;
        self.recv_sources = sources;
        self.quiet -= 1;
        r
    }

    /// Durchlauf auf Verdacht (wie `beginSpec` in `crescc`): Meldungen und Angaben für die Ausführung
    /// bleiben an. War es der endgültige, bleibt alles stehen (`keep_spec`); nach `undo_spec` ist der
    /// Zustand wie nach einer Probe.
    fn begin_spec(&mut self) -> Spec {
        Spec {
            last_call: self.last_call,
            flow: self.flow.clone(),
            loans: self.loans.clone(),
            pending: self.pending_recv.clone(),
            sources: self.recv_sources.clone(),
            chain_exits: self.chain_exits.len(),
            ctor_exits: self.ctor_exits.len(),
            call_moved: self.call_moved.last().map_or(0, Vec::len),
            silenced: self.silenced,
            diags: self.p.diags.len(),
            signals: self.p.chain_signals.as_ref().map_or(0, Vec::len),
            nn: (self.p.nn_edges.len(), self.p.nn_uses.len()),
            untyped: self.p.untyped,
            rt: self.p.rt.tentative(),
        }
    }

    fn keep_spec(&mut self) {
        self.p.rt.keep();
    }

    fn undo_spec(&mut self, s: Spec) {
        self.last_call = s.last_call;
        self.flow = s.flow;
        self.loans = s.loans;
        self.pending_recv = s.pending;
        self.recv_sources = s.sources;
        self.chain_exits.truncate(s.chain_exits);
        self.ctor_exits.truncate(s.ctor_exits);
        if let Some(c) = self.call_moved.last_mut() {
            c.truncate(s.call_moved);
        }
        self.silenced = s.silenced;
        self.p.diags.truncate(s.diags);
        if let Some(v) = &mut self.p.chain_signals {
            v.truncate(s.signals);
        }
        self.p.nn_edges.truncate(s.nn.0);
        self.p.nn_uses.truncate(s.nn.1);
        self.p.untyped = s.untyped;
        self.p.rt.undo(s.rt);
    }

    fn show(&self, t: &Ty) -> String {
        self.p.show(t)
    }

    /// Typname vor `::` oder nach `new`: auch eine extern-Klasse (R-15.2).
    fn resolve_owner(&mut self, t: &ast::Type) -> Ty {
        let before = self.p.owner_position;
        self.p.owner_position = true;
        let r = self.resolve(t);
        self.p.owner_position = before;
        r
    }

    fn resolve(&mut self, t: &ast::Type) -> Ty {
        let scope = self.ctx.tparams.clone();
        self.p.size_cls = self.ctx.class;
        if self.quiet > 0 {
            let n = self.p.diags.len();
            let r = self.p.resolve_type(self.ctx.file, &scope, t);
            if self.quiet == self.counted {
                self.silenced += self.p.diags.len() - n;
            }
            self.p.diags.truncate(n);
            self.p.drop_pending();
            r
        } else {
            let r = self.p.resolve_type(self.ctx.file, &scope, t);
            self.p.check_pending();
            r
        }
    }

    fn self_ty(&self) -> Option<Ty> {
        let d = self.ctx.class?;
        Some(Ty::Named(d, self.p.defs[d].tparams.iter().map(|&p| Ty::Param(p)).collect()))
    }

    fn in_mixin(&self) -> bool {
        self.ctx.class.is_some_and(|d| self.p.defs[d].kind == DefKind::Mixin)
    }

    // ------------------------------------------------------------ Einstiege

    pub fn method(&mut self, m: &MethodInfo, body: &ast::Block) {
        // where-Schranken der Methode gelten im Rumpf (R-7.30)
        self.p.where_p = m.wparams.clone();
        self.p.where_c = m.wcons.clone();
        self.method_body(m, body);
        self.p.where_p.clear();
        self.p.where_c.clear();
    }

    fn method_body(&mut self, m: &MethodInfo, body: &ast::Block) {
        self.frames.push(Frame::new(Some(m.ret.clone()), false));
        self.this_mut = m.mut_this;
        for p in &m.params {
            self.new_local(&p.name, p.ty.clone(), LocalKind::Param(p.mode));
        }
        let completes = self.block(body);
        if completes && m.ret != Ret::Void {
            // R-9.19: assert endet normal und ersetzt kein return
            let also = match body.stmts.last().map(|s| &s.kind) {
                Some(S::Expr(ast::ExprStmt::Expr(e))) if matches!(&e.kind, E::Call { callee, .. } if matches!(&callee.kind, E::Name(n) if n.name == "assert")) => vec!["R-9.19"],
                _ => Vec::new(),
            };
            self.err_also(body.end, "R-8.26", also, format!("{} ends without returning a value", m.name));
        }
        self.frames.pop();
    }

    pub fn main(&mut self, m: &ast::MainDecl) {
        self.frames.push(Frame::new(Some(Ret::Val(Ty::Prim(P::I32))), false));
        self.new_local(&m.args.name, Ty::Vector(Box::new(Ty::Prim(P::String))), LocalKind::Param(Mode::Read));
        if self.block(&m.body) {
            self.err(m.body.end, "R-8.26", "main ends without returning a value");
        }
        self.frames.pop();
    }

    /// Konstruktor (R-7.6, R-7.7), Destruktor oder copy: Rumpf ohne Rückgabewert.
    pub fn ctor_like(&mut self, params: &[PInfo], base_args: Option<&[ast::Arg]>, body: &ast::Block, check_fields: bool, span: Span) {
        self.frames.push(Frame::new(Some(Ret::Void), false));
        self.this_mut = true;
        for p in params {
            self.new_local(&p.name, p.ty.clone(), LocalKind::Param(p.mode));
        }
        if check_fields {
            // R-7.7: bis alle Felder gesetzt sind, dient this nur zum Setzen von Feldern und zum
            // Lesen schon gesetzter
            for name in self.needed_fields() {
                let id = self.next_id;
                self.next_id += 1;
                self.flow.unassigned.insert(id);
                self.ctor_fields.push((name, id));
            }
        }
        if !check_fields {
            self.block(body);
            self.frames.pop();
            return;
        }
        let base = self.ctx.class.and_then(|d| self.p.defs[d].base.clone()).filter(|b| matches!(b, Ty::Named(..)));
        if base_args.is_some() && base.is_none() {
            self.err(span, "R-7.6", "The class has no base class");
        }
        self.ctor_stage = if base.is_some() { CtorStage::BaseOpen } else { CtorStage::Free };
        // R-7.6: Der Basiskonstruktor läuft, sobald alle eigenen Felder gesetzt sind, vor der ersten
        // Anweisung oder nach einer Anweisung der obersten Ebene
        self.push_scope();
        let mark = self.scopes.len() - 1;
        let mut completes = true;
        let mut warned = false;
        for i in 0..=body.stmts.len() {
            if self.ctor_stage == CtorStage::BaseOpen && !self.flow.dead && !self.ctor_open() {
                self.base_ctor_call(base.as_ref(), base_args, mark, span);
                let file = self.ctx.file;
                self.p.rt.base_pos.insert((file, span), i);
            }
            let Some(s) = body.stmts.get(i) else { break };
            if !completes && !warned {
                self.warn(s.span, "R-8.27", "Unreachable code");
                warned = true;
            }
            if !self.stmt(s) {
                completes = false;
            }
        }
        self.check_fields_set(body, completes);
        if self.ctor_stage == CtorStage::BaseOpen {
            // Kein Weg führt zum Basiskonstruktor; geprüft werden seine Argumente trotzdem
            for (_, id) in &self.ctor_fields {
                self.flow.unassigned.remove(id);
            }
            self.base_ctor_call(base.as_ref(), base_args, mark, span);
        }
        self.pop_scope();
        self.frames.pop();
    }

    /// Fehlt noch ein Feld, das der Konstruktor setzen muss?
    fn ctor_open(&self) -> bool {
        self.ctor_fields.iter().any(|(_, id)| self.flow.unassigned.contains(id))
    }

    /// Der Basiskonstruktor (R-7.6), mit den Argumenten von `: base(…)` oder dem parameterlosen; für
    /// `copy` die Kopierdeklaration der Basisklasse. Die Argumente sehen die Parameter und die eigenen
    /// Felder, nicht die Variablen des Rumpfs (`scopes` ab `mark`). Der Aufruf verändert `this` wie
    /// eine `mut`-Methode (R-5.10): Kein eigenes Feld ist noch geliehen, auch nicht an ein Argument.
    fn base_ctor_call(&mut self, base: Option<&Ty>, args: Option<&[ast::Arg]>, mark: usize, span: Span) {
        self.stmt_depth += 1;
        let names: Vec<String> = self.scopes[mark..].iter_mut().flatten().map(|l| std::mem::take(&mut l.name)).collect();
        match (base, args) {
            (Some(b), Some(args)) => {
                self.last_target = None;
                self.new_object(b, args, span, true);
                if let Some(Target::Ctor(_, m)) = self.last_target.take() {
                    let file = self.ctx.file;
                    self.p.rt.base_ctors.insert((file, span), m);
                }
            }
            _ => self.access(&Place::var(THIS), true, span),
        }
        for (l, name) in self.scopes[mark..].iter_mut().flatten().zip(names) {
            l.name = name;
        }
        let depth = self.stmt_depth;
        self.loans.retain(|l| !matches!(l.until, Until::Stmt(d) if d >= depth));
        self.stmt_depth -= 1;
        self.ctor_stage = CtorStage::Free;
    }

    /// R-7.3: der Typ der statischen Konstante, die bei `name` steht
    pub fn static_type(&mut self, ty: &Ty, name: Span) {
        if self.shared_part(ty) {
            // Über shared wäre die Konstante veränderbar, und jeder Thread erreicht sie
            let msg = format!("A static constant cannot contain a shared or weak value ({})", self.p.show(ty));
            self.err(name, "R-7.3", msg);
        }
    }

    /// Enthält ein Wert des Typs einen geteilten Wert oder ein `weak`, auch in einem Teil? `shared`
    /// vor einem kopierbaren Typ ändert nichts (R-4.52); ein Enum steht hier ohne Daten.
    fn shared_part(&self, t: &Ty) -> bool {
        match t {
            Ty::Formed(Form::Weak, _) => true,
            Ty::Formed(Form::Shared, x) => self.p.uncopyable(x) != 0,
            Ty::Nullable(x) | Ty::Vector(x) | Ty::Array(x, _) => self.shared_part(x),
            Ty::Tuple(xs) => xs.iter().any(|x| self.shared_part(x)),
            _ => false,
        }
    }

    /// `at`: die Nummer des Felds in seiner Klasse
    pub fn field_init(&mut self, ty: &Ty, e: &ast::Expr, at: usize) {
        if !self.ctx.is_static {
            self.ctor_stage = CtorStage::Init(at);
        }
        self.frames.push(Frame::new(None, false));
        self.const_init = self.ctx.is_static;
        let t = self.expr(e, Some(ty));
        self.require(&t, ty, e.span, Some(e));
        self.consume(e, &t, ty, "R-5.3", &[]);
        self.const_init = false;
        self.frames.pop();
        if self.ctx.is_static {
            // R-7.3, R-12.8: der Wert steht zur Übersetzungszeit fest; kein Code läuft vor main
            if let Some(span) = runs_code(e) {
                self.err(span, "R-7.3", "The value of a static constant is fixed at compile time and cannot call, create or capture");
            }
        }
    }

    /// Die Felder der Klasse, die ein Konstruktor setzen muss: nicht nullbar, ohne Initialisierer.
    fn needed_fields(&self) -> Vec<String> {
        let Some(d) = self.ctx.class else { return Vec::new() };
        self.p.defs[d].fields.iter().filter(|f| !f.is_static && !f.has_init && !matches!(f.ty, Ty::Nullable(_))).map(|f| f.name.clone()).collect()
    }

    /// R-7.7 (M53): das Feld `f` der Klasse `owner` von `this` wird gelesen, bevor es gesetzt ist: ein
    /// eigenes, das der Konstruktor noch nicht gesetzt hat, ein geerbtes vor dem Basiskonstruktor
    /// (R-7.6) oder in einem Feldinitialisierer eines, das nicht weiter oben einen Wert bekommen hat
    /// (R-7.3).
    fn ctor_read(&mut self, f: &FieldInfo, owner: DefId, span: Span) {
        if f.is_static {
            return;
        }
        let name = f.name.as_str();
        if self.ctor_stage != CtorStage::Free && self.ctx.class != Some(owner) {
            let when = if self.ctor_stage == CtorStage::BaseOpen {
                "before the base constructor has run"
            } else {
                "in a field initializer, which runs before the base constructor"
            };
            self.err(span, "R-7.7", format!("The inherited field {name} is used {when}"));
            return;
        }
        if let CtorStage::Init(at) = self.ctor_stage {
            if !self.p.defs[owner].fields.iter().take(at).any(|x| x.name == name && x.has_init) {
                self.err(span, "R-7.7", format!("Field {name} is not set yet here; an initializer reads only fields with an initializer above it"));
            }
            return;
        }
        if self.ctor_fields.is_empty() {
            return;
        }
        if self.ctor_target.as_deref() == Some(name) {
            self.ctor_target = None;
            return;
        }
        let id = self.ctor_fields.iter().find(|(n, _)| n == name).map(|(_, id)| *id);
        if let Some(id) = id {
            if self.flow.unassigned.remove(&id) {
                self.err(span, "R-7.7", format!("Field {name} is read before the constructor has assigned it"));
            }
        }
    }

    /// R-7.7 (M53): this wird anders verwendet als zum Setzen und Lesen von Feldern, bevor alle
    /// Felder gesetzt sind (Aufruf einer Methode, Weitergabe).
    fn ctor_this(&mut self, span: Span) {
        if let CtorStage::Init(_) = self.ctor_stage {
            self.err(span, "R-7.7", "this is used in a field initializer, before the object is complete");
            return;
        }
        let open = self.ctor_fields.iter().find(|(_, id)| self.flow.unassigned.contains(id)).map(|(n, _)| n.clone());
        if let Some(name) = open {
            self.err(span, "R-7.7", format!("this is used before the constructor has assigned field {name}"));
            for (_, id) in &self.ctor_fields {
                self.flow.unassigned.remove(id);
            }
        } else if self.ctor_stage == CtorStage::BaseOpen {
            self.err(span, "R-7.7", "this is used before the base constructor has run");
            self.base_uses_this = true;
        }
    }

    /// Das eigene Feld, das `e` als Ziel einer Zuweisung nennt (`f` oder `this.f`), im Konstruktor.
    fn ctor_field_of(&self, e: &ast::Expr) -> Option<(String, LocalId)> {
        if self.ctor_fields.is_empty() {
            return None;
        }
        let name = match &unparen(e).kind {
            E::Name(n) if self.find_local(&n.name).is_none() => &n.name,
            E::Member { object, name, .. } if matches!(unparen(object).kind, E::This) => &name.name,
            _ => return None,
        };
        self.ctor_fields.iter().find(|(n, _)| n == name).cloned()
    }

    /// R-7.7: ein `return` verlässt den Konstruktor; ob alle Felder gesetzt sind, meldet
    /// `check_fields_set`, denn ein `finally` darum herum läuft noch.
    fn ctor_return(&mut self, span: Span) {
        if self.ctor_fields.is_empty() || self.quiet > 0 || self.is_lambda_frame() || self.flow.dead {
            return;
        }
        let open = self.ctor_fields.iter().map(|(_, id)| *id).filter(|id| self.flow.unassigned.contains(id)).collect();
        self.ctor_exits.push(CtorExit { span, open, early: self.ctor_stage == CtorStage::BaseOpen });
    }

    /// R-7.7: jedes nicht nullbare Feld ohne Initialisierer ist an jedem Ausgang des Konstruktors
    /// gesetzt; gemeldet wird je Ausgang das erste, das fehlt.
    fn check_fields_set(&mut self, body: &ast::Block, completes: bool) {
        if completes {
            self.ctor_return(body.end);
        }
        for CtorExit { span, open, early } in std::mem::take(&mut self.ctor_exits) {
            let missing = self.ctor_fields.iter().find(|(_, id)| open.first() == Some(id)).map(|(n, _)| n.clone());
            if let Some(name) = missing {
                self.err(span, "R-7.7", format!("Field {name} is not initialized on every path through the constructor"));
            } else if early {
                self.err(span, "R-7.7", "The constructor returns before the base constructor has run; it runs after the statement that sets the last field");
            }
        }
    }

    // ------------------------------------------------------------ Namen

    fn push_scope(&mut self) {
        self.scopes.push(Vec::new());
    }

    fn pop_scope(&mut self) {
        let depth = self.scopes.len();
        self.loans.retain(|l| !matches!(l.until, Until::Block(d) if d >= depth));
        self.scopes.pop();
    }

    fn find_local(&self, name: &str) -> Option<&Local> {
        self.scopes.iter().rev().flat_map(|s| s.iter().rev()).find(|l| l.name == name)
    }

    fn local_by_id(&self, id: LocalId) -> Option<&Local> {
        self.scopes.iter().flat_map(|s| s.iter()).find(|l| l.id == id)
    }

    fn new_local(&mut self, name: &str, ty: Ty, kind: LocalKind) -> LocalId {
        let id = self.next_id;
        self.next_id += 1;
        let frame = self.frames.len();
        let sig = local_sig(self.locals_sig(), id, &ty);
        self.scopes.last_mut().unwrap().push(Local { name: name.to_string(), ty, kind, id, frame, origin: Vec::new(), clit: None, late: None, late_by: None, source: Source::Other, sig, role: ast::Role::Local });
        id
    }

    /// Kennzahl der sichtbaren Variablen (`Local::sig`)
    fn locals_sig(&self) -> u64 {
        self.scopes.iter().rev().find_map(|s| s.last()).map_or(0, |l| l.sig)
    }

    fn declare(&mut self, name: &ast::Ident, ty: Ty, kind: LocalKind) -> LocalId {
        if self.quiet == 0 {
            let file = self.ctx.file;
            self.p.rt.decls.insert((file, name.span), ty.clone());
        }
        // M43: Der Parameter eines Lambdas von flatMap heißt name$N; auch er verdeckt nichts
        let plain = plain_name(&name.name);
        if self.find_local(&name.name).is_some() || plain != name.name && self.find_local(plain).is_some() {
            self.err(name.span, "R-8.17", format!("{} shadows a visible variable", name.name));
        }
        let ty = if self.concat_element(&name.name, &ty, (name.span.line, name.span.col)) { ty } else { Ty::Error };
        self.new_local(&name.name, ty, kind)
    }

    /// M43 (R-13.114): Das Element nach concat heißt in jedem Teil der Kette
    /// `$seqcN_Zeile_Spalte` (Umschreibung); alle Teile verlangen denselben Elementtyp, gemeldet
    /// an der Stelle von concat. false: der Typ weicht ab (das Element gilt dann als fehlerhaft,
    /// ohne Folgemeldungen). `by` unterscheidet die Teile: Derselbe Teil bestimmt seinen Typ bei
    /// jedem Durchlauf durch einen Schleifenrumpf neu (Stelle des Namens bzw. Nummer des Werts).
    fn concat_element(&mut self, name: &str, ty: &Ty, by: (u32, u64)) -> bool {
        // M45: Hilfsformen der Umschreibung für mehrteilige Elemente (R-13.116, R-13.114) und das
        // Argument von zip (R-13.117): $seqp_Zeile_Spalte_Art_Operation_Soll_Ist, $seqy_Zeile_Spalte_Stufe
        if name.starts_with("$seqp_") || name.starts_with("$seqy_") {
            let fs: Vec<&str> = name.split('_').collect();
            let span = Span { line: fs[1].parse().unwrap_or(0), col: fs[2].parse().unwrap_or(0) };
            if fs[0] == "$seqy" {
                self.err(span, "R-13.117", format!("The argument of zip cannot contain {}", fs[3]));
                return true;
            }
            let (kind, op) = (fs[3], fs[4]);
            let (want, got): (usize, usize) = (fs[5].parse().unwrap_or(0), fs[6].parse().unwrap_or(0));
            let (rule, msg) = match kind {
                "l" => ("R-13.116", format!("{op} needs a lambda with {want} parameters, one for each part of the element, not {got}")),
                "f" => ("R-13.116", format!("for needs {} for the parts of the element, not {got}", count_of(want, "name"))),
                _ if op == "concat" => ("R-13.114", format!("concat needs the same number of parts on both sides, not {want} and {got}")),
                _ if op == "unpack" => ("R-13.126", format!("unpack needs an element with one part, not {}", count_of(got, "part"))),
                _ => ("R-13.116", format!("{op} needs an element with {}, not {}", count_of(want, "part"), count_of(got, "part"))),
            };
            self.err(span, rule, msg);
            return true;
        }
        // M54 (R-8.23): mut in einer Zerlegung über einer Kette: $seqd_Zeile_Spalte
        if name.starts_with("$seqd_") {
            let fs: Vec<&str> = name.split('_').collect();
            let span = Span { line: fs[1].parse().unwrap_or(0), col: fs[2].parse().unwrap_or(0) };
            self.err(span, "R-8.23", "mut in a decomposition is only allowed over an array, a vector or a slice, not over a chain");
            return true;
        }
        // M46: sammelnde Stufe im Lambda von flatMap oder im Argument von concat:
        // $seqq_Zeile_Spalte_Stufe (R-13.118)
        if name.starts_with("$seqq_") {
            let fs: Vec<&str> = name.split('_').collect();
            let span = Span { line: fs[1].parse().unwrap_or(0), col: fs[2].parse().unwrap_or(0) };
            self.err(span, "R-13.118", format!("{} cannot stand in the lambda of flatMap or in the argument of concat", fs[3]));
            return true;
        }
        // M46 (R-8.23): Zerlegung über Einträge einer Map: $seqm_Zeile_Spalte_Namen ist ein
        // Entry<K, V>; M49: oder ein Tupel mit so vielen Elementen, wie es Namen gibt
        if name.starts_with("$seqm_") {
            if ty.is_error() {
                return true;
            }
            let fs: Vec<&str> = name.split('_').collect();
            let span = Span { line: fs[1].parse().unwrap_or(0), col: fs[2].parse().unwrap_or(0) };
            let n: usize = fs.get(3).and_then(|x| x.parse().ok()).unwrap_or(2);
            let entry = self.p.std_def("cres.collections.Entry");
            // ein nullbares Element zerlegt for nicht (R-8.23)
            let core = if matches!(ty.unformed(), Ty::Nullable(_)) { Ty::Error } else { ty.unformed().core().clone() };
            // M54: mut je Teil (b/r und je Teil 1 oder 0, siehe die Umschreibung)
            let flags = fs.get(4).copied().unwrap_or("");
            if flags.starts_with('r') && flags[1..].contains('1') {
                self.err(span, "R-8.23", "A part with mut requires mut before the source of the loop");
                return false;
            }
            if entry.is_some_and(|d| matches!(&core, Ty::Named(x, _) if *x == d)) {
                if flags.len() > 1 && flags[1..].contains('1') {
                    self.err(span, "R-8.23", "A decomposition of entries (Entry<K, V>) cannot have parts with mut");
                    return false;
                }
                if n == 2 {
                    return true;
                }
                self.err(span, "R-8.23", format!("A decomposition of entries (Entry<K, V>) needs two names, not {n}"));
                return false;
            }
            if let Ty::Tuple(ts) = &core {
                if ts.len() == n {
                    return true;
                }
                let msg = format!("A decomposition of {} needs {} names, not {n}", self.show(ty), ts.len());
                self.err(span, "R-8.23", msg);
                return false;
            }
            let msg = format!("A decomposition in for is only allowed over a chain, over entries (Entry<K, V>) or over tuples, not over {}", self.show(ty));
            self.err(span, "R-8.23", msg);
            return false;
        }
        // M49 (R-13.126): unpack bindet den Teil als $sequ_Zeile_Spalte_Zahl; ein Tupel mit einer
        // anderen Zahl von Elementen geht als Rückmeldung an den Abgleich (Ziffer als Art)
        if name.starts_with("$sequ_") {
            if ty.is_error() {
                return true;
            }
            let fs: Vec<&str> = name.split('_').collect();
            let span = Span { line: fs[1].parse().unwrap_or(0), col: fs[2].parse().unwrap_or(0) };
            let n: usize = fs.get(3).and_then(|x| x.parse().ok()).unwrap_or(2);
            let entry = self.p.std_def("cres.collections.Entry");
            let core = if matches!(ty.unformed(), Ty::Nullable(_)) { Ty::Error } else { ty.unformed().core().clone() };
            if entry.is_some_and(|d| matches!(&core, Ty::Named(x, _) if *x == d)) && n == 2 {
                return true;
            }
            if let Ty::Tuple(ts) = &core {
                if ts.len() == n {
                    return true;
                }
                if (3..=9).contains(&ts.len()) && self.p.chain_signals.is_some() {
                    let d = char::from_digit(ts.len() as u32, 10).unwrap();
                    self.chain_signal(d, span);
                    return false;
                }
                self.err(span, "R-13.126", format!("unpack supports tuples with 2 to 9 elements, not {}", ts.len()));
                return false;
            }
            let msg = format!("unpack needs an element of a tuple type or Entry<K, V>, not {}", self.show(ty));
            self.err(span, "R-13.126", msg);
            return false;
        }
        // M49 (R-13.127): thenBy an einer anderen Stelle als direkt hinter sortedBy
        if name.starts_with("$seqt_") {
            let fs: Vec<&str> = name.split('_').collect();
            let span = Span { line: fs[1].parse().unwrap_or(0), col: fs[2].parse().unwrap_or(0) };
            self.err(span, "R-13.127", format!("{} must directly follow sortedBy, sortedByDescending or another thenBy", fs[3]));
            return true;
        }
        if name.starts_with("$seqf_") {
            let fs: Vec<&str> = name.split('_').collect();
            let span = Span { line: fs[1].parse().unwrap_or(0), col: fs[2].parse().unwrap_or(0) };
            self.err(span, "R-13.114", "flatMap needs a regular lambda with one parameter and an expression as its body");
            return true;
        }
        if !name.starts_with("$seqc") || ty.is_error() {
            return true;
        }
        let pt = match self.concat_types.get(name) {
            Some((pt, first)) if *first != by => pt.clone(),
            _ => {
                self.concat_types.insert(name.to_string(), (ty.clone(), by));
                return true;
            }
        };
        if pt.unformed() == ty.unformed() {
            return true;
        }
        let ps: Vec<&str> = name.split('_').collect();
        let span = Span { line: ps[1].parse().unwrap_or(0), col: ps[2].parse().unwrap_or(0) };
        let msg = format!("concat needs the same element type in both parts, not {} and {}", self.show(&pt), self.show(ty));
        self.err(span, "R-13.114", msg);
        false
    }

    fn frame(&mut self) -> &mut Frame {
        self.frames.last_mut().unwrap()
    }

    // ------------------------------------------------------------ Flussanalyse

    /// Ist der Typ nullbar (auch hinter einer Besitzform)?
    fn nullable(t: &Ty) -> bool {
        match t {
            Ty::Nullable(_) | Ty::Null => true,
            Ty::Formed(_, x) => Self::nullable(x),
            _ => false,
        }
    }

    /// Der verengte Typ (R-6.5): ohne `?`, mit derselben Besitzform.
    fn strip_null(t: &Ty) -> Ty {
        match t {
            Ty::Nullable(x) => (**x).clone(),
            Ty::Formed(f, x) => Ty::Formed(*f, Box::new(Self::strip_null(x))),
            other => other.clone(),
        }
    }

    /// Typ einer lokalen Variablen an dieser Stelle (verengt, falls ein Fakt gilt).
    fn local_type(&self, l: &Local) -> Ty {
        if self.flow.dead || self.flow.nonnull.contains(&l.id) {
            Self::strip_null(&l.ty)
        } else {
            l.ty.clone()
        }
    }

    /// Wird ein Wert dieses Typs verschoben statt kopiert (Kapitel 5, Abschnitt 7)?
    fn movable(&self, t: &Ty) -> bool {
        match t {
            Ty::Named(d, _) => match self.p.defs[*d].kind {
                DefKind::Enum => self.p.defs[*d].variants.iter().any(|v| !v.fields.is_empty()),
                _ => true,
            },
            // mit der Schranke Copyable kopierbar (R-7.29, R-5.26)
            Ty::Param(p) => !self.p.param_copyable(*p),
            Ty::Vector(_) | Ty::Array(..) | Ty::Func(..) => true,
            Ty::Tuple(ts) => ts.iter().any(|t| self.movable(t)),
            Ty::Nullable(x) => self.movable(x),
            _ => false,
        }
    }

    /// Elementtypen bei der Ansicht als Slice und zwischen Arrays (R-4.31): gleicher Typ und
    /// gleiche Besitzform. Die Form darf nur abweichen, wo sie nichts bedeutet (Werte, die
    /// nicht verschoben werden). Sonst hielte ein `Slice<shared T>` über eigenen Elementen
    /// geteilte Verweise auf Objekte, die mit ihrem Behälter freigegeben werden.
    fn same_element(&self, a: &Ty, b: &Ty) -> bool {
        let form = |t: &Ty| match t {
            Ty::Formed(Form::Plain, _) => None,
            Ty::Formed(f, _) => Some(*f),
            _ => None,
        };
        a.unformed() == b.unformed() && (form(a) == form(b) || !self.movable(a.unformed()))
    }

    fn is_shared(t: &Ty) -> bool {
        match t {
            Ty::Formed(Form::Shared, _) => true,
            Ty::Nullable(x) => Self::is_shared(x),
            _ => false,
        }
    }

    /// R-4.52: Hält ein Wert dieses Typs ein geteiltes Objekt? 2: ja (vor einer Klasse, einem
    /// Vektor, einem Array, einem Funktionstyp, einem Enum mit Daten und einem Tupel mit einem
    /// Teil, der nicht kopierbar ist); 1: das entscheidet ein Typargument; 0: nein, `t` ist nicht
    /// `shared` oder `shared` steht vor einem kopierbaren Typ und ändert nichts, auch nicht am
    /// Schreibrecht und an den Leihen.
    fn shares(&self, t: &Ty) -> u8 {
        match t {
            Ty::Formed(Form::Shared, x) => self.p.uncopyable(x),
            Ty::Nullable(x) => self.shares(x),
            _ => 0,
        }
    }

    /// Nimmt `shared` einem Ort die Bindung an das Schreibrecht seiner Wurzel? Entscheidet ein
    /// Typargument, gilt nur, was mit und ohne geteiltes Objekt erlaubt ist (R-4.52). Eine
    /// `mut`-Methode (R-5.10) gibt es nur an einem Objekt; dort ist es das geteilte.
    fn shares_write(&self, t: &Ty, rule: &str) -> bool {
        match self.shares(t) {
            0 => false,
            1 => rule == "R-5.10",
            _ => true,
        }
    }

    /// Die lokale Variable, wenn der Ausdruck nur ihr Name ist, auch in Klammern (`x` in `x == null`,
    /// `take(mut x)`). Kein Pfad: Nach Schritten wird hier nicht gefragt.
    fn local_id_of(&self, e: &ast::Expr) -> Option<LocalId> {
        match &e.kind {
            E::Paren(x) => self.local_id_of(x),
            E::Name(n) => self.find_local(&n.name).map(|l| l.id),
            _ => None,
        }
    }

    /// `W(c)` und `F(c)` (R-6.6), wie sie gelten, nachdem `c` ausgewertet ist: Gefragt wird direkt
    /// nach der Prüfung von `c`.
    fn facts(&self, e: &ast::Expr) -> Facts {
        let none = Facts::default;
        match &e.kind {
            E::Paren(x) => self.facts(x),
            E::Unary { op: U::Not, expr } => {
                let (w, f) = self.facts(expr);
                (f, w)
            }
            E::Binary { op: B::And | B::Or, .. } => self.and_or.clone(),
            E::Binary { op: op @ (B::Eq | B::Ne), left, right } => {
                let var = if is_null_lit(right) {
                    self.local_id_of(left)
                } else if is_null_lit(left) {
                    self.local_id_of(right)
                } else {
                    None
                };
                let Some(v) = var else { return none() };
                let one: BTreeSet<LocalId> = [v].into_iter().collect();
                if *op == B::Ne {
                    (one, BTreeSet::new())
                } else {
                    (BTreeSet::new(), one)
                }
            }
            _ => none(),
        }
    }

    /// Warum der Wert von `e` nullbar ist (für Meldungen).
    fn null_reason(&self, e: &ast::Expr) -> Vec<&'static str> {
        match &e.kind {
            E::Paren(x) => self.null_reason(x),
            E::Name(n) => match self.find_local(&n.name) {
                Some(l) => {
                    let mut v: Vec<&'static str> = self.flow.lost.get(&l.id).copied().into_iter().collect();
                    v.extend(l.origin.iter().copied());
                    v
                }
                None => vec!["R-6.4"],
            },
            E::Member { .. } | E::Index { .. } => vec!["R-6.4"],
            E::As { .. } => vec!["R-6.21", "R-4.23"],
            E::Call { callee, .. } => match &callee.kind {
                E::Member { name, .. } if name.name == "lock" => vec!["R-6.22", "R-4.41"],
                E::Static(sr) if sr.member.name == "readLine" => vec!["R-13.21"],
                _ => Vec::new(),
            },
            _ => Vec::new(),
        }
    }

    /// M59: Der Zugriffspfad von `e` (Kapitel 5, Abschnitt 3.1): der einzige Abstieg durch Klammern,
    /// Felder, Elemente, Bereiche und `as` bis zur Wurzel. Ob der Ausdruck ein Ort ist, was er leiht
    /// und ob man über ihn schreiben darf, fragen die Funktionen danach den Pfad, nicht den
    /// Syntaxbaum. Ein neuer Schritt wird hier und in `AccessPath` eingetragen, eine neue Wurzel hier.
    fn path_of<'e>(&self, e: &'e ast::Expr) -> AccessPath<'e> {
        let mut steps = Vec::new();
        let mut x = e;
        loop {
            let (kind, safe, seg, object): (PathStep, bool, &'e str, &'e ast::Expr) = match &x.kind {
                E::Paren(y) => {
                    x = y;
                    continue;
                }
                E::Member { object, name, safe, .. } => {
                    (if is_element_seg(&name.name) { PathStep::Elem } else { PathStep::Field }, *safe, &name.name, object)
                }
                E::Index { object, cont, .. } => (PathStep::Index, *cont, "[]", object),
                E::Slice { object, cont, .. } => (PathStep::Range, *cont, "", object),
                E::As { expr, .. } => (PathStep::As, false, "", expr),
                _ => break,
            };
            steps.push(Step { kind, safe, seg, object });
            x = object;
        }
        steps.reverse();
        let root = match &x.kind {
            E::This => PathRoot::This,
            E::Name(n) => match self.find_local(&n.name) {
                Some(l) => PathRoot::Local(l.id),
                None => match self.self_ty().and_then(|st| self.p.field_of(&st, &n.name)) {
                    Some((f, _)) if f.is_static => PathRoot::StaticName,
                    Some(_) if !self.ctx.is_static => PathRoot::Field(&n.name),
                    _ => PathRoot::Name,
                },
            },
            E::Static(_) => PathRoot::Static,
            E::Call { .. } => PathRoot::Call,
            E::Conditional { then: a, otherwise: b, .. } | E::Coalesce { left: a, right: b } => PathRoot::Choice(a, b),
            _ => PathRoot::Temp,
        };
        AccessPath { root, root_expr: x, steps }
    }

    /// Ort eines Ausdrucks (Kapitel 5, Abschnitt 3.1), falls er einer ist.
    fn place_of(&self, e: &ast::Expr) -> Option<Place> {
        self.path_of(e).place()
    }

    /// Das Ergebnis `ref T` oder `ref mut T`, wenn die Wurzel des Pfads ein solcher Aufruf ist.
    fn ref_bits_of(&self, pa: &AccessPath) -> Option<RefCall> {
        match pa.root {
            PathRoot::Call => self.ref_calls.get(&pa.root_expr.span).copied(),
            _ => None,
        }
    }

    /// M54 (R-8.18): ein Element einer statischen Konstante (`K::C.0`, im Rumpf `C.0`)
    fn static_element(&self, pa: &AccessPath) -> bool {
        let n = pa.steps.len();
        n > 0 && pa.elems_up_to(n, false) && matches!(pa.root, PathRoot::Static | PathRoot::StaticName)
    }

    /// F-8, R-5.17/j: eine statische Konstante (`K::C`, im Rumpf `C`) oder ein Element davon, auch
    /// eines mit Index (`K::C[0]`, `K::C.0[1]`): ein Ort zum lesenden Binden. `n`: die ersten n Schritte
    fn static_up_to(&mut self, pa: &AccessPath, n: usize) -> bool {
        if !pa.elems_up_to(n, true) {
            return false;
        }
        match (&pa.root, &pa.root_expr.kind) {
            (PathRoot::StaticName, _) => true,
            (PathRoot::Static, _) if n > 0 => true,
            // K::C allein: ein statisches Feld, kein Enum-Wert und keine Methode
            (PathRoot::Static, E::Static(sr)) => matches!(self.probe(|c| {
                c.static_value(sr);
                c.last_target.clone()
            }), Some(Target::StaticField(..))),
            _ => false,
        }
    }

    /// Ist der ganze Ausdruck eine statische Konstante oder ein Element davon?
    fn static_place(&mut self, e: &ast::Expr) -> bool {
        let pa = self.path_of(e);
        let n = pa.steps.len();
        self.static_up_to(&pa, n)
    }

    /// R-5.17/k, R-4.23/c: Ein lesend gebundener Pfad mit `?.` oder `as` (`ref Item? x = (v as Box)?.item;`)
    /// leiht den Ort, an dem er beginnt, bis zum Blockende; unter einer statischen Konstante braucht er
    /// keine Leihe. Beginnt er an einem Zwischenwert, muss ein Wert vom Typ `shared T` auf ihm liegen:
    /// Die Laufzeit hält den letzten solchen Verweis und sperrt sein Objekt (R-5.17/g). Eine Auswahl mit
    /// einem eigenen Zweig ist kein solcher Wert, auch wenn sie den Typ `shared T` hat (F-35). `false`:
    /// Der Pfad hat weder `?.` noch `as`, oder er beginnt an einem Zwischenwert ohne `shared`.
    fn read_base(&mut self, pa: &AccessPath, depth: usize) -> bool {
        // F-16 (20.12.2026): ohne ?. und as nur ein Pfad, der an einem Zwischenwert beginnt und
        // durch einen Wert vom Typ shared T geht (R-5.24/m); den Rest entscheiden die Fälle davor
        let indirect = pa.indirect();
        // von oben der erste Anfang, der ein Ort ist oder zu einer statischen Konstante gehört; ein
        // Bereich beendet die Suche
        let mut n = pa.steps.len();
        let mut shared = false;
        loop {
            if pa.place_up_to(n) {
                if !indirect {
                    return false;
                }
                self.push_loan(pa.prefix(n), false, Until::Block(depth), "R-5.17");
                return true;
            }
            if self.static_up_to(pa, n) {
                return indirect;
            }
            if n == 0 {
                return shared;
            }
            let s = &pa.steps[n - 1];
            match s.kind {
                PathStep::Range => return shared,
                PathStep::As => {}
                _ => shared = shared || self.shares_expr(s.object),
            }
            n -= 1;
        }
    }

    /// Liefert der Ausdruck sicher ein geteiltes Objekt (`shares`), das ein Verweis hält? Eine Auswahl
    /// mit einem eigenen Zweig nicht, auch wenn sie den Typ `shared T` hat (F-35).
    fn shares_expr(&mut self, e: &ast::Expr) -> bool {
        let t = self.probe(|c| c.expr(e, None));
        self.shares(&t) == 2 && !self.has_own_arm(e)
    }

    /// F-35: Die Auswahl `e` hat den Typ `t`, ihre Zweige die Typen in `arms`. Geteilt ist sie, sobald
    /// ein Zweig es ist (R-8.9); ist es der andere nicht und auch nicht `null`, merkt sich die Prüfung
    /// das: Darunter bindet kein `ref` (F-35), ein `as` gibt sie nicht weiter (F-43), und Elemente sind
    /// kein Ziel (F-44). Nur hier stehen die Typen der Zweige fest: Eine Variable kann in ihrem Zweig
    /// verengt sein.
    fn note_arms(&mut self, e: &ast::Expr, t: &Ty, arms: [(&ast::Expr, &Ty); 2]) {
        let key = self.key(e);
        if self.shares(t) == 2 && arms.iter().any(|(x, xt)| !is_null_lit(x) && (self.shares(xt) != 2 || self.has_own_arm(x))) {
            self.own_arms.insert(key);
        } else {
            self.own_arms.remove(&key);
        }
    }

    /// Ist `e`, auch in Klammern und hinter `as`, eine Auswahl vom Typ `shared T` mit einem eigenen Zweig?
    fn has_own_arm(&self, e: &ast::Expr) -> bool {
        match &e.kind {
            E::Paren(x) | E::As { expr: x, .. } => self.has_own_arm(x),
            _ => self.own_arms.contains(&self.key(e)),
        }
    }

    fn place_name(&self, p: &Place) -> String {
        let mut s = if p.root == THIS { "this".to_string() } else { self.local_by_id(p.root).map(|l| l.name.clone()).unwrap_or_default() };
        for f in &p.path {
            if f == "[]" {
                s.push_str("[…]");
            } else {
                // M50: ein Tupelelement heißt wie geschrieben (t.0, R-4.49)
                s.push('.');
                s.push_str(f.strip_prefix('$').filter(|x| x.starts_with(|c: char| c.is_ascii_digit())).unwrap_or(f));
            }
        }
        s
    }

    /// Rahmen, die die Variable erfassen (innere Lambdas).
    fn capturing_frames(&self, id: LocalId) -> std::ops::Range<usize> {
        let decl = if id == THIS { 1 } else { self.local_by_id(id).map(|l| l.frame).unwrap_or(self.frames.len()) };
        decl.min(self.frames.len())..self.frames.len()
    }

    fn captured_by_own_lambda(&self, id: LocalId) -> bool {
        self.capturing_frames(id).any(|f| self.frames[f].own_lambda)
    }

    /// Zugriff auf einen Ort prüfen: `erlaubt_L(κ, p)`.
    fn access(&mut self, p: &Place, mutable: bool, span: Span) {
        if self.flow.dead {
            return;
        }
        // Zugriffe eines Lambdas auf erfasste Orte prüft die Erfassungsstelle (R-10.7).
        for f in self.capturing_frames(p.root) {
            let acc = &mut self.frames[f].capture_access;
            match acc.iter_mut().find(|(r, _)| *r == p.root) {
                Some(e) => e.1 |= mutable,
                None => acc.push((p.root, mutable)),
            }
            if mutable && !self.frames[f].mut_spans.iter().any(|(r, _)| *r == p.root) {
                self.frames[f].mut_spans.push((p.root, span));
            }
        }
        let Some(l) = self.loans.iter().rev().find(|l| l.conflicts(mutable, p)).cloned() else { return };
        let rule = l.rule;
        let how = if l.mutable { "borrowed mutably" } else { "borrowed read-only" };
        let what = if mutable { "modified" } else { "read" };
        self.err(span, rule, format!("{} is {how} and cannot be {what} here", l.what));
    }

    fn push_loan(&mut self, place: Place, mutable: bool, until: Until, rule: &'static str) {
        let shared_root = place.root != THIS && self.local_by_id(place.root).is_some_and(|l| self.shares(&l.ty) > 0);
        let what = self.place_name(&place);
        self.loans.push(Loan { mutable, place, shared_root, until, rule, what });
    }

    /// Eine eigene Variable vom Typ `Slice<T>` oder `Slice<T>?` ist eine lesende Leihe der Quelle
    /// (Kapitel 5, Abschnitt 7: `borrow s = &ro v`), keine Besitzerin: Über sie ist nichts
    /// schreibbar, und gesetzt wird sie nur bei der Deklaration. Schreibbar ist nur der Parameter
    /// `mut Slice<T>`.
    fn is_slice_view(l: &Local) -> bool {
        !l.kind.is_borrow() && l.ty.is_slice()
    }

    /// R-4.51: Ein Wert vom Typ `Slice<T>` wird nicht Teil eines anderen Werts (auch mit
    /// abgeleitetem Typ). true: gemeldet
    fn slice_stored(&mut self, t: &Ty, what: &str, span: Span) -> bool {
        if t.is_slice() {
            let msg = crate::defs::slice_misuse(&self.show(t), what);
            self.err(span, "R-4.51", msg);
        }
        t.is_slice()
    }

    /// `null` hat einen Typ nur aus dem Zusammenhang (R-4.40), und `void` ist kein Typ eines Werts
    /// (R-4.45). Meldet beides an `e`, wo kein Zusammenhang einen Typ nennt; `true`, wenn gemeldet wurde.
    fn no_value(&mut self, t: &Ty, e: &ast::Expr, what: &str) -> bool {
        match t {
            Ty::Null => self.err(e.span, "R-4.40", "null requires a nullable type from context"),
            Ty::Void => {
                let also = if has_safe_access(e) { vec!["R-6.17"] } else { Vec::new() };
                self.err_also(e.span, "R-4.45", also, format!("{what} cannot have type void"));
            }
            _ => return false,
        }
        true
    }

    /// Lebt die Quelle eines Bereichs bis zum Blockende (R-5.17)? Eine Variable, `this`, eine
    /// statische Konstante oder ein Ergebnis `ref T`, das sich binden lässt; kein Zwischenwert. Bei
    /// `b ? x : y` und `x ?? y` beide Seiten.
    fn range_source_lives(&self, e: &ast::Expr) -> bool {
        let pa = self.path_of(e);
        match pa.root {
            PathRoot::Choice(a, b) => self.range_source_lives(a) && self.range_source_lives(b),
            PathRoot::This => true,
            _ => pa.named_root() || self.ref_bits_of(&pa).is_some_and(|r| r.bindable),
        }
    }

    /// `Slice<T> s = e;`: Die Quellen aller Bereiche, die `s` sein kann, leben so lange wie `s`. (Kein
    /// Pfad eines Orts: `slice_init` folgt den Werten, die `s` sein kann; nach dem Ort fragt
    /// `range_source_lives`.)
    fn slice_init(&mut self, e: &ast::Expr) {
        match &e.kind {
            E::Paren(x) | E::As { expr: x, .. } => self.slice_init(x),
            E::Conditional { then: a, otherwise: b, .. } | E::Coalesce { left: a, right: b } => {
                self.slice_init(a);
                self.slice_init(b);
            }
            E::Slice { object, .. } if !self.range_source_lives(object) => {
                self.err(e.span, "R-5.17", "A range of a temporary value cannot be bound; bind the value to a variable first");
            }
            _ => {}
        }
    }

    /// Lesende Leihe für einen Bereich über `object` (bis zum Ende der Anweisung): auf dem Ort, an
    /// dem der Pfad beginnt, aber nicht durch einen weiteren Bereich hindurch. Bei `b ? x : y` und
    /// `x ?? y` ist die Quelle eines der beiden; geliehen werden beide.
    fn lend_range(&mut self, object: &ast::Expr) {
        let pa = self.path_of(object);
        if !pa.no_range() {
            return;
        }
        if let Some(pl) = pa.start_place() {
            let sd = self.stmt_depth;
            self.push_loan(pl, false, Until::Stmt(sd), "R-5.17");
        } else if let PathRoot::Choice(a, b) = pa.root {
            self.lend_range(a);
            self.lend_range(b);
        }
    }

    /// Lässt sich der Wert an einem Ort vom Typ `t` über einen veränderbaren Borrow ersetzen (R-8.19)?
    /// Nur ein Wert eines kopierbaren Typs (R-5.26); jedes andere Objekt bleibt an seinem Platz (R-5.12).
    fn replaceable(&self, t: &Ty) -> bool {
        self.p.uncopyable(t) == 0
    }

    /// Verlangt ein veränderbarer Borrow vom Typ `t` einen Ort mit genau diesem Typ (R-8.19)? Ja, wenn
    /// sich der Wert ersetzen lässt. Bei `T?` steht das erst mit dem Typargument fest: Den Aufruf mit
    /// `mut T?` beantwortet in einem Mixin für `T = i64` ein Rumpf mit `mut i64?`, der `null` setzen darf.
    fn exact_type(&self, t: &Ty) -> bool {
        self.replaceable(t) || (Self::nullable(t) && matches!(t.core(), Ty::Param(_)))
    }

    /// Haben ein Ort vom Typ `place` und ein Borrow vom Typ `t` denselben Typ? `shared` vor einem
    /// kopierbaren Typ zählt nicht (R-4.52).
    fn same_place(&self, place: &Ty, t: &Ty) -> bool {
        match (place, t) {
            (Ty::Nullable(a), Ty::Nullable(b)) => self.same_place(a, b),
            _ => self.same_element(place, t),
        }
    }

    /// R-8.19: Über einen veränderbaren Borrow vom kopierbaren Typ `want` lässt sich der Wert ersetzen.
    /// Der Ort `e` (Typ des Ausdrucks: `at`) hat dann genau diesen Typ, sonst stünde dort danach ein
    /// Wert, den es in seinem Typ nicht gibt. Bei einer verengten Variable genügt ihr deklarierter Typ;
    /// ist `want` nullbar, endet ihre Verengung (R-6.11). `false`: gemeldet
    fn place_type(&mut self, e: &ast::Expr, at: &Ty, want: &Ty, rule: &'static str) -> bool {
        if at.is_error() || want.is_error() || !self.exact_type(want) || !self.assignable(at, want) {
            return true;
        }
        // (x as C) ist der Ort x mit dessen Typ
        let mut x = unparen(e);
        while let E::As { expr, .. } = &x.kind {
            x = unparen(expr);
        }
        let pt = if std::ptr::eq(x, unparen(e)) { at.clone() } else { self.probe(|c| c.expr(x, None)) };
        let var = self.local_id_of(x);
        let declared = var.and_then(|id| self.local_by_id(id)).map(|l| l.ty.clone());
        if !self.same_place(&pt, want) && !declared.is_some_and(|d| self.same_place(&d, want)) {
            let msg = format!("mut requires a location of type {}, but {} has type {}", self.show(want), expr_text(x), self.show(&pt));
            self.err_also(e.span, rule, vec!["R-8.19"], msg);
            return false;
        }
        if let Some(id) = var.filter(|_| Self::nullable(want) && !self.flow.dead) {
            self.flow.unnarrow(id, "R-6.11");
            // R-6.13: auch außerhalb eines Lambdas und in der Bedingung, in der `e` steht
            self.clears_outside(id);
            self.note_loss();
        }
        true
    }

    /// Vermerkt an jedem Lambda, das die Variable `id` erfasst, auch an einem eingesetzten, dass sein
    /// Rumpf ihre Verengung aufhebt (R-6.13).
    fn clears_outside(&mut self, id: LocalId) {
        for f in self.capturing_frames(id) {
            self.frames[f].clears.insert(id);
        }
        for b in self.inlined.iter_mut().filter(|b| id < b.first) {
            b.clears.insert(id);
        }
    }

    /// Schreibrecht (Kapitel 5, Abschnitt 3.2): Die Wurzel des Orts hält keinen lesenden Borrow.
    /// M54 (R-4.49): Ein Element eines Tupels ist ein Ort wie ein Feld; sein Schreibrecht folgt
    /// dem des Tupels. Nur unter einer const-Variable ist ein Pfad aus lauter Elementen ein Teil
    /// ihres Werts und nicht schreibbar. `whole`: Der Wert des Orts lässt sich ersetzen
    /// (`replaceable`); steht dort ein `shared`-Verweis, geht es um ihn und nicht um das Objekt dahinter.
    fn writable(&mut self, p: &Place, span: Span, rule: &'static str, whole: bool) -> bool {
        if p.root == THIS {
            if !self.this_mut {
                self.err(span, rule, "this is borrowed read-only in a method without mut");
                return false;
            }
            return true;
        }
        let Some(l) = self.local_by_id(p.root).cloned() else { return true };
        if !(whole && p.path.is_empty()) && self.shares_write(&l.ty, rule) {
            return true;
        }
        if self.captured_by_own_lambda(l.id) {
            self.err(span, "R-10.11", format!("{} is captured by the own lambda and is immutable", l.name));
            return false;
        }
        if l.kind == LocalKind::Const && !p.path.is_empty() {
            self.err(span, "R-8.18", format!("{} is part of the const variable {}", self.place_name(p), l.name));
            return false;
        }
        let ok = match l.kind {
            // R-8.24: Eine Bindung mit kopierbarem Typ ist beim Schreiben eine Kopie; ein Ergebnis
            // `ref mut` wäre der Ort dieser Kopie
            LocalKind::Bound(false) => rule != "R-5.23" && self.replaceable(&l.ty),
            LocalKind::Param(Mode::Read) | LocalKind::Ref(false) | LocalKind::Loop(false) => false,
            _ if l.role != ast::Role::Local => false,
            _ if Self::is_slice_view(&l) => false,
            LocalKind::Const => false,
            _ => true,
        };
        if !ok {
            self.err(span, rule, format!("{} is borrowed read-only", l.name));
        }
        ok
    }

    /// Schreibrecht eines Ausdrucks, der kein Ort nach `place_of` ist (R-8.19, R-5.9, R-5.10): Es
    /// folgt der Wurzel des Pfads. Ein Bereich einer Variablen oder ein `as` hat das Schreibrecht des
    /// Orts darunter. Ein Ergebnis `ref T` ist lesend geliehen wie eine `ref`-Variable, ein Ergebnis
    /// `ref mut T` schreibbar. Ein Zwischenwert ist kein Ort: Er taugt nicht als `mut`-Argument, und
    /// ein Pfad nur aus Elementen unter ihm ist kein Ziel. `mut`-Methoden und die Felder eines
    /// Objekts in einem Zwischenwert bleiben erlaubt.
    fn writable_value(&mut self, e: &ast::Expr, span: Span, rule: &'static str, via: WriteVia, whole: bool) -> bool {
        let pa = self.path_of(e);
        let root_ref = self.ref_bits_of(&pa);
        self.writable_path(e, &pa, root_ref, span, rule, via, whole)
    }

    /// `root_ref`: `ref_bits_of` der Wurzel (der Aufrufer einer Methode bestimmt es vor dem Aufruf);
    /// `whole`: siehe `writable`
    #[allow(clippy::too_many_arguments)]
    fn writable_path(&mut self, e: &ast::Expr, pa: &AccessPath, root_ref: Option<RefCall>, span: Span, rule: &'static str, via: WriteVia, whole: bool) -> bool {
        if let Some(pl) = pa.start_place() {
            return self.writable(&pl, span, rule, whole);
        }
        // elements: bis zur Wurzel nur Elemente, kein Feld
        let elements = pa.no_field();
        match pa.root {
            PathRoot::Call if root_ref.is_some() => {
                if root_ref.is_some_and(|r| r.mutable) {
                    return true;
                }
                // Alle Aufrufe einer Kette a.f().g() haben dieselbe Stelle: Die Probe des Empfängers
                // a.f() trägt dessen Borrow ein, es bleibt der des Aufrufs darüber
                let call = self.ref_calls.get(&pa.root_expr.span).copied();
                let t = self.probe(|c| c.expr(pa.root_expr, None));
                if let Some(call) = call {
                    self.ref_calls.insert(pa.root_expr.span, call);
                }
                if !(whole && pa.steps.is_empty()) && self.shares_write(&t, rule) {
                    return true;
                }
                self.err(span, rule, format!("{} is borrowed read-only", expr_text(pa.root_expr)));
                return false;
            }
            // b ? x : y und x ?? y sind eines der beiden
            PathRoot::Choice(a, b) if via == WriteVia::Borrow || !elements => {
                return self.writable_value(a, span, rule, WriteVia::Borrow, false) && self.writable_value(b, span, rule, WriteVia::Borrow, false);
            }
            PathRoot::Static | PathRoot::StaticName | PathRoot::Name => {
                self.err(span, "R-8.18", format!("{} is part of a static constant", expr_text(e)));
                return false;
            }
            _ => {}
        }
        if via == WriteVia::Borrow || !elements {
            return true;
        }
        // liegt ab dem letzten as ein geteiltes Objekt unter einem Schritt (von oben gesucht)? Unter einer
        // Auswahl mit einem eigenen Zweig nicht: Ist er gewählt, ginge die Änderung verloren (F-44)
        for s in pa.steps[pa.top_from(true, false)..].iter().rev() {
            if self.shares_expr(s.object) {
                return true;
            }
        }
        if via == WriteVia::Arg {
            self.err_also(span, rule, vec!["R-8.19"], "mut requires a location (variable, field, or element) or a call returning ref mut, not a temporary value");
        } else {
            self.err(span, "R-8.19", "An element of a temporary value is not an assignment target");
        }
        false
    }

    /// Die Orte, von denen der Wert von `e` kommen kann (Kapitel 5, Tabelle der Wurzeln): der Ort, an
    /// dem sein Pfad beginnt (unter einem `as` oder, mit `ranges`, einem Bereich `v[1..3]`), bei
    /// `b ? x : y` und `x ?? y` die Orte beider Seiten. Ein Zwischenwert und eine statische Konstante
    /// haben keinen. Ein Ergebnis `ref T` leiht seinen Empfänger schon bis zum Ende der Anweisung
    /// (R-5.24), ein Bereich seine Quelle (`lend_range`).
    fn sources(&self, e: &ast::Expr, ranges: bool) -> Vec<Place> {
        let pa = self.path_of(e);
        if !ranges && !pa.no_range() {
            return Vec::new();
        }
        match (pa.start_place(), pa.root) {
            (Some(pl), _) => vec![pl],
            (None, PathRoot::Choice(a, b)) => {
                let mut out = self.sources(a, ranges);
                for pl in self.sources(b, ranges) {
                    if !out.contains(&pl) {
                        out.push(pl);
                    }
                }
                out
            }
            _ => Vec::new(),
        }
    }

    /// R-5.23, V-13.6: Woher der Borrow `e` kommt. Von `this` geht er aus, wenn jeder Ort, von dem er
    /// kommen kann, dort beginnt: ein Pfad an `this`, eine Variable, die einen solchen Borrow hält, ein
    /// Ergebnis `ref T`, dessen Empfänger von dort kommt, und eine Auswahl, wenn beide Seiten es tun.
    /// `ranges`: auch durch einen Bereich (Quelle einer Schleife)
    fn borrow_source(&mut self, e: &ast::Expr, ranges: bool) -> Source {
        if is_null_lit(e) {
            // eine statische Methode hat kein this
            return if self.ctx.is_static { Source::Other } else { Source::This(Vec::new()) };
        }
        let pa = self.path_of(e);
        if !ranges && !pa.no_range() {
            return Source::Other;
        }
        if pa.steps.iter().any(|s| self.maybe_shared(s.object)) {
            return Source::Shared;
        }
        match pa.root {
            PathRoot::This | PathRoot::Field(_) => Source::This(vec![pa.prefix(pa.place_length())]),
            PathRoot::Local(id) => self.local_by_id(id).map_or(Source::Other, |l| l.source.clone()),
            PathRoot::Call => match (&pa.root_expr.kind, self.ref_bits_of(&pa)) {
                (E::Call { callee, .. }, Some(call)) => match &callee.kind {
                    E::Member { object, .. } if !matches!(object.kind, E::Base) => {
                        let source = if self.maybe_shared(object) { Source::Shared } else { self.borrow_source(object, false) };
                        // Alle Aufrufe einer Kette a.f().g() haben dieselbe Stelle; die Probe hat den
                        // Eintrag des inneren gesetzt
                        self.ref_calls.insert(pa.root_expr.span, call);
                        source
                    }
                    // m(…) und base.m(…): der Empfänger ist this
                    E::Member { .. } | E::Name(_) => Source::This(vec![Place::var(THIS)]),
                    _ => Source::Other,
                },
                _ => Source::Other,
            },
            PathRoot::Choice(a, b) => match (self.borrow_source(a, ranges), self.borrow_source(b, ranges)) {
                (Source::This(mut x), Source::This(y)) => {
                    x.extend(y);
                    Source::This(x)
                }
                (Source::Shared, _) | (_, Source::Shared) => Source::Shared,
                _ => Source::Other,
            },
            _ => Source::Other,
        }
    }

    /// Kann der Ausdruck ein geteiltes Objekt liefern (`shares`)?
    fn maybe_shared(&mut self, e: &ast::Expr) -> bool {
        let t = self.probe(|c| c.expr(e, None));
        self.shares(&t) > 0
    }

    /// R-5.23: Hält in einer Methode mit einem Ergebnis `ref T` fest, woher der Borrow der Variable
    /// `id` kommt: von `from` oder (`inside`) von einem Teil davon, einem Element, einem Bereich oder
    /// den Daten einer Variante. `vt`: Typ des gebundenen Werts
    fn note_source(&mut self, id: LocalId, from: &ast::Expr, vt: &Ty, inside: bool) {
        if !matches!(self.frame().ret, Some(Ret::Ref(..))) {
            return;
        }
        let source = if vt.is_error() {
            // schon gemeldet
            Source::This(Vec::new())
        } else if self.local_by_id(id).is_some_and(|l| self.shares(vt) > 0 && !Self::is_shared(&l.ty)) || inside && self.maybe_shared(from) {
            Source::Shared
        } else if self.local_by_id(id).is_some_and(|l| l.kind == LocalKind::Ref(true)) && self.case_root(from) {
            // R-8.24: ref mut auf eine case-Bindung ist ein Borrow auf eine Kopie der Daten
            Source::Other
        } else {
            self.borrow_source(from, inside)
        };
        self.set_source(id, source);
    }

    fn set_source(&mut self, id: LocalId, source: Source) {
        if let Some(l) = self.scopes.iter_mut().flat_map(|s| s.iter_mut()).find(|l| l.id == id) {
            l.source = source;
        }
    }

    /// Beginnt der Pfad `e` an einer case-Bindung?
    fn case_root(&self, e: &ast::Expr) -> bool {
        let PathRoot::Local(id) = self.path_of(e).root else { return false };
        self.local_by_id(id).is_some_and(|l| matches!(l.kind, LocalKind::Bound(_)))
    }

    /// R-8.24: Setzt der Zweig `body` die Bindung `name` mit einem kopierbaren Typ, hält sie einen eigenen
    /// Wert des Zweigs und keinen Borrow auf die Daten
    fn copied_binding(&self, t: &Ty, name: &str, body: &[ast::Stmt]) -> bool {
        self.replaceable(t) && cres_syntax::desugar::value_written(body, name)
    }

    /// Lesende Leihe auf allen Orten, von denen der Wert von `e` kommen kann. Gelesen sind sie schon:
    /// Einen Widerspruch zu bestehenden Leihen meldet die Prüfung des Ausdrucks.
    fn lend_sources(&mut self, e: &ast::Expr, until: Until, rule: &'static str) {
        for pl in self.sources(e, false) {
            self.push_loan(pl, false, until, rule);
        }
    }

    /// Schreibender Zugriff auf die Orte, von denen der Wert von `e` kommen kann: Die lesende Leihe
    /// eines Bereichs (seit `mark`) weicht einem verändernden Zugriff und, für ein `mut`-Argument
    /// oder eine Schleife, einer verändernden Leihe (R-8.19).
    fn lend_below(&mut self, e: &ast::Expr, mark: usize, span: Span, lend: Option<(Until, &'static str)>) {
        let places = self.sources(e, true);
        for pl in &places {
            let own = self.loans.iter().skip(mark).position(|l| !l.mutable && matches!(l.until, Until::Stmt(_)) && l.place == *pl);
            if let Some(i) = own {
                self.loans.remove(mark + i);
            }
        }
        for pl in &places {
            self.access(pl, true, span);
        }
        if let Some((until, rule)) = lend {
            for pl in places {
                self.push_loan(pl, true, until, rule);
            }
        }
    }

    /// R-8.4: Beginnt ein Ziel an `b ? x : y` oder `x ?? y`, sind beide lesend geliehen, solange die
    /// rechte Seite ausgewertet wird, und vor `[` ebenso, solange der Index oder die Grenzen laufen: Die
    /// Auswahl steht dann schon fest, nur der Rest des Orts wird erst danach bestimmt. `arm`: `e` ist
    /// eine der beiden Seiten.
    fn lend_choice(&mut self, e: &ast::Expr, arm: bool) {
        let pa = self.path_of(e);
        if !pa.no_range() {
            return;
        }
        if let Some(pl) = pa.start_place() {
            if arm {
                let sd = self.stmt_depth;
                self.push_loan(pl, false, Until::Stmt(sd), "R-8.4");
            }
        } else if let PathRoot::Choice(a, b) = pa.root {
            self.lend_choice(a, true);
            self.lend_choice(b, true);
        }
    }

    /// R-8.4: `f` prüft, was hinter `object` (Typ `ot`) gerechnet wird (`what`: der Index oder die
    /// Grenzen). Es läuft, bevor der Ort bestimmt wird: Geliehen ist dabei nur eine Auswahl, an der
    /// `object` beginnt; danach muss die Variable am Anfang noch verfügbar und verengt sein. Ein
    /// `string` ist ein Wert und schon gelesen.
    /// `cont`: Der Index oder Bereich steht hinter einem `?.`. Bei `null` läuft `f` nicht (R-6.16), und
    /// der Wert davor steht fest wie eine Auswahl: Er ist lesend geliehen, solange `f` läuft.
    fn before_place<T>(&mut self, object: &ast::Expr, ot: &Ty, cont: bool, what: &str, f: impl FnOnce(&mut Self) -> T) -> T {
        if cont {
            let base = self.flow.clone();
            let from = self.loans.len();
            if let Some(x) = safe_operand(object).filter(|_| !ot.is_string()) {
                self.lend_choice(x, true);
            }
            let lent = from..self.loans.len();
            let t = f(self);
            self.loans.drain(lent);
            self.flow = base.join(&self.flow, "R-6.16", "R-5.15");
            return t;
        }
        if ot.is_string() {
            return f(self);
        }
        let root = self.place_of(object).map(|p| p.root).filter(|r| *r != THIS && !self.flow.moved.contains_key(r));
        let narrowed = self.narrowed_root(object);
        let from = self.loans.len();
        self.lend_choice(object, false);
        let lent = from..self.loans.len();
        let t = f(self);
        self.loans.drain(lent);
        // R-6.13: a[f(() => { a = null; })] liest a nach dem Index
        self.lost_narrowing(narrowed, object.span, what);
        // a[g(a)] verschiebt a vorher
        if let Some(r) = root {
            if let Some(reason) = self.flow.moved.remove(&r) {
                let name = self.place_name(&Place::var(r));
                self.err_also(object.span, "R-5.3", vec![reason, "R-5.7"], format!("{name} is moved by {what} and is no longer available"));
            }
        }
        t
    }

    /// Eine lokale Variable bekommt einen Wert, durch eine Zuweisung, `replace` oder `take` (dann
    /// `null`): zugewiesen, verfügbar, verengt nach R-6.11.
    fn assigned(&mut self, id: LocalId, value: &Ty) {
        if self.flow.dead {
            return;
        }
        self.flow.unassigned.remove(&id);
        self.flow.moved.remove(&id);
        // Nimmt die Variable kein null auf, ist der Fehler gemeldet (R-6.1), und mehr folgt daraus nicht.
        let takes_null = self.local_by_id(id).map_or(true, |l| Self::nullable(&l.ty));
        if takes_null && Self::nullable(value) {
            self.flow.unnarrow(id, "R-6.11");
            self.note_loss();
            // R-6.13: Die Zuweisung in einem Lambda hebt die Verengung auch außerhalb auf.
            self.clears_outside(id);
        } else {
            self.flow.nonnull.insert(id);
            self.flow.lost.remove(&id);
        }
    }

    /// Verwendung von `e` als Wert für einen Besitzer (Kapitel 5, Abschnitt 7): Eine
    /// own-Variable wird verschoben; aus Feldern, Elementen und Borrows kann nicht
    /// verschoben werden (V-3, R-5.3). `reason` begründet den Move in späteren Meldungen.
    fn consume(&mut self, e: &ast::Expr, vt: &Ty, dest: &Ty, reason: &'static str, also: &[&'static str]) {
        if vt.is_error() || dest.is_error() {
            return;
        }
        match &e.kind {
            E::Paren(x) => return self.consume(x, vt, dest, reason, also),
            E::Conditional { then: a, otherwise: b, .. } | E::Coalesce { left: a, right: b } => {
                self.consume_arm(a, vt, dest, reason, also);
                return self.consume_arm(b, vt, dest, reason, also);
            }
            _ => {}
        }
        // R-8.27: In unerreichbarem Code gelten die Regeln für Besitz nicht, die für Typen schon
        if self.flow.dead {
            return;
        }
        if self.quiet == 0 {
            let key = self.key(e);
            self.p.rt.record_consume(key);
        }
        match &e.kind {
            E::Name(n) if self.find_local(&n.name).is_some() => {
                let l = self.find_local(&n.name).cloned().unwrap();
                if self.shared_to_own(&l.ty, dest) {
                    if n.name.starts_with('$') {
                        // Hilfsvariable einer Kette: nicht beim Namen nennen
                        self.shared_value(e.span, also);
                        return;
                    }
                    let mut a = vec!["V-9"];
                    a.extend_from_slice(also);
                    self.err_also(e.span, "R-5.3", a, format!("{} is shared and cannot become own (use copy({}))", n.name, n.name));
                    return;
                }
                if !self.movable(&l.ty) {
                    return;
                }
                if l.kind.is_borrow() {
                    // M46: eine sammelnde Stufe kopiert einen Borrow, der keine Stelle der Quelle
                    // ist: $seqb_Zeile_Spalte_Regel_Nummer_Stufe (R-13.118, R-13.119)
                    if n.name.starts_with("$seqb_") {
                        let fs: Vec<&str> = n.name.split('_').collect();
                        let span = Span { line: fs[1].parse().unwrap_or(0), col: fs[2].parse().unwrap_or(0) };
                        let rule = if fs[3] == "119" { "R-13.119" } else { "R-13.118" };
                        let msg = format!("{} stores the element of the chain as a copy, but it is borrowed and cannot be copied", fs[5]);
                        self.err_also(span, rule, vec!["R-5.3"], msg);
                        return;
                    }
                    let mut a = also.to_vec();
                    if matches!(l.ty.core(), Ty::Func(..)) {
                        a.push("R-10.16");
                    }
                    self.err_also(e.span, "R-5.3", a, format!("{} is borrowed and cannot be moved or stored", if n.name.starts_with("$seq") { "The element of the chain" } else { n.name.as_str() }));
                    return;
                }
                if self.captured_move(l.id, e.span, Vec::new()) {
                    return;
                }
                self.access(&Place::var(l.id), true, e.span);
                self.flow.moved.insert(l.id, reason);
                self.note_loss();
                // Eine Probe zählt nicht: Die Prüfung danach hielte ihren Move für einen früheren.
                if self.quiet == 0 {
                    let key = self.key(e);
                    self.p.rt.record_move(key);
                    if let Some(c) = self.call_moved.last_mut() {
                        c.push(l.id);
                    }
                }
            }
            // V-9: Aus shared wird nie own, auch nicht bei einem Aufrufergebnis, Feld oder Element.
            // Die Variable gälte sonst als eigenes Objekt und sperrte zur Laufzeit nicht.
            _ if self.shared_to_own(vt, dest) => self.shared_value(e.span, also),
            // R-4.23: Der Downcast eines eigenen Objekts ist eine Leihe; Besitz übergibt er nicht.
            // Sonst hätte das Objekt zwei Besitzer. Das gilt auch für eine Auswahl, die nur in einem
            // Zweig ein eigenes hat (F-43)
            E::As { .. } => {
                if self.has_own_arm(e) {
                    let mut a = vec!["R-5.3"];
                    a.extend_from_slice(also);
                    self.err_also(e.span, "R-4.23", a, "as borrows the object and cannot pass ownership, and one side of the choice is owned (store the choice in a shared variable first)");
                } else if self.movable(vt) && !Self::is_shared(vt) {
                    let mut a = vec!["R-5.3"];
                    a.extend_from_slice(also);
                    self.err_also(e.span, "R-4.23", a, "as borrows the object and cannot pass ownership (bind it with ref, or use copy)");
                }
            }
            E::Call { .. } if self.ref_calls.contains_key(&e.span) && self.movable(vt) => {
                self.err_also(e.span, "R-5.24", also.to_vec(), "The call returns a borrow. Bind it with ref; it cannot be moved");
            }
            // R-7.3, R-8.18: Eine statische Konstante gehört ihrer Klasse und bleibt für alle gleich;
            // herausbewegen lässt sich aus ihr so wenig wie aus einem Feld (auch ohne Klasse geschrieben)
            E::Static(_) | E::Name(_) | E::Member { .. } | E::Index { .. } if self.movable(vt) && self.static_place(e) => {
                let mut a = vec!["R-8.18"];
                a.extend_from_slice(also);
                self.err_also(e.span, "R-5.3", a, format!("Cannot move out of a static constant (use copy({}))", expr_text(e)));
            }
            E::Name(_) | E::Member { .. } | E::Index { .. } | E::This => {
                if !self.movable(vt) {
                    return;
                }
                // R-6.17: ?. auf einem Feld, das besitzt, ergibt eine Leihe ref F?. Verschieben lässt sie
                // sich nicht; das Ziel hielte sonst einen Verweis, den niemand zählt.
                let part = match e.kind {
                    E::Member { safe: true, .. } => "field",
                    E::Index { cont: true, .. } => "element",
                    _ => "",
                };
                if !part.is_empty() {
                    let mut a = vec!["R-5.3"];
                    a.extend_from_slice(also);
                    self.err_also(e.span, "R-6.17", a, format!("?. on an own {part} yields a borrow. Bind it with ref; it cannot be moved"));
                    return;
                }
                let mut a = vec!["V-3"];
                if Self::nullable(vt) && !matches!(e.kind, E::This) {
                    a.push("R-6.15");
                }
                a.extend_from_slice(also);
                let msg = match e.kind {
                    E::This => "this cannot be moved".to_string(),
                    E::Index { .. } => "Cannot move out of an element (use pop() or remove())".to_string(),
                    _ => "Cannot move out of a field (use replace, take, or copy)".to_string(),
                };
                self.err_also(e.span, "R-5.3", a, msg);
            }
            _ => {}
        }
    }

    /// Ein Zweig `e` einer Auswahl vom Typ `vt`. Sie ist geteilt, sobald ein Zweig es ist (R-8.9), und
    /// passt dann an ein `weak`-Ziel. Ein eigenes Objekt im anderen Zweig passt dort trotzdem nicht: Es
    /// ginge hinein, ohne dass ein Verweis es zählt (R-4.41, F-45).
    fn consume_arm(&mut self, e: &ast::Expr, vt: &Ty, dest: &Ty, reason: &'static str, also: &[&'static str]) {
        let t = self.branch_type(e, vt);
        if Self::own_at_weak(&Self::strip_null(&t), dest) && self.assignable(vt, dest) {
            let msg = format!("{} is incompatible with {}", self.show(&t), self.show(dest));
            self.err_also(e.span, "R-4.41", vec!["V-6", "V-13"], msg);
            return;
        }
        self.consume(e, &t, dest, reason, also);
    }

    /// Verschieben einer Variable, die ein umgebendes Lambda nur erfasst (R-10.7, R-10.11): ein Fehler,
    /// denn das Lambda kann mehrmals laufen; `true`, wenn er gemeldet ist.
    fn captured_move(&mut self, id: LocalId, span: Span, also: Vec<&'static str>) -> bool {
        // Das Lambda einer Stufe erfasst auch dann nur, wenn sein Rumpf in der Schleife steht
        // (R-13.110); die Hilfsvariablen der Kette gehören ihr selbst.
        let inlined = self.inlined.last().is_some_and(|b| id < b.first) && self.local_by_id(id).is_some_and(|l| !l.name.starts_with('$'));
        if self.capturing_frames(id).is_empty() && !inlined {
            return false;
        }
        let name = self.place_name(&Place::var(id));
        let (rule, msg) = if self.captured_by_own_lambda(id) {
            ("R-10.11", format!("{name} is captured by the own lambda and cannot be moved"))
        } else {
            ("R-10.7", format!("A regular lambda borrows {name} and cannot move it"))
        };
        self.err_also(span, rule, also, msg);
        true
    }

    /// Ein geteilter Wert für ein Ziel, das besitzt (V-9)?
    fn shared_to_own(&self, from: &Ty, dest: &Ty) -> bool {
        let dest_plain = !matches!(dest, Ty::Formed(..)) && !matches!(dest, Ty::Nullable(x) if matches!(**x, Ty::Formed(..)));
        Self::is_shared(from) && dest_plain && self.movable(dest)
    }

    /// Und umgekehrt: Aus einem geliehenen Wert wird nie ein geteilter. Eine Schleifenvariable, ein Teil
    /// einer Zerlegung und der Parameter eines Lambdas in einer Kette binden an ein Element, das weiter
    /// seinem Behälter gehört (R-8.23, R-13.110); mit dem Typ `shared T` hätte es zwei Besitzer.
    fn borrowed_to_shared(&mut self, el: &Ty, t: &Ty, span: Span) {
        if Self::is_shared(t) && !Self::is_shared(el) && self.movable(el) {
            let msg = format!("The element is borrowed and cannot become {} (declare it as {})", self.show(t), self.show(el));
            self.err_also(span, "R-5.3", vec!["V-9"], msg);
        }
    }

    fn shared_value(&mut self, span: Span, also: &[&'static str]) {
        let mut a = vec!["V-9"];
        a.extend_from_slice(also);
        self.err_also(span, "R-5.3", a, "The value is shared and cannot become own (use copy, or declare the target shared)");
    }

    /// Typ eines Zweigs von `c ? a : b` und `a ?? b`, wenn seine Besitzform von der des Ganzen
    /// (`vt`) abweicht: Der eine Zweig kann geteilt sein, der andere ein eigenes Objekt.
    fn branch_type(&self, e: &ast::Expr, vt: &Ty) -> Ty {
        if self.quiet > 0 {
            return vt.clone();
        }
        match self.p.rt.expression(self.key(e)).ty() {
            Some(t) if Self::is_shared(t) != Self::is_shared(vt) => t.clone(),
            _ => vt.clone(),
        }
    }

    /// Gerade ist eine Variable verschoben oder ihre Verengung aufgehoben worden. Eine Exception kann an
    /// jeder Stelle entstehen; der Stand gilt deshalb für `catch` und `finally` jedes umgebenden `try`,
    /// auch wenn dieselbe Anweisung ihn gleich wieder ändert wie in `f = make(f);` (R-6.12, R-9.17).
    /// Was ein `try`-Block zuweist oder verengt, zählt dort nicht; mehr als die Verluste braucht es nicht.
    fn note_loss(&mut self) {
        let Some(frame) = self.frames.last_mut() else { return };
        for acc in &mut frame.tries {
            *acc = acc.join(&self.flow, "R-6.12", "R-9.17");
        }
    }

    /// Prüft eine Schleife bis zum Fixpunkt (R-6.9, R-5.16). `once` prüft einen Durchlauf
    /// ab dem Kopf und liefert den Stand am Rücksprung und den beim Verlassen über die
    /// Bedingung. Der Kopf wird mit jedem Rücksprung vereinigt: Fakten fallen nur weg, und
    /// eine Begründung wechselt höchstens zweimal. Die Suche endet deshalb ohne feste Grenze.
    fn looped(&mut self, once: impl Fn(&mut Self) -> (Flow, Flow)) {
        let mut head = self.flow.clone();
        // Variablen ab dieser Nummer entstehen erst im Rumpf
        let limit = self.next_id;
        loop {
            // Ändert der Durchlauf am Kopf nichts mehr, ist er der endgültige. Mit einer Probe vor dem
            // endgültigen verdoppelte jede innere Schleife die Arbeit.
            let spec = self.begin_spec();
            self.flow = head.clone();
            let (back, exit, clears) = self.loop_pass(&once);
            let mut start = head.clone();
            for id in clears {
                start.unnarrow(id, "R-6.13");
            }
            let next = start.join(&back, "R-6.9", "R-5.16");
            if next.same(&head) || next.same_below(&head, limit) {
                self.keep_spec();
                self.flow = exit;
                return;
            }
            self.undo_spec(spec);
            head = next;
        }
    }

    fn loop_pass(&mut self, once: &impl Fn(&mut Self) -> (Flow, Flow)) -> (Flow, Flow, BTreeSet<LocalId>) {
        self.frame().jumps.push(Jump { is_loop: true, breaks: Vec::new(), continues: Vec::new(), clears: BTreeSet::new() });
        let (mut back, mut exit) = once(self);
        let j = self.frame().jumps.pop().unwrap();
        for c in &j.continues {
            back = back.join(c, "R-6.9", "R-5.16");
        }
        for b in &j.breaks {
            exit = exit.join(b, "R-6.9", "R-5.16");
        }
        (back, exit, j.clears)
    }

    /// Stände an `continue` mit dem aktuellen vereinigen (vor dem Update einer for-Schleife).
    fn join_continues(&mut self) {
        let cs = match self.frame().jumps.last_mut() {
            Some(j) => std::mem::take(&mut j.continues),
            None => Vec::new(),
        };
        for c in cs {
            self.flow = self.flow.join(&c, "R-6.9", "R-5.16");
        }
    }

    // ------------------------------------------------------------ Typbeziehungen

    pub fn assignable(&self, from: &Ty, to: &Ty) -> bool {
        if from.is_error() || to.is_error() {
            return true;
        }
        if let Ty::Nullable(x) = to {
            if matches!(**x, Ty::Formed(Form::Weak, _)) {
                return match from {
                    Ty::Null => true,
                    Ty::Nullable(f) => self.assignable(f, x),
                    f => self.assignable(f, x),
                };
            }
        }
        if let Ty::Formed(Form::Weak, inner) = to {
            // V-6, V-13: weak entsteht nur aus shared (oder weak); ein own-Wert wäre sofort freigegeben.
            return match from {
                Ty::Formed(Form::Weak | Form::Shared, f) => self.assignable(f, inner),
                _ => false,
            };
        }
        if let Ty::Formed(Form::Weak, _) = from {
            return false;
        }
        let (f, t) = (from.unformed(), to.unformed());
        if f == t {
            return true;
        }
        match (f, t) {
            (Ty::Null, Ty::Nullable(_)) => true,
            (Ty::Null, _) => false,
            (Ty::Nullable(a), Ty::Nullable(b)) => self.assignable(a, b),
            (a, Ty::Nullable(b)) => self.assignable(a, b),
            (Ty::Prim(a), Ty::Prim(b)) => auto_converts(*a, *b),
            (Ty::Vector(a) | Ty::Array(a, _) | Ty::Slice(a), Ty::Slice(b)) => self.same_element(a, b),
            (Ty::Array(a, n), Ty::Array(b, m)) => self.same_element(a, b) && (n.is_none() || m.is_none() || n == m),
            // R-4.34: gleich viele Elemente mit jeweils gleichen Typen; ein Tupelwert wird nicht
            // umgewandelt (das Literal nimmt die Typen des Kontexts an, siehe E::Tuple)
            (Ty::Tuple(a), Ty::Tuple(b)) => a.len() == b.len() && a.iter().zip(b).all(|(x, y)| self.same_element(x, y)),
            (Ty::Named(..), Ty::Named(..)) => self.p.upcasts(f, t),
            (Ty::Param(_) | Ty::Prim(_), Ty::Named(..)) => self.p.satisfies(f, t),
            (Ty::Func(a, r), Ty::Func(b, s)) => a == b && r == s,
            _ => false,
        }
    }

    /// Nimmt das Ziel `to` den Wert `from` nicht, weil es `weak` ist und `from` ein eigenes Objekt (V-6, V-13)?
    fn own_at_weak(from: &Ty, to: &Ty) -> bool {
        let nullable = matches!(to, Ty::Nullable(x) if matches!(**x, Ty::Formed(Form::Weak, _)));
        let from = match from {
            Ty::Nullable(x) if nullable => x,
            t => t,
        };
        (nullable || matches!(to, Ty::Formed(Form::Weak, _))) && !matches!(from, Ty::Null | Ty::Nullable(_) | Ty::Formed(..))
    }

    fn mismatch_rule(&self, from: &Ty, to: &Ty) -> &'static str {
        if Self::own_at_weak(from, to) {
            return "R-4.41";
        }
        match (from.unformed(), to.unformed()) {
            (Ty::Null, _) => "R-6.1",
            (Ty::Nullable(a), b) if !matches!(b, Ty::Nullable(_)) && self.assignable(a, b) => "R-6.1",
            (Ty::Void, _) => "R-4.45",
            (Ty::Prim(P::Bool), _) | (_, Ty::Prim(P::Bool)) => "R-4.3",
            (Ty::Prim(a), Ty::Prim(b)) if is_numeric(*a) && is_numeric(*b) => "R-4.6",
            (Ty::Vector(_) | Ty::Array(..), Ty::Vector(_) | Ty::Array(..) | Ty::Slice(_)) => "R-4.31",
            (Ty::Named(a, _), Ty::Named(b, _)) if a == b => "R-4.43",
            (Ty::Func(..), _) | (_, Ty::Func(..)) => "R-10.14",
            (Ty::Tuple(_), _) | (_, Ty::Tuple(_)) => "R-4.34",
            _ => "R-4.22",
        }
    }

    /// Vermerkt für die Laufzeit den Zieltyp eines Ausdrucks.
    fn store_of(&mut self, e: &ast::Expr, to: Ty) {
        if self.quiet == 0 {
            let key = self.key(e);
            self.p.rt.record_store(key, to);
        }
    }

    /// Meldet einen Fehler, wenn `from` nicht in `to` umgewandelt werden kann.
    fn require(&mut self, from: &Ty, to: &Ty, span: Span, e: Option<&ast::Expr>) -> bool {
        if let (Some(e), 0) = (e, self.quiet) {
            let key = self.key(e);
            self.p.note_type(self.ctx.file, e.span, to);
            self.p.rt.record_store(key, to.clone());
        }
        if self.assignable(from, to) {
            return true;
        }
        let rule = self.mismatch_rule(from, to);
        let also = match e {
            Some(e) if rule == "R-6.1" => self.null_reason(e),
            _ if rule == "R-4.41" => vec!["V-6", "V-13"],
            _ => Vec::new(),
        };
        let msg = format!("{} is incompatible with {}", self.show(from), self.show(to));
        self.err_also(span, rule, also, msg);
        false
    }

    // ------------------------------------------------------------ Anweisungen

    /// Prüft einen Block; liefert, ob er normal enden kann.
    fn block(&mut self, b: &ast::Block) -> bool {
        // Ein Ende in Zeile 0 stammt aus der Umschreibung einer Kette (`region`): 1 der Rumpf eines
        // eingesetzten Lambdas, 2 darin der Rumpf einer Schleife von flatMap, der nicht mehr dazugehört
        let kind = if b.end.line == 0 { b.end.col } else { 0 };
        let in_finally = self.frame().in_finally;
        let outside = if kind == 2 { self.inlined.pop() } else { None };
        if let Some(around) = &outside {
            self.frame().in_finally = around.in_finally;
        }
        if kind == 1 {
            self.inlined.push(InlineBody { first: self.next_id, in_finally, clears: BTreeSet::new() });
            self.frame().in_finally = 0;
        }
        self.push_scope();
        let c = self.stmts(&b.stmts);
        if !self.chain_exits.is_empty() {
            self.join_chain_exits();
        }
        self.pop_scope();
        if let Some(done) = if kind == 1 { self.inlined.pop() } else { None } {
            // R-6.13: Was der Rumpf aufhebt, ist hinter dem Lambda nicht mehr verengt und auch an seinem
            // Anfang nicht: Die Schleife um ihn beginnt jeden Durchlauf ohne diese Verengungen, selbst wenn
            // er nie normal endet
            if let Some(j) = self.frame().jumps.iter_mut().rfind(|j| j.is_loop) {
                j.clears.extend(&done.clears);
            }
            if !self.flow.dead && !done.clears.is_empty() {
                for id in done.clears {
                    self.flow.unnarrow(id, "R-6.13");
                }
                self.note_loss();
            }
        }
        self.inlined.extend(outside);
        self.frame().in_finally = in_finally;
        c
    }

    /// Hinter den Schleifen einer Kette, die Quelle von `for` ist, geht es auch mit den Ständen an `break`
    /// weiter (R-13.113). Ihr Merker steht im Block um diese Schleifen, dessen Ende hier erreicht ist.
    fn join_chain_exits(&mut self) {
        let mut i = 0;
        while i < self.chain_exits.len() {
            let flag = self.chain_exits[i].0;
            if self.scopes.last().unwrap().iter().any(|l| l.id == flag) {
                let (_, state) = self.chain_exits.remove(i);
                self.flow = self.flow.join(&state, "R-6.9", "R-5.16");
            } else {
                i += 1;
            }
        }
    }

    /// Anweisungsfolge; meldet unerreichbaren Code (R-8.27).
    fn stmts(&mut self, list: &[ast::Stmt]) -> bool {
        let mut completes = true;
        let mut warned = false;
        for s in list {
            if !completes && !warned {
                self.warn(s.span, "R-8.27", "Unreachable code");
                warned = true;
            }
            if !self.stmt(s) {
                completes = false;
            }
        }
        completes
    }

    fn sub_stmt(&mut self, s: &ast::Stmt) -> bool {
        self.push_scope();
        let c = self.stmt(s);
        self.pop_scope();
        c
    }

    /// Prüft eine Bedingung und liefert ihre Fakten `W(c)`, `F(c)` (R-6.6).
    fn cond(&mut self, e: &ast::Expr) -> Facts {
        let t = self.expr(e, Some(&Ty::Prim(P::Bool)));
        if !t.is_error() && !t.is_bool() {
            let msg = format!("Condition has type {}, expected bool", self.show(&t));
            self.err(e.span, "R-4.3", msg);
        }
        self.facts(e)
    }

    fn stmt(&mut self, s: &ast::Stmt) -> bool {
        self.stmt_depth += 1;
        let completes = self.stmt_kind(s);
        let depth = self.stmt_depth;
        self.loans.retain(|l| !matches!(l.until, Until::Stmt(d) if d >= depth));
        self.stmt_depth -= 1;
        if !completes {
            self.flow = Flow::dead();
        }
        completes
    }

    fn stmt_kind(&mut self, s: &ast::Stmt) -> bool {
        match &s.kind {
            S::Block(b) => self.block(b),
            S::LocalVar(d) => {
                self.local_var(d, s.span);
                self.set_role(&d.name, s.role);
                true
            }
            S::Ref { ty, mutable, name, init } => {
                self.ref_decl(ty, *mutable, name, init);
                self.set_role(name, s.role);
                true
            }
            S::Tuple(d) => {
                self.tuple_decl(d);
                true
            }
            S::Expr(es) => self.expr_stmt(es, s.span),
            S::Discard(e) => {
                // die Umschreibung eines Interpolationsliterals ist kein Aufruf
                let is_call = matches!(e.kind, E::Call { fmt: None, .. });
                self.last_call = None;
                let t = self.expr(e, None);
                if !is_call {
                    self.err(e.span, "R-8.14", "discard requires a call");
                } else if t == Ty::Void {
                    self.err(e.span, "R-8.14", "The call returns no value to discard");
                } else if self.last_call.is_some_and(|c| c.nodiscard) {
                    self.err(e.span, "R-8.15", "The result of a nodiscard method cannot be discarded");
                }
                true
            }
            S::If { cond, then, otherwise } => {
                let (w, f) = self.cond(cond);
                let base = self.flow.clone();
                self.flow.narrow(&w);
                let a = self.sub_stmt(then);
                let after_then = std::mem::replace(&mut self.flow, base);
                self.flow.narrow(&f);
                let b = match otherwise {
                    Some(o) => self.sub_stmt(o),
                    None => true,
                };
                self.flow = after_then.join(&self.flow, "R-6.8", "R-5.15");
                a || b
            }
            S::While { cond, body } => {
                let infinite = is_true(cond);
                self.looped(|c| {
                    let (w, f) = c.cond(cond);
                    let mut exit = if infinite { Flow::dead() } else { c.flow.clone() };
                    exit.narrow(&f);
                    c.flow.narrow(&w);
                    c.loop_body(body);
                    (c.flow.clone(), exit)
                });
                !infinite || contains_break(body)
            }
            S::DoWhile { body, cond } => {
                let infinite = is_true(cond);
                self.looped(|c| {
                    c.loop_body(body);
                    c.join_continues();
                    let (w, f) = c.cond(cond);
                    let mut exit = if infinite { Flow::dead() } else { c.flow.clone() };
                    exit.narrow(&f);
                    let mut back = c.flow.clone();
                    back.narrow(&w);
                    // do … while (false) läuft genau einmal (M43: gemeinsamer Rumpf nach concat)
                    if matches!(cond.kind, E::Literal(ast::Literal::Bool(false))) {
                        back = Flow::dead();
                    }
                    (back, exit)
                });
                !infinite || contains_break(body)
            }
            S::For { init, cond, update, body } => {
                // M41: Bereichsschleife einer Kette: ist Seq hier cres.core.Seq?
                if let Some(ast::ForInit::Var(d)) = init {
                    if self.p.chain_signals.is_some() && d.name.name.starts_with("$seq") && !self.seq_is_core(d.name.span) {
                        self.chain_signal('r', d.name.span);
                    }
                }
                self.push_scope();
                match init {
                    Some(ast::ForInit::Var(d)) => self.local_var(d, s.span),
                    Some(ast::ForInit::Tuple(d)) => self.tuple_decl(d),
                    Some(ast::ForInit::Exprs(list)) => {
                        for e in list {
                            self.expr_stmt(e, s.span);
                        }
                    }
                    None => {}
                }
                self.looped(|c| {
                    let (w, f) = match cond {
                        Some(x) => c.cond(x),
                        None => (BTreeSet::new(), BTreeSet::new()),
                    };
                    let mut exit = if cond.is_some() { c.flow.clone() } else { Flow::dead() };
                    exit.narrow(&f);
                    c.flow.narrow(&w);
                    c.loop_body(body);
                    c.join_continues();
                    for u in update {
                        c.expr_stmt(u, s.span);
                    }
                    (c.flow.clone(), exit)
                });
                self.pop_scope();
                cond.is_some() || contains_break(body)
            }
            S::ForEach { ty, name, iter, body, mutable, borrow_mut } => {
                let mark = self.loans.len();
                if *mutable || *borrow_mut {
                    self.links.push(Link { recv: callee_id(iter), callee: 0, name: String::new(), span: iter.span, args: 0, mutable: true });
                }
                let it = self.expr(iter, None);
                if *mutable || *borrow_mut {
                    self.links.pop();
                }
                // M54 (R-8.23): eine Zerlegung mit mut-Teilen nur über einem Array, einem Vektor
                // oder einem Bereich
                if *mutable && name.name.starts_with("$seqm_") && !it.is_error() && !matches!(Self::strip_null(&it).unformed(), Ty::Array(..) | Ty::Vector(_) | Ty::Slice(_)) {
                    let fs: Vec<&str> = name.name.split('_').collect();
                    let span = Span { line: fs[1].parse().unwrap_or(0), col: fs[2].parse().unwrap_or(0) };
                    let msg = format!("mut in a decomposition is only allowed over an array, a vector or a slice, not over {}", self.show(&it));
                    self.err(span, "R-8.23", msg);
                    self.push_scope();
                    self.declare(name, Ty::Error, LocalKind::Loop(true));
                    self.looped(|c| {
                        let exit = c.flow.clone();
                        c.loop_body(body);
                        (c.flow.clone(), exit)
                    });
                    self.pop_scope();
                    return true;
                }
                // M41: Schleife über die Quelle einer Kette x.seq(): hat x eine eigene Methode seq()?
                if self.p.chain_signals.is_some() && name.name.starts_with("$seq") && self.has_own_seq(&it) {
                    self.chain_signal('s', name.span);
                }
                if Self::nullable(&it) && !it.is_error() {
                    let also = self.null_reason(iter);
                    let msg = format!("{} is nullable and has not been checked", self.show(&it));
                    self.err_also(iter.span, "R-6.2", also, msg);
                }
                let it = Self::strip_null(&it);
                // M55: for (mut T x : c) ohne mut vor der Quelle schrieb über einen lesenden Borrow
                // (R-8.23: nur for (T x : c) und for (mut T x : mut c))
                if *mutable && !*borrow_mut && !it.is_error() && !name.name.starts_with('$') {
                    self.err_also(iter.span, "R-8.23", vec!["R-5.17"], "for (mut T x : c) requires mut before the source: for (mut T x : mut c)");
                }
                let el = self.element_type(&it, *mutable, iter.span);
                self.push_scope();
                // R-5.17: Die Schleife leiht den Behälter bis zu ihrem Ende.
                let rule = if matches!(it.unformed(), Ty::Named(..)) { "R-13.10" } else { "R-5.17" };
                let depth = self.scopes.len();
                if let Some(pl) = self.place_of(iter) {
                    if *borrow_mut {
                        self.writable(&pl, iter.span, "R-5.17", false);
                        self.access(&pl, true, iter.span);
                    }
                    self.push_loan(pl, *borrow_mut, Until::Block(depth), rule);
                } else if *borrow_mut && !it.is_error() {
                    self.writable_value(iter, iter.span, "R-5.17", WriteVia::Borrow, false);
                    self.lend_below(iter, mark, iter.span, Some((Until::Block(depth), "R-5.17")));
                } else if !it.is_error() {
                    self.lend_sources(iter, Until::Block(depth), rule);
                }
                let vt = match ty {
                    ast::VarType::Var => el.clone(),
                    ast::VarType::Type(t) => {
                        let t = self.resolve(t);
                        if !el.is_error() && !self.assignable(&el, &t) {
                            let msg = format!("Elements of type {} are incompatible with {}", self.show(&el), self.show(&t));
                            self.err(name.span, "R-8.23", msg);
                        } else if *mutable && !el.is_error() && !t.is_error() && self.exact_type(&t) && !self.same_place(&el, &t) {
                            // x ist der Ort des Elements und hat dessen Typ
                            let msg = format!("mut requires the element type {}, not {}", self.show(&el), self.show(&t));
                            self.err_also(name.span, "R-8.23", vec!["R-8.19"], msg);
                        } else {
                            self.borrowed_to_shared(&el, &t, name.span);
                        }
                        t
                    }
                };
                let id = self.declare(name, vt, LocalKind::Loop(*mutable));
                self.note_source(id, iter, &el, true);
                self.looped(|c| {
                    let exit = c.flow.clone();
                    c.loop_body(body);
                    (c.flow.clone(), exit)
                });
                self.pop_scope();
                true
            }
            S::ForEachParts { parts, iter, body, .. } => {
                // M45 (R-8.23): die Zerlegung gibt es nur über einer Kette (die Umschreibung
                // ersetzt sie dort); die Namen gelten als fehlerhaft, ohne Folgemeldungen
                self.err(s.span, "R-8.23", "A decomposition in for is only allowed over a chain or, with two names, over entries (Entry<K, V>)");
                self.expr(iter, None);
                self.push_scope();
                for (_, name) in parts {
                    self.declare(name, Ty::Error, LocalKind::Loop(false));
                }
                self.looped(|c| {
                    let exit = c.flow.clone();
                    c.loop_body(body);
                    (c.flow.clone(), exit)
                });
                self.pop_scope();
                true
            }
            S::Switch { subject, cases } => self.switch(subject, cases, s.span),
            S::Return { value, borrow_mut, lam } => {
                if self.frame().in_finally > 0 {
                    self.err(s.span, "R-9.10", "return would exit a finally block");
                }
                self.ctor_return(s.span);
                let ret = self.frame().ret.clone();
                if *borrow_mut && !matches!(ret, Some(Ret::Ref(_, true))) {
                    let file = self.ctx.file;
                    self.p.rt.value_returns.insert((file, s.span));
                    // M54 (R-5.23, Frage aus M53): return mut nur, wo das Ergebnis ref mut ist
                    self.err(s.span, "R-5.23", "return mut is only allowed in a method whose result is ref mut");
                }
                match (ret, value) {
                    (Some(Ret::Void), Some(v)) if *lam => {
                        // M50 (R-10.19): der Ausdrucksrumpf eines Lambdas mit zerlegenden Parametern
                        let t = self.expr(v, None);
                        if !matches!(t, Ty::Void | Ty::Error) {
                            let msg = format!("The lambda returns {}, expected void", self.show(&t));
                            self.err(v.span, "R-10.14", msg);
                        }
                    }
                    (Some(Ret::Void), Some(v)) => {
                        self.expr(v, None);
                        self.err(v.span, "R-8.26", "A void method cannot return a value");
                    }
                    (Some(Ret::Void), None) => {}
                    (Some(r), None) => {
                        let msg = format!("return requires a value of type {}", self.show(&r.ty()));
                        self.err(s.span, "R-8.26", msg);
                    }
                    (Some(Ret::Ref(rt, m)), Some(v)) => {
                        // R-5.23: Der Borrow geht von this aus.
                        let t = self.expr(v, Some(&rt));
                        self.require(&t, &rt, v.span, Some(v));
                        // V-2: Ein Pfad endet nicht an einem shared-Verweis; der Borrow ginge auf eine Hilfsvariable.
                        let source = if t.is_error() {
                            // schon gemeldet
                            Source::This(Vec::new())
                        } else if self.shares(&t) > 0 && !Self::is_shared(&rt) {
                            Source::Shared
                        } else {
                            self.borrow_source(v, false)
                        };
                        match source {
                            Source::Shared => {
                                self.err_also(v.span, "R-5.23", vec!["V-2"], "A method cannot return a borrow from behind a shared reference");
                            }
                            Source::This(places) => {
                                // return mut verlangt, was ein mut-Argument verlangt (R-8.19)
                                if m && *borrow_mut && !t.is_error() && self.place_type(v, &t, &rt, "R-5.23") {
                                    let whole = self.replaceable(&rt);
                                    self.writable_value(v, v.span, "R-5.23", WriteVia::Arg, whole);
                                }
                                // Der Borrow gilt über einen umgebenden finally-Block hinaus (R-9.17)
                                if !self.frame().tries.is_empty() {
                                    for pl in places {
                                        if !self.frame().returned.contains(&pl) {
                                            self.frame().returned.push(pl);
                                        }
                                    }
                                }
                                // ein veränderlicher Borrow entsteht nur mit return mut
                                if m && !*borrow_mut && !is_null_lit(v) {
                                    self.err(s.span, "R-5.23", "A method returning ref mut must end with return mut");
                                }
                            }
                            Source::Other => self.err(v.span, "R-5.23", "A method can return only borrows derived from this"),
                        }
                    }
                    (Some(r), Some(v)) => {
                        let rt = r.ty();
                        let t = self.expr(v, Some(&rt));
                        self.require(&t, &rt, v.span, Some(v));
                        self.consume(v, &t, &rt, "R-5.3", &["R-5.20"]);
                    }
                    (None, v) => {
                        let t = match v {
                            Some(v) => self.expr(v, None),
                            None => Ty::Void,
                        };
                        if *lam && t == Ty::Void && self.p.chain_signals.is_some() {
                            // der Rest einer Kette hinter ?. liefert nichts (R-6.17)
                            self.chain_signal('n', s.span);
                        }
                        let t = match v {
                            // R-10.5, R-8.26: return mit einem Ausdruck ohne Wert, wie in einer void-Methode
                            Some(v) if !*lam && t == Ty::Void => {
                                self.err(v.span, "R-8.26", "A void method cannot return a value");
                                Ty::Error
                            }
                            _ => t,
                        };
                        if let Some(v) = v.as_ref().filter(|_| t != Ty::Void) {
                            self.consume(v, &t, &t, "R-5.3", &[]);
                            if t == Ty::Null {
                                self.frame().null_at.get_or_insert(v.span);
                            }
                        }
                        let at = v.as_ref().filter(|_| t != Ty::Void).map(|v| self.key(v));
                        self.frame().inferred.push(t);
                        self.frame().inferred_at.push(at);
                    }
                }
                false
            }
            S::Break | S::Continue => {
                let is_break = matches!(s.kind, S::Break);
                let word = if is_break { "break" } else { "continue" };
                let f = self.frames.last().unwrap();
                let ok = if is_break { f.loops + f.switches > 0 } else { f.loops > 0 };
                if !ok {
                    // Steht das Ziel des Sprungs um das finally herum, verließe er dieses (R-9.10)
                    if f.jumps.iter().any(|j| is_break || j.is_loop) {
                        self.err(s.span, "R-9.10", format!("{word} would exit a finally block"));
                    } else {
                        let rule = if self.is_lambda_frame() { "R-10.5" } else { "R-8.25" };
                        self.err(s.span, rule, format!("{word} outside a loop"));
                    }
                } else {
                    let state = self.flow.clone();
                    match self.chain_flag.take() {
                        Some(flag) => self.leave_chain(flag, state),
                        None => self.leave(is_break, state),
                    }
                }
                false
            }
            S::Throw(e) => {
                if self.frame().in_finally > 0 {
                    self.err(s.span, "R-9.10", "throw is not allowed in a finally block");
                }
                let t = self.expr(e, None);
                self.require_exception(&t, e.span, "R-9.5");
                if Self::is_shared(&t) || Self::nullable(&t) {
                    let msg = format!("throw requires an own value, got {}", self.show(&t));
                    self.err(e.span, "R-9.5", msg);
                } else {
                    let reason = match &e.kind {
                        E::Name(n) if self.find_local(&n.name).is_some_and(|l| l.kind == LocalKind::Catch) => "R-9.8",
                        _ => "R-5.3",
                    };
                    let dest = Self::strip_null(&t);
                    self.consume(e, &t, &dest, reason, &["R-9.5"]);
                }
                false
            }
            S::Try { body, catches, finally } => self.try_stmt(body, catches, finally.as_ref()),
        }
    }

    fn try_stmt(&mut self, body: &ast::Block, catches: &[ast::CatchClause], finally: Option<&ast::Block>) -> bool {
        let pre = self.flow.clone();
        let exits = self.ctor_exits.len();
        let outer_returned = std::mem::take(&mut self.frame().returned);
        // R-6.12, R-9.17: catch und finally sehen jeden Stand des try-Blocks.
        let relabel = |acc: &Flow, pre: &Flow| {
            let mut e = acc.clone();
            for x in &pre.nonnull {
                if !acc.nonnull.contains(x) {
                    e.lost.insert(*x, "R-6.12");
                }
            }
            for (k, v) in e.moved.iter_mut() {
                if !pre.moved.contains_key(k) {
                    *v = "R-9.17";
                }
            }
            e
        };
        if finally.is_some() {
            let limit = self.next_id;
            let fr = self.frame();
            fr.finals.push(Final { outside: fr.jumps.len(), limit, breaks: Vec::new(), continues: Vec::new(), chains: Vec::new(), start: Flow::dead(), end: Flow::dead() });
        }
        self.frame().tries.push(pre.clone());
        let mut completes = self.block(body);
        let acc = self.frame().tries.pop().unwrap();
        let entry = if pre.dead { Flow::dead() } else { relabel(&acc, &pre) };
        let mut out = self.flow.clone();
        let mut fin = entry.clone();
        let mut seen: Vec<Ty> = Vec::new();
        for c in catches {
            let t = self.resolve(&c.ty);
            // R-9.6: die Klasse ohne ? und ohne Besitzform
            if c.ty.ownership.is_some() || c.ty.suffixes.contains(&ast::TypeSuffix::Nullable) {
                self.err(c.ty.span, "R-9.6", "The type of a catch has neither ? nor an ownership mode");
            }
            self.require_exception(&t, c.ty.span, "R-9.6");
            // R-9.7: catch hinter dem catch einer Oberklasse ist unerreichbar.
            if !t.is_error() && seen.iter().any(|s| self.p.upcasts(t.unformed(), s.unformed())) {
                self.warn(c.ty.span, "R-8.27", "This catch is unreachable because a catch for a base class precedes it");
            }
            seen.push(t.clone());
            self.flow = entry.clone();
            self.frame().tries.push(entry.clone());
            self.push_scope();
            self.declare(&c.name, t, LocalKind::Catch);
            if self.block(&c.body) {
                completes = true;
            }
            self.pop_scope();
            let cacc = self.frame().tries.pop().unwrap();
            fin = fin.join(&cacc, "R-6.12", "R-9.17");
            out = out.join(&self.flow, "R-6.8", "R-5.15");
        }
        let returned = std::mem::take(&mut self.frame().returned);
        if let Some(f) = finally {
            // Gemeldet wird unter der Vereinigung aller Stände, mit denen der Block beginnen kann.
            let mut last = self.frame().finals.pop().unwrap();
            if !pre.dead {
                last.start = relabel(&fin, &pre);
            }
            if !self.finally_block(f, last.start.clone(), &returned) {
                completes = false;
            }
            last.end = self.flow.clone();
            // R-7.7: Ein return im try oder catch läuft noch durch diesen Block.
            for x in &mut self.ctor_exits[exits..] {
                x.open.retain(|id| !last.end.dead && last.end.unassigned.contains(id));
            }
            // R-9.9: Danach geht es auf jedem Weg so weiter wie ohne finally, mit dem Stand dieses
            // Wegs und dem, was der Block daran ändert.
            for (is_break, states) in [(true, &last.breaks), (false, &last.continues)] {
                let at_loop = !is_break || self.frame().jumps.last().is_some_and(|j| j.is_loop);
                let (null_rule, move_rule) = if at_loop { ("R-6.9", "R-5.16") } else { ("R-6.8", "R-5.15") };
                let state = states.iter().fold(Flow::dead(), |a, b| a.join(b, null_rule, move_rule));
                let end = self.after_finally(f, &last, state);
                if !end.dead {
                    self.leave(is_break, end);
                }
            }
            // break verlässt nur die innerste Kette: Alle Stände gehören zu demselben Merker.
            if let Some(flag) = last.chains.first().map(|c| c.0) {
                let state = last.chains.iter().fold(Flow::dead(), |a, (_, b)| a.join(b, "R-6.9", "R-5.16"));
                let end = self.after_finally(f, &last, state);
                if !end.dead {
                    self.leave_chain(flag, end);
                }
            }
            out = self.after_finally(f, &last, out);
        }
        self.flow = out;
        // Umgibt noch ein try diese Anweisung, gilt für sein finally dasselbe
        let mut all = outer_returned;
        if !self.frame().tries.is_empty() {
            all.extend(returned);
        }
        self.frame().returned = all;
        completes
    }

    /// Prüft einen `finally`-Block ab dem Stand `start`; liefert, ob er normal enden kann.
    fn finally_block(&mut self, f: &ast::Block, start: Flow, returned: &[Place]) -> bool {
        self.flow = start;
        // R-9.17: Was ein return im try oder catch als Borrow zurückgibt, ist hier noch geliehen
        let depth = self.scopes.len() + 1;
        for pl in returned {
            self.push_loan(pl.clone(), false, Until::Block(depth), "R-9.17");
        }
        let fr = self.frame();
        fr.in_finally += 1;
        let loops = std::mem::replace(&mut fr.loops, 0);
        let switches = std::mem::replace(&mut fr.switches, 0);
        let completes = self.block(f);
        let fr = self.frame();
        fr.loops = loops;
        fr.switches = switches;
        fr.in_finally -= 1;
        completes
    }

    /// Stand hinter dem `finally`-Block `f` auf dem Weg, der ihn mit dem Stand `state` erreicht (ohne
    /// Meldungen). Meist ändert ein `try` für die Variablen von vorher nichts: Dann beginnt der Weg wie
    /// die Prüfung in `last` und endet wie sie. Das spart die Proben, die sich sonst mit jedem
    /// `finally` in einem `finally` verdoppeln.
    fn after_finally(&mut self, f: &ast::Block, last: &Final, state: Flow) -> Flow {
        if state.dead {
            return state;
        }
        if state.same_below(&last.start, last.limit) {
            return last.end.clone();
        }
        self.probe(|c| {
            c.finally_block(f, state, &[]);
            c.flow.clone()
        })
    }

    /// Ein `break` oder `continue` mit dem Stand `state`: Er gilt am Ziel des Sprungs oder, liegt ein
    /// `try` mit `finally` dazwischen, zuerst am Anfang von dessen `finally`-Block (R-9.9).
    fn leave(&mut self, is_break: bool, state: Flow) {
        let fr = self.frame();
        let target = if is_break { fr.jumps.len().checked_sub(1) } else { fr.jumps.iter().rposition(|j| j.is_loop) };
        let Some(target) = target else { return };
        let (breaks, continues) = match fr.finals.last_mut() {
            Some(f) if f.outside > target => (&mut f.breaks, &mut f.continues),
            _ => {
                let j = &mut fr.jumps[target];
                (&mut j.breaks, &mut j.continues)
            }
        };
        if is_break { breaks.push(state) } else { continues.push(state) }
    }

    /// `break` aus `for` über eine Kette, die in Schleifen mit dem Merker `flag` umgeschrieben ist: Es geht
    /// hinter allen ihren Schleifen weiter, nicht hinter der, in der es steht (R-13.113). Der Stand wartet
    /// bis zum Ende des Blocks, in dem der Merker steht, oder am Anfang eines `finally`-Blocks dazwischen.
    fn leave_chain(&mut self, flag: LocalId, state: Flow) {
        match self.frame().finals.last_mut() {
            Some(f) if f.limit > flag => f.chains.push((flag, state)),
            _ => self.chain_exits.push((flag, state)),
        }
    }

    fn is_lambda_frame(&self) -> bool {
        self.frames.len() > 1
    }

    fn loop_body(&mut self, body: &ast::Stmt) {
        self.frame().loops += 1;
        self.sub_stmt(body);
        self.frame().loops -= 1;
    }

    fn require_exception(&mut self, t: &Ty, span: Span, rule: &'static str) {
        if t.is_error() {
            return;
        }
        let ok = match (t.unformed().core(), self.p.std_def("cres.core.Exception")) {
            (c @ Ty::Named(..), Some(ex)) => self.p.upcasts(c, &Ty::Named(ex, Vec::new())),
            (_, None) => true,
            _ => false,
        };
        if !ok {
            let msg = format!("{} is not an Exception", self.show(t));
            self.err(span, rule, msg);
        }
    }

    /// Initialisierer einer neuen lokalen Variablen: Move, Verengung, Herkunft.
    fn init_local(&mut self, id: LocalId, init: &ast::Expr, vt: &Ty, declared: &Ty) {
        self.consume(init, vt, declared, "R-5.3", &[]);
        self.assigned(id, vt);
        if Self::nullable(declared) {
            let origin = self.null_reason(init);
            if let Some(l) = self.scopes.last_mut().unwrap().iter_mut().rev().find(|l| l.id == id) {
                l.origin = origin;
            }
        }
    }

    /// Loans, die der Initialisierer gerade erzeugt hat (Slice, Borrow-Rückgabe), gelten bis zum Blockende.
    fn keep_loans(&mut self, mark: usize) {
        let depth = self.scopes.len();
        let sd = self.stmt_depth;
        for l in &mut self.loans[mark..] {
            if l.until == Until::Stmt(sd) {
                l.until = Until::Block(depth);
            }
        }
    }

    /// Die eben deklarierte Variable ist im Quelltext eine Schleifenvariable oder ein Parameter.
    fn set_role(&mut self, name: &ast::Ident, role: ast::Role) {
        if role != ast::Role::Local {
            if let Some(l) = self.scopes.last_mut().and_then(|s| s.last_mut()).filter(|l| l.name == name.name) {
                l.role = role;
            }
        }
    }

    fn local_var(&mut self, d: &ast::LocalVarDecl, span: Span) {
        let mut kind = if d.is_const { LocalKind::Const } else { LocalKind::Var };
        let mark = self.loans.len();
        let (ty, vt) = match &d.ty {
            ast::VarType::Type(t) => {
                let t = self.resolve(t);
                let vt = match &d.init {
                    Some(init) => {
                        let it = self.expr(init, Some(&t));
                        self.require(&it, &t, init.span, Some(init));
                        Some(it)
                    }
                    None if d.is_const => {
                        // danach wie eine gesetzte Variable ohne const, damit keine Meldung folgt
                        self.err(d.name.span, "R-8.18", format!("The const variable {} requires an initializer", d.name.name));
                        kind = LocalKind::Var;
                        Some(t.clone())
                    }
                    None => None,
                };
                (t, vt)
            }
            ast::VarType::Var => match &d.init {
                None if d.late => {
                    // M39: Typ folgt aus der ersten Zuweisung (assign)
                    let id = self.declare(&d.name, Ty::Error, kind);
                    if let Some(l) = self.scopes.iter_mut().flat_map(|s| s.iter_mut()).find(|l| l.id == id) {
                        l.late = Some(d.name.span);
                    }
                    return;
                }
                None => {
                    self.err(span, "R-4.48", "var requires an initializer");
                    (Ty::Error, Some(Ty::Error))
                }
                Some(init) => {
                    if let E::Lambda { own: false, .. } = init.kind {
                        self.err(init.span, "R-10.4", "A regular lambda requires a function type from context");
                        (Ty::Error, Some(Ty::Error))
                    } else {
                        let mut t = self.expr(init, None);
                        // M45: Quelle rechts von zip: Art an den Abgleich, R-13.117
                        if d.name.name.starts_with("$seqz") && !self.zip_source(&d.name, &t) {
                            t = Ty::Error;
                        }
                        // M47: Quelle von seqFrom (R-13.125)
                        if d.name.name.starts_with("$seqk") && !self.seek_source(&d.name, &t) {
                            t = Ty::Error;
                        }
                        self.chain_source(&d.name, init, &t);
                        if self.no_value(&t, init, "A variable") {
                            t = Ty::Error;
                        }
                        (self.safe_source(&d.name, init, &t), Some(t))
                    }
                }
            },
        };
        if ty.is_slice() {
            let fits = vt.as_ref().is_some_and(|v| self.assignable(v, &ty));
            if let Some(init) = d.init.as_ref().filter(|_| fits && !d.name.name.starts_with('$')) {
                self.slice_init(init);
            }
            self.keep_loans(mark);
        }
        let id = self.declare(&d.name, ty.clone(), kind);
        if let (Some(init), Some(vt)) = (&d.init, &vt) {
            if ty.is_slice() || copied_element(d) {
                self.note_source(id, init, vt, ty.is_slice());
            }
        }
        if d.is_const {
            let clit = d.init.as_ref().and_then(const_lit);
            if let Some(l) = self.scopes.iter_mut().flat_map(|s| s.iter_mut()).find(|l| l.id == id) {
                l.clit = clit;
            }
        }
        match (&d.init, vt) {
            (Some(init), Some(vt)) => self.init_local(id, init, &vt, &ty),
            (None, Some(_)) => {}
            _ => {
                if !self.flow.dead {
                    self.flow.unassigned.insert(id);
                }
            }
        }
    }

    /// M41: gebundene Quelle einer Kette (`var x = init;`): dem Abgleich eine eigene Methode seq()
    /// melden (`s`) und wie sie sonst zu binden ist; an der Wurzel ihres Pfads mit großem Buchstaben
    fn chain_source(&mut self, name: &ast::Ident, init: &ast::Expr, t: &Ty) {
        let k = name.name.strip_prefix("$seq").and_then(|r| r.chars().next()).filter(|k| "szkrg".contains(*k));
        let Some(k) = k.filter(|_| self.p.chain_signals.is_some()) else { return };
        if "szk".contains(k) && self.has_own_seq(t) {
            self.chain_signal('s', name.span);
        }
        if let Some(how) = self.source_signal(init) {
            self.chain_signal(if k == 'r' { how.to_ascii_uppercase() } else { how }, name.span);
        }
    }

    /// Wie `init` als Quelle einer Kette zu binden ist (R-13.110): `b` mit `ref var`, denn es ist ein
    /// Ort oder ein Ergebnis `ref T`; `t` ebenso, aber erst nach der Wurzel seines Pfads, denn die ist
    /// ein Zwischenwert oder eine Auswahl; `None` mit `var`. Der Typ spielt keine Rolle: Auch ein
    /// `string` oder ein `shared T` ist bis zum Ende der Kette geliehen. Ein Index darf etwas aufrufen,
    /// denn er läuft beim Binden genau einmal. Hinter `as` und `?.` (`(o as Box)?.w`) bindet `ref` den
    /// Ort, an dem der Pfad beginnt (R-5.17/k, `read_base`).
    fn source_signal(&mut self, init: &ast::Expr) -> Option<char> {
        if let E::Slice { object, .. } = &unparen(init).kind {
            return if self.range_source_lives(object) { None } else { Some('t') };
        }
        let pa = self.path_of(init);
        let lent = self.ref_bits_of(&pa);
        let lives = pa.place_root() || lent.is_some_and(|r| r.bindable);
        if pa.no_range() && lives || self.static_up_to(&pa, pa.steps.len()) {
            return Some('b');
        }
        if pa.steps.is_empty() && lent.is_none() { None } else { Some('t') }
    }

    /// Der Wert vor `?.` einer Kette (`$seqgN`, R-6.16) hat den deklarierten Typ mit `?`, auch wo er
    /// verengt ist; der Typ jeder anderen Hilfsvariable ist `t`
    fn safe_source(&mut self, name: &ast::Ident, init: &ast::Expr, t: &Ty) -> Ty {
        if !name.name.starts_with("$seqg") || t.is_error() {
            return t.clone();
        }
        self.receiver(t.clone(), init, true, init.span);
        if Self::nullable(t) { t.clone() } else { t.clone().nullable() }
    }

    /// `ref T x = ort;` (Kapitel 5, Abschnitt 7): Borrow bis zum Blockende (R-5.17, R-5.24).
    fn ref_decl(&mut self, ty: &ast::VarType, mutable: bool, name: &ast::Ident, init: &ast::Expr) {
        let mark = self.loans.len();
        let (t, it) = match ty {
            ast::VarType::Type(ty) => {
                let t = self.resolve(ty);
                let it = self.expr(init, Some(&t));
                if self.require(&it, &t, init.span, Some(init)) {
                    self.borrowed_to_shared(&it, &t, name.span);
                }
                (t, it)
            }
            // M39: ref var x = ort; (nur im umgeschriebenen Code einer Kette)
            ast::VarType::Var => {
                let it = self.expr(init, None);
                if self.p.chain_signals.is_some() && name.name.starts_with("$seqs") && self.has_own_seq(&it) {
                    self.chain_signal('s', name.span);
                }
                if name.name.starts_with("$seqz") && !self.zip_source(name, &it) {
                    (Ty::Error, it)
                } else if name.name.starts_with("$seqk") && !self.seek_source(name, &it) {
                    (Ty::Error, it)
                } else {
                    (self.safe_source(name, init, &it), it)
                }
            }
        };
        let depth = self.scopes.len();
        // M59: Die Fragen nach ?. und as gehen an den ganzen Initialisierer wie in crescc, nicht an
        // den Ausdruck unter dem obersten as: ref T? x = (geteilt().f as T); bindet durch as (R-5.17/k).
        let ip = self.path_of(init);
        if mutable && ip.safe_step() {
            // M54 (R-6.16): ein Ausdruck mit ?. ist kein Ort
            self.err_also(init.span, "R-5.17", vec!["R-6.16"], format!("{} contains ?. and cannot be borrowed with mut", expr_text(init)));
        } else if !mutable || self.place_type(init, &it, &t, "R-5.17") {
        let whole = self.replaceable(&t);
        // (x.f as C) ist für ref der Ort x.f
        match ip.place_below_as() {
            Some(pl) => {
                if mutable {
                    self.writable(&pl, init.span, "R-5.17", whole);
                    self.access(&pl, true, init.span);
                }
                self.push_loan(pl, mutable, Until::Block(depth), "R-5.17");
            }
            // R-5.24: ein Ergebnis ref T oder ref mut T, das sich binden lässt, auch ein Ort darunter
            // (Feld, Element, t.0, durch ?. und as, ohne Bereiche: Die Leihe bleibt auf dem Empfänger,
            // R-5.17/k); das Ergebnis einer anderen Methode ist ein Zwischenwert, auch hinter einem Borrow
            None if ip.no_range() && self.ref_bits_of(&ip).is_some_and(|r| r.bindable) && self.loans[mark..].iter().any(|l| l.until == Until::Stmt(self.stmt_depth)) => {
                if mutable {
                    self.writable_value(init, init.span, "R-5.17", WriteVia::Borrow, whole);
                }
                self.keep_loans(mark);
            }
            None if it.is_error() => {}
            // F-8 (17.12.2026): eine statische Konstante und ihre Elemente sind Orte zum lesenden Binden
            None if !mutable && self.static_up_to(&ip, ip.steps.len()) => {}
            // R-5.17/k: lesend durch ?. oder as; der Ort, an dem der Pfad beginnt, ist bis zum Blockende geliehen
            None if !mutable && self.read_base(&ip, depth) => {}
            // R-13.110: Quelle oder Funktionswert einer Kette ist eine Auswahl; geliehen sind beide
            // Seiten und, was die Auswahl selbst geliehen hat (Bereiche, Ergebnisse ref T)
            None if name.name.starts_with("$seq") && matches!(ip.root, PathRoot::Choice(..)) && ip.steps.is_empty() => {
                if it.is_slice() {
                    self.slice_init(init);
                }
                self.lend_sources(init, Until::Block(depth), "R-5.17");
                self.keep_loans(mark);
            }
            None => self.err(init.span, "R-5.17", "ref requires a location (variable, field, or element), not a temporary value"),
        }
        }
        let id = self.declare(name, t.clone(), LocalKind::Ref(mutable));
        self.assigned(id, &it);
        self.note_source(id, init, &it, false);
        if Self::nullable(&t) {
            let origin = self.null_reason(init);
            if let Some(l) = self.scopes.last_mut().unwrap().iter_mut().rev().find(|l| l.id == id) {
                l.origin = origin;
            }
        }
    }

    /// `(T a, U b) = e;`: Die Elemente gehen an die neuen Variablen über (R-4.36).
    fn tuple_decl(&mut self, d: &ast::TupleDecl) {
        let types: Vec<Ty> = d.vars.iter().map(|(t, _)| self.resolve(t)).collect();
        let expected = Ty::Tuple(types.clone());
        let it = self.expr(&d.init, Some(&expected));
        if matches!(it.core(), Ty::Named(..)) {
            self.unpack(d, types, it);
            return;
        }
        self.require(&it, &expected, d.init.span, None);
        self.consume(&d.init, &it, &expected, "R-4.36", &[]);
        let elems: Vec<Ty> = match &it {
            Ty::Tuple(ts) if ts.len() == types.len() => ts.clone(),
            _ => types.clone(),
        };
        for (((_, name), t), vt) in d.vars.iter().zip(types).zip(elems) {
            let id = self.declare(name, t, LocalKind::Var);
            self.assigned(id, &vt);
        }
    }

    /// R-5.25 (V-15): `(T₁ a₁, …, Tₙ aₙ) = e;` zerlegt ein own-Objekt einer Klasse ohne
    /// Destruktor in seine Felder (geerbte zuerst). Das Objekt wird verschoben und ohne
    /// Destruktor freigegeben; die Felder gehen an die neuen Variablen über.
    fn unpack(&mut self, d: &ast::TupleDecl, types: Vec<Ty>, it: Ty) {
        let span = d.init.span;
        let it = self.non_null_operand(it, &d.init, span);
        let mut fields: Vec<(String, Ty, Access, DefId)> = Vec::new();
        let mut ok = true;
        if Self::is_shared(&it) || weak_inner(&it).is_some() {
            let msg = format!("Destructuring requires an own object, got {}", self.show(&it));
            self.err(span, "R-5.25", msg);
            ok = false;
        }
        // Kette von der Klasse zur Basis, mit eingesetzten Typargumenten
        let mut chain: Vec<(DefId, Vec<Ty>)> = Vec::new();
        let mut cur = it.core().clone();
        while let Ty::Named(c, args) = cur {
            if self.p.defs[c].kind != DefKind::Class {
                let msg = format!("{} is not a class", self.p.defs[c].name);
                self.err(span, "R-5.25", msg);
                ok = false;
                break;
            }
            let map = self.p.subst_map(c, &args);
            let base = self.p.defs[c].base.as_ref().map(|b| b.subst(&map));
            chain.push((c, args));
            cur = base.unwrap_or(Ty::Error);
        }
        chain.reverse();
        for (c, args) in &chain {
            if self.p.defs[*c].has_dtor {
                let msg = format!("{} has a destructor and cannot be destructured", self.p.defs[*c].name);
                self.err(span, "R-5.25", msg);
                ok = false;
            }
            let map = self.p.subst_map(*c, args);
            for f in self.p.defs[*c].fields.iter().filter(|f| !f.is_static) {
                fields.push((f.name.clone(), f.ty.subst(&map), f.access, *c));
            }
        }
        if ok && fields.len() != types.len() {
            let msg = format!("{} has {} fields but is destructured into {} variables", self.show(&it), fields.len(), types.len());
            self.err(span, "R-5.25", msg);
            ok = false;
        }
        if ok {
            for ((name, fty, access, owner), (t, (_, var))) in fields.iter().zip(types.iter().zip(&d.vars)) {
                self.check_access(*access, *owner, var.span);
                if !self.assignable(fty, t) {
                    let msg = format!("Field {name} has type {}, expected {}", self.show(fty), self.show(t));
                    self.err(var.span, "R-5.25", msg);
                }
            }
        }
        let dest = it.unformed().clone();
        self.consume(&d.init, &it, &dest, "R-5.25", &[]);
        for (i, ((_, name), t)) in d.vars.iter().zip(types).enumerate() {
            let vt = fields.get(i).map(|f| f.1.clone()).unwrap_or(Ty::Error);
            let id = self.declare(name, t, LocalKind::Var);
            self.assigned(id, &vt);
        }
    }

    fn expr_stmt(&mut self, es: &ast::ExprStmt, span: Span) -> bool {
        match es {
            ast::ExprStmt::Assign { target, op, value } => {
                self.assign(target, *op, value);
                true
            }
            ast::ExprStmt::Void(e) => {
                // M39: die Funktion von forEach liefert nichts (R-10.14, R-13.112)
                self.last_call = None;
                let t = self.expr(e, None);
                if t != Ty::Void && !t.is_error() {
                    self.err(e.span, "R-10.14", format!("The function of forEach must not return a value, but it returns {}", self.show(&t)));
                }
                true
            }
            ast::ExprStmt::Expr(e) => {
                self.last_call = None;
                let t = self.expr(e, None);
                if let E::Call { .. } = e.kind {
                    if let Some(c) = self.last_call {
                        if c.never_returns {
                            return false;
                        }
                        if t != Ty::Void && !t.is_error() {
                            let rule = if c.func_value { "R-10.17" } else { "R-8.13" };
                            self.err(span, rule, "The call result is unused (use discard to ignore it)");
                        }
                    }
                }
                true
            }
        }
    }

    fn assign(&mut self, target: &ast::Expr, op: ast::AssignOp, value: &ast::Expr) {
        if let E::Tuple(items) = &target.kind {
            // R-8.19: Ein Tupelziel steht nur links von =.
            if op != ast::AssignOp::Assign {
                self.err(target.span, "R-8.19", format!("A tuple target only allows =, not {}", assign_op_text(op)));
            }
            // R-4.35: Ein Tupel-Literal übernimmt die Elementtypen der Ziele.
            let mut want: Option<Ty> = None;
            if matches!(&unparen(value).kind, E::Tuple(vals) if vals.len() == items.len()) {
                want = Some(self.tuple_target_type(target)).filter(|t| !t.unfinished());
            }
            let vt = self.expr(value, want.as_ref());
            // R-8.4: Die rechte Seite ist ganz ausgewertet und verschoben, bevor die Teilausdrücke
            // des ersten Ziels an der Reihe sind; (a[t.1], b) = t; liest t zu spät.
            let dest = self.tuple_target_type(target);
            self.consume(value, &vt, &dest, "R-4.36", &[]);
            let expected = self.tuple_targets(items, &vt, &mut Vec::new());
            // ein Teil, der kein Ziel ist, ist schon gemeldet
            if !expected.unfinished() {
                self.require(&vt, &expected, value.span, None);
            }
            return;
        }
        // M39: Die erste Zuweisung an eine Hilfsvariable einer Kette legt ihren Typ fest.
        let mut late = false;
        if op != ast::AssignOp::Assign {
            // Verbundzuweisung liest das Ziel, auch in Klammern.
            let mut read = target;
            while let E::Paren(x) = &read.kind {
                read = x;
            }
            if let Some(n) = match &read.kind {
                E::Name(n) => Some(n),
                _ => None,
            } {
                if self.find_local(&n.name).is_some() {
                    self.name(n);
                }
            }
        } else if let E::Name(n) = &target.kind {
            late = self.find_local(&n.name).is_some_and(|l| l.late.is_some() && l.late_by.is_none_or(|v| v == value.id));
            if n.name.starts_with("$seqx") {
                self.chain_flag = self.find_local(&n.name).map(|l| l.id);
            }
        }
        // R-7.7: die Zuweisung an ein Feld liest es nicht (die Verbundzuweisung schon)
        let set_field = if op == ast::AssignOp::Assign { self.ctor_field_of(target) } else { None };
        self.ctor_target = set_field.as_ref().map(|(n, _)| n.clone());
        let mut tt = self.lvalue(target);
        // R-6.13: die verengte Variable, unter der das Ziel liegt (nach dem Wert bestimmt, R-8.4)
        let narrowed = self.narrowed_root(target);
        self.ctor_target = None;
        self.lend_choice(target, false);
        if op == ast::AssignOp::Assign {
            if let E::Lambda { own: false, .. } = value.kind {
                self.err(value.span, "R-10.7", "A regular lambda cannot be stored");
                return;
            }
            // R-4.51: Hilfsvariablen einer Kette nehmen ihr Ergebnis und die Werte ihrer Lambdas auf;
            // nur der Puffer einer sammelnden Stufe ($seqv) darf aus Slices bestehen
            let chain_var = matches!(&target.kind, E::Name(n) if n.name.starts_with('$'));
            if late && self.unfit_element(target, value) {
                self.late_type(target, value, &Ty::Error);
                return;
            }
            self.chain_buffer = matches!(&target.kind, E::Name(n) if n.name.starts_with("$seqv"));
            let mut vt = self.expr(value, (!late).then_some(&tt));
            self.chain_buffer = false;
            if late {
                if self.no_value(&vt, value, "A value in a chain") {
                    vt = Ty::Error;
                }
                tt = self.late_type(target, value, &vt);
            }
            if chain_var {
                // Eine nullbare Slice in einer Hilfsvariablen ist die Weitergabe eines schon
                // gemeldeten Ergebnisses, etwa von first
                let result = matches!(&value.kind, E::Name(n) if n.name.starts_with('$'));
                if !result || !Self::nullable(&vt) {
                    self.slice_stored(&vt, if result { "the result of a chain" } else { "a return type" }, value.span);
                }
            }
            self.require(&vt, &tt, value.span, Some(value));
            let also: &[&'static str] = if matches!(unparen(target).kind, E::Member { .. }) { &["R-5.13"] } else { &[] };
            self.consume(value, &vt, &tt, "R-5.3", also);
            self.moved_target(target, narrowed, "the assigned expression");
            if let Some(id) = self.local_id_of(target) {
                self.assigned(id, &vt);
            }
            if let Some((_, id)) = set_field {
                self.flow.unassigned.remove(&id);
            }
            return;
        }
        // Verbundzuweisung (R-8.20)
        let bop = match op {
            ast::AssignOp::Add => B::Add,
            ast::AssignOp::Sub => B::Sub,
            ast::AssignOp::Mul => B::Mul,
            ast::AssignOp::Div => B::Div,
            _ => B::Rem,
        };
        let tt = self.updated_type(tt, target);
        if tt.is_string() && bop == B::Add {
            let vt = self.expr(value, Some(&tt));
            self.require(&vt, &tt, value.span, None);
            self.moved_target(target, narrowed, "the assigned expression");
        } else {
            let vt = if is_literal(value) { self.expr(value, Some(&tt)) } else { self.expr(value, None) };
            let vt = self.non_null_operand(vt, value, value.span);
            self.moved_target(target, narrowed, "the assigned expression");
            let result = self.arith(bop, &tt, &vt, target.span);
            if !result.is_error() && !tt.is_error() && !self.assignable(&result, &tt) {
                let msg = format!("{} {}= {} produces {}, which is incompatible with {}", self.show(&tt), op_str(bop), self.show(&vt), self.show(&result), self.show(&tt));
                self.err(target.span, "R-8.20", msg);
            }
        }
        // Gerechnet wird mit dem Wert von vor der rechten Seite (R-8.4), das Ergebnis ist nie null.
        if let Some(id) = self.local_id_of(target) {
            self.assigned(id, &tt);
        }
    }

    /// M39: Die Hilfsvariable einer Kette bekommt den Typ ihres ersten Werts, bei jedem Durchlauf
    /// durch einen Schleifenrumpf neu: An seinem Anfang gelten Verengungen, die eine spätere Stufe
    /// aufhebt, erst im letzten nicht mehr (R-6.11). $seqn (mapNotNull) ist immer nullbar.
    fn late_type(&mut self, target: &ast::Expr, value: &ast::Expr, vt: &Ty) -> Ty {
        let E::Name(n) = &target.kind else { return vt.clone() };
        let mut t = vt.clone();
        if n.name.starts_with("$seqn") && !t.is_error() {
            t = t.nullable();
        }
        if !self.concat_element(&n.name, &t, (value.id, 0)) {
            t = Ty::Error;
        }
        let Some(l) = self.scopes.iter_mut().rev().flat_map(|s| s.iter_mut().rev()).find(|l| l.name == n.name) else { return t };
        l.ty = t.clone();
        l.late_by = Some(value.id);
        if let Some(at) = l.late.filter(|_| self.quiet == 0) {
            let file = self.ctx.file;
            self.p.rt.decls.insert((file, at), t.clone());
        }
        let mut sig = 0;
        for l in self.scopes.iter_mut().flatten() {
            sig = local_sig(sig, l.id, &l.ty);
            l.sig = sig;
        }
        t
    }

    /// Passt das Element zur Stufe oder Endoperation von `$seqo_Zeile_Spalte_N_Operation`?
    /// `distinct` legt eine Kopie ab (R-13.111), `sum`, `min` und `max` rechnen und ordnen, `join`
    /// verbindet (R-13.112). Gemeldet an der Operation; `true`, wenn gemeldet wurde.
    fn unfit_element(&mut self, target: &ast::Expr, value: &ast::Expr) -> bool {
        let E::Name(n) = &target.kind else { return false };
        let Some((at, op)) = chain_op(&n.name) else { return false };
        let x = match &value.kind {
            E::Array(xs) if xs.len() == 1 => &xs[0],
            _ => value,
        };
        let t = self.probe_arg(x);
        if t.is_error() {
            return false;
        }
        if op == "distinct" {
            if !self.movable(&t) {
                return false;
            }
            let msg = format!("distinct keeps a copy of each element, but {} cannot be copied", self.show(&t));
            self.err_also(at, "R-13.111", vec!["R-5.26"], msg);
            return true;
        }
        if op != "join" && t.is_numeric() || op != "sum" && t.is_string() {
            return false;
        }
        let does = match op {
            "sum" => "adds only numbers",
            "join" => "concatenates only string",
            _ => "orders only numbers and string",
        };
        let msg = format!("{op} {does}, not {}", self.show(&t));
        self.err(at, "R-13.112", msg);
        true
    }

    /// Typ des Ziels von `op=`, `++` und `--`, das gelesen und geschrieben wird: Anders als bei `=` zählt
    /// bei einer Variable, ob sie verengt ist (R-6.5, R-6.23). Liefert den Typ ohne `?`.
    fn updated_type(&mut self, declared: Ty, target: &ast::Expr) -> Ty {
        let t = match self.local_id_of(target).and_then(|id| self.local_by_id(id)) {
            Some(l) if !declared.is_error() => self.local_type(l),
            _ => declared,
        };
        self.non_null_operand(t, target, target.span)
    }

    /// Verengte lokale Variable, unter der ein Ort liegt (`n` in `n.ns[0]`).
    fn narrowed_root(&mut self, e: &ast::Expr) -> Option<LocalId> {
        self.place_of(e).map(|p| p.root).filter(|r| *r != THIS && self.flow.nonnull.contains(r))
    }

    /// R-8.4: Der Ort wird nach `what` bestimmt; hat ein Lambda, `take` oder `replace` darin die
    /// Verengung der Variable aufgehoben, unter der er liegt (R-6.11, R-6.13), kann sie jetzt null sein.
    fn lost_narrowing(&mut self, narrowed: Option<LocalId>, span: Span, what: &str) {
        let Some(r) = narrowed else { return };
        if self.flow.dead || self.flow.nonnull.contains(&r) {
            return;
        }
        let name = self.place_name(&Place::var(r));
        let mut also: Vec<&'static str> = self.flow.lost.get(&r).copied().into_iter().collect();
        also.push("R-8.4");
        self.err_also(span, "R-6.2", also, format!("{name} may be null after {what}, which changes it"));
    }

    /// R-5.7, R-5.13: Erst der Wert, dann der Austausch; x.f = g(x) verschiebt x vor dem Schreiben.
    /// `value` nennt den Wert in der Meldung.
    fn moved_target(&mut self, target: &ast::Expr, narrowed: Option<LocalId>, value: &str) {
        if matches!(unparen(target).kind, E::Name(_)) {
            return;
        }
        self.lost_narrowing(narrowed, target.span, value);
        if let Some(pl) = self.place_of(target).filter(|p| p.root != THIS) {
            if let Some(reason) = self.flow.moved.remove(&pl.root) {
                let name = self.place_name(&Place::var(pl.root));
                self.err_also(target.span, "R-5.3", vec![reason, "R-5.7", "R-5.13"], format!("{name} is moved by {value} and is no longer a valid target"));
            }
        }
    }

    /// Die Teile eines Tupelziels von links nach rechts, auch die eines geschachtelten (R-8.4, R-8.19);
    /// `vt` ist der Typ des Werts dafür, `seen` sind die Pfade der Teile davor. Liefert den Typ des Ziels.
    fn tuple_targets(&mut self, items: &[ast::Expr], vt: &Ty, seen: &mut Vec<String>) -> Ty {
        let elems: Vec<Ty> = match vt {
            Ty::Tuple(ts) if ts.len() == items.len() => ts.clone(),
            _ => vec![Ty::Error; items.len()],
        };
        let mut types: Vec<Ty> = Vec::new();
        for (x, et) in items.iter().zip(elems) {
            if let E::Tuple(inner) = &x.kind {
                types.push(self.tuple_targets(inner, &et, seen));
                continue;
            }
            self.ctor_target = self.ctor_field_of(x).map(|(n, _)| n);
            types.push(self.lvalue(x));
            self.ctor_target = None;
            // R-8.19: dieselbe Variable oder derselbe Feldpfad nur einmal; Elemente mit Index
            // bleiben erlaubt und werden von links nach rechts zugewiesen.
            let xp = self.path_of(x);
            if !xp.index_step() {
                if let Some(pl) = xp.place() {
                    let pn = self.place_name(&pl);
                    if seen.contains(&pn) {
                        self.err(x.span, "R-8.19", format!("{pn} appears more than once in the tuple target"));
                    } else if let Some(sn) = seen.iter().find(|sn| pn.starts_with(&format!("{sn}.")) || sn.starts_with(&format!("{pn}."))) {
                        // M54 (R-8.4): ein Pfad und sein Anfang (t und t.0) nicht zusammen
                        self.err(x.span, "R-8.19", format!("{sn} and {pn} overlap in the tuple target"));
                    }
                    seen.push(pn);
                }
            }
            // R-8.4: Dieses Ziel ist geschrieben, bevor das nächste ausgewertet wird. Ohne die
            // Zuweisung hier gälte für (s, a[s.length]) = (null, 1); noch die alte Verengung.
            if let Some(id) = self.local_id_of(x) {
                self.assigned(id, &et);
            }
            if let Some((_, id)) = self.ctor_field_of(x) {
                self.flow.unassigned.remove(&id);
            }
        }
        Ty::Tuple(types)
    }

    /// Typ eines Tupelziels oder eines Teils davon für den Kontext der rechten Seite (R-4.35).
    fn tuple_target_type(&mut self, x: &ast::Expr) -> Ty {
        let x = unparen(x);
        match &x.kind {
            E::Tuple(xs) => Ty::Tuple(xs.iter().map(|k| self.tuple_target_type(k)).collect()),
            E::Name(n) if self.find_local(&n.name).is_some() => self.find_local(&n.name).unwrap().ty.clone(),
            E::Name(_) | E::Member { .. } | E::Index { .. } => self.probe(|c| c.expr(x, None)),
            _ => Ty::Error,
        }
    }

    /// Typ eines Zuweisungsziels; prüft R-8.18, R-8.19, R-4.19, das Schreibrecht und die Loans.
    fn lvalue(&mut self, e: &ast::Expr) -> Ty {
        // M54 (R-6.16): Ein Ort über ?. ist kein Ziel; a?.f und t?.0 sind Werte, die null sein können.
        if matches!(e.kind, E::Member { .. } | E::Index { .. }) && self.path_of(e).safe_step() {
            self.expr(e, None);
            self.err_also(e.span, "R-8.19", vec!["R-6.16"], format!("{} contains ?. and is not an assignment target", expr_text(e)));
            return Ty::Error;
        }
        match &e.kind {
            E::Name(n) => {
                if let Some(l) = self.find_local(&n.name).cloned() {
                    match l.kind {
                        LocalKind::Param(Mode::Read) => {
                            self.err(e.span, "R-8.19", format!("Parameter {} is read-only", n.name))
                        }
                        _ if l.role == ast::Role::Param => {
                            self.err(e.span, "R-8.19", format!("Parameter {} is read-only", n.name))
                        }
                        // M40: eine Schleifenvariable ohne mut ist nur lesbar, auch bei einem Grundtyp
                        // und, wo sie über einer Kette ihr Element besitzt (R-13.113)
                        LocalKind::Loop(false) => {
                            self.err(e.span, "R-8.19", format!("{} is a loop variable without mut and is read-only", n.name))
                        }
                        _ if l.role == ast::Role::Loop => {
                            self.err(e.span, "R-8.19", format!("{} is a loop variable without mut and is read-only", n.name))
                        }
                        LocalKind::Const => self.err(e.span, "R-8.18", format!("{} is const", n.name)),
                        LocalKind::Ref(false) => self.err(e.span, "R-8.19", format!("{} is a ref variable", n.name)),
                        // Über einen veränderbaren Borrow setzt man Felder und ersetzt einen kopierbaren
                        // Wert, aber nie ein anderes Objekt (Kapitel 5, 4.4)
                        LocalKind::Param(Mode::Mut) | LocalKind::Bound(true) | LocalKind::Loop(true) | LocalKind::Ref(true) if !self.replaceable(&l.ty) => {
                            self.err_also(e.span, "R-8.19", vec!["R-5.12"], format!("{} is a borrow, so the object cannot be replaced", n.name))
                        }
                        // M55 (R-8.24): eine Bindung eines case ist ein lesender Borrow auf die Daten
                        // der Variante, kein eigenes Objekt; ein kopierbarer Wert ist eine Kopie
                        LocalKind::Bound(false) if !self.replaceable(&l.ty) => {
                            self.err_also(e.span, "R-8.19", vec!["R-8.24"], format!("{} is bound by case and borrows the data of the variant; it cannot be set", n.name))
                        }
                        // Eine spätere Zuweisung würde die neue Quelle nicht leihen. Für die
                        // Hilfsvariablen einer Kette ($seq…) meldet assign R-4.51
                        _ if Self::is_slice_view(&l) && !n.name.starts_with('$') => {
                            self.err_also(e.span, "R-8.19", vec!["R-5.17"], format!("{} is a slice and can only be set in its declaration", n.name))
                        }
                        _ => {
                            if self.captured_by_own_lambda(l.id) {
                                self.err(e.span, "R-10.11", format!("{} is captured by the own lambda and is immutable", n.name));
                            }
                        }
                    }
                    self.access(&Place::var(l.id), true, e.span);
                    return l.ty;
                }
                let t = self.expr(e, None);
                if let Some(pl) = self.place_of(e) {
                    self.writable(&pl, e.span, "R-5.13", false);
                    self.access(&pl, true, e.span);
                } else if !t.is_error() && !self.const_init {
                    // eine statische Konstante ohne Klasse davor (Y im Rumpf) hat keinen Ort
                    self.err(e.span, "R-8.18", format!("{} is part of a static constant", expr_text(e)));
                }
                t
            }
            E::Index { object, .. } => {
                let ot = self.probe(|c| c.expr(object, None));
                if ot.is_string() {
                    self.err(e.span, "R-4.19", "Strings are immutable. Cannot assign to s[i]");
                    return Ty::Error;
                }
                let mark = self.loans.len();
                let t = self.expr(e, None);
                if let Some(pl) = self.place_of(e) {
                    self.writable(&pl, e.span, "R-5.13", false);
                    self.access(&pl, true, e.span);
                } else if !t.is_error() {
                    self.writable_value(e, e.span, "R-5.13", WriteVia::Target, false);
                    self.lend_below(e, mark, e.span, None);
                }
                t
            }
            E::Member { .. } => {
                let mark = self.loans.len();
                let t = self.expr(e, None);
                let ep = self.path_of(e);
                if self.static_element(&ep) {
                    self.err(e.span, "R-8.18", format!("{} is part of a static constant", expr_text(e)));
                    return t;
                }
                if let Some(pl) = ep.place() {
                    self.writable(&pl, e.span, "R-5.13", false);
                    self.access(&pl, true, e.span);
                } else if !t.is_error() {
                    self.writable_value(e, e.span, "R-5.13", WriteVia::Target, false);
                    self.lend_below(e, mark, e.span, None);
                }
                // Das Ziel einer Zuweisung ist das Feld selbst, nicht sein verengter Wert.
                t
            }
            E::Paren(x) => self.lvalue(x),
            _ => {
                if !self.const_init {
                    self.err(e.span, "R-8.19", "Invalid assignment target");
                }
                Ty::Error
            }
        }
    }

    fn element_type(&mut self, t: &Ty, mutable: bool, span: Span) -> Ty {
        match t.unformed() {
            Ty::Error => Ty::Error,
            Ty::Vector(e) | Ty::Array(e, _) | Ty::Slice(e) => (**e).clone(),
            Ty::Prim(P::String) => {
                // M40: die Zeichen eines Strings sind keine Orte
                if mutable {
                    self.err(span, "R-8.23", "A string has no mutable elements; for (mut char ch : …) is not possible");
                }
                Ty::Prim(P::Char)
            }
            Ty::Nullable(x) => self.element_type(&x.clone(), mutable, span),
            // R-13.10: ein Typ-Parameter mit der Schranke Iterable bzw. MutIterable
            Ty::Param(x) if self.p.constraints_of(*x).iter().any(|c| self.p.iterated_by(c, mutable).is_some()) => {
                self.p.constraints_of(*x).iter().find_map(|c| self.p.iterated_by(c, mutable)).unwrap()
            }
            other @ Ty::Named(..) => {
                if let Some(el) = self.p.iterated_by(other, mutable) {
                    return el;
                }
                let msg = format!("{} is not iterable", self.show(t));
                self.err(span, "R-8.23", msg);
                Ty::Error
            }
            _ => {
                let msg = format!("{} is not iterable", self.show(t));
                self.err(span, "R-8.23", msg);
                Ty::Error
            }
        }
    }

    fn switch(&mut self, subject: &ast::Expr, cases: &[ast::CaseClause], span: Span) -> bool {
        let st = self.expr(subject, None);
        if Self::nullable(&st) && !st.is_error() {
            let also = self.null_reason(subject);
            let msg = format!("switch cannot use the nullable value {}", self.show(&st));
            self.err_also(subject.span, "R-6.2", also, msg);
        }
        let st = Self::strip_null(&st);
        let enum_def = match st.unformed() {
            Ty::Named(d, _) if self.p.defs[*d].kind == DefKind::Enum => Some(*d),
            _ => None,
        };
        let allowed = st.is_error() || enum_def.is_some() || st.is_integer() || matches!(st.prim(), Some(P::Char | P::String));
        if !allowed {
            let msg = format!("switch on {} is not allowed", self.show(&st));
            self.err(subject.span, "R-8.24", msg);
        }
        let base = self.flow.clone();
        let mut out = Flow::dead();
        let mut seen: Vec<String> = Vec::new();
        let mut has_default = false;
        let mut any_completes = false;
        for c in cases {
            if c.is_default && has_default {
                self.err(c.span, "R-8.24", "switch has more than one default case");
            }
            has_default |= c.is_default;
            self.flow = base.clone();
            self.push_scope();
            self.case_names.clear();
            let mut first_sig: Option<Vec<String>> = None;
            let mut sig_reported = false;
            for pat in &c.patterns {
                self.label_sig.clear();
                self.label_bad = false;
                let key = self.pattern(pat, &st, enum_def, c.span);
                if let Some(k) = key {
                    if seen.contains(&k) {
                        self.err(c.span, "R-8.24", format!("Case label {k} appears more than once"));
                    }
                    seen.push(k);
                }
                // R-8.24: jede Marke eines case bindet dieselben Namen mit denselben Typen
                let mut sig = std::mem::take(&mut self.label_sig);
                sig.sort();
                match &first_sig {
                    None => first_sig = Some(sig),
                    Some(f) if *f != sig && !self.label_bad && !sig_reported => {
                        self.err(c.span, "R-8.24", "All labels of a case must bind the same names with the same types");
                        sig_reported = true;
                    }
                    _ => {}
                }
                sig_reported |= self.label_bad;
            }
            // F-24 (R-8.24, R-5.17): Bindet der Zweig einen Borrow auf die Daten der Variante, ist der
            // Gegenstand bis zum Ende des Zweigs lesend geliehen, wie durch ref. Eine Bindung auf einen
            // Grundwert ist eine Kopie und leiht nichts.
            let lends = self.scopes.last().is_some_and(|s| s.iter().any(|l| matches!(l.kind, LocalKind::Bound(_)) && !matches!(l.ty.unformed(), Ty::Prim(_))));
            let bound: Vec<(LocalId, Ty, String)> = self.scopes.last().map_or(Vec::new(), |s| s.iter().map(|l| (l.id, l.ty.clone(), l.name.clone())).collect());
            for (id, ty, name) in bound {
                self.note_source(id, subject, &ty, true);
                if self.copied_binding(&ty, &name, &c.body) {
                    self.set_source(id, Source::Other);
                }
            }
            if lends {
                let depth = self.scopes.len();
                let ip = self.path_of(subject);
                match ip.place_below_as() {
                    Some(pl) => self.push_loan(pl, false, Until::Block(depth), "R-8.24"),
                    // ein Ergebnis ref T leiht den Empfänger schon für die ganze Anweisung (R-5.24)
                    None => {
                        let choice = matches!(ip.root, PathRoot::Choice(..));
                        let _ = self.read_base(&ip, depth);
                        if choice {
                            self.lend_sources(subject, Until::Block(depth), "R-8.24");
                        }
                    }
                }
            }
            self.frame().switches += 1;
            self.frame().jumps.push(Jump { is_loop: false, breaks: Vec::new(), continues: Vec::new(), clears: BTreeSet::new() });
            let mut completes = self.stmts(&c.body);
            let j = self.frame().jumps.pop().unwrap();
            // ein break verlässt den switch nur, wo es erreichbar ist (R-8.27)
            if j.breaks.iter().any(|b| !b.dead) {
                completes = true;
            }
            self.frame().switches -= 1;
            any_completes |= completes;
            out = out.join(&self.flow, "R-6.8", "R-5.15");
            for b in &j.breaks {
                out = out.join(b, "R-6.8", "R-5.15");
            }
            self.pop_scope();
        }
        let exhaustive = match enum_def {
            Some(d) => self.p.defs[d].variants.iter().all(|v| seen.contains(&v.name)),
            None => false,
        };
        if !has_default && !exhaustive && !st.is_error() {
            let msg = if enum_def.is_some() { "switch on an enum omits variants and has no default" } else { "switch requires a default case" };
            self.err(span, "R-8.24", msg);
        }
        if !(has_default || exhaustive) || cases.is_empty() {
            out = out.join(&base, "R-6.8", "R-5.15");
        }
        self.flow = out;
        if has_default || exhaustive {
            any_completes || cases.is_empty()
        } else {
            true
        }
    }

    /// Prüft eine Case-Marke und liefert ihren Schlüssel für die Prüfung auf Doppelte.
    fn pattern(&mut self, pat: &ast::Pattern, st: &Ty, enum_def: Option<DefId>, span: Span) -> Option<String> {
        match pat {
            ast::Pattern::Literal { negative, lit, .. } => {
                let lt = match lit {
                    // Der Wert muss in den Typ des switch passen (R-4.7).
                    ast::Literal::Int(_) if st.is_integer() => {
                        let _ = self.literal(lit, Some(st), span, *negative);
                        st.clone()
                    }
                    ast::Literal::Int(_) => Ty::Prim(P::I32),
                    ast::Literal::Char(_) => Ty::Prim(P::Char),
                    ast::Literal::Str(_) => Ty::Prim(P::String),
                    ast::Literal::Bool(_) => Ty::Prim(P::Bool),
                    ast::Literal::Float(_) => Ty::Prim(P::F64),
                    ast::Literal::Null => Ty::Null,
                };
                if !st.is_error() && !self.assignable(&lt, st) {
                    let msg = format!("The case label is incompatible with {}", self.show(st));
                    self.err(span, "R-8.24", msg);
                }
                Some(case_key(*negative, lit))
            }
            ast::Pattern::Name { name, bindings } => {
                let (variant, owner_ok) = match name {
                    ast::PatternName::Simple(id) => (id.name.clone(), true),
                    ast::PatternName::Static(sr) => {
                        let owner = match &sr.owner {
                            ast::StaticOwner::Named(tn) => {
                                let t = self.resolve_owner(&ast::Type { ownership: None, base: ast::BaseType::Named(tn.clone()), suffixes: vec![], span: sr.span });
                                match t {
                                    Ty::Named(d, _) => Some(d),
                                    _ => None,
                                }
                            }
                            _ => None,
                        };
                        (sr.member.name.clone(), owner.is_some() && owner == enum_def || enum_def.is_none())
                    }
                };
                if let Some(d) = enum_def {
                    let v = self.p.defs[d].variants.iter().find(|v| v.name == variant).cloned();
                    match v {
                        Some(v) if owner_ok => {
                            if let Some(bs) = bindings {
                                if bs.len() != v.fields.len() {
                                    self.err(bs[0].span, "R-8.24", format!("{} has {} payload fields", v.name, v.fields.len()));
                                    self.label_bad = true;
                                }
                                for (k, (b, f)) in bs.iter().zip(&v.fields).enumerate() {
                                    // derselbe Name zweimal in einer Marke: Beide Daten hätten einen Platz
                                    if bs[..k].iter().any(|o| o.name == b.name) {
                                        self.err(b.span, "R-8.24", format!("{} is bound twice in the label {}", b.name, v.name));
                                        self.label_bad = true;
                                        continue;
                                    }
                                    // eine weitere Marke desselben case bindet dieselbe Variable
                                    self.label_sig.push(format!("{}:{}", b.name, self.show(&f.ty)));
                                    if self.case_names.contains(&b.name) {
                                        continue;
                                    }
                                    self.case_names.push(b.name.clone());
                                    self.declare(b, f.ty.clone(), LocalKind::Bound(false));
                                }
                            }
                        }
                        _ => {
                            let msg = format!("{} is not a variant of {}", variant, self.p.defs[d].name);
                            let at = match name {
                                ast::PatternName::Simple(id) => id.span,
                                ast::PatternName::Static(sr) => sr.span,
                            };
                            self.err(at, "R-8.24", msg);
                            self.label_bad = true;
                        }
                    }
                    return Some(variant);
                }
                if st.is_error() {
                    return Some(variant);
                }
                // Konstante (lokal oder static const einer Klasse) mit Literal als Initialisierer
                let span = match name {
                    ast::PatternName::Simple(id) => id.span,
                    ast::PatternName::Static(sr) => sr.span,
                };
                if bindings.is_some() {
                    self.err(span, "R-8.24", "Only enum variants bind payload fields");
                    return Some(variant);
                }
                let found: Option<(Option<(bool, ast::Literal)>, Ty)> = match name {
                    ast::PatternName::Simple(id) => {
                        if let Some(l) = self.find_local(&id.name) {
                            if matches!(l.kind, LocalKind::Const) { Some((l.clit.clone(), l.ty.clone())) } else { None }
                        } else if let Some(this) = self.self_ty() {
                            match self.p.field_of(&this, &id.name) {
                                Some((f, _)) if f.is_static && f.is_const => Some((f.clit.clone(), f.ty.clone())),
                                _ => None,
                            }
                        } else {
                            None
                        }
                    }
                    ast::PatternName::Static(sr) => match &sr.owner {
                        ast::StaticOwner::Named(tn) => {
                            let t = self.resolve_owner(&ast::Type { ownership: None, base: ast::BaseType::Named(tn.clone()), suffixes: vec![], span: sr.span });
                            if t.is_error() {
                                return Some(variant);
                            }
                            match self.p.field_of(&t, &sr.member.name) {
                                Some((f, owner)) if f.is_static && f.is_const => {
                                    self.check_access(f.access, owner, sr.span);
                                    Some((f.clit.clone(), f.ty.clone()))
                                }
                                _ => None,
                            }
                        }
                        _ => None,
                    },
                };
                let Some((clit, cty)) = found else {
                    self.err(span, "R-8.24", format!("The case label {variant} is not a constant"));
                    return Some(variant);
                };
                let Some((neg, lit)) = clit else {
                    self.err(span, "R-8.24", format!("The case label {variant} requires a constant with a literal value"));
                    return Some(variant);
                };
                if !cty.is_error() && !self.assignable(&cty, st) {
                    let msg = format!("The case label is incompatible with {}", self.show(st));
                    self.err(span, "R-8.24", msg);
                    return Some(variant);
                }
                if self.quiet == 0 {
                    self.p.rt.case_consts.insert((self.ctx.file, span), (neg, lit.clone()));
                }
                Some(case_key(neg, &lit))
            }
        }
    }

    // ------------------------------------------------------------ Ausdrücke

    /// Prüft einen Ausdruck. Für einen Ort (Variable, Feld, Element) wird hier der
    /// lesende Zugriff gegen die Loans geprüft, einmal für den ganzen Ort.
    pub fn expr(&mut self, e: &ast::Expr, expected: Option<&Ty>) -> Ty {
        let is_place = matches!(e.kind, E::Name(_) | E::Member { .. } | E::Index { .. } | E::This | E::Paren(_));
        let saved = self.place_quiet;
        if !is_place {
            self.place_quiet = 0;
        } else if saved == 0 && !matches!(e.kind, E::Paren(_)) {
            if let Some(pl) = self.place_of(e) {
                self.access(&pl, false, e.span);
            }
        }
        let t = self.expr_inner(e, expected);
        self.place_quiet = saved;
        if self.quiet == 0 {
            let key = self.key(e);
            // null und der Aufruf einer Methode ohne Ergebnis sind Ausdrücke mit diesem Typ
            if !matches!(t, Ty::Null | Ty::Void) {
                self.p.note_type(self.ctx.file, e.span, &t);
            }
            self.p.rt.record_type(key, t.clone());
        }
        t
    }

    /// R-6.18: `left ?? right`
    fn coalesce(&mut self, e: &ast::Expr, left: &ast::Expr, right: &ast::Expr, expected: Option<&Ty>) -> Ty {
        let lt = self.expr(left, expected.map(|t| t.clone().nullable()).as_ref());
        let inner = if lt.is_error() {
            Ty::Error
        } else if lt == Ty::Null {
            self.err(left.span, "R-6.18", "null on the left of ?? has no type: the result is always the right operand");
            Ty::Error
        } else if self.declared_nullable(left, &lt) {
            Self::strip_null(&lt)
        } else {
            let msg = format!("The left operand of ?? must be nullable, got {}", self.show(&lt));
            self.err(left.span, "R-6.18", msg);
            lt.clone()
        };
        // b wird nur ausgewertet, wenn a null ist (R-6.18).
        let base = self.flow.clone();
        // Bei Zahlen ist T der Kontext von b, und b muss sich nach T umwandeln lassen (R-6.18).
        let numeric = inner.prim().is_some_and(is_numeric);
        let rt = self.expr(right, Some(if numeric { &inner } else { expected.unwrap_or(&inner) }));
        self.flow = base.join(&self.flow, "R-6.18", "R-5.15");
        if numeric && !rt.is_error() {
            if self.assignable(&rt, &inner) {
                return inner;
            }
            let nullable = inner.clone().nullable();
            if self.assignable(&rt, &nullable) {
                return nullable;
            }
            let msg = format!("The fallback of ?? has type {}, which is incompatible with {}", self.show(&rt), self.show(&inner));
            self.err(right.span, "R-6.18", msg);
            return Ty::Error;
        }
        if let Some(j) = self.join(&inner, &rt, right.span) {
            self.note_arms(e, &j, [(left, &lt), (right, &rt)]);
            return j;
        }
        let msg = format!("The fallback of ?? has type {}, which is incompatible with {}", self.show(&rt), self.show(&inner));
        self.err(right.span, "R-6.18", msg);
        Ty::Error
    }

    fn expr_inner(&mut self, e: &ast::Expr, expected: Option<&Ty>) -> Ty {
        let as_arg = std::mem::replace(&mut self.as_argument, false);
        match &e.kind {
            E::Literal(lit) => self.literal(lit, expected, e.span, false),
            E::Name(n) => self.name(n),
            E::This => {
                if self.ctx.is_static || self.ctx.class.is_none() {
                    self.err(e.span, "R-7.4", "Static methods have no this");
                    return Ty::Error;
                }
                if self.frames.iter().any(|f| f.own_lambda) {
                    self.err(e.span, "R-10.10", "An own lambda cannot capture this");
                    return Ty::Error;
                }
                if !std::mem::take(&mut self.ctor_field_recv) {
                    self.ctor_this(e.span);
                }
                self.self_ty().unwrap_or(Ty::Error)
            }
            E::Base => {
                self.err(e.span, "R-7.15", "base is allowed only before a method call");
                Ty::Error
            }
            E::Paren(x) => {
                self.as_argument = as_arg;
                self.expr(x, expected)
            }
            E::Tuple(items) => {
                // M50: auch aus einem nullbaren Ziel (T₁, …)?
                let exp: Vec<Option<Ty>> = match expected.map(|t| t.core()) {
                    Some(Ty::Tuple(ts)) if ts.len() == items.len() => ts.iter().cloned().map(Some).collect(),
                    _ => vec![None; items.len()],
                };
                let mut ts = Vec::new();
                for (x, et) in items.iter().zip(exp) {
                    let xt = self.expr(x, et.as_ref());
                    if !et.as_ref().is_some_and(|t| t.is_error()) && self.slice_stored(&xt, "an element of a tuple", x.span) {
                        ts.push(et.unwrap_or(Ty::Error));
                        continue;
                    }
                    if et.is_none() && self.no_value(&xt, x, "An element of a tuple") {
                        ts.push(Ty::Error);
                        continue;
                    }
                    // R-4.36: Ein Tupel besitzt seine Elemente.
                    self.consume(x, &xt, et.as_ref().unwrap_or(&xt), "R-5.3", &["R-4.36"]);
                    // R-4.35: das Literal übernimmt die Elementtypen aus dem Kontext
                    match et {
                        Some(et) if self.assignable(&xt, &et) => ts.push(et),
                        _ => ts.push(xt),
                    }
                }
                Ty::Tuple(ts)
            }
            E::Array(items) => self.array_literal(items, expected, e.span),
            E::New { ty, args } => {
                let t = self.resolve_owner(&ast::Type { ownership: None, base: ast::BaseType::Named(ty.clone()), suffixes: vec![], span: e.span });
                self.last_target = None;
                let r = self.new_object(&t, args, e.span, false);
                self.record_call(e);
                r
            }
            E::Cast { ty, expr } => self.cast(ty, expr, e.span),
            E::Copy(x) => {
                let t = self.expr(x, None);
                let t = self.non_null_operand(t, x, x.span);
                // Das Ziel eines weak kann schon freigegeben sein (R-4.41)
                if matches!(&t, Ty::Formed(Form::Weak, _)) {
                    self.err(e.span, "R-4.41", "Use lock() to access a weak reference");
                    return Ty::Error;
                }
                let whole = t.unformed().clone();
                let Some(no) = self.p.no_copy(&whole, &mut Vec::new()) else { return whole };
                let part = if no.part == whole { String::new() } else { format!(" (part of {})", self.show(&whole)) };
                self.err_also(e.span, no.rule, no.also, no.msg + &part);
                Ty::Error
            }
            E::Static(sr) => {
                self.last_target = None;
                let t = self.static_value(sr);
                self.record_call(e);
                t
            }
            E::Lambda { own, params, body } => {
                self.last_captures.clear();
                self.last_capture_moves.clear();
                let t = self.lambda(*own, params, body, expected, as_arg, e.span);
                self.record_lambda(e, *own);
                t
            }
            E::Unary { op, expr } => self.unary(*op, expr, expected, e.span),
            E::Binary { op, left, right } => self.binary(*op, left, right, expected, e.span),
            E::As { expr, ty } => {
                let st = self.expr(expr, None);
                let st = self.non_null_operand(st, expr, expr.span);
                let tt = self.resolve(ty);
                if st.is_error() || tt.is_error() {
                    return Ty::Error;
                }
                // R-4.23/b: C ist eine Klasse ohne shared und weak; die Form des Ergebnisses kommt von e
                if matches!(tt, Ty::Formed(Form::Shared | Form::Weak, _)) {
                    let msg = format!("as takes a class type without shared or weak ({}); the result of e as C is shared C? exactly when e is shared", self.show(&tt));
                    self.err(ty.span, "R-4.23", msg);
                    return Ty::Error;
                }
                let ok = match (st.core(), tt.unformed()) {
                    (s @ Ty::Named(..), t @ Ty::Named(td, _)) => {
                        self.p.defs[*td].kind != DefKind::Enum && s != t && self.p.upcasts(t, s)
                    }
                    _ => false,
                };
                if !ok || matches!(tt, Ty::Nullable(_)) {
                    let msg = format!("{} is not a subtype of {}", self.show(&tt), self.show(&st));
                    self.err(ty.span, "R-4.23", msg);
                    return Ty::Error;
                }
                // R-4.23: aus shared D wird shared C?
                if Self::is_shared(&st) {
                    Ty::Formed(Form::Shared, Box::new(tt)).nullable()
                } else {
                    tt.nullable()
                }
            }
            E::Coalesce { left, right } => self.coalesce(e, left, right, expected),
            E::Conditional { cond, then, otherwise } => {
                let (w, f) = self.cond(cond);
                let base = self.flow.clone();
                self.flow.narrow(&w);
                let a = self.expr(then, expected);
                let after_then = std::mem::replace(&mut self.flow, base);
                self.flow.narrow(&f);
                let b = self.expr(otherwise, expected);
                self.flow = after_then.join(&self.flow, "R-6.7", "R-5.15");
                match self.join(&a, &b, e.span) {
                    Some(t) => {
                        self.note_arms(e, &t, [(then, &a), (otherwise, &b)]);
                        t
                    }
                    None => {
                        let msg = format!("{} and {} have no common type", self.show(&a), self.show(&b));
                        self.err(e.span, "R-8.9", msg);
                        Ty::Error
                    }
                }
            }
            E::Member { object, name, safe, cont } => self.member(object, name, *safe, *cont, e.span),
            E::Call { callee, args, fmt } => {
                if let Some(mark) = fmt {
                    if mark != "$pad" && self.fmt_probe == 0 && self.placeholder_fails(e, mark, callee, args) {
                        return Ty::Error;
                    }
                }
                self.last_target = None;
                let t = self.call(callee, args, e.span);
                self.record_call(e);
                t
            }
            E::Index { object, index, cont } => {
                self.place_quiet += 1;
                let ot = self.expr(object, None);
                self.place_quiet -= 1;
                self.chain_link(object, *cont);
                let ot = self.receiver(ot, object, *cont, object.span);
                let saved = std::mem::replace(&mut self.place_quiet, 0);
                let it = self.before_place(object, &ot, *cont, "the index", |c| c.expr(index, Some(&Ty::Prim(P::I64))));
                self.place_quiet = saved;
                if !it.is_error() && !self.assignable(&it, &Ty::Prim(P::I64)) {
                    let msg = format!("An index must be an integer, got {}", self.show(&it));
                    self.err(index.span, "R-4.33", msg);
                }
                let t = match ot.unformed().core() {
                    Ty::Error => Ty::Error,
                    Ty::Prim(P::String) => Ty::Prim(P::Char),
                    Ty::Vector(t) | Ty::Array(t, _) | Ty::Slice(t) => (**t).clone(),
                    other => {
                        let msg = format!("{} does not support indexing", self.show(other));
                        self.err(e.span, "R-8.7", msg);
                        Ty::Error
                    }
                };
                self.linked(t, *cont)
            }
            E::Slice { object, from, to, cont } => {
                let ot = self.expr(object, None);
                self.chain_link(object, *cont);
                let ot = self.receiver(ot, object, *cont, object.span);
                self.before_place(object, &ot, *cont, "the bounds", |c| {
                    for b in [from, to].into_iter().flatten() {
                        let bt = c.expr(b, Some(&Ty::Prim(P::I64)));
                        if !bt.is_error() && !c.assignable(&bt, &Ty::Prim(P::I64)) {
                            if bt.is_integer() {
                                // wie beim Index (R-4.33): nur Typen mit impliziter Umwandlung nach i64
                                let msg = format!("Range bounds must convert to i64 implicitly; {} does not (use cast)", c.show(&bt));
                                c.err(b.span, "R-8.7", msg);
                            } else {
                                c.err(b.span, "R-8.7", "Range bounds must be integers");
                            }
                        }
                    }
                });
                // Der Slice leiht den Behälter (Kapitel 5, Abschnitt 7), sobald die Grenzen feststehen;
                // bis zum Ende der Anweisung oder, an eine lokale Variable gebunden, bis zum Blockende.
                self.lend_range(object);
                let t = match ot.unformed().core() {
                    Ty::Error => Ty::Error,
                    Ty::Vector(t) | Ty::Array(t, _) | Ty::Slice(t) => Ty::Slice(t.clone()),
                    other => {
                        let msg = format!("Ranges are not supported for {}", self.show(other));
                        self.err(e.span, "R-8.7", msg);
                        Ty::Error
                    }
                };
                self.linked(t, *cont)
            }
            E::PostInc(x) | E::PostDec(x) => self.inc_dec(x, e.span),
        }
    }

    fn literal(&mut self, lit: &ast::Literal, expected: Option<&Ty>, span: Span, negative: bool) -> Ty {
        let target = expected.map(|t| t.unformed().core().clone()).and_then(|t| t.prim());
        match lit {
            ast::Literal::Int(v) if target.is_some_and(is_float) => {
                // jede Länge; geprüft wird nur, ob der gerundete Wert endlich ist (R-4.7)
                let p = target.unwrap();
                if !int_decimal(v).is_some_and(|d| float_fits(&d, p)) {
                    let sign = if negative { "-" } else { "" };
                    self.err(span, "R-4.7", format!("{sign}{v} cannot be represented as a finite {}", prim_name(p)));
                }
                Ty::Prim(p)
            }
            ast::Literal::Int(v) => {
                let value = int_value(v).unwrap_or(0);
                let value = if negative { -value } else { value };
                let wanted = target.filter(|p| is_integer(*p));
                let p = wanted.unwrap_or(default_int(value));
                if int_fits(value, p) {
                    return Ty::Prim(p);
                }
                let sign = if negative { "-" } else { "" };
                let digits = int_decimal(v).unwrap_or_default();
                self.err(span, "R-4.7", format!("{sign}{digits} is outside the range of {}", prim_name(p)));
                if wanted.is_some() { Ty::Prim(p) } else { Ty::Error }
            }
            ast::Literal::Float(v) => match target {
                Some(p) if is_float(p) => {
                    if !float_fits(v, p) {
                        self.err(span, "R-4.7", format!("{v} cannot be represented as a finite {}", prim_name(p)));
                    }
                    Ty::Prim(p)
                }
                Some(p) if is_integer(p) => {
                    self.err(span, "R-4.7", format!(
                        "{v} is a floating-point literal and never takes the integer type {} (convert explicitly with cast<...>)", prim_name(p)));
                    Ty::Error
                }
                _ => Ty::Prim(P::F64),
            },
            ast::Literal::Str(_) => Ty::Prim(P::String),
            ast::Literal::Char(_) => Ty::Prim(P::Char),
            ast::Literal::Bool(_) => Ty::Prim(P::Bool),
            ast::Literal::Null => Ty::Null,
        }
    }

    fn array_literal(&mut self, items: &[ast::Expr], expected: Option<&Ty>, span: Span) -> Ty {
        let buffer = std::mem::take(&mut self.chain_buffer);
        let exp = expected.map(|t| t.unformed().clone());
        let el = match &exp {
            Some(Ty::Vector(t)) | Some(Ty::Array(t, _)) | Some(Ty::Slice(t)) => Some((**t).clone()),
            Some(Ty::Nullable(x)) => match x.unformed() {
                Ty::Vector(t) | Ty::Array(t, _) | Ty::Slice(t) => Some((**t).clone()),
                _ => None,
            },
            _ => None,
        };
        if let Some(Ty::Array(_, Some(n))) = &exp {
            if *n != items.len() as u64 {
                self.err(span, "R-4.32", format!("The array has {n} elements, but the literal has {}", items.len()));
            }
        }
        // R-4.32: Der Vektor besitzt seine Elemente; eine own-Variable wird verschoben (M43)
        match el {
            Some(t) => {
                for x in items {
                    let xt = self.expr(x, Some(&t));
                    // Ergebnis einer Kette, dessen Typ schon feststeht (toVector, groupBy; R-4.51)
                    if !buffer && matches!(&x.kind, E::Name(n) if n.name.starts_with('$')) && self.slice_stored(&xt, "the result of a chain", x.span) {
                        continue;
                    }
                    self.require(&xt, &t, x.span, Some(x));
                    self.consume(x, &xt, &t, "R-5.3", &["R-4.32"]);
                }
                match exp {
                    Some(Ty::Array(..)) => exp.unwrap(),
                    _ => Ty::Vector(Box::new(t)),
                }
            }
            None => {
                if items.is_empty() {
                    self.err(span, "R-4.32", "[] requires a type from context");
                    return Ty::Error;
                }
                let first = self.expr(&items[0], None);
                let result = matches!(&items[0].kind, E::Name(n) if n.name.starts_with('$'));
                let what = if result { "the result of a chain" } else { "an element of an array or vector" };
                let bad = self.no_value(&first, &items[0], "An element of an array or vector");
                if bad || !buffer && self.slice_stored(&first, what, items[0].span) {
                    for x in &items[1..] {
                        self.expr(x, None);
                    }
                    return Ty::Vector(Box::new(Ty::Error));
                }
                self.consume(&items[0], &first, &first, "R-5.3", &["R-4.32"]);
                for x in &items[1..] {
                    let xt = self.expr(x, Some(&first));
                    self.require(&xt, &first, x.span, Some(x));
                    self.consume(x, &xt, &first, "R-5.3", &["R-4.32"]);
                }
                Ty::Vector(Box::new(first))
            }
        }
    }

    fn name(&mut self, n: &ast::Ident) -> Ty {
        if let Some(l) = self.find_local(&n.name).cloned() {
            if !self.flow.dead {
                if self.flow.unassigned.remove(&l.id) {
                    self.err(n.span, "R-4.46", format!("{} is not assigned on every path", n.name));
                }
                if let Some(reason) = self.flow.moved.remove(&l.id) {
                    let mut also = vec![reason];
                    if self.call_moved.iter().any(|c| c.contains(&l.id)) {
                        also.push("R-5.10");
                    }
                    if matches!(l.ty.core(), Ty::Named(d, _) if self.p.defs[*d].kind == DefKind::Enum) {
                        also.push("R-4.29");
                    }
                    if l.kind == LocalKind::Catch {
                        also.push("R-9.8");
                    }
                    self.err_also(n.span, "R-5.3", also, format!("{} was moved and is no longer available", n.name));
                }
            }
            // Erfassung durch Lambdas (R-10.7 bis R-10.9)
            let frames = self.capturing_frames(l.id);
            if !frames.is_empty() {
                for f in frames.clone() {
                    if !self.frames[f].captures.contains(&l.id) {
                        self.frames[f].captures.push(l.id);
                    }
                }
                let by_own = frames.clone().any(|f| self.frames[f].own_lambda);
                // von einem kopierbaren Wert (R-5.26) erfasst das Lambda eine Kopie
                if by_own && (l.kind.is_borrow() || Self::is_slice_view(&l)) && !self.p.copyable(&l.ty) {
                    self.err(n.span, "R-10.9", format!("{} is borrowed and cannot be captured by value (use copy)", n.name));
                }
            }
            return self.local_type(&l);
        }
        if let Some(st) = self.self_ty() {
            if let Some((f, owner)) = self.p.field_of(&st, &n.name) {
                if !f.is_static && self.ctx.is_static {
                    self.err(n.span, "R-7.4", format!("{} is a field, and static methods have no this", n.name));
                    return Ty::Error;
                }
                if !f.is_static && self.frames.iter().any(|f| f.own_lambda) {
                    self.err(n.span, "R-10.10", "An own lambda cannot capture this");
                    return Ty::Error;
                }
                self.check_access(f.access, owner, n.span);
                self.ctor_read(&f, owner, n.span);
                return f.ty;
            }
        }
        let rule = if self.in_mixin() { "R-7.19" } else { "R-8.16" };
        self.err(n.span, rule, format!("{} is not defined here", n.name));
        Ty::Error
    }

    fn can_access(&self, access: Access, owner: DefId) -> bool {
        match access {
            Access::Public => true,
            Access::Private => self.ctx.class == Some(owner),
            Access::Protected => self.ctx.class.is_some_and(|c| self.p.is_subclass(c, owner)),
        }
    }

    fn check_access(&mut self, access: Access, owner: DefId, span: Span) {
        let ok = self.can_access(access, owner);
        if !ok {
            let name = self.p.defs[owner].name.clone();
            self.err(span, "R-7.2", format!("The member is not visible in {name}"));
        }
    }

    fn join(&self, a: &Ty, b: &Ty, _span: Span) -> Option<Ty> {
        // neben einer fehlerhaften Seite gilt die andere; null allein nennt keinen Typ (R-4.40)
        if a.is_error() || b.is_error() {
            let t = if a.is_error() { b } else { a };
            return Some(if *t == Ty::Null { Ty::Error } else { t.clone() });
        }
        if let (Some(x), Some(y)) = (a.prim(), b.prim()) {
            if is_numeric(x) && is_numeric(y) {
                return common_numeric(x, y).map(Ty::Prim);
            }
        }
        match (a, b) {
            (Ty::Null, t) | (t, Ty::Null) => return Some(t.clone().nullable()),
            _ => {}
        }
        let t = if self.assignable(a, b) {
            b.clone()
        } else if self.assignable(b, a) {
            a.clone()
        } else {
            return None;
        };
        // V-9: Ist eine Seite geteilt, ist es auch das Ganze, gleich in welcher Reihenfolge
        if (Self::is_shared(a) || Self::is_shared(b)) && !Self::is_shared(&t) && self.movable(&t) {
            let shared = Ty::Formed(Form::Shared, Box::new(Self::strip_null(&t)));
            return Some(if Self::nullable(&t) { shared.nullable() } else { shared });
        }
        Some(t)
    }

    fn cast(&mut self, ty: &ast::Type, x: &ast::Expr, span: Span) -> Ty {
        let target = self.resolve(ty);
        let src = self.expr(x, None);
        if src.is_error() || target.is_error() {
            return target;
        }
        let (s, t) = (src.unformed(), target.unformed());
        let is_plain_enum = |p: &Program, t: &Ty| match t {
            Ty::Named(d, _) => p.defs[*d].kind == DefKind::Enum && p.defs[*d].variants.iter().all(|v| v.fields.is_empty()),
            _ => false,
        };
        let ok = match (s.prim(), t.prim()) {
            (Some(P::Bool), _) | (_, Some(P::Bool)) => {
                self.err(span, "R-4.3", "No conversion is allowed between bool and other types");
                return Ty::Error;
            }
            (Some(a), Some(b)) if is_numeric(a) && is_numeric(b) => true,
            (Some(P::Char), Some(b)) | (Some(b), Some(P::Char)) if is_integer(b) => true,
            (Some(P::Byte), Some(P::Ui8)) | (Some(P::Ui8), Some(P::Byte)) => true,
            (Some(a), Some(b)) if a == b => true,
            (Some(a), None) if is_integer(a) => is_plain_enum(self.p, t),
            (None, Some(b)) if is_integer(b) => is_plain_enum(self.p, s),
            _ => false,
        };
        if !ok {
            let msg = format!("A cast from {} to {} is not supported", self.show(&src), self.show(&target));
            self.err(span, "R-4.8", msg);
            return Ty::Error;
        }
        target
    }

    fn inc_dec(&mut self, x: &ast::Expr, span: Span) -> Ty {
        // ++ und -- lesen das Ziel, bevor sie schreiben (R-4.46), auch in Klammern.
        let mut read = x;
        while let E::Paren(y) = &read.kind {
            read = y;
        }
        if let E::Name(n) = &read.kind {
            if self.find_local(&n.name).is_some() {
                self.name(n);
            }
        }
        let t = self.lvalue(x);
        let t = self.updated_type(t, x);
        if !t.is_error() && !t.is_integer() {
            let msg = format!("++ and -- require integers, got {}", self.show(&t));
            self.err(span, "R-8.8", msg);
            return Ty::Error;
        }
        if let Some(id) = self.local_id_of(x) {
            self.assigned(id, &t);
        }
        t
    }

    fn unary(&mut self, op: U, x: &ast::Expr, expected: Option<&Ty>, span: Span) -> Ty {
        match op {
            U::Not => {
                let t = self.expr(x, Some(&Ty::Prim(P::Bool)));
                let t = self.non_null_operand(t, x, x.span);
                if !t.is_error() && !t.is_bool() {
                    let msg = format!("! requires bool, got {}", self.show(&t));
                    self.err(span, "R-4.3", msg);
                }
                Ty::Prim(P::Bool)
            }
            U::Neg => {
                if let E::Literal(lit @ (ast::Literal::Int(_) | ast::Literal::Float(_))) = &x.kind {
                    let t = self.literal(lit, expected, span, true);
                    if let Some(p) = t.prim() {
                        if is_unsigned(p) {
                            self.err(span, "R-4.13", format!("Unary - cannot be applied to {}", prim_name(p)));
                        }
                    }
                    return t;
                }
                let t = self.expr(x, expected);
                let t = self.non_null_operand(t, x, x.span);
                match t.prim() {
                    _ if t.is_error() => Ty::Error,
                    Some(p) if is_unsigned(p) => {
                        self.err(span, "R-4.13", format!("Unary - cannot be applied to the unsigned type {}", prim_name(p)));
                        Ty::Error
                    }
                    Some(p) if is_numeric(p) => t,
                    _ => {
                        let msg = format!("- requires a number, got {}", self.show(&t));
                        self.err(span, "R-4.13", msg);
                        Ty::Error
                    }
                }
            }
            U::BitNot => {
                let t = self.expr(x, expected);
                let t = self.non_null_operand(t, x, x.span);
                if !t.is_error() && !t.is_integer() && t.prim() != Some(P::Byte) {
                    let msg = format!("~ requires an integer or byte, got {}", self.show(&t));
                    self.err(span, "R-4.16", msg);
                    return Ty::Error;
                }
                t
            }
            U::PreInc | U::PreDec => self.inc_dec(x, span),
        }
    }

    /// Typ von `a op b` für arithmetische Operatoren (R-4.4, R-4.5, R-4.12, R-4.13, R-4.20).
    fn arith(&mut self, op: B, a: &Ty, b: &Ty, span: Span) -> Ty {
        if a.is_error() || b.is_error() {
            return Ty::Error;
        }
        if op == B::Add && (a.is_string() || b.is_string()) {
            if a.is_string() && b.is_string() {
                return Ty::Prim(P::String);
            }
            self.err(span, "R-4.20", "+ concatenates two strings. Use toString() for numbers");
            return Ty::Error;
        }
        let (Some(x), Some(y)) = (a.prim(), b.prim()) else {
            let msg = format!("{} is not supported for {} and {}", op_str(op), self.show(a), self.show(b));
            self.err(span, "R-4.13", msg);
            return Ty::Error;
        };
        for p in [x, y] {
            let rule = match p {
                P::Byte => Some("R-4.5"),
                P::Char => Some("R-4.4"),
                P::Bool => Some("R-4.3"),
                P::String => Some("R-4.20"),
                _ => None,
            };
            if let Some(rule) = rule {
                self.err(span, rule, format!("Arithmetic is not supported for {}", prim_name(p)));
                return Ty::Error;
            }
        }
        match common_numeric(x, y) {
            Some(c) => Ty::Prim(c),
            None => {
                self.err(span, "R-4.12", format!("{} and {} have no common type. Use a cast", prim_name(x), prim_name(y)));
                Ty::Error
            }
        }
    }

    /// Ein Operand der Arithmetik, eines Vergleichs oder einer Dereferenzierung muss
    /// verengt sein (R-6.2, R-6.23). Liefert den Typ ohne `?`.
    fn non_null_operand(&mut self, t: Ty, e: &ast::Expr, span: Span) -> Ty {
        if t.is_error() || !Self::nullable(&t) || matches!(t, Ty::Null) {
            return t;
        }
        let mut also = Vec::new();
        let rule = if matches!(Self::strip_null(&t).unformed(), Ty::Prim(_)) {
            also.push("R-6.2");
            "R-6.23"
        } else {
            "R-6.2"
        };
        also.extend(self.null_reason(e));
        let msg = format!("{} has nullable type {} and has not been checked here", expr_text(e), self.show(&t));
        self.err_also(span, rule, also, msg);
        Self::strip_null(&t)
    }

    /// Prüft beide Operanden; ein Literal bekommt den Typ des anderen Operanden (R-4.7).
    /// `over`: das Mixin, über das ein Vergleich von Objekten läuft (R-4.24, V-13.7); leer bei den
    /// übrigen Operatoren
    fn operands(&mut self, l: &ast::Expr, r: &ast::Expr, over: &str) -> (Ty, Ty) {
        let (a, b) = self.operands_raw(l, r, over);
        if Self::unfit_operands(l, r, &a, &b) {
            return (Self::strip_null(&a), Self::strip_null(&b));
        }
        (self.non_null_operand(a, l, l.span), self.non_null_operand(b, r, r.span))
    }

    /// Rechnen `sum`, `min` oder `max` hier mit einem Element, das schon an der Operation gemeldet ist
    /// (R-13.112)? Dann hat ihre Hilfsvariable den Fehlertyp; `cur != cur` sucht ein NaN.
    fn unfit_operands(l: &ast::Expr, r: &ast::Expr, a: &Ty, b: &Ty) -> bool {
        let (E::Name(x), E::Name(y)) = (&l.kind, &r.kind) else { return false };
        x.name == y.name && x.name.starts_with("$seq") || x.name.starts_with("$seqo_") && a.is_error() || y.name.starts_with("$seqo_") && b.is_error()
    }

    fn operands_raw(&mut self, l: &ast::Expr, r: &ast::Expr, over: &str) -> (Ty, Ty) {
        // M50 (R-4.50): ein Tupel-Literal übernimmt die Elementtypen von der anderen Seite
        let lt_lit = matches!(l.kind, E::Tuple(_));
        let rt_lit = matches!(r.kind, E::Tuple(_));
        let ll = is_literal(l) || (lt_lit && !rt_lit);
        let rl = is_literal(r) || (rt_lit && !lt_lit);
        if ll && !rl && !lt_lit {
            let rt = self.expr(r, None);
            let ctx = if rt.is_numeric() { Some(rt.clone()) } else { None };
            return (self.expr(l, ctx.as_ref()), rt);
        }
        // R-8.2: Der linke Operand wird zuerst ausgewertet und deshalb zuerst geprüft; steht dort ein
        // Tupel-Literal, liefert eine Probe des rechten dessen Elementtypen.
        let left = if ll && !rl { Some(self.probe_arg(r)).filter(|t| matches!(t.core(), Ty::Tuple(_))) } else { None };
        let lt = self.expr(l, left.as_ref());
        let right = if !ll && rl && (lt.is_numeric() || (rt_lit && matches!(lt.core(), Ty::Tuple(_)))) { Some(lt.clone()) } else { self.compare_want(&lt, r, over) };
        // R-5.10: a == b ist a.equals(b) (R-4.24) und a < b ist a.compareTo(b) (R-13.7): Der linke
        // Operand ist wie ein Empfänger geliehen, solange der rechte ausgewertet wird. Ein
        // kopierbarer Wert steht schon fest.
        if !self.movable(lt.unformed().core()) {
            let rt = self.expr(r, right.as_ref());
            return (lt, rt);
        }
        let id = self.begin_call();
        self.lend_sources(l, Until::Call(id), "R-5.10");
        let rt = self.expr(r, right.as_ref());
        self.end_call(id);
        (lt, rt)
    }

    /// Operand von `&&` und `||`: Er hat den Typ `bool` (R-4.3).
    fn bool_operand(&mut self, op: B, x: &ast::Expr) {
        let t = self.expr(x, Some(&Ty::Prim(P::Bool)));
        if !t.is_error() && !t.is_bool() {
            let msg = format!("{} requires bool, got {}", op_str(op), self.show(&t));
            self.err(x.span, "R-4.3", msg);
        }
    }

    fn binary(&mut self, op: B, l: &ast::Expr, r: &ast::Expr, _expected: Option<&Ty>, span: Span) -> Ty {
        match op {
            B::And | B::Or => {
                // R-6.7: b läuft nur unter W(a) bzw. F(a); mit den Fakten `skip` läuft es nicht.
                self.bool_operand(op, l);
                let (wa, fa) = self.facts(l);
                let (run, skip) = if op == B::And { (wa, fa) } else { (fa, wa) };
                let base = self.flow.clone();
                self.flow.narrow(&run);
                // Grund für Meldungen in b; ein Fakt von vor der Bedingung gilt weiter (R-6.14).
                for v in &skip - &self.flow.nonnull {
                    self.flow.unnarrow(v, "R-6.7");
                }
                self.bool_operand(op, r);
                let (wb, fb) = self.facts(r);
                let after = std::mem::replace(&mut self.flow, Flow::dead());
                // R-6.6: Danach gilt, was auf jedem Weg gilt, der zu diesem Ergebnis führt. Was b
                // aufhebt, etwa mit take oder in einem Lambda, fehlt schon in `after`.
                let skipped = &base.nonnull | &skip;
                let (w, f) = (&after.nonnull | &wb, &after.nonnull | &fb);
                self.and_or = if op == B::And { (w, &skipped & &f) } else { (&skipped & &w, f) };
                self.flow = base.join(&after, "R-6.7", "R-5.15");
                for v in base.nonnull.union(&run).filter(|v| !after.nonnull.contains(v)) {
                    // Grund für spätere Meldungen: Die Verengung endete in b, nicht schon vorher.
                    if let Some(rule) = after.lost.get(v) {
                        self.flow.lost.insert(*v, rule);
                    }
                }
                Ty::Prim(P::Bool)
            }
            B::Add | B::Sub | B::Mul | B::Div | B::Rem => {
                let (a, b) = self.operands(l, r, "");
                self.arith(op, &a, &b, span)
            }
            B::Shl | B::Shr => {
                let a = self.expr(l, None);
                let a = self.non_null_operand(a, l, l.span);
                let b = self.expr(r, Some(&Ty::Prim(P::I32)));
                let b = self.non_null_operand(b, r, r.span);
                if a.is_error() || b.is_error() {
                    return Ty::Error;
                }
                if !(a.is_integer() || a.prim() == Some(P::Byte)) || !b.is_integer() {
                    self.err(span, "R-4.16", "Shift operators require integers");
                    return Ty::Error;
                }
                a
            }
            B::BitAnd | B::BitOr | B::BitXor => {
                let (a, b) = self.operands(l, r, "");
                if a.is_error() || b.is_error() {
                    return Ty::Error;
                }
                if a.prim() == Some(P::Byte) && b.prim() == Some(P::Byte) {
                    return a;
                }
                if a.is_integer() && b.is_integer() {
                    return match common_numeric(a.prim().unwrap(), b.prim().unwrap()) {
                        Some(c) => Ty::Prim(c),
                        None => {
                            self.err(span, "R-4.12", "No common type");
                            Ty::Error
                        }
                    };
                }
                let msg = format!("{} applies only to integers and byte, got {} and {}", op_str(op), self.show(&a), self.show(&b));
                self.err(span, "R-4.16", msg);
                Ty::Error
            }
            B::Lt | B::Gt | B::Le | B::Ge => {
                let (a, b) = self.operands(l, r, "cres.core.Comparable");
                self.compare(&a, &b, r, span);
                Ty::Prim(P::Bool)
            }
            B::Eq | B::Ne => {
                let with_null = is_null_lit(r) || is_null_lit(l);
                if with_null {
                    // R-6.3: Vergleich mit null nur für nullbare Werte
                    let (a, b) = (self.expr(l, None), self.expr(r, None));
                    let (other, oe) = if is_null_lit(r) { (&a, l) } else { (&b, r) };
                    if matches!(other, Ty::Null) {
                        self.err(span, "R-6.3", "null == null is always true");
                    } else if !other.is_error() && !self.declared_nullable(oe, other) {
                        let msg = format!("{} is non-nullable, so its comparison with null is constant", self.show(other));
                        self.err(span, "R-6.3", msg);
                    }
                    return Ty::Prim(P::Bool);
                }
                let (a, b) = self.operands(l, r, "cres.core.Equatable");
                // cur != cur aus min und max (NaN): Ein unpassendes Element ist schon an der
                // Operation gemeldet (R-13.112).
                let nan = matches!((&l.kind, &r.kind), (E::Name(x), E::Name(y)) if x.name == y.name && x.name.starts_with("$seq"));
                if !nan || a.is_numeric() || a.is_string() {
                    self.equality(&a, &b, r, span);
                }
                Ty::Prim(P::Bool)
            }
        }
    }

    /// R-4.24, V-13.7: Ein Wert vom Typ `x` (eine Klasse, ein Mixin oder ein Typ-Parameter) lässt sich
    /// über `Equatable<T>` bzw. `Comparable<T>` (`over`) vergleichen: alle diese `T`
    fn compare_types(&self, x: &Ty, over: &str) -> Vec<Ty> {
        let tops: Vec<Ty> = match x.unformed() {
            Ty::Param(p) => self.p.constraints_of(*p).iter().flat_map(|c| self.p.with_supertypes(c)).collect(),
            Ty::Named(..) => self.p.with_supertypes(x.unformed()),
            _ => Vec::new(),
        };
        let mut all: Vec<Ty> = Vec::new();
        for t in &tops {
            let Ty::Named(d, args) = t else { continue };
            let Some(u) = args.first().filter(|_| Some(*d) == self.p.std_def(over)).map(|a| a.unformed()) else { continue };
            if !all.contains(u) {
                all.push(u.clone());
            }
        }
        all
    }

    /// Welches `T` aus `all` nimmt den rechten Operanden an? Entschieden wird wie bei einem Aufruf
    /// von `equals` bzw. `compareTo` (R-7.17); `Err(true)`: mehrere passen gleich gut.
    fn compare_type(&mut self, all: &[Ty], y: &ArgShape, right: Option<&ast::Expr>) -> Result<Ty, bool> {
        let mut fits: Vec<(&Ty, u8)> = Vec::new();
        for t in all {
            let r = match right {
                Some(e) => self.rank_arg(e, y, t),
                None => self.rank(y, t),
            };
            fits.extend(r.map(|r| (t, r)));
        }
        let best = fits.iter().find(|(t, r)| {
            fits.iter().all(|(u, s)| u == t || r < s || (r == s && self.assignable(t, u) && !self.assignable(u, t)))
        });
        best.map(|(t, _)| (*t).clone()).ok_or(!fits.is_empty())
    }

    /// Der Typ, den ein Vergleich über `over` seinem rechten Operanden vorgibt, wie ein Aufruf seinem
    /// Argument (R-4.44); `None` bei anderen Operatoren und Typen
    fn compare_want(&mut self, l: &Ty, r: &ast::Expr, over: &str) -> Option<Ty> {
        if over.is_empty() {
            return None;
        }
        let all = self.compare_types(l.unformed().core(), over);
        if all.len() < 2 {
            return all.into_iter().next();
        }
        let y = self.shape_of(r);
        self.compare_type(&all, &y, Some(r)).ok()
    }

    fn compare(&mut self, a: &Ty, b: &Ty, right: &ast::Expr, span: Span) {
        if a.is_error() || b.is_error() {
            return;
        }
        if weak_inner(a).is_some() || weak_inner(b).is_some() {
            // Das Objekt kann schon freigegeben sein; verglichen wird, was lock() liefert
            self.err(span, "R-4.41", "Use lock() to access a weak reference");
            return;
        }
        if let (Some(x), Some(y)) = (a.prim(), b.prim()) {
            if is_numeric(x) && is_numeric(y) {
                if common_numeric(x, y).is_none() {
                    self.err(span, "R-4.12", format!("{} and {} have no common type", prim_name(x), prim_name(y)));
                }
                return;
            }
            if x == y && matches!(x, P::Char | P::Byte | P::String) {
                return;
            }
        }
        let all = self.compare_types(a.unformed().core(), "cres.core.Comparable");
        match self.compare_type(&all, &ArgShape::Ty(b.unformed().core().clone()), None) {
            Ok(t) => {
                self.store_of(right, t);
                return;
            }
            Err(true) => {
                self.err(span, "R-7.17", "The call to compareTo is ambiguous");
                return;
            }
            Err(false) => {}
        }
        if let Some(cmp) = self.p.std_def("cres.core.Comparable") {
            let m = Ty::Named(cmp, vec![b.unformed().clone()]);
            if self.p.satisfies(a.unformed(), &m) {
                return;
            }
        }
        let rule = if matches!(a.unformed(), Ty::Param(_)) {
            "R-4.42"
        } else if matches!(a.core(), Ty::Tuple(_)) || matches!(b.core(), Ty::Tuple(_)) {
            // M50 (R-4.50): < an Tupeln, deren Elemente Comparable erfüllen
            "R-4.50"
        } else {
            "R-4.17"
        };
        let msg = format!("{} and {} cannot be compared with <", self.show(a), self.show(b));
        self.err(span, rule, msg);
    }

    fn equality(&mut self, a: &Ty, b: &Ty, right: &ast::Expr, span: Span) {
        if a.is_error() || b.is_error() {
            return;
        }
        if matches!(a, Ty::Null) || matches!(b, Ty::Null) {
            return;
        }
        if weak_inner(a).is_some() || weak_inner(b).is_some() {
            self.err(span, "R-4.41", "Use lock() to access a weak reference");
            return;
        }
        let (x, y) = (a.unformed().core(), b.unformed().core());
        let all = self.compare_types(x, "cres.core.Equatable");
        let target = self.compare_type(&all, &ArgShape::Ty(y.clone()), None);
        let rule_msg: Option<(&'static str, String)> = match (x, y) {
            (Ty::Named(..) | Ty::Param(_), _) if target.is_ok() => {
                self.store_of(right, target.unwrap_or(Ty::Error));
                None
            }
            (Ty::Named(..) | Ty::Param(_), _) if target == Err(true) => Some(("R-7.17", "The call to equals is ambiguous".into())),
            (Ty::Prim(p), Ty::Prim(q)) if is_numeric(*p) && is_numeric(*q) => {
                if common_numeric(*p, *q).is_none() {
                    Some(("R-4.12", format!("{} and {} have no common type", prim_name(*p), prim_name(*q))))
                } else {
                    None
                }
            }
            (Ty::Prim(p), Ty::Prim(q)) if p == q => None,
            (Ty::Tuple(_), _) | (_, Ty::Tuple(_)) => {
                // M50 (R-4.50): == an Tupeln desselben Typs, deren Elemente es erlauben
                let ok = matches!(x, Ty::Tuple(_))
                    && x.unformed() == y.unformed()
                    && self.p.std_def("cres.core.Equatable").is_some_and(|eq| self.p.satisfies(x.unformed(), &Ty::Named(eq, vec![y.unformed().clone()])));
                if ok {
                    None
                } else {
                    let msg = format!("{} and {} cannot be compared with == (each element must satisfy Equatable)", self.show(a), self.show(b));
                    Some(("R-4.50", msg))
                }
            }
            (Ty::Func(..), _) | (_, Ty::Func(..)) => Some(("R-4.38", "Function types do not support ==".into())),
            (Ty::Vector(_) | Ty::Array(..) | Ty::Slice(_), _) => Some(("R-4.33", "Arrays do not support ==".into())),
            (Ty::Named(d, _), _) if self.p.defs[*d].kind == DefKind::Enum => {
                if self.p.defs[*d].variants.iter().any(|v| !v.fields.is_empty()) {
                    Some(("R-4.28", "Use switch to compare enums with payloads".into()))
                } else if x != y {
                    Some(("R-4.28", format!("{} and {} are different enums", self.show(x), self.show(y))))
                } else {
                    None
                }
            }
            (Ty::Param(_), _) => Some(("R-4.42", format!("== requires {} : Equatable", self.show(x)))),
            (Ty::Named(..), _) if !all.is_empty() => Some(("R-4.24", format!("{} and {} cannot be compared with ==", self.show(a), self.show(b)))),
            (Ty::Named(..), _) => Some(("R-4.24", format!("{} does not import Equatable", self.show(x)))),
            _ => Some(("R-4.17", format!("{} and {} cannot be compared", self.show(a), self.show(b)))),
        };
        if let Some((rule, msg)) = rule_msg {
            self.err(span, rule, msg);
        }
    }

    // ------------------------------------------------------------ Member

    /// Hat der Ausdruck einen nullbaren Typ? Für Variablen zählt der deklarierte Typ,
    /// auch wenn sie an dieser Stelle verengt sind (R-6.3, R-6.16, R-6.18).
    fn declared_nullable(&self, e: &ast::Expr, t: &Ty) -> bool {
        match &e.kind {
            E::Paren(x) => self.declared_nullable(x, t),
            E::Name(n) => match self.find_local(&n.name) {
                Some(l) => Self::nullable(&l.ty),
                None => Self::nullable(t),
            },
            _ => Self::nullable(t),
        }
    }

    /// Empfänger eines Zugriffs `x.f`, `x.m()` (R-6.2) bzw. `x?.f` (R-6.16): ohne `?`.
    fn receiver(&mut self, ot: Ty, object: &ast::Expr, safe: bool, span: Span) -> Ty {
        if ot.is_error() {
            return ot;
        }
        if safe {
            if !self.declared_nullable(object, &ot) {
                let msg = format!("?. cannot be used on the non-nullable value {}", self.show(&ot));
                self.err(span, "R-6.16", msg);
            }
            return Self::strip_null(&ot);
        }
        self.non_null_operand(ot, object, object.span)
    }

    fn member(&mut self, object: &ast::Expr, name: &ast::Ident, safe: bool, cont: bool, span: Span) -> Ty {
        // R-7.7: this.f im Konstruktor ist ein Zugriff auf das Feld, keine andere Verwendung von this
        let building = !self.ctor_fields.is_empty() || self.ctor_stage != CtorStage::Free;
        let own_field = if building && matches!(unparen(object).kind, E::This) { self.self_ty().and_then(|st| self.p.field_of(&st, &name.name)) } else { None };
        self.ctor_field_recv = own_field.is_some();
        self.place_quiet += 1;
        let ot = self.expr(object, None);
        self.place_quiet -= 1;
        self.ctor_field_recv = false;
        if let Some((f, owner)) = own_field {
            self.ctor_read(&f, owner, span);
        }
        self.chain_link(object, cont);
        let ot = self.receiver(ot, object, safe, span);
        // M50 (R-4.49): $i an einem Entry nur aus der Umschreibung (Empfänger mit $-Namen)
        let gen = matches!(&object.kind, E::Name(n) if n.name.starts_with('$'));
        let t = self.field_type(&ot, name, gen, span);
        self.linked(t, safe)
    }

    /// Typ eines Glieds, das ohne `?.` den Typ `t` hätte: Hinter einem `?.` ist er nullbar (R-6.17)
    fn linked(&mut self, t: Ty, safe: bool) -> Ty {
        if !safe {
            return t;
        }
        self.safe_inner = Some(t.clone());
        t.nullable()
    }

    /// Fortsetzung einer `?.`-Kette (R-6.16, R-6.17): Ohne das `?` der Kette hätte das vorige Glied
    /// den Typ `safe_inner`; ist der selbst nullbar, verlangt auch dieses Glied `?.`.
    fn chain_link(&mut self, object: &ast::Expr, cont: bool) {
        let Some(inner) = self.safe_inner.clone() else { return };
        if !cont || !matches!(inner, Ty::Nullable(_)) {
            return;
        }
        let msg = format!("{} has nullable type {} and has not been checked here", expr_text(object), self.show(&inner));
        self.err_also(object.span, "R-6.2", vec!["R-6.17"], msg);
    }

    fn field_type(&mut self, ot: &Ty, name: &ast::Ident, gen: bool, span: Span) -> Ty {
        let core = ot.unformed().core().clone();
        if ot.is_error() {
            return Ty::Error;
        }
        if weak_inner(ot).is_some() {
            self.err(span, "R-4.41", "Use lock() to access a weak reference");
            return Ty::Error;
        }
        match (&core, name.name.as_str()) {
            (Ty::Prim(P::String), "length" | "byteLength") => return Ty::Prim(P::I64),
            (Ty::Vector(_) | Ty::Array(..) | Ty::Slice(_), "length") => return Ty::Prim(P::I64),
            _ => {}
        }
        // M49 (R-4.35): $i ist das i-te Element eines Tupels, aus der Umschreibung bei einem
        // Entry<K, V> auch key bzw. value; M50 (R-4.49): geschrieben als t.i
        if let Some(num) = name.name.strip_prefix('$').filter(|x| !x.is_empty()) {
            // nur Ziffern, ohne führende Null (R-4.49)
            let plain = num.bytes().all(|b| b.is_ascii_digit()) && (num.len() == 1 || !num.starts_with('0'));
            let idx = num.parse::<usize>().ok().filter(|i| name.name.len() <= 4 && i.to_string() == num);
            if let Some(i) = idx {
                match &core {
                    Ty::Tuple(ts) if i < ts.len() => return ts[i].clone(),
                    Ty::Named(d, _) if gen && i < 2 && self.p.std_def("cres.collections.Entry") == Some(*d) => {
                        if let Some((f, _)) = self.p.field_of(&core, if i == 0 { "key" } else { "value" }) {
                            return f.ty;
                        }
                    }
                    _ => {}
                }
            }
            let msg = match &core {
                _ if !plain => format!("The element number {num} must be written without a leading zero and without _"),
                Ty::Tuple(ts) => format!("{} has no element {num} (elements 0 to {})", self.show(&core), ts.len() - 1),
                _ => format!("Only tuples have an element access .{num}, not {}", self.show(&core)),
            };
            self.err(name.span, "R-4.49", msg);
            return Ty::Error;
        }
        if let Ty::Named(..) = core {
            if let Some((f, owner)) = self.p.field_of(&core, &name.name) {
                if f.is_static {
                    self.err(span, "R-7.27", format!("{} is static and requires ::", name.name));
                }
                self.check_access(f.access, owner, name.span);
                return f.ty;
            }
        }
        let rule = self.unknown_member_rule(&core);
        let msg = format!("{} has no field {}", self.show(&core), name.name);
        self.err(name.span, rule, msg);
        Ty::Error
    }

    fn unknown_member_rule(&self, t: &Ty) -> &'static str {
        match t {
            Ty::Named(d, _) if self.p.defs[*d].kind == DefKind::Mixin => "R-7.22",
            Ty::Param(_) => "R-7.24",
            _ => "R-7.1",
        }
    }

    // ------------------------------------------------------------ Aufrufe

    /// Platzhalter eines Interpolationsliterals (M44): `e` ist der Aufruf, der den Wert in Text
    /// wandelt (`fmt` = `"$fmt"` bzw. `"$fmt:Angabe"`). Meldet einen Wert, der nicht in Text
    /// gewandelt werden kann (R-8.29), und eine Formatangabe, die nicht stimmt oder nicht zum Typ
    /// passt (R-13.115); `true`, wenn gemeldet wurde.
    fn placeholder_fails(&mut self, e: &ast::Expr, mark: &str, callee: &ast::Expr, args: &[ast::Arg]) -> bool {
        let x = match &callee.kind {
            E::Member { object, .. } => &**object,
            _ => &args[0].expr,
        };
        let xt = self.probe_arg(x);
        if xt.is_error() {
            return false;
        }
        if matches!(xt.unformed(), Ty::Nullable(_) | Ty::Null) {
            let msg = format!("A placeholder cannot take a value of type {}; check it for null first or use ??", self.show(&xt));
            self.err(x.span, "R-8.29", msg);
            self.expr(x, None);
            return true;
        }
        if let Some(spec) = mark.strip_prefix("$fmt:") {
            let fs = cres_syntax::interp::FormatSpec::parse(spec);
            let core = xt.core().clone();
            let (num, integer) = (core.is_numeric(), core.is_integer());
            let shown = self.show(&xt);
            let problem = if !fs.valid {
                format!("Invalid format specifier '{spec}'")
            } else if fs.dot && (!num || integer) {
                format!("The format specifier '.{}' requires a floating-point value, found {shown}", fs.digits)
            } else if fs.hex && !integer {
                format!("The format specifier 'x' requires an integer value, found {shown}")
            } else if fs.plus && !num {
                format!("The format specifier '+' requires a number, found {shown}")
            } else if fs.zero && !num {
                format!("The format specifier '0' requires a number, found {shown}")
            } else {
                String::new()
            };
            if !problem.is_empty() {
                self.err(e.span, "R-13.115", problem);
                self.expr(x, None);
                return true;
            }
        }
        let (vt, _) = self.remembered(e, None, Context::Placeholder);
        if vt.is_error() || !vt.core().is_string() {
            let msg = format!("{} cannot be used in a placeholder: it has no public toString() without parameters that returns string", self.show(&xt));
            self.err(x.span, "R-8.29", msg);
            self.expr(x, None);
            return true;
        }
        // Ein Platzhalter liest seinen Wert nur
        let core = xt.unformed().core().clone();
        if matches!(core, Ty::Named(..)) && self.p.methods_of(&core, "toString").iter().any(|m| m.params.is_empty() && m.mut_this) {
            let msg = format!("{} cannot be used in a placeholder: its toString() is declared mut, but a placeholder only reads the value", self.show(&xt));
            self.err(x.span, "R-8.29", msg);
            self.expr(x, None);
            return true;
        }
        false
    }

    fn call(&mut self, callee: &ast::Expr, args: &[ast::Arg], span: Span) -> Ty {
        self.last_call = None;
        self.call_depth += 1;
        let (t, facts) = self.call_inner(callee, args, span);
        self.call_depth -= 1;
        if self.ref_ret_depth != Some(self.call_depth + 1) {
            // Dieser Aufruf gibt keinen Borrow zurück: der Eintrag eines inneren Aufrufs an
            // derselben Stelle (Empfänger der Kette) gilt nicht für ihn.
            self.ref_calls.remove(&span);
        }
        self.ref_ret_depth = None;
        self.last_call = Some(facts);
        t
    }

    fn call_inner(&mut self, callee: &ast::Expr, args: &[ast::Arg], span: Span) -> (Ty, CallFacts) {
        let plain = CallFacts { nodiscard: false, func_value: false, never_returns: false };
        match &callee.kind {
            E::Name(n) => {
                if n.name == "$fail" {
                    // aus der Umschreibung einer Kette: stets die eingebaute Funktion
                    self.last_target = Some(Target::Builtin("fail".into()));
                    return self.builtin_function("fail", args, span).unwrap_or((Ty::Error, plain));
                }
                if self.find_local(&n.name).is_some() {
                    let t = self.expr(callee, None);
                    let t = self.non_null_operand(t, callee, callee.span);
                    return (self.call_value(&t, callee, args, callee.span), CallFacts { func_value: true, ..plain });
                }
                let own_method = self.self_ty().is_some_and(|st| !self.p.methods_of(&st, &n.name).is_empty());
                if !own_method {
                    if let Some(r) = self.builtin_function(&n.name, args, span) {
                        self.last_target = Some(Target::Builtin(n.name.clone()));
                        return r;
                    }
                }
                let Some(st) = self.self_ty() else {
                    self.err(n.span, "R-8.16", format!("{} is not defined here", n.name));
                    return (Ty::Error, plain);
                };
                let cands = self.p.methods_of(&st, &n.name);
                if cands.is_empty() {
                    if self.p.field_of(&st, &n.name).is_some() {
                        let t = self.expr(callee, None);
                        let t = self.non_null_operand(t, callee, callee.span);
                        return (self.call_value(&t, callee, args, callee.span), CallFacts { func_value: true, ..plain });
                    }
                    let rule = if self.in_mixin() { "R-7.19" } else { "R-8.16" };
                    self.err(n.span, rule, format!("{} is not defined here", n.name));
                    return (Ty::Error, plain);
                }
                if cands.iter().any(|m| !m.is_static) {
                    self.ctor_this(n.span);
                }
                self.pending_recv = Some(Place::var(THIS));
                let r = self.invoke(cands, args, span, Receiver::This, &n.name);
                // M63: eine statische Methode der eigenen Klasse oder einer Oberklasse
                self.note_class_args(&st);
                r
            }
            E::Member { object, name, safe, cont } => {
                if let E::Base = object.kind {
                    let base = self.ctx.class.and_then(|d| self.p.defs[d].base.clone());
                    if self.ctx.is_static || base.is_none() {
                        self.err(callee.span, "R-7.15", "base.m() is allowed only in methods of a subclass");
                        return (Ty::Error, plain);
                    }
                    let cands = self.p.methods_of(&base.unwrap(), &name.name);
                    self.ctor_this(callee.span);
                    self.pending_recv = Some(Place::var(THIS));
                    let r = self.invoke(cands, args, span, Receiver::This, &name.name);
                    self.exact_target(callee.span);
                    return r;
                }
                let mark = self.loans.len();
                let recv = callee_id(object);
                if recv != 0 {
                    let mutable = args.iter().any(|a| a.borrow_mut);
                    self.links.push(Link { recv, callee: callee.id, name: name.name.clone(), span: name.span, args: args.len(), mutable });
                }
                let ot = self.expr(object, None);
                if recv != 0 {
                    self.links.pop();
                }
                if ot.is_error() {
                    for a in args {
                        self.probe(|c| c.expr(&a.expr, None));
                    }
                    return (Ty::Error, plain);
                }
                self.chain_link(object, *cont);
                let ot = self.receiver(ot, object, *safe, callee.span);
                // R-6.16: Bei null wird der Rest der Kette übersprungen, auch die Argumente.
                let base = if *safe || *cont { Some(self.flow.clone()) } else { None };
                self.pending_recv = self.place_of(object);
                // Ein Empfänger, der kein Ort ist: sein Schreibrecht steht vor dem Aufruf fest
                // (alle Aufrufe einer Kette haben dieselbe Stelle), gebraucht wird es nur bei mut
                let value_recv = self.pending_recv.is_none();
                let root_ref = if value_recv { self.ref_bits_of(&self.path_of(object)) } else { None };
                // b ? x : y, x ?? y und ein Pfad hinter as: geliehen sind die Orte, von denen der Wert
                // kommen kann
                let sources = if value_recv { self.sources(object, false) } else { Vec::new() };
                if value_recv {
                    self.last_chosen = None;
                }
                self.recv_sources = sources.clone();
                self.seqz_recv = matches!(&object.kind, ast::ExprKind::Name(n) if n.name.starts_with("$seqz") || n.name.starts_with("$seqk"));
                let (t, facts) = self.method_call(&ot, name, callee, args, span);
                self.seqz_recv = false;
                self.pending_recv = None;
                self.recv_sources = Vec::new();
                if value_recv && !root_ref.is_some_and(|r| r.bindable) && !self.path_of(object).named_root() {
                    if let Some(r) = self.ref_calls.get_mut(&span) {
                        r.bindable = false;
                    }
                }
                if value_recv && self.last_chosen.as_ref().is_some_and(|m| m.mut_this && !m.is_static) {
                    let op = self.path_of(object);
                    self.writable_path(object, &op, root_ref, span, "R-5.10", WriteVia::Borrow, false);
                    self.lend_below(object, mark, span, None);
                }
                // R-5.24: Auch hier gilt eine Borrow-Rückgabe als Loan auf den Empfänger.
                if value_recv {
                    if let Some((Ret::Ref(_, m), mut_this)) = self.last_chosen.as_ref().filter(|m| !m.is_static).map(|m| (m.ret.clone(), m.mut_this)) {
                        let sd = self.stmt_depth;
                        for pl in sources {
                            self.push_loan(pl, m || mut_this, Until::Stmt(sd), "R-5.24");
                        }
                    }
                }
                if let Some(b) = base {
                    self.flow = b.join(&self.flow, "R-6.16", "R-5.15");
                }
                (self.linked(t, *safe), facts)
            }
            // p?.fs[0](x): Element eines Vektors von Funktionswerten hinter ?.; der Aufruf gehört zur Kette
            E::Index { cont: true, .. } => {
                let t = self.expr(callee, None);
                self.chain_link(callee, true);
                let t = self.receiver(t, callee, true, callee.span);
                let base = self.flow.clone();
                let t = self.call_value(&t, callee, args, callee.span);
                self.flow = base.join(&self.flow, "R-6.16", "R-5.15");
                (self.linked(t, true), CallFacts { func_value: true, ..plain })
            }
            E::Static(sr) => self.static_call(callee, sr, args, span),
            E::Paren(inner) if matches!(inner.kind, E::Lambda { .. }) => {
                let E::Lambda { own, params, body } = &inner.kind else { unreachable!() };
                let ps: Vec<PInfo> = params.iter().map(|p| self.param_info(p)).collect();
                // wie der Aufruf eines Funktionswerts (R-5.9); die Argumente sind geliehen,
                // solange der Rumpf läuft
                let m = Self::func_value_method(ps.clone());
                let id = self.begin_call();
                self.check_args(&m, args, id);
                if args.len() != ps.len() {
                    self.err(span, "R-10.17", "Wrong number of arguments");
                }
                let t = self.lambda_body(*own, &ps, body, None, inner.span);
                self.end_call(id);
                // Der Aufruf geht an self.expr vorbei: Das Lambda braucht trotzdem seine Erfassungen
                // und seinen Typ (Umwandlung des Ergebnisses)
                self.record_lambda(inner, *own);
                if self.quiet == 0 {
                    let ty = Ty::Func(ps.into_iter().map(|p| FParam { ty: p.ty, mode: p.mode }).collect(), Box::new(t.clone()));
                    let key = self.key(inner);
                    self.p.rt.record_type(key, ty.clone());
                    // Der Aufruf liest den Typ der Klammer (welcher Parameter seinen Wert übernimmt)
                    let key = self.key(callee);
                    self.p.rt.record_type(key, ty);
                }
                // Das Lambda um eine Kette mit Endoperation steht nicht im Quelltext: kein Funktionswert (R-8.13)
                (t, CallFacts { func_value: inner.span.col < SPAN_SYNTH, ..plain })
            }
            _ => {
                let t = self.expr(callee, None);
                let t = self.non_null_operand(t, callee, callee.span);
                (self.call_value(&t, callee, args, callee.span), CallFacts { func_value: true, ..plain })
            }
        }
    }

    /// Die Parameter eines Funktionswerts als Methode, für die Prüfung der Argumente.
    fn func_value_method(params: Vec<PInfo>) -> MethodInfo {
        MethodInfo {
            name: String::new(),
            owner: usize::MAX,
            params,
            ret: Ret::Void,
            tparams: Vec::new(),
            targs: Vec::new(),
            is_static: true,
            modifier: None,
            nodiscard: false,
            mut_this: false,
            access: Access::Public,
            has_body: true,
            span: Span::default(),
            ast: (0, 0, 0),
            wparams: Vec::new(),
            wcons: Vec::new(),
            wargs: Vec::new(),
            via: None,
        }
    }

    /// Aufruf eines Funktionswerts (R-10.17): Er ist während des Aufrufs geliehen wie ein Empfänger
    /// (R-5.10), schon solange die Argumente ausgewertet werden.
    fn call_value(&mut self, t: &Ty, callee: &ast::Expr, args: &[ast::Arg], span: Span) -> Ty {
        match t.unformed().core() {
            Ty::Error => {
                for a in args {
                    self.expr(&a.expr, None);
                }
                Ty::Error
            }
            Ty::Func(ps, r) => {
                if ps.len() != args.len() {
                    self.err(span, "R-10.17", format!("The function expects {} arguments", ps.len()));
                }
                let m = Self::func_value_method(ps.iter().enumerate().map(|(i, p)| PInfo { name: format!("p{i}"), ty: p.ty.clone(), mode: p.mode, open: false }).collect());
                let id = self.begin_call();
                self.lend_sources(callee, Until::Call(id), "R-5.10");
                self.check_args(&m, args, id);
                self.end_call(id);
                self.last_target = Some(Target::FuncValue);
                (**r).clone()
            }
            other => {
                let msg = format!("{} is not a function", self.show(other));
                self.err(span, "R-10.17", msg);
                Ty::Error
            }
        }
    }

    fn param_info(&mut self, p: &ast::Param) -> PInfo {
        let ty = self.resolve(&p.ty);
        let mode = if p.mutable {
            Mode::Mut
        } else if p.ty.ownership == Some(ast::Ownership::Own) {
            Mode::Own
        } else {
            Mode::Read
        };
        PInfo { name: p.name.name.clone(), ty, mode, open: false }
    }

    /// Beginnt `x.seq()` an diesem Typ keine Kette (R-13.109, M41)?
    fn has_own_seq(&mut self, t: &Ty) -> bool {
        self.has_own_start(t, "seq", 0)
    }

    /// Hat der Typ ein eigenes `name` für `n` Argumente: eine Methode (deklariert oder geerbt, bei
    /// einem Typ-Parameter aus einer Schranke) oder ein Feld mit einem Funktionstyp?
    fn has_own_start(&mut self, t: &Ty, name: &str, n: usize) -> bool {
        let core = Self::strip_null(t).unformed().core().clone();
        let ms: Vec<MethodInfo> = match &core {
            Ty::Named(..) => self.p.methods_of(&core, name),
            Ty::Param(p) => {
                let cons = self.p.constraints_of(*p);
                cons.iter().flat_map(|c| self.p.methods_of(c, name)).collect()
            }
            _ => Vec::new(),
        };
        if ms.iter().any(|m| m.params.len() == n) {
            return true;
        }
        let field = if matches!(core, Ty::Named(..)) { self.p.field_of(&core, name) } else { None };
        field.is_some_and(|(f, _)| matches!(Self::strip_null(&f.ty).unformed().core(), Ty::Func(ps, _) if ps.len() == n))
    }

    /// Wird `Seq` hier zu `cres.core.Seq` aufgelöst (R-13.109, M41)?
    fn seq_is_core(&mut self, at: Span) -> bool {
        let tn = ast::TypeName { name: ast::QualifiedName { parts: vec![ast::Ident { name: "Seq".into(), span: at }] }, args: Vec::new() };
        self.quiet += 1;
        let t = self.resolve_owner(&ast::Type { ownership: None, base: ast::BaseType::Named(tn), suffixes: vec![], span: at });
        self.quiet -= 1;
        matches!(t, Ty::Named(d, _) if self.p.defs[d].package == "cres.core" && self.p.defs[d].name == "Seq")
    }

    /// M45: Quelle rechts von zip (`$seqzN`, Umschreibung): ihre Art geht an den Abgleich der
    /// Ketten (`v`/`p` Vektor, Abschnitt oder Array mit bzw. ohne Grundtyp als Element, `g` string,
    /// `c` Cursor nach R-13.9). Eine Quelle, die sich nicht durchlaufen lässt, ist ein Fehler an
    /// der Stelle von zip (R-13.117); false: der Typ gilt dann als fehlerhaft.
    fn zip_source(&mut self, name: &ast::Ident, t: &Ty) -> bool {
        let kind = match t.unformed() {
            Ty::Error => return true,
            Ty::Vector(e) | Ty::Array(e, _) | Ty::Slice(e) => Some(if matches!(e.unformed(), Ty::Prim(_)) { 'p' } else { 'v' }),
            Ty::Prim(P::String) => Some('g'),
            other @ Ty::Named(..) => {
                let it = self.p.std_def("cres.core.Iterable");
                let found = it.is_some_and(|it| std::iter::once(other.clone()).chain(self.p.supertypes(other)).any(|s| matches!(s, Ty::Named(d, _) if d == it)));
                found.then_some('c')
            }
            _ => None,
        };
        match kind {
            Some(k) => {
                if self.p.chain_signals.is_some() {
                    self.chain_signal(k, name.span);
                }
                true
            }
            None => {
                let msg = format!("zip needs a source that can be iterated, not {}", self.show(t));
                self.err(name.span, "R-13.117", msg);
                false
            }
        }
    }

    /// M47: Quelle von seqFrom (`$seqkN`, Umschreibung): eine eigene Methode `seqFrom(k)` macht
    /// den Aufruf zu keiner Kette (Rückmeldung `s`); sonst braucht sie `SortedIterable` (R-13.125)
    fn seek_source(&mut self, name: &ast::Ident, t: &Ty) -> bool {
        let u = Self::strip_null(t).unformed().clone();
        if u.is_error() {
            return true;
        }
        if self.has_own_seq_from(&u) {
            if self.p.chain_signals.is_some() {
                self.chain_signal('s', name.span);
            }
            return false;
        }
        if let Some(si) = self.p.std_def("cres.core.SortedIterable") {
            let all: Vec<Ty> = match &u {
                Ty::Param(p) => {
                    let cons = self.p.constraints_of(*p);
                    cons.iter().flat_map(|c| std::iter::once(c.clone()).chain(self.p.supertypes(c))).collect()
                }
                other => std::iter::once(other.clone()).chain(self.p.supertypes(other)).collect(),
            };
            if all.iter().any(|s| matches!(s, Ty::Named(d, _) if *d == si)) {
                return true;
            }
        }
        let msg = format!("seqFrom needs a source with SortedIterable, not {}", self.show(t));
        self.err(name.span, "R-13.125", msg);
        false
    }

    /// Beginnt `x.seqFrom(k)` an diesem Typ keine Kette (M47)?
    fn has_own_seq_from(&mut self, t: &Ty) -> bool {
        self.has_own_start(t, "seqFrom", 1)
    }

    /// R-13.111: Der Vergleich von `sortedWith` darf Typen nehmen, in die sich das Element umwandeln lässt.
    /// Einen Puffer eigener Werte (`$seqv`) sortiert die Umschreibung mit `sortBy`, das genau den Typ des
    /// Elements verlangt; auf die Rückmeldung `w` ruft sie den Vergleich `f` stattdessen je Paar auf.
    fn order_types(&mut self, callee: &ast::Expr, buffer: &Ty, f: &ast::Expr, at: Span) {
        let (E::Member { object, .. }, Ty::Vector(e)) = (&callee.kind, buffer) else { return };
        if !matches!(&object.kind, E::Name(n) if n.name.starts_with("$seqv")) {
            return;
        }
        let ps: Vec<(Ty, Mode)> = match self.shape_of(f) {
            ArgShape::Lambda(ps, _) => ps.into_iter().map(|p| (p.ty, p.mode)).collect(),
            ArgShape::Ty(t) => match t.unformed() {
                Ty::Func(ps, _) => ps.iter().map(|p| (p.ty.clone(), p.mode)).collect(),
                _ => return,
            },
            _ => return,
        };
        if ps.len() == 2 && ps.iter().any(|(t, _)| *t != **e) && ps.iter().all(|(t, m)| *m == Mode::Read && self.assignable(e, t)) {
            self.chain_signal('w', at);
        }
    }

    /// Rückmeldung an den Abgleich der Ketten (M41, `settle_chains`); at ist die Stelle eines
    /// erzeugten Bezeichners, die die Umschreibung auf den Anfang der Kette gesetzt hat
    fn chain_signal(&mut self, kind: char, at: Span) {
        let f = self.ctx.file;
        if let Some(v) = &mut self.p.chain_signals {
            v.push((f, cres_syntax::desugar::key(kind, at)));
        }
    }

    /// Eine Kette, deren Anfang (`start` an der Stelle `at`, Aufrufziel `callee`) nicht umgeschrieben ist
    /// (R-13.109): Schuld ist das erste Glied dahinter, das eine Kette nicht kennt. Sind alle recht, steht
    /// sie als Wert da.
    fn not_a_chain(&mut self, callee: &ast::Expr, at: Span, start: &str) {
        let mut id = callee.id;
        for i in (0..self.links.len()).rev() {
            let l = &self.links[i];
            if l.recv != id {
                break;
            }
            let (span, name) = (l.span, l.name.clone());
            if l.callee == 0 {
                self.err(span, "R-13.113", "for over a chain borrows the elements read-only; mut is not allowed");
                return;
            }
            let msg = match cres_syntax::desugar::chain_op(&name, l.args) {
                None => format!("{name} is not a stage or terminal operation of a chain"),
                Some(false) => format!("{name} does not take {} in a chain", count_of(l.args, "argument")),
                Some(true) if l.mutable => format!("{name} does not take an argument with mut in a chain"),
                Some(true) => {
                    id = l.callee;
                    continue;
                }
            };
            self.err(span, "R-13.109", msg);
            return;
        }
        let msg = if matches!(callee.kind, E::Member { safe: true, .. }) {
            format!("A chain is not a value: {start} behind ?. must be followed by stages and a terminal operation")
        } else {
            format!("A chain is not a value: {start} must be followed by stages and a terminal operation, or be the source of for")
        };
        self.err(at, "R-13.109", msg);
    }

    fn method_call(&mut self, ot: &Ty, name: &ast::Ident, callee: &ast::Expr, args: &[ast::Arg], span: Span) -> (Ty, CallFacts) {
        let plain = CallFacts { nodiscard: false, func_value: false, never_returns: false };
        let core = ot.unformed().core().clone();
        if let Some(inner) = weak_inner(ot) {
            if name.name == "lock" && args.is_empty() {
                self.last_target = Some(Target::Lock);
                return (Ty::Formed(Form::Shared, Box::new(inner)).nullable(), CallFacts { nodiscard: true, ..plain });
            }
            self.err(name.span, "R-4.41", "Use lock() to access a weak reference");
            return (Ty::Error, plain);
        }
        // R-13.109: seq() ohne Stufe oder Endoperation (Kette als Wert); eine eigene Methode
        // seq() einer Klasse bleibt ein gewöhnlicher Aufruf
        if name.name == "seq" && args.is_empty() && !core.is_error() {
            if !self.has_own_seq(&core) {
                self.not_a_chain(callee, name.span, "seq()");
                self.pending_recv = None;
                return (Ty::Error, plain);
            }
        }
        // M47: ebenso seqFrom(k)
        if name.name == "seqFrom" && args.len() == 1 && !core.is_error() {
            if !self.has_own_seq_from(&core) {
                self.not_a_chain(callee, name.span, "seqFrom(k)");
                self.pending_recv = None;
                return (Ty::Error, plain);
            }
        }
        if let Some(cands) = self.builtin_methods(&core, &name.name) {
            if let ("push", E::Member { object, .. }, Some(E::Binary { right, .. })) = (name.name.as_str(), &callee.kind, args.first().map(|a| &a.expr.kind)) {
                if self.unfit_element(object, right) {
                    self.pending_recv = None;
                    return (Ty::Error, plain);
                }
            }
            if name.name == "sortBy" && args.len() == 1 && self.p.chain_signals.is_some() {
                self.order_types(callee, &core, &args[0].expr, name.span);
            }
            return self.invoke(cands, args, span, Receiver::Builtin(core), &name.name);
        }
        let recv = self.pending_recv.take();
        let cands = match &core {
            Ty::Named(..) => self.p.methods_with(&core, &name.name, self.seqz_recv && name.name == "at"),
            Ty::Param(p) => {
                let cons = self.p.constraints_of(*p);
                cons.iter().flat_map(|c| self.p.methods_of(c, &name.name)).collect()
            }
            _ => Vec::new(),
        };
        if cands.is_empty() {
            // Funktionswert in einem Feld oder in einem Element eines Tupels, t.0(…) (R-10.17)
            let mut held: Option<Ty> = None;
            if name.name.starts_with('$') && name.name.len() > 1 {
                let gen = matches!(&callee.kind, E::Member { object, .. } if matches!(&object.kind, E::Name(n) if n.name.starts_with('$')));
                held = Some(self.field_type(ot, name, gen, span));
            } else if let Ty::Named(..) = core {
                if let Some((f, owner)) = self.p.field_of(&core, &name.name) {
                    self.check_access(f.access, owner, name.span);
                    held = Some(f.ty);
                }
            }
            if let Some(held) = held {
                let t = self.non_null_operand(held, callee, callee.span);
                // Der Aufruf liest daran, welcher Parameter seinen Wert übernimmt
                if self.quiet == 0 {
                    let key = self.key(callee);
                    self.p.rt.record_type(key, t.clone());
                }
                return (self.call_value(&t, callee, args, name.span), CallFacts { func_value: true, ..plain });
            }
            let rule = self.unknown_member_rule(&core);
            let msg = format!("{} has no method {}", self.show(&core), name.name);
            self.err(name.span, rule, msg);
            for a in args {
                self.probe(|c| c.expr(&a.expr, None));
            }
            return (Ty::Error, plain);
        }
        self.pending_recv = recv;
        self.invoke(cands, args, span, Receiver::Object, &name.name)
    }

    fn static_call(&mut self, callee: &ast::Expr, sr: &ast::StaticRef, args: &[ast::Arg], span: Span) -> (Ty, CallFacts) {
        let plain = CallFacts { nodiscard: false, func_value: false, never_returns: false };
        let owner = match &sr.owner {
            ast::StaticOwner::Primitive(p) => {
                self.pending_recv = None;
                if let Some(cands) = self.builtin_statics(*p, &sr.member.name) {
                    let r = self.invoke(cands, args, span, Receiver::Static, &sr.member.name);
                    if self.last_target.is_some() {
                        self.last_target = Some(Target::BuiltinStatic(*p, sr.member.name.clone()));
                    }
                    return r;
                }
                self.err(sr.member.span, "R-13.3", format!("{}::{} does not exist", prim_name(*p), sr.member.name));
                return (Ty::Error, plain);
            }
            ast::StaticOwner::Named(tn) => self.resolve_owner(&ast::Type { ownership: None, base: ast::BaseType::Named(tn.clone()), suffixes: vec![], span: sr.span }),
        };
        let Ty::Named(d, _) = &owner else {
            if !owner.is_error() {
                self.err(sr.span, "R-7.27", ":: must follow a type");
            }
            return (Ty::Error, plain);
        };
        let d = *d;
        // R-13.109: Seq::range nur als Anfang einer Kette
        if sr.member.name == "range" && self.p.defs[d].package == "cres.core" && self.p.defs[d].name == "Seq" {
            if args.len() == 2 || args.len() == 3 {
                self.not_a_chain(callee, sr.member.span, "Seq::range");
            } else {
                self.err(sr.member.span, "R-13.109", format!("Seq::range takes two or three arguments, not {}", args.len()));
            }
            for a in args {
                self.probe(|c| c.expr(&a.expr, None));
            }
            return (Ty::Error, plain);
        }
        match self.p.defs[d].kind {
            DefKind::Enum => {
                let v = self.p.defs[d].variants.iter().find(|v| v.name == sr.member.name).cloned();
                match v {
                    Some(v) if !v.fields.is_empty() => {
                        if v.fields.len() != args.len() {
                            self.err(span, "R-4.25", format!("{} has {} payload fields", v.name, v.fields.len()));
                        }
                        for (a, f) in args.iter().zip(&v.fields) {
                            let at = self.expr(&a.expr, Some(&f.ty));
                            self.require(&at, &f.ty, a.expr.span, Some(&a.expr));
                            // Nutzdatenfelder sind keine veränderlichen Borrows (R-5.9); ein mut in der
                            // Deklaration ist schon gemeldet (R-4.29)
                            if a.borrow_mut && f.mode != Mode::Mut {
                                self.err(a.expr.span, "R-5.9", format!("The payload field {} is not a mutable borrow, so mut is not allowed here", f.name));
                            }
                            self.consume(&a.expr, &at, &f.ty, "R-5.3", &["R-4.29"]);
                        }
                        let idx = self.p.defs[d].variants.iter().position(|x| x.name == v.name).unwrap_or(0);
                        self.last_target = Some(Target::Variant(d, idx));
                        (owner.clone(), plain)
                    }
                    _ => {
                        self.err(sr.member.span, "R-4.25", format!("{} is not a variant with a payload", sr.member.name));
                        (Ty::Error, plain)
                    }
                }
            }
            DefKind::Mixin => {
                // M::m() ruft die Fassung aus dem importierten Mixin für this auf (R-7.15).
                let imported = self.self_ty().is_some_and(|st| self.p.supertypes(&st).iter().any(|s| matches!(s, Ty::Named(x, _) if *x == d)));
                if !imported || self.ctx.is_static {
                    self.err(sr.span, "R-7.15", "M::m() is allowed only in a class that imports M");
                    return (Ty::Error, plain);
                }
                let st = self.self_ty().unwrap();
                let mt = self.p.supertypes(&st).into_iter().find(|s| matches!(s, Ty::Named(x, _) if *x == d)).unwrap();
                let cands: Vec<MethodInfo> = self.p.methods_of(&mt, &sr.member.name).into_iter().filter(|m| m.owner == d).collect();
                self.ctor_this(sr.span);
                self.pending_recv = Some(Place::var(THIS));
                let r = self.invoke(cands, args, span, Receiver::This, &sr.member.name);
                self.exact_target(sr.span);
                r
            }
            DefKind::Class => {
                let cands: Vec<MethodInfo> = self.p.methods_of(&owner, &sr.member.name).into_iter().filter(|m| m.is_static).collect();
                if cands.is_empty() {
                    let name = self.p.defs[d].name.clone();
                    self.err(sr.member.span, "R-7.27", format!("{name} has no static method {}", sr.member.name));
                    return (Ty::Error, plain);
                }
                let r = self.invoke(cands, args, span, Receiver::Static, &sr.member.name);
                // M63: Eine statische Methode einer generischen Klasse bekommt die Typargumente der
                // Klasse wie eine generische Methode die eigenen (für shared T, weak T und new T()
                // zur Laufzeit, R-7.26); sie stehen hinter denen der Methode.
                self.note_class_args(&owner);
                r
            }
        }
    }

    /// M63: Am Ziel eines statischen Aufrufs die Typargumente der Klasse vermerken, hinter denen
    /// der Methode: bei `P<Box>::make()` die von `P<Box>`, bei einem Aufruf ohne Klasse davor die
    /// der eigenen Klasse oder der Instanz der Oberklasse, aus der die Methode stammt.
    fn note_class_args(&mut self, owner: &Ty) {
        let Some(Target::Method(m)) = &mut self.last_target else { return };
        if !m.is_static || m.owner == usize::MAX || self.p.defs[m.owner].tparams.is_empty() {
            return;
        }
        let seen = match owner {
            Ty::Named(d, _) if *d == m.owner => Some(owner.clone()),
            _ => self.p.supertypes(owner).into_iter().find(|t| matches!(t, Ty::Named(x, _) if *x == m.owner)),
        };
        if let Some(Ty::Named(o, cargs)) = seen {
            let cps = self.p.defs[o].tparams.clone();
            if cps.len() == cargs.len() && m.targs.len() == m.tparams.len() {
                m.tparams.extend(cps);
                m.targs.extend(cargs);
            }
        }
    }

    fn static_value(&mut self, sr: &ast::StaticRef) -> Ty {
        match &sr.owner {
            ast::StaticOwner::Primitive(p) => {
                if matches!(sr.member.name.as_str(), "MIN" | "MAX") && is_numeric(*p) {
                    return Ty::Prim(*p);
                }
                // R-13.101: Konstanten der Gleitkommatypen
                if matches!(sr.member.name.as_str(), "NAN" | "INFINITY" | "NEGATIVE_INFINITY" | "EPSILON") && matches!(p, P::F32 | P::F64) {
                    return Ty::Prim(*p);
                }
                self.err(sr.member.span, "R-13.3", format!("{}::{} is not a value", prim_name(*p), sr.member.name));
                Ty::Error
            }
            ast::StaticOwner::Named(tn) => {
                let owner = self.resolve_owner(&ast::Type { ownership: None, base: ast::BaseType::Named(tn.clone()), suffixes: vec![], span: sr.span });
                let Ty::Named(d, _) = &owner else { return Ty::Error };
                let d = *d;
                if self.p.defs[d].kind == DefKind::Enum {
                    match self.p.defs[d].variants.iter().find(|v| v.name == sr.member.name) {
                        Some(v) if v.fields.is_empty() => {
                            let idx = self.p.defs[d].variants.iter().position(|x| x.name == v.name).unwrap_or(0);
                            self.last_target = Some(Target::Variant(d, idx));
                            return owner.clone();
                        }
                        Some(_) => {
                            self.err(sr.member.span, "R-4.25", format!("{} has a payload: {}(…)", sr.member.name, sr.member.name));
                            return Ty::Error;
                        }
                        None => {}
                    }
                }
                if let Some((f, fowner)) = self.p.field_of(&owner, &sr.member.name) {
                    if f.is_static {
                        self.check_access(f.access, fowner, sr.member.span);
                        self.last_target = Some(Target::StaticField(fowner, sr.member.name.clone()));
                        return f.ty;
                    }
                }
                let name = self.p.defs[d].name.clone();
                self.err(sr.member.span, "R-7.27", format!("{name}::{} is not a static value", sr.member.name));
                Ty::Error
            }
        }
    }

    /// Typ eines Arguments ohne Zusammenhang, für die Auflösung von Überladungen.
    fn shape_of(&mut self, e: &ast::Expr) -> ArgShape {
        match &e.kind {
            E::Lambda { params, .. } => {
                let ps: Vec<PInfo> = self.probe(|c| params.iter().map(|p| c.param_info(p)).collect());
                ArgShape::Lambda(ps, None)
            }
            E::Literal(ast::Literal::Null) => ArgShape::Null,
            _ => match literal_info(e) {
                Some((false, v)) => ArgShape::Int(v, int_decimal(number_text(e)).unwrap_or_default()),
                Some((true, _)) => ArgShape::Float(number_text(e).to_string()),
                // eine Auswahl, die ohne Zusammenhang ein Fehler ist (`(b ? null : 1) ?? 3000000000`):
                // dann zählen die Enden (`rank_arg`)
                None => match self.remembered(e, None, Context::Plain) {
                    (_, errors) if errors > 0 && matches!(unparen(e).kind, E::Conditional { .. } | E::Coalesce { .. }) => ArgShape::Ty(Ty::Error),
                    (t, _) => ArgShape::Ty(t),
                },
            },
        }
    }

    /// Typ eines Ausdrucks auf Probe, mit Gedächtnis
    fn probe_arg(&mut self, x: &ast::Expr) -> Ty {
        self.remembered(x, None, Context::Plain).0
    }

    /// Prüft `x` gegen `want` auf Probe und liefert den Typ und die Zahl der Fehler. Eine weitere Probe
    /// desselben Knotens beim selben Stand entfällt. Die Prüfung nach ihr findet im Inneren eines Lambdas
    /// dieselben Variablennummern vor (`lambda_result`), also auch dort denselben Stand.
    fn remembered(&mut self, x: &ast::Expr, want: Option<&Ty>, how: Context) -> (Ty, usize) {
        let key = (x as *const ast::Expr as usize, how, want.cloned());
        let locals = self.locals_sig();
        if let Some(m) = self.probe_memo.get(&key) {
            if m.locals == locals && m.flow.identical(&self.flow) {
                return (m.ty.clone(), m.errors);
            }
        }
        let level = std::mem::replace(&mut self.counted, self.quiet + 1);
        let seen = std::mem::take(&mut self.silenced);
        let fmt = usize::from(how == Context::Placeholder);
        self.fmt_probe += fmt;
        let ty = self.probe(|c| {
            c.as_argument = how == Context::Argument;
            let t = c.expr(x, want);
            c.as_argument = false;
            t
        });
        self.fmt_probe -= fmt;
        self.counted = level;
        let errors = std::mem::replace(&mut self.silenced, seen);
        self.probe_memo.insert(key, Memo { flow: self.flow.clone(), locals, ty: ty.clone(), errors });
        (ty, errors)
    }

    /// Rang des Arguments `e` mit der Form `a` (R-7.17). Ein Vektor- oder Tupelliteral zählt nach
    /// seinen Elementen, denn es passt sich an den Parameter an; bei `?:`, `??` und Klammern zählen
    /// die Enden, wenn das Ganze ohne Zusammenhang keinen Typ hat oder dieser nicht passt
    /// (`b ? 0 : 1`). Es gilt jeweils der schlechteste Rang.
    fn rank_arg(&mut self, e: &ast::Expr, a: &ArgShape, p: &Ty) -> Option<u8> {
        let literal = matches!(e.kind, E::Array(_) | E::Tuple(_));
        let choice = matches!(e.kind, E::Paren(_) | E::Conditional { .. } | E::Coalesce { .. });
        let by_parts = literal || choice && matches!(a, ArgShape::Ty(t) if t.is_error());
        // Ein Mixin nimmt jede Zahl mit ihrem Standardtyp; an ihm bleibt ein Fehler in `??` einer, auch neben `null`
        if by_parts && matches!(p.core(), Ty::Named(..)) && number_choice(e, true).is_some() {
            return None;
        }
        if let Some(r) = self.rank(a, p).filter(|_| !by_parts) {
            return Some(r);
        }
        let (pt, nullable) = match p.unformed() {
            Ty::Nullable(x) => (x.unformed().clone(), true),
            other => (other.clone(), false),
        };
        let parts: Vec<(&ast::Expr, Ty)> = match (&e.kind, &pt) {
            (_, Ty::Error) => return Some(0),
            (E::Paren(x), _) => vec![(x, p.clone())],
            (E::Conditional { then, otherwise, .. }, _) => vec![(then, p.clone()), (otherwise, p.clone())],
            (E::Coalesce { left, right }, _) => {
                let s = self.shape_of(right);
                return Some(self.rank_left(left, p)?.max(self.rank_arg(right, &s, p)?));
            }
            (E::Array(xs), Ty::Vector(t) | Ty::Slice(t)) => xs.iter().map(|x| (x, (**t).clone())).collect(),
            (E::Array(xs), Ty::Array(t, n)) if n.is_none_or(|n| n == xs.len() as u64) => xs.iter().map(|x| (x, (**t).clone())).collect(),
            (E::Tuple(xs), Ty::Tuple(ts)) if xs.len() == ts.len() => xs.iter().zip(ts.iter().cloned()).collect(),
            _ => return None,
        };
        let mut worst = if nullable && literal { 3 } else { 0 };
        for (x, t) in parts {
            let s = self.shape_of(x);
            worst = worst.max(self.rank_arg(x, &s, &t)?);
        }
        Some(worst)
    }

    /// Rang der linken Seite von `??` (R-7.17): `null` zählt dort nicht, denn es ist nie der Wert des
    /// Ganzen. Das `?` eines Werts stört nicht: Passt er ohne es, passt schon der Typ des Ganzen.
    fn rank_left(&mut self, e: &ast::Expr, p: &Ty) -> Option<u8> {
        match &unparen(e).kind {
            E::Literal(ast::Literal::Null) => Some(0),
            E::Conditional { then: a, otherwise: b, .. } | E::Coalesce { left: a, right: b } => Some(self.rank_left(a, p)?.max(self.rank_left(b, p)?)),
            _ => {
                let s = self.shape_of(e);
                self.rank_arg(e, &s, p)
            }
        }
    }

    /// R-7.17: Lassen die Markierungen der Parameter von `m` diese Argumente zu? `mut` steht am
    /// Argument genau dann, wenn der Parameter es verlangt (R-5.9), und einen Wert, den der Parameter
    /// übernimmt, kann das Argument abgeben. Es zählt nur die Form, nicht der Stand an der Stelle.
    fn modes_hold(&mut self, m: &MethodInfo, args: &[ast::Arg], shapes: &[ArgShape]) -> bool {
        m.params.iter().zip(args).zip(shapes).all(|((p, a), s)| {
            a.borrow_mut == (p.mode == Mode::Mut)
                && (!Self::keeps(p)
                    || !regular_lambda(&a.expr)
                        && match s {
                            ArgShape::Ty(t) => self.gives(&a.expr, t, &p.ty),
                            ArgShape::Null => true,
                            // R-4.41: Ein Literal ist kein geteilter Wert
                            _ => weak_inner(&p.ty).is_none(),
                        })
        })
    }

    /// Behält die Methode den Wert dieses Parameters (R-5.3, V-9)?
    fn keeps(p: &PInfo) -> bool {
        p.mode == Mode::Own || p.mode == Mode::Read && (Self::is_shared(&p.ty) || weak_inner(&p.ty).is_some())
    }

    /// Kann der Ausdruck `e` vom Typ `vt` seinen Wert an ein Ziel vom Typ `dest` abgeben (R-5.3, V-9)?
    /// Bei einer Auswahl muss es jeder Zweig können, jeder mit seinem eigenen Typ: `c ? a : s` hat den
    /// Typ `shared T`, sobald ein Zweig geteilt ist (R-8.9).
    fn gives(&mut self, e: &ast::Expr, vt: &Ty, dest: &Ty) -> bool {
        match &e.kind {
            E::Paren(x) => self.gives(x, vt, dest),
            E::Conditional { then: a, otherwise: b, .. } | E::Coalesce { left: a, right: b } => [a, b].into_iter().all(|x| {
                let t = self.probe_arg(x);
                self.gives(x, if t.is_error() { vt } else { &t }, dest)
            }),
            _ if self.shared_to_own(vt, dest) => false,
            // R-4.41: Ein weak-Verweis entsteht nur aus shared oder weak
            _ if weak_inner(dest).is_some() => Self::is_shared(vt) || weak_inner(vt).is_some() || *vt == Ty::Null,
            _ if !self.movable(vt) => true,
            E::Name(n) => self.find_local(&n.name).is_some_and(|l| !l.kind.is_borrow() && self.capturing_frames(l.id).is_empty()),
            E::Member { .. } | E::Index { .. } | E::This | E::As { .. } => false,
            E::Call { .. } => !self.ref_calls.contains_key(&e.span),
            _ => true,
        }
    }

    /// R-10.14, R-10.18: Zu welchen Varianten passen die Lambdas unter den Argumenten auch mit ihrem
    /// Ergebnis? Es bleiben die mit den wenigsten Fehlern. `false`: Keine passt, und das Lambda ist
    /// für sich genommen richtig.
    fn keep_fitting_lambdas(&mut self, viable: &mut Vec<Viable>, args: &[ast::Arg]) -> bool {
        for (i, a) in args.iter().enumerate() {
            let alike = viable.iter().all(|(m, ..)| m.params[i].ty.unformed() == viable[0].0.params[i].ty.unformed());
            if alike || !matches!(a.expr.kind, E::Lambda { .. }) {
                continue;
            }
            let mut counts: Vec<usize> = Vec::new();
            for k in 0..viable.len() {
                let p = viable[k].0.params[i].clone();
                counts.push(self.errors_in(&a.expr, (!p.open).then_some(&p.ty)));
            }
            let least = counts.iter().copied().min().unwrap_or(0);
            let mut each = counts.iter();
            viable.retain(|_| *each.next().unwrap() == least);
            if least > 0 {
                if self.errors_in(&a.expr, None) == 0 {
                    return false;
                }
                // der Rumpf selbst ist falsch: Die Prüfung mit einer der Varianten meldet es
                viable.truncate(1);
            }
        }
        true
    }

    /// Behält von mehreren Varianten die, für die `holds` gilt, sofern es wenigstens eine gibt (R-7.17)
    fn drop_unless(&mut self, viable: &mut Vec<Viable>, mut holds: impl FnMut(&mut Self, &Viable) -> bool) {
        let keep: Vec<bool> = viable.iter().map(|v| holds(self, v)).collect();
        if keep.contains(&true) {
            let mut each = keep.iter();
            viable.retain(|_| *each.next().unwrap());
        }
    }

    /// Zahl der Fehler im Argument `e`, wenn es gegen `want` geprüft wird
    fn errors_in(&mut self, e: &ast::Expr, want: Option<&Ty>) -> usize {
        self.remembered(e, want, Context::Argument).1
    }

    /// R-7.17: Ein Argument, das selbst falsch ist, hat keinen Typ, nach dem sich eine Variante wählen
    /// ließe. Meldet dessen Fehler; `true`, wenn es einen gab, auch einen schon gemeldeten (eine Variable,
    /// deren Wert falsch ist).
    fn args_fail(&mut self, args: &[ast::Arg], shapes: &[ArgShape]) -> bool {
        let mut any = false;
        for (a, s) in args.iter().zip(shapes) {
            if !matches!(s, ArgShape::Ty(t) if t.unfinished()) || ends_empty(&a.expr) {
                continue;
            }
            if self.errors_in(&a.expr, None) == 0 {
                any |= matches!(s, ArgShape::Ty(t) if crate::defs::has_error(t));
                continue;
            }
            self.expr(&a.expr, None);
            any = true;
        }
        any
    }

    /// Rang eines Arguments für einen Parametertyp (R-7.17); `None`: passt nicht.
    fn rank(&self, a: &ArgShape, p: &Ty) -> Option<u8> {
        let (pt, nullable) = match p.unformed() {
            Ty::Nullable(x) => (x.unformed().clone(), true),
            other => (other.clone(), false),
        };
        let r = match a {
            // R-7.28: In `weak T` mit `T = P?` hat ein Wert, der `null` sein kann, keinen Platz
            ArgShape::Null if Self::weak_nullable(p) => return None,
            ArgShape::Ty(t) if matches!(t, Ty::Nullable(_)) && Self::weak_nullable(p) => return None,
            ArgShape::Null => return if nullable || p.is_error() { Some(0) } else { None },
            // auch der Typ ohne Kontext passt nur, wenn der Wert in ihm liegt (R-4.7)
            ArgShape::Int(v, text) => match pt.prim() {
                Some(q) if is_float(q) && crate::ty::float_fits(text, q) => 1,
                Some(q) if is_integer(q) && int_fits(*v, q) => u8::from(q != default_int(*v)),
                _ if pt.is_error() => 0,
                // R-4.22, R-7.17: für ein Mixin zählt das Literal mit seinem Standardtyp
                None if int_fits(*v, default_int(*v)) && self.assignable(&Ty::Prim(default_int(*v)), &pt) => 2,
                _ => return None,
            },
            // ein Literal, das kein endliches f32 ist, passt nicht zu f32 (R-4.7)
            ArgShape::Float(text) => match pt.prim() {
                Some(P::F64) => 0,
                Some(P::F32) if text.is_empty() || crate::ty::float_fits(text, P::F32) => 1,
                Some(P::F32) => return None,
                _ if pt.is_error() => 0,
                None if self.assignable(&Ty::Prim(P::F64), &pt) => 2,
                _ => return None,
            },
            ArgShape::Lambda(ps, ret) => match &pt {
                Ty::Func(fps, fr) => {
                    // R-10.18: Ist der Rückgabetyp des Lambdas bekannt, muss void zu void passen.
                    let ret_ok = match ret {
                        Some(r) if !r.is_error() && !fr.is_error() => (**fr == Ty::Void) == (*r == Ty::Void),
                        _ => true,
                    };
                    let ok = ret_ok && fps.len() == ps.len() && fps.iter().zip(ps).all(|(f, l)| f.mode == l.mode && (f.ty.unformed() == l.ty.unformed() || l.ty.is_error()));
                    if ok {
                        0
                    } else {
                        return None;
                    }
                }
                Ty::Error => 0,
                _ => return None,
            },
            // R-4.41: Ein weak-Verweis ist kein Objekt; ohne lock() nimmt ihn nur ein weak-Parameter
            ArgShape::Ty(t) if weak_inner(t).is_some() && weak_inner(p).is_none() && !pt.is_error() => return None,
            ArgShape::Ty(t) => {
                let t = match t.unformed() {
                    Ty::Nullable(x) => x.unformed().clone(),
                    other => other.clone(),
                };
                if t.is_error() || pt.is_error() || t == pt {
                    0
                } else if let (Some(x), Some(y)) = (t.prim(), pt.prim()) {
                    if auto_converts(x, y) {
                        1
                    } else {
                        return None;
                    }
                } else if matches!((&t, &pt), (Ty::Vector(a) | Ty::Array(a, _) | Ty::Slice(a), Ty::Slice(b)) if self.same_element(a, b)) {
                    0
                } else if self.assignable(&t, &pt) {
                    2
                } else {
                    return None;
                }
            }
        };
        let arg_nullable = matches!(a, ArgShape::Ty(t) if matches!(t.unformed(), Ty::Nullable(_)));
        // ein nullbares Argument passt nur zu einem nullbaren Parameter (R-6.1)
        if arg_nullable && !nullable && !pt.is_error() {
            return None;
        }
        Some(if nullable && !arg_nullable { r.max(3) } else { r })
    }

    /// Ist `t` ein Verweis `weak (P?)`, der selbst nie `null` ist?
    fn weak_nullable(t: &Ty) -> bool {
        matches!(t, Ty::Formed(Form::Weak, x) if matches!(x.unformed(), Ty::Nullable(_)))
    }

    /// Wählt unter den Varianten aus und prüft die Argumente (R-7.17, R-4.44).
    fn invoke(&mut self, cands: Vec<MethodInfo>, args: &[ast::Arg], span: Span, recv: Receiver, name: &str) -> (Ty, CallFacts) {
        // R-7.17: Zur Wahl stehen die sichtbaren Varianten; ist keine sichtbar, meldet die Wahl R-7.2
        let visible: Vec<MethodInfo> = cands.iter().filter(|m| m.owner == usize::MAX || self.can_access(m.access, m.owner)).cloned().collect();
        let cands = if visible.is_empty() { cands } else { visible };
        let to_base = std::mem::take(&mut self.base_invoke);
        let (recv_place, recv_sources) = match recv {
            Receiver::Static => (None, Vec::new()),
            _ => (self.pending_recv.take(), std::mem::take(&mut self.recv_sources)),
        };
        let mut shapes: Vec<ArgShape> = args.iter().map(|a| self.shape_of(&a.expr)).collect();
        // R-7.28: Steht ein Typ-Parameter der Methode nur im Rückgabetyp eines Funktionsparameters
        // oder ist er selbst der Typ des Parameters, wird er aus dem Rückgabetyp des übergebenen
        // Lambdas abgeleitet (R-10.3, R-10.4).
        for i in 0..shapes.len() {
            if !matches!(shapes[i], ArgShape::Lambda(_, None)) {
                continue;
            }
            let needed = cands.iter().any(|m| {
                m.params.len() == args.len() && !m.tparams.is_empty()
                    && match m.params[i].ty.unformed().core() {
                        Ty::Func(_, r) => ty_mentions(r, &m.tparams),
                        Ty::Param(x) => m.tparams.contains(x),
                        _ => false,
                    }
            });
            if !needed {
                continue;
            }
            let (t, _) = self.remembered(&args[i].expr, None, Context::Argument);
            if let (Ty::Func(_, r), ArgShape::Lambda(_, ret)) = (t, &mut shapes[i]) {
                *ret = Some(*r);
            }
        }
        let mut viable: Vec<Viable> = Vec::new();
        for m0 in &cands {
            if m0.params.len() != args.len() {
                continue;
            }
            let m = self.instantiate(m0, args, &shapes);
            let Some(m) = m else { continue };
            let ranks: Option<Vec<u8>> = args.iter().zip(&shapes).zip(&m.params).map(|((x, a), p)| self.rank_arg(&x.expr, a, &p.ty)).collect();
            if let Some(r) = ranks {
                let allowed = self.bounds_hold(m0, args, &shapes) && (0..m.wparams.len()).all(|i| !self.where_fails(&m, i));
                viable.push((m, r, allowed));
            }
        }
        if viable.len() > 1 {
            // R-7.17: Hat ein Argument erst mit dem Typ eines Parameters einen Typ (`(n, null)`), nennt es für
            // `f<T>(T x)` keinen (R-4.40, R-4.44). Diese Variante scheidet aus, wenn eine andere passt.
            let open: Vec<bool> = (0..args.len()).map(|i| viable.iter().any(|v| v.0.params[i].open)).collect();
            self.drop_unless(&mut viable, |c, v| {
                v.0.params.iter().zip(args).zip(&open).all(|((p, a), open)| !open || c.errors_in(&a.expr, (!p.open).then_some(&p.ty)) == 0)
            });
            if !self.keep_fitting_lambdas(&mut viable, args) {
                viable.clear();
            }
            // R-7.17: Unter denen, die passen, scheidet eine Variante aus, deren Typargumente ihre Schranken
            // nicht erfüllen oder nicht erlaubt sind oder deren where-Klausel der Empfänger nicht erfüllt,
            // solange eine andere bleibt; bleibt keine, meldet die Prüfung unten, was fehlt.
            self.drop_unless(&mut viable, |_, v| v.2);
            // ebenso eine, deren Markierungen (mut, own, shared, weak) das Argument nicht erfüllen kann
            self.drop_unless(&mut viable, |c, v| c.modes_hold(&v.0, args, &shapes));
        }
        let chosen = match viable.len() {
            0 => {
                let same_arity: Vec<&MethodInfo> = cands.iter().filter(|m| m.params.len() == args.len()).collect();
                if let [m] = same_arity[..] {
                    // Genau eine Variante: Sie ist gemeint, und die Prüfung unten nennt das erste Argument, das
                    // nicht passt. Hat der Aufruf keinen Fehler, hat er so auch sein Ziel (INV-10).
                    let Some(inst) = self.instantiate(m, args, &shapes) else {
                        let facts = self.facts_of(m);
                        if !self.args_fail(args, &shapes) {
                            self.err(span, "R-4.44", format!("The type arguments for {name} cannot be inferred"));
                        }
                        return (Ty::Error, facts);
                    };
                    inst
                } else {
                    if cands.len() == 1 {
                        let msg = format!("{name} expects {} arguments, got {}", cands[0].params.len(), args.len());
                        self.err(span, "R-7.17", msg);
                    } else if !self.args_fail(args, &shapes) {
                        let rule = if args.iter().any(|a| matches!(a.expr.kind, E::Lambda { .. })) { "R-10.18" } else { "R-7.17" };
                        self.err(span, rule, format!("No overload of {name} matches the arguments"));
                    }
                    for a in args {
                        self.probe(|c| c.expr(&a.expr, None));
                    }
                    return (Ty::Error, CallFacts::default());
                }
            }
            1 => viable.pop().unwrap().0,
            _ => match self.best(&viable) {
                Some(i) => viable.swap_remove(i).0,
                None => {
                    if !self.args_fail(args, &shapes) {
                        self.err(span, "R-7.17", format!("The call to {name} is ambiguous"));
                    }
                    return (Ty::Error, CallFacts::default());
                }
            },
        };
        // R-7.25/R-7.26: Constraints der Methoden-Typparameter gegen die abgeleiteten
        // Typargumente prüfen (wie check_pending für Klassen). Die Ableitung wird hier
        // aus dem ursprünglichen Kandidaten wiederholt, weil `chosen` bereits ersetzt ist.
        if !chosen.tparams.is_empty() {
            if let Some(orig) = cands.iter().find(|m| m.ast == chosen.ast && m.name == chosen.name) {
                let map = self.infer_map(orig, args, &shapes);
                // Vectors::permute auf dem Puffer einer sammelnden Stufe
                let buffer = args.first().is_some_and(|a| matches!(&a.expr.kind, E::Name(n) if n.name.starts_with("$seqv")));
                for tp in &chosen.tparams {
                    let Some(arg) = map.get(tp) else { continue };
                    if arg.unfinished() || !buffer && self.slice_stored(arg, "a type argument", span) {
                        continue;
                    }
                    // Ist das Typargument der ganze Typ eines Lambdas (R-7.28), steckt eine Slice in
                    // dessen Ergebnis
                    if let Ty::Func(_, r) = arg.core() {
                        let from = orig.params.iter().position(|p| matches!(p.ty.core(), Ty::Param(x) if x == tp));
                        if self.slice_stored(r, "a return type", from.map_or(span, |i| args[i].expr.span)) {
                            continue;
                        }
                    }
                    // R-16.14: die Pflicht eines Typ-Parameters, der Elementtyp eines Kanals wird
                    match arg {
                        Ty::Nullable(_) => self.p.nn_uses.push((self.ctx.file, span, *tp, None)),
                        Ty::Param(q) => self.p.nn_uses.push((self.ctx.file, span, *tp, Some(*q))),
                        _ => {}
                    }
                    if self.p.param_needs_new(*tp) && !self.p.satisfies_new(arg) {
                        self.err(span, "R-7.25", format!("{} has no accessible parameterless constructor (new())", self.show(arg)));
                    }
                    for c in self.p.constraints_of(*tp) {
                        let c = c.subst(&map);
                        if !self.p.satisfies(arg, &c) {
                            self.err(span, "R-7.26", format!("{} does not satisfy {}{}", self.show(arg), self.show(&c), self.p.transfer_blocker(arg, &c)));
                        }
                    }
                }
            }
        }
        match recv {
            Receiver::This => {
                if self.ctx.is_static && !chosen.is_static {
                    self.err(span, "R-7.4", format!("{name} requires this, which is unavailable in a static method"));
                }
                if !chosen.is_static && self.frames.iter().any(|f| f.own_lambda) {
                    self.err(span, "R-10.10", "An own lambda cannot capture this");
                }
            }
            Receiver::Object => {
                if chosen.is_static {
                    self.err(span, "R-7.27", format!("{name} is static and must be called with ::"));
                }
            }
            _ => {}
        }
        if chosen.owner != usize::MAX {
            self.check_access(chosen.access, chosen.owner, span);
        }
        if let Receiver::Builtin(ref t) = recv {
            self.builtin_constraints(t, name, span);
        }
        self.check_where(&chosen, span);
        let id = self.begin_call();
        // R-5.10: Der Empfänger ist für die Dauer des Aufrufs geliehen.
        let recv_place = recv_place.filter(|_| !chosen.is_static);
        if let Some(pl) = &recv_place {
            if chosen.mut_this {
                self.writable(pl, span, "R-5.10", false);
                self.access(pl, true, span);
            }
            self.push_loan(pl.clone(), chosen.mut_this, Until::Call(id), "R-5.10");
        }
        if !chosen.is_static {
            for pl in recv_sources {
                self.push_loan(pl, chosen.mut_this, Until::Call(id), "R-5.10");
            }
        }
        self.sync_recv = recv_place.as_ref().filter(|pl| pl.path.is_empty()).map(|pl| pl.root);
        self.check_args(&chosen, args, id);
        self.sync_recv = None;
        if to_base && !self.base_uses_this {
            // R-7.6: Die Argumente lesen noch eigene Felder; geliehen bleibt dem Basiskonstruktor
            // keines, denn er verändert `this`.
            self.access(&Place::var(THIS), true, span);
        }
        self.end_call(id);
        // R-5.24: Eine Borrow-Rückgabe gilt als Loan auf den Empfänger.
        if let Ret::Ref(_, m) = chosen.ret {
            self.ref_calls.insert(span, RefCall { mutable: m, bindable: true });
            self.ref_ret_depth = Some(self.call_depth);
        }
        if let (Ret::Ref(_, m), Some(pl)) = (&chosen.ret, recv_place) {
            let sd = self.stmt_depth;
            self.push_loan(pl, *m || chosen.mut_this, Until::Stmt(sd), "R-5.24");
        }
        let facts = self.facts_of(&chosen);
        self.last_target = Some(match recv {
            Receiver::Builtin(_) => Target::BuiltinMethod(name.to_string()),
            _ => Target::Method(chosen.clone()),
        });
        let ret = chosen.ret.ty();
        self.last_chosen = Some(chosen);
        (ret, facts)
    }

    /// `base.m()` und `M::m()`: genau die gewählte Fassung (nicht virtuell). R-7.15: Eine abstrakte
    /// Methode und eine Anforderung haben keine.
    fn exact_target(&mut self, span: Span) {
        if let Some(Target::Method(m)) = self.last_target.take() {
            if !m.has_body {
                self.err(span, "R-7.15", format!("{}.{} has no body to call", self.p.defs[m.owner].name, m.name));
            }
            self.last_target = Some(Target::Exact(m));
        }
    }

    fn facts_of(&self, m: &MethodInfo) -> CallFacts {
        CallFacts { nodiscard: m.nodiscard, func_value: false, never_returns: false }
    }

    fn begin_call(&mut self) -> usize {
        self.call_seq += 1;
        self.call_moved.push(Vec::new());
        self.call_seq
    }

    fn end_call(&mut self, id: usize) {
        self.loans.retain(|l| l.until != Until::Call(id));
        self.call_moved.pop();
    }

    /// Argumente nach der Markierung der Parameter (R-5.8, R-5.9): `own` verschiebt,
    /// sonst wird der Ort für die Dauer des Aufrufs geliehen.
    fn check_args(&mut self, m: &MethodInfo, args: &[ast::Arg], call: usize) {
        let sync = self.sync_body(m);
        let sync_recv = self.sync_recv.take();
        for (i, (a, p)) in args.iter().zip(&m.params).enumerate() {
            if let Some((index, what)) = sync {
                if i == index {
                    self.sync_next = self.sync_role(what, &a.expr, sync_recv);
                }
            }
            let mark = self.loans.len();
            self.lambda_access.clear();
            self.as_argument = true;
            // Wo die Ableitung keinen vollständigen Typ fand, wird ohne Zusammenhang geprüft: Der
            // Fehlertyp im erwarteten Typ verschluckte die Meldung, die in der Probe stumm blieb.
            let at = self.expr(&a.expr, (!p.open).then_some(&p.ty));
            self.as_argument = false;
            self.sync_next = None;
            let is_lambda = matches!(a.expr.kind, E::Lambda { .. });
            if regular_lambda(&a.expr) {
                // R-10.16: Wer den Funktionswert behält, nimmt kein normales Lambda, denn dessen Borrows
                // enden mit dem Aufruf. Die Funktion eines Threads prüft sync_role.
                if Self::keeps(p) && !sync.is_some_and(|(index, _)| index == i) {
                    self.err(a.expr.span, "R-10.16", "The function value is kept after the call, so the lambda requires own");
                }
                // R-10.7: Was das Lambda erfasst, ist bis zum Ende des Aufrufs geliehen wie ein Argument
                for (id, mutable) in std::mem::take(&mut self.lambda_access) {
                    self.push_loan(Place::var(id), mutable, Until::Call(call), "R-10.7");
                }
            }
            if !is_lambda || weak_inner(&p.ty).is_some() {
                // R-4.41: Auch ein neuer Funktionswert wird nicht zu weak
                self.require(&at, &p.ty, a.expr.span, Some(&a.expr));
            } else if self.quiet == 0 && Self::is_shared(&p.ty) {
                // M63: Ein Lambda für einen Parameter vom Typ shared Func<…> nimmt den Zieltyp an
                // (die Laufzeit legt dort die Zelle an); geprüft ist es schon gegen den Parameter
                let key = self.key(&a.expr);
                self.p.note_type(self.ctx.file, a.expr.span, &p.ty);
                self.p.rt.record_store(key, p.ty.clone());
            }
            if p.mode == Mode::Mut && !a.borrow_mut && !at.is_error() {
                self.err(a.expr.span, "R-5.9", format!("Parameter {} is a mutable borrow, so the argument requires mut", p.name));
            } else if p.mode != Mode::Mut && a.borrow_mut {
                self.err(a.expr.span, "R-5.9", format!("Parameter {} is not a mutable borrow, so mut is not allowed here", p.name));
            }
            // V-9: Ein Parameter vom Typ shared T oder weak T speichert den Wert; ein own-Wert
            // wird dabei verschoben (bei weak wie share mit anschließendem demote).
            match p.mode {
                _ if Self::keeps(p) => self.consume(&a.expr, &at, &p.ty, "R-5.3", &["V-9"]),
                Mode::Own => {}
                Mode::Mut | Mode::Read => {
                    let mutable = p.mode == Mode::Mut;
                    let xp = self.path_of(&a.expr);
                    if mutable && xp.safe_step() {
                        // M54 (R-6.16): ein Ausdruck mit ?. ist kein Ort
                        self.err_also(a.expr.span, "R-5.9", vec!["R-6.16"], format!("{} contains ?. and cannot be passed with mut", expr_text(&a.expr)));
                        continue;
                    }
                    if mutable && self.static_element(&xp) {
                        self.err(a.expr.span, "R-8.18", format!("{} is part of a static constant", expr_text(&a.expr)));
                        continue;
                    }
                    if mutable && a.borrow_mut && !self.place_type(&a.expr, &at, &p.ty, "R-5.9") {
                        continue;
                    }
                    let whole = mutable && self.replaceable(&p.ty);
                    let Some(pl) = xp.place() else {
                        if mutable && !at.is_error() {
                            self.writable_value(&a.expr, a.expr.span, "R-5.9", WriteVia::Arg, whole);
                            self.lend_below(&a.expr, mark, a.expr.span, Some((Until::Call(call), "R-5.9")));
                        } else if !mutable && !matches!(at.unformed().core(), Ty::Prim(_)) {
                            self.lend_sources(&a.expr, Until::Call(call), "R-5.9");
                        }
                        continue;
                    };
                    if mutable {
                        self.writable(&pl, a.expr.span, "R-5.9", whole);
                        self.access(&pl, true, a.expr.span);
                    }
                    if mutable || !matches!(at.unformed().core(), Ty::Prim(_)) {
                        self.push_loan(pl, mutable, Until::Call(call), "R-5.9");
                    }
                }
            }
        }
    }

    /// Typargumente einer generischen Methode aus den Argumenten, gleich in welcher Reihenfolge sie
    /// stehen (R-4.44, R-7.28). Einen Typ-Parameter `T` legen fest, der erste Schritt zuerst:
    ///
    /// 0. Argumente, deren Typ genau gelten muss, weil `T` im Parametertyp unter einem anderen Typ
    ///    steht (`Box<T>`, `T[]`, Funktionstypen), und die Parametertypen eines Lambdas: Aus
    ///    `f<T>(T n, Box<T> b)` mit `i8` und `Box<i64>` wird `T = i64`. An `Equatable<T>` und
    ///    `Comparable<T>` nennen auch Zahlen und Strings ihren Typ, ein Literal seinen Standardtyp.
    /// 1. Array- und Tupel-Literale an solchen Stellen (`[x, 1]`; Typ nach R-4.32, ein Tupel-Literal
    ///    Element für Element) und das Ergebnis eines Lambdas (R-10.3), wenn für `T` etwas anderes
    ///    als eine Zahl darin steht.
    /// 2. Argumente mit festem Typ zu `T` oder `T?`.
    /// 3. Davon die nur geliehenen vom Typ `shared P`. Übernimmt der Parameter den Wert, gehört
    ///    `shared` zum Typ (`id<R>(own R a)` mit `shared P`: `R = shared P`); leiht er ihn, genügt `P`.
    /// 4. Lambdas zu `T` mit ihrem ganzen Funktionstyp (R-10.4).
    /// 5. Zahlliterale, auch in einer Auswahl, in Array- und Tupel-Literalen und als Ergebnis eines
    ///    Lambdas, alle zusammen (`widest_number`).
    ///
    /// Ein Argument, das erst mit einem Zusammenhang einen Typ hat (`(n, null)`), nennt keinen. Nur
    /// wenn kein anderes `T` nennt, steht sein unfertiger Typ da, damit die Prüfung es meldet.
    ///
    /// Nennt ein Schritt verschiedene Typen, ist `T` nicht ableitbar (`f<T>(T a, T b)` mit `i8` und
    /// `i64`); im Schritt 0 passt dann ein Argument nicht. Was erst ein späterer Schritt nennt, wird
    /// umgewandelt oder passt sich an.
    fn infer_map(&self, m: &MethodInfo, args: &[ast::Arg], shapes: &[ArgShape]) -> HashMap<ParamId, Ty> {
        let mut map: HashMap<ParamId, Ty> = HashMap::new();
        // in einem früheren Schritt festgelegt; 2 und 3 zählen als einer
        let mut before: Vec<ParamId> = Vec::new();
        let mut unfinished: HashMap<ParamId, Ty> = HashMap::new();
        for step in 0..5 {
            if step != 3 {
                before = map.keys().copied().collect();
            }
            for ((x, a), p) in args.iter().zip(shapes).zip(&m.params) {
                let declared = match &p.ty {
                    Ty::Nullable(x) => x,
                    t => t,
                };
                let loose = match p.ty.unformed() {
                    Ty::Nullable(x) => matches!(x.unformed(), Ty::Param(_)),
                    t => matches!(t, Ty::Param(_)),
                };
                let lambda = matches!(a, ArgShape::Lambda(..));
                let literal = !loose && (lambda || matches!(unparen(&x.expr).kind, E::Array(_) | E::Tuple(_)));
                let lent = matches!(a, ArgShape::Ty(t) if Self::is_shared(t)) && p.mode != Mode::Own;
                let turn = match a {
                    _ if literal => 1,
                    _ if !loose => 0,
                    ArgShape::Ty(_) if lent => 3,
                    ArgShape::Ty(_) => 2,
                    _ => 4,
                };
                // die Parametertypen eines Lambdas im Schritt 0
                let given = step == 0 && lambda && !loose;
                if step != turn && !given {
                    continue;
                }
                let at = match a {
                    // R-7.28: `shared T` und `weak T` nehmen die Form des Arguments auf, auch unter `?`
                    ArgShape::Ty(Ty::Nullable(t)) if loose && matches!(declared, Ty::Formed(..)) => t.unformed().clone().nullable(),
                    ArgShape::Ty(t) => t.clone(),
                    ArgShape::Int(v, _) if !loose => Ty::Prim(default_int(*v)),
                    ArgShape::Float(_) if !loose => Ty::Prim(P::F64),
                    ArgShape::Lambda(ps, _) if given => lambda_type(ps, &Ty::Error),
                    ArgShape::Lambda(ps, Some(r)) => lambda_type(ps, r),
                    // Zahlliterale folgen unten, null nennt keinen Typ (R-4.40)
                    _ => continue,
                };
                let named = if step == 0 {
                    let mut named: HashMap<ParamId, Ty> = HashMap::new();
                    unify(self.p, &p.ty, &at, &m.tparams, true, &mut named);
                    named.into_iter().collect()
                } else {
                    self.named_by(&p.ty, &at, &x.expr, &m.tparams, !lent || !loose)
                };
                for (k, v) in named {
                    if v.unfinished() {
                        unfinished.entry(k).or_insert(v);
                        continue;
                    }
                    match map.get(&k) {
                        None => {
                            map.insert(k, v);
                        }
                        // zwei feste Typen für denselben Typ-Parameter: nicht ableitbar (R-4.44)
                        Some(old) if !before.contains(&k) && *old != v && !(lent && *old == Ty::Formed(Form::Shared, Box::new(v.clone()))) => {
                            map.insert(k, Ty::Void);
                        }
                        _ => {}
                    }
                }
            }
        }
        for tp in &m.tparams {
            if map.contains_key(tp) {
                continue;
            }
            let widest = args.iter().zip(&m.params).map(|(x, p)| widest_named(&p.ty, &x.expr, *tp)).max();
            let own = match widest {
                Some(1) => Ty::Prim(P::I32),
                Some(2) => Ty::Prim(P::I64),
                Some(3) => Ty::Prim(P::F64),
                _ => match unfinished.remove(tp) {
                    Some(t) => t,
                    None => continue,
                },
            };
            map.insert(*tp, own);
        }
        map
    }

    /// Was das Argument `e` vom Typ `at` an einem Parameter vom Typ `param` nennt (R-4.44), ohne die
    /// Typ-Parameter, für die nur Zahlen darin stehen. Ein Tupel-Literal nennt es Element für Element.
    fn named_by(&self, param: &Ty, at: &Ty, e: &ast::Expr, tps: &[ParamId], formed: bool) -> Vec<(ParamId, Ty)> {
        let e = unparen(e);
        let inner = match param.unformed() {
            Ty::Nullable(x) => x.unformed(),
            t => t,
        };
        if let (Ty::Tuple(ps), Ty::Tuple(ts), E::Tuple(xs)) = (inner, at.unformed(), &e.kind) {
            if ps.len() == xs.len() {
                return ps.iter().zip(ts).zip(xs).flat_map(|((p, t), x)| self.named_by(p, t, x, tps, true)).collect();
            }
        }
        let mut named: HashMap<ParamId, Ty> = HashMap::new();
        unify(self.p, param, at, tps, formed, &mut named);
        named.into_iter().filter(|(k, _)| widest_number(param, e, *k).is_none()).collect()
    }

    /// Erfüllen die abgeleiteten Typargumente von `m` ihre Schranken (R-7.25, R-7.26), und ist keines
    /// eine Slice (R-4.51)? Ohne Meldung.
    fn bounds_hold(&self, m: &MethodInfo, args: &[ast::Arg], shapes: &[ArgShape]) -> bool {
        if m.tparams.is_empty() {
            return true;
        }
        let map = self.infer_map(m, args, shapes);
        for tp in &m.tparams {
            let Some(arg) = map.get(tp) else { continue };
            if arg.is_error() {
                continue;
            }
            if arg.is_slice() || matches!(arg.core(), Ty::Func(_, r) if r.is_slice()) {
                return false;
            }
            if self.p.param_needs_new(*tp) && !self.p.satisfies_new(arg) {
                return false;
            }
            for c in self.p.constraints_of(*tp) {
                if !self.p.satisfies(arg, &c.subst(&map)) {
                    return false;
                }
            }
        }
        true
    }

    /// Setzt die Typargumente einer generischen Methode aus den Argumenten ein (R-4.44, R-7.28)
    fn instantiate(&self, m: &MethodInfo, args: &[ast::Arg], shapes: &[ArgShape]) -> Option<MethodInfo> {
        if m.tparams.is_empty() {
            return Some(m.clone());
        }
        let map = self.infer_map(m, args, shapes);
        // void ist kein Typargument (R-4.42)
        if m.tparams.iter().any(|t| !map.contains_key(t)) || map.values().any(|t| *t == Ty::Void) {
            return None;
        }
        let mut c = m.clone();
        c.targs = m.tparams.iter().map(|t| map[t].clone()).collect();
        let open: Vec<ParamId> = m.tparams.iter().filter(|t| map[t].unfinished()).copied().collect();
        for p in &mut c.params {
            p.open = ty_mentions(&p.ty, &open);
            p.ty = p.ty.subst(&map);
        }
        c.ret = match &c.ret {
            Ret::Void => Ret::Void,
            Ret::Val(t) => Ret::Val(t.subst(&map)),
            Ret::Ref(t, b) => Ret::Ref(t.subst(&map), *b),
        };
        Some(c)
    }

    fn best(&self, viable: &[Viable]) -> Option<usize> {
        let better = |a: &Viable, b: &Viable| -> bool {
            let mut strictly = false;
            for i in 0..a.1.len() {
                let (ra, rb) = (a.1[i], b.1[i]);
                let (pa, pb) = (&a.0.params[i].ty, &b.0.params[i].ty);
                let cmp = if ra != rb {
                    rb.cmp(&ra)
                } else if pa.unformed() != pb.unformed() {
                    // speziellerer Typ: lässt sich in den anderen umwandeln
                    match (self.assignable(pa, pb), self.assignable(pb, pa)) {
                        (true, false) => std::cmp::Ordering::Greater,
                        (false, true) => std::cmp::Ordering::Less,
                        _ => std::cmp::Ordering::Equal,
                    }
                } else {
                    std::cmp::Ordering::Equal
                };
                match cmp {
                    std::cmp::Ordering::Less => return false,
                    std::cmp::Ordering::Greater => strictly = true,
                    _ => {}
                }
            }
            strictly || (a.0.tparams.is_empty() && !b.0.tparams.is_empty())
        };
        (0..viable.len()).find(|&i| (0..viable.len()).all(|j| i == j || better(&viable[i], &viable[j])))
    }

    // ------------------------------------------------------------ new

    /// `new C(args)`; `to_base`: der Aufruf des Basiskonstruktors C durch `: base(args)` (R-7.6)
    fn new_object(&mut self, t: &Ty, args: &[ast::Arg], span: Span, to_base: bool) -> Ty {
        match t {
            Ty::Error => {
                for a in args {
                    self.probe(|c| c.expr(&a.expr, None));
                }
                Ty::Error
            }
            Ty::Param(p) => {
                if !self.p.param_needs_new(*p) {
                    let msg = format!("new {}() requires the new() constraint", self.p.tparams[*p].name);
                    self.err(span, "R-7.24", msg);
                }
                self.last_target = Some(Target::NewParam(*p));
                t.clone()
            }
            Ty::Named(d, targs) => {
                let def = self.p.defs[*d].clone();
                if def.ext.is_some() {
                    for a in args {
                        self.probe(|c| c.expr(&a.expr, None));
                    }
                    if def.is_handle() {
                        self.err(span, "R-15.10", format!("The handle type {} cannot be created with new; only C returns handles", def.name));
                    } else {
                        self.err(span, "R-15.2", format!("The extern class {} cannot be instantiated", def.name));
                    }
                    return Ty::Error;
                }
                if self.p.is_sync_class(*d) && self.ctx.class != Some(*d) {
                    for a in args {
                        self.probe(|c| c.expr(&a.expr, None));
                    }
                    let rule = self.p.sync_class_rule(*d);
                    self.err(span, rule, format!("{} cannot be created with new", def.name));
                    return Ty::Error;
                }
                match def.kind {
                    DefKind::Class => {}
                    _ => {
                        self.err(span, "R-7.5", format!("{} is not a class", def.name));
                        return Ty::Error;
                    }
                }
                if def.is_abstract && !to_base {
                    self.err(span, "R-7.14", format!("{} is abstract", def.name));
                    return Ty::Error;
                }
                let map = self.p.subst_map(*d, targs);
                if def.ctors.is_empty() {
                    if !args.is_empty() {
                        self.err(span, "R-7.5", format!("{} has no constructor with parameters", def.name));
                    } else if !self.p.has_default_ctor(*d) {
                        self.err(span, "R-7.5", format!("{} has no parameterless constructor", def.name));
                    }
                    if to_base {
                        self.access(&Place::var(THIS), true, span);
                    }
                    self.last_target = Some(Target::Ctor(*d, None));
                    return t.clone();
                }
                let cands: Vec<MethodInfo> = def
                    .ctors
                    .iter()
                    .map(|c| MethodInfo {
                        name: def.name.clone(),
                        owner: *d,
                        params: c.params.iter().map(|p| PInfo { name: p.name.clone(), ty: p.ty.subst(&map), mode: p.mode, open: false }).collect(),
                        ret: Ret::Val(t.clone()),
                        tparams: Vec::new(),
                        targs: Vec::new(),
                        is_static: true,
                        modifier: None,
                        nodiscard: false,
                        mut_this: false,
                        access: c.access,
                        has_body: true,
                        span: c.span,
                        ast: c.ast,
                        wparams: Vec::new(),
                        wcons: Vec::new(),
                        wargs: Vec::new(),
                        via: None,
                    })
                    .collect();
                if args.is_empty() && !cands.iter().any(|c| c.params.is_empty()) {
                    self.err(span, "R-7.5", format!("{} has no parameterless constructor", def.name));
                    return t.clone();
                }
                self.base_invoke = to_base;
                self.invoke(cands, args, span, Receiver::Static, &def.name);
                self.last_target = self.last_chosen.clone().map(|m| Target::Ctor(*d, Some(m)));
                t.clone()
            }
            _ => {
                let msg = format!("new {} is not allowed", self.show(t));
                self.err(span, "R-7.5", msg);
                Ty::Error
            }
        }
    }

    // ------------------------------------------------------------ Threads (Kapitel 16)

    /// Ist `m` eine Methode aus cres.sync, die einen Thread-Rumpf nimmt? (Index des Arguments, Methode)
    fn sync_body(&self, m: &MethodInfo) -> Option<(usize, &'static str)> {
        if m.owner == usize::MAX {
            return None;
        }
        let def = &self.p.defs[m.owner];
        if def.package != "cres.sync" || !self.p.ws.projects[def.project].is_std {
            return None;
        }
        match (def.name.as_str(), m.name.as_str()) {
            ("Thread", "spawn") => Some((0, "spawn")),
            ("Thread", "spawnWith") => Some((1, "spawnWith")),
            ("Thread", "scope") => Some((m.params.len() - 1, "scope")),
            ("ThreadPool", "start" | "submit") => Some((0, "spawn")),
            ("Scope", "spawn") => Some((0, "Scope.spawn")),
            _ => None,
        }
    }

    /// Rolle des Arguments `e` als Rumpf (R-16.9, R-16.12); meldet eine falsche Form.
    fn sync_role(&mut self, what: &str, e: &ast::Expr, recv: Option<LocalId>) -> Option<SyncLambda> {
        // R-8.6: Gruppierungsklammern um den Lambda-Ausdruck
        let own = match &unparen(e).kind {
            E::Lambda { own, .. } => Some(*own),
            _ => None,
        };
        match what {
            "scope" => own.map(|_| SyncLambda::ScopeBody),
            "Scope.spawn" => match own {
                Some(true) => Some(SyncLambda::Thread),
                Some(false) => {
                    let frame = recv.and_then(|r| (0..self.frames.len()).rev().find(|&f| self.frames[f].scope_param == Some(r)));
                    if frame.is_none() {
                        self.err(e.span, "R-16.12", "A thread of a scope can borrow only inside the lambda passed to Thread::scope, through its Scope parameter; use an own lambda here");
                    }
                    frame.map(SyncLambda::ScopeThread)
                }
                None => {
                    self.err(e.span, "R-16.12", "The body of a thread must be a lambda expression at the call");
                    None
                }
            },
            _ => {
                if own != Some(true) {
                    self.err(e.span, "R-16.9", "The body of a thread must be an own lambda expression at the call");
                    return None;
                }
                Some(SyncLambda::Thread)
            }
        }
    }

    /// Prüft die Erfassungen eines Thread-Rumpfs (R-16.9, R-16.12).
    fn sync_captures(&mut self, role: SyncLambda, frame: &Frame, span: Span) {
        match role {
            SyncLambda::Thread => {
                for id in &frame.captures {
                    let Some(l) = self.local_by_id(*id).cloned() else { continue };
                    if !self.p.transferable(&l.ty) {
                        let msg = format!("{} has type {}, which cannot be transferred to another thread{}", l.name, self.show(&l.ty), self.p.transfer_reason(&l.ty));
                        self.err(span, "R-16.9", msg);
                    }
                }
            }
            SyncLambda::ScopeBody => {
                for id in &frame.scope_shared {
                    if let Some((_, at)) = frame.mut_spans.iter().find(|(r, _)| r == id) {
                        let name = if *id == THIS { "this".to_string() } else { self.local_by_id(*id).map(|l| l.name.clone()).unwrap_or_default() };
                        self.err(*at, "R-16.12", format!("{name} is borrowed by a thread of the scope and cannot be modified in the scope"));
                    }
                }
            }
            SyncLambda::ScopeThread(scope) => {
                let mut ids: Vec<LocalId> = frame.captures.clone();
                for (id, _) in &frame.capture_access {
                    if !ids.contains(id) {
                        ids.push(*id);
                    }
                }
                for id in ids {
                    let mutable = frame.capture_access.iter().any(|(r, m)| *r == id && *m);
                    if id == THIS {
                        let ok = self.self_ty().is_none_or(|t| self.p.transferable(&t));
                        if !ok {
                            self.err(span, "R-16.12", "this cannot be transferred to another thread");
                        } else if mutable {
                            self.err(span, "R-16.12", "A thread of a scope can borrow this only read-only");
                        }
                    } else {
                        let Some(l) = self.local_by_id(id).cloned() else { continue };
                        if l.frame > scope {
                            self.err(span, "R-16.12", format!("{} is declared inside the scope; a thread of the scope can borrow only variables from outside (use an own lambda)", l.name));
                            continue;
                        }
                        if mutable {
                            self.err(span, "R-16.12", format!("A thread of a scope can borrow {} only read-only", l.name));
                            continue;
                        } else if !self.p.transferable(&l.ty) {
                            let msg = format!("{} has type {}, which cannot be transferred to another thread{}", l.name, self.show(&l.ty), self.p.transfer_reason(&l.ty));
                            self.err(span, "R-16.12", msg);
                        }
                    }
                    if scope < self.frames.len() && !self.frames[scope].scope_shared.contains(&id) {
                        self.frames[scope].scope_shared.push(id);
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------ Lambdas

    fn lambda(&mut self, own: bool, params: &[ast::Param], body: &ast::LambdaBody, expected: Option<&Ty>, as_arg: bool, span: Span) -> Ty {
        let ps: Vec<PInfo> = params.iter().map(|p| self.param_info(p)).collect();
        let exp = expected.map(|t| t.unformed().core().clone());
        match exp {
            Some(Ty::Func(fps, r)) => {
                if !own && !as_arg {
                    self.err(span, "R-10.7", "A regular lambda must be passed as an argument or called directly");
                    return Ty::Error;
                }
                // R-10.14: genau die Typen, mit Besitzform (shared, weak), und Markierungen; ein
                // Grundtyp hat keine Besitzform (shared T mit T = i32 ist i32)
                let same = |f: &Ty, l: &Ty| f == l || l.is_error() || (matches!(f.core(), Ty::Prim(_)) && f.unformed() == l.unformed());
                let ok = fps.len() == ps.len() && fps.iter().zip(&ps).all(|(f, l)| f.mode == l.mode && same(&f.ty, &l.ty));
                if !ok {
                    self.err(span, "R-10.14", "The lambda parameters do not match the expected function type");
                    return Ty::Error;
                }
                let ret = if *r == Ty::Void { Ret::Void } else { Ret::Val((*r).clone()) };
                self.lambda_body(own, &ps, body, Some(ret), span);
                Ty::Func(fps, r)
            }
            Some(Ty::Error) => {
                self.lambda_body(own, &ps, body, None, span);
                Ty::Error
            }
            Some(Ty::Param(_)) | None => {
                if !own && !as_arg {
                    self.err(span, "R-10.4", "A regular lambda requires a function type from context");
                    return Ty::Error;
                }
                let mut r = self.lambda_body(own, &ps, body, None, span);
                // Nur das Ergebnis eines Arguments nennt ein Typargument (siehe lambda_body); in
                // jedem anderen Lambda steckte die Slice unbemerkt im abgeleiteten Funktionstyp
                if !as_arg && self.slice_stored(&r, "a return type", span) {
                    r = Ty::Error;
                }
                Ty::Func(ps.iter().map(|p| FParam { ty: p.ty.clone(), mode: p.mode }).collect(), Box::new(r))
            }
            Some(other) => {
                let msg = format!("A lambda is incompatible with {}", self.show(&other));
                self.err(span, "R-10.14", msg);
                Ty::Error
            }
        }
    }

    /// Vermerkt die Erfassungen des zuletzt geprüften own-Lambdas `e` für die Ausführung (R-10.8)
    fn record_lambda(&mut self, e: &ast::Expr, own: bool) {
        if own && self.quiet == 0 {
            let key = self.key(e);
            let caps = std::mem::take(&mut self.last_captures);
            let mut moves = std::mem::take(&mut self.last_capture_moves);
            moves.resize(caps.len(), false);
            self.p.rt.record_captures(key, caps, moves);
        }
    }

    /// Prüft den Rumpf eines Lambdas; liefert den (abgeleiteten) Rückgabetyp.
    fn lambda_body(&mut self, own: bool, ps: &[PInfo], body: &ast::LambdaBody, ret: Option<Ret>, span: Span) -> Ty {
        let inferred = ret.is_none();
        let t = self.lambda_result(own, ps, body, ret, span);
        // R-4.51: auch ein abgeleiteter Rückgabetyp ist keine Slice (bei der Ableitung von
        // Typargumenten bleibt sie sichtbar und wird dort gemeldet)
        if inferred && self.slice_stored(&t, "a return type", span) && self.quiet == 0 {
            return Ty::Error;
        }
        t
    }

    fn lambda_result(&mut self, own: bool, ps: &[PInfo], body: &ast::LambdaBody, ret: Option<Ret>, span: Span) -> Ty {
        // R-6.13: Das Lambda sieht die Fakten an seiner Stelle; sein Rumpf ändert den Stand außen
        // nicht. Ausgenommen ist die Zuweisung eines nullbaren Werts an eine erfasste Variable: Sie
        // hebt deren Verengung außen ab dieser Stelle auf und im Rumpf schon an seinem Anfang, denn
        // das Lambda kann mehrmals laufen. Welche Variablen das sind, zeigen Proben des Rumpfs,
        // solange eine weitere Verengung wegfällt (eine Zuweisung n = m wird nullbar, wenn m es wird).
        let outer = self.flow.clone();
        let outer_loans = std::mem::take(&mut self.loans);
        let sync = self.sync_next.take();
        let first_id = self.next_id;
        let (result, frame) = loop {
            if self.flow.dead || self.flow.nonnull.is_empty() {
                break self.lambda_pass(own, ps, body, ret, span, sync);
            }
            // Hebt der Durchlauf keine Verengung vom Anfang auf, ist er der endgültige (wie `looped`).
            let spec = self.begin_spec();
            let pass = self.lambda_pass(own, ps, body, ret.clone(), span, sync);
            let lost: Vec<LocalId> = pass.1.clears.iter().copied().filter(|id| spec.flow.nonnull.contains(id)).collect();
            if lost.is_empty() {
                self.keep_spec();
                break pass;
            }
            self.undo_spec(spec);
            for id in lost {
                self.flow.unnarrow(id, "R-6.13");
            }
        };
        // Die Variablen des Rumpfs gibt es danach nicht mehr. Ihre Nummern werden wieder frei: Eine Probe
        // und die Prüfung nach ihr vergeben im Rumpf dieselben (`remembered`).
        self.next_id = first_id;
        if let Some(role) = sync {
            self.sync_captures(role, &frame, span);
        }
        self.last_captures = frame.captures.iter().filter_map(|id| self.local_by_id(*id).map(|l| l.name.clone())).collect();
        self.last_capture_moves = vec![false; self.last_captures.len()];
        if frame.capture_access.iter().any(|(id, _)| *id == THIS) {
            self.last_captures.push("this".into());
        }
        self.loans = outer_loans;
        self.flow = outer;
        if !self.flow.dead && !frame.clears.is_empty() {
            for id in &frame.clears {
                self.flow.unnarrow(*id, "R-6.13");
            }
            self.note_loss();
        }
        self.lambda_captures(own, &frame, span);
        result
    }

    /// Ein Durchlauf durch den Rumpf eines Lambdas ab dem aktuellen Stand; liefert den Typ und
    /// den Rahmen des Lambdas.
    fn lambda_pass(&mut self, own: bool, ps: &[PInfo], body: &ast::LambdaBody, ret: Option<Ret>, span: Span, sync: Option<SyncLambda>) -> (Ty, Frame) {
        self.frames.push(Frame::new(ret.clone(), own));
        self.push_scope();
        for (i, p) in ps.iter().enumerate() {
            if self.find_local(&p.name).is_some() {
                self.err(span, "R-8.17", format!("{} shadows a visible variable", p.name));
            }
            if let Some(rest) = p.name.strip_prefix("$lpm_") {
                // M50 (R-10.19): ein zerlegender Parameter ist lesend oder übernimmt (own)
                let mut it = rest.split('_');
                let line = it.next().and_then(|x| x.parse().ok()).unwrap_or(0);
                let col = it.next().and_then(|x| x.parse().ok()).unwrap_or(0);
                let at = Span { line, col };
                self.err(at, "R-10.19", "A destructuring parameter cannot be mut; it is borrowed for reading or taken with own");
            }
            self.new_local(&p.name, p.ty.clone(), LocalKind::Param(p.mode));
            if i == 0 && sync == Some(SyncLambda::ScopeBody) {
                let pid = self.find_local(&p.name).map(|l| l.id);
                self.frame().scope_param = pid;
            }
        }
        let result = match body {
            ast::LambdaBody::Expr(x) => {
                let exp = match &ret {
                    Some(Ret::Val(t)) => Some(t.clone()),
                    _ => None,
                };
                let t = self.expr(x, exp.as_ref());
                match &ret {
                    Some(Ret::Val(r)) => {
                        let r = r.clone();
                        if !self.assignable(&t, &r) {
                            let msg = format!("The lambda returns {}, expected {}", self.show(&t), self.show(&r));
                            self.err(x.span, "R-10.14", msg);
                        } else {
                            // R-10.5: Der Ausdruck wird zurückgegeben wie mit return (R-5.20), auch in der
                            // Besitzform und Zahlenart des Ergebnisses
                            self.store_of(x, r.clone());
                            self.consume(x, &t, &r, "R-5.3", &["R-5.20"]);
                        }
                        r
                    }
                    Some(Ret::Void) => {
                        if t != Ty::Void && !t.is_error() {
                            let msg = format!("The lambda returns {}, expected void", self.show(&t));
                            self.err(x.span, "R-10.14", msg);
                        }
                        Ty::Void
                    }
                    _ if t == Ty::Null => {
                        // R-10.3, R-4.40: null allein nennt keinen Rückgabetyp
                        self.no_value(&t, x, "");
                        Ty::Error
                    }
                    _ => {
                        if t != Ty::Void && !t.is_error() {
                            self.store_of(x, t.clone());
                            self.consume(x, &t, &t, "R-5.3", &["R-5.20"]);
                        }
                        t
                    }
                }
            }
            ast::LambdaBody::Block(b) => {
                let completes = self.block(b);
                match &ret {
                    Some(Ret::Val(r)) => {
                        if completes {
                            self.err(b.end, "R-8.26", "The lambda ends without returning a value");
                        }
                        r.clone()
                    }
                    Some(Ret::Void) => Ty::Void,
                    _ => {
                        // R-10.3: gemeinsamer Typ der return-Werte wie bei ? : (R-8.9); R-10.5: Pflicht zur
                        // Rückgabe wie im Methodenrumpf (R-8.26)
                        let inferred = self.frame().inferred.clone();
                        let any_void = inferred.iter().any(|x| *x == Ty::Void);
                        let mut vals = inferred.into_iter().filter(|x| *x != Ty::Void);
                        let any_val;
                        let mut t = match vals.next() {
                            Some(x) => {
                                any_val = true;
                                x
                            }
                            None => {
                                any_val = false;
                                Ty::Void
                            }
                        };
                        for x in vals {
                            if t.is_error() {
                                break;
                            }
                            t = match self.join(&t, &x, span) {
                                Some(j) => j,
                                None => {
                                    let msg = format!("The return values {} and {} of the lambda have no common type", self.show(&t), self.show(&x));
                                    self.err_also(span, "R-8.9", vec!["R-10.3"], msg);
                                    Ty::Error
                                }
                            };
                        }
                        if any_val && any_void {
                            self.err_also(span, "R-8.26", vec!["R-10.5"], "The lambda returns a value on some paths and none on others");
                            t = Ty::Error;
                        } else if any_val && completes && !t.is_error() {
                            self.err_also(b.end, "R-8.26", vec!["R-10.5"], "The lambda ends without returning a value");
                        }
                        if t == Ty::Null {
                            let at = self.frame().null_at.unwrap_or(span);
                            self.err(at, "R-4.40", "null requires a nullable type from context");
                            t = Ty::Error;
                        }
                        if self.quiet == 0 && !t.is_error() {
                            // Jeder Wert nimmt den gemeinsamen Typ an, sobald er zurückgegeben wird
                            for key in std::mem::take(&mut self.frame().inferred_at).into_iter().flatten() {
                                self.p.rt.record_store(key, t.clone());
                            }
                        }
                        t
                    }
                }
            }
        };
        self.pop_scope();
        (result, self.frames.pop().unwrap())
    }

    /// Erfassung an der Stelle des Lambdas: Loans (R-10.7) und Moves (R-10.8).
    fn lambda_captures(&mut self, own: bool, frame: &Frame, span: Span) {
        self.lambda_access = if own { Vec::new() } else { frame.capture_access.clone() };
        // R-10.7: Ein Lambda leiht die erfassten Variablen, solange es läuft; das darf keinem
        // bestehenden Loan widersprechen (etwa dem Empfänger des Aufrufs, dem es übergeben wird).
        for (id, mutable) in &frame.capture_access {
            let place = Place::var(*id);
            let mutable = *mutable || (own && *id != THIS && self.local_by_id(*id).is_some_and(|l| self.movable(&l.ty) && !l.kind.is_borrow()));
            if let Some(l) = self.loans.iter().rev().find(|l| l.conflicts(mutable, &place)).cloned() {
                let how = if l.mutable { "borrowed mutably" } else { "borrowed read-only" };
                let also = if l.rule == "R-10.7" { Vec::new() } else { vec![l.rule] };
                self.err_also(span, "R-10.7", also, format!("The lambda uses {}, which is currently {how}", l.what));
            }
        }
        // R-10.8: Ein own-Lambda verschiebt erfasste own-Werte in sich.
        if own {
            // Stelle der Variablen in last_captures (dieselbe Reihenfolge wie dort)
            let mut at = 0;
            for &id in &frame.captures {
                let Some(l) = self.local_by_id(id).cloned() else { continue };
                if l.frame <= self.frames.len() && self.movable(&l.ty) && !l.kind.is_borrow() && !self.flow.dead && !self.captured_move(id, span, vec!["R-10.8"]) {
                    self.flow.moved.insert(id, "R-10.8");
                    self.note_loss();
                    if let Some(m) = self.last_capture_moves.get_mut(at) {
                        *m = true;
                    }
                }
                at += 1;
            }
        }
    }

    // ------------------------------------------------------------ Eingebautes

    fn builtin(&self, name: &str, params: Vec<(Ty, Mode)>, ret: Ty, nodiscard: bool) -> MethodInfo {
        let mut_this = matches!(name, "push" | "insert" | "pop" | "remove" | "clear" | "sort" | "sortBy"
            | "append" | "addAll" | "reserve" | "swap");
        MethodInfo {
            name: name.into(),
            owner: usize::MAX,
            params: params.into_iter().enumerate().map(|(i, (ty, mode))| PInfo { name: format!("p{i}"), ty, mode, open: false }).collect(),
            ret: if ret == Ty::Void { Ret::Void } else { Ret::Val(ret) },
            tparams: Vec::new(),
            targs: Vec::new(),
            is_static: false,
            modifier: None,
            nodiscard,
            mut_this,
            access: Access::Public,
            has_body: true,
            span: Span::default(),
            ast: (0, 0, 0),
            wparams: Vec::new(),
            wcons: Vec::new(),
            wargs: Vec::new(),
            via: None,
        }
    }

    /// Eingebaute Methoden der primitiven Typen, von string und der Arrays (R-13.11 bis R-13.13, R-13.16).
    fn builtin_methods(&self, t: &Ty, name: &str) -> Option<Vec<MethodInfo>> {
        let s = Ty::Prim(P::String);
        let b = Ty::Prim(P::Bool);
        let i64t = Ty::Prim(P::I64);
        let r = Mode::Read;
        let m = |n: &str, ps: Vec<(Ty, Mode)>, ret: Ty| vec![self.builtin(n, ps, ret, false)];
        let i32t = Ty::Prim(P::I32);
        Some(match (t, name) {
            // M36 (R-13.101): Zahlen in anderen Basen, Bitfunktionen, Prüfungen der Gleitkommatypen
            (Ty::Prim(p), "toString") if is_integer(*p) => vec![
                self.builtin(name, vec![], s.clone(), false),
                self.builtin(name, vec![(i32t, r)], s, false),
            ],
            (Ty::Prim(p), "popCount" | "leadingZeros" | "trailingZeros") if is_integer(*p) => m(name, vec![], i32t),
            (Ty::Prim(p), "sign") if is_integer(*p) => m(name, vec![], t.clone()),
            (Ty::Prim(P::F32 | P::F64), "isNaN" | "isInfinite" | "isFinite") => m(name, vec![], b),
            (Ty::Prim(P::Char), "digitValue") => m(name, vec![(i32t.clone(), r)], i32t.nullable()),
            // M36 (R-13.98)
            (Ty::Prim(P::String), "lastIndexOf") => vec![
                self.builtin(name, vec![(s.clone(), r)], i64t.clone().nullable(), false),
                self.builtin(name, vec![(s, r), (i64t.clone(), r)], i64t.nullable(), false),
            ],
            (Ty::Prim(P::String), "trimStart" | "trimEnd") => m(name, vec![], s),
            (Ty::Prim(P::String), "isEmpty") => m(name, vec![], b),
            (Ty::Prim(P::String), "chars") => m(name, vec![], Ty::Vector(Box::new(Ty::Prim(P::Char)))),
            (Ty::Prim(P::String), "equalsIgnoreCase") => m(name, vec![(s, r)], b),
            (Ty::Prim(P::String), "compareIgnoreCase") => m(name, vec![(s, r)], i32t),
            (Ty::Prim(_), "toString") => m(name, vec![], s),
            (Ty::Prim(p), "abs") if is_numeric(*p) => m(name, vec![], t.clone()),
            (Ty::Prim(p), "tryAdd" | "trySub" | "tryMul") if is_integer(*p) =>
                m(name, vec![(t.clone(), r)], t.clone().nullable()),
            (Ty::Prim(p), "min" | "max") if is_numeric(*p) => m(name, vec![(t.clone(), r)], t.clone()),
            (Ty::Prim(P::Char), "isLetter" | "isDigit" | "isWhitespace" | "isUpper" | "isLower") => m(name, vec![], b),
            (Ty::Prim(P::Char), "toUpper" | "toLower") => m(name, vec![], t.clone()),
            (Ty::Prim(P::String), "byteAt") => m(name, vec![(i64t, r)], Ty::Prim(P::Byte)),
            (Ty::Prim(P::String), "substring") => m(name, vec![(i64t.clone(), r), (i64t, r)], s),
            (Ty::Prim(P::String), "indexOf") => vec![
                self.builtin(name, vec![(s.clone(), r)], i64t.clone().nullable(), false),
                self.builtin(name, vec![(s, r), (i64t.clone(), r)], i64t.nullable(), false),
            ],
            (Ty::Prim(P::String), "startsWith" | "endsWith" | "contains") => m(name, vec![(s, r)], b),
            (Ty::Prim(P::String), "split") => m(name, vec![(s.clone(), r)], Ty::Vector(Box::new(s))),
            (Ty::Prim(P::String), "trim" | "toUpper" | "toLower") => m(name, vec![], s),
            (Ty::Prim(P::String), "replace") => m(name, vec![(s.clone(), r), (s.clone(), r)], s),
            (Ty::Prim(P::String), "bytes") => m(name, vec![], Ty::Vector(Box::new(Ty::Prim(P::Byte)))),
            (Ty::Vector(e) | Ty::Slice(e), "partitionPoint") => {
                let predicate = Ty::Func(vec![FParam { ty: (**e).clone(), mode: r }], Box::new(b));
                m(name, vec![(predicate, r)], i64t)
            }
            // M37 (R-13.106): wie an T[]
            (Ty::Slice(_) | Ty::Array(..), "isEmpty") => m(name, vec![], b),
            (Ty::Slice(e) | Ty::Array(e, _), "lastIndexOf") => m(name, vec![((**e).clone(), r)], i64t.nullable()),
            (Ty::Vector(e), _) => {
                let e = (**e).clone();
                match name {
                    "push" => m(name, vec![(e, Mode::Own)], Ty::Void),
                    "insert" => m(name, vec![(i64t, r), (e, Mode::Own)], Ty::Void),
                    "pop" => m(name, vec![], e),
                    "remove" => m(name, vec![(i64t, r)], e),
                    "clear" | "sort" => m(name, vec![], Ty::Void),
                    "first" | "last" => {
                        let mut f = self.builtin(name, vec![], e.clone().nullable(), false);
                        f.ret = Ret::Ref(e.nullable(), false);
                        vec![f]
                    }
                    "contains" => m(name, vec![(e, r)], b),
                    "indexOf" => vec![
                        self.builtin(name, vec![(e.clone(), r)], i64t.clone().nullable(), false),
                        self.builtin(name, vec![(e, r), (i64t.clone(), r)], i64t.nullable(), false),
                    ],
                    // M36 (R-13.99, R-13.100)
                    "isEmpty" => m(name, vec![], b),
                    "lastIndexOf" => m(name, vec![(e, r)], i64t.nullable()),
                    "append" => m(name, vec![(t.clone(), Mode::Own)], Ty::Void),
                    "addAll" => m(name, vec![(Ty::Slice(Box::new(e)), r)], Ty::Void),
                    "reserve" => m(name, vec![(i64t, r)], Ty::Void),
                    "swap" => m(name, vec![(i64t.clone(), r), (i64t, r)], Ty::Void),
                    "sortBy" => {
                        let f = Ty::Func(vec![FParam { ty: e.clone(), mode: r }, FParam { ty: e, mode: r }], Box::new(Ty::Prim(P::I32)));
                        m(name, vec![(f, r)], Ty::Void)
                    }
                    _ => return None,
                }
            }
            _ => return None,
        })
    }

    /// Constraints eingebauter Methoden: `sort` verlangt Comparable, `contains`/`indexOf` Equatable.
    /// where-Schranken der gewählten Methode gegen die Typargumente des Empfängers (R-7.30, R-7.26)
    fn check_where(&mut self, m: &MethodInfo, span: Span) {
        for (i, wp) in m.wparams.iter().enumerate() {
            if !self.where_fails(m, i) {
                continue;
            }
            let arg = m.wargs.get(i).cloned().unwrap_or(Ty::Param(*wp));
            match &m.wcons[i] {
                None => {
                    let msg = format!("{} has no accessible parameterless constructor (new()), required by {}", self.show(&arg), m.name);
                    self.err(span, "R-7.25", msg);
                }
                Some(c) => {
                    let msg = format!("{} does not satisfy {}, required by {}{}", self.show(&arg), self.show(c), m.name, self.p.transfer_blocker(&arg, c));
                    self.err(span, "R-7.26", msg);
                }
            }
        }
    }

    /// Verletzt der Empfänger die `i`-te Schranke aus der where-Klausel von `m`?
    fn where_fails(&self, m: &MethodInfo, i: usize) -> bool {
        let arg = m.wargs.get(i).cloned().unwrap_or(Ty::Param(m.wparams[i]));
        !arg.is_error()
            && match &m.wcons[i] {
                None => !self.p.satisfies_new(&arg),
                Some(c) => !self.p.satisfies(&arg, c),
            }
    }

    fn builtin_constraints(&mut self, t: &Ty, name: &str, span: Span) {
        let e = match t {
            Ty::Vector(e) => e,
            Ty::Slice(e) | Ty::Array(e, _) if name == "lastIndexOf" => e,
            _ => return,
        };
        let (mixin, rule) = match name {
            "sort" => ("cres.core.Comparable", "R-13.16"),
            "contains" | "indexOf" | "lastIndexOf" => ("cres.core.Equatable", "R-13.16"),
            "addAll" => {
                // R-13.100: addAll kopiert und verhält sich wie mit where T : Copyable deklariert
                // (R-7.26); Elemente, die verschoben werden müssten, gehen nur mit append
                if self.movable(e) {
                    let msg = format!("{} does not satisfy Copyable, required by addAll; use append", self.show(e));
                    self.err(span, "R-7.26", msg);
                }
                return;
            }
            _ => return,
        };
        if let Some(md) = self.p.std_def(mixin) {
            let m = Ty::Named(md, vec![(**e).clone()]);
            if !self.p.satisfies(e, &m) {
                let msg = format!("{name} requires that {} satisfy {}", self.show(e), mixin.trim_start_matches("cres.core."));
                self.err(span, rule, msg);
            }
        }
    }

    fn builtin_statics(&self, p: P, name: &str) -> Option<Vec<MethodInfo>> {
        let s = Ty::Prim(P::String);
        let r = Mode::Read;
        Some(match (p, name) {
            // mit Basis nur für Ganzzahlen (R-13.101)
            (p, "parse") if is_integer(p) => vec![
                self.builtin(name, vec![(s.clone(), r)], Ty::Prim(p), true),
                self.builtin(name, vec![(s, r), (Ty::Prim(P::I32), r)], Ty::Prim(p), true),
            ],
            (p, "tryParse") if is_integer(p) => vec![
                self.builtin(name, vec![(s.clone(), r)], Ty::Prim(p).nullable(), true),
                self.builtin(name, vec![(s, r), (Ty::Prim(P::I32), r)], Ty::Prim(p).nullable(), true),
            ],
            (p, "parse") if is_numeric(p) => vec![self.builtin(name, vec![(s, r)], Ty::Prim(p), true)],
            (p, "tryParse") if is_numeric(p) => vec![self.builtin(name, vec![(s, r)], Ty::Prim(p).nullable(), true)],
            (P::String, "join") => vec![self.builtin(name, vec![(s.clone(), r), (Ty::Slice(Box::new(s.clone())), r)], s, false)],
            (P::String, "fromUtf8") => vec![self.builtin(name, vec![(Ty::Slice(Box::new(Ty::Prim(P::Byte))), r)], s, false)],
            _ => return None,
        })
    }

    /// R-5.9 an den eingebauten Funktionen: `take` und `replace` leihen ihren Ort veränderbar, alle
    /// anderen Argumente werden gelesen oder übernommen.
    fn builtin_mut(&mut self, name: &str, args: &[ast::Arg]) {
        for (i, a) in args.iter().enumerate() {
            let wants = i == 0 && matches!(name, "take" | "replace");
            if wants && !a.borrow_mut {
                self.err(a.expr.span, "R-5.9", format!("{name} changes its first argument in place, so the argument requires mut"));
            } else if a.borrow_mut && !wants {
                self.err(a.expr.span, "R-5.9", format!("{name} does not change this argument, so mut is not allowed here"));
            }
        }
    }

    /// print, assert, fail, take, replace, same (R-13.21, R-6.10, R-9.19, V-3, R-4.24).
    fn builtin_function(&mut self, name: &str, args: &[ast::Arg], span: Span) -> Option<(Ty, CallFacts)> {
        if matches!(name, "print" | "fail" | "assert" | "take" | "replace" | "same") {
            self.builtin_mut(name, args);
        }
        let plain = CallFacts { nodiscard: false, func_value: false, never_returns: false };
        let expect = |c: &mut Self, n: usize| {
            if args.len() != n {
                let noun = if n == 1 { "argument" } else { "arguments" };
                c.err(span, "R-8.16", format!("{name} expects {n} {noun}"));
            }
        };
        let s = Ty::Prim(P::String);
        match name {
            "print" => {
                expect(self, 1);
                for a in args {
                    let t = self.expr(&a.expr, Some(&s));
                    self.require(&t, &s, a.expr.span, Some(&a.expr));
                }
                Some((Ty::Void, plain))
            }
            "assert" => {
                expect(self, 2);
                let facts = args.first().map(|a| self.cond(&a.expr));
                let after = self.flow.clone();
                if let Some(a) = args.get(1) {
                    let t = self.expr(&a.expr, Some(&s));
                    self.require(&t, &s, a.expr.span, Some(&a.expr));
                }
                // Den Text braucht nur ein Programm, das hier endet: Weiter geht es mit dem Stand davor.
                self.flow = after;
                // R-6.10: Nach assert gilt W(c).
                if let Some((w, _)) = facts {
                    self.flow.narrow(&w);
                }
                Some((Ty::Void, plain))
            }
            "fail" => {
                expect(self, 1);
                for a in args {
                    let t = self.expr(&a.expr, Some(&s));
                    self.require(&t, &s, a.expr.span, Some(&a.expr));
                }
                Some((Ty::Void, CallFacts { never_returns: true, ..plain }))
            }
            "take" => {
                expect(self, 1);
                let t = args.first().map(|a| self.field_arg(a)).unwrap_or(Ty::Error);
                // M55: für eine Variable zählt der deklarierte Typ, auch wenn sie verengt ist; danach
                // ist sie null und nicht mehr verengt (R-6.11)
                let declared = args.first().is_some_and(|a| self.declared_nullable(&a.expr, &t));
                if !t.is_error() && !matches!(t.unformed(), Ty::Nullable(_)) && !declared {
                    self.err(span, "R-5.7", "take requires a nullable field");
                }
                if let Some(a) = args.first() {
                    self.no_borrowed_object(&a.expr);
                    if let Some(id) = self.local_id_of(&a.expr) {
                        self.assigned(id, &Ty::Null);
                    }
                }
                Some((t, CallFacts { nodiscard: false, ..plain }))
            }
            "replace" => {
                expect(self, 2);
                // Eine Variable nimmt wie bei x = e jeden Wert ihres deklarierten Typs auf, auch wenn sie
                // verengt ist, und ist danach nach R-6.11 verengt; heraus kommt der alte Wert.
                let var = args.first().and_then(|a| self.local_id_of(&a.expr));
                // R-8.4: zuerst das Ziel, dann der neue Wert; eine Variable wird erst beim Austausch gelesen
                let mut old = Ty::Error;
                let mut narrowed = None;
                if let (Some(a), None) = (args.first(), var) {
                    old = self.field_arg(a);
                    self.no_borrowed_object(&a.expr);
                    narrowed = self.narrowed_root(&a.expr);
                }
                let t = var.and_then(|id| self.local_by_id(id)).map_or_else(|| old.clone(), |l| l.ty.clone());
                let from = self.loans.len();
                if let Some(a) = args.first() {
                    self.lend_choice(&a.expr, false);
                }
                let lent = from..self.loans.len();
                let mut v = Ty::Error;
                if let Some(a) = args.get(1) {
                    v = self.expr(&a.expr, Some(&t));
                    self.require(&v, &t, a.expr.span, Some(&a.expr));
                    self.consume(&a.expr, &v, &t, "R-5.3", &["R-5.7"]);
                }
                self.loans.drain(lent);
                match (args.first(), var) {
                    (Some(a), Some(id)) => {
                        old = self.field_arg(a);
                        self.no_borrowed_object(&a.expr);
                        self.assigned(id, &v);
                    }
                    (Some(a), None) => self.moved_target(&a.expr, narrowed, "the new value"),
                    _ => {}
                }
                Some((old, plain))
            }
            "same" => {
                expect(self, 2);
                // R-5.9: Beide sind lesend geliehen wie Argumente.
                let id = self.begin_call();
                for a in args {
                    let t = self.expr(&a.expr, None);
                    if !matches!(t.unformed().core(), Ty::Prim(_)) {
                        self.lend_sources(&a.expr, Until::Call(id), "R-5.9");
                    }
                }
                self.end_call(id);
                Some((Ty::Prim(P::Bool), plain))
            }
            _ => None,
        }
    }
}

impl Checker<'_> {
    /// M55: `replace` und `take` ersetzen wie eine Zuweisung hinter einem Borrow nur einen kopierbaren
    /// Wert (R-8.19, R-5.12): kein Objekt eines `mut`-Parameters, einer `ref mut`-Variable, einer
    /// `mut`-Schleifenvariable oder eines Ergebnisses `ref mut T`. Auch `x as C` ist ein Borrow auf das
    /// Objekt (R-4.23) und kein Ort, an dem ein `C?` steht.
    fn no_borrowed_object(&mut self, e: &ast::Expr) {
        let mut x = e;
        while let E::Paren(y) = &x.kind {
            x = y;
        }
        match &x.kind {
            E::Name(n) if !n.name.starts_with('$') => {
                if let Some(l) = self.find_local(&n.name).cloned() {
                    if matches!(l.kind, LocalKind::Param(Mode::Mut) | LocalKind::Bound(true) | LocalKind::Loop(true) | LocalKind::Ref(true))
                        && !self.replaceable(&l.ty)
                    {
                        self.err_also(x.span, "R-8.19", vec!["R-5.12"], format!("{} is a borrow, so the object cannot be replaced", n.name));
                    }
                }
            }
            E::Call { .. } => {
                let t = self.probe(|c| c.expr(x, None));
                if self.ref_calls.get(&x.span).is_some_and(|r| r.mutable) && !self.replaceable(&t) {
                    self.err_also(x.span, "R-8.19", vec!["R-5.12"], format!("the result of {} is a borrow, so the object cannot be replaced", expr_text(x)));
                }
            }
            E::As { .. } => self.err_also(x.span, "R-8.19", vec!["R-5.12"], "the result of as is a borrow, so the object cannot be replaced"),
            _ => {}
        }
    }

    /// Das Feld in `take(mut x.f)` und `replace(mut x.f, v)`: ein Ort, der verändert wird (R-5.7).
    fn field_arg(&mut self, a: &ast::Arg) -> Ty {
        let t = self.expr(&a.expr, None);
        let xp = self.path_of(&a.expr);
        if xp.safe_step() {
            // M59 (R-6.16): ein Ausdruck mit ?. ist kein Ort, auch nicht für replace und take
            self.err_also(a.expr.span, "R-5.7", vec!["R-6.16"], format!("{} contains ?. and cannot be passed with mut", expr_text(&a.expr)));
            return Ty::Error;
        }
        if self.static_element(&xp) {
            self.err(a.expr.span, "R-8.18", format!("{} is part of a static constant", expr_text(&a.expr)));
            return t;
        }
        if let Some(pl) = xp.place() {
            self.writable(&pl, a.expr.span, "R-5.7", true);
            self.access(&pl, true, a.expr.span);
        } else if !t.is_error() {
            self.writable_value(&a.expr, a.expr.span, "R-5.7", WriteVia::Arg, true);
        }
        t
    }
}

/// M59: Zugriffspfad eines Ausdrucks (Kapitel 5, Abschnitt 3.1): die Wurzel mit ihrer Art und die
/// Schritte von der Wurzel zum Ort. `Checker::path_of` bestimmt ihn in einem einzigen Abstieg durch
/// den Syntaxbaum; Schreibrecht, Leihen und die Fragen nach `?.`, `as`, Bereich und Auswahl sind
/// Abfragen auf dieser Form. Gleichwertig zu `AccessPath` in
/// cres-compiler/front/src/compiler/sema/AccessPath.cres (dort ohne Verweise in den Syntaxbaum:
/// Was hier `object`, `index` und `root_expr` liefern, bestimmt `pathSel` dort auf Wunsch).
struct AccessPath<'e> {
    root: PathRoot<'e>,
    /// der Ausdruck an der Wurzel
    root_expr: &'e ast::Expr,
    steps: Vec<Step<'e>>,
}

/// Art der Wurzel eines Pfads
#[derive(Clone, Copy)]
enum PathRoot<'e> {
    /// lokale Variable oder Parameter
    Local(LocalId),
    This,
    /// Feld von this ohne this
    Field(&'e str),
    /// statische Konstante mit Klasse (K::C)
    Static,
    /// statische Konstante der eigenen Klasse ohne Klasse (C im Rumpf)
    StaticName,
    /// ein anderer Name (unbekannt, oder ein Feld in einer statischen Methode)
    Name,
    /// Aufruf; ob er ref T oder ref mut T liefert, sagt `Checker::ref_bits_of`
    Call,
    /// b ? x : y oder x ?? y: eine der beiden Seiten
    Choice(&'e ast::Expr, &'e ast::Expr),
    /// jeder andere Ausdruck: ein Zwischenwert
    Temp,
}

/// Schritt von einem Ort zum nächsten; eine Klammer ist kein Schritt
#[derive(Clone, Copy, PartialEq, Eq)]
enum PathStep {
    /// Feld x.f
    Field,
    /// Tupelelement t.0
    Elem,
    /// Element a[i]
    Index,
    /// Bereich a[i..j]
    Range,
    /// x as C
    As,
}

struct Step<'e> {
    kind: PathStep,
    /// der Schritt ist ein ?.
    safe: bool,
    /// Abschnitt des Orts wie in `Place`: der Feldname, "$0" für ein Tupelelement, "[]" für ein Element
    seg: &'e str,
    /// der Ausdruck unter dem Schritt
    object: &'e ast::Expr,
}

impl AccessPath<'_> {
    /// Beginnt der Pfad an einer Variable, an this oder an einem Feld von this?
    fn place_root(&self) -> bool {
        matches!(self.root, PathRoot::Local(_) | PathRoot::This | PathRoot::Field(_))
    }

    /// Beginnt der Pfad an einem Namen oder an einer statischen Konstante mit Klasse?
    fn named_root(&self) -> bool {
        matches!(self.root, PathRoot::Local(_) | PathRoot::Field(_) | PathRoot::Static | PathRoot::StaticName | PathRoot::Name)
    }

    fn has(&self, k: PathStep) -> bool {
        self.steps.iter().any(|s| s.kind == k)
    }

    /// Zahl der Schritte vor dem ersten as oder Bereich: So weit reicht der Ort des Kalküls
    fn place_length(&self) -> usize {
        self.steps.iter().position(|s| matches!(s.kind, PathStep::As | PathStep::Range)).unwrap_or(self.steps.len())
    }

    /// Beginn des obersten Stücks: der Index hinter dem letzten as (stop_as) oder Bereich (stop_range)
    fn top_from(&self, stop_as: bool, stop_range: bool) -> usize {
        self.steps.iter().rposition(|s| (stop_as && s.kind == PathStep::As) || (stop_range && s.kind == PathStep::Range)).map_or(0, |i| i + 1)
    }

    /// Der Ort aus der Wurzel und den ersten n Schritten (Kapitel 5: Variable und Felder)
    fn prefix(&self, n: usize) -> Place {
        let mut p = match self.root {
            PathRoot::Local(id) => Place::var(id),
            PathRoot::Field(name) => Place::var(THIS).child(name),
            _ => Place::var(THIS),
        };
        p.path.extend(self.steps[..n].iter().map(|s| s.seg.to_string()));
        p
    }

    /// Sind die ersten n Schritte ein Ort (Variable, this, Feld, Element oder Tupelelement, auch
    /// über ?.; kein as und kein Bereich auf dem Weg)?
    fn place_up_to(&self, n: usize) -> bool {
        self.place_root() && n <= self.place_length()
    }

    /// Der Ausdruck als Ort, wenn er einer ist
    fn place(&self) -> Option<Place> {
        self.place_up_to(self.steps.len()).then(|| self.prefix(self.steps.len()))
    }

    /// Der Ort, an dem der Pfad beginnt: der längste Anfang, der ein Ort ist. Auf ihm liegt das
    /// Schreibrecht und die Leihe, wenn über einen Bereich oder ein as geschrieben oder gebunden wird
    fn start_place(&self) -> Option<Place> {
        self.place_root().then(|| self.prefix(self.place_length()))
    }

    /// Der Ort unter den as am Ende des Ausdrucks ((x.f as C) ist für ref der Ort x.f)
    fn place_below_as(&self) -> Option<Place> {
        let mut n = self.steps.len();
        while n > 0 && self.steps[n - 1].kind == PathStep::As {
            n -= 1;
        }
        self.place_up_to(n).then(|| self.prefix(n))
    }

    /// Kein Bereich auf dem Pfad
    fn no_range(&self) -> bool {
        !self.has(PathStep::Range)
    }

    /// Bis zur Wurzel nur Elemente, Indizes, Bereiche und as, kein Feld (R-8.19: Ein solcher Pfad
    /// unter einem Zwischenwert ist kein Ziel und kein mut-Argument)
    fn no_field(&self) -> bool {
        !self.has(PathStep::Field)
    }

    /// Sind die ersten n Schritte lauter Tupelelemente (index: oder Elemente mit Index)? So sieht
    /// ein Teil einer statischen Konstante aus.
    fn elems_up_to(&self, n: usize, index: bool) -> bool {
        self.steps[..n].iter().all(|s| s.kind == PathStep::Elem || (index && s.kind == PathStep::Index))
    }

    /// M54 (R-6.16): Geht der Ort über einen sicheren Zugriff ?. (ab dem letzten as oder Bereich)? Ein
    /// Bereich hinter ?. zählt mit: Er ist selbst ein Glied der Kette
    fn safe_step(&self) -> bool {
        self.steps[self.top_from(true, true).saturating_sub(1)..].iter().any(|s| s.safe)
    }

    /// Hat der Pfad ein ?. oder ein as (ab dem letzten Bereich)?
    fn indirect(&self) -> bool {
        self.steps[self.top_from(false, true)..].iter().any(|s| s.safe || s.kind == PathStep::As)
    }

    /// Geht der Ort über ein Element mit Index (a[i], a[i].f; ab dem letzten as oder Bereich)?
    fn index_step(&self) -> bool {
        self.steps[self.top_from(true, true)..].iter().any(|s| s.kind == PathStep::Index)
    }
}

/// Text eines einfachen Ausdrucks für Meldungen.
fn expr_text(e: &ast::Expr) -> String {
    match &e.kind {
        E::Name(n) => n.name.clone(),
        E::This => "this".into(),
        E::Paren(x) => expr_text(x),
        // M54: ein Tupelelement heißt wie geschrieben (t.0)
        E::Member { object, name, safe, cont } => format!("{}{}{}", expr_text(object), if *safe && !*cont { "?." } else { "." }, name.name.strip_prefix('$').filter(|x| x.starts_with(|c: char| c.is_ascii_digit())).unwrap_or(&name.name)),
        E::Index { object, .. } => format!("{}[…]", expr_text(object)),
        E::Call { callee, .. } => format!("{}(…)", expr_text(callee)),
        // M54: K::C
        E::Static(sr) => match &sr.owner {
            ast::StaticOwner::Named(t) if !t.name.parts.is_empty() => format!("{}::{}", t.name.parts[t.name.parts.len() - 1].name, sr.member.name),
            _ => sr.member.name.clone(),
        },
        _ => "the expression".into(),
    }
}

//// Teilausdruck, der zur Laufzeit Code ausführen würde: Aufruf, Erzeugung, Lambda, `++`/`--` (R-7.3)
fn runs_code(e: &ast::Expr) -> Option<Span> {
    let sub = |x: &ast::Expr| runs_code(x);
    match &e.kind {
        E::Call { .. } | E::New { .. } | E::Lambda { .. } | E::PostInc(_) | E::PostDec(_) => Some(e.span),
        E::Unary { op: ast::UnaryOp::PreInc | ast::UnaryOp::PreDec, .. } => Some(e.span),
        E::Literal(_) | E::Name(_) | E::This | E::Base | E::Static(_) => None,
        E::Paren(x) | E::Copy(x) | E::Cast { expr: x, .. } | E::Unary { expr: x, .. } | E::As { expr: x, .. } => sub(x),
        E::Member { object, .. } => sub(object),
        E::Tuple(xs) | E::Array(xs) => xs.iter().find_map(sub),
        E::Binary { left, right, .. } | E::Coalesce { left, right } => sub(left).or_else(|| sub(right)),
        E::Index { object, index, .. } => sub(object).or_else(|| sub(index)),
        E::Conditional { cond, then, otherwise } => sub(cond).or_else(|| sub(then)).or_else(|| sub(otherwise)),
        E::Slice { object, from, to, .. } => sub(object).or_else(|| from.as_deref().and_then(sub)).or_else(|| to.as_deref().and_then(sub)),
    }
}

/// Steht in `e` ein leeres Array-Literal, dessen Elementtyp erst der erwartete Typ vorgibt (R-4.32)?
fn ends_empty(e: &ast::Expr) -> bool {
    match &e.kind {
        E::Array(xs) => xs.is_empty() || xs.iter().any(ends_empty),
        E::Tuple(xs) => xs.iter().any(ends_empty),
        E::Paren(x) => ends_empty(x),
        E::Conditional { then: a, otherwise: b, .. } | E::Coalesce { left: a, right: b } => ends_empty(a) || ends_empty(b),
        _ => false,
    }
}

pub fn unescape(s: &str) -> String {
    let mut out = String::new();
    let mut it = s.chars().peekable();
    while let Some(c) = it.next() {
        if c != '\\' {
            out.push(c);
            continue;
        }
        match it.next() {
            Some('n') => out.push('\n'),
            Some('t') => out.push('\t'),
            Some('r') => out.push('\r'),
            Some('0') => out.push('\0'),
            Some('u') => {
                let mut hex = String::new();
                if it.peek() == Some(&'{') {
                    it.next();
                    for c in it.by_ref() {
                        if c == '}' {
                            break;
                        }
                        hex.push(c);
                    }
                } else {
                    for _ in 0..4 {
                        if let Some(c) = it.next() {
                            hex.push(c);
                        }
                    }
                }
                if let Some(ch) = u32::from_str_radix(&hex, 16).ok().and_then(char::from_u32) {
                    out.push(ch);
                }
            }
            Some(o) => out.push(o),
            None => {}
        }
    }
    out
}

/// Schlüssel einer Marke nach ihrem Wert (R-8.24): 0 und -0, 7 und 0x7 sind dieselbe Marke.
fn case_key(negative: bool, lit: &ast::Literal) -> String {
    let text = match lit {
        ast::Literal::Int(v) => match int_value(v) {
            Some(0) => return "0".to_string(),
            Some(v) => v.to_string(),
            None => String::new(),
        },
        // Literale mit gleichem Wert sind dieselbe Marke, gleich wie sie geschrieben sind (R-8.24)
        ast::Literal::Str(s) | ast::Literal::Char(s) => unescape(s),
        ast::Literal::Float(s) => s.clone(),
        other => format!("{other:?}"),
    };
    if negative { format!("-{text}") } else { text }
}

fn assign_op_text(op: ast::AssignOp) -> &'static str {
    match op {
        ast::AssignOp::Assign => "=",
        ast::AssignOp::Add => "+=",
        ast::AssignOp::Sub => "-=",
        ast::AssignOp::Mul => "*=",
        ast::AssignOp::Div => "/=",
        ast::AssignOp::Rem => "%=",
    }
}

/// M54: Abschnitt eines Orts, der ein Tupelelement ist ($0, $1, …)
fn is_element_seg(s: &str) -> bool {
    s.len() > 1 && s.starts_with('$') && s.as_bytes()[1].is_ascii_digit()
}

/// Der Ausdruck vor dem letzten `?.` der Kette, deren Glied `e` ist, wenn bis dorthin nur Felder,
/// Elemente und Bereiche liegen; ein Aufruf dazwischen ist selbst der Anfang des Pfads (R-8.4)
fn safe_operand(e: &ast::Expr) -> Option<&ast::Expr> {
    match &e.kind {
        E::Member { object, safe: true, cont: false, .. } => Some(object),
        E::Member { object, cont: true, .. } | E::Index { object, cont: true, .. } | E::Slice { object, cont: true, .. } => safe_operand(object),
        _ => None,
    }
}

fn has_safe_access(e: &ast::Expr) -> bool {
    match &e.kind {
        E::Member { safe: true, .. } | E::Index { cont: true, .. } | E::Slice { cont: true, .. } => true,
        E::Member { object, .. } => has_safe_access(object),
        E::Call { callee, .. } => has_safe_access(callee),
        E::Paren(x) => has_safe_access(x),
        _ => false,
    }
}

enum ArgShape {
    Ty(Ty),
    /// Wert und Dezimalziffern des Literals
    Int(i128, String),
    /// Text des Literals ohne Vorzeichen
    Float(String),
    Null,
    /// Parameter des Lambdas und, wo eine Variante ihn braucht, sein Rückgabetyp
    Lambda(Vec<PInfo>, Option<Ty>),
}

/// Ein normales Lambda, auch in Klammern (R-10.7)
fn regular_lambda(e: &ast::Expr) -> bool {
    matches!(unparen(e).kind, E::Lambda { own: false, .. })
}

fn lambda_type(ps: &[PInfo], ret: &Ty) -> Ty {
    Ty::Func(ps.iter().map(|p| FParam { ty: p.ty.clone(), mode: p.mode }).collect(), Box::new(ret.clone()))
}

/// Kommt in `t` einer der Typ-Parameter vor?
fn ty_mentions(t: &Ty, tps: &[ParamId]) -> bool {
    match t {
        Ty::Param(p) => tps.contains(p),
        Ty::Named(_, xs) | Ty::Tuple(xs) => xs.iter().any(|x| ty_mentions(x, tps)),
        Ty::Vector(x) | Ty::Array(x, _) | Ty::Slice(x) | Ty::Nullable(x) | Ty::Formed(_, x) => ty_mentions(x, tps),
        Ty::Func(ps, r) => ps.iter().any(|p| ty_mentions(&p.ty, tps)) || ty_mentions(r, tps),
        _ => false,
    }
}

/// Der Ausdruck, den ein Lambda mit Ausdrucksrumpf liefert; bei zerlegenden Parametern steht er in
/// einem erzeugten Block (R-10.19)
fn lambda_expr(e: &ast::Expr) -> Option<&ast::Expr> {
    match &e.kind {
        E::Lambda { body: ast::LambdaBody::Expr(x), .. } => Some(x),
        E::Lambda { body: ast::LambdaBody::Block(b), .. } => match &b.stmts.last()?.kind {
            S::Return { lam: true, value, .. } => value.as_ref(),
            _ => None,
        },
        _ => None,
    }
}

/// Der weiteste Typ unter den Zahlliteralen, aus denen `e` auch über `?:` und `??` nur kommen kann
/// (R-4.44), wie bei `widest_number`. `left`: `e` steht links von `??`, und `null` zählt nicht.
fn number_choice(e: &ast::Expr, left: bool) -> Option<u8> {
    match &unparen(e).kind {
        E::Conditional { then: a, otherwise: b, .. } => Some(number_choice(a, left)?.max(number_choice(b, left)?)),
        E::Coalesce { left: a, right: b } => Some(number_choice(a, true)?.max(number_choice(b, left)?)),
        E::Literal(ast::Literal::Null) if left => Some(0),
        _ => literal_info(e).map(|(float, v)| if float { 3 } else if default_int(v) == P::I64 { 2 } else { 1 }),
    }
}

/// Der weiteste Typ unter den Zahlliteralen, die in `e` an den Stellen von `tp` im Parametertyp
/// stehen, auch in einer Auswahl, in Array- und Tupel-Literalen und als Ergebnis eines Lambdas mit
/// Ausdrucksrumpf (R-4.44): 0 keines, 1 `i32`, 2 `i64` (eines passt nicht in `i32`), 3 `f64` (ein
/// Gleitkommaliteral). `None`: Dort steht auch etwas anderes als eine Zahl. `null` nennt nirgends etwas.
fn widest_number(param: &Ty, e: &ast::Expr, tp: ParamId) -> Option<u8> {
    let e = unparen(e);
    let param = match param.unformed() {
        Ty::Nullable(x) => x.unformed(),
        t => t,
    };
    if let (Ty::Func(_, r), Some(x)) = (param, lambda_expr(e)) {
        return widest_number(r, x, tp);
    }
    let parts: Vec<(&Ty, &ast::Expr)> = match (param, &e.kind) {
        (_, E::Literal(ast::Literal::Null)) => return Some(0),
        (Ty::Param(x), _) if *x == tp => return number_choice(e, false),
        (Ty::Vector(t) | Ty::Slice(t) | Ty::Array(t, _), E::Array(xs)) => xs.iter().map(|x| (&**t, x)).collect(),
        (Ty::Tuple(ts), E::Tuple(xs)) if ts.len() == xs.len() => ts.iter().zip(xs).collect(),
        _ => return if ty_mentions(param, &[tp]) { None } else { Some(0) },
    };
    parts.into_iter().try_fold(0, |widest, (t, x)| Some(widest_number(t, x, tp)?.max(widest)))
}

/// Der weiteste Typ unter den Zahlliteralen, mit denen das Argument `e` den Typ-Parameter `tp` nennt
/// (R-4.44), wie bei `widest_number`. Von einem Tupel-Literal zählt jedes Element für sich: In `(1, x)`
/// nennt die 1 `T` auch dann, wenn `x` ihn nicht nennt.
fn widest_named(param: &Ty, e: &ast::Expr, tp: ParamId) -> u8 {
    let inner = match param.unformed() {
        Ty::Nullable(x) => x.unformed(),
        t => t,
    };
    match (inner, &unparen(e).kind) {
        (Ty::Tuple(ts), E::Tuple(xs)) if ts.len() == xs.len() => ts.iter().zip(xs).map(|(t, x)| widest_named(t, x, tp)).max().unwrap_or(0),
        _ => widest_number(param, e, tp).unwrap_or(0),
    }
}

/// Eine Variante, die zu den Argumenten passt: mit ihren Typargumenten, dem Rang je Argument (R-7.17) und
/// ob die Typargumente ihre Schranken erfüllen (R-7.26)
type Viable = (MethodInfo, Vec<u8>, bool);

enum Receiver {
    This,
    Object,
    Static,
    Builtin(Ty),
}

fn op_str(op: B) -> &'static str {
    match op {
        B::Mul => "*",
        B::Div => "/",
        B::Rem => "%",
        B::Add => "+",
        B::Sub => "-",
        B::Shl => "<<",
        B::Shr => ">>",
        B::Lt => "<",
        B::Gt => ">",
        B::Le => "<=",
        B::Ge => ">=",
        B::Eq => "==",
        B::Ne => "!=",
        B::BitAnd => "&",
        B::BitXor => "^",
        B::BitOr => "|",
        B::And => "&&",
        B::Or => "||",
    }
}

/// Bindet Typ-Parameter einer generischen Methode an die Typen der Argumente. `formed`: `shared` und
/// `weak` gehören zum Typ, den `arg` nennt. In einem Teil eines Typs ist das immer so (`T[]` mit
/// `shared P[]`: `T = shared P`).
fn unify(p: &Program, param: &Ty, arg: &Ty, tps: &[ParamId], formed: bool, map: &mut HashMap<ParamId, Ty>) {
    match (param, arg) {
        (Ty::Nullable(x), Ty::Nullable(y)) if formed => return unify(p, x, y, tps, formed, map),
        (Ty::Nullable(x), y) if formed => return unify(p, x, y, tps, formed, map),
        (Ty::Param(x), Ty::Formed(..)) if formed => {
            if tps.contains(x) {
                map.entry(*x).or_insert_with(|| arg.clone());
            }
            return;
        }
        _ => {}
    }
    // R-4.44: Ein Wert, der null sein kann, nennt dasselbe wie ohne das ?; ob er passt, zeigt die Übergabe
    let arg = match (param.unformed(), arg.unformed()) {
        (Ty::Nullable(_) | Ty::Param(_), a) => a,
        (_, Ty::Nullable(y)) => y.unformed(),
        (_, a) => a,
    };
    match (param.unformed(), arg) {
        (Ty::Param(x), a) if tps.contains(x) => {
            // null nennt keinen Typ (R-4.40)
            if !a.is_error() && *a != Ty::Null {
                map.entry(*x).or_insert_with(|| a.clone());
            }
        }
        (Ty::Nullable(x), Ty::Nullable(y)) => unify(p, x, y, tps, formed, map),
        (Ty::Nullable(x), y) => unify(p, x, y, tps, formed, map),
        (Ty::Vector(x) | Ty::Slice(x) | Ty::Array(x, _), Ty::Vector(y) | Ty::Slice(y) | Ty::Array(y, _)) => unify(p, x, y, tps, true, map),
        (Ty::Tuple(xs), Ty::Tuple(ys)) if xs.len() == ys.len() => {
            for (x, y) in xs.iter().zip(ys) {
                unify(p, x, y, tps, true, map);
            }
        }
        (Ty::Func(xs, xr), Ty::Func(ys, yr)) if xs.len() == ys.len() => {
            for (x, y) in xs.iter().zip(ys) {
                unify(p, &x.ty, &y.ty, tps, true, map);
            }
            unify(p, xr, yr, tps, true, map);
        }
        // R-4.44: eine Zahl oder ein String an `Equatable<T>` oder `Comparable<T>`
        (Ty::Named(d, xs), a @ Ty::Prim(_)) if xs.len() == 1 && p.satisfies(a, &Ty::Named(*d, vec![a.clone()])) => unify(p, &xs[0], a, tps, true, map),
        (Ty::Named(d, xs), a @ (Ty::Named(..) | Ty::Param(_))) => {
            // Importiert die Klasse das Mixin mit verschiedenen Typargumenten (R-7.20), legt das
            // Argument einen Typ-Parameter nur an einer Stelle fest, die in allen gleich ist (R-7.28).
            // Ein Wert von einem Typ-Parameter hat die Mixins seiner Schranken (R-7.24)
            let from = if let Ty::Param(q) = a { p.constraints_of(*q) } else { vec![a.clone()] };
            let all: Vec<Vec<Ty>> = from.iter().flat_map(|t| p.with_supertypes(t)).filter_map(|s| match s {
                Ty::Named(e, ys) if e == *d => Some(ys),
                _ => None,
            }).collect();
            for (i, x) in xs.iter().enumerate() {
                let Some(y) = all.first().and_then(|ys| ys.get(i)) else { continue };
                if all.iter().all(|ys| ys.get(i) == Some(y)) {
                    unify(p, x, y, tps, true, map);
                }
            }
        }
        _ => {}
    }
}

/// Ziel eines `weak`-Verweises (auch hinter `?`).
fn weak_inner(t: &Ty) -> Option<Ty> {
    match t {
        Ty::Formed(Form::Weak, x) => Some((**x).clone()),
        Ty::Nullable(x) => weak_inner(x),
        _ => None,
    }
}

/// Ein Element vom Grundtyp oder `string`, das die Umschreibung einer Kette oder einer Zerlegung als
/// `const` kopiert (`const T x = $e;`, `const T x = $e.$1;`, `const var $e = $z[$i];`): Es gilt weiter
/// als Borrow auf das Element (R-13.111, R-5.23).
fn copied_element(d: &ast::LocalVarDecl) -> bool {
    fn hidden(e: &ast::Expr) -> bool {
        match &e.kind {
            E::Name(n) => n.name.starts_with('$'),
            E::Member { object, .. } => hidden(object),
            _ => false,
        }
    }
    d.is_const && (d.name.name.starts_with('$') || d.init.as_ref().is_some_and(hidden))
}

fn is_true(e: &ast::Expr) -> bool {
    matches!(e.kind, E::Literal(ast::Literal::Bool(true)))
}

/// Enthält die Anweisung ein `break`, das diese Schleife verlässt?
fn contains_break(s: &ast::Stmt) -> bool {
    contains_break_stmt(s)
}

fn contains_break_stmt(s: &ast::Stmt) -> bool {
    match &s.kind {
        S::Break => true,
        S::Block(b) => b.stmts.iter().any(contains_break_stmt),
        S::If { then, otherwise, .. } => contains_break_stmt(then) || otherwise.as_ref().is_some_and(|o| contains_break_stmt(o)),
        S::Try { body, catches, finally } => {
            body.stmts.iter().any(contains_break_stmt)
                || catches.iter().any(|c| c.body.stmts.iter().any(contains_break_stmt))
                || finally.as_ref().is_some_and(|f| f.stmts.iter().any(contains_break_stmt))
        }
        // break in inneren Schleifen und switch gehört diesen
        _ => false,
    }
}

/// Name ohne die Nummer, die die Umschreibung angehängt hat (`name$N`); ein Name, der mit `$`
/// beginnt, bleibt
fn plain_name(n: &str) -> &str {
    match n.rfind('$') {
        Some(i) if i > 0 => &n[..i],
        _ => n,
    }
}

/// `$seqo_Zeile_Spalte_N_Operation` aus der Umschreibung: Stelle und Name der Operation
fn chain_op(n: &str) -> Option<(Span, &str)> {
    let mut fs = n.strip_prefix("$seqo_")?.splitn(4, '_');
    let at = Span { line: fs.next()?.parse().ok()?, col: fs.next()?.parse().ok()? };
    Some((at, fs.nth(1)?))
}

/// „one part“, „2 parts“ (Meldungen zu mehrteiligen Elementen, M45)
fn count_of(n: usize, what: &str) -> String {
    if n == 1 {
        format!("one {what}")
    } else {
        format!("{n} {what}s")
    }
}
