//! TLS-Sitzungen über SChannel (Windows), mit denselben Schritten wie in cres_tls.h. Direkt über
//! SSPI, weil `native-tls` dort die Kette eines Servers nicht mitschickt, nach dem Ende der eigenen
//! Schreibrichtung nichts mehr liest und jedes Zertifikat aus `trust` als Anker nimmt.

use super::pem_blocks;
use std::ffi::c_void;
use std::mem::{size_of, zeroed};
use std::ptr::{null, null_mut};
use std::rc::Rc;
use std::sync::atomic::{AtomicU32, Ordering};
use windows_sys::Win32::Foundation::*;
use windows_sys::Win32::Security::Authentication::Identity::*;
use windows_sys::Win32::Security::Credentials::SecHandle;
use windows_sys::Win32::Security::Cryptography::*;

/// SP_PROT_TLS1_2 und SP_PROT_TLS1_3: Server und Client
const TLS_12: u32 = 0x0C00;
const TLS_13: u32 = 0x3000;
const ASC: u32 = ASC_REQ_SEQUENCE_DETECT | ASC_REQ_REPLAY_DETECT | ASC_REQ_CONFIDENTIALITY | ASC_REQ_EXTENDED_ERROR | ASC_REQ_ALLOCATE_MEMORY | ASC_REQ_STREAM;
const ISC: u32 = ISC_REQ_SEQUENCE_DETECT | ISC_REQ_REPLAY_DETECT | ISC_REQ_CONFIDENTIALITY | ISC_REQ_EXTENDED_ERROR | ISC_REQ_ALLOCATE_MEMORY | ISC_REQ_STREAM;
const ENCODING: u32 = X509_ASN_ENCODING | PKCS_7_ASN_ENCODING;
/// CERT_ALT_NAME_ENTRY mit einer Adresse; fehlt in windows-sys
const CERT_ALT_NAME_IP_ADDRESS: u32 = 8;

fn failed(what: &str, status: i32) -> String {
    format!("{what} (0x{:08x})", status as u32)
}

fn last(what: &str) -> String {
    failed(what, unsafe { GetLastError() } as i32)
}

struct Store(HCERTSTORE);
impl Drop for Store {
    fn drop(&mut self) {
        unsafe { CertCloseStore(self.0, 0) };
    }
}

struct Cert(*mut CERT_CONTEXT);
impl Drop for Cert {
    fn drop(&mut self) {
        unsafe { CertFreeCertificateContext(self.0) };
    }
}

struct Cred(SecHandle);
impl Drop for Cred {
    fn drop(&mut self) {
        unsafe { FreeCredentialsHandle(&self.0) };
    }
}

struct Context(SecHandle);
impl Drop for Context {
    fn drop(&mut self) {
        unsafe { DeleteSecurityContext(&self.0) };
    }
}

/// Hat das Zertifikat einen IP-Eintrag für diese Adresse? Windows genügte auch ein DNS-Eintrag mit
/// demselben Text (R-13.82).
fn names_address(cert: &Cert, address: std::net::IpAddr) -> bool {
    let want = match address {
        std::net::IpAddr::V4(a) => a.octets().to_vec(),
        std::net::IpAddr::V6(a) => a.octets().to_vec(),
    };
    unsafe {
        let info = &*(*cert.0).pCertInfo;
        let ext = CertFindExtension(szOID_SUBJECT_ALT_NAME2, info.cExtension, info.rgExtension);
        let (mut names, mut size) = (null_mut::<CERT_ALT_NAME_INFO>(), 0);
        if ext.is_null()
            || CryptDecodeObjectEx(ENCODING, X509_ALTERNATE_NAME, (*ext).Value.pbData, (*ext).Value.cbData, CRYPT_DECODE_ALLOC_FLAG, null(), &mut names as *mut _ as *mut c_void, &mut size) == 0
        {
            return false;
        }
        let found = (0..(*names).cAltEntry as usize).any(|i| {
            let e = &*(*names).rgAltEntry.add(i);
            e.dwAltNameChoice == CERT_ALT_NAME_IP_ADDRESS && {
                let ip = e.Anonymous.IPAddress;
                ip.cbData as usize == want.len() && std::slice::from_raw_parts(ip.pbData, want.len()) == want
            }
        });
        LocalFree(names as *mut c_void);
        found
    }
}

