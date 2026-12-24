//! cres.net: TCP, UDP und Namensauflösung (Standardbibliothek, Abschnitt 25).
//!
//! Die eingebaute Klasse `Sockets` legt die Objekte `TcpStream`, `TcpReader`, `TcpWriter`,
//! `TcpListener` und `UdpSocket` an; ihr Feld `id` ist die Nummer eines Eintrags in
//! `State::net`. Wer wartet, gibt die Sperre der `World` ab und zählt als extern (R-13.79);
//! gewartet wird in Stücken von höchstens 20 ms, danach ist jeweils eine Abbruchstelle.

use super::*;
use std::collections::HashMap;
use std::io::{ErrorKind, Read, Write};
use std::net::{IpAddr, Shutdown, SocketAddr, TcpListener, TcpStream, ToSocketAddrs, UdpSocket};
use std::time::{Duration, Instant};

/// Verbindung: getrennte Handles für Lesen, Schreiben und Adressen, damit ein Thread lesen
/// kann, während ein anderer schreibt.
pub(crate) struct Conn {
    pub(crate) read: Option<TcpStream>,
    pub(crate) write: Option<TcpStream>,
    pub(crate) info: TcpStream,
    pub(crate) buf: Vec<u8>,
    pub(crate) eof: bool,
    pub(crate) read_open: bool,
    pub(crate) write_open: bool,
    /// Lesegrenze in Nanosekunden, 0 ohne (R-13.142)
    pub(crate) rlimit: i64,
    pub(crate) target: String,
    /// Verschlüsselung (Standardbibliothek, Abschnitt 26) und ihre noch nicht gesendeten Bytes
    pub(crate) tls: Option<crate::tls::Session>,
    pub(crate) pending_out: Vec<u8>,
}

pub(crate) struct Udp {
    sock: Option<UdpSocket>,
    info: UdpSocket,
    sender: String,
    target: String,
}

#[derive(Default)]
pub(crate) struct Nets {
    pub(crate) conns: HashMap<i64, Conn>,
    listeners: HashMap<i64, (Option<TcpListener>, String)>,
    udps: HashMap<i64, Udp>,
    /// Listener mit TLS (Abschnitt 26): die Einstellungen der Serverseite
    pub(crate) acceptors: HashMap<i64, native_tls::TlsAcceptor>,
}

impl Nets {
    pub(crate) fn listeners_insert(&mut self, id: i64, l: TcpListener, target: String) {
        self.listeners.insert(id, (Some(l), target));
    }
}

/// längstes Stück, das ein Thread am Stück wartet, bevor er prüft, ob er abgebrochen wird
pub(crate) const SLICE: Duration = Duration::from_millis(20);

pub(crate) fn addr_text(a: &SocketAddr) -> String {
    match a {
        SocketAddr::V4(v) => format!("{}:{}", v.ip(), v.port()),
        SocketAddr::V6(v) => format!("[{}]:{}", v.ip(), v.port()),
    }
}

pub(crate) fn target_text(host: &str, port: i64) -> String {
    if host.contains(':') { format!("[{host}]:{port}") } else { format!("{host}:{port}") }
}

/// Bytes als Text; ungültige Folgen werden U+FFFD (R-13.76)
fn lossy(bytes: &[u8]) -> String {
    String::from_utf8_lossy(bytes).into_owned()
}

/// Abbruch der Verbindung durch die Gegenseite gilt beim Lesen als Ende (R-13.76)
pub(crate) fn is_reset(e: &std::io::Error) -> bool {
    matches!(e.kind(), ErrorKind::ConnectionReset | ErrorKind::ConnectionAborted | ErrorKind::BrokenPipe)
}

pub(crate) fn is_timeout(e: &std::io::Error) -> bool {
    matches!(e.kind(), ErrorKind::WouldBlock | ErrorKind::TimedOut)
}

impl Interp {
    /// `f` ohne die Sperre der `World` ausführen; der Thread zählt solange als extern.
    pub(crate) fn net_outside<T>(&mut self, f: impl FnOnce() -> T) -> T {
        let active = self.w.is_active();
        if active {
            self.w.st().external.insert(self.tid);
            self.w.bump();
            self.w.release();
        }
        let r = f();
        if active {
            self.w.acquire();
            self.w.st().external.remove(&self.tid);
        }
        r
    }

    pub(crate) fn net_cancel_point(&mut self) -> R<()> {
        if self.w.is_active() && self.w.cancelled() && self.fatals.get() == 0 {
            return Err(self.cancelled());
        }
        Ok(())
    }

