//! Projekte und Quelldateien laden (Kapitel 11): `cres.yaml`, Quellordner,
//! Abhängigkeiten, die Standardbibliothek. Prüft R-11.2, R-11.13, R-11.15 bis R-11.20
//! und R-11.26 bis R-11.30 (Abhängigkeiten aus dem Verzeichnis, `cres.lock`).

use crate::netreg::NetRegistry;
use crate::registry::{self, LockEntry, Version};

/// Das Verzeichnis eines Programms: ein Ordner (R-11.26) oder eine Adresse (R-11.32)
enum Reg {
    Dir(PathBuf),
    Net(NetRegistry),
}

impl Reg {
    /// Versionen einer Bibliothek; `None`, wenn das Verzeichnis sie nicht kennt
    fn versions(&mut self, name: &str) -> Result<Option<Vec<(Version, bool)>>, String> {
        match self {
            Reg::Dir(d) => {
                let lib = d.join(name);
                Ok(lib.is_dir().then(|| registry::versions(&lib)))
            }
            Reg::Net(n) => n.versions(name),
        }
    }

    /// Ordner einer Version; `None`, wenn sie fehlt
    fn version_dir(&mut self, name: &str, v: Version) -> Result<Option<PathBuf>, String> {
        match self {
            Reg::Dir(d) => {
                let dir = d.join(name).join(v.to_string());
                Ok(dir.is_dir().then_some(dir))
            }
            Reg::Net(n) => n.version_dir(name, v),
        }
    }
}
use crate::yaml::{self, Node, Value};
use crate::Diag;
use cres_syntax::ast::CompilationUnit;
use cres_syntax::Span;
use std::collections::{HashMap, HashSet};
use std::path::{Component, Path, PathBuf, Prefix};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ProjectKind {
    Executable,
    Library,
}

/// Ein Eintrag aus `nativeLibraries` (R-15.19): eine C-Bibliothek, die der Compiler aus
/// Quellen baut, oder eine fertige mit wählbaren Dateinamen, die auch fehlen darf. Die
/// Einträge je Plattform sind schon eingerechnet.
#[derive(Debug, Clone)]
pub struct NativeLib {
    pub name: String,
    pub line: u32,
    pub project_dir: PathBuf,
    pub sources: Vec<PathBuf>,
    pub include: Vec<PathBuf>,
    pub defines: Vec<String>,
    pub libs: Vec<String>,
    pub files: Vec<String>,
    pub shared: bool,
    pub optional: bool,
    /// Standard der C++-Quellen (R-15.30): "17", "20" oder "latest"
    pub cpp_standard: String,
    /// R-15.33: unter Windows mit der dynamischen Laufzeit (`/MD`)
    pub dynamic_runtime: bool,
    /// Ordner für `libs` und für DLLs zur Laufzeit (R-15.32). Wie in `include` steht ein Eintrag
    /// mit `${NAME}` so da wie in cres.yaml; `expand` setzt ihn erst beim Bauen ein.
    pub lib_paths: Vec<PathBuf>,
    pub bin_paths: Vec<PathBuf>,
}

/// Ist die Quelle C++ (R-15.30)?
pub fn is_cpp(path: &Path) -> bool {
    path.extension().is_some_and(|e| ["cpp", "cc", "cxx"].iter().any(|x| e.eq_ignore_ascii_case(x)))
}

/// Name der Umgebungsvariable eines Eintrags, der mit `${NAME}` beginnt; leer ohne Variable,
/// `None`, wenn `${` falsch geschrieben ist oder an anderer Stelle steht (R-15.32).
pub fn variable(entry: &str) -> Option<&str> {
    if !entry.contains("${") {
        return Some("");
    }
    let (name, rest) = entry.strip_prefix("${")?.split_once('}')?;
    let ok = !name.is_empty()
        && name.chars().all(|c| c.is_ascii_alphanumeric() || c == '_')
        && !rest.contains("${")
        && (rest.is_empty() || rest.starts_with(['/', '\\']));
    ok.then_some(name)
}

impl NativeLib {
    pub fn built(&self) -> bool {
        !self.sources.is_empty()
    }

    pub fn has_cpp(&self) -> bool {
        self.sources.iter().any(|s| is_cpp(s))
    }

    /// Die Ordner aus `list` (dem Schlüssel `key`) mit eingesetzten Umgebungsvariablen (R-15.32).
    pub fn expand(&self, list: &[PathBuf], key: &str) -> Result<Vec<PathBuf>, String> {
        let mut out = Vec::new();
        for e in list {
            let text = e.to_string_lossy();
            let v = variable(&text).unwrap_or_default();
            if v.is_empty() {
                out.push(e.clone());
                continue;
            }
            let head = format!("The C library \"{}\": {key} names {text}, but ", self.name);
            let value = std::env::var(v).unwrap_or_default();
            if value.is_empty() {
                return Err(format!("{head}the environment variable {v} is not set"));
            }
            if !Path::new(&value).is_absolute() {
                return Err(format!("{head}the environment variable {v} is not an absolute path ({value})"));
            }
            let dir = normalize(Path::new(&format!("{value}{}", &text[v.len() + 3..])));
            if !dir.is_dir() {
                return Err(format!("{head}the directory {} does not exist", dir.to_string_lossy().replace('\\', "/")));
            }
            out.push(dir);
        }
        Ok(out)
    }

    /// Pfade relativ zum Projektverzeichnis mit `/`; "" für das Verzeichnis selbst
    pub fn relative(&self, paths: &[PathBuf]) -> Vec<String> {
        paths.iter().map(|p| p.strip_prefix(&self.project_dir).unwrap_or(p).to_string_lossy().replace('\\', "/")).collect()
    }

    /// Dateien, von denen die gebaute Bibliothek abhängt (R-15.20), relativ zum Projektverzeichnis
    /// und sortiert; Ordner mit `${NAME}` gehören nicht zum Projekt (R-15.32)
    pub fn covered_files(&self) -> Vec<String> {
        let own = |d: &&PathBuf| variable(&d.to_string_lossy()) == Some("");
        let dirs: Vec<PathBuf> = self.include.iter().chain(&self.lib_paths).chain(&self.bin_paths).filter(own).cloned().collect();
        crate::registry::native_files_of(&self.project_dir, &self.relative(&self.sources), &self.relative(&dirs))
    }
}

#[derive(Debug)]
pub struct Project {
    pub name: String,
    pub kind: ProjectKind,
    pub dir: PathBuf,
    /// direkte Abhängigkeiten (Indizes in `Workspace::projects`); die Standardbibliothek zählt nicht
    pub deps: Vec<usize>,
    pub is_std: bool,
    /// Einzeldatei-Test ohne `cres.yaml`: keine Prüfung von Paket und Verzeichnis
    pub single_file: bool,
    /// Datei mit `main` laut `cres.yaml`
    pub main_file: Option<PathBuf>,
    pub yaml: Option<PathBuf>,
    /// gewählte Version einer Bibliothek aus dem Verzeichnis (R-11.19)
    pub registry_version: Option<Version>,
    /// `native: true` (R-15.13): das Projekt darf extern-Klassen deklarieren
    pub native: bool,
    /// `nativePaths` (R-15.4): Ordner, in denen C-Bibliotheken zuerst gesucht werden
    pub native_paths: Vec<PathBuf>,
    /// `nativeLibraries` (R-15.19 bis R-15.22)
    pub native_libs: Vec<NativeLib>,
    /// je Eintrag in `deps`: Zeile der Abhängigkeit und ob `allowNative: true` gesetzt ist (R-15.14)
    pub dep_lines: Vec<(u32, bool)>,
    /// bringt C-Code mit (R-15.14, V-15.8): native oder eine Abhängigkeit mit C-Code
    pub brings_c: bool,
}

