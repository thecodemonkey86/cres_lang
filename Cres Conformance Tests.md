# Cres Conformance Tests (Chapter 14)

[Deutsch](Cres%20Conformance%20Tests.de.md)

This document is Chapter 14 of the language specification; the “Cres Specification Outline” lists all chapters. It defines how the conformance test suite is organized, how a test program states its expected result, when an implementation conforms and how the coverage of the rules is checked.

All decisions are final (see “Cres Design Decisions”, Sections 25 and 26), including the clarifications V-14.2 and V-14.3. Every normative rule has a number `R-14.n`.

## 0. Addition while closing the rule coverage (accepted on 21.11.2026)

| No. | Decision |
|---|---|
| V-14.1 | Runtime tests can set command-line arguments (`// Argumente: …`) and the standard input (`// Eingabe: "…"`) (R-14.5). |
| V-14.2 | (accepted on 21.11.2026, from milestone M3) An error message may name several rules: the violated rule and the rules that explain why it is violated. Example: `x.run()` after `x = null;` violates R-6.2, explained by R-6.11; the message names `[R-6.2, R-6.11]`. A rejected test is satisfied if one of the named rules is the expected one (R-14.7). Without this clarification the main rule would have to change with the cause, although the violation is the same. |
| V-14.3 | (accepted on 22.11.2026, from milestone M5) Every runtime test runs in a fresh, empty working directory for each mode. It may create, read and delete files and directories there; relative paths refer to it. Afterwards the directory is deleted. Outside of it a test writes nothing. This way `cres.io` (R-13.19, R-13.20) can be checked without prepared files, and tests do not disturb each other. |
| V-14.4 | (accepted on 3.12.2026) A runtime test can set with `// Höchstdauer: N s` how long a run per mode may take at most; if it takes longer, the test fails (R-14.5). This catches a program that prints what is expected but waits for something that ends immediately according to the specification, such as a process that the release kills (R-13.68). |
| V-14.5 | (accepted on 10.12.2026) Rule coverage is a check, not a report: a gap fails the test run. In addition, each rule that `crescc` or `cresc` can name in an error message needs a rejected test that lists it in its header (R-14.6). Reason: the bug reports of 8 to 10.12.2026 found many programs that the compilers wrongly accepted; a rule with an error message but no rejected test is the most common gap behind them. |
| V-14.6 | (accepted on 10.12.2026) Varied tests: a tool rewrites the test suite in another notation that the specification says changes nothing, starting with grouping parentheses around subexpressions (R-8.6). Each varied test must have the same verdict as the original (R-14.7). Parentheses that carry meaning are left out: around the callee of a call, around a chain with `?.` (R-6.16) and around a number literal after a minus (R-4.7). Reason: five findings of 10.12.2026 (and one of 8.12.2026) were parentheses that an implementation treated differently from the expression without them. |
| V-14.7 | (accepted on 16.12.2026, milestone M55) Statement catalog: next to the chapters, the statement catalog ([Cres Rule Catalog](Cres%20Rule%20Catalog.md)) splits a rule into sub-statements `R-x.y/a`, `R-x.y/b`, …, each with wording and test obligations (accepted, rejected, runtime, or none with a reason). The rule in the chapter stays normative and keeps its number; the catalog lays down nothing that is not in it. A test names the statements it checks in a header line `// Aussage: R-x.y/a, …` (R-14.6). Reason: the review of cedc0ce (15.12.2026) found three errors in R-4.49, a rule that was covered by R-14.6; the rule contains more than a dozen provisions, and which of them a test checked was recorded nowhere. |
| V-14.8 | (accepted on 16.12.2026, M55) Decision tables: for an area the catalog lays down dimensions and their values and the expected verdict of every combination (accepted, rejected with rule, output). Invalid combinations are excluded with a reason. A generator writes every combination as a program and compares the verdict of every implementation with that of a reference model written from the specification only (`cres-compiler/combos.py`, `fr-model/places`); selected cases become conformance tests. Reason: random programs only produce what their generator knows, and the implementations share their reading of the specification, so comparing them with each other does not find an error they share. |
| V-14.9 | (accepted on 16.12.2026, M55) Invariants: the catalog lists language-wide invariants `INV-n` with the checks that secure them; each has at least one automatic check, and a new language feature is checked against all of them. |
| V-14.10 | (accepted on 16.12.2026, M55) Counterexamples: an attempt to refute a rule with a small program ends in one of five classes: clearly allowed, clearly forbidden, not specified, contradictorily specified, specified but probably undesired. The last three go to the language designer as a question with a proposal before code is written; the answer is recorded in the catalog and, if it changes the language, in the design decisions. |
| V-14.11 | (accepted on 19.12.2026, M58) Catalogue of old faults: every fixed fault of the code generation (`CGen` for native code, `VmLower` for `cresi`) is recorded as a small change that puts it back into today's sources (`cres-compiler/faults/ID.fault`: the change, the commit of the fix, the runtime, the tests of the fix, what shows it, and one sentence on the cause). An entry counts only if the tests of its fix fail with the change. The catalogue measures the tools: every fault must be found by a tool without the tests of its fix. (Added on 25.12.2026) If no generated program can show the fault, the entry says why (`exempt:`); the tests of its fix must then still find it. Rationale: so far the tools were measured on the faults they found; the faults that people found show what they lack. |