    /// Wartet, bis ein anderer Thread zurückgibt, was er gerade benutzt, höchstens ein Stück lang;
    /// Abbruchstelle. Wer etwas zurückgibt, meldet es mit `bump`.
    pub(crate) fn wait_busy(&mut self) -> R<()> {
        self.net_cancel_point()?;
        let seen = self.w.generation();
        self.w.wait_change(seen, Some(SLICE));
        Ok(())
    }

    pub(crate) fn net_error(&mut self, msg: String, path: &str) -> R<Value> {
        self.std_throw("cres.net.NetException", &mut [Value::Str(Rc::from(msg.as_str())), Value::Str(Rc::from(path))])
    }

    /// Objekt einer Klasse aus cres.net über ihren Konstruktor mit `args.len()` Parametern
    pub(crate) fn net_object(&mut self, class: &str, args: &mut [Value]) -> R<Value> {
        let full = format!("cres.net.{class}");
        let Some(d) = self.p.std_def(&full) else { return Err(self.internal(format!("{full} is missing"))) };
        let ctor = self.p.defs[d].ctors.iter().find(|c| c.params.len() == args.len()).map(|c| Ctor { ast: c.ast, params: c.params.clone() });
        let o = self.new_object(d, ctor, args)?;
        Ok(Value::Obj(o, Form::Own))
    }

    fn net_bytes(&mut self, bytes: &[u8]) -> Value {
        let v: Vec<Value> = bytes.iter().map(|b| Value::Byte(*b)).collect();
        Value::Obj(self.new_vec(v), Form::Own)
    }

    pub(crate) fn new_net_id(&mut self) -> i64 {
        let st = self.w.st();
        let id = st.next_id;
        st.next_id += 1;
        id
    }

    pub(crate) fn add_conn(&mut self, s: TcpStream, target: String) -> R<Value> {
        self.add_conn_with(s, target, None)
    }

    /// Verbindung eintragen und ein `TcpStream` anlegen; `tls` liegt dann unter ihr.
    pub(crate) fn add_conn_with(&mut self, s: TcpStream, target: String, tls: Option<crate::tls::Session>) -> R<Value> {
        let clones = s.try_clone().and_then(|r| s.try_clone().map(|w| (r, w)));
        let (r, w) = match clones {
            Ok(x) => x,
            Err(e) => return self.net_error(format!("{target}: {e}"), &target),
        };
        let _ = s.set_nodelay(true);
        let id = self.new_net_id();
        let has_tls = tls.is_some();
        self.w.st().net.conns.insert(id, Conn { read: Some(r), write: Some(w), info: s, buf: Vec::new(), eof: false, read_open: true, write_open: true, rlimit: 0, target, tls, pending_out: Vec::new() });
        if has_tls {
            // Daten, die mit dem Ende des Handshakes kamen
            self.tls_decrypt(id, &[])?;
        }
        self.net_object("TcpStream", &mut [Value::I64(id)])
    }

    /// `Sockets.connect`: die Adressen des Namens der Reihe nach (R-13.72)
    fn net_connect(&mut self, host: String, port: i64, nanos: i64) -> R<Value> {
        let target = target_text(&host, port);
        let deadline = if nanos < 0 { None } else { Instant::now().checked_add(Duration::from_nanos(nanos as u64)) };
        let h = host.clone();
        let addrs = self.net_outside(move || (h.as_str(), port as u16).to_socket_addrs().map(|a| a.collect::<Vec<_>>()));
        let addrs = match addrs {
            Ok(a) if !a.is_empty() => a,
            Ok(_) => return self.net_error(format!("{target}: no address"), &target),
            Err(e) => return self.net_error(format!("{target}: {e}"), &target),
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
                Ok(s) => return self.add_conn(s, target),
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
            return Ok(Value::Null);
        }
        let e = last.map(|e| e.to_string()).unwrap_or_else(|| "no address".into());
        self.net_error(format!("{target}: {e}"), &target)
    }

