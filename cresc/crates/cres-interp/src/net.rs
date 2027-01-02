//! cres.net: TCP, UDP und Namensauflösung (Standardbibliothek, Abschnitt 25).
//!
//! Die eingebaute Klasse `Sockets` legt die Objekte `TcpStream`, `TcpReader`, `TcpWriter`,
//! `TcpListener` und `UdpSocket` an; ihr Feld `id` ist die Nummer eines Eintrags in `State::net`.
//! Alle Sockets sind nicht blockierend. Gewartet wird in Stücken von höchstens 20 ms ohne die
//! Sperre der `World`; vor und nach jedem liegt eine Abbruchstelle. Wer hier wartet, zählt nicht zu
//! einer Verklemmung (R-13.79). Ein Lese- oder Schreibvorgang gehört ganz einem Thread (R-13.79):
//! Er hält so lange das Recht `reading` oder `writing` des Eintrags (`net_take`, `net_give`).

use super::*;
use crate::poll::{self, Raw};
use crate::tls::{Acceptor, Half, Link};
use std::collections::HashMap;
use std::io::{ErrorKind, Read, Write};
use std::net::{IpAddr, Shutdown, SocketAddr, TcpListener, TcpStream, ToSocketAddrs, UdpSocket};
use std::sync::Arc;
use std::sync::mpsc::RecvTimeoutError;
use std::time::{Duration, Instant};

pub(crate) struct Conn {
    pub(crate) sock: Arc<TcpStream>,
    /// Adresse der Gegenseite (R-13.72); gemerkt, weil das System sie nach einem Abbruch nicht mehr nennt
    peer: String,
    /// gelesen, aber noch nicht abgeholt: ab `pos`
    pub(crate) buf: Vec<u8>,
    pos: usize,
    pub(crate) eof: bool,
    /// Fehler der Sitzung, den das nächste Lesen wirft
    pub(crate) fail: Option<String>,
    read_open: bool,
    pub(crate) write_open: bool,
    /// Lesegrenze in Nanosekunden, 0 ohne (R-13.142)
    rlimit: i64,
    pub(crate) target: String,
    /// Sitzung einer TLS-Verbindung (Standardbibliothek, Abschnitt 26)
    pub(crate) tls: Option<Link>,
    /// noch zu senden
    pub(crate) out: Vec<u8>,
    /// vergebene Rechte
    reading: bool,
    pub(crate) writing: bool,
    /// das Ende ist gesehen und nichts übrig (`atEnd`)
    ended: bool,
}

pub(crate) struct Listener {
    pub(crate) sock: Arc<TcpListener>,
    pub(crate) target: String,
    /// Listener mit TLS (Abschnitt 26): die Serverseite und die Verbindungen, deren Handshake läuft
    pub(crate) tls: Option<Acceptor>,
    pub(crate) half: Vec<Half>,
    accepting: bool,
}

struct Udp {
    sock: Arc<UdpSocket>,
    target: String,
}

#[derive(Default)]
pub(crate) struct Nets {
    pub(crate) conns: HashMap<i64, Conn>,
    pub(crate) listeners: HashMap<i64, Listener>,
    udps: HashMap<i64, Udp>,
    /// Threads, die auf ein Recht warten
    waiting: usize,
}

/// Recht auf das Lesen oder Schreiben einer Verbindung oder auf das Annehmen über TLS
#[derive(Clone, Copy)]
pub(crate) enum Right {
    Read(i64),
    Write(i64),
    Accept(i64),
}

impl Nets {
    fn right(&mut self, r: Right) -> Option<&mut bool> {
        match r {
            Right::Read(id) => self.conns.get_mut(&id).map(|c| &mut c.reading),
            Right::Write(id) => self.conns.get_mut(&id).map(|c| &mut c.writing),
            Right::Accept(id) => self.listeners.get_mut(&id).map(|l| &mut l.accepting),
        }
    }
}

