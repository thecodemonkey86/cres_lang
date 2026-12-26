//! Das Verzeichnis im Netz (Kapitel 11, Abschnitt 5b, R-11.32 bis R-11.37).
//!
//! Der Compiler lädt über HTTP(S) das Protokoll `/v1/log` und die Versionen, die er braucht,
//! in einen Zwischenspeicher; dort liegt jede Version wie in einem Verzeichnis im Dateisystem.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::{IpAddr, TcpStream, ToSocketAddrs};
use std::path::{Path, PathBuf};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use crate::registry::{self, sha256_hex, Version};

const TIMEOUT: Duration = Duration::from_secs(30);
const MAX_REDIRECTS: usize = 5;
const ZERO: &str = "0000000000000000000000000000000000000000000000000000000000000000";

/// Nennt der Text eine Adresse statt eines Ordners? `schema://` nach RFC 3986 mit mindestens zwei
/// Zeichen, damit `C://ordner` ein Pfad bleibt (R-11.32)
pub fn is_url(text: &str) -> bool {
    let Some((scheme, _)) = text.split_once("://") else { return false };
    scheme.len() >= 2
        && scheme.starts_with(|c: char| c.is_ascii_alphabetic())
        && scheme.bytes().all(|b| b.is_ascii_alphanumeric() || b"+-.".contains(&b))
}

struct Url {
    https: bool,
    host: String,
    port: u16,
    path: String,
}

impl Url {
    fn authority(&self) -> String {
        let h = if self.host.contains(':') { format!("[{}]", self.host) } else { self.host.clone() };
        let standard = if self.https { 443 } else { 80 };
        if self.port == standard { h } else { format!("{h}:{}", self.port) }
    }
    fn origin(&self) -> String {
        format!("{}://{}", if self.https { "https" } else { "http" }, self.authority())
    }
}

fn parse_url(text: &str) -> Result<Url, String> {
    let (https, rest) = match text.split_once("://") {
        Some((s, r)) if s.eq_ignore_ascii_case("https") => (true, r),
        Some((s, r)) if s.eq_ignore_ascii_case("http") => (false, r),
        _ => return Err(format!("{text}: the URL must begin with https:// or http://")),
    };
    let end = rest.find(['/', '?', '#']).unwrap_or(rest.len());
    let authority = &rest[..end];
    let mut path = rest[end..].to_string();
    if let Some(h) = path.find('#') {
        path.truncate(h);
    }
    if path.is_empty() {
        path = "/".into();
    }
    if authority.contains('@') {
        return Err(format!("{text}: the URL must not contain user information"));
    }
    let (host, port_text) = if let Some(r) = authority.strip_prefix('[') {
        let Some(close) = r.find(']') else { return Err(format!("{text}: unclosed IPv6 address")) };
        let after = &r[close + 1..];
        let port = match after.strip_prefix(':') {
            Some(p) => p,
            None if after.is_empty() => "",
            None => return Err(format!("{text}: malformed authority")),
        };
        (r[..close].to_string(), port)
    } else {
        match authority.find(':') {
            Some(c) => (authority[..c].to_string(), &authority[c + 1..]),
            None => (authority.to_string(), ""),
        }
    };
    if host.is_empty() {
        return Err(format!("{text}: the URL has no host"));
    }
    let port = if port_text.is_empty() {
        if https { 443 } else { 80 }
    } else {
        // parse nähme auch ein + davor
        match port_text.parse::<u16>() {
            Ok(p) if port_text.starts_with(|c: char| c.is_ascii_digit()) && (!port_text.starts_with('0') || port_text == "0") => p,
            _ => return Err(format!("{text}: invalid port")),
        }
    };
    if host.bytes().chain(path.bytes()).any(|b| b <= 32 || b == 127) {
        return Err(format!("{text}: the URL contains spaces or control characters"));
    }
    Ok(Url { https, host: host.to_ascii_lowercase(), port, path })
}