    /// Mehr Bytes in den Puffer der Verbindung lesen. `Ok(false)` nach Ablauf von `deadline`.
    fn conn_fill(&mut self, id: i64, max: usize, deadline: Option<Instant>) -> R<bool> {
        loop {
            let Some(c) = self.w.st().net.conns.get_mut(&id) else { return Ok(true) };
            if c.eof {
                return Ok(true);
            }
            let Some(sock) = c.read.take() else { return Ok(true) };
            let target = c.target.clone();
            let slice = match deadline {
                None => SLICE,
                Some(d) => d.saturating_duration_since(Instant::now()).clamp(Duration::from_millis(1), SLICE),
            };
            let _ = sock.set_read_timeout(Some(slice));
            let mut tmp = vec![0u8; max.clamp(1, 65536)];
            let (sock, got) = self.net_outside(move || {
                let mut s = sock;
                let got = s.read(&mut tmp).map(|n| {
                    tmp.truncate(n);
                    tmp
                });
                (s, got)
            });
            let Some(c) = self.w.st().net.conns.get_mut(&id) else { return Ok(true) };
            c.read = Some(sock);
            match got {
                Ok(b) if b.is_empty() => {
                    c.eof = true;
                    return Ok(true);
                }
                Ok(b) if c.tls.is_some() => {
                    self.tls_decrypt(id, &b)?;
                    return Ok(true);
                }
                Ok(b) => {
                    c.buf.extend_from_slice(&b);
                    return Ok(true);
                }
                Err(e) if e.kind() == ErrorKind::Interrupted => {}
                Err(e) if is_timeout(&e) => {}
                Err(e) if is_reset(&e) => {
                    c.eof = true;
                    return Ok(true);
                }
                Err(e) => {
                    self.net_error(format!("{target}: {e}"), &target)?;
                }
            }
            self.net_cancel_point()?;
            if deadline.is_some_and(|d| Instant::now() >= d) {
                return Ok(false);
            }
        }
    }

    /// Ende des nächsten Wartens: ohne eigene Zeitangabe (`nanos < 0`) die Lesegrenze der
    /// Verbindung, je Warten neu gerechnet (R-13.142)
    fn conn_read_end(&mut self, id: i64, nanos: i64, deadline: Option<Instant>) -> Option<Instant> {
        if nanos >= 0 {
            return deadline;
        }
        let limit = self.w.st().net.conns.get(&id).map(|c| c.rlimit).unwrap_or(0);
        if limit > 0 { Instant::now().checked_add(Duration::from_nanos(limit as u64)) } else { None }
    }

    /// R-13.142: Die Lesegrenze ist abgelaufen. Was schon im Puffer liegt, bleibt.
    fn conn_timeout(&mut self, id: i64) -> R<Value> {
        let target = self.w.st().net.conns.get(&id).map(|c| c.target.clone()).unwrap_or_default();
        self.std_throw("cres.net.TimeoutException", &mut [Value::Str(Rc::from(format!("{target}: no data within the read timeout").as_str())), Value::Str(Rc::from(target.as_str()))])
    }

    fn conn_read(&mut self, id: i64, max: i64, nanos: i64) -> R<Value> {
        let deadline = if nanos < 0 { None } else { Instant::now().checked_add(Duration::from_nanos(nanos as u64)) };
        loop {
            let Some(c) = self.w.st().net.conns.get_mut(&id) else { return Ok(self.net_bytes(&[])) };
            if !c.buf.is_empty() {
                let n = (max as usize).min(c.buf.len());
                let out: Vec<u8> = c.buf.drain(..n).collect();
                return Ok(self.net_bytes(&out));
            }
            if c.eof {
                return Ok(self.net_bytes(&[]));
            }
            let end = self.conn_read_end(id, nanos, deadline);
            if !self.conn_fill(id, max as usize, end)? {
                if nanos < 0 {
                    return self.conn_timeout(id);
                }
                return Ok(Value::Null);
            }
        }
    }

    fn conn_read_line(&mut self, id: i64, nanos: i64) -> R<Value> {
        let deadline = if nanos < 0 { None } else { Instant::now().checked_add(Duration::from_nanos(nanos as u64)) };
        let mut searched = 0;
        loop {
            let Some(c) = self.w.st().net.conns.get_mut(&id) else { return Ok(Value::Null) };
            if let Some(pos) = c.buf[searched..].iter().position(|b| *b == b'\n') {
                let pos = searched + pos;
                let mut line: Vec<u8> = c.buf.drain(..=pos).collect();
                line.pop();
                if line.last() == Some(&b'\r') {
                    line.pop();
                }
                return Ok(Value::Str(Rc::from(lossy(&line).as_str())));
            }
            searched = c.buf.len();
            if c.eof {
                if c.buf.is_empty() {
                    return Ok(Value::Null);
                }
                let rest: Vec<u8> = std::mem::take(&mut c.buf);
                return Ok(Value::Str(Rc::from(lossy(&rest).as_str())));
            }
            let end = self.conn_read_end(id, nanos, deadline);
            if !self.conn_fill(id, 65536, end)? {
                if nanos < 0 {
                    return self.conn_timeout(id);
                }
                return Ok(Value::Null);
            }
        }
    }