## 1. Test suite layout

**R-14.1 (Location).** The test suite is in the directory `conformance/`, with one subdirectory `chNN_topic/` per chapter and up to three kinds of tests:

| Directory | Contents |
|---|---|
| `accepted/` | programs that must compile, with exactly the marked warnings if there are any |
| `rejected/` | programs that must be rejected with exactly one error of a certain rule in a certain line |
| `runtime/` | programs with `main` that are run and must give a specified output and a specified exit code |

A test is a single file `name.cres`. Tests that need several files or a project file (above all for Chapter 11) are a directory `name/` with `cres.yaml` (**project test**). Their header lines are then YAML comments (`# Regel: …`) at the beginning of this `cres.yaml`. A project test can contain further projects in subdirectories, for example libraries that it refers to with `path`; they belong to the same test.

`conformance/tls/` contains no tests but the certificates for the tests of `cres.tls`; `embed.py` writes them into the test programs, because a runtime test knows only its own working directory (V-14.3; added on 24.12.2026).

**R-14.2 (Names).** File names begin with `a` (accepted), `n` (rejected, “negative”) or `l` (runtime, German “Laufzeit”), followed by a number of at least two digits and a short description: `n05_return_in_finally.cres`. In every directory the whole name is unique; the same number may occur more than once (made precise on 24.12.2026). The extension `.cres` and the name `cres.yaml` are in lower case.

## 2. Header lines and marks

**R-14.3 (Accepted programs).** The first line is `// Konformitätstest Kapitel N – muss übersetzt werden.` Optionally, `// Regel: R-x.y, …` follows. If the program expects warnings, the header says so (`// Erwartet: genau eine Warnung, …`), and every line with a warning ends with `// WARNUNG`. An accepted program contains no `// FEHLER`. Accordingly, rejected programs begin with `… – muss abgelehnt werden.` and runtime tests with `… – Laufzeit.`; a short addition is allowed (`muss übersetzt werden und eine Warnung erzeugen.`). No tool evaluates this line: the directory determines the kind of a test (made precise on 24.12.2026).

The header of a test is the comment lines at the beginning of the file, up to the first line that is none. Each of the keys `Regel`, `Erwartet`, `Argumente`, `Eingabe` and `Höchstdauer` occurs in it at most once, `Erwartet` also once per mode (R-14.5). A test whose header or marks do not follow R-14.2 to R-14.5 fails; the test runners name the reason instead of running the test (added on 24.12.2026). If a runtime test lacks only the line `Regel`, `crescc test` and `cresc test` run it all the same: the tests of another project check its behavior and not the specification.

**R-14.4 (Rejected programs).** The header contains
- `// Regel: R-x.y …` – the first rule named is the one whose error is expected, the others explain the context; it also stands before a proposal `V-…`;
- `// Erwartet: genau ein Fehler, in der mit FEHLER markierten Zeile (Begründung).`