fn is_loopback(host: &str) -> bool {
    host == "localhost" || host.parse::<IpAddr>().is_ok_and(|a| a.is_loopback())
}

/// Prüft eine Adresse aus `registry` oder `CRES_REGISTRY`; liefert sie mit Schema und Rechner in
/// Kleinbuchstaben, ohne den üblichen Port und ohne `/` am Ende: eine Adresse, eine Schreibweise.
pub fn check_base(text: &str) -> Result<String, String> {
    let scheme = text.split_once("://").map_or("", |(s, _)| s);
    if !scheme.eq_ignore_ascii_case("https") && !scheme.eq_ignore_ascii_case("http") {
        return Err(format!("{text}: the URL must begin with https:// or http://"));
    }
    let url = parse_url(text).map_err(|_| format!("{text}: invalid URL"))?;
    if !url.https && !is_loopback(&url.host) {
        return Err(format!("{text}: http:// is only allowed for a registry on this machine (loopback); use https://"));
    }
    if text.contains('?') || text.contains('#') {
        return Err(format!("{text}: the registry URL must not contain a query or fragment"));
    }
    Ok(format!("{}{}", url.origin(), url.path).trim_end_matches('/').to_string())
}

// ---------------------------------------------------------------- HTTP/1.1 GET

enum Fetch {
    Ok(Vec<u8>),
    NotFound,
    /// Netz nicht erreichbar, Zeitgrenze oder Fehler 5xx: der Zwischenspeicher darf einspringen
    Unreachable(String),
    Bad(String),
}

trait Stream: Read + Write {}
impl<T: Read + Write> Stream for T {}

fn connect(url: &Url, trust: &[native_tls::Certificate]) -> Result<Box<dyn Stream>, String> {
    let addrs: Vec<_> = (url.host.as_str(), url.port).to_socket_addrs().map_err(|e| e.to_string())?.collect();
    let mut last = String::from("no address");
    for a in addrs {
        match TcpStream::connect_timeout(&a, TIMEOUT) {
            Ok(s) => {
                s.set_read_timeout(Some(TIMEOUT)).map_err(|e| e.to_string())?;
                s.set_write_timeout(Some(TIMEOUT)).map_err(|e| e.to_string())?;
                if !url.https {
                    return Ok(Box::new(s));
                }
                let mut b = native_tls::TlsConnector::builder();
                b.min_protocol_version(Some(native_tls::Protocol::Tlsv12));
                for c in trust {
                    b.add_root_certificate(c.clone());
                }
                let connector = b.build().map_err(|e| e.to_string())?;
                return match connector.connect(&url.host, s) {
                    Ok(t) => Ok(Box::new(t)),
                    Err(e) => Err(format!("TLS: {e}")),
                };
            }
            Err(e) => last = e.to_string(),
        }
    }
    Err(last)
}

fn read_line(r: &mut impl BufRead) -> Result<String, String> {
    let mut buf = Vec::new();
    r.read_until(b'\n', &mut buf).map_err(|e| e.to_string())?;
    if buf.last() != Some(&b'\n') {
        return Err("connection closed in the response head".into());
    }
    buf.pop();
    if buf.last() == Some(&b'\r') {
        buf.pop();
    }
    String::from_utf8(buf).map_err(|_| "response head is not UTF-8".to_string())
}

