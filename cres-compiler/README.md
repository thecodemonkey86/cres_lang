# cres-compiler — the self-hosting Cres compiler

[Deutsch](README.de.md)

`crescc` is the compiler for Cres, written in Cres (since milestone M6, see the [implementation plan](../Cres%20Implementation%20Plan.md)). It compiles itself; the Rust implementation [`cresc`](../cresc/README.md) checks it independently (M23).

It checks programs (lexer, preprocessor, parser, projects, declarations, bodies with flow analysis), generates C and builds native programs from it. The program `cresi` next to it contains the interpreter and the debugger.

## Contents

| Path | Purpose |
|---|---|
| `cres.yaml` | Project `crescc` (executable): code generation, building, tools; depends locally on `front` |
| `front/cres.yaml` | Library `compiler` (M32): lexer, conditional compilation, parser, projects and checking, shared by `crescc` and `cresi` |
| `interp/cres.yaml`, `interp/src/main.cres` | Project `cresi` (executable, `native: true`, M32): interpreter and debugger, commands `run` and `dap`; depends locally on `front` |
| `front/src/compiler/lexer/` | Kinds of tokens, tokens and lexer |
| `front/src/compiler/pre/` | conditional compilation (R-11.23 to R-11.25) |
| `front/src/compiler/syntax/Node.cres` | Nodes of the syntax tree (kind, text, position, children) and their text form |
| `front/src/compiler/syntax/Parser.cres` | Parser (recursive descent, precedence parser, backtracking through an exception), with the check of expression statements (R-8.12) |
| `front/src/compiler/syntax/Source.cres` | reads a source file (preprocessor, lexer, parser, R-8.12); the first error as a `SyntaxError` |
| `front/src/compiler/syntax/Desugar.cres`, `FormatSpec.cres`, `Unparen.cres` | Rewrites before checking: chains (R-13.109 ff.), format specifiers of the interpolation (R-13.115), grouping parentheses (R-8.6) |
| `front/src/compiler/project/Home.cres`, `Diags.cres` | Search for the root (`CRES_HOME`, otherwise upwards from the program) and output of the messages, shared by `crescc` and `cresi` |
| `front/src/compiler/project/Yaml.cres` | the YAML part of R-11.13 |
| `front/src/compiler/project/Project.cres` | Projects, source folders, local dependencies, standard library (R-11.13, R-11.15 to R-11.17) |
| `front/src/compiler/project/Registry.cres`, `NetRegistry.cres`, `front/src/compiler/http/` | Registry in the file system and on the network, `cres.lock` (R-11.26 to R-11.38), plus HTTP as a copy of its own of the library `creslib.http` |
| `front/src/compiler/sema/Ty.cres` | Semantic types as numbers in a type table (M27) |
| `front/src/compiler/sema/Defs.cres` | Declaration tables: types, fields, methods, constructors, variants |
| `front/src/compiler/sema/Program.cres` | Declaration phase: collect types, resolve names, member tables, constraints, file and class level rules |
| `front/src/compiler/sema/Flow.cres` | State of the flow analysis: type narrowing, initialization, moves, places and loans |
| `front/src/compiler/sema/AccessPath.cres`, `PlaceRt.cres` | Access paths for write permission and loans; decisions about places for both runtimes (M59) |
| `front/src/compiler/sema/Steps.cres`, `StepLog.cres`, `StepCheck.cres` | Steps of an expression (order, fixing, locking, converting, writing back), comparison with the generated code and checker of the lists (M66); only for `crescc steps` and `CRES_STEPS` |
| `front/src/compiler/sema/Checker.cres` | Checking of the bodies: statements, expressions, calls, lambdas, built-in parts, flow analysis; plus the information for execution |
| `front/src/compiler/sema/Settle.cres`, `Units.cres` | Settling of the chains by type (M41); units of checking for the worker threads (M27) |
| `front/src/compiler/sema/Rt.cres` | Information for execution per node: types, target types, moves, call targets, captures of the lambdas, base constructors, types of the declarations |
| `src/compiler/gen/` | C code generator for the semantics of both language modes (`CGen.cres`), its input, its results per unit and the division into parts (`GenInput.cres`, `GenPiece.cres`, `CText.cres`) |
| `src/compiler/driver/` | Call of the C compiler, build cache and conformance tests (`Toolchain.cres`, `BuildCache.cres`, `ConformanceTest.cres`) |
| `runtime/cres_rt.h`, `runtime/cres_rt.c` | Runtime for the generated code (C17, MSVC and gcc): values with the ownership form used by the interpreter, release, exceptions and program errors, numbers of both modes, strings, vectors, built-in parts of the standard library |
| `src/compiler/tools/` | `crescc fmt` (`Formatter.cres`), the language server `crescc lsp` (`LanguageServer.cres`, `LspFeatures.cres`) and the output of the steps `crescc steps` (`StepList.cres`), see [Cres Tools](../Cres%20Tools.md) |
| `src/main.cres` | Commands `tokens`, `pre`, `ast`, `project`, `defs`, `diagnose`, `steps`, `c`, `build`, `run`, `test`, `fmt`, `lsp`, `dap`, `cache` and the registry commands |
| `interp/src/compiler/interp/` | Register machine of the interpreter (`Vm*.cres`), object model and runtime (`ByteRuntime.cres`), DAP debugger, and numeric fast path |
| `compare.py` | Compares the output of `crescc` with `cresc` or with another compiler build |
| `compare_c.py`, `tests_c/` | Compares native programs with `crescc run --interp` |
| `combos.py`, `fuzz_*.py`, `reduce.py` | Combination tests and random programs for all implementations (V-14.8, M52, M53, M60); shrinking of a finding. The expectations of the tables come from the [reference models](../fr-model/README.md), those of `--transfer` (transferability, M68) from `fr-model/transfer` and those of `--calls` (resolution and type inference, M69) from `fr-model/calls` |
| `mutate_checker.py`, `mutate_codegen.py`, `mutate_batch.py`, `mutants/`, `faults.py`, `faults/` | Mutants of the checkers and of the code generators (all in one build, `mutants/` holds the switch for it), catalog of old faults: does the test suite find them? (M55, M58) |
| `samecode.py` | Compares what two builds of `crescc` make of the same inputs |
| `steps.py` | Compares the code of both backends with the steps of an expression from `front` (M66) |
| `sequences/` | Program with every distinction of the steps and its lists in `expected.txt` (part `list` of `steps.py`, `--update` writes them anew); read every change there against the rules. `main` takes the name of a group: `cresi` compares only what runs, so every new method needs a call there |

