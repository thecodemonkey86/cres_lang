/* Vergleichsprogramm zu b08_threads.cres: vier Arbeitsthreads, 16 Teile */
#include <stdio.h>
#include <stdint.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <pthread.h>
#endif

static int64_t results[16];
static volatile long next_part = 0;

static int64_t chunk(int64_t part) {
    int64_t s = 0, start = part * 5000000;
    for (int64_t i = start; i < start + 5000000; i++) s = (s * 31 + i) % 1000000007;
    return s;
}

static int take(void) {
#ifdef _WIN32
    return (int)InterlockedIncrement(&next_part) - 1;
#else
    return (int)__atomic_fetch_add(&next_part, 1, __ATOMIC_SEQ_CST);
#endif
}

#ifdef _WIN32
static DWORD WINAPI worker(LPVOID arg) {
#else
static void* worker(void* arg) {
#endif
    (void)arg;
    for (int p = take(); p < 16; p = take()) results[p] = chunk(p);
    return 0;
}

int main(void) {
#ifdef _WIN32
    HANDLE t[4];
    for (int i = 0; i < 4; i++) t[i] = CreateThread(NULL, 0, worker, NULL, 0, NULL);
    WaitForMultipleObjects(4, t, TRUE, INFINITE);
#else
    pthread_t t[4];
    for (int i = 0; i < 4; i++) pthread_create(&t[i], NULL, worker, NULL);
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
#endif
    int64_t total = 0;
    for (int i = 0; i < 16; i++) total = (total + results[i]) % 1000000007;
    printf("total %lld\n", (long long)total);
    return 0;
}
