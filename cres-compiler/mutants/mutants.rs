//! Weiche und Stapellauf der Mutanten von cresc (mutate_batch.py): Hinter jeder geänderten Funktion steht je Mutant
//! eine Kopie; welche läuft, sagt eine Nummer, aus der Datei mutant.txt neben dem Programm (fehlt sie: 0, alles wie
//! heute) oder im Stapellauf aus der Anfrage. Steht nur in der Kopie der Quellen, aus der der Compiler mit allen
//! Mutanten entsteht. Anfragen und Antworten von `cresc mutants STD` wie in MutantRun.cres:
//!   messages PFAD NUMMERN      Meldungen
//!   std PFAD NUMMERN           Rümpfe der Standardbibliothek
//!   notes PFAD NUMMERN GANZ    Meldungen und Angaben für den Interpreter; GANZ: Mutanten, die die Rümpfe der
//!                              Standardbibliothek ändern (aus der Anfrage std), also immer den ganzen Weg

use crate::defs::Program;
use crate::project::Workspace;
use crate::ty::ParamId;
use crate::Diag;
use cres_syntax::Span;
use std::io::{BufRead, Write};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicI64, AtomicU64, Ordering::Relaxed};

include!("mutants_table.rs");

static RUNS: [AtomicBool; FUNCTIONS] = {
    #[allow(clippy::declare_interior_mutable_const)]
    const FALSE: AtomicBool = AtomicBool::new(false);
    [FALSE; FUNCTIONS]
};
static ACTIVE: AtomicI64 = AtomicI64::new(-1);
/// Rechenzeit in ms, bei der der laufende Mutant begonnen hat
static BEGAN: AtomicU64 = AtomicU64::new(0);
static WATCHED: AtomicBool = AtomicBool::new(false);

/// An jeder Weiche: vermerkt die Funktion und liefert die Nummer des Mutanten.
pub fn number(function: usize) -> i64 {
    RUNS[function].store(true, Relaxed);
    let n = ACTIVE.load(Relaxed);
    if n >= 0 {
        return n;
    }
    let file = std::env::current_exe().ok().map(|p| p.with_file_name("mutant.txt"));
    let n = file.and_then(|f| std::fs::read_to_string(f).ok()).and_then(|t| t.trim().parse().ok()).unwrap_or(0);
    set(n);
    n
}

fn set(n: i64) {
    BEGAN.store(if ACTIVE.load(Relaxed) < 0 { 0 } else { usage().0 }, Relaxed);
    ACTIVE.store(n, Relaxed);
    if n > 0 && !WATCHED.swap(true, Relaxed) {
        std::thread::spawn(watch);
    }
}

fn clear() {
    RUNS.iter().for_each(|r| r.store(false, Relaxed));
}

/// Ist die Funktion des Mutanten `n` seit `clear` gelaufen?
fn ran(n: i64) -> bool {
    RUNS[FUNCTION[n as usize] as usize].load(Relaxed)
}

/// Ein Mutant kann den Compiler endlos rechnen lassen. Braucht er mehr als MUT_LIMIT Sekunden Rechenzeit oder MUT_GB
/// Gigabyte, endet der Prozess selbst (97, 98), auch wenn niemand mehr auf ihn wartet.
fn watch() {
    let get = |name: &str, usual: f64| std::env::var(name).ok().and_then(|s| s.parse().ok()).unwrap_or(usual);
    let (limit, size) = (get("MUT_LIMIT", 30.0), get("MUT_GB", 2.0));
    loop {
        std::thread::sleep(std::time::Duration::from_millis(50));
        let n = ACTIVE.load(Relaxed);
        let began = BEGAN.load(Relaxed);
        let (time, memory) = usage();
        if n > 0 && time.saturating_sub(began) as f64 > limit * 1000.0 {
            eprintln!("mutant {n}: more than {limit} s of computing time");
            std::process::exit(97);
        }
        if n > 0 && memory > size {
            eprintln!("mutant {n}: more than {size} GB");
            std::process::exit(98);
        }
    }
}

/// Rechenzeit in ms und Speicher in GB
#[cfg(windows)]
fn usage() -> (u64, f64) {
    #[repr(C)]
    struct Memory {
        size: u32,
        faults: u32,
        values: [usize; 8],
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn GetCurrentProcess() -> isize;
        fn GetProcessTimes(process: isize, created: *mut u64, ended: *mut u64, kernel: *mut u64, user: *mut u64) -> i32;
        fn K32GetProcessMemoryInfo(process: isize, memory: *mut Memory, size: u32) -> i32;
    }
    let (mut created, mut ended, mut kernel, mut user) = (0, 0, 0, 0);
    let mut m = Memory { size: std::mem::size_of::<Memory>() as u32, faults: 0, values: [0; 8] };
    unsafe {
        GetProcessTimes(GetCurrentProcess(), &mut created, &mut ended, &mut kernel, &mut user);
        K32GetProcessMemoryInfo(GetCurrentProcess(), &mut m, m.size);
    }
    // PagefileUsage ist der siebte Wert
    ((kernel + user) / 10_000, m.values[6] as f64 / (1u64 << 30) as f64)
}

