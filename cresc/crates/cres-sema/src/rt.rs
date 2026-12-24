//! Angaben der Prüfung für die Ausführung (Meilenstein M4): Was der Interpreter über
//! einen Ausdruck wissen muss, ohne die Prüfung zu wiederholen. Schlüssel ist die
//! Datei und die Nummer des Ausdrucks (`ast::Expr::id`).

use crate::defs::{MethodInfo, PInfo};
use crate::ty::{DefId, Ty};
use cres_syntax::ast::Primitive;
use cres_syntax::Span;
use std::collections::{HashMap, HashSet};
use std::num::NonZeroU32;

pub type Key = (usize, u32);

/// Was ein Aufruf (oder `new`, `E::V(…)`, `T::x`) zur Laufzeit tut.
#[derive(Debug, Clone)]
pub enum Target {
    /// Methode einer Klasse oder eines Mixins; bei Instanzmethoden virtuell nach der Klasse des Objekts
    Method(MethodInfo),
    /// `base.m()` bzw. `M::m()`: genau diese Fassung, nicht virtuell
    Exact(MethodInfo),
    /// Konstruktor (`None`: der implizite parameterlose)
    Ctor(DefId, Option<MethodInfo>),
    /// `new T()` mit einem Typ-Parameter (R-7.24, R-7.26): Klasse erst zur Laufzeit bekannt
    NewParam(crate::ty::ParamId),
    /// `print`, `assert`, `fail`, `take`, `replace`, `same`
    Builtin(String),
    /// Methode eines primitiven Typs, eines Strings oder eines Vektors
    BuiltinMethod(String),
    /// `i32::parse(…)` usw.
    BuiltinStatic(Primitive, String),
    /// Aufruf eines Funktionswerts
    FuncValue,
    /// Enum-Wert mit Daten `E::V(…)` bzw. ohne Daten `E::V`
    Variant(DefId, usize),
    /// statisches Feld `T::x`
    StaticField(DefId, String),
    /// `w.lock()`
    Lock,
}

#[derive(Debug, Clone)]
pub struct CallInfo {
    pub target: Target,
    /// Parameter nach dem Einsetzen der Typargumente (für Umwandlung und Moves)
    pub params: Vec<PInfo>,
}

#[derive(Debug, Default, Clone, Copy)]
struct ExprEntry {
    ty: Option<NonZeroU32>,
    store: Option<NonZeroU32>,
    call: Option<NonZeroU32>,
    captures: Option<NonZeroU32>,
    consumes: bool,
    moves: bool,
}

#[derive(Debug, Default)]
struct FileRuntimeInfo {
    expressions: Vec<ExprEntry>,
    types: Vec<Ty>,
    stores: Vec<Ty>,
    calls: Vec<CallInfo>,
    captures: Vec<Vec<String>>,
    /// M63: je Eintrag von `captures`, ob die Erfassung die Variable verschiebt (R-10.8)
    capture_moves: Vec<Vec<bool>>,
}

static EMPTY_FILE: FileRuntimeInfo = FileRuntimeInfo {
    expressions: Vec::new(), types: Vec::new(), stores: Vec::new(),
    calls: Vec::new(), captures: Vec::new(), capture_moves: Vec::new(),
};

static EMPTY_EXPR: ExprEntry = ExprEntry {
    ty: None, store: None, call: None, captures: None, consumes: false, moves: false,
};

/// Laufzeitdaten eines Ausdrucks. Seltene Einträge belegen im Index nur einen Platz.
pub struct ExpressionInfo<'a> {
    file: &'a FileRuntimeInfo,
    entry: &'a ExprEntry,
}

