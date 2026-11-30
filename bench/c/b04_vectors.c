/* Vergleichsprogramm zu b04_vectors.cres */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

static int cmp(const void* a, const void* b) {
    int64_t x = *(const int64_t*)a, y = *(const int64_t*)b;
    return x < y ? -1 : x > y;
}

int main(void) {
    volatile int64_t vn = 5000000;
    int64_t n = vn;
    char* composite = calloc((size_t)n + 1, 1);
    int64_t primes = 0;
    for (int64_t i = 2; i <= n; i++) {
        if (!composite[i]) {
            primes++;
            for (int64_t j = i * i; j <= n; j = j + i) composite[j] = 1;
        }
    }
    printf("primes %lld\n", (long long)primes);

    int64_t len = 0, cap = 16;
    int64_t* v = malloc(sizeof(int64_t) * cap);
    int64_t seed = 12345;
    for (int64_t i = 0; i < 1000000; i++) {
        seed = (seed * 1103515245 + 12345) % 2147483648;
        if (len == cap) { cap *= 2; v = realloc(v, sizeof(int64_t) * cap); }
        v[len++] = seed;
    }
    qsort(v, (size_t)len, sizeof(int64_t), cmp);
    int64_t check = 0;
    for (int64_t i = 0; i < len; i = i + 1000) check = (check * 7 + v[i]) % 1000000007;
    printf("sorted %lld\n", (long long)check);

    int64_t sum = 0;
    for (int64_t round = 0; round < 20; round++)
        for (int64_t i = 0; i < len; i++) sum = (sum + v[i]) % 1000000007;
    printf("sum %lld\n", (long long)sum);
    free(v);
    free(composite);
    return 0;
}
