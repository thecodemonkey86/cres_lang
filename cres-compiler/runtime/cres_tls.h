/* cres.tls (Standardbibliothek, Abschnitt 26): verschlüsselte Verbindungen für cres_rt.c.
 *
 * Eine TLS-Verbindung ist ein Eintrag in rt_nets wie jede TCP-Verbindung (V-13.64); in ihm liegt
 * eine Sitzung (RtTls), die Bytes im Speicher ver- und entschlüsselt. Gelesen und gesendet wird
 * weiter über den Socket des Eintrags, gewartet wie bei TCP (net_wait). Die Sitzung schützt
 * tmu, die Reihenfolge des Gesendeten wmu (immer erst wmu, dann tmu).
 *
 * Unter Windows SChannel (SSPI), sonst OpenSSL 3, das erst beim ersten Gebrauch geladen wird
 * (dlopen von libssl.so.3), damit Programme ohne TLS und der Bootstrap keine Bibliothek brauchen.
 * Diese Datei wird nur von cres_rt.c eingebunden.
 */

/* ---------------------------------------------------------------- Hilfen für beide Seiten */

/* Puffer mit malloc: Sitzungen leben über Threads hinweg */
typedef struct TBuf {
    unsigned char* p;
    int64_t n, cap;
} TBuf;

static void tbuf_add(TBuf* b, const void* s, int64_t n) {
    if (n <= 0) return;
    if (b->n + n > b->cap) {
        int64_t c = b->cap ? b->cap * 2 : 4096;
        while (c < b->n + n) c *= 2;
        unsigned char* p = (unsigned char*)realloc(b->p, (size_t)c);
        if (!p) mem_oom();
        b->p = p;
        b->cap = c;
    }
    memcpy(b->p + b->n, s, (size_t)n);
    b->n += n;
}

static void tbuf_drop(TBuf* b, int64_t n) {
    if (n >= b->n) {
        b->n = 0;
        return;
    }
    memmove(b->p, b->p + n, (size_t)(b->n - n));
    b->n -= n;
}

static void tbuf_free(TBuf* b) {
    free(b->p);
    b->p = NULL;
    b->n = b->cap = 0;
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

/* RtTls und RtTlsSrv sind in cres_rt.c deklariert. Rückgaben: tls_step 1 fertig, 0 braucht mehr Eingabe, -1 Fehler (Text in err); die anderen
 * 0 gut, -1 Fehler. out bekommt Bytes für die Gegenseite. */
static int tls_backend_ready(Buf* err);
static RtTls* tls_client_new(const char* host, const char* trusted, Buf* err);
static RtTlsSrv* tls_srv_new(const char* cert, const char* key, Buf* err);
static RtTls* tls_server_new(RtTlsSrv* srv, Buf* err);
static int tls_step(RtTls* t, const unsigned char* in, int64_t n, TBuf* out, Buf* err);
static int tls_dec(RtTls* t, const unsigned char* in, int64_t n, TBuf* plain, TBuf* out, int* closed, Buf* err);
static int tls_enc(RtTls* t, const char* p, int64_t n, TBuf* out, Buf* err);
static void tls_shutdown(RtTls* t, TBuf* out);
static void tls_free(RtTls* t);
static void tls_srv_free(RtTlsSrv* s);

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
    CredHandle cred;
    int own_cred, has_ctx;
    CtxtHandle ctx;
    wchar_t* host;
    char* trusted;
    SecPkgContext_StreamSizes sizes;
    TBuf in;
};

struct RtTlsSrv {
    CredHandle cred;
    int has_cred;
    PCCERT_CONTEXT cert;
    wchar_t key[80];
};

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

