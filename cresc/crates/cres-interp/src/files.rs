//! Dateien, Pfade und Programme für die eingebauten Methoden von `cres.io` und `cres.process`
//! (R-13.19, R-13.20, R-13.31, R-13.43).
//!
//! Ein Pfad bezeichnet genau das, was dasteht, oder nichts (R-13.20): Was das System nur gekürzt
//! oder umgedeutet annähme, lehnt `path_fault` ab, bevor es eine andere Datei trifft.

use cres_sema::project::{lexical_path, normalize, slash_path};
use std::fs::{self, File, OpenOptions};
use std::io::{self, ErrorKind, Read, Write};
use std::path::{Path, PathBuf};

/// Fehler einer Methode mit zwei Pfaden: ob er am Ziel lag, und der Fehler selbst. Die
/// `IOException` trägt dann den Pfad des Ziels, sonst den der Quelle (R-13.31).
pub(crate) type PairError = (bool, io::Error);

/// Trenner im Text eines Pfads, auf jedem System dieselben
fn is_sep(c: char) -> bool {
    c == '/' || c == '\\'
}

/// Trenner für das System: Unter POSIX gehört ein `\` zum Namen.
pub(crate) fn sys_sep(c: char) -> bool {
    c == '/' || cfg!(windows) && c == '\\'
}

/// Pfade verwenden `/` als Trenner (R-13.20).
pub(crate) fn slash(p: &str) -> String {
    p.replace('\\', "/")
}

/// Warum es unter diesem Pfad nichts geben kann, sonst `None`: ein NUL-Zeichen; unter Windows ein
/// Doppelpunkt hinter dem Laufwerk, denn er trennt einen Nebenstrom der Datei ab.
pub(crate) fn path_fault(path: &str) -> Option<&'static str> {
    if path.contains('\0') {
        return Some("the path contains a NUL character");
    }
    if cfg!(windows) {
        let b = path.as_bytes();
        let sep = |i: usize| b.get(i).is_some_and(|&c| is_sep(c as char));
        let mut at = if sep(0) && sep(1) && matches!(b.get(2), Some(b'?' | b'.')) && sep(3) { 4 } else { 0 };
        if b.get(at).is_some_and(u8::is_ascii_alphabetic) && b.get(at + 1) == Some(&b':') {
            at += 2;
        }
        if b[at..].contains(&b':') {
            return Some("a colon is only allowed after a drive letter");
        }
    }
    None
}

/// Zahl der Pfade am Anfang der Argumente einer eingebauten Methode
pub(crate) fn path_arguments(method: &str) -> usize {
    match method {
        "cres.io.File.copyFile" | "cres.io.File.moveFile" => 2,
        "cres.io.File.readAllText" | "cres.io.File.readAllBytes" => 0,
        "cres.io.FileLines.open" | "cres.io.SaveFile.open" => 1,
        _ if method.starts_with("cres.io.File.") || method.starts_with("cres.io.Dir.") => 1,
        _ => 0,
    }
}

/// `Path::absolute`: absoluter Pfad mit `/`, `.` und `..` rein textuell aufgelöst (V-13.8); ein
/// leerer Pfad ist das Arbeitsverzeichnis.
pub(crate) fn absolute(text: &str) -> String {
    if text.contains('\0') {
        // Das System nimmt den Text nicht an; er ist trotzdem ein Pfad.
        let full = std::env::current_dir().unwrap_or_default().join(text);
        return slash_path(&lexical_path(&full.to_string_lossy()));
    }
    let text = if text.is_empty() { ".".to_string() } else { slash(text) };
    slash_path(&normalize(Path::new(&text)))
}

/// Länge des Laufwerks `C:` oder der Freigabe `//server/share` am Anfang, sonst 0
fn prefix_len(p: &str) -> usize {
    let b = p.as_bytes();
    if b.len() >= 2 && b[0].is_ascii_alphabetic() && b[1] == b':' {
        return 2;
    }
    let Some(rest) = p.strip_prefix("//") else { return 0 };
    let mut parts = rest.splitn(3, '/');
    match (parts.next(), parts.next()) {
        (Some(server), Some(share)) if !server.is_empty() && !share.is_empty() => 2 + server.len() + 1 + share.len(),
        _ => 0,
    }
}

