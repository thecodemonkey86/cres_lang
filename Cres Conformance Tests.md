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
| V-14.7 | (assumed on 16.12.2026, milestone M55) Statement catalog: next to the chapters, the statement catalog ([Cres Rule Catalog](Cres%20Rule%20Catalog.md)) splits a rule into sub-statements `R-x.y/a`, `R-x.y/b`, …, each with wording and test obligations (accepted, rejected, runtime, or none with a reason). The rule in the chapter stays normative and keeps its number; the catalog lays down nothing that is not in it. A test names the statements it checks in a header line `// Aussage: R-x.y/a, …` (R-14.6). Reason: the review of cedc0ce (15.12.2026) found three errors in R-4.49, a rule that was covered by R-14.6; the rule contains more than a dozen provisions, and which of them a test checked was recorded nowhere. |
| V-14.8 | (assumed on 16.12.2026, M55) Decision tables: for an area the catalog lays down dimensions and their values and the expected verdict of every combination (accepted, rejected with rule, output). Invalid combinations are excluded with a reason. A generator writes every combination as a program and compares the verdict of every implementation with that of a reference model written from the specification only (`cres-compiler/combos.py`, `fr-model/places`); selected cases become conformance tests. Reason: random programs only produce what their generator knows, and the implementations share their reading of the specification, so comparing them with each other does not find an error they share. |
| V-14.9 | (assumed on 16.12.2026, M55) Invariants: the catalog lists language-wide invariants `INV-n` with the checks that secure them; each has at least one automatic check, and a new language feature is checked against all of them. |
| V-14.10 | (assumed on 16.12.2026, M55) Counterexamples: an attempt to refute a rule with a small program ends in one of five classes: clearly allowed, clearly forbidden, not specified, contradictorily specified, specified but probably undesired. The last three go to the language designer as a question with a proposal before code is written; the answer is recorded in the catalog and, if it changes the language, in the design decisions. |
| V-14.11 | (assumed on 19.12.2026, M58) Catalogue of old faults: every fixed fault of the code generation (`CGen` for native code, `VmLower` for `cresi`) is recorded as a small change that puts it back into today's sources (`cres-compiler/faults/ID.fault`: the change, the commit of the fix, the runtime, the tests of the fix, what shows it, and one sentence on the cause). An entry counts only if the tests of its fix fail with the change. The catalogue measures the tools: every fault must be found by a tool without the tests of its fix. Rationale: so far the tools were measured on the faults they found; the faults that people found show what they lack. |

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

