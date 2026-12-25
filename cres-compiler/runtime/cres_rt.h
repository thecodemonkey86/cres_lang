/* Laufzeit für den C-Codegenerator von cres-compiler (Meilenstein M6).
 *
 * Die Werte und Regeln folgen dem Debug-Interpreter von cresc (cres-interp, Referenz nach
 * R-12.3): Ein Wert (rv) trägt seine Art und bei Objekten die Besitzform am Verweis (own,
 * shared, weak, Borrow). Freigegeben wird ausdrücklich, wenn der Besitzer den Wert aufgibt
 * (V-7, R-12.11). Fehler laufen als Status durch die Aufrufe: 0 normal, 1 Exception
 * (rt_exc), 2 Programmfehler (rt_fatal_*); der erzeugte Code räumt seine Gültigkeitsbereiche
 * auf dem Weg nach außen auf.
 *
 * Portables C17 (MSVC, gcc, clang), ohne Erweiterungen.
 */
#ifndef CRES_RT_H
#define CRES_RT_H

#include <stdint.h>
#include <stddef.h>
#include <string.h>
#if defined(_M_X64) || defined(__x86_64__)
#include <emmintrin.h>
#define CRES_SSE2 1
#endif

/* ---------------------------------------------------------------- Threads (Kapitel 16)
 * Jeder Cres-Thread ist ein Thread des Betriebssystems. Was ein Thread allein benutzt (laufende
 * Exception, Programmfehler, Rahmen, Zwischenwerte, Speicherlisten), ist threadlokal. Geteilt
 * werden nur unveränderliche Werte mit Zähler (Strings, Tupel, Enum-Werte, Funktionswerte);
 * ihre Zähler sind atomar, sobald es mehr als einen Thread gibt (rt_mt). */
#if defined(_MSC_VER)
#include <intrin.h>
#define RT_TLS __declspec(thread)
#define RT_AINC(p) _InterlockedIncrement64((volatile __int64*)(p))
#define RT_ADEC(p) _InterlockedDecrement64((volatile __int64*)(p))
#else
#define RT_TLS __thread
#define RT_AINC(p) __atomic_add_fetch((p), 1, __ATOMIC_SEQ_CST)
#define RT_ADEC(p) __atomic_sub_fetch((p), 1, __ATOMIC_SEQ_CST)
#endif
/* M52: Lesen und Schreiben einer Stelle, die ein anderer Thread zugleich lesen oder ändern darf
 * (Zähler geteilter Strings, der Merker von rt_str_chars, rt_cancel, rt_depth_limit), und der
 * Zeiger eines Literals, den ein Thread anlegt und andere danach lesen (Release/Acquire). Unter
 * MSVC auf x64 ist ein volatile-Zugriff atomar und hat diese Ordnung (/volatile:ms); gcc und
 * clang bekommen ihre Atomics, damit ThreadSanitizer sie versteht. Auf x86 ist jeder davon ein
 * gewöhnliches mov. Unter MSVC sind die Zugriffe ohne Ordnung (RT_LD64 bis RT_ST32) gewöhnliche
 * Zugriffe wie vor M52: Ausgerichtet sind sie auf x64 atomar, und als volatile (auch als
 * __iso_volatile_*) hinderten sie den Optimierer in heißen Wegen; rt_owning liest den Zähler in
 * fast jedem Weg über Werte (chain_partition 5 %, sorted_tuples 3 % langsamer, über 8 Lagen).
 * rt_cancel ist selbst volatile und wird so weiter jedes Mal gelesen. */
#if defined(_MSC_VER)
#define RT_LD64(p) (*(p))
#define RT_ST64(p, x) (*(p) = (x))
#define RT_LD32(p) (*(p))
#define RT_ST32(p, x) (*(p) = (x))
#define RT_LDLIT(p) (*(struct RStr* volatile const*)(p))
#define RT_STLIT(p, x) (*(struct RStr* volatile*)(p) = (x))
#define RT_LDACQ32(p) (*(volatile const int*)(p))
#define RT_STREL32(p, x) (*(volatile int*)(p) = (x))
#else
#define RT_LD64(p) __atomic_load_n((p), __ATOMIC_RELAXED)
#define RT_ST64(p, x) __atomic_store_n((p), (x), __ATOMIC_RELAXED)
#define RT_LD32(p) __atomic_load_n((p), __ATOMIC_RELAXED)
#define RT_ST32(p, x) __atomic_store_n((p), (x), __ATOMIC_RELAXED)
#define RT_LDLIT(p) __atomic_load_n((p), __ATOMIC_ACQUIRE)
#define RT_STLIT(p, x) __atomic_store_n((p), (x), __ATOMIC_RELEASE)
#define RT_LDACQ32(p) __atomic_load_n((p), __ATOMIC_ACQUIRE)
#define RT_STREL32(p, x) __atomic_store_n((p), (x), __ATOMIC_RELEASE)
#endif
extern int rt_mt;                   /* es gab je mehr als einen Thread */
extern volatile int rt_cancel;      /* ein Programmfehler bricht alle Threads ab (R-16.6) */
extern int rt_max_depth;
extern int rt_depth_limit;          /* RT_MAX_DEPTH; 0, sobald rt_cancel gesetzt ist */
int rt_cancel_point(void);          /* Abbruchstelle: ST_FATAL, wenn dieser Thread abgebrochen wird */
extern RT_TLS int rt_shield;        /* > 0 in Destruktoren und finally-Blöcken: keine Abbruchstelle */
/* Zähler eines geteilten Werts erhöhen bzw. senken (liefert den neuen Stand) */
#define RT_RC_INC(p) do { if (rt_mt) (void)RT_AINC(p); else ++*(p); } while (0)
#define RT_RC_DEC(p) (rt_mt ? (int64_t)RT_ADEC(p) : --*(p))

/* ---------------------------------------------------------------- Status */
#define ST_OK 0
#define ST_THROW 1
#define ST_FATAL 2
/* nur im erzeugten Code innerhalb einer Funktion */
#define ST_RET 3
#define ST_BRK 4
#define ST_CONT 5

/* ---------------------------------------------------------------- Werte */
enum {
    RT_VOID, RT_NULL, RT_MOVED, RT_UNINIT,
    RT_BOOL, RT_CHAR, RT_BYTE,
    RT_I8, RT_I16, RT_I32, RT_I64, RT_U8, RT_U16, RT_U32, RT_U64, RT_F32, RT_F64,
    RT_STR,
    RT_OBJ,     /* Objekt oder Vektor (RObj) */
    RT_TUP,     /* Tupel: v.p die Elemente (rv*), x ihre Zahl (M50); eigene mit Kopf RAgg davor */
    RT_ENUM,    /* Enum-Wert ohne Daten: v.i Variante, x Typ */
    RT_ENUMD,   /* Enum-Wert mit Daten (RAgg) */
    RT_FUNC,    /* Funktionswert (RFun) */
    RT_SLICE,   /* Bereich eines Vektors: v.p Vektor, x Anfang, y Ende (siehe rt_span) */
    RT_PLACE    /* M40: Ort eines Grundwerts oder Strings (Ergebnis ref mut T): form 0: v.p zeigt
                 * auf den Platz (rv*); form 1: v.p ist ein kompakter Vektor, x und y die Position */
};

enum { F_OWN, F_SHARED, F_WEAK, F_BORROW, F_WEAKB /* geliehene Sicht auf einen weak-Verweis */ };

typedef struct rv {
    union {
        int64_t i;
        uint64_t u;
        double f;
        float f32;
        void* p;
    } v;
    int32_t x, y;
    union {
        struct { uint8_t tag, form; };
        uint64_t meta;      /* tag und form als ganzes Wort (M7, siehe rv_mk) */
    };
} rv;

typedef struct RStr {
    int64_t rc;      /* < 0: unvergänglich; RT_INTERNED: Literal, je Text genau ein Objekt */
    int64_t len;     /* Bytes */
    int64_t chars;   /* Zeichen; < 0: noch nicht gezählt */
    char data[];     /* UTF-8, mit 0 abgeschlossen */
} RStr;

#define RT_INTERNED (-2)

struct RClass;
struct RTy;

typedef struct RObj {
    const struct RClass* cls;   /* NULL: Vektor */
    int64_t rc;                 /* Anzahl der shared-Verweise */
    int32_t weak;               /* Anzahl der weak-Verweise (halten den Speicher) */
    int32_t lock;               /* 0 frei, n > 0 lesend, -1 schreibend (V-1) */
    uint8_t alive, dying, freed;
    uint8_t ek;                 /* M33: kompakter Vektor, Art der Elemente (RT_BOOL..RT_F64); 0: rv;
                                 * M50: RT_TUP: die Elemente von Tupeln mit je tn Elementen hintereinander */
    uint8_t tn;                 /* M50: Zahl der Elemente je Tupel (ek == RT_TUP) */
    uint16_t tstep;             /* M51: Plätze eines Tupels in Byte (ek == RT_TUP) */
    int64_t len, cap;
    rv* slots;                  /* Felder (geerbte zuerst) bzw. Elemente (kompakt: in der Breite der Art) */
    const struct RTy** targs;   /* Typargumente der Klasse (R-7.26) */
    int32_t ntargs;
    uint32_t tsc;               /* M51: Gestalt der Tupel (ek == RT_TUP), siehe RT_SHP_K */
    void* native;               /* eingebaute Inhalte (StringBuilder, Hash-Index) */
} RObj;

/* Tupel und Enum-Werte mit Daten: unveränderlich, gezählt geteilt. M50: Ein Tupelwert zeigt auf
 * items, nicht auf den Kopf; eine Sicht (F_BORROW) kann auch auf Plätze eines Vektors aus Tupeln
 * zeigen und hat dann keinen Kopf. */
typedef struct RAgg {
    int64_t rc;
    int32_t def, idx;   /* Enum: Typ und Variante */
    int32_t n;
    rv items[];
} RAgg;

typedef struct RFun RFun;
typedef int (*RFn)(rv* ret, RFun* c, rv* args);
struct RFun {
    int64_t rc;
    uint8_t own;
    RFn fn;
    rv self;        /* this (nur normale Lambdas) */
    int32_t n;
    rv** cells;     /* erfasste Variablen */
    rv* vals;       /* own-Lambda: die erfassten Werte selbst */
    const struct RTy** mt;  /* Typargumente der generischen Methode, in der das Lambda steht */
    void (*nfn)(void);      /* M17: Einstieg mit C-Werten (NL_…) oder NULL */
    const char* nsig;       /* M17: Signatur von nfn (Symbol NSIG_k der erzeugten Datei) */
};

/* Laufzeittypen: Typargumente (R-7.26), new T() und die Frage, ob ein Objekt einen generischen
 * Typ hat (R-4.23, R-9.7). Gebaut wie die Typen der Prüfung; jeden gibt es nur einmal (rt_ty),
 * gleiche Typen sind also derselbe Zeiger. NULL: ein Typ, der zur Laufzeit nicht bekannt ist. */
enum {
    RTK_PRIM,       /* Grundtyp; def: seine Art (rt_ty_prims) */
    RTK_NAMED,      /* Klasse, Mixin oder Enum def mit den Typargumenten args */
    RTK_TUPLE,
    RTK_NULLABLE,
    RTK_SHARED,
    RTK_WEAK,
    RTK_VECTOR,
    RTK_ARRAY,      /* def: Länge */
    RTK_SLICE,
    RTK_FUNC,       /* Typen der Parameter, zuletzt der des Ergebnisses */
    RTK_MUT,        /* in RTK_FUNC: ein Parameter mut bzw. own */
    RTK_OWN,
    RTK_VOID
};
typedef struct RTy {
    int32_t kind;
    int32_t n;
    int64_t def;
    const struct RTy** args;
} RTy;

typedef int (*RMethod)(rv* ret, rv self, rv* args);
typedef int (*RInit)(RObj* o);
typedef int (*RCopy)(RObj* n, rv src);
typedef int (*RDtor)(RObj* o);

typedef struct RClass {
    int32_t id;
    const char* name;          /* einfacher Name (Meldungen) */
    const char* full;          /* voller Name mit Paket */
    const struct RClass* base;
    int32_t nfields;           /* alle Felder einschließlich der geerbten */
    int32_t first;             /* erstes eigenes Feld */
    int32_t nsupers;
    const int32_t* supers;     /* Klassen und Mixins, in die die Klasse umgewandelt wird */
    RDtor dtor;                /* Destruktor dieser Stufe oder NULL */
    RInit init;                /* Feldinitialisierer dieser Stufe */
    RCopy copy;                /* copy-Rumpf dieser Stufe oder NULL */
    RMethod equals, compare, hash, describe;
    int32_t native;            /* 1 StringBuilder, 2 Map, 3 Set, 4 File */
    const int32_t* fdesc;      /* M48: je Feld in der Reihenfolge der Deklaration (Art << 16) | Stelle; Art 0: rv in slots, sonst roh vor dem Kopf; NULL: alle rv */
    int (*dflt)(RObj* o, rv* args);  /* parameterloser Konstruktor (new T()) */
    const struct RTy* (*tmap)(const struct RTy** targs, int n, int32_t c, int idx);  /* Typargumente der Obertypen */
    int32_t nraw;              /* M48: rohe Felder (je 8 Byte vor dem Kopf) einschließlich der geerbten */
    int32_t rfirst;            /* M48: erstes eigenes rohes Feld */
    int32_t ntotal;            /* M48: alle Felder (Länge von fdesc) */
} RClass;

/* M48: rohe Felder eines Objekts. Felder mit nativem Typ liegen als Wörter von 8 Byte vor dem
 * Kopf (Feld j bei -8 * (j + 1)); nfields, first und slots zählen nur die rv-Felder. Eine
 * Unterklasse hängt ihre rohen Felder weiter vorn an, ihre rv-Felder hinten. */
#define FI(o, j) (((int64_t*)(o))[-1 - (j)])
#define FF(o, j) (((double*)(o))[-1 - (j)])
#define FG(o, j) (*(float*)&((int64_t*)(o))[-1 - (j)])

/* Typen: Enums (für Kopie oder Move und cast) */
typedef struct REnumDef {
    const char* name;
    int32_t nvariants;
    const int64_t* values;     /* Wert je Variante (cast) */
    const char* const* vnames;
    uint8_t plain;             /* keine Variante mit Daten */
} REnumDef;

/* vom erzeugten Code bereitgestellt */
extern const REnumDef* const rt_enums[];
extern const RClass* const rt_classes[];
extern const int32_t rt_def_count;
extern const RClass* rt_cls_entry;           /* cres.collections.Entry */
extern const RClass* rt_cls_file;            /* cres.io.File */
extern int32_t rt_os_def;                    /* cres.env.Os */
extern const RClass* rt_cls_dir_entry;       /* cres.io.DirEntry */
extern const RClass* rt_cls_save_file;       /* cres.io.SaveFile */
extern const RClass* rt_cls_text_reader;
extern int32_t rt_file_type_def;             /* cres.io.FileType */
extern int rt_std_new(rv* out, const char* full, int nargs, rv* args); /* Exception der Standardbibliothek */

/* ---------------------------------------------------------------- Zustand */
extern int rt_release;          /* Releasemodus */
extern RT_TLS rv rt_exc;        /* laufende Exception */

typedef struct RTrace {
    int32_t n;
    const char** labels;
} RTrace;
extern RT_TLS RTrace rt_exc_trace;