/// `Path::parent`: der Text vor dem letzten Trenner, von einer Wurzel aber die ganze (R-13.20)
pub(crate) fn parent(p: &str) -> String {
    let p = slash(p);
    let Some(cut) = p.rfind('/') else { return String::new() };
    let mut root = prefix_len(&p);
    if p[root..].starts_with('/') {
        root += 1;
    } else if root == 2 {
        // "C:a/b" beginnt an keiner Wurzel
        root = 0;
    }
    p[..cut.max(root)].to_string()
}

/// Namen und Arten der Einträge von `dir`, nach Namen sortiert (R-13.20). Ein Fehler mitten im
/// Verzeichnis ist einer.
pub(crate) fn entries(dir: &str) -> io::Result<Vec<(String, &'static str)>> {
    if dir.is_empty() {
        return Err(ErrorKind::NotFound.into());
    }
    let mut out = Vec::new();
    for entry in fs::read_dir(dir)? {
        let entry = entry?;
        let kind = match entry.file_type() {
            Ok(t) if t.is_symlink() => "Symlink",
            Ok(t) if t.is_dir() => "Directory",
            Ok(t) if t.is_file() => "File",
            _ => "Other",
        };
        out.push((entry.file_name().to_string_lossy().into_owned(), kind));
    }
    out.sort();
    Ok(out)
}

/// Pfad eines Eintrags in `dir`; `C:` ist unter Windows das Arbeitsverzeichnis des Laufwerks.
pub(crate) fn entry_path(dir: &str, name: &str) -> String {
    let drive = cfg!(windows) && dir.len() == 2 && dir.ends_with(':');
    let sep = if drive || dir.ends_with(sys_sep) { "" } else { "/" };
    let dir = if cfg!(windows) { slash(dir) } else { dir.to_string() };
    format!("{dir}{sep}{name}")
}

/// Kennung der Datei hinter einem Pfad, Verweisen folgend; sie gilt, solange die Datei offen ist.
#[cfg(windows)]
fn identity(path: &str) -> Option<(File, [u32; 3])> {
    use std::os::windows::fs::OpenOptionsExt;
    use std::os::windows::io::AsRawHandle;
    #[repr(C)]
    #[derive(Default)]
    struct Information {
        attributes: u32,
        times: [u32; 6],
        volume: u32,
        size: [u32; 2],
        links: u32,
        index: [u32; 2],
    }
    extern "system" {
        fn GetFileInformationByHandle(file: *mut std::ffi::c_void, information: *mut Information) -> i32;
    }
    const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x0200_0000;
    let file = OpenOptions::new().access_mode(0).custom_flags(FILE_FLAG_BACKUP_SEMANTICS).open(path).ok()?;
    let mut info = Information::default();
    // SAFETY: Das Handle ist offen, und info hat den Aufbau von BY_HANDLE_FILE_INFORMATION.
    let ok = unsafe { GetFileInformationByHandle(file.as_raw_handle().cast(), &mut info) } != 0;
    ok.then_some((file, [info.volume, info.index[0], info.index[1]]))
}

#[cfg(unix)]
fn identity(path: &str) -> Option<((), (u64, u64))> {
    use std::os::unix::fs::MetadataExt;
    fs::metadata(path).ok().map(|m| ((), (m.dev(), m.ino())))
}

/// Nennen beide Pfade dieselbe Datei, auch über einen Link oder eine andere Schreibweise?
fn same_file(a: &str, b: &str) -> bool {
    matches!((identity(a), identity(b)), (Some(x), Some(y)) if x.1 == y.1)
}

/// `File::size`: nur eine gewöhnliche Datei hat eine Größe (R-13.31)
pub(crate) fn size(path: &str) -> io::Result<i64> {
    let meta = fs::metadata(path)?;
    if meta.is_file() {
        return Ok(meta.len() as i64);
    }
    Err(if meta.is_dir() { ErrorKind::IsADirectory } else { ErrorKind::InvalidInput }.into())
}

/// Öffnet eine Datei zum Lesen; ein Verzeichnis ist ein Fehler.
pub(crate) fn open_input(path: &str) -> io::Result<File> {
    let file = File::open(path)?;
    if file.metadata()?.is_dir() {
        return Err(ErrorKind::IsADirectory.into());
    }
    Ok(file)
}

