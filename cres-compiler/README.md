# cres-compiler — the self-hosting Cres compiler

[Deutsch](README.de.md)

Milestone M6 developed the compiler in Cres and compared it against the Rust implementation until it could compile itself. [Implementation plan](../Cres%20Implementation%20Plan.md)

As of 22 November 2026, the compiler covered lexical analysis, preprocessing, parsing, project loading, declarations, and body checking with flow analysis. It also offered a C code generator through the `c` command.

## Contents

| Path | Purpose |
|---|---|
| `cres.yaml` | Manifest for the `crescc` executable |
| `src/compiler/lexer/` | Token species, tokens and lexer equivalent to `cresc/crates/cres-syntax/src/lexer.rs` |
| `src/compiler/pre/` | conditional compilation (R-11.23 to R-11.25), equivalent to `preprocess.rs` |
| `src/compiler/syntax/Node.cres` | Node of the syntax tree (kind, text, position, children) and its text form |
| `src/compiler/syntax/Parser.cres` | Parser (recursive descent, precedence parser, reset via an exception), equivalent to `parser.rs`, with the checking of the expression statements (R-8.12) |
| `src/compiler/syntax/Source.cres` | read a source file (preprocessor, lexer, parser, R-8.12); the first error is as `SyntaxError` |
| `src/compiler/project/Yaml.cres` | the YAML part of R-11.13 equivalent to `yaml.rs` |
| `src/compiler/project/Project.cres` | Projects, source folders, local dependencies, standard library (R-11.13, R-11.15 to R-11.17), equivalent to `project.rs` |
| `src/compiler/sema/Ty.cres` | Immutable semantic types represented as `shared Ty`, equivalent to `ty.rs` |
| `src/compiler/sema/Defs.cres` | Declaration tables: types, fields, methods, constructors, variants |
| `src/compiler/sema/Program.cres` | Declaration phase: collect types, resolve names, member tables, constraints, file and class level rules; equivalent to `Program::build` in `defs.rs` |
| `src/compiler/sema/Flow.cres` | Flow state for type narrowing, initialization, moves, places, and loans, equivalent to `flow.rs` |
| `src/compiler/sema/Checker.cres` | Checks statements, expressions, calls, lambdas, and built-ins. Tracks flow and records execution data. Corresponds to `body.rs`. |
| `src/compiler/sema/Rt.cres` | Execution data per node (such as `rt.rs`): types, target types, moves, call targets, lambda captures, base constructors, declaration types |
| `src/compiler/gen/CGen.cres` | C generator that follows the evaluation steps of the `cres-interp` interpreter |
| `runtime/cres_rt.h`, `runtime/cres_rt.c` | Runtime for the generated code (C17, MSVC and gcc): values with ownership mode such as `value.rs`, release, exceptions and program errors, numbers of both modes, strings, vectors, built-in parts of the standard library |
| `src/compiler/tools/` | `crescc fmt` (`Formatter.cres`) and the language server `crescc lsp` (`LanguageServer.cres`), see [Cres Tools](../Cres%20Tools.md) |
| `src/main.cres` | Commands `tokens`, `pre`, `ast`, `project`, `defs`, `diagnose`, `c`, `build`, `run`, `test`, `fmt`, `lsp` and the registry commands |
| `compare.py` | Comparison with `cresc` |
| `compare_c.py`, `tests_c/` | Comparison of translated programs with `cresc run` |

The syntax tree uses a uniform node structure. The Rust implementation builds the corresponding text representation in `cresc/crates/cres-syntax/src/dump.rs`. Each line gives a node's kind, text, and position.

## Run the inspection commands

```
cd ../cresc
cargo run -- run ../cres-compiler -- tokens FILE.cres
cargo run -- run ../cres-compiler -- pre debug,linux FILE.cres
cargo run -- run ../cres-compiler -- ast debug,linux FILE.cres
cargo run -- run ../cres-compiler -- project [--release] STD PATH
cargo run -- run ../cres-compiler -- defs STD PATH
cargo run -- run ../cres-compiler -- diagnose [--timings] STD PATH
cargo run -- run ../cres-compiler -- c [--release] STD PATH OUTPUT.c
cargo run -- tokens FILE.cres          # The same output from cresc
cargo run -- pre debug,linux FILE.cres
cargo run -- ast debug,linux FILE.cres
cargo run -- project [--release] std PFAD
cargo run -- defs std PFAD
cargo run -- diagnose std PFAD
```

## Comparison