/* ---------------------------------------------------------------- Werte bauen */
#if defined(_MSC_VER)
#define RV_INLINE static __forceinline
#else
#define RV_INLINE static inline __attribute__((always_inline))
#endif
/* M7: Ein Wert wird in ganzen Wörtern geschrieben (16 + 8 Byte), so wie der C-Compiler ihn
 * kopiert. Einzeln geschriebene Felder direkt vor einer Kopie verhindern das Store-Forwarding
 * des Prozessors (rund 12 Takte je Kopie). */
RV_INLINE rv rv_mk(int64_t v, int32_t x, uint8_t tag, uint8_t form) {
    rv r;
#ifdef CRES_SSE2
    _mm_storeu_si128((__m128i*)&r, _mm_set_epi64x((int64_t)(uint32_t)x, v));
#else
    r.v.i = v; r.x = x; r.y = 0;
#endif
    r.meta = (uint64_t)tag | ((uint64_t)form << 8);
    return r;
}
/* M51: dasselbe mit y (in einem Schreibvorgang, damit ein folgendes Lesen des ganzen rv nicht
 * auf zwei Schreibvorgänge warten muss) */
RV_INLINE rv rv_mk_xy(int64_t v, int32_t x, int32_t y, uint8_t tag, uint8_t form) {
    rv r;
#ifdef CRES_SSE2
    _mm_storeu_si128((__m128i*)&r, _mm_set_epi64x((int64_t)(((uint64_t)(uint32_t)y << 32) | (uint32_t)x), v));
#else
    r.v.i = v; r.x = x; r.y = y;
#endif
    r.meta = (uint64_t)tag | ((uint64_t)form << 8);
    return r;
}
RV_INLINE rv rv_with_form(rv v, uint8_t form) {
    v.meta = (uint64_t)v.tag | ((uint64_t)form << 8);
    return v;
}
RV_INLINE rv rv_make(uint8_t tag) { return rv_mk(0, 0, tag, F_OWN); }
RV_INLINE rv rv_void(void) { return rv_make(RT_VOID); }
RV_INLINE rv rv_null(void) { return rv_make(RT_NULL); }
RV_INLINE rv rv_moved(void) { return rv_make(RT_MOVED); }
static inline rv rv_uninit(void) { return rv_make(RT_UNINIT); }
RV_INLINE rv rv_bool(int b) { return rv_mk(b ? 1 : 0, 0, RT_BOOL, F_OWN); }
static inline rv rv_char(uint32_t c) { return rv_mk(c, 0, RT_CHAR, F_OWN); }
static inline rv rv_byte(uint8_t b) { return rv_mk(b, 0, RT_BYTE, F_OWN); }
static inline rv rv_f64(double f) { rv r = rv_make(RT_F64); r.v.f = f; return r; }
static inline rv rv_f32(float f) { rv r = rv_make(RT_F32); r.v.i = 0; r.v.f32 = f; return r; }
RV_INLINE rv rv_i64(int64_t i) { return rv_mk(i, 0, RT_I64, F_OWN); }
static inline rv rv_i32(int32_t i) { return rv_mk(i, 0, RT_I32, F_OWN); }
static inline rv rv_enum(int32_t def, int64_t idx) { return rv_mk(idx, def, RT_ENUM, F_OWN); }
static inline rv rv_obj(RObj* o, uint8_t form) { return rv_mk((int64_t)(intptr_t)o, 0, RT_OBJ, form); }
/* Nach außen sichtbare Namen der Laufzeit beginnen mit rt_, rn_ oder cres_ (R-15.3, R-15.20) */
rv rt_int_slow(int64_t v, uint8_t tag);
rv rt_uint_slow(uint64_t v, uint8_t tag);
/* make_int für Werte, die in i64 bzw. ui64 passen (Abschneiden auf den Typ) */
static inline rv rv_int(int64_t v, uint8_t tag) {
    switch (tag) {
    case RT_I8: return rv_mk((int8_t)v, 0, tag, F_OWN);
    case RT_I16: return rv_mk((int16_t)v, 0, tag, F_OWN);
    case RT_I32: return rv_mk((int32_t)v, 0, tag, F_OWN);
    case RT_I64: return rv_mk(v, 0, tag, F_OWN);
    default: return rt_int_slow(v, tag);
    }
}
static inline rv rv_uint(uint64_t v, uint8_t tag) {
    switch (tag) {
    case RT_I8: return rv_mk((int8_t)v, 0, tag, F_OWN);
    case RT_I16: return rv_mk((int16_t)v, 0, tag, F_OWN);
    case RT_I32: return rv_mk((int32_t)v, 0, tag, F_OWN);
    case RT_I64: return rv_mk((int64_t)v, 0, tag, F_OWN);
    case RT_U8: return rv_mk((uint8_t)v, 0, tag, F_OWN);
    case RT_U16: return rv_mk((uint16_t)v, 0, tag, F_OWN);
    case RT_U32: return rv_mk((uint32_t)v, 0, tag, F_OWN);
    case RT_U64: return rv_mk((int64_t)v, 0, tag, F_OWN);
    default: return rt_uint_slow(v, tag);
    }
}
RV_INLINE int rv_truthy(rv v) { return v.tag == RT_BOOL && v.v.i != 0; }
RV_INLINE int rv_isnull(rv v) { return v.tag == RT_NULL; }
RV_INLINE RObj* rv_o(rv v) { return (RObj*)v.v.p; }
int rt_is_int_tag(uint8_t t);
int rt_is_num_tag(uint8_t t);
static inline int rt_is_prim(rv v) { return v.tag >= RT_BOOL && v.tag <= RT_STR; }
/* M50: Elemente und Zahl der Elemente eines Tupelwerts; der Kopf eines eigenen Tupels */
static inline rv* rt_tup_items(rv t) { return (rv*)t.v.p; }
static inline int32_t rt_tup_n(rv t) { return t.x; }
#define RT_TUP_AGG(p) ((RAgg*)((char*)(p) - offsetof(RAgg, items)))
/* M51: Gestalt eines Tupels, in y des Tupelwerts und in tsc eines Vektors aus Tupeln: je
 * Element 4 Bit, 0 für einen Platz aus rv (24 Byte), sonst ein roher Platz von 8 Byte mit den
 * Bits von v eines rv der Art (Wert + 3, RT_BOOL..RT_F64). Höchstens 8 Elemente; 0 heißt „alle
 * rv“ (die Form aus M50, auch jedes eigene Tupel). Ein roher Platz ist das Wertfeld eines rv, das
 * am Anfang des rv liegt: Ein Zeiger auf den Wert eines Elements ist in beiden Formen der Anfang
 * des Platzes. */
#define RT_SHP_K(code, k) ((k) < 8 ? (int)(((uint32_t)(code) >> (4 * (k))) & 15u) : 0)
static inline int rt_shp_off(uint32_t code, int k) {
    if (!code) return k * (int)sizeof(rv);
    int off = 0;
    for (int j = 0; j < k; j++) off += RT_SHP_K(code, j) ? 8 : (int)sizeof(rv);
    return off;
}
/* Plätze eines Tupels mit n Elementen in Byte */
static inline int rt_shp_size(uint32_t code, int n) { return rt_shp_off(code, n); }
/* Adresse des Werts von Element k (Versatz off nach der Gestalt) eines Tupelwerts mit der
 * Gestalt 0 oder einer anderen: für Elemente nativen Typs im erzeugten Code */
#ifdef CRES_NATCHECK
/* M51: unter CRES_NATCHECK prüft jeder getypte Zugriff, dass die Gestalt des Werts zur statischen
 * passt (rt_tupp_check in cres_rt.c bricht sonst ab) */
char* rt_tupp_check(rv t, int k, int off);
#define RT_TUPP(t, k, off) rt_tupp_check((t), (k), (off))
#else
#define RT_TUPP(t, k, off) ((char*)(t).v.p + ((t).y ? (off) : (k) * (int)sizeof(rv)))
#endif
/* Wert eines Elements nativen Typs an der Adresse p (RT_TUPP, rn_tup_index_ref): Ganzzahlen,
 * bool, char und byte als int64_t, f64 als double, f32 als float (wie FI, FF, FG) */
#define TI(p) (*(int64_t*)(p))
#define TF(p) (*(double*)(p))
#define TG(p) (*(float*)(p))

/* Strings */
rv rt_lit_new(RStr** cache, const char* s, int64_t len);
/* Literal: angelegt beim ersten Gebrauch, danach inline (M7) */
static inline rv rt_lit(RStr** cache, const char* s, int64_t len) {
    RStr* c = RT_LDLIT(cache);
    if (c) {
        return rv_mk((int64_t)(intptr_t)c, 0, RT_STR, F_OWN);
    }
    return rt_lit_new(cache, s, len);
}
rv rt_str_from(const char* s, int64_t len);     /* neuer String (own) */
rv rt_str_c(const char* s);
RStr* rt_s(rv v);
int64_t rt_str_chars(RStr* s);
rv rt_text(rv v);                               /* to_text: Text eines Werts (own) */

/* ---------------------------------------------------------------- Besitz */
/* Die häufigen Fälle (Grundwerte, nichts freizugeben) stehen inline hier; der Rest in cres_rt.c. */
extern RT_TLS int64_t rt_ntemps;
int rt_drop_slow(rv v);
/* weiterer Verweis auf einen String (unvergängliche zählen nicht); den Zähler eines geteilten
 * Strings darf ein anderer Thread zugleich ändern (M52) */
static inline void rt_str_ref(RStr* s) {
    if (RT_LD64(&s->rc) >= 0) RT_RC_INC(&s->rc);
}
rv rt_temp_push(rv v);
int rt_trelease_slow(int64_t mark, int st);
rv rt_promote_slow(rv v);
rv rt_num_to(rv v, uint8_t tag);

RV_INLINE rv rv_view(rv v) {
    if (v.tag >= RT_STR) {
        if (v.tag == RT_OBJ) {
            if (v.form == F_OWN || v.form == F_SHARED) v = rv_with_form(v, F_BORROW);
            else if (v.form == F_WEAK) v = rv_with_form(v, F_WEAKB);
        } else if (v.tag != RT_ENUM && v.tag != RT_SLICE) {
            v = rv_with_form(v, F_BORROW);
        }
    }
    return v;
}

/* M51: Element i eines Tupelwerts als Sicht; ein rohes Element wird verpackt */
rv rt_tup_item_s(rv t, int i);
static inline rv rt_tup_item(rv t, int i) {
    if (!t.y) return rv_view(((rv*)t.v.p)[i]);
    return rt_tup_item_s(t, i);
}
/* M54 (R-4.49): Ort von Element k des Tupels an *t. Ein Platz aus rv ist selbst der Ort; ein
 * roher Platz (Gestalt, nur in einer Sicht in einen kompakten Vektor) kommt verpackt in *cell,
 * *raw ist dann die Adresse des Worts (sonst 0) und *rk seine Art. rt_tup_raw_end schreibt die
 * Zelle nach der Zuweisung zurück. */
rv* rt_tup_slot_s(rv* t, int k, rv* cell, int64_t* raw, int64_t* rk);
static inline rv* rt_tup_slot(rv* t, int k, rv* cell, int64_t* raw, int64_t* rk) {
    *raw = 0;
    if (t->tag == RT_TUP && !t->y && k < t->x) return &((rv*)t->v.p)[k];
    return rt_tup_slot_s(t, k, cell, raw, rk);
}
int64_t rt_raw_bits(rv x, uint8_t k);
static inline void rt_tup_raw_end(int64_t raw, rv* cell, int64_t rk) {
    if (raw) *(int64_t*)(intptr_t)raw = rt_raw_bits(*cell, (uint8_t)rk);
}
/* M51: dasselbe nur zum Lesen (Gleichheit, Vergleich, Hash): das rv des Platzes, wie es ist */
rv rt_tup_peek_s(rv t, int i);
static inline rv rt_tup_peek(rv t, int i) {
    if (!t.y) return ((rv*)t.v.p)[i];
    return rt_tup_peek_s(t, i);
}
/* M51: die Bits eines Grundwerts x für einen rohen Platz der Art k (umgewandelt, wenn x eine
 * andere Zahlenart hat) */
int64_t rt_raw_bits(rv x, uint8_t k);

/* Besitzt der Wert etwas, das freigegeben werden muss? (owning; dazu Strings und Lambdas; M52:
 * auch eine Kopie eines weak, die einen Zähler hält) */
RV_INLINE int rt_owning(rv v) {
    if (v.tag < RT_STR) return 0;
    switch (v.tag) {
    case RT_OBJ: return v.form == F_OWN || v.form == F_SHARED || v.form == F_WEAK;
    case RT_STR: return v.form == F_OWN && RT_LD64(&((RStr*)v.v.p)->rc) >= 0;
    case RT_TUP: case RT_ENUMD: case RT_FUNC: return v.form == F_OWN;
    default: return 0;
    }
}

static inline int rt_drop(rv v) {
    if (v.tag < RT_STR || v.tag == RT_ENUM || v.tag == RT_SLICE) return ST_OK;
    if (v.tag == RT_STR) {
        /* M7: nur das Freigeben (Zähler 1 -> 0) geht an rt_drop_slow */
        if (v.form != F_OWN) return ST_OK;
        RStr* s = (RStr*)v.v.p;
        if (!rt_mt) {
            if (s->rc > 1) { s->rc--; return ST_OK; }
            if (s->rc <= 0) return ST_OK;
        } else {
            if (RT_LD64(&s->rc) < 0) return ST_OK;
            if (RT_ADEC(&s->rc) > 0) return ST_OK;
            s->rc = 1;      /* der letzte Verweis: rt_drop_slow gibt frei */
        }
    } else if (v.tag == RT_OBJ) {
        /* M7: Borrows geben nichts frei; shared nur zählen, solange andere Verweise bleiben */
        if (v.form == F_BORROW || v.form == F_WEAKB) return ST_OK;
        if (v.form == F_SHARED && ((RObj*)v.v.p)->rc > 1) { ((RObj*)v.v.p)->rc--; return ST_OK; }
    }
    return rt_drop_slow(v);
}

RV_INLINE rv rt_temp(rv v) {
    if (!rt_owning(v)) return v;
    return rt_temp_push(v);
}

RV_INLINE int64_t rt_tmark(void) { return rt_ntemps; }

RV_INLINE int rt_trelease(int64_t mark, int st) {
    if (rt_ntemps == mark) return st;
    return rt_trelease_slow(mark, st);
}
void rt_tdiscard(int64_t mark);
int rt_combine(int st, int d);
/* Der Wert *ret eines return, den eine Exception oder ein Programmfehler mit dem Status st ersetzt */
int rt_drop_ret(int st, rv* ret);
int rt_combine_ret(int st, int d, rv* ret);
/* Ein fertiger eigener Wert v, den noch niemand übernommen hat, beim Abbruch mit st (R-9.11): zuerst
 * die nach ihm entstandenen Zwischenwerte (ab mark), dann er selbst */
int rt_undo(int64_t mark, rv v, int st);
/* Argumente eines Aufrufs, der nicht beginnt: Sie gehören dem Aufgerufenen, das letzte endet zuerst.
 * Die Plätze bleiben, wie sie sind (der Aufrufer schreibt danach mut-Argumente zurück) */
int rt_drop_args(int st, const rv* args, int n);
/* wie rt_trelease; Ersetzt ein Programmfehler dabei den laufenden return, endet dessen Wert in *ret
 * zuerst (R-9.14) */