/// Schlüssel im Schlüsselspeicher des Benutzers, solange der Listener und seine Verbindungen leben
struct Key(Vec<u16>);
impl Drop for Key {
    fn drop(&mut self) {
        unsafe {
            let (mut prov, mut key) = (0, 0);
            if NCryptOpenStorageProvider(&mut prov, MS_KEY_STORAGE_PROVIDER, 0) == 0 {
                if NCryptOpenKey(prov, &mut key, self.0.as_ptr(), 0, 0) == 0 {
                    NCryptDeleteKey(key, 0);
                }
                NCryptFreeObject(prov);
            }
        }
    }
}

/// DER eines PEM-Blocks
fn der(block: &str) -> Option<Vec<u8>> {
    let mut n = 0u32;
    let convert = |to: *mut u8, n: &mut u32| unsafe { CryptStringToBinaryA(block.as_ptr(), block.len() as u32, CRYPT_STRING_BASE64HEADER, to, n, null_mut(), null_mut()) != 0 };
    if !convert(null_mut(), &mut n) {
        return None;
    }
    let mut out = vec![0u8; n as usize];
    convert(out.as_mut_ptr(), &mut n).then(|| {
        out.truncate(n as usize);
        out
    })
}

/// Alle Zertifikate eines PEM-Textes in einem neuen Speicher und das erste auch einzeln
fn store(pem: &str) -> Result<(Store, Option<Cert>), String> {
    unsafe {
        let s = Store(CertOpenStore(CERT_STORE_PROV_MEMORY, 0, 0, 0, null()));
        if s.0.is_null() {
            return Err(last("no certificate store"));
        }
        let mut first = None;
        for b in pem_blocks(pem, "CERTIFICATE") {
            let mut c = null_mut();
            let d = der(&b).unwrap_or_default();
            if CertAddEncodedCertificateToStore(s.0, ENCODING, d.as_ptr(), d.len() as u32, CERT_STORE_ADD_ALWAYS, &mut c) == 0 {
                return Err(last("invalid certificate"));
            }
            let c = Cert(c);
            first.get_or_insert(c);
        }
        Ok((s, first))
    }
}

/// Endet die Kette, soweit sie sich mit `more` schließen lässt, an einem Anker aus `roots`? Das sagen
/// hier nur die Namen, geprüft ist damit nichts.
fn anchored(cert: &Cert, roots: &Store, more: &Store) -> bool {
    unsafe {
        let mut c = Cert(CertDuplicateCertificateContext(cert.0));
        for _ in 0..16 {
            let mut flags = 0;
            let up = CertGetIssuerCertificateFromStore(more.0, c.0, null(), &mut flags);
            if up.is_null() {
                if GetLastError() as i32 != CRYPT_E_SELF_SIGNED {
                    return false;
                }
                let anchor = CertFindCertificateInStore(roots.0, ENCODING, 0, CERT_FIND_EXISTING, c.0 as *const c_void, null());
                return !anchor.is_null() && !Cert(anchor).0.is_null();
            }
            c = Cert(up);
        }
        false
    }
}

/// Zugangsdaten einer Seite für TLS 1.2 und 1.3; ein älteres System kennt nur 1.2. Ein Server
/// schickt zu seinem Zertifikat die Kette aus dessen Speicher (`SCH_CRED_MEMORY_STORE_CERT`; sonst
/// nur, was im Speicher des Systems liegt) und stellt keine Sitzungskarten aus (`Link::late`).
fn acquire(server: Option<&Cert>) -> Result<Cred, i32> {
    unsafe {
        let mut certs = [server.map_or(null_mut(), |c| c.0)];
        let count = server.is_some() as u32;
        let (side, flags) = if server.is_some() {
            (SECPKG_CRED_INBOUND, SCH_CRED_MEMORY_STORE_CERT | SCH_CRED_DISABLE_RECONNECTS)
        } else {
            (SECPKG_CRED_OUTBOUND, SCH_CRED_MANUAL_CRED_VALIDATION | SCH_CRED_NO_DEFAULT_CREDS)
        };
        let get = |data: *const c_void| {
            let mut cred: SecHandle = zeroed();
            let ss = AcquireCredentialsHandleW(null(), UNISP_NAME_W, side, null(), data, None, null(), &mut cred, null_mut());
            if ss == SEC_E_OK { Ok(Cred(cred)) } else { Err(ss) }
        };
        let mut tp: TLS_PARAMETERS = zeroed();
        tp.grbitDisabledProtocols = !(TLS_12 | TLS_13);
        let mut new: SCH_CREDENTIALS = zeroed();
        new.dwVersion = SCH_CREDENTIALS_VERSION;
        new.cCreds = count;
        new.paCred = certs.as_mut_ptr();
        new.dwFlags = SCH_USE_STRONG_CRYPTO | flags;
        new.cTlsParameters = 1;
        new.pTlsParameters = &mut tp;
        let mut old: SCHANNEL_CRED = zeroed();
        old.dwVersion = SCHANNEL_CRED_VERSION;
        old.cCreds = count;
        old.paCred = certs.as_mut_ptr();
        old.grbitEnabledProtocols = TLS_12;
        old.dwFlags = SCH_USE_STRONG_CRYPTO | flags;
        get(&new as *const _ as *const c_void).or_else(|_| get(&old as *const _ as *const c_void))
    }
}

