#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <string>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

static void line(const std::string& s) {
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    std::printf("%s\n", s.c_str());
    std::fflush(stdout);
}

struct Box {
    std::string name;
    int64_t (*f)(void*, int64_t);
    void* ctx;
    void (*release)(void*);
    int64_t n;
    ~Box() { line("~Box " + std::to_string(n)); }
};

static std::string text;

extern "C" {
int8_t tt_i8(int8_t x) { return x; }
int16_t tt_i16(int16_t x) { return x; }
int32_t tt_i32(int32_t x) { return x; }
int64_t tt_i64(int64_t x) { return x; }
uint8_t tt_ui8(uint8_t x) { return x; }
uint16_t tt_ui16(uint16_t x) { return x; }
uint32_t tt_ui32(uint32_t x) { return x; }
uint64_t tt_ui64(uint64_t x) { return x; }
float tt_f32(float x) { return x; }
double tt_f64(double x) { return x; }
bool tt_bool(bool x) { return x; }
uint8_t tt_byte(uint8_t x) { return x; }

// byte[] und string zwischen anderen Parametern: Zeiger und Anzahl sind zwei Parameter
const char* tt_text(const char* s, const uint8_t* a, size_t n, int64_t after) {
    int64_t sum = 0;
    for (size_t i = 0; i < n; i++) sum += a[i];
    text = std::string(s) + "|" + std::to_string(n) + "|" + std::to_string(sum + after);
    return text.c_str();
}
const char* tt_null(bool none) { return none ? nullptr : "x"; }
void tt_double(uint8_t* a, size_t n, uint8_t by) {
    for (size_t i = 0; i < n; i++) a[i] = (uint8_t)(a[i] * by);
}

// mehr Parameter als Register, Ganz- und Gleitkommazahlen gemischt
double tt_many(int8_t a, float b, int16_t c, double d, uint8_t e, float f, const uint8_t* g, size_t gn, int64_t h, double i,
               uint16_t j, bool k, uint32_t l) {
    double r = a + b + c + d + e + f + (double)h + i + j + (k ? 1000 : 0) + l;
    for (size_t x = 0; x < gn; x++) r += g[x];
    return r;
}

int64_t tt_call(int64_t before, int64_t (*f)(void*, int64_t), void* ctx, int64_t after) { return before + f(ctx, after); }

void* tt_new(int64_t (*f)(void*, int64_t), void* ctx, void (*release)(void*), int64_t n) { return new Box{"box", f, ctx, release, n}; }
int64_t tt_fire(void* b, int64_t x) {
    Box* box = static_cast<Box*>(b);
    return box->f(box->ctx, x) + box->n;
}
void tt_drop(void* b) {
    Box* box = static_cast<Box*>(b);
    if (box->release) box->release(box->ctx);
    box->release = nullptr;
}
int64_t tt_take(void* b) {
    Box* box = static_cast<Box*>(b);
    int64_t n = box->n;
    line(std::to_string(n));
    delete box;
    return n;
}
void tt_free(void* b) { delete static_cast<Box*>(b); }
}
