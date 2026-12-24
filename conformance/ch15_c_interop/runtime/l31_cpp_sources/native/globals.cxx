#include "shape.hpp"

// der Konstruktor läuft, bevor main beginnt
static const std::string kept(2, 'a');
const std::string& prefix() { return kept; }
