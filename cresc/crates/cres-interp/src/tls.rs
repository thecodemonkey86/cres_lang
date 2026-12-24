//! cres.tls: verschlüsselte Verbindungen (Standardbibliothek, Abschnitt 26).
//!
//! Eine TLS-Verbindung ist ein `TcpStream` aus cres.net (V-13.64). Die Verschlüsselung läuft
//! über `native-tls` (SChannel unter Windows, OpenSSL sonst) auf einem Strom im Speicher
//! (`MemIo`): Gelesene Bytes kommen in seinen Eingang, verschlüsselte Bytes holt `net.rs` aus
//! seinem Ausgang und sendet sie selbst. So bleiben Lese- und Schreibende getrennt nutzbar, und
//! gewartet wird wie bei TCP ohne die Sperre der `World`.

use super::*;
use crate::net::{is_reset, is_timeout, target_text, SLICE};
use native_tls::{Certificate, HandshakeError, Identity, Protocol, TlsAcceptor, TlsConnector, TlsStream};
use std::io::{ErrorKind, Read, Write};
use std::net::{TcpListener, TcpStream, ToSocketAddrs};
use std::time::{Duration, Instant};

/// Längste Zeit, die `accept` auf den Handshake einer Verbindung wartet (R-13.83)
const ACCEPT_HANDSHAKE: Duration = Duration::from_secs(10);

/// Strom im Speicher unter der Verschlüsselung
#[derive(Default)]
pub(crate) struct MemIo {
    inp: Vec<u8>,
    pos: usize,
    out: Vec<u8>,
}

impl Read for MemIo {
    fn read(&mut self, buf: &mut [u8]) -> std::io::Result<usize> {
        if self.pos >= self.inp.len() {
            self.inp.clear();
            self.pos = 0;
            return Err(std::io::Error::new(ErrorKind::WouldBlock, "no data"));
        }
        let n = buf.len().min(self.inp.len() - self.pos);
        buf[..n].copy_from_slice(&self.inp[self.pos..self.pos + n]);
        self.pos += n;
        Ok(n)
    }
}

