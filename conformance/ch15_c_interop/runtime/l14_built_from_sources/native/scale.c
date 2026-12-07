/* Testbibliothek tbuilt, erste Quelle: benutzt die zweite Quelle, die Kopfdatei aus include
   und das Makro aus defines */
#include "tbuilt.h"

int64_t tb_scale(int64_t x) {
    return x * TB_FACTOR + tb_offset();
}

typedef struct TbBox { int64_t value; } TbBox;
static TbBox tb_the_box;

void* tb_box_new(int64_t value) {
    tb_the_box.value = value;
    return &tb_the_box;
}

int64_t tb_box_get(void* box) {
    return ((TbBox*)box)->value;
}

void tb_box_free(void* box) {
    ((TbBox*)box)->value = 0;
}
