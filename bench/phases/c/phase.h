/* Zeitmessung der Phasenprogramme (M33): phase_ms() liefert die Millisekunden seit dem
 * letzten Aufruf, wie ElapsedTimer.restart() in den Cres-Programmen. */
#ifndef PHASE_H
#define PHASE_H
#include <stdint.h>
#include <stdio.h>
#ifdef _WIN32
#include <windows.h>
static double phase_now(void) {
    LARGE_INTEGER f, c;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&c);
    return (double)c.QuadPart * 1000.0 / (double)f.QuadPart;
}
#else
#include <time.h>
static double phase_now(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec / 1000000.0;
}
#endif
static double phase_origin;
static void phase_start(void) { phase_origin = phase_now(); }
static void phase(const char* name) {
    double now = phase_now();
    printf("phase %s %lld\n", name, (long long)(now - phase_origin));
    phase_origin = phase_now();
}
static void check(const char* name, int64_t v) { printf("check %s %lld\n", name, (long long)v); }
#endif
