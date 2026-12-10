# Cres Conformance Tests (Chapter 14)

[Deutsch](Cres%20Conformance%20Tests.de.md)

As of 22.11.2026, Draft 0.4. This document fills in Chapter 14 of the Cres Specification Outline, which specifies how the Conformance test suite is structured, how a test program indicates its expected result, when an implementation is compliant and how coverage of the rules is checked.

The decisions for this chapter appear in Sections 25 and 26 of the design decisions, including V-14.2 and V-14.3. Normative rule numbers follow the form `R-14.n`. [Design decisions](Cres%20Design%20Decisions.md)

## 0. Clarifications adopted during the rule coverage review

| No | Proposal |
|---|---|
| V-14.1 | Runtime tests can set command line arguments (`// Argumente: …`) and default input (`// Eingabe: "…"`) (R-14.5). |
| V-14.3 | (assumed on 22.11.2026, from Milestone M5) Each runtime test runs per mode in a fresh, empty working directory, where it is allowed to create, read and delete files and directories; relative paths refer to them. After that, the directory is deleted. Outside of it, a test does not write anything. `cres.io` (R-13.19, R-13.20) can be checked without prepared files, and tests do not interfere with each other. |
| V-14.4 | (assumed on 3.12.2026) A runtime test can set with `// Höchstdauer: N s` how long a run per mode may take at most; if it takes longer, the test fails (R-14.5). This catches a program that prints what is expected but waits for something that ends immediately according to the specification, such as a process that the release kills (R-13.68). |
| V-14.5 | (assumed on 10.12.2026) Rule coverage is a check, not a report: a gap fails the test run. In addition, each rule that `crescc` or `cresc` can name in an error message needs a rejected test that lists it in its header (R-14.6). Reason: the bug reports of 8 to 10.12.2026 found many programs that the compilers wrongly accepted; a rule with an error message but no rejected test is the most common gap behind them. |
| V-14.6 | (assumed on 10.12.2026) Varied tests: a tool rewrites the test suite in another notation that the specification says changes nothing, starting with grouping parentheses around subexpressions (R-8.6). Each varied test must have the same judgment as the original (R-14.7). Parentheses that carry meaning are left out: around the callee of a call, around a chain with `?.` (R-6.16) and around a number literal after a minus (R-4.7). Reason: five findings of 10.12.2026 (and one of 8.12.2026) were parentheses that an implementation treated differently from the expression without them. |
| V-14.2 | (assumed on 21.11.2026, from Milestone M3) An error message may specify several rules: the violated rule and the rules that justify why it is violated. `x.run()` after `x = null;` Injured R-6.2, justified by R-6.11; indicates the message `[R-6.2, R-6.11]`. A rejected test is met if one of the above rules is the expected one (R-14.7). without this clarification, the main rule would have to change depending on the cause, although the violation is the same. |

## 1. Test suite layout

**R-14.1 (Storage).** The test suite is located in the directory `conformance/`, per chapter in a subdirectory `chNN_topic/` with up to three types of tests:

| Directory | Contents |
|---|---|
| `accepted/` | Programs that need to be translated, if necessary with the exact warnings marked |
| `rejected/` | Programs that have to be rejected with exactly one error of a particular rule in a particular line |
| `runtime/` | Programs with `main`, which are executed and must deliver a fixed output and a fixed exit code |

A test can be a single file `name.cres` or a **project test** under `name/` with an `cres.yaml` manifest. Use a project test when the case requires multiple files or a manifest, especially in Chapter 11. Place test headers at the top of `cres.yaml` as YAML comments such as `# Regel: …`. Any library referred to by `path` in a subdirectory belongs to the same test.

**R-14.2 (Names).** File names begin with `a` (accepted), `n` (rejected, “negative”) or `l` (run time), followed by a two-digit number and a short description: `n05_return_in_finally.cres`.

## 2. Headers and markers

**R-14.3 (Accepted programs).** Start with `// Konformitätstest Kapitel N – muss übersetzt werden.` and optionally follow it with `// Regel: R-x.y, …`. Specify expected warnings in the header (`// Erwartet: genau eine Warnung, …`) and end each line that should produce a warning with `// WARNUNG`. Reserve `// FEHLER` for rejected programs.

**R-14.4 (Rejected programs).** Include the following header lines.
- `// Regel: R-x.y …` – the first rule mentioned is the one whose error is expected, the others explain the connection;
- `// Erwartet: genau ein Fehler, in der mit FEHLER markierten Zeile (Begründung).`