impl Write for MemIo {
    fn write(&mut self, buf: &[u8]) -> std::io::Result<usize> {
        self.out.extend_from_slice(buf);
        Ok(buf.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

/// Verschlüsselung einer Verbindung nach dem Handshake
pub(crate) struct Session(TlsStream<MemIo>);

impl Session {
    /// Klartext aus den gelesenen Bytes `raw`; `closed` nach close_notify der Gegenseite.
    /// Zurück kommen auch Bytes, die an die Gegenseite gehen müssen.
    fn decrypt(&mut self, raw: &[u8], plain: &mut Vec<u8>) -> Result<(bool, Vec<u8>), String> {
        self.0.get_mut().inp.extend_from_slice(raw);
        let mut tmp = vec![0u8; 16384];
        let mut closed = false;
        loop {
            match self.0.read(&mut tmp) {
                Ok(0) => {
                    closed = true;
                    break;
                }
                Ok(n) => plain.extend_from_slice(&tmp[..n]),
                Err(e) if e.kind() == ErrorKind::WouldBlock => break,
                Err(e) if is_reset(&e) || e.kind() == ErrorKind::UnexpectedEof => {
                    closed = true;
                    break;
                }
                Err(e) => return Err(e.to_string()),
            }
        }
        Ok((closed, std::mem::take(&mut self.0.get_mut().out)))
    }

    pub(crate) fn encrypt(&mut self, data: &[u8]) -> Result<Vec<u8>, String> {
        self.0.write_all(data).map_err(|e| e.to_string())?;
        Ok(std::mem::take(&mut self.0.get_mut().out))
    }

    /// close_notify für die Gegenseite
    pub(crate) fn close(&mut self) -> Vec<u8> {
        let _ = self.0.shutdown();
        std::mem::take(&mut self.0.get_mut().out)
    }
}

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

/// Passt der Schlüssel zum Zertifikat? Ein Handshake im Speicher gegen sich selbst (R-13.81)
fn identity_works(acceptor: &TlsAcceptor) -> bool {
    let Ok(connector) = TlsConnector::builder().danger_accept_invalid_certs(true).danger_accept_invalid_hostnames(true).build() else { return false };
    let mut client = connector.connect("localhost", MemIo::default());
    let mut server: Option<Result<TlsStream<MemIo>, HandshakeError<MemIo>>> = None;
    for _ in 0..50 {
        // Client -> Server
        let to_server = match &mut client {
            Ok(t) => std::mem::take(&mut t.get_mut().out),
            Err(HandshakeError::WouldBlock(m)) => std::mem::take(&mut m.get_mut().out),
            Err(HandshakeError::Failure(_)) => return false,
        };
        if !to_server.is_empty() {
            server = Some(match server.take() {
                None => {
                    let mut io = MemIo::default();
                    io.inp.extend_from_slice(&to_server);
                    acceptor.accept(io)
                }
                Some(Err(HandshakeError::WouldBlock(mut m))) => {
                    m.get_mut().inp.extend_from_slice(&to_server);
                    m.handshake()
                }
                Some(other) => other,
            });
        }
        let to_client = match &mut server {
            None => Vec::new(),
            Some(Ok(t)) => std::mem::take(&mut t.get_mut().out),
            Some(Err(HandshakeError::WouldBlock(m))) => std::mem::take(&mut m.get_mut().out),
            Some(Err(HandshakeError::Failure(_))) => return false,
        };
        if matches!(client, Ok(_)) && matches!(server, Some(Ok(_))) {
            return true;
        }
        if !to_client.is_empty() {
            client = match client {
                Err(HandshakeError::WouldBlock(mut m)) => {
                    m.get_mut().inp.extend_from_slice(&to_client);
                    m.handshake()
                }
                other => other,
            };
        } else if to_server.is_empty() {
            return matches!(client, Ok(_)) && matches!(server, Some(Ok(_)));
        }
    }
    false
}

enum Shake {
    Done(Session),
    TimedOut,
    Failed(String),
}

impl Interp {
    pub(crate) fn tls_error(&mut self, msg: String, path: &str) -> R<Value> {
        self.std_throw("cres.tls.TlsException", &mut [Value::Str(Rc::from(msg.as_str())), Value::Str(Rc::from(path))])
    }

    /// Klartext aus `raw` in den Puffer der Verbindung `id` (Abschnitt 26)
    pub(crate) fn tls_decrypt(&mut self, id: i64, raw: &[u8]) -> R<()> {
        let Some(c) = self.w.st().net.conns.get_mut(&id) else { return Ok(()) };
        let target = c.target.clone();
        let Some(t) = c.tls.as_mut() else { return Ok(()) };
        let mut plain = Vec::new();
        match t.decrypt(raw, &mut plain) {
            Ok((closed, out)) => {
                c.buf.extend_from_slice(&plain);
                if closed {
                    c.eof = true;
                }
                c.pending_out.extend_from_slice(&out);
                Ok(())
            }
            Err(e) => {
                c.eof = true;
                self.tls_error(format!("{target}: {e}"), &target)?;
                Ok(())
            }
        }
    }

    /// Handshake über `s` bis `deadline`; Lesen und Senden ohne die Sperre der `World`.
    fn tls_shake(&mut self, s: &TcpStream, first: Result<TlsStream<MemIo>, HandshakeError<MemIo>>, deadline: Option<Instant>) -> R<Shake> {
        let mut state = first;
        loop {
            let mut mid = match state {
                Ok(mut t) => {
                    let out = std::mem::take(&mut t.get_mut().out);
                    if !out.is_empty() {
                        let w = s.try_clone();
                        let r = self.net_outside(move || w.and_then(|mut w| w.write_all(&out)));
                        if let Err(e) = r {
                            return Ok(Shake::Failed(e.to_string()));
                        }
                    }
                    return Ok(Shake::Done(Session(t)));
                }
                Err(HandshakeError::Failure(e)) => return Ok(Shake::Failed(e.to_string())),
                Err(HandshakeError::WouldBlock(m)) => m,
            };
            let out = std::mem::take(&mut mid.get_mut().out);
            if !out.is_empty() {
                let w = s.try_clone();
                let r = self.net_outside(move || w.and_then(|mut w| w.write_all(&out)));
                if let Err(e) = r {
                    return Ok(Shake::Failed(e.to_string()));
                }
            }
            let slice = match deadline {
                None => SLICE,
                Some(d) => d.saturating_duration_since(Instant::now()).clamp(Duration::from_millis(1), SLICE),
            };
            let rd = s.try_clone();
            let got = self.net_outside(move || {
                let mut r = rd?;
                r.set_read_timeout(Some(slice))?;
                let mut tmp = vec![0u8; 16384];
                let n = r.read(&mut tmp)?;
                tmp.truncate(n);
                Ok::<Vec<u8>, std::io::Error>(tmp)
            });
            self.net_cancel_point()?;
            match got {
                Ok(b) if b.is_empty() => return Ok(Shake::Failed("connection closed during the handshake".into())),
                Ok(b) => {
                    mid.get_mut().inp.extend_from_slice(&b);
                    state = mid.handshake();
                    continue;
                }
                Err(e) if is_timeout(&e) || e.kind() == ErrorKind::Interrupted => {}
                Err(e) => return Ok(Shake::Failed(e.to_string())),
            }
            if deadline.is_some_and(|d| Instant::now() >= d) {
                return Ok(Shake::TimedOut);
            }
            state = Err(HandshakeError::WouldBlock(mid));
        }
    }

    /// `TlsSockets.connect` (R-13.82)
    fn tls_connect(&mut self, host: String, port: i64, nanos: i64, trusted: String) -> R<Value> {
        let target = target_text(&host, port);
        let deadline = if nanos < 0 { None } else { Instant::now().checked_add(Duration::from_nanos(nanos as u64)) };
        let mut b = TlsConnector::builder();
        b.min_protocol_version(Some(Protocol::Tlsv12));
        for pem in pem_blocks(&trusted, "CERTIFICATE") {
            match Certificate::from_pem(pem.as_bytes()) {
                Ok(c) => {
                    b.add_root_certificate(c);
                }
                Err(e) => return self.tls_error(format!("{target}: {e}"), &target),
            }
        }
        let connector = match b.build() {
            Ok(c) => c,
            Err(e) => return self.tls_error(format!("{target}: {e}"), &target),
        };
        // Verbindung wie TcpStream.connect, mit der restlichen Zeit
        let rest = deadline.map(|d| d.saturating_duration_since(Instant::now()).as_nanos().min(i64::MAX as u128) as i64).unwrap_or(-1);
        let s = match self.tcp_connect_raw(&host, port, rest)? {
            Some(s) => s,
            None => return Ok(Value::Null),
        };
        let name = host.trim_start_matches('[').trim_end_matches(']').to_string();
        let first = connector.connect(&name, MemIo::default());
        match self.tls_shake(&s, first, deadline)? {
            Shake::Done(t) => self.add_conn_with(s, target, Some(t)),
            Shake::TimedOut => Ok(Value::Null),
            Shake::Failed(e) => self.tls_error(format!("{target}: {e}"), &target),
        }
    }

    /// TCP-Verbindung wie `Sockets.connect`, aber als roher Socket; `None` nach Ablauf
    fn tcp_connect_raw(&mut self, host: &str, port: i64, nanos: i64) -> R<Option<TcpStream>> {
        let target = target_text(host, port);
        let deadline = if nanos < 0 { None } else { Instant::now().checked_add(Duration::from_nanos(nanos as u64)) };
        let h = host.to_string();
        let addrs = self.net_outside(move || (h.as_str(), port as u16).to_socket_addrs().map(|a| a.collect::<Vec<_>>()));
        let addrs = match addrs {
            Ok(a) if !a.is_empty() => a,
            Ok(_) => {
                self.net_error(format!("{target}: no address"), &target)?;
                return Ok(None);
            }
            Err(e) => {
                self.net_error(format!("{target}: {e}"), &target)?;
                return Ok(None);
            }
        };
        let mut last: Option<std::io::Error> = None;
        let mut timed_out = false;
        for a in addrs {
            let r = match deadline {
                None => self.net_outside(move || crate::loopback::connect(a, None)),
                Some(d) => {
                    let rest = d.saturating_duration_since(Instant::now()).max(Duration::from_millis(1));
                    self.net_outside(move || crate::loopback::connect(a, Some(rest)))
                }
            };
            self.net_cancel_point()?;
            match r {
                Ok(s) => return Ok(Some(s)),
                Err(e) => {
                    if is_timeout(&e) {
                        timed_out = true;
                    }
                    last = Some(e);
                    if deadline.is_some_and(|d| Instant::now() >= d) {
                        break;
                    }
                }
            }
        }
        if timed_out && deadline.is_some_and(|d| Instant::now() >= d) {
            return Ok(None);
        }
        let e = last.map(|e| e.to_string()).unwrap_or_else(|| "no address".into());
        self.net_error(format!("{target}: {e}"), &target)?;
        Ok(None)
    }

    /// `TlsSockets.accept`: Verbindungen, deren Handshake scheitert, werden geschlossen (R-13.83)
    fn tls_accept(&mut self, id: i64, nanos: i64) -> R<Value> {
        let deadline = if nanos < 0 { None } else { Instant::now().checked_add(Duration::from_nanos(nanos as u64)) };
        loop {
            let Some((s, peer)) = self.accept_raw(id, deadline)? else { return Ok(Value::Null) };
            let Some(acceptor) = self.w.st().net.acceptors.get(&id).cloned() else { return Ok(Value::Null) };
            let limit = Instant::now() + ACCEPT_HANDSHAKE;
            let first = acceptor.accept(MemIo::default());
            match self.tls_shake(&s, first, Some(limit))? {
                Shake::Done(t) => return self.add_conn_with(s, peer, Some(t)),
                Shake::TimedOut | Shake::Failed(_) => {}
            }
            if deadline.is_some_and(|d| Instant::now() >= d) {
                return Ok(Value::Null);
            }
        }
    }

    pub(crate) fn native_tls(&mut self, name: &str, args: &mut [Value]) -> R<Value> {
        let text = |i: usize| args.get(i).map(to_text).unwrap_or_default();
        let int = |i: usize| args.get(i).and_then(Value::as_i128).unwrap_or(0) as i64;
        match name {
            "connect" => self.tls_connect(text(0), int(1), int(2), text(3)),
            "listen" => {
                let host = text(0);
                let port = int(1);
                let target = target_text(&host, port);
                let identity = Identity::from_pkcs8(text(2).as_bytes(), text(3).as_bytes());
                let acceptor = identity.and_then(|i| TlsAcceptor::builder(i).min_protocol_version(Some(Protocol::Tlsv12)).build());
                let acceptor = match acceptor {
                    Ok(a) => a,
                    Err(e) => return self.tls_error(format!("{target}: {e}"), &target),
                };
                if !identity_works(&acceptor) {
                    return self.tls_error(format!("{target}: private key does not match the certificate"), &target);
                }
                let h = host.clone();
                match self.net_outside(move || TcpListener::bind((h.as_str(), port as u16))) {
                    Ok(l) => {
                        let id = self.new_net_id();
                        let st = self.w.st();
                        st.net.listeners_insert(id, l, target);
                        st.net.acceptors.insert(id, acceptor);
                        let full = "cres.tls.TlsListener";
                        let Some(d) = self.p.std_def(full) else { return Err(self.internal(format!("{full} is missing"))) };
                        let ctor = self.p.defs[d].ctors.iter().find(|c| c.params.len() == 1).map(|c| Ctor { ast: c.ast, params: c.params.clone() });
                        let o = self.new_object(d, ctor, &mut [Value::I64(id)])?;
                        Ok(Value::Obj(o, Form::Own))
                    }
                    Err(e) => self.net_error(format!("{target}: {e}"), &target),
                }
            }
            "accept" => self.tls_accept(int(0), int(1)),
            _ => Err(self.internal(format!("cres.tls.TlsSockets.{name}"))),
        }
    }
}