/// Status, Kopfzeilen (Namen klein) und Rumpf einer Anfrage
fn get_once(url: &Url, trust: &[native_tls::Certificate]) -> Result<(u16, Vec<(String, String)>, Vec<u8>), String> {
    let mut s = connect(url, trust)?;
    let head = format!("GET {} HTTP/1.1\r\nHost: {}\r\nUser-Agent: cres-registry/1\r\nConnection: close\r\n\r\n", url.path, url.authority());
    s.write_all(head.as_bytes()).map_err(|e| e.to_string())?;
    s.flush().map_err(|e| e.to_string())?;
    let mut r = BufReader::new(s);
    loop {
        let status_line = read_line(&mut r)?;
        let status = status_line
            .strip_prefix("HTTP/1.")
            .and_then(|x| x.get(2..5))
            .and_then(|c| c.parse::<u16>().ok())
            .ok_or_else(|| "malformed status line".to_string())?;
        let mut headers = Vec::new();
        loop {
            let l = read_line(&mut r)?;
            if l.is_empty() {
                break;
            }
            let Some(c) = l.find(':') else { return Err("malformed header line".into()) };
            headers.push((l[..c].trim().to_ascii_lowercase(), l[c + 1..].trim().to_string()));
        }
        if (100..200).contains(&status) {
            continue;
        }
        let get = |n: &str| headers.iter().find(|(k, _)| k == n).map(|(_, v)| v.clone());
        let mut body = Vec::new();
        if status == 204 || status == 304 {
        } else if get("transfer-encoding").is_some_and(|t| t.to_ascii_lowercase().ends_with("chunked")) {
            loop {
                let l = read_line(&mut r)?;
                let hex = l.split(';').next().unwrap_or("").trim();
                let n = usize::from_str_radix(hex, 16).map_err(|_| "malformed chunk size".to_string())?;
                if n == 0 {
                    while !read_line(&mut r)?.is_empty() {}
                    break;
                }
                let start = body.len();
                body.resize(start + n, 0);
                r.read_exact(&mut body[start..]).map_err(|e| e.to_string())?;
                if !read_line(&mut r)?.is_empty() {
                    return Err("malformed chunk end".into());
                }
            }
        } else if let Some(len) = get("content-length") {
            let n: usize = len.parse().map_err(|_| "invalid Content-Length".to_string())?;
            body.resize(n, 0);
            r.read_exact(&mut body).map_err(|e| e.to_string())?;
        } else {
            r.read_to_end(&mut body).map_err(|e| e.to_string())?;
        }
        return Ok((status, headers, body));
    }
}

fn resolve(base: &Url, location: &str) -> String {
    if is_url(location) {
        return location.to_string();
    }
    if let Some(rest) = location.strip_prefix("//") {
        return format!("{}://{rest}", if base.https { "https" } else { "http" });
    }
    if location.starts_with('/') {
        return format!("{}{location}", base.origin());
    }
    let dir = match base.path.rfind('/') {
        Some(i) => &base.path[..=i],
        None => "/",
    };
    format!("{}{dir}{location}", base.origin())
}

/// Liest eine Adresse und folgt höchstens fünf Weiterleitungen (R-11.33), zu `http` nur von `http`
/// auf diesem Rechner nach `http` auf diesem Rechner
fn get(url: &str, trust: &[native_tls::Certificate]) -> Fetch {
    let mut current = url.to_string();
    for _ in 0..=MAX_REDIRECTS {
        let u = match parse_url(&current) {
            Ok(u) => u,
            Err(e) => return Fetch::Bad(e),
        };
        let (status, headers, body) = match get_once(&u, trust) {
            Ok(x) => x,
            Err(e) => return Fetch::Unreachable(format!("{current}: {e}")),
        };
        if matches!(status, 301 | 302 | 303 | 307 | 308) {
            if let Some((_, loc)) = headers.iter().find(|(k, _)| k == "location") {
                let Ok(next) = parse_url(&resolve(&u, loc)) else {
                    return Fetch::Bad(format!("{current}: redirect to an invalid address"));
                };
                let text = format!("{}{}", next.origin(), next.path);
                if !next.https && (u.https || !is_loopback(&next.host)) {
                    return Fetch::Bad(format!("{current}: refusing redirect to {text}"));
                }
                current = text;
                continue;
            }
        }
        return match status {
            200 => Fetch::Ok(body),
            404 | 410 => Fetch::NotFound,
            500..=599 => Fetch::Unreachable(format!("{current}: HTTP {status}")),
            _ => Fetch::Bad(format!("{current}: HTTP {status}")),
        };
    }
    Fetch::Bad(format!("{url}: too many redirects"))
}

