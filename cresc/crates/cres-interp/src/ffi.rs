//! C-Anbindung im Interpreter (Kapitel 15): lädt die C-Bibliotheken eines Programms vor
//! `main` (R-15.12) oder beim ersten Gebrauch (optionale Bibliotheken, R-15.22), baut
//! Bibliotheken aus Quellen (R-15.20), ruft Methoden von extern-Klassen über libffi auf
//! (R-15.6 bis R-15.11), gibt Handles mit ihrer Freigabefunktion frei (R-15.10) und stellt
//! die Funktionszeiger für Rückrufe bereit (R-15.24 bis R-15.26).

use libffi::middle::{Arg, Cif, CodePtr, Type};
use libloading::Library;
use cres_sema::defs::Program;
use cres_sema::project::{is_cpp, NativeLib};
use cres_sema::ty::{DefId, Mode, Ty};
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
    /// Bibliothek (Kennung nach `Workspace::library_id`) → Zustand
    optional: RefCell<HashMap<String, Lazy>>,
    /// Bibliothek (Kennung) → geladene Datei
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

/// Kennung der Bibliothek der Deklaration `def`.
fn lib_id(p: &Program, def: DefId) -> String {
    let d = &p.defs[def];
    p.ws.library_id(d.project, d.ext.as_ref().map(|e| e.lib.as_str()).unwrap_or_default())
}

/// Typ in C für eine Hülle (R-15.31): Alle Zeiger sind dort `void*`, denn für den Aufruf zählt
/// nur ihre Größe.
fn guard_type(t: &Ty) -> &'static str {
    use cres_syntax::ast::Primitive as P;
    match t {
        Ty::Void => "void",
        Ty::Prim(k) => match k {
            P::Bool => "bool",
            P::Byte | P::Ui8 => "unsigned char",
            P::I8 => "signed char",
            P::I16 => "short",
            P::I32 => "int",
            P::I64 => "long long",
            P::Ui16 => "unsigned short",
            P::Ui32 => "unsigned int",
            P::Ui64 => "unsigned long long",
            P::F32 => "float",
            P::F64 => "double",
            P::Char | P::String => "void*",
        },
        _ => "void*",
    }
}

const GUARD_API: &str =
    "#ifdef _WIN32\n#define CRES_API\n#else\n#define CRES_API __attribute__((visibility(\"default\")))\n#endif\n";

/// Hülle `cres_cpp_NAME` der C-Funktion NAME: Sie fängt, was die Funktion verlässt, meldet es und
/// liefert 0.
fn guard_function(name: &str, ret: &str, params: &[&str]) -> String {
    let decl: Vec<String> = params.iter().enumerate().map(|(i, t)| format!("{t} a{i}")).collect();
    let args: Vec<String> = (0..params.len()).map(|i| format!("a{i}")).collect();
    let (back, zero) = if ret == "void" { ("", "") } else { ("return ", "        return 0;\n") };
    format!(
        "extern \"C\" {ret} {name}({});\nextern \"C\" CRES_API {ret} cres_cpp_{name}({}) {{\n    try {{\n        \
         {back}::{name}({});\n    }} catch (...) {{\n        cres_cpp_failed(\"{name}\");\n{zero}    }}\n}}\n",
        params.join(", "),
        decl.join(", "),
        args.join(", ")
    )
}

/// C++-Quelle mit den Hüllen aller Funktionen, die das Projekt `proj` für die Bibliothek `lib`
/// deklariert (R-15.31). Gleichwertig zu CppGuard in cres-compiler/front/src/compiler/project.
fn guard_source(p: &Program, proj: usize, lib: &str) -> String {
    let mut out = format!("{GUARD_API}extern \"C\" void cres_cpp_failed(const char* fn);\n");
    let mut done: Vec<&str> = Vec::new();
    for d in &p.defs {
        let Some(ext) = &d.ext else { continue };
        if d.project != proj || ext.lib != lib {
            continue;
        }
        if let Some(free) = &ext.handle_free {
            if !done.contains(&free.as_str()) {
                done.push(free);
                out.push_str(&guard_function(free, "void", &["void*"]));
            }
            continue;
        }
        for m in &d.methods {
            if done.contains(&m.name.as_str()) {
                continue;
            }
            done.push(&m.name);
            let mut params = Vec::new();
            for q in &m.params {
                match &q.ty {
                    Ty::Vector(_) => params.extend(["void*", "decltype(sizeof 0)"]),
                    Ty::Func(..) if q.mode == Mode::Own => params.extend(["void*"; 3]),
                    Ty::Func(..) => params.extend(["void*"; 2]),
                    t => params.push(guard_type(t)),
                }
            }
            out.push_str(&guard_function(&m.name, guard_type(&m.ret.ty()), &params));
        }
    }
    out
}

