//! Semantischer Konformitätstestlauf (Kapitel 14, R-14.3 bis R-14.7), soweit die
//! Implementierung reicht: übersetzen oder ablehnen. Laufzeittests werden außerdem in
//! beiden Modi ausgeführt; verglichen werden Ausgabe, Exit-Code und Fehlerausgabe (R-14.5).
//!
//! Ein abgelehnter Test ist bestanden, wenn sein Fehler in der markierten Zeile liegt und die
//! erste Regel aus dem Testkopf nennt, als Hauptregel oder als Begründung; mehrere Fehler oder
//! einen Syntaxfehler muss der Kopf ankündigen. Ein akzeptierter Test ist bestanden, wenn es
//! keine Fehler gibt und Warnungen genau in den mit `WARNUNG` markierten Zeilen. Beides gilt im Debug-
//! und im Releasemodus (R-14.7). Ein Test, dessen Name, Kopf oder Marken nicht die Form aus R-14.2 bis
//! R-14.5 haben, ist nicht bestanden: Sonst prüfte er womöglich nichts, ohne dass es jemand merkt.

use cres_sema::Diag;
use std::collections::BTreeMap;
use std::fs;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, ExitCode, Stdio};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

/// Laufzeittests ausführen (ab Meilenstein M4); `CRESC_NUR_PRUEFEN=1` schaltet das ab.
fn run_runtime_enabled() -> bool {
    std::env::var("CRESC_NUR_PRUEFEN").map(|v| v != "1").unwrap_or(true)
}

pub fn std_dir() -> PathBuf {
    let dir = PathBuf::from(concat!(env!("CARGO_MANIFEST_DIR"), "/../../std"));
    fs::canonicalize(&dir).unwrap_or(dir)
}

fn canonical(p: &Path) -> PathBuf {
    fs::canonicalize(p).unwrap_or_else(|_| p.to_path_buf())
}

fn walk(dir: &Path, out: &mut Vec<PathBuf>) {
    let Ok(rd) = fs::read_dir(dir) else { return };
    let mut entries: Vec<PathBuf> = rd.filter_map(|e| e.ok().map(|e| e.path())).collect();
    entries.sort();
    for p in entries {
        if p.is_dir() {
            walk(&p, out);
        } else {
            out.push(p);
        }
    }
}

struct Unit {
    path: PathBuf,
    chapter: String,
    kind: String,
    header: PathBuf,
    files: Vec<PathBuf>,
}

/// Heißt die Datei nur bis auf Groß- und Kleinschreibung wie eine Quelldatei oder eine Projektdatei?
/// Dann liest sie kein Compiler (R-11.1, R-11.13), und der Test fiele still weg
fn misnamed(p: &Path) -> bool {
    let name = p.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
    let lower = name.to_ascii_lowercase();
    (lower.ends_with(".cres") && !name.ends_with(".cres")) || (lower == "cres.yaml" && name != "cres.yaml")
}

/// Beginnt `name` mit `prefix`, mindestens zwei Ziffern und `_`, und folgt darauf noch etwas?
fn numbered(name: &str, prefix: &str) -> bool {
    let Some(rest) = name.strip_prefix(prefix) else { return false };
    let end = rest.find(|c: char| !c.is_ascii_digit()).unwrap_or(rest.len());
    end >= 2 && rest[end..].strip_prefix('_').is_some_and(|text| !text.is_empty())
}

fn units(root: &Path) -> Vec<Unit> {
    let kinds = ["accepted", "rejected", "runtime"];
    let mut all = Vec::new();
    walk(root, &mut all);
    let kind_of = |p: &Path| p.parent().and_then(|d| d.file_name()).map(|n| n.to_string_lossy().to_string()).unwrap_or_default();
    let chapter_of = |p: &Path| {
        p.strip_prefix(root).ok().and_then(|r| r.components().next()).map(|c| c.as_os_str().to_string_lossy().to_string()).unwrap_or_default()
    };
    let projects: Vec<PathBuf> = all
        .iter()
        .filter(|p| p.file_name().is_some_and(|n| n == "cres.yaml"))
        .filter_map(|p| p.parent().map(Path::to_path_buf))
        .filter(|d| kinds.contains(&kind_of(d).as_str()))
        .collect();
    let mut out = Vec::new();
    for p in &all {
        if misnamed(p) || (p.extension().is_some_and(|e| e == "cres") && !projects.iter().any(|d| p.starts_with(d))) {
            out.push(Unit { path: p.clone(), chapter: chapter_of(p), kind: kind_of(p), header: p.clone(), files: vec![p.clone()] });
        }
    }
    for d in &projects {
        let files = all.iter().filter(|p| p.starts_with(d)).cloned().collect();
        out.push(Unit { path: d.clone(), chapter: chapter_of(d), kind: kind_of(d), header: d.join("cres.yaml"), files });
    }
    out.sort_by(|a, b| a.path.cmp(&b.path));
    out
}