    fn conn_read_all(&mut self, id: i64) -> R<Value> {
        loop {
            let Some(c) = self.w.st().net.conns.get_mut(&id) else { return Ok(Value::Str(Rc::from(""))) };
            if c.eof {
                let all: Vec<u8> = std::mem::take(&mut c.buf);
                return Ok(Value::Str(Rc::from(lossy(&all).as_str())));
            }
            let end = self.conn_read_end(id, -1, None);
            if !self.conn_fill(id, 65536, end)? {
                return self.conn_timeout(id);
            }
        }
    }

    /// Schreibt gerade ein anderer Thread an dieselbe Verbindung, kommt dieser danach dran
    /// (R-13.70, R-13.75). Verschlüsselt wird erst dann: Die Gegenseite braucht die Datensätze in
    /// ihrer Reihenfolge.
    fn conn_write(&mut self, id: i64, data: Vec<u8>) -> R<Value> {
        let (c, sock) = loop {
            let Some(c) = self.w.st().net.conns.get_mut(&id).filter(|c| c.write_open) else { return Ok(Value::Bool(false)) };
            if let Some(sock) = c.write.take() {
                break (c, sock);
            }
            self.wait_busy()?;
        };
        let data = if let Some(t) = c.tls.as_mut() {
            let mut out = std::mem::take(&mut c.pending_out);
            match t.encrypt(&data) {
                Ok(b) => out.extend_from_slice(b.as_slice()),
                Err(_) => {
                    c.write = Some(sock);
                    return Ok(Value::Bool(false));
                }
            }
            out
        } else {
            data
        };
        let (sock, ok) = self.net_outside(move || {
            let mut s = sock;
            let ok = s.write_all(&data).and_then(|_| s.flush()).is_ok();
            (s, ok)
        });
        if let Some(c) = self.w.st().net.conns.get_mut(&id) {
            c.write = Some(sock);
        }
        self.w.bump();
        self.net_cancel_point()?;
        Ok(Value::Bool(ok))
    }

    fn conn_close_end(&mut self, id: i64, writer: bool) {
        let nets = &mut self.w.st().net;
        let Some(c) = nets.conns.get_mut(&id) else { return };
        if writer {
            if c.write_open {
                // R-13.84: wer zuletzt das Schreibende schließt, meldet das Ende verschlüsselt
                if !c.read_open {
                    if let Some(t) = c.tls.as_mut() {
                        let mut out = std::mem::take(&mut c.pending_out);
                        out.extend_from_slice(&t.close());
                        let _ = c.info.set_write_timeout(Some(Duration::from_millis(200)));
                        let _ = c.info.write_all(&out);
                    }
                }
                c.write_open = false;
                let _ = c.info.shutdown(Shutdown::Write);
            }
        } else {
            c.read_open = false;
        }
        if !c.read_open && !c.write_open {
            nets.conns.remove(&id);
        }
    }

    fn net_accept(&mut self, id: i64, nanos: i64) -> R<Value> {
        let deadline = if nanos < 0 { None } else { Instant::now().checked_add(Duration::from_nanos(nanos as u64)) };
        match self.accept_raw(id, deadline)? {
            Some((s, peer)) => self.add_conn(s, peer),
            None => Ok(Value::Null),
        }
    }

    /// Nächste Verbindung eines Listeners; `None` nach Ablauf von `deadline`
    pub(crate) fn accept_raw(&mut self, id: i64, deadline: Option<Instant>) -> R<Option<(TcpStream, String)>> {
        loop {
            let Some((slot, target)) = self.w.st().net.listeners.get_mut(&id) else { return Ok(None) };
            let target = target.clone();
            let Some(l) = slot.take() else { return Ok(None) };
            let _ = l.set_nonblocking(true);
            let (l, got) = self.net_outside(move || {
                let mut wait = Duration::from_micros(200);
                let started = Instant::now();
                loop {
                    match l.accept() {
                        Err(e) if is_timeout(&e) || e.kind() == ErrorKind::Interrupted => {
                            if started.elapsed() >= SLICE || deadline.is_some_and(|d| Instant::now() >= d) {
                                return (l, Err(e));
                            }
                            std::thread::sleep(wait);
                            wait = (wait * 2).min(Duration::from_millis(5));
                        }
                        r => return (l, r),
                    }
                }
            });
            if let Some((slot, _)) = self.w.st().net.listeners.get_mut(&id) {
                *slot = Some(l);
            }
            match got {
                Ok((s, _)) => {
                    let _ = s.set_nonblocking(false);
                    let peer = s.peer_addr().map(|a| addr_text(&a)).unwrap_or(target);
                    return Ok(Some((s, peer)));
                }
                Err(e) if is_timeout(&e) || e.kind() == ErrorKind::Interrupted || is_reset(&e) => {}
                Err(e) => {
                    self.net_error(format!("{target}: {e}"), &target)?;
                }
            }
            self.net_cancel_point()?;
            if deadline.is_some_and(|d| Instant::now() >= d) {
                return Ok(None);
            }
        }
    }

