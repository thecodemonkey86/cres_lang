//! TLS-Sitzungen über `native-tls` (OpenSSL unter Linux) auf einem Strom im Speicher (`MemIo`)

use super::pem_blocks;
use native_tls::{Certificate, HandshakeError, Identity, MidHandshakeTlsStream, Protocol, TlsAcceptor, TlsConnector, TlsStream};
use std::io::{ErrorKind, Read, Write};

/// Strom im Speicher unter der Verschlüsselung
#[derive(Default)]
struct MemIo {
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

pub(crate) struct Acceptor(TlsAcceptor);

impl Acceptor {
    /// Das erste Zertifikat ist das eigene, die übrigen sind seine Kette (R-13.81).
    pub(crate) fn new(cert: &str, key: &str) -> Result<Acceptor, String> {
        let key = pem_blocks(key, "PRIVATE KEY").into_iter().next().ok_or("invalid private key")?;
        let identity = Identity::from_pkcs8(pem_blocks(cert, "CERTIFICATE").concat().as_bytes(), key.as_bytes());
        let a = identity.and_then(|i| TlsAcceptor::builder(i).min_protocol_version(Some(Protocol::Tlsv12)).build()).map_err(|e| e.to_string())?;
        let a = Acceptor(a);
        if a.works() { Ok(a) } else { Err("private key does not match the certificate".into()) }
    }

    /// Passt der Schlüssel zum Zertifikat? Ein Handshake im Speicher gegen sich selbst
    fn works(&self) -> bool {
        let connector = TlsConnector::builder().danger_accept_invalid_certs(true).danger_accept_invalid_hostnames(true).build();
        let (Ok(connector), Ok(mut server)) = (connector, Link::server(self)) else { return false };
        let Ok(mut client) = Link::open(&connector, "localhost") else { return false };
        let (mut to_server, mut to_client) = (Vec::new(), Vec::new());
        let (mut c, mut s) = (client.step(&[], &mut to_server), Ok(false));
        for _ in 0..50 {
            if !to_server.is_empty() && s == Ok(false) {
                s = server.step(&std::mem::take(&mut to_server), &mut to_client);
            }
            if !to_client.is_empty() && c == Ok(false) {
                c = client.step(&std::mem::take(&mut to_client), &mut to_server);
            }
            if c.is_err() || s.is_err() || (c == Ok(true) && s == Ok(true)) {
                break;
            }
        }
        c == Ok(true) && s == Ok(true)
    }
}

enum State {
    Shaking(MidHandshakeTlsStream<MemIo>),
    Open(TlsStream<MemIo>),
    Gone,
}

pub(crate) struct Link(State);

impl Link {
    pub(crate) fn client(host: &str, trusted: &str) -> Result<Link, String> {
        let mut b = TlsConnector::builder();
        b.min_protocol_version(Some(Protocol::Tlsv12));
        for pem in pem_blocks(trusted, "CERTIFICATE") {
            b.add_root_certificate(Certificate::from_pem(pem.as_bytes()).map_err(|e| format!("invalid certificate: {e}"))?);
        }
        Link::open(&b.build().map_err(|e| e.to_string())?, host)
    }

    fn open(connector: &TlsConnector, host: &str) -> Result<Link, String> {
        Link::state(connector.connect(host, MemIo::default()))
    }

    pub(crate) fn server(a: &Acceptor) -> Result<Link, String> {
        Link::state(a.0.accept(MemIo::default()))
    }

    fn state(r: Result<TlsStream<MemIo>, HandshakeError<MemIo>>) -> Result<Link, String> {
        match r {
            Ok(t) => Ok(Link(State::Open(t))),
            Err(HandshakeError::WouldBlock(m)) => Ok(Link(State::Shaking(m))),
            Err(HandshakeError::Failure(e)) => Err(e.to_string()),
        }
    }

    /// OpenSSL nennt die Version hier nicht; Bytes, die vor einem Abbruch ankamen, liest die
    /// Gegenseite unter Linux trotzdem.
    pub(crate) fn late(&self) -> bool {
        false
    }

    pub(crate) fn step(&mut self, raw: &[u8], out: &mut Vec<u8>) -> Result<bool, String> {
        if let State::Shaking(mut m) = std::mem::replace(&mut self.0, State::Gone) {
            m.get_mut().inp.extend_from_slice(raw);
            // die ersten Bytes des Clients liegen schon bereit
            out.append(&mut m.get_mut().out);
            *self = Link::state(m.handshake())?;
        }
        match &mut self.0 {
            State::Shaking(m) => {
                out.append(&mut m.get_mut().out);
                Ok(false)
            }
            State::Open(t) => {
                out.append(&mut t.get_mut().out);
                Ok(true)
            }
            State::Gone => Err("TLS handshake failed".into()),
        }
    }

    pub(crate) fn decrypt(&mut self, raw: &[u8], plain: &mut Vec<u8>, out: &mut Vec<u8>) -> Result<bool, String> {
        let State::Open(t) = &mut self.0 else { return Ok(false) };
        t.get_mut().inp.extend_from_slice(raw);
        let mut tmp = vec![0u8; 16384];
        let r = loop {
            match t.read(&mut tmp) {
                Ok(0) => break Ok(true),
                Ok(n) => plain.extend_from_slice(&tmp[..n]),
                Err(e) if e.kind() == ErrorKind::WouldBlock => break Ok(false),
                Err(e) if e.kind() == ErrorKind::UnexpectedEof || crate::net::is_reset(&e) => break Ok(true),
                Err(e) => break Err(e.to_string()),
            }
        };
        out.append(&mut t.get_mut().out);
        r
    }

    pub(crate) fn encrypt(&mut self, data: &[u8], out: &mut Vec<u8>) -> Result<(), String> {
        let State::Open(t) = &mut self.0 else { return Err("no session".into()) };
        t.write_all(data).map_err(|e| e.to_string())?;
        out.append(&mut t.get_mut().out);
        Ok(())
    }

    /// close_notify für die Gegenseite; lesen lässt sich danach weiter.
    pub(crate) fn close(&mut self, out: &mut Vec<u8>) {
        if let State::Open(t) = &mut self.0 {
            let _ = t.shutdown();
            out.append(&mut t.get_mut().out);
        }
    }
}