#[derive(Clone, Copy)]
enum What {
    Bytes(usize),
    Line,
    All,
}

/// Ergebnis eines Sendens: alles, die Verbindung ist zu Ende, oder ein Rest bleibt liegen
#[derive(PartialEq)]
pub(crate) enum Sent {
    All,
    Gone,
    Rest,
}

/// längstes Stück, das ein Thread am Stück wartet, bevor er prüft, ob er abgebrochen wird
pub(crate) const SLICE: Duration = Duration::from_millis(20);
/// So lange wartet das Schließen einer Verbindung höchstens (R-13.74), ...
pub(crate) const LINGER: Duration = Duration::from_secs(1);
/// ... und so lange, wenn nichts mehr kommt.
const LINGER_IDLE: Duration = Duration::from_millis(200);

/// Ende einer Zeitgrenze; `nanos < 0`: ohne Grenze
pub(crate) fn deadline(nanos: i64) -> Option<Instant> {
    if nanos < 0 { None } else { Instant::now().checked_add(Duration::from_nanos(nanos as u64)) }
}

/// Wie lange das nächste Stück eines Wartens bis `end` dauert; 0 nach `end`
pub(crate) fn slice(end: Option<Instant>) -> Duration {
    end.map_or(SLICE, |t| t.saturating_duration_since(Instant::now()).min(SLICE))
}

fn addr_text(a: &SocketAddr) -> String {
    match a {
        SocketAddr::V4(v) => format!("{}:{}", v.ip(), v.port()),
        SocketAddr::V6(v) => format!("[{}]:{}", v.ip(), v.port()),
    }
}

pub(crate) fn target_text(host: &str, port: i64) -> String {
    if host.contains(':') { format!("[{host}]:{port}") } else { format!("{host}:{port}") }
}

/// Text aus Bytes; ungültige Folgen werden U+FFFD (R-13.76)
fn text_value(bytes: &[u8]) -> Value {
    Value::Str(Rc::from(&*String::from_utf8_lossy(bytes)))
}

/// Abbruch der Verbindung durch die Gegenseite gilt beim Lesen als Ende (R-13.76)
pub(crate) fn is_reset(e: &std::io::Error) -> bool {
    matches!(e.kind(), ErrorKind::ConnectionReset | ErrorKind::ConnectionAborted | ErrorKind::BrokenPipe)
}

/// Der Socket hat gerade nichts oder keinen Platz
pub(crate) fn is_again(e: &std::io::Error) -> bool {
    matches!(e.kind(), ErrorKind::WouldBlock | ErrorKind::Interrupted)
}

impl Interp {
    pub(crate) fn net_error(&mut self, msg: String, path: &str) -> R<Value> {
        self.std_throw("cres.net.NetException", &mut [Value::Str(Rc::from(msg.as_str())), Value::Str(Rc::from(path))])
    }

    /// Objekt einer Klasse der Standardbibliothek über ihren Konstruktor mit `args.len()` Parametern
    pub(crate) fn net_object(&mut self, full: &str, args: &mut [Value]) -> R<Value> {
        let Some(d) = self.p.std_def(full) else { return Err(self.internal(format!("{full} is missing"))) };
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

    pub(crate) fn conn(&self, id: i64) -> R<&'static mut Conn> {
        self.w.st().net.conns.get_mut(&id).ok_or_else(|| self.internal("Socket is missing"))
    }

    /// Verbindung eintragen und ein `TcpStream` anlegen; `tls` liegt dann unter ihr.
    pub(crate) fn add_conn(&mut self, sock: TcpStream, target: String, peer: String, tls: Option<Link>) -> R<Value> {
        let _ = sock.set_nodelay(true);
        let id = self.new_net_id();
        let c = Conn {
            sock: Arc::new(sock), peer, buf: Vec::new(), pos: 0, eof: false, fail: None, read_open: true, write_open: true, rlimit: 0, target, tls,
            out: Vec::new(), reading: false, writing: false, ended: false,
        };
        self.w.st().net.conns.insert(id, c);
        // Daten, die mit dem Ende des Handshakes kamen
        self.tls_feed(id, &[])?;
        self.net_object("cres.net.TcpStream", &mut [Value::I64(id)])
    }

