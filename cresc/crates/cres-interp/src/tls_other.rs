//! TLS-Sitzungen über OpenSSL auf einem Strom im Speicher (`MemIo`), eingestellt wie in `cres_tls.h`.
//! `native-tls` genügt dafür nicht: Sein Server kann mit OpenSSL kein TLS 1.3 (R-13.82).

use super::pem_blocks;
use openssl::error::ErrorStack;
use openssl::pkey::PKey;
use openssl::ssl::{ErrorCode, Ssl, SslContext, SslMethod, SslOptions, SslStream, SslVerifyMode, SslVersion};
use openssl::x509::{X509VerifyResult, X509};
use std::io::{ErrorKind, Read, Write};
use std::net::IpAddr;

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

fn certificates(pem: &str) -> Result<Vec<X509>, String> {
    let read = |b: String| X509::from_pem(b.as_bytes()).map_err(|e| format!("invalid certificate: {e}"));
    pem_blocks(pem, "CERTIFICATE").into_iter().map(read).collect()
}

pub(crate) struct Acceptor(SslContext);

impl Acceptor {
    /// Das erste Zertifikat ist das eigene, die übrigen sind seine Kette (R-13.81).
    pub(crate) fn new(cert: &str, key: &str) -> Result<Acceptor, String> {
        let mut chain = certificates(cert)?.into_iter();
        let own = chain.next().ok_or("no certificate")?;
        let key = pem_blocks(key, "PRIVATE KEY").into_iter().next().ok_or("invalid private key")?;
        let key = PKey::private_key_from_pem(key.as_bytes()).map_err(|e| format!("invalid private key: {e}"))?;
        let context = || {
            let mut c = SslContext::builder(SslMethod::tls_server())?;
            c.set_min_proto_version(Some(SslVersion::TLS1_2))?;
            // R-13.82: keine neue Aushandlung in TLS 1.2 und keine Sitzungskarten (`Link::late`)
            c.set_options(SslOptions::NO_RENEGOTIATION | SslOptions::NO_TICKET);
            c.set_num_tickets(0)?;
            c.set_certificate(&own)?;
            for x in chain {
                c.add_extra_chain_cert(x)?;
            }
            Ok(c)
        };
        let mut c = context().map_err(|e: ErrorStack| e.to_string())?;
        if c.set_private_key(&key).and_then(|()| c.check_private_key()).is_err() {
            return Err("private key does not match the certificate".into());
        }
        Ok(Acceptor(c.build()))
    }
}

pub(crate) struct Link {
    stream: SslStream<MemIo>,
    server: bool,
    done: bool,
    late: bool,
}

impl Link {
    pub(crate) fn client(host: &str, trusted: &str) -> Result<Link, String> {
        let trusted = certificates(trusted)?;
        let session = || {
            let mut c = SslContext::builder(SslMethod::tls_client())?;
            c.set_min_proto_version(Some(SslVersion::TLS1_2))?;
            c.set_options(SslOptions::NO_RENEGOTIATION);
            c.set_verify(SslVerifyMode::PEER);
            c.set_default_verify_paths()?;
            for x in trusted {
                c.cert_store_mut().add_cert(x)?;
            }
            let mut s = Ssl::new(&c.build())?;
            match host.parse::<IpAddr>() {
                Ok(ip) => s.param_mut().set_ip(ip)?,
                Err(_) => {
                    s.set_hostname(host)?;
                    s.param_mut().set_host(host)?;
                }
            }
            s.set_connect_state();
            Link::new(s, false)
        };
        session().map_err(|e| e.to_string())
    }

    pub(crate) fn server(a: &Acceptor) -> Result<Link, String> {
        let session = || {
            let mut s = Ssl::new(&a.0)?;
            s.set_accept_state();
            Link::new(s, true)
        };
        session().map_err(|e| e.to_string())
    }

    fn new(ssl: Ssl, server: bool) -> Result<Link, ErrorStack> {
        Ok(Link { stream: SslStream::new(ssl, MemIo::default())?, server, done: false, late: false })
    }

    pub(crate) fn late(&self) -> bool {
        self.late
    }

    pub(crate) fn step(&mut self, raw: &[u8], out: &mut Vec<u8>) -> Result<bool, String> {
        self.stream.get_mut().inp.extend_from_slice(raw);
        let r = self.stream.do_handshake();
        // auch nach einem Fehler: Die Gegenseite soll seine Meldung bekommen
        out.append(&mut self.stream.get_mut().out);
        match r {
            Ok(()) => {
                self.done = true;
                self.late = !self.server && self.stream.ssl().version2() == Some(SslVersion::TLS1_3);
                Ok(true)
            }
            Err(e) if e.code() == ErrorCode::WANT_READ => Ok(false),
            Err(e) => Err(match self.stream.ssl().verify_result() {
                v if !self.server && v != X509VerifyResult::OK => format!("certificate verification failed: {v}"),
                _ => format!("TLS handshake failed: {e}"),
            }),
        }
    }

    pub(crate) fn decrypt(&mut self, raw: &[u8], plain: &mut Vec<u8>, out: &mut Vec<u8>) -> Result<bool, String> {
        if !raw.is_empty() {
            self.stream.get_mut().inp.extend_from_slice(raw);
            self.late = false;
        }
        let mut tmp = vec![0u8; 16384];
        let r = loop {
            match self.stream.ssl_read(&mut tmp) {
                Ok(n) => plain.extend_from_slice(&tmp[..n]),
                Err(e) if e.code() == ErrorCode::WANT_READ => break Ok(false),
                Err(e) if e.code() == ErrorCode::ZERO_RETURN => break Ok(true),
                Err(e) => break Err(format!("could not decrypt: {e}")),
            }
        };
        out.append(&mut self.stream.get_mut().out);
        r
    }

    pub(crate) fn encrypt(&mut self, data: &[u8], out: &mut Vec<u8>) -> Result<(), String> {
        let r = self.stream.write_all(data).map_err(|e| format!("could not encrypt: {e}"));
        out.append(&mut self.stream.get_mut().out);
        r
    }

    /// close_notify für die Gegenseite; lesen lässt sich danach weiter.
    pub(crate) fn close(&mut self, out: &mut Vec<u8>) {
        if self.done {
            let _ = self.stream.shutdown();
            out.append(&mut self.stream.get_mut().out);
        }
    }
}