`crescc diagnose --timings STD PATH` outputs the duration of project loading, declaration checking and body checking in three lines on the error output; the values are whole milliseconds; sorting and output of the diagnoses are outside the measurement. Without `--timings` only the regular diagnoses appear.

`crescc project --help` and `crescc tokens --help` show the respective help on the standard output (exit code 0); in the case of missing or excess arguments and unknown options, message and call appear on the error output (exit code 2). With `crescc tokens -- -beispiel.cres` file names with leading minus can also be transferred.

`project` displays main and source files relative to the directory of their respective project. File positions in messages from `project`, `defs` and `diagnose` refer to the input project, for individual files to their directory. For files outside this base, the absolute path appears.

```
py -X utf8 compare.py                # Run all stages. -v prints each case; tokens|pre|ast|project|lock|defs|diagnose selects stages; --fr N adds N random FCres programs.
```

Entries are all `.cres` files of the project (conformance tests, grammar tests including negative tests and readings, standard library, `cres-compiler` itself) and border cases per part; `pre` and `ast` run with the sets of symbols `debug,linux` and `release,windows`. `project` loads all project directories and individual files of the conformance tests, `cres-compiler` itself and 39 border cases for `cres.yaml` in debug and release mode; the output lists projects, files with declared and expected package and type names as well as the messages. `defs` runs on the same inputs, the grammar tests and 17 limit cases for declaration rules; the output lists all types with their members and signatures and the declaration phase messages. `diagnose` compares all messages of the entire check via the same inputs without `cres-compiler` itself (too slowly in the interpreter) and via the FCres programs translated to Cres.

As of 22 November 2026, the compiler covered lexical analysis, preprocessing, parsing, project loading, declarations, and body checking with flow analysis. It also offered a C code generator through the `c` command.

| Command | Matches | Mismatches | Control run |
|---|---|---|---|
| `tokens` | 521 | 0 | without `??` in the punctuation list: 18 deviations |
| `pre` | 1056 | 0 | – |
| `ast` (tree or first error with position) | 1036 | 0 | `+`/`-` stronger than `*`: 10 deviations |
| `project` | 592 | 0 | `name:app` Accepted without spaces: 1 deviation |
| `defs` | 501 | 0 | `protected` with rank of `public`: 1 deviation |
| `diagnose` | 782 | 0 | R-6.9 instead of R-6.8 after `if`: 1 deviation |

When building the parser, an error in the interpreter was noticed and fixed: A `own` argument that came via `??`, `?:` or brackets was borrowed instead of moved (new runtime test `ch05_ownership/runtime/l02_own_argument_expression.cres`).

## C code generator

`crescc c [--release] STD PATH OUTPUT.c` checks the program including the standard library and generates a C file; it is translated together with `runtime/cres_rt.c`:

```
cl /std:c17 /O2 /I runtime OUTPUT.c runtime/cres_rt.c /link /STACK:16777216
gcc -std=c17 -O2 -I runtime OUTPUT.c runtime/cres_rt.c -lm -ldl
```

The code generator follows the debug interpreter of `cresc`, the reference to R-12.3: each expression becomes C-code that performs the same steps in the same order (`eval`, `eval_store`, `transfer`, `temp`, `convert`, `args`). A value (`rv`) bears its kind in the interpreter as `Value` and the ownership mode in objects at the reference; release, destructors (V-7), locks (V-1), unwinding with `finally`, program errors, stacktrace and exit codes (R-12.9) behave as there. Errors run as status through the invocations; each statement and scope has a cleanup mark. Generics are not duplicated; type arguments stand on the object as in the interpreter (R-7.26). The mode (debug or release) is selected when generating.

The information which the interpreter reads from `Program::rt` is collected `Checker.cres` in the same places as `body.rs` (`Rt.cres`); the nodes of the syntax tree are numbered for this (`Node.id`).

Comparison: `py -X utf8 compare_c.py [--fr N] [--only-fr] [--gcc] [--exe CRESCC] [--cflags "…"] [PATTERN]` creates, translates (MSVC; with `--gcc` gcc) and starts each runtime test of the conformance tests and each program in `tests_c/` in both modes in a fresh working directory and compares output, error output and exit code with `cresc run`; with `--fr N` also the FCres programs translated to Cres. `--only-fr` limits the comparison to FCres programs.