/// Kopf eines Tests (R-14.3 bis R-14.5): die Kommentarzeilen am Anfang der Datei
#[derive(Default)]
struct Header {
    /// erste Regel eines abgelehnten Tests, sonst leer
    rule: String,
    /// `je ein Fehler …`: Die markierte Zeile hat mehrere Fehler; `je eine Warnung …`: Es gibt mehrere
    several: bool,
    /// Ein akzeptierter Test kündigt Warnungen an (R-14.3)
    warns: bool,
    /// Der erwartete Fehler ist ein Syntaxfehler oder ein Fehler einer Direktive
    syntax: bool,
    /// Erwartung eines Laufzeittests je Modus
    expect: [Option<Expect>; 2],
    args: Vec<String>,
    input: String,
    /// Höchstdauer eines Laufs in Sekunden, `None` ohne diese Zeile
    limit: Option<u64>,
}

/// Grenze für einen Lauf ohne `Höchstdauer` (R-14.5, F-114) in Sekunden; `CRES_TEST_LIMIT` setzt eine andere
fn default_limit() -> u64 {
    std::env::var("CRES_TEST_LIMIT").ok().and_then(|v| v.trim().parse().ok()).filter(|n| (1..=i32::MAX as u64).contains(n)).unwrap_or(600)
}

/// Regelnummer `R-n.m` am Anfang des Texts, dahinter das Ende, ein Komma oder Leerraum
fn first_rule(text: &str) -> Option<String> {
    let word = text.split([',', ' ', '\t']).next().unwrap_or("");
    let (chapter, number) = word.strip_prefix("R-")?.split_once('.')?;
    let digits = |s: &str| !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit());
    (digits(chapter) && digits(number)).then(|| word.to_string())
}