The text form of the syntax tree shows the kind, text and position of each node.

## Running

After the bootstrap, run the commands from the root of the repository. On Windows the file is called `crescc.exe`.

```sh
cres-compiler/build/crescc tokens FILE.cres
cres-compiler/build/crescc pre debug,linux FILE.cres
cres-compiler/build/crescc ast debug,linux FILE.cres
cres-compiler/build/crescc project [--release] cresc/std PATH
cres-compiler/build/crescc defs cresc/std PATH
cres-compiler/build/crescc diagnose [--timings] cresc/std PATH
cres-compiler/build/crescc steps [--all] [--check] cresc/std PATH
cres-compiler/build/crescc c [--release] cresc/std PATH OUTPUT.c
```

## Comparison

`crescc diagnose --timings STD PATH` prints the duration of project loading, declaration checking and body checking on standard error, in three lines. The values are whole milliseconds. Sorting and printing the diagnostics are outside the measurement. Without `--timings` only the regular diagnostics appear.

`crescc steps STD PATH` shows for every expression in which order its parts run and what is fixed, held, locked, converted and written back (M66). Without `--all`, the expressions that need none of this are missing. `--check` checks the lists of all files, also of the libraries, against general rules and prints only the numbers. The generated code does not follow these lists; `steps.py` compares it with them.