**R-14.6 (Rule coverage).** Refer to each rule `R-x.y` in at least one test header. Where applicable, include an accepted and a rejected case. In addition, list each rule that an implementation can name in an error message in the header of at least one rejected test (V-14.5). The test runner (R-14.8) compares rule definitions with the references in test headers, and the rules in the error messages in the source of `crescc` and `cresc` with the headers of the rejected tests; each gap fails the run, as does a rule in a message that no chapter defines. It excludes Chapters 1 and 14 because they concern the specification and test suite themselves. Section 5 explains the remaining rules that cannot be tested with a single program, Section 5.1 the error rules without a rejected test; they do not count as gaps. A test may also name sub-statements of the statement catalog in a header line `// Aussage: R-x.y/a, …` (V-14.7); every test obligation of a cataloged statement must be met by a test of that kind that names it (an accepted obligation also by a runtime test), and every statement a test names must exist. The test run checks both.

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
| `cres-grammar/tools/spec_check.py` | the specification itself (M55): every reference to a rule, statement, invariant, proposal, decision and line exists; each document and its German version have the same rules, proposals, statements, headings, table rows and code; every test a document names exists |
| `.github/scripts/check.py cli` and `native`, in them `system_check.py` | what no test program can show, because it happens outside of the program: a console of Windows with a foreign code page (R-13.21), a standard output that nobody reads any more (R-13.136), arguments, environment variables and a working directory that are not text (R-12.8, R-13.20, R-13.107), and processes after a program error (R-13.68) |
| `cres-compiler/combos.py` | the decision tables (V-14.8): every admissible combination of the dimensions as a program, verdict and output in `cresc`, `crescc`, `cresi` and natively against the reference model `fr-model/places` (`fr-model/places/test_model.py` checks the model against the hand-checked table and the invariants). With `--shared` (M63) the shared values (R-4.52, R-4.53, R-4.41): every kind of `T` (primitive type, `string`, enum without data, class, vector, fixed array, tuple with an object, copyable tuple, tuple with a shared part, tuple with a nullable element, function type, enum with data) at every position (variable, field, parameter, element, map value, captured by an `own` lambda, nullable, `weak`), written out as `shared X` and in generic code as `shared T`; per case `same`, the value through the second holder after a change through the first, and `lock()` before and after the last holder, in `cresc`, `cresi` and natively against an expectation from one bit per kind (identity or copy). With `--noop-shared` the decision tables once more for every case with a copyable type, declared as `shared T`: every verdict and every output is the one without `shared` (R-4.52). With `--loans` (23.12.2026) the loans of values that need not be a place (Chapter 5, 4.2): where the value comes from (name, field, element, choice, `??`, `?.`, `as`, result `ref T`, also nested), its type, what uses it (argument, receiver, lambda before or after it, comparison, `same`, function value, range, loop, chain, `switch`, since 24.12.2026 also an index behind it, read and written) and what is changed meanwhile at which place; verdict, rule and output everywhere against two questions: can the value come from the changed place, and does the use hold a loan for this type (before `[` only on a choice, R-8.4)? With `--returns` (23.12.2026) the borrows that a method returns (Chapter 5, 4.4): where the borrow begins (`this`, a field, an element, a result, a choice, behind `shared`, a parameter, a variable of the method, a temporary value), on which way it gets to `return` (place, call, `ref` variable, loop, decomposition, `case`, slice, chain, choice, copy), its type and `ref T` or `ref mut T`; verdict and rule against three questions: does it begin at `this` without passing a `shared` reference? Is it a borrow and not a copy? Is the place mutable for `return mut`? Every accepted case then reads or writes through the result everywhere. With `--inferred` (24.12.2026) the types that nobody writes down (R-4.40, R-4.45, R-4.51, R-10.4): which value (number, object, vector, tuple, `own` lambda, `T?`, `null`, a call without a result, also with `?.`, a slice, a choice between a slice and `null`, an ordinary lambda), what it stands in (alone, in a choice, as an element of a tuple or vector, also nested, as the result of an `own` lambda) and where the type is inferred (`var`, type argument, result of a lambda as an expression or a block, stages and terminal operations of a chain, loop); verdict and rule against two questions: does the value have a type at all without a context? And if it is a borrow, does it stand alone at a place that may hold it? With `--locks` (23.12.2026) the same uses with values from shared objects (Chapter 5, “Locks for paths through `shared` references”), which meanwhile a second holder changes or the called code itself (copy constructor, `equals`, `compareTo`, comparison function, function value), also in the index of an argument that starts at another object: the checkers accept every case, the runtime stops with `BorrowError` if it is the same object and the use lends a value of this type, otherwise the value from before the change counts. The cases `lw/…` ask the other way round what the index of a place may do itself (R-5.17/n): 22 uses of the place, ten operations in the index (`replace`, `take`, `++`, a `mut` argument, a call, reading) and eight holders of the object the operation goes to. One run per case in `cresc`, `cresi` and natively. With `--operands` (24.12.2026) the evaluation from left to right (R-8.2, R-8.4): a later operand changes the place at which an earlier one was read. What uses the value (argument of every kind of call, enum variant, tuple, array, arithmetic, comparison, text, index, bound of a range, target, `op=`, `replace`), its copyable type, where it comes from (variable, parameter, `ref mut`, loop, field, element, part of a tuple, also in a lambda or captured by one) and how the later operand changes the place (`++`, `replace`, `take`, `mut` argument, lambda, choice); the output everywhere against the model: the use sees the value from before the change, what is read afterwards the new one |
| `cres-compiler/mutate_checker.py` | the test suite itself (M55): targeted changes to the functions for places, write permission, ownership and flow analysis of both checkers; a change that no case of `combos.py` and no conformance test notices is a gap of the tests or is listed as equivalent with a reason |
| `cres-compiler/faults.py` | the tools themselves (M58, V-14.11): puts each fault of the catalogue into a copy, checks with `--check` that the tests of its fix fail, and with `--run` runs the tools without these tests, first the one named in the entry (`tool:`), then the cheapest (`combos.py`, the access checking of `cresi` per T-4.8, `fuzz_lang.py --profile alias`, `compare_c.py` under AddressSanitizer, `fuzz_lang.py`, `combos.py --locks` and `combos.py --operands`); only exit code 1 of a tool is a finding (0: none, 2: an error of the tool itself); a tool stopped at its time limit has no finding, and a fault that no tool found because a tool failed counts neither as found nor as not found; reports which tool found it after how much time |
| `cres-compiler/mutate_codegen.py` | the test suite for the code generation (M58): targeted changes to the functions of `CGen` and `VmLower` that decide what may be left out (holding a view or a path, counting, locking, determining a target again, the order of releases); a mutant is killed if the runtime tests (native, under AddressSanitizer or in `cresi` with access checking), `combos.py` or a fixed set of seeds of `fuzz_lang.py --profile alias` differ (exit code 1; a time limit or an error of the tool decides nothing); every stage must pass with the unchanged sources (the costly ones are checked when they first kill a mutant), and sources and tests are copied afresh for every run; equivalent mutants stand with a reason in the same list as for `mutate_checker.py` |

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
