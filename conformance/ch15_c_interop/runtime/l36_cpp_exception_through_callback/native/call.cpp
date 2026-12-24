#include <cstdio>
#include <stdexcept>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

static void line(const char* text) {
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    std::printf("%s\n", text);
    std::fflush(stdout);
}

struct Local {
    ~Local() { line("~Local"); }
};

extern "C" long long tcall_run(long long (*f)(void*, long long), void* ctx, long long x) {
    Local l;
    long long r = f(ctx, x);
    if (r == 0) throw std::runtime_error("no result");
    return r;
}