// ---------------------------------------------------------------- Protokoll (R-11.34)

#[derive(Debug, Clone)]
pub struct LogEntry {
    pub publish: bool,
    pub name: String,
    pub version: Version,
    pub checksum: String,
}

fn is_hex64(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

/// Liest das Protokoll und prüft Nummern, Verkettung und die Reihenfolge der Ereignisse.
pub fn parse_log(text: &str) -> Result<Vec<LogEntry>, String> {
    if !text.is_empty() && !text.ends_with('\n') {
        return Err("the log does not end with a line break".into());
    }
    let mut out: Vec<LogEntry> = Vec::new();
    let mut prev = ZERO.to_string();
    for (i, line) in text.split_terminator('\n').enumerate() {
        let n = i + 1;
        let bad = |m: &str| Err(format!("log line {n}: {m}"));
        let f: Vec<&str> = line.split(' ').collect();
        if f.len() != 6 {
            return bad("expected six fields");
        }
        if f[0] != n.to_string() {
            return bad("wrong sequence number");
        }
        let publish = match f[1] {
            "publish" => true,
            "withdraw" => false,
            _ => return bad("unknown event"),
        };
        if !registry::valid_registry_name(f[2]) {
            return bad("invalid library name");
        }
        let Some(version) = Version::parse(f[3]) else { return bad("invalid version") };
        if !f[4].strip_prefix("sha256:").is_some_and(is_hex64) {
            return bad("invalid checksum");
        }
        if f[5] != prev {
            return bad("the hash chain is broken");
        }
        let earlier = out.iter().filter(|e| e.name == f[2] && e.version == version);
        let (mut published, mut withdrawn, mut sum) = (false, false, String::new());
        for e in earlier {
            if e.publish {
                published = true;
                sum = e.checksum.clone();
            } else {
                withdrawn = true;
            }
        }
        if publish && published {
            return bad("the version is published twice");
        }
        if !publish && (!published || withdrawn || sum != f[4]) {
            return bad("withdraw without a matching publish");
        }
        out.push(LogEntry { publish, name: f[2].to_string(), version, checksum: f[4].to_string() });
        prev = sha256_hex(format!("{line}\n").as_bytes());
    }
    Ok(out)
}

// ---------------------------------------------------------------- Zwischenspeicher (R-11.35)

fn cache_root() -> Result<PathBuf, String> {
    let var = |k: &str| std::env::var(k).ok().filter(|v| !v.is_empty());
    if let Some(c) = var("CRES_CACHE") {
        return Ok(PathBuf::from(c));
    }
    if cfg!(windows) {
        if let Some(l) = var("LOCALAPPDATA") {
            return Ok(Path::new(&l).join("cres").join("cache"));
        }
    } else if let Some(x) = var("XDG_CACHE_HOME") {
        return Ok(Path::new(&x).join("cres"));
    } else if let Some(h) = var("HOME") {
        return Ok(Path::new(&h).join(".cache").join("cres"));
    }
    Err("No cache directory: set CRES_CACHE".into())
}

/// Ordnername einer Adresse im Zwischenspeicher: lesbar durch ihren Anfang, eindeutig durch ihre
/// Prüfsumme
pub fn site_name(base: &str) -> String {
    let start: String =
        base.chars().take(100).map(|c| if c.is_ascii_alphanumeric() || c == '.' || c == '-' { c } else { '_' }).collect();
    format!("{start}-{}", &sha256_hex(base.as_bytes())[..16])
}

/// Unter Windows halten andere Programme frisch geschriebene Dateien mitunter kurz offen
const ATTEMPTS: usize = 40;
const PAUSE: Duration = Duration::from_millis(25);

/// Legt das Protokoll im Zwischenspeicher ab. Compiler, die zugleich laufen, schreiben dieselbe
/// Datei, und unter Windows scheitert das Ersetzen, solange ein anderer sie liest.
fn store_log(site: &Path, path: &Path, text: &str) -> Result<(), String> {
    let part = |i: usize| path.with_extension(format!("tmp{}-{i}", std::process::id()));
    for i in 0..ATTEMPTS {
        if std::fs::read_to_string(path).is_ok_and(|now| now.starts_with(text)) {
            return Ok(());
        }
        let tmp = part(i);
        if std::fs::create_dir_all(site).is_ok() && std::fs::write(&tmp, text).is_ok() && std::fs::rename(&tmp, path).is_ok() {
            return Ok(());
        }
        let _ = std::fs::remove_file(&tmp);
        std::thread::sleep(PAUSE);
    }
    Err(format!("Could not write the cached log {}", registry_slash(path)))
}

/// Legt unter `parent` einen neuen Ordner an, dessen Name mit `prefix` beginnt. Mit der Zeit darin
/// hatte ihn noch kein anderer Lauf. Einen Namen, der gerade frei wird, verweigert Windows, solange
/// es den alten Ordner löscht.
fn fresh(parent: &Path, prefix: &str) -> std::io::Result<PathBuf> {
    let stamp = SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_nanos()) % 1_000_000_000_000;
    let mut i = 0;
    loop {
        let dir = parent.join(format!("{prefix}{stamp}-{i}"));
        match std::fs::create_dir(&dir) {
            Ok(()) => return Ok(dir),
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => i += 1,
            Err(e) => return Err(e),
        }
    }
}

