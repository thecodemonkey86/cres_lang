#include <string>

struct Part {
    static int count;
    std::string text;
    Part();
    const char* get();
};
int Part::count = 0;
Part shared_part;

Part::Part() { text = "second "; }
const char* Part::get() {
    text = "second " + std::to_string(++count);
    return text.c_str();
}

extern "C" const char* tsecond_text() { return shared_part.get(); }