`crescc project --help` and `crescc tokens --help` show their help on standard output (exit code 0). With missing or superfluous arguments and unknown options, a message and the usage appear on standard error (exit code 2). `crescc tokens -- -beispiel.cres` also accepts file names that start with a minus sign.

`project` shows the main file and the source files relative to the directory of their project. File positions in messages of `project`, `defs` and `diagnose` are relative to the input project, for single files to their directory. For files outside this base the absolute path appears.

Compare the output of the diagnosis and inspection commands with an earlier build of `crescc`. `--exe` selects the current build, by default the one in `cres-compiler/build/`. `--fr N` adds N generated FCres programs.

```sh
python cres-compiler/compare.py --baseline /path/to/previous/crescc project lock diagnose
```

## C code generator

`crescc c [--release] STD PATH OUTPUT.c` checks the program including the standard library and generates a C file, which is compiled together with `runtime/cres_rt.c`:

```
cl /std:c17 /utf-8 /O2 /I runtime OUTPUT.c runtime/cres_rt.c /link /STACK:16777216
gcc -std=c17 -O2 -ffp-contract=off -D_POSIX_C_SOURCE=200809L -pthread -I runtime OUTPUT.c runtime/cres_rt.c -lm -ldl
```

In both modes the code generator follows the semantics of the interpreter (R-12.1, R-12.3); the mode is chosen when the code is generated. Every expression becomes C code that performs the same steps in the same order (`eval`, `eval_store`, `transfer`, `temp`, `convert`, `args`). Like `Val` in the interpreter, a value (`rv`) carries its kind, and for objects the ownership form at the reference; release, destructors (V-7), locks (V-1), unwinding with `finally`, program errors, stack trace and exit codes (R-12.9) behave as there. Errors pass through the calls as a status; every statement and every scope has a cleanup mark. Generic classes and methods have a general version in which the type arguments are kept at the object, as in the interpreter (R-7.26); for the type arguments that a program uses, versions with a native signature are generated as well (M34).

`Checker.cres` stores the information for execution in `Program::rt` under the `Node.id` of each node.

Comparison: `python cres-compiler/compare_c.py [--fr N] [--only-fr] [--gcc] [--exe CRESCC] [--cflags "…"] [PATTERN]` generates, compiles (MSVC; gcc with `--gcc`) and starts every runtime test of the conformance tests and every program in `tests_c/` in both modes in a fresh working directory and compares output, error output and exit code with `crescc run --interp`; with `--fr N` also the FCres programs translated to Cres. `--only-fr` limits the comparison to FCres programs.

`runtime/gen_unicode.js` writes the Unicode tables of both implementations (`runtime/cres_unicode.h`, `cres_unicode_ign.h` and `unicode_tables.rs` in `cresc/crates/cres-interp/src`) from the data of Node.js and requires a version with exactly Unicode 16.0 (R-13.12), for example Node.js 23.5; `--check` only compares them. The texts of operating system errors in `IOException` come from the C library (not specified, V-13.12). Paths and command line arguments are UTF-8; on Windows, file accesses use the `wchar_t` functions.

Use `--exe` to select the compiler build. With `--cflags "-DCRES_NATCHECK"`, the runtime checks the value kind at each generated native read. With `--nocompact` the C code keeps every field of an object as a tagged value (`CRES_GEN_NOCOMPACT=1`); normally fields of a native primitive type are stored raw in front of the object header and `for` over a class with `Iterable` calls the cursor methods in their native versions (M48).

Native primitive values (M7): The generator evaluates pure expressions over `i8` to `i64`, `char` and `bool` without calls directly in C as `int64_t`; the fast case is in `cres_rt.h` (`rn_…`), all other cases take the rv paths as in the interpreter. Local variables and parameters of these types are C variables (`int64_t x…`), unless a lambda captures them or `take`/`replace` or a tuple assignment needs them as a place. The runtime manages small blocks itself (free lists per size class, `xmalloc`/`xfree`).

