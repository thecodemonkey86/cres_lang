/* Vergleichsprogramm zu b10_hashing.cres */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

int main(void) {
    volatile int64_t vcount = 4000000;
    int64_t count = vcount;
    int64_t len = 0, cap = 16;
    uint8_t* data = malloc((size_t)cap);
    uint32_t s = 2463534242u;
    for (int64_t i = 0; i < count; i++) {
        s = s ^ (s << 13);
        s = s ^ (s >> 17);
        s = s ^ (s << 5);
        if (len == cap) { cap *= 2; data = realloc(data, (size_t)cap); }
        data[len++] = (uint8_t)(s & 255);
    }
    printf("seed %llu\n", (unsigned long long)s);

    uint32_t table[256];
    for (int64_t i = 0; i < 256; i++) {
        uint32_t c = (uint32_t)i;
        for (int k = 0; k < 8; k++) c = (c & 1) ? 0xEDB88320u ^ (c >> 1) : c >> 1;
        table[i] = c;
    }
    uint32_t crc = 0xFFFFFFFFu;
    for (int round = 0; round < 5; round++)
        for (int64_t i = 0; i < len; i++) crc = table[(crc ^ data[i]) & 255] ^ (crc >> 8);
    printf("crc %llu\n", (unsigned long long)(crc ^ 0xFFFFFFFFu));

    uint32_t fnv = 2166136261u;
    for (int round = 0; round < 5; round++)
        for (int64_t i = 0; i < len; i++) {
            uint64_t wide = (uint64_t)(fnv ^ data[i]) * 16777619;
            fnv = (uint32_t)(wide & 0xFFFFFFFFu);
        }
    printf("fnv %llu\n", (unsigned long long)fnv);

    uint64_t h = 1469598103934665603ull;
    for (int round = 0; round < 5; round++)
        for (int64_t i = 0; i < len; i++) {
            h = (h ^ (uint64_t)data[i]) & 0xFFFFFFFFFFull;
            h = h * 1099 + 7;
        }
    printf("hash %llu\n", (unsigned long long)h);
    free(data);
    return 0;
}
