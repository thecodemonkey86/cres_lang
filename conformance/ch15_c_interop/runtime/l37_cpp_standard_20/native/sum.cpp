#include <concepts>
#include <cstddef>
#include <cstdint>
#include <span>

template <std::integral T>
static long long sum(std::span<const T> s) {
    long long r = 0;
    for (T x : s) r += x;
    return r;
}

extern "C" long long tstd_sum(const uint8_t* p, size_t n) { return sum(std::span<const uint8_t>(p, n)); }
extern "C" bool tstd_newer() { return __cplusplus > 202002L; }