Exactly one line ends with `// FEHLER`, in YAML files of a project test with `# FEHLER`. Otherwise the program contains no error; without the marked line it would be correct or at most incomplete. The expected error may be a syntax error or an error of a directive (for example for `??=` or `#define`); then the line `Erwartet` contains the word `Syntaxfehler` (`… Zeile (Syntaxfehler: ??= gibt es nicht).`), and the first error reported is in the marked line. The marked line may contain several errors if the header says so (`// Erwartet: je ein Fehler an …`, for example in `n343_payload_binding_in_switch_over_int`); then every error reported is in this line, and one of them names the expected rule. A syntax error that is not announced and a second error without `je ein Fehler` make the test fail (made precise on 24.12.2026).

**R-14.5 (Runtime tests).** The header contains `// Regel: …` and one or two lines

```
// Erwartet: Ausgabe "…"; Exit-Code n; Fehlerausgabe enthält "…"
// Erwartet (debug): …
// Erwartet (release): …
```

For each mode a runtime test starts in a fresh, empty working directory, which it may write to and which is deleted afterwards (V-14.3).

Optionally, three further header lines state how the program is started (V-14.1):

```
// Argumente: eins zwei
// Eingabe: "a\nb\n"
// Höchstdauer: 10 s
```

A test may carry the header `// Seit: M21` (or another milestone): it documents the milestone that brought what the test needs. No tool skips such a test; since M23 every new feature is implemented in `crescc` and `cresc` alike, and both run all tests.

`Argumente` are words separated by spaces or tabs that `main` receives in `args`; `Eingabe` is the complete text of the standard input in quotes. If they are missing, there are no arguments and the input is empty. `Höchstdauer` is a whole number of seconds from 1 that a run may take at most per mode, measured from the start to the end of the program without compiling it (V-14.4); if it is missing, there is no limit.

Without a mode the expectation applies to both modes, otherwise there is a line for each. It consists of the parts `Ausgabe`, `Exit-Code` and `Fehlerausgabe enthält`, separated by `;` outside the quotes; `Fehler beim Bauen` alone means that the program cannot be built in this mode (R-15.12). `Ausgabe` is the complete text of the standard output; lines are separated by `\n`, the last line break is omitted. In the quoted texts of `Erwartet` and `Eingabe`, `\n`, `\r` and `\t` stand for line feed, carriage return and tab, `\"` and `\\` for `"` and `\`; there are no other sequences with `\` (made precise on 24.12.2026). `Fehlerausgabe enthält` only checks that the text occurs, because messages may otherwise differ between implementations. If `Ausgabe` is missing, the standard output is not checked. A runtime test that uses `cres.sync` runs three times in each mode (Chapter 16).

**R-14.6 (Rule coverage).** Every rule `R-x.y` of the chapters should be named in the header line of at least one test, where it makes sense in an accepted and in a rejected one. Every rule that an implementation can name in an error message is also named in the header of at least one rejected test (V-14.5). The test run (R-14.8) compares the rules defined in the chapter documents with those named in test headers, and the rules in the error messages in the source of `crescc` and `cresc` with the headers of the rejected tests; every gap is a failure, and so is a rule in a message that no chapter defines. The rules of Chapters 1 and 14 concern the specification and the test suite themselves and do not count. Rules that cannot be checked with a single test program are listed with a reason in Section 5, error rules without a rejected test in Section 5.1; they do not count as gaps. A test may also name sub-statements of the statement catalog in the header line `// Aussage: R-x.y/a, …` (V-14.7); every test obligation of a cataloged statement must be met by a test of that kind that names it (an accepted obligation also by a runtime test), and every statement that a test names must exist. The test run checks both.

## 3. Conformance

**R-14.7 (Conforming implementation).** An implementation conforms if it does what is expected for every test of the suite, in every mode in which it works:
- it compiles accepted programs, with exactly the marked warnings and no others;
- it rejects rejected programs with an error of the named rule in the marked line (the rule may stand next to the violated rule as an explanation, V-14.2);
- it runs runtime tests in debug and in release mode and gives output, exit code and error output as expected.

An implementation that offers only one mode conforms for that mode. The implementation names the rule number of an error in its message; the wording is free.

## 4. Tools and status

**R-14.8 (Test runs).** These tools check the test suite:

