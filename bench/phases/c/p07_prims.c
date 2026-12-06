/* Vergleichsprogramm zu p07_prims.cres: jede Phase in einer eigenen Funktion */
#include <stdlib.h>
#include "phase.h"

static int64_t xorshift_i64(int64_t n, int64_t a) {
    int64_t acc = 0;
    for (int64_t i = 0; i < n; i++) {
        a = a ^ (int64_t)((uint64_t)a << 13);
        a = a ^ (a >> 7);
        a = a ^ (int64_t)((uint64_t)a << 17);
        acc = acc + (a & 1023);
    }
    return acc;
}

static uint64_t xorshift_u64(int64_t n, uint64_t b) {
    uint64_t acc = 0;
    for (int64_t i = 0; i < n; i++) {
        b = b ^ (b << 13);
        b = b ^ (b >> 7);
        b = b ^ (b << 17);
        acc = acc + (b & 1023);
    }
    return acc;
}

static uint32_t xorshift_u32(int64_t n, uint32_t s) {
    uint32_t acc = 0;
    for (int64_t i = 0; i < n; i++) {
        s = s ^ (s << 13);
        s = s ^ (s >> 17);
        s = s ^ (s << 5);
        acc = acc ^ s;
    }
    return acc;
}

static uint64_t hash_bytes(const uint8_t* data, int64_t len) {
    uint64_t h = 1469598103934665603ull;
    for (int round = 0; round < 10; round++) {
        for (int64_t i = 0; i < len; i++) {
            h = (h ^ (uint64_t)data[i]) & 0xFFFFFFFFFFull;
            h = h * 1099 + 7;
        }
    }
    return h;
}

static int64_t hash_i64(const int64_t* data, int64_t len) {
    int64_t h = 1469598103934665603ll;
    for (int round = 0; round < 10; round++) {
        for (int64_t i = 0; i < len; i++) {
            h = (h ^ data[i]) & 0xFFFFFFFFFFll;
            h = h * 1099 + 7;
        }
    }
    return h;
}

static int64_t float_f32(int64_t n, float half) {
    float one = 1.0f, x = 0.0f;
    for (int64_t i = 0; i < n; i++) {
        x = x * half + one;
    }
    return (int64_t)(x * 1000.0f);
}

static int64_t float_f64(int64_t n, double half) {
    double y = 0.0;
    for (int64_t i = 0; i < n; i++) {
        y = y * half + 1.0;
    }
    return (int64_t)(y * 1000.0);
}

int main(void) {
    volatile int64_t vn = 50000000;
    int64_t n = vn;
    phase_start();

    volatile int64_t va = 88172645463325252;
    int64_t accI = xorshift_i64(n, va);
    phase("xorshift_i64");
    check("xorshift_i64", accI);

    uint64_t accU = xorshift_u64(n, (uint64_t)va);
    phase("xorshift_u64");
    check("xorshift_u64", (int64_t)accU);

    volatile uint32_t vs = 2463534242u;
    uint32_t accS = xorshift_u32(n, vs);
    phase("xorshift_u32");
    check("xorshift_u32", (int64_t)accS);

    volatile int64_t vcount = 4000000;
    int64_t count = vcount;
    int64_t len = 0, cap = 16;
    uint8_t* data = malloc((size_t)cap);
    for (int64_t i = 0; i < count; i++) {
        if (len == cap) { cap *= 2; data = realloc(data, (size_t)cap); }
        data[len++] = (uint8_t)(i * 7 % 251);
    }
    phase_start();
    uint64_t h = hash_bytes(data, len);
    phase("hash_bytes");
    check("hash_bytes", (int64_t)h);

    int64_t ilen = 0, icap = 16;
    int64_t* datai = malloc(sizeof(int64_t) * (size_t)icap);
    for (int64_t i = 0; i < count; i++) {
        if (ilen == icap) { icap *= 2; datai = realloc(datai, sizeof(int64_t) * (size_t)icap); }
        datai[ilen++] = i * 7 % 251;
    }
    phase_start();
    int64_t hi = hash_i64(datai, ilen);
    phase("hash_i64");
    check("hash_i64", hi);

    volatile float vhalf = 0.5f;
    int64_t x = float_f32(n, vhalf);
    phase("float_f32");
    check("float_f32", x);

    volatile double vdhalf = 0.5;
    int64_t y = float_f64(n, vdhalf);
    phase("float_f64");
    check("float_f64", y);
    free(data);
    free(datai);
    return 0;
}
