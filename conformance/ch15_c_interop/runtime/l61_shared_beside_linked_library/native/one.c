#include <stdint.h>

int64_t tw_count = 10;

int64_t tw_step(void) {
    return ++tw_count;
}

int64_t tone_next(void) {
    return tw_step();
}
