//! cres.tls: verschlüsselte Verbindungen (Standardbibliothek, Abschnitt 26).
//!
//! Eine TLS-Verbindung ist ein `TcpStream` aus cres.net (V-13.64) mit einer Sitzung (`Link`), die
//! Bytes im Speicher ver- und entschlüsselt; gelesen, gesendet und gewartet wird wie bei TCP
//! (`net.rs`). Was die Sitzung für die Gegenseite hat, sammelt sie in `out` der Verbindung; hinaus
//! geht es in dieser Reihenfolge, und zwar nur durch den Thread, der das Recht zu schreiben hält.
//! Unter Windows läuft sie über SChannel (`tls_win.rs`), sonst über `native-tls` (`tls_other.rs`).

use super::*;
use crate::net::{deadline, is_again, slice, target_text, Right};
use crate::poll;
use std::io::{Read, Write};
use std::net::TcpStream;
use std::sync::Arc;
use std::time::{Duration, Instant};

#[cfg(windows)]
#[path = "tls_win.rs"]
mod imp;
#[cfg(not(windows))]
#[path = "tls_other.rs"]
mod imp;

/// `Acceptor`: Zertifikatskette und Schlüssel eines Listeners. `Link`: eine Sitzung; `step` führt den
/// Handshake mit gelesenen Bytes weiter (`true`: fertig), `decrypt` liefert Klartext (`true`: die
/// Gegenseite hat das Ende gemeldet), auch vor einem Fehler. `out` bekommt Bytes für die Gegenseite.
/// Ein Server darf mit TLS 1.3 nach dem Handshake noch Sitzungskarten schicken. Schließt der Client
/// vorher, antwortet sein System darauf mit einem RST, und der Server verliert, was er noch nicht
/// gelesen hat; `late` sagt deshalb, ob das Schließen noch kurz warten soll (`net_finish`).
pub(crate) use imp::{Acceptor, Link};

/// Längste Zeit, die der Handshake einer angenommenen Verbindung dauern darf (R-13.83)
const ACCEPT_HANDSHAKE: Duration = Duration::from_secs(10);
/// So viele angefangene Handshakes hält ein Listener; weitere Verbindungen warten beim System.
const HALF_MAX: usize = 100;

/// PEM-Text in einzelne Blöcke mit der Marke `label`
fn pem_blocks(text: &str, label: &str) -> Vec<String> {
    let begin = format!("-----BEGIN {label}-----");
    let end = format!("-----END {label}-----");
    let mut out = Vec::new();
    let mut rest = text;
    while let Some(a) = rest.find(&begin) {
        let Some(b) = rest[a..].find(&end) else { break };
        let stop = a + b + end.len();
        out.push(format!("{}\n", &rest[a..stop]));
        rest = &rest[stop..];
    }
    out
}

/// Angenommene Verbindung, deren Handshake noch läuft (R-13.83)
pub(crate) struct Half {
    sock: TcpStream,
    link: Link,
    out: Vec<u8>,
    done: bool,
    peer: String,
    limit: Instant,
}

impl Half {
    /// Führt den Handshake weiter, soweit es ohne Warten geht: `Some(true)` fertig, `Some(false)`
    /// gescheitert oder über seiner Zeit, `None` wartet auf die Gegenseite
    fn step(&mut self) -> Option<bool> {
        let mut raw = [0u8; 16384];
        let mut failed = false;
        loop {
            while !self.out.is_empty() {
                match (&self.sock).write(&self.out) {
                    Ok(n) => drop(self.out.drain(..n)),
                    Err(e) if is_again(&e) => break,
                    Err(_) => return Some(false),
                }
            }
            if failed {
                return Some(false);
            }
            if self.out.is_empty() {
                if self.done {
                    return Some(true);
                }
                match (&self.sock).read(&mut raw) {
                    Ok(0) => return Some(false),
                    Ok(n) => {
                        match self.link.step(&raw[..n], &mut self.out) {
                            Ok(done) => self.done = done,
                            Err(_) => failed = true,
                        }
                        continue;
                    }
                    Err(e) if is_again(&e) => {}
                    Err(_) => return Some(false),
                }
            }
            return if Instant::now() < self.limit { None } else { Some(false) };
        }
    }
}

impl Interp {
    pub(crate) fn tls_error(&mut self, msg: String, path: &str) -> R<Value> {
        self.std_throw("cres.tls.TlsException", &mut [Value::Str(Rc::from(msg.as_str())), Value::Str(Rc::from(path))])
    }

    /// Klartext aus gelesenen Bytes in den Puffer der Verbindung, mit dem Recht zu lesen. Ein Fehler
    /// wartet, bis abgeholt ist, was davor richtig ankam (`conn_fill`).
    pub(crate) fn tls_feed(&mut self, id: i64, raw: &[u8]) -> R<()> {
        let c = self.conn(id)?;
        let Some(t) = c.tls.as_mut() else { return Ok(()) };
        match t.decrypt(raw, &mut c.buf, &mut c.out) {
            Ok(closed) => c.eof |= closed,
            Err(e) => c.fail = Some(e),
        }
        self.tls_push(id)
    }

    /// Was die Sitzung beim Lesen zu senden bekam (neue Schlüssel, Meldungen), geht sofort hinaus,
    /// soweit Platz ist. Schreibt gerade jemand, nimmt der es mit (`conn_write`).
    pub(crate) fn tls_push(&mut self, id: i64) -> R<()> {
        let c = self.conn(id)?;
        if c.tls.is_some() && !c.writing && c.write_open {
            self.net_flush(id, None)?;
        }
        Ok(())
    }