Environment variables of the runtime: `CRES_NOFREE=1` releases no memory (to narrow down errors in the release of objects); `CRES_PROFILE=FILE` writes the program counter and up to seven callers every millisecond as addresses relative to the module, one sample per line (Windows; resolve them with the map file of the linker, `/MAP`); `CRES_MAINTHREAD=1` runs without a thread of its own with a large stack. All environment variables are listed in [Cres Tools](../Cres%20Tools.md), Section 9.

Speed (26.11.2026, compiled `crescc.exe`, MSVC `/O2`): `diagnose cres-compiler` 0.40 s, self-compilation 0.62 s (25.11.2026: 1.4 s and 1.7 s; 22.11.2026: 9.2 s and 10.4 s); `cresc diagnose` (release) 0.47 s. The individual steps and later measurements are in the implementation plan.

## Building, running and testing (M8)

`crescc` builds native programs with the C toolchain.

```
crescc build [--release] [-o OUTPUT] PATH      # check, generate C, compile it with the C compiler
crescc run [--release] PATH [-- ARGS…]         # build into a temporary directory and run
crescc test [-v] [--check-only] [--interp] [-j N] [ROOT]    # run the conformance tests
```

The parts are in `src/compiler/driver/`: `Toolchain.cres` looks for the root (the directory with `cresc/std` and `cres-compiler/runtime`: `CRES_HOME`, otherwise upwards from the directory of the running `crescc`) and calls the C compiler (`CRES_CC`, otherwise `cl` on Windows and `cc` elsewhere; `cl` gets the options of MSVC, every other compiler those of gcc and clang). C++ sources of a library (R-15.30) go to `cl` as well, otherwise to `CRES_CXX`; without it the C++ compiler follows from `CRES_CC` (`gcc` gives `g++`, `clang` gives `clang++`), otherwise it is `c++`. Without `-o`, `build` puts the program into the current directory, named after the file or the project directory; it only replaces a program or an empty file ([Cres Tools](../Cres%20Tools.md), T-8.8). `--release` selects the Cres semantics of the release mode and compiles the C with `/O2` or `-O2`, otherwise with `/O1` or `-O1`. `run` starts the program with `Process::call`; it inherits the console, and its exit code becomes that of `crescc`. After the path, words that do not begin with `-` go to the program, everything else only after `--`. Warnings are on standard error (R-8.1); without `main`, `build` and `run` report `Missing main` (exit code 2).

The conformance tests check acceptance, error lines, rules and warnings, in both language modes if a file contains directives or a `cres.yaml` contains `symbols` (otherwise it is the same program twice). Runtime cases are executed in both language modes in a fresh working directory. `crescc test --interp` uses the interpreter `cresi` for this. `crescc test` spreads the tests over N processes (`-j N`, by default the number of processors, at most 16; each runs every N-th test with `--shard I/N` and writes its results to a file). Runtime tests whose result depends on time (durations, time limits, waiting with a deadline) run afterwards one at a time in the parent process. The header line `// Höchstdauer: N s` limits how long a run may take (V-14.4); a program that is still running then is stopped. Without this line it is 600 s; the environment variable `CRES_TEST_LIMIT` sets another number of seconds for that. `cresc test` does the same. A test that waits for a connection, a process or another thread should name a shorter time, so that an error shows earlier.

For this the standard library got `cres.process` (`Process::run`, `Process::call`), `Env::executablePath` and `Dir::removeAll` (R-13.43 to R-13.45).

## Dependencies from a registry (M9)

Dependencies with `version` come from a registry in the file system (Chapter 11, Section 5a): `REGISTRY/owner.name/VERSION/` is a library project, and `VERSION.withdrawn` next to it marks it as withdrawn. The program's `cres.yaml` names the registry with `registry`; otherwise `CRES_REGISTRY` applies.

```
crescc lock [--stdout] PROJECT                  # select and write cres.lock
crescc publish [--registry DIR] PROJECT         # check the library and its version, copy it into the registry
crescc withdraw [--registry DIR] NAME VERSION   # mark a version as withdrawn
```