| Tool | Checks |
|---|---|
| `cres-grammar/tools/run_tests.py` | that all test programs are syntactically valid, including all files of a project test; that an expected syntax error is in the marked line; the marks and the headers of all tests (R-14.2 to R-14.5); the rule coverage (R-14.6) |
| `fr-model/run_tests.py`, `fr-model/fuzz.py` | the rules of Chapter 5 on the core language FCres, including execution and random tests |
| `fr-model/compare.py` | that `crescc` (with `--impl cresc` also `cresc`) accepts or rejects FCres programs, translated according to Section 7 of Chapter 5, as the model (handwritten and random programs) |
| `crescc test` | acceptance, rejection and warnings according to R-14.7. Runtime tests are built natively in both modes and run in fresh working directories. |
| `crescc test --interp` | the same; the runtime tests run in both modes in the bytecode runtime, the reference of R-12.3, including the check of the invariants. |
| `cresc test` (Rust implementation, the independent cross-check) | the same verdict per test as `crescc test`; runtime tests run in the interpreter of `cresc` in both modes. |
| `cres-grammar/tools/variants.py parens`, then `crescc test --interp` and `cresc test` on the copy | that each test keeps its verdict, output and exit code when grouping parentheses surround its subexpressions (R-8.6); the tool writes a copy of `conformance/` in which only the notation changes (V-14.6) |
| `cres-grammar/tools/spec_check.py` | the specification itself (M55): every reference to a rule, statement, invariant, proposal, decision and line exists; each document and its German version have the same rules, proposals, statements, headings, table rows and code, the same number of paragraphs per section and about the same number of sentences per paragraph (since 24.12.2026); every test a document names exists |
| `.github/scripts/check.py cli` and `native`, in them `system_check.py` | what no test program can show, because it happens outside of the program: a console of Windows with a foreign code page (R-13.21), a standard output that nobody reads any more (R-13.136), that cannot be written or that does not exist (R-13.21), arguments, environment variables and a working directory that are not text (R-12.8, R-13.20, R-13.107), processes after a program error (R-13.68), and four processes that create and remove the same directory at the same time, on Windows also a name that is still being deleted (R-13.20, R-13.96); the command lines of the three programs, exit codes per operating system (R-12.9), warnings when building and running (R-8.1) and the messages of the test runners about malformed tests (R-14.3) |
| `cres-compiler/combos.py` | the decision tables (V-14.8): every admissible combination of the dimensions as a program, verdict and output in `cresc`, `crescc`, `cresi` and natively against the reference model `fr-model/places` (`fr-model/places/test_model.py` checks the model against the hand-checked table and the invariants). With `--shared` (M63) the shared values (R-4.52, R-4.53, R-4.41): every kind of `T` (primitive type, `string`, enum without data, class, vector, fixed array, tuple with an object, copyable tuple, tuple with a shared part, tuple with a nullable element, function type, enum with data) at every position (variable, field, parameter, element, map value, captured by an `own` lambda, nullable, `weak`), written out as `shared X` and in generic code as `shared T`; per case `same`, the value through the second holder after a change through the first, and `lock()` before and after the last holder, in `cresc`, `cresi` and natively against an expectation from one bit per kind (identity or copy). With `--noop-shared` the decision tables once more for every case with a copyable type, declared as `shared T`: every verdict and every output is the one without `shared` (R-4.52). With `--loans` (23.12.2026) the loans of values that need not be a place (Chapter 5, 4.2): where the value comes from (name, field, element, choice, `??`, `?.`, `as`, result `ref T`, also nested), its type, what uses it (argument, receiver, lambda before or after it, comparison, `same`, function value, range, loop, chain, `switch`, since 24.12.2026 also an index behind it, read and written, since 26.12.2026 also the bounds of a range and the value of an assignment, of `op=` and of `replace` at that place) and what is changed meanwhile at which place; verdict, rule and output everywhere against two questions: can the value come from the changed place, and does the use hold a loan for this type (before `[` and as a target only on a choice, R-8.4)? With `--returns` (23.12.2026) the borrows that a method returns (Chapter 5, 4.4): where the borrow begins (`this`, a field, an element, a result, a choice, behind `shared`, a parameter, a variable of the method, a temporary value), on which way it gets to `return` (place, call, `ref` variable, loop, decomposition, `case`, slice, chain, choice, copy), its type and `ref T` or `ref mut T`; verdict and rule against four questions: does it begin at `this` without passing a `shared` reference? Is it a borrow and not a copy? Is the place mutable for `return mut`? Does it then have exactly the type of the result, including the `?`, where the caller can replace the value? Every accepted case then reads or writes through the result everywhere. With `--inferred` (24.12.2026) the types that nobody writes down (R-4.40, R-4.45, R-4.51, R-10.4): which value (number, object, vector, tuple, `own` lambda, `T?`, `null`, a call without a result, also with `?.`, a slice, a choice between a slice and `null`, an ordinary lambda), what it stands in (alone, in a choice, as an element of a tuple or vector, also nested, as the result of an `own` lambda) and where the type is inferred (`var`, type argument at a parameter with and without `own`, result of a lambda as an expression or a block, stages and terminal operations of a chain, loop), and function values for a parameter `own Func<…>` (R-10.16); verdict and rule against two questions: does the value have a type at all without a context? And if it is a borrow, does it stand alone at a place that may hold it? With `--locks` (23.12.2026) the same uses with values from shared objects (Chapter 5, “Locks for paths through `shared` references”), which meanwhile a second holder changes or the called code itself (copy constructor, `equals`, `compareTo`, comparison function, function value), also in the index of an argument that starts at another object: the checkers accept every case, the runtime stops with `BorrowError` if it is the same object and the use lends a value of this type, otherwise the value from before the change counts; if the value starts at a choice, the change also goes to the object the choice did not take (since 26.12.2026, M65). The cases `lw/…` ask the other way round what the index of a place and the value for it as a target may do themselves (R-5.17/n, R-8.4): 36 uses of the place, also as a target and with a choice or a result `ref T` at its start, ten operations (`replace`, `take`, `++`, a `mut` argument, a call, reading) and nine holders of the object the operation goes to. The cases `lm/…` give a finished value to a target that does not exist or whose object is locked (R-8.4, R-9.11): 13 targets, also in a tuple target and in `replace`, and 14 kinds of values; each is released exactly once, in the order of the model. One run per case in `cresc`, `cresi` and natively. With `--operands` (24.12.2026) the evaluation from left to right (R-8.2, R-8.4): a later operand changes the place at which an earlier one was read. What uses the value (argument of every kind of call, enum variant, tuple, array, arithmetic, comparison, text, index, bound of a range, target, `op=`, `replace`), its copyable type, where it comes from (variable, parameter, `ref mut`, loop, field, element, part of a tuple, also in a lambda or captured by one) and how the later operand changes the place (`++`, `replace`, `take`, `mut` argument, lambda, choice); the output everywhere against the model: the use sees the value from before the change, what is read afterwards the new one. With `--aborts` (24.12.2026) the finished values when a statement is aborted (R-9.11): two owned values wait to be handed over to a call, a literal, a `return` or a target, and a later part throws (or none, or only the called method). How they are used, what they are (new object, variable, result, reference, nullable, tuple, vector, function value), what fails and where the statement stands; every destructor writes to a log that is compared with the model |
| `cres-compiler/mutate_checker.py` | the test suite itself (M55): targeted changes to the functions for places, write permission, ownership and flow analysis of both checkers; a change that no case of `combos.py` and no conformance test notices is a gap of the tests or is listed as equivalent with a reason |
| `cres-compiler/faults.py` | the tools themselves (M58, V-14.11): puts each fault of the catalogue into a copy, checks with `--check` that the tests of its fix fail, and with `--run` runs the tools without these tests, first the one named in the entry (`tool:`), then the cheapest (`fuzz_lang.py --profile forms`, `combos.py`, the access checking of `cresi` per T-4.8, `fuzz_lang.py --profile alias`, `compare_c.py` under AddressSanitizer, `fuzz_lang.py` and the tables `--locks`, `--operands`, `--aborts` and `--shared` of `combos.py`; `threads` and `ffi` on request); only the programs whose C code the fault changes are built natively (`--same`, `unchanged.py`); an entry with `exempt:` is settled if the tests of its fix fail; only exit code 1 of a tool is a finding (0: none, 2: an error of the tool itself); a finding of `fuzz_lang.py` counts only if one of its programs shows nothing with today's `crescc`; a tool stopped at its time limit has no finding, and a fault that no tool found because a tool failed counts neither as found nor as not found; reports which tool found it after how much time |
| `cres-compiler/mutate_codegen.py` | the test suite for the code generation (M58): targeted changes to the functions of `CGen` and `VmLower` that decide what may be left out (holding a view or a path, counting, locking, what is kept until the place is determined, the order of releases); a mutant is killed if the runtime tests (native, under AddressSanitizer or in `cresi` with access checking), `combos.py` or a fixed set of seeds of `fuzz_lang.py --profile alias` differ (exit code 1; a time limit or an error of the tool decides nothing); every stage must pass with the unchanged sources (the costly ones are checked when they first kill a mutant), and sources and tests are copied afresh for every run; equivalent mutants stand with a reason in the same list as for `mutate_checker.py` |
| `cres-compiler/steps.py` | both code generators against the steps of an expression (M66): for every operation `front` determines once in which order its operands run and what has to be fixed, held, locked, converted and written back (`crescc steps` shows it); `CGen` and `VmLower` report what their code does, and every difference is a finding, even if the program still computes the right result. The inputs are all runtime tests, `bench/`, the programs of `combos.py`, the compiler, `cresi` and, with `--random`, random programs; `check` also checks the lists themselves against general rules and changes each of them once for this, and `list` compares the lists of a program that needs every distinction with the reviewed state in `sequences/expected.txt`. With the environment variable `CRES_STEPS`, the same comparison runs along in `crescc test`, `combos.py` and `fuzz_lang.py` (chapter Tools, T-9.2); `faults.py --steps` shows which faults of the catalogue it sees, `mutate_codegen.py --impl steps` which changes of the steps |