static RtTls* tls_client_new(const char* host, const char* trusted, Buf* err) {
    RtTls* t = (RtTls*)calloc(1, sizeof(RtTls));
    if (!t) mem_oom();
    SCHANNEL_CRED sc;
    memset(&sc, 0, sizeof sc);
    sc.dwVersion = SCHANNEL_CRED_VERSION;
    sc.grbitEnabledProtocols = SP_PROT_TLS1_2_CLIENT;
    sc.dwFlags = SCH_CRED_MANUAL_CRED_VALIDATION | SCH_CRED_NO_DEFAULT_CREDS | SCH_USE_STRONG_CRYPTO;
    SECURITY_STATUS ss = AcquireCredentialsHandleW(NULL, (LPWSTR)UNISP_NAME_W, SECPKG_CRED_OUTBOUND, NULL, &sc, NULL, NULL, &t->cred, NULL);
    if (ss != SEC_E_OK) {
        tls_ss_error(err, "no TLS credentials", ss);
        free(t);
        return NULL;
    }
    t->own_cred = 1;
    /* ohne eckige Klammern einer IPv6-Adresse */
    char name[300];
    snprintf(name, sizeof name, "%s", host);
    size_t nl = strlen(name);
    if (nl >= 2 && name[0] == '[' && name[nl - 1] == ']') {
        memmove(name, name + 1, nl - 2);
        name[nl - 2] = 0;
    }
    t->host = u8w(name);
    t->trusted = proc_strdup(trusted ? trusted : "");
    return t;
}

static RtTls* tls_server_new(RtTlsSrv* srv, Buf* err) {
    (void)err;
    RtTls* t = (RtTls*)calloc(1, sizeof(RtTls));
    if (!t) mem_oom();
    t->server = 1;
    t->cred = srv->cred;
    return t;
}

