/* cres.tls (Standardbibliothek, Abschnitt 26): verschlüsselte Verbindungen für cres_rt.c.
 *
 * Eine TLS-Verbindung ist ein Eintrag in rt_nets wie jede TCP-Verbindung (V-13.64); in ihm liegt
 * eine Sitzung (RtTls), die Bytes im Speicher ver- und entschlüsselt. Gelesen und gesendet wird
 * weiter über den Socket des Eintrags, gewartet wie bei TCP (net_wait). Die Sitzung schützt mu des
 * Eintrags. Was sie für die Gegenseite hat, sammelt sie unter mu in out; hinaus geht es in dieser
 * Reihenfolge, und zwar nur durch den Thread, der das Recht zu schreiben hält (tls_flush).
 *
 * Unter Windows SChannel (SSPI), sonst OpenSSL 3, das erst beim ersten Gebrauch geladen wird
 * (dlopen von libssl.so.3), damit Programme ohne TLS und der Bootstrap keine Bibliothek brauchen.
 * Diese Datei wird nur von cres_rt.c eingebunden.
 */

/* PEM-Text als C-Zeichenkette. Ein NUL-Zeichen beendete sie vorher; hier steht dafür eines, das in
 * keinem Block gilt. *tmp ist danach freizugeben */
static const char* pem_text(rv v, Buf* tmp) {
    const RStr* s = rt_s(v);
    if (!memchr(s->data, 0, (size_t)s->len)) return s->data;
    buf_add(tmp, s->data, s->len);
    for (int64_t i = 0; i < s->len; i++) if (!tmp->p[i]) tmp->p[i] = '!';
    return tmp->p;
}

/* nächster PEM-Block mit der Marke label ab *pos; gibt Anfang und Länge des ganzen Blocks */
static int pem_next(const char** pos, const char* label, const char** start, size_t* len) {
    char begin[64], end[64];
    snprintf(begin, sizeof begin, "-----BEGIN %s-----", label);
    snprintf(end, sizeof end, "-----END %s-----", label);
    const char* a = strstr(*pos, begin);
    if (!a) return 0;
    const char* b = strstr(a, end);
    if (!b) return 0;
    b += strlen(end);
    *start = a;
    *len = (size_t)(b - a);
    *pos = b;
    return 1;
}

/* RtTls und RtTlsSrv sind in cres_rt.c deklariert. Rückgaben: tls_step 1 fertig, 0 braucht mehr
 * Eingabe, -1 Fehler (Text in err); die anderen 0 gut, -1 Fehler. out bekommt Bytes für die
 * Gegenseite, auch bei einem Fehler (eine Meldung). tls_client_new prüft alle Zertifikate aus trust. */
static int tls_backend_ready(Buf* err);
static RtTls* tls_client_new(const char* host, const char* trusted, Buf* err);
static RtTlsSrv* tls_srv_new(const char* cert, const char* key, Buf* err);
static RtTls* tls_server_new(RtTlsSrv* srv, Buf* err);
static int tls_step(RtTls* t, const unsigned char* in, int64_t n, TBuf* out, Buf* err);
static int tls_dec(RtTls* t, const unsigned char* in, int64_t n, TBuf* plain, TBuf* out, int* closed, Buf* err);
static int tls_enc(RtTls* t, const char* p, int64_t n, TBuf* out, Buf* err);
static void tls_shutdown(RtTls* t, TBuf* out);

#ifdef _WIN32
/* ================================================================ SChannel */
#define SECURITY_WIN32
#include <sspi.h>
#include <schannel.h>
#include <wincrypt.h>
#include <ncrypt.h>
#pragma comment(lib, "secur32.lib")
#pragma comment(lib, "crypt32.lib")
#pragma comment(lib, "ncrypt.lib")

struct RtTls {
    int server, done;
    int v13;            /* TLS 1.3: nach dem Handshake kommen weitere Meldungen */
    int more;           /* t->in beginnt mit einer solchen Meldung */
    int late;           /* siehe tls_late */
    int checked;        /* der Client hat das Zertifikat geprüft */
    int asked;          /* der Server hat nach einem Zertifikat gefragt; der Client hat keines */
    CredHandle cred;
    int own_cred, has_ctx;
    CtxtHandle ctx;
    wchar_t* host;
    HCERTSTORE roots;   /* Zertifikate aus trust oder NULL */
    RtTlsSrv* srv;      /* beim Server: hält die Zugangsdaten */
    SecPkgContext_StreamSizes sizes;
    TBuf in;
};

struct RtTlsSrv {
    volatile LONG refs; /* der Listener und seine Verbindungen */
    CredHandle cred;
    int has_cred;
    HCERTSTORE store;
    PCCERT_CONTEXT cert;
    wchar_t key[80];
};

/* SCH_CREDENTIALS und TLS_PARAMETERS aus schannel.h (ab Windows 10 1809): Nur mit ihnen gibt es
 * TLS 1.3. Sie sind hier nachgebildet, weil nicht jede Fassung der Header sie kennt. */
typedef struct TlsParams {
    DWORD cAlpnIds;
    void* rgstrAlpnIds;
    DWORD grbitDisabledProtocols;
    DWORD cDisabledCrypto;
    void* pDisabledCrypto;
    DWORD dwFlags;
} TlsParams;

typedef struct TlsCreds {
    DWORD dwVersion;
    DWORD dwCredFormat;
    DWORD cCreds;
    PCCERT_CONTEXT* paCred;
    HCERTSTORE hRootStore;
    DWORD cMappers;
    void** aphMappers;
    DWORD dwSessionLifespan;
    DWORD dwFlags;
    DWORD cTlsParameters;
    TlsParams* pTlsParameters;
} TlsCreds;

#define TLS_PROT_12 0x0C00u     /* SP_PROT_TLS1_2: Server und Client */
#define TLS_PROT_13 0x3000u     /* SP_PROT_TLS1_3 */
#define TLS_ASC (ASC_REQ_SEQUENCE_DETECT | ASC_REQ_REPLAY_DETECT | ASC_REQ_CONFIDENTIALITY | ASC_REQ_EXTENDED_ERROR | ASC_REQ_ALLOCATE_MEMORY | ASC_REQ_STREAM)
#define TLS_ISC (ISC_REQ_SEQUENCE_DETECT | ISC_REQ_REPLAY_DETECT | ISC_REQ_CONFIDENTIALITY | ISC_REQ_EXTENDED_ERROR | ISC_REQ_ALLOCATE_MEMORY | ISC_REQ_STREAM)

static int tls_backend_ready(Buf* err) {
    (void)err;
    return 1;
}

static void tls_ss_error(Buf* err, const char* what, SECURITY_STATUS ss) {
    buf_fmt(err, "%s (0x%08lx)", what, (unsigned long)ss);
}

/* DER eines PEM-Blocks; free durch den Aufrufer */
static BYTE* tls_pem_der(const char* block, size_t len, DWORD* size) {
    DWORD n = 0;
    if (!CryptStringToBinaryA(block, (DWORD)len, CRYPT_STRING_BASE64HEADER, NULL, &n, NULL, NULL)) return NULL;
    BYTE* der = (BYTE*)malloc(n ? n : 1);
    if (!der) mem_oom();
    if (!CryptStringToBinaryA(block, (DWORD)len, CRYPT_STRING_BASE64HEADER, der, &n, NULL, NULL)) {
        free(der);
        return NULL;
    }
    *size = n;
    return der;
}

/* Alle Zertifikate eines PEM-Textes in einen neuen Speicher; first (wenn nicht NULL) bekommt das
 * erste auch einzeln. NULL, wenn sich eines nicht lesen lässt. */
