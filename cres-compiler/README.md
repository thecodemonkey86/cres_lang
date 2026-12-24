# cres-compiler — the self-hosting Cres compiler

[Deutsch](README.de.md)

Milestone M6 developed the compiler in Cres and compared it against the Rust implementation until it could compile itself. [Implementation plan](../Cres%20Implementation%20Plan.md)

As of 22 November 2026, the compiler covered lexical analysis, preprocessing, parsing, project loading, declarations, and body checking with flow analysis. It also offered a C code generator through the `c` command.

## Contents

| Path | Purpose |
|---|---|
| `cres.yaml` | Manifest for the `crescc` executable: code generation, building, tools; depends locally on `front` |
| `front/cres.yaml` | Library `compiler` (M32): lexer, conditional compilation, parser, projects and checking, shared by `crescc` and `cresi` |
| `interp/cres.yaml`, `interp/src/main.cres` | Manifest and commands (`run`, `dap`) of the `cresi` executable (`native: true`, M32): interpreter and debugger; depends locally on `front` |
| `front/src/compiler/lexer/` | Token species, tokens and lexer |
| `front/src/compiler/pre/` | conditional compilation (R-11.23 to R-11.25) |
| `front/src/compiler/syntax/Node.cres` | Node of the syntax tree (kind, text, position, children) and its text form |
| `front/src/compiler/syntax/Parser.cres` | Parser (recursive descent, precedence parser, reset via an exception), with the checking of the expression statements (R-8.12) |
| `front/src/compiler/syntax/Source.cres` | read a source file (preprocessor, lexer, parser, R-8.12); the first error is as `SyntaxError` |
| `front/src/compiler/project/Home.cres`, `Diags.cres` | Finding the root (`CRES_HOME`, otherwise upwards from the program) and printing diagnostics, shared by `crescc` and `cresi` |
| `front/src/compiler/project/Yaml.cres` | the YAML part of R-11.13 |
| `front/src/compiler/project/Project.cres` | Projects, source folders, local dependencies, standard library (R-11.13, R-11.15 to R-11.17) |
| `front/src/compiler/sema/Ty.cres` | Immutable semantic types represented as `shared Ty` |
| `front/src/compiler/sema/Defs.cres` | Declaration tables: types, fields, methods, constructors, variants |
| `front/src/compiler/sema/Program.cres` | Declaration phase: collect types, resolve names, member tables, constraints, file and class level rules |
| `front/src/compiler/sema/Flow.cres` | Flow state for type narrowing, initialization, moves, places, and loans |
| `front/src/compiler/sema/Checker.cres` | Checks statements, expressions, calls, lambdas, and built-ins. Tracks flow and records execution data. |
| `front/src/compiler/sema/Rt.cres` | Execution data per node: types, target types, moves, call targets, lambda captures, base constructors, declaration types |
| `src/compiler/gen/CGen.cres` | C code generator for debug and release semantics |
| `runtime/cres_rt.h`, `runtime/cres_rt.c` | Runtime for the generated code (C17, MSVC and gcc): values with ownership mode, release, exceptions and program errors, numbers of both modes, strings, vectors, built-in parts of the standard library |
| `src/compiler/tools/` | `crescc fmt` (`Formatter.cres`) and the language server `crescc lsp` (`LanguageServer.cres`), see [Cres Tools](../Cres%20Tools.md) |
| `src/main.cres` | Commands `tokens`, `pre`, `ast`, `project`, `defs`, `diagnose`, `c`, `build`, `run`, `test`, `fmt`, `lsp` and the registry commands |
| `interp/src/compiler/interp/` | Register machine of the interpreter (`Vm*.cres`), object model and runtime (`ByteRuntime.cres`), DAP debugger, and numeric fast path |
| `compare.py` | Compares the inspection output of two compiler builds |
| `compare_c.py`, `tests_c/` | Compares native programs with `crescc run --interp` |

The syntax tree dump gives each node's kind, text, and position.

## Run the inspection commands

Run these commands from the repository root after bootstrapping. On Windows the binary is named `crescc.exe`.

```sh
cres-compiler/build/crescc tokens FILE.cres
cres-compiler/build/crescc pre debug,linux FILE.cres
cres-compiler/build/crescc ast debug,linux FILE.cres
cres-compiler/build/crescc project [--release] cresc/std PATH
cres-compiler/build/crescc defs cresc/std PATH
cres-compiler/build/crescc diagnose [--timings] cresc/std PATH
cres-compiler/build/crescc c [--release] cresc/std PATH OUTPUT.c
```