int rt_trelease_ret_slow(int64_t mark, int st, rv* ret);
RV_INLINE int rt_trelease_ret(int64_t mark, int st, rv* ret) {
    if (rt_ntemps == mark) return st;
    return rt_trelease_ret_slow(mark, st, ret);
}
static inline rv rt_promote(rv v) {
    if (v.tag < RT_STR) return v;
    if (v.tag == RT_STR) {
        /* M7: wie rt_promote_slow, inline */
        if (v.form == F_BORROW) {
            rt_str_ref((RStr*)v.v.p);
            v = rv_with_form(v, F_OWN);
        }
        return v;
    }
    if (v.tag == RT_OBJ) {
        if (v.form == F_BORROW) {
            RObj* o = (RObj*)v.v.p;
            if (o->rc > 0) { o->rc++; v = rv_with_form(v, F_SHARED); }
            return v;
        }
        if (v.form != F_WEAKB) return v;
    }
    return rt_promote_slow(v);
}
rv rt_own_copy(rv v);
int rt_plain(rv v);
rv rt_transfer_var_slow(rv* cell);
/* Variable an einen Besitzer übergeben (transfer); Objekte inline (M7) */
static inline rv rt_transfer_var(rv* cell) {
    rv cur = *cell;
    if (cur.tag == RT_OBJ) {
        RObj* o = (RObj*)cur.v.p;
        if ((cur.form == F_SHARED || cur.form == F_BORROW) && o->rc > 0) {
            o->rc++;
            cur = rv_with_form(cur, F_SHARED);
            return cur;
        }
        if (cur.form == F_OWN) {
            *cell = rv_make(RT_MOVED);
            return cur;
        }
    } else if (cur.tag < RT_STR || cur.tag == RT_SLICE) {
        /* M46: ein Slice besitzt nichts: die Übergabe ist eine Kopie der Sicht */
        return cur;
    } else if (cur.tag == RT_ENUM) {
        /* Enum ohne Daten: einfache Kopie (wie share) */
        if (rt_enums[cur.x]->plain) return cur;
    } else if (cur.tag == RT_STR) {
        /* wie share: der Text wird geteilt, die Variable behält ihren Verweis */
        rt_str_ref((RStr*)cur.v.p);
        return rv_with_form(cur, F_OWN);
    }
    return rt_transfer_var_slow(cell);
}
/* M63: Variable eines kopierbaren Typs (R-5.26) an einen Besitzer übergeben: immer eine Kopie,
 * die Variable behält ihren Wert. Ob verschoben oder kopiert wird, sagt der Prüfer (RtInfo.moves),
 * nicht der Wert: Ein Tupel mit einem geteilten Objekt darin ist kopierbar, obwohl es ein Objekt
 * hält. Ein Tupel wird elementweise kopiert, jeder geteilte Teil bekommt einen Verweis mehr. */
rv rt_copy_var_slow(rv* cell);
static inline rv rt_copy_var(rv* cell) {
    rv cur = *cell;
    if (cur.tag == RT_OBJ) {
        RObj* o = (RObj*)cur.v.p;
        if ((cur.form == F_SHARED || cur.form == F_BORROW) && o->rc > 0) {
            o->rc++;
            cur = rv_with_form(cur, F_SHARED);
            return cur;
        }
    } else if (cur.tag < RT_STR || cur.tag == RT_SLICE || cur.tag == RT_ENUM) {
        return cur;
    } else if (cur.tag == RT_STR) {
        rt_str_ref((RStr*)cur.v.p);
        return rv_with_form(cur, F_OWN);
    }
    return rt_copy_var_slow(cell);
}
/* M63 (R-4.53): Zelle. Ein geteiltes Tupel mit einem Teil, der nicht kopierbar ist, ein geteilter
 * Funktionswert und ein geteiltes Enum mit Daten sind ein gezähltes Objekt der eingebauten Klasse
 * rt_cell_class mit einem Platz, der den eigenen Wert hält. Zähler, Sperre, weak, same und die
 * Freigabe sind die eines Objekts. Ein Wert vom Typ shared X ist die Zelle (oder null); wer ihn
 * als X braucht, öffnet sie (rt_open) und bekommt eine Sicht auf den Platz. Unter dem Typ X liegt
 * nie eine Zelle. */
extern const RClass rt_cell_class;
static inline int rt_is_cell(rv v) { return v.tag == RT_OBJ && ((RObj*)v.v.p)->cls == &rt_cell_class; }
static inline rv rt_open(rv v) {
    if (v.tag == RT_OBJ && ((RObj*)v.v.p)->cls == &rt_cell_class) return rv_view(((RObj*)v.v.p)->slots[0]);
    return v;
}
/* Ort des Werts: der Platz der Zelle an *s, sonst s selbst */
static inline rv* rt_open_slot(rv* s) {
    if (s->tag == RT_OBJ && ((RObj*)s->v.p)->cls == &rt_cell_class) return &((RObj*)s->v.p)->slots[0];
    return s;
}
/* Tupel, Enum-Wert oder Funktionswert: was als geteilter Wert eine Zelle bekommen kann */
static inline int rt_is_agg(rv v) { return v.tag >= RT_TUP && v.tag <= RT_FUNC; }
/* zwei Antworten von rt_ty_cp zusammen: 0, wenn eine 0 ist, sonst -1, wenn eine unbekannt ist */
static inline int rt_cp_and(int a, int b) { return (a == 0 || b == 0) ? 0 : ((a < 0 || b < 0) ? -1 : 1); }
/* convert in einen Typ shared X, dessen Werte immer Zellen sind: Der eigene Wert v geht in eine
 * neue Zelle; null und eine Zelle bleiben. */
rv rt_to_cell(rv v);
/* convert in einen Typ shared X, bei dem ein Typargument entscheidet (shared T, shared (T, i64)):
 * cp sagt, ob X mit den Typargumenten kopierbar ist (1 ja, 0 nein, -1 unbekannt: dann nach dem
 * Wert). Ein Objekt wird geteilt wie bei rt_to_shared; ein Funktionswert und ein Enum, dessen Typ
 * Daten hat, bekommen immer eine Zelle, ein Tupel nach cp; ein kopierbarer Wert bleibt (F-22). */
rv rt_to_shared_c(rv v, int cp);
/* Ist der Laufzeittyp kopierbar (R-5.26)? 1 ja, 0 nein, -1 unbekannt (t ist NULL) */
int rt_ty_cp(const struct RTy* t);
/* convert in einen shared-Typ */
static inline rv rt_to_shared(rv v) {
    if (v.tag == RT_OBJ && v.form == F_OWN) {
        ((RObj*)v.v.p)->rc++;
        v = rv_with_form(v, F_SHARED);
    }
    return v;
}
int rt_to_weak(rv* v);                          /* convert in einen weak-Typ */
int rt_convert_exact(rv* v, uint8_t tag);       /* Ergebnis einer Verbundzuweisung */
int rt_scope_drop_slow(int st, rv* vars, int n);
int rt_combine(int st, int d);
/* Variablen in umgekehrter Reihenfolge freigeben */
static inline int rt_scope_drop(int st, rv* vars, int n) {
    if (n == 1) {
        rv x = vars[0];
        vars[0].meta = RT_MOVED;
        if (x.tag < RT_STR || x.tag == RT_ENUM || x.tag == RT_SLICE) return st;
        /* M31: eine Sicht auf ein Objekt oder einen String gibt nichts frei */
        if ((x.tag == RT_OBJ || x.tag == RT_STR) && (x.form == F_BORROW || x.form == F_WEAKB)) return st;
        int d = rt_drop_slow(x);
        return d ? rt_combine(st, d) : st;
    }
    return rt_scope_drop_slow(st, vars, n);
}
/* eine Variable in einem Bereich, den ein return mit einem eigenen Wert verlässt (rt_trelease_ret) */
static inline int rt_scope_drop_ret(int st, rv* var, rv* ret) {
    rv x = *var;
    var->meta = RT_MOVED;
    if (x.tag < RT_STR || x.tag == RT_ENUM || x.tag == RT_SLICE) return st;
    if ((x.tag == RT_OBJ || x.tag == RT_STR) && (x.form == F_BORROW || x.form == F_WEAKB)) return st;
    int d = rt_drop_slow(x);
    return d ? rt_combine_ret(st, d, ret) : st;
}

/* ---------------------------------------------------------------- Objekte */
RObj* rt_obj_new(const RClass* c, const RTy** targs, int32_t ntargs);
void rt_obj_fail(RObj* o);                      /* Konstruktion gescheitert: nicht mehr lebendig */
int rt_drop_fields(RObj* o, int64_t upto);
int rt_run_dtors(RObj* o, const RClass* from);  /* Destruktoren ab Stufe from bis zur Wurzel */
RObj* rt_vec_new(int64_t cap);
void rt_vec_push(RObj* v, rv x);
rv rt_vec_from(int n, rv* items);               /* Array-Literal */

/* ---------------------------------------------------------------- Kompakte Vektoren (M33)
 * Ein Vektor mit Elementen eines Grundtyps (bool, char, byte, Ganzzahlen, f32, f64) speichert
 * sie in der Breite des Typs: o->ek nennt die Art, o->slots zeigt auf das Feld der Werte. Alle
 * anderen Vektoren (ek 0) halten rv wie bisher. Was die Art nicht kennt, liest über rt_vec_view
 * und schreibt über rt_vec_put; ein Wert anderer Art macht den Vektor wieder zu einem aus rv
 * (rt_vec_widen, nur dort, wo der Vektor ohnehin geändert wird). M50: Ein Vektor aus Tupeln
 * (ek RT_TUP) legt die Elemente aller Tupel ohne Kopf hintereinander in seine Plätze, je tn;
 * rt_vec_view liefert eine Sicht auf die Plätze eines Tupels. M51: Die Plätze eines Tupels folgen
 * der Gestalt tsc (Elemente nativen Typs roh in 8 Byte), tstep ist ihre Größe in Byte. */
RObj* rt_vec_new_k(int64_t cap, uint8_t ek);
rv rt_vec_from_k(int n, rv* items, uint8_t ek);     /* Array-Literal mit bekannter Art */
rv rt_vec_from_t(int n, rv* items, int tn);         /* M50: Array-Literal aus Tupeln mit tn Elementen */
rv rt_vec_from_ts(int n, rv* items, int tn, uint32_t code); /* M51: dasselbe mit der Gestalt code */
/* M50: push eines Tupel-Literals mit den eigenen Elementen items: in einen Vektor aus Tupeln
 * direkt in die Plätze, sonst als Tupel */
int rt_vec_push_items(rv* out, rv recv, int n, rv* items);
void rt_vec_widen(RObj* o);
void rt_vec_put(RObj* o, int64_t i, rv x);          /* Element ersetzen (Grundwert), i in 0..len */
RV_INLINE int rt_ek_width(uint8_t k) {
    switch (k) {
    case RT_BOOL: case RT_BYTE: case RT_I8: case RT_U8: return 1;
    case RT_I16: case RT_U16: return 2;
    case RT_CHAR: case RT_I32: case RT_U32: case RT_F32: return 4;
    default: return 8;
    }
}
/* Element i als die Bits von v.i eines rv der Art k */
RV_INLINE int64_t rt_ek_geti(const void* b, uint8_t k, int64_t i) {
    switch (k) {
    case RT_BOOL: case RT_BYTE: case RT_U8: return ((const uint8_t*)b)[i];
    case RT_I8: return ((const int8_t*)b)[i];
    case RT_I16: return ((const int16_t*)b)[i];
    case RT_U16: return ((const uint16_t*)b)[i];
    case RT_I32: return ((const int32_t*)b)[i];
    case RT_CHAR: case RT_U32: case RT_F32: return ((const uint32_t*)b)[i];
    default: return ((const int64_t*)b)[i];
    }
}
RV_INLINE void rt_ek_seti(void* b, uint8_t k, int64_t i, int64_t v) {
    switch (k) {
    case RT_BOOL: case RT_BYTE: case RT_U8: case RT_I8: ((uint8_t*)b)[i] = (uint8_t)v; break;
    case RT_I16: case RT_U16: ((uint16_t*)b)[i] = (uint16_t)v; break;
    case RT_CHAR: case RT_I32: case RT_U32: case RT_F32: ((uint32_t*)b)[i] = (uint32_t)v; break;
    default: ((int64_t*)b)[i] = v; break;
    }
}
/* f64 oder f32 als double */
RV_INLINE double rt_ek_getf(const void* b, uint8_t k, int64_t i) {
#if defined(_MSC_VER)
    /* MSVC ruft memcpy unter /O1 (Debugmodus) als Funktion; der direkte Zugriff ist dort erlaubt */
    if (k == RT_F64) return ((const double*)b)[i];
    return (double)((const float*)b)[i];
#else
    if (k == RT_F64) { double d; memcpy(&d, (const char*)b + 8 * i, 8); return d; }
    float f;
    memcpy(&f, (const char*)b + 4 * i, 4);
    return (double)f;
#endif
}
RV_INLINE rv rt_ek_load(const RObj* o, int64_t i) {
    return rv_mk(rt_ek_geti(o->slots, o->ek, i), 0, o->ek, F_OWN);
}
/* M51: Plätze des Tupels i eines Vektors aus Tupeln (Schrittweite tstep in Byte) */
RV_INLINE char* rt_tup_blk(const RObj* o, int64_t i) {
    return (char*)o->slots + (size_t)i * o->tstep;
}
/* M50: Sicht auf das Tupel i eines Vektors aus Tupeln: sie zeigt auf seine Plätze; M51: mit
 * der Gestalt des Vektors */
RV_INLINE rv rt_tup_at(const RObj* o, int64_t i) {
    return rv_mk_xy((int64_t)(intptr_t)rt_tup_blk(o, i), o->tn, (int32_t)o->tsc, RT_TUP, F_BORROW);
}
/* Sicht auf das Element i eines Vektors gleich welcher Art */
RV_INLINE rv rt_vec_view(const RObj* o, int64_t i) {
    if (!o->ek) return rv_view(o->slots[i]);
    return o->ek == RT_TUP ? rt_tup_at(o, i) : rt_ek_load(o, i);
}
/* Bereiche: x und y sind Anfang und Ende. Passt das Ende nicht in 31 Bit (mehr als zwei
 * Milliarden Elemente), ist x == y, und die Grenzen stehen in x und in meta über tag und form
 * (rt_slice): Die schnellen Wege prüfen i < y - x, greifen dann also nie, und die langsamen
 * gehen über rt_span. */
void rt_slice_big(rv s, int64_t* a, int64_t* b);
/* Vektor, festes Array oder Bereich v: der Vektor, die Plätze *a bis vor *b */
static inline RObj* rt_span(rv v, int64_t* a, int64_t* b) {
    RObj* o = (RObj*)v.v.p;
    if (v.tag != RT_SLICE) { *a = 0; *b = o->len; }
    else if (v.x != v.y || !(v.meta >> 16)) { *a = v.x; *b = v.y; }
    else rt_slice_big(v, a, b);
    return o;
}
/* x == y (leer oder sehr groß) ist selten und bleibt ein Aufruf, damit die Schleifen klein sind */
int64_t rt_slice_len_eq(rv s);
int64_t rt_slice_from_eq(rv s);
static inline int64_t rt_slice_len(rv s) { return s.x != s.y ? (int64_t)s.y - s.x : rt_slice_len_eq(s); }
static inline int64_t rt_slice_from(rv s) { return s.x != s.y ? s.x : rt_slice_from_eq(s); }
rv rt_tuple(int n, rv* items);
rv rt_enumd(int32_t def, int32_t idx, int n, rv* items);
int rt_is_subclass(const RClass* c, int32_t def);
extern const RTy rt_ty_prims[];                 /* je Art eines Grundtyps (RT_BOOL bis RT_STR) sein Typ */
const RTy* rt_ty(int32_t kind, int64_t def, int32_t n, const RTy** args);
const RTy* rt_ty_nullable(const RTy* t);        /* t? (ist t schon nullbar, t selbst) */
const RTy* rt_ty_core(const RTy* t);            /* ohne ?, shared und weak */
int rt_has_type(rv v, const RTy* t);            /* ist v ein Objekt mit dem Klassentyp t? */
/* Vergleichstyp der laufenden Suche oder des laufenden Operators: das T von Equatable<T> bzw.
 * Comparable<T>, ohne ?, shared und weak. Er entscheidet, wenn eine Klasse das Mixin mit
 * verschiedenen Typargumenten importiert (R-7.20); nur dann (rt_several) setzt ihn jemand. */
