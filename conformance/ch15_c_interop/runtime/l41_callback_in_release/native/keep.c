#include <stdint.h>
#include <stdlib.h>

typedef struct {
    int64_t (*f)(void*, int64_t);
    void* ctx;
    void (*release)(void*);
} Keeper;

Keeper* tkeep_new(int64_t (*f)(void*, int64_t), void* ctx, void (*release)(void*)) {
    Keeper* k = malloc(sizeof *k);
    k->f = f;
    k->ctx = ctx;
    k->release = release;
    return k;
}
int64_t tkeep_call(Keeper* k, int64_t x) { return k->f(k->ctx, x); }
void tkeep_free(Keeper* k) {
    k->f(k->ctx, 0);
    k->release(k->ctx);
    free(k);
}