/// Feldreihenfolge = Reihenfolge der Freigabe
struct Server {
    cred: Cred,
    _cert: Cert,
    _store: Store,
    _key: Key,
}

pub(crate) struct Acceptor(Rc<Server>);

impl Acceptor {
    /// Das erste Zertifikat ist das eigene, die übrigen sind seine Kette (R-13.81).
    pub(crate) fn new(cert: &str, key: &str) -> Result<Acceptor, String> {
        static COUNT: AtomicU32 = AtomicU32::new(0);
        let (store, first) = store(cert)?;
        let cert = first.ok_or("no certificate")?;
        let data = pem_blocks(key, "PRIVATE KEY").first().and_then(|b| der(b)).ok_or("invalid private key")?;
        // SChannel liest den Schlüssel in einem anderen Prozess: Er wird unter einem Namen gespeichert.
        let name = format!("cresc-tls-{}-{}\0", std::process::id(), COUNT.fetch_add(1, Ordering::Relaxed));
        let mut name: Vec<u16> = name.encode_utf16().collect();
        let key = unsafe {
            let (mut prov, mut h) = (0, 0);
            let mut ss = NCryptOpenStorageProvider(&mut prov, MS_KEY_STORAGE_PROVIDER, 0);
            if ss == 0 {
                let mut b = BCryptBuffer { cbBuffer: (name.len() * 2) as u32, BufferType: NCRYPTBUFFER_PKCS_KEY_NAME, pvBuffer: name.as_mut_ptr() as *mut c_void };
                let d = BCryptBufferDesc { ulVersion: NCRYPTBUFFER_VERSION, cBuffers: 1, pBuffers: &mut b };
                ss = NCryptImportKey(prov, 0, NCRYPT_PKCS8_PRIVATE_KEY_BLOB, &d, &mut h, data.as_ptr(), data.len() as u32, NCRYPT_OVERWRITE_KEY_FLAG);
                if h != 0 {
                    NCryptFreeObject(h);
                }
                NCryptFreeObject(prov);
            }
            if ss != 0 {
                return Err(failed("invalid private key", ss));
            }
            Key(name)
        };
        unsafe {
            let mut info: CRYPT_KEY_PROV_INFO = zeroed();
            info.pwszContainerName = key.0.as_ptr() as *mut u16;
            info.pwszProvName = MS_KEY_STORAGE_PROVIDER as *mut u16;
            CertSetCertificateContextProperty(cert.0, CERT_KEY_PROV_INFO_PROP_ID, 0, &info as *const _ as *const c_void);
            // passt der Schlüssel zum Zertifikat?
            let (mut h, mut spec, mut free) = (0, 0, 0);
            let how = CRYPT_ACQUIRE_COMPARE_KEY_FLAG | CRYPT_ACQUIRE_ONLY_NCRYPT_KEY_FLAG | CRYPT_ACQUIRE_SILENT_FLAG;
            if CryptAcquireCertificatePrivateKey(cert.0, how, null(), &mut h, &mut spec, &mut free) == 0 {
                return Err(last("private key does not match the certificate"));
            }
            if free != 0 {
                NCryptFreeObject(h);
            }
        }
        let cred = acquire(Some(&cert)).map_err(|ss| failed("no TLS server credentials", ss))?;
        Ok(Acceptor(Rc::new(Server { cred, _cert: cert, _store: store, _key: key })))
    }
}