/// `File::copyFile` (R-13.31): liefert die Zahl der Bytes.
pub(crate) fn copy(from: &str, to: &str) -> Result<i64, PairError> {
    let source = |e| (false, e);
    let target = |e| (true, e);
    size(from).map_err(source)?;
    let mut input = File::open(from).map_err(source)?;
    // vor dem Öffnen des Ziels, denn das leert die Datei
    if same_file(from, to) {
        return Err(source(io::Error::new(ErrorKind::InvalidInput, "source and target are the same file")));
    }
    let mut output = File::create(to).map_err(target)?;
    let mut buf = vec![0u8; 65536];
    let mut total = 0;
    loop {
        match input.read(&mut buf) {
            Ok(0) => break,
            Ok(n) => {
                output.write_all(&buf[..n]).map_err(target)?;
                total += n as i64;
            }
            Err(e) if e.kind() == ErrorKind::Interrupted => {}
            Err(e) => return Err(source(e)),
        }
    }
    #[cfg(unix)]
    if output.metadata().is_ok_and(|m| m.is_file()) {
        let _ = input.metadata().and_then(|m| output.set_permissions(m.permissions()));
    }
    Ok(total)
}

/// `File::delete` (R-13.31): eine Datei oder ein Verweis, auch einer auf ein Verzeichnis
pub(crate) fn delete(path: &str) -> io::Result<()> {
    match fs::remove_file(path) {
        #[cfg(windows)]
        Err(e) if e.kind() == ErrorKind::PermissionDenied && !path.ends_with(sys_sep) => {
            use std::os::windows::fs::FileTypeExt;
            match fs::symlink_metadata(path) {
                Ok(m) if m.file_type().is_symlink_dir() => fs::remove_dir(path),
                _ => Err(e),
            }
        }
        r => r,
    }
}

/// So oft versuchen es `Dir::create` und `Dir::createNew`, wenn jemand den Namen gerade entfernt, und
/// in diesem Abstand, solange er noch gelöscht wird (R-13.20, R-13.96).
pub(crate) const CLAIM_TRIES: u32 = 40;
pub(crate) const CLAIM_PAUSE_NANOS: i64 = 25_000_000;

/// Lohnt ein neuer Versuch? `Now`: Jemand hat das Verzeichnis gerade entfernt. `Later`: Windows löscht
/// es noch.
#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Again {
    Never,
    Now,
    #[cfg_attr(not(windows), allow(dead_code))]
    Later,
}

/// Ein Versuch von `Dir::createNew` (R-13.96): ob das Verzeichnis neu ist. Auf eines darüber, das noch
/// gelöscht wird, wartet `createNew` nicht.
pub(crate) fn create_new(path: &str) -> Result<bool, (Again, io::Error)> {
    match fs::create_dir(path) {
        Ok(()) => Ok(true),
        #[cfg(windows)]
        Err(e) if delete_pending(&e) => Err((if parent_leaving(path) { Again::Never } else { Again::Later }, e)),
        Err(e) if e.kind() == ErrorKind::AlreadyExists || fs::symlink_metadata(path).is_ok() => Ok(false),
        Err(e) => Err((Again::Never, e)),
    }
}

/// Ein Versuch von `Dir::create` (R-13.20): legt `path` mit allen fehlenden Eltern an wie
/// `fs::create_dir_all`, das nicht unterscheidet, ob etwas im Weg liegt oder jemand gerade löscht.
pub(crate) fn create_all(path: &Path) -> Result<(), (Again, io::Error)> {
    // "" ist der Elternpfad eines Namens ohne Trenner; dort ist nichts anzulegen
    if path.as_os_str().is_empty() {
        return Ok(());
    }
    let need = || match fs::create_dir(path) {
        Ok(()) => Ok(()),
        #[cfg(windows)]
        Err(e) if delete_pending(&e) => Err((Again::Later, e)), // is_dir fände es noch
        Err(_) if path.is_dir() => Ok(()),
        Err(e) => {
            let blocked = fs::symlink_metadata(path).is_ok_and(|m| !m.is_dir());
            let again = if e.kind() == ErrorKind::AlreadyExists && !blocked { Again::Now } else { Again::Never };
            Err((again, e))
        }
    };
    match need() {
        Err((_, e)) if e.kind() == ErrorKind::NotFound => {
            // ohne Eltern: ein Laufwerk oder eine Freigabe, die es nicht gibt
            create_all(path.parent().ok_or((Again::Never, e))?)?;
            // Das Verzeichnis darüber war eben noch da.
            need().map_err(|(again, e)| (if e.kind() == ErrorKind::NotFound { Again::Now } else { again }, e))
        }
        r => r,
    }
}

