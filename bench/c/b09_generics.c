/* Vergleichsprogramm zu b09_generics.cres: dieselben Behälter von Hand für den Typ */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct { int64_t* p; int64_t len, cap; } StackI;
static void pushI(StackI* s, int64_t x) {
    if (s->len == s->cap) { s->cap = s->cap ? s->cap * 2 : 16; s->p = realloc(s->p, sizeof(int64_t) * (size_t)s->cap); }
    s->p[s->len++] = x;
}
static int64_t popI(StackI* s) { return s->p[--s->len]; }

typedef struct { double* p; int64_t len, cap; } StackF;
static void pushF(StackF* s, double x) {
    if (s->len == s->cap) { s->cap = s->cap ? s->cap * 2 : 16; s->p = realloc(s->p, sizeof(double) * (size_t)s->cap); }
    s->p[s->len++] = x;
}
static double popF(StackF* s) { return s->p[--s->len]; }

int main(void) {
    volatile int64_t vn = 3000000;
    int64_t n = vn;
    StackI s = { 0, 0, 0 };
    int64_t sum = 0;
    for (int round = 0; round < 4; round++) {
        for (int64_t i = 0; i < n; i++) pushI(&s, i * 31 % 1000);
        for (int64_t i = 0; i < s.len; i++) sum = sum + s.p[i];
        while (s.len > 0) sum = (sum + popI(&s)) % 1000000007;
    }
    printf("stack %lld\n", (long long)sum);

    StackF f = { 0, 0, 0 };
    double total = 0.0;
    for (int round = 0; round < 4; round++) {
        for (int64_t i = 0; i < n; i++) pushF(&f, (double)(i % 1000) * 0.5);
        while (f.len > 0) total = total + popF(&f);
    }
    printf("floats %lld\n", (long long)total);

    int64_t cell = 1, best = 0;
    for (int64_t i = 0; i < 8 * n; i++) {
        int64_t cur = cell;
        cell = (cur * 3 + i) % 1000003;
        if (cur > best) best = cur;
    }
    printf("cell %lld\n", (long long)cell);
    printf("best %lld\n", (long long)best);
    free(s.p);
    free(f.p);
    return 0;
}