enum Side {
    Client(Cred),
    Server(Rc<Server>),
}

/// Feldreihenfolge = Reihenfolge der Freigabe
pub(crate) struct Link {
    ctx: Option<Context>,
    side: Side,
    host: Vec<u16>,
    /// Zertifikate aus `trust`
    roots: Option<Store>,
    sizes: SecPkgContext_StreamSizes,
    input: Vec<u8>,
    /// TLS 1.3: Nach dem Handshake kommen weitere Meldungen; mit `more` beginnt `input` mit einer.
    v13: bool,
    more: bool,
    /// Der Client hat das Zertifikat geprüft.
    checked: bool,
    /// Der Server hat nach einem Zertifikat gefragt; der Client hat keines.
    asked: bool,
    late: bool,
}

impl Link {
    fn new(side: Side, host: &str, roots: Option<Store>) -> Link {
        let host = host.encode_utf16().chain([0]).collect();
        Link { ctx: None, side, host, roots, sizes: unsafe { zeroed() }, input: Vec::new(), v13: false, more: false, checked: false, asked: false, late: false }
    }

    pub(crate) fn client(host: &str, trusted: &str) -> Result<Link, String> {
        let roots = if trusted.is_empty() { None } else { Some(store(trusted)?.0) };
        let cred = acquire(None).map_err(|ss| failed("no TLS credentials", ss))?;
        Ok(Link::new(Side::Client(cred), host, roots))
    }

    pub(crate) fn server(a: &Acceptor) -> Result<Link, String> {
        Ok(Link::new(Side::Server(a.0.clone()), "", None))
    }

    pub(crate) fn late(&self) -> bool {
        self.late
    }

    /// Ein Aufruf von SChannel: Handshake, Meldungen danach und Abschied
    fn call(&mut self, input: Option<&mut [SecBuffer]>, out: &mut Vec<u8>) -> i32 {
        unsafe {
            let mut token = SecBuffer { cbBuffer: 0, BufferType: SECBUFFER_TOKEN, pvBuffer: null_mut() };
            let mut to = SecBufferDesc { ulVersion: SECBUFFER_VERSION, cBuffers: 1, pBuffers: &mut token };
            let from = input.map(|b| SecBufferDesc { ulVersion: SECBUFFER_VERSION, cBuffers: b.len() as u32, pBuffers: b.as_mut_ptr() });
            let from = from.as_ref().map_or(null(), |d| d as *const _);
            let mut fresh: SecHandle = zeroed();
            let (ctx, new) = match &self.ctx {
                Some(c) => (&c.0 as *const _, null_mut()),
                None => (null(), &mut fresh as *mut _),
            };
            let mut attr = 0;
            let ss = match &self.side {
                Side::Server(s) => AcceptSecurityContext(&s.cred.0, ctx, from, ASC, 0, new, &mut to, &mut attr, null_mut()),
                Side::Client(c) => InitializeSecurityContextW(&c.0, ctx, self.host.as_ptr(), ISC | if self.asked { ISC_REQ_USE_SUPPLIED_CREDS } else { 0 }, 0, 0, from, 0, new, &mut to, &mut attr, null_mut()),
            };
            if self.ctx.is_none() && (ss == SEC_E_OK || ss == SEC_I_CONTINUE_NEEDED) {
                self.ctx = Some(Context(fresh));
            }
            if !token.pvBuffer.is_null() {
                out.extend_from_slice(std::slice::from_raw_parts(token.pvBuffer as *const u8, token.cbBuffer as usize));
                FreeContextBuffer(token.pvBuffer);
            }
            ss
        }
    }

    /// Reicht `input` an SChannel weiter; was es nicht braucht, bleibt darin.
    fn token(&mut self, out: &mut Vec<u8>) -> i32 {
        // der erste Aufruf des Clients liest nichts
        if self.ctx.is_none() && matches!(self.side, Side::Client(_)) {
            return self.call(None, out);
        }
        let mut b = [
            SecBuffer { cbBuffer: self.input.len() as u32, BufferType: SECBUFFER_TOKEN, pvBuffer: self.input.as_mut_ptr() as *mut c_void },
            SecBuffer { cbBuffer: 0, BufferType: SECBUFFER_EMPTY, pvBuffer: null_mut() },
        ];
        let ss = self.call(Some(&mut b), out);
        if ss == SEC_I_INCOMPLETE_CREDENTIALS && !self.asked {
            // noch einmal mit derselben Eingabe
            self.asked = true;
            return self.token(out);
        }
        if ss == SEC_E_OK || ss == SEC_I_CONTINUE_NEEDED {
            let rest = if b[1].BufferType == SECBUFFER_EXTRA { b[1].cbBuffer as usize } else { 0 };
            self.input.drain(..self.input.len() - rest);
        }
        ss
    }