The parts: `front/src/compiler/project/Registry.cres` (versions, checksums, form of `cres.lock`) and `Workspace.resolve` in `Project.cres` (Minimal Version Selection, checking against `cres.lock`, loading the selected versions). The checksums are computed by `cres.hash.Sha256` from the standard library (R-13.46), written in Cres. `publish` checks the library in both modes and in both compares its exported interface with the previous version (`src/compiler/driver/ExportedInterface.cres`, R-11.31): whatever is removed, changes or must newly be fulfilled by the users requires a new major version, whatever else is added a new minor version. While `publish` or `withdraw` changes the registry, it contains the directory `.lock`.

`.github/scripts/check.py registry` runs `publish`, `withdraw` and `lock` once end to end.

## C interop (M10)

`extern("lib") class` and `extern("lib") handle` (Chapter 15) are checked in `Program.cres` and `Checker.cres`; the project entries `native`, `nativePaths` and `allowNative` are in `Project.cres`, the line `native: true` of `cres.lock` in `Registry.cres`.

`CGen.cres` generates one wrapper per `extern` method. It converts the arguments (strings as UTF-8 with a terminating NUL, `byte[]` as pointer and length, handles as their C pointer), flushes the program's output (R-15.11), calls the C function and converts the result back. A handle object carries its pointer; its destructor calls the release function once.

- Debug mode: the program calls every function through a pointer that `rt_native_load` fills before `main` from the libraries (search: `nativePaths` of the declaring project, then of the program, then the system). A missing library or symbol ends the program with `NativeError` and exit code 2.
- Release mode: the C file declares a prototype per symbol and keeps all of them in the table `cres_native_symbols`, so the linker reports a missing symbol even if the program never calls it (R-15.12). `build` links the libraries: MSVC with `/LIBPATH` and `NAME.lib`, gcc and clang with `-L`, `-l` and `-Wl,-rpath`. On Windows the DLL is copied next to the program.

Outside Windows the runtime uses `dlopen`, so every program links `-ldl`. C functions must not use names starting with `rt_` or `cres_`, which belong to the runtime. `crescc test` compiles the test library `conformance/ch15_c_interop/native/crestest.c` (`Toolchain.sharedLib`).

## Threads (M11, M12)

`cres.sync` (Chapter 16) is checked in `Program.cres` (`transferable`, the constraint `Transferable`) and `Checker.cres` (`syncBody`, `syncRole`, `syncCaptures`). The methods of `Thread`, `Task`, `Scope`, `ThreadPool`, `Channel`, `Sender` and `Receiver` are built into the runtime (`native_sync` in `cres_rt.c`).

Programs run their threads in parallel on operating system threads (Win32 threads or pthreads). An operating system thread whose Cres thread has ended stays and runs the next one (R-16.23): first a waiting task of its pool or bounded scope, otherwise one that `sync_start` hands to an idle thread (`sync_ready`). 40,000 short threads take 0.28 s instead of 4.9 s before M12.

- Thread-local: current exception, program error, frames, temporaries and the free lists of the allocator. A block may be freed in another thread. Before each Cres thread, `sync_reset_tls` resets the thread-local state; the free lists stay with the operating system thread.
- Shared values are immutable and counted: strings, tuples, enum values with data, function values. Their counters are atomic as soon as a second thread exists (`rt_mt`), plain before, so programs without threads pay only for the thread-local state.
- Threads (in a hash table by number), groups (scopes and pools) and channels are in one registry with one lock and one condition. `join`, `send`, `receive`, the end of a scope, `ThreadPool.wait` and the release of a handle or pool wait there; a detected deadlock is a `ThreadError` (R-16.19). A waiting task of a full group does not count as running, so a deadlock through the queue is detected too (R-16.29).
- A program error records itself as the first one and sets `rt_cancel`. `rt_enter` (every call) and every loop iteration are cancellation points; a cancelled thread unwinds like after a program error of its own (R-16.6). `main` waits for all threads before it ends.

C functions called from several threads must be thread-safe themselves (R-15.16).