impl<'a> ExpressionInfo<'a> {
    /// Statischer Typ nach Verengung.
    #[inline]
    pub fn ty(&self) -> Option<&'a Ty> {
        self.entry.ty.map(|i| &self.file.types[i.get() as usize - 1])
    }

    /// Zieltyp eines gespeicherten Werts oder Arguments.
    #[inline]
    pub fn store(&self) -> Option<&'a Ty> {
        self.entry.store.map(|i| &self.file.stores[i.get() as usize - 1])
    }

    /// Der Wert geht an einen Besitzer (Move oder gezählte Kopie).
    #[inline]
    pub fn consumes(&self) -> bool {
        self.entry.consumes
    }

    /// M63: Die Variable, die der Ausdruck nennt, gilt danach als verschoben. Ohne den Vermerk
    /// ist die Übergabe an einen Besitzer eine Kopie (R-5.26): Ob verschoben wird, sagt der
    /// Typ, nicht der Wert.
    #[inline]
    pub fn moves(&self) -> bool {
        self.entry.moves
    }

    #[inline]
    pub fn call(&self) -> Option<&'a CallInfo> {
        self.entry.call.map(|i| &self.file.calls[i.get() as usize - 1])
    }

    /// Von einem own-Lambda erfasste Variablen.
    #[inline]
    pub fn captures(&self) -> &'a [String] {
        self.entry.captures.map_or(&[], |i| &self.file.captures[i.get() as usize - 1])
    }

    /// M63: je erfasster Variablen, ob das own-Lambda sie verschiebt (R-10.8); sonst hält es
    /// eine Kopie (R-5.26).
    #[inline]
    pub fn capture_moves(&self) -> &'a [bool] {
        self.entry.captures.map_or(&[], |i| &self.file.capture_moves[i.get() as usize - 1])
    }
}

#[derive(Debug, Default)]
pub struct RuntimeInfo {
    files: Vec<FileRuntimeInfo>,
    /// laufende Durchläufe auf Verdacht und die Einträge, die sie überschrieben haben (`undo`)
    tentative: usize,
    journal: Vec<(Key, ExprEntry)>,
    /// Basiskonstruktor je Konstruktor (Datei, Position der Deklaration)
    pub base_ctors: HashMap<(usize, Span), Option<MethodInfo>>,
    /// R-7.6: je Konstruktor und Kopierdeklaration einer Klasse mit Basisklasse die Zahl der
    /// Anweisungen des Rumpfs, nach denen der Basiskonstruktor (die Kopierdeklaration der
    /// Basisklasse) läuft; ohne Eintrag führt kein Weg dorthin
    pub base_pos: HashMap<(usize, Span), usize>,
    /// `return mut e;` in einer Methode, deren Ergebnis kein `ref mut` ist (Datei, Position der
    /// Anweisung): Der Wert wird zurückgegeben, kein Ort (M53).
    pub value_returns: HashSet<(usize, Span)>,
    /// Typen lokaler Deklarationen (Datei, Position des Namens)
    pub decls: HashMap<(usize, Span), Ty>,
    /// case-Marken, die eine Konstante nennen (R-8.24): (Datei, Position des Namens) -> Vorzeichen und Literal
    pub case_consts: HashMap<(usize, Span), (bool, cres_syntax::ast::Literal)>,
}