static HCERTSTORE tls_store(const char* pem, PCCERT_CONTEXT* first, Buf* err) {
    HCERTSTORE store = CertOpenStore(CERT_STORE_PROV_MEMORY, 0, 0, 0, NULL);
    const char* blk;
    size_t len;
    while (store && pem_next(&pem, "CERTIFICATE", &blk, &len)) {
        DWORD n = 0, code = 0;
        BYTE* der = tls_pem_der(blk, len, &n);
        if (!der || !CertAddEncodedCertificateToStore(store, X509_ASN_ENCODING | PKCS_7_ASN_ENCODING, der, n, CERT_STORE_ADD_ALWAYS, first)) {
            code = GetLastError();
            buf_fmt(err, "invalid certificate (0x%08lx)", (unsigned long)code);
            free(der);
            CertCloseStore(store, 0);
            return NULL;
        }
        free(der);
        first = NULL;
    }
    if (!store) buf_fmt(err, "no certificate store (0x%08lx)", (unsigned long)GetLastError());
    return store;
}

/* Zugangsdaten einer Seite für TLS 1.2 und 1.3; ein älteres System kennt nur 1.2. Ein Server schickt
 * zu seinem Zertifikat die Kette aus dessen Speicher (SCH_CRED_MEMORY_STORE_CERT; sonst nur, was im
 * Speicher des Systems liegt) und stellt keine Sitzungskarten aus (tls_late). */
static SECURITY_STATUS tls_acquire(int server, PCCERT_CONTEXT* cert, CredHandle* cred) {
    ULONG use = server ? SECPKG_CRED_INBOUND : SECPKG_CRED_OUTBOUND;
    DWORD flags = SCH_USE_STRONG_CRYPTO | (server ? SCH_CRED_MEMORY_STORE_CERT | SCH_CRED_DISABLE_RECONNECTS
                                                  : SCH_CRED_MANUAL_CRED_VALIDATION | SCH_CRED_NO_DEFAULT_CREDS);
    TlsParams tp;
    memset(&tp, 0, sizeof tp);
    tp.grbitDisabledProtocols = ~(DWORD)(TLS_PROT_12 | TLS_PROT_13);
    TlsCreds tc;
    memset(&tc, 0, sizeof tc);
    tc.dwVersion = 5;   /* SCH_CREDENTIALS_VERSION */
    tc.cCreds = cert ? 1 : 0;
    tc.paCred = cert;
    tc.dwFlags = flags;
    tc.cTlsParameters = 1;
    tc.pTlsParameters = &tp;
    SECURITY_STATUS ss = AcquireCredentialsHandleW(NULL, (LPWSTR)UNISP_NAME_W, use, NULL, &tc, NULL, NULL, cred, NULL);
    if (ss == SEC_E_OK) return ss;
    SCHANNEL_CRED sc;
    memset(&sc, 0, sizeof sc);
    sc.dwVersion = SCHANNEL_CRED_VERSION;
    sc.cCreds = cert ? 1 : 0;
    sc.paCred = cert;
    sc.grbitEnabledProtocols = server ? SP_PROT_TLS1_2_SERVER : SP_PROT_TLS1_2_CLIENT;
    sc.dwFlags = flags;
    return AcquireCredentialsHandleW(NULL, (LPWSTR)UNISP_NAME_W, use, NULL, &sc, NULL, NULL, cred, NULL);
}

static RtTls* tls_client_new(const char* host, const char* trusted, Buf* err) {
    RtTls* t = (RtTls*)calloc(1, sizeof(RtTls));
    if (!t) mem_oom();
    if (trusted && trusted[0]) {
        t->roots = tls_store(trusted, NULL, err);
        if (!t->roots) {
            tls_free(t);
            return NULL;
        }
    }
    SECURITY_STATUS ss = tls_acquire(0, NULL, &t->cred);
    if (ss != SEC_E_OK) {
        tls_ss_error(err, "no TLS credentials", ss);
        tls_free(t);
        return NULL;
    }
    t->own_cred = 1;
    t->host = u8w(host);
    return t;
}

static RtTls* tls_server_new(RtTlsSrv* srv, Buf* err) {
    (void)err;
    RtTls* t = (RtTls*)calloc(1, sizeof(RtTls));
    if (!t) mem_oom();
    t->server = 1;
    InterlockedIncrement(&srv->refs);
    t->srv = srv;
    t->cred = srv->cred;
    return t;
}

/* Hat das Zertifikat einen IP-Eintrag für diese Adresse? Windows genügte auch ein DNS-Eintrag mit
 * demselben Text (R-13.82). */
static int tls_names_address(PCCERT_CONTEXT pc, const BYTE* ip, DWORD n) {
    PCERT_EXTENSION ext = CertFindExtension(szOID_SUBJECT_ALT_NAME2, pc->pCertInfo->cExtension, pc->pCertInfo->rgExtension);
    CERT_ALT_NAME_INFO* names = NULL;
    DWORD size = 0;
    int found = 0;
    if (!ext || !CryptDecodeObjectEx(X509_ASN_ENCODING | PKCS_7_ASN_ENCODING, X509_ALTERNATE_NAME, ext->Value.pbData, ext->Value.cbData,
                                     CRYPT_DECODE_ALLOC_FLAG, NULL, &names, &size)) return 0;
    for (DWORD i = 0; i < names->cAltEntry; i++) {
        CERT_ALT_NAME_ENTRY* e = &names->rgAltEntry[i];
        if (e->dwAltNameChoice == CERT_ALT_NAME_IP_ADDRESS && e->IPAddress.cbData == n && !memcmp(e->IPAddress.pbData, ip, n)) found = 1;
    }
    LocalFree(names);
    return found;
}

static int tls_chain_ok(PCCERT_CONTEXT pc, const wchar_t* host, HCERTCHAINENGINE engine, HCERTSTORE more, DWORD* code) {
    CERT_CHAIN_PARA cp;
    memset(&cp, 0, sizeof cp);
    cp.cbSize = sizeof cp;
    LPSTR usage = (LPSTR)szOID_PKIX_KP_SERVER_AUTH;
    cp.RequestedUsage.dwType = USAGE_MATCH_TYPE_AND;
    cp.RequestedUsage.Usage.cUsageIdentifier = 1;
    cp.RequestedUsage.Usage.rgpszUsageIdentifier = &usage;
    PCCERT_CHAIN_CONTEXT chain = NULL;
    if (!CertGetCertificateChain(engine, pc, NULL, more, &cp, 0, NULL, &chain)) {
        *code = GetLastError();
        return 0;
    }
    HTTPSPolicyCallbackData ssl;
    memset(&ssl, 0, sizeof ssl);
    ssl.cbStruct = sizeof ssl;
    ssl.dwAuthType = AUTHTYPE_SERVER;
    ssl.pwszServerName = (wchar_t*)host;
    CERT_CHAIN_POLICY_PARA pp;
    memset(&pp, 0, sizeof pp);
    pp.cbSize = sizeof pp;
    pp.pvExtraPolicyPara = &ssl;
    CERT_CHAIN_POLICY_STATUS ps;
    memset(&ps, 0, sizeof ps);
    ps.cbSize = sizeof ps;
    BOOL ok = CertVerifyCertificateChainPolicy(CERT_CHAIN_POLICY_SSL, chain, &pp, &ps);
    CertFreeCertificateChain(chain);
    *code = ok ? ps.dwError : GetLastError();
    BYTE ip[16];
    DWORD size = InetPtonW(AF_INET, host, ip) == 1 ? 4 : InetPtonW(AF_INET6, host, ip) == 1 ? 16 : 0;
    if (*code == 0 && size && !tls_names_address(pc, ip, size)) *code = (DWORD)CERT_E_CN_NO_MATCH;
    return ok && *code == 0;
}

/* Endet die Kette, soweit sie sich mit more schließen lässt, an einem Anker aus roots? Das sagen hier
 * nur die Namen, geprüft ist damit nichts. */
