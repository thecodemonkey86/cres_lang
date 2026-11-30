/* Vergleichsprogramm zu b03_objects.cres: virtuelle Methoden über eine Tabelle */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct Shape Shape;
typedef struct { int64_t (*area)(const Shape*); } VT;
struct Shape { const VT* vt; };
typedef struct { Shape base; int64_t w, h; } Rect;
typedef struct { Shape base; int64_t s; } Square;

static int64_t rect_area(const Shape* p) { const Rect* r = (const Rect*)p; return r->w * r->h; }
static int64_t square_area(const Shape* p) { const Square* q = (const Square*)p; return q->s * q->s; }
static const VT RECT = { rect_area };
static const VT SQUARE = { square_area };

typedef struct { int64_t n, total; } Counter;
static void add(Counter* c, int64_t v) { c->n++; c->total = c->total + v; }

int main(void) {
    volatile int64_t count = 1000000;
    int64_t len = 0, cap = 16;
    Shape** shapes = malloc(sizeof(Shape*) * cap);
    for (int64_t i = 0; i < count; i++) {
        Shape* s;
        if (i % 3 == 0) {
            Square* q = malloc(sizeof(Square)); q->base.vt = &SQUARE; q->s = i % 100; s = &q->base;
        } else {
            Rect* r = malloc(sizeof(Rect)); r->base.vt = &RECT; r->w = i % 50; r->h = i % 70; s = &r->base;
        }
        if (len == cap) { cap *= 2; shapes = realloc(shapes, sizeof(Shape*) * cap); }
        shapes[len++] = s;
    }
    Counter c = { 0, 0 };
    for (int64_t round = 0; round < 10; round++)
        for (int64_t i = 0; i < len; i++) add(&c, shapes[i]->vt->area(shapes[i]));
    printf("n %lld\n", (long long)c.n);
    printf("total %lld\n", (long long)c.total);
    for (int64_t i = 0; i < len; i++) free(shapes[i]);
    free(shapes);
    return 0;
}
