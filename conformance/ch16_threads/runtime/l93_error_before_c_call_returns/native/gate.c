/* Ein Tor, an dem ein Thread in C wartet, bis ein anderer es öffnet */
#ifdef _WIN32
#include <windows.h>

static volatile LONG is_open;

void gate_open(void) { InterlockedExchange(&is_open, 1); }

void gate_wait(void) {
    while (!InterlockedCompareExchange(&is_open, 0, 0)) Sleep(5);
}
#else
#include <time.h>

static int is_open;

void gate_open(void) { __atomic_store_n(&is_open, 1, __ATOMIC_RELEASE); }

void gate_wait(void) {
    struct timespec t = { 0, 5000000 };
    while (!__atomic_load_n(&is_open, __ATOMIC_ACQUIRE)) nanosleep(&t, 0);
}
#endif
