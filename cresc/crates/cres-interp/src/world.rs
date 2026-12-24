//! Gemeinsamer Zustand aller Threads eines Programms (Kapitel 16).
//!
//! Jeder Cres-Thread ist ein Thread des Betriebssystems mit einem eigenen `Interp`. Die Werte
//! des Interpreters (`Rc`, `RefCell`) sind nicht threadfest; deshalb führt immer nur der Thread
//! Cres-Code aus, der die Sperre der `World` hält. Abgegeben wird sie beim Warten (`join`,
//! `send`, `receive`, Bereichsende, `sleep`, Eingabe) und regelmäßig an den Abbruchstellen
//! (R-16.6), sodass kein Thread die anderen auf Dauer aufhält (R-16.23). Alles in `State` wird
//! nur mit gehaltener Sperre gelesen und geschrieben.
//!
//! Nach einem Programmfehler (R-16.6) wickelt sich jeder Thread an seiner nächsten Abbruchstelle
//! ab; der letzte beendet das Programm (`watch`), auch wenn `main` selbst feststeckt. Wer in einer
//! Eingabe, einer Pipe oder C-Code steckt (`external`), lässt sich nicht abbrechen: Können nur noch
//! solche Threads weitermachen, gelten sie nach `GRACE` als beendet und halten bei der Rückkehr an.

use crate::console::Console;
use crate::literals::FileLiterals;
use crate::save_file::SaveFile;
use crate::value::{Obj, Value};
use crate::Outcome;
use std::cell::UnsafeCell;
use std::collections::{HashMap, HashSet, VecDeque};
use std::rc::Rc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::Sender;
use std::sync::{Arc, Condvar, Mutex};
use std::time::{Duration, Instant};

/// So lange hat ein Thread, der in Eingabe oder C-Code steckt, nach einem Programmfehler Zeit, um
/// zurückzukehren und aufzuräumen (R-16.6).
pub(crate) const GRACE: Duration = Duration::from_millis(200);

struct Gil {
    /// nächste Wartenummer
    next: u64,
    /// Nummer, die die Sperre hält oder als nächste bekommt
    serving: u64,
    /// zählt jede Änderung, auf die ein Thread warten kann
    generation: u64,
    /// die Wartenden mit den Nummern ab `serving + 1`: Geweckt wird nur, wer an der Reihe ist
    queue: VecDeque<Arc<Condvar>>,
}

impl Gil {
    /// Gibt die Sperre an die nächste Wartenummer weiter.
    fn pass(&mut self) {
        self.serving += 1;
        if let Some(next) = self.queue.pop_front() {
            next.notify_one();
        }
    }
}

pub(crate) struct ThreadRec {
    pub done: bool,
    /// Ergebnis oder Exception mit Stacktrace; `None` nach einem Programmfehler oder Abbruch
    pub result: Option<Result<Value, (Value, Vec<String>)>>,
    pub joined: bool,
    /// Pool oder Bereich, zu dem der Thread gehört
    pub group: Option<i64>,
}

/// Ein Thread, der auf einen freien Platz in seinem Pool oder Bereich wartet (R-16.29)
pub(crate) struct Pending {
    pub id: i64,
    pub body: Rc<crate::value::Closure>,
    pub input: Option<Value>,
}

/// Bereich (R-16.11) oder Pool (R-16.24)
pub(crate) struct Group {
    /// Bereich: alle Threads in Startreihenfolge; Pool: die mit `start` angenommenen Aufgaben
    pub ids: Vec<i64>,
    /// höchstens so viele laufen gleichzeitig; 0 ohne Grenze
    pub limit: usize,
    pub running: usize,
    pub queue: VecDeque<Pending>,
    /// angenommen und noch nicht beendet
    pub unfinished: usize,
    /// der Pool wurde in einer seiner Aufgaben freigegeben: Eintrag entfernen, wenn alle enden
    pub released: bool,
}

