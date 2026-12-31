//! Debug-Interpreter von Cres (Meilenstein M4, Referenzimplementierung nach R-12.3).
//!
//! Der Interpreter führt das geprüfte Programm aus. Was die Prüfung entschieden hat
//! (gewählte Überladung, Moves, Zieltypen, Erfassungen), liest er aus `Program::rt`
//! und wiederholt es nicht. Er setzt die Laufzeitregeln um:
//! - deterministische Freigabe: Besitzer geben ihre Werte am Blockende, bei Zuweisung
//!   und beim Unwinding frei; Destruktor vor den Feldern, die Basisklasse zuletzt (V-7);
//!   shared-Objekte mit Referenzzähler (R-12.11);
//! - Konstruktion: Basisklasse, Feldinitialisierer, Konstruktorrumpf; wirft ein
//!   Konstruktor, werden die gesetzten Felder und der fertige Basisanteil freigegeben (R-9.13);
//! - Exceptions und Programmfehler mit Unwinding und `finally` (Kapitel 9); Programmfehler
//!   werden nicht gefangen (R-9.14);
//! - Zahlen nach Kapitel 4 mit den Unterschieden der Modi aus R-12.5;
//! - Programmende nach R-12.9: Rückgabewert von `main`, 1 bei einer Exception, 2 bei
//!   einem Programmfehler.

mod child;
mod net;
mod loopback;
mod poll;
mod tls;
mod console;
pub mod ffi;
mod files;
mod literals;
pub mod memory;
mod stdlib;
mod save_file;
mod sync;
pub mod value;
mod world;

use console::Console;
use literals::{FileLiterals, PreparedLiteral};
use cres_sema::body::unescape;
use cres_sema::defs::{AstRef, DefKind, MethodInfo, PInfo, Program, Ret};
use cres_sema::rt::{ExpressionInfo, Key, Target};
use cres_sema::ty::{self, DefId, Form as TForm, Mode, Ty};
use cres_syntax::ast::{self, BinaryOp as B, ExprKind as E, Primitive as P, StmtKind as S, UnaryOp as U};
use std::cell::{Cell, RefCell};
use std::collections::HashMap;
use std::rc::Rc;
use value::{Cellv, Closure, Form, ORef, Obj, Slot, Value};

/// Garantiert sind 10 000 verschachtelte Aufrufe (R-12.10).
const MAX_DEPTH: usize = 12_000;
/// So viele Aufrufe tiefer liegt die Grenze nach dem ersten Überlauf eines Threads, damit
/// Destruktoren und `finally`-Blöcke beim Aufräumen laufen (R-12.10).
const DEPTH_UNWIND: usize = 1_000;
/// Erlaubte Tiefe verschachtelter Aufrufe; `Native::callDepth` hebt sie an (R-13.95).
static CALL_DEPTH: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(MAX_DEPTH);
const MAX_SPARE_SCOPES: usize = 64;
const MAX_SPARE_BINDINGS: usize = 512;
const MAX_SPARE_SCOPE_CAPACITY: usize = 64;
const MAX_SPARE_NAME_CAPACITY: usize = 128;
const INLINE_ARGS: usize = 4;

pub struct Options {
    pub release: bool,
    /// Prüfmodus: Invarianten I-1, I-2, I-4, I-5 aus Kapitel 5, Abschnitt 6.2, und Lecks
    pub check: bool,
    pub args: Vec<String>,
    pub input: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Outcome {
    pub stdout: String,
    pub stderr: String,
    pub exit: i32,
}

/// Führt `main` des Programms aus (in einem eigenen Thread mit großem Stack) und gibt das Programm
/// danach frei: `cresc test` führt in einem Prozess Tausende aus, und jedes enthält die ganze
/// Standardbibliothek.
pub fn run(program: Box<Program>, opts: Options) -> Outcome {
    let raw = Box::into_raw(program);
    // SAFETY: raw lebt, bis es unten freigegeben wird.
    let p: &'static Program = unsafe { &*raw };
    let (outcome, alone) = run_with_console(p, opts.release, opts.check, opts.args, Console::captured(opts.input));
    if alone {
        // SAFETY: Der Thread von main ist zu Ende, und kein anderer Thread des Programms führt noch
        // etwas aus; außer ihnen verweist nichts auf das Programm.
        drop(unsafe { Box::from_raw(raw) });
    }
    outcome
}

/// Runs the program with live standard input and output.
pub fn run_stdio(p: &'static Program, release: bool, check: bool, args: Vec<String>) -> i32 {
    let (outcome, _) = run_with_console(p, release, check, args, Console::Stdio);
    if !outcome.stderr.is_empty() {
        eprint!("{}", outcome.stderr);
    }
    outcome.exit
}

/// Wurzel eines gebundenen Borrows für die Sperre eines `shared`-Objekts: Nach einem Ergebnis
/// `ref T` (R-5.24), auch unter einem Element davon (`t.0`, §24e), ist es die des Empfängers.
fn borrow_base(e: &ast::Expr) -> Option<&ast::Expr> {
    match &e.kind {
        E::Paren(x) | E::As { expr: x, .. } | E::Member { object: x, .. } | E::Index { object: x, .. } => borrow_base(x),
        E::Call { callee, .. } => match &callee.kind {
            E::Member { object, .. } => borrow_base(object),
            _ => None,
        },
        _ => Some(e),
    }
}

/// Der zweite Wert sagt, ob mit dem Programm alle seine Threads geendet haben. Nach einem
/// Programmfehler kann einer zurückbleiben, der in Eingabe oder C-Code steckt (R-16.6).
fn run_with_console(p: &'static Program, release: bool, check: bool, args: Vec<String>, console: Console) -> (Outcome, bool) {
    // Das Ergebnis liefert der Thread, der das Programm beendet: nach einem Programmfehler auch ein
    // anderer als der von main (R-16.6)
    let (tx, rx) = std::sync::mpsc::channel();
    std::thread::Builder::new()
        .stack_size(2 << 30)
        .spawn(move || {
            let outcome = tx.clone();
            let run = std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || {
                let w = world::World::new(console, literals::prepare(p), outcome);
                w.acquire();
                let mut it = Interp::new(p, release, w, 0);
                it.check = check;
                let exit = memory::ended_by(w, || it.main(&args));
                drop(it);
                w.end(exit);
            }));
            if let Err(e) = run {
                let msg = e.downcast_ref::<String>().cloned().or_else(|| e.downcast_ref::<&str>().map(|s| s.to_string())).unwrap_or_default();
                let _ = tx.send((Outcome { stdout: String::new(), stderr: format!("Internal interpreter error: {msg}"), exit: 3 }, false));
            }
        })
        .expect("thread for the interpreter");
    rx.recv().expect("result of the interpreter")
}

/// Dezimalziffern nach Unicode 16.0 (Kategorie Nd, R-13.12): Anfänge der Läufe von je zehn Ziffern
const DIGIT0: [u32; 76] = [
    0x30, 0x660, 0x6F0, 0x7C0, 0x966, 0x9E6, 0xA66, 0xAE6,
    0xB66, 0xBE6, 0xC66, 0xCE6, 0xD66, 0xDE6, 0xE50, 0xED0,
    0xF20, 0x1040, 0x1090, 0x17E0, 0x1810, 0x1946, 0x19D0, 0x1A80,
    0x1A90, 0x1B50, 0x1BB0, 0x1C40, 0x1C50, 0xA620, 0xA8D0, 0xA900,
    0xA9D0, 0xA9F0, 0xAA50, 0xABF0, 0xFF10, 0x104A0, 0x10D30, 0x10D40,
    0x11066, 0x110F0, 0x11136, 0x111D0, 0x112F0, 0x11450, 0x114D0, 0x11650,
    0x116C0, 0x116D0, 0x116DA, 0x11730, 0x118E0, 0x11950, 0x11BF0, 0x11C50,
    0x11D50, 0x11DA0, 0x11F50, 0x16130, 0x16A60, 0x16AC0, 0x16B50, 0x16D70,
    0x1CCF0, 0x1D7CE, 0x1D7D8, 0x1D7E2, 0x1D7EC, 0x1D7F6, 0x1E140, 0x1E2F0,
    0x1E4F0, 0x1E5F1, 0x1E950, 0x1FBF0,
];

fn is_unicode_digit(c: char) -> bool {
    let c = c as u32;
    DIGIT0.iter().any(|&z| c >= z && c < z + 10)
}

/// Meldung von `OutputError`, wenn niemand mehr liest, was das Programm schreibt (geschlossene Pipe)
const OUTPUT_CLOSED: &str = "standard output is closed";

/// Einfache Abbildung eines Zeichens auf Großschreibung (R-13.12): Hat die volle Abbildung mehrere
/// Zeichen (`ß` → `SS`), bleibt es, wie es ist; nur griechische Buchstaben mit Iota darunter haben
/// daneben eine einfache, ihre Titelform.
fn simple_upper(c: char) -> char {
    let mut full = c.to_uppercase();
    let first = full.next().unwrap_or(c);
    if full.next().is_none() {
        return first;
    }
    match c {
        '\u{1F80}'..='\u{1FAF}' if c as u32 & 8 == 0 => char::from_u32(c as u32 + 8).unwrap_or(c),
        '\u{1FB3}' | '\u{1FC3}' | '\u{1FF3}' => char::from_u32(c as u32 + 9).unwrap_or(c),
        _ => c,
    }
}

/// Einfache Abbildung auf Kleinschreibung; mehrteilig ist die volle nur bei `İ`, dessen einfache
/// Abbildung ihr erstes Zeichen ist.
fn simple_lower(c: char) -> char {
    c.to_lowercase().next().unwrap_or(c)
}

pub struct Fatal {
    pub name: &'static str,
    pub msg: String,
    pub trace: Vec<String>,
}

pub enum Flow {
    Return(Value),
    Break,
    Continue,
    Throw(Value, Vec<String>),
    Fatal(Fatal),
}

type R<T> = Result<T, Flow>;
type Binding = (String, Cellv);
/// gehaltene Sperren (V-1): Objekt, schreibend
type Held = Vec<(ORef, bool)>;
/// Eigene Werte, die auf ihre Übergabe warten (`wait`): ihre Stelle unter den Argumenten oder Teilen
/// und ihr Platz unter den Zwischenwerten der Anweisung
type Waiting = Vec<(usize, usize)>;

/// Sperre bis zum Ende eines Blocks (V-1). Sie endet mit seinen Variablen in umgekehrter Reihenfolge
/// der Deklaration (E-Block, R-9.11).
struct BlockLock {
    /// Tiefe des Blocks
    depth: usize,
    /// So viele Variablen hatte er, als die Sperre begann
    vars: usize,
    object: ORef,
    mutable: bool,
}

/// Vorgemerkter shared-Verweis auf einem Pfad (`note_refs`): die Stelle, die Tiefe der Aufrufe und
/// sein Objekt, sobald er ausgewertet ist.
struct PathRef {
    key: Key,
    depth: usize,
    obj: Option<ORef>,
}

/// Der Ort eines Pfads wird gerade bestimmt (R-8.4): Was in ihm gerechnet wird, ist schon gelaufen.
struct Kept {
    /// Tiefe der Aufrufe, zu der die Stellen gehören
    depth: usize,
    vals: KeptValues,
}

/// Werte dessen, was in einem Pfad gerechnet wird: Anfang, Indizes und Grenzen (`prepare`)
type KeptValues = Vec<(Key, Value)>;

/// Fragen an einen Ausdruck, deren Antwort nur von seiner Form und den statischen Typen abhängt
#[derive(Clone, Copy)]
enum Ask {
    /// Liegt auf dem Pfad ein shared-Verweis, der keine Variable ist (`has_path_ref`)?
    PathRef = 1,
    /// Kann das Auswerten Code des Programms ausführen (`may_run`)?
    Runs = 4,
    /// Leiht er etwas über einen shared-Verweis, Variable oder Pfad (`has_hold`)?
    Holds = 16,
    /// Steht auf dem Pfad ein Index oder eine Grenze, die mehr ist als ein Name oder Literal?
    Steps = 64,
    /// Kann das Auswerten etwas ändern, durch Code des Programms (`may_run`) oder mit `++`?
    Changes = 256,
}
type Scope = Vec<Binding>;

enum FrameLabel {
    Bare(&'static str),
    Member(DefId, &'static str),
}

struct Frame {
    scope_start: usize,
    env: Vec<(String, Cellv)>,
    this: Option<Value>,
    class: Option<DefId>,
    file: usize,
    label: FrameLabel,
    locks: Vec<BlockLock>,
    /// Typargumente der generischen Methode (Typ-Parameter, Typ), R-7.26
    mtargs: Vec<(usize, Ty)>,
}

struct Layout {
    index: HashMap<String, usize>,
    /// Klassen von der Wurzel bis zur Klasse selbst, mit ihren Feldern
    levels: Vec<(DefId, std::ops::Range<usize>)>,
    len: usize,
}

#[derive(Clone, Copy)]
struct CachedField {
    class: DefId,
    index: Option<usize>,
}

impl Slot {
    fn read(&self, read: impl FnOnce(&Value) -> Value) -> Value {
        // M40: eine Variable, die einen Ort hält, liest durch ihn hindurch
        if let Some(p) = self.inner_place() {
            return p.read(read);
        }
        match self {
            Self::Cell(cell) => read(&cell.borrow()),
            Self::Field(object, index) => read(&object.slots.borrow()[*index]),
            Self::Elem(..) => {
                let mut f = Some(read);
                let mut out = Value::Void;
                self.visit(&mut |v| {
                    if let Some(g) = f.take() {
                        out = g(v);
                    }
                });
                out
            }
        }
    }

    /// M54: f mit dem Wert am Ort aufrufen, auch in einem Tupelelement (ohne generische
    /// Rekursion); false, wenn dort kein Tupel steht
    fn visit(&self, f: &mut dyn FnMut(&Value)) -> bool {
        if let Some(p) = self.inner_place() {
            return p.visit(f);
        }
        match self {
            Self::Cell(cell) => f(&cell.borrow()),
            Self::Field(object, index) => f(&object.slots.borrow()[*index]),
            Self::Elem(inner, i) => {
                let mut ok = false;
                inner.visit(&mut |t| {
                    if let Value::Tuple(vs) = t {
                        f(&vs[*i]);
                        ok = true;
                    }
                });
                return ok;
            }
        }
        true
    }

    /// M54: den Wert am Ort ändern (durch einen Ort in einer Variable und in ein Tupelelement
    /// hinein); false, wenn dort kein Tupel steht
    fn visit_mut(&self, f: &mut dyn FnMut(&mut Value)) -> bool {
        if let Some(p) = self.inner_place() {
            return p.visit_mut(f);
        }
        match self {
            Self::Cell(cell) => f(&mut cell.borrow_mut()),
            Self::Field(object, index) => f(&mut object.slots.borrow_mut()[*index]),
            Self::Elem(inner, i) => {
                let mut ok = false;
                inner.visit_mut(&mut |t| {
                    if let Value::Tuple(vs) = t {
                        f(&mut vs[*i]);
                        ok = true;
                    }
                });
                return ok;
            }
        }
        true
    }

    /// Der Ort, den die Variable hält (M40)
    fn inner_place(&self) -> Option<Slot> {
        match self {
            Self::Cell(cell) => match &*cell.borrow() {
                Value::Place(p) => Some(p.clone()),
                _ => None,
            },
            Self::Field(..) | Self::Elem(..) => None,
        }
    }
}

/// Kann der Wert in einem Platz einen kopierbaren Typ haben (R-5.26), oder ist er ein Tupel, in dessen
/// Elemente man schreibt (R-4.49)? `null` steht auch in einem Platz vom Typ `Box?`; ein Ort liest sich
/// dort wie eine Sicht.
fn placeable(v: &Value) -> bool {
    match v {
        Value::Null | Value::Tuple(_) => true,
        Value::Enum(_, _, data) => data.is_empty(),
        Value::Obj(_, form) => matches!(form, Form::Shared | Form::Weak),
        _ => prim_of_value(v).is_some(),
    }
}

/// M40: Ergebnis `ref mut T` einer eingebauten Methode: der Ort eines Werts, der sich dort ersetzen
/// lässt (R-8.19), sonst eine Sicht auf ihn
fn place_or_view(s: Slot) -> Value {
    let mut place = false;
    s.visit(&mut |v| place = placeable(v));
    if place { Value::Place(s) } else { s.read(Value::view) }
}

/// Ort des Werts in einem Eintrag einer Map
fn entry_place(e: ORef) -> Value {
    place_or_view(Slot::Field(e, 1))
}

/// M40: Wert hinter einem Ort; andere Werte bleiben
fn unplace(v: Value) -> Value {
    match v {
        Value::Place(p) => p.read(Value::view),
        other => other,
    }
}

/// Speicher für ausgewertete Argumente eines Aufrufs.
enum ArgumentBuffer {
    Inline { values: [Value; INLINE_ARGS], len: usize },
    Heap(Vec<Value>),
}

impl ArgumentBuffer {
    fn new(len: usize) -> Self {
        if len <= INLINE_ARGS {
            Self::Inline { values: [const { Value::Void }; INLINE_ARGS], len }
        } else {
            Self::Heap(vec![Value::Void; len])
        }
    }

    fn as_mut_slice(&mut self) -> &mut [Value] {
        match self {
            Self::Inline { values, len } => &mut values[..*len],
            Self::Heap(values) => values,
        }
    }
}

fn take_argument(arg: &mut Value) -> Value {
    std::mem::replace(arg, Value::Void)
}

/// Konstruktor: Verweis auf die Deklaration und Parameter.
#[derive(Clone)]
struct Ctor {
    ast: AstRef,
    params: Vec<PInfo>,
}

thread_local! {
    /// Der Interpreter des Threads, solange er in einem Aufruf einer extern-Methode steht (R-15.27)
    static CURRENT: Cell<*mut Interp> = const { Cell::new(std::ptr::null_mut()) };
}

/// Art eines Parameters oder Ergebnisses eines Rückrufs (R-15.24)
#[derive(Clone, Copy, PartialEq)]
enum CbKind {
    Void,
    I8,
    I16,
    I32,
    I64,
    U8,
    U16,
    U32,
    U64,
    F32,
    F64,
    Bool,
    Byte,
    Str,
    StrN,
    Bytes,
}

fn cb_kind(t: &Ty) -> CbKind {
    match t {
        Ty::Prim(P::I8) => CbKind::I8,
        Ty::Prim(P::I16) => CbKind::I16,
        Ty::Prim(P::I32) => CbKind::I32,
        Ty::Prim(P::I64) => CbKind::I64,
        Ty::Prim(P::Ui8) => CbKind::U8,
        Ty::Prim(P::Ui16) => CbKind::U16,
        Ty::Prim(P::Ui32) => CbKind::U32,
        Ty::Prim(P::Ui64) => CbKind::U64,
        Ty::Prim(P::F32) => CbKind::F32,
        Ty::Prim(P::F64) => CbKind::F64,
        Ty::Prim(P::Bool) => CbKind::Bool,
        Ty::Prim(P::Byte) => CbKind::Byte,
        Ty::Prim(P::String) => CbKind::Str,
        Ty::Nullable(_) => CbKind::StrN,
        Ty::Vector(_) => CbKind::Bytes,
        _ => CbKind::Void,
    }
}

fn cb_ctype(k: CbKind) -> ffi::CRet {
    use ffi::CRet;
    match k {
        CbKind::Void => CRet::Void,
        CbKind::I8 => CRet::I8,
        CbKind::I16 => CRet::I16,
        CbKind::I32 => CRet::I32,
        CbKind::I64 => CRet::I64,
        CbKind::U8 | CbKind::Bool | CbKind::Byte => CRet::U8,
        CbKind::U16 => CRet::U16,
        CbKind::U32 => CRet::U32,
        CbKind::U64 => CRet::U64,
        CbKind::F32 => CRet::F32,
        CbKind::F64 => CRet::F64,
        CbKind::Str | CbKind::StrN | CbKind::Bytes => CRet::Ptr,
    }
}

/// Kontext eines Rückrufs: C bekommt seine Adresse als `ctx` (R-15.25, R-15.26).
struct CbData {
    /// der Thread, der den Rückruf übergeben hat (R-15.27)
    tid: i64,
    func: RefCell<Option<Rc<Closure>>>,
    params: Vec<CbKind>,
    ret: CbKind,
    live: Cell<bool>,
    /// so oft läuft er gerade, geschachtelt (R-15.26)
    running: Cell<u32>,
}

/// Kontexte der Funktionswerte, die C nach R-15.26 hält (Adressen von `CbData`, die nie
/// freigegeben werden): Für die Prüfung der Invarianten sind sie Wurzeln wie Variablen.
static CB_HELD: std::sync::Mutex<Vec<usize>> = std::sync::Mutex::new(Vec::new());

/// Der Interpreter dieses Threads. Steht der Thread in keinem Aufruf einer extern-Methode oder
/// hat ein anderer den Rückruf übergeben, endet das Programm sofort (R-15.27).
fn current_interp(data: &CbData, what: &str) -> *mut Interp {
    let p = CURRENT.with(|c| c.get());
    let wrong = if p.is_null() {
        "is not inside a call of an extern method"
    // SAFETY: Der Zeiger stammt aus in_c; der Interpreter ruht dort, bis C zurückkehrt.
    } else if unsafe { (*p).tid } != data.tid {
        "did not pass it"
    } else {
        return p;
    };
    use std::io::Write;
    let _ = std::io::stdout().flush();
    eprintln!("NativeError: C {what} a callback on a thread that {wrong}");
    std::process::exit(2);
}

/// Einstieg jedes Rückrufs (libffi-Closure).
unsafe extern "C" fn cb_entry(_cif: &ffi::ffi_cif, result: &mut u64, args: *const *const std::ffi::c_void, data: &CbData) {
    *result = 0;
    let it = current_interp(data, "called");
    // SAFETY: Der Zeiger stammt aus in_c; der Interpreter ruht dort, bis C zurückkehrt.
    unsafe { (*it).run_callback(data, args, result) }
}

/// `release` eines own-Rückrufs (R-15.26).
unsafe extern "C" fn cb_release(ctx: *mut std::ffi::c_void) {
    // SAFETY: ctx ist der Kontext, den call_c an C gegeben hat; er bleibt bestehen.
    let data = unsafe { &*(ctx as *const CbData) };
    let it = current_interp(data, "released");
    // SAFETY: Der Zeiger stammt aus in_c; der Interpreter ruht dort, bis C zurückkehrt.
    unsafe { (*it).release_callback(data) }
}

/// Ziel eines virtuellen Aufrufs für eine Klasse des Empfängers
#[derive(Clone)]
enum Pick {
    One(Option<Rc<MethodInfo>>),
    /// Die Klasse importiert das Mixin der Methode mit verschiedenen Typargumenten (R-7.20): Es
    /// entscheiden die des Aufrufs.
    Several,
}

/// R-15.31: Eine C++-Exception hat die Funktion `name` einer Bibliothek verlassen; ihre Hülle hat
/// sie gefangen. `text` ist die Meldung der Exception, falls sie eine hat.
pub(crate) unsafe extern "C" fn cpp_failed(name: *const std::ffi::c_char, text: *const std::ffi::c_char) {
    // Die Hüllen ruft nur Cres, also steht dieser Thread in einem Aufruf von in_c
    let it = CURRENT.with(|c| c.get());
    // SAFETY: Beide Zeiger gelten während des Aufrufs, der Interpreter ruht in in_c.
    unsafe {
        let mut msg = format!("A C++ exception left {}", std::ffi::CStr::from_ptr(name).to_string_lossy());
        if !text.is_null() {
            msg.push_str(": ");
            msg.push_str(&ffi::clean_text(std::ffi::CStr::from_ptr(text).to_bytes()));
        }
        (*it).cpp_failed = Some(msg);
    }
}

struct Interp {
    /// gemeinsamer Zustand aller Threads (Kapitel 16): Konsole, Dateien, C-Bibliotheken, Kanäle
    w: &'static world::World,
    /// Nummer dieses Threads (0: main)
    tid: i64,
    /// Abbruchstellen seit der letzten Abgabe der Sperre
    ticks: u32,
    p: &'static Program,
    release: bool,
    frames: Vec<Frame>,
    scopes: Vec<Scope>,
    spare_scopes: Vec<Scope>,
    spare_bindings: Vec<Binding>,
    temps: Vec<Vec<Value>>,
    layouts: HashMap<DefId, Rc<Layout>>,
    /// Der erste Empfängertyp einer Zugriffsstelle ist direkt über die Ausdrucks-ID erreichbar.
    fields_by_site: Vec<Vec<Option<CachedField>>>,
    other_field_indices: HashMap<(Key, DefId), Option<usize>>,
    // Eine Aufrufstelle bestimmt Signatur und Typargumente, die Empfängerklasse den Rumpf.
    virtual_methods: HashMap<(Key, DefId), Pick>,
    /// begin, done, at (atMut) und next für `for` je Klasse (R-13.10)
    iter_methods: HashMap<(DefId, bool), Rc<Vec<MethodInfo>>>,
    /// Obertypen einer Klasse mit einer Definition (`Program::instances_of`)
    instances: HashMap<(DefId, DefId), Rc<Vec<Ty>>>,
    /// Fassungen von `equals` und `compareTo` je Klasse und Obertyp (`compares_with`)
    comparers: HashMap<(DefId, &'static str), Vec<(Ty, Option<Rc<MethodInfo>>)>>,
    /// Equatable, Comparable und Hashable: ihre Aufrufe sperren ihr Objekt (`lend`)
    order_mixins: [Option<DefId>; 3],
    /// Vergleichstyp der laufenden Suche oder des laufenden Operators: das `T` von `Equatable<T>`
    /// bzw. `Comparable<T>`. Gebraucht wird er nur, wenn eine Klasse des Programms eines davon mit
    /// verschiedenen Typargumenten importiert (`several_cmp`).
    cmp_ty: Option<Ty>,
    several_cmp: Option<bool>,
    /// Typargumente eines Mixins für den nächsten Aufruf (`dispatch`, `mixin_args`)
    via_args: Vec<(usize, Ty)>,
    statics: HashMap<(DefId, String), Value>,
    /// Anzahl der Programmfehler; ab dem zweiten (beim Aufräumen) endet das Programm sofort (R-9.14)
    fatals: Cell<usize>,
    /// R-9.14: ein weiterer Programmfehler beim Aufräumen; das Programm endet sofort, ohne weitere
    /// Destruktoren und finally-Blöcke
    aborting: Cell<bool>,
    /// so viel tiefer liegt die Grenze der Aufrufe nach einem Überlauf (DEPTH_UNWIND)
    depth_over: usize,
    /// Tiefe der Stellen ohne Abbruch: Freigabe eines Objekts und finally-Block (R-16.6)
    shield: Cell<usize>,
    /// Die Freigabe eines Handles hat bis zum Abbruch gewartet; er folgt nach der Freigabe
    cancel_due: Cell<bool>,
    /// C-Aufruf läuft und die Sperre ist abgegeben; ein Rückruf holt sie zurück
    cb_outside: bool,
    /// ein Rückruf von C ist gescheitert (R-15.28): der Programmfehler für das Ende des Aufrufs
    cb_failed: Option<Fatal>,
    /// Meldung einer C++-Exception, die den laufenden C-Aufruf verlassen hat (R-15.31)
    cpp_failed: Option<String>,
    /// R-8.19: Orte der mut-Argumente mit Grundtyp des gerade vorbereiteten Aufrufs
    pending_back: Vec<(usize, Slot)>,
    /// Sperren für Bereiche in den Argumenten (hold_ranges); der Aufrufer löst sie nach dem Aufruf
    pending_held: Held,
    /// Argumente, die der Aufruf noch übernehmen muss; scheitert er vorher, gibt der Aufrufer sie
    /// zurück (`take_back`)
    pending_wait: Waiting,
    /// Vorgemerkte shared-Verweise der Pfade, die gerade ausgewertet werden (`note_refs`)
    path_refs: Vec<PathRef>,
    /// Pfad, dessen Ort gerade bestimmt wird (`placed`)
    kept: Option<Kept>,
    /// Antworten auf `Ask` je Datei und Ausdrucks-ID: zwei Bits je Frage (bekannt, ja)
    asked: Vec<Vec<u16>>,
    check: bool,
    /// Typargumente für das nächste `new_object`
    pending_targs: Vec<Ty>,
    /// alle lebenden Objekte (Prüfmodus); fest gehalten, damit auch ein Objekt sichtbar
    /// bleibt, das Cres nie freigibt, obwohl kein Verweis mehr besteht
    heap: Vec<ORef>,
    shared_used: bool,
}

fn prim_of(t: &Ty) -> Option<P> {
    match t {
        Ty::Prim(p) => Some(*p),
        Ty::Nullable(x) | Ty::Formed(_, x) => prim_of(x),
        _ => None,
    }
}

fn class_of(t: &Ty) -> Option<DefId> {
    match t.core() {
        Ty::Named(d, _) => Some(*d),
        _ => None,
    }
}

fn float_of(v: &Value) -> Option<f64> {
    match v {
        Value::F32(x) => Some(*x as f64),
        Value::F64(x) => Some(*x),
        _ => None,
    }
}

fn make_int(v: i128, p: P) -> Value {
    match p {
        P::I8 => Value::I8(v as i8),
        P::I16 => Value::I16(v as i16),
        P::I32 => Value::I32(v as i32),
        P::I64 => Value::I64(v as i64),
        P::Ui8 => Value::U8(v as u8),
        P::Ui16 => Value::U16(v as u16),
        P::Ui32 => Value::U32(v as u32),
        P::Ui64 => Value::U64(v as u64),
        P::F32 => Value::F32(v as f32),
        P::F64 => Value::F64(v as f64),
        P::Byte => Value::Byte(v as u8),
        P::Char => Value::Char(char::from_u32(v as u32).unwrap_or('\0')),
        _ => Value::I32(v as i32),
    }
}

/// `N::MIN` und `N::MAX` (R-13.11); bei Gleitkomma der kleinste und der größte endliche Wert.
fn min_max_value(p: P, max: bool) -> Value {
    match p {
        P::F32 => Value::F32(if max { f32::MAX } else { f32::MIN }),
        P::F64 => Value::F64(if max { f64::MAX } else { f64::MIN }),
        _ => {
            let r = ty::int_range(p).unwrap_or((0, 0));
            make_int(if max { r.1 } else { r.0 }, p)
        }
    }
}

/// Vergleichstyp des Elements `i` eines Tupels mit dem Vergleichstyp `t`
fn element_ty(t: &Option<Ty>, i: usize) -> Option<Ty> {
    match t.as_ref().map(Ty::core) {
        Some(Ty::Tuple(es)) => es.get(i).cloned(),
        _ => None,
    }
}

fn is_nan_value(v: &Value) -> bool {
    match v {
        Value::F32(x) => x.is_nan(),
        Value::F64(x) => x.is_nan(),
        _ => false,
    }
}

fn prim_of_value(v: &Value) -> Option<P> {
    Some(match v {
        Value::I8(_) => P::I8,
        Value::I16(_) => P::I16,
        Value::I32(_) => P::I32,
        Value::I64(_) => P::I64,
        Value::U8(_) => P::Ui8,
        Value::U16(_) => P::Ui16,
        Value::U32(_) => P::Ui32,
        Value::U64(_) => P::Ui64,
        Value::F32(_) => P::F32,
        Value::F64(_) => P::F64,
        Value::Bool(_) => P::Bool,
        Value::Char(_) => P::Char,
        Value::Byte(_) => P::Byte,
        Value::Str(_) => P::String,
        _ => return None,
    })
}

/// Text einer Gleitkommazahl (R-13.11)
fn fmt_f64(x: f64) -> String {
    if x.is_nan() {
        "NaN".into()
    } else if x.is_infinite() {
        if x > 0.0 { "Infinity".into() } else { "-Infinity".into() }
    } else {
        let bits = x.to_bits();
        even_tie(format!("{x}"), bits & ((1 << 52) - 1), (bits >> 52 & 0x7ff) as i32, 52, 1075, |t| t.parse::<f64>() == Ok(x))
    }
}

fn fmt_f32(x: f32) -> String {
    if !x.is_finite() {
        return fmt_f64(x as f64);
    }
    let bits = x.to_bits();
    even_tie(format!("{x}"), (bits & ((1 << 23) - 1)) as u64, (bits >> 23 & 0xff) as i32, 23, 150, |t| t.parse::<f32>() == Ok(x))
}

/// `text` ist die kürzeste Darstellung eines Werts mit der Mantisse `m` (`prec` Bits) und dem
/// Exponenten `ex` (um `bias` verschoben). Liegt er genau in der Mitte zwischen zwei gleich kurzen,
/// rundet Rust auf; hier gilt die mit gerader letzter Ziffer (R-13.11), sofern auch sie sich wieder
/// zum selben Wert liest (`same`).
fn even_tie(text: String, m: u64, ex: i32, prec: u32, bias: i32, same: impl Fn(&str) -> bool) -> String {
    let mut m = if ex > 0 { m | 1 << prec } else { m };
    let mut e = ex.max(1) - bias;
    while m != 0 && m & 1 == 0 {
        m >>= 1;
        e += 1;
    }
    // In der Mitte hat der Wert m * 2^e eine Ziffer mehr als der Text, also höchstens 18, und die
    // letzte ist eine 5: höchstens 25 Nachkommastellen oder ein Vielfaches von 5^(e+1).
    if m == 0 || !(-25..=21).contains(&e) {
        return text;
    }
    let digits = text.trim_start_matches('-');
    let (whole, part) = digits.split_once('.').unwrap_or((digits, ""));
    let places = part.len().max(-e.min(0) as usize) as u32;
    let zeros = if part.is_empty() { whole.len() - whole.trim_end_matches('0').len() } else { 0 };
    // Wert, Text und die letzte Stelle des Texts, alle mal 10^places
    let value = if e >= 0 { (m as u128) << e } else { m as u128 * 5u128.pow(-e as u32) };
    let value = value * 10u128.pow(places - -e.min(0) as u32);
    let unit = 10u128.pow(places - part.len() as u32 + zeros as u32);
    let shown = format!("{whole}{part}").parse::<u128>().unwrap_or(0) * 10u128.pow(places - part.len() as u32);
    if shown.abs_diff(value) * 2 != unit || shown / unit % 2 == 0 {
        return text;
    }
    let other = if shown > value { shown - unit } else { shown + unit } / 10u128.pow(places - part.len() as u32);
    let mut t = format!("{other:0>width$}", width = part.len() + 1);
    if !part.is_empty() {
        t.insert(t.len() - part.len(), '.');
    }
    if text.starts_with('-') {
        t.insert(0, '-');
    }
    if same(&t) { t } else { text }
}

fn to_text(v: &Value) -> String {
    match v {
        Value::Bool(b) => b.to_string(),
        Value::Char(c) => c.to_string(),
        Value::Byte(b) => b.to_string(),
        Value::F32(x) => fmt_f32(*x),
        Value::F64(x) => fmt_f64(*x),
        Value::Str(s) => s.to_string(),
        Value::Null => "null".into(),
        other => other.as_i128().map(|i| i.to_string()).unwrap_or_default(),
    }
}

impl Interp {
    fn new(p: &'static Program, release: bool, w: &'static world::World, tid: i64) -> Interp {
        Interp {
            w, tid, ticks: 0,
            p, release, frames: Vec::new(), scopes: Vec::new(), spare_scopes: Vec::new(),
            spare_bindings: Vec::new(), temps: Vec::new(), layouts: HashMap::new(),
            fields_by_site: vec![Vec::new(); p.ws.files.len()], other_field_indices: HashMap::new(),
            virtual_methods: HashMap::new(), iter_methods: HashMap::new(), instances: HashMap::new(), comparers: HashMap::new(), order_mixins: ["cres.core.Equatable", "cres.core.Comparable", "cres.core.Hashable"].map(|n| p.std_def(n)), cmp_ty: None, several_cmp: None, via_args: Vec::new(), statics: HashMap::new(), fatals: Cell::new(0), aborting: Cell::new(false), shield: Cell::new(0), cancel_due: Cell::new(false), cb_outside: false, cb_failed: None, cpp_failed: None,
            pending_back: Vec::new(), pending_held: Vec::new(), pending_wait: Vec::new(), path_refs: Vec::new(), kept: None, asked: Vec::new(), check: false,
            pending_targs: Vec::new(), heap: Vec::new(), shared_used: false,
            depth_over: 0,
        }
    }

    // ------------------------------------------------------------ Hilfen

    fn frame(&mut self) -> &mut Frame {
        self.frames.last_mut().unwrap()
    }

    fn file(&self) -> usize {
        self.frames.last().map(|f| f.file).unwrap_or(0)
    }

    fn key(&self, e: &ast::Expr) -> Key {
        (self.file(), e.id)
    }

    fn expr_info(&self, e: &ast::Expr) -> ExpressionInfo<'static> {
        self.p.rt.expression(self.key(e))
    }

    fn trace(&self) -> Vec<String> {
        self.frames.iter().rev().map(|f| match f.label {
            FrameLabel::Bare(name) | FrameLabel::Member(usize::MAX, name) => name.to_string(),
            FrameLabel::Member(owner, name) => format!("{}.{}", self.p.defs[owner].name, name),
        }).collect()
    }

    fn fatal(&self, name: &'static str, msg: impl Into<String>) -> Flow {
        // R-9.14: ein weiterer Programmfehler, während dieser Thread aufräumt. Das Programm endet;
        // mit Threads endet nur die Abwicklung dieses Threads, die anderen räumen weiter auf (R-16.6)
        if self.fatals.get() > 0 {
            if self.w.is_active() {
                self.halt();
            }
            self.aborting.set(true);
        }
        self.fatals.set(self.fatals.get() + 1);
        let f = Fatal { name, msg: msg.into(), trace: self.trace() };
        // R-16.6: Der erste Programmfehler bricht alle anderen Threads ab.
        let st = self.w.st();
        if st.first_fatal.is_none() {
            st.first_fatal = Some(world::FirstFatal { tid: self.tid, name, msg: f.msg.clone(), trace: f.trace.clone() });
        }
        if self.w.is_active() {
            self.w.cancel.store(true, std::sync::atomic::Ordering::Relaxed);
            self.w.bump();
        }
        Flow::Fatal(f)
    }

    /// `print` und `Console::write`: Lässt sich die Standardausgabe nicht schreiben, ist das ein
    /// Programmfehler, einmal; danach geht weitere Ausgabe verloren, damit das Programm noch
    /// aufräumen kann (R-13.21).
    pub(crate) fn output(&mut self, text: &str) -> R<()> {
        let st = self.w.st();
        if st.output_lost {
            return Ok(());
        }
        let Err(e) = st.console.write_stdout(text) else { return Ok(()) };
        st.output_lost = true;
        // Räumt das Programm schon nach einem Programmfehler auf, geht die Ausgabe nur verloren
        if self.fatals.get() > 0 {
            return Ok(());
        }
        let msg = match e.kind() {
            std::io::ErrorKind::BrokenPipe => OUTPUT_CLOSED.to_string(),
            _ => format!("cannot write to standard output: {e}"),
        };
        Err(self.fatal("OutputError", msg))
    }

    /// Abbruchstelle (R-16.6): nach einem Programmfehler in einem anderen Thread wird dieser
    /// abgewickelt; sonst gibt er regelmäßig die Sperre ab (R-16.23).
    #[inline]
    fn tick(&mut self) -> R<()> {
        if self.w.is_active() {
            self.tick_slow()
        } else {
            Ok(())
        }
    }

    fn tick_slow(&mut self) -> R<()> {
        self.cancel_point()?;
        self.ticks += 1;
        if self.ticks >= 128 {
            self.ticks = 0;
            self.w.yield_now();
        }
        Ok(())
    }

    /// Nach einem Programmfehler in einem anderen Thread ein Fehler, außer in Destruktoren und
    /// finally-Blöcken und in einem Thread, der schon abgewickelt wird (R-16.6).
    pub(crate) fn cancel_point(&self) -> R<()> {
        if self.w.cancelled() && self.fatals.get() == 0 && self.shield.get() == 0 {
            return Err(self.cancelled());
        }
        Ok(())
    }

    /// Die Freigabe eines Handles ist eine Abbruchstelle, läuft aber in seinem Destruktor.
    pub(crate) fn cancel_after_release(&self) {
        if self.w.cancelled() && self.fatals.get() == 0 {
            self.cancel_due.set(true);
        }
    }

    /// Dieser Thread wird wegen eines Programmfehlers in einem anderen abgewickelt (R-16.6).
    fn cancelled(&self) -> Flow {
        self.fatals.set(self.fatals.get() + 1);
        Flow::Fatal(Fatal { name: "Cancelled", msg: String::new(), trace: Vec::new() })
    }

    /// Ergebnis eines Blocks und seines Aufräumens zusammenführen: Ein Programmfehler beim
    /// Aufräumen geht vor; trifft er auf einen schon laufenden Programmfehler, bleibt der
    /// erste die Ursache, der zweite wird angehängt (R-9.14).
    fn combine(r: R<()>, d: R<()>) -> R<()> {
        match (r, d) {
            (Err(Flow::Fatal(mut a)), Err(Flow::Fatal(b))) => {
                a.msg = format!("{}; during cleanup also {}: {}", a.msg, b.name, b.msg);
                Err(Flow::Fatal(a))
            }
            (_, Err(e @ Flow::Fatal(_))) => Err(e),
            (Err(e), _) => Err(e),
            (Ok(()), d) => d,
        }
    }

    /// Das Ergebnis `r` nach einer Freigabe mit dem Ergebnis `d`. Ersetzt ein Programmfehler die
    /// laufende Exception oder das Ergebnis eines `return`, wird dieser Wert hier freigegeben, vor
    /// allem, was noch folgt (R-9.11, R-9.14).
    fn after_drop<T>(&mut self, r: R<T>, d: R<()>) -> R<T> {
        match (r, d) {
            (r, Ok(())) => r,
            (Err(Flow::Throw(v, _) | Flow::Return(v)), Err(f @ Flow::Fatal(_))) => {
                let d = self.drop_value(v);
                self.after_drop(Err(f), d)
            }
            (r, d) => Err(Self::combine(r.map(|_| ()), d).unwrap_err()),
        }
    }

    fn internal(&self, msg: impl Into<String>) -> Flow {
        self.fatal("InternalError", msg)
    }

    fn members(&self, d: DefId) -> &'static [ast::ClassMember] {
        let def = &self.p.defs[d];
        match &self.p.ws.files[def.file].unit.decls[def.decl] {
            ast::TopDecl::Class(c) => &c.members,
            ast::TopDecl::Mixin(m) => &m.members,
            _ => &[],
        }
    }

    fn member_at(&self, a: AstRef) -> Option<&'static ast::ClassMember> {
        match self.p.ws.files.get(a.0)?.unit.decls.get(a.1)? {
            ast::TopDecl::Class(c) => c.members.get(a.2),
            ast::TopDecl::Mixin(m) => m.members.get(a.2),
            _ => None,
        }
    }