Unicode tables (`runtime/cres_unicode.h`, `cres_unicode_ign.h`) are created with `runtime/gen_unicode.rs` from the standard library of Rust and with `gen_unicode_ignorable.py`; thus `char` and strings behave as in the interpreter. Texts of operating system errors in `IOException` come from the C library (not specified after V-13.12). Paths and command line arguments are UTF-8; under Windows, file accesses go through the `wchar_t` versions.

With `--exe` a translated `crescc` generates the C code instead of the interpreter; `--cflags "-DCRES_NATCHECK"` translates so that each native read access of the generator (M7) checks the nature of the value.

Native base values (M7): Pure expressions above `i8`–`i64`, `char` and `bool` without invocations are evaluated directly by the generator in C as `int64_t`; the rapid case is in `cres_rt.h` (`rn_…`), all other cases go through the rv paths as in the interpreter. Local variables and parameters of these types are C variables (C)`int64_t x…`, except when it controls a lambda; or `take`/`replace` It needs a tuple assignment as a place. Small blocks manage the runtime themselves (free lists per size class), `xmalloc`/`xfree`).

Runtime environment variables: `CRES_NOFREE=1` does not release memory (to limit sharing errors); `CRES_PROFILE=FILE` writes the command counter and up to seven callers as addresses relative to the module each millisecond, one sample per row (Windows; resolve with the linker’s map file, `/MAP`); `CRES_MAINTHREAD=1` runs without its own thread with a large stack.

Speed (26.11.2026, translated `crescc.exe`, MSVC `/O2`): `diagnose cres-compiler` 0,40 s, self-compilation 0,62 s (25.11.2026: 1,4 s and 1,7 s; 22.11.2026: 9,2 s and 10,4 s); `cresc diagnose` (release) 0,47 s. The individual steps are set out in the implementation plan, Section 6.

## Build, run, and test native programs (M8)

`crescc` builds native programs themselves; Rust is not needed for this:

```
crescc build [--release] [-o OUTPUT] PATH      # Check, generate C, and invoke the C compiler
crescc run [--release] PATH [-- ARGS…]          # Build in a temporary directory and run
crescc test [-v] [--check-only] [ROOT]           # Run the conformance suite
```

The parts are in `src/compiler/driver/`: `Toolchain.cres` search the root (the directory with `cresc/std` and `cres-compiler/runtime`: `CRES_HOME`, otherwise up from the current `crescc` directory) and call the C compiler (`CRES_CC`, otherwise `cl` under Windows and `cc` otherwise; for `cl` apply the switches of MSVC, otherwise those of gcc and clang). `build` without `-o` places the program in the current directory, named after the file or the project directory. `--release` selects the Cres semantics of the release mode and translates the C with `/O2` or `-O2` otherwise with `/O1` or `-O1`. `run` the program starts with `Process::call`; it inherits the console, and its exit code becomes that of `crescc`.

`ConformanceTest.cres` follows `cresc/crates/cresc/src/conftest.rs`: Accept or reject the compiler checks in the same process (debug mode), with the same rules for error lines, expected rule and warnings. Runtime tests are generated in both modes, bound to the runtime once translated and executed in a fresh, empty working directory (V-14.3); output, exit code and error output are compared. The output has the same form as that of `cresc test`. A whole run takes a good 80 s under Windows (MSVC), a good 2 minutes under Linux (gcc, WSL).

The standard library gained `cres.process` (`Process::run`, `Process::call`), `Env::executablePath`, and `Dir::removeAll` to support this workflow (R-13.43 through R-13.45).

## Dependencies from a registry (M9)

Dependencies with `version` come from a registry in the file system (chapter 11, section 5a): `REGISTRY/owner.name/VERSION/` is a library project, and `VERSION.withdrawn` next to it marks it as withdrawn. The program's `cres.yaml` names the registry with `registry`; otherwise `CRES_REGISTRY` applies.

```
crescc lock [--stdout] PROJECT                  # select and write cres.lock (like cresc lock)
crescc publish [--registry DIR] PROJECT         # check the library and its version, copy it into the registry
crescc withdraw [--registry DIR] NAME VERSION   # mark a version as withdrawn
```

The parts: `src/compiler/project/Registry.cres` (versions, checksums, form of `cres.lock`; counterpart `cresc/crates/cres-sema/src/registry.rs`) and `Workspace.resolve` in `Project.cres` (Minimal Version Selection, checking against `cres.lock`, loading the selected versions; counterpart `project.rs`). The checksums are computed by `cres.hash.Sha256` from the standard library (R-13.46), written in Cres. `publish` compares the exported interface with the previous version in the form of `defs` (exported types, their `public` and `protected` parts, without positions); removed or changed lines require a new major version, new lines a new minor version.