pub(crate) struct Chan {
    pub queue: VecDeque<Value>,
    pub cap: usize,
    pub senders: usize,
    pub receiver: bool,
}

/// Zustand einer Sperre (R-16.39 bis R-16.43)
pub(crate) struct LockRec {
    /// der geschützte Zustand; eine Zelle, damit place() einen Ort liefern kann (M40)
    pub state: crate::value::Cellv,
    /// lebende Handles; das letzte gibt den Zustand frei
    pub handles: usize,
    /// Thread, der die Sperre zum Schreiben hält
    pub holder: Option<i64>,
    /// Threads, die die Sperre zum Lesen halten (RwLock)
    pub readers: Vec<i64>,
    /// zählt beendete Rümpfe; darauf wartet lockWhen (V-16.25)
    pub version: u64,
    /// Schreiber, die warten: Neue Leser warten dann auch (R-16.42)
    pub writers_waiting: usize,
}

pub(crate) struct FirstFatal {
    pub tid: i64,
    pub name: &'static str,
    pub msg: String,
    pub trace: Vec<String>,
}

pub(crate) struct State {
    pub console: Console,
    pub save_files: HashMap<*const Obj, SaveFile>,
    pub text_readers: HashMap<*const Obj, std::io::BufReader<std::fs::File>>,
    /// offene Dateien als Ströme (Standardbibliothek, Abschnitt 33)
    pub file_readers: HashMap<*const Obj, std::fs::File>,
    pub file_writers: HashMap<*const Obj, std::io::BufWriter<std::fs::File>>,
    /// geladene C-Bibliotheken (Kapitel 15)
    pub natives: Option<Rc<crate::ffi::Natives>>,
    pub literals: Vec<FileLiterals>,
    pub threads: HashMap<i64, ThreadRec>,
    /// Bereiche und Pools
    pub groups: HashMap<i64, Group>,
    pub channels: HashMap<i64, Chan>,
    /// angemeldete Kanäle je `Select` und die Stelle, an der die Suche das nächste Mal beginnt (V-16.21)
    pub selects: HashMap<i64, (Vec<i64>, usize)>,
    /// Sperren (Mutex, RwLock)
    pub locks: HashMap<i64, LockRec>,
    /// atomare Werte und die Zahl ihrer Handles
    pub atomics: HashMap<i64, (Value, usize)>,
    /// laufende Prozesse und ihre Enden (Standardbibliothek, Abschnitt 24)
    pub procs: crate::child::Procs,
    /// Sockets (Standardbibliothek, Abschnitt 25)
    pub net: crate::net::Nets,
    pub next_id: i64,
    /// laufende Threads einschließlich main
    pub alive: usize,
    /// wartende Threads mit dem Stand, bei dem sie ihre Bedingung zuletzt geprüft haben (R-16.19)
    pub waiting: HashMap<i64, u64>,
    /// Threads in einem Aufruf, den nichts unterbricht: Eingabe, Pipe, C-Code (R-16.6)
    pub external: HashSet<i64>,
    /// Threads, die als beendet gelten, ohne abgewickelt zu sein; sie laufen nicht weiter
    pub halted: HashSet<i64>,
    /// ein Thread achtet auf das Programmende (`watch`)
    pub watching: bool,
    /// nimmt das Ergebnis des Programms entgegen
    pub outcome: Sender<(Outcome, bool)>,
    /// der erste Programmfehler (R-16.6)
    pub first_fatal: Option<FirstFatal>,
    /// Die Standardausgabe ließ sich nicht schreiben, und das ist gemeldet: Was das Programm beim
    /// Aufräumen noch ausgibt, geht verloren (R-13.21).
    pub output_lost: bool,
    /// cres.sync wurde benutzt: Die Prüfung der Invarianten (Prüfmodus) gilt nur ohne Threads und Kanäle.
    pub sync_used: bool,
}

