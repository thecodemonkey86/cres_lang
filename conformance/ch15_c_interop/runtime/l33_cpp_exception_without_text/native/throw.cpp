#include <stdexcept>
#include <string>

extern "C" int tthrow_run(int how) {
    if (how == 1) throw std::runtime_error("no shape " + std::to_string(how));
    if (how == 2) throw how;
    return 7;
}