/// C++-Quelle, die den Text der Exception bestimmt und an die mit `cres_cpp_init` angemeldete
/// Funktion meldet (R-15.31).
fn report_source() -> String {
    let body = r#"
typedef void (*cres_report_fn)(const char* fn, const char* text);
static cres_report_fn cres_report = 0;
extern "C" CRES_API void cres_cpp_init(cres_report_fn f) { cres_report = f; }
extern "C" void cres_cpp_failed(const char* fn) {
    char text[1001];
    bool known = false;
    try {
        throw;
    } catch (const std::exception& e) {
        const char* w = e.what();
        known = w != 0;
        int n = 0;
        for (; w && w[n] && n < 1000; n++) text[n] = w[n];
        text[n] = 0;
    } catch (...) {
    }
    if (cres_report) cres_report(fn, known ? text : 0);
}
"#;
    format!("#include <exception>\n{GUARD_API}{}", body)
}

/// Text aus C++: Jedes Byte, das kein gültiges UTF-8 ergibt, wird zu `?`.
pub fn clean_text(b: &[u8]) -> String {
    let mut out = String::new();
    let mut rest = b;
    loop {
        match std::str::from_utf8(rest) {
            Ok(s) => {
                out.push_str(s);
                return out;
            }
            Err(e) => {
                let (good, bad) = rest.split_at(e.valid_up_to());
                out.push_str(std::str::from_utf8(good).unwrap_or_default());
                out.push('?');
                rest = &bad[1..];
            }
        }
    }
}

/// Umgebungsvariablen, die Compiler und Binder selbst lesen (T-8.4)
const TOOL_ENV: &[&str] = &[
    "CL", "_CL_", "INCLUDE", "EXTERNAL_INCLUDE", "LIB", "LIBPATH", "LINK", "_LINK_", "CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH",
    "LIBRARY_PATH", "SDKROOT", "MACOSX_DEPLOYMENT_TARGET",
];

/// Der C++-Compiler (R-15.30): `cl` unter Windows, sonst `CRES_CXX`, sonst `c++`.
fn cxx() -> String {
    if cfg!(windows) {
        return "cl".to_string();
    }
    std::env::var("CRES_CXX").ok().filter(|x| !x.is_empty()).unwrap_or_else(|| "c++".to_string())
}

/// Schalter für den Standard der C++-Quellen (R-15.30). Für `latest` nimmt cl `/std:c++latest`,
/// bei anderen Compilern ist es der höchste Standard, den der Compiler annimmt.
fn cpp_std(n: &NativeLib) -> Result<String, String> {
    if cfg!(windows) {
        return Ok(format!("/std:c++{}", n.cpp_standard));
    }
    if n.cpp_standard != "latest" {
        return Ok(format!("-std=gnu++{}", n.cpp_standard));
    }
    let tool = cxx();
    for v in ["29", "2d", "26", "2c", "23", "2b", "20"] {
        let flag = format!("-std=gnu++{v}");
        let r = std::process::Command::new(&tool)
            .args([&flag, "-x", "c++", "-fsyntax-only", "-"])
            .stdin(std::process::Stdio::null())
            .output()
            .map_err(|e| format!("Cannot run the C++ compiler {tool}: {e}"))?;
        if r.status.success() {
            return Ok(flag);
        }
    }
    Err(format!("The C++ compiler {tool} accepts no standard newer than C++17 (cppStandard: latest)"))
}