/// Verschiebt den vollständigen Ordner `part` nach `dir`. War ein anderer Compiler schneller, gilt
/// seine Fassung; ein Ordner ohne `cres.yaml` ist ein Rest und wird ersetzt.
fn place(part: &Path, dir: &Path) -> bool {
    let yaml = dir.join("cres.yaml");
    let complete = || yaml.is_file();
    for _ in 0..ATTEMPTS {
        if dir.exists() && !complete() {
            clear(dir, &yaml);
        }
        if !dir.exists() && std::fs::rename(part, dir).is_ok() {
            return true;
        }
        if complete() {
            let _ = std::fs::remove_dir_all(part);
            return true;
        }
        std::thread::sleep(PAUSE);
    }
    // Wer den Rest belegt hatte, ist abgebrochen; der nächste Lauf kann ihn wieder belegen
    let _ = std::fs::remove_dir(&yaml);
    false
}

/// Nimmt einen Rest von seinem Platz. Seit dem Nachsehen kann dort die vollständige Version eines
/// anderen Laufs liegen, die er schon liest. Darum belegt ein Lauf den Rest zuerst mit einem Ordner
/// `cres.yaml`: Das gelingt nur ohne `cres.yaml` und nur einem. Bis er den Rest in einem Schritt
/// verschoben hat, ist der Platz nicht frei.
fn clear(dir: &Path, yaml: &Path) {
    if std::fs::create_dir(yaml).is_err() {
        return;
    }
    let old = fresh(dir.parent().unwrap_or(dir), ".part-old-");
    if !old.as_ref().is_ok_and(|old| std::fs::rename(dir, old.join("rest")).is_ok()) {
        let _ = std::fs::remove_dir(yaml);
    }
    if let Ok(old) = old {
        let _ = std::fs::remove_dir_all(old);
    }
}

fn crlf_to_lf(bytes: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'\r' && bytes.get(i + 1) == Some(&b'\n') {
            i += 1;
            continue;
        }
        out.push(bytes[i]);
        i += 1;
    }
    out
}

/// Ein Pfad mit `/` unterhalb der Version: keine leeren Teile, kein `.` und `..`, kein `\`, kein
/// `:` und keine Steuerzeichen (R-11.29)
fn valid_rel_path(p: &str) -> bool {
    p.split('/').all(|s| !s.is_empty() && s != "." && s != "..") && !p.bytes().any(|b| b < 32 || b == 127 || b == b'\\' || b == b':')
}