extern const int rt_several;
extern RT_TLS const RTy* rt_cmp_ty;
extern const int32_t rt_map_def, rt_set_def;    /* cres.collections.Map und Set, -1 ohne */
int rt_field_index(RObj* o, int idx);
void rt_cleanup_abort(int st);
int rt_suppress(rv old, int idx);
int rt_check_lock_fail(RObj* o, int line);
RV_INLINE int rt_check_lock(RObj* o, int mutable, int line) {
    int b = o->lock;
    if ((!mutable && b == -1) || (mutable && b != 0)) return rt_check_lock_fail(o, line);
    return ST_OK;
}
int rt_acquire(RObj* o, int mutable, int line);
void rt_unlock(RObj* o, int mutable);
/* V-2: Objekt eines shared-Verweises auf einem Pfad (der Wert ist eine Sicht) */
RV_INLINE RObj* rt_ref_obj(rv v) { return v.tag == RT_OBJ ? (RObj*)v.v.p : NULL; }
/* eigene Kopie dieses Verweises: hält das Objekt, solange es gesperrt ist */
RV_INLINE rv rt_hold_ref(rv v) {
    if (v.tag != RT_OBJ) return rv_null();
    ((RObj*)v.v.p)->rc++;
    return rv_with_form(v, F_SHARED);
}
RV_INLINE RObj* rt_shared_root(rv v) { return (v.tag == RT_OBJ && v.form == F_SHARED) ? (RObj*)v.v.p : NULL; }
/* Hinter einem Typparameter (Elemente, Schlüssel, T) kann ein Verweis shared X stehen, den der
 * statische Typ nicht zeigt: Solange equals, compareTo oder hash eines solchen Objekts läuft, ist
 * es lesend gesperrt, ebenso das Argument. Ist es schon gesperrt, hält die Sperre länger als der
 * Aufruf. rt_unlent: Fehlt dem Objekt von v eine Sperre? rt_lent_call: f(ret, self, args) damit */
RV_INLINE int rt_unlent(rv v) { return v.tag == RT_OBJ && ((RObj*)v.v.p)->rc > 0 && ((RObj*)v.v.p)->lock == 0; }
int rt_lent_call(int (*f)(rv*, rv, rv*), rv* ret, rv self, rv* args, int n);
int rt_lock_weak(rv* out, rv w);                /* w.lock() */
int rt_unpack(rv v, int n, rv* out);            /* Tupel oder own-Objekt zerlegen (R-5.25) */
int rt_index_slow(rv* out, rv obj, rv idx);
int rt_index_slot_slow(rv** out, rv obj, rv idx);
int rt_member_len_slow(rv* out, rv obj, int bytes);

/* a[i] lesend (Sicht) */
static inline int rt_index(rv* out, rv obj, rv idx) {
    if (obj.tag == RT_OBJ && idx.tag >= RT_I8 && idx.tag <= RT_I64) {
        RObj* o = (RObj*)obj.v.p;
        if (!o->cls && idx.v.i >= 0 && idx.v.i < o->len) {
            *out = rt_vec_view(o, idx.v.i);
            return ST_OK;
        }
    }
    return rt_index_slow(out, obj, idx);
}

/* a[i] als Ort */
static inline int rt_index_slot(rv** out, rv obj, rv idx) {
    if (obj.tag == RT_OBJ && idx.tag >= RT_I8 && idx.tag <= RT_I64) {
        RObj* o = (RObj*)obj.v.p;
        if (!o->ek && idx.v.i >= 0 && idx.v.i < o->len) {
            *out = &o->slots[idx.v.i];
            return ST_OK;
        }
    }
    return rt_index_slot_slow(out, obj, idx);
}

/* a[i] als Ort, auch in einem kompakten Vektor (M33): dort steht eine Kopie des Elements in
 * *cell, und rt_cell_end schreibt sie nach der Zuweisung zurück. *base und *pos halten Vektor
 * und Position fest, wie der Zeiger es bei einem Vektor aus rv tut. */
int rt_index_cell_slow(rv** out, rv* cell, rv** base, int64_t* pos, rv obj, rv idx);
void rt_cell_store(RObj* o, int64_t pos, rv* cell);
/* obj[idx].k als Ort im Tupel des Vektors selbst: wie rt_tup_slot, ein roher Platz steht verpackt
 * in *cell, und rt_tup_raw_end schreibt ihn zurück */
int rt_index_tup(rv** out, rv* cell, int64_t* raw, int64_t* rk, rv obj, rv idx, int k);
/* M40: Endwert einer Schleifenvariable an das Element i einer Folge (for (mut …)) */
void rt_for_back(rv coll, int64_t i, rv* x);

/* M50, M53: Sicht auf n Elemente in einem Feld des Rahmens (ein Tupel-Literal aus Grundwerten
 * als geliehenes Argument). Die Adresse wird als Zeiger geschrieben, nicht als Ganzzahl: MSVC
 * (/O1, /O2) sieht ein Feld, dessen Adresse nur als Ganzzahl weiterwandert, hinter der letzten
 * Zuweisung als unbenutzt an und legt das Argumentfeld des Aufrufs auf denselben Stapelplatz;
 * die Sicht zeigte dann auf sich selbst. */
RV_INLINE rv rt_tup_view_k(rv* items, int32_t n) {
    rv r = rv_mk(0, n, RT_TUP, F_BORROW);
    r.v.p = items;
    return r;
}

/* M40: Orte. Ein Ergebnis ref mut T einer Methode ist der Ort des Grundwerts oder Strings, den
 * sie liefert; der Empfänger bleibt so lange veränderbar geliehen, daher ändert sich der Platz
 * nicht. Ein Ort lebt nur in Zwischenwerten und in der Bindung einer ref-mut-Variable. */
/* p zeigt oft auf eine lokale Variable. Ginge die Adresse wie in rv_mk als Zahl durch ein
 * SSE-Register, übersähe der Optimierer von MSVC, dass sie die Funktion verlässt, und läse nach dem
 * Aufruf den alten Wert der Variablen; deshalb wird sie aus dem Speicher geladen. */
RV_INLINE rv rt_place_ptr(rv* p) {
    rv r;
#ifdef CRES_SSE2
    _mm_storeu_si128((__m128i*)&r, _mm_loadl_epi64((const __m128i*)&p));
#else
    r.v.p = p; r.x = 0; r.y = 0;
#endif
    r.meta = RT_PLACE;
    return r;
}
/* M48: Ort eines rohen Felds (Form 2): v.p ist die Adresse des Worts, x seine Art */
RV_INLINE rv rt_place_raw(void* p, uint8_t tag) {
    rv r = rt_place_ptr((rv*)p);
    r.x = (int32_t)tag;
    r.meta = (uint64_t)RT_PLACE | ((uint64_t)2 << 8);
    return r;
}
/* M48: Feld i (Reihenfolge der Deklaration) als Wert; rohe Felder werden verpackt */
rv rt_fld_load(const RObj* o, int i);
/* Ort für einen Platz, dessen Wert ein veränderbarer Borrow ersetzen kann (R-8.19): Grundwert, String,
 * null, Enum-Wert ohne Daten, Tupel, geteilter oder schwacher Verweis; sonst eine Sicht darauf */
RV_INLINE rv rt_place_dyn(rv* p) {
    if (p->tag >= RT_BOOL && p->tag <= RT_STR) return rt_place_ptr(p);
    if (p->tag == RT_NULL || p->tag == RT_TUP || (p->tag == RT_ENUM && rt_enums[p->x]->plain)) return rt_place_ptr(p);
    if (p->tag == RT_OBJ && (p->form == F_SHARED || p->form == F_WEAK)) return rt_place_ptr(p);
    return rv_view(*p);
}
/* Ort pl eines Werts vom Typ shared T als T: ein geteiltes Objekt ist selbst gemeint (eine Sicht), bei
 * einer Zelle ihr Platz (M63), ein Grundwert bleibt ein Ort (R-4.52) */
RV_INLINE rv rt_place_obj(rv pl) {
    if (pl.tag != RT_PLACE || pl.form != 0) return pl;
    rv* p = (rv*)(intptr_t)pl.v.i;
    if (p->tag != RT_OBJ) return pl;
    return rt_is_cell(*p) ? rt_place_dyn(rt_open_slot(p)) : rv_view(*p);
}
/* das Objekt (die Zelle) hinter dem Verweis am Ort pl, das ein Borrow als T sperrt; NULL: keines */
RV_INLINE RObj* rt_lent_obj(rv pl) {
    rv v = pl.tag == RT_PLACE && pl.form == 0 ? *(rv*)(intptr_t)pl.v.i : pl;
    return v.tag == RT_OBJ ? (RObj*)v.v.p : NULL;
}
/* M54: rv-Platz eines Orts aus evalPlace (Form 0), sonst der Wert selbst (eine Sicht) */
RV_INLINE rv* rt_place_slot(rv* pl) {
    if (pl->tag == RT_PLACE && pl->form == 0) return (rv*)(intptr_t)pl->v.i;
    return pl;
}
/* M54: Ort von Element k des Tupelwerts t (eine Sicht oder das Tupel selbst): rt_place_ptr bzw.
 * rt_place_dyn auf den Platz, bei einem rohen Platz (Gestalt) rt_place_raw */
rv rt_tup_place(rv t, int k, int dyn);
/* Ort des Elements idx eines Vektors oder Bereichs (Grenzen wie rt_index); dyn: nur bei einem
 * Grundwert oder String, sonst eine Sicht auf das Element */
int rt_place_index(rv* out, rv obj, rv idx, int dyn);
/* Wert an einem Ort (Sicht); andere Werte bleiben */
rv rt_place_get(rv pl);
RV_INLINE rv rt_unplace(rv v) {
    return v.tag == RT_PLACE ? rt_place_get(v) : v;
}
/* v (besessen oder geliehen) an den Ort schreiben; kein Ort: nichts */
int rt_place_set(rv pl, rv v);
/* Bindung einer ref-mut-Variable an das Ergebnis pl: der Platz selbst, bei einem kompakten
 * Vektor oder ohne Ort die Zelle cell mit dem Wert; rt_place_end schreibt die Zelle zurück */
rv* rt_place_bind(rv pl, rv* cell);
void rt_place_end(rv pl, rv* cell, rv* bound);
/* R-8.19: v (eigen) an den Platz s legen, der alte Wert kommt zurück. Hinter einem Borrow steht ein
 * Tupel als Sicht auf seine Elemente da, auch auf die rohen Plätze eines kompakten Vektors; dort
 * tauschen die Elemente. */
rv rt_tup_exchange(rv view, rv v);
RV_INLINE rv rt_exchange(rv* s, rv v) {
    if (s->tag == RT_TUP && s->form == F_BORROW) return rt_tup_exchange(*s, v);
    rv old = *s;
    *s = v;
    return old;
}
/* R-8.19: ein mut-Argument, dessen Wert der Aufgerufene ersetzen kann. Steht der Typ fest und ist er
 * weder ein Grundtyp noch ein Tupel, kommt der Ort an. Hängt er von einem Typparameter ab, macht
 * rt_mut_lend aus dem Ort das Argument: ein geteilter oder schwacher Verweis und ein Tupel bleiben ein
 * Ort, alles andere kommt als Wert an, und rt_place_set schreibt nach dem Aufruf den Endwert zurück. */
RV_INLINE rv rt_mut_lend(rv pl) {
    if (pl.tag == RT_PLACE && pl.form == 0) {
        const rv* p = (const rv*)(intptr_t)pl.v.i;
        if (p->tag == RT_TUP || (p->tag == RT_OBJ && (p->form == F_SHARED || p->form == F_WEAK))) return pl;
    }
    return rt_unplace(pl);
}
/* Im Aufgerufenen: der Ort aus dem Argumentfeld oder die Zelle cell mit dem Wert, der dort ankam;
 * rt_mut_out legt deren Endwert ins Argumentfeld (eine Sicht ist unverändert) */
RV_INLINE rv* rt_mut_bind(rv* arg, rv* cell) {
    if (arg->tag == RT_PLACE && arg->form == 0) return (rv*)(intptr_t)arg->v.i;
    *cell = rt_unplace(*arg);
    return cell;
}
void rt_mut_out(rv* arg, rv* cell);
/* Endwert v nach dem Aufruf an den Platz p schreiben, wenn er dort hingehört (keine Sicht, kein Ort) */
int rt_mut_back_dyn(rv* p, rv v);
/* for (mut T x : mut c) über Elemente, deren Wert sich ersetzen lässt: Zahl der Elemente und Ort des
 * Elements i; ein Tupel in einem kompakten Vektor ist eine Sicht auf seine Plätze */
RV_INLINE int64_t rt_items_len(rv coll) {
    return coll.tag == RT_SLICE ? rt_slice_len(coll) : rv_o(coll)->len;
}
rv rt_item_place(rv coll, int64_t i);
static inline int rt_index_cell(rv** out, rv* cell, rv** base, int64_t* pos, rv obj, rv idx) {
    if (obj.tag == RT_OBJ && idx.tag >= RT_I8 && idx.tag <= RT_I64) {
        RObj* o = (RObj*)obj.v.p;
        if (idx.v.i >= 0 && idx.v.i < o->len) {
            *base = (rv*)o;
            *pos = idx.v.i;
            if (!o->ek) {
                *out = &o->slots[idx.v.i];
                return ST_OK;
            }
            if (o->ek != RT_TUP) {
                *cell = rt_ek_load(o, idx.v.i);
                *out = cell;
                return ST_OK;
            }
        }
    }
    return rt_index_cell_slow(out, cell, base, pos, obj, idx);
}
static inline void rt_cell_end(rv* p, rv* cell, rv* base, int64_t pos) {
    if (p != cell) return;
    RObj* o = (RObj*)base;
    if (o->ek == cell->tag && o->ek != RT_TUP && pos < o->len) {
        rt_ek_seti(o->slots, o->ek, pos, cell->v.i);
        return;
    }
    rt_cell_store(o, pos, cell);
}

/* v[i] eines Vektors oder Arrays als Ort mit nativem Index, zum Lesen eines Felds oder
 * Vergleichen des Elements (M19); die Grenze wird geprüft wie bei rt_index */