static int tls_anchored(PCCERT_CONTEXT pc, HCERTSTORE more, HCERTSTORE roots) {
    PCCERT_CONTEXT c = CertDuplicateCertificateContext(pc);
    int self = 0;
    for (int i = 0; c && !self && i < 16; i++) {
        DWORD flags = 0;
        PCCERT_CONTEXT up = CertGetIssuerCertificateFromStore(more, c, NULL, &flags);
        self = !up && GetLastError() == (DWORD)CRYPT_E_SELF_SIGNED;
        if (self) break;
        CertFreeCertificateContext(c);
        c = up;
    }
    PCCERT_CONTEXT anchor = self ? CertFindCertificateInStore(roots, X509_ASN_ENCODING | PKCS_7_ASN_ENCODING, 0, CERT_FIND_EXISTING, c, NULL) : NULL;
    int found = anchor != NULL;
    if (anchor) CertFreeCertificateContext(anchor);
    if (c) CertFreeCertificateContext(c);
    return found;
}

/* Kette und Name gegen die Stellen aus trust; *code bleibt 0, wenn sich das nicht prüfen lässt */
static int tls_trust_ok(RtTls* t, PCCERT_CONTEXT pc, HCERTSTORE more, DWORD* code) {
    CERT_CHAIN_ENGINE_CONFIG cfg;
    memset(&cfg, 0, sizeof cfg);
    cfg.cbSize = sizeof cfg;
    cfg.hExclusiveRoot = t->roots;
    HCERTCHAINENGINE engine = NULL;
    *code = 0;
    if (!CertCreateCertificateChainEngine(&cfg, &engine)) return 0;
    int ok = tls_chain_ok(pc, t->host, engine, more, code);
    CertFreeCertificateChainEngine(engine);
    return ok;
}

/* R-13.82: Kette und Name gegen den Speicher des Systems oder gegen die Stellen aus trust. Anker
 * sind nur selbst signierte Zertifikate (R-13.81); die übrigen helfen, die Kette zu schließen.
 * Endet die Kette an einer Stelle aus trust, kommt diese Prüfung zuerst: Findet Windows in seinem
 * Speicher keine Wurzel, fragt es, ob der Rechner am Netz ist, und diese Abfrage stellen alle Prozesse
 * nacheinander. Auf einem ausgelasteten Rechner dauert sie Sekunden, und ein Server aus Cres wartet
 * höchstens 10 auf den Handshake (R-13.83).
 * 1 gut, -1 abgelehnt, 0 es ist noch keines da (mit must ein Fehler). */
static int tls_verify(RtTls* t, int must, Buf* err) {
    PCCERT_CONTEXT pc = NULL;
    SECURITY_STATUS ss = QueryContextAttributesW(&t->ctx, SECPKG_ATTR_REMOTE_CERT_CONTEXT, &pc);
    if (ss != SEC_E_OK || !pc) {
        if (!must) return 0;
        tls_ss_error(err, "the server sent no certificate", ss);
        return -1;
    }
    HCERTSTORE more = t->roots ? CertOpenStore(CERT_STORE_PROV_COLLECTION, 0, 0, 0, NULL) : NULL;
    if (more) {
        CertAddStoreToCollection(more, pc->hCertStore, 0, 0);
        CertAddStoreToCollection(more, t->roots, 0, 0);
    }
    DWORD code = 0, own = 0;
    int first = more && tls_anchored(pc, more, t->roots);
    int ok = first && tls_trust_ok(t, pc, more, &own);
    if (!ok) ok = tls_chain_ok(pc, t->host, NULL, pc->hCertStore, &code);
    if (!ok && more) {
        if (!first) ok = tls_trust_ok(t, pc, more, &own);
        if (own && (code == (DWORD)CERT_E_UNTRUSTEDROOT || code == (DWORD)CERT_E_CHAINING)) code = own;
    }
    if (more) CertCloseStore(more, 0);
    CertFreeCertificateContext(pc);
    if (!ok) {
        const char* why = code == (DWORD)CERT_E_CN_NO_MATCH ? "certificate does not match the host name"
                        : code == (DWORD)CERT_E_UNTRUSTEDROOT || code == (DWORD)CERT_E_CHAINING ? "certificate is not trusted"
                        : code == (DWORD)CERT_E_EXPIRED ? "certificate has expired"
                        : "certificate verification failed";
        buf_fmt(err, "%s (0x%08lx)", why, (unsigned long)code);
    }
    return ok ? 1 : -1;
}

/* Ein Aufruf von SChannel: Handshake, Meldungen danach und Abschied; in: Eingabe oder NULL */
static SECURITY_STATUS tls_call(RtTls* t, SecBufferDesc* in, TBuf* out) {
    SecBuffer o;
    o.cbBuffer = 0;
    o.BufferType = SECBUFFER_TOKEN;
    o.pvBuffer = NULL;
    SecBufferDesc od = { SECBUFFER_VERSION, 1, &o };
    unsigned long got = 0;
    CtxtHandle* ctx = t->has_ctx ? &t->ctx : NULL;
    SECURITY_STATUS ss = t->server
        ? AcceptSecurityContext(&t->cred, ctx, in, TLS_ASC, 0, ctx ? NULL : &t->ctx, &od, &got, NULL)
        : InitializeSecurityContextW(&t->cred, ctx, t->host, TLS_ISC | (t->asked ? ISC_REQ_USE_SUPPLIED_CREDS : 0), 0, 0, in, 0, ctx ? NULL : &t->ctx, &od, &got, NULL);
    if (o.pvBuffer) {
        tbuf_add(out, o.pvBuffer, o.cbBuffer);
        FreeContextBuffer(o.pvBuffer);
    }
    return ss;
}

/* Reicht t->in an SChannel weiter; was es nicht braucht, bleibt darin */
static SECURITY_STATUS tls_token(RtTls* t, TBuf* out) {
    SecBuffer b[2];
    b[0].cbBuffer = (unsigned long)t->in.n;
    b[0].BufferType = SECBUFFER_TOKEN;
    b[0].pvBuffer = t->in.p;
    b[1].cbBuffer = 0;
    b[1].BufferType = SECBUFFER_EMPTY;
    b[1].pvBuffer = NULL;
    SecBufferDesc d = { SECBUFFER_VERSION, 2, b };
    int first = !t->server && !t->has_ctx;      /* der erste Aufruf des Clients liest nichts */
    SECURITY_STATUS ss = tls_call(t, first ? NULL : &d, out);
    if (ss == SEC_I_INCOMPLETE_CREDENTIALS && !t->asked) {
        t->asked = 1;                           /* noch einmal mit derselben Eingabe */
        return tls_token(t, out);
    }
    if (ss == SEC_E_OK || ss == SEC_I_CONTINUE_NEEDED) {
        t->has_ctx = 1;
        if (!first) tbuf_drop(&t->in, b[1].BufferType == SECBUFFER_EXTRA ? t->in.n - (int64_t)b[1].cbBuffer : t->in.n);
    }
    return ss;
}

static int tls_step(RtTls* t, const unsigned char* in, int64_t n, TBuf* out, Buf* err) {
    tbuf_add(&t->in, in, n);
    for (;;) {
        if (t->in.n == 0 && (t->server || t->has_ctx)) return 0;
        int64_t before = out->n;
        SECURITY_STATUS ss = tls_token(t, out);
        if (ss == SEC_E_INCOMPLETE_MESSAGE) return 0;
        if (ss != SEC_E_OK && ss != SEC_I_CONTINUE_NEEDED) {
            tls_ss_error(err, ss == SEC_E_ALGORITHM_MISMATCH ? "no common TLS version or cipher" : "TLS handshake failed", ss);
            return -1;
        }
        if (!t->server && !t->checked) {
            /* erst prüfen, dann antworten: Sonst wäre der Handshake für den Server fertig */
            int good = tls_verify(t, ss == SEC_E_OK, err);
            if (good < 0) {
                out->n = before;
                return -1;
            }
            t->checked = good;
        }
        if (ss == SEC_I_CONTINUE_NEEDED) continue;
        ss = QueryContextAttributesW(&t->ctx, SECPKG_ATTR_STREAM_SIZES, &t->sizes);
        if (ss != SEC_E_OK) {
            tls_ss_error(err, "no stream sizes", ss);
            return -1;
        }
        SecPkgContext_ConnectionInfo ci;
        memset(&ci, 0, sizeof ci);
        if (QueryContextAttributesW(&t->ctx, SECPKG_ATTR_CONNECTION_INFO, &ci) == SEC_E_OK) t->v13 = (ci.dwProtocol & TLS_PROT_13) != 0;
        t->late = t->v13 && !t->server;
        t->done = 1;
        return 1;
    }
}

