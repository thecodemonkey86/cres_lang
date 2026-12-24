//! Speichermangel (R-12.10): Das Programm endet mit `OutOfMemoryError` und Exit-Code 2, ohne
//! Aufräumen und ohne Stacktrace. Was ein Programm mit einer einzigen Zahl verlangt (die Breite von
//! `Fmt::padLeft`), prüft `filler` und beendet nur diesen Lauf; scheitert irgendeine andere
//! Anforderung, endet der Prozess in `Memory`.
use crate::world::World;
use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;
use std::sync::atomic::{AtomicPtr, Ordering};

pub(crate) const NAME: &str = "OutOfMemoryError";
pub(crate) const MESSAGE: &str = "Not enough memory";
const LINE: &str = "OutOfMemoryError: Not enough memory\n";

thread_local! {
    /// Eine Anforderung läuft, deren Scheitern der Aufrufer selbst behandelt.
    static TRYING: Cell<bool> = const { Cell::new(false) };
}

/// Vorrat für das Ende ohne Speicher: Unter Windows braucht auch das Wachsen des Stacks welchen;
/// fehlt er, endet der Prozess mit dem Code eines Stacküberlaufs.
static SPARE: AtomicPtr<u8> = AtomicPtr::new(std::ptr::null_mut());
const SPARE_LAYOUT: Layout = Layout::new::<[u64; 1 << 17]>();

/// Speicherverwaltung von `cresc`: die des Systems; nur bricht Rust ohne Speicher mit einer
/// eigenen Meldung und dem Exit-Code eines Absturzes ab.
pub struct Memory;

fn given(p: *mut u8) -> *mut u8 {
    if p.is_null() && !TRYING.try_with(Cell::get).unwrap_or(false) {
        use std::io::Write;
        let spare = SPARE.swap(std::ptr::null_mut(), Ordering::AcqRel);
        if !spare.is_null() {
            // SAFETY: mit demselben Layout in `ended_by` angefordert, durch `swap` nur einmal
            unsafe { System.dealloc(spare, SPARE_LAYOUT) };
        }
        let _ = std::io::stderr().write_all(LINE.as_bytes());
        std::process::exit(2);
    }
    p
}

// SAFETY: Alle Aufrufe gehen unverändert an `System`.
unsafe impl GlobalAlloc for Memory {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        given(unsafe { System.alloc(layout) })
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        given(unsafe { System.alloc_zeroed(layout) })
    }
    unsafe fn realloc(&self, p: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        given(unsafe { System.realloc(p, layout, size) })
    }
    unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
        unsafe { System.dealloc(p, layout) }
    }
}

/// Damit wickelt Rust den Thread ab; das Programm merkt davon nichts.
pub(crate) struct OutOfMemory;

/// `n`-mal das ASCII-Zeichen `c`.
pub(crate) fn filler(c: char, n: usize) -> String {
    let mut s = String::new();
    TRYING.set(true);
    let ok = s.try_reserve_exact(n).is_ok();
    TRYING.set(false);
    if !ok {
        std::panic::resume_unwind(Box::new(OutOfMemory));
    }
    s.extend(std::iter::repeat_n(c, n));
    s
}

/// Führt `main` aus; Exit-Code 2 bei Speichermangel.
pub(crate) fn ended_by(w: &'static World, main: impl FnOnce() -> i32) -> i32 {
    // SAFETY: Das Layout ist nicht leer. Ein Vorrat reicht dem Prozess für alle Läufe.
    let spare = unsafe { System.alloc(SPARE_LAYOUT) };
    if SPARE.compare_exchange(std::ptr::null_mut(), spare, Ordering::AcqRel, Ordering::Relaxed).is_err() {
        // SAFETY: eben mit demselben Layout angefordert (ein leerer Zeiger ersetzt immer)
        unsafe { System.dealloc(spare, SPARE_LAYOUT) };
    }
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(main)).unwrap_or_else(|e| {
        if !e.is::<OutOfMemory>() {
            std::panic::resume_unwind(e);
        }
        end_process(w);
        w.st().console.write_stderr(LINE);
        w.cancel.store(true, Ordering::Relaxed);
        2
    })
}

/// Beendet den Prozess, wenn das Programm allein darin läuft (nicht unter `cresc test`).
pub(crate) fn end_process(w: &'static World) {
    let st = w.st();
    if matches!(st.console, crate::console::Console::Stdio) {
        st.procs.kill_all();
        st.console.write_stderr(LINE);
        std::process::exit(2);
    }
}