## Standard library phase B (M13)

`cres.time`, `cres.encoding` and the views in `cres.iter` (Standard Library, Sections 20, 22 and 23) are Cres source in `cresc/std/cres/`, checked and translated like any other code. Built in are only the clocks and the offset of the local time zone (`cres.time.Clock`: `mono_nanos`, `sys_nanos`, `local_offset` in `cres_rt.c`; the offset is computed from the fields of `localtime`, without `tm_gmtoff`) and the modification time of a file (`File.modifiedNanos`, on Windows from `GetFileAttributesExW`).

`crescc c` translates only the files of the standard library whose names occur in the program or in files already translated (`CGen.markLive`); `cres.core` is always included.

## Timeouts, selection and processes (M14)

`tryReceive`, `receiveWithin`, `isClosed`, `waitWithin` on `Thread`, `Task` and `ThreadPool`, `Thread::sleep(Duration)` and `Select` are built into `native_sync` (`native_sync_more` in `cres_rt.c`). A wait with a timeout waits on the condition of the registry with a time limit and does not count as waiting for the deadlock check (V-16.19); `Select.wait()` without a time limit does. `Select` keeps the numbers of its channels and starts each search after the receiver it reported last (V-16.21).

`Process::start`, `Child`, `ProcessWriter` and `ProcessReader` are in `native_child`: three pipes (`CreatePipe` with non-inheritable ends of the caller on Windows, `pipe` with `FD_CLOEXEC` and `fork` on POSIX), started under a lock that `Process.run` takes too, so that no child inherits the pipe ends of another one. `SIGPIPE` is ignored, so writing to a closed pipe returns `false`. The first `wait` closes the ends nobody took and reads the untaken outputs in a thread of their own until they end (R-13.64); `waitWithin` polls. `readChunk` keeps an incomplete UTF-8 character for the next piece; `readLine` and `readAll` are Cres source. `kill` uses `TerminateProcess` with exit code 137 or `SIGKILL`. Releasing a `Child` waits for its end and terminates it after a program error (R-13.68).

## Networking (M15)

`cres.net` is Cres source over the built-in class `Sockets` (`native_net` in `cres_rt.c`): sockets, name resolution with `getaddrinfo`, and reading and writing bytes with a deadline; addresses, ports and timeouts are Cres source. Winsock 2 is started on first use (`ws2_32` is linked on Windows: `#pragma comment` for MSVC, `-lws2_32` for gcc), POSIX uses BSD sockets. Every wait polls (`poll`, `WSAPoll`; `select` for connecting on Windows) in steps of at most 20 ms and is then a cancellation point; a waiting thread counts as external for the deadlock check (R-13.79). Sockets are created under the lock that `Process.start` takes and are not inherited by child processes. A connection keeps one buffer for its reading end, so lines and bytes can be read alternately; `send` uses `MSG_NOSIGNAL`, a reset connection counts as its end. The built-in functions create the objects themselves (`rt_std_new`), because Cres has no package visibility for constructors.

## Developer tools (M20)

`crescc fmt` formats on the tokens of `Lexer.lexRaw`, which keeps comments and preprocessor lines; it changes only whitespace and compares the tokens before and after. after each change, `crescc lsp` checks with the texts from the editor (`Workspace.loadEdited`), since M26 only what the change affects (T-2.10); `Program.buildWith(ws, true)` records for each name node the declaration it refers to (file, position, text for hover). `crescc build -g` makes `CGen` put a `#line` before each statement and compiles with `/Od /Zi` or `-O0 -g`. The rules are in [Cres Tools](../Cres%20Tools.md); `python .github/scripts/check.py fmt`, `lsp` and `debug` check them.

## Interpreter

Since M32 the interpreter and the debugger are the program `cresi` (`interp/`). `crescc run --interp`, `crescc run --bytecode`, and `crescc dap` start `cresi` from the directory of `crescc` with the same arguments and return its exit code; `crescc test --interp` calls `cresi run` for each test. If `cresi` is missing, `crescc` names the expected path and the command that builds it (exit code 2).

