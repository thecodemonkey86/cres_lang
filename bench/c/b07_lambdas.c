/* Vergleichsprogramm zu b07_lambdas.cres: Funktionszeiger mit Umgebung */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct Fn { int64_t (*call)(const struct Fn*, int64_t); int64_t env; } Fn;

static int64_t step(const Fn* f, int64_t x) { (void)f; return (x * 3 + 1) % 1000003; }
static int64_t even(const Fn* f, int64_t v) { return (v + f->env) % 2 == 0; }
static int64_t twice(const Fn* f, int64_t x) { return f->call(f, f->call(f, x)); }

int main(void) {
    volatile int64_t count = 5000000;
    Fn s = { step, 0 };
    int64_t x = 1;
    for (int64_t i = 0; i < count; i++) x = twice(&s, x);
    printf("x %lld\n", (long long)x);

    Fn e = { even, 17 };
    int64_t len = 0, cap = 16;
    int64_t* v = malloc(sizeof(int64_t) * cap);
    for (int64_t i = 0; i < 1000000; i++) {
        if (len == cap) { cap *= 2; v = realloc(v, sizeof(int64_t) * cap); }
        v[len++] = i * 31 % 1000;
    }
    int64_t hits = 0;
    for (int64_t round = 0; round < 10; round++) {
        for (int64_t i = 0; i < len; i++) if (e.call(&e, v[i])) hits++;
        for (int64_t i = 0; i < len; i++) if (v[i] == round) hits++;
    }
    int64_t kept = 0;
    for (int64_t i = 0; i < len; i++) if (e.call(&e, v[i])) v[kept++] = v[i];
    printf("hits %lld\n", (long long)hits);
    printf("kept %lld\n", (long long)kept);
    free(v);
    return 0;
}