/// Liest und prüft Kopf und Marken eines Tests; `Err`: was daran falsch ist
fn read_header(u: &Unit) -> Result<Header, String> {
    if misnamed(&u.path) {
        return Err("The name must be in lower case (.cres, cres.yaml)".into());
    }
    if !["accepted", "rejected", "runtime"].contains(&u.kind.as_str()) {
        return Err("A test lies directly in accepted, rejected or runtime".into());
    }
    // R-14.2, nur in den Kapiteln chNN_topic der Suite: Ein anderes Projekt benennt seine Tests frei
    let letter = match u.kind.as_str() {
        "accepted" => "a",
        "rejected" => "n",
        _ => "l",
    };
    let name_of = |p: Option<&Path>| p.and_then(Path::file_name).map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
    let name = name_of(Some(&u.path));
    if numbered(&name_of(u.path.ancestors().nth(2)), "ch") && !numbered(name.strip_suffix(".cres").unwrap_or(&name), letter) {
        return Err(format!("The name of a test in {} begins with '{letter}', at least two digits and '_', such as {letter}05_name", u.kind));
    }
    let text = fs::read_to_string(&u.header).map_err(|e| format!("Could not read the header: {e}"))?;
    let sign = if u.header.extension().is_some_and(|e| e == "yaml") { "#" } else { "//" };
    let mut h = Header::default();
    let mut seen: Vec<&str> = Vec::new();
    for line in text.lines().map_while(|l| l.strip_prefix(sign)) {
        let keys = ["Regel", "Erwartet", "Erwartet (debug)", "Erwartet (release)", "Argumente", "Eingabe", "Höchstdauer"];
        let line = line.trim();
        let Some((key, value)) = keys.iter().find_map(|k| Some((*k, line.strip_prefix(k)?.strip_prefix(':')?.trim()))) else { continue };
        if seen.contains(&key) {
            return Err(format!("The header has '{key}' twice"));
        }
        seen.push(key);
        // R-14.3: Die übrigen Schlüssel beschreiben einen Lauf; das Urteil über andere Tests gilt in beiden Modi
        if u.kind != "runtime" && key != "Regel" && key != "Erwartet" {
            return Err(format!("'{key}' stands only in the header of a runtime test"));
        }
        match key {
            "Regel" if u.kind == "rejected" => {
                h.rule = first_rule(value).ok_or("'Regel' of a rejected test begins with the rule of the expected error, such as R-4.7")?;
            }
            "Erwartet" if u.kind == "rejected" => {
                h.several = value.starts_with("je ein Fehler");
                h.syntax = value.contains("Syntaxfehler");
                if !h.several && !value.starts_with("genau ein Fehler") {
                    return Err("'Erwartet' of a rejected test begins with 'genau ein Fehler' or 'je ein Fehler'".into());
                }
            }
            "Erwartet" if u.kind == "accepted" => {
                h.several = value.starts_with("je eine Warnung");
                h.warns = h.several || value.starts_with("genau eine Warnung");
                if !h.warns && value.contains("Warnung") {
                    return Err("'Erwartet' of an accepted test that names a warning begins with 'genau eine Warnung' or 'je eine Warnung'".into());
                }
            }
            _ if u.kind != "runtime" => {}
            "Erwartet" | "Erwartet (debug)" | "Erwartet (release)" => {
                for (mode, other) in ["Erwartet (release)", "Erwartet (debug)"].into_iter().enumerate() {
                    if key != other {
                        if h.expect[mode].is_some() {
                            return Err("The header has two expectations for the same mode".into());
                        }
                        h.expect[mode] = Some(parse_expect(value)?);
                    }
                }
            }
            "Argumente" => h.args = value.split([' ', '\t']).filter(|a| !a.is_empty()).map(str::to_string).collect(),
            "Eingabe" => h.input = unquote(value).ok_or("'Eingabe' must be a text in double quotes; \\ stands only before n, r, t, \\ and \"")?,
            "Höchstdauer" => {
                let seconds = value.strip_suffix(" s").filter(|n| n.bytes().all(|b| b.is_ascii_digit()));
                h.limit = seconds.and_then(|n| n.parse().ok()).filter(|n| (1..=i32::MAX as u64).contains(n));
                if h.limit.is_none() {
                    return Err("'Höchstdauer' must be a whole number of seconds from 1 to 2147483647, such as 10 s".into());
                }
            }
            _ => {}
        }
    }
    if u.kind == "rejected" && !seen.contains(&"Regel") {
        return Err("The header has no line 'Regel: …'".into());
    }
    let expected = if u.kind == "runtime" { h.expect.iter().all(Option::is_some) } else { u.kind != "rejected" || seen.contains(&"Erwartet") };
    if !expected {
        return Err(if h.expect.iter().any(Option::is_some) { "The header has an expectation for one mode only" } else { "The header has no line 'Erwartet: …'" }.into());
    }
    let marks = markers(&u.files, "FEHLER");
    if u.kind == "rejected" && marks.len() != 1 {
        return Err(format!("A rejected test has exactly one line with FEHLER, not {}", marks.len()));
    }
    if let Some((f, l)) = marks.first().filter(|_| u.kind != "rejected") {
        return Err(format!("A test that must compile contains FEHLER at {}:{l}", f.display()));
    }
    // R-14.3: Kopf und Markierungen sagen dasselbe; in einem Laufzeittest beschreibt `Erwartet` den Lauf
    if u.kind == "accepted" {
        match markers(&u.files, "WARNUNG").len() {
            0 if h.several => return Err("A test with 'je eine Warnung' has at least one line with WARNUNG".into()),
            n if h.warns && !h.several && n != 1 => return Err(format!("A test with 'genau eine Warnung' has exactly one line with WARNUNG, not {n}")),
            n if !h.warns && n > 0 => return Err("'Erwartet' of an accepted test with WARNUNG begins with 'genau eine Warnung' or 'je eine Warnung'".into()),
            _ => {}
        }
    }
    Ok(h)
}

fn markers(files: &[PathBuf], word: &str) -> Vec<(PathBuf, u32)> {
    let mut out = Vec::new();
    for f in files {
        let text = fs::read_to_string(f).unwrap_or_default();
        for (i, line) in text.lines().enumerate() {
            let t = line.trim_end();
            if t.ends_with(&format!("// {word}")) || t.ends_with(&format!("# {word}")) {
                out.push((canonical(f), i as u32 + 1));
            }
        }
    }
    out
}

