//! C-Anbindung im Interpreter (Kapitel 15): lädt die C-Bibliotheken eines Programms vor
//! `main` (R-15.12) oder beim ersten Gebrauch (optionale Bibliotheken, R-15.22), baut
//! Bibliotheken aus Quellen (R-15.20), ruft Methoden von extern-Klassen über libffi auf
//! (R-15.6 bis R-15.11), gibt Handles mit ihrer Freigabefunktion frei (R-15.10) und stellt
//! die Funktionszeiger für Rückrufe bereit (R-15.24 bis R-15.26).

use libffi::middle::{Arg, Cif, CodePtr, Type};
use libloading::Library;
use cres_sema::defs::Program;
use cres_sema::project::NativeLib;
use cres_sema::ty::DefId;
use std::cell::RefCell;
use std::collections::HashMap;
use std::ffi::c_void;
use std::path::{Path, PathBuf};

pub use libffi::low::ffi_cif;
pub use libffi::middle::Closure;

/// Dateiname einer C-Bibliothek auf dieser Plattform (R-15.4).
pub fn file_name(lib: &str) -> String {
    if cfg!(windows) {
        format!("{lib}.dll")
    } else if cfg!(target_os = "macos") {
        format!("lib{lib}.dylib")
    } else {
        format!("lib{lib}.so")
    }
}

/// Zustand einer optionalen Bibliothek (R-15.22)
enum Lazy {
    Pending,
    Loaded,
    Missing(String),
}

/// Geladene Bibliotheken und aufgelöste Symbole eines Programms.
pub struct Natives {
    libs: RefCell<Vec<Library>>,
    /// (extern-Klasse, Methode) → Adresse der C-Funktion
    funcs: RefCell<HashMap<(DefId, String), usize>>,
    /// Handle-Typ → Adresse der Freigabefunktion
    frees: RefCell<HashMap<DefId, usize>>,
    optional: RefCell<HashMap<String, Lazy>>,
    /// Bibliothek → geladene Datei
    files: RefCell<HashMap<String, String>>,
}

/// Ordner, in denen die Bibliothek einer Deklaration zuerst gesucht wird: `nativePaths` des
/// Projekts mit der Deklaration, dann die des Programms (R-15.4).
fn search_dirs(p: &Program, def: DefId) -> Vec<PathBuf> {
    let mut dirs = p.ws.projects[p.defs[def].project].native_paths.clone();
    if let Some(prog) = p.ws.projects.iter().find(|x| !x.is_std) {
        for d in &prog.native_paths {
            if !dirs.contains(d) {
                dirs.push(d.clone());
            }
        }
    }
    dirs
}

/// Eintrag in `nativeLibraries` für die Bibliothek der Deklaration `def`.
fn entry(p: &Program, def: DefId) -> Option<&NativeLib> {
    let lib = &p.defs[def].ext.as_ref()?.lib;
    p.ws.projects[p.defs[def].project].native_libs.iter().find(|n| &n.name == lib)
}

/// Symbole, die die extern-Deklarationen des Projekts `proj` für die Bibliothek `lib` nennen.
fn extern_symbols(p: &Program, proj: usize, lib: &str) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    for d in &p.defs {
        let Some(ext) = &d.ext else { continue };
        if d.project != proj || ext.lib != lib {
            continue;
        }
        let names: Vec<String> = match &ext.handle_free {
            Some(free) => vec![free.clone()],
            None => d.methods.iter().map(|m| m.name.clone()).collect(),
        };
        for n in names {
            if !out.contains(&n) {
                out.push(n);
            }
        }
    }
    out
}