    /// Wartet, bis der Socket bereit ist (`true`) oder `end` erreicht; Abbruchstelle vor und nach
    /// jedem Stück, denn ein Abbruch geht dem Ergebnis vor (R-16.6)
    pub(crate) fn net_wait(&mut self, sock: Raw, write: bool, end: Option<Instant>) -> R<bool> {
        let (mut first, mut ready) = (true, false);
        loop {
            self.cancel_point()?;
            let rest = slice(end);
            if ready || (rest.is_zero() && !first) {
                return Ok(ready);
            }
            ready = self.outside(|| poll::wait(&[(sock, write)], rest));
            first = false;
        }
    }

    /// Nimmt ein Recht. Wer wartet, achtet auf seine Zeitgrenze und den Abbruch; `false` nach Ablauf von `end`.
    pub(crate) fn net_take(&mut self, right: Right, end: Option<Instant>) -> R<bool> {
        loop {
            let w = self.w;
            let nets = &mut w.st().net;
            let Some(held) = nets.right(right) else { return Err(self.internal("Socket is missing")) };
            if !std::mem::replace(held, true) {
                return Ok(true);
            }
            let rest = slice(end);
            if rest.is_zero() {
                return Ok(false);
            }
            nets.waiting += 1;
            w.wait_change(w.generation(), Some(rest));
            w.st().net.waiting -= 1;
            self.cancel_point()?;
        }
    }

    pub(crate) fn net_give(&mut self, right: Right) {
        let nets = &mut self.w.st().net;
        if let Some(held) = nets.right(right) {
            *held = false;
        }
        if let Right::Read(id) = right {
            if let Some(c) = nets.conns.get_mut(&id) {
                c.ended = c.eof && c.pos == c.buf.len();
            }
        }
        if nets.waiting > 0 {
            self.w.bump();
        }
    }

    /// Was kein Rechnername ist, scheitert hier und nicht je nach System anders (R-13.71): Einen
    /// leeren Namen und eine Adresse in eckigen Klammern nimmt Windows an, Linux nicht. Ohne `port`
    /// steht der Name allein (`Dns::resolve`).
    pub(crate) fn net_host_check(&mut self, host: &str, port: Option<i64>) -> R<()> {
        let why = if host.contains('\0') {
            "the host name contains a NUL character"
        } else if host.is_empty() {
            "the host name is empty"
        } else if host.starts_with('[') {
            "a host name has no brackets"
        } else {
            return Ok(());
        };
        let target = port.map_or_else(|| host.to_string(), |p| target_text(host, p));
        self.net_error(format!("{target}: {why}"), &target).map(|_| ())
    }

    /// Baut eine Verbindung auf. Das lässt sich nicht unterbrechen; mit mehreren Threads tut es
    /// deshalb ein eigener Thread des Systems, und dieser bleibt abbrechbar (R-13.79).
    fn connect_one(&mut self, a: SocketAddr, limit: Option<Duration>) -> R<std::io::Result<TcpStream>> {
        if !self.w.is_active() {
            return Ok(crate::loopback::connect(a, limit));
        }
        let (tx, rx) = std::sync::mpsc::channel();
        std::thread::spawn(move || drop(tx.send(crate::loopback::connect(a, limit))));
        loop {
            let got = self.outside(|| rx.recv_timeout(SLICE));
            self.cancel_point()?;
            match got {
                Ok(r) => return Ok(r),
                Err(RecvTimeoutError::Timeout) => {}
                Err(RecvTimeoutError::Disconnected) => return Ok(Err(ErrorKind::NotConnected.into())),
            }
        }
    }

