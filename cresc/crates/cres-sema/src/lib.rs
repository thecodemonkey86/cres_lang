//! Semantische Prüfung von Cres (Meilensteine M2 und M3): Projekte und Pakete (Kapitel 11),
//! Namensauflösung, Typen (Kapitel 4), Besitz und Borrows (Kapitel 5), Null-Sicherheit
//! (Kapitel 6), Klassen und Generics (Kapitel 7), Anweisungen (Kapitel 8), Exceptions
//! (Kapitel 9), Lambdas (Kapitel 10) und die Signaturen der Standardbibliothek (Kapitel 13).
//!
//! Einstieg: [`check`]. Jede Meldung nennt die Regel, gegen die verstoßen wird (R-1.5).

pub mod body;
mod consts;
pub mod defs;
pub mod flow;
pub mod netreg;
pub mod project;
pub mod registry;
pub mod rt;
pub mod ty;
pub mod yaml;

use cres_syntax::ast::{BaseType, ClassMember, TopDecl};
use cres_syntax::Span;
use std::collections::HashSet;
use std::path::{Path, PathBuf};

/// Eine Meldung der Implementierung: Fehler oder Warnung mit Regelnummer.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Diag {
    pub file: PathBuf,
    pub span: Span,
    /// Regelnummer wie `R-4.3`; `Syntax` für Syntaxfehler
    pub rule: &'static str,
    /// weitere Regeln, die den Fehler genauer begründen (etwa warum ein Wert nicht verengt ist)
    pub also: Vec<&'static str>,
    pub message: String,
    pub warning: bool,
}

/// M43: Der Parameter des Lambdas von flatMap heißt nach der Umschreibung `name$N`
/// (`cres_syntax::desugar`); Meldungen zeigen `name`. Die Hilfsvariablen einer Kette haben für den
/// Leser keinen Namen: `$seqN` steht für ihr Element, `$seqsN`, `$seqzN` und `$seqkN` für ihre Quelle.
/// Vor dem Rest eines Pfads fällt die Wurzel weg (`$seqrN.items`, `$seqgN.items`).
pub fn unhide(m: String) -> String {
    if !m.contains('$') {
        return m;
    }
    let mut out = String::new();
    let (mut word, mut held, mut digits) = (false, false, false);
    let mut from = 0;
    for (i, c) in m.char_indices() {
        if i < from {
            continue;
        }
        if c == '$' && !word && !held && m[i..].starts_with("$seq") {
            let kind = &m[i + 4..];
            from = m[i..].find(|c: char| c != '$' && c != '_' && !c.is_alphanumeric()).map_or(m.len(), |n| i + n);
            if kind.starts_with(['r', 'g']) && m[from..].starts_with('.') {
                from += 1;
                continue;
            }
            out.push_str(if out.is_empty() { "The " } else { "the " });
            out.push_str(if kind.starts_with(['s', 'z', 'k', 'r', 'g']) { "source" } else { "element" });
            out.push_str(" of the chain");
            continue;
        }
        if digits && c.is_ascii_digit() {
            continue;
        }
        digits = false;
        if held {
            held = false;
            if c.is_ascii_digit() {
                digits = true;
                continue;
            }
            out.push('$');
        }
        if c == '$' && word {
            held = true;
            continue;
        }
        word = c.is_alphanumeric() || c == '_';
        out.push(c);
    }
    if held {
        out.push('$');
    }
    out
}

impl Diag {
    pub fn error(file: &Path, span: Span, rule: &'static str, message: impl Into<String>) -> Diag {
        Diag { file: file.to_path_buf(), span, rule, also: Vec::new(), message: unhide(message.into()), warning: false }
    }

    /// Nennt der Fehler die Regel `r` (als Hauptregel oder als Begründung)?
    pub fn names(&self, r: &str) -> bool {
        self.rule == r || self.also.iter().any(|a| *a == r)
    }
}

impl std::fmt::Display for Diag {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        let kind = if self.warning { "Warning" } else { "Error" };
        let mut rules = self.rule.to_string();
        for a in &self.also {
            rules.push_str(", ");
            rules.push_str(a);
        }
        write!(f, "{}:{}:{}: {kind} [{rules}] {}", self.file.display(), self.span.line, self.span.col, self.message)
    }
}

/// Prüft eine Datei oder ein Projektverzeichnis. `std_dir` enthält die Quellen der
/// Standardbibliothek (`cres/core/…`). Liefert alle Meldungen, nach Position sortiert.
pub fn check(input: &Path, std_dir: &Path) -> Vec<Diag> {
    analyze(input, std_dir, false).diags
}

