#ifdef _WIN32
#include <windows.h>
#else
#include <time.h>
#endif

/* hält den aufrufenden Thread eine Minute lang in C fest */
void pause_a_minute(void) {
#ifdef _WIN32
    Sleep(60000);
#else
    struct timespec t = { 60, 0 };
    nanosleep(&t, 0);
#endif
}