#[cfg(not(windows))]
fn usage() -> (u64, f64) {
    let read = |f: &str| std::fs::read_to_string(f).unwrap_or_default();
    // hinter dem Namen in Klammern: utime und stime sind die Felder 12 und 13, in Hundertstelsekunden
    let stat = read("/proc/self/stat");
    let fields: Vec<u64> = stat.rsplit(')').next().unwrap_or("").split_whitespace().map(|x| x.parse().unwrap_or(0)).collect();
    let time = fields.get(11).unwrap_or(&0) + fields.get(12).unwrap_or(&0);
    let pages: f64 = read("/proc/self/statm").split_whitespace().nth(1).and_then(|x| x.parse().ok()).unwrap_or(0.0);
    (time * 10, pages * 4096.0 / (1u64 << 30) as f64)
}

/// Was die Prüfung einer Einheit (Klasse, Mixin oder die main einer Datei) ergibt
#[derive(PartialEq)]
struct Outcome {
    diags: Vec<Diag>,
    edges: Vec<(ParamId, ParamId)>,
    uses: Vec<(usize, Span, ParamId, Option<ParamId>)>,
    untyped: Option<(usize, Span)>,
    notes: String,
}

#[derive(Clone, Copy)]
enum Unit {
    Def(usize),
    Mains(usize),
}

struct Run {
    std_dir: PathBuf,
    path: PathBuf,
    notes: bool,
}

pub fn serve(std_dir: &Path) {
    for line in std::io::stdin().lock().lines().map_while(Result::ok) {
        let f: Vec<&str> = line.split('\t').collect();
        let numbers = |k: usize| f.get(k).map_or(Vec::new(), |s| s.split(',').filter_map(|x| x.parse().ok()).collect::<Vec<i64>>());
        let run = Run { std_dir: std_dir.to_path_buf(), path: PathBuf::from(f[1]), notes: f[0] != "messages" };
        run.bodies(f[0] == "std", &numbers(2), &numbers(3));
        say("end");
    }
}

fn say(text: &str) {
    let mut out = std::io::stdout().lock();
    let _ = writeln!(out, "{text}");
    let _ = out.flush();
}

fn start(n: i64) {
    say(&format!("run {n}"));
    set(n);
}

impl Run {
    /// Der ganze Weg: Laden, Prüfen und die Angaben für den Interpreter
    fn whole(&self) -> String {
        let p = crate::analyze(&self.path, &self.std_dir, false);
        self.text(&p)
    }

    fn text(&self, p: &Program) -> String {
        let mut out: Vec<String> = p.diags.iter().map(|d| d.to_string()).collect();
        if self.notes && p.diags.iter().all(|d| d.warning) {
            out.push(p.rt.text());
        }
        out.join("\n")
    }

    fn unit(&self, p: &mut Program, unit: Unit) -> Outcome {
        p.diags.clear();
        p.nn_edges.clear();
        p.nn_uses.clear();
        p.untyped = None;
        p.rt = Default::default();
        match unit {
            Unit::Def(def) => crate::check_def(p, def, p.defs[def].file),
            Unit::Mains(file) => crate::check_mains(p, file),
        }
        Outcome {
            diags: std::mem::take(&mut p.diags),
            edges: std::mem::take(&mut p.nn_edges),
            uses: std::mem::take(&mut p.nn_uses),
            untyped: p.untyped,
            notes: if self.notes { p.rt.text() } else { String::new() },
        }
    }

    fn bodies(&self, std: bool, list: &[i64], full: &[i64]) {
        set(0);
        clear();
        let mut p = Program::build(Workspace::load_mode(&self.path, &self.std_dir, false));
        // die Schritte nach den Rümpfen (check_non_null, require_types) gehören zum ganzen Weg
        let whole = |p: &mut Program| {
            p.check_non_null();
            p.require_types();
        };
        if !p.ws.treeless {
            whole(&mut p);
        }
        let (mut all, rest): (Vec<i64>, Vec<i64>) = list.iter().partition(|&&n| ran(n) || full.contains(&n));

        let mut units: Vec<Unit> = Vec::new();
        if !p.ws.treeless {
            units.extend((0..p.defs.len()).filter(|&d| p.is_std_file(p.defs[d].file) == std).map(Unit::Def));
            if !std {
                units.extend((0..p.ws.files.len()).filter(|&f| !p.is_std_file(f)).map(Unit::Mains));
            }
        }
        let mut touched: Vec<Vec<usize>> = vec![Vec::new(); rest.len()];
        let mut was = Vec::new();
        for (i, &u) in units.iter().enumerate() {
            clear();
            was.push(self.unit(&mut p, u));
            for (k, &n) in rest.iter().enumerate() {
                if ran(n) {
                    touched[k].push(i);
                }
            }
        }
        for (k, &n) in rest.iter().enumerate() {
            if touched[k].is_empty() {
                continue;
            }
            start(n);
            for &i in &touched[k] {
                let now = self.unit(&mut p, units[i]);
                if now != was[i] {
                    if std {
                        say(&format!("diff {n} std"));
                    } else if !self.notes && now.diags != was[i].diags {
                        say(&format!("diff {n} messages"));
                    } else {
                        // Nur die Angaben sind anders: Ob es darauf ankommt, zeigt der ganze Weg
                        all.push(n);
                    }
                    break;
                }
            }
        }
        set(0);
        if units.iter().enumerate().any(|(i, &u)| self.unit(&mut p, u) != was[i]) {
            say(&format!("trace {}", rest.len()));
        }
        if std || all.is_empty() {
            return;
        }
        drop(p);
        let before = self.whole();
        for &n in &all {
            start(n);
            if self.whole() != before {
                say(&format!("diff {n} messages"));
            }
        }
        set(0);
        if self.whole() != before {
            say(&format!("trace {}", all.len()));
        }
    }
}
