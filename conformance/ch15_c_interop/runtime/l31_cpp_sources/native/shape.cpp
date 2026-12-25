#include "shape.hpp"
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

Shape::Shape(int n) : count(n) {}
Shape::~Shape() {
    line(("~Shape " + std::to_string(count)).c_str());
}
std::string Shape::text() const {
    std::string all = prefix();
    for (const auto& p : parts) all += p;
    return all;
}

extern "C" {
long long tcpp_plain(long long x);

Shape* tcpp_new(int n) {
    if (n < 0) return nullptr;
    Shape* s = new Shape(n);
    s->add("bbb");
    return s;
}
void tcpp_free(Shape* s) { delete s; }
int tcpp_size(const Shape* s) { return s->size(); }
const char* tcpp_text(const Shape* s) {
    static std::string kept;
    kept = s->text();
    return kept.c_str();
}
int tcpp_standard() { return (int)(__cplusplus / 100 % 100); }
bool tcpp_is_c(void);
long long tcpp_checked(int x) {
    try {
        if (x < 0) throw std::runtime_error("negative");
        return tcpp_plain(x);
    } catch (const std::exception&) {
        return -1;
    }
}
long long tcpp_call(long long (*f)(void*, long long), void* ctx) {
    std::vector<long long> v(3, 1);
    return f(ctx, (long long)v.size());
}
}
