/* Vergleichsprogramm zu p02_map_string.cres: offene Adressierung, Strings auf dem Heap */
#include <stdlib.h>
#include <string.h>
#include "phase.h"

typedef struct { char* key; int64_t val; uint64_t hash; } SE;
typedef struct { SE* e; int64_t cap, len; } SMap;
static uint64_t shash(const char* s) { uint64_t h = 1469598103934665603ULL; while (*s) { h ^= (unsigned char)*s++; h *= 1099511628211ULL; } return h; }
static void sput(SMap* m, char* k, int64_t v);
static void sgrow(SMap* m) {
    SMap n = { calloc((size_t)m->cap * 2, sizeof(SE)), m->cap * 2, 0 };
    for (int64_t i = 0; i < m->cap; i++) if (m->e[i].key) sput(&n, m->e[i].key, m->e[i].val);
    free(m->e);
    *m = n;
}
static void sput(SMap* m, char* k, int64_t v) {
    if ((m->len + 1) * 2 > m->cap) sgrow(m);
    uint64_t h = shash(k);
    uint64_t i = h & (uint64_t)(m->cap - 1);
    while (m->e[i].key && (m->e[i].hash != h || strcmp(m->e[i].key, k) != 0)) i = (i + 1) & (uint64_t)(m->cap - 1);
    if (!m->e[i].key) { m->e[i].key = k; m->e[i].hash = h; m->len++; }
    m->e[i].val = v;
}
static int sget(const SMap* m, const char* k, int64_t* out) {
    uint64_t h = shash(k);
    uint64_t i = h & (uint64_t)(m->cap - 1);
    while (m->e[i].key) {
        if (m->e[i].hash == h && strcmp(m->e[i].key, k) == 0) { *out = m->e[i].val; return 1; }
        i = (i + 1) & (uint64_t)(m->cap - 1);
    }
    return 0;
}
static char* word(const char* prefix, int64_t n) {
    char buf[40];
    snprintf(buf, sizeof buf, "%s%lld", prefix, (long long)n);
    size_t l = strlen(buf) + 1;
    char* s = malloc(l);
    memcpy(s, buf, l);
    return s;
}

int main(void) {
    volatile int64_t count = 300000;
    char** keys = malloc(sizeof(char*) * (size_t)count);
    char** others = malloc(sizeof(char*) * (size_t)count);
    for (int64_t i = 0; i < count; i++) keys[i] = word("key", (i * 7919) % 300007);
    for (int64_t i = 0; i < count; i++) others[i] = word("other", i);
    phase_start();
    SMap m = { calloc(16, sizeof(SE)), 16, 0 };
    for (int64_t i = 0; i < count; i++) sput(&m, keys[i], i);
    phase("smap_put");

    int64_t sum = 0;
    for (int round = 0; round < 3; round++)
        for (int64_t i = 0; i < count; i++) {
            int64_t v;
            if (sget(&m, keys[(i * 131) % 300000], &v)) sum = (sum + v) % 1000000007;
        }
    phase("smap_get_hit");
    check("smap_get_hit", sum);

    int64_t misses = 0;
    for (int round = 0; round < 3; round++)
        for (int64_t i = 0; i < count; i++) {
            int64_t v;
            if (!sget(&m, others[i], &v)) misses++;
        }
    phase("smap_get_miss");
    check("smap_get_miss", misses);

    SMap w = { calloc(16, sizeof(SE)), 16, 0 };
    for (int64_t i = 0; i < 300000; i++) {
        char* s = word("w", i % 150000);
        int64_t v;
        if (sget(&w, s, &v)) free(s);
        else sput(&w, s, 0);
    }
    phase("sset_add");
    int64_t found = 0;
    for (int64_t i = 0; i < 300000; i++) {
        char* s = word("w", i * 3);
        int64_t v;
        if (sget(&w, s, &v)) found++;
        free(s);
    }
    phase("sset_contains");
    check("sset_contains", w.len * 1000000 + found);
    return 0;
}