    /// `TlsSockets.connect` (R-13.82)
    fn tls_connect(&mut self, host: &str, port: i64, nanos: i64, trusted: &str) -> R<Value> {
        let target = target_text(host, port);
        let end = deadline(nanos);
        let mut link = match Link::client(host, trusted) {
            Ok(l) => l,
            Err(e) => return self.tls_error(format!("{target}: {e}"), &target),
        };
        let Some((sock, peer)) = self.tcp_connect(host, port, end)? else { return Ok(Value::Null) };
        match self.tls_shake(&sock, &mut link, end)? {
            Some(Ok(())) => self.add_conn(sock, target, peer, Some(link)),
            Some(Err(e)) => self.tls_error(format!("{target}: {e}"), &target),
            None => Ok(Value::Null),
        }
    }

    /// Handshake eines Clients bis `end`; `None` nach Ablauf
    fn tls_shake(&mut self, sock: &TcpStream, link: &mut Link, end: Option<Instant>) -> R<Option<Result<(), String>>> {
        let closed = || Ok(Some(Err("connection closed during the handshake".to_string())));
        let mut raw = [0u8; 16384];
        let mut out = Vec::new();
        let mut state = link.step(&[], &mut out);
        loop {
            // auch nach einem Fehler: Die Gegenseite soll seine Meldung bekommen
            while !out.is_empty() {
                match (&*sock).write(&out) {
                    Ok(n) => drop(out.drain(..n)),
                    Err(e) if is_again(&e) => {
                        if !self.net_wait(poll::raw(sock), true, end)? {
                            return Ok(None);
                        }
                    }
                    Err(_) if state.is_err() => break,
                    Err(_) => return closed(),
                }
            }
            match state {
                Err(e) => return Ok(Some(Err(e))),
                Ok(true) => return Ok(Some(Ok(()))),
                Ok(false) => {}
            }
            match (&*sock).read(&mut raw) {
                Ok(0) => return closed(),
                Ok(n) => state = link.step(&raw[..n], &mut out),
                Err(e) if is_again(&e) => {
                    if !self.net_wait(poll::raw(sock), false, end)? {
                        return Ok(None);
                    }
                }
                Err(_) => return closed(),
            }
        }
    }

    /// Schließt eine angenommene Verbindung, aus der nichts wird
    pub(crate) fn tls_half_close(&mut self, h: Half) {
        self.net_finish(&h.sock, Duration::ZERO, false);
    }

    /// `TlsSockets.accept`: Verbindungen, deren Handshake scheitert, werden geschlossen (R-13.83).
    fn tls_accept(&mut self, id: i64, nanos: i64) -> R<Value> {
        let end = deadline(nanos);
        if !self.net_take(Right::Accept(id), end)? {
            return Ok(Value::Null);
        }
        let r = self.tls_accept_next(id, end);
        self.net_give(Right::Accept(id));
        match r? {
            Some(h) => self.add_conn(h.sock, h.peer.clone(), h.peer, Some(h.link)),
            None => Ok(Value::Null),
        }
    }

    /// Die nächste Verbindung mit fertigem Handshake; `None` nach Ablauf von `end`. Die Handshakes
    /// laufen nebeneinander, damit ein schweigender Client die übrigen nicht aufhält; wer am Ende
    /// noch nicht fertig ist, bleibt für den nächsten Aufruf im Listener.
    fn tls_accept_next(&mut self, id: i64, end: Option<Instant>) -> R<Option<Half>> {
        let w = self.w;
        let mut first = true;
        loop {
            let Some(l) = w.st().net.listeners.get_mut(&id) else { return Err(self.internal("Socket is missing")) };
            let sock = Arc::clone(&l.sock);
            while l.half.len() < HALF_MAX {
                let Some((s, peer)) = self.net_accept_now(&sock, &l.target)? else { break };
                if let Some(Ok(link)) = l.tls.as_ref().map(Link::server) {
                    l.half.push(Half { sock: s, link, out: Vec::new(), done: false, peer, limit: Instant::now() + ACCEPT_HANDSHAKE });
                }
            }
            let mut wait = Vec::new();
            let mut i = 0;
            while i < l.half.len() {
                match l.half[i].step() {
                    None => {
                        wait.push((poll::raw(&l.half[i].sock), !l.half[i].out.is_empty()));
                        i += 1;
                    }
                    Some(true) => return Ok(Some(l.half.remove(i))),
                    Some(false) => {
                        let h = l.half.remove(i);
                        self.tls_half_close(h);
                    }
                }
            }
            self.cancel_point()?;
            let rest = slice(end);
            if rest.is_zero() && !first {
                return Ok(None);
            }
            first = false;
            if l.half.len() < HALF_MAX {
                wait.push((poll::raw(&*sock), false));
            }
            self.outside(|| poll::wait(&wait, rest));
        }
    }

    pub(crate) fn native_tls(&mut self, name: &str, args: &mut [Value]) -> R<Value> {
        let text = |i: usize| args.get(i).map(to_text).unwrap_or_default();
        let int = |i: usize| args.get(i).and_then(Value::as_i128).unwrap_or(0) as i64;
        if name == "accept" {
            return self.tls_accept(int(0), int(1));
        }
        let (host, port) = (text(0), int(1));
        self.net_host_check(&host, Some(port))?;
        match name {
            "connect" => self.tls_connect(&host, port, int(2), &text(3)),
            "listen" => match Acceptor::new(&text(2), &text(3)) {
                Ok(a) => self.net_listen(&host, port, "cres.tls.TlsListener", Some(a)),
                Err(e) => {
                    let target = target_text(&host, port);
                    self.tls_error(format!("{target}: {e}"), &target)
                }
            },
            _ => Err(self.internal(format!("cres.tls.TlsSockets.{name}"))),
        }
    }
}
