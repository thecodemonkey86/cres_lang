/* Vergleichsprogramm zu b02_recursion.cres */
#include <stdio.h>
#include <stdint.h>

static int64_t fib(int64_t n) {
    if (n < 2) return n;
    return fib(n - 1) + fib(n - 2);
}

static int32_t tak(int32_t x, int32_t y, int32_t z) {
    if (y < x) return tak(tak(x - 1, y, z), tak(y - 1, z, x), tak(z - 1, x, y));
    return z;
}

static int64_t gcd(int64_t a, int64_t b) {
    if (b == 0) return a;
    return gcd(b, a % b);
}

int main(void) {
    volatile int64_t f = 32, n = 2000000;
    volatile int32_t tx = 24;
    printf("fib %lld\n", (long long)fib(f));
    printf("tak %d\n", tak(tx, 16, 8));
    int64_t g = 0;
    for (int64_t i = 1; i < n; i++) g = g + gcd(i * 7919, 1000003);
    printf("gcd %lld\n", (long long)g);
    return 0;
}