/// In einer Adresse steht jedes Byte außer Buchstaben, Ziffern und `-._~/` als `%` mit zwei
/// Hexziffern (R-11.33).
fn encode_path(p: &str) -> String {
    let mut out = String::new();
    for b in p.bytes() {
        if b.is_ascii_alphanumeric() || b"-._~/".contains(&b) {
            out.push(b as char);
        } else {
            out.push_str(&format!("%{b:02X}"));
        }
    }
    out
}

pub struct NetRegistry {
    base: String,
    site: PathBuf,
    trust: Vec<native_tls::Certificate>,
    log: Option<Vec<LogEntry>>,
}

impl NetRegistry {
    pub fn open(base: &str) -> Result<NetRegistry, String> {
        let base = check_base(base)?;
        let site = cache_root()?.join(site_name(&base));
        let mut trust = Vec::new();
        if let Ok(file) = std::env::var("CRES_REGISTRY_TRUST") {
            if !file.is_empty() {
                let pem = std::fs::read_to_string(&file).map_err(|e| format!("CRES_REGISTRY_TRUST {file}: {e}"))?;
                let mut rest = pem.as_str();
                while let Some(start) = rest.find("-----BEGIN CERTIFICATE-----") {
                    let end_mark = "-----END CERTIFICATE-----";
                    let Some(end) = rest[start..].find(end_mark) else { break };
                    let block = &rest[start..start + end + end_mark.len()];
                    let c = native_tls::Certificate::from_pem(block.as_bytes()).map_err(|e| format!("CRES_REGISTRY_TRUST {file}: {e}"))?;
                    trust.push(c);
                    rest = &rest[start + end + end_mark.len()..];
                }
                if trust.is_empty() {
                    return Err(format!("CRES_REGISTRY_TRUST {file} contains no certificate"));
                }
            }
        }
        Ok(NetRegistry { base, site, trust, log: None })
    }

    pub fn base(&self) -> &str {
        &self.base
    }

    /// Lädt das Protokoll einmal; ohne Netz gilt das gespeicherte (R-11.36, R-11.37).
    fn ensure_log(&mut self) -> Result<&[LogEntry], String> {
        if self.log.is_none() {
            let path = self.site.join("log");
            let cached = std::fs::read_to_string(&path).ok();
            let fresh = get(&format!("{}/v1/log", self.base), &self.trust);
            let log = match fresh {
                Fetch::Ok(body) => {
                    let text = String::from_utf8(body).map_err(|_| format!("The log of registry {} is not UTF-8", self.base))?;
                    let entries = parse_log(&text).map_err(|e| format!("The log of registry {} is invalid: {e}", self.base))?;
                    if let Some(c) = &cached {
                        if !text.starts_with(c.as_str()) {
                            return Err(format!(
                                "The log of registry {} has been rewritten: it no longer begins with the cached log in {}",
                                self.base,
                                registry_slash(&path)
                            ));
                        }
                    }
                    if cached.as_deref() != Some(text.as_str()) {
                        store_log(&self.site, &path, &text)?;
                    }
                    entries
                }
                Fetch::NotFound => return Err(format!("{} is not a Cres registry: /v1/log is missing", self.base)),
                Fetch::Bad(e) => return Err(format!("Registry {}: {e}", self.base)),
                // ohne die Ursache, die je nach System anders lautet
                Fetch::Unreachable(_) => match &cached {
                    Some(c) => parse_log(c).map_err(|x| format!("The cached log of registry {} is invalid: {x}", self.base))?,
                    None => return Err(format!("Registry {} cannot be reached and nothing is cached", self.base)),
                },
            };
            self.log = Some(log);
        }
        Ok(self.log.as_deref().unwrap_or(&[]))
    }

