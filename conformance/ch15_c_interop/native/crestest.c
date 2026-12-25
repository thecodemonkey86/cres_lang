/* C-Testbibliothek für die Konformitätstests von Kapitel 15 (C-Anbindung).
 *
 * Der Testlauf übersetzt diese Datei vor den Tests zu einer gemeinsam genutzten Bibliothek
 * im Ordner build/ daneben: crestest.dll (mit crestest.lib) unter Windows, libcrestest.so unter
 * Linux, libcrestest.dylib unter macOS. Die Testprojekte nennen diesen Ordner in nativePaths.
 * Alle Namen beginnen mit tl_, damit sie keinen Namen einer C-Laufzeit einer Implementierung
 * treffen (die von crescc beginnen mit rt_).
 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif

/* ------------------------------------------------------------ Ganzzahlen (R-15.6) */

API int32_t tl_add_i32(int32_t a, int32_t b) { return a + b; }
API int64_t tl_mul_i64(int64_t a, int64_t b) { return a * b; }
API int8_t tl_neg_i8(int8_t a) { return (int8_t)-a; }
API int16_t tl_twice_i16(int16_t a) { return (int16_t)(a * 2); }
API uint8_t tl_inc_u8(uint8_t a) { return (uint8_t)(a + 1); }
API uint16_t tl_inc_u16(uint16_t a) { return (uint16_t)(a + 1); }
API uint32_t tl_xor_u32(uint32_t a, uint32_t b) { return a ^ b; }
API uint64_t tl_max_u64(void) { return UINT64_MAX; }
API uint8_t tl_not_byte(uint8_t b) { return (uint8_t)~b; }

/* Viele Parameter gemischter Art: prüft die Aufrufkonvention über die Register hinaus. */
API int64_t tl_sum8(int8_t a, int16_t b, int32_t c, int64_t d, uint8_t e, uint16_t f, uint32_t g, uint64_t h) {
    return (int64_t)a + b + c + d + e + f + (int64_t)g + (int64_t)h;
}

/* ------------------------------------------------------------ Gleitkomma und bool */

API double tl_scale(double x, float factor) { return x * (double)factor; }
API float tl_half(float x) { return x / 2.0f; }
API bool tl_and(bool a, bool b) { return a && b; }
API bool tl_is_positive(double x) { return x > 0.0; }
API double tl_mix(int32_t a, double b, int64_t c, float d, bool e, double f, uint8_t g, double h, double i, double j) {
    return a + b + (double)c + d + (e ? 1.0 : 0.0) + f + g + h + i + j;
}

/* ------------------------------------------------------------ Strings (R-15.7, R-15.8) */

static char greeting[256];

API const char* tl_greet(const char* name) {
    snprintf(greeting, sizeof greeting, "Hallo, %s!", name);
    return greeting;
}

API int64_t tl_byte_length(const char* s) { return (int64_t)strlen(s); }

API const char* tl_unicode(void) { return "gr\xC3\xBC\xC3\x9F" "e \xE2\x82\xAC"; }

API const char* tl_maybe(bool give) { return give ? "da" : NULL; }

API const char* tl_null_string(void) { return NULL; }

API const char* tl_invalid_utf8(void) { return "\xFF\xFE"; }

/* ------------------------------------------------------------ byte[] (R-15.9) */

API uint32_t tl_sum_bytes(const uint8_t* data, size_t len) {
    uint32_t s = 0;
    for (size_t i = 0; i < len; i++) {
        s += data[i];
    }
    return s;
}

API void tl_fill(uint8_t* data, size_t len, uint8_t value) {
    for (size_t i = 0; i < len; i++) {
        data[i] = (uint8_t)(value + i);
    }
}

API int64_t tl_length(const uint8_t* data, size_t len) {
    (void)data;
    return (int64_t)len;
}

/* ------------------------------------------------------------ Handles (R-15.5, R-15.10) */

typedef struct {
    int64_t value;
} Counter;

static int64_t live_counters = 0;
static int64_t freed_counters = 0;

API Counter* tl_counter_new(int64_t start) {
    Counter* c = (Counter*)malloc(sizeof(Counter));
    if (c == NULL) {
        return NULL;
    }
    c->value = start;
    live_counters++;
    return c;
}

API Counter* tl_counter_none(void) { return NULL; }

API int64_t tl_counter_next(Counter* c) { return c->value++; }

API int64_t tl_counter_peek(const Counter* c) { return c->value; }

API void tl_counter_free(void* p) {
    if (p != NULL) {
        free(p);
        live_counters--;
        freed_counters++;
    }
}

/* übernimmt das Handle (own) und gibt es selbst frei */
API int64_t tl_counter_consume(Counter* c) {
    int64_t v = c->value;
    tl_counter_free(c);
    return v;
}

API int64_t tl_live_counters(void) { return live_counters; }
API int64_t tl_freed_counters(void) { return freed_counters; }

/* ------------------------------------------------------------ Ausgabe (V-15.6) */