#[derive(Debug)]
pub struct SourceFile {
    pub path: PathBuf,
    pub project: usize,
    pub unit: CompilationUnit,
    /// Paket laut Verzeichnis (R-11.2); `None` bei Einzeldateien
    pub expected_package: Option<String>,
    /// M41: Ketten in der Datei, Text und Symbole für ein erneutes Lesen mit Rückmeldungen
    pub chains: cres_syntax::desugar::ChainInfo,
    pub text: String,
    pub syms: HashSet<String>,
}

impl SourceFile {
    pub fn package(&self) -> String {
        self.unit.package.as_ref().map(|q| q.to_dotted()).unwrap_or_default()
    }
}

#[derive(Debug, Default)]
pub struct Workspace {
    pub projects: Vec<Project>,
    pub files: Vec<SourceFile>,
    pub diags: Vec<Diag>,
    /// Releasemodus: Symbol `release` statt `debug` (R-11.24)
    pub release: bool,
    /// Der andere Modus ergibt womöglich ein anderes Programm: Eine Datei enthält eine Direktive oder
    /// eine `cres.yaml` `symbols` (R-11.24)
    pub by_mode: bool,
    /// Bibliotheken aus dem Verzeichnis mit Version und Prüfsumme, nach Namen sortiert
    /// (Name, Version, Prüfsumme, native nach R-15.15)
    pub resolved: Vec<(String, Version, String, bool)>,
    /// Anforderungen `version` aus dem Programm und seinen lokalen Abhängigkeiten
    reqs: Vec<Req>,
    /// Plätze in `Project::deps`, die auf eine Bibliothek aus dem Verzeichnis zeigen
    links: Vec<Link>,
    /// `registry` aus der `cres.yaml` des Programms: Datei, Zeile, Pfad (None: kein Text)
    registry_entry: Option<(PathBuf, u32, Option<String>)>,
    /// `registry` nennt eine ungültige Adresse, und das ist gemeldet (R-11.32)
    registry_bad: bool,
    /// lädt gerade eine Bibliothek aus dem Verzeichnis
    in_registry: bool,
    expect_version: Option<Version>,
    /// `lock`: ohne vorhandene Sperrdatei auflösen (R-11.30)
    ignore_lock: bool,
    /// Eine Datei hat keinen Baum (Syntaxfehler oder nicht lesbar): Ihre Deklarationen fehlen, und
    /// was die Prüfung danach meldete, folgte nur daraus (R-1.5)
    pub treeless: bool,
}

/// Eine Abhängigkeit mit `version` (R-11.15, R-11.19)
#[derive(Debug, Clone)]
struct Req {
    yaml: PathBuf,
    line: u32,
    name: String,
    min: Version,
}

#[derive(Debug)]
struct Link {
    project: usize,
    slot: usize,
    name: String,
    yaml: PathBuf,
    line: u32,
}

/// Platzhalter in `Project::deps`, bis die Bibliothek aus dem Verzeichnis geladen ist
const PENDING: usize = usize::MAX;

const KEYS: &[&str] = &["name", "version", "type", "main", "sources", "dependencies", "registry", "symbols", "native", "nativePaths", "nativeLibraries"];
const REQUIRED: &[&str] = &["name", "version", "type", "sources"];

fn host_os() -> &'static str {
    if cfg!(windows) {
        "windows"
    } else if cfg!(target_os = "macos") {
        "macos"
    } else {
        "linux"
    }
}

fn is_keyword(s: &str) -> bool {
    cres_syntax::lexer::Keyword::lookup(s).is_some()
}

fn canonical(p: &Path) -> PathBuf {
    std::fs::canonicalize(p).unwrap_or_else(|_| normalize(p))
}

/// Warum `name` kein eigenes Symbol sein kann (R-11.24)
fn symbol_problem(name: &str) -> Option<String> {
    if ["debug", "release", "windows", "linux", "macos"].contains(&name) {
        return Some(format!("The symbol {name} is set by the compiler"));
    }
    (!registry::ascii_name(name)).then(|| format!("'{name}' is not a name for a symbol"))
}

/// Die Teile eines Pfads, `.` und `..` rein textuell aufgelöst: Führende `..` bleiben stehen, an einer
/// Wurzel enden sie.
fn lexical_parts(p: &Path) -> Vec<Component<'_>> {
    let mut parts = Vec::new();
    for part in p.components() {
        match (part, parts.last()) {
            (Component::CurDir, _) | (Component::ParentDir, Some(Component::RootDir)) => {}
            (Component::ParentDir, Some(Component::Normal(_))) => {
                parts.pop();
            }
            // Ohne einen Namen dahinter sind "//./" und "//?/" keine Freigabe (R-13.20), ebenso wenig
            // ist es "//?/UNC/server"; das ist dasselbe wie "//server".
            (Component::Prefix(x), _) => match x.kind() {
                Prefix::DeviceNS(n) if n.is_empty() => {}
                Prefix::Verbatim(n) if n.is_empty() => {
                    parts.extend([Component::RootDir, Component::Normal("?".as_ref())]);
                }
                Prefix::VerbatimUNC(server, share) if share.is_empty() => {
                    parts.push(Component::RootDir);
                    if !server.is_empty() {
                        parts.push(Component::Normal(server));
                    }
                }
                _ => parts.push(part),
            },
            // der Trenner hinter einem solchen Anfang
            (Component::RootDir, Some(Component::RootDir | Component::Normal(_))) => {}
            _ => parts.push(part),
        }
    }
    // Hinter `\\?\` nennt Rust die Wurzel nur, wenn dort ein Trenner steht, etwa nicht bei "//?/C:/a/.."
    if matches!(parts.first(), Some(Component::Prefix(x)) if x.kind().is_verbatim()) && parts.get(1) != Some(&Component::RootDir) {
        parts.insert(1, Component::RootDir);
    }
    parts
}

/// Setzt einen Pfad aus Teilen zusammen. `PathBuf::push` finge unter Windows bei einem Teil wie `C:`
/// mitten im Pfad von vorn an.
fn join_parts(parts: &[Component]) -> PathBuf {
    let mut text = std::ffi::OsString::new();
    let mut open = false;
    for part in parts {
        let name = matches!(part, Component::Normal(_) | Component::ParentDir);
        if open && name {
            text.push(std::path::MAIN_SEPARATOR_STR);
        }
        text.push(part.as_os_str());
        open = name;
    }
    text.into()
}

/// Absoluter Pfad ohne `.` und `..`, rein textuell (ohne Verweise aufzulösen).
pub fn normalize(p: &Path) -> PathBuf {
    let abs = std::path::absolute(p).unwrap_or_else(|_| p.to_path_buf());
    join_parts(&lexical_parts(&abs))
}

/// Grund eines Lesefehlers auf Englisch wie die übrigen Meldungen; der Text des Systems hat dessen Sprache
pub fn io_problem(e: &std::io::Error) -> String {
    match e.kind() {
        std::io::ErrorKind::NotFound => "the file does not exist".into(),
        std::io::ErrorKind::InvalidData => "the file is not text in UTF-8".into(),
        _ => e.to_string(),
    }
}