/// Prüft wie `check` und liefert das geprüfte Programm mit den Angaben für die
/// Ausführung (`Program::rt`). `release` wählt die bedingte Kompilierung (R-11.24).
pub fn analyze(input: &Path, std_dir: &Path, release: bool) -> defs::Program {
    let ws = project::Workspace::load_mode(input, std_dir, release);
    let mut program = defs::Program::build(ws);
    // ohne die Deklarationen aller Dateien ist kein Rumpf zu prüfen (R-1.5)
    if !program.ws.treeless {
        check_bodies(&mut program);
        program.check_non_null();
        program.require_types();
    }
    for d in &mut program.diags {
        d.span = d.span.real();
    }
    program.diags.sort_by(|a, b| (&a.file, a.span).cmp(&(&b.file, b.span)));
    program.diags = merged_diags(std::mem::take(&mut program.diags));
    program
}

/// M54 (Frage aus M53): Meldungen an derselben Stelle mit derselben ersten Regel und demselben
/// Text sind eine, mit den vereinigten weiteren Regeln in der Reihenfolge ihres Auftretens
fn merged_diags(ds: Vec<Diag>) -> Vec<Diag> {
    let mut out: Vec<Diag> = Vec::new();
    for d in ds {
        let same = out.iter_mut().rev().take_while(|p| p.file == d.file && p.span == d.span).find(|p| p.rule == d.rule && p.message == d.message && p.warning == d.warning);
        if let Some(p) = same {
            for a in d.also {
                if !p.also.contains(&a) {
                    p.also.push(a);
                }
            }
            continue;
        }
        out.push(d);
    }
    out
}

/// M41 (R-13.109): Abgleich der Ketten nach dem Typ. Beim Lesen hält die Umschreibung
/// (`cres_syntax::desugar`) jeden Anfang `x.seq()` und `Seq::range` für eine Kette und bindet
/// eine Quelle mit Wirkung als Zwischenwert (`var`). Kann das falsch sein (eine Klasse hat eine
/// eigene Methode `seq()` ohne Parameter, es gibt einen Typ `Seq` außerhalb von `cres.core`,
/// eine Quelle wurde gebunden), werden die Rümpfe der betroffenen Dateien still geprüft; die
/// Prüfung meldet an den erzeugten Schleifen zurück, was keine Kette ist und welche gebundene
/// Quelle ein Ort ist, und die Datei wird mit diesen Rückmeldungen neu gelesen, bis keine neue
/// mehr kommt. Ohne solche Fälle kostet der Abgleich einen Blick auf die Deklarationen.
pub fn settle_chains(mut ws: project::Workspace) -> project::Workspace {
    let mut fb: Vec<HashSet<String>> = vec![HashSet::new(); ws.files.len()];
    let (own_seq, seq_type) = seq_lookalikes(&ws);
    let mut files: Vec<usize> = (0..ws.files.len())
        .filter(|&f| {
            let c = ws.files[f].chains;
            c.bound || c.zip || (c.seq && own_seq) || (c.range && seq_type)
        })
        .collect();
    while !files.is_empty() {
        let saved = ws.diags.clone();
        let mut p = defs::Program::build(ws);
        p.chain_signals = Some(Vec::new());
        for def in 0..p.defs.len() {
            let file = p.defs[def].file;
            if files.contains(&file) {
                check_def(&mut p, def, file);
            }
        }
        for &file in &files {
            check_mains(&mut p, file);
        }
        let signals = p.chain_signals.take().unwrap_or_default();
        ws = std::mem::take(&mut p.ws);
        ws.diags = saved;
        files.clear();
        for (f, k) in signals {
            if fb[f].insert(k) && !files.contains(&f) {
                files.push(f);
            }
        }
        for &f in &files {
            ws.reread(f, &fb[f]);
        }
    }
    ws
}

/// Gibt es eine Klasse oder ein Mixin mit einer Methode `seq()` ohne Parameter oder einem Feld
/// `seq`, das eine Funktion sein kann, und einen Typ `Seq` außerhalb von `cres.core`?
fn seq_lookalikes(ws: &project::Workspace) -> (bool, bool) {
    if !ws.files.iter().any(|f| f.chains.any()) {
        return (false, false);
    }
    let (mut own_seq, mut seq_type) = (false, false);
    for f in &ws.files {
        let core = f.package() == "cres.core";
        for d in &f.unit.decls {
            let (name, members) = match d {
                TopDecl::Class(c) => (&c.name.name, &c.members),
                TopDecl::Mixin(m) => (&m.name.name, &m.members),
                TopDecl::Enum(e) => {
                    seq_type |= e.name.name == "Seq" && !core;
                    continue;
                }
                TopDecl::Main(_) => continue,
            };
            seq_type |= name == "Seq" && !core;
            own_seq |= members.iter().any(|m| match m {
                ClassMember::Method(md) => md.name.name == "seq" && md.params.is_empty(),
                ClassMember::Field(f) => f.name.name == "seq" && !matches!(f.ty.base, BaseType::Primitive(_)),
                _ => false,
            });
        }
    }
    (own_seq, seq_type)
}

