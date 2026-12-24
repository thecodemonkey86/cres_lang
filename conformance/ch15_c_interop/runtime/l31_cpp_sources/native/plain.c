#include <stdbool.h>
#ifdef __cplusplus
#error "a C source is compiled as C"
#endif

long long tcpp_plain(long long x) { return x + 1; }
bool tcpp_is_c(void) { return true; }