**Status.** The tools print the number of tests and the coverage per chapter in every run: `run_tests.py` names the rules with a test for each chapter, `crescc test` and `cresc test` name the number of tests. The table with the status of 21.11.2026 that stood here was therefore removed on 24.12.2026. Project tests count as one test. Every rule of Chapters 4 to 13, 15 and 16 is named in at least one test header or explained in Section 5.

## 5. Rules without a test of their own

These rules cannot be checked with a single test program (R-14.6). The test run reads the table and does not count them as gaps.

| Rule | Reason |
|---|---|
| R-8.11 | reference to Chapters 4, 6, 7 and 10; checked by their tests |
| R-8.28 | reference to Chapter 9; checked by its tests |
| R-11.31 | `publish` and `withdraw` are commands, not programs; checked by `.github/scripts/check.py registry` (chapter 11, section 8) |
| R-11.22 | outlook, not implemented in version 1; besides, an intermediate representation would not be observable (R-12.4) |
| R-11.33 | protocol of a registry on the network; checked by `.github/scripts/check.py registry-net` |
| R-11.34 | log of events; checked by `.github/scripts/check.py registry-net` (content, rebuilt by `serve`) |
| R-11.35 | the compiler's cache; checked by `.github/scripts/check.py registry-net` |
| R-11.36 | checks of the log; checked by `.github/scripts/check.py registry-net` (rewritten log, changed file) |
| R-11.37 | compiling offline; checked by `.github/scripts/check.py registry-net` |
| R-11.38 | `crescc registry serve` is a command, not a program; checked by `.github/scripts/check.py registry-net` |
| R-12.1 | definition of terms |
| R-12.2 | covered by R-14.7: every test applies to both modes |
| R-12.3 | concerns the development of the implementation, not a program |
| R-12.12 | summary of Chapter 16; covered by its tests |
| R-13.2 | concerns the versioning of the library, not a program |
| R-15.16 | Boundary of the guarantees for C code; covered by comparing both modes in all runtime tests of chapter 15 |
| R-15.17 | covered by R-14.7: each runtime test of chapter 15 applies to both modes |
| R-16.21 | repeats R-12.10 for every thread; a stack overflow is not tested (R-12.10) |

### 5.1 Error rules without a rejected test

`crescc` or `cresc` name these rules in an error message, but no rejected test can trigger them (R-14.6, V-14.5).

| Rule | Reason |
|---|---|
| R-11.1 | reported when a source file cannot be read; the test suite only contains valid UTF-8 because its tools read every file as UTF-8 |
| R-15.12 | a missing C library is an error when building in release mode, not when checking; covered by the runtime tests of chapter 15 |