    /// Verbindung bis `end`, die Adressen des Namens der Reihe nach (R-13.72), mit der Adresse der
    /// Gegenseite; `None` nach Ablauf
    pub(crate) fn tcp_connect(&mut self, host: &str, port: i64, end: Option<Instant>) -> R<Option<(TcpStream, String)>> {
        let target = target_text(host, port);
        let addrs = self.outside(|| (host, port as u16).to_socket_addrs().map(|a| a.collect::<Vec<_>>()));
        let addrs = match addrs {
            Ok(a) => a,
            Err(e) => return self.net_error(format!("{target}: {e}"), &target).map(|_| None),
        };
        let mut last = "no address".to_string();
        for a in addrs {
            let rest = end.map(|t| t.saturating_duration_since(Instant::now()).max(Duration::from_millis(1)));
            match self.connect_one(a, rest)?.and_then(|s| s.set_nonblocking(true).map(|()| s)) {
                Ok(s) => return Ok(Some((s, addr_text(&a)))),
                Err(e) => {
                    if end.is_some_and(|t| Instant::now() >= t) && matches!(e.kind(), ErrorKind::TimedOut | ErrorKind::WouldBlock) {
                        return Ok(None);
                    }
                    last = e.to_string();
                }
            }
        }
        self.net_error(format!("{target}: {last}"), &target).map(|_| None)
    }

    /// Mehr Bytes in den Puffer der Verbindung lesen, mit dem Recht zu lesen; `false` nach Ablauf von
    /// `end`. Kommt nichts Lesbares hinzu (angefangener Datensatz, Ende), ruft der Aufrufer erneut.
    fn conn_fill(&mut self, id: i64, want: usize, end: Option<Instant>) -> R<bool> {
        let mut raw = vec![0u8; want.clamp(1, 65536)];
        loop {
            self.cancel_point()?;
            let c = self.conn(id)?;
            if let Some(e) = c.fail.take() {
                c.eof = true;
                let target = c.target.clone();
                self.tls_error(format!("{target}: {e}"), &target)?;
            }
            if c.eof {
                return Ok(true);
            }
            match (&*c.sock).read(&mut raw) {
                Ok(0) => {
                    c.eof = true;
                    return Ok(true);
                }
                Ok(n) => {
                    c.buf.drain(..c.pos);
                    c.pos = 0;
                    if c.tls.is_some() {
                        self.tls_feed(id, &raw[..n])?;
                    } else {
                        c.buf.extend_from_slice(&raw[..n]);
                    }
                    return Ok(true);
                }
                Err(e) if is_again(&e) => {}
                // Ein Ende ohne close_notify gilt ebenfalls als Ende (R-13.84)
                Err(e) if is_reset(&e) => {
                    c.eof = true;
                    return Ok(true);
                }
                Err(e) => {
                    let target = c.target.clone();
                    self.net_error(format!("{target}: {e}"), &target)?;
                }
            }
            let sock = poll::raw(&*c.sock);
            if !self.net_wait(sock, false, end)? {
                return Ok(false);
            }
        }
    }

    /// Ein Lesevorgang; `null` nach Ablauf seiner Zeitgrenze
    fn conn_read(&mut self, id: i64, what: What, nanos: i64) -> R<Value> {
        let end = deadline(nanos);
        if !self.net_take(Right::Read(id), end)? {
            return Ok(Value::Null);
        }
        let r = self.conn_read_held(id, what, nanos, end);
        self.net_give(Right::Read(id));
        r
    }