API void tl_print(const char* text) {
#ifdef _WIN32
    /* wie die Ausgabe von Cres: \n ohne \r (die Bibliothek hat ihre eigene C-Laufzeit) */
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    printf("%s\n", text);
    fflush(stdout);
}

/* ------------------------------------------------------------ Rückrufe (R-15.24 bis R-15.28) */

#ifdef _WIN32
#include <windows.h>
#else
#include <pthread.h>
#endif

typedef int64_t (*tl_fn_i64)(void* ctx, int64_t x);

/* ruft f mit 0 bis n-1 und summiert die Ergebnisse */
API int64_t tl_cb_sum(tl_fn_i64 f, void* ctx, int64_t n) {
    int64_t s = 0;
    for (int64_t i = 0; i < n; i++) s += f(ctx, i);
    return s;
}

/* jeder Zahlentyp einmal */
API double tl_cb_numbers(double (*f)(void*, int8_t, int16_t, int32_t, int64_t, uint8_t, uint16_t, uint32_t, uint64_t, float, double), void* ctx) {
    return f(ctx, -8, -16000, -70000, -5000000000LL, 200, 60000, 4000000000u, UINT64_MAX, 1.5f, 2.25);
}

API bool tl_cb_bool(bool (*f)(void*, bool, uint8_t), void* ctx, bool v) { return f(ctx, v, 255); }
API float tl_cb_f32(float (*f)(void*, float, float), void* ctx) { return f(ctx, 1.5f, 0.25f); }
API uint8_t tl_cb_byte(uint8_t (*f)(void*, uint8_t), void* ctx, uint8_t b) { return f(ctx, b); }
API int8_t tl_cb_i8(int8_t (*f)(void*, int8_t), void* ctx) { return f(ctx, -100); }
API uint32_t tl_cb_u32(uint32_t (*f)(void*, uint32_t), void* ctx) { return f(ctx, 4000000000u); }
API uint64_t tl_cb_u64(uint64_t (*f)(void*), void* ctx) { return f(ctx); }
API void tl_cb_void(void (*f)(void*), void* ctx, int32_t times) {
    for (int32_t i = 0; i < times; i++) f(ctx);
}

/* Ganzzahlen und Gleitkommazahlen gemischt, mehr als in die Register passen */
API double tl_cb_many(double (*f)(void*, int64_t, double, int32_t, float, int64_t, double, int64_t, int64_t, int64_t,
                                  double, double, double, double, double, double, float, int64_t, uint8_t, double),
                      void* ctx) {
    return f(ctx, 1, 0.5, 2, 0.25f, 3, 0.125, 4, 5, 6, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.5f, 7, 8, 9.0);
}

/* Texte und Bytes: string, string? (einmal NULL) und byte[] */
API void tl_cb_text(void (*f)(void*, const char*, const char*, const uint8_t*, size_t), void* ctx) {
    static const uint8_t bytes[3] = { 1, 2, 255 };
    char buffer[16];
    strcpy(buffer, "h\xc3\xa4llo");
    f(ctx, buffer, NULL, bytes, 3);
    /* der Rückruf hat Kopien bekommen */
    strcpy(buffer, "xxxxx");
    f(ctx, "", "da", NULL, 0);
}

API void tl_cb_bad_text(void (*f)(void*, const char*), void* ctx) { f(ctx, "\xff"); }
API void tl_cb_null_text(void (*f)(void*, const char*), void* ctx) { f(ctx, NULL); }

/* ruft f und meldet davor und danach selbst (Reihenfolge der Ausgaben, V-15.6) */
API void tl_cb_announce(void (*f)(void*), void* ctx) {
    tl_print("C vorher");
    f(ctx);
    tl_print("C nachher");
}

/* nach einem gescheiterten Rückruf liefert jeder weitere 0 */
API int64_t tl_cb_twice(tl_fn_i64 f, void* ctx) {
    int64_t a = f(ctx, 1);
    int64_t b = f(ctx, 2);
    return a * 100 + b;
}

/* gespeicherter Rückruf (own Func, R-15.26) */
static tl_fn_i64 stored_fn = NULL;
static void* stored_ctx = NULL;
static void (*stored_release)(void*) = NULL;

API void tl_cb_release_stored(void) {
    if (stored_release != NULL) stored_release(stored_ctx);
    stored_fn = NULL;
    stored_ctx = NULL;
    stored_release = NULL;
}

API void tl_cb_store(tl_fn_i64 f, void* ctx, void (*release)(void*)) {
    tl_cb_release_stored();
    stored_fn = f;
    stored_ctx = ctx;
    stored_release = release;
}

API int64_t tl_cb_call_stored(int64_t x) { return stored_fn != NULL ? stored_fn(stored_ctx, x) : -1; }

/* ruft f und gibt danach den gespeicherten Rückruf frei (R-15.28) */
API int64_t tl_cb_call_then_release(tl_fn_i64 f, void* ctx) {
    int64_t r = f(ctx, 1);
    tl_cb_release_stored();
    return r;
}

/* Handle, dessen Freigabe sich meldet (R-15.11, R-15.28) */
typedef struct {
    int64_t number;
} Slip;