/// Dateiname der gebauten Bibliothek: Verwendet auch ein anderes Projekt ihren Namen, steht das
/// Projekt dabei, denn Windows hält eine geladene DLL gleichen Namens für dieselbe.
fn built_name(p: &Program, project: usize, n: &NativeLib) -> String {
    let other = p.defs.iter().any(|d| d.project != project && d.ext.as_ref().is_some_and(|e| e.lib == n.name));
    file_name(&if other { format!("{}-{}", n.name, p.ws.projects[project].name) } else { n.name.clone() })
}

/// Baut die Bibliothek `n` aus ihren Quellen zu einer gemeinsam genutzten Bibliothek (R-15.20)
/// und liefert ihren Ordner. Er heißt nach allem, wovon sie abhängt (Quellen, Kopfdateien, Schalter,
/// Symbole, Umgebung, bei C++ die Hüllen aus `guard_source`): Neu gebaut wird nur, wenn sich davon
/// etwas geändert hat, und ein Programm, das die alte Fassung noch benutzt, stört dabei nicht.
fn build_shared(p: &Program, project: usize, n: &NativeLib, symbols: &[String]) -> Result<PathBuf, String> {
    use cres_sema::registry::sha256_hex;
    static BUILDING: std::sync::Mutex<()> = std::sync::Mutex::new(());
    let _guard = BUILDING.lock().unwrap_or_else(|e| e.into_inner());
    let include = n.expand(&n.include, "include")?;
    let lib_paths = n.expand(&n.lib_paths, "libPaths")?;
    let guards = if n.has_cpp() { vec![("calls.cpp", guard_source(p, project, &n.name)), ("report.cpp", report_source())] } else { Vec::new() };
    let mut key = format!(
        "3|{}|sources {}|include {}|libPaths {}|defines {}|libs {}|symbols {}",
        p.ws.projects[project].dir.to_string_lossy().to_lowercase(),
        n.relative(&n.sources).join(" "),
        n.relative(&include).join(" "),
        n.relative(&lib_paths).join(" "),
        n.defines.join(" "),
        n.libs.join(" "),
        symbols.join(" ")
    );
    for v in TOOL_ENV {
        if let Ok(x) = std::env::var(v) {
            key.push_str(&format!("|{v}={x}"));
        }
    }
    if n.dynamic_runtime {
        key.push_str("|md");
    }
    if n.has_cpp() {
        key.push_str(&format!("|{}|c++{}", cxx(), n.cpp_standard));
    }
    for (_, text) in &guards {
        key.push_str(&format!("|{}", sha256_hex(text.as_bytes())));
    }
    for f in n.covered_files() {
        let sum = std::fs::read(n.project_dir.join(&f)).map(|b| sha256_hex(&b)).unwrap_or_default();
        key.push_str(&format!("|{f} {sum}"));
    }
    let id = &sha256_hex(key.as_bytes())[..16];
    let out_dir = std::env::temp_dir().join("cresc-native").join(id).join(&n.name);
    let file = built_name(p, project, n);
    let target = out_dir.join(&file);
    if target.is_file() {
        return Ok(out_dir);
    }
    let work = out_dir.join(format!("work-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&work);
    std::fs::create_dir_all(&work).map_err(|e| format!("Cannot create {}: {e}", work.display()))?;
    let built = work.join(&file);
    let result = compile_shared(n, symbols, &include, &lib_paths, &guards, &work, &built).and_then(|()| match std::fs::rename(&built, &target) {
        // Hat sie ein gleichzeitiger Lauf schon abgelegt und benutzt sie, gilt seine
        Err(e) if !target.is_file() => Err(format!("Cannot write {} ({e})", target.display())),
        _ => Ok(()),
    });
    let _ = std::fs::remove_dir_all(&work);
    result.map(|()| out_dir)
}

/// Ruft einen Compiler für die Bibliothek `n` auf: den für C++ oder den für C.
fn run_compiler(n: &NativeLib, cpp: bool, args: &[String], work: &Path) -> Result<(), String> {
    let lang = if cpp { "C++" } else { "C" };
    let tool = if cpp {
        cxx()
    } else if cfg!(windows) {
        "cl".to_string()
    } else {
        "cc".to_string()
    };
    let o = std::process::Command::new(&tool)
        .current_dir(work)
        .args(args)
        .output()
        .map_err(|e| format!("Cannot run the {lang} compiler {tool} for the C library \"{}\": {e}", n.name))?;
    if o.status.success() {
        return Ok(());
    }
    let text = format!("{}{}", String::from_utf8_lossy(&o.stdout), String::from_utf8_lossy(&o.stderr));
    // Ein fertiges Paket ist mit einer anderen Laufzeit gebaut als die Bibliothek (R-15.33)
    let hint = if text.contains("LNK2038") && text.contains("RuntimeLibrary") {
        "\nA C++ library that is already built uses a different runtime. For a library built with /MD give the entry in \
         nativeLibraries shared: true and dynamicRuntime: true; for one built with /MT leave out dynamicRuntime"
    } else {
        ""
    };
    Err(format!(
        "{lang} compiler failed for the C library \"{}\" ({tool}, exit code {}):\n{}{hint}",
        n.name,
        o.status.code().unwrap_or(-1),
        text.trim()
    ))
}

/// Übersetzt jede Quelle für sich in eine durchgezählte Objektdatei, denn zwei Quellen können gleich
/// heißen, bei C++ dazu die Hüllen `guards`, und bindet alles zu `built`.
fn compile_shared(
    n: &NativeLib, symbols: &[String], include: &[PathBuf], lib_paths: &[PathBuf], guards: &[(&str, String)], work: &Path, built: &Path,
) -> Result<(), String> {
    let win = cfg!(windows);
    let cpp = n.has_cpp();
    let words = |list: &[&str]| list.iter().map(|x| x.to_string()).collect::<Vec<String>>();
    let language = |cpp: bool| -> Result<Vec<String>, String> {
        let mut a = match (win, cpp) {
            (true, false) => words(&["/nologo", "/std:c17", "/utf-8", "/O2"]),
            // /EHs statt /EHsc: Sonst nimmt cl an, dass eine Funktion mit extern "C" nichts wirft,
            // und lässt Destruktoren und das try der Hüllen weg (R-15.31)
            (true, true) => words(&["/nologo", "/TP", "/EHs", "/Zc:__cplusplus", &cpp_std(n)?, "/utf-8", "/O2"]),
            (false, false) => words(&["-std=gnu17", "-O2", "-fPIC"]),
            (false, true) => words(&[&cpp_std(n)?, "-O2", "-fPIC"]),
        };
        if win && n.dynamic_runtime {
            a.push("/MD".to_string());
        }
        Ok(a)
    };
    let mut project_flags = Vec::new();
    for x in include {
        project_flags.push(if win { "/I" } else { "-I" }.to_string());
        project_flags.push(plain(x));
    }
    for x in &n.defines {
        project_flags.push(format!("{}{x}", if win { "/D" } else { "-D" }));
    }
    let mut sources: Vec<(PathBuf, bool)> = n.sources.iter().map(|s| (s.clone(), false)).collect();
    for (name, text) in guards {
        let f = work.join(name);
        std::fs::write(&f, text).map_err(|e| e.to_string())?;
        sources.push((f, true));
    }
    let mut args = words(if win { &["/nologo"] } else { &[] });
    if win && n.dynamic_runtime {
        args.push("/MD".to_string());
    }
    for (k, (src, is_guard)) in sources.iter().enumerate() {
        let lang = is_cpp(src);
        let mut a = language(lang)?;
        if *is_guard {
            a.extend(words(if win { &["/w"] } else { &["-w", "-fno-builtin"] }));
        } else {
            a.extend(project_flags.iter().cloned());
        }
        let obj = work.join(format!("{k}{}", if win { ".obj" } else { ".o" })).display().to_string();
        a.push(if win { "/c" } else { "-c" }.to_string());
        a.push(plain(src));
        if win {
            a.push(format!("/Fo{obj}"));
        } else {
            a.extend(["-o".to_string(), obj.clone()]);
        }
        run_compiler(n, lang, &a, work)?;
        args.push(obj);
    }
    let mut exports: Vec<String> = symbols.to_vec();
    if cpp {
        exports = symbols.iter().map(|s| format!("cres_cpp_{s}")).collect();
        exports.push("cres_cpp_init".to_string());
    }
    if win {
        let def: String = std::iter::once("EXPORTS\n".to_string()).chain(exports.iter().map(|s| format!("    {s}\n"))).collect();
        let def_file = work.join(format!("{}.def", n.name));
        std::fs::write(&def_file, def).map_err(|e| e.to_string())?;
        args.push("/LD".to_string());
        args.push(format!("/Fe{}", built.display()));
        args.push("/link".to_string());
        args.push(format!("/DEF:{}", def_file.display()));
        args.extend(lib_paths.iter().map(|d| format!("/LIBPATH:{}", plain(d))));
        args.extend(n.libs.iter().map(|l| format!("{l}.lib")));
    } else {
        args.extend(["-shared".to_string(), "-o".to_string(), built.display().to_string()]);
        if cfg!(target_os = "linux") {
            // Sichtbar sind nur die Symbole der Deklarationen, und die Bibliothek ruft ihre eigenen
            // Funktionen, auch wenn der Prozess gleichnamige enthält; Klassen gleichen Namens in zwei
            // Bibliotheken bleiben getrennt
            let shown = if exports.is_empty() { String::new() } else { format!("global:\n    {};\n", exports.join(";\n    ")) };
            let map = work.join(format!("{}.map", n.name));
            std::fs::write(&map, format!("{{\n{shown}local:\n    *;\n}};\n")).map_err(|e| e.to_string())?;
            args.push(format!("-Wl,--version-script={}", map.display()));
            args.push("-Wl,-Bsymbolic".to_string());
            if cpp {
                // die Hüllen rufen jede deklarierte Funktion: Eine, die fehlt, meldet der Binder
                args.push("-Wl,-z,defs".to_string());
            }
        }
        for d in lib_paths {
            args.push(format!("-L{}", d.display()));
            args.push(format!("-Wl,-rpath,{}", d.display()));
        }
        args.extend(n.libs.iter().map(|l| format!("-l{l}")));
    }
    run_compiler(n, cpp, &args, work)
}

/// Lädt alle Bibliotheken und löst jedes deklarierte Symbol auf (R-15.12, V-15.5); optionale
/// Bibliotheken werden nur vermerkt (R-15.22). Der Fehler ist die Meldung für `NativeError`
/// mit der Deklaration, an der er auftrat.
pub fn load(p: &Program) -> Result<Natives, (String, DefId)> {
    load_where(p, |_| true)
}

/// Prüft die Bibliotheken, die der Releasemodus schon beim Bauen bindet (R-15.12): alle außer den
/// optionalen (R-15.22) und denen mit `files` (R-15.21), die erst der Start des Programms lädt. Der
/// Fehler ist die Meldung des Fehlers beim Bauen mit der Deklaration, an der er auftrat.
pub fn bind(p: &Program) -> Result<(), (String, DefId)> {
    load_where(p, |e| e.is_none_or(|e| e.files.is_empty())).map(|_| ())
}

/// Wie [`load`], aber nur die Bibliotheken, deren Eintrag in `nativeLibraries` `wanted` annimmt
fn load_where(p: &Program, wanted: impl Fn(Option<&NativeLib>) -> bool) -> Result<Natives, (String, DefId)> {
    let n = Natives {
        libs: RefCell::new(Vec::new()),
        funcs: RefCell::new(HashMap::new()),
        frees: RefCell::new(HashMap::new()),
        optional: RefCell::new(HashMap::new()),
        files: RefCell::new(HashMap::new()),
    };
    let mut seen: Vec<String> = Vec::new();
    for (def, d) in p.defs.iter().enumerate() {
        if d.ext.is_none() {
            continue;
        }
        let id = lib_id(p, def);
        if seen.contains(&id) {
            continue;
        }
        let entry = entry(p, def);
        if entry.is_some_and(|e| e.optional) {
            n.optional.borrow_mut().insert(id.clone(), Lazy::Pending);
        } else if wanted(entry) {
            n.load_lib(p, &id)?;
        }
        seen.push(id);
    }
    Ok(n)
}

impl Natives {
    /// Lädt die Bibliothek mit der Kennung `id` und löst die Symbole aller ihrer Deklarationen auf. Mit einem
    /// Eintrag in nativeLibraries: der Ordner der gebauten Bibliothek zuerst (R-15.20), die
    /// Dateinamen aus files der Reihe nach, jeder erst in den Ordnern, dann über die Suche des
    /// Systems (R-15.21).
    fn load_lib(&self, p: &Program, id: &str) -> Result<(), (String, DefId)> {
        let mut li: Option<usize> = None;
        let mut funcs = Vec::new();
        let mut frees = Vec::new();
        let mut used = String::new();
        for (def, d) in p.defs.iter().enumerate() {
            let Some(ext) = &d.ext else { continue };
            if lib_id(p, def) != id {
                continue;
            }
            let lib = ext.lib.as_str();
            // R-15.31: aus C++ ruft Cres die Hüllen auf, die Exceptions fangen
            let prefix = if entry(p, def).is_some_and(|e| e.has_cpp()) { "cres_cpp_" } else { "" };
            if li.is_none() {
                let mut dirs = Vec::new();
                let mut files = Vec::new();
                if let Some(e) = entry(p, def) {
                    if e.built() {
                        let symbols = extern_symbols(p, d.project, lib);
                        dirs.push(build_shared(p, d.project, e, &symbols).map_err(|m| (m, def))?);
                        files.push(built_name(p, d.project, e));
                        if cfg!(windows) && !e.bin_paths.is_empty() {
                            // R-15.32: vor PATH, auch für Programme, die dieses startet
                            let mut path: Vec<PathBuf> = e.expand(&e.bin_paths, "binPaths").map_err(|m| (m, def))?;
                            path.extend(std::env::split_paths(&std::env::var_os("PATH").unwrap_or_default()));
                            if let Ok(joined) = std::env::join_paths(path) {
                                std::env::set_var("PATH", joined);
                            }
                        }
                    }
                    files.extend(e.files.iter().cloned());
                }
                if files.is_empty() {
                    files.push(file_name(lib));
                }
                dirs.extend(search_dirs(p, def));
                let mut loaded = None;
                let mut last = String::new();
                'files: for file in &files {
                    let mut hint = "";
                    // R-15.21: die erste Datei, die sich laden lässt, erst in den Ordnern, dann beim System
                    for path in dirs.iter().map(|dir| dir.join(file)).filter(|path| path.is_file()) {
                        // SAFETY: Das Laden führt Initialisierungscode der Bibliothek aus; das Projekt
                        // hat C-Code ausdrücklich zugelassen (R-15.13, R-15.14, R-15.16).
                        match unsafe { Library::new(&path) } {
                            Ok(l) => {
                                used = cres_sema::project::slash_path(&path);
                                loaded = Some(l);
                                break 'files;
                            }
                            // ERROR_MOD_NOT_FOUND, obwohl es die Datei gibt: Es fehlt eine DLL, die sie braucht
                            Err(e) if cfg!(windows) && load_error(&e) == "error 126" => {
                                hint = "; a DLL that it needs was not found, binPaths in nativeLibraries names directories with DLLs";
                            }
                            Err(_) => {}
                        }
                    }
                    // SAFETY: wie oben
                    match unsafe { Library::new(file) } {
                        Ok(l) => {
                            used = file.clone();
                            loaded = Some(l);
                            break;
                        }
                        Err(e) => last = load_error(&e) + hint,
                    }
                }
                let Some(l) = loaded else {
                    return Err((format!("Cannot load C library \"{lib}\" ({}): {last}", files.join(", ")), def));
                };
                if !prefix.is_empty() {
                    // SAFETY: Die Funktion stammt aus report_source; sie merkt sich nur den Zeiger.
                    unsafe {
                        type Report = unsafe extern "C" fn(*const std::ffi::c_char, *const std::ffi::c_char);
                        if let Ok(init) = l.get::<unsafe extern "C" fn(Report)>(b"cres_cpp_init\0") {
                            init(crate::cpp_failed);
                        }
                    }
                }
                let mut libs = self.libs.borrow_mut();
                libs.push(l);
                li = Some(libs.len() - 1);
            }
            // Bestimmt erst der Start die Datei (R-15.21, R-15.22), nennt die Meldung sie wie nativer Code
            let from = match entry(p, def) {
                Some(e) if e.optional || !e.files.is_empty() => format!(" ({used})"),
                _ => String::new(),
            };
            let libs = self.libs.borrow();
            let lookup = |name: &str| -> Result<usize, (String, DefId)> {
                let sym = format!("{prefix}{name}\0").into_bytes();
                // SAFETY: Es wird nur die Adresse gelesen, nicht aufgerufen.
                unsafe {
                    libs[li.unwrap()]
                        .get::<*mut c_void>(&sym)
                        .map(|s| *s as usize)
                        .map_err(|_| (format!("Symbol {name} not found in C library \"{lib}\"{from}"), def))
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
        self.files.borrow_mut().insert(id.to_string(), used);
        Ok(())
    }

    /// Optionale Bibliothek (R-15.22): beim ersten Aufruf oder bei der ersten Frage laden.
    /// `None`, wenn `id` keine optionale Bibliothek des Programms ist; sonst, ob sie
    /// verfügbar ist.
    fn optional(&self, p: &Program, id: &str) -> Option<bool> {
        let pending = match self.optional.borrow().get(id)? {
            Lazy::Pending => true,
            Lazy::Loaded => return Some(true),
            Lazy::Missing(_) => return Some(false),
        };
        debug_assert!(pending);
        let state = match self.load_lib(p, id) {
            Ok(()) => Lazy::Loaded,
            Err((msg, _)) => Lazy::Missing(msg),
        };
        let ok = matches!(state, Lazy::Loaded);
        self.optional.borrow_mut().insert(id.to_string(), state);
        Some(ok)
    }

    /// Antwort auf die Fragen von `NativeLibrary` (R-13.97) nach der optionalen Bibliothek `name`:
    /// die geladene Datei oder die Meldung, warum sie nicht verfügbar ist. Zwei Projekte können
    /// eine Bibliothek dieses Namens haben: verfügbar, wenn es alle sind; die Datei ist dann die der
    /// ersten, sonst die Meldung die der ersten, die fehlt. `None`, wenn das
    /// Programm keine optionale Bibliothek dieses Namens hat.
    pub fn ask(&self, p: &Program, name: &str) -> Option<Result<String, String>> {
        let mut defs: Vec<DefId> = (0..p.defs.len()).filter(|&d| p.defs[d].ext.as_ref().is_some_and(|e| e.lib == name)).collect();
        if defs.len() > 1 {
            // die Abhängigkeiten eines Projekts vor ihm selbst
            let order = p.ws.dependency_order();
            defs.sort_by_key(|&d| order.iter().position(|&x| x == p.defs[d].project));
        }
        let mut found = None;
        for def in defs {
            let id = lib_id(p, def);
            match self.optional(p, &id) {
                Some(true) if found.is_none() => found = Some(Ok(self.files.borrow().get(&id).cloned().unwrap_or_default())),
                Some(true) => {}
                Some(false) => return Some(Err(self.problem(&id).unwrap_or_default())),
                None => {}
            }
        }
        found
    }

    /// Meldung, warum die optionale Bibliothek nicht verfügbar ist.
    fn problem(&self, id: &str) -> Option<String> {
        match self.optional.borrow().get(id) {
            Some(Lazy::Missing(m)) => Some(m.clone()),
            _ => None,
        }
    }

    /// Adresse der C-Funktion; eine optionale Bibliothek wird dafür geladen. Der Fehler ist
    /// die Meldung, warum die Bibliothek nicht verfügbar ist, oder leer, wenn das Symbol fehlt.
    pub fn func(&self, p: &Program, def: DefId, name: &str) -> Result<usize, String> {
        let key = (def, name.to_string());
        if let Some(&a) = self.funcs.borrow().get(&key) {
            return Ok(a);
        }
        let id = lib_id(p, def);
        match self.optional(p, &id) {
            Some(true) => self.funcs.borrow().get(&key).copied().ok_or_else(String::new),
            Some(false) => Err(self.problem(&id).unwrap_or_default()),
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