    fn conn_read_held(&mut self, id: i64, what: What, nanos: i64, end: Option<Instant>) -> R<Value> {
        let mut searched = 0;
        loop {
            let c = self.conn(id)?;
            let data = &c.buf[c.pos..];
            // so viele Bytes gehören zum Ergebnis, so viele davon fallen am Ende weg
            let found = match what {
                What::Bytes(max) if !data.is_empty() || c.eof => Some((data.len().min(max), 0)),
                What::Line => match data[searched..].iter().position(|b| *b == b'\n') {
                    Some(n) if searched + n > 0 && data[searched + n - 1] == b'\r' => Some((searched + n + 1, 2)),
                    Some(n) => Some((searched + n + 1, 1)),
                    None if c.eof && data.is_empty() => return Ok(Value::Null),
                    None if c.eof => Some((data.len(), 0)),
                    None => None,
                },
                What::All if c.eof => Some((data.len(), 0)),
                _ => None,
            };
            if let Some((n, tail)) = found {
                let got = &data[..n - tail];
                let v = if let What::Bytes(_) = what { self.net_bytes(got) } else { text_value(got) };
                c.pos += n;
                return Ok(v);
            }
            searched = data.len();
            // Ohne eigene Zeitangabe gilt die Lesegrenze der Verbindung, je Warten neu gerechnet (R-13.142)
            let until = if nanos < 0 && c.rlimit > 0 { deadline(c.rlimit) } else { end };
            let target = c.target.clone();
            if !self.conn_fill(id, if let What::Bytes(max) = what { max } else { 65536 }, until)? {
                if nanos >= 0 {
                    return Ok(Value::Null);
                }
                // Was schon im Puffer liegt, bleibt
                return self.std_throw("cres.net.TimeoutException", &mut [Value::Str(Rc::from(format!("{target}: no data within the read timeout").as_str())), Value::Str(Rc::from(target.as_str()))]);
            }
        }
    }

    /// Sendet `out` der Verbindung, mit dem Recht zu schreiben. Ist kein Platz mehr, wartet es bis
    /// `wait`; ohne `wait` gar nicht.
    pub(crate) fn net_flush(&mut self, id: i64, wait: Option<Option<Instant>>) -> R<Sent> {
        let mut sent = 0;
        loop {
            let c = self.conn(id)?;
            if sent == c.out.len() {
                c.out.clear();
                return Ok(Sent::All);
            }
            match (&*c.sock).write(&c.out[sent..]) {
                Ok(n) => {
                    sent += n;
                    continue;
                }
                Err(e) if is_again(&e) => {}
                Err(_) => {
                    c.out.clear();
                    return Ok(Sent::Gone);
                }
            }
            c.out.drain(..sent);
            sent = 0;
            let sock = poll::raw(&*c.sock);
            let Some(end) = wait else { return Ok(Sent::Rest) };
            if !self.net_wait(sock, true, end)? {
                return Ok(Sent::Rest);
            }
        }
    }

    /// Ein Schreibvorgang; `false`, wenn die Schreibrichtung zu Ende ist (R-13.75)
    fn conn_write(&mut self, id: i64, data: Vec<u8>) -> R<Value> {
        if !self.net_take(Right::Write(id), None)? {
            return Ok(Value::Bool(false));
        }
        let r = self.conn_write_held(id, &data);
        self.net_give(Right::Write(id));
        // Was der Lesende inzwischen zu senden bekam, durfte er nicht selbst senden
        self.tls_push(id)?;
        r.map(Value::Bool)
    }

    fn conn_write_held(&mut self, id: i64, data: &[u8]) -> R<bool> {
        if !self.conn(id)?.write_open {
            return Ok(false);
        }
        for part in data.chunks(65536) {
            let c = self.conn(id)?;
            match c.tls.as_mut() {
                Some(t) => {
                    if t.encrypt(part, &mut c.out).is_err() {
                        return Ok(false);
                    }
                }
                None => c.out.extend_from_slice(part),
            }
            if self.net_flush(id, Some(None))? != Sent::All {
                return Ok(false);
            }
        }
        Ok(true)
    }

