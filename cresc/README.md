# cresc — the Rust reference implementation

[Deutsch](README.de.md)

The `cresc` workspace contains the Cres parser, semantic checker, interpreter, and standard library. Milestones M1–M5 covered syntax, names and types, flow analysis checked against FCres, the interpreter and its invariant checks, and the standard library with runtime type arguments. [Implementation plan](../Cres%20Implementation%20Plan.md)

## Contents

| Path | Purpose |
|---|---|
| `crates/cres-syntax/src/preprocess.rs` | conditional compilation (`#if` ... `#endif`), such as `cres-grammar/tools/preprocess.py` |
| `crates/cres-syntax/src/lexer.rs` | Lexer under the Lexer Rules of `Cres.g4` |
| `crates/cres-syntax/src/ast.rs` | Abstract syntax tree |
| `crates/cres-syntax/src/parser.rs` | Recursive descent, expression precedence, and backtracking where ANTLR uses lookahead |
| `crates/cres-syntax/src/lib.rs` | Parser entry point `cres_syntax::parse`, expression statement checks (R-8.12), and precedence tests |
| `crates/cres-sema/src/` | Project loading (`project.rs`, `yaml.rs`), declarations and class rules (`defs.rs`), types (`ty.rs`), body checking (`body.rs`), and flow state, places, and loans (`flow.rs`) |
| `crates/cres-sema/src/rt.rs` | Semantic checker data consumed by the interpreter through `Program::rt` |
| `crates/cres-interp/src/` | Debug interpreters: Values and ownership modes (`value.rs`), execution, release, exceptions, locks (`lib.rs`) |
| `std/cres/…` | Standard library as Cres source text (chapter 13); built-in parts execute the methods with `fail("eingebaut")` in the interpreter (`crates/cres-interp/src/stdlib.rs`), `cres.random`, `cres.collections.Vectors`, `cres.collections.Deque`, `cres.text.Text` and the rounding part of `cres.math` are pure Cres source text |
| `crates/cresc/src/conftest.rs` | Semantic Conformance test run `cresc test` |
| `crates/cresc/src/main.rs` | Command line |
| `crates/cresc/src/syntaxtest.rs` | Syntax test run with the same cases as `cres-grammar/tools/run_tests.py` |
| [Syntax test report](test-report.txt) · [Deutsch](test-report.de.txt) | Historical syntax test output |
| [Conformance test report](test-run.txt) · [Deutsch](test-run.de.txt) | Historical semantic test output |

## Building and testing

Prerequisite: Rust (tested with 1.83). The interpreter uses the crates `libloading` and `libffi` for calls into C libraries (chapter 15); `libffi` is built from source and needs a C compiler.

```
cargo build
cargo test
cargo run -- syntaxtest ..
```

`syntaxtest` reads from the project directory (`..`):

- `cres-grammar/tests/pos/*.cres` – must be accepted, partly with several sets of symbols
- `cres-grammar/tests/neg/*.cres` – Must be rejected
- `cres-grammar/tests/parse_probes/*.cres` – the first statement must be read as the specified grammar rule
- `conformance/**` – must be syntactically valid; a rejected test must fail only in the line marked with `FEHLER`

Parse or check individual files:

```
cargo run -- parse --symbols debug,linux FILE.cres
cargo run -- check PATH
```

Run the conformance suite. `-v` prints the result of each test.

```
cargo run -- test ..
```

Runtime tests are executed in both modes and in the test mode (output, exit code, error output). Each runtime test runs in a fresh, empty working directory (V-14.3).

Before the tests of a chapter with a folder `native/`, the test run compiles every `native/*.c` into a shared library in `native/build/` (`cl /LD` under Windows, `cc -shared` otherwise); under Windows `test` therefore has to run in the MSVC environment (`vcvars64.bat`). Runtime tests of such projects run as a separate `cresc run` process, so that a crash in C does not end the test run. The interpreter loads every library named by `extern` declarations before `main` and resolves all symbols (R-15.12); in release mode, a missing library or symbol counts as a build error.

Threads (chapter 16): every Cres thread is an operating system thread with an interpreter of its own (`cres-interp/src/sync.rs`). The interpreter's values are not thread-safe, so only the thread holding the lock of the shared state (`world.rs`) runs Cres code; the lock is handed over at waits and regularly at calls and loop iterations. Threads therefore do not run in parallel here, unlike in programs from `crescc`. Pools and bounded scopes keep their waiting tasks in the shared state; when a task ends, the next one runs on the same operating system thread. A test that uses `cres.sync` runs three times in each mode, and the invariant checks of `--check-invariants` apply only to programs without `cres.sync`.

Use a source file or project directory for `PATH`. In a `run` command, arguments after the second `--` go to the Cres program. `Console::readLine()` reads from standard input, including from a pipe or redirected file.

```
cargo run -- run PATH -- one two
cargo run -- run --release FILE.cres
cargo run -- run --check-invariants FILE.cres   # Check invariants I-1, I-2, I-4, and I-5 from Chapter 5
cargo run -- tokens FILE.cres                   # One token per line for comparison against cres-compiler
cargo run -- pre debug,linux FILE.cres         # Apply conditional compilation
cargo run -- ast debug,linux FILE.cres         # Print the syntax tree
cargo run -- project std PATH                 # List projects, files, and diagnostics. Place --release before std.
cargo run -- defs std PATH                    # Print declaration tables and declaration diagnostics
cargo run -- diagnose std PATH                # Print all diagnostics, including warnings and rule references
cargo run -- lock PROJECT                     # Resolve registry dependencies and write cres.lock (--stdout: print only)
```

A message identifies the violated rule and, where it helps, the rules that justify the violation:

```
n03_assignment_invalidates_narrowing.cres:26:8: Error [R-6.2, R-6.11] z has nullable type Node? and has not been checked here
```

## Equivalence with grammar

The Python test run (`cres-grammar/tools/run_tests.py`) checks the same cases with the ANTLR parser generated from `Cres.g4`, and the differential test compares both parsers on randomly mutated programs:

```
cd ..
py cres-grammar/tools/difftest.py 3000 2
```

Status 21.11.2026: 9 600 mutants with three seeds, no difference in acceptance or rejection, the first line of error matches in all rejected cases.

## Comparison with the FCres model

`fr-model/compare.py` translates FCres programs into Cres and checks whether `cresc` accepts or rejects them in the same way as the model (needs `target/debug/cresc`):

```
cd ../fr-model
py -X utf8 compare.py 5000
```

Status 21.11.2026: no deviation for all translatable handwritten programs and 4466 translatable from 5000 random programs (`fr-model/comparison-report.txt`).