#ifdef CRES_NATCHECK
void rn_check_live(const RObj* o);
void rn_check_shape(const RObj* o, int k, int off);   /* M51: CRES_NATCHECK */
#endif
static inline int rn_index_ref(rv** out, rv obj, int64_t i) {
    if (obj.tag == RT_OBJ) {
        RObj* o = (RObj*)obj.v.p;
#ifdef CRES_NATCHECK
        rn_check_live(o);
#endif
        if (!o->cls && !o->ek && i >= 0 && i < o->len) {
            *out = &o->slots[i];
            return ST_OK;
        }
    }
    return rt_index_slot_slow(out, obj, rv_mk(i, 0, RT_I64, F_OWN));
}

/* M50: Element k von v[i] eines Vektors aus Tupeln als Ort, kompakt (Schrittweite tn) oder in
 * einem rv-Platz; die Grenze wird geprüft wie bei rt_index. M51: Ist das Element roh (Gestalt
 * des Vektors), zeigt *out auf den rohen Platz; der erzeugte Code liest dort nur den Wert eines
 * Elements nativen Typs, der in beiden Formen am Anfang des Platzes steht. */
int rn_tup_index_slow(rv** out, rv obj, int64_t i, int k);
static inline int rn_tup_index_ref(rv** out, rv obj, int64_t i, int k) {
    if (obj.tag == RT_OBJ) {
        RObj* o = (RObj*)obj.v.p;
#ifdef CRES_NATCHECK
        rn_check_live(o);
#endif
        if (!o->cls && o->ek == RT_TUP && i >= 0 && i < o->len) {
            *out = (rv*)(rt_tup_blk(o, i) + (o->tsc ? rt_shp_off(o->tsc, k) : k * (int)sizeof(rv)));
            return ST_OK;
        }
    }
    return rn_tup_index_slow(out, obj, i, k);
}

/* M51: dasselbe mit dem Versatz off des Elements k in der Gestalt des statischen Typs (die
 * Gestalt eines Vektors ist entweder diese oder 0) */
static inline int rn_tup_ref_o(rv** out, rv obj, int64_t i, int k, int off) {
    if (obj.tag == RT_OBJ) {
        RObj* o = (RObj*)obj.v.p;
#ifdef CRES_NATCHECK
        rn_check_live(o);
        rn_check_shape(o, k, off);
#endif
        if (!o->cls && o->ek == RT_TUP && i >= 0 && i < o->len) {
            *out = (rv*)(rt_tup_blk(o, i) + (o->tsc ? off : k * (int)sizeof(rv)));
            return ST_OK;
        }
    }
    return rn_tup_index_slow(out, obj, i, k);
}

/* length / byteLength */
static inline int rt_member_len(rv* out, rv obj, int bytes) {
    if (obj.tag == RT_OBJ && !((RObj*)obj.v.p)->cls) {
        *out = rv_i64(((RObj*)obj.v.p)->len);
        return ST_OK;
    }
    return rt_member_len_slow(out, obj, bytes);
}
int rt_slice(rv* out, rv obj, int has_from, rv from, int has_to, rv to);
int rt_deep_copy(rv* out, rv v);
int rt_describe(rv* out, rv ex);

/* Lambdas */
RFun* rt_fun_new(RFn fn, int own, int n);
static inline rv rv_fun(RFun* f, uint8_t form) { return rv_mk((int64_t)(intptr_t)f, 0, RT_FUNC, form); }
int rt_call_value(rv* ret, rv f, rv* args);
int rt_capture_own(rv* cell, rv* out);          /* own-Lambda: Erfassung per Wert (R-10.8) */
int rt_capture_copy(rv* cell, rv* out);         /* M63: dasselbe für einen kopierbaren Typ: immer eine Kopie */

/* Rahmen: Stapel der Namen für den Stacktrace (inline, M7) */
#define RT_MAX_DEPTH 12000
extern RT_TLS const char* rt_frames[];
extern RT_TLS int rt_fdepth;
int rt_enter_slow(const char* label);
/* Jeder Aufruf ist auch eine Abbruchstelle (R-16.6): rt_depth_limit ist dann 0. */
static inline int rt_enter(const char* label) {
    if (rt_fdepth >= RT_LD32(&rt_depth_limit)) return rt_enter_slow(label);
    rt_frames[rt_fdepth++] = label;
    return ST_OK;
}
#ifdef CRES_TEMPCHECK
/* Prüfschalter (M31), mit -DCRES_TEMPCHECK für den erzeugten Code: Jede Funktion muss mit so
 * vielen Zwischenwerten enden, wie sie begonnen hat; sonst fehlt einer Anweisung, die einen
 * Zwischenwert anmeldet, die Marke. Gilt in beiden Modi (im Releasemodus dann mit dem Zähler
 * statt der Stapeladresse). Eintritt und Austritt einer Funktion stehen im selben Teil. */
#include <stdio.h>
#include <stdlib.h>
static RT_TLS int64_t rt_tcheck[RT_MAX_DEPTH + 16];
static inline int rt_enter_tc(const char* label) {
    if (rt_fdepth >= RT_LD32(&rt_depth_limit) || rt_fdepth >= RT_MAX_DEPTH) {
        int st = rt_enter_slow(label);
        if (st) return st;
        if (rt_fdepth - 1 < RT_MAX_DEPTH) rt_tcheck[rt_fdepth - 1] = rt_ntemps;
        return ST_OK;
    }
    rt_tcheck[rt_fdepth] = rt_ntemps;
    rt_frames[rt_fdepth++] = label;
    return ST_OK;
}
#define rt_enter(label) rt_enter_tc(label)
static inline int rt_enter_rel(void) { return rt_enter_tc(""); }
static inline void rt_leave(void) {
    if (rt_fdepth > 0) {
        rt_fdepth--;
        if (rt_fdepth < RT_MAX_DEPTH && rt_ntemps > rt_tcheck[rt_fdepth]) {
            fprintf(stderr, "CRES_TEMPCHECK: %s ends with %lld more temporaries\n", rt_frames[rt_fdepth], (long long)(rt_ntemps - rt_tcheck[rt_fdepth]));
            fflush(stderr);
            abort();
        }
    }
}
#elif defined(CRES_STACKCHECK)
/* Releasemodus des erzeugten Codes (M31): statt eines Zählers der Vergleich der Stapeladresse
 * mit einer Grenze je Thread; rt_leave tut nichts. Die Grenze setzt rt_enter_stack_slow beim
 * ersten Aufruf eines Threads aus den Grenzen seines Stapels. Jeder Aufruf bleibt eine
 * Abbruchstelle (R-16.6). Den Stacktrace überlässt R-9.16 der Implementierung. */
extern RT_TLS uintptr_t rt_slimit;
int rt_enter_stack_slow(uintptr_t sp);
#if defined(_MSC_VER)
#include <intrin.h>
#define RT_SP() ((uintptr_t)_AddressOfReturnAddress())
#else
#define RT_SP() ((uintptr_t)__builtin_frame_address(0))
#endif
static inline int rt_enter_rel(void) {
    uintptr_t sp = RT_SP();
    if (sp < rt_slimit || RT_LD32(&rt_cancel)) return rt_enter_stack_slow(sp);
    return ST_OK;
}
static inline void rt_leave(void) {}
#else
/* Releasemodus (M17): nur die Tiefe; den Stacktrace überlässt R-9.16 der Implementierung */
static inline int rt_enter_rel(void) {
    if (rt_fdepth >= RT_LD32(&rt_depth_limit)) return rt_enter_slow("");
    rt_fdepth++;
    return ST_OK;
}
static inline void rt_leave(void) {
    if (rt_fdepth > 0) rt_fdepth--;
}
#endif
int rt_depth(void);
RTrace rt_trace(void);
RTrace rt_trace_take(void);         /* M52: Spur der laufenden Exception herausnehmen */
void rt_trace_put(RTrace t);        /* M52: wieder einsetzen (die vorhandene wird freigegeben) */
void rt_trace_free(RTrace t);

/* Fehler */
int rt_throw(rv ex);                            /* throw mit Stacktrace */
int rt_fatal(const char* name, const char* fmt, ...);
int rn_target(int st, rv obj, int64_t i);       /* R-8.4: fehlt obj[i], meldet sich das zuerst */
int rt_internal(const char* msg);
int rt_throw_std(const char* full, const char* msg);
int rt_catch_matches(int32_t def);              /* passt die laufende Exception zu catch(def)? */
rv rt_take_exc(void);

/* Arithmetik und Vergleiche */
enum { OP_ADD, OP_SUB, OP_MUL, OP_DIV, OP_REM, OP_AND, OP_OR, OP_XOR, OP_SHL, OP_SHR };
int rt_arith_slow(rv* out, int op, rv a, rv b);
int rt_str_concat(rv* out, int n, const rv* parts);   /* M44: n Strings in einem Schritt */
int rt_equal_slow(int* out, rv a, rv b);
int rt_compare_slow(int* out, rv a, rv b);
int rt_incdec_slow(rv* out, rv cur, int d);
int rt_neg(rv* out, rv a);
rv rt_bitnot(rv a);

static inline int rt_is_sint(uint8_t t) { return t >= RT_I8 && t <= RT_I32; }

/* Ganzzahlen mit Vorzeichen bis 64 Bit: gemeinsamer Typ ist der breitere (R-4.12) */
static inline int rt_arith(rv* out, int op, rv a, rv b) {
    if (op <= OP_SUB && a.tag >= RT_I8 && a.tag <= RT_I64 && b.tag >= RT_I8 && b.tag <= RT_I64) {
        uint8_t p = a.tag > b.tag ? a.tag : b.tag;
        int64_t x = a.v.i, y = b.v.i;
        if (p != RT_I64) {
            int64_t r = op == OP_ADD ? x + y : x - y;
            int64_t lo = p == RT_I32 ? INT32_MIN : p == RT_I16 ? -32768 : -128;
            int64_t hi = p == RT_I32 ? INT32_MAX : p == RT_I16 ? 32767 : 127;
            if (r >= lo && r <= hi) {
                *out = rv_mk(r, 0, p, F_OWN);
                return ST_OK;
            }
        } else if (op == OP_ADD ? !((y > 0 && x > INT64_MAX - y) || (y < 0 && x < INT64_MIN - y))
                                : !((y < 0 && x > INT64_MAX + y) || (y > 0 && x < INT64_MIN + y))) {
            *out = rv_i64(op == OP_ADD ? x + y : x - y);
            return ST_OK;
        }
    }
    return rt_arith_slow(out, op, a, b);
}

static inline int rt_equal(int* out, rv a, rv b) {
    if (a.tag == b.tag && ((a.tag >= RT_BOOL && a.tag <= RT_U64) || a.tag == RT_NULL)) {
        *out = a.v.i == b.v.i;
        return ST_OK;
    }
    if (a.tag == RT_STR && b.tag == RT_STR) {
        /* M7: wie rt_equal_slow, inline */
        RStr* x = (RStr*)a.v.p;
        RStr* y = (RStr*)b.v.p;
        /* zwei verschiedene Literale haben verschiedenen Text (rt_lit_new) */
        *out = x == y || (x->len == y->len && !(RT_LD64(&x->rc) == RT_INTERNED && RT_LD64(&y->rc) == RT_INTERNED)
                          && memcmp(x->data, y->data, (size_t)x->len) == 0);
        return ST_OK;
    }
    if (a.tag >= RT_I8 && a.tag <= RT_I64 && b.tag >= RT_I8 && b.tag <= RT_I64) {
        *out = a.v.i == b.v.i;
        return ST_OK;
    }
    if (a.tag == RT_ENUM && b.tag == RT_ENUM) {
        *out = a.x == b.x && a.v.i == b.v.i;
        return ST_OK;
    }
    return rt_equal_slow(out, a, b);
}

static inline int rt_compare(int* out, rv a, rv b) {
    if (a.tag >= RT_I8 && a.tag <= RT_I64 && b.tag >= RT_I8 && b.tag <= RT_I64) {
        *out = a.v.i < b.v.i ? -1 : a.v.i > b.v.i;
        return ST_OK;
    }
    if (a.tag == b.tag && (a.tag == RT_CHAR || (a.tag >= RT_U8 && a.tag <= RT_U64) || a.tag == RT_BYTE)) {
        *out = a.v.u < b.v.u ? -1 : a.v.u > b.v.u;
        return ST_OK;
    }
    return rt_compare_slow(out, a, b);
}

static inline int rt_incdec(rv* out, rv cur, int d) {
    if (cur.tag == RT_I32 && cur.v.i + d >= INT32_MIN && cur.v.i + d <= INT32_MAX) {
        *out = rv_i32((int32_t)(cur.v.i + d));
        return ST_OK;
    }
    if (cur.tag == RT_I64 && !(d > 0 && cur.v.i == INT64_MAX) && !(d < 0 && cur.v.i == INT64_MIN)) {
        *out = rv_i64(cur.v.i + d);
        return ST_OK;
    }
    return rt_incdec_slow(out, cur, d);
}
int rt_cast_prim(rv* out, rv v, uint8_t tag);
int rt_cast_enum(rv* out, rv v, int32_t def);
int rt_int_result_i64(rv* out, int64_t v, uint8_t tag);
rv rt_minmax(uint8_t tag, int max);
/* ist v eine Gleitkommazahl NaN? <= und >= sind dann falsch, obwohl rt_compare 0 liefert */
static inline int rt_nan(rv v) {
    return v.tag == RT_F64 ? v.v.f != v.v.f : v.tag == RT_F32 && v.v.f32 != v.v.f32;
}
/* eine static const beim ersten Lesen: *place = v und *flag = 1, wenn kein anderer Thread
 * schneller war (R-12.8); gelesen wird *flag mit RT_LDACQ32 */
void rt_static_set(rv* place, int* flag, rv v);
rv rt_int_lit(const char* text, int negative, uint8_t tag);

/* ---------------------------------------------------------------- Native Grundwerte (M7)
 * Der Generator wertet reine Ausdrücke über Ganzzahlen mit Vorzeichen, char und bool direkt in
 * C aus (int64_t). Nur der schnelle Fall steht hier; alles andere (Überlauf, Division durch
 * null, Index außerhalb, Releasemodus) geht über die rv-Pfade oben und verhält sich damit
 * genau wie bisher. Mit CRES_NATCHECK prüft jeder Lesezugriff die Art des Werts. */
#ifdef CRES_NATCHECK
int64_t rn_check(const rv* x, uint8_t tag);
#define RN(x, tag) rn_check(&(x), (tag))
#else
#define RN(x, tag) ((x).v.i)
#endif

#if defined(_MSC_VER)
#define RN_INLINE static __forceinline
#else
#define RN_INLINE static inline __attribute__((always_inline))
#endif

/* langsame Fälle (cres_rt.c): über die rv-Pfade, damit wie im Interpreter */
int rn_arith_slow(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag);
int rn_neg_slow(int64_t* out, int64_t a, uint8_t tag);
int rn_incdec_slow(int64_t* out, int64_t a, int d, uint8_t tag);
int rn_index_slow(int64_t* out, rv obj, int64_t i);
int rn_len_slow(int64_t* out, rv obj, int bytes);

RN_INLINE rv rn_box(int64_t v, uint8_t tag) {
    return rv_mk(v, 0, tag, F_OWN);
}
/* M51: einen nativen Wert an einen rv-Ort schreiben; hält der Ort schon einen Wert dieser Art,
 * nur den Wert (8 Byte statt eines ganzen rv; ein Grundwert besitzt nichts) */
