/* Schleifen in C, die einen Rückruf aus Cres rufen (Phasen M35). */
#include <stdint.h>

int64_t p09_sum(int64_t (*f)(void* ctx, int64_t), void* ctx, int64_t n) {
    int64_t x = 1;
    for (int64_t i = 0; i < n; i++)
        x = f(ctx, x + i);
    return x;
}

double p09_fsum(double (*f)(void* ctx, double), void* ctx, int64_t n) {
    double x = 0.0;
    for (int64_t i = 0; i < n; i++)
        x = f(ctx, x);
    return x;
}

static int64_t (*kept)(void*, int64_t);
static void* kept_ctx;
static void (*kept_release)(void*);

void p09_keep(int64_t (*f)(void* ctx, int64_t), void* ctx, void (*release)(void*)) {
    kept = f;
    kept_ctx = ctx;
    kept_release = release;
}

int64_t p09_kept_sum(int64_t n) {
    int64_t x = 1;
    for (int64_t i = 0; i < n; i++)
        x = kept(kept_ctx, x + i);
    return x;
}

void p09_drop(void) {
    kept_release(kept_ctx);
    kept = 0;
}

int64_t p09_step(int64_t x) {
    return (x * 3 + 1) % 1000003;
}
