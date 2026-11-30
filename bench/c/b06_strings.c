/* Vergleichsprogramm zu b06_strings.cres: wachsender Puffer, Teile auf dem Heap */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct { char* p; size_t len, cap; } Buf;
static void append(Buf* b, const char* s, size_t n) {
    if (b->len + n + 1 > b->cap) {
        while (b->len + n + 1 > b->cap) b->cap = b->cap ? b->cap * 2 : 64;
        b->p = realloc(b->p, b->cap);
    }
    memcpy(b->p + b->len, s, n);
    b->len += n;
    b->p[b->len] = 0;
}

int main(void) {
    volatile int64_t count = 1000000;
    Buf sb = { 0, 0, 0 };
    char num[32];
    for (int64_t i = 0; i < count; i++) {
        int n = snprintf(num, sizeof num, "%lld", (long long)i);
        append(&sb, num, (size_t)n);
        append(&sb, ",", 1);
    }
    char* text = malloc(sb.len + 1);
    memcpy(text, sb.p, sb.len + 1);
    printf("length %lld\n", (long long)sb.len);

    int64_t commas = 0, sevens = 0;
    for (size_t i = 0; i < sb.len; i++) {
        if (text[i] == ',') commas++;
        else if (text[i] == '7') sevens++;
    }
    printf("commas %lld\n", (long long)commas);
    printf("sevens %lld\n", (long long)sevens);

    int64_t nparts = 0, cap = 16, found = 0;
    char** parts = malloc(sizeof(char*) * cap);
    size_t start = 0;
    for (size_t i = 0; i <= sb.len; i++) {
        if (i == sb.len || text[i] == ',') {
            size_t n = i - start;
            char* p = malloc(n + 1);
            memcpy(p, text + start, n);
            p[n] = 0;
            if (nparts == cap) { cap *= 2; parts = realloc(parts, sizeof(char*) * cap); }
            parts[nparts++] = p;
            start = i + 1;
        }
    }
    for (int64_t i = 0; i < nparts; i++) if (strstr(parts[i], "99")) found++;
    printf("parts %lld\n", (long long)nparts);
    printf("found %lld\n", (long long)found);

    int64_t total = 0;
    for (int64_t i = 0; i < 300000; i++) {
        char a[32], b[32];
        int na = snprintf(a, sizeof a, "%lld", (long long)i);
        int nb = snprintf(b, sizeof b, "%lld", (long long)(i * 3));
        char* s = malloc((size_t)(na + nb + 3));
        s[0] = 'k';
        memcpy(s + 1, a, (size_t)na);
        s[na + 1] = '-';
        memcpy(s + na + 2, b, (size_t)nb + 1);
        total = total + (int64_t)strlen(s);
        free(s);
    }
    printf("total %lld\n", (long long)total);
    for (int64_t i = 0; i < nparts; i++) free(parts[i]);
    free(parts);
    free(text);
    free(sb.p);
    return 0;
}
