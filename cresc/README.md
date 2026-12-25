# cresc — the Rust implementation of Cres

[Deutsch](README.de.md)

Rust workspace with the first implementation of Cres (parser, checking, interpreter) and the standard library in `std/`. Since M23, `cresc` has been the independent cross-check: the compiler [`crescc`](../cres-compiler/README.md) is the primary implementation and its interpreter `cresi` is the reference (R-12.3); every language and library feature is implemented in `cresc` as well, and the CI compares both. [Implementation plan](../Cres%20Implementation%20Plan.md)

## Contents

| Path | Purpose |
|---|---|
| `crates/cres-syntax/src/preprocess.rs` | conditional compilation (`#if` … `#endif`), like `cres-grammar/tools/preprocess.py` |
| `crates/cres-syntax/src/lexer.rs` | Lexer following the lexer rules of `Cres.g4` |
| `crates/cres-syntax/src/ast.rs` | Abstract syntax tree |
| `crates/cres-syntax/src/parser.rs` | Parser: recursive descent, precedence parser for expressions, backtracking where ANTLR decides with full lookahead |
| `crates/cres-syntax/src/lib.rs` | Entry point `cres_syntax::parse`, check of expression statements (R-8.12), unit tests for the precedence |
| `crates/cres-syntax/src/desugar.rs`, `interp.rs`, `unparen.rs`, `dump.rs` | Rewriting of the chains (R-13.109 ff.), format specifiers of the interpolation (R-13.115), grouping parentheses (R-8.6), text form of the syntax tree |
| `crates/cres-sema/src/` | Projects and registries (`project.rs`, `yaml.rs`, `registry.rs`, `netreg.rs`), declarations and class rules (`defs.rs`), types (`ty.rs`), bodies with flow analysis (`body.rs`), flow state, places and loans (`flow.rs`) |
| `crates/cres-sema/src/rt.rs` | Information from the checking for the execution (`Program::rt`) |
| `crates/cres-interp/src/` | Interpreter: values and ownership forms (`value.rs`), execution, release, exceptions, locks (`lib.rs`), threads (`sync.rs`, `world.rs`), C interop (`ffi.rs`), processes, network and TLS (`child.rs`, `net.rs`, `tls.rs`) |
| `std/cres/…` | Standard library as Cres source (Chapter 13), shared by `cresc` and `crescc`; built-in methods have the body `fail("eingebaut")` there, `cresc` executes them in `crates/cres-interp/src/stdlib.rs` |
| `crates/cresc/src/conftest.rs` | semantic run of the conformance tests, `cresc test` |
| `crates/cresc/src/main.rs` | Command line |
| `crates/cresc/src/syntaxtest.rs` | Syntax test run with the same cases as `cres-grammar/tools/run_tests.py` |
| [`test-report.txt`](test-report.txt) | Output of an earlier syntax test run (November 2026) |
| [`test-run.txt`](test-run.txt) | Output of an earlier semantic test run (November 2026) |

## Building and testing

Prerequisite: Rust (tested with 1.83). For calls into C libraries (Chapter 15) the interpreter uses the crates `libloading` and `libffi`; `libffi` is built from source and needs a C compiler. TLS uses SChannel on Windows and OpenSSL on Linux: `cres.tls` directly (`windows-sys`, `openssl`), registries over HTTPS through `native-tls`. On Linux the development files of OpenSSL must be installed for the build. `cresc` needs no other crates.

```
cargo build
cargo test
cargo run -- syntaxtest ..
```

`syntaxtest` reads from the project directory (`..`):

- `cres-grammar/tests/pos/*.cres` – must be accepted, some with several sets of symbols
- `cres-grammar/tests/neg/*.cres` – must be rejected
- `cres-grammar/tests/parse_probes/*.cres` – the first statement must be read as the given grammar rule
- `conformance/**` – must be syntactically valid; a rejected test may fail only in the line marked with `FEHLER`

Parse or check single files:

```
cargo run -- parse --symbols debug,linux FILE.cres
cargo run -- check PATH
```

Check the conformance tests semantically (compiled or rejected, warnings only in `WARNUNG` lines; `-v` shows every test):

```
cargo run -- test ..
```

Runtime tests are executed in both modes and in check mode (output, exit code, error output). Each runtime test runs in a fresh, empty working directory (V-14.3).

Before the tests of a chapter with a folder `native/`, the test run compiles every `native/*.c` into a shared library in `native/build/` (`cl /LD` on Windows, `cc -shared` otherwise); on Windows `test` therefore has to run in the MSVC environment (`vcvars64.bat`). Runtime tests of such projects run as a separate `cresc run` process, so that a crash in C does not end the test run. The interpreter loads every library named by `extern` declarations before `main` and resolves all symbols (R-15.12); in release mode, a missing library or symbol counts as a build error.

Threads (Chapter 16): every Cres thread is an operating system thread with an interpreter of its own (`cres-interp/src/sync.rs`). The interpreter's values are not thread-safe, so only the thread holding the lock of the shared state (`world.rs`) runs Cres code; the lock is handed over at waits and regularly at calls and loop iterations. Threads therefore do not run in parallel here, unlike in programs from `crescc`. Pools and bounded scopes keep their waiting tasks in the shared state; when a task ends, the next one runs on the same operating system thread. A test that uses `cres.sync` runs three times in each mode, and the invariant checks of `--check-invariants` apply only to programs without `cres.sync`.

Run a program; `PATH` is a source file or a project directory. `Console::readLine()` reads from standard input when it needs to, also from a pipe or a file. Arguments after the second `--` go to the program; without this `--`, only words that do not begin with `-`. `cresc --help` shows all commands, `cresc --version` the version. `check` writes warnings to standard output, `run` and `lock` to standard error (R-8.1).

```
cargo run -- run PATH -- one two
cargo run -- run --release FILE.cres
cargo run -- run --check-invariants FILE.cres   # check mode: invariants I-1, I-2, I-4 and I-5 from Chapter 5
cargo run -- tokens FILE.cres                   # tokens, one line per token (comparison with cres-compiler)
cargo run -- pre debug,linux FILE.cres          # conditional compilation applied
cargo run -- ast debug,linux FILE.cres          # syntax tree as text (cres-syntax/src/dump.rs)
cargo run -- project std PATH                   # loaded projects, files, messages (--release before std)
cargo run -- defs std PATH                      # declaration tables and messages of the declaration phase
cargo run -- diagnose std PATH                  # all messages of the checking with warnings and reasons
cargo run -- lock PROJECT                       # resolve dependencies from the registry, write cres.lock (--stdout: only print)
```

A message names the violated rule and, where it helps, the rules that give the reason:

```
n03_assignment_invalidates_narrowing.cres:26:8: Error [R-6.2, R-6.11] z has nullable type Node? and has not been checked here
```

## Equivalence with the grammar

The Python test run (`cres-grammar/tools/run_tests.py`) checks the same cases with the ANTLR parser generated from `Cres.g4`. In addition, the differential test compares both parsers on randomly mutated programs:

```
cd ..
py cres-grammar/tools/difftest.py 3000 2
```

As of 21.11.2026: 9,600 mutants with three seeds, no difference in acceptance or rejection; the first error line is the same in all rejected cases.

## Comparison with the FCres model

`fr-model/compare.py` translates FCres programs to Cres and checks whether `cresc` accepts or rejects them like the model (needs `target/debug/cresc`):

```
cd ../fr-model
py -X utf8 compare.py 5000
```

As of 21.11.2026: no deviation for all handwritten programs that can be translated and for 4466 of 5000 random programs that can be translated (`fr-model/comparison-report.txt`).
