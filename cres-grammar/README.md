# Cres grammar and test run

[Deutsch](README.de.md)

Executable grammar of the Cres language with test programs.

## Contents

| Path | Purpose |
|---|---|
| `Cres.g4` | Grammar in ANTLR4 format (normative) |
| `tools/preprocess.py` | Conditional compilation: resolves `#if` / `#else` / `#endif` before parsing |
| `tools/run_tests.py` | Test run with the ANTLR parser |
| `tools/difftest.py` | Compares the ANTLR parser and `crescc ast` on mutated programs |
| `tools/spec_check.py` | Checks the specification itself: references to rules, statements and tests, and that the two language versions agree (M55) |
| `tools/variants.py` | Writes the conformance tests in another notation (`parens`, `rename`, `order`, `fmt`); every verdict must stay the same (Chapter 14) |
| `tests/pos/*.cres` | Example programs that must be accepted |
| `tests/neg/*.cres` | Programs that must be rejected (first line `// Name: …`) |
| `tests/parse_probes/*.cres` | Programs whose first statement must be read as a certain rule (`// Lesart: …`) |
| `../conformance/**/*.cres` | Conformance tests of the specification; only the syntax is checked here, also for the programs that must be rejected semantically |
| `gen/` | Python parser generated from `Cres.g4` |
| [`test-report.txt`](test-report.txt) | Output of an earlier test run (November 2026); `run_tests.py` prints today's numbers at the end |
| `examples/hello/cres.yaml` | Example: program with a dependency |
| `examples/mathlib/cres.yaml` | Example: library |

## Run the tests

Prerequisite: Python 3 and the package `antlr4-python3-runtime` (version 4.13.2).

```
pip install antlr4-python3-runtime==4.13.2
python3 tools/run_tests.py
```

After the bootstrap, `python tools/difftest.py [COUNT] [SEED]` compares the two parsers.

## Generate the parser again

After a change to `Cres.g4`, `gen/` must be generated again. With Node.js:

```
npm install antlr-ng
npx antlr-ng -Dlanguage=Python3 -o gen Cres.g4
```

Alternatively with the official ANTLR tool (Java):

```
java -jar antlr-4.13.2-complete.jar -Dlanguage=Python3 -o gen Cres.g4
```

The parser in `gen/` was generated with antlr-ng 1.0.10. This grammar has not been tested with the Java tool.
