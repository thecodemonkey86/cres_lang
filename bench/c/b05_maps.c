/* Vergleichsprogramm zu b05_maps.cres: offene Adressierung, Strings auf dem Heap */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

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

typedef struct { char** e; int64_t cap, len; } SSet;
static uint64_t shash(const char* s) { uint64_t h = 1469598103934665603ULL; while (*s) { h ^= (unsigned char)*s++; h *= 1099511628211ULL; } return h; }
static void sadd(SSet* m, char* s);
static void sgrow(SSet* m) {
    SSet n = { calloc((size_t)m->cap * 2, sizeof(char*)), m->cap * 2, 0 };
    for (int64_t i = 0; i < m->cap; i++) if (m->e[i]) sadd(&n, m->e[i]);
    free(m->e);
    *m = n;
}
static void sadd(SSet* m, char* s) {
    if ((m->len + 1) * 2 > m->cap) sgrow(m);
    uint64_t i = shash(s) & (uint64_t)(m->cap - 1);
    while (m->e[i] && strcmp(m->e[i], s) != 0) i = (i + 1) & (uint64_t)(m->cap - 1);
    if (!m->e[i]) { m->e[i] = s; m->len++; } else free(s);
}
static int scontains(const SSet* m, const char* s) {
    uint64_t i = shash(s) & (uint64_t)(m->cap - 1);
    while (m->e[i]) { if (strcmp(m->e[i], s) == 0) return 1; i = (i + 1) & (uint64_t)(m->cap - 1); }
    return 0;
}
static char* word(int64_t n) { char buf[32]; snprintf(buf, sizeof buf, "w%lld", (long long)n); size_t l = strlen(buf) + 1; char* s = malloc(l); memcpy(s, buf, l); return s; }

int main(void) {
    volatile int64_t count = 1000000;
    IMap m = { calloc(16, sizeof(IE)), 16, 0 };
    for (int64_t i = 0; i < count; i++) iput(&m, (i * 7919) % 1000003, i);
    int64_t hits = 0, sum = 0;
    for (int64_t i = 0; i < 2000000; i++) {
        int64_t v;
        if (iget(&m, i % 1100000, &v)) { hits++; sum = (sum + v) % 1000000007; }
    }
    printf("hits %lld\n", (long long)hits);
    printf("sum %lld\n", (long long)sum);

    SSet w = { calloc(16, sizeof(char*)), 16, 0 };
    for (int64_t i = 0; i < 300000; i++) sadd(&w, word(i % 150000));
    int64_t found = 0;
    for (int64_t i = 0; i < 300000; i++) { char* s = word(i * 3); if (scontains(&w, s)) found++; free(s); }
    printf("words %lld\n", (long long)w.len);
    printf("found %lld\n", (long long)found);
    return 0;
}
