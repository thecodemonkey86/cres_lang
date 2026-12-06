/* Vergleichsprogramm zu p03_vectors.cres */
#include <stdlib.h>
#include "phase.h"

static int cmp(const void* a, const void* b) {
    int64_t x = *(const int64_t*)a, y = *(const int64_t*)b;
    return x < y ? -1 : x > y;
}

int main(void) {
    volatile int64_t vn = 5000000;
    int64_t n = vn;
    phase_start();
    int64_t clen = 0, ccap = 16;
    char* composite = malloc((size_t)ccap);
    for (int64_t i = 0; i <= n; i++) {
        if (clen == ccap) { ccap *= 2; composite = realloc(composite, (size_t)ccap); }
        composite[clen++] = 0;
    }
    phase("bool_fill");
    int64_t primes = 0;
    for (int64_t i = 2; i <= n; i++) {
        if (!composite[i]) {
            primes++;
            for (int64_t j = i * i; j <= n; j = j + i) composite[j] = 1;
        }
    }
    phase("bool_sieve");
    check("bool_sieve", primes);

    volatile int64_t vcount = 2000000;
    int64_t count = vcount;
    int64_t len = 0, cap = 16;
    int64_t* v = malloc(sizeof(int64_t) * (size_t)cap);
    int64_t seed = 12345;
    for (int64_t i = 0; i < count; i++) {
        seed = (seed * 1103515245 + 12345) % 2147483648;
        if (len == cap) { cap *= 2; v = realloc(v, sizeof(int64_t) * (size_t)cap); }
        v[len++] = seed;
    }
    phase("i64_fill");
    int64_t sum = 0;
    for (int round = 0; round < 20; round++)
        for (int64_t i = 0; i < len; i++) sum = (sum + v[i]) % 1000000007;
    phase("i64_sum");
    check("i64_sum", sum);
    int64_t isum = 0;
    for (int round = 0; round < 20; round++)
        for (int64_t i = 0; i < len; i++) isum = (isum + v[i]) % 1000000007;
    phase("i64_index");
    check("i64_index", isum);
    qsort(v, (size_t)len, sizeof(int64_t), cmp);
    phase("i64_sort");
    int64_t chk = 0;
    for (int64_t i = 0; i < len; i = i + 1000) chk = (chk * 7 + v[i]) % 1000000007;
    check("i64_sort", chk);

    int64_t flen = 0, fcap = 16;
    double* f = malloc(sizeof(double) * (size_t)fcap);
    for (int64_t i = 0; i < count; i++) {
        if (flen == fcap) { fcap *= 2; f = realloc(f, sizeof(double) * (size_t)fcap); }
        f[flen++] = (double)(i % 1000) * 0.5;
    }
    phase("f64_fill");
    double fsum = 0.0;
    for (int round = 0; round < 20; round++)
        for (int64_t i = 0; i < flen; i++) fsum = fsum + f[i];
    phase("f64_sum");
    check("f64_sum", (int64_t)fsum);
    for (int round = 0; round < 10; round++)
        for (int64_t i = 1; i < flen; i++) f[i] = f[i] * 0.5 + f[i - 1] * 0.25;
    phase("f64_update");
    check("f64_update", (int64_t)(f[flen - 1] * 1000.0));
    return 0;
}