Exactly one line is marked at the end `// FEHLER`, in YAML files of a project test `# FEHLER`. otherwise, the program does not contain an error; without the marked line it would be correct or at most incomplete. The expected error may be a syntax error or a directive error (for example, for `??=` or `#define`); then the first reported error must be in the marked line.

**R-14.5 (Runtime tests).** Include `// Regel: …` and one or two expectation lines.

```
// Erwartet: Ausgabe "…"; Exit-Code n; Fehlerausgabe enthält "…"
// Erwartet (debug): …
// Erwartet (release): …
```

Run each runtime test in a fresh, empty working directory for each mode. The test may write there. Remove the directory after the test (V-14.3).

Optionally, set three more headers to start the program (V-14.1):

```
// Argumente: eins zwei
// Eingabe: "a\nb\n"
// Höchstdauer: 10 s
```

A test may carry the header `// Seit: M21` (or another milestone): it documents the milestone that brought what the test needs. No tool skips such a test; since M23 every new feature is implemented in `crescc` and `cresc` alike, and both run all tests.

`Argumente` are words separated by spaces, which `main` is given in `args`; `Eingabe` is the full text of the standard input in the spelling of a string literal; if they are missing, there are no arguments and an empty input. `Höchstdauer` is a whole number of seconds that a run per mode may take at most, measured from the start to the end of the program without compiling it (V-14.4); without it there is no limit.

Without mode, the expectation applies to both modes. `Ausgabe` is the full text of the standard output; lines are separated by `\n`, the last line break is missing. In the quoted texts of `Erwartet` and `Eingabe`, `\n`, `\r` and `\t` stand for line feed, carriage return and tab, a backslash before any other character for that character. `Fehlerausgabe enthält` only checks if the text occurs, otherwise messages may differ per implementation. Missing `Ausgabe`, the standard output is not checked.

**R-14.6 (Rule coverage).** Refer to each rule `R-x.y` in at least one test header. Where applicable, include an accepted and a rejected case. In addition, list each rule that an implementation can name in an error message in the header of at least one rejected test (V-14.5). The test runner (R-14.8) compares rule definitions with the references in test headers, and the rules in the error messages in the source of `crescc` and `cresc` with the headers of the rejected tests; each gap fails the run, as does a rule in a message that no chapter defines. It excludes Chapters 1 and 14 because they concern the specification and test suite themselves. Section 5 explains the remaining rules that cannot be tested with a single program, Section 5.1 the error rules without a rejected test; they do not count as gaps.

## 3. Implementation conformance

**R-14.7 (Conforming implementation).** An implementation conforms if it produces the expected result for each test in every mode it supports.
- accepted programs translate them, with exactly the marked warnings and no more;
- reject rejected programs with an error of the said rule in the marked line (the rule may stand as a justification next to the violated rule, V-14.2);
- Runtime tests run it in debug and release modes, delivering output, exit code and error output as expected.

An implementation that offers only one mode is compliant with this mode; the rule number of an error specifies the implementation in its message; the wording is free.

## 4. Tools and status

**R-14.8 (Test runs).** These tools test the test suite:

| Tools | Tested |
|---|---|
| `cres-grammar/tools/run_tests.py` | that all test programs are syntactically valid, including all files of a project test; that an expected syntax error is in the marked row; the markings `FEHLER` and the headers of the runtime tests; the rule coverage (R-14.6) |
| `fr-model/run_tests.py`, `fr-model/fuzz.py` | the rules of Chapter 5 on the core language FCres, including execution and random testing |
| `fr-model/compare.py` | that `crescc` (with `--impl cresc` also `cresc`) accepts or rejects FCres programs, translated according to Section 7 of Chapter 5, as the model (handwritten and random programs) |
| `crescc test` | Checks acceptance, rejection, and warnings according to R-14.7. Runtime cases are built natively in both modes and run in fresh working directories. |
| `crescc test --interp` | Runs runtime cases in both modes in the bytecode runtime, the reference of R-12.3, including invariant checks. |
| `cresc test` (Rust implementation, the independent cross-check) | the same judgment per test as `crescc test`; runtime tests run in the interpreter of `cresc` in both modes. |
| `cres-grammar/tools/variants.py parens`, then `crescc test --interp` and `cresc test` on the copy | that each test keeps its judgment, output and exit code when grouping parentheses surround its subexpressions (R-8.6); the tool writes a copy of `conformance/` in which only the notation changes (V-14.6) |