/// Meldet `e`, der letzte Systemfehler dieses Threads, einen Namen, den Windows gerade löscht? Die
/// Nummer ist dieselbe wie ohne Rechte, erst der NTSTATUS unterscheidet beides.
#[cfg(windows)]
fn delete_pending(e: &io::Error) -> bool {
    #[link(name = "ntdll")]
    extern "system" {
        fn RtlGetLastNtStatus() -> i32;
    }
    const ERROR_ACCESS_DENIED: i32 = 5;
    // Das Löschen steht noch aus, oder das Verzeichnis verschwand mitten im Aufruf.
    const STATUS_DELETE_PENDING: i32 = 0xC000_0056_u32 as i32;
    const STATUS_FILE_DELETED: i32 = 0xC000_0123_u32 as i32;
    // SAFETY: Die Funktion liest nur den letzten Status dieses Threads.
    let status = unsafe { RtlGetLastNtStatus() };
    e.raw_os_error() == Some(ERROR_ACCESS_DENIED) && matches!(status, STATUS_DELETE_PENDING | STATUS_FILE_DELETED)
}

/// Wird das Verzeichnis über `path` gerade gelöscht? Auch dann meldet das Anlegen darin
/// `delete_pending`; das Verzeichnis selbst lässt sich nicht mehr öffnen.
#[cfg(windows)]
fn parent_leaving(path: &str) -> bool {
    use std::os::windows::fs::OpenOptionsExt;
    const FILE_READ_ATTRIBUTES: u32 = 0x80;
    const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x0200_0000;
    let Ok(full) = std::path::absolute(path) else { return false };
    let Some(parent) = full.parent() else { return false };
    let opened = OpenOptions::new().access_mode(FILE_READ_ATTRIBUTES).custom_flags(FILE_FLAG_BACKUP_SEMANTICS).open(parent);
    opened.is_err_and(|e| delete_pending(&e))
}

/// `Dir::remove` (R-13.103): ein leeres Verzeichnis. Ein Verweis ist keines, auch wenn Windows ihn so
/// entfernen könnte.
pub(crate) fn remove_directory(path: &str) -> io::Result<()> {
    if is_directory(path) == Some(false) {
        return Err(ErrorKind::NotADirectory.into());
    }
    fs::remove_dir(path)
}

/// Was unter dem Pfad selbst liegt, ohne einem Verweis zu folgen: ein Verzeichnis oder etwas anderes
fn is_directory(path: &str) -> Option<bool> {
    fs::symlink_metadata(path).ok().map(|m| m.is_dir())
}

/// Der Pfad ohne Trenner am Ende, außer an einer Wurzel. Mit einem nennt er ein Verzeichnis; unter
/// POSIX wäre `verweis/` das Ziel des Verweises.
pub(crate) fn bare(path: &str) -> &str {
    let short = path.trim_end_matches(sys_sep);
    if short.is_empty() || cfg!(windows) && short.ends_with(':') {
        return &path[..path.len().min(short.len() + 1)];
    }
    short
}

/// `File::moveFile` (R-13.31): Eine Datei ersetzt höchstens eine Datei, ein Verzeichnis kommt nur auf
/// einen freien Platz. Dasselbe Verzeichnis in anderer Schreibweise ist ein freier Platz. Windows
/// überginge einen Trenner am Ende und ersetzte mit `datei/` die Datei; gefragt wird ohne ihn. Auch das
/// System bekommt die Pfade ohne ihn: Bei einem Verzeichnis bedeutet er nichts, und Windows reichte ihn
/// im Namen des Ziels bis an das Dateisystem weiter.
pub(crate) fn rename(from: &str, to: &str) -> Result<(), PairError> {
    let (a, b) = (bare(from), bare(to));
    let (source, target) = (is_directory(a), is_directory(b));
    if source == Some(false) && (a.len() < from.len() || b.len() < to.len()) {
        return Err((a.len() == from.len(), ErrorKind::NotADirectory.into()));
    }
    if let (Some(x), Some(y)) = (source, target) {
        if (x || y) && !same_file(a, b) {
            return Err((true, if y { ErrorKind::IsADirectory } else { ErrorKind::AlreadyExists }.into()));
        }
    }
    replace(Path::new(a), Path::new(b)).map_err(|e| {
        // Fehlt das Verzeichnis des Ziels, meldet das jedes System anders.
        let home = Path::new(b).parent().filter(|d| !d.as_os_str().is_empty());
        if source.is_some() && home.is_some_and(|d| !d.is_dir()) {
            return (true, ErrorKind::NotFound.into());
        }
        (false, e)
    })
}

