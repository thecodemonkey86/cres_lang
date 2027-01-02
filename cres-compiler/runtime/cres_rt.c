/* Laufzeit für den C-Codegenerator von cres-compiler (Meilenstein M6), siehe cres_rt.h.
 * Jede Funktion folgt der gleichnamigen Stelle im Debug-Interpreter von cresc
 * (cresc/crates/cres-interp/src/lib.rs und stdlib.rs).
 */
#define _CRT_SECURE_NO_WARNINGS
#if defined(__linux__) && !defined(_GNU_SOURCE)
/* pthread_getattr_np (Grenzen des Stapels, M31) */
#define _GNU_SOURCE
#endif
#if defined(__APPLE__) && !defined(_DARWIN_C_SOURCE)
/* pthread_get_stackaddr_np */
#define _DARWIN_C_SOURCE
#endif
#include "cres_rt.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <math.h>
#include <float.h>
#include <errno.h>
#include <time.h>

#ifdef _WIN32
/* vor windows.h, damit nicht winsock.h hineinkommt (cres.net) */
#include <winsock2.h>
#include <ws2tcpip.h>
#pragma comment(lib, "ws2_32.lib")
#include <windows.h>
#include <timeapi.h>
#pragma comment(lib, "winmm.lib")
#pragma comment(lib, "shell32.lib")
#include <shellapi.h>
#include <io.h>
#include <fcntl.h>
#include <direct.h>
#include <sys/stat.h>
#else
#include <pthread.h>
#include <sched.h>
#include <fcntl.h>
#include <signal.h>
#include <dirent.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef __linux__
#include <stdio_ext.h>
#endif
#include <sys/wait.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <arpa/inet.h>
#include <netdb.h>
#include <poll.h>
#ifdef __linux__
#include <sys/prctl.h>
#endif
#ifdef __APPLE__
#include <mach-o/dyld.h>
#endif
#endif

/* ================================================================ Zustand */

int rt_release = 0;
RT_TLS rv rt_exc;
RT_TLS RTrace rt_exc_trace;
static int rt_nofree = 0;

static RT_TLS const char* fatal_name = NULL;
static RT_TLS char* fatal_msg = NULL;
static RT_TLS RTrace fatal_trace;
static RT_TLS int fatal_pending = 0;
/* > 0 in einem Destruktor (samt der Freigabe der Felder) oder einem finally-Block: Dort liegt
 * keine Abbruchstelle (R-16.6) */
RT_TLS int rt_shield = 0;
/* Bei der Freigabe eines Handles kam der Abbruch; er wirkt, wenn die Freigabe des Objekts zu Ende
 * ist, das es hält (destruct). */
static RT_TLS int cancel_due = 0;
/* cresi: Das Programm des Interpreters bricht ab (Native::stopWaits). In Native::invoke ist
 * guest_call 1, in Native::invokeStoppable 2: Ein Warten dort endet dann. */
static volatile int guest_stop = 0;
static RT_TLS int guest_call = 0;

RT_TLS const char* rt_frames[RT_MAX_DEPTH + 16];
RT_TLS int rt_fdepth = 0;

/* ---------------------------------------------------------------- Sperren (Kapitel 16) */
#ifdef _WIN32
typedef SRWLOCK RtMutex;
typedef CONDITION_VARIABLE RtCond;
#define RT_MUTEX_INIT SRWLOCK_INIT
#define RT_COND_INIT CONDITION_VARIABLE_INIT
static void mu_lock(RtMutex* m) { AcquireSRWLockExclusive(m); }
static void mu_unlock(RtMutex* m) { ReleaseSRWLockExclusive(m); }
/* wartet höchstens ms Millisekunden (ms < 0: ohne Grenze) */
static void cv_wait(RtCond* c, RtMutex* m, int64_t ms) {
    SleepConditionVariableSRW(c, m, ms < 0 ? INFINITE : (DWORD)(ms > 0x7FFFFFF ? 0x7FFFFFF : ms), 0);
}
static void cv_all(RtCond* c) { WakeAllConditionVariable(c); }
static void cv_one(RtCond* c) { WakeConditionVariable(c); }
static int64_t now_ms(void) { return (int64_t)GetTickCount64(); }
#else
typedef pthread_mutex_t RtMutex;
typedef pthread_cond_t RtCond;
#define RT_MUTEX_INIT PTHREAD_MUTEX_INITIALIZER
#define RT_COND_INIT PTHREAD_COND_INITIALIZER
static void mu_lock(RtMutex* m) { pthread_mutex_lock(m); }
static void mu_unlock(RtMutex* m) { pthread_mutex_unlock(m); }
static void cv_wait(RtCond* c, RtMutex* m, int64_t ms) {
    if (ms < 0) {
        pthread_cond_wait(c, m);
        return;
    }
    if (ms > 0x7FFFFFF) ms = 0x7FFFFFF;     /* wie unter Windows; wer wartet, rechnet danach neu */
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    ts.tv_sec += (time_t)(ms / 1000);
    ts.tv_nsec += (long)(ms % 1000) * 1000000L;
    if (ts.tv_nsec >= 1000000000L) {
        ts.tv_sec++;
        ts.tv_nsec -= 1000000000L;
    }
    pthread_cond_timedwait(c, m, &ts);
}
static void cv_all(RtCond* c) { pthread_cond_broadcast(c); }
static void cv_one(RtCond* c) { pthread_cond_signal(c); }
static int64_t now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000 + (int64_t)(ts.tv_nsec / 1000000L);
}
#endif

/* Tabellen, die alle Threads teilen (Literale, Laufzeittypen), und die Eingabe */
static RtMutex tab_mu = RT_MUTEX_INIT;
static RtMutex in_mu = RT_MUTEX_INIT;
/* um das Starten von Prozessen: kein Prozess erbt die Enden der Pipes eines anderen (R-13.63) */
static RtMutex spawn_mu = RT_MUTEX_INIT;
static void sync_first_fatal(const char* name, const char* msg, RTrace trace);
static void abort_now(void);
static void proc_kill_all(void);
static int std_write(int err, const char* p, int64_t n);
static int sync_fatal_reported(void);
static void sync_input(int entering);
static int64_t sync_self_id(void);
static int native_sync(rv* out, const char* name, RObj* o, rv* args);
static int native_sync_more(rv* out, const char* name, int64_t id, rv* args);
static int native_child(rv* out, const char* name, RObj* o, rv* args);
static int native_net(rv* out, const char* name, rv* args);
static int native_tls(rv* out, const char* name, rv* args);

/* ---------------------------------------------------------------- Speicher (M7)
 * Kleine Blöcke (bis 1024 Byte) kommen aus Freilisten je Größenklasse, die aus großen Stücken
 * gespeist werden; größere direkt von malloc. Vor jedem Block steht ein Kopf mit der Klasse
 * (16 Byte, damit die Ausrichtung erhalten bleibt). Der Speicher kleiner Blöcke geht nicht an
 * das Betriebssystem zurück. Freilisten und Stücke hat jeder Thread für sich (Kapitel 16); ein
 * Block darf in einem anderen Thread freigegeben werden und geht dann in dessen Listen. Ein
 * Thread des Betriebssystems, auf dem Cres-Threads laufen, endet nicht (R-16.23) und behält
 * seine Listen für den nächsten.
 * M25-Nachtrag: Legt ein Thread Blöcke an, die ein anderer freigibt (etwa Syntaxbäume, die ein
 * Pool parst und der Hauptthread freigibt), wüchse die Liste des einen ohne Grenze, während der
 * andere immer neue Stücke holt. Hat eine Liste 2 * MEM_BATCH Blöcke, geht deshalb ein Stapel
 * von MEM_BATCH Blöcken in einen gemeinsamen Vorrat; ein Thread mit leerer Liste nimmt sich
 * zuerst einen Stapel daraus, bevor er ein neues Stück holt. */
#define MEM_HDR 16
#define MEM_SMALL 1024
#define MEM_CLASSES 64              /* Klassen in Schritten von 16 Byte */
#define MEM_LARGE 0xFFFF
#define MEM_CHUNK ((size_t)1 << 20)
#define MEM_BATCH 1024

/* batch verkettet die Stapel im Vorrat (nur am ersten Block eines Stapels gesetzt) */
typedef struct MemFree { struct MemFree* next; struct MemFree* batch; } MemFree;
static RT_TLS MemFree* mem_free_list[MEM_CLASSES + 1];
static RT_TLS int64_t mem_free_count[MEM_CLASSES + 1];
static RT_TLS char* mem_chunk_cur = NULL;
static RT_TLS size_t mem_chunk_left = 0;
static RtMutex mem_mu = RT_MUTEX_INIT;
static RtMutex env_mu = RT_MUTEX_INIT;   /* M36: Env::get, set, unset, varNames */
#ifdef _WIN32
#define ENV_MAX 32767                    /* längster Name und Wert einer Umgebungsvariablen (R-13.107) */
#endif
static MemFree* mem_depot[MEM_CLASSES + 1];

/* Den Vorrat liest xmalloc ohne Sperre, um sie bei leerem Vorrat zu sparen; atomar gelesen,
 * damit das kein Wettlauf nach C11 ist (M52; unter MSVC gewöhnlich wie RT_LD64). */
#if defined(_MSC_VER)
#define MEM_DEPOT_PEEK(k) (mem_depot[k])
#define MEM_DEPOT_SET(k, v) (mem_depot[k] = (v))
#else
#define MEM_DEPOT_PEEK(k) __atomic_load_n(&mem_depot[k], __ATOMIC_RELAXED)
#define MEM_DEPOT_SET(k, v) __atomic_store_n(&mem_depot[k], (v), __ATOMIC_RELAXED)
#endif

/* Einen Stapel aus dem Vorrat in die leere Liste der Klasse k; 0, wenn der Vorrat leer ist */
static int mem_refill(size_t k) {
    mu_lock(&mem_mu);
    MemFree* b = mem_depot[k];
    if (b) MEM_DEPOT_SET(k, b->batch);
    mu_unlock(&mem_mu);
    if (!b) return 0;
    mem_free_list[k] = b;
    mem_free_count[k] = MEM_BATCH;
    return 1;
}

/* Die ersten MEM_BATCH Blöcke der Liste der Klasse k als Stapel in den Vorrat */
static void mem_spill(size_t k) {
    MemFree* head = mem_free_list[k];
    MemFree* tail = head;
    for (int i = 1; i < MEM_BATCH; i++) tail = tail->next;
    mem_free_list[k] = tail->next;
    mem_free_count[k] -= MEM_BATCH;
    tail->next = NULL;
    mu_lock(&mem_mu);
    head->batch = mem_depot[k];
    MEM_DEPOT_SET(k, head);
    mu_unlock(&mem_mu);
}

/* Mehr verlangt ein Programm nur aus Versehen: So groß ist kein Adressraum. Gefragt wird das
 * System dann gar nicht erst; AddressSanitizer bräche dabei selbst ab. */
#define MEM_MAX ((size_t)1 << 47)

#ifdef _WIN32
/* Unter Windows braucht auch das Wachsen des Stacks freien Speicher; fehlt er, endet der Prozess
 * mit dem Code eines Stacküberlaufs. Dieser Vorrat reicht für das Ende in mem_oom. */
static void* mem_spare;
#define MEM_SPARE ((size_t)1 << 18)
#endif

/* R-12.10: Fehlt Speicher, endet das Programm sofort. Aufräumen und Stacktrace brauchten wieder
 * welchen. Ein zweiter Thread, dem es ebenso geht, wartet hier auf das Ende. */
static void mem_oom(void) {
    static const char msg[] = "OutOfMemoryError: Not enough memory\n";
    static RtMutex once = RT_MUTEX_INIT;
    mu_lock(&once);
#ifdef _WIN32
    if (mem_spare) VirtualFree(mem_spare, 0, MEM_RELEASE);
#endif
    fflush(stdout);
    std_write(1, msg, (int64_t)sizeof msg - 1);
    fflush(stderr);
    proc_kill_all();
    _exit(2);
}

static void* mem_carve(size_t total) {
    if (mem_chunk_left < total) {
        mem_chunk_cur = (char*)malloc(MEM_CHUNK);
        if (!mem_chunk_cur) mem_oom();
        mem_chunk_left = MEM_CHUNK;
    }
    void* p = mem_chunk_cur;
    mem_chunk_cur += total;
    mem_chunk_left -= total;
    return p;
}

/* M52: Mit CRES_SANITIZE (T-8.7) geht jeder Block einzeln an malloc und free: ohne Freilisten,
 * Stücke und Vorrat sieht AddressSanitizer jeden Block mit seinen Grenzen und jede Freigabe, und
 * ThreadSanitizer deutet die Wiederverwendung eines Blocks in einem anderen Thread nicht als
 * Wettlauf. Der Kopf bleibt (MEM_LARGE), damit xfree und xrealloc unverändert lesen. */
#ifdef CRES_SANITIZE
#define MEM_POOLED 0
#else
#define MEM_POOLED 1
#endif

static void* xmalloc(size_t n) {
    if (n == 0) n = 1;
    if (MEM_POOLED && n <= MEM_SMALL) {
        size_t k = (n + 15) >> 4;   /* 1..64 */
        MemFree* f = mem_free_list[k];
        char* h;
        if (!f && MEM_DEPOT_PEEK(k) && mem_refill(k)) f = mem_free_list[k];
        if (f) {
            mem_free_list[k] = f->next;
            mem_free_count[k]--;
            h = (char*)f;
        } else {
            h = (char*)mem_carve(MEM_HDR + (k << 4));
        }
        *(uint32_t*)h = (uint32_t)k;
        return h + MEM_HDR;
    }
    char* h = n > MEM_MAX ? NULL : (char*)malloc(MEM_HDR + n);
    if (!h) mem_oom();
    *(uint32_t*)h = MEM_LARGE;
    return h + MEM_HDR;
}

#ifdef CRES_NATCHECK
/* M19: Mit CRES_NATCHECK wird ein freigegebener Block mit 0xDD überschrieben und erst nach
 * MEM_QUAR weiteren Freigaben wiederverwendet. Ein Zugriff über einen veralteten Ort trifft
 * dann das Muster (Art 0xDD, alive 0xDD) statt eines neuen, gültig aussehenden Objekts. */
#define MEM_QUAR 4096
static RT_TLS char** mem_quar = NULL;
static RT_TLS int mem_quar_at = 0;
#endif

static void xfree(void* p) {
    if (!p) return;
    char* h = (char*)p - MEM_HDR;
    uint32_t k = *(uint32_t*)h;
    if (k == MEM_LARGE) {
        free(h);
        return;
    }
#ifdef CRES_NATCHECK
    memset(p, 0xDD, (size_t)k << 4);
    if (!mem_quar) {
        mem_quar = (char**)calloc(MEM_QUAR, sizeof(char*));
        if (!mem_quar) mem_oom();
    }
    char* old = mem_quar[mem_quar_at];
    mem_quar[mem_quar_at] = h;
    mem_quar_at = (mem_quar_at + 1) % MEM_QUAR;
    if (!old) return;
    h = old;
    k = *(uint32_t*)h;
#endif
    MemFree* f = (MemFree*)h;
    f->next = mem_free_list[k];
    mem_free_list[k] = f;
    if (++mem_free_count[k] >= 2 * MEM_BATCH) mem_spill(k);
}

static void* xrealloc(void* p, size_t n) {
    if (!p) return xmalloc(n);
    if (n == 0) n = 1;
    char* h = (char*)p - MEM_HDR;
    uint32_t k = *(uint32_t*)h;
    if (k == MEM_LARGE) {
        if (!MEM_POOLED || n > MEM_SMALL) {
            char* q = n > MEM_MAX ? NULL : (char*)realloc(h, MEM_HDR + n);
            if (!q) mem_oom();
            return q + MEM_HDR;
        }
        void* q = xmalloc(n);
        memcpy(q, p, n);   /* der alte Block ist größer als MEM_SMALL >= n */
        free(h);
        return q;
    }
    size_t have = (size_t)k << 4;
    if (n <= have) return p;
    void* q = xmalloc(n);
    memcpy(q, p, have);
    xfree(p);
    return q;
}

/* ---------------------------------------------------------------- Text-Puffer */

typedef struct Buf {
    char* p;
    int64_t n, cap;
} Buf;

static void buf_need(Buf* b, int64_t n) {
    if (n > (int64_t)MEM_MAX - b->n - 1) mem_oom();
    if (b->n + n + 1 > b->cap) {
        int64_t c = b->cap ? b->cap * 2 : 64;
        while (c < b->n + n + 1) c *= 2;
        b->p = (char*)xrealloc(b->p, (size_t)c);
        b->cap = c;
    }
}

static void buf_add(Buf* b, const char* s, int64_t n) {
    buf_need(b, n);
    memcpy(b->p + b->n, s, (size_t)n);
    b->n += n;
    b->p[b->n] = 0;
}

static void buf_str(Buf* b, const char* s) { buf_add(b, s, (int64_t)strlen(s)); }

static void buf_fmt(Buf* b, const char* fmt, ...) {
    char tmp[512];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(tmp, sizeof tmp, fmt, ap);
    va_end(ap);
    if (n < 0) return;
    if (n < (int)sizeof tmp) {
        buf_add(b, tmp, n);
        return;
    }
    char* big = (char*)xmalloc((size_t)n + 1);
    va_start(ap, fmt);
    vsnprintf(big, (size_t)n + 1, fmt, ap);
    va_end(ap);
    buf_add(b, big, n);
    xfree(big);
}

/* ---------------------------------------------------------------- Standardausgabe und Fehlerausgabe
 *
 * Alles, was die Laufzeit ausgibt, geht durch std_write. In eine Datei oder Pipe gehen die Bytes,
 * wie sie sind. Eine Konsole von Windows deutete sie nach ihrer Codeseite, die selten UTF-8 ist;
 * an sie geht der Text deshalb in Breitzeichen (R-13.21). */

#ifdef _WIN32
typedef struct {
    HANDLE h;           /* NULL, wenn der Strom keine Konsole ist */
    char part[4];       /* Anfang eines Zeichens, dessen Rest der nächste Aufruf bringt */
    int npart;
} StdConsole;

static StdConsole std_con[2];
static HANDLE con_input = NULL;     /* die Standardeingabe, wenn sie eine Konsole ist */
static RtMutex std_mu = RT_MUTEX_INIT;

static HANDLE console_of(DWORD id) {
    DWORD mode;
    HANDLE h = GetStdHandle(id);
    return h && h != INVALID_HANDLE_VALUE && GetConsoleMode(h, &mode) ? h : NULL;
}

/* Länge von p ohne ein angefangenes Zeichen am Ende */
static int utf8_whole(const char* p, int n) {
    for (int k = 1; k <= 3 && k <= n; k++) {
        unsigned char b = (unsigned char)p[n - k];
        if ((b & 0xc0) == 0x80) continue;
        int need = b >= 0xf0 ? 4 : b >= 0xe0 ? 3 : b >= 0xc0 ? 2 : 1;
        return need > k ? n - k : n;
    }
    return n;
}

static int con_write(StdConsole* c, const char* p, int64_t n) {
    char buf[4096];
    wchar_t w[4096];
    while (n > 0) {
        int k = c->npart;
        memcpy(buf, c->part, (size_t)k);
        int m = n < (int64_t)sizeof buf - k ? (int)n : (int)sizeof buf - k;
        memcpy(buf + k, p, (size_t)m);
        p += m;
        n -= m;
        k += m;
        int whole = utf8_whole(buf, k);
        c->npart = k - whole;
        memcpy(c->part, buf + whole, (size_t)c->npart);
        /* ungültige Bytes werden dabei U+FFFD */
        int wn = whole ? MultiByteToWideChar(CP_UTF8, 0, buf, whole, w, 4096) : 0;
        for (int i = 0; i < wn;) {
            DWORD put = 0;
            if (!WriteConsoleW(c->h, w + i, (DWORD)(wn - i), &put, NULL) || put == 0) return 0;
            i += (int)put;
        }
    }
    return 1;
}
#else
static int out_tty = 0;             /* die Standardausgabe ist ein Terminal */
#endif

/* Fehler beim Schreiben der Standardausgabe (R-13.21). Sie hat einen Puffer, und ein Fehler zeigt
 * sich erst, wenn er geleert wird. out_err hält den ersten fest, den noch niemand gemeldet hat (als
 * errno); out_check macht daraus den Programmfehler OutputError, einmal: Was das Programm danach beim
 * Aufräumen ausgibt, geht verloren (out_lost). */
static int out_err = 0;
static int out_lost = 0;
/* Meldung, wenn niemand mehr liest (geschlossene Pipe); put_fatal zeigt sie nicht */
static const char out_closed[] = "standard output is closed";

static void std_reset(void) {
    errno = 0;
#ifdef _WIN32
    _set_doserrno(0);
#endif
}

/* errno nach einem gescheiterten Schreiben auf einen Standardstrom. 0, wenn es ihn nicht gibt: Ein
 * Programm, das ohne ihn gestartet ist, verliert, was es dorthin schreibt; das ist kein Fehler. */
static int std_errno(void) {
    int e = errno;
#ifdef _WIN32
    /* In eine geschlossene Pipe zu schreiben scheitert mit ERROR_NO_DATA; für die C-Laufzeit ist das EINVAL. */
    unsigned long os = 0;
    _get_doserrno(&os);
    if (os == ERROR_NO_DATA || os == ERROR_BROKEN_PIPE) e = EPIPE;
#endif
    return e == EBADF ? 0 : e ? e : EIO;
}

static void out_fail(void) {
    int e = std_errno();
    /* Was noch im Puffer steht, ginge sonst beim nächsten Leeren wieder hinaus; die C-Laufzeit von
     * Windows hat es schon verworfen. */
#if defined(__linux__)
    __fpurge(stdout);
#elif !defined(_WIN32)
    fpurge(stdout);
#endif
    clearerr(stdout);
    if (e && !RT_LD32(&out_err)) RT_ST32(&out_err, e);
}

/* Leert den Puffer der Standardausgabe; einen Fehler meldet das nächste out_check. Ohne std_reset:
 * Scheitert fflush, hat das Schreiben errno gesetzt, und jeder C-Aufruf und jeder Rückruf kommt hier
 * vorbei. */
static void out_flush(void) {
    if (fflush(stdout) != 0) out_fail();
}

/* Nach print, Console::write und main. Räumt das Programm schon nach einem Programmfehler auf, geht
 * die Ausgabe nur verloren. */
static int out_check(void) {
    int e = RT_LD32(&out_err);
    if (!e || RT_LD32(&out_lost)) return ST_OK;
    RT_ST32(&out_lost, 1);
    if (fatal_pending) return ST_OK;
    if (e == EPIPE) return rt_fatal("OutputError", "%s", out_closed);
    return rt_fatal("OutputError", "cannot write to standard output: %s (os error %d)", strerror(e), e);
}

/* Schreibt n Bytes auf die Standardausgabe oder die Fehlerausgabe; 0 bei einem Fehler, dann sagt
 * std_errno, welcher es war, und den der Standardausgabe hält out_err fest. Was früher auf die
 * Standardausgabe ging, steht vor der Fehlerausgabe (R-12.4, R-13.136); an einem Terminal steht jede
 * Ausgabe sofort da. */
static int std_write(int err, const char* p, int64_t n) {
    FILE* f = err ? stderr : stdout;
    int ok;
    if (err) out_flush();
    else if (RT_LD32(&out_lost)) return 1;
    std_reset();
#ifdef _WIN32
    if (std_con[err].h) {
        mu_lock(&std_mu);
        /* was C-Code mit printf geschrieben hat, steht noch im Puffer von f */
        fflush(f);
        ok = con_write(&std_con[err], p, n);
        mu_unlock(&std_mu);
        if (!ok) errno = EIO;
    } else
#endif
    ok = n <= 0 || fwrite(p, 1, (size_t)n, f) == (size_t)n;
    /* Die C-Laufzeit von Windows puffert die Fehlerausgabe für die Dauer eines Aufrufs und zählt die
     * Bytes als geschrieben, auch wenn das Leeren scheitert. */
    if (err && ferror(f)) {
        ok = 0;
        clearerr(f);
    }
#ifndef _WIN32
    if (ok && !err && out_tty && fflush(stdout) != 0) ok = 0;
#endif
    if (!ok && !err) out_fail();
    return ok;
}

/* ================================================================ Zahlen */

int rt_is_int_tag(uint8_t t) { return t >= RT_I8 && t <= RT_U64; }
int rt_is_num_tag(uint8_t t) { return t >= RT_I8 && t <= RT_F64; }
static int is_unsigned(uint8_t t) { return t >= RT_U8 && t <= RT_U64; }
static int is_float_tag(uint8_t t) { return t == RT_F32 || t == RT_F64; }


/* Ganzzahl mit 128 Bit (für exakte Ergebnisse wie i128 im Interpreter) */
typedef struct W {
    uint64_t lo;
    int64_t hi;
} W;

static W w_from_i(int64_t v) { W w; w.lo = (uint64_t)v; w.hi = v < 0 ? -1 : 0; return w; }
static W w_from_u(uint64_t v) { W w; w.lo = v; w.hi = 0; return w; }
static int w_neg_p(W a) { return a.hi < 0; }
static W w_add(W a, W b) { W r; r.lo = a.lo + b.lo; r.hi = (int64_t)((uint64_t)a.hi + (uint64_t)b.hi + (r.lo < a.lo ? 1u : 0u)); return r; }
static W w_negate(W a) { W r; r.lo = ~a.lo + 1; r.hi = (int64_t)(~(uint64_t)a.hi + (r.lo == 0 ? 1u : 0u)); return r; }
static W w_sub(W a, W b) { return w_add(a, w_negate(b)); }

static void mul64(uint64_t a, uint64_t b, uint64_t* hi, uint64_t* lo) {
    uint64_t a0 = a & 0xffffffffu, a1 = a >> 32, b0 = b & 0xffffffffu, b1 = b >> 32;
    uint64_t p00 = a0 * b0, p01 = a0 * b1, p10 = a1 * b0, p11 = a1 * b1;
    uint64_t mid = (p00 >> 32) + (p01 & 0xffffffffu) + (p10 & 0xffffffffu);
    *lo = (p00 & 0xffffffffu) | (mid << 32);
    *hi = p11 + (p01 >> 32) + (p10 >> 32) + (mid >> 32);
}

static W w_mul(W a, W b) {
    int na = w_neg_p(a), nb = w_neg_p(b);
    W ua = na ? w_negate(a) : a, ub = nb ? w_negate(b) : b;
    uint64_t hi, lo;
    mul64(ua.lo, ub.lo, &hi, &lo);
    hi += ua.lo * (uint64_t)ub.hi + (uint64_t)ua.hi * ub.lo;
    W r; r.lo = lo; r.hi = (int64_t)hi;
    return (na != nb) ? w_negate(r) : r;
}

/* Division und Rest mit Abschneiden gegen null; Operanden passen in 65 Bit */
static void w_divrem(W a, W b, W* q, W* r) {
    int na = w_neg_p(a), nb = w_neg_p(b);
    W ua = na ? w_negate(a) : a, ub = nb ? w_negate(b) : b;
    uint64_t qa = ua.lo / ub.lo, ra = ua.lo % ub.lo;
    W wq = w_from_u(qa), wr = w_from_u(ra);
    *q = (na != nb) ? w_negate(wq) : wq;
    *r = na ? w_negate(wr) : wr;
}

static int w_cmp(W a, W b) {
    if (a.hi != b.hi) return a.hi < b.hi ? -1 : 1;
    if (a.lo != b.lo) return a.lo < b.lo ? -1 : 1;
    return 0;
}

static W w_of(rv v) {
    switch (v.tag) {
    case RT_U8: case RT_U16: case RT_U32: case RT_U64: case RT_BYTE: return w_from_u(v.v.u);
    case RT_CHAR: return w_from_u(v.v.u);
    default: return w_from_i(v.v.i);
    }
}

static int w_fits(W v, uint8_t t) {
    switch (t) {
    case RT_I8: return w_cmp(v, w_from_i(-128)) >= 0 && w_cmp(v, w_from_i(127)) <= 0;
    case RT_I16: return w_cmp(v, w_from_i(-32768)) >= 0 && w_cmp(v, w_from_i(32767)) <= 0;
    case RT_I32: return w_cmp(v, w_from_i(INT32_MIN)) >= 0 && w_cmp(v, w_from_i(INT32_MAX)) <= 0;
    case RT_I64: return (v.hi == 0 && v.lo <= (uint64_t)INT64_MAX) || (v.hi == -1 && v.lo >= (uint64_t)INT64_MIN);
    case RT_U8: return v.hi == 0 && v.lo <= 255;
    case RT_U16: return v.hi == 0 && v.lo <= 65535;
    case RT_U32: return v.hi == 0 && v.lo <= 0xffffffffu;
    case RT_U64: return v.hi == 0;
    case RT_F32: case RT_F64: return 1;
    default: return 0;
    }
}

/* Betrag (hi:lo) mit Vorzeichen als Text */
static void mag_text(uint64_t hi, uint64_t lo, int neg, char* out) {
    char tmp[64];
    int n = 0;
    if (hi == 0 && lo == 0) tmp[n++] = '0';
    /* M17: was in 64 Bit passt, mit gewöhnlicher Division (dieselben Ziffern) */
    while (hi == 0 && lo != 0) {
        tmp[n++] = (char)('0' + lo % 10);
        lo /= 10;
    }
    while (hi != 0 || lo != 0) {
        /* (hi:lo) / 10 */
        uint64_t rh = hi % 10, qh = hi / 10;
        uint64_t q = 0, r = rh;
        for (int i = 63; i >= 0; i--) {
            r = (r << 1) | ((lo >> i) & 1);
            q <<= 1;
            if (r >= 10) { r -= 10; q |= 1; }
        }
        tmp[n++] = (char)('0' + r);
        hi = qh;
        lo = q;
    }
    int k = 0;
    if (neg) out[k++] = '-';
    while (n > 0) out[k++] = tmp[--n];
    out[k] = 0;
}
static void w_text(W v, char* out) {
    int neg = w_neg_p(v);
    W u = neg ? w_negate(v) : v;
    mag_text((uint64_t)u.hi, u.lo, neg, out);
}

static double w_to_f64(W v) {
    if (w_neg_p(v)) return -w_to_f64(w_negate(v));
    return (double)(uint64_t)v.hi * 18446744073709551616.0 + (double)v.lo;
}

/* R-4.11: direkt auf f32 runden; über double gäbe es zwei Rundungen */
static float w_to_f32(W v) {
    if (v.hi == 0) return (float)v.lo;
    if (v.hi == -1 && (int64_t)v.lo < 0) return (float)(int64_t)v.lo;
    return (float)w_to_f64(v);
}

static rv make_int_w(W v, uint8_t t) {
    rv r = rv_make(t);
    switch (t) {
    case RT_I8: r.v.i = (int8_t)v.lo; break;
    case RT_I16: r.v.i = (int16_t)v.lo; break;
    case RT_I32: r.v.i = (int32_t)v.lo; break;
    case RT_I64: r.v.i = (int64_t)v.lo; break;
    case RT_U8: case RT_BYTE: r.v.u = (uint8_t)v.lo; break;
    case RT_U16: r.v.u = (uint16_t)v.lo; break;
    case RT_U32: r.v.u = (uint32_t)v.lo; break;
    case RT_U64: r.v.u = v.lo; break;
    case RT_F32: r.v.i = 0; r.v.f32 = w_to_f32(v); break;
    case RT_F64: r.v.f = w_to_f64(v); break;
    case RT_CHAR: {
        uint32_t c = (uint32_t)v.lo;
        r.v.u = (c > 0x10ffff || (c >= 0xd800 && c <= 0xdfff)) ? 0 : c;
        break;
    }
    default: r.tag = RT_I32; r.v.i = (int32_t)v.lo; break;
    }
    return r;
}

rv rt_int_slow(int64_t v, uint8_t tag) { return make_int_w(w_from_i(v), tag); }
rv rt_uint_slow(uint64_t v, uint8_t tag) { return make_int_w(w_from_u(v), tag); }

static const char* prim_name(uint8_t t) {
    switch (t) {
    case RT_BOOL: return "bool";
    case RT_CHAR: return "char";
    case RT_BYTE: return "byte";
    case RT_STR: return "string";
    case RT_I8: return "i8";
    case RT_I16: return "i16";
    case RT_I32: return "i32";
    case RT_I64: return "i64";
    case RT_U8: return "ui8";
    case RT_U16: return "ui16";
    case RT_U32: return "ui32";
    case RT_U64: return "ui64";
    case RT_F32: return "f32";
    case RT_F64: return "f64";
    default: return "?";
    }
}

/* R-4.6: automatische Umwandlungen zwischen Zahltypen */
static int auto_converts(uint8_t from, uint8_t to) {
    switch (from) {
    case RT_I8: return to == RT_I16 || to == RT_I32 || to == RT_I64 || to == RT_F32 || to == RT_F64;
    case RT_I16: return to == RT_I32 || to == RT_I64 || to == RT_F32 || to == RT_F64;
    case RT_I32: return to == RT_I64 || to == RT_F64;
    case RT_U8: return to == RT_U16 || to == RT_U32 || to == RT_U64 || to == RT_I16 || to == RT_I32 || to == RT_I64 || to == RT_F32 || to == RT_F64;
    case RT_U16: return to == RT_U32 || to == RT_U64 || to == RT_I32 || to == RT_I64 || to == RT_F32 || to == RT_F64;
    case RT_U32: return to == RT_U64 || to == RT_I64 || to == RT_F64;
    case RT_F32: return to == RT_F64;
    default: return 0;
    }
}

static int conv_or_same(uint8_t a, uint8_t b) { return a == b || auto_converts(a, b); }

static const uint8_t NUMERIC[10] = { RT_I8, RT_I16, RT_I32, RT_I64, RT_U8, RT_U16, RT_U32, RT_U64, RT_F32, RT_F64 };

/* R-4.12: gemeinsamer Zahltyp; 0 wenn keiner */
static uint8_t common_numeric_calc(uint8_t a, uint8_t b) {
    int both_int = rt_is_int_tag(a) && rt_is_int_tag(b);
    uint8_t cands[10];
    int n = 0;
    for (int i = 0; i < 10; i++) {
        uint8_t t = NUMERIC[i];
        if (conv_or_same(a, t) && conv_or_same(b, t) && (!both_int || rt_is_int_tag(t))) cands[n++] = t;
    }
    for (int i = 0; i < n; i++) {
        int all = 1;
        for (int j = 0; j < n; j++) if (!conv_or_same(cands[i], cands[j])) all = 0;
        if (all) return cands[i];
    }
    return 0;
}

static uint8_t cn_table[32][32];

/* Vor dem ersten Thread (rt_main); danach lesen alle nur noch */
static void numeric_start(void) {
    for (int x = RT_I8; x <= RT_F64; x++)
        for (int y = RT_I8; y <= RT_F64; y++) cn_table[x][y] = common_numeric_calc((uint8_t)x, (uint8_t)y);
}

static uint8_t common_numeric(uint8_t a, uint8_t b) { return cn_table[a & 31][b & 31]; }

static double as_f64(rv v) {
    switch (v.tag) {
    case RT_F32: return (double)v.v.f32;
    case RT_F64: return v.v.f;
    default: return w_to_f64(w_of(v));
    }
}

static int has_f64(rv v) { return rt_is_num_tag(v.tag); }

rv rt_num_to(rv v, uint8_t p) {
    if (p == RT_F32) {
        if (v.tag == RT_F32) return v;
        return rv_f32((float)as_f64(v));
    }
    if (p == RT_F64) return rv_f64(as_f64(v));
    if (!rt_is_int_tag(v.tag) && v.tag != RT_BYTE && v.tag != RT_CHAR) return make_int_w(w_from_i(0), p);
    return make_int_w(w_of(v), p);
}

/* ================================================================ Fehler */

RTrace rt_trace(void) {
    RTrace t;
    /* im Releasemodus stehen keine Namen in rt_frames (rt_enter_rel) */
    t.n = rt_release ? 0 : rt_fdepth;
    t.labels = (const char**)xmalloc(sizeof(char*) * (size_t)(t.n + 1));
    for (int i = 0; i < t.n; i++) {
        int k = rt_fdepth - 1 - i;
        t.labels[i] = k < RT_MAX_DEPTH ? rt_frames[k] : "";
    }
    return t;
}

static char* vformat(const char* fmt, va_list ap) {
    va_list ap2;
    va_copy(ap2, ap);
    int n = vsnprintf(NULL, 0, fmt, ap2);
    va_end(ap2);
    char* s = (char*)xmalloc((size_t)n + 1);
    vsnprintf(s, (size_t)n + 1, fmt, ap);
    return s;
}

/* Die Meldung eines Programmfehlers ist ein C-String. U+0000 aus einem Text des Programms steht
 * darin als C0 80; diese Bytes kommen in gültigem UTF-8 nicht vor. fatal_add macht daraus wieder
 * das Zeichen. */
static void fatal_text(Buf* b, const char* s, int64_t n) {
    buf_str(b, "");
    int64_t from = 0;
    for (int64_t i = 0; i < n; i++) {
        if (s[i]) continue;
        buf_add(b, s + from, i - from);
        buf_add(b, "\xC0\x80", 2);
        from = i + 1;
    }
    buf_add(b, s + from, n - from);
}

static void fatal_add(Buf* b, const char* s) {
    for (; *s; s++) {
        int nul = (unsigned char)s[0] == 0xC0 && (unsigned char)s[1] == 0x80;
        buf_add(b, nul ? "" : s, 1);
        s += nul;
    }
}

static void put_fatal_line(const char* name, const char* msg, const char* more) {
    Buf b = { 0 };
    buf_str(&b, name ? name : "?");
    buf_str(&b, ": ");
    fatal_add(&b, msg ? msg : "");
    fatal_add(&b, more ? more : "");
    buf_str(&b, "\n");
    std_write(1, b.p, b.n);
    xfree(b.p);
}

static int fatal_v(const char* name, char* msg) {
    if (fatal_pending) {
        /* combine (R-9.14): Der erste Programmfehler bleibt die Ursache. Mit Threads werden
         * weitere Programmfehler beim Abwickeln nicht gemeldet (R-16.6, M60: l30). */
        if (sync_fatal_reported()) {
            xfree(msg);
        } else {
            Buf b = { 0 };
            buf_str(&b, fatal_msg);
            buf_fmt(&b, "; during cleanup also %s: %s", name, msg);
            xfree(fatal_msg);
            xfree(msg);
            fatal_msg = b.p;
        }
        /* R-9.14: Ein weiterer Programmfehler beim Aufräumen beendet das Programm sofort. */
        abort_now();
        return ST_FATAL;
    }
    fatal_pending = 1;
    fatal_name = name;
    fatal_msg = msg;
    fatal_trace = rt_trace();
    /* R-16.6: Der erste Programmfehler bricht alle anderen Threads ab. */
    if (rt_mt) sync_first_fatal(name, msg, fatal_trace);
    return ST_FATAL;
}

int rt_fatal(const char* name, const char* fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    char* msg = vformat(fmt, ap);
    va_end(ap);
    return fatal_v(name, msg);
}

int rt_internal(const char* msg) { return rt_fatal("InternalError", "%s", msg); }

/* R-9.14: Eine Exception verlässt beim Aufräumen nach einem Programmfehler einen finally-Block:
 * Das Programm endet sofort. */
void rt_cleanup_abort(int st) {
    if (st == ST_THROW && fatal_pending && !sync_fatal_reported()) {
        rv ex = rt_take_exc();
        rv msg;
        rt_describe(&msg, ex);
        const char* name = (ex.tag == RT_OBJ && ((RObj*)ex.v.p)->cls) ? ((RObj*)ex.v.p)->cls->name : "";
        Buf b = { 0 };
        buf_str(&b, fatal_msg ? fatal_msg : "");
        buf_fmt(&b, "; during cleanup also %s: %s", name, rt_s(msg)->data);
        xfree(fatal_msg);
        fatal_msg = b.p;
    }
    abort_now();
}

/* R-9.10: Eine Exception aus finally ersetzt die laufende old; old kommt in das Feld suppressed
 * (Index idx) der neuen. */
int rt_suppress(rv old, int idx) {
    if (rt_exc.tag == RT_OBJ && idx >= 0) {
        RObj* o = (RObj*)rt_exc.v.p;
        if (idx < o->len && o->slots[idx].tag == RT_OBJ) {
            rt_vec_push((RObj*)o->slots[idx].v.p, old);
            return ST_THROW;
        }
    }
    int d = rt_drop(old);
    return d ? d : ST_THROW;
}

/* Native Grundwerte (M7): langsame Fälle über die rv-Pfade, damit Meldungen, Überlauf und
 * Releasemodus genau wie im Interpreter sind */
int rn_arith_slow(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) {
    rv v;
    int st = rt_arith(&v, op, rn_box(a, tag), rn_box(b, tag));
    if (st == ST_OK) {
        if (v.tag != tag) st = rt_convert_exact(&v, tag);
        *out = v.v.i;
    }
    return st;
}

int rn_neg_slow(int64_t* out, int64_t a, uint8_t tag) {
    rv v;
    int st = rt_neg(&v, rn_box(a, tag));
    if (st == ST_OK) *out = v.v.i;
    return st;
}

int rn_incdec_slow(int64_t* out, int64_t a, int d, uint8_t tag) {
    rv v;
    int st = rt_incdec(&v, rn_box(a, tag), d);
    if (st == ST_OK) *out = v.v.i;
    return st;
}

static int vec_locate(RObj** out, int64_t* pos, rv ov, rv idx);

int rn_index_slow(int64_t* out, rv obj, int64_t i) {
    rv v;
    int st = rt_index_slow(&v, obj, rv_i64(i));
    if (st == ST_OK) *out = v.v.i;
    return st;
}

int rn_index_f_slow(double* out, rv obj, int64_t i) {
    rv v;
    int st = rt_index_slow(&v, obj, rv_i64(i));
    if (st == ST_OK) {
        v = rt_conv_num(v, RT_F64);
        *out = v.v.f;
    }
    return st;
}

int rn_set_index_slow(rv obj, int64_t i, rv val) {
    if ((obj.tag == RT_OBJ || obj.tag == RT_SLICE) && ((RObj*)obj.v.p)->ek) {
        /* M33: kompakter Vektor */
        RObj* o;
        int64_t pos;
        int st = vec_locate(&o, &pos, obj, rv_i64(i));
        if (st) return st;
        rt_vec_put(o, pos, val);
        return ST_OK;
    }
    rv* p;
    int st = rt_index_slot(&p, obj, rv_i64(i));
    if (st) return st;
    rv old = *p;
    *p = val;
    return rt_drop(old);
}

/* M34: push und pop mit Art, wenn der schnelle Pfad nicht greift (anderer Vektor, voll, leer) */
int rn_push_slow(rv recv, rv x) {
    rv out;
    return rt_bm_push(&out, recv, x);
}

int rn_pop_slow(int64_t* out, rv recv) {
    rv v, none[1];
    int st = rt_bm_pop(&v, recv, none);
    if (st == ST_OK) *out = v.v.i;
    return st;
}

int rn_pop_f_slow(double* out, rv recv) {
    rv v, none[1];
    int st = rt_bm_pop(&v, recv, none);
    if (st == ST_OK) *out = v.tag == RT_F32 ? (double)v.v.f32 : v.v.f;
    return st;
}

/* M34: insert und remove auf einem kompakten Vektor der Art k; sonst der allgemeine Weg */
int rn_insert_k(rv recv, int64_t i, rv x, uint8_t k) {
    rv out, args[2];
    if (recv.tag == RT_OBJ) {
        RObj* o = (RObj*)recv.v.p;
        if (!o->cls && o->ek == k && o->len < o->cap && i >= 0 && i <= o->len) {
            size_t es = (size_t)rt_ek_width(k);
            memmove((char*)o->slots + es * (size_t)(i + 1), (char*)o->slots + es * (size_t)i, es * (size_t)(o->len - i));
            rt_ek_seti(o->slots, k, i, x.v.i);
            o->len++;
            return ST_OK;
        }
    }
    args[0] = rv_i64(i);
    args[1] = x;
    return rt_bm(&out, recv, BM_insert, 2, args);
}

static int rn_remove_at(rv recv, int64_t i, uint8_t k) {
    RObj* o = (RObj*)recv.v.p;
    size_t es = (size_t)rt_ek_width(k);
    memmove((char*)o->slots + es * (size_t)i, (char*)o->slots + es * (size_t)(i + 1), es * (size_t)(o->len - i - 1));
    o->len--;
    return ST_OK;
}

int rn_remove_k(int64_t* out, rv recv, int64_t i, uint8_t k) {
    rv v, args[1];
    int st;
    if (recv.tag == RT_OBJ) {
        RObj* o = (RObj*)recv.v.p;
        if (!o->cls && o->ek == k && i >= 0 && i < o->len) {
            *out = rt_ek_geti(o->slots, k, i);
            return rn_remove_at(recv, i, k);
        }
    }
    args[0] = rv_i64(i);
    st = rt_bm(&v, recv, BM_remove, 1, args);
    if (st == ST_OK) *out = v.v.i;
    return st;
}

int rn_remove_fk(double* out, rv recv, int64_t i, uint8_t k) {
    rv v, args[1];
    int st;
    if (recv.tag == RT_OBJ) {
        RObj* o = (RObj*)recv.v.p;
        if (!o->cls && o->ek == k && i >= 0 && i < o->len) {
            *out = rt_ek_getf(o->slots, k, i);
            return rn_remove_at(recv, i, k);
        }
    }
    args[0] = rv_i64(i);
    st = rt_bm(&v, recv, BM_remove, 1, args);
    if (st == ST_OK) *out = v.tag == RT_F32 ? (double)v.v.f32 : v.v.f;
    return st;
}

int rn_len_slow(int64_t* out, rv obj, int bytes) {
    rv v;
    int st = rt_member_len_slow(&v, obj, bytes);
    if (st == ST_OK) *out = v.v.i;
    return st;
}

/* CRES_NATCHECK: native Lesezugriffe prüfen die Art des Werts (Prüfung des Generators) */
int64_t rn_check(const rv* x, uint8_t tag) {
    if (x->tag != tag) {
        fprintf(stderr, "CRES_NATCHECK: kind %d instead of %d\n", (int)x->tag, (int)tag);
        fflush(stderr);
        abort();
    }
    return x->v.i;
}

/* M19: Ein Ort über einen Index (rn_index_ref) gehört zu einem lebenden Vektor; ein
 * freigegebener trägt alive 0 oder das Muster aus xfree */
void rn_check_live(const RObj* o) {
    if (o->alive != 1 || o->freed) {
        fprintf(stderr, "CRES_NATCHECK: vector not alive (alive %d)\n", (int)o->alive);
        fflush(stderr);
        abort();
    }
}

double rn_checkf(const rv* x) {
    if (x->tag != RT_F64) {
        fprintf(stderr, "CRES_NATCHECK: kind %d instead of %d\n", (int)x->tag, (int)RT_F64);
        fflush(stderr);
        abort();
    }
    return x->v.f;
}

/* langsame Fälle der nativen Hilfen aus M17: über rt_arith und rt_cast_prim wie im Interpreter */
int rn_shift_slow(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) {
    rv v;
    int st = rt_arith(&v, op, rn_box(a, tag), rv_i64(b));
    if (st == ST_OK) *out = v.v.i;
    return st;
}

int rn_f2i_slow(int64_t* out, double x, uint8_t tag) {
    rv v;
    int st = rt_cast_prim(&v, rv_f64(x), tag);
    if (st == ST_OK) *out = v.v.i;
    return st;
}

int rn_cast_i_slow(int64_t* out, int64_t x, uint8_t tag) {
    rv v;
    int st = rt_cast_prim(&v, rv_i64(x), tag);
    if (st == ST_OK) *out = v.v.i;
    return st;
}

double rn_i2f_slow(int64_t x) {
    return rt_num_to(rv_i64(x), RT_F64).v.f;
}

/* M34: cast aus ui64; x sind die Bits des Werts */
int rn_cast_u_slow(int64_t* out, int64_t x, uint8_t tag) {
    rv v;
    int st = rt_cast_prim(&v, rv_mk(x, 0, RT_U64, F_OWN), tag);
    if (st == ST_OK) *out = v.v.i;
    return st;
}

float rn_gmod(float a, float b) {
    return fmodf(a, b);
}

float rn_checkg(const rv* x) {
    if (x->tag != RT_F32) {
        fprintf(stderr, "CRES_NATCHECK: kind %d instead of %d\n", (int)x->tag, (int)RT_F32);
        fflush(stderr);
        abort();
    }
    return x->v.f32;
}

double rn_fmod(double a, double b) {
    return fmod(a, b);
}

/* Stand nach einer Freigabe mit dem Status d, wenn davor st galt. Ersetzt ein Programmfehler die
 * laufende Exception, wird sie hier freigegeben (R-9.14). */
int rt_combine(int st, int d) {
    if (d == ST_FATAL) {
        if (st == ST_THROW) {
            rt_trace_free(rt_trace_take());
            rt_drop(rt_take_exc());
        }
        return ST_FATAL;
    }
    if (st != ST_OK) return st;
    return d;
}

int rt_drop_ret(int st, rv* ret) {
    rv v = *ret;
    *ret = rv_void();
    return rt_combine(st, rt_drop(v));
}

/* wie rt_combine, während ein return mit dem Wert *ret läuft: Ersetzt ihn ein Programmfehler, endet
 * der schon berechnete Wert sofort (R-9.11) */
int rt_combine_ret(int st, int d, rv* ret) {
    if (st == ST_RET && d == ST_FATAL) return rt_drop_ret(ST_FATAL, ret);
    return rt_combine(st, d);
}

int rt_undo(int64_t mark, rv v, int st) {
    st = rt_trelease(mark, st);
    return rt_combine(st, rt_drop(v));
}

int rt_drop_args(int st, const rv* args, int n) {
    for (int i = n - 1; i >= 0; i--) st = rt_combine(st, rt_drop(args[i]));
    return st;
}

/* M52: Die Stapelspur der laufenden Exception gehört rt_exc_trace. Ein neuer Wurf gibt die alte
 * frei; wer die Spur aufbewahrt (finally, Destruktoren, Threads), nimmt sie mit rt_trace_take
 * heraus und setzt sie mit rt_trace_put wieder ein oder gibt sie mit rt_trace_free frei. */
void rt_trace_free(RTrace t) {
    xfree(t.labels);
}

RTrace rt_trace_take(void) {
    RTrace t = rt_exc_trace;
    rt_exc_trace.labels = NULL;
    rt_exc_trace.n = 0;
    return t;
}

void rt_trace_put(RTrace t) {
    xfree(rt_exc_trace.labels);
    rt_exc_trace = t;
}

int rt_throw(rv ex) {
    rt_exc = ex;
    rt_trace_put(rt_trace());
    return ST_THROW;
}

rv rt_take_exc(void) {
    rv e = rt_exc;
    rt_exc = rv_null();
    return e;
}

/* mit Länge: Ein Text aus dem Programm kann U+0000 enthalten. */
static int throw_std_n(const char* full, const char* msg, int64_t len) {
    rv a[1];
    a[0] = rt_str_from(msg, len);
    rv ex;
    int st = rt_std_new(&ex, full, 1, a);
    if (st) return st;
    return rt_throw(ex);
}

int rt_throw_std(const char* full, const char* msg) { return throw_std_n(full, msg, (int64_t)strlen(msg)); }

/* IOException oder eine Klasse darunter mit dem Text aus msg, der danach verbraucht ist, und dem
 * betroffenen Pfad oder Ziel */
static int throw_path(const char* cls, Buf* msg, rv path) {
    rv a[2];
    a[0] = rt_str_from(msg->p, msg->n);
    a[1] = path;
    xfree(msg->p);
    rv ex;
    int st = rt_std_new(&ex, cls, 2, a);
    if (st) return st;
    return rt_throw(ex);
}

static int io_error_text(Buf* msg, rv path) { return throw_path("cres.core.IOException", msg, path); }

static int io_error(const char* msg, const char* path) {
    Buf m = { 0 };
    buf_str(&m, msg);
    return io_error_text(&m, rt_str_c(path));
}

/* ================================================================ Rahmen */

/* Der seltene Weg von rt_enter: Stapel voll oder Abbruch (R-16.6). Ein Thread, der schon
 * abgewickelt wird, ruft weiter Destruktoren und finally-Blöcke auf. Damit sie auch nach einem
 * Überlauf laufen, liegt die Grenze danach um RT_DEPTH_UNWIND Aufrufe tiefer (R-12.10). */
#define RT_DEPTH_UNWIND 1000
static RT_TLS int depth_over = 0;

int rt_enter_slow(const char* label) {
    if (rt_fdepth >= rt_max_depth + depth_over) {
        depth_over = RT_DEPTH_UNWIND;
        return rt_fatal("StackOverflowError", "More than %d nested calls", rt_max_depth);
    }
    int st = rt_cancel_point();
    if (st) return st;
    /* jenseits von RT_MAX_DEPTH (Native::callDepth, M21) ohne Namen */
    if (rt_fdepth < RT_MAX_DEPTH) rt_frames[rt_fdepth] = label;
    rt_fdepth++;
    return ST_OK;
}

int rt_depth(void) { return rt_fdepth; }

/* Tiefenprüfung über die Stapeladresse (M31, erzeugter Code im Releasemodus). Die Grenze eines
 * Threads liegt RT_STACK_BUDGET unter der Adresse seines ersten Aufrufs, höchstens aber so
 * tief, dass RT_STACK_RESERVE für die Laufzeit und das Aufräumen bleiben. Nach
 * Native::callDepth (M21) gilt der ganze Stapel bis auf die Reserve. Nach einem Überlauf rückt
 * die Grenze um RT_STACK_UNWIND tiefer, damit Destruktoren und finally-Blöcke beim Abwickeln
 * laufen können. */
#define RT_STACK_BUDGET ((uintptr_t)512 << 20)
#define RT_STACK_RESERVE ((uintptr_t)64 << 20)
#define RT_STACK_UNWIND ((uintptr_t)16 << 20)
RT_TLS uintptr_t rt_slimit = UINTPTR_MAX;
static RT_TLS uintptr_t stack_min = 0;      /* tiefste zulässige Grenze */
static RT_TLS uintptr_t stack_top = 0;      /* Adresse beim Festlegen der Grenze */
static RT_TLS int stack_over = 0;
static volatile int stack_wide = 0;

static void stack_init(uintptr_t sp) {
    uintptr_t low = 0;
#ifdef _WIN32
    ULONG_PTR lo = 0, hi = 0;
    GetCurrentThreadStackLimits(&lo, &hi);
    low = (uintptr_t)lo;
#elif defined(__APPLE__)
    low = (uintptr_t)pthread_get_stackaddr_np(pthread_self()) - pthread_get_stacksize_np(pthread_self());
#elif defined(__linux__)
    pthread_attr_t a;
    if (pthread_getattr_np(pthread_self(), &a) == 0) {
        void* addr = NULL;
        size_t size = 0;
        if (pthread_attr_getstack(&a, &addr, &size) == 0) low = (uintptr_t)addr;
        pthread_attr_destroy(&a);
    }
#endif
    /* unbekannter Stapel: vorsichtig 1 MB */
    uintptr_t avail = (low && sp > low) ? sp - low : (uintptr_t)1 << 20;
    uintptr_t reserve = avail / 4;
    if (reserve > RT_STACK_RESERVE) reserve = RT_STACK_RESERVE;
    uintptr_t budget = avail - reserve;
    stack_min = sp - budget - reserve / 2;
    if (!stack_wide && budget > RT_STACK_BUDGET) budget = RT_STACK_BUDGET;
    rt_slimit = sp - budget;
    stack_top = sp;
    stack_over = 0;
}

int rt_enter_stack_slow(uintptr_t sp) {
    if (rt_slimit == UINTPTR_MAX) stack_init(sp);
    if (sp < rt_slimit) {
        int mb = (int)((stack_top - rt_slimit) >> 20);
        if (!stack_over) {
            stack_over = 1;
            uintptr_t nl = rt_slimit - RT_STACK_UNWIND;
            if (nl < stack_min || nl > rt_slimit) nl = stack_min;
            if (nl < rt_slimit) rt_slimit = nl;
        }
        return rt_fatal("StackOverflowError", "The call stack is larger than %d MB", mb);
    }
    if (RT_LD32(&rt_cancel)) return rt_cancel_point();
    return ST_OK;
}

/* ================================================================ Strings */

static RStr* str_alloc(int64_t len) {
    RStr* s = (RStr*)xmalloc(sizeof(RStr) + (size_t)len + 1);
    s->rc = 1;
    s->len = len;
    s->chars = -1;
    s->data[len] = 0;
    return s;
}

static rv rv_str(RStr* s, uint8_t form) {
    return rv_mk((int64_t)(intptr_t)s, 0, RT_STR, form);
}

rv rt_str_from(const char* p, int64_t len) {
    RStr* s = str_alloc(len);
    memcpy(s->data, p, (size_t)len);
    return rv_str(s, F_OWN);
}

rv rt_str_c(const char* p) { return rt_str_from(p, (int64_t)strlen(p)); }

/* M7: Literale sind programmweit eindeutig. Jede Stelle im erzeugten Code hat ihren eigenen
 * Zwischenspeicher (cache); beim ersten Gebrauch sucht sie den Text in dieser Tabelle, sodass
 * gleiche Texte dasselbe Objekt ergeben (rc == RT_INTERNED). Zwei verschiedene solche Objekte
 * haben verschiedenen Text; rt_equal vergleicht sie deshalb ohne memcmp. */
static RStr** lit_tab = NULL;
static size_t lit_cap = 0, lit_n = 0;

static uint64_t lit_hash(const char* p, int64_t len) {
    uint64_t h = 1469598103934665603ULL;
    for (int64_t i = 0; i < len; i++) h = (h ^ (unsigned char)p[i]) * 1099511628211ULL;
    return h;
}

static RStr* lit_intern_locked(const char* p, int64_t len);

static RStr* lit_intern(const char* p, int64_t len) {
    if (!rt_mt) return lit_intern_locked(p, len);
    mu_lock(&tab_mu);
    RStr* s = lit_intern_locked(p, len);
    mu_unlock(&tab_mu);
    return s;
}

static RStr* lit_intern_locked(const char* p, int64_t len) {
    if ((lit_n + 1) * 2 > lit_cap) {
        size_t cap = lit_cap ? lit_cap * 2 : 1024;
        RStr** tab = (RStr**)calloc(cap, sizeof(RStr*));
        if (!tab) mem_oom();
        for (size_t i = 0; i < lit_cap; i++) {
            RStr* s = lit_tab[i];
            if (!s) continue;
            size_t k = (size_t)lit_hash(s->data, s->len) & (cap - 1);
            while (tab[k]) k = (k + 1) & (cap - 1);
            tab[k] = s;
        }
        free(lit_tab);
        lit_tab = tab;
        lit_cap = cap;
    }
    size_t k = (size_t)lit_hash(p, len) & (lit_cap - 1);
    while (lit_tab[k]) {
        RStr* s = lit_tab[k];
        if (s->len == len && memcmp(s->data, p, (size_t)len) == 0) return s;
        k = (k + 1) & (lit_cap - 1);
    }
    RStr* s = str_alloc(len);
    memcpy(s->data, p, (size_t)len);
    s->rc = RT_INTERNED;
    lit_tab[k] = s;
    lit_n++;
    return s;
}

rv rt_lit_new(RStr** cache, const char* p, int64_t len) {
    /* M52: Zwei Threads können dasselbe Literal zugleich anlegen; beide schreiben denselben
     * Zeiger, mit Release, damit ein Leser in rt_lit auch den Text sieht */
    RStr* s = lit_intern(p, len);
    RT_STLIT(cache, s);
    return rv_str(s, F_OWN);
}

/* Der Getter einer static const hat den Wert v berechnet. Mehrere Threads können zugleich beim
 * ersten Lesen sein: Der erste legt seinen Wert ab, die Werte der anderen verfallen. *flag wird
 * mit Release gesetzt, damit ein Leser danach den ganzen Wert sieht. */
void rt_static_set(rv* place, int* flag, rv v) {
    int mt = rt_mt;
    if (mt) mu_lock(&tab_mu);
    int first = *flag == 0;
    if (first) {
        *place = v;
        RT_STREL32(flag, 1);
    }
    if (mt) mu_unlock(&tab_mu);
    if (!first) (void)rt_drop(v);
}

/* M53: Der leere String für einen Wert, der kein string ist, steht fest im Programm. Vorher
 * legte ihn der erste Aufruf an; zwei Threads konnten das zugleich tun (Datenrennen, und einer
 * der beiden Blöcke ging verloren). Unvergänglich (rc < 0), Zeichenzahl schon gezählt: Niemand
 * schreibt ihn. */
static struct {
    int64_t rc;
    int64_t len;
    int64_t chars;
    char data[8];
} str_none = {-1, 0, 0, {0}};

RStr* rt_s(rv v) {
    if (v.tag == RT_STR) return (RStr*)v.v.p;
    return (RStr*)&str_none;
}

/* M44: Verkettung von n Strings mit einer Längenberechnung und einem Anlegen (CGen fasst eine
   Kette von + über string zusammen); die Teile werden nur gelesen. */
int rt_str_concat(rv* out, int n, const rv* parts) {
    int64_t len = 0, chars = 0;
    for (int i = 0; i < n; i++) {
        RStr* x = rt_s(parts[i]);
        len += x->len;
        int64_t xc = RT_LD64(&x->chars);   /* M52: ein anderer Thread darf ihn zugleich setzen */
        chars = chars >= 0 && xc >= 0 ? chars + xc : -1;
    }
    RStr* s = str_alloc(len);
    char* d = s->data;
    for (int i = 0; i < n; i++) {
        RStr* x = rt_s(parts[i]);
        memcpy(d, x->data, (size_t)x->len);
        d += x->len;
    }
    s->chars = chars;
    *out = rv_str(s, F_OWN);
    return ST_OK;
}

static rv buf_take(Buf* b) {
    rv r = rt_str_from(b->p ? b->p : "", b->n);
    xfree(b->p);
    return r;
}

/* UTF-8 */
static int utf8_dec(const char* s, int64_t n, int64_t i, uint32_t* c) {
    unsigned char b = (unsigned char)s[i];
    if (b < 0x80) { *c = b; return 1; }
    if ((b & 0xe0) == 0xc0 && i + 1 < n) { *c = ((uint32_t)(b & 0x1f) << 6) | (s[i + 1] & 0x3f); return 2; }
    if ((b & 0xf0) == 0xe0 && i + 2 < n) { *c = ((uint32_t)(b & 0x0f) << 12) | ((uint32_t)(s[i + 1] & 0x3f) << 6) | (s[i + 2] & 0x3f); return 3; }
    if (i + 3 < n) { *c = ((uint32_t)(b & 0x07) << 18) | ((uint32_t)(s[i + 1] & 0x3f) << 12) | ((uint32_t)(s[i + 2] & 0x3f) << 6) | (s[i + 3] & 0x3f); return 4; }
    *c = 0xfffd;
    return 1;
}

static int utf8_enc(uint32_t c, char* out) {
    if (c < 0x80) { out[0] = (char)c; return 1; }
    if (c < 0x800) { out[0] = (char)(0xc0 | (c >> 6)); out[1] = (char)(0x80 | (c & 0x3f)); return 2; }
    if (c < 0x10000) { out[0] = (char)(0xe0 | (c >> 12)); out[1] = (char)(0x80 | ((c >> 6) & 0x3f)); out[2] = (char)(0x80 | (c & 0x3f)); return 3; }
    out[0] = (char)(0xf0 | (c >> 18)); out[1] = (char)(0x80 | ((c >> 12) & 0x3f)); out[2] = (char)(0x80 | ((c >> 6) & 0x3f)); out[3] = (char)(0x80 | (c & 0x3f));
    return 4;
}

static int utf8_valid(const unsigned char* s, int64_t n) {
    int64_t i = 0;
    while (i < n) {
        unsigned char b = s[i];
        if (b < 0x80) { i++; continue; }
        int k;
        uint32_t c, min;
        if ((b & 0xe0) == 0xc0) { k = 1; c = b & 0x1f; min = 0x80; }
        else if ((b & 0xf0) == 0xe0) { k = 2; c = b & 0x0f; min = 0x800; }
        else if ((b & 0xf8) == 0xf0) { k = 3; c = b & 0x07; min = 0x10000; }
        else return 0;
        for (int j = 1; j <= k; j++) {
            if (i + j >= n || (s[i + j] & 0xc0) != 0x80) return 0;
            c = (c << 6) | (s[i + j] & 0x3f);
        }
        if (c < min || c > 0x10ffff || (c >= 0xd800 && c <= 0xdfff)) return 0;
        i += k + 1;
    }
    return 1;
}

int64_t rt_str_chars(RStr* s) {
    /* M52: Ein geteilter String darf in mehreren Threads zugleich gezählt werden; alle schreiben
     * denselben Wert */
    int64_t c = RT_LD64(&s->chars);
    if (c < 0) {
        c = 0;
        for (int64_t i = 0; i < s->len; i++)
            if (((unsigned char)s->data[i] & 0xc0) != 0x80) c++;
        RT_ST64(&s->chars, c);
    }
    return c;
}

/* Byteposition des Zeichens k */
static int64_t char_pos(RStr* s, int64_t k) {
    if (rt_str_chars(s) == s->len) return k;
    int64_t i = 0;
    while (k > 0 && i < s->len) {
        i++;
        while (i < s->len && ((unsigned char)s->data[i] & 0xc0) == 0x80) i++;
        k--;
    }
    return i;
}

/* ---------------------------------------------------------------- Unicode */
/* Tabellen nach Unicode 16.0 (R-13.12); gen_unicode.js schreibt dieselben für beide
 * Implementierungen */
#include "cres_unicode.h"

static int u_in(const uint32_t (*r)[2], int n, uint32_t c) {
    int lo = 0, hi = n - 1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (c < r[mid][0]) hi = mid - 1;
        else if (c > r[mid][1]) lo = mid + 1;
        else return 1;
    }
    return 0;
}

/* Abbildung (bis zu drei Zeichen); NULL, wenn das Zeichen bleibt */
static const uint32_t* u_map(const uint32_t (*m)[4], int n, uint32_t c) {
    int lo = 0, hi = n - 1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (c < m[mid][0]) hi = mid - 1;
        else if (c > m[mid][0]) lo = mid + 1;
        else return &m[mid][1];
    }
    return NULL;
}

static int u_is_whitespace(uint32_t c) { return u_in(u_space, U_SPACE_N, c); }
/* Dezimalziffern nach Unicode 16.0 (Kategorie Nd, R-13.12): Anfänge der Läufe von je zehn Ziffern */
static const uint32_t u_digit0[] = {
    0x30, 0x660, 0x6F0, 0x7C0, 0x966, 0x9E6, 0xA66, 0xAE6,
    0xB66, 0xBE6, 0xC66, 0xCE6, 0xD66, 0xDE6, 0xE50, 0xED0,
    0xF20, 0x1040, 0x1090, 0x17E0, 0x1810, 0x1946, 0x19D0, 0x1A80,
    0x1A90, 0x1B50, 0x1BB0, 0x1C40, 0x1C50, 0xA620, 0xA8D0, 0xA900,
    0xA9D0, 0xA9F0, 0xAA50, 0xABF0, 0xFF10, 0x104A0, 0x10D30, 0x10D40,
    0x11066, 0x110F0, 0x11136, 0x111D0, 0x112F0, 0x11450, 0x114D0, 0x11650,
    0x116C0, 0x116D0, 0x116DA, 0x11730, 0x118E0, 0x11950, 0x11BF0, 0x11C50,
    0x11D50, 0x11DA0, 0x11F50, 0x16130, 0x16A60, 0x16AC0, 0x16B50, 0x16D70,
    0x1CCF0, 0x1D7CE, 0x1D7D8, 0x1D7E2, 0x1D7EC, 0x1D7F6, 0x1E140, 0x1E2F0,
    0x1E4F0, 0x1E5F1, 0x1E950, 0x1FBF0,
};

static int u_is_digit(uint32_t c) {
    if (c < 0x80) return c >= '0' && c <= '9';
    for (size_t i = 0; i < sizeof(u_digit0) / sizeof(u_digit0[0]); i++) {
        if (c < u_digit0[i]) return 0;
        if (c < u_digit0[i] + 10) return 1;
    }
    return 0;
}

static int u_is_alpha(uint32_t c) { return u_in(u_alpha, U_ALPHA_N, c); }
static int u_is_upper(uint32_t c) { return u_in(u_upper, U_UPPER_N, c); }
static int u_is_lower(uint32_t c) { return u_in(u_lower, U_LOWER_N, c); }
static int u_is_cased(uint32_t c) { return u_in(u_cased, U_CASED_N, c); }
static int u_is_ignorable(uint32_t c) { return u_in(u_ignorable, U_IGNORABLE_N, c); }

/* Einfache Abbildungen je Zeichen (char.toUpper, char.toLower; R-13.12). Hat die volle mehrere
 * Zeichen (ß: SS), bleibt das Zeichen, wie es ist; nur griechische Buchstaben mit Iota darunter
 * haben daneben eine einfache, ihre Titelform. Klein ist nur die von İ mehrteilig, dort gilt ihr
 * erstes Zeichen. */
static uint32_t u_to_upper(uint32_t c) {
    const uint32_t* m = u_map(u_upmap, U_UPMAP_N, c);
    if (!m) return c;
    if (!m[1]) return m[0];
    if (c >= 0x1F80 && c <= 0x1FAF && !(c & 8)) return c + 8;
    return c == 0x1FB3 || c == 0x1FC3 || c == 0x1FF3 ? c + 9 : c;
}

static uint32_t u_to_lower(uint32_t c) {
    const uint32_t* m = u_map(u_lowmap, U_LOWMAP_N, c);
    return m ? m[0] : c;
}

/* ---------------------------------------------------------------- Zahlen als Text */

/* Gleitkomma lesen und ausgeben (R-4.11, R-13.11, R-13.15) rechnet hier genau, mit ganzen Zahlen:
 * strtod und printf runden je nach C-Bibliothek verschieden, kürzen lange Texte und hängen vom
 * Dezimalzeichen der Landeseinstellung ab. */

/* Natürliche Zahl, niedrigste Stelle zuerst, ohne führende Nullen (0: n == 0). Am größten wird
 * sie beim Lesen: 801 Ziffern oder 5^1131, dazu höchstens 95 Bit, also unter 90 Stellen. */
#define BIG_N 96

typedef struct Big {
    int n;
    uint32_t w[BIG_N];
} Big;

static int bit_len(uint64_t v) {
    int n = 0;
    for (int s = 32; s; s >>= 1)
        if (v >> s) { v >>= s; n += s; }
    return n + (int)v;
}

static int big_bits(const Big* b) { return b->n ? 32 * (b->n - 1) + bit_len(b->w[b->n - 1]) : 0; }

static void big_set(Big* b, uint64_t v) {
    b->n = v >> 32 ? 2 : v ? 1 : 0;
    b->w[0] = (uint32_t)v;
    b->w[1] = (uint32_t)(v >> 32);
}

/* b = b * f + add */
static void big_mul(Big* b, uint32_t f, uint32_t add) {
    uint64_t c = add;
    for (int i = 0; i < b->n; i++) {
        c += (uint64_t)b->w[i] * f;
        b->w[i] = (uint32_t)c;
        c >>= 32;
    }
    if (c) b->w[b->n++] = (uint32_t)c;
}

/* b = b * 5^k */
static void big_mul5(Big* b, int k) {
    static const uint32_t p5[] = { 1, 5, 25, 125, 625, 3125, 15625, 78125, 390625, 1953125, 9765625, 48828125, 244140625 };
    for (; k >= 13; k -= 13) big_mul(b, 1220703125u, 0);
    if (k) big_mul(b, p5[k], 0);
}

/* r = b * f */
static void big_times(Big* r, const Big* b, uint64_t f) {
    uint64_t lo = (uint32_t)f, hi = f >> 32, c = 0;
    for (int i = 0; i <= b->n; i++) {
        uint64_t x = i < b->n ? b->w[i] * lo : 0, y = i ? b->w[i - 1] * hi : 0;
        c += (uint32_t)x;
        c += (uint32_t)y;
        r->w[i] = (uint32_t)c;
        c = (c >> 32) + (x >> 32) + (y >> 32);
    }
    r->w[b->n + 1] = (uint32_t)c;
    r->n = b->n + 2;
    while (r->n && !r->w[r->n - 1]) r->n--;
}

static void big_shl(Big* b, int s) {
    int words = s / 32, bits = s % 32;
    if (!b->n || !s) return;
    b->w[b->n] = 0;
    for (int i = b->n; i >= 0; i--) {
        uint64_t v = (uint64_t)b->w[i] << 32 | (i ? b->w[i - 1] : 0);
        b->w[i + words] = (uint32_t)(v << bits >> 32);
    }
    memset(b->w, 0, sizeof(uint32_t) * (size_t)words);
    b->n += words;
    if (b->w[b->n]) b->n++;
}

/* b / 2^s, gerundet zur nächsten ganzen Zahl, im Gleichstand zur geraden */
static void big_shr(Big* b, int s) {
    int words = s / 32, bits = s % 32, up, rest = 0;
    if (!s) return;
    while (b->n <= words) b->w[b->n++] = 0;
    int at = (s - 1) / 32;
    uint32_t mid = 1u << ((s - 1) % 32);
    for (int i = 0; i < at; i++) rest |= b->w[i] != 0;
    rest |= (b->w[at] & (mid - 1)) != 0;
    up = (b->w[at] & mid) != 0;
    b->w[b->n] = 0;
    for (int i = words; i < b->n; i++)
        b->w[i - words] = (uint32_t)(((uint64_t)b->w[i + 1] << 32 | b->w[i]) >> bits);
    b->n -= words;
    if (up && (rest || (b->w[0] & 1))) big_mul(b, 1, 1);
    while (b->n && !b->w[b->n - 1]) b->n--;
}

/* a / b abgerundet für a < b * 2^64; *rest: Bleibt etwas übrig? (Knuth, Algorithmus D) Ändert
 * beide. */
static uint64_t big_div(Big* a, Big* b, int* rest) {
    int s = 32 - bit_len(b->w[b->n - 1]);
    if (b->n == 1) s += 32;
    big_shl(a, s);
    big_shl(b, s);
    int n = b->n;
    while (a->n < n + 2) a->w[a->n++] = 0;
    uint64_t q = 0, top = b->w[n - 1];
    for (int j = 1; j >= 0; j--) {
        uint32_t* u = a->w + j;
        uint64_t v = (uint64_t)u[n] << 32 | u[n - 1], h = v / top, r = v % top, c = 0;
        while (h >> 32 || h * b->w[n - 2] > (r << 32 | u[n - 2])) {
            h--;
            r += top;
            if (r >> 32) break;
        }
        for (int i = 0; i < n; i++) {
            c += h * b->w[i];
            uint32_t low = (uint32_t)c;
            c = (c >> 32) + (u[i] < low);
            u[i] -= low;
        }
        int less = u[n] < c;
        u[n] -= (uint32_t)c;
        if (less) {
            h--;
            c = 0;
            for (int i = 0; i < n; i++) {
                c += (uint64_t)u[i] + b->w[i];
                u[i] = (uint32_t)c;
                c >>= 32;
            }
            u[n] += (uint32_t)c;
        }
        q = q << 32 | h;
    }
    *rest = 0;
    for (int i = 0; i < n; i++) *rest |= a->w[i] != 0;
    return q;
}

/* x = *m * 2^*e für ein endliches x > 0; liefert den kleinsten Exponenten der Art */
static int float_parts(double x, int is32, uint64_t* m, int* e) {
    uint64_t bits;
    int prec = 52, emin = -1074;
    if (is32) {
        float f = (float)x;
        uint32_t b;
        memcpy(&b, &f, 4);
        bits = b;
        prec = 23;
        emin = -149;
    } else {
        memcpy(&bits, &x, 8);
    }
    int ex = (int)(bits >> prec);
    *m = bits & (((uint64_t)1 << prec) - 1);
    if (ex) *m |= (uint64_t)1 << prec;
    *e = emin + (ex ? ex - 1 : 0);
    return emin;
}

/* Kürzeste Ziffernfolge von x > 0, die sich wieder zu x liest; von gleich kurzen die nähere, im
 * Gleichstand die mit gerader letzter Ziffer (R-13.11). x ist etwa d.ddd * 10^*exp10.
 * Zu x liest sich alles zwischen den Mitten zu den Nachbarn, bei gerader Mantisse auch die Mitten
 * selbst. Gerechnet wird in Einheiten von 10^k mit x zwischen 10^17 und 10^19: 17 Ziffern reichen
 * immer, jeder kürzeste Text ist also ein Vielfaches von 10 Einheiten. */
static void shortest(double x, int is32, char* digits, int* exp10) {
    uint64_t m;
    int e;
    int emin = float_parts(x, is32, &m, &e);
    /* x = 4m * 2^(e-2); die Mitten liegen 2 daneben, unter einer Zweierpotenz nur 1 */
    int below = (m & (m - 1)) == 0 && m >> (is32 ? 23 : 52) && e > emin ? 1 : 2;
    /* log10(x) abgerundet oder eins weniger; 1292913986 = log10(2) * 2^32 */
    int64_t lg = (int64_t)(bit_len(m) + e - 1) * 1292913986;
    int k = (int)((lg < 0 ? lg - 0xffffffffLL : lg) / 0x100000000LL) - 17;
    Big num, den;
    big_set(&num, 1);
    big_set(&den, 1);
    big_mul5(k < 0 ? &num : &den, k < 0 ? -k : k);
    if (e - 2 >= k) big_shl(&num, e - 2 - k);
    else big_shl(&den, k - (e - 2));
    uint64_t c[3] = { 4 * m - (uint64_t)below, 4 * m, 4 * m + 2 };
    int rest[3];
    for (int i = 0; i < 3; i++) {
        Big a, b;
        big_times(&a, &num, c[i]);
        b.n = den.n;
        memcpy(b.w, den.w, sizeof(uint32_t) * (size_t)den.n);
        c[i] = big_div(&a, &b, &rest[i]);
    }
    /* alle Vielfachen im Bereich: from bis to */
    int even = (m & 1) == 0;
    uint64_t from = c[0] + (rest[0] || !even), to = c[2] - (!rest[2] && !even);
    /* die größte Zehnerpotenz, von der eines ein Vielfaches ist */
    uint64_t unit = 1;
    int zeros = 0;
    while (to / 10 / unit * unit * 10 >= from) { unit *= 10; zeros++; }
    /* deren Vielfache neben x; liegen beide im Bereich, gilt das nähere (unit ist gerade) */
    uint64_t v = c[1] / unit, over = c[1] % unit;
    int up = to / unit > v;
    if (up && v * unit >= from) up = over > unit - over || (over == unit - over && (rest[1] || (v & 1)));
    int n = snprintf(digits, 32, "%llu", (unsigned long long)(v + (uint64_t)up));
    *exp10 = n - 1 + zeros + k;
}

/* (q + rest) * 2^e mit 0 <= rest < 1, genau auf f64 oder f32 gerundet, im Gleichstand zur geraden
 * Mantisse (R-4.11). Ein Rest ist nur erlaubt, wenn q mehr Bit hat, als die Mantisse fasst. */
static double float_round(uint64_t q, int rest, int64_t e, int single) {
    int64_t drop = bit_len(q) - (single ? 24 : 53), emin = single ? -149 : -1074;
    if (e + drop < emin) drop = emin - e;
    if (drop > 64) return 0;
    if (drop > 0) {
        uint64_t mid = (uint64_t)1 << (drop - 1), low = q & (mid | (mid - 1));
        q = drop == 64 ? 0 : q >> drop;
        q += low > mid || (low == mid && (rest || (q & 1)));
        e += drop;
    }
    if (bit_len(q) + e > (single ? 128 : 1024)) return HUGE_VAL;
    return q ? ldexp((double)q, (int)e) : 0;
}

/* Liest Ziffern[.Ziffern[e[+-]Ziffern]] oder 0x und Hexziffern (R-13.11; _ zählt nicht) und rundet
 * genau auf den Zieltyp (R-4.11); Unendlich, wenn der Wert dort nicht endlich ist */
static double float_read(const char* s, int single) {
    uint64_t q = 0;
    int rest = 0;
    int64_t e = 0;
    if (s[0] == '0' && s[1] == 'x') {
        for (s += 2; *s; s++) {
            if (*s == '_') continue;
            if (q >> 60) {
                rest |= *s != '0';
                e += 4;
            } else {
                q = q << 4 | (uint64_t)(*s <= '9' ? *s - '0' : (*s | 32) - 'a' + 10);
            }
        }
        return float_round(q, rest, e, single);
    }
    /* Wert = n * 10^e mit nd Ziffern, bis zu 19 davon in q. Die Mitte zwischen zwei Werten hat
     * höchstens 767 Ziffern; ab der 801. zählt daher nur noch, ob eine von 0 verschieden ist. */
    Big n;
    int nd = 0, point = 0;
    for (; *s && *s != 'e' && *s != 'E'; s++) {
        if (*s == '.') { point = 1; continue; }
        if (*s == '_') continue;
        uint32_t d = (uint32_t)(*s - '0');
        if (nd == 800) {
            rest |= d != 0;
            e += !point;
            continue;
        }
        if (nd || d) nd++;
        if (nd <= 19) {
            q = q * 10 + d;
        } else {
            if (nd == 20) big_set(&n, q);
            big_mul(&n, 10, d);
        }
        e -= point;
    }
    if (!nd) return 0;
    if (nd <= 19) big_set(&n, q);
    if (rest) {
        big_mul(&n, 10, 1);
        nd++;
        e--;
    }
    if (*s) {
        int neg = *++s == '-';
        int64_t x = 0;
        for (s += *s == '-' || *s == '+'; *s; s++)
            if (*s != '_' && !(x >> 50)) x = x * 10 + (*s - '0');
        e += neg ? -x : x;
    }
    /* 10^(nd+e-1) <= Wert < 10^(nd+e) */
    if (nd + e > 310) return HUGE_VAL;
    if (nd + e < -330) return 0;
#if !defined(FLT_EVAL_METHOD) || FLT_EVAL_METHOD == 0
    if (nd <= 15 && e >= -22 && e <= 22) {
        /* zwei genaue f64, also nur eine Rundung; für f32 ist die zweite unschädlich, außer das
         * Ergebnis liegt auf einer Mitte zwischen zwei f32 */
        static const double p10[] = { 1e0, 1e1, 1e2, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9, 1e10, 1e11, 1e12, 1e13, 1e14, 1e15, 1e16, 1e17, 1e18, 1e19, 1e20, 1e21, 1e22 };
        double x = e < 0 ? (double)q / p10[-e] : (double)q * p10[e];
        uint64_t bits;
        memcpy(&bits, &x, 8);
        if (!single) return x;
        if (x >= FLT_MIN && x <= FLT_MAX && (bits & 0x1fffffff) != 0x10000000) return (float)x;
    }
#endif
    Big d;
    big_set(&d, 1);
    big_mul5(e < 0 ? &d : &n, (int)(e < 0 ? -e : e));
    /* so verschoben, dass der Quotient 62 oder 63 Bit hat */
    int sh = 62 - big_bits(&n) + big_bits(&d);
    if (sh >= 0) big_shl(&n, sh);
    else big_shl(&d, -sh);
    q = big_div(&n, &d, &rest);
    return float_round(q, rest, e - sh, single);
}

/* Text mit n-mal dem Zeichen c */
static void buf_fill(Buf* b, char c, int64_t n) {
    if (n <= 0) return;
    buf_need(b, n);
    memset(b->p + b->n, c, (size_t)n);
    b->n += n;
    b->p[b->n] = 0;
}

static void float_text(Buf* b, double x, int is32) {
    if (x != x) { buf_str(b, "NaN"); return; }
    if (x == HUGE_VAL || x == -HUGE_VAL) { buf_str(b, x > 0 ? "Infinity" : "-Infinity"); return; }
    if (x == 0) { buf_str(b, signbit(x) ? "-0" : "0"); return; }
    if (x < 0) { buf_str(b, "-"); x = -x; }
    char d[32];
    int e;
    shortest(x, is32, d, &e);
    int n = (int)strlen(d);
    /* Wert = 0.d * 10^(e+1) */
    int point = e + 1;
    if (point <= 0) {
        buf_str(b, "0.");
        buf_fill(b, '0', -point);
        buf_str(b, d);
    } else if (point >= n) {
        buf_str(b, d);
        buf_fill(b, '0', point - n);
    } else {
        buf_add(b, d, point);
        buf_str(b, ".");
        buf_str(b, d + point);
    }
}

/* x mit d >= 0 Nachkommastellen, genau gerundet, im Gleichstand zur geraden Ziffer (R-13.15) */
static void fixed_text(Buf* b, double x, int64_t d) {
    if (x != x || x == HUGE_VAL || x == -HUGE_VAL) { float_text(b, x, 0); return; }
    if (signbit(x)) { buf_str(b, "-"); x = -x; }
    uint64_t m = 0;
    int e = 0;
    if (x > 0) float_parts(x, 0, &m, &e);
    /* v = x * 10^places; hinter der -e-ten Stelle kommen nur noch Nullen */
    int places = (int)(e >= 0 ? 0 : d < -e ? d : -e);
    Big v;
    big_set(&v, m);
    big_mul5(&v, places);
    if (e + places >= 0) big_shl(&v, e + places);
    else big_shr(&v, -(e + places));
    char t[BIG_N * 10 + 1100];
    int at = (int)sizeof t, from = at - places - 1;
    while (v.n || at > from) {
        uint64_t r = 0;
        for (int i = v.n - 1; i >= 0; i--) {
            r = r << 32 | v.w[i];
            v.w[i] = (uint32_t)(r / 1000000000);
            r %= 1000000000;
        }
        while (v.n && !v.w[v.n - 1]) v.n--;
        for (int i = 0; i < 9; i++) {
            if (!v.n && !r && at <= from) break;
            t[--at] = (char)('0' + r % 10);
            r /= 10;
        }
    }
    int whole = (int)sizeof t - places - at;
    buf_add(b, t + at, whole);
    if (d > 0) buf_str(b, ".");
    buf_add(b, t + at + whole, places);
    buf_fill(b, '0', d - places);
}

static void int_text(Buf* b, rv v) {
    char t[64];
    w_text(w_of(v), t);
    buf_str(b, t);
}

static void text_of(Buf* b, rv v) {
    switch (v.tag) {
    case RT_BOOL: buf_str(b, v.v.i ? "true" : "false"); break;
    case RT_CHAR: { char t[4]; int n = utf8_enc((uint32_t)v.v.u, t); buf_add(b, t, n); break; }
    case RT_BYTE: buf_fmt(b, "%u", (unsigned)v.v.u); break;
    case RT_F32: float_text(b, (double)v.v.f32, 1); break;
    case RT_F64: float_text(b, v.v.f, 0); break;
    case RT_STR: { RStr* s = rt_s(v); buf_add(b, s->data, s->len); break; }
    case RT_NULL: buf_str(b, "null"); break;
    default:
        if (rt_is_int_tag(v.tag)) int_text(b, v);
        break;
    }
}

rv rt_text(rv v) {
    if (v.tag == RT_STR) {
        RStr* s = rt_s(v);
        rt_str_ref(s);
        return rv_str(s, F_OWN);
    }
    Buf b = { 0 };
    text_of(&b, v);
    return buf_take(&b);
}

/* ================================================================ Besitz */

static int destruct(RObj* o);

/* Felder im selben Block wie das Objekt (M7, rt_obj_new) */
static int slots_inline(RObj* o) { return o->slots == (rv*)(o + 1); }

/* M48: Anfang des Blocks eines Objekts (vor dem Kopf liegen die rohen Felder seiner Klasse) */
static void* obj_block(RObj* o) { return (char*)o - (o->cls ? 8 * (size_t)o->cls->nraw : 0); }

static void obj_free(RObj* o) {
    if (rt_nofree) return;
    if (!slots_inline(o)) xfree(o->slots);
    o->slots = NULL;
    o->len = o->cap = 0;
    if (o->native) {
        xfree(o->native);
        o->native = NULL;
    }
    if (o->weak == 0) xfree(obj_block(o));
    else o->freed = 1;
}

/* R-9.14: Scheitert die Freigabe eines Teils, enden die übrigen trotzdem; einen zweiten Fehler
 * erlebt das Programm nicht (fatal_v). */
static int drop_agg(RAgg* a, uint8_t tag) {
    (void)tag;
    if (RT_RC_DEC(&a->rc) > 0) return ST_OK;
    int st = ST_OK;
    for (int i = a->n - 1; i >= 0; i--) st |= rt_drop(a->items[i]);
    if (!rt_nofree) xfree(a);
    return st;
}

int rt_drop_slow(rv v) {
    switch (v.tag) {
    case RT_OBJ: {
        RObj* o = (RObj*)v.v.p;
        if (v.form == F_OWN) return destruct(o);
        if (v.form == F_SHARED) {
            if (o->rc > 0) o->rc--;
            if (o->rc == 0) return destruct(o);
            return ST_OK;
        }
        if (v.form == F_WEAK) {
            if (o->weak > 0) o->weak--;
            if (o->weak == 0 && o->freed && !rt_nofree) xfree(obj_block(o));
        }
        return ST_OK;
    }
    case RT_STR:
        if (v.form == F_OWN) {
            RStr* s = (RStr*)v.v.p;
            if (RT_LD64(&s->rc) > 0 && RT_RC_DEC(&s->rc) == 0 && !rt_nofree) xfree(s);
        }
        return ST_OK;
    case RT_TUP:
        if (v.form == F_OWN) return drop_agg(RT_TUP_AGG(v.v.p), v.tag);
        return ST_OK;
    case RT_ENUMD:
        if (v.form == F_OWN) return drop_agg((RAgg*)v.v.p, v.tag);
        return ST_OK;
    case RT_FUNC:
        if (v.form == F_OWN) {
            RFun* f = (RFun*)v.v.p;
            if (RT_RC_DEC(&f->rc) > 0) return ST_OK;
            int st = ST_OK;
            if (f->own) {
                for (int i = f->n - 1; i >= 0; i--) {
                    rv x = f->vals[i];
                    f->vals[i] = rv_moved();
                    st |= rt_drop(x);
                }
            }
            if (!rt_nofree) {
                xfree(f->cells);
                xfree(f->vals);
                xfree(f);
            }
            return st;
        }
        return ST_OK;
    default:
        return ST_OK;
    }
}

/* ---------------------------------------------------------------- Zwischenwerte */

static RT_TLS rv* temps = NULL;
RT_TLS int64_t rt_ntemps = 0;
#define ntemps rt_ntemps
static RT_TLS int64_t captemps = 0;

rv rt_temp_push(rv v) {
    if (ntemps == captemps) {
        captemps = captemps ? captemps * 2 : 256;
        temps = (rv*)xrealloc(temps, sizeof(rv) * (size_t)captemps);
    }
    temps[ntemps++] = v;
    return rv_view(v);
}

int rt_trelease_slow(int64_t mark, int st) {
    while (ntemps > mark) {
        rv t = temps[--ntemps];
        st = rt_combine(st, rt_drop(t));
    }
    return st;
}

int rt_trelease_ret_slow(int64_t mark, int st, rv* ret) {
    while (ntemps > mark) {
        rv t = temps[--ntemps];
        st = rt_combine_ret(st, rt_drop(t), ret);
    }
    return st;
}

void rt_tdiscard(int64_t mark) {
    if (ntemps > mark) ntemps = mark;
}

int rt_scope_drop_slow(int st, rv* vars, int n) {
    for (int i = n - 1; i >= 0; i--) {
        rv x = vars[i];
        vars[i] = rv_moved();
        st = rt_combine(st, rt_drop(x));
    }
    return st;
}

/* ---------------------------------------------------------------- Kopie und Übergabe */

static RAgg* agg_new(int n) {
    RAgg* a = (RAgg*)xmalloc(sizeof(RAgg) + sizeof(rv) * (size_t)n);
    a->rc = 1;
    a->def = 0;
    a->idx = 0;
    a->n = n;
    return a;
}

/* M50: ein eigener Tupelwert zu einem Kopf; er zeigt auf die Elemente */
static rv tup_of(RAgg* a) {
    rv r = rv_make(RT_TUP);
    r.v.p = a->items;
    r.x = a->n;
    return r;
}

rv rt_promote_slow(rv v) {
    switch (v.tag) {
    case RT_OBJ: {
        RObj* o = (RObj*)v.v.p;
        if (v.form == F_BORROW && o->rc > 0) {
            o->rc++;
            v.form = F_SHARED;
        } else if (v.form == F_WEAKB) {
            o->weak++;
            v.form = F_WEAK;
        }
        return v;
    }
    case RT_STR:
        if (v.form == F_BORROW) {
            rt_str_ref((RStr*)v.v.p);
            v.form = F_OWN;
        }
        return v;
    case RT_TUP:
        if (v.form == F_BORROW) {
            int32_t k = rt_tup_n(v);
            RAgg* n = agg_new(k);
            for (int i = 0; i < k; i++) n->items[i] = rt_promote(rt_tup_item(v, i));
            return tup_of(n);
        }
        return v;
    default:
        return v;
    }
}

rv rt_own_copy(rv v) {
    switch (v.tag) {
    case RT_OBJ: {
        RObj* o = (RObj*)v.v.p;
        if ((v.form == F_BORROW && o->rc > 0) || v.form == F_SHARED) {
            o->rc++;
            v.form = F_SHARED;
        } else if (v.form == F_WEAK || v.form == F_WEAKB) {
            o->weak++;
            v.form = F_WEAK;
        }
        return v;
    }
    case RT_STR:
        return rt_promote(v);
    case RT_TUP: {
        rv* it = rt_tup_items(v);
        int32_t k = rt_tup_n(v);
        RAgg* n = agg_new(k);
        for (int i = 0; i < k; i++) n->items[i] = rt_own_copy(v.form == F_BORROW ? rt_tup_item(v, i) : it[i]);
        return tup_of(n);
    }
    case RT_FUNC: {
        RFun* f = (RFun*)v.v.p;
        RT_RC_INC(&f->rc);
        v.form = F_OWN;
        return v;
    }
    case RT_ENUMD: {
        RAgg* a = (RAgg*)v.v.p;
        RT_RC_INC(&a->rc);
        v.form = F_OWN;
        return v;
    }
    default:
        return v;
    }
}

int rt_plain(rv v) {
    switch (v.tag) {
    case RT_OBJ: case RT_FUNC: case RT_MOVED: case RT_UNINIT: return 0;
    case RT_ENUM: return rt_enums[v.x]->plain;
    case RT_ENUMD: return rt_enums[((RAgg*)v.v.p)->def]->plain;
    case RT_TUP: {
        for (int i = 0; i < rt_tup_n(v); i++)
            if (!rt_plain(rt_tup_item(v, i))) return 0;
        return 1;
    }
    default: return 1;
    }
}

/* gemeinsam genutzte Kopie eines unveränderlichen Werts (Enum mit Daten). M54: Ein Tupel ist
 * veränderbar (R-4.49) und wird kopiert; ein eigenes Tupel hat nie mehr als einen Halter. Die
 * Kopie entsteht über eine Sicht, damit jedes Element einen eigenen Verweis bekommt (rt_own_copy
 * übernimmt die Elemente eines eigenen Tupels, ein String würde sonst zweimal freigegeben: t = t;) */
static rv share(rv v) {
    if (v.tag == RT_TUP) return rt_own_copy(rv_view(v));
    if (v.tag == RT_ENUMD) {
        if (v.form == F_BORROW) return rt_own_copy(v);
        RT_RC_INC(&((RAgg*)v.v.p)->rc);
        v.form = F_OWN;
        return v;
    }
    if (v.tag == RT_STR) return rt_promote(rv_view(v));
    return v;
}

rv rt_transfer_var_slow(rv* cell) {
    rv cur = *cell;
    switch (cur.tag) {
    case RT_OBJ: {
        RObj* o = (RObj*)cur.v.p;
        if ((cur.form == F_SHARED || cur.form == F_BORROW) && o->rc > 0) {
            o->rc++;
            cur.form = F_SHARED;
            return cur;
        }
        if (cur.form == F_OWN) {
            *cell = rv_moved();
            return cur;
        }
        if (cur.form == F_WEAK || cur.form == F_WEAKB) {
            o->weak++;
            cur.form = F_WEAK;
        }
        return cur;
    }
    case RT_TUP: case RT_ENUM: case RT_ENUMD:
        if (rt_plain(cur)) return share(cur);
        if (cur.form == F_BORROW) return cur;
        *cell = rv_moved();
        return cur;
    case RT_FUNC: {
        RFun* f = (RFun*)cur.v.p;
        if (f->own && cur.form == F_OWN) {
            *cell = rv_moved();
            return cur;
        }
        return rt_own_copy(cur);
    }
    case RT_STR:
        return share(cur);
    default:
        return cur;
    }
}

/* M63: siehe rt_copy_var. Die Kopie entsteht über eine Sicht, damit jedes Element einen eigenen
 * Verweis bekommt (wie share). */
rv rt_copy_var_slow(rv* cell) {
    rv cur = *cell;
    switch (cur.tag) {
    case RT_OBJ: case RT_STR: case RT_TUP: case RT_ENUMD: case RT_FUNC:
        return rt_own_copy(rv_view(cur));
    default:
        return cur;
    }
}

/* M63: die Klasse der Zelle. Sie ist keine Klasse des Programms: keine Nummer einer Definition,
 * kein Destruktor, keine Methoden; ein Feld, das mit der Zelle freigegeben wird. */
const RClass rt_cell_class = { -3, "shared", "shared", NULL, 1, 0, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0, NULL, NULL, NULL, 0, 0, 1 };

static rv cell_new(rv v) {
    RObj* o = rt_obj_new(&rt_cell_class, NULL, 0);
    o->slots[0] = v;
    o->rc = 1;
    return rv_obj(o, F_SHARED);
}

rv rt_to_cell(rv v) {
    if (v.tag == RT_NULL) return v;
    if (v.tag == RT_OBJ) return rt_to_shared(v);
    if (v.tag == RT_TUP || v.tag == RT_FUNC || v.tag == RT_ENUMD || v.tag == RT_ENUM) return cell_new(rt_promote(v));
    return v;
}

/* kopierbar nach dem Wert, wenn der Typ nicht ankommt: Ein geteiltes oder schwaches Objekt ist es,
 * ein eigenes nicht; null gilt als kopierbar (der Typ wüsste es besser) */
static int value_cp(rv v) {
    switch (v.tag) {
    case RT_OBJ: return v.form != F_OWN && !(v.form == F_BORROW && ((RObj*)v.v.p)->rc == 0);
    case RT_FUNC: case RT_MOVED: case RT_UNINIT: return 0;
    case RT_ENUM: return rt_enums[v.x]->plain;
    case RT_ENUMD: return 0;
    case RT_TUP:
        for (int i = 0; i < rt_tup_n(v); i++)
            if (!value_cp(rt_tup_item(v, i))) return 0;
        return 1;
    default: return 1;
    }
}

rv rt_to_shared_c(rv v, int cp) {
    switch (v.tag) {
    case RT_OBJ: return rt_to_shared(v);
    case RT_FUNC: case RT_ENUMD: return cell_new(rt_promote(v));
    case RT_ENUM: return rt_enums[v.x]->plain ? v : cell_new(v);
    case RT_TUP:
        if (cp < 0) cp = value_cp(v);
        return cp ? v : cell_new(rt_promote(v));
    default: return v;
    }
}

int rt_ty_cp(const RTy* t) {
    if (!t) return -1;
    switch (t->kind) {
    /* unter shared oder weak ist jeder Typ kopierbar */
    case RTK_PRIM: case RTK_SHARED: case RTK_WEAK: return 1;
    case RTK_NULLABLE: return rt_ty_cp(t->args[0]);
    case RTK_TUPLE:
        for (int i = 0; i < t->n; i++) {
            int c = rt_ty_cp(t->args[i]);
            if (c <= 0) return c;
        }
        return 1;
    case RTK_NAMED: return t->def >= 0 && t->def < rt_def_count && rt_enums[t->def] ? rt_enums[t->def]->plain : 0;
    default: return 0;
    }
}

int rt_to_weak(rv* v) {
    /* M63 (F-23): Über weak T mit einem kopierbaren Typargument hält der Verweis eine Kopie; ein
     * Wert, der kein Objekt ist, bleibt, wie er ist, und lock() liefert ihn */
    if (v->tag == RT_OBJ && (v->form == F_SHARED || v->form == F_BORROW)) {
        RObj* o = (RObj*)v->v.p;
        rv old = *v;
        o->weak++;
        v->form = F_WEAK;
        if (old.form == F_SHARED) {
            int st = rt_drop(old);
            /* der neue Verweis ist noch bei niemandem angekommen (R-9.11) */
            if (st) {
                rv w = *v;
                *v = rv_null();
                st = rt_combine(st, rt_drop(w));
            }
            return st;
        }
    }
    return ST_OK;
}

static int int_result(rv* out, W v, uint8_t p) {
    if (w_fits(v, p) || rt_release) {
        *out = make_int_w(v, p);
        return ST_OK;
    }
    char t[64];
    w_text(v, t);
    return rt_fatal("OverflowError", "Overflow: %s is outside the range of %s", t, prim_name(p));
}

int rt_int_result_i64(rv* out, int64_t v, uint8_t tag) { return int_result(out, w_from_i(v), tag); }

int rt_convert_exact(rv* v, uint8_t p) {
    if (rt_is_int_tag(p)) {
        if (rt_is_int_tag(v->tag)) return int_result(v, w_of(*v), p);
        return ST_OK;
    }
    if (p == RT_F32 || p == RT_F64) *v = rt_num_to(*v, p);
    return ST_OK;
}

/* ================================================================ Objekte */

RObj* rt_obj_new(const RClass* c, const RTy** targs, int32_t ntargs) {
    RObj* o;
    /* M7: Objekt und Felder in einem Block. Map, Set und Leser hängen Einträge an (rt_vec_push);
     * vec_reserve zieht dann in einen eigenen Block um, obj_free und clear achten darauf. */
    /* M48: rohe Felder (je 8 Byte, mit 0 belegt) liegen vor dem Kopf */
    size_t pre = 8 * (size_t)c->nraw;
    char* blk = (char*)xmalloc(pre + sizeof(RObj) + sizeof(rv) * (size_t)c->nfields);
    o = (RObj*)(blk + pre);
    memset(o, 0, sizeof *o);
    for (int32_t i = 0; i < c->nraw; i++) FI(o, i) = 0;
    o->slots = (rv*)(o + 1);
    o->cls = c;
    o->alive = 1;
    o->len = o->cap = c->nfields;
    for (int i = 0; i < c->nfields; i++) o->slots[i] = rv_uninit();
    o->targs = targs;
    o->ntargs = ntargs;
    return o;
}

void rt_obj_fail(RObj* o) {
    o->alive = 0;
    /* M52: Die Felder hat der Konstruktor schon freigegeben; der Block blieb bisher liegen. */
    obj_free(o);
}

/* Breite eines Elements in Bytes (M33: kompakte Vektoren in der Breite ihrer Art) */
static size_t vec_esize(const RObj* o) {
    if (o->ek == RT_TUP) return (size_t)o->tstep;
    return o->ek ? (size_t)rt_ek_width(o->ek) : sizeof(rv);
}

RObj* rt_vec_new_k(int64_t cap, uint8_t ek) {
    RObj* o = (RObj*)xmalloc(sizeof(RObj));
    memset(o, 0, sizeof *o);
    o->alive = 1;
    o->ek = (ek >= RT_BOOL && ek <= RT_F64) ? ek : 0;
    /* M7: ein leerer Vektor (etwa aus []) bekommt Platz erst beim ersten Element */
    if (cap > 0) {
        o->cap = cap < 4 ? 4 : cap;
        o->slots = (rv*)xmalloc(vec_esize(o) * (size_t)o->cap);
    }
    return o;
}

RObj* rt_vec_new(int64_t cap) { return rt_vec_new_k(cap, 0); }

/* M51: Element i eines Tupelwerts mit Gestalt (Sicht auf rohe Plätze); ein rohes Element als
 * Grundwert seiner Art */
rv rt_tup_item_s(rv t, int i) {
    uint32_t code = (uint32_t)t.y;
    char* p = (char*)t.v.p + rt_shp_off(code, i);
    int k = RT_SHP_K(code, i);
    if (!k) return rv_view(*(rv*)p);
    rv r = rv_mk(*(int64_t*)p, 0, (uint8_t)(k + 3), F_OWN);
    return r;
}

static int is_num_tag(uint8_t t);

/* M54: Ort von Element k eines Tupels mit Gestalt (siehe rt_tup_slot) */
rv* rt_tup_slot_s(rv* t, int k, rv* cell, int64_t* raw, int64_t* rk) {
    *raw = 0;
    *rk = 0;
    t = rt_open_slot(t);
    if (t->tag != RT_TUP || k < 0 || k >= t->x) {
        fprintf(stderr, "Internal error: element %d of a value of kind %d is not a place\n", k, (int)t->tag);
        abort();
    }
    uint32_t code = (uint32_t)t->y;
    char* p = (char*)t->v.p + rt_shp_off(code, k);
    int kind = RT_SHP_K(code, k);
    if (!kind) return (rv*)p;
    *cell = rv_mk(*(int64_t*)p, 0, (uint8_t)(kind + 3), F_OWN);
    *raw = (int64_t)(intptr_t)p;
    *rk = kind + 3;
    return cell;
}

rv rt_tup_place(rv t, int k, int dyn) {
    t = rt_open(t);
    if (t.tag != RT_TUP || k < 0 || k >= t.x) {
        fprintf(stderr, "Internal error: element %d of a value of kind %d is not a place\n", k, (int)t.tag);
        abort();
    }
    uint32_t code = (uint32_t)t.y;
    char* p = (char*)t.v.p + (code ? rt_shp_off(code, k) : k * (int)sizeof(rv));
    int kind = code ? RT_SHP_K(code, k) : 0;
    if (kind) return rt_place_raw(p, (uint8_t)(kind + 3));
    return dyn ? rt_place_dyn((rv*)p) : rt_place_ptr((rv*)p);
}

rv rt_tup_peek_s(rv t, int i) {
    uint32_t code = (uint32_t)t.y;
    char* p = (char*)t.v.p + rt_shp_off(code, i);
    int k = RT_SHP_K(code, i);
    if (!k) return *(rv*)p;
    return rv_mk(*(int64_t*)p, 0, (uint8_t)(k + 3), F_OWN);
}

/* M51: Element i eines Tupelwerts zum Lesen, wenn *off der Versatz des Elements in der Gestalt
 * von t ist; *off rückt zum nächsten Element (Schleifen über alle Elemente) */
static inline rv tup_peek_next(rv t, int i, int* off) {
    if (!t.y) return ((rv*)t.v.p)[i];
    int k = RT_SHP_K((uint32_t)t.y, i);
    const char* p = (const char*)t.v.p + *off;
    *off += k ? 8 : (int)sizeof(rv);
    if (!k) return *(const rv*)p;
    return rv_mk(*(const int64_t*)p, 0, (uint8_t)(k + 3), F_OWN);
}

#ifdef CRES_NATCHECK
char* rt_tupp_check(rv t, int k, int off) {
    if (t.tag != RT_TUP || k < 0 || k >= t.x || (t.y && rt_shp_off((uint32_t)t.y, k) != off)) {
        fprintf(stderr, "CRES_NATCHECK: element %d of a tuple (kind %d, shape %u) expected at %d\n", k, (int)t.tag, (unsigned)t.y, off);
        abort();
    }
    return (char*)t.v.p + (t.y ? off : k * (int)sizeof(rv));
}
#endif

/* M51 (CRES_NATCHECK): Der Generator erwartet Element k eines Vektors aus Tupeln am Versatz off
 * seiner statischen Gestalt; ein Vektor mit Gestalt muss dieselbe haben. */
void rn_check_shape(const RObj* o, int k, int off) {
    if (o->ek != RT_TUP || !o->tsc || rt_shp_off(o->tsc, k) == off) return;
    fprintf(stderr, "CRES_NATCHECK: element %d of a tuple of shape %u expected at %d\n", k, (unsigned)o->tsc, off);
    abort();
}

/* M51: Bits eines Grundwerts für einen rohen Platz der Art k */
int64_t rt_raw_bits(rv x, uint8_t k) {
    if (x.tag == k) return x.v.i;
    if (is_num_tag(x.tag) && is_num_tag(k)) return rt_conv_num(x, k).v.i;
#ifdef CRES_NATCHECK
    fprintf(stderr, "CRES_NATCHECK: value of kind %d in a raw slot of kind %d\n", (int)x.tag, (int)k);
    abort();
#endif
    return x.v.i;
}

/* M50: ein Vektor aus Tupeln mit je n Elementen, die Elemente hintereinander in den Plätzen;
 * M51: nach der Gestalt code (0: alle Plätze rv) */
static RObj* vec_new_t(int64_t cap, int n, uint32_t code) {
    RObj* o = rt_vec_new_k(0, 0);
    if (n < 1 || n > 255) return o;
    o->ek = RT_TUP;
    o->tn = (uint8_t)n;
    o->tsc = n <= 8 ? code : 0;
    o->tstep = (uint16_t)rt_shp_size(o->tsc, n);
    if (cap > 0) {
        o->cap = cap < 4 ? 4 : cap;
        o->slots = (rv*)xmalloc(vec_esize(o) * (size_t)o->cap);
    }
    return o;
}

/* M50: das Tupel x in die n Plätze ab dst, ohne deren alten Inhalt freizugeben. Ein eigenes
 * Tupel gibt seine Elemente ab (allein gehalten) oder teilt sie, eine Sicht wird kopiert.
 * M51: Plätze nach der Gestalt code; ein roher Platz bekommt die Bits des Grundwerts. */
static void tup_store(char* dst, int n, uint32_t code, rv x) {
    rv* it = rt_tup_items(x);
    if (x.form != F_OWN) {
        for (int i = 0; i < n; i++) {
            rv e = rt_tup_item(x, i);
            int k = RT_SHP_K(code, i);
            char* p = dst + rt_shp_off(code, i);
            if (k) *(int64_t*)p = rt_raw_bits(e, (uint8_t)(k + 3));
            else *(rv*)p = rt_own_copy(e);
        }
        return;
    }
    RAgg* a = RT_TUP_AGG(it);
    if (a->rc == 1) {
        if (!code) {
            memcpy(dst, it, sizeof(rv) * (size_t)n);
        } else {
            /* Grundwerte besitzen nichts: die Bits gehen in den rohen Platz */
            for (int i = 0; i < n; i++) {
                int k = RT_SHP_K(code, i);
                char* p = dst + rt_shp_off(code, i);
                if (k) *(int64_t*)p = rt_raw_bits(it[i], (uint8_t)(k + 3));
                else *(rv*)p = it[i];
            }
        }
        if (!rt_nofree) xfree(a);
        return;
    }
    for (int i = 0; i < n; i++) {
        int k = RT_SHP_K(code, i);
        char* p = dst + rt_shp_off(code, i);
        if (k) *(int64_t*)p = rt_raw_bits(it[i], (uint8_t)(k + 3));
        else *(rv*)p = share(it[i]);
    }
    if (RT_RC_DEC(&a->rc) == 0) {
        for (int i = a->n - 1; i >= 0; i--) rt_drop(a->items[i]);
        if (!rt_nofree) xfree(a);
    }
}

/* M50: die n Plätze ab src als eigenes Tupel; die Elemente gehen über. M51: rohe Plätze
 * werden zu Grundwerten. */
static rv tup_take(const char* src, int n, uint32_t code) {
    RAgg* a = agg_new(n);
    if (!code) {
        memcpy(a->items, src, sizeof(rv) * (size_t)n);
    } else {
        for (int i = 0; i < n; i++) {
            int k = RT_SHP_K(code, i);
            const char* p = src + rt_shp_off(code, i);
            a->items[i] = k ? rv_mk(*(const int64_t*)p, 0, (uint8_t)(k + 3), F_OWN) : *(const rv*)p;
        }
    }
    return tup_of(a);
}

/* M50: die Elemente der n Plätze ab p freigeben, wie drop_agg von hinten; M51: rohe Plätze
 * besitzen nichts */
static int tup_drop_at(char* p, int n, uint32_t code) {
    int st = ST_OK;
    for (int i = n - 1; i >= 0; i--) {
        if (RT_SHP_K(code, i)) continue;
        int d = rt_drop(*(rv*)(p + rt_shp_off(code, i)));
        if (d && !st) st = d;
    }
    return st;
}

/* Element i eines Vektors gleich welcher Art als eigener Wert; der Platz gilt danach als leer */
static rv vec_take_at(RObj* o, int64_t i) {
    if (o->ek == RT_TUP) return tup_take(rt_tup_blk(o, i), o->tn, o->tsc);
    if (o->ek) return rt_ek_load(o, i);
    return o->slots[i];
}

/* zwei Elemente eines Vektors gleich welcher Art tauschen */
static void vec_swap_at(RObj* o, int64_t i, int64_t j) {
    if (o->ek == RT_TUP) {
        /* M51: die Plätze eines Tupels sind ein Vielfaches von 8 Byte */
        int64_t* a = (int64_t*)rt_tup_blk(o, i);
        int64_t* b = (int64_t*)rt_tup_blk(o, j);
        for (int k = 0; k < o->tstep / 8; k++) {
            int64_t t = a[k];
            a[k] = b[k];
            b[k] = t;
        }
    } else if (o->ek) {
        int64_t a = rt_ek_geti(o->slots, o->ek, i);
        rt_ek_seti(o->slots, o->ek, i, rt_ek_geti(o->slots, o->ek, j));
        rt_ek_seti(o->slots, o->ek, j, a);
    } else {
        rv a = o->slots[i];
        o->slots[i] = o->slots[j];
        o->slots[j] = a;
    }
}

static void vec_reserve(RObj* v, int64_t n) {
    if (n <= v->cap) return;
    int64_t c = v->cap ? v->cap * 2 : 4;
    while (c < n) c *= 2;
    size_t es = vec_esize(v);
    if (slots_inline(v)) {
        rv* s = (rv*)xmalloc(es * (size_t)c);
        memcpy(s, v->slots, es * (size_t)v->len);
        v->slots = s;
    } else {
        v->slots = (rv*)xrealloc(v->slots, es * (size_t)c);
    }
    v->cap = c;
}

/* reserve(n) ist nur ein Wunsch (R-13.99): Was der Rechner nicht hergibt, bleibt ohne Wirkung. */
static void vec_hint(RObj* v, uint64_t n) {
    size_t es = vec_esize(v);
    if (n <= (uint64_t)v->cap || n > ((uint64_t)1 << 40) / es) return;
    if (n * es <= 65536) {
        vec_reserve(v, (int64_t)n);
        return;
    }
    char* h = (char*)malloc(MEM_HDR + es * (size_t)n);
    if (!h) return;
    *(uint32_t*)h = MEM_LARGE;
    rv* s = (rv*)(h + MEM_HDR);
    if (v->len) memcpy(s, v->slots, es * (size_t)v->len);
    if (!slots_inline(v)) xfree(v->slots);
    v->slots = s;
    v->cap = (int64_t)n;
}

/* Ein kompakter Vektor wird wieder einer aus rv. Nur dort, wo der Vektor geändert wird (der
 * Aufrufer hält ihn allein); im erzeugten Code kommt das nicht vor, weil die Art der Elemente
 * aus dem statischen Typ stammt. */
void rt_vec_widen(RObj* o) {
    if (!o->ek) return;
    uint8_t k = o->ek;
    void* old = o->slots;
    rv* w = NULL;
    if (o->cap > 0) {
        w = (rv*)xmalloc(sizeof(rv) * (size_t)o->cap);
        if (k == RT_TUP) {
            /* M50: jedes Tupel bekommt seinen Kopf, die Elemente gehen über */
            for (int64_t i = 0; i < o->len; i++) w[i] = tup_take((char*)old + (size_t)i * o->tstep, o->tn, o->tsc);
        } else {
            for (int64_t i = 0; i < o->len; i++) w[i] = rv_mk(rt_ek_geti(old, k, i), 0, k, F_OWN);
        }
    }
    xfree(old);
    o->slots = w;
    o->ek = 0;
    o->tn = 0;
    o->tsc = 0;
    o->tstep = 0;
}

static int is_num_tag(uint8_t t) { return t == RT_BYTE || (t >= RT_I8 && t <= RT_F64); }

/* Wert für einen kompakten Vektor: 1 und *bits, wenn x die Art des Vektors hat oder eine Zahl
 * ist, die in sie umgewandelt wird; 0, wenn der Vektor dafür zu einem aus rv werden muss */
static int vec_fit(const RObj* o, rv x, int64_t* bits) {
    if (x.tag == o->ek) { *bits = x.v.i; return 1; }
#ifdef CRES_NATCHECK
    fprintf(stderr, "CRES_NATCHECK: value of kind %d in a vector of kind %d\n", (int)x.tag, (int)o->ek);
    abort();
#else
    if (is_num_tag(x.tag) && is_num_tag(o->ek)) { *bits = rt_conv_num(x, o->ek).v.i; return 1; }
    return 0;
#endif
}

void rt_vec_put(RObj* o, int64_t i, rv x) {
    if (o->ek == RT_TUP) {
        if (x.tag == RT_TUP && x.x == o->tn) { tup_store(rt_tup_blk(o, i), o->tn, o->tsc, x); return; }
        rt_vec_widen(o);
    }
    if (o->ek) {
        int64_t bits;
        if (vec_fit(o, x, &bits)) { rt_ek_seti(o->slots, o->ek, i, bits); return; }
        rt_vec_widen(o);
    }
    o->slots[i] = x;
}

void rt_vec_push(RObj* v, rv x) {
    vec_reserve(v, v->len + 1);
    if (v->ek == RT_TUP) {
        if (x.tag == RT_TUP && x.x == v->tn) { tup_store(rt_tup_blk(v, v->len), v->tn, v->tsc, x); v->len++; return; }
        rt_vec_widen(v);
    }
    if (v->ek) {
        int64_t bits;
        if (vec_fit(v, x, &bits)) { rt_ek_seti(v->slots, v->ek, v->len++, bits); return; }
        rt_vec_widen(v);
    }
    v->slots[v->len++] = x;
}

/* byte[] aus n Bytes: ein kompakter Vektor (M33) */
static RObj* vec_of_bytes(const char* p, int64_t n) {
    RObj* v = rt_vec_new_k(n, RT_BYTE);
    if (n > 0) memcpy(v->slots, p, (size_t)n);
    v->len = n;
    return v;
}

/* Vektor oder Bereich und Position des Elements idx darin, mit der Prüfung der Grenze */
static int vec_locate(RObj** out, int64_t* pos, rv ov, rv idx) {
    W w = w_of(idx);
    int64_t i = (int64_t)w.lo;
    int neg = w_neg_p(w) || !rt_is_int_tag(idx.tag);
    if (!rt_is_int_tag(idx.tag)) i = -1;
    if (ov.tag == RT_OBJ || ov.tag == RT_SLICE) {
        int64_t a, b;
        RObj* o = rt_span(ov, &a, &b);
        if (neg || i < 0 || i >= b - a) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)i, (long long)(b - a));
        *out = o;
        *pos = a + i;
        return ST_OK;
    }
    return rt_internal("index on this value");
}

int rt_index_cell_slow(rv** out, rv* cell, rv** base, int64_t* pos, rv ov, rv idx) {
    RObj* o;
    int64_t i;
    *base = NULL;
    *pos = 0;
    int st = vec_locate(&o, &i, ov, idx);
    if (st) return st;
    *base = (rv*)o;
    *pos = i;
    if (o->ek == RT_TUP) {
        /* M50: Die Zelle leiht sich das Tupel als eigenes; rt_cell_store legt zurück, was am
         * Ende darin steht (dasselbe Tupel oder ein neues; das alte hat dann das Programm). */
        *cell = tup_take(rt_tup_blk(o, i), o->tn, o->tsc);
        *out = cell;
    } else if (o->ek) {
        *cell = rt_ek_load(o, i);
        *out = cell;
    } else {
        *out = &o->slots[i];
    }
    return ST_OK;
}

int rt_index_tup(rv** out, rv* cell, int64_t* raw, int64_t* rk, rv ov, rv idx, int k) {
    RObj* o;
    int64_t i;
    *raw = *rk = 0;
    int st = vec_locate(&o, &i, ov, idx);
    if (st) return st;
    if (o->ek == RT_TUP) {
        rv t = rt_tup_at(o, i);
        *out = rt_tup_slot(&t, k, cell, raw, rk);
    } else {
        *out = rt_tup_slot(&o->slots[i], k, cell, raw, rk);
    }
    return ST_OK;
}

/* die Kopie aus rt_index_cell zurückschreiben; ist der Vektor inzwischen kürzer, entfällt es */
void rt_cell_store(RObj* o, int64_t pos, rv* cell) {
    if (pos < 0 || pos >= o->len) return;
    rt_vec_put(o, pos, *cell);
}

/* M40: for (mut T x : mut c) mit einem Grundtyp oder string als T: der Endwert von x geht am Ende
 * des Durchlaufs an das Element i (in einem Bereich relativ zu seinem Anfang). Ein neuer string
 * geht in das Element über; x hält danach eine Sicht darauf, die das Ende des Bereichs nicht
 * freigibt. */
void rt_for_back(rv coll, int64_t i, rv* x) {
    if (coll.tag != RT_OBJ && coll.tag != RT_SLICE) return;
    int64_t a, b;
    RObj* o = rt_span(coll, &a, &b);
    int64_t p = a + i;
    if (i < 0 || i >= b - a || p >= o->len) return;
    if (x->tag == RT_STR) {
        if (o->ek) return;
        rv old = o->slots[p];
        if (old.tag == RT_STR && old.v.p == x->v.p) return;
        o->slots[p] = rt_promote(*x);
        *x = rv_view(o->slots[p]);
        (void)rt_drop(old);
        return;
    }
    if (x->tag > RT_UNINIT && x->tag < RT_STR) rt_vec_put(o, p, *x);
}

/* ---- M40: Orte */
static RObj* place_vec(rv pl, int64_t* pos) {
    *pos = (int64_t)(uint32_t)pl.x | ((int64_t)pl.y << 32);
    return (RObj*)pl.v.p;
}

/* Ort des Elements i eines kompakten Vektors aus Grundwerten (Form 1) */
static rv vec_place(RObj* o, int64_t i) {
    rv r = rv_mk((int64_t)(intptr_t)o, 0, RT_PLACE, 1);
    r.x = (int32_t)(uint32_t)(uint64_t)i;
    r.y = (int32_t)((uint64_t)i >> 32);
    return r;
}

int rt_place_index(rv* out, rv obj, rv idx, int dyn) {
    RObj* o;
    int64_t i;
    int st = vec_locate(&o, &i, obj, idx);
    if (st) return st;
    if (o->ek == RT_TUP) {
        /* kein Grundwert: mit dyn eine Sicht; sonst hält ein Ort einen Platz aus rv (M50) */
        if (dyn) {
            *out = rt_tup_at(o, i);
            return ST_OK;
        }
        rt_vec_widen(o);
    }
    if (o->ek) {
        *out = vec_place(o, i);
        return ST_OK;
    }
    *out = dyn ? rt_place_dyn(&o->slots[i]) : rt_place_ptr(&o->slots[i]);
    return ST_OK;
}

rv rt_item_place(rv coll, int64_t i) {
    RObj* o = (RObj*)coll.v.p;
    if (coll.tag == RT_SLICE) i += coll.x;
    if (o->ek == RT_TUP) return rt_vec_view(o, i);
    if (o->ek) return vec_place(o, i);
    return rt_place_dyn(&o->slots[i]);
}

/* M48: rohes Wort der Art tag als Wert und zurück */
static rv raw_load(const void* p, uint8_t tag) {
    if (tag == RT_F64) return rv_f64(*(const double*)p);
    if (tag == RT_F32) return rv_f32(*(const float*)p);
    return rv_mk(*(const int64_t*)p, 0, tag, F_OWN);
}
static void raw_store(void* p, uint8_t tag, rv v) {
    if (v.tag != tag) v = rt_conv_num(v, tag);
    if (tag == RT_F64) *(double*)p = v.v.f;
    else if (tag == RT_F32) { *(int64_t*)p = 0; *(float*)p = v.v.f32; }
    else *(int64_t*)p = v.v.i;
}

rv rt_fld_load(const RObj* o, int i) {
    const int32_t* fd = o->cls->fdesc;
    if (!fd) return rv_view(o->slots[i]);
    int32_t d = fd[i];
    if (!(d >> 16)) return rv_view(o->slots[d & 0xFFFF]);
    return raw_load(&FI(o, d & 0xFFFF), (uint8_t)(d >> 16));
}

rv rt_place_get(rv pl) {
    if (pl.tag != RT_PLACE) return pl;
    if (pl.form == 0) return rv_view(*(rv*)pl.v.p);
    if (pl.form == 2) return raw_load(pl.v.p, (uint8_t)pl.x);
    int64_t pos;
    RObj* o = place_vec(pl, &pos);
    return rt_vec_view(o, pos);
}

int rt_place_set(rv pl, rv v) {
    if (pl.tag != RT_PLACE) return ST_OK;
    if (pl.form == 2) {
        if (v.tag > RT_UNINIT && v.tag < RT_STR) raw_store(pl.v.p, (uint8_t)pl.x, v);
        return ST_OK;
    }
    if (pl.form == 1) {
        int64_t pos;
        RObj* o = place_vec(pl, &pos);
        if (pos < o->len && v.tag > RT_UNINIT && v.tag < RT_STR) rt_vec_put(o, pos, v);
        return ST_OK;
    }
    rv* p = (rv*)pl.v.p;
    return rt_mut_back_dyn(p, v);
}

rv rt_tup_exchange(rv t, rv v) {
    if (v.tag != RT_TUP || v.x != t.x) {
        fprintf(stderr, "Internal error: a value of kind %d replaces a tuple\n", (int)v.tag);
        abort();
    }
    rv old = tup_take((char*)t.v.p, t.x, (uint32_t)t.y);
    tup_store((char*)t.v.p, t.x, (uint32_t)t.y, v);
    return old;
}

/* Ist v der Endwert einer Zelle, der an den Ort des Arguments gehört? Eine Sicht ist unverändert, ein
 * Ort hat seinen Wert schon */
static int mut_final(rv v) {
    if (v.tag == RT_NULL || v.tag == RT_ENUM || (v.tag > RT_UNINIT && v.tag < RT_STR)) return 1;
    if (v.tag == RT_STR || v.tag == RT_TUP) return v.form == F_OWN;
    return v.tag == RT_OBJ && (v.form == F_SHARED || v.form == F_WEAK);
}

int rt_mut_back_dyn(rv* p, rv v) {
    if (!mut_final(v)) return ST_OK;
    return rt_drop(rt_exchange(p, v));
}

void rt_mut_out(rv* arg, rv* cell) {
    if (!mut_final(*cell)) return;
    *arg = *cell;
    *cell = rv_moved();
}

rv* rt_place_bind(rv pl, rv* cell) {
    if (pl.tag == RT_PLACE && pl.form == 0) return (rv*)pl.v.p;
    *cell = rt_unplace(pl);
    return cell;
}

void rt_place_end(rv pl, rv* cell, rv* bound) {
    if (pl.tag == RT_PLACE && pl.form != 0 && bound == cell) (void)rt_place_set(pl, *cell);
}

/* for über Grundwerte: der Vektor hat eine andere Art als die erwartete */
int64_t rn_at_slow(const RObj* o, int64_t i) {
    return rt_ek_geti(o->slots, o->ek, i);
}
double rn_at_f_slow(const RObj* o, int64_t i) {
    return rt_conv_num(rt_vec_view(o, i), RT_F64).v.f;
}

rv rt_vec_from(int n, rv* items) {
    RObj* v = rt_vec_new(n);
    for (int i = 0; i < n; i++) rt_vec_push(v, items[i]);
    return rv_obj(v, F_OWN);
}

/* Array-Literal, dessen Elemente nach dem statischen Typ Grundwerte der Art ek sind (M33) */
int rt_vec_push_items(rv* out, rv recv, int n, rv* items) {
    *out = rv_void();
    if (recv.tag == RT_OBJ && !((RObj*)recv.v.p)->cls) {
        RObj* o = (RObj*)recv.v.p;
        if (o->ek == RT_TUP && o->tn == n) {
            vec_reserve(o, o->len + 1);
            char* dst = rt_tup_blk(o, o->len);
            if (!o->tsc) {
                memcpy(dst, items, sizeof(rv) * (size_t)n);
            } else {
                /* M51: Grundwerte roh, die übrigen Elemente gehen über */
                for (int i = 0; i < n; i++) {
                    int k = RT_SHP_K(o->tsc, i);
                    char* p = dst + rt_shp_off(o->tsc, i);
                    if (k) *(int64_t*)p = rt_raw_bits(items[i], (uint8_t)(k + 3));
                    else *(rv*)p = items[i];
                }
            }
            o->len++;
            return ST_OK;
        }
        rt_vec_push(o, rt_tuple(n, items));
        return ST_OK;
    }
    rv t = rt_tuple(n, items);
    return rt_bm(out, recv, BM_push, 1, &t);
}

rv rt_vec_from_t(int n, rv* items, int tn) {
    return rt_vec_from_ts(n, items, tn, 0);
}

rv rt_vec_from_ts(int n, rv* items, int tn, uint32_t code) {
    RObj* v = vec_new_t(n, tn, code);
    for (int i = 0; i < n; i++) rt_vec_push(v, items[i]);
    return rv_obj(v, F_OWN);
}

rv rt_vec_from_k(int n, rv* items, uint8_t ek) {
    for (int i = 0; i < n; i++) {
        if (items[i].tag != ek) return rt_vec_from(n, items);
    }
    RObj* v = rt_vec_new_k(n, ek);
    for (int i = 0; i < n; i++) rt_ek_seti(v->slots, v->ek, i, items[i].v.i);
    v->len = n;
    return rv_obj(v, F_OWN);
}

rv rt_tuple(int n, rv* items) {
    RAgg* a = agg_new(n);
    for (int i = 0; i < n; i++) a->items[i] = items[i];
    return tup_of(a);
}

rv rt_enumd(int32_t def, int32_t idx, int n, rv* items) {
    RAgg* a = agg_new(n);
    a->def = def;
    a->idx = idx;
    for (int i = 0; i < n; i++) a->items[i] = items[i];
    rv r = rv_make(RT_ENUMD);
    r.v.p = a;
    return r;
}

int rt_is_subclass(const RClass* c, int32_t def) {
    if (!c) return 0;
    if (c->id == def) return 1;
    for (int i = 0; i < c->nsupers; i++)
        if (c->supers[i] == def) return 1;
    return 0;
}

/* Laufzeittypen: Grundtypen stehen fest, die übrigen legt rt_ty beim ersten Mal an; Streutabelle
 * mit Listen */
#define TY_PRIM(tag) { RTK_PRIM, 0, (tag), NULL }
const RTy rt_ty_prims[RT_STR + 1] = {
    TY_PRIM(0), TY_PRIM(1), TY_PRIM(2), TY_PRIM(3), TY_PRIM(4), TY_PRIM(5), TY_PRIM(6), TY_PRIM(7), TY_PRIM(8),
    TY_PRIM(9), TY_PRIM(10), TY_PRIM(11), TY_PRIM(12), TY_PRIM(13), TY_PRIM(14), TY_PRIM(15), TY_PRIM(16), TY_PRIM(17)
};
typedef struct TyNode {
    RTy t;
    struct TyNode* next;
} TyNode;
#define TYS_TAB 256
static TyNode* tys[TYS_TAB];

static const RTy* rt_ty_locked(TyNode** head, int32_t kind, int64_t def, int32_t n, const RTy** args) {
    for (TyNode* p = *head; p; p = p->next) {
        if (p->t.kind != kind || p->t.def != def || p->t.n != n) continue;
        int i = 0;
        while (i < n && p->t.args[i] == args[i]) i++;
        if (i == n) return &p->t;
    }
    TyNode* q = (TyNode*)xmalloc(sizeof(TyNode));
    q->t.kind = kind;
    q->t.def = def;
    q->t.n = n;
    q->t.args = (const RTy**)xmalloc(sizeof(RTy*) * (size_t)(n + 1));
    for (int i = 0; i < n; i++) q->t.args[i] = args[i];
    q->next = *head;
    *head = q;
    return &q->t;
}

const RTy* rt_ty(int32_t kind, int64_t def, int32_t n, const RTy** args) {
    uintptr_t h = (uintptr_t)kind * 31 + (uintptr_t)def;
    for (int i = 0; i < n; i++) h = h * 31 + ((uintptr_t)args[i] >> 3);
    TyNode** head = &tys[(h ^ (h >> 8)) % TYS_TAB];
    if (!rt_mt) return rt_ty_locked(head, kind, def, n, args);
    mu_lock(&tab_mu);
    const RTy* t = rt_ty_locked(head, kind, def, n, args);
    mu_unlock(&tab_mu);
    return t;
}

const RTy* rt_ty_nullable(const RTy* t) {
    if (t && t->kind == RTK_NULLABLE) return t;
    return rt_ty(RTK_NULLABLE, 0, 1, &t);
}

const RTy* rt_ty_core(const RTy* t) {
    while (t && (t->kind == RTK_NULLABLE || t->kind == RTK_SHARED || t->kind == RTK_WEAK)) t = t->args[0];
    return t;
}

/* Derselbe Typ? Ein unbekannter passt zu jedem. */
static int ty_fits(const RTy* a, const RTy* b) {
    if (a == b || !a || !b) return 1;
    if (a->kind != b->kind || a->def != b->def || a->n != b->n) return 0;
    for (int i = 0; i < a->n; i++)
        if (!ty_fits(a->args[i], b->args[i])) return 0;
    return 1;
}

/* Generische Typen sind invariant (R-4.43): Die Typargumente müssen gleich sein, auch die, mit
 * denen die Klasse des Objekts von t erbt. Importiert sie ein Mixin mit verschiedenen, stehen sie
 * in supers und tmap hintereinander. */
int rt_has_type(rv v, const RTy* t) {
    if (v.tag != RT_OBJ || !t || t->kind != RTK_NAMED) return 0;
    RObj* o = (RObj*)v.v.p;
    const RClass* c = o->cls;
    if (!c) return 0;
    if (c->id == t->def) {
        for (int i = 0; i < t->n && i < o->ntargs; i++)
            if (!ty_fits(o->targs[i], t->args[i])) return 0;
        return 1;
    }
    int from = 0;
    for (int k = 0; k < c->nsupers; k++) {
        if (c->supers[k] != t->def) continue;
        int i = 0;
        while (i < t->n && ty_fits(c->tmap ? c->tmap(o->targs, o->ntargs, c->supers[k], from + i) : NULL, t->args[i])) i++;
        if (i == t->n) return 1;
        from += t->n;
    }
    return 0;
}

/* Vergleichstyp (rt_cmp_ty) für das Element i eines Tupels mit dem Vergleichstyp t */
static const RTy* cmp_elem(const RTy* t, int i) {
    return t && t->kind == RTK_TUPLE && i < t->n ? rt_ty_core(t->args[i]) : NULL;
}

/* die Zeile gehört gleich in die Meldung: Beim Aufräumen nach einem Programmfehler kehrt rt_fatal
 * nicht zurück (R-9.14) */
int rt_check_lock_fail(RObj* o, int line) {
    const char* how = o->lock == -1 ? "writing" : "reading";
    if (line > 0) return rt_fatal("BorrowError", "The shared object is locked for %s (line %d)", how, line);
    return rt_fatal("BorrowError", "The shared object is locked for %s", how);
}

int rt_acquire(RObj* o, int mutable, int line) {
    int st = rt_check_lock(o, mutable, line);
    if (st) return st;
    o->lock = mutable ? -1 : o->lock + 1;
    return ST_OK;
}

void rt_unlock(RObj* o, int mutable) {
    if (mutable) o->lock = 0;
    else o->lock = o->lock - 1 > 0 ? o->lock - 1 : 0;
}

int rt_lent_call(int (*f)(rv*, rv, rv*), rv* ret, rv self, rv* args, int n) {
    RObj* a = rt_unlent(self) ? rv_o(self) : NULL;
    if (a) a->lock = 1;
    RObj* b = n > 0 && rt_unlent(args[0]) ? rv_o(args[0]) : NULL;
    if (b) b->lock = 1;
    int st = f(ret, self, args);
    if (b) b->lock = 0;
    if (a) a->lock = 0;
    return st;
}

int rt_lock_weak(rv* out, rv w) {
    if (w.tag == RT_OBJ) {
        RObj* o = (RObj*)w.v.p;
        if (o->alive && o->rc > 0) {
            o->rc++;
            *out = rv_obj(o, F_SHARED);
            return ST_OK;
        }
        *out = rv_null();
        return ST_OK;
    }
    /* M63 (F-23): weak T mit einem kopierbaren Typargument hält eine Kopie des Werts */
    *out = (w.tag == RT_MOVED || w.tag == RT_UNINIT) ? rv_null() : rt_own_copy(rv_view(w));
    return ST_OK;
}

static int native_drop(RObj* o);
static void coll_open(RObj* o);

/* R-9.13: Eine von Map oder Set abgeleitete Klasse hat keine Felder; an deren Stelle enden die schon
 * eingefügten Einträge, vom letzten zum ersten wie in destruct */
int rt_drop_fields(RObj* o, int64_t upto) {
    int st = ST_OK;
    if (o->native) {
        coll_open(o);
        upto = o->len;
    }
    for (int64_t k = upto - 1; k >= 0; k--) {
        if (k >= o->len) continue;
        rv x = o->slots[k];
        o->slots[k] = rv_moved();
        st |= rt_drop(x);
    }
    if (o->native) st |= native_drop(o);
    return st;
}

/* Eine laufende Exception steht so lange hier: Der Destruktor kann selbst eine fangen (R-9.11).
 * Eine, die ihn verlässt, ist ein Programmfehler (R-9.12) und endet gleich danach. */
static int run_dtor(RObj* o, const RClass* c) {
    if (!c->dtor) return ST_OK;
    int unwinding = rt_exc.tag == RT_OBJ;
    rv running = rv_null();
    RTrace trace = { 0 };
    if (unwinding) {
        running = rt_take_exc();
        trace = rt_trace_take();
    }
    rt_shield++;            /* auch describe() und der Destruktor einer Exception, die ihn verlässt */
    int st = c->dtor(o);
    if (st == ST_THROW) {
        rv ex = rt_take_exc();
        rv msg;
        rt_describe(&msg, ex);
        RStr* s = rt_s(msg);
        Buf t = { 0 };
        fatal_text(&t, s->data, s->len);
        st = rt_fatal("DestructorError", "An exception escaped a destructor: %s", t.p);
        xfree(t.p);
        rt_drop(msg);
        rt_drop(ex);
    }
    rt_shield--;
    if (unwinding) {
        rt_exc = running;
        rt_trace_put(trace);
    }
    return st;
}

/* R-9.14: Scheitert ein Destruktor, laufen die der Basisklassen trotzdem */
int rt_run_dtors(RObj* o, const RClass* from) {
    int st = ST_OK;
    for (const RClass* c = from; c; c = c->base) st |= run_dtor(o, c);
    return st;
}

/* V-7: Destruktoren von der Klasse zur Basis, dann die Felder rückwärts; alle auch dann, wenn
 * einer scheitert (R-9.14) */
static int destruct(RObj* o) {
    if (!o->alive || o->dying) return ST_OK;
    o->dying = 1;
    int st = ST_OK, shield = 0;
    if (!o->cls) {
        int64_t n = o->len;
        rv* elems = o->slots;
        o->slots = NULL;
        o->len = o->cap = 0;
        /* M33: Grundwerte eines kompakten Vektors brauchen keine Freigabe */
        for (int64_t i = 0; i < n && !o->ek; i++) st |= rt_drop(elems[i]);
        /* M50: Tupel eines Vektors aus Tupeln in derselben Folge wie Tupel mit Kopf */
        for (int64_t i = 0; i < n && o->ek == RT_TUP; i++) st |= tup_drop_at((char*)elems + (size_t)i * o->tstep, o->tn, o->tsc);
        xfree(elems);
    } else {
        /* wie rt_run_dtors und rt_drop_fields, ohne Aufruf je Stufe und je Feld (M7) */
        for (const RClass* c = o->cls; c; c = c->base) {
            if (c->dtor) st |= run_dtor(o, c);
        }
        if (o->native) coll_open(o);
        shield = rt_mt;     /* erst hier: Ein Destruktor kann den ersten Thread starten */
        if (shield) rt_shield++;
        for (int64_t k = o->len - 1; k >= 0; k--) {
            if (k >= o->len) continue;
            rv x = o->slots[k];
            if (x.tag < RT_STR || x.tag == RT_ENUM || x.tag == RT_SLICE) continue;
            o->slots[k].meta = RT_MOVED;
            st |= rt_drop(x);
        }
        if (o->native) st |= native_drop(o);
    }
    o->alive = 0;
    obj_free(o);
    if (shield && --rt_shield == 0 && cancel_due) {
        cancel_due = 0;
        st = rt_combine(st, rt_cancel_point());
    }
    return st;
}

int rt_unpack(rv v, int n, rv* out) {
    v = rt_open(v);
    if (v.tag == RT_TUP) {
        rv* it = rt_tup_items(v);
        if (v.form == F_BORROW) {
            for (int i = 0; i < n && i < rt_tup_n(v); i++) out[i] = rt_tup_item(v, i);
            return ST_OK;
        }
        RAgg* a = RT_TUP_AGG(it);
        /* einziger Verweis: Die Elemente gehen über; sonst werden sie geteilt */
        int single = a->rc == 1;
        for (int i = 0; i < n && i < a->n; i++) out[i] = single ? a->items[i] : share(a->items[i]);
        if (v.form == F_OWN) {
            if (single) {
                if (!rt_nofree) xfree(a);
            } else if (RT_RC_DEC(&a->rc) == 0) {
                /* ein anderer Thread hat seinen Verweis inzwischen aufgegeben */
                for (int i = a->n - 1; i >= 0; i--) rt_drop(a->items[i]);
                if (!rt_nofree) xfree(a);
            }
        }
        return ST_OK;
    }
    if (v.tag == RT_OBJ && v.form == F_OWN && ((RObj*)v.v.p)->cls) {
        /* R-5.25: Zerlegen; das Objekt wird ohne Destruktor freigegeben */
        RObj* o = (RObj*)v.v.p;
        const int32_t* fd = o->cls->fdesc;
        /* F-14: Hält v ein Objekt einer Unterklasse der statischen Klasse C, laufen erst deren
           Destruktoren (C und seine Basisklassen haben keinen), dann werden die übrigen Felder
           rückwärts freigegeben (unten); die ersten n Felder gehen an die Variablen, außer nach
           einem Programmfehler: Dann enden sie hier, als letzte. */
        o->dying = 1;
        int st = rt_run_dtors(o, o->cls);
        for (int i = 0; i < n; i++) {
            if (fd && (fd[i] >> 16)) {
                out[i] = rt_fld_load(o, i);
                continue;
            }
            int k = fd ? (fd[i] & 0xFFFF) : i;
            out[i] = o->slots[k];
            o->slots[k] = rv_moved();
        }
        /* die übrigen Felder (einer Unterklasse) rückwärts; schon übergebene sind rv_moved */
        for (int64_t k = o->len - 1; k >= 0; k--) {
            rv x = o->slots[k];
            if (x.tag < RT_STR || x.tag == RT_ENUM || x.tag == RT_SLICE || x.tag == RT_MOVED) continue;
            o->slots[k] = rv_moved();
            st |= rt_drop(x);
        }
        if (st) {
            for (int i = n - 1; i >= 0; i--) rt_drop(out[i]);
        }
        o->alive = 0;
        /* M52: der Block des Objekts (bisher blieb er liegen) */
        obj_free(o);
        return st;
    }
    return rt_internal("tuple or own object expected");
}

int rt_index_slot_slow(rv** out, rv ov, rv idx) {
    RObj* o;
    int64_t i;
    int st = vec_locate(&o, &i, ov, idx);
    if (st) return st;
    if (o->ek) {
        /* ein Ort in einem kompakten Vektor: der erzeugte Code nimmt dafür rt_index_cell */
#ifdef CRES_NATCHECK
        fprintf(stderr, "CRES_NATCHECK: place in a compact vector\n");
        abort();
#endif
        rt_vec_widen(o);
    }
    *out = &o->slots[i];
    return ST_OK;
}

int rn_tup_index_slow(rv** out, rv ov, int64_t i, int k) {
    RObj* o;
    int64_t j;
    int st = vec_locate(&o, &j, ov, rv_mk(i, 0, RT_I64, F_OWN));
    if (st) return st;
    if (o->ek == RT_TUP) {
        *out = (rv*)(rt_tup_blk(o, j) + rt_shp_off(o->tsc, k));
        return ST_OK;
    }
    if (o->ek) rt_vec_widen(o);
    *out = &rt_tup_items(o->slots[j])[k];
    return ST_OK;
}

int rt_index_slow(rv* out, rv ov, rv idx) {
    if (ov.tag == RT_STR) {
        RStr* s = rt_s(ov);
        int64_t n = rt_str_chars(s);
        int64_t i = rt_is_int_tag(idx.tag) && !w_neg_p(w_of(idx)) ? idx.v.i : -1;
        if (i < 0 || i >= n) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)i, (long long)n);
        int64_t p = char_pos(s, i);
        uint32_t c;
        utf8_dec(s->data, s->len, p, &c);
        *out = rv_char(c);
        return ST_OK;
    }
    RObj* o;
    int64_t i;
    int st = vec_locate(&o, &i, ov, idx);
    if (st) return st;
    *out = rt_vec_view(o, i);
    return ST_OK;
}

/* Grenzen eines Bereichs, dessen Ende nicht in 31 Bit passt: In meta stehen über tag und form der
 * Anfang + 1 (40 Bit, nie 0) und die oberen 8 Bit des Endes, in x und y die unteren 32. */
#define SLICE_BITS 40
void rt_slice_big(rv s, int64_t* a, int64_t* b) {
    *a = (int64_t)((s.meta >> 16) & (((uint64_t)1 << SLICE_BITS) - 1)) - 1;
    *b = (int64_t)(((s.meta >> (16 + SLICE_BITS)) << 32) | (uint32_t)s.x);
}
int64_t rt_slice_len_eq(rv s) {
    int64_t a, b;
    rt_span(s, &a, &b);
    return b - a;
}
int64_t rt_slice_from_eq(rv s) {
    int64_t a, b;
    rt_span(s, &a, &b);
    return a;
}

/* CRES_BIGSLICE (Prüfschalter): jeder Bereich hat die Form für große Vektoren */
#ifdef CRES_BIGSLICE
#define SLICE_MAX (-1)
#else
#define SLICE_MAX INT32_MAX
#endif

int rt_slice(rv* out, rv ov, int has_from, rv from, int has_to, rv to) {
    if (ov.tag != RT_OBJ && ov.tag != RT_SLICE) return rt_internal("range on this value");
    int64_t first, end;
    RObj* o = rt_span(ov, &first, &end);
    int64_t len = end - first;
    int64_t a = has_from ? from.v.i : 0;
    int64_t b = has_to ? to.v.i : len;
    if (a < 0 || b < a || b > len) return rt_fatal("IndexError", "Range %lld..%lld is outside 0..%lld", (long long)a, (long long)b, (long long)len);
    a += first;
    b += first;
    rv r = rv_mk_xy((int64_t)(intptr_t)o, (int32_t)a, (int32_t)b, RT_SLICE, F_BORROW);
    if (b > SLICE_MAX) {
        if (b >> SLICE_BITS) return rt_internal("range of a vector with more than 2^40 elements");
        r.x = r.y = (int32_t)(uint32_t)b;
        r.meta |= ((uint64_t)(a + 1) << 16) | ((uint64_t)(b >> 32) << (16 + SLICE_BITS));
    }
    *out = r;
    return ST_OK;
}

int rt_member_len_slow(rv* out, rv ov, int bytes) {
    if (ov.tag == RT_STR) {
        RStr* s = rt_s(ov);
        *out = rv_i64(bytes ? s->len : rt_str_chars(s));
        return ST_OK;
    }
    if (ov.tag == RT_OBJ && !((RObj*)ov.v.p)->cls) {
        *out = rv_i64(((RObj*)ov.v.p)->len);
        return ST_OK;
    }
    if (ov.tag == RT_SLICE) {
        *out = rv_i64(rt_slice_len(ov));
        return ST_OK;
    }
    return rt_internal("length on this value");
}

/* copy (R-7.10, R-7.11): Eine Kopierdeklaration gibt den Feldern ihre Anfangswerte, ruft die der
 * Basisklasse und räumt auf, wenn sie abbricht (R-9.13). Eine Klasse ohne copy wird nicht kopiert. */
static int copy_object(RObj* n, const RClass* c, rv src) {
    if (!c->copy) return rt_internal("copy on a class without copy");
    return c->copy(n, src);
}

/* Kopie eines Teils (Element, Tupelteil, Daten einer Variante; R-7.11): shared und weak behalten
 * ihr Ziel, ein Verweis kommt hinzu; ein besessener Wert wird kopiert */
static int copy_part(rv* out, rv x) {
    if (x.tag == RT_OBJ && x.form != F_OWN && (x.form != F_BORROW || ((RObj*)x.v.p)->rc > 0)) {
        *out = rt_own_copy(x);
        return ST_OK;
    }
    return rt_deep_copy(out, x);
}

/* Kopien der Teile eines Tupels oder der Daten einer Variante (v) in n. Wirft ein copy, werden die
 * fertigen Kopien freigegeben, von hinten wie bei einem Tupel */
static int copy_agg(RAgg* n, rv v) {
    for (int i = 0; i < n->n; i++) {
        rv x = v.tag == RT_ENUMD ? ((RAgg*)v.v.p)->items[i] : v.y ? rt_tup_item(v, i) : rt_tup_items(v)[i];
        int st = copy_part(&n->items[i], x);
        if (st) {
            n->n = i;
            return rt_combine(st, drop_agg(n, v.tag));
        }
    }
    return ST_OK;
}

/* Das copy eines Elements wirft mit st: Die fertigen Kopien im Vektor n enden, die letzte zuerst
 * (R-9.11), danach er selbst */
static int copy_undo(RObj* n, int st) {
    while (n->len > 0) {
        int64_t i = --n->len;
        if (n->ek != RT_TUP) {
            st = rt_combine(st, rt_drop(n->slots[i]));
            continue;
        }
        char* blk = rt_tup_blk(n, i);
        for (int k = n->tn - 1; k >= 0; k--)
            if (!RT_SHP_K(n->tsc, k)) st = rt_combine(st, rt_drop(*(rv*)(blk + rt_shp_off(n->tsc, k))));
    }
    return rt_combine(st, rt_drop(rv_obj(n, F_OWN)));
}

int rt_deep_copy(rv* out, rv v) {
    if (v.tag == RT_OBJ) {
        RObj* o = (RObj*)v.v.p;
        if (!o->cls && o->ek == RT_TUP) {
            /* M50: Vektor aus Tupeln, jedes Element einzeln; M51: rohe Plätze als Bits */
            RObj* n = vec_new_t(o->len, o->tn, o->tsc);
            for (int64_t i = 0; i < o->len; i++) {
                char* src = rt_tup_blk(o, i);
                char* dst = rt_tup_blk(n, i);
                for (int k = 0; k < o->tn; k++) {
                    int off = rt_shp_off(o->tsc, k);
                    if (RT_SHP_K(o->tsc, k)) {
                        *(int64_t*)(dst + off) = *(int64_t*)(src + off);
                        continue;
                    }
                    int st = copy_part((rv*)(dst + off), *(rv*)(src + off));
                    if (st) {
                        while (--k >= 0)
                            if (!RT_SHP_K(o->tsc, k)) st = rt_combine(st, rt_drop(*(rv*)(dst + rt_shp_off(o->tsc, k))));
                        n->len = i;
                        return copy_undo(n, st);
                    }
                }
            }
            n->len = o->len;
            *out = rv_obj(n, F_OWN);
            return ST_OK;
        }
        if (!o->cls && o->ek) {
            /* M33: kompakter Vektor, die Elemente sind Grundwerte */
            RObj* n = rt_vec_new_k(o->len, o->ek);
            if (o->len > 0) memcpy(n->slots, o->slots, vec_esize(o) * (size_t)o->len);
            n->len = o->len;
            *out = rv_obj(n, F_OWN);
            return ST_OK;
        }
        if (!o->cls) {
            RObj* n = rt_vec_new(o->len);
            for (int64_t i = 0; i < o->len; i++) {
                rv x = o->slots[i];
                /* schneller Pfad (M7): Grundwerte, Enums ohne Daten, Bereiche und Strings
                 * (wie share, ohne Aufruf je Element; n hat schon Platz für o->len) */
                if (x.tag < RT_STR || x.tag == RT_ENUM || x.tag == RT_SLICE) {
                    n->slots[n->len++] = x;
                    continue;
                }
                if (x.tag == RT_STR) {
                    rt_str_ref((RStr*)x.v.p);
                    x.form = F_OWN;
                    n->slots[n->len++] = x;
                    continue;
                }
                rv y;
                int st = copy_part(&y, x);
                if (st) return copy_undo(n, st);
                rt_vec_push(n, y);
            }
            *out = rv_obj(n, F_OWN);
            return ST_OK;
        }
        RObj* n = rt_obj_new(o->cls, o->targs, o->ntargs);
        int st = copy_object(n, o->cls, rv_view(v));
        if (st) {
            rt_obj_fail(n);
            return st;
        }
        *out = rv_obj(n, F_OWN);
        return ST_OK;
    }
    if (v.tag == RT_TUP) {
        RAgg* n = agg_new(rt_tup_n(v));
        int st = copy_agg(n, v);
        if (!st) *out = tup_of(n);
        return st;
    }
    if (v.tag == RT_ENUMD) {
        RAgg* a = (RAgg*)v.v.p;
        RAgg* n = agg_new(a->n);
        n->def = a->def;
        n->idx = a->idx;
        int st = copy_agg(n, v);
        if (st) return st;
        *out = rv_make(RT_ENUMD);
        out->v.p = n;
        return ST_OK;
    }
    *out = share(v);
    return ST_OK;
}

/* ST_FATAL: Ein Programmfehler beendete describe() oder den Destruktor der zweiten Exception */
int rt_describe(rv* out, rv ex) {
    *out = rt_str_c("");
    if (ex.tag != RT_OBJ) return ST_OK;
    RObj* o = (RObj*)ex.v.p;
    if (!o->cls || !o->cls->describe) return ST_OK;
    rv r;
    int st = o->cls->describe(&r, rv_obj(o, F_BORROW), NULL);
    if (st) {
        /* R-9.15: describe() scheitert; ersatzweise das Feld message (das erste Feld von
         * Exception) mit einem Hinweis auf die zweite Exception, die freigegeben wird */
        Buf b = { 0 };
        buf_str(&b, "");
        if (o->len > 0 && o->slots[0].tag == RT_STR) buf_add(&b, rt_s(o->slots[0])->data, rt_s(o->slots[0])->len);
        if (st == ST_THROW) {
            rv second = rt_take_exc();
            const char* name = (second.tag == RT_OBJ && ((RObj*)second.v.p)->cls) ? ((RObj*)second.v.p)->cls->name : "";
            buf_fmt(&b, " (describe() threw %s)", name);
            st = rt_drop(second);
        }
        *out = rt_str_from(b.p, b.n);
        xfree(b.p);
        return st;
    }
    if (r.tag == RT_STR) *out = r;
    return ST_OK;
}

int rt_catch_matches(int32_t def) {
    if (rt_exc.tag != RT_OBJ) return 0;
    RObj* o = (RObj*)rt_exc.v.p;
    return rt_is_subclass(o->cls, def);
}

/* ================================================================ Lambdas */

RFun* rt_fun_new(RFn fn, int own, int n) {
    RFun* f = (RFun*)xmalloc(sizeof(RFun));
    f->rc = 1;
    f->own = (uint8_t)own;
    f->fn = fn;
    f->self = rv_null();
    f->mt = NULL;
    f->nfn = NULL;
    f->nsig = NULL;
    f->n = n;
    f->cells = (rv**)xmalloc(sizeof(rv*) * (size_t)(n ? n : 1));
    f->vals = own ? (rv*)xmalloc(sizeof(rv) * (size_t)(n ? n : 1)) : NULL;
    if (own)
        for (int i = 0; i < n; i++) f->cells[i] = &f->vals[i];
    return f;
}

int rt_call_value(rv* ret, rv f, rv* args) {
    f = rt_open(f);
    if (f.tag != RT_FUNC) return rt_internal("call of a value that is not a function");
    RFun* c = (RFun*)f.v.p;
    return c->fn(ret, c, args);
}

int rt_capture_own(rv* cell, rv* out) {
    rv cur = *cell;
    switch (cur.tag) {
    case RT_TUP: case RT_ENUM: case RT_ENUMD:
        if (rt_plain(cur)) { *out = share(cur); return ST_OK; }
        *cell = rv_moved();
        *out = cur;
        return ST_OK;
    case RT_OBJ:
        if (cur.form == F_OWN) {
            *cell = rv_moved();
            *out = cur;
            return ST_OK;
        }
        *out = rt_own_copy(cur);
        return ST_OK;
    case RT_FUNC:
        if (((RFun*)cur.v.p)->own) {
            *cell = rv_moved();
            *out = cur;
            return ST_OK;
        }
        *out = rt_own_copy(cur);
        return ST_OK;
    case RT_STR:
        /* M19: Die Variable behält ihren String; das Lambda bekommt einen eigenen Verweis. Vorher
         * teilten beide einen eigenen String ohne Verweis und gaben ihn zweimal frei. */
        rt_str_ref((RStr*)cur.v.p);
        cur.form = F_OWN;
        *out = cur;
        return ST_OK;
    default:
        *out = rt_own_copy(cur);
        return ST_OK;
    }
}

/* M63: Erfassung einer Variablen kopierbaren Typs (R-5.26) in einem own-Lambda: Das Lambda hält
 * eine Kopie, die Variable bleibt benutzbar. */
int rt_capture_copy(rv* cell, rv* out) {
    *out = rt_copy_var(cell);
    return ST_OK;
}

/* ================================================================ Arithmetik */

int rt_arith_slow(rv* out, int op, rv a, rv b) {
    if (a.tag == b.tag && (a.tag == RT_I32 || a.tag == RT_I64) && op <= OP_REM) {
        int64_t x = a.v.i, y = b.v.i, r;
        if (a.tag == RT_I32) {
            switch (op) {
            case OP_ADD: r = x + y; break;
            case OP_SUB: r = x - y; break;
            case OP_MUL: r = x * y; break;
            default:
                if (y == 0) return rt_fatal("DivisionError", "Division by zero");
                r = op == OP_DIV ? x / y : x % y;
                break;
            }
            if (r >= INT32_MIN && r <= INT32_MAX) {
                *out = rv_i32((int32_t)r);
                return ST_OK;
            }
        } else if (op == OP_ADD && !((y > 0 && x > INT64_MAX - y) || (y < 0 && x < INT64_MIN - y))) {
            *out = rv_i64(x + y);
            return ST_OK;
        } else if (op == OP_SUB && !((y < 0 && x > INT64_MAX + y) || (y > 0 && x < INT64_MIN + y))) {
            *out = rv_i64(x - y);
            return ST_OK;
        } else if ((op == OP_DIV || op == OP_REM) && y != 0 && !(x == INT64_MIN && y == -1)) {
            *out = rv_i64(op == OP_DIV ? x / y : x % y);
            return ST_OK;
        }
    }
    if (a.tag == RT_STR && b.tag == RT_STR && op == OP_ADD) {
        RStr* x = rt_s(a);
        RStr* y = rt_s(b);
        RStr* s = str_alloc(x->len + y->len);
        memcpy(s->data, x->data, (size_t)x->len);
        memcpy(s->data + x->len, y->data, (size_t)y->len);
        int64_t xc = RT_LD64(&x->chars), yc = RT_LD64(&y->chars);   /* M52, wie rt_str_concat */
        if (xc >= 0 && yc >= 0) s->chars = xc + yc;
        *out = rv_str(s, F_OWN);
        return ST_OK;
    }
    if (a.tag == RT_BYTE && b.tag == RT_BYTE) {
        uint8_t r = op == OP_AND ? (uint8_t)(a.v.u & b.v.u) : op == OP_OR ? (uint8_t)(a.v.u | b.v.u) : (uint8_t)(a.v.u ^ b.v.u);
        *out = rv_byte(r);
        return ST_OK;
    }
    if (op == OP_SHL || op == OP_SHR) {
        uint8_t p = rt_is_int_tag(a.tag) ? a.tag : (a.tag == RT_BYTE ? RT_BYTE : RT_I32);
        int bits = (p == RT_I8 || p == RT_U8 || p == RT_BYTE) ? 8 : (p == RT_I16 || p == RT_U16) ? 16 : (p == RT_I32 || p == RT_U32) ? 32 : 64;
        W wn = w_of(b);
        int64_t n;
        if (w_neg_p(wn) || wn.hi != 0 || wn.lo >= (uint64_t)bits) {
            if (!rt_release) {
                char t[64];
                w_text(wn, t);
                return rt_fatal("OverflowError", "Shift count %s is outside 0..%d", t, bits);
            }
            /* rem_euclid */
            int64_t m = (int64_t)(wn.lo % (uint64_t)bits);
            if (w_neg_p(wn)) {
                W q, r;
                w_divrem(wn, w_from_i(bits), &q, &r);
                m = (int64_t)r.lo;
                if (m < 0) m += bits;
                m = (int64_t)r.lo == 0 ? 0 : m;
                if (r.hi < 0) m = bits + (int64_t)r.lo;
            }
            n = m;
        } else {
            n = (int64_t)wn.lo;
        }
        W x = w_of(a);
        W r;
        if (op == OP_SHL) {
            r = w_from_u(x.lo << n);
        } else if (is_unsigned(p) || p == RT_BYTE) {
            r = w_from_u(x.lo >> n);
        } else {
            r = w_from_i((int64_t)x.lo >> n);
        }
        *out = make_int_w(r, p);
        return ST_OK;
    }
    if (!rt_is_num_tag(a.tag) || !rt_is_num_tag(b.tag)) return rt_internal("arithmetic on these values");
    uint8_t p = common_numeric(a.tag, b.tag);
    if (!p) p = a.tag;
    if (is_float_tag(p)) {
        if (p == RT_F32) {
            float x = rt_num_to(a, RT_F32).v.f32, y = rt_num_to(b, RT_F32).v.f32, r;
            switch (op) {
            case OP_ADD: r = x + y; break;
            case OP_SUB: r = x - y; break;
            case OP_MUL: r = x * y; break;
            case OP_DIV: r = x / y; break;
            default: r = fmodf(x, y); break;
            }
            *out = rv_f32(r);
            return ST_OK;
        }
        double x = as_f64(a), y = as_f64(b), r;
        switch (op) {
        case OP_ADD: r = x + y; break;
        case OP_SUB: r = x - y; break;
        case OP_MUL: r = x * y; break;
        case OP_DIV: r = x / y; break;
        default: r = fmod(x, y); break;
        }
        *out = rv_f64(r);
        return ST_OK;
    }
    W x = w_of(a), y = w_of(b), r;
    switch (op) {
    case OP_ADD: r = w_add(x, y); break;
    case OP_SUB: r = w_sub(x, y); break;
    case OP_MUL:
        r = w_mul(x, y);
        if (r.hi < 0 && !w_neg_p(x) && !w_neg_p(y) && !rt_release) {
            /* ui64 * ui64 ab 2^127: für die Meldung ohne Vorzeichen gelesen */
            char t[64];
            mag_text((uint64_t)r.hi, r.lo, 0, t);
            return rt_fatal("OverflowError", "Overflow: %s is outside the range of %s", t, prim_name(p));
        }
        break;
    case OP_DIV: case OP_REM: {
        if (y.lo == 0 && y.hi == 0) return rt_fatal("DivisionError", "Division by zero");
        W q, m;
        w_divrem(x, y, &q, &m);
        r = op == OP_DIV ? q : m;
        break;
    }
    case OP_AND: r.lo = x.lo & y.lo; r.hi = x.hi & y.hi; *out = make_int_w(r, p); return ST_OK;
    case OP_OR: r.lo = x.lo | y.lo; r.hi = x.hi | y.hi; *out = make_int_w(r, p); return ST_OK;
    case OP_XOR: r.lo = x.lo ^ y.lo; r.hi = x.hi ^ y.hi; *out = make_int_w(r, p); return ST_OK;
    default: return rt_internal("Operator");
    }
    return int_result(out, r, p);
}

int rt_neg(rv* out, rv a) {
    if (a.tag == RT_F32) { *out = rv_f32(-a.v.f32); return ST_OK; }
    if (a.tag == RT_F64) { *out = rv_f64(-a.v.f); return ST_OK; }
    uint8_t p = rt_is_int_tag(a.tag) ? a.tag : RT_I32;
    return int_result(out, w_negate(w_of(a)), p);
}

rv rt_bitnot(rv a) {
    uint8_t p = rt_is_int_tag(a.tag) ? a.tag : (a.tag == RT_BYTE ? RT_BYTE : RT_I32);
    W w = w_of(a);
    w.lo = ~w.lo;
    w.hi = ~w.hi;
    return make_int_w(w, p);
}

int rt_incdec_slow(rv* out, rv cur, int d) {
    if (cur.tag == RT_I32 && cur.v.i + d >= INT32_MIN && cur.v.i + d <= INT32_MAX) {
        *out = rv_i32((int32_t)(cur.v.i + d));
        return ST_OK;
    }
    if (cur.tag == RT_I64 && !(d > 0 && cur.v.i == INT64_MAX) && !(d < 0 && cur.v.i == INT64_MIN)) {
        *out = rv_i64(cur.v.i + d);
        return ST_OK;
    }
    uint8_t p = rt_is_int_tag(cur.tag) ? cur.tag : RT_I32;
    W w = rt_is_int_tag(cur.tag) ? w_of(cur) : w_from_i(0);
    return int_result(out, w_add(w, w_from_i(d)), p);
}

static int sort_compare(int* out, rv a, rv b);

/* M63 (R-4.50): Ein geteilter Wert vergleicht und hasht sich wie sein Inhalt; die Identität fragt
 * same. Die Zelle ist dabei gesperrt wie ein Objekt (rt_lent_call). op: 0 ==, 1 Reihenfolge,
 * 2 Hashwert von a (an *hash) */
static int in_cells(int* out, int64_t* hash, rv a, rv b, int op) {
    RObj* x = rt_unlent(a) ? rv_o(a) : NULL;
    if (x) x->lock = 1;
    RObj* y = rt_unlent(b) ? rv_o(b) : NULL;
    if (y) y->lock = 1;
    rv p = rt_open(a), q = rt_open(b);
    int st = op == 2 ? rt_hash(hash, p) : op == 1 ? rt_compare_slow(out, p, q) : rt_equal_slow(out, p, q);
    if (y) y->lock = 0;
    if (x) x->lock = 0;
    return st;
}

int rt_equal_slow(int* out, rv a, rv b) {
    if (rt_is_cell(a) || rt_is_cell(b)) return in_cells(out, NULL, a, b, 0);
    if (a.tag == b.tag && ((a.tag >= RT_I8 && a.tag <= RT_I64) || a.tag == RT_CHAR || a.tag == RT_BOOL || a.tag == RT_BYTE || (a.tag >= RT_U8 && a.tag <= RT_U64))) {
        *out = a.v.i == b.v.i;
        return ST_OK;
    }
    if (a.tag == RT_ENUM && b.tag == RT_ENUM) {
        *out = a.x == b.x && a.v.i == b.v.i;
        return ST_OK;
    }
    if (a.tag == RT_NULL || b.tag == RT_NULL) { *out = a.tag == b.tag; return ST_OK; }
    if (a.tag == RT_BOOL && b.tag == RT_BOOL) { *out = a.v.i == b.v.i; return ST_OK; }
    if (a.tag == RT_CHAR && b.tag == RT_CHAR) { *out = a.v.u == b.v.u; return ST_OK; }
    if (a.tag == RT_BYTE && b.tag == RT_BYTE) { *out = a.v.u == b.v.u; return ST_OK; }
    if (a.tag == RT_STR && b.tag == RT_STR) {
        RStr* x = rt_s(a);
        RStr* y = rt_s(b);
        *out = x->len == y->len && memcmp(x->data, y->data, (size_t)x->len) == 0;
        return ST_OK;
    }
    if ((a.tag == RT_ENUM || a.tag == RT_ENUMD) && (b.tag == RT_ENUM || b.tag == RT_ENUMD)) {
        int32_t da = a.tag == RT_ENUM ? a.x : ((RAgg*)a.v.p)->def, db = b.tag == RT_ENUM ? b.x : ((RAgg*)b.v.p)->def;
        int64_t ia = a.tag == RT_ENUM ? a.v.i : ((RAgg*)a.v.p)->idx, ib = b.tag == RT_ENUM ? b.v.i : ((RAgg*)b.v.p)->idx;
        *out = da == db && ia == ib;
        return ST_OK;
    }
    if (a.tag == RT_TUP && b.tag == RT_TUP) {
        /* M50 (R-4.50): Elemente von links mit ==, Ende beim ersten Unterschied */
        int32_t n = rt_tup_n(a);
        int oa = 0, ob = 0;
        const RTy* ty = rt_several ? rt_cmp_ty : NULL;
        for (int32_t i = 0; i < n; i++) {
            rv x = tup_peek_next(a, i, &oa), y = tup_peek_next(b, i, &ob);
            if (rt_several) rt_cmp_ty = cmp_elem(ty, i);
            int st = rt_equal(out, x, y);
            if (rt_several) rt_cmp_ty = ty;
            if (st || !*out) return st;
        }
        *out = 1;
        return ST_OK;
    }
    if (a.tag == RT_OBJ) {
        /* R-4.24: a.equals(b); b ist vom Typ T aus Equatable<T>, also nicht immer ein Objekt */
        RObj* o = (RObj*)a.v.p;
        if (!o->cls || !o->cls->equals) { *out = b.tag == RT_OBJ && o == (RObj*)b.v.p; return ST_OK; }
        rv args[1];
        args[0] = rv_view(b);
        rv r;
        const RTy* ty = rt_several ? rt_cmp_ty : NULL;
        int st = rt_lent_call(o->cls->equals, &r, rv_view(a), args, 1);
        if (rt_several) rt_cmp_ty = ty;
        if (st) return st;
        *out = rv_truthy(r);
        return ST_OK;
    }
    if (has_f64(a) && has_f64(b)) {
        uint8_t p = common_numeric(a.tag, b.tag);
        if (!p) p = a.tag;
        if (is_float_tag(p)) *out = as_f64(a) == as_f64(b);
        else *out = w_cmp(w_of(a), w_of(b)) == 0;
        return ST_OK;
    }
    *out = 0;
    return ST_OK;
}

int rt_compare_slow(int* out, rv a, rv b) {
    if (rt_is_cell(a) || rt_is_cell(b)) return in_cells(out, NULL, a, b, 1);
    if (a.tag == b.tag && a.tag >= RT_I8 && a.tag <= RT_I64) {
        *out = a.v.i < b.v.i ? -1 : a.v.i > b.v.i;
        return ST_OK;
    }
    if (a.tag == RT_CHAR && b.tag == RT_CHAR) { *out = a.v.u < b.v.u ? -1 : a.v.u > b.v.u; return ST_OK; }
    if (a.tag == RT_BYTE && b.tag == RT_BYTE) { *out = a.v.u < b.v.u ? -1 : a.v.u > b.v.u; return ST_OK; }
    if (a.tag == RT_STR && b.tag == RT_STR) {
        RStr* x = rt_s(a);
        RStr* y = rt_s(b);
        int64_t n = x->len < y->len ? x->len : y->len;
        int c = memcmp(x->data, y->data, (size_t)n);
        if (c == 0) c = x->len < y->len ? -1 : x->len > y->len;
        *out = c < 0 ? -1 : c > 0;
        return ST_OK;
    }
    if (a.tag == RT_TUP && b.tag == RT_TUP) {
        /* M50 (R-4.50): lexikographisch nach compareTo der Elemente (Gleitkomma nach R-13.7) */
        int32_t n = rt_tup_n(a);
        int oa = 0, ob = 0;
        int32_t i = 0;
        if (a.y && a.y == b.y) {
            /* M51: gleiche Gestalt: rohe ganzzahlige Elemente (auch char und byte) direkt
             * vergleichen, wie rt_compare es für zwei Werte derselben Art täte */
            uint32_t code = (uint32_t)a.y;
            const char* pa = (const char*)a.v.p;
            const char* pb = (const char*)b.v.p;
            for (; i < n; i++) {
                int k = RT_SHP_K(code, i);
                if (!k || k + 3 == RT_BOOL || k + 3 == RT_F32 || k + 3 == RT_F64) break;
                int64_t x = *(const int64_t*)(pa + oa), y = *(const int64_t*)(pb + oa);
                oa += 8;
                if (x == y) continue;
                if (k + 3 >= RT_I8 && k + 3 <= RT_I64) *out = x < y ? -1 : 1;
                else *out = (uint64_t)x < (uint64_t)y ? -1 : 1;
                return ST_OK;
            }
            ob = oa;
        }
        const RTy* ty = rt_several ? rt_cmp_ty : NULL;
        for (; i < n; i++) {
            rv x = tup_peek_next(a, i, &oa), y = tup_peek_next(b, i, &ob);
            if (rt_several) rt_cmp_ty = cmp_elem(ty, i);
            int st = sort_compare(out, x, y);
            if (rt_several) rt_cmp_ty = ty;
            if (st || *out) return st;
        }
        *out = 0;
        return ST_OK;
    }
    if (a.tag == RT_OBJ) {
        RObj* o = (RObj*)a.v.p;
        if (!o->cls) return rt_internal("comparison of vectors");
        if (!o->cls->compare) return rt_internal("compareTo is missing");
        rv args[1];
        args[0] = rv_view(b);
        rv r;
        const RTy* ty = rt_several ? rt_cmp_ty : NULL;
        int st = rt_lent_call(o->cls->compare, &r, rv_view(a), args, 1);
        if (rt_several) rt_cmp_ty = ty;
        if (st) return st;
        W w = w_of(r);
        *out = w_neg_p(w) ? -1 : (w.lo != 0 || w.hi != 0);
        return ST_OK;
    }
    uint8_t pa = rt_is_num_tag(a.tag) ? a.tag : RT_I32, pb = rt_is_num_tag(b.tag) ? b.tag : RT_I32;
    uint8_t p = common_numeric(pa, pb);
    if (!p) p = pa;
    if (is_float_tag(p)) {
        double x = as_f64(a), y = as_f64(b);
        *out = x < y ? -1 : x > y ? 1 : 0;
    } else {
        *out = w_cmp(w_of(a), w_of(b));
    }
    return ST_OK;
}

static int int_range(uint8_t p, W* lo, W* hi) {
    switch (p) {
    case RT_I8: *lo = w_from_i(-128); *hi = w_from_i(127); return 1;
    case RT_I16: *lo = w_from_i(-32768); *hi = w_from_i(32767); return 1;
    case RT_I32: *lo = w_from_i(INT32_MIN); *hi = w_from_i(INT32_MAX); return 1;
    case RT_I64: *lo = w_from_i(INT64_MIN); *hi = w_from_i(INT64_MAX); return 1;
    case RT_U8: *lo = w_from_i(0); *hi = w_from_u(255); return 1;
    case RT_U16: *lo = w_from_i(0); *hi = w_from_u(65535); return 1;
    case RT_U32: *lo = w_from_i(0); *hi = w_from_u(0xffffffffu); return 1;
    case RT_U64: *lo = w_from_i(0); *hi = w_from_u(UINT64_MAX); return 1;
    default: return 0;
    }
}

rv rt_minmax(uint8_t tag, int max) {
    /* Gleitkomma: der kleinste und der größte endliche Wert (R-13.11) */
    /* M36 (R-13.101): 2 NAN, 3 INFINITY, 4 NEGATIVE_INFINITY, 5 EPSILON */
    if (max >= 2 && (tag == RT_F32 || tag == RT_F64)) {
        double x = max == 2 ? (double)NAN : max == 3 ? HUGE_VAL : max == 4 ? -HUGE_VAL : tag == RT_F32 ? (double)FLT_EPSILON : DBL_EPSILON;
        return tag == RT_F32 ? rv_f32((float)x) : rv_f64(x);
    }
    if (tag == RT_F32) return rv_f32(max ? FLT_MAX : -FLT_MAX);
    if (tag == RT_F64) return rv_f64(max ? DBL_MAX : -DBL_MAX);
    W lo, hi;
    int_range(tag, &lo, &hi);
    return make_int_w(max ? hi : lo, tag);
}

static int64_t variant_value(const REnumDef* d, int64_t i) { return d->values ? d->values[i] : i; }

int rt_cast_enum(rv* out, rv v, int32_t def) {
    const REnumDef* d = rt_enums[def];
    W n = rt_is_int_tag(v.tag) ? w_of(v) : w_from_i(-1);
    for (int i = 0; i < d->nvariants; i++) {
        if (w_cmp(w_from_i(variant_value(d, i)), n) == 0) {
            *out = rv_enum(def, i);
            return ST_OK;
        }
    }
    char t[64];
    w_text(n, t);
    return rt_fatal("CastError", "%s is not a value of %s", t, d->name);
}

int rt_cast_prim(rv* out, rv v, uint8_t p) {
    if (v.tag == RT_ENUM || v.tag == RT_ENUMD) {
        int32_t def = v.tag == RT_ENUM ? v.x : ((RAgg*)v.v.p)->def;
        int64_t idx = v.tag == RT_ENUM ? v.v.i : ((RAgg*)v.v.p)->idx;
        return rt_cast_prim(out, rv_i64(variant_value(rt_enums[def], idx)), p);
    }
    if (v.tag == RT_CHAR) return rt_cast_prim(out, rv_uint(v.v.u, RT_U32), p);
    if (v.tag == RT_BYTE) { *out = make_int_w(w_from_u(v.v.u), p); return ST_OK; }
    if (p == RT_CHAR) {
        W n = rt_is_int_tag(v.tag) ? w_of(v) : w_from_i(-1);
        if (n.hi != 0 || n.lo > 0x10ffff || (n.lo >= 0xd800 && n.lo <= 0xdfff)) {
            char t[64];
            w_text(n, t);
            return rt_fatal("CastError", "%s is not a Unicode character", t);
        }
        *out = rv_char((uint32_t)n.lo);
        return ST_OK;
    }
    if (p == RT_BYTE) { *out = rv_byte((uint8_t)w_of(v).lo); return ST_OK; }
    if (p == RT_F32 || p == RT_F64) { *out = rt_num_to(v, p); return ST_OK; }
    W lo, hi;
    if (int_range(p, &lo, &hi)) {
        if (is_float_tag(v.tag)) {
            double x = as_f64(v);
            double t = trunc(x);
            if (x != x || t < w_to_f64(lo) || t > w_to_f64(hi) || (p == RT_I64 && t >= 9223372036854775808.0) || (p == RT_U64 && t >= 18446744073709551616.0)) {
                if (!rt_release) {
                    Buf b = { 0 };
                    float_text(&b, x, 0);
                    int st = rt_fatal("CastError", "%s is outside the range of %s", b.p, prim_name(p));
                    xfree(b.p);
                    return st;
                }
                *out = make_int_w(x != x ? w_from_i(0) : x < 0 ? lo : hi, p);
                return ST_OK;
            }
            W w;
            if (t < 0) w = w_from_i((int64_t)t);
            else w = w_from_u((uint64_t)t);
            *out = make_int_w(w, p);
            return ST_OK;
        }
        W n = w_of(v);
        if ((w_cmp(n, lo) < 0 || w_cmp(n, hi) > 0) && !rt_release) {
            char t[64];
            w_text(n, t);
            return rt_fatal("CastError", "%s is outside the range of %s", t, prim_name(p));
        }
        *out = make_int_w(n, p);
        return ST_OK;
    }
    *out = v;
    return ST_OK;
}

/* Literale */
rv rt_int_lit(const char* text, int negative, uint8_t tag) {
    W v = w_from_i(0);
    const char* s = text;
    int hex = s[0] == '0' && s[1] == 'x';
    if (hex) s += 2;
    for (; *s; s++) {
        if (*s == '_') continue;
        int d;
        if (*s >= '0' && *s <= '9') d = *s - '0';
        else if (*s >= 'a' && *s <= 'f') d = *s - 'a' + 10;
        else if (*s >= 'A' && *s <= 'F') d = *s - 'A' + 10;
        else break;
        v = w_add(w_mul(v, w_from_i(hex ? 16 : 10)), w_from_i(d));
    }
    if (negative) v = w_negate(v);
    if (!tag) tag = w_fits(v, RT_I32) ? RT_I32 : RT_I64;
    return make_int_w(v, tag);
}

/* ================================================================ Ausgabe */

int rt_print(rv v) {
    Buf b = { 0 };
    text_of(&b, v);
    buf_str(&b, "\n");
    std_write(0, b.p, b.n);
    xfree(b.p);
    return out_check();
}

/* ================================================================ Eingebaute Methoden */

static int64_t argi(rv* a, int i) { return rt_is_int_tag(a[i].tag) ? (int64_t)w_of(a[i]).lo : 0; }

/* Suche nach Knuth, Morris und Pratt in O(n + pn): erstes Vorkommen von pat in s oder -1; mit
 * back das letzte (beide Texte rückwärts gelesen) */
static int64_t find_kmp(const char* s, int64_t n, const char* pat, int64_t pn, int back) {
#define S_AT(i) (back ? s[n - 1 - (i)] : s[i])
#define P_AT(k) (back ? pat[pn - 1 - (k)] : pat[k])
    int64_t* fail = (int64_t*)xmalloc(sizeof(int64_t) * (size_t)pn);
    int64_t at = -1;
    fail[0] = 0;
    for (int64_t i = 1, k = 0; i < pn; i++) {
        while (k > 0 && P_AT(i) != P_AT(k)) k = fail[k - 1];
        if (P_AT(i) == P_AT(k)) k++;
        fail[i] = k;
    }
    for (int64_t i = 0, k = 0; i < n && at < 0; i++) {
        while (k > 0 && S_AT(i) != P_AT(k)) k = fail[k - 1];
        if (S_AT(i) == P_AT(k)) k++;
        if (k == pn) at = back ? n - 1 - i : i - pn + 1;
    }
    xfree(fail);
    return at;
#undef S_AT
#undef P_AT
}

/* Länge des gemeinsamen Anfangs von a und b, höchstens n */
static int64_t bytes_common(const char* a, const char* b, int64_t n) {
    int64_t k = 0;
    while (k + 8 <= n) {
        uint64_t x, y;
        memcpy(&x, a + k, 8);
        memcpy(&y, b + k, 8);
        if (x != y) break;
        k += 8;
    }
    while (k < n && a[k] == b[k]) k++;
    return k;
}

/* Verglichene Bytes, bis zu denen sich die einfache Suche lohnt, wenn sie um moved Stellen
 * weitergekommen ist; darüber (viele lange Teiltreffer) übernimmt find_kmp */
#define FIND_WORK(moved) (4 * (moved) + 256)

/* erstes Vorkommen von pat in den n Bytes ab s, das ab der Stelle from beginnt, oder -1 */
static int64_t bytes_find(const char* s, int64_t n, const char* pat, int64_t pn, int64_t from) {
    if (pn == 0) return from <= n ? from : -1;
    int64_t work = 0;
    for (int64_t i = from; i + pn <= n; i++) {
        const char* p = (const char*)memchr(s + i, pat[0], (size_t)(n - pn - i + 1));
        if (!p) return -1;
        i = p - s;
        int64_t k = bytes_common(p, pat, pn);
        if (k == pn) return i;
        work += k;
        if (work > FIND_WORK(i - from)) {
            int64_t at = find_kmp(p + 1, n - i - 1, pat, pn, 0);
            return at < 0 ? -1 : i + 1 + at;
        }
    }
    return -1;
}

/* letztes Vorkommen, das an oder vor der Stelle last beginnt, oder -1 */
static int64_t bytes_find_last(const char* s, int64_t n, const char* pat, int64_t pn, int64_t last) {
    if (last > n - pn) last = n - pn;
    if (pn == 0) return last;
    int64_t work = 0;
    for (int64_t i = last; i >= 0; i--) {
        if (s[i] != pat[0]) continue;
        int64_t k = bytes_common(s + i, pat, pn);
        if (k == pn) return i;
        work += k;
        if (work > FIND_WORK(last - i)) return find_kmp(s, i - 1 + pn, pat, pn, 1);
    }
    return -1;
}

static int64_t str_find64(RStr* s, RStr* pat, int64_t from) {
    return bytes_find(s->data, s->len, pat->data, pat->len, from);
}

static int64_t chars_before(RStr* s, int64_t byte) {
    int64_t n = 0;
    for (int64_t i = 0; i < byte; i++)
        if (((unsigned char)s->data[i] & 0xc0) != 0x80) n++;
    return n;
}

/* Schluss-Sigma (str::to_lowercase in Rust): Ist vor dem Sigma, über ignorierbare Zeichen
 * hinweg, ein Buchstabe mit Groß-/Kleinschreibung und danach keiner? */
static int sigma_final(RStr* s, int64_t at, int64_t after) {
    int64_t i = at;
    int before = 0;
    while (i > 0) {
        int64_t p = i - 1;
        while (p > 0 && ((unsigned char)s->data[p] & 0xc0) == 0x80) p--;
        uint32_t c;
        utf8_dec(s->data, s->len, p, &c);
        i = p;
        if (u_is_ignorable(c)) continue;
        before = u_is_cased(c);
        break;
    }
    if (!before) return 0;
    i = after;
    while (i < s->len) {
        uint32_t c;
        int k = utf8_dec(s->data, s->len, i, &c);
        i += k;
        if (u_is_ignorable(c)) continue;
        return !u_is_cased(c);
    }
    return 1;
}

static rv map_case(RStr* s, int upper) {
    Buf b = { 0 };
    buf_str(&b, "");
    int64_t i = 0;
    while (i < s->len) {
        uint32_t c;
        int64_t at = i;
        int k = utf8_dec(s->data, s->len, i, &c);
        i += k;
        char t[4];
        if (!upper && c == 0x3a3) {
            int n = utf8_enc(sigma_final(s, at, i) ? 0x3c2 : 0x3c3, t);
            buf_add(&b, t, n);
            continue;
        }
        const uint32_t* m = upper ? u_map(u_upmap, U_UPMAP_N, c) : u_map(u_lowmap, U_LOWMAP_N, c);
        if (!m) {
            buf_add(&b, s->data + at, k);
            continue;
        }
        for (int j = 0; j < 3 && m[j]; j++) {
            int n = utf8_enc(m[j], t);
            buf_add(&b, t, n);
        }
    }
    return buf_take(&b);
}

static int vec_method(rv* out, RObj* o, int id, int n, rv* args);

/* M36: Basis 2 bis 36 aus einem Argument, sonst ArgumentException */
static int radix_arg(rv a, int64_t* radix) {
    W w = w_of(a);
    if (w_neg_p(w) || w.hi || w.lo < 2 || w.lo > 36) {
        char t[64], m[128];
        w_text(w, t);
        snprintf(m, sizeof m, "Base outside 2 to 36: %s", t);
        return rt_throw_std("cres.core.ArgumentException", m);
    }
    *radix = (int64_t)w.lo;
    return ST_OK;
}

/* Ziffernwert eines Zeichens (0-9, a-z, A-Z), sonst -1 */
static int digit_of(uint32_t c) {
    if (c >= '0' && c <= '9') return (int)(c - '0');
    if (c >= 'a' && c <= 'z') return (int)(c - 'a') + 10;
    if (c >= 'A' && c <= 'Z') return (int)(c - 'A') + 10;
    return -1;
}

static int int_bits(uint8_t t) {
    switch (t) {
    case RT_I8: case RT_U8: return 8;
    case RT_I16: case RT_U16: return 16;
    case RT_I32: case RT_U32: return 32;
    default: return 64;
    }
}

/* Namen der eingebauten Methoden nach Nummer (BM_…, cres_rt.h) */
static const char* const bm_names[BM_COUNT] = {
    "?",
#define BM_X(x) #x,
    BM_LIST(BM_X)
#undef BM_X
};

/* Nummer zum Namen; 0, wenn die Methode nicht eingebaut ist */
int rt_bm_id(const char* name) {
    for (int i = 1; i < BM_COUNT; i++)
        if (!strcmp(bm_names[i], name)) return i;
    return 0;
}

/* frühere Schnittstelle mit dem Namen (erzeugter Code vor M7) */
int rt_builtin_method(rv* out, rv recv, const char* name, int n, rv* args) {
    int id = rt_bm_id(name);
    if (!id) return rt_fatal("InternalError", "method %s", name);
    return rt_bm(out, recv, id, n, args);
}

/* Eingebaute Methode nach Nummer (M7: der Generator setzt die Nummer ein, kein Namensvergleich) */
int rt_vec_swap(rv recv, int64_t i, int64_t j) {
    if (recv.tag == RT_OBJ && !((RObj*)recv.v.p)->cls) {
        RObj* o = (RObj*)recv.v.p;
        int64_t len = o->len;
        if (i < 0 || i >= len) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)i, (long long)len);
        if (j < 0 || j >= len) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)j, (long long)len);
        vec_swap_at(o, i, j);
        return ST_OK;
    }
    rv args[2] = { rn_box(i, RT_I64), rn_box(j, RT_I64) };
    rv out;
    return rt_bm(&out, recv, BM_swap, 2, args);
}

int rt_bm(rv* out, rv recv, int id, int n, rv* args) {
    const char* name = bm_names[id];
    if (recv.tag == RT_STR) {
        RStr* st = rt_s(recv);
        if ((id == BM_toString)) { *out = recv; return ST_OK; }
        if ((id == BM_trim)) {
            int64_t a = 0, b = st->len;
            while (a < b) {
                uint32_t c;
                int k = utf8_dec(st->data, st->len, a, &c);
                if (!u_is_whitespace(c)) break;
                a += k;
            }
            while (b > a) {
                int64_t p = b - 1;
                while (p > a && ((unsigned char)st->data[p] & 0xc0) == 0x80) p--;
                uint32_t c;
                utf8_dec(st->data, st->len, p, &c);
                if (!u_is_whitespace(c)) break;
                b = p;
            }
            *out = rt_str_from(st->data + a, b - a);
            return ST_OK;
        }
        if ((id == BM_toUpper)) { *out = map_case(st, 1); return ST_OK; }
        if ((id == BM_toLower)) { *out = map_case(st, 0); return ST_OK; }
        /* M36 (R-13.98): Kürzen an einer Seite, Leertest, Zeichen als Vektor */
        if ((id == BM_trimStart)) {
            int64_t a = 0;
            while (a < st->len) {
                uint32_t c;
                int k = utf8_dec(st->data, st->len, a, &c);
                if (!u_is_whitespace(c)) break;
                a += k;
            }
            *out = rt_str_from(st->data + a, st->len - a);
            return ST_OK;
        }
        if ((id == BM_trimEnd)) {
            int64_t b = st->len;
            while (b > 0) {
                int64_t p = b - 1;
                while (p > 0 && ((unsigned char)st->data[p] & 0xc0) == 0x80) p--;
                uint32_t c;
                utf8_dec(st->data, st->len, p, &c);
                if (!u_is_whitespace(c)) break;
                b = p;
            }
            *out = rt_str_from(st->data, b);
            return ST_OK;
        }
        if ((id == BM_isEmpty)) { *out = rv_bool(st->len == 0); return ST_OK; }
        if ((id == BM_chars)) {
            RObj* v = rt_vec_new(st->len > 4 ? st->len : 4);
            int64_t i = 0;
            while (i < st->len) {
                uint32_t c;
                i += utf8_dec(st->data, st->len, i, &c);
                rt_vec_push(v, rv_char(c));
            }
            *out = rv_obj(v, F_OWN);
            return ST_OK;
        }
        if ((id == BM_equalsIgnoreCase) || (id == BM_compareIgnoreCase)) {
            /* Zeichen für Zeichen nach char.toLower() (R-13.12), ohne Sprachregeln */
            RStr* other = rt_s(args[0]);
            int64_t i = 0, j = 0;
            int ord = 0;
            while (!ord) {
                if (i >= st->len || j >= other->len) {
                    ord = i < st->len ? 1 : j < other->len ? -1 : 0;
                    break;
                }
                uint32_t a, b;
                i += utf8_dec(st->data, st->len, i, &a);
                j += utf8_dec(other->data, other->len, j, &b);
                a = u_to_lower(a);
                b = u_to_lower(b);
                ord = a < b ? -1 : a > b ? 1 : 0;
            }
            *out = (id == BM_equalsIgnoreCase) ? rv_bool(ord == 0) : rv_i32(ord);
            return ST_OK;
        }
        RStr* a0 = n > 0 ? rt_s(args[0]) : NULL;
        if ((id == BM_lastIndexOf)) {
            /* letzter Treffer, der an oder vor der Startstelle (in Zeichen) beginnt */
            int64_t limit = st->len;
            if (n > 1) {
                int64_t a = argi(args, 1), nc = rt_str_chars(st);
                if (w_neg_p(w_of(args[1])) || a > nc) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)a, (long long)nc);
                limit = char_pos(st, a);
            }
            int64_t p = bytes_find_last(st->data, st->len, a0->data, a0->len, limit);
            *out = p < 0 ? rv_null() : rv_i64(chars_before(st, p));
            return ST_OK;
        }
        if ((id == BM_startsWith)) { *out = rv_bool(a0->len <= st->len && memcmp(st->data, a0->data, (size_t)a0->len) == 0); return ST_OK; }
        if ((id == BM_endsWith)) { *out = rv_bool(a0->len <= st->len && memcmp(st->data + st->len - a0->len, a0->data, (size_t)a0->len) == 0); return ST_OK; }
        if ((id == BM_contains)) { *out = rv_bool(str_find64(st, a0, 0) >= 0); return ST_OK; }
        if ((id == BM_indexOf)) {
            int64_t from = 0;
            if (n > 1) {
                /* Startstelle in Zeichen (R-13.12) */
                int64_t a = argi(args, 1), nc = rt_str_chars(st);
                if (w_neg_p(w_of(args[1])) || a > nc) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)a, (long long)nc);
                from = char_pos(st, a);
            }
            int64_t p = str_find64(st, a0, from);
            *out = p < 0 ? rv_null() : rv_i64(chars_before(st, p));
            return ST_OK;
        }
        if ((id == BM_replace)) {
            RStr* to = rt_s(args[1]);
            Buf b = { 0 };
            if (a0->len == 0) {
                int64_t i = 0;
                buf_add(&b, to->data, to->len);
                while (i < st->len) {
                    uint32_t c;
                    int k = utf8_dec(st->data, st->len, i, &c);
                    buf_add(&b, st->data + i, k);
                    buf_add(&b, to->data, to->len);
                    i += k;
                }
            } else {
                int64_t i = 0;
                for (;;) {
                    int64_t p = str_find64(st, a0, i);
                    if (p < 0) break;
                    buf_add(&b, st->data + i, p - i);
                    buf_add(&b, to->data, to->len);
                    i = p + a0->len;
                }
                buf_add(&b, st->data + i, st->len - i);
            }
            *out = buf_take(&b);
            return ST_OK;
        }
        if ((id == BM_substring)) {
            int64_t a = argi(args, 0), b = argi(args, 1), nc = rt_str_chars(st);
            if (a < 0 || b < a || b > nc) return rt_fatal("IndexError", "Range %lld..%lld is outside 0..%lld", (long long)a, (long long)b, (long long)nc);
            int64_t pa = char_pos(st, a), pb = char_pos(st, b);
            *out = rt_str_from(st->data + pa, pb - pa);
            return ST_OK;
        }
        if ((id == BM_split)) {
            RObj* v = rt_vec_new(4);
            if (a0->len == 0) {
                rt_vec_push(v, rt_str_c(""));
                int64_t i = 0;
                while (i < st->len) {
                    uint32_t c;
                    int k = utf8_dec(st->data, st->len, i, &c);
                    rt_vec_push(v, rt_str_from(st->data + i, k));
                    i += k;
                }
                rt_vec_push(v, rt_str_c(""));
            } else {
                int64_t i = 0;
                for (;;) {
                    int64_t p = str_find64(st, a0, i);
                    if (p < 0) break;
                    rt_vec_push(v, rt_str_from(st->data + i, p - i));
                    i = p + a0->len;
                }
                rt_vec_push(v, rt_str_from(st->data + i, st->len - i));
            }
            *out = rv_obj(v, F_OWN);
            return ST_OK;
        }
        if ((id == BM_bytes)) {
            RObj* v = vec_of_bytes(st->data, st->len);
            *out = rv_obj(v, F_OWN);
            return ST_OK;
        }
        if ((id == BM_byteAt)) {
            int64_t i = argi(args, 0);
            if (w_neg_p(w_of(args[0])) || i >= st->len) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)(w_neg_p(w_of(args[0])) ? (int64_t)w_of(args[0]).lo : i), (long long)st->len);
            *out = rv_byte((uint8_t)st->data[i]);
            return ST_OK;
        }
        return rt_fatal("InternalError", "string.%s", name);
    }
    if (recv.tag == RT_CHAR) {
        uint32_t c = (uint32_t)recv.v.u;
        if ((id == BM_toString)) { *out = rt_text(recv); return ST_OK; }
        if ((id == BM_isLetter)) { *out = rv_bool(u_is_alpha(c)); return ST_OK; }
        if ((id == BM_isDigit)) { *out = rv_bool(u_is_digit(c)); return ST_OK; }
        if ((id == BM_isWhitespace)) { *out = rv_bool(u_is_whitespace(c)); return ST_OK; }
        if ((id == BM_isUpper)) { *out = rv_bool(u_is_upper(c)); return ST_OK; }
        if ((id == BM_isLower)) { *out = rv_bool(u_is_lower(c)); return ST_OK; }
        if ((id == BM_toUpper)) { *out = rv_char(u_to_upper(c)); return ST_OK; }
        if ((id == BM_toLower)) { *out = rv_char(u_to_lower(c)); return ST_OK; }
        if ((id == BM_digitValue)) {
            int64_t radix;
            int st = radix_arg(args[0], &radix);
            if (st) return st;
            int d = digit_of(c);
            *out = d >= 0 && d < radix ? rv_i32(d) : rv_null();
            return ST_OK;
        }
        return rt_fatal("InternalError", "char.%s", name);
    }
    if ((id == BM_partitionPoint) && (recv.tag == RT_OBJ || recv.tag == RT_SLICE)) {
        /* binäre Suche wie im Interpreter: erste Position, an der das Prädikat falsch ist */
        int64_t start, end;
        RObj* v = rt_span(recv, &start, &end);
        int64_t lo = start, hi = end;
        while (lo < hi) {
            int64_t mid = lo + (hi - lo) / 2;
            if (mid >= v->len) return rt_fatal("IndexError", "Invalid range for partitionPoint");
            rv a1[1];
            a1[0] = rt_vec_view(v, mid);
            rv r;
            int st = rt_call_value(&r, args[0], a1);
            if (st) return st;
            if (rv_truthy(r)) lo = mid + 1;
            else hi = mid;
        }
        *out = rv_i64(lo - start);
        return ST_OK;
    }
    if (recv.tag == RT_OBJ && !((RObj*)recv.v.p)->cls) return vec_method(out, (RObj*)recv.v.p, id, n, args);
    /* M37 (R-13.106): isEmpty und lastIndexOf an einem Bereich; die Position zählt ab seinem Anfang */
    if (recv.tag == RT_SLICE && (id == BM_isEmpty)) { *out = rv_bool(rt_slice_len(recv) == 0); return ST_OK; }
    if (recv.tag == RT_SLICE && (id == BM_lastIndexOf)) {
        int64_t start, end;
        RObj* v = rt_span(recv, &start, &end);
        for (int64_t i = end - 1; i >= start; i--) {
            if (i >= v->len) continue;
            int eq;
            int st = rt_equal(&eq, rt_vec_view(v, i), args[0]);
            if (st) return st;
            if (eq) { *out = rv_i64(i - start); return ST_OK; }
        }
        *out = rv_null();
        return ST_OK;
    }
    if (recv.tag == RT_SLICE) return rt_fatal("InternalError", "method %s on a range", name);
    if ((id == BM_toString) && n > 0 && rt_is_int_tag(recv.tag)) {
        /* M36 (R-13.101): Ziffern zur Basis 2 bis 36, kleine Buchstaben, kein Präfix */
        int64_t radix;
        int st = radix_arg(args[0], &radix);
        if (st) return st;
        W w = w_of(recv);
        int neg = w_neg_p(w);
        uint64_t mag = neg ? (uint64_t)0 - w.lo : w.lo;
        char t[72];
        int k = 71;
        t[k] = 0;
        do {
            t[--k] = "0123456789abcdefghijklmnopqrstuvwxyz"[mag % (uint64_t)radix];
            mag /= (uint64_t)radix;
        } while (mag);
        if (neg) t[--k] = '-';
        *out = rt_str_c(t + k);
        return ST_OK;
    }
    if ((id == BM_toString)) { *out = rt_text(recv); return ST_OK; }
    if ((id == BM_isNaN) || (id == BM_isInfinite) || (id == BM_isFinite)) {
        double x = recv.tag == RT_F32 ? (double)recv.v.f32 : recv.v.f;
        *out = rv_bool((id == BM_isNaN) ? x != x : (id == BM_isInfinite) ? (x == HUGE_VAL || x == -HUGE_VAL) : (x == x && x != HUGE_VAL && x != -HUGE_VAL));
        return ST_OK;
    }
    if ((id == BM_popCount) || (id == BM_leadingZeros) || (id == BM_trailingZeros)) {
        /* auf der Zweierkomplement-Darstellung in der Breite des Typs */
        int bits = int_bits(recv.tag);
        uint64_t u = w_of(recv).lo;
        if (bits < 64) u &= ((uint64_t)1 << bits) - 1;
        int r = 0;
        if ((id == BM_popCount)) {
            for (; u; u &= u - 1) r++;
        } else if ((id == BM_leadingZeros)) {
            for (int i = bits - 1; i >= 0 && !((u >> i) & 1); i--) r++;
        } else {
            for (int i = 0; i < bits && !((u >> i) & 1); i++) r++;
        }
        *out = rv_i32(r);
        return ST_OK;
    }
    if ((id == BM_sign)) {
        W w = w_of(recv);
        *out = make_int_w(w_from_i(w_neg_p(w) ? -1 : (w.lo || w.hi) ? 1 : 0), recv.tag);
        return ST_OK;
    }
    if ((id == BM_abs)) {
        if (recv.tag == RT_F32) { *out = rv_f32(fabsf(recv.v.f32)); return ST_OK; }
        if (recv.tag == RT_F64) { *out = rv_f64(fabs(recv.v.f)); return ST_OK; }
        uint8_t p = rt_is_int_tag(recv.tag) ? recv.tag : RT_I32;
        W w = w_of(recv);
        return int_result(out, w_neg_p(w) ? w_negate(w) : w, p);
    }
    if ((id == BM_tryAdd) || (id == BM_trySub) || (id == BM_tryMul)) {
        W a = w_of(recv), b = w_of(args[0]);
        W result;
        if ((id == BM_tryAdd)) result = w_add(a, b);
        else if ((id == BM_trySub)) result = w_sub(a, b);
        else result = w_mul(a, b);
        *out = w_fits(result, recv.tag) ? make_int_w(result, recv.tag) : rv_null();
        return ST_OK;
    }
    if ((id == BM_min) || (id == BM_max)) {
        /* R-13.11: NaN, sobald ein Wert NaN ist; bei gleichen Werten (auch ±0) der Empfänger */
        int c;
        int st = rt_compare(&c, recv, args[0]);
        if (st) return st;
        int take_recv = id == BM_min ? c <= 0 : c >= 0;
        if (is_float_tag(args[0].tag) && as_f64(args[0]) != as_f64(args[0])) {
            take_recv = is_float_tag(recv.tag) && as_f64(recv) != as_f64(recv);
        }
        *out = take_recv ? recv : args[0];
        return ST_OK;
    }
    return rt_fatal("InternalError", "method %s", name);
}

/* Bytes der Elemente [a, e) eines Vektors an b anhängen. strict: ein Element, das kein byte
 * ist, zählt als 0; sonst die unteren acht Bits des Werts. */
static void vec_bytes_to(Buf* b, const RObj* o, int64_t a, int64_t e, int strict) {
    if (e <= a) return;
    if (o->ek == RT_BYTE || (o->ek && !strict && rt_ek_width(o->ek) == 1)) {
        buf_add(b, (const char*)o->slots + a, e - a);
        return;
    }
    for (int64_t i = a; i < e; i++) {
        rv x = rt_vec_view(o, i);
        char c = (!strict || x.tag == RT_BYTE) ? (char)(uint8_t)x.v.u : 0;
        buf_add(b, &c, 1);
    }
}

/* R-13.16: Vergleich für sort(). Gleitkommazahlen: NaN steht hinter allen Zahlen, zwei NaN
 * sind gleich; sonst der gewöhnliche Dreiwegevergleich. */
static int sort_compare(int* out, rv a, rv b) {
    if (is_float_tag(a.tag) && is_float_tag(b.tag)) {
        double x = as_f64(a), y = as_f64(b);
        int nx = x != x, ny = y != y;
        *out = (nx || ny) ? nx - ny : x < y ? -1 : x > y;
        return ST_OK;
    }
    return rt_compare(out, a, b);
}

/* sort() über Grundwerte einer Art (bool bis u64, M17): Gleiche Schlüssel sind dann gleiche
 * Werte, das Ergebnis ist dasselbe wie beim stabilen Mergesort mit rt_compare, und
 * Vergleiche ohne Rumpf sind nicht beobachtbar. 0: nicht anwendbar, der Vektor bleibt. */
static int sort_plain(RObj* o) {
    int64_t n = o->len;
    rv first = rt_vec_view(o, 0);
    if (first.tag < RT_BOOL || first.tag > RT_U64) return 0;
    for (int64_t i = 0; i < n && !o->ek; i++) {
        rv s = o->slots[i];
        if (s.meta != first.meta || s.x != first.x || s.y != first.y) return 0;
    }
    /* u64 vorzeichenlos: Vorzeichenbit umkehren, dann gilt die Ordnung von int64 */
    uint64_t flip = first.tag == RT_U64 ? 0x8000000000000000ull : 0;
    int64_t* a = (int64_t*)xmalloc(sizeof(int64_t) * (size_t)n * 2);
    int64_t* b = a + n;
    if (o->ek == RT_I64) {
        memcpy(a, o->slots, sizeof(int64_t) * (size_t)n);
    } else if (o->ek) {
        for (int64_t i = 0; i < n; i++) a[i] = (int64_t)((uint64_t)rt_ek_geti(o->slots, o->ek, i) ^ flip);
    } else {
        for (int64_t i = 0; i < n; i++) a[i] = (int64_t)(o->slots[i].v.u ^ flip);
    }
    for (int64_t width = 1; width < n; width *= 2) {
        for (int64_t lo = 0; lo < n; lo += 2 * width) {
            int64_t mid = lo + width < n ? lo + width : n;
            int64_t hi = lo + 2 * width < n ? lo + 2 * width : n;
            int64_t i = lo, j = mid, k = lo;
            while (i < mid && j < hi) b[k++] = a[j] < a[i] ? a[j++] : a[i++];
            while (i < mid) b[k++] = a[i++];
            while (j < hi) b[k++] = a[j++];
        }
        int64_t* t = a; a = b; b = t;
    }
    if (o->ek == RT_I64) {
        memcpy(o->slots, a, sizeof(int64_t) * (size_t)n);
    } else if (o->ek) {
        for (int64_t i = 0; i < n; i++) rt_ek_seti(o->slots, o->ek, i, (int64_t)((uint64_t)a[i] ^ flip));
    } else {
        for (int64_t i = 0; i < n; i++) o->slots[i].v.u = (uint64_t)a[i] ^ flip;
    }
    xfree(a < b ? a : b);
    return 1;
}

static int vec_method(rv* out, RObj* o, int id, int n, rv* args) {
    (void)n;
    const char* name = bm_names[id];
    int64_t len = o->len;
    *out = rv_void();
    if ((id == BM_push)) {
        rt_vec_push(o, args[0]);
        return ST_OK;
    }
    if ((id == BM_insert)) {
        W w = w_of(args[0]);
        int64_t i = (int64_t)w.lo;
        if (w_neg_p(w) || i > len) {
            /* der Wert gehört niemandem mehr */
            int st = rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)i, (long long)(len + 1));
            return rt_combine(st, rt_drop(args[1]));
        }
        vec_reserve(o, len + 1);
        if (o->ek == RT_TUP) {
            if (args[1].tag == RT_TUP && args[1].x == o->tn) {
                size_t es = vec_esize(o);
                memmove((char*)o->slots + es * (size_t)(i + 1), (char*)o->slots + es * (size_t)i, es * (size_t)(len - i));
                tup_store(rt_tup_blk(o, i), o->tn, o->tsc, args[1]);
                o->len++;
                return ST_OK;
            }
            rt_vec_widen(o);
        }
        if (o->ek) {
            int64_t bits;
            if (vec_fit(o, args[1], &bits)) {
                size_t es = vec_esize(o);
                memmove((char*)o->slots + es * (size_t)(i + 1), (char*)o->slots + es * (size_t)i, es * (size_t)(len - i));
                rt_ek_seti(o->slots, o->ek, i, bits);
                o->len++;
                return ST_OK;
            }
            rt_vec_widen(o);
        }
        memmove(o->slots + i + 1, o->slots + i, sizeof(rv) * (size_t)(len - i));
        o->slots[i] = args[1];
        o->len++;
        return ST_OK;
    }
    if ((id == BM_pop)) {
        if (len == 0) return rt_fatal("IndexError", "Cannot pop from an empty vector");
        if (o->ek) {
            o->len--;
            *out = vec_take_at(o, o->len);
            return ST_OK;
        }
        *out = o->slots[--o->len];
        return ST_OK;
    }
    if ((id == BM_remove)) {
        W w = w_of(args[0]);
        int64_t i = (int64_t)w.lo;
        if (w_neg_p(w) || i >= len) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)i, (long long)len);
        if (o->ek) {
            size_t es = vec_esize(o);
            *out = vec_take_at(o, i);
            memmove((char*)o->slots + es * (size_t)i, (char*)o->slots + es * (size_t)(i + 1), es * (size_t)(len - i - 1));
            o->len--;
            return ST_OK;
        }
        *out = o->slots[i];
        memmove(o->slots + i, o->slots + i + 1, sizeof(rv) * (size_t)(len - i - 1));
        o->len--;
        return ST_OK;
    }
    if ((id == BM_clear) && o->ek) {
        /* M33: nichts freizugeben; der Platz bleibt wie bei einem Vektor aus rv klein.
         * M50: die Tupel eines Vektors aus Tupeln nach dem Leeren, wie bei rv */
        rv* elems = o->slots;
        int64_t m = o->len;
        int tn = o->ek == RT_TUP ? o->tn : 0;
        o->slots = (rv*)xmalloc(vec_esize(o) * 4);
        o->len = 0;
        o->cap = 4;
        int st = ST_OK;
        for (int64_t i = 0; i < m && tn; i++) st |= tup_drop_at((char*)elems + (size_t)i * o->tstep, tn, o->tsc);
        xfree(elems);
        return st;
    }
    if ((id == BM_clear)) {
        rv* elems = o->slots;
        int64_t m = o->len;
        o->slots = (rv*)xmalloc(sizeof(rv) * 4);
        o->len = 0;
        o->cap = 4;
        int own_block = elems != (rv*)(o + 1);
        int st = ST_OK;
        for (int64_t i = 0; i < m; i++) st |= rt_drop(elems[i]);
        if (own_block) xfree(elems);
        return st;
    }
    if ((id == BM_first)) { *out = len ? rt_vec_view(o, 0) : rv_null(); return ST_OK; }
    if ((id == BM_last)) { *out = len ? rt_vec_view(o, len - 1) : rv_null(); return ST_OK; }
    if ((id == BM_contains) || (id == BM_indexOf)) {
        int c = (id == BM_contains);
        int64_t from = 0;
        if (!c && n > 1) {
            from = argi(args, 1);
            if (w_neg_p(w_of(args[1])) || from > o->len) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)from, (long long)o->len);
        }
        if (o->ek == RT_BYTE && args[0].tag == RT_BYTE) {
            /* M61: Bytes in einem kompakten Vektor sucht memchr (Zeilenenden in Strömen) */
            const char* base = (const char*)o->slots;
            const char* hit = from < o->len ? (const char*)memchr(base + from, (int)(uint8_t)args[0].v.u, (size_t)(o->len - from)) : NULL;
            if (hit) *out = c ? rv_bool(1) : rv_i64((int64_t)(hit - base));
            else *out = c ? rv_bool(0) : rv_null();
            return ST_OK;
        }
        for (int64_t i = from; i < o->len; i++) {
            int eq;
            int st = rt_equal(&eq, rt_vec_view(o, i), args[0]);
            if (st) return st;
            if (eq) { *out = c ? rv_bool(1) : rv_i64(i); return ST_OK; }
        }
        *out = c ? rv_bool(0) : rv_null();
        return ST_OK;
    }
    /* M36 (R-13.99, R-13.100) */
    if ((id == BM_isEmpty)) { *out = rv_bool(len == 0); return ST_OK; }
    if ((id == BM_lastIndexOf)) {
        for (int64_t i = o->len - 1; i >= 0; i--) {
            if (i >= o->len) continue;
            int eq;
            int st = rt_equal(&eq, rt_vec_view(o, i), args[0]);
            if (st) return st;
            if (eq) { *out = rv_i64(i); return ST_OK; }
        }
        *out = rv_null();
        return ST_OK;
    }
    if ((id == BM_reserve)) {
        W w = w_of(args[0]);
        if (w_neg_p(w)) {
            char t[64];
            snprintf(t, sizeof t, "capacity must be at least 0: %lld", (long long)w.lo);
            return rt_throw_std("cres.core.ArgumentException", t);
        }
        vec_hint(o, w.lo);
        return ST_OK;
    }
    if ((id == BM_swap)) {
        W wi = w_of(args[0]), wj = w_of(args[1]);
        int64_t i = (int64_t)wi.lo, j = (int64_t)wj.lo;
        if (w_neg_p(wi) || i >= len) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)i, (long long)len);
        if (w_neg_p(wj) || j >= len) return rt_fatal("IndexError", "Index %lld is outside 0..%lld", (long long)j, (long long)len);
        vec_swap_at(o, i, j);
        return ST_OK;
    }
    if ((id == BM_append)) {
        /* verschiebt alle Elemente des übergebenen Vektors ans Ende; er wird danach freigegeben */
        RObj* src = (RObj*)args[0].v.p;
        int64_t m = src->len;
        vec_reserve(o, len + m);
        for (int64_t i = 0; i < m; i++) rt_vec_push(o, vec_take_at(src, i));
        src->len = 0;
        return rt_drop(args[0]);
    }
    if ((id == BM_addAll)) {
        /* kopiert die Elemente eines Vektors oder Bereichs (kopierbare Typen, R-13.100) */
        rv v = args[0];
        if (v.tag != RT_OBJ && v.tag != RT_SLICE) return ST_OK;
        int64_t from, to;
        RObj* src = rt_span(v, &from, &to);
        vec_reserve(o, len + (to - from));
        if (o->ek && o->ek != RT_TUP && src->ek == o->ek) {
            /* M62: kompakte Vektoren derselben Art (byte[] an byte[]) in einem Stück; die
             * Elemente besitzen nichts. src->slots erst nach vec_reserve lesen. */
            size_t es = vec_esize(o);
            if (to > from) memmove((char*)o->slots + es * (size_t)len, (char*)src->slots + es * (size_t)from, es * (size_t)(to - from));
            o->len = len + (to - from);
            return ST_OK;
        }
        for (int64_t i = from; i < to; i++) rt_vec_push(o, rt_own_copy(rt_vec_view(src, i)));
        return ST_OK;
    }
    if ((id == BM_sort) || (id == BM_sortBy)) {
        /* stabiles Mergesort von unten über eine Reihenfolge der Indizes, mit denselben
         * Vergleichen in derselben Folge wie im Interpreter (M17); erst am Ende werden die
         * Elemente umgestellt, bei einer Exception bleibt der Vektor unverändert. */
        int by = (id == BM_sortBy);
        int64_t n = o->len;
        if (n < 2) return ST_OK;
        if (!by && sort_plain(o)) return ST_OK;
        int64_t* idx = (int64_t*)xmalloc(sizeof(int64_t) * (size_t)n * 2);
        int64_t* buf = idx + n;
        int st = ST_OK;
        for (int64_t i = 0; i < n; i++) idx[i] = i;
        for (int64_t width = 1; width < n && !st; width *= 2) {
            for (int64_t lo = 0; lo + width < n && !st; ) {
                int64_t mid = lo + width;
                int64_t hi = lo + 2 * width < n ? lo + 2 * width : n;
                int64_t i = lo, j = mid, k = lo;
                while (i < mid && j < hi) {
                    int ord;
                    if (by) {
                        rv a2[2];
                        a2[0] = rt_vec_view(o, idx[i]);
                        a2[1] = rt_vec_view(o, idx[j]);
                        rv r;
                        st = rt_call_value(&r, args[0], a2);
                        if (st) break;
                        W w = w_of(r);
                        ord = w_neg_p(w) ? -1 : (w.lo || w.hi) ? 1 : 0;
                    } else {
                        st = sort_compare(&ord, rt_vec_view(o, idx[i]), rt_vec_view(o, idx[j]));
                        if (st) break;
                    }
                    if (ord == 1) buf[k++] = idx[j++];
                    else buf[k++] = idx[i++];
                }
                if (st) break;
                while (i < mid) buf[k++] = idx[i++];
                while (j < hi) buf[k++] = idx[j++];
                memcpy(idx + lo, buf + lo, sizeof(int64_t) * (size_t)(hi - lo));
                lo = hi;
            }
        }
        if (!st && o->ek) {
            size_t es = vec_esize(o);
            char* sorted = (char*)xmalloc(es * (size_t)n);
            for (int64_t i = 0; i < n; i++) memcpy(sorted + es * (size_t)i, (char*)o->slots + es * (size_t)idx[i], es);
            memcpy(o->slots, sorted, es * (size_t)n);
            xfree(sorted);
        } else if (!st) {
            rv* sorted = (rv*)xmalloc(sizeof(rv) * (size_t)n);
            for (int64_t i = 0; i < n; i++) sorted[i] = o->slots[idx[i]];
            memcpy(o->slots, sorted, sizeof(rv) * (size_t)n);
            xfree(sorted);
        }
        xfree(idx);
        return st;
    }
    return rt_fatal("InternalError", "Vector.%s", name);
}

/* Ganzzahl in der Schreibweise der Literale (R-13.11): ein optionales -, dann Dezimalziffern
 * oder 0x und Hexziffern; kein +, kein _, keine Leerzeichen */
static int parse_int(const char* s, int64_t n, W* out) {
    int64_t i = 0;
    int neg = 0;
    if (i < n && s[i] == '-') { neg = 1; i++; }
    int radix = 10;
    if (i + 1 < n && s[i] == '0' && s[i + 1] == 'x') { radix = 16; i += 2; }
    if (i >= n) return 0;
    W v = w_from_i(0);
    for (; i < n; i++) {
        int d = digit_of((unsigned char)s[i]);
        if (d < 0 || d >= radix) return 0;
        v = w_add(w_mul(v, w_from_i(radix)), w_from_i(d));
        if (v.hi > 0) return 0;
    }
    *out = neg ? w_negate(v) : v;
    return 1;
}

/* Gleitkommatext (R-13.11); single: direkt auf f32 gerundet (über f64 gäbe es zwei Rundungen).
 * Lange Texte (R-4.7: jede Länge) kommen in einen Puffer auf dem Heap. */
static int parse_float_in(char* tmp, double* out, int single);

static int parse_float(const char* s, int64_t n, double* out, int single) {
    char fixed[512];
    if (n <= 0 || memchr(s, 0, (size_t)n)) return 0;
    char* tmp = n < (int64_t)sizeof fixed ? fixed : (char*)xmalloc((size_t)n + 1);
    memcpy(tmp, s, (size_t)n);
    tmp[n] = 0;
    int ok = parse_float_in(tmp, out, single);
    if (tmp != fixed) xfree(tmp);
    return ok;
}

static int parse_float_in(char* tmp, double* out, int single) {
    /* Schreibweise der Literale (R-13.11): ein optionales -, dann Ziffern . Ziffern
     * [e|E [+-] Ziffern], Dezimalziffern oder 0x und Hexziffern; dazu NaN, Infinity und
     * -Infinity wie toString; ein Wert, der im Zieltyp nicht endlich ist, ist keine Zahl */
    const char* p = tmp;
    int neg = 0;
    if (*p == '-') { neg = 1; p++; }
    if (!strcmp(p, "Infinity")) { *out = neg ? -HUGE_VAL : HUGE_VAL; return 1; }
    if (!neg && !strcmp(p, "NaN")) { *out = NAN; return 1; }
    const char* q = p;
    if (q[0] == '0' && q[1] == 'x') {
        q += 2;
        if (!*q) return 0;
        while (digit_of((unsigned char)*q) >= 0 && digit_of((unsigned char)*q) < 16) q++;
    } else {
        int digits = 0;
        while (*q >= '0' && *q <= '9') { q++; digits++; }
        if (!digits) return 0;
        if (*q == '.') {
            q++;
            digits = 0;
            while (*q >= '0' && *q <= '9') { q++; digits++; }
            if (!digits) return 0;
            if (*q == 'e' || *q == 'E') {
                q++;
                if (*q == '+' || *q == '-') q++;
                if (!(*q >= '0' && *q <= '9')) return 0;
                while (*q >= '0' && *q <= '9') q++;
            }
        }
    }
    if (*q) return 0;
    double x = float_read(p, single);
    if (isinf(x)) return 0;
    *out = neg ? -x : x;
    return 1;
}

int rt_builtin_static(rv* out, uint8_t p, const char* name, int n, rv* args) {
    (void)n;
    if (!strcmp(name, "parse") || !strcmp(name, "tryParse")) {
        RStr* s = rt_s(args[0]);
        /* der ganze Text, ohne Leerzeichen am Rand (R-13.11) */
        int64_t a = 0, b = s->len;
        int ok;
        if (rt_is_int_tag(p) && n > 1) {
            /* M36 (R-13.101): Ziffern zur Basis 2 bis 36, ohne Präfix */
            int64_t radix;
            int st = radix_arg(args[1], &radix);
            if (st) return st;
            const char* t = s->data + a;
            int64_t m = b - a, i = 0;
            int neg = 0;
            if (i < m && t[i] == '-') { neg = 1; i++; }
            W w = w_from_i(0);
            ok = i < m;
            for (; ok && i < m; i++) {
                int d = digit_of((unsigned char)t[i]);
                if (d < 0 || d >= radix) { ok = 0; break; }
                w = w_add(w_mul(w, w_from_i(radix)), w_from_i(d));
                if (w.hi > 0) ok = 0;
            }
            if (ok && neg) w = w_negate(w);
            ok = ok && w_fits(w, p);
            if (ok) *out = make_int_w(w, p);
        } else if (rt_is_int_tag(p)) {
            W w;
            ok = parse_int(s->data + a, b - a, &w) && w_fits(w, p);
            if (ok) *out = make_int_w(w, p);
        } else {
            double x;
            ok = parse_float(s->data + a, b - a, &x, p == RT_F32);
            if (ok) *out = rt_num_to(rv_f64(x), p);
        }
        if (ok) return ST_OK;
        if (!strcmp(name, "tryParse")) { *out = rv_null(); return ST_OK; }
        Buf m = { 0 };
        buf_str(&m, "Not a number: ");
        buf_add(&m, s->data, s->len);
        int st = throw_std_n("cres.core.FormatException", m.p, m.n);
        xfree(m.p);
        return st;
    }
    if (!strcmp(name, "join")) {
        RStr* sep = rt_s(args[0]);
        Buf b = { 0 };
        buf_str(&b, "");
        rv v = args[1];
        if (v.tag == RT_OBJ || v.tag == RT_SLICE) {
            int64_t from, to;
            RObj* o = rt_span(v, &from, &to);
            for (int64_t i = from; i < to; i++) {
                if (i > from) buf_add(&b, sep->data, sep->len);
                text_of(&b, rt_vec_view(o, i));
            }
        }
        *out = buf_take(&b);
        return ST_OK;
    }
    if (!strcmp(name, "fromUtf8")) {
        Buf b = { 0 };
        buf_str(&b, "");
        rv v = args[0];
        if (v.tag == RT_OBJ || v.tag == RT_SLICE) {
            int64_t from, to;
            RObj* o = rt_span(v, &from, &to);
            vec_bytes_to(&b, o, from, to, 0);
        }
        if (!utf8_valid((const unsigned char*)b.p, b.n)) {
            xfree(b.p);
            return rt_throw_std("cres.core.FormatException", "Invalid UTF-8");
        }
        *out = buf_take(&b);
        return ST_OK;
    }
    return rt_fatal("InternalError", "%s::%s", prim_name(p), name);
}

int rt_hash(int64_t* out, rv v) {
    if (rt_is_cell(v)) return in_cells(NULL, out, v, rv_null(), 2);
    if (rt_is_prim(v)) {
        switch (v.tag) {
        case RT_STR: {
            RStr* s = rt_s(v);
            uint64_t h = 0xcbf29ce484222325ull;
            for (int64_t i = 0; i < s->len; i++) {
                h ^= (uint8_t)s->data[i];
                h *= 0x100000001b3ull;
            }
            *out = (int64_t)h;
            return ST_OK;
        }
        case RT_BOOL: case RT_CHAR: case RT_BYTE: *out = (int64_t)v.v.u; return ST_OK;
        /* +0 und -0 sind gleich (R-13.6) und haben deshalb denselben Hashwert, ebenso alle NaN
         * (als Schlüssel gleich, R-13.17) */
        case RT_F32: {
            float f = v.v.f32 == 0.0f ? 0.0f : v.v.f32;
            uint32_t bits;
            memcpy(&bits, &f, 4);
            *out = (int64_t)(f != f ? 0x7FC00000u : bits);
            return ST_OK;
        }
        case RT_F64: {
            double f = v.v.f == 0.0 ? 0.0 : v.v.f;
            uint64_t bits;
            memcpy(&bits, &f, 8);
            *out = (int64_t)(f != f ? 0x7FF8000000000000ull : bits);
            return ST_OK;
        }
        default: *out = (int64_t)w_of(v).lo; return ST_OK;
        }
    }
    if (v.tag == RT_TUP) {
        /* M50 (R-4.50): aus den Hashwerten der Elemente, gemischt (h * 31 + e ließe kleine
         * Paare wie (x, y) und (x - 1, y + 31) zusammenfallen) */
        int32_t n = rt_tup_n(v);
        uint64_t h = 0x9E3779B97F4A7C15ull;
        int ov = 0;
        for (int32_t i = 0; i < n; i++) {
            int64_t e;
            rv it = tup_peek_next(v, i, &ov);
            if (it.tag >= RT_BOOL && it.tag <= RT_U64) {
                /* M51: wie rt_hash eines Grundwerts ohne Gleitkomma, ohne Aufruf */
                e = it.v.i;
            } else {
                int st = rt_hash(&e, it);
                if (st) return st;
            }
            h ^= (uint64_t)e;
            h *= 0xBF58476D1CE4E5B9ull;
            h ^= h >> 31;
        }
        *out = (int64_t)h;
        return ST_OK;
    }
    /* R-13.8: ein Enum ohne Daten nach der Nummer seiner Variante */
    if (v.tag == RT_ENUM) { *out = v.v.i; return ST_OK; }
    if (v.tag == RT_OBJ) {
        RObj* o = (RObj*)v.v.p;
        if (o->cls && o->cls->hash) {
            rv r;
            int st = rt_lent_call(o->cls->hash, &r, rv_view(v), NULL, 0);
            if (st) return st;
            *out = (int64_t)w_of(r).lo;
            return ST_OK;
        }
    }
    *out = 0;
    return ST_OK;
}

int rt_prim_mixin(rv* out, const char* name, rv v, rv* args, int* handled) {
    *handled = 1;
    if (!strcmp(name, "hash")) {
        int64_t h;
        int st = rt_hash(&h, v);
        if (st) return st;
        *out = rv_i64(h);
        return ST_OK;
    }
    if (!strcmp(name, "equals")) {
        int eq;
        int st = rt_equal(&eq, v, args[0]);
        if (st) return st;
        *out = rv_bool(eq);
        return ST_OK;
    }
    if (!strcmp(name, "compareTo") || !strcmp(name, "less")) {
        /* M46 (R-13.7): Gleitkomma in der Ordnung von sort (NaN hinter allen Zahlen) */
        int c;
        int st = sort_compare(&c, v, args[0]);
        if (st) return st;
        *out = !strcmp(name, "less") ? rv_bool(c < 0) : rv_i32(c);
        return ST_OK;
    }
    *handled = 0;
    return ST_OK;
}

/* ================================================================ Standardbibliothek */

typedef struct SB {
    Buf b;
    int64_t chars;
} SB;

/* M33: Hash-Index von Map und Set mit offener Adressierung. Die Elemente stehen in
 * Einfügereihenfolge in slots: bei einem Set je Element ein Wert, bei einer Map Schlüssel und
 * Wert als zwei aufeinanderfolgende Werte (ohne Entry-Objekt). Der Index ist ein einziges Feld
 * mit linearem Sondieren; ein Platz hält in 8 Byte die Position des Elements (plus 1, 0 heißt
 * frei) und 32 Bit des gemischten Hashs. Die Lage im Feld kommt aus den oberen Bits des
 * gemischten Hashs (Multiplikation), damit Schlüssel mit gleichen unteren Bits keine Ketten
 * bilden. Das Feld bleibt so klein, dass es meist im Cache liegt; eine Suche liest danach nur
 * noch den Schlüssel selbst. Bei Grundwerten (bool bis u64) ist der Hash der Wert (rt_hash);
 * für alle anderen Schlüssel steht der volle Hash je Position in hs.
 *
 * Ein entferntes Element lässt seinen Platz in slots zunächst leer (rv_moved), damit remove weder
 * die Elemente dahinter verschiebt noch den Index neu aufbaut. Positionen (im Index, in hs) zählen
 * die Lücken mit und reichen bis coll_end; o->len zählt nur die vorhandenen Elemente (mal der
 * Schrittweite), und ein Cursor zählt wie sie (coll_pos). Wer nur liest, ändert daran nichts: Mehrere
 * Threads dürfen eine Sammlung zugleich lesen. */
typedef struct HIdx {
    int64_t size;       /* Plätze des Index (Zweierpotenz) */
    int64_t used;       /* Anzahl der Elemente im Index */
    uint64_t* tab;      /* first oder ein eigener Block */
    int64_t* hs;        /* voller Hash je Position; NULL, solange alle Schlüssel Grundwerte sind;
                         * M51: bei kn > 0 statt des Hashs je Position die kn Elemente des
                         * Schlüssels (der Hash folgt aus ihnen, hs_hash) */
    int64_t hcap;
    RObj** views;       /* Map: Sicht Entry<K, V> je Cursor für at(cursor), bei Bedarf angelegt */
    int64_t vcap;
    int32_t shift;      /* 64 - log2(size) */
    uint8_t ktag;       /* Laufzeitart des ersten Schlüssels */
    uint8_t mixed;      /* es gibt Schlüssel einer anderen Art als ktag */
    /* M51: hinter den Feldern der Suche (sie bleiben in den ersten 64 Byte; davor kostete eine
     * Suche in einer großen Map<i64, i64> eine zweite Cache-Zeile) */
    int32_t kn;         /* Zahl der Elemente, wenn alle Schlüssel Tupel aus Grundwerten (ohne
                         * Gleitkomma) mit den Arten ktags sind; 0 sonst */
    uint8_t ktags[8];
    int64_t* gaps;      /* Positionen der Lücken, aufsteigend; die letzte Position ist nie eine */
    int64_t ngap;
    int64_t gcap;
    uint64_t first[8];
} HIdx;
#define HS_PHI 0x9E3779B97F4A7C15ull
/* clear behält ein Feld bis zu dieser Größe und gibt ein größeres frei */
#define HS_KEEP 64
/* Positionen haben im Index 32 Bit */
#define COLL_MAX ((int64_t)0xFFFFFFF0)

/* 2: Map, 1: Set (Plätze je Element in slots), 0: keine Sammlung */
static int is_collection(const RClass* c) {
    for (; c; c = c->base) {
        if (strncmp(c->full, "cres.collections.", 17)) continue;
        if (!strcmp(c->full + 17, "Map")) return 2;
        if (!strcmp(c->full + 17, "Set")) return 1;
    }
    return 0;
}

/* Zahl der Positionen einer Sammlung mit ihren Lücken */
static inline int64_t coll_end(const RObj* o, int stride) {
    return o->len / stride + (o->native ? ((const HIdx*)o->native)->ngap : 0);
}

/* Position des i-ten vorhandenen Elements: Vor ihm liegen die Lücken k mit gaps[k] - k <= i */
static int64_t coll_pos(const RObj* o, int64_t i) {
    const HIdx* h = (const HIdx*)o->native;
    if (!h || !h->ngap) return i;
    int64_t lo = 0, hi = h->ngap;
    while (lo < hi) {
        int64_t mid = (lo + hi) / 2;
        if (h->gaps[mid] - mid <= i) lo = mid + 1;
        else hi = mid;
    }
    return i + lo;
}

/* Vor dem Freigeben der Elemente (destruct): o->len umfasst auch die Lücken */
static void coll_open(RObj* o) {
    int stride = is_collection(o->cls);
    if (!stride) return;
    o->len = coll_end(o, stride) * stride;
    ((HIdx*)o->native)->ngap = 0;
}

static void hidx_free_views(HIdx* h) {
    for (int64_t i = 0; i < h->vcap; i++) xfree(h->views[i]);
    xfree(h->views);
    h->views = NULL;
    h->vcap = 0;
}

/* Vor obj_free: die Blöcke des Index; den Kopf gibt obj_free frei */
static int is_string_builder(const RClass* c) {
    for (; c; c = c->base) {
        if (!strcmp(c->full, "cres.text.StringBuilder")) return 1;
    }
    return 0;
}

static int native_drop(RObj* o) {
    if (rt_nofree) return ST_OK;
    /* M52: der Puffer eines StringBuilder (obj_free gibt danach nur die Struktur SB frei) */
    if (is_string_builder(o->cls)) {
        SB* s = (SB*)o->native;
        xfree(s->b.p);
        s->b.p = NULL;
        s->b.n = s->b.cap = 0;
        return ST_OK;
    }
    if (!is_collection(o->cls)) return ST_OK;
    HIdx* h = (HIdx*)o->native;
    if (h->tab != h->first) xfree(h->tab);
    xfree(h->hs);
    xfree(h->gaps);
    hidx_free_views(h);
    return ST_OK;
}

static void hidx_size(HIdx* h, int64_t size) {
    if (h->tab != h->first) xfree(h->tab);
    h->tab = size <= 8 ? h->first : (uint64_t*)xmalloc(sizeof(uint64_t) * (size_t)size);
    memset(h->tab, 0, sizeof(uint64_t) * (size_t)size);
    h->size = size;
    h->used = 0;
    h->shift = 64;
    for (int64_t k = size; k > 1; k >>= 1) h->shift--;
}

/* Schlüssel an der Position p */
static rv key_at(RObj* o, int64_t p, int map) {
    return rv_view(o->slots[map ? 2 * p : p]);
}

/* Position p auf den ersten freien Platz der Sondierfolge; das Feld hat Platz */
static void hidx_set(HIdx* h, int64_t hv, int64_t p) {
    uint64_t mx = (uint64_t)hv * HS_PHI;
    int64_t mask = h->size - 1;
    int64_t i = (int64_t)(mx >> h->shift);
    while (h->tab[i]) i = (i + 1) & mask;
    h->tab[i] = (mx << 32) | (uint64_t)(p + 1);
    h->used++;
}

/* M51: Hash eines Tupels aus Grundwerten ohne Gleitkomma aus seinen Elementen (wie rt_hash) */
static inline int64_t hash_words(const int64_t* w, int n) {
    uint64_t h = 0x9E3779B97F4A7C15ull;
    for (int i = 0; i < n; i++) {
        h ^= (uint64_t)w[i];
        h *= 0xBF58476D1CE4E5B9ull;
        h ^= h >> 31;
    }
    return (int64_t)h;
}

/* M51: Hash an der Position p (hs ist angelegt) */
static inline int64_t hs_hash(const HIdx* h, int64_t p) {
    return h->kn ? hash_words(h->hs + p * h->kn, h->kn) : h->hs[p];
}

/* Der Index (leer, groß genug) erhält die Positionen 0 bis n - 1 ohne die Lücken */
static void hidx_fill(RObj* o, HIdx* h, int stride, int64_t n) {
    int64_t g = 0;
    for (int64_t p = 0; p < n; p++) {
        if (g < h->ngap && h->gaps[g] == p) { g++; continue; }
        hidx_set(h, h->hs ? hs_hash(h, p) : o->slots[p * stride].v.i, p);
    }
}

/* Die Position p (Hash hv) aus dem Index nehmen: Die Einträge dahinter rücken auf, soweit ihr Platz
 * in der Sondierfolge das erlaubt */
static void hidx_del(RObj* o, HIdx* h, int stride, int64_t hv, int64_t p) {
    int64_t mask = h->size - 1;
    int64_t i = (int64_t)(((uint64_t)hv * HS_PHI) >> h->shift);
    while ((uint32_t)h->tab[i] != (uint32_t)(p + 1)) i = (i + 1) & mask;
    for (int64_t j = (i + 1) & mask; h->tab[j]; j = (j + 1) & mask) {
        int64_t q = (int64_t)(uint32_t)h->tab[j] - 1;
        uint64_t mx = (uint64_t)(h->hs ? hs_hash(h, q) : o->slots[q * stride].v.i) * HS_PHI;
        if (((j - (int64_t)(mx >> h->shift)) & mask) < ((j - i) & mask)) continue;
        h->tab[i] = h->tab[j];
        i = j;
    }
    h->tab[i] = 0;
    h->used--;
}

/* M51: die Elemente eines Tupelschlüssels aus Grundwerten (ohne Gleitkomma) als Wörter und ihre
 * Arten; ihre Zahl oder 0, wenn der Schlüssel kein solches Tupel ist. Gleiche Wörter bei
 * gleichen Arten heißen gleiche Schlüssel (wie tup_eq_plain). */
static int tup_key_words(rv key, int64_t* w, uint8_t* tags) {
    if (key.tag != RT_TUP) return 0;
    int n = rt_tup_n(key);
    if (n < 1 || n > 8) return 0;
    int ok = 0;
    for (int i = 0; i < n; i++) {
        rv e = tup_peek_next(key, i, &ok);
        if (e.tag < RT_BOOL || e.tag > RT_U64) return 0;
        w[i] = e.v.i;
        tags[i] = e.tag;
    }
    return n;
}

/* M51: Bei kn > 0 sind die Schlüssel in slots Sichten auf ihre Elemente in hs (mit der Gestalt
 * aus ktags, alle Plätze roh): ein Tupelschlüssel braucht kein eigenes Objekt. Die Sicht der
 * Position p; hs_views stellt die Sichten ab der Position from neu, wenn hs gewandert ist. */
static rv key_view(const HIdx* h, int64_t p) {
    uint32_t code = 0;
    for (int i = h->kn - 1; i >= 0; i--) code = (code << 4) | (uint32_t)(h->ktags[i] - 3);
    return rv_mk_xy((int64_t)(intptr_t)(h->hs + p * h->kn), h->kn, (int32_t)code, RT_TUP, F_BORROW);
}

static void hs_views(RObj* o, const HIdx* h, int stride, int64_t from, int64_t n) {
    for (int64_t p = from; p < n; p++) o->slots[p * stride].v.p = h->hs + p * h->kn;
}

/* M51: ab jetzt nur noch den Hash je Position (ein Schlüssel anderer Gestalt kam hinzu); die
 * Schlüssel 0 bis n - 1 werden wieder eigene Tupel */
static void hidx_narrow(RObj* o, HIdx* h, int stride, int64_t n) {
    for (int64_t p = 0; p < n; p++) {
        if (o->slots[p * stride].tag != RT_MOVED) o->slots[p * stride] = rt_own_copy(o->slots[p * stride]);
    }
    for (int64_t p = 0; p < n; p++) {
        int64_t hv = hash_words(h->hs + p * h->kn, h->kn);
        h->hs[p] = hv;
    }
    h->kn = 0;
}

/* Das Element an der Position pos (schon in slots) eintragen. Das Feld wächst bei einer
 * Füllung über drei Viertel. */
static void hidx_add(RObj* o, int stride, int64_t hv, int64_t pos, uint8_t tag) {
    HIdx* h = (HIdx*)o->native;
    if (!h) {
        h = (HIdx*)xmalloc(sizeof(HIdx));
        memset(h, 0, sizeof *h);
        h->tab = h->first;
        hidx_size(h, 8);
        o->native = h;
    }
    if (pos == 0) {
        h->ktag = tag;
        h->mixed = 0;
    } else if (tag != h->ktag) {
        h->mixed = 1;
    }
    int plain = tag >= RT_BOOL && tag <= RT_U64;
    int64_t kw[8];
    uint8_t kt[8];
    int kn = plain ? 0 : tup_key_words(o->slots[pos * stride], kw, kt);
    if (!plain && !h->hs) {
        /* erster Schlüssel, der kein Grundwert ist: ab jetzt steht der Hash in hs; M51: ist es
         * der erste Schlüssel und ein Tupel aus Grundwerten, dahinter seine Elemente */
        h->kn = pos == 0 ? kn : 0;
        if (h->kn) memcpy(h->ktags, kt, (size_t)kn);
        h->hcap = o->cap / stride > pos + 1 ? o->cap / stride : pos + 1;
        h->hs = (int64_t*)xmalloc(sizeof(int64_t) * (size_t)(h->kn ? h->kn : 1) * (size_t)h->hcap);
        for (int64_t p = 0; p < pos; p++) h->hs[p] = o->slots[p * stride].v.i;
    }
    if (h->hs) {
        if (h->kn && (kn != h->kn || memcmp(kt, h->ktags, (size_t)kn) != 0)) hidx_narrow(o, h, stride, pos);
        int hw = h->kn ? h->kn : 1;
        if (pos >= h->hcap) {
            int64_t* old = h->hs;
            while (h->hcap <= pos) h->hcap *= 2;
            h->hs = (int64_t*)xrealloc(h->hs, sizeof(int64_t) * (size_t)hw * (size_t)h->hcap);
            if (h->kn && h->hs != old) hs_views(o, h, stride, 0, pos);
        }
        if (h->kn) {
            memcpy(&h->hs[pos * hw], kw, sizeof(int64_t) * (size_t)h->kn);
            /* der eigene Schlüssel wird zur Sicht auf seine Elemente (er besitzt nichts) */
            rv own = o->slots[pos * stride];
            o->slots[pos * stride] = key_view(h, pos);
            rt_drop(own);
        } else {
            h->hs[pos] = hv;
        }
    }
    if ((h->used + 1) * 4 > h->size * 3) {
        hidx_size(h, h->size * 2);
        hidx_fill(o, h, stride, pos + 1);
        return;
    }
    hidx_set(h, hv, pos);
}

/* Die Elemente rücken über die Lücken zusammen, und der Index erhält ihre neuen Positionen. Die
 * Hashwerte stehen schon fest: hash() eines Schlüssels läuft dabei nicht. */
static void coll_pack(RObj* o, int stride) {
    HIdx* h = (HIdx*)o->native;
    int64_t end = coll_end(o, stride), w = h->gaps[0];
    int hw = h->kn ? h->kn : 1;
    for (int64_t g = 0; g < h->ngap; g++) {
        int64_t from = h->gaps[g] + 1, n = (g + 1 < h->ngap ? h->gaps[g + 1] : end) - from;
        memmove(o->slots + w * stride, o->slots + from * stride, sizeof(rv) * (size_t)(n * stride));
        if (h->hs) memmove(h->hs + w * hw, h->hs + from * hw, sizeof(int64_t) * (size_t)(n * hw));
        w += n;
    }
    h->ngap = 0;
    if (h->kn) hs_views(o, h, stride, 0, w);
    memset(h->tab, 0, sizeof(uint64_t) * (size_t)h->size);
    h->used = 0;
    hidx_fill(o, h, stride, w);
}

/* Das Element an der Position pos ist entfernt (o->len zählt es nicht mehr). War es das letzte, enden
 * die Positionen vor ihm und vor Lücken unmittelbar davor. Bis zu rund 6·√n Lücken bleiben stehen:
 * Dann kostet das Einsortieren einer Lücke etwa so viel wie ihr Anteil am Zusammenrücken. */
static void coll_gap(RObj* o, int stride, int64_t pos) {
    HIdx* h = (HIdx*)o->native;
    int64_t live = o->len / stride, end = live + h->ngap;
    if (pos == end) {
        while (h->ngap && h->gaps[h->ngap - 1] == end - 1) { h->ngap--; end--; }
        return;
    }
    if (h->ngap == h->gcap) {
        h->gcap = h->gcap ? h->gcap * 2 : 8;
        h->gaps = (int64_t*)xrealloc(h->gaps, sizeof(int64_t) * (size_t)h->gcap);
    }
    int64_t lo = 0, hi = h->ngap;
    while (lo < hi) {
        int64_t mid = (lo + hi) / 2;
        if (h->gaps[mid] < pos) lo = mid + 1;
        else hi = mid;
    }
    memmove(h->gaps + lo + 1, h->gaps + lo, sizeof(int64_t) * (size_t)(h->ngap - lo));
    h->gaps[lo] = pos;
    h->ngap++;
    if (h->ngap > 32 && h->ngap * h->ngap > 32 * live) coll_pack(o, stride);
}

/* Hängt ein Element an (bei einer Map Schlüssel und Wert); hv ist der Hash des Schlüssels */
static int coll_push(RObj* o, int stride, rv key, rv value, int64_t hv) {
    int64_t pos = coll_end(o, stride);
    if (pos >= COLL_MAX) {
        if (o->len / stride >= COLL_MAX) return rt_internal("collection too large");
        coll_pack(o, stride);
        pos = coll_end(o, stride);
    }
    if ((pos + 1) * stride > o->cap) {
        int64_t len = o->len;
        o->len = pos * stride;      /* vec_reserve nimmt auch die Lücken mit */
        vec_reserve(o, (pos + 1) * stride);
        o->len = len;
    }
    o->slots[pos * stride] = key;
    if (stride == 2) o->slots[pos * 2 + 1] = value;
    o->len += stride;
    hidx_add(o, stride, hv, pos, key.tag);
    return ST_OK;
}

static int cmp_i64(const void* a, const void* b) {
    int64_t x = *(const int64_t*)a, y = *(const int64_t*)b;
    return x < y ? -1 : x > y;
}

/* M50: Gleichheit zweier Tupel aus Ganzzahlen, bool, char, byte und string wie rt_equal, ohne
 * Aufruf; -1, wenn ein Element eine andere Art hat (dann gilt rt_equal) */
static int tup_eq_plain(rv a, rv b) {
    int32_t n = rt_tup_n(a);
    if (rt_tup_n(b) != n) return -1;
    int eq = 1;
    int oa = 0, ob = 0;
    for (int32_t i = 0; i < n; i++) {
        rv xi = tup_peek_next(a, i, &oa), yi = tup_peek_next(b, i, &ob);
        if (xi.tag != yi.tag) return -1;
        if (xi.tag >= RT_BOOL && xi.tag <= RT_U64) {
            if (xi.v.i != yi.v.i) eq = 0;
        } else if (xi.tag == RT_STR) {
            RStr* s = (RStr*)xi.v.p;
            RStr* t = (RStr*)yi.v.p;
            if (!(s == t || (s->len == t->len && !(RT_LD64(&s->rc) == RT_INTERNED && RT_LD64(&t->rc) == RT_INTERNED)
                             && memcmp(s->data, t->data, (size_t)s->len) == 0))) eq = 0;
        } else {
            return -1;
        }
    }
    return eq;
}

/* Position des Schlüssels (Nummer des Elements, nicht der Platz in slots) oder -1. Der Hash
 * wird immer zuerst berechnet, auch bei leerer Sammlung (wie im Interpreter). M51: *hvo erhält
 * ihn (für put und add). */
static int find_key_hv(int64_t* pos, int64_t* hvo, RObj* o, rv key, int map);
static int find_key(int64_t* pos, RObj* o, rv key, int map) {
    int64_t hv;
    return find_key_hv(pos, &hv, o, key, map);
}

#if defined(_MSC_VER)
#define RT_NOINL __declspec(noinline)
#else
#define RT_NOINL __attribute__((noinline))
#endif

/* Gleichheit zweier Schlüssel (R-13.17): wie ==, nur sind alle NaN gleich, auch in Tupeln */
static int key_equal(int* out, rv a, rv b) {
    a = rt_open(a);
    b = rt_open(b);
    if (rt_nan(a) && rt_nan(b)) { *out = 1; return ST_OK; }
    if (a.tag != RT_TUP || b.tag != RT_TUP) return rt_equal(out, a, b);
    int32_t n = rt_tup_n(a);
    int oa = 0, ob = 0;
    const RTy* ty = rt_several ? rt_cmp_ty : NULL;
    *out = 1;
    for (int32_t i = 0; i < n && *out; i++) {
        rv x = tup_peek_next(a, i, &oa), y = tup_peek_next(b, i, &ob);
        if (rt_several) rt_cmp_ty = cmp_elem(ty, i);
        int st = key_equal(out, x, y);
        if (rt_several) rt_cmp_ty = ty;
        if (st) return st;
    }
    return ST_OK;
}

/* M51: alle Schlüssel sind Tupel aus Grundwerten mit denselben Arten: Vergleich mit den Elementen
 * im Index, ohne den Schlüssel in slots zu lesen; 1, wenn entschieden (*pos gesetzt oder -1),
 * 0, wenn der Schlüssel andere Arten hat. Eigene Funktion, damit Rahmen und Register der Suche
 * nach anderen Schlüsseln so klein bleiben wie vor M51 (map_put_existing). */
static RT_NOINL int find_key_words(int64_t* pos, const HIdx* h, const rv* key, int64_t i, uint32_t frag) {
    int64_t kw[8];
    uint8_t kt[8];
    int kn = tup_key_words(*key, kw, kt);
    if (kn != h->kn || memcmp(kt, h->ktags, (size_t)kn) != 0) return 0;
    const uint64_t* tab = h->tab;
    int64_t mask = h->size - 1;
    for (;; i = (i + 1) & mask) {
        uint64_t e = tab[i];
        if (!e) return 1;
        if ((uint32_t)(e >> 32) != frag) continue;
        int64_t p = (int64_t)(uint32_t)e - 1;
        const int64_t* r = h->hs + p * kn;
        int k = 0;
        while (k < kn && r[k] == kw[k]) k++;
        if (k == kn) { *pos = p; return 1; }
    }
}

static int find_key_hv(int64_t* pos, int64_t* hvo, RObj* o, rv key, int map) {
    int64_t hv;
    if (key.tag == RT_I64) {
        hv = key.v.i;
    } else {
        int st = rt_hash(&hv, key);
        if (st) return st;
    }
    *hvo = hv;
    *pos = -1;
    HIdx* h = (HIdx*)o->native;
    if (!h || h->used == 0) return ST_OK;
    const uint64_t* tab = h->tab;
    const rv* slots = o->slots;
    int64_t mask = h->size - 1;
    uint64_t mx = (uint64_t)hv * HS_PHI;
    uint32_t frag = (uint32_t)mx;
    int64_t i = (int64_t)(mx >> h->shift);
    int plain = key.tag >= RT_BOOL && key.tag <= RT_U64;
    if (!h->mixed && key.tag == h->ktag && (plain || key.tag == RT_STR)) {
        if (plain) {
            /* Grundwerte gleicher Art: gleicher Wert heißt gleicher Schlüssel wie in rt_equal */
            if (map) {
                for (;; i = (i + 1) & mask) {
                    uint64_t e = tab[i];
                    if (!e) return ST_OK;
                    if ((uint32_t)(e >> 32) != frag) continue;
                    int64_t p = (int64_t)(uint32_t)e - 1;
                    if (slots[2 * p].v.i == hv) { *pos = p; return ST_OK; }
                }
            }
            for (;; i = (i + 1) & mask) {
                uint64_t e = tab[i];
                if (!e) return ST_OK;
                if ((uint32_t)(e >> 32) != frag) continue;
                int64_t p = (int64_t)(uint32_t)e - 1;
                if (slots[p].v.i == hv) { *pos = p; return ST_OK; }
            }
        }
        /* Strings: Vergleich wie in rt_equal; es gibt höchstens einen gleichen */
        RStr* y = (RStr*)key.v.p;
        int stride = map ? 2 : 1;
        for (;; i = (i + 1) & mask) {
            uint64_t e = tab[i];
            if (!e) return ST_OK;
            if ((uint32_t)(e >> 32) != frag) continue;
            int64_t p = (int64_t)(uint32_t)e - 1;
            RStr* x = (RStr*)slots[p * stride].v.p;
            if (x == y || (x->len == y->len && !(RT_LD64(&x->rc) == RT_INTERNED && RT_LD64(&y->rc) == RT_INTERNED)
                           && memcmp(x->data, y->data, (size_t)x->len) == 0)) {
                *pos = p;
                return ST_OK;
            }
        }
    }
    int stride = map ? 2 : 1;
    if (key.tag == RT_TUP && h->hs && h->kn && find_key_words(pos, h, &key, i, frag)) return ST_OK;
    if (key.tag == RT_TUP && h->hs) {
        /* M50: Tupel aus Ganzzahlen und Strings sind gleich nur bei gleichen Elementen; es gibt
         * höchstens einen gleichen Schlüssel */
        int64_t i0 = i;
        for (;; i = (i + 1) & mask) {
            uint64_t e = tab[i];
            if (!e) return ST_OK;
            if ((uint32_t)(e >> 32) != frag) continue;
            int64_t p = (int64_t)(uint32_t)e - 1;
            if (hs_hash(h, p) != hv) continue;
            rv stored = slots[p * stride];
            if (stored.tag != RT_TUP) break;
            int eq = tup_eq_plain(stored, key);
            if (eq < 0) break;
            if (eq) { *pos = p; return ST_OK; }
        }
        i = i0;
    }
    /* Allgemein (Objekte mit eigener Gleichheit, gemischte Arten): alle Kandidaten mit gleichem
     * Hash sammeln und in aufsteigender Position prüfen, wie der Interpreter. */
    int64_t few[16];
    int64_t* cands = few;
    int64_t nc = 0, cap = 16;
    int sorted = 1;
    for (;; i = (i + 1) & mask) {
        uint64_t e = tab[i];
        if (!e) break;
        if ((uint32_t)(e >> 32) != frag) continue;
        int64_t p = (int64_t)(uint32_t)e - 1;
        if ((h->hs ? hs_hash(h, p) : slots[p * stride].v.i) != hv) continue;
        if (nc == cap) {
            int64_t* more = (int64_t*)xmalloc(sizeof(int64_t) * (size_t)cap * 2);
            memcpy(more, cands, sizeof(int64_t) * (size_t)nc);
            if (cands != few) xfree(cands);
            cands = more;
            cap *= 2;
        }
        if (nc > 0 && p < cands[nc - 1]) sorted = 0;
        cands[nc++] = p;
    }
    if (!sorted) qsort(cands, (size_t)nc, sizeof(int64_t), cmp_i64);
    if (rt_several) rt_cmp_ty = rt_ty_core(rt_targ(rv_obj(o, F_BORROW), map ? rt_map_def : rt_set_def, 0));
    int st = ST_OK;
    for (int64_t k = 0; k < nc; k++) {
        int eq;
        rv stored = key_at(o, cands[k], map);
        if (plain && stored.tag == key.tag) eq = 1;
        else {
            st = key_equal(&eq, stored, key);
            if (st) break;
        }
        if (eq) {
            *pos = cands[k];
            break;
        }
    }
    if (cands != few) xfree(cands);
    return st;
}

/* ================================================================ Dateien und Pfade des Systems
 *
 * Ein Pfad ist UTF-8 und bezeichnet genau das, was dasteht, oder nichts (R-13.20): Was das System
 * nur gekürzt oder umgedeutet annähme, lehnt path_fault ab, bevor es eine andere Datei trifft, und
 * kein Puffer hier ist kürzer als der Text. */

/* Trenner im Text eines Pfads, auf jedem System dieselben */
static int is_sep(char c) { return c == '/' || c == '\\'; }

/* Trenner für das System: Unter POSIX gehört ein \ zum Namen */
#ifdef _WIN32
#define sys_sep is_sep
#else
static int sys_sep(char c) { return c == '/'; }
#endif

static int is_letter(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); }

/* hängt n Bytes mit / als Trenner an */
static void buf_slashed(Buf* b, const char* p, int64_t n) {
    int64_t a = b->n;
    buf_add(b, p, n);
    for (int64_t i = a; i < b->n; i++)
        if (b->p[i] == '\\') b->p[i] = '/';
}

/* Warum es unter diesem Pfad nichts geben kann, sonst NULL: An einem NUL-Zeichen endete der Text
 * für das System; unter Windows trennt ein Doppelpunkt hinter dem Laufwerk einen Nebenstrom ab. */
static const char* path_fault(const RStr* p) {
    if (memchr(p->data, 0, (size_t)p->len)) return "the path contains a NUL character";
#ifdef _WIN32
    const char* s = p->data;
    if (is_sep(s[0]) && is_sep(s[1]) && (s[2] == '?' || s[2] == '.') && is_sep(s[3])) s += 4;
    if (is_letter(s[0]) && s[1] == ':') s += 2;
    if (strchr(s, ':')) return "a colon is only allowed after a drive letter";
#endif
    return NULL;
}

/* Prüft einen Pfad, den das Programm übergibt. Die IOException trägt ihn ganz, auch wenn ein
 * NUL-Zeichen darin steht. */
static int path_check(rv path) {
    RStr* p = rt_s(path);
    const char* why = path_fault(p);
    if (!why) return ST_OK;
    Buf m = { 0 };
    buf_add(&m, p->data, p->len);
    buf_str(&m, ": ");
    buf_str(&m, why);
    return io_error_text(&m, rt_str_from(p->data, p->len));
}

/* Arten, eine Datei zu öffnen; FM_NEW nur, wenn es sie noch nicht gibt */
enum { FM_READ, FM_WRITE, FM_APPEND, FM_NEW };

/* Was hinter einem Pfad liegt, Verweisen folgend. type wie enum FileType: 0 gewöhnliche Datei,
 * 1 Verzeichnis, 3 etwas anderes */
typedef struct {
    int type;
    int64_t size;
    int64_t mtime;      /* Nanosekunden seit 1970, an den Rändern von i64 begrenzt (R-13.52) */
} PathInfo;

#ifdef _WIN32
/* Windows braucht für Nicht-ASCII-Namen die Fassungen mit wchar_t */
static wchar_t* u8w(const char* s) {
    int n = MultiByteToWideChar(CP_UTF8, 0, s, -1, NULL, 0);
    wchar_t* w = (wchar_t*)xmalloc(sizeof(wchar_t) * (size_t)(n > 0 ? n : 1));
    if (n <= 0 || !MultiByteToWideChar(CP_UTF8, 0, s, -1, w, n)) w[0] = 0;
    return w;
}

/* ein einzelnes Surrogat wird U+FFFD */
static char* w2u8(const wchar_t* w) {
    int n = WideCharToMultiByte(CP_UTF8, 0, w, -1, NULL, 0, NULL, NULL);
    char* s = (char*)xmalloc((size_t)(n > 0 ? n : 1));
    if (n <= 0 || !WideCharToMultiByte(CP_UTF8, 0, w, -1, s, n, NULL, NULL)) s[0] = 0;
    return s;
}

/* Fehler des Systems als errno, eingeteilt wie in der C-Bibliothek */
static int win_errno(DWORD e) {
    switch (e) {
    case ERROR_FILE_NOT_FOUND:
    case ERROR_PATH_NOT_FOUND:
    case ERROR_INVALID_DRIVE:
    case ERROR_BAD_NETPATH:
    case ERROR_BAD_NET_NAME:
    case ERROR_FILENAME_EXCED_RANGE: return ENOENT;
    case ERROR_ACCESS_DENIED:
    case ERROR_CURRENT_DIRECTORY:
    case ERROR_WRITE_PROTECT:
    case ERROR_SHARING_VIOLATION:
    case ERROR_LOCK_VIOLATION:
    case ERROR_NETWORK_ACCESS_DENIED: return EACCES;
    case ERROR_FILE_EXISTS:
    case ERROR_ALREADY_EXISTS: return EEXIST;
    case ERROR_DIR_NOT_EMPTY: return ENOTEMPTY;
    case ERROR_DIRECTORY: return ENOTDIR;
    case ERROR_NOT_SAME_DEVICE: return EXDEV;
    case ERROR_DISK_FULL: return ENOSPC;
    case ERROR_TOO_MANY_OPEN_FILES: return EMFILE;
    default: return EINVAL;
    }
}

/* Absoluter Pfad in Breitzeichen. Hat er mehr als limit Zeichen, steht \\?\ davor: Ohne das nimmt
 * Windows höchstens 259 Zeichen an, für Verzeichnisse 247. */
static wchar_t* wfull(const char* s, DWORD limit) {
    wchar_t* w = u8w(s);
    DWORD need = w[0] ? GetFullPathNameW(w, 0, NULL, NULL) : 0;
    if (need == 0) return w;
    wchar_t* buf = (wchar_t*)xmalloc(sizeof(wchar_t) * ((size_t)need + 8));
    wchar_t* p = buf + 8;       /* davor ist Platz für \\?\UNC\ */
    DWORD got = GetFullPathNameW(w, need, p, NULL);
    if (got == 0 || got >= need) {
        xfree(buf);
        return w;
    }
    xfree(w);
    if (got > limit && wcsncmp(p, L"\\\\?\\", 4) != 0) {
        if (!wcsncmp(p, L"\\\\.\\", 4)) {
            p[2] = L'?';
        } else if (p[0] == L'\\' && p[1] == L'\\') {
            p -= 6;
            memcpy(p, L"\\\\?\\UNC\\", 8 * sizeof(wchar_t));
        } else {
            p -= 4;
            memcpy(p, L"\\\\?\\", 4 * sizeof(wchar_t));
        }
    }
    memmove(buf, p, (wcslen(p) + 1) * sizeof(wchar_t));
    return buf;
}

#define WPATH_SHORT 247

/* Pfad für die Breitzeichenfunktionen: unverändert, solange er kurz genug ist */
static wchar_t* wpath(const char* s) {
    wchar_t* w = u8w(s);
    DWORD need = w[0] ? GetFullPathNameW(w, 0, NULL, NULL) : 0;
    if (need <= WPATH_SHORT + 1) return w;
    xfree(w);
    return wfull(s, WPATH_SHORT);
}

#define WIN_SHARE_ALL (FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE)

/* Umbenennen mit POSIX-Semantik: ersetzt auch ein Ziel, das jemand mit FILE_SHARE_DELETE offen
 * hält. Aufbau und Nummer stehen hier, weil ältere Kopfdateien sie nicht kennen. */
static int posix_rename(const wchar_t* from, const wchar_t* to) {
    typedef struct {
        DWORD flags;
        HANDLE root;
        DWORD bytes;
        WCHAR name[1];
    } RenameInfo;
    HANDLE h = CreateFileW(from, DELETE, WIN_SHARE_ALL, NULL, OPEN_EXISTING,
                           FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, NULL);
    if (h == INVALID_HANDLE_VALUE) return 0;
    size_t n = wcslen(to) * sizeof(WCHAR);
    size_t size = offsetof(RenameInfo, name) + n + sizeof(WCHAR);
    RenameInfo* info = (RenameInfo*)xmalloc(size < sizeof(RenameInfo) ? sizeof(RenameInfo) : size);
    info->flags = 0x1 | 0x2; /* FILE_RENAME_FLAG_REPLACE_IF_EXISTS, FILE_RENAME_FLAG_POSIX_SEMANTICS */
    info->root = NULL;
    info->bytes = (DWORD)n;
    memcpy(info->name, to, n + sizeof(WCHAR));
    int ok = SetFileInformationByHandle(h, (FILE_INFO_BY_HANDLE_CLASS)22 /* FileRenameInfoEx */, info, (DWORD)size) != 0;
    xfree(info);
    CloseHandle(h);
    return ok;
}

/* Benennt um und ersetzt dabei ein vorhandenes Ziel wie rename unter POSIX in einem Schritt: Wer
 * den Zielpfad öffnet, findet immer die alte oder die neue Datei, und scheitert das Umbenennen,
 * bleibt das Ziel, wie es war. Auf ein anderes Laufwerk könnte Windows kopieren; das wäre kein
 * einzelner Schritt mehr und ist wie unter POSIX ein Fehler (EXDEV). */
static int u_rename(const char* from, const char* to) {
    wchar_t* a = wpath(from);
    wchar_t* b = wpath(to);
    DWORD e = MoveFileExW(a, b, MOVEFILE_REPLACE_EXISTING) ? 0 : GetLastError();
    if (e == ERROR_ACCESS_DENIED && posix_rename(a, b)) e = 0;
    xfree(a);
    xfree(b);
    if (e == 0) return 0;
    errno = win_errno(e);
    return -1;
}

/* Verweis auf einen anderen Namen (Symlink, Junction)? Andere Einträge mit diesem Attribut, etwa
 * die von OneDrive, sind die Datei oder das Verzeichnis selbst. */
static int is_link(const WIN32_FIND_DATAW* fd) {
    return (fd->dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT) && (fd->dwReserved0 & 0x20000000);
}

/* entfernt eine Datei oder einen Verweis, kein Verzeichnis */
static int u_remove(const char* path) {
    wchar_t* w = wpath(path);
    DWORD e = DeleteFileW(w) ? 0 : GetLastError();
    if (e == ERROR_ACCESS_DENIED) {
        /* einen Verweis auf ein Verzeichnis entfernt nur RemoveDirectoryW */
        WIN32_FIND_DATAW fd;
        HANDLE h = FindFirstFileW(w, &fd);
        if (h != INVALID_HANDLE_VALUE) {
            FindClose(h);
            if (is_link(&fd) && (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) && RemoveDirectoryW(w)) e = 0;
        }
    }
    xfree(w);
    if (e) errno = win_errno(e);
    return e ? -1 : 0;
}

/* legt genau dieses Verzeichnis an */
static int make_dir(const char* path) {
    wchar_t* w = wpath(path);
    DWORD e = CreateDirectoryW(w, NULL) ? 0 : GetLastError();
    xfree(w);
    if (e) errno = win_errno(e);
    return e ? -1 : 0;
}

/* Heißt dieser NTSTATUS, dass Windows den Namen gerade löscht? Das Löschen steht noch aus
 * (STATUS_DELETE_PENDING), oder das Verzeichnis verschwand mitten im Aufruf (STATUS_FILE_DELETED). */
static int nt_deleting(LONG status) { return status == (LONG)0xC0000056 || status == (LONG)0xC0000123; }

/* Wie make_dir. *leaving: Es ging nicht, weil Windows noch löscht, was unter dem Pfad lag (1), oder
 * ein Verzeichnis darüber (2); sonst 0. Der Systemfehler ist derselbe wie ohne Rechte
 * (ERROR_ACCESS_DENIED), erst der NTSTATUS unterscheidet beides. Er ist in beiden Fällen gleich; ein
 * Verzeichnis, das gelöscht wird, lässt sich nicht öffnen. */
static int claim_dir(const char* path, int* leaving) {
    typedef LONG(WINAPI * LastStatus)(void);
    /* vorher nachgeschlagen, damit nichts den Status ändert */
    LastStatus status = (LastStatus)(void*)GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlGetLastNtStatus");
    wchar_t* w = wpath(path);
    DWORD e = CreateDirectoryW(w, NULL) ? 0 : GetLastError();
    *leaving = e == ERROR_ACCESS_DENIED && status && nt_deleting(status());
    xfree(w);
    if (*leaving) {
        w = wfull(path, WPATH_SHORT);
        size_t n = wcslen(w);
        while (n > 0 && (w[n - 1] == L'\\' || w[n - 1] == L'/')) n--;
        while (n > 0 && w[n - 1] != L'\\' && w[n - 1] != L'/') n--;
        w[n] = 0;
        HANDLE h = CreateFileW(w, FILE_READ_ATTRIBUTES, WIN_SHARE_ALL, NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, NULL);
        if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
        else if (nt_deleting(status())) *leaving = 2;
        xfree(w);
    }
    if (e) errno = win_errno(e);
    return e ? -1 : 0;
}

/* entfernt genau ein leeres Verzeichnis */
static int remove_dir(const char* path) {
    wchar_t* w = wpath(path);
    DWORD e = RemoveDirectoryW(w) ? 0 : GetLastError();
    xfree(w);
    if (e) errno = win_errno(e);
    return e ? -1 : 0;
}

/* Handles einer offenen Datei an die C-Bibliothek übergeben; bei einem Fehler geschlossen */
static FILE* win_file(HANDLE h, int mode) {
    static const char* const names[4] = { "rb", "wb", "ab", "wb" };
    int flags = (mode == FM_READ ? _O_RDONLY : _O_WRONLY) | (mode == FM_APPEND ? _O_APPEND : 0) | _O_BINARY | _O_NOINHERIT;
    int fd = _open_osfhandle((intptr_t)h, flags);
    if (fd < 0) {
        CloseHandle(h);
        errno = EMFILE;
        return NULL;
    }
    FILE* f = _fdopen(fd, names[mode]);
    if (!f) {
        _close(fd);
        errno = EMFILE;
    }
    return f;
}

/* Öffnet eine Datei. Sie lässt sich dabei weiter löschen, umbenennen und ersetzen (R-13.19), und
 * kein Kindprozess erbt sie (R-13.43). Eine vorhandene Datei wird geleert statt neu angelegt:
 * CREATE_ALWAYS scheitert an einer versteckten. */
static FILE* open_file(const char* path, int mode) {
    static const DWORD access[4] = { GENERIC_READ, GENERIC_WRITE, FILE_GENERIC_WRITE & ~FILE_WRITE_DATA, GENERIC_WRITE };
    static const DWORD how[4] = { OPEN_EXISTING, OPEN_ALWAYS, OPEN_ALWAYS, CREATE_NEW };
    wchar_t* w = wpath(path);
    HANDLE h = CreateFileW(w, access[mode], WIN_SHARE_ALL, NULL, how[mode], FILE_ATTRIBUTE_NORMAL, NULL);
    DWORD e = GetLastError();
    xfree(w);
    if (h == INVALID_HANDLE_VALUE) {
        errno = win_errno(e);
        return NULL;
    }
    if (mode == FM_WRITE && e == ERROR_ALREADY_EXISTS && GetFileType(h) == FILE_TYPE_DISK && !SetEndOfFile(h)) {
        e = GetLastError();
        CloseHandle(h);
        errno = win_errno(e);
        return NULL;
    }
    return win_file(h, mode);
}

/* Zeit des Dateisystems (100 ns seit 1601) */
static int64_t filetime_nanos(FILETIME ft) {
    int64_t t = (int64_t)(((uint64_t)ft.dwHighDateTime << 32) | ft.dwLowDateTime) - 116444736000000000LL;
    if (t > INT64_MAX / 100) return INT64_MAX;
    if (t < INT64_MIN / 100) return INT64_MIN;
    return t * 100;
}

static int path_info(const char* path, PathInfo* st) {
    wchar_t* w = wfull(path, WPATH_SHORT);
    /* Ein Gerät oder eine Pipe (\\.\NUL, \\.\pipe\x) ist keine Datei; schon die Frage danach
     * öffnete eine Pipe. */
    if (!wcsncmp(w, L"\\\\.\\", 4) && w[5] != L':') {
        xfree(w);
        errno = EINVAL;
        return -1;
    }
    WIN32_FILE_ATTRIBUTE_DATA a;
    DWORD e = GetFileAttributesExW(w, GetFileExInfoStandard, &a) ? 0 : GetLastError();
    if (!e && (a.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)) {
        BY_HANDLE_FILE_INFORMATION x;
        HANDLE h = CreateFileW(w, 0, WIN_SHARE_ALL, NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, NULL);
        if (h == INVALID_HANDLE_VALUE || !GetFileInformationByHandle(h, &x)) {
            e = GetLastError();
        } else {
            a.dwFileAttributes = x.dwFileAttributes;
            a.nFileSizeHigh = x.nFileSizeHigh;
            a.nFileSizeLow = x.nFileSizeLow;
            a.ftLastWriteTime = x.ftLastWriteTime;
        }
        if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
    }
    if (e == ERROR_SHARING_VIOLATION || e == ERROR_ACCESS_DENIED || e == ERROR_CANT_ACCESS_FILE) {
        /* Eine Datei, die das System ganz sperrt (pagefile.sys) oder die auf eine App des Stores zeigt
         * (python.exe in WindowsApps), kennt noch ihr Verzeichnis. */
        WIN32_FIND_DATAW fd;
        HANDLE h = FindFirstFileW(w, &fd);
        if (h != INVALID_HANDLE_VALUE) {
            FindClose(h);
            if (!is_link(&fd)) {
                a.dwFileAttributes = fd.dwFileAttributes;
                a.nFileSizeHigh = fd.nFileSizeHigh;
                a.nFileSizeLow = fd.nFileSizeLow;
                a.ftLastWriteTime = fd.ftLastWriteTime;
                e = 0;
            }
        }
    }
    xfree(w);
    if (e) {
        errno = win_errno(e);
        return -1;
    }
    st->type = (a.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) ? 1 : 0;
    st->size = (int64_t)(((uint64_t)a.nFileSizeHigh << 32) | a.nFileSizeLow);
    st->mtime = filetime_nanos(a.ftLastWriteTime);
    return 0;
}

/* Was unter dem Pfad selbst liegt, ohne einem Verweis zu folgen: 0 nichts, 1 ein Verzeichnis,
 * 2 etwas anderes */
static int path_self(const char* path) {
    wchar_t* w = wpath(path);
    DWORD a = GetFileAttributesW(w);
    int link = 0;
    if (a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_REPARSE_POINT)) {
        /* mit einem Trenner am Ende findet FindFirstFileW nichts */
        size_t n = wcslen(w);
        while (n > 0 && (w[n - 1] == L'\\' || w[n - 1] == L'/')) w[--n] = 0;
        WIN32_FIND_DATAW fd;
        HANDLE h = FindFirstFileW(w, &fd);
        link = h == INVALID_HANDLE_VALUE || is_link(&fd);
        if (h != INVALID_HANDLE_VALUE) FindClose(h);
    }
    xfree(w);
    if (a == INVALID_FILE_ATTRIBUTES) return 0;
    return (a & FILE_ATTRIBUTE_DIRECTORY) && !link ? 1 : 2;
}
#else
#define u_rename rename

/* anders als remove: ein leeres Verzeichnis bleibt (R-13.31) */
static int u_remove(const char* path) { return unlink(path); }

static int make_dir(const char* path) { return mkdir(path, 0777); }

/* unter POSIX ist ein gelöschter Name sofort frei */
static int claim_dir(const char* path, int* leaving) {
    *leaving = 0;
    return make_dir(path);
}

static int remove_dir(const char* path) { return rmdir(path); }

/* Öffnet eine Datei, die kein Kindprozess erbt (R-13.43) */
static FILE* open_mode(const char* path, int mode, mode_t rights) {
    static const char* const names[4] = { "rb", "wb", "ab", "wb" };
    static const int flags[4] = { O_RDONLY, O_WRONLY | O_CREAT | O_TRUNC, O_WRONLY | O_CREAT | O_APPEND, O_WRONLY | O_CREAT | O_EXCL };
    int fd;
    do { fd = open(path, flags[mode] | O_CLOEXEC, rights); } while (fd < 0 && errno == EINTR);
    if (fd < 0) return NULL;
    FILE* f = fdopen(fd, names[mode]);
    if (!f) {
        int e = errno;
        close(fd);
        errno = e;
    }
    return f;
}

static FILE* open_file(const char* path, int mode) { return open_mode(path, mode, 0666); }

#ifdef __APPLE__
#define ST_MTIM st_mtimespec
#else
#define ST_MTIM st_mtim
#endif

static int path_info(const char* path, PathInfo* p) {
    struct stat st;
    if (stat(path, &st) != 0) return -1;
    p->type = S_ISREG(st.st_mode) ? 0 : S_ISDIR(st.st_mode) ? 1 : 3;
    p->size = (int64_t)st.st_size;
    int64_t s = (int64_t)st.ST_MTIM.tv_sec, n = (int64_t)st.ST_MTIM.tv_nsec;
    /* s * 10^9 + n im Bereich von i64 */
    if (s > 9223372036LL || (s == 9223372036LL && n > 854775807LL)) p->mtime = INT64_MAX;
    else if (s < -9223372037LL || (s == -9223372037LL && n < 145224192LL)) p->mtime = INT64_MIN;
    else p->mtime = s < 0 ? (s + 1) * 1000000000LL + (n - 1000000000LL) : s * 1000000000LL + n;
    return 0;
}

/* wie unter Windows: 0 nichts, 1 ein Verzeichnis, 2 etwas anderes, auch ein Verweis */
static int path_self(const char* path) {
    struct stat st;
    if (lstat(path, &st) != 0) return 0;
    return S_ISDIR(st.st_mode) ? 1 : 2;
}
#endif

static rv sv(const char* s) { return rt_str_c(s); }

static int is_file(const char* p) {
    PathInfo st;
    return path_info(p, &st) == 0 && st.type == 0;
}

static int is_dir(const char* p) {
    PathInfo st;
    return path_info(p, &st) == 0 && st.type == 1;
}

/* Nennen beide Pfade dieselbe Datei, auch über einen Link oder eine andere Schreibweise? */
static int same_file(const char* a, const char* b) {
#ifdef _WIN32
    const char* p[2] = { a, b };
    HANDLE h[2];
    BY_HANDLE_FILE_INFORMATION x[2];
    int ok = 1;
    for (int i = 0; i < 2; i++) {
        wchar_t* w = wpath(p[i]);
        h[i] = CreateFileW(w, 0, WIN_SHARE_ALL, NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, NULL);
        xfree(w);
        if (h[i] == INVALID_HANDLE_VALUE || !GetFileInformationByHandle(h[i], &x[i])) ok = 0;
    }
    /* erst jetzt schließen: Die Nummern gelten, solange die Dateien offen sind */
    for (int i = 0; i < 2; i++)
        if (h[i] != INVALID_HANDLE_VALUE) CloseHandle(h[i]);
    return ok && x[0].dwVolumeSerialNumber == x[1].dwVolumeSerialNumber && x[0].nFileIndexHigh == x[1].nFileIndexHigh
        && x[0].nFileIndexLow == x[1].nFileIndexLow;
#else
    struct stat x, y;
    return stat(a, &x) == 0 && stat(b, &y) == 0 && x.st_dev == y.st_dev && x.st_ino == y.st_ino;
#endif
}

static const char* sys_err(void) {
    static RT_TLS char buf[256];
    snprintf(buf, sizeof buf, "%s (os error %d)", strerror(errno), errno);
    return buf;
}

/* Schreibt n Bytes und schließt die Datei. Ob alles angekommen ist, zeigt sich oft erst beim
 * Schließen; 0 bei Erfolg, sonst steht der Fehler in errno (R-13.31). */
static int write_close(FILE* f, const char* p, int64_t n) {
    int ok = n <= 0 || fwrite(p, 1, (size_t)n, f) == (size_t)n;
    int e = errno;
    if (fclose(f) != 0 && ok) {
        ok = 0;
        e = errno;
    }
    if (ok) return 0;
    errno = e;
    return -1;
}

/* Liest den Rest einer Datei. Ein Lesefehler mitten darin ist kein Ende (R-13.19); -1 mit errno */
static int read_rest(FILE* f, Buf* b) {
    char tmp[65536];
    size_t k;
    buf_str(b, "");
    while ((k = fread(tmp, 1, sizeof tmp, f)) > 0) buf_add(b, tmp, (int64_t)k);
    return ferror(f) ? -1 : 0;
}

/* Der ganze Inhalt, von Anfang an (R-13.19). Mit eigener Stelle je Lesen: Mehrere Threads dürfen
 * dieselbe Datei lesen. */
static int read_whole(FILE* f, Buf* b) {
    char tmp[65536];
    int64_t at = 0;
    buf_str(b, "");
    for (;;) {
#ifdef _WIN32
        OVERLAPPED o;
        memset(&o, 0, sizeof o);
        o.Offset = (DWORD)at;
        o.OffsetHigh = (DWORD)(at >> 32);
        DWORD k = 0;
        if (!ReadFile((HANDLE)_get_osfhandle(_fileno(f)), tmp, sizeof tmp, &k, &o)) {
            DWORD e = GetLastError();
            if (e == ERROR_HANDLE_EOF) return 0;
            errno = win_errno(e);
            return -1;
        }
#else
        ssize_t k = pread(fileno(f), tmp, sizeof tmp, (off_t)at);
        if (k < 0 && errno == EINTR) continue;
        if (k < 0) return -1;
#endif
        if (k == 0) return 0;
        buf_add(b, tmp, (int64_t)k);
        at += (int64_t)k;
    }
}

/* Ein Schritt von make_dirs: Unter p liegt danach ein Verzeichnis, oder das Ergebnis ist der Fehler.
 * *again: Jemand hat es gerade entfernt (AGAIN_NOW), oder Windows löscht es oder eines darüber noch
 * (AGAIN_LATER); sonst AGAIN_NEVER. */
enum { AGAIN_NEVER, AGAIN_NOW, AGAIN_LATER };
static int need_dir(const char* p, int* again) {
    int leaving, e = claim_dir(p, &leaving) == 0 ? 0 : errno;
    *again = AGAIN_NEVER;
    if (leaving) *again = AGAIN_LATER;      /* is_dir fände das Verzeichnis noch */
    else if (e && is_dir(p)) e = 0;
    else if (e == EEXIST && path_self(p) != 2) *again = AGAIN_NOW;
    return e;
}

/* Legt ein Verzeichnis mit allen fehlenden Eltern an. Ein vorhandenes ist kein Fehler; liegt dort
 * oder auf dem Weg dorthin etwas anderes, ist es einer (R-13.20). *again wie bei need_dir */
static int make_dirs(const char* path, int* again) {
    int64_t n = (int64_t)strlen(path), end = n;
    char* p = (char*)xmalloc((size_t)n + 1);
    memcpy(p, path, (size_t)n + 1);
    int e = 0;
    /* aufwärts bis zu einem Verzeichnis, das da ist oder sich anlegen lässt */
    for (;;) {
        char c = p[end];
        p[end] = 0;
        e = need_dir(p, again);
        p[end] = c;
        if (e != ENOENT) break;
        int64_t up = end;
        while (up > 0 && sys_sep(p[up - 1])) up--;
        while (up > 0 && !sys_sep(p[up - 1])) up--;
        /* ohne Eltern: ein Laufwerk oder eine Freigabe, die es nicht gibt */
        if (up == 0) break;
        while (up > 1 && sys_sep(p[up - 1])) up--;
        end = up;
    }
    while (!e && end < n) {
        while (end < n && sys_sep(p[end])) end++;
        while (end < n && !sys_sep(p[end])) end++;
        char c = p[end];
        p[end] = 0;
        e = need_dir(p, again);
        p[end] = c;
        /* das Verzeichnis darüber war eben noch da */
        if (e == ENOENT) *again = AGAIN_NOW;
    }
    xfree(p);
    if (!e) return 0;
    errno = e;
    return -1;
}

/* Puffer der Standardeingabe: gelesen wird schrittweise, was gerade da ist (M20), damit ein
   Programm wie ein Sprachserver auf eine Nachricht antworten kann, bevor die Eingabe endet. */
static char* in_buf = NULL;
static int64_t in_len = 0, in_cap = 0, in_pos = 0;
static int in_eof = 0;
static int in_err = 0;      /* errno, wenn das letzte in_fill an einem Fehler scheiterte, nicht am Ende */

static void utf8_lossy(Buf* b, const unsigned char* s, int64_t n);

#ifdef _WIN32
/* Liest von der Konsole, was bis zur Eingabetaste getippt ist, als UTF-8; 0 am Ende. Strg+Z
 * beendet die Eingabe wie beim Lesen von Bytes, steht davor noch Text, zuerst diesen. */
static int64_t con_read(char* p, int64_t cap) {
    static wchar_t high = 0;    /* erste Hälfte eines Zeichens, dessen zweite noch kommt */
    wchar_t w[1024];
    CONSOLE_READCONSOLE_CONTROL ctl;
    memset(&ctl, 0, sizeof ctl);
    ctl.nLength = sizeof ctl;
    ctl.dwCtrlWakeupMask = 1u << 0x1A;
    int k = 0;
    if (high) w[k++] = high;
    high = 0;
    DWORD room = (DWORD)(cap / 3 < 1024 ? cap / 3 : 1024) - (DWORD)k, got = 0;
    do {
        SetLastError(0);
        if (!ReadConsoleW(con_input, w + k, room, &got, &ctl)) return 0;
        /* nach Strg+C, das ein anderer behandelt */
    } while (got == 0 && GetLastError() == ERROR_OPERATION_ABORTED);
    if (got > 0 && w[k + got - 1] == 0x1A) got--;
    k += (int)got;
    if (got > 0 && w[k - 1] >= 0xD800 && w[k - 1] < 0xDC00) high = w[--k];
    if (k == 0) return high ? con_read(p, cap) : 0;
    return WideCharToMultiByte(CP_UTF8, 0, w, k, p, (int)cap, NULL, NULL);
}
#endif

/* Liest weitere Bytes an den Puffer an; 0 am Ende der Eingabe und bei einem Fehler, dann mit in_err.
   Vorher wird die Standardausgabe geschrieben, damit eine Frage vor dem Warten auf die Antwort
   sichtbar ist (R-13.21). */
static int in_fill(void) {
    in_err = 0;
    if (in_eof) return 0;
    out_flush();
    if (in_pos > 0) {
        memmove(in_buf, in_buf + in_pos, (size_t)(in_len - in_pos));
        in_len -= in_pos;
        in_pos = 0;
    }
    if (in_cap - in_len < 4096) {
        int64_t c = in_cap ? in_cap * 2 : 65536;
        in_buf = (char*)xrealloc(in_buf, (size_t)c);
        in_cap = c;
    }
    int64_t n;
#ifdef _WIN32
    if (con_input) n = con_read(in_buf + in_len, in_cap - in_len);
    else n = _read(_fileno(stdin), in_buf + in_len, (unsigned)(in_cap - in_len));
#else
    do { n = (int64_t)read(0, in_buf + in_len, (size_t)(in_cap - in_len)); } while (n < 0 && errno == EINTR);
#endif
    if (n < 0 && errno != EBADF) {
        in_err = errno ? errno : EIO;
        return 0;
    }
    /* Ein Programm ohne Standardeingabe steht an ihrem Ende. */
    if (n <= 0) { in_eof = 1; return 0; }
    in_len += n;
    return 1;
}

/* Um jedes Lesen der Eingabe: Mit mehreren Threads liest immer nur einer (R-16.18). Auch wer darauf
 * wartet, bis er an der Reihe ist, steckt in der Eingabe (R-16.6). */
static int in_begin(void) {
    if (!rt_mt) return 0;
    sync_input(1);
    mu_lock(&in_mu);
    return 1;
}

/* mt: Ergebnis von in_begin. Nach dem Lesen liegt eine Abbruchstelle; out: der gelesene Text. */
static int in_end(int mt, int st, rv* out) {
    if (!mt) return st;
    mu_unlock(&in_mu);
    sync_input(0);
    if (st) return st;
    st = rt_cancel_point();
    if (st && out) rt_drop(*out);
    return st;
}

/* Console::readLine */
static int console_read_line(rv* out) {
    int64_t e = in_pos;
    for (;;) {
        while (e < in_len && in_buf[e] != '\n') e++;
        if (e < in_len) break;
        int64_t done = e - in_pos;
        /* in_fill verschiebt den Rest an den Anfang, auch wenn nichts mehr kommt */
        int more = in_fill();
        e = in_pos + done;
        if (!more) break;
    }
    if (in_pos >= in_len) { *out = rv_null(); return ST_OK; }
    int64_t used = e < in_len ? e - in_pos + 1 : e - in_pos;
    int64_t l = e - in_pos;
    /* R-13.21: CR gehört nur vor LF zum Zeilenende; vor dem Ende der Eingabe bleibt es stehen */
    if (e < in_len && l > 0 && in_buf[in_pos + l - 1] == '\r') l--;
    /* ungültiges UTF-8 wie bei read(n) durch U+FFFD ersetzt (R-4.18, R-13.21) */
    if (utf8_valid((const unsigned char*)in_buf + in_pos, l)) {
        *out = rt_str_from(in_buf + in_pos, l);
    } else {
        Buf b = { 0 };
        utf8_lossy(&b, (const unsigned char*)in_buf + in_pos, l);
        *out = rt_str_from(b.p, b.n);
        xfree(b.p);
    }
    in_pos += used;
    return ST_OK;
}

/* Console::read(n): genau n Bytes, am Ende der Eingabe weniger, als Text mit U+FFFD (R-13.21) */
static int console_read(rv* out, int64_t n) {
    if (n < 0) return rt_throw_std("cres.core.ArgumentException", "Console::read needs a count of at least 0");
    while (in_len - in_pos < n && in_fill()) {}
    int64_t k = in_len - in_pos < n ? in_len - in_pos : n;
    Buf b = { 0 };
    utf8_lossy(&b, (const unsigned char*)(in_buf ? in_buf + in_pos : ""), k);
    in_pos += k;
    *out = rt_str_from(b.p, b.n);
    xfree(b.p);
    return ST_OK;
}

/* ---------------------------------------------------------------- Pfade als Text (R-13.20, R-13.103)
 *
 * Rein lexikalisch, ohne Dateizugriff (lexical_path in project.rs). Ein NUL-Zeichen bleibt ein
 * Zeichen wie jedes andere; erst der Zugriff auf eine Datei lehnt es ab. */

/* Länge des Präfixes, also des Laufwerks "C:" oder der Freigabe "//server/share", sonst 0 */
static int64_t path_prefix(const char* s, int64_t n) {
    if (n >= 2 && is_letter(s[0]) && s[1] == ':') return 2;
    if (n < 2 || !is_sep(s[0]) || !is_sep(s[1])) return 0;
    int64_t i = 2, a = i;
    while (i < n && !is_sep(s[i])) i++;
    if (i == a || i == n) return 0;
    a = ++i;
    while (i < n && !is_sep(s[i])) i++;
    return i > a ? i : 0;
}

/* Path::parent: der Text vor dem letzten Trenner, von einer Wurzel aber die ganze */
static int64_t path_parent(const char* s, int64_t n) {
    int64_t cut = n;
    while (cut > 0 && !is_sep(s[cut - 1])) cut--;
    if (cut == 0) return 0;
    cut--;
    int64_t root = path_prefix(s, n);
    if (root < n && is_sep(s[root])) root++;
    else if (root == 2) root = 0;       /* "C:a/b" beginnt an keiner Wurzel */
    return cut < root ? root : cut;
}

typedef struct { const char* p; int64_t n; } PathPart;

/* Ein Pfad in Teilen; sie zeigen in den Text. Ein Präfix gibt es nur unter Windows. */
typedef struct {
    PathPart prefix;
    int rooted;
    int64_t n, cap;
    PathPart* parts;
} LexPath;

static int part_up(PathPart x) { return x.n == 2 && x.p[0] == '.' && x.p[1] == '.'; }

/* Hängt die Teile von s ab der Stelle i an; sep sagt, was sie trennt. */
static void lex_add(LexPath* lp, const char* s, int64_t i, int64_t n, int (*sep)(char)) {
    while (i < n) {
        while (i < n && sep(s[i])) i++;
        PathPart x = { s + i, 0 };
        while (i < n && !sep(s[i])) i++;
        x.n = s + i - x.p;
        if (x.n == 0 || (x.n == 1 && x.p[0] == '.')) continue;
        if (part_up(x)) {
            if (lp->n > 0 && !part_up(lp->parts[lp->n - 1])) {
                lp->n--;
                continue;
            }
            if (lp->rooted) continue;
        }
        if (lp->n == lp->cap) {
            lp->cap = lp->cap ? lp->cap * 2 : 32;
            lp->parts = (PathPart*)xrealloc(lp->parts, sizeof(PathPart) * (size_t)lp->cap);
        }
        lp->parts[lp->n++] = x;
    }
}

static void lex_path(const char* s, int64_t n, LexPath* lp) {
    memset(lp, 0, sizeof *lp);
    int64_t i = 0;
#ifdef _WIN32
    i = path_prefix(s, n);
    lp->prefix.p = s;
    lp->prefix.n = i;
    /* eine Freigabe hat immer eine Wurzel */
    if (i > 2) lp->rooted = 1;
#endif
    if (i < n && is_sep(s[i])) lp->rooted = 1;
    lex_add(lp, s, i, n, is_sep);
}

/* der ganze Pfad mit / als Trenner; ohne Teile "." */
static void lex_text(const LexPath* lp, Buf* out) {
    int64_t start = out->n;
    buf_slashed(out, lp->prefix.n ? lp->prefix.p : "", lp->prefix.n);
    if (lp->rooted) buf_str(out, "/");
    for (int64_t i = 0; i < lp->n; i++) {
        if (i > 0) buf_str(out, "/");
        buf_add(out, lp->parts[i].p, lp->parts[i].n);
    }
    if (out->n == start) buf_str(out, ".");
}

/* Gleiches Präfix: ein Laufwerksbuchstabe ohne Rücksicht auf Groß- und Kleinschreibung */
static int same_prefix(PathPart a, PathPart b) {
    if (a.n != b.n) return 0;
    if (a.n == 2) return (a.p[0] | 0x20) == (b.p[0] | 0x20);
    for (int64_t i = 0; i < a.n; i++)
        if (a.p[i] != b.p[i] && !(is_sep(a.p[i]) && is_sep(b.p[i]))) return 0;
    return 1;
}

/* die Teile von t unterhalb von base; null, wenn t nicht darin liegt */
static rv lex_relative(const LexPath* t, const LexPath* base) {
    if (!same_prefix(t->prefix, base->prefix) || t->rooted != base->rooted || base->n > t->n) return rv_null();
    for (int64_t i = 0; i < base->n; i++)
        if (t->parts[i].n != base->parts[i].n || memcmp(t->parts[i].p, base->parts[i].p, (size_t)t->parts[i].n)) return rv_null();
    LexPath rest;
    memset(&rest, 0, sizeof rest);
    rest.parts = t->parts + base->n;
    rest.n = t->n - base->n;
    if (rest.n > 0 && part_up(rest.parts[0])) return rv_null();
    Buf b = { 0 };
    lex_text(&rest, &b);
    return buf_take(&b);
}

/* Arbeitsverzeichnis des Prozesses */
static void current_dir(Buf* out) {
#ifdef _WIN32
    wchar_t* w = wfull(".", 0x7fff);
    char* u = w2u8(w);
    buf_str(out, u);
    xfree(u);
    xfree(w);
#else
    size_t cap = 1024;
    char* p = (char*)xmalloc(cap);
    while (!getcwd(p, cap)) {
        if (errno != ERANGE) {
            p[0] = 0;
            break;
        }
        cap *= 2;
        p = (char*)xrealloc(p, cap);
    }
    buf_str(out, p);
    xfree(p);
#endif
}

/* Absoluter Pfad mit / als Trenner, . und .. rein textuell aufgelöst (V-13.8); ein leerer Pfad
 * ist das Arbeitsverzeichnis. Vom System kommt nur dieses: Den Text selbst kürzte Windows (Punkte und
 * Leerzeichen am Ende) oder deutete ihn um (NUL). */
static void normalize_path(const char* s, int64_t n, Buf* out) {
    LexPath lp;
    Buf cwd = { 0 };
    buf_str(&cwd, "");
#ifdef _WIN32
    int64_t prefix = path_prefix(s, n);
    Buf full = { 0 };
    buf_str(&full, "");
    if (n > 3 && is_sep(s[0]) && is_sep(s[1]) && (s[2] == '?' || s[2] == '.') && is_sep(s[3]) && !memchr(s, 0, (size_t)n)) {
        /* "//?/C:/a" und "//./C:" liest nur das System */
        wchar_t* w = wfull(s, 0x7fffffff);
        char* u = w2u8(w);
        const char* p = u;
        if (!strncmp(p, "\\\\?\\UNC\\", 8)) {
            buf_str(&full, "//");
            p += 8;
        } else if (!strncmp(p, "\\\\?\\", 4) && is_letter(p[4]) && p[5] == ':') {
            p += 4;
        }
        buf_str(&full, p);
        /* "//?/C:/a/.." wird in Windows zu "\\?\C:", ohne den Trenner der Wurzel */
        if (full.n == 2) buf_str(&full, "/");
        xfree(u);
        xfree(w);
    } else if (prefix == 2 && (n == 2 || !is_sep(s[2]))) {
        /* "C:a": jedes Laufwerk hat sein Arbeitsverzeichnis */
        char drive[3] = { s[0], ':', 0 };
        wchar_t* w = wfull(drive, 0x7fff);
        char* u = w2u8(w);
        buf_str(&full, u);
        buf_str(&full, "/");
        buf_add(&full, s + 2, n - 2);
        xfree(u);
        xfree(w);
    } else {
        if (!prefix && !(n > 1 && is_sep(s[0]) && is_sep(s[1]))) {
            current_dir(&cwd);
            if (n > 0 && is_sep(s[0])) {
                buf_add(&full, cwd.p, path_prefix(cwd.p, cwd.n));
            } else {
                buf_add(&full, cwd.p, cwd.n);
                buf_str(&full, "/");
            }
        }
        buf_add(&full, s, n);
    }
    lex_path(full.p, full.n, &lp);
    lex_text(&lp, out);
    xfree(full.p);
#else
    memset(&lp, 0, sizeof lp);
    lp.rooted = 1;
    /* Im Namen des Arbeitsverzeichnisses ist \ ein Zeichen wie jedes andere. */
    if (n == 0 || !is_sep(s[0])) current_dir(&cwd);
    lex_add(&lp, cwd.p, 0, cwd.n, sys_sep);
    lex_add(&lp, s, 0, n, is_sep);
    lex_text(&lp, out);
#endif
    xfree(lp.parts);
    xfree(cwd.p);
}

/* ---------------------------------------------------------------- Prozesse und Programmpfad (R-13.43 bis R-13.45) */

/* Text aus Bytes; ungültiges UTF-8 wird je Byte durch U+FFFD ersetzt (R-13.43) */
static void utf8_lossy(Buf* b, const unsigned char* s, int64_t n) {
    int64_t i = 0;
    buf_str(b, "");
    while (i < n) {
        int64_t j = i;
        while (j < n && s[j] < 0x80) j++;
        if (j > i) { buf_add(b, (const char*)s + i, j - i); i = j; continue; }
        int k = (s[i] & 0xe0) == 0xc0 ? 2 : (s[i] & 0xf0) == 0xe0 ? 3 : (s[i] & 0xf8) == 0xf0 ? 4 : 0;
        if (k && i + k <= n && utf8_valid(s + i, k)) { buf_add(b, (const char*)s + i, k); i += k; }
        else { buf_str(b, "\xef\xbf\xbd"); i++; }
    }
}

/* Text vom System (Argument, Umgebungsvariable, Dateiname); ungültiges UTF-8 wird U+FFFD */
static rv sys_text_n(const char* s, int64_t n) {
    if (utf8_valid((const unsigned char*)s, n)) return rt_str_from(s, n);
    Buf b = { 0 };
    utf8_lossy(&b, (const unsigned char*)s, n);
    return buf_take(&b);
}

static rv sys_text(const char* s) { return sys_text_n(s, (int64_t)strlen(s)); }

/* Ein Programm mit seinen Argumenten, vor dem Start geprüft (R-13.43) */
typedef struct {
    RStr* program;          /* wie übergeben; steht in Meldungen und in der IOException */
    int64_t argc;
    const char** argv;
    const char* work;       /* Arbeitsverzeichnis oder NULL */
    Buf exe;                /* der Pfad des Programms, unter POSIX ohne Trenner nur sein Name */
#ifdef _WIN32
    wchar_t* app;           /* Datei, die CreateProcessW startet */
    wchar_t* line;          /* die ganze Kommandozeile */
#else
    Buf tries;              /* die Pfade, unter denen das Programm liegen kann, jeder mit NUL am Ende */
#endif
} ProcCmd;

static void cmd_free(ProcCmd* c) {
    xfree((void*)c->argv);
    xfree(c->exe.p);
#ifdef _WIN32
    xfree(c->app);
    xfree(c->line);
#else
    xfree(c->tries.p);
#endif
}

/* "programm: …" als Fehlertext */
static void cmd_fault(const ProcCmd* c, Buf* err, const char* what) {
    buf_add(err, c->program->data, c->program->len);
    buf_str(err, ": ");
    buf_str(err, what);
}

/* IOException mit dem Programm als Pfad; verbraucht err */
static int cmd_throw(const ProcCmd* c, Buf* err) {
    return io_error_text(err, rt_str_from(c->program->data, c->program->len));
}

#ifdef _WIN32
static void win_fault(const ProcCmd* c, Buf* err, const char* what, DWORD code) {
    wchar_t* msg = NULL;
    if (!what)
        FormatMessageW(FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS,
                       NULL, code, 0, (LPWSTR)&msg, 0, NULL);
    char* u = msg ? w2u8(msg) : NULL;
    if (msg) LocalFree(msg);
    if (u) {
        size_t k = strlen(u);
        while (k > 0 && (u[k - 1] == '\n' || u[k - 1] == '\r' || u[k - 1] == ' ' || u[k - 1] == '.')) u[--k] = 0;
    }
    cmd_fault(c, err, what ? what : u ? u : "cannot start");
    buf_fmt(err, " (os error %lu)", (unsigned long)code);
    xfree(u);
}

/* Argument nach den Regeln der C-Laufzeit von Windows (CommandLineToArgvW). Sie trennt nur an Leerzeichen und
 * Tabulator; nur deshalb steht ein Argument in Anführungszeichen. */
static void win_quote(Buf* b, const char* a) {
    int quote = !*a || strpbrk(a, " \t");
    if (quote) buf_str(b, "\"");
    for (const char* p = a;; p++) {
        int64_t bs = 0;
        while (*p == '\\') { p++; bs++; }
        /* Rückstriche zählen nur vor einem Anführungszeichen doppelt */
        int64_t n = *p == '"' ? bs * 2 + 1 : !*p && quote ? bs * 2 : bs;
        for (int64_t i = 0; i < n; i++) buf_str(b, "\\");
        if (!*p) break;
        buf_add(b, p, 1);
    }
    if (quote) buf_str(b, "\"");
}

/* Text innerhalb der Kommandozeile von cmd.exe: Ein % ersetzt sonst Variablen, auch zwischen
 * Anführungszeichen. %cd:~,% ist ein leerer Ausschnitt des Arbeitsverzeichnisses; davor bleibt das
 * einzelne % stehen. */
static void bat_text(Buf* b, const char* a) {
    int64_t bs = 0;
    for (const char* p = a; *p; p++) {
        if (*p == '"') {
            /* die Rückstriche davor und das Anführungszeichen verdoppeln */
            for (; bs > 0; bs--) buf_str(b, "\\");
            buf_str(b, "\"");
        } else if (*p == '%') {
            buf_str(b, "%%cd:~,");
        }
        bs = *p == '\\' ? bs + 1 : 0;
        buf_add(b, p, 1);
    }
}

/* Argument einer Batchdatei: cmd.exe zerlegt die Zeile nach eigenen Regeln und führte sonst aus,
 * was hinter einem & steht (wie Rust seit CVE-2024-24576) */
static void bat_quote(Buf* b, const char* a) {
    size_t n = strlen(a);
    int quote = n == 0 || a[n - 1] == '\\';
    for (const unsigned char* p = (const unsigned char*)a; *p && !quote; p++) {
        int plain = (*p >= '0' && *p <= '9') || is_letter((char)*p) || strchr("#$*+-./:?@\\_", *p) != NULL;
        /* U+0080 bis U+009F sind Steuerzeichen */
        if (*p < 0x80 ? !plain : *p == 0xC2 && p[1] < 0xA0) quote = 1;
    }
    if (quote) buf_str(b, "\"");
    bat_text(b, a);
    if (quote) {
        for (size_t k = n; k > 0 && a[k - 1] == '\\'; k--) buf_str(b, "\\");
        buf_str(b, "\"");
    }
}

/* der volle Pfad, wenn dort eine Datei liegt, sonst NULL */
static wchar_t* win_program_at(const char* path) {
    /* Bis MAX_PATH ohne den Vorsatz für lange Pfade: cmd.exe versteht ihn nicht (Batchdateien) */
    wchar_t* w = wfull(path, MAX_PATH - 1);
    DWORD a = GetFileAttributesW(w);
    if (a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY)) return w;
    xfree(w);
    return NULL;
}

/* .exe darf fehlen (R-13.43). Steht im Namen ein Punkt, gilt zuerst der Name selbst, sonst der mit
 * .exe; bare lässt auch eine Datei ohne Endung zu. */
static wchar_t* win_program(const char* path, int bare) {
    const char* file = path + strlen(path);
    while (file > path && !is_sep(file[-1])) file--;
    if (!*file) return NULL;
    Buf exe = { 0 };
    buf_fmt(&exe, "%s.exe", path);
    int dot = strchr(file, '.') != NULL;
    wchar_t* w = dot ? win_program_at(path) : NULL;
    if (!w) w = win_program_at(exe.p);
    if (!w && !dot && bare) w = win_program_at(path);
    xfree(exe.p);
    return w;
}

/* R-13.103: Eine vorhandene Variable behält ihre Schreibweise. SetEnvironmentVariableW hält sich daran, aber für einen
 * leeren Wert nimmt _wputenv_s die Variable vorher heraus; deshalb bekommt `name` hier die vorhandene Schreibweise.
 * Der Aufrufer hält env_mu. */
static void env_spelling(wchar_t* name, size_t len) {
    wchar_t* all = GetEnvironmentStringsW();
    if (!all) return;
    for (wchar_t* e = all; *e; e += wcslen(e) + 1)
        if (wcslen(e) > len && e[len] == L'=' && CompareStringOrdinal(e, (int)len, name, (int)len, TRUE) == CSTR_EQUAL) {
            memcpy(name, e, len * sizeof *name);
            break;
        }
    FreeEnvironmentStringsW(all);
}

/* Sucht ein Programm ohne Pfad in den Verzeichnissen von PATH, und nur dort: CreateProcessW sähe
 * zuerst neben dem eigenen Programm und im Arbeitsverzeichnis nach. */
static wchar_t* win_search(const char* name) {
    mu_lock(&env_mu);
    DWORD need = GetEnvironmentVariableW(L"PATH", NULL, 0);
    wchar_t* path = (wchar_t*)xmalloc(sizeof(wchar_t) * ((size_t)need + 1));
    DWORD got = need ? GetEnvironmentVariableW(L"PATH", path, need) : 0;
    path[got < need ? got : 0] = 0;
    mu_unlock(&env_mu);
    char* dirs = w2u8(path);
    xfree(path);
    wchar_t* found = NULL;
    for (const char* p = dirs; *p && !found;) {
        Buf at = { 0 };
        buf_str(&at, "");
        /* Anführungszeichen halten ein ; im Namen eines Verzeichnisses zusammen */
        for (int quoted = 0; *p && (quoted || *p != ';'); p++) {
            if (*p == '"') quoted = !quoted;
            else buf_add(&at, p, 1);
        }
        if (*p == ';') p++;
        if (at.n) {
            if (!is_sep(at.p[at.n - 1])) buf_str(&at, "/");
            buf_str(&at, name);
            found = win_program(at.p, 0);
        }
        xfree(at.p);
    }
    xfree(dirs);
    return found;
}

/* Programm und Kommandozeile für CreateProcessW; 0 bei Erfolg, sonst steht der Fehler in err */
static int cmd_resolve(ProcCmd* c, Buf* err) {
    const char* name = c->program->data;
    c->app = strpbrk(name, "/\\") || (is_letter(name[0]) && name[1] == ':') ? win_program(name, 1) : win_search(name);
    if (!c->app) {
        win_fault(c, err, "program not found", ERROR_FILE_NOT_FOUND);
        return -1;
    }
    size_t n = wcslen(c->app);
    int bat = n > 4 && (!_wcsicmp(c->app + n - 4, L".bat") || !_wcsicmp(c->app + n - 4, L".cmd"));
    char* exe = w2u8(c->app);
    Buf line = { 0 };
    buf_str(&line, bat ? "cmd.exe /e:ON /v:OFF /d /c \"\"" : "\"");
    if (bat) bat_text(&line, exe);
    else buf_str(&line, exe);
    buf_str(&line, "\"");
    xfree(exe);
    for (int64_t i = 0; i < c->argc; i++) {
        buf_str(&line, " ");
        if (!bat) {
            win_quote(&line, c->argv[i]);
        } else if (strpbrk(c->argv[i], "\r\n")) {
            /* cmd.exe bricht die Zeile dort ab */
            cmd_fault(c, err, "an argument for a batch file must not contain a line break");
            xfree(line.p);
            return -1;
        } else {
            bat_quote(&line, c->argv[i]);
        }
    }
    if (bat) {
        buf_str(&line, "\"");
        UINT need = GetSystemDirectoryW(NULL, 0);
        c->app = (wchar_t*)xrealloc(c->app, sizeof(wchar_t) * ((size_t)need + 16));
        c->app[0] = 0;
        GetSystemDirectoryW(c->app, need);
        wcscat(c->app, L"\\cmd.exe");
    }
    c->line = u8w(line.p);
    xfree(line.p);
    return 0;
}

/* Startet den Prozess mit den drei Strömen h; er erbt nur sie (R-13.43). Mit job gehört er dazu.
 * 0 bei Erfolg, sonst steht der Fehler in err. */
static int win_spawn(const ProcCmd* c, HANDLE h[3], HANDLE job, HANDLE* process, Buf* err) {
    HANDLE give[3];
    DWORD n = 0;
    for (int i = 0; i < 3; i++) {
        int seen = !h[i] || h[i] == INVALID_HANDLE_VALUE;
        for (DWORD k = 0; k < n; k++) seen |= give[k] == h[i];
        if (!seen) give[n++] = h[i];
    }
    STARTUPINFOEXW si;
    memset(&si, 0, sizeof si);
    si.StartupInfo.cb = sizeof si;
    si.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
    si.StartupInfo.hStdInput = h[0];
    si.StartupInfo.hStdOutput = h[1];
    si.StartupInfo.hStdError = h[2];
    SIZE_T size = 0;
    InitializeProcThreadAttributeList(NULL, 1, 0, &size);
    si.lpAttributeList = (LPPROC_THREAD_ATTRIBUTE_LIST)xmalloc(size);
    PROCESS_INFORMATION pi;
    memset(&pi, 0, sizeof pi);
    wchar_t* work = c->work ? u8w(c->work) : NULL;
    BOOL ok = InitializeProcThreadAttributeList(si.lpAttributeList, 1, 0, &size);
    DWORD last = ok ? 0 : GetLastError();
    if (ok) {
        if (n) ok = UpdateProcThreadAttribute(si.lpAttributeList, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST, give, n * sizeof(HANDLE), NULL, NULL);
        if (ok)
            ok = CreateProcessW(c->app, c->line, NULL, NULL, n > 0, EXTENDED_STARTUPINFO_PRESENT | (job ? CREATE_SUSPENDED : 0),
                                NULL, work, &si.StartupInfo, &pi);
        if (!ok) last = GetLastError();
        DeleteProcThreadAttributeList(si.lpAttributeList);
    }
    xfree(si.lpAttributeList);
    xfree(work);
    if (!ok) {
        win_fault(c, err, NULL, last);
        return -1;
    }
    if (job) {
        AssignProcessToJobObject(job, pi.hProcess);
        ResumeThread(pi.hThread);
    }
    CloseHandle(pi.hThread);
    *process = pi.hProcess;
    return 0;
}

/* leere temporäre Datei, die mit dem letzten Handle verschwindet; ein Kindprozess kann sie erben */
static HANDLE win_temp(void) {
    static volatile LONG64 count = 0;
    DWORD need = GetTempPathW(0, NULL);
    wchar_t* dir = (wchar_t*)xmalloc(sizeof(wchar_t) * ((size_t)need + 1));
    dir[0] = 0;
    GetTempPathW(need + 1, dir);
    char* u = w2u8(dir);
    xfree(dir);
    HANDLE h = INVALID_HANDLE_VALUE;
    SECURITY_ATTRIBUTES sa = { sizeof sa, NULL, TRUE };
    for (int attempt = 0; attempt < 1000; attempt++) {
        Buf name = { 0 };
        buf_fmt(&name, "%scres-%lx-%llx.tmp", u, (unsigned long)GetCurrentProcessId(), (unsigned long long)InterlockedIncrement64(&count));
        wchar_t* w = wpath(name.p);
        xfree(name.p);
        h = CreateFileW(w, GENERIC_READ | GENERIC_WRITE, WIN_SHARE_ALL, &sa, CREATE_NEW,
                        FILE_ATTRIBUTE_TEMPORARY | FILE_FLAG_DELETE_ON_CLOSE, NULL);
        DWORD e = GetLastError();
        xfree(w);
        SetLastError(e);
        if (h != INVALID_HANDLE_VALUE || e != ERROR_FILE_EXISTS) break;
    }
    DWORD e = GetLastError();
    xfree(u);
    SetLastError(e);
    return h;
}

/* Inhalt einer Ausgabedatei, wie er jetzt ist: Ein Kind des Prozesses schreibt vielleicht weiter.
 * Die Stelle, an der es schreibt, teilen sich alle Kopien von h; gelesen wird deshalb über ein
 * eigenes Handle. */
static void temp_text(HANDLE h, Buf* out) {
    LARGE_INTEGER size;
    Buf raw = { 0 };
    buf_str(&raw, "");
    if (!GetFileSizeEx(h, &size)) size.QuadPart = 0;
    HANDLE own = ReOpenFile(h, GENERIC_READ, WIN_SHARE_ALL, 0);
    HANDLE from = own != INVALID_HANDLE_VALUE ? own : h;
    if (from == h) SetFilePointer(h, 0, NULL, FILE_BEGIN);
    char tmp[65536];
    while (raw.n < size.QuadPart) {
        DWORD got = 0, k = (DWORD)(size.QuadPart - raw.n < (int64_t)sizeof tmp ? size.QuadPart - raw.n : (int64_t)sizeof tmp);
        if (!ReadFile(from, tmp, k, &got, NULL) || got == 0) break;
        buf_add(&raw, tmp, got);
    }
    if (from != h) CloseHandle(own);
    utf8_lossy(out, (const unsigned char*)raw.p, raw.n);
    xfree(raw.p);
}
#else
static int cmd_resolve(ProcCmd* c, Buf* err) {
    (void)err;
    const char* p = c->program->data;
    buf_str(&c->exe, "");
    /* Ein Pfad gilt ab dem Arbeitsverzeichnis des Aufrufers, auch mit workDir */
    if (p[0] != '/' && strchr(p, '/')) {
        current_dir(&c->exe);
        if (c->exe.n) buf_str(&c->exe, "/");
    }
    buf_add(&c->exe, p, c->program->len);
    if (strchr(p, '/')) {
        buf_add(&c->tries, c->exe.p, c->exe.n + 1);
        return 0;
    }
    /* Ein Name ohne Trenner liegt in einem der Verzeichnisse von PATH; ein leerer Eintrag ist das
     * Arbeitsverzeichnis des Prozesses. execvp sucht ebenso, nimmt aber ohne PATH die Verzeichnisse
     * des Systems und gibt eine Datei ohne #! an eine Shell weiter (R-13.43). */
    mu_lock(&env_mu);
    const char* dir = getenv("PATH");
    while (dir) {
        const char* end = strchr(dir, ':');
        size_t n = end ? (size_t)(end - dir) : strlen(dir);
        buf_add(&c->tries, dir, (int64_t)n);
        if (n && dir[n - 1] != '/') buf_str(&c->tries, "/");
        buf_add(&c->tries, p, c->program->len + 1);
        dir = end ? end + 1 : NULL;
    }
    mu_unlock(&env_mu);
    return 0;
}

/* Ersetzt den Prozess durch das erste der Programme in tries; liefert sonst den Fehler. Läuft nach
 * fork und ruft deshalb nur execv. */
static int posix_exec(const Buf* tries, char** av) {
    int denied = 0;
    for (const char* p = tries->p; p && p < tries->p + tries->n; p += strlen(p) + 1) {
        execv(p, av);
        if (errno == EACCES) denied = 1;
        else if (errno != ENOENT && errno != ENOTDIR && errno != ESTALE && errno != ENODEV && errno != ETIMEDOUT) return errno;
    }
    return denied ? EACCES : ENOENT;
}

/* Startet den Prozess mit den drei Strömen fd (-1: der des Aufrufers); mit bind endet er mit dem
 * Aufrufer. Liefert die Nummer des Prozesses oder -1; dann steht der Fehler in err. */
static pid_t posix_spawn_child(const ProcCmd* c, const int fd[3], int bind, Buf* err) {
    char** av = (char**)xmalloc(sizeof(char*) * (size_t)(c->argc + 2));
    av[0] = c->exe.p;
    for (int64_t i = 0; i < c->argc; i++) av[i + 1] = (char*)c->argv[i];
    av[c->argc + 1] = NULL;
    int report[2] = { -1, -1 };
    mu_lock(&spawn_mu);
#ifdef __linux__
    pid_t caller = getpid();
#endif
    pid_t pid = -1;
    if (pipe(report) == 0) {
        fcntl(report[0], F_SETFD, FD_CLOEXEC);
        fcntl(report[1], F_SETFD, FD_CLOEXEC);
        pid = fork();
    }
    if (pid == 0) {
        int e = 0;
        /* die Laufzeit schaltet das Signal für das Programm ab; das Kind beginnt wie gewohnt */
        signal(SIGPIPE, SIG_DFL);
#ifdef __linux__
        /* Process::call: der Prozess endet mit dem Aufrufer; ist der schon fort, gar nicht erst starten */
        if (bind) {
            prctl(PR_SET_PDEATHSIG, SIGKILL);
            if (getppid() != caller) _exit(127);
        }
#endif
        if (c->work && chdir(c->work) != 0) e = errno;
        for (int i = 0; i < 3 && !e; i++) {
            if (fd[i] < 0) continue;
            /* erst über die drei Ströme heben, damit dup2 keinen überschreibt, der noch gebraucht wird */
            int high = fcntl(fd[i], F_DUPFD_CLOEXEC, 3);
            if (high < 0 || dup2(high, i) < 0) e = errno;
        }
        if (!e) e = posix_exec(&c->tries, av);
        ssize_t w = write(report[1], &e, sizeof e);
        (void)w;
        _exit(127);
    }
    int e = errno;
    mu_unlock(&spawn_mu);
    (void)bind;
    xfree((void*)av);
    if (report[1] >= 0) close(report[1]);
    if (pid >= 0) {
        int child = 0;
        ssize_t got;
        do { got = read(report[0], &child, sizeof child); } while (got < 0 && errno == EINTR);
        if (got == (ssize_t)sizeof child) {
            while (waitpid(pid, NULL, 0) < 0 && errno == EINTR) {}
            pid = -1;
            e = child;
        }
    }
    if (report[0] >= 0) close(report[0]);
    if (pid < 0) {
        errno = e;
        cmd_fault(c, err, sys_err());
    }
    return pid;
}

static int posix_exit_code(int status) {
    return WIFEXITED(status) ? WEXITSTATUS(status) : WIFSIGNALED(status) ? 128 + WTERMSIG(status) : -1;
}

/* leere temporäre Datei ohne Namen */
static int posix_temp(void) {
    const char* d = getenv("TMPDIR");
    Buf name = { 0 };
    buf_fmt(&name, "%s/cresXXXXXX", d && *d ? d : "/tmp");
    mu_lock(&spawn_mu);
    int fd = mkstemp(name.p);
    if (fd >= 0) fcntl(fd, F_SETFD, FD_CLOEXEC);
    mu_unlock(&spawn_mu);
    int e = errno;
    if (fd >= 0) unlink(name.p);
    xfree(name.p);
    errno = e;
    return fd;
}

/* wie unter Windows: der Inhalt, wie er jetzt ist */
static void temp_text(int fd, Buf* out) {
    struct stat st;
    Buf raw = { 0 };
    buf_str(&raw, "");
    if (fstat(fd, &st) != 0) st.st_size = 0;
    char tmp[65536];
    while (raw.n < (int64_t)st.st_size) {
        size_t k = (int64_t)st.st_size - raw.n < (int64_t)sizeof tmp ? (size_t)(st.st_size - raw.n) : sizeof tmp;
        ssize_t got = pread(fd, tmp, k, (off_t)raw.n);
        if (got < 0 && errno == EINTR) continue;
        if (got <= 0) break;
        buf_add(&raw, tmp, got);
    }
    utf8_lossy(out, (const unsigned char*)raw.p, raw.n);
    xfree(raw.p);
}
#endif

/* Programm, Argumente (string[]) und Arbeitsverzeichnis (string?) prüfen und auflösen. 0 bei Erfolg,
 * sonst steht der Fehler in err. cmd_free räumt in beiden Fällen auf. */
static int cmd_make(ProcCmd* c, rv program, rv args, rv work, Buf* err) {
    memset(c, 0, sizeof *c);
    c->program = rt_s(program);
    RObj* list = args.tag == RT_OBJ ? (RObj*)args.v.p : NULL;
    c->argc = list ? list->len : 0;
    c->argv = (const char**)xmalloc(sizeof(char*) * (size_t)(c->argc + 1));
    int nul = memchr(c->program->data, 0, (size_t)c->program->len) != NULL;
    for (int64_t i = 0; i < c->argc; i++) {
        RStr* a = rt_s(list->slots[i]);
        c->argv[i] = a->data;
        nul |= memchr(a->data, 0, (size_t)a->len) != NULL;
    }
    if (nul || path_fault(c->program)) {
        cmd_fault(c, err, nul ? "the program or an argument contains a NUL character" : path_fault(c->program));
        return -1;
    }
    if (work.tag != RT_NULL) {
        RStr* w = rt_s(work);
        c->work = w->data;
        if (path_fault(w) || !is_dir(w->data)) {
            cmd_fault(c, err, "working directory ");
            buf_add(err, w->data, w->len);
            buf_str(err, " does not exist");
            return -1;
        }
    }
    return cmd_resolve(c, err);
}

#ifdef _WIN32
/* Job für die Prozesse von Process::call (M32): Endet der Aufrufer, schließt das System den
   Job und beendet damit den gestarteten Prozess; dessen eigene Kindprozesse gehören nicht
   dazu. NULL, wenn es keinen Job gibt. Aufruf unter spawn_mu. */
static HANDLE call_job(void) {
    static HANDLE job = NULL;
    static int tried = 0;
    if (!tried) {
        tried = 1;
        job = CreateJobObjectW(NULL, NULL);
        if (job) {
            JOBOBJECT_EXTENDED_LIMIT_INFORMATION info;
            memset(&info, 0, sizeof info);
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK;
            if (!SetInformationJobObject(job, JobObjectExtendedLimitInformation, &info, sizeof info)) {
                CloseHandle(job);
                job = NULL;
            }
        }
    }
    return job;
}
#endif

/* Prozess starten und warten (R-13.43). Ohne out erbt er die Standardströme (Process::call)
   und endet mit dem Aufrufer (M32: Job unter Windows, PR_SET_PDEATHSIG unter Linux);
   sonst gehen sie über temporäre Dateien, damit große Ein- und Ausgaben ohne Lese-Thread nicht
   verklemmen und das Warten mit dem Prozess endet, nicht erst mit seinen Kindern (Process::run).
   Mit mehreren Threads ist das Warten eine Abbruchstelle (R-16.6): Dann endet der Prozess wie bei
   der Freigabe eines Child (R-13.68), das Ergebnis ist ST_FATAL.
   0 bei Erfolg, -1 bei einem Fehler, sein Text steht in err. */
static int process_run(const ProcCmd* c, const char* input, int64_t input_len, int* code, Buf* out, Buf* errout, Buf* err) {
    out_flush();
    fflush(stderr);
#ifdef _WIN32
    HANDLE h[3] = { INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE };
    int r = 0;
    for (int i = 0; i < 3 && !r; i++) {
        if (out) {
            h[i] = win_temp();
            if (h[i] == INVALID_HANDLE_VALUE) {
                win_fault(c, err, "no temporary file", GetLastError());
                r = -1;
            }
        } else {
            static const DWORD ids[3] = { STD_INPUT_HANDLE, STD_OUTPUT_HANDLE, STD_ERROR_HANDLE };
            HANDLE s = GetStdHandle(ids[i]);
            if (!s || s == INVALID_HANDLE_VALUE || !DuplicateHandle(GetCurrentProcess(), s, GetCurrentProcess(), &h[i], 0, TRUE, DUPLICATE_SAME_ACCESS))
                h[i] = INVALID_HANDLE_VALUE;
        }
    }
    if (!r && out) {
        DWORD put;
        for (int64_t pos = 0; pos < input_len && !r; pos += put) {
            DWORD k = (DWORD)(input_len - pos > (1 << 30) ? (1 << 30) : input_len - pos);
            if (!WriteFile(h[0], input + pos, k, &put, NULL) || put == 0) {
                win_fault(c, err, "cannot store the input", GetLastError());
                r = -1;
            }
        }
        SetFilePointer(h[0], 0, NULL, FILE_BEGIN);
    }
    HANDLE process = NULL;
    if (!r) {
        mu_lock(&spawn_mu);
        r = win_spawn(c, h, out ? NULL : call_job(), &process, err);
        mu_unlock(&spawn_mu);
    }
    if (!r) {
        DWORD ec = 0;
        while (WaitForSingleObject(process, rt_mt && !r ? 20 : INFINITE) == WAIT_TIMEOUT) {
            r = rt_cancel_point();
            if (r) TerminateProcess(process, 137);
        }
        if (!r) r = rt_cancel_point();
        GetExitCodeProcess(process, &ec);
        CloseHandle(process);
        *code = (int)ec;
        if (out && !r) {
            temp_text(h[1], out);
            temp_text(h[2], errout);
        }
    }
    for (int i = 0; i < 3; i++)
        if (h[i] != INVALID_HANDLE_VALUE) CloseHandle(h[i]);
    return r;
#else
    int fd[3] = { -1, -1, -1 };
    int r = 0;
    for (int i = 0; i < 3 && !r && out; i++) {
        fd[i] = posix_temp();
        if (fd[i] < 0) r = -1;
    }
    for (int64_t pos = 0; !r && out && pos < input_len;) {
        ssize_t put = write(fd[0], input + pos, (size_t)(input_len - pos));
        if (put > 0) pos += put;
        else if (put == 0 || errno != EINTR) r = -1;
    }
    if (r) {
        cmd_fault(c, err, sys_err());
    } else {
        if (out) lseek(fd[0], 0, SEEK_SET);
        pid_t pid = posix_spawn_child(c, fd, !out, err);
        if (pid < 0) {
            r = -1;
        } else {
            int status = 0;
            pid_t got = 0;
            for (long step = 1; got == 0; step = step * 2 > 20 ? 20 : step * 2) {
                do { got = waitpid(pid, &status, rt_mt && !r ? WNOHANG : 0); } while (got < 0 && errno == EINTR);
                if (got) break;
                r = rt_cancel_point();
                if (r) kill(pid, SIGKILL);
                struct timespec ts = { 0, step * 1000000L };
                if (!r) nanosleep(&ts, NULL);
            }
            if (!r) r = rt_cancel_point();
            *code = posix_exit_code(status);
        }
    }
    if (!r && out) {
        temp_text(fd[1], out);
        temp_text(fd[2], errout);
    }
    for (int i = 0; i < 3; i++)
        if (fd[i] >= 0) close(fd[i]);
    return r;
#endif
}

/* Verzeichnis samt Inhalt entfernen; Verweise werden entfernt, nicht verfolgt (R-13.45) */
#ifdef _WIN32
/* Entfernt eine Datei, einen Verweis oder ein leeres Verzeichnis mit den Attributen a. Ein Schreibschutz
 * hindert nicht und bleibt, wie er ist: An einem harten Link gehört er auch der Datei außerhalb des Baums.
 * Aufbau und Nummer stehen hier, weil ältere Kopfdateien sie nicht kennen. */
static DWORD win_unlink(const wchar_t* path, DWORD a) {
    HANDLE h = CreateFileW(path, DELETE, WIN_SHARE_ALL, NULL, OPEN_EXISTING,
                           FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, NULL);
    if (h == INVALID_HANDLE_VALUE) return GetLastError();
    DWORD flags = 0x1 | 0x2 | 0x10; /* FILE_DISPOSITION_FLAG_DELETE, _POSIX_SEMANTICS, _IGNORE_READONLY_ATTRIBUTE */
    DWORD e = SetFileInformationByHandle(h, (FILE_INFO_BY_HANDLE_CLASS)21 /* FileDispositionInfoEx */, &flags, sizeof flags) ? 0 : GetLastError();
    CloseHandle(h);
    if (e != ERROR_INVALID_PARAMETER && e != ERROR_NOT_SUPPORTED && e != ERROR_INVALID_FUNCTION) return e;
    /* Ein Dateisystem oder Windows ohne diesen Weg */
    if (a & FILE_ATTRIBUTE_READONLY) SetFileAttributesW(path, a & ~FILE_ATTRIBUTE_READONLY);
    return (a & FILE_ATTRIBUTE_DIRECTORY ? RemoveDirectoryW(path) : DeleteFileW(path)) ? 0 : GetLastError();
}

static DWORD win_remove_tree(const wchar_t* dir, DWORD attributes) {
    size_t n = wcslen(dir);
    wchar_t* p = (wchar_t*)xmalloc(sizeof(wchar_t) * (n + 2 + MAX_PATH + 1));
    memcpy(p, dir, sizeof(wchar_t) * n);
    if (n > 0 && p[n - 1] != L'\\') p[n++] = L'\\';
    wcscpy(p + n, L"*");
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW(p, &fd);
    DWORD e = h == INVALID_HANDLE_VALUE ? GetLastError() : 0;
    while (!e) {
        if (wcscmp(fd.cFileName, L".") && wcscmp(fd.cFileName, L"..")) {
            DWORD a = fd.dwFileAttributes;
            wcscpy(p + n, fd.cFileName);
            e = (a & FILE_ATTRIBUTE_DIRECTORY) && !is_link(&fd) ? win_remove_tree(p, a) : win_unlink(p, a);
        }
        if (!e && !FindNextFileW(h, &fd)) e = GetLastError();
    }
    if (h != INVALID_HANDLE_VALUE) FindClose(h);
    xfree(p);
    /* ERROR_FILE_NOT_FOUND: ein Verzeichnis ohne Einträge, auch ohne . und .. */
    if (e != ERROR_NO_MORE_FILES && e != ERROR_FILE_NOT_FOUND) return e;
    return win_unlink(dir, attributes);
}

static int remove_tree(const char* path) {
    wchar_t* w = wfull(path, 0);
    DWORD a = GetFileAttributesW(w);
    DWORD e = a == INVALID_FILE_ATTRIBUTES ? GetLastError() : win_remove_tree(w, a);
    xfree(w);
    if (e) errno = win_errno(e);
    return e ? -1 : 0;
}
#else
static int remove_tree(const char* path) {
    DIR* d = opendir(path);
    if (!d) return -1;
    int r = 0;
    while (!r) {
        errno = 0;
        struct dirent* e = readdir(d);
        if (!e) {
            r = errno ? -1 : 0;
            break;
        }
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
        Buf full = { 0 };
        buf_str(&full, path);
        buf_str(&full, "/");
        buf_str(&full, e->d_name);
        struct stat st;
        r = lstat(full.p, &st);
        if (r == 0) r = S_ISDIR(st.st_mode) ? remove_tree(full.p) : unlink(full.p);
        int why = errno;
        xfree(full.p);
        errno = why;
    }
    int why = errno;
    closedir(d);
    errno = why;
    return r ? -1 : rmdir(path);
}
#endif

/* absoluter Pfad des laufenden Programms mit / (R-13.44) */
static void executable_path(Buf* out) {
    Buf raw = { 0 };
    buf_str(&raw, "");
#ifdef _WIN32
    wchar_t* w = (wchar_t*)xmalloc(sizeof(wchar_t) * 32768);
    DWORD n = GetModuleFileNameW(NULL, w, 32768);
    char* u = w2u8(n > 0 && n < 32768 ? w : L"");
    buf_str(&raw, u);
    xfree(u);
    xfree(w);
#elif defined(__APPLE__)
    uint32_t size = 0;
    _NSGetExecutablePath(NULL, &size);
    char* p = (char*)xmalloc((size_t)size + 1);
    if (_NSGetExecutablePath(p, &size) == 0) {
        char* real = realpath(p, NULL);
        buf_str(&raw, real ? real : p);
        free(real);
    }
    xfree(p);
#else
    size_t cap = 1024;
    char* p = (char*)xmalloc(cap);
    ssize_t n;
    while ((n = readlink("/proc/self/exe", p, cap)) == (ssize_t)cap) {
        cap *= 2;
        p = (char*)xrealloc(p, cap);
    }
    if (n > 0) buf_add(&raw, p, n);
    xfree(p);
#endif
    if (raw.n) {
        rv text = sys_text(raw.p);
        normalize_path(rt_s(text)->data, rt_s(text)->len, out);
        rt_drop(text);
    } else {
        buf_str(out, "");
    }
    xfree(raw.p);
}

/* ---------------------------------------------------------------- Einträge eines Verzeichnisses (R-13.20) */

/* name ist Text, auch wenn der Name auf der Platte keiner ist; kind wie enum FileType, ohne
 * einem Verweis zu folgen */
typedef struct {
    rv name;
    int kind;
} DirItem;

typedef struct {
    DirItem* v;
    int64_t n, cap;
} DirItems;

static void items_add(DirItems* d, rv name, int kind) {
    if (d->n == d->cap) {
        d->cap = d->cap ? d->cap * 2 : 16;
        d->v = (DirItem*)xrealloc(d->v, sizeof(DirItem) * (size_t)d->cap);
    }
    d->v[d->n].name = name;
    d->v[d->n++].kind = kind;
}

static int cmp_item(const void* a, const void* b) {
    return strcmp(rt_s(((const DirItem*)a)->name)->data, rt_s(((const DirItem*)b)->name)->data);
}

/* Trenner zwischen einem Verzeichnis und einem Namen darin; "C:" ist unter Windows das
 * Arbeitsverzeichnis des Laufwerks, "C:/" seine Wurzel */
static const char* dir_sep(const char* dir) {
    size_t n = strlen(dir);
    if (n == 0 || sys_sep(dir[n - 1])) return "";
#ifdef _WIN32
    if (n == 2 && dir[1] == ':') return "";
#endif
    return "/";
}

/* alle Einträge außer . und .., nach Namen sortiert; -1 mit errno, auch wenn erst mitten im
 * Verzeichnis etwas scheitert */
static int read_dir(const char* path, DirItems* d) {
    memset(d, 0, sizeof *d);
    int err = 0;
#ifdef _WIN32
    if (!*path) {
        errno = ENOENT;
        return -1;
    }
    /* hinter \\?\ ist nur \ ein Trenner */
    Buf pat = { 0 };
    buf_fmt(&pat, "%s%s*", path, *dir_sep(path) ? "\\" : "");
    wchar_t* w = wpath(pat.p);
    xfree(pat.p);
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW(w, &fd);
    DWORD e = h == INVALID_HANDLE_VALUE ? GetLastError() : 0;
    xfree(w);
    while (!e) {
        if (wcscmp(fd.cFileName, L".") && wcscmp(fd.cFileName, L"..")) {
            char* u = w2u8(fd.cFileName);
            items_add(d, sv(u), is_link(&fd) ? 2 : (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) ? 1 : 0);
            xfree(u);
        }
        if (!FindNextFileW(h, &fd)) e = GetLastError();
    }
    if (h != INVALID_HANDLE_VALUE) FindClose(h);
    /* ERROR_FILE_NOT_FOUND: ein leeres Verzeichnis ohne . und .., etwa die Wurzel eines Laufwerks */
    if (e != ERROR_NO_MORE_FILES && e != ERROR_FILE_NOT_FOUND) err = win_errno(e);
#else
    DIR* dir = opendir(path);
    if (!dir) return -1;
    for (;;) {
        errno = 0;
        struct dirent* e = readdir(dir);
        if (!e) {
            err = errno;
            break;
        }
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
        struct stat st;
        int kind = 3;
        if (fstatat(dirfd(dir), e->d_name, &st, AT_SYMLINK_NOFOLLOW) == 0)
            kind = S_ISLNK(st.st_mode) ? 2 : S_ISDIR(st.st_mode) ? 1 : S_ISREG(st.st_mode) ? 0 : 3;
        items_add(d, sys_text(e->d_name), kind);
    }
    closedir(dir);
#endif
    if (err) {
        for (int64_t i = 0; i < d->n; i++) rt_drop(d->v[i].name);
        xfree(d->v);
        errno = err;
        return -1;
    }
    if (d->n) qsort(d->v, (size_t)d->n, sizeof(DirItem), cmp_item);
    return 0;
}

/* ---------------------------------------------------------------- Ausbau der Bibliothek (wie stdlib.rs) */

static int path_io_error(const char* path) {
    Buf m = { 0 };
    buf_fmt(&m, "%s: %s", path, sys_err());
    return io_error_text(&m, rt_str_c(path));
}

/* Nullpunkt der monotonen Uhr. rt_main setzt ihn, bevor ein zweiter Thread läuft. Setzte ihn der
 * erste Aufruf, sähe ein anderer Thread unter Windows die Frequenz schon und den Nullpunkt noch
 * nicht; seine Zeitgrenze läge dann um die Laufzeit des Rechners in der Zukunft. */
#ifdef _WIN32
static LARGE_INTEGER mono_freq, mono_origin;
#else
static int64_t mono_origin;
#endif

static void mono_start(void) {
#ifdef _WIN32
    QueryPerformanceFrequency(&mono_freq);
    QueryPerformanceCounter(&mono_origin);
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    mono_origin = (int64_t)ts.tv_sec * 1000000000LL + ts.tv_nsec;
#endif
}

static int64_t mono_nanos(void) {
#ifdef _WIN32
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    int64_t t = now.QuadPart - mono_origin.QuadPart;
    return (int64_t)((double)t * 1e9 / (double)mono_freq.QuadPart);
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000000000LL + ts.tv_nsec - mono_origin;
#endif
}

/* cres.time (R-13.48 bis R-13.50): Systemuhr in Nanosekunden seit 1970 und der Versatz
 * der lokalen Zeitzone; der Versatz wird aus den lokalen Feldern gerechnet (ohne tm_gmtoff
 * und timegm), wie in cresc. */
static int64_t sys_nanos(void) {
#ifdef _WIN32
    FILETIME ft;
    GetSystemTimePreciseAsFileTime(&ft);
    int64_t t = (int64_t)(((uint64_t)ft.dwHighDateTime << 32) | ft.dwLowDateTime);
    return (t - 116444736000000000LL) * 100;
#else
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    return (int64_t)ts.tv_sec * 1000000000LL + ts.tv_nsec;
#endif
}

static int64_t civil_days(int64_t y, int64_t m, int64_t d) {
    y -= m <= 2;
    int64_t era = (y >= 0 ? y : y - 399) / 400;
    int64_t yoe = y - era * 400;
    int64_t doy = (153 * (m > 2 ? m - 3 : m + 9) + 2) / 5 + d - 1;
    int64_t doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + doe - 719468;
}

static int64_t local_offset(int64_t secs) {
    struct tm lt;
#ifdef _WIN32
    __time64_t t = (__time64_t)secs;
    if (_localtime64_s(&lt, &t) != 0) return 0;
#else
    time_t t = (time_t)secs;
    if (!localtime_r(&t, &lt)) return 0;
#endif
    int64_t local = civil_days((int64_t)lt.tm_year + 1900, (int64_t)lt.tm_mon + 1, lt.tm_mday) * 86400
        + (int64_t)lt.tm_hour * 3600 + (int64_t)lt.tm_min * 60 + lt.tm_sec;
    return local - secs;
}


/* StringView: Felder source, byteStart, byteEnd */
static rv view_new(const RClass* cls, rv source, int64_t a, int64_t b) {
    RObj* v = rt_obj_new(cls, NULL, 0);
    v->slots[0] = rt_promote(rv_view(source));
    v->slots[1] = rv_i64(a);
    v->slots[2] = rv_i64(b);
    return rv_obj(v, F_OWN);
}

static int64_t utf8_count(const char* s, int64_t n) {
    int64_t c = 0;
    for (int64_t i = 0; i < n; i++)
        if (((unsigned char)s[i] & 0xc0) != 0x80) c++;
    return c;
}

/* Byteposition des k-ten Zeichens (k == Anzahl: Ende); -1, wenn außerhalb */
static int64_t utf8_boundary(const char* s, int64_t n, int64_t k) {
    int64_t i = 0;
    for (int64_t j = 0; j < k; j++) {
        if (i >= n) return -1;
        uint32_t c;
        i += utf8_dec(s, n, i, &c);
    }
    return i;
}

/* Bytelänge des UTF-8-Zeichens, das vor Position i endet */
static int64_t utf8_back(const char* s, int64_t i) {
    int64_t j = i - 1;
    while (j > 0 && ((unsigned char)s[j] & 0xc0) == 0x80) j--;
    return i - j;
}

static int string_view(rv* out, RObj* o, const char* m, rv* args) {
    rv source = o->slots[0];
    RStr* src = rt_s(source);
    int64_t start = (int64_t)w_of(o->slots[1]).lo, end = (int64_t)w_of(o->slots[2]).lo;
    const char* t = src->data + start;
    int64_t tn = end - start;
    if (!strcmp(m, "length")) { *out = rv_i64(utf8_count(t, tn)); return ST_OK; }
    if (!strcmp(m, "charAt")) {
        int64_t i = w_neg_p(w_of(args[0])) ? -1 : utf8_boundary(t, tn, argi(args, 0));
        if (i < 0 || i >= tn) return rt_fatal("IndexError", "Index is outside the StringView");
        uint32_t c;
        utf8_dec(t, tn, i, &c);
        *out = rv_char(c);
        return ST_OK;
    }
    if (!strcmp(m, "slice")) {
        int64_t a = w_neg_p(w_of(args[0])) ? -1 : utf8_boundary(t, tn, argi(args, 0));
        int64_t b = w_neg_p(w_of(args[1])) ? -1 : utf8_boundary(t, tn, argi(args, 1));
        if (a < 0 || b < 0 || a > b) return rt_fatal("IndexError", "Range is outside the StringView");
        *out = view_new(o->cls, source, start + a, start + b);
        return ST_OK;
    }
    if (!strcmp(m, "trim") || !strcmp(m, "trimEnd")) {
        int64_t a = 0, b = tn;
        if (!strcmp(m, "trim")) {
            while (a < b) {
                uint32_t c;
                int l = utf8_dec(t, tn, a, &c);
                if (!u_is_whitespace(c)) break;
                a += l;
            }
        }
        while (b > a) {
            int64_t l = utf8_back(t, b);
            uint32_t c;
            utf8_dec(t, tn, b - l, &c);
            if (!u_is_whitespace(c)) break;
            b -= l;
        }
        *out = view_new(o->cls, source, start + a, start + b);
        return ST_OK;
    }
    if (!strcmp(m, "toString")) {
        *out = (start == 0 && end == src->len) ? rt_promote(rv_view(source)) : rt_str_from(t, tn);
        return ST_OK;
    }
    RStr* part = rt_s(args[0]);
    if (!strcmp(m, "startsWith")) { *out = rv_bool(part->len <= tn && memcmp(t, part->data, (size_t)part->len) == 0); return ST_OK; }
    if (!strcmp(m, "endsWith")) { *out = rv_bool(part->len <= tn && memcmp(t + tn - part->len, part->data, (size_t)part->len) == 0); return ST_OK; }
    if (!strcmp(m, "indexOf")) {
        int64_t at = bytes_find(t, tn, part->data, part->len, 0);
        *out = at < 0 ? rv_null() : rv_i64(utf8_count(t, at));
        return ST_OK;
    }
    if (!strcmp(m, "splitOnce")) {
        int64_t at = bytes_find(t, tn, part->data, part->len, 0);
        if (at < 0) { *out = rv_null(); return ST_OK; }
        rv items[2];
        items[0] = view_new(o->cls, source, start, start + at);
        items[1] = view_new(o->cls, source, start + at + part->len, end);
        *out = rt_tuple(2, items);
        return ST_OK;
    }
    if (!strcmp(m, "split")) {
        RObj* v = rt_vec_new(4);
        int64_t begin = 0, from = 0;
        for (;;) {
            int64_t at = bytes_find(t, tn, part->data, part->len, from);
            if (at < 0) break;
            rt_vec_push(v, view_new(o->cls, source, start + begin, start + at));
            begin = at + part->len;
            if (part->len == 0) {
                /* leerer Trenner: ein Treffer an jeder Zeichengrenze (wie match_indices) */
                if (at >= tn) break;
                uint32_t c;
                from = at + utf8_dec(t, tn, at, &c);
            } else {
                from = begin;
            }
        }
        rt_vec_push(v, view_new(o->cls, source, start + begin, end));
        *out = rv_obj(v, F_OWN);
        return ST_OK;
    }
    return rt_fatal("InternalError", "StringView.%s", m);
}

/* Map und Set (cres.collections.*); M7: eigene Funktion, rt_native prüft sie zuerst */

/* Map.put und Set.add scheitern beim Hashen oder Vergleichen: Die übernommenen Werte gehören
 * niemandem mehr und werden freigegeben (R-12.11), erst der Wert, dann der Schlüssel, wie die
 * Parameter einer Methode des Programms (R-13.17). */
static int coll_drop_args(int st, rv key, rv value) {
    int d = rt_drop(value);
    return rt_combine(st, d | rt_drop(key));
}

/* Map.put und Set.add: auch die direkten Einstiege rt_map_put und rt_set_add (M31) */
static int coll_put(RObj* o, rv* args) {
    rv key = args[0], value = args[1];
    int64_t pos, hv;
    int st = find_key_hv(&pos, &hv, o, key, 1);
    if (st) return coll_drop_args(st, key, value);
    if (pos >= 0) {
        rv* slot = &o->slots[2 * pos + 1];
        rv old = *slot;
        *slot = value;
        st = rt_drop(old);
        return st | rt_drop(key);
    }
    return coll_push(o, 2, key, value, hv);
}

static int coll_add(RObj* o, rv* args) {
    rv x = args[0];
    int64_t pos, hv;
    int st = find_key_hv(&pos, &hv, o, x, 0);
    if (st) return coll_drop_args(st, x, rv_null());
    if (pos >= 0) return rt_drop(x);
    return coll_push(o, 1, x, rv_null(), hv);
}

/* Map.at(cursor): eine geliehene Sicht Entry<K, V>, deren Felder die beiden Werte des Eintrags
 * in slots sind (ein Objekt ohne eigenen Speicher für die Felder). Je Cursor gibt es
 * höchstens eine Sicht; sie wird beim ersten Gebrauch angelegt und lebt mit der Map. Eine
 * Sicht ist geliehen und überlebt deshalb keine Änderung der Map; slots wird bei jedem Aufruf
 * neu gesetzt. Mehrere Threads dürfen eine Map zugleich lesen, deshalb die Sperre. */
static RtMutex view_mu = RT_MUTEX_INIT;
static rv map_view(RObj* o, int64_t i) {
    HIdx* h = (HIdx*)o->native;
    int mt = rt_mt;
    if (mt) mu_lock(&view_mu);
    if (i >= h->vcap) {
        int64_t n = o->len / 2;
        RObj** v = (RObj**)xmalloc(sizeof(RObj*) * (size_t)n);
        if (h->vcap) memcpy(v, h->views, sizeof(RObj*) * (size_t)h->vcap);
        memset(v + h->vcap, 0, sizeof(RObj*) * (size_t)(n - h->vcap));
        xfree(h->views);
        h->views = v;
        h->vcap = n;
    }
    RObj* w = h->views[i];
    if (!w) {
        w = (RObj*)xmalloc(sizeof(RObj));
        memset(w, 0, sizeof *w);
        w->cls = rt_cls_entry;
        w->alive = 1;
        w->len = w->cap = 2;
        h->views[i] = w;
    }
    rv* at = o->slots + 2 * coll_pos(o, i);
    if (w->slots != at) w->slots = at;
    if (mt) mu_unlock(&view_mu);
    return rv_obj(w, F_BORROW);
}

static int coll_cursor(rv* out, RObj* o, rv* args, int map) {
    int64_t i = argi(args, 0);
    int64_t len = map ? o->len / 2 : o->len;
    if (w_neg_p(w_of(args[0])) || i >= len) return rt_fatal("IndexError", "Cursor %lld is outside 0..%lld", (long long)i, (long long)len);
    *out = map ? map_view(o, i) : rv_view(o->slots[coll_pos(o, i)]);
    return ST_OK;
}

/* R-13.33: Wert zum Schlüssel, sonst factory() einsetzen */
static int coll_get_or_put(rv* out, RObj* o, rv* args) {
    rv key = args[0];
    int64_t pos, hv;
    int st = find_key_hv(&pos, &hv, o, key, 1);
    /* M52: wirft hash oder equals, gibt getOrPut den eigenen Schlüssel frei (wie put) */
    if (st) return coll_drop_args(st, key, rv_void());
    if (pos >= 0) {
        st = rt_drop(key);
        if (st) return st;
    } else {
        rv value;
        st = rt_call_value(&value, args[1], NULL);
        if (st) return coll_drop_args(st, key, rv_void());
        st = coll_push(o, 2, key, value, hv);
        if (st) return st;
        pos = coll_end(o, 2) - 1;
    }
    *out = rt_place_dyn(&o->slots[2 * pos + 1]);  /* M40: Ort eines Grundwerts oder Strings */
    return ST_OK;
}

/* hash läuft nur für den übergebenen Schlüssel (R-13.17) */
static int coll_remove(rv* out, RObj* o, rv* args, int map) {
    int64_t pos, hv;
    int st = find_key_hv(&pos, &hv, o, args[0], map);
    if (st) return st;
    if (pos < 0) { *out = map ? rv_null() : rv_void(); return ST_OK; }
    int stride = map ? 2 : 1;
    rv* at = o->slots + pos * stride;
    rv item = at[0];
    rv value = map ? at[1] : rv_void();
    hidx_del(o, (HIdx*)o->native, stride, hv, pos);
    at[0] = rv_moved();
    if (map) at[1] = rv_moved();
    o->len -= stride;
    coll_gap(o, stride, pos);
    /* Set: das Element; Map: der Schlüssel, der Wert geht an den Aufrufer */
    st = rt_drop(item);
    if (st) return st | rt_drop(value);
    if (map) *out = value;
    return ST_OK;
}

static int coll_clear(RObj* o, int map) {
    rv* items = o->slots;
    int64_t k = coll_end(o, map ? 2 : 1) * (map ? 2 : 1);
    o->slots = (rv*)xmalloc(sizeof(rv) * 4);
    o->len = 0;
    o->cap = 4;
    HIdx* h = (HIdx*)o->native;
    if (h) {
        if (h->size > HS_KEEP) hidx_size(h, 8);
        else memset(h->tab, 0, sizeof(uint64_t) * (size_t)h->size);
        h->used = 0;
        h->mixed = 0;
        xfree(h->hs);
        h->hs = NULL;
        h->hcap = 0;
        h->kn = 0;
        h->ngap = 0;
        hidx_free_views(h);
    }
    /* die Einträge einer noch leeren Map liegen im Block des Objekts (rt_obj_new) */
    int own_block = items != (rv*)(o + 1);
    int st = ST_OK;
    if (map) {
        /* je Eintrag erst der Wert, dann der Schlüssel (Felder eines Eintrags rückwärts) */
        for (int64_t i = 0; i < k; i += 2) {
            st |= rt_drop(items[i + 1]);
            st |= rt_drop(items[i]);
        }
    } else {
        for (int64_t i = 0; i < k; i++) st |= rt_drop(items[i]);
    }
    if (own_block) xfree(items);
    return st;
}

/* Direkte Einstiege für die häufigen Methoden von Map und Set (M31, M33): der erzeugte Code
 * ruft sie beim Namen, ohne die Suche über den Methodennamen in rt_native. Jeder tut dasselbe
 * wie der gleichnamige Fall in native_collection. */
#define COLL_SELF(o) \
    RObj* o = self.tag == RT_OBJ ? (RObj*)self.v.p : NULL; \
    *out = rv_void(); \
    if (!o) return rt_internal("collection without an object")
int rt_map_length(rv* out, rv self, rv* args) {
    (void)args;
    COLL_SELF(o);
    *out = rv_i64(o->len / 2);
    return ST_OK;
}
int rt_set_length(rv* out, rv self, rv* args) {
    (void)args;
    COLL_SELF(o);
    *out = rv_i64(o->len);
    return ST_OK;
}
int rt_map_contains(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    int64_t pos;
    int st = find_key(&pos, o, args[0], 1);
    if (st) return st;
    *out = rv_bool(pos >= 0);
    return ST_OK;
}
int rt_set_contains(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    int64_t pos;
    int st = find_key(&pos, o, args[0], 0);
    if (st) return st;
    *out = rv_bool(pos >= 0);
    return ST_OK;
}
int rt_map_get(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    int64_t pos;
    int st = find_key(&pos, o, args[0], 1);
    if (st) return st;
    *out = pos >= 0 ? rv_view(o->slots[2 * pos + 1]) : rv_null();
    return ST_OK;
}
/* M34: Suche mit einem Ganzzahlschlüssel als C-Wert, wenn alle Schlüssel der Sammlung dieselbe
 * Art haben (der Hash ist dann der Wert, gleicher Wert heißt gleicher Schlüssel); 1 gefunden
 * oder sicher nicht enthalten (*pos -1), 0: der allgemeine Weg entscheidet */
static int find_int_key(int64_t* pos, rv self, int64_t key, uint8_t ktag, int map) {
    if (self.tag != RT_OBJ) return 0;
    RObj* o = (RObj*)self.v.p;
    if (!o->cls || !is_collection(o->cls)) return 0;
    HIdx* h = (HIdx*)o->native;
    *pos = -1;
    if (!h || h->used == 0) return 1;
    if (h->mixed || h->ktag != ktag || h->hs) return 0;
    const uint64_t* tab = h->tab;
    const rv* slots = o->slots;
    int64_t mask = h->size - 1;
    uint64_t mx = (uint64_t)key * HS_PHI;
    uint32_t frag = (uint32_t)mx;
    int stride = map ? 2 : 1;
    for (int64_t i = (int64_t)(mx >> h->shift);; i = (i + 1) & mask) {
        uint64_t e = tab[i];
        if (!e) return 1;
        if ((uint32_t)(e >> 32) != frag) continue;
        int64_t p = (int64_t)(uint32_t)e - 1;
        if (slots[stride * p].v.i == key) { *pos = p; return 1; }
    }
}

int rn_map_get_k(rv* out, rv self, int64_t key, uint8_t ktag) {
    int64_t pos;
    if (find_int_key(&pos, self, key, ktag, 1)) {
        *out = pos >= 0 ? rv_view(((RObj*)self.v.p)->slots[2 * pos + 1]) : rv_null();
        return ST_OK;
    }
    rv a[1];
    a[0] = rv_mk(key, 0, ktag, F_OWN);
    return rt_map_get(out, self, a);
}

int rn_coll_contains_k(rv* out, rv self, int64_t key, uint8_t ktag, int map) {
    int64_t pos;
    if (find_int_key(&pos, self, key, ktag, map)) {
        *out = rv_bool(pos >= 0);
        return ST_OK;
    }
    rv a[1];
    a[0] = rv_mk(key, 0, ktag, F_OWN);
    return map ? rt_map_contains(out, self, a) : rt_set_contains(out, self, a);
}

int rt_map_at(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    int64_t pos;
    int st = find_key(&pos, o, args[0], 1);
    if (st) return st;
    if (pos < 0) return rt_fatal("IndexError", "The key is missing from the map");
    /* M40: der Ort eines Grundwerts oder Strings */
    *out = rt_place_dyn(&o->slots[2 * pos + 1]);
    return ST_OK;
}
int rt_map_put(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    return coll_put(o, args);
}
int rt_set_add(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    return coll_add(o, args);
}

/* M51: Wird der Tupelschlüssel key beim Einfügen zur Sicht auf seine Elemente im Index (wie in
 * hidx_add)? */
static int key_goes_to_index(RObj* o, rv key, int map) {
    int64_t kw[8];
    uint8_t kt[8];
    int kn = tup_key_words(key, kw, kt);
    if (!kn) return 0;
    HIdx* h = (HIdx*)o->native;
    int64_t n = map ? o->len / 2 : o->len;
    if (!h || !h->hs) return n == 0;
    return h->kn == kn && memcmp(kt, h->ktags, (size_t)kn) == 0;
}

/* M51: Map.put und Set.add mit einem geliehenen Tupel-Literal aus Grundwerten als Schlüssel
 * (CGen, collPutB): der Schlüssel wird nur kopiert, wenn er als eigenes Tupel in slots bleibt;
 * sein Hash ruft keinen Code des Programms auf */
int rt_map_put_b(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    rv key = args[0], value = args[1];
    if (key.tag != RT_TUP || key.form != F_BORROW) return coll_put(o, args);
    int64_t pos, hv;
    int st = find_key_hv(&pos, &hv, o, key, 1);
    if (st) return coll_drop_args(st, rv_null(), value);
    if (pos >= 0) {
        rv* slot = &o->slots[2 * pos + 1];
        rv old = *slot;
        *slot = value;
        return rt_drop(old);
    }
    if (!key_goes_to_index(o, key, 1)) key = rt_own_copy(key);
    return coll_push(o, 2, key, value, hv);
}

int rt_set_add_b(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    rv x = args[0];
    if (x.tag != RT_TUP || x.form != F_BORROW) return coll_add(o, args);
    int64_t pos, hv;
    int st = find_key_hv(&pos, &hv, o, x, 0);
    if (st) return st;
    if (pos >= 0) return ST_OK;
    if (!key_goes_to_index(o, x, 0)) x = rt_own_copy(x);
    return coll_push(o, 1, x, rv_null(), hv);
}
int rt_map_getOrPut(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    return coll_get_or_put(out, o, args);
}
int rt_map_remove(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    return coll_remove(out, o, args, 1);
}
int rt_set_remove(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    return coll_remove(out, o, args, 0);
}
/* Durchlauf (Iterable): begin, done, next und at(cursor) */
int rt_coll_begin(rv* out, rv self, rv* args) {
    (void)self;
    (void)args;
    *out = rv_i64(0);
    return ST_OK;
}
int rt_coll_next(rv* out, rv self, rv* args) {
    (void)self;
    *out = rv_i64(argi(args, 0) + 1);
    return ST_OK;
}
int rt_map_done(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    *out = rv_bool(!w_neg_p(w_of(args[0])) && argi(args, 0) >= o->len / 2);
    return ST_OK;
}
int rt_set_done(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    *out = rv_bool(!w_neg_p(w_of(args[0])) && argi(args, 0) >= o->len);
    return ST_OK;
}
int rt_map_cursor(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    return coll_cursor(out, o, args, 1);
}
int rt_set_cursor(rv* out, rv self, rv* args) {
    COLL_SELF(o);
    return coll_cursor(out, o, args, 0);
}
/* M49: at(cursor) von Map und Set mit dem Cursor als C-Wert, ohne Hülle und Argumentfeld; done,
 * next und begin schreibt CGen als C-Ausdrücke */
int rt_map_cursor_n(rv* out, RObj* o, int64_t i) {
    *out = rv_void();
    if (i < 0 || i >= o->len / 2) return rt_fatal("IndexError", "Cursor %lld is outside 0..%lld", (long long)i, (long long)(o->len / 2));
    *out = map_view(o, i);
    return ST_OK;
}
int rt_set_cursor_n(rv* out, RObj* o, int64_t i) {
    *out = rv_void();
    if (i < 0 || i >= o->len) return rt_fatal("IndexError", "Cursor %lld is outside 0..%lld", (long long)i, (long long)o->len);
    *out = rv_view(o->slots[coll_pos(o, i)]);
    return ST_OK;
}

/* Die privaten Hilfen von Vectors::retain und Vectors::dedup (M33, R-13.27). dropSlot gibt das
 * Element i frei und lässt den Platz leer; closeGap entfernt die leeren Plätze aus [from, to),
 * rückt alles dahinter nach und kürzt den Vektor. Ein leerer Platz hält rv_moved(); zwischen
 * den beiden Aufrufen sieht nur der Rumpf von retain und dedup den Vektor. */
int rt_vec_drop_slot(rv* out, rv self, rv* args) {
    (void)self;
    *out = rv_void();
    RObj* v = args[0].tag == RT_OBJ ? (RObj*)args[0].v.p : NULL;
    int64_t i = argi(args, 1);
    if (!v || v->cls || i < 0 || i >= v->len) return rt_internal("dropSlot outside the vector");
    if (v->ek) {
        /* M33: Ein Grundwert braucht keine Freigabe; der leere Platz steht in einer Bitmenge
         * an native, bis closeGap sie auswertet und freigibt. M50: Die Elemente eines Tupels
         * werden freigegeben, der Platz bleibt mit ihren alten Bits stehen. */
        if (!v->native) {
            v->native = xmalloc((size_t)(v->len / 8 + 1));
            memset(v->native, 0, (size_t)(v->len / 8 + 1));
        }
        ((uint8_t*)v->native)[i >> 3] |= (uint8_t)(1u << (i & 7));
        if (v->ek == RT_TUP) return tup_drop_at(rt_tup_blk(v, i), v->tn, v->tsc);
        return ST_OK;
    }
    rv x = v->slots[i];
    v->slots[i] = rv_moved();
    return rt_drop(x);
}
int rt_vec_close_gap(rv* out, rv self, rv* args) {
    (void)self;
    *out = rv_void();
    RObj* v = args[0].tag == RT_OBJ ? (RObj*)args[0].v.p : NULL;
    int64_t from = argi(args, 1), to = argi(args, 2);
    if (!v || v->cls || from < 0 || to > v->len) return rt_internal("closeGap outside the vector");
    if (v->ek) {
        uint8_t* gone = (uint8_t*)v->native;
        if (!gone) return ST_OK;
        v->native = NULL;
        size_t es = vec_esize(v);
        char* base = (char*)v->slots;
        int64_t w = from;
        /* ohne Verzweigung: jedes Element wird auf den nächsten freien Platz kopiert, und der
         * rückt nur weiter, wenn das Element bleibt (ein Prädikat ist selten vorhersagbar) */
#define CLOSE_GAP(T)         do {             T* a = (T*)base;             for (int64_t r = from; r < to; r++) {                 a[w] = a[r];                 w += !((gone[r >> 3] >> (r & 7)) & 1);             }         } while (0)
        if (v->ek == RT_TUP) {
            /* M50: ganze Tupel von es Bytes */
            for (int64_t r = from; r < to; r++) {
                if ((gone[r >> 3] >> (r & 7)) & 1) continue;
                if (w != r) memcpy(base + es * (size_t)w, base + es * (size_t)r, es);
                w++;
            }
        } else {
            switch (es) {
            case 1: CLOSE_GAP(uint8_t); break;
            case 2: CLOSE_GAP(uint16_t); break;
            case 4: CLOSE_GAP(uint32_t); break;
            default: CLOSE_GAP(int64_t); break;
            }
        }
#undef CLOSE_GAP
        xfree(gone);
        if (w == to) return ST_OK;
        memmove(base + es * (size_t)w, base + es * (size_t)to, es * (size_t)(v->len - to));
        v->len -= to - w;
        return ST_OK;
    }
    if (from >= to) return ST_OK;
    int64_t w = from;
    for (int64_t r = from; r < to; r++) {
        rv x = v->slots[r];
        v->slots[w] = x;
        w += x.tag != RT_MOVED;
    }
    if (w == to) return ST_OK;
    memmove(v->slots + w, v->slots + to, sizeof(rv) * (size_t)(v->len - to));
    v->len -= to - w;
    return ST_OK;
}

static int native_collection(rv* out, RObj* o, const char* name, rv* args, int at_cursor) {
    if (!o) return rt_internal("collection without an object");
    int map = !strncmp(name, "cres.collections.Map.", 21);
    const char* m = strrchr(name, '.') + 1;
    int64_t len = map ? o->len / 2 : o->len;
    if (!strcmp(m, "length")) { *out = rv_i64(len); return ST_OK; }
    if (!strcmp(m, "begin")) { *out = rv_i64(0); return ST_OK; }
    if (!strcmp(m, "done")) { *out = rv_bool(!w_neg_p(w_of(args[0])) && argi(args, 0) >= len); return ST_OK; }
    if (!strcmp(m, "next")) { *out = rv_i64(argi(args, 0) + 1); return ST_OK; }
    if (!strcmp(m, "at") && at_cursor) return coll_cursor(out, o, args, map);
    if (!strcmp(m, "contains")) {
        int64_t pos;
        int st = find_key(&pos, o, args[0], map);
        if (st) return st;
        *out = rv_bool(pos >= 0);
        return ST_OK;
    }
    if (!strcmp(m, "get") || !strcmp(m, "at")) {
        int64_t pos;
        int st = find_key(&pos, o, args[0], 1);
        if (st) return st;
        if (pos >= 0) {
            /* M40: at liefert den Ort eines Grundwerts oder Strings */
            *out = m[0] == 'a' ? rt_place_dyn(&o->slots[2 * pos + 1]) : rv_view(o->slots[2 * pos + 1]);
            return ST_OK;
        }
        if (!strcmp(m, "get")) { *out = rv_null(); return ST_OK; }
        return rt_fatal("IndexError", "The key is missing from the map");
    }
    if (!strcmp(m, "put")) return coll_put(o, args);
    if (!strcmp(m, "add")) return coll_add(o, args);
    if (!strcmp(m, "getOrPut")) return coll_get_or_put(out, o, args);
    if (!strcmp(m, "appendEntry")) {
        /* Kopie eines Eintrags einer anderen Menge, der schon auf Eindeutigkeit geprüft ist; der
         * Elementtyp ist kopierbar (R-13.18). Die Quelle ist nur gelesen: Andere Threads dürfen
         * sie zugleich lesen. */
        RObj* src = (RObj*)args[0].v.p;
        rv key = rv_view(src->slots[coll_pos(src, argi(args, 1))]);
        int64_t hv;
        int st = rt_hash(&hv, key);
        if (st) return st;
        return coll_push(o, 1, rt_own_copy(key), rv_null(), hv);
    }
    /* M37 (R-13.105): Kopien in der Reihenfolge des Einfügens (nur kopierbare Typen, R-13.100) */
    if (!strcmp(m, "keys") || !strcmp(m, "values") || !strcmp(m, "toVector")) {
        RObj* v = rt_vec_new(len > 4 ? len : 4);
        int step = map ? 2 : 1;
        rv* at = o->slots + !strcmp(m, "values");
        for (int64_t n = coll_end(o, step); n > 0; n--, at += step) {
            if (at->tag != RT_MOVED) rt_vec_push(v, rt_own_copy(rv_view(*at)));
        }
        *out = rv_obj(v, F_OWN);
        return ST_OK;
    }
    if (!strcmp(m, "addAll")) {
        rv v = args[0];
        if (v.tag != RT_OBJ && v.tag != RT_SLICE) return ST_OK;
        int64_t from, to;
        RObj* src = rt_span(v, &from, &to);
        for (int64_t i = from; i < to; i++) {
            rv x = rt_own_copy(rt_vec_view(src, i));
            int st = coll_add(o, &x);
            if (st) return st;
        }
        return ST_OK;
    }
    if (!strcmp(m, "remove")) return coll_remove(out, o, args, map);
    if (!strcmp(m, "clear")) return coll_clear(o, map);
    return rt_fatal("InternalError", "%s is not built in", name);
}

/* StringBuilder (cres.text.StringBuilder.*, m ohne Präfix); M7: eigene Funktion */
static int native_string_builder(rv* out, RObj* o, const char* m, rv* args) {
    if (!o) return rt_internal("StringBuilder without an object");
    if (!o->native) {
        SB* s = (SB*)xmalloc(sizeof(SB));
        memset(s, 0, sizeof *s);
        buf_str(&s->b, "");
        o->native = s;
    }
    SB* s = (SB*)o->native;
    if (!strcmp(m, "length")) { *out = rv_i64(s->chars); return ST_OK; }
    if (!strcmp(m, "toString")) { *out = rt_str_from(s->b.p, s->b.n); return ST_OK; }
    if (!strcmp(m, "clear")) { s->b.n = 0; s->b.p[0] = 0; s->chars = 0; return ST_OK; }
    /* M7: ein Zeichen oder ein String ohne Zwischenpuffer (der Lexer hängt jedes Zeichen an) */
    if (args[0].tag == RT_CHAR && !strcmp(m, "appendChar")) {
        char one[4];
        int n = utf8_enc((uint32_t)args[0].v.u, one);
        buf_add(&s->b, one, n);
        s->chars++;
        return ST_OK;
    }
    if (args[0].tag == RT_STR && !strcmp(m, "append")) {
        RStr* x = (RStr*)args[0].v.p;
        buf_add(&s->b, x->data, x->len);
        s->chars += rt_str_chars(x);
        return ST_OK;
    }
    Buf t = { 0 };
    buf_str(&t, "");
    text_of(&t, args[0]);
    if (!strcmp(m, "appendLine")) buf_str(&t, "\n");
    buf_add(&s->b, t.p, t.n);
    for (int64_t i = 0; i < t.n; i++)
        if (((unsigned char)t.p[i] & 0xc0) != 0x80) s->chars++;
    xfree(t.p);
    return ST_OK;
}

/* Direkte Einstiege für StringBuilder (M31); alles außer dem häufigen Fall wie bisher */
int rt_sb_length(rv* out, rv self, rv* args) {
    *out = rv_void();
    return native_string_builder(out, self.tag == RT_OBJ ? (RObj*)self.v.p : NULL, "length", args);
}
int rt_sb_toString(rv* out, rv self, rv* args) {
    *out = rv_void();
    return native_string_builder(out, self.tag == RT_OBJ ? (RObj*)self.v.p : NULL, "toString", args);
}
int rt_sb_append(rv* out, rv self, rv* args) {
    *out = rv_void();
    if (self.tag == RT_OBJ && args[0].tag == RT_STR) {
        RObj* o = (RObj*)self.v.p;
        SB* s = (SB*)o->native;
        if (s) {
            RStr* x = (RStr*)args[0].v.p;
            buf_add(&s->b, x->data, x->len);
            s->chars += rt_str_chars(x);
            return ST_OK;
        }
    }
    return native_string_builder(out, self.tag == RT_OBJ ? (RObj*)self.v.p : NULL, "append", args);
}
int rt_sb_appendChar(rv* out, rv self, rv* args) {
    *out = rv_void();
    if (self.tag == RT_OBJ && args[0].tag == RT_CHAR) {
        RObj* o = (RObj*)self.v.p;
        SB* s = (SB*)o->native;
        if (s) {
            char one[4];
            int n = utf8_enc((uint32_t)args[0].v.u, one);
            buf_add(&s->b, one, n);
            s->chars++;
            return ST_OK;
        }
    }
    return native_string_builder(out, self.tag == RT_OBJ ? (RObj*)self.v.p : NULL, "appendChar", args);
}
/* M37 (R-13.108): appendInt und appendFloat schreiben die Ziffern ohne Zwischenstring */
int rt_sb_appendNum(rv* out, rv self, rv* args) {
    *out = rv_void();
    if (self.tag == RT_OBJ) {
        RObj* o = (RObj*)self.v.p;
        SB* s = (SB*)o->native;
        if (s) {
            int64_t before = s->b.n;
            text_of(&s->b, args[0]);
            s->chars += s->b.n - before;
            return ST_OK;
        }
    }
    return native_string_builder(out, self.tag == RT_OBJ ? (RObj*)self.v.p : NULL, "appendInt", args);
}

#ifndef _WIN32
#include <dlfcn.h>
#endif
static int native_exists(const char* path);
static void* native_open_path(const char* path, char** err);
void rt_native_flush(void);
void rt_native_done(void);
static int utf8_valid(const unsigned char* s, int64_t n);
static RT_TLS int native_depth = 0;         /* laufende extern-Aufrufe dieses Threads (R-15.27) */
static RT_TLS int native_cb_failed = 0;     /* ein Rückruf ist gescheitert (R-15.28) oder eine
                                               C++-Exception hat die Bibliothek verlassen (R-15.31) */

/* R-15.27: ein Thread, der in keinem Aufruf einer extern-Methode steht (other = 0) oder den
 * Rückruf nicht selbst übergeben hat. Was der Rückruf erfasst hat, gehört dem Thread, der ihn
 * übergeben hat; deshalb läuft hier nichts mehr, auch kein Destruktor. */
static void native_cb_foreign(const char* what, int other) {
    out_flush();
    fprintf(stderr, "NativeError: C %s a callback on a thread that %s\n", what,
            other ? "did not pass it" : "is not inside a call of an extern method");
    fflush(stderr);
    proc_kill_all();
    _Exit(2);
}


/* ================================================================ Brücke für den Interpreter (M21)
 * Native::invoke ruft eine eingebaute Methode mit ihrem Namen auf. Argumente und Ergebnis sind
 * Dyn-Objekte (cres.native): kind, i, f, s, items in dieser Reihenfolge der Fächer. Ein
 * Ergebnisobjekt wird in Klassenname und Fächer zerlegt und ohne Destruktor freigegeben; der
 * Interpreter baut daraus sein eigenes Objekt. */
enum { DY_NULL, DY_VOID, DY_BOOL, DY_INT, DY_FLOAT, DY_STR, DY_VEC, DY_OBJ, DY_TUPLE, DY_ENUM, DY_CHAR, DY_BYTE, DY_CB, DY_STOPPED };

static int dyn_from(rv* out, rv v, int consume);

static int dyn_push(RObj* d, rv item) {
    rv ignored;
    return rt_bm_push(&ignored, rv_view(d->slots[4]), item);
}

static int dyn_from(rv* out, rv v, int consume) {
    int st = rt_std_new(out, "cres.native.Dyn", 0, NULL);
    if (st) return st;
    RObj* d = rv_o(*out);
    int kind = DY_NULL;
    switch (v.tag) {
    case RT_VOID: kind = DY_VOID; break;
    case RT_BOOL: kind = DY_BOOL; d->slots[1] = rv_i64(v.v.i ? 1 : 0); break;
    case RT_CHAR: kind = DY_CHAR; d->slots[1] = rv_i64((int64_t)v.v.u); break;
    case RT_BYTE: kind = DY_BYTE; d->slots[1] = rv_i64((int64_t)(v.v.u & 255)); break;
    case RT_F32: kind = DY_FLOAT; d->slots[2] = rv_f64((double)v.v.f32); d->slots[3] = rt_str_c("f32"); break;
    case RT_F64: kind = DY_FLOAT; d->slots[2] = rv_f64(v.v.f); d->slots[3] = rt_str_c("f64"); break;
    case RT_STR: {
        RStr* s = rt_s(v);
        kind = DY_STR;
        d->slots[3] = rt_str_from(s->data, s->len);
        if (consume) rt_drop(v);
        break;
    }
    case RT_OBJ: {
        RObj* o = rv_o(v);
        kind = o->cls ? DY_OBJ : DY_VEC;
        if (o->cls) d->slots[3] = rt_str_c(o->cls->full);
        int64_t nitems = o->cls && o->cls->fdesc ? o->cls->ntotal : o->len;
        for (int64_t i = 0; i < nitems; i++) {
            rv item;
            st = dyn_from(&item, o->cls && o->cls->fdesc ? rt_fld_load(o, (int)i) : rt_vec_view(o, i), 0);
            if (st) return st;
            st = dyn_push(d, item);
            if (st) return st;
        }
        if (consume && v.form == F_OWN) {
            if (o->cls) {
                /* ohne Destruktor: Der Interpreter führt ihn an seinem eigenen Objekt aus. */
                for (int64_t k = o->len - 1; k >= 0; k--) {
                    rv x = o->slots[k];
                    o->slots[k] = rv_moved();
                    rt_drop(x);
                }
                o->alive = 0;
                obj_free(o);
            } else {
                rt_drop(v);
            }
        }
        break;
    }
    case RT_SLICE: {
        int64_t from, to;
        RObj* o = rt_span(v, &from, &to);
        kind = DY_VEC;
        for (int64_t i = from; i < to; i++) {
            rv item;
            st = dyn_from(&item, rt_vec_view(o, i), 0);
            if (st) return st;
            st = dyn_push(d, item);
            if (st) return st;
        }
        break;
    }
    case RT_TUP: {
        kind = DY_TUPLE;
        for (int i = 0; i < rt_tup_n(v); i++) {
            rv item;
            st = dyn_from(&item, rt_tup_item(v, i), 0);
            if (st) return st;
            st = dyn_push(d, item);
            if (st) return st;
        }
        if (consume) rt_drop(v);
        break;
    }
    case RT_ENUM:
        kind = DY_ENUM;
        d->slots[1] = rv_i64(v.v.i);
        d->slots[3] = rt_str_c(rt_enums[v.x]->name);
        break;
    default:
        if (rt_is_int_tag(v.tag)) {
            kind = DY_INT;
            d->slots[1] = rv_i64(v.v.i);
            d->slots[3] = rt_str_c(prim_name(v.tag));
        }
        break;
    }
    d->slots[0] = rv_i64(kind);
    return ST_OK;
}

/* Wert für ein Argument; *owned: nach dem Aufruf freigeben */
static rv dyn_to(RObj* d, int* owned) {
    *owned = 0;
    int64_t kind = d->slots[0].v.i;
    int64_t i = d->slots[1].v.i;
    switch (kind) {
    case DY_BOOL: return rv_bool(i != 0);
    case DY_CHAR: return rv_char((uint32_t)i);
    case DY_BYTE: return rv_byte((uint8_t)i);
    case DY_INT: {
        const char* p = rt_s(d->slots[3])->data;
        for (uint8_t t = RT_I8; t <= RT_U64; t++) {
            if (!strcmp(prim_name(t), p)) return is_unsigned(t) ? rv_uint((uint64_t)i, t) : rv_int(i, t);
        }
        return rv_i64(i);
    }
    case DY_FLOAT:
        if (!strcmp(rt_s(d->slots[3])->data, "f32")) return rv_f32((float)d->slots[2].v.f);
        return rv_f64(d->slots[2].v.f);
    case DY_STR: return rv_view(d->slots[3]);
    case DY_VEC: {
        RObj* items = rv_o(d->slots[4]);
        int n = (int)items->len;
        rv* arr = (rv*)xmalloc(sizeof(rv) * (size_t)(n + 1));
        for (int k = 0; k < n; k++) {
            int o2;
            arr[k] = dyn_to(rv_o(items->slots[k]), &o2);
        }
        rv r = rt_vec_from(n, arr);
        xfree(arr);
        *owned = 1;
        return r;
    }
    default: return rv_null();
    }
}

static int dyn_invoke(rv* out, rv* args, int stoppable) {
    RStr* name = rt_s(args[0]);
    RStr* cls = rt_s(args[1]);
    int64_t id = args[2].v.i;
    RObj* list = rv_o(args[3]);
    rv self = rv_null();
    int st;
    if (cls->len > 0) {
        st = rt_std_new(&self, cls->data, 0, NULL);
        if (st) return st;
        rv_o(self)->slots[0] = rv_i64(id);
    }
    int n = (int)list->len;
    rv* a = (rv*)xmalloc(sizeof(rv) * (size_t)(n + 1));
    int* owned = (int*)xmalloc(sizeof(int) * (size_t)(n + 1));
    for (int k = 0; k < n; k++) a[k] = dyn_to(rv_o(list->slots[k]), &owned[k]);
    rv r = rv_void();
    guest_call = stoppable ? 2 : 1;
    st = rt_native(&r, name->data, self.tag == RT_OBJ ? rv_view(self) : self, n, a, 0, 0);
    guest_call = 0;
    int stopped = st == ST_FATAL && RT_LD32(&guest_stop) && !RT_LD32(&rt_cancel) && !strcmp(fatal_name, "Cancelled");
    if (stopped) {
        /* nur das Warten endet, nicht der Interpreter */
        fatal_pending = 0;
        xfree(fatal_msg);
        fatal_msg = NULL;
        st = ST_OK;
    }
    for (int k = 0; k < n; k++)
        if (owned[k]) rt_drop(a[k]);
    xfree(a);
    xfree(owned);
    if (self.tag == RT_OBJ) {
        RObj* o = rv_o(self);
        for (int64_t k = o->len - 1; k >= 0; k--) {
            rv x = o->slots[k];
            o->slots[k] = rv_moved();
            rt_drop(x);
        }
        o->alive = 0;
        obj_free(o);
    }
    if (st) return st;
    st = dyn_from(out, r, 1);
    if (!st && stopped) rv_o(*out)->slots[0] = rv_i64(DY_STOPPED);
    return st;
}

/* ---------------------------------------------------------------- Threads des Interpreters
 * cresi führt jeden Cres-Thread auf einem eigenen Thread aus; an der Reihe ist immer nur einer.
 * Native::turnTake wartet in der Reihenfolge der Bitten, turnGive gibt weiter. turnWait gibt weiter
 * und schläft, bis der Thread an der Reihe die Nummer weckt (turnWake) oder die Zeit abläuft. Jeder
 * Thread wartet an seiner eigenen Bedingung: Ein Wechsel weckt genau einen. */
static int64_t sync_deadline(int64_t nanos);

typedef struct TurnWait {
    RtCond* cv;
    int64_t key;
    int queued;         /* steht in der Reihe, schläft nicht mehr */
    int go;             /* ist an der Reihe */
    struct TurnWait* next;
} TurnWait;

static RtMutex turn_mu = RT_MUTEX_INIT;
static int turn_busy = 0;
static TurnWait* turn_head = NULL;
static TurnWait* turn_tail = NULL;
static TurnWait* turn_asleep = NULL;
static RT_TLS RtCond turn_cv = RT_COND_INIT;

/* Alle folgenden mit gehaltener turn_mu */
static void turn_enqueue(TurnWait* w) {
    w->queued = 1;
    w->next = NULL;
    if (turn_tail) turn_tail->next = w;
    else turn_head = w;
    turn_tail = w;
}

static void turn_next(void) {
    TurnWait* w = turn_head;
    turn_busy = w != NULL;
    if (!w) return;
    turn_head = w->next;
    if (!turn_head) turn_tail = NULL;
    w->go = 1;
    cv_one(w->cv);
}

static void turn_enter(TurnWait* w) {
    if (!turn_busy) {
        turn_busy = 1;
        return;
    }
    turn_enqueue(w);
    /* Auf die Reihe wartet ein Thread wie auf die Eingabe: Das Ende des Programms hält er nicht auf (R-16.6). */
    if (rt_mt) sync_input(1);
    while (!w->go) cv_wait(w->cv, &turn_mu, -1);
    if (rt_mt) sync_input(0);
}

static void turn_sleep(TurnWait* w, int64_t nanos) {
    int64_t end = nanos < 0 ? 0 : sync_deadline(nanos);
    w->next = turn_asleep;
    turn_asleep = w;
    turn_next();
    if (rt_mt) sync_input(1);
    while (!w->go) {
        int64_t ms = -1;
        if (nanos >= 0 && !w->queued) {
            int64_t rest = end - mono_nanos();
            if (rest <= 0) {
                TurnWait** p = &turn_asleep;
                while (*p != w) p = &(*p)->next;
                *p = w->next;
                turn_enter(w);
                break;
            }
            ms = rest / 1000000 + 1;
        }
        cv_wait(w->cv, &turn_mu, ms);
    }
    if (rt_mt) sync_input(0);
}

static void turn_wake(int64_t key) {
    for (TurnWait** p = &turn_asleep; *p; p = &(*p)->next) {
        TurnWait* w = *p;
        if (w->key != key) continue;
        *p = w->next;
        turn_enqueue(w);
        return;
    }
}

/* Native::turnStart, turnTake, turnGive, turnWait und turnWake */
static void native_turn(const char* what, rv* args) {
    TurnWait w;
    memset(&w, 0, sizeof w);
    w.cv = &turn_cv;
    mu_lock(&turn_mu);
    if (!strcmp(what, "Start")) {
        RT_ST32(&guest_stop, 0);
        turn_busy = 1;
    } else if (!strcmp(what, "Take")) {
        turn_enter(&w);
    } else if (!strcmp(what, "Give")) {
        turn_next();
    } else if (!strcmp(what, "Wait")) {
        w.key = args[0].v.i;
        turn_sleep(&w, args[1].v.i);
    } else {
        turn_wake(args[0].v.i);
    }
    mu_unlock(&turn_mu);
}

/* ================================================================ Dynamische C-Aufrufe (M21)
 * Der Interpreter in crescc ruft Methoden von extern-Klassen ohne libffi auf: Die Argumente
 * haben nur die Klassen Ganzzahl oder Zeiger (64 Bit), double und float (R-15.6). Ein Aufruf
 * geht über einen Funktionszeigertyp, der zur Verteilung auf Register und Stapel passt:
 * - x64 Windows: die ersten vier Positionen je nach Klasse in einem Ganzzahl- oder
 *   Gleitkommaregister, alle weiteren in 8 Byte auf dem Stapel;
 * - System V x64 und AArch64 (ohne Apple): Ganzzahl- und Gleitkommaregister getrennt gezählt,
 *   der Rest in der Reihenfolge der Argumente in 8 Byte auf dem Stapel.
 * Ein float steht in den unteren 32 Bit eines double-Registers oder Stapelplatzes. Mehr
 * Argumente, als der Aufrufer übergibt, liest die Funktion nicht; überzählige schaden nicht.
 * Eine extern-Methode hat höchstens 24 Parameter in C (R-15.29); so viele Plätze gibt es hier. */
#define DC_MAX 24
enum { DC_INT, DC_DBL, DC_FLT };

typedef union DcBits {
    double d;
    float f;
    uint64_t u;
    int64_t i;
} DcBits;

#if defined(_WIN64)
#define DC_SUPPORTED 1
#define DC_P(...) __VA_ARGS__
#define DC_CASE(m, T, V) case m: \
    if (rc == DC_INT) *ri = ((int64_t (*)(T, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t))fn)(V, s[4], s[5], s[6], s[7], s[8], s[9], s[10], s[11], s[12], s[13], s[14], s[15], s[16], s[17], s[18], s[19], s[20], s[21], s[22], s[23]); \
    else if (rc == DC_DBL) *rd = ((double (*)(T, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t))fn)(V, s[4], s[5], s[6], s[7], s[8], s[9], s[10], s[11], s[12], s[13], s[14], s[15], s[16], s[17], s[18], s[19], s[20], s[21], s[22], s[23]); \
    else *rf = ((float (*)(T, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t))fn)(V, s[4], s[5], s[6], s[7], s[8], s[9], s[10], s[11], s[12], s[13], s[14], s[15], s[16], s[17], s[18], s[19], s[20], s[21], s[22], s[23]); \
    break;

static int dc_call(void* fn, int n, const int* cls, const DcBits* a, int rc, int64_t* ri, double* rd, float* rf) {
    int64_t s[DC_MAX] = { 0 };
    double d[4] = { 0 };
    int mask = 0;
    if (n > DC_MAX) return 0;
    for (int i = 0; i < n; i++) {
        s[i] = a[i].i;
        if (i < 4 && cls[i] != DC_INT) {
            d[i] = a[i].d;
            mask |= 1 << i;
        }
    }
    switch (mask) {
    DC_CASE(0, DC_P(int64_t, int64_t, int64_t, int64_t), DC_P(s[0], s[1], s[2], s[3]))
    DC_CASE(1, DC_P(double, int64_t, int64_t, int64_t), DC_P(d[0], s[1], s[2], s[3]))
    DC_CASE(2, DC_P(int64_t, double, int64_t, int64_t), DC_P(s[0], d[1], s[2], s[3]))
    DC_CASE(3, DC_P(double, double, int64_t, int64_t), DC_P(d[0], d[1], s[2], s[3]))
    DC_CASE(4, DC_P(int64_t, int64_t, double, int64_t), DC_P(s[0], s[1], d[2], s[3]))
    DC_CASE(5, DC_P(double, int64_t, double, int64_t), DC_P(d[0], s[1], d[2], s[3]))
    DC_CASE(6, DC_P(int64_t, double, double, int64_t), DC_P(s[0], d[1], d[2], s[3]))
    DC_CASE(7, DC_P(double, double, double, int64_t), DC_P(d[0], d[1], d[2], s[3]))
    DC_CASE(8, DC_P(int64_t, int64_t, int64_t, double), DC_P(s[0], s[1], s[2], d[3]))
    DC_CASE(9, DC_P(double, int64_t, int64_t, double), DC_P(d[0], s[1], s[2], d[3]))
    DC_CASE(10, DC_P(int64_t, double, int64_t, double), DC_P(s[0], d[1], s[2], d[3]))
    DC_CASE(11, DC_P(double, double, int64_t, double), DC_P(d[0], d[1], s[2], d[3]))
    DC_CASE(12, DC_P(int64_t, int64_t, double, double), DC_P(s[0], s[1], d[2], d[3]))
    DC_CASE(13, DC_P(double, int64_t, double, double), DC_P(d[0], s[1], d[2], d[3]))
    DC_CASE(14, DC_P(int64_t, double, double, double), DC_P(s[0], d[1], d[2], d[3]))
    DC_CASE(15, DC_P(double, double, double, double), DC_P(d[0], d[1], d[2], d[3]))
    }
    return 1;
}
#elif defined(__x86_64__) || (defined(__aarch64__) && !defined(__APPLE__))
#define DC_SUPPORTED 1
#if defined(__x86_64__)
#define DC_NI 6
#define DC_IT int64_t, int64_t, int64_t, int64_t, int64_t, int64_t
#define DC_IV g[0], g[1], g[2], g[3], g[4], g[5]
#else
#define DC_NI 8
#define DC_IT int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t
#define DC_IV g[0], g[1], g[2], g[3], g[4], g[5], g[6], g[7]
#endif
#define DC_DT double, double, double, double, double, double, double, double
#define DC_DV d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7]
#define DC_ST int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t
#define DC_SV s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7], s[8], s[9], s[10], s[11], s[12], s[13], s[14], s[15], s[16], s[17]

static int dc_call(void* fn, int n, const int* cls, const DcBits* a, int rc, int64_t* ri, double* rd, float* rf) {
    int64_t g[8] = { 0 };
    double d[8] = { 0 };
    int64_t s[18] = { 0 };
    int ng = 0, nd = 0, ns = 0;
    for (int i = 0; i < n; i++) {
        if (cls[i] == DC_INT) {
            if (ng < DC_NI) g[ng++] = a[i].i;
            else if (ns < 18) s[ns++] = a[i].i;
            else return 0;
        } else {
            if (nd < 8) d[nd++] = a[i].d;
            else if (ns < 18) s[ns++] = a[i].i;
            else return 0;
        }
    }
    if (rc == DC_INT) *ri = ((int64_t (*)(DC_IT, DC_DT, DC_ST))fn)(DC_IV, DC_DV, DC_SV);
    else if (rc == DC_DBL) *rd = ((double (*)(DC_IT, DC_DT, DC_ST))fn)(DC_IV, DC_DV, DC_SV);
    else *rf = ((float (*)(DC_IT, DC_DT, DC_ST))fn)(DC_IV, DC_DV, DC_SV);
    return 1;
}
#else
#define DC_SUPPORTED 0
static int dc_call(void* fn, int n, const int* cls, const DcBits* a, int rc, int64_t* ri, double* rd, float* rf) {
    (void)fn; (void)n; (void)cls; (void)a; (void)rc; (void)ri; (void)rd; (void)rf;
    return 0;
}
#endif

static char* dyn_last_error = NULL;

static void dyn_set_error(char* msg) {
    if (dyn_last_error) xfree(dyn_last_error);
    dyn_last_error = msg;
}

static int native_lib_query(rv* out, rv* args, int what);

/* Native::libOpen(lib, file, dirs): die erste Datei, die sich laden lässt, in den Ordnern und dann über
 * die Suche des Systems (R-15.21); sonst 0 mit der Meldung */
static int dyn_lib_open(rv* out, rv* args) {
    const char* lib = rt_s(args[0])->data;
    const char* file = rt_s(args[1])->data;
    RObj* dirs = rv_o(args[2]);
    void* h = NULL;
    char* err = NULL;
    char* first = NULL;
    Buf used = { 0 };
    for (int64_t i = 0; i < dirs->len && !h; i++) {
        Buf p = { 0 };
        buf_str(&p, rt_s(dirs->slots[i])->data);
        buf_str(&p, "/");
        buf_str(&p, file);
        if (native_exists(p.p)) {
            if (err) { xfree(err); err = NULL; }
            h = native_open_path(p.p, &err);
            /* Ohne Erfolg gilt die Meldung der ersten Datei, die es gibt, denn sie sagt, was nicht stimmt. */
            if (!h && !first) {
                first = err;
                err = NULL;
                buf_str(&used, p.p);
            }
        }
        xfree(p.p);
    }
    if (!h) {
        if (err) { xfree(err); err = NULL; }
        h = native_open_path(file, &err);
        if (first) {
            xfree(err);
            err = first;
            first = NULL;
        } else {
            buf_str(&used, file);
        }
    }
    if (first) xfree(first);
    if (!h) {
        Buf m = { 0 };
        buf_fmt(&m, "Cannot load C library \"%s\" (%s): %s", lib, used.p ? used.p : file, err ? err : "unknown error");
        dyn_set_error(m.p);
    }
    if (err) xfree(err);
    if (used.p) xfree(used.p);
    *out = rv_i64((int64_t)(intptr_t)h);
    return ST_OK;
}

static int dyn_lib_symbol(rv* out, rv* args) {
    void* h = (void*)(intptr_t)args[0].v.i;
    const char* name = rt_s(args[1])->data;
#ifdef _WIN32
    void* f = (void*)GetProcAddress((HMODULE)h, name);
#else
    void* f = dlsym(h, name);
#endif
    *out = rv_i64((int64_t)(intptr_t)f);
    return ST_OK;
}

/* ================================================================ Rückrufe im Interpreter (M35)
 * Der Interpreter hat zur Laufzeit keinen C-Compiler. C bekommt deshalb eine von wenigen vorab
 * übersetzten Funktionen (das Gegenstück zu dc_call): Sie liest alle Register und Stapelplätze,
 * in denen Argumente stehen können, und der Kontext DcCb (immer das erste Argument) sagt, welche
 * davon gelten. Die Argumente gehen als Dyn an den Handler des Interpreters (Native::callCb).
 * - x64 Windows: je Belegung der Plätze 2 bis 4 mit Ganzzahl oder Gleitkomma eine Funktion;
 * - System V x64 und AArch64 (ohne Apple): eine Funktion, Register getrennt gezählt.
 * Je Art des Ergebnisses (Ganzzahl, double, float) gibt es eine eigene Fassung. */
enum { CB_VOID = 0, CB_STR = 200, CB_STRN = 201, CB_BYTES = 202, CB_BAD = 255 };

typedef struct DcCb {
    uint32_t live;
    int own;
    int running;                /* so oft läuft er gerade, geschachtelt */
    int64_t tid;                /* der Thread, der ihn übergeben hat (R-15.27) */
    int64_t id;
    int n;                      /* Parameter in Cres */
    uint8_t ret;
    uint8_t kinds[DC_MAX];
} DcCb;

/* Verlässt eine Exception Cres-Code, den C gerufen hat, wird sie zum Programmfehler (R-15.28) */
static int native_cb_error(int st);

/* der laufende Aufruf Native::callCb dieses Threads */
static RT_TLS rv dc_cb_state;
static RT_TLS rv dc_cb_handler;
static RT_TLS int dc_cb_on = 0;
static RT_TLS int dc_cb_st = ST_OK;

static uint8_t dc_cb_kind(const char* s, size_t n) {
    static const uint8_t tags[] = { RT_BOOL, RT_BYTE, RT_I8, RT_I16, RT_I32, RT_I64, RT_U8, RT_U16, RT_U32, RT_U64, RT_F32, RT_F64 };
    if (n == 4 && !memcmp(s, "void", 4)) return CB_VOID;
    if (n == 3 && !memcmp(s, "str", 3)) return CB_STR;
    if (n == 4 && !memcmp(s, "strn", 4)) return CB_STRN;
    if (n == 5 && !memcmp(s, "bytes", 5)) return CB_BYTES;
    for (size_t i = 0; i < sizeof tags; i++) {
        const char* p = prim_name(tags[i]);
        if (strlen(p) == n && !memcmp(p, s, n)) return tags[i];
    }
    return CB_BAD;
}

/* Signatur "ERGEBNIS;PARAMETER,PARAMETER": NULL, wenn sie nicht passt */
static DcCb* dc_cb_new(int64_t id, const char* sig, int own) {
    const char* semi = strchr(sig, ';');
    if (!semi) return NULL;
    DcCb* cb = (DcCb*)xmalloc(sizeof(DcCb));
    cb->live = RT_CB_LIVE;
    cb->own = own;
    cb->running = 0;
    cb->tid = sync_self_id();
    cb->id = id;
    cb->n = 0;
    cb->ret = dc_cb_kind(sig, (size_t)(semi - sig));
    int slots = 1;
    const char* p = semi + 1;
    while (*p) {
        const char* e = strchr(p, ',');
        size_t len = e ? (size_t)(e - p) : strlen(p);
        uint8_t k = dc_cb_kind(p, len);
        slots += k == CB_BYTES ? 2 : 1;
        if (k == CB_BAD || k == CB_VOID || cb->n >= DC_MAX || slots > DC_MAX) {
            xfree(cb);
            return NULL;
        }
        cb->kinds[cb->n++] = k;
        p += len;
        if (*p == ',') p++;
    }
    if (cb->ret == CB_BAD || cb->ret >= CB_STR) {
        xfree(cb);
        return NULL;
    }
    return cb;
}

/* v: die Parameter in C nach dem Kontext, der Reihe nach */
static void dc_cb_run(DcCb* cb, const DcBits* v, DcBits* res) {
    res->u = 0;
    if (native_depth <= 0 || !dc_cb_on) native_cb_foreign("called", 0);
    if (cb->tid != sync_self_id()) native_cb_foreign("called", 1);
    if (dc_cb_st != ST_OK) return;
    /* Nach release (R-15.26) meldet der Interpreter den Aufruf selbst; er kennt die Nummer */
    int n = cb->live == RT_CB_LIVE ? cb->n : 0;
    cb->running++;
    if (rt_mt) sync_input(0);
    int st = ST_OK;
    int j = 0;
    RObj* list = rt_vec_new(n);
    for (int i = 0; i < n && st == ST_OK; i++) {
        rv x = rv_void();
        uint8_t k = cb->kinds[i];
        switch (k) {
        case CB_STR: case CB_STRN: {
            /* NULL wird null, ungültiges UTF-8 false; der Interpreter meldet beides */
            const char* p = (const char*)(intptr_t)v[j++].i;
            if (!p) x = rv_null();
            else {
                int64_t len = (int64_t)strlen(p);
                x = utf8_valid((const unsigned char*)p, len) ? rt_str_from(p, len) : rv_bool(0);
            }
            break;
        }
        case CB_BYTES: {
            const uint8_t* p = (const uint8_t*)(intptr_t)v[j].i;
            size_t len = (size_t)v[j + 1].u;
            j += 2;
            x = rt_native_cb_bytes(p, len);
            break;
        }
        case RT_F64: x = rv_f64(v[j++].d); break;
        case RT_F32: x = rv_f32(v[j++].f); break;
        case RT_BOOL: x = rv_bool((v[j++].u & 0xff) != 0); break;
        case RT_BYTE: x = rv_byte((uint8_t)v[j++].u); break;
        case RT_I8: x = rv_int((int8_t)v[j++].i, k); break;
        case RT_I16: x = rv_int((int16_t)v[j++].i, k); break;
        case RT_I32: x = rv_int((int32_t)v[j++].i, k); break;
        case RT_I64: x = rv_int(v[j++].i, k); break;
        case RT_U8: x = rv_uint((uint8_t)v[j++].u, k); break;
        case RT_U16: x = rv_uint((uint16_t)v[j++].u, k); break;
        case RT_U32: x = rv_uint((uint32_t)v[j++].u, k); break;
        default: x = rv_uint(v[j++].u, k); break;
        }
        rv d;
        st = dyn_from(&d, x, 1);
        if (st == ST_OK) rt_vec_push(list, d);
    }
    rv lv = rv_obj(list, F_OWN);
    if (st == ST_OK) {
        rv hargs[3];
        rv r = rv_void();
        hargs[0] = dc_cb_state;
        hargs[1] = rv_i64(cb->id);
        hargs[2] = rv_view(lv);
        st = rt_call_value(&r, dc_cb_handler, hargs);
        if (st == ST_OK && r.tag == RT_OBJ) {
            RObj* d = rv_o(r);
            if (cb->ret == RT_F64) res->d = d->slots[2].v.f;
            else if (cb->ret == RT_F32) res->f = (float)d->slots[2].v.f;
            else if (cb->ret == RT_BOOL) res->i = d->slots[1].v.i != 0;
            else if (cb->ret != CB_VOID) res->i = d->slots[1].v.i;
        }
        if (st == ST_OK) st = rt_drop(r);
    }
    st = native_cb_error(rt_combine(st, rt_drop(lv)));
    if (st != ST_OK) {
        dc_cb_st = st;
        res->u = 0;
    }
    cb->running--;
    out_flush();
    fflush(stderr);
    if (rt_mt) sync_input(1);
    if (cb->live != RT_CB_LIVE && cb->running == 0 && rt_release) xfree(cb);
}

/* release eines own-Rückrufs (R-15.26): Der Handler bekommt die Nummer -(id + 1); er meldet auch
 * ein zweites release. Läuft der Rückruf noch, bleibt der Kontext bis zum Ende des Laufs. */
static void dc_cb_release(void* ctx) {
    DcCb* cb = (DcCb*)ctx;
    if (native_depth <= 0 || !dc_cb_on) native_cb_foreign("released", 0);
    if (cb->tid != sync_self_id()) native_cb_foreign("released", 1);
    int first = cb->live == RT_CB_LIVE;
    cb->live = 0;
    if (dc_cb_st != ST_OK) return;
    if (rt_mt) sync_input(0);
    rv lv = rv_obj(rt_vec_new(0), F_OWN);
    rv hargs[3];
    rv r = rv_void();
    hargs[0] = dc_cb_state;
    hargs[1] = rv_i64(-cb->id - 1);
    hargs[2] = rv_view(lv);
    int st = rt_call_value(&r, dc_cb_handler, hargs);
    if (st == ST_OK) st = rt_drop(r);
    st = native_cb_error(rt_combine(st, rt_drop(lv)));
    if (st != ST_OK) dc_cb_st = st;
    out_flush();
    fflush(stderr);
    if (rt_mt) sync_input(1);
    if (first && cb->running == 0 && rt_release) xfree(cb);
}

static int dc_cb_float(uint8_t k) { return k == RT_F32 || k == RT_F64; }

#if defined(_WIN64)
/* Die Stapelplätze liest die Funktion über die Adresse ihrer Rücksprungadresse und nicht als
 * eigene Parameter: Die Plätze eigener Parameter darf der Compiler als Ablage benutzen, und was
 * der Aufrufer nicht übergeben hat, gehört dort zu dessen Rahmen (gesicherte Register, seine
 * Rücksprungadresse). Nach der Rücksprungadresse kommen die vier Plätze der Register, danach
 * die Stapelplätze. */
#if defined(_MSC_VER)
#include <intrin.h>
#define DC_CB_RA() ((const int64_t*)_AddressOfReturnAddress())
#else
#define DC_CB_RA() ((const int64_t*)__builtin_frame_address(0) + 1)
#endif
#define DC_CB_FN(name, R, RF, T1, F1, T2, F2, T3, F3) \
static R name(void* ctx, T1 a1, T2 a2, T3 a3) { \
    DcBits v[23], res; \
    const int64_t* sp = DC_CB_RA() + 5; \
    v[0].u = 0; v[1].u = 0; v[2].u = 0; \
    v[0].F1 = a1; v[1].F2 = a2; v[2].F3 = a3; \
    for (int k = 0; k < 20; k++) v[3 + k].i = sp[k]; \
    dc_cb_run((DcCb*)ctx, v, &res); \
    return res.RF; \
}
#define DC_CB_3(m, T1, F1, T2, F2, T3, F3) \
    DC_CB_FN(dc_cbi_##m, int64_t, i, T1, F1, T2, F2, T3, F3) \
    DC_CB_FN(dc_cbd_##m, double, d, T1, F1, T2, F2, T3, F3) \
    DC_CB_FN(dc_cbf_##m, float, f, T1, F1, T2, F2, T3, F3)
DC_CB_3(0, int64_t, i, int64_t, i, int64_t, i)
DC_CB_3(1, double, d, int64_t, i, int64_t, i)
DC_CB_3(2, int64_t, i, double, d, int64_t, i)
DC_CB_3(3, double, d, double, d, int64_t, i)
DC_CB_3(4, int64_t, i, int64_t, i, double, d)
DC_CB_3(5, double, d, int64_t, i, double, d)
DC_CB_3(6, int64_t, i, double, d, double, d)
DC_CB_3(7, double, d, double, d, double, d)

static void* dc_cb_tramp(const DcCb* cb) {
    static void* const fi[8] = { (void*)dc_cbi_0, (void*)dc_cbi_1, (void*)dc_cbi_2, (void*)dc_cbi_3, (void*)dc_cbi_4, (void*)dc_cbi_5, (void*)dc_cbi_6, (void*)dc_cbi_7 };
    static void* const fd[8] = { (void*)dc_cbd_0, (void*)dc_cbd_1, (void*)dc_cbd_2, (void*)dc_cbd_3, (void*)dc_cbd_4, (void*)dc_cbd_5, (void*)dc_cbd_6, (void*)dc_cbd_7 };
    static void* const ff[8] = { (void*)dc_cbf_0, (void*)dc_cbf_1, (void*)dc_cbf_2, (void*)dc_cbf_3, (void*)dc_cbf_4, (void*)dc_cbf_5, (void*)dc_cbf_6, (void*)dc_cbf_7 };
    int mask = 0, j = 0;
    for (int i = 0; i < cb->n && j < 3; i++) {
        if (cb->kinds[i] == CB_BYTES) { j += 2; continue; }
        if (dc_cb_float(cb->kinds[i])) mask |= 1 << j;
        j++;
    }
    return cb->ret == RT_F64 ? fd[mask] : cb->ret == RT_F32 ? ff[mask] : fi[mask];
}
#elif defined(__x86_64__) || (defined(__aarch64__) && !defined(__APPLE__))
#if defined(__x86_64__)
#define DC_CB_GP int64_t g0, int64_t g1, int64_t g2, int64_t g3, int64_t g4
#define DC_CB_GV g[0].i = g0; g[1].i = g1; g[2].i = g2; g[3].i = g3; g[4].i = g4;
#else
#define DC_CB_GP int64_t g0, int64_t g1, int64_t g2, int64_t g3, int64_t g4, int64_t g5, int64_t g6
#define DC_CB_GV g[0].i = g0; g[1].i = g1; g[2].i = g2; g[3].i = g3; g[4].i = g4; g[5].i = g5; g[6].i = g6;
#endif

/* ordnet Register und Stapelplätze den Parametern zu, wie dc_call sie verteilt */
static void dc_cb_sort(const DcCb* cb, const DcBits* g, const DcBits* d, const DcBits* s, DcBits* v) {
    int ng = 0, nd = 0, ns = 0, j = 0;
    for (int i = 0; i < cb->n; i++) {
        int parts = cb->kinds[i] == CB_BYTES ? 2 : 1;
        for (int k = 0; k < parts; k++) {
            if (dc_cb_float(cb->kinds[i])) v[j++] = nd < 8 ? d[nd++] : s[ns++];
            else v[j++] = ng < DC_NI - 1 ? g[ng++] : s[ns++];
        }
    }
}

#define DC_CB_FN(name, R, RF) \
static R name(void* ctx, DC_CB_GP, double d0, double d1, double d2, double d3, double d4, double d5, double d6, double d7, \
              int64_t s0, int64_t s1, int64_t s2, int64_t s3, int64_t s4, int64_t s5, int64_t s6, int64_t s7, int64_t s8, \
              int64_t s9, int64_t s10, int64_t s11, int64_t s12, int64_t s13, int64_t s14, int64_t s15, int64_t s16, int64_t s17) { \
    DcBits g[8], d[8], s[18], v[DC_MAX], res; \
    DC_CB_GV \
    d[0].d = d0; d[1].d = d1; d[2].d = d2; d[3].d = d3; d[4].d = d4; d[5].d = d5; d[6].d = d6; d[7].d = d7; \
    s[0].i = s0; s[1].i = s1; s[2].i = s2; s[3].i = s3; s[4].i = s4; s[5].i = s5; s[6].i = s6; s[7].i = s7; s[8].i = s8; \
    s[9].i = s9; s[10].i = s10; s[11].i = s11; s[12].i = s12; s[13].i = s13; s[14].i = s14; s[15].i = s15; s[16].i = s16; s[17].i = s17; \
    dc_cb_sort((DcCb*)ctx, g, d, s, v); \
    dc_cb_run((DcCb*)ctx, v, &res); \
    return res.RF; \
}
DC_CB_FN(dc_cbi, int64_t, i)
DC_CB_FN(dc_cbd, double, d)
DC_CB_FN(dc_cbf, float, f)

static void* dc_cb_tramp(const DcCb* cb) {
    return cb->ret == RT_F64 ? (void*)dc_cbd : cb->ret == RT_F32 ? (void*)dc_cbf : (void*)dc_cbi;
}
#else
static void* dc_cb_tramp(const DcCb* cb) {
    (void)cb;
    return NULL;
}
#endif

/* Native::callC(address, ret, args) und Native::callCb(address, ret, args, state, handler):
 * Ergebnis ist ein Vektor aus dem Rückgabewert und danach je Vektor-Argument seinen Bytes nach
 * dem Aufruf. ret: "void", Name eines Grundtyps, "str" (NULL wird null, ungültiges UTF-8 false)
 * oder "ptr". Ein Argument mit kind DY_CB ist ein Rückruf: i die Nummer, s die Signatur, f != 0
 * bei own (dann bekommt C auch die Funktion zum Freigeben). */
static int dyn_call_c(rv* out, rv* args, int with_handler) {
    void* fn = (void*)(intptr_t)args[0].v.i;
    const char* ret = rt_s(args[1])->data;
    RObj* list = rv_o(args[2]);
    int cls[DC_MAX + 3];
    DcBits a[DC_MAX + 3];
    uint8_t* bufs[DC_MAX];
    int64_t lens[DC_MAX];
    DcCb* lent[DC_MAX];
    int n = 0, nb = 0, nl = 0;
    const char* problem = NULL;
    if (!DC_SUPPORTED) return rt_fatal("NativeError", "The interpreter cannot call C functions on this platform");
    for (int64_t k = 0; k < list->len && !problem; k++) {
        RObj* d = rv_o(list->slots[k]);
        int64_t kind = d->slots[0].v.i;
        int need = kind == DY_VEC ? 2 : kind == DY_CB ? (d->slots[2].v.f != 0 ? 3 : 2) : 1;
        if (n + need > DC_MAX) {
            problem = "The interpreter passes at most 24 arguments to a C function";
            break;
        }
        for (int i = 0; i < need; i++) {
            a[n + i].u = 0;
            cls[n + i] = DC_INT;
        }
        if (kind == DY_FLOAT) {
            if (!strcmp(rt_s(d->slots[3])->data, "f32")) {
                cls[n] = DC_FLT;
                a[n].f = (float)d->slots[2].v.f;
            } else {
                cls[n] = DC_DBL;
                a[n].d = d->slots[2].v.f;
            }
            n++;
        } else if (kind == DY_STR) {
            a[n++].i = (int64_t)(intptr_t)rt_s(d->slots[3])->data;
        } else if (kind == DY_VEC) {
            RObj* items = rv_o(d->slots[4]);
            int64_t len = items->len;
            uint8_t* b = (uint8_t*)xmalloc((size_t)(len + 1));
            for (int64_t i = 0; i < len; i++) b[i] = (uint8_t)rv_o(items->slots[i])->slots[1].v.i;
            bufs[nb] = b;
            lens[nb++] = len;
            a[n++].i = (int64_t)(intptr_t)b;
            a[n++].i = len;
        } else if (kind == DY_CB) {
            int own = d->slots[2].v.f != 0;
            DcCb* cb = with_handler ? dc_cb_new(d->slots[1].v.i, rt_s(d->slots[3])->data, own) : NULL;
            void* tramp = cb ? dc_cb_tramp(cb) : NULL;
            if (!tramp) {
                if (cb) xfree(cb);
                problem = "The interpreter cannot pass this callback to a C function";
                break;
            }
            a[n++].i = (int64_t)(intptr_t)tramp;
            a[n++].i = (int64_t)(intptr_t)cb;
            if (own) a[n++].i = (int64_t)(intptr_t)(void*)dc_cb_release;
            else lent[nl++] = cb;
        } else {
            a[n++].i = d->slots[1].v.i;
        }
    }
    if (problem) {
        for (int b = 0; b < nb; b++) xfree(bufs[b]);
        for (int b = 0; b < nl; b++) xfree(lent[b]);
        return rt_fatal("NativeError", "%s", problem);
    }
    int rc = !strcmp(ret, "f64") ? DC_DBL : !strcmp(ret, "f32") ? DC_FLT : DC_INT;
    int64_t ri = 0;
    double rd = 0;
    float rf = 0;
    /* der Handler dieses Aufrufs gilt für jeden Rückruf, den C darin ruft */
    rv state0 = dc_cb_state, handler0 = dc_cb_handler;
    int on0 = dc_cb_on, st0 = dc_cb_st;
    if (with_handler) {
        dc_cb_state = args[3];
        dc_cb_handler = args[4];
    }
    dc_cb_on = with_handler;
    dc_cb_st = ST_OK;
    rt_native_flush();
    int ok = dc_call(fn, n, cls, a, rc, &ri, &rd, &rf);
    rt_native_done();
    int cst = dc_cb_st;
    dc_cb_state = state0;
    dc_cb_handler = handler0;
    dc_cb_on = on0;
    dc_cb_st = st0;
    for (int b = 0; b < nl; b++) {
        lent[b]->live = 0;
        xfree(lent[b]);
    }
    if (!ok || cst != ST_OK) {
        for (int b = 0; b < nb; b++) xfree(bufs[b]);
        if (cst != ST_OK) return cst;
        return rt_fatal("NativeError", "The interpreter cannot pass these arguments to a C function");
    }
    rv elems[DC_MAX + 1];
    rv r = rv_void();
    if (!strcmp(ret, "f64")) r = rv_f64(rd);
    else if (!strcmp(ret, "f32")) r = rv_f32(rf);
    else if (!strcmp(ret, "bool")) r = rv_bool((ri & 0xff) != 0);
    else if (!strcmp(ret, "byte")) r = rv_byte((uint8_t)ri);
    else if (!strcmp(ret, "ptr")) r = rv_uint((uint64_t)ri, RT_U64);
    else if (!strcmp(ret, "str")) {
        const char* p = (const char*)(intptr_t)ri;
        if (!p) r = rv_null();
        else {
            int64_t len = (int64_t)strlen(p);
            r = utf8_valid((const unsigned char*)p, len) ? rt_str_from(p, len) : rv_bool(0);
        }
    } else if (strcmp(ret, "void")) {
        for (uint8_t t = RT_I8; t <= RT_U64; t++) {
            if (strcmp(prim_name(t), ret)) continue;
            switch (t) {
            case RT_I8: r = rv_int((int8_t)ri, t); break;
            case RT_I16: r = rv_int((int16_t)ri, t); break;
            case RT_I32: r = rv_int((int32_t)ri, t); break;
            case RT_I64: r = rv_int(ri, t); break;
            case RT_U8: r = rv_uint((uint8_t)ri, t); break;
            case RT_U16: r = rv_uint((uint16_t)ri, t); break;
            case RT_U32: r = rv_uint((uint32_t)ri, t); break;
            default: r = rv_uint((uint64_t)ri, t); break;
            }
        }
    }
    elems[0] = r;
    for (int b = 0; b < nb; b++) {
        rv* bytes = (rv*)xmalloc(sizeof(rv) * (size_t)(lens[b] + 1));
        for (int64_t i = 0; i < lens[b]; i++) bytes[i] = rv_byte(bufs[b][i]);
        elems[b + 1] = rt_vec_from((int)lens[b], bytes);
        xfree(bytes);
        xfree(bufs[b]);
    }
    return dyn_from(out, rt_vec_from(nb + 1, elems), 1);
}

/* ---------------------------------------------------------------- SHA-256 (M30)
   Sha256::hexText und Sha256::hex rechnen im erzeugten Code hier statt im Cres-Rumpf von
   cres/hash/Sha256.cres (gleiches Ergebnis nach FIPS 180-4; der Rumpf rechnet ui64 über
   die allgemeine Darstellung und ist für die Schlüssel des Bau-Caches zu langsam). */

static const uint32_t SHA_K[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
};

#define SHA_ROR(x, n) (((x) >> (n)) | ((x) << (32 - (n))))

static void sha_block(uint32_t* h, const unsigned char* p) {
    uint32_t w[64];
    for (int i = 0; i < 16; i++) {
        w[i] = ((uint32_t)p[i * 4] << 24) | ((uint32_t)p[i * 4 + 1] << 16) | ((uint32_t)p[i * 4 + 2] << 8) | (uint32_t)p[i * 4 + 3];
    }
    for (int i = 16; i < 64; i++) {
        uint32_t s0 = SHA_ROR(w[i - 15], 7) ^ SHA_ROR(w[i - 15], 18) ^ (w[i - 15] >> 3);
        uint32_t s1 = SHA_ROR(w[i - 2], 17) ^ SHA_ROR(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], k = h[7];
    for (int i = 0; i < 64; i++) {
        uint32_t t1 = k + (SHA_ROR(e, 6) ^ SHA_ROR(e, 11) ^ SHA_ROR(e, 25)) + ((e & f) ^ (~e & g)) + SHA_K[i] + w[i];
        uint32_t t2 = (SHA_ROR(a, 2) ^ SHA_ROR(a, 13) ^ SHA_ROR(a, 22)) + ((a & b) ^ (a & c) ^ (b & c));
        k = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
    }
    h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += k;
}

static rv sha256_hex(const unsigned char* data, int64_t n) {
    uint32_t h[8] = { 0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19 };
    int64_t i = 0;
    for (; i + 64 <= n; i += 64) sha_block(h, data + i);
    unsigned char last[128];
    int64_t r = n - i;
    memset(last, 0, sizeof last);
    if (r > 0) memcpy(last, data + i, (size_t)r);
    last[r] = 0x80;
    int64_t len = r + 1 + 8 <= 64 ? 64 : 128;
    uint64_t bits = (uint64_t)n * 8;
    for (int j = 0; j < 8; j++) last[len - 1 - j] = (unsigned char)(bits >> (8 * j));
    sha_block(h, last);
    if (len == 128) sha_block(h, last + 64);
    char hex[65];
    static const char digits[] = "0123456789abcdef";
    for (int j = 0; j < 8; j++) {
        for (int s = 0; s < 8; s++) hex[j * 8 + s] = digits[(h[j] >> (28 - 4 * s)) & 0xF];
    }
    hex[64] = 0;
    return rt_str_from(hex, 64);
}

static int native_sha256(rv* out, rv v) {
    if (v.tag == RT_STR) {
        RStr* s = rt_s(v);
        *out = sha256_hex((const unsigned char*)s->data, s->len);
        return ST_OK;
    }
    Buf b = { 0 };
    buf_str(&b, "");
    if (v.tag == RT_OBJ || v.tag == RT_SLICE) {
        int64_t a, e;
        RObj* o = rt_span(v, &a, &e);
        vec_bytes_to(&b, o, a, e, 0);
    }
    *out = sha256_hex((const unsigned char*)b.p, b.n);
    xfree(b.p);
    return ST_OK;
}

/* ================================================================ Byteströme (Abschnitt 33)
 * FileReader und FileWriter halten ihre Datei in native und den Pfad im ersten Fach (wie
 * TextReader). Der Leser liest ohne eigenen Puffer: Ein Aufruf von readInto ist höchstens ein
 * Aufruf des Systems und wartet nur auf das erste Byte (R-13.128); kleine Stücke puffert
 * BufferedReader. Der Schreiber puffert (64 KiB), flush() übergibt dem System (R-13.133). */

static const RClass* cls_named(const char* full) {
    for (int32_t i = 0; i < rt_def_count; i++) {
        if (rt_classes[i] && !strcmp(rt_classes[i]->full, full)) return rt_classes[i];
    }
    return NULL;
}

/* Vektor, festes Array oder Bereich von Bytes als Argument: die Plätze a bis e */
static RObj* bytes_arg(rv d, int64_t* a, int64_t* e) {
    *a = *e = 0;
    if (d.tag != RT_OBJ && d.tag != RT_SLICE) return NULL;
    return rt_span(d, a, e);
}

/* legt n Bytes ab der Stelle a in v ab */
static void bytes_put(RObj* v, int64_t a, const char* p, int64_t n) {
    if (n <= 0) return;
    if (v->ek == RT_BYTE) { memmove((char*)v->slots + a, p, (size_t)n); return; }
    for (int64_t i = 0; i < n; i++) {
        if (v->ek) rt_ek_seti(v->slots, v->ek, a + i, (int64_t)(uint8_t)p[i]);
        else v->slots[a + i] = rv_byte((uint8_t)p[i]);
    }
}

/* die Bytes a bis e von v am Stück; *tmp ist danach freizugeben */
static const char* bytes_ptr(const RObj* v, int64_t a, int64_t e, Buf* tmp) {
    if (v->ek == RT_BYTE) return (const char*)v->slots + a;
    buf_str(tmp, "");
    vec_bytes_to(tmp, v, a, e, 1);
    return tmp->p;
}

static int64_t file_read_some(FILE* f, char* p, int64_t n) {
#ifdef _WIN32
    if (n > 0x40000000) n = 0x40000000;
    return (int64_t)_read(_fileno(f), p, (unsigned)n);
#else
    for (;;) {
        ssize_t got = read(fileno(f), p, (size_t)n);
        if (got >= 0 || errno != EINTR) return (int64_t)got;
    }
#endif
}

static int stream_object(rv* out, const char* full, FILE* f, rv path) {
    const RClass* c = cls_named(full);
    if (!c) {
        fclose(f);
        return rt_internal("class of the standard library is missing");
    }
    RObj* r = rt_obj_new(c, NULL, 0);
    r->native = f;
    rt_vec_push(r, rt_promote(rv_view(path)));
    *out = rv_obj(r, F_OWN);
    return ST_OK;
}

static int native_file_reader(rv* out, const char* m, RObj* o, rv* args) {
    FILE* f = o ? (FILE*)o->native : NULL;
    if (!strcmp(m, "close")) {
        if (f) fclose(f);
        if (o) o->native = NULL;
        return ST_OK;
    }
    if (!f) return rt_internal("FileReader without a file");
    const char* path = rt_s(o->slots[0])->data;
    if (!strcmp(m, "readInto")) {
        int64_t a, e;
        RObj* v = bytes_arg(args[0], &a, &e);
        int64_t n = e - a, got = 0;
        if (v && n > 0) {
            if (v->ek == RT_BYTE) got = file_read_some(f, (char*)v->slots + a, n);
            else {
                if (n > 65536) n = 65536;
                char* tmp = (char*)xmalloc((size_t)n);
                got = file_read_some(f, tmp, n);
                int err = errno;
                bytes_put(v, a, tmp, got);
                xfree(tmp);
                errno = err;
            }
            if (got < 0) return path_io_error(path);
        }
        *out = rv_i64(got);
        return ST_OK;
    }
#ifdef _WIN32
    int fd = _fileno(f);
    if (!strcmp(m, "position") || !strcmp(m, "seekTo")) {
        int64_t at = m[0] == 'p' ? _lseeki64(fd, 0, SEEK_CUR) : _lseeki64(fd, args[0].v.i, SEEK_SET);
        if (at < 0) return path_io_error(path);
        if (m[0] == 'p') *out = rv_i64(at);
        return ST_OK;
    }
    if (!strcmp(m, "size")) {
        struct _stat64 st;
        if (_fstat64(fd, &st) != 0) return path_io_error(path);
        *out = rv_i64((int64_t)st.st_size);
        return ST_OK;
    }
#else
    int fd = fileno(f);
    if (!strcmp(m, "position") || !strcmp(m, "seekTo")) {
        off_t at = m[0] == 'p' ? lseek(fd, 0, SEEK_CUR) : lseek(fd, (off_t)args[0].v.i, SEEK_SET);
        if (at < 0) return path_io_error(path);
        if (m[0] == 'p') *out = rv_i64((int64_t)at);
        return ST_OK;
    }
    if (!strcmp(m, "size")) {
        struct stat st;
        if (fstat(fd, &st) != 0) return path_io_error(path);
        *out = rv_i64((int64_t)st.st_size);
        return ST_OK;
    }
#endif
    return rt_internal("FileReader: unknown method");
}

static int native_file_writer(rv* out, const char* m, RObj* o, rv* args) {
    (void)out;
    FILE* f = o ? (FILE*)o->native : NULL;
    if (!strcmp(m, "close")) {
        /* schreibt aus, was noch im Puffer liegt; ein Fehler dabei geht verloren (R-13.133) */
        if (f) fclose(f);
        if (o) o->native = NULL;
        return ST_OK;
    }
    if (!f) return rt_internal("FileWriter without a file");
    const char* path = rt_s(o->slots[0])->data;
    if (!strcmp(m, "sync")) {
        if (fflush(f) != 0) return path_io_error(path);
        return ST_OK;
    }
    if (!strcmp(m, "writeBytes")) {
        int64_t a, e;
        RObj* v = bytes_arg(args[0], &a, &e);
        if (!v || e <= a) return ST_OK;
        Buf tmp = { 0 };
        const char* p = bytes_ptr(v, a, e, &tmp);
        int ok = fwrite(p, 1, (size_t)(e - a), f) == (size_t)(e - a);
        int err = errno;
        xfree(tmp.p);
        errno = err;
        if (!ok) return path_io_error(path);
        return ST_OK;
    }
    return rt_internal("FileWriter: unknown method");
}

static int in_fill(void);

static int native_streams(rv* out, const char* m, rv* args) {
    if (!strcmp(m, "copyBytes")) {
        int64_t ta, te, sa, se;
        RObj* t = bytes_arg(args[0], &ta, &te);
        RObj* s = bytes_arg(args[1], &sa, &se);
        int64_t n = te - ta < se - sa ? te - ta : se - sa;
        if (t && s && n > 0) {
            Buf tmp = { 0 };
            bytes_put(t, ta, bytes_ptr(s, sa, sa + n, &tmp), n);
            xfree(tmp.p);
        } else n = 0;
        *out = rv_i64(n);
        return ST_OK;
    }
    if (!strcmp(m, "zeros")) {
        int64_t n = args[0].v.i;
        if (n < 0) {
            Buf b = { 0 };
            buf_fmt(&b, "the number of bytes must be at least 0: %lld", (long long)n);
            int st = rt_throw_std("cres.core.ArgumentException", b.p);
            xfree(b.p);
            return st;
        }
        RObj* v = rt_vec_new_k(n, RT_BYTE);
        if (n > 0) memset(v->slots, 0, (size_t)n);
        v->len = n;
        *out = rv_obj(v, F_OWN);
        return ST_OK;
    }
    if (!strcmp(m, "lossy")) {
        int64_t a, e;
        RObj* v = bytes_arg(args[0], &a, &e);
        Buf tmp = { 0 }, b = { 0 };
        const char* p = v && e > a ? bytes_ptr(v, a, e, &tmp) : "";
        if (utf8_valid((const unsigned char*)p, e - a)) *out = rt_str_from(p, e - a);
        else {
            utf8_lossy(&b, (const unsigned char*)p, e - a);
            *out = rt_str_from(b.p, b.n);
        }
        xfree(tmp.p);
        xfree(b.p);
        return ST_OK;
    }
    if (!strcmp(m, "consoleRead")) {
        int64_t a, e;
        RObj* v = bytes_arg(args[0], &a, &e);
        int64_t k = 0;
        if (v && e > a) {
            int mt = in_begin(), why = 0;
            if (in_pos >= in_len && !in_fill()) why = in_err;
            k = in_len - in_pos < e - a ? in_len - in_pos : e - a;
            bytes_put(v, a, in_buf + in_pos, k);
            in_pos += k;
            int st = in_end(mt, ST_OK, NULL);
            if (st) return st;
            if (why) {
                errno = why;
                return path_io_error("stdin");
            }
        }
        *out = rv_i64(k);
        return ST_OK;
    }
    if (!strcmp(m, "consoleWrite") || !strcmp(m, "consoleFlush")) {
        int err = args[0].v.i != 0;
        int why = 0;
        if (err) out_flush();
        if (m[7] == 'W') {
            int64_t a, e;
            RObj* v = bytes_arg(args[1], &a, &e);
            if (v && e > a) {
                Buf tmp = { 0 };
                const char* p = bytes_ptr(v, a, e, &tmp);
                if (!std_write(err, p, e - a) && err) why = std_errno();
                xfree(tmp.p);
            }
        }
        /* wie Console::write sofort sichtbar und in der Reihenfolge von print (R-13.136) */
        if (err) {
            fflush(stderr);
        } else if (!RT_LD32(&out_lost)) {
            /* Den Fehler meldet die Exception, auch den von früherer Ausgabe im Puffer */
            out_flush();
            why = RT_LD32(&out_err);
            RT_ST32(&out_err, 0);
        }
        if (!why) return ST_OK;
        errno = why;
        return path_io_error(err ? "stderr" : "stdout");
    }
    return rt_internal("Streams: unknown method");
}

/* ================================================================ cres.io: Dateien, Verzeichnisse, Pfade
 *
 * Die eingebauten Methoden von File, FileLines, SaveFile, Dir und Path (R-13.19, R-13.20,
 * R-13.31, R-13.52, R-13.103). Ein Pfad, den das Programm übergibt, geht zuerst durch path_check. */

/* Text, Vektor oder Bereich von Bytes als Argument; *tmp ist danach freizugeben */
static const char* data_arg(rv d, int64_t* n, Buf* tmp) {
    if (d.tag == RT_STR) {
        *n = rt_s(d)->len;
        return rt_s(d)->data;
    }
    int64_t a, e;
    RObj* v = bytes_arg(d, &a, &e);
    *n = v && e > a ? e - a : 0;
    return *n ? bytes_ptr(v, a, e, tmp) : "";
}

/* öffnet eine Datei, auf die ein Argument zeigt; ein Verzeichnis ist ein Fehler */
static int file_for(FILE** f, const char* path, int mode) {
    if (is_dir(path)) {
        errno = EISDIR;
        return path_io_error(path);
    }
    *f = open_file(path, mode);
    return *f ? ST_OK : path_io_error(path);
}

/* FormatException, wenn b kein Text ist, sonst der Text; b ist danach verbraucht */
static int text_result(rv* out, Buf* b, const char* path) {
    if (utf8_valid((const unsigned char*)b->p, b->n)) {
        *out = buf_take(b);
        return ST_OK;
    }
    xfree(b->p);
    Buf m = { 0 };
    if (path) buf_fmt(&m, "%s: ", path);
    buf_str(&m, "Invalid UTF-8");
    int st = rt_throw_std("cres.core.FormatException", m.p);
    xfree(m.p);
    return st;
}

static int copy_file(rv* out, const char* from, const char* to) {
    PathInfo info;
    if (path_info(from, &info) != 0) return path_io_error(from);
    if (info.type != 0) {
        errno = info.type == 1 ? EISDIR : EINVAL;
        return path_io_error(from);
    }
    FILE* f = open_file(from, FM_READ);
    if (!f) return path_io_error(from);
    /* vor dem Öffnen des Ziels, denn das leert die Datei */
    if (same_file(from, to)) {
        fclose(f);
        Buf m = { 0 };
        buf_fmt(&m, "%s: source and target are the same file", from);
        return io_error_text(&m, rt_str_c(from));
    }
    FILE* g = open_file(to, FM_WRITE);
    int e = errno;
    const char* bad = g ? NULL : to;
    int64_t total = 0;
    char tmp[65536];
    while (!bad) {
        size_t k = fread(tmp, 1, sizeof tmp, f);
        e = errno;
        if (ferror(f)) {
            bad = from;
        } else if (k == 0) {
            break;
        } else if (fwrite(tmp, 1, k, g) != k) {
            e = errno;
            bad = to;
        }
        total += (int64_t)k;
    }
#ifndef _WIN32
    /* Rechte mitnehmen wie cresc (ein Programm aus dem Bau-Cache, M30) */
    struct stat a, b;
    if (!bad && fstat(fileno(f), &a) == 0 && fstat(fileno(g), &b) == 0 && S_ISREG(b.st_mode)) fchmod(fileno(g), a.st_mode & 07777);
#endif
    fclose(f);
    if (g && fclose(g) != 0 && !bad) {
        e = errno;
        bad = to;
    }
    if (bad) {
        errno = e;
        return path_io_error(bad);
    }
    *out = rv_i64(total);
    return ST_OK;
}

/* Der Pfad ohne Trenner am Ende, außer an einer Wurzel; 1, wenn dort einer stand. So ein Pfad nennt
 * ein Verzeichnis. */
static int bare_path(const char* p, Buf* out) {
    int64_t n = (int64_t)strlen(p), end = n;
    while (n > 1 && sys_sep(p[n - 1])) n--;
#ifdef _WIN32
    /* "C:/" ist die Wurzel, "C:" das Arbeitsverzeichnis des Laufwerks */
    if (n < end && p[n - 1] == ':') n++;
#endif
    buf_str(out, "");
    buf_add(out, p, n);
    return n < end;
}

/* Länge des Verzeichnisses vor dem Namen, samt Trenner; 0 bei einem Namen ohne Verzeichnis */
static size_t dir_len(const char* p) {
    size_t n = strlen(p);
    while (n > 0 && !sys_sep(p[n - 1])) n--;
#ifdef _WIN32
    /* "C:name" liegt im Arbeitsverzeichnis des Laufwerks */
    if (n == 0 && is_letter(p[0]) && p[1] == ':') n = 2;
#endif
    return n;
}

/* File::moveFile (R-13.31): Ein Verzeichnis kommt nur auf einen freien Platz, und nichts ersetzt ein
 * Verzeichnis. Dasselbe Verzeichnis in anderer Schreibweise ist ein freier Platz. Windows überginge
 * einen Trenner am Ende und ersetzte mit "datei/" die Datei; gefragt wird deshalb ohne ihn. Auch das
 * System bekommt die Pfade ohne ihn: Bei einem Verzeichnis bedeutet er nichts, und Windows reichte ihn
 * im Namen des Ziels bis an das Dateisystem weiter. */
static int move_file(const char* from, const char* to) {
    Buf a = { 0 }, b = { 0 };
    int from_dir = bare_path(from, &a), to_dir = bare_path(to, &b);
    int x = path_self(a.p), y = path_self(b.p);
    const char* bad = NULL;
    int e = 0;
    if (x == 2 && (from_dir || to_dir)) {
        e = ENOTDIR;
        bad = from_dir ? from : to;
    } else if (x && y && (x == 1 || y == 1) && !same_file(a.p, b.p)) {
        e = y == 1 ? EISDIR : EEXIST;
        bad = to;
    } else if (x && !*to) {
        e = ENOENT;
        bad = to;
    } else if (u_rename(a.p, b.p) != 0) {
        e = errno;
        bad = from;
        /* Fehlt das Verzeichnis des Ziels, meldet das jedes System anders. */
        size_t cut = dir_len(b.p);
        b.p[cut] = 0;
        if (x && cut > 0 && !is_dir(b.p)) {
            e = ENOENT;
            bad = to;
        }
    }
    xfree(a.p);
    xfree(b.p);
    errno = e;
    return bad ? path_io_error(bad) : ST_OK;
}

static int native_file(rv* out, const char* m, RObj* o, rv* args) {
#define NF(x) (!strcmp(m, x))
    if (NF("exists")) {
        *out = rv_bool(!path_fault(rt_s(args[0])) && is_file(rt_s(args[0])->data));
        return ST_OK;
    }
    if (NF("close")) {
        if (o && o->native) fclose((FILE*)o->native);
        if (o) o->native = NULL;
        return ST_OK;
    }
    if (NF("readAllText") || NF("readAllBytes")) {
        if (!o || !o->native) return rt_internal("File without a file");
        const char* p = rt_s(o->slots[0])->data;
        Buf b = { 0 };
        int r = read_whole((FILE*)o->native, &b), e = errno;
        if (r) {
            xfree(b.p);
            errno = e;
            return path_io_error(p);
        }
        if (NF("readAllText")) return text_result(out, &b, p);
        *out = rv_obj(vec_of_bytes(b.p, b.n), F_OWN);
        xfree(b.p);
        return ST_OK;
    }
    int st = path_check(args[0]);
    if (st) return st;
    const char* p = rt_s(args[0])->data;
    FILE* f = NULL;
    if (NF("open")) {
        if (!is_file(p)) {
            Buf msg = { 0 };
            buf_fmt(&msg, "File not found: %s", p);
            return io_error_text(&msg, rt_str_c(p));
        }
        /* R-13.19: Ob sich die Datei zum Lesen öffnen lässt, zeigt sich schon bei open. */
        f = open_file(p, FM_READ);
        if (!f) return path_io_error(p);
        RObj* file = rt_obj_new(rt_cls_file, NULL, 0);
        file->native = f;
        rt_vec_push(file, rt_promote(rv_view(args[0])));
        *out = rv_obj(file, F_OWN);
        return ST_OK;
    }
    if (NF("openReader")) {
        st = file_for(&f, p, FM_READ);
        if (st) return st;
        setvbuf(f, NULL, _IONBF, 0);
        return stream_object(out, "cres.io.FileReader", f, args[0]);
    }
    if (NF("openWriter") || NF("openAppender")) {
        st = file_for(&f, p, NF("openAppender") ? FM_APPEND : FM_WRITE);
        if (st) return st;
        setvbuf(f, NULL, _IOFBF, 65536);
        return stream_object(out, "cres.io.FileWriter", f, args[0]);
    }
    if (NF("writeText") || NF("writeBytes") || NF("appendText")) {
        st = file_for(&f, p, NF("appendText") ? FM_APPEND : FM_WRITE);
        if (st) return st;
        int64_t n;
        Buf tmp = { 0 };
        const char* data = data_arg(args[1], &n, &tmp);
        int r = write_close(f, data, n), e = errno;
        xfree(tmp.p);
        errno = e;
        return r ? path_io_error(p) : ST_OK;
    }
    if (NF("copyFile")) {
        st = path_check(args[1]);
        return st ? st : copy_file(out, p, rt_s(args[1])->data);
    }
    if (NF("moveFile")) {
        st = path_check(args[1]);
        return st ? st : move_file(p, rt_s(args[1])->data);
    }
    if (NF("delete")) return u_remove(p) != 0 ? path_io_error(p) : ST_OK;
    PathInfo info;
    if (NF("modifiedNanos")) {
        if (path_info(p, &info) != 0) return path_io_error(p);
        *out = rv_i64(info.mtime);
        return ST_OK;
    }
    if (NF("size")) {
        int r = path_info(p, &info);
        if (r == 0 && info.type != 0) {
            errno = info.type == 1 ? EISDIR : EINVAL;
            r = -1;
        }
        if (r) return path_io_error(p);
        *out = rv_i64(info.size);
        return ST_OK;
    }
    return rt_internal("File: unknown method");
}

/* Zustand eines FileLines: back hält ab der Stelle at, was readAll gelesen und nicht verbraucht hat;
 * eine Pipe liefert es kein zweites Mal. */
typedef struct {
    FILE* f;
    Buf back;
    int64_t at;
} LineFile;

static void line_file_unread(LineFile* l, Buf b) {
    xfree(l->back.p);
    l->back = b;
    l->at = 0;
}

/* Zeilen einer Datei (R-13.31); der Pfad steht im ersten Fach */
static int native_file_lines(rv* out, const char* m, RObj* o, rv* args) {
    if (NF("open")) {
        int st = path_check(args[0]);
        FILE* f = NULL;
        if (!st) st = file_for(&f, rt_s(args[0])->data, FM_READ);
        if (st) return st;
        RObj* reader = rt_obj_new(rt_cls_text_reader, NULL, 0);
        LineFile* l = (LineFile*)xmalloc(sizeof(LineFile));
        memset(l, 0, sizeof *l);
        l->f = f;
        reader->native = l;
        rt_vec_push(reader, rt_promote(rv_view(args[0])));
        *out = rv_obj(reader, F_OWN);
        return ST_OK;
    }
    LineFile* l = o ? (LineFile*)o->native : NULL;
    if (NF("close")) {
        if (l) {
            fclose(l->f);
            xfree(l->back.p);
            xfree(l);
        }
        if (o) o->native = NULL;
        return ST_OK;
    }
    if (!l) return rt_internal("FileLines without a file");
    FILE* file = l->f;
    const char* path = rt_s(o->slots[0])->data;
    int64_t left = l->back.n - l->at;
    if (NF("readRest")) {
        Buf b = { 0 }, none = { 0 };
        if (left > 0) buf_add(&b, l->back.p + l->at, left);
        line_file_unread(l, none);
        if (read_rest(file, &b)) {
            int e = errno;
            xfree(b.p);
            errno = e;
            return path_io_error(path);
        }
        /* Das Ende bleibt nicht haften: Wächst die Datei, liefert das nächste Lesen die neuen
           Bytes (R-13.128; die glibc merkt sich das Ende sonst). */
        clearerr(file);
        /* R-13.140: readAll verbraucht dann nichts, readLine liefert danach Zeile für Zeile */
        if (!utf8_valid((const unsigned char*)b.p, b.n)) {
            line_file_unread(l, b);
            return rt_throw_std("cres.core.FormatException", "Invalid UTF-8");
        }
        return text_result(out, &b, NULL);
    }
    if (NF("readLine")) {
        Buf line = { 0 };
        int c = 0;
        if (left > 0) {
            const char* p = l->back.p + l->at;
            const char* lf = (const char*)memchr(p, '\n', (size_t)left);
            int64_t n = lf ? lf - p : left;
            buf_add(&line, p, n);
            l->at += lf ? n + 1 : n;
            if (lf) c = '\n';
        }
        /* Ohne die Sperre der C-Bibliothek je Byte: Ein FileLines gehört einem Besitzer, zwei
           Threads lesen nie zugleich aus ihm (M61; mit fgetc kostete eine Zeile das Fünffache). */
        char piece[512];
        int k = 0;
#ifdef _WIN32
        while (c != '\n' && (c = _getc_nolock(file)) != EOF && c != '\n') {
#else
        while (c != '\n' && (c = getc_unlocked(file)) != EOF && c != '\n') {
#endif
            piece[k++] = (char)c;
            if (k == (int)sizeof piece) {
                buf_add(&line, piece, k);
                k = 0;
            }
        }
        if (k) buf_add(&line, piece, k);
        if (c == EOF) {
            if (ferror(file)) {
                int e = errno;
                xfree(line.p);
                errno = e;
                return path_io_error(path);
            }
            /* wie in readRest: das Ende bleibt nicht haften (R-13.128) */
            clearerr(file);
        }
        if (c == EOF && !line.n) { *out = rv_null(); return ST_OK; }
        if (c == '\n' && line.n && line.p[line.n - 1] == '\r') line.n--;
        return text_result(out, &line, NULL);
    }
    return rt_internal("FileLines: unknown method");
}

/* Zustand eines SaveFile: temporäre Datei neben dem Ziel, beim commit umbenannt. Beide Pfade
 * stehen dahinter im selben Block; die Freigabe des Objekts gibt ihn frei. */
typedef struct {
    FILE* f;
    int done;
    char* temp;
    char target[];
} SaveState;

static void save_cancel(SaveState* s) {
    if (s->done) return;
    if (s->f) fclose(s->f);
    s->f = NULL;
    u_remove(s->temp);
    s->done = 1;
}

/* beendet den Schreibvorgang mit dem Fehler in errno */
static int save_fail(SaveState* s) {
    int e = errno;
    save_cancel(s);
    errno = e;
    return path_io_error(s->target);
}

static int save_open(rv* out, rv path) {
    int st = path_check(path);
    if (st) return st;
    const char* target = rt_s(path)->data;
    size_t n = strlen(target), cut = dir_len(target);
    const char* file = target + cut;
    if (!*file || !strcmp(file, ".") || !strcmp(file, "..")) {
        errno = EINVAL;
        return path_io_error(target);
    }
    SaveState* s = (SaveState*)xmalloc(sizeof(SaveState) + n + 1 + cut + 40);
    s->f = NULL;
    s->done = 0;
    memcpy(s->target, target, n + 1);
    s->temp = s->target + n + 1;
    memcpy(s->temp, target, cut);
    uint64_t seed = (uint64_t)mono_nanos() ^ ((uint64_t)(uintptr_t)s << 16);
#ifndef _WIN32
    /* Eine neue Datei bekommt ihre Rechte wie bei File::writeText. Gibt es das Ziel schon, liest den
     * neuen Inhalt bis zum commit nur der Besitzer; dort kommen die Rechte des Ziels hinzu. */
    struct stat old;
    int mode = stat(target, &old) == 0 ? 0600 : 0666;
#endif
    errno = EEXIST;
    for (int attempt = 0; attempt < 128 && !s->f && errno == EEXIST; attempt++) {
        seed = seed * 6364136223846793005ULL + 1442695040888963407ULL;
        snprintf(s->temp + cut, 40, ".cres-save-%016llx.tmp", (unsigned long long)seed);
#ifdef _WIN32
        s->f = open_file(s->temp, FM_NEW);
#else
        s->f = open_mode(s->temp, FM_NEW, mode);
#endif
    }
    if (!s->f) {
        int e = errno;
        xfree(s);
        errno = e;
        return path_io_error(target);
    }
    RObj* f = rt_obj_new(rt_cls_save_file, NULL, 0);
    f->native = s;
    *out = rv_obj(f, F_OWN);
    return ST_OK;
}

static int native_save_file(rv* out, const char* m, RObj* o, rv* args) {
    if (NF("open")) return save_open(out, args[0]);
    SaveState* s = o ? (SaveState*)o->native : NULL;
    if (!s) return rt_internal("SaveFile without a state");
    if (NF("cancel")) { save_cancel(s); return ST_OK; }
    if (s->done) {
        Buf msg = { 0 };
        buf_fmt(&msg, "%s: the save is already finished", s->target);
        return io_error_text(&msg, rt_str_c(s->target));
    }
    if (NF("commit")) {
#ifndef _WIN32
        /* eine vorhandene Datei behält ihre Rechte */
        struct stat st;
        if (stat(s->target, &st) == 0 && fchmod(fileno(s->f), st.st_mode & 0777) != 0) return save_fail(s);
#endif
        FILE* f = s->f;
        s->f = NULL;
        if (write_close(f, "", 0) != 0) return save_fail(s);
        if (path_self(s->target) == 1) {
            errno = EISDIR;
            return save_fail(s);
        }
        if (u_rename(s->temp, s->target) != 0) return save_fail(s);
        s->done = 1;
        return ST_OK;
    }
    if (NF("writeText") || NF("writeBytes")) {
        int64_t n;
        Buf tmp = { 0 };
        const char* data = data_arg(args[0], &n, &tmp);
        int ok = n == 0 || fwrite(data, 1, (size_t)n, s->f) == (size_t)n, e = errno;
        xfree(tmp.p);
        errno = e;
        return ok ? ST_OK : save_fail(s);
    }
    return rt_internal("SaveFile: unknown method");
}

static int sync_sleep(int64_t ns);

/* R-13.20, R-13.96: so oft versuchen es Dir::create und Dir::createNew, wenn jemand den Namen gerade
 * entfernt, und in diesem Abstand, solange er noch gelöscht wird */
#define CLAIM_TRIES 40
#define CLAIM_PAUSE_NS 25000000LL

static int native_dir(rv* out, const char* m, rv* args) {
    RStr* path = rt_s(args[0]);
    if (NF("exists")) {
        *out = rv_bool(!path_fault(path) && is_dir(path->data));
        return ST_OK;
    }
    int st = path_check(args[0]);
    if (st) return st;
    const char* p = path->data;
    if (NF("list") || NF("entries")) {
        DirItems d;
        if (read_dir(p, &d) != 0) return path_io_error(p);
        RObj* v = rt_vec_new(d.n);
        Buf base = { 0 };
        buf_str(&base, "");
#ifdef _WIN32
        buf_slashed(&base, p, path->len);
#else
        buf_add(&base, p, path->len);
#endif
        buf_str(&base, dir_sep(p));
        for (int64_t i = 0; i < d.n; i++) {
            if (NF("list")) {
                rt_vec_push(v, d.v[i].name);
                continue;
            }
            Buf full = { 0 };
            buf_add(&full, base.p, base.n);
            buf_add(&full, rt_s(d.v[i].name)->data, rt_s(d.v[i].name)->len);
            RObj* e = rt_obj_new(rt_cls_dir_entry, NULL, 0);
            e->slots[0] = d.v[i].name;
            e->slots[1] = buf_take(&full);
            e->slots[2] = rv_enum(rt_file_type_def, d.v[i].kind);
            rt_vec_push(v, rv_obj(e, F_OWN));
        }
        xfree(base.p);
        xfree(d.v);
        *out = rv_obj(v, F_OWN);
        return ST_OK;
    }
    /* "" ist der Elternpfad eines Namens ohne Trenner; dort ist nichts anzulegen */
    if (NF("create")) {
        if (!path->len) return ST_OK;
        for (int tries = 1, again;; tries++) {
            if (make_dirs(p, &again) == 0) return ST_OK;
            if (again == AGAIN_NEVER || tries >= CLAIM_TRIES) return path_io_error(p);
            if (again == AGAIN_LATER && (st = sync_sleep(CLAIM_PAUSE_NS)) != ST_OK) return st;
        }
    }
    if (NF("createNew")) {
        /* R-13.96: genau dieses Verzeichnis, exklusiv; false, wenn es dort schon etwas gibt */
        int leaving, made = claim_dir(p, &leaving) == 0, e = errno;
        for (int tries = 1; leaving == 1 && tries < CLAIM_TRIES; tries++) {
            st = sync_sleep(CLAIM_PAUSE_NS);
            if (st) return st;
            made = claim_dir(p, &leaving) == 0;
            e = errno;
        }
        if (!made && (leaving || (e != EEXIST && !path_self(p)))) {
            errno = e;
            return path_io_error(p);
        }
        *out = rv_bool(made);
        return ST_OK;
    }
    if (NF("remove")) {
        /* ein Verweis ist kein Verzeichnis, auch wenn Windows ihn so entfernen könnte */
        int link = path_self(p) == 2;
        if (link) errno = ENOTDIR;
        return link || remove_dir(p) != 0 ? path_io_error(p) : ST_OK;
    }
    if (NF("removeAll")) {
        /* "verweis/" wäre unter POSIX das Ziel des Verweises, und dessen Inhalt bleibt (R-13.45) */
        Buf dir = { 0 };
        bare_path(p, &dir);
        int found = path_self(dir.p) == 1, r = found ? remove_tree(dir.p) : 0, e = errno;
        xfree(dir.p);
        if (!found) {
            Buf msg = { 0 };
            buf_fmt(&msg, "%s: is not a directory", p);
            return io_error_text(&msg, rt_str_c(p));
        }
        errno = e;
        return r != 0 ? path_io_error(p) : ST_OK;
    }
    return rt_internal("Dir: unknown method");
}

static int native_path(rv* out, const char* m, rv* args) {
    RStr* p = rt_s(args[0]);
    Buf b = { 0 };
    if (NF("absolute")) {
        normalize_path(p->data, p->len, &b);
        /* das Arbeitsverzeichnis darin ist vielleicht kein Text */
        *out = sys_text_n(b.p, b.n);
        xfree(b.p);
        return ST_OK;
    }
    if (NF("normalizedText")) {
        LexPath lp;
        lex_path(p->data, p->len, &lp);
        lex_text(&lp, &b);
        xfree(lp.parts);
    } else if (NF("relativeText")) {
        LexPath t, dir;
        lex_path(p->data, p->len, &t);
        lex_path(rt_s(args[1])->data, rt_s(args[1])->len, &dir);
        *out = lex_relative(&t, &dir);
        xfree(t.parts);
        xfree(dir.parts);
        return ST_OK;
    } else if (NF("join")) {
        buf_str(&b, "");
        buf_slashed(&b, p->data, p->len);
        if (b.n && b.p[b.n - 1] != '/') buf_str(&b, "/");
        buf_slashed(&b, rt_s(args[1])->data, rt_s(args[1])->len);
    } else if (NF("parent")) {
        buf_str(&b, "");
        buf_slashed(&b, p->data, path_parent(p->data, p->len));
    } else if (NF("fileName") || NF("extension")) {
        int64_t cut = p->len, dot = -1;
        while (cut > 0 && !is_sep(p->data[cut - 1])) {
            cut--;
            if (dot < 0 && p->data[cut] == '.') dot = cut;
        }
        /* ein Punkt am Anfang des Namens beginnt keine Endung */
        if (NF("extension")) cut = dot > cut ? dot + 1 : p->len;
        buf_add(&b, p->data + cut, p->len - cut);
    } else {
        return rt_internal("Path: unknown method");
    }
    *out = buf_take(&b);
    return ST_OK;
}
#undef NF

int rt_native(rv* out, const char* name, rv self, int n, rv* args, int mut_this, int at_cursor) {
    (void)n;
    (void)mut_this;
    *out = rv_void();
    RObj* o = self.tag == RT_OBJ ? (RObj*)self.v.p : NULL;
#define IS(x) (!strcmp(name, x))
    /* M7: die häufigen Sammlungen und Texthilfen zuerst; ihre Präfixe kommen unter den
       übrigen Namen nicht vor, die Reihenfolge ändert also nichts am Ergebnis */
    if (name[5] == 'c' && !strncmp(name, "cres.collections.", 17)) {
        if (!strncmp(name + 17, "Vectors.", 8)) {
            if (!strcmp(name + 25, "dropSlot")) return rt_vec_drop_slot(out, self, args);
            if (!strcmp(name + 25, "closeGap")) return rt_vec_close_gap(out, self, args);
        }
        if (!o) return rt_internal("collection without an object");
        return native_collection(out, o, name, args, at_cursor);
    }
    /* R-16.6: Auch ein eingebauter Aufruf ist eine Abbruchstelle. cres.sync und cres.native prüfen
     * selbst, weil sie Werte übernehmen, die dann freizugeben sind. */
    if (RT_LD32(&rt_cancel) && name[5] != 's' && strncmp(name, "cres.native.", 12)) {
        int st = rt_cancel_point();
        if (st) return st;
    }
    if (name[5] == 'i' && name[8] != 'C' && !strncmp(name, "cres.io.", 8)) {
        const char* m = name + 8;
        if (!strncmp(m, "FileReader.", 11)) return native_file_reader(out, m + 11, o, args);
        if (!strncmp(m, "FileWriter.", 11)) return native_file_writer(out, m + 11, o, args);
        if (!strncmp(m, "FileLines.", 10)) return native_file_lines(out, m + 10, o, args);
        if (!strncmp(m, "Streams.", 8)) return native_streams(out, m + 8, args);
        if (!strncmp(m, "File.", 5)) return native_file(out, m + 5, o, args);
        if (!strncmp(m, "SaveFile.", 9)) return native_save_file(out, m + 9, o, args);
        if (!strncmp(m, "Dir.", 4)) return native_dir(out, m + 4, args);
        if (!strncmp(m, "Path.", 5)) return native_path(out, m + 5, args);
    }
    if (name[5] == 't' && !strncmp(name, "cres.text.", 10)) {
        if (!strncmp(name + 10, "StringBuilder.", 14)) {
            if (!o) return rt_internal("StringBuilder without an object");
            return native_string_builder(out, o, name + 24, args);
        }
        if (!strncmp(name + 10, "StringView.", 11)) {
            if (!o) return rt_internal("StringView without an object");
            return string_view(out, o, name + 21, args);
        }
    }
    if (name[5] == 'h' && (IS("cres.hash.Sha256.hexText") || IS("cres.hash.Sha256.hex"))) {
        return native_sha256(out, args[0]);
    }
    if (IS("cres.io.Console.write")) {
        Buf b = { 0 };
        text_of(&b, args[0]);
        std_write(0, b.p, b.n);
        /* R-13.21: Console::write ist sofort sichtbar, auch wenn ein anderer Thread auf Eingabe wartet */
        out_flush();
        xfree(b.p);
        return out_check();
    }
    if (IS("cres.io.Console.error")) {
        Buf b = { 0 };
        text_of(&b, args[0]);
        buf_str(&b, "\n");
        std_write(1, b.p, b.n);
        xfree(b.p);
        return ST_OK;
    }
    if (IS("cres.io.Console.readLine")) {
        int mt = in_begin();
        return in_end(mt, console_read_line(out), out);
    }
    if (IS("cres.io.Console.read")) {
        int mt = in_begin();
        return in_end(mt, console_read(out, args[0].v.i), out);
    }
    if (name[5] == 's' && !strncmp(name, "cres.sync.", 10)) return native_sync(out, name + 10, o, args);
    if (name[5] == 'p' && !strncmp(name, "cres.process.", 13) && (strncmp(name + 13, "Process.", 8) || !strcmp(name + 13, "Process.start")))
        return native_child(out, name + 13, o, args);
    if (name[5] == 'n' && !strncmp(name, "cres.net.Sockets.", 17)) return native_net(out, name + 17, args);
    if (name[5] == 't' && !strncmp(name, "cres.tls.TlsSockets.", 20)) return native_tls(out, name + 20, args);
    if (IS("cres.io.Console.input")) return rt_std_new(out, "cres.io.ConsoleReader", 0, NULL);
    if (IS("cres.io.Console.output") || IS("cres.io.Console.errorOutput")) {
        rv a[1];
        a[0] = rv_bool(name[16] == 'e');
        return rt_std_new(out, "cres.io.ConsoleWriter", 1, a);
    }
    /* ---------------------------------------------------------------- Zeit, Mathematik, StringView */
    if (IS("cres.env.ElapsedTimer.monotonicNanos")) { *out = rv_i64(mono_nanos()); return ST_OK; }
    if (IS("cres.time.Clock.monotonicNanos")) { *out = rv_i64(mono_nanos()); return ST_OK; }
    if (IS("cres.time.Clock.systemNanos")) { *out = rv_i64(sys_nanos()); return ST_OK; }
    if (IS("cres.time.Clock.localOffsetSeconds")) { *out = rv_i64(local_offset(args[0].v.i)); return ST_OK; }
    if (IS("cres.math.Math.sqrt")) { *out = rv_f64(sqrt(as_f64(args[0]))); return ST_OK; }
    /* transzendente Funktionen (cres.math, plattformabhängig): die der C-Bibliothek, wie cresc */
    if (!strncmp(name, "cres.math.Math.", 15)) {
        const char* f = name + 15;
        double x = as_f64(args[0]);
        if (!strcmp(f, "pow")) { *out = rv_f64(pow(x, as_f64(args[1]))); return ST_OK; }
        if (!strcmp(f, "exp")) { *out = rv_f64(exp(x)); return ST_OK; }
        if (!strcmp(f, "log")) { *out = rv_f64(log(x)); return ST_OK; }
        if (!strcmp(f, "sin")) { *out = rv_f64(sin(x)); return ST_OK; }
        if (!strcmp(f, "cos")) { *out = rv_f64(cos(x)); return ST_OK; }
        if (!strcmp(f, "tan")) { *out = rv_f64(tan(x)); return ST_OK; }
        if (!strcmp(f, "log10")) { *out = rv_f64(log10(x)); return ST_OK; }
        if (!strcmp(f, "hypot")) { *out = rv_f64(hypot(x, as_f64(args[1]))); return ST_OK; }
        if (!strcmp(f, "atan2")) { *out = rv_f64(atan2(x, as_f64(args[1]))); return ST_OK; }
        if (!strcmp(f, "sinh")) { *out = rv_f64(sinh(x)); return ST_OK; }
        if (!strcmp(f, "cosh")) { *out = rv_f64(cosh(x)); return ST_OK; }
        if (!strcmp(f, "tanh")) { *out = rv_f64(tanh(x)); return ST_OK; }
    }
    if (!strncmp(name, "cres.native.Native.turn", 23)) {
        native_turn(name + 23, args);
        return ST_OK;
    }
    if (IS("cres.native.Native.stopWaits")) {
        RT_ST32(&guest_stop, 1);
        return ST_OK;
    }
    if (IS("cres.native.Native.exit")) {
        fflush(stdout);
        fflush(stderr);
        proc_kill_all();
        _exit((int)args[0].v.i);
    }
    if (IS("cres.native.Native.invoke")) return dyn_invoke(out, args, 0);
    if (IS("cres.native.Native.invokeStoppable")) return dyn_invoke(out, args, 1);
    if (IS("cres.native.Native.describe")) return dyn_from(out, rv_view(args[0]), 0);
    if (IS("cres.native.Native.libOpen")) return dyn_lib_open(out, args);
    if (IS("cres.native.Native.libSymbol")) return dyn_lib_symbol(out, args);
    if (IS("cres.native.Native.callC")) return dyn_call_c(out, args, 0);
    if (IS("cres.native.Native.callCb")) return dyn_call_c(out, args, 1);
    if (IS("cres.native.NativeLibrary.isAvailable")) return native_lib_query(out, args, 0);
    if (IS("cres.native.NativeLibrary.problem")) return native_lib_query(out, args, 1);
    if (IS("cres.native.NativeLibrary.file")) return native_lib_query(out, args, 2);
    if (IS("cres.native.Native.lastError")) { *out = rt_str_c(dyn_last_error ? dyn_last_error : ""); return ST_OK; }
    if (IS("cres.native.Parcel.put")) {
        /* M21: Der Wert liegt im Fach des Felds content, daneben filled; der Besitz geht an das Paket. */
        if (!o || o->len < 2) return rt_internal("Parcel without an object");
        o->slots[0] = args[0];
        o->slots[1] = rv_bool(1);
        return ST_OK;
    }
    if (IS("cres.native.Parcel.open")) {
        if (!o || o->len < 2) return rt_internal("Parcel without an object");
        if (!o->slots[1].v.i) return rt_fatal("NativeError", "The parcel is empty");
        *out = o->slots[0];
        o->slots[0] = rv_i64(0);
        o->slots[1] = rv_bool(0);
        return ST_OK;
    }
    if (IS("cres.native.Native.callDepth")) {
        /* M21: Der Interpreter in crescc braucht je Aufruf des Programms mehrere eigene
         * Aufrufe. Im Releasemodus zählt rt_enter_rel nur; im Debugmodus trägt
         * rt_enter_slow jenseits von RT_MAX_DEPTH keine Namen mehr ein. */
        int64_t d = args[0].v.i;
        if (d < RT_MAX_DEPTH) d = RT_MAX_DEPTH;
        if (d > 2000000000) d = 2000000000;
        rt_max_depth = (int)d;
        if (rt_release && RT_LD32(&rt_depth_limit) != 0) RT_ST32(&rt_depth_limit, rt_max_depth);
        /* M31: die Grenze über die Stapeladresse gibt den ganzen Stapel frei */
        stack_wide = 1;
        rt_slimit = UINTPTR_MAX;
        return ST_OK;
    }
    if (IS("cres.env.Env.executablePath")) {
        Buf b = { 0 };
        executable_path(&b);
        *out = buf_take(&b);
        return ST_OK;
    }
    if (IS("cres.process.Process.run") || IS("cres.process.Process.call")) {
        int run = name[21] == 'r';
        ProcCmd cmd;
        Buf o1 = { 0 }, o2 = { 0 }, err = { 0 };
        int code = 0;
        int r = cmd_make(&cmd, args[0], args[1], args[run ? 3 : 2], &err);
        if (!r) r = process_run(&cmd, run ? rt_s(args[2])->data : "", run ? rt_s(args[2])->len : 0, &code, run ? &o1 : NULL, &o2, &err);
        cmd_free(&cmd);
        if (r == ST_FATAL) {
            xfree(o1.p);
            xfree(o2.p);
            return ST_FATAL;
        }
        if (r) return cmd_throw(&cmd, &err);
        if (!run) {
            *out = rv_i32(code);
            return ST_OK;
        }
        rv a[3];
        a[0] = rv_i32(code);
        a[1] = buf_take(&o1);
        a[2] = buf_take(&o2);
        return rt_std_new(out, "cres.process.ProcessResult", 3, a);
    }
    if (IS("cres.env.Env.get")) {
        RStr* key = rt_s(args[0]);
        *out = rv_null();
        /* so eine Variable gibt es nicht; die C-Bibliothek läse nur bis zum NUL-Zeichen */
        if (memchr(key->data, 0, (size_t)key->len)) return ST_OK;
        /* M36 (R-13.103): unter der Sperre, damit set und unset aus anderen Threads nicht stören */
        mu_lock(&env_mu);
#ifdef _WIN32
        /* M37 (R-13.107): die Breitzeichenfassung, damit Namen und Werte beliebiger Text sind */
        wchar_t* wk = u8w(key->data);
        DWORD need = GetEnvironmentVariableW(wk, NULL, 0);
        if (need > 0) {
            wchar_t* wv = (wchar_t*)xmalloc(sizeof(wchar_t) * (size_t)need);
            wv[0] = 0;
            GetEnvironmentVariableW(wk, wv, need);
            char* u = w2u8(wv);
            *out = sv(u);
            xfree(u);
            xfree(wv);
        }
        xfree(wk);
#else
        const char* v = getenv(key->data);
        if (v) *out = sys_text(v);
#endif
        mu_unlock(&env_mu);
        return ST_OK;
    }
    if (IS("cres.env.Env.set") || IS("cres.env.Env.unset")) {
        RStr* key = rt_s(args[0]);
        int unset = name[13] == 'u';
        if (key->len == 0 || memchr(key->data, '=', (size_t)key->len) || memchr(key->data, 0, (size_t)key->len))
            return rt_throw_std("cres.core.ArgumentException", "Invalid name of an environment variable");
        const char* value = unset ? "" : rt_s(args[1])->data;
        if (!unset && memchr(value, 0, (size_t)rt_s(args[1])->len))
            return rt_throw_std("cres.core.ArgumentException", "Invalid value of an environment variable");
        int r = 0;
        mu_lock(&env_mu);
#ifdef _WIN32
        wchar_t* wk = u8w(key->data);
        wchar_t* wv = u8w(value);
        size_t nk = wcslen(wk), nv = wcslen(wv);
        if (nk > ENV_MAX || nv > ENV_MAX) {
            /* eine Variable mit so einem Namen kann es nicht geben */
            r = !unset;
        } else {
            /* Die C-Laufzeit führt eine eigene Umgebung, die C-Bibliotheken mit getenv lesen. Sie
             * bricht bei ENV_MAX Zeichen ab, statt einen Fehler zu melden, und ein leerer Wert
             * entfernt eine Variable; die Umgebung des Prozesses gilt für Env::get und für Kinder. */
            if (!unset) env_spelling(wk, nk);
            if (nk < ENV_MAX) _wputenv_s(wk, nv < ENV_MAX ? wv : L"");
            if (!SetEnvironmentVariableW(wk, unset ? NULL : wv)) r = !unset;
        }
        xfree(wk);
        xfree(wv);
#else
        r = unset ? unsetenv(key->data) : setenv(key->data, value, 1);
#endif
        mu_unlock(&env_mu);
        if (r) return rt_throw_std("cres.core.ArgumentException", "Could not set the environment variable");
        return ST_OK;
    }
    if (IS("cres.env.Env.varNames")) {
        /* Namen aller Variablen, sortiert (V-13.2) */
        DirItems d;
        memset(&d, 0, sizeof d);
        mu_lock(&env_mu);
#ifdef _WIN32
        /* M37 (R-13.107): die Umgebung des Prozesses in Breitzeichen */
        wchar_t* block = GetEnvironmentStringsW();
        for (wchar_t* e = block; e && *e; e += wcslen(e) + 1) {
            wchar_t* eq = wcschr(e + 1, L'=');
            if (*e == L'=' || !eq) continue;
            *eq = 0;
            char* u = w2u8(e);
            *eq = L'=';
            items_add(&d, sv(u), 0);
            xfree(u);
        }
        if (block) FreeEnvironmentStringsW(block);
#else
        extern char** environ;
        for (char** e = environ; e && *e; e++) {
            const char* eq = strchr(*e, '=');
            if (!eq || eq == *e) continue;
            Buf name = { 0 };
            utf8_lossy(&name, (const unsigned char*)*e, eq - *e);
            items_add(&d, buf_take(&name), 0);
        }
#endif
        mu_unlock(&env_mu);
        if (d.n) qsort(d.v, (size_t)d.n, sizeof(DirItem), cmp_item);
        RObj* v = rt_vec_new(d.n);
        for (int64_t i = 0; i < d.n; i++) rt_vec_push(v, d.v[i].name);
        xfree(d.v);
        *out = rv_obj(v, F_OWN);
        return ST_OK;
    }
    if (IS("cres.env.Env.os")) {
        const REnumDef* d = rt_enums[rt_os_def];
#ifdef _WIN32
        const char* nm = "Windows";
#elif defined(__APPLE__)
        const char* nm = "MacOS";
#else
        const char* nm = "Linux";
#endif
        int idx = 0;
        for (int i = 0; i < d->nvariants; i++)
            if (!strcmp(d->vnames[i], nm)) idx = i;
        *out = rv_enum(rt_os_def, idx);
        return ST_OK;
    }
    if (IS("cres.fmt.Fmt.padLeft") || IS("cres.fmt.Fmt.padRight")) {
        Buf s = { 0 };
        buf_str(&s, "");
        text_of(&s, args[0]);
        int64_t w = argi(args, 1);
        if (w_neg_p(w_of(args[1]))) w = 0;
        int64_t nc = 0;
        for (int64_t i = 0; i < s.n; i++)
            if (((unsigned char)s.p[i] & 0xc0) != 0x80) nc++;
        Buf r = { 0 };
        buf_str(&r, "");
        if (IS("cres.fmt.Fmt.padRight")) buf_add(&r, s.p, s.n);
        buf_fill(&r, ' ', w - nc);
        if (IS("cres.fmt.Fmt.padLeft")) buf_add(&r, s.p, s.n);
        xfree(s.p);
        *out = buf_take(&r);
        return ST_OK;
    }
    if (IS("cres.fmt.Fmt.hex")) {
        char t[32];
        rv a = args[0];
        if (a.tag == RT_U64) snprintf(t, sizeof t, "%llx", (unsigned long long)a.v.u);
        else snprintf(t, sizeof t, "%llx", (unsigned long long)(int64_t)w_of(a).lo);
        *out = sv(t);
        return ST_OK;
    }
    if (IS("cres.fmt.Fmt.fixed")) {
        int64_t d = argi(args, 1);
        if (d < 0) {
            char m[80];
            snprintf(m, sizeof m, "digits must be at least 0: %lld", (long long)d);
            return rt_throw_std("cres.core.ArgumentException", m);
        }
        Buf s = { 0 };
        fixed_text(&s, as_f64(args[0]), d);
        *out = buf_take(&s);
        return ST_OK;
    }
#undef IS
    return rt_fatal("InternalError", "%s is not built in", name);
}

/* ================================================================ Hilfen für den erzeugten Code */


rv rt_temp_str(rv v) {
    if (v.tag == RT_STR) return rt_temp(v);
    return v;
}

int rt_case_int(rv v, uint64_t mag, int neg) {
    if (!rt_is_int_tag(v.tag)) return 0;
    W w = w_from_u(mag);
    if (neg) w = w_negate(w);
    return w_cmp(w_of(v), w) == 0;
}

int rt_variant_is(rv v, int32_t def, int64_t idx) {
    v = rt_open(v);
    if (v.tag == RT_ENUM) return (def < 0 || v.x == def) && v.v.i == idx;
    if (v.tag == RT_ENUMD) {
        RAgg* a = (RAgg*)v.v.p;
        return (def < 0 || a->def == def) && a->idx == idx;
    }
    return 0;
}

rv rt_variant_item(rv v, int i) {
    v = rt_open(v);
    if (v.tag == RT_ENUMD) {
        RAgg* a = (RAgg*)v.v.p;
        if (i < a->n) return rv_view(a->items[i]);
    }
    return rv_null();
}

rv rt_str_char_at(RStr* s, int64_t pos) {
    uint32_t c;
    utf8_dec(s->data, s->len, pos, &c);
    return rv_char(c);
}

int64_t rt_str_char_len(RStr* s, int64_t pos) {
    uint32_t c;
    return utf8_dec(s->data, s->len, pos, &c);
}

int rt_fatal_text(const char* name, rv msg) {
    Buf t = { 0 }, b = { 0 };
    buf_str(&t, "");
    text_of(&t, msg);
    fatal_text(&b, t.p, t.n);
    xfree(t.p);
    return fatal_v(name, b.p);
}

/* M48: one array per distinct list of type arguments, shared by every object and call that
   uses it and never released (before, each new of a generic class and each call of a generic
   method allocated its own array, which nobody freed). The last lists of a thread are found
   without the lock. */
typedef struct TargsNode {
    struct TargsNode* next;
    int n;
    const RTy* a[1];
} TargsNode;

#define TARGS_TAB 256
#define TARGS_LAST 4
static TargsNode* targs_tab[TARGS_TAB];
static RT_TLS const TargsNode* targs_last[TARGS_LAST];
static RT_TLS unsigned targs_turn = 0;

const RTy** rt_targs_copy(const RTy** a, int n) {
    for (int k = 0; k < TARGS_LAST; k++) {
        const TargsNode* c = targs_last[k];
        if (!c || c->n != n) continue;
        int i = 0;
        while (i < n && c->a[i] == a[i]) i++;
        if (i == n) return (const RTy**)c->a;
    }
    uintptr_t h = (uintptr_t)n;
    for (int i = 0; i < n; i++) h = h * 31 + ((uintptr_t)a[i] >> 4);
    TargsNode** head = &targs_tab[h % TARGS_TAB];
    if (rt_mt) mu_lock(&tab_mu);
    TargsNode* p = *head;
    for (; p; p = p->next) {
        if (p->n != n) continue;
        int i = 0;
        while (i < n && p->a[i] == a[i]) i++;
        if (i == n) break;
    }
    if (!p) {
        p = (TargsNode*)xmalloc(sizeof(TargsNode) + sizeof(RTy*) * (size_t)n);
        p->n = n;
        for (int i = 0; i < n; i++) p->a[i] = a[i];
        p->a[n] = NULL;
        p->next = *head;
        *head = p;
    }
    if (rt_mt) mu_unlock(&tab_mu);
    targs_last[targs_turn++ % TARGS_LAST] = p;
    return (const RTy**)p->a;
}

const RTy* rt_targ(rv self, int32_t cls, int idx) {
    if (self.tag != RT_OBJ || idx < 0) return NULL;
    RObj* o = (RObj*)self.v.p;
    if (!o->cls) return NULL;
    if (o->cls->id == cls) return idx < o->ntargs ? o->targs[idx] : NULL;
    if (o->cls->tmap) return o->cls->tmap(o->targs, o->ntargs, cls, idx);
    return NULL;
}

int rt_new_param(rv* out, const RTy* t) {
    if (!t || t->kind != RTK_NAMED || !rt_classes[t->def])
        return rt_internal("new T(): T is not known at run time");
    const RClass* c = rt_classes[t->def];
    RObj* o = rt_obj_new(c, t->args, t->n);
    int st = c->dflt(o, NULL);
    if (st) {
        rt_obj_fail(o);
        return st;
    }
    *out = rv_obj(o, F_OWN);
    return ST_OK;
}

static RT_TLS const RTy** pending_mtargs = NULL;

void rt_set_mtargs(const RTy** t) { pending_mtargs = t; }

const RTy** rt_take_mtargs(void) {
    const RTy** t = pending_mtargs;
    pending_mtargs = NULL;
    return t;
}

int rt_no_method(rv* ret, rv self, rv* args) {
    (void)ret;
    (void)self;
    (void)args;
    return rt_internal("the class is not iterable");
}

RT_TLS const RTy* rt_cmp_ty = NULL;

/* ================================================================ Start */

typedef struct MainArgs {
    int argc;
    char** argv;
    int (*body)(rv*, rv);
    int exit;
} MainArgs;

static void print_trace(RTrace t) {
    if (rt_release || t.n == 0) return;
    Buf b = { 0 };
    for (int i = 0; i < t.n; i++) {
        buf_str(&b, "    at ");
        buf_str(&b, t.labels[i]);
        buf_str(&b, "\n");
    }
    std_write(1, b.p, b.n);
    xfree(b.p);
}

/* Meldung und Stapel eines Programmfehlers. Liest niemand mehr, was das Programm schreibt, endet es
 * ohne Meldung (R-13.21), wenn nicht beim Aufräumen noch etwas dazukam. */
static void put_fatal(const char* name, const char* msg, const char* more, RTrace t) {
    if (name && msg && !strcmp(name, "OutputError") && !strcmp(msg, out_closed) && !(more && *more)) return;
    put_fatal_line(name, msg, more);
    print_trace(t);
}

/* ================================================================ Threads (Kapitel 16)
 *
 * cres.sync: Thread, Task, Scope, ThreadPool und Kanäle. Jeder Cres-Thread läuft auf einem Thread
 * des Betriebssystems; die Threads laufen wirklich nebeneinander. Ein Thread des
 * Betriebssystems, dessen Cres-Thread geendet hat, wartet auf den nächsten (R-16.23): zuerst auf
 * eine wartende Aufgabe seines Pools oder Bereichs, sonst in sync_ready. Das Register der
 * Threads, Gruppen (Bereiche und Pools) und Kanäle schützt eine Sperre (sync_mu); gewartet wird
 * an einer Bedingung (sync_cv), die jede Änderung weckt. Die Objekte Thread, Task, Scope,
 * ThreadPool, Sender und Receiver tragen in ihrem Feld id die Nummer des Eintrags.
 *
 * Verklemmung (R-16.19): sync_gen zählt die Änderungen; sync_waiting zählt die Threads, die
 * beim jetzigen Stand ihre Bedingung geprüft haben und warten. Warten so alle laufenden
 * Threads, kann keiner mehr etwas ändern. Wartende Aufgaben eines vollen Pools oder Bereichs
 * zählen nicht als laufend (R-16.29): Sie laufen erst an, wenn eine laufende endet.
 *
 * Abbruch (R-16.6): Der erste Programmfehler setzt rt_cancel. Jeder andere Thread prüft das an
 * seinen Abbruchstellen (rt_cancel_point) und wird dort abgewickelt; wer wartet, prüft es vor
 * seiner Bedingung, denn die Abwicklung des fehlerhaften Threads macht sie oft wahr. In
 * Destruktoren und finally-Blöcken (rt_shield) liegt keine Abbruchstelle. Ein Thread, der in einer
 * Eingabe, einer Pipe oder C-Code steckt (external), lässt sich nicht abbrechen: Können nur noch
 * solche Threads weitermachen, gelten sie nach SYNC_GRACE_MS als beendet (sync_abandon) und halten
 * bei der Rückkehr an. Der letzte Thread, der endet, beendet das Programm (sync_watch), auch wenn
 * main selbst feststeckt. Ein zweiter Fehler beim Abwickeln (R-9.14) hält nur seinen Thread an.
 */
#define SYNC_GRACE_MS 200

int rt_mt = 0;
volatile int rt_cancel = 0;
int rt_depth_limit = RT_MAX_DEPTH;
/* erlaubte Tiefe; größer als RT_MAX_DEPTH nur nach Native::callDepth (M21) */
int rt_max_depth = RT_MAX_DEPTH;

typedef struct SyncThread {
    int64_t id;
    int done, joined;
    int external;       /* steckt in einem Aufruf, den nichts unterbricht (sync_input) */
    int halted;         /* gilt als beendet, ohne abgewickelt zu sein; sein Eintrag bleibt */
    int st;             /* ST_OK, ST_THROW oder ST_FATAL */
    rv result;          /* Ergebnis oder Exception */
    RTrace trace;
    RFun* body;
    rv input;
    int has_input;
    struct SyncGroup* group;    /* Pool oder Bereich, zu dem der Thread gehört */
    struct SyncThread* qnext;   /* in der Warteschlange seiner Gruppe oder in sync_ready */
    struct SyncThread* next;
} SyncThread;

typedef struct SyncChan {
    int64_t id;
    rv* q;              /* Ring mit room Plätzen: wächst bis zur Kapazität cap */
    int64_t head, n, room, cap, senders;
    int receiver;
    struct SyncChan* next;
} SyncChan;

/* Bereich (R-16.11) oder Pool (R-16.24) */
typedef struct SyncGroup {
    int64_t id;
    int64_t* ids;       /* Bereich: Threads in Startreihenfolge (R-16.13); Pool: mit start angenommene Aufgaben */
    int n, cap;
    int64_t limit;      /* höchstens so viele laufen gleichzeitig; 0 ohne Grenze */
    int64_t running;
    int64_t unfinished; /* angenommen und noch nicht beendet */
    int released;       /* in einer eigenen Aufgabe freigegeben: entfernen, wenn alle enden */
    SyncThread* qhead;  /* wartende Aufgaben (R-16.29) */
    SyncThread* qtail;
    struct SyncGroup* next;
} SyncGroup;

static int sync_launch(SyncThread* t);
static void sync_free_group(SyncGroup* g);
static int sync_wait_timed(int64_t end, int* expired);
static int sync_sleep(int64_t ns);
static int64_t sync_deadline(int64_t nanos);

static RtMutex sync_mu = RT_MUTEX_INIT;
static RtCond sync_cv = RT_COND_INIT;
/* Threads nach Nummer (Streuspeicher mit Ketten über next) */
static SyncThread** sync_tab = NULL;
static int64_t sync_tab_cap = 0;
static int64_t sync_tab_n = 0;
static SyncChan* sync_chans = NULL;
static SyncGroup* sync_groups = NULL;
static RtCond sync_work_cv = RT_COND_INIT;
static SyncThread* sync_ready = NULL;   /* Threads für untätige Threads des Betriebssystems */
static SyncThread* sync_ready_tail = NULL;
static int64_t sync_idle = 0;           /* untätige Threads des Betriebssystems ohne Auftrag */
static int64_t sync_next = 1;
static int64_t sync_alive = 1;      /* laufende Threads einschließlich main */
static int64_t sync_gen = 0;
static int64_t sync_waiting = 0;
static int64_t sync_external = 0;   /* Threads, die in Eingabe oder C-Code stecken */
static int sync_watching = 0;       /* ein Thread des Betriebssystems achtet auf das Programmende */
static RtCond sync_sleep_cv = RT_COND_INIT;     /* Thread::sleep: geweckt nur vom Abbruch */
static RtCond sync_park_cv = RT_COND_INIT;      /* angehaltene Threads: nie geweckt */
static SyncThread sync_main;        /* main; steht nicht im Register */
static RT_TLS int64_t sync_tid = 0;
static int64_t sync_self_id(void) { return sync_tid; }
static RT_TLS SyncThread* sync_self = NULL;     /* NULL in main */
static RT_TLS int ext_depth = 0;    /* verschachtelte sync_input(1) */
static RT_TLS int ext_counted = 0;  /* ... davon zählt das äußerste in sync_external */

/* der erste Programmfehler (R-16.6) */
static int ff_set = 0;
static int64_t ff_tid = 0;
static const char* ff_name = NULL;
static char* ff_msg = NULL;
static RTrace ff_trace;

/* mit gehaltener Sperre: Es hat sich etwas geändert, worauf ein Thread warten kann. */
static void sync_bump(void) {
    sync_gen++;
    sync_waiting = 0;
    cv_all(&sync_cv);
}

/* mit gehaltener Sperre: Ende des Programms mit der Meldung des ersten Programmfehlers (R-16.6).
 * Die Sperre bleibt, damit kein Thread mehr weiterläuft, der jetzt aus C zurückkehrt. */
static void sync_exit(void) {
    out_flush();
    put_fatal(ff_name, ff_msg, NULL, ff_trace);
    fflush(stderr);
    proc_kill_all();
    _exit(2);
}

/* mit gehaltener Sperre: Dieser Thread des Betriebssystems tut nichts mehr. */
static void sync_park(void) {
    for (;;) cv_wait(&sync_park_cv, &sync_mu, -1);
}

/* mit gehaltener Sperre, nachdem ein Cres-Thread bei gesetztem rt_cancel geendet hat; kehrt nicht
 * zurück. Beendet das Programm, sobald kein Thread mehr abgewickelt wird. Wer dann noch in
 * Eingabe oder C-Code steckt, hat SYNC_GRACE_MS Zeit, um zurückzukehren und aufzuräumen. */
static void sync_watch(void) {
    if (sync_watching) sync_park();
    sync_watching = 1;
    int64_t since = -1;
    for (;;) {
        int64_t ms = -1;
        if (sync_alive == 0) sync_exit();
        if (sync_alive <= sync_external) {
            int64_t now = now_ms();
            if (since < 0) since = now;
            ms = since + SYNC_GRACE_MS - now;
            if (ms <= 0) sync_exit();
        } else {
            since = -1;
        }
        cv_wait(&sync_cv, &sync_mu, ms);
    }
}

/* mit gehaltener Sperre: t hat geendet oder hält für immer an. Liefert die wartende Aufgabe seiner
 * Gruppe, die jetzt anläuft (R-16.25, R-16.28), oder NULL. */
static SyncThread* sync_finish(SyncThread* t) {
    SyncGroup* g = t->group;
    SyncThread* next = NULL;
    t->done = 1;
    sync_alive--;
    if (t->external) {
        t->external = 0;
        sync_external--;
    }
    if (g) {
        g->unfinished--;
        g->running--;
        if (g->qhead) {
            next = g->qhead;
            g->qhead = next->qnext;
            if (!g->qhead) g->qtail = NULL;
            next->qnext = NULL;
            g->running++;
            sync_alive++;
        } else if (g->released && g->unfinished == 0) {
            sync_free_group(g);
        }
    }
    sync_bump();
    return next;
}

/* mit gehaltener Sperre, die dabei kurz frei ist: t hält für immer an, ohne weiter abgewickelt zu
 * werden. Sein Platz in der Gruppe geht an die nächste Aufgabe. */
static void sync_stop(SyncThread* t) {
    t->halted = 1;
    t->st = ST_FATAL;
    SyncThread* next = sync_finish(t);
    while (next) {
        mu_unlock(&sync_mu);
        int ok = sync_launch(next);
        mu_lock(&sync_mu);
        if (ok) break;
        next->st = ST_FATAL;
        next = sync_finish(next);
    }
}

/* mit gehaltener Sperre: Nur noch Threads, die in Eingabe oder C-Code stecken, könnten
 * weitermachen. Sie gelten ab jetzt als beendet, damit sich die übrigen abwickeln können (R-16.6). */
static void sync_abandon(void) {
    for (;;) {
        SyncThread* t = sync_main.external ? &sync_main : NULL;
        for (int64_t i = 0; i < sync_tab_cap && !t; i++)
            for (t = sync_tab[i]; t && !t->external; t = t->next) {}
        if (!t) return;
        sync_stop(t);
    }
}

/* R-9.14: Ein zweiter Programmfehler beim Aufräumen, oder eine Exception verlässt dabei einen
 * Destruktor oder finally-Block. Das Programm endet sofort; mit Threads endet nur die Abwicklung
 * dieses Threads, die anderen räumen weiter auf (R-16.6). */
static void abort_now(void) {
    if (rt_mt) {
        mu_lock(&sync_mu);
        sync_stop(sync_self ? sync_self : &sync_main);
        sync_watch();
    }
    out_flush();
    put_fatal(fatal_name, fatal_msg, NULL, fatal_trace);
    fflush(stderr);
    proc_kill_all();
    _exit(2);
}

/* R-16.6: Ist der erste Programmfehler eines Programms mit Threads festgehalten? Dann werden
 * weitere beim Abwickeln nicht gemeldet. */
static int sync_fatal_reported(void) {
    /* ohne die Sperre: fatal_v kann unter sync_mu gerufen werden */
    return RT_LD32(&ff_set);
}

static void sync_first_fatal(const char* name, const char* msg, RTrace trace) {
    mu_lock(&sync_mu);
    if (!ff_set) {
        RT_ST32(&ff_set, 1);
        ff_tid = sync_tid;
        ff_name = name;
        size_t n = strlen(msg);
        ff_msg = (char*)malloc(n + 1);
        if (ff_msg) memcpy(ff_msg, msg, n + 1);
        ff_trace = trace;
    }
    RT_ST32(&rt_depth_limit, 0);
    RT_ST32(&rt_cancel, 1);
    cv_all(&sync_sleep_cv);
    sync_bump();
    mu_unlock(&sync_mu);
}

/* Dieser Thread wird abgewickelt wie bei einem eigenen Programmfehler (R-16.6). */
static int cancel_now(void) {
    if (fatal_pending) return ST_FATAL;
    fatal_pending = 1;
    fatal_name = "Cancelled";
    fatal_msg = (char*)xmalloc(1);
    fatal_msg[0] = 0;
    fatal_trace.n = 0;
    fatal_trace.labels = NULL;
    return ST_FATAL;
}

/* Abbruchstelle (R-16.6): nach einem Programmfehler in einem anderen Thread ST_FATAL, außer in
 * Destruktoren und finally-Blöcken und in einem Thread, der schon abgewickelt wird. */
int rt_cancel_point(void) {
    if (guest_call == 2 && RT_LD32(&guest_stop) && !fatal_pending) return cancel_now();
    if (!RT_LD32(&rt_cancel) || fatal_pending || rt_shield) return ST_OK;
    return cancel_now();
}

/* Die Freigabe eines Handles ist eine Abbruchstelle, läuft aber in seinem Destruktor. */
static void cancel_after_release(void) {
    if (RT_LD32(&rt_cancel) && !fatal_pending) cancel_due = 1;
}

/* Um einen Aufruf, den nichts unterbricht (Eingabe, Pipe, C-Code). Aufräumcode zählt nicht als
 * festhängend: Auf ihn wartet das Programmende immer. In einem Rückruf aus C ist der Thread wieder
 * in Cres; scheitert der Rückruf, steckt der Thread in C, bis der Aufruf zurückkehrt. */
static void sync_input(int entering) {
    if (entering) {
        if (ext_depth++ > 0 || (fatal_pending && !native_cb_failed) || rt_shield) return;
    } else {
        if (--ext_depth > 0 || !ext_counted) return;
    }
    ext_counted = entering;
    SyncThread* t = sync_self ? sync_self : &sync_main;
    mu_lock(&sync_mu);
    if (t->halted) sync_park();
    t->external = entering;
    sync_external += entering ? 1 : -1;
    if (RT_LD32(&rt_cancel)) sync_bump();
    mu_unlock(&sync_mu);
}

/* mit gehaltener Sperre: wartet auf eine Änderung; eine Abbruchstelle. ST_FATAL auch, wenn alle
 * Threads warten (R-16.19). Wer nicht abgebrochen werden kann, wartet weiter; steckt dabei der
 * Rest in Eingabe oder C-Code, wartet er auf ihn höchstens SYNC_GRACE_MS. */
static int sync_wait_change(void) {
    int st = rt_cancel_point();
    if (st) return st;
    int64_t g = sync_gen, since = -1;
    sync_waiting++;
    for (;;) {
        int64_t stuck = RT_LD32(&rt_cancel) ? sync_external : 0, ms = -1;
        if (sync_waiting + stuck < sync_alive) {
            since = -1;
        } else if (stuck) {
            int64_t now = now_ms();
            if (since < 0) since = now;
            ms = since + SYNC_GRACE_MS - now;
            if (ms <= 0) {
                sync_abandon();
                return ST_OK;
            }
        } else {
            sync_waiting--;
            mu_unlock(&sync_mu);
            st = rt_fatal("ThreadError", "Deadlock: every thread is waiting for another one");
            /* welcher Thread die Verklemmung bemerkt, ist Zufall: ohne Stacktrace */
            fatal_trace.n = 0;
            mu_lock(&sync_mu);
            if (ff_tid == sync_tid) ff_trace.n = 0;
            return st;
        }
        cv_wait(&sync_cv, &sync_mu, ms);
        if (sync_gen != g) return ST_OK;    /* sync_bump hat sync_waiting zurückgesetzt */
    }
}

static SyncThread* sync_find_thread(int64_t id) {
    if (!sync_tab) return NULL;
    for (SyncThread* t = sync_tab[id & (sync_tab_cap - 1)]; t; t = t->next)
        if (t->id == id) return t;
    return NULL;
}

/* mit gehaltener Sperre */
static void sync_insert_thread(SyncThread* t) {
    if (sync_tab_n * 2 >= sync_tab_cap) {
        int64_t cap = sync_tab_cap ? sync_tab_cap * 2 : 64;
        SyncThread** tab = (SyncThread**)calloc((size_t)cap, sizeof(SyncThread*));
        if (!tab) mem_oom();
        for (int64_t i = 0; i < sync_tab_cap; i++) {
            SyncThread* x = sync_tab[i];
            while (x) {
                SyncThread* nx = x->next;
                x->next = tab[x->id & (cap - 1)];
                tab[x->id & (cap - 1)] = x;
                x = nx;
            }
        }
        free(sync_tab);
        sync_tab = tab;
        sync_tab_cap = cap;
    }
    SyncThread** b = &sync_tab[t->id & (sync_tab_cap - 1)];
    t->next = *b;
    *b = t;
    sync_tab_n++;
}

static void sync_remove_thread(SyncThread* t) {
    for (SyncThread** p = &sync_tab[t->id & (sync_tab_cap - 1)]; *p; p = &(*p)->next) {
        if (*p == t) {
            *p = t->next;
            sync_tab_n--;
            break;
        }
    }
    xfree(t->trace.labels);     /* M52: eine Spur, die niemand übernommen hat */
    t->trace.labels = NULL;
    if (!t->halted) free(t);    /* ein angehaltener Thread prüft seinen Eintrag noch */
}

static SyncChan* sync_find_chan(int64_t id) {
    for (SyncChan* c = sync_chans; c; c = c->next)
        if (c->id == id) return c;
    return NULL;
}

static void sync_remove_chan(SyncChan* c) {
    for (SyncChan** p = &sync_chans; *p; p = &(*p)->next) {
        if (*p == c) {
            *p = c->next;
            break;
        }
    }
    free(c->q);
    free(c);
}

static SyncGroup* sync_find_group(int64_t id) {
    for (SyncGroup* s = sync_groups; s; s = s->next)
        if (s->id == id) return s;
    return NULL;
}

/* mit gehaltener Sperre */
static int64_t sync_new_group(int64_t limit) {
    SyncGroup* g = (SyncGroup*)calloc(1, sizeof(SyncGroup));
    if (!g) mem_oom();
    g->id = sync_next++;
    g->limit = limit;
    g->next = sync_groups;
    sync_groups = g;
    return g->id;
}

/* mit gehaltener Sperre */
static void sync_free_group(SyncGroup* g) {
    for (SyncGroup** p = &sync_groups; *p; p = &(*p)->next) {
        if (*p == g) {
            *p = g->next;
            break;
        }
    }
    free(g->ids);
    free(g);
}

/* mit gehaltener Sperre */
static void sync_group_add(SyncGroup* g, int64_t tid) {
    if (g->n == g->cap) {
        g->cap = g->cap ? g->cap * 2 : 8;
        g->ids = (int64_t*)realloc(g->ids, sizeof(int64_t) * (size_t)g->cap);
        if (!g->ids) mem_oom();
    }
    g->ids[g->n++] = tid;
}

/* Der threadlokale Zustand vor jedem Cres-Thread, auch auf einem wiederverwendeten Thread des
 * Betriebssystems. */
static void sync_reset_tls(SyncThread* t) {
    sync_tid = t->id;
    sync_self = t;
    rt_exc = rv_null();
    rt_shield = 0;
    cancel_due = 0;
    ext_depth = 0;
    ext_counted = 0;
    fatal_pending = 0;
    fatal_name = NULL;
    fatal_msg = NULL;
    fatal_trace.n = 0;
    fatal_trace.labels = NULL;
    rt_fdepth = 0;
    depth_over = 0;
    rt_slimit = UINTPTR_MAX;
    pending_mtargs = NULL;
}

/* Vor dem Start des ersten Threads. Startet ihn ein Destruktor nach einem Programmfehler, gilt der
 * Fehler von jetzt an wie einer in einem Programm mit Threads. */
static void sync_first_thread(void) {
    rt_mt = 1;
    if (fatal_pending) sync_first_fatal(fatal_name, fatal_msg, fatal_trace);
}

/* Führt den Cres-Thread t aus und liefert den nächsten für diesen Thread des Betriebssystems:
 * eine wartende Aufgabe derselben Gruppe oder NULL. */
static SyncThread* sync_run(SyncThread* t) {
    sync_reset_tls(t);
    rv ret = rv_void();
    rv args[1];
    args[0] = t->input;
    /* R-16.6: Wer nach dem Programmfehler erst anläuft, führt seinen Rumpf nicht mehr aus */
    int st = rt_cancel_point();
    if (st) rt_drop(t->input);
    else st = t->body->fn(&ret, t->body, args);
    if (st == ST_RET) st = ST_OK;
    rv exc = rv_null();
    RTrace trace;
    trace.n = 0;
    trace.labels = NULL;
    if (st == ST_THROW) {
        exc = rt_take_exc();
        trace = rt_trace_take();
    }
    int d = rt_drop(rv_fun(t->body, F_OWN));
    if (d == ST_FATAL) {
        if (st == ST_OK) rt_drop(ret);
        if (st == ST_THROW) rt_drop(exc);
        st = ST_FATAL;
    }
    out_flush();
    mu_lock(&sync_mu);
    t->st = st;
    t->result = st == ST_OK ? ret : (st == ST_THROW ? exc : rv_void());
    t->trace = trace;
    SyncThread* next = sync_finish(t);
    if (!next && RT_LD32(&rt_cancel) && !sync_watching) sync_watch();
    mu_unlock(&sync_mu);
    return next;
}

/* Ein Thread des Betriebssystems führt Cres-Threads nacheinander aus (R-16.23); dazwischen
 * wartet er untätig, bis sync_start ihm einen gibt. Er endet nie: Das Programmende beendet ihn. */
static void sync_worker(SyncThread* t) {
    for (;;) {
        SyncThread* next = sync_run(t);
        if (next) {
            t = next;
            continue;
        }
        mu_lock(&sync_mu);
        sync_idle++;
        while (!sync_ready) cv_wait(&sync_work_cv, &sync_mu, -1);
        t = sync_ready;
        sync_ready = t->qnext;
        if (!sync_ready) sync_ready_tail = NULL;
        t->qnext = NULL;
        mu_unlock(&sync_mu);
    }
}

#ifdef _WIN32
static DWORD WINAPI sync_entry(LPVOID p) {
    sync_worker((SyncThread*)p);
    return 0;
}
#else
static void* sync_entry(void* p) {
    sync_worker((SyncThread*)p);
    return NULL;
}
#endif

/* t läuft auf einem untätigen oder einem neuen Thread des Betriebssystems; 0, wenn es keinen gibt */
static int sync_launch(SyncThread* t) {
    mu_lock(&sync_mu);
    if (sync_idle > 0) {
        sync_idle--;
        if (sync_ready_tail) sync_ready_tail->qnext = t;
        else sync_ready = t;
        sync_ready_tail = t;
        cv_all(&sync_work_cv);
        mu_unlock(&sync_mu);
        return 1;
    }
    mu_unlock(&sync_mu);
    /* Nach Native::callDepth (M21) ist der Stapel so gross wie der des Hauptthreads */
    size_t stack = (size_t)1 << (stack_wide ? 31 : 30);
#ifdef _WIN32
    HANDLE h = CreateThread(NULL, (SIZE_T)stack, sync_entry, t, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL);
    if (h) CloseHandle(h);
    return h != NULL;
#else
    pthread_attr_t a;
    pthread_attr_init(&a);
    pthread_attr_setstacksize(&a, stack);
    pthread_t th;
    int ok = pthread_create(&th, &a, sync_entry, t) == 0;
    pthread_attr_destroy(&a);
    if (ok) pthread_detach(th);
    return ok;
#endif
}

/* Nimmt einen Thread an, der body ausführt (R-16.2); er übernimmt body und input. Gehört er zu
 * einer vollen Gruppe, wartet er dort (R-16.25, R-16.28); sonst läuft er auf einem untätigen
 * oder einem neuen Thread des Betriebssystems. */
static int sync_start(int64_t* id, RFun* body, rv input, int has_input, int64_t gid) {
    /* M52: nur das erste Mal schreiben, also bevor es einen zweiten Thread gibt; andere Threads
     * lesen rt_mt ohne Sperre (ThreadSanitizer meldete das wiederholte Schreiben als Rennen) */
    if (!rt_mt) sync_first_thread();
    SyncThread* t = (SyncThread*)calloc(1, sizeof(SyncThread));
    if (!t) mem_oom();
    t->body = body;
    t->input = input;
    t->has_input = has_input;
    t->result = rv_void();
    mu_lock(&sync_mu);
    t->id = sync_next++;
    sync_insert_thread(t);
    *id = t->id;
    SyncGroup* g = gid ? sync_find_group(gid) : NULL;
    t->group = g;
    if (g) {
        g->unfinished++;
        if (g->limit > 0 && g->running >= g->limit) {
            if (g->qtail) g->qtail->qnext = t;
            else g->qhead = t;
            g->qtail = t;
            mu_unlock(&sync_mu);
            return ST_OK;
        }
        g->running++;
    }
    sync_alive++;
    mu_unlock(&sync_mu);
    if (!sync_launch(t)) {
        mu_lock(&sync_mu);
        if (g) {
            g->unfinished--;
            g->running--;
        }
        sync_remove_thread(t);
        sync_alive--;
        mu_unlock(&sync_mu);
        rt_drop(rv_fun(body, F_OWN));
        if (has_input) rt_drop(input);
        return rt_fatal("ThreadError", "The thread cannot be started");
    }
    return ST_OK;
}

/* Handle der Klasse full (Thread, Mutex, Child, …) für den Eintrag id. Sein Konstruktor ist ein
 * Aufruf und damit eine Abbruchstelle (R-16.6); er kann auch an der Aufruftiefe scheitern. Was
 * zu id gehört, gibt dann ein Handle ohne Konstruktor über seinen Destruktor frei, wie es der
 * Aufrufer beim Abwickeln mit dem fertigen Handle täte. */
static int sync_object(rv* out, const char* full, int64_t id) {
    int st = rt_std_new(out, full, 0, NULL);
    if (st) {
        const RClass* c = cls_named(full);
        *out = rv_void();
        if (!c) return st;
        RObj* o = rt_obj_new(c, NULL, 0);
        o->slots[0] = rn_box(id, RT_I64);
        /* Platz für die Aufrufe des Destruktors, wenn die Tiefe erschöpft ist */
        int depth = rt_fdepth;
        rt_fdepth = depth > 16 ? depth - 16 : 0;
        st = rt_combine(st, rt_drop(rv_obj(o, F_OWN)));
        rt_fdepth = depth;
        return st;
    }
    RObj* o = (RObj*)out->v.p;
    o->slots[0] = rn_box(id, RT_I64);
    return ST_OK;
}

static int sync_done(SyncThread* t) {
    return !t || t->done;
}

/* task: Task.join; ohne Ergebnis endet auch ein Destruktor oder finally-Block hier (R-16.6) */
static int sync_join(rv* out, int64_t id, int task) {
    mu_lock(&sync_mu);
    SyncThread* t = sync_find_thread(id);
    if (!t || t->joined) {
        mu_unlock(&sync_mu);
        return rt_fatal("ThreadError", "The thread has already been joined");
    }
    if (id == sync_tid) {
        mu_unlock(&sync_mu);
        return rt_fatal("ThreadError", "A thread cannot join itself");
    }
    for (;;) {
        int w = rt_cancel_point();
        if (!w && t->done) break;
        if (!w) w = sync_wait_change();
        if (w) {
            mu_unlock(&sync_mu);
            return w;
        }
    }
    t->joined = 1;
    int st = t->st;
    rv r = t->result;
    RTrace trace = t->trace;
    t->trace.labels = NULL;
    t->trace.n = 0;
    t->result = rv_void();
    mu_unlock(&sync_mu);
    if (st == ST_OK) {
        rt_trace_free(trace);
        *out = r;
        return ST_OK;
    }
    if (st == ST_THROW) {
        /* R-16.5: dieselbe Exception, mit dem Stacktrace des beendeten Threads */
        rt_exc = r;
        rt_trace_put(trace);
        return ST_THROW;
    }
    rt_trace_free(trace);
    *out = rv_void();
    /* Hierher kommt nur, wer nicht abgebrochen wird. Ein Ergebnis gibt es nicht. */
    return task ? rt_fatal("ThreadError", "The thread ended with a program error, there is no result") : ST_OK;
}

/* Thread- oder Task-Handle freigeben (R-16.4); gewartet wird auch beim Abbruch */
static int sync_release(int64_t id) {
    mu_lock(&sync_mu);
    SyncThread* t = sync_find_thread(id);
    if (!t) {
        mu_unlock(&sync_mu);
        return ST_OK;
    }
    int st = ST_OK;
    if (!t->joined) {
        if (id == sync_tid) {
            t->joined = 1;
            mu_unlock(&sync_mu);
            return rt_fatal("ThreadError", "A thread cannot wait for itself");
        }
        while (!sync_done(t)) {
            int w = sync_wait_change();
            if (w && !st) st = w;
        }
        int ts = t->st;
        rv r = t->result;
        t->result = rv_void();
        sync_remove_thread(t);
        mu_unlock(&sync_mu);
        cancel_after_release();
        if (ts == ST_OK) return rt_combine(st, rt_drop(r));
        if (ts == ST_THROW) {
            if (fatal_pending || cancel_due) return rt_combine(st, rt_drop(r));
            rv msg;
            rt_describe(&msg, r);
            const char* name = (r.tag == RT_OBJ && ((RObj*)r.v.p)->cls) ? ((RObj*)r.v.p)->cls->name : "";
            st = rt_fatal("ThreadError", "A thread ended with an exception that nobody retrieved with join: %s: %s", name, rt_s(msg)->data);
            rt_drop(msg);
            rt_drop(r);
        }
        return st;
    }
    if (t->done) sync_remove_thread(t);
    mu_unlock(&sync_mu);
    return ST_OK;
}

/* Thread::scope (R-16.11, R-16.13) und mit Grenze (R-16.28) */
static int sync_scope(rv* out, rv body, int64_t limit) {
    mu_lock(&sync_mu);
    int64_t gid = sync_new_group(limit);
    SyncGroup* sc = sync_find_group(gid);
    mu_unlock(&sync_mu);
    rv so = rv_void();
    int st = sync_object(&so, "cres.sync.Scope", gid);
    rv ret = rv_void();
    if (st == ST_OK) {
        rv args[1];
        args[0] = rv_view(so);
        st = rt_call_value(&ret, body, args);
        if (st == ST_RET) st = ST_OK;
    }
    /* Die Exception des Rumpfs wartet hier: Destruktoren verworfener Exceptions dürfen selbst werfen. */
    rv thrown = rv_null();
    RTrace thrown_trace;
    thrown_trace.n = 0;
    thrown_trace.labels = NULL;
    if (st == ST_THROW) {
        thrown = rt_take_exc();
        thrown_trace = rt_trace_take();
    }
    /* Alle Threads des Bereichs enden vor seinem Ende; ein Fehler beim Warten (Abbruch,
     * Verklemmung) wickelt diesen Thread ab, gewartet wird trotzdem. Endete ein Thread des
     * Bereichs mit einem Programmfehler, bricht er auch diesen ab (R-16.6). */
    int failed = ST_OK;
    mu_lock(&sync_mu);
    for (int i = 0; i < sc->n; i++) {
        SyncThread* t = sync_find_thread(sc->ids[i]);
        while (!sync_done(t)) {
            if (sync_wait_change()) failed = ST_FATAL;
        }
    }
    if (rt_cancel_point()) failed = ST_FATAL;
    rv first = rv_null();
    RTrace first_trace;
    first_trace.n = 0;
    first_trace.labels = NULL;
    int have = 0;
    rv* rest = (rv*)calloc((size_t)sc->n + 1, sizeof(rv));
    if (!rest) mem_oom();
    int nrest = 0;
    for (int i = 0; i < sc->n; i++) {
        SyncThread* t = sync_find_thread(sc->ids[i]);
        if (!t) continue;
        if (t->st == ST_THROW && !have && st == ST_OK && !failed) {
            first = t->result;
            first_trace = t->trace;
            t->trace.labels = NULL;
            t->trace.n = 0;
            have = 1;
        } else if (t->st != ST_FATAL && rest) {
            rest[nrest++] = t->result;
        }
        sync_remove_thread(t);
    }
    sync_free_group(sc);
    mu_unlock(&sync_mu);
    /* R-16.13: Die anderen Exceptions werden freigegeben; ein Programmfehler dabei geht vor. */
    int d = failed;
    for (int i = 0; i < nrest; i++) d = rt_combine(d, rt_drop(rest[i]));
    free(rest);
    if (so.tag == RT_OBJ) d = rt_combine(d, rt_drop(so));
    *out = rv_void();
    if (st == ST_THROW) {
        first = thrown;
        first_trace = thrown_trace;
        have = 1;
    }
    if (st == ST_FATAL || d == ST_FATAL) {
        if (have) rt_drop(first);
        rt_trace_free(first_trace);
        return ST_FATAL;
    }
    if (have) {
        rt_exc = first;
        rt_trace_put(first_trace);
        return ST_THROW;
    }
    return d;
}

/* mit gehaltener Sperre, die danach frei ist: die Exceptions der beendeten Aufgaben, die mit start
 * angenommen wurden (R-16.26, R-16.27). Die erste wird erneut geworfen, beim Freigeben des Pools
 * gemeldet, die anderen werden freigegeben. */
static int sync_pool_results(SyncGroup* g, int releasing) {
    rv first = rv_null();
    RTrace first_trace;
    first_trace.n = 0;
    first_trace.labels = NULL;
    int have = 0;
    rv* rest = (rv*)calloc((size_t)g->n + 1, sizeof(rv));
    if (!rest) mem_oom();
    int nrest = 0, kept = 0;
    for (int i = 0; i < g->n; i++) {
        SyncThread* t = sync_find_thread(g->ids[i]);
        if (t && !t->done) {
            g->ids[kept++] = g->ids[i];
            continue;
        }
        if (!t) continue;
        if (t->st == ST_THROW && !have) {
            first = t->result;
            first_trace = t->trace;
            t->trace.labels = NULL;
            t->trace.n = 0;
            have = 1;
        } else if (t->st != ST_FATAL) {
            rest[nrest++] = t->result;
        }
        sync_remove_thread(t);
    }
    g->n = kept;
    if (releasing) sync_free_group(g);
    mu_unlock(&sync_mu);
    int st = ST_OK;
    for (int i = 0; i < nrest; i++) st = rt_combine(st, rt_drop(rest[i]));
    free(rest);
    if (!have) return st;
    if (st == ST_FATAL || (releasing && (fatal_pending || cancel_due))) {
        rt_trace_free(first_trace);
        return rt_combine(st, rt_drop(first));
    }
    if (!releasing) {
        rt_exc = first;
        rt_trace_put(first_trace);
        return ST_THROW;
    }
    rt_trace_free(first_trace);
    rv msg;
    rt_describe(&msg, first);
    const char* name = (first.tag == RT_OBJ && ((RObj*)first.v.p)->cls) ? ((RObj*)first.v.p)->cls->name : "";
    st = rt_fatal("ThreadError", "A task of a pool ended with an exception that nobody retrieved with wait: %s: %s", name, rt_s(msg)->data);
    rt_drop(msg);
    rt_drop(first);
    return st;
}

/* ThreadPool.wait und die Freigabe eines Pools (R-16.26, R-16.27) */
static int sync_pool_wait(int64_t gid, int releasing) {
    mu_lock(&sync_mu);
    SyncGroup* g = sync_find_group(gid);
    if (!g) {
        mu_unlock(&sync_mu);
        return ST_OK;
    }
    if (sync_self && sync_self->group == g) {
        if (releasing) g->released = 1;
        mu_unlock(&sync_mu);
        if (releasing) return rt_fatal("ThreadError", "A task of a pool cannot release its own pool");
        return rt_fatal("ThreadError", "A task of a pool cannot wait for its own pool");
    }
    int failed = ST_OK;
    for (;;) {
        int w = rt_cancel_point();
        if (!w && g->unfinished == 0) break;
        if (!w) w = sync_wait_change();
        if (!w) continue;
        if (!releasing) {
            mu_unlock(&sync_mu);
            return w;
        }
        failed = w;
    }
    if (releasing) cancel_after_release();
    return rt_combine(failed, sync_pool_results(g, releasing));
}

/* R-16.30: Prozessoren, auf denen der Prozess laufen darf (seine Affinität) */
static int64_t sync_cores(void) {
#ifdef _WIN32
    int64_t n = 0;
    DWORD_PTR pm = 0, sm = 0;
    if (GetProcessAffinityMask(GetCurrentProcess(), &pm, &sm) && pm) {
        for (DWORD_PTR m = pm; m; m &= m - 1) n++;
    } else {
        /* über mehrere Prozessorgruppen: die Maske ist dann 0 */
        n = (int64_t)GetActiveProcessorCount(ALL_PROCESSOR_GROUPS);
    }
#else
    int64_t n = 0;
#if defined(__linux__)
    cpu_set_t cs;
    CPU_ZERO(&cs);
    if (sched_getaffinity(0, sizeof(cs), &cs) == 0) n = (int64_t)CPU_COUNT(&cs);
#endif
    if (n < 1) n = (int64_t)sysconf(_SC_NPROCESSORS_ONLN);
#endif
    return n < 1 ? 1 : n;
}

static void sync_chan_put(SyncChan* c, rv value) {
    if (c->n == c->room) {
        int64_t room = c->room ? c->room * 2 : 8;
        if (room > c->cap) room = c->cap;
        rv* q = (rv*)malloc(sizeof(rv) * (size_t)room);
        if (!q) mem_oom();
        for (int64_t i = 0; i < c->n; i++) q[i] = c->q[(c->head + i) % c->room];
        free(c->q);
        c->q = q;
        c->head = 0;
        c->room = room;
    }
    c->q[(c->head + c->n) % c->room] = value;
    c->n++;
}

static int sync_send(rv* out, int64_t id, rv value) {
    mu_lock(&sync_mu);
    for (;;) {
        int st = rt_cancel_point();
        if (!st) {
            SyncChan* c = sync_find_chan(id);
            if (!c || !c->receiver) break;
            if (c->n < c->cap) {
                sync_chan_put(c, value);
                sync_bump();
                mu_unlock(&sync_mu);
                *out = rv_bool(1);
                return ST_OK;
            }
            st = sync_wait_change();
        }
        if (st) {
            mu_unlock(&sync_mu);
            rt_drop(value);
            return st;
        }
    }
    mu_unlock(&sync_mu);
    /* R-16.15: Der Empfänger ist freigegeben. */
    int st = rt_drop(value);
    *out = rv_bool(0);
    return st;
}

/* receive, tryReceive und receiveWithin (R-16.16, R-16.33); end: Ende der Zeitgrenze, mit
 * timed == 0 ohne; mit timed < 0 wird nicht gewartet */
static int sync_receive(rv* out, int64_t id, int timed, int64_t end) {
    mu_lock(&sync_mu);
    for (;;) {
        int st = rt_cancel_point();
        if (!st) {
            SyncChan* c = sync_find_chan(id);
            if (!c) break;
            if (c->n > 0) {
                *out = c->q[c->head];
                c->head = (c->head + 1) % c->room;
                c->n--;
                sync_bump();
                mu_unlock(&sync_mu);
                return ST_OK;
            }
            if (c->senders == 0 || timed < 0) break;
            int expired = 0;
            st = timed ? sync_wait_timed(end, &expired) : sync_wait_change();
            if (expired) break;
        }
        if (st) {
            mu_unlock(&sync_mu);
            return st;
        }
    }
    mu_unlock(&sync_mu);
    *out = rv_null();
    return ST_OK;
}

static int native_sync(rv* out, const char* name, RObj* o, rv* args) {
    int64_t id = (o && o->len > 0) ? o->slots[0].v.i : 0;
#define SY(x) (!strcmp(name, x))
    if (SY("Thread.spawn") || SY("Thread.spawnTask") || SY("Thread.spawnWith") || SY("Thread.spawnWithTask")) {
        int with = name[12] == 'W';
        int task = name[strlen(name) - 1] == 'k';
        rv f = args[with];
        if (f.tag != RT_FUNC) return rt_internal("thread without a body");
        int64_t tid;
        int st = sync_start(&tid, (RFun*)f.v.p, with ? args[0] : rv_void(), with, 0);
        if (st) return st;
        return sync_object(out, task ? "cres.sync.Task" : "cres.sync.Thread", tid);
    }
    if (SY("Thread.scope")) return sync_scope(out, args[0], 0);
    if (SY("Thread.scopeLimit")) {
        int64_t limit = args[0].v.i;
        if (limit < 1) return rt_fatal("ThreadError", "The limit of a scope must be at least 1, got %lld", (long long)limit);
        return sync_scope(out, args[1], limit);
    }
    if (SY("Thread.cores")) {
        *out = rn_box(sync_cores(), RT_I64);
        return ST_OK;
    }
    if (SY("ThreadPool.open")) {
        int64_t n = args[0].v.i;
        if (n < 1) return rt_fatal("ThreadError", "A pool needs at least 1 worker thread, got %lld", (long long)n);
        mu_lock(&sync_mu);
        int64_t gid = sync_new_group(n);
        mu_unlock(&sync_mu);
        return sync_object(out, "cres.sync.ThreadPool", gid);
    }
    if (SY("ThreadPool.start") || SY("ThreadPool.submit")) {
        rv f = args[0];
        if (f.tag != RT_FUNC) return rt_internal("task without a body");
        mu_lock(&sync_mu);
        int known = sync_find_group(id) != NULL;
        mu_unlock(&sync_mu);
        if (!known) return rt_internal("pool is missing");
        int64_t tid;
        int st = sync_start(&tid, (RFun*)f.v.p, rv_void(), 0, id);
        if (st) return st;
        if (name[11] == 's' && name[12] == 'u') return sync_object(out, "cres.sync.Task", tid);
        mu_lock(&sync_mu);
        SyncGroup* g = sync_find_group(id);
        if (g) sync_group_add(g, tid);
        mu_unlock(&sync_mu);
        return ST_OK;
    }
    if (SY("ThreadPool.wait")) return sync_pool_wait(id, 0);
    if (SY("ThreadPool.release")) return sync_pool_wait(id, 1);
    if (SY("Thread.sleep")) {
        int64_t ms = args[0].v.i;
        return sync_sleep(ms > INT64_MAX / 1000000 ? INT64_MAX : ms * 1000000);
    }
    if (SY("Thread.join") || SY("Task.join")) return sync_join(out, id, name[1] == 'a');
    if (SY("Thread.release") || SY("Task.release")) return sync_release(id);
    if (SY("Scope.spawn")) {
        rv f = args[0];
        if (f.tag != RT_FUNC) return rt_internal("thread without a body");
        RFun* body = (RFun*)f.v.p;
        if (!rt_mt) sync_first_thread();
        RT_RC_INC(&body->rc);      /* der Thread hält einen eigenen Verweis auf den Rumpf */
        int64_t tid;
        int st = sync_start(&tid, body, rv_void(), 0, id);
        if (st) return st;
        mu_lock(&sync_mu);
        SyncGroup* sc = sync_find_group(id);
        if (sc) sync_group_add(sc, tid);
        mu_unlock(&sync_mu);
        return ST_OK;
    }
    if (SY("Channel.open")) {
        int64_t cap = args[0].v.i;
        if (cap < 1) return rt_fatal("ThreadError", "The capacity of a channel must be at least 1, got %lld", (long long)cap);
        SyncChan* c = (SyncChan*)calloc(1, sizeof(SyncChan));
        if (!c) mem_oom();
        c->cap = cap;
        c->senders = 1;
        mu_lock(&sync_mu);
        c->id = sync_next++;
        c->next = sync_chans;
        sync_chans = c;
        int64_t cid = c->id;
        mu_unlock(&sync_mu);
        rv ends[2];
        int st = sync_object(&ends[0], "cres.sync.Sender", cid);
        if (st) return st;
        mu_lock(&sync_mu);
        c->receiver = 1;
        mu_unlock(&sync_mu);
        st = sync_object(&ends[1], "cres.sync.Receiver", cid);
        if (st) return rt_combine(st, rt_drop(ends[0]));
        *out = rt_tuple(2, ends);
        return ST_OK;
    }
    if (SY("Sender.send")) return sync_send(out, id, args[0]);
    if (SY("Sender.clone")) {
        mu_lock(&sync_mu);
        SyncChan* c = sync_find_chan(id);
        if (c) c->senders++;
        mu_unlock(&sync_mu);
        return sync_object(out, "cres.sync.Sender", id);
    }
    if (SY("Sender.close")) {
        mu_lock(&sync_mu);
        SyncChan* c = sync_find_chan(id);
        if (c) {
            if (c->senders > 0) c->senders--;
            if (c->senders == 0 && !c->receiver) sync_remove_chan(c);
            sync_bump();
        }
        mu_unlock(&sync_mu);
        return ST_OK;
    }
    if (SY("Receiver.receive")) return sync_receive(out, id, 0, 0);
    if (SY("Receiver.close")) {
        rv* left = NULL;
        int64_t n = 0;
        mu_lock(&sync_mu);
        SyncChan* c = sync_find_chan(id);
        if (c) {
            c->receiver = 0;
            n = c->n;
            left = (rv*)calloc((size_t)n + 1, sizeof(rv));
            if (!left) mem_oom();
            for (int64_t i = 0; i < n; i++) left[i] = c->q[(c->head + i) % c->room];
            c->n = 0;
            if (c->senders == 0) sync_remove_chan(c);
            sync_bump();
        }
        mu_unlock(&sync_mu);
        /* Werte, die niemand mehr empfängt, werden freigegeben. */
        int st = ST_OK;
        for (int64_t i = 0; i < n; i++) st = rt_combine(st, rt_drop(left[i]));
        free(left);
        return st;
    }
#undef SY
    return native_sync_more(out, name, id, args);
}

/* ---------------------------------------------------------------- Zeitgrenzen und Auswahl (R-16.31 bis R-16.37)
 *
 * Warten mit Zeitgrenze zählt bei R-16.19 nicht als Warten (V-16.19): Es wartet an sync_cv mit
 * Zeitgrenze, ohne sync_waiting zu erhöhen. Select merkt sich die Nummern der Kanäle (V-16.20).
 */

typedef struct SyncSel {
    int64_t id;
    int64_t* ch;
    int64_t n, cap, start;      /* start: dort beginnt die nächste Suche (V-16.21) */
    struct SyncSel* next;
} SyncSel;

static SyncSel* sync_sels = NULL;

/* Ende einer Zeitgrenze auf der monotonen Uhr */
static int64_t sync_deadline(int64_t nanos) {
    int64_t now = mono_nanos();
    if (nanos < 0) nanos = 0;
    return nanos > INT64_MAX - now ? INT64_MAX : now + nanos;
}

/* mit gehaltener Sperre: wartet höchstens bis end auf eine Änderung; *expired nach Ablauf.
 * Eine Abbruchstelle (R-16.6), aber kein Warten im Sinne von R-16.19. */
static int sync_wait_timed(int64_t end, int* expired) {
    int st = rt_cancel_point();
    if (st) return st;
    int64_t rest = end - mono_nanos();
    if (rest <= 0) {
        *expired = 1;
        return ST_OK;
    }
    cv_wait(&sync_cv, &sync_mu, rest / 1000000 + 1);
    return ST_OK;
}

/* Thread::sleep. Das System nimmt nur Zeiten bis zu einer Grenze an (Windows 49 Tage): warten in
 * Stücken von höchstens einem Tag, bis das Ende erreicht ist. */
#define SLEEP_STEP_NS 86400000000000LL
static int sync_sleep(int64_t ns) {
    int64_t end = sync_deadline(ns);
    for (;;) {
        int st = rt_cancel_point();
        if (st) return st;
        int64_t rest = end - mono_nanos();
        if (rest <= 0) return ST_OK;
        if (rest > SLEEP_STEP_NS) rest = SLEEP_STEP_NS;
        int64_t ms = rest / 1000000 + (rest % 1000000 != 0);
        if (rt_mt) {
            mu_lock(&sync_mu);
            /* unter der Sperre geprüft: Danach weckt der Abbruch diesen Thread */
            if (!RT_LD32(&rt_cancel) || fatal_pending || rt_shield) cv_wait(&sync_sleep_cv, &sync_mu, ms);
            mu_unlock(&sync_mu);
        } else {
#ifdef _WIN32
            Sleep((DWORD)ms);
#else
            struct timespec ts;
            ts.tv_sec = (time_t)(rest / 1000000000LL);
            ts.tv_nsec = (long)(rest % 1000000000LL);
            nanosleep(&ts, NULL);
#endif
        }
    }
}

/* Thread.waitWithin und Task.waitWithin (R-16.34) */
static int sync_wait_thread_timed(rv* out, int64_t id, int64_t nanos) {
    mu_lock(&sync_mu);
    SyncThread* t = sync_find_thread(id);
    if (!t || t->joined) {
        mu_unlock(&sync_mu);
        return rt_fatal("ThreadError", "The thread has already been joined");
    }
    if (id == sync_tid) {
        mu_unlock(&sync_mu);
        return rt_fatal("ThreadError", "A thread cannot wait for itself");
    }
    int64_t end = sync_deadline(nanos);
    int expired = 0;
    for (;;) {
        int st = rt_cancel_point();
        if (!st && (t->done || expired)) break;
        if (!st) st = sync_wait_timed(end, &expired);
        if (st) {
            mu_unlock(&sync_mu);
            return st;
        }
    }
    *out = rv_bool(t->done);
    mu_unlock(&sync_mu);
    return ST_OK;
}

/* ThreadPool.waitWithin (R-16.35): bei true wie wait() */
static int sync_pool_wait_timed(rv* out, int64_t gid, int64_t nanos) {
    mu_lock(&sync_mu);
    SyncGroup* g = sync_find_group(gid);
    if (g && sync_self && sync_self->group == g) {
        mu_unlock(&sync_mu);
        return rt_fatal("ThreadError", "A task of a pool cannot wait for its own pool");
    }
    int64_t end = sync_deadline(nanos);
    int expired = 0;
    for (;;) {
        int st = rt_cancel_point();
        if (!st && (!g || g->unfinished == 0 || expired)) break;
        if (!st) st = sync_wait_timed(end, &expired);
        if (st) {
            mu_unlock(&sync_mu);
            return st;
        }
        g = sync_find_group(gid);
    }
    int idle = !g || g->unfinished == 0;
    *out = rv_bool(idle);
    if (!g || !idle) {
        mu_unlock(&sync_mu);
        return ST_OK;
    }
    return sync_pool_results(g, 0);
}

static SyncSel* sync_find_sel(int64_t id) {
    for (SyncSel* s = sync_sels; s; s = s->next)
        if (s->id == id) return s;
    return NULL;
}

/* bereit: ein Wert liegt an oder der Kanal ist geschlossen; ohne Empfänger nie (R-16.37) */
static int sync_chan_ready(int64_t cid) {
    SyncChan* c = sync_find_chan(cid);
    return c && c->receiver && (c->n > 0 || c->senders == 0);
}

static int64_t sync_sel_ready(SyncSel* s) {
    for (int64_t k = 0; k < s->n; k++) {
        int64_t i = (s->start + k) % s->n;
        if (sync_chan_ready(s->ch[i])) return i;
    }
    return -1;
}

/* Select.wait (nanos < 0, zählt als Warten) und Select.waitWithin; -1 nach Ablauf */
static int sync_select_wait(rv* out, int64_t sid, int64_t nanos) {
    mu_lock(&sync_mu);
    SyncSel* s = sync_find_sel(sid);
    if (!s) {
        mu_unlock(&sync_mu);
        return rt_internal("Select is missing");
    }
    if (nanos < 0 && s->n == 0) {
        mu_unlock(&sync_mu);
        return rt_fatal("ThreadError", "Select.wait() without a registered channel would wait forever");
    }
    int64_t end = sync_deadline(nanos);
    for (;;) {
        int expired = 0;
        int st = rt_cancel_point();
        if (!st) {
            int64_t i = sync_sel_ready(s);
            if (i >= 0) {
                s->start = (i + 1) % s->n;
                mu_unlock(&sync_mu);
                *out = rv_i64(i);
                return ST_OK;
            }
            st = nanos < 0 ? sync_wait_change() : sync_wait_timed(end, &expired);
        }
        if (st) {
            mu_unlock(&sync_mu);
            return st;
        }
        if (expired) {
            mu_unlock(&sync_mu);
            *out = rv_i64(-1);
            return ST_OK;
        }
    }
}

static int native_sync_more(rv* out, const char* name, int64_t id, rv* args) {
#define SY(x) (!strcmp(name, x))
    if (SY("Thread.sleepNanos")) return sync_sleep(args[0].v.i);
    if (SY("Thread.waitNanos") || SY("Task.waitNanos")) return sync_wait_thread_timed(out, id, args[0].v.i);
    if (SY("ThreadPool.waitNanos")) return sync_pool_wait_timed(out, id, args[0].v.i);
    if (SY("Receiver.tryReceive")) return sync_receive(out, id, -1, 0);
    if (SY("Receiver.receiveNanos")) return sync_receive(out, id, 1, sync_deadline(args[0].v.i));
    if (SY("Receiver.isClosed")) {
        mu_lock(&sync_mu);
        SyncChan* c = sync_find_chan(id);
        *out = rv_bool(!c || (c->n == 0 && c->senders == 0));
        mu_unlock(&sync_mu);
        return ST_OK;
    }
    if (SY("Select.open")) {
        SyncSel* s = (SyncSel*)calloc(1, sizeof(SyncSel));
        if (!s) mem_oom();
        mu_lock(&sync_mu);
        s->id = sync_next++;
        s->next = sync_sels;
        sync_sels = s;
        int64_t sid = s->id;
        mu_unlock(&sync_mu);
        return sync_object(out, "cres.sync.Select", sid);
    }
    if (SY("Select.add")) {
        RObj* r = args[0].tag == RT_OBJ ? (RObj*)args[0].v.p : NULL;
        int64_t cid = (r && r->len > 0) ? r->slots[0].v.i : 0;
        mu_lock(&sync_mu);
        SyncSel* s = sync_find_sel(id);
        if (!s) {
            mu_unlock(&sync_mu);
            return rt_internal("Select is missing");
        }
        if (s->n == s->cap) {
            int64_t cap = s->cap ? s->cap * 2 : 4;
            int64_t* ch = (int64_t*)realloc(s->ch, sizeof(int64_t) * (size_t)cap);
            if (!ch) mem_oom();
            s->ch = ch;
            s->cap = cap;
        }
        s->ch[s->n] = cid;
        *out = rv_i64(s->n);
        s->n++;
        mu_unlock(&sync_mu);
        return ST_OK;
    }
    if (SY("Select.waitNanos")) return sync_select_wait(out, id, args[0].v.i);
    if (SY("Select.release")) {
        mu_lock(&sync_mu);
        for (SyncSel** p = &sync_sels; *p; p = &(*p)->next) {
            if ((*p)->id == id) {
                SyncSel* s = *p;
                *p = s->next;
                free(s->ch);
                free(s);
                break;
            }
        }
        mu_unlock(&sync_mu);
        return ST_OK;
    }
#undef SY
    return rt_internal("cres.sync");
}

/* ================================================================ Sperren und atomare Werte (R-16.38 bis R-16.45)
 *
 * Eine Sperre ist ein Eintrag SyncLock, auf den alle Handles verweisen; das Feld id des Handles
 * trägt den Zeiger. Ihr Zustand (Besitzer, Leser, Version, Wartende) steht unter sync_mu, und
 * gewartet wird wie bei Kanälen an sync_cv: So zählt das Warten auf eine Sperre bei R-16.19.
 * Freigeben weckt nur, wenn jemand auf diese Sperre wartet. Den Zustand selbst benutzt nur der
 * Thread, der die Sperre hält; sync_mu ordnet die Speicherzugriffe der Threads. Atomare Werte
 * sind ein Wort mit den atomaren Operationen des Prozessors (sequenziell konsistent, V-16.28).
 * CGen ruft diese Funktionen direkt auf, ohne den Namen über rt_native zu suchen.
 */

#if defined(_MSC_VER)
#define RT_ALOAD(p) _InterlockedOr64((volatile __int64*)(p), 0)
#define RT_AXCHG(p, v) _InterlockedExchange64((volatile __int64*)(p), (v))
#define RT_ACAS(p, e, v) _InterlockedCompareExchange64((volatile __int64*)(p), (v), (e))
#else
#define RT_ALOAD(p) __atomic_load_n((p), __ATOMIC_SEQ_CST)
#define RT_AXCHG(p, v) __atomic_exchange_n((p), (v), __ATOMIC_SEQ_CST)
static inline int64_t rt_acas(volatile int64_t* p, int64_t e, int64_t v) {
    __atomic_compare_exchange_n(p, &e, v, 0, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST);
    return e;
}
#define RT_ACAS(p, e, v) rt_acas((p), (e), (v))
#endif

typedef struct SyncLock {
    rv state;
    int64_t handles;            /* lebende Handles; das letzte gibt den Zustand frei */
    volatile int64_t holder;    /* Thread, der zum Schreiben hält; -1 ohne (atomar) */
    int64_t* readers;           /* Threads, die zum Lesen halten (RwLock) */
    int64_t nreaders, capreaders;
    volatile int64_t version;   /* beendete Rümpfe; darauf wartet lockWhen (V-16.25; atomar) */
    int64_t writers_waiting;    /* wartende Schreiber: Neue Leser warten dann auch (R-16.42) */
    volatile int64_t waiters;   /* Threads, die auf diese Sperre warten (atomar) */
    int rw;                     /* RwLock: kein schneller Weg, weil es Leser gibt */
} SyncLock;

typedef struct SyncAtom {
    volatile int64_t v;
    volatile int64_t handles;
} SyncAtom;

static SyncLock* lock_of(rv self) {
    RObj* o = (RObj*)self.v.p;
    return (SyncLock*)(intptr_t)o->slots[0].v.i;
}

static SyncAtom* atom_of(rv self) {
    RObj* o = (RObj*)self.v.p;
    return (SyncAtom*)(intptr_t)o->slots[0].v.i;
}

static int lock_new(rv* ret, rv state, const char* full) {
    SyncLock* l = (SyncLock*)calloc(1, sizeof(SyncLock));
    if (!l) mem_oom();
    l->state = state;
    l->handles = 1;
    l->holder = -1;
    l->rw = full[10] == 'R';
    return sync_object(ret, full, (int64_t)(intptr_t)l);
}

static int lock_clone(rv* ret, rv self, const char* full) {
    SyncLock* l = lock_of(self);
    mu_lock(&sync_mu);
    l->handles++;
    mu_unlock(&sync_mu);
    return sync_object(ret, full, (int64_t)(intptr_t)l);
}

/* Handle freigeben; das letzte gibt den Zustand frei, in diesem Thread (R-16.39, R-16.22) */
static int lock_close(rv* ret, rv self) {
    *ret = rv_void();
    SyncLock* l = lock_of(self);
    if (!l) return ST_OK;
    ((RObj*)self.v.p)->slots[0].v.i = 0;
    mu_lock(&sync_mu);
    int last = --l->handles == 0;
    mu_unlock(&sync_mu);
    if (!last) return ST_OK;
    rv s = l->state;
    free(l->readers);
    free(l);
    return rt_drop(s);
}

static int lock_reading(SyncLock* l, int64_t tid) {
    for (int64_t i = 0; i < l->nreaders; i++)
        if (l->readers[i] == tid) return 1;
    return 0;
}

static void lock_yield(void) {
#ifdef _WIN32
    for (int i = 0; i < 40; i++) YieldProcessor();
#elif defined(__x86_64__) || defined(__i386__)
    for (int i = 0; i < 40; i++) __builtin_ia32_pause();
#elif defined(__aarch64__)
    for (int i = 0; i < 40; i++) __asm__ __volatile__("yield");
#else
    sched_yield();
#endif
}

/* mit gehaltener Sperre: R-16.43. holder atomar gelesen (M52): Der schnelle Weg in lock_acquire
 * und lock_release ändert ihn ohne sync_mu. */
static int lock_reentry(SyncLock* l) {
    if (RT_ALOAD(&l->holder) == sync_tid || lock_reading(l, sync_tid)) {
        mu_unlock(&sync_mu);
        return rt_fatal("ThreadError", "A thread requested a lock that it already holds");
    }
    return ST_OK;
}

/* mit gehaltener Sperre: auf eine Änderung warten; mit timed höchstens bis end */
static int lock_wait(int timed, int64_t end, int* expired) {
    return timed ? sync_wait_timed(end, expired) : sync_wait_change();
}

/* mit gehaltener Sperre: nimmt die Sperre zum Schreiben, wenn sie frei ist. Ein Mutex wird
 * auch ohne sync_mu genommen (schneller Weg), deshalb über compareSet. */
static int lock_take(SyncLock* l) {
    return l->nreaders == 0 && RT_ALOAD(&l->holder) < 0 && RT_ACAS(&l->holder, -1, sync_tid) == -1;
}

/* zum Schreiben anfordern (R-16.40, R-16.42); *got = 0 nach Ablauf von nanos */
static int lock_acquire(SyncLock* l, int timed, int64_t nanos, int* got) {
    *got = 1;
    if (!l->rw) {
        /* schneller Weg ohne Wettbewerb: Den eigenen Eintrag in holder setzt nur dieser
         * Thread, deshalb ist die Prüfung auf erneutes Anfordern auch ohne sync_mu richtig. */
        int64_t h = RT_ALOAD(&l->holder);
        if (h == sync_tid) return rt_fatal("ThreadError", "A thread requested a lock that it already holds");
        if (h < 0 && RT_ACAS(&l->holder, -1, sync_tid) == -1) return ST_OK;
    }
    mu_lock(&sync_mu);
    int st = lock_reentry(l);
    if (st) return st;
    /* Ein kurzer Rumpf eines anderen Threads ist meist gleich vorbei: einige Male die
     * Rechenzeit abgeben, bevor der Thread schläft. Schlafen und Wecken an sync_cv weckt alle
     * Wartenden und kostet unter Wettbewerb ein Vielfaches. */
    for (int spin = 0; spin < 256 && !lock_take(l); spin++) {
        if (RT_LD32(&rt_cancel)) break;
        mu_unlock(&sync_mu);
        lock_yield();
        mu_lock(&sync_mu);
    }
    if (RT_ALOAD(&l->holder) == sync_tid) {
        st = rt_cancel_point();
        if (st) {
            (void)RT_AXCHG(&l->holder, -1);
            if (RT_ALOAD(&l->waiters) > 0) sync_bump();
            *got = 0;
        }
        mu_unlock(&sync_mu);
        return st;
    }
    int64_t end = timed ? sync_deadline(nanos) : 0;
    int expired = 0;
    l->writers_waiting++;
    (void)RT_AINC(&l->waiters);
    /* Wer ohne sync_mu freigibt, liest waiters nach dem Freigeben: Weil waiters vor der
     * Prüfung in lock_take steigt, sieht er diesen Thread und weckt ihn unter sync_mu. */
    while (!(st = rt_cancel_point()) && !lock_take(l)) {
        st = lock_wait(timed, end, &expired);
        if (st || expired) break;
    }
    l->writers_waiting--;
    (void)RT_ADEC(&l->waiters);
    if (st || expired) {
        if (RT_ALOAD(&l->holder) == sync_tid) (void)RT_AXCHG(&l->holder, -1);
        /* Leser, die nur auf diesen Schreiber gewartet haben, prüfen erneut */
        if (RT_ALOAD(&l->waiters) > 0) sync_bump();
        mu_unlock(&sync_mu);
        *got = 0;
        return st;
    }
    mu_unlock(&sync_mu);
    return ST_OK;
}

/* gibt frei, wenn dieser Thread die Sperre hält; ended zählt einen beendeten Rumpf (V-16.25) */
static void lock_release(SyncLock* l, int ended) {
    if (RT_ALOAD(&l->holder) != sync_tid) return;
    if (ended) (void)RT_AINC(&l->version);
    (void)RT_AXCHG(&l->holder, -1);
    if (RT_ALOAD(&l->waiters) > 0) {
        mu_lock(&sync_mu);
        sync_bump();
        mu_unlock(&sync_mu);
    }
}

/* lockWhen: freigeben, auf einen beendeten Rumpf eines anderen Threads warten, wieder halten
 * (R-16.41); mit timed höchstens nanos, nach Ablauf ohne Sperre (*got = 0) */
static int lock_await(SyncLock* l, int timed, int64_t nanos, int* got) {
    int64_t end = timed ? sync_deadline(nanos) : 0;
    int expired = 0, st = ST_OK;
    mu_lock(&sync_mu);
    int64_t seen = RT_ALOAD(&l->version);
    (void)RT_AINC(&l->waiters);
    if (RT_ALOAD(&l->holder) == sync_tid) {
        (void)RT_AXCHG(&l->holder, -1);
        if (RT_ALOAD(&l->waiters) > 1) sync_bump();
    }
    while (!(st = rt_cancel_point()) && !(RT_ALOAD(&l->version) != seen && lock_take(l))) {
        st = lock_wait(timed, end, &expired);
        if (st || expired) break;
    }
    (void)RT_ADEC(&l->waiters);
    *got = RT_ALOAD(&l->holder) == sync_tid;
    mu_unlock(&sync_mu);
    return st;
}

static int lock_acquire_read(SyncLock* l) {
    mu_lock(&sync_mu);
    int st = lock_reentry(l);
    if (st) return st;
    (void)RT_AINC(&l->waiters);
    while (!(st = rt_cancel_point()) && !(RT_ALOAD(&l->holder) < 0 && l->writers_waiting == 0)) {
        st = sync_wait_change();
        if (st) break;
    }
    (void)RT_ADEC(&l->waiters);
    if (!st) {
        if (l->nreaders == l->capreaders) {
            l->capreaders = l->capreaders ? l->capreaders * 2 : 4;
            l->readers = (int64_t*)realloc(l->readers, (size_t)l->capreaders * sizeof(int64_t));
            if (!l->readers) mem_oom();
        }
        l->readers[l->nreaders++] = sync_tid;
    }
    mu_unlock(&sync_mu);
    return st;
}

static void lock_release_read(SyncLock* l) {
    mu_lock(&sync_mu);
    for (int64_t i = 0; i < l->nreaders; i++) {
        if (l->readers[i] == sync_tid) {
            l->readers[i] = l->readers[--l->nreaders];
            if (RT_ALOAD(&l->waiters) > 0) sync_bump();
            break;
        }
    }
    mu_unlock(&sync_mu);
}

int rt_sync_Mutex_make(rv* ret, rv self, rv* args) { (void)self; return lock_new(ret, args[0], "cres.sync.Mutex"); }
int rt_sync_RwLock_make(rv* ret, rv self, rv* args) { (void)self; return lock_new(ret, args[0], "cres.sync.RwLock"); }
int rt_sync_Mutex_clone(rv* ret, rv self, rv* args) { (void)args; return lock_clone(ret, self, "cres.sync.Mutex"); }
int rt_sync_RwLock_clone(rv* ret, rv self, rv* args) { (void)args; return lock_clone(ret, self, "cres.sync.RwLock"); }
int rt_sync_Mutex_close(rv* ret, rv self, rv* args) { (void)args; return lock_close(ret, self); }
int rt_sync_RwLock_close(rv* ret, rv self, rv* args) { (void)args; return lock_close(ret, self); }
/* M40: place() liefert den Ort des Zustands, wenn sich sein Wert ersetzen lässt */
int rt_sync_Mutex_place(rv* ret, rv self, rv* args) { (void)args; *ret = rt_place_dyn(&lock_of(self)->state); return ST_OK; }
int rt_sync_RwLock_place(rv* ret, rv self, rv* args) { (void)args; *ret = rt_place_dyn(&lock_of(self)->state); return ST_OK; }
int rt_sync_Mutex_view(rv* ret, rv self, rv* args) { (void)args; *ret = rv_view(lock_of(self)->state); return ST_OK; }
int rt_sync_RwLock_view(rv* ret, rv self, rv* args) { (void)args; *ret = rv_view(lock_of(self)->state); return ST_OK; }

int rt_sync_Mutex_acquire(rv* ret, rv self, rv* args) {
    (void)args;
    int got;
    *ret = rv_void();
    return lock_acquire(lock_of(self), 0, 0, &got);
}
int rt_sync_RwLock_acquire(rv* ret, rv self, rv* args) { return rt_sync_Mutex_acquire(ret, self, args); }

int rt_sync_Mutex_acquireNanos(rv* ret, rv self, rv* args) {
    int got;
    int st = lock_acquire(lock_of(self), 1, args[0].v.i, &got);
    *ret = rv_bool(got);
    return st;
}

int rt_sync_Mutex_unlock(rv* ret, rv self, rv* args) {
    (void)args;
    *ret = rv_void();
    lock_release(lock_of(self), 1);
    return ST_OK;
}
int rt_sync_RwLock_unlock(rv* ret, rv self, rv* args) { return rt_sync_Mutex_unlock(ret, self, args); }

int rt_sync_Mutex_awaitChange(rv* ret, rv self, rv* args) {
    (void)args;
    int got;
    *ret = rv_void();
    return lock_await(lock_of(self), 0, 0, &got);
}

int rt_sync_Mutex_awaitChangeNanos(rv* ret, rv self, rv* args) {
    int got;
    int st = lock_await(lock_of(self), 1, args[0].v.i, &got);
    *ret = rv_bool(got);
    return st;
}

int rt_sync_RwLock_acquireRead(rv* ret, rv self, rv* args) {
    (void)args;
    *ret = rv_void();
    return lock_acquire_read(lock_of(self));
}

int rt_sync_RwLock_unlockRead(rv* ret, rv self, rv* args) {
    (void)args;
    *ret = rv_void();
    lock_release_read(lock_of(self));
    return ST_OK;
}

/* Rumpf von Mutex.lock und RwLock.write wie in Sync.cres: anfordern, body mit einer
 * veränderlichen Leihe des Zustands aufrufen, immer freigeben, auch nach einer Exception oder
 * beim Abwickeln (R-16.40). result: die Form mit Ergebnis; label: Rahmen im Debugmodus. */
int rt_sync_lock_call(rv* ret, rv self, rv body, int result, const char* label) {
    int st = label ? rt_enter(label) : rt_enter_rel();
    if (st) return st;
    *ret = rv_void();
    SyncLock* l = lock_of(self);
    int got;
    st = lock_acquire(l, 0, 0, &got);
    if (st == ST_OK) {
        rv a[1];
        rv r = rv_void();
        a[0] = rt_mut_lend(rt_place_ptr(&l->state));
        st = rt_call_value(&r, body, a);
        /* M40: der Endwert, der als Wert zurückkommt, geht an den Zustand (R-8.19) */
        {
            int bst = rt_mut_back_dyn(&l->state, a[0]);
            if (!st) st = bst;
        }
        lock_release(l, 1);
        if (st == ST_OK) {
            if (result) *ret = rt_promote(r);
            else st = rt_drop(r);
        }
    }
    rt_leave();
    return st;
}

static int atom_new(rv* ret, int64_t v, const char* full) {
    SyncAtom* a = (SyncAtom*)calloc(1, sizeof(SyncAtom));
    if (!a) mem_oom();
    a->v = v;
    a->handles = 1;
    return sync_object(ret, full, (int64_t)(intptr_t)a);
}

static int atom_close(rv* ret, rv self) {
    *ret = rv_void();
    SyncAtom* a = atom_of(self);
    if (!a) return ST_OK;
    ((RObj*)self.v.p)->slots[0].v.i = 0;
    if (RT_ADEC(&a->handles) == 0) free((void*)a);
    return ST_OK;
}

static int atom_clone(rv* ret, rv self, const char* full) {
    SyncAtom* a = atom_of(self);
    (void)RT_AINC(&a->handles);
    return sync_object(ret, full, (int64_t)(intptr_t)a);
}

int rt_sync_AtomicI64_make(rv* ret, rv self, rv* args) { (void)self; return atom_new(ret, args[0].v.i, "cres.sync.AtomicI64"); }
int rt_sync_AtomicBool_make(rv* ret, rv self, rv* args) { (void)self; return atom_new(ret, args[0].v.i != 0, "cres.sync.AtomicBool"); }
int rt_sync_AtomicI64_clone(rv* ret, rv self, rv* args) { (void)args; return atom_clone(ret, self, "cres.sync.AtomicI64"); }
int rt_sync_AtomicBool_clone(rv* ret, rv self, rv* args) { (void)args; return atom_clone(ret, self, "cres.sync.AtomicBool"); }
int rt_sync_AtomicI64_close(rv* ret, rv self, rv* args) { (void)args; return atom_close(ret, self); }
int rt_sync_AtomicBool_close(rv* ret, rv self, rv* args) { (void)args; return atom_close(ret, self); }

int rt_sync_AtomicI64_load(rv* ret, rv self, rv* args) {
    (void)args;
    *ret = rn_box(RT_ALOAD(&atom_of(self)->v), RT_I64);
    return ST_OK;
}
int rt_sync_AtomicBool_load(rv* ret, rv self, rv* args) {
    (void)args;
    *ret = rv_bool(RT_ALOAD(&atom_of(self)->v) != 0);
    return ST_OK;
}
int rt_sync_AtomicI64_store(rv* ret, rv self, rv* args) {
    (void)RT_AXCHG(&atom_of(self)->v, args[0].v.i);
    *ret = rv_void();
    return ST_OK;
}
int rt_sync_AtomicBool_store(rv* ret, rv self, rv* args) {
    (void)RT_AXCHG(&atom_of(self)->v, args[0].v.i != 0);
    *ret = rv_void();
    return ST_OK;
}
int rt_sync_AtomicI64_swap(rv* ret, rv self, rv* args) {
    *ret = rn_box(RT_AXCHG(&atom_of(self)->v, args[0].v.i), RT_I64);
    return ST_OK;
}
int rt_sync_AtomicBool_swap(rv* ret, rv self, rv* args) {
    *ret = rv_bool(RT_AXCHG(&atom_of(self)->v, args[0].v.i != 0) != 0);
    return ST_OK;
}
int rt_sync_AtomicI64_compareSet(rv* ret, rv self, rv* args) {
    int64_t e = args[0].v.i;
    *ret = rv_bool(RT_ACAS(&atom_of(self)->v, e, args[1].v.i) == e);
    return ST_OK;
}
int rt_sync_AtomicBool_compareSet(rv* ret, rv self, rv* args) {
    int64_t e = args[0].v.i != 0;
    *ret = rv_bool(RT_ACAS(&atom_of(self)->v, e, (int64_t)(args[1].v.i != 0)) == e);
    return ST_OK;
}

/* ---------------------------------------------------------------- Nebenläufige Prozesse (R-13.62 bis R-13.69)
 *
 * Process::start startet einen Prozess mit drei Pipes. Child, ProcessWriter und ProcessReader
 * tragen in ihrem Feld id die Nummer ihres Eintrags; das Register schützt proc_mu. Auf einen
 * Prozess dürfen mehrere Threads zugleich warten: mu schützt seine Enden, das Abholen und den
 * Exit-Code. Gestartet wird unter spawn_mu, damit kein anderer Prozess die vererbbaren Enden der
 * Pipes erbt.
 */

#ifdef _WIN32
typedef HANDLE RtFd;
#define RT_NO_FD INVALID_HANDLE_VALUE
#else
typedef int RtFd;
#define RT_NO_FD (-1)
#endif

typedef struct RtProc {
    int64_t id;
    RtMutex mu;
#ifdef _WIN32
    HANDLE h;
#else
    pid_t pid;
#endif
    RtFd in, out, err;      /* nicht herausgenommene Enden; nach proc_settle keine mehr (R-13.64) */
    int exited;
    int code;
    char* program;
    struct RtProc* next;
} RtProc;

typedef struct RtPipe {
    int64_t id;
    int writing;            /* unter sync_mu: ein Thread schreibt */
    RtFd fd;
    int eof;
    unsigned char carry[4]; /* Bytes eines angefangenen UTF-8-Zeichens */
    int ncarry;
    char* program;
    struct RtPipe* next;
} RtPipe;

static RtMutex proc_mu = RT_MUTEX_INIT;
/* von Process::start gehalten, bis der neue Prozess im Register steht; Reihenfolge der Sperren:
 * start_mu, proc_mu, mu eines Prozesses */
static RtMutex start_mu = RT_MUTEX_INIT;
static RT_TLS int proc_starting = 0;
static RtProc* rt_procs = NULL;
static RtPipe* rt_pipes = NULL;
static int64_t proc_next = 1;

static char* proc_strdup(const char* s) {
    size_t n = strlen(s);
    char* d = (char*)xmalloc(n + 1);
    memcpy(d, s, n + 1);
    return d;
}

static void fd_close(RtFd* f) {
    if (*f == RT_NO_FD) return;
#ifdef _WIN32
    CloseHandle(*f);
#else
    close(*f);
#endif
    *f = RT_NO_FD;
}

/* liest höchstens n Bytes; 0 am Ende, -1 bei einem Fehler */
static int64_t fd_read(RtFd f, unsigned char* buf, int64_t n) {
#ifdef _WIN32
    DWORD got = 0;
    if (!ReadFile(f, buf, (DWORD)n, &got, NULL)) {
        DWORD e = GetLastError();
        return (e == ERROR_BROKEN_PIPE || e == ERROR_HANDLE_EOF) ? 0 : -1;
    }
    return (int64_t)got;
#else
    for (;;) {
        ssize_t got = read(f, buf, (size_t)n);
        if (got >= 0) return (int64_t)got;
        if (errno != EINTR) return -1;
    }
#endif
}

/* schreibt alles; 0 bei Erfolg */
static int fd_write_all(RtFd f, const char* p, int64_t n) {
    while (n > 0) {
#ifdef _WIN32
        DWORD put = 0;
        DWORD k = (DWORD)(n > (1 << 30) ? (1 << 30) : n);
        if (!WriteFile(f, p, k, &put, NULL) || put == 0) return -1;
#else
        ssize_t put = write(f, p, (size_t)n);
        if (put < 0 && errno == EINTR) continue;
        if (put <= 0) return -1;
#endif
        p += put;
        n -= (int64_t)put;
    }
    return 0;
}

/* liest eine Ausgabe bis zum Ende und verwirft sie (R-13.64) */
#ifdef _WIN32
static DWORD WINAPI proc_drain(LPVOID p) {
#else
static void* proc_drain(void* p) {
#endif
    RtFd* f = (RtFd*)p;
    unsigned char buf[16384];
    while (fd_read(*f, buf, sizeof buf) > 0) {}
    fd_close(f);
    free(f);
    return 0;
}

static void proc_drain_start(RtFd* end) {
    if (*end == RT_NO_FD) return;
    RtFd* f = (RtFd*)malloc(sizeof(RtFd));
    if (!f) mem_oom();
    *f = *end;
    *end = RT_NO_FD;
#ifdef _WIN32
    HANDLE t = CreateThread(NULL, 64 * 1024, proc_drain, f, 0, NULL);
    if (t) CloseHandle(t);
    else proc_drain(f);
#else
    /* Standardgröße: Die threadlokalen Daten der Laufzeit liegen unter POSIX auf dem Stack. */
    pthread_t t;
    if (pthread_create(&t, NULL, proc_drain, f) == 0) pthread_detach(t);
    else proc_drain(f);
#endif
}

/* Prozess mit drei Pipes starten (R-13.63); 0 bei Erfolg, sonst steht der Fehler in err */
static int proc_spawn(const ProcCmd* c, RtProc* p, Buf* err) {
    out_flush();
    fflush(stderr);
    /* je Strom das Ende des Aufrufers und das des Kindes */
    RtFd mine[3] = { RT_NO_FD, RT_NO_FD, RT_NO_FD }, its[3] = { RT_NO_FD, RT_NO_FD, RT_NO_FD };
    int r = 0;
#ifdef _WIN32
    SECURITY_ATTRIBUTES sa = { sizeof sa, NULL, TRUE };
    mu_lock(&spawn_mu);
    for (int i = 0; i < 3 && !r; i++) {
        if (!CreatePipe(i ? &mine[i] : &its[i], i ? &its[i] : &mine[i], &sa, 0)) {
            mine[i] = its[i] = RT_NO_FD;
            win_fault(c, err, "no pipe", GetLastError());
            r = -1;
        } else {
            /* die Enden des Aufrufers erbt niemand */
            SetHandleInformation(mine[i], HANDLE_FLAG_INHERIT, 0);
        }
    }
    if (!r) r = win_spawn(c, its, NULL, &p->h, err);
    for (int i = 0; i < 3; i++) fd_close(&its[i]);
    mu_unlock(&spawn_mu);
#else
    mu_lock(&spawn_mu);
    for (int i = 0; i < 3 && !r; i++) {
        int two[2];
        if (pipe(two) != 0) {
            cmd_fault(c, err, sys_err());
            r = -1;
        } else {
            fcntl(two[0], F_SETFD, FD_CLOEXEC);
            fcntl(two[1], F_SETFD, FD_CLOEXEC);
            mine[i] = two[i ? 0 : 1];
            its[i] = two[i ? 1 : 0];
        }
    }
    mu_unlock(&spawn_mu);
    if (!r) {
        p->pid = posix_spawn_child(c, its, 0, err);
        if (p->pid < 0) r = -1;
    }
    for (int i = 0; i < 3; i++) fd_close(&its[i]);
#endif
    if (r) {
        for (int i = 0; i < 3; i++) fd_close(&mine[i]);
        return -1;
    }
    p->in = mine[0];
    p->out = mine[1];
    p->err = mine[2];
    return 0;
}

static RtProc* proc_find(int64_t id) {
    mu_lock(&proc_mu);
    RtProc* p = rt_procs;
    while (p && p->id != id) p = p->next;
    mu_unlock(&proc_mu);
    return p;
}

static RtPipe* pipe_find(int64_t id) {
    mu_lock(&proc_mu);
    RtPipe* p = rt_pipes;
    while (p && p->id != id) p = p->next;
    mu_unlock(&proc_mu);
    return p;
}

static int64_t proc_new_pipe(RtFd* end, const char* program) {
    RtPipe* q = (RtPipe*)calloc(1, sizeof(RtPipe));
    if (!q) mem_oom();
    q->fd = *end;
    *end = RT_NO_FD;
    q->program = proc_strdup(program);
    mu_lock(&proc_mu);
    q->id = proc_next++;
    q->next = rt_pipes;
    rt_pipes = q;
    int64_t id = q->id;
    mu_unlock(&proc_mu);
    return id;
}

/* Das Recht, in q zu schreiben; das Warten darauf ist eine Abbruchstelle (R-16.6) */
static int pipe_take(RtPipe* q) {
    if (!rt_mt) return ST_OK;
    int st = ST_OK;
    mu_lock(&sync_mu);
    while (q->writing && !st) st = sync_wait_change();
    if (!st) q->writing = 1;
    mu_unlock(&sync_mu);
    return st;
}

static void pipe_give(RtPipe* q) {
    mu_lock(&sync_mu);
    q->writing = 0;
    sync_bump();
    mu_unlock(&sync_mu);
}

static void pipe_free(int64_t id) {
    RtPipe* q = NULL;
    mu_lock(&proc_mu);
    for (RtPipe** pp = &rt_pipes; *pp; pp = &(*pp)->next) {
        if ((*pp)->id == id) {
            q = *pp;
            *pp = q->next;
            break;
        }
    }
    mu_unlock(&proc_mu);
    if (!q) return;
    fd_close(&q->fd);
    xfree(q->program);
    free(q);
}

/* Nimmt ein Ende heraus; RT_NO_FD, wenn es keines mehr gibt */
static RtFd proc_take(RtProc* p, RtFd* end) {
    mu_lock(&p->mu);
    RtFd f = *end;
    *end = RT_NO_FD;
    mu_unlock(&p->mu);
    return f;
}

/* Nicht herausgenommene Enden schließen; Ausgaben liest dann ein Thread und verwirft sie (R-13.64). */
static void proc_settle(RtProc* p) {
    RtFd in = proc_take(p, &p->in), out = proc_take(p, &p->out), err = proc_take(p, &p->err);
    fd_close(&in);
    proc_drain_start(&out);
    proc_drain_start(&err);
}

/* Hat der Prozess geendet? Merkt sich den Exit-Code (R-13.43). Abgeholt wird ein Prozess unter
 * POSIX nur einmal; unter der Sperre sehen alle, die auf ihn warten, denselben Wert. */
static int proc_poll(RtProc* p) {
    mu_lock(&p->mu);
    if (!p->exited) {
#ifdef _WIN32
        if (WaitForSingleObject(p->h, 0) == WAIT_OBJECT_0) {
            DWORD ec = 0;
            GetExitCodeProcess(p->h, &ec);
            p->code = (int)ec;
            p->exited = 1;
        }
#else
        int status = 0;
        pid_t r;
        do {
            r = waitpid(p->pid, &status, WNOHANG);
        } while (r < 0 && errno == EINTR);
        if (r != 0) {
            p->code = r == p->pid ? posix_exit_code(status) : -1;
            p->exited = 1;
        }
#endif
    }
    int done = p->exited;
    mu_unlock(&p->mu);
    return done;
}

/* wie proc_poll, wartet aber höchstens ms Millisekunden auf das Ende */
static int proc_poll_in(RtProc* p, int64_t ms) {
#ifdef _WIN32
    WaitForSingleObject(p->h, (DWORD)ms);
#else
    struct timespec ts;
    ts.tv_sec = 0;
    ts.tv_nsec = (long)ms * 1000000L;
    nanosleep(&ts, NULL);
#endif
    return proc_poll(p);
}

/* Solange ihn niemand abgeholt hat, gehört die Nummer des Prozesses unter POSIX ihm allein. */
static void proc_kill(RtProc* p) {
    mu_lock(&p->mu);
    if (!p->exited) {
#ifdef _WIN32
        if (WaitForSingleObject(p->h, 0) != WAIT_OBJECT_0) TerminateProcess(p->h, 137);     /* V-13.58: Exit-Code 137 wie nach SIGKILL */
#else
        kill(p->pid, SIGKILL);
#endif
    }
    mu_unlock(&p->mu);
}

/* Ende des Programms, solange noch ein Thread ein Child hält, der ohne Abwicklung stehen bleibt
 * (R-16.6): Kein Prozess überdauert sein Child (R-13.68). Danach startet keiner mehr, denn
 * start_mu bleibt gesperrt. */
static void proc_kill_all(void) {
    if (!proc_starting) mu_lock(&start_mu);
    mu_lock(&proc_mu);
    for (RtProc* p = rt_procs; p; p = p->next) proc_kill(p);
    mu_unlock(&proc_mu);
}

/* Warten auf das Ende (R-13.67). nanos < 0: ohne Grenze. *timeout nach Ablauf. Mit
 * cancellable eine Abbruchstelle; sonst (Freigabe) wird der Prozess nach einem Programmfehler
 * beendet und weiter gewartet (R-13.68). */
static int proc_wait(RtProc* p, int64_t nanos, int cancellable, int* timeout) {
    proc_settle(p);
    int64_t end = nanos < 0 ? INT64_MAX : sync_deadline(nanos);
    int64_t step = 1;
    for (;;) {
        int st = cancellable ? rt_cancel_point() : ST_OK;
        if (st) return st;
        if (proc_poll(p)) return ST_OK;
        if (!cancellable && (RT_LD32(&rt_cancel) || fatal_pending || (guest_call && RT_LD32(&guest_stop)))) proc_kill(p);
        int64_t rest = end - mono_nanos();
        if (rest <= 0) {
            *timeout = 1;
            return ST_OK;
        }
        int64_t ms = step;
        if (end != INT64_MAX && ms > rest / 1000000 + 1) ms = rest / 1000000 + 1;
        (void)proc_poll_in(p, ms);
        step = step * 2 > 20 ? 20 : step * 2;
    }
}

/* nächstes Stück Bytes, mindestens eines und höchstens max; leer am Ende (R-13.66, R-13.137).
 * Text macht daraus die Standardbibliothek (LineBuffer). */
static int pipe_read_raw(rv* out, int64_t id, int64_t max) {
    RtPipe* q = pipe_find(id);
    if (!q || q->eof || max <= 0) {
        *out = rv_obj(vec_of_bytes("", 0), F_OWN);
        return ST_OK;
    }
    if (max > 65536) max = 65536;
    unsigned char* buf = (unsigned char*)xmalloc((size_t)max);
    if (rt_mt) sync_input(1);
    int64_t got = fd_read(q->fd, buf, max);
    if (rt_mt) {
        sync_input(0);
        int st = rt_cancel_point();
        if (st) {
            xfree(buf);
            return st;
        }
    }
    if (got < 0) {
        xfree(buf);
        Buf e = { 0 };
        buf_fmt(&e, "%s: %s", q->program, "cannot read the output");
        int st = io_error(e.p, q->program);
        xfree(e.p);
        return st;
    }
    if (got == 0) q->eof = 1;
    *out = rv_obj(vec_of_bytes((const char*)buf, got), F_OWN);
    xfree(buf);
    return ST_OK;
}

static int native_child(rv* out, const char* name, RObj* o, rv* args) {
    int64_t id = (o && o->len > 0) ? o->slots[0].v.i : 0;
#define PR(x) (!strcmp(name, x))
    if (PR("Process.start")) {
        ProcCmd cmd;
        Buf err = { 0 };
        RtProc* p = (RtProc*)calloc(1, sizeof(RtProc));
        if (!p) mem_oom();
        RtMutex mu = RT_MUTEX_INIT;
        p->mu = mu;
        int r = cmd_make(&cmd, args[0], args[1], args[2], &err);
        int64_t pid = 0;
        if (!r) {
            p->program = proc_strdup(rt_s(args[0])->data);
            mu_lock(&start_mu);
            proc_starting = 1;
            r = proc_spawn(&cmd, p, &err);
            if (!r) {
                mu_lock(&proc_mu);
                pid = p->id = proc_next++;
                p->next = rt_procs;
                rt_procs = p;
                mu_unlock(&proc_mu);
            }
            proc_starting = 0;
            mu_unlock(&start_mu);
        }
        cmd_free(&cmd);
        if (r) {
            xfree(p->program);
            free(p);
            return cmd_throw(&cmd, &err);
        }
        return sync_object(out, "cres.process.Child", pid);
    }
    if (PR("Child.takeInput") || PR("Child.takeOutput") || PR("Child.takeErrorOutput")) {
        RtProc* p = proc_find(id);
        RtFd end = !p ? RT_NO_FD : proc_take(p, name[10] == 'I' ? &p->in : name[10] == 'O' ? &p->out : &p->err);
        if (end == RT_NO_FD) {
            *out = rv_null();
            return ST_OK;
        }
        int64_t qid = proc_new_pipe(&end, p->program);
        return sync_object(out, name[10] == 'I' ? "cres.process.ProcessWriter" : "cres.process.ProcessReader", qid);
    }
    if (PR("Child.wait") || PR("Child.waitNanos")) {
        RtProc* p = proc_find(id);
        if (!p) return rt_internal("Child is missing");
        int timeout = 0;
        int st = proc_wait(p, PR("Child.wait") ? -1 : (args[0].v.i < 0 ? 0 : args[0].v.i), 1, &timeout);
        if (st) return st;
        if (PR("Child.wait")) *out = rv_i32(p->code);
        else *out = rv_i64(timeout ? ((int64_t)1 << 32) : (int64_t)p->code);
        return ST_OK;
    }
    if (PR("Child.kill")) {
        RtProc* p = proc_find(id);
        if (p) proc_kill(p);
        return ST_OK;
    }
    if (PR("Child.release")) {
        RtProc* p = proc_find(id);
        if (!p) return ST_OK;
        if (fatal_pending) proc_kill(p);
        int timeout = 0;
        proc_wait(p, -1, 0, &timeout);
        cancel_after_release();
        /* erst nach seinem Ende aus dem Register: bis dahin beendet ihn auch proc_kill_all */
        mu_lock(&proc_mu);
        RtProc** pp = &rt_procs;
        while (*pp != p) pp = &(*pp)->next;
        *pp = p->next;
        mu_unlock(&proc_mu);
#ifdef _WIN32
        CloseHandle(p->h);
#endif
        xfree(p->program);
        free(p);
        return ST_OK;
    }
    if (PR("ProcessWriter.write") || PR("ProcessWriter.writeBytes")) {
        /* write liefert false, writeBytes wirft eine IOException, wenn niemand mehr liest (R-13.137) */
        int bytes = name[19] == 'B';
        RtPipe* q = pipe_find(id);
        int ok = q != NULL;
        if (ok) {
            /* der Text eines Aufrufs bleibt zusammen, auch wenn ein anderer Thread schreibt (R-13.65) */
            int st = pipe_take(q);
            if (st) return st;
            Buf tmp = { 0 };
            const char* p = "";
            int64_t len = 0;
            if (bytes) {
                int64_t a, e;
                RObj* v = bytes_arg(args[0], &a, &e);
                if (v && e > a) { p = bytes_ptr(v, a, e, &tmp); len = e - a; }
            } else {
                p = rt_s(args[0])->data;
                len = rt_s(args[0])->len;
            }
            if (rt_mt) sync_input(1);
            ok = q->fd != RT_NO_FD && fd_write_all(q->fd, p, len) == 0;
            if (!ok) fd_close(&q->fd);
            xfree(tmp.p);
            if (rt_mt) {
                sync_input(0);
                pipe_give(q);
                st = rt_cancel_point();
                if (st) return st;
            }
        }
        if (!bytes) {
            *out = rv_bool(ok);
            return ST_OK;
        }
        if (!ok) {
            const char* program = q ? q->program : "";
            Buf e = { 0 };
            buf_fmt(&e, "%s: %s", program, "the process has closed its input");
            int st = io_error(e.p, program);
            xfree(e.p);
            return st;
        }
        return ST_OK;
    }
    if (PR("ProcessReader.readRaw")) return pipe_read_raw(out, id, args[0].v.i);
    if (PR("ProcessWriter.close") || PR("ProcessReader.close")) {
        pipe_free(id);
        return ST_OK;
    }
#undef PR
    return rt_internal("cres.process");
}

/* ================================================================ cres.net (Standardbibliothek, Abschnitt 25)
 * Die eingebaute Klasse Sockets legt TcpStream, TcpReader, TcpWriter, TcpListener und
 * UdpSocket an; ihr Feld id ist die Nummer eines Eintrags in rt_nets. Alle Sockets sind nicht
 * blockierend. Gewartet wird mit poll (WSAPoll) in Stücken von höchstens 20 ms; vor und nach
 * jedem liegt eine Abbruchstelle. Wer hier wartet, zählt nicht zu einer Verklemmung (R-13.79).
 * Ein Lese- oder Schreibvorgang gehört ganz einem Thread (R-13.79): Er hält so lange das Recht
 * reading oder writing des Eintrags (net_take, net_give). Ein Socket entsteht unter spawn_mu und
 * wird nicht vererbt. */

#ifdef _WIN32
typedef SOCKET RtSock;
#define RT_NO_SOCK INVALID_SOCKET
typedef WSAPOLLFD RtPoll;
#else
typedef int RtSock;
#define RT_NO_SOCK (-1)
typedef struct pollfd RtPoll;
#endif

/* Puffer mit malloc: Verbindungen und Sitzungen leben über Threads hinweg */
typedef struct TBuf {
    unsigned char* p;
    int64_t n, cap;
} TBuf;

/* Platz für n weitere Bytes; liefert das Ende des Inhalts */
static unsigned char* tbuf_room(TBuf* b, int64_t n) {
    if (b->n + n > b->cap) {
        int64_t c = b->cap ? b->cap * 2 : 4096;
        while (c < b->n + n) c *= 2;
        unsigned char* p = (unsigned char*)realloc(b->p, (size_t)c);
        if (!p) mem_oom();
        b->p = p;
        b->cap = c;
    }
    return b->p + b->n;
}

static void tbuf_add(TBuf* b, const void* s, int64_t n) {
    if (n <= 0) return;
    memcpy(tbuf_room(b, n), s, (size_t)n);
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

typedef struct RtTls RtTls;
typedef struct RtTlsSrv RtTlsSrv;
typedef struct TlsHalf TlsHalf;

typedef struct RtNet {
    int64_t id;
    int kind;                       /* 0 Verbindung, 1 Listener, 2 UDP */
    RtSock s;
    TBuf in;                        /* gelesen, aber noch nicht abgeholt: ab pos */
    int64_t pos;
    int eof;
    char* fail;                     /* Fehler der Sitzung, den das nächste Lesen wirft */
    int64_t rlimit;                 /* Lesegrenze in ns, 0 ohne (R-13.142) */
    int read_open, write_open;
    char* target;
    char peer[80];                  /* Adresse der Gegenseite (R-13.72) */
    RtTls* tls;                     /* Sitzung einer TLS-Verbindung (Abschnitt 26) */
    TBuf out;                       /* von der Sitzung verschlüsselt, noch nicht gesendet */
    RtTlsSrv* srv;                  /* Serverseite eines TlsListener */
    TlsHalf* half;                  /* seine Verbindungen, deren Handshake läuft (R-13.83) */
    RtMutex mu;                     /* schützt tls, out und die Felder darunter */
    RtCond cv;
    int reading, writing;           /* vergebene Rechte; in, pos, eof, fail und half gehören dem, der liest */
    int ended;                      /* das Ende ist gesehen und nichts übrig (atEnd) */
    struct RtNet* next;
} RtNet;

static void tls_feed(RtNet* c, const unsigned char* raw, int64_t n);
static int tls_write(RtNet* c, const char* p, int64_t n, int* ok);
static void tls_push(RtNet* c);
static int tls_close_notify(RtNet* c);
static int tls_late(RtNet* c);
static int tls_throw(const char* target, const char* what);
static void tls_free(RtTls* t);
static void tls_srv_free(RtTlsSrv* s);
static void tls_half_free(TlsHalf* h);

static RtNet* rt_nets = NULL;
static int64_t net_next = 1;
static RtMutex net_mu = RT_MUTEX_INIT;
static int net_ready = 0;

static void net_init(void) {
    mu_lock(&net_mu);
    if (!net_ready) {
#ifdef _WIN32
        WSADATA wsa;
        WSAStartup(MAKEWORD(2, 2), &wsa);
#endif
        net_ready = 1;
    }
    mu_unlock(&net_mu);
}

static int net_errno(void) {
#ifdef _WIN32
    return WSAGetLastError();
#else
    return errno;
#endif
}

static int net_is_reset(int e) {
#ifdef _WIN32
    return e == WSAECONNRESET || e == WSAECONNABORTED || e == WSAESHUTDOWN || e == WSAENETRESET;
#else
    return e == ECONNRESET || e == ECONNABORTED || e == EPIPE;
#endif
}

static int net_is_again(int e) {
#ifdef _WIN32
    return e == WSAEWOULDBLOCK || e == WSAEINTR;
#else
    return e == EAGAIN || e == EWOULDBLOCK || e == EINTR;
#endif
}

static void net_close_sock(RtSock s) {
    if (s == RT_NO_SOCK) return;
#ifdef _WIN32
    closesocket(s);
#else
    close(s);
#endif
}

static void net_nonblocking(RtSock s) {
#ifdef _WIN32
    u_long nb = 1;
    ioctlsocket(s, FIONBIO, &nb);
#else
    fcntl(s, F_SETFL, fcntl(s, F_GETFL, 0) | O_NONBLOCK);
#endif
}

/* Socket, den kein Kindprozess erbt (unter spawn_mu, wie Pipes) */
static RtSock net_socket(int family, int type, int proto) {
    mu_lock(&spawn_mu);
#ifdef _WIN32
    RtSock s = WSASocketW(family, type, proto, NULL, 0, WSA_FLAG_OVERLAPPED | WSA_FLAG_NO_HANDLE_INHERIT);
#else
    RtSock s = socket(family, type, proto);
    if (s != RT_NO_SOCK) fcntl(s, F_SETFD, FD_CLOEXEC);
#ifdef SO_NOSIGPIPE
    if (s != RT_NO_SOCK) {
        int one = 1;
        setsockopt(s, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one);
    }
#endif
#endif
    mu_unlock(&spawn_mu);
    if (s != RT_NO_SOCK) net_nonblocking(s);
    return s;
}

static void net_target(Buf* b, const char* host, int64_t port) {
    if (strchr(host, ':')) buf_fmt(b, "[%s]:%lld", host, (long long)port);
    else buf_fmt(b, "%s:%lld", host, (long long)port);
}

static int net_throw(const char* target, const char* what, int code) {
    Buf m = { 0 };
    if (code) buf_fmt(&m, "%s: %s (os error %d)", target, what, code);
    else buf_fmt(&m, "%s: %s", target, what);
    return throw_path("cres.net.NetException", &m, rt_str_c(target));
}

/* R-13.71: Was kein Rechnername ist, scheitert hier und nicht je nach System anders. Bei einem
 * NUL-Zeichen sähe die C-Bibliothek nur den Teil davor; einen leeren Namen und eine Adresse in
 * eckigen Klammern nimmt Windows an, Linux nicht. port < 0: Der Name steht allein (Dns::resolve). */
static int net_host_check(rv host, int64_t port) {
    RStr* h = rt_s(host);
    const char* why = memchr(h->data, 0, (size_t)h->len) ? "the host name contains a NUL character"
                    : h->len == 0 ? "the host name is empty"
                    : h->data[0] == '[' ? "a host name has no brackets"
                    : NULL;
    if (!why) return ST_OK;
    Buf target = { 0 }, m = { 0 };
    int v6 = port >= 0 && memchr(h->data, ':', (size_t)h->len) != NULL;
    buf_str(&target, v6 ? "[" : "");
    buf_add(&target, h->data, h->len);
    if (v6) buf_str(&target, "]");
    if (port >= 0) buf_fmt(&target, ":%lld", (long long)port);
    buf_add(&m, target.p, target.n);
    buf_fmt(&m, ": %s", why);
    return throw_path("cres.net.NetException", &m, buf_take(&target));
}

/* R-13.142: Die Lesegrenze der Verbindung ist abgelaufen. Was schon im Puffer liegt, bleibt. */
static int net_timeout(RtNet* c) {
    Buf m = { 0 };
    buf_fmt(&m, "%s: no data within the read timeout", c->target ? c->target : "");
    rv a[2];
    a[0] = rt_str_c(m.p);
    a[1] = rt_str_c(c->target ? c->target : "");
    xfree(m.p);
    rv ex;
    int st = rt_std_new(&ex, "cres.net.TimeoutException", 2, a);
    if (st) return st;
    return rt_throw(ex);
}

static const char* net_what(int code) {
#ifdef _WIN32
    (void)code;
    return "socket error";
#else
    return strerror(code);
#endif
}

/* Text einer Adresse wie SocketAddress.toString(): 1.2.3.4:80 oder [::1]:80 */
static void net_addr_text(char* out, size_t n, const struct sockaddr* sa) {
    char ip[64] = "";
    if (sa->sa_family == AF_INET6) {
        const struct sockaddr_in6* a = (const struct sockaddr_in6*)sa;
        inet_ntop(AF_INET6, (void*)&a->sin6_addr, ip, sizeof ip);
        snprintf(out, n, "[%s]:%u", ip, (unsigned)ntohs(a->sin6_port));
    } else {
        const struct sockaddr_in* a = (const struct sockaddr_in*)sa;
        inet_ntop(AF_INET, (void*)&a->sin_addr, ip, sizeof ip);
        snprintf(out, n, "%s:%u", ip, (unsigned)ntohs(a->sin_port));
    }
}

static RtNet* net_find(int64_t id) {
    mu_lock(&net_mu);
    RtNet* p = rt_nets;
    while (p && p->id != id) p = p->next;
    mu_unlock(&net_mu);
    return p;
}

static RtNet* net_add(int kind, RtSock s, const char* target) {
    RtNet* p = (RtNet*)calloc(1, sizeof(RtNet));
    if (!p) mem_oom();
#ifdef _WIN32
    InitializeSRWLock(&p->mu);
    InitializeConditionVariable(&p->cv);
#else
    pthread_mutex_init(&p->mu, NULL);
    pthread_cond_init(&p->cv, NULL);
#endif
    p->kind = kind;
    p->s = s;
    p->read_open = 1;
    p->write_open = 1;
    p->target = proc_strdup(target);
    mu_lock(&net_mu);
    p->id = net_next++;
    p->next = rt_nets;
    rt_nets = p;
    mu_unlock(&net_mu);
    return p;
}

static void net_free(int64_t id) {
    RtNet* q = NULL;
    mu_lock(&net_mu);
    for (RtNet** pp = &rt_nets; *pp; pp = &(*pp)->next) {
        if ((*pp)->id == id) {
            q = *pp;
            *pp = q->next;
            break;
        }
    }
    mu_unlock(&net_mu);
    if (!q) return;
    net_close_sock(q->s);
    tls_half_free(q->half);
    if (q->tls) tls_free(q->tls);
    if (q->srv) tls_srv_free(q->srv);
    tbuf_free(&q->in);
    tbuf_free(&q->out);
    xfree(q->fail);
    xfree(q->target);
#ifndef _WIN32
    pthread_mutex_destroy(&q->mu);
    pthread_cond_destroy(&q->cv);
#endif
    free(q);
}

/* Ende einer Zeitgrenze; nanos < 0: ohne Grenze */
static int64_t net_deadline(int64_t nanos) {
    return nanos < 0 ? INT64_MAX : sync_deadline(nanos);
}

/* Wie lange das nächste Stück eines Wartens bis end dauert: höchstens 20 ms, 0 nach end */
static int64_t net_slice(int64_t end) {
    if (end == INT64_MAX) return 20;
    int64_t rest = end - mono_nanos();
    if (rest <= 0) return 0;
    return rest > 20000000 ? 20 : (rest + 999999) / 1000000;
}

/* höchstens ms Millisekunden warten, bis einer der Sockets bereit ist; > 0 bereit */
static int net_poll_all(RtPoll* p, int n, int64_t ms) {
#ifdef _WIN32
    return WSAPoll(p, (ULONG)n, (int)ms);
#else
    int r = poll(p, (nfds_t)n, (int)ms);
    return r < 0 && errno == EINTR ? 0 : r;
#endif
}

static void net_poll_set(RtPoll* p, RtSock s, int write) {
    p->fd = s;
#ifdef _WIN32
    p->events = write ? POLLWRNORM : POLLRDNORM;
#else
    p->events = write ? POLLOUT : POLLIN;
#endif
    p->revents = 0;
}

/* höchstens ms Millisekunden warten, bis s lesbar (write: schreibbar) ist; > 0 bereit */
static int net_poll(RtSock s, int write, int64_t ms) {
#ifdef _WIN32
    if (write) {
        /* WSAPoll meldet einen gescheiterten Verbindungsaufbau nicht überall: select */
        fd_set w, e;
        FD_ZERO(&w);
        FD_ZERO(&e);
        FD_SET(s, &w);
        FD_SET(s, &e);
        struct timeval tv;
        tv.tv_sec = (long)(ms / 1000);
        tv.tv_usec = (long)(ms % 1000) * 1000;
        return select(0, NULL, &w, &e, &tv);
    }
#endif
    RtPoll p;
    net_poll_set(&p, s, write);
    return net_poll_all(&p, 1, ms);
}

/* wartet, bis s bereit ist oder end erreicht; Abbruchstelle vor und nach jedem Stück, denn ein
 * Abbruch geht dem Ergebnis vor (R-16.6) */
static int net_wait(RtSock s, int write, int64_t end, int* ready) {
    int first = 1;
    *ready = 0;
    for (;;) {
        if (rt_mt) {
            int st = rt_cancel_point();
            if (st) return st;
        }
        int64_t ms = net_slice(end);
        if (*ready || (ms == 0 && !first)) return ST_OK;
        *ready = net_poll(s, write, ms) != 0;
        first = 0;
    }
}

/* Recht auf das Lesen (right = &c->reading) oder das Schreiben (&c->writing) einer Verbindung.
 * Wer wartet, achtet auf seine Zeitgrenze und den Abbruch; *got = 0 nach Ablauf von end. */
static int net_take(RtNet* c, int* right, int64_t end, int* got) {
    int st = ST_OK;
    mu_lock(&c->mu);
    while (*right && !st) {
        int64_t ms = net_slice(end);
        if (ms == 0) break;
        cv_wait(&c->cv, &c->mu, ms);
        st = rt_cancel_point();
    }
    *got = !st && !*right;
    if (*got) *right = 1;
    mu_unlock(&c->mu);
    return st;
}

static void net_give(RtNet* c, int* right) {
    mu_lock(&c->mu);
    *right = 0;
    if (right == &c->reading) c->ended = c->eof && c->pos == c->in.n;
    mu_unlock(&c->mu);
    cv_all(&c->cv);
}

/* Bricht das Programm ab? Dann wartet das Schließen einer Verbindung auf nichts mehr. */
static int net_hurry(void) {
    return RT_LD32(&rt_cancel) || (guest_call && RT_LD32(&guest_stop));
}

/* Sendet, was ohne Warten geht (höchstens 64 KB): Zahl der Bytes, 0 kein Platz, -1 die Verbindung
 * ist zu Ende (R-13.75: kein Signal bei geschlossener Verbindung) */
static int64_t net_send_some(RtSock s, const void* p, int64_t n) {
    int chunk = n > 65536 ? 65536 : (int)n;
    for (;;) {
#ifdef MSG_NOSIGNAL
        int w = (int)send(s, (const char*)p, chunk, MSG_NOSIGNAL);
#else
        int w = (int)send(s, (const char*)p, chunk, 0);
#endif
        if (w >= 0) return w;
#ifndef _WIN32
        if (errno == EINTR) continue;
#endif
        return net_is_again(net_errno()) ? 0 : -1;
    }
}

/* alle Bytes senden: *ok = 1 gut, 0 Verbindung zu Ende, -1 end erreicht */
static int net_send_all(RtSock s, const void* p, int64_t n, int64_t end, int* ok) {
    const char* q = (const char*)p;
    *ok = 1;
    while (n > 0) {
        int64_t w = net_send_some(s, q, n);
        if (w < 0) {
            *ok = 0;
            return ST_OK;
        }
        q += w;
        n -= w;
        if (w == 0) {
            int ready = 0;
            int st = net_wait(s, 1, end, &ready);
            if (st) return st;
            if (!ready) {
                *ok = -1;
                return ST_OK;
            }
        }
    }
    return ST_OK;
}

#define NET_LINGER_NS 1000000000LL      /* so lange wartet das Schließen höchstens ... */
#define NET_LINGER_IDLE_NS 200000000LL  /* ... und so lange, wenn nichts mehr kommt */

/* Beendet die Schreibrichtung und verwirft, was ungelesen im Socket liegt (R-13.74). Sonst schickte
 * das System beim Schließen ein RST, und die Gegenseite verlöre Bytes, die sie noch nicht abgeholt
 * hat. War etwas da oder ist mehr zu erwarten (more), wartet es, bis die Gegenseite schließt oder
 * schweigt, höchstens limit. */
static void net_finish(RtSock s, int64_t limit, int more) {
    char junk[16384];
    int64_t end = 0, idle = 0;
#ifdef _WIN32
    shutdown(s, SD_SEND);
#else
    shutdown(s, SHUT_WR);
#endif
    for (;;) {
        int got = (int)recv(s, junk, (int)sizeof junk, 0);
        if (got == 0 || (got < 0 && !net_is_again(net_errno()))) return;
        if (got < 0 && !end && !more) return;
        int64_t now = mono_nanos();
        if (got > 0 || !end) idle = now + NET_LINGER_IDLE_NS;
        if (!end) end = now + limit;
        if (now >= end || now >= idle || net_hurry()) return;
        if (got < 0) net_poll(s, 0, 20);
    }
}

/* Schließt ein Ende; mit dem zweiten die Verbindung (R-13.74) */
static int net_close_end(RtNet* c, int writer) {
    int st = ST_OK;
    if (writer) {
        /* Hier schreibt höchstens noch der Lesende, was seine Sitzung zu sagen hat (tls_push) */
        mu_lock(&c->mu);
        while (c->writing) cv_wait(&c->cv, &c->mu, 20);
        int open = c->write_open;
        c->writing = 1;
        mu_unlock(&c->mu);
        if (open) {
            /* R-13.84: das Ende zuerst verschlüsselt melden */
            if (c->tls) st = tls_close_notify(c);
#ifdef _WIN32
            shutdown(c->s, SD_SEND);
#else
            shutdown(c->s, SHUT_WR);
#endif
        }
    }
    mu_lock(&c->mu);
    if (writer) {
        c->writing = 0;
        c->write_open = 0;
    } else {
        c->read_open = 0;
    }
    int done = !c->read_open && !c->write_open;
    mu_unlock(&c->mu);
    if (done) {
        net_finish(c->s, net_hurry() ? 0 : NET_LINGER_NS, tls_late(c));
        net_free(c->id);
    }
    return st;
}

static int net_lookup(const char* host, int64_t port, int socktype, int flags, struct addrinfo** res) {
    struct addrinfo hints;
    memset(&hints, 0, sizeof hints);
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = socktype;
    hints.ai_flags = flags;
    char ps[16];
    snprintf(ps, sizeof ps, "%lld", (long long)port);
    /* unter den Aufrufen des Netzes der einzige, den nichts unterbricht */
    if (rt_mt) sync_input(1);
    int r = getaddrinfo(host, port < 0 ? NULL : ps, &hints, res);
    if (rt_mt) sync_input(0);
    return r;
}

/* Verbindung eintragen und ein TcpStream anlegen; tls liegt dann unter ihr (Abschnitt 26) */
static int net_conn_object(rv* out, RtSock s, const char* target, const char* peer, RtTls* tls) {
    int one = 1;
    setsockopt(s, IPPROTO_TCP, TCP_NODELAY, (const char*)&one, sizeof one);
    RtNet* c = net_add(0, s, target);
    snprintf(c->peer, sizeof c->peer, "%s", peer);
    c->tls = tls;
    /* Daten, die mit dem Ende des Handshakes kamen */
    if (tls) tls_feed(c, NULL, 0);
    rv a[1];
    a[0] = rv_i64(c->id);
    int st = rt_std_new(out, "cres.net.TcpStream", 1, a);
    if (st) net_free(c->id);
    return st;
}

/* Windows wertet ein RST auf das SYN nicht sofort als Abweisung, sondern wiederholt das SYN; ein
 * abgewiesener Verbindungsaufbau dauert so etwa 2 s, auch über Loopback (unter "localhost" zuerst
 * ::1, auch wenn der Server nur an 127.0.0.1 lauscht). Auf Loopback geht kein Paket verloren:
 * Dort schaltet SIO_TCP_INITIAL_RTO die Wiederholungen ab, die Abweisung kommt sofort und bleibt
 * eine Abweisung. Im übrigen Netz bleiben sie gegen Paketverlust. Die Werte stehen in mstcpip.h
 * (ab Windows 8); sie sind hier nachgebildet, weil nicht jede Fassung der Header sie kennt. */
static void net_loopback_fast(RtSock s, const struct sockaddr* a) {
#ifdef _WIN32
    int loop = 0;
    if (a->sa_family == AF_INET) {
        loop = (ntohl(((const struct sockaddr_in*)a)->sin_addr.s_addr) >> 24) == 127;
    } else if (a->sa_family == AF_INET6) {
        const unsigned char* b = ((const struct sockaddr_in6*)a)->sin6_addr.s6_addr;
        static const unsigned char one[16] = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1 };
        static const unsigned char mapped[12] = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff };
        loop = memcmp(b, one, 16) == 0 || (memcmp(b, mapped, 12) == 0 && b[12] == 127);
    }
    if (!loop) return;
    struct { unsigned short rtt; unsigned char max_syn; } rto = { 0xFFFF, 0xFE };  /* Standard-RTT, keine SYN-Wiederholungen */
    DWORD got = 0;
    WSAIoctl(s, 0x98000011 /* SIO_TCP_INITIAL_RTO */, &rto, sizeof rto, NULL, 0, &got, NULL, NULL);
#else
    (void)s;
    (void)a;
#endif
}

/* Verbindung bis end als roher Socket, die Adressen des Namens der Reihe nach (R-13.72); *result
 * bleibt RT_NO_SOCK nach Ablauf. peer bekommt die Adresse der Gegenseite. */
static int net_connect_raw(const char* host, int64_t port, int64_t end, const char* target, RtSock* result, char* peer, size_t peer_n) {
    *result = RT_NO_SOCK;
    struct addrinfo* res = NULL;
    int gai = net_lookup(host, port, SOCK_STREAM, 0, &res);
    if (gai != 0 || !res) return net_throw(target, "no address", 0);
    int last = 0, timed_out = 0, st = ST_OK;
    RtSock ok = RT_NO_SOCK;
    for (struct addrinfo* ai = res; ai && ok == RT_NO_SOCK; ai = ai->ai_next) {
        RtSock s = net_socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);
        if (s == RT_NO_SOCK) {
            last = net_errno();
            continue;
        }
        net_loopback_fast(s, ai->ai_addr);
        int r = connect(s, ai->ai_addr, (int)ai->ai_addrlen);
        if (r != 0) {
            int e = net_errno();
#ifdef _WIN32
            int pending = e == WSAEWOULDBLOCK;
#else
            int pending = e == EINPROGRESS || e == EINTR;
#endif
            if (!pending) {
                last = e;
                net_close_sock(s);
                continue;
            }
            int ready = 0;
            st = net_wait(s, 1, end, &ready);
            if (st) {
                net_close_sock(s);
                break;
            }
            if (!ready) {
                net_close_sock(s);
                timed_out = 1;
                break;
            }
            int err = 0;
            socklen_t len = sizeof err;
            getsockopt(s, SOL_SOCKET, SO_ERROR, (char*)&err, &len);
            if (err != 0) {
                last = err;
                net_close_sock(s);
                if (end != INT64_MAX && mono_nanos() >= end) break;
                continue;
            }
        }
        net_addr_text(peer, peer_n, ai->ai_addr);
        ok = s;
    }
    freeaddrinfo(res);
    if (st) return st;
    if (ok == RT_NO_SOCK) {
        if (timed_out) return ST_OK;
        return net_throw(target, last ? net_what(last) : "no address", last);
    }
    *result = ok;
    return ST_OK;
}

static int net_connect(rv* out, const char* host, int64_t port, int64_t nanos) {
    net_init();
    Buf target = { 0 };
    net_target(&target, host, port);
    RtSock s = RT_NO_SOCK;
    char peer[80] = "";
    int st = net_connect_raw(host, port, net_deadline(nanos), target.p, &s, peer, sizeof peer);
    if (st == ST_OK) {
        if (s == RT_NO_SOCK) *out = rv_null();
        else st = net_conn_object(out, s, target.p, peer, NULL);
    }
    xfree(target.p);
    return st;
}

/* Sockets.listen und Sockets.bindUdp: die erste Adresse, an die sich binden lässt */
static int net_bind_id(const char* host, int64_t port, int udp, const char* target, RtNet** entry) {
    struct addrinfo* res = NULL;
    int gai = net_lookup(host, port, udp ? SOCK_DGRAM : SOCK_STREAM, AI_PASSIVE, &res);
    if (gai != 0 || !res) return net_throw(target, "no address", 0);
    int last = 0;
    RtSock ok = RT_NO_SOCK;
    for (struct addrinfo* ai = res; ai && ok == RT_NO_SOCK; ai = ai->ai_next) {
        RtSock s = net_socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);
        if (s == RT_NO_SOCK) {
            last = net_errno();
            continue;
        }
#ifndef _WIN32
        if (!udp) {
            int one = 1;
            setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
        }
#endif
        if (bind(s, ai->ai_addr, (int)ai->ai_addrlen) != 0 || (!udp && listen(s, 128) != 0)) {
            last = net_errno();
            net_close_sock(s);
            continue;
        }
        ok = s;
    }
    freeaddrinfo(res);
    if (ok == RT_NO_SOCK) return net_throw(target, last ? net_what(last) : "no address", last);
    *entry = net_add(udp ? 2 : 1, ok, target);
    return ST_OK;
}

static int net_bind(rv* out, const char* host, int64_t port, int udp) {
    net_init();
    Buf target = { 0 };
    net_target(&target, host, port);
    RtNet* entry = NULL;
    int st = net_bind_id(host, port, udp, target.p, &entry);
    xfree(target.p);
    if (st) return st;
    rv a[1];
    a[0] = rv_i64(entry->id);
    st = rt_std_new(out, udp ? "cres.net.UdpSocket" : "cres.net.TcpListener", 1, a);
    if (st) net_free(entry->id);
    return st;
}

/* Nimmt eine wartende Verbindung an, ohne zu warten; *result bleibt RT_NO_SOCK, wenn keine da ist */
static int net_accept_now(RtNet* l, RtSock* result, char* peer_text, size_t peer_n) {
    *result = RT_NO_SOCK;
    for (;;) {
        struct sockaddr_storage peer;
        socklen_t len = sizeof peer;
        mu_lock(&spawn_mu);
        RtSock s = accept(l->s, (struct sockaddr*)&peer, &len);
        int e = net_errno();
        if (s != RT_NO_SOCK) {
#ifdef _WIN32
            SetHandleInformation((HANDLE)s, HANDLE_FLAG_INHERIT, 0);
#else
            fcntl(s, F_SETFD, FD_CLOEXEC);
#endif
        }
        mu_unlock(&spawn_mu);
        if (s == RT_NO_SOCK) {
            if (net_is_again(e)) return ST_OK;
            if (net_is_reset(e)) continue;      /* die Gegenseite hat schon aufgegeben */
            return net_throw(l->target, net_what(e), e);
        }
        net_nonblocking(s);
#ifdef SO_NOSIGPIPE
        int one = 1;
        setsockopt(s, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one);
#endif
        net_addr_text(peer_text, peer_n, (struct sockaddr*)&peer);
        *result = s;
        return ST_OK;
    }
}

/* Warten mehrere Threads, nimmt jeder selbst an; welcher die nächste Verbindung bekommt, ist offen */
static int net_accept(rv* out, int64_t id, int64_t nanos) {
    RtNet* l = net_find(id);
    if (!l) return rt_internal("Socket is missing");
    int64_t end = net_deadline(nanos);
    /* wer auf Verbindungen wartet, hat seine Ausgabe vorher geschrieben (etwa die Adresse eines Servers) */
    out_flush();
    for (;;) {
        RtSock s;
        char peer[80];
        int st = net_accept_now(l, &s, peer, sizeof peer);
        if (st) return st;
        if (s != RT_NO_SOCK) return net_conn_object(out, s, peer, peer, NULL);
        int ready = 0;
        st = net_wait(l->s, 0, end, &ready);
        if (st) return st;
        if (!ready) {
            *out = rv_null();
            return ST_OK;
        }
    }
}

/* Mehr Bytes in den Puffer lesen, mit dem Recht zu lesen; *timeout nach Ablauf von end. Kommt
 * nichts Lesbares hinzu (angefangener Datensatz, Ende), ruft der Aufrufer erneut. */
static int net_fill(RtNet* c, int64_t want, int64_t end, int* timeout) {
    for (;;) {
        if (rt_mt) {
            int st = rt_cancel_point();
            if (st) return st;
        }
        if (c->fail) {
            char* what = c->fail;
            c->fail = NULL;
            c->eof = 1;
            int st = tls_throw(c->target, what);
            xfree(what);
            return st;
        }
        if (c->eof) return ST_OK;
        int got;
        if (c->tls) {
            unsigned char raw[16384];
            got = (int)recv(c->s, (char*)raw, (int)sizeof raw, 0);
            if (got > 0) {
                tls_feed(c, raw, got);
                return ST_OK;
            }
        } else {
            if (want < 1) want = 1;
            if (want > 65536) want = 65536;
            if (c->pos > 0 && c->in.n + want > c->in.cap) {
                tbuf_drop(&c->in, c->pos);
                c->pos = 0;
            }
            unsigned char* p = tbuf_room(&c->in, want);
            got = (int)recv(c->s, (char*)p, (int)want, 0);
            if (got > 0) {
                c->in.n += got;
                return ST_OK;
            }
        }
        int e = got < 0 ? net_errno() : 0;
        /* Ein Ende ohne close_notify gilt ebenfalls als Ende (R-13.84) */
        if (got == 0 || net_is_reset(e)) {
            c->eof = 1;
            return ST_OK;
        }
        if (!net_is_again(e)) return net_throw(c->target, net_what(e), e);
        int ready = 0;
        int st = net_wait(c->s, 0, end, &ready);
        if (st) return st;
        if (!ready) {
            *timeout = 1;
            return ST_OK;
        }
    }
}

static void net_consume(RtNet* c, int64_t n) {
    c->pos += n;
    if (c->pos >= c->in.n) c->pos = c->in.n = 0;
}

static rv net_byte_vec(const unsigned char* p, int64_t n) {
    return rv_obj(vec_of_bytes((const char*)p, n), F_OWN);
}

/* Die nächsten n Bytes des Puffers als Text, ohne end Bytes am Ende */
static rv net_take_text(RtNet* c, int64_t n, int64_t end) {
    Buf b = { 0 };
    buf_str(&b, "");
    utf8_lossy(&b, c->in.p + c->pos, n - end);
    net_consume(c, n);
    return buf_take(&b);
}

/* Bytes eines Arguments vom Typ Slice<byte> */
static void net_arg_bytes(Buf* b, rv d) {
    buf_str(b, "");
    if (d.tag == RT_OBJ || d.tag == RT_SLICE) {
        int64_t a, e;
        RObj* v = rt_span(d, &a, &e);
        vec_bytes_to(b, v, a, e, 1);
    }
}

enum { NET_BYTES, NET_LINE, NET_ALL };

/* Ein Lesevorgang mit dem Recht zu lesen; *out bleibt null nach Ablauf von end */
static int net_read_held(rv* out, RtNet* c, int what, int64_t max, int64_t nanos, int64_t end) {
    int64_t searched = 0;
    for (;;) {
        int64_t have = c->in.n - c->pos;
        const unsigned char* p = c->in.p + c->pos;
        if (what == NET_BYTES && (have > 0 || c->eof)) {
            int64_t n = max < have ? max : have;
            *out = net_byte_vec(p, n);
            net_consume(c, n);
            return ST_OK;
        }
        if (what == NET_LINE) {
            const unsigned char* lf = have > searched ? (const unsigned char*)memchr(p + searched, '\n', (size_t)(have - searched)) : NULL;
            if (lf) {
                int64_t n = lf - p;
                *out = net_take_text(c, n + 1, n > 0 && p[n - 1] == '\r' ? 2 : 1);
                return ST_OK;
            }
            searched = have;
        }
        if (what != NET_BYTES && c->eof) {
            if (what == NET_ALL || have > 0) *out = net_take_text(c, have, 0);
            return ST_OK;
        }
        /* Ohne eigene Zeitangabe gilt die Lesegrenze der Verbindung, je Warten neu gerechnet (R-13.142) */
        int64_t until = nanos < 0 && c->rlimit > 0 ? sync_deadline(c->rlimit) : end;
        int timeout = 0;
        int st = net_fill(c, what == NET_BYTES ? max : 65536, until, &timeout);
        if (st) return st;
        if (timeout) return nanos < 0 ? net_timeout(c) : ST_OK;
    }
}

static int net_read(rv* out, int64_t id, int what, int64_t max, int64_t nanos) {
    RtNet* c = net_find(id);
    if (!c) return rt_internal("Socket is missing");
    int64_t end = net_deadline(nanos);
    int got = 0;
    *out = rv_null();
    int st = net_take(c, &c->reading, end, &got);
    if (st || !got) return st;
    st = net_read_held(out, c, what, max, nanos, end);
    net_give(c, &c->reading);
    return st;
}

/* Ein Schreibvorgang; *ok = 0, wenn die Schreibrichtung zu Ende ist (R-13.75) */
static int net_write(RtNet* c, const char* p, int64_t n, int* ok) {
    int got = 0;
    *ok = 0;
    int st = net_take(c, &c->writing, INT64_MAX, &got);
    if (st) return st;
    if (c->write_open) st = c->tls ? tls_write(c, p, n, ok) : net_send_all(c->s, p, n, INT64_MAX, ok);
    net_give(c, &c->writing);
    /* Was der Lesende inzwischen zu senden bekam, durfte er nicht selbst senden */
    if (c->tls) tls_push(c);
    return st;
}

/* Das nächste Datagramm mit seinem Absender als Tupel, null nach Ablauf (R-13.77). Empfangen
 * mehrere Threads, bekommt jeder ein eigenes. */
static int net_receive(rv* out, RtNet* u, int64_t end) {
    unsigned char* data = (unsigned char*)xmalloc(65536);
    int st = ST_OK, ready = 1;
    *out = rv_null();
    while (!st && ready) {
        struct sockaddr_storage from;
        socklen_t len = sizeof from;
        int got = (int)recvfrom(u->s, (char*)data, 65536, 0, (struct sockaddr*)&from, &len);
        if (got >= 0) {
            char text[80];
            net_addr_text(text, sizeof text, (struct sockaddr*)&from);
            RAgg* a = agg_new(2);
            a->items[0] = net_byte_vec(data, got);
            a->items[1] = rt_str_c(text);
            *out = tup_of(a);
            break;
        }
        int e = net_errno();
        /* ein früheres Datagramm kam nicht an (Windows meldet das hier) */
        if (net_is_reset(e)) continue;
        if (net_is_again(e)) st = net_wait(u->s, 0, end, &ready);
        else st = net_throw(u->target, net_what(e), e);
    }
    xfree(data);
    return st;
}

static int net_send_to(RtNet* u, const char* ip, int64_t port, rv bytes) {
    Buf target = { 0 };
    net_target(&target, ip, port);
    struct addrinfo* res = NULL;
    int st = ST_OK;
    if (net_lookup(ip, port, SOCK_DGRAM, AI_NUMERICHOST, &res) != 0 || !res) {
        st = net_throw(target.p, "no address", 0);
        xfree(target.p);
        return st;
    }
    Buf b = { 0 };
    net_arg_bytes(&b, bytes);
    while (!st) {
        if (sendto(u->s, b.p, (int)b.n, 0, res->ai_addr, (int)res->ai_addrlen) >= 0) break;
        int e = net_errno(), ready = 0;
        if (net_is_again(e)) st = net_wait(u->s, 1, INT64_MAX, &ready);
        else st = net_throw(target.p, net_what(e), e);
    }
    freeaddrinfo(res);
    xfree(b.p);
    xfree(target.p);
    return st;
}

/* Dns::resolve: die Adressen in der Reihenfolge des Systems ohne Doppelte (R-13.71) */
static int net_resolve(rv* out, const char* host) {
    net_init();
    struct addrinfo* res = NULL;
    if (net_lookup(host, -1, SOCK_STREAM, 0, &res) != 0) return net_throw(host, "no address", 0);
    RObj* v = rt_vec_new(4);
    char seen[16][64];
    int nseen = 0;
    for (struct addrinfo* ai = res; ai; ai = ai->ai_next) {
        char ip[64] = "";
        if (ai->ai_family == AF_INET6) inet_ntop(AF_INET6, (void*)&((struct sockaddr_in6*)ai->ai_addr)->sin6_addr, ip, sizeof ip);
        else if (ai->ai_family == AF_INET) inet_ntop(AF_INET, (void*)&((struct sockaddr_in*)ai->ai_addr)->sin_addr, ip, sizeof ip);
        else continue;
        int dup = 0;
        for (int i = 0; i < nseen; i++)
            if (!strcmp(seen[i], ip)) dup = 1;
        if (dup) continue;
        if (nseen < 16) strcpy(seen[nseen++], ip);
        rt_vec_push(v, rt_str_c(ip));
    }
    freeaddrinfo(res);
    *out = rv_obj(v, F_OWN);
    return ST_OK;
}

#include "cres_tls.h"

static int native_net(rv* out, const char* name, rv* args) {
#define NN(x) (!strcmp(name, x))
    int named = NN("connect") || NN("listen") || NN("bindUdp");
    if (named || NN("resolve")) {
        int st = net_host_check(args[0], named ? args[1].v.i : -1);
        if (st) return st;
        const char* host = rt_s(args[0])->data;
        if (!named) return net_resolve(out, host);
        if (NN("connect")) return net_connect(out, host, args[1].v.i, args[2].v.i);
        return net_bind(out, host, args[1].v.i, NN("bindUdp"));
    }
    int64_t id = args[0].v.i;
    if (NN("accept")) return net_accept(out, id, args[1].v.i);
    if (NN("reader")) {
        rv a[1];
        a[0] = rv_i64(id);
        return rt_std_new(out, "cres.net.TcpReader", 1, a);
    }
    if (NN("writer")) {
        rv a[3];
        a[0] = rv_i64(id);
        a[1] = rv_bool(args[1].v.i != 0);
        a[2] = rt_str_from(rt_s(args[2])->data, rt_s(args[2])->len);
        return rt_std_new(out, "cres.net.TcpWriter", 3, a);
    }
    if (NN("read")) return net_read(out, id, NET_BYTES, args[1].v.i, args[2].v.i);
    if (NN("readLine")) return net_read(out, id, NET_LINE, 0, args[1].v.i);
    if (NN("readAll")) return net_read(out, id, NET_ALL, 0, -1);
    RtNet* c = net_find(id);
    if (NN("atEnd")) {
        int ended = 1;
        if (c) {
            mu_lock(&c->mu);
            ended = c->ended;
            mu_unlock(&c->mu);
        }
        *out = rv_bool(ended);
        return ST_OK;
    }
    if (NN("target")) {
        *out = rt_str_c(c && c->target ? c->target : "");
        return ST_OK;
    }
    *out = rv_void();
    if (NN("closeEnd")) return c ? net_close_end(c, args[1].v.i != 0) : ST_OK;
    if (NN("close")) {
        net_free(id);
        return ST_OK;
    }
    if (!c) return rt_internal("Socket is missing");
    if (NN("address")) {
        char text[80];
        if (args[1].v.i) {
            /* gemerkt: Das System nennt sie nicht mehr, wenn die Gegenseite abgebrochen hat */
            snprintf(text, sizeof text, "%s", c->peer);
        } else {
            struct sockaddr_storage sa;
            socklen_t len = sizeof sa;
            if (getsockname(c->s, (struct sockaddr*)&sa, &len) != 0) {
                int e = net_errno();
                return net_throw(c->target, net_what(e), e);
            }
            net_addr_text(text, sizeof text, (struct sockaddr*)&sa);
        }
        *out = rt_str_c(text);
        return ST_OK;
    }
    if (NN("setReadLimit")) {
        c->rlimit = args[1].v.i > 0 ? args[1].v.i : 0;
        return ST_OK;
    }
    if (NN("readLimit")) {
        *out = rv_i64(c->rlimit);
        return ST_OK;
    }
    if (NN("write") || NN("writeText")) {
        int ok = 0, st;
        rv d = args[1];
        if (d.tag == RT_STR) {
            st = net_write(c, rt_s(d)->data, rt_s(d)->len, &ok);
        } else {
            Buf b = { 0 };
            net_arg_bytes(&b, d);
            st = net_write(c, b.p, b.n, &ok);
            xfree(b.p);
        }
        *out = rv_bool(ok);
        return st;
    }
    if (NN("sendTo")) return net_send_to(c, rt_s(args[1])->data, args[2].v.i, args[3]);
    if (NN("receive")) return net_receive(out, c, net_deadline(args[1].v.i));
#undef NN
    return rt_internal("cres.net");
}

/* Ende von main mit Threads: warten, bis alle geendet haben (R-16.20). Nach einem Programmfehler in
 * irgendeinem Thread endet das Programm hier mit seiner Meldung (R-16.6). */
static void sync_end_main(void) {
    mu_lock(&sync_mu);
    (void)sync_finish(&sync_main);
    for (;;) {
        if (RT_LD32(&rt_cancel)) sync_watch();
        if (sync_alive == 0) break;
        cv_wait(&sync_cv, &sync_mu, -1);
    }
    mu_unlock(&sync_mu);
}

/* M52: Unter CRES_SANITIZE (T-8.7) gibt der Thread von main am Ende seine threadlokalen Puffer
 * frei. Er endet vor dem Programm; was nur er erreicht, meldete LeakSanitizer sonst als Leck. */
#ifdef CRES_SANITIZE
static void tls_release(void) {
    rt_trace_free(rt_trace_take());
    xfree(temps);
    temps = NULL;
    captemps = 0;
    ntemps = 0;
}

/* Voreinstellungen der Sanitizer (die Umgebungsvariablen ASAN_OPTIONS usw. gehen vor): ein
 * Befund beendet das Programm mit Exit-Code 99, damit die Werkzeuge ihn von einem Programmfehler
 * (2) unterscheiden. Der falsche Stapel für Rücksprünge bleibt aus: Die Tiefenprüfung des
 * Releasemodus misst die Adressen des echten Stapels (M31). */
const char* __asan_default_options(void) {
    return "exitcode=99:detect_stack_use_after_return=0";
}
const char* __lsan_default_options(void) {
    return "exitcode=99";
}
const char* __ubsan_default_options(void) {
    return "exitcode=99:print_stacktrace=1";
}
const char* __tsan_default_options(void) {
    return "exitcode=99:halt_on_error=1";
}
#endif

static void run_main_body(MainArgs* m);

static void run_main(MainArgs* m) {
    run_main_body(m);
#ifdef CRES_SANITIZE
    tls_release();
#endif
}

#ifdef _WIN32
/* Zerlegt die Kommandozeile wie die C-Laufzeit von Windows: argv gäbe es nur in der Codeseite des
 * Systems, und CommandLineToArgvW behandelt zwei Anführungszeichen hintereinander anders. */
static void split_command_line(const wchar_t* p, RObj* v) {
    /* das Programm selbst: Anführungszeichen fassen zusammen, Rückstriche bedeuten nichts */
    for (int quoted = 0; *p && (quoted || (*p != L' ' && *p != L'\t')); p++)
        if (*p == L'"') quoted = !quoted;
    wchar_t* arg = (wchar_t*)xmalloc(sizeof(wchar_t) * (wcslen(p) + 1));
    for (;;) {
        while (*p == L' ' || *p == L'\t') p++;
        if (!*p) break;
        size_t n = 0;
        for (int quoted = 0; *p && (quoted || (*p != L' ' && *p != L'\t'));) {
            size_t bs = 0;
            while (*p == L'\\') { p++; bs++; }
            if (*p != L'"') {
                while (bs-- > 0) arg[n++] = L'\\';
                /* hinter den Rückstrichen kann das Argument zu Ende sein */
                if (*p && (quoted || (*p != L' ' && *p != L'\t'))) arg[n++] = *p++;
                continue;
            }
            /* vor einem Anführungszeichen steht jeder zweite Rückstrich für einen */
            for (size_t i = 0; i < bs / 2; i++) arg[n++] = L'\\';
            p++;
            if (bs % 2) {
                arg[n++] = L'"';
            } else if (quoted && *p == L'"') {
                arg[n++] = L'"';
                p++;
            } else {
                quoted = !quoted;
            }
        }
        arg[n] = 0;
        char* u = w2u8(arg);
        rt_vec_push(v, rt_str_c(u));
        xfree(u);
    }
    xfree(arg);
}
#endif

/* Argumente von main als Text; was darin kein Text ist, wird U+FFFD (R-12.8) */
static RObj* main_args(MainArgs* m) {
    RObj* v = rt_vec_new(m->argc);
#ifdef _WIN32
    split_command_line(GetCommandLineW(), v);
#else
    for (int i = 1; i < m->argc; i++) rt_vec_push(v, sys_text(m->argv[i]));
#endif
    return v;
}

static void run_main_body(MainArgs* m) {
    /* R-15.12: im Debugmodus alle C-Bibliotheken vor main laden */
    if (rt_native_load && rt_native_load() != ST_OK) {
        put_fatal_line(fatal_name, fatal_msg, NULL);
        fflush(stderr);
        m->exit = 2;
        return;
    }
    RObj* v = main_args(m);
    rv ret = rv_void();
    int st = m->body(&ret, rv_obj(v, F_OWN));
    if (rt_mt) sync_end_main();
    /* R-12.9: Was das Programm ausgegeben hat, ist vor seinem Ende geschrieben */
    out_flush();
    if (st == ST_OK) st = out_check();
    if (st == ST_OK) {
        m->exit = rt_is_int_tag(ret.tag) ? (int32_t)w_of(ret).lo : 0;
    } else if (st == ST_THROW) {
        rv ex = rt_take_exc();
        /* M52: genommen, denn describe() darf selbst werfen und ersetzt dann rt_exc_trace */
        RTrace t = rt_trace_take();
        rv msg;
        int d = rt_describe(&msg, ex);
        const char* name = (ex.tag == RT_OBJ && ((RObj*)ex.v.p)->cls) ? ((RObj*)ex.v.p)->cls->name : "";
        RStr* ms = rt_s(msg);
        Buf line = { 0 };
        buf_fmt(&line, "%s: ", name);
        buf_add(&line, ms->data, ms->len);
        buf_str(&line, "\n");
        std_write(1, line.p, line.n);
        xfree(line.p);
        print_trace(t);
        rt_trace_free(t);
        rt_drop(msg);
        m->exit = 1;
        /* R-9.14, R-9.15: ein Programmfehler in describe() oder im Destruktor der Exception */
        st = d | rt_drop(ex);
    } else {
        m->exit = 0;
    }
    if (st == ST_FATAL) {
        put_fatal(fatal_name, fatal_msg, NULL, fatal_trace);
        m->exit = 2;
    }
    out_flush();
    fflush(stderr);
}

#ifdef _WIN32
/* CRES_PROFILE=DATEI: Stichproben des Befehlszählers (1 ms) als Adressen relativ zum Modul; je Zeile
 * der Befehlszähler und bis zu sieben Aufrufer (aus den Abwicklungsdaten des Moduls), mit
 * CRES_PROFILE_DEPTH=N bis zu N (M19) */
static volatile int prof_stop = 0;
static HANDLE prof_target;
static DWORD WINAPI prof_thread(LPVOID p) {
    FILE* f = open_file((const char*)p, FM_WRITE);
    if (!f) return 0;
    const char* dp = getenv("CRES_PROFILE_DEPTH");
    int depth = dp ? atoi(dp) : 7;
    if (depth < 0) depth = 0;
    if (depth > 64) depth = 64;
    uintptr_t base = (uintptr_t)GetModuleHandleA(NULL);
    timeBeginPeriod(1);
    while (!prof_stop) {
        Sleep(1);
        if (SuspendThread(prof_target) == (DWORD)-1) break;
        CONTEXT c;
        memset(&c, 0, sizeof c);
        c.ContextFlags = CONTEXT_FULL;
        /* erst nach ResumeThread schreiben: der angehaltene Thread kann eine Sperre der
         * C-Bibliothek halten (M19) */
        DWORD64 fr[65];
        int nfr = 0;
        if (GetThreadContext(prof_target, &c)) {
            fr[nfr++] = c.Rip - base;
            for (int k = 0; k < depth; k++) {
                DWORD64 ib = 0;
                PRUNTIME_FUNCTION fe = RtlLookupFunctionEntry(c.Rip, &ib, NULL);
                if (!fe) {
                    c.Rip = *(DWORD64*)c.Rsp;
                    c.Rsp += 8;
                } else {
                    PVOID hd = NULL;
                    DWORD64 ef = 0;
                    RtlVirtualUnwind(UNW_FLAG_NHANDLER, ib, c.Rip, fe, &c, &hd, &ef, NULL);
                }
                if (c.Rip < base || c.Rip - base > 0x10000000) break;
                fr[nfr++] = c.Rip - base;
            }
        }
        ResumeThread(prof_target);
        for (int k = 0; k < nfr; k++) fprintf(f, k ? " %llx" : "%llx", (unsigned long long)fr[k]);
        if (nfr) fputc('\n', f);
    }
    fclose(f);
    return 0;
}

static DWORD WINAPI main_thread(LPVOID p) {
    run_main((MainArgs*)p);
    return 0;
}
#else
static void* main_thread(void* p) {
    run_main((MainArgs*)p);
    return NULL;
}
#endif

/* M52: Nach einem Programmfehler (Exit-Code 1 oder 2) prüft LeakSanitizer nicht; ob dann noch
 * aufgeräumt wird, legt M52 nicht fest. _exit überspringt die Prüfung am Ende (atexit). */
static int main_end(int code) {
    proc_kill_all();
#ifndef _WIN32
    /* R-12.9: Der Aufrufer sieht nur die niedrigen 8 Bit; sind sie 0, obwohl main etwas anderes
     * lieferte, soll das nicht als Erfolg gelten */
    if (code != 0 && (code & 0xff) == 0) code = 1;
#endif
#ifdef CRES_SANITIZE
    if (code != 0) {
        out_flush();
        fflush(stderr);
        _exit(code);
    }
#endif
    return code;
}

/* eingebettete Hilfen als Funktionen (cres_rt.h) */
rv rv_view_f(rv v) { return rv_view(v); }
rv rv_uint_f(uint64_t v, uint8_t tag) { return rv_uint(v, tag); }
rv rv_bool_f(int b) { return rv_bool(b); }
int rv_truthy_f(rv v) { return rv_truthy(v); }
rv rn_box_f(int64_t v, uint8_t tag) { return rn_box(v, tag); }
rv rt_lit_f(RStr** cache, const char* s, int64_t len) { return rt_lit(cache, s, len); }
rv rt_promote_f(rv v) { return rt_promote(v); }
rv rt_temp_f(rv v) { return rt_temp(v); }
int rt_drop_f(rv v) { return rt_drop(v); }
int rt_trelease_f(int64_t mark, int st) { return rt_trelease(mark, st); }
rv rt_copy_var_f(rv* cell) { return rt_copy_var(cell); }
rv rt_transfer_var_f(rv* cell) { return rt_transfer_var(cell); }
rv rt_own_str_f(rv v) { return rt_own_str(v); }
int rt_check_lock_f(RObj* o, int mutable, int line) { return rt_check_lock(o, mutable, line); }
RObj* rt_ref_obj_f(rv v) { return rt_ref_obj(v); }
int rt_scope_drop_f(int st, rv* vars, int n) { return rt_scope_drop(st, vars, n); }
int rt_equal_f(int* out, rv a, rv b) { return rt_equal(out, a, b); }
int rt_compare_f(int* out, rv a, rv b) { return rt_compare(out, a, b); }
int rt_arith_f(rv* out, int op, rv a, rv b) { return rt_arith(out, op, a, b); }
int rt_index_f(rv* out, rv obj, rv idx) { return rt_index(out, obj, idx); }
int rt_index_slot_f(rv** out, rv obj, rv idx) { return rt_index_slot(out, obj, idx); }
int rt_member_len_f(rv* out, rv obj, int bytes) { return rt_member_len(out, obj, bytes); }
rv rt_conv_num_f(rv v, uint8_t p) { return rt_conv_num(v, p); }
int rn_arith_f(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) { return rn_arith(out, op, a, b, tag); }
int rn_arith_u_f(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) { return rn_arith_u(out, op, a, b, tag); }
int rn_arith_rel_f(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) { return rn_arith_rel(out, op, a, b, tag); }
int rn_arith_u_rel_f(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) { return rn_arith_u_rel(out, op, a, b, tag); }
int rn_len_f(int64_t* out, rv obj, int bytes) { return rn_len(out, obj, bytes); }
int rn_index_k_f(int64_t* out, rv obj, int64_t i, uint8_t k) { return rn_index_k(out, obj, i, k); }
int rn_index_fk_f(double* out, rv obj, int64_t i, uint8_t k) { return rn_index_fk(out, obj, i, k); }
int rn_index_ref_f(rv** out, rv obj, int64_t i) { return rn_index_ref(out, obj, i); }
int rn_set_index_k_f(rv obj, int64_t i, rv val, uint8_t k) { return rn_set_index_k(obj, i, val, k); }
int rt_bm_push_f(rv* out, rv recv, rv x) { return rt_bm_push(out, recv, x); }
int rn_push_k_f(rv recv, rv x, uint8_t k) { return rn_push_k(recv, x, k); }

int rt_main(int argc, char** argv, int (*body)(rv*, rv), int release) {
    mono_start();
    numeric_start();
    rt_release = release;
    rt_exc = rv_null();
    if (getenv("CRES_NOFREE")) rt_nofree = 1;
#ifdef _WIN32
    mem_spare = VirtualAlloc(NULL, MEM_SPARE, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    _setmode(_fileno(stdout), _O_BINARY);
    _setmode(_fileno(stderr), _O_BINARY);
    _setmode(_fileno(stdin), _O_BINARY);
    std_con[0].h = console_of(STD_OUTPUT_HANDLE);
    std_con[1].h = console_of(STD_ERROR_HANDLE);
    con_input = console_of(STD_INPUT_HANDLE);
#else
    /* Fehlt einer der drei Ströme, bekäme sonst die nächste geöffnete Datei oder Verbindung seine
     * Nummer, und print schriebe hinein (R-13.21) */
    for (int fd = 0; fd < 3; fd++)
        if (fcntl(fd, F_GETFD) < 0 && open("/dev/null", O_RDWR) < 0) break;
    /* V-13.56: Schreiben in eine geschlossene Pipe oder Verbindung ist ein Fehler, kein Signal */
    signal(SIGPIPE, SIG_IGN);
    out_tty = isatty(1);
#endif
    static char outbuf[1 << 16];
    setvbuf(stdout, outbuf, _IOFBF, sizeof outbuf);
    MainArgs m;
    m.argc = argc;
    m.argv = argv;
    m.body = body;
    m.exit = 0;
    /* CRES_MAINTHREAD: ohne eigenen Stack laufen (für Profiler, die nur den Hauptthread sehen) */
    if (getenv("CRES_MAINTHREAD")) {
        run_main(&m);
        return main_end(m.exit);
    }
#ifdef _WIN32
    HANDLE h = CreateThread(NULL, (SIZE_T)1 << 31, main_thread, &m, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL);
    if (!h) {
        run_main(&m);
    } else {
        HANDLE ph = NULL;
        const char* prof = getenv("CRES_PROFILE");
        if (prof) {
            prof_target = h;
            ph = CreateThread(NULL, 0, prof_thread, (LPVOID)prof, 0, NULL);
        }
        WaitForSingleObject(h, INFINITE);
        if (ph) {
            prof_stop = 1;
            WaitForSingleObject(ph, INFINITE);
        }
        CloseHandle(h);
    }
#else
    pthread_attr_t a;
    pthread_attr_init(&a);
    pthread_attr_setstacksize(&a, (size_t)1 << 31);
    pthread_t t;
    if (pthread_create(&t, &a, main_thread, &m) != 0) run_main(&m);
    else pthread_join(t, NULL);
#endif
    return main_end(m.exit);
}

/* ================================================================ C-Anbindung (Kapitel 15)
 *
 * Der erzeugte Code ruft C-Funktionen über eigene Hüllfunktionen auf (eine je Methode einer
 * extern-Klasse). Im Releasemodus ruft die Hülle die Funktion direkt auf, und die Bibliothek
 * wird beim Bauen gebunden; im Debugmodus lädt das Programm vor main alle Bibliotheken und
 * löst alle Symbole auf (R-15.12, V-15.5). Diese Hilfen wandeln Werte um und melden Fehler
 * als NativeError (R-15.11).
 */

int (*rt_native_load)(void) = NULL;

#ifndef _WIN32
#include <dlfcn.h>
#endif

static int native_exists(const char* path) {
#ifdef _WIN32
    wchar_t* w = u8w(path);
    DWORD a = GetFileAttributesW(w);
    xfree(w);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
#else
    struct stat s;
    return stat(path, &s) == 0 && S_ISREG(s.st_mode);
#endif
}

/* Eine mitgebaute Bibliothek mit C++-Quellen meldet Exceptions, die sie verlassen, an die
 * Laufzeit (R-15.31) */
static void native_cpp_init(void* f) {
    if (f) ((void (*)(void (*)(const char*, const char*)))f)(rt_native_cpp_fail);
}

static void* native_open_path(const char* path, char** err) {
#ifdef _WIN32
    wchar_t* w = u8w(path);
    HMODULE h = LoadLibraryW(w);
    DWORD code = h ? 0 : GetLastError();
    xfree(w);
    if (!h) {
        Buf b = { 0 };
        buf_fmt(&b, "error %lu", (unsigned long)code);
        /* ERROR_MOD_NOT_FOUND, obwohl es die Datei gibt: Es fehlt eine DLL, die sie braucht */
        if (code == 126 && native_exists(path)) {
            buf_str(&b, "; a DLL that it needs was not found, binPaths in nativeLibraries names directories with DLLs");
        }
        *err = b.p;
        return NULL;
    }
    native_cpp_init((void*)GetProcAddress(h, "cres_cpp_init"));
    return (void*)h;
#else
    void* h = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!h) {
        const char* e = dlerror();
        Buf b = { 0 };
        buf_str(&b, e ? e : "unknown error");
        *err = b.p;
        return NULL;
    }
    native_cpp_init(dlsym(h, "cres_cpp_init"));
    return h;
#endif
}

/* Schreibt den Ordner dir und / nach p; "" ist der Ordner des Programms: Dort liegt eine Bibliothek
 * mit shared: true (R-15.20) */
static void native_lib_dir(Buf* p, const char* dir) {
    if (*dir) {
        buf_str(p, dir);
    } else {
        executable_path(p);
        while (p->n > 0 && p->p[p->n - 1] != '/') p->n--;
        if (p->n > 0) p->n--;
    }
    buf_str(p, "/");
}

/* Lädt die Bibliothek lib (Dateiname file): zuerst in den Ordnern dirs (nativePaths, R-15.4),
 * dann über die Suche des Systems. NULL mit NativeError, wenn das nicht gelingt. */
void* rt_native_open(const char* lib, const char* file, const char* const* dirs, int ndirs) {
    for (int i = 0; i < ndirs; i++) {
        Buf p = { 0 };
        native_lib_dir(&p, dirs[i]);
        buf_str(&p, file);
        if (native_exists(p.p)) {
            char* err = NULL;
            void* h = native_open_path(p.p, &err);
            if (h) {
                xfree(p.p);
                return h;
            }
            rt_fatal("NativeError", "Cannot load C library \"%s\" (%s): %s", lib, p.p, err);
            xfree(err);
            xfree(p.p);
            return NULL;
        }
        xfree(p.p);
    }
    char* err = NULL;
    void* h = native_open_path(file, &err);
    if (!h) {
        rt_fatal("NativeError", "Cannot load C library \"%s\" (%s): %s", lib, file, err);
        xfree(err);
    }
    return h;
}

/* ---------------------------------------------------------------- M35: wählbare Dateinamen
 * und optionale Bibliotheken (R-15.21, R-15.22) */
static RtMutex native_mu = RT_MUTEX_INIT;
static RtNativeLib* native_optional = NULL;

/* Versucht die Dateinamen der Reihe nach, jeden erst in den Ordnern aus dirs, dann über die
 * Suche des Systems; die erste Datei, die sich laden lässt, gilt. Ohne Erfolg NULL und in
 * *problem die Meldung. */
static void* native_open_any(RtNativeLib* l, char** problem) {
    char* err = NULL;
    Buf tried = { 0 };
    for (int f = 0; f < l->nfiles; f++) {
        void* h = NULL;
        Buf p = { 0 };
        for (int d = 0; d < l->ndirs && !h; d++) {
            p.n = 0;
            native_lib_dir(&p, l->dirs[d]);
            buf_str(&p, l->files[f]);
            if (native_exists(p.p)) {
                if (err) { xfree(err); err = NULL; }
                h = native_open_path(p.p, &err);
            }
        }
        if (!h) {
            p.n = 0;
            buf_str(&p, l->files[f]);
            char* first = err;
            err = NULL;
            h = native_open_path(p.p, &err);
            if (!h && first && strchr(first, ';')) {
                /* der Hinweis auf eine fehlende DLL gilt der Datei, die es gibt */
                xfree(err);
                err = first;
            } else if (first) {
                xfree(first);
            }
        }
        if (h) {
            l->file = p.p;
            if (err) xfree(err);
            if (tried.p) xfree(tried.p);
            return h;
        }
        if (p.p) xfree(p.p);
        if (tried.p) buf_str(&tried, ", ");
        buf_str(&tried, l->files[f]);
    }
    Buf m = { 0 };
    buf_fmt(&m, "Cannot load C library \"%s\" (%s): %s", l->name, tried.p ? tried.p : "", err ? err : "unknown error");
    *problem = m.p;
    if (err) xfree(err);
    if (tried.p) xfree(tried.p);
    return NULL;
}

/* Lädt die Bibliothek und löst alle Symbole auf; state wird 1 oder 2 (mit problem) */
static void native_lib_load(RtNativeLib* l) {
    mu_lock(&native_mu);
    if (RT_LDACQ32(&l->state) == 0) {
        char* problem = NULL;
        void* h = native_open_any(l, &problem);
        for (int i = 0; h && i < l->nsyms && !problem; i++) {
#ifdef _WIN32
            void* f = (void*)GetProcAddress((HMODULE)h, l->syms[i]);
#else
            void* f = dlsym(h, l->syms[i]);
#endif
            if (!f) {
                Buf m = { 0 };
                buf_fmt(&m, "Symbol %s not found in C library \"%s\" (%s)", l->syms[i], l->name, l->file ? l->file : "");
                problem = m.p;
            } else {
                *l->slots[i] = f;
            }
        }
        l->handle = h;
        l->problem = problem;
        /* M52: mit Release, denn rt_native_lazy liest state ohne native_mu */
        RT_STREL32(&l->state, problem ? 2 : 1);
    }
    mu_unlock(&native_mu);
}

/* Bibliothek mit files, die nicht optional ist: vor main laden (R-15.12); Programmfehler sonst */
int rt_native_load_lib(RtNativeLib* l) {
    native_lib_load(l);
    if (RT_LDACQ32(&l->state) != 1) return rt_fatal("NativeError", "%s", l->problem);
    return ST_OK;
}

/* hinten anhängen: native_lib_query fragt in der Reihenfolge der Deklarationen */
void rt_native_register(RtNativeLib* l) {
    RtNativeLib** end = &native_optional;
    while (*end) end = &(*end)->next;
    l->next = NULL;
    *end = l;
}

/* Vor dem Aufruf von fn in einer optionalen Bibliothek: beim ersten Mal laden */
int rt_native_lazy(RtNativeLib* l, const char* fn) {
    int state = RT_LDACQ32(&l->state);
    if (state == 0) {
        native_lib_load(l);
        state = RT_LDACQ32(&l->state);
    }
    if (state == 1) return ST_OK;
    return rt_fatal("NativeError", "%s cannot be called: the optional C library \"%s\" is not available (%s)", fn, l->name, l->problem);
}

/* NativeLibrary::isAvailable, problem und file (R-13.97) */
static int native_lib_query(rv* out, rv* args, int what) {
    const char* name = rt_s(args[0])->data;
    RtNativeLib* l = NULL;
    int ok = 1;
    /* Zwei Projekte können eine Bibliothek dieses Namens haben: verfügbar, wenn es alle sind. Die
     * Datei ist die der ersten, die Meldung die der ersten, die fehlt. */
    for (RtNativeLib* x = native_optional; x && ok; x = x->next) {
        if (strcmp(x->name, name)) continue;
        if (RT_LDACQ32(&x->state) == 0) native_lib_load(x);
        ok = RT_LDACQ32(&x->state) == 1;
        if (!l || !ok) l = x;
    }
    if (!l) return rt_fatal("NativeError", "\"%s\" is not an optional C library of this program", name);
    if (what == 0) *out = rv_bool(ok);
    else if (what == 1) *out = ok ? rv_null() : rt_str_from(l->problem, (int64_t)strlen(l->problem));
    else *out = ok && l->file ? rt_str_from(l->file, (int64_t)strlen(l->file)) : rv_null();
    return ST_OK;
}

void* rt_native_sym(void* h, const char* lib, const char* name) {
#ifdef _WIN32
    void* f = (void*)GetProcAddress((HMODULE)h, name);
#else
    void* f = dlsym(h, name);
#endif
    if (!f) rt_fatal("NativeError", "Symbol %s not found in C library \"%s\"", name, lib);
    return f;
}

/* V-15.6: Ausgaben vor jedem Aufruf leeren. Mit mehreren Threads gilt der Thread bis
 * rt_native_done als außerhalb von Cres (R-16.6). */
void rt_native_flush(void) {
    out_flush();
    fflush(stderr);
    native_depth++;
    if (rt_mt) sync_input(1);
}

void rt_native_done(void) {
    if (rt_mt) sync_input(0);
    native_depth--;
}

/* Ende eines Aufrufs: ST_FATAL, wenn darin ein Rückruf gescheitert ist (R-15.28) */
int rt_native_end(void) {
    rt_native_done();
    if (native_cb_failed) {
        native_cb_failed = 0;
        return ST_FATAL;
    }
    return ST_OK;
}

/* R-16.6: Wer beim Programmfehler eines anderen Threads in C steckte, wird nach der Rückkehr
 * abgebrochen; das Ergebnis (etwa ein neues Handle) wird freigegeben. */
int rt_native_cancel(rv* ret) {
    int st = rt_cancel_point();
    if (!st) return ST_OK;
    rv r = *ret;
    *ret = rv_void();
    return rt_combine(st, rt_drop(r));
}

/* ---------------------------------------------------------------- Rückrufe (R-15.24 bis R-15.28)
 * C ruft eine Funktion des erzeugten Codes (Trampolin je Signatur) mit dem Kontext RtCb auf.
 * Scheitert der Rückruf, liefert er 0, jeder weitere Rückruf ebenso, und der umgebende Aufruf
 * der extern-Methode endet mit dem Programmfehler: Die Rahmen von C lassen sich nicht abwickeln. */

static void native_cb_fail(const char* msg) {
    rt_fatal("NativeError", "%s", msg);
    native_cb_failed = 1;
}

/* Func (R-15.25): der Funktionswert ist für die Dauer des Aufrufs geliehen */
void rt_native_cb_lend(RtCb* cb, rv f) {
    cb->f = f;
    cb->tid = sync_tid;
    cb->live = RT_CB_LIVE;
    cb->running = 0;
}

/* R-15.31: Eine C++-Exception hat die Funktion fn der Bibliothek verlassen; ihre Hülle (CppGuard)
 * hat sie gefangen und kehrt danach mit 0 zurück. Mit Native::callCb erfährt es der Interpreter
 * über seinen Handler unter der Nummer RT_CPP_FAILED, sonst endet der Aufruf mit dem Fehler. */
#define RT_CPP_FAILED (-4611686018427387904LL)

void rt_native_cpp_fail(const char* fn, const char* text) {
    Buf m = { 0 };
    buf_fmt(&m, "A C++ exception left %s", fn);
    if (text) {
        buf_str(&m, ": ");
        buf_str(&m, text);
    }
    if (dc_cb_on) {
        if (dc_cb_st == ST_OK) {
            if (rt_mt) sync_input(0);
            rv item;
            rv lv = rv_obj(rt_vec_new(1), F_OWN);
            int st = dyn_from(&item, rt_str_from(m.p, (int64_t)strlen(m.p)), 1);
            if (st == ST_OK) {
                rt_vec_push(rv_o(lv), item);
                rv hargs[3];
                rv r = rv_void();
                hargs[0] = dc_cb_state;
                hargs[1] = rv_i64(RT_CPP_FAILED);
                hargs[2] = rv_view(lv);
                st = rt_call_value(&r, dc_cb_handler, hargs);
                if (st == ST_OK) st = rt_drop(r);
            }
            dc_cb_st = native_cb_error(rt_combine(st, rt_drop(lv)));
            if (rt_mt) sync_input(1);
        }
    } else if (!native_cb_failed) {
        native_cb_fail(m.p);
    }
    xfree(m.p);
}
int rt_native_cb_enter(RtCb* cb) {
    if (native_depth <= 0) native_cb_foreign("called", 0);
    if (cb->tid != sync_tid) native_cb_foreign("called", 1);
    if (native_cb_failed) return 1;
    if (cb->live != RT_CB_LIVE) {
        native_cb_fail("C called a callback after its release or after the end of the call it was passed to");
        return 1;
    }
    cb->running++;
    if (rt_mt) sync_input(0);
    return 0;
}

static int native_cb_error(int st) {
    if (st == ST_THROW) {
        rv ex = rt_take_exc();
        rv msg;
        rt_describe(&msg, ex);
        const char* name = (ex.tag == RT_OBJ && ((RObj*)ex.v.p)->cls) ? ((RObj*)ex.v.p)->cls->name : "";
        rt_fatal("NativeError", "An exception left a callback from C: %s: %s", name, rt_s(msg)->data);
        rt_drop(msg);
        rt_drop(ex);
        st = ST_FATAL;
    }
    return st;
}

/* Cres-Code, den C gerufen hat, ist zu Ende: Was ihn verlassen will, wird zum Programmfehler */
static int native_cb_result(int st) {
    st = native_cb_error(st);
    if (st != ST_OK) native_cb_failed = 1;
    return st;
}

/* Gibt den Funktionswert eines freigegebenen Rückrufs frei (R-15.26). Im Debugmodus bleibt der
 * Kontext stehen, damit ein später Aufruf auffällt; unter einem Sanitizer wird er freigegeben
 * (M52), AddressSanitizer meldet einen späten Aufruf selbst. */
static int native_cb_end(RtCb* cb) {
    int st = native_cb_result(rt_drop(cb->f));
#ifdef CRES_SANITIZE
    xfree(cb);
#else
    if (rt_release) xfree(cb);
#endif
    return st;
}

/* Nach einem Fehler läuft kein Cres-Code mehr (R-15.28): Was ein freigegebener Rückruf erfasst hat,
 * bleibt stehen. Über diese Liste ist es erreichbar, sonst meldete LeakSanitizer es als Leck. */
static RtCb* native_cb_lost = NULL;

static void native_cb_lose(RtCb* cb) {
    mu_lock(&native_mu);
    cb->next = native_cb_lost;
    native_cb_lost = cb;
    mu_unlock(&native_mu);
}

/* Ende eines Laufs; liefert, ob er gelungen ist. Hat C den Rückruf unterdessen freigegeben, endet
 * der Funktionswert mit dem letzten Lauf (R-15.26). */
int rt_native_cb_leave(RtCb* cb, int st) {
    st = native_cb_result(st);
    cb->running--;
    if (cb->live != RT_CB_LIVE && cb->running == 0) {
        if (st == ST_OK) st = native_cb_end(cb);
        else native_cb_lose(cb);
    }
    out_flush();
    fflush(stderr);
    if (rt_mt) sync_input(1);
    return st;
}

/* own Func (R-15.26): C hält den Funktionswert bis release */
RtCb* rt_native_cb_own(rv f) {
    RtCb* cb = (RtCb*)xmalloc(sizeof(RtCb));
    rt_native_cb_lend(cb, f);
    return cb;
}

void rt_native_cb_release(void* ctx) {
    RtCb* cb = (RtCb*)ctx;
    if (native_depth <= 0) native_cb_foreign("released", 0);
    if (cb->tid != sync_tid) native_cb_foreign("released", 1);
    if (cb->live != RT_CB_LIVE) {
        if (!native_cb_failed) native_cb_fail("C released a callback more than once");
        return;
    }
    cb->live = 0;
    if (cb->running > 0) return;    /* das Ende des Laufs gibt ihn frei (R-15.26) */
    if (native_cb_failed) {
        native_cb_lose(cb);
        return;
    }
    if (rt_mt) sync_input(0);
    native_cb_end(cb);
    out_flush();
    fflush(stderr);
    if (rt_mt) sync_input(1);
}

/* const char* aus C als string (kopiert); NULL nur bei string? */
int rt_native_cb_str(rv* out, const char* s, int nullable) {
    if (!s) {
        *out = rv_null();
        if (nullable) return ST_OK;
        return rt_fatal("NativeError", "C passed NULL instead of a string to a callback");
    }
    int64_t n = (int64_t)strlen(s);
    if (!utf8_valid((const unsigned char*)s, n)) {
        *out = rv_null();
        return rt_fatal("NativeError", "C passed a string that is not valid UTF-8 to a callback");
    }
    *out = rt_str_from(s, n);
    return ST_OK;
}

/* Zeiger und Länge aus C als byte[] (kopiert) */
rv rt_native_cb_bytes(const uint8_t* p, size_t n) {
    return rv_obj(vec_of_bytes(p ? (const char*)p : "", p ? (int64_t)n : 0), F_OWN);
}

/* R-15.7: string als UTF-8 mit abschließender 0; U+0000 im Text ist ein NativeError */
int rt_native_str(const char** out, rv v, const char* param, const char* fn) {
    RStr* s = rt_s(v);
    if ((int64_t)strlen(s->data) != s->len) {
        return rt_fatal("NativeError", "The string argument %s of %s contains the character U+0000", param, fn);
    }
    *out = s->data;
    return ST_OK;
}

/* R-15.8: Rückgabe const char*: kopieren; NULL nur bei string? */
int rt_native_ret_str(rv* out, const char* s, int nullable, const char* fn) {
    if (!s) {
        if (nullable) {
            *out = rv_null();
            return ST_OK;
        }
        return rt_fatal("NativeError", "%s returned NULL instead of a string", fn);
    }
    int64_t n = (int64_t)strlen(s);
    if (!utf8_valid((const unsigned char*)s, n)) {
        return rt_fatal("NativeError", "%s returned a string that is not valid UTF-8", fn);
    }
    *out = rt_str_from(s, n);
    return ST_OK;
}

/* R-15.9: byte[] als Zeiger und Länge; der Puffer ist eine Kopie, bei mut wird er nach dem
 * Aufruf zurückgeschrieben (rt_native_bytes_end) */
static uint8_t native_empty[1];

uint8_t* rt_native_bytes(rv v, size_t* len) {
    RObj* o = rv_o(v);
    int64_t n = o->len;
    *len = (size_t)n;
    if (n == 0) return native_empty;
    uint8_t* b = (uint8_t*)xmalloc((size_t)n);
    if (rt_ek_width(o->ek) == 1 && o->ek) memcpy(b, o->slots, (size_t)n);
    else for (int64_t i = 0; i < n; i++) b[i] = (uint8_t)rt_vec_view(o, i).v.u;
    return b;
}

void rt_native_bytes_end(rv v, uint8_t* b, size_t len, int write) {
    if (b == native_empty) return;
    if (write) {
        RObj* o = rv_o(v);
        for (size_t i = 0; i < len && (int64_t)i < o->len; i++) rt_vec_put(o, (int64_t)i, rv_byte(b[i]));
    }
    xfree(b);
}

/* R-15.10: ein neues Handle-Objekt; NULL nur bei H? */
int rt_native_handle(rv* out, const RClass* c, void* p, int nullable, const char* fn) {
    if (!p) {
        if (nullable) {
            *out = rv_null();
            return ST_OK;
        }
        return rt_fatal("NativeError", "%s returned NULL instead of a handle", fn);
    }
    RObj* o = rt_obj_new(c, NULL, 0);
    o->native = p;
    *out = rv_obj(o, F_OWN);
    return ST_OK;
}

/* own H: der Besitz geht an C; das Objekt wird ohne Freigabefunktion aufgegeben */
int rt_native_give(rv v) {
    if (v.tag == RT_OBJ) rv_o(v)->native = NULL;
    return rt_drop(v);
}