    /// Schließt ein Ende; mit dem zweiten die Verbindung (R-13.74)
    fn conn_close_end(&mut self, id: i64, writer: bool) -> R<()> {
        let mut r = Ok(());
        let c = self.conn(id)?;
        if !writer {
            c.read_open = false;
        } else if c.write_open {
            // R-13.84: das Ende zuerst verschlüsselt melden
            if let Some(t) = c.tls.as_mut() {
                t.close(&mut c.out);
                let wait = if self.w.cancelled() { None } else { Some(Instant::now().checked_add(LINGER)) };
                r = self.net_flush(id, wait).map(|_| ());
            }
            c.write_open = false;
            let _ = c.sock.shutdown(Shutdown::Write);
        }
        if !c.read_open && !c.write_open {
            if let Some(c) = self.w.st().net.conns.remove(&id) {
                self.net_finish(&c.sock, LINGER, c.tls.is_some_and(|t| t.late()));
            }
        }
        r
    }

    /// Beendet die Schreibrichtung und verwirft, was ungelesen im Socket liegt (R-13.74). Sonst
    /// schickte das System beim Schließen ein RST, und die Gegenseite verlöre Bytes, die sie noch
    /// nicht abgeholt hat. War etwas da oder ist mehr zu erwarten (`more`), wartet es, bis die
    /// Gegenseite schließt oder schweigt, höchstens `limit`; bricht das Programm ab, gar nicht.
    pub(crate) fn net_finish(&mut self, s: &TcpStream, limit: Duration, more: bool) {
        let mut junk = [0u8; 16384];
        let mut until: Option<(Instant, Instant)> = None;
        let _ = s.shutdown(Shutdown::Write);
        loop {
            let mut s = s;
            let quiet = match s.read(&mut junk) {
                Ok(0) => return,
                Ok(_) => false,
                Err(e) if is_again(&e) => true,
                Err(_) => return,
            };
            if quiet && until.is_none() && !more {
                return;
            }
            let now = Instant::now();
            let (end, idle) = until.get_or_insert((now + limit, now + LINGER_IDLE));
            if !quiet {
                *idle = now + LINGER_IDLE;
            }
            if now >= *end || now >= *idle || self.w.cancelled() {
                return;
            }
            if quiet {
                let sock = poll::raw(s);
                self.outside(|| poll::wait(&[(sock, false)], SLICE));
            }
        }
    }

    /// Nimmt eine wartende Verbindung an, ohne zu warten, mit der Adresse der Gegenseite
    pub(crate) fn net_accept_now(&mut self, l: &TcpListener, target: &str) -> R<Option<(TcpStream, String)>> {
        loop {
            match l.accept().and_then(|(s, a)| s.set_nonblocking(true).map(|()| (s, a))) {
                Ok((s, a)) => return Ok(Some((s, addr_text(&a)))),
                Err(e) if e.kind() == ErrorKind::WouldBlock => return Ok(None),
                // die Gegenseite hat schon aufgegeben
                Err(e) if e.kind() == ErrorKind::Interrupted || is_reset(&e) => {}
                Err(e) => return self.net_error(format!("{target}: {e}"), target).map(|_| None),
            }
        }
    }

    /// Warten mehrere Threads, nimmt jeder selbst an; welcher die nächste Verbindung bekommt, ist offen.
    fn net_accept(&mut self, id: i64, nanos: i64) -> R<Value> {
        let end = deadline(nanos);
        let Some(l) = self.w.st().net.listeners.get(&id) else { return Err(self.internal("Socket is missing")) };
        let (l, target) = (l.sock.clone(), l.target.clone());
        loop {
            if let Some((s, peer)) = self.net_accept_now(&l, &target)? {
                return self.add_conn(s, peer.clone(), peer, None);
            }
            if !self.net_wait(poll::raw(&*l), false, end)? {
                return Ok(Value::Null);
            }
        }
    }