## Comparison

`crescc diagnose --timings STD PATH` outputs the duration of project loading, declaration checking and body checking in three lines on the error output; the values are whole milliseconds; sorting and output of the diagnoses are outside the measurement. Without `--timings` only the regular diagnoses appear.

`crescc project --help` and `crescc tokens --help` show the respective help on the standard output (exit code 0); in the case of missing or excess arguments and unknown options, message and call appear on the error output (exit code 2). With `crescc tokens -- -beispiel.cres` file names with leading minus can also be transferred.

`project` displays main and source files relative to the directory of their respective project. File positions in messages from `project`, `defs` and `diagnose` refer to the input project, for individual files to their directory. For files outside this base, the absolute path appears.

Compare inspection and diagnostic output against an earlier `crescc` build. `--exe` selects the current build and defaults to the binary in `cres-compiler/build/`. Use `--fr N` to include N generated FCres programs.

```sh
python cres-compiler/compare.py --baseline /path/to/previous/crescc project lock diagnose
```

## C code generator

`crescc c [--release] STD PATH OUTPUT.c` checks the program including the standard library and generates a C file; it is translated together with `runtime/cres_rt.c`:

```
cl /std:c17 /O2 /I runtime OUTPUT.c runtime/cres_rt.c /link /STACK:16777216
gcc -std=c17 -O2 -I runtime OUTPUT.c runtime/cres_rt.c -lm -ldl
```

The code generator follows the debug semantics specified in R-12.3. Each expression becomes C code that performs the same steps in the same order (`eval`, `eval_store`, `transfer`, `temp`, `convert`, `args`). A value (`rv`) bears its kind in the interpreter as `Value` and the ownership mode in objects at the reference; release, destructors (V-7), locks (V-1), unwinding with `finally`, program errors, stacktrace and exit codes (R-12.9) behave as there. Errors run as status through the invocations; each statement and scope has a cleanup mark. Generics are not duplicated; type arguments stand on the object as in the interpreter (R-7.26). The mode (debug or release) is selected when generating.

`Checker.cres` records the execution data in `Program::rt` using each syntax node’s `Node.id`.

Comparison: `python cres-compiler/compare_c.py [--fr N] [--only-fr] [--gcc] [--exe CRESCC] [--cflags "…"] [PATTERN]` creates, translates (MSVC; with `--gcc` gcc) and starts each runtime test of the conformance tests and each program in `tests_c/` in both modes in a fresh working directory and compares output, error output and exit code with `crescc run --interp`; with `--fr N` also the FCres programs translated to Cres. `--only-fr` limits the comparison to FCres programs.

Unicode tables (`runtime/cres_unicode.h`, `cres_unicode_ign.h`) are created with `runtime/gen_unicode.rs` from the standard library of Rust and with `gen_unicode_ignorable.py`; thus `char` and strings behave as in the interpreter. Texts of operating system errors in `IOException` come from the C library (not specified after V-13.12). Paths and command line arguments are UTF-8; under Windows, file accesses go through the `wchar_t` versions.

Use `--exe` to select the compiler build. With `--cflags "-DCRES_NATCHECK"`, the runtime checks the value kind at each generated native read. With `--nocompact` the C code keeps every field of an object as a tagged value (`CRES_GEN_NOCOMPACT=1`); normally fields of a native primitive type are stored raw in front of the object header and `for` over a class with `Iterable` calls the cursor methods in their native versions (M48).

Native base values (M7): Pure expressions above `i8`–`i64`, `char` and `bool` without invocations are evaluated directly by the generator in C as `int64_t`; the rapid case is in `cres_rt.h` (`rn_…`), all other cases go through the rv paths as in the interpreter. Local variables and parameters of these types are C variables (C)`int64_t x…`, except when it controls a lambda; or `take`/`replace` It needs a tuple assignment as a place. Small blocks manage the runtime themselves (free lists per size class), `xmalloc`/`xfree`).

Runtime environment variables: `CRES_NOFREE=1` does not release memory (to limit sharing errors); `CRES_PROFILE=FILE` writes the command counter and up to seven callers as addresses relative to the module each millisecond, one sample per row (Windows; resolve with the linker’s map file, `/MAP`); `CRES_MAINTHREAD=1` runs without its own thread with a large stack.