    fn net_receive(&mut self, id: i64, nanos: i64) -> R<Value> {
        let deadline = if nanos < 0 { None } else { Instant::now().checked_add(Duration::from_nanos(nanos as u64)) };
        loop {
            let Some(u) = self.w.st().net.udps.get_mut(&id) else { return Ok(Value::Null) };
            let target = u.target.clone();
            let Some(sock) = u.sock.take() else { return Ok(Value::Null) };
            let slice = match deadline {
                None => SLICE,
                Some(d) => d.saturating_duration_since(Instant::now()).clamp(Duration::from_millis(1), SLICE),
            };
            let _ = sock.set_read_timeout(Some(slice));
            let (sock, got) = self.net_outside(move || {
                let mut buf = vec![0u8; 65536];
                let got = sock.recv_from(&mut buf).map(|(n, a)| {
                    buf.truncate(n);
                    (buf, a)
                });
                (sock, got)
            });
            let Some(u) = self.w.st().net.udps.get_mut(&id) else { return Ok(Value::Null) };
            u.sock = Some(sock);
            match got {
                Ok((data, from)) => {
                    u.sender = addr_text(&from);
                    return Ok(self.net_bytes(&data));
                }
                // ein früheres Datagramm kam nicht an (Windows meldet das hier); weiter warten
                Err(e) if is_timeout(&e) || is_reset(&e) || e.kind() == ErrorKind::Interrupted => {}
                Err(e) => return self.net_error(format!("{target}: {e}"), &target),
            }
            self.net_cancel_point()?;
            if deadline.is_some_and(|d| Instant::now() >= d) {
                return Ok(Value::Null);
            }
        }
    }