/// Pfad in der Form der Ausgaben: `/` als Trenner, ohne das Windows-Präfix `\\?\` vor einem
/// Laufwerk oder einer Freigabe. Vor etwas anderem (`\\?\Volume{…}`) gehört es zum Pfad.
pub fn slash_path(p: &Path) -> String {
    let s = p.display().to_string();
    if let Some(unc) = s.strip_prefix(r"\\?\UNC\").filter(|t| !t.is_empty()) {
        return format!("//{}", unc.replace('\\', "/"));
    }
    let drive = |t: &&str| t.as_bytes().first().is_some_and(u8::is_ascii_alphabetic) && t.as_bytes().get(1) == Some(&b':');
    s.strip_prefix(r"\\?\").filter(drive).unwrap_or(&s).replace('\\', "/")
}

/// Normalisiert einen Cres-Pfad rein lexikalisch, ohne Arbeitsverzeichnis oder Dateizugriff.
pub fn lexical_path(text: &str) -> PathBuf {
    join_parts(&lexical_parts(Path::new(&text.replace('\\', "/"))))
}

pub fn relative_to(target: &str, base: &str) -> Option<String> {
    // Windows unterscheidet bei Laufwerken keine Groß- und Kleinschreibung (R-13.20).
    let drive = |text: &str| {
        let mut text = text.replace('\\', "/");
        if cfg!(windows) && text.as_bytes().get(1) == Some(&b':') {
            text[..1].make_ascii_uppercase();
        }
        text
    };
    let (target, base) = (drive(target), drive(base));
    let parts = lexical_parts(Path::new(&target));
    let tail = parts.strip_prefix(&lexical_parts(Path::new(&base))[..])?;
    // Auch bei leerer Basis muss das Ergebnis innerhalb der Basis liegen.
    if tail.iter().any(|c| !matches!(c, Component::Normal(_))) {
        return None;
    }
    Some(if tail.is_empty() { ".".into() } else { slash_path(&join_parts(tail)) })
}

impl Workspace {
    fn diag(&mut self, file: &Path, line: u32, rule: &'static str, message: impl Into<String>) {
        self.diags.push(Diag::error(file, Span { line, col: 0 }, rule, message));
    }

    /// Lädt einen Test oder ein Programm: eine einzelne `.cres`-Datei oder ein
    /// Verzeichnis mit `cres.yaml`. Die Standardbibliothek kommt aus `std_dir`.
    pub fn load(input: &Path, std_dir: &Path) -> Workspace {
        Workspace::load_mode(input, std_dir, false)
    }

    /// Wie `load`, im Debug- oder Releasemodus (bedingte Kompilierung, R-11.24).
    pub fn load_mode(input: &Path, std_dir: &Path, release: bool) -> Workspace {
        Workspace::load_with(input, std_dir, release, false)
    }

    /// Für den Befehl `lock`: löst ohne die vorhandene `cres.lock` auf (R-11.30).
    pub fn load_for_lock(input: &Path, std_dir: &Path) -> Workspace {
        Workspace::load_with(input, std_dir, false, true)
    }

    fn load_with(input: &Path, std_dir: &Path, release: bool, ignore_lock: bool) -> Workspace {
        crate::settle_chains(Workspace::load_raw(input, std_dir, release, ignore_lock))
    }

    /// Liest eine Datei erneut mit den Rückmeldungen der Prüfung zu ihren Ketten (M41).
    pub fn reread(&mut self, file: usize, fb: &HashSet<String>) {
        let f = &mut self.files[file];
        if let Ok(mut unit) = cres_syntax::parse(&f.text, &f.syms) {
            cres_syntax::unparen::strip(&mut unit);
            f.chains = cres_syntax::desugar::chains_with(&mut unit, fb);
            f.unit = unit;
        }
    }

    fn load_raw(input: &Path, std_dir: &Path, release: bool, ignore_lock: bool) -> Workspace {
        let mut ws = Workspace { release, ignore_lock, ..Workspace::default() };
        ws.load_std(std_dir);
        if input.is_dir() {
            let mut stack = Vec::new();
            ws.load_project(input, &mut stack, None);
            ws.resolve();
            ws.check_native();
        } else {
            let idx = ws.projects.len();
            ws.projects.push(Project {
                name: input.file_stem().map(|s| s.to_string_lossy().to_string()).unwrap_or_default(),
                kind: ProjectKind::Library,
                dir: input.parent().map(Path::to_path_buf).unwrap_or_default(),
                deps: Vec::new(),
                is_std: false,
                single_file: true,
                main_file: None,
                yaml: None,
                registry_version: None,
                native: false,
                native_paths: Vec::new(),
                native_libs: Vec::new(),
                dep_lines: Vec::new(),
                brings_c: false,
            });
            ws.parse_file(input, idx, None, &[]);
            let has_main = ws.files.last().is_some_and(|f| {
                f.project == idx && f.unit.decls.iter().any(|d| matches!(d, cres_syntax::ast::TopDecl::Main(_)))
            });
            if has_main {
                ws.projects[idx].kind = ProjectKind::Executable;
                ws.projects[idx].main_file = Some(input.to_path_buf());
            }
        }
        ws
    }

    fn load_std(&mut self, std_dir: &Path) {
        let idx = self.projects.len();
        self.projects.push(Project {
            name: "cres".into(),
            kind: ProjectKind::Library,
            dir: canonical(std_dir),
            deps: Vec::new(),
            is_std: true,
            single_file: false,
            main_file: None,
            yaml: None,
            registry_version: None,
            native: false,
            native_paths: Vec::new(),
            native_libs: Vec::new(),
            dep_lines: Vec::new(),
            brings_c: false,
        });
        self.load_sources(&canonical(std_dir), idx, &[]);
    }

    fn parse_file(&mut self, path: &Path, project: usize, expected: Option<String>, symbols: &[String]) {
        let source = match std::fs::read_to_string(path) {
            Ok(s) => s,
            Err(e) => {
                self.diag(path, 1, "R-11.1", format!("Could not read file: {}", io_problem(&e)));
                self.treeless = true;
                return;
            }
        };
        self.by_mode |= cres_syntax::preprocess::has_directive(&source);
        let mode = if self.release { "release" } else { "debug" };
        let mut syms: HashSet<String> = [mode, host_os()].iter().map(|s| s.to_string()).collect();
        syms.extend(symbols.iter().cloned());
        match cres_syntax::parse(&source, &syms) {
            Ok(mut unit) => {
                // Klammern, die nur gruppieren, vor allem anderen entfernen (R-8.6)
                cres_syntax::unparen::strip(&mut unit);
                let chains = cres_syntax::desugar::chains(&mut unit);
                let text = if chains.any() { source } else { String::new() };
                self.files.push(SourceFile { path: path.to_path_buf(), project, unit, expected_package: expected, chains, text, syms })
            }
            Err(e) => {
                self.diags.push(Diag::error(path, e.span, "Syntax", e.message));
                self.treeless = true;
            }
        }
    }

    fn load_sources(&mut self, src: &Path, project: usize, symbols: &[String]) {
        let mut files = Vec::new();
        collect_cres(src, &mut files);
        for f in files {
            let rel = f.parent().and_then(|p| p.strip_prefix(src).ok()).map(Path::to_path_buf).unwrap_or_default();
            let package = rel.components().map(|c| c.as_os_str().to_string_lossy().to_string()).collect::<Vec<_>>().join(".");
            self.parse_file(&f, project, Some(package), symbols);
        }
    }

    /// Lädt ein Projekt mit seinen lokalen Abhängigkeiten. `stack` enthält die Projekte,
    /// deren Abhängigkeiten gerade geladen werden (für R-11.16).
    fn load_project(&mut self, dir: &Path, stack: &mut Vec<PathBuf>, expected_name: Option<(&str, &Path, u32)>) -> Option<usize> {
        let dir = canonical(dir);
        if let Some(i) = self.projects.iter().position(|p| !p.is_std && p.dir == dir) {
            // R-11.15: jeder Eintrag nennt den Namen des Projekts, auch ein zweiter auf dasselbe Verzeichnis
            if let Some((want, file, line)) = expected_name {
                if want != self.projects[i].name {
                    let name = self.projects[i].name.clone();
                    self.diag(file, line, "R-11.15", format!("The project in {} is named '{name}', expected '{want}'", slash_path(&dir)));
                }
            }
            return Some(i);
        }
        let yaml_path = dir.join("cres.yaml");
        if !yaml_path.is_file() {
            match expected_name {
                Some((_, file, line)) => self.diag(file, line, "R-11.15", format!("{} does not contain cres.yaml", slash_path(&dir))),
                None => self.diag(&yaml_path, 1, "R-11.13", "The project directory does not contain cres.yaml"),
            }
            return None;
        }
        let text = self.read_yaml(&yaml_path)?;
        let doc = match yaml::parse(&text) {
            Ok(d) => d,
            Err(e) => {
                self.diag(&yaml_path, e.line, "R-11.13", e.message);
                return None;
            }
        };
        for (key, node) in doc.entries() {
            if !KEYS.contains(&key.as_str()) {
                self.diag(&yaml_path, node.line, "R-11.13", format!("Unknown entry '{key}'"));
            }
        }
        for key in REQUIRED {
            if doc.get(key).is_none() {
                self.diag(&yaml_path, 1, "R-11.13", format!("Missing entry '{key}'"));
            }
        }
        if let Some(v) = doc.get("version") {
            match v.as_str().and_then(Version::parse) {
                None => self.diag(&yaml_path, v.line, "R-11.27", "version must have the form MAJOR.MINOR.PATCH"),
                Some(found) => {
                    if let Some(want) = self.expect_version.filter(|w| *w != found) {
                        self.diag(&yaml_path, v.line, "R-11.26", format!(
                            "The library in {} has version {found}, expected {want}", slash_path(&dir)));
                    }
                }
            }
        }
        let name_node = doc.get("name");
        let name = name_node.and_then(Node::as_str).unwrap_or("").to_string();
        let name_line = name_node.map_or(1, |n| n.line);
        let named = name_node.is_some_and(|n| n.as_str().is_some());
        if name_node.is_some() && !named {
            self.diag(&yaml_path, name_line, "R-11.13", "name must be a text");
        } else if name == "cres" || name.starts_with("cres.") {
            self.diag(&yaml_path, name_line, "R-11.17", "The owner name cres is reserved for the standard library");
        } else if named && name.split('.').any(|p| p.is_empty() || is_keyword(p)) {
            self.diag(&yaml_path, name_line, "R-11.17", format!("Invalid name '{name}'"));
        }
        if let Some((want, file, line)) = expected_name.filter(|_| named) {
            if want != name {
                self.diag(file, line, "R-11.15", format!("The project in {} is named '{name}', expected '{want}'", slash_path(&dir)));
            } else if let Some(i) = self.projects.iter().position(|p| !p.is_std && p.name == name && p.kind == ProjectKind::Library) {
                // R-11.19: dieselbe Bibliothek aus einem zweiten Ordner; es bleibt beim ersten
                let other = self.projects[i].dir.clone();
                self.diag(file, line, "R-11.19", format!(
                    "'{name}' is included from two directories: {} and {}", slash_path(&other), slash_path(&dir)));
                return (!stack.contains(&other)).then_some(i);
            }
        }
        let kind = match doc.get("type").and_then(Node::as_str) {
            Some("executable") => ProjectKind::Executable,
            Some("library") => ProjectKind::Library,
            _ => {
                if let Some(t) = doc.get("type") {
                    self.diag(&yaml_path, t.line, "R-11.13", "type must be executable or library");
                }
                ProjectKind::Library
            }
        };
        let mut main_file = None;
        match doc.get("main") {
            Some(m) => match m.as_str().filter(|t| !t.is_empty()) {
                None => self.diag(&yaml_path, m.line, "R-11.13", "main must be a file path"),
                Some(t) if kind == ProjectKind::Executable => main_file = Some(canonical(&dir.join(t))),
                Some(_) => {
                    if doc.get("type").and_then(Node::as_str) == Some("library") {
                        self.diag(&yaml_path, m.line, "R-11.14", "A library has no main entry");
                    }
                }
            },
            None if kind == ProjectKind::Executable => self.diag(&yaml_path, 1, "R-11.13", "An executable requires a main entry"),
            None => {}
        }
        let idx = self.projects.len();
        self.projects.push(Project {
            name: name.clone(),
            kind,
            dir: dir.clone(),
            deps: Vec::new(),
            is_std: false,
            single_file: false,
            main_file,
            yaml: Some(yaml_path.clone()),
            registry_version: None,
            native: false,
            native_paths: Vec::new(),
            native_libs: Vec::new(),
            dep_lines: Vec::new(),
            brings_c: false,
        });
        // R-15.13: native, R-15.4: nativePaths
        if let Some(n) = doc.get("native") {
            match n.as_str() {
                Some("true") => self.projects[idx].native = true,
                Some("false") => {}
                _ => self.diag(&yaml_path, n.line, "R-11.13", "native must be true or false"),
            }
        }
        if let Some(list) = doc.get("nativePaths") {
            if !is_list(list) {
                self.diag(&yaml_path, list.line, "R-11.13", "nativePaths must be a list of directories");
            }
            for p in list.as_list() {
                match p.as_str() {
                    Some(rel) => {
                        let path = normalize(&dir.join(rel));
                        self.projects[idx].native_paths.push(path);
                    }
                    None => self.diag(&yaml_path, p.line, "R-11.13", "An entry of nativePaths must be a path"),
                }
            }
        }
        if let Some(list) = doc.get("nativeLibraries") {
            let native = self.projects[idx].native;
            let libs = self.read_native_libs(list, &yaml_path, &dir, native);
            self.projects[idx].native_libs = libs;
        }
        if idx == 1 && !self.in_registry {
            self.registry_entry =
                doc.get("registry").map(|r| (yaml_path.clone(), r.line, r.as_str().map(str::to_string)));
            // R-11.32: eine ungültige Adresse ist auch ohne Abhängigkeit mit version ein Fehler
            if let Some((_, line, Some(text))) = self.registry_entry.clone().filter(|e| e.2.as_deref().is_some_and(crate::netreg::is_url)) {
                if let Err(e) = crate::netreg::check_base(&text) {
                    self.diag(&yaml_path, line, "R-11.32", e);
                    self.registry_bad = true;
                }
            }
        }

        stack.push(dir.clone());
        let mut deps = Vec::new();
        let mut dep_lines = Vec::new();
        let mut dep_names: Vec<String> = Vec::new();
        if let Some(list) = doc.get("dependencies") {
            if !is_list(list) {
                self.diag(&yaml_path, list.line, "R-11.13", "dependencies must be a list");
            }
            for dep in list.as_list() {
                let dep_name = dep.get("name").and_then(Node::as_str).unwrap_or("").to_string();
                // R-11.13: nur bekannte Einträge; R-11.15: lokal (path) oder aus dem Verzeichnis (version)
                for (k, v) in dep.entries() {
                    if !["name", "path", "version", "allowNative"].contains(&k.as_str()) {
                        self.diag(&yaml_path, v.line, "R-11.13", format!("Unknown entry '{k}' in dependency '{dep_name}'"));
                    }
                }
                if dep.get("path").is_some() {
                    if let Some(v) = dep.get("version") {
                        self.diag(&yaml_path, v.line, "R-11.15", "A dependency is either local (path) or from the registry (version), not both");
                    }
                }
                let allow = match dep.get("allowNative") {
                    None => false,
                    Some(a) => match a.as_str() {
                        Some("true") => true,
                        Some("false") => false,
                        _ => {
                            self.diag(&yaml_path, a.line, "R-11.13", "allowNative must be true or false");
                            false
                        }
                    },
                };
                if !dep_name.is_empty() && dep_names.contains(&dep_name) {
                    self.diag(&yaml_path, dep.line, "R-11.15", format!("The dependency '{dep_name}' is listed more than once"));
                    continue;
                }
                dep_names.push(dep_name.clone());
                let before = deps.len();
                if self.in_registry && dep.get("path").is_some() {
                    // schon bei der Auflösung gemeldet (R-11.27)
                    continue;
                }
                if let Some(path) = dep.get("path") {
                    let Some(rel) = path.as_str() else {
                        self.diag(&yaml_path, path.line, "R-11.15", "path must be a file path");
                        continue;
                    };
                    let target = canonical(&dir.join(rel));
                    if stack.contains(&target) {
                        self.diag(&yaml_path, path.line, "R-11.16", format!("Dependency cycle through '{dep_name}'"));
                        continue;
                    }
                    if let Some(d) = self.load_project(&target, stack, Some((&dep_name, &yaml_path, path.line))) {
                        if self.projects[d].kind != ProjectKind::Library {
                            self.diag(&yaml_path, path.line, "R-11.15", format!("'{dep_name}' is not a library"));
                        }
                        deps.push(d);
                    }
                } else if let Some(v) = dep.get("version") {
                    match v.as_str().and_then(Version::parse_min) {
                        Some(min) => {
                            if !self.in_registry {
                                self.reqs.push(Req { yaml: yaml_path.clone(), line: v.line, name: dep_name.clone(), min });
                            }
                            self.links.push(Link { project: idx, slot: deps.len(), name: dep_name, yaml: yaml_path.clone(), line: v.line });
                            deps.push(PENDING);
                        }
                        // im Verzeichnis schon bei der Auflösung gemeldet
                        None if self.in_registry => {}
                        None => self.diag(&yaml_path, v.line, "R-11.27", format!("Invalid version in dependency '{dep_name}'")),
                    }
                } else {
                    self.diag(&yaml_path, dep.line, "R-11.15", "A dependency requires path or version");
                }
                if deps.len() > before {
                    dep_lines.push((dep.line, allow));
                }
            }
        }
        stack.pop();
        self.projects[idx].deps = deps;
        self.projects[idx].dep_lines = dep_lines;

        let mode = if self.release { "release" } else { "debug" };
        let mut symbols: Vec<String> = Vec::new();
        if let Some(syms) = doc.get("symbols") {
            self.by_mode = true;
            if !matches!(syms.value, Value::Map(_)) {
                self.diag(&yaml_path, syms.line, "R-11.13", "symbols must map debug and release to lists");
            }
            for (key, list) in syms.entries() {
                if key != "debug" && key != "release" {
                    self.diag(&yaml_path, list.line, "R-11.13", format!("Unknown mode '{key}'"));
                } else if !is_list(list) || list.as_list().iter().any(|s| s.as_str().is_none()) {
                    self.diag(&yaml_path, list.line, "R-11.13", format!("{key} must be a list of symbols"));
                } else {
                    for s in list.as_list() {
                        let text = s.as_str().unwrap_or("");
                        if let Some(problem) = symbol_problem(text) {
                            self.diag(&yaml_path, s.line, "R-11.24", problem);
                        } else if key == mode {
                            symbols.push(text.to_string());
                        }
                    }
                }
            }
        }
        if let Some(sources) = doc.get("sources") {
            if !is_list(sources) {
                self.diag(&yaml_path, sources.line, "R-11.13", "sources must be a list of source directories");
            }
            let mut roots: Vec<(PathBuf, String)> = Vec::new();
            for s in sources.as_list() {
                let Some(rel) = s.as_str().filter(|t| !t.is_empty()) else {
                    self.diag(&yaml_path, s.line, "R-11.13", "A source directory must be a path");
                    continue;
                };
                let src = normalize(&dir.join(rel));
                if !src.is_dir() {
                    self.diag(&yaml_path, s.line, "R-11.13", format!("Source directory {} is missing", slash_path(&src)));
                    continue;
                }
                // R-11.13: Eine Datei gehört zu genau einem Quellordner
                let src = canonical(&src);
                if let Some((other, shown)) = roots.iter().rev().find(|(r, _)| r.starts_with(&src) || src.starts_with(r)) {
                    let message = if *other == src {
                        format!("The source directory {rel} is listed more than once")
                    } else {
                        format!("The source directories {shown} and {rel} overlap")
                    };
                    self.diag(&yaml_path, s.line, "R-11.13", message);
                    continue;
                }
                roots.push((src.clone(), rel.to_string()));
                self.load_sources(&src, idx, &symbols);
            }
        }
        Some(idx)
    }

    /// Text einer `cres.yaml`; `None`, wenn sie sich nicht lesen lässt, und das ist gemeldet
    fn read_yaml(&mut self, path: &Path) -> Option<String> {
        let text = std::fs::read_to_string(path).ok();
        if text.is_none() {
            self.diag(path, 1, "R-11.13", "cres.yaml cannot be read; it must be a text file in UTF-8");
        }
        text
    }
}

impl Workspace {
    /// Das Verzeichnis des Programms (R-11.26); meldet einen Fehler, wenn es fehlt.
    fn registry_dir(&mut self, req: &Req) -> Option<Reg> {
        if self.registry_bad {
            return None;
        }
        match self.registry_entry.clone() {
            Some((yaml, line, Some(text))) if crate::netreg::is_url(&text) => match NetRegistry::open(&text) {
                Ok(n) => Some(Reg::Net(n)),
                Err(e) => {
                    self.diag(&yaml, line, "R-11.32", e);
                    None
                }
            },
            Some((yaml, line, Some(text))) => {
                let d = self.projects[1].dir.join(&text);
                if d.is_dir() {
                    return Some(Reg::Dir(canonical(&d)));
                }
                self.diag(&yaml, line, "R-11.26", format!("Registry directory {} does not exist", slash_path(&canonical(&d))));
                None
            }
            Some((yaml, line, None)) => {
                self.diag(&yaml, line, "R-11.26", "registry must be a directory path");
                None
            }
            None => match std::env::var("CRES_REGISTRY") {
                Ok(v) if crate::netreg::is_url(&v) => match NetRegistry::open(&v) {
                    Ok(n) => Some(Reg::Net(n)),
                    Err(e) => {
                        self.diag(&req.yaml, req.line, "R-11.32", format!("{e} (CRES_REGISTRY)"));
                        None
                    }
                },
                Ok(v) if !v.is_empty() => {
                    let d = PathBuf::from(&v);
                    if d.is_dir() {
                        return Some(Reg::Dir(canonical(&d)));
                    }
                    self.diag(&req.yaml, req.line, "R-11.26", format!(
                        "Registry directory {} (CRES_REGISTRY) does not exist", slash_path(&canonical(&d))));
                    None
                }
                _ => {
                    self.diag(&req.yaml, req.line, "R-11.26",
                        "No registry: set registry in cres.yaml or the environment variable CRES_REGISTRY");
                    None
                }
            },
        }
    }

    /// Wählt die Bibliotheken aus dem Verzeichnis (R-11.19, R-11.28), prüft `cres.lock`
    /// (R-11.20, R-11.30), lädt die gewählten Versionen und verknüpft die Abhängigkeiten.
    fn resolve(&mut self) {
        if self.projects.len() < 2 {
            return;
        }
        let lock_path = self.projects[1].dir.join("cres.lock");
        let mut lock: Option<Vec<LockEntry>> = None;
        if !self.ignore_lock && lock_path.is_file() {
            match std::fs::read_to_string(&lock_path) {
                Ok(text) => match registry::parse_lock(&text) {
                    Ok(entries) => lock = Some(entries),
                    Err((line, message)) => {
                        self.diag(&lock_path, line, "R-11.20", message);
                        self.drop_pending();
                        return;
                    }
                },
                Err(_) => {
                    self.diag(&lock_path, 1, "R-11.20", "cres.lock cannot be read; it must be a text file in UTF-8");
                    self.drop_pending();
                    return;
                }
            }
        }
        let mut queue = std::mem::take(&mut self.reqs);
        let local: HashSet<String> = self.projects.iter().filter(|p| !p.is_std).map(|p| p.name.clone()).collect();
        let mut reg: Option<Reg> = None;
        let mut reg_failed = false;
        // Ordner der erreichten Versionen
        let mut dirs: HashMap<(String, Version), PathBuf> = HashMap::new();
        let mut major: HashMap<String, u64> = HashMap::new();
        let mut first: HashMap<String, (PathBuf, u32)> = HashMap::new();
        let mut order: Vec<String> = Vec::new();
        let mut selected: HashMap<String, Version> = HashMap::new();
        let mut visited: HashSet<(String, Version)> = HashSet::new();
        let mut failed: HashSet<(String, Version)> = HashSet::new();
        // Bibliotheken, die irgendeine Anforderung nennt (auch wenn sie scheitert)
        let mut requested: HashSet<String> = HashSet::new();
        let mut qi = 0;
        while qi < queue.len() {
            let req = queue[qi].clone();
            qi += 1;
            if reg.is_none() {
                match self.registry_dir(&req) {
                    Some(d) => reg = Some(d),
                    None => {
                        reg_failed = true;
                        break;
                    }
                }
            }
            let name = req.name.clone();
            if name == "cres" || name.starts_with("cres.") {
                self.diag(&req.yaml, req.line, "R-11.17", "The owner name cres is reserved for the standard library");
                continue;
            }
            if !registry::valid_registry_name(&name) {
                self.diag(&req.yaml, req.line, "R-11.17", format!("'{name}': a library from the registry is named owner.name"));
                continue;
            }
            if local.contains(&name) {
                self.diag(&req.yaml, req.line, "R-11.15", format!("'{name}' is both a local dependency and one from the registry"));
                continue;
            }
            requested.insert(name.clone());
            match major.get(&name) {
                Some(&m) if m != req.min.0 => {
                    self.diag(&req.yaml, req.line, "R-11.19", format!("'{name}' is required in major versions {m} and {}", req.min.0));
                    continue;
                }
                Some(_) => {}
                None => {
                    major.insert(name.clone(), req.min.0);
                }
            }
            let Some(source) = reg.as_mut() else { break };
            let node = if let Some(entries) = &lock {
                let Some(e) = entries.iter().find(|e| e.name == name) else {
                    self.diag(&req.yaml, req.line, "R-11.20", format!("cres.lock does not list '{name}'; run the lock command"));
                    continue;
                };
                let v = e.version;
                if v.0 != req.min.0 || v < req.min {
                    self.diag(&req.yaml, req.line, "R-11.20", format!(
                        "cres.lock is out of date: '{name}' {v} does not satisfy {}; run the lock command", req.min));
                    continue;
                }
                match source.version_dir(&name, v) {
                    Ok(Some(d)) => {
                        dirs.insert((name.clone(), v), d);
                    }
                    Ok(None) => {
                        self.diag(&req.yaml, req.line, "R-11.26", format!("'{name}' {v} is not in the registry"));
                        continue;
                    }
                    Err(e) => {
                        self.diag(&req.yaml, req.line, "R-11.36", e);
                        continue;
                    }
                }
                v
            } else {
                let list = match source.versions(&name) {
                    Ok(Some(l)) => l,
                    Ok(None) => {
                        self.diag(&req.yaml, req.line, "R-11.26", format!("Library '{name}' is not in the registry"));
                        continue;
                    }
                    Err(e) => {
                        self.diag(&req.yaml, req.line, "R-11.36", e);
                        reg_failed = true;
                        break;
                    }
                };
                let found = list.into_iter().find(|(v, withdrawn)| !withdrawn && v.0 == req.min.0 && *v >= req.min);
                let Some((v, _)) = found else {
                    self.diag(&req.yaml, req.line, "R-11.19", format!(
                        "No version of '{name}' satisfies {} (same major version, not withdrawn)", req.min));
                    continue;
                };
                v
            };
            if !first.contains_key(&name) {
                first.insert(name.clone(), (req.yaml.clone(), req.line));
                order.push(name.clone());
            }
            let sel = selected.entry(name.clone()).or_insert(node);
            if node > *sel {
                *sel = node;
            }
            if !visited.insert((name.clone(), node)) {
                continue;
            }
            let node_dir = match dirs.get(&(name.clone(), node)) {
                Some(d) => d.clone(),
                None => match source.version_dir(&name, node) {
                    Ok(Some(d)) => d,
                    Ok(None) => {
                        self.diag(&req.yaml, req.line, "R-11.26", format!("'{name}' {node} is not in the registry"));
                        failed.insert((name, node));
                        continue;
                    }
                    Err(e) => {
                        self.diag(&req.yaml, req.line, "R-11.36", e);
                        failed.insert((name, node));
                        continue;
                    }
                },
            };
            let node_dir = canonical(&node_dir);
            dirs.insert((name.clone(), node), node_dir.clone());
            let yaml_path = node_dir.join("cres.yaml");
            if !yaml_path.is_file() {
                self.diag(&req.yaml, req.line, "R-11.26", format!("{} does not contain cres.yaml", slash_path(&node_dir)));
                failed.insert((name, node));
                continue;
            }
            let Some(text) = self.read_yaml(&yaml_path) else {
                failed.insert((name, node));
                continue;
            };
            let doc = match yaml::parse(&text) {
                Ok(d) => d,
                Err(e) => {
                    self.diag(&yaml_path, e.line, "R-11.13", e.message);
                    failed.insert((name, node));
                    continue;
                }
            };
            if let Some(list) = doc.get("dependencies") {
                for dep in list.as_list() {
                    let dep_name = dep.get("name").and_then(Node::as_str).unwrap_or("").to_string();
                    if let Some(p) = dep.get("path") {
                        self.diag(&yaml_path, p.line, "R-11.27", "A library from the registry cannot have path dependencies");
                    } else if let Some(v) = dep.get("version") {
                        match v.as_str().and_then(Version::parse_min) {
                            Some(min) => queue.push(Req { yaml: yaml_path.clone(), line: v.line, name: dep_name, min }),
                            None => self.diag(&yaml_path, v.line, "R-11.27", format!("Invalid version in dependency '{dep_name}'")),
                        }
                    }
                }
            }
        }
        if let (Some(entries), false) = (&lock, reg_failed) {
            for e in entries {
                if !requested.contains(&e.name) {
                    self.diag(&lock_path, e.line, "R-11.20", format!(
                        "cres.lock lists '{}', which is not needed; run the lock command", e.name));
                }
            }
        }
        if reg.is_none() {
            self.drop_pending();
            return;
        }
        let mut index: HashMap<String, usize> = HashMap::new();
        for name in &order {
            let v = selected[name];
            if failed.contains(&(name.clone(), v)) {
                continue;
            }
            let Some(dir) = dirs.get(&(name.clone(), v)).cloned() else { continue };
            let (fy, fl) = first[name].clone();
            self.in_registry = true;
            self.expect_version = Some(v);
            let mut stack = Vec::new();
            let loaded = self.load_project(&dir, &mut stack, Some((name, &fy, fl)));
            self.in_registry = false;
            self.expect_version = None;
            let Some(i) = loaded else { continue };
            self.projects[i].registry_version = Some(v);
            index.insert(name.clone(), i);
            let pdir = self.projects[i].dir.clone();
            match registry::checksum(&pdir) {
                Ok(sum) => {
                    let native = self.projects[i].native;
                    if let Some(e) = lock.as_ref().and_then(|l| l.iter().find(|e| &e.name == name)) {
                        if e.checksum != sum {
                            self.diag(&lock_path, e.checksum_line, "R-11.20", format!(
                                "The checksum of '{name}' {v} does not match cres.lock: the library has changed"));
                        } else if e.native != native {
                            self.diag(&lock_path, e.line, "R-15.15", format!(
                                "cres.lock and '{name}' {v} disagree about native; run the lock command"));
                        }
                    }
                    self.resolved.push((name.clone(), v, sum, native));
                }
                Err(e) => self.diag(&pdir.join("cres.yaml"), 1, "R-11.29", format!("Could not compute the checksum: {e}")),
            }
        }
        self.resolved.sort_by(|a, b| a.0.cmp(&b.0));
        let links = std::mem::take(&mut self.links);
        for l in &links {
            if let Some(&d) = index.get(&l.name) {
                self.projects[l.project].deps[l.slot] = d;
                if self.projects[d].kind != ProjectKind::Library {
                    self.diag(&l.yaml, l.line, "R-11.15", format!("'{}' is not a library", l.name));
                }
            }
        }
        // R-11.16 im Verzeichnis: Zyklen über Abhängigkeiten mit version
        let mut state: HashMap<usize, u8> = HashMap::new();
        for name in &order {
            if let Some(&p) = index.get(name) {
                self.cycles(p, &links, &mut state);
            }
        }
        self.drop_pending();
    }

    fn cycles(&mut self, p: usize, links: &[Link], state: &mut HashMap<usize, u8>) {
        if state.get(&p).copied().unwrap_or(0) != 0 {
            return;
        }
        state.insert(p, 1);
        for slot in 0..self.projects[p].deps.len() {
            let d = self.projects[p].deps[slot];
            if d == PENDING || self.projects[d].registry_version.is_none() {
                continue;
            }
            match state.get(&d).copied().unwrap_or(0) {
                1 => {
                    if let Some(l) = links.iter().find(|l| l.project == p && l.slot == slot) {
                        let (yaml, line, name) = (l.yaml.clone(), l.line, l.name.clone());
                        self.diag(&yaml, line, "R-11.16", format!("Dependency cycle through '{name}'"));
                    }
                    self.projects[p].deps[slot] = PENDING;
                }
                0 => self.cycles(d, links, state),
                _ => {}
            }
        }
        state.insert(p, 2);
    }

    /// R-15.14, V-15.8: Welche Projekte bringen C-Code mit, und hat jede Abhängigkeit auf
    /// ein solches Projekt `allowNative: true`?
    fn check_native(&mut self) {
        let n = self.projects.len();
        // Abhängigkeiten zeigen auf Projekte, die früher oder später geladen wurden; bis zum Fixpunkt rechnen.
        let mut source: Vec<Option<usize>> = (0..n).map(|p| self.projects[p].native.then_some(p)).collect();
        loop {
            let mut changed = false;
            for p in 0..n {
                if source[p].is_some() {
                    continue;
                }
                if let Some(s) = self.projects[p].deps.iter().find_map(|&d| source.get(d).copied().flatten()) {
                    source[p] = Some(s);
                    changed = true;
                }
            }
            if !changed {
                break;
            }
        }
        for p in 0..n {
            self.projects[p].brings_c = source[p].is_some();
        }
        for p in 0..n {
            let Some(yaml) = self.projects[p].yaml.clone() else { continue };
            for (k, &d) in self.projects[p].deps.clone().iter().enumerate() {
                let (line, allow) = self.projects[p].dep_lines.get(k).copied().unwrap_or((1, false));
                let name = self.projects[d].name.clone();
                match source[d] {
                    Some(s) if !allow => {
                        let origin = if s == d { String::new() } else { format!(" (through '{}')", self.projects[s].name) };
                        self.diag(&yaml, line, "R-15.14", format!(
                            "'{name}' brings C code{origin}; allow it with allowNative: true"));
                    }
                    None if allow => {
                        self.diags.push(Diag { warning: true, ..Diag::error(&yaml, cres_syntax::Span { line, col: 0 }, "R-15.14", format!(
                            "allowNative is set, but '{name}' brings no C code")) });
                    }
                    _ => {}
                }
            }
        }
    }

    fn drop_pending(&mut self) {
        self.links.clear();
        for p in &mut self.projects {
            let mut lines = std::mem::take(&mut p.dep_lines).into_iter();
            let mut kept = Vec::new();
            p.deps.retain(|&d| {
                let line = lines.next().unwrap_or((0, false));
                if d != PENDING {
                    kept.push(line);
                }
                d != PENDING
            });
            p.dep_lines = kept;
        }
    }
}

impl Workspace {
    /// Texte der Liste zum Schlüssel `key` und zum Schlüssel dieser Plattform (`keyWindows`,
    /// `keyLinux`, `keyMacos`) in einem Eintrag von nativeLibraries.
    fn native_list(&mut self, entry: &Node, key: &str, yaml_path: &Path) -> Vec<String> {
        let os = if cfg!(windows) { "Windows" } else if cfg!(target_os = "macos") { "Macos" } else { "Linux" };
        let mut out = Vec::new();
        for k in [key.to_string(), format!("{key}{os}")] {
            let Some(n) = entry.get(&k) else { continue };
            if !is_list(n) {
                self.diag(yaml_path, n.line, "R-11.13", format!("{k} must be a list"));
                continue;
            }
            for x in n.as_list() {
                match x.as_str() {
                    Some(t) if !t.is_empty() => out.push(t.to_string()),
                    _ => self.diag(yaml_path, x.line, "R-11.13", format!("An entry of {k} must be a text")),
                }
            }
        }
        out
    }

    fn native_flag(&mut self, entry: &Node, key: &str, yaml_path: &Path) -> bool {
        let Some(n) = entry.get(key) else { return false };
        match n.as_str() {
            Some("true") => true,
            Some("false") => false,
            _ => {
                self.diag(yaml_path, n.line, "R-11.13", format!("{key} must be true or false"));
                false
            }
        }
    }

    /// Kennung der Bibliothek `name`, die das Projekt `proj` deklariert: Ein Eintrag gilt nur für
    /// sein Projekt (R-15.19), zwei Projekte dürfen also denselben Namen für verschiedene
    /// Bibliotheken verwenden. Ohne Eintrag ist es überall dieselbe des Systems (R-15.4).
    pub fn library_id(&self, proj: usize, name: &str) -> String {
        if self.projects[proj].native_libs.iter().any(|n| n.name == name) {
            format!("{proj}:{name}")
        } else {
            name.to_string()
        }
    }

    /// Die Projekte, jedes hinter seinen Abhängigkeiten (R-13.97). In `projects` stehen die aus dem
    /// Verzeichnis hinter allen lokalen, auch hinter denen, die sie brauchen.
    pub fn dependency_order(&self) -> Vec<usize> {
        fn visit(ws: &Workspace, p: usize, seen: &mut HashSet<usize>, out: &mut Vec<usize>) {
            if p < ws.projects.len() && seen.insert(p) {
                for &d in &ws.projects[p].deps {
                    visit(ws, d, seen, out);
                }
                out.push(p);
            }
        }
        let (mut seen, mut out) = (HashSet::new(), Vec::new());
        for p in 0..self.projects.len() {
            visit(self, p, &mut seen, &mut out);
        }
        out
    }

    /// nativeLibraries (R-15.19 bis R-15.22)
    fn read_native_libs(&mut self, list: &Node, yaml_path: &Path, dir: &Path, native: bool) -> Vec<NativeLib> {
        let mut out: Vec<NativeLib> = Vec::new();
        if !native {
            self.diag(yaml_path, list.line, "R-15.19", "nativeLibraries requires native: true");
        }
        if !is_list(list) {
            self.diag(yaml_path, list.line, "R-11.13", "nativeLibraries must be a list of entries with a name");
            return out;
        }
        const PLAIN: &[&str] = &["name", "sources", "cppStandard", "shared", "dynamicRuntime", "optional"];
        const PER_OS: &[&str] = &["include", "defines", "libs", "libPaths", "binPaths", "files"];
        let root = normalize(dir);
        let inside = |p: &Path| {
            if cfg!(windows) {
                let a = p.to_string_lossy().to_lowercase();
                let b = root.to_string_lossy().to_lowercase();
                a.starts_with(&b) && a[b.len()..].starts_with(['\\', '/'])
            } else {
                p.starts_with(&root) && p != root
            }
        };
        for e in list.as_list() {
            let name = match e.get("name").and_then(Node::as_str) {
                Some(n) if !n.is_empty() => n.to_string(),
                _ => {
                    self.diag(yaml_path, e.line, "R-11.13", "An entry of nativeLibraries requires a name");
                    continue;
                }
            };
            for (k, v) in e.entries() {
                let ok = PLAIN.contains(&k.as_str())
                    || PER_OS.iter().any(|b| k == b || *k == format!("{b}Windows") || *k == format!("{b}Linux") || *k == format!("{b}Macos"));
                if !ok {
                    self.diag(yaml_path, v.line, "R-11.13", format!("Unknown entry '{k}' in nativeLibraries"));
                }
            }
            if out.iter().any(|o| o.name == name) {
                self.diag(yaml_path, e.line, "R-15.19", format!("The C library \"{name}\" is listed more than once"));
                continue;
            }
            let line_of = |key: &str| e.get(key).map_or(e.line, |n| n.line);
            let mut n = NativeLib {
                name: name.clone(),
                line: e.line,
                project_dir: root.clone(),
                sources: Vec::new(),
                include: Vec::new(),
                defines: Vec::new(),
                libs: Vec::new(),
                files: Vec::new(),
                shared: false,
                optional: false,
                cpp_standard: "17".to_string(),
                dynamic_runtime: false,
                lib_paths: Vec::new(),
                bin_paths: Vec::new(),
            };
            // Windows unterscheidet in Pfaden keine Groß- und Kleinschreibung
            let same = |a: &Path, b: &Path| {
                a == b || (cfg!(windows) && a.to_string_lossy().to_lowercase() == b.to_string_lossy().to_lowercase())
            };
            let mut seen: Vec<PathBuf> = Vec::new();
            for s in self.native_list(e, "sources", yaml_path) {
                let p = normalize(&dir.join(&s));
                let again = seen.iter().any(|x| same(x, &p));
                seen.push(p.clone());
                if again {
                    self.diag(yaml_path, line_of("sources"), "R-15.19", format!("The C source {s} is listed more than once"));
                } else if !inside(&p) {
                    self.diag(yaml_path, line_of("sources"), "R-15.19", format!("The C source {s} is outside the project directory"));
                } else if !p.is_file() {
                    self.diag(yaml_path, line_of("sources"), "R-15.19", format!("The C source {s} does not exist"));
                } else if !p.extension().is_some_and(|x| x.eq_ignore_ascii_case("c")) && !is_cpp(&p) {
                    self.diag(yaml_path, line_of("sources"), "R-15.30", format!("The source {s} is neither C (.c) nor C++ (.cpp, .cc, .cxx)"));
                } else {
                    n.sources.push(p);
                }
            }
            // Ordner: im Projekt als absoluter Pfad, mit ${NAME} wie geschrieben (R-15.32)
            for (key, what) in [("include", "include directory"), ("libPaths", "library directory"), ("binPaths", "DLL directory")] {
                let mut found = Vec::new();
                for s in self.native_list(e, key, yaml_path) {
                    let p = normalize(&dir.join(&s));
                    match variable(&s) {
                        None => self.diag(yaml_path, line_of(key), "R-15.32", format!(
                            "The {what} {s} must start with ${{NAME}} (letters, digits and _) followed by / or the end")),
                        Some(v) if !v.is_empty() => found.push(PathBuf::from(&s)),
                        _ if !inside(&p) && p != root => {
                            self.diag(yaml_path, line_of(key), "R-15.19", format!("The {what} {s} is outside the project directory"));
                        }
                        _ if key != "include" && !inside(&p) => {
                            self.diag(yaml_path, line_of(key), "R-15.19", format!("The {what} {s} is the project directory itself; name a directory below it"));
                        }
                        _ => found.push(p),
                    }
                }
                match key {
                    "include" => n.include = found,
                    "libPaths" => n.lib_paths = found,
                    _ => n.bin_paths = found,
                }
            }
            n.defines = self.native_list(e, "defines", yaml_path);
            n.libs = self.native_list(e, "libs", yaml_path);
            n.files = self.native_list(e, "files", yaml_path);
            n.shared = self.native_flag(e, "shared", yaml_path);
            n.optional = self.native_flag(e, "optional", yaml_path);
            n.dynamic_runtime = self.native_flag(e, "dynamicRuntime", yaml_path);
            let has_sources = e.get("sources").is_some();
            if e.get("sources").is_some_and(|x| is_list(x) && x.as_list().is_empty()) {
                self.diag(yaml_path, line_of("sources"), "R-15.19", format!("The C library \"{name}\" has an empty list of sources"));
            }
            if let Some(node) = e.get("cppStandard") {
                let std = node.as_str().unwrap_or_default().to_string();
                if !["17", "20", "latest"].contains(&std.as_str()) {
                    self.diag(yaml_path, node.line, "R-15.30", "cppStandard must be 17, 20 or latest");
                } else if n.built() && !n.has_cpp() {
                    self.diag(yaml_path, node.line, "R-15.30", "cppStandard requires a C++ source (.cpp, .cc, .cxx)");
                } else {
                    n.cpp_standard = std;
                }
            }
            if n.dynamic_runtime && has_sources && !n.shared {
                self.diag(yaml_path, line_of("dynamicRuntime"), "R-15.33", "dynamicRuntime requires shared: true");
                n.dynamic_runtime = false;
            }
            if has_sources && n.optional {
                self.diag(yaml_path, line_of("optional"), "R-15.19", format!("The C library \"{name}\" is built from sources and cannot be optional"));
                n.optional = false;
            }
            if has_sources && !n.files.is_empty() {
                self.diag(yaml_path, e.line, "R-15.19", format!("The C library \"{name}\" is built from sources and cannot name files"));
                n.files.clear();
            }
            if !has_sources
                && (n.shared || n.dynamic_runtime || e.get("cppStandard").is_some() || !n.include.is_empty() || !n.lib_paths.is_empty()
                    || !n.bin_paths.is_empty() || !n.defines.is_empty() || !n.libs.is_empty())
            {
                self.diag(yaml_path, e.line, "R-15.19", "include, defines, libs, libPaths, binPaths, cppStandard, shared and dynamicRuntime require sources");
            }
            for f in &n.files {
                if f.contains('/') || f.contains('\\') {
                    self.diag(yaml_path, e.line, "R-15.21", format!("The file name {f} must not contain a path"));
                }
            }
            out.push(n);
        }
        out
    }
}

fn is_list(n: &Node) -> bool {
    matches!(n.value, Value::List(_))
}

fn collect_cres(dir: &Path, out: &mut Vec<PathBuf>) {
    let Ok(rd) = std::fs::read_dir(dir) else { return };
    let mut entries: Vec<PathBuf> = rd.filter_map(|e| e.ok().map(|e| e.path())).collect();
    entries.sort();
    for p in entries {
        if p.is_dir() {
            if !p.join("cres.yaml").exists() {
                collect_cres(&p, out);
            }
        } else if p.extension().is_some_and(|e| e == "cres") {
            out.push(canonical(&p));
        }
    }
}