static int tls_dec(RtTls* t, const unsigned char* in, int64_t n, TBuf* plain, TBuf* out, int* closed, Buf* err) {
    tbuf_add(&t->in, in, n);
    if (t->in.n > 0) t->late = 0;
    while (t->in.n > 0) {
        if (t->more) {
            /* TLS 1.3: eine Sitzungskarte oder neue Schlüssel; eine Antwort kommt nach out */
            SECURITY_STATUS ss = tls_token(t, out);
            if (ss == SEC_E_INCOMPLETE_MESSAGE) return 0;
            if (ss == SEC_I_CONTINUE_NEEDED) continue;
            if (ss != SEC_E_OK) {
                tls_ss_error(err, "could not decrypt", ss);
                return -1;
            }
            t->more = 0;
            continue;
        }
        SecBuffer b[4];
        b[0].cbBuffer = (unsigned long)t->in.n;
        b[0].BufferType = SECBUFFER_DATA;
        b[0].pvBuffer = t->in.p;
        for (int i = 1; i < 4; i++) {
            b[i].cbBuffer = 0;
            b[i].BufferType = SECBUFFER_EMPTY;
            b[i].pvBuffer = NULL;
        }
        SecBufferDesc d = { SECBUFFER_VERSION, 4, b };
        SECURITY_STATUS ss = DecryptMessage(&t->ctx, &d, 0, NULL);
        if (ss == SEC_E_INCOMPLETE_MESSAGE) return 0;
        if (ss == SEC_I_CONTEXT_EXPIRED) {
            *closed = 1;
            t->in.n = 0;
            return 0;
        }
        int again = ss == SEC_I_RENEGOTIATE && t->v13;
        if (ss != SEC_E_OK && !again) {
            tls_ss_error(err, ss == SEC_I_RENEGOTIATE ? "renegotiation is not supported" : "could not decrypt", ss);
            return -1;
        }
        int64_t extra = 0;
        for (int i = 1; i < 4; i++) {
            if (b[i].BufferType == SECBUFFER_DATA && !again) tbuf_add(plain, b[i].pvBuffer, b[i].cbBuffer);
            if (b[i].BufferType == SECBUFFER_EXTRA) extra = b[i].cbBuffer;
        }
        tbuf_drop(&t->in, t->in.n - extra);
        t->more = again && extra > 0;
    }
    return 0;
}

static int tls_enc(RtTls* t, const char* p, int64_t n, TBuf* out, Buf* err) {
    unsigned long hdr = t->sizes.cbHeader, trl = t->sizes.cbTrailer, max = t->sizes.cbMaximumMessage;
    while (n > 0) {
        unsigned long chunk = n > (int64_t)max ? max : (unsigned long)n;
        unsigned char* buf = tbuf_room(out, (int64_t)hdr + chunk + trl);
        memcpy(buf + hdr, p, chunk);
        SecBuffer b[4];
        b[0].cbBuffer = hdr;
        b[0].BufferType = SECBUFFER_STREAM_HEADER;
        b[0].pvBuffer = buf;
        b[1].cbBuffer = chunk;
        b[1].BufferType = SECBUFFER_DATA;
        b[1].pvBuffer = buf + hdr;
        b[2].cbBuffer = trl;
        b[2].BufferType = SECBUFFER_STREAM_TRAILER;
        b[2].pvBuffer = buf + hdr + chunk;
        b[3].cbBuffer = 0;
        b[3].BufferType = SECBUFFER_EMPTY;
        b[3].pvBuffer = NULL;
        SecBufferDesc d = { SECBUFFER_VERSION, 4, b };
        SECURITY_STATUS ss = EncryptMessage(&t->ctx, 0, &d, 0);
        if (ss != SEC_E_OK) {
            tls_ss_error(err, "could not encrypt", ss);
            return -1;
        }
        out->n += (int64_t)b[0].cbBuffer + b[1].cbBuffer + b[2].cbBuffer;
        p += chunk;
        n -= chunk;
    }
    return 0;
}

static void tls_shutdown(RtTls* t, TBuf* out) {
    if (!t->done) return;
    DWORD type = SCHANNEL_SHUTDOWN;
    SecBuffer b;
    b.cbBuffer = sizeof type;
    b.BufferType = SECBUFFER_TOKEN;
    b.pvBuffer = &type;
    SecBufferDesc d = { SECBUFFER_VERSION, 1, &b };
    if (ApplyControlToken(&t->ctx, &d) == SEC_E_OK) (void)tls_call(t, NULL, out);
}

static void tls_free(RtTls* t) {
    if (!t) return;
    if (t->has_ctx) DeleteSecurityContext(&t->ctx);
    if (t->own_cred) FreeCredentialsHandle(&t->cred);
    if (t->roots) CertCloseStore(t->roots, 0);
    tls_srv_free(t->srv);
    xfree(t->host);
    tbuf_free(&t->in);
    free(t);
}

static volatile LONG tls_key_count = 0;

static RtTlsSrv* tls_srv_new(const char* cert, const char* key, Buf* err) {
    RtTlsSrv* s = (RtTlsSrv*)calloc(1, sizeof(RtTlsSrv));
    if (!s) mem_oom();
    s->refs = 1;
    /* Das erste Zertifikat ist das eigene, die übrigen schickt SChannel als seine Kette mit (R-13.81) */
    s->store = tls_store(cert, &s->cert, err);
    if (!s->store || !s->cert) {
        if (s->store) buf_str(err, "no certificate");
        tls_srv_free(s);
        return NULL;
    }
    const char* pos = key;
    const char* blk;
    size_t len;
    DWORD n = 0;
    BYTE* der = NULL;
    if (!pem_next(&pos, "PRIVATE KEY", &blk, &len) || !(der = tls_pem_der(blk, len, &n))) {
        tls_srv_free(s);
        buf_str(err, "invalid private key");
        return NULL;
    }
    /* SChannel liest den Schlüssel in einem anderen Prozess: er wird unter einem Namen gespeichert
     * und mit dem Listener und seiner letzten Verbindung gelöscht */
    swprintf(s->key, 80, L"cres-tls-%lu-%ld", (unsigned long)GetCurrentProcessId(), (long)InterlockedIncrement(&tls_key_count));
    NCRYPT_PROV_HANDLE prov = 0;
    NCRYPT_KEY_HANDLE kh = 0;
    SECURITY_STATUS ss = NCryptOpenStorageProvider(&prov, MS_KEY_STORAGE_PROVIDER, 0);
    if (ss == ERROR_SUCCESS) {
        NCryptBuffer nb;
        nb.cbBuffer = (ULONG)((wcslen(s->key) + 1) * sizeof(wchar_t));
        nb.BufferType = NCRYPTBUFFER_PKCS_KEY_NAME;
        nb.pvBuffer = s->key;
        NCryptBufferDesc nd = { NCRYPTBUFFER_VERSION, 1, &nb };
        ss = NCryptImportKey(prov, 0, NCRYPT_PKCS8_PRIVATE_KEY_BLOB, &nd, &kh, der, n, NCRYPT_OVERWRITE_KEY_FLAG);
        if (kh) NCryptFreeObject(kh);
        NCryptFreeObject(prov);
    }
    free(der);
    if (ss != ERROR_SUCCESS) {
        s->key[0] = 0;
        tls_srv_free(s);
        buf_fmt(err, "invalid private key (0x%08lx)", (unsigned long)ss);
        return NULL;
    }
    CRYPT_KEY_PROV_INFO kpi;
    memset(&kpi, 0, sizeof kpi);
    kpi.pwszContainerName = s->key;
    kpi.pwszProvName = (LPWSTR)MS_KEY_STORAGE_PROVIDER;
    CertSetCertificateContextProperty(s->cert, CERT_KEY_PROV_INFO_PROP_ID, 0, &kpi);
    /* passt der Schlüssel zum Zertifikat? */
    HCRYPTPROV_OR_NCRYPT_KEY_HANDLE kk = 0;
    DWORD spec = 0;
    BOOL free_kk = FALSE;
    if (!CryptAcquireCertificatePrivateKey(s->cert, CRYPT_ACQUIRE_COMPARE_KEY_FLAG | CRYPT_ACQUIRE_ONLY_NCRYPT_KEY_FLAG | CRYPT_ACQUIRE_SILENT_FLAG, NULL, &kk, &spec, &free_kk)) {
        DWORD e = GetLastError();
        tls_srv_free(s);
        buf_fmt(err, "private key does not match the certificate (0x%08lx)", (unsigned long)e);
        return NULL;
    }
    if (free_kk && kk) NCryptFreeObject(kk);
    ss = tls_acquire(1, &s->cert, &s->cred);
    if (ss != SEC_E_OK) {
        tls_srv_free(s);
        tls_ss_error(err, "no TLS server credentials", ss);
        return NULL;
    }
    s->has_cred = 1;
    return s;
}