Speed (26.11.2026, translated `crescc.exe`, MSVC `/O2`): `diagnose cres-compiler` 0,40 s, self-compilation 0,62 s (25.11.2026: 1,4 s and 1,7 s; 22.11.2026: 9,2 s and 10,4 s); `cresc diagnose` (release) 0,47 s. The individual steps are set out in the implementation plan, Section 6.

## Build, run, and test native programs (M8)

Build and run programs with the C toolchain.

```
crescc build [--release] [-o OUTPUT] PATH      # Check, generate C, and invoke the C compiler
crescc run [--release] PATH [-- ARGS…]          # Build in a temporary directory and run
crescc test [-v] [--check-only] [-j N] [ROOT]    # Run the conformance suite
```

The parts are in `src/compiler/driver/`: `Toolchain.cres` search the root (the directory with `cresc/std` and `cres-compiler/runtime`: `CRES_HOME`, otherwise up from the current `crescc` directory) and call the C compiler (`CRES_CC`, otherwise `cl` under Windows and `cc` otherwise; for `cl` apply the switches of MSVC, otherwise those of gcc and clang). C++ sources of a library (R-15.30) go to `cl` as well, otherwise to `CRES_CXX`; without it the C++ compiler follows from `CRES_CC` (`gcc` gives `g++`, `clang` gives `clang++`), otherwise it is `c++`. `build` without `-o` places the program in the current directory, named after the file or the project directory. `--release` selects the Cres semantics of the release mode and translates the C with `/O2` or `-O2` otherwise with `/O1` or `-O1`. `run` the program starts with `Process::call`; it inherits the console, and its exit code becomes that of `crescc`.

The conformance suite checks acceptance, error locations, rules, and warnings. It executes runtime cases in both language modes in fresh working directories. Use `crescc test --interp` to run those cases with the bytecode interpreter. `crescc test` spreads the tests over N processes (`-j N`, default: number of processors, at most 16; each runs every N-th test with `--shard I/N` and writes its results to a file). Runtime tests whose result depends on time (durations, time limits, waiting with a timeout) run afterwards in the parent process one at a time. A header `// Höchstdauer: N s` limits how long a run may take (V-14.4).

The standard library gained `cres.process` (`Process::run`, `Process::call`), `Env::executablePath`, and `Dir::removeAll` to support this workflow (R-13.43 through R-13.45).

## Dependencies from a registry (M9)

Dependencies with `version` come from a registry in the file system (chapter 11, section 5a): `REGISTRY/owner.name/VERSION/` is a library project, and `VERSION.withdrawn` next to it marks it as withdrawn. The program's `cres.yaml` names the registry with `registry`; otherwise `CRES_REGISTRY` applies.

```
crescc lock [--stdout] PROJECT                  # select and write cres.lock
crescc publish [--registry DIR] PROJECT         # check the library and its version, copy it into the registry
crescc withdraw [--registry DIR] NAME VERSION   # mark a version as withdrawn
```

The parts: `front/src/compiler/project/Registry.cres` (versions, checksums, form of `cres.lock`) and `Workspace.resolve` in `Project.cres` (Minimal Version Selection, checking against `cres.lock`, loading the selected versions). The checksums are computed by `cres.hash.Sha256` from the standard library (R-13.46), written in Cres. `publish` compares the exported interface with the previous version in the form of `defs` (exported types, their `public` and `protected` parts, without positions); removed or changed lines require a new major version, new lines a new minor version.

`.github/scripts/check.py registry` runs `publish`, `withdraw` and `lock` once end to end.

## C interop (M10)

`extern("lib") class` and `extern("lib") handle` (chapter 15) are checked in `Program.cres` and `Checker.cres`; the project entries `native`, `nativePaths` and `allowNative` are in `Project.cres`, the line `native: true` of `cres.lock` in `Registry.cres`.

`CGen.cres` generates one wrapper per `extern` method. It converts the arguments (strings as UTF-8 with a terminating NUL, `byte[]` as pointer and length, handles as their C pointer), flushes the program's output (R-15.11), calls the C function and converts the result back. A handle object carries its pointer; its destructor calls the release function once.

