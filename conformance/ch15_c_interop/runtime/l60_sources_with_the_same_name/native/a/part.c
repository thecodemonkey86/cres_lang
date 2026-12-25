#include <stdint.h>
#include "cfg/level.h"

int64_t ts_second(void);

int64_t ts_first(void) {
    return ts_second() * 100 + LEVEL;
}