    /// Versionen einer Bibliothek nach dem Protokoll, aufsteigend; `None`, wenn sie fehlt.
    pub fn versions(&mut self, name: &str) -> Result<Option<Vec<(Version, bool)>>, String> {
        let log = self.ensure_log()?;
        let mut out: Vec<(Version, bool)> = Vec::new();
        for e in log.iter().filter(|e| e.name == name) {
            if e.publish {
                out.push((e.version, false));
            } else if let Some(x) = out.iter_mut().find(|x| x.0 == e.version) {
                x.1 = true;
            }
        }
        if out.is_empty() {
            return Ok(None);
        }
        out.sort();
        Ok(Some(out))
    }

    /// Ordner einer Version im Zwischenspeicher, wenn nötig geladen; `None`, wenn sie fehlt. Ist das
    /// Protokoll schon gelesen, muss auch eine gespeicherte Version dazu passen (R-11.36); mit
    /// `cres.lock` wird es dafür nicht geladen, dort gilt die Prüfsumme der Sperrdatei.
    pub fn version_dir(&mut self, name: &str, v: Version) -> Result<Option<PathBuf>, String> {
        let dir = self.site.join(name).join(v.to_string());
        let cached = dir.join("cres.yaml").is_file();
        if cached && self.log.is_none() {
            return Ok(Some(dir));
        }
        let Some(sum) = self.ensure_log()?.iter().find(|e| e.publish && e.name == name && e.version == v).map(|e| e.checksum.clone())
        else {
            return Ok(None);
        };
        if !cached {
            self.download(name, v, &sum, &dir)?;
        } else if registry::checksum(&dir).ok() != Some(sum) {
            return Err(format!(
                "The cached copy of {name} {v} does not match the checksum in the registry log; delete the directory {}",
                registry_slash(&dir)
            ));
        }
        Ok(Some(dir))
    }

    fn fetch(&self, url: String, what: &str) -> Result<Vec<u8>, String> {
        match get(&url, &self.trust) {
            Fetch::Ok(b) => Ok(b),
            Fetch::NotFound => Err(format!("Registry {}: {what} is missing", self.base)),
            Fetch::Unreachable(e) | Fetch::Bad(e) => Err(format!("Registry {}: {e}", self.base)),
        }
    }

    fn download(&self, name: &str, v: Version, sum: &str, dir: &Path) -> Result<(), String> {
        let at = format!("{}/v1/{name}/{v}", self.base);
        let manifest = self.fetch(format!("{at}/manifest"), &format!("the manifest of {name} {v}"))?;
        let manifest = String::from_utf8(manifest).map_err(|_| format!("The manifest of {name} {v} is not UTF-8"))?;
        if format!("sha256:{}", sha256_hex(manifest.as_bytes())) != sum {
            return Err(format!("The manifest of {name} {v} does not match the checksum in the registry log"));
        }
        let mut files: Vec<(&str, &str)> = Vec::new();
        for line in manifest.split_terminator('\n') {
            match line.split_once("  ") {
                Some((h, r)) if is_hex64(h) && valid_rel_path(r) => files.push((h, r)),
                _ => return Err(format!("The manifest of {name} {v} is malformed")),
            }
        }
        if !files.iter().any(|(_, rel)| *rel == "cres.yaml") {
            return Err(format!("The manifest of {name} {v} lists no cres.yaml"));
        }
        // Alles laden und prüfen, bevor etwas in den Zwischenspeicher kommt
        let mut bodies = Vec::new();
        for (hex, rel) in &files {
            let body = self.fetch(format!("{at}/files/{}", encode_path(rel)), &format!("{rel} of {name} {v}"))?;
            if sha256_hex(&crlf_to_lf(&body)) != *hex {
                return Err(format!("{rel} of {name} {v} does not match its manifest"));
            }
            bodies.push(body);
        }
        // in einem vorläufigen Ordner zusammenstellen und erst dann an den Platz verschieben (R-11.35)
        let failed = || format!("Could not store {name} {v} in {}", registry_slash(dir));
        let parent = dir.parent().unwrap_or(dir);
        let part = std::fs::create_dir_all(parent).and_then(|()| fresh(parent, &format!(".part-{v}-"))).map_err(|_| failed())?;
        let write = |rel: &str, body: &[u8]| -> std::io::Result<()> {
            let target = part.join(rel);
            std::fs::create_dir_all(target.parent().unwrap_or(&part))?;
            std::fs::write(&target, body)
        };
        let result = if files.iter().zip(&bodies).any(|((_, rel), body)| write(rel, body).is_err()) {
            Err(failed())
        } else if registry::checksum(&part).ok().as_deref() != Some(sum) {
            // die Prüfsumme des Ordners muss die aus dem Protokoll sein (R-11.29)
            Err(format!("{name} {v} does not match the checksum in the registry log"))
        } else if !place(&part, dir) {
            Err(failed())
        } else {
            Ok(())
        };
        if result.is_err() {
            let _ = std::fs::remove_dir_all(&part);
        }
        result
    }
}

