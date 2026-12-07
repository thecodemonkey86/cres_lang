/* Gegenstück zu p09_callbacks: dieselben Schleifen über einen Funktionszeiger mit Kontext. */
#include "phase.h"

#if defined(_MSC_VER)
#define NOINLINE __declspec(noinline)
#else
#define NOINLINE __attribute__((noinline))
#endif

typedef struct { int64_t calls; } Tally;

static int64_t step(void* ctx, int64_t v) { (void)ctx; return (v * 3 + 1) % 1000003; }
static int64_t step_count(void* ctx, int64_t v) { ((Tally*)ctx)->calls += 1; return (v * 3 + 1) % 1000003; }
static double half(void* ctx, double v) { (void)ctx; return v * 0.5 + 1.0; }
static NOINLINE int64_t plain(int64_t x) { return (x * 3 + 1) % 1000003; }

static NOINLINE int64_t sum(int64_t (*volatile f)(void*, int64_t), void* ctx, int64_t n) {
    int64_t x = 1;
    for (int64_t i = 0; i < n; i++)
        x = f(ctx, x + i);
    return x;
}

static NOINLINE double fsum(double (*volatile f)(void*, double), void* ctx, int64_t n) {
    double x = 0.0;
    for (int64_t i = 0; i < n; i++)
        x = f(ctx, x);
    return x;
}

int main(void) {
    phase_start();
    int64_t x = sum(step, 0, 10000000);
    phase("callback_i64");
    check("callback_i64", x);

    Tally tally = {0};
    x = sum(step_count, &tally, 10000000);
    phase("callback_capture");
    check("callback_capture", x + tally.calls);

    double y = fsum(half, 0, 10000000);
    phase("callback_f64");
    check("callback_f64", (int64_t)(y * 1000.0));

    phase_start();
    x = sum(step, 0, 10000000);
    phase("callback_kept");
    check("callback_kept", x);

    x = 1;
    phase_start();
    for (int64_t i = 0; i < 10000000; i++)
        x = plain(x + i);
    phase("call_to_c");
    check("call_to_c", x);
    return 0;
}