pub(crate) struct World {
    gil: Mutex<Gil>,
    /// meldet eine neue `generation`
    changed: Condvar,
    /// Es gab je mehr als einen Thread: Abbruchstellen und Abgabe der Sperre sind aktiv.
    pub active: AtomicBool,
    /// Ein Programmfehler bricht alle Threads ab (R-16.6).
    pub cancel: AtomicBool,
    st: UnsafeCell<State>,
}

// Zugriff auf `st` nur mit gehaltener Sperre (siehe oben).
unsafe impl Sync for World {}
unsafe impl Send for World {}

/// Trägt Werte des Interpreters in einen neuen Thread; benutzt werden sie dort nur mit der Sperre.
pub(crate) struct SendBox<T>(pub T);
unsafe impl<T> Send for SendBox<T> {}

impl World {
    pub fn new(console: Console, literals: Vec<FileLiterals>, outcome: Sender<(Outcome, bool)>) -> &'static World {
        Box::leak(Box::new(World {
            gil: Mutex::new(Gil { next: 0, serving: 0, generation: 0, queue: VecDeque::new() }),
            changed: Condvar::new(),
            active: AtomicBool::new(false),
            cancel: AtomicBool::new(false),
            st: UnsafeCell::new(State {
                console, save_files: HashMap::new(), text_readers: HashMap::new(), file_readers: HashMap::new(), file_writers: HashMap::new(), natives: None, literals,
                threads: HashMap::new(), groups: HashMap::new(), channels: HashMap::new(), selects: HashMap::new(), locks: HashMap::new(), atomics: HashMap::new(), procs: Default::default(), net: Default::default(), next_id: 1, alive: 1,
                waiting: HashMap::new(), external: HashSet::new(), halted: HashSet::new(), watching: false, outcome, first_fatal: None, output_lost: false, sync_used: false,
            }),
        }))
    }

    /// Der gemeinsame Zustand; nur mit gehaltener Sperre aufrufen.
    #[allow(clippy::mut_from_ref)]
    pub fn st(&'static self) -> &'static mut State {
        unsafe { &mut *self.st.get() }
    }

    pub fn is_active(&self) -> bool {
        self.active.load(Ordering::Relaxed)
    }

    pub fn cancelled(&self) -> bool {
        self.cancel.load(Ordering::Relaxed)
    }

    fn enter(&self, mut g: std::sync::MutexGuard<'_, Gil>) {
        let ticket = g.next;
        g.next += 1;
        if g.serving == ticket {
            return;
        }
        let turn = Arc::new(Condvar::new());
        g.queue.push_back(turn.clone());
        while g.serving != ticket {
            g = turn.wait(g).unwrap();
        }
    }

    /// Sperre nehmen (in der Reihenfolge der Anfragen).
    pub fn acquire(&self) {
        let g = self.gil.lock().unwrap();
        self.enter(g);
    }

    pub fn release(&self) {
        self.gil.lock().unwrap().pass();
    }

    /// Die Sperre kurz abgeben, damit andere Threads laufen.
    pub fn yield_now(&self) {
        let mut g = self.gil.lock().unwrap();
        if g.next == g.serving + 1 {
            return; // niemand wartet
        }
        g.pass();
        self.enter(g);
    }

    pub fn generation(&self) -> u64 {
        self.gil.lock().unwrap().generation
    }

    /// Etwas hat sich geändert, worauf ein Thread warten kann.
    pub fn bump(&self) {
        let mut g = self.gil.lock().unwrap();
        g.generation += 1;
        self.changed.notify_all();
    }

    /// Sperre abgeben, warten, bis sich seit `seen` etwas geändert hat (höchstens `timeout`),
    /// und die Sperre wieder nehmen.
    pub fn wait_change(&self, seen: u64, timeout: Option<Duration>) {
        let mut g = self.gil.lock().unwrap();
        g.pass();
        let start = Instant::now();
        while g.generation == seen {
            match timeout {
                None => g = self.changed.wait(g).unwrap(),
                Some(t) => {
                    let Some(rest) = t.checked_sub(start.elapsed()) else { break };
                    g = self.changed.wait_timeout(g, rest).unwrap().0;
                }
            }
        }
        self.enter(g);
    }

    /// Die Sperre abgeben und nichts mehr tun.
    pub fn park(&self) -> ! {
        self.release();
        loop {
            std::thread::park();
        }
    }

    /// Der Thread `id` hat geendet oder hält für immer an. Liefert die wartende Aufgabe seines
    /// Pools oder Bereichs, die jetzt anläuft (R-16.25, R-16.28).
    pub fn finish(&'static self, id: i64, result: Option<Result<Value, (Value, Vec<String>)>>) -> Option<Pending> {
        let st = self.st();
        let mut next = None;
        st.alive -= 1;
        st.waiting.remove(&id);
        st.external.remove(&id);
        let mut group = None;
        if let Some(t) = st.threads.get_mut(&id) {
            t.result = result;
            t.done = true;
            group = t.group;
        }
        if let Some(gid) = group {
            if let Some(g) = st.groups.get_mut(&gid) {
                g.unfinished -= 1;
                g.running -= 1;
                next = g.queue.pop_front();
                if next.is_some() {
                    g.running += 1;
                    st.alive += 1;
                } else if g.released && g.unfinished == 0 {
                    st.groups.remove(&gid);
                }
            }
        }
        self.bump();
        next
    }

    /// Nachdem ein Thread bei einem Abbruch geendet hat (R-16.6): Der erste, der hier ankommt,
    /// beendet das Programm, sobald kein Thread mehr abgewickelt wird.
    pub fn watch(&'static self, release: bool) -> ! {
        if std::mem::replace(&mut self.st().watching, true) {
            self.park();
        }
        let mut since: Option<Instant> = None;
        loop {
            let seen = self.generation();
            let st = self.st();
            if st.alive == 0 {
                break;
            }
            let mut timeout = None;
            if st.alive <= st.external.len() {
                let rest = GRACE.saturating_sub(since.get_or_insert_with(Instant::now).elapsed());
                if rest.is_zero() {
                    break;
                }
                timeout = Some(rest);
            } else {
                since = None;
            }
            self.wait_change(seen, timeout);
        }
        let st = self.st();
        let mut exit = 2;
        if let Some(first) = st.first_fatal.as_ref() {
            if first.name == "InvariantViolation" {
                exit = 3;
                st.console.write_stderr(&format!("Internal error (invariant checking): {}\n", first.msg));
            } else {
                self.report_fatal(first.name, &first.msg, &first.trace, release);
            }
        }
        self.end(exit);
        loop {
            std::thread::park();
        }
    }

    /// Meldung und Stapel eines Programmfehlers. Liest niemand mehr, was das Programm schreibt,
    /// endet es ohne Meldung (R-13.21), wenn nicht beim Aufräumen noch etwas dazukam.
    pub fn report_fatal(&'static self, name: &str, msg: &str, trace: &[String], release: bool) {
        if name == "OutputError" && msg == crate::OUTPUT_CLOSED {
            return;
        }
        let console = &mut self.st().console;
        console.write_stderr(&format!("{name}: {msg}\n"));
        if !release {
            for t in trace {
                console.write_stderr(&format!("    at {t}\n"));
            }
        }
    }

    /// Ende des Programms: liefert sein Ergebnis und ob keiner seiner Threads mehr etwas ausführt.
    /// Die Sperre bleibt gehalten, damit kein Thread weiterläuft, der jetzt noch aus einem Aufruf
    /// zurückkehrt.
    pub fn end(&'static self, exit: i32) {
        let st = self.st();
        st.procs.kill_all();
        let alone = st.alive <= 1 && st.external.is_empty() && st.halted.is_empty();
        if alone {
            st.literals = Vec::new();
        }
        let (stdout, stderr) = std::mem::replace(&mut st.console, Console::Stdio).into_output();
        let _ = st.outcome.send((Outcome { stdout, stderr, exit }, alone));
    }
}