API Slip* tl_slip_new(int64_t number) {
    Slip* s = (Slip*)malloc(sizeof(Slip));
    if (s != NULL) s->number = number;
    return s;
}

API void tl_slip_free(void* p) {
    char text[40];
    snprintf(text, sizeof text, "C: frei %lld", (long long)((Slip*)p)->number);
    tl_print(text);
    free(p);
}

/* übernimmt beide Handles und den Rückruf */
API void tl_slip_take(Slip* a, tl_fn_i64 f, void* ctx, void (*release)(void*), const char* text, Slip* b) {
    tl_print(text);
    tl_slip_free(a);
    tl_slip_free(b);
    f(ctx, 1);
    release(ctx);
}

/* übernimmt das Handle, gibt es frei und ruft danach f */
API void tl_slip_consume_then_call(Slip* s, tl_fn_i64 f, void* ctx) {
    tl_slip_free(s);
    f(ctx, 1);
}

/* Handle, das einen übernommenen Rückruf besitzt: Seine Freigabe ruft ihn und gibt ihn frei (R-15.10) */
typedef struct {
    tl_fn_i64 f;
    void* ctx;
    void (*release)(void*);
} Watch;

API Watch* tl_watch_new(tl_fn_i64 f, void* ctx, void (*release)(void*)) {
    Watch* w = (Watch*)malloc(sizeof(Watch));
    if (w != NULL) {
        w->f = f;
        w->ctx = ctx;
        w->release = release;
    }
    return w;
}

API void tl_watch_free(void* p) {
    Watch* w = (Watch*)p;
    tl_print("C: Ende");
    w->f(w->ctx, 7);
    w->release(w->ctx);
    tl_print("C: fertig");
    free(w);
}

/* füllt data und ruft danach f */
API void tl_fill_then_call(uint8_t* data, size_t n, uint8_t value, tl_fn_i64 f, void* ctx) {
    for (size_t i = 0; i < n; i++) data[i] = value;
    f(ctx, (int64_t)n);
}

/* geliehener Rückruf, den C während body bereithält (R-15.27) */
static tl_fn_i64 lent_fn = NULL;
static void* lent_ctx = NULL;

API int64_t tl_cb_call_lent(int64_t x) { return lent_fn != NULL ? lent_fn(lent_ctx, x) : -1; }

API void tl_cb_lend(tl_fn_i64 f, void* ctx, void (*body)(void*), void* body_ctx) {
    lent_fn = f;
    lent_ctx = ctx;
    body(body_ctx);
    lent_fn = NULL;
    lent_ctx = NULL;
}

/* ruft den gespeicherten Rückruf von einem Thread, den C gestartet hat (R-15.27) */
#ifdef _WIN32
static DWORD WINAPI stored_thread(LPVOID p) {
    (void)p;
    stored_fn(stored_ctx, 1);
    return 0;
}
#else
static void* stored_thread(void* p) {
    (void)p;
    stored_fn(stored_ctx, 1);
    return NULL;
}
#endif

API void tl_cb_call_on_thread(void) {
#ifdef _WIN32
    HANDLE h = CreateThread(NULL, 0, stored_thread, NULL, 0, NULL);
    if (h != NULL) {
        WaitForSingleObject(h, INFINITE);
        CloseHandle(h);
    }
#else
    pthread_t t;
    if (pthread_create(&t, NULL, stored_thread, NULL) == 0) pthread_join(t, NULL);
#endif
}

/* 24 Parameter (R-15.29) */
API int64_t tl_sum24(int64_t a1, int64_t a2, int64_t a3, int64_t a4, int64_t a5, int64_t a6, double d1, double d2,
                     double d3, double d4, double d5, double d6, double d7, double d8, double d9, int32_t b1,
                     int32_t b2, float f1, uint8_t c1, int64_t a7, int64_t a8, int64_t a9, int64_t a10, int64_t a11) {
    double d = d1 + d2 + d3 + d4 + d5 + d6 + d7 + d8 + d9 + f1;
    return a1 + a2 + a3 + a4 + a5 + a6 + (int64_t)d + b1 + b2 + c1 + a7 + a8 + a9 + a10 + a11 * 1000;
}

/* Dasselbe Symbol in zwei Bibliotheken: crestest2.c exportiert tl_number ebenfalls (R-15.12) */
API int32_t tl_number(void) { return 1; }

/* Ausnahme von der Regel tl_: ein Symbol mit dem Namen einer lokalen Variablen der Hülle, die
 * crescc um jeden Aufruf legt; die Hülle darf es nicht verdecken (R-15.3) */
API int32_t st(int32_t x) { return x + 1; }

/* Ebenso Namen, die in der C-Laufzeit von crescc ein Typ, ein Makro oder eine Konstante sind */
API int64_t rv(int64_t x) { return x + 1; }
API int64_t RObj(int64_t x) { return x * 10; }
API int64_t ST_OK(int64_t x) { return x - 1; }
API int64_t Buf(int64_t x) { return x + 100; }
