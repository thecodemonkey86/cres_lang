/* Vergleichsprogramm zu p15_sorted.cres (M47): Rot-Schwarz-Baum mit Elternverweisen (ein Knoten
 * je Eintrag, wie ein Entry-Objekt je Eintrag in Cres), binärer Heap und Ringpuffer, von Hand in
 * C. Gleiche Phasen, gleiche Eingaben, gleiche Kontrollwerte. */
#include <stdlib.h>
#include <string.h>
#include "phase.h"

#define RB_DEFINE(P, KT, CMP, KFREE)                                                              \
    typedef struct P##_node {                                                                     \
        KT key;                                                                                   \
        int64_t value;                                                                            \
        struct P##_node *l, *r, *p;                                                               \
        int red;                                                                                  \
    } P##_node;                                                                                   \
    typedef struct { P##_node* root; int64_t n; } P##_map;                                        \
    static void P##_rotl(P##_map* m, P##_node* x) {                                               \
        P##_node* y = x->r;                                                                       \
        x->r = y->l;                                                                              \
        if (y->l) y->l->p = x;                                                                    \
        y->p = x->p;                                                                              \
        if (!x->p) m->root = y; else if (x == x->p->l) x->p->l = y; else x->p->r = y;             \
        y->l = x;                                                                                 \
        x->p = y;                                                                                 \
    }                                                                                             \
    static void P##_rotr(P##_map* m, P##_node* x) {                                               \
        P##_node* y = x->l;                                                                       \
        x->l = y->r;                                                                              \
        if (y->r) y->r->p = x;                                                                    \
        y->p = x->p;                                                                              \
        if (!x->p) m->root = y; else if (x == x->p->r) x->p->r = y; else x->p->l = y;             \
        y->r = x;                                                                                 \
        x->p = y;                                                                                 \
    }                                                                                             \
    static P##_node* P##_find(P##_map* m, KT k) {                                                 \
        P##_node* n = m->root;                                                                    \
        while (n) {                                                                               \
            int c = CMP(n->key, k);                                                               \
            if (c == 0) return n;                                                                 \
            n = c < 0 ? n->r : n->l;                                                              \
        }                                                                                         \
        return NULL;                                                                              \
    }                                                                                             \
    static P##_node* P##_lower(P##_map* m, KT k) {                                                \
        P##_node *n = m->root, *best = NULL;                                                      \
        while (n) {                                                                               \
            if (CMP(n->key, k) >= 0) { best = n; n = n->l; } else n = n->r;                       \
        }                                                                                         \
        return best;                                                                              \
    }                                                                                             \
    static P##_node* P##_first(P##_map* m) {                                                      \
        P##_node* n = m->root;                                                                    \
        if (!n) return NULL;                                                                      \
        while (n->l) n = n->l;                                                                    \
        return n;                                                                                 \
    }                                                                                             \
    static P##_node* P##_next(P##_node* n) {                                                      \
        if (n->r) { n = n->r; while (n->l) n = n->l; return n; }                                  \
        P##_node* p = n->p;                                                                       \
        while (p && n == p->r) { n = p; p = p->p; }                                               \
        return p;                                                                                 \
    }                                                                                             \
    static void P##_put(P##_map* m, KT k, int64_t v) {                                            \
        P##_node *p = NULL, *n = m->root;                                                         \
        int c = 0;                                                                                \
        while (n) {                                                                               \
            c = CMP(n->key, k);                                                                   \
            if (c == 0) { n->value = v; KFREE(k); return; }                                       \
            p = n;                                                                                \
            n = c > 0 ? n->l : n->r;                                                              \
        }                                                                                         \
        P##_node* z = (P##_node*)malloc(sizeof(P##_node));                                        \
        z->key = k; z->value = v; z->l = z->r = NULL; z->p = p; z->red = 1;                       \
        if (!p) m->root = z; else if (c > 0) p->l = z; else p->r = z;                             \
        m->n++;                                                                                   \
        while (z->p && z->p->red) {                                                               \
            P##_node* g = z->p->p;                                                                \
            if (z->p == g->l) {                                                                   \
                P##_node* u = g->r;                                                               \
                if (u && u->red) { z->p->red = 0; u->red = 0; g->red = 1; z = g; }                \
                else {                                                                            \
                    if (z == z->p->r) { z = z->p; P##_rotl(m, z); }                               \
                    z->p->red = 0; g->red = 1; P##_rotr(m, g);                                    \
                }                                                                                 \
            } else {                                                                              \
                P##_node* u = g->l;                                                               \
                if (u && u->red) { z->p->red = 0; u->red = 0; g->red = 1; z = g; }                \
                else {                                                                            \
                    if (z == z->p->l) { z = z->p; P##_rotr(m, z); }                               \
                    z->p->red = 0; g->red = 1; P##_rotl(m, g);                                    \
                }                                                                                 \
            }                                                                                     \
        }                                                                                         \
        m->root->red = 0;                                                                         \
    }                                                                                             \
    static void P##_transplant(P##_map* m, P##_node* u, P##_node* v) {                           \
        if (!u->p) m->root = v; else if (u == u->p->l) u->p->l = v; else u->p->r = v;             \
        if (v) v->p = u->p;                                                                       \
    }                                                                                             \
    static int P##_remove(P##_map* m, KT k) {                                                     \
        P##_node* z = P##_find(m, k);                                                             \
        if (!z) return 0;                                                                         \
        P##_node *x, *xp;                                                                         \
        int red = z->red;                                                                         \
        if (!z->l) { x = z->r; xp = z->p; P##_transplant(m, z, z->r); }                           \
        else if (!z->r) { x = z->l; xp = z->p; P##_transplant(m, z, z->l); }                      \
        else {                                                                                    \
            P##_node* y = z->r;                                                                   \
            while (y->l) y = y->l;                                                                \
            red = y->red;                                                                         \
            x = y->r;                                                                             \
            if (y->p == z) xp = y;                                                                \
            else { xp = y->p; P##_transplant(m, y, y->r); y->r = z->r; y->r->p = y; }             \
            P##_transplant(m, z, y);                                                              \
            y->l = z->l; y->l->p = y; y->red = z->red;                                            \
        }                                                                                         \
        if (!red) {                                                                               \
            while (x != m->root && (!x || !x->red)) {                                             \
                if (x == xp->l) {                                                                 \
                    P##_node* w = xp->r;                                                          \
                    if (w->red) { w->red = 0; xp->red = 1; P##_rotl(m, xp); w = xp->r; }          \
                    if ((!w->l || !w->l->red) && (!w->r || !w->r->red)) {                         \
                        w->red = 1; x = xp; xp = x->p;                                            \
                    } else {                                                                      \
                        if (!w->r || !w->r->red) { w->l->red = 0; w->red = 1; P##_rotr(m, w); w = xp->r; } \
                        w->red = xp->red; xp->red = 0; w->r->red = 0; P##_rotl(m, xp);            \
                        x = m->root; xp = NULL;                                                   \
                    }                                                                             \
                } else {                                                                          \
                    P##_node* w = xp->l;                                                          \
                    if (w->red) { w->red = 0; xp->red = 1; P##_rotr(m, xp); w = xp->l; }          \
                    if ((!w->l || !w->l->red) && (!w->r || !w->r->red)) {                         \
                        w->red = 1; x = xp; xp = x->p;                                            \
                    } else {                                                                      \
                        if (!w->l || !w->l->red) { w->r->red = 0; w->red = 1; P##_rotl(m, w); w = xp->l; } \
                        w->red = xp->red; xp->red = 0; w->l->red = 0; P##_rotr(m, xp);            \
                        x = m->root; xp = NULL;                                                   \
                    }                                                                             \
                }                                                                                 \
            }                                                                                     \
            if (x) x->red = 0;                                                                    \
        }                                                                                         \
        KFREE(z->key);                                                                            \
        free(z);                                                                                  \
        m->n--;                                                                                   \
        return 1;                                                                                 \
    }

#define CMP_I(a, b) (((a) > (b)) - ((a) < (b)))
#define NOFREE(k) ((void)0)
RB_DEFINE(im, int64_t, CMP_I, NOFREE)
#define CMP_S(a, b) strcmp((a), (b))
#define SFREE(k) free(k)
RB_DEFINE(sm, char*, CMP_S, SFREE)

/* Hash-Map mit offener Adressierung für den Vergleich get gegen Map<i64, i64> */
typedef struct { int64_t* k; int64_t* v; char* used; int64_t cap; } hmap;
static uint64_t mix(uint64_t x) { x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33; return x; }
static void hput(hmap* h, int64_t k, int64_t v) {
    uint64_t i = mix((uint64_t)k) & (uint64_t)(h->cap - 1);
    while (h->used[i] && h->k[i] != k) i = (i + 1) & (uint64_t)(h->cap - 1);
    h->used[i] = 1; h->k[i] = k; h->v[i] = v;
}
static int64_t* hget(hmap* h, int64_t k) {
    uint64_t i = mix((uint64_t)k) & (uint64_t)(h->cap - 1);
    while (h->used[i]) { if (h->k[i] == k) return &h->v[i]; i = (i + 1) & (uint64_t)(h->cap - 1); }
    return NULL;
}

/* Heap: kleinstes zuerst */
typedef struct { int64_t prio; int64_t id; } job;
static int job_cmp(const job* a, const job* b) {
    int c = CMP_I(a->prio, b->prio);
    return c != 0 ? c : CMP_I(a->id, b->id);
}

static int64_t* keys(int64_t n, int64_t seed) {
    int64_t* v = (int64_t*)malloc(sizeof(int64_t) * (size_t)n);
    int64_t x = seed;
    for (int64_t i = 0; i < n; i++) { x = (x * 1103515245 + 12345) % 2147483648LL; v[i] = x; }
    return v;
}

static char* kstr(int64_t x) {
    char buf[32];
    snprintf(buf, sizeof buf, "k%lld", (long long)x);
    return strdup(buf);
}

int main(void) {
    const int64_t n = 1000000, ns = 300000, nr = 100000, nsmall = 10000;
    int64_t* ks = keys(n, 42);
    int64_t* qs = keys(n, 7);
    for (int64_t i = 0; i < n; i += 2) qs[i] = ks[i];
    char** sks = (char**)malloc(sizeof(char*) * (size_t)ns);
    char** sqs = (char**)malloc(sizeof(char*) * (size_t)ns);
    for (int64_t i = 0; i < ns; i++) { sks[i] = kstr(ks[i]); sqs[i] = kstr(qs[i]); }
    phase_start();

    im_map m = {NULL, 0};
    for (int64_t i = 0; i < n; i++) im_put(&m, ks[i], ks[i] & 1023);
    phase("map_put");
    int64_t s = 0;
    for (int64_t i = 0; i < n; i++) { im_node* e = im_find(&m, qs[i]); s += e ? e->value : 0; }
    phase("map_get");
    check("map_get", s);
    s = 0;
    for (im_node* e = im_first(&m); e; e = im_next(e)) s += e->value;
    phase("map_walk");
    check("map_walk", s);
    s = 0;
    for (int64_t i = 0; i < nr; i++) {
        im_node* e = im_lower(&m, qs[i]);
        for (int j = 0; j < 10 && e; j++) { s += e->value; e = im_next(e); }
    }
    phase("range_chain");
    check("range_chain", s);
    s = 0;
    for (int64_t i = 0; i < nr; i++) {
        im_node* e = im_lower(&m, qs[i]);
        for (int j = 0; j < 10 && e; j++) { s += e->value; e = im_next(e); }
    }
    phase("range_hand");
    check("range_hand", s);

    hmap h;
    h.cap = 1 << 21;
    h.k = (int64_t*)calloc((size_t)h.cap, 8); h.v = (int64_t*)calloc((size_t)h.cap, 8); h.used = (char*)calloc((size_t)h.cap, 1);
    for (int64_t i = 0; i < n; i++) hput(&h, ks[i], ks[i] & 1023);
    phase_start();
    s = 0;
    for (int64_t i = 0; i < n; i++) { int64_t* v = hget(&h, qs[i]); s += v ? *v : 0; }
    phase("hash_get");
    check("hash_get", s);

    int64_t r = 0;
    for (int64_t i = 0; i < n; i++) r += im_remove(&m, ks[i]);
    phase("map_remove");
    check("map_remove", r * 1000 + m.n);

    im_map few = {NULL, 0};
    for (int64_t i = 0; i < nsmall; i++) im_put(&few, ks[i], ks[i] & 1023);
    phase_start();
    s = 0;
    for (int64_t i = 0; i < nr; i++) {
        im_node* e = im_lower(&few, qs[i]);
        for (int j = 0; j < 10 && e; j++) { s += e->value; e = im_next(e); }
    }
    phase("range_small");
    check("range_small", s);

    sm_map sm = {NULL, 0};
    for (int64_t i = 0; i < ns; i++) sm_put(&sm, strdup(sks[i]), ks[i] & 1023);
    phase("smap_put");
    s = 0;
    for (int64_t i = 0; i < ns; i++) { sm_node* e = sm_find(&sm, sqs[i]); s += e ? e->value : 0; }
    phase("smap_get");
    check("smap_get", s);
    s = 0;
    for (sm_node* e = sm_first(&sm); e; e = sm_next(e)) s += e->value;
    phase("smap_walk");
    check("smap_walk", s);
    r = 0;
    for (int64_t i = 0; i < ns; i++) r += sm_remove(&sm, sks[i]);
    phase("smap_remove");
    check("smap_remove", r * 1000 + sm.n);

    /* Heap mit i64 */
    int64_t* hp = (int64_t*)malloc(sizeof(int64_t) * (size_t)n);
    int64_t hn = 0;
    for (int64_t i = 0; i < n; i++) {
        int64_t x = ks[i], k = hn++;
        while (k > 0) {
            int64_t pa = (k - 1) / 2;
            if (hp[pa] <= x) break;
            hp[k] = hp[pa]; k = pa;
        }
        hp[k] = x;
    }
    phase("pq_push");
    s = 0;
    int64_t prev = -1, ok = 1;
    while (hn > 0) {
        int64_t top = hp[0], x = hp[--hn], k = 0;
        while (1) {
            int64_t c = 2 * k + 1;
            if (c >= hn) break;
            if (c + 1 < hn && hp[c + 1] < hp[c]) c++;
            if (x <= hp[c]) break;
            hp[k] = hp[c]; k = c;
        }
        if (hn > 0) hp[k] = x;
        if (top < prev) ok = 0;
        prev = top;
        s = (s * 31 + top) % 1000000007;
    }
    phase("pq_pop");
    check("pq_pop", s * 10 + ok);

    /* Heap mit Objekten (ein Objekt je Element) */
    job** jp = (job**)malloc(sizeof(job*) * (size_t)n);
    hn = 0;
    for (int64_t i = 0; i < n; i++) {
        job* x = (job*)malloc(sizeof(job));
        x->prio = ks[i] & 65535; x->id = i;
        int64_t k = hn++;
        while (k > 0) {
            int64_t pa = (k - 1) / 2;
            if (job_cmp(jp[pa], x) <= 0) break;
            jp[k] = jp[pa]; k = pa;
        }
        jp[k] = x;
    }
    phase("pqo_push");
    s = 0;
    while (hn > 0) {
        job* top = jp[0];
        job* x = jp[--hn];
        int64_t k = 0;
        while (1) {
            int64_t c = 2 * k + 1;
            if (c >= hn) break;
            if (c + 1 < hn && job_cmp(jp[c + 1], jp[c]) < 0) c++;
            if (job_cmp(x, jp[c]) <= 0) break;
            jp[k] = jp[c]; k = c;
        }
        if (hn > 0) jp[k] = x;
        s = (s * 31 + top->id) % 1000000007;
        free(top);
    }
    phase("pqo_pop");
    check("pqo_pop", s);

    /* Ringpuffer vorn gegen Vektor hinten */
    int64_t cap = 1 << 20, head = 0, len = 0;
    int64_t* ring = (int64_t*)malloc(sizeof(int64_t) * (size_t)cap);
    for (int64_t i = 0; i < n; i++) { head = (head - 1 + cap) & (cap - 1); ring[head] = i; len++; }
    s = 0;
    while (len > 0) { s += ring[head]; head = (head + 1) & (cap - 1); len--; }
    phase("deque_front");
    check("deque_front", s);
    int64_t* vec = (int64_t*)malloc(sizeof(int64_t) * (size_t)n);
    int64_t vl = 0;
    for (int64_t i = 0; i < n; i++) vec[vl++] = i;
    s = 0;
    while (vl > 0) s += vec[--vl];
    phase("vec_back");
    check("vec_back", s);
    return 0;
}