#define RN_SET(place, x, tg) do { rv* rn_p_ = &(place); int64_t rn_x_ = (x); if (rn_p_->tag == (tg)) rn_p_->v.i = rn_x_; else *rn_p_ = rn_box(rn_x_, (tg)); } while (0)
#define RN_SETF(place, x) do { rv* rn_p_ = &(place); double rn_x_ = (x); if (rn_p_->tag == RT_F64) rn_p_->v.f = rn_x_; else *rn_p_ = rv_f64(rn_x_); } while (0)
RN_INLINE int rn_fits(int64_t r, uint8_t tag) {
    switch (tag) {
    case RT_I8: return r >= -128 && r <= 127;
    case RT_I16: return r >= -32768 && r <= 32767;
    case RT_I32: return r >= INT32_MIN && r <= INT32_MAX;
    default: return 1;
    }
}
/* M34: dasselbe für jeden Ganzzahltyp; r ist der mathematische Wert (bei ui64 nur bis INT64_MAX).
 * Die Typen ohne Vorzeichen haben eigene Hilfen (rn_fits_any, rn_trunc_any, rn_arith_u, ...):
 * cl bettet jede Hilfe ein, bevor es den festen Typ auswertet, und mit allen Fällen in einer
 * Hilfe reichte dem Compiler bei sehr großen Funktionen der Speicher nicht mehr. */
RN_INLINE int rn_fits_any(int64_t r, uint8_t tag) {
    switch (tag) {
    case RT_U8: case RT_BYTE: return r >= 0 && r <= 255;
    case RT_U16: return r >= 0 && r <= 65535;
    case RT_U32: return r >= 0 && r <= 4294967295LL;
    case RT_U64: return r >= 0;
    default: return rn_fits(r, tag);
    }
}
/* a * b in 64 Bit; 1, wenn das Ergebnis nicht passt oder nicht ohne Weiteres feststeht (M34) */
RN_INLINE int rn_mul_i64(int64_t a, int64_t b, int64_t* r) {
#if defined(__GNUC__) || defined(__clang__)
    return __builtin_mul_overflow(a, b, r);
#elif defined(_MSC_VER) && defined(_M_X64)
    int64_t hi;
    *r = _mul128(a, b, &hi);
    return hi != (*r >> 63);
#else
    if (a < -2147483647 || a > 2147483647 || b < -2147483647 || b > 2147483647) return 1;
    *r = a * b;
    return 0;
#endif
}
RN_INLINE int rn_mul_u64(uint64_t a, uint64_t b, uint64_t* r) {
#if defined(__GNUC__) || defined(__clang__)
    return __builtin_mul_overflow(a, b, r);
#elif defined(_MSC_VER) && defined(_M_X64)
    uint64_t hi;
    *r = _umul128(a, b, &hi);
    return hi != 0;
#else
    if ((a | b) >> 32) return 1;
    *r = a * b;
    return 0;
#endif
}
/* M34: a op b in ui64; a und b sind die Bits des Werts */
RN_INLINE int rn_arith_u64(int64_t* out, int op, int64_t a, int64_t b) {
    uint64_t x = (uint64_t)a, y = (uint64_t)b, r;
    switch (op) {
    case OP_ADD:
        r = x + y;
        if (r < x) break;
        *out = (int64_t)r;
        return ST_OK;
    case OP_SUB:
        if (x < y) break;
        *out = (int64_t)(x - y);
        return ST_OK;
    case OP_MUL:
        if (rn_mul_u64(x, y, &r)) break;
        *out = (int64_t)r;
        return ST_OK;
    case OP_DIV:
        if (y == 0) break;
        *out = (int64_t)(x / y);
        return ST_OK;
    case OP_REM:
        if (y == 0) break;
        *out = (int64_t)(x % y);
        return ST_OK;
    case OP_AND: *out = a & b; return ST_OK;
    case OP_OR: *out = a | b; return ST_OK;
    case OP_XOR: *out = a ^ b; return ST_OK;
    default: break;
    }
    return rn_arith_slow(out, op, a, b, RT_U64);
}
/* a op b im Typ tag (Ganzzahl mit Vorzeichen; beide Werte liegen schon in tag) */
RN_INLINE int rn_arith(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) {
    int64_t r;
    switch (op) {
    case OP_ADD:
        if (tag == RT_I64 && ((b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b))) return rn_arith_slow(out, op, a, b, tag);
        r = a + b;
        break;
    case OP_SUB:
        if (tag == RT_I64 && ((b < 0 && a > INT64_MAX + b) || (b > 0 && a < INT64_MIN + b))) return rn_arith_slow(out, op, a, b, tag);
        r = a - b;
        break;
    case OP_MUL:
        if (rn_mul_i64(a, b, &r)) return rn_arith_slow(out, op, a, b, tag);
        break;
    case OP_DIV:
        if (b == 0 || b == -1) return rn_arith_slow(out, op, a, b, tag);
        r = a / b;
        break;
    case OP_REM:
        if (b == 0 || b == -1) return rn_arith_slow(out, op, a, b, tag);
        r = a % b;
        break;
    case OP_AND: *out = a & b; return ST_OK;
    case OP_OR: *out = a | b; return ST_OK;
    case OP_XOR: *out = a ^ b; return ST_OK;
    default: return rn_arith_slow(out, op, a, b, tag);
    }
    if (!rn_fits(r, tag)) return rn_arith_slow(out, op, a, b, tag);
    *out = r;
    return ST_OK;
}
RN_INLINE int rn_neg(int64_t* out, int64_t a, uint8_t tag) {
    if (a == INT64_MIN || !rn_fits(-a, tag)) return rn_neg_slow(out, a, tag);
    *out = -a;
    return ST_OK;
}
RN_INLINE int rn_incdec(int64_t* out, int64_t a, int d, uint8_t tag) {
    if ((d > 0 && a == INT64_MAX) || (d < 0 && a == INT64_MIN) || !rn_fits(a + d, tag)) return rn_incdec_slow(out, a, d, tag);
    *out = a + d;
    return ST_OK;
}
/* M34: dasselbe für die Typen ohne Vorzeichen (ui8, ui16, ui32, byte, ui64). Ein Wert steht als
 * sein mathematischer Wert in int64_t (höchstens 2³² - 1), bei ui64 als seine Bits. */
RN_INLINE int rn_arith_u(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) {
    int64_t r;
    if (tag == RT_U64) return rn_arith_u64(out, op, a, b);
    switch (op) {
    case OP_ADD: r = a + b; break;
    case OP_SUB: r = a - b; break;
    case OP_MUL:
        if (rn_mul_i64(a, b, &r)) return rn_arith_slow(out, op, a, b, tag);
        break;
    case OP_DIV:
        if (b == 0) return rn_arith_slow(out, op, a, b, tag);
        r = a / b;
        break;
    case OP_REM:
        if (b == 0) return rn_arith_slow(out, op, a, b, tag);
        r = a % b;
        break;
    case OP_AND: *out = a & b; return ST_OK;
    case OP_OR: *out = a | b; return ST_OK;
    case OP_XOR: *out = a ^ b; return ST_OK;
    default: return rn_arith_slow(out, op, a, b, tag);
    }
    if (!rn_fits_any(r, tag)) return rn_arith_slow(out, op, a, b, tag);
    *out = r;
    return ST_OK;
}
RN_INLINE int rn_neg_u(int64_t* out, int64_t a, uint8_t tag) {
    if (a != 0) return rn_neg_slow(out, a, tag);
    *out = 0;
    return ST_OK;
}
RN_INLINE int rn_incdec_u(int64_t* out, int64_t a, int d, uint8_t tag) {
    if (tag == RT_U64) {
        if ((d > 0 && (uint64_t)a == UINT64_MAX) || (d < 0 && a == 0)) return rn_incdec_slow(out, a, d, tag);
        *out = (int64_t)((uint64_t)a + (uint64_t)(int64_t)d);
        return ST_OK;
    }
    if (!rn_fits_any(a + d, tag)) return rn_incdec_slow(out, a, d, tag);
    *out = a + d;
    return ST_OK;
}
/* a[i] als Grundwert */
RN_INLINE int rn_index(int64_t* out, rv obj, int64_t i) {
    if (obj.tag == RT_OBJ) {
        RObj* o = (RObj*)obj.v.p;
        if (!o->cls && !o->ek && i >= 0 && i < o->len) {
            *out = o->slots[i].v.i;
            return ST_OK;
        }
    } else if (obj.tag == RT_SLICE && !((RObj*)obj.v.p)->ek && i >= 0 && i < (int64_t)obj.y - obj.x) {
        /* M17: Slice eines Vektors (x Anfang, y Ende) */
        *out = ((RObj*)obj.v.p)->slots[obj.x + i].v.i;
        return ST_OK;
    }
    return rn_index_slow(out, obj, i);
}
/* a[i] als Grundwert der Art k (M33): kompakter Vektor dieser Art, sonst wie rn_index */
RN_INLINE int rn_index_k(int64_t* out, rv obj, int64_t i, uint8_t k) {
    if (obj.tag == RT_OBJ) {
        RObj* o = (RObj*)obj.v.p;
        if (i >= 0 && i < o->len) {
            if (o->ek == k) { *out = rt_ek_geti(o->slots, k, i); return ST_OK; }
            if (!o->cls && !o->ek) { *out = o->slots[i].v.i; return ST_OK; }
        }
    } else if (obj.tag == RT_SLICE && i >= 0 && i < (int64_t)obj.y - obj.x) {
        RObj* o = (RObj*)obj.v.p;
        if (o->ek == k) { *out = rt_ek_geti(o->slots, k, obj.x + i); return ST_OK; }
        if (!o->ek) { *out = o->slots[obj.x + i].v.i; return ST_OK; }
    }
    return rn_index_slow(out, obj, i);
}
/* a[i] als f64 (M24) */
int rn_index_f_slow(double* out, rv obj, int64_t i);
RN_INLINE int rn_index_f(double* out, rv obj, int64_t i) {
    if (obj.tag == RT_OBJ) {
        RObj* o = (RObj*)obj.v.p;
        if (!o->cls && !o->ek && i >= 0 && i < o->len && o->slots[i].tag == RT_F64) {
            *out = o->slots[i].v.f;
            return ST_OK;
        }
    }
    return rn_index_f_slow(out, obj, i);
}
/* a[i] als f64 aus einem Vektor der Art k (RT_F64 oder RT_F32, M33) */
RN_INLINE int rn_index_fk(double* out, rv obj, int64_t i, uint8_t k) {
    if (obj.tag == RT_OBJ) {
        RObj* o = (RObj*)obj.v.p;
        if (i >= 0 && i < o->len) {
            if (o->ek == k) { *out = rt_ek_getf(o->slots, k, i); return ST_OK; }
            if (!o->cls && !o->ek && o->slots[i].tag == RT_F64) { *out = o->slots[i].v.f; return ST_OK; }
        }
    } else if (obj.tag == RT_SLICE && i >= 0 && i < (int64_t)obj.y - obj.x) {
        RObj* o = (RObj*)obj.v.p;
        if (o->ek == k) { *out = rt_ek_getf(o->slots, k, obj.x + i); return ST_OK; }
    }
    return rn_index_f_slow(out, obj, i);
}
/* a[i] = v mit einem Grundwert v (M17); der alte Wert ist ein Grundwert und braucht keine Freigabe */
int rn_set_index_slow(rv obj, int64_t i, rv val);
RN_INLINE int rn_set_index(rv obj, int64_t i, rv val) {
    rv* p = NULL;
    if (obj.tag == RT_OBJ) {
        RObj* o = (RObj*)obj.v.p;
        if (!o->cls && !o->ek && i >= 0 && i < o->len) p = &o->slots[i];
    } else if (obj.tag == RT_SLICE && !((RObj*)obj.v.p)->ek && i >= 0 && i < (int64_t)obj.y - obj.x) {
        p = &((RObj*)obj.v.p)->slots[obj.x + i];
    }
    if (p && p->tag < RT_STR) {
        *p = val;
        return ST_OK;
    }
    return rn_set_index_slow(obj, i, val);
}
/* a[i] = v mit einem Grundwert v der Art k (M33): kompakter Vektor dieser Art, sonst wie rn_set_index */
RN_INLINE int rn_set_index_k(rv obj, int64_t i, rv val, uint8_t k) {
    if (obj.tag == RT_OBJ) {
        RObj* o = (RObj*)obj.v.p;
        if (o->ek == k && i >= 0 && i < o->len) { rt_ek_seti(o->slots, k, i, val.v.i); return ST_OK; }
    } else if (obj.tag == RT_SLICE && i >= 0 && i < (int64_t)obj.y - obj.x) {
        RObj* o = (RObj*)obj.v.p;
        if (o->ek == k) { rt_ek_seti(o->slots, k, obj.x + i, val.v.i); return ST_OK; }
    }
    return rn_set_index(obj, i, val);
}
/* Element i (in den Grenzen) eines Vektors oder der Basis eines Bereichs als Grundwert der Art k,
 * für for über Grundwerte (M33) */
int64_t rn_at_slow(const RObj* o, int64_t i);
RN_INLINE int64_t rn_at_k(const RObj* o, int64_t i, uint8_t k) {
    if (o->ek == k) return rt_ek_geti(o->slots, k, i);
    if (!o->ek) return o->slots[i].v.i;
    return rn_at_slow(o, i);
}
double rn_at_f_slow(const RObj* o, int64_t i);
RN_INLINE double rn_at_fk(const RObj* o, int64_t i, uint8_t k) {
    if (o->ek == k) return rt_ek_getf(o->slots, k, i);
    if (!o->ek && o->slots[i].tag == RT_F64) return o->slots[i].v.f;
    return rn_at_f_slow(o, i);
}
RN_INLINE int rn_len(int64_t* out, rv obj, int bytes) {
    if (obj.tag == RT_OBJ && !((RObj*)obj.v.p)->cls) {
        *out = ((RObj*)obj.v.p)->len;
        return ST_OK;
    }
    if (obj.tag == RT_SLICE) {
        *out = rt_slice_len(obj);
        return ST_OK;
    }
    return rn_len_slow(out, obj, bytes);
}
/* M31: Elementzeiger und Länge eines Vektors oder Bereichs, vor einer Schleife ohne Aufruf
 * einmal bestimmt; Länge -1: kein solcher Wert, die Zugriffe nehmen den allgemeinen Weg.
 * Die Grenze prüft weiter jeder Zugriff. */
RN_INLINE rv* rn_span_base(rv obj) {
    if (obj.tag == RT_OBJ && !((RObj*)obj.v.p)->cls) return ((RObj*)obj.v.p)->slots;
    if (obj.tag == RT_SLICE) return ((RObj*)obj.v.p)->slots + obj.x;
    return NULL;
}
RN_INLINE int64_t rn_span_len(rv obj) {
    if (obj.tag == RT_OBJ && !((RObj*)obj.v.p)->cls && !((RObj*)obj.v.p)->ek) return ((RObj*)obj.v.p)->len;
    if (obj.tag == RT_SLICE && !((RObj*)obj.v.p)->ek && obj.x != obj.y) return (int64_t)obj.y - obj.x;
    return -1;
}
/* M33: dasselbe für einen kompakten Vektor der Art k; der Zeiger zeigt auf das erste Element
 * (des Bereichs), die Länge ist -1, wenn der Wert kein solcher Vektor ist */
