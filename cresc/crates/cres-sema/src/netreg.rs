//! Das Verzeichnis im Netz (Kapitel 11, Abschnitt 5b, R-11.32 bis R-11.37).
//!
//! Der Compiler lädt über HTTP(S) das Protokoll `/v1/log` und die Versionen, die er braucht,
//! in einen Zwischenspeicher; dort liegt jede Version wie in einem Verzeichnis im Dateisystem.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::{Ipv4Addr, TcpStream, ToSocketAddrs};
use std::path::{Path, PathBuf};
use std::time::Duration;

use crate::registry::{self, sha256_hex, Version};

const TIMEOUT: Duration = Duration::from_secs(30);
const MAX_REDIRECTS: usize = 5;
const ZERO: &str = "0000000000000000000000000000000000000000000000000000000000000000";

/// Ist der Eintrag `registry` eine Adresse statt eines Pfads? (R-11.32)
pub fn is_url(text: &str) -> bool {
    text.starts_with("https://") || text.starts_with("http://")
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
    let (https, rest) = if let Some(r) = text.strip_prefix("https://") {
        (true, r)
    } else if let Some(r) = text.strip_prefix("http://") {
        (false, r)
    } else {
        return Err(format!("{text}: the URL must begin with https:// or http://"));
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
        match port_text.parse::<u16>() {
            Ok(p) if !port_text.starts_with('0') || port_text == "0" => p,
            _ => return Err(format!("{text}: invalid port")),
        }
    };
    if path.bytes().any(|b| b <= 32 || b == 127) {
        return Err(format!("{text}: the URL contains spaces or control characters"));
    }
    Ok(Url { https, host: host.to_ascii_lowercase(), port, path })
}

fn is_loopback(host: &str) -> bool {
    host == "localhost" || host == "::1" || host.parse::<Ipv4Addr>().is_ok_and(|a| a.is_loopback())
}

/// Prüft eine Adresse aus `registry` oder `CRES_REGISTRY` und liefert sie ohne `/` am Ende.
pub fn check_base(text: &str) -> Result<String, String> {
    let url = parse_url(text).map_err(|_| format!("{text}: invalid URL"))?;
    if !url.https && !is_loopback(&url.host) {
        return Err(format!("{text}: http:// is only allowed for a registry on this machine (loopback); use https://"));
    }
    if text.contains('?') || text.contains('#') {
        return Err(format!("{text}: the registry URL must not contain a query or fragment"));
    }
    Ok(text.trim_end_matches('/').to_string())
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
                let next = resolve(&u, loc);
                if u.https && !next.starts_with("https://") {
                    return Fetch::Unreachable(format!("{current}: refusing redirect from https to http"));
                }
                current = next;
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
    Fetch::Unreachable(format!("{url}: too many redirects"))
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

/// Ordnername einer Adresse im Zwischenspeicher
pub fn site_name(base: &str) -> String {
    base.chars().map(|c| if c.is_ascii_alphanumeric() || c == '.' || c == '-' { c } else { '_' }).collect()
}

fn write_atomic(path: &Path, data: &[u8]) -> std::io::Result<()> {
    let tmp = path.with_extension(format!("tmp{}", std::process::id()));
    std::fs::write(&tmp, data)?;
    std::fs::rename(&tmp, path)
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

fn valid_rel_path(p: &str) -> bool {
    let segs: Vec<&str> = p.split('/').collect();
    (p == "cres.yaml" || p.ends_with(".cres"))
        && segs.iter().all(|s| !s.is_empty() && *s != "." && *s != ".." && s.bytes().all(|b| b.is_ascii_alphanumeric() || b"_.-".contains(&b)))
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
                        std::fs::create_dir_all(&self.site).map_err(|e| format!("{}: {e}", registry_slash(&self.site)))?;
                        write_atomic(&path, text.as_bytes()).map_err(|e| format!("{}: {e}", registry_slash(&path)))?;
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

    /// Ordner einer Version im Zwischenspeicher, wenn nötig geladen; `None`, wenn sie fehlt.
    pub fn version_dir(&mut self, name: &str, v: Version) -> Result<Option<PathBuf>, String> {
        let dir = self.site.join(name).join(v.to_string());
        if dir.join("cres.yaml").is_file() {
            return Ok(Some(dir));
        }
        let Some(sum) = self.ensure_log()?.iter().find(|e| e.publish && e.name == name && e.version == v).map(|e| e.checksum.clone())
        else {
            return Ok(None);
        };
        self.download(name, v, &sum, &dir)?;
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
        let parent = dir.parent().unwrap_or(dir).to_path_buf();
        let part = parent.join(format!(".part-{v}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&part);
        let io = |e: std::io::Error| format!("{}: {e}", registry_slash(&part));
        let mut has_yaml = false;
        for line in manifest.split_terminator('\n') {
            let (hex, rel) = match line.split_once("  ") {
                Some((h, r)) if is_hex64(h) && valid_rel_path(r) => (h, r),
                _ => return Err(format!("The manifest of {name} {v} is malformed")),
            };
            has_yaml |= rel == "cres.yaml";
            let body = self.fetch(format!("{at}/files/{rel}"), &format!("{rel} of {name} {v}"))?;
            if sha256_hex(&crlf_to_lf(&body)) != hex {
                return Err(format!("{rel} of {name} {v} does not match its manifest"));
            }
            let target = part.join(rel);
            std::fs::create_dir_all(target.parent().unwrap_or(&part)).map_err(io)?;
            std::fs::write(&target, &body).map_err(io)?;
        }
        if !has_yaml {
            let _ = std::fs::remove_dir_all(&part);
            return Err(format!("The manifest of {name} {v} lists no cres.yaml"));
        }
        // die Prüfsumme des Ordners muss die aus dem Protokoll sein (R-11.29)
        match registry::checksum(&part) {
            Ok(s) if s == sum => {}
            _ => {
                let _ = std::fs::remove_dir_all(&part);
                return Err(format!("{name} {v} does not match the checksum in the registry log"));
            }
        }
        if std::fs::rename(&part, dir).is_err() {
            let _ = std::fs::remove_dir_all(&part);
            if !dir.join("cres.yaml").is_file() {
                return Err(format!("Could not store {name} {v} in {}", registry_slash(dir)));
            }
        }
        Ok(())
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
        assert!(check_base("https://example.org/reg/").is_ok());
        assert!(check_base("http://127.0.0.1:8080").is_ok());
        assert!(check_base("http://example.org").is_err());
        assert_eq!(site_name("https://localhost:8443"), "https___localhost_8443");
    }
}