`cresi run`, `crescc test --interp`, and `cresi dap` use the register machine (M24). `VmLower.cres` lowers the entry point and each method, constructor, field initializer, and lambda body on first use into register code (`Vm.cres`): fixed registers for variables and intermediate values, unboxed numbers in typed instructions, and ownership decided at lowering time as in `CGen`. `VmExec.cres` executes the code in one loop per thread; a frame is a window into the thread's register banks, and calls between interpreted methods stay inside the loop, as do `new`, the constructor of the base class and field initializers. `VmCode.plainCtor` recognises a constructor that only stores parameters and constant values in fields; from the second time on it runs without a frame, following a plan. Built-in methods have numbers (`Bm`, `Nat` in `Vm.cres`): on a vector, a text or a number the instruction `BUILTIN` carries them out (`ByteRuntime.builtin`); for `Map`, `Set`, `StringBuilder` and `Math`, `CALLF` learns the number at the first call (`ByteRuntime.native`). Both leave the arguments in the registers. Whatever they cannot do themselves, including every error, goes the general way with boxed arguments (`Builtins`, `Natives`). For each instruction, the loop contains only the frequent, short path; the rest is a method of `ByteRuntime` or, for rare instructions, `execCold`, because the C compiler takes disproportionately long for very large functions (M67). Everything outside these paths reads and writes the slots of an object or vector through functions of `Obj` (`Val.cres`); the comment on the field `slots` lists the exceptions. Fields and elements of a primitive type without `?` are kept there as numbers (`ints` and `floats`; `raws` says which ones), not as `Val`. When a value does not fit, such as `null` in an `i64?[]`, `Obj.box` takes the object back to the boxed form. Under the debugger, fields stay boxed. A `Map` keeps no entries: its values are in the object like the elements of a vector, its keys in the index (`Host`), integers there only as their hash value. `ByteRuntime.entryOf` makes an `Entry` when somebody looks at one; a loop uses its object again in every round. A `static const` whose value is a literal stands in the code as a number (`VmLower.constant`). `crescc test --interp` checks every access and therefore does not take the short paths; `compare_c.py --interp` checks those. `VmCode.cres` keeps the lowered functions, and `ByteRuntime.cres` holds the object model, ownership and release, locks, and program start. DAP uses the source locations attached to instructions and lowers watch expressions with the same translator. `CRES_VMDUMP=1` prints the register code to stderr. `crescc run --bytecode PATH` also supports projects, release mode, invariant checks, and program arguments. For eligible single source files in debug mode it uses the numeric fast path and its cache. [Fast path and cache](../bench/README.md#numeric-bytecode)

## Bootstrap without Rust

`bootstrap/crescc.c` is the C code of the compiler itself, generated with `crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c` (the seed, checked in without conversion of the line endings). The scripts build the compiler from it:

```
sh cres-compiler/bootstrap/bootstrap.sh [--check-seed]       # GCC or Clang ($CC, defaults to cc)
cres-compiler\bootstrap\bootstrap.cmd [--check-seed]          # MSVC (looked up with vswhere as needed)
```

Stage 0 is the compiled seed. It compiles the compiler from source (gen1, stage 1), and stage 1 does it once more (gen2). Fixpoint means: gen1 and gen2 are the same byte for byte. With `--check-seed`, gen1 must also be equal to the seed; the CI checks this. After changes to the compiler or the standard library, therefore generate the seed again:

```
cres-compiler/build/crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c
```

After that the new `crescc` builds the interpreter `cresi` from `cres-compiler/interp` (`crescc build --release`, with the build cache); `cresi` has no seed of its own, and the seed contains only `crescc`.

The results are `cres-compiler/build/crescc` and `cres-compiler/build/cresi` (`crescc.exe`, `cresi.exe`); the directory `build/` is not checked in. The seed is the same on all platforms: on Windows (MSVC) and Linux (gcc) the compiler generates the same C code from the same source.