static int tls_chain_ok(PCCERT_CONTEXT pc, const wchar_t* host, HCERTCHAINENGINE engine, DWORD* code) {
    CERT_CHAIN_PARA cp;
    memset(&cp, 0, sizeof cp);
    cp.cbSize = sizeof cp;
    LPSTR usage = (LPSTR)szOID_PKIX_KP_SERVER_AUTH;
    cp.RequestedUsage.dwType = USAGE_MATCH_TYPE_AND;
    cp.RequestedUsage.Usage.cUsageIdentifier = 1;
    cp.RequestedUsage.Usage.rgpszUsageIdentifier = &usage;
    PCCERT_CHAIN_CONTEXT chain = NULL;
    if (!CertGetCertificateChain(engine, pc, NULL, pc->hCertStore, &cp, 0, NULL, &chain)) {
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
    return ok && ps.dwError == 0;
}

/* R-13.82: Kette und Name gegen den Speicher des Systems, sonst gegen die eigenen Stellen */
static int tls_verify(RtTls* t, Buf* err) {
    PCCERT_CONTEXT pc = NULL;
    SECURITY_STATUS ss = QueryContextAttributesW(&t->ctx, SECPKG_ATTR_REMOTE_CERT_CONTEXT, &pc);
    if (ss != SEC_E_OK || !pc) {
        tls_ss_error(err, "the server sent no certificate", ss);
        return 0;
    }
    DWORD code = 0;
    int ok = tls_chain_ok(pc, t->host, NULL, &code);
    if (!ok && t->trusted[0]) {
        HCERTSTORE store = CertOpenStore(CERT_STORE_PROV_MEMORY, 0, 0, 0, NULL);
        const char* pos = t->trusted;
        const char* blk;
        size_t len;
        while (store && pem_next(&pos, "CERTIFICATE", &blk, &len)) {
            DWORD n = 0;
            BYTE* der = tls_pem_der(blk, len, &n);
            if (der) {
                CertAddEncodedCertificateToStore(store, X509_ASN_ENCODING, der, n, CERT_STORE_ADD_ALWAYS, NULL);
                free(der);
            }
        }
        CERT_CHAIN_ENGINE_CONFIG cfg;
        memset(&cfg, 0, sizeof cfg);
        cfg.cbSize = sizeof cfg;
        cfg.hExclusiveRoot = store;
        HCERTCHAINENGINE engine = NULL;
        if (store && CertCreateCertificateChainEngine(&cfg, &engine)) {
            DWORD code2 = 0;
            ok = tls_chain_ok(pc, t->host, engine, &code2);
            if (!ok && code == (DWORD)CERT_E_UNTRUSTEDROOT) code = code2;
            CertFreeCertificateChainEngine(engine);
        }
        if (store) CertCloseStore(store, 0);
    }
    CertFreeCertificateContext(pc);
    if (!ok) {
        const char* why = code == (DWORD)CERT_E_CN_NO_MATCH ? "certificate does not match the host name"
                        : code == (DWORD)CERT_E_UNTRUSTEDROOT || code == (DWORD)CERT_E_CHAINING ? "certificate is not trusted"
                        : code == (DWORD)CERT_E_EXPIRED ? "certificate has expired"
                        : "certificate verification failed";
        buf_fmt(err, "%s (0x%08lx)", why, (unsigned long)code);
    }
    return ok;
}

static int tls_step(RtTls* t, const unsigned char* in, int64_t n, TBuf* out, Buf* err) {
    tbuf_add(&t->in, in, n);
    for (;;) {
        if (t->has_ctx && t->in.n == 0) return 0;
        if (t->server && t->in.n == 0) return 0;
        SecBuffer inb[2];
        inb[0].cbBuffer = (unsigned long)t->in.n;
        inb[0].BufferType = SECBUFFER_TOKEN;
        inb[0].pvBuffer = t->in.p;
        inb[1].cbBuffer = 0;
        inb[1].BufferType = SECBUFFER_EMPTY;
        inb[1].pvBuffer = NULL;
        SecBufferDesc ind = { SECBUFFER_VERSION, 2, inb };
        SecBuffer outb[1];
        outb[0].cbBuffer = 0;
        outb[0].BufferType = SECBUFFER_TOKEN;
        outb[0].pvBuffer = NULL;
        SecBufferDesc outd = { SECBUFFER_VERSION, 1, outb };
        unsigned long got = 0;
        SECURITY_STATUS ss;
        if (t->server) {
            ss = AcceptSecurityContext(&t->cred, t->has_ctx ? &t->ctx : NULL, &ind,
                                       ASC_REQ_SEQUENCE_DETECT | ASC_REQ_REPLAY_DETECT | ASC_REQ_CONFIDENTIALITY | ASC_REQ_EXTENDED_ERROR | ASC_REQ_ALLOCATE_MEMORY | ASC_REQ_STREAM,
                                       0, t->has_ctx ? NULL : &t->ctx, &outd, &got, NULL);
        } else {
            ss = InitializeSecurityContextW(&t->cred, t->has_ctx ? &t->ctx : NULL, t->host,
                                            ISC_REQ_SEQUENCE_DETECT | ISC_REQ_REPLAY_DETECT | ISC_REQ_CONFIDENTIALITY | ISC_REQ_EXTENDED_ERROR | ISC_REQ_ALLOCATE_MEMORY | ISC_REQ_STREAM,
                                            0, 0, t->has_ctx ? &ind : NULL, 0, t->has_ctx ? NULL : &t->ctx, &outd, &got, NULL);
        }
        if (outb[0].cbBuffer && outb[0].pvBuffer) tbuf_add(out, outb[0].pvBuffer, outb[0].cbBuffer);
        if (outb[0].pvBuffer) FreeContextBuffer(outb[0].pvBuffer);
        if (ss == SEC_E_INCOMPLETE_MESSAGE) return 0;
        if (ss == SEC_E_OK || ss == SEC_I_CONTINUE_NEEDED) {
            int was = t->has_ctx;
            t->has_ctx = 1;
            if (!was && !t->server) {
                /* der erste Aufruf des Clients liest nichts */
                if (ss == SEC_I_CONTINUE_NEEDED) return 0;
            } else if (inb[1].BufferType == SECBUFFER_EXTRA && inb[1].cbBuffer > 0) {
                tbuf_drop(&t->in, t->in.n - (int64_t)inb[1].cbBuffer);
            } else {
                t->in.n = 0;
            }
            if (ss == SEC_E_OK) {
                ss = QueryContextAttributesW(&t->ctx, SECPKG_ATTR_STREAM_SIZES, &t->sizes);
                if (ss != SEC_E_OK) {
                    tls_ss_error(err, "no stream sizes", ss);
                    return -1;
                }
                if (!t->server && !tls_verify(t, err)) return -1;
                t->done = 1;
                return 1;
            }
            continue;
        }
        tls_ss_error(err, ss == SEC_E_ALGORITHM_MISMATCH ? "no common TLS version or cipher" : "TLS handshake failed", ss);
        return -1;
    }
}

static int tls_dec(RtTls* t, const unsigned char* in, int64_t n, TBuf* plain, TBuf* out, int* closed, Buf* err) {
    (void)out;
    tbuf_add(&t->in, in, n);
    while (t->in.n > 0) {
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
        if (ss != SEC_E_OK) {
            tls_ss_error(err, ss == SEC_I_RENEGOTIATE ? "renegotiation is not supported" : "could not decrypt", ss);
            return -1;
        }
        int64_t extra = 0;
        for (int i = 1; i < 4; i++) {
            if (b[i].BufferType == SECBUFFER_DATA) tbuf_add(plain, b[i].pvBuffer, b[i].cbBuffer);
            if (b[i].BufferType == SECBUFFER_EXTRA) extra = b[i].cbBuffer;
        }
        if (extra > 0) tbuf_drop(&t->in, t->in.n - extra);
        else t->in.n = 0;
    }
    return 0;
}

static int tls_enc(RtTls* t, const char* p, int64_t n, TBuf* out, Buf* err) {
    unsigned long hdr = t->sizes.cbHeader, trl = t->sizes.cbTrailer, max = t->sizes.cbMaximumMessage;
    unsigned char* buf = (unsigned char*)malloc((size_t)hdr + max + trl);
    if (!buf) mem_oom();
    while (n > 0) {
        unsigned long chunk = n > (int64_t)max ? max : (unsigned long)n;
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
            free(buf);
            tls_ss_error(err, "could not encrypt", ss);
            return -1;
        }
        tbuf_add(out, buf, (int64_t)b[0].cbBuffer + b[1].cbBuffer + b[2].cbBuffer);
        p += chunk;
        n -= chunk;
    }
    free(buf);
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
    if (ApplyControlToken(&t->ctx, &d) != SEC_E_OK) return;
    SecBuffer o;
    o.cbBuffer = 0;
    o.BufferType = SECBUFFER_TOKEN;
    o.pvBuffer = NULL;
    SecBufferDesc od = { SECBUFFER_VERSION, 1, &o };
    unsigned long got = 0;
    if (t->server) {
        AcceptSecurityContext(&t->cred, &t->ctx, NULL, ASC_REQ_SEQUENCE_DETECT | ASC_REQ_REPLAY_DETECT | ASC_REQ_CONFIDENTIALITY | ASC_REQ_EXTENDED_ERROR | ASC_REQ_ALLOCATE_MEMORY | ASC_REQ_STREAM,
                              0, NULL, &od, &got, NULL);
    } else {
        InitializeSecurityContextW(&t->cred, &t->ctx, t->host, ISC_REQ_SEQUENCE_DETECT | ISC_REQ_REPLAY_DETECT | ISC_REQ_CONFIDENTIALITY | ISC_REQ_EXTENDED_ERROR | ISC_REQ_ALLOCATE_MEMORY | ISC_REQ_STREAM,
                                   0, 0, NULL, 0, NULL, &od, &got, NULL);
    }
    if (o.pvBuffer) {
        tbuf_add(out, o.pvBuffer, o.cbBuffer);
        FreeContextBuffer(o.pvBuffer);
    }
}

