/* Vergleichsprogramm zu b01_numbers.cres */
#include <stdio.h>
#include <stdint.h>

int main(void) {
    volatile int64_t n = 100000000;
    int64_t s = 0;
    double x = 0.0;
    int64_t bits = 0;
    for (int64_t i = 0; i < n; i++) {
        s = (s * 31 + i) % 1000000007;
        x = x + (double)(i % 13) * 0.5;
        bits = bits ^ ((i << 3) & 0xFFFF);
    }
    printf("s %lld\n", (long long)s);
    printf("x %lld\n", (long long)x);
    printf("bits %lld\n", (long long)bits);
    return 0;
}