`compare.py` checks resolution in the stages `project` (projects with versions, selected libraries with checksums, diagnostics; plus 38 edge cases for the registry and `cres.lock`) and `lock` (text of `lock --stdout`). `.github/scripts/check.py registry` runs `publish`, `withdraw` and `lock` once end to end.

## C interop (M10)

`extern("lib") class` and `extern("lib") handle` (chapter 15) are checked in `Program.cres` and `Checker.cres` like in `cresc` (`defs.rs`, `body.rs`); the project entries `native`, `nativePaths` and `allowNative` are in `Project.cres`, the line `native: true` of `cres.lock` in `Registry.cres`.

`CGen.cres` generates one wrapper per `extern` method. It converts the arguments (strings as UTF-8 with a terminating NUL, `byte[]` as pointer and length, handles as their C pointer), flushes the program's output (R-15.11), calls the C function and converts the result back. A handle object carries its pointer; its destructor calls the release function once.

- Debug mode: the program looks up every function through a pointer that `rt_native_load` fills before `main` from the libraries (search: `nativePaths` of the declaring project, then of the program, then the system). A missing library or symbol ends the program with `NativeError` and exit code 2.
- Release mode: the C file declares a prototype per symbol and keeps all of them in the table `cres_native_symbols`, so the linker reports a missing symbol even if the program never calls it (R-15.12). `build` links the libraries: MSVC with `/LIBPATH` and `NAME.lib`, gcc and clang with `-L`, `-l` and `-Wl,-rpath`. Under Windows, the DLL is copied next to the program.

Outside Windows the runtime uses `dlopen`, so every program links `-ldl`. C functions must not use names starting with `rt_` or `cres_`, which belong to the runtime. `crescc test` compiles the test library `conformance/ch15_c_interop/native/crestest.c` like `cresc test` does (`Toolchain.sharedLib`).

## Threads (M11, M12)

`cres.sync` (chapter 16) is checked in `Program.cres` (`transferable`, the constraint `Transferable`) and `Checker.cres` (`syncBody`, `syncRole`, `syncCaptures`) like in `cresc`. The methods of `Thread`, `Task`, `Scope`, `ThreadPool`, `Channel`, `Sender` and `Receiver` are built into the runtime (`native_sync` in `cres_rt.c`).

Programs run their threads in parallel on operating system threads (Win32 threads or pthreads). An operating system thread whose Cres thread has ended stays and runs the next one (R-16.23): first a waiting task of its pool or bounded scope, otherwise one that `sync_start` hands to an idle thread (`sync_ready`). 40,000 short threads take 0.28 s instead of 4.9 s before M12.

- Thread-local: current exception, program error, frames, temporaries and the free lists of the allocator. A block may be freed in another thread. Before each Cres thread, `sync_reset_tls` resets the thread-local state; the free lists stay with the operating system thread.
- Shared values are immutable and counted: strings, tuples, enum values with data, function values. Their counters are atomic as soon as a second thread exists (`rt_mt`), plain before, so programs without threads pay only for the thread-local state.
- Threads (in a hash table by number), groups (scopes and pools) and channels are in one registry with one lock and one condition. `join`, `send`, `receive`, the end of a scope, `ThreadPool.wait` and the release of a handle or pool wait there; a detected deadlock is a `ThreadError` (R-16.19). A waiting task of a full group does not count as running, so a deadlock through the queue is detected too (R-16.29).
- A program error records itself as the first one and sets `rt_cancel`. `rt_enter` (every call) and every loop iteration are cancellation points; a cancelled thread unwinds like after a program error of its own (R-16.6). `main` waits for all threads before it ends.

C functions called from several threads must be thread-safe themselves (R-15.16).

## Standard library phase B (M13)

`cres.time`, `cres.regex`, `cres.encoding` and the views in `cres.iter` (Standard Library, sections 20 to 23) are Cres source in `cresc/std/cres/`, checked and translated like any other code. Built in are only the clocks and the offset of the local time zone (`cres.time.Clock`: `mono_nanos`, `sys_nanos`, `local_offset` in `cres_rt.c`; the offset is computed from the fields of `localtime`, without `tm_gmtoff`) and the modification time of a file (`File.modifiedNanos`, under Windows from `GetFileAttributesExW`). `cresc` does the same in `stdlib.rs` (`mod clock`).