static void tls_free(RtTls* t) {
    if (!t) return;
    if (t->has_ctx) DeleteSecurityContext(&t->ctx);
    if (t->own_cred) FreeCredentialsHandle(&t->cred);
    xfree(t->host);
    xfree(t->trusted);
    tbuf_free(&t->in);
    free(t);
}

static volatile LONG tls_key_count = 0;

static RtTlsSrv* tls_srv_new(const char* cert, const char* key, Buf* err) {
    const char* pos = cert;
    const char* blk;
    size_t len;
    if (!pem_next(&pos, "CERTIFICATE", &blk, &len)) {
        buf_str(err, "no certificate");
        return NULL;
    }
    DWORD n = 0;
    BYTE* der = tls_pem_der(blk, len, &n);
    if (!der) {
        buf_str(err, "invalid certificate");
        return NULL;
    }
    PCCERT_CONTEXT pc = CertCreateCertificateContext(X509_ASN_ENCODING | PKCS_7_ASN_ENCODING, der, n);
    free(der);
    if (!pc) {
        buf_fmt(err, "invalid certificate (0x%08lx)", (unsigned long)GetLastError());
        return NULL;
    }
    pos = key;
    if (!pem_next(&pos, "PRIVATE KEY", &blk, &len) || !(der = tls_pem_der(blk, len, &n))) {
        CertFreeCertificateContext(pc);
        buf_str(err, "invalid private key");
        return NULL;
    }
    RtTlsSrv* s = (RtTlsSrv*)calloc(1, sizeof(RtTlsSrv));
    if (!s) mem_oom();
    s->cert = pc;
    /* SChannel liest den Schlüssel in einem anderen Prozess: er wird unter einem Namen gespeichert
     * und beim Schließen des Listeners gelöscht */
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
    CertSetCertificateContextProperty(pc, CERT_KEY_PROV_INFO_PROP_ID, 0, &kpi);
    /* passt der Schlüssel zum Zertifikat? */
    HCRYPTPROV_OR_NCRYPT_KEY_HANDLE kk = 0;
    DWORD spec = 0;
    BOOL free_kk = FALSE;
    if (!CryptAcquireCertificatePrivateKey(pc, CRYPT_ACQUIRE_COMPARE_KEY_FLAG | CRYPT_ACQUIRE_ONLY_NCRYPT_KEY_FLAG | CRYPT_ACQUIRE_SILENT_FLAG, NULL, &kk, &spec, &free_kk)) {
        DWORD e = GetLastError();
        tls_srv_free(s);
        buf_fmt(err, "private key does not match the certificate (0x%08lx)", (unsigned long)e);
        return NULL;
    }
    if (free_kk && kk) NCryptFreeObject(kk);
    SCHANNEL_CRED sc;
    memset(&sc, 0, sizeof sc);
    sc.dwVersion = SCHANNEL_CRED_VERSION;
    sc.cCreds = 1;
    sc.paCred = &s->cert;
    sc.grbitEnabledProtocols = SP_PROT_TLS1_2_SERVER;
    sc.dwFlags = SCH_USE_STRONG_CRYPTO;
    ss = AcquireCredentialsHandleW(NULL, (LPWSTR)UNISP_NAME_W, SECPKG_CRED_INBOUND, NULL, &sc, NULL, NULL, &s->cred, NULL);
    if (ss != SEC_E_OK) {
        tls_srv_free(s);
        tls_ss_error(err, "no TLS server credentials", ss);
        return NULL;
    }
    s->has_cred = 1;
    return s;
}