/// Pfad für den C-Compiler: ohne das Präfix `\\?\` von Windows.
fn plain(p: &Path) -> String {
    let s = p.to_string_lossy();
    s.strip_prefix(r"\\?\").unwrap_or(&s).to_string()
}

/// Baut die Bibliothek `n` aus ihren Quellen zu einer gemeinsam genutzten Bibliothek (R-15.20)
/// und liefert ihren Ordner. Er heißt nach allem, wovon sie abhängt (Quellen, Kopfdateien, Schalter,
/// Symbole): Neu gebaut wird nur, wenn sich davon etwas geändert hat, und ein Programm, das die alte
/// Fassung noch benutzt, stört dabei nicht.
fn build_shared(project_dir: &Path, n: &NativeLib, symbols: &[String]) -> Result<PathBuf, String> {
    use cres_sema::registry::sha256_hex;
    static BUILDING: std::sync::Mutex<()> = std::sync::Mutex::new(());
    let _guard = BUILDING.lock().unwrap_or_else(|e| e.into_inner());
    let mut key = format!(
        "2|{}|sources {}|include {}|defines {}|libs {}|symbols {}",
        project_dir.to_string_lossy().to_lowercase(),
        n.relative(&n.sources).join(" "),
        n.relative(&n.include).join(" "),
        n.defines.join(" "),
        n.libs.join(" "),
        symbols.join(" ")
    );
    for f in n.covered_files() {
        let sum = std::fs::read(n.project_dir.join(&f)).map(|b| sha256_hex(&b)).unwrap_or_default();
        key.push_str(&format!("|{f} {sum}"));
    }
    let id = &sha256_hex(key.as_bytes())[..16];
    let out_dir = std::env::temp_dir().join("cresc-native").join(id).join(&n.name);
    let target = out_dir.join(file_name(&n.name));
    if target.is_file() {
        return Ok(out_dir);
    }
    let work = out_dir.join(format!("work-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&work);
    std::fs::create_dir_all(&work).map_err(|e| format!("Cannot create {}: {e}", work.display()))?;
    let built = work.join(file_name(&n.name));
    let result = compile_shared(n, symbols, &work, &built).and_then(|()| match std::fs::rename(&built, &target) {
        // Hat sie ein gleichzeitiger Lauf schon abgelegt und benutzt sie, gilt seine
        Err(e) if !target.is_file() => Err(format!("Cannot write {} ({e})", target.display())),
        _ => Ok(()),
    });
    let _ = std::fs::remove_dir_all(&work);
    result.map(|()| out_dir)
}

/// Ruft den C-Compiler (`cl` bzw. `cc` aus der Umgebung) für die Bibliothek `n` auf.
fn run_compiler(n: &NativeLib, args: &[String], work: &Path) -> Result<(), String> {
    let tool = if cfg!(windows) { "cl" } else { "cc" };
    let o = std::process::Command::new(tool)
        .current_dir(work)
        .args(args)
        .output()
        .map_err(|e| format!("Cannot run the C compiler {tool} for the C library \"{}\": {e}", n.name))?;
    if o.status.success() {
        return Ok(());
    }
    let text = format!("{}{}", String::from_utf8_lossy(&o.stdout), String::from_utf8_lossy(&o.stderr));
    Err(format!(
        "C compiler failed for the C library \"{}\" ({tool}, exit code {}):\n{}",
        n.name,
        o.status.code().unwrap_or(-1),
        text.trim()
    ))
}

/// Übersetzt jede Quelle für sich in eine durchgezählte Objektdatei, denn zwei Quellen können gleich
/// heißen, und bindet sie zu `built`.
fn compile_shared(n: &NativeLib, symbols: &[String], work: &Path, built: &Path) -> Result<(), String> {
    let win = cfg!(windows);
    let words = |list: &[&str]| list.iter().map(|x| x.to_string()).collect::<Vec<String>>();
    let mut flags = words(if win { &["/nologo", "/std:c17", "/utf-8", "/O2"] } else { &["-std=gnu17", "-O2", "-fPIC"] });
    for x in &n.include {
        flags.push(if win { "/I" } else { "-I" }.to_string());
        flags.push(plain(x));
    }
    for x in &n.defines {
        flags.push(format!("{}{x}", if win { "/D" } else { "-D" }));
    }
    let mut args = words(if win { &["/nologo"] } else { &[] });
    for (k, src) in n.sources.iter().enumerate() {
        let obj = work.join(format!("{k}{}", if win { ".obj" } else { ".o" })).display().to_string();
        let mut a = flags.clone();
        a.push(if win { "/c" } else { "-c" }.to_string());
        a.push(plain(src));
        if win {
            a.push(format!("/Fo{obj}"));
        } else {
            a.extend(["-o".to_string(), obj.clone()]);
        }
        run_compiler(n, &a, work)?;
        args.push(obj);
    }
    if win {
        let def: String = std::iter::once("EXPORTS\n".to_string()).chain(symbols.iter().map(|s| format!("    {s}\n"))).collect();
        let def_file = work.join(format!("{}.def", n.name));
        std::fs::write(&def_file, def).map_err(|e| e.to_string())?;
        args.push("/LD".to_string());
        args.push(format!("/Fe{}", built.display()));
        args.push("/link".to_string());
        args.push(format!("/DEF:{}", def_file.display()));
        args.extend(n.libs.iter().map(|l| format!("{l}.lib")));
    } else {
        args.extend(["-shared".to_string(), "-o".to_string(), built.display().to_string()]);
        if cfg!(target_os = "linux") {
            // Sichtbar sind nur die Symbole der Deklarationen, und die Bibliothek ruft ihre eigenen
            // Funktionen, auch wenn der Prozess gleichnamige enthält
            let shown = if symbols.is_empty() { String::new() } else { format!("global:\n    {};\n", symbols.join(";\n    ")) };
            let map = work.join(format!("{}.map", n.name));
            std::fs::write(&map, format!("{{\n{shown}local:\n    *;\n}};\n")).map_err(|e| e.to_string())?;
            args.push(format!("-Wl,--version-script={}", map.display()));
            args.push("-Wl,-Bsymbolic".to_string());
        }
        args.extend(n.libs.iter().map(|l| format!("-l{l}")));
    }
    run_compiler(n, &args, work)
}

/// Lädt alle Bibliotheken und löst jedes deklarierte Symbol auf (R-15.12, V-15.5); optionale
/// Bibliotheken werden nur vermerkt (R-15.22). Der Fehler ist die Meldung für `NativeError`
/// bzw. den Fehler beim Bauen, mit der Deklaration, an der er auftrat.
pub fn load(p: &Program) -> Result<Natives, (String, DefId)> {
    let n = Natives {
        libs: RefCell::new(Vec::new()),
        funcs: RefCell::new(HashMap::new()),
        frees: RefCell::new(HashMap::new()),
        optional: RefCell::new(HashMap::new()),
        files: RefCell::new(HashMap::new()),
    };
    let mut seen: Vec<&str> = Vec::new();
    for (def, d) in p.defs.iter().enumerate() {
        let Some(ext) = &d.ext else { continue };
        if seen.contains(&ext.lib.as_str()) {
            continue;
        }
        seen.push(&ext.lib);
        if entry(p, def).is_some_and(|e| e.optional) {
            n.optional.borrow_mut().insert(ext.lib.clone(), Lazy::Pending);
            continue;
        }
        n.load_lib(p, &ext.lib)?;
    }
    Ok(n)
}

impl Natives {
    /// Lädt die Bibliothek `lib` und löst die Symbole aller ihrer Deklarationen auf. Mit einem
    /// Eintrag in nativeLibraries: der Ordner der gebauten Bibliothek zuerst (R-15.20), die
    /// Dateinamen aus files der Reihe nach, jeder erst in den Ordnern, dann über die Suche des
    /// Systems (R-15.21).
    fn load_lib(&self, p: &Program, lib: &str) -> Result<(), (String, DefId)> {
        let mut li: Option<usize> = None;
        let mut funcs = Vec::new();
        let mut frees = Vec::new();
        let mut used = String::new();
        for (def, d) in p.defs.iter().enumerate() {
            let Some(ext) = &d.ext else { continue };
            if ext.lib != lib {
                continue;
            }
            if li.is_none() {
                let mut dirs = Vec::new();
                let mut files = Vec::new();
                if let Some(e) = entry(p, def) {
                    if e.built() {
                        let proj = &p.ws.projects[d.project];
                        let symbols = extern_symbols(p, d.project, lib);
                        dirs.push(build_shared(&proj.dir, e, &symbols).map_err(|m| (m, def))?);
                    }
                    files = e.files.clone();
                }
                if files.is_empty() {
                    files.push(file_name(lib));
                }
                dirs.extend(search_dirs(p, def));
                let mut loaded = None;
                let mut last = String::new();
                for file in &files {
                    let found = dirs.iter().map(|dir| dir.join(file)).find(|path| path.is_file());
                    // SAFETY: Das Laden führt Initialisierungscode der Bibliothek aus; das Projekt
                    // hat C-Code ausdrücklich zugelassen (R-15.13, R-15.14, R-15.16).
                    let mut r = match &found {
                        Some(path) => unsafe { Library::new(path) },
                        None => unsafe { Library::new(file) },
                    };
                    if r.is_err() && found.is_some() {
                        r = unsafe { Library::new(file) };
                    }
                    match r {
                        Ok(l) => {
                            used = match (&found, cfg!(windows)) {
                                (Some(path), _) => path.to_string_lossy().replace('\\', "/"),
                                (None, _) => file.clone(),
                            };
                            loaded = Some(l);
                            break;
                        }
                        Err(e) => last = load_error(&e),
                    }
                }
                let Some(l) = loaded else {
                    return Err((format!("Cannot load C library \"{lib}\" ({}): {last}", files.join(", ")), def));
                };
                let mut libs = self.libs.borrow_mut();
                libs.push(l);
                li = Some(libs.len() - 1);
            }
            let libs = self.libs.borrow();
            let lookup = |name: &str| -> Result<usize, (String, DefId)> {
                let mut sym = name.as_bytes().to_vec();
                sym.push(0);
                // SAFETY: Es wird nur die Adresse gelesen, nicht aufgerufen.
                unsafe {
                    libs[li.unwrap()]
                        .get::<*mut c_void>(&sym)
                        .map(|s| *s as usize)
                        .map_err(|_| (format!("Symbol {name} not found in C library \"{lib}\""), def))
                }
            };
            match &ext.handle_free {
                Some(free) => frees.push((def, lookup(free)?)),
                None => {
                    for m in &d.methods {
                        funcs.push(((def, m.name.clone()), lookup(&m.name)?));
                    }
                }
            }
        }
        // erst jetzt eintragen: Von einer halb geladenen Bibliothek bleibt nichts.
        self.funcs.borrow_mut().extend(funcs);
        self.frees.borrow_mut().extend(frees);
        self.files.borrow_mut().insert(lib.to_string(), used);
        Ok(())
    }

    /// Optionale Bibliothek (R-15.22): beim ersten Aufruf oder bei der ersten Frage laden.
    /// `None`, wenn `lib` keine optionale Bibliothek des Programms ist; sonst, ob sie
    /// verfügbar ist.
    pub fn optional(&self, p: &Program, lib: &str) -> Option<bool> {
        let pending = match self.optional.borrow().get(lib)? {
            Lazy::Pending => true,
            Lazy::Loaded => return Some(true),
            Lazy::Missing(_) => return Some(false),
        };
        debug_assert!(pending);
        let state = match self.load_lib(p, lib) {
            Ok(()) => Lazy::Loaded,
            Err((msg, _)) => Lazy::Missing(msg),
        };
        let ok = matches!(state, Lazy::Loaded);
        self.optional.borrow_mut().insert(lib.to_string(), state);
        Some(ok)
    }

    /// Meldung, warum die optionale Bibliothek nicht verfügbar ist.
    pub fn problem(&self, lib: &str) -> Option<String> {
        match self.optional.borrow().get(lib) {
            Some(Lazy::Missing(m)) => Some(m.clone()),
            _ => None,
        }
    }

    /// Die geladene Datei der Bibliothek.
    pub fn file(&self, lib: &str) -> Option<String> {
        self.files.borrow().get(lib).cloned()
    }

    /// Adresse der C-Funktion; eine optionale Bibliothek wird dafür geladen. Der Fehler ist
    /// die Meldung, warum die Bibliothek nicht verfügbar ist, oder leer, wenn das Symbol fehlt.
    pub fn func(&self, p: &Program, def: DefId, name: &str) -> Result<usize, String> {
        let key = (def, name.to_string());
        if let Some(&a) = self.funcs.borrow().get(&key) {
            return Ok(a);
        }
        let Some(ext) = &p.defs[def].ext else { return Err(String::new()) };
        match self.optional(p, &ext.lib) {
            Some(true) => self.funcs.borrow().get(&key).copied().ok_or_else(String::new),
            Some(false) => Err(self.problem(&ext.lib).unwrap_or_default()),
            None => Err(String::new()),
        }
    }

    /// Adresse der Freigabefunktion eines Handle-Typs.
    pub fn free_addr(&self, def: DefId) -> Option<usize> {
        self.frees.borrow().get(&def).copied()
    }
}

/// Ruft die Freigabefunktion `f` eines Handle-Typs mit `ptr` auf.
pub fn call_free(f: usize, ptr: usize) {
    let cif = Cif::new([Type::pointer()], Type::void());
    let p = ptr as *mut c_void;
    // SAFETY: Signatur void f(void*) nach R-15.5; der Zeiger stammt aus C (R-15.10).
    unsafe { cif.call::<()>(CodePtr::from_ptr(f as *const c_void), &[Arg::new(&p)]) }
}

/// Meldung des Systems zu einer Bibliothek, die sich nicht laden ließ, wie in der nativen
/// Laufzeit: unter Windows die Fehlernummer, sonst der Text von dlerror.
fn load_error(e: &libloading::Error) -> String {
    if cfg!(windows) {
        let text = format!("{e:?}");
        if let Some(at) = text.find("code: ") {
            let digits: String = text[at + 6..].chars().take_while(|c| c.is_ascii_digit()).collect();
            if !digits.is_empty() {
                return format!("error {digits}");
            }
        }
    }
    e.to_string()
}

/// Typ in C zu einer Art des Rückgabewerts; für Parameter eines Rückrufs dieselben Arten.
pub fn c_type(k: CRet) -> Type {
    match k {
        CRet::Void => Type::void(),
        CRet::I8 => Type::i8(),
        CRet::I16 => Type::i16(),
        CRet::I32 => Type::i32(),
        CRet::I64 => Type::i64(),
        CRet::U8 => Type::u8(),
        CRet::U16 => Type::u16(),
        CRet::U32 => Type::u32(),
        CRet::U64 => Type::u64(),
        CRet::F32 => Type::f32(),
        CRet::F64 => Type::f64(),
        CRet::Ptr => Type::pointer(),
    }
}

/// Aufrufbeschreibung eines Rückrufs `R (*)(void* ctx, P…)` (R-15.25).
pub fn callback_cif(params: &[CRet], ret: CRet) -> Cif {
    let mut types = vec![Type::pointer()];
    types.extend(params.iter().map(|k| c_type(*k)));
    Cif::new(types, c_type(ret))
}

/// Ein Argument in seiner C-Form.
pub enum CVal {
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
    Ptr(*mut c_void),
    Size(usize),
}

impl CVal {
    fn ty(&self) -> Type {
        match self {
            CVal::I8(_) => Type::i8(),
            CVal::I16(_) => Type::i16(),
            CVal::I32(_) => Type::i32(),
            CVal::I64(_) => Type::i64(),
            CVal::U8(_) => Type::u8(),
            CVal::U16(_) => Type::u16(),
            CVal::U32(_) => Type::u32(),
            CVal::U64(_) => Type::u64(),
            CVal::F32(_) => Type::f32(),
            CVal::F64(_) => Type::f64(),
            CVal::Ptr(_) => Type::pointer(),
            CVal::Size(_) => Type::usize(),
        }
    }

    fn arg(&self) -> Arg {
        match self {
            CVal::I8(v) => Arg::new(v),
            CVal::I16(v) => Arg::new(v),
            CVal::I32(v) => Arg::new(v),
            CVal::I64(v) => Arg::new(v),
            CVal::U8(v) => Arg::new(v),
            CVal::U16(v) => Arg::new(v),
            CVal::U32(v) => Arg::new(v),
            CVal::U64(v) => Arg::new(v),
            CVal::F32(v) => Arg::new(v),
            CVal::F64(v) => Arg::new(v),
            CVal::Ptr(v) => Arg::new(v),
            CVal::Size(v) => Arg::new(v),
        }
    }
}

/// Art des Rückgabewerts in C.
#[derive(Clone, Copy)]
pub enum CRet {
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
    Ptr,
}

/// Rückgabewert in seiner C-Form.
pub enum CResult {
    Void,
    I(i64),
    U(u64),
    F32(f32),
    F64(f64),
    Ptr(usize),
}

/// Ruft die C-Funktion an `addr` auf.
///
/// # Safety
/// Die Funktion muss die Signatur haben, die sich aus `args` und `ret` ergibt (R-15.16).
pub unsafe fn call(addr: usize, args: &[CVal], ret: CRet) -> CResult {
    let cif = Cif::new(args.iter().map(CVal::ty), c_type(ret));
    let argv: Vec<Arg> = args.iter().map(CVal::arg).collect();
    let f = CodePtr::from_ptr(addr as *const c_void);
    // SAFETY: siehe oben
    unsafe {
        match ret {
            CRet::Void => {
                cif.call::<()>(f, &argv);
                CResult::Void
            }
            CRet::I8 => CResult::I(cif.call::<i8>(f, &argv) as i64),
            CRet::I16 => CResult::I(cif.call::<i16>(f, &argv) as i64),
            CRet::I32 => CResult::I(cif.call::<i32>(f, &argv) as i64),
            CRet::I64 => CResult::I(cif.call::<i64>(f, &argv)),
            CRet::U8 => CResult::U(cif.call::<u8>(f, &argv) as u64),
            CRet::U16 => CResult::U(cif.call::<u16>(f, &argv) as u64),
            CRet::U32 => CResult::U(cif.call::<u32>(f, &argv) as u64),
            CRet::U64 => CResult::U(cif.call::<u64>(f, &argv)),
            CRet::F32 => CResult::F32(cif.call::<f32>(f, &argv)),
            CRet::F64 => CResult::F64(cif.call::<f64>(f, &argv)),
            CRet::Ptr => CResult::Ptr(cif.call::<*mut c_void>(f, &argv) as usize),
        }
    }
}