    fn base_of(&self, d: DefId) -> Option<DefId> {
        self.p.defs[d].base.as_ref().and_then(class_of)
    }

    fn layout(&mut self, d: DefId) -> Rc<Layout> {
        if let Some(l) = self.layouts.get(&d) {
            return l.clone();
        }
        let mut chain = vec![d];
        while let Some(b) = self.base_of(*chain.last().unwrap()) {
            chain.push(b);
        }
        chain.reverse();
        let mut index = HashMap::new();
        let mut levels = Vec::new();
        let mut n = 0;
        for c in chain {
            let start = n;
            for f in self.p.defs[c].fields.iter().filter(|f| !f.is_static) {
                index.insert(f.name.clone(), n);
                n += 1;
            }
            levels.push((c, start..n));
        }
        let l = Rc::new(Layout { index, levels, len: n });
        self.layouts.insert(d, l.clone());
        l
    }

    fn is_subclass(&self, sub: DefId, sup: DefId) -> bool {
        sub == sup || self.p.is_subclass(sub, sup) || self.p.upcasts(&Ty::Named(sub, Vec::new()), &Ty::Named(sup, Vec::new()))
    }

    /// R-4.23, R-9.7: Hat das Objekt den Klassentyp `t` (seine Typ-Parameter wie im aktuellen
    /// Rahmen besetzt) oder einen Untertyp davon? Generische Typen sind invariant (R-4.43): Die
    /// Typargumente müssen gleich sein.
    fn is_instance(&self, o: &ORef, t: &Ty) -> bool {
        let Some(d) = o.class else { return false };
        let t = self.runtime_ty(t.core());
        let Ty::Named(c, args) = &*t else { return false };
        if !self.is_subclass(d, *c) {
            return false;
        }
        let own = o.targs.borrow().clone();
        args.is_empty() || own.len() < self.p.defs[d].tparams.len() || self.p.with_supertypes(&Ty::Named(d, own)).contains(&*t)
    }

    /// Typargumente, mit denen das Objekt von `def` erbt
    fn args_of(&self, o: &ORef, def: DefId) -> Vec<Ty> {
        let own = Ty::Named(o.class.unwrap_or(def), o.targs.borrow().clone());
        self.p.with_supertypes(&own).into_iter().find_map(|t| match t {
            Ty::Named(d, args) if d == def => Some(args),
            _ => None,
        }).unwrap_or_default()
    }

    fn lookup(&self, name: &str) -> Option<Cellv> {
        let f = self.frames.last()?;
        for s in self.scopes[f.scope_start..].iter().rev() {
            if let Some((_, c)) = s.iter().rev().find(|(n, _)| n == name) {
                return Some(c.clone());
            }
        }
        f.env.iter().rev().find(|(n, _)| n == name).map(|(_, c)| c.clone())
    }

    fn declare(&mut self, name: &str, v: Value) {
        let binding = if let Some((mut stored_name, cell)) = self.spare_bindings.pop() {
            stored_name.clear();
            stored_name.push_str(name);
            cell.replace(v);
            (stored_name, cell)
        } else {
            (name.to_string(), Rc::new(RefCell::new(v)))
        };
        self.scopes.last_mut().unwrap().push(binding);
    }

    fn push_scope(&mut self) {
        self.scopes.push(self.spare_scopes.pop().unwrap_or_default());
    }

    /// Verlässt einen Gültigkeitsbereich mit dem Ergebnis `result`: Variablen und Sperren enden
    /// gemeinsam in umgekehrter Reihenfolge der Deklaration (V-7, R-9.11).
    fn pop_scope(&mut self, mut result: R<()>) -> R<()> {
        let depth = self.scopes.len();
        // Der Block ist während der Destruktoraufrufe bereits verlassen.
        let mut vars = self.scopes.pop().unwrap();
        while let Some((name, c)) = vars.pop() {
            self.end_locks(depth, vars.len() + 1);
            let v = c.replace(Value::Moved);
            // Erfasste Zellen können in einem Lambda weiterleben.
            if Rc::strong_count(&c) == 1 && name.capacity() <= MAX_SPARE_NAME_CAPACITY
                && self.spare_bindings.len() < MAX_SPARE_BINDINGS
            {
                self.spare_bindings.push((name, c));
            }
            let d = self.drop_value(v);
            result = self.after_drop(result, d);
        }
        self.end_locks(depth, 0);
        if (1..=MAX_SPARE_SCOPE_CAPACITY).contains(&vars.capacity())
            && self.spare_scopes.len() < MAX_SPARE_SCOPES
        {
            self.spare_scopes.push(vars);
        }
        result
    }

    fn with_scope(&mut self, f: impl FnOnce(&mut Self) -> R<()>) -> R<()> {
        self.push_scope();
        let r = f(self);
        self.pop_scope(r)
    }

    // ------------------------------------------------------------ Sperren (V-1)

    /// Objekt hinter der Wurzelvariablen eines Orts, wenn sie ein shared-Verweis ist.
    fn shared_root(&self, e: &ast::Expr) -> Option<ORef> {
        let mut e = e;
        while let E::Paren(x) | E::Member { object: x, .. } | E::Index { object: x, .. } | E::Slice { object: x, .. } = &e.kind {
            e = x;
        }
        let E::Name(n) = &e.kind else { return None };
        // ohne möglichen shared-Verweis (statischer Typ) entfällt die Suche nach der Variable
        if !self.expr_info(e).ty().is_none_or(may_be_shared) {
            return None;
        }
        let shared = || self.expr_info(e).ty().is_some_and(is_shared_ty);
        match &*self.lookup(&n.name)?.borrow() {
            Value::Obj(o, Form::Shared) => Some(o.clone()),
            // eine Schleifenvariable vom Typ shared K hält nur eine Sicht auf den Verweis
            Value::Obj(o, Form::Borrow) if shared() => Some(o.clone()),
            // ein Borrow auf den Verweis selbst (mut shared K)
            Value::Place(p) if shared() => p.read(Value::view).obj().cloned(),
            _ => None,
        }
    }

    /// Objekte, die ein Bereich in `e` leiht (Kapitel 5, „Sperren für Bereiche"): die shared-Wurzel
    /// seiner Quelle, nach einem Ergebnis `ref T` die des Empfängers (R-5.24). `range`: `e` ist selbst
    /// Quelle. Eine Auswahl sperrt nur die Seite, aus der der Wert kommt (`note_refs`).
    fn range_roots(&self, e: &ast::Expr, range: bool, out: &mut Vec<ORef>) {
        let (mut e, mut range) = (e, range);
        loop {
            e = match &e.kind {
                E::Paren(x) | E::As { expr: x, .. } | E::Member { object: x, .. } | E::Index { object: x, .. } => x,
                E::Slice { object, .. } => {
                    range = true;
                    object
                }
                _ => break,
            };
        }
        match &e.kind {
            E::Call { callee, .. } if range => {
                let borrows = self.expr_info(e).call().is_some_and(|c| {
                    matches!(&c.target, Target::Method(m) | Target::Exact(m) if matches!(m.ret, Ret::Ref(..)))
                });
                if let (true, E::Member { object, .. }) = (borrows, &callee.kind) {
                    self.range_roots(object, true, out);
                }
            }
            E::Name(_) if range => {
                if let Some(o) = self.shared_root(e) {
                    if !out.iter().any(|x| Rc::ptr_eq(x, &o)) {
                        out.push(o);
                    }
                }
            }
            _ => {}
        }
    }

    /// Kann `range_roots` etwas liefern? Entscheidet nach Form und statischem Typ, damit Bereiche
    /// ohne shared-Wurzel nichts weiter kosten.
    #[inline]
    fn may_hold(&self, e: &ast::Expr, range: bool) -> bool {
        let (mut e, mut range) = (e, range);
        loop {
            e = match &e.kind {
                E::Paren(x) | E::As { expr: x, .. } | E::Member { object: x, .. } | E::Index { object: x, .. } => x,
                E::Slice { object, .. } => {
                    range = true;
                    object
                }
                E::Name(_) => return range && self.expr_info(e).ty().is_none_or(may_be_shared),
                E::Call { .. } => return range,
                _ => return false,
            };
        }
    }

    /// Sperrt die Quellen der Bereiche in `e` (nach dem Auswerten von `e`).
    fn hold_ranges(&self, e: &ast::Expr, range: bool, mutable: bool, held: &mut Held) -> R<()> {
        let mut roots = Vec::new();
        self.range_roots(e, range, &mut roots);
        for o in roots {
            self.acquire(&o, mutable).map_err(|f| self.at(f, e))?;
            held.push((o, mutable));
        }
        Ok(())
    }

    /// `hold_ranges` bis zum Ende des aktuellen Blocks (lokale Slice, Schleife).
    #[inline(never)]
    fn hold_scope(&mut self, e: &ast::Expr, range: bool, mutable: bool) -> R<Vec<ORef>> {
        let mut held = Vec::new();
        let r = self.hold_ranges(e, range, mutable, &mut held);
        for (o, m) in &held {
            self.hold_block(o, *m);
        }
        r.map(|_| held.into_iter().map(|(o, _)| o).collect())
    }

    /// Merkt die eben genommene Sperre auf `o` für das Ende des laufenden Blocks vor.
    fn hold_block(&mut self, o: &ORef, mutable: bool) {
        let (depth, vars) = (self.scopes.len(), self.scopes.last().map_or(0, Vec::len));
        self.frame().locks.push(BlockLock { depth, vars, object: o.clone(), mutable });
    }

    /// Löst die Sperren des Blocks der Tiefe `depth`, bei deren Beginn er schon `vars` Variablen hatte.
    #[inline]
    fn end_locks(&mut self, depth: usize, vars: usize) {
        while self.frame().locks.last().is_some_and(|l| l.depth >= depth && l.vars >= vars) {
            if let Some(l) = self.frame().locks.pop() {
                Self::release(&l.object, l.mutable);
            }
        }
    }

    // ---- Pfade durch shared-Verweise (V-2): gesperrt ist das Objekt, in dem der Ort liegt

    /// Beantwortet `ask` für `e` beim ersten Mal und merkt sich die Antwort.
    #[inline]
    fn asked(&mut self, ask: Ask, e: &'static ast::Expr) -> bool {
        if matches!(e.kind, E::Literal(_) | E::This) {
            return false;
        }
        let (file, id) = self.key(e);
        let bit = ask as u16;
        if let Some(b) = self.asked.get(file).and_then(|f| f.get(id as usize)) {
            if b & bit != 0 {
                return b & (bit << 1) != 0;
            }
        }
        self.ask(ask, e, file, id as usize)
    }

    /// Kann das Auswerten von `e` Code des Programms ausführen? Auch ein Vergleich von Objekten ruft
    /// etwas auf (`equals`, `compareTo`) und `copy` einen copy-Rumpf; `++` ändert nur eine Zahl.
    fn may_run(&self, e: &ast::Expr) -> bool {
        match &e.kind {
            E::Lambda { .. } | E::Call { .. } | E::New { .. } | E::Copy(_) => true,
            E::PostInc(x) | E::PostDec(x) | E::Paren(x) | E::Cast { expr: x, .. } | E::Unary { expr: x, .. } | E::As { expr: x, .. } | E::Member { object: x, .. } => self.may_run(x),
            E::Tuple(xs) | E::Array(xs) => xs.iter().any(|x| self.may_run(x)),
            E::Binary { op, left: a, right: b } => self.may_run(a) || self.may_run(b) || (compares(*op) && self.compares_objects(a) && !self.is_null_lit(b)),
            E::Coalesce { left: a, right: b } | E::Index { object: a, index: b, .. } => self.may_run(a) || self.may_run(b),
            E::Conditional { cond, then, otherwise } => self.may_run(cond) || self.may_run(then) || self.may_run(otherwise),
            E::Slice { object, from, to, .. } => self.may_run(object) || from.as_deref().is_some_and(|x| self.may_run(x)) || to.as_deref().is_some_and(|x| self.may_run(x)),
            E::Static(_) | E::Literal(_) | E::Name(_) | E::This | E::Base => false,
        }
    }

    /// Ändert `e` selbst eine Variable oder einen Ort (`++`, `--`), auch ohne Code des Programms?
    fn increments(e: &ast::Expr) -> bool {
        match &e.kind {
            E::PostInc(_) | E::PostDec(_) | E::Unary { op: U::PreInc | U::PreDec, .. } => true,
            E::Paren(x) | E::Cast { expr: x, .. } | E::Unary { expr: x, .. } | E::As { expr: x, .. } | E::Member { object: x, .. } | E::Copy(x) => Self::increments(x),
            E::Tuple(xs) | E::Array(xs) => xs.iter().any(Self::increments),
            E::Binary { left: a, right: b, .. } | E::Coalesce { left: a, right: b } | E::Index { object: a, index: b, .. } => Self::increments(a) || Self::increments(b),
            E::Conditional { cond, then, otherwise } => Self::increments(cond) || Self::increments(then) || Self::increments(otherwise),
            E::Slice { object, from, to, .. } => Self::increments(object) || from.as_deref().is_some_and(Self::increments) || to.as_deref().is_some_and(Self::increments),
            E::Lambda { .. } | E::Call { .. } | E::New { .. } => true,
            E::Static(_) | E::Literal(_) | E::Name(_) | E::This | E::Base => false,
        }
    }

    /// Antwort auf `Ask::Steps`: Dann läuft erst alles, was im Pfad gerechnet wird (`prepare`)
    fn has_steps(e: &ast::Expr) -> bool {
        let plain = |x: &ast::Expr| matches!(x.kind, E::Name(_) | E::Literal(_));
        match &e.kind {
            // Der Wert vor ?. ist ein eigener Ausdruck, kein Teil des Pfads dahinter
            E::Member { safe: true, cont: false, .. } => false,
            E::Paren(x) | E::As { expr: x, .. } | E::Member { object: x, .. } => Self::has_steps(x),
            E::Index { object, index, .. } => !plain(index) || Self::has_steps(object),
            E::Slice { object, from, to, .. } => !from.as_deref().is_none_or(plain) || !to.as_deref().is_none_or(plain) || Self::has_steps(object),
            _ => false,
        }
    }

    /// Vergleicht `==` oder `<` Werte dieses Ausdrucks mit einer Methode des Programms? (`null` nicht)
    fn compares_objects(&self, e: &ast::Expr) -> bool {
        self.expr_info(e).ty().is_none_or(|t| prim_of(t).is_none() && !matches!(t, Ty::Null))
    }

    fn is_null_lit(&self, e: &ast::Expr) -> bool {
        matches!(self.expr_info(e).ty(), Some(Ty::Null))
    }

    #[cold]
    fn ask(&mut self, ask: Ask, e: &'static ast::Expr, file: usize, id: usize) -> bool {
        let yes = match ask {
            Ask::PathRef => self.has_path_ref(e, false),
            Ask::Runs => self.may_run(e),
            Ask::Holds => self.may_hold(e, true) || self.has_path_ref(e, false),
            Ask::Steps => Self::has_steps(e),
            Ask::Changes => self.may_run(e) || Self::increments(e),
        };
        if file >= self.asked.len() {
            self.asked.resize(file + 1, Vec::new());
        }
        let f = &mut self.asked[file];
        if id >= f.len() {
            f.resize(id + 1, 0);
        }
        let bit = ask as u16;
        f[id] |= bit | if yes { bit << 1 } else { 0 };
        yes
    }

    /// Hat die Auswahl `e` (auch hinter `as`) einen Zweig, der nicht geteilt ist? Ihr Typ ist trotzdem
    /// `shared T`, sobald ein Zweig es ist (R-8.9); ihr Wert kann aber ein eigenes Objekt sein, das
    /// niemand zählt. Dann hält und sperrt jeder Zweig für sich, was auf seinem Pfad liegt.
    fn has_own_arm(&self, e: &ast::Expr) -> bool {
        let own = |x: &ast::Expr| {
            let mut x = x;
            while let E::Paren(y) = &x.kind {
                x = y;
            }
            self.has_own_arm(x) || !self.is_null_lit(x) && !self.expr_info(x).ty().is_some_and(is_shared_ty)
        };
        match &e.kind {
            E::Paren(x) | E::As { expr: x, .. } => self.has_own_arm(x),
            E::Conditional { then: a, otherwise: b, .. } | E::Coalesce { left: a, right: b } => own(a) || own(b),
            _ => false,
        }
    }

    /// Verweis mit shared-Typ auf einem Pfad, der keine Variable ist (Feld, Element, Ergebnis, Auswahl
    /// ohne eigenen Zweig).
    /// Vor einem kopierbaren Typ ändert shared nichts (R-4.52): dort steht der Wert; bei einem
    /// Typ-Parameter kann es ein Verweis sein (`note_refs` entscheidet nach dem Typargument).
    fn is_path_ref(&self, e: &ast::Expr) -> bool {
        self.expr_info(e).ty().is_some_and(|t| is_shared_ty(t) && self.p.uncopyable(t.core()) != 0)
            && match &e.kind {
                // Feld von this ohne this oder statisches Feld ohne Klasse
                E::Name(n) => self.lookup(&n.name).is_none(),
                E::Member { .. } | E::Index { .. } | E::Call { .. } | E::Static(_) => true,
                E::Conditional { .. } | E::Coalesce { .. } | E::As { .. } => !self.has_own_arm(e),
                _ => false,
            }
    }

