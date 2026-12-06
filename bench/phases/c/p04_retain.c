/* Vergleichsprogramm zu p04_retain.cres */
#include <stdlib.h>
#include "phase.h"

typedef struct { int64_t value; } Item;
static volatile int64_t offset = 17;
static int even(int64_t x) { return (x + offset) % 2 == 0; }
static int (*volatile keep)(int64_t) = even;

int main(void) {
    volatile int64_t vn = 4000000;
    int64_t n = vn;
    int64_t* v = malloc(sizeof(int64_t) * (size_t)n);
    for (int64_t i = 0; i < n; i++) v[i] = i * 31 % 1000;
    phase_start();
    int64_t w = 0;
    for (int64_t r = 0; r < n; r++)
        if (keep(v[r])) v[w++] = v[r];
    phase("retain_i64");
    check("retain_i64", w);

    int64_t* d = malloc(sizeof(int64_t) * (size_t)n);
    for (int64_t i = 0; i < n; i++) d[i] = i / 3 % 1000;
    phase_start();
    w = n > 0 ? 1 : 0;
    for (int64_t r = 1; r < n; r++)
        if (d[r] != d[w - 1]) d[w++] = d[r];
    phase("dedup_i64");
    check("dedup_i64", w);

    int64_t m = n / 4;
    Item** items = malloc(sizeof(Item*) * (size_t)m);
    for (int64_t i = 0; i < m; i++) {
        items[i] = malloc(sizeof(Item));
        items[i]->value = i * 31 % 1000;
    }
    phase_start();
    w = 0;
    for (int64_t r = 0; r < m; r++) {
        if (items[r]->value % 3 != 0) items[w++] = items[r];
        else free(items[r]);
    }
    phase("retain_own");
    check("retain_own", w);
    return 0;
}