- Debug mode: the program looks up every function through a pointer that `rt_native_load` fills before `main` from the libraries (search: `nativePaths` of the declaring project, then of the program, then the system). A missing library or symbol ends the program with `NativeError` and exit code 2.
- Release mode: the C file declares a prototype per symbol and keeps all of them in the table `cres_native_symbols`, so the linker reports a missing symbol even if the program never calls it (R-15.12). `build` links the libraries: MSVC with `/LIBPATH` and `NAME.lib`, gcc and clang with `-L`, `-l` and `-Wl,-rpath`. Under Windows, the DLL is copied next to the program.

Outside Windows the runtime uses `dlopen`, so every program links `-ldl`. C functions must not use names starting with `rt_` or `cres_`, which belong to the runtime. `crescc test` compiles the test library `conformance/ch15_c_interop/native/crestest.c` (`Toolchain.sharedLib`).

## Threads (M11, M12)

`cres.sync` (chapter 16) is checked in `Program.cres` (`transferable`, the constraint `Transferable`) and `Checker.cres` (`syncBody`, `syncRole`, `syncCaptures`). The methods of `Thread`, `Task`, `Scope`, `ThreadPool`, `Channel`, `Sender` and `Receiver` are built into the runtime (`native_sync` in `cres_rt.c`).

Programs run their threads in parallel on operating system threads (Win32 threads or pthreads). An operating system thread whose Cres thread has ended stays and runs the next one (R-16.23): first a waiting task of its pool or bounded scope, otherwise one that `sync_start` hands to an idle thread (`sync_ready`). 40,000 short threads take 0.28 s instead of 4.9 s before M12.

- Thread-local: current exception, program error, frames, temporaries and the free lists of the allocator. A block may be freed in another thread. Before each Cres thread, `sync_reset_tls` resets the thread-local state; the free lists stay with the operating system thread.
- Shared values are immutable and counted: strings, tuples, enum values with data, function values. Their counters are atomic as soon as a second thread exists (`rt_mt`), plain before, so programs without threads pay only for the thread-local state.
- Threads (in a hash table by number), groups (scopes and pools) and channels are in one registry with one lock and one condition. `join`, `send`, `receive`, the end of a scope, `ThreadPool.wait` and the release of a handle or pool wait there; a detected deadlock is a `ThreadError` (R-16.19). A waiting task of a full group does not count as running, so a deadlock through the queue is detected too (R-16.29).
- A program error records itself as the first one and sets `rt_cancel`. `rt_enter` (every call) and every loop iteration are cancellation points; a cancelled thread unwinds like after a program error of its own (R-16.6). `main` waits for all threads before it ends.

C functions called from several threads must be thread-safe themselves (R-15.16).

## Standard library phase B (M13)

`cres.time`, `cres.encoding` and the views in `cres.iter` (Standard Library, sections 20, 22 and 23) are Cres source in `cresc/std/cres/`, checked and translated like any other code. Built in are only the clocks and the offset of the local time zone (`cres.time.Clock`: `mono_nanos`, `sys_nanos`, `local_offset` in `cres_rt.c`; the offset is computed from the fields of `localtime`, without `tm_gmtoff`) and the modification time of a file (`File.modifiedNanos`, under Windows from `GetFileAttributesExW`).

`crescc c` translates only the files of the standard library whose names occur in the program or in files already translated (`CGen.markLive`); `cres.core` is always included.

## Timeouts, selection and processes (M14)

`tryReceive`, `receiveWithin`, `isClosed`, `waitWithin` on `Thread`, `Task` and `ThreadPool`, `Thread::sleep(Duration)` and `Select` are built into `native_sync` (`native_sync_more` in `cres_rt.c`). A wait with a timeout waits on the condition of the registry with a time limit and does not count as waiting for the deadlock check (V-16.19); `Select.wait()` without a time limit does. `Select` keeps the numbers of its channels and starts each search after the receiver it reported last (V-16.21).

`Process::start`, `Child`, `ProcessWriter` and `ProcessReader` are in `native_child`: three pipes (`CreatePipe` with non-inheritable ends of the caller on Windows, `pipe` with `FD_CLOEXEC` and `fork` on POSIX), started under a lock that `Process.run` takes too, so that no child inherits the pipe ends of another one. `SIGPIPE` is ignored, so writing to a closed pipe returns `false`. The first `wait` closes the ends nobody took and reads the untaken outputs in a thread of their own until they end (R-13.64); `waitWithin` polls. `readChunk` keeps an incomplete UTF-8 character for the next piece; `readLine` and `readAll` are Cres source. `kill` uses `TerminateProcess` with exit code 137 or `SIGKILL`. Releasing a `Child` waits for its end and terminates it after a program error (R-13.68).