enum Outcome {
    Pass,
    Fail(String),
    /// braucht eingebaute Teile der Standardbibliothek, die noch fehlen
    Open(String),
}

/// R-14.7: dasselbe Urteil in beiden Modi. Ohne Direktiven und ohne `symbols` in `cres.yaml` (R-11.24)
/// ist es zweimal dasselbe Programm; dann genügt ein Durchgang.
fn judge(u: &Unit, h: &Header, std: &Path) -> Outcome {
    for (mode, expect) in h.expect.iter().enumerate() {
        let program = cres_sema::analyze(&u.path, std, mode == 1);
        let both = program.ws.by_mode;
        // ob sich ein Laufzeittest wie erwartet nicht bauen lässt, prüft run_runtime
        if !(u.kind == "runtime" && expect.as_ref().is_some_and(|e| e.build_error)) {
            match verdict(u, h, &program.diags) {
                Outcome::Fail(why) if both => return Outcome::Fail(format!("{}: {why}", ["debug", "release"][mode])),
                Outcome::Pass => {}
                other => return other,
            }
        }
        if !both {
            break;
        }
    }
    Outcome::Pass
}

fn verdict(u: &Unit, h: &Header, diags: &[Diag]) -> Outcome {
    let errors: Vec<&Diag> = diags.iter().filter(|d| !d.warning).collect();
    let show = |ds: &[&Diag]| ds.iter().map(|d| format!("{d}")).collect::<Vec<_>>().join("\n         ");
    match u.kind.as_str() {
        "accepted" | "runtime" => {
            if !errors.is_empty() {
                return Outcome::Fail(show(&errors));
            }
            // R-14.7: genau die markierten Warnungen und keine weiteren
            let marks = markers(&u.files, "WARNUNG");
            let warnings: Vec<&Diag> = diags.iter().filter(|d| d.warning).collect();
            let unexpected: Vec<&Diag> = warnings.iter().copied().filter(|d| !marks.contains(&(canonical(&d.file), d.span.line))).collect();
            if !unexpected.is_empty() {
                return Outcome::Fail(format!("Unexpected warning:
         {}", show(&unexpected)));
            }
            let missing: Vec<&(PathBuf, u32)> = marks.iter().filter(|m| !warnings.iter().any(|d| (canonical(&d.file), d.span.line) == **m)).collect();
            if let Some((f, l)) = missing.first() {
                return Outcome::Fail(format!("Expected warning missing at {}:{l}", f.display()));
            }
            if h.warns && !h.several && warnings.len() > 1 {
                return Outcome::Fail(format!("Expected one warning (otherwise the header says 'je eine Warnung'), got:\n         {}", show(&warnings)));
            }
            Outcome::Pass
        }
        _ => {
            let marks = markers(&u.files, "FEHLER");
            if errors.is_empty() {
                return Outcome::Fail("No error reported".into());
            }
            let elsewhere: Vec<&Diag> = errors.iter().copied().filter(|d| !marks.contains(&(canonical(&d.file), d.span.line))).collect();
            if !elsewhere.is_empty() {
                return Outcome::Fail(format!("Error outside the marked line:\n         {}", show(&errors)));
            }
            let syntax = errors.iter().any(|d| d.rule == "Syntax");
            if h.syntax != syntax || (!syntax && !errors.iter().any(|d| d.names(&h.rule))) {
                let expected = if h.syntax { "a syntax error" } else { h.rule.as_str() };
                return Outcome::Fail(format!("Expected {expected}, got:\n         {}", show(&errors)));
            }
            if errors.len() > 1 && !h.several {
                return Outcome::Fail(format!("Expected one error (otherwise the header says 'je ein Fehler'), got:\n         {}", show(&errors)));
            }
            Outcome::Pass
        }
    }
}

/// Übersetzt die C-Testbibliotheken `KAPITEL/native/NAME.c` nach `KAPITEL/native/build`
/// (Kapitel 15): `NAME.dll` und `NAME.lib` mit MSVC unter Windows, sonst `libNAME.so` bzw.
/// `libNAME.dylib` mit `cc`. Unveränderte Bibliotheken werden nicht neu übersetzt.
pub fn build_native_libs(conformance: &Path) -> Result<(), String> {
    use std::process::Command;
    let mut sources = Vec::new();
    for ch in fs::read_dir(conformance).map_err(|e| e.to_string())?.flatten() {
        let dir = ch.path().join("native");
        let Ok(rd) = fs::read_dir(&dir) else { continue };
        for f in rd.flatten() {
            let p = f.path();
            if p.extension().is_some_and(|e| e == "c") {
                sources.push(p);
            }
        }
    }
    sources.sort();
    for src in sources {
        let dir = src.parent().unwrap().join("build");
        let stem = src.file_stem().unwrap().to_string_lossy().to_string();
        let out = dir.join(cres_interp::ffi::file_name(&stem));
        let modified = |p: &Path| fs::metadata(p).and_then(|m| m.modified()).ok();
        if let (Some(a), Some(b)) = (modified(&out), modified(&src)) {
            if a >= b {
                continue;
            }
        }
        fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
        let mut cmd = if cfg!(windows) {
            let mut c = Command::new("cl");
            c.arg("/nologo").arg("/LD").arg("/O2").arg(&src);
            c.arg(format!("/Fe:{}", out.display()));
            c.arg(format!("/Fo:{}\\", dir.display()));
            c
        } else {
            let mut c = Command::new("cc");
            c.arg("-shared").arg("-fPIC").arg("-O2").arg("-pthread").arg("-o").arg(&out).arg(&src);
            c
        };
        let res = cmd.output().map_err(|e| format!("cannot run the C compiler for {}: {e}", src.display()))?;
        if !res.status.success() {
            return Err(format!(
                "compiling {} failed:\n{}{}",
                src.display(),
                String::from_utf8_lossy(&res.stdout),
                String::from_utf8_lossy(&res.stderr)
            ));
        }
    }
    Ok(())
}

pub fn run(root: &Path, verbose: bool) -> ExitCode {
    let conformance = root.join("conformance");
    if run_runtime_enabled() {
        if let Err(e) = build_native_libs(&conformance) {
            eprintln!("C test libraries: {e}");
            return ExitCode::from(1);
        }
    }
    let std = std_dir();
    let mut stats: BTreeMap<String, [usize; 3]> = BTreeMap::new();
    let mut lines = Vec::new();
    let mut failures = 0;
    for u in units(&conformance) {
        let outcome = match read_header(&u) {
            Err(why) => Outcome::Fail(format!("Malformed test: {why}")),
            Ok(h) => match judge(&u, &h, &std) {
                Outcome::Pass if u.kind == "runtime" && run_runtime_enabled() => run_runtime(&u, &h),
                other => other,
            },
        };
        let label = u.path.strip_prefix(&conformance).unwrap_or(&u.path).to_string_lossy().replace('\\', "/");
        let entry = stats.entry(u.chapter.clone()).or_default();
        match outcome {
            Outcome::Pass => {
                entry[0] += 1;
                if verbose {
                    lines.push(format!("  ok     {label}"));
                }
            }
            Outcome::Fail(why) => {
                entry[1] += 1;
                failures += 1;
                lines.push(format!("  FAIL  {label}\n         {why}"));
            }
            Outcome::Open(why) => {
                entry[2] += 1;
                if verbose {
                    lines.push(format!("  pending {label} ({why})"));
                }
            }
        }
    }
    lines.push(String::new());
    lines.push("Chapter                   passed          failed     pending".to_string());
    let mut total = [0usize; 3];
    for (chapter, s) in &stats {
        lines.push(format!("  {chapter:<20} {:>9}  {:>14}  {:>10}", s[0], s[1], s[2]));
        for i in 0..3 {
            total[i] += s[i];
        }
    }
    lines.push(format!("  {:<20} {:>9}  {:>14}  {:>10}", "total", total[0], total[1], total[2]));
    println!("{}", lines.join("\n"));
    if failures == 0 {
        ExitCode::SUCCESS
    } else {
        ExitCode::from(1)
    }
}

/// Prüft ein Programm, gibt die Meldungen aus und führt es aus; `None` bei Fehlern der Prüfung.
/// Für `cresc test` entsteht vor dem Start die Datei `started`: Das Programm ließ sich bauen, und ab
/// jetzt zählt die Höchstdauer. Darin steht, ob es C-Funktionen hat.
pub fn execute_stdio(input: &Path, release: bool, check: bool, args: Vec<String>, started: Option<&Path>) -> Option<i32> {
    match checked_program(input, release) {
        Ok(program) => {
            crate::report(input, program.diags.clone());
            if let Some(f) = started {
                if let Err(e) = fs::write(f, if has_natives(&program) { NATIVES } else { "" }) {
                    println!("could not write {}: {e}", f.display());
                    return None;
                }
            }
            // Das Programm lebt bis zum Ende des Prozesses; der Interpreter verweist in seinen Text.
            Some(cres_interp::run_stdio(Box::leak(program), release, check, args))
        }
        Err(diags) => {
            crate::report(input, diags);
            None
        }
    }
}

/// Inhalt der Datei `started` bei einem Programm mit C-Funktionen
const NATIVES: &str = "natives";

fn checked_program(input: &Path, release: bool) -> Result<Box<cres_sema::defs::Program>, Vec<Diag>> {
    let program = cres_sema::analyze(input, &std_dir(), release);
    if program.diags.iter().any(|d| !d.warning) {
        return Err(program.diags);
    }
    // R-15.12: im Releasemodus sind fehlende C-Bibliotheken und Symbole Fehler beim Bauen
    if release && has_natives(&program) {
        if let Err((msg, def)) = cres_interp::ffi::bind(&program) {
            let d = &program.defs[def];
            let span = d.ext.as_ref().map(|e| e.lib_span).unwrap_or_default();
            let path = program.ws.files[d.file].path.clone();
            return Err(vec![Diag::error(&path, span, "R-15.12", msg)]);
        }
    }
    Ok(Box::new(program))
}

/// Deklariert das Programm C-Funktionen (Kapitel 15)?
fn has_natives(p: &cres_sema::defs::Program) -> bool {
    p.defs.iter().any(|d| d.ext.is_some())
}

/// Ein Lauf eines Laufzeittests
struct Run {
    /// Das Programm ließ sich bauen; sonst stehen die Meldungen in `stdout`
    built: bool,
    /// Es endete vor der Höchstdauer; sonst steht in `stdout` und `stderr`, was es bis dahin schrieb
    ended: bool,
    took: Duration,
    stdout: String,
    stderr: String,
    exit: i32,
}

/// Was ein Prozess auf einem Strom ausgegeben hat, während es ein Thread liest
struct Gathered {
    bytes: Arc<Mutex<Vec<u8>>>,
    reader: std::thread::JoinHandle<()>,
}

impl Gathered {
    fn from(mut stream: impl Read + Send + 'static) -> Self {
        let bytes = Arc::new(Mutex::new(Vec::new()));
        let all = bytes.clone();
        let reader = std::thread::spawn(move || {
            let mut part = [0u8; 16384];
            while let Ok(n @ 1..) = stream.read(&mut part) {
                all.lock().unwrap().extend_from_slice(&part[..n]);
            }
        });
        Gathered { bytes, reader }
    }

    fn text(&self, natives: bool) -> String {
        let text = String::from_utf8_lossy(&self.bytes.lock().unwrap()).into_owned();
        // Unter Windows schreibt C am Zeilenende CR LF
        if natives { text.replace("\r\n", "\n") } else { text }
    }
}

/// Führt ein Programm in einem eigenen Prozess aus, in dem Ordner `dir`. Nur so lässt sich eines
/// beenden, das auf etwas wartet, was nie kommt (V-14.4), und nur so lassen sich die Ausgaben von
/// C-Code erfassen, die an die Standardausgabe des Prozesses gehen. Läuft es `limit` Sekunden nach
/// seinem Start noch, oder hält bis dahin ein Prozess seine Ausgabe offen, den es gestartet hat, wird
/// es beendet. Das Prüfen des Programms zählt nicht dazu.
fn execute_process(input: &Path, release: bool, args: &[String], stdin: &str, limit: u64, dir: &Path) -> std::io::Result<Run> {
    let started = dir.with_extension("started");
    let _ = fs::remove_file(&started);
    let mut cmd = Command::new(std::env::current_exe()?);
    cmd.arg("run");
    if release {
        cmd.arg("--release");
    }
    cmd.arg("--check-invariants").arg("--started").arg(&started).arg(input).arg("--").args(args);
    let mut child = cmd.current_dir(dir).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()?;
    // alle drei Ströme zugleich, sonst kann das Programm an einer vollen Pipe hängen bleiben
    let (mut to, out, err) = (child.stdin.take().expect("stdin"), child.stdout.take().expect("stdout"), child.stderr.take().expect("stderr"));
    let given = stdin.as_bytes().to_vec();
    std::thread::spawn(move || to.write_all(&given));
    let (out, err) = (Gathered::from(out), Gathered::from(err));
    let read = || out.reader.is_finished() && err.reader.is_finished();
    let limit = Duration::from_secs(limit);
    let (mut since, mut status, mut took) = (None::<Instant>, None, Duration::ZERO);
    let ended = loop {
        if since.is_none() && started.exists() {
            since = Some(Instant::now());
        }
        if status.is_none() {
            status = child.try_wait()?;
            took = since.map_or(Duration::ZERO, |s| s.elapsed());
        }
        if status.is_some() && read() {
            break true;
        }
        if since.is_some_and(|s| s.elapsed() > limit) {
            break false;
        }
        std::thread::sleep(Duration::from_millis(5));
    };
    if !ended {
        let _ = child.kill();
        status = Some(child.wait()?);
        // Der Rest der Ausgabe kommt sofort, oder ein anderer Prozess hält sie noch offen
        let killed = Instant::now();
        while !read() && killed.elapsed() < Duration::from_secs(5) {
            std::thread::sleep(Duration::from_millis(5));
        }
    }
    let note = fs::read_to_string(&started);
    let _ = fs::remove_file(&started);
    let natives = note.as_ref().is_ok_and(|n| n == NATIVES);
    Ok(Run {
        built: note.is_ok(),
        ended,
        took,
        stdout: out.text(natives),
        stderr: err.text(natives),
        exit: status.and_then(|s| s.code()).unwrap_or(-1),
    })
}

/// Erwartung eines Laufzeittests für einen Modus (R-14.5).
#[derive(Default, Debug)]
struct Expect {
    stdout: Option<String>,
    exit: Option<i32>,
    stderr_contains: Vec<String>,
    /// `Fehler beim Bauen`: das Programm lässt sich in diesem Modus nicht bauen (R-15.12)
    build_error: bool,
}

/// Text in doppelten Anführungszeichen mit den Folgen `\n`, `\r`, `\t`, `\\` und `\"`; `None`, wenn er
/// diese Form nicht hat
fn unquote(s: &str) -> Option<String> {
    let mut it = s.trim().strip_prefix('"')?.chars();
    let mut out = String::new();
    loop {
        match it.next()? {
            '"' => return it.next().is_none().then_some(out),
            '\\' => out.push(match it.next()? {
                'n' => '\n',
                'r' => '\r',
                't' => '\t',
                c @ ('\\' | '"') => c,
                _ => return None,
            }),
            c => out.push(c),
        }
    }
}

/// Teilt den Text an jedem `;` außerhalb von Anführungszeichen
fn expect_parts(spec: &str) -> Vec<&str> {
    let (mut out, mut start, mut quoted, mut escaped) = (Vec::new(), 0, false, false);
    for (i, c) in spec.char_indices() {
        if escaped {
            escaped = false;
        } else if c == '\\' && quoted {
            escaped = true;
        } else if c == '"' {
            quoted = !quoted;
        } else if c == ';' && !quoted {
            out.push(&spec[start..i]);
            start = i + 1;
        }
    }
    out.push(&spec[start..]);
    out
}

fn parse_expect(spec: &str) -> Result<Expect, String> {
    let mut e = Expect::default();
    let parts = expect_parts(spec);
    for part in &parts {
        let part = part.trim();
        let number = |x: &str| x.strip_prefix('-').unwrap_or(x).bytes().all(|b| b.is_ascii_digit());
        let known = if let Some(x) = part.strip_prefix("Ausgabe ") {
            let first = e.stdout.is_none();
            e.stdout = unquote(x);
            first && e.stdout.is_some()
        } else if let Some(x) = part.strip_prefix("Exit-Code ") {
            let first = e.exit.is_none();
            e.exit = x.parse().ok().filter(|_| number(x));
            first && e.exit.is_some()
        } else if let Some(x) = part.strip_prefix("Fehlerausgabe enthält ") {
            e.stderr_contains.extend(unquote(x));
            unquote(x).is_some()
        } else if part == "Fehler beim Bauen" {
            if parts.len() > 1 {
                return Err("'Fehler beim Bauen' must stand alone in 'Erwartet'".into());
            }
            e.build_error = true;
            true
        } else {
            false
        };
        if !known {
            return Err(format!("'Erwartet' contains something unknown: {part}"));
        }
    }
    Ok(e)
}

/// Führt einen Laufzeittest in beiden Modi aus (R-14.7).
fn run_runtime(u: &Unit, h: &Header) -> Outcome {
    let limit = h.limit.unwrap_or_else(default_limit);
    // Kapitel 16: Ein Test mit Threads muss bei jedem Lauf dasselbe liefern; er läuft dreimal je Modus.
    let threads = u.files.iter().any(|f| fs::read_to_string(f).is_ok_and(|s| s.contains("cres.sync")));
    let rounds = if threads { 3 } else { 1 };
    for (mode, e) in h.expect.iter().enumerate().flat_map(|x| std::iter::repeat(x).take(rounds)) {
        let Some(e) = e else { continue };
        let name = if mode == 0 { "debug" } else { "release" };
        let path = canonical(&u.path);
        if e.build_error {
            // Das Programm startet dabei nicht, wie in `crescc test`
            match checked_program(&path, mode == 1) {
                Ok(_) => return Outcome::Fail(format!("{name}: expected a build error")),
                Err(_) => continue,
            }
        }
        // V-14.3: jeder Lauf in einem frischen, leeren Arbeitsverzeichnis, das danach gelöscht wird
        let work = std::env::temp_dir().join(format!("cresc-test-{}-{}", std::process::id(), name));
        let _ = fs::remove_dir_all(&work);
        if let Err(e) = fs::create_dir_all(&work) {
            return Outcome::Fail(format!("{name}: working directory {}: {e}", work.display()));
        }
        let ran = execute_process(&path, mode == 1, &h.args, &h.input, limit, &work);
        let _ = fs::remove_dir_all(&work);
        let o = match ran {
            Ok(o) => o,
            Err(e) => return Outcome::Fail(format!("{name}: cannot start cresc: {e}")),
        };
        let first = |text: &str| text.lines().next().unwrap_or("").to_string();
        if !o.built {
            let said = if o.stdout.is_empty() { &o.stderr } else { &o.stdout };
            return Outcome::Fail(format!("{name}: compilation failed: {}", first(said)));
        }
        if !o.ended {
            return Outcome::Fail(format!("{name}: still running after {limit} s, stopped; stdout so far {:?}; stderr: {:?}", o.stdout, first(&o.stderr)));
        }
        let mut problems = Vec::new();
        if o.took > Duration::from_secs(limit) {
            problems.push(format!("took {:.1} s, more than {limit} s", o.took.as_secs_f64()));
        }
        if let Some(s) = &e.stdout {
            let got = o.stdout.strip_suffix('\n').unwrap_or(&o.stdout);
            if got != s {
                problems.push(format!("expected stdout {s:?}, got {got:?}"));
            }
        }
        if let Some(x) = e.exit {
            if o.exit != x {
                problems.push(format!("expected exit code {x}, got {}", o.exit));
            }
        }
        for c in &e.stderr_contains {
            if !o.stderr.contains(c.as_str()) {
                problems.push(format!("stderr does not contain {c:?}"));
            }
        }
        if !problems.is_empty() && o.stderr.contains("FailError: eingebaut") {
            return Outcome::Open(format!("{name}: requires standard library built-ins that are not available yet"));
        }
        if !problems.is_empty() {
            return Outcome::Fail(format!("{name}: {}; stderr: {:?}", problems.join("; "), first(&o.stderr)));
        }
    }
    Outcome::Pass
}

/// `cresc check DATEI|PROJEKT`: Meldungen ausgeben.
pub fn check(input: &Path) -> ExitCode {
    let diags = cres_sema::check(input, &std_dir());
    let failed = diags.iter().any(|d| !d.warning);
    crate::print_diags(input, diags);
    if failed {
        ExitCode::from(1)
    } else {
        println!("{}: ok", input.display());
        ExitCode::SUCCESS
    }
}