    fn query<T>(&self, what: SECPKG_ATTR) -> Result<T, i32> {
        let Some(c) = &self.ctx else { return Err(SEC_E_INVALID_HANDLE) };
        unsafe {
            let mut v: T = zeroed();
            let ss = QueryContextAttributesW(&c.0, what, &mut v as *mut _ as *mut c_void);
            if ss == SEC_E_OK { Ok(v) } else { Err(ss) }
        }
    }

    pub(crate) fn step(&mut self, raw: &[u8], out: &mut Vec<u8>) -> Result<bool, String> {
        self.input.extend_from_slice(raw);
        let client = matches!(self.side, Side::Client(_));
        loop {
            if self.input.is_empty() && (!client || self.ctx.is_some()) {
                return Ok(false);
            }
            let before = out.len();
            let ss = self.token(out);
            if ss == SEC_E_INCOMPLETE_MESSAGE {
                return Ok(false);
            }
            if ss != SEC_E_OK && ss != SEC_I_CONTINUE_NEEDED {
                return Err(failed(if ss == SEC_E_ALGORITHM_MISMATCH { "no common TLS version or cipher" } else { "TLS handshake failed" }, ss));
            }
            if client && !self.checked {
                // erst prüfen, dann antworten: Sonst wäre der Handshake für den Server fertig
                self.checked = self.verify(ss == SEC_E_OK).inspect_err(|_| out.truncate(before))?;
            }
            if ss == SEC_I_CONTINUE_NEEDED {
                continue;
            }
            self.sizes = self.query(SECPKG_ATTR_STREAM_SIZES).map_err(|ss| failed("no stream sizes", ss))?;
            self.v13 = self.query::<SecPkgContext_ConnectionInfo>(SECPKG_ATTR_CONNECTION_INFO).is_ok_and(|i| i.dwProtocol & TLS_13 != 0);
            self.late = client && self.v13;
            return Ok(true);
        }
    }

    /// R-13.82: Kette und Name gegen den Speicher des Systems oder gegen die Stellen aus `trust`.
    /// Anker sind nur selbst signierte Zertifikate (R-13.81); die übrigen helfen, die Kette zu
    /// schließen. Endet die Kette an einer Stelle aus `trust`, kommt diese Prüfung zuerst: Findet
    /// Windows in seinem Speicher keine Wurzel, fragt es, ob der Rechner am Netz ist, und diese
    /// Abfrage stellen alle Prozesse nacheinander. Auf einem ausgelasteten Rechner dauert sie
    /// Sekunden, und ein Server aus Cres wartet höchstens 10 auf den Handshake (R-13.83).
    /// `false`: Es ist noch kein Zertifikat da (mit `must` ein Fehler).
    fn verify(&self, must: bool) -> Result<bool, String> {
        let cert = match self.query::<*mut CERT_CONTEXT>(SECPKG_ATTR_REMOTE_CERT_CONTEXT) {
            Ok(c) if !c.is_null() => Cert(c),
            Ok(_) | Err(_) if !must => return Ok(false),
            Ok(_) => return Err("the server sent no certificate".into()),
            Err(ss) => return Err(failed("the server sent no certificate", ss)),
        };
        let own = unsafe { (*cert.0).hCertStore };
        let trust = self.roots.as_ref().map(|roots| unsafe {
            let more = Store(CertOpenStore(CERT_STORE_PROV_COLLECTION, 0, 0, 0, null()));
            CertAddStoreToCollection(more.0, own, 0, 0);
            CertAddStoreToCollection(more.0, roots.0, 0, 0);
            (roots, more)
        });
        let trusted = || trust.as_ref().and_then(|(roots, more)| self.trusted(&cert, roots, more));
        let first = trust.as_ref().is_some_and(|(roots, more)| anchored(&cert, roots, more));
        let mut result = if first { trusted() } else { None };
        let mut code = 0;
        if result != Some(0) {
            code = self.chain(&cert, null_mut(), own).err().unwrap_or(0);
            if code != 0 && !first {
                result = trusted();
            }
        }
        match result {
            Some(0) => code = 0,
            Some(c) if code == CERT_E_UNTRUSTEDROOT || code == CERT_E_CHAINING => code = c,
            _ => {}
        }
        if code == 0 {
            return Ok(true);
        }
        Err(failed(
            match code {
                CERT_E_CN_NO_MATCH => "certificate does not match the host name",
                CERT_E_UNTRUSTEDROOT | CERT_E_CHAINING => "certificate is not trusted",
                CERT_E_EXPIRED => "certificate has expired",
                _ => "certificate verification failed",
            },
            code,
        ))
    }

