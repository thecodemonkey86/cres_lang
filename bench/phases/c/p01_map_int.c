/* Vergleichsprogramm zu p01_map_int.cres: offene Adressierung, Schlüssel und Wert im Feld */
#include <stdlib.h>
#include <string.h>
#include "phase.h"

typedef struct { int64_t key, val; int used; } IE;
typedef struct { IE* e; int64_t cap, len; } IMap;

static uint64_t ihash(int64_t k) { uint64_t x = (uint64_t)k; x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; return x; }
static void iput(IMap* m, int64_t k, int64_t v);
static void igrow(IMap* m) {
    IMap n = { calloc((size_t)m->cap * 2, sizeof(IE)), m->cap * 2, 0 };
    for (int64_t i = 0; i < m->cap; i++) if (m->e[i].used) iput(&n, m->e[i].key, m->e[i].val);
    free(m->e);
    *m = n;
}
static void iput(IMap* m, int64_t k, int64_t v) {
    if ((m->len + 1) * 2 > m->cap) igrow(m);
    uint64_t i = ihash(k) & (uint64_t)(m->cap - 1);
    while (m->e[i].used && m->e[i].key != k) i = (i + 1) & (uint64_t)(m->cap - 1);
    if (!m->e[i].used) { m->e[i].used = 1; m->e[i].key = k; m->len++; }
    m->e[i].val = v;
}
static int iget(const IMap* m, int64_t k, int64_t* out) {
    uint64_t i = ihash(k) & (uint64_t)(m->cap - 1);
    while (m->e[i].used) { if (m->e[i].key == k) { *out = m->e[i].val; return 1; } i = (i + 1) & (uint64_t)(m->cap - 1); }
    return 0;
}
/* Entfernen mit Zurückschieben der folgenden Einträge */
static int iremove(IMap* m, int64_t k, int64_t* out) {
    uint64_t mask = (uint64_t)(m->cap - 1);
    uint64_t i = ihash(k) & mask;
    while (m->e[i].used && m->e[i].key != k) i = (i + 1) & mask;
    if (!m->e[i].used) return 0;
    *out = m->e[i].val;
    uint64_t j = i;
    for (;;) {
        j = (j + 1) & mask;
        if (!m->e[j].used) break;
        uint64_t home = ihash(m->e[j].key) & mask;
        if (((j - home) & mask) >= ((j - i) & mask)) { m->e[i] = m->e[j]; i = j; }
    }
    m->e[i].used = 0;
    m->len--;
    return 1;
}

int main(void) {
    volatile int64_t count = 1000000;
    phase_start();
    IMap m = { calloc(16, sizeof(IE)), 16, 0 };
    for (int64_t i = 0; i < count; i++) iput(&m, (i * 7919) % 1000003, i);
    phase("map_put");

    int64_t hits = 0, sum = 0;
    for (int64_t i = 0; i < 2000000; i++) {
        int64_t v;
        if (iget(&m, (i * 31337) % 1000000, &v)) { hits++; sum = (sum + v) % 1000000007; }
    }
    phase("map_get_hit");
    check("map_get_hit", hits * 1000 + sum % 1000);

    int64_t misses = 0;
    for (int64_t i = 0; i < 2000000; i++) {
        int64_t v;
        if (!iget(&m, 2000000 + (i * 31337) % 1000000, &v)) misses++;
    }
    phase("map_get_miss");
    check("map_get_miss", misses);

    int64_t total = 0;
    for (int round = 0; round < 5; round++)
        for (int64_t i = 0; i < m.cap; i++)
            if (m.e[i].used) total = (total + m.e[i].key + m.e[i].val) % 1000000007;
    phase("map_iterate");
    check("map_iterate", total);

    for (int64_t i = 0; i < count; i++) iput(&m, (i * 7919) % 1000003, i + 1);
    phase("map_put_existing");

    IMap few = { calloc(16, sizeof(IE)), 16, 0 };
    for (int64_t i = 0; i < 3000; i++) iput(&few, i * 17, i);
    phase_start();
    int64_t removed = 0;
    for (int64_t i = 0; i < 3000; i++) {
        int64_t v;
        if (iremove(&few, i * 17, &v)) removed += v;
    }
    phase("map_remove");
    check("map_remove", removed + few.len);
    return 0;
}