`cres.regex` compiles a pattern into a program of at most 100,000 instructions (`Program.emit`); a Pike VM (`Program.run`) runs it over the scalar values of the text and keeps its threads in priority order, which gives leftmost-first results without backtracking.
`crescc c` translates only the files of the standard library whose names occur in the program or in files already translated (`CGen.markLive`); `cres.core` is always included. The running time of `cres.regex` grows linearly with the text: `(a*)*b` on 80,000 `a` takes 89 ms in release mode, half as long on 40,000.

## Timeouts, selection and processes (M14)

`tryReceive`, `receiveWithin`, `isClosed`, `waitWithin` on `Thread`, `Task` and `ThreadPool`, `Thread::sleep(Duration)` and `Select` are built into `native_sync` (`native_sync_more` in `cres_rt.c`). A wait with a timeout waits on the condition of the registry with a time limit and does not count as waiting for the deadlock check (V-16.19); `Select.wait()` without a time limit does. `Select` keeps the numbers of its channels and starts each search after the receiver it reported last (V-16.21).

`Process::start`, `Child`, `ProcessWriter` and `ProcessReader` are in `native_child`: three pipes (`CreatePipe` with non-inheritable ends of the caller on Windows, `pipe` with `FD_CLOEXEC` and `fork` on POSIX), started under a lock that `Process.run` takes too, so that no child inherits the pipe ends of another one. `SIGPIPE` is ignored, so writing to a closed pipe returns `false`. The first `wait` closes the ends nobody took and reads the untaken outputs in a thread of their own until they end (R-13.64); `waitWithin` polls. `readChunk` keeps an incomplete UTF-8 character for the next piece; `readLine` and `readAll` are Cres source. `kill` uses `TerminateProcess` with exit code 137 or `SIGKILL`. Releasing a `Child` waits for its end and terminates it after a program error (R-13.68).

## Networking (M15)

`cres.net` is Cres source over the built-in class `Sockets` (`native_net` in `cres_rt.c`): sockets, name resolution with `getaddrinfo`, and reading and writing bytes with a deadline; addresses, ports and timeouts are Cres source. Winsock 2 is started on first use (`ws2_32` is linked on Windows: `#pragma comment` for MSVC, `-lws2_32` for gcc), POSIX uses BSD sockets. Every wait polls (`poll`, `WSAPoll`; `select` for connecting on Windows) in steps of at most 20 ms and is then a cancellation point; a waiting thread counts as external for the deadlock check (R-13.79). Sockets are created under the lock that `Process.start` takes and are not inherited by child processes. A connection keeps one buffer for its reading end, so lines and bytes can be read alternately; `send` uses `MSG_NOSIGNAL`, a reset connection counts as its end. The built-in functions create the objects themselves (`rt_std_new`), because Cres has no package visibility for constructors.

## Developer tools (M20)

`crescc fmt` formats on the tokens of `Lexer.lexRaw`, which keeps comments and preprocessor lines; it changes only whitespace and compares the tokens before and after. `crescc lsp` checks the whole project again after each change, with the texts from the editor (`Workspace.loadEdited`); `Program.buildWith(ws, true)` records for each name node the declaration it refers to (file, position, text for hover). `crescc build -g` makes `CGen` put a `#line` before each statement and compiles with `/Od /Zi` or `-O0 -g`. The rules are in [Cres Tools](../Cres%20Tools.md); `python .github/scripts/check.py fmt`, `lsp` and `debug` check them.

## Bootstrap without Rust

`bootstrap/crescc.c` is the C code of the compiler itself, generated with `crescc c --release cresc/std cres-compiler bootstrap/crescc.c` (start point, checked in without line conversion).

```
sh cres-compiler/bootstrap/bootstrap.sh [--check-seed]       # GCC or Clang ($CC, defaults to cc)
cres-compiler\bootstrap\bootstrap.cmd [--check-seed]          # MSVC (looked up with vswhere as needed)
```

Stage 0 compiles the seed and uses it to generate the compiler from source (`gen1.c`). Stage 1 compiles `gen1.c` and generates the compiler again (`gen2.c`). The build reaches a fixed point when the two C files match byte for byte. The CI option `--check-seed` also checks that the checked-in seed matches. After changing the compiler or standard library, refresh the seed from the repository root.

```
cres-compiler/build/crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c
```

The result is `cres-compiler/build/crescc` (`crescc.exe`); the directory `build/` is not checked in; the starting point is the same on all platforms: on Windows (MSVC) and Linux (gcc), the compiler generates the same C code from the same source code.