static void tls_srv_free(RtTlsSrv* s) {
    if (!s || InterlockedDecrement(&s->refs) > 0) return;
    if (s->has_cred) FreeCredentialsHandle(&s->cred);
    if (s->cert) CertFreeCertificateContext(s->cert);
    if (s->store) CertCloseStore(s->store, 0);
    if (s->key[0]) {
        NCRYPT_PROV_HANDLE prov = 0;
        NCRYPT_KEY_HANDLE kh = 0;
        if (NCryptOpenStorageProvider(&prov, MS_KEY_STORAGE_PROVIDER, 0) == ERROR_SUCCESS) {
            if (NCryptOpenKey(prov, &kh, s->key, 0, 0) == ERROR_SUCCESS) NCryptDeleteKey(kh, 0);
            NCryptFreeObject(prov);
        }
    }
    free(s);
}

#else
/* ================================================================ OpenSSL 3 über dlopen */
#include <dlfcn.h>

typedef struct ssl_st SSL;
typedef struct ssl_ctx_st SSL_CTX;
typedef struct bio_st BIO;
typedef struct x509_st X509;
typedef struct evp_pkey_st EVP_PKEY;
typedef struct ssl_method_st SSL_METHOD;
typedef struct bio_method_st BIO_METHOD;
typedef struct x509_store_st X509_STORE;
typedef struct X509_VERIFY_PARAM_st X509_VERIFY_PARAM;

#define OSSL_FUNCS \
    F(const SSL_METHOD*, TLS_client_method, (void)) \
    F(const SSL_METHOD*, TLS_server_method, (void)) \
    F(SSL_CTX*, SSL_CTX_new, (const SSL_METHOD*)) \
    F(void, SSL_CTX_free, (SSL_CTX*)) \
    F(long, SSL_CTX_ctrl, (SSL_CTX*, int, long, void*)) \
    F(void, SSL_CTX_set_verify, (SSL_CTX*, int, void*)) \
    F(int, SSL_CTX_set_default_verify_paths, (SSL_CTX*)) \
    F(X509_STORE*, SSL_CTX_get_cert_store, (const SSL_CTX*)) \
    F(int, SSL_CTX_use_certificate, (SSL_CTX*, X509*)) \
    F(int, SSL_CTX_use_PrivateKey, (SSL_CTX*, EVP_PKEY*)) \
    F(int, SSL_CTX_check_private_key, (const SSL_CTX*)) \
    F(int, SSL_CTX_set_num_tickets, (SSL_CTX*, size_t)) \
    F(uint64_t, SSL_CTX_set_options, (SSL_CTX*, uint64_t)) \
    F(SSL*, SSL_new, (SSL_CTX*)) \
    F(void, SSL_free, (SSL*)) \
    F(void, SSL_set_bio, (SSL*, BIO*, BIO*)) \
    F(void, SSL_set_connect_state, (SSL*)) \
    F(void, SSL_set_accept_state, (SSL*)) \
    F(int, SSL_do_handshake, (SSL*)) \
    F(int, SSL_read, (SSL*, void*, int)) \
    F(int, SSL_write, (SSL*, const void*, int)) \
    F(int, SSL_get_error, (const SSL*, int)) \
    F(int, SSL_shutdown, (SSL*)) \
    F(int, SSL_version, (const SSL*)) \
    F(long, SSL_ctrl, (SSL*, int, long, void*)) \
    F(int, SSL_set1_host, (SSL*, const char*)) \
    F(long, SSL_get_verify_result, (const SSL*)) \
    F(X509_VERIFY_PARAM*, SSL_get0_param, (SSL*)) \
    F(int, X509_VERIFY_PARAM_set1_ip_asc, (X509_VERIFY_PARAM*, const char*)) \
    F(const BIO_METHOD*, BIO_s_mem, (void)) \
    F(BIO*, BIO_new, (const BIO_METHOD*)) \
    F(BIO*, BIO_new_mem_buf, (const void*, int)) \
    F(int, BIO_free, (BIO*)) \
    F(int, BIO_read, (BIO*, void*, int)) \
    F(int, BIO_write, (BIO*, const void*, int)) \
    F(long, BIO_ctrl, (BIO*, int, long, void*)) \
    F(X509*, PEM_read_bio_X509, (BIO*, X509**, void*, void*)) \
    F(EVP_PKEY*, PEM_read_bio_PrivateKey, (BIO*, EVP_PKEY**, void*, void*)) \
    F(void, X509_free, (X509*)) \
    F(void, EVP_PKEY_free, (EVP_PKEY*)) \
    F(int, X509_STORE_add_cert, (X509_STORE*, X509*)) \
    F(void, ERR_clear_error, (void)) \
    F(unsigned long, ERR_get_error, (void)) \
    F(void, ERR_error_string_n, (unsigned long, char*, size_t)) \
    F(const char*, X509_verify_cert_error_string, (long))

#define F(ret, name, args) static ret (*o_##name) args;
OSSL_FUNCS
#undef F

static RtMutex ossl_mu = RT_MUTEX_INIT;
static int ossl_state = 0; /* 0 ungeladen, 1 bereit, -1 fehlt */
static char ossl_missing[160];

