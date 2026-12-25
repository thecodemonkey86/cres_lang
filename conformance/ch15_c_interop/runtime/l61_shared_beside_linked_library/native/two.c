#include <stdint.h>

int64_t tw_count = 20;

int64_t tw_step(void) {
    return ++tw_count;
}

int64_t ttwo_next(void) {
    return tw_step();
}
