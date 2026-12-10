/* Zweite C-Testbibliothek für Kapitel 15 (C-Anbindung): exportiert ein Symbol, das auch
 * crestest exportiert, mit anderem Ergebnis. Der Testlauf übersetzt sie wie crestest.c nach
 * build/ (crestest2.dll, libcrestest2.so, libcrestest2.dylib).
 */
#include <stdint.h>

#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif

API int32_t tl_number(void) { return 2; }