static int tls_backend_ready(Buf* err) {
    mu_lock(&ossl_mu);
    if (ossl_state == 0) {
        const char* names[] = { "libssl.so.3", "libssl.3.dylib", "libssl.so", NULL };
        void* h = NULL;
        for (int i = 0; names[i] && !h; i++) h = dlopen(names[i], RTLD_NOW | RTLD_GLOBAL);
        ossl_state = 1;
        if (!h) {
            snprintf(ossl_missing, sizeof ossl_missing, "OpenSSL 3 (libssl.so.3) could not be loaded");
            ossl_state = -1;
        }
#define F(ret, name, args)                                                              \
        if (ossl_state == 1) {                                                          \
            o_##name = (ret(*) args)dlsym(h, #name);                                    \
            if (!o_##name) {                                                            \
                snprintf(ossl_missing, sizeof ossl_missing, "OpenSSL lacks %s", #name); \
                ossl_state = -1;                                                        \
            }                                                                           \
        }
        OSSL_FUNCS
#undef F
    }
    int ok = ossl_state == 1;
    mu_unlock(&ossl_mu);
    if (!ok) buf_str(err, ossl_missing);
    return ok;
}

struct RtTls {
    int server, done;
    int late;     /* siehe tls_late */
    SSL_CTX* ctx; /* nur beim Client eigen */
    SSL* ssl;
    BIO* rb;
    BIO* wb;
};

struct RtTlsSrv {
    SSL_CTX* ctx;
};

static void ossl_error(Buf* err, const char* what) {
    unsigned long e = o_ERR_get_error();
    if (e) {
        char text[256];
        o_ERR_error_string_n(e, text, sizeof text);
        buf_fmt(err, "%s: %s", what, text);
    } else {
        buf_str(err, what);
    }
    o_ERR_clear_error();
}

static void ossl_drain(RtTls* t, TBuf* out) {
    char tmp[16384];
    for (;;) {
        int n = o_BIO_read(t->wb, tmp, sizeof tmp);
        if (n <= 0) break;
        tbuf_add(out, tmp, n);
    }
}

/* Was nur wie eine Adresse aussieht (::1%1, 127.0.0.0377), ist ein Rechnername: OpenSSL nähme es nicht als
 * Adresse an, und das Zertifikat bliebe ungeprüft. */
static int ossl_is_ip(const char* host) {
    unsigned char ip[16];
    return inet_pton(AF_INET, host, ip) == 1 || inet_pton(AF_INET6, host, ip) == 1;
}

/* R-13.82: keine neue Aushandlung in TLS 1.2, als Server auch dort keine Sitzungskarten */
#define OSSL_NO_TICKET ((uint64_t)1 << 14)        /* SSL_OP_NO_TICKET */
#define OSSL_NO_RENEGOTIATION ((uint64_t)1 << 30) /* SSL_OP_NO_RENEGOTIATION */

static RtTls* ossl_session(SSL_CTX* ctx, int server, Buf* err) {
    RtTls* t = (RtTls*)calloc(1, sizeof(RtTls));
    if (!t) mem_oom();
    t->server = server;
    t->ssl = o_SSL_new(ctx);
    t->rb = o_BIO_new(o_BIO_s_mem());
    t->wb = o_BIO_new(o_BIO_s_mem());
    if (!t->ssl || !t->rb || !t->wb) {
        ossl_error(err, "no TLS session");
        tls_free(t);
        return NULL;
    }
    o_SSL_set_bio(t->ssl, t->rb, t->wb);
    if (server) o_SSL_set_accept_state(t->ssl);
    else o_SSL_set_connect_state(t->ssl);
    return t;
}

static RtTls* tls_client_new(const char* host, const char* trusted, Buf* err) {
    o_ERR_clear_error();
    SSL_CTX* ctx = o_SSL_CTX_new(o_TLS_client_method());
    if (!ctx) {
        ossl_error(err, "no TLS context");
        return NULL;
    }
    o_SSL_CTX_ctrl(ctx, 123 /* SSL_CTRL_SET_MIN_PROTO_VERSION */, 0x0303 /* TLS1_2_VERSION */, NULL);
    o_SSL_CTX_set_options(ctx, OSSL_NO_RENEGOTIATION);
    o_SSL_CTX_set_verify(ctx, 1 /* SSL_VERIFY_PEER */, NULL);
    o_SSL_CTX_set_default_verify_paths(ctx);
    X509_STORE* store = o_SSL_CTX_get_cert_store(ctx);
    const char* pos = trusted ? trusted : "";
    const char* blk;
    size_t len;
    while (pem_next(&pos, "CERTIFICATE", &blk, &len)) {
        BIO* b = o_BIO_new_mem_buf(blk, (int)len);
        X509* x = b ? o_PEM_read_bio_X509(b, NULL, NULL, NULL) : NULL;
        if (b) o_BIO_free(b);
        if (!x) {
            ossl_error(err, "invalid certificate in trust");
            o_SSL_CTX_free(ctx);
            return NULL;
        }
        o_X509_STORE_add_cert(store, x);
        o_X509_free(x);
    }
    o_ERR_clear_error();
    RtTls* t = ossl_session(ctx, 0, err);
    if (!t) {
        o_SSL_CTX_free(ctx);
        return NULL;
    }
    t->ctx = ctx;
    int named;
    if (ossl_is_ip(host)) {
        named = o_X509_VERIFY_PARAM_set1_ip_asc(o_SSL_get0_param(t->ssl), host) == 1;
    } else {
        named = o_SSL_ctrl(t->ssl, 55 /* SSL_CTRL_SET_TLSEXT_HOSTNAME */, 0, (void*)host) == 1;
        named = o_SSL_set1_host(t->ssl, host) == 1 && named;
    }
    if (!named) {
        /* ohne Namen prüfte OpenSSL nur die Kette */
        ossl_error(err, "invalid host name");
        tls_free(t);
        return NULL;
    }
    return t;
}

static RtTlsSrv* tls_srv_new(const char* cert, const char* key, Buf* err) {
    o_ERR_clear_error();
    SSL_CTX* ctx = o_SSL_CTX_new(o_TLS_server_method());
    if (!ctx) {
        ossl_error(err, "no TLS context");
        return NULL;
    }
    o_SSL_CTX_ctrl(ctx, 123, 0x0303, NULL);
    o_SSL_CTX_set_options(ctx, OSSL_NO_RENEGOTIATION | OSSL_NO_TICKET);
    o_SSL_CTX_set_num_tickets(ctx, 0);      /* auch in TLS 1.3 keine Sitzungskarten (tls_late) */
    const char* pos = cert;
    const char* blk;
    size_t len;
    int count = 0;
    while (pem_next(&pos, "CERTIFICATE", &blk, &len)) {
        BIO* b = o_BIO_new_mem_buf(blk, (int)len);
        X509* x = b ? o_PEM_read_bio_X509(b, NULL, NULL, NULL) : NULL;
        if (b) o_BIO_free(b);
        if (!x) {
            ossl_error(err, "invalid certificate");
            o_SSL_CTX_free(ctx);
            return NULL;
        }
        if (count++ == 0) {
            o_SSL_CTX_use_certificate(ctx, x);
            o_X509_free(x);
        } else {
            o_SSL_CTX_ctrl(ctx, 14 /* SSL_CTRL_EXTRA_CHAIN_CERT */, 0, x);
        }
    }
    pos = key;
    EVP_PKEY* k = NULL;
    if (pem_next(&pos, "PRIVATE KEY", &blk, &len)) {
        BIO* b = o_BIO_new_mem_buf(blk, (int)len);
        k = b ? o_PEM_read_bio_PrivateKey(b, NULL, NULL, NULL) : NULL;
        if (b) o_BIO_free(b);
    }
    if (!count || !k) {
        ossl_error(err, count ? "invalid private key" : "no certificate");
        if (k) o_EVP_PKEY_free(k);
        o_SSL_CTX_free(ctx);
        return NULL;
    }
    o_SSL_CTX_use_PrivateKey(ctx, k);
    o_EVP_PKEY_free(k);
    if (o_SSL_CTX_check_private_key(ctx) != 1) {
        o_ERR_clear_error();
        buf_str(err, "private key does not match the certificate");
        o_SSL_CTX_free(ctx);
        return NULL;
    }
    RtTlsSrv* s = (RtTlsSrv*)calloc(1, sizeof(RtTlsSrv));
    if (!s) mem_oom();
    s->ctx = ctx;
    return s;
}

static RtTls* tls_server_new(RtTlsSrv* srv, Buf* err) {
    o_ERR_clear_error();
    return ossl_session(srv->ctx, 1, err);
}

static int tls_step(RtTls* t, const unsigned char* in, int64_t n, TBuf* out, Buf* err) {
    if (n > 0) o_BIO_write(t->rb, in, (int)n);
    o_ERR_clear_error();
    int r = o_SSL_do_handshake(t->ssl);
    ossl_drain(t, out);
    if (r == 1) {
        t->late = !t->server && o_SSL_version(t->ssl) >= 0x0304 /* TLS1_3_VERSION */;
        t->done = 1;
        return 1;
    }
    int e = o_SSL_get_error(t->ssl, r);
    if (e == 2 /* SSL_ERROR_WANT_READ */) return 0;
    long v = o_SSL_get_verify_result(t->ssl);
    if (!t->server && v != 0) {
        buf_fmt(err, "certificate verification failed: %s", o_X509_verify_cert_error_string(v));
        o_ERR_clear_error();
    } else {
        ossl_error(err, "TLS handshake failed");
    }
    return -1;
}

static int tls_dec(RtTls* t, const unsigned char* in, int64_t n, TBuf* plain, TBuf* out, int* closed, Buf* err) {
    if (n > 0) {
        o_BIO_write(t->rb, in, (int)n);
        t->late = 0;
    }
    char tmp[16384];
    o_ERR_clear_error();
    for (;;) {
        int r = o_SSL_read(t->ssl, tmp, sizeof tmp);
        if (r > 0) {
            tbuf_add(plain, tmp, r);
            continue;
        }
        int e = o_SSL_get_error(t->ssl, r);
        if (e == 2 /* WANT_READ */) break;
        if (e == 6 /* ZERO_RETURN */) {
            *closed = 1;
            break;
        }
        ossl_drain(t, out);
        ossl_error(err, "could not decrypt");
        return -1;
    }
    ossl_drain(t, out);
    return 0;
}

static int tls_enc(RtTls* t, const char* p, int64_t n, TBuf* out, Buf* err) {
    o_ERR_clear_error();
    while (n > 0) {
        int chunk = n > (1 << 20) ? (1 << 20) : (int)n;
        int r = o_SSL_write(t->ssl, p, chunk);
        if (r <= 0) {
            ossl_error(err, "could not encrypt");
            return -1;
        }
        ossl_drain(t, out);
        p += r;
        n -= r;
    }
    return 0;
}

static void tls_shutdown(RtTls* t, TBuf* out) {
    if (!t->done) return;
    o_SSL_shutdown(t->ssl);
    ossl_drain(t, out);
    o_ERR_clear_error();
}

static void tls_free(RtTls* t) {
    if (!t) return;
    if (t->ssl) o_SSL_free(t->ssl); /* gibt auch die BIOs frei */
    else {
        if (t->rb) o_BIO_free(t->rb);
        if (t->wb) o_BIO_free(t->wb);
    }
    if (t->ctx) o_SSL_CTX_free(t->ctx);
    free(t);
}

static void tls_srv_free(RtTlsSrv* s) {
    if (!s) return;
    if (s->ctx) o_SSL_CTX_free(s->ctx);
    free(s);
}
#endif

/* ================================================================ gemeinsam: Verbindungen */

/* Längste Zeit, die der Handshake einer angenommenen Verbindung dauern darf (R-13.83) */
#define TLS_ACCEPT_HANDSHAKE_NS (10LL * 1000000000LL)
/* so viele angefangene Handshakes hält ein Listener; weitere Verbindungen warten beim System */
#define TLS_HALF_MAX 100

static int tls_throw(const char* target, const char* what) {
    Buf m = { 0 };
    buf_fmt(&m, "%s: %s", target, what);
    rv a[2];
    a[0] = rt_str_c(m.p);
    a[1] = rt_str_c(target);
    xfree(m.p);
    rv ex;
    int st = rt_std_new(&ex, "cres.tls.TlsException", 2, a);
    if (st) return st;
    return rt_throw(ex);
}

/* Ein Server darf mit TLS 1.3 nach dem Ende des Handshakes noch Sitzungskarten schicken. Schließt der
 * Client vorher, antwortet sein System darauf mit einem RST, und der Server verliert, was er noch
 * nicht gelesen hat; das Schließen wartet deshalb kurz (net_finish). Ein Server aus Cres schickt keine. */
static int tls_late(RtNet* c) {
    return c->tls && c->tls->late;
}

/* Handshake eines Clients über s bis end: 1 fertig, 0 Zeit abgelaufen, -1 Fehler (err); *st für Abbruch */
static int tls_handshake_io(RtSock s, RtTls* t, int64_t end, Buf* err, int* st) {
    static const char closed[] = "connection closed during the handshake";
    unsigned char raw[16384];
    TBuf out = { 0 };
    int r = tls_step(t, NULL, 0, &out, err);
    for (;;) {
        if (out.n > 0) {
            int sent = 0;
            *st = net_send_all(s, out.p, out.n, end, &sent);
            out.n = 0;
            if (*st) r = -1;
            if (r < 0) break;
            if (sent < 0) {
                r = 0;
                break;
            }
            if (sent == 0) {
                buf_str(err, closed);
                r = -1;
            }
        }
        if (r != 0) break;
        int got = (int)recv(s, (char*)raw, (int)sizeof raw, 0);
        if (got > 0) {
            r = tls_step(t, raw, got, &out, err);
            continue;
        }
        if (got == 0 || !net_is_again(net_errno())) {
            buf_str(err, closed);
            r = -1;
            break;
        }
        int ready = 0;
        *st = net_wait(s, 0, end, &ready);
        if (*st) r = -1;
        if (*st || !ready) break;
    }
    tbuf_free(&out);
    return r;
}

/* Klartext aus gelesenen Bytes in den Puffer der Verbindung, mit dem Recht zu lesen. Ein Fehler
 * wartet, bis abgeholt ist, was davor richtig ankam (net_fill). */
static void tls_feed(RtNet* c, const unsigned char* raw, int64_t n) {
    Buf err = { 0 };
    int closed = 0;
    mu_lock(&c->mu);
    int r = tls_dec(c->tls, raw, n, &c->in, &c->out, &closed, &err);
    mu_unlock(&c->mu);
    if (closed) c->eof = 1;
    if (r < 0) c->fail = proc_strdup(err.p ? err.p : "TLS error");
    xfree(err.p);
    tls_push(c);
}

/* Sendet, was die Sitzung für die Gegenseite hat, mit dem Recht zu schreiben. *ok = 1 alles, 0 die
 * Verbindung ist zu Ende, -1 der Rest bleibt liegen: end ist erreicht (0: gar nicht warten). */
static int tls_flush(RtNet* c, int64_t end, int* ok) {
    unsigned char part[16384];
    *ok = 1;
    for (;;) {
        mu_lock(&c->mu);
        int64_t n = c->out.n < (int64_t)sizeof part ? c->out.n : (int64_t)sizeof part;
        if (n > 0) memcpy(part, c->out.p, (size_t)n);
        mu_unlock(&c->mu);
        if (n == 0) return ST_OK;
        int64_t w = net_send_some(c->s, part, n);
        mu_lock(&c->mu);
        tbuf_drop(&c->out, w < 0 ? c->out.n : w);
        mu_unlock(&c->mu);
        if (w > 0) continue;
        if (w < 0) {
            *ok = 0;
            return ST_OK;
        }
        int ready = 0;
        int st = end == 0 ? ST_OK : net_wait(c->s, 1, end, &ready);
        if (st) return st;
        if (!ready) {
            *ok = -1;
            return ST_OK;
        }
    }
}

/* Was die Sitzung beim Lesen zu senden bekam (neue Schlüssel, Meldungen), geht sofort hinaus, soweit
 * Platz ist. Schreibt gerade jemand, nimmt der es mit (net_write). */
static void tls_push(RtNet* c) {
    int ok = 1;
    while (ok > 0) {
        mu_lock(&c->mu);
        int mine = c->out.n > 0 && !c->writing && c->write_open;
        if (mine) c->writing = 1;
        mu_unlock(&c->mu);
        if (!mine) return;
        (void)tls_flush(c, 0, &ok);
        net_give(c, &c->writing);
    }
}

/* verschlüsselt senden, mit dem Recht zu schreiben (net_write) */
static int tls_write(RtNet* c, const char* p, int64_t n, int* ok) {
    int st = ST_OK;
    *ok = 1;
    while (n > 0 && !st && *ok) {
        int64_t part = n > 65536 ? 65536 : n;
        Buf err = { 0 };
        mu_lock(&c->mu);
        int r = tls_enc(c->tls, p, part, &c->out, &err);
        mu_unlock(&c->mu);
        xfree(err.p);
        p += part;
        n -= part;
        if (r < 0) *ok = 0;
        else st = tls_flush(c, INT64_MAX, ok);
    }
    return st;
}

/* R-13.84: das Ende der Schreibrichtung verschlüsselt melden (close_notify), mit dem Recht zu schreiben */
static int tls_close_notify(RtNet* c) {
    int ok;
    mu_lock(&c->mu);
    tls_shutdown(c->tls, &c->out);
    mu_unlock(&c->mu);
    return tls_flush(c, net_hurry() ? 0 : mono_nanos() + NET_LINGER_NS, &ok);
}

/* TlsSockets.connect (R-13.82) */
static int tls_connect(rv* out, const char* host, int64_t port, int64_t nanos, const char* trusted) {
    net_init();
    Buf target = { 0 }, err = { 0 };
    net_target(&target, host, port);
    int64_t end = net_deadline(nanos);
    RtTls* t = tls_backend_ready(&err) ? tls_client_new(host, trusted, &err) : NULL;
    RtSock s = RT_NO_SOCK;
    char peer[80] = "";
    int st = ST_OK, r = -1;
    if (t) {
        st = net_connect_raw(host, port, end, target.p, &s, peer, sizeof peer);
        r = st || s == RT_NO_SOCK ? 0 : tls_handshake_io(s, t, end, &err, &st);
    }
    *out = rv_null();
    if (!st && r > 0) {
        st = net_conn_object(out, s, target.p, peer, t);
    } else {
        tls_free(t);
        net_close_sock(s);
        if (!st && r < 0) st = tls_throw(target.p, err.p ? err.p : "TLS handshake failed");
    }
    xfree(target.p);
    xfree(err.p);
    return st;
}

/* TlsSockets.listen */
static int tls_listen(rv* out, const char* host, int64_t port, const char* cert, const char* key) {
    net_init();
    Buf target = { 0 }, err = { 0 };
    net_target(&target, host, port);
    RtTlsSrv* srv = tls_backend_ready(&err) ? tls_srv_new(cert, key, &err) : NULL;
    RtNet* l = NULL;
    int st = srv ? net_bind_id(host, port, 0, target.p, &l) : tls_throw(target.p, err.p ? err.p : "invalid certificate or key");
    if (l) {
        l->srv = srv;
        rv a[1];
        a[0] = rv_i64(l->id);
        st = rt_std_new(out, "cres.tls.TlsListener", 1, a);
        if (st) net_free(l->id);
    } else {
        tls_srv_free(srv);
    }
    xfree(target.p);
    xfree(err.p);
    return st;
}

/* Angenommene Verbindung, deren Handshake noch läuft (R-13.83) */
struct TlsHalf {
    RtSock s;
    RtTls* t;
    TBuf out;           /* noch zu senden */
    int done;
    char peer[80];
    int64_t limit;
    struct TlsHalf* next;
};

/* Schließt die angefangenen Verbindungen der Liste ab h */
static void tls_half_free(TlsHalf* h) {
    while (h) {
        TlsHalf* next = h->next;
        net_finish(h->s, 0, 0);
        net_close_sock(h->s);
        tls_free(h->t);
        tbuf_free(&h->out);
        free(h);
        h = next;
    }
}

/* Führt einen Handshake weiter, soweit es ohne Warten geht: 1 fertig, 0 wartet auf die Gegenseite,
 * -1 gescheitert oder über seiner Zeit */
static int tls_half_step(TlsHalf* h) {
    unsigned char raw[16384];
    int r = 0;
    for (;;) {
        int64_t w = 1;
        while (h->out.n > 0 && w > 0) {
            w = net_send_some(h->s, h->out.p, h->out.n);
            if (w > 0) tbuf_drop(&h->out, w);
        }
        if (r < 0 || w < 0) return -1;
        int wait = w == 0;
        if (!wait) {
            if (h->done) return 1;
            int got = (int)recv(h->s, (char*)raw, (int)sizeof raw, 0);
            if (got > 0) {
                Buf err = { 0 };
                r = tls_step(h->t, raw, got, &h->out, &err);
                xfree(err.p);
                h->done = r > 0;
                continue;
            }
            if (got == 0 || !net_is_again(net_errno())) return -1;
        }
        return mono_nanos() < h->limit ? 0 : -1;
    }
}

/* Die nächste Verbindung mit fertigem Handshake, mit dem Recht zu lesen; *result bleibt NULL nach
 * Ablauf von end. Die Handshakes laufen nebeneinander, damit ein schweigender Client die übrigen
 * nicht aufhält; wer am Ende noch nicht fertig ist, bleibt für den nächsten Aufruf im Listener. */
static int tls_accept_next(RtNet* l, int64_t end, TlsHalf** result) {
    RtPoll p[TLS_HALF_MAX + 1];
    int first = 1;
    out_flush();
    for (;;) {
        int n = 0;
        TlsHalf** last = &l->half;
        for (; *last; last = &(*last)->next) n++;
        while (n < TLS_HALF_MAX) {
            RtSock s;
            char peer[80];
            int st = net_accept_now(l, &s, peer, sizeof peer);
            if (st) return st;
            if (s == RT_NO_SOCK) break;
            Buf err = { 0 };
            RtTls* t = tls_server_new(l->srv, &err);
            xfree(err.p);
            if (!t) {
                net_close_sock(s);
                continue;
            }
            TlsHalf* h = (TlsHalf*)calloc(1, sizeof(TlsHalf));
            if (!h) mem_oom();
            h->s = s;
            h->t = t;
            memcpy(h->peer, peer, sizeof peer);
            h->limit = mono_nanos() + TLS_ACCEPT_HANDSHAKE_NS;
            *last = h;
            last = &h->next;
            n++;
        }
        n = 0;
        for (TlsHalf** pp = &l->half; *pp;) {
            TlsHalf* h = *pp;
            int r = tls_half_step(h);
            if (r == 0) {
                net_poll_set(&p[n++], h->s, h->out.n > 0);
                pp = &h->next;
                continue;
            }
            *pp = h->next;
            h->next = NULL;
            if (r > 0) {
                *result = h;
                return ST_OK;
            }
            tls_half_free(h);
        }
        if (rt_mt) {
            int st = rt_cancel_point();
            if (st) return st;
        }
        int64_t ms = net_slice(end);
        if (ms == 0 && !first) return ST_OK;
        first = 0;
        if (n < TLS_HALF_MAX) net_poll_set(&p[n++], l->s, 0);
        (void)net_poll_all(p, n, ms);
    }
}

/* TlsSockets.accept: Verbindungen, deren Handshake scheitert, werden geschlossen (R-13.83) */
static int tls_accept(rv* out, int64_t id, int64_t nanos) {
    RtNet* l = net_find(id);
    if (!l) return rt_internal("Socket is missing");
    int64_t end = net_deadline(nanos);
    TlsHalf* h = NULL;
    int got = 0;
    *out = rv_null();
    int st = net_take(l, &l->reading, end, &got);
    if (st || !got) return st;
    st = tls_accept_next(l, end, &h);
    net_give(l, &l->reading);
    if (!h) return st;
    st = net_conn_object(out, h->s, h->peer, h->peer, h->t);
    tbuf_free(&h->out);
    free(h);
    return st;
}

static int native_tls(rv* out, const char* name, rv* args) {
    if (!strcmp(name, "accept")) return tls_accept(out, args[0].v.i, args[1].v.i);
    int st = net_host_check(args[0], args[1].v.i);
    if (st) return st;
    const char* host = rt_s(args[0])->data;
    Buf a = { 0 }, b = { 0 };
    if (!strcmp(name, "connect")) {
        st = tls_connect(out, host, args[1].v.i, args[2].v.i, pem_text(args[3], &a));
        xfree(a.p);
        return st;
    }
    if (!strcmp(name, "listen")) {
        st = tls_listen(out, host, args[1].v.i, pem_text(args[2], &a), pem_text(args[3], &b));
        xfree(a.p);
        xfree(b.p);
        return st;
    }
    return rt_internal("cres.tls");
}