fn check_bodies(p: &mut defs::Program) {
    for def in 0..p.defs.len() {
        let file = p.defs[def].file;
        // Die Standardbibliothek wird für die Ausführung mitgeprüft; ihre Meldungen zählen nicht.
        let std_mark = if p.is_std_file(file) { Some(p.diags.len()) } else { None };
        check_def(p, def, file);
        if let Some(n) = std_mark {
            p.diags.truncate(n);
        }
    }
    for file in 0..p.ws.files.len() {
        if p.is_std_file(file) {
            continue;
        }
        check_mains(p, file);
    }
}

fn check_mains(p: &mut defs::Program, file: usize) {
    use body::{Checker, Ctx};
    let decls = p.ws.files[file].unit.decls.clone();
    for d in &decls {
        if let TopDecl::Main(m) = d {
            Checker::new(p, Ctx { file, class: None, is_static: true, tparams: Vec::new() }).main(m);
        }
    }
}

fn check_def(p: &mut defs::Program, def: usize, file: usize) {
    use body::{Checker, Ctx};
    {
        let class_tps = p.defs[def].tparams.clone();
        let methods = p.defs[def].methods.clone();
        let fields = p.defs[def].fields.clone();
        let ctors = p.defs[def].ctors.clone();
        let decl = p.ws.files[file].unit.decls[p.defs[def].decl].clone();
        let members: Vec<ClassMember> = match &decl {
            TopDecl::Class(c) => c.members.clone(),
            TopDecl::Mixin(m) => m.members.clone(),
            _ => return,
        };
        let ctx = |is_static: bool, extra: &[usize]| {
            let mut tparams = class_tps.clone();
            tparams.extend_from_slice(extra);
            Ctx { file, class: Some(def), is_static, tparams }
        };
        for m in &methods {
            let ClassMember::Method(md) = &members[m.ast.2] else { continue };
            if let Some(body) = &md.body {
                Checker::new(p, ctx(m.is_static, &m.tparams)).method(m, body);
            }
        }
        for c in &ctors {
            let ClassMember::Constructor(cd) = &members[c.ast.2] else { continue };
            Checker::new(p, ctx(false, &[])).ctor_like(&c.params, cd.base_args.as_deref(), &cd.body, true, cd.span);
        }
        for m in &members {
            match m {
                ClassMember::Destructor(b, span) => Checker::new(p, ctx(false, &[])).ctor_like(&[], None, b, false, *span),
                ClassMember::Copy(param, b, span) => {
                    let ty = p.resolve_type(file, &class_tps, &param.ty);
                    let mut own = ty::Ty::Named(def, class_tps.iter().map(|&t| ty::Ty::Param(t)).collect());
                    if ty.is_error() {
                        own = ty;
                    } else if param.mutable || param.ty.ownership.is_some() || ty != own {
                        // R-7.10: Das Original ist ein lesender Borrow eines Objekts der eigenen Klasse;
                        // der Rumpf bekommt keine Folgemeldungen
                        let msg = format!("The parameter of copy is a borrow of the class itself: copy({} {})", p.show(&own), param.name.name);
                        p.error(file, param.ty.span, "R-7.10", msg);
                        own = ty::Ty::Error;
                    }
                    let info = defs::PInfo { name: param.name.name.clone(), ty: own, mode: ty::Mode::Read, open: false };
                    // R-7.10: der Rumpf initialisiert this wie ein Konstruktor (R-7.7)
                    Checker::new(p, ctx(false, &[])).ctor_like(&[info], None, b, true, *span);
                }
                ClassMember::Field(f) => {
                    if let Some(init) = &f.init {
                        let at = fields.iter().position(|x| x.name == f.name.name);
                        let fty = at.map(|i| fields[i].ty.clone()).unwrap_or(ty::Ty::Error);
                        let mut c = Checker::new(p, ctx(f.is_static, &[]));
                        if f.is_static {
                            c.static_type(&fty, f.name.span);
                        }
                        c.field_init(&fty, init, at.unwrap_or(fields.len()));
                    }
                }
                _ => {}
            }
        }
    }
}