/// Benennt um und ersetzt dabei eine vorhandene Datei in einem Schritt. Sie vorher zu löschen,
/// verlöre ihren Inhalt, wenn das Umbenennen scheitert.
pub(crate) fn replace(from: &Path, to: &Path) -> io::Result<()> {
    match fs::rename(from, to) {
        #[cfg(windows)]
        Err(e) if e.kind() == ErrorKind::PermissionDenied && posix_rename(from, to) => Ok(()),
        r => r,
    }
}

/// Umbenennen mit POSIX-Semantik: ersetzt auch ein Ziel, das jemand offen hält, der ihm das Löschen
/// erlaubt hat.
#[cfg(windows)]
fn posix_rename(from: &Path, to: &Path) -> bool {
    use std::ffi::c_void;
    use std::os::windows::ffi::OsStrExt;
    use std::os::windows::fs::OpenOptionsExt;
    use std::os::windows::io::AsRawHandle;
    extern "system" {
        fn SetFileInformationByHandle(file: *mut c_void, class: i32, information: *const c_void, size: u32) -> i32;
    }
    const DELETE: u32 = 0x0001_0000;
    const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x0200_0000;
    const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
    const FILE_RENAME_INFO_EX: i32 = 22;
    const REPLACE_IF_EXISTS: u32 = 1;
    const POSIX_SEMANTICS: u32 = 2;
    let Ok(full) = std::path::absolute(to) else { return false };
    let mut name: Vec<u16> = full.as_os_str().encode_wide().collect();
    // ab 260 Zeichen braucht Windows das Präfix für lange Pfade
    if name.len() > 247 {
        if !name.starts_with(&[92, 92]) {
            name.splice(0..0, r"\\?\".encode_utf16());
        } else if name.get(2) != Some(&63) {
            name.splice(0..2, r"\\?\UNC\".encode_utf16());
        }
    }
    let flags = FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT;
    let Ok(file) = OpenOptions::new().access_mode(DELETE).custom_flags(flags).open(from) else { return false };
    // FILE_RENAME_INFO: Schalter, Wurzel (Zeiger), Länge des Namens in Bytes, Name mit Nullzeichen;
    // als u64, damit der Zeiger ausgerichtet ist
    let head = std::mem::size_of::<usize>() * 2 + 4;
    let bytes = name.len() * 2;
    let mut info = vec![0u64; (head + bytes + 2).div_ceil(8).max(4)];
    let base = info.as_mut_ptr().cast::<u8>();
    // SAFETY: info ist groß genug für den Kopf und den Namen; das Handle ist offen.
    unsafe {
        base.cast::<u32>().write(REPLACE_IF_EXISTS | POSIX_SEMANTICS);
        base.add(head - 4).cast::<u32>().write(bytes as u32);
        std::ptr::copy_nonoverlapping(name.as_ptr().cast::<u8>(), base.add(head), bytes);
        SetFileInformationByHandle(file.as_raw_handle().cast(), FILE_RENAME_INFO_EX, base.cast(), (head + bytes + 2) as u32) != 0
    }
}

/// Leere Datei im Verzeichnis für temporäre Dateien, die mit dem letzten Handle verschwindet
pub(crate) fn temp_file() -> io::Result<File> {
    use std::sync::atomic::{AtomicU64, Ordering};
    static COUNT: AtomicU64 = AtomicU64::new(0);
    let mut options = OpenOptions::new();
    options.read(true).write(true).create_new(true);
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        const FILE_FLAG_DELETE_ON_CLOSE: u32 = 0x0400_0000;
        options.custom_flags(FILE_FLAG_DELETE_ON_CLOSE);
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    loop {
        let name = format!("cresc-{}-{}.tmp", std::process::id(), COUNT.fetch_add(1, Ordering::Relaxed));
        let path = std::env::temp_dir().join(name);
        match options.open(&path) {
            Ok(file) => {
                #[cfg(unix)]
                fs::remove_file(&path)?;
                return Ok(file);
            }
            Err(e) if e.kind() == ErrorKind::AlreadyExists => {}
            Err(e) => return Err(e),
        }
    }
}

/// Inhalt einer Ausgabedatei, wie er jetzt ist: Ein Kind des Prozesses schreibt vielleicht weiter.
/// Die Stelle, an der es schreibt, teilen sich alle Kopien von `file`; Lesen bewegt sie hier nicht.
pub(crate) fn content(file: &File) -> io::Result<Vec<u8>> {
    let size = file.metadata()?.len();
    #[cfg(windows)]
    {
        use std::ffi::c_void;
        use std::os::windows::io::{AsRawHandle, FromRawHandle};
        extern "system" {
            fn ReOpenFile(file: *mut c_void, access: u32, share: u32, flags: u32) -> *mut c_void;
        }
        const GENERIC_READ: u32 = 0x8000_0000;
        const SHARE_ALL: u32 = 7;
        // SAFETY: Das Handle ist offen.
        let own = unsafe { ReOpenFile(file.as_raw_handle().cast(), GENERIC_READ, SHARE_ALL, 0) };
        if own as isize == -1 {
            return Err(io::Error::last_os_error());
        }
        // SAFETY: ReOpenFile hat ein neues Handle geliefert, das sonst niemand schließt.
        let own = unsafe { File::from_raw_handle(own.cast()) };
        let mut bytes = Vec::new();
        own.take(size).read_to_end(&mut bytes)?;
        Ok(bytes)
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::FileExt;
        let mut bytes = vec![0; size as usize];
        file.read_exact_at(&mut bytes, 0)?;
        Ok(bytes)
    }
}

/// Die Datei, die `program` startet (R-13.43): mit einem Trenner die unter diesem Pfad, sonst die
/// erste in den Verzeichnissen von PATH, und nur dort. Unter Windows darf `.exe` fehlen: Steht im
/// Namen ein Punkt, gilt zuerst der Name selbst, sonst der mit `.exe`.
#[cfg(windows)]
pub(crate) fn find_program(program: &str) -> Option<PathBuf> {
    let file_at = |path: &str| {
        let full = std::path::absolute(path).ok()?;
        // ohne einem Verweis zu folgen: Die Programme aus dem Store sind welche, die sich nicht öffnen lassen
        fs::symlink_metadata(&full).ok().filter(|m| !m.is_dir()).map(|_| full)
    };
    let at = |path: &str, bare: bool| {
        let file = path.rsplit(is_sep).next().unwrap_or("");
        if file.is_empty() {
            return None;
        }
        let exe = || file_at(&format!("{path}.exe"));
        if file.contains('.') {
            return file_at(path).or_else(exe);
        }
        exe().or_else(|| if bare { file_at(path) } else { None })
    };
    if program.contains(is_sep) || prefix_len(program) > 0 {
        return at(program, true);
    }
    let path = std::env::var_os("PATH")?;
    let found = std::env::split_paths(&path)
        .filter(|dir| !dir.as_os_str().is_empty())
        .find_map(|dir| at(&format!("{}/{program}", dir.to_string_lossy()), false));
    found
}

/// Unter POSIX gilt ein Pfad ab dem Arbeitsverzeichnis des Aufrufers, auch mit `workDir`; einen Namen
/// ohne Trenner sucht `execvp` in PATH.
#[cfg(not(windows))]
pub(crate) fn find_program(program: &str) -> Option<PathBuf> {
    let base = if program.contains('/') { std::env::current_dir().unwrap_or_default() } else { PathBuf::new() };
    Some(base.join(program))
}

/// Startet `cmd.exe` für dieses Programm? Dann darf in keinem Argument ein Zeilenende stehen.
pub(crate) fn is_batch(program: &Path) -> bool {
    cfg!(windows) && program.extension().is_some_and(|e| e.eq_ignore_ascii_case("bat") || e.eq_ignore_ascii_case("cmd"))
}
