#include <stdint.h>
#include <scale.h>
#include "cfg/level.h"
#include "../top.h"

int64_t tv_level(void) {
    return tv_top() + LEVEL * SCALE;
}