    pub(crate) fn native_net(&mut self, name: &str, args: &mut [Value]) -> R<Value> {
        let text = |i: usize| args.get(i).map(to_text).unwrap_or_default();
        let int = |i: usize| args.get(i).and_then(Value::as_i128).unwrap_or(0) as i64;
        let flag = |i: usize| matches!(args.get(i), Some(Value::Bool(true)));
        match name {
            "resolve" => {
                let host = text(0);
                let h = host.clone();
                let r = self.net_outside(move || (h.as_str(), 0u16).to_socket_addrs().map(|a| a.collect::<Vec<_>>()));
                match r {
                    Ok(addrs) => {
                        let mut seen: Vec<String> = Vec::new();
                        for a in addrs {
                            let ip = match a.ip() {
                                IpAddr::V4(v) => v.to_string(),
                                IpAddr::V6(v) => v.to_string(),
                            };
                            if !seen.contains(&ip) {
                                seen.push(ip);
                            }
                        }
                        let v: Vec<Value> = seen.into_iter().map(|s| Value::Str(Rc::from(s.as_str()))).collect();
                        Ok(Value::Obj(self.new_vec(v), Form::Own))
                    }
                    Err(e) => self.net_error(format!("{host}: {e}"), &host),
                }
            }
            "connect" => self.net_connect(text(0), int(1), int(2)),
            "listen" => {
                let host = text(0);
                let port = int(1);
                let target = target_text(&host, port);
                let h = host.clone();
                match self.net_outside(move || TcpListener::bind((h.as_str(), port as u16))) {
                    Ok(l) => {
                        let id = self.new_net_id();
                        self.w.st().net.listeners.insert(id, (Some(l), target));
                        self.net_object("TcpListener", &mut [Value::I64(id)])
                    }
                    Err(e) => self.net_error(format!("{target}: {e}"), &target),
                }
            }
            "accept" => self.net_accept(int(0), int(1)),
            "reader" => self.net_object("TcpReader", &mut [Value::I64(int(0))]),
            "writer" => self.net_object("TcpWriter", &mut [Value::I64(int(0)), Value::Bool(flag(1))]),
            "address" => {
                let id = int(0);
                let peer = flag(1);
                let nets = &self.w.st().net;
                let r = if let Some(c) = nets.conns.get(&id) {
                    Some((if peer { c.info.peer_addr() } else { c.info.local_addr() }, c.target.clone()))
                } else if let Some((Some(l), t)) = nets.listeners.get(&id) {
                    Some((l.local_addr(), t.clone()))
                } else {
                    nets.udps.get(&id).map(|u| (u.info.local_addr(), u.target.clone()))
                };
                match r {
                    Some((Ok(a), _)) => Ok(Value::Str(Rc::from(addr_text(&a).as_str()))),
                    Some((Err(e), t)) => self.net_error(format!("{t}: {e}"), &t),
                    None => Err(self.internal("Socket is missing")),
                }
            }
            "setReadLimit" => {
                let limit = int(1).max(0);
                let Some(c) = self.w.st().net.conns.get_mut(&int(0)) else { return Err(self.internal("Socket is missing")) };
                c.rlimit = limit;
                Ok(Value::Void)
            }
            "readLimit" => {
                let limit = self.w.st().net.conns.get(&int(0)).map(|c| c.rlimit).unwrap_or(0);
                Ok(Value::I64(limit))
            }
            "read" => self.conn_read(int(0), int(1), int(2)),
            "readLine" => self.conn_read_line(int(0), int(1)),
            "readAll" => self.conn_read_all(int(0)),
            "atEnd" => {
                let end = self.w.st().net.conns.get(&int(0)).is_none_or(|c| c.eof && c.buf.is_empty());
                Ok(Value::Bool(end))
            }
            "target" => {
                let target = self.w.st().net.conns.get(&int(0)).map(|c| c.target.clone()).unwrap_or_default();
                Ok(Value::Str(Rc::from(target.as_str())))
            }
            "write" => {
                let data = args.get(1).map(crate::stdlib::file_data).unwrap_or_default();
                self.conn_write(int(0), data)
            }
            "writeText" => {
                let data = text(1).into_bytes();
                self.conn_write(int(0), data)
            }
            "closeEnd" => {
                self.conn_close_end(int(0), flag(1));
                Ok(Value::Void)
            }
            "bindUdp" => {
                let host = text(0);
                let port = int(1);
                let target = target_text(&host, port);
                let h = host.clone();
                let r = self.net_outside(move || UdpSocket::bind((h.as_str(), port as u16)).and_then(|s| s.try_clone().map(|c| (s, c))));
                match r {
                    Ok((s, info)) => {
                        let id = self.new_net_id();
                        self.w.st().net.udps.insert(id, Udp { sock: Some(s), info, sender: String::new(), target });
                        self.net_object("UdpSocket", &mut [Value::I64(id)])
                    }
                    Err(e) => self.net_error(format!("{target}: {e}"), &target),
                }
            }
            "sendTo" => {
                let id = int(0);
                let ip = text(1);
                let port = int(2);
                let data = args.get(3).map(crate::stdlib::file_data).unwrap_or_default();
                let target = target_text(&ip, port);
                let Some(u) = self.w.st().net.udps.get(&id) else { return Err(self.internal("Socket is missing")) };
                let addr: Result<IpAddr, _> = ip.parse();
                let r = match addr {
                    Ok(a) => u.info.send_to(&data, SocketAddr::new(a, port as u16)).map(|_| ()),
                    Err(_) => Err(std::io::Error::new(ErrorKind::InvalidInput, "no address")),
                };
                match r {
                    Ok(()) => Ok(Value::Void),
                    Err(e) => self.net_error(format!("{target}: {e}"), &target),
                }
            }
            "receive" => self.net_receive(int(0), int(1)),
            "sender" => {
                let s = self.w.st().net.udps.get(&int(0)).map(|u| u.sender.clone()).unwrap_or_default();
                Ok(Value::Str(Rc::from(s.as_str())))
            }
            "close" => {
                let id = int(0);
                let nets = &mut self.w.st().net;
                nets.listeners.remove(&id);
                nets.acceptors.remove(&id);
                nets.udps.remove(&id);
                Ok(Value::Void)
            }
            _ => Err(self.internal(format!("cres.net.Sockets.{name}"))),
        }
    }
}
