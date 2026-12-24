#include <stdexcept>

struct File { int open; };

extern "C" File* tfree_new(void) { return new File{1}; }
extern "C" void tfree_free(File* f) {
    delete f;
    throw std::logic_error("cannot close");
}
