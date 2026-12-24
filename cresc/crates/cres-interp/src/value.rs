//! Laufzeitwerte (Kapitel 5, Abschnitt 5.1, für die Oberflächensprache).
//!
//! Ein Objekt liegt in einem `Rc<Obj>`; die Besitzform steht am Verweis: `Own` (der
//! einzige Besitzer), `Shared` (ein gezählter Verweis), `Weak` und `Borrow` (nicht
//! besitzend). Freigegeben wird nicht von Rust, sondern ausdrücklich durch den
//! Interpreter, wenn der Besitzer den Wert aufgibt (V-7, R-12.11). `rc` zählt die
//! `Shared`-Verweise; `alive` ist falsch, sobald das Objekt freigegeben ist.

use cres_sema::ty::DefId;
use cres_syntax::ast;
use std::cell::{Cell, RefCell};
use std::rc::Rc;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Form {
    Own,
    Shared,
    Weak,
    Borrow,
}

pub struct Obj {
    /// Klasse; `None` bei einem Vektor
    pub class: Option<DefId>,
    /// Felder (geerbte zuerst) bzw. Elemente
    pub slots: RefCell<Vec<Value>>,
    pub rc: Cell<usize>,
    pub alive: Cell<bool>,
    pub dying: Cell<bool>,
    /// Sperre eines shared-Objekts (V-1): 0 frei, n > 0 lesend, -1 schreibend
    pub lock: Cell<i32>,
    /// Typargumente der Klasse (R-7.26: im Interpreter zur Laufzeit erhalten)
    pub targs: RefCell<Vec<cres_sema::ty::Ty>>,
    /// Hash-Index eingebauter Sammlungen (Map, Set)
    pub index: RefCell<Index>,
    /// M63: Zelle eines geteilten Werts (Tupel, Funktionswert, Enum mit Daten). Ihr einziger
    /// Platz `slots[0]` hält den eigenen Wert; sie ist weder ein Vektor noch ein Objekt einer
    /// Klasse des Programms (`class` ist `None`), zählt, sperrt und stirbt aber wie jedes Objekt.
    pub cell: bool,
}

/// Hash-Index einer Sammlung: Hashwert → Plätze in `slots`. Ein entfernter Eintrag lässt seinen
/// Platz leer (`Value::Moved`), bis sich das Zusammenrücken lohnt; so bleiben die Plätze der anderen
/// gültig, und kein Schlüssel wird dafür noch einmal gehasht. `gaps` nennt die leeren Plätze
/// aufsteigend, der letzte Platz ist nie einer. Ein Cursor zählt nur die vorhandenen Einträge.
#[derive(Default)]
pub struct Index {
    pub at: std::collections::HashMap<i64, Vec<usize>>,
    gaps: Vec<usize>,
}

impl Index {
    /// Zahl der Einträge bei `slots` Plätzen
    pub fn count(&self, slots: usize) -> usize {
        slots - self.gaps.len()
    }