RN_INLINE rv* rn_span_base_k(rv obj, uint8_t k) {
    if (obj.tag == RT_OBJ) return ((RObj*)obj.v.p)->slots;
    if (obj.tag == RT_SLICE) return (rv*)((char*)((RObj*)obj.v.p)->slots + (int64_t)obj.x * rt_ek_width(k));
    return NULL;
}
RN_INLINE int64_t rn_span_len_k(rv obj, uint8_t k) {
    if (obj.tag == RT_OBJ && ((RObj*)obj.v.p)->ek == k) return ((RObj*)obj.v.p)->len;
    if (obj.tag == RT_SLICE && ((RObj*)obj.v.p)->ek == k && obj.x != obj.y) return (int64_t)obj.y - obj.x;
    return -1;
}
RN_INLINE int rn_hlen(int64_t* out, int64_t hn, rv obj) {
    if (hn >= 0) { *out = hn; return ST_OK; }
    return rn_len(out, obj, 0);
}
RN_INLINE int rn_hindex(int64_t* out, rv* hp, int64_t hn, rv obj, int64_t i) {
    if (i >= 0 && i < hn) { *out = hp[i].v.i; return ST_OK; }
    return rn_index(out, obj, i);
}
RN_INLINE int rn_hindex_f(double* out, rv* hp, int64_t hn, rv obj, int64_t i) {
    if (i >= 0 && i < hn && hp[i].tag == RT_F64) { *out = hp[i].v.f; return ST_OK; }
    return rn_index_f(out, obj, i);
}
RN_INLINE int rn_hindex_k(int64_t* out, rv* hp, int64_t hn, rv obj, int64_t i, uint8_t k) {
    if (i >= 0 && i < hn) { *out = rt_ek_geti(hp, k, i); return ST_OK; }
    return rn_index_k(out, obj, i, k);
}
/* M34: a[i] = v über Zeiger und Länge von vor der Schleife; die Länge ändert kein Schreiben */
RN_INLINE int rn_hset_index(rv* hp, int64_t hn, rv obj, int64_t i, rv val) {
    if (i >= 0 && i < hn && hp[i].tag < RT_STR) { hp[i] = val; return ST_OK; }
    return rn_set_index(obj, i, val);
}
RN_INLINE int rn_hset_index_k(rv* hp, int64_t hn, rv obj, int64_t i, rv val, uint8_t k) {
    if (i >= 0 && i < hn) { rt_ek_seti(hp, k, i, val.v.i); return ST_OK; }
    return rn_set_index_k(obj, i, val, k);
}
RN_INLINE int rn_hindex_fk(double* out, rv* hp, int64_t hn, rv obj, int64_t i, uint8_t k) {
    if (i >= 0 && i < hn) { *out = rt_ek_getf(hp, k, i); return ST_OK; }
    return rn_index_fk(out, obj, i, k);
}

/* ---------------------------------------------------------------- Weitere native Fälle (M17)
 * f64 als double, Schiebungen, cast zwischen Ganzzahlen und f64 und im Releasemodus die Rechnung
 * modulo 2ⁿ (R-12.5). Auch hier steht nur der schnelle Fall; alles andere geht über die rv-Pfade. */
#ifdef CRES_NATCHECK
double rn_checkf(const rv* x);
#define RNF(x) rn_checkf(&(x))
#else
#define RNF(x) ((x).v.f)
#endif
int rn_shift_slow(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag);
int rn_f2i_slow(int64_t* out, double x, uint8_t tag);
int rn_cast_i_slow(int64_t* out, int64_t x, uint8_t tag);
int rn_cast_u_slow(int64_t* out, int64_t x, uint8_t tag);
double rn_i2f_slow(int64_t x);
double rn_fmod(double a, double b);
RN_INLINE double rn_fdiv(double a, double b) { return a / b; }

/* auf die Breite von tag gekürzt, mit Vorzeichen */
RN_INLINE int64_t rn_trunc(int64_t r, uint8_t tag) {
    switch (tag) {
    case RT_I8: return (int8_t)r;
    case RT_I16: return (int16_t)r;
    case RT_I32: return (int32_t)r;
    default: return r;
    }
}
/* M34: dasselbe für jeden Ganzzahltyp */
RN_INLINE int64_t rn_trunc_any(int64_t r, uint8_t tag) {
    switch (tag) {
    case RT_U8: case RT_BYTE: return (uint8_t)r;
    case RT_U16: return (uint16_t)r;
    case RT_U32: return (uint32_t)r;
    default: return rn_trunc(r, tag);
    }
}
RN_INLINE int rn_bits(uint8_t tag) {
    switch (tag) {
    case RT_I8: case RT_U8: case RT_BYTE: return 8;
    case RT_I16: case RT_U16: return 16;
    case RT_I32: case RT_U32: return 32;
    default: return 64;
    }
}
/* a << b bzw. a >> b im Typ tag (R-4.16): Bits, die links herausfallen, entfallen */
RN_INLINE int rn_shift(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) {
    if (b >= 0 && b < rn_bits(tag)) {
        /* ui32 in 32 Bit geschoben: das Ergebnis ist ohne weiteren Schritt auf die Breite gekürzt */
        if (op == OP_SHL) *out = tag == RT_U32 ? (int64_t)((uint32_t)a << b) : rn_trunc_any((int64_t)((uint64_t)a << b), tag);
        else if (tag == RT_U64) *out = (int64_t)((uint64_t)a >> b);
        else *out = a >> b;
        return ST_OK;
    }
    return rn_shift_slow(out, op, a, b, tag);
}
/* M34: dasselbe mit einer festen Schiebeweite b in 0 bis Breite - 1: ein Ausdruck, der nicht scheitert */
RN_INLINE int64_t rn_shl_k(int64_t a, int b, uint8_t tag) {
    return tag == RT_U32 ? (int64_t)((uint32_t)a << b) : rn_trunc_any((int64_t)((uint64_t)a << b), tag);
}
RN_INLINE int64_t rn_shr_k(int64_t a, int b, uint8_t tag) {
    return tag == RT_U64 ? (int64_t)((uint64_t)a >> b) : tag == RT_U32 ? (int64_t)((uint32_t)a >> b) : a >> b;
}
/* Releasemodus: Überlauf rechnet modulo 2ⁿ (R-4.14); Division durch null bleibt ein Programmfehler */
RN_INLINE int rn_arith_rel(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) {
    switch (op) {
    case OP_ADD: *out = rn_trunc((int64_t)((uint64_t)a + (uint64_t)b), tag); return ST_OK;
    case OP_SUB: *out = rn_trunc((int64_t)((uint64_t)a - (uint64_t)b), tag); return ST_OK;
    case OP_MUL: *out = rn_trunc((int64_t)((uint64_t)a * (uint64_t)b), tag); return ST_OK;
    case OP_DIV:
        if (b == 0) break;
        *out = b == -1 ? rn_trunc((int64_t)(0ULL - (uint64_t)a), tag) : a / b;
        return ST_OK;
    case OP_REM:
        if (b == 0) break;
        *out = b == -1 ? 0 : a % b;
        return ST_OK;
    case OP_AND: *out = a & b; return ST_OK;
    case OP_OR: *out = a | b; return ST_OK;
    case OP_XOR: *out = a ^ b; return ST_OK;
    default: break;
    }
    return rn_arith_slow(out, op, a, b, tag);
}
RN_INLINE int rn_neg_rel(int64_t* out, int64_t a, uint8_t tag) {
    *out = rn_trunc((int64_t)(0ULL - (uint64_t)a), tag);
    return ST_OK;
}
RN_INLINE int rn_incdec_rel(int64_t* out, int64_t a, int d, uint8_t tag) {
    *out = rn_trunc((int64_t)((uint64_t)a + (uint64_t)(int64_t)d), tag);
    return ST_OK;
}
/* M34: dasselbe für die Typen ohne Vorzeichen; Division und Rest rechnen ohne Vorzeichen */
RN_INLINE int rn_arith_u_rel(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag) {
    switch (op) {
    case OP_ADD: *out = rn_trunc_any((int64_t)((uint64_t)a + (uint64_t)b), tag); return ST_OK;
    case OP_SUB: *out = rn_trunc_any((int64_t)((uint64_t)a - (uint64_t)b), tag); return ST_OK;
    case OP_MUL: *out = rn_trunc_any((int64_t)((uint64_t)a * (uint64_t)b), tag); return ST_OK;
    case OP_DIV:
        if (b == 0) break;
        *out = (int64_t)((uint64_t)a / (uint64_t)b);
        return ST_OK;
    case OP_REM:
        if (b == 0) break;
        *out = (int64_t)((uint64_t)a % (uint64_t)b);
        return ST_OK;
    case OP_AND: *out = a & b; return ST_OK;
    case OP_OR: *out = a | b; return ST_OK;
    case OP_XOR: *out = a ^ b; return ST_OK;
    default: break;
    }
    return rn_arith_slow(out, op, a, b, tag);
}
RN_INLINE int rn_neg_u_rel(int64_t* out, int64_t a, uint8_t tag) {
    *out = rn_trunc_any((int64_t)(0ULL - (uint64_t)a), tag);
    return ST_OK;
}
RN_INLINE int rn_incdec_u_rel(int64_t* out, int64_t a, int d, uint8_t tag) {
    *out = rn_trunc_any((int64_t)((uint64_t)a + (uint64_t)(int64_t)d), tag);
    return ST_OK;
}
/* cast<f64> einer Ganzzahl: exakt bis 2⁵³, sonst gerundet wie rt_cast_prim */
RN_INLINE double rn_i2f(int64_t x) {
    if (x >= -9007199254740992LL && x <= 9007199254740992LL) return (double)x;
    return rn_i2f_slow(x);
}
/* cast<iN> eines f64: abgeschnitten zur Null hin; außerhalb des Bereichs und NaN über rt_cast_prim */
RN_INLINE int rn_f2i(int64_t* out, double x, uint8_t tag) {
    if (x > -9.0e18 && x < 9.0e18) {
        int64_t t = (int64_t)x;
        if (rn_fits_any(t, tag)) {
            *out = t;
            return ST_OK;
        }
    }
    return rn_f2i_slow(out, x, tag);
}
/* cast<iN> einer breiteren Ganzzahl */
RN_INLINE int rn_cast_i(int64_t* out, int64_t x, uint8_t tag) {
    if (rn_fits_any(x, tag)) {
        *out = x;
        return ST_OK;
    }
    return rn_cast_i_slow(out, x, tag);
}
/* M34: cast aus ui64 (x sind die Bits) in einen anderen Ganzzahltyp */
RN_INLINE int rn_cast_u(int64_t* out, int64_t x, uint8_t tag) {
    if (x >= 0 && rn_fits_any(x, tag)) {
        *out = x;
        return ST_OK;
    }
    return rn_cast_u_slow(out, x, tag);
}
/* M34: cast<f64> eines ui64 */
RN_INLINE double rn_u2f(int64_t x) { return (double)(uint64_t)x; }

/* ---------------------------------------------------------------- f32 als float (M34)
 * Rechnen, Vergleichen und Negieren stehen direkt in C; die Laufzeit rechnet f32 ebenfalls in
 * float (rt_arith). Umwandlungen aus Ganzzahlen gehen wie dort über double. */
#ifdef CRES_NATCHECK
float rn_checkg(const rv* x);
#define RNG(x) rn_checkg(&(x))
#else
#define RNG(x) ((x).v.f32)
#endif
float rn_gmod(float a, float b);
RN_INLINE float rn_gdiv(float a, float b) { return a / b; }
/* R-4.11: direkt auf f32 runden (über double gäbe es zwei Rundungen) */
RN_INLINE float rn_i2g(int64_t x) { return (float)x; }
RN_INLINE float rn_u2g(int64_t x) { return (float)(uint64_t)x; }

/* eingebaute Funktionen und Methoden */
int rt_print(rv v);
int rt_builtin_method(rv* out, rv recv, const char* name, int n, rv* args);
/* Nummern der eingebauten Methoden (M7); dieselbe Liste steht in CGen.cres (builtinMethodIds) */
#define BM_LIST(X) \
    X(abs) X(byteAt) X(bytes) X(clear) X(contains) X(endsWith) X(first) X(indexOf) \
    X(insert) X(isDigit) X(isLetter) X(isLower) X(isUpper) X(isWhitespace) X(last) X(max) \
    X(min) X(partitionPoint) X(pop) X(push) X(remove) X(replace) X(sort) X(sortBy) \
    X(split) X(startsWith) X(substring) X(toLower) X(toString) X(toUpper) X(trim) X(tryAdd) \
    X(tryMul) X(trySub) \
    X(addAll) X(append) X(chars) X(compareIgnoreCase) X(digitValue) X(equalsIgnoreCase) X(isEmpty) X(isFinite) \
    X(isInfinite) X(isNaN) X(lastIndexOf) X(leadingZeros) X(popCount) X(reserve) X(sign) X(swap) \
    X(trailingZeros) X(trimEnd) X(trimStart)
enum {
    BM_NONE = 0,
#define BM_X(x) BM_##x,
    BM_LIST(BM_X)
#undef BM_X
    BM_COUNT
};
int rt_bm_id(const char* name);
int rt_bm(rv* out, rv recv, int id, int n, rv* args);
/* push auf einen Vektor ohne Verteiler (M7); andere Empfänger wie rt_bm */
RN_INLINE int rt_bm_push(rv* out, rv recv, rv x) {
    if (recv.tag == RT_OBJ && !((RObj*)recv.v.p)->cls) {
        RObj* o = (RObj*)recv.v.p;
        if (o->len < o->cap && !o->ek) o->slots[o->len++] = x;
        else if (o->len < o->cap && o->ek == x.tag && x.tag != RT_TUP) rt_ek_seti(o->slots, x.tag, o->len++, x.v.i);
        else rt_vec_push(o, x);
        *out = rv_void();
        return ST_OK;
    }
    return rt_bm(out, recv, BM_push, 1, &x);
}
/* pop von einem Vektor ohne Verteiler (M31); andere Empfänger und der leere Vektor wie rt_bm */
RN_INLINE int rt_bm_pop(rv* out, rv recv, rv* args) {
    if (recv.tag == RT_OBJ && !((RObj*)recv.v.p)->cls && ((RObj*)recv.v.p)->len > 0) {
        RObj* o = (RObj*)recv.v.p;
        if (o->ek == RT_TUP) return rt_bm(out, recv, BM_pop, 0, args);
        if (o->ek) { o->len--; *out = rt_ek_load(o, o->len); return ST_OK; }
        *out = o->slots[--o->len];
        return ST_OK;
    }
    return rt_bm(out, recv, BM_pop, 0, args);
}
/* M34: push und pop mit der Art k der Elemente nach dem statischen Typ: der kompakte Vektor
 * dieser Art direkt, alles andere (Vektor aus rv, voll, leer) wie rt_bm_push und rt_bm_pop */
int rn_push_slow(rv recv, rv x);
/* M46: v.swap(i, j) ohne Verteiler; anderes als ein Vektor wie rt_bm */
int rt_vec_swap(rv recv, int64_t i, int64_t j);
/* R-13.10: der Cursor einer for-Schleife als Argument von done, at und next: geliehen, ein
   shared-Cursor als eigene Kopie (der Parameter gibt sie am Ende des Aufrufs frei) */