    /// Kette und Name gegen die Stellen aus `trust`: 0 gut, sonst der Grund; `None`, wenn sich das
    /// nicht prüfen lässt
    fn trusted(&self, cert: &Cert, roots: &Store, more: &Store) -> Option<i32> {
        unsafe {
            let mut cfg: CERT_CHAIN_ENGINE_CONFIG = zeroed();
            cfg.cbSize = size_of::<CERT_CHAIN_ENGINE_CONFIG>() as u32;
            cfg.hExclusiveRoot = roots.0;
            let mut engine: HCERTCHAINENGINE = zeroed();
            if CertCreateCertificateChainEngine(&cfg, &mut engine) == 0 {
                return None;
            }
            let code = self.chain(cert, engine, more.0).err().unwrap_or(0);
            CertFreeCertificateChainEngine(engine);
            Some(code)
        }
    }

    fn chain(&self, cert: &Cert, engine: HCERTCHAINENGINE, more: HCERTSTORE) -> Result<(), i32> {
        unsafe {
            let mut usage = [szOID_PKIX_KP_SERVER_AUTH as *mut u8];
            let mut para: CERT_CHAIN_PARA = zeroed();
            para.cbSize = size_of::<CERT_CHAIN_PARA>() as u32;
            para.RequestedUsage.dwType = USAGE_MATCH_TYPE_AND;
            para.RequestedUsage.Usage.cUsageIdentifier = 1;
            para.RequestedUsage.Usage.rgpszUsageIdentifier = usage.as_mut_ptr();
            let mut chain = null_mut();
            if CertGetCertificateChain(engine, cert.0, null(), more, &para, 0, null(), &mut chain) == 0 {
                return Err(GetLastError() as i32);
            }
            let mut ssl: HTTPSPolicyCallbackData = zeroed();
            ssl.Anonymous.cbStruct = size_of::<HTTPSPolicyCallbackData>() as u32;
            ssl.dwAuthType = AUTHTYPE_SERVER;
            ssl.pwszServerName = self.host.as_ptr() as *mut u16;
            let mut policy: CERT_CHAIN_POLICY_PARA = zeroed();
            policy.cbSize = size_of::<CERT_CHAIN_POLICY_PARA>() as u32;
            policy.pvExtraPolicyPara = &mut ssl as *mut _ as *mut c_void;
            let mut status: CERT_CHAIN_POLICY_STATUS = zeroed();
            status.cbSize = size_of::<CERT_CHAIN_POLICY_STATUS>() as u32;
            let ok = CertVerifyCertificateChainPolicy(CERT_CHAIN_POLICY_SSL, chain, &policy, &mut status);
            let mut code = if ok != 0 { status.dwError as i32 } else { GetLastError() as i32 };
            CertFreeCertificateChain(chain);
            let address = String::from_utf16_lossy(&self.host[..self.host.len() - 1]).parse();
            if code == 0 && address.is_ok_and(|a| !names_address(cert, a)) {
                code = CERT_E_CN_NO_MATCH;
            }
            if code == 0 { Ok(()) } else { Err(code) }
        }
    }