    /// Platz des Eintrags `i`: Vor ihm liegen die Lücken `k` mit `gaps[k] - k <= i`
    pub fn place(&self, i: usize) -> usize {
        let (mut lo, mut hi) = (0, self.gaps.len());
        while lo < hi {
            let mid = (lo + hi) / 2;
            if self.gaps[mid] - mid <= i {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        i + lo
    }

    /// Nimmt den Eintrag am Platz `p` heraus; `h` ist der Hashwert seines Schlüssels
    pub fn remove(&mut self, slots: &mut Vec<Value>, h: i64, p: usize) -> Value {
        if let Some(l) = self.at.get_mut(&h) {
            l.retain(|&q| q != p);
            if l.is_empty() {
                self.at.remove(&h);
            }
        }
        let item = std::mem::replace(&mut slots[p], Value::Moved);
        if p + 1 < slots.len() {
            let k = self.gaps.partition_point(|&g| g < p);
            self.gaps.insert(k, p);
            let n = self.gaps.len();
            if n > 32 && n * n > 32 * self.count(slots.len()) {
                self.pack(slots);
            }
            return item;
        }
        slots.pop();
        while self.gaps.last().is_some_and(|&g| g + 1 == slots.len()) {
            self.gaps.pop();
            slots.pop();
        }
        item
    }

    fn pack(&mut self, slots: &mut Vec<Value>) {
        let gaps = std::mem::take(&mut self.gaps);
        for p in self.at.values_mut().flatten() {
            *p -= gaps.partition_point(|&g| g < *p);
        }
        let (mut p, mut k) = (0, 0);
        slots.retain(|_| {
            let gap = gaps.get(k) == Some(&p);
            k += gap as usize;
            p += 1;
            !gap
        });
    }

    pub fn clear(&mut self) {
        *self = Self::default();
    }
}

pub type ORef = Rc<Obj>;

/// Variable: eine Zelle, die auch ein normales Lambda erfassen kann.
pub type Cellv = Rc<RefCell<Value>>;

pub struct Closure {
    pub own: bool,
    pub params: Vec<(String, cres_sema::ty::Mode)>,
    /// Ergebnistyp, auch ein abgeleiteter
    pub ret: Option<&'static cres_sema::ty::Ty>,
    pub body: &'static ast::LambdaBody,
    pub file: usize,
    pub class: Option<DefId>,
    pub env: Vec<(String, Cellv)>,
    pub this: Option<Value>,
    /// Typargumente der generischen Methode, in der das Lambda steht
    pub mtargs: Vec<(usize, cres_sema::ty::Ty)>,
}

/// Ort eines Werts: eine Variable oder ein Platz eines Objekts bzw. Vektors (Feld, Element,
/// Eintrag einer Map).
#[derive(Clone)]
pub enum Slot {
    Cell(Cellv),
    Field(ORef, usize),
    /// M54 (R-4.49): Element i des Tupels, das am inneren Ort steht
    Elem(Box<Slot>, usize),
}

#[derive(Clone)]
pub enum Value {
    Void,
    Null,
    /// verschoben (Drop-Flag gelöscht, V-5)
    Moved,
    /// noch nicht gesetzt (Feld während der Konstruktion)
    Uninit,
    Bool(bool),
    Char(char),
    Byte(u8),
    I8(i8),
    I16(i16),
    I32(i32),
    I64(i64),
    U8(u8),
    U16(u16),
    U32(u32),
    U64(u64),
    F32(f32),
    F64(f64),
    Str(Rc<str>),
    Obj(ORef, Form),
    Tuple(Vec<Value>),
    Enum(DefId, usize, Vec<Value>),
    Func(Rc<Closure>),
    /// Bereich eines Vektors (Borrow)
    Slice(ORef, usize, usize),
    /// M40: Ort eines Grundwerts oder Strings (Ergebnis `ref mut T`, `ref mut`-Variable,
    /// Element einer Schleife über `MutIterable`); lebt nur in Variablen und Zwischenwerten
    Place(Slot),
}

impl Value {
    pub fn obj(&self) -> Option<&ORef> {
        match self {
            Value::Obj(o, _) | Value::Slice(o, _, _) => Some(o),
            _ => None,
        }
    }

    /// M63: die Zelle, auf die der Wert verweist (nicht über `weak`: dort erst nach `lock()`)
    pub fn cell(&self) -> Option<&ORef> {
        match self {
            Value::Obj(o, f) if o.cell && *f != Form::Weak => Some(o),
            _ => None,
        }
    }

    /// M63: Wo ein Wert vom Typ `shared X` als `X` gebraucht wird: die Sicht auf den Wert im
    /// Platz der Zelle. Jeder andere Wert bleibt, wie er ist.
    pub fn opened(self) -> Value {
        match self.cell() {
            // eine freigegebene Zelle hat keinen Inhalt mehr
            Some(o) => o.slots.borrow().first().map_or(Value::Moved, Value::view),
            None => self,
        }
    }

    /// Nicht besitzende Sicht auf denselben Wert.
    pub fn view(&self) -> Value {
        match self {
            Value::Obj(o, Form::Own | Form::Shared) => Value::Obj(o.clone(), Form::Borrow),
            Value::Tuple(vs) => Value::Tuple(vs.iter().map(Value::view).collect()),
            Value::Enum(d, i, vs) => Value::Enum(*d, *i, vs.iter().map(Value::view).collect()),
            other => other.clone(),
        }
    }

    pub fn is_null(&self) -> bool {
        matches!(self, Value::Null)
    }

    pub fn as_bool(&self) -> bool {
        matches!(self, Value::Bool(true))
    }

    pub fn as_i128(&self) -> Option<i128> {
        Some(match *self {
            Value::I8(v) => v as i128,
            Value::I16(v) => v as i128,
            Value::I32(v) => v as i128,
            Value::I64(v) => v as i128,
            Value::U8(v) => v as i128,
            Value::U16(v) => v as i128,
            Value::U32(v) => v as i128,
            Value::U64(v) => v as i128,
            _ => return None,
        })
    }

    pub fn as_f64(&self) -> Option<f64> {
        match *self {
            Value::F32(v) => Some(v as f64),
            Value::F64(v) => Some(v),
            _ => self.as_i128().map(|v| v as f64),
        }
    }

    pub fn as_str(&self) -> Option<&str> {
        match self {
            Value::Str(s) => Some(s),
            _ => None,
        }
    }
}