Status 26.11.2026 (M9): `cresc test` and `crescc test` pass all 332 tests; new are 13 tests for the registry in the file system (chapter 11, section 5a) and `l50_sha256` (R-13.46). Before that, status 26.11.2026 (M8): `cresc test` and `crescc test` pass all 318 tests, `crescc test` under Windows (MSVC) and Linux (gcc) with native programs in both modes; new are the runtime tests for processes, the program path and `Dir::removeAll` (R-13.43 to R-13.45). Checks the semantics of all chapters `cresc test`; as of 23.11.2026: all 293 tests pass (translate or reject, runtime tests performed in both modes), including new tests for `cres.random` (R-13.23 to R-13.25), the vector algorithms (R-13.26, R-13.27), `cres.math` (R-13.28, R-13.29), the text aids (R-13.30), the file operations (R-13.31) and `Deque` and `getOrPut` (R-13.32, R-13.33).

**As of 21.11.2026:**

| Chapter | Accepted | Rejected | Runtime | Rules covered |
|---|---|---|---|---|
| 4 Types | 8 | 27 | 2 | 47 of 47 |
| 5 Ownership (Cres and FCres) | 7 + 11 | 26 + 25 | 3 | 25 of 25 |
| 6 Null safety | 5 | 17 | 2 | 23 of 23 |
| 7 Classes and Generics | 6 | 30 | 4 | 28 of 28 |
| 8 statements | 5 | 22 | 4 | 26 out of 28 (+ 2 without test) |
| 9 Exceptions | 4 | 10 | 6 | 19 of 19 |
| 10 Lambdas | 4 | 16 | 1 | 18 of 18 |
| 11 packages and projects | 4 | 13 | 1 | 21 out of 25 (+ 4 without test) |
| 12 Execution model | – | – | 10 | 8 of 12 (+ 4 without a dedicated test) |
| 13 Standard Library | 5 | 7 | 9 | 19 out of 20 (+ 1 without test) |
| **Total** | | | | **234 of 245**, for 11 reasons without test |

Project tests count as one test. Each rule in chapters 4 to 13 is mentioned in at least one test head or justified in section 5; all tests are syntax tested and also semantically (translate or reject) with the first implementation; the outputs of the runtime tests are checked from milestone M4.

## 5. Rules without a dedicated test

These rules cannot be checked with a single test program (R-14.6). The test run reads the table and does not count it as a gap.

| Rules | Justification |
|---|---|
| R-8.11 | Reference to Chapters 4, 6, 7 and 10; verified by their tests |
| R-8.28 | Reference to Chapter 9; tested by its tests |
| R-11.31 | `publish` and `withdraw` are commands, not programs; checked by `.github/scripts/check.py registry` (chapter 11, section 8) |
| R-11.22 | the interim representation is not observable (R-12.4) |
| R-11.33 | protocol of a registry on the network; checked by `.github/scripts/check.py registry-net` |
| R-11.34 | log of events; checked by `.github/scripts/check.py registry-net` (content, rebuilt by `serve`) |
| R-11.35 | the compiler's cache; checked by `.github/scripts/check.py registry-net` |
| R-11.36 | checks of the log; checked by `.github/scripts/check.py registry-net` (rewritten log, changed file) |
| R-11.37 | compiling offline; checked by `.github/scripts/check.py registry-net` |
| R-11.38 | `crescc registry serve` is a command, not a program; checked by `.github/scripts/check.py registry-net` |
| R-12.1 | Definition |
| R-12.2 | covered by R-14.7: each test applies to both modes |
| R-12.3 | concerns the development of implementation, not a program |
| R-12.12 | summary of Chapter 16; covered by its tests |
| R-13.2 | Concerns the versioning of the library, not a program |
| R-15.16 | Boundary of the guarantees for C code; covered by comparing both modes in all runtime tests of chapter 15 |
| R-15.17 | covered by R-14.7: each runtime test of chapter 15 applies to both modes |
| R-16.21 | repeats R-12.10 for every thread; a stack overflow is not tested (R-12.10) |
| R-16.23 | covered by R-14.7: each runtime test of chapter 16 applies to both modes |

### 5.1 Error rules without a rejected test

`crescc` or `cresc` name these rules in an error message, but no rejected test can trigger them (R-14.6, V-14.5).

| Rules | Justification |
|---|---|
| R-11.1 | reported when a source file cannot be read; the test suite only contains valid UTF-8 because its tools read every file as UTF-8 |
| R-15.12 | a missing C library is an error when building in release mode, not when checking; covered by the runtime tests of chapter 15 |