    pub(crate) fn decrypt(&mut self, raw: &[u8], plain: &mut Vec<u8>, out: &mut Vec<u8>) -> Result<bool, String> {
        self.input.extend_from_slice(raw);
        self.late &= self.input.is_empty();
        while !self.input.is_empty() {
            if self.more {
                // TLS 1.3: eine Sitzungskarte oder neue Schlüssel; eine Antwort kommt nach `out`.
                match self.token(out) {
                    SEC_E_INCOMPLETE_MESSAGE => return Ok(false),
                    SEC_I_CONTINUE_NEEDED => {}
                    SEC_E_OK => self.more = false,
                    ss => return Err(failed("could not decrypt", ss)),
                }
                continue;
            }
            let Some(ctx) = &self.ctx else { return Ok(false) };
            let mut b = [SecBuffer { cbBuffer: 0, BufferType: SECBUFFER_EMPTY, pvBuffer: null_mut() }; 4];
            b[0] = SecBuffer { cbBuffer: self.input.len() as u32, BufferType: SECBUFFER_DATA, pvBuffer: self.input.as_mut_ptr() as *mut c_void };
            let d = SecBufferDesc { ulVersion: SECBUFFER_VERSION, cBuffers: 4, pBuffers: b.as_mut_ptr() };
            let ss = unsafe { DecryptMessage(&ctx.0, &d, 0, null_mut()) };
            let again = ss == SEC_I_RENEGOTIATE && self.v13;
            match ss {
                SEC_E_INCOMPLETE_MESSAGE => return Ok(false),
                SEC_I_CONTEXT_EXPIRED => {
                    self.input.clear();
                    return Ok(true);
                }
                _ if ss == SEC_E_OK || again => {}
                SEC_I_RENEGOTIATE => return Err(failed("renegotiation is not supported", ss)),
                _ => return Err(failed("could not decrypt", ss)),
            }
            let mut rest = 0;
            for x in &b[1..] {
                if x.BufferType == SECBUFFER_DATA && !again {
                    plain.extend_from_slice(unsafe { std::slice::from_raw_parts(x.pvBuffer as *const u8, x.cbBuffer as usize) });
                } else if x.BufferType == SECBUFFER_EXTRA {
                    rest = x.cbBuffer as usize;
                }
            }
            self.input.drain(..self.input.len() - rest);
            self.more = again && rest > 0;
        }
        Ok(false)
    }

    pub(crate) fn encrypt(&mut self, data: &[u8], out: &mut Vec<u8>) -> Result<(), String> {
        let Some(ctx) = &self.ctx else { return Err("no session".into()) };
        let (head, tail) = (self.sizes.cbHeader as usize, self.sizes.cbTrailer as usize);
        for part in data.chunks(self.sizes.cbMaximumMessage.max(1) as usize) {
            let mut buf = vec![0u8; head + part.len() + tail];
            buf[head..head + part.len()].copy_from_slice(part);
            let at = |i: usize, n: usize, ty: u32, buf: &mut [u8]| SecBuffer { cbBuffer: n as u32, BufferType: ty, pvBuffer: buf[i..].as_mut_ptr() as *mut c_void };
            let mut b = [
                at(0, head, SECBUFFER_STREAM_HEADER, &mut buf),
                at(head, part.len(), SECBUFFER_DATA, &mut buf),
                at(head + part.len(), tail, SECBUFFER_STREAM_TRAILER, &mut buf),
                SecBuffer { cbBuffer: 0, BufferType: SECBUFFER_EMPTY, pvBuffer: null_mut() },
            ];
            let d = SecBufferDesc { ulVersion: SECBUFFER_VERSION, cBuffers: 4, pBuffers: b.as_mut_ptr() };
            let ss = unsafe { EncryptMessage(&ctx.0, 0, &d, 0) };
            if ss != SEC_E_OK {
                return Err(failed("could not encrypt", ss));
            }
            out.extend_from_slice(&buf[..(b[0].cbBuffer + b[1].cbBuffer + b[2].cbBuffer) as usize]);
        }
        Ok(())
    }

    /// close_notify für die Gegenseite; lesen lässt sich danach weiter.
    pub(crate) fn close(&mut self, out: &mut Vec<u8>) {
        let Some(ctx) = &self.ctx else { return };
        let mut kind = SCHANNEL_SHUTDOWN;
        let mut b = SecBuffer { cbBuffer: 4, BufferType: SECBUFFER_TOKEN, pvBuffer: &mut kind as *mut _ as *mut c_void };
        let d = SecBufferDesc { ulVersion: SECBUFFER_VERSION, cBuffers: 1, pBuffers: &mut b };
        if unsafe { ApplyControlToken(&ctx.0, &d) } == SEC_E_OK {
            self.call(None, out);
        }
    }
}