    /// `Sockets.listen` und `TlsSockets.listen`: Listener eintragen und sein Objekt anlegen
    pub(crate) fn net_listen(&mut self, host: &str, port: i64, class: &str, tls: Option<Acceptor>) -> R<Value> {
        let target = target_text(host, port);
        match self.outside(|| TcpListener::bind((host, port as u16)).and_then(|l| l.set_nonblocking(true).map(|()| l))) {
            Ok(l) => {
                let id = self.new_net_id();
                self.w.st().net.listeners.insert(id, Listener { sock: Arc::new(l), target, tls, half: Vec::new(), accepting: false });
                self.net_object(class, &mut [Value::I64(id)])
            }
            Err(e) => self.net_error(format!("{target}: {e}"), &target),
        }
    }

    /// Das nächste Datagramm mit seinem Absender als Tupel, `null` nach Ablauf (R-13.77). Empfangen
    /// mehrere Threads, bekommt jeder ein eigenes.
    fn net_receive(&mut self, id: i64, nanos: i64) -> R<Value> {
        let end = deadline(nanos);
        let Some(u) = self.w.st().net.udps.get(&id) else { return Err(self.internal("Socket is missing")) };
        let (sock, target) = (u.sock.clone(), u.target.clone());
        let mut data = vec![0u8; 65536];
        loop {
            match sock.recv_from(&mut data) {
                Ok((n, from)) => {
                    let bytes = self.net_bytes(&data[..n]);
                    return Ok(Value::Tuple(vec![bytes, Value::Str(Rc::from(addr_text(&from).as_str()))]));
                }
                // ein früheres Datagramm kam nicht an (Windows meldet das hier)
                Err(e) if is_reset(&e) => continue,
                Err(e) if is_again(&e) => {}
                Err(e) => return self.net_error(format!("{target}: {e}"), &target),
            }
            if !self.net_wait(poll::raw(&*sock), false, end)? {
                return Ok(Value::Null);
            }
        }
    }

    fn net_send_to(&mut self, id: i64, ip: &str, port: i64, data: &[u8]) -> R<Value> {
        let target = target_text(ip, port);
        let Some(sock) = self.w.st().net.udps.get(&id).map(|u| u.sock.clone()) else { return Err(self.internal("Socket is missing")) };
        let Ok(addr) = ip.parse::<IpAddr>() else { return self.net_error(format!("{target}: no address"), &target) };
        loop {
            match sock.send_to(data, SocketAddr::new(addr, port as u16)) {
                Ok(_) => return Ok(Value::Void),
                Err(e) if is_again(&e) => {
                    self.net_wait(poll::raw(&*sock), true, None)?;
                }
                Err(e) => return self.net_error(format!("{target}: {e}"), &target),
            }
        }
    }

    /// `Dns::resolve`: die Adressen in der Reihenfolge des Systems ohne Doppelte (R-13.71)
    fn net_resolve(&mut self, host: &str) -> R<Value> {
        match self.outside(|| (host, 0u16).to_socket_addrs().map(|a| a.collect::<Vec<_>>())) {
            Ok(addrs) => {
                let mut seen: Vec<String> = Vec::new();
                for a in addrs {
                    let ip = a.ip().to_string();
                    if !seen.contains(&ip) {
                        seen.push(ip);
                    }
                }
                let v: Vec<Value> = seen.into_iter().map(|s| Value::Str(Rc::from(s.as_str()))).collect();
                Ok(Value::Obj(self.new_vec(v), Form::Own))
            }
            Err(e) => self.net_error(format!("{host}: {e}"), host),
        }
    }