    /// Empfänger eines Ergebnisses `ref T` oder `ref mut T` (R-5.24)
    fn borrowed_from<'e>(&self, e: &'e ast::Expr) -> Option<&'e ast::Expr> {
        let E::Call { callee, .. } = &e.kind else { return None };
        let borrows = self.expr_info(e).call().is_some_and(|c| {
            matches!(&c.target, Target::Method(m) | Target::Exact(m) if matches!(m.ret, Ret::Ref(..)))
        });
        match &callee.kind {
            E::Member { object, .. } if borrows => Some(object),
            _ => None,
        }
    }

    /// Variable vom Typ `shared T`, an der ein Zweig einer Auswahl beginnt: Welcher Zweig läuft,
    /// steht erst fest, wenn sie ausgewertet ist; sie zählt darum wie ein Verweis auf dem Pfad.
    fn is_arm_root(&self, e: &ast::Expr) -> bool {
        matches!(&e.kind, E::Name(n) if self.expr_info(e).ty().is_some_and(|t| is_shared_ty(t) && self.p.uncopyable(t.core()) != 0) && self.lookup(&n.name).is_some())
    }

    /// Merkt `note_refs` für `e` etwas vor? `arm`: `e` liegt im Zweig einer Auswahl.
    fn has_path_ref(&self, e: &ast::Expr, arm: bool) -> bool {
        if !matches!(e.kind, E::Paren(_)) && (self.is_path_ref(e) || arm && self.is_arm_root(e)) {
            return true;
        }
        match &e.kind {
            E::Paren(x) | E::As { expr: x, .. } | E::Member { object: x, .. } | E::Index { object: x, .. } | E::Slice { object: x, .. } => self.has_path_ref(x, arm),
            E::Conditional { then: a, otherwise: b, .. } | E::Coalesce { left: a, right: b } => self.has_path_ref(a, true) || self.has_path_ref(b, true),
            E::Call { .. } => self.borrowed_from(e).is_some_and(|o| self.has_path_ref(o, arm)),
            _ => false,
        }
    }

    /// Letzter shared-Verweis auf dem Pfad von `e`, außer einer Variable (`shared_root`); bei
    /// `b ? x : y` und `x ?? y` der in jedem Zweig, auch eine Variable, nach einem Ergebnis `ref T`
    /// der des Empfängers.
    fn last_refs(&self, e: &ast::Expr, arm: bool, out: &mut Vec<Key>) {
        let refers = || self.expr_info(e).ty().is_none_or(|t| !t.mentions_param() || self.p.uncopyable(self.runtime_ty(t).core()) != 0);
        if !matches!(e.kind, E::Paren(_)) && (self.is_path_ref(e) || arm && self.is_arm_root(e)) && refers() {
            out.push(self.key(e));
            return;
        }
        match &e.kind {
            E::Paren(x) | E::As { expr: x, .. } | E::Member { object: x, .. } | E::Index { object: x, .. } | E::Slice { object: x, .. } => self.last_refs(x, arm, out),
            E::Conditional { then: a, otherwise: b, .. } | E::Coalesce { left: a, right: b } => {
                self.last_refs(a, true, out);
                self.last_refs(b, true, out);
            }
            E::Call { .. } => {
                if let Some(o) = self.borrowed_from(e) {
                    self.last_refs(o, arm, out);
                }
            }
            _ => {}
        }
    }

    /// Merkt vor, was `last_refs` nennt. `eval` trägt die Objekte ein: Ein Zweig, der nicht läuft,
    /// hält und sperrt nichts.
    fn note_refs(&mut self, e: &'static ast::Expr) {
        let mut keys = Vec::new();
        self.last_refs(e, false, &mut keys);
        let depth = self.frames.len();
        self.path_refs.extend(keys.into_iter().map(|key| PathRef { key, depth, obj: None }));
    }

    /// Die linke Seite von `x ?? y` war `null`: Der Wert kommt nicht aus ihr, sie hält nichts.
    fn forget_refs(&mut self, left: &'static ast::Expr) {
        if self.path_refs.is_empty() {
            return;
        }
        let mut keys = Vec::new();
        self.last_refs(left, true, &mut keys);
        let depth = self.frames.len();
        for r in self.path_refs.iter_mut().filter(|r| r.depth == depth && keys.contains(&r.key)) {
            r.obj = None;
        }
    }

    /// Beginnt einen Ort: merkt vor, was er über shared-Verweise leiht. Liefert die Stelle für
    /// `take_refs`.
    #[inline]
    fn begin_refs(&mut self, e: &'static ast::Expr) -> usize {
        let from = self.path_refs.len();
        if self.asked(Ask::PathRef, e) {
            self.note_refs(e);
        }
        from
    }

    /// Dasselbe für ein Ziel, in das geschrieben wird: ab dem Behälter.
    fn begin_place(&mut self, e: &'static ast::Expr) -> usize {
        let mut e = e;
        while let E::Paren(x) = &e.kind {
            e = x;
        }
        match &e.kind {
            E::Member { object, .. } | E::Index { object, .. } => self.begin_refs(object),
            _ => self.path_refs.len(),
        }
    }

    /// Dasselbe für einen Ort, der verliehen wird, damit man dort den Wert ersetzt (R-8.19): Geliehen
    /// ist der Behälter, bei `shared K` nicht das Objekt, auf das der Verweis zeigt. Ein Ergebnis
    /// `ref mut T` liegt beim Empfänger.
    fn begin_lent(&mut self, e: &'static ast::Expr) -> usize {
        let mut e = e;
        while let E::Paren(x) = &e.kind {
            e = x;
        }
        match self.borrowed_from(e) {
            Some(o) => self.begin_refs(o),
            None => self.begin_place(e),
        }
    }

    /// Trägt das Objekt eines vorgemerkten Verweises ein (den Empfänger eines Aufrufs merken der
    /// Aufruf und die Bindung seines Ergebnisses vor).
    #[cold]
    fn note_value(&mut self, e: &ast::Expr, v: &Value) {
        let (key, depth) = (self.key(e), self.frames.len());
        for r in self.path_refs.iter_mut().filter(|r| r.key == key && r.depth == depth) {
            r.obj = match v {
                Value::Obj(o, Form::Shared | Form::Borrow) => Some(o.clone()),
                _ => None,
            };
        }
    }

    /// Nimmt die Vormerkungen ab `from` heraus.
    #[inline]
    fn take_refs(&mut self, from: usize) -> Vec<ORef> {
        if self.path_refs.len() <= from {
            return Vec::new();
        }
        self.path_refs.drain(from..).filter_map(|r| r.obj).collect()
    }

    /// Sperrt die Objekte `refs` bis zum Blockende; `same`: schon gesperrte Objekte der Wurzeln.
    fn hold_refs_scope(&mut self, refs: Vec<ORef>, e: &ast::Expr, mutable: bool, mut same: Vec<ORef>) -> R<()> {
        for o in refs {
            // der Halter des Verweises kann wechseln
            o.rc.set(o.rc.get() + 1);
            self.declare("$held", Value::Obj(o.clone(), Form::Shared));
            if !same.iter().any(|x| Rc::ptr_eq(x, &o)) {
                self.acquire(&o, mutable).map_err(|f| self.at(f, e))?;
                self.hold_block(&o, mutable);
                same.push(o);
            }
        }
        Ok(())
    }

    /// Dasselbe für den laufenden Aufruf; `held[roots..]`: schon gesperrte Wurzeln.
    fn hold_refs(&mut self, refs: &[ORef], e: &ast::Expr, mutable: bool, held: &mut Held, roots: usize) -> R<()> {
        for o in refs {
            o.rc.set(o.rc.get() + 1);
            self.temp(Value::Obj(o.clone(), Form::Shared));
            if !held[roots..].iter().any(|(x, _)| Rc::ptr_eq(x, o)) {
                self.acquire(o, mutable).map_err(|f| self.at(f, e))?;
                held.push((o.clone(), mutable));
            }
        }
        Ok(())
    }

    /// V-1: Wer durch die Verweise `refs` schreibt, verlangt freie Objekte.
    fn check_refs(&self, refs: &[ORef], e: &ast::Expr) -> R<()> {
        for o in refs {
            self.check_lock(o, true).map_err(|f| self.at(f, e))?;
        }
        Ok(())
    }

    /// Leiht `e` etwas über einen shared-Verweis (Variable oder Pfad)?
    #[inline]
    fn has_hold(&mut self, e: &'static ast::Expr) -> bool {
        self.asked(Ask::Holds, e)
    }

    /// Ruft ein Argument ab dem i-ten etwas auf?
    fn late_call(&mut self, args: &'static [ast::Arg], i: usize) -> bool {
        args.iter().skip(i).any(|a| a.borrow_mut || self.asked(Ask::Runs, &a.expr))
    }

    fn release_all(held: &Held) {
        for (o, mutable) in held.iter().rev() {
            Self::release(o, *mutable);
        }
    }

    fn check_lock(&self, o: &ORef, mutable: bool) -> R<()> {
        let b = o.lock.get();
        if (!mutable && b == -1) || (mutable && b != 0) {
            let how = if b == -1 { "writing" } else { "reading" };
            return Err(self.fatal("BorrowError", format!("The shared object is locked for {how}")));
        }
        Ok(())
    }

    fn acquire(&self, o: &ORef, mutable: bool) -> R<()> {
        self.check_lock(o, mutable)?;
        o.lock.set(if mutable { -1 } else { o.lock.get() + 1 });
        Ok(())
    }

    fn release(o: &ORef, mutable: bool) {
        o.lock.set(if mutable { 0 } else { (o.lock.get() - 1).max(0) });
    }

    /// Hinter einem Typparameter (Elemente, Schlüssel, `T`) kann ein Verweis `shared X` stehen, den
    /// der statische Typ nicht zeigt: Solange `equals`, `compareTo` oder `hash` eines solchen
    /// Objekts läuft, ist es lesend gesperrt, ebenso das Argument. Ist es schon gesperrt, hält die
    /// Sperre länger als der Aufruf.
    fn lend<'a>(&self, vs: impl IntoIterator<Item = &'a Value>) -> Held {
        let mut held = Held::new();
        for v in vs {
            if let Value::Obj(o, Form::Own | Form::Borrow | Form::Shared) = v {
                if o.rc.get() > 0 && o.lock.get() == 0 {
                    o.lock.set(1);
                    held.push((o.clone(), false));
                }
            }
        }
        held
    }

    /// Zugriff auf einen Ort mit shared-Wurzel prüfen.
    fn check_place(&self, e: &ast::Expr, mutable: bool) -> R<()> {
        match self.shared_root(e) {
            Some(o) => self.check_lock(&o, mutable).map_err(|f| self.at(f, e)),
            None => Ok(()),
        }
    }

    /// Ort eines Programmfehlers in der Meldung nennen (line im Quelltext).
    fn at(&self, f: Flow, e: &ast::Expr) -> Flow {
        Self::at_line(f, e.span.line)
    }

    fn at_line(f: Flow, line: u32) -> Flow {
        match f {
            Flow::Fatal(mut x) => {
                x.msg = format!("{} (line {line})", x.msg);
                Flow::Fatal(x)
            }
            other => other,
        }
    }

    /// Sperre bis zum Ende des aktuellen Blocks (ref-Variable, Gegenstand eines switch).
    /// None: die Wurzel ist kein shared-Verweis.
    fn lock_scope(&mut self, e: &ast::Expr, mutable: bool) -> R<Option<ORef>> {
        let Some(o) = self.shared_root(e) else { return Ok(None) };
        self.acquire(&o, mutable).map_err(|f| self.at(f, e))?;
        self.hold_block(&o, mutable);
        Ok(Some(o))
    }

    /// Wert einer lokalen Variable aus ihrem Initialisierer; eine Slice leiht ihre Quelle bis zum
    /// Blockende (Kapitel 5, „Lokale Slices").
    fn local_value(&mut self, name: &ast::Ident, init: &'static ast::Expr) -> R<Value> {
        let t = self.decl_ty(name);
        let slice = t.as_ref().is_some_and(Ty::is_slice) && self.has_hold(init);
        let from = if slice { self.begin_refs(init) } else { 0 };
        let v = self.eval_store(init)?;
        let v = match t {
            Some(t) => self.convert(v, &t)?,
            None => v,
        };
        if slice {
            let refs = self.take_refs(from);
            let roots = if self.may_hold(init, true) { self.hold_scope(init, true, false)? } else { Vec::new() };
            self.hold_refs_scope(refs, init, false, roots)?;
        }
        Ok(v)
    }

    // ------------------------------------------------------------ Freigabe

    /// Gibt einen besitzten Wert frei (Kapitel 5, Abschnitt 5.3). Scheitert die Freigabe eines
    /// Teils, enden die übrigen trotzdem (R-9.14).
    fn drop_value(&mut self, v: Value) -> R<()> {
        match v {
            Value::Obj(o, Form::Own) => self.destruct(&o),
            Value::Obj(o, Form::Shared) => {
                let n = o.rc.get().saturating_sub(1);
                o.rc.set(n);
                if n == 0 {
                    self.destruct(&o)
                } else {
                    Ok(())
                }
            }
            Value::Tuple(vs) | Value::Enum(_, _, vs) => self.drop_values(vs.into_iter().rev()),
            Value::Func(c) if c.own && Rc::strong_count(&c) == 1 => {
                self.drop_values(c.env.iter().rev().map(|(_, cell)| cell.replace(Value::Moved)))
            }
            _ => Ok(()),
        }
    }

    fn drop_values(&mut self, vs: impl IntoIterator<Item = Value>) -> R<()> {
        let mut r = Ok(());
        for x in vs {
            let d = self.drop_value(x);
            r = self.after_drop(r, d);
        }
        r
    }

    /// Destruktor, dann Felder in umgekehrter Reihenfolge, Basisklasse zuletzt (V-7).
    fn destruct(&mut self, o: &ORef) -> R<()> {
        if !o.alive.get() || o.dying.get() || self.fatals.get() >= 2 {
            return Ok(());
        }
        o.dying.set(true);
        let result = match o.class {
            None => {
                let elems = std::mem::take(&mut *o.slots.borrow_mut());
                self.drop_values(elems)
            }
            Some(d) if self.p.defs[d].is_handle() => {
                // R-15.10: Freigabefunktion genau einmal
                let ptr = match o.slots.borrow().first() {
                    Some(Value::U64(v)) => *v as usize,
                    _ => 0,
                };
                let free = self.w.st().natives.clone().and_then(|n| n.free_addr(d));
                match free {
                    Some(f) if ptr != 0 => {
                        // die Freigabefunktion darf gespeicherte Rückrufe freigeben (R-15.26)
                        self.in_c(false, || ffi::call_free(f, ptr));
                        match self.cb_failed.take() {
                            Some(f) => Err(Flow::Fatal(f)),
                            None => Ok(()),
                        }
                    }
                    _ => Ok(()),
                }
            }
            Some(d) => {
                let lay = self.layout(d);
                let levels: Vec<usize> = (0..lay.levels.len()).rev().collect();
                self.shield.set(self.shield.get() + 1);
                let r = self.destruct_levels(o, &lay, &levels);
                self.shield.set(self.shield.get() - 1);
                if self.shield.get() == 0 && self.cancel_due.take() { Self::combine(r, self.cancel_point()) } else { r }
            }
        };
        o.alive.set(false);
        result
    }

    /// Führt einen C-Aufruf aus, in dem C Rückrufe rufen darf (R-15.27). Mit `outside` und
    /// mehreren Threads ist die Sperre während des Aufrufs abgegeben; der Thread gilt solange
    /// als außerhalb von Cres (R-16.6).
    fn in_c<T>(&mut self, outside: bool, f: impl FnOnce() -> T) -> T {
        let threads = outside && self.w.is_active();
        let was = self.cb_outside;
        self.cb_outside = threads;
        if threads {
            self.leave_cres();
        }
        let me: *mut Interp = self;
        let prev = CURRENT.with(|c| c.replace(me));
        let r = f();
        CURRENT.with(|c| c.set(prev));
        if threads {
            self.enter_cres();
        }
        self.cb_outside = was;
        if let Some(msg) = self.cpp_failed.take() {
            if self.cb_failed.is_none() {
                if let Flow::Fatal(f) = self.fatal("NativeError", msg) {
                    self.cb_failed = Some(f);
                }
            }
        }
        r
    }

    /// Gibt die Sperre vor einem Aufruf ab, den nichts unterbricht (Eingabe, Pipe, C-Code). Der
    /// Thread steckt solange fest (R-16.6). Aufräumcode zählt nicht als festhängend: Auf ihn wartet
    /// das Programmende immer; nur nach einem gescheiterten Rückruf kehrt C vielleicht nie zurück.
    fn leave_cres(&mut self) {
        if (self.fatals.get() == 0 || self.cb_failed.is_some()) && self.shield.get() == 0 {
            self.w.st().external.insert(self.tid);
        }
        if self.w.cancelled() {
            self.w.bump();
        }
        self.w.release();
    }

    /// Nimmt die Sperre nach einem solchen Aufruf wieder. Gilt der Thread inzwischen als beendet,
    /// bleibt er hier stehen.
    fn enter_cres(&mut self) {
        self.w.acquire();
        if self.w.st().halted.contains(&self.tid) {
            self.w.park();
        }
        self.w.st().external.remove(&self.tid);
        if self.w.cancelled() {
            self.w.bump();
        }
    }

    /// Führt `f` mit abgegebener Sperre aus: ein Aufruf, den nichts unterbricht.
    pub(crate) fn outside<T>(&mut self, f: impl FnOnce() -> T) -> T {
        if !self.w.is_active() {
            return f();
        }
        self.leave_cres();
        let r = f();
        self.enter_cres();
        r
    }

    /// C ruft einen Rückruf. Nichts verlässt diese Methode als Fehler: Die Rahmen von C lassen
    /// sich nicht abwickeln; ein Fehler beendet das Programm am Ende des C-Aufrufs (R-15.28).
    unsafe fn run_callback(&mut self, data: &CbData, args: *const *const std::ffi::c_void, result: &mut u64) {
        if self.cb_failed.is_some() {
            return;
        }
        if !data.live.get() {
            if let Flow::Fatal(f) = self.fatal("NativeError", "C called a callback after its release or after the end of the call it was passed to") {
                self.cb_failed = Some(f);
            }
            return;
        }
        let outside = self.cb_outside;
        if outside {
            self.cb_outside = false;
            self.enter_cres();
        }
        let mut vals: Vec<Value> = Vec::new();
        let mut owned: Vec<ORef> = Vec::new();
        let mut problem: Option<&'static str> = None;
        let mut j = 1;
        for k in &data.params {
            // SAFETY: libffi übergibt je Parameter einen Zeiger auf einen Wert seines Typs.
            let v = unsafe {
                let a = *args.add(j);
                match k {
                    CbKind::I8 => Value::I8(*(a as *const i8)),
                    CbKind::I16 => Value::I16(*(a as *const i16)),
                    CbKind::I32 => Value::I32(*(a as *const i32)),
                    CbKind::I64 => Value::I64(*(a as *const i64)),
                    CbKind::U8 => Value::U8(*(a as *const u8)),
                    CbKind::U16 => Value::U16(*(a as *const u16)),
                    CbKind::U32 => Value::U32(*(a as *const u32)),
                    CbKind::U64 => Value::U64(*(a as *const u64)),
                    CbKind::F32 => Value::F32(*(a as *const f32)),
                    CbKind::F64 => Value::F64(*(a as *const f64)),
                    CbKind::Bool => Value::Bool(*(a as *const u8) != 0),
                    CbKind::Byte => Value::Byte(*(a as *const u8)),
                    CbKind::Str | CbKind::StrN => {
                        let p = *(a as *const *const std::ffi::c_char);
                        if p.is_null() {
                            if *k == CbKind::Str {
                                problem = Some("C passed NULL instead of a string to a callback");
                            }
                            Value::Null
                        } else {
                            match std::ffi::CStr::from_ptr(p).to_str() {
                                Ok(s) => Value::Str(Rc::from(s)),
                                Err(_) => {
                                    problem = Some("C passed a string that is not valid UTF-8 to a callback");
                                    Value::Null
                                }
                            }
                        }
                    }
                    CbKind::Bytes => {
                        let p = *(a as *const *const u8);
                        j += 1;
                        let n = *(*args.add(j) as *const usize);
                        let bytes: Vec<Value> = if p.is_null() { Vec::new() } else { std::slice::from_raw_parts(p, n).iter().map(|b| Value::Byte(*b)).collect() };
                        let o = self.new_vec(bytes);
                        owned.push(o.clone());
                        Value::Obj(o, Form::Borrow)
                    }
                    CbKind::Void => Value::Void,
                }
            };
            vals.push(v);
            j += 1;
        }
        let func = data.func.borrow().clone();
        data.running.set(data.running.get() + 1);
        let mut r = match (problem, func) {
            (Some(msg), _) => Err(self.fatal("NativeError", msg)),
            (None, Some(c)) => self.call_closure(&c, &mut vals),
            (None, None) => Err(self.internal("callback without a function value")),
        };
        for o in owned {
            let d = self.drop_value(Value::Obj(o, Form::Own));
            r = self.after_drop(r, d);
        }
        data.running.set(data.running.get() - 1);
        // R-15.26: Hat C ihn im Lauf freigegeben, endet der Funktionswert mit dem letzten Lauf
        if r.is_ok() && !data.live.get() && data.running.get() == 0 {
            if let Err(e) = self.end_callback(data) {
                r = Err(e);
            }
        }
        match r {
            Ok(v) => {
                // SAFETY: libffi erwartet das Ergebnis in voller Registerbreite bzw. als float/double.
                unsafe {
                    match data.ret {
                        CbKind::F32 => *(result as *mut u64 as *mut f32) = v.as_f64().unwrap_or(0.0) as f32,
                        CbKind::F64 => *(result as *mut u64 as *mut f64) = v.as_f64().unwrap_or(0.0),
                        CbKind::Bool => *result = v.as_bool() as u64,
                        CbKind::Byte => *result = match v {
                            Value::Byte(b) => b as u64,
                            _ => 0,
                        },
                        CbKind::Void => {}
                        _ => *result = v.as_i128().unwrap_or(0) as i64 as u64,
                    }
                }
            }
            Err(Flow::Throw(ex, _)) => {
                if let Err(Flow::Fatal(f)) = self.escaped::<()>(ex, "NativeError", |name, msg| format!("An exception left a callback from C: {name}: {msg}")) {
                    self.cb_failed = Some(f);
                }
            }
            Err(Flow::Fatal(f)) => self.cb_failed = Some(f),
            Err(_) => {}
        }
        if outside {
            self.leave_cres();
            self.cb_outside = true;
        }
    }

    /// C gibt einen own-Rückruf frei (R-15.26): Cres gibt den Funktionswert frei.
    fn release_callback(&mut self, data: &CbData) {
        if !data.live.get() {
            if self.cb_failed.is_none() {
                if let Flow::Fatal(f) = self.fatal("NativeError", "C released a callback more than once") {
                    self.cb_failed = Some(f);
                }
            }
            return;
        }
        data.live.set(false);
        // R-15.28: Nach einem gescheiterten Rückruf läuft kein Cres-Code mehr. R-15.26: Läuft er
        // gerade, gibt ihn sein Ende frei.
        if self.cb_failed.is_some() || data.running.get() > 0 {
            return;
        }
        let outside = self.cb_outside;
        if outside {
            self.cb_outside = false;
            self.enter_cres();
        }
        if let Err(Flow::Fatal(f)) = self.end_callback(data) {
            self.cb_failed = Some(f);
        }
        if outside {
            self.leave_cres();
            self.cb_outside = true;
        }
    }

    /// Gibt den Funktionswert eines freigegebenen Rückrufs frei; der Kontext bleibt bestehen.
    fn end_callback(&mut self, data: &CbData) -> R<()> {
        CB_HELD.lock().unwrap().retain(|a| *a != data as *const CbData as usize);
        let func = data.func.borrow_mut().take();
        match func {
            Some(c) => self.drop_value(Value::Func(c)),
            None => Ok(()),
        }
    }

    /// Ein Aufruf scheitert mit `why`, bevor C läuft (R-15.11): Die own-Argumente gehören noch
    /// Cres und werden wie bei jeder Methode in umgekehrter Reihenfolge freigegeben.
    fn not_called(&mut self, m: &MethodInfo, args: &mut [Value], why: Flow) -> R<Value> {
        let mut r = Err(why);
        for (p, a) in m.params.iter().zip(args.iter_mut()).rev() {
            if p.mode == Mode::Own {
                let d = self.drop_value(take_argument(a));
                r = Self::combine(r, d);
            }
        }
        r.map(|_| Value::Void)
    }

    /// Aufruf einer Methode einer extern-Klasse (R-15.11): eine Abbruchstelle vor dem Aufruf und
    /// nach der Rückkehr aus C (R-16.6).
    fn call_c(&mut self, m: &MethodInfo, args: &mut [Value]) -> R<Value> {
        if let Err(e) = self.cancel_point() {
            return self.not_called(m, args, e);
        }
        let v = self.call_c_now(m, args)?;
        match self.cancel_point() {
            Ok(()) => Ok(v),
            Err(e) => {
                let d = self.drop_value(v);
                Self::combine(Err(e), d).map(|()| Value::Void)
            }
        }
    }

    fn call_c_now(&mut self, m: &MethodInfo, args: &mut [Value]) -> R<Value> {
        use ffi::{CRet, CResult, CVal};
        let Some(natives) = self.w.st().natives.clone() else { return Err(self.internal("C libraries not loaded")) };
        let addr = match natives.func(self.p, m.owner, &m.name) {
            Ok(a) => a,
            Err(problem) if problem.is_empty() => return Err(self.internal(format!("Symbol {} not loaded", m.name))),
            Err(problem) => {
                // R-15.22: Aufruf in eine optionale Bibliothek, die nicht verfügbar ist
                let lib = self.p.defs[m.owner].ext.as_ref().map(|e| e.lib.clone()).unwrap_or_default();
                let why = self.fatal("NativeError", format!(
                    "{} cannot be called: the optional C library \"{lib}\" is not available ({problem})", m.name));
                return self.not_called(m, args, why);
            }
        };
        // 2. Argumente nach C umwandeln (R-15.6 bis R-15.10), zuerst prüfen, was scheitern kann
        let nul = m.params.iter().zip(args.iter()).find(|(p, v)| {
            matches!(p.ty, Ty::Prim(P::String)) && matches!((*v).clone().opened(), Value::Str(s) if s.contains('\0'))
        });
        if let Some((p, _)) = nul {
            let why = self.fatal("NativeError", format!("The string argument {} of {} contains the character U+0000", p.name, m.name));
            return self.not_called(m, args, why);
        }
        let mut cargs: Vec<CVal> = Vec::new();
        let mut strings: Vec<std::ffi::CString> = Vec::new();
        let mut buffers: Vec<(Vec<u8>, Option<ORef>)> = Vec::new();
        let mut moved: Vec<ORef> = Vec::new();
        // erst alle Puffer anlegen, dann Zeiger nehmen (die Vektoren dürfen sich danach nicht mehr bewegen)
        enum Pending {
            Val(CVal),
            Str(usize),
            Bytes(usize),
            Callback(usize),
        }
        // Rückrufe: Closure von libffi, Kontext und ob C ihn behält (own)
        let mut callbacks: Vec<(ffi::Closure<'static>, *mut CbData, bool)> = Vec::new();
        let mut taken: Vec<usize> = Vec::new();
        let mut pending = Vec::new();
        for (i, (p, v)) in m.params.iter().zip(args.iter()).enumerate() {
            // M63: An C geht der Wert, nie die Zelle eines geteilten Werts
            let opened = v.cell().map(|_| v.clone().opened());
            let v = opened.as_ref().unwrap_or(v);
            let item = match (&p.ty, v) {
                (Ty::Func(ps, r), Value::Func(c)) => {
                    // R-15.25, R-15.26: Funktionszeiger und Kontext; bei own hält C den Funktionswert
                    let params: Vec<CbKind> = ps.iter().map(|a| cb_kind(&a.ty)).collect();
                    let ret = cb_kind(r);
                    let mut ctypes = Vec::new();
                    for k in &params {
                        ctypes.push(cb_ctype(*k));
                        if *k == CbKind::Bytes {
                            ctypes.push(CRet::Ptr);
                        }
                    }
                    let cif = ffi::callback_cif(&ctypes, cb_ctype(ret));
                    let data = Box::into_raw(Box::new(CbData { tid: self.tid, func: RefCell::new(Some(c.clone())), params, ret, live: Cell::new(true), running: Cell::new(0) }));
                    // SAFETY: Der Kontext lebt, bis er nach dem Aufruf freigegeben wird (geliehen),
                    // oder für immer (own; so fällt ein Aufruf nach release auf).
                    let closure = ffi::Closure::new(cif, cb_entry, unsafe { &*data });
                    let own = p.mode == Mode::Own;
                    if own {
                        taken.push(i);
                        CB_HELD.lock().unwrap().push(data as usize);
                    }
                    callbacks.push((closure, data, own));
                    Pending::Callback(callbacks.len() - 1)
                }
                (Ty::Prim(P::String), Value::Str(s)) => {
                    let Ok(c) = std::ffi::CString::new(s.as_bytes()) else { return Err(self.internal("U+0000 in a string for C")) };
                    strings.push(c);
                    Pending::Str(strings.len() - 1)
                }
                (Ty::Vector(_), Value::Obj(o, _)) => {
                    let bytes: Vec<u8> = o.slots.borrow().iter().map(|x| match x {
                        Value::Byte(b) => *b,
                        _ => 0,
                    }).collect();
                    buffers.push((bytes, (p.mode == Mode::Mut).then(|| o.clone())));
                    Pending::Bytes(buffers.len() - 1)
                }
                (Ty::Named(..), Value::Obj(o, _)) => {
                    let ptr = match o.slots.borrow().first() {
                        Some(Value::U64(x)) => *x as usize,
                        _ => 0,
                    };
                    if p.mode == Mode::Own {
                        moved.push(o.clone());
                    }
                    Pending::Val(CVal::Ptr(ptr as *mut std::ffi::c_void))
                }
                (_, Value::I8(x)) => Pending::Val(CVal::I8(*x)),
                (_, Value::I16(x)) => Pending::Val(CVal::I16(*x)),
                (_, Value::I32(x)) => Pending::Val(CVal::I32(*x)),
                (_, Value::I64(x)) => Pending::Val(CVal::I64(*x)),
                (_, Value::U8(x)) => Pending::Val(CVal::U8(*x)),
                (_, Value::U16(x)) => Pending::Val(CVal::U16(*x)),
                (_, Value::U32(x)) => Pending::Val(CVal::U32(*x)),
                (_, Value::U64(x)) => Pending::Val(CVal::U64(*x)),
                (_, Value::F32(x)) => Pending::Val(CVal::F32(*x)),
                (_, Value::F64(x)) => Pending::Val(CVal::F64(*x)),
                (_, Value::Bool(x)) => Pending::Val(CVal::U8(*x as u8)),
                (_, Value::Byte(x)) => Pending::Val(CVal::U8(*x)),
                _ => return Err(self.internal(format!("Argument {} of {} cannot be converted to C", p.name, m.name))),
            };
            pending.push(item);
        }
        for i in taken {
            // own Func: der Besitz geht an C; der Kontext hält den einzigen Verweis
            drop(take_argument(&mut args[i]));
        }
        for item in pending {
            match item {
                Pending::Callback(i) => {
                    let (closure, data, own) = &callbacks[i];
                    cargs.push(CVal::Ptr(*closure.code_ptr() as *mut std::ffi::c_void));
                    cargs.push(CVal::Ptr(*data as *mut std::ffi::c_void));
                    if *own {
                        cargs.push(CVal::Ptr(cb_release as *mut std::ffi::c_void));
                    }
                }
                Pending::Val(v) => cargs.push(v),
                Pending::Str(i) => cargs.push(CVal::Ptr(strings[i].as_ptr() as *mut std::ffi::c_void)),
                Pending::Bytes(i) => {
                    let len = buffers[i].0.len();
                    cargs.push(CVal::Ptr(buffers[i].0.as_mut_ptr() as *mut std::ffi::c_void));
                    cargs.push(CVal::Size(len));
                }
            }
        }
        let ret_ty = m.ret.ty();
        let cret = match ret_ty.core() {
            Ty::Void => CRet::Void,
            Ty::Prim(P::I8) => CRet::I8,
            Ty::Prim(P::I16) => CRet::I16,
            Ty::Prim(P::I32) => CRet::I32,
            Ty::Prim(P::I64) => CRet::I64,
            Ty::Prim(P::Ui8 | P::Bool | P::Byte) => CRet::U8,
            Ty::Prim(P::Ui16) => CRet::U16,
            Ty::Prim(P::Ui32) => CRet::U32,
            Ty::Prim(P::Ui64) => CRet::U64,
            Ty::Prim(P::F32) => CRet::F32,
            Ty::Prim(P::F64) => CRet::F64,
            _ => CRet::Ptr,
        };
        // 3. Ausgaben leeren (V-15.6)
        {
            use std::io::Write;
            let _ = std::io::stdout().flush();
            let _ = std::io::stderr().flush();
        }
        // 4. Aufruf
        // SAFETY: Die Signatur folgt aus der geprüften Deklaration (R-15.6); dass C sich daran
        // hält, ist die Bedingung aus R-15.16.
        // Mit mehreren Threads ist die Sperre während des Aufrufs abgegeben; der Thread gilt
        // solange als außerhalb von Cres (R-16.6).
        let r = self.in_c(true, || unsafe { ffi::call(addr, &cargs, cret) });
        for (closure, data, own) in callbacks {
            if own {
                // C hält Funktionszeiger und Kontext bis release und darüber hinaus
                std::mem::forget(closure);
            } else {
                // R-15.25: ein geliehener Rückruf endet mit dem Aufruf
                drop(closure);
                // SAFETY: data stammt aus Box::into_raw oben und wird nur hier freigegeben.
                drop(unsafe { Box::from_raw(data) });
            }
        }
        // Was C geschrieben und übernommen hat, gilt auch nach einem gescheiterten Rückruf (R-15.28)
        for (bytes, target) in &buffers {
            if let Some(o) = target {
                let mut slots = o.slots.borrow_mut();
                for (slot, b) in slots.iter_mut().zip(bytes) {
                    *slot = Value::Byte(*b);
                }
            }
        }
        for o in moved {
            // own H: der Besitz ging an C; Cres gibt das Handle nicht mehr frei
            o.slots.borrow_mut().clear();
            o.alive.set(false);
        }
        if let Some(f) = self.cb_failed.take() {
            return Err(Flow::Fatal(f));
        }
        // Ergebnis umwandeln
        let nullable = matches!(ret_ty, Ty::Nullable(_));
        Ok(match (ret_ty.core(), r) {
            (Ty::Void, _) => Value::Void,
            (Ty::Prim(P::String), CResult::Ptr(ptr)) => {
                if ptr == 0 {
                    if nullable {
                        Value::Null
                    } else {
                        return Err(self.fatal("NativeError", format!("{} returned NULL instead of a string", m.name)));
                    }
                } else {
                    // SAFETY: C liefert einen nullterminierten String (R-15.8, R-15.16).
                    let c = unsafe { std::ffi::CStr::from_ptr(ptr as *const std::ffi::c_char) };
                    match c.to_str() {
                        Ok(s) => Value::Str(Rc::from(s)),
                        Err(_) => return Err(self.fatal("NativeError", format!("{} returned a string that is not valid UTF-8", m.name))),
                    }
                }
            }
            (Ty::Named(d, _), CResult::Ptr(ptr)) => {
                if ptr == 0 {
                    if nullable {
                        Value::Null
                    } else {
                        return Err(self.fatal("NativeError", format!("{} returned NULL instead of a handle", m.name)));
                    }
                } else {
                    let o = Rc::new(Obj { class: Some(*d), slots: RefCell::new(vec![Value::U64(ptr as u64)]), rc: Cell::new(0), alive: Cell::new(true), dying: Cell::new(false), lock: Cell::new(0), targs: RefCell::new(Vec::new()), index: Default::default(), cell: false });
                    self.register(&o);
                    Value::Obj(o, Form::Own)
                }
            }
            (Ty::Prim(P::Bool), CResult::U(x)) => Value::Bool(x != 0),
            (Ty::Prim(P::Byte), CResult::U(x)) => Value::Byte(x as u8),
            (Ty::Prim(P::Ui8), CResult::U(x)) => Value::U8(x as u8),
            (Ty::Prim(P::Ui16), CResult::U(x)) => Value::U16(x as u16),
            (Ty::Prim(P::Ui32), CResult::U(x)) => Value::U32(x as u32),
            (Ty::Prim(P::Ui64), CResult::U(x)) => Value::U64(x),
            (Ty::Prim(P::I8), CResult::I(x)) => Value::I8(x as i8),
            (Ty::Prim(P::I16), CResult::I(x)) => Value::I16(x as i16),
            (Ty::Prim(P::I32), CResult::I(x)) => Value::I32(x as i32),
            (Ty::Prim(P::I64), CResult::I(x)) => Value::I64(x),
            (Ty::Prim(P::F32), CResult::F32(x)) => Value::F32(x),
            (Ty::Prim(P::F64), CResult::F64(x)) => Value::F64(x),
            _ => return Err(self.internal(format!("Result of {} cannot be converted", m.name))),
        })
    }

    /// V-7: zuerst die Destruktoren (von der Klasse zur Basis), dann die Felder in
    /// umgekehrter Deklarationsreihenfolge, die Felder der Basisklasse zuletzt.
    /// `levels` sind die Stufen, deren Destruktor läuft; freigegeben werden alle gesetzten Felder.
    /// Beides geschieht auch dann ganz, wenn ein Destruktor scheitert (R-9.14).
    fn destruct_levels(&mut self, o: &ORef, lay: &Layout, levels: &[usize]) -> R<()> {
        let mut r = Ok(());
        for &i in levels {
            let c = lay.levels[i].0;
            let d = self.run_destructor(o, c);
            r = self.after_drop(r, d);
        }
        // auch eingebaute Inhalte hinter den deklarierten Feldern (Map, Set, StringBuilder)
        let n = o.slots.borrow().len().max(lay.len);
        let d = self.drop_fields(o, n);
        self.after_drop(r, d)
    }

    fn drop_fields(&mut self, o: &ORef, upto: usize) -> R<()> {
        let mut r = Ok(());
        for k in (0..upto).rev() {
            let x = std::mem::replace(&mut o.slots.borrow_mut()[k], Value::Moved);
            let d = self.drop_value(x);
            r = self.after_drop(r, d);
        }
        r
    }

    fn run_destructor(&mut self, o: &ORef, c: DefId) -> R<()> {
        let body = self.members(c).iter().find_map(|m| match m {
            ast::ClassMember::Destructor(b, _) => Some(b),
            _ => None,
        });
        let Some(body) = body else { return Ok(()) };
        if self.aborting.get() {
            return Ok(());
        }
        let label = FrameLabel::Member(c, "destructor");
        let file = self.p.defs[c].file;
        // R-16.6: In einem Destruktor liegt keine Abbruchstelle
        self.shield.set(self.shield.get() + 1);
        let r = self
            .enter(Frame { scope_start: self.scopes.len(), env: Vec::new(), this: Some(Value::Obj(o.clone(), Form::Borrow)), class: Some(c), file, label, locks: Vec::new(), mtargs: Vec::new() })
            .and_then(|()| {
                let r = self.block(body);
                self.leave(r)
            });
        self.shield.set(self.shield.get() - 1);
        match r {
            Ok(_) => Ok(()),
            // V-11: Eine Exception, die einen Destruktor verlässt, beendet das Programm.
            Err(Flow::Throw(ex, _)) => self.escaped(ex, "DestructorError", |_, msg| format!("An exception escaped a destructor: {msg}")),
            Err(e) => Err(e),
        }
    }

    /// Eine Exception, die eine Grenze nicht überschreiten darf, wird zum Programmfehler `name`;
    /// sie selbst wird danach freigegeben. `text`: aus Klassenname und Beschreibung
    fn escaped<T>(&mut self, ex: Value, name: &'static str, text: impl FnOnce(&str, &str) -> String) -> R<T> {
        let (msg, d) = self.describe_status(&ex);
        let class = ex.obj().and_then(|o| o.class).map(|d| self.p.defs[d].name.clone()).unwrap_or_default();
        let e = self.fatal(name, text(&class, &msg));
        let r = self.after_drop(d, Err(e));
        let d = self.drop_value(ex);
        self.after_drop(r, d).and_then(|_| unreachable!())
    }

    fn enter(&mut self, f: Frame) -> R<()> {
        self.tick()?;
        let limit = CALL_DEPTH.load(std::sync::atomic::Ordering::Relaxed);
        if self.frames.len() >= limit + self.depth_over {
            self.depth_over = DEPTH_UNWIND;
            return Err(self.fatal("StackOverflowError", format!("More than {limit} nested calls")));
        }
        self.push_scope();
        self.frames.push(f);
        Ok(())
    }

    /// `enter` für einen Aufruf mit den Argumenten `args`. Sie gehören ihm, sobald er an der Reihe ist:
    /// Kann er nicht beginnen (R-12.10, R-16.6), enden sie hier, das letzte zuerst (R-9.11).
    fn enter_call(&mut self, f: Frame, args: &mut [Value]) -> R<()> {
        let r = self.enter(f);
        if r.is_ok() {
            return r;
        }
        let d = self.drop_values(args.iter_mut().rev().map(take_argument));
        self.after_drop(r, d)
    }

    /// Rahmen verlassen: Parameter freigeben; `return` wird zum Ergebnis.
    fn leave(&mut self, mut r: R<()>) -> R<Value> {
        let scope_start = self.frame().scope_start;
        while self.scopes.len() > scope_start {
            r = self.pop_scope(r);
        }
        self.frames.pop();
        match r {
            Ok(()) => Ok(Value::Void),
            Err(Flow::Return(v)) => Ok(v),
            Err(e) => Err(e),
        }
    }

    /// Initialisierer eines Felds; seine Zwischenwerte enden mit ihm wie bei einer Anweisung.
    fn eval_initializer(&mut self, frame: Frame, expr: &'static ast::Expr) -> R<Value> {
        self.enter(frame)?;
        let result = self.return_value(expr);
        self.leave(result)
    }

    /// Der Rumpf `=> e` eines Lambdas oder ein Initialisierer: eine eigene Anweisung wie `return e;`
    fn return_value(&mut self, e: &'static ast::Expr) -> R<()> {
        self.with_temps(|it| it.eval_store(e).and_then(|v| Err(Flow::Return(v))))
    }

    // ------------------------------------------------------------ Start

    fn main(&mut self, args: &[String]) -> i32 {
        let main = self.p.ws.files.iter().enumerate().find_map(|(i, f)| {
            if self.p.is_std_file(i) {
                return None;
            }
            f.unit.decls.iter().find_map(|d| match d {
                ast::TopDecl::Main(m) => Some((i, m)),
                _ => None,
            })
        });
        let Some((file, m)) = main else {
            self.w.st().console.write_stderr("Missing main");
            return 2;
        };
        // R-15.12: alle C-Bibliotheken vor main laden und alle Symbole auflösen
        if self.p.defs.iter().any(|d| d.ext.is_some()) {
            match ffi::load(self.p) {
                Ok(n) => self.w.st().natives = Some(Rc::new(n)),
                Err((msg, _)) => {
                    self.w.st().console.write_stderr(&format!("NativeError: {msg}\n"));
                    return 2;
                }
            }
        }
        let argv: Vec<Value> = args.iter().map(|a| Value::Str(Rc::from(a.as_str()))).collect();
        let vec = self.new_vec(argv);
        let frame = Frame { scope_start: self.scopes.len(), env: Vec::new(), this: None, class: None, file, label: FrameLabel::Bare("main"), locks: Vec::new(), mtargs: Vec::new() };
        self.push_scope();
        self.frames.push(frame);
        self.declare(&m.args.name, Value::Obj(vec, Form::Own));
        let r = self.block(&m.body);
        let mut r = self.leave(r);
        if self.w.is_active() {
            self.end_main();
        }
        if self.check && r.is_ok() && !self.shared_used && !self.w.st().sync_used {
            // M59: Statische Konstanten leben bis zum Ende des Programms; ihre Werte (Vektoren)
            // sind kein Leck und werden vor dem Zählen freigegeben.
            let statics: Vec<Value> = self.statics.drain().map(|(_, v)| v).collect();
            for v in statics {
                if let Err(e) = self.drop_value(v) {
                    r = Err(e);
                    break;
                }
            }
        }
        if self.check && r.is_ok() && !self.shared_used && !self.w.st().sync_used {
            let left = self.heap.iter().filter(|o| o.alive.get()).count();
            if left > 0 {
                r = Err(self.fatal("InvariantViolation", format!("Leak without shared ownership: {left} objects remain live after main returns")));
            }
        }
        if let Err(Flow::Throw(ex, trace)) = r {
            // Die Exception gehört niemandem mehr, und ihr Destruktor läuft als unterster Rahmen: Die
            // Invariantenprüfung sähe ihre Felder als verloren an
            self.check = false;
            let (msg, d) = self.describe_status(&ex);
            let name = ex.obj().and_then(|o| o.class).map(|d| self.p.defs[d].name.clone()).unwrap_or_default();
            self.report(&name, &msg, trace);
            // R-9.14, R-9.15: ein Programmfehler in describe() oder im Destruktor der Exception
            let x = self.drop_value(ex);
            r = self.after_drop(d, x).map(|_| Value::I32(1));
        }
        match r {
            Ok(v) => v.as_i128().unwrap_or(0) as i32,
            Err(Flow::Fatal(f)) if f.name == "InvariantViolation" => {
                self.w.st().console.write_stderr(&format!("Internal error (invariant checking): {}\n", f.msg));
                3
            }
            Err(Flow::Fatal(f)) => {
                self.w.report_fatal(f.name, &f.msg, &f.trace, self.release);
                2
            }
            Err(_) => 0,
        }
    }

    /// Meldung einer ungefangenen Exception oder eines Programmfehlers, im Debugmodus mit Stacktrace
    fn report(&mut self, name: &str, msg: &str, trace: Vec<String>) {
        let mut text = format!("{name}: {msg}\n");
        if !self.release {
            for t in trace {
                text.push_str(&format!("    at {t}\n"));
            }
        }
        self.w.st().console.write_stderr(&text);
    }

    fn describe(&mut self, ex: &Value) -> String {
        self.describe_status(ex).0
    }

    /// Dazu der Programmfehler, der `describe()` oder den Destruktor der zweiten Exception beendet hat
    fn describe_status(&mut self, ex: &Value) -> (String, R<()>) {
        let Some(o) = ex.obj().cloned() else { return (String::new(), Ok(())) };
        let Some(d) = o.class else { return (String::new(), Ok(())) };
        let m = self.p.methods_of(&Ty::Named(d, Vec::new()), "describe").into_iter().find(|m| m.params.is_empty() && m.has_body);
        // Die Exception gehört hier niemandem mehr (sie ist schon aus dem Programm heraus); die
        // Invariantenprüfung nach jeder Anweisung von describe sähe sie als verloren an.
        let check = std::mem::replace(&mut self.check, false);
        let r = match m {
            Some(m) => match self.call_method(&m, Some(Value::Obj(o.clone(), Form::Borrow)), &mut []) {
                Ok(v) => (v.as_str().unwrap_or("").to_string(), Ok(())),
                // R-9.15: describe() scheitert; ersatzweise das Feld message mit einem Hinweis
                // auf die zweite Exception, die freigegeben wird
                Err(e) => {
                    let idx = self.layout(d).index.get("message").copied();
                    let mut s = idx
                        .and_then(|i| o.slots.borrow().get(i).and_then(|v| v.as_str().map(str::to_string)))
                        .unwrap_or_default();
                    match e {
                        Flow::Throw(second, _) => {
                            let name = second.obj().and_then(|x| x.class).map(|c| self.p.defs[c].name.clone()).unwrap_or_default();
                            s.push_str(&format!(" (describe() threw {name})"));
                            let d = self.drop_value(second);
                            (s, d)
                        }
                        e => (s, Err(e)),
                    }
                }
            },
            None => (String::new(), Ok(())),
        };
        self.check = check;
        r
    }

    // ------------------------------------------------------------ Anweisungen

    fn block(&mut self, b: &'static ast::Block) -> R<()> {
        self.with_scope(|it| {
            for s in &b.stmts {
                it.stmt(s)?;
                if it.check && it.frames.len() == 1 && it.scopes.len() == 2 {
                    // Werte in Kanälen und anderen Threads sieht die Prüfung nicht.
                    if !it.w.st().sync_used {
                        it.check_invariants()?;
                    }
                }
            }
            Ok(())
        })
    }

    // ------------------------------------------------------------ Prüfmodus

    /// Invarianten aus Kapitel 5, Abschnitt 6.2, zwischen zwei Anweisungen auf oberster Ebene von `main`
    /// (dann ist kein Wert unterwegs; alle Werte liegen in Variablen, Feldern oder Zwischenwerten).
    fn check_invariants(&mut self) -> R<()> {
        use std::collections::HashSet;
        let mut own: HashMap<*const Obj, usize> = HashMap::new();
        let mut sh: HashMap<*const Obj, usize> = HashMap::new();
        let mut problems: Vec<String> = Vec::new();
        let mut seen_cells: HashSet<*const RefCell<Value>> = HashSet::new();
        let mut stack: Vec<(Value, String)> = Vec::new();
        for (i, f) in self.frames.iter().enumerate() {
            let end = self.frames.get(i + 1).map_or(self.scopes.len(), |next| next.scope_start);
            for (n, c) in self.scopes[f.scope_start..end].iter().flatten().chain(f.env.iter()) {
                if seen_cells.insert(Rc::as_ptr(c)) {
                    stack.push((c.borrow().clone(), format!("variable {n} in frame {i}")));
                }
            }
            if let Some(v) = &f.this {
                stack.push((v.clone(), format!("this in frame {i}")));
            }
        }
        for v in self.temps.iter().flatten() {
            stack.push((v.clone(), "temporary value".into()));
        }
        for v in self.statics.values() {
            stack.push((v.clone(), "static field".into()));
        }
        for a in CB_HELD.lock().unwrap().iter() {
            // SAFETY: Die Kontexte übernommener Rückrufe werden nie freigegeben.
            let data = unsafe { &*(*a as *const CbData) };
            if let Some(c) = data.func.borrow().as_ref() {
                stack.push((Value::Func(c.clone()), "callback held by C".into()));
            }
        }
        let live: Vec<ORef> = self.heap.iter().filter(|o| o.alive.get() && !o.dying.get()).cloned().collect();
        for o in &live {
            for (k, v) in o.slots.borrow().iter().enumerate() {
                stack.push((v.clone(), format!("object field {k}")));
            }
        }
        while let Some((v, wo)) = stack.pop() {
            let form = form_of(&v);
            match v {
                Value::Obj(o, _) | Value::Slice(o, _, _) if form != Form::Weak => {
                    if !o.alive.get() && !o.dying.get() {
                        let rule = if form == Form::Borrow { "I-4" } else { "I-2" };
                        problems.push(format!("{rule}: {wo} refers to a freed object"));
                        continue;
                    }
                    match form {
                        Form::Own => *own.entry(Rc::as_ptr(&o)).or_default() += 1,
                        Form::Shared => *sh.entry(Rc::as_ptr(&o)).or_default() += 1,
                        _ => {}
                    }
                }
                Value::Tuple(vs) | Value::Enum(_, _, vs) => stack.extend(vs.into_iter().map(|x| (x, wo.clone()))),
                Value::Func(c) if c.own => {
                    for (n, cell) in &c.env {
                        if seen_cells.insert(Rc::as_ptr(cell)) {
                            stack.push((cell.borrow().clone(), format!("captured variable {n}")));
                        }
                    }
                }
                _ => {}
            }
        }
        for o in &live {
            let ptr = Rc::as_ptr(o);
            let (n_own, n_sh) = (own.get(&ptr).copied().unwrap_or(0), sh.get(&ptr).copied().unwrap_or(0));
            // M63: eine Zelle ist weder Vektor noch Objekt einer Klasse
            let what = o.class.map(|d| self.p.defs[d].name.clone()).unwrap_or_else(|| if o.cell { "value".into() } else { "vector".into() });
            if o.rc.get() == 0 {
                if n_own != 1 || n_sh != 0 {
                    problems.push(format!("I-1: {what} has {n_own} own references and {n_sh} shared references"));
                }
            } else {
                self.shared_used = true;
                if n_own != 0 || n_sh != o.rc.get() {
                    problems.push(format!("I-1: shared {what} has rc={}, with {n_sh} shared references and {n_own} own references", o.rc.get()));
                }
            }
            if o.lock.get() != 0 && o.rc.get() < 1 {
                problems.push(format!("I-5: locked {what} with rc={}", o.rc.get()));
            }
        }
        self.heap.retain(|o| o.alive.get());
        match problems.first() {
            Some(p) => Err(self.fatal("InvariantViolation", p.clone())),
            None => Ok(()),
        }
    }

    fn stmt(&mut self, s: &'static ast::Stmt) -> R<()> {
        self.with_temps(|it| it.stmt_kind(s))
    }

    /// `f` als eigene Anweisung mit eigener Liste der Zwischenwerte; danach werden sie freigegeben, der
    /// zuletzt entstandene zuerst (V-7, R-12.11).
    fn with_temps(&mut self, f: impl FnOnce(&mut Self) -> R<()>) -> R<()> {
        self.temps.push(Vec::new());
        let r = f(self);
        self.end_temps(r)
    }

    /// Gibt die Zwischenwerte einer Anweisung mit dem Ergebnis `r` frei, den zuletzt entstandenen
    /// zuerst (V-7)
    fn end_temps<T>(&mut self, mut r: R<T>) -> R<T> {
        let temps = self.temps.pop().unwrap_or_default();
        for t in temps.into_iter().rev() {
            let d = self.drop_value(t);
            r = self.after_drop(r, d);
        }
        r
    }

    /// Ein Durchlauf einer Schleife: vorher eine Abbruchstelle (R-16.6)
    fn sub_stmt(&mut self, s: &'static ast::Stmt) -> R<()> {
        self.tick()?;
        self.with_scope(|it| it.stmt(s))
    }

    fn cond(&mut self, e: &'static ast::Expr) -> R<bool> {
        self.temps.push(Vec::new());
        let r = self.eval(e).map(|v| v.as_bool());
        // M53: wie am Ende einer Anweisung, der zuletzt entstandene Zwischenwert zuerst
        self.end_temps(r)
    }

    fn decl_ty(&self, name: &ast::Ident) -> Option<Ty> {
        self.p.rt.decls.get(&(self.file(), name.span)).cloned()
    }

    fn stmt_kind(&mut self, s: &'static ast::Stmt) -> R<()> {
        match &s.kind {
            S::Block(b) => self.block(b),
            S::LocalVar(d) => self.local_var(d),
            S::Ref { name, init, mutable, .. } => {
                let mut target = init;
                while let E::Paren(x) | E::As { expr: x, .. } = &target.kind {
                    target = x;
                }
                let t = self.decl_ty(name);
                if !*mutable && t.as_ref().is_some_and(is_shared_ty) && !names_source(&name.name) && !self.has_own_arm(init) {
                    // R-8.23: Ein Teil vom Typ shared D hält einen eigenen Verweis und sperrt nichts,
                    // wie die Schleifenvariable ohne Zerlegung
                    let v = self.eval(init)?;
                    let v = self.own_copy(v);
                    self.declare(&name.name, v);
                    return Ok(());
                }
                // R-5.24: Nach einer Borrow-Rückgabe bleibt der Empfänger bis zum Blockende gesperrt.
                // M40: ref mut auf einen kopierbaren Wert bindet den Ort (R-8.19)
                let t = t.map(|t| if *mutable { self.lent_ty(target, &t).into_owned() } else { t });
                let whole = *mutable && t.as_ref().is_some_and(|t| self.replaceable(t));
                let from = if whole { self.begin_lent(target) } else { self.begin_refs(init) };
                let v = match (&target.kind, &t) {
                    (E::Call { .. }, Some(t)) if *mutable => self.place_value(target, t)?,
                    (_, Some(t)) if *mutable && matches!(init.kind, E::Paren(_) | E::Name(_) | E::Member { .. } | E::Index { .. }) => self.place_value(target, t)?,
                    _ => self.eval(init)?,
                };
                let refs = self.take_refs(from);
                let base = borrow_base(target);
                let choice = base.is_some_and(|b| matches!(b.kind, E::Conditional { .. } | E::Coalesce { .. }));
                let roots = match base {
                    // die Variable selbst ist der Ort, nicht das Objekt hinter ihrem Verweis
                    Some(base) if whole && std::ptr::eq(base, target) => Vec::new(),
                    Some(base) => self.lock_scope(base, *mutable)?.into_iter().collect(),
                    None => Vec::new(),
                };
                if !refs.is_empty() {
                    self.hold_refs_scope(refs, init, *mutable, roots)?;
                }
                // Eine Auswahl (nur in einer umgeschriebenen Kette) kann ein Zwischenwert sein; er
                // gehört dann der Variablen und lebt bis zum Blockende
                let v = if choice { v } else { self.temp(v) };
                // M63: ref X r = t; mit einem geteilten Wert t bindet an den Platz seiner Zelle
                // (gesperrt ist sie über die Wurzel oder den Pfad wie ein shared-Objekt)
                let v = match t {
                    Some(t) if v.cell().is_some() => self.open_place(v, &t, *mutable),
                    // Ein lesender Borrow auf einen Grundwert ist eine Kopie, vom Typ der Variable
                    Some(t) if !*mutable && prim_of_value(&v).is_some() => self.convert(v, &t)?,
                    _ => v,
                };
                self.declare(&name.name, v);
                Ok(())
            }
            S::Tuple(d) => {
                let v = self.eval_store(&d.init)?;
                self.bind_tuple(&d.vars, v)
            }
            S::Expr(es) => self.expr_stmt(es),
            S::Discard(e) => {
                let v = self.eval(e)?;
                self.drop_value(v)
            }
            S::If { cond, then, otherwise } => {
                if self.cond(cond)? {
                    self.with_scope(|it| it.stmt(then))
                } else if let Some(o) = otherwise {
                    self.with_scope(|it| it.stmt(o))
                } else {
                    Ok(())
                }
            }
            S::While { cond, body } => {
                while self.cond(cond)? {
                    match self.sub_stmt(body) {
                        Err(Flow::Break) => break,
                        Err(Flow::Continue) | Ok(()) => {}
                        Err(e) => return Err(e),
                    }
                }
                Ok(())
            }
            S::DoWhile { body, cond } => {
                loop {
                    match self.sub_stmt(body) {
                        Err(Flow::Break) => break,
                        Err(Flow::Continue) | Ok(()) => {}
                        Err(e) => return Err(e),
                    }
                    if !self.cond(cond)? {
                        break;
                    }
                }
                Ok(())
            }
            // Der Anfangsteil und jeder Ausdruck der Fortschaltung sind eigene Anweisungen (V-7)
            S::For { init, cond, update, body } => self.with_scope(|it| {
                match init {
                    Some(ast::ForInit::Var(d)) => it.with_temps(|it| it.local_var(d))?,
                    Some(ast::ForInit::Tuple(d)) => it.with_temps(|it| {
                        let v = it.eval_store(&d.init)?;
                        it.bind_tuple(&d.vars, v)
                    })?,
                    Some(ast::ForInit::Exprs(list)) => {
                        for e in list {
                            it.with_temps(|it| it.expr_stmt(e))?;
                        }
                    }
                    None => {}
                }
                loop {
                    if let Some(c) = cond {
                        if !it.cond(c)? {
                            break;
                        }
                    }
                    match it.sub_stmt(body) {
                        Err(Flow::Break) => break,
                        Err(Flow::Continue) | Ok(()) => {}
                        Err(e) => return Err(e),
                    }
                    for u in update {
                        it.with_temps(|it| it.expr_stmt(u))?;
                    }
                }
                Ok(())
            }),
            // M45: die Zerlegung steht nur über einer Kette und ist dort umgeschrieben (R-8.23)
            S::ForEachParts { .. } => unreachable!("for with a decomposition outside a chain"),
            S::ForEach { name, iter, body, borrow_mut, .. } => {
                self.push_scope();
                let r = self.for_each(name, iter, body, *borrow_mut);
                self.pop_scope(r)
            }
            S::Switch { subject, cases } => self.switch(subject, cases),
            S::Return { value, borrow_mut, .. } => {
                let v = match value {
                    // M40: return mut liefert den Ort eines kopierbaren Werts
                    // M53: nur wo das Ergebnis ref mut ist; sonst ist return mut eine gewöhnliche Rückgabe
                    Some(v) if *borrow_mut && !self.p.rt.value_returns.contains(&(self.file(), s.span)) => {
                        let from = self.begin_place(v);
                        let t = self.lent_ty(v, self.target_ty(v));
                        let x = self.place_value(v, &t)?;
                        let refs = self.take_refs(from);
                        self.check_refs(&refs, v)?;
                        self.untemp(&x);
                        x
                    }
                    Some(v) => {
                        let x = self.eval_store(v)?;
                        // ein zurückgegebener Wert ist kein temporärer Wert der Anweisung
                        self.untemp(&x);
                        x
                    }
                    None => Value::Void,
                };
                Err(Flow::Return(v))
            }
            S::Break => Err(Flow::Break),
            S::Continue => Err(Flow::Continue),
            S::Throw(e) => {
                let v = self.eval_store(e)?;
                self.untemp(&v);
                Err(Flow::Throw(v, self.trace()))
            }
            S::Try { body, catches, finally } => self.try_stmt(body, catches, finally.as_ref()),
        }
    }

    fn local_var(&mut self, d: &'static ast::LocalVarDecl) -> R<()> {
        let v = match &d.init {
            Some(init) => self.local_value(&d.name, init)?,
            None => Value::Uninit,
        };
        self.declare(&d.name.name, v);
        Ok(())
    }

    fn for_each(&mut self, name: &'static ast::Ident, iter: &'static ast::Expr, body: &'static ast::Stmt, mutable: bool) -> R<()> {
        let from = self.begin_refs(iter);
        let coll = self.eval(iter)?;
        let coll = self.temp(coll);
        let refs = self.take_refs(from);
        let roots = if self.may_hold(iter, true) { self.hold_scope(iter, true, mutable)? } else { Vec::new() };
        self.hold_refs_scope(refs, iter, mutable, roots)?;
        let lock_item = self.locks_item(iter, name, mutable);
        // Leiht die Variable das Objekt hinter dem Element vom Typ shared T, hat sie den Typ darunter,
        // auch wenn das Typargument von T selbst shared ist (wie `lent_ty`)
        let decl = self.decl_ty(name).map(|t| match &*self.runtime_ty(&t) {
            r if lock_item && is_shared_ty(r) => r.core().clone(),
            _ => t.clone(),
        });
        // Typ einer Schleifenvariable, die den Ort des Elements binden kann
        let place_ty = decl.clone().filter(|_| mutable);
        // M63: Typ der Schleifenvariable, wenn sie ein geteiltes Element als Wert bindet
        let item_ty = decl.filter(|t| !is_shared_ty(t) && !is_weak_ty(t));
        let number = self.loop_number(name, mutable);
        if let Value::Obj(o, _) = &coll {
            if let Some(d) = o.class {
                return self.for_iterable(d, coll.view(), name, body, (mutable, place_ty, item_ty), lock_item);
            }
        }
        // Zeichen eines Strings einmal zerlegen statt je Schritt zu suchen
        let chars: Vec<char> = match &coll {
            Value::Str(s) => s.chars().collect(),
            _ => Vec::new(),
        };
        let mut i = 0usize;
        loop {
            // Position des Elements im Vektor (für seinen Ort bei for (mut …))
            let pos = match &coll {
                Value::Slice(_, a, _) => a + i,
                _ => i,
            };
            let item = match &coll {
                Value::Obj(o, _) if o.class.is_none() => {
                    let s = o.slots.borrow();
                    if i >= s.len() {
                        break;
                    }
                    s[i].view()
                }
                Value::Slice(o, a, b) => {
                    if a + i >= *b {
                        break;
                    }
                    o.slots.borrow()[a + i].view()
                }
                Value::Str(_) => match chars.get(i) {
                    Some(c) => Value::Char(*c),
                    None => break,
                },
                _ => return Err(self.internal("for over this value")),
            };
            i += 1;
            // M40, M54: for (mut T x : mut c) mit kopierbarem Typ oder Tupel: x ist der Ort des
            // Elements. Jede Zuweisung wirkt dort (R-8.19), und return mut x liefert ihn (R-5.23)
            let item = match (coll.obj(), &place_ty) {
                (Some(o), Some(t)) => {
                    let s = Slot::Field(o.clone(), pos);
                    if self.binds_place(t, &s) { Value::Place(s) } else { item }
                }
                _ => item,
            };
            let r = self.with_scope(|it| {
                // M63: for (X x : v) über shared X: x leiht den Platz der Zelle wie ref X x = v[i]; die
                // Zelle ist dabei für den Durchlauf gesperrt wie ein shared-Objekt
                if lock_item {
                    it.lock_item(&item, name, mutable)?;
                }
                let item = match &item_ty {
                    Some(t) if item.cell().is_some() => it.open_place(item, t, mutable),
                    _ => it.as_number(item, number),
                };
                it.declare(&name.name, item);
                it.stmt(body)
            });
            match r {
                Err(Flow::Break) => break,
                Err(Flow::Continue) | Ok(()) => {}
                Err(e) => return Err(e),
            }
        }
        Ok(())
    }

    /// Zahltyp der Variable einer lesenden Schleife: Sie hält ihr Element in diesem Typ (R-4.6)
    fn loop_number(&self, name: &ast::Ident, mutable: bool) -> Option<P> {
        if mutable {
            return None;
        }
        self.decl_ty(name).as_ref().and_then(prim_of).filter(|p| ty::is_numeric(*p))
    }

    fn as_number(&self, v: Value, p: Option<P>) -> Value {
        match (p, prim_of_value(&v)) {
            (Some(p), Some(q)) if p != q && ty::is_numeric(q) => self.num_to(&v, p),
            _ => v,
        }
    }

    /// `for (K x : ks)` über `shared`-Elemente: `x` leiht das Objekt wie `ref K x = ks[i]` und sperrt
    /// es für den Durchlauf. Eine Variable `shared K x` ist selbst eine Wurzel und sperrt je Zugriff.
    fn locks_item(&self, iter: &ast::Expr, name: &ast::Ident, mutable: bool) -> bool {
        let Some(t) = self.expr_info(iter).ty().map(Ty::core) else { return false };
        match t {
            Ty::Vector(x) | Ty::Array(x, _) | Ty::Slice(x) if is_shared_ty(x) => {}
            Ty::Named(..) => {}
            _ => return false,
        }
        // In generischem Code steht der Typ-Parameter für sein Typargument
        let Some(decl) = self.p.rt.decls.get(&(self.file(), name.span)) else { return false };
        let r = self.runtime_ty(decl);
        if is_shared_ty(decl) || !is_shared_ty(&r) && self.p.uncopyable(&r) == 0 {
            return false;
        }
        !matches!(t, Ty::Named(..)) || self.p.iterated_by(t, mutable).is_some_and(|x| is_shared_ty(&x))
    }

    fn lock_item(&mut self, item: &Value, name: &ast::Ident, mutable: bool) -> R<()> {
        let Value::Obj(o, _) = item else { return Ok(()) };
        self.acquire(o, mutable).map_err(|f| Self::at_line(f, name.span.line))?;
        self.hold_block(o, mutable);
        Ok(())
    }

    /// R-13.10: `for (T x : c)` über eine Klasse mit `Iterable<T, C>`:
    /// `begin()`, solange nicht `done(c)`: `at(c)`, dann `next(c)`; `for (mut T x : mut c)`
    /// liest mit `atMut(c)` (`MutIterable`).
    fn for_iterable(&mut self, d: DefId, coll: Value, name: &'static ast::Ident, body: &'static ast::Stmt, (mutable, place_ty, item_ty): (bool, Option<Ty>, Option<Ty>), lock_item: bool) -> R<()> {
        let steps = match self.iter_methods.get(&(d, mutable)) {
            Some(s) => s.clone(),
            None => {
                let names = ["begin", "done", if mutable { "atMut" } else { "at" }, "next"];
                let found: Vec<MethodInfo> = names.iter().filter_map(|n| self.p.iter_method_of(d, n)).collect();
                if found.len() != names.len() {
                    return Err(self.internal("the class is not iterable"));
                }
                let s = Rc::new(found);
                self.iter_methods.insert((d, mutable), s.clone());
                s
            }
        };
        // Der Cursor gehört der Schleife (`C cur = k.begin()`): done, at und next leihen ihn,
        // next löst ihn ab, und am Ende wird er auf jedem Weg freigegeben.
        let mut c = self.call_method(&steps[0], Some(coll.clone()), &mut [])?;
        let r = self.iterable_steps(&coll, &mut c, [&steps[1], &steps[2], &steps[3]], name, body, (mutable, place_ty, item_ty, lock_item));
        let d = self.drop_value(c);
        self.after_drop(r, d)
    }

    fn iterable_steps(&mut self, coll: &Value, c: &mut Value, [done, at, next]: [&MethodInfo; 3], name: &'static ast::Ident, body: &'static ast::Stmt, (mutable, place_ty, item_ty, lock_item): (bool, Option<Ty>, Option<Ty>, bool)) -> R<()> {
        let number = self.loop_number(name, mutable);
        loop {
            if self.cursor_step(done, coll, c)?.as_bool() {
                return Ok(());
            }
            // M40: for (mut …) bindet den Ort aus atMut, sonst den Wert
            let item = self.cursor_step(at, coll, c)?;
            let item = match (item, &place_ty) {
                (Value::Place(s), Some(t)) if self.binds_place(t, &s) => Value::Place(s),
                (item, _) => self.as_number(unplace(item), number),
            };
            let r = self.with_scope(|it| {
                let locked = if lock_item { it.lock_item(&item, name, mutable) } else { Ok(()) };
                let item = match &item_ty {
                    Some(t) if item.cell().is_some() => it.open_place(item, t, mutable),
                    _ => item,
                };
                it.declare(&name.name, item);
                locked?;
                it.stmt(body)
            });
            match r {
                Err(Flow::Break) => return Ok(()),
                Err(Flow::Continue) | Ok(()) => {}
                Err(e) => return Err(e),
            }
            let n = self.cursor_step(next, coll, c)?;
            let old = std::mem::replace(c, n);
            self.drop_value(old)?;
        }
    }

    /// Ruft done, at oder next mit dem Cursor auf: geliehen, ein shared-Cursor als eigene Kopie (der
    /// Parameter gibt sie am Ende des Aufrufs frei; beginnt der Aufruf nicht, endet sie hier).
    fn cursor_step(&mut self, m: &MethodInfo, coll: &Value, c: &Value) -> R<Value> {
        let mut args = [match c {
            Value::Obj(_, Form::Shared) => self.own_copy(c.clone()),
            _ => c.view(),
        }];
        let r = self.call_method(m, Some(coll.clone()), &mut args);
        let d = self.drop_value(take_argument(&mut args[0]));
        self.after_drop(r, d)
    }

    fn bind_tuple(&mut self, vars: &'static [(ast::Type, ast::Ident)], v: Value) -> R<()> {
        let vs = match v {
            Value::Tuple(vs) => vs,
            // R-5.25: Zerlegen eines own-Objekts der Klasse C ohne Destruktor. F-14: Hält es ein
            // Objekt einer Unterklasse, laufen erst deren Destruktoren (C und die Basisklassen haben
            // keinen), dann werden die übrigen Felder rückwärts freigegeben; die Felder von C gehen
            // an die Variablen, außer nach einem Programmfehler: Dann enden auch sie hier.
            Value::Obj(o, Form::Own) if o.class.is_some() => {
                let n = vars.len();
                let lay = self.layout(o.class.unwrap());
                o.dying.set(true);
                let mut r = Ok(());
                for i in (0..lay.levels.len()).rev() {
                    let d = self.run_destructor(&o, lay.levels[i].0);
                    r = self.after_drop(r, d);
                }
                let mut vs: Vec<Value> = o.slots.borrow_mut().iter_mut().map(|x| std::mem::replace(x, Value::Moved)).collect();
                let rest = vs.split_off(n.min(vs.len()));
                let d = self.drop_values(rest.into_iter().rev());
                r = self.after_drop(r, d);
                o.alive.set(false);
                if r.is_err() {
                    let d = self.drop_values(vs.into_iter().rev());
                    return self.after_drop(r, d);
                }
                vs
            }
            _ => return Err(self.internal("tuple or own object expected")),
        };
        let mut vs = vs.into_iter();
        for (_, name) in vars {
            let Some(x) = vs.next() else { break };
            let x = match self.decl_ty(name) {
                Some(t) => self.convert(x, &t),
                None => Ok(x),
            };
            match x {
                Ok(x) => self.declare(&name.name, x),
                Err(e) => {
                    let d = self.drop_value(Value::Tuple(vs.collect()));
                    return self.after_drop(Err(e), d);
                }
            }
        }
        Ok(())
    }

    fn try_stmt(&mut self, body: &'static ast::Block, catches: &'static [ast::CatchClause], finally: Option<&'static ast::Block>) -> R<()> {
        let refs = self.path_refs.len();
        let mut r = self.block(body);
        // Vormerkungen des abgebrochenen Ausdrucks
        self.path_refs.truncate(refs);
        if let Err(Flow::Throw(ex, trace)) = r {
            let chosen = catches.iter().find(|c| {
                matches!((ex.obj(), self.decl_ty(&c.name)), (Some(o), Some(t)) if self.is_instance(o, &t))
            });
            r = match chosen {
                Some(c) => self.with_scope(|it| {
                    it.declare(&c.name.name, ex);
                    it.block(&c.body)
                }),
                None => Err(Flow::Throw(ex, trace)),
            };
        }
        if let Some(f) = finally {
            if self.aborting.get() {
                return r;
            }
            // R-16.6: In einem finally-Block liegt keine Abbruchstelle
            self.shield.set(self.shield.get() + 1);
            let end = self.block(f);
            self.shield.set(self.shield.get() - 1);
            match end {
                Ok(()) => {}
                Err(Flow::Throw(ex, trace)) => {
                    return match r {
                        // R-9.14: Verlässt beim Aufräumen nach einem Programmfehler eine Exception
                        // finally, endet das Programm sofort.
                        Err(Flow::Fatal(mut a)) => {
                            let (msg, d) = self.describe_status(&ex);
                            if d.is_err() {
                                return self.after_drop(Err(Flow::Fatal(a)), d);
                            }
                            let name = ex.obj().and_then(|o| o.class).map(|d| self.p.defs[d].name.clone()).unwrap_or_default();
                            a.msg = format!("{}; during cleanup also {name}: {msg}", a.msg);
                            self.aborting.set(true);
                            Err(Flow::Fatal(a))
                        }
                        // R-9.10: Eine neue Exception ersetzt die laufende; diese kommt in
                        // suppressed der neuen.
                        Err(Flow::Throw(old, _)) => {
                            self.suppress(&ex, old)?;
                            Err(Flow::Throw(ex, trace))
                        }
                        // R-9.11: Der Wert eines return kommt nicht mehr an
                        Err(Flow::Return(v)) => {
                            let d = self.drop_value(v);
                            self.after_drop(Err(Flow::Throw(ex, trace)), d)
                        }
                        _ => Err(Flow::Throw(ex, trace)),
                    };
                }
                // ein Programmfehler: Er ersetzt die laufende Exception
                Err(e2) => return self.after_drop(r, Err(e2)),
            }
        }
        r
    }

    /// R-9.10: `old` in das Feld `suppressed` der Exception `ex`
    fn suppress(&mut self, ex: &Value, old: Value) -> R<()> {
        if let Some(o) = ex.obj() {
            if let Some(d) = o.class {
                let idx = self.layout(d).index.get("suppressed").copied();
                if let Some(i) = idx {
                    let v = o.slots.borrow().get(i).and_then(|v| v.obj().cloned());
                    if let Some(vec) = v {
                        vec.slots.borrow_mut().push(old);
                        return Ok(());
                    }
                }
            }
        }
        self.drop_value(old)
    }

    fn switch(&mut self, subject: &'static ast::Expr, cases: &'static [ast::CaseClause]) -> R<()> {
        // F-24 (R-8.24): Ein Zweig, der einen Borrow bindet, leiht den Gegenstand; was der Pfad über
        // shared-Verweise erreicht, wird dafür vorgemerkt
        let binds_any = cases.iter().any(|c| c.patterns.iter().any(|p| matches!(p, ast::Pattern::Name { bindings: Some(b), .. } if !b.is_empty())));
        let from = binds_any.then(|| self.begin_refs(subject));
        let v = self.eval(subject)?;
        let refs = match from {
            Some(from) => self.take_refs(from),
            None => Vec::new(),
        };
        // M63: Ein geteiltes Enum wird im Platz seiner Zelle gelesen
        let v = self.temp(v).opened();
        let mut chosen: Option<(&'static ast::CaseClause, Vec<(String, Value)>)> = None;
        'outer: for c in cases {
            for pat in &c.patterns {
                if let Some(binds) = self.matches(pat, &v)? {
                    chosen = Some((c, binds));
                    break 'outer;
                }
            }
        }
        // Eine Bindung auf einen Grundwert ist eine Kopie; jede andere ist ein Borrow auf die Daten
        let lends = match (&chosen, &v) {
            (Some((_, binds)), Value::Enum(d, idx, _)) if !binds.is_empty() => self.p.defs[*d].variants.get(*idx).is_some_and(|x| x.fields.iter().take(binds.len()).any(|f| !matches!(f.ty.unformed(), Ty::Prim(_)))),
            _ => false,
        };
        if chosen.is_none() {
            chosen = cases.iter().find(|c| c.is_default).map(|c| (c, Vec::new()));
        }
        let Some((c, binds)) = chosen else { return Ok(()) };
        let r = self.with_scope(|it| {
            let locked = if lends { it.lock_subject(subject, refs) } else { Ok(()) };
            for (n, b) in binds {
                it.declare(&n, b);
            }
            locked?;
            for s in &c.body {
                it.stmt(s)?;
            }
            Ok(())
        });
        match r {
            Err(Flow::Break) => Ok(()),
            other => other,
        }
    }

    /// Sperren eines Zweigs, der einen Borrow auf den Gegenstand bindet: wie `ref x = gegenstand`
    /// (R-5.17) sind die Wurzel und die Objekte `refs` auf dem Pfad bis zum Ende des Zweigs lesend
    /// gesperrt.
    fn lock_subject(&mut self, subject: &'static ast::Expr, refs: Vec<ORef>) -> R<()> {
        let mut target = subject;
        while let E::Paren(x) | E::As { expr: x, .. } = &target.kind {
            target = x;
        }
        let roots = match borrow_base(target) {
            Some(base) => self.lock_scope(base, false)?.into_iter().collect(),
            None => Vec::new(),
        };
        if refs.is_empty() { Ok(()) } else { self.hold_refs_scope(refs, subject, false, roots) }
    }

    fn matches(&mut self, pat: &'static ast::Pattern, v: &Value) -> R<Option<Vec<(String, Value)>>> {
        match pat {
            ast::Pattern::Literal { id, .. } => {
                let equal = match FileLiterals::get(&self.w.st().literals, (self.file(), *id)) {
                    PreparedLiteral::PatternInt(n) => v.as_i128() == Some(*n),
                    PreparedLiteral::Value(value) => {
                        let value = value.clone();
                        self.equal(v, &value)?
                    }
                };
                Ok(equal.then(Vec::new))
            }
            ast::Pattern::Name { name, bindings } => {
                let n = match name {
                    ast::PatternName::Simple(id) => &id.name,
                    ast::PatternName::Static(sr) => &sr.member.name,
                };
                match v {
                    Value::Enum(d, idx, data) => {
                        if self.p.defs[*d].variants.get(*idx).is_some_and(|x| &x.name == n) {
                            // Ein kopierbarer Wert ist eine eigene Kopie; der Zweig darf die Bindung
                            // neu belegen, ohne den Enum-Wert zu ändern (R-8.24)
                            let binds = bindings.as_ref().map(|bs| bs.iter().zip(data).map(|(b, x)| (b.name.clone(), self.own_copy(x.view()))).collect()).unwrap_or_default();
                            Ok(Some(binds))
                        } else {
                            Ok(None)
                        }
                    }
                    _ => {
                        // Marke, die eine Konstante nennt (R-8.24): Vergleich mit deren Literal
                        let span = match name {
                            ast::PatternName::Simple(id) => id.span,
                            ast::PatternName::Static(sr) => sr.span,
                        };
                        let Some((neg, lit)) = self.p.rt.case_consts.get(&(self.file(), span)) else { return Ok(None) };
                        let equal = match literals::pattern(lit, *neg) {
                            PreparedLiteral::PatternInt(n) => v.as_i128() == Some(n),
                            PreparedLiteral::Value(value) => self.equal(v, &value)?,
                        };
                        Ok(equal.then(Vec::new))
                    }
                }
            }
        }
    }

    fn expr_stmt(&mut self, es: &'static ast::ExprStmt) -> R<()> {
        match es {
            ast::ExprStmt::Assign { target, op, value } => self.assign(target, *op, value),
            ast::ExprStmt::Expr(e) | ast::ExprStmt::Void(e) => {
                let v = self.eval(e)?;
                self.drop_value(v)
            }
        }
    }

    // ------------------------------------------------------------ Orte

    // R-8.4: Erst rechnen, dann den Ort bestimmen. `prepare` wertet von links nach rechts aus, was in
    // einem Pfad gerechnet wird: einen Anfang, der ein Aufruf, eine Auswahl oder ein Literal ist, jeden
    // Index und jede Grenze. Bei einer Zuweisung folgt der Wert. Danach bestimmt `placed` den Ort mit
    // diesen Werten, einmal.

    /// Wird in `e` etwas gerechnet, was vor dem Bestimmen des Orts laufen muss? Nicht, wenn der Ort
    /// gerade bestimmt wird.
    #[inline]
    fn computes(&mut self, e: &'static ast::Expr) -> bool {
        self.asked(Ask::Steps, e) && !self.kept.as_ref().is_some_and(|k| k.depth == self.frames.len())
    }

    /// Wertet aus, was im Pfad `e` gerechnet wird, danach `rest` (den Index, die Grenzen oder den Wert
    /// dahinter). Beginnt der Pfad an einem Ergebnis `ref T` oder an einer Auswahl, steht dieser Anfang
    /// schon fest und bleibt bis dahin lesend gesperrt; alles andere ist frei.
    fn steps<T>(&mut self, e: &'static ast::Expr, rest: impl FnOnce(&mut Self, &KeptValues) -> R<T>) -> R<(T, KeptValues)> {
        let (mut vals, mut held) = (KeptValues::new(), Held::new());
        let r = self.prepare(e, &mut vals, &mut held).and_then(|_| rest(self, &vals));
        Self::release_all(&held);
        Ok((r?, vals))
    }

    /// `false`: Ein Wert vor `?.` ist `null`; der Rest der Kette läuft nicht, auch kein Index und keine
    /// Grenze darin (R-6.16).
    fn prepare(&mut self, e: &'static ast::Expr, vals: &mut KeptValues, held: &mut Held) -> R<bool> {
        match &e.kind {
            E::Member { object, safe: true, cont: false, .. } => self.fix_operand(object, vals, held),
            E::Paren(x) | E::As { expr: x, .. } | E::Member { object: x, .. } => self.prepare(x, vals, held),
            E::Index { object, index, .. } => {
                if self.expr_info(object).ty().is_some_and(|t| prim_of(t).is_some()) {
                    // Ein string ist ein Wert: Er wird vor dem Index gelesen und bleibt der alte
                    let v = self.eval(object)?;
                    let present = !v.is_null();
                    vals.push((self.key(object), v));
                    if !present {
                        return Ok(false);
                    }
                } else if !self.prepare(object, vals, held)? {
                    return Ok(false);
                }
                self.prepare_value(index, vals)?;
                Ok(true)
            }
            E::Slice { object, from, to, .. } => {
                if !self.prepare(object, vals, held)? {
                    return Ok(false);
                }
                for x in [from, to].into_iter().flatten() {
                    self.prepare_value(x, vals)?;
                }
                Ok(true)
            }
            E::Name(_) | E::This | E::Base | E::Static(_) => Ok(true),
            _ => {
                let lent = matches!(e.kind, E::Conditional { .. } | E::Coalesce { .. }) || self.borrowed_from(e).is_some();
                let lent = lent && self.has_hold(e);
                let from = if lent { self.begin_refs(e) } else { 0 };
                let v = match &e.kind {
                    // M40: Ein Ergebnis ref mut T kann selbst das Ziel sein und bleibt ein Ort
                    E::Call { callee, args, .. } => self.call(e, callee, args)?,
                    _ => self.eval(e)?,
                };
                let v = self.temp(v);
                if !self.path_refs.is_empty() {
                    self.note_value(e, &v);
                }
                let present = !v.is_null();
                vals.push((self.key(e), v));
                if lent {
                    self.hold_path(e, from, held)?;
                }
                Ok(present)
            }
        }
    }

    /// Wertet den Wert `x` vor `?.` aus, wenn dahinter ein Index oder eine Grenze gerechnet wird. Er steht
    /// damit fest und bleibt lesend gesperrt wie der Anfang eines Pfads, der ein Ergebnis `ref T` ist
    /// (R-8.4). `false`: Er ist `null`.
    fn fix_operand(&mut self, x: &'static ast::Expr, vals: &mut KeptValues, held: &mut Held) -> R<bool> {
        let lent = self.has_hold(x);
        let from = if lent { self.begin_refs(x) } else { 0 };
        let v = self.eval(x)?;
        let v = self.temp(v);
        let present = !v.is_null();
        vals.push((self.key(x), v));
        if lent {
            self.hold_path(x, from, held)?;
        }
        Ok(present)
    }

    /// Ein Index oder eine Grenze
    fn prepare_value(&mut self, x: &'static ast::Expr, vals: &mut KeptValues) -> R<()> {
        if !matches!(x.kind, E::Literal(_)) {
            let v = self.eval(x)?;
            vals.push((self.key(x), v));
        }
        Ok(())
    }

    /// Bestimmt mit den Werten aus `prepare` den Ort eines Pfads.
    fn placed<T>(&mut self, vals: KeptValues, f: impl FnOnce(&mut Self) -> R<T>) -> R<T> {
        let outer = self.kept.replace(Kept { depth: self.frames.len(), vals });
        let r = f(self);
        self.kept = outer;
        r
    }

    fn kept_value(&self, e: &ast::Expr) -> Option<Value> {
        let k = self.kept.as_ref().filter(|k| k.depth == self.frames.len())?;
        let key = self.key(e);
        k.vals.iter().find(|(x, _)| *x == key).map(|(_, v)| v.clone())
    }

    fn slot(&mut self, e: &'static ast::Expr) -> R<Slot> {
        if self.computes(e) {
            let ((), vals) = self.steps(e, |_, _| Ok(()))?;
            return self.placed(vals, |it| it.slot(e));
        }
        match &e.kind {
            E::Paren(x) => self.slot(x),
            E::Name(n) => {
                if let Some(c) = self.lookup(&n.name) {
                    let s = Slot::Cell(c);
                    return Ok(s.inner_place().unwrap_or(s));
                }
                let this = self.frames.last().and_then(|f| f.this.clone());
                let Some(o) = this.as_ref().and_then(Value::obj).cloned() else { return Err(self.internal(format!("{} is unknown", n.name))) };
                self.field_slot(self.key(e), o, &n.name)
            }
            E::Member { object, name, .. } => {
                // M54 (R-4.49): ein Element eines Tupels ist ein Ort im Tupel
                if let Some(i) = name.name.strip_prefix('$').and_then(|x| x.parse::<usize>().ok()) {
                    if matches!(self.expr_info(object).ty().map(Ty::core), Some(Ty::Tuple(_))) {
                        // M63: Ein geteiltes Tupel als Ergebnis (h.get().1 = 9, (b ? t : u).1 = 9) ist
                        // ein Wert wie jeder Empfänger: einmal ausgewertet (R-8.4), sein Objekt für
                        // die Sperre vermerkt, am Leben bis zum Ende der Anweisung
                        let mut base = object;
                        while let E::Paren(x) = &base.kind {
                            base = x;
                        }
                        // Vor einem kopierbaren Tupel ändert shared nichts (R-4.52): m.at(k).1 = 9 mit
                        // V = shared (i64, i64) schreibt wie ohne shared in den Ort, den at liefert
                        if matches!(base.kind, E::Call { .. } | E::Conditional { .. } | E::Coalesce { .. } | E::As { .. })
                            && self.expr_info(object).ty().is_some_and(|t| is_shared_ty(t) && self.p.cell_kind(&self.runtime_ty(t)) > 0)
                        {
                            let v = self.eval(object)?;
                            let v = self.temp(v);
                            return Ok(match v.cell() {
                                Some(o) => Slot::Elem(Box::new(Slot::Field(o.clone(), 0)), i),
                                None => Slot::Elem(Box::new(Slot::Cell(Rc::new(RefCell::new(v)))), i),
                            });
                        }
                        let inner = self.slot(object)?;
                        // M63: Steht am inneren Ort ein geteiltes Tupel, liegt das Element im Platz
                        // seiner Zelle: Alle Halter sehen die Änderung.
                        let mut cell = None;
                        inner.visit(&mut |v| cell = v.cell().cloned());
                        let Some(o) = cell else { return Ok(Slot::Elem(Box::new(inner), i)) };
                        // Ergebnis eines Aufrufs (h.get().1 = 9): Der gezählte Verweis steht in
                        // einer Zelle nur für diesen Ort und lebt bis zum Ende der Anweisung
                        if let Slot::Cell(c) = &inner {
                            if Rc::strong_count(c) == 1 {
                                let v = c.replace(Value::Moved);
                                self.temp(v);
                            }
                        }
                        // Ist der geteilte Wert Träger auf einem Pfad (h.q.1, v[0].1), kam er nicht
                        // durch eval: Hier steht sein Objekt für die Prüfung der Sperre (V-1, V-2)
                        if !self.path_refs.is_empty() {
                            self.note_value(object, &Value::Obj(o.clone(), Form::Borrow));
                        }
                        return Ok(Slot::Elem(Box::new(Slot::Field(o, 0)), i));
                    }
                }
                let ov = self.eval(object)?;
                let ov = self.temp(ov);
                let Some(o) = ov.obj().cloned() else { return Err(self.internal(format!("no object for .{}", name.name))) };
                self.field_slot(self.key(e), o, &name.name)
            }
            E::Index { object, index, .. } => {
                let (ov, i) = self.indexed(object, index)?;
                match ov {
                    Value::Obj(o, _) => {
                        let len = o.slots.borrow().len();
                        if i < 0 || i as usize >= len {
                            return Err(self.fatal("IndexError", format!("Index {i} is outside 0..{len}")));
                        }
                        Ok(Slot::Field(o, i as usize))
                    }
                    Value::Slice(o, a, b) => {
                        if i < 0 || a + i as usize >= b {
                            return Err(self.fatal("IndexError", format!("Index {i} is outside 0..{}", b - a)));
                        }
                        Ok(Slot::Field(o, a + i as usize))
                    }
                    _ => Err(self.internal("index on this value")),
                }
            }
            // M40: Ergebnis ref mut T eines Grundtyps; ohne Ort eine Kopie in einer eigenen Zelle
            E::Call { callee, args, .. } => {
                let v = match self.kept_value(e) {
                    Some(v) => v,
                    None => self.call(e, callee, args)?,
                };
                match v {
                    Value::Place(p) => Ok(p),
                    v => Ok(Slot::Cell(Rc::new(RefCell::new(v)))),
                }
            }
            _ => Err(self.internal("no assignment target")),
        }
    }

    /// Ort eines Ziels (Zuweisung, ++, --, replace, take) oder eines mut-Arguments mit Grundtyp
    /// (R-8.19); V-1: Das Objekt, in dem er liegt, ist frei. Eine Variable liegt in keinem Objekt, auch
    /// wenn sie auf ein geteiltes verweist.
    fn target_slot(&mut self, e: &'static ast::Expr) -> R<Slot> {
        let mut x = e;
        while let E::Paren(y) = &x.kind {
            x = y;
        }
        if matches!(x.kind, E::Name(_)) {
            return self.slot(x);
        }
        let from = self.begin_place(e);
        if self.computes(e) {
            let ((), vals) = self.steps(e, |_, _| Ok(()))?;
            return self.placed(vals, |it| it.free_slot(e, from));
        }
        self.free_slot(e, from)
    }

    /// `target_slot`, wenn die Verweise auf dem Pfad ab `from` schon vorgemerkt sind (`begin_place`):
    /// Welche Seite einer Auswahl am Anfang gilt, steht fest, wenn er läuft, und nicht erst hier.
    fn free_slot(&mut self, e: &'static ast::Expr, from: usize) -> R<Slot> {
        self.check_place(e, true)?;
        let s = self.slot(e)?;
        if self.path_refs.len() > from {
            let refs = self.take_refs(from);
            self.check_refs(&refs, e)?;
        }
        Ok(s)
    }

    /// Wert und Index von `object[index]`; was im Pfad gerechnet wird, ist gelaufen oder ändert nichts
    #[inline]
    fn indexed(&mut self, object: &'static ast::Expr, index: &'static ast::Expr) -> R<(Value, i128)> {
        let v = self.eval(object)?;
        let v = self.temp(v);
        let i = self.eval(index)?;
        Ok((v, i.as_i128().unwrap_or(-1)))
    }

    /// Zieltyp eines Ausdrucks (Parameter, Ergebnis), sonst sein eigener
    fn target_ty(&self, e: &ast::Expr) -> &'static Ty {
        let info = self.expr_info(e);
        info.store().or(info.ty()).unwrap_or(&Ty::Error)
    }

    /// Typ, mit dem ein veränderbarer Borrow vom Typ `t` den Wert von `e` leiht: An einem Ausdruck vom
    /// Typ `shared T` leiht `mut T` das Objekt hinter dem Verweis (R-5.7), auch wenn das Typargument
    /// von `T` selbst `shared` ist. Darüber entscheiden die Typen im Quelltext.
    fn lent_ty<'t>(&self, e: &ast::Expr, t: &'t Ty) -> std::borrow::Cow<'t, Ty> {
        if t.mentions_param() && !is_shared_ty(t) && self.expr_info(e).ty().is_some_and(is_shared_ty) {
            let r = self.runtime_ty(t);
            if is_shared_ty(&r) {
                return std::borrow::Cow::Owned(r.core().clone());
            }
        }
        std::borrow::Cow::Borrowed(t)
    }

    /// Lässt sich über einen veränderbaren Borrow vom Typ `t` der Wert ersetzen (R-8.19)? Dann hat er
    /// einen kopierbaren Typ (R-5.26).
    fn replaceable(&self, t: &Ty) -> bool {
        self.p.uncopyable(&self.runtime_ty(t)) == 0
    }

    /// Kann ein veränderbarer Borrow vom Typ `t` ein Ort sein? So bei einem kopierbaren Typ, bei einem
    /// Tupel und bei einem Typ-Parameter, dessen Typargument hier nicht bekannt ist.
    fn may_bind_place(&self, t: &Ty) -> bool {
        let t = self.runtime_ty(t);
        self.p.uncopyable(&t) < 2 || matches!(&*t, Ty::Tuple(_)) || matches!(&*t, Ty::Nullable(x) if matches!(**x, Ty::Tuple(_)))
    }

    /// Bindet ein veränderbarer Borrow vom Typ `t` den Platz `s` (sonst das Objekt darin)?
    fn binds_place(&self, t: &Ty, s: &Slot) -> bool {
        let t = self.runtime_ty(t);
        if is_shared_ty(&t) || is_weak_ty(&t) {
            return true;
        }
        let (mut cell, mut place) = (false, false);
        s.visit(&mut |v| (cell, place) = (v.cell().is_some(), placeable(v)));
        // M63: Den Wert in einer Zelle öffnet der Aufrufer (`open_place`)
        !cell && self.may_bind_place(&t) && (place || self.p.uncopyable(&t) == 0)
    }

    /// M40: Veränderbarer Borrow vom Typ `t` auf `e` (ref mut, return mut und mut-Argumente): der Ort,
    /// wo man den Wert ersetzt (R-8.19) oder in ein Tupel schreibt (R-4.49), sonst eine Sicht.
    fn place_value(&mut self, e: &'static ast::Expr, t: &Ty) -> R<Value> {
        let v = match &e.kind {
            E::Paren(x) => return self.place_value(x, t),
            E::Call { callee, args, .. } => self.call(e, callee, args)?,
            E::Name(_) | E::Member { safe: false, .. } | E::Index { .. } => Value::Place(self.slot(e)?),
            _ => return self.eval(e),
        };
        let v = match v {
            Value::Place(s) if !self.binds_place(t, &s) => s.read(Value::view),
            v => v,
        };
        if !self.path_refs.is_empty() {
            self.note_value(e, &v);
        }
        Ok(v)
    }

    fn field_index(&mut self, site: Key, class: DefId, name: &str) -> Option<usize> {
        let (file, id) = site;
        let id = id as usize;
        let cached = self.fields_by_site[file].get(id).copied().flatten();
        if let Some(field) = cached {
            if field.class == class {
                return field.index;
            }
        }
        self.resolve_field_index(site, class, name, cached.is_some())
    }

    #[cold]
    fn resolve_field_index(&mut self, site: Key, class: DefId, name: &str, other_class: bool) -> Option<usize> {
        if other_class {
            if let Some(index) = self.other_field_indices.get(&(site, class)) {
                return *index;
            }
        }
        let index = self.layout(class).index.get(name).copied();
        if other_class {
            self.other_field_indices.insert((site, class), index);
        } else {
            let (file, id) = site;
            let id = id as usize;
            let fields = &mut self.fields_by_site[file];
            if id >= fields.len() {
                fields.resize(id + 1, None);
            }
            fields[id] = Some(CachedField { class, index });
        }
        index
    }

    fn field_slot(&mut self, site: Key, o: ORef, name: &str) -> R<Slot> {
        let Some(d) = o.class else { return Err(self.internal("field of a vector")) };
        // M49: $i (Umschreibung, Entry) ist das i-te Feld
        if let Some(i) = name.strip_prefix('$').and_then(|x| x.parse::<usize>().ok()) {
            if i < o.slots.borrow().len() {
                return Ok(Slot::Field(o, i));
            }
        }
        match self.field_index(site, d, name) {
            Some(i) => Ok(Slot::Field(o, i)),
            None => Err(self.internal(format!("missing field {name}"))),
        }
    }

    fn set(&self, s: &Slot, v: Value) -> Value {
        // M40: eine Variable, die einen Ort hält, schreibt durch ihn hindurch
        if let Some(p) = s.inner_place() {
            return self.set(&p, v);
        }
        match s {
            Slot::Cell(c) => c.replace(v),
            Slot::Field(o, i) => std::mem::replace(&mut o.slots.borrow_mut()[*i], v),
            Slot::Elem(..) => {
                let mut v = Some(v);
                let mut old = Value::Void;
                s.visit_mut(&mut |x| old = std::mem::replace(x, v.take().unwrap_or(Value::Void)));
                old
            }
        }
    }

    fn assign(&mut self, target: &'static ast::Expr, op: ast::AssignOp, value: &'static ast::Expr) -> R<()> {
        if let E::Tuple(items) = &target.kind {
            let v = self.eval_store(value)?;
            return self.assign_parts(items, v);
        }
        let old = if op == ast::AssignOp::Assign {
            self.replace(target, value)?
        } else {
            // R-8.20: Das Ziel wird gelesen, dann läuft der Wert, und das Ergebnis geht an den Ort, den
            // das Ziel danach bezeichnet
            let tt = self.expr_info(target).ty();
            self.store(target, value, |it, vals| {
                let cur = it.placed(vals.clone(), |it| it.eval(target))?;
                let rhs = it.eval(value)?;
                it.compound(op, &cur, &rhs, tt)
            })?
        };
        self.drop_value(old)
    }

    /// `(a, b) = wert;`: erst der Wert, dann die Ziele von links nach rechts (R-8.4). Scheitert
    /// eines, enden die Teile, die noch keines haben, mit der Anweisung (R-9.11).
    fn assign_parts(&mut self, items: &'static [ast::Expr], v: Value) -> R<()> {
        let mut targets = Vec::new();
        let mut vs = Vec::new();
        self.tuple_parts(items, v, &mut targets, &mut vs)?;
        let mut waiting = Waiting::new();
        for (i, x) in vs.iter().enumerate() {
            self.wait(i, x, &mut waiting);
        }
        for (i, t) in targets.into_iter().enumerate() {
            if let Err(e) = self.assign_part(t, &mut vs[i]) {
                self.take_back(&waiting, &mut vs);
                return Err(e);
            }
        }
        Ok(())
    }

    /// Die Ziele eines Tupelziels und ihre Teile von `v` von links nach rechts, auch die eines
    /// geschachtelten (R-8.4, R-8.19)
    fn tuple_parts(&self, items: &'static [ast::Expr], v: Value, targets: &mut Vec<&'static ast::Expr>, parts: &mut Vec<Value>) -> R<()> {
        let Value::Tuple(vs) = v else { return Err(self.internal("tuple expected")) };
        for (t, x) in items.iter().zip(vs) {
            if let E::Tuple(inner) = &t.kind {
                self.tuple_parts(inner, x, targets, parts)?;
            } else {
                targets.push(t);
                parts.push(x);
            }
        }
        Ok(())
    }

    fn assign_part(&mut self, target: &'static ast::Expr, part: &mut Value) -> R<()> {
        let s = self.target_slot(target)?;
        let x = take_argument(part);
        let x = match self.expr_info(target).ty() {
            Some(t) => self.convert(x, t)?,
            None => x,
        };
        let old = self.set(&s, x);
        self.drop_value(old)
    }

    /// `ziel = wert;` und `replace(mut ziel, wert)`: setzt den Wert ein und liefert den bisherigen.
    fn replace(&mut self, target: &'static ast::Expr, value: &'static ast::Expr) -> R<Value> {
        let tt = self.expr_info(target).ty();
        self.store(target, value, |it, _| {
            let v = it.eval_store(value)?;
            match tt {
                Some(t) => it.convert(v, t),
                None => Ok(v),
            }
        })
    }

    /// Ersetzt den Wert eines Ziels durch das, was `new` aus `value` macht, und liefert den
    /// bisherigen (R-8.4): erst, was im Ziel gerechnet wird, dann der Wert, dann der Ort.
    fn store(&mut self, target: &'static ast::Expr, value: &'static ast::Expr, new: impl FnOnce(&mut Self, &KeptValues) -> R<Value>) -> R<Value> {
        let from = self.begin_place(target);
        if self.is_plain_path(target) && !self.asked(Ask::Changes, value) {
            // Es gibt nichts zu merken: Der Wert ändert keinen Index und keinen Anfang
            let v = new(self, &KeptValues::new())?;
            return self.put(target, from, v);
        }
        let (v, vals) = self.steps(target, new)?;
        self.placed(vals, |it| it.put(target, from, v))
    }

    /// Beginnt der Pfad `e` an einer Variable, einem Feld oder `this`, und wird in ihm nichts gerechnet?
    fn is_plain_path(&mut self, e: &'static ast::Expr) -> bool {
        let mut root = e;
        while let E::Paren(x) | E::As { expr: x, .. } | E::Member { object: x, .. } | E::Index { object: x, .. } = &root.kind {
            root = x;
        }
        matches!(root.kind, E::Name(_) | E::This | E::Base | E::Static(_)) && !self.asked(Ask::Steps, e)
    }

    /// Setzt `v` an den Ort des Ziels (`free_slot`) und liefert den bisherigen Wert. Gibt es den Ort
    /// nicht oder ist sein Objekt gesperrt, hat `v` kein Ziel und endet hier.
    fn put(&mut self, target: &'static ast::Expr, from: usize, v: Value) -> R<Value> {
        let mut x = target;
        while let E::Paren(y) = &x.kind {
            x = y;
        }
        let s = if matches!(x.kind, E::Name(_)) { self.slot(x) } else { self.free_slot(target, from) };
        match s {
            Ok(s) => Ok(self.set(&s, v)),
            Err(f) => {
                let d = self.drop_value(v);
                self.after_drop(Err(f), d)
            }
        }
    }

    /// Ergebnis einer Verbundzuweisung, exakt im Zieltyp (R-8.20).
    fn compound(&mut self, op: ast::AssignOp, cur: &Value, rhs: &Value, tt: Option<&Ty>) -> R<Value> {
        let bop = match op {
            ast::AssignOp::Add => B::Add,
            ast::AssignOp::Sub => B::Sub,
            ast::AssignOp::Mul => B::Mul,
            ast::AssignOp::Div => B::Div,
            _ => B::Rem,
        };
        let res = self.arith(bop, cur, rhs)?;
        match tt {
            Some(t) => self.convert_exact(res, t),
            None => Ok(res),
        }
    }

    // ------------------------------------------------------------ Werte

    /// Besitzt der Wert etwas, das freigegeben werden muss? Einem Funktionswert sieht man nicht an,
    /// ob er eine Sicht ist: Hat ihn noch jemand, gehört er dem.
    fn owning(v: &Value) -> bool {
        match v {
            Value::Obj(_, Form::Own | Form::Shared) => true,
            Value::Tuple(vs) | Value::Enum(_, _, vs) => vs.iter().any(Self::owning),
            Value::Func(c) => c.own && Rc::strong_count(c) == 1,
            _ => false,
        }
    }

    /// Ein besitzter temporärer Wert, der nur geliehen gebraucht wird: am Ende der
    /// Anweisung freigeben, bis dahin eine Sicht liefern.
    fn temp(&mut self, v: Value) -> Value {
        if Self::owning(&v) {
            let view = v.view();
            if let Some(t) = self.temps.last_mut() {
                t.push(v);
            }
            view
        } else {
            v
        }
    }

    /// Ein Wert, der doch weitergegeben wird, ist kein temporärer Wert.
    fn untemp(&mut self, _v: &Value) {}

    /// R-9.11: Der fertige Wert `v` an der Stelle `i` wartet auf seine Übergabe, während noch etwas
    /// anderes ausgewertet wird. Gehört er dem Programm schon, bekommt er einen Platz unter den
    /// Zwischenwerten der Anweisung.
    fn wait(&mut self, i: usize, v: &Value, waiting: &mut Waiting) {
        if Self::owning(v) {
            if let Some(t) = self.temps.last_mut() {
                waiting.push((i, t.len()));
                t.push(Value::Void);
            }
        }
    }

    /// Zur Übergabe kam es nicht: Was in `vals` noch steht, kommt an seinen Platz, und die Anweisung
    /// gibt es mit ihren Zwischenwerten frei, den zuletzt entstandenen Wert zuerst.
    fn take_back(&mut self, waiting: &Waiting, vals: &mut [Value]) {
        for (i, place) in waiting {
            if let Some(t) = self.temps.last_mut().and_then(|t| t.get_mut(*place)) {
                *t = take_argument(&mut vals[*i]);
            }
        }
    }

    /// Die `n` Teile eines Literals: Scheitert einer, werden die fertigen freigegeben (`wait`).
    fn parts(&mut self, n: usize, part: impl Fn(&mut Self, usize) -> R<Value>) -> R<Vec<Value>> {
        let mut vs = Vec::with_capacity(n);
        let mut waiting = Waiting::new();
        for i in 0..n {
            match part(self, i) {
                Ok(v) => {
                    if i + 1 < n {
                        self.wait(i, &v, &mut waiting);
                    }
                    vs.push(v);
                }
                Err(e) => {
                    self.take_back(&waiting, &mut vs);
                    return Err(e);
                }
            }
        }
        Ok(vs)
    }

    fn new_vec(&mut self, elems: Vec<Value>) -> ORef {
        let o = Rc::new(Obj { class: None, slots: RefCell::new(elems), rc: Cell::new(0), alive: Cell::new(true), dying: Cell::new(false), lock: Cell::new(0), targs: RefCell::new(Vec::new()), index: Default::default(), cell: false });
        self.register(&o);
        o
    }

    /// M63: Zelle für einen geteilten Wert (Tupel, Funktionswert, Enum mit Daten): ein gezähltes
    /// Objekt mit einem Platz, der den eigenen Wert hält; der erste Halter ist das Ergebnis.
    fn new_cell(&mut self, content: Value) -> Value {
        let o = Rc::new(Obj { class: None, slots: RefCell::new(vec![content]), rc: Cell::new(1), alive: Cell::new(true), dying: Cell::new(false), lock: Cell::new(0), targs: RefCell::new(Vec::new()), index: Default::default(), cell: true });
        self.register(&o);
        Value::Obj(o, Form::Shared)
    }

    /// M63: der Typ mit den Typargumenten des laufenden Rahmens (R-7.26: zur Laufzeit erhalten)
    fn runtime_ty<'t>(&self, t: &'t Ty) -> std::borrow::Cow<'t, Ty> {
        if !t.mentions_param() {
            return std::borrow::Cow::Borrowed(t);
        }
        let map = self.tmap();
        if map.is_empty() {
            return std::borrow::Cow::Borrowed(t);
        }
        std::borrow::Cow::Owned(t.subst(&map))
    }

    /// M63: Umwandlung own → shared für ein Tupel, einen Funktionswert oder einen Enum-Wert, nach
    /// dem Zieltyp `t`: Der Wert kommt in eine Zelle, wenn er sonst verschoben würde; vor einem
    /// kopierbaren Typ ändert shared nichts (F-22). Dem Wert sieht man es nicht an: `(null, 2)`
    /// braucht als `(Box?, i64)` eine Zelle und als `(i64?, i64)` keine.
    fn share_value(&mut self, v: Value, t: &Ty) -> R<Value> {
        let kind = self.p.cell_kind(&self.runtime_ty(t));
        let cell = match kind {
            0 => false,
            2 => true,
            // ein Typ-Parameter, der beim Lauf nicht ersetzt ist: Nur beim Tupel hängt die Antwort
            // am Typ, und dort gibt es keine Annahme
            _ => match &v {
                Value::Func(_) => true,
                Value::Enum(d, _, _) => self.p.defs[*d].variants.iter().any(|x| !x.fields.is_empty()),
                _ => return Err(self.internal("shared T: T is not known at run time")),
            },
        };
        Ok(if cell { self.new_cell(v) } else { v })
    }

    /// M63: Eine Zelle unter einem Zieltyp `t`, der nicht shared ist (geliehenes Argument, ref,
    /// Schleifenvariable): Der Empfänger bekommt die Sicht auf den Wert im Platz. Unter einem
    /// Typ-Parameter entscheidet das Typargument; ist es nicht bekannt, bleibt die Zelle, und
    /// allgemeiner Code öffnet sie nach dem Wert.
    fn open_for(&mut self, v: Value, t: &Ty) -> Value {
        if v.cell().is_none() || !self.opens(t) {
            return v;
        }
        let view = v.clone().opened();
        // ein gezählter Verweis (Ergebnis eines Aufrufs) lebt bis zum Ende der Anweisung
        self.temp(v);
        view
    }

    /// Öffnet ein Empfänger vom Typ `t` eine Zelle (`open_for`)?
    fn opens(&self, t: &Ty) -> bool {
        if is_shared_ty(t) || is_weak_ty(t) {
            return false;
        }
        match t.core() {
            Ty::Error | Ty::Void | Ty::Null => false,
            Ty::Param(_) => {
                let r = self.runtime_ty(t);
                !matches!(r.core(), Ty::Param(_)) && !is_shared_ty(&r) && !is_weak_ty(&r)
            }
            _ => true,
        }
    }

    /// M63: wie `open_for` für einen Ort (ref mut, mut-Argument, Ergebnis ref mut): Ein geteiltes
    /// Tupel ist der Ort seines Platzes, durch den in die Elemente geschrieben wird.
    fn open_place(&mut self, v: Value, t: &Ty, mutable: bool) -> Value {
        if mutable && self.opens(t) {
            if let Some(o) = v.cell() {
                if matches!(o.slots.borrow().first(), Some(Value::Tuple(_))) {
                    return Value::Place(Slot::Field(o.clone(), 0));
                }
            }
        }
        self.open_for(v, t)
    }

    /// M63 (F-23): Hält `weak T` mit diesem Typ eine Kopie des Werts statt eines Verweises? So ist
    /// es bei einem kopierbaren Typargument; `lock()` liefert die Kopie dann immer.
    fn weak_copies(&self, t: &Ty) -> bool {
        let mut inner = t;
        while let Ty::Nullable(x) | Ty::Formed(TForm::Weak, x) = inner {
            inner = x;
        }
        if !inner.mentions_param() {
            return self.p.copyable(inner);
        }
        self.p.uncopyable(&self.runtime_ty(inner)) == 0
    }

    pub(crate) fn register(&mut self, o: &ORef) {
        if self.check {
            self.heap.push(o.clone());
        }
    }

    /// Wert für einen Besitzer (Initialisierer, Zuweisung, own-Argument, return, throw):
    /// own-Variablen werden verschoben, shared-Verweise gezählt kopiert (Kapitel 5, Abschnitt 7).
    /// Der Zieltyp steht am ganzen Ausdruck, auch bei `(a)`, `c ? a : b` und `a ?? b`.
    fn eval_store(&mut self, e: &'static ast::Expr) -> R<Value> {
        let info = self.expr_info(e);
        let v = match &e.kind {
            E::Paren(x) => self.eval_store(x)?,
            E::Conditional { cond, then, otherwise } => {
                let arm = if self.cond(cond)? { then } else { otherwise };
                let v = self.eval_store(arm)?;
                self.cond_arm(e, arm, v)?
            }
            E::Coalesce { left, right } => {
                let l = self.eval_store(left)?;
                if l.is_null() {
                    self.forget_refs(left);
                    let v = self.eval_store(right)?;
                    self.cond_arm(e, right, v)?
                } else {
                    l
                }
            }
            _ if info.consumes() => self.transfer(e)?,
            _ => self.eval(e)?,
        };
        match info.store() {
            Some(t) => self.convert(v, t),
            None => Ok(v),
        }
    }

    /// Ein Wert, der wie in der Prüfung kopiert statt verschoben wird (`movable` in
    /// cres-sema): Enums ohne Varianten mit Daten, Tupel nur aus solchen Werten und Grundwerten.
    fn plain_value(&self, v: &Value) -> bool {
        match v {
            Value::Obj(..) | Value::Func(_) | Value::Moved | Value::Uninit => false,
            Value::Enum(d, _, _) => self.p.defs[*d].variants.iter().all(|x| x.fields.is_empty()),
            Value::Tuple(vs) => vs.iter().all(|x| self.plain_value(x)),
            _ => true,
        }
    }

    fn transfer(&mut self, e: &'static ast::Expr) -> R<Value> {
        if let E::Name(n) = &e.kind {
            if let Some(c) = self.lookup(&n.name) {
                let cur = c.borrow().clone();
                // M63: Ob verschoben oder kopiert wird, sagt der Prüfer, nicht der Wert: Ein
                // Tupel mit einem geteilten Objekt darin ist kopierbar (R-5.26).
                let moves = self.expr_info(e).moves();
                return Ok(match cur {
                    Value::Obj(o, Form::Shared) | Value::Obj(o, Form::Borrow) if o.rc.get() > 0 => {
                        o.rc.set(o.rc.get() + 1);
                        Value::Obj(o, Form::Shared)
                    }
                    Value::Tuple(_) | Value::Enum(..) if !moves => self.own_copy(cur),
                    Value::Tuple(_) | Value::Enum(..) if self.plain_value(&cur) => cur,
                    Value::Obj(_, Form::Own) | Value::Tuple(_) | Value::Enum(..) => c.replace(Value::Moved),
                    Value::Func(ref f) if f.own => c.replace(Value::Moved),
                    Value::Place(p) => {
                        let v = p.read(Value::view);
                        self.own_copy(v)
                    }
                    other => other,
                });
            }
        }
        let v = self.eval(e)?;
        Ok(self.promote(v))
    }

    /// Ergebnis eines Ausdrucks für einen Besitzer: eine geliehene Sicht auf ein
    /// shared-Objekt wird ein gezählter Verweis; besitzte Werte bleiben, wie sie sind.
    #[allow(clippy::only_used_in_recursion)]
    fn promote(&mut self, v: Value) -> Value {
        match v {
            Value::Obj(o, Form::Borrow) if o.rc.get() > 0 => {
                o.rc.set(o.rc.get() + 1);
                Value::Obj(o, Form::Shared)
            }
            Value::Tuple(vs) => Value::Tuple(vs.into_iter().map(|x| self.promote(x)).collect()),
            other => other,
        }
    }

    /// Aus einer Sicht einen besitzten Wert machen, wo das ohne Move geht (shared zählen).
    #[allow(clippy::only_used_in_recursion)]
    fn own_copy(&mut self, v: Value) -> Value {
        match v {
            Value::Obj(o, Form::Borrow) if o.rc.get() > 0 => {
                o.rc.set(o.rc.get() + 1);
                Value::Obj(o, Form::Shared)
            }
            Value::Obj(o, Form::Shared) => {
                o.rc.set(o.rc.get() + 1);
                Value::Obj(o, Form::Shared)
            }
            Value::Tuple(vs) => Value::Tuple(vs.into_iter().map(|x| self.own_copy(x)).collect()),
            other => other,
        }
    }

    /// M53: Ein Zweig von `a ? b : c` oder `b` in `a ?? b` mit einer anderen Zahlenart als das Ganze nimmt dessen Art
    /// an (R-4.6: `ui16` und `i8` ergeben `i32`); sonst rechnet die nächste Operation in der Art
    /// des Zweigs, und `-(c ? x : y)` läuft als `ui16` über. Ein Wert, den der Zweig schon in den
    /// Typ eines Besitzers umgewandelt hat (`eval_store`), bleibt, wie er ist.
    fn cond_arm(&mut self, whole: &'static ast::Expr, arm: &'static ast::Expr, v: Value) -> R<Value> {
        let mut inner = arm;
        while let E::Paren(x) = &inner.kind {
            inner = x;
        }
        let Some(t) = self.expr_info(whole).ty() else { return Ok(v) };
        let Some(p) = prim_of(t).filter(|p| ty::is_numeric(*p)) else { return Ok(v) };
        let own = self.expr_info(inner).ty().and_then(prim_of);
        match prim_of_value(&v) {
            Some(q) if q != p && ty::is_numeric(q) && own.is_none_or(|a| a == q) => Ok(self.num_to(&v, p)),
            _ => Ok(v),
        }
    }

    /// Umwandlung in den Zieltyp: Zahlen (R-4.6), own → shared (V-9), shared → weak.
    fn convert(&mut self, v: Value, t: &Ty) -> R<Value> {
        match (&v, t) {
            (Value::Null | Value::Void | Value::Moved | Value::Uninit, _) => Ok(v),
            (Value::Obj(o, Form::Own), _) if is_shared_ty(t) => {
                o.rc.set(o.rc.get() + 1);
                Ok(Value::Obj(o.clone(), Form::Shared))
            }
            // M63: Unter einem Typ, der nicht shared ist, liegt nie eine Zelle
            (Value::Obj(o, Form::Shared | Form::Borrow), _) if o.cell && !is_shared_ty(t) && !is_weak_ty(t) => Ok(self.open_for(v, t)),
            // M63: Die Zelle entsteht hier, an der einen Umwandlung own → shared, nach dem Zieltyp
            (Value::Tuple(_) | Value::Func(_) | Value::Enum(..), _) if is_shared_ty(t) => self.share_value(v, t),
            (Value::Obj(o, Form::Shared | Form::Borrow), _) if is_weak_ty(t) => {
                // M63 (F-23): über weak T mit einem kopierbaren Typargument (shared K) bleibt die Kopie
                if self.weak_copies(t) {
                    return Ok(if matches!(v, Value::Obj(_, Form::Borrow)) { self.own_copy(v) } else { v });
                }
                let w = Value::Obj(o.clone(), Form::Weak);
                if matches!(v, Value::Obj(_, Form::Shared)) {
                    self.drop_value(v)?;
                }
                Ok(w)
            }
            _ => match prim_of(t) {
                Some(p) if ty::is_numeric(p) && prim_of_value(&v).is_some_and(|q| q != p && ty::is_numeric(q)) => Ok(self.num_to(&v, p)),
                _ => Ok(v),
            },
        }
    }

    /// Wie `convert`, aber für Ergebnisse von Verbundzuweisungen (R-8.20): exakt in den Zieltyp.
    fn convert_exact(&mut self, v: Value, t: &Ty) -> R<Value> {
        match prim_of(t) {
            Some(p) if ty::is_integer(p) => match v.as_i128() {
                Some(i) => self.int_result(i, p),
                None => Ok(v),
            },
            Some(p) if ty::is_numeric(p) => Ok(self.num_to(&v, p)),
            _ => Ok(v),
        }
    }

    fn num_to(&self, v: &Value, p: P) -> Value {
        match p {
            // R-4.11: Ganzzahlen direkt auf f32 runden (über f64 gäbe es zwei Rundungen)
            P::F32 => Value::F32(match v {
                Value::F32(x) => *x,
                Value::F64(x) => *x as f32,
                _ => v.as_i128().map_or(0.0, |i| i as f32),
            }),
            P::F64 => Value::F64(v.as_f64().unwrap_or(0.0)),
            _ => make_int(v.as_i128().unwrap_or(0), p),
        }
    }

    fn int_result(&self, v: i128, p: P) -> R<Value> {
        if ty::int_fits(v, p) || self.release {
            Ok(make_int(v, p))
        } else {
            Err(self.fatal("OverflowError", format!("Overflow: {v} is outside the range of {}", ty::prim_name(p))))
        }
    }

    // ------------------------------------------------------------ Ausdrücke

    #[inline]
    fn eval(&mut self, e: &'static ast::Expr) -> R<Value> {
        if self.path_refs.is_empty() && self.kept.is_none() {
            return self.eval_node(e);
        }
        let v = match self.kept_value(e) {
            Some(v) => unplace(v),
            None => self.eval_node(e)?,
        };
        self.note_value(e, &v);
        Ok(v)
    }

    fn eval_node(&mut self, e: &'static ast::Expr) -> R<Value> {
        if matches!(e.kind, E::Member { .. } | E::Index { .. } | E::Slice { .. }) && self.computes(e) {
            let ((), vals) = self.steps(e, |_, _| Ok(()))?;
            return self.placed(vals, |it| it.eval_node(e));
        }
        match &e.kind {
            E::Literal(_) => Ok(FileLiterals::expression(&self.w.st().literals, self.key(e))),
            E::Name(n) => {
                if let Some(c) = self.lookup(&n.name) {
                    let v = unplace(c.borrow().view());
                    if matches!(v, Value::Moved | Value::Uninit) {
                        return Err(self.internal(format!("{} is not available", n.name)));
                    }
                    return Ok(v);
                }
                let this = self.frames.last().and_then(|f| f.this.clone());
                if let Some(o) = this.as_ref().and_then(Value::obj).cloned() {
                    if let Some(d) = o.class {
                        if let Some(i) = self.field_index(self.key(e), d, &n.name) {
                            let s = Slot::Field(o, i);
                            return Ok(s.read(Value::view));
                        }
                    }
                }
                let class = self.frames.last().and_then(|f| f.class);
                if let Some(d) = class {
                    if let Some((f, owner)) = self.p.field_of(&Ty::Named(d, Vec::new()), &n.name) {
                        if f.is_static {
                            return self.static_field(owner, &n.name);
                        }
                    }
                }
                Err(self.internal(format!("{} is unknown", n.name)))
            }
            E::This => Ok(self.frames.last().and_then(|f| f.this.clone()).unwrap_or(Value::Null)),
            E::Base => Err(self.internal("base")),
            E::Paren(x) => self.eval(x),
            E::Tuple(items) => {
                // M53: jedes Element nimmt die Zahlenart seines Platzes an (R-4.6). Die Prüfung
                // vermerkt den Zieltyp nicht an jedem Element (`(2, v.2)` mit `v.2` vom Typ
                // `ui8` für `(ui8, i32)`), und `-t.1` lief als `ui8` über.
                let places = match self.expr_info(e).ty() {
                    Some(Ty::Tuple(ts)) if ts.len() == items.len() => Some(ts),
                    _ => None,
                };
                let vs = self.parts(items.len(), |it, i| {
                    let v = it.eval_store(&items[i])?;
                    match places {
                        Some(ts) => it.convert(v, &ts[i]),
                        None => Ok(v),
                    }
                })?;
                Ok(Value::Tuple(vs))
            }
            E::Array(items) => {
                // M63: Elemente vom Typ shared X nehmen den Elementtyp an (eine Zelle je Element)
                let elem = match self.expr_info(e).ty().map(Ty::core) {
                    Some(Ty::Vector(x) | Ty::Array(x, _)) if is_shared_ty(x) => Some(&**x),
                    _ => None,
                };
                let vs = self.parts(items.len(), |it, i| {
                    let v = it.eval_store(&items[i])?;
                    match elem {
                        Some(t) => it.convert(v, t),
                        None => Ok(v),
                    }
                })?;
                Ok(Value::Obj(self.new_vec(vs), Form::Own))
            }
            E::New { .. } => {
                let info = self.expr_info(e);
                match info.call().map(|c| c.target.clone()) {
                    Some(Target::Ctor(d, m)) => {
                        let ctor = m.map(|m| Ctor { ast: m.ast, params: m.params });
                        let E::New { args, .. } = &e.kind else { unreachable!() };
                        let params = ctor.as_ref().map(|c| c.params.clone()).unwrap_or_default();
                        let mut buffer = ArgumentBuffer::new(args.len());
                        let vals = buffer.as_mut_slice();
                        self.args(args, &params, vals, true)?;
                        // Typargumente mit der Belegung der umgebenden Typ-Parameter (R-7.26)
                        let targs = match info.ty() {
                            Some(Ty::Named(_, a)) if !a.is_empty() => {
                                let map = self.tmap();
                                a.iter().map(|t| t.subst(&map)).collect()
                            }
                            _ => Vec::new(),
                        };
                        self.pending_targs = targs;
                        let back = std::mem::take(&mut self.pending_back);
                        let held = std::mem::take(&mut self.pending_held);
                        let waiting = std::mem::take(&mut self.pending_wait);
                        let made = self.new_object(d, ctor, vals);
                        Self::release_all(&held);
                        self.write_back(back, vals);
                        if made.is_err() {
                            self.take_back(&waiting, vals);
                        }
                        Ok(Value::Obj(made?, Form::Own))
                    }
                    // new T() (R-7.24): die Klasse ergibt sich aus der Belegung von T
                    Some(Target::NewParam(p)) => match self.tmap().get(&p).cloned() {
                        Some(Ty::Named(d, a)) => {
                            let ctor = self.default_ctor(d);
                            self.pending_targs = a;
                            let o = self.new_object(d, ctor, &mut [])?;
                            Ok(Value::Obj(o, Form::Own))
                        }
                        _ => Err(self.internal("new T(): T is not known at run time")),
                    },
                    _ => Err(self.internal("new without a constructor")),
                }
            }
            E::Cast { expr, .. } => {
                let v = self.eval(expr)?;
                let t = self.expr_info(e).ty().unwrap_or(&Ty::Error);
                self.cast(v, t)
            }
            E::Copy(x) => {
                // Die Quelle ist geliehen, solange ein Kopierkonstruktor läuft (R-7.11)
                let mut held = Vec::new();
                let v = self.operand(x, true, &mut held);
                let v = v.and_then(|v| match self.expr_info(x).ty().map(Ty::core) {
                    // Ein Typ-Parameter ist hier kopierbar (R-7.24): eine Kopie wie beim Zuweisen
                    Some(Ty::Param(_)) => Ok(self.own_copy(v.view())),
                    // M63: copy(s) an einem geteilten Wert liefert einen eigenen Wert vom Typ X
                    _ => self.deep_copy(&v.opened()),
                });
                Self::release_all(&held);
                v
            }
            E::Static(_) => match self.expr_info(e).call().map(|c| &c.target) {
                Some(Target::Variant(d, i)) => Ok(Value::Enum(*d, *i, Vec::new())),
                Some(Target::StaticField(d, n)) => self.static_field(*d, n),
                _ => {
                    let E::Static(sr) = &e.kind else { unreachable!() };
                    match (&sr.owner, sr.member.name.as_str()) {
                        (ast::StaticOwner::Primitive(p), "MIN") => Ok(min_max_value(*p, false)),
                        (ast::StaticOwner::Primitive(p), "MAX") => Ok(min_max_value(*p, true)),
                        // M36 (R-13.101)
                        (ast::StaticOwner::Primitive(P::F32), "NAN") => Ok(Value::F32(f32::NAN)),
                        (ast::StaticOwner::Primitive(P::F32), "INFINITY") => Ok(Value::F32(f32::INFINITY)),
                        (ast::StaticOwner::Primitive(P::F32), "NEGATIVE_INFINITY") => Ok(Value::F32(f32::NEG_INFINITY)),
                        (ast::StaticOwner::Primitive(P::F32), "EPSILON") => Ok(Value::F32(f32::EPSILON)),
                        (ast::StaticOwner::Primitive(P::F64), "NAN") => Ok(Value::F64(f64::NAN)),
                        (ast::StaticOwner::Primitive(P::F64), "INFINITY") => Ok(Value::F64(f64::INFINITY)),
                        (ast::StaticOwner::Primitive(P::F64), "NEGATIVE_INFINITY") => Ok(Value::F64(f64::NEG_INFINITY)),
                        (ast::StaticOwner::Primitive(P::F64), "EPSILON") => Ok(Value::F64(f64::EPSILON)),
                        _ => Err(self.internal("static value")),
                    }
                }
            },
            E::Lambda { own, params, body } => self.lambda(e, *own, params, body),
            E::Unary { op, expr } => self.unary(e, *op, expr),
            E::Binary { op, left, right } => self.binary(*op, left, right),
            E::As { expr, .. } => {
                // Das Ergebnis ist eine Sicht; ein Zwischenwert lebt bis zum Ende der Anweisung
                let v = self.eval(expr)?;
                let v = self.temp(v);
                let t = self.expr_info(e).ty().unwrap_or(&Ty::Error);
                Ok(match &v {
                    Value::Obj(o, _) if self.is_instance(o, t) => v.view(),
                    _ => Value::Null,
                })
            }
            E::Coalesce { left, right } => {
                let l = self.eval(left)?;
                if l.is_null() {
                    self.forget_refs(left);
                    let v = self.eval(right)?;
                    self.cond_arm(e, right, v)
                } else {
                    Ok(l)
                }
            }
            E::Conditional { cond, then, otherwise } => {
                let arm = if self.cond(cond)? { then } else { otherwise };
                let v = self.eval(arm)?;
                self.cond_arm(e, arm, v)
            }
            E::Member { object, name, safe, .. } => {
                self.check_place(object, false)?;
                let ov = self.eval(object)?;
                if *safe && ov.is_null() {
                    return Ok(Value::Null);
                }
                // M63: t.i an einem geteilten Tupel liest im Platz der Zelle
                let ov = self.temp(ov).opened();
                match (&ov, name.name.as_str()) {
                    (Value::Str(s), "length") => Ok(Value::I64(s.chars().count() as i64)),
                    (Value::Str(s), "byteLength") => Ok(Value::I64(s.len() as i64)),
                    (Value::Obj(o, _), "length") if o.class.is_none() => Ok(Value::I64(o.slots.borrow().len() as i64)),
                    (Value::Slice(_, a, b), "length") => Ok(Value::I64((b - a) as i64)),
                    // M49 (R-4.35): Element i eines Tupels als Sicht
                    (Value::Tuple(vs), n) if n.starts_with('$') => {
                        let i: usize = n[1..].parse().unwrap_or(usize::MAX);
                        match vs.get(i) {
                            Some(v) => Ok(v.view()),
                            None => Err(self.internal(format!("tuple element {n}"))),
                        }
                    }
                    (Value::Obj(o, _), _) => {
                        let s = self.field_slot(self.key(e), o.clone(), &name.name)?;
                        Ok(s.read(Value::view))
                    }
                    _ => Err(self.internal(format!("field {} on this value", name.name))),
                }
            }
            E::Call { callee, args, .. } => self.call(e, callee, args).map(unplace),
            E::Index { object, index, .. } => {
                let ov = self.eval(object)?;
                if ov.is_null() {
                    return Ok(Value::Null);
                }
                let ov = self.temp(ov);
                let i = self.eval(index)?.as_i128().unwrap_or(-1);
                match &ov {
                    Value::Str(s) => {
                        let n = s.chars().count();
                        match (i >= 0).then(|| s.chars().nth(i as usize)).flatten() {
                            Some(c) => Ok(Value::Char(c)),
                            None => Err(self.fatal("IndexError", format!("Index {i} is outside 0..{n}"))),
                        }
                    }
                    _ => {
                        let s = self.slot_of_index(&ov, i)?;
                        Ok(s.read(Value::view))
                    }
                }
            }
            E::Slice { object, from, to, .. } => {
                let ov = self.eval(object)?;
                if ov.is_null() {
                    return Ok(Value::Null);
                }
                let ov = self.temp(ov);
                let a = match from {
                    Some(x) => self.eval(x)?.as_i128().unwrap_or(0),
                    None => 0,
                };
                let b = match to {
                    Some(x) => Some(self.eval(x)?.as_i128().unwrap_or(0)),
                    None => None,
                };
                let (o, base, len) = match &ov {
                    Value::Obj(o, _) => (o.clone(), 0, o.slots.borrow().len()),
                    Value::Slice(o, a, b) => (o.clone(), *a, b - a),
                    _ => return Err(self.internal("range on this value")),
                };
                let b = b.unwrap_or(len as i128);
                if a < 0 || b < a || b as usize > len {
                    return Err(self.fatal("IndexError", format!("Range {a}..{b} is outside 0..{len}")));
                }
                Ok(Value::Slice(o, base + a as usize, base + b as usize))
            }
            E::PostInc(x) | E::PostDec(x) => {
                let s = self.target_slot(x)?;
                let cur = s.read(Value::clone);
                let p = prim_of_value(&cur).unwrap_or(P::I32);
                let d = if matches!(e.kind, E::PostInc(_)) { 1 } else { -1 };
                let nv = self.int_result(cur.as_i128().unwrap_or(0) + d, p)?;
                self.set(&s, nv);
                Ok(cur)
            }
        }
    }

    fn slot_of_index(&mut self, ov: &Value, i: i128) -> R<Slot> {
        match ov {
            Value::Obj(o, _) => {
                let len = o.slots.borrow().len();
                if i < 0 || i as usize >= len {
                    return Err(self.fatal("IndexError", format!("Index {i} is outside 0..{len}")));
                }
                Ok(Slot::Field(o.clone(), i as usize))
            }
            Value::Slice(o, a, b) => {
                if i < 0 || a + i as usize >= *b {
                    return Err(self.fatal("IndexError", format!("Index {i} is outside 0..{}", b - a)));
                }
                Ok(Slot::Field(o.clone(), a + i as usize))
            }
            _ => Err(self.internal("index on this value")),
        }
    }

    fn static_field(&mut self, d: DefId, name: &str) -> R<Value> {
        if let Some(v) = self.statics.get(&(d, name.to_string())) {
            return Ok(v.view());
        }
        let field = self.members(d).iter().find_map(|m| match m {
            ast::ClassMember::Field(f) if f.is_static && f.name.name == name => {
                f.init.as_ref().map(|init| (&f.name.name, init))
            }
            _ => None,
        });
        let Some((field_name, init)) = field else { return Err(self.internal(format!("static field {name}"))) };
        let file = self.p.defs[d].file;
        let frame = Frame { scope_start: self.scopes.len(), env: Vec::new(), this: None, class: Some(d), file, label: FrameLabel::Member(d, field_name), locks: Vec::new(), mtargs: Vec::new() };
        let v = self.eval_initializer(frame, init)?;
        self.statics.insert((d, name.to_string()), v.clone());
        Ok(v.view())
    }

    fn unary(&mut self, e: &'static ast::Expr, op: U, x: &'static ast::Expr) -> R<Value> {
        match op {
            U::Not => Ok(Value::Bool(!self.eval(x)?.as_bool())),
            U::Neg => {
                if matches!(&x.kind, E::Literal(ast::Literal::Int(_) | ast::Literal::Float(_))) {
                    return Ok(FileLiterals::expression(&self.w.st().literals, self.key(e)));
                }
                let v = self.eval(x)?;
                match v {
                    Value::F32(f) => Ok(Value::F32(-f)),
                    Value::F64(f) => Ok(Value::F64(-f)),
                    _ => {
                        let p = prim_of_value(&v).unwrap_or(P::I32);
                        self.int_result(-v.as_i128().unwrap_or(0), p)
                    }
                }
            }
            U::BitNot => {
                let v = self.eval(x)?;
                let p = prim_of_value(&v).unwrap_or(P::I32);
                let bits = if let Value::Byte(b) = &v { *b as i128 } else { v.as_i128().unwrap_or(0) };
                Ok(make_int(!bits, p))
            }
            U::PreInc | U::PreDec => {
                let s = self.target_slot(x)?;
                let cur = s.read(Value::clone);
                let p = prim_of_value(&cur).unwrap_or(P::I32);
                let d = if op == U::PreInc { 1 } else { -1 };
                let nv = self.int_result(cur.as_i128().unwrap_or(0) + d, p)?;
                self.set(&s, nv.clone());
                Ok(nv)
            }
        }
    }

    fn binary(&mut self, op: B, l: &'static ast::Expr, r: &'static ast::Expr) -> R<Value> {
        match op {
            B::And => Ok(Value::Bool(self.eval(l)?.as_bool() && self.eval(r)?.as_bool())),
            B::Or => Ok(Value::Bool(self.eval(l)?.as_bool() || self.eval(r)?.as_bool())),
            _ if compares(op) => {
                let calls = self.compares_objects(l) && !self.is_null_lit(r);
                let mut held = Vec::new();
                let v = self.operands(l, r, calls, &mut held).and_then(|(a, b)| {
                    let b = self.compare_operand(l, r, &a, b)?;
                    self.compare_values(op, &a, &b)
                });
                Self::release_all(&held);
                v
            }
            _ => {
                let a = self.eval(l)?;
                let a = self.temp(a);
                let b = self.eval(r)?;
                let b = self.temp(b);
                self.arith(op, &a, &b)
            }
        }
    }

    /// Importiert eine Klasse des Programms `Equatable` oder `Comparable` mit verschiedenen
    /// Typargumenten?
    fn several_cmp(&mut self) -> bool {
        if let Some(x) = self.several_cmp {
            return x;
        }
        let mixins: Vec<DefId> = ["cres.core.Equatable", "cres.core.Comparable"].iter().filter_map(|m| self.p.std_def(m)).collect();
        let x = (0..self.p.defs.len()).any(|d| self.p.defs[d].kind == DefKind::Class && mixins.iter().any(|&m| self.p.instances_of(d, m).len() > 1));
        self.several_cmp = Some(x);
        x
    }

    /// Merkt den Vergleichstyp einer Suche oder Sortierung in dem Vektor `object`
    fn compare_elements(&mut self, name: &str, object: &ast::Expr) {
        if matches!(name, "contains" | "indexOf" | "lastIndexOf" | "sort") && self.several_cmp() {
            self.cmp_ty = match self.expr_info(object).ty().map(Ty::core) {
                Some(Ty::Vector(x) | Ty::Array(x, _) | Ty::Slice(x)) => Some(self.runtime_ty(x).into_owned()),
                _ => None,
            };
        }
    }

    /// R-4.24, V-13.7: Vergleicht ein Operator ein Objekt, ist sein rechter Operand das Argument
    /// von `equals(T)` bzw. `compareTo(T)`: Er wird in das `T` umgewandelt, das die Prüfung
    /// vermerkt hat, und `T` ist der Vergleichstyp.
    fn compare_operand(&mut self, l: &'static ast::Expr, r: &'static ast::Expr, a: &Value, b: Value) -> R<Value> {
        if !matches!(a, Value::Obj(..) | Value::Tuple(_)) {
            return Ok(b);
        }
        let to = self.expr_info(r).store();
        if self.several_cmp() {
            self.cmp_ty = to.or(self.expr_info(l).ty()).map(|t| self.runtime_ty(t.core()).into_owned());
        }
        match to {
            Some(t) if prim_of(t).is_some() => self.convert(b, t),
            _ => Ok(b),
        }
    }

    /// Die Fassung von `equals` bzw. `compareTo` (`name`) für ein Objekt: die der Klasse für das
    /// Mixin `mixin` (R-7.20). Importiert die Klasse es mit verschiedenen Typargumenten, die zum
    /// Vergleichstyp `cmp_ty`.
    fn compares_with(&mut self, o: &ORef, mixin: &'static str, name: &'static str) -> Option<Rc<MethodInfo>> {
        let d = o.class?;
        if !self.comparers.contains_key(&(d, name)) {
            let mut all = Vec::new();
            if let Some(md) = self.p.std_def(mixin) {
                let member = self.p.defs[md].methods.iter().find(|m| m.name == name).map(|m| m.ast.2);
                for i in self.instances(d, md).iter() {
                    let found = member.and_then(|k| self.p.impl_of(d, i, k)).and_then(|(via, k)| self.p.method_at(&via, k));
                    all.push((i.clone(), found.map(Rc::new)));
                }
            }
            self.comparers.insert((d, name), all);
        }
        let all = &self.comparers[&(d, name)];
        if let (true, Some(want)) = (all.len() > 1, &self.cmp_ty) {
            let of = self.p.subst_map(d, &o.targs.borrow());
            let hit = all.iter().find(|(i, _)| matches!(i, Ty::Named(_, a) if a.first().is_some_and(|x| x.subst(&of).core() == want.core())));
            let m = hit.or(all.first()).and_then(|(_, m)| m.clone());
            if let Some(m) = m.as_ref().filter(|m| self.p.defs[m.owner].kind == DefKind::Mixin) {
                self.via_args = self.mixin_args(m, &of);
            }
            return m;
        }
        all.first().and_then(|(_, m)| m.clone())
    }

    fn compare_values(&mut self, op: B, a: &Value, b: &Value) -> R<Value> {
        if matches!(op, B::Eq | B::Ne) {
            return Ok(Value::Bool(self.equal(a, b)? == (op == B::Eq)));
        }
        // Vergleiche mit NaN sind falsch (R-4.17), auch <= und >=
        if is_nan_value(a) || is_nan_value(b) {
            return Ok(Value::Bool(false));
        }
        let c = self.compare(a, b)?;
        Ok(Value::Bool(match op {
            B::Lt => c == std::cmp::Ordering::Less,
            B::Gt => c == std::cmp::Ordering::Greater,
            B::Le => c != std::cmp::Ordering::Greater,
            _ => c != std::cmp::Ordering::Less,
        }))
    }

    /// Wertet die Operanden eines Vergleichs oder die Argumente von `same` aus: Was der erste über
    /// einen shared-Verweis leiht, ist wie der Empfänger eines Aufrufs lesend gesperrt, solange der
    /// zweite ausgewertet wird (R-5.10, R-4.24, R-13.7), und beide, solange der Vergleich selbst Code
    /// des Programms ausführt (`calls`). Ein kopierbarer Wert steht schon fest (R-5.26).
    fn operands(&mut self, l: &'static ast::Expr, r: &'static ast::Expr, calls: bool, held: &mut Held) -> R<(Value, Value)> {
        let runs = calls || self.asked(Ask::Runs, r);
        let a = self.operand(l, runs, held)?;
        let b = self.operand(r, calls, held)?;
        Ok((a, b))
    }

    fn operand(&mut self, e: &'static ast::Expr, hold: bool, held: &mut Held) -> R<Value> {
        let hold = hold && self.has_hold(e) && self.expr_info(e).ty().is_none_or(|t| self.p.uncopyable(t.core()) != 0);
        let from = if hold { self.begin_refs(e) } else { 0 };
        let v = self.eval(e)?;
        let v = self.temp(v);
        if hold {
            self.hold_path(e, from, held)?;
        }
        Ok(v)
    }

    /// Sperrt lesend, was der ausgewertete Ausdruck `e` über shared-Verweise leiht (sie sind ab
    /// `from` vorgemerkt).
    fn hold_path(&mut self, e: &'static ast::Expr, from: usize, held: &mut Held) -> R<()> {
        let refs = self.take_refs(from);
        let roots = held.len();
        self.hold_ranges(e, true, false, held)?;
        self.hold_refs(&refs, e, false, held, roots)
    }

    /// Arithmetik, Bitoperationen und Verschiebung (R-4.4 bis R-4.16, R-12.5).
    fn arith(&mut self, op: B, a: &Value, b: &Value) -> R<Value> {
        if let (Value::Str(x), Value::Str(y), B::Add) = (a, b, op) {
            return Ok(Value::Str(Rc::from(format!("{x}{y}").as_str())));
        }
        if let (Value::Byte(x), Value::Byte(y)) = (a, b) {
            return Ok(Value::Byte(match op {
                B::BitAnd => x & y,
                B::BitOr => x | y,
                _ => x ^ y,
            }));
        }
        if matches!(op, B::Shl | B::Shr) {
            let p = prim_of_value(a).unwrap_or(P::I32);
            let bits: i128 = match p {
                P::I8 | P::Ui8 | P::Byte => 8,
                P::I16 | P::Ui16 => 16,
                P::I32 | P::Ui32 => 32,
                _ => 64,
            };
            let mut n = b.as_i128().unwrap_or(0);
            if n < 0 || n >= bits {
                if !self.release {
                    return Err(self.fatal("OverflowError", format!("Shift count {n} is outside 0..{bits}")));
                }
                n = n.rem_euclid(bits);
            }
            // byte hat keinen Zahlwert in as_i128 (M34: vorher rechneten << und >> mit 0)
            let x = if let Value::Byte(v) = a { *v as i128 } else { a.as_i128().unwrap_or(0) };
            let r = if op == B::Shl { x << n } else { x >> n };
            return Ok(make_int(r, p));
        }
        let (Some(pa), Some(pb)) = (prim_of_value(a), prim_of_value(b)) else {
            return Err(self.internal("arithmetic on these values"));
        };
        let p = ty::common_numeric(pa, pb).unwrap_or(pa);
        if ty::is_float(p) {
            if p == P::F32 {
                let (x, y) = (self.num_to(a, P::F32), self.num_to(b, P::F32));
                let (Value::F32(x), Value::F32(y)) = (x, y) else { unreachable!() };
                return Ok(Value::F32(match op {
                    B::Add => x + y,
                    B::Sub => x - y,
                    B::Mul => x * y,
                    B::Div => x / y,
                    _ => x % y,
                }));
            }
            let (x, y) = (a.as_f64().unwrap_or(0.0), b.as_f64().unwrap_or(0.0));
            return Ok(Value::F64(match op {
                B::Add => x + y,
                B::Sub => x - y,
                B::Mul => x * y,
                B::Div => x / y,
                _ => x % y,
            }));
        }
        let (x, y) = (a.as_i128().unwrap_or(0), b.as_i128().unwrap_or(0));
        let r = match op {
            B::Add => x + y,
            B::Sub => x - y,
            // Nur ui64 * ui64 passt manchmal nicht in i128, in u128 aber immer
            B::Mul => match x.checked_mul(y) {
                Some(r) => r,
                None if self.release => x.wrapping_mul(y),
                None => {
                    let r = (x as u128) * (y as u128);
                    return Err(self.fatal("OverflowError", format!("Overflow: {r} is outside the range of {}", ty::prim_name(p))));
                }
            },
            B::Div | B::Rem => {
                if y == 0 {
                    return Err(self.fatal("DivisionError", "Division by zero"));
                }
                if op == B::Div {
                    x / y
                } else {
                    x % y
                }
            }
            B::BitAnd => x & y,
            B::BitOr => x | y,
            B::BitXor => x ^ y,
            _ => return Err(self.internal("Operator")),
        };
        if matches!(op, B::BitAnd | B::BitOr | B::BitXor) {
            return Ok(make_int(r, p));
        }
        self.int_result(r, p)
    }

    fn equal(&mut self, a: &Value, b: &Value) -> R<bool> {
        self.equal_as(a, b, false)
    }

    /// Wie `==`; mit `key` als Schlüssel einer Sammlung (R-13.17), dann sind alle NaN gleich, auch
    /// in Tupeln
    fn equal_as(&mut self, a: &Value, b: &Value, key: bool) -> R<bool> {
        // M63 (R-4.50): Geteilte Werte vergleichen nach dem Inhalt; die Identität fragt same
        if a.cell().is_some() || b.cell().is_some() {
            let held = self.lend([a, b]);
            let (x, y) = (a.clone().opened(), b.clone().opened());
            let r = self.equal_as(&x, &y, key);
            Self::release_all(&held);
            return r;
        }
        Ok(match (a, b) {
            (Value::Null, Value::Null) => true,
            (Value::Null, _) | (_, Value::Null) => false,
            (Value::Bool(x), Value::Bool(y)) => x == y,
            (Value::Char(x), Value::Char(y)) => x == y,
            (Value::Byte(x), Value::Byte(y)) => x == y,
            (Value::Str(x), Value::Str(y)) => x == y,
            (Value::Enum(d1, i1, _), Value::Enum(d2, i2, _)) => d1 == d2 && i1 == i2,
            (Value::Tuple(xs), Value::Tuple(ys)) => {
                // M50 (R-4.50): Elemente von links mit ==, Ende beim ersten Unterschied
                let whole = self.cmp_ty.clone();
                for (i, (x, y)) in xs.iter().zip(ys).enumerate() {
                    self.cmp_ty = element_ty(&whole, i);
                    let same = self.equal_as(x, y, key);
                    self.cmp_ty.clone_from(&whole);
                    if !same? {
                        return Ok(false);
                    }
                }
                true
            }
            (Value::Obj(o, _), _) if o.class.is_some() => {
                match self.compares_with(o, "cres.core.Equatable", "equals") {
                    Some(m) => {
                        let ty = self.cmp_ty.clone();
                        let held = self.lend([a, b]);
                        let r = self.call_method(&m, Some(a.view()), &mut [b.view()]);
                        Self::release_all(&held);
                        self.cmp_ty = ty;
                        r?.as_bool()
                    }
                    None => matches!(b, Value::Obj(q, _) if Rc::ptr_eq(o, q)),
                }
            }
            (Value::Obj(o, _), Value::Obj(q, _)) => Rc::ptr_eq(o, q),
            _ => match (a.as_f64(), b.as_f64(), prim_of_value(a), prim_of_value(b)) {
                (Some(_), Some(_), Some(pa), Some(pb)) => {
                    let p = ty::common_numeric(pa, pb).unwrap_or(pa);
                    if ty::is_float(p) {
                        a.as_f64() == b.as_f64() || key && float_of(a).is_some_and(f64::is_nan) && float_of(b).is_some_and(f64::is_nan)
                    } else {
                        a.as_i128() == b.as_i128()
                    }
                }
                _ => false,
            },
        })
    }

    fn compare(&mut self, a: &Value, b: &Value) -> R<std::cmp::Ordering> {
        use std::cmp::Ordering;
        // M63 (R-4.50): Geteilte Werte ordnen nach dem Inhalt
        if a.cell().is_some() || b.cell().is_some() {
            let held = self.lend([a, b]);
            let (x, y) = (a.clone().opened(), b.clone().opened());
            let r = self.compare(&x, &y);
            Self::release_all(&held);
            return r;
        }
        Ok(match (a, b) {
            (Value::Char(x), Value::Char(y)) => x.cmp(y),
            (Value::Byte(x), Value::Byte(y)) => x.cmp(y),
            (Value::Str(x), Value::Str(y)) => x.cmp(y),
            (Value::Tuple(xs), Value::Tuple(ys)) => {
                // M50 (R-4.50): lexikographisch nach compareTo der Elemente (R-13.7)
                let whole = self.cmp_ty.clone();
                for (i, (x, y)) in xs.iter().zip(ys).enumerate() {
                    self.cmp_ty = element_ty(&whole, i);
                    let o = self.order(x, y);
                    self.cmp_ty.clone_from(&whole);
                    let o = o?;
                    if o != Ordering::Equal {
                        return Ok(o);
                    }
                }
                Ordering::Equal
            }
            (Value::Obj(o, _), _) => {
                if o.class.is_none() {
                    return Err(self.internal("comparison of vectors"));
                }
                let Some(m) = self.compares_with(o, "cres.core.Comparable", "compareTo") else { return Err(self.internal("compareTo is missing")) };
                let ty = self.cmp_ty.clone();
                let held = self.lend([a, b]);
                let r = self.call_method(&m, Some(a.view()), &mut [b.view()]);
                Self::release_all(&held);
                self.cmp_ty = ty;
                r?.as_i128().unwrap_or(0).cmp(&0)
            }
            _ => {
                let (pa, pb) = (prim_of_value(a).unwrap_or(P::I32), prim_of_value(b).unwrap_or(P::I32));
                let p = ty::common_numeric(pa, pb).unwrap_or(pa);
                if ty::is_float(p) {
                    a.as_f64().partial_cmp(&b.as_f64()).unwrap_or(Ordering::Equal)
                } else {
                    a.as_i128().cmp(&b.as_i128())
                }
            }
        })
    }

    /// `cast<T>(e)` (R-4.8 bis R-4.10, R-12.5).
    fn cast(&mut self, v: Value, t: &Ty) -> R<Value> {
        if let Some(d) = class_of(t) {
            // Ganzzahl → Enum ohne Daten
            let def = &self.p.defs[d];
            let n = v.as_i128().unwrap_or(-1);
            for (i, var) in def.variants.iter().enumerate() {
                if var.value.map(|x| x as i128).unwrap_or(i as i128) == n {
                    return Ok(Value::Enum(d, i, Vec::new()));
                }
            }
            return Err(self.fatal("CastError", format!("{n} is not a value of {}", def.name)));
        }
        let Some(p) = prim_of(t) else { return Ok(v) };
        if let Value::Enum(d, i, _) = &v {
            let n = self.p.defs[*d].variants[*i].value.map(|x| x as i128).unwrap_or(*i as i128);
            return self.cast(make_int(n, P::I64), t);
        }
        if let Value::Char(c) = v {
            return self.cast(Value::U32(c as u32), t);
        }
        if let Value::Byte(b) = v {
            return Ok(make_int(b as i128, p));
        }
        match p {
            P::Char => {
                let n = v.as_i128().unwrap_or(-1);
                match u32::try_from(n).ok().and_then(char::from_u32) {
                    Some(c) => Ok(Value::Char(c)),
                    None => Err(self.fatal("CastError", format!("{n} is not a Unicode character"))),
                }
            }
            P::Byte => Ok(Value::Byte(v.as_i128().unwrap_or(0) as u8)),
            P::F32 | P::F64 => Ok(self.num_to(&v, p)),
            _ if ty::is_integer(p) => {
                let (lo, hi) = ty::int_range(p).unwrap();
                match v {
                    Value::F32(_) | Value::F64(_) => {
                        let x = v.as_f64().unwrap_or(0.0);
                        // hi eines 64-Bit-Typs ist als f64 nicht darstellbar, hi + 1 schon
                        if x.is_nan() || x.trunc() < lo as f64 || x.trunc() >= (hi + 1) as f64 {
                            if !self.release {
                                return Err(self.fatal("CastError", format!("{} is outside the range of {}", fmt_f64(x), ty::prim_name(p))));
                            }
                            let s = if x.is_nan() { 0 } else if x < 0.0 { lo } else { hi };
                            return Ok(make_int(s, p));
                        }
                        Ok(make_int(x.trunc() as i128, p))
                    }
                    _ => {
                        let n = v.as_i128().unwrap_or(0);
                        if (n < lo || n > hi) && !self.release {
                            return Err(self.fatal("CastError", format!("{n} is outside the range of {}", ty::prim_name(p))));
                        }
                        Ok(make_int(n, p))
                    }
                }
            }
            _ => Ok(v),
        }
    }

    /// Kopien der Teile eines Werts (R-7.11): `shared` und `weak` behalten ihr Ziel, ein Verweis
    /// kommt hinzu; Eigenes wird kopiert. Wirft ein `copy`, werden die fertigen Kopien
    /// freigegeben, die letzte zuerst (R-9.11).
    fn copy_parts(&mut self, parts: &[Value]) -> R<Vec<Value>> {
        let mut out = Vec::new();
        for x in parts {
            let copy = match x {
                Value::Obj(_, Form::Shared | Form::Weak) => Ok(self.own_copy(x.clone())),
                Value::Obj(o, Form::Borrow) if o.rc.get() > 0 => Ok(self.own_copy(x.clone())),
                _ => self.deep_copy(x),
            };
            match copy {
                Ok(y) => out.push(y),
                Err(e) => {
                    let d = self.drop_value(Value::Tuple(out));
                    return self.after_drop(Err(e), d);
                }
            }
        }
        Ok(out)
    }

    /// `copy(e)` (R-7.11): Ein besessener Wert wird mit seinen Teilen kopiert; für ein Objekt läuft
    /// das `copy` seiner Klasse. `copy(s)` an einem geteilten Wert öffnet ihn vorher.
    fn deep_copy(&mut self, v: &Value) -> R<Value> {
        match v {
            Value::Obj(o, _) => match o.class {
                None => {
                    let elems: Vec<Value> = o.slots.borrow().clone();
                    let out = self.copy_parts(&elems)?;
                    Ok(Value::Obj(self.new_vec(out), Form::Own))
                }
                Some(d) => {
                    let lay = self.layout(d);
                    let n = Rc::new(Obj { class: Some(d), slots: RefCell::new(vec![Value::Uninit; lay.len]), rc: Cell::new(0), alive: Cell::new(true), dying: Cell::new(false), lock: Cell::new(0), targs: RefCell::new(o.targs.borrow().clone()), index: Default::default(), cell: false });
                    self.register(&n);
                    // R-7.10, R-7.11: Die Kopierdeklaration der Klasse ruft die der Basisklasse
                    let copied = if self.p.defs[d].copy.is_some() { self.copy_body(&n, d, v) } else { Err(self.internal("copy on a class without copy")) };
                    if let Err(e) = copied {
                        n.alive.set(false);
                        return Err(e);
                    }
                    Ok(Value::Obj(n, Form::Own))
                }
            },
            Value::Tuple(vs) => Ok(Value::Tuple(self.copy_parts(vs)?)),
            Value::Enum(d, i, vs) if !vs.is_empty() => Ok(Value::Enum(*d, *i, self.copy_parts(vs)?)),
            other => Ok(other.clone()),
        }
    }

    // ------------------------------------------------------------ Objekte

    /// Belegung der Typ-Parameter im aktuellen Rahmen: aus den Typargumenten von `this`,
    /// gesehen von der Klasse, zu der der Rahmen gehört (auch über Basisklassen).
    fn tmap(&self) -> HashMap<usize, Ty> {
        let Some(f) = self.frames.last() else { return HashMap::new() };
        // Die des Rahmens gehen vor: Ein Mixin, das die Klasse mehrfach importiert, bekommt seine am
        // Aufruf (via_args)
        let mut map = self.class_map(f);
        map.extend(f.mtargs.iter().map(|(p, t)| (*p, t.clone())));
        map
    }

    fn class_map(&self, f: &Frame) -> HashMap<usize, Ty> {
        let mut map = HashMap::new();
        let (Some(c), Some(Value::Obj(o, _))) = (f.class, &f.this) else { return map };
        let params = &self.p.defs[c].tparams;
        if params.is_empty() {
            return map;
        }
        let Some(dynamic) = o.class else { return map };
        if dynamic == c {
            map.extend(params.iter().copied().zip(o.targs.borrow().iter().cloned()));
        } else {
            let st = Ty::Named(dynamic, o.targs.borrow().clone());
            let seen = self.p.supertypes(&st).into_iter().find(|t| matches!(t, Ty::Named(x, _) if *x == c));
            if let Some(Ty::Named(_, args)) = seen {
                map.extend(params.iter().copied().zip(args));
            }
        }
        map
    }

    /// `new C(…)`: Feldinitialisierer und Konstruktorrumpf mit dem Basisanteil (R-7.6, R-9.13)
    fn new_object(&mut self, d: DefId, ctor: Option<Ctor>, args: &mut [Value]) -> R<ORef> {
        let targs = std::mem::take(&mut self.pending_targs);
        let lay = self.layout(d);
        let o = Rc::new(Obj { class: Some(d), slots: RefCell::new(vec![Value::Uninit; lay.len]), rc: Cell::new(0), alive: Cell::new(true), dying: Cell::new(false), lock: Cell::new(0), targs: RefCell::new(targs), index: Default::default(), cell: false });
        self.register(&o);
        match self.construct(&o, d, ctor, args) {
            Ok(()) => Ok(o),
            Err(e) => {
                o.alive.set(false);
                Err(e)
            }
        }
    }

    fn init_fields(&mut self, o: &ORef, c: DefId) -> R<()> {
        let file = self.p.defs[c].file;
        let lay = self.layout(o.class.unwrap());
        for m in self.members(c) {
            let ast::ClassMember::Field(f) = m else { continue };
            if f.is_static {
                continue;
            }
            let Some(i) = lay.index.get(&f.name.name).copied() else { continue };
            let v = match &f.init {
                Some(init) => {
                    let frame = Frame { scope_start: self.scopes.len(), env: Vec::new(), this: Some(Value::Obj(o.clone(), Form::Borrow)), class: Some(c), file, label: FrameLabel::Member(c, &f.name.name), locks: Vec::new(), mtargs: Vec::new() };
                    self.eval_initializer(frame, init)?
                }
                None => {
                    let fty = self.p.defs[c].fields.iter().find(|x| x.name == f.name.name).map(|x| x.ty.clone());
                    if fty.as_ref().is_some_and(is_nullable_ty) {
                        Value::Null
                    } else {
                        continue;
                    }
                }
            };
            o.slots.borrow_mut()[i] = v;
        }
        Ok(())
    }

    fn construct(&mut self, o: &ORef, c: DefId, ctor: Option<Ctor>, args: &mut [Value]) -> R<()> {
        let lay = self.layout(o.class.unwrap());
        let level = lay.levels.iter().position(|(x, _)| *x == c).unwrap_or(0);
        let decl = ctor.as_ref().and_then(|k| match self.member_at(k.ast) {
            Some(ast::ClassMember::Constructor(cd)) => Some(cd),
            _ => None,
        });
        let file = ctor.as_ref().map(|k| k.ast.0).unwrap_or(self.p.defs[c].file);
        self.enter_call(Frame { scope_start: self.scopes.len(), env: Vec::new(), this: Some(Value::Obj(o.clone(), Form::Borrow)), class: Some(c), file, label: FrameLabel::Member(c, "constructor"), locks: Vec::new(), mtargs: Vec::new() }, args)?;
        if let Some(k) = &ctor {
            for (pi, v) in k.params.iter().zip(args.iter_mut()) {
                self.declare(&pi.name, take_argument(v));
            }
        }
        let mut base_done = false;
        let mut r = self.init_fields(o, c);
        if r.is_ok() {
            r = match decl {
                Some(cd) => {
                    let pos = self.p.rt.base_pos.get(&(file, cd.span)).copied();
                    self.ctor_block(&cd.body, pos, |it| {
                        it.base_ctor(o, c, file, Some(cd))?;
                        base_done = true;
                        Ok(())
                    })
                }
                None => {
                    let base = self.base_ctor(o, c, file, None);
                    base_done = base.is_ok();
                    base
                }
            };
        }
        if let Some(k) = &ctor {
            for (pi, v) in k.params.iter().zip(args.iter_mut()) {
                if pi.mode == Mode::Mut && matches!(pi.ty.unformed(), Ty::Prim(_) | Ty::Param(_)) {
                    self.copy_back(&pi.name, v);
                }
            }
        }
        let left = self.leave(r);
        self.built(o, level, base_done, left)
    }

    /// Ende eines Konstruktors oder einer Kopierdeklaration. R-9.13: Bricht er ab, laufen die
    /// Destruktoren des fertigen Basisanteils. Die gesetzten Felder (V-14) gibt der Konstruktor der
    /// Klasse des Objekts frei, denn die der Unterklassen stehen vor dem Basisanteil fest und gehen zuerst.
    fn built(&mut self, o: &ORef, level: usize, base_done: bool, left: R<Value>) -> R<()> {
        let Err(e) = left else { return Ok(()) };
        let lay = self.layout(o.class.unwrap());
        let mut r = Err(e);
        if base_done {
            let mut d = Ok(());
            for i in (0..level).rev() {
                let x = self.run_destructor(o, lay.levels[i].0);
                d = self.after_drop(d, x);
            }
            r = self.after_drop(r, d);
        }
        if level + 1 == lay.levels.len() {
            // auch die Einträge einer von Map oder Set abgeleiteten Klasse; sie liegen hinter den Feldern
            let n = o.slots.borrow().len();
            let d = self.drop_fields(o, n);
            r = self.after_drop(r, d);
            o.dying.set(true);
        }
        r
    }

    /// Rumpf eines Konstruktors oder einer Kopierdeklaration. R-7.6: Nach `pos` Anweisungen entsteht der
    /// Basisanteil; dessen Argumente sehen die Variablen des Rumpfs nicht.
    fn ctor_block(&mut self, b: &'static ast::Block, pos: Option<usize>, base: impl FnOnce(&mut Self) -> R<()>) -> R<()> {
        let mut base = Some(base);
        self.with_scope(|it| {
            for i in 0..=b.stmts.len() {
                if pos == Some(i) {
                    if let Some(base) = base.take() {
                        let top = it.scopes.len() - 1;
                        let vars = std::mem::take(&mut it.scopes[top]);
                        let r = base(it);
                        it.scopes[top] = vars;
                        r?;
                    }
                }
                if let Some(s) = b.stmts.get(i) {
                    it.stmt(s)?;
                }
            }
            Ok(())
        })
    }

    /// Der Basisanteil von `o` in einem Konstruktor der Klasse `c`: mit den Argumenten von `: base(…)`,
    /// sonst der parameterlose Konstruktor
    fn base_ctor(&mut self, o: &ORef, c: DefId, file: usize, decl: Option<&'static ast::ConstructorDecl>) -> R<()> {
        let Some(b) = self.base_of(c) else { return Ok(()) };
        let base_args = decl.and_then(|cd| cd.base_args.as_ref().map(|a| (cd, a)));
        let mut buffer = ArgumentBuffer::new(base_args.map_or(0, |(_, args)| args.len()));
        let bargs = buffer.as_mut_slice();
        // Zwischenwerte der Argumente leben, bis der Basiskonstruktor zurückkehrt
        let mut base_temps: Vec<Value> = Vec::new();
        let bctor = match base_args {
            Some((cd, a)) => {
                let m = self.p.rt.base_ctors.get(&(file, cd.span)).cloned().flatten();
                let k = m.map(|m| Ctor { ast: m.ast, params: m.params });
                let params = k.as_ref().map(|k| k.params.clone()).unwrap_or_default();
                self.temps.push(Vec::new());
                let result = self.args(a, &params, bargs, true);
                if result.is_err() {
                    return self.end_temps(result);
                }
                base_temps = self.temps.pop().unwrap_or_default();
                k
            }
            None => self.default_ctor(b),
        };
        let base_back = std::mem::take(&mut self.pending_back);
        let base_held = if base_args.is_some() { std::mem::take(&mut self.pending_held) } else { Vec::new() };
        let waiting = if base_args.is_some() { std::mem::take(&mut self.pending_wait) } else { Waiting::new() };
        let built = self.construct(o, b, bctor, bargs);
        Self::release_all(&base_held);
        self.write_back(base_back, bargs);
        self.temps.push(base_temps);
        if built.is_err() {
            self.take_back(&waiting, bargs);
        }
        self.end_temps(built)
    }

    /// Kopierdeklaration der Klasse `c` für das neue Objekt `n` mit dem Original `src` (R-7.10): Ablauf wie
    /// bei einem Konstruktor, statt des Basiskonstruktors läuft `copy` der Basisklasse.
    fn copy_body(&mut self, n: &ORef, c: DefId, src: &Value) -> R<()> {
        let body = self.members(c).iter().find_map(|m| match m {
            ast::ClassMember::Copy(param, b, span) => Some((param, b, *span)),
            _ => None,
        });
        let Some((param, b, span)) = body else { return Ok(()) };
        let lay = self.layout(n.class.unwrap());
        let level = lay.levels.iter().position(|(x, _)| *x == c).unwrap_or(0);
        let file = self.p.defs[c].file;
        self.enter(Frame { scope_start: self.scopes.len(), env: Vec::new(), this: Some(Value::Obj(n.clone(), Form::Borrow)), class: Some(c), file, label: FrameLabel::Member(c, "copy"), locks: Vec::new(), mtargs: Vec::new() })?;
        self.declare(&param.name.name, src.view());
        let mut base_done = false;
        let mut r = self.init_fields(n, c);
        if r.is_ok() {
            let pos = self.p.rt.base_pos.get(&(file, span)).copied();
            r = self.ctor_block(b, pos, |it| {
                if let Some(base) = it.base_of(c) {
                    it.copy_body(n, base, src)?;
                    base_done = true;
                }
                Ok(())
            });
        }
        let left = self.leave(r);
        self.built(n, level, base_done, left)
    }

    fn default_ctor(&self, d: DefId) -> Option<Ctor> {
        self.p.defs[d].ctors.iter().find(|c| c.params.is_empty()).map(|c| Ctor { ast: c.ast, params: c.params.clone() })
    }

    // ------------------------------------------------------------ Aufrufe

    /// Argumente nach den Parametern: `own` und shared-Ziele übernehmen, sonst leihen. Ein geliehenes
    /// Argument sperrt sein Objekt, sobald sein Wert feststeht (R-5.17); die Sperren stehen danach in
    /// `pending_held`. `whole`: Auch ein Argument ohne Bereich sperrt (nicht bei eingebauten Methoden,
    /// die nichts zurückrufen, siehe `calls_back`).
    fn args(&mut self, args: &'static [ast::Arg], params: &[PInfo], out: &mut [Value], whole: bool) -> R<()> {
        let mut held = Vec::new();
        // own- und shared-/weak-Parameter übernehmen den Wert, auch aus `a ?? b`, `c ? a : b`, `(a)`
        let takes = |i: usize| params.get(i).is_some_and(|p| p.mode == Mode::Own || is_shared_ty(&p.ty) || is_weak_ty(&p.ty));
        let prim = |i: usize| params.get(i).map(|p| &p.ty).filter(|t| prim_of(t).is_some());
        let r = self.args_held(args, takes, prim, out, &mut held, whole);
        if r.is_err() {
            Self::release_all(&held);
            held.clear();
        }
        self.pending_held = held;
        r
    }

    /// Leiht das Argument `e` für den Aufruf (sonst übernimmt der Parameter den Wert)? Eine Slice
    /// ist auch für einen Parameter `own Slice<T>` eine Leihe.
    fn lends(&self, e: &ast::Expr, takes: bool) -> bool {
        let info = self.expr_info(e);
        info.ty().is_some_and(Ty::is_slice) || !(takes || info.consumes() || info.ty().is_some_and(|t| matches!(t.core(), Ty::Prim(_))))
    }

    /// Wertet die Argumente nach `out` aus. `takes`: Der Parameter übernimmt den Wert; `prim`: sein
    /// Typ, wenn es ein Grundtyp ist. Die Orte der mut-Argumente stehen danach in `pending_back`, die
    /// eigenen Werte, die auf die Übergabe warten, in `pending_wait`.
    fn args_held<'t>(&mut self, args: &'static [ast::Arg], takes: impl Fn(usize) -> bool, prim: impl Fn(usize) -> Option<&'t Ty>, out: &mut [Value], held: &mut Held, whole: bool) -> R<()> {
        let mut back: Vec<(usize, Slot)> = Vec::new();
        let mut waiting = Waiting::new();
        for (i, a) in args.iter().enumerate() {
            match self.argument(args, i, !a.borrow_mut && takes(i), prim(i), &mut back, held, whole) {
                Ok(v) => {
                    self.wait(i, &v, &mut waiting);
                    out[i] = v;
                }
                Err(e) => {
                    self.take_back(&waiting, out);
                    return Err(e);
                }
            }
        }
        self.pending_back = back;
        self.pending_wait = waiting;
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    fn argument(&mut self, args: &'static [ast::Arg], i: usize, takes: bool, prim: Option<&Ty>, back: &mut Vec<(usize, Slot)>, held: &mut Held, whole: bool) -> R<Value> {
        let a = &args[i];
        let info = self.expr_info(&a.expr);
        let (hold, from) = self.begin_arg(args, i, takes, whole);
        let v = if let Some(v) = self.mut_arg(a, i, back)? {
            v
        } else if takes || info.consumes() {
            self.eval_store(&a.expr)?
        } else {
            let v = self.eval(&a.expr)?;
            let v = self.temp(v);
            match info.store() {
                Some(t) => self.convert(v, t)?,
                None => v,
            }
        };
        let v = match prim {
            Some(t) if !a.borrow_mut => self.convert(v, t)?,
            _ => v,
        };
        if let Some(whole) = hold {
            self.hold_arg(a, whole, from, held)?;
        }
        Ok(v)
    }

    /// Das i-te Argument, wenn der Aufruf es über einen veränderbaren Borrow ersetzen oder in seine
    /// Elemente schreiben kann (R-8.19, R-4.49); `None`: ein Objekt oder kein `mut`. Ein Grundwert geht
    /// als Wert hinein und nach dem Aufruf an seinen Ort zurück (`back`); jeder andere kopierbare Wert
    /// und jedes Tupel ist wie bei `ref mut` ein Ort.
    fn mut_arg(&mut self, a: &'static ast::Arg, i: usize, back: &mut Vec<(usize, Slot)>) -> R<Option<Value>> {
        if !a.borrow_mut {
            return Ok(None);
        }
        let t = &*self.lent_ty(&a.expr, self.target_ty(&a.expr));
        if matches!(self.runtime_ty(t).unformed(), Ty::Prim(_)) {
            let s = self.target_slot(&a.expr)?;
            let v = s.read(Value::view);
            back.push((i, s));
            return Ok(Some(v));
        }
        if !self.may_bind_place(t) {
            return Ok(None);
        }
        let v = self.place_value(&a.expr, t)?;
        // M63: ein geteiltes Tupel für mut (T₁, …): der Ort seines Platzes
        Ok(Some(if v.cell().is_some() { self.open_place(v, t, true) } else { v }))
    }

    /// Beginnt das i-te Argument: Sperrt es etwas (`hold_arg`), und wenn ja, auch ohne Bereich?
    #[inline]
    fn begin_arg(&mut self, args: &'static [ast::Arg], i: usize, takes: bool, whole: bool) -> (Option<bool>, usize) {
        let a = &args[i];
        let e = &a.expr;
        let from = self.path_refs.len();
        // ein mut-Argument mit kopierbarem Typ leiht seinen Ort bis zum Ende des Aufrufs (R-8.19)
        if !self.has_hold(e) || !(a.borrow_mut || self.lends(e, takes)) {
            return (None, from);
        }
        let whole = whole || self.late_call(args, i + 1);
        if !whole && !has_range(e) {
            return (None, from);
        }
        if a.borrow_mut && self.replaceable(&self.lent_ty(e, self.target_ty(e))) {
            self.begin_lent(e);
        } else {
            self.begin_refs(e);
        }
        (Some(whole), from)
    }

    /// Sperrt, was ein ausgewertetes Argument leiht.
    fn hold_arg(&mut self, a: &'static ast::Arg, whole: bool, from: usize, held: &mut Held) -> R<()> {
        let refs = self.take_refs(from);
        let roots = held.len();
        // mut shared K leiht die Variable selbst, nicht das Objekt, auf das sie verweist
        let mut x = &a.expr;
        while let E::Paren(y) = &x.kind {
            x = y;
        }
        let whole = whole && !(a.borrow_mut && matches!(x.kind, E::Name(_)) && self.replaceable(&self.lent_ty(&a.expr, self.target_ty(&a.expr))));
        self.hold_ranges(&a.expr, whole, a.borrow_mut, held)?;
        self.hold_refs(&refs, &a.expr, a.borrow_mut, held, roots)
    }

    /// R-8.19: Endwerte der mut-Argumente mit Grundtyp an ihre Orte schreiben (auf jedem Weg
    /// aus dem Aufruf).
    fn write_back(&mut self, back: Vec<(usize, Slot)>, vals: &[Value]) {
        for (i, s) in back {
            match vals.get(i) {
                None | Some(Value::Void | Value::Moved | Value::Uninit) => {}
                Some(v) => {
                    self.set(&s, v.clone());
                }
            }
        }
    }

    /// R-8.19: Endwert eines mut-Parameters mit Grundtyp ins Argumentfeld zurücklegen.
    fn copy_back(&mut self, name: &str, arg: &mut Value) {
        if let Some(c) = self.lookup(name) {
            let v = c.borrow().clone();
            if prim_of_value(&v).is_some() {
                *arg = v;
            }
        }
    }

    fn call(&mut self, e: &'static ast::Expr, callee: &'static ast::Expr, args: &'static [ast::Arg]) -> R<Value> {
        let key = self.key(e);
        let Some(info) = self.p.rt.expression(key).call() else {
            // direkt aufgerufenes Lambda
            return self.call_value(callee, args);
        };
        match &info.target {
            Target::Builtin(name) => self.builtin(name, args),
            Target::FuncValue => self.call_value(callee, args),
            Target::Variant(d, i) => {
                let vs = self.parts(args.len(), |it, i| it.eval_store(&args[i].expr))?;
                Ok(Value::Enum(*d, *i, vs))
            }
            Target::Lock => {
                let E::Member { object, safe, .. } = &callee.kind else { return Err(self.internal("lock")) };
                let w = self.eval(object)?;
                if *safe && w.is_null() {
                    return Ok(Value::Null);
                }
                Ok(match w {
                    Value::Obj(o, _) if o.alive.get() && o.rc.get() > 0 => {
                        o.rc.set(o.rc.get() + 1);
                        Value::Obj(o, Form::Shared)
                    }
                    // M63 (F-23): Über weak T mit einem kopierbaren Typargument hält der Verweis
                    // eine Kopie des Werts, und lock() liefert sie immer
                    v @ (Value::Tuple(_) | Value::Enum(..)) => self.own_copy(v),
                    v if prim_of_value(&v).is_some() => v,
                    _ => Value::Null,
                })
            }
            Target::BuiltinMethod(name) => {
                let E::Member { object, safe, .. } = &callee.kind else { return Err(self.internal("built-in method")) };
                let text = self.expr_info(object).ty().is_some_and(|t| prim_of(t).is_some());
                if !text && self.has_hold(object) {
                    return self.held_builtin(object, *safe, name, args, &info.params);
                }
                let recv = self.eval(object)?;
                if *safe && recv.is_null() {
                    return Ok(Value::Null);
                }
                let recv = self.temp(recv);
                let mut buffer = ArgumentBuffer::new(args.len());
                let vals = buffer.as_mut_slice();
                self.args(args, &info.params, vals, !text && self.calls_back(name, object))?;
                let held = std::mem::take(&mut self.pending_held);
                let waiting = std::mem::take(&mut self.pending_wait);
                self.compare_elements(name, object);
                let r = self.builtin_method(&recv, name, vals);
                let r = self.end_args(&info.params, vals, r);
                Self::release_all(&held);
                if r.is_err() {
                    self.take_back(&waiting, vals);
                }
                r
            }
            Target::BuiltinStatic(p, name) => {
                let mut buffer = ArgumentBuffer::new(args.len());
                let vals = buffer.as_mut_slice();
                self.args(args, &info.params, vals, false)?;
                let held = std::mem::take(&mut self.pending_held);
                let r = self.builtin_static(*p, name, vals);
                Self::release_all(&held);
                r
            }
            Target::Method(m) | Target::Exact(m) => {
                let virtual_site = matches!(&info.target, Target::Method(_)).then_some(key);
                let from = self.path_refs.len();
                let recv = if m.is_static {
                    None
                } else {
                    match &callee.kind {
                        E::Member { object, safe, .. } if !matches!(object.kind, E::Base) => {
                            if self.has_hold(object) {
                                self.begin_refs(object);
                            }
                            let r = self.eval(object)?;
                            if *safe && r.is_null() {
                                self.path_refs.truncate(from);
                                return Ok(Value::Null);
                            }
                            Some(self.temp(r))
                        }
                        _ => self.frames.last().and_then(|f| f.this.clone()),
                    }
                };
                // V-1: Empfänger und geliehene Argumente mit shared-Wurzel sind während des Aufrufs gesperrt.
                let mut held: Held = Vec::new();
                let object = match &callee.kind {
                    E::Member { object, .. } if self.has_hold(object) => Some(object),
                    _ => None,
                };
                if let Some(object) = object {
                    if let Some(o) = self.shared_root(object) {
                        self.acquire(&o, m.mut_this).map_err(|f| self.at(f, object))?;
                        held.push((o, m.mut_this));
                    } else if self.may_hold(object, true) {
                        if let Err(x) = self.hold_ranges(object, true, m.mut_this, &mut held) {
                            Self::release_all(&held);
                            return Err(x);
                        }
                    }
                    if self.path_refs.len() > from {
                        let refs = self.take_refs(from);
                        if let Err(x) = self.hold_refs(&refs, object, m.mut_this, &mut held, 0) {
                            Self::release_all(&held);
                            return Err(x);
                        }
                    }
                }
                let r = self.locked_call(args, m, recv, virtual_site, &mut held);
                Self::release_all(&held);
                r
            }
            Target::Ctor(..) | Target::NewParam(_) | Target::StaticField(..) => Err(self.internal("call target")),
        }
    }

    /// Eingebaute Methode eines Vektors, Arrays oder Bereichs, der über einen shared-Verweis
    /// geliehen ist: Er ist gesperrt, solange Argumente oder die Methode selbst (Vergleiche,
    /// Lambdas) etwas aufrufen können.
    #[inline(never)]
    fn held_builtin(&mut self, object: &'static ast::Expr, safe: bool, name: &str, args: &'static [ast::Arg], params: &[PInfo]) -> R<Value> {
        let changes = changes_vector(name);
        let late = self.late_call(args, 0);
        let calls = self.calls_back(name, object);
        let hold = late || calls;
        let from = if hold || changes { self.begin_refs(object) } else { self.path_refs.len() };
        let recv = self.eval(object)?;
        let refs = self.take_refs(from);
        if safe && recv.is_null() {
            return Ok(Value::Null);
        }
        let recv = self.temp(recv);
        let mut buffer = ArgumentBuffer::new(args.len());
        let vals = buffer.as_mut_slice();
        let mut held = Vec::new();
        let mut r = Ok(());
        if hold && (late || !changes) {
            r = self.hold_ranges(object, true, false, &mut held);
            if r.is_ok() {
                r = self.hold_refs(&refs, object, false, &mut held, 0);
            }
        }
        let mut waiting = Waiting::new();
        let r = r.and_then(|_| self.args(args, params, vals, calls)).and_then(|_| {
            waiting = std::mem::take(&mut self.pending_wait);
            if changes {
                // V-1: Auch eine eingebaute Methode, die den Vektor ändert, verlangt ein freies
                // Objekt; sort und sortBy rufen Vergleiche auf und sperren es dabei
                Self::release_all(&held);
                held.clear();
                held.append(&mut self.pending_held);
                if calls {
                    let roots = held.len();
                    self.hold_ranges(object, true, true, &mut held)?;
                    self.hold_refs(&refs, object, true, &mut held, roots)?;
                } else {
                    self.check_place(object, true)?;
                    self.check_refs(&refs, object)?;
                }
            }
            held.append(&mut self.pending_held);
            self.compare_elements(name, object);
            let r = self.builtin_method(&recv, name, vals);
            self.end_args(params, vals, r)
        });
        Self::release_all(&held);
        if r.is_err() {
            self.take_back(&waiting, vals);
        }
        r
    }

    /// Ende einer Methode ohne Rumpf in Cres: Ein Parameter `T x` mit `T = shared P` hält einen
    /// eigenen Verweis und gibt ihn frei wie der Parameter einer Methode des Programms (R-5.26). Was
    /// die Methode behält (`own T x`), hat sie schon herausgenommen. `params` sind die der
    /// Aufrufstelle, mit eingesetzten Typargumenten: Nach ihnen sind die Argumente ausgewertet.
    fn end_args<T>(&mut self, params: &[PInfo], args: &mut [Value], mut r: R<T>) -> R<T> {
        for (p, v) in params.iter().zip(args.iter_mut()).rev() {
            if p.mode == Mode::Read && (is_shared_ty(&p.ty) || is_weak_ty(&p.ty)) {
                let d = self.drop_value(take_argument(v));
                r = self.after_drop(r, d);
            }
        }
        r
    }

    /// Ruft die eingebaute Methode Vergleiche der Elemente oder ein Lambda auf? Grundwerte
    /// vergleicht die Laufzeit selbst.
    fn calls_back(&self, name: &str, object: &ast::Expr) -> bool {
        match name {
            "partitionPoint" | "sortBy" => true,
            "sort" | "contains" | "indexOf" | "lastIndexOf" => {
                !self.expr_info(object).ty().is_some_and(|t| matches!(t.core(), Ty::Vector(x) | Ty::Array(x, _) | Ty::Slice(x) if prim_of(x).is_some()))
            }
            _ => false,
        }
    }

    fn locked_call(
        &mut self,
        args: &'static [ast::Arg],
        m: &MethodInfo,
        recv: Option<Value>,
        virtual_site: Option<Key>,
        held: &mut Held,
    ) -> R<Value> {
        let mut buffer = ArgumentBuffer::new(args.len());
        let vals = buffer.as_mut_slice();
        self.args(args, &m.params, vals, true)?;
        held.append(&mut self.pending_held);
        let back = std::mem::take(&mut self.pending_back);
        let waiting = std::mem::take(&mut self.pending_wait);
        let target = match (&recv, virtual_site) {
            (Some(Value::Obj(o, _)), Some(site)) => self.dispatch(site, o, m),
            (Some(Value::Obj(o, _)), None) => {
                // M::m(): Importiert die Klasse M mehrfach, meint der Aufruf eine der Fassungen
                let several = o.class.is_some_and(|d| m.owner != usize::MAX && self.p.defs[m.owner].kind == DefKind::Mixin && self.instances(d, m.owner).len() > 1);
                if several {
                    let map = self.tmap();
                    self.via_args = self.mixin_args(m, &map);
                }
                None
            }
            _ => None,
        };
        // equals, compareTo und hash über einen Typparameter
        let lent = if self.order_mixins.contains(&Some(m.owner)) { self.lend(recv.iter().chain(vals.iter())) } else { Held::new() };
        let r = self.call_method(target.as_deref().unwrap_or(m), recv.map(|r| r.view()), vals);
        Self::release_all(&lent);
        self.write_back(back, vals);
        // Eine Methode mit Rumpf hat ihre Parameter schon herausgenommen
        let r = self.end_args(&m.params, vals, r);
        if r.is_err() {
            self.take_back(&waiting, vals);
        }
        r
    }

    /// Fassung der Methode in der Klasse des Objekts (virtueller Aufruf, R-7.13, R-7.22): die, die
    /// auch die Prüfung bestimmt (`Program::impl_of`).
    fn dispatch(&mut self, site: Key, o: &ORef, m: &MethodInfo) -> Option<Rc<MethodInfo>> {
        let d = o.class?;
        let pick = match self.virtual_methods.get(&(site, d)) {
            Some(p) => p.clone(),
            None => {
                let all = self.instances(d, m.owner);
                let p = if all.len() > 1 { Pick::Several } else { Pick::One(all.first().and_then(|i| self.version(d, i, m)).map(Rc::new)) };
                self.virtual_methods.insert((site, d), p.clone());
                p
            }
        };
        if let Pick::One(target) = pick {
            return target;
        }
        let of = self.p.subst_map(d, &o.targs.borrow());
        let want = m.via.as_ref().map(|t| t.subst(&self.tmap()));
        let all = self.instances(d, m.owner);
        let inst = all.iter().find(|i| want.as_ref().is_some_and(|w| i.subst(&of) == *w)).or(all.first())?;
        let target = self.version(d, inst, m)?;
        if self.p.defs[target.owner].kind == DefKind::Mixin {
            self.via_args = self.mixin_args(&target, &of);
        }
        Some(Rc::new(target))
    }

    fn version(&self, d: DefId, inst: &Ty, m: &MethodInfo) -> Option<MethodInfo> {
        let (via, member) = self.p.impl_of(d, inst, m.ast.2)?;
        let mut target = self.p.method_at(&via, member)?;
        // Die statischen Typargumente des Aufrufs gelten auch für den gewählten Rumpf.
        if target.targs.is_empty() && target.tparams.len() == m.targs.len() {
            target.targs.clone_from(&m.targs);
        }
        Some(target)
    }

    /// Obertypen der Klasse `d` mit der Definition `owner`; mehrere nur bei einem Mixin, das sie
    /// mit verschiedenen Typargumenten importiert (R-7.20)
    fn instances(&mut self, d: DefId, owner: DefId) -> Rc<Vec<Ty>> {
        if owner == usize::MAX {
            return Rc::new(Vec::new());
        }
        self.instances.entry((d, owner)).or_insert_with(|| Rc::new(self.p.instances_of(d, owner))).clone()
    }

    /// Typ-Parameter des Mixins von `m` mit den Typargumenten, über die der Aufruf es erreicht
    fn mixin_args(&self, m: &MethodInfo, map: &HashMap<usize, Ty>) -> Vec<(usize, Ty)> {
        match m.via.as_ref().map(|t| t.subst(map)) {
            Some(Ty::Named(d, args)) => self.p.defs[d].tparams.iter().copied().zip(args).collect(),
            _ => Vec::new(),
        }
    }

    fn call_method(&mut self, m: &MethodInfo, this: Option<Value>, args: &mut [Value]) -> R<Value> {
        if m.owner != usize::MAX && self.p.defs[m.owner].is_extern_class() {
            return self.call_c(m, args);
        }
        // M63: equals, compareTo und hash an einem geteilten Wert gelten seinem Inhalt (R-4.50)
        let via = std::mem::take(&mut self.via_args);
        let this = this.map(Value::opened);
        if let Some(v) = this.as_ref().filter(|v| prim_of_value(v).is_some() || matches!(v, Value::Tuple(_) | Value::Enum(..))) {
            if matches!(v, Value::Tuple(_)) && self.several_cmp() {
                self.cmp_ty = match &m.via {
                    Some(Ty::Named(_, args)) => args.first().map(|t| self.runtime_ty(t).into_owned()),
                    _ => None,
                };
            }
            if let Some(r) = self.prim_mixin(&m.name, v, args) {
                return r;
            }
        }
        let Some(ast::ClassMember::Method(md)) = self.member_at(m.ast) else {
            return Err(self.internal(format!("method {} without a body", m.name)));
        };
        if let Some(n) = self.native_name(m, md) {
            return self.native(&n, m, this, args);
        }
        let Some(body) = &md.body else { return Err(self.internal(format!("method {} without a body", m.name))) };
        // Typargumente einer generischen Methode, gesehen vom Aufrufer (R-7.26)
        // M63: Eine statische Methode einer generischen Klasse kennt auch deren Typargumente: vom
        // Aufruf C<A>::m() (sie stehen dann bei denen der Methode) oder, bei einem Aufruf aus der
        // Klasse selbst, aus dem Rahmen des Aufrufers
        let class_params: &[usize] = if m.is_static && m.owner != usize::MAX { &self.p.defs[m.owner].tparams } else { &[] };
        let mtargs = if (m.targs.is_empty() || m.tparams.is_empty()) && class_params.is_empty() {
            via
        } else {
            let outer = self.tmap();
            let mut own: Vec<(usize, Ty)> = if m.targs.is_empty() { Vec::new() } else { m.tparams.iter().zip(&m.targs).map(|(p, t)| (*p, t.subst(&outer))).collect() };
            for p in class_params {
                if !own.iter().any(|(q, _)| q == p) {
                    if let Some(t) = outer.get(p) {
                        own.push((*p, t.clone()));
                    }
                }
            }
            own.extend(via);
            own
        };
        self.enter_call(Frame { scope_start: self.scopes.len(), env: Vec::new(), this, class: Some(m.owner).filter(|o| *o != usize::MAX), file: m.ast.0, label: FrameLabel::Member(m.owner, &md.name.name), locks: Vec::new(), mtargs }, args)?;
        for (p, v) in m.params.iter().zip(args.iter_mut()) {
            self.declare(&p.name, take_argument(v));
        }
        let r = self.block(body);
        for (p, v) in m.params.iter().zip(args.iter_mut()) {
            if p.mode == Mode::Mut && matches!(p.ty.unformed(), Ty::Prim(_) | Ty::Param(_)) {
                self.copy_back(&p.name, v);
            }
        }
        // M63: Ein Ergebnistyp shared T oder weak T nimmt die Typargumente dieses Rahmens an,
        // bevor er verlassen ist (danach gelten die des Aufrufers)
        let ret = match &m.ret {
            Ret::Val(t) if (is_shared_ty(t) || is_weak_ty(t)) && t.mentions_param() => Some(self.runtime_ty(t).into_owned()),
            Ret::Ref(t, _) if matches!(&r, Err(Flow::Return(v)) if v.cell().is_some()) => Some(self.runtime_ty(t).into_owned()),
            _ => None,
        };
        let v = self.leave(r)?;
        match &m.ret {
            Ret::Val(t) => self.convert(v, ret.as_ref().unwrap_or(t)),
            // M63: Ergebnis ref T oder ref mut T aus einem geteilten Wert: die Sicht auf seinen Platz
            Ret::Ref(t, mutable) if v.cell().is_some() => Ok(self.open_place(v, ret.as_ref().unwrap_or(t), *mutable)),
            _ => Ok(v),
        }
    }

    fn lambda(&mut self, e: &'static ast::Expr, own: bool, params: &'static [ast::Param], body: &'static ast::LambdaBody) -> R<Value> {
        let ps: Vec<(String, Mode)> = params
            .iter()
            .map(|p| (p.name.name.clone(), if p.mutable { Mode::Mut } else if p.ty.ownership == Some(ast::Ownership::Own) { Mode::Own } else { Mode::Read }))
            .collect();
        let (class, file, this) = {
            let f = self.frames.last().unwrap();
            (f.class, f.file, f.this.clone())
        };
        let env: Vec<(String, Cellv)> = if own {
            // R-10.8: Erfassung per Wert, own-Werte werden verschoben
            let names = self.expr_info(e).captures();
            // M63: je Erfassung, ob sie verschiebt; sonst hält das Lambda eine Kopie (R-5.26)
            let moves = self.expr_info(e).capture_moves();
            let mut env = Vec::new();
            for (i, n) in names.iter().enumerate() {
                let Some(c) = self.lookup(n) else { continue };
                let cur = c.borrow().clone();
                let v = match cur {
                    Value::Tuple(_) | Value::Enum(..) if !moves.get(i).copied().unwrap_or(false) => self.own_copy(cur),
                    Value::Tuple(_) | Value::Enum(..) if self.plain_value(&cur) => cur,
                    Value::Obj(_, Form::Own) | Value::Tuple(_) | Value::Enum(..) => c.replace(Value::Moved),
                    Value::Func(ref g) if g.own => c.replace(Value::Moved),
                    Value::Place(p) => {
                        let v = p.read(Value::view);
                        self.own_copy(v)
                    }
                    other => self.own_copy(other),
                };
                env.push((n.clone(), Rc::new(RefCell::new(v))));
            }
            env
        } else {
            let f = self.frames.last().unwrap();
            let mut env = f.env.clone();
            for s in &self.scopes[f.scope_start..] {
                env.extend(s.iter().cloned());
            }
            env
        };
        // M63: Ein own-Lambda hat kein this (R-10.10); die Typargumente der Klasse nimmt es bei der
        // Erfassung mit, damit shared T und weak T in seinem Rumpf das Typargument kennen
        let mtargs = if own && self.frames.last().is_some_and(|f| f.this.is_some()) {
            self.tmap().into_iter().collect()
        } else {
            self.frames.last().map(|f| f.mtargs.clone()).unwrap_or_default()
        };
        let ret = match self.expr_info(e).ty() {
            Some(Ty::Func(_, r)) => Some(&**r),
            _ => None,
        };
        Ok(Value::Func(Rc::new(Closure { own, params: ps, ret, body, file, class, env, this: if own { None } else { this }, mtargs })))
    }

    /// Aufruf eines Funktionswerts (R-10.17). Liegt er in einem geteilten Objekt, ist es wie bei einem
    /// Empfänger bis zum Ende des Aufrufs lesend gesperrt (R-5.10): Weder ein Argument noch die
    /// Funktion selbst kann ihn dann ersetzen. In `x?.f(…)`, `x?.0(…)` und `x?.fs[i](…)` entfällt der
    /// Aufruf mit seinen Argumenten, wenn x null ist (R-6.16).
    fn call_value(&mut self, callee: &'static ast::Expr, args: &'static [ast::Arg]) -> R<Value> {
        let holds = self.has_hold(callee);
        let from = if holds { self.begin_refs(callee) } else { self.path_refs.len() };
        let f = self.eval(callee)?;
        if f.is_null() && matches!(callee.kind, E::Member { safe: true, .. } | E::Index { cont: true, .. }) {
            self.path_refs.truncate(from);
            return Ok(Value::Null);
        }
        // Ein Zwischenwert lebt wie jeder andere bis zum Ende der Anweisung (R-12.11).
        // M63: Ein geteilter Funktionswert wird durch seine Zelle aufgerufen
        let Value::Func(c) = self.temp(f).opened() else { return Err(self.internal("call of a value that is not a function")) };
        let mut buffer = ArgumentBuffer::new(args.len());
        let vals = buffer.as_mut_slice();
        let mut held = Vec::new();
        let r = if holds { self.hold_path(callee, from, &mut held) } else { Ok(()) };
        let r = r.and_then(|_| self.call_value_held(callee, &c, args, vals, &mut held));
        Self::release_all(&held);
        r
    }

    fn call_value_held(&mut self, callee: &'static ast::Expr, c: &Rc<Closure>, args: &'static [ast::Arg], vals: &mut [Value], held: &mut Held) -> R<Value> {
        // wie in `args` (R-10.17): own-, shared- und weak-Parameter übernehmen den Wert
        let ps: &[ty::FParam] = match self.expr_info(callee).ty().map(|t| t.unformed().core()) {
            Some(Ty::Func(ps, _)) => ps,
            _ => &[],
        };
        let takes = |i: usize| c.params.get(i).is_some_and(|(_, m)| *m == Mode::Own) || ps.get(i).is_some_and(|p| is_shared_ty(&p.ty) || is_weak_ty(&p.ty));
        self.args_held(args, takes, |_| None, vals, held, true)?;
        let back = std::mem::take(&mut self.pending_back);
        let waiting = std::mem::take(&mut self.pending_wait);
        let r = self.call_closure(c, vals);
        self.write_back(back, vals);
        if r.is_err() {
            self.take_back(&waiting, vals);
        }
        r
    }

    fn call_closure(&mut self, c: &Rc<Closure>, vals: &mut [Value]) -> R<Value> {
        self.enter_call(Frame { scope_start: self.scopes.len(), env: c.env.clone(), this: c.this.clone(), class: c.class, file: c.file, label: FrameLabel::Bare("Lambda"), locks: Vec::new(), mtargs: c.mtargs.clone() }, vals)?;
        for ((n, _), v) in c.params.iter().zip(vals.iter_mut()) {
            self.declare(n, take_argument(v));
        }
        let r = match c.body {
            // wie der Rumpf { return x; } (R-10.5)
            ast::LambdaBody::Expr(x) => self.return_value(x),
            ast::LambdaBody::Block(b) => self.block(b),
        };
        for ((n, m), v) in c.params.iter().zip(vals.iter_mut()) {
            if *m == Mode::Mut {
                self.copy_back(n, v);
            }
        }
        // wie bei einer Methode: Das Ergebnis nimmt den Ergebnistyp an, auch einen abgeleiteten
        // M63: mit den Typargumenten dieses Rahmens, bevor er verlassen ist
        let ret = match c.ret {
            Some(t) if (is_shared_ty(t) || is_weak_ty(t)) && t.mentions_param() => Some(self.runtime_ty(t).into_owned()),
            _ => None,
        };
        let v = self.leave(r)?;
        match c.ret {
            Some(t) => self.convert(v, ret.as_ref().unwrap_or(t)),
            None => Ok(v),
        }
    }

    // ------------------------------------------------------------ Eingebautes

    fn builtin(&mut self, name: &str, args: &'static [ast::Arg]) -> R<Value> {
        match name {
            "print" => {
                let v = self.eval(&args[0].expr)?;
                self.output(&format!("{}\n", to_text(&v)))?;
                Ok(Value::Void)
            }
            "assert" => {
                if !self.eval(&args[0].expr)?.as_bool() {
                    let msg = self.eval(&args[1].expr)?;
                    return Err(self.fatal("AssertError", to_text(&msg)));
                }
                Ok(Value::Void)
            }
            "fail" => {
                let msg = self.eval(&args[0].expr)?;
                Err(self.fatal("FailError", to_text(&msg)))
            }
            "take" => {
                let s = self.target_slot(&args[0].expr)?;
                Ok(self.set(&s, Value::Null))
            }
            "replace" => self.replace(&args[0].expr, &args[1].expr),
            "same" => {
                // M63: Ein Ergebnis eines Aufrufs (same(f(t), u)) ist ein gezählter Zwischenwert und
                // endet mit der Anweisung; same öffnet eine Zelle nie (Identität, R-4.50)
                let mut held = Vec::new();
                let r = self.operands(&args[0].expr, &args[1].expr, false, &mut held);
                Self::release_all(&held);
                let (a, b) = r?;
                Ok(Value::Bool(matches!((a.obj(), b.obj()), (Some(x), Some(y)) if Rc::ptr_eq(x, y))))
            }
            _ => Err(self.internal(format!("built-in function {name}"))),
        }
    }

    fn builtin_method(&mut self, recv: &Value, name: &str, args: &mut [Value]) -> R<Value> {
        // M63: Eine Zelle ist kein Vektor; eine Methode an einem geteilten Wert gilt seinem Inhalt
        if recv.cell().is_some() {
            let inner = recv.clone().opened();
            return self.builtin_method(&inner, name, args);
        }
        // M37 (R-13.106): isEmpty und lastIndexOf an einem Bereich
        if let Value::Slice(o, start, end) = recv {
            if name == "isEmpty" {
                return Ok(Value::Bool(end <= start));
            }
            if name == "lastIndexOf" {
                let elems: Vec<Value> = o.slots.borrow()[*start..*end].iter().map(Value::view).collect();
                for (i, x) in elems.iter().enumerate().rev() {
                    if self.equal(x, &args[0])? {
                        return Ok(Value::I64(i as i64));
                    }
                }
                return Ok(Value::Null);
            }
        }
        if name == "partitionPoint" {
            let (items, start, end) = match recv {
                Value::Obj(o, _) => (o, 0, o.slots.borrow().len()),
                Value::Slice(o, start, end) => (o, *start, *end),
                _ => return Err(self.internal("partitionPoint requires a vector or slice")),
            };
            let Some(Value::Func(predicate)) = args.first() else { return Err(self.internal("missing predicate")) };
            let (mut lo, mut hi) = (start, end);
            while lo < hi {
                let mid = lo + (hi - lo) / 2;
                let item = items.slots.borrow().get(mid).map(Value::view)
                    .ok_or_else(|| self.fatal("IndexError", "Invalid range for partitionPoint"))?;
                if self.call_closure(predicate, &mut [item])?.as_bool() {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            return Ok(Value::I64((lo - start) as i64));
        }
        let s = |x: String| Value::Str(Rc::from(x.as_str()));
        if let Value::Str(st) = recv {
            let arg_str = |i: usize| args.get(i).and_then(|a| a.as_str().map(str::to_string)).unwrap_or_default();
            return Ok(match name {
                "toString" => recv.clone(),
                "trim" => s(st.trim().to_string()),
                "toUpper" => s(st.to_uppercase()),
                "toLower" => s(st.to_lowercase()),
                // M36 (R-13.98)
                "trimStart" => s(st.trim_start().to_string()),
                "trimEnd" => s(st.trim_end().to_string()),
                "isEmpty" => Value::Bool(st.is_empty()),
                "chars" => {
                    let cs: Vec<Value> = st.chars().map(Value::Char).collect();
                    Value::Obj(self.new_vec(cs), Form::Own)
                }
                "equalsIgnoreCase" | "compareIgnoreCase" => {
                    // Zeichen für Zeichen nach char.toLower() (R-13.12), ohne Sprachregeln
                    let other = arg_str(0);
                    let ord = st.chars().map(simple_lower).cmp(other.chars().map(simple_lower));
                    if name == "equalsIgnoreCase" {
                        Value::Bool(ord == std::cmp::Ordering::Equal)
                    } else {
                        Value::I32(ord as i32)
                    }
                }
                "lastIndexOf" => {
                    // letzter Treffer, der an oder vor der Startstelle (in Zeichen) beginnt
                    let part = arg_str(0);
                    let mut limit = st.len();
                    if args.len() > 1 {
                        let a = args[1].as_i128().unwrap_or(0);
                        let n = st.chars().count() as i128;
                        if a < 0 || a > n {
                            return Err(self.fatal("IndexError", format!("Index {a} is outside 0..{n}")));
                        }
                        limit = st.char_indices().nth(a as usize).map_or(st.len(), |(b, _)| b);
                    }
                    // bis dahin reicht ein Treffer an der Startstelle; auch überlappende zählen
                    let mut end = limit.saturating_add(part.len()).min(st.len());
                    while !st.is_char_boundary(end) {
                        end -= 1;
                    }
                    match st[..end].rfind(part.as_str()) {
                        Some(b) => Value::I64(st[..b].chars().count() as i64),
                        None => Value::Null,
                    }
                }
                "startsWith" => Value::Bool(st.starts_with(arg_str(0).as_str())),
                "endsWith" => Value::Bool(st.ends_with(arg_str(0).as_str())),
                "contains" => Value::Bool(st.contains(arg_str(0).as_str())),
                "indexOf" => {
                    // mit Startstelle in Zeichen (R-13.12)
                    let mut from = 0;
                    let mut skipped = 0;
                    if args.len() > 1 {
                        let a = args[1].as_i128().unwrap_or(0);
                        let n = st.chars().count() as i128;
                        if a < 0 || a > n {
                            return Err(self.fatal("IndexError", format!("Index {a} is outside 0..{n}")));
                        }
                        skipped = a as usize;
                        from = st.char_indices().nth(skipped).map_or(st.len(), |(b, _)| b);
                    }
                    match st[from..].find(arg_str(0).as_str()) {
                        Some(b) => Value::I64((skipped + st[from..from + b].chars().count()) as i64),
                        None => Value::Null,
                    }
                }
                "replace" => s(st.replace(arg_str(0).as_str(), arg_str(1).as_str())),
                "substring" => {
                    let (a, b) = (args[0].as_i128().unwrap_or(0), args[1].as_i128().unwrap_or(0));
                    let n = st.chars().count() as i128;
                    if a < 0 || b < a || b > n {
                        return Err(self.fatal("IndexError", format!("Range {a}..{b} is outside 0..{n}")));
                    }
                    s(st.chars().skip(a as usize).take((b - a) as usize).collect())
                }
                "split" => {
                    let parts: Vec<Value> = st.split(arg_str(0).as_str()).map(|x| Value::Str(Rc::from(x))).collect();
                    Value::Obj(self.new_vec(parts), Form::Own)
                }
                "bytes" => {
                    let bs: Vec<Value> = st.bytes().map(Value::Byte).collect();
                    Value::Obj(self.new_vec(bs), Form::Own)
                }
                "byteAt" => {
                    let i = args[0].as_i128().unwrap_or(-1);
                    match (i >= 0).then(|| st.as_bytes().get(i as usize)).flatten() {
                        Some(b) => Value::Byte(*b),
                        None => return Err(self.fatal("IndexError", format!("Index {i} is outside 0..{}", st.len()))),
                    }
                }
                _ => return Err(self.internal(format!("string.{name}"))),
            });
        }
        if let Value::Char(c) = recv {
            return Ok(match name {
                "toString" => s(c.to_string()),
                "isLetter" => Value::Bool(c.is_alphabetic()),
                "isDigit" => Value::Bool(is_unicode_digit(*c)),
                "isWhitespace" => Value::Bool(c.is_whitespace()),
                "isUpper" => Value::Bool(c.is_uppercase()),
                "isLower" => Value::Bool(c.is_lowercase()),
                "toUpper" => Value::Char(simple_upper(*c)),
                "toLower" => Value::Char(simple_lower(*c)),
                "digitValue" => {
                    let radix = self.radix_arg(&args[0])?;
                    match c.to_digit(36) {
                        Some(d) if c.is_ascii() && d < radix => Value::I32(d as i32),
                        _ => Value::Null,
                    }
                }
                _ => return Err(self.internal(format!("char.{name}"))),
            });
        }
        if let Value::Obj(o, _) = recv {
            if o.class.is_none() {
                return self.vec_method(o, name, args);
            }
        }
        match name {
            // M36 (R-13.101)
            "toString" if !args.is_empty() && recv.as_i128().is_some() => {
                let radix = self.radix_arg(&args[0])?;
                let v = recv.as_i128().unwrap_or(0);
                let mut mag = v.unsigned_abs();
                let mut digits = Vec::new();
                loop {
                    digits.push(std::char::from_digit((mag % radix as u128) as u32, radix).unwrap_or('0'));
                    mag /= radix as u128;
                    if mag == 0 {
                        break;
                    }
                }
                if v < 0 {
                    digits.push('-');
                }
                Ok(s(digits.iter().rev().collect()))
            }
            "isNaN" | "isInfinite" | "isFinite" => {
                let x = match recv {
                    Value::F32(x) => *x as f64,
                    Value::F64(x) => *x,
                    _ => 0.0,
                };
                Ok(Value::Bool(match name {
                    "isNaN" => x.is_nan(),
                    "isInfinite" => x.is_infinite(),
                    _ => x.is_finite(),
                }))
            }
            "popCount" | "leadingZeros" | "trailingZeros" => {
                // auf der Zweierkomplement-Darstellung in der Breite des Typs
                let bits: u32 = match prim_of_value(recv) {
                    Some(P::I8 | P::Ui8) => 8,
                    Some(P::I16 | P::Ui16) => 16,
                    Some(P::I32 | P::Ui32) => 32,
                    _ => 64,
                };
                let mut u = recv.as_i128().unwrap_or(0) as u64;
                if bits < 64 {
                    u &= (1u64 << bits) - 1;
                }
                let r = match name {
                    "popCount" => u.count_ones(),
                    "leadingZeros" => u.leading_zeros() - (64 - bits),
                    _ => u.trailing_zeros().min(bits),
                };
                Ok(Value::I32(r as i32))
            }
            "sign" => {
                let p = prim_of_value(recv).unwrap_or(P::I32);
                Ok(make_int(recv.as_i128().unwrap_or(0).signum(), p))
            }
            "toString" => Ok(s(to_text(recv))),
            "tryAdd" | "trySub" | "tryMul" => {
                let p = prim_of_value(recv).unwrap();
                let a = recv.as_i128().unwrap();
                let b = args[0].as_i128().unwrap();
                // Selbst i128 kann das Produkt zweier ui64 nicht immer darstellen.
                let result = match name {
                    "tryAdd" => a.checked_add(b),
                    "trySub" => a.checked_sub(b),
                    _ => a.checked_mul(b),
                };
                Ok(result.filter(|&v| ty::int_fits(v, p)).map_or(Value::Null, |v| make_int(v, p)))
            }
            "abs" => match recv {
                Value::F32(x) => Ok(Value::F32(x.abs())),
                Value::F64(x) => Ok(Value::F64(x.abs())),
                _ => {
                    let p = prim_of_value(recv).unwrap_or(P::I32);
                    self.int_result(recv.as_i128().unwrap_or(0).abs(), p)
                }
            },
            "min" | "max" => {
                // R-13.11: NaN, sobald ein Wert NaN ist; bei gleichen Werten (auch ±0) der Empfänger
                let nan = |v: &Value| match v {
                    Value::F32(x) => x.is_nan(),
                    Value::F64(x) => x.is_nan(),
                    _ => false,
                };
                let o = self.compare(recv, &args[0])?;
                let take_recv = if nan(&args[0]) {
                    nan(recv)
                } else if name == "min" {
                    o != std::cmp::Ordering::Greater
                } else {
                    o != std::cmp::Ordering::Less
                };
                Ok(if take_recv { recv.clone() } else { args[0].clone() })
            }
            _ => Err(self.internal(format!("method {name}"))),
        }
    }

    fn vec_method(&mut self, o: &ORef, name: &str, args: &mut [Value]) -> R<Value> {
        let len = o.slots.borrow().len();
        match name {
            "push" => {
                o.slots.borrow_mut().push(take_argument(&mut args[0]));
                Ok(Value::Void)
            }
            "insert" => {
                let i = args[0].as_i128().unwrap_or(-1);
                let v = take_argument(&mut args[1]);
                if i < 0 || i as usize > len {
                    // der Wert gehört niemandem mehr
                    let r = Err(self.fatal("IndexError", format!("Index {i} is outside 0..{}", len + 1)));
                    let d = self.drop_value(v);
                    return self.after_drop(r, d);
                }
                o.slots.borrow_mut().insert(i as usize, v);
                Ok(Value::Void)
            }
            "pop" => match o.slots.borrow_mut().pop() {
                Some(v) => Ok(v),
                None => Err(self.fatal("IndexError", "Cannot pop from an empty vector")),
            },
            "remove" => {
                let i = args[0].as_i128().unwrap_or(-1);
                if i < 0 || i as usize >= len {
                    return Err(self.fatal("IndexError", format!("Index {i} is outside 0..{len}")));
                }
                Ok(o.slots.borrow_mut().remove(i as usize))
            }
            "clear" => {
                let elems = std::mem::take(&mut *o.slots.borrow_mut());
                self.drop_values(elems)?;
                Ok(Value::Void)
            }
            "first" => Ok(o.slots.borrow().first().map(Value::view).unwrap_or(Value::Null)),
            "last" => Ok(o.slots.borrow().last().map(Value::view).unwrap_or(Value::Null)),
            "contains" | "indexOf" => {
                // je Element neu leihen statt den Vektor zu kopieren: die Suche ab einer Stelle
                // (Zeilensuche in einem Puffer) kostet sonst je Aufruf die ganze Länge
                let mut i = 0;
                if name == "indexOf" && args.len() > 1 {
                    let a = args[1].as_i128().unwrap_or(0);
                    if a < 0 || a > len as i128 {
                        return Err(self.fatal("IndexError", format!("Index {a} is outside 0..{len}")));
                    }
                    i = a as usize;
                }
                loop {
                    let x = match o.slots.borrow().get(i) {
                        Some(v) => v.view(),
                        None => break,
                    };
                    if self.equal(&x, &args[0])? {
                        return Ok(if name == "contains" { Value::Bool(true) } else { Value::I64(i as i64) });
                    }
                    i += 1;
                }
                Ok(if name == "contains" { Value::Bool(false) } else { Value::Null })
            }
            // M36 (R-13.99, R-13.100)
            "isEmpty" => Ok(Value::Bool(len == 0)),
            "lastIndexOf" => {
                let mut i = o.slots.borrow().len();
                while i > 0 {
                    i -= 1;
                    let x = match o.slots.borrow().get(i) {
                        Some(v) => v.view(),
                        None => continue,
                    };
                    if self.equal(&x, &args[0])? {
                        return Ok(Value::I64(i as i64));
                    }
                }
                Ok(Value::Null)
            }
            "reserve" => {
                let a = args[0].as_i128().unwrap_or(-1);
                if a < 0 {
                    return self.throw_std("cres.core.ArgumentException", &format!("capacity must be at least 0: {a}"));
                }
                Ok(Value::Void)
            }
            "swap" => {
                let i = args[0].as_i128().unwrap_or(-1);
                if i < 0 || i as usize >= len {
                    return Err(self.fatal("IndexError", format!("Index {i} is outside 0..{len}")));
                }
                let j = args[1].as_i128().unwrap_or(-1);
                if j < 0 || j as usize >= len {
                    return Err(self.fatal("IndexError", format!("Index {j} is outside 0..{len}")));
                }
                o.slots.borrow_mut().swap(i as usize, j as usize);
                Ok(Value::Void)
            }
            "append" => {
                let src = take_argument(&mut args[0]);
                if let Value::Obj(so, _) = &src {
                    let items = std::mem::take(&mut *so.slots.borrow_mut());
                    o.slots.borrow_mut().extend(items);
                }
                self.drop_value(src)?;
                Ok(Value::Void)
            }
            "addAll" => {
                let items: Vec<Value> = match &args[0] {
                    Value::Obj(so, _) => so.slots.borrow().iter().map(|x| self.own_copy(Value::view(x))).collect(),
                    Value::Slice(so, a, b) => so.slots.borrow()[*a..*b].iter().map(|x| self.own_copy(Value::view(x))).collect(),
                    _ => Vec::new(),
                };
                o.slots.borrow_mut().extend(items);
                Ok(Value::Void)
            }
            "sort" | "sortBy" => {
                // stabiles Mergesort über eine Reihenfolge der Indizes (R-13.16, M17); die C-Laufzeit
                // von crescc vergleicht in derselben Folge. Erst am Ende werden die Elemente
                // umgestellt, bei einer Exception bleibt der Vektor unverändert.
                let f = args.first().cloned();
                let views: Vec<Value> = o.slots.borrow().iter().map(Value::view).collect();
                let n = views.len();
                let mut idx: Vec<usize> = (0..n).collect();
                let mut buf: Vec<usize> = vec![0; n];
                let mut width = 1;
                while width < n {
                    let mut lo = 0;
                    while lo + width < n {
                        let mid = lo + width;
                        let hi = (lo + 2 * width).min(n);
                        let (mut i, mut j, mut k) = (lo, mid, lo);
                        while i < mid && j < hi {
                            let ord = match &f {
                                Some(Value::Func(c)) => {
                                    let r = self.call_closure(c, &mut [views[idx[i]].view(), views[idx[j]].view()])?;
                                    r.as_i128().unwrap_or(0).cmp(&0)
                                }
                                // R-13.16: NaN steht hinter allen Zahlen, zwei NaN sind gleich
                                _ => match (float_of(&views[idx[i]]), float_of(&views[idx[j]])) {
                                    (Some(x), Some(y)) if x.is_nan() || y.is_nan() => x.is_nan().cmp(&y.is_nan()),
                                    _ => self.compare(&views[idx[i]], &views[idx[j]])?,
                                },
                            };
                            if ord == std::cmp::Ordering::Greater {
                                buf[k] = idx[j];
                                j += 1;
                            } else {
                                buf[k] = idx[i];
                                i += 1;
                            }
                            k += 1;
                        }
                        buf[k..k + (mid - i)].copy_from_slice(&idx[i..mid]);
                        k += mid - i;
                        buf[k..k + (hi - j)].copy_from_slice(&idx[j..hi]);
                        idx[lo..hi].copy_from_slice(&buf[lo..hi]);
                        lo = hi;
                    }
                    width *= 2;
                }
                drop(views);
                let mut slots = o.slots.borrow_mut();
                let mut old: Vec<Option<Value>> = std::mem::take(&mut *slots).into_iter().map(Some).collect();
                *slots = idx.iter().map(|&i| old[i].take().unwrap_or(Value::Moved)).collect();
                Ok(Value::Void)
            }
            _ => Err(self.internal(format!("Vector.{name}"))),
        }
    }

    fn builtin_static(&mut self, p: P, name: &str, args: &[Value]) -> R<Value> {
        match name {
            "parse" | "tryParse" => {
                let text = args[0].as_str().unwrap_or("").to_string();
                // der ganze Text in der Schreibweise der Literale (R-13.11)
                let parsed: Option<Value> = if ty::is_integer(p) && args.len() > 1 {
                    // M36 (R-13.101): ohne Präfix und ohne Trennzeichen
                    let radix = self.radix_arg(&args[1])?;
                    let digits = text.strip_prefix('-').unwrap_or(&text);
                    let plain = !digits.is_empty() && digits.chars().all(|c| c.is_ascii_alphanumeric());
                    plain.then(|| i128::from_str_radix(&text, radix).ok()).flatten().filter(|v| ty::int_fits(*v, p)).map(|v| make_int(v, p))
                } else if ty::is_integer(p) {
                    parse_int_text(&text).filter(|v| ty::int_fits(*v, p)).map(|v| make_int(v, p))
                } else if p == P::F32 {
                    // direkt auf f32 gerundet (R-4.11)
                    parse_float_text(&text, |d| d.parse::<f32>().ok().map(f64::from)).map(|x| Value::F32(x as f32))
                } else {
                    parse_float_text(&text, |d| d.parse::<f64>().ok()).map(Value::F64)
                };
                match (parsed, name) {
                    (Some(v), _) => Ok(v),
                    (None, "tryParse") => Ok(Value::Null),
                    (None, _) => self.throw_std("cres.core.FormatException", &format!("Not a number: {text}")),
                }
            }
            "join" => {
                let sep = args[0].as_str().unwrap_or("").to_string();
                let parts: Vec<String> = match &args[1] {
                    Value::Obj(o, _) => o.slots.borrow().iter().map(to_text).collect(),
                    Value::Slice(o, a, b) => o.slots.borrow()[*a..*b].iter().map(to_text).collect(),
                    _ => Vec::new(),
                };
                Ok(Value::Str(Rc::from(parts.join(&sep).as_str())))
            }
            "fromUtf8" => {
                fn byte_of(b: &Value) -> u8 {
                    b.as_i128().unwrap_or(match b {
                        Value::Byte(x) => *x as i128,
                        _ => 0,
                    }) as u8
                }
                let bytes: Vec<u8> = match &args[0] {
                    Value::Obj(o, _) => o.slots.borrow().iter().map(byte_of).collect(),
                    Value::Slice(o, a, b) => o.slots.borrow()[*a..*b].iter().map(byte_of).collect(),
                    _ => Vec::new(),
                };
                match String::from_utf8(bytes) {
                    Ok(s) => Ok(Value::Str(Rc::from(s.as_str()))),
                    Err(_) => self.throw_std("cres.core.FormatException", "Invalid UTF-8"),
                }
            }
            _ => Err(self.internal(format!("{}::{name}", ty::prim_name(p)))),
        }
    }

    /// M36: Basis 2 bis 36 aus einem Argument, sonst ArgumentException.
    fn radix_arg(&mut self, v: &Value) -> R<u32> {
        let a = v.as_i128().unwrap_or(0);
        if !(2..=36).contains(&a) {
            self.throw_std("cres.core.ArgumentException", &format!("Base outside 2 to 36: {a}"))?;
        }
        Ok(a as u32)
    }

    /// Exception einer Klasse der Standardbibliothek mit einem Text werfen.
    fn throw_std(&mut self, class: &str, msg: &str) -> R<Value> {
        let Some(d) = self.p.std_def(class) else { return Err(self.internal(format!("{class} is missing"))) };
        let ctor = self.p.defs[d].ctors.iter().find(|c| c.params.len() == 1).map(|c| Ctor { ast: c.ast, params: c.params.clone() });
        let o = self.new_object(d, ctor, &mut [Value::Str(Rc::from(msg))])?;
        Err(Flow::Throw(Value::Obj(o, Form::Own), self.trace()))
    }
}

fn form_of(v: &Value) -> Form {
    match v {
        Value::Obj(_, f) => *f,
        _ => Form::Borrow,
    }
}

/// Eingebaute Methoden eines Vektors mit `mut`-Empfänger
fn changes_vector(name: &str) -> bool {
    matches!(name, "push" | "insert" | "pop" | "remove" | "clear" | "sort" | "sortBy" | "append" | "addAll" | "reserve" | "swap")
}

/// Liest `e` irgendwo einen Bereich?
fn has_range(e: &ast::Expr) -> bool {
    match &e.kind {
        E::Slice { .. } => true,
        E::Paren(x) | E::As { expr: x, .. } | E::Member { object: x, .. } | E::Index { object: x, .. } => has_range(x),
        E::Conditional { then: a, otherwise: b, .. } | E::Coalesce { left: a, right: b } => has_range(a) || has_range(b),
        _ => false,
    }
}

/// Hilfsvariable einer umgeschriebenen Kette, die eine Quelle bindet: `seq`, `zip`, `seqFrom`, die
/// Wurzel des Pfads einer Quelle (`$seqr`) und der Wert vor `?.` (`$seqg`). Anders als die Variablen
/// für Elemente leiht sie das Objekt dahinter
fn names_source(name: &str) -> bool {
    ["$seqs", "$seqz", "$seqk", "$seqr", "$seqg"].iter().any(|p| name.starts_with(p))
}

fn compares(op: B) -> bool {
    matches!(op, B::Eq | B::Ne | B::Lt | B::Le | B::Gt | B::Ge)
}

/// Kann ein Wert dieses Typs ein shared-Verweis sein (auch als Typargument)?
fn may_be_shared(t: &Ty) -> bool {
    match t {
        Ty::Formed(TForm::Shared, _) | Ty::Param(_) | Ty::Error => true,
        Ty::Nullable(x) => may_be_shared(x),
        _ => false,
    }
}

fn is_shared_ty(t: &Ty) -> bool {
    match t {
        Ty::Formed(TForm::Shared, _) => true,
        Ty::Nullable(x) => is_shared_ty(x),
        _ => false,
    }
}

fn is_weak_ty(t: &Ty) -> bool {
    match t {
        Ty::Formed(TForm::Weak, _) => true,
        Ty::Nullable(x) => is_weak_ty(x),
        _ => false,
    }
}

fn is_nullable_ty(t: &Ty) -> bool {
    match t {
        Ty::Nullable(_) => true,
        Ty::Formed(_, x) => is_nullable_ty(x),
        _ => false,
    }
}

/// Ganzzahl in der Schreibweise der Literale (R-13.11): ein optionales `-`, dann Dezimalziffern
/// oder `0x` und Hexziffern; kein `+`, kein `_`, keine Leerzeichen.
fn parse_int_text(text: &str) -> Option<i128> {
    let (neg, rest) = match text.strip_prefix('-') {
        Some(r) => (true, r),
        None => (false, text),
    };
    let v = match rest.strip_prefix("0x") {
        Some(hex) if !hex.is_empty() && hex.chars().all(|c| c.is_ascii_hexdigit()) => i128::from_str_radix(hex, 16).ok()?,
        Some(_) => return None,
        None if !rest.is_empty() && rest.chars().all(|c| c.is_ascii_digit()) => rest.parse::<i128>().ok()?,
        None => return None,
    };
    Some(if neg { -v } else { v })
}

/// Gleitkommazahl in der Schreibweise der Literale (R-13.11): ein optionales `-`, dann
/// `Ziffern.Ziffern` mit optionalem Exponenten, Dezimalziffern oder `0x` und Hexziffern; dazu
/// `NaN`, `Infinity` und `-Infinity` wie `toString`. `read` rundet einen Dezimaltext direkt auf
/// den Zieltyp; ein Wert, der dort nicht endlich ist, ist keine Zahl.
fn parse_float_text(text: &str, read: impl Fn(&str) -> Option<f64>) -> Option<f64> {
    let (neg, rest) = match text.strip_prefix('-') {
        Some(r) => (true, r),
        None => (false, text),
    };
    let sign = if neg { -1.0 } else { 1.0 };
    if rest == "Infinity" {
        return Some(sign * f64::INFINITY);
    }
    if rest == "NaN" {
        return (!neg).then_some(f64::NAN);
    }
    let digits = |s: &str| !s.is_empty() && s.chars().all(|c| c.is_ascii_digit());
    let x = if let Some(hex) = rest.strip_prefix("0x") {
        if !hex.chars().all(|c| c.is_ascii_hexdigit()) {
            return None;
        }
        read(&ty::int_decimal(rest)?)?
    } else {
        let (int, frac) = rest.split_once('.').unwrap_or((rest, ""));
        if !digits(int) {
            return None;
        }
        if rest.contains('.') {
            let (f, exp) = match frac.find(['e', 'E']) {
                Some(i) => (&frac[..i], Some(&frac[i + 1..])),
                None => (frac, None),
            };
            let exp_ok = exp.is_none_or(|e| digits(e.strip_prefix(['+', '-']).unwrap_or(e)));
            if !digits(f) || !exp_ok {
                return None;
            }
        }
        read(rest)?
    };
    x.is_finite().then_some(sign * x)
}