## Networking (M15)

`cres.net` is Cres source over the built-in class `Sockets` (`native_net` in `cres_rt.c`): sockets, name resolution with `getaddrinfo`, and reading and writing bytes with a deadline; addresses, ports and timeouts are Cres source. Winsock 2 is started on first use (`ws2_32` is linked on Windows: `#pragma comment` for MSVC, `-lws2_32` for gcc), POSIX uses BSD sockets. Every wait polls (`poll`, `WSAPoll`; `select` for connecting on Windows) in steps of at most 20 ms and is then a cancellation point; a waiting thread counts as external for the deadlock check (R-13.79). Sockets are created under the lock that `Process.start` takes and are not inherited by child processes. A connection keeps one buffer for its reading end, so lines and bytes can be read alternately; `send` uses `MSG_NOSIGNAL`, a reset connection counts as its end. The built-in functions create the objects themselves (`rt_std_new`), because Cres has no package visibility for constructors.

## Developer tools (M20)

`crescc fmt` formats on the tokens of `Lexer.lexRaw`, which keeps comments and preprocessor lines; it changes only whitespace and compares the tokens before and after. `crescc lsp` checks the whole project again after each change, with the texts from the editor (`Workspace.loadEdited`); `Program.buildWith(ws, true)` records for each name node the declaration it refers to (file, position, text for hover). `crescc build -g` makes `CGen` put a `#line` before each statement and compiles with `/Od /Zi` or `-O0 -g`. The rules are in [Cres Tools](../Cres%20Tools.md); `python .github/scripts/check.py fmt`, `lsp` and `debug` check them.

## Interpreters

Since M32 the interpreter and the debugger are the program `cresi` (`interp/`). `crescc run --interp`, `crescc run --bytecode`, and `crescc dap` start `cresi` from the directory of `crescc` with the same arguments and return its exit code; `crescc test --interp` calls `cresi run` for each test. If `cresi` is missing, `crescc` names the expected path and the command that builds it (exit code 2).

`cresi run`, `crescc test --interp`, and `cresi dap` use the register machine (M24). `VmLower.cres` lowers the entry point and each method, constructor, field initializer, and lambda body on first use into register code (`Vm.cres`): fixed registers for variables and intermediate values, unboxed numbers in typed instructions, and ownership decided at lowering time as in `CGen`. `VmExec.cres` executes the code in one loop per thread; a frame is a window into the thread's register banks, and calls between interpreted methods stay inside the loop. `VmCode.cres` keeps the lowered functions, and `ByteRuntime.cres` holds the object model, ownership and release, locks, and program start. DAP uses the source locations attached to instructions and lowers watch expressions with the same translator. `CRES_VMDUMP=1` prints the register code to stderr. `crescc run --bytecode PATH` also supports projects, release mode, invariant checks, and program arguments. For eligible single source files in debug mode it uses the numeric fast path and its cache. [Fast path and cache](../bench/README.md#numeric-bytecode)

## Bootstrap without Rust

`bootstrap/crescc.c` is the C code of the compiler itself, generated with `crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c` (start point, checked in without line conversion).

```
sh cres-compiler/bootstrap/bootstrap.sh [--check-seed]       # GCC or Clang ($CC, defaults to cc)
cres-compiler\bootstrap\bootstrap.cmd [--check-seed]          # MSVC (looked up with vswhere as needed)
```

Stage 0 compiles the seed and uses it to generate the compiler from source (`gen1.c`). Stage 1 compiles `gen1.c` and generates the compiler again (`gen2.c`). The build reaches a fixed point when the two C files match byte for byte. The CI option `--check-seed` also checks that the checked-in seed matches. After changing the compiler or standard library, refresh the seed from the repository root.

```
cres-compiler/build/crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c
```

After that the new `crescc` builds the interpreter `cresi` from `cres-compiler/interp` (`crescc build --release`, with the build cache); `cresi` has no seed of its own, and the seed contains only `crescc`.

The results are `cres-compiler/build/crescc` and `cres-compiler/build/cresi` (`crescc.exe`, `cresi.exe`); the directory `build/` is not checked in; the starting point is the same on all platforms: on Windows (MSVC) and Linux (gcc), the compiler generates the same C code from the same source code.