RV_INLINE rv rt_iter_arg(rv cur) {
    if (cur.tag == RT_OBJ && cur.form == F_SHARED) return rt_own_copy(cur);
    return rv_view(cur);
}
/* M48: swap on a vector of rv or i64 elements without a call; everything else through rt_vec_swap */
RV_INLINE int rn_vec_swap(rv recv, int64_t i, int64_t j) {
    if (recv.tag == RT_OBJ) {
        RObj* o = (RObj*)recv.v.p;
        if (!o->cls && (uint64_t)i < (uint64_t)o->len && (uint64_t)j < (uint64_t)o->len) {
            if (o->ek == RT_I64) { int64_t* p = (int64_t*)o->slots; int64_t a = p[i]; p[i] = p[j]; p[j] = a; return ST_OK; }
            if (!o->ek) { rv a = o->slots[i]; o->slots[i] = o->slots[j]; o->slots[j] = a; return ST_OK; }
        }
    }
    return rt_vec_swap(recv, i, j);
}
int rn_pop_slow(int64_t* out, rv recv);
int rn_pop_f_slow(double* out, rv recv);
RN_INLINE int rn_push_k(rv recv, rv x, uint8_t k) {
    if (recv.tag == RT_OBJ) {
        RObj* o = (RObj*)recv.v.p;
        if (!o->cls && o->ek == k && o->len < o->cap) {
            rt_ek_seti(o->slots, k, o->len++, x.v.i);
            return ST_OK;
        }
    }
    return rn_push_slow(recv, x);
}
RN_INLINE int rn_pop_k(int64_t* out, rv recv, uint8_t k) {
    if (recv.tag == RT_OBJ) {
        RObj* o = (RObj*)recv.v.p;
        if (!o->cls && o->ek == k && o->len > 0) {
            *out = rt_ek_geti(o->slots, k, --o->len);
            return ST_OK;
        }
    }
    return rn_pop_slow(out, recv);
}
RN_INLINE int rn_pop_fk(double* out, rv recv, uint8_t k) {
    if (recv.tag == RT_OBJ) {
        RObj* o = (RObj*)recv.v.p;
        if (!o->cls && o->ek == k && o->len > 0) {
            *out = rt_ek_getf(o->slots, k, --o->len);
            return ST_OK;
        }
    }
    return rn_pop_f_slow(out, recv);
}
/* insert und remove mit der Art k der Elemente; alles andere über rt_bm */
int rn_insert_k(rv recv, int64_t i, rv x, uint8_t k);
int rn_remove_k(int64_t* out, rv recv, int64_t i, uint8_t k);
int rn_remove_fk(double* out, rv recv, int64_t i, uint8_t k);
/* M34: Map.get und Map.contains, Set.contains mit einem Ganzzahlschlüssel der Art ktag als C-Wert */
int rn_map_get_k(rv* out, rv self, int64_t key, uint8_t ktag);
int rn_coll_contains_k(rv* out, rv self, int64_t key, uint8_t ktag, int map);
/* direkte Einstiege für Map, Set und StringBuilder (M31): wie rt_native mit dem Namen der Methode */
int rt_map_length(rv* out, rv self, rv* args);
int rt_map_contains(rv* out, rv self, rv* args);
int rt_map_get(rv* out, rv self, rv* args);
int rt_map_at(rv* out, rv self, rv* args);
int rt_map_put(rv* out, rv self, rv* args);
int rt_set_length(rv* out, rv self, rv* args);
int rt_set_contains(rv* out, rv self, rv* args);
int rt_set_add(rv* out, rv self, rv* args);
/* M51: dasselbe mit einem geliehenen Tupel-Literal als Schlüssel (args[0]) */
int rt_map_put_b(rv* out, rv self, rv* args);
int rt_set_add_b(rv* out, rv self, rv* args);
int rt_map_getOrPut(rv* out, rv self, rv* args);
int rt_map_remove(rv* out, rv self, rv* args);
int rt_set_remove(rv* out, rv self, rv* args);
int rt_coll_begin(rv* out, rv self, rv* args);
int rt_coll_next(rv* out, rv self, rv* args);
int rt_map_done(rv* out, rv self, rv* args);
int rt_set_done(rv* out, rv self, rv* args);
int rt_map_cursor(rv* out, rv self, rv* args);
int rt_set_cursor(rv* out, rv self, rv* args);
int rt_map_cursor_n(rv* out, RObj* o, int64_t i);
int rt_set_cursor_n(rv* out, RObj* o, int64_t i);
int rt_vec_drop_slot(rv* out, rv self, rv* args);
int rt_vec_close_gap(rv* out, rv self, rv* args);
int rt_sb_length(rv* out, rv self, rv* args);
int rt_sb_toString(rv* out, rv self, rv* args);
int rt_sb_append(rv* out, rv self, rv* args);
int rt_sb_appendChar(rv* out, rv self, rv* args);
int rt_sb_appendNum(rv* out, rv self, rv* args);
int rt_builtin_static(rv* out, uint8_t ptag, const char* name, int n, rv* args);
int rt_prim_mixin(rv* out, const char* name, rv v, rv* args, int* handled);
int rt_hash(int64_t* out, rv v);
int rt_native(rv* out, const char* name, rv self, int n, rv* args, int mut_this, int at_cursor);
/* Sperren und atomare Werte (R-16.38 bis R-16.45); CGen ruft sie direkt auf */
int rt_sync_lock_call(rv* ret, rv self, rv body, int result, const char* label);
int rt_sync_Mutex_make(rv* ret, rv self, rv* args);
int rt_sync_RwLock_make(rv* ret, rv self, rv* args);
int rt_sync_Mutex_clone(rv* ret, rv self, rv* args);
int rt_sync_RwLock_clone(rv* ret, rv self, rv* args);
int rt_sync_Mutex_close(rv* ret, rv self, rv* args);
int rt_sync_RwLock_close(rv* ret, rv self, rv* args);
int rt_sync_Mutex_place(rv* ret, rv self, rv* args);
int rt_sync_RwLock_place(rv* ret, rv self, rv* args);
int rt_sync_Mutex_view(rv* ret, rv self, rv* args);
int rt_sync_RwLock_view(rv* ret, rv self, rv* args);
int rt_sync_Mutex_acquire(rv* ret, rv self, rv* args);
int rt_sync_RwLock_acquire(rv* ret, rv self, rv* args);
int rt_sync_Mutex_acquireNanos(rv* ret, rv self, rv* args);
int rt_sync_Mutex_unlock(rv* ret, rv self, rv* args);
int rt_sync_RwLock_unlock(rv* ret, rv self, rv* args);
int rt_sync_Mutex_awaitChange(rv* ret, rv self, rv* args);
int rt_sync_Mutex_awaitChangeNanos(rv* ret, rv self, rv* args);
int rt_sync_RwLock_acquireRead(rv* ret, rv self, rv* args);
int rt_sync_RwLock_unlockRead(rv* ret, rv self, rv* args);
int rt_sync_AtomicI64_make(rv* ret, rv self, rv* args);
int rt_sync_AtomicBool_make(rv* ret, rv self, rv* args);
int rt_sync_AtomicI64_clone(rv* ret, rv self, rv* args);
int rt_sync_AtomicBool_clone(rv* ret, rv self, rv* args);
int rt_sync_AtomicI64_close(rv* ret, rv self, rv* args);
int rt_sync_AtomicBool_close(rv* ret, rv self, rv* args);
int rt_sync_AtomicI64_load(rv* ret, rv self, rv* args);
int rt_sync_AtomicBool_load(rv* ret, rv self, rv* args);
int rt_sync_AtomicI64_store(rv* ret, rv self, rv* args);
int rt_sync_AtomicBool_store(rv* ret, rv self, rv* args);
int rt_sync_AtomicI64_swap(rv* ret, rv self, rv* args);
int rt_sync_AtomicBool_swap(rv* ret, rv self, rv* args);
int rt_sync_AtomicI64_compareSet(rv* ret, rv self, rv* args);
int rt_sync_AtomicBool_compareSet(rv* ret, rv self, rv* args);

/* Hilfen für den erzeugten Code */
/* convert in einen Zahltyp */
static inline rv rt_conv_num(rv v, uint8_t p) {
    if (v.tag >= RT_I8 && v.tag <= RT_F64 && v.tag != p) return rt_num_to(v, p);
    return v;
}
/* gespeicherter String besitzt seinen Text; gespeicherter weak-Verweis wird gezählt */
static inline rv rt_own_str(rv v) {
    if ((v.tag == RT_STR && v.form == F_BORROW) || (v.tag == RT_OBJ && v.form == F_WEAKB)) return rt_promote_slow(v);
    return v;
}
rv rt_temp_str(rv v);
int rt_case_int(rv v, uint64_t mag, int neg);
int rt_variant_is(rv v, int32_t def, int64_t idx);
rv rt_variant_item(rv v, int i);
rv rt_str_char_at(RStr* s, int64_t pos);
int64_t rt_str_char_len(RStr* s, int64_t pos);
int rt_fatal_text(const char* name, rv msg);
const RTy** rt_targs_copy(const RTy** a, int n);
const RTy* rt_targ(rv self, int32_t cls, int idx);
int rt_new_param(rv* out, const RTy* t);
int rt_no_method(rv* ret, rv self, rv* args);
/* Typargumente für den nächsten Aufruf einer generischen Methode (R-7.26) */
void rt_set_mtargs(const RTy** t);
const RTy** rt_take_mtargs(void);

/* C-Anbindung (Kapitel 15) */
/* M35: eine C-Bibliothek, die das Programm selbst lädt, mit wählbaren Dateinamen (R-15.21);
 * optional wird sie erst beim ersten Aufruf oder bei der ersten Frage geladen (R-15.22).
 * Der erzeugte Code legt je Bibliothek einen Eintrag an und meldet die optionalen an. */
typedef struct RtNativeLib {
    const char* name;
    const char* const* files;   /* Dateinamen, der Reihe nach versucht */
    int nfiles;
    const char* const* dirs;    /* nativePaths */
    int ndirs;
    const char* const* syms;    /* deklarierte Symbole */
    void** const* slots;        /* je Symbol der Zeiger, in den seine Adresse kommt */
    int nsyms;
    volatile int state;         /* 0 noch nicht versucht, 1 geladen, 2 nicht verfügbar; außerhalb
                                 * von native_mu nur mit RT_LDACQ32 gelesen (M52) */
    void* handle;
    char* problem;
    char* file;
    struct RtNativeLib* next;
} RtNativeLib;
void rt_native_register(RtNativeLib* l);
int rt_native_lazy(RtNativeLib* l, const char* fn);
int rt_native_load_lib(RtNativeLib* l);
extern int (*rt_native_load)(void);              /* Debugmodus: lädt die Bibliotheken vor main */
/* Eine C-Funktion, die das Programm bindet: Der erzeugte Code nennt sie name, das Symbol heißt sym
 * (R-15.3). So kann sie heißen wie etwas aus dieser Datei oder aus einer Kopfdatei von C. */
#if defined(_MSC_VER)
#define RT_NATIVE_FN(ret, name, sym, ...) \
    __pragma(comment(linker, "/alternatename:" #name "=" sym)) extern ret name(__VA_ARGS__)
#else
#define RT_NATIVE_STR1(x) #x
#define RT_NATIVE_STR(x) RT_NATIVE_STR1(x)
#define RT_NATIVE_FN(ret, name, sym, ...) \
    extern ret name(__VA_ARGS__) __asm__(RT_NATIVE_STR(__USER_LABEL_PREFIX__) sym)
#endif
void* rt_native_open(const char* lib, const char* file, const char* const* dirs, int ndirs);
void* rt_native_sym(void* h, const char* lib, const char* name);
void rt_native_flush(void);
void rt_native_done(void);
int rt_native_end(void);
int rt_native_cancel(rv* ret);
void rt_native_cpp_fail(const char* fn, const char* text);
/* Rückrufe (R-15.24 bis R-15.28): Kontext eines Funktionswerts, den C aufruft */
#define RT_CB_LIVE 0x43624c76u
typedef struct RtCb {
    rv f;
    int64_t tid;                /* der Thread, der ihn übergeben hat (R-15.27) */
    uint32_t live;
    int32_t running;            /* so oft läuft er gerade, geschachtelt (R-15.26) */
    struct RtCb* next;          /* native_cb_lose */
} RtCb;
void rt_native_cb_lend(RtCb* cb, rv f);
int rt_native_cb_enter(RtCb* cb);
int rt_native_cb_leave(RtCb* cb, int st);
RtCb* rt_native_cb_own(rv f);
void rt_native_cb_release(void* ctx);
int rt_native_cb_str(rv* out, const char* s, int nullable);
rv rt_native_cb_bytes(const uint8_t* p, size_t n);
int rt_native_str(const char** out, rv v, const char* param, const char* fn);
int rt_native_ret_str(rv* out, const char* s, int nullable, const char* fn);
uint8_t* rt_native_bytes(rv v, size_t* len);
void rt_native_bytes_end(rv v, uint8_t* b, size_t len, int write);
int rt_native_handle(rv* out, const RClass* c, void* p, int nullable, const char* fn);
int rt_native_give(rv v);

/* Dieselben Hilfen als Funktionen: In einer langen Anweisung und in einer langen Funktion ruft der
 * erzeugte Code sie auf, statt sie einzubetten (CGen.farText setzt dort die Namen um). Die Bauzeit und
 * der Speicher von cl wachsen mit dem Quadrat der eingebetteten Verzweigungen: 300 Summanden oder 250
 * Anweisungen einer Funktion kosteten rund eine halbe Minute. */
rv rv_view_f(rv v);
rv rv_uint_f(uint64_t v, uint8_t tag);
rv rv_bool_f(int b);
int rv_truthy_f(rv v);
rv rn_box_f(int64_t v, uint8_t tag);
rv rt_lit_f(RStr** cache, const char* s, int64_t len);
rv rt_promote_f(rv v);
rv rt_temp_f(rv v);
int rt_drop_f(rv v);
int rt_trelease_f(int64_t mark, int st);
rv rt_copy_var_f(rv* cell);
rv rt_transfer_var_f(rv* cell);
rv rt_own_str_f(rv v);
int rt_check_lock_f(RObj* o, int mutable, int line);
RObj* rt_ref_obj_f(rv v);
int rt_scope_drop_f(int st, rv* vars, int n);
int rt_equal_f(int* out, rv a, rv b);
int rt_compare_f(int* out, rv a, rv b);
int rt_arith_f(rv* out, int op, rv a, rv b);
int rt_index_f(rv* out, rv obj, rv idx);
int rt_index_slot_f(rv** out, rv obj, rv idx);
int rt_member_len_f(rv* out, rv obj, int bytes);
rv rt_conv_num_f(rv v, uint8_t p);
int rn_arith_f(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag);
int rn_arith_u_f(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag);
int rn_arith_rel_f(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag);
int rn_arith_u_rel_f(int64_t* out, int op, int64_t a, int64_t b, uint8_t tag);
int rn_len_f(int64_t* out, rv obj, int bytes);
int rn_index_k_f(int64_t* out, rv obj, int64_t i, uint8_t k);
int rn_index_fk_f(double* out, rv obj, int64_t i, uint8_t k);
int rn_index_ref_f(rv** out, rv obj, int64_t i);
int rn_set_index_k_f(rv obj, int64_t i, rv val, uint8_t k);
int rt_bm_push_f(rv* out, rv recv, rv x);
int rn_push_k_f(rv recv, rv x, uint8_t k);
/* um eine lange Funktion: cl optimiert sie nicht, sonst baute es daran viele Minuten */
#if defined(_MSC_VER) && !defined(__clang__)
#define RT_LONG_BEGIN __pragma(optimize("", off))
#define RT_LONG_END __pragma(optimize("", on))
#else
#define RT_LONG_BEGIN
#define RT_LONG_END
#endif

/* Start */
int rt_main(int argc, char** argv, int (*body)(rv* ret, rv args), int release);

#endif