impl RuntimeInfo {
    #[inline]
    pub fn expression(&self, (file, id): Key) -> ExpressionInfo<'_> {
        let file = self.files.get(file).unwrap_or(&EMPTY_FILE);
        let entry = file.expressions.get(id as usize).unwrap_or(&EMPTY_EXPR);
        ExpressionInfo { file, entry }
    }

    /// Ab hier gelten die Einträge auf Verdacht; liefert die Stelle für `undo`.
    pub(crate) fn tentative(&mut self) -> usize {
        self.tentative += 1;
        self.journal.len()
    }

    /// Der Durchlauf auf Verdacht war der endgültige.
    pub(crate) fn keep(&mut self) {
        self.tentative -= 1;
        if self.tentative == 0 {
            self.journal.clear();
        }
    }

    /// Nimmt die Einträge seit `mark` zurück.
    pub(crate) fn undo(&mut self, mark: usize) {
        while self.journal.len() > mark {
            let ((file, id), old) = self.journal.pop().unwrap();
            self.files[file].expressions[id as usize] = old;
        }
        self.keep();
    }

    fn expression_slot(&mut self, key: Key) -> (&mut FileRuntimeInfo, usize) {
        let (file, id) = key;
        if file >= self.files.len() {
            self.files.resize_with(file + 1, FileRuntimeInfo::default);
        }
        let data = &mut self.files[file];
        let id = id as usize;
        if id >= data.expressions.len() {
            data.expressions.resize_with(id + 1, ExprEntry::default);
        }
        if self.tentative > 0 {
            self.journal.push((key, data.expressions[id]));
        }
        (data, id)
    }

    pub(crate) fn record_type(&mut self, key: Key, ty: Ty) {
        let fresh = self.tentative > 0;
        let (data, id) = self.expression_slot(key);
        save(&mut data.expressions[id].ty, &mut data.types, ty, fresh);
    }

    pub(crate) fn record_store(&mut self, key: Key, ty: Ty) {
        let fresh = self.tentative > 0;
        let (data, id) = self.expression_slot(key);
        save(&mut data.expressions[id].store, &mut data.stores, ty, fresh);
    }

    pub(crate) fn record_consume(&mut self, key: Key) {
        let (data, id) = self.expression_slot(key);
        data.expressions[id].consumes = true;
    }

    pub(crate) fn record_move(&mut self, key: Key) {
        let (data, id) = self.expression_slot(key);
        data.expressions[id].moves = true;
    }

    pub(crate) fn record_call(&mut self, key: Key, call: CallInfo) {
        let fresh = self.tentative > 0;
        let (data, id) = self.expression_slot(key);
        save(&mut data.expressions[id].call, &mut data.calls, call, fresh);
    }

    pub(crate) fn record_captures(&mut self, key: Key, captures: Vec<String>, moves: Vec<bool>) {
        let fresh = self.tentative > 0;
        let (data, id) = self.expression_slot(key);
        // dieselbe Stelle in beiden Listen
        let mut at = data.expressions[id].captures;
        save(&mut at, &mut data.capture_moves, moves, fresh);
        save(&mut data.expressions[id].captures, &mut data.captures, captures, fresh);
    }
}

/// `fresh`: Der alte Wert bleibt stehen, `undo` stellt seinen Index wieder her.
fn save<T>(index: &mut Option<NonZeroU32>, values: &mut Vec<T>, value: T, fresh: bool) {
    if let Some(i) = index.filter(|_| !fresh) {
        values[i.get() as usize - 1] = value;
    } else {
        values.push(value);
        let i = u32::try_from(values.len()).expect("Too many expression entries");
        *index = NonZeroU32::new(i);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ausdrucks_ids_sind_dateilokal() {
        let mut rt = RuntimeInfo::default();
        let first = (0, 7);
        let second = (2, 7);
        rt.record_type(first, Ty::Prim(Primitive::I32));
        rt.record_type(second, Ty::Prim(Primitive::Bool));
        rt.record_store(first, Ty::Prim(Primitive::I64));
        rt.record_store(first, Ty::Prim(Primitive::I16));
        rt.record_consume(first);
        rt.record_call(second, CallInfo { target: Target::FuncValue, params: Vec::new() });
        rt.record_captures((2, 8), vec!["wert".into()], vec![true]);

        let expr = rt.expression(first);
        assert_eq!(expr.ty(), Some(&Ty::Prim(Primitive::I32)));
        assert_eq!(expr.store(), Some(&Ty::Prim(Primitive::I16)));
        assert!(expr.consumes());
        assert!(expr.call().is_none());

        let expr = rt.expression(second);
        assert_eq!(expr.ty(), Some(&Ty::Prim(Primitive::Bool)));
        assert!(expr.store().is_none());
        assert!(!expr.consumes());
        assert!(matches!(expr.call().map(|call| &call.target), Some(Target::FuncValue)));

        assert_eq!(rt.expression((2, 8)).captures(), ["wert"]);
        assert_eq!(rt.expression((2, 8)).capture_moves(), [true]);
        assert!(!rt.expression(first).moves());
        assert!(rt.expression((2, 6)).captures().is_empty());
        assert!(rt.expression((1, 7)).ty().is_none());
        assert!(rt.expression((3, 7)).ty().is_none());
    }
}
