#include <stdint.h>
#ifdef _WIN32
#include <windows.h>
void twait_ms(int32_t ms) { Sleep((DWORD)ms); }
#else
#include <unistd.h>
void twait_ms(int32_t ms) { usleep((useconds_t)ms * 1000); }
#endif

int64_t twait_call(int64_t (*f)(void*, int64_t), void* ctx) { return f(ctx, 1); }