static void tls_srv_free(RtTlsSrv* s) {
    if (!s) return;
    if (s->has_cred) FreeCredentialsHandle(&s->cred);
    if (s->cert) CertFreeCertificateContext(s->cert);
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

static int ossl_is_ip(const char* host) {
    for (const char* p = host; *p; p++)
        if (*p == ':') return 1;
    int dots = 0;
    for (const char* p = host; *p; p++) {
        if (*p == '.') dots++;
        else if (*p < '0' || *p > '9') return 0;
    }
    return dots == 3;
}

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
    char name[300];
    snprintf(name, sizeof name, "%s", host);
    size_t nl = strlen(name);
    if (nl >= 2 && name[0] == '[' && name[nl - 1] == ']') {
        memmove(name, name + 1, nl - 2);
        name[nl - 2] = 0;
    }
    if (ossl_is_ip(name)) {
        o_X509_VERIFY_PARAM_set1_ip_asc(o_SSL_get0_param(t->ssl), name);
    } else {
        o_SSL_ctrl(t->ssl, 55 /* SSL_CTRL_SET_TLSEXT_HOSTNAME */, 0, name);
        o_SSL_set1_host(t->ssl, name);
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
    if (n > 0) o_BIO_write(t->rb, in, (int)n);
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

/* Längste Zeit, die accept auf den Handshake einer Verbindung wartet (R-13.83) */
#define TLS_ACCEPT_HANDSHAKE_NS (10LL * 1000000000LL)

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

/* Handshake über s bis end: 1 fertig, 0 Zeit abgelaufen, -1 Fehler (err); *st für Abbruch */
static int tls_handshake_io(RtSock s, RtTls* t, int64_t end, Buf* err, int* st) {
    TBuf out = { 0 };
    int r = tls_step(t, NULL, 0, &out, err);
    unsigned char raw[16384];
    for (;;) {
        if (out.n > 0) {
            int ok = net_send_all(s, (const char*)out.p, out.n);
            out.n = 0;
            if (!ok && r >= 0) {
                buf_str(err, "connection closed during the handshake");
                r = -1;
            }
        }
        if (r != 0) break;
        int ready = 0;
        *st = net_wait(s, 0, end, &ready);
        if (*st) {
            r = -1;
            break;
        }
        if (!ready) break;
        if (rt_mt) sync_input(1);
        int got = (int)recv(s, (char*)raw, (int)sizeof raw, 0);
        int e = net_errno();
        if (rt_mt) sync_input(0);
        if (got <= 0) {
            if (got < 0 && net_is_again(e)) continue;
            buf_str(err, "connection closed during the handshake");
            r = -1;
            break;
        }
        r = tls_step(t, raw, got, &out, err);
    }
    tbuf_free(&out);
    return r;
}

/* Klartext aus gelesenen Bytes in den Puffer der Verbindung (aus net_fill) */
static int tls_feed(RtNet* c, const unsigned char* raw, int64_t n) {
    TBuf plain = { 0 }, out = { 0 };
    Buf err = { 0 };
    int closed = 0;
    mu_lock(&c->tmu);
    int r = tls_dec(c->tls, raw, n, &plain, &out, &closed, &err);
    mu_unlock(&c->tmu);
    if (plain.n > 0) {
        if (c->nbuf + plain.n > c->cap) {
            int64_t cap = c->cap ? c->cap : 4096;
            while (cap < c->nbuf + plain.n) cap *= 2;
            unsigned char* nb = (unsigned char*)realloc(c->buf, (size_t)cap);
            if (!nb) mem_oom();
            c->buf = nb;
            c->cap = cap;
        }
        memcpy(c->buf + c->nbuf, plain.p, (size_t)plain.n);
        c->nbuf += plain.n;
    }
    if (closed) c->eof = 1;
    if (out.n > 0) {
        mu_lock(&c->wmu);
        net_send_all(c->s, (const char*)out.p, out.n);
        mu_unlock(&c->wmu);
    }
    tbuf_free(&plain);
    tbuf_free(&out);
    int st = ST_OK;
    if (r < 0) {
        c->eof = 1;
        st = tls_throw(c->target, err.p ? err.p : "TLS error");
    }
    xfree(err.p);
    return st;
}

/* verschlüsselt senden (aus net_write); 1 gut */
static int tls_write(RtNet* c, const char* p, int64_t n) {
    TBuf out = { 0 };
    Buf err = { 0 };
    mu_lock(&c->wmu);
    mu_lock(&c->tmu);
    int r = tls_enc(c->tls, p, n, &out, &err);
    mu_unlock(&c->tmu);
    int ok = r == 0 && net_send_all(c->s, (const char*)out.p, out.n);
    mu_unlock(&c->wmu);
    tbuf_free(&out);
    xfree(err.p);
    return ok;
}

/* R-13.84: wer die Verbindung schließt, meldet das Ende verschlüsselt (close_notify) */
static void tls_close_notify(RtNet* c) {
    TBuf out = { 0 };
    mu_lock(&c->wmu);
    mu_lock(&c->tmu);
    tls_shutdown(c->tls, &out);
    mu_unlock(&c->tmu);
    if (out.n > 0) net_send_all(c->s, (const char*)out.p, out.n);
    mu_unlock(&c->wmu);
    tbuf_free(&out);
}

/* TlsSockets.connect (R-13.82) */
static int tls_connect(rv* out, const char* host, int64_t port, int64_t nanos, const char* trusted) {
    net_init();
    Buf target = { 0 };
    net_target(&target, host, port);
    Buf err = { 0 };
    int st = ST_OK;
    if (!tls_backend_ready(&err)) {
        st = tls_throw(target.p, err.p);
        goto done;
    }
    int64_t end = net_deadline(nanos);
    RtSock s = RT_NO_SOCK;
    st = net_connect_raw(host, port, end, target.p, &s);
    if (st) goto done;
    if (s == RT_NO_SOCK) {
        *out = rv_null();
        goto done;
    }
    RtTls* t = tls_client_new(host, trusted, &err);
    if (!t) {
        net_close_sock(s);
        st = tls_throw(target.p, err.p ? err.p : "TLS error");
        goto done;
    }
    int r = tls_handshake_io(s, t, end, &err, &st);
    if (r != 1) {
        tls_free(t);
        net_close_sock(s);
        if (st) goto done;
        if (r == 0) *out = rv_null();
        else st = tls_throw(target.p, err.p ? err.p : "TLS handshake failed");
        goto done;
    }
    st = net_conn_object_tls(out, s, target.p, t);
done:
    xfree(target.p);
    xfree(err.p);
    return st;
}

/* TlsSockets.listen */
static int tls_listen(rv* out, const char* host, int64_t port, const char* cert, const char* key) {
    net_init();
    Buf target = { 0 };
    net_target(&target, host, port);
    Buf err = { 0 };
    int st = ST_OK;
    if (!tls_backend_ready(&err)) {
        st = tls_throw(target.p, err.p);
        goto done;
    }
    RtTlsSrv* srv = tls_srv_new(cert, key, &err);
    if (!srv) {
        st = tls_throw(target.p, err.p ? err.p : "invalid certificate or key");
        goto done;
    }
    int64_t id = 0;
    st = net_bind_id(host, port, 0, target.p, &id);
    if (st) {
        tls_srv_free(srv);
        goto done;
    }
    RtNet* l = net_find(id);
    l->srv = srv;
    rv a[1];
    a[0] = rv_i64(id);
    st = rt_std_new(out, "cres.tls.TlsListener", 1, a);
done:
    xfree(target.p);
    xfree(err.p);
    return st;
}

/* TlsSockets.accept: Verbindungen, deren Handshake scheitert, werden geschlossen (R-13.83) */
static int tls_accept(rv* out, int64_t id, int64_t nanos) {
    RtNet* l = net_find(id);
    if (!l) return rt_internal("Socket is missing");
    int64_t end = net_deadline(nanos);
    for (;;) {
        RtSock s = RT_NO_SOCK;
        char peer[80];
        int st = net_accept_raw(l, end, &s, peer, sizeof peer);
        if (st) return st;
        if (s == RT_NO_SOCK) {
            *out = rv_null();
            return ST_OK;
        }
        Buf err = { 0 };
        RtTls* t = tls_server_new(l->srv, &err);
        int r = -1;
        if (t) r = tls_handshake_io(s, t, mono_nanos() + TLS_ACCEPT_HANDSHAKE_NS, &err, &st);
        xfree(err.p);
        if (r == 1) return net_conn_object_tls(out, s, peer, t);
        if (t) tls_free(t);
        net_close_sock(s);
        if (st) return st;
        if (end != INT64_MAX && mono_nanos() >= end) {
            *out = rv_null();
            return ST_OK;
        }
    }
}

static int native_tls(rv* out, const char* name, rv* args) {
    if (strcmp(name, "accept")) {
        int st = net_host_check(args[0], args[1].v.i);
        if (st) return st;
    }
    if (!strcmp(name, "connect")) return tls_connect(out, rt_s(args[0])->data, args[1].v.i, args[2].v.i, rt_s(args[3])->data);
    if (!strcmp(name, "listen")) return tls_listen(out, rt_s(args[0])->data, args[1].v.i, rt_s(args[2])->data, rt_s(args[3])->data);
    if (!strcmp(name, "accept")) return tls_accept(out, args[0].v.i, args[1].v.i);
    return rt_internal("cres.tls");
}