    pub(crate) fn native_net(&mut self, name: &str, args: &mut [Value]) -> R<Value> {
        let text = |i: usize| args.get(i).map(to_text).unwrap_or_default();
        let int = |i: usize| args.get(i).and_then(Value::as_i128).unwrap_or(0) as i64;
        let flag = |i: usize| matches!(args.get(i), Some(Value::Bool(true)));
        if matches!(name, "resolve" | "connect" | "listen" | "bindUdp") {
            self.net_host_check(&text(0), (name != "resolve").then(|| int(1)))?;
        }
        match name {
            "resolve" => self.net_resolve(&text(0)),
            "connect" => {
                let host = text(0);
                match self.tcp_connect(&host, int(1), deadline(int(2)))? {
                    Some((s, peer)) => self.add_conn(s, target_text(&host, int(1)), peer, None),
                    None => Ok(Value::Null),
                }
            }
            "listen" => self.net_listen(&text(0), int(1), "cres.net.TcpListener", None),
            "accept" => self.net_accept(int(0), int(1)),
            "reader" => self.net_object("cres.net.TcpReader", &mut [Value::I64(int(0))]),
            "writer" => self.net_object("cres.net.TcpWriter", &mut [Value::I64(int(0)), Value::Bool(flag(1)), Value::Str(Rc::from(text(2).as_str()))]),
            "address" => {
                let id = int(0);
                let nets = &self.w.st().net;
                let (addr, target) = match (nets.conns.get(&id), nets.listeners.get(&id), nets.udps.get(&id)) {
                    (Some(c), _, _) if flag(1) => return Ok(Value::Str(Rc::from(c.peer.as_str()))),
                    (Some(c), _, _) => (c.sock.local_addr(), &c.target),
                    (_, Some(l), _) => (l.sock.local_addr(), &l.target),
                    (_, _, Some(u)) => (u.sock.local_addr(), &u.target),
                    _ => return Err(self.internal("Socket is missing")),
                };
                match addr {
                    Ok(a) => Ok(Value::Str(Rc::from(addr_text(&a).as_str()))),
                    Err(e) => self.net_error(format!("{target}: {e}"), target),
                }
            }
            "setReadLimit" => {
                self.conn(int(0))?.rlimit = int(1).max(0);
                Ok(Value::Void)
            }
            "readLimit" => Ok(Value::I64(self.conn(int(0))?.rlimit)),
            "read" => self.conn_read(int(0), What::Bytes(int(1).max(1) as usize), int(2)),
            "readLine" => self.conn_read(int(0), What::Line, int(1)),
            "readAll" => self.conn_read(int(0), What::All, -1),
            "atEnd" => Ok(Value::Bool(self.w.st().net.conns.get(&int(0)).is_none_or(|c| c.ended))),
            "target" => {
                let target = self.w.st().net.conns.get(&int(0)).map(|c| c.target.clone()).unwrap_or_default();
                Ok(Value::Str(Rc::from(target.as_str())))
            }
            "write" => {
                let data = args.get(1).map(crate::stdlib::file_data).unwrap_or_default();
                self.conn_write(int(0), data)
            }
            "writeText" => self.conn_write(int(0), text(1).into_bytes()),
            "closeEnd" => self.conn_close_end(int(0), flag(1)).map(|()| Value::Void),
            "bindUdp" => {
                let (host, port) = (text(0), int(1));
                let target = target_text(&host, port);
                match self.outside(|| UdpSocket::bind((host.as_str(), port as u16)).and_then(|s| s.set_nonblocking(true).map(|()| s))) {
                    Ok(s) => {
                        let id = self.new_net_id();
                        self.w.st().net.udps.insert(id, Udp { sock: Arc::new(s), target });
                        self.net_object("cres.net.UdpSocket", &mut [Value::I64(id)])
                    }
                    Err(e) => self.net_error(format!("{target}: {e}"), &target),
                }
            }
            "sendTo" => {
                let data = args.get(3).map(crate::stdlib::file_data).unwrap_or_default();
                self.net_send_to(int(0), &text(1), int(2), &data)
            }
            "receive" => self.net_receive(int(0), int(1)),
            "close" => {
                let nets = &mut self.w.st().net;
                nets.udps.remove(&int(0));
                if let Some(l) = nets.listeners.remove(&int(0)) {
                    for h in l.half {
                        self.tls_half_close(h);
                    }
                }
                Ok(Value::Void)
            }
            _ => Err(self.internal(format!("cres.net.Sockets.{name}"))),
        }
    }
}
