#include <string>

struct Part {
    static int count;
    std::string text;
    Part();
    const char* get();
};
int Part::count = 0;
Part shared_part;

Part::Part() { text = "first "; }
const char* Part::get() {
    text = "first " + std::to_string(++count);
    return text.c_str();
}

extern "C" const char* tfirst_text() { return shared_part.get(); }