fn registry_slash(p: &Path) -> String {
    p.to_string_lossy().replace('\\', "/")
}

#[cfg(test)]
mod tests {
    use super::*;

    fn line(n: usize, op: &str, name: &str, v: &str, sum: &str, prev: &str) -> String {
        format!("{n} {op} {name} {v} sha256:{sum} {prev}\n")
    }

    #[test]
    fn log_chain() {
        let s = "a".repeat(64);
        let l1 = line(1, "publish", "acme.geo", "1.0.0", &s, ZERO);
        let l2 = line(2, "withdraw", "acme.geo", "1.0.0", &s, &sha256_hex(l1.as_bytes()));
        assert_eq!(parse_log(&format!("{l1}{l2}")).unwrap().len(), 2);
        let broken = line(2, "withdraw", "acme.geo", "1.0.0", &s, ZERO);
        assert!(parse_log(&format!("{l1}{broken}")).is_err());
        let twice = line(2, "publish", "acme.geo", "1.0.0", &s, &sha256_hex(l1.as_bytes()));
        assert!(parse_log(&format!("{l1}{twice}")).is_err());
        assert!(parse_log("").unwrap().is_empty());
    }

    #[test]
    fn bases() {
        assert_eq!(check_base("HTTPS://Example.org:443/Reg//").unwrap(), "https://example.org/Reg");
        assert_eq!(check_base("http://127.0.0.1:8080").unwrap(), "http://127.0.0.1:8080");
        assert_eq!(check_base("http://[0:0:0:0:0:0:0:1]:80/").unwrap(), "http://[0:0:0:0:0:0:0:1]");
        for bad in ["http://example.org", "http://127.0.0.1:+80", "https://a:080/", "https://a b/", "ftp://127.0.0.1/", "https://a/?q"] {
            assert!(check_base(bad).is_err(), "{bad}");
        }
        assert!(is_url("ftp://x") && is_url("HTTP://x") && is_url("a+b://x"));
        assert!(!is_url("C://x") && !is_url("../reg") && !is_url("/a/b://x"));
    }

    #[test]
    fn site_names() {
        assert_eq!(site_name("https://localhost:8443"), format!("https___localhost_8443-{}", &sha256_hex(b"https://localhost:8443")[..16]));
        assert_ne!(site_name("http://127.0.0.1:1/team/x"), site_name("http://127.0.0.1:1/team_x"));
        assert_eq!(site_name(&format!("https://a/{}", "x".repeat(300))).len(), 117);
    }

    #[test]
    fn paths() {
        assert_eq!(encode_path("src/a b/Größe+1.cres"), "src/a%20b/Gr%C3%B6%C3%9Fe%2B1.cres");
        assert!(valid_rel_path("c/tiny.c") && valid_rel_path("src/Mein Typ.cres"));
        for bad in ["", "/a", "a//b", "a/", "../a", "a/./b", "a\\b", "C:/a", "a\tb"] {
            assert!(!valid_rel_path(bad), "{bad}");
        }
    }
}
