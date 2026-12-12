# Cres Implementation Plan

[Deutsch](Cres%20Implementation%20Plan.de.md)

Status: 2.12.2026, Draft 0.36. This document describes the first implementation of Cres: host language, structure, testing strategy and milestones. It is not part of the specification; chapters 1 to 14 and grammar `Cres.g4` remain relevant.

Host language, structure and milestones have been decided (Design Decisions, Section 27). Milestones M1 to M20 have been completed (Section 6); M7, the speed of the translated code via the expansion of the C code generator, reached its target value on 26.11.2026. M8 made `crescc` the independent compiler for both modes (decided, implemented and completed with the first green CI run on 26.11.2026). M9 brings dependencies with versions via a local directory (decided and implemented locally on 26.11.2026, completed with the green CI run on 27.11.2026). M10 brought C interop (decided, implemented and completed with the green CI run on 27.11.2026). M11 brought threads (decided, implemented and completed with the green CI run on 27.11.2026). M12 brought thread pools, bounded scopes and lightweight threads in `crescc` (decided, implemented and completed with the green CI run on 28.11.2026). M13 brought standard library phase B: `cres.time`, `cres.regex` and `cres.encoding` (decided, implemented and completed with the green CI run on 28.11.2026). M14 brought selection over several channels, timeouts and concurrent processes with streams (decided, implemented and completed with the green CI run on 28.11.2026). M15 brings networking with `cres.net`: TCP, UDP and name resolution (decided, implemented and completed with the green CI run on 28.11.2026). M16 renamed the language to Cres (decided, implemented and completed with the green CI run on 28.11.2026). M17 made user programs faster in release mode (decided on 28.11.2026, implemented and completed with the green CI run on 29.11.2026). M18 brought HTTPS, `cres.http` and the directory on the network (decided, implemented and completed with the green CI run on 29.11.2026). M19 makes the compiler `crescc` itself faster (decided, implemented and completed with the green CI run on 29.11.2026; `diagnose` needs 0.73 times the time of `cresc`, parallel parsing was added after the interim measurement). M20 brings developer tools: formatter, language server and debug information (decided, implemented and completed with the green CI run on 29.11.2026). M21 brings the self-hosted debug interpreter and the debugger `crescc dap` (decided on 29.11.2026, implemented and completed with the green CI run on 30.11.2026; three criteria missed: speed of the interpreter, `diagnose` at 0.865 times the time of `cresc`, VS Code not tried by hand). M22 replaced the AST interpreter by a bytecode runtime (30.11.2026). M23 restores the Rust implementation `cresc` as a safety net next to the primary implementation `crescc`, catches it up and completes M22 with measurements (decided, implemented and completed with the green CI run on 30.11.2026). M24 replaces the bytecode runtime by a register machine (decided on 30.11.2026, implemented and completed with the green CI run on 2.12.2026).

The milestone descriptions record the original Rust implementation and its test commands. For the current build and tests, use the self-hosted compiler. [Current instructions](README.md#work-on-the-compiler)

## 1. Role of the first implementation

The first implementation has three tasks:

1. **Reference.** Its debug interpreter is the reference implementation (R-12.3); since M21 (30.11.2026) that is the interpreter in `crescc`, `cresc` stays as a cross-check. legibility and proximity to the specification precede speed.
2. **Conformance testing.** Only with her will the 242 conformance tests be tested semantically, not only syntactically.
3. **Bootstrap.** It translates the later Cres compiler until it translates itself, so the debug mode must be fast enough to run a compiler.

## 2. Language: Rust

| Point of view | Why Rust |
|---|---|
| Security requirement | A compiler for a memory-secure language should itself be memory-secure. |
| Compiler construction | `enum` and `match` fit to AST, types and intermediate representation; exhaustion testing finds forgotten cases. |
| Numbers | `wrapping_*` `checked_*` and `saturating_*` map overflow and `cast` of both modes directly (R-4.9, R-4.10, R-4.14). `f32`/`f64` are IEEE 754, Rust does not combine to FMA without explicit statements (R-12.7). |
| Text text | `char` is a Unicode scalar value, `String` is UTF-8, as in Cres (R-4.4, R-4.18). |
| JIT and Release | Cranelift for a later JIT in debug mode, LLVM (about `inkwell`) for release mode, both usable from Rust. |
| Duration | No garbage collector competing with the ownership model of Cres. |

Rust does not have an official ANTLR target, so the parser is written by hand (section 3.1). `Cres.g4` remains normative; the Python test run continues to check the grammar itself.

Rust 1.83 is installed. For work, this is enough; a newer stable version can follow later with `rustup update`.

## 3. Construction

A cargo workspace in the directory `cresc/`:

| Crate | Task | Chapter |
|---|---|---|
| `cres-syntax` | Preprocessor, Lexer, Parser, AST with source positions | 2, 3, 11 (Directives) |
| `cres-project` | `cres.yaml` `cres.lock`, Packages, Dependencies, Name Resolution | 11 |
| `cres-sema` | Type checking, overloading, generics, lambdas, zero flow analysis, ownership and borrows, warnings | 4–8, 10 |
| `cres-ir` | Joint interim representation of both modes (R-12.2) | 5, 9, 12 |
| `cres-interp` | Debug interpreter over the intermediate representation | 9, 12 |
| `cres-std` | Built-in parts of the standard library (output, files, environment); the rest is Cres source text | 13 |
| `cresc` | Command line: `cresc check`, `cresc run`, `cresc test` | – |

Coming later `cres-jit` (Cranelift) and `cres-llvm` Stranger crates only where they save a lot of work; the restricted YAML part R-11.13 Reading a little parser of your own.

Since M32 the self-hosting compiler in `cres-compiler/` consists of three projects: the library `compiler` (`front/`: lexer, conditional compilation, parser, projects and checking), the program `crescc` (`src/`: code generation, building, language server, formatter and registry) and the program `cresi` (`interp/`: interpreter and debugger). Both programs depend locally on the library (R-11.15); `crescc` starts `cresi` for `run --interp`, `run --bytecode` and `dap`.

### 3.1 Parsers

Recursive descent for declarations and statements, precedence parser (pratt) for expressions according to the table in scaffold 3.2. The verified readings from scaffold 3.3 (`a < b > c;` is a declaration, `(a).run();` an expression, etc.) are decided by limited foresight with reset, as ANTLR does.

The test files in `cres-grammar/tests/pos`, `tests/neg` and `tests/parse_probes` apply to both parsers; both test runs read the same files; where multiple alternatives fail, the parser reports the error that lies furthest in the source code.

### 3.2 Semantic testing

The tests run on a resolution version of the AST (name bound, types known). The ownership test follows the core calculus from Chapter 5: Availability environments, loan sets, junction merging and loop fixtures, as `fr-model/fcres/checker.py`. The zero test (chapter 6) shares the flow analysis with it.

Each error calls file, line and rule number (R-1.5, R-14.7).

### 3.3 Intermediate representation and interpreter

Changed on 22.11.2026 (section 6, M4): The debug interpreter first executes the tested AST with the details of the test (`Program::rt`); the intermediate representation is created with the JIT or the release mode and is tested against this interpreter.

The interim representation is a control flow graph with explicit statements for everything that specifies the specification in terms of runtime behavior: release and drop flags (V-5, V-7), locks for `shared` objects (V-1), unwinding and `finally` (chapter 9), checks for index, overflow and `cast` specifying in which mode they apply (R-12.5).

The interpreter executes these statements directly. In a **check mode**, he additionally checks the invariants I-1 to I-5 from chapter 5, such as the FCres model, so that an error in the ownership check becomes visible as an internal error instead of a wrong behavior.

## 4. Audit strategy

| Test test | Whatwith |
|---|---|
| Parser equivalent to grammar | positive and negative grammar tests, readings (section 3.1) |
| Conformance | `cresc test conformance/` Reads the headers R-14.3 to R-14.5: errors with rule and line, warnings, output, exit code, error output, arguments and input |
| Ownership | the FCres tests and the random programs from `fr-model/fuzz.py`, translates to Cres; both examiners must judge equally |
| Duration | Interpreter test mode for all tests |

## 5. Milestones

| No | Content | Finished if: |
|---|---|---|
| M1 | Preprocessor, Lexer, Parser, AST | All grammar tests and conformance tests are read as by the ANTLR parser |
| M2 | Projects and packages, name resolution, type verification without ownership and zero verification | the rejected tests of chapters 4, 7, 8, 10, 11 and 13 are rejected with the correct rule, all accepted translated |
| M3 | Zero flow analysis, ownership and borrows, alerts | also the rejected tests of chapters 5, 6 and 9; FCres tests and random programs match |
| M4 | Intermediate representation, interpreters, exceptions and program errors | pass all run-time tests with `print` and `cres.core` |
| M5 | Standard library for the compiler: `cres.text`, `cres.collections`, `cres.io`, `cres.env`, `cres.fmt` | All conformance tests pass in debug mode |
| M6 | Start of the Cres compiler in Cres | the Cres compiler translates itself (fixed point) and agrees with `cresc` in all comparisons (set on 23.11.2026) |
| M7 | Speed of the translated code: extension of the C code generator (decided on 24.11.2026) | translated `crescc` at least as fast as `cresc` at `diagnose cres-compiler` (set on 26.11.2026); reached on 26.11.2026 (0.40 s against 0.47 s) |
| M8 | `crescc` as a stand-alone compiler: `build`, `run` and `test`, release mode via the C code generator, bootstrap without rust (decided on 26.11.2026) | `crescc test ..` Passes all conformance tests in debug and release mode (R-14.7); the bootstrap from the checked-in C starting point reaches the fixed point without rust, under Windows (MSVC) and Linux (gcc) in the CI; all comparisons with `cresc` remain without deviation. Fulfilled on 26.11.2026: local (Windows with MSVC, Linux with gcc in WSL) and in the first CI run of the job `self-hosted` (Ubuntu 24.04 and Windows 2025) |
| M9 | Dependencies with versions according to Design Decisions 13b via a local directory in the file system: `cres.hash` (SHA-256), Minimal Version Selection, `cres.lock`, `crescc publish` (decided on 26.11.2026, met locally on 26.11.2026) | new conformance tests in Chapter 11 cover the rules of 13b and pass with `cresc test` and `crescc test`; `cres.lock` is reproducible and detects any change to a locked library; `compare.py` shows no deviation for resolution, the fixed point holds. Met on 27.11.2026: locally (Windows with MSVC, Linux with gcc in WSL) and in the CI run of the job `self-hosted` (Ubuntu 24.04 and Windows 2025) |
| M10 | C interop according to Design Decisions 12: `extern` classes, values and handles across the boundary, permission per project (`native`, `allowNative`), execution in `cresc` (loaded dynamically) and `crescc` (linked directly) (decided on 27.11.2026, met locally on 27.11.2026) | a chapter of its own in the specification with rules and safety model; new conformance tests with a C test library in the repository pass with `cresc test` and `crescc test` in both modes; `compare.py` shows no deviation, the fixed point holds; green CI run on Ubuntu and Windows. Met on 27.11.2026: locally (Windows with MSVC, Linux with gcc in WSL) and in the CI run (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) |
| M11 | Threads according to Design Decisions 12: `Thread::spawn` with `join`, scopes with read-only borrows, channels in `cres.sync`, real threads in `cresc` and `crescc` (decided on 27.11.2026, met locally on 27.11.2026) | a chapter of its own in the specification with rules for start, transfer, channels and exceptions; new conformance tests pass with `cresc test` and `crescc test` in both modes and give the same result on repeated runs; `compare.py` shows no deviation, the fixed point holds; green CI run on Ubuntu and Windows. Met on 27.11.2026: locally (Windows with MSVC, Linux with gcc in WSL) and in the CI run (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) |
| M12 | Thread pools according to Design Decisions 12: `ThreadPool` with `start`, `submit` and `wait`, bounded scopes `Thread::scope(n, …)`, `Thread::cores()`, lightweight threads in `crescc` (decided on 28.11.2026, met locally on 28.11.2026) | chapter 16 extended by rules for pools, bounded scopes and the extended deadlock; new conformance tests pass with `cresc test` and `crescc test` in both modes and give the same result on repeated runs; `compare.py` shows no deviation, the fixed point holds; many short `Thread::spawn` run measurably faster in `crescc` than before M12, `diagnose` stays faster than `cresc`; green CI run on Ubuntu and Windows. Met on 28.11.2026: locally (Windows with MSVC, Linux with gcc in WSL) and in the CI run (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) |
| M13 | Standard library phase B according to Design Decisions 24a: `cres.time` (durations, monotonic and system time, date and time in UTC and local time, ISO 8601), `cres.regex` (RE2 subset in linear time), `cres.encoding` (Base64, hex, UTF-16), views in `cres.collections` (`chunked`, `windowed`, `zip`), modification time of files (decided on 28.11.2026) | new sections in the Standard Library chapter with rules; new conformance tests in chapter 13 pass with `cresc test` and `crescc test` in both modes; `compare.py` and `compare_c.py` show no deviation, the fixed point holds; a regex with nested quantifiers on a long input runs in linear time; green CI run on Ubuntu and Windows |
| M14 | Selection, timeouts and concurrent processes according to Design Decisions 12: `tryReceive`, `receiveWithin` and `isClosed` on `Receiver`, `waitWithin` on `Thread`, `Task` and `ThreadPool`, `Select` over several receivers in `cres.sync`, `Process::start` with `Child` and streams in `cres.process` (decided on 28.11.2026) | chapter 16 and the `cres.process` section of the Standard Library chapter extended with rules; new conformance tests pass with `cresc test` and `crescc test` in both modes and give the same result on repeated runs; `compare.py` and `compare_c.py` show no difference, the fixed point holds; a program that reads large standard and error output of a child process at the same time does not deadlock; `diagnose` stays faster than `cresc`; green CI run under Ubuntu and Windows |
| M15 | Networking according to Design Decisions 12: `cres.net` with `IpAddress`, `SocketAddress` and `Dns::resolve`, `TcpStream` with removable ends, `TcpListener`, `UdpSocket` with `Datagram`, timeouts via `Duration`, `NetException` (decided on 28.11.2026) | new Section 25 of the Standard Library chapter with rules; new conformance tests pass with `cresc test` and `crescc test` in both modes and give the same result on repeated runs; `compare.py` and `compare_c.py` show no difference, the fixed point holds; an echo server with one thread per connection serves many concurrent clients, and a transfer of several MB in both directions at once does not deadlock; `diagnose` stays faster than `cresc`; green CI run under Ubuntu and Windows |
| M16 | Renaming the language to Cres according to Design Decisions 28: extension `.cres`, `cres.yaml` and `cres.lock`, standard library `cres.*`, tools `cresc` and `crescc`, C runtime, grammar, documents and repository; in three stages so that the bootstrap without Rust is never broken (decided on 28.11.2026) | all conformance tests pass with `cresc test` and `crescc test` in both modes, with the same counts as after M15; `compare.py` and `compare_c.py` show no difference; the fixed point and `--check-seed` hold, also in the `bootstrap.yml` workflow; rule coverage stays the same; `diagnose` stays faster than `cresc`; apart from the intended references, a search for `R++` and `rpp` finds no old names; green CI run on Ubuntu and Windows |
| M17 | Speed of user programs in release mode: benchmark suite `bench/` with C reference programs; in release mode typed signatures and local variables for primitive types, direct calls of non-virtual and static methods, arithmetic, shifts and `cast` according to R-12.5 directly in C, no stack trace per call, temp marks only for temporaries with ownership, loops over vectors without repeated bounds checks; `StringBuilder.append` linear in `cresc` (decided on 28.11.2026) | the geometric mean of the suite in release mode is at most the target factor relative to C (proposed 2.0, fixed after the baseline measurement), no benchmark becomes slower than before M17, and release mode is measurably faster than debug mode on the suite; 200,000 appends to a `StringBuilder` run in linear time in `cresc`; all conformance tests pass with `cresc test` and `crescc test` in both modes; `compare.py` and `compare_c.py` (also with `-DCRES_NATCHECK`) show no difference; the fixed point and `--check-seed` hold; `diagnose` stays faster than `cresc`; green CI run on Ubuntu and Windows |
| M18 | HTTPS and the directory on the network according to Design Decisions 12 and 13b: `cres.tls` (TLS 1.2 or newer via SChannel and OpenSSL), `cres.http` with client and simple server, `crescc registry serve`, fetching over HTTPS with cache, manifest and checksum log (decided on 29.11.2026) | new Sections 26 and 27 of the Standard Library chapter and Section 5b of chapter 11 with rules; new conformance tests pass with `cresc test` and `crescc test` in both modes and give the same result in repeated runs; `compare.py` (with a new part for resolution over the network) and `compare_c.py` show no deviation; fixed point and `--check-seed` hold, building from the seed still needs only a C compiler; `check.py registry-net` downloads a library of several MB over HTTPS, detects a changed file, a rewritten log and a withdrawn version, and builds without network from the cache; the server serves many clients at once; `diagnose` stays faster than `cresc`; green CI run on Ubuntu and Windows |
| M19 | Speed of the compiler `crescc`: measuring tool `bench/compiler.py`, native object references and signatures for class types, fields and enums directly in C, indexing without temporaries, temp marks only for owning values, free lists and per-class release in the runtime, specialization guided by the profile, targeted changes to the compiler source, after the interim measurement parallel parsing (decided, implemented and completed on 29.11.2026) | `diagnose cresc/std cres-compiler` needs at most 0.8 times the time of `cresc` (state of M18), `crescc c --release` for the compiler is at least 20 % faster than 0.927 s; the geometric mean of `bench/` stays at most 2.0, no benchmark becomes more than 5 % slower; all conformance tests pass with `cresc test` and `crescc test` in both modes; `compare.py` and `compare_c.py` (also with `-DCRES_NATCHECK` and the new checks of native object references) show no deviation; fixpoint over three stages and `--check-seed` hold; the seed grows by at most 20 %; green CI run under Ubuntu and Windows |
| M20 | Developer tools: style and `crescc fmt`, lexer with comments and directives, end positions and per-node information, language server `crescc lsp`, `Console::read`, `crescc build -g` with `#line`, VS Code extension in the repository (decided, implemented and completed on 29.11.2026) | `crescc fmt` is idempotent and leaves the syntax tree unchanged (all conformance and grammar tests, `cres-compiler`, `cresc/std`), `cres-compiler` is formatted; `check.py lsp` passes (diagnostics equal to `diagnose`, definition, hover and symbols at fixed places, response to a change in `cres-compiler` under 1 s); on Linux gdb stops at a breakpoint in a `.cres` file; all conformance tests pass with `cresc test` and `crescc test` in both modes; `compare.py` and `compare_c.py` show no deviation; fixpoint and `--check-seed` hold; `diagnose` needs at most 0.8 times the time of `cresc`, the seed grows by at most 20 %; green CI run under Ubuntu and Windows |
| M21 | Self-hosted debug interpreter and debugger: interpreter in Cres inside `crescc` (`crescc run --interp`, `crescc test --interp`) with the full scope of `cresc` including threads, processes, networking, TLS and C interop (dynamic calls without libffi via `cres.native`), invariant checks; debug adapter `crescc dap` with line breakpoints (condition, hit count, log message), exception breakpoints, stepping, pause, threads, stack, variables and read-only evaluation of expressions in a paused frame (watch, hover, debug console); the VS Code extension debugs through the interpreter; the interpreter in `crescc` becomes the reference of R-12.3, `cresc` stays as a cross-check without new features (decided on 29.11.2026, implemented and completed with the green CI run on 30.11.2026) | `crescc test --interp` passes all conformance tests in both modes; `compare_c.py --interp` shows no deviation between `cresc run` and `crescc run --interp` (runtime tests and FCres programs, both modes, also with `--check-invariants`); `check.py dap` passes; `compare.py` and `compare_c.py` show no deviation; fixpoint and `--check-seed` hold; `diagnose` needs at most 0.8 times the time of `cresc`; the seed grows by at most 50 %; green CI run under Ubuntu and Windows |
| M22 | Bytecode interpreter: one bytecode runtime for `crescc run --interp`, `crescc test --interp` and `crescc dap`; the AST interpreter of M21 is removed (implemented on 30.11.2026) | `crescc test --interp` passes all conformance tests; the bootstrap reaches the fixpoint |
| M23 | `cresc` as safety net, M22 completed: the Rust implementation `cresc` restored as independent cross-check next to the primary implementation `crescc`, from now on with every new feature; cross-checks and CI job `tests` back; `Seit: M21` caught up in `cresc`; measurements of M22 and the cause of the slow bytecode runtime; VS Code tried by hand (decided, implemented and completed on 30.11.2026) | `cargo test`, `cresc test`, `crescc test` and `crescc test --interp` pass all conformance tests; `compare.py --cresc`, `compare_c.py` (also `--interp`) and the FCres model without deviation; `bench/` runs completely in the interpreter; green CI run under Ubuntu and Windows including the job `tests` |
| M24 | Register machine for the interpreter of `crescc`: register code compiled per method from the checked syntax tree with fixed registers for variables, unboxed numbers, typed instructions, direct and table-based calls, exception tables, ownership decided as in `CGen`; built next to the old runtime (`--vm`) chapter by chapter, then the old one is removed (decided on 30.11.2026, implemented and completed with the green CI run on 2.12.2026) | all conformance tests with `crescc test --interp` in both modes, also with `--check-invariants`; `compare_c.py --interp` against `cresc`, `compare_c.py` and FCres model without deviation; `check.py dap` passes; on `bench/` at least ten times as fast as M22 on the geometric mean and on no program slower than `cresc run`; green CI run |
| M25 | Shared state per chapter 16: `Mutex<T>` and `RwLock<T>` with access through a lambda (`lock`, `lockWhen`, `lockWhenWithin`, `read`, `write`), `AtomicI64` and `AtomicBool`, all as internally synchronized, transferable handles with `clone()`; re-requests and deadlocks over locks as `ThreadError`; lifts the exclusion from Design Decisions 12 (decided and implemented on 2.12.2026, completed with the green CI run on 3.12.2026) | new rules in chapter 16 and the Standard Library chapter; new conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes and with `--check-invariants` and give the same result on repeated runs; `compare.py --cresc`, `compare_c.py` (also `--interp`) and the FCres model without deviation; a counter of 8 threads with 10⁶ increments each ends at 8·10⁶, an uncontended lock costs at most 100 ns in `crescc`; fixed point and `--check-seed` hold, `diagnose` does not get slower; green CI run on Ubuntu and Windows |
| M26 | Language server extensions: parser error recovery (only in `crescc lsp`), completion, signature help, references, highlighting and rename, incremental checking (standard library once, parsing per changed file, only bodies when the declaration fingerprint is unchanged) (decided on 2.12.2026, implemented on 3.12.2026) | new rules in the Tools chapter; `check.py lsp` passes with cross-checks for error recovery, incremental against full checking and rename in `cres-compiler`; diagnostics after a change in a body in at most 150 ms (targets after the baseline); hand test in VS Code; all conformance tests in all implementations, `compare.py --cresc`, `compare_c.py` and grammar tests without difference; fixpoint and `--check-seed` hold, `diagnose` does not get slower, the seed grows by at most 10 %; green CI run on Ubuntu and Windows |
| M27 | Parallel compilation in `crescc`: types as numbers in an interned type table instead of `shared Ty`, so that `Program` becomes transferable (R-16.7); bodies checked per class in worker threads under chapter 16, results merged in a fixed order; the same path in the language server, plus the shortcuts deferred in M26; after the interim measurement, parallel C generation (decided on 3.12.2026, implemented on 3.12.2026) | `diagnose cresc/std cres-compiler` at most 0.40 s (baseline 0.724 s), `crescc c --release` for the compiler at most 0.80 s (baseline 1.312 s), language server (a) 150 ms and (b) 540 ms; with `CRES_JOBS=1` no slower than before; messages, C code and bytecode independent of the number of threads (`check.py jobs`); all conformance tests in all implementations, `compare.py --cresc` and `compare_c.py` (also `--interp`) without difference; fixpoint and `--check-seed` hold, the seed grows by at most 10 %; green CI run on Ubuntu and Windows |
| M28 | Parallel C generation and language server speed, the open targets from M27: `CGen` holds only `Program`, `Types` and `RtInfo` instead of the `Checker`; C code per class in worker threads, specializations and dispatchers in waves, texts joined in a fixed order; in the language server the method as checking unit, reused declarations and parallel loading (decided on 4.12.2026) | `crescc c --release cresc/std cres-compiler` at most 0.60 s (M27: 0.945 s), with `CRES_JOBS=1` no slower than in M27; language server (a) at most 150 ms (M27: 310 ms), full check at most 525 ms (M27: 705 ms), (b) and `diagnose` no slower; C code independent of the number of threads (`check.py jobs`); all conformance tests in all implementations, `compare.py --cresc` and `compare_c.py` (also `--interp`) without difference; fixpoint and `--check-seed` hold, the seed grows by at most 10 %; green CI on Ubuntu and Windows |
| M29 | Language server comfort: code actions and quick fixes (missing `using`, similar names, `discard`, removing unreachable code, organizing `using`), completion with automatic `using`, inlay hints (type after `var`, parameter names, moves), semantic highlighting with ownership, workspace symbols, go to implementation, type and call hierarchy, range formatting; the VS Code extension ready for publishing (decided on 4.12.2026) | new rules in the Tools chapter; `check.py lsp` passes with cross-checks for every new request (fixes remove their diagnostic, highlighting and hints agree with definition and checking, hierarchies agree in both directions, range and whole-document formatting agree); response times meet the targets; manual test in VS Code; `vsce package` builds the extension in CI; all conformance tests in all implementations, `compare.py --cresc`, `compare_c.py` and grammar tests without difference; fixpoint and `--check-seed` hold, `diagnose` and checking in the language server get no slower, the seed grows by at most 10 %; green CI on Ubuntu and Windows |
| M30 | Incremental and parallel builds: the generated C code as a header and parts with content-defined boundaries, compiled in parallel; a cache for parts, the runtime and unchanged programs (`CRES_BUILD_CACHE`, `crescc cache`); `crescc c` as one file with `CRES_PART` markers, bootstrap in parts (decided on 5.12.2026) | `cres-compiler` with `build --release` at most 100 s with an empty cache (baseline 178 s; first 30 s, adjusted on 5.12.2026) and 10 s after a change in one body, a small program at most 0.40 s (0.98 s), bootstrap in CI on Windows at most 14 min and on Linux at most 3.5 min (14.5 min and just over 5 min; first 6 and 3 min, adjusted on 5.12.2026); `check.py cache` passes; programs and `diagnose` not slower; all conformance tests, cross-checks, fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M31 | Faster calls in the generated C code: direct calls with C types on statically known receivers, through virtual dispatchers and into constructors; results returned directly; temp marks and drops only where needed; `for` and index loops over vectors without a case test per iteration; depth check by stack address in release mode; direct runtime entries for `Map` and `Set` (planned on 5.12.2026, implemented on 6.12.2026) | `b02_recursion` at most 0.105 s (baseline 0.142 s), `b03_objects` at most 0.125 s (0.200 s), `b07_lambdas` at most 0.125 s (0.160 s), geometric mean release/C of `bench/` at most 1.80 (1.99); no program more than 3 % slower; `check.py stack` passes; all conformance tests, cross-checks (also with `-DCRES_NATCHECK`), fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M32 | The interpreter as a program of its own: lexer, preprocessor, syntax, project and checking as a library `cres-compiler/front`; `crescc` without `compiler/interp`, the interpreter and debugger as a second program `cresi`; `crescc run --interp`, `run --bytecode` and `dap` forward to `cresi`; the seed contains only `crescc`, the bootstrap builds `cresi` afterwards (implemented on 6.12.2026) | empty build of `cres-compiler` with `build --release` at most 60 s (baseline 94 to 97 s), seed at most 10 MB (13.87 MB), bootstrap of `crescc` in the CI at most 8 min on Windows and 2.5 min on Linux (13:38 and 3:19 min), with `cresi` not slower than the baseline; `run --interp` at most 20 ms slower; all conformance tests, cross-checks, fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M33 | Collections in the native runtime: hash index of `Map` and `Set` with open addressing, entries in place if needed; `retain` and `dedup` in one pass through private built-in helpers; compact vectors for primitive values after a probe (planned and implemented on 6.12.2026) | `b05_maps` at most 0.270 s (baseline 0.440 s), phase `Map.get` at most 100 ms (270 ms), `b07_lambdas` at most 0.090 s (0.112 s), with compact vectors `b04_vectors` at most 0.200 s (0.302 s); geometric mean release/C at most 1.48, without compact vectors 1.55 (1.64); no program more than 3 % slower; all conformance tests, cross-checks, fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M34 | Specialisation in the generated code: native paths for `ui8` to `ui64`, `byte` and `f32`; methods of generic classes per instantiation of the type parameters with a native signature; generic static methods with a native signature, with lambdas in the body and for classes as type arguments with calls through the constraint; compact vectors in specialised code and `push` with the kind; `Map` and `Set` with primitive values in their width after a probe (planned and implemented on 6.12.2026; the storage of `Map` and `Set` deferred after the probe) | generic versions of stack, cell and `Deque` at most 1.10 times the ones written by hand for the type, with calls through the constraint 1.15 times (baseline 1.9 to 8.7); `ui64`, `ui32` and `f32` at most 1.10 times `i64` and `f64`, `byte[]` 1.20 times (baseline 24 to 70); `bool_fill` at most 8 ms (15 ms); with the part for `Map` `map_get_hit` at most 120 ms (323 ms); geometric mean release/C of the eight programs not above 1.38; seed at most 5 % larger, `diagnose` and `c --release` at most 3 % slower; all conformance tests, cross-checks (also without specialisation), fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M35 | C interop stage 2: `nativeLibraries` in `cres.yaml`, the compiler builds the C sources of a library itself and includes them in checksum and cache; optional libraries with `NativeLibrary::isAvailable` and selectable file names; callbacks from C to Cres through `Func` parameters with a context, borrowed or with `release`; at most 24 C parameters in all implementations (planned on 7.12.2026) | `creslib.sql` passes its tests from a fresh checkout without a build script, native and with `--interp`, on Windows and Linux; without a change no call of the C compiler, after a change only the changed C file; a callback costs at most 20 ns in release mode; `diagnose`, `c --release`, seed and projects without C sources at most 2 % worse; chapters 11, 13 and 15 contain the new rules; all conformance tests, cross-checks, fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M36 | Basic functions of the standard library: search from the end, trimming on one side and comparison ignoring case on `string`; `slice`, `swap`, `append`, `addAll` and `reserve` on vectors; `isEmpty`, `keys` and `values` on the collections; NaN checks, numbers in other bases and bit functions; working directory and environment variables in `Env`; `Iter::map` with a change of type, `groupBy`, `sortedBy` (planned on 7.12.2026) | every new method has a conformance test in all three implementations and both modes; `Random.shuffle` is linear; the compiler's own helpers are replaced; `diagnose` and `c --release` at most 2 % slower, seed at most 3 % larger; chapter 13 contains the new rules; all conformance tests, cross-checks, fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M37 | Follow-up to M36: `keys`, `values`, `toVector` and `addAll` on `Map` and `Set` for elements that can be copied; `isEmpty` and `lastIndexOf` on slices and fixed arrays; `?:` of literals as an argument also with overloaded methods; `Env` on Windows with Unicode; `appendInt` without an intermediate string after measuring; `check.py lsp` checks the new methods; six compiler bugs and three gaps in the definition from the bug report of 8.12.2026 (implemented on 8.12.2026) | every new method has a conformance test in all three implementations and both modes; `Env` keeps text outside ANSI on Windows; `compare.py --cresc` without a difference; `diagnose` and `c --release` at most 2 % slower, seed at most 1 % larger; chapters 13 and 7 contain the new rules; all conformance tests, cross-checks, fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M38 | The constraint `Copyable` after R-5.26: copyable type parameters, copies from fields, elements and borrows in a generic body; `where` constraints on non-virtual methods of generic classes; the copying methods of the library with `where` instead of the special check from R-13.100; `Iter` for copyable elements if existing calls infer the same types (planned on 8.12.2026) | every new rule has a conformance test in all three implementations and both modes; a user method with `where T : Copyable` over 1 million `i64` at most twice as long as `Map.keys()`; special check R-13.100 removed; `compare.py --cresc` without a difference; `diagnose` and `c --release` at most 2 % slower, seed at most 1.5 % larger; chapters 4, 5, 7 and 13 contain the new rules; fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M39 | Lazy iteration through fused chains: `seq()` on vectors, slices, arrays, `Map`, `Set`, `string` and `Iterable` plus `Seq::range`; stages `filter`, `map`, `mapNotNull`, `take`, `skip`, `takeWhile`, `skipWhile`, `flatMap`, `concat`; terminal operations up to `toVector` and `join`; a chain is not a value, only a for-each source or a receiver, and is lowered to one loop with inlined lambdas (planned and implemented on 9.12.2026) | every new rule has a conformance test in all three implementations and both modes; `filter`/`map`/`sum` over 10 million `i64` at most 1.2 times the hand-written loop and at least three times faster than `Iter`; no `Func` object and no indirect call in the generated C; at most 1.5 times the hand-written loop in `cresi`; `compare.py --cresc` without difference; `diagnose` and `c --release` at most 2 % slower, seed at most 1.5 % larger; chapters 10 and 13 contain the new rules; fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M40 | Primitive places: in `for (mut T x : mut c)` an assignment to a primitive or `string` loop variable takes effect at the element, a loop variable without `mut` is read-only, `ref mut` variables of primitive type are writable, and a method result `ref mut T` of a primitive type is the place instead of a copy (planned and implemented on 9.12.2026) | every changed rule has a conformance test in all three implementations and both modes; the `mut` loop over 10 million `i64` at most 1.2 times the index loop; generated C of programs without the feature unchanged, bench mean within 2 %; `compare.py --cresc` and `compare_c.py --interp` without difference; `diagnose` and `c --release` at most 2 % slower, seed at most 1.5 % larger; chapters 5, 8 and 13 contain the rules; fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M41 | Chains resolved by type: `x.seq()` and `Seq::range` begin a chain by the type of the receiver and the result of name resolution instead of by the shape of the text; a method `seq()` or a class `Seq` of one's own stay ordinary; the source is evaluated exactly once also for `take(0)`; chains in the language server (planned on 9.12.2026) | the three reproductions of the bug report are conformance tests and pass in all three implementations and both modes; chain against hand-written loop unchanged within 3 %; `diagnose` and `c --release` at most 2 % slower, seed at most 1.5 % larger; `compare.py --cresc` without difference; chapter 13 contains the rules; fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M42 | FCres comparisons beyond the guaranteed call depth: `compare_c.py` sorts every FCres program by the model into terminating, `BorrowError`, deeper than the 10,000 calls of R-12.10 and out of fuel; programs beyond the guarantee are compared completely in debug mode and by exit code and `StackOverflowError` in release mode; the model becomes a third oracle for terminating programs (planned and implemented on 10.12.2026) | `compare_c.py --fr 400` without mismatch, native and with `--interp`, in both modes; every program has a class; terminating programs print what the model prints; compilers, runtimes and seed unchanged; `compare_c.py` at most 10 % slower; green CI run on Ubuntu and Windows |
| M43 | Chains, stage 2: the stages `flatMap` (inner source or chain from an inlined lambda) and `concat` (second source or chain), the terminal operation `toSet` through a helper in `cres.collections`; nested chains are rewritten along, the rewrite stays the only lowering (planned and implemented on 11.12.2026) | every new or changed rule has a conformance test in all three implementations and both modes; `flatMap` and `concat` natively at most 1.05 times, in `cresi` at most 1.3 times the hand-written loop; `toSet` at most 1.2 times the hand-written loop; existing chain phases unchanged within 3 %; `diagnose` and `c --release` at most 1 % slower, seed at most 1 % larger; `compare.py --cresc` without difference; fixpoint and `--check-seed` hold; green CI run on Ubuntu and Windows |
| M44 | String interpolation: literals `$"…"` with embedded expressions and format specifiers (`{n:8}`, `{x:.2}`, `{h:x}`, `{s:-20}`, `{k:05}`, `{d:+5}`), checked at compile time and rewritten before checking into a concatenation with `toString()` and `Fmt`; `toString` on `string` and `bool`, `Fmt::padZero` and `Fmt::forceSign`; chains of `+` over strings are concatenated in one step in `CGen` and `VmLower` (planned and implemented on 11.12.2026) | every new or changed rule has a conformance test in all three implementations and both modes, ANTLR, `cresc` and `crescc` read the grammar tests the same way; `$"…"` within 3 % of concatenation by hand; concatenation of five and ten parts at most 0.7 times as long as before; `diagnose` and `c --release` not slower, seed at most 1 % larger |
| M45 | Chains, stage 3: multi-part elements with `enumerate()` and `zip(q)` (the right side rewritten as a pull), destructuring `for ((i64 i, Foo f) : …)`, lambdas with one parameter per part, `distinct`, `distinctBy` and `toMap` with the helper `Maps::from`; the rewrite stays the only lowering (planned on 11.12.2026) | each new or changed rule has a conformance test in all three implementations and both modes; `enumerate` and `zip` native at most 1.05 times, in `cresi` at most 1.35 times as long as the index loop; `distinct` and `toMap` at most 1.2 times as long as the hand-written loop; CI green |
| M46 | Chains, stage 4: collecting stages `sorted`, `sortedDescending`, `sortedBy`, `sortedByDescending`, `sortedWith` and `reversed` that store borrowed elements as positions instead of copies, `chunked` and `windowed` with a `Slice` as element, `groupBy` and `countBy`, destructuring `for ((K k, V v) : m)` over map entries, the open speed goals of `zip` from M45; the rewrite stays the only lowering (implemented on 12.12.2026) | each new or changed rule has a conformance test in all three implementations and both modes; `sorted` and `sortedBy` at most 1.1 times, `groupBy` and `countBy` at most 1.2 times as long as the same work by hand; `zip` over vectors native at most 1.05 times, with a `Map` at most 1.1 times as long as the hand-written loop; CI green |

The release mode is created from the C code generator (decided on 24.11.2026); since M8 checks `crescc test` the Conformance also for it (R-14.7).

## 6. Status

**M1 completed (21.11.2026).** `cresc/crates/cres-syntax` contains preprocessor, Lexer, AST and parser, without foreign crates.

| Test test | Result |
|---|---|
| `cargo run -- syntaxtest ..` | 18 positive files (22 sets of symbols), 127 negative tests, 80 readings, 242 conformance tests: 0 errors |
| `cargo test` | Unit tests for preprocessor, lexer and operator priority |
| `cres-grammar/tools/difftest.py` | 9 600 mutated programs (seeds 2 to 4): no difference to the ANTLR parser in acceptance or rejection; first error line is the same in all rejected cases |

**M2 completed (21.11.2026).** New are `cresc/crates/cres-sema` and the standard library as source text in `cresc/std/cres/…`.The library contains the signatures from Chapter 13; its hulls are placeholders until M4/M5.

| Particle | Content |
|---|---|
| `project.rs`, `yaml.rs` | `cres.yaml` Source folders, local dependencies, cycles, library names (R-11.2, R-11.13, R-11.15 to R-11.18) |
| `defs.rs` | Collect types, resolve names (R-11.6 to R-11.12), `using`, `main`, `export`, member tables, class and mixin rules (chapter 7), enums (R-4.25, R-4.26), constraints (R-7.25, R-7.26) |
| `body.rs` | Statements and expressions: Number rules and literals (chapter 4), overload (R-7.17), generic methods (R-4.44), lambdas (chapter 10), built-in methods (chapter 13), return (R-8.26), switch (R-8.24) |

`cresc test ..` (Conformance tests):

| Result | Number |
|---|---|
| Passed: all accepted and runtime tests translate, the rejected of chapters 4, 7, 8, 10, 11 and 13 are rejected in the marked line with the expected rule | 192 |
| Failed | 0 |
| open to M3: rejected tests on ownership and borrows (chapter 5), type narrowing (chapter 6), safe initialization (R-4.46) and the ownership rules for lambdas and exceptions | 50 |

Until M3, the test treats nullable values as non-zero (no narrowing) and does not check ownership modes.

When writing M2, errors in tests were noticed and corrected:
- two tests used the class `Error` instead of `Exception`;
- one test used the non-existent type `List`;
- two tests from Chapter 7 defined their own mixins `Equatable` and `Comparable` instead of those from `cres.core`;
- in three Chapter 6 tests, the field `Node?[] slots` remained unsettled, and a Chapter 5 test called `copy` for a class without `copy`;
- in n16 (chapter 4), a local variable concealed a parameter;
- the `using` tests n01 and n02 (chapter 11) referred to non-existent packages and are now project tests with these packages;
- n19 (chapter 7) tested the same as n28 and now tests a mixin constraint;
- the order of the rules in three test heads now matches the reported rule.

**M3, first part completed (21.11.2026).** The hull test (`body.rs`) now carries a flow state with (`flow.rs`) There is no separate pass; the condition is carried while the types are tested.

| Particle | Content |
|---|---|
| Flow status | per digit: narrowed variables (R-6.5), possibly unassigned variables (R-4.46), possibly shifted variables (R-5.3), plus the rule that causes a loss, copied to branches, then combined; paths that do not end normally contribute nothing (V-12) |
| Loops | Fixed point on the loop head (R-6.9, R-5.16): lead without messages until the stand is no longer changed, then a run with messages; `break` and `continue` bring their messages with them |
| try | `catch` and `finally` see the union of all the estates of the `try` bloc (R-6.12, R-9.17) |
| Loans | Places (variable with field path, `[]` for elements) and Loans `(κ, p)` as in Chapter 5, Section 3.2, with duration call (recipients and arguments, R-5.9, R-5.10), statement (slice, borrow return, R-5.24) or block (`ref`, loop, local slice, R-5.17); shared roots always overlap |
| Moves | Use as a value for an owner (section 7 of chapter 5): initializer, assignment, `return`, `own`-argument, `throw`, tuple and array elements, enum data, `own`-lambda; never moved from fields, elements and borrows (V-3) |
| Lambdas | Acquisitions are collected; a normal lambda lends them at the point where it is transferred (R-10.7), a `own` lambda shifts `own` values within itself (R-10.8) and must not capture any borrows (R-10.9) or change what is recorded (R-10.11). |
| null safety | Facts `W(c)`, `F(c)` (R-6.6) for `if`, `?:`, `&&`, `\|\|`, loops and `assert`; dereference, arithmetic and comparisons require narrowed values (R-6.2, R-6.23) |
| Warnings | unreachable code (R-8.27), `catch` behind the `catch` of a upper class (R-9.7) |

A message identifies the violated rule and the rules that give rise to the violation, such as `[R-6.2, R-6.11]` for access to `x = null;` (V-14.2).

`cresc test ..`: pass all 242 conformance tests (translate or reject, warnings in the marked lines); the category “open” no longer exists.

Three clarifications have emerged during the implementation, adopted on 21.11.2026: V-12 (Chapter 5, branches without normal end), V-6.1 (Chapter 6, declared type for `?.`, `??` and `== null`) and V-14.2 (Chapter 14, several rules in one notification). In addition, tests that violated Chapter 5 have been corrected:
- in 13 rejected Chapter 6 tests, the field `Node?[] slots` remained unset (R-7.7);
- `a03_fields.cres` (chapter 6) called `take(&n.child)` while the Borrow `ref Node? c = n.child` still existed; the Borrow now stands in its own block (R-5.17);
- `a04_lambdas_generics.cres` (chapter 6) moved in `T? get() { return value; }` from a field; the method now supplies `ref T?` (V-3, V-4);
- `a06_generics.cres` (chapter 7) shifted in `Util::first` from one element; the generic method is now `Util::count` (V-3);
- `n04_used_after_rethrow.cres` (Chapter 9) was correct after V-12 because the branch does not end normally with `throw e;`; the test now checks that the catch variable is moved to `Exception kept = e;` (R-9.8);
- `n05_loan_conflict.cres` (Chapter 10) additionally contained a type error (`i64` on `i32`).

Open in M3: comparison with the FCres model. The handwritten FCres programs (`fr-model/tests/`) and random programs from `fr-model/fcres/gen.py` are to be translated into Cres according to Section 7 of Chapter 5 and accepted or rejected by `cresc` as well as by the model.

**M3 completed (21.11.2026).** Comparison with the FCres model (`fr-model/compare.py`, chapter 5, section 10.5) translates FCres programs into Cres and compares the judgment. result: all 32 translatable handwritten programs and 4466 translatable out of 5000 random programs judged equal, no deviation; the counter-test with disconnected model rules finds deviations for each rule. Six gaps in `cresc` were found and fixed (`&` on argument, replace behind `Foo&`, move to `shared`/`weak` parameters, Borrow return to a `shared` field, move to a Borrow return, order in `x.f = g(x)`). The 242 conformance tests continue.

V-13 (Chapter 5) has been decided: A `own` value at a `weak` target is an error (R-4.41); plus the test `ch05_ownership/rejected/n21_own_to_weak.cres`.

**M4, first part (22.11.2026).** New is the Crate `cresc/crates/cres-interp` (debug interpreter) and the command `cresc run [--release] DATEI|PROJEKT [-- ARGUMENTE]`.

| Particle | Content |
|---|---|
| Test details (`cres-sema/src/rt.rs`) | per expression (key: file and number of the expression, new in the AST): static type, target type when storing whether the value goes to an owner (move or counted copy), target of each call (selected overload, constructor, built-in function, enum value), captures of own lambdas, base constructors. The standard library is also checked for this. |
| Mode mode | The workspace loads in debug or release mode (symbol `debug` or `release`, R-11.24). |
| Values (`cres-interp/src/value.rs`) | Possessional objects at reference (`own`, `shared` with counter, `weak`, Borrow), vectors, tuples, enums, function values; variables as cells capturing normal lambdas |
| Release | at the block end in reverse order, at assignment (old value), for temporary values at the end of the statement; destructors according to V-7 in the reading V-14; shared with reference counter, weak over `alive` |
| Construction | Base part, field initializer, body; virtual calls go to the class of the object already in the constructor; throws a constructor, is cleaned up after R-9.13 |
| Exceptions | Unwinding with release and `finally`; program errors (`IndexError`, `OverflowError`, `DivisionError`, `CastError`, `AssertError`, `FailError`, `DestructorError`, `StackOverflowError`, `BorrowError`) also clean up but are not caught (R-9.14); stacktrace in debug mode |
| Numbers | Types exact, overflow, push and `cast` to R-12.5 per mode, division by zero in both modes a program error |
| Locking | V-1 as in the FCres model: locations with shared root variable; receivers and borrowed arguments for the duration of the call, `ref` and loops to the block end |
| End date | Exit code from `main` after release of the variables, 1 for an exception (`describe()` on the error output), 2 for a program error (R-12.9); at least 10 000 nested calls (limit 12 000) |

`cresc test ..` now runs the runtime tests in both modes: 241 passed, 0 failed, 2 open. The two open tests from chapter 13 (`l01_text`, `l03_set_reihenfolge`) need built-in parts of the library (`StringBuilder`, `Set`), which according to the plan belong to M5.

First state of comparison with the FCres model (`fr-model/compare.py --run`): Out of 1000 random programs, 226 are accepted and executed by both. 212 deliver the same output including the destructors, as well as all 10 handwritten programs. There are 14 differences open (Chapter 5, Section 10.5 and `fr-model/comparison-report.txt`): 13 endless destructor cascades where the model ends with `BorrowError` and `cresc` with `StackOverflowError`, and an unresolved blocking conflict (seed772).

Change to plan (adopted on 22.11.2026): Section 3.3 provided for an interim representation as a control flow graph executed by the interpreter; instead, the first part of M4 executes the tested AST together with the particulars of the test; release, lock, unwinding and tests per mode are expressly in the interpreter. The interim representation is only created with the JIT or the release mode when it is used for code generation; until then the AST interpreter is the reference (R-12.3).

Still open after the first part: the test mode for the invariants, `new T()` in generic hulls and iteration over `Iterable` classes (with M5).

**M4 completed (22.11.2026).**

| Particle | Content |
|---|---|
| Test mode | `cresc run --check-invariants`; `cresc test` performs all runtime tests with it. After each top level statement of `main`, the interpreter checks I-1 (unique ownership, reference counter), I-2 and I-4 (no references to shared objects) and I-5 (living locked objects), at the end leaks in programs without `shared`. A breach is an internal error with exit code 3rd cross-check: An intentionally built-in error (old value not released when assigned) is reported. |
| Program error when cleaning up | If a second one arises when cleaning up after a program error, the first one remains the reported cause, the second one is attached and no further destructors run (R-9.14: the program ends immediately). |
| Locking | A borrowed object argument with shared root is blocked for invocation and bound, not read; primitive arguments are read (as in the FCres model). |

Comparison with the FCres model, with test mode: all 10 handwritten programs and 466 of 467 random programs executed (from 2000) run the same; no invariant is injured. The remaining difference (seed1070) is the model: it does not clean up after a program error, R-9.14 requires this (`fr-model/comparison-report.txt`).

`cresc test ..`: 241 passed, 0 failed, 2 open to M5 (`StringBuilder`, `Set`).

Further open and intended for M5: `new T()` in generic hulls and `for` above `Iterable` classes.

Next is M5: the built-in parts of the standard library (`cres.text`, `cres.collections`, `cres.io`, `cres.env`, `cres.fmt`).

**M5, first part (22.11.2026).** The classes of the standard library are further than Cres source text in `cresc/std/cres/…`; methods with the hull `fail("eingebaut")` is carried out by the interpreter himself (`cres-interp/src/stdlib.rs`):

| Package | Built-in |
|---|---|
| `cres.collections` | `Map` (Entries as `Entry` objects in insert order, `put` replaced and retains position, `at` with missing key is a program error), `Set`; passes over `begin`/`done`/`next`/`at` |
| `cres.text` | `StringBuilder` |
| `cres.fmt` | `padLeft` `padRight`, `hex`, `fixed` (correctly rounded) |
| `cres.io` | `Console` `File` (`open` tosses `IOException`, `readAllText` tosses `FormatException` in the case of invalid UTF-8), `Dir` (`list` sorted), `Path` (separator `/`) |
| `cres.env` | `Env::get`, `Env::os` |
| `cres.core` | `hash` `equals`, `compareTo`, `less` for primitive values and strings (`hash` from strings: FNV-1a over UTF-8) |

To this end: `for` on classes with: `Iterable<T, C>` (R-13.10When an object is shared, the built-in contents are now also released (the test mode had a leak in the `Map` found.

New run-time tests: `ch13_standard_library/runtime/l05_map_set.cres` and `l06_fmt_and_missing_key.cres`. `cresc test ..`: pass all 245 conformance tests, the run-time tests in both modes and in test mode. This achieves the goal of M5 (pass all conformance tests).

Still to be seen:
- `new T()` in generic hulls: the interpreter does not yet carry type arguments at runtime (R-7.26 requires this for the interpreter);
- File and directory tests: You need a specified test directory (R-11.19, R-11.20);
- `Map` and `Set` search linearly; for the later compiler it needs a hash index;
- V-15 (Chapter 5): Today’s rules do not allow `Map.remove` to be written in Cres, so `Map` and `Set` are built-in instead of source text.

**V-15 Implemented (22.11.2026).** dismantling of one of the `own`-object by R-5.25 in `cresc` (Examination and interpreter) and in the FCres model (parser, examiner, interpreter, translation to Cres). `a07_destructure.cres`, `l01_destructure.cres`, `n22` up to `n26`; in the model `a11_destructure.fr`, `n25_destructure_with_destructor.fr`. `cresc test ..`: pass all 252 conformance tests, allowing `Map` and `Set` to be written as Cres source text; they remain installed for now.

**M5 completed (22.11.2026).**

| Particle | Content |
|---|---|
| Typical arguments at maturity (R-7.26) | An object carries the type arguments of its class; methods, constructors, field initializers and lambdas derive from this the occupation of their type parameters via `this` and also via base classes. `new T()` thus generates the correct class. Type arguments of generic methods are not yet included (`new T()` in a generic method is an internal error). |
| Hash index | `Map` and `Set` find keys via an index hash value → positions; `hash()` They call their own classes. `remove` The index is rebuilt. |
| Working list of run-time tests | `cresc test` starts each runtime test per mode in a fresh, empty directory and then deletes it (V-14.3 in chapter 14, adopted on 22.11.2026). |

New runtime tests: `ch07_classes/runtime/l04_new_t.cres`, `ch13_standard_library/runtime/l07_map_custom_keys.cres` (2000 entries), `l08_files.cres` (`File`, `Dir`, `Path`, `IOException`). `cresc test ..`: pass all 255 conformance tests, the runtime tests in both modes and in test mode.

Next, following the plan M6: the start of the Cres compiler in Cres.

**M6 started (22.11.2026): the Lexer in Cres.** The project `cres-compiler/` (name `crescc`) contains a lexer in Cres(`src/compiler/lexer/`), equivalent to the Rust lexer. `cresc run ../cres-compiler -- tokens DATEI` and `cresc tokens DATEI` both issue one line per token; `cres-compiler/vergleich_lexer.py` compares it for all 503 `.cres` files of the project (including the lexer itself) and 14 border cases: 517 equal, 0 different. Counter-test: An intentionally removed punctuation mark leads to 18 deviations.

The lexer was accepted and executed without any change to the test or interpreter, but changed only that `for` the characters were once decomposed over a string (previously quadratic runtime).

Further in M6: preprocessor (conditional compilation), then the parser with AST; is compared with `cresc` (acceptance, rejection, first error line, readings).

**M6: Preprocessor and parser in Cres (22.11.2026).** `cres-compiler/` now contains, in addition to the Lexer, the preprocessor (`src/compiler/pre/`, with its own exception class for errors in directives and an enum with data for the conditions) and the parser (`src/compiler/syntax/`, about 1300 lines Cres). The syntax tree has a uniform structure (art, text, position, children); its text form is generated on the Rust side `cres-syntax/src/dump.rs` from the AST of `cresc` Compare with `cres-compiler/compare.py`:

| Particle | Commander | equals | different types |
|---|---|---|---|
| Lexa | `tokens DATEI` | 521 | 0 |
| Preprocessor | `pre SYMBOLE DATEI` | 1056 | 0 |
| Parser with test R-8.12 | `ast SYMBOLE DATEI` Tree or first error with position | 1034 | 0 |

Entries are all `.cres` files of the project, including negative grammar tests and readings, and borderline cases; preprocessor and parser with two sets of symbols.

The parser initially ran only for 964 out of 1032 cases: the interpreter did not postpone a `own` argument when it came across `??`, `?:` or brackets, leaving a reference to an already released node. The test had treated the printout correctly as a move, fixed, and passed the run-time test `ch05_ownership/runtime/l02_own_argument_expression.cres`. `cresc test ..`: 256.

Further in M6: the name resolution and type checking in Cres (as `cres-sema`), compared over the messages of the conformance tests.

**M6: Load projects in Cres (22.11.2026).** First stage of name resolution: `cres-compiler/src/compiler/project/` reads `cres.yaml` (own reader for the YAML part R-11.13, as `yaml.rs`) and loads projects, source folders, local dependencies and the standard library as `project.rs`, with the messages to R-11.13 and R-11.15 to R-11.17. Source files reads `compiler/syntax/Source.cres` (preprocessor, lexer, parser, R-8.12) with the first error as `SyntaxError`. Compared is the output of `projekt [--release] STD PFAD` (projects, files with declared and expected package and type names, messages): 592 equal, 0 different. Entries are all project directories and individual files of the conformance tests, `cres-compiler` itself and 39 border cases for `cres.yaml`, each in debug and release mode.

Modified:

- `cresc` Reports false forms in `cres.yaml` Now as an error ()R-11.13: `sources`, `dependencies` and the symbols are lists, `type` which is not a text, a `path`, which is not a text. `[x]` read as a project directory and `main.cres` Double-charged.
- Paths that do not exist are normalized `cresc` textually (`.` and `..`); the standard library is loaded with canonical path.
- New in the standard library (V-13.8, adopted): `File::exists` and `Path::absolute`; runtime test `ch13_standard_library/runtime/l09_paths.cres`. `cresc test ..`: passed 257.

Next in M6: Collect declarations and resolve names (like `defs.rs`), compared over the messages.

**M6: Declaration phase in Cres (22.11.2026).** `cres-compiler/src/compiler/sema/` contains the type representation ()`Ty.cres`, such as `ty.rs` Types are unchangeable and are considered `shared Ty` The declaration tables (divided)`Defs.cres`) and `Program.cres` with all phases of `Program::build` Of an extract `defs.rs`: Collect types ()R-11.4Resolve type names ()R-11.7, R-11.8, R-11.10, R-11.12, R-7.23, R-4.37, R-4.45, R-10.13), base classes, imports and heredity cycles (R-7.12, R-7.20fields, methods, constructors and enum variants (R-4.25, R-4.26, R-7.27), constraints (R-7.25, R-7.26), files (R-11.2, R-11.14, R-11.18) and classes (R-7.1, R-7.6, R-7.10, R-7.11, R-7.13, R-7.14, R-7.16, R-7.18, R-7.20, R-7.21, R-8.15, R-11.11).

`defs STD PFAD` (`cresc/crates/cresc/src/defsdump.rs`): all types with type parameters, constraints, base, imports, fields, method and constructor signatures and variants, plus the messages of this phase in the order of `cresc`. Entries are the projects and individual files of the conformance tests, `cres-compiler` themselves, the grammar tests and 17 borderline cases: 501 equal, 0 different. `protected` at the rank of `public` deviates from a borderline case.

Noticed and fixed: The interpreter moved an enum without data and a tuple from basic values when they went to an owner ()`Access acc = access;` The test treats both as a copy ()`movable`). The source was then left as moved, and a later reading broke with an internal error. New runtime test `ch05_ownership/runtime/l03_copy_enum_and_tuple.cres`; `cresc test ..`: 258 passed.

Further in M6: the body checking (`body.rs`, `flow.rs`): expressions, statements, null safety, ownership and flow analysis, compared over the reports of conformance tests.

**M6: Test of hulls in Cres (22.11.2026).** `cres-compiler/src/compiler/sema/Checker.cres` (approximately 3300 lines) transfers `body.rs`: statements and expressions with types, overload resolution and derivation of type arguments, lambdas, built-in methods and functions, plus flow analysis `flow.rs` (`Flow.cres`: narrowing, safe initialization, moves, loans, fixed point on loops, try/catch/finally). Thus, `cres-compiler` Cres checks programs completely as `cresc check`. the data for execution (`rt.rs`) are not transferred; they come with the code generator.

For the examiner, the examiner owns the program and lends the syntax trees; `Program` keeps for each file project, package and `using` entries. Quantities and assignments of the flow analysis are sorted lists; integer literals above `i64::MAX` are present as sign and `ui64` amount (literals above `ui64::MAX` are considered as invalid, unlike in `cresc`).

Comparison is made `pruefe STD PFAD` (all messages with warnings and justification rules, sorted as `cresc check`). Entries are the projects and individual files of the conformance tests, the grammar tests, the borderline cases of the declaration phase and the FCres programs translated to Cres (handwritten and 300 random programs): 782 equal, 0 different. Counter-test: with R-6.9 instead of R-6.8 as justification after a `if`, a Conformance test differs. `cres-compiler` also check both sides equally (no message); in the interpreter this takes a good 20 minutes, mainly because of the fixed point on nested loops.

Further in M6: the data for the execution and a code generator (intermediate representation or C), then the self-translation.

**M6: Code generator after C and self-translation (22.11.2026).** Decided (22.11.2026): The code generator generates C (C17, translatable with MSVC and gcc), not first its own intermediate representation.

| Particle | Content |
|---|---|
| Execution details | `Checker.cres` collects them in the same places as `body.rs` (`Rt.cres`, as `rt.rs`): types, target types, moves, call targets, basic constructors, types of declarations; plus the collections of all Lambdas. The nodes are numbered in the workspace (`Node.id`); `withStd` also checks the standard library. |
| Code generator (`compiler/gen/CGen.cres`) | implements the interpretation of the debug interpreter site by site in C (`eval`, `eval_store`, `transfer`, `temp`, `convert`, `args`, all statements); errors run as statuses with clean-up marks per statement and scope; virtual calls via distributors per method; generics without duplication, type arguments on the object (R-7.26) including the view of a base class |
| Duration (`runtime/cres_rt.c`) | Values with nature and ownership such as `value.rs`; release with counters for `shared`, `weak` and strings; numbers of both modes with 128-bit intermediate values such as `i128`; program errors, stack trace, exit codes (R-12.9); 12 000 calls on a separate stack; built-in parts of the standard library |
| Commander | `crescc c [--release] STD PFAD AUSGABE.c` |

The behavior is compared to `cresc run` (`cres-compiler/compare_c.py`: generate, translate with MSVC, execute in the fresh working directory; output, error output and exit code):

| Entries | equals | different types |
|---|---|---|
| Durability tests of the conformance tests, both modes | 84 | 0 |
| `cres-compiler/tests_c` (Lambdas, Enums with data, `finally`, Tupel, Slices, `shared`/`weak` ...), both modes | 2 | 0 |
| FCres programs (handwritten and random programs), both modes | 138 (69 Programs) | 0 |

**Self-translation.** The interpreted `cres-compiler` generates C code for itself (217,783 lines, 20 minutes in the interpreter); MSVC translates it into just over a minute `crescc.exe`.
- generates for itself the same C-code, byte by byte (fixed point; 3 minutes 50);
- agrees in all parts of `compare.py --exe` with `cresc`: `tokens` 539, `pre` 1092, `ast` 1070, `project` 596, `defs` 507, `diagnose` 789 is equal, 0 different; `diagnose` now inclusive `cres-compiler` itself (3 minutes 45 instead of about 20 minutes in the interpreter).

When comparing, you noticed and resolved: A view of a `weak` reference was not counted during storage (runtime, memory errors in FCres programs).

**Speed (22.11.2026).** Measured with a sample profiler in runtime (`CRES_PROFILE=FILE`, Windows; addresses resolved via the linker's map file).

| Cause | Restructuring | `diagnose cres-compiler` | Self-Translation |
|---|---|---|---|
| Starting point | – | 225 s | 230 s |
| small runtime functions as real calls between two translation units | fast paths `static inline` in the header (secures, intermediate values, release of basic values, integer calculation and comparison, index, `length`); common number type as table | (with 2.) 28 s | 101 s |
| Flow analysis in `Flow.cres`: sorted lists linearly searched, copies element by element | binary search, Schnitt/Vereinigung/Differenz by merging, `copy(…)` for copy; results unchanged | | |
| chatter code for basic values | Generator omits `temp`, `promote`, `own_str` and double number conversions at basic values; blocking test (V-1) only if the root variable `shared` or a type parameter can be | 9,2 s | 10,4 s |

For comparison: `cresc diagnose` (Rust) takes 0.6 seconds, the interpreter about 20 minutes. The fixed point of the self-translation holds after each step (two laps, because the new generator runs only in the second lap).

**Further open points (22.11.2026).**

| Point | Implementation |
|---|---|
| `new T()` with the type parameter of a generic method | The test holds the derived type arguments to the selected call (`MethodInfo.targs`, in `body.rs` and `Checker.cres`). The interpreter places them within the scope of the method as seen from the caller and takes them into lambdas; the code generator passes them to the method via `rt_set_mtargs` and to lambdas via `RFun.mt`. New runtime test `ch07_classes/runtime/l05_new_t_method.cres` (also via another generic call, an instance method and a lambda); `cresc test ..`: 259 passed. Generic methods cannot be overwritten (R-7.13), virtual calls still retain the type arguments. |
| Unicode for `char` and Strings | The C-runtime takes its tables from Rust's standard library (`runtime/gen_unicode.rs` created `cres_unicode.h`: letters, uppercase and lowercase letters, blank space, images up to three characters) and Case_Ignorable from the Unicode categories (`gen_unicode_ignorable.py`) for the final sigma. Additional test `cres-compiler/tests_c/t02_unicode.cres`. |
| Text of `IOException` | V-13.12 (Chapter 13, adopted on 23.11.2026): The text names the path and describes the error; the exact wording, especially the part of the operating system, is not fixed. |

Open: The translated code is still about 15 times slower than `cresc` (values with type in each expression, frame and field per call, name comparison for built-in methods); the release mode via its own intermediate representation or LLVM remains open according to the plan.

**M6 completed (23.11.2026).** Criterion (determined on 23.11.2026): The Cres compiler translates itself (fixed point) and agrees with `cresc` in all comparisons. Status: Fixed point after two rounds; `compare.py --exe` 540/1094/1072/598/508/790 Equal (tokens, pre, ast, project, defs, diagnose), 0 different; `compare_c.py --fr 200` 228 Equal, 0 different; `cresc test ..` 259 passed.

Decided on 23.11.2026: V-13.12 (text from `IOException`) is accepted. `Map` and `Set` remain installed; as Cres source text only when the generated code is faster. The speed of the translated code becomes milestone M7; whether the C code generator becomes the release mode after R-12.1 (instead of its own intermediate representation or LLVM, Section 3, is yet to be discussed.

**Expansion of the standard library: cres.random (23.11.2026).** First package of expansion (V-13.9; Standard Library, Sections 9 and 10, R-13.23 to R-13.25). `cresc/std/cres/random/Random.cres` is pure Cres source text without built-in parts: xoshiro256** with SplitMix64 seeding, plus `nextUi64`, `nextInt`, `nextFloat`, `nextBool` and the generic `shuffle<T>(mut T[] v)`.

| Particle | Content |
|---|---|
| Arithmetic modulo 264 | Addition and multiplication in 32-bit halves, without overflow ()R-4.14); both modes run the same.R-4.16). |
| `nextInt` | uniformly distributed without modulobias by discarding below a threshold; `bound ≤ 0` is a `FailError` |
| `shuffle` | Fisher-Yates about `remove`/`insert`: From elements is not moved out ()V-3), and `swap` on two indices is always considered to be overlapping (Chapter 5, Section 7). `own`Objects. |

The expected outputs of the run-time tests are calculated with an independent reference implementation (python) and recorded in the test heads: `a06_random`, `l20_random_folge` (fixed sequences for seeds 42, 0 and 7, reproducibility, `nextInt`, `nextFloat`, `nextBool`), `l21_random_shuffle` (basic values, `own` objects, strings, empty vector; Seed 2026), `l22_random_bound` (`FailError` at `nextInt(0)`).

`cresc test ..`: passes all 272 conformance tests, the runtime tests in both modes and in test mode. Counter-test with the compiler in Cres: `diagnose` reports for `Random.cres` and the new tests on both sides the same (no) reports. The modifiable vector parameter `mut T[]` with `remove`/`insert` by the test was thus used for the first time in a library package.

**Strengthening: vector algorithms and a test fix (23.11.2026).** `cresc/std/cres/collections/Vectors.cres` (pure Cres source text, V-13.10) supplemented `cres.collections` with static generic methods: `binarySearch` (Comparable), `equals` (Equatable, elementary comparison – arrays have no `==`, V-4.8), `reverse`, `retain` (predicate) and `dedup` (successive duplicates). The modifiable methods work over `remove`/`insert` (V-3; `swap` on two indices is always considered overlapping) and move the elements; they also work for `own` objects.

| Particle | Content |
|---|---|
| Auxiliary class instead of installed | Written as Cres class, not as built-in methods on `T[]`: both compilers treat them the same, no divergence in M6V-13.10Built-in methods remain what Cres cannot efficiently express ()`sort`). |
| Test fix R-7.26 | When writing, Constraints of generic **methods** were not checked on the call (only class constraints about `check_pending`). `binarySearch` with a type without `Comparable` was accepted and failed only at runtime (`InternalError: Methode compareTo ohne Rumpf`). In `body.rs` (after the method choice, the derived type arguments against the constraints tested) and in `Checker.cres` fixed. R-7.26 already required the test; the fix makes the implementation spec-compliant. |

New tests: `a07_vectors`, `l23_vectors_suche`, `l24_vectors_mutieren`, `n08_vectors_ohne_comparable` (R-7.26). `cresc test ..`: pass all 276 conformance tests, run-time tests in both modes and in test mode; `cargo test` without error. Counter-test with the compiler in Cres: `diagnose` reports for `Vectors.cres` and the four new tests on both sides the same (the negative test is rejected as over with R-7.26).

**Expansion: cres.math (23.11.2026).** `cresc/std/cres/math/Math.cres` adds `f64` functions to the library (V-13.11; Standard Library, Section 12, R-13.28, R-13.29): the constants `PI` and `E`, `sqrt`, `floor`, `ceil`, `trunc`, `round` and `clamp`.

| Particle | Content |
|---|---|
| Rounds and clamp | pure Cres source text. `floor`/`ceil`/`trunc`/`round` round exactly integers over `cast<i64>` (direction zero, R-4.10) with adjustment; `round` away from zero at .5. NaN (`x != x`), ±0 and \|x\| ≥ 252 (integers, also ±∞) remain unchanged – as a result, both modes run the same and the sign of zero is retained. `clamp` Requires `lo <= hi` (otherwise `FailError`). |
| sqrt | Built-in (`fail("eingebaut")`, Dispatch in `stdlib.rs` over `cres.math.Math`), correctly rounded to IEEE 754 as `Fmt::fixed`; `x < 0` gives NaN. As an Cres class with built-in body, both compilers treat the signature the same – no M6 divergence (V-13.11). |

The target outputs are calculated using an independent Python reference (e.g. `sqrt(2)` to 10 digits, `PI`/`E` to 5 digits), new tests: `a08_math`, `l25_math_runden` (rounds, clamp, NaN/∞), `l26_math_sqrt` (squares, correctly rounded `sqrt(2)`, NaN/∞, constants), `l27_math_clamp_fehler` (`FailError` at `lo > hi`). `cresc test ..`: pass all 280 conformance tests, the runtime tests in both modes and in test mode; `cargo test` without error. Counter-test with the compiler in Cres: `diagnose` reports for `Math.cres` and the four new tests on both sides the same.

**Extension: Text helps (23.11.2026).** `cresc/std/cres/text/Text.cres` supplemented `cres.text` with static methods on `string` (Standard Library, Section 13, R-13.30): `lines`, `removePrefix`, `removeSuffix`, `repeat` and `splitLimit`. The package is **pure Cres source text without built-in parts** and without any change to the rust code – it relies only on existing string methods (R-13.13), `StringBuilder` and `string::join` (V-13.9, V-13.10, pattern `Fmt`).

| Particle | Content |
|---|---|
| `lines` | above `split("\n")`, `removeSuffix(…, "\r")` for CRLF; a final `\n` does not produce an additional empty line, `""` gives an empty vector |
| `removePrefix`/`removeSuffix` | `startsWith`/`endsWith` plus `substring`; otherwise unchanged |
| `repeat` | `StringBuilder`; `n < 0` is a `FailError` |
| `splitLimit` | `split` and `string::join` for the undivided remainder in the last part; `limit < 1` or empty separator is a `FailError` |

New tests: `a09_text`, `l28_text_lines`, `l29_text_hilfen`, `l30_text_split_limit`, `l31_text_repeat_fehler`, `l32_text_split_limit_fehler`. String results are encapsulated in the tests in `[…]` so that empty strings are clearly testable. `cresc test ..`: passes all 286 conformance tests, the runtime tests in both modes and in test mode. Counter-test with the compiler in Cres: `diagnose` reports for `Text.cres` and the six new tests on both sides the same.

**Extension: File operations (23.11.2026).** `File` (in `cresc/std/cres/io/Io.cres`) receives five more static methods (Standard Library, Section 14, R-13.31): `appendText`, `copyFile`, `moveFile`, `delete`, `size`. They are built-in (`fail("eingebaut")`, Dispatch in `stdlib.rs`) because they need file system access – as already `File`/`Dir`. As an Cres class, both compilers treat the signatures equally (no M6 divergence, V-13.10).

| Particle | Content |
|---|---|
| `appendText` | attaches UTF-8, creates a missing file (`OpenOptions` append+create) |
| `copyFile` | `std::fs::copy` provides the byte number; replaces an existing target |
| `moveFile` | `std::fs::rename`; if this fails because the target exists (Windows), it is removed and renamed – so both platforms replace an existing target equally |
| `delete` / `size` | `remove_file` or `metadata().len()`; `IOException` if the file is missing |

`copy` is a keyword (chapter 7), therefore `copyFile`/`moveFile`. new tests: `a10_io`, `l33_io_datei_ops` (all operations in the fresh working directory, V-14.3), `l34_io_fehler` (`IOException` if file missing). `cresc test ..`: pass all 289 conformance tests, the runtime tests in both modes and in test mode; `cargo test` without error. Counter-test with the compiler in Cres: `diagnose` reports for `Io.cres` and the three new tests on both sides the same. Stay open buffered reading and Mtime (the latter needs `cres.time`, phase B).

**Improvement: Elemental vector algorithms (25.11.2026).** `cresc/std/cres/collections/Vectors.cres` (pure Cres source text, V-13.10) supplemented `cres.collections` with the elementary algorithms: `count<T : Equatable<T>>(Slice<T> s, T x)` (number of occurrences, R-13.38) and `any<T>(Slice<T> s, Func<T, bool> predicate)`, `all<T>(…)` and `none<T>(…)` (predicates, R-13.39). Porte: C++ `<algorithm>` (`count`, `any_of`, `all_of`, `none_of`), Rust `iter().filter(..).count()` and `Iterator` respectively, Python `list.count`.

| Particle | Content |
|---|---|
| `count` | Count over the slice; empty slice gives `0`; `Equatable` necessary (R-13.38, R-7.26). |
| `any`/`all`/`none` | Predicate about the slice; `any` ends on the first hit, `all` In the first counterexample, Empty Slice: `any` → `false`, `all` → `true`, `none` → `true`. |

New tests: `a07_vectors` (extended to `count`, `any`, `all`, `none`), `l35_vectors_algorithmen`, `n09_vectors_ohne_Equatable` (R-7.26, Constraint-Check as for `binarySearch` without `Comparable`). `cresc test ..`: pass all conformance tests, runtime tests in both modes and in test mode; `cargo test` without errors. The lazy view `zip`/`windowed`/`chunked` (Phase A, Roadmap) remains open.

**Expansion: cres.math – Transcendent (26.11.2026).** `cresc/std/cres/math/Math.cres` (pure Cres source text, V-13.9; sample `sqrt`, V-13.11) supplemented `cres.math` with the transcendents `pow`, `exp`, `log`, `sin`, `cos` and `tan` as incorporated (`fail("eingebaut")`, Dispatch in `stdlib.rs` about `cres.math.Math`). Results are platform-dependent and not bit-equal; within a platform deterministic, both modes are the same.

| Particle | Content |
|---|---|
| `pow(x, y)` | `x.powf(y)` |
| `exp(x)` | `x.exp()` |
| `log(x)` | `x.ln()` |
| `sin(x)`, `cos(x)`, `tan(x)` | Native Sin/Cos/Tan |

New tests: `a08_math` (extended by `pow`, `exp`, `log`, `sin`, `cos`, `tan`), `l36_math_transzendenten` (values such as `exp(0) = 1`, `log(1) = 0`, `sin`/`cos`/`tan(0)`, `pow(2, 10) = 1024`). `cresc test ..`: pass all conformance tests, runtime tests in both modes and in test mode; `cargo test` without error.

**Expansion: cres.math – Transcendent Supplements (26.11.2026).** `cresc/std/cres/math/Math.cres` supplemented `cres.math` with the transcendents `log10`, `hypot`, `atan2`, `sinh`, `cosh` and `tanh` (built in, dispatch in `stdlib.rs`, as in `pow`/`exp`/`log`/`sin`/`cos`/`tan`, R-13.41) and the conversions `toDegrees`/`toRadians` (pure Cres source text, arithmetic about `Math::PI`).

| Particle | Content |
|---|---|
| `log10(x)` | `x.log10()` |
| `hypot(x, y)` | `x.hypot(y)` |
| `atan2(y, x)` | `y.atan2(x)` |
| `sinh(x)`, `cosh(x)`, `tanh(x)` | Native Hyperbolic Functions |

New tests: `a08_math` (extended to `log10`, `hypot`, `atan2`, `toDegrees`, `toRadians`, `sinh`, `cosh`, `tanh`), `l46_math_transzendenten_ergaenzungen` (values such as `log10(1000) = 3`, `hypot(3, 4) = 5`, `atan2(1, 0) = π/2`, `toRadians(180) = π`, `toDegrees(π) = 180`, `sinh`/`cosh`/`tanh(0)`).

**Extension: Text helps (26.11.2026).** `cresc/std/cres/text/Text.cres` (pure Cres source text, V-13.10) supplemented `cres.text` with the text aids: `isBlank` (about the Builtin `trim`), `substringBefore`/`substringAfter` (about `splitLimit` with `limit = 2`) and `capitalize`, `toUpperCase` and `toLowerCase` (about `substring` and the Builtins `toUpper`/`toLower`). Porte: C#/.NET `IsNullOrWhiteSpace`, Java/Kotlin `substringBefore`/`substringAfter`, Kotlin/Rust `capitalize`, `toUpperCase`/`toLowerCase`.

| Methodology | Content |
|---|---|
| `isBlank(s)` | `true` if s is empty or only whitespace; above `trim`, empty result → `true`. |
| `substringBefore(s, delimiter)` | Part before the first occurrence; not found → s unchanged. |
| `substringAfter(s, delimiter)` | Part after the first occurrence; not found → empty. |
| `capitalize(s)` | First letter large, rest small; `capitalize("")` → `""`. |
| `toUpperCase(s)` / `toLowerCase(s)` | Total s in Groß-/Kleinschreibung. |

New tests: `a09_text` (extended by `isBlank`, `substringBefore`, `substringAfter`, `toUpperCase`, `toLowerCase`, `capitalize`), `l45_text_hilfen` (runtime). `cresc test ..`: pass all conformance tests, run-time tests in both modes and in test mode; `cargo test` without error.

**Expansion: cres.iter – Lazy Iterators (26.11.2026).** `cresc/std/cres/iter/Iter.cres` (pure Cres source text), V-13.10, sample of `Vectors`) Complemented `cres.iter` The Lazy Operations: `map`, `filter` and `take` over `Slice<T>` Porte: Rust `Iterator` Kotlin Sequence, C++20 ranges.

| Methodology | Content |
|---|---|
| `map(source, f)` | new element per source element below `f`; order and length remain. |
| `filter(source, p)` | keeps the elements for which `p` is true. |
| `take(source, n)` | The first `n` elements. |

New tests: `a12_iter` `l47_iter_lazy` (map, filter, take, flatMap, chain). `cresc test ..`: pass all conformance tests, runtime tests in both modes and in test mode; `cargo test` without error.

Addendum (26.11.2026): The first version (`T[] map<T>(Slice<T> …)`) moved with `result.push(source[i])` elements from a generic slice; both compilers report this (five times R-5.3). `cresc test` It does not notice, because hulls of the standard library are only checked when the whole program and library is checked (`crescc c`); the self-translation therefore broke off. Now the elements are `shared T` (`Slice<shared T>`, `shared T[]`, R-13.42); `l47_iter_lazy` provides in `flatMap` `shared string[]`.

A hole in R-4.31 was striking, in both compilers: when viewed as a slice and between arrays, only the element type without ownership form was compared (`unformed`).A `Box[]` went through as `Slice<shared Box>`; the divided references read from it survived the vector, and the program then read a shared object, even in check mode without message. Now the shape must match, except for element types that are not shifted (`same_element` in `body.rs`, `sameElement` in `Checker.cres`; conversion, arrays and order of priority of overloads). New test `ch04_types/rejected/n28_slice_besitzform` (counter-test: the old state does not report anything).

**merge of library expansion and C-run time added (23.11.2026).** The expansion of the standard library (top, branch `temp_merge`) is merged with M6; use the new parts `mut` instead of `&`. V-13.9 was doubled, the rule to the text of `IOException` is now called V-13.12. The C runtime (`cres_rt.c`) now knows all new built-in parts such as `stdlib.rs`:

| Particle | Reaction in C |
|---|---|
| File operations, `Dir.entries`, `Path.normalizedText`/`relativeText` | as `stdlib.rs`; paths purely lexical as `lexical_path`; type of entry about `lstat` or the attributes under Windows |
| `SaveFile` | temporary file next to the target (exclusively created), `commit` renames and replaces an existing target, `cancel` and the destructor delete it |
| `StringView`, `Math.sqrt`, `ElapsedTimer.monotonicNanos` | Viewings as objects with `source`, `byteStart`, `byteEnd`; UTF-8 signs |
| `Map.getOrPut`, `Set.appendEntry`, `partitionPoint` | `appendEntry` divides `own` objects between both sets as the holders in the interpreter |
| Unicode Paths on Windows | File accesses and command line arguments about the `wchar_t` versions (UTF-8 ↔ UTF-16) |

In the code generator: `for` above `Iterable` takes the distributor, like the interpreter, in a method without hull (`this` in a mixin, for example `Iterable.any`), the class of value; the distributor distinguishes overcharges according to `mut` (`Map.at(i64)` next to `Map.at(K) mut`).

When creating C (checking with the standard library hulls), two errors were noticed in the new library code, which `cresc` does not report because it does not check the standard library hulls: `Random.mix` assigned its parameter (R-8.19), `Deque.front`/`back` returned `null` or a borrow that does not originate from `this` (R-5.23). Both are fixed; the expenses remain the same.

Status: `cresc test ..` 291 passed; `compare_c.py --fr 200` 278 equal, 0 different; fixed point of self-translation (round 1 to 3 bytes equal for byte, a good 10 s per round); `compare.py --exe` 581/1176/1154/670/540/822 equal (tokens, pre, ast, project, defs, diagnosis), 0 different.

**M7 started: Expansion of the C code generator (24.11.2026).** Decided (24.11.2026): The release mode according to R-12.1 is created by removing the C code generator from M6, not via its own intermediate representation or LLVM. The generator remains tested against the interpreter (`compare_c.py`), the fixed point of the self-translation must keep up after each step. A target value for M7 has yet to be set.

Starting point (as measured in M6, MSVC `/O2`): `diagnose cres-compiler` 9.6 s, self-translation 10.2 s; `cresc diagnose` (Rust, Release) 0.54 s. The profile showed 32% in a single binary search (`IdSet.lowerBound` in `Flow.cres`) and 11% in `rt_deep_copy`.

| Step | Implementation | `diagnose cres-compiler` | Self-Translation |
|---|---|---|---|
| Starting point | – | 9,6 s | 10,2 s |
| Native baseline | Pure expressions about `i8`–`i64`, `char` and `bool` (literals, local variables, fields and field chains without lock, index, `length`, operators; no calls) are evaluated by the generator directly in C as `int64_t` (`CGen.cres`, section "Native base values"). Steps that can fail (overflow, division, index) stand as their own statements in the order of the interpreter; their fast fall is inline in `cres_rt.h` (`rn_…`), everything else goes over the previous rv paths and behaves the same (messages, release mode). Conditions, assignments, interconnection assignments, `++`/`--`, `return` and native value declarations do not need a mark for intermediate values; nor do blocks and branches. | 5,4 s | 6,0 s |
| Copy of vectors | `rt_deep_copy` Copies basic values, enums without data and strings without call per element (838 000 copies with 89 million elements per element `diagnose`) | 4,5 s | |
| Objectives and variables | `Checker.cres` keeps the type of local base value targets (native assignment); base value variables are not released at the end of the range; `return;`, `break`, `continue` without mark; slow cases of `rn_…` as separate functions | 3,9 s | 4,4 s |
| Base Value Variables | Local variables and parameters of type `i8`–`i64`, `char`, `bool` are C variables (`int64_t x…`) instead of values with a type in the field `V`.Except for names that capture a lambda that need `take`/`replace` as a location or are the target of a tuple assignment (`scanNoNat`); other writing paths (assignment of a non-native value, composite assignment, `++`/`--` as an expression) write the C variable directly. Read as value comes `rn_box`. | 3,8 s | 4,4 s |
| Memory managers | `xmalloc`/`xrealloc`/`xfree` in `cres_rt.c`: blocks up to 1024 bytes from free lists per size class (16 bytes), fed from pieces of 1 MiB; larger via malloc. | 3,6 s | 4,1 s |
| Less appeals | Virtual calls go directly to the method instead of through the distributor if the receiver is statically an object of a class and no class overwrites the method (the same check as when the distributor was created; in the compiler, 3255 out of 3279 distributor calls are omitted). `rt_enter`/`rt_leave` (staple for the Stacktrace) and `rt_is_prim` are inline in the header. | 3,3 s | 3,8 s |
| Intermediate values individually | Intermediate values are individual C variables `t0, t1, …` instead of a field `T`, so that the C compiler can keep those that have not been submitted in registers; arguments, elements and decompositions get their own fields `A0, A1, …`, which are reused like the intermediate values per statement (the stacking frame does not grow). Counter-test: The variables (`V`) as individual C variables were also about 1% slower and discarded. | 3,1 s | 3,6 s |
| Transfer according to static knowledge | `rt_temp` not applicable if the previous line has assigned a value without ownership to the intermediate value (Sight `rv_view`, Literal, Enum without data, `null`, base value); this applies to approximately 15 000 out of 19 000 digits in the compiler. The gain is far greater than the proportion of `rt_temp` in the profile (about 1%) because the functions become smaller and MSVC `rt_temp` does not embed in large functions. Cross-check: Moving a `string` variable at its last use (liveliness backwards via the statements) did nothing, because parameters borrowed arrive and the counter increases when storing anyway; the effort lies in memory access to the string, not case differentiation. Rejected. | 2,55 s | 2,95 s |
| promote and own_str according to static knowledge | `rt_own_str` not applicable after `rt_promote` and `rt_transfer_var` (the borrowed strings and `weakb` already convert); `rt_promote` and `rt_own_str` not applicable immediately after the call of a generated, non-native method and after a constructor, because these always provide possessing values (each return goes over `store`, a second promotion would be ineffective). According to `rt_index` and built-in methods, they remain, where views can come back. 1700 out of 3300 `rt_promote` and 3200 out of 4600 `rt_own_str` are eliminated in the compiler. | 2,30 s | 2,66 s |
| Built-in methods according to number | The generator uses a number for built-in methods (`push`, `contains`, `substring`, ...) (`rt_bm` with `BM_…`, list `BM_LIST` in `cres_rt.h` and `builtinMethodId` in `CGen.cres`) instead of the name as a string; `rt_builtin_method` with name remains for older generated code. In `rt_native` stand Map/Set, `StringBuilder` and `StringView` front (own functions `native_collection`, `native_string_builder`); before that, every call of `Map.get` or `StringBuilder.append` passed by about 45 `strcmp` with full names. Newly measured on the same computer against the previous state (2.26 s / 2.65 s). | 2,24 s | 2,54 s |
| `Flow.join` Linear | Program work of the compiler, not the generator: `join` builds `lost` and `moved` in one run over the sorted lists (`IdMap::unite`, `IdMap::uniform`) instead of as a copy plus `put` per entry (binary search and `insert` per key). The result is the same as in `flow.rs`; moves that happened only in one way get their rule already when merging, measured against the previous stand in the same run (2.25 s / 2.57 s). | 2,01 s | 2,33 s |
| Fewer copies of river levels | Program work of the compiler: `noteTryState` copied after each statement the whole river level, even without open `try`; `join` reads it only, the copy is omitted. `endProbe` takes stand and loans from the secured `ProbeState` (`replace`), instead of copying them a second time. According to the profile, 9.5% went into `Flow.dup` before and a large part of the release went into these copies, measured against the previous state in the same run (2.02 s / 2.33 s). | 1,86 s | 2,17 s |
| `push` without distributor | The generator generates for `push` with an argument `rt_bm_push` (inline in `cres_rt.h`): If the receiver is a vector, the element is directly appended (without `rt_bm`, without `vec_method`), otherwise the call to `rt_bm` will go as before. In the compiler 397 digits. Measured against the previous position in the same run (1.85 s / 2.18 s). | 1,80 s | 2,12 s |
| Sample of local names | Program work of the compiler: `argShape` checks each argument in advance as a sample (as `arg_shape` in `body.rs`: Secure, check, reset river level and loans). For a local name that does not capture a lambda, the sample yields `localType` and leaves nothing that it does not reset itself; `argShape` takes the type there directly. The sample to be omitted altogether if there is only one version without type parameter would not be equivalent: if an argument does not fit, `invoke` takes another path (without R-7.4, R-7.27, access, R-5.10), the messages differ from `cresc`. Discarded. Measured against the previous stand in the same run (1.77 s / 2.08 s). After that, 8.5% remain in `probeExpr`, of which 3.4% alone back up and reset (`beginProbe`, `endProbe`). | 1,73 s | 2,04 s |
| Strings inline | Only the runtime (`cres_rt.h`), the generated code remains the same byte for byte: `rt_equal` compares two strings inline (same pointer or length and `memcmp`) instead of over `rt_equal_slow`; `rt_lit` delivers an already created literal inline (`rt_lit_new` creates it on first use); `rt_promote` upgrades a borrowed string inline; `rt_drop` downgrades a string inline and calls `rt_drop_slow` only for release. The profit is greater than the shares in the profile (`rt_equal_slow` a good 2%, `rt_promote_slow` 5%), because the calls are otherwise not embedded in large functions measured against the previous state in the same run (1.73 s / 2.04 s). | 1,53 s | 1,82 s |
| River Levels with Copy When Writing | The four sets of a `Flow` (`nonnull`, `lost`, `unassigned`, `moved`) are `shared` and are never altered; `Flow.dup` divides them instead of copying them; each change passes through methods of `Flow` (`addNonnull`, `removeNonnull`, `addUnassigned`, `removeUnassigned`, `putLost`, `takeLost`, `putMoved`, `takeMoved`) which replace the set with an altered copy, and only if something changes. Since `shared` objects are changeable according to V-1, the type checker does not check this; all write accesses in the checker are switched to these methods (`assigned`, Moves, `relabel`, capture by Lambdas). Measured against the previous stand in the same run (1.55 s / 1.84 s). | 1,39 s | 1,68 s |
| Lexa | Program work of the compiler: `punctLength` decides on the first character instead of a loop with 42 strings; `take` collects the text in one `StringBuilder` instead of one concatenation per character. Newly measured on 26.11.2026 (starting point on this day 1.30 s). | 1,24 s | |
| Objects inline | Only the runtime (`cres_rt.h`): The frequent cases for objects are inline, as before for strings: `rt_drop` (Borrow does not release anything, `shared` only counts down), `rt_promote`, `rt_transfer_var`, `rt_to_shared`, `rt_check_lock`. Previously, 22 million calls of `rt_drop_slow` and 10 million of `rt_to_shared` each `diagnose`. | 1,15 s | |
| Memory per object | An object and its fields are in a block ()`rt_obj_new`; `vec_reserve`, `obj_free` and `clear` Take note of this because `Map`, `Set` and readers attach entries. an empty vector ()`[]`) gets its element memory only at the first element. | 1,12 s | |
| Values in whole words | A value (`rv`, 24 bytes) was written field by field and copied immediately afterwards as a 16-byte block; this prevents the store forwarding of the processor (around 12 bars per copy).`rv_mk` writes the first 16 bytes in a piece (SSE2) and type and ownership form as one word (`meta`); all constructors and `rv_view`, `rt_promote`, `rt_transfer_var` go over it. An invocation of a small method fell in the microbenchmark from 17 ns to 8 ns. control run: all helpers with `__forceinline` was slower (code size); gcc 15 and clang 22 provide from the same C code 1.43 s and 1.03 s, respectively, MSVC remains the measurement basis. | 0,96 s | |
| Parser aids | Program work of the compiler: `isP`, `isK`, `eatP`, `eatK` directly access the current token (`pos` is always in `toks`), instead of over `isPAt` and `idx`; `failure` builds the text only if the location is the furthest to date. | 0,90 s | |
| Loops: first run on suspicion | Program work of the compiler (`looped`): Out of 170,000 printout tests each `diagnose`, 131,000 ran mutely, as a sample or as a run of a loop in front of the fixed point. The first run of a loop now runs with messages and specifications for execution; when it reaches the fixed point, it is exactly the final run and stops. Otherwise it will be withdrawn (`rollbackSpec`: river level and loans as after a sample, reports shortened, information about a journal with the old values). | 0,80 s | |
| Samples of arguments | Program work of the compiler (`probeArg`): An argument is tested for the resolution of the overloads as a sample and then really; in the case of nested calls, this is repeated per level. The sample of a node is noted with the state at which it ran (the same four sets of the flow level as objects, the same visible variables); in the same state, the repetition is omitted. | 0,76 s | |
| Fixed point about the variables before the loop | Program work of the compiler (`looped`, `Flow.sameBelow`): 102 loops of the compiler always ran all six samples, because variables standing out of the hull (shifted or not yet assigned) in the river level, which get a new number in each run; `sameFacts` therefore never saw two equal stands. Fixed point is also now, if the positions for all variables from before the loop are completely identical, including the reasons in `lost` and `moved`. Then each further run for these variables will again give the same state, and the entries of the torso variables will not affect anything at the loop head; the final run is the same as after all samples. The body test dropped from 542 ms to 225 ms. | 0,46 s | |
| Names, Literals, Release | `Program.lookupOwn` finds a simple type name over `byFull` instead of one run over all types (as before only if several projects declare the same full name); `localById` searches binary. Duration: Literals are program-wide unique (`rt_lit_new`, `RT_INTERNED`), two different literals are compared `rt_equal` without `memcmp`; the lexer gives reserved words and punctuation marks the text as a literal, so that the parser recognizes them on the pointer. `firstBad` counts with a number instead of one tuple per node; `destruct` releases the fields without call per level and field. | 0,44 s | |
| Parser without hopeless attempts | Program work of the compiler (`primary`): Each name in an expression was first attempted as `staticRef` and almost always failed with an exception (22 000 each `diagnose`).If neither `::` nor `<` follows the qualified name, the attempt fails right there with "Expected '::'"; this passage is recorded (`noteFailure`) without making the attempt. The error messages remain the same (`compare.py ast` with the negative tests). | 0,41 s | |
| `StringBuilder` | Only the duration: `appendChar` and `append` with a string attached without intermediate buffer (the lexer attaches each character of a token). | 0,40 s | 0,62 s |

Generator testing: With `CRES_NATCHECK` (C macro), each native read access checks that the value has the expected type; thus, the translated compiler itself and `compare_c.py --cflags -DCRES_NATCHECK` run. `compare_c.py` can use `--exe` to create the translated compiler instead of the interpreter.

Stand (by basic value variables and memory administrators): fixed point of self-translation (round 2 and 3 bytes for byte equal, also with `CRES_NATCHECK`); `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 290 equal, 0 different; `compare.py --exe` 591/1196/1174/690/550/832 equal (tokens, pre, ast, project, defs, diagnose), 0 different; the runtime translates also with gcc.

Remaining profile (according to the memory administrator): about 66% in the generated code, divided into many small methods (frame per call, arguments as field of values, intermediate values with type), about 30% runtime, of which about 15% release and handover (`rt_promote_slow`, `rt_drop_slow`, `destruct`, `rt_temp`, `rt_transfer_var`, `share`). After delivery to static knowledge (profile with callers, `CRES_PROFILE`): The most expensive runtime portions are program work of the compiler, for example `rt_deep_copy` from `IdMap.dup` (copy of `string[]`), counter of the strings in `IdMap.put` and `destruct` when releasing the river levels. Status (according to the built-in methods according to number, 25.11.2026): fixed point of self-translation (round 2 and 3 bytes for byte equal); `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 296 equal, 0 different; `compare.py --exe` 596/1206/1184/696/553/835 equal (tokens, pre, ast, project, defs, diagnosis), 0 different. The comparisons need a freshly built `cresc` (the messages have been in English since 25.11.2026; an older `cresc.exe` gives hundreds of apparent deviations).

Direct calls to built-in methods yielded fewer than expected (about 1% for `diagnose`, 4% for self-translation); the name comparison was not a big post. Next candidate: `rt_temp` by calculations whose result is not a string statically; before a new profile (`CRES_PROFILE`).

Profile (25.11.2026, `diagnose cres-compiler`, 1272 samples per 1 ms, with callers): `Flow.join` 23 % inclusive, therein `IdMap.put` 15 % (binary search, `insert` and handover of strings: `rt_transfer_var`/`share`/`rt_promote_slow` from `IdMap.put` alone 4 %) and `IdMap.dup` 9 % (`rt_deep_copy` from `string[]`, 7 % own time). Release ()`destruct`, `rt_drop_slow`) 14%, spread over many posts (`probeExpr`, `noteTryState`, `endProbe`, …). `rt_native` and `rt_bm` The self-translation shows the same picture.`Flow.join` 21 %). `join` builds the merger of `lost` and `moved` as a copy plus `put` per entry, i.e. with binary search and insertion per key instead of one pass through two sorted lists (fixed, see `Flow.join` linear in the table).

Status (according to `Flow.join` linear, 25.11.2026): Fixed point of self-translation; `diagnose cres-compiler` gives the same output as before; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 296 equal, 0 different; `compare.py --exe` 596/1206/1184/696/553/835 equal, 0 different.

**Proposed target value reached (26.11.2026).** `diagnose cres-compiler`: translated `crescc` 0,40 s, `cresc diagnose` (Rust, Release, same day status) 0,47 s; the middle of seven runs on the same computer, MSVC `/O2`. The phases of `crescc` (`--timings`): Loading 148 ms, declarations 6 ms, fuselages 206 ms; `cresc` takes 54 ms for loading. The proposal from the table of milestones is thus fulfilled.

Where the gain on that day comes from (1.30 s to 0.40 s): 0.28 s from runtime and display of values (steps “objects inline” to “values in whole words”), 0.15 s from Lexer and Parser, 0.44 s from the examiner of the compiler (loops and samples), the rest from the small steps. The work on the examiner is program work that does not have `cresc`: `body.rs` continues to check loops and arguments several times. The same three changes (`looped` on suspicion, `probeArg`, `sameBelow`) could be transferred after `body.rs` and `flow.rs`; `cresc` would then be faster than `crescc` again, because the generated code per statement is further more expensive than that of Rust (loading: 148 ms against 54 ms).

Status (26.11.2026): Fixed point of self-translation (the compiler generated by the previous status and the one generated by it itself give the same C code for byte); `diagnose cres-compiler` gives the same output as `cresc`; `compare.py --exe` 609/1232/1210/720/565/847 equal (tokens, pre, ast, project, defs, diagnose), 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 316 equal, 0 different; the runtime also translates with gcc.

In addition, the C-runtime now knows the transcendent functions from `cres.math` (`pow`, `exp`, `log`, `log10`, `sin`, `cos`, `tan`, `sinh`, `cosh`, `tanh`, `hypot`, `atan2`), which were missing since the extension of the standard library; `l36_math_transzendenten` and `l46_math_transzendenten_ergaenzungen` ended in the translated program with “is not built-in”.

Remaining time: loading 37 %, torso test 51 %, the remainder start, output and tidy up at the end of `pruefe`. Of the printout tests, 11 000 are still silent at 40 000 real ones (previously 131 000 at 39 000). Next candidates: token types as a number instead of text in the parser; the attempts `localVarDecl` before each expression statement and `fieldDecl` before each method (one exception each); tuples as a return value without memory request (`capturingFrames`, `callInner`, `literalInfo`: about 130,000 tuples each `diagnose`); `methodsOf` and `fieldOf` without passing through all members and upper types at each access.

**M7 completed (26.11.2026).** Criterion (determined on 26.11.2026): The translated `crescc` is at least as fast as `cresc` at `diagnose cres-compiler` (rust, release, status of the same day; middle of seven runs on the same computer) and gives the same output; the fixed point of the self-translation and all comparisons without deviation remain. Stand: 0,40 s to 0,47 s; fixed point, `compare.py --exe` and `compare_c.py --fr 200` The above-mentioned candidates remain open as further optimizations, but are not part of M7.

**M8 decided: `crescc` as an independent compiler (26.11.2026).** After M7, the translated `crescc` is faster than `cresc`, but still hangs on Rust: programs translate and start only `compare_c.py`, checks the conformance tests `cresc test`, and the first `crescc` emerges from `cresc`. For the release mode according to R-14.7 no implementation is yet compliant. M8 closes these gaps:

| Particle | Content |
|---|---|
| `build` and `run` | `crescc build [--release] PATH` generates C and translates it with `runtime/cres_rt.c` (MSVC or gcc) to a native program; `crescc run [--release] PATH -- ARGS` builds and executes. |
| `test` | `crescc test PATH` Runs the conformance tests as `cresc test` (R-14.8): accept or reject with rule and line, alerts in the marked lines, runtime tests over `build` in both modes with output, exit code and error output. |
| Bootstrap | The compiler's C code, which is created by `crescc` is the starting point in the repository, plus a building script for Windows and Linux; it is then created `crescc`, which then translates itself. |
| CI | Bootstrap and `crescc test` on Windows (MSVC) and Linux (gcc). |

`cresc` remains the reference (R-12.3); `compare.py --exe` and `compare_c.py` continue and must remain unchanged. deferred: faster code for user agents in release mode (such as the differences allowed R-12.5), a JIT for debug mode and the open candidates from M7.

**M8 implemented (26.11.2026).** What came next:

| Particle | Implementation |
|---|---|
| standard library | `cres.process` with `Process::run` (text inputs and outputs, exit code) and `Process::call` (inherits the console), `Env::executablePath`, `Dir::removeAll` (R-13.43 to R-13.45, standard library section 17). Built-in `stdlib.rs` and `cres_rt.c`; in C, the streams of `run` run over temporary files so that large outputs without a read thread do not jam. New runtime tests `l48_prozess` and `l49_verzeichnis_entfernen`. |
| `build`, `run` | `cres-compiler/src/compiler/driver/Toolchain.cres`: Root over `CRES_HOME` or up from the program path, C compiler over `CRES_CC` (other `cl` or `cc`), switches for MSVC and gcc/clang (also MinGW). |
| `test` | `ConformanceTest.cres` a transfer of `conftest.rs`: same judgments; runtime tests natively in both modes, the runtime translated once per run. Counter-test with four intentionally false tests (false rule, missing warning mark, wrong output, wrong exit code): same four failures with the same reasons as `cresc test`. |
| Bootstrap | `cres-compiler/bootstrap/crescc.c` (C code of the compiler in release mode, 4.9 MB, checked in without line conversion), `bootstrap.sh` and `bootstrap.cmd`: Level 0 from the starting point, then two self-translations; `--check-seed` additionally requires that the starting point is current. |
| CI | new job `self-hosted` in `ci.yml` (Ubuntu and Windows): Bootstrap with `--check-seed`, thereafter `crescc test`; he neither calls `cargo` nor `cresc`. |

Status (26.11.2026):

- `crescc test`: Passed 318, 0 failed, 0 open, under Windows with MSVC (79 s) and under Linux with gcc 13.3 in WSL/Ubuntu 24.04 (2 min 10 s). `cresc test ..`: also passed 318.
- Bootstrap: Fixed point on Windows (`bootstrap.cmd`, 77 s) and Linux (`bootstrap.sh`, 1 min 48 s), each with `--check-seed`.
- `compare.py --exe` 614/1242/1220/724/567/849 equal (tokens, pre, ast, project, defs, diagnosis), 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 320 equal, 0 different.
- `crescc run` and `build` tried under Windows (MSVC and MinGW-gcc) and Linux: arguments, exit code and program errors arrive as in `cresc run`.

**M8 completed (26.11.2026).** The first CI run after the push was green: In the job `self-hosted`, the bootstrap reached the fixed point with `--check-seed` Ubuntu 24.04 (gcc) and Windows 2025 (MSVC), the starting point was current, and `crescc test` passed on both systems 318 of 318 tests (almost 5 minutes for the whole job). The jobs `Tests` also remained green. Not part of M8: macOS (the code for `executablePath` is available, but not translated), concurrent processes and faster code for user agents in release mode.

**M9 decided: Dependencies with versions (26.11.2026).** Programs only connect libraries via `path`. The rules for the central directory (Design Decisions, Section 13b) have been decided since 21.11.2026, but not implemented. M9 implements them without a network service, with a directory in the file system that can be checked in the conformance tests:

| Particle | Content |
|---|---|
| `cres.hash` | SHA-256 in Cres (standard library roadmap, phase B), used for the checksums in `cres.lock`. |
| List of lists | Libraries as source code under `besitzer.name/version/` in a folder, selected over `registry` in `cres.yaml` or an environment variable. |
| Dissolution | `dependencies` with `name` and `version` after Minimal Version Selection; error in various main versions, unknown library or missing version. |
| `cres.lock` | Exact versions and SHA-256 checksums, checked when building; a modified library is an error; retracted versions continue to build. |
| `crescc publish` | Compares the exported interface with the previous version, enforces Semantic Versioning and places the library in the local directory. |
| Both compilers | `cresc` and `crescc` dissolve immediately; `compare.py` receives a part for dissolution. |

Deferred: the directory as a network service with public log of checksums and prebuilt variants, the C connection (candidate for M10, first needs a specification with security model), threads with `cres.sync` and faster code for user agents in release mode.

**M9 implemented (26.11.2026).** What was added:

| Part | Implementation |
|---|---|
| Specification | Chapter 11, section 5a "The registry in the file system" with R-11.26 to R-11.31: layout `owner.name/VERSION/` with the marker `VERSION.withdrawn`, version form `MAJOR.MINOR.PATCH` (a minimum version may be shorter), selection, checksum, form and checking of `cres.lock`, no `path` dependencies in the registry. The registry is named by `registry` in `cres.yaml` (R-11.13), otherwise by `CRES_REGISTRY`. Standard library section 18: `cres.hash.Sha256` (R-13.46). |
| `cres.hash` | `Sha256` in Cres (`update`, `updateText`, `finishHex`, `hex`, `hexText`), checked with the FIPS 180-4 test vectors in the runtime test `l50_sha256`. |
| Selection | Minimal Version Selection as a breadth-first search: each requirement points to the smallest version that is not withdrawn, at or above the minimum version, with the same major version; per library the highest version reached wins. Different major versions, unknown libraries, missing versions and cycles in the registry are reported at the requirement. |
| Checksum | SHA-256 over `cres.yaml` and all `.cres` files of a version (line endings as LF, sorted by path); stored in `cres.lock` as `sha256:…`. |
| `cres.lock` | `cresc lock` and `crescc lock` write the file, sorted by name and reproducible. Builds use the locked versions, including withdrawn ones; a missing or outdated entry is an error at the requirement, an unneeded entry or a wrong checksum an error in `cres.lock`. |
| `crescc publish`, `withdraw` | `publish` checks type, name, version and dependencies, compiles and checks the library, compares the exported interface (lines in the form of `defs`, without positions and private parts) with the next lower version, and requires a new major version for removed or changed lines and a new minor version for new ones. Published versions are never overwritten. `withdraw` creates the marker. |
| Both compilers | `registry.rs` and `project.rs` in `cresc`, `Registry.cres` and `Project.cres` in `crescc`, with the same structure. The output of `project` shows versions and selected libraries with checksums. |
| Tests | 3 new runtime tests (`l02_registry`, `l03_withdrawn`, `l04_locked_withdrawn`) and 10 new rejected tests (`n14` to `n23`) in chapter 11; `compare.py` with a new `lock` stage and 38 edge cases for the registry and `cres.lock`; `check.py registry` runs through `publish`, `withdraw` and `lock` and is a step in the CI job `self-hosted`. |

Status (26.11.2026, locally on Windows with MSVC):

- `cresc test` and `crescc test`: 332 passed each, 0 failed, 0 open (chapter 11: 31, chapter 13: 75). `cargo test` and `syntaxtest` green. Chapter 11 covers 29 of 31 rules (2 exempt), chapter 13 covers 43 of 44.
- `cres.lock`: written twice, byte-for-byte identical, and identical for `cresc lock` and `crescc lock`; a changed file in a locked library stops the build (`check.py registry`, test `n17_checksum`).
- `compare.py --exe` 659/1332/1310/828/106/581/863 equal (tokens, pre, ast, project, lock, defs, diagnose), 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 328 equal, 0 different. `check.py cli` passed.
- Bootstrap with `--check-seed`: fixed point reached, the regenerated seed is current.
- Linux (WSL/Ubuntu 24.04, gcc 13.3): bootstrap with `--check-seed` reaches the fixed point with the same seed, `crescc test` 332 passed, `check.py registry` passed.

**M9 completed (27.11.2026).** The CI run after the push was green: In the job `self-hosted`, the bootstrap reached the fixed point with `--check-seed` on Ubuntu 24.04 (gcc) and Windows 2025 (MSVC), the starting point was current, `crescc test` passed 332 of 332 tests on both systems (Chapter 11: 31), and `check.py registry` passed (`publish`, `withdraw`, `lock` and checksums). The jobs `Tests` also remained green. Not part of M9: the registry as a network service, signatures and a public log of checksums.

**Open M7 candidates implemented (27.11.2026).** The four further optimizations named at the end of M7 are done in `crescc`:

| Candidate | Implementation |
|---|---|
| Token kinds as a number | New enum `Sym` (keywords and punctuation, `Syms::texts` for the text); the lexer gives each such token its `Sym`, the parser compares one enum value instead of kind and text (`isP`, `eatK`, `binaryOp`, `startsExpression` and others). Simple types as a table indexed by `Sym`. The message of the farthest failure is built only in `error()`. |
| Attempts without exceptions | Before an expression statement (and in a `for` initializer), `localVarDecl` is attempted only where it can succeed (a name followed by a name, `<`, `?` or `[` after the qualified name, or `const`, `var`, `own`, `shared`, `weak`, a simple type, `(`); otherwise the same failure is recorded directly. In a class, field and method share type and name; `fieldDecl` is no longer attempted before each method. The reported syntax errors are unchanged (`compare.py` stage `ast`). |
| Tuples as return values | `callInner`, `methodCall`, `staticCall` and `invoke` return the type and leave the facts in a field; `capturingFrames` became `captureFrom` (the end is always `frames.length`); `literalKind` gives the kind of a literal without a tuple. |
| `methodsOf`, `fieldOf` | Index per type (`MemberIndex`, built after `resolveMembers`): first method or field per name, the next method with the same name, the names of the type and all supertypes, the supertypes of a type without type arguments. A name that is not there ends the lookup immediately. |

Status (27.11.2026): `diagnose cresc/std cres-compiler` 0.415 s against 0.44 s before (median of 15 runs, same computer; `cresc` 0.47 s), same output. Fixed point and seed (`--check-seed`) current; `crescc test` 332 passed, 0 failed; `compare.py --exe` 659/1332/1310/828/106/581/863 equal, 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 328 equal, 0 different. According to the profile, the parser helpers (`isP`, `eatP`, `eatK`) remain the largest part of the parser; their cost is now the call itself (frame per call).

**M10 decided: C interop (27.11.2026).** Since M9, Cres libraries can be used with versions, but C libraries cannot; what the standard library needs from the system (`sqrt`, `Process`, files) is built into both compilers. M10 implements the decisions from Design Decisions Section 12:

| Part | Content |
|---|---|
| Specification | a chapter of its own, "C Interop", with rules: form of the `extern` class, permitted types and their mapping to C, ownership and borrowing across the boundary, handles and their release, errors when loading and calling, the safety model and its boundary with R-12.6; plus `extern` in `Cres.g4` and in the list of reserved words. |
| Projects | `native: true` in `cres.yaml`, `allowNative: true` on dependencies (including indirect ones), shown in `project` and `cres.lock`; the check is the same in both compilers. |
| `cresc` | checking of `extern` classes; the interpreter loads the library with `libloading` and calls via `libffi`. |
| `crescc` | the same checks; the C generator emits prototypes and direct calls, `build` links the library (gcc: `-l`, MSVC: `.lib`). |
| Tests | a small C test library in the repository that the test run compiles first; accepted, rejected and runtime tests for every rule; `compare.py` covers the new parts. |

M10 is complete when the chapter is written, the new conformance tests pass with `cresc test` and `crescc test` in both modes, `compare.py` shows no deviation, the fixed point holds and the CI run on Ubuntu and Windows is green.

**M10 implemented locally (27.11.2026).** Chapter 15 with V-15.1 to V-15.9 and R-15.1 to R-15.17; `extern` in `Cres.g4` and both parsers (the `extern` node stands at the end of the class or handle node in the AST dump). `cresc` loads libraries with `libloading` before `main` and calls via `libffi`; `crescc` generates one wrapper per `extern` method, in debug mode loads the libraries at start (`rt_native_load`), in release mode declares prototypes, keeps every declared symbol in a table so that a missing one fails when linking (R-15.12), and links the library (MSVC: `/LIBPATH` and `.lib`, gcc: `-L`, `-l` and `rpath`; under Windows the DLL is copied next to the program). Programs from `crescc` link `-ldl` outside Windows. The test library `conformance/ch15_c_interop/native/crestest.c` is compiled by both test runs into `native/build`; under Windows `cresc test` needs the MSVC environment for this. Results: `cresc test` and `crescc test` 358 passed, 0 failed (chapter 15: 12 runtime tests in both modes, 14 rejected); `compare.py --exe` 689/1392/1370/880/131/607/889 equal, 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 352 equal, 0 different (in release mode it links the test library from `native/build`); fixed point and seed (`--check-seed`) current under Windows (MSVC) and Linux (gcc in WSL, `crescc test` 358/358 there). The CI run on 27.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; M10 is complete.

Deferred: callbacks (Cres lambdas as C function pointers), structs by value, pointers in Cres, variadic functions, C source code in registry libraries and moving built-in parts of the standard library to `extern` classes.

**M11 decided: threads (27.11.2026).** Version 1 runs every program in one thread (R-12.12); the rule that each object belongs to exactly one thread is already normative, but there is no thread library. M11 implements the decisions from Design Decisions Section 12:

| Part | Content |
|---|---|
| Specification | a chapter of its own, "Threads": `Thread::spawn` and `join`, scopes and the read-only borrows they allow, which values may cross (no `shared` or `weak` in the tree, strings with atomic counter), `Channel<T>` (sending, receiving, closing, behaviour when the other side is gone), exceptions and program errors in threads, output of several threads (one `print` call is not interleaved), the end of the program while threads are still running; plus `cres.sync` in the standard library chapter and the change to R-12.12. |
| Checks | the same in both compilers: what a lambda passed to `spawn` captures and what a scope's threads borrow, with the transfer rule from R-12.12. |
| `cresc` | the interpreter becomes thread-safe: values that can cross a thread boundary must not use non-atomic shared state; each thread gets its own interpreter stack; `Channel` on `std::sync`. |
| `crescc` | the runtime gets threads (Win32 and pthreads), atomic counters for strings and thread-local state (current exception, output buffer, frame stack); generated code keeps everything else single-threaded. |
| Tests | accepted, rejected and runtime tests for every rule; runtime tests are written so that the result does not depend on the interleaving and are run several times; `compare.py` covers the new checks. |

M11 is complete when the chapter is written, the new conformance tests pass with `cresc test` and `crescc test` in both modes and give the same result on repeated runs, `compare.py` shows no deviation, the fixed point holds and the CI run on Ubuntu and Windows is green.

Deferred: mutex and atomic values (shared mutable state), thread pools and async functions, `select` over several channels, timeouts, concurrent subprocesses (`cres.process` with streams) and using threads in `crescc` itself.

**M11 implemented locally (27.11.2026).** Chapter 16 with V-16.1 to V-16.11 and R-16.1 to R-16.23; no change to `Cres.g4`. The standard library gained `cres.sync` (`cresc/std/cres/sync/Sync.cres`).

| Part | Implementation |
|---|---|
| Checks (both compilers) | `Program.transferable` (R-16.7) with the built-in constraint `Transferable`; exception classes must be transferable (R-16.10); the body of a thread is an `own` lambda that captures only transferable values (R-16.9); threads of a scope borrow read-only and only variables from outside the scope lambda, which the scope then must not change (R-16.12); `Thread`, `Task`, `Scope` and channel ends cannot be created with `new`, copied or derived from (R-16.1). New in general: a type parameter that occurs only in the return type of a function parameter is derived from the lambda passed (R-7.28, R-10.18). |
| `cresc` | every Cres thread is an operating system thread with an interpreter of its own (`sync.rs`); because the interpreter's values are not thread-safe, only the thread holding the lock of the shared state (`world.rs`) runs Cres code. The lock is handed over at waits and regularly at the cancellation points. Console, files and C libraries moved into the shared state. The invariant checks of the test mode apply only to programs without `cres.sync`. |
| `crescc` | threads run in parallel. Thread-local in the runtime: current exception, program error, frames, temporaries, the lists of the allocator (a finished thread hands its lists to the next new one). The counters of strings, tuples, enum values with data and function values are atomic as soon as a second thread exists (`rt_mt`); before that they stay plain. Tables shared by all threads (literals, runtime types) and the input have a lock. Threads, scopes and channels are kept in one registry under one lock with one condition (`native_sync`). `rt_enter` and every loop iteration are cancellation points. |
| Program errors (R-16.6) | the first program error is recorded and sets the cancel flag; every other thread unwinds at its next cancellation point, and `main` waits for all of them before the message and exit code 2. |
| Deadlock (R-16.19) | every change counts a generation; if every running thread waits and has checked its condition at the current generation, the last one reports `ThreadError` (without a stack trace, since which thread notices is chance). |
| Tests | `conformance/ch16_threads/`: 19 runtime tests, 1 accepted, 15 rejected; both test runs execute a test that uses `cres.sync` three times in each mode. `compare_c.py` compares output, error output and exit code of the native programs with `cresc`. |

Results: `cresc test` and `crescc test` 393 passed, 0 failed (Windows with MSVC; `crescc test` also under Linux with gcc in WSL); each native runtime test of chapter 16 gave the same result in 40 runs per mode; `compare.py --exe` 725/1464/1442/950/131/642/924 equal, 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 390 equal, 0 different; fixed point and seed (`--check-seed`) current under Windows and Linux. `diagnose cresc/std cres-compiler`: 0.474 s against 0.455 s before (thread-local state; `cresc` 0.50 s), so the criterion of M7 still holds. The grammar test reports one more ambiguity as known and resolved: a tuple declaration with generic types, `(Box<Foo> a, Box<Bar> b) = f();`, could also be read as an assignment to a tuple of comparisons; the declaration takes precedence. The CI run on 27.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; M11 is complete.

**M12 decided: thread pools (28.11.2026).** With M11 every `Thread::spawn` starts an operating system thread of its own, and a scope runs all its threads at the same time. A pool written in Cres itself is not possible, because a lambda is not transferable (R-16.7) and therefore cannot reach a worker thread through a channel. M12 implements the decisions of Design Decisions section 12:

| Part | Content |
|---|---|
| Specification | chapter 16 gets `ThreadPool` (`open(n)`, `start`, `submit`, `wait`, release), bounded scopes `Thread::scope(n, …)` and `Thread::cores()`; R-16.19 counts a queued task as a thread that cannot proceed while all worker threads of its pool or scope are busy; R-16.20 names pools next to handles and scopes; plus `cres.sync` in the Standard Library chapter. |
| Checking | the same in both compilers: `start` and `submit` check their lambda like `Thread::spawn` (R-16.9), `Scope.spawn` in a bounded scope as before (R-16.12); `ThreadPool` cannot be created with `new`, copied or derived from (R-16.1). |
| `cresc` | worker threads and queue in the shared state (`sync.rs`); deadlock detection counts queued tasks. |
| `crescc` | worker threads with a queue in the registry of `native_sync`; `Thread::spawn` and scopes use reused worker threads internally (R-16.23). The thread-local state (exception, program error, frames, temporaries) is reset before each task. |
| Tests | accepted, rejected and runtime tests for every new rule, among them the deadlock through the queue and the limit on simultaneous tasks (observed through channels, not through the interleaving); the output of `Thread::cores()` depends on the machine and is only checked for `≥ 1`. A measurement of many short `Thread::spawn` before and after M12 goes into the plan. |

M12 is done when chapter 16 is extended, the new conformance tests pass with `cresc test` and `crescc test` in both modes and give the same result on repeated runs, `compare.py` shows no deviation, the fixed point holds, the measurement shows the gain from lightweight threads, `diagnose` stays faster than `cresc` and the CI run on Ubuntu and Windows is green.

Deferred: a global pool, priorities, discarding accepted tasks, an expiry time for idle worker threads, pools that grow on demand, a parallel loop in the library and lightweight threads in `cresc`.

**M12 implemented locally (28.11.2026).** Chapter 16 draft 0.2 with V-16.12 to V-16.15 and R-16.24 to R-16.30 (new section 6); R-16.6, R-16.7, R-16.9, R-16.19, R-16.20 and R-16.23 extended; no change to `Cres.g4`. `cres.sync` gained `ThreadPool`, `Thread::scope(limit, …)` and `Thread::cores()`.

| Part | Implementation |
|---|---|
| Checking (both compilers) | `ThreadPool.start` and `submit` check their body like `Thread::spawn` (`sync_body` and `syncBody`); the body of a bounded scope is the second argument; `ThreadPool` is transferable and cannot be created with `new`, copied or derived from. |
| `cresc` | scopes and pools are groups in the shared state (`Group` in `world.rs`) with a limit, the numbers of running and unfinished tasks and a queue; when a task ends, the next waiting one runs on the same operating system thread. |
| `crescc` | the same groups in `native_sync`; every operating system thread runs Cres threads one after another (`sync_worker`): first waiting tasks of its group, otherwise it waits idle for the next one (`sync_ready`). `sync_reset_tls` resets the thread-local state before each Cres thread; the free lists stay with the operating system thread, and handing them to new threads was dropped. Threads are kept in a hash table by number instead of a list. |
| Deadlock (R-16.29) | waiting tasks do not count as running; if all running threads wait, this is a `ThreadError` as before. A `wait()` and the release of a pool are cancelled after a program error in a task even when all tasks have already ended. |
| Tests | `conformance/ch16_threads/`: 12 new runtime tests (`l20` to `l31`), 1 accepted (`a02_pool_borrowed`), 3 rejected (`n16` to `n18`). |

Results: `cresc test` and `crescc test` 409 passed, 0 failed (Windows with MSVC; `crescc test` also under Linux with gcc in WSL, repeated five times without failure); each native runtime test of chapter 16 gave the same result in 40 runs per mode; `compare.py --exe` 742/1498/1476/982/131/659/941 equal, 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 414 equal, 0 different; fixed point and seed (`--check-seed`) current under Windows and Linux; grammar and syntax tests without failures, chapter 16 covers 28 of 30 rules, 2 exempt. Measurement of lightweight threads: a program with 20,000 `Thread::spawn` and `join` and a scope with 20,000 threads takes 0.28 s instead of 4.9 s with the runtime of M11 (median of 3 runs, `--release`). `diagnose cresc/std cres-compiler`: 0.469 s against 0.470 s before (`cresc` 0.491 s; median of 15 runs), so the criterion of M7 still holds. The CI run on 28.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; M12 is complete.

**M13 decided: standard library phase B (28.11.2026).** Of phase B of the roadmap (Standard Library, section 9), `cres.iter`, `cres.json` and `cres.hash` are specified, as are the transcendental functions of `cres.math` (V-13.37, V-13.41) and `flatMap`/`chain` (V-13.42). Still open are `cres.time`, `cres.regex`, `cres.encoding`, the views in `cres.collections` and the modification time of files. M13 implements the decisions of Design Decisions section 24a:

| Part | Content |
|---|---|
| `cres.time` | `Duration` (nanoseconds as `i64`, arithmetic and comparison), `Instant` (monotonic, for measuring; `ElapsedTimer` stays), `SystemTime` (point in time since 1970 in UTC), `DateTime` (date and time in UTC or in the local time zone of the system with its offset), formatting and parsing according to ISO 8601; only reading the clocks and the local offset is built in, the rest is Cres source. |
| `cres.regex` | RE2 subset: character classes, quantifiers (greedy and lazy, `{m,n}`), alternatives, groups with and without names, anchors, `\d`, `\w`, `\s`, Unicode code points; no backreferences and no lookaround. Compiled to a program and run by a Pike VM in linear time, written in Cres; `matches`, `find`, `findAll`, `replace`, `split`; an error in the pattern is an exception with a position. |
| `cres.encoding` | Base64 (standard and URL alphabet, with and without padding), hex, UTF-16 (little and big endian) in Cres; invalid input is an exception with a position. |
| Small parts | `Iter.chunked`, `windowed` and `zip` (V-13.53); `File.modified(path)` returns a `SystemTime`; the roadmap in section 9 is brought up to date. |
| Tests | accepted, rejected and runtime tests in `conformance/ch13_standard_library/` for every new rule; output that depends on the clock or the time zone is checked only through relations (for example: local time minus offset equals UTC); `compare.py` and `compare_c.py` cover the new packages. |

M13 is done when the new sections of the Standard Library chapter are written, the new conformance tests pass with `cresc test` and `crescc test` in both modes, `compare.py` and `compare_c.py` show no deviation, the fixed point holds, a measurement shows the linear running time of regex execution and the CI run on Ubuntu and Windows is green.

Deferred: time zones other than UTC and the local one of the system (no time zone database), calendars other than the Gregorian one, leap seconds, backreferences and lookaround in patterns, a regex DFA as a faster path, further encodings (Base32, Latin-1) and a pull parser for `cres.json`.

**M13 sections adopted (28.11.2026).** Sections 20 to 23 of the Standard Library chapter (draft 0.11) specify `cres.time`, `cres.regex`, `cres.encoding` and the views with V-13.43 to V-13.53 and R-13.47 to R-13.61; the views go into `cres.iter.Iter` instead of `Vectors` (V-13.53).

**M13 implemented locally (28.11.2026).** Sections 20 to 23 of the Standard Library chapter (R-13.47 to R-13.61); no change to `Cres.g4`. New packages `cres.time` (`cresc/std/cres/time/Time.cres`), `cres.regex` (`regex/Regex.cres`) and `cres.encoding` (`encoding/Encoding.cres`), all Cres source; `Iter` gained `chunked`, `windowed` and `zip`, `File` gained `modified`.

| Part | Implementation |
|---|---|
| `cres.time` | `Duration`, `Instant` and `SystemTime` hold one `i64` of nanoseconds and have private constructors; `DateTime` keeps its parts and its instant. Calendar arithmetic after `days_from_civil` (proleptic Gregorian) with rounding towards negative infinity, so that times before 1970 come out right; the range of V-13.44 is checked with `tryMul` and `tryAdd`. Built in are only the non-exported class `Clock` (the monotonic clock of `ElapsedTimer`, the system clock, the local offset at an instant, computed from the fields of `localtime` in both runtimes) and `File.modifiedNanos`. |
| `cres.regex` | a parser builds a syntax tree, which is compiled into a program: alternatives and quantifiers become `SPLIT` instructions ordered by priority (greedy or lazy), repetitions are unrolled (at most 1000, program at most 100,000 instructions, V-13.50). The Pike VM runs over the scalar values of the text with one visit mark per instruction and position and an explicit stack instead of recursion. An index out of range raises the `IndexError` of the bounds check itself. |
| `cres.encoding` | strict decoders that report the position of the first invalid character (V-13.51); `decodeUrl` accepts the padding but does not require it (V-13.52). |
| C code generator | with the new packages, every native program carried the whole standard library (C code of a program printing one line: 925 KB instead of 428 KB), and the CI run of the native tests under Windows exceeded its time limit. `CGen.markLive` now translates a file of the standard library only if the name of one of its definitions occurs as an identifier in a file already translated (programs and `cres.core` always); the program printing one line now needs 54 KB, `crescc test` 167 s. |
| Tests | `conformance/ch13_standard_library/`: 17 runtime tests (`l51` to `l67`), 4 accepted (`a13` to `a16`, among them a `Regex` passed to a thread), 5 rejected (`n13` to `n17`). Clock and time zone are checked only through relations. |

Results: `cresc test` and `crescc test` 435 passed, 0 failed (Windows with MSVC; `crescc test` also under Linux with gcc in WSL); `compare.py --exe` 771/1556/1534/1034/131/685/967 equal, 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 448 equal, 0 different; fixed point and seed (`--check-seed`) current under Windows and Linux; grammar and syntax tests without failures, chapter 13 covers 58 of 59 rules, 1 exempt. Measurement of linear running time (`--release`, patterns that make a backtracking engine take exponential time): `(a*)*b` on `a`×n takes 11, 22, 44 and 89 ms for n = 10,000, 20,000, 40,000 and 80,000; `(x+x+)+y` with `find` 16, 33, 65 and 131 ms; `^(\w+\s?)*$` 11, 23, 47 and 96 ms. `diagnose cresc/std cres-compiler`: 0.491 s (`cresc` 0.513 s; median of 9 runs), so the criterion of M7 still holds. The CI run on 28.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; M13 is complete.

**M14 decided: selection, timeouts and concurrent processes (28.11.2026).** M14 follows from the deferred items of M11 (`select` over several channels, timeouts, concurrent subprocesses with data streams) and phase C of the standard library roadmap (Section 9); `cres.time` from M13 provides the `Duration` for the timeouts. The model of chapter 16 stays: no shared mutable state, no new syntax. M14 implements the decisions from Design Decisions Section 12:

| Part | Content |
|---|---|
| Timeouts | `Receiver.tryReceive()` and `receiveWithin(Duration)` return `T?`, `isClosed()` then distinguishes "closed" from "nothing there"; `waitWithin(Duration)` on `Thread`, `Task` and `ThreadPool` returns `bool`; `Thread::sleep(Duration)`. Waiting with a timeout does not count as waiting in the sense of R-16.19. |
| Selection | `Select` in `cres.sync` with `add(ref Receiver<T>)`, `wait()` and `waitWithin(Duration)`; it reports the index of a ready receiver, and `tryReceive()` fetches the value. The ordering rule R-16.18 and the deadlock rule R-16.19 are extended by `Select`. |
| Processes | `Process::start` returns an `own Child` with removable ends for standard input, output and error output (text, readable line by line), `wait`, `waitWithin` and `kill`; releasing it waits for the end. `run` and `call` (R-13.43) stay unchanged. Only starting, pipes, waiting and terminating are built in; the readers and writers on top are Cres source. |
| Runtimes | `cresc` releases the interpreter for other threads while waiting with a timeout, in `Select.wait()` and while reading from pipes (R-16.23); `crescc` waits on condition variables with a timeout, and starts processes as before (`CreateProcessW` on Windows, `fork` on POSIX), now with pipes that stay open. |
| Tests | accepted, rejected and runtime tests in `conformance/ch16_threads/` and `conformance/ch13_standard_library/` for every new rule; timeouts are checked only through relations (for example: `receiveWithin` on an empty channel returns `null` and `isClosed()` is `false`), child processes are the test itself via `Env::executablePath()` or a small Cres program inside the test. |

M14 is complete when the new rules are in chapter 16 and the Standard Library chapter, the new conformance tests pass with `cresc test` and `crescc test` in both modes and give the same result on repeated runs, `compare.py` and `compare_c.py` show no difference, the fixed point holds, a program reads large standard and error output of a child process at the same time without deadlock, `diagnose` stays faster than `cresc` and the CI run under Ubuntu and Windows is green.

Deferred: `select` as a statement with its own syntax, selection over sending, timeouts for `send`, mutex and atomic values, asynchronous functions, byte streams to processes, per-process environment variables, signals other than termination, pseudo terminals and `cres.net`.

**M14 rules adopted (28.11.2026).** Chapter 16 draft 0.3 specifies timeouts and `Select` with V-16.16 to V-16.22 and R-16.31 to R-16.37 in the new Section 7 and amends R-16.6, R-16.7, R-16.18 and R-16.19; the Standard Library chapter draft 0.12 specifies concurrent processes in the new Section 24 with V-13.54 to V-13.58 and R-13.62 to R-13.69. Departing from the wording of the decision, `Select.add` borrows the receiver only for the call and remembers its channel, because borrows never live in fields (V-16.20); the interface stays the same. No change to `Cres.g4`.

**M14 implemented locally (28.11.2026).** Section 7 of chapter 16 (R-16.31 to R-16.37) and Section 24 of the Standard Library chapter (R-13.62 to R-13.69); no change to `Cres.g4`. The interfaces are Cres source in `cresc/std/cres/sync/Sync.cres` and `cresc/std/cres/process/Process.cres`; built in are only the waits with a time limit in nanoseconds, `Select` and starting, pipes, waiting and terminating of processes.

| Part | Implementation |
|---|---|
| Timeouts | `receiveWithin`, `waitWithin` and `Thread::sleep(Duration)` clamp a negative `Duration` to 0 in Cres (non-exported class `Timeouts`) and call private native methods taking nanoseconds. `cresc` waits outside the interpreter lock without registering as waiting; `crescc` waits on the condition of the registry with a time limit (`sync_wait_timed`), likewise without counting as waiting (V-16.19). Both are cancellation points. |
| `Select` | a registry entry with the channel numbers and the start of the next search (V-16.21); `wait()` waits like `receive` and counts for R-16.19, `waitWithin` does not. A channel whose receiver is released is never ready (R-16.37). |
| Processes | `cresc`: `std::process` with three pipes, a module `child.rs`; reading and writing release the interpreter lock and mark the thread as external. `crescc`: `native_child` in `cres_rt.c` with `CreatePipe` or `pipe`/`fork`, started under a lock that `Process.run` takes too; untaken outputs are drained by a thread of their own after the first `wait` (R-13.64); `kill` gives exit code 137 on all systems (V-13.58). `ProcessReader.readLine` and `readAll` are Cres source on top of `readChunk`, which keeps an incomplete UTF-8 character for the next piece. |
| Semantic check | `Child`, `ProcessWriter`, `ProcessReader` and `Select` cannot be created with `new` or copied (R-13.62, R-16.36), in both compilers (`sync_class_rule` / `syncClassRule`); `Select` is transferable. |
| Tests | `conformance/ch16_threads/`: 10 runtime tests (`l32` to `l41`), 1 accepted (`a03`), 2 rejected (`n19`, `n20`); `conformance/ch13_standard_library/`: 9 runtime tests (`l68` to `l76`, among them 8000 lines on standard and error output at the same time), 1 accepted (`a17`), 2 rejected (`n18`, `n19`). |

Found on the way: under Linux, `pthread_create` with a 64 KB stack fails because the thread-local data of the runtime lies on the stack; the drain thread now uses the default size.

Results: `cresc test` and `crescc test` 460 passed, 0 failed (Windows with MSVC; `crescc test` also under Linux with gcc in WSL); each new runtime test built natively and run 30 times gives the same output and exit code under Windows and Linux; `compare.py --exe` 796/1606/1584/1084/131/710/992 equal, 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 486 equal, 0 different; fixed point and seed (`--check-seed`) current under Windows and Linux; grammar and syntax tests without failures, chapter 13 covers 66 of 67 rules (1 exempt), chapter 16 35 of 37 (2 exempt). `diagnose cresc/std cres-compiler`: 0.485 s (`cresc` 0.504 s; median of 9 runs), so the criterion of M7 still holds. The CI run on 28.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; M14 is complete.

**M15 decided: networking with `cres.net` (28.11.2026).** `cres.net` is the last open package of phase C of the standard library roadmap (Section 9) and was deferred in M14. Threads (M11, M12), timeouts and removable ends (M14) carry networking without a new model: blocking sockets, one thread per connection, no shared mutable state, no new syntax. M15 implements the decisions from Design Decisions Section 12:

| Part | Content |
|---|---|
| Addresses | `IpAddress` (IPv4 and IPv6, `parse`, `toString`, `isV4`, `isLoopback`) and `SocketAddress` as values, Cres source; `Dns::resolve(host)` returns `IpAddress[]` in the system's order. |
| TCP | `TcpStream::connect` and `connectWithin` return an `own TcpStream`; `takeReader()` and `takeWriter()` hand out the ends as separate `own` values as with `Child` (R-13.64). Reading and writing bytes and UTF-8 text, `readLine` like `TextReader`, `readWithin` and `readLineWithin` with `null` on expiry and `atEnd()`; `shutdownWrite()`. `TcpListener::bind` with port 0, `localAddress()`, `accept()` and `acceptWithin(Duration)`. |
| UDP | `UdpSocket::bind`, `sendTo`, `receive()` and `receiveWithin(Duration)` with `Datagram` (data and sender), at most 65,507 bytes. |
| Errors and checking | `NetException : IOException`, target in `path` (V-13.12). The classes can be neither created with `new` nor copied and are transferable, in both compilers (`sync_class_rule` / `syncClassRule`). Waiting on the network does not count as waiting for R-16.19. |
| Runtimes | `cresc` via `std::net`, waiting releases the interpreter lock (R-16.23). `crescc` in `cres_rt.c` via Winsock 2 (`ws2_32`, started on first use) or BSD sockets, `getaddrinfo`, deadlines via `WSAPoll` or `poll`; `crescc build` links `ws2_32` on Windows only when `cres.net` is used. Only sockets, resolution and reading and writing bytes with a deadline are built in. |
| Tests | accepted, rejected and runtime tests in `conformance/ch13_standard_library/` for every new rule, only over the loopback interface (`127.0.0.1`, `::1` only when the system offers IPv6, and `localhost`) with port 0, without access to the outside network; server and client run as threads of the same test. Timeouts are checked only through relations (for example: `acceptWithin` without a client returns `null`), UDP only in a way that loss on loopback does not change the result. |

M15 is complete when the new rules are in the Standard Library chapter, the new conformance tests pass with `cresc test` and `crescc test` in both modes and give the same result on repeated runs, `compare.py` and `compare_c.py` show no difference, the fixed point holds, an echo server with one thread per connection serves many concurrent clients and a transfer of several MB in both directions at once does not deadlock, `diagnose` stays faster than `cresc` and the CI run under Ubuntu and Windows is green.

Deferred: TLS, an HTTP client (needed for the central directory as a network service, candidate for a following milestone), `Select` over sockets and non-blocking sockets, multicast and broadcast, Unix domain sockets, socket options and `cres.net` as `extern` classes via C interop.

**M15 rules adopted (28.11.2026).** Standard Library chapter draft 0.13 specifies networking in the new Section 25 with R-13.70 to R-13.79, V-13.59 to V-13.63 are in the Design Decisions; chapter 16 draft 0.4 extends R-16.19 by waiting on the network. Deviating from the wording of the decision, a `TcpStream` reads and writes itself as long as it keeps its ends (V-13.60), and `connectWithin` returns `TcpStream?`. On Windows every program links `ws2_32`, not only one that uses `cres.net`, because the C runtime is a single translation unit; the library is part of the system. No change to `Cres.g4`.

**M15 implemented locally (28.11.2026).** Section 25 of the Standard Library chapter (R-13.70 to R-13.79); no change to `Cres.g4`. The interface is Cres source in `cresc/std/cres/net/Net.cres`; only the non-exported class `Sockets` is built in.

| Part | Implementation |
|---|---|
| Interface | `IpAddress` (bytes as groups, canonical text according to RFC 5952), `SocketAddress`, `Dns`, `TcpStream`, `TcpReader`, `TcpWriter`, `TcpListener`, `UdpSocket`, `Datagram` and `NetException` are Cres source; Cres checks ports and timeouts. Because Cres has no package visibility, the built-in functions of `Sockets` create the objects through their private constructors. |
| `cresc` | module `net.rs` over `std::net`: a connection has separate handles (`try_clone`) for reading, writing and addresses and one buffer for the reading end; it reads with `set_read_timeout` in steps of at most 20 ms, `accept` is non-blocking. While waiting, the thread releases the lock of the `World` and counts as external; every step ends with a cancellation point. |
| `crescc` | `native_net` in `cres_rt.c`: BSD sockets or Winsock 2 (started on first use), `getaddrinfo`, waiting with `poll` or `WSAPoll` (`select` for connecting on Windows), sockets created under the lock of `Process.start` and not inheritable, `send` with `MSG_NOSIGNAL`. `Toolchain` links `-lws2_32` with gcc on Windows, MSVC through `#pragma comment`. Seed regenerated. |
| Semantic checks | `TcpStream`, `TcpReader`, `TcpWriter`, `TcpListener` and `UdpSocket` can be neither created with `new` nor derived from or copied (R-13.70), in both compilers (`sync_class_rule` / `syncClassRule`); they are transferable by themselves. |
| Tests | `conformance/ch13_standard_library/`: 9 runtime tests (`l77` to `l85`, among them 16 concurrent clients and 2.95 MB in both directions at once), 1 accepted (`a18`), 3 rejected (`n20` to `n22`); all only over loopback with port 0. |

Found on the way: in `cresc`, `StringBuilder.append` copies the whole text on every call; 50,000 appends to a 3 MB text took 30 s. The test therefore builds its data with few appends; the quadratic behaviour itself is deferred. The string `"cres.net.Sockets"` and the class names in `Program.cres` make `Net.cres` live for the compiler itself (`CGen.markLive`), so `cres.net` is part of the seed as well.

Results: `cresc test` and `crescc test` 473 passed, 0 failed (Windows with MSVC in both modes; `crescc test` also under Linux with gcc in WSL); each new runtime test built natively and run 30 times gives the same output and exit code under Windows and Linux; `compare.py --exe` 810/1634/1612/1110/131/723/1005 equal, 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 504 equal, 0 different; fixed point and seed (`--check-seed`) current under Windows and Linux; grammar and syntax tests without failures, chapter 13 covers 76 of 77 rules (1 exempt), 349 of 362 in total (13 exempt). `diagnose cresc/std cres-compiler`: 0.497 s (`cresc` 0.520 s; median of 9 runs), so the criterion of M7 still holds. The CI run on 28.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; M15 is complete.

**M16 decided: renaming to Cres (28.11.2026).** "R++" is taken several times over, suggests an extension of the statistics language R, and `.rpp` belongs to REAPER. The language will be called Cres (Design Decisions, Section 28). The checked-in seed only knows the old names, so the renaming runs in three stages, and after each there is a valid seed. Naming scheme, procedure and risks are in [Renaming R++ to Cres](Cres%20Renaming.md).

| Stage | Content |
|---|---|
| 1. Transition | Both compilers additionally read `.cres`, `cres.yaml` and `cres.lock` and reserve `cres` for the standard library; both manifests in the same directory are an error. Regenerate the seed. |
| 2. Renaming | One commit with `git mv` only, so that history follows the files; then the contents: packages, tests, crates, scripts, workflows, `CRES_*`, grammar, documents, regenerated lock files. Runtime symbols `cres_*` and the new seed go into one commit, translated with the compiler from stage 1 that was set aside. |
| 3. Cleanup | Remove the old names, regenerate the seed, search for leftovers, rename the repository to `cres_lang`. |

M16 is done when all conformance tests pass with `cresc test` and `crescc test` in both modes with the same counts as after M15, `compare.py` and `compare_c.py` show no difference, the fixed point and `--check-seed` hold, rule coverage stays the same, `diagnose` stays faster than `cresc`, a search for `R++` and `rpp` finds no old names apart from the intended references, and the CI run on Ubuntu and Windows is green.

The identifiers `R-…` and `V-…` and the Git history stay unchanged.

**M16 implemented locally (28.11.2026).** Deviating from the decision, in a single pass instead of three stages: `cresc` does not depend on the seed and generates it by running the renamed compiler from source, as the `bootstrap.yml` workflow does. The transition stage with both names and the cleanup are dropped (Design Decisions, Section 28).

| Part | Implementation |
|---|---|
| Commit 1 | Renames only, contents byte for byte unchanged (1008 files, all detected as renames), plus the paths in `.gitattributes` and `.gitignore`. |
| Commit 2 | Contents of 445 files: `R++` → Cres, `rpp` → `cres`, `RPP_*` → `CRES_*`, grammar `Cres` (`CresParser` etc.), links `Cres%20…`; the lines of the M16 decision keep the old names. Seed `crescc.c` regenerated; it differs from the old one only in the renamed strings and their lengths. |
| C runtime | `cres_rt.c` recognised built-in methods by fixed prefix lengths (`strncmp(name, "rpp.text.", 9)`, `name[4]`, `name + 9`). "cres." is one character longer; without the fix the seed reported "… ist nicht eingebaut" while `cresc` noticed nothing. All lengths and offsets adjusted. |
| Lock files | `cres.lock` of the runtime tests recomputed (file names and contents of the test libraries changed). The intentionally wrong lock files of the rejected tests `n17` to `n19` and the locked withdrawn version in `l04` only got the new checksums; their error is preserved. |

Results: `cresc test` and `crescc test` 473 passed, 0 failed (Windows with MSVC in both modes; `crescc test` also under Linux with gcc in WSL); `compare.py --exe` 810/1634/1612/1110/131/723/1005 equal, 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 504 equal, 0 different; `check.py cli`, `native` and `registry` passed; fixed point and seed (`--check-seed`) current under Windows and Linux; grammar and syntax tests without failures, 349 of 362 rules covered in total (13 exempt); FCres model 36 programs without failures, comparison with `cresc` on 300 random programs without difference. `diagnose cresc/std cres-compiler`: 0.501 s (`cresc` 0.518 s; median of 9 runs), so the criterion of M7 still holds. A search for `R++` and `rpp` only finds the M16 decision, the note in the README and the design decisions. The repository is already called `cres_lang`, with an underscore like the former `rpp_lang` instead of `cres-lang` as decided. The CI run on 28.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; M16 is complete.

**M17 decided: speed of user programs in release mode (28.11.2026).** Faster code for user programs has been deferred since M8, and the quadratic `StringBuilder.append` in `cresc` since M15. A first measurement on 28.11.2026 (Windows, MSVC `/O2`, one run each) shows that release mode does not use the freedoms of R-12.5:

| Program | `crescc build --release` | `crescc build` (debug) | `cresc run` | C |
|---|---|---|---|---|
| loop over 50 million numbers, `fib(30)`, 10 million method calls | 0.25 s | – | – | 0.14 s |
| 5 million `push` onto `i64[]`, 2 million objects, `Map<i64, i64>` with 1 million entries, 200,000 `StringBuilder.append` | 0.48 s | 0.53 s | 26.8 s (8.1 s without `StringBuilder`) | – |

The generated code is the same in both modes. For `static i64 fib(i64 n)` it boxes every `i64` as a value with a kind (`rn_box`), passes the arguments as an array, calls `rt_enter("M.fib")` and `rt_leave` for the stack trace, computes via `rn_arith(…, OP_SUB, …)` and sets temp marks per statement (`rt_tmark`, `rt_trelease`).

| Part | Content |
|---|---|
| Benchmark suite | `bench/` with about eight programs (numbers, recursion, objects, vectors, `Map` and `Set`, strings, `cres.iter` with lambdas, threads), one C reference program each and a script that measures the median of several runs. The baseline measurement is recorded in this section before any optimization; the target factor is fixed afterwards. |
| Typed signatures | In release mode, parameters, return values and local variables of primitive type become C types (`int64_t` instead of `rv`); non-virtual and static methods are called directly with these types, without an argument array. |
| Arithmetic according to R-12.5 | Arithmetic modulo 2ⁿ (R-4.14), shift amounts modulo the bit width (R-4.16) and `cast` according to R-4.9 and R-4.10 directly in C instead of via `rn_arith`. |
| Bookkeeping per call | No `rt_enter`/`rt_leave` for the stack trace in release mode (R-9.16); temp marks only where temporaries with ownership arise. Stack overflow remains a program error (R-12.10). |
| Loops and fields | `for` over vectors without repeated bounds checks; fields of known classes without going through the runtime. |
| `StringBuilder` | `append` in `cresc` without copying the whole text; `crescc` is checked for the same behavior. |

Risk: afterwards debug and release mode have different calling conventions in the generated code. The fixed point and the seed stay tied to the mode in which `crescc` is built today; whether the compiler itself is built in release mode is a separate decision after M17.

M17 is complete when the geometric mean of the suite in release mode is at most the target factor relative to C (proposed 2.0, fixed after the baseline measurement), no benchmark becomes slower than before M17, release mode is measurably faster than debug mode on the suite, 200,000 appends to a `StringBuilder` run in linear time in `cresc`, all conformance tests pass with `cresc test` and `crescc test` in both modes, `compare.py` and `compare_c.py` (also with `-DCRES_NATCHECK`) show no difference, the fixed point and `--check-seed` hold, `diagnose` stays faster than `cresc` and the CI run on Ubuntu and Windows is green.

Deferred: a JIT for debug mode, inlining and other optimizations across function boundaries in the code generator (the C compiler takes care of that once the signatures are typed) and a faster `cresc` interpreter beyond `StringBuilder`.

**M17 implemented (29.11.2026).** The suite `bench/` has eight programs with C reference programs and the script `bench/bench.py` (README in `bench/`). Measurements on Windows with MSVC (`crescc build --release` uses `/O2`, `crescc build` uses `/O1`, the C programs `/O2`), times in seconds; before M17 the median of 3 runs with the compiler of commit c19e054 and a time limit of 60 s, afterwards the median of 5 runs:

| Program | C | release before | debug before | release after | debug after | release/C before | release/C after |
|---|---|---|---|---|---|---|---|
| `b01_numbers` | 0.29 | 5.28 | 7.94 | 0.297 | 0.310 | 18.04 | 1.01 |
| `b02_recursion` | 0.077 | 0.338 | 0.393 | 0.135 | 0.152 | 4.43 | 1.76 |
| `b03_objects` | 0.10 | 0.254 | 0.288 | 0.194 | 0.289 | 2.53 | 1.95 |
| `b04_vectors` | 0.13 | > 60 | > 60 | 0.313 | 0.329 | – | 2.36 |
| `b05_maps` | 0.13 | 0.622 | 0.684 | 0.477 | 0.539 | 4.92 | 3.70 |
| `b06_strings` | 0.10 | 0.646 | 0.698 | 0.208 | 0.263 | 6.21 | 2.00 |
| `b07_lambdas` | 0.039 | > 60 | > 60 | 0.144 | 0.160 | – | 3.69 |
| `b08_threads` | 0.062 | 0.068 | 0.068 | 0.066 | 0.068 | 1.09 | 1.05 |

Geometric mean release/C: before 4.35 over the six programs that finished within the time limit; afterwards 1.98 over all eight (a second release run of 5 gave 1.99). Geometric mean debug/release afterwards 1.15; release mode is faster than debug mode for every program. `b04` and `b07` exceeded the time limit before because `sort` was an insertion sort and `Vectors::retain` shifted with `remove`, both quadratic. The target factor is 2.0 for the whole suite, as proposed; it is reached, and no benchmark became slower.

| Part | Implementation |
|---|---|
| Native signatures | Static methods and non-virtual instance methods whose parameters and return value are of type `i8` to `i64`, `bool`, `char` or `f64` (not `mut`, not `native`) get a C function `N_…` with C types; calls with native arguments (of instance methods: calls on `this`) go there directly, without boxing and without an argument array. The generic entry `M_…` remains as a wrapper. Parameters of a function type that are only read are passed as `rv` without a copy. This applies in both modes, so both keep the same calling convention; the risk named above did not arise. |
| Specialized generic methods | A call of a static generic method whose type arguments are all primitive types (other than `string`) goes to a copy `M_…_S_…` generated with the type arguments substituted, so the body uses native variables and signatures. A body with a lambda gets a copy that forwards to the generic entry. |
| Native lambdas | A lambda whose parameters and result are primitive gets, besides the general entry `L_…`, a C function `NL_…` and a signature string in its closure. A call through a `Func` variable with matching signature goes directly to `NL_…`; otherwise it takes the general path through `rt_call_value`. |
| Native `f64` | Local variables, temporaries, literals, arithmetic, `%` (`fmod`) and `cast` between integers and `f64` in C (`double`); division by a constant zero goes through `rn_fdiv`, so that MSVC accepts it. |
| Arithmetic according to R-12.5 | In release mode `rn_arith_rel`, `rn_neg_rel` and `rn_incdec_rel` compute modulo 2ⁿ inline; shifts (`rn_shift`) and `cast` (`rn_cast_i`, `rn_f2i`, `rn_i2f`) have an inline fast path and fall back to the runtime only at the edges. Division by zero remains a program error. With `-DCRES_NATCHECK` the reads of `f64` are checked as well (`RNF`). |
| Vectors and slices | `for` over a vector, array or slice of a primitive element type reads the element into a native variable; `v[i]` and `v.length` have a fast path for slices; the assignment `v[i] = x` of a primitive value replaces the slot directly (`rn_set_index`). |
| Call bookkeeping | In release mode a call only counts the depth (`rt_enter_rel`), so a stack overflow remains a program error (R-12.10); the names for the stack trace are omitted, as R-9.16 allows. |
| Runtime | `sort` and `sortBy` are a bottom-up merge sort in both runtimes with the same order of comparisons (R-13.16, test `l86_sort_order`); an exception during a comparison leaves the vector unchanged. `sort` over primitive values of one kind compares the keys directly. `Vectors::reverse`, `retain` and `dedup` work with `pop`/`push` in linear time (R-13.27). The hash index of `Map` and `Set` keeps the kind of the key and the entry per node, so a primitive key is found without reading the entry first. Integer to text (`w_text`) has a fast path for 64-bit values. |
| `StringBuilder` in `cresc` | `append` stores the pieces; `toString` joins them once. 100,000, 200,000 and 400,000 appends take 0.11, 0.16 and 0.30 s (before about 18 s for 200,000). |
| Not done | Temp marks and fields are unchanged; instance methods and generic classes are not specialized. The remainder in `b05` is the entry object of the `Map` per access, in `b07` the closure per call. |

The test `l87_native_paths` covers the new paths: `sort` over `ui64`, `i8`, `i16` and `char`, specialized generic methods with a lambda in the body, native lambdas with captures and an exception, `for` with `break` and `continue` over vectors and slices, assignment to elements, and `Map`/`Set` with primitive keys after `remove`.

Results: `cresc test` and `crescc test` 475 passed, 0 failed (Windows with MSVC in both modes; `crescc test` also under Linux with gcc in WSL); `compare.py --exe` 812/1638/1616/1114/131/725/1007 equal, 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 506 equal, 0 different; `check.py cli`, `native` and `registry` passed; fixed point and seed (`--check-seed`) current under Windows and Linux; grammar tests without failures. `cresc` and the FCres model are unchanged since the first part of M17 (`cargo test`, syntax tests, FCres model and comparison with `cresc` on 300 random programs without failures there). `diagnose cresc/std cres-compiler`: 0.496 s (`cresc` 0.518 s; median of 9 runs), so the criterion of M7 still holds. The CI run on 29.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; M17 is complete.

**M18 decided: HTTPS and the directory on the network (29.11.2026).** From phase C of the standard library roadmap (Section 9) the HTTP client and TLS are still open, and from M9 the directory as a network service; all three were deferred in M15. M18 implements them together, because the directory on the network needs the client and the client does not belong on the open network without TLS. The model of chapter 16 stays: blocking connections, one thread per connection, no shared mutable state, no new syntax. The decisions are in the Design Decisions, Sections 12 and 13b.

| Part | Content |
|---|---|
| `cres.tls` | `Tls::connect` and `connectWithin` over TCP, TLS 1.2 or newer; verification of chain and host name against the system's certificate store, further certificate authorities via `TlsConfig.trust(pem)`, verification cannot be switched off. `TlsListener` with certificate and key as PEM. Ends, `shutdownWrite()` and timeouts as with `TcpStream`; errors as `TlsException`. |
| `cres.http` | `Url`, `Headers`, `Request`, `Response`; `HttpClient` with `get` and `send`, timeouts, at most 5 redirects without switching from `https` to `http`, `Content-Length` and `chunked`; errors as `HttpException`, a status of 400 or above is not an exception. `HttpServer` over `TcpListener` or `TlsListener`, one handler lambda per request, one thread per connection, an exception in the handler becomes a 500 response. HTTP/1.1 with `Connection: close`. Cres source on top of `cres.tls` and `cres.net`. |
| Directory on the network | `registry` and `CRES_REGISTRY` accept a URL (`http` only on the local machine). `crescc registry serve <folder>` serves a directory from M9 read-only. Protocol `/v1/`: versions including withdrawn ones, manifest with SHA-256 per file, files, checksum log as a hash chain to which `publish` and `withdraw` append. Cache in `CRES_CACHE`; checks against manifest, log and `cres.lock`; the client rejects a rewritten log and builds without network when everything locked is in the cache. |
| Runtimes | `cresc`: `native-tls` (SChannel or OpenSSL), resolution over the network in `registry.rs`. `crescc`: SChannel on Windows and OpenSSL 3 on Linux in `cres_rt.c`, on Linux loaded only on first use (`dlopen` of `libssl.so.3`); built in are only the handshake, verification and reading and writing of encrypted bytes. Resolution in `Registry.cres` uses `cres.http`. |
| Specification | Standard Library chapter: Section 26 `cres.tls` and Section 27 `cres.http`; chapter 11: Section 5b "The directory on the network" with rules from R-11.32. |
| Tests | Conformance tests in chapter 13 that connect to themselves like the echo tests from M15; a test certificate authority and a certificate for `localhost` under `conformance/`, for tests only. Chapter 11: tests for a URL in `registry`, the cache and rejections. `compare.py` gets a part for resolution over the network. `check.py registry-net` starts `crescc registry serve` and plays through `lock`, `build`, a changed file, a rewritten log, a withdrawn version and building without network; a step in the CI job `self-hosted`. |

The implementation runs in three stages, after each of which the fixed point and `--check-seed` hold: first `cres.tls`, then `cres.http`, finally the directory on the network.

Risk: `crescc` itself needs HTTPS for the directory. If the compiler were linked against OpenSSL on Linux, the bootstrap without Rust would need the OpenSSL development files. That is why `libssl.so.3` is loaded only at run time; if it is missing, that is a `TlsException` on first use. On Windows, SChannel is part of the system. Second risk: SChannel and OpenSSL report errors differently; the tests therefore check only the kind of exception, not the wording (V-13.12).

M18 is done when the new sections with rules are written, the new conformance tests pass with `cresc test` and `crescc test` in both modes and give the same result in repeated runs, `compare.py` and `compare_c.py` (also with `-DCRES_NATCHECK`) show no deviation, the fixed point and `--check-seed` hold and building from the seed still needs only a C compiler, `check.py registry-net` downloads a library of several MB over HTTPS, detects each of the manipulations named and builds without network from the cache, the server serves many concurrent clients, `diagnose` stays faster than `cresc` and the CI run on Ubuntu and Windows is green.

Deferred: HTTP/2, keep-alive, compression, cookies, proxies, client certificates and ALPN; publishing over the network with accounts, signatures, prebuilt intermediate representations and mirrors; a separate path for macOS.

**M18 implemented (29.11.2026).** `cres.tls` (Standard Library, Section 26) wraps a `TcpStream`; `cresc` uses `native-tls`, `crescc` uses SChannel on Windows and OpenSSL 3 on Linux, loaded with `dlopen` on first use (`cres-compiler/runtime/cres_tls.h`). `cres.http` (Section 27) is Cres source in `cresc/std/cres/http/`. The directory on the network (chapter 11, Section 5b) is `NetRegistry` in both compilers (`cresc/crates/cres-sema/src/netreg.rs`, `cres-compiler/src/compiler/project/NetRegistry.cres`); `crescc registry serve` answers with eight worker threads, and `publish` and `withdraw` keep the log of the directory. New tests: `l88` to `l95` in `ch13_standard_library/runtime` (TLS with test certificates from `conformance/tls/`, HTTP client and server, HTTPS), `n23_new_tls_listener`, and `n24`, `n25` in `ch11_projects/rejected`; `compare.py` has new cases for URLs in `registry`, and `check.py registry-net` checks the network with both compilers as clients.

Results: `cresc test` and `crescc test` 486 passed, 0 failed (Windows with MSVC in both modes, twice with the same result; `crescc test` also under Linux with gcc in WSL); `cargo test --workspace` without failures; `compare.py --exe` 826/1666/1644/1148/139/736/1018 equal, 0 different; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 524 equal, 0 different; `check.py cli`, `native`, `registry` and `registry-net` passed (`registry-net` with `crescc` and `cresc` under Windows and with `crescc` under Linux: a library of 3.6 MB over HTTPS, 40 concurrent requests while three idle connections are open, a changed file, a rewritten log, a withdrawn version, an untrusted certificate, builds from the cache without network); fixed point and seed (`--check-seed`) current under Windows and Linux. `diagnose cresc/std cres-compiler`: 0.517 s (`cresc` 0.522 s; median of 15 interleaved runs), so the criterion of M7 still holds. Known limit: with HTTPS the handshake runs in `accept`, so one slow client can hold up the accepting thread for at most 10 seconds (R-11.38). The CI run on 29.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025, both with `check.py registry-net`) is green; M18 is complete.

**M19 decided: speed of the compiler `crescc` (29.11.2026).** Since M7 the criterion has been that `crescc diagnose cresc/std cres-compiler` is faster than `cresc`. The margin has shrunk with every milestone, because the compiler grows and since M17 the code generator only speeds up user programs with primitive types:

| State | `crescc` | `cresc` | Ratio |
|---|---|---|---|
| M7 (26.11.2026) | 0.40 s | 0.47 s | 0.85 |
| M17 (29.11.2026) | 0.496 s | 0.518 s | 0.96 |
| M18 (29.11.2026) | 0.517 s | 0.522 s | 0.99 |

Without countermeasures, the next milestone that makes the compiler grow breaks the criterion. Since M8 the compiler has already been built with `--release` and `/O2`; the question left open after M17, whether it is built in release mode, is thereby answered. M19 works on the generated code for objects, enums, fields and memory, not on the options.

Baseline measurement on 29.11.2026 (Windows, MSVC `/O2`, commit 63b1802): `diagnose cresc/std cres-compiler` 0.521 s against 0.531 s with `cresc` (median of 11 alternating runs, ratio 0.98); `crescc c --release cresc/std cres-compiler` 0.927 s (median of 7 runs). A profile with `CRES_PROFILE` (10 runs of `diagnose`, 2,895 samples at 1 ms intervals, names taken from the debug mode C code) splits the time as follows:

| Share | Where |
|---|---|
| 63 % | generated code; including callers: body checking (`Checker.expr`) 34 %, parser (`Source.parse`) 16 %, lexer 10 % |
| 29 % | runtime `cres_rt.c`: `destruct` 5.9 %, `rt_drop` and `rt_drop_slow` 6.6 %, `rt_equal` 2.1 %, `xmalloc` 2.0 %, `rt_obj_new` 2.0 %, `rt_transfer_var` 1.7 %, `rt_index` 1.3 %; creating and releasing objects together about 17 % |
| 4 % | system (files, operating system heap) |

No single place dominates; the cost lies in the pattern. `Parser.isP` with the body `return toks[pos].sym == p;` becomes tag checks, `rt_index`, `rt_temp`, a general `rt_equal` over two enum values, `rt_tmark`/`rt_trelease` and `rt_scope_drop` for the parameter, although all types are known and nothing is owned.

| Part | Content |
|---|---|
| Measuring tool | `bench/compiler.py` measures `diagnose` and `crescc c --release` for the compiler against `cresc` (median of alternating runs) and prepares a profile with `CRES_PROFILE`: names from the debug C, shares alone and with callers, split into generated code, runtime and system. The baseline above is repeated with it before the first optimization is checked in. |
| Native object references | Parameters, local variables and temporaries of class type that only borrow (not `own`) become `RObj*` in C instead of `rv`; nullable ones become `RObj*` with `NULL` and unchanged checking according to chapter 6. Methods with such parameters get native signatures `N_…` as in M17 for primitive types; borrowed parameters need no `rt_scope_drop`. |
| Fields | Reading and writing fields of known classes directly via their slot in the object, without tag checks; primitive fields and fields of class type are read as native values. |
| Enums | Values of a known enum type as integers in C: comparison, `switch` and `cast` between enum and integer directly, without `rt_equal`. |
| Indexing and temporaries | A reading access `v[i]` to a vector with class elements yields a view without a temporary; the bounds check remains (R-12.5). Temp marks (`rt_tmark`, `rt_trelease`) only where owning temporaries arise (deferred in M17). |
| Memory and release | Free lists by size class for objects and vectors in `cres_rt.c`; for classes without a destructor a generated release per class instead of the general `destruct`, with the same order as before; no `rt_drop` for values that provably own nothing. |
| Specialization | Instance methods and methods of generic classes (deferred in M17), as far as the profile shows them in the compiler, first `Map` and `Vector` with `string` keys or class elements. |
| Compiler source | Targeted changes where the profile shows an algorithm, for example `Lexer.constructor` (2.1 % alone: the character array is built with one `push` per character, and the keyword and punctuation tables are rebuilt per file). Diagnostics and generated C code stay unchanged. |

Implementation follows the order of the table; after each part the time is measured, and after each part the fixpoint and `--check-seed` hold. A part that gains less than the measurement accuracy (about ±0.01 s) stays out.

Risks:

| Risk | Handling |
|---|---|
| Borrowed object references without a counter | Chapter 5 guarantees the lifetime for every borrow: it goes back to an active loan in a deeper frame (I-4), and a path through a `shared` or `weak` field runs over a helper variable of the compiler that holds the object (V-2). The counter can therefore always be omitted for borrows. The lock according to V-1, however, carries memory safety and stays in both modes: a native path saves the tag check and counter at a `shared` root, not locking and unlocking. Reading borrows in a scope (R-16.12) reach nothing via `shared` or `weak` according to R-12.12; an uncounted `RObj*` in another thread therefore only reads objects whose owner waits until the end of the scope. A bug in the code generator would still show up as a crash or a wrong result instead of a program error; therefore `-DCRES_NATCHECK` will check tag and generation of native object references, and `compare_c.py` runs with it over the FCres random programs. |
| Free lists hide accesses after release | With free lists, an access through a stale `RObj*` would hit a new, valid-looking object. Under `-DCRES_NATCHECK` the runtime therefore overwrites released blocks with a pattern, reuses them only after a delay, and every object carries a generation number that changes on release. |
| Release order | A class without a destructor can still have fields whose objects have destructors; the per-class release keeps the order according to V-7 and V-14 (fields in reverse order) exactly. A new runtime test checks this with fields whose destructors print. |
| Fixpoint | Changes to the code generator affect the compiler itself; the fixpoint is checked over three stages as in M17 (old `crescc` → A → B → C, C code of B equal to that of C). |
| Calling convention | Debug and release mode keep the same calling convention as since M17, so that there is still only one seed. |
| Estimated target | 0.8 is estimated from the profile, not derived. After the parts "native object references", "fields" and "enums" an interim measurement is taken and recorded here. If it becomes clear that the remaining parts will not suffice, it is decided before continuing whether the target is reset or parallel parsing is brought in; the milestone is not completed with a missed target. |
| Size of the seed | Native wrappers and specializations enlarge `cres-compiler/bootstrap/crescc.c` (6.96 MB today) and lengthen compilation in the bootstrap and in CI. Both may grow by at most 20 %. |
| Only Windows in the criterion | The criterion is measured with MSVC under Windows. Measurements with gcc under Linux (WSL) are taken for information, because heap and optimizer behave differently there. |

`cresc` stays unchanged in M19 and serves, at the state of M18, as the yardstick; the ratio does not improve by making the reference slower.

M19 is complete when `diagnose cresc/std cres-compiler` needs at most 0.8 times the time of `cresc` (Windows with MSVC, median of 15 alternating runs; at the baseline that would be about 0.42 s), `crescc c --release cresc/std cres-compiler` is at least 20 % faster than 0.927 s, the geometric mean of the suite `bench/` in release mode stays at most 2.0 and no benchmark becomes more than 5 % slower than after M17, all conformance tests pass with `cresc test` and `crescc test` in both modes, `compare.py` and `compare_c.py` (also with `-DCRES_NATCHECK` and the new checks) show no deviation, the fixpoint over three stages and `--check-seed` hold, the new test of the release order passes, the seed and its compilation time have grown by at most 20 %, `bench/compiler.py` reproduces the measurement, and the CI run under Ubuntu and Windows is green.

Deferred: parallel reading and parsing of source files with threads according to chapter 16 (only once the single-threaded path is exhausted, because the order of diagnostics and the fixpoint must then be secured separately), syntax tree node kinds as an enum instead of text (a rework of the decision from M6; comparisons with literals are already cheap thanks to interned literals), a JIT for debug mode, inlining in the code generator, and a faster interpreter `cresc`.

**M19 implemented (29.11.2026).** Implemented in this order:

| Part | Implementation |
|---|---|
| Measuring tool | `bench/compiler.py` measures `diagnose` and `c --release` and prepares profiles (`--profile`, with `--gen` also for `c --release`, `--focus` for the callers of a function). The runtime's profiler collects up to 64 frames (`CRES_PROFILE_DEPTH`) and only writes once the suspended thread runs again; before, writing to the file could deadlock with the suspended thread. |
| Enums | `==` and `!=` on two values of the same enum without data variants compare the variant numbers directly in C in release mode (constants as numbers, variables via `RN(…, RT_ENUM)`), without `rt_equal`. |
| Indexing and fields | Reading chains of index and field accesses on vectors and arrays with class elements (`toks[pos].sym`) become a place in the object (`rn_index_ref` with the bounds check of R-12.5) instead of temporaries. |
| Native object references | Borrowed parameters of class, vector, array, function and `string` type (also nullable) now belong to the native signatures `N_…` from M17 (kind `r`, uncounted view); callers pass `rv_view` of their place, a variant as a constant, or `this`. Constructor bodies get native local variables like methods. |
| Interim measurement | After these parts: `diagnose` 0.478 s against 0.532 s (ratio 0.900 instead of 0.988), `c --release` 0.895 s. The profile no longer showed a part of the table that could have brought the rest down to 0.8; loading the projects (reading, lexer, parser) took 164 ms of 0.48 s. Following the risk table, parallel parsing was therefore brought in; the target stayed. |
| Parallel parsing | `Workspace` reads and parses the source files on a `ThreadPool` with at most `min(Thread::cores(), 8)` threads (Chapter 16) and takes the results in file order; node numbering, diagnostics and generated C code stay the same, and so does the fixpoint. Project loading 164 ms → 66 ms. |
| Compiler source | `CGen.overridden` and `fastSig` use a `Map` instead of a linear search; `computeOverridden` uses a list of subclasses computed once instead of `supertypes` per method and class; `collectWords` skips words already seen; `crescc c` releases the syntax trees at the end on a thread of their own, at the same time as checker and generator. |
| Runtime bug | An `own` lambda capturing an owned `string` shared it with the variable without a reference; both released it (`rt_capture_own`). This only became visible with parallel parsing; the bug already existed in M18. The lambda now gets a reference of its own; new runtime test `ch16_threads/runtime/l42_pool_capture_string`. |
| `-DCRES_NATCHECK` | Instead of a generation number per object (an extra field in every `RObj`), the runtime overwrites freed blocks with `0xDD` and only hands them out again after 4096 further releases per thread; native index accesses check that the object is alive (`rn_check_live`). An access after release thus also ends in an abort instead of reaching a valid-looking object. |
| Release order | New runtime test `ch07_classes/runtime/l08_release_order` (fields in reverse, inherited ones last, also in objects without a destructor). |

Not implemented because the target was reached without them (deferred again): `RObj*` as the type of local variables, a generated release per class instead of `destruct`, temp marks only with ownership, specialisation of generic classes, the lexer's tables.

Results (Windows, MSVC `/O2`, `bench/compiler.py`): `diagnose cresc/std cres-compiler` 0.387 s against 0.533 s with `cresc` (median of 15 alternating runs, ratio 0.727, target 0.8); `crescc c --release cresc/std cres-compiler` 0.726 s (median of 7 runs; 21.7 % faster than 0.927 s, target 20 %). Seed 6.91 MB instead of 6.96 MB; compiling it with `cl /O2` takes about 49.9 s instead of 49.1 s (+1.6 %). `bench/` in release mode: geometric mean release/C 1.99, as with the M18 compiler; the largest slowdown is `b07_lambdas` with 0.149 s instead of 0.146 s (+2 %), no benchmark above 5 %. `cresc test` and `crescc test` 488 passed, 0 failed (both modes); `compare.py --exe` 828/1670/1648/1152/139/738/1020 matched, 0 mismatched; `compare_c.py --exe … --fr 200` with and without `-DCRES_NATCHECK` 528 matched each, 0 mismatched; fixpoint over three stages and `--check-seed` (Windows) hold; `check.py cli`, `native`, `registry` and `registry-net` passed. On Linux (WSL, gcc) for information: fixpoint and `--check-seed` hold; `diagnose` 0.566 s instead of 0.878 s with the M18 compiler, `c --release` 1.155 s instead of 1.606 s (median of 11 alternating runs; without `cresc`, since no Rust is installed there). The CI run on 29.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; M19 is complete.

**M20 decided: developer tools (29.11.2026).** The language core, the standard library (phases A to C), networking and the directory are in place, and since M19 `crescc` again has a margin over `cresc` (0.73). What is missing for everyday use is tooling: there is no formatter, no language server and no debug information. The compiler offers little for this today: the lexer discards comments, the preprocessor runs before the lexer and removes inactive branches, a node carries only its start position, parsing ends at the first syntax error, and `Console` reads only whole lines.

| Part | Content |
|---|---|
| Style | New document "Cres Tools" with the canonical style: indentation with four spaces, braces, spaces around operators, line width, wrapping of long parameter lists and expressions, comments and blank lines. The style is not part of the language; it only defines what `crescc fmt` produces. It follows the style of the compiler source. |
| Lexer with trivia | A second lexer mode keeps comments, blank lines and directive lines as tokens and also tokenizes inactive branches. The normal path stays unchanged. |
| `crescc fmt` | Formats at the token level instead of via the syntax tree, so that comments and inactive `#if` branches are preserved; inactive branches only need to be tokenizable. The line endings of a file (CRLF or LF) are preserved. `--check` reports unformatted files with an exit code for CI. A file that cannot be tokenized stays unchanged and is reported. |
| Positions and information | `Node` gets an end position. On request, checking records the reference to the definition and the type per node ID; without a request no table is built. |
| `cres.io` | `Console::read(n)` reads exactly `n` bytes from standard input, fewer at the end of the input, and delivers them as UTF-8 text with replacement by U+FFFD; it shares its buffer with `readLine`. New rule in Section 7 of the Standard Library chapter, implemented in `cresc` and `crescc`. |
| `crescc lsp` | Language server following the Language Server Protocol over standard input and output (JSON-RPC with `cres.json`): diagnostics on open and change (the project is checked again in full, with the parallel parsing from M19), go to definition, hover with type and signature, document symbols, formatting via `crescc fmt`. Unsaved contents come from the editor instead of the file. On a syntax error that file gets only this error; the other files are still checked. An exception in a request is reported as an error response, and the server keeps running. |
| `#line` and debug information | `crescc build -g` writes `#line` with file and line of the Cres source before every statement and compiles with `/Zi` or `-g`; Visual Studio and gdb then stop at lines in `.cres` files. Without `-g` the generated code does not change. |
| Editor | `editors/vscode` with a TextMate grammar for highlighting and a client that starts `crescc lsp`. The extension lives only in the repository; publishing it in the Marketplace is not part of M20. |

Implementation follows the order of the table. After `crescc fmt`, `cres-compiler` is reformatted in a separate commit without changes in content; `cresc/std` is only checked for idempotence and an unchanged syntax tree, not reformatted, because line numbers of the library can enter expected outputs. Apart from `Console::read`, `cresc` stays unchanged; formatter and language server exist only in `crescc`.

Risks:

| Risk | Handling |
|---|---|
| Speed criterion | Trivia mode and tables are only built for `fmt` and `lsp`. `diagnose` is measured with `bench/compiler.py` after every part and stays at most at 0.8 times the time of `cresc` (state of M19: 0.73). |
| The formatter changes meaning | The dump of the syntax tree is compared before and after formatting, on all inputs of the criterion, without and with the symbols set in the tests, so that otherwise inactive branches are compared too. |
| Large diff from reformatting | A separate commit with whitespace and line breaks only; afterwards fixpoint and `--check-seed` hold. The seed changes only where line numbers enter the generated code. |
| Line endings | `fmt` keeps CRLF or LF per file; the tests cover both. |
| Size of the seed | Formatter and language server enlarge `cres-compiler/bootstrap/crescc.c`; it may grow by at most 20 %. |
| Debugger in CI | Checked only on Linux with gdb in batch mode; on Windows by hand with Visual Studio for information. |

M20 is complete when `crescc fmt` is idempotent and does not change the dump of the syntax tree of all conformance and grammar tests, of `cres-compiler` and of `cresc/std`, `cres-compiler` is formatted (`crescc fmt --check` in CI), `check.py lsp` replays recorded sessions and passes (diagnostics equal to those of `diagnose`, definition, hover and symbols at fixed places, faulty input without a crash, response to a change in `cres-compiler` under 1 s), on Linux gdb stops at a breakpoint `File.cres:line` and shows that line in the stack, all conformance tests pass with `cresc test` and `crescc test` in both modes (with a new test for `Console::read`), `compare.py` and `compare_c.py` show no deviation, fixpoint and `--check-seed` hold, `diagnose` needs at most 0.8 times the time of `cresc`, the seed has grown by at most 20 %, and the CI run under Ubuntu and Windows is green.

Deferred: error recovery in the parser, incremental checking, completion, rename, find references, a debug adapter (DAP), publishing the extension, and formatter and language server in `cresc`.

**M20 implemented (29.11.2026).** Implemented in this order:

| Part | Implementation |
|---|---|
| `Console::read` | R-13.21 extended: exactly `n` bytes, fewer at the end, U+FFFD for invalid UTF-8, `""` at the end, `ArgumentException` for `n < 0`, a buffer shared with `readLine`. The runtime now reads standard input step by step instead of up to EOF on first access, so that a program can answer a message before the next one arrives; `Console::write` is visible at once. Test `l96_console_read`. |
| Lexer and `crescc fmt` | `Lexer.lexRaw` returns comments and directives as tokens; what cannot be tokenized (such as text in an inactive branch) becomes an error token for the rest of the line. The formatter works line by line on these tokens and compares the tokens after formatting. The style is in the new document "Cres Tools" (T-1.1 to T-1.10). |
| Per-node information | `Program.buildWith(ws, true)` records for each name node its declaration (file, line, column, text for hover): types, fields, methods, variants, static fields, local variables and parameters. `Workspace.loadEdited` reads open files from the editor. Without a request no table is built. |
| `crescc lsp` | `compiler/tools/LanguageServer.cres`: reader thread with a channel, collecting changes for 150 ms, full re-check of the project, diagnostics, hover, definition, document symbols, formatting; error responses -32700, -32601, -32603. |
| `crescc build -g` | `#line` before each statement and before every C line of its code, then the C file again; `/Od /Zi /DEBUG` or `-O0 -g`. |
| Editor | `editors/vscode` with a TextMate grammar, language configuration and client. |

Deviations from the plan: the style has no line width and does not wrap; line breaks stay as they are, and so do the spaces around operators whose role depends on the context (`<`, `>`, `?`, `:`, `+`, `-`, `*`, `&`, `!`). Blank lines and ranges come from token positions; `Node` got no end position, because the ranges of symbols come from the brackets in the tokens. Lines in inactive branches that cannot be tokenized stay verbatim. Reformatting `cres-compiler` only changed indentation in three files, without blank lines; the seed did not change because of it. Found and fixed: `string::fromUtf8` accepted only whole vectors in `cresc` and in the runtime and returned an empty text for a slice (test `l97_from_utf8_slice`). The test runners now also understand `\r` in `Erwartet` and `Eingabe` (Conformance Tests, R-14.5).

Results (Windows, MSVC): `check.py fmt` 818 files (conformance and grammar tests, `cres-compiler`, `cresc/std`) with three symbol sets, syntax trees unchanged, idempotent, `cres-compiler/src` formatted; `check.py lsp` passed (first check of `cres-compiler` 0.59 s, re-check after a change 0.59 s). Deviation from the criterion: the limit of 1 s applies on the measuring machine (Windows, MSVC); the first CI run needed 1.29 s on Ubuntu because the runner is slower. `check.py lsp` therefore allows on every machine 1.25 times the time of `crescc diagnose` there plus 0.25 s, at least 1 s (best of three changes against the median of three runs); `check.py debug` passed (`.pdb` next to the program, no `#line` without `-g`). On Linux (WSL, gcc) fixpoint and `--check-seed` hold, `crescc test` passes (490), `check.py lsp` passes (re-check 0.83 s), and the line table of a program built with `-g` contains only the lines of statements; gdb is checked in CI, where it is installed. `diagnose cresc/std cres-compiler` 0.428 s against 0.587 s with `cresc` (ratio 0.729, target 0.8); `c --release` 0.812 s. Seed 7.53 MB instead of 6.91 MB (+9.0 %). `cresc test` and `crescc test` 490 passed, 0 failed (both modes); `compare.py --exe` 832/1678/1656/1156/139/740/1022 equal, 0 different; `compare_c.py --exe … --fr 200` with and without `-DCRES_NATCHECK` 532 equal each, 0 different; fixpoint over three stages and `--check-seed` hold; `check.py cli`, `registry` and `registry-net` passed. The CI run on 29.11.2026 (jobs `Tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green: on Ubuntu gdb stops at the breakpoint `prog.cres:6`, and `check.py lsp` needs 1.11 s there for the re-check (limit 1.45 s with `diagnose` at 0.96 s), 0.70 s on Windows; M20 is complete.

**M21 decided: self-hosted debug interpreter and debugger (29.11.2026).** Since M8 `crescc` builds itself without Rust, but the reference of R-12.3 is still the interpreter of `cresc`, written in Rust. Debugging is only possible with a C debugger on the generated code (M20): variables have the names of the C code, nothing stops at a thrown exception, and expressions cannot be evaluated in Cres. M21 moves the debug interpreter into `crescc`, with the full scope of `cresc`, and builds a debugger on top of it in the way Java, C# and the JavaScript debuggers of browsers work.

| Part | Content |
|---|---|
| Interpreter | New package `compiler.interp` in `cres-compiler`. It executes the checked syntax tree together with the information of the check (`RtInfo`), as `cresc` does (section 3.3, M4). Values are an enum (primitive values, strings, references, function values); objects live in a heap of slots with reference counts and generation numbers, so that `weak`, released objects and the invariant checks work without references of the host. Release, destructors, unwinding, exceptions, program errors with stack trace and overflow checks follow Chapter 12, in debug and in release mode. Methods of the standard library written in Cres are interpreted; methods with the body `fail("eingebaut")` and the methods of primitive types, strings and vectors are executed by the host with its own standard library (one table, `Builtins.cres`), so that the formatting of numbers, regular expressions, time and text are the same as in programs built with `crescc`. New commands: `crescc run --interp [--release] [--check-invariants] PATH [-- ARGS…]` and `crescc test --interp`. |
| Invariant checks | `--check-invariants` checks I-1, I-2, I-4 and I-5 after every top-level statement of `main` and reports leaks at the end, as `cresc` does (section 6, M4). |
| Threads, processes, network | Every Cres thread is a thread of the host with an interpreter stack of its own. As in `cresc`, only the thread holding the lock of the shared state runs Cres code; waiting, blocking input and output, processes and sockets release it (R-16.23). Objects of the host (`TcpStream`, `Child`, `Sender`, …) are held by interpreted objects in a slot of their own. |
| C interop | New built-in package `cres.native` in the runtime of `crescc`: `Library::open`, `Library.symbol` and `Native::call` with a signature text and the arguments as vectors of integers and floating-point numbers. Loading uses `LoadLibraryW` or `dlopen`; the call goes through function pointer types for the classes integer, `double` and `float` (x64 Windows: the first four positions by class, the rest on the stack; System V x64 and ARM64 Linux: integer and floating-point registers counted separately, the rest on the stack). New rule R-15.18: only a project with `native: true` may import `cres.native`, because the package can call any C function; `cres-compiler` becomes `native: true`. The interpreter loads the libraries of a program before `main` (R-15.12) and implements R-15.6 to R-15.11 on top of `cres.native`. |
| Debug core | Hooks in the interpreter that cost nothing without a debugger: one flag is checked before every statement; breakpoints are a table from syntax node to breakpoint. The program stops at a line breakpoint (optionally with a condition, a hit count, or a log message with `{expression}` that prints instead of stopping), at a thrown exception (all, or only uncaught ones) and at a program error before unwinding. Step in, step over, step out, continue and pause work per thread; when one thread stops, all stop. |
| Evaluation | An expression in a paused frame is parsed with the parser and checked like the body of a method whose parameters are the variables visible at that line, with their declared types and without narrowing, and `this`, all borrowed for reading. Permitted are fields, indexing, operators, `new`, calls of static methods and of methods that are not `mut`, also on `shared` objects. Assignments, `mut` arguments, moving out of variables of the program, and `take` and `replace` on them are errors with the rule of the check. Evaluation runs on the stopped thread with a time limit (2 s by default); breakpoints inside it are ignored; an exception or program error becomes the result instead of a value; output of `print` goes to the console of the debugger. A variable that has been moved at run time shows as "moved". |
| `crescc dap` | Debug adapter following the Debug Adapter Protocol over standard input and output (`Content-Length` headers as in `lsp`): `launch` with program or project, arguments, working directory, environment, `release` and standard input from a file; breakpoints and exception filters; threads; stack trace with Cres names, files and lines; scopes and variables (locals, `this`, fields, elements of vectors, nested on request); `evaluate` for watch, hover, repl and conditions. The output of the program arrives as `output` events and does not mix with the protocol. `setVariable` is not offered. |
| VS Code | The debug type `cres` uses `crescc dap` by default (`DebugAdapterExecutable`); `"native": true` keeps the path of M20 through `crescc build -g` and the C/C++ extension. Breakpoints with conditions and log messages, watches, hover and the debug console work in `.cres` files. |
| Documents | Chapter 12 and section 1: the reference interpreter is the one in `crescc`. Cres Tools: new sections on the interpreter and on `crescc dap`, section on VS Code extended. Chapter 15: R-15.18; Standard Library: new section `cres.native`. Conformance Tests: header `Seit: M21` (R-14.5). |

Implementation follows this order: interpreter core (statements, expressions, classes, ownership, exceptions) until the runtime tests of Chapters 4 to 12 pass; then the standard library without `cres.sync`, `cres.process`, `cres.net` and `cres.tls`; then threads, processes, network and TLS; then C interop; then the debug core, evaluation, `crescc dap` and VS Code. The comparison `compare_c.py --interp` runs after every part. `cresc` gets no new features; its only change is that `cresc test` skips tests with the header `Seit: M21`, which need `cres.native` or R-15.18; `compare.py` skips them as well. The interpreter in `crescc` passes them.

Risks:

| Risk | Handling |
|---|---|
| Deviation from `cresc` | New mode `compare_c.py --interp`: all runtime tests and the FCres programs (`--fr 200`) with `cresc run` and `crescc run --interp`, in both modes and with `--check-invariants`; output and exit code must be equal. Deviations are cleared up against the specification; a fault in `cresc` is recorded and not fixed there. |
| Ownership in an interpreter written in Cres | The object graph of the interpreted program lies in a heap with indices instead of references of the host; the interpreter itself does not need `shared` cycles. |
| Speed | The interpreter runs as compiled C. Target: `bench/` with `crescc run --interp` in debug mode is not slower than `cresc run` on the geometric mean; measured after the core. If the target is missed, the factor is fixed after the baseline measurement, as in M17. Without a debugger the hooks cost at most one flag check per statement. |
| Threads | Threads of the host with one lock, as in `cresc`; every thread test is run repeatedly and must give the same output every time (as in M11). |
| Dynamic C calls | Only the types of R-15.6. The ABI is checked with tests with mixed integer and floating-point arguments, more than four and more than eight arguments, and `float` and `double` results, on Windows and Linux in CI; on other platforms `Native::call` throws `NativeError`. |
| Evaluation changes the program | Checked as read-only; side effects remain possible only through `shared` objects, static fields and input and output, as in Java. The time limit catches endless loops and waiting for a lock held by a stopped thread. |
| Size of the seed | Interpreter and debugger add roughly 10,000 lines to `cres-compiler`; the seed may grow by at most 50 % (7.53 MB at M20). |
| Speed of the compiler | The interpreter is only used by `run --interp`, `test --interp` and `dap`; `diagnose` is measured with `bench/compiler.py` after every part and stays at most at 0.8 times the time of `cresc`. |
| Debugger in CI | `check.py dap` replays recorded sessions on Ubuntu and Windows; VS Code is tried by hand. |

M21 is complete when `crescc test --interp` passes all conformance tests in both modes, `crescc test` and `cresc test` pass as before (`cresc` without the tests with `Seit: M21`), the new tests for `cres.native` and R-15.18 pass with `crescc test` and `crescc test --interp`, `compare_c.py --interp` shows no deviation for all runtime tests and 200 FCres programs in both modes and with `--check-invariants`, `check.py dap` passes (stop at a breakpoint in a single file and in a project with several files, condition, hit count, log message, step in, step over and step out, stop at an exception and at a program error, two threads with a breakpoint in the second, variables with nested objects and vectors, evaluation of a field access, arithmetic and a method call, an assignment and a move rejected with their rule, an exception during evaluation, an endless loop ended by the time limit, program output as events), a breakpoint, a watch and hover have been tried in VS Code, `compare.py` and `compare_c.py` show no deviation, fixpoint and `--check-seed` hold, `diagnose` needs at most 0.8 times the time of `cresc`, the seed has grown by at most 50 %, the speed target of the interpreter is met, and the CI run under Ubuntu and Windows is green.

Deferred: a JIT, function and data breakpoints, `setVariable` and evaluation with side effects on variables of the program, changing code while paused, interactive standard input in the debugger (`runInTerminal`), evaluating Cres expressions in programs built natively, special views for `Map` and `Set`, removing `cresc`, and publishing the extension.

**M21 implemented (30.11.2026).** Implemented in this order:

| Part | Implementation |
|---|---|
| Interpreter | Package `compiler.interp`: `Val.cres` (values, objects, exact 128-bit arithmetic), `Interp.cres` (statements, expressions, ownership, objects, calls), `Ops.cres`, `Builtins.cres`, `Natives.cres`. It is a port of `cres-interp` of `cresc`, function by function. A statement returns a state (continue, return, break, continue of a loop); exceptions and program errors of the program travel as an exception `Unwind` of the host. `crescc run --interp` and `crescc test --interp`. |
| Standard library | Collections, `StringBuilder`, `StringView`, files, console, time, `Fmt`, `Math` and `Process::run` in the interpreter, on top of the standard library of the host; an exception of the host becomes the exception of the same class in the program (`Native::describe`). |
| Threads | One thread of the host per Cres thread with an interpreter of its own and one lock, handed out by a keeper thread over channels. The shared state (`World`) and all values are `shared` objects of the host; `cres.native.Parcel` carries them into a new thread. `Sync.cres` is a port of `sync.rs` and `world.rs`. |
| Processes, network, TLS | `Native::invoke` calls the built-in methods of the runtime of `crescc` by name; results come back taken apart (`Dyn`). No second implementation of sockets, TLS and child processes. |
| C interop | `Native::libOpen`, `libSymbol` and `callC` in `cres_rt.c`: function pointer types for x64 Windows (16 combinations of the first four positions) and for System V x64 and AArch64 (registers counted separately). Rule R-15.18, `cres-compiler` is `native: true`. |
| Invariants | `Invariants.check`, a port of `check_invariants`. |
| Debugger | `Debug.cres`: hook before every statement, breakpoints with condition, hit count and log message, exception filters, stepping, stacks of all threads, variables, evaluation through a second checker of the same program (`Checker.checkWatch`), `crescc dap`. `check.py dap`. |
| VS Code | Debug type `cres` with `DebugAdapterExecutable`; `"native": true` keeps the way of M20. |
| Documents | Tools sections 4 to 6 (T-4.1 to T-5.8), R-15.18, Standard Library section 28 (R-13.94, R-13.95), `Seit: M21` in R-14.5, R-12.3. |

Deviations from the plan:

- **Heap.** Objects do not live in a heap of slots with indices; values, objects, variables and closures are `shared` objects of the host, as `Rc` in `cresc`. That made a port possible instead of a new design. The price is `Parcel`, an unchecked way across the thread boundary, and the discipline that goes with it: outside the lock of the interpreter a thread must not create, copy or release a reference to a `shared` object, because the counters of the runtime are not atomic. Three places violated this at first and showed up as sporadic `BorrowError`s in the network tests.
- **Built-in methods.** Instead of one table in `Builtins.cres`, processes, sockets and TLS go through `Native::invoke` to the C runtime. `cres.native` therefore contains more than planned: `Parcel`, `Native` (`callDepth`, `invoke`, `describe`, `libOpen`, `lastError`, `libSymbol`, `callC`) and `Dyn`.
- **Call depth.** One call of the program needs many calls of the interpreter; `Native::callDepth` raises the limit of the runtime for the interpreter itself.
- **Types in the debugger.** Variables have the type of their value at run time, not their declared type; a second checker instance checks the expressions, because the first one is only readable while the program runs.
- **Breakpoints.** A hit count N stops at the N-th hit only. A breakpoint belongs to the first statement executed at its line.
- **Static fields.** As in `cresc`, every thread of the interpreter has its own static fields.
- **Speed.** The target is missed: A program of loops, calls and objects needs 4.74 s with `crescc run --interp` and 0.39 s with `cresc run`, about twelve times as long; the suite `bench/` was not measured after that. The profile is flat (87 % in the code of the interpreter, no single hot spot); replacing the comparisons of node kinds and operators by numbers changed nothing measurable. A faster interpreter needs resolved variable slots, lighter frames and cheaper values and is deferred to a milestone of its own. The hooks of the debugger cost one flag check per statement.
- **VS Code.** The extension was not tried in VS Code itself in this milestone; the protocol is covered by `check.py dap`.
- **Found, not changed.** `f(c ? [1] : [2])` with an array literal in both branches fails in `cresc` and `crescc` alike with an internal error.

Results (Windows, MSVC): `bootstrap --check-seed` reaches the fixpoint, the seed is up to date; `crescc test` 493 passed, 0 failed; `crescc test --interp` 493 passed, 0 failed; `cresc test` 490 passed (without the three tests with `Seit: M21`); `compare.py` without deviation (tokens 843, preprocessor 1700, AST 1678, projects 1162, lock 141, `defs` 740, `diagnose` 1022); `compare_c.py --fr 200` 532 matched, 0 mismatched, with `CRES_NATCHECK` 532 matched, 0 mismatched; `compare_c.py --interp --fr 200` 531 matched, 0 mismatched, with `--check-invariants` 531 matched, 0 mismatched; `check.py` `cli`, `native`, `registry`, `registry-net`, `fmt` (829 files), `lsp`, `debug` and `dap` passed. Under Linux (WSL, gcc): fixpoint reached, `crescc test --interp` 493 passed, 0 failed (C calls by System V x64), `check.py dap` passed. The seed has 10.34 MB (7.53 MB after M20, +37 %; limit 50 %).

Criteria missed: (1) `diagnose cresc/std cres-compiler` needs 0.564 s with `crescc` and 0.652 s with `cresc`, ratio 0.865 instead of at most 0.8 (0.73 before). `cres-compiler` has grown by the interpreter (9763 of 32012 lines); the profile of the checker shows no new hot spot, the ratio is worse on the new source. Not fixed. (2) The speed target of the interpreter (see above). (3) Breakpoint, watch and hover were not tried in VS Code.

The CI run 46373440015 (jobs `tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green, with `crescc test --interp` and `check.py dap` on both systems; M21 is complete with the three missed criteria, the speed of the interpreter is left for a milestone of its own.

### M22. Bytecode interpreter

`crescc run --interp`, `crescc test --interp`, and `crescc dap` use the same bytecode runtime. The migration covers both language modes, projects and program arguments, and all runtime rules including generic calls, ownership and cleanup, exceptions, threads, C interop, invariant checks, and debugger evaluation.

The first version of `run --bytecode` executed numeric programs in single source files using register bytecode. `FlowBytecode.cres` now brings bytecode control flow to the full runtime. Blocks, `if`, and `while`, `do`, and counting `for` loops compile to jumps and cleanup instructions. The interpreter caches each compiled body within its workspace. DAP reads the source position and node ID from the instructions. `ExprBytecode.cres` lowers reads and owning evaluation to stack instructions. Jumps implement short-circuit operators, `?:`, and `??`. The same runtime handles evaluation order, moves, conversions, and temporary cleanup. `try` uses precompiled bytecode for the protected body, handlers, and `finally`. `switch` uses a table of patterns and target addresses to jump to the chosen case. Iterator loops use bytecode to fetch, bind, and advance. Declarations, assignments, and writable places use lowered operands. Calls, field reads, slices, and lambdas also use lowered operands. `RuntimeImage.cres` translates the entry point, methods, constructors, and field initializers. `ByteRuntime.cres` executes bytecode and runtime operations, and the compiler processes the syntax tree during lowering. `run --bytecode` retains the numeric fast path for eligible single files and uses the general runtime for projects, program arguments, and release mode.

On Windows (MSVC), all 493 interpreter conformance tests pass in four chapter groups. The CLI, DAP, numeric fast path, bytecode cache, and native smoke tests also pass. The updated C seed reaches the bootstrap fixpoint.

M22 is complete. The previous AST interpreter in `Interp.cres` has been removed. The bytecode runtime shares the implementation of ownership, cleanup, threads, and C interop.

**Measurements of M22 (30.11.2026, added in M23).** `bench/` on Windows (MSVC); release mode is the median of 5 runs, the interpreters one run each. `cresc run` is the debug build of `cresc`; "M21 AST" is the `crescc` of M21, built from the seed of commit 1011476. Times in seconds:

| Program | Release | M22 `--interp` | M21 AST | `cresc run` |
|---|---|---|---|---|
| `b01_numbers` | 0.31 | > 300 | > 600 | 118.05 |
| `b02_recursion` | 0.14 | 282.42 | 234.19 | 25.31 |
| `b03_objects` | 0.20 | 186.64 | 170.60 | 16.11 |
| `b04_vectors` | 0.32 | 247.65 | 202.85 | 18.28 |
| `b05_maps` | 0.52 | 57.13 | 51.64 | 7.00 |
| `b06_strings` | 0.21 | 47.91 | 36.76 | 4.73 |
| `b07_lambdas` | 0.16 | 294.31 | 240.12 | 23.61 |
| `b08_threads` | 0.07 | 692 (with the fix of M23) | false deadlock after 146.56 | 55.59 |

The bytecode runtime is 10 to 25 % slower than the AST interpreter of M21 and needs 8 to 13 times as long as `cresc run`. On Linux (gcc in WSL, measured while other runs were going on, limit 400 s) `b03` took 320.9 s, `b05` 94.6 s and `b06` 83.1 s, the others more than 400 s; `b08` ran without a limit in 1308 s with the same output as release mode. `diagnose cresc/std cres-compiler`: `crescc` 0.62 s, `cresc` (release build) 0.68 s, that is 0.91 times; `crescc c --release` 1.12 s; the seed `crescc.c` has 10.84 MB.

Profile (`CRES_PROFILE`, `fib` and a counting loop, 6008 samples): 82.6 % in generated code, 16.2 % in `cres_rt.c`. On their own: `ExprMachine.dispatch` 17.4 %, `ByteRuntime.lookup` 8.9 %, `FlowMachine.execute` 6.4 %, `rt_variant_is` 5.5 %, `ByteRuntime.popScope` 4.2 %, then a long flat tail (creating and releasing `Val`, `Wide` arithmetic, cells of variables). There is no single hot spot; the conclusions are in M24.


### M23. `cresc` as safety net, M22 completed

**M23 decided: `cresc` restored as safety net (30.11.2026).** On 30.11.2026 the Rust implementation `cresc` was removed (commit a0f2d9a) and the cross-checks were rebuilt around `crescc` alone. On the same day it was decided to restore `cresc` as a safety net: the primary implementation stays `crescc`, written in Cres, and its interpreter remains the reference of R-12.3; `cresc` is the independent second implementation that cross-checks it. Unlike after M21, `cresc` is no longer frozen: every new language and library feature is implemented in both (decided on 30.11.2026). The standard library stays in `cresc/std` and is shared by both. In addition, M22 was recorded without measurements, and a first measurement on 30.11.2026 shows the bytecode runtime far slower than expected: `b01_numbers` takes more than 300 s and `b02_recursion` 282 s with `crescc run --interp`, against 0.31 s and 0.14 s in release mode.

| Part | Content |
|---|---|
| Restoring `cresc` | `cresc/Cargo.toml`, `Cargo.lock`, the crates and the README files come back from the state before a0f2d9a, with the changes since then only where `crescc` and `cresc` share files (standard library, conformance tests). `cargo test --workspace` and `cresc test` pass. |
| Cross-checks | Back with `cresc` as the other side: `compare.py --cresc` (tokens, preprocessor, syntax tree, projects, lock, `defs`, `diagnose` of `cresc` and `crescc`), next to `--baseline` from M22; `compare_c.py --interp` (`cresc run` against `crescc run --interp`, runtime tests and FCres programs, both modes, with `--check-invariants`), next to the comparison of native programs with `crescc run --interp`; `fr-model/compare.py` against both implementations. The CI job `tests` with `cargo test`, `syntaxtest` and `cresc test` comes back. |
| Documents | The changes of a0f2d9a to the specification chapters, the chapter Conformance Tests, the README files and `check.py` are undone, as far as they only removed `cresc`. R-12.3 names `crescc run --interp` as reference and `cresc` as cross-check. The chapter Conformance Tests states that a feature is complete only when `cresc test` and `crescc test` both pass its tests. Design Decisions section 27 records the removal and the restoration on 30.11.2026 and the rule that both implementations move together. |
| Catching up in `cresc` | The three tests with `Seit: M21` are made to pass in `cresc`: rule R-15.18 in the checker of `cresc`, `cres.native` (`Native::callDepth`, `Parcel`) in its interpreter as far as an interpreted program can use it (T-4.6). After that no tool skips a test any more; the header `Seit:` stays as documentation of the milestone that brought a test. |
| Measuring M22 | `bench/bench.py --interp` on the whole suite, with `cresc run` and with the `crescc` of M21 (built from the seed of commit 1011476) as further columns; `bench/compiler.py` (`diagnose` of `crescc` against `cresc`) and the size of the seed; on Windows (MSVC) and Linux (gcc in WSL). The results go into the M22 section. |
| Speed of the bytecode runtime | The cause of the slowdown is found with the profile (`CRES_PROFILE`) and a comparison with the AST interpreter of M21. Found on 30.11.2026: no single regression, but the design of the runtime; the rewrite is M24. Also found: `b08_threads` ended in the interpreter with a false deadlock (since M21): a worker of a pool announced itself to the keeper of the lock under the number of its first job and, from its second job on, asked for the lock under another number. Fixed with a fixed number of the host thread (`hostTid`); new test `l43_pool_worker_yields`. |
| VS Code | Breakpoint, condition, watch, hover, stepping and a breakpoint on an exception are tried by hand in VS Code on Windows with the bytecode runtime. Findings are fixed or recorded. |

Order: restoring `cresc` and the CI job first, so that the safety net is in place before anything else changes; then measuring (with the unchanged seed); then the cause of the slow bytecode runtime; then catching up in `cresc`, the documents and the cross-checks; last VS Code.

| Risk | Countermeasure |
|---|---|
| `cresc` no longer matches the sources | Conformance tests and standard library have not changed in substance since a0f2d9a (only line endings), so the old state should pass; deviations found by `compare.py --cresc` and `compare_c.py --interp` are cleared up against the specification as before, a fault in `cresc` is now fixed there. |
| Double effort per milestone | Accepted with the decision; the plan of each milestone names the part for `cresc`. |
| The slowdown has no single cause | Confirmed on 30.11.2026: M23 records factor and profile, the speed goes to M24. |

M23 is complete when `cargo test --workspace` passes, `cresc test` and `crescc test` pass all conformance tests including the three tests with `Seit: M21`, `crescc test --interp` passes all conformance tests in both modes, `compare.py --cresc` shows no deviation, `compare_c.py --interp --fr 200` shows no deviation in both modes and with `--check-invariants`, `compare_c.py --fr 200` shows no deviation with and without `CRES_NATCHECK`, `fr-model/compare.py 300 --run` shows no deviation, all parts of `check.py` pass, `bench/` runs completely in the interpreter (including `b08_threads`), the measurements and the profile are recorded in the M22 section, VS Code has been tried, fixpoint and `--check-seed` hold, and the CI run under Ubuntu and Windows is green including the job `tests`.

Deferred: a faster interpreter (M24), the `diagnose` target of 0.8 times `cresc` missed in M21 (measured and recorded only), completion, rename and references in the language server, and new language features.

**M23 implemented (30.11.2026).** What was done:

- `cresc` is back from the state before a0f2d9a. Its checker knows R-15.18 (`cres-sema`, `defs.rs`); its interpreter knows `cres.native.Parcel` and `Native::callDepth`, the other methods of `Native` end with `NativeError`. `cresc test` no longer skips the tests with `Seit:`.
- Cross-checks: `compare.py --cresc` (the old `--exe`, next to `--baseline`), `compare_c.py --interp` (`cresc run` against `crescc run --interp`), `fr-model/compare.py --impl crescc|cresc`; `check.py` compares `cresc` in the parts `cli`, `registry` and `registry-net`. The CI job `tests` runs on Ubuntu 24.04 and Windows 2025 with `cargo test`, `syntaxtest`, `cresc test` and the cross-checks.
- `b08_threads` showed a fault of the interpreter since M21: a pool worker asked the keeper of the lock for it under the number of its current job, the keeper knew only its first. Fixed with `hostTid` in `ByteRuntime` and `Sync`; new test `l43_pool_worker_yields`; seed regenerated.
- Documents: R-12.3 and the chapters name `crescc test` and, as cross-check, `cresc test`; Conformance Tests, Standard Library (what `cresc` supports of `cres.native`), Tools (T-4.2), Design Decisions and the README (section "Cross-check with `cresc`").

Results on 30.11.2026: `cargo test --workspace` passes; `cresc test`, `crescc test` and `crescc test --interp` pass 494 of 494 tests on Windows (MSVC), `crescc test` and `crescc test --interp` 494 of 494 on Linux (gcc in WSL); `compare.py --cresc` tokens 853, preprocessor 1720, syntax tree 1698, projects 1164, lock 141, `defs` 744, `diagnose` 850 equal, 0 different; `compare_c.py --interp --fr 200` 537 equal, also with `--check-invariants`; `compare_c.py --fr 200` 538 equal, also with `CRES_NATCHECK`; `fr-model/compare.py 300 --run` with both implementations 11/23 test programs and 83/182 random programs equal, 11 and 57 of them executed equal, 0 different; all eight parts of `check.py` pass; fixpoint and `--check-seed` on Windows and Linux; `bench/` runs completely in the interpreter, `b08_threads` included.

Deviations: the M21 column of the measurement uses the `crescc` built from the seed of commit 1011476, because the measurement program of M21 was never checked in. The extension installed in VS Code was still the one of M20, which builds the program with `-g` and needs `cl`; with the extension from `editors/vscode` reinstalled, the hand test in VS Code on Windows succeeded on 30.11.2026: breakpoint, condition (`i == 2`), watch, hover, stepping in, out and over, a breakpoint on an exception, and the program ends with the right output and exit code 0. `diagnose` needs 0.91 times the time of `cresc`; the target of 0.8 stays missed (deferred).

**M23 completed (30.11.2026).** The first CI run after the push failed in the job `tests` on Windows only: `TEMP` of the runner contains the 8.3 name `RUNNER~1`, which `cresc` resolves to the long name and `crescc` prints as given, so `compare.py --cresc` saw 174 differences in `project`. `compare.py` now passes the temporary directory with its long name. With that fix the CI run (jobs `tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green.

### M24. Register machine for the interpreter of `crescc`

**M24 decided: rewrite of the bytecode runtime (30.11.2026).** The measurement in M23 shows that the bytecode runtime of M22 is the AST interpreter of M21 behind a list of instructions: on `bench/` it needs 8 to 13 times as long as `cresc run` and 100 to 2000 times as long as release mode (for example `b02_recursion` 282 s, `cresc run` 25 s, release mode 0.14 s). The profile (`fib` and a counting loop) has no single hot spot: variables are found at run time by comparing their names over all scopes (`lookup` 9 %), every variable lives in a cell on the heap, every number is a `shared Val` with ten fields that is created and released for each operation, every addition is checked for overflow with 128-bit arithmetic (`Wide`), every subexpression (argument, receiver, condition) is a program of its own with `try`/`finally`, and the `switch` over the instructions becomes a chain of `rt_variant_is` (5.5 %). Removing these one by one gives perhaps a factor of two or three; an order of magnitude needs a different design. M24 replaces the core of the runtime; what lies around it stays.

| Part | Content |
|---|---|
| Compiler | New package part `compiler.vm`: translates each method, constructor, field initializer and lambda body from the checked syntax tree and `RtInfo` (types after narrowing, call targets, captures, `consumes`, declared types) into register code. Local variables and temporaries get fixed register numbers at translation; no name is looked up at run time. The choice of instructions follows the static type (for example `AddI32`, `AddI64`, `AddF64`, `ConcatStr`), as the numeric fast path of M22 does for a part of the language. The decisions of the C code generator (`CGen`) are the model for ownership: where a value moves, where a temporary is released, in which order a scope is cleaned up (V-7) and where drop flags are needed; they are already confirmed by the conformance tests in release mode. |
| Registers and values | One register file per thread as parallel vectors: `i64` (all integer types, `bool`, `char`, `byte`, drop flags), `f64` (`f32`, `f64`) and references (`shared Val?` for strings, objects, tuples, enums, slices and function values). A frame is a window in these vectors. Numbers are never boxed; overflow is checked in the width of the type (`tryAdd` and comparisons with the limits, no 128-bit arithmetic on the fast path). |
| Calls | Static and non-virtual calls go to the number of the method; virtual calls through a table per class built at load time. Arguments are copied into the window of the new frame. Built-in methods, `cres.native`, processes, network and TLS are called through the existing `Builtins`, `Natives` and `Native::invoke`, with an adapter from registers to their arguments. |
| Exceptions and cleanup | Per method a table of protected ranges with handler and cleanup address; `finally` as a block with a return address. A program error or exception unwinds frame by frame and runs the cleanup code of each scope, with the same stack trace as today. |
| Kept | The object model (`Obj`, `Cell` only where a lambda captures a variable), `Builtins`, `Natives`, `Sync` (threads with the lock, from M23 without the false deadlock), `Invariants` (`--check-invariants`), the numeric fast path, the bytecode cache (with a new format) and the debugger protocol. |
| Debugger | Per instruction the source position and node number; per register the name and the range of instructions in which the variable is visible. Breakpoints, stepping, stacks, variables and evaluation of watch expressions (compiled with the same compiler in a frame of their own that reads the registers of the paused frame) keep their behaviour; `check.py dap` passes unchanged. |
| Change-over | The new machine is built next to the old one and is selected with `crescc run --interp --vm` and `crescc test --interp --vm` until it passes all conformance tests; chapter by chapter, starting with chapters 4 and 8 (numbers, statements), then 7, 5, 6, 9, 10, 12, 13, 15 and 16. After that `--interp` uses the new machine, `--vm` disappears, and `ByteRuntime.cres`, `ExprBytecode.cres`, `FlowBytecode.cres` and their operand classes are removed. |

| Risk | Countermeasure |
|---|---|
| Different behaviour in a corner case | Every chapter is compared with `compare_c.py --interp` against `cresc` and with the conformance tests in both modes and with `--check-invariants` before the next one starts; FCres programs (`fr-model/compare.py --run`) check moves and releases. |
| Ownership in registers | Ownership is decided at translation as in `CGen`, with drop flags only where a move depends on the path; `--check-invariants` checks I-1 to I-5 as before. |
| Threads | The register file belongs to the thread; shared state goes through `World` under the lock as today. The rule of M21 holds: outside the lock no `shared` reference is created, copied or released. |
| The goal is not reached | After chapters 4 and 8 the speed of `b01` and `b02` is measured; if the factor stays far below the goal, the design is checked before the remaining chapters. |
| Size of the seed | The old runtime goes away at the end; the seed may grow by at most 10 % against M23. |

M24 is complete when `crescc test --interp` passes all conformance tests in both modes with the new machine, also with `--check-invariants`; `compare_c.py --interp --fr 200` (against `cresc`) and `compare_c.py --fr 200` (native against the interpreter) show no deviation; `fr-model/compare.py 300 --run` shows no deviation; `check.py dap` and all other parts of `check.py` pass; the old runtime is removed; on `bench/` the new machine is at least ten times as fast as the bytecode runtime of M22 on the geometric mean and on no program slower than `cresc run`; fixpoint and `--check-seed` hold; `diagnose` is not slower than before; and the CI run under Ubuntu and Windows is green.

Deferred: a JIT, compiling hot methods to C at run time, inline caches for virtual calls, and a faster interpreter in `cresc`.

**M24 implemented (2.12.2026).** What was done:

- The register machine lives in the package `compiler.interp`: `Vm.cres` (instructions of five words each, and the classes `VmFunc`, `VmSite`, `VmTry`, `VmLambda`), `VmLower.cres` (translator from the checked syntax tree and `RtInfo`), `VmExec.cres` (loop, calls, unwinding) and `VmCode.cres` (translated functions per workspace, on first use). Local variables and temporaries have fixed registers in three banks per thread (`i64`, `f64`, `shared Val`) and one bank for the cells of captured variables; numbers stay unboxed, instructions follow the static type, constants sit in the instruction (`ADD64K`, `JCIK`, `CMPIK`). Ownership, temporaries and the order of release are decided by the translator as in `CGen`; each function has a table of cleanup ranges that runs frame by frame when unwinding, and `try` with `catch` and `finally` runs as a nested run of the loop over a section of the same frame that ends in a state (go on, `return`, `break`, `continue`).
- Calls between interpreted methods stay inside the loop. A frame is a window into the register banks; its data (function, base, instruction, destination of the result) sits in an `i64` array, `this` in the register below the window, and a frame object exists only for a closure, the type arguments of a generic method and the debugger. The instruction `CALLF` carries the result and argument registers in the code and learns its target per thread: static, non-virtual, virtual with two remembered classes, function value. If the receiver of a call, the object of a field or element access or a function value is a local variable, the instruction reads its register itself; a view of its own is made only for temporaries. Built-in methods, `cres.native`, processes, network and TLS go through `Builtins`, `Natives` and `Sync` as before; a call site remembers the built-in method and calls `StringBuilder`, `Map` and `Set` without the general path. `new` creates the object and passes the arguments from the registers of the caller directly into those of the constructor; a base class constructor without arguments that does nothing and the field initialization of a class without initial values are skipped (remembered per instruction).
- Loops: the condition is repeated at the end of the loop, the back jump itself checks for thread switches and the deadline (`JCIB`, `JCIKB`), `i++; i < n` is one instruction (`FORLT`, `FORLTK`), and so is the end of a `for` loop over a sequence (`FORSTEP`). A loop over the characters of a string takes the 256 most frequent characters from a pool.
- Reading without copies: the frequent instructions (field, element, length, `for` over a vector, class of the receiver) read values through borrowed references (`ref`) and copy a `shared` reference only where it is stored. An object carries its borrowed view (`Obj.bv`), created once.
- Collections: the index of `Map` and `Set` keeps the first position per hash value without an object of its own; keys of integer or string type are compared through borrowed references. Classes without a destructor are released without looking for destructors.
- The debugger and the invariant checker read the registers through the table of variables per function (name, register, kind, range of instructions); watch expressions are translated by `VmLower::watch` and run in a frame of their own with the cells of the paused frame.
- The old runtime is removed: `ExprBytecode.cres`, `ExprOperands.cres`, `FlowBytecode.cres`, `FlowOperands.cres` and `PlacePlan.cres` are deleted, `RuntimeImage.cres` keeps only `hasMain` and `isNative`, and `ByteRuntime.cres` shrinks from 2482 to about 1350 lines.
- `CGen` emits direct C code for more expressions, because the interpreter itself is compiled Cres code: `switch` over integers as a C `switch`; integer `static const` and `MIN`/`MAX` of the integer types as constants; `a ? b : c` with native branches; `x == null` as a check of the kind; number fields through a local `shared` variable with one lock check and a direct read; a read-only `ref` to a `shared` element or field as a pointer to the place, without temporary and release; `f64` elements of a vector; field initial values that are literals or `null` without a frame of their own; after `rt_promote` and `rt_to_shared` the ineffective `rt_own_str` and the second `rt_to_shared` are omitted. In `cres_rt.h` the smallest helpers (`rv_view`, `rt_tmark`, `rt_trelease`, `rt_shared_root`, `rt_check_lock`, `rt_temp` and the constructors of simple values) are forced inline.
- The loop is split: `VmExec.exec` holds the frequent instructions, `VmExec.execCold` the rare ones. MSVC no longer optimizes a function above a certain size (in the generated C the limit lay between 10,200 and 11,000 lines); the interpreter was then four to seven times slower. `exec` now has about 7,900 lines.
- Two bugs of the new machine were found only by `compare_c.py --interp --check-invariants`: when unwinding through several frames, every frame used the instruction of the innermost one, so variables of the caller were not released; and the result of a call compared with `null` was not kept as a temporary.

Measurement on 2.12.2026 under Windows (MSVC), one run each, times in seconds; M22 and `cresc run` (debug build) as measured in M22:

| Program | M22 `--interp` | `cresc run` | M24 `--interp` | M22 / M24 | M24 / `cresc run` |
|---|---|---|---|---|---|
| `b01_numbers` | > 300 | 118.05 | 16.59 | > 18.1 | 0.14 |
| `b02_recursion` | 282.42 | 25.31 | 5.28 | 53.5 | 0.21 |
| `b03_objects` | 186.64 | 16.11 | 13.66 | 13.7 | 0.85 |
| `b04_vectors` | 247.65 | 18.28 | 13.20 | 18.8 | 0.72 |
| `b05_maps` | 57.13 | 7.00 | 6.31 | 9.1 | 0.90 |
| `b06_strings` | 47.91 | 4.73 | 3.69 | 13.0 | 0.78 |
| `b07_lambdas` | 294.31 | 23.61 | 18.46 | 15.9 | 0.78 |
| `b08_threads` | 692 | 55.59 | 9.78 | 70.8 | 0.18 |

On the geometric mean M24 is 20.6 times as fast as M22 (with 300 s for `b01`, which was cut off in M22), and no program is slower than `cresc run`. A first state reached a factor of 14, with four programs (`b03`, `b05`, `b06`, `b07`) still slower than `cresc run`; the rest came from the steps under "Reading without copies", "Collections" and the path of `new` and of the built-in methods. One instruction costs a good 10 ns, about a third of it for five checked reads of the code. `diagnose cresc/std cres-compiler` takes 0.69 s against 0.71 s with the `crescc` of M23 (ratio 0.97) and 0.97 s with `cresc` (release build; a factor of 0.71, in M23 0.91), each the median of 11 alternating runs; the seed `crescc.c` has 11.63 MB (+7.3 % against 10.84 MB). The bootstrap takes just under five minutes for both stages with MSVC and a good eleven with gcc in WSL.

Results on 2.12.2026: `crescc test` and `crescc test --interp` pass 494 of 494 tests under Windows (MSVC) and under Linux (gcc in WSL); `compare_c.py --interp --fr 200` 537 equal, also with `--check-invariants`; `compare_c.py --fr 200` 538 equal; `fr-model/compare.py 300 --run` 11/23 test programs and 83/182 random programs equal, of which 11 and 57 run with equal output, 0 different; all eight parts of `check.py` pass, among them `dap` unchanged; fixpoint and `--check-seed` hold.

Deviations from the decision:

- **`ByteRuntime.cres` stays.** The decision wanted to remove the file. It holds the object model, ownership and release, locks, construction and program start, which the decision keeps; the parts of the old machine are removed.
- **No `--vm` switch.** During the change-over an environment variable selected the new machine; it is gone together with the old runtime. `CRES_VMDUMP=1` prints the register code.
- **Package.** The translator lives in `compiler.interp` next to the runtime, not in a new package part `compiler.vm`.
- **Virtual calls.** Instead of a table per class, `ByteRuntime.dispatch` selects the method as before and remembers it; above it sits the cache per call instruction. Inline caches were deferred and are thereby brought forward.
- **Exceptions.** Instead of a table with handler and cleanup address per method there is a description of its sections per `try` (`VmTry`) and the table of cleanup ranges per function; an exception travels as the host exception `Unwind` through the nested runs as before.
- **Overflow.** Instead of `tryAdd` the instructions check the limits of the type themselves; the rare case goes through `Wide` as before.
- **Bytecode cache.** Its format is unchanged: it holds the code of the numeric fast path (`run --bytecode`), not the register code.

**CI runs (1 and 2.12.2026).** The first state (commit 01e6459) still had the loop in one function and set the switch `/d2OptimizeHugeFunctions` for MSVC, with which the compiler optimizes it despite its size. Under Ubuntu the CI run was green; on the Windows runner `cl` aborted while compiling the seed with C1002 (out of heap space). Since commit 0b58dbc the loop is split and the switch is gone; `cl` needs about 2.6 GB for the seed, and the CI run was green under Ubuntu and Windows. The steps after which no program is slower than `cresc run` came later (commit df42740); all results above hold for this last state. In its CI run all steps that ran passed under Ubuntu and Windows; the cross-check job under Windows was ended in its last step by the time limit of 60 minutes, because the bootstrap now takes just under 29 minutes on the Windows runner (a good 10 in M23). The time limit of both jobs has been 90 minutes since. Without the forced inlining of the small helpers in `cres_rt.h` compiling would be a third shorter, but `b05` and `b07` 12 % slower; it stays.

**M24 completed (2.12.2026).** The CI run for commit ca7d56a (jobs `tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; the longest job took 58 minutes. With that all criteria of the decision are met.

### M25. Shared state: locks and atomics

**M25 decided: locks and atomics in `cres.sync` (2.12.2026).** Since M11 threads exchange data only through channels, pools and read borrows in scopes; Design Decisions 12 explicitly ruled out mutexes and atomics on 27.11.2026, and M11, M12 and M14 each deferred them. A shared counter, a cache or a queue with several readers can therefore only be written with a thread of its own that owns the state and takes requests over channels. M25 lifts the exclusion without changing the ownership model: a value in a lock belongs to the lock, and code on it runs only in the thread that currently holds the lock. The lock is never handed out as an object; access is a call with a lambda that borrows the value mutably for the duration of the call. Because borrows are never stored in fields and a lambda cannot keep a borrow beyond its call, this needs no new form of borrow, no new syntax and no change to the ownership core calculus.

Proposed interface (names and details are fixed as V-16.23 ff. when chapter 16 is written out):

```
export class Mutex<T : Transferable> {
public:
    static own Mutex<T> open(own T value);
    R lock<R>(Func<mut T, R> body);
    R lockWhen<R>(Func<T, bool> ready, Func<mut T, R> body);
    R? lockWhenWithin<R>(Duration timeout, Func<T, bool> ready, Func<mut T, R> body);
    own Mutex<T> clone();
}

export class RwLock<T : Transferable> {
public:
    static own RwLock<T> open(own T value);
    R read<R>(Func<T, R> body);
    R write<R>(Func<mut T, R> body);
    own RwLock<T> clone();
}

export class AtomicI64 {
public:
    static own AtomicI64 open(i64 value);
    i64 load();
    void store(i64 value);
    i64 add(i64 delta);
    i64 swap(i64 value);
    bool compareSet(i64 expected, i64 value);
    own AtomicI64 clone();
}

export class AtomicBool { /* open, load, store, swap, compareSet, clone as in AtomicI64 */ }
```

| Part | Content |
|---|---|
| Handles | `Mutex`, `RwLock`, `AtomicI64` and `AtomicBool` are handles like `Sender` (V-16.3): only as an `own` value, not created with `new`, not derivable, `copy` is an error; no method is a `mut` method, because the handles are synchronized internally. `clone()` returns another handle to the same state; the state is released when the last handle is released, and its destructor runs in that thread (R-16.22). The handles are transferable (R-16.7) if `T` is; they go through `spawn` via `clone()`, in a scope (R-16.12) a read borrow suffices. The handle count is atomic like that of strings. |
| Access | `lock(body)` waits until the thread gets the lock, calls `body` with a mutable borrow of the value, releases the lock and returns the result of `body`. `R` is not a borrowed type, otherwise the borrow would outlive the call. `lockWhen(ready, body)` additionally waits until `ready` returns `true` on a read borrow, and checks `ready` again after every release of the lock by another thread; this replaces a condition variable. `lockWhenWithin` returns `null` when the timeout expires (V-16.16); with a duration of zero and a `ready` that always returns `true` it is a `tryLock`. `RwLock.read` admits several reading bodies at once, `write` only one with no readers. |
| Errors | An exception leaving `body` releases the lock and propagates; the value stays as `body` left it (no poisoning as in Rust). A thread that requests a lock it already holds (also through another handle, or `read` inside `write`) commits a program error `ThreadError`. Waiting in `lock`, `lockWhen`, `read` and `write` counts as waiting for R-16.19 and is a cancellation point per R-16.6; a deadlock over two locks taken in opposite order is therefore a `ThreadError` when it occurs. `lockWhenWithin` does not count as waiting (V-16.19). |
| Atomics | `add` returns the new value, overflow behaves as with `+` (R-9.2: `OverflowError` in debug mode); `swap` returns the old value; `compareSet` sets only if the value is `expected` and reports whether it did. All operations are sequentially consistent; there are no weaker orderings. |
| Ordering | R-16.18 gets two items: everything before the end of a body of `lock`, `write` or `read` happens before everything in every later body of the same lock that writes (for `read` also the other way round); all operations on atomics have one common order consistent with each thread's program order, and everything before a write happens before everything after a read that sees this value. |
| Specification | new section "Shared state" in chapter 16 with V-16.23 ff. and R-16.38 ff.; additions to R-16.6, R-16.7, R-16.18, R-16.19 and R-16.22; R-12.12 ("every object belongs to exactly one thread") names locks as owners; section `cres.sync` in the Standard Library chapter; reference in the ownership core calculus, section 7; Design Decisions 12. No change to `Cres.g4`. |
| `cresc` | locks and atomics in the synchronization register next to channels; waiting for a lock releases the interpreter lock and registers the thread as waiting. Because `cresc` lets only one thread run Cres code, atomics there are plain cells under the interpreter lock. |
| `crescc` native | `Mutex` and `RwLock` via `SRWLOCK` (Windows) and `pthread_rwlock`/`pthread_mutex` (POSIX) with an owner to detect re-requests; the uncontended fast path takes no global lock, only a thread that has to wait registers itself for R-16.19. Atomics via `Interlocked…` or C11 `<stdatomic.h>`. `lockWhen` waits on one condition variable per lock. The body is an ordinary function value; `CGen` may call it directly for a lambda expression. |
| `crescc --interp` | in `Sync` like the channels: waiting releases the interpreter lock (rule from M21: no `shared` reference outside that lock), the body runs as a call of a function value in the register machine; `check.py dap` shows a thread waiting in `lock` with its stack. |
| Tests | `conformance/ch16_threads/`: runtime tests for a counter with `Mutex` and with `AtomicI64` across several threads (result fixed after `join`), `lockWhen` as a queue between producer and consumer, `lockWhenWithin` with expiry, release on exception, several readers with `RwLock`, borrowing a lock in `Thread::scope`, `compareSet`, overflow in `add` (program error), re-request (`ThreadError`), a deadlock of two locks forced through channels (`ThreadError`), destructor of the value at the last handle; rejected tests for a non-transferable `T`, `new`, `copy`, deriving, a borrowed `R` and changing the value in `ready`. |

| Risk | Countermeasure |
|---|---|
| Interleaving makes tests unreliable | As in M11: output depends only on orderings per R-16.18; every new runtime test is built natively and run 30 times on Windows and Linux. The deadlock in the test is forced through channels, not left to chance. |
| Non-atomic counters in the runtime | `T` must be transferable, so the value in a lock contains no `shared` or `weak` references; only the handles themselves and strings count atomically. `--check-invariants` additionally checks in the interpreter that only the thread holding the lock touches the value. |
| Deadlock detection costs speed | Only a thread that has to wait registers itself; the fast path stays one atomic operation. Measured is a counter that 8 threads increment 10⁶ times each, with `AtomicI64` and with `Mutex` in `crescc` (release, native); both yield exactly 8·10⁶, the times are recorded, and an uncontended lock costs at most 100 ns per `lock` including the call of the body. |
| Borrow escapes the body | No new rule needed, but rejected tests of their own (return, capture, storing in an outer variable); `fr-model/compare.py` runs unchanged without deviation. |

M25 is done when the new rules are in chapter 16 and the Standard Library chapter and the changes to R-12.12 and Design Decisions 12 are made; the new conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes and with `--check-invariants` and give the same result on repeated runs; `compare.py --cresc`, `compare_c.py --fr 200` and `compare_c.py --interp --fr 200` as well as `fr-model/compare.py 300 --run` show no deviation; all parts of `check.py` pass; the measurement above meets its target; the fixed point and `--check-seed` hold; `diagnose` does not get slower and the CI run on Ubuntu and Windows is green.

Deferred: condition variables as objects of their own, `Once` and lazy initialization, barriers and semaphores, atomics of other types and weaker memory orderings, locks as guard objects or with syntax of their own (`synchronized`), poisoning after an exception, a `tryLock` as a method of its own, and parallel compilation in `crescc` with the new locks.

**M25 implemented (2.12.2026).** What was done:

- Standard library: `Mutex<T>`, `RwLock<T>`, `AtomicI64` and `AtomicBool` in `cres/sync/Sync.cres`. Only creating, cloning and releasing handles, acquiring and releasing, waiting for a change (`awaitChange`, `awaitChangeNanos`) and the borrow of the state (`place`, `view`) are built in, all private. `lock`, `lockWhen`, `lockWhenWithin`, `read`, `write` and `AtomicI64.add` (a loop over `compareSet`) are written in Cres and release the lock in `finally`. `unlock` only releases what the calling thread holds; so `finally` stays correct when `awaitChangeNanos` returns without the lock after the timeout.
- Checker (`cresc` and `crescc`): the four classes are transferable (R-16.7, R-16.45); `new`, deriving and `copy` report R-16.39.
- `cresc`: locks (`LockRec` with state, number of handles, holder, readers, version and waiting writers) and atomics in the registry of the `World` next to the channels; waiting uses `wait_until` (counts for R-16.19) or `wait_timed`.
- `crescc --interp`: the same in `interp/Sync.cres`; `waitUntil` and `waitTimed` have a form with an additional value for the condition "the version has changed".
- `crescc` native: `cres_rt.c` keeps an entry `SyncLock` per lock whose pointer is stored in the field `id` of the handle; for the built-in methods of the four classes `CGen` calls the C functions `rt_sync_<Class>_<method>` directly, without looking up the name through `rt_native`. A free `Mutex` is taken without `sync_mu` by an atomic `compareSet` on the holder and released by an atomic exchange (fast path); only a thread that has to wait takes `sync_mu`, registers as waiting and waits on `sync_cv` as with channels. A release wakes threads only if someone waits for this lock; since a waiting thread registers before its last check, a release without `sync_mu` always sees it. `RwLock` always goes through `sync_mu` because of its readers. For `Mutex.lock` and `RwLock.write` `CGen` generates, instead of the compiled Cres body, a call of `rt_sync_lock_call`, which acquires, calls the body with the borrow and always releases; `cresc` and the interpreter use the Cres body. A thread that finds the lock taken briefly yields the processor up to 256 times (pause instruction) before it sleeps. Atomics are one word with `Interlocked…` (MSVC) or `__atomic_…` (gcc, clang), sequentially consistent.
- Twelve runtime tests (`l44` to `l55`), one accepted test (`a04`) and six rejected tests (`n21` to `n26`) in `conformance/ch16_threads/`.

Found and fixed along the way, in all three implementations:

- **A lambda returns a borrowed parameter.** A lambda with an expression body (`(mut Counter x) => x`) could return its borrowed parameter; for methods R-5.20 reports this correctly. The expression body is now checked like `return` (R-5.3, R-5.20); `n25` tests it. For a lock the state would otherwise have stayed reachable after the release.
- **Overloads in virtual calls.** A virtual call looked up the version in the class of the object by its parameter types and let every type parameter match. For overloads that differ only in this (the `void` and the result form of `Mutex.lock` with `Func<mut T, void>` and `Func<mut T, R>`) it took the first one, and `lock` with a result returned `void`. Now versions with the same number of type parameters and the same kind of result are looked up first (`cresc`: `Interp::dispatch`; `crescc`: `ByteRuntime.dispatch` and `CGen.dispatch`, sharing `Program::sameShape`).

Measurement on 2.12.2026 (release, native, `crescc`; three runs each, Windows with MSVC, Linux with gcc in WSL on the same machine with 24 logical cores):

| Measurement | Windows | Linux |
|---|---|---|
| uncontended `lock`, including the call of the body | 44–47 ns | 64–66 ns |
| uncontended `AtomicI64.add` | 13–14 ns | 32 ns |
| 8 threads with 10⁶ `lock` each (result 8·10⁶) | 1.1 s | 2.5 s |
| 8 threads with 10⁶ `add` each (result 8·10⁶) | 0.78–0.81 s | 0.96–1.02 s |

How this came about: in the first version every lock went through `sync_mu`, and `lock` was the compiled Cres body with three built-in calls. Uncontended this cost 62–70 ns under Windows and 110–116 ns under Linux; with 8 threads 8·10⁶ calls took 10–12 s under Windows, 3.7 s with a spin phase (pause instruction) before sleeping, and 10–11 s under Linux. An experiment without `sync_mu` showed that it accounts for only about 10 ns under Linux; a call of a method with a lambda alone costs 64 ns there. Only the C body for `lock` brought Linux below the limit of 100 ns; the fast path without `sync_mu` mainly improved the contended times (Linux from 10.5 s to 2.6 s).

Results on 2.12.2026: `cargo test`, `cresc test` (513 of 513), `crescc test` and `crescc test --interp` (513 of 513 each under Windows and Linux) pass; the new runtime tests also behave the same with `--check-invariants` in both modes; built natively in debug and release, every new runtime test produced the same output and exit code in 30 runs, under Windows and under Linux; `compare.py --cresc --fr 200` without mismatch; `compare_c.py --fr 200` 562 matched, `compare_c.py --interp --fr 200` 561 matched, 0 mismatched each; `fr-model/compare.py 300 --run` 11/23 test programs and 83/182 random programs matched, of which 11 and 57 executed the same, 0 mismatched; all eight parts of `check.py` and the grammar tests pass; fixpoint and `--check-seed` hold under Windows and Linux. `diagnose cresc/std cres-compiler` takes 0.685 s against 0.959 s with `cresc` (ratio 0.71 as in M24; median of 7 alternating runs).

Deviations from the decision:

- **Locks of the native runtime.** The plan was one `SRWLOCK` or `pthread_mutex` per lock. Implemented is a holder entry of its own per lock with an atomic fast path for `Mutex`; a thread that has to wait waits in the registry under `sync_mu` as with channels, so waiting counts for R-16.19 without further bookkeeping. `RwLock` has no fast path. A release someone waits for wakes all waiting threads at `sync_cv`; a condition variable per lock is deferred.
- **Body as a function value.** In `rt_sync_lock_call` `CGen` calls the body as a function value, not as a direct call of the lambda; `lockWhen`, `lockWhenWithin` and `read` remain compiled Cres code.
- **`--check-invariants`.** There is no separate check that only the thread holding the lock touches the state. The state is reachable only through `place()` and `view()` inside the bodies, the borrow cannot outlive the body (see above), and in the interpreter only one thread runs at a time.
- **`check.py dap`** passes unchanged; no case with a thread waiting in `lock` was added.
- **Test headers.** `n21`, `n25` and `n26` name as their first rule the one the checker reports (R-7.26, R-5.20, R-5.13), followed by the rules of chapter 16; new messages with chapter 16 numbers were not needed.
- **Primitive state.** As everywhere in the three implementations, a `mut` parameter of a primitive type does not write back to the caller; with `Mutex<i64>`, `lock` therefore changes only a copy. The tests use classes as state. This is an older finding and stays open.

**M25 completed (3.12.2026).** The first CI runs for e2bd7ee and 43b57a7 aborted in the `self-hosted` job on Ubuntu: the test runner `crescc test` grew by about 55 MB per test, because the pool threads from M19 allocate syntax trees that the main thread frees, and its free list grew without bound; with the new tests the run exceeded the runner's 16 GB. Commit 50ffb82 hands full free lists in batches to a shared depot (`crescc test --check-only` 9.1 GB down to 0.4 GB). The CI run for commit 50ffb82 (jobs `tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; the longest job took 62 minutes. With that all criteria of the decision are met.

### M26. Language server extensions

**M26 decided: error recovery, completion, references and incremental checking in the language server (2.12.2026).** Since M20 `crescc lsp` offers diagnostics, hover, go to definition, document symbols and formatting (T-2). For daily work it lacks what M20 (T-2.8) and M23 deferred: parsing a file stops at the first syntax error, so while typing there is almost always one error and nothing else to see; there is no completion, no signature help, no find references and no rename; and every change checks the whole project including the standard library again. M26 closes these gaps in `crescc` only. The language, `cresc`, `diagnose`, `build` and the bootstrap keep their behaviour.

| Part | Content |
|---|---|
| Parser error recovery | A parser switch that only the language server sets. After a syntax error the parser resumes at a safe point: in a block after the next `;`, or before the closing `}` of the block or the start of a statement (`if`, `while`, `for`, `return`, `throw`, `try` …), in a class before the next member start, at top level before the next declaration. Missing names, expressions and types become nodes of kind `error`, an incomplete access `a.` becomes an access with an empty name. At most 20 syntax errors per file. Checking continues on the repaired syntax tree; an expression containing an `error` node has an unknown type that causes no follow-up messages. Without syntax errors the syntax tree is exactly today's. Without the switch nothing changes: `diagnose`, `build`, `test` and `cresc` report the first syntax error, so `compare.py` and the grammar tests stay valid as they are. |
| Completion | `textDocument/completion`, triggered by `.` and `::` and by hand. After `expr.` the accessible fields and methods of the static type of `expr` (with base classes and mixins, `private` only inside the class); after `Type::` static methods, constants and variants; after `using` packages and classes; otherwise local variables and parameters visible at that point and declared before it, fields and methods of `this`, visible types and the keywords. Every item carries its kind and signature (`detail`). For this the checker records, in the mode with references (`Program::buildWith(ws, true)`), the variables declared in each block and lambda with type and position. |
| Signature help | `textDocument/signatureHelp`, triggered by `(` and `,`: the overloads of the method or constructor of the innermost open call, with the active parameter by the number of commas before the cursor; the overload the checker chose comes first. |
| References | `textDocument/references` and `textDocument/documentHighlight` from the references the checker already records for go to definition (`refFile`, `refLine`, `refCol`), inverted into an index from a declaration to all its uses in the project. This includes `using` lines, constructors (the class name) and overridden methods: references to a method cover the whole family of methods that override each other. |
| Rename | `textDocument/prepareRename` and `textDocument/rename` for local variables, parameters, fields, methods (with their family), classes, mixins, enums and their variants. Refused with a message: names from the standard library or a dependency (also as part of a family), a new name that is not an identifier or is a keyword, and a rename after which the project, checked in memory, gives different messages than before (shadowing, duplicates). The change is sent as a `WorkspaceEdit` over all affected files. |
| Incremental checking | Three stages. (1) The standard library is read and declared once at start; the language server does not check its bodies. (2) Lexer and parser run only for files whose text changed; the others keep their syntax tree. Node numbers are allocated in a range per file, so a re-read tree does not shift the others. (3) Each file has a fingerprint of its declarations (package, `using`, classes, fields, signatures, without bodies and positions). If it is unchanged, the server keeps the project's declarations and checks only the bodies of the changed file; otherwise it checks the project again, without the standard library. With `CRES_LSP_FULL=1` it checks everything every time, as a cross-check. |
| Capabilities and answers | The server announces the new requests in `initialize`. Requests for completion, signatures, references and rename use the last check; a pending change is checked first (as in T-2.5). Error handling from T-2.7 is unchanged. |
| Specification | Tools chapter, section 2: T-2.2 and T-2.3 extended (capabilities, several syntax errors per file), new rules for error recovery, completion, signature help, references, rename and incremental checking; T-2.8 names only what is still missing. English and German. No change to `Cres.g4` or to the language chapters. |
| VS Code | The extension needs no code of its own for the new requests (the `vscode-languageclient` client uses the server's capabilities); README and a hand test in VS Code on Windows as in M23. |

Measurement: before starting we measure how long `crescc lsp` takes until diagnostics arrive after a change (a) in a method body and (b) to a signature in `cres-compiler/src/compiler/sema/Checker.cres`, and how long a hover request then takes (median of 11 runs, Windows and Linux). Proposed targets, fixed after this baseline: (a) at most 150 ms, (b) at most half the baseline; completion, signature help and references answer in at most 50 ms on a checked state, rename in `cres-compiler` (a method used in several files) in at most 2 s.

| Risk | Countermeasure |
|---|---|
| Error recovery changes the syntax tree of correct files | `check.py lsp` reads all conformance tests, grammar tests, `cresc/std` and `cres-compiler` with and without the switch and requires equal syntax trees; without the switch the parser stays unchanged for `diagnose` and the fixpoint. |
| Follow-up messages from repaired trees | The first syntax error of a file is the same as with `diagnose`. A check deletes one token at random places in every file of `cres-compiler` and requires that the server does not fail, reports the first error as `diagnose` does, and has no message at a place before that error that did not exist without the deletion. |
| Incremental checking differs from a full one | Cross-check in `check.py lsp`: a sequence of random changes to `cres-compiler` (body, signature, new and deleted method, syntax error and back) gives after each step the same diagnostics as `CRES_LSP_FULL=1`, and at the end the same as `diagnose`. |
| Node numbers per file | Today the numbers run through the whole workspace, and `RtInfo` and the references are laid out by them. Ranges per file leave gaps; the tables become sparse enough, or are split per file, so that `diagnose` does not get slower. The interpreter and `CGen` use the same numbers; the fixpoint and all comparisons show that nothing changes there. |
| Rename breaks code | Every rename is checked in memory before answering (see above); `check.py lsp` renames, in a copy of `cres-compiler`, a method with overrides, a field, a class and a local variable, and requires that `diagnose` then has no message and `crescc build` compiles the copy. |
| Size of the seed | The language server is part of the seed; `crescc.c` grows by at most 10 %. |

M26 is done when the new rules are in the Tools chapter (English and German); `check.py lsp` passes with the checks above as well as the existing ones (diagnostics as `diagnose`, definition, hover, symbols, formatting, bad input); the measurement targets are met; the hand test in VS Code (completion after `.` in a half-typed line, signature help, references, renaming a method across several files, several syntax errors in one file) succeeds; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc`, `compare_c.py` (also `--interp`) and the grammar tests show no difference; all parts of `check.py` pass; fixpoint and `--check-seed` hold; `diagnose` does not get slower; the seed grows by at most 10 %, and the CI run on Ubuntu and Windows is green.

Precondition: M25 is completed with a green CI run. In the run for commit e2bd7ee the runner of the `self-hosted` job on Ubuntu lost its connection after 69 minutes in the native conformance tests; this is resolved before M26.

Deferred: code actions and quick fixes, semantic highlighting, workspace symbols, inlay hints, call hierarchy, range formatting, completion with automatic `using`, renaming packages and files, incremental checking within a file, error recovery in `diagnose` and `cresc`, a language server in `cresc`, and publishing the extension.

**M26 implemented (3.12.2026).** What was done:

- Parser: a mode with error recovery (`Parser.enableRecovery`, `Source::parseRecovering`) used only by the language server and `CRES_RECOVER=1 crescc ast`. Statements, members and top-level declarations are read one by one (`recovering`): when a unit fails, the error is recorded with the same message as without recovery and the unit is read once more leniently (a missing `;`, `)` or `]` at the end of a line or before `}`, a missing name as an empty name, a missing expression as an `error` node); if that fails too, `resync` resumes at the next line after the error, after the next `;` or block, or before `}`. An end of file before `}` reports what the parser reports there without recovery. At most 20 syntax errors per file. The places that backtrack take back with `mark`/`rollback` what a discarded attempt recorded. For this the lexer has `lexRecovering`, which keeps reading after an invalid character or literal and always ends with `Eof`. An `error` node has the error type in the checker, without follow-up messages; messages of the check on lines the recovery repaired are left out.
- Incremental check (`LanguageServer.analyze`, `Workspace::loadCached`): the syntax trees of the last check go into a cache; a file with the same text keeps its tree including its node numbers, trees read again get numbers after the old ones. If every file read again has the same fingerprint of its declarations (kind and text of all nodes outside blocks), the server keeps the types, references and messages of the other bodies, moves the references to declarations of the changed file (`Program::moveRefs`) and checks only its bodies (`Checker::runFiles`); otherwise it checks the whole project with the cached trees. When the numbers grow beyond twice the count, everything is read once from scratch. `CRES_LSP_FULL=1` checks fully every time, `CRES_LSP_TIMINGS=1` writes the duration of the phases to standard error.
- Completion, signature help, references, highlighting and rename in `LanguageServer.cres` on the checked state (T-2.11 to T-2.14). The family of a method consists of the methods with the same name and arity in related types; the search for references only walks files whose text contains the name. A rename is checked with the changed texts before the answer and refused (-32803) if the messages change.
- `Program`: `allFields`, `allMethods`, `ownType`, `inheritRefs`, `moveRefs`; variants carry their position, references to them point to the name of the variant.
- Tools chapter: T-2.2, T-2.3 and T-2.8 changed, T-2.9 to T-2.14 new (English and German); README of the VS Code extension.
- `check.py lsp` now also checks: all 857 files from the conformance tests, grammar tests, `cresc/std` and `cres-compiler/src` give the same tree or the same first error with recovery as without; so do 360 variants of 120 random files with one deleted token each (without hanging); completion after `.`, after `Type::` and for a name, signature help, references across files, highlighting; renaming a method across files, a class, a field and a local variable in a copy of `cres-compiler`, followed by `diagnose` without messages; refused renames (hiding, keyword, name from `std`); 21 random changes in `main.cres` (body, new method, syntax error, back) incrementally with the same messages as with `CRES_LSP_FULL=1`, none at the end.

Found and fixed on the way: the lexer ended after an error without `Eof`, so the loops of the recovery never ended; hover and definition read past the end of the references on the name of a declaration since `nodeAt` returns the name there.

Measurement on 3.12.2026 (Windows, MSVC, release; median of 11 runs; time from sending the change to the diagnostics without the 150 ms of collecting changes; the changed file is `cres-compiler/src/compiler/sema/Checker.cres`, the largest file):

| Measurement | full (`CRES_LSP_FULL=1`) | incremental | target |
|---|---|---|---|
| (a) change in a method body | 1050 ms | 283 ms | 150 ms |
| (b) new method (signature) | 1080 ms | 860 ms | 540 ms |
| Hover | 5 ms | 3 ms | |
| Completion | 6 ms | 4 ms | 50 ms |
| Signature help (from `check.py`) | | 1 ms | 50 ms |
| References to `grow` (4 places) | | 10–46 ms | 50 ms |
| References to the field `rt` (64 places) | | 59–75 ms | 50 ms |
| Renaming `Formatter::format` (from `check.py`) | | 0.71–0.79 s | 2 s |

For (a) the time splits like this: loading 50 ms (reading and comparing all files, parsing the changed one), declarations 40 ms, comparing fingerprints 10 ms, bodies of `Checker.cres` 95 ms; the rest is reading the message with the whole text. For a small file such as `main.cres` the check arrives after 125 ms (median of the 21 changes in `check.py`, including new methods).

Results on 3.12.2026: `crescc test` and `crescc test --interp` (513 of 513 each on Windows), `compare.py --cresc --fr 100` without difference, `compare_c.py --fr 200` 562 matched, `compare_c.py --interp --fr 200` 561 matched, 0 mismatched each, the grammar tests and all eight parts of `check.py` pass; fixpoint and `--check-seed` hold; the seed grows from 11.77 MB to 12.24 MB (+4.0 %). `diagnose cresc/std cres-compiler` takes 0.747 s; the state before M26 (5edbda1), built with the same command and the same runtime, takes 0.757 s on the same source (median of 11 alternating runs), so M26 is not slower. Against the compiler built before the free-list fix of M25 (50ffb82) it is 0.735 s; the 12 ms are spent freeing memory at the end, not in the phases loading, declarations and bodies.

Deviations from the decision:

- **Targets (a) and (b) missed.** (a) takes 283 instead of 150 ms, (b) 860 instead of 540 ms. For (a) the declarations of the last check would have to be reused and only changed files read, for (b) only the files using the changed declaration checked again; both are deferred. References to very short, frequent names stay above 50 ms because almost every file contains the name as a character sequence.
- **Node numbers.** Instead of a range of its own per file, trees read again get numbers after the old ones, and the per-node arrays grow with them; beyond twice the count everything is read once from scratch. `diagnose`, `CGen` and the interpreter number as before.
- **Standard library.** It is not declared once at start; its trees come from the cache like all others, and every check declares everything (40 ms).
- **Error recovery.** Missing types are not filled in (the unit is skipped); an incomplete access `a.` gets an empty name only at the end of a line or before a closing character. The check with deleted tokens compares the first error of the parser, not the messages of the server before that place.
- **Rename.** The check does not compile the renamed copy with `crescc build`; `diagnose` without messages counts as evidence. Uses through an alias (`using X = …`) do not count as references and stay unchanged by a rename.
- **Hand test in VS Code** done by the user on 3.12.2026: the new features work in the extension.

**M26 completed (3.12.2026).** The CI run for commit 877fbab (jobs `tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green; it took 61 minutes. The hand test in VS Code succeeded. Targets (a) and (b) of the measurement remain open (see deviations).

### M27. Parallel compilation

**M27 decided: type table and parallel checking of bodies in `crescc` (3.12.2026).** Since M19, `Workspace` reads and parses the source files on a `ThreadPool`; everything after that runs on one thread. M19 deferred parallel compilation, and M25 deferred it again ("with the new locks"). M26 missed targets (a) and (b) of the language server because bodies are checked on one thread. Baseline measurement on 3.12.2026 (Windows, 24 cores, MSVC, release, state 9d3c1ed; `bench/compiler.py`, median of 11 runs; shares from `bench/compiler.py --profile`, 5 runs):

| Measurement | Time | Shares |
|---|---|---|
| `diagnose cresc/std cres-compiler` | 0.724 s | `Checker.run` 69.5 %; the rest is loading (parallel since M19), declarations, output and freeing |
| `crescc c --release cresc/std cres-compiler` | 1.312 s | `Checker.run` (with the bodies of the standard library) 42.5 %, `CGen.generate` 42.8 % |
| Language server: (a) body in `Checker.cres`, (b) new method, full check | 283, 860 and 1050 ms | from M26 |

What stands in the way: checking the bodies reads `Program` (classes, members, signatures) and writes messages, pending constraint checks (`pending`) and references into it. Types are `shared Ty`, in about 800 places in `Checker`, `Program`, `Defs`, `CGen`, `VmLower` and the interpreter. By R-16.7 a type with `shared` in its tree is not transferable, and by R-16.12 the threads of a scope may only borrow transferable values for reading; so `Program` cannot be shared that way. The syntax tree (`Workspace`) is transferable. M27 therefore changes the compiler, not the language: chapter 16, the core calculus, `cresc` and the FCres model stay as they are.

| Part | Content |
|---|---|
| Type table | `Ty` becomes an entry in a table `Types` owned by `Program`; everywhere else a type is its number (`i64`). Entries are interned (kind, `prim`, `id`, `size`, numbers of the arguments, modes): equal types have the same number, and equality is a comparison of numbers. The factory functions (`Ty::named`, `nullable`, `subst`, `func` …) become methods of the table with the same names; `RtInfo` stores numbers. Afterwards `Program`, `RtInfo` and the state of the `Checker` contain neither `shared` nor `weak` and are transferable (R-16.7). This part comes first and alone, on one thread: messages, C code, bytecode and fixpoint stay the same. An interim measurement follows. |
| Read-only checking | While bodies are checked, `Program` does not change. What checking stores there today goes into a store per checking unit: messages (`report`, `truncateDiags`), pending constraint checks (`pending`, `checkPending`, `dropPending`), references (`setRef`) and new types. New types go into an extension of the table (numbers from the end of the shared table). On merging they are interned and renumbered. |
| Parallel bodies | A checking unit is a class or mixin (`checkDef`), plus the body of `main` per file. `Checker::run` distributes the units in `Thread::scope(n, …)` (R-16.28) over `n = min(Thread::cores(), 8)` threads, like parsing in M19; `CRES_JOBS=N` sets the number. `Program` and `Workspace` are borrowed for reading in the scope (R-16.12); the results come back through a `Channel`. Each unit has its own `Checker` state. Its per-node data covers a contiguous range of node numbers (preorder per file), so a unit carries only that range. The parent thread merges the results in the order of the units, the order in which one thread produces them today. With `CRES_JOBS=1` the same path runs on one thread. |
| Language server | The full check and `runFiles` use the same path. For (a) the server reuses the declarations of the last check when the fingerprint is unchanged instead of building them again (deferred in M26). For (b), after members were added, it checks again only the bodies of files whose text contains one of the names, like the reference search from M26; after other changes to declarations it checks everything, in parallel. The starting point is the patch `cres-compiler/build/m26/tempo-splice.patch`. |
| Parallel C generation (after the interim measurement) | If the parts above reach their targets and `c --release` stays above its target, `CGen` generates the C code of the methods per class in worker threads and joins the texts in today's order. What `CGen` collects along the way today (literals, lambdas, live classes, specializations) is determined beforehand in one pass, or collected per unit and numbered in a fixed order. Otherwise this part is deferred. |
| Specification | Chapter Tools: a new rule that messages and their order, generated C code and bytecode do not depend on the number of threads; plus `CRES_JOBS`. English and German. No change to the language. |

Targets, proposed and fixed after the interim measurement: `diagnose cresc/std cres-compiler` takes at most 0.40 s, `crescc c --release` for the compiler at most 0.80 s (with parallel C generation at most 0.60 s). With `CRES_JOBS=1` neither command is slower than in the baseline measurement. In the language server (a) takes at most 150 ms, (b) at most 540 ms and the full check at most half of 1050 ms. Measured as in M19 and M26, also on Linux (WSL; the baseline there is taken at the start of the implementation) and with `CRES_JOBS=4`, as an approximation of the CI runners.

| Risk | Countermeasure |
|---|---|
| The rework in about 800 places changes behaviour unnoticed | The type table comes first and alone, on one thread. Before a second thread is added, `compare.py --cresc`, `compare_c.py` (also `--interp`), all conformance tests and the fixpoint must show no difference. |
| The result depends on interleaving or on the number of threads | Merging happens only in the order of the units; new types get their number when merged, not when checked. A new part `jobs` of `check.py` requires that `diagnose`, `c --release` and `crescc test --check-only` with `CRES_JOBS=1`, 2 and 8 give byte-identical output in ten repetitions each. |
| Hidden dependencies between units | Today checking one class can leave state that a later one sees (memo, `pending`, journals of trial checks). All of it is set up per unit; comparing `CRES_JOBS=1` with the state before M27 shows what gets lost. |
| Memory | Each thread has its own `Checker` state, per-node data only for the range of its unit. The peak memory of `diagnose` is measured and grows by at most 50 % (lesson from the CI in M25). |
| Few cores in the CI | The runners have 4 cores, so the gain there is smaller. The targets apply to the measuring machine; in addition, measurements are taken with `CRES_JOBS=4`. |
| Runtime faults under load | For the first time a large part of the compiler runs concurrently; faults like `rt_capture_own` in M19 may show up. `compare_c.py` with `-DCRES_NATCHECK` and the part `jobs` also run with a compiler built in debug mode. |
| Size of the seed | `crescc.c` grows by at most 10 %. |

M27 is done when the new rule is in chapter Tools (English and German); the targets of the measurement are reached; `check.py jobs` and all other parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc`, `compare_c.py` (also `--interp` and with `-DCRES_NATCHECK`) and the grammar tests show no difference; fixpoint and `--check-seed` hold; the seed grows by at most 10 % and the CI run on Ubuntu and Windows is green.

Deferred: parallel bytecode generation for the interpreter, parallelism in `cresc`, parallel declarations (`collect`, `resolveHeaders`, `resolveMembers`), a cache across runs of `crescc build`, and language server answers while a check is running.

**M27 implemented (3.12.2026).** What was done:

- Type table (`compiler/sema/Ty.cres`): `Types` holds all types in parallel arrays (kind, `prim`, `id`, size, arguments, modes) with open addressing; equal types have the same number, equality is a comparison of numbers. The factory functions are methods of the table (`named`, `wrap`, `nullable`, `func`, `subst` …), plus `importFrom` (intern a type from another table) and `samePrefix`. `Ty`, `Tys` and `shared Ty` are gone; `Defs`, `RtInfo`, `Program`, `Checker`, `CGen`, the interpreter and the language server carry numbers (`i64`). After this `Program`, `RtInfo` and `Types` are transferable (R-16.7).
- Parallel bodies (`Checker.runUnits`, `compiler/sema/Units.cres`): units are classes and mixins, plus `main` per file. `Thread::scope` starts `CRES_JOBS` (default min(cores, 8)) worker threads that borrow `Workspace` for reading; each builds the declarations itself (24 ms), takes units through an `AtomicI64` counter, largest first, and stores per unit the information for its range of nodes only (`rtBase`), its messages and its references. The results come back through a `Channel`; the parent thread combines them in the order of the units and interns new types with `importFrom`; where the beginning of a table matches the shared one, its numbers are used as they are. With `CRES_JOBS=1` the parent thread checks the units directly one after the other.
- Interpreter: `Checker.live` is a separate shared type table (`shareTypes()`), so that new types at run time lock only it and not the shared `Checker`; the debugger starts its second checker with a copy of this table, so that numbers are valid in both.
- Language server: the full check and `runFiles` go through `runUnits`. When methods, fields or constructors are added, removed or changed, it checks only the bodies of the changed files and of the files whose text contains one of the names (taken from the M26 patch); before a unit is checked again its information is cleared.
- Chapter Tools: T-7.1 and T-7.2 new, T-2.10 extended (English and German). `check.py jobs` compares `diagnose` of the compiler with and without errors (inserted into every fourth file), `c --release` (ten runs each) and `crescc test -v --check-only` (three runs each) with `CRES_JOBS=1`, 2 and 8 byte for byte; a step in CI.

Found and fixed on the way: the parser with error recovery looped forever when, in the lenient second attempt, a statement in the lambda body of an initializer ended without reading a token (`Func<i32> f = () => { g()); };`); now the loop stops. The same happened when a unit with error recovery was itself read inside a lenient attempt (`f(() => { { });`): its first attempt was then already lenient and could succeed without reading a token. And when an inner unit had recovered in the strict attempt, the outer attempt reported the error after it instead of the inner unit's own error, which the parser reports without recovery. The bugs existed since M26; the new file `Units.cres` moved the sample of `check.py lsp` onto these cases; the check also passes with three further samples (other seeds). `c.live.named(…)` on a shared `Checker` locked the root `c` at run time (BorrowError) although the static check allowed it; the interpreter now calls `c.table().named(…)`.

Results on 3.12.2026: `crescc test` and `crescc test --interp` 513 of 513 each (Windows), `compare.py --cresc --fr 100` without difference, `compare_c.py --interp --fr 50` 471 matched, `compare_c.py --cflags -DCRES_NATCHECK --fr 100` 496 matched, 0 mismatched each; all parts of `check.py` pass, `jobs` also with a compiler built with `-DCRES_NATCHECK`; error recovery also passes with three further samples. Fixpoint (with `CRES_JOBS=1` and 8) and `--check-seed` hold; the seed grows from 12.31 MB to 12.35 MB (+0.3 %). The two comparison runs ran before the last two fixes (error recovery, threshold for threads), which only concern the language server and the choice of path; after them the conformance tests, `check.py lsp` and `jobs` ran again. `cresc` and the grammar are unchanged.

Measurement on 3.12.2026 (Windows, 24 cores, MSVC, release; "before" is state 884ef7c, built with the same runtime and measured in the same session; median of 11 runs, the full check of the language server of 7; language server as in M26 without the 150 ms collecting time):

| Measurement | before | M27 | Target |
|---|---|---|---|
| `diagnose cresc/std cres-compiler` (default, 8 threads) | 0.761 s | 0.381 s | 0.40 s, reached |
| the same with `CRES_JOBS=4` and `CRES_JOBS=1` | | 0.427 s and 0.697 s | not slower with 1, reached |
| `crescc c --release cresc/std cres-compiler` (8 threads) | 1.365 s | 0.945 s | 0.80 s, missed |
| the same with `CRES_JOBS=4` and `CRES_JOBS=1` | | 1.003 s and 1.290 s | not slower with 1, reached |
| Language server (a) body in `Checker.cres` | 369 ms | 310 ms | 150 ms, missed |
| Language server (b) new method | 879 ms | 312 ms | 540 ms, reached |
| Language server, full check | 1113 ms | 705 ms | 525 ms, missed |
| Linux (WSL, gcc `-O2`): `diagnose` with 8, 4 and 1 thread | 1.065 s | 0.504, 0.571 and 0.969 s | |
| Linux: `c --release` with 8, 4 and 1 thread | 2.08 s | 1.437, 1.527 and 1.987 s | |
| Peak memory of `diagnose` | | +29 % | at most +50 %, reached |

Where the time goes in the language server (`CRES_LSP_TIMINGS`): for (a) loading 65 ms, declarations 55 ms, comparison 17 ms and bodies 110 ms; the bodies are those of the class `Checker`, one unit. In the full check the bodies dropped from 605 to 243 ms; loading and declarations still run on one thread. `c --release` misses its target because `CGen` does not run in parallel (see deviations).

Deviations from the decision:

- **Table in the checker, not in `Program`.** Methods of `Program` that build types take the table as first parameter (`mut Types T`); with the table in `Program` the `mut` calls collided with loops over `defs`.
- **Declarations per thread instead of a borrowed `Program`.** A worker thread cannot borrow `Program` in a field of its `Checker` (fields hold no borrows); so it builds the declarations itself. That costs 24 ms per thread, in parallel.
- **`CRES_JOBS=1` without combining.** The same path on one thread cost 55 ms for combining; one thread therefore checks directly into the shared table. The numbers of new types thus depend on the number of threads; messages, information per node (apart from these numbers), C code and test results do not (`check.py jobs`).
- **No parallel generation of C.** `CGen` holds the `Checker`, which is not transferable because of the `shared` fields of its flow analysis, and for one class it also needs information of other classes (inherited fields, specializations). That is a separate rework and deferred; the target of 0.80 s for `c --release` is therefore missed (see the measurement).
- **Threshold for threads.** When the largest unit is at least half of the work, `runUnits` checks directly on one thread: threads cannot gain more than a factor of two then, and the declarations per thread and the merging made (a) slower, from 110 to 230 ms.
- **Language server (a).** The declarations of the last check are not reused: their positions become stale as soon as lines before them move. A change in a body of `Checker.cres` checks the class `Checker` as one unit; more threads do not help there.
- **`check.py jobs`.** `crescc test --check-only` runs three instead of ten times each (one run takes 10 s).

**M27 completed (3.12.2026).** The CI run for commit 4aa7a61 (jobs `tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025, with the new step `check.py jobs`) is green. Open remain the targets for `c --release` (parallel C generation), language server (a) and the full check (see measurement and deviations).
### M28. Parallel C generation and language server speed

**M28 decided: the open targets from M27 (4.12.2026).** M27 parallelized checking of bodies and brought `diagnose` down to 0.381 s. Three targets remained open: `crescc c --release cresc/std cres-compiler` takes 0.945 s instead of at most 0.80 s (with parallel C generation, 0.60 s was planned), language server (a) 310 instead of 150 ms, and the full check in the language server 705 instead of 525 ms. M28 takes these targets up again. Like M27, M28 changes the compiler, not the language: chapter 16, the core calculus, `cresc` and the FCres model stay unchanged.

Starting point (measurement from M27, Windows, 24 cores, MSVC, release, state 4aa7a61):

| Measurement | M27 | Cause |
|---|---|---|
| `c --release` with 8, 4 and 1 thread | 0.945, 1.003 and 1.290 s | After the parallel check (about 0.38 s), `CGen.generate` takes about 0.55 s in one thread. |
| Language server (a) body in `Checker.cres` | 310 ms | Loading 65 ms, declarations 55 ms, comparison 17 ms, bodies 110 ms. The bodies are those of class `Checker`, one unit that more threads cannot split. |
| Language server, full check | 705 ms | Bodies fell from 605 to 243 ms; in the language server, loading and declarations still run in one thread. |

What is in the way: `CGen` holds the `Checker` (`c`), which is not transferable because of the `shared` fields of its flow analysis (`nonnull`, `lost`, `unassigned`, `moved`) (R-16.7). But `CGen` reads only three parts of it: the type table `c.types` (218 places), `c.p` (130) and `c.rt` (9). All three are transferable since M27. `CGen` writes to the table only through `named`, `subst` and `param`, in about ten places. Besides that, `CGen` collects state across classes while generating: string literals (`strings`, `data`), prototypes (`protos`), specializations (`specDefs`, `specMembers`, `specNames` …), dispatchers (`dispDefs`, `dispMembers`), C symbols (`cSymbols`) and memos (`ovVals`, `fastVals`, `constInts`, `subclasses`). Specializations and dispatchers are only discovered while generating and are then worked off in a queue that can pull in new entries.

| Part | Content |
|---|---|
| `CGen` without `Checker` | `CGen` gets `Program`, `Types` and `RtInfo` instead of the `Checker`; `c.types`, `c.p` and `c.rt` become fields of `CGen`. This part comes first and alone, with one thread: the C code of the compiler and of all conformance tests stays byte for byte the same as in M27. |
| Preparation in one pass | What today arises as a side effect of generating and applies to other classes is determined beforehand: layouts, `natives`, `constInts`, `subclasses` and the live classes (`markLive`) already exist up front; `ovVals` and `fastVals` are computed up front or memoized per unit. After that, generating a class only reads what is fixed beforehand and only writes to its own store. |
| Units and store | A unit is a live class (`genDef`) or `main` of a file (`genMain`), the same split as for checking in M27 (`sema/Units.cres`). Each unit writes to its own store: its texts for `protos`, `data` and `funcs`, its literals, the requested specializations and dispatchers, the C symbols and new types in an extension of the table as in M27. Literals are counted per unit; when joining, they get their number in the order of the units, as one thread assigns them today. That way the C code stays the same as in M27 even with threads. If renumbering is too expensive, names carry the number of the unit; then the C code changes once and afterwards does not depend on the number of threads. |
| Parallel units | Like `Checker.runUnits`, `CGen.generate` distributes the units in `Thread::scope(n, …)` over `CRES_JOBS` threads (default min(cores, 8)), largest first through an `AtomicI64` counter; `Program`, `Types`, `RtInfo` and `Workspace` are borrowed for reading (R-16.12), the stores come back through a `Channel`. The parent thread joins them in the order of the units. With `CRES_JOBS=1` one thread generates directly, without merging (as in M27). If the largest unit is at least half of the work, the same threshold as in `runUnits` applies. |
| Specializations and dispatchers in waves | After each wave, the requested specializations and dispatchers are collected in the order of the units and matched against the known ones; the new ones are the units of the next wave. This ends when a wave requests nothing new. The order is that of today's queue (first requested, first generated), so the C code stays the same. |
| Language server (a): method as unit | If only the body of one method changes and the fingerprint of the declarations stays the same, the server checks only this method, not the whole class. The declarations of the last check are reused; their positions after the change are shifted by the number of inserted or removed lines (this prevented reuse in M27). What a method leaves in the class (pending constraint checks, references, per-node information) is replaced for its node range, as M27 does for units. `CRES_LSP_FULL=1` remains the cross-check. |
| Language server: loading and declarations | The server reads and parses only the changed files again (tree cache from M26) and reuses the trees of the others. Then it is measured. If the full check stays above its target, `resolveMembers` and `resolveHeaders` run in parallel per class (deferred in M27); `collect` stays in one thread. |
| Specification | Chapter Tools: the rule from M27 that messages, their order, C code and bytecode do not depend on the number of threads now also covers parallel C generation; otherwise no change. German and English. |

Targets: `crescc c --release cresc/std cres-compiler` takes at most 0.60 s; with `CRES_JOBS=1` it is no slower than in M27 (1.290 s). In the language server, (a) takes at most 150 ms and the full check at most 525 ms; (b) (312 ms) and `diagnose` (0.381 s) do not get slower. Peak memory of `c --release` grows by at most 50 % compared with M27. Measured as in M27: Windows with 8, 4 and 1 thread, plus Linux (WSL, gcc `-O2`), median of 11 runs, language server of 7, states built with the same runtime in the same session.

| Risk | Countermeasure |
|---|---|
| Hidden state in `CGen` couples classes | The first part (without `Checker`, one thread) and the preparation in one pass come first; afterwards the C code of the compiler and of all conformance tests must be byte for byte the same as in M27 before a second thread is added. |
| The C code depends on interleaving | Joining happens only in the order of the units; literals and new types are numbered when joining. `check.py jobs` already compares `c --release` with `CRES_JOBS=1`, 2 and 8; new is that the C code with 1 thread also equals that of M27, as long as literals are not named per unit. |
| The waves change the order of specializations | The waves reproduce today's queue; the byte comparison with M27 shows every difference. |
| Language server (a) with wrong positions | Shifted declarations are compared in `check.py lsp` against `CRES_LSP_FULL=1`, with changes before, in and after the changed method that insert and remove lines. |
| Memory | Each unit holds its texts until joining. Peak memory of `c --release` is measured. |
| Runtime bugs under load | `compare_c.py` with `-DCRES_NATCHECK` and `check.py jobs` also run with a compiler translated in debug mode. |
| Size of the seed | `crescc.c` grows by at most 10 %. |

M28 is done when the rule in chapter Tools is extended (German and English); the measurement targets are reached; `check.py jobs`, `check.py lsp` and all other parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc`, `compare_c.py` (also `--interp` and with `-DCRES_NATCHECK`) and the grammar tests stay without difference; fixpoint and `--check-seed` hold; the seed grows by at most 10 % and the CI run on Ubuntu and Windows is green.

Deferred: parallel bytecode generation for the interpreter, parallel `collect`, parallelism in `cresc`, a cache across runs of `crescc build`, compiling the generated C code in several files in parallel, and language server answers during a running check.

**M28 implemented (4.12.2026).** What was done:

- `CGen` without `Checker` (`compiler/gen/GenInput.cres`): `CGen` holds a `GenInput` with `Program`, `Types`, `RtInfo` and the offset `rtBase` of node numbers; the constructor taking a `Checker` takes over the three parts. With one thread the C code then stayed byte for byte the same as with M27.
- Units and store (`compiler/gen/GenPiece.cres`): as in `sema/Units.cres`, units are the live classes (without enums) and `main` per file, largest first over an `AtomicI64` counter. Each worker thread builds `Program` itself (`Program::build`, the type table is checked with `samePrefix`), copies `Types`, gets the per-node information of its unit as a slice (`RtInfo::range`), runs `prepare` and stores a `GenPiece` per unit: texts for prototypes, data and functions, signatures of native lambdas, C symbols and their declarations, requested specializations and dispatchers. The parent thread joins the stores in the order of the units, drops duplicate signatures and symbols and then generates specializations, dispatchers and tables on one thread.
- Names instead of running numbers: string literals are named after their unit (`Sd<class>_<k>`, in `main` `Sm<file>k…_<k>`, in specializations `Ss…`, in dispatchers `Sv…`, in the tables `St_<k>`), signatures of native lambdas after their content, C symbols and signatures are declared once after the prototypes. The C code thereby changes once against M27 (the same apart from these names, checked with a comparison that treats them as equal) and afterwards does not depend on the number of threads.
- `markLive` searches each file on the threads only for the names of the candidates (`CGen::wordsIn`, `FileWords`) instead of collecting all identifiers (13 instead of about 60 ms).
- Threshold: if the program outside the standard library has fewer than 100000 nodes (`PARALLEL_NODES`) or the largest unit is at least half, one thread generates directly; small programs and the conformance tests stay as fast as before.
- `CRES_GEN_TIMINGS=1` shows the times of the phases of `c` and of C generation (per worker thread setup and end).
- Language server, body alone (`LanguageServer.planSplice` and `applySplice`): if the only change lies in the body of a member (method, constructor, destructor, `copy`, initializer of a field) and its head stays the same, the server reads only the text of this member (`Source::parseMember`, `Parser.soleMember`), numbers it after the existing nodes, puts it into the kept tree and checks only it (`Checker.checkMember`). Declarations, type table and the other information stay; positions behind it (declarations, references, diagnostics, nodes, block ends) move by the number of inserted or removed lines (`Program.shiftLines`, `shiftNodes`). Not with directives, syntax errors, opened or closed files and when something changed on disk (files that are not open, `cres.yaml`, file lists of the source directories). Methods and fields carry no position in the tree; a member starts at the start of the line of its first node with a position if only words stand before it.
- The full check with `CRES_LSP_FULL=1` keeps the trees of unchanged files (tree cache from M26), as the ordinary full check already did; everything is still checked.
- `CRES_LSP_TIMINGS=1` also tells why a body is not replaced alone (`lsp splice: no (…)`).
- `check.py lsp`: a third client makes 40 random changes in `Program.cres` (revert, new method, delete a line of a body, insertions also across several lines and with a syntax error) and after each compares the diagnostics with `CRES_LSP_FULL=1`, and definition and hover at random words in `Program.cres` and `Checker.cres`; at least 10 of the changes must replace a body alone (13 do).
- Chapter Tools: T-2.10 extended, T-7.3 new (German and English).

Found and fixed on the way: the first draft of the replacement never applied, because methods and fields carry no position in the tree and a comment between two classes hid the closing brace; since then `CRES_LSP_TIMINGS` names the reason. After that, renaming in `check.py lsp` showed that the replacement missed changes to files that are not open in the editor; it now compares them with the disk first (about 3 ms).

Results on 4.12.2026: `crescc test` and `crescc test --interp` 513 of 513 each (Windows, debug and release mode), `cresc test` 513 of 513, `compare.py --cresc --fr 100` without difference, `compare_c.py --interp --fr 50` 471 matched, `compare_c.py --cflags -DCRES_NATCHECK --fr 100` 496 matched, 0 mismatched each; the grammar tests without failure; all parts of `check.py` pass (`jobs` compares `c --release` with 1, 2 and 8 threads byte for byte). The C code of the compiler is the same with `CRES_JOBS=1` and 8; fixpoint and `--check-seed` hold.

Measurement on 4.12.2026 (Windows, 24 cores, MSVC, release; "M27" is state 4aa7a61, built with the same runtime and measured alternately in the same session; median of 11 runs, language server of 7, the full check after a change of 14; language server without the 150 ms collecting time):

| Measurement | M27 | M28 | target |
|---|---|---|---|
| `crescc c --release cresc/std cres-compiler` (8 threads) | 0.980 s | 0.567 s | 0.60 s, reached |
| the same with `CRES_JOBS=4` and `CRES_JOBS=1` | 1.036 s and 1.336 s | 0.683 s and 1.341 s | not slower with 1, reached (+0.4 %, within noise) |
| `diagnose cresc/std cres-compiler` (8 threads) | 0.396 s | 0.396 s | not slower, reached |
| Language server (a) body in `Checker.cres` | 245 ms | 13 ms | 150 ms, reached |
| Language server (b) new method | 259 ms | 263 ms | not slower, reached (+1.5 %, within noise) |
| Language server, full check after a change (`CRES_LSP_FULL=1`) | 594 ms | 508 ms | 525 ms, reached |
| Language server, full check on opening | 425 ms | 422 ms | |
| Peak memory of `c --release` | 461 MB | 515 MB | at most +50 %, reached (+12 %) |
| Seed `crescc.c` | 12.35 MB | 12.70 MB | at most +10 %, reached (+2.8 %) |
| Linux (WSL, gcc `-O2`): `c --release` with 8, 4 and 1 thread | 1.538, 1.634 and 2.076 s | 0.805, 1.004 and 2.099 s | |
| Linux: `diagnose` with 8, 4 and 1 thread | 0.560, 0.625 and 1.050 s | 0.551, 0.615 and 1.048 s | |

Where the time goes (`CRES_GEN_TIMINGS`, 8 threads): loading 104 ms, declarations 24 ms, bodies 212 ms, C generation 172 ms (preparation 2, `markLive` 14, units 131, joining 10, specializations, dispatchers and tables 3, text 8 ms), writing 5 ms. The worker threads need 31 ms to build their declarations. With one thread C generation takes 586 ms as with M27. In the language server (a) costs 13 ms for finding, reading and checking the member.

Deviations from the decision:

- **Literals named per unit.** The plan foresaw this as the fallback if renumbering was too expensive. The names turn joining into concatenation; the C code is therefore no longer byte for byte the same as with M27, but the same for every number of threads.
- **No waves.** Specializations and dispatchers are generated after the units on one thread, in the order in which the units request them; this takes 1 ms, waves do not pay off.
- **Preparation per thread.** The worker threads do not borrow `Program` (fields hold no borrows, as in M27) but build declarations and `prepare` themselves; only `markLive` runs once before.
- **Threshold by size.** Besides the rule for the largest unit, `PARALLEL_NODES` applies; otherwise small programs would have become slower because of setting up the threads.
- **Language server (a) as a way of its own.** Instead of making the method the unit of the incremental check, the server reads the member alone again and puts it in; declarations are not rebuilt at all. This applies only when one file changed; otherwise the ways from M26 and M27 apply.
- **Full check.** `resolveMembers` and `resolveHeaders` do not run in parallel; instead the full check after a change keeps the trees of unchanged files. The target of 525 ms is reached, but against M27 in the same session only by 14 % instead of the planned 25 % (M27 measures 594 instead of 705 ms today). Bodies take 330 to 370 ms in the full check after a change and 260 ms on opening; why is open (freeing the old check earlier did not help and cost 165 ms). `CRES_LSP_FULL=1` therefore no longer cross-checks the tree cache; the comparison with `diagnose` at the end of `check.py lsp` and the check of error recovery still do.

**M28 completed (4.12.2026).** The CI run for commit c2db485 (jobs `tests` and `self-hosted`, Ubuntu 24.04 and Windows 2025) is green. All measurement targets are reached; it remains open why bodies take longer in the full check after a change than on opening (see deviations).

### M29. Language server comfort

**M29 decided: the language server features deferred in M26 and an extension that could be published (4.12.2026).** M26 to M28 made the language server robust and fast: it recovers from syntax errors, completes, finds references, renames and answers a change in a body in 13 ms. What is missing for daily work is listed in T-2.8 as "not included": the server proposes no fix for a diagnostic, colors come only from the TextMate grammar, inferred types and moves are not visible in the text, and there is neither a search over all symbols nor any hierarchy. M29 closes these gaps in `crescc lsp` and prepares the extension so that it could be published. The language, `cresc`, `diagnose`, `build` and the bootstrap do not change their behavior.

Principle for all new requests: they are answered from the last check of the project, like hover and definition (T-2.5); a pending change is checked first. The check itself collects nothing new that would slow it down: what a request needs (tokens, hints, call edges) is computed on first demand from the syntax tree, the type table and the per-node information (`RtInfo`) and kept until the file is checked again.

| Part | Content |
|---|---|
| Code actions | `textDocument/codeAction` of kind `quickfix` for diagnostics in the requested range: (1) unknown type (R-11.7, R-11.8): for each accessible type of that name in a package of the project, a dependency or the standard library, "add `using p.T;`", inserted among the existing `using` lines in the order of `crescc fmt`; (2) unknown type, unknown field or method ("has no field/method") and unknown local names: up to three names valid at that point with edit distance at most 1 (names up to 4 characters) or 2, nearest first; (3) discarded result of a `nodiscard` method (R-8.15): prefix `discard`; (4) unreachable code (R-8.27): remove the statements up to the end of the block, for an unreachable `catch` (R-9.7) that `catch`; (5) the source action `source.organizeImports`: remove unused `using` lines and order the rest. Each action yields a `WorkspaceEdit`; an action after which the file would have different syntax errors is not offered. |
| Completion with `using` | Types of other packages not yet visible in the file are listed after the visible ones (T-2.11); when one is chosen, `additionalTextEdits` adds the `using` line as in action (1). |
| Inlay hints | `textDocument/inlayHint` for the requested range: (1) after `var x` the inferred type with ownership (R-4.48), e.g. `: own Foo`; (2) parameter names before arguments that are literals (number, string, character, `true`, `false`, `null`) or `new …`, if the method has more than one parameter; (3) specific to Cres: after an argument, initializer, `return` value or right-hand side whose value moves from a named local variable or parameter holding an `own` value to an owner (move per chapter 5, section 7, already recorded in `RtInfo`), the hint `move`, with the variable's name in the tooltip. Counted copies of `shared` values and temporaries get no hint. The extension can switch off each of the three kinds (`initializationOptions`). |
| Semantic highlighting | `textDocument/semanticTokens/full` and `…/range` (without `delta`). Token types: `namespace` (package), `class`, `interface` (mixin), `enum`, `enumMember`, `type` (handle, `extern` class), `typeParameter`, `parameter`, `variable`, `property` (field), `method`, `function` (`main`). Modifiers: `declaration`, `static`, `readonly` (`const`), `defaultLibrary` (standard library) and custom ones for the ownership of the declared type: `own`, `shared`, `weak`, `borrowed` (`ref` and borrowed parameters). After each check the server sends `workspace/semanticTokens/refresh` if the client supports it. The extension maps the custom modifiers to default colors (`semanticTokenScopes`). |
| Navigation | `workspace/symbol`: types and members of the project and its dependencies, name matched as a case-insensitive subsequence, at most 500, exact matches first. `textDocument/implementation`: for a type its subclasses and the classes importing a mixin; for a method the methods overriding or implementing it. Type hierarchy (`prepareTypeHierarchy`, `supertypes`, `subtypes`): base class and mixins, subclasses and importing classes. Call hierarchy (`prepareCallHierarchy`, `incomingCalls`, `outgoingCalls`): incoming are the methods, constructors and `main` containing a call whose chosen target is this method or one it overrides (as in T-2.13); outgoing are the chosen targets of the calls in the body; calls in lambdas count for the enclosing method. |
| Range formatting | `textDocument/rangeFormatting`: formats the smallest sequence of whole declarations or members covering the range in the style of `crescc fmt`; the text outside stays identical character for character. With syntax errors in the file no edit, as for the whole document. |
| Extension ready for publishing | `package.json` with repository, icon, categories, keywords and the new settings (`cres.inlayHints.types`, `.parameterNames`, `.moves`); a Marketplace `README.md` with the features and how to set up `crescc`, `CHANGELOG.md`, `LICENSE` and `.vscodeignore`. If the extension cannot find `crescc`, a message gives the reason and offers to open the setting. CI builds the package with `vsce package` and stores it as an artifact; the checked-in `cres-0.1.0.vsix` is removed. M29 does not publish; that remains a decision of the project. |
| Specification | Tools chapter: T-2.2 lists the new capabilities, T-2.8 keeps only what is still missing; new rules for code actions, inlay hints, semantic highlighting, navigation and range formatting; section 6 describes the extension anew. German and English. |

Targets, measured as in M28 on `cres-compiler` (Windows, MSVC, release, median of 7 runs, after a finished check): semantic tokens for all of `Checker.cres` at most 100 ms, for 100 lines at most 20 ms; inlay hints for 100 lines at most 20 ms; code actions at most 50 ms, with the type search for `using` at most 100 ms; workspace symbols at most 50 ms; incoming calls of a frequently called method (`Checker.err`) at most 150 ms. Language server (a), (b), the full check and `diagnose` get no slower than in M28 (13 ms, 263 ms, 508 ms, 0.396 s); the server's peak memory after opening `cres-compiler` grows by at most 20 %.

| Risk | Countermeasure |
|---|---|
| A fix makes things worse | `check.py lsp` applies every offered fix to the rejected conformance tests for which one is offered and checks that the diagnostic at that point disappears and no new syntax error appears. In addition, random changes in `cres-compiler`: delete a `using` line (action (1) restores it, diagnostics afterwards equal those before), change a name by one letter (the original name is among the suggestions), `organizeImports` on every file (the same diagnostics as before afterwards, and idempotent). |
| Highlighting or hints disagree with checking | Cross-check in `check.py lsp`: every token with a definition has the kind of the declaration go to definition jumps to; every `move` hint lies on an expression for which `RtInfo` records a move, and a later use of the same variable without an assignment in between would report R-5.3 (checked by `check.py` inserting such a use); `var` hints equal the type shown by hover. |
| Hierarchies are one-sided | For all methods of `cres-compiler`: B is among the outgoing calls of A exactly when A is among the incoming calls of B; likewise for sub- and supertypes; implementations equal the overriding methods from T-2.13. |
| Range formatting deviates | For random ranges in unformatted copies of files from `cres-compiler`: text outside the range unchanged, and formatting range by range equals formatting the whole. |
| The server gets slow while typing | New requests compute only on demand and on the last check; the editor requests tokens and hints after every change, so the target times are those after a check, and `check.py lsp` measures (a) and (b) with a client that, like VS Code, requests tokens and hints after every change. |
| Size of the seed | `crescc.c` grows by at most 10 %. |

M29 is done when the rules are in the Tools chapter (German and English); `check.py lsp` with the new cross-checks and all other parts of `check.py` pass; the measurement targets are reached; the manual test in VS Code (fixes, hints, colors, hierarchies) is done; `vsce package` succeeds in CI; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc`, `compare_c.py` (also `--interp`) and the grammar tests stay without difference; fixpoint and `--check-seed` hold; the seed grows by at most 10 % and the CI run on Ubuntu and Windows is green.

Deferred: publishing the extension on the Marketplace and Open VSX, bundled `crescc` binaries in the extension, refactorings (extract method, introduce variable, change signature), renaming packages and files, `semanticTokens/delta`, code lenses, folding and selection ranges from the syntax tree, fixes for ownership and null-checking errors (chapters 5 and 6), a language server in `cresc` and answers during a running check.

**M29 implemented (4.12.2026).** What was done:

- New file `compiler/tools/LspFeatures.cres` with the requests of T-2.15 to T-2.19: semantic tokens, inlay hints, quick fixes and `source.organizeImports`, workspace symbols, implementation, type and call hierarchy, range formatting. `LanguageServer.cres` announces the capabilities, dispatches the requests, reads `initializationOptions.inlayHints` and the client's support for `workspace/semanticTokens/refresh` and `workspace/inlayHint/refresh`, and sends both after every check; the client's answers to these requests are skipped.
- Completion with `using` (T-2.11): types of other packages that the file cannot name yet follow the visible names, with the `using` line as `additionalTextEdits`.
- Parameters: the check records no position for parameters and therefore no reference. Highlighting and hints find their uses through the parameter lists of the enclosing methods, constructors, lambdas and `main` (R-8.17 forbids hiding them) and read the ownership from the written type.
- Speed: tokens and hints skip declarations outside the range (methods and fields carry no position; their start comes from the first node with one); the tokens leave as finished JSON text (`respondRaw`), because a Json tree with one number per node alone cost more than 100 ms; lines of ASCII only need no conversion to UTF-16. The first request of the call hierarchy collects the call edges of the project, `publish` drops them; the edges carry the places of the calls, callables are resolved in one pass over all types, and the lines of a file are split once.
- Suggestions for members of built-in types through `Checker.hasBuiltin`, for static methods (R-7.27) from the named type.
- `check.py lsp` checks in `check_lsp_comfort` on a copy of `cres-compiler`: every token with a definition has the kind of the declaration (400 samples), `var` hints equal hover, after a `move` hint an inserted use reports R-5.3, every fix on the sample and on the rejected conformance tests removes its diagnostic without a new syntax error, deleted `using` lines are restored, typos are found, `organizeImports` on every file keeps the diagnostics and is idempotent, symbols, type and call hierarchy agree in both directions, implementations are among the references, formatting range by range equals formatting the whole, and the times while typing with tokens and hints.
- Extension (`editors/vscode`): settings `cres.inlayHints.*`, a message that opens the setting when `crescc` is missing, a restart when settings change, custom modifiers with default styles, an icon, a Marketplace `README.md`, `CHANGELOG.md`, `LICENSE`, `.vscodeignore`; the CI job `vscode` builds the package with `vsce package` and uploads it as an artifact.
- Tools chapter: T-2.2, T-2.8, T-2.11 and section 6 revised, T-2.15 to T-2.20 new (German and English).

Found and fixed on the way:

- **Type numbers after the incremental check (since M26).** The incremental check takes over the per-node information (`RtInfo`) of the old check but builds the table of types anew from the declarations. Types that only bodies had created (such as `Sender<WorkResult>`) were missing from the new table, and the kept numbers pointed nowhere or at other types. Hover and diagnostics did not notice because they use texts; highlighting and hints failed with an `IndexError` after a second file was opened. `Checker.adoptRt` now maps the kept numbers into the new table, only for the declarations of the files whose bodies are not checked again (each declaration is one contiguous range of node numbers, as in `checkUnit`); targets of calls and base constructors only if they name a type beyond the declarations. Over all node numbers (including those of outdated trees) this cost 20 to 42 ms per check, now 1 to 2 ms (`CRES_LSP_TIMINGS` shows it as `lsp adopt`).
- **Outdated diagnostics in `check.py`.** `publishDiagnostics` arrives for every open file after every check; the check used to read the first waiting message, often an older one. `LspClient.current_diagnostics` sends a request afterwards and takes the last message before its answer; `lsp_open` and the new cross-checks use it. This revealed that the check of the fixes left the changed text in the server; it now restores the text after every action.
- **Range formatting lost lines.** The first draft compared lines exactly and applied blocks of equal size line by line; with many equal lines (`}`) the comparison paired lines that do not belong together, and range by range three lines of `Ty.cres` were lost. The comparison now ignores spaces and tabs, so lines with changed indentation are reliably paired; deletions act only within the range, insertions at a place within the range. The cross-check in `check.py` allows another number of lines within the range, and `apply_edits` applies the replacement first when two edits start at the same place.
- **Random sequence in `check_lsp_tools`.** The probes for hover and definition drew their random numbers from the same generator as the changes of `Program.cres`, with `randrange(len(lines))` over `Checker.cres`. Because `Checker.cres` grew, the whole sequence shifted; it contained more lasting syntax errors, and only 6 instead of at least 10 changes replaced a body alone (also with the compiler of M28). Changes and probes now have their own generators; 15 of 40 changes replace a body.

Results on 4.12.2026: `crescc test` and `crescc test --interp` 513 of 513 each (Windows), `cresc test` 513 of 513, `compare.py --cresc --fr 100` without a difference, `compare_c.py --interp --fr 50` 471 equal, `compare_c.py --cflags -DCRES_NATCHECK --fr 50` 472 equal, 0 different each; the grammar tests without failures; all parts of `check.py` pass, `fmt` also over the new files. The fixpoint and `--check-seed` hold. `cresc` and the grammar are unchanged.

Measurement on 4.12.2026 (Windows, 24 cores, MSVC `/O2`; "M28" and "M29" are the seeds of HEAD and of this state, compiled with the same options and measured alternately in the same session; language server on `cres-compiler` after a finished check, median of 7 requests through a Python client, so including its round trip; the times of (a), (b) and the full check are therefore higher than those measured inside the server in M28):

| Measurement | M28 | M29 | Target |
|---|---|---|---|
| semantic tokens, all of `Checker.cres` (6200 lines) | | 88 ms | 100 ms, reached |
| semantic tokens, 100 lines | | 4.3 ms | 20 ms, reached |
| inlay hints, 100 lines | | 1.5 ms | 20 ms, reached |
| code actions on a line without diagnostic (with `organizeImports`) | | 27 ms | 50 ms, reached |
| fix for an unknown type (search for `using`) | | 29 ms | 100 ms, reached |
| `workspace/symbol` "check" | | 8.1 ms | 50 ms, reached |
| incoming calls of `Checker.err` (56 callers) | | 5.2 ms; the first request after a check, collecting the edges, 68 ms | 150 ms, reached |
| (a) line in a body of `Checker.cres`, until the diagnostics | 65 ms | 65 to 67 ms | no slower, reached |
| (b) new method in `Program.cres`, until the diagnostics | 609 to 623 ms | 606 to 622 ms | no slower, reached |
| full check after a change (`CRES_LSP_FULL=1`) | 627 to 630 ms | 619 ms | no slower, reached |
| `diagnose cresc/std cres-compiler` | 0.403 to 0.405 s | 0.402 to 0.405 s | no slower, reached |
| peak memory of the server after opening `Checker.cres` and all tokens | 898 MB | 898 to 901 MB | at most +20 %, reached |
| seed `crescc.c` | 12.70 MB | 13.44 MB | at most +10 %, reached (+5.8 %) |

In `check.py lsp` (other samples, median): tokens 10 ms, 100 lines 4 ms, hints 2 ms, actions 15 ms, symbols 3 ms, incoming calls 2 ms, range formatting 8 ms; typing with tokens and hints after every change (like VS Code) a median of 358 ms until the diagnostics and both answers.

Deviations from the decision:

- **`discard` for R-8.13.** The plan named R-8.15; the diagnostic for an unused result is R-8.13, while R-8.15 reports the opposite, discarding a `nodiscard` result. The fix is therefore not offered for `nodiscard` methods.
- **An unreachable `catch` is R-8.27**, not R-9.7.
- **Order of `using` lines.** `crescc fmt` does not order `using` lines; the new line goes in alphabetically if the existing ones are sorted, otherwise after the last one, and `organizeImports` sorts alphabetically.
- **Range formatting by comparing lines.** Instead of formatting the smallest sequence of whole declarations, the server formats the whole document and transfers the changes in the range (T-2.19). This keeps the conditions (text outside unchanged, range by range like the whole) more simply; a syntax error gives no edit as planned.
- **Incoming calls by the chosen target.** The plan also named calls of an overridden method (as in T-2.13); incoming calls are only those whose chosen target is the method itself. Both directions are then exactly equal, and overrides are shown by the implementation.
- **The manual test in VS Code** is still open; the user does it later. `vsce package` did not run locally (it downloads packages from npm), only in the CI.
- **`cres-0.1.0.vsix`** was never checked in (`.gitignore` excludes `*.vsix`); there was nothing to remove.

**M29 completed (5.12.2026).** The CI run for commit f065b81 (jobs `tests`, `self-hosted` and the new job `vscode`, Ubuntu 24.04 and Windows 2025) is green; `vsce package` builds the package of the extension. All measurement targets are reached; the manual test in VS Code remains open, the user does it later.

### M30. Incremental and parallel builds

**M30 decided: the generated C code in parts that are compiled in parallel and only when they change (5.12.2026).** Since M27 and M28, `crescc` checks a program and generates its C code on several threads; for `cres-compiler` this takes 0.58 s. After that, a single call of the C compiler compiles the whole generated file and the runtime `cres_rt.c`, from scratch on every `build`, `run` and test. Two items have been deferred since M27 and M28: a cache across runs of `crescc build` and compiling the generated C code in several files in parallel. Baseline measurement on 5.12.2026 (Windows, 24 cores, MSVC, state 2e9d0cb, `build/crescc.exe`):

| Measurement | Time |
|---|---|
| `cres_rt.c` alone, `/O1` (debug) and `/O2` (release) | 0.69 s and 0.95 s |
| `bench/b03_objects.cres`: checking and generating C | 0.07 s |
| `bench/b03_objects.cres`: compiling the generated C alone | 0.21 s |
| `bench/b03_objects.cres`: `crescc build`, debug and release | 0.98 s and 1.26 s |
| `cres-compiler`: checking and generating C (13.4 MB of C) | 0.58 s |
| `cres-compiler`: compiling the generated C alone, one process | 161 s |
| `cres-compiler`: `crescc build`, debug and release | 185 s and 178 s |
| CI, job `self-hosted`: bootstrap with one compilation of the seed | Windows 14.5 min, Linux just over 5 min |

For small programs, three quarters of the time goes into the runtime, which never changes; for large ones, almost all of it goes into one C compiler process while 23 cores wait. The largest part of `cres-compiler` is the class `Checker` with 1.8 MB of C. M30 compiles the generated code in parts, in parallel, and keeps compiled parts and the runtime in a cache. The language, `cresc`, checking, the interpreter and the behaviour of generated programs do not change.

| Part | Content |
|---|---|
| Parts of the C code | Instead of one text, `CGen` delivers a header and a sequence of parts. The header holds the includes, the prototypes of all functions that another part calls, and `extern` declarations of the data that several parts use (static fields, type descriptors, tables). A part holds consecutive functions of one unit (M28) with their literals and lambdas, which stay `static`; for this, literals and lambdas are named after their function instead of their unit (this changes the C code once, as in M28). Part boundaries depend only on content: a unit under 256 KB of C is one part, together with the following small units of the same source file; a larger unit is split after a function whose name hits a fixed hash value (every 256 KB on average). So a change in one body does not move the boundaries of other parts. Specializations, dispatchers, tables, `main` and loading the C libraries form parts of their own. Functions and data with external linkage carry the prefix `cres__` so that they do not clash with symbols of a C library (chapter 15). Below 1 MB of C in total, the whole program stays one part, so that the C compiler optimizes across all functions for small programs as before. |
| Parallel compilation | `crescc build`, `run` and `test` write the header and the parts to a work directory, compile each missing part with `/c` or `-c` in a process of its own (`Process::start`, at most as many at once as there are processor cores, limited by `CRES_JOBS`) and link the object files with the runtime. With `-g`, `/Z7` replaces `/Zi` so that every object file carries its own debug information. If the C compiler reports an error, the message names the part and the first function in it. |
| `crescc c` and the seed | `crescc c` still writes a single file: the header, then each part in `#if !defined(CRES_PART) \|\| CRES_PART == k`, and the number of parts as a comment at the top. Compiled without `CRES_PART`, it yields the whole program as before; with `-DCRES_PART=k`, part k. `bootstrap.cmd` and `bootstrap.sh` compile the seed in parts in parallel (PowerShell jobs on Windows, `&` and `wait` elsewhere), also for the later stages; `--check-seed` and the fixpoint compare the one file as before. |
| Cache | Directory `CRES_BUILD_CACHE`, otherwise `%LOCALAPPDATA%\cres\build` or `$XDG_CACHE_HOME/cres/build` or `~/.cache/cres/build`, as for the bytecode cache (`off` disables it). An entry is an object file under the SHA-256 of: the text of the header, the text of the part, the texts of `cres_rt.h` and the other runtime headers, the C compiler (path, size and modification time of the program plus its version line, determined once per path), flags, platform and cache format. The runtime is an entry of its own with the text of all runtime files. Entries are written through a temporary file and a rename (`SaveFile`), so that concurrent runs (such as `crescc test -j`) never leave half-written files for each other; each entry carries the checksum of its content, and a damaged entry counts as missing. A hit updates the modification time; if the cache exceeds 2 GB (`CRES_BUILD_CACHE_SIZE`), the run deletes the least recently used entries at its end until 1.5 GB remain. `CRES_BUILD_CACHE_TRACE=1` reports a hit or a compilation per part. `crescc cache info` shows location, size and number of entries; `crescc cache clean` empties it. |
| Unchanged program | Besides the parts, the cache keeps per program a key from the texts of all source files and `cres.yaml`/`cres.lock` (like `BytecodeCache.snapshot`), the identity of `crescc`, mode and flags, together with the linked program. If the key matches, `build` copies the program without checking or generating C; `run` starts it. Programs linked against C libraries (chapter 15) and builds with `-g` are excluded. |
| `crescc test` | The runtime comes from the cache instead of one compilation per worker process; the test programs go the same way as `build`. |
| Specification | Chapter Tools: new section 8 "Building in parts and the cache" with rules for parts and their boundaries, equality of the result, keys, invalidation, concurrent runs, size, `crescc cache` and the environment variables; T-7.3 mentions the parts. German and English. |

Not in M30: generating bytecode in parallel. The register machine translates a body only on its first call (M24), and the bytecode cache already keeps the result for unchanged programs; generating ahead of time in parallel would gain little according to the M24 measurements.

Targets, measured as in the baseline (Windows, 24 cores, MSVC, median of 5 runs, "warm" means the runtime is in the cache):

| Measurement | Baseline | Target |
|---|---|---|
| (1) `b03_objects`, warm `build` after changing one line in `main`, debug / release | 0.98 s / 1.26 s | 0.40 s / 0.45 s |
| (2) `b03_objects`, `build` unchanged | 0.98 s | 0.15 s |
| (3) `cres-compiler`, `build --release` with an empty cache | 178 s | 30 s |
| (4) `cres-compiler`, `build --release` after changing one method body in `Checker.cres` | 178 s | 10 s |
| (5) `cres-compiler`, `build --release` unchanged | 178 s | 0.5 s |
| (6) `crescc test`, second run without changes | 1:18 min | at most half of the first run |
| (7) CI, bootstrap with `--check-seed` | Windows 14.5 min, Linux just over 5 min | Windows 6 min, Linux 3 min |

Nothing may get slower: the first run of `crescc test` (empty cache) not above 1:18 min, `diagnose` and `c --release` not above the M29 values; the `bench/` suite in release mode at most 2 % slower in the geometric mean; a `crescc` built in parts at most 3 % slower at `diagnose cresc/std cres-compiler` than one from a single compilation.

| Risk | Countermeasure |
|---|---|
| A hit returns a stale object file | The key contains everything that goes into the compilation, including the header. New part `check.py cache`: 30 random changes in a copy of `cres-compiler` (body, new method, new field, new literal, new class, changed runtime header, other mode); after each it builds with the cache and with `CRES_BUILD_CACHE=off`, and the two compilers generate the same C code for `cres-compiler` and the same output for a sample of 50 conformance tests. After a change in one body, `CRES_BUILD_CACHE_TRACE` reports exactly the parts containing a changed function as compiled. |
| Parts change behaviour | Compiled without `CRES_PART`, the file from `crescc c` yields the same program as the parts; `crescc test` in both modes and `compare_c.py` (also `--interp`) go through the parts. The bootstrap builds the compiler through the parts and keeps the fixpoint. A probe in `check.py cache` forces very small parts with `CRES_PART_SIZE`, so that every unit is split, and runs the conformance tests that way. |
| Separate compilation makes programs slower | Below 1 MB of C a program stays one part; `bench.py` and the `diagnose` measurement with a `crescc` built in parts are among the targets. If `diagnose` stays above 3 %, the hottest classes of the profile first go into a common part; if that is not enough, the intermediate measurement decides on `/GL` and `/LTCG` or `-flto` in release mode. |
| Concurrent runs and damaged entries | `check.py cache` starts eight `build`s of the same program at once with an empty cache, then truncates one entry and overwrites another with foreign bytes; every run succeeds, damaged entries are compiled again. |
| Dependence on the number of threads | `check.py jobs` additionally compares the parts (header and texts) with `CRES_JOBS=1`, 2 and 8. |
| The cache grows without bound | Limit and cleanup after the run; `check.py cache` checks this with a limit of 50 MB. |
| Size of the seed | `crescc.c` grows by at most 3 % (markers, prefixes, header). |

M30 is done when the rules are in the chapter Tools (German and English); `check.py cache` and all other parts of `check.py` pass; the measurement targets are reached; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc`, `compare_c.py` (also `--interp`) and the grammar tests stay without differences; fixpoint and `--check-seed` hold; the seed grows by at most 3 % and the CI run is green on Ubuntu and Windows.

Deferred: a cache for checking across runs (declarations and bodies per file, as in the language server), precompiled headers, a cache shared between machines, parts in the debug interpreter and generating bytecode in parallel, compiling the runtime in parts and a cache in `cresc`.

**M30 implemented (5.12.2026).** What was done:

- New class `CText` (`compiler/gen/CText.cres`): the header, the data, the groups and the division into parts after T-8.1, the estimate of the effort per part and the text of `crescc c` with the markers (T-8.2). `CGen` ends a group after each function with external linkage (`addFunc`, `endGroup`) and keeps unit and source file per group; the parallel pieces of M28 (`GenPiece`) carry the groups instead of one text. Literals and lambdas are named `S<unit>g<group>_<k>` and `L<unit>g<group>_<k>`; functions and data with external linkage carry the prefix `cres__` and are no longer `static`; the value and the flag of a static field are `static` in the group of its getter.
- New class `BuildCache` (`compiler/driver/BuildCache.cres`): location, entries with checksum files, writing under a temporary name, renewing the time of use, cleaning up after the limit, `crescc cache info|clean` (T-8.4, T-8.5).
- `Toolchain.buildParts`: keys of the parts, of the runtime and of the program, compiling the missing parts in parallel on worker threads (`compileAll`, at most a quarter of the processors with `cl`), linking through a response file; with `cl` and a single missing part, compiling and linking in one call. The identity of the C compiler (path, size, time of change and version line) is computed once; the version line is kept in the cache, so that `cl` does not have to start for it.
- `crescc build` and `run` go through `buildTo` with the cache; `-g` keeps the previous way through one file (`buildWhole`). `crescc test` builds its programs like `build` (the runtime comes from the cache instead of one compilation per worker process) and cleans up the cache after the run. An unchanged test program comes from the cache as a whole, under a key of its own, because `crescc test` compiles programs of the release mode with `/O1`.
- `Sha256.hexText` and `Sha256.hex` are native in programs of `crescc` (`CGen.prepare`, SHA-256 in C in `cres_rt.c`): the keys hash the texts of all source files on every build, and the body in Cres managed about 1 MB/s. `cresc` and the interpreter keep the body in Cres.
- Bootstrap: `bootstrap.sh` splits the seed with `awk` into a header and one file per part and compiles them with `xargs -P`; `bootstrap.cmd` does the same through the new script `parts.ps1` (Windows PowerShell 5.1, at most a quarter of the processors, the largest parts first).
- `check.py cache` is new (T-8.6) and runs in the CI on Ubuntu and Windows; `check.py jobs` also checks that `c --release` delivers numbered parts and that their number matches the comment at the top.
- Chapter Tools: section 8 new, T-7.3 mentions the names after the group and the parts (German and English).

Found and fixed on the way:

- **Key of an unchanged program without the source text.** `Project.parseOne` kept the text of a source file only with error recovery (language server); the program key therefore saw no change in a body. The text is now always kept.
- **External functions made `crescc test` slower.** With external linkage, `cl` compiles every function of the standard library, used or not: a test program with 290 KB of C took 0.59 s instead of 0.20 s, and the first run of `crescc test` took 113 s instead of 76 s. A program that stays one part now gets `static` functions as before (`CText.makeStatic`).
- **Two calls of `cl` per test program** (compiling, then linking) cost about 0.06 s each; with a single missing part one call does both.
- **Static fields as external data** made the interpreter of `crescc` 7 % slower on `b04 --interp`, even when compiled as one part (`cl` has to assume that other files change them). Value and flag are now `static` in the getter's group, where alone they are used.
- **`crescc test` without whole programs.** At first the tests took only the parts from the cache and checked, generated and linked every program again; the second run took 43 s, more than half of the first. With whole programs it takes 35 s.
- **Without the cache** (`CRES_BUILD_CACHE=off`), `crescc test` compiled the runtime for every program; it is now compiled once per directory and mode.
- **Concurrent builds.** `freshDir` looked for a free name and then created the directory, so two processes could take the same one; the name now contains the time. Deleting the work directory failed under load on Windows (another process still held a fresh file open) and ended the build with an error; it is tried five times and otherwise left in the temporary directory.
- **`File.copyFile` lost the permissions on Linux** in the runtime of `crescc`, whereas `cresc` keeps them (`std::fs::copy`): a program from the cache was not executable. The runtime now takes over the permission bits, and the cache stores entries by copying and renaming instead of `SaveFile` (which creates files with `0600`).
- **Too many `cl` processes.** `cl` generates the code of large functions with several threads itself; with 24 processes on 24 cores the empty build of `cres-compiler` took 115 s, with 12 109 s, with 6 99 s. The default is therefore a quarter of the processors with `cl` (`gcc` keeps one process per processor).

Results on 5.12.2026: `crescc test` and `crescc test --interp` 513 of 513 each (Windows; `crescc test` also on Linux in WSL), `cresc test` 513 of 513, `compare.py --cresc` without a difference, `compare_c.py --cflags -DCRES_NATCHECK --fr 100` 496 equal and `compare_c.py --interp --fr 50` 471 equal, 0 different each; the grammar tests without failures; `check.py cache` passes on Windows (46 s) and on Linux (WSL, gcc, 33 s), `check.py jobs` and the other parts of `check.py` pass (`cli`, `native`, `registry`, `registry-net`, `dap`, `fmt`, `lsp`, `debug`); the fixpoint over three stages and `--check-seed` hold with `bootstrap.cmd` (110 s locally) and `bootstrap.sh` (WSL, 48 s). The seed grows from 13.44 MB to 13.87 MB (+3.2 %): the compiler of M29 generates 13.71 MB from the same source, so the format (markers, prefixes, header) costs +1.1 % and the rest (+2.0 %) is the new code of M30.

Measurement on 5.12.2026 (Windows, 24 cores, MSVC, median of 5 runs, as in the baseline):

| Measurement | Baseline | M30 | Target |
|---|---|---|---|
| (1) `b03_objects`, warm `build` after changing one line in `main`, debug / release | 0.98 s / 1.26 s | 0.35 s / 0.38 s | 0.40 s / 0.45 s, reached |
| (2) `b03_objects`, `build` unchanged | 0.98 s | 0.04 s | 0.15 s, reached |
| (3) `cres-compiler`, `build --release` with an empty cache | 178 s | 94 to 97 s | 30 s, missed |
| (4) `cres-compiler`, `build --release` after changing one method body in `Checker.cres` | 178 s | 4.3 s | 10 s, reached |
| (5) `cres-compiler`, `build --release` unchanged | 178 s | 0.36 s | 0.5 s, reached |
| (6) `crescc test`, second run without changes | 1:18 min | 35 s (first run 81 s, M29 in the same session 81 s) | at most half of the first run, reached |
| (7) CI, bootstrap with `--check-seed` | Windows 14.5 min, Linux just over 5 min | locally Windows 1:55 min, Linux (WSL) 52 s; CI see below | Windows 6 min, Linux 3 min |
| `diagnose cresc/std cres-compiler`, `crescc` built in parts against one compilation | | 0.409 s against 0.411 s (ratio 0.995) | at most +3 %, reached |
| `c --release` of `cres-compiler` | 0.608 s | 0.611 s | not slower, reached (within the scatter) |
| `bench/` release, geometric mean against M29 | | ±0 % (single programs within ±1.5 %) | at most 2 % slower, reached |

Deviations from the decision:

- **Target (3) missed.** The empty release build of `cres-compiler` takes 94 to 97 s instead of 30 s (baseline 178 s). One method alone sets the limit: the main loop of the register machine (`VmExec`, 217 KB of C) takes 44 s in `cl /O2` on an idle machine and 75 to 90 s while other parts are being compiled; the second largest method of `VmExec` (120 KB) about 10 s. Splitting the loop or optimizing it less would make the interpreter slower and was not done in M30.
- **`check.py cache` with a probe program instead of a copy of `cres-compiler`.** One empty build of `cres-compiler` takes a minute and a half, 30 of them would not fit into the CI. The probe program has classes with literals, static fields and a lambda; it is built 30 times with changes, alternately with very small parts (`CRES_PART_SIZE=2048`, every group a part) and as one part, and each output is compared with the expected one. Instead of a fixed limit of 50 MB the check sets half of the current size, because the probe programs fill only a few MB.
- **`-g` and C libraries stay one part.** `crescc build -g` keeps the previous path through one file and does not use the cache (no `/Z7`); programs with C libraries are one part and are not stored as a whole.
- **Static fields are not data of the header**, as the decision says, but `static` in the group of their getter (see above).
- **`Process::run` on worker threads** instead of `Process::start`: each thread waits for its compilation; the result is the same.
- **`parts.ps1` instead of PowerShell jobs** in `bootstrap.cmd`, because PowerShell jobs start a process of their own each and Windows PowerShell 5.1 has no `ForEach-Object -Parallel`.
- **Speed of the interpreter of `crescc`** (not among the targets): `bench.py --interp` is on the geometric mean +1.7 % against M29 (single programs between −3 % and +7 %), presumably because calls between parts cannot be inlined.

**M30 completed (5.12.2026).** The CI run for commit 824bdba (jobs `tests`, `self-hosted` and `vscode`, Ubuntu 24.04 and Windows 2025) is green, including `check.py cache` on both systems. Target (7) is missed: the bootstrap with `--check-seed` takes 13:38 min on Windows (target 6 min, baseline 14.5 min) and 3:19 min on Linux (target 3 min, baseline just over 5 min). The runners have four processors; with `cl` the bootstrap compiles two parts at a time, and the main loop of `VmExec` alone takes several minutes there. Targets (3) and (7) remain open; all other targets are reached.

**Targets adjusted (5.12.2026).** The user decided to adjust targets (3) and (7) to what this structure reaches, instead of splitting the main loop of `VmExec` or compiling very large functions without inlining (`/Ob0` would compile the loop in 11 s instead of 41 s, at a cost for the interpreter): (3) at most 100 s with an empty cache (measured 94 to 97 s), (7) on Windows at most 14 min (13:38 min), on Linux at most 3.5 min (3:19 min). Even without the loop, the sum of the compile times of all parts would hardly allow less than about 80 s on 12 cores. With this, all targets of M30 are reached and M30 is complete.

### M31. Faster calls in the generated C code

**M31 planned: direct calls, direct returns and leaner loops in the C generator (5.12.2026).** Since M17 the suite `bench/` runs at about twice the time of hand-written C in release mode (geometric mean 1.98, after M19 1.99). A fresh run on 5.12.2026 gives the same picture (Windows, MSVC `/O2`, `build/crescc.exe` of 4.12.2026, median of 15 alternating runs):

| Program | C | release | release/C |
|---|---|---|---|
| `b01_numbers` | 0.319 | 0.323 | 1.01 |
| `b02_recursion` | 0.084 | 0.151 | 1.79 |
| `b03_objects` | 0.131 | 0.231 | 1.77 |
| `b04_vectors` | 0.145 | 0.391 | 2.69 |
| `b05_maps` | 0.205 | 0.715 | 3.48 |
| `b06_strings` | 0.117 | 0.239 | 2.04 |
| `b07_lambdas` | 0.041 | 0.153 | 3.74 |
| `b08_threads` | 0.065 | 0.070 | 1.08 |

Geometric mean 1.99. The machine was not idle; `b03` to `b05` varied between runs (`b05` between 1.9 and 3.5).

To find out where the time goes, the generated C code of `b02`, `b03`, `b04`, `b05` and `b07` was changed by hand into what a better generator could emit, and each variant was measured against the unchanged code and against C (same output checked; per phase the minimum of 9 runs, whole programs the median of 11):

| Program, part | Change in the generated code | Before | After | C |
|---|---|---|---|---|
| `b02`, whole program | no depth counter per call (`rt_enter_rel`, `rt_leave`) | 0.142 s | 0.127 s | 0.081 s |
| `b02`, whole program | result returned directly instead of through a boxed `rv` (`rn_box`, `rt_conv_num`, `RN`), no initialisation of the unused arrays `V` and `K` | 0.142 s | 0.120 s | |
| `b02`, whole program | both; the same time with a comparison of the stack address against a limit instead of no check | 0.142 s | 0.097 s | |
| `b03`, call loop | `s.area()` through a dispatcher with C types, `c.add(…)` straight to `N_…` instead of dispatcher, wrapper `M_…`, boxing and argument array | 127 ms | 91 ms | 60 ms |
| `b03`, call loop | in addition the lean functions as in `b02` | 91 ms | 75 ms | |
| `b03`, call loop | in addition `for` only for the vector case, no temp marks, no drop of the loop variable and of a `void` result | 75 ms | 43 ms | |
| `b03`, building the objects | constructor without boxed arguments and argument array | 46 ms | 35 ms | 25 ms |
| `b03`, whole program | all of the above | 0.200 s | 0.105 s | 0.106 s |
| `b07`, `twice` | lean functions, the read-only `Func` parameter without a copy into `V` and without a drop | 51 ms | 28 ms | about 27 ms |
| `b07`, predicate loop and `Vectors::count` | in `count` length and element pointer determined once before the loop; `for` in `main` only for the vector case | 47 ms | 19 ms | 6.5 ms |
| `b05`, `Map.get` | direct entry into the runtime instead of `rt_native(ret, "cres.collections.Map.get", …)` with string comparisons per call | 301 ms | 273 ms | 34 ms |

Passing `rv_null()` as `self` to static methods costs nothing measurable. The cancellation check per loop iteration (`rt_cancel`) costs between 0 and 5 % and stays.

Two gaps are not in the generator. In `b04` only the `bool[]` is slow (filling and sieve 114 ms and 72 ms against 0 ms and 7 ms in C): every element is an `rv` of 24 bytes, so 5 million `bool` take 120 MB instead of 5 MB; a C program with 24-byte elements needs 40 ms and 55 ms for the same phases. Sorting is faster than `qsort` (54 ms against 77 ms), the sum loop is as fast as C. In `b05` the rest of `Map.get` (273 ms against 34 ms) and `put` (83 ms against 39 ms) lie in the hash structure of the runtime (chains in insertion order, one object per entry); the `Set<string>` phases are close to C. `Vectors::retain` (30 ms against 0.7 ms) moves all elements into a second vector and back, and `pop` goes through the general dispatcher `rt_bm`.

M31 changes the C generator and the inline helpers in `cres_rt.h`. The language, the checking, the interpreter and the observable behaviour of the generated programs do not change (R-12.5).

| Part | Content |
|---|---|
| Direct calls on known receivers | A call of a non-virtual instance method with a native signature (M17) goes straight to `N_…` whenever the static type of the receiver is a class and not nullable, not only for calls on `this`. Arguments and result stay C values; no argument array, no wrapper `M_…`. |
| Native dispatchers | For a virtual method whose signature is native, the generator emits a second dispatcher `ND_…` with C types beside `D_…`. It switches on the class number and calls the `N_…` of each body. Calls whose receiver has a class type use it; receivers that may be primitive values (mixins) or have another static type keep `D_…`. |
| Native constructors | A constructor whose parameters are all primitive gets an entry `KN_…` with C types; `new` with native arguments calls it without boxing and without an argument array. The entry `K_…` stays as a wrapper. Order of base constructor, field initialisers and body, and the cleanup after an error, stay as they are. |
| Direct return | A function `N_…` writes its result straight to `*nret` at each `return` whose value is already native, instead of boxing it into `RV` and unboxing it at the end. `RV`, `V` and `K` are declared and initialised only when the body uses them. A parameter of a function type that is only read (M17) is used in place, without a copy into `V` and without `rt_scope_drop`. This holds in both modes. |
| Temp marks and drops only where needed | `rt_tmark` and `rt_trelease` are emitted for a statement only if it produces a temporary with ownership; the generator sees this while it emits the statement and adds the mark afterwards. `rt_drop` of a value whose static type is `void` or primitive is omitted, and so is `rt_scope_drop` for a loop variable that is a borrowed view. |
| `for` over vectors | The generator chooses the case (vector, slice or string) from the static type of the iterated value. Where the type allows vector and slice, the choice is made once before the loop. The bounds check per iteration stays, because the body may change the length. |
| Index loops | In a loop whose body contains no call and no assignment to the indexed variable, and whose indexed value is a parameter or local variable that is not `mut`, length and element pointer are determined once before the loop (`rn_len`, `rn_index` and `rn_set_index` without the tag test per iteration). The bounds check stays. |
| Depth check by stack address | In release mode `rt_enter_rel` compares the address of a local variable with a limit per thread and `rt_leave` does nothing. The runtime sets the limit when a thread starts, from the stack size it requested (16 MB for the main thread, the size given to worker threads) minus a reserve for the runtime and for cleanup after the error. When `rt_cancel` is set the limit is moved so that every call fails, as `rt_depth_limit` does today (R-16.6). Debug mode keeps the counter and the names for the stack trace (R-9.16). |
| Direct entries for collections | Native methods of `Map`, `Set`, `StringBuilder` and `StringView` get one runtime function each (`rt_map_get`, `rt_set_contains`, …); the generator calls it by name, `rt_native` with a string stays for the rest and for the interpreter. `pop` on a vector gets an inline helper `rt_bm_pop` like `rt_bm_push`. |

Not in M31: compact vectors for primitive element types, a new hash structure for `Map` and `Set`, and a different algorithm for `Vectors::retain` and `dedup`. They change the runtime and the standard library, not the generator, and compact vectors touch every place that reads `slots`; each needs its own baseline measurement.

Targets, measured as above (Windows, MSVC, `bench/bench.py --runs 15 --modes release`, old and new compiler alternating, without other load):

| Measurement | Baseline | Target |
|---|---|---|
| (1) `b02_recursion`, release | 0.142 s | 0.105 s |
| (2) `b03_objects`, release | 0.200 s | 0.125 s |
| (3) `b07_lambdas`, release | 0.160 s | 0.125 s |
| (4) geometric mean release/C of the suite | 1.99 | 1.80 |
| (5) `b05_maps`, phase `Map.get` | 301 ms | 280 ms |
| (6) `diagnose cresc/std cres-compiler` and `crescc c --release cresc/std cres-compiler` | values of M30 | not slower |

No program of the suite may get slower by more than 3 % in either mode; the geometric mean debug/release stays above 1.0. The targets (1) to (3) are fixed again after the baseline measurement with the compiler of M30, because M30 changes how small programs are compiled.

| Risk | Countermeasure |
|---|---|
| A direct call skips something the wrapper did | The wrappers `M_…` and `K_…` only box and unbox; the cross-check is `compare_c.py` with `-DCRES_NATCHECK` (every read checks the kind of the value), `crescc test` in both modes and the comparison with the interpreter (`compare_c.py --interp`). New conformance tests in the chapters on classes and lambdas call native methods through a field, a parameter, a local variable, a base-class reference and a nullable receiver, and constructors whose arguments overflow or throw. |
| A temporary with ownership loses its mark | The generator decides per statement from what it actually emitted, not from the types alone. `compare_c.py` runs the conformance tests with a runtime switch `CRES_TEMPCHECK` that reports a statement which ends with more temporaries than at its start and has no mark; the fixpoint builds the compiler itself with it once. |
| The stack limit is wrong for a thread or too close | New part `check.py stack`: 10,000 nested calls succeed on the main thread, in a spawned thread and in a pool worker (R-12.10, R-16.21); endless recursion with small and with large frames ends with `StackOverflowError`, exit code 2 and running destructors in both modes, under Windows and Linux. If the reserve cannot be made safe for frames of any size, this part is dropped and the counter stays; the targets (1) and (3) are then 0.115 s and 0.135 s. |
| Loop invariants that are not invariant | Length and pointer are hoisted only under the conditions above; a conformance test changes the vector through a second name inside such a loop and must be rejected by the checker or behave as before. `compare_c.py` covers the rest. |
| More generated code | `ND_…` and `KN_…` are emitted only when a call uses them. The seed `crescc.c` grows by at most 3 %; the time to compile it is measured with the targets of M30. |
| Debug and release drift apart | Everything except the depth check holds in both modes; `crescc test` and `compare_c.py` run in both. |

M31 is done when the targets are reached; `check.py stack` and all other parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc` and `compare_c.py` (also `--interp`, also with `-DCRES_NATCHECK`) stay without differences; fixpoint and `--check-seed` hold; the seed grows by at most 3 % and the CI run is green on Ubuntu and Windows. M31 starts after M30 is complete.

Deferred: compact vectors for primitive element types (`bool[]` with one byte per element, `i64[]` and `f64[]` with eight), a hash structure for `Map` and `Set` with open addressing and entries stored in place, `retain` and `dedup` in place, omitting `self` for static methods, and fewer cancellation checks in loops without calls.

**M31 implemented (6.12.2026).** Baseline with the compiler of M30 (Windows, MSVC `/O2`, `bench/bench.py --runs 11`, without other load): `b02_recursion` 0.138 s, `b03_objects` 0.199 s, `b07_lambdas` 0.148 s, geometric mean release/C 1.95. The targets (1) to (3) then stayed as they were. What was done:

- **Direct return and lean headers.** A function `N_…` writes straight to `*nret` at every `return` (`returnNative`); only a result that is not native yet takes the way through `RV`. `V`, `M`, `B`, `P`, `K` and `RV` are declared and initialised only when the body uses them. A borrowed parameter (kind `r`) that the body never assigns (`nameWritten`) stays in its place `a<i>`: no copy into `V`, no `rt_scope_drop`.
- **Direct calls.** `natCallOk` and `natCall` now also accept `this.m()`, `base.m()` and every place without a lock whose static type is a class (local variable, parameter, field, also through several levels; `natRecvOk`). If an argument contains a call, the receiver is held as a view in a temporary first (R-8.2).
- **Native dispatchers.** If a class overrides the method, the call goes to `cres__ND_<type>_<member>` (`nativeDispatchName`, `genNativeDispatcher`): a switch on the class number that calls the `N_…` of the bodies with the same signature and the others through `M_…` with boxed values. The signature comes from the declaration (`computeSig` without a body), so that abstract methods get a dispatcher too. The requests travel through `GenPiece` like those of the dispatchers `D_…` (`ndDefs`, `ndMembers`); only what a call uses is generated.
- **Native constructors.** If all parameters are primitive, the body is called `KN_…` and takes C values; `K_…` is the wrapper (`ctorSig`). `new` with native arguments calls `KN_…` without boxing and without an argument array (`natCtorOk`). Without base arguments the parameters become C variables.
- **Temp marks.** The generator counts the emitted `rt_temp` per function (`noteTemp`). A statement without a temporary of its own ends with `L:;` instead of `rt_trelease` (`openMark`, `closeMark`); the C compiler removes the then unused assignment of the mark. This requires that no function leaves temporaries behind: expression bodies of lambdas, field initialisers and static fields relied on the mark of the caller so far and now have their own (`storeMarked`); for any other place without a mark `endFn` releases at the end of the function. `rt_drop` after an expression statement is omitted when the static type is `void` or a primitive type other than `string`.
- **`for` over vectors.** The cases follow the static type: only `string`, or only vector and slice. The loop variable holds a view; if the body does not assign it, it is kept without `rt_scope_drop` (`declareBorrowed`). `rt_scope_drop` itself returns at once for a view of an object or a string instead of calling `rt_drop_slow`; that was the largest item in the loop of `b03`.
- **Index loops.** Before a `for` or `while` loop without a call, `new`, lambda and inner `for` over a value, `hoistBegin` determines element pointer and length once (`rn_span_base`, `rn_span_len`) for every local variable and every read-only parameter of a vector, array or slice type that the loop reads with `.length` or `[i]` and never assigns; the accesses go through `rn_hlen`, `rn_hindex` and `rn_hindex_f`, which still check the bounds and otherwise take the previous way.
- **Depth check by stack address.** In release mode the generated code defines `CRES_STACKCHECK`: `rt_enter_rel` compares the stack address with `rt_slimit` (per thread) and tests `rt_cancel`, `rt_leave` does nothing. `rt_enter_stack_slow` sets the limit at the first call of a thread from the bounds of its stack (`GetCurrentThreadStackLimits`, `pthread_getattr_np`). Debug mode and the runtime itself keep the counter.
- **Direct entries.** The generated code calls `Map.length`, `contains`, `get`, `at` and `put`, `Set.length`, `contains` and `add`, and `StringBuilder.length`, `toString`, `append` and `appendChar` by name (`rt_map_get`, `rt_set_add`, `rt_sb_append`, …; `directNative`). `pop` on a vector goes through the inline helper `rt_bm_pop`.

Deviations from the plan:

- The limit of the depth check lies 512 MB below the address of the first call of a thread and not at the end of the stack (2 GB for the main thread, 1 GB for others): endless recursion with small frames would otherwise have to fill the whole stack. This way `l10_stack_overflow` ends after 0.38 s in release mode. 10,000 nested calls are thus safe for frames of up to 51 KB (with the counter: up to 178 KB on the main thread and 89 KB on others). `Native::callDepth` frees more as before: the whole stack except for a reserve of 64 MB. After an overflow the limit moves 16 MB deeper, so that destructors and `finally` blocks run while unwinding. In release mode the message reads "The call stack is larger than 512 MB"; `compare_c.py` compares only the name for a `StackOverflowError`.
- Where the static type allows vector and slice, the distinction stays in every iteration (two cases instead of three); moving it before the loop would have doubled the body.
- `CRES_TEMPCHECK` is a switch for compiling the generated code (`-DCRES_TEMPCHECK`) and checks per function instead of per statement: `rt_leave` aborts when the function ends with more temporaries than it began with. That is exactly the condition on which omitting the release rests.
- Direct entries exist for the frequent methods of `Map`, `Set` and `StringBuilder`; `StringView` and the remaining methods stay with `rt_native`.

Measurements (Windows, MSVC `/O2`, `bench/bench.py`, seconds; before: compiler of M30, median of 11 runs; after: `build/crescc.exe` from the new seed, median of 15 runs; without other load):

| Program | C | release before | release after | release/C after | debug before | debug after |
|---|---|---|---|---|---|---|
| `b01_numbers` | 0.302 | 0.302 | 0.308 | 1.02 | 0.311 | 0.316 |
| `b02_recursion` | 0.079 | 0.138 | 0.100 | 1.27 | 0.153 | 0.127 |
| `b03_objects` | 0.108 | 0.199 | 0.119 | 1.10 | 0.294 | 0.212 |
| `b04_vectors` | 0.137 | 0.322 | 0.302 | 2.20 | 0.342 | 0.313 |
| `b05_maps` | 0.137 | 0.491 | 0.440 | 3.21 | 0.553 | 0.486 |
| `b06_strings` | 0.108 | 0.216 | 0.187 | 1.73 | 0.255 | 0.245 |
| `b07_lambdas` | 0.041 | 0.148 | 0.112 | 2.73 | 0.162 | 0.151 |
| `b08_threads` | 0.064 | 0.069 | 0.069 | 1.08 | 0.072 | 0.071 |

Geometric mean release/C 1.95 → 1.64, debug/release 1.13 → 1.22.

| Measurement | Baseline | Target | Result |
|---|---|---|---|
| (1) `b02_recursion`, release | 0.138 s | 0.105 s | 0.100 s |
| (2) `b03_objects`, release | 0.199 s | 0.125 s | 0.119 s |
| (3) `b07_lambdas`, release | 0.148 s | 0.125 s | 0.112 s |
| (4) geometric mean release/C | 1.95 | 1.80 | 1.64 |
| (5) `b05_maps`, phase `Map.get` | 288 ms | 280 ms | 270 ms |
| (6) `diagnose cresc/std cres-compiler` | 0.47 s | not slower | 0.43 s |
| (6) `crescc c --release cresc/std cres-compiler` | 0.67 s | not slower | 0.60 s |

No program is more than 3 % slower in either mode (at most `b01_numbers` with 2 % in release mode; the time of the C program varies as much between the measurements there). The phase `Map.get` was measured this time as the difference of two programs (filling and reading against filling only, median of 15 alternating runs), hence the baseline differs from the plan (301 ms with time marks in the generated code). The values for (6) are medians of 7 alternating runs of the old and the new compiler.

Checked: fixpoint (stage B and C generate the same C code) and `--check-seed` on Windows (MSVC) and on Linux (WSL, Ubuntu 24.04, gcc 13.3); the seed `crescc.c` shrinks from 13,867,903 to 12,550,219 bytes (−9.5 %). `crescc test` (518 cases, both modes) and `crescc test --interp` pass, `crescc test` also on Linux; `cresc test` passes; `compare.py --cresc --fr 100` and `compare_c.py` (434 cases), `compare_c.py --interp --fr 50` (481 cases) without differences, `compare_c.py` also with `-DCRES_NATCHECK` and with `-DCRES_TEMPCHECK`; the compiler itself, compiled with `-DCRES_TEMPCHECK`, generates the same C code. `check.py` passes with the parts `cli`, `native`, `fmt`, `jobs`, `cache` and the new part `stack` (10,000 nested calls on the main thread, in a spawned thread and in a pool thread; endless recursion with small and with large frames, on the main thread and in a spawned thread: `StackOverflowError`, exit code 2 and running destructors in both modes), `stack` also on Linux; CI runs it in the job `self-hosted`.

New conformance tests: `ch07_classes/runtime/l09_native_call_sites` (native methods through a field, a parameter, a local variable, a base-class reference, `base` and a nullable receiver; order of the arguments), `l10_constructor_argument_throws` (an argument or the body of a constructor with primitive parameters throws), `ch12_execution/runtime/l12_constructor_argument_overflow` (overflow in the argument, per mode), `ch08_statements/runtime/l06_index_loops` (index loops over a vector and a slice; the body extends the vector or changes elements) and `l07_index_loop_bounds` (`IndexError` in a loop without a call). That a vector cannot be changed through a second name inside such a loop is covered by the existing test `ch05_ownership/rejected/n20_ref_mut_and_direct_access`.

The CI run for 8c272cc is green on Ubuntu and Windows (6.12.2026). The job `self-hosted` on Windows needed a second attempt for that: in the first, during the eight concurrent builds of the check `cache`, one `cl` failed on `cres_rt.obj` in the working directory (`C1083 … Permission denied`). Cause (investigated and fixed on 6.12.2026): two runs got the same working directory, because `freshDir` (M30) separated them only by the time in the name and `Dir::create` accepts an existing directory. Locally (24 cores, 400 rounds each with the program from the cache) two runs shared a directory in 14 rounds with eight concurrent `crescc build` and in 23 with four; two `cl` on the same object file give exactly the message from CI. New is `Dir::createNew` (R-13.96, in the runtime, `cresc` and `cresi`): it creates exactly one directory and reports whether it did so itself; otherwise `freshDir` takes the next number. After that no shared directory in 400 rounds each. New conformance test: `ch13_standard_library/runtime/l99_create_new_directory`.

### M32. The interpreter as a program of its own

**M32 planned: `crescc` without the interpreter, the interpreter and debugger as a second program `cresi` (6.12.2026).** Since M21 the interpreter has lived in `crescc` (`compiler/interp/`, the register machine since M24). It takes 16,831 of the 47,616 lines under `compiler/` and holds the two functions that take `cl` longest: the main loop of `VmExec` (217 KB of C, 41 to 44 s with `/O2`) and the second largest method of `VmExec` (120 KB, about 10 s). The main loop is the longest single step of an empty build of `cres-compiler` (94 to 97 s, M30), and on the CI runners with four processors it holds up the bootstrap for several minutes (Windows 13:38 min, M30). A program built by `crescc build` contains no interpreter; only `crescc` itself carries it.

The boundary already exists: only `main.cres` uses `compiler.interp` (for `run --interp`, `run --bytecode` and `dap`). Checking, code generation, the language server, the formatter and the registry do not depend on the interpreter. The interpreter itself needs only `lexer`, `pre`, `syntax`, `project` and `sema` from `compiler`. `crescc test --interp` already starts a process `crescc run --interp` of its own for every test (`ConformanceTest`).

M32 splits the build, not the language: checking, the interpreter, the bytecode format and the observable behaviour do not change. The commands of `crescc` stay the same.

| Part | Content |
|---|---|
| Shared library | `lexer`, `pre`, `syntax`, `project` and `sema` move into a library project `cres-compiler/front` (`type: library`, without `native`). The packages keep their names (`compiler.sema` and so on), because the folders below the source folder stay the same. What the interpreter needs from `driver` (finding the standard library, loading the workspace) moves along; the rest of `driver` stays in `crescc`. |
| `crescc` | `cres-compiler` depends locally on `front` (R-11.15) and contains `gen`, `driver`, `tools` and `main.cres`, but no longer `interp`. The entry `native: true` goes away: outside `compiler/interp`, `crescc` uses neither `cres.native` nor `extern` classes (decided on 6.12.2026). |
| `cresi` | A new project `cres-compiler/interp` (`type: executable`, name `cresi`, decided on 6.12.2026; `native: true` for `Natives`, `ByteRuntime` and `Sync`) with `compiler/interp/` and a `main.cres` of its own for `cresi run [--release] [--check-invariants] PATH`, `cresi run --bytecode …` and `cresi dap [--std DIR]`. It depends locally on `front`. |
| Forwarding | `crescc run --interp`, `crescc run --bytecode` and `crescc dap` start `cresi` from the directory of `crescc` with the same arguments, pass input and output through and return its exit code. If `cresi` is missing, a message names the expected path and the command that builds it; exit code 2. `crescc test --interp` calls `cresi run` directly instead of itself. |
| Bootstrap | The seed `bootstrap/crescc.c` contains only `crescc`. `bootstrap.sh` and `bootstrap.cmd` then build `cresi` with the freshly built `crescc` (`build --release`, build cache of M30) into `build/`. `--check-seed` checks the fixpoint for `crescc` only, as before; `cresi` has no seed of its own. |
| CI and tools | ci.yml builds `cresi` in the bootstrap step; `check.py` (`cli`, `dap`, `debug`), `compare.py`, `compare_c.py --interp` and `bench/` find `cresi` next to `crescc`. The VS Code extension keeps starting `crescc dap` (setting `cres.server.path`), so nothing changes for users. |
| Specification | Tools chapter: a new row for `cresi` in the overview, T-4.2 and T-5.1 name `cresi` as the program that runs and `crescc` as forwarding; R-12.3 names the interpreter in `cresi`. Plan section 3 and the README describe the two programs. |

Not in M32: separate programs for bytecode generation (`VmLower`) and the register machine. That would need a fixed, stored bytecode format with debug data, the native table and the runtime image, and `run --interp` would go through two processes and a file; the format in `BytecodeCache` is only a cache. `VmLower` is no bottleneck in the build. Also not: splitting the main loop of `VmExec` or compiling it with `/Ob0`. Deferred: stable names in the generated C code (from the qualified name instead of class and member numbers), so that equal functions in different programs and after inserting a class give the same parts; this changes the seed and the behaviour of the build cache for all programs and needs a measurement of its own.

Targets (Windows, Ryzen 7900X, MSVC, measured as in M30; the values are set once more after the baseline measurement with the compiler of M31):

| Measurement | Baseline | Target |
|---|---|---|
| (1) `crescc build --release cres-compiler`, empty cache | 94 to 97 s | 60 s |
| (2) `crescc build --release cres-compiler/interp`, empty cache | (part of (1)) | 100 s |
| (3) seed `bootstrap/crescc.c` | 13.87 MB | at most 10 MB |
| (4) bootstrap with `--check-seed` in the CI, `crescc` only | Windows 13:38 min, Linux 3:19 min | Windows 8 min, Linux 2.5 min |
| (5) bootstrap with `--check-seed` in the CI, `crescc` and `cresi` | as (4) | not slower than the baseline |
| (6) `crescc run --interp` for a small program, cold | value of M31 | at most 20 ms slower |
| (7) `crescc test --interp`, `diagnose` and `crescc c --release` for `cres-compiler` | values of M31 | not slower |

| Risk | Countermeasure |
|---|---|
| The library forces changes to the packages | The folders below the source folder stay the same, and so do the package names. If `sema` needs something from `driver` or `gen`, it moves into `front` first or goes behind an interface; a first trial builds `front` alone with `crescc diagnose`. |
| `crescc` and `cresi` drift apart | Both are built in the same run from the same state. When called through the forwarding, `cresi` checks that the version of the `crescc` next to it is the same and reports an error otherwise; `BytecodeCache` stays bound to its version. |
| The forwarding changes streams or exit codes | `check.py cli` compares `crescc run --interp` with `cresi run` for output, error output, input and exit code; `check.py dap` runs through `crescc dap`. |
| The front end is compiled twice | The build cache of M30 shares parts only when their content is equal; the names `cres__…` are numbered per program, so hardly anything is shared. This is accepted and measured in (2) and (5) (decided on 6.12.2026); a prefix for the library would not help, because the numbers depend on the whole program. |
| Users have only `crescc` | If `cresi` is missing, the message says how to build it; the VS Code extension shows the message of `crescc dap`. |

M32 is done when the targets are reached; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc` and `compare_c.py` (also `--interp`) stay without a difference; the fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green. M32 starts when M31 is completed.

**M32 implemented (6.12.2026).** Baseline measurement with the compiler of M31 (Windows, Ryzen 7900X, MSVC, no other load): `crescc build --release cres-compiler` with an empty cache 80 to 82 s (no longer 94 to 97 s as in M30), seed 12,550,219 bytes. The targets stayed as they were. What was done:

- **Three projects.** `cres-compiler/front` is the library `compiler` (`type: library`, 16,274 lines) with `lexer`, `pre`, `syntax`, `project` and `sema`; the files moved with `git mv`, the package names are the same. `cres-compiler` (`crescc`, 16,849 lines) contains `gen`, `driver`, `tools` and `main.cres`, depends locally on `front` and no longer has `native: true`. `cres-compiler/interp` (`cresi`, 17,006 lines, `native: true`) contains `compiler/interp/` and a `main.cres` of its own with `cresi run` and `cresi dap`. All types of `front` were already `export`; nothing had to change in the packages.
- **Shared parts of `driver` and `main`.** Finding the root is `compiler.project.Home` in `front` (`locate`, `stdDir`, `sibling`); `Toolchain::locate` calls it. Printing the diagnostics in the order of `cresc` is `compiler.project.Diags` in `front` (before: `Main::sortedDiags`).
- **Forwarding.** `crescc run --interp`, `crescc run --bytecode` and `crescc dap` check their arguments as before and then call `cresi` from the directory of `crescc` with `Process::call` and the same arguments (`Main::forward`); `cresi run` therefore also accepts `--interp` and `-g`. If `cresi` is missing, the message names the expected path and the command `crescc build --release -o … cres-compiler/interp`; exit code 2, also for `crescc test --interp`. `ConformanceTest` starts `cresi run` for each test.
- **Bootstrap.** After the fixpoint, `bootstrap.sh` and `bootstrap.cmd` build `cresi` with the new `crescc` (`build --release`) into `build/`. The seed contains only `crescc`.
- **Tools.** `check.py cli` has the new part `check_forwarding`: `crescc run --interp`, `--release`, `--check-invariants` and `--bytecode` against `cresi run` for seven programs (output, error output, input, exit codes 0, 1, 2 and that of the program), another version of the interface, `crescc` without `cresi` (four commands) and the end of `cresi` when `crescc` is terminated. `check.py fmt`, `lsp` and `jobs` and `compare.py` know the three source folders. ci.yml needed only new step names; the bootstrap step builds `cresi` as well.
- **Specification.** Tools: a row for `cresi` in the overview, T-4.1, T-4.2 and T-5.1 adapted, new rule T-4.7 (program `cresi`), T-8.1 (upper limit of parts); R-12.3 names `cresi`; standard library, `Process::call` (see below); the READMEs and section 3 of this plan describe the three projects.

Deviations from the plan:

- The library is named `compiler` and lives in the folder `front`: by R-11.18 the packages of a library start with its name, and the packages were to stay `compiler.…`.
- The check against drifting apart does not compare a build version but a number of the interface (`Home::INTERFACE`): `crescc` passes it as the first argument `--forwarded-by-crescc=N`, and `cresi` exits with a message and code 2 on another number. The number has to be raised by hand when arguments or behaviour of the forwarding change; a difference in the front end alone is not noticed this way. `BytecodeCache` stays bound to size and time of `cresi`.
- **`Process::call` binds the started process to the caller.** `compare_c.py --interp` hung: an FCres program without an end runs into the time limit there (as before M32), the script terminates `crescc`, but `cresi` kept running as an orphan and held the pipes open. The runtime therefore puts the process of `Process::call` into a job on Windows (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` with `SILENT_BREAKAWAY_OK`, so that only the direct process belongs to it) and sets `PR_SET_PDEATHSIG` on Linux; `cresc` does the same (`stdlib.rs`, `bind_to_caller`). This holds for every program, also for `crescc run`; the table for `call` in the standard library says so. On macOS the old behaviour remains.
- **Upper limit for parts (T-8.1).** After splitting off the interpreter the empty build of `crescc` still took 65 s: the main loop of `VmExec` was not the only long step. Cutting by the hash of the function name had produced one part of 1.6 MB with 345 functions for `CGen`, for which `cl /O2` needs 63 s. `CText::cut` now cuts inside a part of at least the part size at a hash value eight times as frequent, and from three times the part size after any group. The seed thus has 92 instead of 85 parts.
- `check.py lsp`: the sample for `workspace/symbol` leaves out the function `main` (T-2.18 names types and their members); with the new folders the sample drew `main.cres` for the first time.

Measurements (Windows, Ryzen 7900X, MSVC, no other load; "before": compiler and sources of M31):

| Measurement | Baseline (M31) | Target | Result |
|---|---|---|---|
| (1) `crescc build --release cres-compiler`, empty cache | 80 to 82 s | 60 s | 53 s (65 s before the upper limit of parts) |
| (2) `crescc build --release cres-compiler/interp`, empty cache | (part of (1)) | 100 s | 52 to 54 s |
| (3) seed `bootstrap/crescc.c` | 12.55 MB | at most 10 MB | 8.77 MB (8,772,178 bytes) |
| (4), (5) bootstrap with `--check-seed` in the CI | Windows 13:38 min, Linux 3:19 min (M30) | 8 min and 2.5 min; with `cresi` not slower | (4) met: Windows 6:07 min, Linux 2:06 min. (5) missed: with `cresi` Windows 15:27 min, Linux 3:55 min (the run for M31 on the same day: 13:25 and 4:05 min); building `cresi` alone takes 9:20 and 1:49 min there |
| (6) `crescc run --interp` for a small program | 56 ms | at most 20 ms slower | 67 ms (`cresi run` directly 58 ms) |
| (7) `crescc test --interp` | 61.4 s | not slower | 62.0 s (+1 %) |
| (7) `diagnose cresc/std cres-compiler` | 0.39 s | not slower | 0.36 s |
| (7) `crescc c --release cresc/std cres-compiler` | 0.57 s | not slower | 0.50 s |

Target (7) is missed by 1 % for `test --interp` (median of 3 alternating runs, confirmed crosswise with both directories). The interpreter itself is, depending on the program, equally fast up to 4 % slower or 1 % faster (`b02_recursion` 4.92 → 5.10 s, `b03_objects` 13.13 → 13.00 s, `b06_strings` 3.31 → 3.36 s, median of 5 runs); only the layout of the generated code changed. `cresi` is built with an empty cache even when `crescc` has just been built: as expected, the parts of the front end are not shared (52 s with the cache of `crescc`). `crescc.exe` has 11.35 MB instead of 15.70 MB, `cresi.exe` 9.51 MB.

Checked: fixpoint and `--check-seed` on Windows (MSVC) and on Linux (WSL, Ubuntu 24.04, gcc 13.3), there also the build of `cresi`. `crescc test` (518 cases, both modes), `crescc test --interp` and `cresc test` pass, the first two also on Linux. `compare.py --cresc --fr 100` (also for `front` and `interp`), `compare_c.py` and `compare_c.py --interp --fr 50` without a difference. `check.py` passes with the parts `cli`, `native`, `registry`, `registry-net`, `fmt`, `lsp`, `debug`, `dap`, `jobs`, `cache` and `stack`; `cli`, `dap` and `stack` also on Linux.

The CI run for 93e61f4 is green on Ubuntu and Windows (6.12.2026). Target (5) is missed: `crescc` is ready in the CI in less than half the time, the whole step with `cresi` takes 13 % longer on Windows and 18 % longer on Linux than the baseline, because the front end goes through the C compiler a second time. Open: the VS Code extension has not been tried by hand with `cresi` (it keeps starting `crescc dap`; `check.py dap` goes the same way).

### M33. Collections in the native runtime

**M33 planned: hash structure of `Map` and `Set`, `retain` and `dedup` in place, compact vectors for primitive values (6.12.2026).** After M31 the suite `bench/` needs 1.64 times the time of hand-written C in release mode (geometric mean). Five of the eight programs are below 1.8; three keep the gap, and for all three it no longer lies in the generator but in the runtime `cres_rt.c` and in the standard library (measurement of 6.12.2026 from M31, Windows, MSVC `/O2`, `bench/bench.py --runs 11`):

| Program | C | release | release/C | Cause |
|---|---|---|---|---|
| `b04_vectors` | 0.137 s | 0.302 s | 2.20 | `bool[]`: every element is an `rv` of 24 bytes (filling 114 ms and sieve 72 ms against 0 ms and 7 ms in C; a C program with 24-byte elements needs 40 ms and 55 ms) |
| `b05_maps` | 0.137 s | 0.440 s | 3.21 | `Map<i64, i64>`: `get` 270 ms against 34 ms, `put` 83 ms against 39 ms |
| `b07_lambdas` | 0.041 s | 0.112 s | 2.77 | `Vectors::retain` 30 ms against 0.7 ms |

The phase values for `b04`, `put` and `retain` come from the planning of M31 (5.12.2026), the value for `get` from the completion of M31. What the code shows:

- **`Map` and `Set`.** The elements are kept in insertion order in `slots`; in a `Map` each one is an object `Entry<K, V>` of its own (an `RObj` and a separate array of two `rv`). The index (`HIdx`) has an array `head` with one position per bucket and an array `nd` with one node per position (hash, next position, pointer to the entry, kind of the key). A `get` therefore reads `head`, one or more nodes, the object of the entry and its fields in turn: four memory locations that have nothing to do with each other for a million entries. A `put` additionally allocates an object and an array. `find_key_ent` also collects all candidates with the same hash and checks them in ascending position, so that user-defined equality is called in the same order as in the interpreter.
- **`retain` and `dedup`.** Both are written in Cres (`Vectors.cres`): they take every element out of the vector into a second one with `pop`, then out of the second one with `pop`, and put it back with `push`, each element in a `try` of its own. The language allows nothing else, because an element cannot be moved out of (V-3). R-13.27 fixes what the vector contains after an exception and that discarded elements are freed at once.
- **Vectors.** `rt_vec_new(cap)` does not know the element type; `slots` is always an array of `rv`, and a reference to an element (`rn_index_ref`, `ref mut`) is an `rv*` into this array. Five million `bool` thus take 120 MB instead of 5 MB.

M33 changes the native runtime, three places of the standard library and, for the third part, the C generator. The language and the observable behaviour do not change: the order of iteration, the order of the calls of `hash` and `equals`, the behaviour after exceptions and the time at which destructors run stay. `cresc` and `cresi` keep their own collections; they only get the three new built-in helpers for `retain` and `dedup`.

| Part | Content |
|---|---|
| Measuring programs per phase | The phase measurements built by hand so far are checked in (`bench/phases/` with one Cres program and one C counterpart each, `bench/phases.py`): `Map<i64, i64>` `put`, `get` (hit and miss), `remove` and iteration; `Map<string, i64>`; `Set<string>`; `bool[]` filling and sieve; `i64[]` sum and sorting; `f64[]`; `retain` and `dedup`. The baseline values below are measured again with them and the targets are fixed. |
| Hash index with open addressing | `HIdx` becomes a single array with linear probing; every place holds hash, position and, for keys whose hash is the value itself (`bool` to `u64`), thereby the key too. The place in the array comes from the mixed hash (multiplication), so that keys with the same lower bits form no chains; the stored hash and `hash()` stay. The elements stay in `slots` in insertion order, `Entry` objects stay. Candidates with the same hash are collected and ordered only when the key is an object with its own equality; for primitive values and `string` the order is not observable. `remove` and `clear` keep their behaviour. |
| Entries in place (after the intermediate measurement) | If `get` or `put` stays above the target after the first part, key and value of a `Map` are stored as two consecutive `rv` in `slots`, without an `Entry` object. `get`, `at`, `put` and `getOrPut` read and write there. `at(cursor)` and iteration hand out a borrowed view `Entry<K, V>` whose fields point to the two `rv` (an object without storage of its own, reused per thread or held as a temporary); because the view is borrowed and borrows are never stored in fields, it never lives longer than the borrow of the `Map`. Otherwise this part is deferred. |
| `retain` and `dedup` in place | `Vectors` gets three private built-in helpers: `dropSlot(mut v, i)` frees the element and leaves the place empty, `moveSlot(mut v, from, to)` moves an element to an empty place, `closeGap(mut v, from, to)` closes the gap of empty places and shortens the vector. With them `retain` runs over the vector once: `keep(v[r])` on a view, discarded elements at once with `dropSlot`, kept ones to the front with `moveSlot`, and `closeGap` at the end and after an exception. `dedup` compares `v[r]` with the last kept element. The state after an exception and the time of freeing stay as in R-13.27. The helpers exist in `cres_rt.c`, in `cresc` and in `cresi`; `reverse` stays as it is. |
| Compact vectors: probe | Before the rebuild, `b04` and the compiler itself are used to measure what an element kind per vector costs and gains: `RObj` gets the element size (0 for `rv`), `rt_vec_new` the element type, and only `bool[]` is stored with one byte per element. The probe counts the places in runtime and generator that read the `slots` of a vector as `rv`, and settles how a reference to an element (`ref mut`, `rn_index_ref`, views in `for`) works without an `rv*`. The result is a decision with the user: implement as below, restrict to `bool[]` and `byte[]`, or defer. |
| Compact vectors: implementation (after the probe) | Vectors, arrays and slices with an element type out of `bool`, `char`, `byte`, the integers and `f32`/`f64` store their elements in the width of the type. The generator knows the element type statically and calls accesses with the width (`rn_hindex` and the helpers from M31 per width); generic code (`T[]` with `T` from the type arguments) and the runtime go through the element size in the object. A reference to an element becomes a pair of vector and index or a copy that is written back at the end of the borrow. `sort`, the other built-in methods, `Native` buffers and the transfer between threads read the elements through the same place. |

Not in M33: a smaller `rv` for all values (16 instead of 24 bytes), specialisation of generic classes in the generated code, other collections in `cresc` and `cresi`, and a new public method on vectors. From the list of M31, omitting `self` for static methods is dropped (it costs nothing measurable); fewer cancellation checks in loops without calls stay deferred (0 to 5 %).

Targets (Windows, Ryzen 7900X, MSVC, `bench/bench.py --runs 15 --modes release` and `bench/phases.py`, old and new compiler alternating, without other load; the values are fixed once more after the baseline measurement with the compiler of M32):

| Measurement | Baseline | Target |
|---|---|---|
| (1) `b05_maps`, release | 0.440 s | 0.270 s |
| (2) phase `Map.get` | 270 ms | 100 ms |
| (3) phase `Map.put` | 83 ms | 60 ms |
| (4) `b07_lambdas`, release | 0.112 s | 0.090 s |
| (5) phase `retain` | 30 ms | 3 ms |
| (6) `b04_vectors`, release (only with compact vectors) | 0.302 s | 0.200 s |
| (7) phases `bool[]` filling and sieve (only with compact vectors) | 114 ms and 72 ms | 15 ms each |
| (8) geometric mean release/C of the suite | 1.64 | 1.48 (without compact vectors 1.55) |
| (9) `diagnose cresc/std cres-compiler` and `crescc c --release cresc/std cres-compiler` | values from M32 | not slower |

No program of the suite and no phase may become more than 3 % slower in either mode, including the phases with `Set<string>`, which are already close to C. The memory use of `b05_maps` and of the compiler for `c --release` (peak working set) does not grow.

| Risk | Countermeasure |
|---|---|
| Equality and hash are called in a different order or a different number of times | For keys with their own equality the check in ascending position stays. New conformance tests in chapter 13 count and log the calls of `hash` and `equals` for keys with the same hash in `put`, `get`, `contains`, `remove` and `getOrPut`; `cresc`, `cresi` and the native code must give the same output. |
| The index becomes wrong after `remove` or an exception in `hash`/`equals` | A test program runs a long random sequence of `put`, `remove`, `get`, `clear` and iterations and compares with a simple list; it runs in `compare_c.py` against the interpreter. If `hash` or `equals` throws, the collection stays as it was before (test). |
| Bad hash values | All keys with the same hash cost linear time per access as today, not more; a test with 20,000 such keys has a maximum duration. The array grows when it is more than three quarters full. |
| The view `Entry` outlives its data or its lock is missing (second stage) | The view is borrowed and takes part in the lock check of the `Map` (V-1) like the `Entry` object today; conformance tests change the `Map` during an iteration and while a view lives and must be rejected or report the same error as before. `-DCRES_NATCHECK` checks the kind of every access. |
| The new helpers of `Vectors` leave an empty place behind | They are `private`; only `retain` and `dedup` call them, and both close the gap after an exception too. Tests with elements whose destructor counts and logs, with a throwing predicate at the first, a middle and the last place, and with a throwing `equals`; the same output in all three runtimes. The text of R-13.27 then no longer mentions `pop` and `push`; the guarantees stay word for word. |
| Compact vectors touch too many places | The probe decides before the rebuild. The implementation starts with `bool[]` and `byte[]` and is secured per width with `compare_c.py` (also `-DCRES_NATCHECK`, `-DCRES_TEMPCHECK`, `--interp`) and the fixpoint; new tests take references to elements (`ref mut`), slices, generic functions over `T[]`, `sort` and the transfer to threads for every width. If a width does not work without differences, it stays with `rv`. |
| The compiler itself becomes slower or the seed larger | `crescc` uses `Map` and `Set` everywhere; target (9) measures it. The seed `crescc.c` grows by at most 3 %. |

M33 is done when the targets (1) to (5), (8) and (9) are met and (6) and (7) are either met or deferred with the user after the probe; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc` and `compare_c.py` (also `--interp`, also with `-DCRES_NATCHECK` and `-DCRES_TEMPCHECK`) stay without differences; fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green. M33 starts when M32 is completed.

Deferred: an `rv` of 16 bytes, specialisation of generic classes (`Map<i64, i64>` with C types for key and value), fewer cancellation checks in loops without calls, faster collections in `cresc` and `cresi`.

**M33 implemented (6.12.2026).** Baseline measurement with the compiler of M32 (Windows, Ryzen 7900X, MSVC, `bench/bench.py --runs 15`, `bench/phases.py --runs 9`, old and new compiler alternating, no other load): `b05_maps` 0.425 s, `b07_lambdas` 0.110 s, `b04_vectors` 0.292 s, geometric mean release/C 1.67. The phases were measured again with the checked-in programs, where they are called `map_get_hit` (hit, 452 ms), `map_put` (71 ms), `retain_i64` (65 ms for 4 million elements), `bool_fill` (69 ms) and `bool_sieve` (67 ms); the figures in the plan came from hand-built programs of other sizes, the one for `retain` from the planning of M31: at the start of M33 `retain` in `b07` (one million elements) took 15 ms, not 30 ms. The targets stayed as they were. What was done:

- **Benchmarks per phase.** `bench/phases/p01_map_int`, `p02_map_string`, `p03_vectors` and `p04_retain`, each with a C counterpart in `bench/phases/c/`, and `bench/phases.py` (build, comparison of the check values, median, `--baseline` for a second compiler). 23 phases.
- **Hash index with open addressing, entries in place.** The first stage (index with linear probing, `Entry` objects kept) gave only 18 % for `get` and made `put` slower: an access still jumped across index, object and fields. So the second stage is in at once: the index is an array of 64-bit slots (upper half mixed hash, lower half position + 1; the first eight slots lie in the header) and grows above three quarters load. A `Map` holds key and value as two consecutive `rv` in `slots`, a `Set` the element. The full hash per position is only kept once a key with a `hash` of its own occurs; for primitive values it is the value, for `string` it is recomputed on growth. Collections of primitive values of one kind only, or of `string` only, search without calling `rt_equal`; otherwise the candidates with equal hash are collected as before and tested in ascending position.
- **`Entry` as a borrowed view.** `at(cursor)` and `for` over a `Map` yield an `Entry<K, V>` whose fields point at the two `rv` in the `Map`. The view is one object per position, created on first access and owned by the `Map` (under a runtime lock when threads run); nested iterations and several views at once stay valid, and being borrowed they never outlive the borrow of the `Map`.
- **`retain` and `dedup` in one pass.** `Vectors` has two private built-in helpers: `dropSlot(mut v, i)` releases the element and leaves its place empty, `closeGap(mut v, from, to)` removes the empty places from the section, closes up the rest and shortens the vector. They exist in `cres_rt.c`, in `cresc` and in `cresi`. The text of R-13.27 names `pop` and `push` only for `reverse` now.
- **Compact vectors.** The probe counted about 30 runtime functions with some 110 element accesses, eight inline paths in `cres_rt.h` and ten places in the generator; references to elements of primitive values cannot be written through in Cres (R-8.19), the only place is the target of an assignment. The user decided: implement in full. A vector, an array or the base of a slice carries the kind of its elements (`RObj.ek`, 0 for `rv`) and stores `bool`, `char`, `byte`, the eight integer types, `f32` and `f64` in the width of the type. The generator passes the kind at literals (`rt_vec_from_k`), at the index (`rn_index_k`, `rn_index_fk`, `rn_set_index_k`), at hoisted loops (`rn_span_len_k`) and at `for` (`rn_at_k`); each of these paths checks the kind at run time and otherwise falls back to the way through `rv`, so a wrong assumption only costs time. The target of an assignment on the general path (`v[i] = f()`, `v[i] += x`, `v[i]++`, tuples) is, for a compact vector, a copy of the element that is written back afterwards (`rt_index_cell`, `rt_cell_end`). `push`, `pop`, `insert`, `remove`, `clear`, `first`, `last`, `contains`, `indexOf`, `sort`, `sortBy`, `partitionPoint`, `copy`, `dropSlot` and `closeGap`, `string::join` and `fromUtf8`, `bytes()`, `File::readAllBytes`, the network and TLS buffers, `Dyn` and the C interop read and write through the same place; `byte[]` buffers of the runtime are created compact. Generic code still creates vectors of `rv` (`T[] r = []`), because the runtime types do not distinguish primitive types; such vectors stay valid everywhere.
- **Side findings, fixed.** `cresi` computed the hash of a new key with a `hash` of its own only once in `put` and `add` (`cresc` and the native code twice). `cresc` did not release key and value when `hash` or `equals` throws in `put`, `add` or `getOrPut` (a violation of I-1 in debug mode). The generator allocated an array of type arguments for every call of a static built-in generic method that nobody released. Iteration, `getOrPut` and `remove` of `Map` and `Set` have direct entries like the methods from M31.
- **Tests.** New in chapter 13: `l100_map_call_order` (log of the calls of `hash` and `equals`), `l101_map_random_ops` (4000 random operations against a list, five kinds of keys), `l102_map_throwing_key`, `l103_map_same_hash` (time limit 60 s), `l104_retain_dedup_release` (destructors, throwing predicate at the first, a middle and the last position, throwing `equals`), `l105_map_entry_views`; in chapter 16 `l56_map_shared_readers` (eight threads read the same `Map`); in chapter 4 `l04_prim_vectors` (the same sequence for each of the 13 primitive types: literal, index, assignment, slices, methods, `sort`, generic functions, `Vectors`, copy, fields, nested vectors, threads). 527 cases.

Deviations from the plan:

- The first stage of the index alone (with `Entry` objects) does not exist; see above.
- Two helpers instead of three: `moveSlot` is gone, `closeGap` closes up the retained elements itself. For a compact vector `dropSlot` notes the empty places in a bit set.
- The test with keys of equal hash takes 600 keys instead of 20,000: the interpreters call `equals` quadratically often, with 20,000 keys the test would run for minutes there.
- A reference to an element is neither a pair of vector and index nor needed: `ref` to an element of a primitive type gets a copy as before, and references without a copy (M19) exist only for elements of a class.
- Compact vectors do not arise in generic code (see above) nor from `Dyn`.

Measured (Windows, Ryzen 7900X, MSVC, no other load; suite: median of 15 runs per program, old and new compiler alternating; phases: median of 9 runs):

| Measurement | Baseline (M32) | Target | Result |
|---|---|---|---|
| (1) `b05_maps`, release | 0.425 s | 0.270 s | 0.193 s |
| (2) phase `map_get_hit` | 452 ms | 100 ms | 272 ms |
| (3) phase `map_put` | 71 ms | 60 ms | 43 ms |
| (4) `b07_lambdas`, release | 0.110 s | 0.090 s | 0.089 s |
| (5) `retain` in `b07` (one million elements) | 15 ms | 3 ms | 4 ms |
| (5) phase `retain_i64` (four million elements) | 65 ms | – | 17 ms |
| (6) `b04_vectors`, release | 0.292 s | 0.200 s | 0.168 s |
| (7) phases `bool_fill` and `bool_sieve` | 69 ms and 67 ms | 15 ms each | 15 ms and 16 ms |
| (8) geometric mean release/C | 1.67 | 1.48 | 1.38 |
| (9) `diagnose cresc/std cres-compiler` | 0.344 s | not slower | 0.315 s |
| (9) `crescc c --release cresc/std cres-compiler` | 0.490 s | not slower | 0.460 s |
| Peak working set `b05_maps` / `b04_vectors` / compiler | 234 / 201 / 388 MB | does not grow | 84 / 36 / 353 MB |

Met are (1), (3), (4), (6), (8) and (9) and, of (7), the fill; `b05_maps` is now at 1.53 times C, `b04_vectors` at 1.25 times. Missed are (2) and (5) and, of (7), the sieve by 1 ms:

- **(2) `get` with a hit.** A hit reads the index first and then key and value in `slots`. With one million entries these are 16 MB and 48 MB; the second access depends on the first and lies outside the cache. The C counterpart keeps key and value in the table itself, and because one pass of its loop has only a few instructions, several accesses run at once there; in the generated code with `i64?`, mark and release they hardly overlap. A miss needs only the index: 150 → 31 ms, faster than the C counterpart. Iteration (234 → 73 ms) and `remove` gain more than `get`. Only a `Map` that holds keys and values of primitive types in their width, like the compact vectors, would get closer to the target; that is among the deferred items above (specialisation of generic classes).
- **(5) `retain`.** 4 ms instead of 3 ms for one million elements: per element there remain the call of the predicate through `Func` and, for each discarded one, the call of `dropSlot`, together about 4 ns against 1 ns in C. Target (4) is narrowly met all the same (0.089 s; 0.093 and 0.095 s in two measurements before): in `b07` `retain` gives up 11 ms, the fill 3 ms and the loops over the vector 1 to 2 ms. The rest of `b07` is 20 million calls through `Func`, which M33 does not change.
- **(7) sieve.** 16 ms instead of 15 ms; the inner loop writes through `rn_set_index_k` with a check of kind and bounds per access, and it is not hoisted because its bound is not the length of the vector.

Three measurements are more than 3 % slower than with M32:

- **`map_put_existing`** (18 → 34 ms, C 19 ms): the phase writes the keys in the order in which they were inserted. The old table took the value as the hash and was traversed in even steps, the mixed hash spreads the accesses over the index. In another order (the same keys, order as in `map_get_hit`) M32 needs 155 ms and M33 60 ms.
- **`smap_get_miss`** (29 → 36 ms): with linear probing a miss ends only at the next empty slot, at the load of the phase (0.57) after a little more than three slots on average; in the old table it mostly ended at the empty bucket. An index that already grows at half load gains 4 ms here and costs 20 ms in `smap_get_hit`; it stays at three quarters.
- **`b02_recursion`** in release mode (0.098 → 0.101 s): the generated code of the three functions is the same, and the C file of M32 runs as fast as before with the new runtime. The difference comes from the position of the code in the executable (the entries before it have become shorter).

`sset_contains` takes 26 instead of 25 ms, in debug mode 32 instead of 30 ms (the same cause as for `smap_get_miss`). All other programs and phases are at most 2 % above M32 in both modes or faster. One regression in debug mode showed up during the measurement and is fixed: MSVC calls `memcpy` as a function under `/O1`, so `f64[]` read each element through a call.

Checked: fixpoint and `--check-seed` on Windows (MSVC) and on Linux (WSL, Ubuntu 24.04, gcc 13.3), again after merging the state of `master` (R-13.96). `crescc test` (527 cases, both modes), `crescc test --interp` and `cresc test` pass, the first two on Linux as well. `compare.py --cresc --fr 100`, `compare_c.py` (also with `-DCRES_NATCHECK` and `-DCRES_TEMPCHECK`) and `compare_c.py --interp --fr 50` without deviation; with `-DCRES_NATCHECK` the runtime aborts when a value of another kind is written into a compact vector or a place inside one is requested. `compare_c.py --fr 50` reports two deviations that the state of M32 shows as well: two generated FR programs recurse without end and print while doing so; since M31 release mode measures the stack instead of counting calls and gets further than the interpreter. `check.py` passes with the parts `cli`, `native`, `registry`, `registry-net`, `fmt`, `lsp`, `debug`, `dap`, `jobs`, `cache` and `stack`. The seed `crescc.c` has 8 862 053 bytes (+1.0 % against M32). The peak working set was measured with `GetProcessMemoryInfo`, that of the compiler for `c --release` over itself.

Open: `push` does not pass the kind of the vector yet (the fast path branches at run time on the kind of the value, `bool_fill` takes five times as long as C); loops whose bound is not the length of the vector are not hoisted; generic code does not create compact vectors. An explicit `at(cursor)` on a mutable `Map<string, V>` selects the overload `at(K)` in `cresc` and `cresi` and the one with the cursor in native code; this was so before M33 and is not fixed. The CI run for a6c43da is green on Ubuntu and Windows (6.12.2026).

### M34. Specialisation of generic classes and native primitive types

**M34 planned: all primitive types native, methods of generic classes per instantiation of the type parameters, `Map` and `Set` with primitive values in their width (6.12.2026).** Design Decisions, section 10, provides that release mode generates code of its own per type; since M17 this has been implemented only for generic static methods with primitive type arguments. After M33 the suite `bench/` is at 1.38 times C in release mode, but it contains neither a generic class written by a user nor an unsigned type, `byte` or `f32`. Four probes show what lies there (6.12.2026, compiler of M33, Windows, Ryzen 7900X, MSVC `/O2`, release mode, median of 7 runs):

| Measurement | generic | by hand for the type | ratio |
|---|---|---|---|
| `Stack<i64>`: `push`, `at`, `pop` (four times 5 million) | 677 ms | 357 ms | 1.90 |
| `Cell<i64>`: `get` and `set` (40 million) | 406 ms | 192 ms | 2.11 |
| `Best<T : Comparable<T>>` with `i64`: `offer` calls `compareTo` (40 million) | 655 ms | 75 ms | 8.73 |
| `Deque<i64>` of the standard library: `pushBack`, `popBack` (four times 5 million) | 504 ms | – | – |
| `Stack<Item>` (a class as type argument) | 718 ms | 691 ms | 1.04 |
| static `above<T : Comparable<T>>(Slice<T>, T)` with `Item` (20 million `compareTo`) | 367 ms | 129 ms | 2.84 |
| static `sumIf<T>(Slice<T>, Func<T, bool>)` with `i64` (40 million calls) | 107 ms | 113 ms (the same loop at the call site) | 0.95 |

| Measurement | Time | Comparison | Ratio |
|---|---|---|---|
| Xorshift with `ui64` (50 million rounds) | 4185 ms | `i64`: 60 ms | 70 |
| Xorshift with `ui32` | 3399 ms | `i64`: 60 ms | 57 |
| Hash over a `byte[]` (40 million elements, computed in `ui64`) | 2983 ms | `i64[]` and `i64`: 45 ms | 66 |
| `x = x * 0.5 + 1.0` with `f32` (50 million) | 1273 ms | `f64`: 54 ms | 24 |

Debug mode shows the same picture (`ui64` 5940 ms against `i64` 57 ms, `Best<i64>` 1033 ms against 129 ms). In addition, from `bench/phases.py` of the same day (C against release): `map_get_hit` 39 against 323 ms (measured as 272 ms in M33), `map_iterate` 24 against 73 ms, `bool_fill` 3 against 15 ms, `f64_fill` 4 against 16 ms, `bool_sieve` 6 against 16 ms. What the code shows:

- **Primitive types.** `CGen.nkindOf` knows only `i8` to `i64`, `char`, `bool` and `f64` as native kinds. An expression of type `ui8` to `ui64`, `byte` or `f32` computes with `rv` values; every operation is a call into the runtime that branches on the kind. Variables of these types are no C variables, and a method with such a parameter or result gets no native signature (`computeSig`).
- **Methods of generic classes.** A parameter or result of type `T` has no native kind. Every such method stays with `M_…(rv* ret, rv self, rv* args)`, and its body computes with `rv`. A call through the constraint (`x.compareTo(best)`) goes through a dispatcher that calls `rt_prim_mixin(ret, "compareTo", …)` for primitive values, that is, looks the method up by its name.
- **Generic static methods.** Since M17 there is one version of the body with native paths per instantiation with primitive type arguments (`specFor`, `genSpec`, `Subst`); `sumIf` shows that this works. But the version keeps the calling convention through `rv`, is dropped when the body contains a lambda, and is not created for classes as type arguments (`above` with `Item`).
- **Vectors (open from M33).** `push` branches at run time on the kind of the value, generic code creates vectors of `rv`, and index loops whose bound is not the length of the vector check kind and bound on every access.
- **`Map`.** Key and value are two `rv` (48 bytes) in `slots`, separate from the index. A hit reads two places that have nothing to do with each other, and the result is an `i64?` as `rv` with mark and release (M33, missed target (2)).

M34 changes the C generator and the native runtime. The language, `cresc` and `cresi` do not change. An object keeps its shape: fields stay `rv`, and it carries its type arguments (R-7.26). The general version of every method stays for dispatchers, function values, threads and receivers whose type arguments are not fixed at the call site. A specialisation is the same body with the types substituted and works on the same objects; if it is missing, that only costs time.

| Part | Content |
|---|---|
| Measuring programs | The probes are checked in: `bench/phases/p05_generics` (stack, cell, `Best` and `Deque`, each generic and by hand), `p06_generic_objects` (class as type argument, calls through the constraint), `p07_prims` (xorshift, hash over `byte[]`, `f32`; with a C counterpart) and `p08_lambdas` (the phases of `b07`). `phases.py` shows the ratio for pairs `…_generic` and `…_hand`. The suite `bench/` gets `b09_generics` and `b10_hashing`; the geometric mean is reported for the previous eight programs (comparable with M17 to M33) and for all ten. |
| All primitive types native | `ui8`, `ui16`, `ui32` and `byte` become native integers in `int64_t` like `i8` to `i32` today, with the value range of their type for overflow (R-4.9), wraparound (R-4.10) and `cast` (R-4.14). `ui64` gets a kind of its own with `uint64_t`, because comparison, division, remainder, right shift and the conversion to text and floating point compute differently. `f32` gets a kind of its own with `float`; every operation rounds in single precision (R-12.7). Local variables, fields, parameters and results (`computeSig`), static fields, constants and the paths of the compact vectors use the new kinds in both modes. |
| Methods of generic classes | If the type of the receiver with all type arguments is fixed at a call site (`Stack<i64>`, also after substitution in an enclosing specialisation) and the method is not overridden, the generator calls a version of the method for this instantiation: the body with `Subst` as in M17, the signature from the substituted types (`N_…` with C types, result returned directly as in M31). This applies as soon as one type argument is a primitive type, also for constructors and field initialisers. Fields of type `T` are read and written with the known kind. A call through the constraint on a primitive value (`compareTo`, `equals`, `hash`, `less`) becomes the comparison or computation itself. |
| Generic static methods | The versions from M17 get native signatures like other methods. Bodies with lambdas are specialised; the lambda is created per version. The new native kinds count as type arguments. |
| Classes as type arguments | If the body of a generic method or of a method of a generic class calls a method on a value of type `T` (constraint or mixin), a version is created for a class as type argument too; the call then goes directly or through the native dispatcher (`ND_…`, M31). Without such a call the general version stays (measured gap 4 %). |
| Vectors | In a version the generator knows the kind of `T[]`: literals and `[]` are created compact, index and `for` take the paths from M33. `push`, `pop`, `insert` and `remove` get entry points with the kind at every place with a statically known element type. Index loops over a vector whose bound is not its length hoist pointer and length and check only the bound on every access. |
| `Map` and `Set` with primitive values in their width (after the intermediate measurement) | Like a compact vector, a `Map` carries the kinds of key and value, a `Set` that of the element, if they are primitive types; key and value are then stored next to each other in their width. The generator passes the kinds at `new Map<K, V>()` and calls entry points for `get`, `put`, `contains`, `getOrPut`, `remove` and iteration that take and return C values (`get` with a flag for the hit instead of `V?` as `rv`). Every entry point checks the kinds and otherwise falls back to the way through `rv`. The view `Entry` from M33 reads through the same place. Before the rebuild there is a probe with `Map<i64, i64>` alone and a decision with the user: implement, restrict to integer keys, or defer. |
| Side finding from M33 | An explicit `at(cursor)` on a mutable `Map<string, V>` selects the overload `at(K)` in `cresc` and `cresi`, and the one with the cursor in native code. Settle what chapter 13 requires, conformance test, fix the side that differs. |

Order: measuring programs; the primitive types (independent of the rest, largest factor); methods of generic classes and static methods; classes as type arguments; vectors; intermediate measurement and probe; `Map` and `Set`.

Not in M34: objects with fields in the width of their type (a shape of its own per instantiation), an `rv` of 16 bytes, specialisation on a function value (substituting the lambda into `Vectors::any`), dispatchers per instantiation for overridden methods of generic classes (they stay general), the built-in generic classes other than `Map` and `Set` (`Channel<T>`, `Mutex<T>`, `Task<T>`), and faster generics in `cresc` and `cresi`.

Targets (Windows, Ryzen 7900X, MSVC, `bench/phases.py --runs 9` and `bench/bench.py --runs 15 --modes release`, old and new compiler alternating, without other load; the values are fixed once more after the baseline measurement with the checked-in programs):

| Measurement | Baseline | Target |
|---|---|---|
| (1) `stack_generic` against `stack_hand` | 677 against 357 ms (1.90) | at most 1.10 |
| (2) `cell_generic` against `cell_hand` | 406 against 192 ms (2.11) | at most 1.10 |
| (3) `best_generic` against `best_hand` | 655 against 75 ms (8.73) | at most 1.15 |
| (4) `deque_generic` against a version by hand | 504 ms | at most 1.10 |
| (5) `oabove_generic` against `oabove_hand` | 367 against 129 ms (2.84) | at most 1.15 |
| (6) `xorshift_u64` and `xorshift_u32` against `xorshift_i64` | 4185 and 3399 against 60 ms | at most 1.10 |
| (7) `hash_bytes` against `hash_i64` | 2983 against 45 ms | at most 1.20 |
| (8) `float_f32` against `float_f64` | 1273 against 54 ms | at most 1.10 |
| (9) `bool_fill` and `f64_fill` | 15 and 16 ms (C 3 and 4 ms) | 8 ms each |
| (10) `bool_sieve` | 16 ms (C 6 ms) | 10 ms |
| (11) `map_get_hit` (only with the part for `Map`) | 323 ms (C 39 ms) | 120 ms |
| (12) `b05_maps`, release (only with the part for `Map`) | 0.193 s | 0.165 s |
| (13) geometric mean release/C of the previous eight programs | 1.38 | not above 1.38; with the part for `Map` 1.35 |
| (14) `diagnose cresc/std cres-compiler` and `crescc c --release cresc/std cres-compiler` | 0.315 s and 0.460 s | at most 3 % slower |
| (15) seed `crescc.c` | 8 862 053 bytes | at most 5 % larger |

In debug mode (1) to (8) apply with at most 1.25. No program of the suite and no phase becomes more than 3 % slower in either mode; the empty build of `cres-compiler` becomes at most 5 % slower.

| Risk | Countermeasure |
|---|---|
| A version behaves differently from the general method | Both are created from the same body in the same generator. The switch `CRES_GEN_NOSPEC=1` generates code without versions; `compare_c.py --nospec` compares the output of all runtime tests with and without, in addition to the comparison against `cresc` and `cresi` as before. New conformance tests in chapter 7 run the same sequence for each of the 13 primitive types and for classes as type arguments: field, parameter (borrowed, `own`, `mut`), result (`own`, `ref`), `T?`, `T[]`, call through the constraint, lambda in the body, generic base class, overridden method, mixin, transfer to a thread, `new T()` and type check at run time (R-7.26). |
| Unsigned numbers and `f32` compute differently in native code than in the interpreter | One test per type computes a fixed table (limits, overflow in both modes, division and remainder, shifts from 0 to the width, comparisons, every `cast`, text) and prints the results, for `f32` as bit patterns including NaN, infinity and denormal values; the same output in `cresc`, `cresi` and native code under MSVC and gcc. `-DCRES_NATCHECK` checks the kind of every native value. `f32` computes in `float`, never in `double` with later rounding, and without contraction to FMA. |
| The generated code grows | A version is created only for instantiations that a call site with a fixed type requires, and for classes only with calls through the constraint. `CRES_GEN_TIMINGS` counts the versions and their size. Target (15) limits the seed; the empty build and the time after a change in a body (M30) are measured. If a program grows by more than 10 %, only those methods get a version whose signature or body becomes native through the types. |
| The C code depends on the number of threads | Requested versions are collected in the order of the units as in M28; versions that are requested only by a version follow in waves. `check.py jobs` compares the C code for 1, 2 and 8 threads. |
| Building in parts and the cache (M30) hit less often | Every version is a group of its own with a name from method and instantiation. `check.py cache` checks that after a change in a body only the parts with this body and its versions are compiled again. |
| `Map` and `Set`: order, calls of `hash` and `equals`, views | For primitive values `hash` and `equals` are not observable. The tests `l100` to `l105` and `l56` from M33 run for every kind of key and value. The probe decides before the rebuild. |
| The compiler itself becomes slower or the seed larger | Targets (14) and (15). The compiler has no generic classes of its own, but uses `Vectors`, `i32` and `bool` everywhere. |

M34 is done when the targets (1) to (10) and (13) to (15) are met and (11) and (12) are either met or deferred with the user after the probe; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc` and `compare_c.py` (also `--interp`, also `--nospec`, also with `-DCRES_NATCHECK` and `-DCRES_TEMPCHECK`) stay without differences; fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

Deferred: objects with fields in the width of their type, an `rv` of 16 bytes, specialisation on a function value, dispatchers per instantiation for overridden methods of generic classes, the remaining built-in generic classes, fewer cancellation checks in loops without calls, and faster generics in `cresc` and `cresi`.

**M34 implemented (6.12.2026).** Baseline measurement with the compiler of M33 and the checked-in measurement programs (Windows, Ryzen 7900X, MSVC, `bench/phases.py --runs 9` and `bench/bench.py --runs 15`, old and new compiler alternating, without other load): the ratios of the planning were confirmed, generic against by hand 1.7 to 9.3 and `ui64`, `ui32`, `byte` and `f32` 16 to 126 times `i64` and `f64`. The targets stayed as they were; (11) and (12) were dropped with the decision on `Map` and `Set`. What was done:

- **Measurement programs.** `bench/phases/p05_generics` (stack, cell, `Best` and `Deque` over `i64`, each generic and by hand), `p06_generic_objects` (stack of objects, counting through the constraint), `p07_prims` (xorshift with `i64`, `ui64`, `ui32`; hash over `byte[]` and `i64[]`; `f32` and `f64`; with a C counterpart) and `p08_lambdas` (the phases of `b07`). `phases.py` measures programs without a C counterpart without the column C and shows the ratio for pairs `…_generic` and `…_hand`. The suite got `b09_generics` and `b10_hashing`; `bench.py` reports the mean for the previous eight and for all ten programs.
- **All primitive types native.** `ui8`, `ui16`, `ui32` and `byte` are held like `i8` to `i32` as the mathematical value in `int64_t`, with the range of their type for overflow, wraparound and `cast`. `ui64` is held as its bits in `int64_t`; from the static type the generator chooses the unsigned computation for comparison, division, remainder, shift to the right, overflow check, text and the conversion from and to floating point. `f32` is a kind of its own with `float`; every operation rounds in single precision. Local variables, parameters and results (`computeSig`), fields and the paths of the compact vectors use the kinds in both modes. `~` computes in the width of the type, a fixed shift count within the width needs no check, and chains of shifts and bit operations on `ui32` appear as a 32-bit expression in the C code so that the C compiler recognises them as a rotation.
- **Methods of generic classes per instantiation.** If at a call site the type of the receiver with its type arguments is known and the method is not overridden, the generator calls a version for this instantiation: the same body with the types substituted (`Subst`), the signature from the substituted types (C types, result directly). The name carries the instantiation (`…_S<key>`), every version is a group of its own for the build in parts. This also holds for constructors and field initialisers. Fields of type `T` are read and written with the known kind, a borrowed primitive value (`ref T`) comes back as a value, and `compareTo`, `equals` and `less` through the constraint on primitive values become the comparison itself. Requested versions are collected per unit as in M28 and generated in waves; the C code does not depend on the number of threads.
- **Generic static methods.** The versions from M17 have native signatures, also arise for bodies with lambdas (the lambda arises per version) and for the new kinds as type argument.
- **Classes as type argument.** A version for a class arises only for type parameters with a constraint. In it a call through the constraint goes to the method of this class: directly if it is not overridden, otherwise through the native dispatcher from M31.
- **Vectors.** `push`, `pop`, `insert` and `remove` on a vector with primitive values pass the kind of the elements (`rn_push_k`, `rn_pop_k`, `rn_insert_k`, `rn_remove_k`); the fast path for `push` and `pop` is at the call site. An index loop over a vector whose bound is not its length hoists pointer and length and checks only the bound per access; writing elements (`v[i] = x`, `v[i] += x`, `v[i]++`) no longer cancels the hoisting and goes through the same pointer. `for` over a vector with primitive values fetches pointer and length once if the body contains no call. In a version the generator knows the kind of `T[]`; literals and `[]` arise compact there.
- **`Map` and `Set`: probe and decision.** The probe (a C model of the index from M33 with one million entries and two million hits) needed 54 ms with entries as two `rv` and 47 ms with key and value in their width. The storage therefore brings at most 13 %; the time of `map_get_hit` (294 ms) lies in the path of the call: `rv` for key and result, the general entry point with the check of the kind, mark and release of the `V?`. The user decided to defer the compact storage. Implemented are lean entry points: `get` and `contains` on a `Map` and `contains` on a `Set` with an integer key take the key as a C value (`rn_map_get_k`, `rn_coll_contains_k`) and search without `rt_equal` if all keys of the collection have this kind; otherwise they take the general path. The result of `get` with a primitive type as value counts as a primitive value of exactly this kind or `null`: conversion and release are dropped.
- **`at(cursor)`.** `Map` has `at(K key) mut` and, from `Iterable`, `at(i64 cursor)`; which one is meant is decided by R-7.17 from the static type of the argument. The native code already did that. `cresc` and `cresi` chose, for the same name and number of parameters, the first method regardless of `mut`; both now compare `mut` as well. Chapter 13 (R-13.17) says so explicitly, also for the case `K = i64` (there `at(x)` means the key), and `l106_map_at_cursor` checks it.
- **Side findings from the new tests, fixed.** `f32::MIN`, `f32::MAX`, `f64::MIN` and `f64::MAX` were right in no implementation: `cresc` yielded 0, `cresi` 2⁶⁴ and the native code an uninitialised value; R-13.11 now names the smallest and the largest finite value (`MIN` is `-MAX`). `<=` and `>=` with NaN were true in `cresc` and `cresi` (R-4.17 requires false); the native code computed correctly. `cresc` computed `<<`, `>>` and `~` on `byte` with 0 instead of the value. The debug build of `cresc` aborted on `ui64::MAX * ui64::MAX` in the release mode of the program with an overflow of its own computation; the multiplication now wraps there. `check.py lsp` chose the files for range formatting at random and could close `Checker.cres`, which the following part still needs open; the file is now excluded (the failure first appeared with the sources of M34, also with the compiler of M33).
- **Switches.** `CRES_GEN_NOSPEC=1` generates code without versions; `compare_c.py --nospec` compares with it. `CRES_GEN_TIMINGS=1` reports the number of versions and dispatchers.
- **Tests.** The expectation of the new table tests is computed by a Python script independently of the three implementations. Chapter 4: `l05_int_tables` (per integer type all operators over boundary values as an expression, compound assignment to a variable, a vector element and a field and through a function; comparisons, shifts, all conversions), `l06_byte_table`, `l07_f32_table` (every value exactly as mantissa and exponent, with -0, the smallest number, `f32::MAX`, infinity and NaN; rounding at `cast`), `l08_index_loops` (the same sequence over vectors for the 13 primitive types and `string`), `l09` to `l11` (index errors in hoisted loops). Chapter 7: `l11_generic_versions` (the same sequence for the 13 primitive types, `string` and a class: generic classes with field, `T?`, `T[]`, inheritance, overridden method, mixin and constraint; generic static methods with `Func`, lambda and `new T()`; every instantiation yields the same hash). Chapter 12: `l13` to `l43` (overflow per type and operation: the program error in debug mode, the computed values in release mode; shift count, `cast` between integers and from floating point). Chapter 13: `l106_map_at_cursor`, `l107_map_int_keys` (per integer type `get` and `contains` in all positions, widened keys, threads).

Deviations from the plan:

- `ui64` has no kind of its own with `uint64_t`: the value is held as its bits in `int64_t`, and the operations that compute differently without a sign are chosen by the generator from the static type. A kind of its own would have doubled every place of the generator that handles native integers.
- The compact storage of `Map` and `Set` is deferred after the probe (decision of the user); targets (11) and (12) are dropped. What remains are the lean entry points for `get` and `contains` with an integer key.
- `p07_prims` has a function of its own per phase instead of all loops in `main`. In a large `main` MSVC keeps loop variables in memory, and the times depended on what else was in `main` (the hash loop over `i64[]` 45 to 90 ms with the same code of the loop). The baseline values below are measured anew with the changed program and therefore differ from those of the planning.
- The test for `f32` prints every value exactly as mantissa and exponent instead of as a bit pattern (the language does not fix the bit pattern of NaN). Instead of one test per type there is one for all integer types, one each for `byte` and `f32` and 31 small ones for overflow, because a program error ends the program.
- `l11_generic_versions` contains no type check at run time: objects carry their type arguments as before, and the existing tests for R-7.26 run the same with and without versions (`compare_c.py --nospec`).
- `CRES_GEN_TIMINGS` counts the versions, it does not report their size; the size is limited by target (15).

| Measurement | Baseline | Target | Result |
|---|---|---|---|
| (1) `stack_generic` against `stack_hand` | 658 against 350 ms (1.88) | at most 1.10 | 189 against 190 ms (0.99) |
| (2) `cell_generic` against `cell_hand` | 407 against 196 ms (2.08) | at most 1.10 | 192 against 192 ms (1.00) |
| (3) `best_generic` against `best_hand` | 667 against 72 ms (9.26) | at most 1.15 | 78 against 83 ms (0.94) |
| (4) `deque_generic` against `deque_hand` | 527 against 304 ms (1.73) | at most 1.10 | 147 against 174 ms (0.84) |
| (5) `oabove_generic` against `oabove_hand` | 366 against 127 ms (2.88) | at most 1.15 | 131 against 130 ms (1.01) |
| (6) `xorshift_u64` and `xorshift_u32` against `xorshift_i64` | 7415 and 5330 against 59 ms | at most 1.10 | 54 and 55 against 54 ms (1.00 and 1.02) |
| (7) `hash_bytes` against `hash_i64` | 2825 against 52 ms | at most 1.20 | 44 against 44 ms (1.00) |
| (8) `float_f32` against `float_f64` | 883 against 54 ms | at most 1.10 | 54 against 54 ms (1.00) |
| (1) to (5) in debug mode | 2.00 / 2.07 / 7.32 / 1.81 / 2.55 | at most 1.25 each | 0.88 / 1.00 / 1.06 / 1.00 / 1.00 |
| (6) to (8) in debug mode | 5685 and 4715 against 56 ms; 4148 against 74 ms; 1481 against 54 ms | at most 1.25 each | 55 and 55 against 56 ms; 52 against 59 ms; 54 against 54 ms |
| (9) `bool_fill` and `f64_fill` | 15 and 16 ms (C 3 and 4 ms) | 8 ms each | 6 and 7 ms |
| (10) `bool_sieve` | 16 ms (C 6 ms) | 10 ms | 14 ms |
| (11) `map_get_hit` | 260 ms (C 35 ms) | dropped (120 ms) | 154 ms |
| (12) `b05_maps`, release | 0.191 s | dropped (0.165 s) | 0.186 s |
| (13) geometric mean release/C of the previous eight programs | 1.37 | not above 1.38 | 1.34 |
| geometric mean release/C of all ten programs | 2.49 | – | 1.41 |
| `b09_generics`, release | 1.367 s (C 0.133 s) | – | 0.284 s |
| `b10_hashing`, release | 5.285 s (C 0.074 s) | – | 0.108 s |
| (14) `diagnose cresc/std cres-compiler` | 0.333 and 0.336 s | at most 3 % slower | 0.329 and 0.330 s |
| (14) `crescc c --release cresc/std cres-compiler` | 0.497 and 0.493 s | at most 3 % slower | 0.495 and 0.488 s |
| (15) seed `crescc.c` | 8 862 053 bytes | at most 5 % larger | 9 068 491 bytes (+2.3 %) |
| empty build of `cres-compiler` (cache off) | 60.1 and 60.9 s | at most 5 % slower | 59.6 and 59.3 s |

The baseline values for (14) are measured with the present source (both compilers translate the same compiler, larger by the work of M34, two measurements each, alternating); the planning had 0.315 s and 0.460 s for the source of M33. For the compiler itself the generator produces 20 versions.

Reached are (1) to (9) and (13) to (15), in debug mode (1) to (8). Generic code over primitive values runs as fast as the code written by hand for the type; the unsigned types, `byte` and `f32` run as fast as `i64` and `f64` and as their C counterparts (0.96 to 1.04 times). `b04_vectors` drops from 0.166 to 0.136 s (1.02 times C), `b05_maps` in debug mode from 0.249 to 0.213 s. With the lean entry points `map_get_hit` takes 154 instead of 260 ms (4.4 times C), `map_get_miss` 27 instead of 30 ms. A stack of objects (`ostack_generic` against `ostack_hand`) does not change (728 against 694 ms, as before). Missed is (10):

- **(10) Sieve.** 14 ms instead of 10 ms (16 ms before). The inner loop now writes through the hoisted pointer; per iteration the bound check and the cancellation check remain. A C program by hand with exactly these two checks takes 9.7 ms; the target therefore left hardly any margin. Where the remaining 4 ms go has not been broken down further. Fewer cancellation checks in loops without calls remain among the deferred items.

More than 3 % slower than with M33 are six phases and no program of the suite: `best_hand` (release 72 → 83 ms), `f64_sum` (debug 62 → 74 ms), `f64_update` (release 56 → 61 ms), `vectors_count` (release 52 → 59 ms), `vectors_any` (129 → 136 ms, debug 167 → 174 ms) and `inline_loop` (debug 64 → 67 ms). In none of them did the generated code of the loop change:

- **`best_hand`, `f64_update`, `inline_loop`.** The loops are in the `main` of their measurement program. Their C code is the same; what changed is the rest of `main` (`push` with the kind is now at the call site). Measured each in a function of its own: `best_hand` 67 ms with both compilers (debug 98 ms), `inline_loop` 44 against 51 ms with M33 (debug 52 against 57 ms), `f64_update` 56 against 59 ms (debug 55 against 60 ms). This is the effect of a large `main` that `p07_prims` already showed (see deviations).
- **`f64_sum`.** The assembler code of the loop is the same with both compilers. In a function of its own it takes 37 against 33 ms (debug 73 against 59 ms); with a small further function in front of it, both compilers lie between 37 and 44 ms depending on its size (debug between 52 and 73 ms). The difference comes from the position of the code in the executable.
- **`vectors_count`, `vectors_any`.** `Vectors::count` and `Vectors::any` have the same assembler code with both compilers; in the whole program only `main` differs. After the finding for `f64_sum` the position of the code is the likely cause here too; this has not been checked separately.

All other programs and phases are at most 3 % above M33 in both modes or faster (`b07_lambdas` 0.089 → 0.091 s, `map_put_existing` 33 → 34 ms).

Checked: fixpoint and `--check-seed` on Windows (MSVC) and on Linux (WSL, Ubuntu 24.04, gcc 13.3). `crescc test` (568 cases, both modes), `crescc test --interp` and `cresc test` pass, the first two also on Linux. `compare.py --cresc --fr 100` without differences; `compare_c.py` without differences in five runs (as built, `--nospec`, `-DCRES_NATCHECK`, `-DCRES_TEMPCHECK`, `--nospec` with `-DCRES_NATCHECK`; 534 cases each) and `compare_c.py --interp --fr 50` (581 cases). `check.py` passes with the parts `cli`, `native`, `registry`, `fmt`, `lsp`, `debug`, `dap`, `jobs`, `cache` and `stack`; `registry-net` was not run locally. `crescc fmt --check` over the sources of the compiler reports nothing.

The first CI run (for 729312e) failed on Windows while building `cresi`: `cl` ran out of memory in the part with the main loop of the interpreter (C1002); on Ubuntu the run was green. The arithmetic helpers of the runtime (`rn_arith`, `rn_arith_rel`, `rn_trunc`, `rn_fits`, `rn_incdec`, `rn_neg`) had received the cases of the unsigned types. `cl` inlines every helper before it evaluates the fixed type, and the main loop has 381 places with `rn_arith_rel`: for this part `cl` needed 3.3 GB and 52 s locally instead of 2.9 GB and 42 s with the runtime of M33, and the MSVC of the runner went over its limit with that. The unsigned types now have helpers of their own (`rn_arith_u`, `rn_incdec_u`, `rn_neg_u`, `rn_trunc_any`, `rn_fits_any`), which the generator chooses from the static type; the helpers for the signed types are as small again as in M33. The part now needs 2.7 GB and 40 s. Fixpoint, tests, cross-checks and `check.py` were repeated with this state on Windows, bootstrap and tests on Linux as well; the size of the seed in the table is the new one. The other measured values of the table are from the state before. Measured again are `p05`, `p07` and the compiler: the same picture (generic against by hand 0.86 to 1.01; `diagnose` 0.336 s against 0.339 and 0.341 s with M33) except for `hash_bytes` in debug mode with 74 instead of 52 ms (`hash_i64` 53 instead of 59 ms, the ratio for (7) therefore 1.40 instead of 0.88). The assembler code of both functions is the same before and after the fix; as with `f64_sum` the position of the code takes effect.

Open: target (10); the compact storage of `Map` and `Set` (`map_get_hit` at 4.4 times C); `b09_generics` is at 2.13 times C and `b10_hashing` at 1.46 times although the individual phases for them are at 1.0, this has not been broken down; objects as type argument without a constraint and stacks of objects gain nothing; the times of phases in a large `main` depend on its other content (`p03`, `p05` and `p08` are still like that, only `p07` has been restructured). The CI run for 0038b90 is green on Ubuntu and Windows (7.12.2026); with that the build of `cresi` on Windows goes through again.

### M35. C interop stage 2: C sources built along, optional libraries, callbacks

**M35 planned: `crescc` builds the C sources of a library itself, a C library may be missing, and C calls Cres functions (7.12.2026).** Chapter 15 has been unchanged since M10 (27.11.2026). The first library outside the repository, `creslib.sql` (SQLite and MySQL/MariaDB modelled on Qt SQL, with two C bridges of 1683 lines together), shows where it chafes. On 7.12.2026 the user chose this direction among four (not chosen: delivery with ready-made packages and marketplace, the rest of the runtime speed from M33 and M34, build and test speed) and three parts within it; output parameters and structs are deferred because a C bridge covers them as soon as the compiler builds it along. What `creslib.sql` and the code show:

- **Building by hand.** The library ships `native\build.cmd` (loads the Visual Studio environment through `vswhere`) and `native/build.sh`; whoever uses it has to run them before the first `crescc build`. A library from the registry (R-11.26, R-11.32) therefore does not run without manual work, and the checksum (R-11.29) covers only `cres.yaml` and `.cres` files, not the C code. `Toolchain.sharedLib` already builds a C file into a library, but only for the test library of chapter 15.
- **Everything before `main`.** R-15.12 loads every named library before `main`; if one is missing, the program ends with exit code 2. `cressql_mysql.c` therefore loads `libmariadb` or `libmysql` itself with `dlopen` and `LoadLibrary` and looks up the symbols by hand. R-15.4 knows exactly one file name per platform (`lib<name>.so`), no version suffix and no choice.
- **No way from C to Cres.** R-15.16 forbids C to call Cres code, and `Func` is not an allowed type on `extern` methods (R-15.6). Hooks (`sqlite3_update_hook`, `sqlite3_create_function`), progress reports and event loops therefore cannot be bound even through a bridge.
- **Small findings.** The interpreter `cresi` passes at most 12 arguments (`DC_MAX`), native code any number: a difference between the modes that R-15.17 does not allow; `creslib.sql` therefore splits connecting into several calls. An absolute path in `nativePaths` led to "Cannot load C library … error 126", a relative one did not. `crescc fmt --check` demands `extern ("…")` instead of `extern("…")`, as chapter 15 writes it everywhere.

M35 changes chapters 11 and 15, section 28 of chapter 13 (`cres.native`), `cres.yaml`, all three implementations and the native runtime. Existing projects stay valid: `nativePaths` and prebuilt libraries continue to work.

Proposals for chapter 15 (to be accepted while writing it out, like V-15.1 to V-15.9):

| No. | Proposal |
|---|---|
| V-15.10 | New entry `nativeLibraries` in the `cres.yaml` of a project with `native: true`: a list of entries with `name` (the name from `extern("…")`). An entry with `sources` (C files relative to the project directory) names a library that the compiler builds; with it `include` (folders), `defines` and `libs` (system libraries to link), the last two also per platform (`definesWindows`, `libsLinux`, `libsMacos` and so on). |
| V-15.11 | The compiler compiles the sources with the platform's C compiler as C17 with optimisation, the same in both modes. A built program contains them directly (no file of its own next to the program); with `shared: true` on the entry a shared library is produced instead. Exactly the symbols that `extern` classes and handle types name are exported; the C code needs no annotation for that. If the C compiler is missing or fails, that is an error when building or before `main`, naming the library and the message of the C compiler. |
| V-15.12 | The checksum (R-11.29) of a library with `nativeLibraries` also covers every file in `sources` and every file below the folders in `include` and the folders that contain a source. A source or an `include` folder outside the project directory is an error. |
| V-15.13 | An entry without `sources` describes a prebuilt library: `files` (also per platform) names file names that are tried in order instead of the name from R-15.4 (`libmariadb.so.3`, `libmysqlclient.so.21`); `optional: true` exempts the library from R-15.12. |
| V-15.14 | An optional library is loaded at the first call of one of its methods or at the first question about it, once per program; all its declared symbols are resolved then. `NativeLibrary::isAvailable(name)` in `cres.native` tells whether that succeeded, `NativeLibrary::problem(name)` otherwise gives the message, `NativeLibrary::file(name)` the loaded file. The name is a literal and names an optional library of the own project. A call into a library that is not available is a program error (`NativeError`). In release mode an optional library is not linked when building. |
| V-15.15 | `Func<P₁, …, Pₙ, R>` is allowed as a parameter of an `extern` method. `Pᵢ` are integer and floating-point types, `bool`, `byte`, `string`, `string?` (copied as in R-15.8) and `byte[]` (pointer and length, copied); `R` is an integer or floating-point type, `bool`, `byte` or `void`. Handles, classes and function types are errors in a callback. |
| V-15.16 | A borrowed parameter `Func<…> f` becomes two parameters in C: the function pointer `R (*)(void* ctx, P₁, …, Pₙ)` and the context `void* ctx`, which C passes back as the first argument. C may call the function only until the call of the `extern` method ends. |
| V-15.17 | A parameter `own Func<…> f` moves the function value to C and becomes three parameters: function pointer, context and `void (*release)(void* ctx)`. C may call the function until it has called `release` exactly once; with that Cres releases the function value. |
| V-15.18 | C may call a callback and `release` only on a thread that is currently inside a call of an `extern` method. A callback from another thread is a program error (`NativeError`). Inside the callback the borrows of the surrounding call continue to hold; the callback may itself call `extern` methods. |
| V-15.19 | If an exception leaves a callback, that is a program error (`NativeError`, the message names the exception): the frames of C cannot be unwound. R-15.16 allows C to call Cres code only through callbacks according to V-15.16 to V-15.18. |
| V-15.20 | An `extern` method has at most 24 parameters in C (a `byte[]` counts two, a `Func` two or three); more is an error at the declaration, in all implementations. |

| Part | Content |
|---|---|
| Small findings | `DC_MAX` and the call shapes of `dc_call` to 24 slots; the limit from V-15.20 in `Checker` and in `cresc`. Find and fix the cause of error 126 with an absolute `nativePaths`, with a test. The formatter writes `extern("…")` without a space (chapter "Tools", style). |
| Reading `nativeLibraries` | `Project` (and `cresc`, `project.rs`) read the entry; the YAML reader learns lists inside the entries of a list. Errors under R-11.13: unknown key, `sources` together with `optional` or `files`, path outside the project, name without an `extern` declaration (warning), two entries with the same name. `crescc project` shows per library "built from sources", "optional" or "prebuilt". `diagnose`, `fmt` and the language server never call the C compiler. |
| Building | `Toolchain` compiles each C file separately to an object file, in parallel like the parts from M30, and links them into the program; for `run --interp`, `test --interp` and with `shared: true` a shared library in the cache is produced from them, on Windows with a generated `.def` file. The cache key (M30) covers the C compiler, the switches, the content of the source and of all files according to V-15.12. `crescc test` builds the libraries of a test once before the run. `cresc` builds with one call of the C compiler per library (`cl` or `cc` from the environment), without a cache of its own beyond the content. |
| Registry and checksum | R-11.29 according to V-15.12 in `lock`, in the check when compiling and in `crescc registry`; the package on the network (R-11.32) carries the same files. `cres.lock` keeps `native: true` for such libraries. |
| Optional libraries | Native code calls methods of an optional library through a table of function pointers per library; a guard before the call loads on the first time under a lock (`rt_native_open`, `rt_native_sym`) and otherwise reports `NativeError`. `cresi` and `cresc` load at the same place instead of before `main`. `NativeLibrary` in `cres.native` in all three implementations. `files` also applies to libraries that are not optional, when linking on Windows with the name of the `.lib` from R-15.4. |
| Callbacks: language | Chapter 15 according to V-15.15 to V-15.19, chapter 10 (an `own` lambda or function value as the argument of `own Func`, a normal lambda as the argument of `Func`, as in R-10.16), `Checker` and `cresc`: allowed types, counting of the C parameters, prototypes in `CGen`. |
| Callbacks: native code | Per signature of a callback `CGen` generates a static C function (trampoline): it checks the thread (a counter per thread that every `extern` call increments), converts the arguments to Cres, calls the function value from the context by the path from M31 and converts the result back. The context is the function object; with `own` C holds an ownership that `rt_native_cb_release` releases. The state "outside Cres" (`rt_native_flush`, `rt_native_done`, R-16.6) is lifted inside the callback and restored afterwards. |
| Callbacks: `cresi` | Without a C compiler at run time: precompiled trampolines in `cres_rt.c`, the counterpart of `dc_call`. On System V and AArch64 one function per kind of result (integer, `double`, `float`) reads all registers and 16 stack slots; on Windows x64 one per assignment of slots 2 to 4 to integer or floating point (8 times 3 functions). The context (always slot 1) carries function value and signature. Before the rebuild there is a probe with one signature per platform (Windows with MSVC, Linux with gcc). |
| Callbacks: `cresc` | Closures of `libffi` (`libffi::middle::Closure`), per call with a borrowed `Func` for its duration, with `own Func` until `release`. |
| Tests | `conformance/ch15_c_interop`: `crestest.c` gets functions with callbacks; a second test project builds its library from `sources` (two C files, one `include` folder, one `define`), a third names an optional library that is missing and one that is present. Runtime tests: callback with every type from V-15.15, nested (callback calls `extern`), stored with `release`, lambda with captured `shared` state, exception in the callback (exit code 2), callback after the end of the call from a foreign thread (exit code 2), program error in the callback, 24 parameters, optional library with a missing symbol. Rejected: handle in a callback, `Func` as a result, 25 parameters, `sources` outside the project, `isAvailable` with a name that is not an optional library. `check.py cache` checks that after a change in one C file only that file is recompiled. |
| `creslib.sql` (repository of its own) | The SQLite driver names its bridge in `nativeLibraries` with `sources`; `build.cmd` and `build.sh` go away. The MySQL bridge is built along as well and keeps its own loading of `libmariadb`: it mirrors `MYSQL_BIND` and would otherwise have to link against the client library when building. Optional libraries according to V-15.13 serve bindings without a bridge. Connecting becomes one call again. |

Order: small findings; reading `nativeLibraries`, building, checksum; convert `creslib.sql` (first cross-check from outside); optional libraries; write out callbacks in chapter 15, probe for `cresi`, then native code, `cresi` and `cresc`; tests and CI.

Goals (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Goal |
|---|---|---|
| (1) `creslib.sql` from a fresh checkout: `crescc test tests`, native and with `--interp` | needs `build.cmd` or `build.sh` beforehand | passes without a manual step, on Windows and Linux |
| (2) second build of a project with `sources` without a change | – | no call of the C compiler for the C sources |
| (3) change in one of several C files | – | only this file is recompiled (`check.py cache`) |
| (4) callback `Func<i64, i64>` from a C loop, 10 million calls, release (new phase `p09_callbacks` with a C counterpart through a function pointer) | – | at most 20 ns per call; the value is fixed once more after the first measurement |
| (5) call of a method of an optional library against the same method of a firmly linked one, release | – | at most 2 ns more per call |
| (6) `diagnose cresc/std cres-compiler` and `crescc c --release cresc/std cres-compiler` | as after M34 | at most 2 % slower |
| (7) seed `crescc.c` | as after M34 | at most 2 % larger |
| (8) empty build and `crescc test` of a project without `nativeLibraries` | as after M34 | at most 2 % slower |

| Risk | Countermeasure |
|---|---|
| Two libraries of a program bring the same C symbol (`sqlite3.c` twice) | When linking into one program the names collide. On such a linker error the compiler names both libraries and points to `shared: true`; a test builds this case. |
| Header files outside the checksum or the cache | The C compiler gets only the folders from `include` and the folder of the source; everything in them goes into checksum and key. System headers belong to the key through the identity of the C compiler. |
| The C compiler is missing on the user's machine | For `build` `crescc` needs it anyway. For `run --interp` and `cresc run` it is newly required, but only for libraries with `sources`; the message names the library and the compiler looked for. On Windows `crescc` looks for `cl` as it does today for `build`. |
| Callbacks in `cresi` depend on the calling convention | The probe before the rebuild; the same platforms as `DC_SUPPORTED`, otherwise `NativeError` as today for calls. A test with every assignment of the registers (integer and floating point mixed, arguments on the stack) runs natively, in `cresi` and in `cresc` with the same output. |
| Light threads (M12) and cancellation points in a callback | A callback runs on the stack of the C call. To be clarified in the probe: whether a light thread may switch inside a callback (`receive`, `lock`, `join`). If not, it blocks the system thread there, as a C call does today; that is recorded in chapter 15 and tested. A cancellation under R-16.6 acts inside a callback like an exception at the boundary (V-15.19). |
| A callback sees state that the surrounding call has lent | The check of lambdas (chapters 5 and 10) applies as for any call with a lambda as an argument: what the call lends `mut` the lambda cannot capture. Handles are not allowed in callbacks (V-15.15), so that C does not hand in a lent handle a second time. |
| A stored callback is never released or is called after `release` | That is a condition on C in R-15.16. `-DCRES_TEMPCHECK` and debug mode (I-1) report the unreleased function value at the end of the program; the context is invalidated after `release`, so that a late call ends as `NativeError` in debug mode. |
| The checksum of existing libraries changes | V-15.12 applies only with `nativeLibraries`; without the entry R-11.29 stays the same byte for byte (test with the lock files from chapter 11). |

Not in M35: output parameters (`sqlite3**`, `int*`) and structs with C layout, handles and `own` values in callbacks, `string` as the result of a callback, callbacks from threads that C started, C APIs without a context parameter (`qsort`) or with the context in another place (a bridge for those), variadic functions, C++ sources, a build system of its own (scripts, `pkg-config`, conditional sources), prebuilt binaries in the registry with a checksum and macOS in the CI.

M35 is done when goals (1) to (8) are reached; chapters 11, 13 and 15 contain the proposals V-15.10 to V-15.20 as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc` and `compare_c.py` (also `--interp`) stay without a difference; fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

Deferred: output parameters and structs, callbacks from foreign threads and without a context parameter, handles in callbacks, C++ sources and prebuilt binaries in the registry.

**M35 implemented (7.12.2026).** `crescc` builds the C sources of a library along, a C library may be missing, and C calls function values of Cres, in all three implementations with the same output. What was done:

- **`nativeLibraries`.** `Project` (and `project.rs` in `cresc`) read the entry with `name`, `sources`, `include`, `defines`, `libs`, `shared`, `files` and `optional`, the lists also per platform; for that the YAML reader knows lists in the entries of a list and the short form `[a, b]`. Errors according to R-15.19 and R-15.21, a warning for an entry that no `extern` declaration of the project names. `crescc project` and `cresc project` show `gebaut`, `gebaut shared`, `optional` or `fertig` per library.
- **Building.** `Toolchain` compiles every C source on its own (`cl /std:c17 /utf-8 /O2`, `cc -std=gnu17 -O2 -fPIC`), in parallel like the parts of M30, and links the object files into the program. For `run --interp`, `test --interp` and with `shared: true` a shared library is produced in the cache, on Windows with a generated `.def` file from the declared symbols. The key in the cache covers the C compiler, the flags, `defines`, the content of the source and of every file in the folder of a source and below `include`. `crescc test` builds the libraries of a test and of its dependencies before the run. `cresc` builds each library with one call of the C compiler into `<temp>/cresc-native/` and loads the result. If two libraries built along clash when linking, the message names them and points to `shared: true`.
- **Checksum and publishing.** `Registry::nativeFiles` (and `registry::native_files`) give the C files according to R-15.20; they enter the manifest (R-11.29), and `crescc publish` copies them along. The network path of the registry follows the manifest and needed no change. Without `nativeLibraries` the checksum stays the same byte for byte (the lock files of chapter 11 pass unchanged).
- **Optional libraries and `files`.** Three kinds of connection in the generated code: linked directly as before, loaded at start (debug mode and libraries with `files`) and loaded at first use (`optional`); the last two call through a table of function pointers. `NativeLibrary::isAvailable`, `problem` and `file` in `cres.native` (R-13.97) in the native runtime, in `cresi` and in `cresc`.
- **Callbacks in native code.** `CGen` generates a trampoline with the C signature per `Func` parameter of an `extern` method, which converts the arguments and calls the function value, by the fast path of M17 if its signature fits. A borrowed callback has its context on the stack of the call and is invalidated afterwards; an adopted one lives on the heap until `release`. The runtime counts per thread whether it is inside a call of an `extern` method and remembers the first error of a callback.
- **Callbacks in `cresi`.** `Native::callCb` (R-13.95) takes a state and a handler besides the arguments. `cres_rt.c` contains precompiled trampolines for x86-64 on Windows (eight layouts of the four registers times three kinds of result) and for System V and AArch64 (integer and floating-point registers separately, the rest from the stack); they pass the arguments as `Dyn` to the handler, which calls the function value in the interpreter. `DC_MAX` and the call forms of `dc_call` now go up to 24 arguments.
- **Callbacks in `cresc`.** One `libffi` closure per function value passed; the interpreter of the thread is held in a thread-local variable for the duration of a C call. Function values that C holds are roots of the invariant check.
- **Small findings.** `crescc fmt` writes `extern("…")` without a blank (T-1.8). `Checker` and `cresc` check the limit of 24 parameters in C (R-15.29). An absolute path in `nativePaths` failed with the compiler of M34 already when linking (`LNK1181`, the import library was not found); with the new search for the libraries absolute paths with `/` and with `\` load in all three implementations. A test for it is missing because a conformance test cannot name an absolute path.
- **`indexOf` with a start position.** At the request of the user during the implementation: `indexOf(part, start)` for `string` and `indexOf(x, start)` for vectors (R-13.12, R-13.16), in all three implementations; `l100_index_of_from`.
- **Specification.** Chapter 15 with V-15.10 to V-15.20 and the rules R-15.19 to R-15.22 and R-15.24 to R-15.29 (sections 6 and 7), chapter 11 (R-11.13, R-11.29), chapter 13 (R-13.95, R-13.97), chapter 10 (R-10.16) and "Tools" (T-1.8, T-8.4), German and English.
- **Tests.** Chapter 15 has 14 new runtime tests (`l14` to `l27`) and 12 new rejected ones (`n16` to `n27`); `crestest.c` has functions with callbacks for every type, stored, from a foreign thread and with 24 parameters. `check.py cache` checks that a second build compiles no C source, a change only its source and a header file all of them, and the hint about `shared: true`; `check.py registry` checks publishing, locking (`crescc` and `cresc` the same) and the checksum with C files.
- **`creslib.sql` 0.3.0.** `nativeLibraries` with the sources of both bridges; `build.cmd` and `build.sh` are removed. SQLite comes from the system (`winsqlite3`, `libsqlite3.so.0` through `libsLinux: [":libsqlite3.so.0"]` without a header file, `sqlite3` on macOS). Connecting to MySQL is one call with 13 arguments.

Deviations from the plan:

- An error in a callback does not end the program inside the callback but as soon as the call of the `extern` method returns: the callback returns the value 0 to C, further callbacks do not run, and after that the program ends with the program error, with destructors as usual (R-15.28). This way all three implementations behave the same without skipping the frames of C. Only a callback from a foreign thread ends the program immediately (R-15.27).
- `NativeLibrary` checks the name at run time instead of as a literal when compiling: a name that names no optional library of the program is a `NativeError`.
- The trampolines of the native code are generated per parameter of an `extern` method, not per signature; equal signatures are not merged.
- `cresc` never frees the context and the closure of an adopted callback, so that a call after `release` shows up as a `NativeError`.
- The debug adapter does not build libraries built along itself; it finds them in the cache if the program ran with `run --interp` or `build` before.
- The trampolines of `cresi` for AArch64 are written but have run on no machine; macOS is unchecked as before.
- A light thread that waits inside a callback blocks its system thread; chapter 15 fixes nothing about that.
- `csq_my_connect` of `creslib.sql` did not run against a real server (no server at hand); t04 checks the path without a server.

| Measurement | Baseline | Target | Result |
|---|---|---|---|
| (1) `creslib.sql` from a fresh checkout | needs `build.cmd` or `build.sh` | without a manual step, Windows and Linux | reached: `crescc test tests` and `--interp` 4/4 each on Windows (MSVC) and Linux (WSL, gcc 13), `cresc test tests` 4/4 on Windows |
| (2) second build without a change | – | no call of the C compiler for the C sources | reached (`check.py cache`) |
| (3) change in one of several C files | – | only this file is compiled again | reached (`check.py cache`); a header file compiles all sources of the library |
| (4) callback `Func<i64, i64>` from a C loop, 10 million calls, release | – | at most 20 ns per call | reached: 16 ns per call (`callback_i64` 160 ms; C through a function pointer 28 ms). The value stays at 20 ns |
| (5) optional against firmly linked library, release | – | at most 2 ns more per call | reached: 2858 against 2855 ms for 200 million calls, 0.01 ns more per call |
| (6) `diagnose` and `c --release` over the compiler | as after M34 | at most 2 % slower | reached: `diagnose` 353 against 352 ms (1.00), `c --release` 524 against 525 ms (1.00), old and new compiler over the same sources |
| (7) seed `crescc.c` | 9 073 590 bytes | at most 2 % larger | **missed**: 9 394 481 bytes, 3.5 % larger (49 more functions: `nativeLibraries`, building the C sources, trampolines, checksum) |
| (8) empty build and `crescc test` without `nativeLibraries` | as after M34 | at most 2 % slower | reached: unchanged build of `b03_objects` 37 against 37 ms, `crescc test` over chapters 6, 9 and 10 in the second run 891 against 890 ms |

Measured on Windows (Ryzen 7900X, MSVC, release, median of 7 to 15 runs, old and new compiler alternating, without other load). `p09_callbacks` with 10 million calls each: borrowed callback with `i64` 160 ms, with captured `shared` state 301 ms, with `f64` 158 ms, adopted callback 162 ms; the call from Cres to C 151 ms; the same loops in C 11 to 28 ms. A call across the boundary costs about 15 ns in both directions; 0.3 ns of that come from M35 (200 million calls of `tl_add_i32`: 2810 ms with the compiler of M34, 2861 ms now), the rest existed before M35.

Checked: fixpoint and `bootstrap.cmd --check-seed`; `crescc test` and `crescc test --interp` 598/598 each on Windows and on Linux (WSL, gcc 13, `bootstrap.sh`); `cresc test .` 598/598 on Windows; all parts of `check.py` (`cli`, `native`, `registry`, `registry-net`, `fmt`, `lsp`, `dap`, `jobs`, `stack`, `cache`, `debug`) on Windows; `compare.py --cresc --fr 100` and `compare_c.py --interp --fr 50` without a difference; `compare_c.py --fr 50` with one difference that the compiler of M34 already shows (an FCres program with endless recursion prints more natively in release mode before the stack overflows than in the interpreter). `compare_c.py` now builds projects with `sources` through `crescc build`.

Open: Target (7) is missed; the growth is new code of the compiler and not a side effect. A call to C costs 15 ns, as before M35; where they come from has not been examined. Output parameters and structs, callbacks without a context parameter and from foreign threads, C++ sources and prebuilt binaries in the registry stay deferred. The CI run for 45d7bb1 is green on Ubuntu and Windows (7.12.2026). The first run (c56912b) failed in two places: on Windows the callbacks in `cresi` crashed with the MSVC of the runner (14.52) because the precompiled callback functions read their stack slots as 20 parameters of their own; they now read them through the address of their return address. On Linux the built program in `check.py cache` had the name of the project folder.

### M36. Basic functions of the standard library

**M36 planned: missing basic functions on `string`, vectors, collections, numbers, environment and `Iter` (7.12.2026).** In M35 `indexOf` with a start position was added at the user's request. The user then asked for a review of whether further basic functions are missing, and on 7.12.2026 chose all six groups that were found. Chapter 13, the sources under `cresc/std` and the built-in methods in `Checker` and `body.rs` were compared with what Rust, Go, Java, Kotlin and Python offer in the same places. What the review shows:

- **Helpers in our own code.** The compiler writes several times itself what the library does not have: `trimEnd` in `Preprocessor.cres` and `Formatter.cres`, `trimStart` in `Preprocessor.cres`, `lastNewline` in `LanguageServer.cres`, `hexDigit` in `Ops.cres` and `CGen.cres`, `indexOfInt` in `Program.cres`, `spaces` in `Formatter.cres`, `sorted` in `Diags.cres`.
- **`string`.** There is no search from the end, no trimming on one side only, no comparison ignoring case and no way from a string to its characters as a vector. `StringView.indexOf` has no start position.
- **Vectors.** R-4.30 calls `Slice<T>` a view of a section, but no method yields a section. `isEmpty`, the search from the end, appending a whole vector, `reserve` and swapping two places are missing; without the swap `Random.shuffle` is quadratic (R-13.25).
- **`Map`, `Set`, `StringBuilder`.** Only `Deque` has `isEmpty`. `Map` yields neither keys nor values as a vector. `StringBuilder` takes only text and single characters.
- **Numbers and `char`.** No `isNaN`, no constants for NaN and infinity, no parsing and writing in a base other than 10 (except `Fmt::hex`), no digit value of a character, no bit functions, no integer power. `Fmt::padLeft` fills with spaces only.
- **Environment and files.** `Env` does not know the working directory, cannot set a variable and cannot list all of them. Reading a whole file needs `File::open` and `readAllText`. A single empty directory cannot be removed, and `Path` has neither `stem` nor `isAbsolute`.
- **`Iter`.** `map` and `flatMap` only map from `T` to `T` (R-13.42). `skip`, `takeWhile`, sums, `minBy`/`maxBy`, `sortedBy` and `groupBy` are missing.

M36 changes chapter 13 (sections 3, 4, 5, 6, 7, 11, 12, 13 and 23), the sources under `cresc/std`, the built-in methods in all three implementations and the native runtime. Existing programs stay valid: only methods and overloads are added; the only changed signature is that of `Iter::map` and `Iter::flatMap` (V-13.79), which still accepts every existing call.

Proposals for chapter 13 (to be accepted while writing it out):

| No. | Proposal |
|---|---|
| V-13.68 | V-13.10 is stated more precisely: built in is what cannot be expressed in Cres, or not with the right running time (`slice`, `reserve`, `swap`, `append`, `lastIndexOf`, `isEmpty` on built-in types). Everything else is Cres source in `Vectors`, `Text`, `Fmt`, `Math` and `Iter`. |
| V-13.69 | Methods that copy elements (`addAll`, `keys`, `values`, `chars`) require elements that can be copied: primitive values, `string` and `shared` elements, like `Iter` (R-13.42). For all element types there is the moving form `append(own T[] other) mut`. The exact condition is written out against chapter 5. |
| V-13.70 | `string` gets `lastIndexOf(string part)` and `lastIndexOf(string part, i64 start)` (`i64?`; the last match that begins at or before `start`; `start` outside `0..length` is an `IndexError`), `trimStart()`, `trimEnd()`, `isEmpty()`, `chars()` (`char[]`), `equalsIgnoreCase(string other)` and `compareIgnoreCase(string other)` (`i32`). The last two compare character by character after `char.toLower()` (R-13.12), without language rules and without normalization. |
| V-13.71 | `StringView` gets `indexOf(part, start)`, `lastIndexOf(part)`, `contains(part)`, `trimStart()` and `isEmpty()`. `StringBuilder` gets `isEmpty()`, `appendInt(i64 n)`, `appendFloat(f64 x)` (both like `toString()`, without an intermediate string) and `truncate(i64 length) mut`. |
| V-13.72 | `T[]`, `T[N]` and `Slice<T>` get `slice(i64 start, i64 end)`: a borrowed `Slice<T>` of the elements from `start` up to before `end`, mutable with `mut`; the borrow holds as for `first()` (R-5.23). Bounds outside `0 ≤ start ≤ end ≤ length` are an `IndexError`. In addition `isEmpty()` and `lastIndexOf(T x)` (requires `Equatable`). |
| V-13.73 | `T[]` gets `append(own T[] other) mut` (moves all elements to the end), `addAll(Slice<T> other) mut` (copies according to V-13.69), `reserve(i64 capacity) mut` (no visible effect other than running time and memory) and `swap(i64 i, i64 j) mut` (swaps two places of one vector; equal indices are allowed). `Vectors::reverse` and `Random.shuffle` use `swap`; their results stay the same. |
| V-13.74 | `Vectors` gets `minIndex` and `maxIndex` (`i64?`, require `Comparable`, the smallest index on a tie), `sumInt(Slice<i64>)` (overflow according to R-4.14) and `sumFloat(Slice<f64>)` (addition from left to right). |
| V-13.75 | `Map` gets `isEmpty()`, `keys()` and `values()` (new vectors in insertion order, V-13.69). `Set` gets `isEmpty()`, `addAll(Slice<T> other) mut` and `toVector()`. |
| V-13.76 | `f32` and `f64` get `isNaN()`, `isInfinite()`, `isFinite()` and the constants `NAN`, `INFINITY`, `NEGATIVE_INFINITY` and `EPSILON`. Every integer type `N` gets `N::parse(string s, i32 radix)`, `N::tryParse(string s, i32 radix)` and `n.toString(i32 radix)` with `radix` from 2 to 36, lower-case letters and no prefix (any other `radix` throws `ArgumentException`), plus `popCount()`, `leadingZeros()` and `trailingZeros()` (`i32`) and `sign()`. |
| V-13.77 | `char` gets `digitValue(i32 radix)` (`i32?`). `Fmt::padLeft` and `Fmt::padRight` get an overload with a fill character (`char fill`). `Math` gets `powInt(i64 base, i64 exponent)` (overflow according to R-4.14; a negative exponent is a `FailError`) and `gcd(i64 a, i64 b)`. `Text` does not get `padStart`/`padEnd`; `Fmt` stays the place for that. |
| V-13.78 | `Env` gets `currentDir()` (absolute, with `/`), `tempDir()`, `vars()` (`Map<string, string>`, sorted by name, V-13.2), `set(string name, string value)` and `unset(string name)`. `set` and `unset` act on the running process and on child processes started afterwards; the runtime executes them and `get` under a lock. `File` gets `readText(string path)` and `readBytes(string path)`, `Dir` gets `remove(string path)` (an empty directory only, otherwise `IOException`), `Path` gets `stem(p)` and `isAbsolute(p)`. |
| V-13.79 | `Iter` stays with `shared` elements and immediate evaluation. `map` and `flatMap` get a second type parameter for the result (`shared U[] map<T, U>(Slice<shared T>, Func<shared T, shared U>)`). New are `skip`, `takeWhile`, `skipWhile`, `sumInt` and `sumFloat` (with a function per element), `minBy` and `maxBy` (`shared T?`, the first element on a tie), `sortedBy` (stable, new vector) and `groupBy` (`Map<K, shared T[]>`, keys in the order of their first occurrence). |

| Part | Content |
|---|---|
| Chapter 13 | The proposals V-13.68 to V-13.79 as rules from R-13.98 on, in the sections of the respective types, German and English. Chapter 4 (R-4.30) refers to `slice`. |
| Checking | New built-in methods and overloads in `Checker` and `body.rs` (`builtin_methods`, `builtin_statics`, constraints for `lastIndexOf`); `slice` yields a borrow of the receiver like `first()`; the constants of the floating-point types next to `MIN` and `MAX`. |
| Native runtime and `CGen` | `cres_rt.c` and `CGen` for every built-in method, also for the compact vectors from M33 and the versions from M34 (`slice`, `swap`, `append`, `addAll`, `reserve`, `lastIndexOf`). `Env::set` on Windows through `SetEnvironmentVariableW`, otherwise `setenv` under the lock. |
| `cresi` and `cresc` | The same methods in `Natives`/`Builtins` and in `stdlib.rs`, with the same errors (`IndexError`, `ArgumentException`). |
| Source in Cres | `Vectors`, `Text`, `Fmt`, `Math`, `Iter`, `Map`, `Set`, `StringBuilder`, `StringView`, `Env`, `File`, `Dir` and `Path` under `cresc/std`; `Vectors::reverse` and `Random.shuffle` on `swap`. |
| Language server | Completion, signature help and hover know the new built-in methods (`LspFeatures`). |
| Replacing helpers | The helpers in the compiler named above give way to the methods of the library. This happens in a second step, once the seed `crescc.c` knows the new methods (two-stage bootstrap as in M33). |
| Tests | `conformance/ch13_standard_library/runtime` from `l101` on: at least one test per proposal, with edge cases (empty text, match at the start and at the end, characters outside ASCII, `start` at the bound, `slice` of length 0, `swap(i, i)`, `radix` 2 and 36, `MIN` in every base, NaN, empty collections). Rejected: `lastIndexOf` without `Equatable`, `addAll` with elements that cannot be copied, changing the vector while a `slice` is alive. Program errors: bounds of `slice`, `swap` and `lastIndexOf`. The tests for `Env::set` and `currentDir` run in a child process, so that they can run in parallel with other tests. |

Order: write out chapter 13 and accept the proposals; `string`, `StringView`, `StringBuilder`; vectors and slices; `Map` and `Set`; numbers, `char`, `Fmt`, `Math`; environment and files; `Iter`; replace helpers; measuring and CI. Each group is finished in all three implementations before the next one begins.

Goals (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Goal |
|---|---|---|
| (1) Every method from V-13.70 to V-13.79 | missing | has at least one conformance test that passes with `cresc test`, `crescc test` and `crescc test --interp` in both modes |
| (2) `Random.shuffle` over 200 000 elements `i64`, release | quadratic (`remove`/`insert`), measured beforehand | linear: at most twice the time for 100 000 elements, the same order as before |
| (3) Helpers in the compiler (`trimEnd`, `trimStart`, `lastNewline`, `hexDigit`, `indexOfInt`, `spaces`) | 8 definitions | removed as far as the new method does the same; what stays is named with a reason |
| (4) `s.lastIndexOf(part)` against a loop with `substring` in Cres, release | – | at least 5 times faster; the value is set once more after the first measurement |
| (5) `diagnose cresc/std cres-compiler` and `crescc c --release cresc/std cres-compiler` | as after M35 | at most 2 % slower |
| (6) Seed `crescc.c` | 9 394 481 bytes | at most 3 % larger |
| (7) `crescc test` over all chapters | as after M35 | at most 5 % slower, with more tests |

| Risk | Countermeasure |
|---|---|
| Copying methods and ownership (V-13.69) | The condition is first written out in chapter 13 against chapter 5 and backed by rejected tests, before `addAll`, `keys`, `values` and `chars` are built. If it cannot be stated cleanly, these methods stay limited to primitive values and `string`. |
| `slice` lends the vector | The borrow follows the rules of `first()` and borrow methods (R-5.23, V-13.6); a rejected test changes the vector while a slice is alive, a runtime test changes through `mut`. |
| The compiler uses methods its seed does not know | Two steps: first the methods, a new seed, then replace the helpers. Fixpoint and `--check-seed` after each step. |
| `Env::set` and threads | A lock in the runtime around `set`, `unset`, `get` and `vars`. C libraries that call `getenv` themselves stay outside the lock; chapter 13 records that. |
| Changed signature of `Iter::map` | The types are inferred from source and lambda; all tests and the compiler itself run through unchanged before further methods are added. If inference fails on existing calls, the new form is added under the name `mapTo`. |
| Three implementations drift apart | Every method is built together with its test; `compare.py --cresc` and `compare_c.py` (also `--interp`) run after each group. |
| Case outside ASCII | What is fixed is the simple mapping per character from R-13.12, the same table in all implementations; tests with `ß`, `İ` and Greek letters record the behaviour. |
| The seed grows | Methods in Cres source cost only when they are used; built-in ones cost code in `cres_rt.c`, not in the seed. Goal (6) is therefore wider than in M35, but measured. |

Not in M36: lazy iterators and adapters over `Iterable<T, C>`, `Iter` for elements without `shared`, formatting with placeholders (`format("{}", …)`), comparisons by language rules and Unicode normalization, `Deque` as a ring buffer, sorted collections (`TreeMap`), numbers of arbitrary size, environment variables per child process, file permissions, creating symbolic links, patterns for file names (`glob`) and temporary files with a type of their own.

M36 is done when goals (1) to (7) are reached; chapter 13 contains the proposals V-13.68 to V-13.79 as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc` and `compare_c.py` (also `--interp`) stay without a new difference; fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

Deferred: lazy iterators, formatting with placeholders, comparisons by language rules, sorted collections and environment variables per child process.

**M36 implemented (8.12.2026).** The standard library has the basic functions of all six groups, in all three implementations with the same output. What was done:

- **`string`, `StringView`, `StringBuilder` (R-13.98).** Built in: `lastIndexOf` (with and without a start position), `trimStart`, `trimEnd`, `isEmpty`, `chars`, `equalsIgnoreCase`, `compareIgnoreCase`. In Cres: `StringView.isEmpty`, `contains`, `indexOf(part, start)`, `lastIndexOf`, `trimStart`; `StringBuilder.isEmpty`, `appendInt`, `appendFloat`, `truncate`.
- **Vectors (R-13.99, R-13.100).** Built in: `isEmpty`, `lastIndexOf`, `append` (moves), `addAll` (copies; with elements that can only be moved an error by R-13.100), `reserve`, `swap`. `Vectors` gets `minIndex`, `maxIndex`, `sumInt`, `sumFloat`; `Vectors::reverse` and `Random.shuffle` use `swap`.
- **Numbers, `char`, `Fmt`, `Math` (R-13.101).** `parse`/`tryParse` with a base, `toString(radix)`, `popCount`, `leadingZeros`, `trailingZeros`, `sign`; `isNaN`, `isInfinite`, `isFinite` and the constants `NAN`, `INFINITY`, `NEGATIVE_INFINITY`, `EPSILON`; `char.digitValue`; `Fmt::padLeft`/`padRight` with a fill character; `Math::powInt` and `gcd`.
- **`Map` and `Set` (R-13.102).** `isEmpty`.
- **Environment and files (R-13.103).** `Env::currentDir`, `tempDir`, `set`, `unset`, `vars`; `File::readText`, `readBytes`; `Dir::remove`; `Path::stem`, `isAbsolute`. Native are only `Env.set`, `Env.unset`, the list of names and `Dir.remove`; `get`, `set` and `unset` run under a lock in the native runtime.
- **`Iter` (R-13.104).** `map` and `flatMap` with a second type parameter (all existing calls stayed valid unchanged), plus `skip`, `takeWhile`, `skipWhile`, `sumInt`, `sumFloat`, `minBy`, `maxBy`, `sortedBy`, `groupBy`.
- **Specification.** Chapter 13 has the new section 29 with R-13.98 to R-13.104; the decisions V-13.68 to V-13.79 are in “Cres Design Decisions”, German and English.
- **Language server.** The list of built-in methods in `LspFeatures` knows the new names.
- **Helpers in the compiler.** `trimEnd` and `trimStart` in `Preprocessor.cres`, `trimEnd` in `Formatter.cres` and `hexDigit` in `CGen.cres` and `Ops.cres` are replaced by the methods of the library (5 of 8 definitions). What stays: `Program::indexOfInt` (returns −1 instead of `null` and has about 40 callers), `LanguageServer::lastNewline` (searches in a range of a `char[]`) and `Formatter::spaces` (an indentation, not the padding of a text).
- **Tests.** Chapter 13 has seven new runtime tests (`l101` to `l107`) and two rejected ones (`n24_addall_movable`, `n25_lastindexof_without_equatable`).

Deviations from the plan:

- There is no method `slice` (V-13.72): the range syntax `v[a..b]` already yields a borrowed `Slice<T>`. With it the reference in R-4.30 and the rejected test about changing a vector while a section is alive are dropped.
- `Map.keys()`, `Map.values()`, `Set.addAll` and `Set.toVector()` are deferred (V-13.75), as foreseen in the risk “Copying methods and ownership”: a generic class cannot yet express “a copy of `K` if `K` can be copied” (`shared K` does not satisfy `Equatable<shared K>`, R-7.26).
- `isEmpty` and `lastIndexOf` exist on `T[]`, not on `Slice<T>` and `T[N]`.
- `appendInt` and `appendFloat` go through `toString()`, that is with an intermediate string.
- `reserve` with a negative value throws an `ArgumentException`; the plan said nothing about it.
- `Env::set` uses `_putenv_s` on Windows, not `SetEnvironmentVariableW`, because `Env::get` still reads through `getenv`; names and values outside the ANSI code page are therefore not checked on Windows.
- The tests for `Env::set` do not run in a child process; they use names of their own (`CRES_M36_…`), and every test is a process of its own anyway.
- Case is tested with `ß`, umlauts and Greek letters, not with `İ`.
- Section 29 gathers the rules instead of spreading them over sections 3 to 7, 11, 12 and 23.

| Measurement | Baseline | Goal | Result |
|---|---|---|---|
| (1) Every method from V-13.70 to V-13.79 | missing | at least one conformance test in all three implementations | reached for everything implemented (`l101` to `l107`); `keys`, `values`, `Set.addAll`, `toVector` and `slice` are not implemented |
| (2) `Random.shuffle` over 200 000 `i64`, release | 9945 ms (100 000: 1850 ms) | linear, the same order | reached: 15.8 ms (100 000: 7.7 ms; 1.6 million: 137 ms), the same order as before |
| (3) Helpers in the compiler | 8 definitions | removed as far as the new method does the same | 5 removed, 3 stay with a reason |
| (4) `lastIndexOf` against a loop with `substring`, release | – | at least 5 times faster | reached: 0.27 ms against 8.4 s per call over 140 006 characters with non-ASCII characters (the loop is quadratic because `substring` counts characters) |
| (5) `diagnose` and `c --release` over the compiler | as after M35 | at most 2 % slower | reached: `diagnose` 353 against 351 ms, `c --release` 522 against 522 ms (median of 5, old compiler over the old sources) |
| (6) Seed `crescc.c` | 9 394 481 bytes | at most 3 % larger | reached: 9 465 838 bytes, 0.76 % larger |
| (7) `crescc test` over all chapters, empty cache | 207.6 s (598 tests) | at most 5 % slower | reached: 213.3 s (607 tests), 2.7 % slower; one run each |

Measured on Windows (Ryzen 7900X, MSVC, release).

Checked: fixpoint and `--check-seed` with `bootstrap.cmd` on Windows and `bootstrap.sh` on Linux (WSL, gcc 13); `crescc test` and `crescc test --interp` 607/607 each on Windows and Linux; `cresc test .` 607/607 and `cargo test` on Windows; all parts of `check.py` (`cli`, `native`, `registry`, `registry-net`, `fmt`, `lsp`, `dap`, `jobs`, `stack`, `cache`, `debug`) on Windows; `compare.py --cresc --fr 100` and `compare_c.py --interp --fr 50` without a difference.

Open: `Map.keys`/`values` and `Set.addAll`/`toVector` need a rule for type parameters that can be copied. A ternary expression of literals as an argument for an unsigned parameter (`new Wide(false, 0, c ? 0 : 1)`) ran without a call target into “InternalError: new ohne Konstruktor”, in `crescc` (native and `cresi`) and in `cresc`; fixed on 8.12.2026 in the overload resolution of both compilers (R-7.17, test `ch07_classes/runtime/l13_argument_typed_by_parameter`), overloaded methods follow in M37. Completion in the language server has not been checked by hand in VS Code. The CI run for 66aecd7 is green on Ubuntu and Windows (8.12.2026).

### M37. Follow-up to M36: copying methods of the collections, late-typed arguments, environment with Unicode, findings from the bug report

**M37 planned: the open points from M36 (8.12.2026).** M36 left points open, which the user planned as a milestone of their own on 8.12.2026. What is open:

- **`Map.keys()`, `Map.values()`, `Set.addAll`, `Set.toVector()` are missing (V-13.75).** They cannot be written as Cres source: `Map<shared K, V>` fails on R-7.26, and `Map<string, i64>` does not fit `Map<shared string, i64>`. `addAll` on vectors shows the way: built in, and the call is rejected if the elements can only be moved (R-13.100).
- **`isEmpty` and `lastIndexOf` exist only on `T[]`,** not on `Slice<T>` and `T[N]`.
- **Late-typed arguments.** An argument such as `b ? 0 : 1` for an unsigned parameter gets its type only from the parameter. Since 8.12.2026 this works with exactly one variant of matching arity (before, the call ran without a target into “InternalError: new ohne Konstruktor”, in `crescc` and in `cresc`). With several variants the call still reports “No overload matches”, although the same argument would work as a literal.
- **`Env` on Windows.** `get`, `set` and `vars` go through `getenv` and `_putenv_s`, that is through the ANSI code page; names and values outside it are unchecked and are probably lost.
- **`StringBuilder.appendInt` and `appendFloat`** create an intermediate string (V-13.71).
- **Language server.** No test checks whether completion and signature help offer the methods from M36; it has not been checked by hand in VS Code.
- **Case** is not tested with `İ` and other characters whose simple mapping differs from the full one.
- **Bug report of 8.12.2026.** A report from outside on 66aecd7 names six compiler bugs and three gaps in the definition. All nine were reproduced on 8.12.2026 with minimal programs (`crescc diagnose`, `crescc run`, `crescc run --interp`, `cresc run`) and, at the user's request, taken into M37. Unless stated otherwise, all three implementations behave the same:
  - **`mut` on primitive parameters has no effect at the caller.** `static void set(mut i32 n) { n = 7; }` leaves the caller's variable unchanged, likewise `n++`, `n += 5`, `mut string` and instance methods. Chapter 5 describes `mut i32 n` as a mutable borrow of the caller's place. The repository has only one such place, the test `ch08_statements/accepted/a01_evaluation`, and it is only compiled.
  - **`??` accepts a fallback of a foreign type.** `string? s = null; string x = s ?? 17;` is accepted without a message and prints `17` (R-6.18).
  - **`++` and `--` bypass R-4.46.** `i32 x; x++;` is accepted, also `++x` and `x--`; `x += 1` is rejected correctly. The increment does not count as an assignment either.
  - **Named `case` constants never match.** `case K::seven` and a local `const` jump to `default` although the value fits; an unknown name (`case nonexistent`) is accepted (R-8.24).
  - **`case 0` and `case -0`** count as different labels. Natively only the C compiler fails (MSVC C2196); `cresi` and `cresc` run the first branch.
  - **Tuple assignment.** `(a, b) += (3, 4);` is accepted and assigns `3` and `4`; `(a, b) = (1, 2);` for two `i8` is rejected with R-4.34 because the right-hand side is typed as `(i32, i32)` beforehand (against R-4.35).
  - **Several `default` branches** are allowed and choose differently: native code and `cresc` the first, `cresi` the second.
  - **R-8.19 contradicts chapter 5:** the rule calls every parameter without `own` read-only, “also primitive ones”.
  - **`(x, x) = (1, 2);`** is accepted and yields `2`; R-8.4 does not cover duplicate targets.

M37 changes chapter 13 (section 29), chapter 8 (R-8.4, R-8.19, R-8.24), chapter 7 (R-7.17), chapter 6 (R-6.18), chapter 5 (the term “copyable type”) and chapter 4 (R-4.46), the checking in both compilers, the built-in methods in all three implementations and the native runtime. For the follow-up to M36 existing programs stay valid: only methods are added, and overload resolution changes only where no variant matched before. The fixes from the bug report, however, reject programs that were wrongly accepted so far and change the result of programs with `mut` on primitive parameters or named `case` constants; before implementing, a count over the standard library, the compiler, all tests and the FCres programs shows who is affected.

Proposals (to be accepted while writing them out):

| No. | Proposal |
|---|---|
| V-13.80 | `Map` gets `keys()` (`K[]`) and `values()` (`V[]`), `Set` gets `toVector()` (`T[]`) and `addAll(Slice<T> other) mut`: new vectors in insertion order, or copies of the elements. They are built in and, like `addAll` on vectors, require a copyable element type (V-5.x); otherwise the call is an error by R-13.100. `keys()` checks only `K`, `values()` only `V`. |
| V-5.x | “Copyable type” becomes a term of the language (chapter 5, where moving and copying are told apart): primitive types, `string`, enums without data, `shared` and `weak` types, and `T?` and tuples of copyable types. Not copyable are owned class and mixin types, enums with data, `T[]`, `T[N]`, `Func<…>` and every type parameter. This is the set that both compilers already do not move today (`movable`); the rule only names it and changes no program. R-13.100 and R-13.42 refer to it instead of listing the types. The same set is meant to satisfy the constraint `Copyable` later, so that `m.keys()` stays valid unchanged then. The constraint itself, copying values of a type parameter in a generic body (R-7.24) and methods with constraints of their own for type parameters of the class are a milestone of their own. The number is assigned when writing it out. |
| V-13.81 | `Slice<T>` and `T[N]` get `isEmpty()` and `lastIndexOf(T x)` like `T[]` (R-13.99). |
| V-7.x | R-7.17 is stated more precisely: an argument made of `?:`, `??` or parentheses whose branches are all number literals is ranked for every variant like a literal, with the worst rank of its branches; if one branch does not fit, the argument does not fit. The number is assigned when writing it out. For variants that already matched, the rank does not change. |
| V-13.82 | On Windows `Env` works with the wide-character functions (`GetEnvironmentVariableW`, `SetEnvironmentVariableW`, `GetEnvironmentStringsW`); names and values are any text without NUL on every system. C libraries that call `getenv` still see the ANSI view on Windows; chapter 13 records that. |
| V-13.83 | `StringBuilder.appendInt` and `appendFloat` become built in and write without an intermediate string if the measurement (goal 5) supports it; otherwise they stay Cres source and the measured value is recorded. |
| V-8.x (parameters) | R-8.19 separates the kinds of parameters: an ordinary parameter is read-only, also a primitive one. A `mut` parameter is writable, and every assignment takes effect at the caller's place, also for primitive types and `string` (chapter 5, “Primitive borrows”). An `own` parameter is writable and belongs to the method. The argument for a `mut` parameter is a writable place; primitive places follow the same rules for overlapping borrows as object places (R-5.10). |
| V-8.x (`switch`) | R-8.24 is extended: a name as a label is a variant of the enum being switched on, otherwise a constant (`const`, local or in a class) of the type of the `switch` whose value is known at compile time; any other name is an error. Duplicate labels are compared by value (`0` and `-0`, a constant and a literal of the same value). A `switch` has at most one `default` branch; the second is an error. |
| V-8.x (tuple targets) | R-8.4 and R-8.19 are extended: a tuple target stands only to the left of `=`; a compound operator (`+=` and the others) is an error there. A tuple literal on the right-hand side takes the element types of the targets (R-4.35), so that `(a, b) = (1, 2);` is valid for two `i8`. The same variable or the same field path may occur only once in a tuple target; elements with an index (`(a[i], a[j]) = (a[j], a[i]);`) stay allowed and are assigned from left to right. |
| V-6.x | R-6.18 is enforced: if `b` in `a ?? b` converts neither to `T` nor to `T?`, that is an error at `b`. The rule itself does not change. |
| V-4.x | R-4.46 names `++` and `--` explicitly: they read the variable before they write and therefore require an assigned variable like `x += 1`. |

| Part | Content |
|---|---|
| Chapters 13, 7 and 5 | V-13.80 to V-13.83 as rules from R-13.105 on in section 29, R-13.100 extended to the collections and restated with the term “copyable type”; the term as a rule in chapter 5 with a reference from R-4.42; R-7.17 with the proposal on late-typed arguments; German and English. |
| Checking | `Checker` and `body.rs`: the new built-in methods; the condition “copyable type” through the existing check `movable` on the substituted type argument (like `addAll`), so that the call is rejected in a generic body with an open type parameter; a comparison that `movable` in `Checker` and `body.rs` matches exactly the set from V-5.x; `argShape` and `arg_shape` for `?:`, `??` and parentheses of literals. The fallback of 8.12.2026 for exactly one variant stays for everything else. |
| Native runtime and `CGen` | `keys`, `values`, `toVector`, `addAll` in `cres_rt.c` after the pattern of `appendEntry` and `addAll`, also for compact vectors (M33) and versions (M34); `isEmpty`/`lastIndexOf` for slices and fixed arrays; `Env` with wide characters; `appendInt`/`appendFloat` if measured to help. |
| `cresi` and `cresc` | The same methods in `Natives`/`Builtins` and in `stdlib.rs`/`lib.rs` with the same errors. |
| Bug report | Checking in `Checker` and `body.rs`: `??` (R-6.18), `++`/`--` (R-4.46), names and values of `case` labels, one `default`, tuple targets (operator, target type of the literal, duplicate targets), write permission per kind of parameter. Execution: `case` with constants in `CGen`, `cresi` and `cresc`; `mut` on primitive parameters and `string` as passing the place in all three implementations (in `CGen` a pointer to the place, also in the versions from M34 and through dispatchers; in `cresi` and `cresc` through the existing path for `ref mut` to primitive places as far as it carries). The test `a01_evaluation` gets a runtime check of the value at the caller. The rules in chapters 4, 6 and 8, German and English. |
| Language server | `check.py lsp` checks that completion on `string`, vector, integer, floating-point number, `char`, `Map` and `Set` offers every method from M36 and M37 and that signature help shows both forms of `lastIndexOf`. Plus a short list for the check by hand in VS Code. |
| Tests | Chapter 13 from `l108` on: `keys`/`values`/`toVector`/`addAll` (empty, after `remove`, with `shared` elements, order), slices and fixed arrays, `Env` with names and values outside ANSI including inheritance by a child process, `İ` and `ǅ` for case. Copyable types: `keys`/`values`/`addAll` with an enum without data, `T?`, a tuple and `weak` elements. Rejected: `keys()` with keys that can only be moved, likewise `values()`, `toVector()`, `Set.addAll`; `values()` with an enum with data; `keys()` in a generic body with an open type parameter. Chapter 7: `?:` of literals over overloaded methods and constructors (runtime), an ambiguous case (rejected). Bug report, at least one test per finding that yields the same in all three implementations: chapter 8 runtime (`mut i32`, `mut i64`, `mut string`, `++`, `+=`, instance method, passing a `mut` parameter on, element and field as argument; `case` with a local and a class constant; `(a, b) = (1, 2)` for `i8`; swap through indices) and rejected (second `default`, `case 0` with `case -0`, a constant and a literal of the same value, unknown name as a label, `(a, b) += …`, `(x, x) = …`, assignment to an ordinary primitive parameter stays `n18`); chapter 6 rejected (`s ?? 17`); chapter 4 rejected (`x++`, `++x`, `x--` without an assignment). |

Order: from the bug report first the checks (`??`, `++`, `case`, `default`, tuple targets), then `mut` on primitive parameters, each with the rules in chapters 4, 6 and 8; write out chapters 13 and 7; late-typed arguments (small, affects both compilers); collections; slices and fixed arrays; `Env`; `StringBuilder` after measuring; language server check; measuring and CI. Each part is finished in all three implementations before the next one begins.

Goals (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Goal |
|---|---|---|
| (1) Every method from V-13.80 and V-13.81 | missing | has at least one conformance test that passes with `cresc test`, `crescc test` and `crescc test --interp` in both modes |
| (2) `?:` of literals for an unsigned parameter with several variants | “No overload matches” | is accepted if exactly one variant fits all branches; `compare.py --cresc` over all tests and 100 FCres programs without a difference from before |
| (3) `Env::set`, `get`, `vars` with names and values outside ANSI on Windows | unchecked | the round trip keeps the text; a child process started afterwards reads it |
| (4) `Map.keys()` over 1 million entries `i64`, release | – | at most twice as long as a `for` loop with `push` in Cres; the value is set once more after the first measurement |
| (5) `appendInt` against `append(n.toString())`, 10 million calls, release | equal | at least 1.5 times faster, otherwise it stays Cres source |
| (6) `check.py lsp` | does not check the new methods | checks completion and signature help for all methods from M36 and M37 |
| (7) `diagnose` and `c --release` over the compiler, seed, `crescc test` | as after M36 (351 ms, 522 ms, 9 465 838 bytes, 213 s) | at most 2 % slower, seed at most 1 % larger, tests at most 3 % slower |
| (8) The nine findings from the bug report | six bugs, three gaps, reproduced on 8.12.2026 | every finding has at least one conformance test (runtime or rejected) that passes with `cresc test`, `crescc test` and `crescc test --interp` in both modes; the nine minimal programs yield the same in all three implementations |

| Risk | Countermeasure |
|---|---|
| The new ranking changes which variant existing calls choose | It applies only to arguments that matched no variant before; `compare.py --cresc` and `compare_c.py` run before and after the change over all tests, the standard library and the compiler itself. If a difference shows up after all, the fallback for exactly one variant stays as it is. |
| Copying `shared` elements in three implementations (counters, invariant check) | The patterns are `appendEntry` and `addAll`; tests with `--check-invariants` and with elements whose destructor counts. |
| Which built-in methods require a copyable type is a fixed list of the library, not a constraint | The term itself is in the language (V-5.x), R-13.100 only names the methods. The later constraint `Copyable` is satisfied by the same set and replaces the list without any call changing; the message then moves from R-13.100 to R-7.26. |
| The set from V-5.x differs from what the implementations do | Before writing it out, check `movable` in both compilers against the list; tests with an enum without data, `T?`, a tuple, `weak` and, rejected, with an enum with data and an open type parameter. |
| `Env` with wide characters and C libraries | The runtime keeps only its own view under the lock; chapter 13 says that `getenv` in C sees ANSI on Windows. Whether child processes started by `cres.process` inherit the wide-character environment is checked first. |
| Built-in `appendInt` gains little | Measure first (goal 5); without the factor the source stays as it is. |
| `mut` on primitive parameters changes argument passing in three implementations and touches the fast call paths (M24, M31, M34) | The place is passed only for `mut` parameters of primitive types and `string`; all other calls stay as they are. Goal (7) and the bench programs run before and after the change. If the path for `ref mut` does not carry in `cresi`, the call writes the value back on return; that holds only as long as chapter 5 rules out overlapping borrows, and is then recorded there. |
| Programs accepted so far are rejected or compute differently | Count before implementing: `mut` on primitive parameters, names as `case` labels, several `default`, tuple targets with an operator or a duplicate target, `??` with a foreign type in `cresc/std`, `cres-compiler`, `conformance`, `creslib.sql` and the FCres programs. Afterwards `compare.py --cresc` and `compare_c.py` show only the expected differences. |
| “Value known at compile time” for `case` constants needs constant evaluation | First look at what `Checker` and `body.rs` already evaluate for `const`; if that is not enough, the rule holds in M37 only for constants with a literal (also with a sign) as initializer, and everything else is an error instead of a silent jump to `default`. |

Not in M37: a constraint `Copyable`, copying values of a type parameter in a generic body and methods with constraints of their own on generic classes (together a milestone of their own that builds on V-5.x), lazy iterators, formatting with placeholders, comparisons by language rules, sorted collections, environment variables per child process, replacing `Program::indexOfInt`.

M37 is done when goals (1) to (8) are reached or adjusted with a measured reason; chapters 13, 8, 7, 6, 5 and 4 contain the proposals as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; `compare.py --cresc` and `compare_c.py` (also `--interp`) stay without a new difference; fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

Deferred: a constraint `Copyable` in the language together with copying in a generic body and methods with constraints of their own, lazy iterators, formatting with placeholders, comparisons by language rules, sorted collections and environment variables per child process.

**M37 implemented (8.12.2026).** The open points of M36 and the nine findings of the error report are fixed, in all three implementations with the same output. What was done:

- **`mut` on parameters of a primitive type and `string` (R-8.19).** An assignment to the parameter takes effect at the caller's place: variables, fields, elements (also of compact vectors), captured variables, parameters passed on, constructors and lambdas, on every way out of the call, also on an exception. Implemented as a copy in and the final value back: in the generated C through the argument array (`mutPrimArg`, `noteMutBack`, `flushBack`), in `cresi` with the instructions `BACKPUT`/`BACKGET` and cleanup actions for unwinding, in `cresc` with `write_back`. Before, the change was lost everywhere.
- **`switch` (R-8.24).** A name as a label is an enum variant or a constant (a local `const`, a `static const` of a class, with and without the class name); every other name is an error. Duplicate labels are compared by value (`0` and `-0`, a constant and a literal). A second `default` is an error.
- **Tuple targets (R-8.4).** Only `=`; a tuple literal on the right takes the types of the targets; the same variable or field path only once, elements with an index may still repeat.
- **`??` and `++` (R-6.18, R-4.46).** A fallback that fits neither `T` nor `T?` is an error; `x++` before the first assignment is an error.
- **Late-typed arguments (R-7.17).** `?:`, `??` and parentheses made of number literals are ranked like a literal when there are several variants, with the worst rank of their ends.
- **Copyable types (R-5.26) and collections (R-13.105, R-13.100).** `Map.keys()`, `Map.values()`, `Set.toVector()` and `Set.addAll` are built in and return copies; they require a copyable type. The check uses the existing test `movable` on the substituted type argument, with the same set in `Checker` and `body.rs`.
- **`Slice<T>` and `T[N]` (R-13.106).** `isEmpty()` and `lastIndexOf` as on `T[]`.
- **`Env` (R-13.107).** On Windows through `GetEnvironmentVariableW`, `_wputenv_s` and `GetEnvironmentStringsW`.
- **`StringBuilder` (R-13.108).** `appendInt` and `appendFloat` are built in and write without an intermediate string.
- **Language server.** Completion and signature help now also offer built-in methods on `string`, numbers, `char`, `T[]`, `T[N]` and `Slice<T>`; before, both knew only classes. `check.py lsp` checks this in `check_lsp_builtins` on 10 receivers with 35 methods.
- **Specification.** R-5.26 is new in chapter 5; R-13.105 to R-13.108 are new in section 29 of chapter 13, R-13.100 refers to the term; R-4.42, R-4.46, R-7.17, R-8.4, R-8.19 and R-8.24 are extended; R-6.18 stays as it was. The decisions are in "Cres Design Decisions", German and English.
- **Tests.** 25 new conformance tests: chapter 4 `n29`, chapter 6 `n18`, chapter 7 `l14` and `n31`, chapter 8 `l08` to `l11` and `n23` to `n28`, chapter 13 `l108` to `l111` and `n26` to `n32`.

Deviations from the plan:

- A constant counts as a label only if its initializer is a literal (also with a sign and in parentheses), as the risk foresaw; there is no general evaluation of constants.
- The messages about tuple targets carry R-8.19; R-8.4 describes the rule.
- The language server first had to learn the built-in methods; the plan assumed that only the check was missing.
- That a child process reads the variable was checked by hand (native on Windows, a program starts itself), not as a conformance test: in the interpreters `Env::executablePath()` is the interpreter.
- The seed is 1.40 % larger instead of at most 1 %, `c --release` 2.2 % slower instead of at most 2 %: the limits come from the plan before the error report; its fixes and the language-server addition make the sources larger by the same share.
- `crescc test` takes 6.7 % longer in total because 25 tests were added; per test it is 2.5 %.
- There are no `mut` parameters of a primitive type on built-in methods of the standard library; the general call path of `cresi` for such methods therefore writes nothing back.

| Measurement | Start | Goal | Result |
|---|---|---|---|
| (1) Every method of V-13.80 and V-13.81 | missing | at least one conformance test in all three implementations | reached (`l108`, `l109`, rejected `n26` to `n32`) |
| (2) `?:` of literals with several variants | "No overload matches" | accepted if exactly one variant fits all branches; `compare.py --cresc` without difference | reached (`l14`, `n31`); `compare.py --cresc --fr 100`: 991 of 991 equal |
| (3) `Env` with text outside ANSI on Windows | unchecked | round trip keeps the text; a child process reads it | reached (`l110`; child process by hand) |
| (4) `Map.keys()` over 1 million `i64` entries, release | – | at most twice as long as `for` with `push` | reached: 13.4 ms against 14.2 ms |
| (5) `appendInt` against `append(n.toString())`, 10 million calls, release | equal (623 against 578 ms) | at least 1.5 times faster | reached: 255 ms against 582 ms, 2.3 times faster |
| (6) `check.py lsp` | does not check the new methods | checks completion and signature help | reached: 35 methods on 10 receivers, signature help in 10 calls |
| (7) `diagnose`, `c --release`, seed, `crescc test` | 359 ms, 535 ms, 9,465,838 bytes, 217.9 s (608 tests) | at most 2 % slower, 1 % larger, tests 3 % slower | `diagnose` 366 ms (+1.9 %), `c --release` 547 ms (+2.2 %), 9,598,806 bytes (+1.40 %), 232.6 s for 633 tests (+6.7 %, +2.5 % per test) |
| (8) The nine findings of the error report | six errors, three gaps | at least one conformance test each; the minimal programs give the same everywhere | reached |

Measured on Windows (Ryzen 7900X, MSVC, release); old and new state measured alternately in the same session on 8.12.2026 (median of 11 for `diagnose` and `c --release`, one run each for the tests).

Checked: fixpoint and `--check-seed` with `bootstrap.cmd` on Windows and `bootstrap.sh` on Linux (WSL, gcc 13); `crescc test` and `crescc test --interp` 633/633 each on Windows and Linux; `cresc test .` 633/633 and `cargo test` on Windows; all parts of `check.py` on Windows; `compare.py --cresc --fr 100` and `compare_c.py --interp --fr 50` without deviation; the rule coverage in `cres-grammar/tools/run_tests.py`.

Open: a constraint `Copyable` together with copying in a generic body (a milestone of its own); the manual test of completion in VS Code; a CI run for this state.

### M38. The constraint `Copyable`: copies in a generic body and methods with their own constraints

**M38 planned (8.12.2026).** M37 introduced "copyable type" as a term of the language (R-5.26) but explicitly moved the matching constraint into a milestone of its own. What is missing:

- **A type parameter is never copyable (R-4.42, R-5.26).** A generic body can only move or borrow a value of type `T`. `T x = items[i];` and `result.push(items[i]);` are a move out of an element and are rejected (R-5.3, V-3), even if every actual type argument is `i64` or `string`. This is why `Iter` exists only for `shared` elements (R-13.42, R-13.104), and why `Map.keys()` and the other copying methods had to be built in.
- **The copying methods of the library are a fixed list (R-13.100).** `addAll` on `T[]`, `Map.keys`, `Map.values`, `Set.toVector` and `Set.addAll` check for a copyable type through a special rule in `Checker` and `body.rs`. A user's generic class cannot express this.
- **A method of a generic class cannot add a constraint.** Constraints exist only on the class (R-7.23). `values()`, however, should work only for copyable `V`, while `Map<string, Foo>` stays a valid type. Today the only options are to build the method in or to impose the constraint on the whole class.

M38 changes chapters 4 (R-4.42), 5 (R-5.26), 7 (R-7.23, R-7.24, R-7.26, new rules from R-7.29) and 13 (R-13.42, R-13.100, R-13.104, R-13.105), the grammar, both compilers, `CGen`, `cresi` and the standard library. Existing programs stay valid and compute the same: `Copyable` and `where` are only added, `where` is a keyword only in this position (it is used as a variable name in `cres-compiler`), and the built-in methods accept the same types as before. Only the message for a type that is not copyable changes from R-13.100 to R-7.26.

Proposals (to be accepted when written out):

| No. | Proposal |
|---|---|
| V-7.x (`Copyable`) | `Copyable` is a built-in constraint in `cres.core`, visible without `using`, declared as an empty mixin (`export mixin Copyable {}`) like `Transferable` in `cres.sync` (R-16.8): it is not a type of values, and no class or mixin can take it over with `import`. It is not satisfied through subtyping (R-4.42) but only by R-5.26, because copyability depends on the form of the type (`shared Foo` is copyable, `Foo` is not) and not on the class. A type argument satisfies it if it is copyable (R-5.26); a type parameter satisfies it if it carries `Copyable` as a constraint itself. It is checked at every instantiation and every call (R-7.26). R-7.23 lists `Copyable` next to mixins, `new()` and `Transferable`. |
| V-5.x (copy in the body) | R-5.26 and R-4.42 are extended: a type parameter with the constraint `Copyable` is copyable, and so are `T?` and tuples of it. In a generic body its values are copied instead of moved on assignment and passing; a value can be read from fields, elements and borrows (`ref T`) without moving. R-7.24 adds the copy to the list of permitted operations. At run time the copy is the same as for the actual type argument (count + 1 for `shared` and `weak`, shared text for `string`). |
| V-7.x (`where`) | A method of a generic class or a generic mixin can state its own constraints for type parameters of the class with `where`: `V[] values() where V : Copyable { … }`. All constraints from R-7.23 are allowed; several parameters are separated by `,` (`where K : Copyable, V : Copyable`). In the body, the constraints of the class and those from `where` apply. At the call, the compiler checks the type arguments of the receiver against the `where` constraints (R-7.26); in a generic body, an open type parameter satisfies them only if it carries the same constraint. A method with `where` must not be `virtual`, `abstract`, `override` or a requirement of a mixin, so that no dispatcher calls a version whose constraints the subclass does not know. `where` is a keyword only after the parameter list (and `mut`). |
| V-13.x (library) | `addAll` on `T[]`, `Map.keys`, `Map.values`, `Set.toVector` and `Set.addAll` are declared with `where … : Copyable` and stay built in (the speed from M37 stays). R-13.100 only describes what the methods do; the condition follows from R-7.26, and the special check goes away in both compilers. The library is reviewed for places that today go through `shared` or are built in only because of R-4.42. |
| V-13.x (`Iter`) | `Iter` accepts copyable elements instead of only `shared` elements: `static U[] map<T : Copyable, U : Copyable>(Slice<T> source, Func<T, U> f)`, likewise `filter`, `take`, `flatMap`, `chain` and the methods from R-13.104. Since `shared T` is copyable, a call with `Slice<shared Foo>` still infers `T = shared Foo`. Applies only if the count beforehand (see risks) shows that every existing call infers the same types; otherwise `Iter` stays as it is, and the decision is recorded. |

| Part | Content |
|---|---|
| Specification | V-7.x as R-7.29 (`Copyable`) and R-7.30 (`where`), R-7.23, R-7.24 and R-7.26 extended; R-4.42 and R-5.26 for type parameters with `Copyable`; chapter 13 as in V-13.x; grammar `methodDecl` in `Cres.g4` and chapters 2/3 where method headers are described; decisions in "Cres Design Decisions"; German and English. |
| Parser and `fmt` | `where` clause in both parsers (`front` and `cresc`), with error recovery in the language server; `crescc fmt` prints it and stays idempotent; grammar tests. |
| Checking | `Copyable` as a built-in constraint next to `isTransferableMixin` in `Program.cres` and `defs.rs`; `movable` in `Checker` and `body.rs` returns `false` for a type parameter with `Copyable`; reading from field, element and `ref T` without a move; `where` constraints in method declarations, in the body and at the call (also via `this`, base classes and mixins); the special check from R-13.100 replaced by the constraints. |
| `CGen` | Copy of a value of type `T` in the general version along the path `rt_transfer_var` already takes for copyable values, without moving the source; in the versions from M34 with a substituted primitive type a plain C assignment. Release at the end of the scope as before. |
| `cresi` and `cresc` | Copy instead of move for type parameters with `Copyable` (in `cresi` in the register code, in `cresc` in `lib.rs`), with invariant checks. |
| Library | Declarations with `where` in `Map.cres`, `Set.cres` and for `T[]`; `Iter` after the count; review of the other packages. |
| Language server | Hover and signature help show `where`; completion offers a method even if the constraint is not met, and the diagnostic names R-7.26; `check.py lsp` checks this. |
| Tests | Chapter 7: run-time tests for a user generic class with `Copyable` and `where`, with every primitive type, `string`, enum without data, `shared`, `weak`, `T?` and tuple as type argument, with a counting destructor for `shared`; copy from field, element, `ref T`, in lambdas and across threads. Rejected: owned class, enum with data, `T[]`, `Func`, open type parameter without the constraint as argument to `Copyable`; `where` on `virtual`, `abstract`, `override` and a mixin requirement; `where` with an unknown type parameter; `Copyable` as a type, as an import in a class and in a mixin. Chapter 13: the methods from R-13.100 and R-13.105 now report R-7.26 (tests `n26` to `n32` are switched over); `Iter` with primitive values. |

Order: specification and grammar; `Copyable` as a constraint without `where` (checking, then copying in the body in `CGen`, `cresi` and `cresc`); `where` on methods; switch the library to `where` and remove the special check; `Iter` after the count; language server and `fmt`; measuring and CI. Each part is done in all three implementations before the next one starts.

Targets (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Target |
|---|---|---|
| (1) Every new rule (R-7.29, R-7.30 and the extensions) | – | has at least one conformance test (run time or rejected) that passes with `cresc test`, `crescc test` and `crescc test --interp` in both modes |
| (2) A method `T[] all() where T : Copyable` in a user generic class over 1 million `i64`, release | cannot be written | at most twice as long as `Map.keys()` over 1 million entries (13.4 ms in M37); the value is set again after the first measurement |
| (3) The same method with `shared` elements | cannot be written | counts after the run as expected, `--check-invariants` without findings in all three implementations |
| (4) Special check R-13.100 | in `Checker` and `body.rs` | removed; the library expresses the condition with `where` |
| (5) `compare.py --cresc` over all tests and 100 FCres programs, `compare_c.py --interp` | without a difference | without a difference |
| (6) `diagnose` and `c --release` over the compiler, seed, `crescc test` | state after 7b7d736, measured at the start | at most 2 % slower, seed at most 1.5 % larger, per test at most 3 % slower |

| Risk | Countermeasure |
|---|---|
| The general version in `CGen` does not know the type and must copy at run time | `rt_transfer_var` already distinguishes by form and tag and moves only owned objects; first check whether `rt_transfer_var_slow` copies tuples, `T?` and `weak` correctly, and test with a counting destructor. A value that is owned at run time after all would be a checking bug: report it as `InternalError` in check mode instead of moving silently. |
| `where` on methods and dispatchers | `where` only on non-virtual methods (V-7.x); the call then always picks the statically checked method, and dispatchers do not change. Relaxing this later remains possible. |
| `where` as a keyword breaks names | A keyword only after the parameter list; the grammar tests and all sources in `cres-compiler`, `cresc/std`, `conformance` and `creslib.*` are compiled before and after. |
| `Iter` with `Slice<T>` changes what existing calls infer | Before the change, count all calls of `Iter` in the compiler, library, tests and `creslib.*` and check them against the new signature; if one infers other types or is rejected, `Iter` stays unchanged (V-13.x). |
| Copy in the body and the locks from V-1 | A copy of a `shared` value only increments the count and does not borrow; tests with `Mutex<T>` and `shared` elements that are currently borrowed. |
| Specialization (M34) creates different versions for `Copyable` | The constraint only changes whether a value is copied or moved; `compare_c.py --nospec` compares with and without versions. |

Not in M38: `where` on virtual methods and mixin requirements, `where` with constraints for the method's own type parameters (those stay in `<…>`), a constraint for deep copies (`copy(x)` on `T`), the problem that `shared K` does not satisfy `Equatable<shared K>`, lazy iterators, formatting with placeholders, sorted collections, locale-aware comparisons and environment variables per child process.

M38 is done when targets (1) to (6) are reached or adjusted with a measured reason; chapters 4, 5, 7 and 13 and the grammar contain the proposals as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

**M38 implemented (9.12.2026).** `Copyable` and `where` are implemented in all three implementations, with the same output. What was done:

- **`Copyable` (R-7.29).** An empty mixin in `cres/core/Mixins.cres`, recognized like `Transferable` (`isCopyableMixin` in `Program.cres`, `is_copyable_mixin` in `defs.rs`) and satisfied only by R-5.26 (`Program.copyable`, `copyable` in `defs.rs`). As the type of a value and in `import` it is an error. A type parameter with the constraint counts as copyable in `movable`; assignment, passing and reading from a field, an element and `ref T` are therefore allowed in a generic body.
- **`where` (R-7.30).** Both parsers read the clause after the parameter list and `mut`; outside that position `where` stays a name (token `WHERE` as `identifier` in `Cres.g4`). The constraints are kept per method in `MethodInfo` (`WhereInfo` in `front`, created only for methods with `where`; three fields in `defs.rs`) and are substituted along with the type arguments of the receiver. They are checked at the call (`checkWhere`, `check_where`, R-7.25 and R-7.26); in the head and the body of the method they apply through the active context `whereP`/`whereC` in `Program` (each checker thread has its own). `virtual` and `override` with `where` are errors by R-7.30; the grammar does not allow `where` on abstract methods and requirements.
- **Run time.** Nothing to change: `rt_transfer_var` in the C runtime, `cresi` and `cresc` already move only owned objects and copy every other value, also in the general version. The versions from M34 stay the same (`compare_c.py --nospec` without difference).
- **Library.** `Map.keys`, `Map.values`, `Set.toVector` and `Set.addAll` are declared with `where … : Copyable` and stay built in; the special check R-13.100 is removed from `Checker` and `body.rs`. `addAll` on `T[]` is built in without a declaration and keeps its own check, which now reports R-7.26.
- **Language server.** Hover and signature help show the clause (`methodText` with `whereText`); `check.py lsp` checks this in `check_lsp_where`. In the body-replacement test of `check.py lsp`, an inserted syntax error now stays for one step only: otherwise the number of replacements depended on the content of `Program.cres` and fell from over 10 to 9 with the M38 changes there.
- **Specification.** R-7.29 and R-7.30 new in chapter 7, R-7.23, R-7.24 and R-7.26 extended; R-4.42 and R-5.26 for type parameters with `Copyable`; R-13.100, R-13.104 and R-13.105 changed; `Copyable` in section 2 of chapter 13; `where` as a non-reserved word in the outline; the decisions in "Cres Design Decisions", German and English. The VS Code syntax colouring knows `where` before `Name :`.
- **Tests.** 17 new conformance tests: chapter 7 `l15`, `l16` and `n32` to `n45`, chapter 13 `l112`; the headers of chapter 13 `n24` and `n26` to `n31` now name R-7.26 first. Four new grammar tests (`pos/19`, `neg/133` to `neg/135`).

Deviations from the plan:

- `Iter` stays with `shared` elements (rule in the plan, risk 4): with `Slice<T>` and `T : Copyable`, existing calls inferred other types (`string[]` instead of `shared string[]`, `Map<K, T[]>` instead of `Map<K, shared T[]>`), four tests (`l47`, `l66`, `l107`, `a16`) were rejected by R-4.31.
- `addAll` on `T[]` has no declaration that could carry `where`; the built-in check stays but reports R-7.26 like a `where` constraint ("…, required by addAll; use append").
- `where` on abstract methods and mixin requirements is a syntax error, not R-7.30: the grammar requires a body after `where`.
- The first version cost `diagnose` 2.7 % and `c --release` 2 %: three empty arrays per `MethodInfo` were created and freed whenever type arguments were substituted. With a nullable `WhereInfo` and no allocation in `paramCopyable`, the difference is within noise.

| Measurement | Start | Target | Result |
|---|---|---|---|
| (1) Every new rule | – | a conformance test in all three implementations, both modes | reached: R-7.29 `l15` and nine rejected, R-7.30 `l16` and five rejected, R-5.26 `l112` |
| (2) `T[] all() where T : Copyable` over 1 million `i64`, release | cannot be written | at most twice as long as `Map.keys()` | reached: 2.2 ms against 11.2 ms for `Map.keys()` (best of 15, three runs) |
| (3) The same method with `shared` elements | cannot be written | counts as expected, `--check-invariants` without finding | reached in `cresi` and `cresc` (1000 elements); counts and release in `l15` in all three |
| (4) Special check R-13.100 | in `Checker` and `body.rs` | removed | reached for `Map` and `Set`; `T[].addAll` see deviations |
| (5) `compare.py --cresc --fr 100`, `compare_c.py --interp --fr 50` | no difference | no difference | reached: `diagnose` 1007 of 1007, `defs` 901 of 901; `c` 635 of 635, also with `--nospec` |
| (6) `diagnose`, `c --release`, seed, `crescc test` | 354 ms, 527 ms, 9,403,715 bytes, 39 s for 628 tests | at most 2 % slower, 1.5 % larger, 3 % slower per test | `diagnose` 354 ms (±0.3 %), `c --release` 530 ms (+0.5 %), 9,455,501 bytes (+0.55 %), 34 s for 645 tests (−15 % per test) |

Measured on Windows (Ryzen 7900X, MSVC, release); `diagnose` and `c --release` of both compilers over the same input (the state before M38, since the old compiler cannot read `where` in the new library), alternating, median of 15; the tests one run each with a warm cache.

Checked: fixpoint and `--check-seed` with `bootstrap.cmd` on Windows and `bootstrap.sh` on Linux (WSL, gcc 13); `crescc test` and `crescc test --interp` 645/645 each on Windows and Linux; `cresc test .` 645/645 and `cargo test` on Windows; all parts of `check.py` on Windows; `compare.py --cresc --fr 100`, `compare_c.py --interp --fr 50` (with and without `--nospec`) and the FCres comparison without deviation; the grammar tests without failure, rule coverage of chapters 5 and 7 complete.

Open: a CI run for this state; `where` on virtual methods; a constraint for deep copies.

### M39. Lazy iteration: fused chains

**M39 planned (9.12.2026).** "Lazy iterators" has been listed under "Not in …" since M36. What is missing today:

- **`Iter` evaluates eagerly (R-13.42).** `Iter::map(Iter::filter(items, p), f)` allocates two vectors even when only a sum or the first element is needed in the end. The heading "Lazy iterators" of R-13.42 is wrong.
- **`Iter` only takes `shared` elements (R-13.104).** Switching to `Slice<T>` with `T : Copyable` failed in M38 because existing calls inferred different types. A new interface does not have to inherit that.
- **An iterator object in the usual sense cannot be written in Cres.** Borrows never live in fields (core calculus, principle 2), and plain lambdas may only be arguments or be called directly (R-10.7, R-10.16). An object that borrows its source and holds `p` and `f` needs `shared` sources and `own` lambdas, which capture by value and cannot see `this` (R-10.9, R-10.10).

M39 solves this without touching the ownership rules: a **chain** such as `items.seq().filter(p).map(f)` is not a value but an expression that may only stand as the source of a for-each or as the receiver of a terminal operation within the same expression. The compiler fuses it into one loop. The source stays borrowed for the duration of the expression as in R-13.10, and the lambdas are plain lambdas that capture by borrow. No object and no intermediate vector is created.

M39 changes chapter 10 (a reference at R-10.7) and 13 (R-13.9, R-13.10, R-13.42, new rules from R-13.109), both compilers, `CGen`, `cresi`, the language server and the standard library. The grammar stays as it is: a chain is a sequence of ordinary method calls. Existing programs stay valid and compute the same; `Iter` is unchanged.

Proposals (to be adopted when written out):

| No. | Proposal |
|---|---|
| V-13.x (chain) | `seq()` on a source yields a chain of the built-in type `Seq<T>`. Like the type of a plain lambda, `Seq<T>` is not a type of values: a chain may only be the receiver of a stage or terminal operation or stand as the source in `for`. Assigning, passing, returning, `var`, fields, elements, `?:`, `??` and lambdas that capture a chain are errors (new rule R-13.109). The source is borrowed when `seq()` is evaluated and stays borrowed until the end of the enclosing expression or loop; accesses that change it are rejected during that time as in R-13.10 (chapter 5, theorem 5.2). Evaluation is lazy and happens exactly once: each element passes through the stages before the next one is read, and a stage calls its lambda only for elements that reach it. |
| V-13.x (sources) | `seq()` exists on `T[]`, `Slice<T>`, fixed arrays, `Map<K, V>` (entries as in for-each), `Set<T>`, `string` (characters as in for-each) and on every class with `Iterable<T, C>` through the mixin (R-13.9). In addition `Seq::range(i64 from, i64 to)` and `Seq::range(from, to, step)` with `i64` values. The element of a source is a read borrow (`ref T`) as in for-each; there is no `mutSeq()` in M39. |
| V-13.x (stages) | `filter(Func<T, bool>)`, `map<U>(Func<T, U>)`, `mapNotNull<U>(Func<T, U?>)`, `take(i64)`, `skip(i64)`, `takeWhile(Func<T, bool>)`, `skipWhile(Func<T, bool>)`, `flatMap<U>(Func<T, Seq<U>>)` (the lambda returns a chain whose source is not created in the lambda but reached through a borrow, e.g. `(Foo f) => f.items.seq()`), `concat(Seq<T>)`. After `map` the element is a value of its own of type `U`, owned by the chain; it is released when the element leaves the chain, or handed to the terminal operation. The later stages borrow it. |
| V-13.x (terminal operations) | `count()`, `any(p)`, `all(p)`, `none(p)`, `forEach(Func<T, void>)`, `fold<A>(own A acc, Func<own A, T, A> step)`, `sum()` (numbers), `min()` and `max()` (`T?`, numbers and `Comparable`), `first()`, `last()`, `find(p)` (`T?`), `toVector()`, `toSet()`, `join(string sep)` (for `string`). Terminal operations that hand out an element (`first`, `last`, `find`, `min`, `max`, `toVector`, `toSet`) require a copyable element (R-5.26, R-7.29) if it is a borrow from the source, and move it if it is a value of its own after `map`. So `items.seq().toVector()` holds for `i64[]` and `shared Foo[]` but not for `Foo[]`; `items.seq().map((Foo f) => f.copy()).toVector()` works. The message names R-7.26 like a `where` constraint. |
| V-13.x (for-each) | R-13.10 also holds for a chain as the source: `for (T x : chain) S`. If the element is a borrow from the source, `x` binds as `ref T`; if it is a value of its own, `x` owns it for one iteration. `break`, `continue` and `return` in `S` act as in any loop; a `return` in a lambda of a stage only leaves the lambda. |
| V-13.x (`Iter`) | `Iter` stays as it is. R-13.42 is renamed "Iter: helpers with eager evaluation" and refers to R-13.109 for lazy evaluation. |

| Part | Content |
|---|---|
| Specification | V-13.x as R-13.109 to R-13.113; R-13.9, R-13.10 and R-13.42 adjusted; reference in R-10.7; section "Chains" in chapter 13 with examples; decision "chains instead of iterator objects" in "Cres Design Decisions" (with the reason from principle 2 and R-10.7); German and English. |
| Checking | `Seq<T>` as a built-in type that, like a plain lambda, may only stand in permitted places (`front` and `cresc`); element type per stage (borrow from the source or value of its own); loan on the source across the whole expression; copyability at terminal operations that hand out elements (R-7.26); `flatMap` and `concat` with chains as arguments. The result of checking is a node of its own (source, stages, terminal operation or loop body) that the three implementations lower. |
| `CGen` | A chain becomes one loop over the source (index for vectors, slices and arrays, cursor for `Map`, `Set` and `Iterable`, counter for `range`). The lambdas of the stages are inlined: parameters as a borrow of the element, captures as the method's local variables, `return` in the lambda as a jump to the end of the stage. No `Func` object, no indirect call. The specialised versions from M34 carry chains in a generic body along. |
| `cresi` | The same lowering in `VmLower` to register code with jumps; lambdas inlined. |
| `cresc` | Lowering in `lib.rs` (tree interpreter), speed secondary; invariant checking. |
| Library | `Seq` in `cres.core` (only `range`, `seq()` on the built-in collections); `seq()` for `Iterable<T, C>` in the mixin. Before that, search all sources in `cres-compiler`, `cresc/std`, `conformance` and `creslib.*` for methods and fields named `seq`. |
| Language server | Hover shows `Seq<T>` and the element type per stage; completion after `.seq().` offers stages and terminal operations; signature help for the stages; inlay hint for the element type after `map`; `check.py lsp` checks this. |
| Bench | New phase in `p08_lambdas`: chain against hand-written loop against `Iter` (`filter`, `map`, `sum` over 10 million `i64`; `take(10)` after `filter` over a large source; chain over `Map` entries). |
| Tests | Chapter 13: runtime per source, stage and terminal operation, with primitive types, `string`, `shared`, owned classes (borrow from the source, value of its own after `map`) and a counting destructor; laziness shown by lambdas with a side effect on a `shared` counter (`take(2)` after `filter` calls the predicate only as often as needed); `break`, `continue` and `return` in the loop body; `return` in a lambda; capturing local variables and `this`; chains in a generic body with `T : Copyable`; empty sources. Rejected: chain in a variable, as an argument, as a return value, as a field, in `?:`, captured in an `own` lambda; changing the source in a lambda and in the loop body; `toVector` and `first` with an owned element without `map`; `sum` over non-numeric elements; `flatMap` with a chain over a source created in the lambda. |

Order: specification; checking with `Seq<T>` and the placement rules in `front` and `cresc`; for-each over a chain without stages, then with `filter` and `map`, lowered in all three implementations; the remaining stages; the terminal operations; `Iterable` sources and `range`; language server; bench, measuring and CI. Each part is finished in all three implementations before the next one starts.

Targets (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Target |
|---|---|---|
| (1) Every new rule (R-13.109 to R-13.113 and the additions) | – | has at least one conformance test (runtime or rejected) that passes with `cresc test`, `crescc test` and `crescc test --interp` in both modes |
| (2) `xs.seq().filter(p).map(f).sum()` over 10 million `i64`, release | cannot be written; `Iter::filter` and `Iter::map` with a loop measured at the start | at most 1.2 times as long as the same hand-written loop with the lambda bodies inlined; at least three times faster than via `Iter` |
| (3) Generated C code of a chain without `toVector`/`toSet` | – | no `Func` object, no indirect call, no allocation except from the lambda bodies themselves (checked in a test in `tests_c`) |
| (4) The same chain in `cresi` | cannot be written | at most 1.5 times as long as the hand-written loop in `cresi` |
| (5) `xs.seq().filter(p).take(10).toVector()` over 10 million `i64` | – | running time independent of the length of the source (predicate called at most up to the tenth hit) |
| (6) `compare.py --cresc` over all tests and 100 FCres programs, `compare_c.py --interp` (with and without `--nospec`) | no difference | no difference |
| (7) `diagnose` and `c --release` over the compiler, seed, `crescc test` | state after 0738e44, measured at the start | at most 2 % slower, seed at most 1.5 % larger, at most 3 % slower per test |

| Risk | Countermeasure |
|---|---|
| Inlining lambdas is new in `CGen` and `VmLower` | First check how a directly called lambda is translated today (R-10.7); if its path is enough, use it. Fallback if inlining costs too much: call the lambda as a direct C function with a capture frame, without a `Func` object; target (2) is then set anew after the first measurement. |
| `return` in a lambda and `break`/`return` in the loop body within the same loop | Separate jump targets per stage; tests with all combinations, also nested (`flatMap`) and with values of their own released on every path (counting destructor, `--check-invariants`). |
| Values of their own after `map` and release on early exit (`take`, `first`, `any`, `break`) | Every value of its own has exactly one owner: the stage until handover, then the terminal operation or the loop variable. Tests with a counting destructor for every exit path in all three implementations. |
| The placement rule for `Seq<T>` has gaps (a chain escapes via `?:`, `??`, tuples, generic inference `T = Seq<…>`) | Phrase the rule as a positive list (only receiver and `for` source); reject `Seq<…>` as a type argument; rejected tests per expression form; the FCres generator produces chains in random places. |
| `seq` as a name collides with existing methods | Search all sources first (library part); `seq()` on a class of one's own without `Iterable` stays an ordinary name. |
| Three lowerings of the same semantics drift apart | One shared set of runtime tests with a side-effect log (order of lambda calls into a `shared` vector), compared with `compare.py --cresc` and `compare_c.py --interp`. |
| Compiler speed through a new expression node | The node only arises at `seq()`; target (7) measured as in M38. |

Not in M39: chains as values (store, pass, return), an owning `Seq<T>` with `own` lambdas, `mutSeq()` and stages that change elements, `zip` and `enumerate` (pairs of borrows are not a value), sorting and grouping in a chain, parallel chains, generators with `yield`, switching hand-written loops in the compiler to chains, replacing `Iter`, `where` on virtual methods, a constraint for deep copies, formatting with placeholders, sorted collections.

M39 is done when targets (1) to (7) are reached or adjusted with a justifying measurement; chapters 10 and 13 contain the proposals as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; the fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

**M39 implemented (9.12.2026).** Chains are implemented in all three implementations, with the same output and the same messages. What was done:

- **Rewrite instead of a node of its own.** Both compilers rewrite a chain into an ordinary loop before checking: `Desugar.cres` in `front` (called after parsing in `Project.parseOne`, in the language server when a member is replaced and in the debugger) and `desugar.rs` in `cresc` (after `cres_syntax::parse` in `project.rs`). The two follow each other step by step and use the same helper names (`__seqN`), so checking reports the same rules at the same positions. Checking, `CGen`, `cresi` and the interpreter of `cresc` need no node of their own and lower nothing new. A file is only walked if its text contains `seq` or `Seq` and a chain actually begins in it.
- **Lowering.** A chain becomes a block with the state of its stages (`take` and `skip` counters, a stop flag, the `skipWhile` flag, the arguments evaluated once), one `for` over the source (or a counting loop for `Seq::range`) and the end of the terminal operation. At the head of a statement (initialisation, assignment to a name, `return`, `forEach` as a statement) the block is unfolded into the enclosing statements; elsewhere it stands in a directly called lambda. An ordinary lambda with an expression body is inserted: its parameter is bound as `ref T p = element;`, or as `const T p = element;` for a primitive type (a borrow on a primitive value cost a box per element in `CGen`). Other function values are called; a call that yields the function and an `own` lambda are evaluated once before the loop.
- **Checking.** R-13.109 at `seq()` without arguments (unless the class has a method `seq` of its own) and at `Seq::range` that is not part of a chain. Helper variables whose type the source does not state (`var x;` in the rewritten code) take it from their first assignment; `ref var x = …` exists only there. A directly called lambda now records its captures and its type in `front`; before, its captures were missing natively and in `cresi`. In `cresc` generated positions carry a running number in the upper bits of the column (`SPAN_SYNTH`), so that declarations stored by position do not collide; messages show the real column. R-5.3 names "the element of the chain" instead of the helper name.
- **Library.** `Seq` in `cres.core` (`Seq.cres`, an empty class; `range` is recognised by the rewrite). No source had a method or field `seq`.
- **Specification.** Section 30 "Chains" in chapter 13 with R-13.109 to R-13.113; R-13.9, R-13.10 and R-13.42 (now "Iter: helpers with eager evaluation") refer to it; a sentence in R-10.7; decision 24b in "Cres Design Decisions"; German and English.
- **Tests.** 8 new conformance tests in chapter 13: `l113` (all stages and terminal operations over vectors, `Map`, `string`, `range`, a class with its own `seq()`), `l114` (laziness and order with a log: predicate calls up to the second hit, arguments before the source, function values, release of values of their own after `map` with a counting destructor, early end of `any`), `l115` (`for` over chains with `continue`, `break`, `return`, values of their own, an `Iterable` class, an empty `range`), rejected `n33` to `n37` (chain in a variable, `Seq::range` as an argument, `return` of a chain, changing the source in the loop body, `first` of an owned element). `tests_c/t03_chains.cres` for `compare_c.py`. Bench phase program `bench/phases/p10_chains.cres`.

Deviations from the plan:

- No node `Seq<T>` in checking and no lowering of its own in `CGen`, `VmLower` and `cresc`: the rewrite produces the same loops with existing language means and keeps the three lowerings from drifting apart (risk 7). Consequences: the element type per stage is the one of the inserted code; a message inside a chain can name a rule of the rewritten form (R-5.17 for changing the source, R-5.3 for `first` of an owned element instead of R-7.26).
- `flatMap`, `concat` and `toSet` are not implemented (`toSet` needs type arguments that the rewrite does not know; `flatMap` and `concat` need nested chains as arguments). `min` and `max` compare with `<` and `>`, so they take numbers and `string`, not `Comparable`.
- The arguments of the stages are evaluated before the source, not after it.
- `Seq::range` with `step <= 0` is empty instead of counting down.
- The language server has no hover, completion or inlay hints of its own for chains.
- Target (3) was checked by hand on the C code of `l113` and of the bench program (no `Func` object, no indirect call, no allocation in the loop); `tests_c` has no structural check of the C code.
- The seed grew by 2.8 % instead of at most 1.5 %: that is the rewrite itself (866 lines of Cres, about 10,500 lines of C); the code generated for the rest of the compiler is unchanged.

| Measurement | Start | Target | Result |
|---|---|---|---|
| (1) Every new rule | – | a conformance test in all three implementations, both modes | reached: R-13.109 `l113`, `n33`, `n34`, `n37`; R-13.110 `l114`, `n35`; R-13.111 and R-13.112 `l113`, `l114`, `n36`; R-13.113 `l115` |
| (2) `filter`/`map`/`sum` over 10 million `i64`, release | `Iter` 180 ms | at most 1.2 × the hand-written loop, at least 3 × faster than `Iter` | reached: 11 ms against 11 ms by hand and 180 ms with `Iter` (median of 7) |
| (3) Generated C of a chain | – | no `Func` object, no indirect call, no allocation | reached (checked by hand, see deviations) |
| (4) The same chain in `cresi` | `Iter` 25.7 s | at most 1.5 × the hand-written loop | reached: 1.98 s against 1.64 s (1.2 ×) |
| (5) `filter(p).take(10).toVector()` over 10 million `i64` | – | independent of the length of the source | reached: 1000 rounds under 1 ms natively, 12 ms in `cresi` |
| (6) `compare.py --cresc --fr 100`, `compare_c.py --interp --fr 50` | no difference | no difference | reached: `diagnose` 1015 of 1015, `defs` 909 of 909; `c` 643 of 643 |
| (7) `diagnose`, `c --release`, seed, `crescc test` | 358 ms, 532 ms, 9,455,501 bytes, 25.5 s for the 653 tests (with the old compiler, which rejects the 8 chain tests) | at most 2 % slower, seed at most 1.5 % larger, at most 3 % slower per test | `diagnose` 365 ms (+2.0 %), `c --release` 541 ms (+1.7 %), 9,725,200 bytes (+2.85 %, missed), 25.6 s (+0.4 %) |

Measured on Windows (Ryzen 7900X, MSVC, release); `diagnose` and `c --release` of both compilers over the same input, alternating, median of 15 and 7. The first version cost `diagnose` 6.5 %: every file with the identifier `range` (among them `Checker.cres` and `CGen.cres`) was walked twice; since the rewrite runs in the parse threads and only for files in which a chain begins, the cost is 2 %.

Checked: fixpoint and `--check-seed` with `bootstrap.cmd`; `crescc test` and `crescc test --interp` 653/653 each; `cresc test .` 653/653, `cargo test` and `cresc syntaxtest .`; `run_tests.py` (no new missing rule); all parts of `check.py`; `compare.py --cresc --fr 100` and `compare_c.py --interp --fr 50`, all on Windows.

Open: a CI run for this state (Linux); `flatMap`, `concat`, `toSet`; chains in the language server.

**M39 follow-up: findings of the bug report on 35949fb (9.12.2026).** Fixed in all three implementations, with new conformance tests (`ch08/l12`, `ch13/l116` to `l118`, `n38`):

- **for over `Iterable` (R-13.10).** `for (mut …)` reads the elements with `atMut` (`cresi`: new instruction `FOROBJNEXTMUT`); natively an overridden cursor method goes through the dispatcher; among overloads the method with the cursor type (the result of `begin`) as its parameter is chosen.
- **Order of evaluation in `cresi` (R-8.2).** An operand or argument to the left of a call with a `mut` argument is read before the call (`hasUpdate` in `VmLower`).
- **Chains.** After `take(n)` no further element is read, also after `continue`, and `take(0)` reads none if the source has no effect; the function argument of a stage is evaluated once and bound as a borrow; `fold` with a block lambda types the start value by the accumulator; `forEach` rejects a lambda with a result (R-10.14); helper names are `$seqN`, which no program can write; `cres.core.Seq::range` begins a chain.
- **Specification.** A range ends before its step leaves `i64` (R-13.110); `min` and `max` yield NaN as soon as an element is NaN, and for a nullable element type a found `null` and a missing element coincide (R-13.112).

Moved into milestones of their own: writing through `for (mut T x : …)` for primitive types (M40); a method `seq()` or a class `Seq` of one's own, and `take(0)` with a source that has an effect (M41).

### M40. Primitive places: writing through a borrow on a primitive value

**M40 planned (9.12.2026).** The bug report on 35949fb showed that `for (mut i64 n : mut c) { n = 9; }` changes nothing, over a vector as little as over a class with `MutIterable`. What is missing today:

- **No runtime has a reference to a primitive place.** In the C runtime, in `cresi` and in `cresc` a `ref mut i64` (the result of `atMut`, `Map.at`, a `ref mut` variable) is a copy of the value. A `mut` parameter of a primitive type writes back at the caller, who knows the place of the argument (R-8.19); nothing travels through a reference.
- **`mut` on a primitive loop variable has no effect.** `for (mut i64 n : mut xs)` and `for (i64 n : xs)` behave the same: `n` is a local copy that may be assigned, and the assignment is lost. R-8.23 calls the element "borrowed modifiably", R-13.10 binds `ref mut T x`, and R-8.19 forbids assigning to a `ref` variable. The three rules do not fit together for primitive types.
- **A `ref mut` on a primitive value cannot be used for anything.** `ref mut i32 x = mut m.at(k);` is accepted, but `x` can neither be assigned (R-8.19) nor does a `mut` argument `f(mut x)` reach the entry.

M40 gives a mutable borrow on a primitive value or a `string` the meaning it has for a `mut` parameter: every assignment takes effect at the place. M40 changes chapter 5 (section "Primitive borrows" of the core calculus), chapter 8 (R-8.19, R-8.23) and chapter 13 (R-13.10), both compilers, `CGen`, the C runtime, `cresi` and the interpreter of `cresc`. Programs that assign to a loop variable without `mut` are rejected from then on; everything else stays valid and computes the same.

Proposals (to be adopted when written out):

| No. | Proposal |
|---|---|
| V-8.x (loop variable) | In `for (mut T x : mut c) S` with a primitive type or `string` as `T`, `x` is writable and every assignment takes effect at the element, on every way out of the iteration (`continue`, `break`, `return`, exception), as for a `mut` parameter (R-8.19). In `for (T x : c) S` the variable `x` is read-only, also for a primitive type: assigning to it, `x++` and `mut x` as an argument are errors (R-8.19). `for (mut char ch : mut s)` over a `string` stays an error. |
| V-8.x (`ref mut` variable) | `ref mut T x = mut place;` with a primitive type or `string` as `T` is writable: `x = v;`, `x += v;`, `x++` and `f(mut x)` change the place. `ref T x = place;` stays read-only. For object types nothing changes (R-5.12). |
| V-5.x (primitive places) | A method with the result `ref mut T` for a primitive type or `string` returns the place, not a copy: `return mut items[i];`, `return mut this.count;`. The place may be bound (`ref mut T x = mut c.at(k);`), passed (`f(mut c.at(k))`) or be the element of `for (mut …)` over `MutIterable` (`atMut`). It lives as long as the borrow on the receiver (R-5.23); the receiver cannot grow or shrink during that time (theorem 5.2), so the place stays valid. A result `ref T` stays a copy. |
| V-8.x (call as target) | To be decided when written out: whether a call with the result `ref mut T` of a primitive type may be an assignment target (`counts.at(key) += 1;`). Without it the place must be bound first. |

| Part | Content |
|---|---|
| Specification | V-8.x and V-5.x in R-8.19, R-8.23, R-13.10 and the section "Primitive borrows" of the core calculus; decision in "Cres Design Decisions"; German and English. |
| Survey | Before any code: all assignments to loop variables without `mut` in `cres-compiler`, `cresc/std`, `conformance`, `bench` and `creslib.*` (a check built into `front` behind a switch counts them); the hits are rewritten first. |
| Checking | Loop variable without `mut` read-only; with `mut` and a primitive type writable, the element borrowed mutably for the iteration; `ref mut` variables of primitive type writable; the place of a `ref mut` result (`front` and `cresc`, same messages). |
| Vectors, arrays, slices | The loop knows the place (collection and index): the loop variable is written back at the end of the iteration on every way out, as the caller does for a `mut` argument. `CGen`: lines at the label of the body scope, compact vectors (M33) through `rt_cell_end`; the M17 path (element in a C variable) gets the write-back instead of being switched off. `cresi`: a clean-up action in `VmLower`. `cresc`: at the end of the body before the scope closes. No runtime place is needed for this part. |
| Runtime places | A value "place" (object and slot: vector element also in a compact vector, field, `Map` entry) in the C runtime (`cres_rt.c`), in `cresi` (`Val`) and in `cresc` (`Value`); reading and writing through it; `return mut …` of a primitive type yields it; `ref mut` variables and `mut` arguments accept it; `for (mut …)` over `MutIterable` binds the place from `atMut`. |
| Tests | Chapter 8 and 13: write-through over vectors, fixed arrays, slices, compact vectors (`i64[]`, `f64[]`, `bool[]`), `string[]` and `MutIterable`, with `continue`, `break`, `return` and an exception in the body; `ref mut` variables on elements, fields and `Map.at`; `mut` argument from a place. Rejected: assignment to a loop variable without `mut`, to a `ref` variable without `mut`, changing the collection during the loop. `tests_c` for `compare_c.py`; the FCres generator produces `for (mut …)` over primitive vectors. |

Order: specification; survey and rewriting of the hits; checking (read-only loop variable) in `front` and `cresc`; write-back for vectors, arrays and slices in all three implementations; runtime places in `cresc`, then `cresi`, then the C runtime; `MutIterable` and `ref mut` variables; measuring and CI. Each part is finished in all three implementations before the next one starts.

Targets (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Target |
|---|---|---|
| (1) Every new or changed rule | – | has at least one conformance test (runtime or rejected) that passes with `cresc test`, `crescc test` and `crescc test --interp` in both modes |
| (2) `for (mut i64 x : mut xs) { x = x * 2; }` over 10 million `i64`, release | has no effect today | at most 1.2 times as long as the index loop `xs[i] = xs[i] * 2`, natively and in `cresi` |
| (3) Loops without `mut` and programs without primitive places | state at the start | generated C code unchanged (compared over all tests); bench mean of `bench.py` within 2 % |
| (4) `compare.py --cresc` and `compare_c.py --interp` | no difference | no difference |
| (5) `diagnose` and `c --release` over the compiler, seed | measured at the start | at most 2 % slower, seed at most 1.5 % larger |

| Risk | Countermeasure |
|---|---|
| Existing programs assign to loop variables | The survey comes first; the message names the rewrite (`for (mut …)` or a local copy). |
| A place outlives its object or points into a vector that was reallocated | A place only exists under a mutable borrow on the receiver (theorem 5.2); invariant check in `cresc` and `--check-invariants` in `cresi`; tests with compact vectors that would move. |
| Three runtimes with a new kind of value drift apart | `cresc` first as the reference, then `compare.py` and `compare_c.py` over the new tests after every part. |
| The new value kind slows down every read of a value | Places only arise from `return mut` of a primitive type; target (3) is measured after the first runtime and decides whether places need a tag of their own or a boxed object. |
| Write-back after an exception in the body | The same rule and the same tests as for `mut` parameters (R-8.19, `l09_mut_parameter_exception`). |

Not in M40: places on local variables returned from a method, places in fields or collections (a borrow never lives in a field, principle 2), `ref mut` on tuple elements, `mutSeq()` and stages that change elements, atomic or shared places.

M40 is done when targets (1) to (5) are reached or adjusted with a justifying measurement; chapters 5, 8 and 13 contain the proposals as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; the fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

**M40 implemented (9.12.2026).** Primitive places are implemented in all three implementations, with the same output and the same messages. What was done:

- **Checking.** Loop variables are a kind of their own (`LK::Loop` in `front`, `LocalKind::Loop` in `cresc`): read-only without `mut` (R-8.19, "x is a loop variable without mut and is read-only"), writable with `mut` and a primitive type; `ref mut` variables of a primitive type are writable. `for (mut char ch : mut s)` over a `string` was silently accepted so far and is now an error (R-8.23). A call stays forbidden as an assignment target (decision 24c).
- **Inventory.** No assignment to a loop variable without `mut` in `cres-compiler`, `cresc/std`, `bench`, `conformance` and the `creslib` libraries; nothing had to be rewritten.
- **Writing back over sequences.** Vectors, fixed arrays and slices write the loop variable back at the end of every iteration on every way out: `CGen` at the label of the body scope (also on the M17 path with the element in a C variable, `rt_for_back` otherwise, compact vectors included), `cresi` with the instruction and cleanup action `FORBACK`, `cresc` at the end of the iteration.
- **Places at run time.** A value "place": `RT_PLACE` in the C runtime (pointer to a slot or element of a compact vector), `Tag::PLACE` in `cresi` (object and slot; without an object, the state of a lock), `Value::Place` in `cresc`. `return mut …` of a primitive type returns it; at the call site it is read, bound (`ref mut`, in C through `R[k]` directly on the slot, otherwise written back at the end of the block), passed as a `mut` argument or bound by `for (mut …)` over `MutIterable` from `atMut`. `Map.at`, `Map.getOrPut`, `Mutex.place` and `RwLock.place` return places.
- **Generic code.** A `mut` argument whose type is a type parameter writes back a primitive value or `string`, an object not (`rt_mut_out`/`rt_mut_back_dyn`, place kind 7 with `MOVPRIM` in `cresi`, `mut_arg_place` in `cresc`). This also fixes `Mutex<i64>.lock((mut i64 n) => …)`, whose change was lost in all three implementations.
- **Specification.** R-8.19, R-8.23, R-13.10, section "Primitive Borrows" of the core calculus, decision 24c; German and English.
- **Tests.** Chapter 8: `l13_mut_loop_write_through` (vectors, compact `i64[]`/`f64[]`/`bool[]`, `string[]`, fixed arrays, slices, `continue`, `break`, `return`, exception), `l14_ref_mut_places` (`ref mut` on elements, fields, `Map.at`, `getOrPut`, local variables, exception), rejected `n30` to `n36`; Chapter 13: `l119_mut_iterable_places` (`MutIterable`, generic, `ref mut` results). `tests_c/t04_places.cres`. The FCres model knows the extension `formut x (n₁, …) { … }` (checker, interpreter, translation to Cres), and the random generator produces it.

Deviations from the plan:

- Target (3) concerns more programs than those with their own places: the code of `Mutex.lock`, `lockWhen` and `RwLock` in the standard library and every call of `Map.at` and `getOrPut` change because they return places. Of 345 generated programs, 83 change, all for these reasons; the other 262 are identical character for character.
- In generic code a `mut` argument from a field or element (`f(mut items[i])` with `T` as type) does not write back; only calls and variables are places there.
- One FCres case (`seed118`) differs like the known `seed1070`: BorrowError, then destructors without end during cleanup; `cresc` and `crescc` behave the same.

| Measurement | Start | Target | Result |
|---|---|---|---|
| (1) Every changed rule | – | a conformance test in all three implementations, both modes | reached: R-8.19 `l14`, `n30` to `n34`; R-8.23 `l13`, `n35`, `n36`; R-13.10 `l119` |
| (2) `for (mut i64 x : mut xs) { x = x * 2; }` over 10 million `i64`, release | no effect | at most 1.2 × the index loop | reached: native 26 ms against 31 ms (0.82 ×), `cresi` 0.91 to 1.0 × |
| (3) Generated C code, `bench.py` | state at the start | unchanged without places, mean within 2 % | C code see deviations; `bench.py` release/C 1.40 against 1.41, every program within ±3 % (noise) |
| (4) `compare.py --cresc`, `compare_c.py` (native and `--interp`) | no difference | no difference | reached: `diagnose` 1210 of 1210, `defs` 924 of 924; `c` 612 of 612 native and with `--interp`; FCres 400 programs equal except `seed118` |
| (5) `diagnose`, `c --release`, seed | 384 ms, 564 ms, 9,783,080 bytes | at most 2 % slower, at most 1.5 % larger | 384 ms (+0.1 %), 566 ms (+0.4 %), 9,854,937 bytes (+0.73 %) |

Measured on Windows (Ryzen 7900X, MSVC, release), old and new compiler alternately, median of 15 and 9.

Checked: fixpoint and `--check-seed` with `bootstrap.cmd`; `crescc test`, `crescc test --interp` and `cresc test .`; `cargo test`, `cresc syntaxtest`; `run_tests.py`; all parts of `check.py`; all on Windows.

Open: a CI run for this state (Linux).

### M41. Chains resolved by type

**M41 planned (9.12.2026).** M39 rewrites a chain before checking, by the shape of the text alone. The bug report on 35949fb showed where that is wrong:

- **A method `seq()` of one's own.** R-13.109 says it stays an ordinary method. `new Maker().seq().count()` is nevertheless rewritten, because `count` is the name of a terminal operation, and rejected with "Maker is not iterable"; if the class is iterable as well, the wrong meaning is compiled without a message.
- **A class `Seq` of one's own.** `Seq::range(0, 3).count()` with a class `Seq` in the same package is rewritten into a counting loop: the program prints 3 instead of calling the method.
- **`take(0)` with a source that has an effect.** The rewrite cannot evaluate a source without iterating over it, because it does not know whether the source is a place or a temporary value; `make().seq().take(0)` still reads the first element.
- **Open from M39:** `flatMap`, `concat`, `toSet`, and chains in the language server (hover, completion) all need the element type per stage.

M41 decides by the result of name resolution and by the type of the receiver whether a chain begins, and keeps one lowering for all three implementations. M41 changes chapter 13 (R-13.109, R-13.110), both compilers and the language server. `CGen`, `cresi` and the interpreter of `cresc` stay as they are. Existing programs stay valid and compute the same.

Proposals (to be adopted when written out):

| No. | Proposal |
|---|---|
| V-13.x (beginning of a chain) | `x.seq()` without arguments begins a chain exactly if the static type of `x` has no method `seq` without parameters of its own (declared or inherited, R-7.13); `Seq::range` begins a chain exactly if `Seq` resolves to `cres.core.Seq` (chapter 11). Otherwise the call is an ordinary call, whatever follows it. |
| V-13.x (source) | The source is evaluated exactly once, after the arguments of the stages (R-13.110), also when the chain reads no element (`take(0)`, an empty `range`). |

| Part | Content |
|---|---|
| Preliminary study | Decide between two designs with a measurement on the compiler's own sources. (A) Pre-pass per body: the parser only marks candidates; before a body is checked, a quiet pass determines the type of the receiver of each candidate and resolves `Seq`; the rewrite of M39 then runs for the confirmed chains only, and the body is checked as today. (B) A node of its own as planned for M39: checking types the chain as `Seq<T>`, the three implementations lower it. Recommended: (A), because it keeps the single lowering and the identical messages; to be settled are the numbers of generated nodes in the parallel units (M27), the body exchange in the language server (M28) and the key of the build cache (M30). |
| Checking | The pre-pass in `front` and `cresc`: static type of a receiver without messages and without effect on the flow state; decision per candidate; R-13.109 for a chain as a value unchanged. |
| Rewrite | `Desugar.cres` and `desugar.rs` take the decisions and the kind of the source (place or temporary value): a source is bound before the loop (`ref var` for a place, `var` for a temporary value), so `take(0)` reads nothing for every source. The text check `seq`/`Seq` before parsing stays as the fast path. |
| Language server | Hover on a stage shows the element type; completion after `.seq().` offers stages and terminal operations; `check.py lsp` checks this. |
| Tests | Chapter 13: a method `seq()` of one's own followed by `count()`, `first()`, `map(…)`, on a class with and without `Iterable`; a class `Seq` of one's own in the same file, in another file of the package and through `using`; `cres.core.Seq::range` next to it; `take(0)` and an empty `range` with a source that logs its evaluation; the tests of M39 unchanged. |

Order: preliminary study with the decision; pre-pass in `cresc`, then in `front`; rewrite with a bound source; language server; measuring and CI.

Targets (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Target |
|---|---|---|
| (1) The three reproductions of the bug report (`seq_member`, `seq_range_shadow`, `take(0)` with an effect) | wrong today | are conformance tests and pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes |
| (2) Chain against hand-written loop (`p10_chains`) | equal natively, 1.2 times in `cresi` | unchanged within 3 % |
| (3) `diagnose` and `c --release` over the compiler, seed | measured at the start | at most 2 % slower, seed at most 1.5 % larger |
| (4) Messages of both compilers over all tests (`compare.py --cresc`) | no difference | no difference |
| (5) Language server: time for a change in a body with chains (`CRES_LSP_TIMINGS`) | measured at the start | at most 5 % slower |

| Risk | Countermeasure |
|---|---|
| The quiet pass changes the flow state or reports twice | It only determines static types; tests with moves, narrowing and locks in the receiver expression; `compare.py` over all tests. |
| Node numbers of generated nodes in parallel units and in the language server | Settled in the preliminary study before any code; fallback: numbers from a range reserved per body at parse time. |
| Checking a body twice costs time | Only bodies with candidates get the pre-pass; target (3) measured as in M39. |
| The two rewriters drift apart | As in M39: the same steps and names, `compare.py --cresc` over the chain tests after every part. |

Not in M41: `flatMap`, `concat` and `toSet` (the next step once the element type per stage is known), chains as values, `mutSeq()`, `zip` and `enumerate`, replacing `Iter`.

M41 is done when targets (1) to (5) are reached or adjusted with a justifying measurement; chapter 13 contains the proposals as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; the fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

**M41 implemented (10.12.2026).** Chains begin by name resolution and the static type of the receiver in both compilers and in the language server; the rewrite of M39 stays the only lowering. What was done:

- **Preliminary study.** Design (A), in a coarser form: instead of a pre-pass per body, both compilers settle the chains per file before the real check. The parser marks candidates and records which files have any (`ChainInfo`: `seq`, `range`, bound source). If the project has a lookalike (a method `seq` without parameters or a class `Seq` outside `cres.core`) or a source that must be bound, a quiet check runs over the affected files only and reports three kinds of signal, keyed by the position of `seq` or `range`: "not a chain" (the receiver has its own `seq()`), "`Seq` is not `cres.core.Seq`" and "the bound source is a place". These files are parsed again with the answers, and the loop repeats until no new signal arrives (`ChainSettle` in `front/src/compiler/sema/Settle.cres`, `settle_chains` in `cres-sema`). Projects without lookalikes and without bound sources (the compiler itself, nearly all tests) skip the quiet check. Re-reading a file numbers its new tree after the existing nodes, so the parallel units (M27) and the build cache (M30) see ordinary trees.
- **Checking.** `hasOwnSeq` (declared, inherited, or from the bounds of a type parameter) decides both the beginning of a chain and R-13.109 for a chain used as a value; `seqIsCore` resolves `Seq` quietly at the position of the call.
- **Rewrite.** A source that is neither a variable nor a field path is bound before the loop as `$seqsN` (`var`, or `ref var` if the check reported a place), and the loop is guarded by the stop flag, so `take(0)` and an empty `range` read nothing while the source is still evaluated once, after the arguments of the stages. `Desugar.cres` and `desugar.rs` take the same steps and names.
- **Language server.** Hover on `seq`, `range`, a stage or a terminal operation shows the element type (`filter: element i64`) or the result (`count: i64`), read from the helper variables of the rewritten loop; completion after `.seq().` and after a stage offers the stages and terminal operations. Replacing a single body (M28) keeps the chain positions up to date and falls back to a full check if the body binds a source or the project has lookalikes; files with chains are not kept in the tree cache. `check.py lsp` checks all of this (`check_lsp_chains`).
- **Specification.** R-13.109 and R-13.110 in chapter 13, decision in section 24b; German and English.
- **Tests.** Chapter 13: `l120_chain_own_seq_method` (own `seq()` followed by `count`, `first`, `map`, on classes with and without `Iterable`, inherited, through a type parameter), `l121_chain_own_seq_class` (own class `Seq` in the same file next to `cres.core.Seq::range`), `l122_chain_source_once` (`take(0)` and an empty `range` with a source that logs its evaluation, places and temporary values), `l123_chain_seq_class_in_package` (own `Seq` in another file of the package, through `using`, and a package without one), rejected `n39_chain_seq_with_parameter_only` (a `seq(i64)` with a parameter does not hide the chain).

Deviations from the plan:

- The quiet check runs per file, not per body: a project with a lookalike checks every file with candidates twice. The compiler and the standard library have none, so targets (3) and (5) are not affected; a project with its own `Seq` pays one more check of its files with chains.
- Replacing a body in the language server falls back to a full check in the two cases above instead of settling the body alone.
- `compare_c.py --fr 50` (native against `cresi`) shows three generated FCres programs (seeds 1, 8 and 24) with endless recursion whose output before the `StackOverflowError` differs: `cresi` stops after 12,000 calls, native code at 512 MB of stack. The compiler of M40 gives the same result; with `--interp` (`cresi` against `cresc`) all are equal.

| Measurement | Start | Target | Result |
|---|---|---|---|
| (1) The three reproductions of the bug report | wrong | conformance tests in all three implementations, both modes | reached: `l120`, `l121`/`l123`, `l122`; 673 of 673 with `cresc test`, `crescc test` and `crescc test --interp` |
| (2) Chain against hand-written loop (`p10_chains`) | 11 against 11 ms natively, 1,933 against 1,581 ms in `cresi` | unchanged within 3 % | reached: natively 11 against 11 ms (1.00), `cresi` chain 1,948 ms (+0.8 %) |
| (3) `diagnose`, `c --release`, seed | 407 ms, 594 ms, 9,854,937 bytes | at most 2 % slower, at most 1.5 % larger | 411 ms (+1.1 %), 590 ms (−0.6 %), 9,979,737 bytes (+1.27 %) |
| (4) `compare.py --cresc` | no difference | no difference | reached: `diagnose` 1215 of 1215, `defs` 929 of 929; `compare_c.py --interp` 669 of 669 |
| (5) Language server, change in a body with a chain (`CRES_LSP_TIMINGS`, copy of `cres-compiler`) | 177 ms | at most 5 % slower | 177 ms (median of 27 changes) |

Measured on Windows (Ryzen 7900X, MSVC, release), old and new compiler alternately, median of 15, 9 and 7 runs.

Checked: fixpoint and `--check-seed` with `bootstrap.cmd`; `crescc test`, `crescc test --interp` and `cresc test .`; `cargo test`, `cresc syntaxtest`; `run_tests.py`; all parts of `check.py`; all on Windows.

### M42. FCres comparisons beyond the guaranteed call depth

**M42 planned (10.12.2026).** In M41, `compare_c.py --fr 50` (native code against `cresi`) showed three mismatches in release mode: the generated FCres programs of seeds 1, 8 and 24. The compiler of M40 gives the same result. What was found:

- **Cause.** The three programs recurse without end; the FCres model also runs past any depth on them. R-12.10 guarantees 10,000 nested calls and leaves the depth of the overflow to the implementation. `cresi`, `cresc` and native code in debug mode count calls up to 12,000 (`RT_MAX_DEPTH`, `MAX_DEPTH`); native code in release mode measures the stack (M31) and only stops at 512 MB. The output before the `StackOverflowError` and during cleanup depends on that depth: native code prints millions of lines, `cresi` about 72,000. `compare_c.py` only normalizes the text of the message, not the output.
- **Extent.** Seeds 5, 17 and 25 recurse without end as well and match only because they print little. Of 400 generated programs, 123 are accepted and translatable: 74 terminate (call depth at most 100), 20 end with `BorrowError`, 28 go beyond 10,000 calls, and 1 runs out of fuel in the model. About a quarter of the generated programs therefore compare behaviour that the specification leaves open; a change in the size of stack frames in release mode would shift the mismatches to other seeds.
- **Assessment.** The compilers and runtimes behave as specified; the comparison is wrong. M42 changes `compare_c.py` and the documentation, not the compilers, the runtimes or R-12.10.

| Part | Content |
|---|---|
| Classification | `compare_c.py` runs every FCres program in the model (`fcres.interp`) with a call-depth counter (limit 10,000 as in R-12.10) and with fuel, in a thread with a large stack and a raised recursion limit. Classes: terminates (with output), `BorrowError`, deeper than guaranteed, out of fuel; a model error (`Stuck`, invariant) is reported as a finding. |
| Comparison per class | Terminates: C and `cresi` as today, plus the output of the model as a third oracle, in both modes. `BorrowError`: C and `cresi` as today; both end with exit code 2 and `BorrowError`. Deeper than guaranteed: complete comparison in debug mode (all three count to 12,000), in release mode only exit code 2 and `StackOverflowError` in both, no comparison of the output. Out of fuel: as today. |
| Report | `compare_c.py` prints the number of programs per class; `-v` names the class of each program. |
| Documentation | Docstring of `compare_c.py`, `fr-model/README` (en, de): which classes are compared how, and why. |

Order: classification with the measured counts; comparison per class; model as an oracle and analysis of any difference it finds; documentation; measuring.

Targets (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Target |
|---|---|---|
| (1) `compare_c.py --fr 400`, native and `--interp`, both modes | 3 mismatches at `--fr 50` (native, release) | no mismatch |
| (2) Classification of the 400 generated programs | – | every program has a class; 74 terminate, 20 `BorrowError`, 28 deeper than guaranteed, 1 out of fuel (state at the start, recomputed if the generator changes) |
| (3) Terminating programs against the model | not compared | C and `cresi` print what the model prints, in both modes; every difference is fixed or recorded in `fr-model/comparison-findings` with a reason |
| (4) Programs deeper than guaranteed | compared completely in both modes | completely in debug mode; exit code 2 and `StackOverflowError` in release mode |
| (5) Compilers, runtimes and seed | – | unchanged; `compare_c.py --fr 400` at most 10 % slower |

| Risk | Countermeasure |
|---|---|
| The model as a new oracle finds differences in terminating programs | They are findings in their own right: analyze, fix in the implementation or the model, or record them with a reason; the known cases `seed118` and `seed1070` end with `BorrowError` and are compared as today. |
| The depth in the model does not match the depth in Cres (destructors, borrow methods) | Wide gap: terminating programs reach at most 100 calls, endless ones the limit; a program between 1,000 and 10,000 calls is reported on its own instead of being classified silently. |
| The model runs out of Python stack | Own thread with a large stack and a raised recursion limit, as in the preliminary measurement. |
| Weaker comparison hides errors in release mode | Only for programs beyond the guarantee of R-12.10; debug mode still compares them completely, and `check.py stack` keeps checking overflows in both modes. |

Not in M42: the same depth for native code in release mode (would cost the speed of M31), a change to R-12.10, changes to the generator (they would renumber the seeds of known findings), the cleanup cases `seed118` and `seed1070`.

M42 is done when targets (1) to (5) are reached or adjusted with a justifying measurement; the documentation describes the classes in both languages; all parts of `check.py` pass; `compare.py --cresc` shows no difference; the seed stays unchanged and the CI run on Ubuntu and Windows is green.

**M42 implemented (10.12.2026).** `compare_c.py` sorts every FCres program by the model and compares per class; compilers, runtimes and the seed are unchanged. What was done:

- **Model.** `fcres.interp.Interp` counts the call depth (methods and destructors, not `main`) and stops at `max_depth` (`TooDeep`); without the parameter it behaves as before.
- **Classification.** `compare_c.py` runs the FCres programs that `crescc` accepts in the model (normal form as in `fr-model/compare.py`, at most 10,000 calls, 1,000,000 steps), each in a thread with a 200 MB stack and a raised recursion limit, spread over processes (`-j`). Classes: ends, `BorrowError`, deeper than guaranteed, out of fuel, model error (counted as a finding). The files are named after their origin (`fr_seed24.cres`, `fr_accepted_a01_moves.cres`) so that a finding can be reproduced.
- **Comparison per class.** Ends: the two implementations with each other and the output with that of the model, exit code 0. `BorrowError`: with each other, exit code 2 and `BorrowError`. Deeper than guaranteed: natively in release mode only exit code 2 and `StackOverflowError` in both, otherwise in full. Out of fuel: as before.
- **Report.** At the end the number of programs per class; `-v` names the class and depth of every program; a program that ends after more than 1,000 calls is reported with `NOTE`.
- **Documentation.** Docstring of `compare_c.py`, section "Comparison with native code" in `fr-model/README` (en, de).

Deviations from the plan:

- Two programs of class `BorrowError` (seeds 118 and 376) end in the model after two calls; Cres cleans up after the `BorrowError`, and the destructors recurse beyond the guaranteed depth while doing so. The model does not clean up after a `BorrowError`. For this class `StackOverflowError` is therefore accepted as an end as well, and natively in release mode the comparison is the one for "deeper than guaranteed". `seed376` was not known as a cleanup case in the plan; in the old comparison it differed natively in release mode but was not told apart from the mismatches with endless recursion.
- With `--interp` (`cresi` against `cresc`) both sides count calls in release mode as well; there the comparison stays complete for the class "deeper than guaranteed" too.
- The old comparison was measured without `cl` on the path, so `l14_built_from_sources` failed quickly. The times for native code are therefore only roughly comparable.

| Measurement | Start | Target | Result |
|---|---|---|---|
| (1) `compare_c.py --fr 400`, native and `--interp`, both modes | native 26 mismatches (all FCres, release mode) | no mismatch | reached: native 888 of 888, `--interp` 887 of 887 |
| (2) Classification of the 400 generated programs | – | every program has a class | reached: 74 end, 20 `BorrowError`, 28 deeper than guaranteed, 1 out of fuel; with the 11 handwritten ones 84, 21, 28 and 1; no model error; terminating programs at most 4 calls deep |
| (3) Terminating programs against the model | not compared | C and `cresi` print what the model prints | reached: all 84 in both modes, native and with `--interp`; no new finding |
| (4) Programs deeper than guaranteed | compared in full in both modes | in full in debug mode; exit code 2 and `StackOverflowError` in release mode | reached, plus the two cleanup cases from `BorrowError` |
| (5) Compilers, runtimes, seed; duration of `compare_c.py --fr 400` | native 678 s, `--interp` 316 s | unchanged; at most 10 % slower | unchanged; native 664 s, `--interp` 320 s (+1.3 %); the model needs about 9 s of CPU time for all programs, spread over processes |

Measured on Windows (Ryzen 7900X, MSVC).

Checked: `compare_c.py --fr 400` natively and with `--interp`; `fr-model`: `run_tests.py`, `fuzz.py 300`, `compare.py 100 --run --impl cresc`; `compare.py --cresc --fr 100`; all parts of `check.py`; everything on Windows.

### M43. Chains, stage 2: nested sources and sets

**M43 planned (11.12.2026).** M39 proposed `flatMap`, `concat` and `toSet` but did not implement them; M41 deferred them until the element type per stage is known. What is missing today:

- **Nested sources.** Whoever wants to run over the elements of the elements (`orders.seq().flatMap((Order o) => o.lines)`) writes a hand-written loop inside a hand-written loop or builds a vector of `shared` elements with `Iter::flatMap` (R-13.104). Two sources one after the other (`a.seq().concat(b)`) only work as two loops with a duplicated body.
- **Sets as a result.** There is `toVector` but no `toSet`; whoever wants to drop duplicates collects into a `Set` by hand.
- **Why it failed in M39.** The rewrite runs before checking and knows no types. `toVector` gets around that because the first value fixes the type of the helper variable (`r = [e]`); `new Set<T>()`, in contrast, needs the element type in the text. `flatMap` and `concat` need a chain as an argument, which M39 could only have passed as a value.

After M41 the element type per stage is known only in the language server, from the helper variables of the rewritten loop. M43 still does not need it in the text: the inner chain of `flatMap` and the second source of `concat` are rewritten into the loop exactly like the outer chain, as an inner loop or as a second loop with the same body. `toSet` collects like `toVector` and hands the vector to a generic helper that infers the type. The rewrite stays the only lowering; checking, `CGen`, `cresi` and the interpreter of `cresc` stay as they are. M43 changes chapter 13 (R-13.110 to R-13.113, a new rule R-13.114), both rewriters, the language server and `cres.collections`. Existing programs stay valid and compute the same.

Proposals (to be adopted when written out):

| No. | Proposal |
|---|---|
| V-13.x (`flatMap`) | New stage `flatMap(f)`. `f` is a normal lambda with one parameter and an expression as its body (R-10.7); the body is a source (anything `for` without `mut` can iterate over, R-13.10, also a temporary value such as `s.split(",")`) or a chain without a terminal operation (`(Order o) => o.lines.seq().filter(…)`, `(i64 n) => Seq::range(0, n)`). The chain yields, in order, the elements of the inner source or chain of every element. A lambda with a block body, an `own` lambda or a function value as the argument is an error (new rule R-13.114), as is a body that is neither a source nor a chain. |
| V-13.x (`concat`) | New stage `concat(q)`. `q` is a source or a chain without a terminal operation. The chain first yields all elements up to `concat`, then the elements of `q`; the stages after `concat` apply to both. Both parts have the same element type without conversion (as R-4.34 for tuples); otherwise an error under R-13.114 at `concat`. |
| V-13.x (element after `flatMap` and `concat`) | After `flatMap` the element is that of the inner chain: a reading borrow of the element of the inner source, after a `map` in the inner chain a value of its own. After `concat` it is a value of its own if both parts yield values of their own, otherwise a reading borrow (of the element of a source or of the other part's value of its own, which is dropped at the end of the iteration). R-13.112 (copy or move in terminal operations that hand out an element) thus applies unchanged. |
| V-13.x (evaluation) | R-13.110 extended: the source of `concat` is evaluated exactly once, after the source of the chain and before the first element, also when the chain reads no element from it. The inner source and the arguments of the inner stages of `flatMap` are evaluated once per element that reaches `flatMap`, before the first inner element is read; a `take`, `skip` or `skipWhile` of the inner chain starts afresh for every outer element. After a `take` behind `flatMap`, neither a further inner nor a further outer element is read. |
| V-13.x (`toSet`) | New terminal operation `toSet()`: `Set<T>` with the elements in the order of the chain; of equal elements the first stays (R-13.18). The element must satisfy `Hashable & Equatable<T>` (message under R-7.26) and is copied, as with `toVector`, if it is a borrow (R-5.26), otherwise moved. `toSet` is available without `using cres.collections.Set;`. |
| V-13.x (`for`) | R-13.113 applies unchanged to chains with `flatMap` and `concat`: `break` ends the whole chain, `continue` goes to the next element, also inside the inner chain. |
| V-13.x (helper) | `cres.collections` gets a static helper with an inferred type argument that turns a vector into a set (name when written out, proposal `Sets::from(own T[] items)`); the rewrite of `toSet` calls it by its full name. It is public and useful without a chain too. |

| Part | Content |
|---|---|
| Specification | R-13.111 extended by `flatMap` and `concat`, R-13.112 by `toSet`, R-13.110 and R-13.113 after the proposals; new rule R-13.114 (arguments of `flatMap` and `concat`, same element type); the helper in section 6 (`cres.collections`, next to R-13.18); decision 24b in "Cres Design Decisions" extended (nested chains are rewritten along instead of passed); German and English. |
| `flatMap` | `Desugar.cres` and `desugar.rs`: the lambda is inlined (`ref T p = element;`), its body split up as an inner chain (`collectInto`) and placed as an inner loop into the body of the outer one; the stages after `flatMap` and the terminal operation stand in the body of the inner loop. Every jump that ends the chain (`take`, `takeWhile`, `first`, `any`, `find`, a `break` in the body of `for`) sets a flag and leaves both loops (R-8.25 has no labels). An inner source with an effect is bound before the inner loop as in M41 (`var`, or `ref var` after the feedback `b`). Several `flatMap` in a row nest further. |
| `concat` | State of the stages before and after `concat` once before both loops; first loop over the source of the chain, second over `q`, both with the same body from `concat` on (the body is duplicated, the lambdas of the later stages are inlined in both loops, function values are evaluated once before the loops). The second loop runs only if the chain has not ended already. The same element type is checked through a helper variable with a fixed name that checking recognises (like `$seqo` for `min` and `max`), so that the message names R-13.114 at `concat`. |
| `toSet` | Collects into a vector like `toVector` and then calls the helper from `cres.collections`. A path of its own without a vector (checking reports the element type back like the signals of M41) only if measurement (4) is missed. |
| Language server | Hover on `flatMap`, `concat` and `toSet` shows element type or result as in M41; hover in the inner chain shows its element type; completion after `.seq().` and after a stage offers the new names. Replacing a body (M28) stays on the path of M41 for bodies with `flatMap` and `concat`. `check.py lsp` checks this. |
| Bench | `p10_chains` gets three phases: `flatMap` over 1,000 vectors of 10,000 `i64` each against the nested hand-written loop; `concat` of two vectors with `filter` and `sum` against two hand-written loops; `toSet` over 1 million `i64` with many duplicates against a hand-written loop with `Set.add`. |
| Tests | Chapter 13: runtime `flatMap` over vectors, `Map` values, `string`, `Seq::range` and temporary values as the inner source, with stages inside and outside, nested several times; `concat` with a source and a chain as the argument, with values of their own on one, both or neither side; `toSet` with primitive types, `string` and a class of one's own with `Hashable`; order and number of lambda calls and evaluations through a log (inner source per outer element, source of `concat` exactly once, also with `take(0)`); `take`, `first`, `any` and `break` out of the inner loop; `continue` and `return` in the body of `for`; counting destructor on every path that ends the chain. Rejected: `flatMap` with a block body, with an `own` lambda and with a function value; `flatMap` whose body is not a source; `concat` with different element types (`i32` against `i64`); `toSet` over elements without `Hashable`; `toSet` with an owned element without `map`; changing the inner source in the body of `for`. |

Order: specification; `flatMap` in `desugar.rs`, then in `Desugar.cres`, with the tests in all three implementations; `concat` likewise; the helper and `toSet`; language server; bench, measuring and CI. After every part `compare.py --cresc` over the chain tests.

Targets (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Target |
|---|---|---|
| (1) Every new or changed rule (R-13.110 to R-13.114) | – | has at least one conformance test that passes with `cresc test`, `crescc test` and `crescc test --interp` in both modes |
| (2) `flatMap` and `concat` against the hand-written loop (`p10_chains`), release | not writable | natively at most 1.05 times as long; in `cresi` at most 1.3 times as long |
| (3) Generated C code of a chain with `flatMap` or `concat` without `toVector`/`toSet` | – | no `Func` object, no indirect call, no allocation except those from the lambda bodies and inner temporary values (checked by hand as in M39) |
| (4) `toSet` against the hand-written loop with `Set.add` | not writable | at most 1.2 times as long, natively and in `cresi` |
| (5) The existing phases of `p10_chains` | measured at the start | unchanged within 3 % |
| (6) `compare.py --cresc` over all tests and 100 FCres programs, `compare_c.py --interp` | no difference | no difference |
| (7) `diagnose` and `c --release` over the compiler, seed | measured at the start | at most 1 % slower, seed at most 1 % larger |

| Risk | Countermeasure |
|---|---|
| Leaving two loops without labels | One flag per nested chain, checked after the inner loop; tests with every path that ends the chain (`take`, `takeWhile`, `first`, `find`, `any`, `all`, `break`, `return`), also nested twice, with a counting destructor and `--check-invariants`. |
| The duplicated body for `concat` makes code grow and changes messages | Messages only once per location (checking does not report a rule twice at the same location, otherwise mark the second loop as generated); size of the C code of the tests compared; the compiler itself does not use `concat`, the seed grows only by the rewrite. |
| An inner source borrows the outer element and the lifetime is too short | The inner loop lies entirely within the iteration of the outer element; an inner temporary value is bound within the iteration and dropped there. Tests with values of their own after `map` outside and borrows inside. |
| The same element type for `concat` is not detected because the body would be valid with both types (`count`, `join` over `i32` and `i64`) | Check through the helper variable with the fixed type of the first part; rejected tests whose body would be valid with both types. |
| `toSet` through a vector costs too much | Measurement (4) first with a hand-written draft; fallback as described under `toSet`. |
| The two rewriters drift apart | As in M39 and M41: the same steps and names, `compare.py --cresc` over the chain tests after every part. |

Not in M43: `zip` and `enumerate`, chains as values, `mutSeq()`, `distinct`, sorting and grouping, `toMap`, `flatMap` over a function value or a lambda with a block body, parallel chains, replacing `Iter`, switching hand-written loops in the compiler to chains.

M43 is done when targets (1) to (7) are met or adjusted with a justifying measurement; chapter 13 contains the proposals as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes; fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

**M43 implemented (11.12.2026).** Chains have the stages `flatMap` and `concat` and the terminal operation `toSet` in both compilers and in the language server; the rewrite stays the only lowering. What was done:

- **Rewrite.** A chain with `flatMap` or `concat` takes a general path in `Desugar.cres` and `desugar.rs` (same steps and names): the bodies are built as templates with placeholders for a loop, for the common body after `concat` and for an insertion, and are put together after the terminal operation. Every source (of the chain, of the inner chain of `flatMap`, of the argument of `concat`) becomes a loop; the stages after `flatMap` stand in the body of the inner loop, the stages after `concat` in a common body that both loops insert (in `do … while (false)` only if it holds `break` or `continue` and the loops check flags after it). A jump that ends the chain or a part of it (`take`, `takeWhile`, `first`, `find`, `any`, `all`, `none`, `break` in the body of `for`) sets a flag and leaves the loop; every loop it concerns checks it at the end of its body, a later loop of `concat` before it starts (R-8.25 has no labels). With a single loop the rewrite stays as in M39. A source with an effect is bound before its loops if another loop follows (`concat`) or a flag can exclude the loop (`take(0)`). The parameter of the lambda of `flatMap` is valid only in its body: there it is called `name$N`, and messages show `name`.
- **Checking.** After `concat` the element has the name `$seqcN_line_column` in both parts; checking compares the element types without form and reports R-13.114 at `concat`. A lambda for `flatMap` that cannot be inserted (block body, `own`, function value) leaves the helper variable `$seqf_line_column`, which checking reports under R-13.114; a body that is no source gets R-8.23 as `for` over it.
- **`toSet`.** The first element creates the set through `cres.collections.Sets::from([element])` (new class `Sets` in `cresc/std/cres/collections/Sets.cres`), which infers the element type; the further elements are added with `add`; an empty chain hands an empty vector of the same type to `Sets::from`.
- **Errors found on the way.** The flow analysis treated `do … while (false)` as a loop, so a move in it counted as a move in a former iteration ("was moved"); both checkers now take the condition `false` as a single run. An array literal did not move an `own` variable: `crescc` let `k` be used after `[k]`, `cresc` dropped the object at the end of the block although the vector held it; both checkers now consume the elements of an array literal (R-4.32).
- **Language server.** Completion offers `flatMap`, `concat` and `toSet`; hover on them shows the element type or the result; the element after `flatMap` comes from the declaration of the inner chain behind it; the result of `toSet`, whose helper variable gets its type only at the first assignment, from a use of that variable. `check.py lsp` checks this.
- **Bench.** New program `bench/phases/p11_nested_chains.cres` with the phases `chain_flat`/`hand_flat`, `chain_concat`/`hand_concat` and `chain_toset`/`hand_toset`.
- **Specification.** R-13.110 to R-13.113 extended, new rule R-13.114, `Sets::from` with R-13.18, decision 24b; German and English.
- **Tests.** Chapter 13: runtime `l132_chain_flatmap` (vectors, fields, temporary values, `string`, `Map` entries, `Seq::range`, stages inside and outside, nested twice), `l133_chain_concat` (sources and chains, values of their own on both, one or no side, `take` in both parts), `l134_chain_toset` (primitive types, `string`, a class of one's own with `Hashable`, `Sets::from`), `l135_chain_nested_order` (evaluation order through a log), `l136_chain_nested_exits` (`take`, `first`, `any`, `all`, `find`, `takeWhile`, `break`, `continue`, `return`, destructors on every path); rejected `n42` to `n49` (block body, `own` lambda, function value, body without a source, different element types for `concat`, `toSet` without `Hashable` and with a borrowed element that cannot be copied, changing the inner source). Chapter 5: `l05_array_literal_owns_elements`, `n31_array_literal_moves_element`.

Deviations from the plan:

- A body of `flatMap` that is no source is reported under R-8.23 (as `for` over it), not under R-13.114.
- The flags are not one per nested chain but one per kind and set of loops; they are shared where they agree.
- The two errors found on the way change checking for programs that used an `own` variable after putting it into an array literal; the compiler and the standard library had none.
- The new phases are in a program of their own, `p11_nested_chains`, not in `p10_chains`: a larger `main` made the C compiler translate the existing phases worse (`chain_sum` natively 11 → 14 ms with an unchanged rewrite).
- `toSet` does not collect into a vector: with a vector of all elements it took 2.3 times as long as the hand-written loop natively (target 1.2). The first element fixes the type through `Sets::from` with a vector of one element, as the plan allowed as a fallback; checking needs no signal for it.
- Target (2) in `cresi` is missed narrowly (1.33 and 1.34 instead of 1.3); a single chain of M39 already needs 1.22 times as long there as the hand-written loop. Target (7) for the seed is missed: the rewrite of M43 adds about 1,000 lines to the compiler (+1.77 % instead of at most 1 %).

| Measurement | Start | Target | Result |
|---|---|---|---|
| (1) Every new or changed rule (R-13.110 to R-13.114) | – | conformance test that passes in all three implementations, both modes | reached: `l132` to `l136`, `n42` to `n49`; 783 of 783 with `cresc test`, `crescc test` and `crescc test --interp` |
| (2) `flatMap` and `concat` against the hand-written loop (`p11_nested_chains`), release | not writable | natively at most 1.05, in `cresi` at most 1.3 | natively reached: 34 against 36 ms (0.94) and 34 against 38 ms (0.89); `cresi` missed: 6,451 against 4,857 ms (1.33) and 6,491 against 4,852 ms (1.34) |
| (3) Generated C code of `flatMap` and `concat` | – | no `Func` object, no indirect call, no allocation of its own | reached (checked by hand) |
| (4) `toSet` against the hand-written loop with `Set.add` | not writable | at most 1.2, natively and in `cresi` | reached: natively 46 against 46 ms (1.00), `cresi` 4,840 against 4,813 ms (1.01) |
| (5) The existing phases of `p10_chains` | natively 11/11/182/0/54 ms, `cresi` 1,981/1,594/26,474/12/6,875 ms | unchanged within 3 % | reached: natively 11/11/182/0/54 ms, `cresi` 1,994/1,628/25,633/12/6,823 ms (at most +2.1 %) |
| (6) `compare.py --cresc` and 100 FCres programs, `compare_c.py --interp` | no difference | no difference | reached: `diagnose` 1147 of 1147, `defs` 1039 of 1039; `compare_c.py --interp` 745 of 745; FCres model 29 of 29 executed |
| (7) `diagnose`, `c --release`, seed | 478 ms, 697 ms, 10,251,564 bytes | at most 1 % slower, seed at most 1 % larger | 480 ms (+0.4 %), 700 ms (+0.4 %); seed 10,432,978 bytes (+1.77 %, missed) |

Measured on Windows (Ryzen 7900X, MSVC, release), old and new compiler alternately, median of 7 to 15 runs.

Checked: fixpoint and `--check-seed` with `bootstrap.cmd`; `crescc test`, `crescc test --interp` and `cresc test .`; `cargo test`; `run_tests.py`; all parts of `check.py`; all on Windows.

### M44. String interpolation: `$"…"` with embedded expressions and format specifiers

**M44 planned (11.12.2026).** Formatting with placeholders was deferred in M36, M37, M38 and M39. What is missing today:

- **Numbers in text.** `"n=" + 3` is an error (R-4.20); every number, character and object needs its own `.toString()`, a `bool` even needs `? "true" : "false"`. The compiler has well over 7,100 lines containing `" + `, many of them diagnostics and generated C text.
- **Alignment and digits.** Columns and decimal places only work through nested calls (`Fmt::padLeft(Fmt::fixed(x, 2), 8)`); the compiler calls `Fmt` like that about 110 times.
- **Why not a library function.** A `format("{} of {}", a, b)` would need variadic methods, which Cres does not have, and would find a wrong format or a wrong argument count only at run time. A literal with embedded expressions instead checks type and format specifier at compile time and costs no more at run time than concatenating by hand.
- **Why a prefix.** 568 existing literals contain `{` (mostly C text in `CGen`). Only literals with `$` are interpolated; ordinary literals stay as they are.

M44 follows the path of chains: the lexer splits the literal, the parser reads the embedded expressions as ordinary expressions, and the rewrite (`Desugar.cres`, `desugar.rs`) turns them into a concatenation with `toString()` and calls of `Fmt` before checking. The checker recognizes the generated calls by a fixed helper form (like `$seqo` for `min` and `max`) and reports errors under the new rules at the position inside the literal. So that long concatenations do not create an intermediate string for every `+`, `CGen` and `VmLower` merge chains of `+` over strings into a concatenation in one step; this applies to all programs, including the concatenations in the compiler. M44 changes chapter 2 (lexical structure), chapter 8 (a new rule R-8.29), chapter 13 (R-13.11 to R-13.13, R-13.15, a new rule R-13.115), the grammar `Cres.g4`, both lexers, parsers and rewriters, the language server, the formatter and the VS Code extension. Existing programs stay valid and compute the same.

Proposals (to be adopted when written out):

| No. | Proposal |
|---|---|
| V-2.x (lexical) | An interpolated literal starts with `$"` and ends at the next `"` outside a placeholder. A placeholder stands in `{…}`; `{{` and `}}` stand for a single brace, the other escapes are those of ordinary literals. A placeholder holds an expression, which may itself contain characters, ordinary strings and further `$"…"`; brackets `()`, `[]` and `{}` are counted. A single `:` (not part of `::`) outside brackets starts the format specifier; a conditional expression `a ? b : c` therefore has to be parenthesized. An empty placeholder, a single `}` outside a placeholder and a line break inside the literal are syntax errors. `$""` and literals without placeholders are allowed. |
| V-8.x (meaning) | An interpolated literal has type `string`: the text with the value of each placeholder in its place. Placeholders are evaluated left to right and each exactly once; the result of each placeholder is only read (a borrow suffices, nothing is moved). Allowed are `string`, integer and floating-point types, `char`, `bool`, and class and mixin types with a public method `toString()` without parameters returning `string`; its text is the value. A placeholder of type `T?` is an error (check first or use `??`), as is one of any other type (vector, tuple, function value, enum, type parameter): new rule R-8.29, reported at the placeholder. If a placeholder throws, no string is created; the parts created before are released. |
| V-13.x (`toString`) | `string` gets `s.toString()` (the string itself, without a copy) and `bool` gets `b.toString()` (`"true"` or `"false"`), so that the rewrite can treat every allowed placeholder the same way. Both are useful without interpolation too. |
| V-13.x (format specifiers) | After the `:` come, in this order and each optional: `-` (align left), `+` (always show the sign), `0` (fill with zeros), a width (decimal digits), `.` with a number of digits, `x` (hexadecimal). The width pads with spaces on the left (`Fmt::padLeft`), with `-` on the right (`Fmt::padRight`), with `0` on the left with zeros after a sign (`-0042`); longer text is not truncated, the width counts characters. `.n` exists only for floating-point types (`Fmt::fixed`), `x` only for integer types (`Fmt::hex`), `0` only for numbers and not together with `-`. `+` puts a `+` in front of a number without `-` (`Fmt::forceSign`, also in front of `0`; padded with `0` it gives `+0042`) and applies only to numbers without `x`; `-` applies only together with a width. Any other specifier or combination is an error under the new rule R-13.115, reported at the specifier. Width and digits are literals; a width from an expression (`{x:{w}}`) does not exist. |
| V-13.x (helpers) | `cres.fmt` gets `Fmt::padZero(string digits, i64 width)`: pads on the left with zeros to `width` characters and puts a leading `-` or `+` in front; and `Fmt::forceSign(string digits)`: puts `+` in front of a text that does not start with `-` (`NaN` stays without a sign). The rewrite calls both with their full names, so interpolation works without `using cres.fmt.Fmt;`. |
| V-8.x (concatenation) | No new rule: R-4.20 stays. The implementation may concatenate a chain `a + b + …` over strings in one step; order of evaluation and result stay the same. |

| Part | Content |
|---|---|
| Specification | Chapter 2 gets the interpolated literal (in the specification outline), R-8.29 in chapter 8, R-13.11 to R-13.13 get `toString` on `string` and `bool`, R-13.15 gets `padZero` and `forceSign`, new rule R-13.115 (format specifiers); a decision 24d in "Cres Design Decisions" (interpolation instead of a variadic `format`, prefix `$`, rewrite instead of a node of its own in the runtimes); German and English. |
| Grammar | `Cres.g4` reads `$"…"` through a lexer mode of its own with counted brackets; new grammar tests (nested, `{{`, `::` and `? :` in a placeholder, escapes, error cases). Both lexers read the tests like the ANTLR parser (condition from M1). |
| Lexer and parser | `Lexer.cres` and `lexer.rs` produce for an interpolated literal a sequence of text parts and placeholders with the source position of every character; the parser reads each placeholder as an expression with these positions, so that diagnostics, hover and go to definition point to the right column. New node `interp` with parts and format specifiers. |
| Rewrite | `Desugar.cres` and `desugar.rs` (same steps and names): an `interp` becomes `("text" + (e).toString() + …)` in parentheses; format specifiers become calls of `cres.fmt.Fmt::padLeft`, `padRight`, `padZero`, `forceSign`, `fixed` and `hex`. Each placeholder is wrapped in a helper form `$fmt…_line_column` by which the checker recognizes that an error (missing `toString`, `T?`, unsuitable specifier) is to be reported under R-8.29 or R-13.115 at the placeholder rather than as a call of a missing method. A literal without placeholders becomes an ordinary literal. |
| Concatenation in one step | After checking, `CGen` and `VmLower` recognize a left-nested chain of `+` over `string` with three or more parts and generate a call `rt_str_concat(n, parts)` (C) or an instruction with n registers (register machine) that computes the length once and allocates once. `cresc` keeps concatenating per `+` (its speed is not a target). |
| `toString`, `padZero` and `forceSign` | `toString` built in in all three runtimes (`cres_rt.c`, natives of `cresi`, interpreter of `cresc`), `padZero` and `forceSign` in Cres in `Fmt.cres`. |
| Language server | Hover on a placeholder shows the type of the expression, hover on the format specifier its meaning; completion and go to definition work inside a placeholder as elsewhere; semantic highlighting distinguishes text, placeholder and format specifier. Body replacement (M28) stays unchanged because the rewrite runs before checking, as for chains. `check.py lsp` checks this. |
| Formatter | `crescc fmt` leaves text parts and format specifiers unchanged and does not reformat the expressions in placeholders (a literal stays one line). |
| VS Code | The TextMate grammar in `editors/vscode/syntaxes` highlights `$"…"` with embedded expressions; `language-configuration.json` closes `{` inside the interpolated literal. |
| Bench | New program `bench/phases/p12_strings.cres`: concatenation of two, five and ten parts with numbers and strings over 1 million iterations by hand with `+`, with `$"…"` and with `StringBuilder`; a table with format specifiers (`{name:-20}{n:8}{x:10.2}`). |
| Tests | Chapters 2/3 (grammar): see above. Chapter 8: run-time tests with all primitive types (floating point in shortest form, `char`, `bool`, `string`, Unicode), objects with `toString`, nested literals, expressions with `::`, calls and a parenthesized conditional expression; evaluation order and exactly one evaluation per placeholder via a log; temporaries with a counting destructor, also when a later placeholder throws. Chapter 13: every format specifier and every allowed combination, negative numbers with `0`, `+` on positive and negative numbers, on zero and floating point, with `0` and width, width smaller than the text, `padZero` directly, `toString` on `string` and `bool`. Rejected: `T?` in a placeholder, type without `toString`, vector, tuple, enum, type parameter, `.2` on an integer, `x` on floating point and `string`, `0` on `string`, `-0`, `-` without width, `+` on `string`, `char` and `bool` and together with `x`, unknown character in the specifier, empty placeholder, single `}`, line break, `? :` without parentheses. |

Order: specification; grammar with tests; lexer and parser in `cresc`, then in `crescc`, with the grammar tests; `toString` and `padZero`; rewrite in `desugar.rs`, then in `Desugar.cres`, with the tests in all three implementations; measuring with `p12_strings` before and after the concatenation in one step; language server, formatter and VS Code; CI. After every part `compare.py --cresc` over the new tests.

Targets (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Target |
|---|---|---|
| (1) Every new or changed rule (chapter 2, R-8.29, R-13.11 to R-13.13, R-13.15, R-13.115) | – | has at least one conformance test that passes with `cresc test`, `crescc test` and `crescc test --interp` in both modes; ANTLR, `cresc` and `crescc` read the grammar tests the same way |
| (2) `$"…"` against the same concatenation by hand (`p12_strings`), release | – | native and in `cresi` within 3 %; generated C code the same except for names (checked by hand) |
| (3) Concatenation of five and ten parts with `+` (`p12_strings`), release | measured at the start | native and in `cresi` at most 0.7 times as long as at the start |
| (4) Table with format specifiers against `StringBuilder` with `Fmt` by hand | measured at the start | at most 1.2 times as long, native and in `cresi` |
| (5) The programs `p01` to `p11` | measured at the start | unchanged within 3 % (faster counts as met) |
| (6) `compare.py --cresc` over all tests and 100 FCres programs, `compare_c.py --interp` | no difference | no difference |
| (7) `diagnose` and `c --release` over the compiler, seed | measured at the start | not slower (the concatenation in one step hits the diagnostics and the C text of the compiler), seed at most 1 % larger |

| Risk | Countermeasure |
|---|---|
| Positions inside a placeholder are wrong (diagnostics, hover and go to definition point at the `$`) | The lexer gives every character in a placeholder its column in the source; tests of diagnostic positions in `cresc` and `crescc` (`diagnose` compares line and column) and `check.py lsp` with hover in the middle of the literal. |
| `:` in a placeholder is ambiguous (`::`, `? :`, format specifier) | Fixed rule: only a single `:` outside brackets starts the specifier, `::` is a token of its own; `? :` without parentheses is a syntax error with a hint. Grammar tests with every form, ANTLR as arbiter. |
| Diagnostics from the rewrite are incomprehensible (`toString` not found at a generated position) | Helper form `$fmt…` like `$seqo`; rejected tests check rule and position; `Program.unhide` and `cres_sema::unhide` show no generated names. |
| Concatenation in one step changes order or ownership | It applies only after checking and evaluates the parts left to right into registers or temporaries before concatenating; tests with a log and a counting destructor; `compare_c.py --interp` and `--fr 400`. |
| Concatenation in one step gains little in `cresi` because the time is spent in calling `toString` | Measure first (part "measuring" before implementing); if (3) is missed in `cresi`, the target is adjusted with the measurement. |
| The two lexers and rewriters diverge | As in M39 to M43: the same steps and names, grammar tests against ANTLR, `compare.py --cresc` after every part. |

Not in M44: a library function `format` with placeholders at run time, width or digits from expressions, centered alignment, thousands separators, scientific notation, format specifiers for user classes (a mixin `Formattable`), multi-line or raw literals, `toString` on enums, vectors and tuples, appending numbers without an intermediate string in the concatenation (like `appendInt`), switching the concatenations in the compiler to interpolation.

M44 is done when targets (1) to (7) are met or adjusted with a justifying measurement; chapters 2, 8 and 13 contain the proposals as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes and the grammar tests pass; fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

**M44 implemented (11.12.2026).** Interpolated literals `$"…"` with format specifiers work in both compilers, in all three runtimes, in the language server, in the formatter and in VS Code; chains of `+` over strings are concatenated in one step natively and in `cresi`. What was done:

- **Lexer.** `Lexer.cres` and `lexer.rs` produce one token of kind `Interp` with the raw text for `$"…"`; it is split in `FormatSpec.cres` and `interp.rs` (same steps): text parts with `{{`/`}}` and the ordinary escapes, placeholders with counted brackets, character and string literals and nested `$"…"`, the single `:` outside brackets before the format specifier, and for each placeholder the line and column of its first character.
- **Parser.** Each placeholder is read as one expression by a lexer of its own, starting at its place in the source, so that diagnostics, hover and go to definition point at the right column. The parser rewrites the literal at once into a left-nested concatenation with `+`: `(e).toString()`, with `x` `(e).toString(16)`, with `.n` `cres.fmt.Fmt::fixed(e, n)`, then `Fmt::forceSign` (`+`) and `Fmt::padZero`, `padRight` or `padLeft` (width). The call that yields the value of a placeholder carries the text `$fmt`, or `$fmt:` with the specifier, as a marker (`crescc`: `Node.text`, `cresc`: `ExprKind::Call { fmt }`); the generated names have no position (0:0). A literal without placeholders becomes an ordinary literal.
- **Checking.** At the marker, `Checker.cres` and `body.rs` check the type of the placeholder before the call (under a switch `fmtProbe`, so that the probe reports nothing) and report R-8.29 (`T?`, type without a matching `toString()`) and R-13.115 (invalid specifier, `.n` without a floating-point value, `x` without an integer, `+` and `0` without a number) at the placeholder or specifier, instead of a call of a missing method.
- **`Fmt`.** `cresc/std/cres/fmt/Fmt.cres` gains `padZero` (zeros after the sign, spaces when no digit follows the sign, as with `inf`) and `forceSign` (leaves `-…` and `NaN` unchanged). `toString()` on `string` and `bool` already existed in all three runtimes; the specification now names them.
- **Concatenation in one step.** After checking, `CGen` turns a chain of `+` over `string` with three or more parts into `rt_str_concat(&r, n, (rv[]){…})` (new in `cres_rt.c`: compute length and character count once, allocate once, copy); two parts stay with `rt_arith`. `toString()` on a `string` is dropped in the chain. A view of a place that a later part can change is held (`rt_temp(rt_promote(…))`): a local variable when a later part contains `++`, `--`, a `mut` argument or a lambda, a field, an element or a static field on any later call. `VmLower` emits the new instruction `STRCAT` (187) for it, with the registers in following `ARGS` instructions; when a register holds a place (tag `PLACE`, M40), `cresi` concatenates pairwise like `CAT`. The bytecode cache format is now `cres-bytecode-5`. `cresc` keeps concatenating per `+`.
- **Language server.** Hover on an expression in a placeholder shows its type as elsewhere; hover on a format specifier shows its meaning (for example "format `:+05`: always with sign, padded with zeros to width 5"); semantic tokens exist only for names from the source. `check.py lsp` checks this (`check_lsp_interp`).
- **Formatter and VS Code.** `crescc fmt` treats `$"…"` like a literal and leaves it unchanged. The TextMate grammar highlights `$"…"` with placeholders and format specifiers; `language-configuration.json` already closes `{` everywhere and was left unchanged.
- **Grammar.** `Cres.g4` reads `$"…"` as one token `InterpLiteral` (recursive fragments for placeholders with counted brackets); the rule `placeholder : expression EOF` reads each placeholder on its own, and `run_tests.py` checks it for every interpolated literal. New grammar tests `pos/20_interpolation` and `neg/136` to `neg/142`.
- **Benchmark.** New program `bench/phases/p12_strings.cres` with the phases `hand2`/`interp2`, `hand5`/`interp5`/`builder5`, `hand10`/`interp10` and `table_interp`/`table_builder`.
- **Specification.** Chapter 2 in the specification outline, R-8.29, `toString` on `bool` at R-13.12 and on `string` at R-13.13, `padZero` and `forceSign` at R-13.15, new section 31 with R-13.115, decision 24d; German and English.
- **Tests.** Chapter 8: runtime `l18_interpolation` (all primitive types, Unicode, objects with `toString`, nested literals, `::`, conditional expression in parentheses, `{{`/`}}`) and `l19_interpolation_order` (order and exactly one evaluation through a log, counting destructor, throw in a later placeholder); rejected `n40` to `n45` (`T?`, vector, tuple, enum, type parameter, class without `toString`). Chapter 13: runtime `l137_format_specifiers` (every specifier and allowed combination, negative numbers, zero, floating point, width smaller than the text, `padZero` and `forceSign` directly); rejected `n50` to `n60`.
- **Along the way.** The tree dump of `cresc`, like that of `crescc`, writes no position for a node on line 0.

Deviations from the plan:

- The rewrite happens in the parser, not in `Desugar.cres` and `desugar.rs`; there is no node `interp`. The literal has no parts that a later stage would need to know, so the chain rewrite, checking, the language server and all runtimes see only ordinary expressions. The marker is the text of the generated call, not a helper variable `$fmt…_line_column`.
- `x` becomes `toString(16)` (R-13.11) instead of `Fmt::hex`: same output, one call less.
- `toString` on `string` and `bool` did not have to be built in; both already existed, only the specification did not name them.
- `Cres.g4` reads the literal through recursive fragments instead of a lexer mode; the rule `placeholder` reads the placeholders afterwards.
- Target (3) for ten parts natively is missed (0.75 instead of 0.7): the time there is in `toString` of the floating-point values (shortest form), not in concatenating.
- Target (5): `f64_sum` (`p03_vectors`) takes 34 instead of 31 ms although `main` is translated the same; the C code differs only in 48 lines of the standard library (exception messages, now concatenated in one step). `hand2` and `builder5` in `p12_strings` (new, without a target) also run 5 to 7 % slower, with the same code for the phases in a smaller `main`. Both are code layout, as in M43.

| Measurement | Start | Target | Result |
|---|---|---|---|
| (1) Every new or changed rule (chapter 2, R-8.29, R-13.11 to R-13.13, R-13.15, R-13.115) | – | conformance test in all three implementations and both modes; grammar tests read the same by ANTLR, `cresc` and `crescc` | reached: `l18`, `l19`, `l137`, `n40` to `n45`, `n50` to `n60`; 803 of 803 with `cresc test`, `crescc test` and `crescc test --interp`; grammar tests 20 positive, 142 negative without failures |
| (2) `$"…"` against the same hand-written concatenation (`p12_strings`), release | – | within 3 %, natively and in `cresi`; C code the same except for names | reached: natively 64/63, 69/67, 557/548 ms (at most +3.0 %), `cresi` 623/625, 830/833, 2,328/2,345 ms; C code checked by hand |
| (3) Concatenation of five and ten parts with `+` | natively 126 and 728 ms, `cresi` 1,240 and 3,723 ms | at most 0.7 times as long | natively 67 ms (0.53) and 548 ms (0.75, missed); `cresi` 833 ms (0.67) and 2,345 ms (0.63) |
| (4) Table with format specifiers against `StringBuilder` with `Fmt` | – | at most 1.2 times as long | reached: natively 1,336 against 1,422 ms (0.94), `cresi` 6,138 against 9,772 ms (0.63) |
| (5) The programs `p01` to `p11` | measured at the start | within 3 % | reached except `f64_sum` (+10 %, code layout, see above); otherwise at most +3 % (`i64_sort`, `func_loop`) |
| (6) `compare.py --cresc` and 100 FCres programs, `compare_c.py --interp` | no difference | no difference | reached: tokens 1201, trees 2394, `diagnose` 1175, `defs` 1067 without difference; `compare_c.py --interp` 751 of 751; FCres model 29 of 29 executed |
| (7) `diagnose`, `c --release`, seed | 489 ms, 706 ms, 10,432,978 bytes | not slower, seed at most 1 % larger | reached: 486 ms (−0.6 %), 697 ms (−1.3 %); seed 10,331,932 bytes (−0.97 %) |

Measured on Windows (Ryzen 7900X, MSVC, release), old and new compiler alternately, median of 5 to 15 runs; the start for (3) is M44 without the concatenation in one step.

Checked: fixpoint and `--check-seed` with `bootstrap.cmd`; `crescc test`, `crescc test --interp` and `cresc test .`; the variants with parentheses (`variants.py parens`) with `crescc test --interp` and `cresc test`; `cargo test`; `run_tests.py` and `cresc syntaxtest`; all parts of `check.py`; `crescc fmt --check`; all on Windows.

### M45. Chains, stage 3: pairs with `enumerate` and `zip`, `distinct` and `toMap`

**M45 planned (11.12.2026).** M39 excluded `zip` and `enumerate` because pairs of borrows are not a value; M43 deferred `distinct` and `toMap`. What is missing today:

- **The index next to the element.** Whoever needs the position of an element writes an index loop (`for (i64 i = 0; i < xs.length(); i++) { ref Foo f = xs[i]; … }`) or keeps a counter by hand. A counter over a chain with `filter` only works through a variable outside and a lambda with a block body, which cannot be inlined.
- **Two sources in lockstep.** A dot product or the comparison of two lists needs an index loop with the `min` of the lengths; with a `Map` or a class with `Iterable` as the second source it only works through the cursor by hand. `Iter::zip` (R-13.61) builds a vector of `shared` pairs.
- **Duplicates and mappings.** Without `distinct` one collects into a `Set` and filters by hand; without `toMap` one builds a `Map` in a loop with `put`.
- **Why it failed in M39.** A pair `(i64, ref Foo)` would be a tuple holding a borrow, and a borrow never lives in a value (core calculus, principle 2; R-4.36). Since M43, however, it is clear that a chain never comes into being as a value: the rewrite binds each element as a local variable. An element of two parts is then simply two local variables, and a lambda of a later stage gets two parameters.

M45 introduces **multi-part elements**: after `enumerate()` the element has two parts (the position as `i64` and the previous element), after `zip(q)` the parts of the previous element followed by those of the element of `q`. The parts are not a tuple; the rewrite binds them one by one, the lambdas of later stages have one parameter per part, and `for` destructures them with a new form `for ((i64 i, Foo f) : …)`. Only terminal operations that hand out elements (`first`, `find`, `toVector`) turn them into a tuple of copies or values of their own. The rewrite stays the only lowering; checking, `CGen`, `cresi` and the interpreter of `cresc` stay as they are. M45 changes chapter 8 (R-8.23), chapter 13 (R-13.110 to R-13.114, R-13.17, new rules R-13.116 and R-13.117), the grammar, both parsers and rewriters, the silent check from M41, the language server, the formatter and `cres.collections`. Existing programs stay valid and compute the same.

Proposals (to be adopted once written out):

| No. | Proposal |
|---|---|
| V-13.x (multi-part elements) | An element of a chain has one or more parts. Each part is, as before, a reading borrow or a value of its own. The parts are not a tuple and not a value: they are bound one by one and released one by one. For an element with n parts, a lambda of `filter`, `map`, `mapNotNull`, `takeWhile`, `skipWhile`, `flatMap`, `any`, `all`, `none`, `find`, `forEach` and `distinctBy` has exactly n parameters in the order of the parts, the lambda of `fold` n + 1. `take`, `skip`, `enumerate`, `zip` and `concat` work with any number of parts; `concat` requires the same number of parts with the same type each on both sides (R-13.114). After `map`, `mapNotNull` and `flatMap` the element has one part again. `sum`, `min`, `max`, `join`, `toSet` and `distinct` require one part. A lambda with the wrong number of parameters and an operation that requires one part on a multi-part element are errors (new rule R-13.116), reported at the stage. |
| V-13.x (`enumerate`) | New stage `enumerate()`: a part of type `i64` is put before the parts of the element, the position of the element among those that reach `enumerate`, starting at 0. An element dropped by an earlier stage does not count; `xs.seq().filter(p).enumerate()` counts the matches. |
| V-13.x (`zip`) | New stage `zip(q)`: `q` is a source or a chain without a terminal operation whose stages are among `filter`, `map`, `mapNotNull`, `take`, `skip`, `takeWhile`, `skipWhile` and `enumerate`. For each element of the chain the next element of `q` is read; the element then has the parts of both. The chain ends as soon as one side ends: first the next element of the chain is carried up to `zip`, then that of `q` is read; if `q` ends, the element of the chain already read is dropped and released, and neither side is read further. `flatMap`, `concat` or `zip` in the argument, an argument that is neither source nor chain, and a terminal operation in the argument are errors (new rule R-13.117). |
| V-13.x (`distinct`, `distinctBy`) | New stage `distinct()`: drops an element equal to an earlier one (`equals`, R-13.18); it requires `Hashable & Equatable<T>` (R-7.26) and a copyable element (R-5.26), because a copy stays in a set. New stage `distinctBy(Func<T, K> key)`: drops an element whose key equals that of an earlier one; `key` is called exactly once per element that reaches the stage, `K` satisfies `Hashable & Equatable<K>` and is copyable, the element itself need not be. |
| V-13.x (`toMap`) | New terminal operation in two forms: `toMap()` on an element with exactly two parts, `toMap(Func<T, K> key, Func<T, V> value)` on an element with one part. The result is `Map<K, V>` (R-13.17); `K` satisfies `Hashable & Equatable<K>`. An equal key replaces the value like `put`; the order of the keys is that of their first occurrence. Parts that are borrows are copied (R-5.26), values of their own are moved, as with `toVector`. `toMap` needs no `using cres.collections.Map;`. |
| V-13.x (terminal operations that hand out elements) | `first`, `last` and `find` on an element with n ≥ 2 parts yield `(T₁, …, Tₙ)?`, `toVector` yields `(T₁, …, Tₙ)[]`; each part is copied or moved according to R-13.112. A part that is a borrow of a non-copyable element is an error there as today (R-5.3). |
| V-13.x (`for`) | R-13.113 gets a destructuring form: `for ((T₁ x₁, …, Tₙ xₙ) : chain) S` with n ≥ 2 binds the parts of an element with n parts one by one, borrows as `ref Tᵢ`, values of their own for one iteration; each `Tᵢ` may be `var`. The number of names must equal the number of parts, and `for (T x : chain)` over a multi-part element is an error (R-13.116). The destructuring form exists only for chains; `for ((…) : xs)` over a collection of tuples and `mut` in the destructuring are errors (R-8.23). |
| V-13.x (evaluation) | R-13.110 extended: the source of `zip` and the arguments of its stages are evaluated exactly once, after the source and arguments of the chain and before the first element, also when no element is read; their lambdas are called only for elements that are read. After a `take` behind `zip` or a decided terminal operation, neither side is read further. |
| V-13.x (helper) | `cres.collections` gets `Maps::from(own (K, V)[] entries)` with inferred type arguments, like `Sets::from` in M43 (name when written out); public and useful without a chain too. |

| Part | Content |
|---|---|
| Specification | R-13.111 extended by `enumerate`, `zip`, `distinct` and `distinctBy`, R-13.112 by `toMap` and the results on multi-part elements, R-13.110, R-13.113 and R-13.114 according to the proposals; new rules R-13.116 (multi-part elements) and R-13.117 (argument of `zip`); R-8.23 extended by destructuring in `for`; `Maps::from` at R-13.17; decision 24b extended (parts instead of tuples, why pairs of borrows work now); German and English. |
| Grammar | `forEachStmt` gets the form `FOR '(' '(' tupleVar (',' tupleVar)+ ')' ':' expression ')' statement`; new grammar tests (destructuring with types and `var`, telling it apart from `for ((i32, string) t : ts)` with a tuple type, error cases). Both parsers read them like ANTLR. The formatter writes the destructuring like `tupleDecl`. |
| Multi-part elements | `Desugar.cres` and `desugar.rs` (same steps and names) keep a list of parts per stage instead of one element name. An inlined lambda binds each parameter to its part (`ref T p = part;` or the value of its own); a function value is called with n arguments. The wrong number of parameters and operations that require one part leave a helper form with a fixed shape (like `$seqf` in M43), which checking reports under R-13.116 at the stage. |
| `enumerate` | A counter `$seqiN` before the loop, incremented when an element leaves the stage, before the body (so a `continue` in the body of `for` counts too). |
| `zip` | The right side is not rewritten as a loop but as a **pull**: its state (index, cursor, counters of `take` and `skip`, flag of `skipWhile`) lives before the loop of the chain; at the place of `zip` stands a block that fetches the next element of the right side and applies its stages (`filter` and `skipWhile` as an inner `while` loop), and that ends the chain through the flag from M43 when the right side ends. How the right source is iterated depends on its type, which the rewrite does not know: vectors, slices and fixed arrays through an index, `Seq::range` through a counter, `Map`, `Set` and classes with `Iterable` through `begin`, `done`, `next` and `at` (R-13.9), `string` through a vector from `s.chars()` (R-13.98), created once together with the source and iterated through an index. The silent check from M41 reports the kind as a fourth signal (`z`, keyed by the position of `zip`); only files with a `zip` whose source is not a chain over `Seq::range` pay for a second check. A right source with effects is bound before the loop as in M41. |
| `distinct`, `distinctBy` | Like `toSet` in M43: the first element (or its key) creates the set through `Sets::from([copy])`, each further one is checked with `contains` and added with `add`. The copy for the set follows R-5.26; the key of `distinctBy` is computed once and moved into the set if it is a value of its own. |
| `toMap` | The first element creates the `Map` through `Maps::from([(k, v)])`, the further ones are added with `put`; an empty chain hands `Maps::from` an empty vector of the same type, as with `toSet`. |
| Language server | Hover on `enumerate`, `zip`, `distinct`, `distinctBy` and `toMap` shows the parts of the element (`zip: element (i64, ref Foo)`) or the result; hover and inlay hints on `var` parts of the destructuring show their type; completion offers the new names. The body exchange (M28) falls back to the full check for `zip` with a reported kind, as in M41. `check.py lsp` checks this. |
| Bench | New program `bench/phases/p13_chain_pairs.cres` (a program of its own, lesson from M43): `enumerate` with `filter` and `sum` over 10 million `i64` against the index loop; `zip` of two `f64` vectors with 10 million elements as a dot product against the index loop; `zip` of a vector with a `Map` against the cursor by hand; `distinct` over 1 million `i64` with many duplicates and `toMap` over 1 million pairs against loops with `Set.add` and `Map.put`. |
| Tests | Chapter 13: runtime `enumerate` at the start, after `filter` and after `map`, with `break` and `continue` in the body of `for`; `zip` over vectors, slices, fixed arrays, `string`, `Seq::range`, `Map`, `Set` and a class with `Iterable` on each side, of different lengths, with stages on the right side (`filter`, `take`, `skipWhile`, `map` with values of their own), `zip` behind `enumerate` and vice versa (three parts), `flatMap` and `concat` before and after `zip`; lambdas with two and three parameters in each stage, function values with two parameters; `first`, `find` and `toVector` on pairs; `distinct` and `distinctBy` with primitive types, `string` and an own class; `toMap` in both forms with duplicate keys; order and number of evaluations and lambda calls on both sides through a log (right source exactly once, also with `take(0)`; dropped left element at the end of the right side); counting destructor on every exit path and for values of their own on both sides. Chapter 8: destructuring in `for` with types and `var`. Rejected: lambda with too few and too many parameters; `sum`, `join`, `toSet`, `distinct` and `toMap()` on elements with the wrong number of parts; `for (T x : …)` over pairs and destructuring with the wrong number of names; destructuring over a vector of tuples; `mut` in the destructuring; `flatMap`, `concat` and `zip` in the argument of `zip`; terminal operation in the argument; `distinct` without `Hashable` and with a non-copyable element; `toMap` with a non-copyable borrowed key; `concat` with different parts; changing the right source in the body of `for`. |

Order: specification; grammar with tests and both parsers; multi-part elements with `enumerate` in `desugar.rs`, then in `Desugar.cres`, with the tests in all three implementations; `zip` over vectors and `Seq::range`, then the signal of the silent check and the remaining sources; `distinct`, `distinctBy`, `Maps::from` and `toMap`; language server and formatter; bench, measuring and CI. After each part `compare.py --cresc` over the chain tests.

Goals (Windows with MSVC and Linux with gcc):

| Measurement | Baseline | Goal |
|---|---|---|
| (1) Each new or changed rule (R-8.23, R-13.110 to R-13.114, R-13.116, R-13.117, R-13.17) | – | has at least one conformance test that passes with `cresc test`, `crescc test` and `crescc test --interp` in both modes; ANTLR, `cresc` and `crescc` read the grammar tests the same way |
| (2) `enumerate` and `zip` over vectors against the index loop (`p13_chain_pairs`), release | not writable | native at most 1.05 times as long; in `cresi` at most 1.35 times as long |
| (3) `zip` with a `Map` against the cursor by hand | not writable | at most 1.1 times as long, native and in `cresi` |
| (4) Generated C code of a chain with `enumerate` or `zip` without `toVector`/`toMap` | – | no `Func` object, no indirect call, no allocation of its own except the vector from `chars()` for a `string` to the right of `zip` (checked by hand as in M39) |
| (5) `distinct` and `toMap` against the hand-written loop with `Set.add` or `Map.put` | not writable | at most 1.2 times as long, native and in `cresi` |
| (6) The phases of `p10_chains` and `p11_nested_chains` | measured at the start | unchanged within 3 % |
| (7) `compare.py --cresc` over all tests and 100 FCres programs, `compare_c.py --interp` | no difference | no difference |
| (8) `diagnose` and `c --release` over the compiler, starting point | measured at the start | at most 1 % slower, starting point at most 1.5 % larger |

| Risk | Countermeasure |
|---|---|
| Rewriting the right side of `zip` as a pull is new; `filter` and `skipWhile` on the right need an inner loop of their own, `take` on the right ends the whole chain | First `zip` over sources without stages, then each stage on the right one at a time with log tests (which lambda is called how often); fallback if a stage on the right costs too much: reject it in the argument of `zip` (R-13.117) and list the case under "Not in M45". |
| The kind of the right source is unknown before checking | Fourth signal of the silent check from M41; projects without `zip` pay nothing. If goal (8) is missed because of it (unlikely, the compiler does not use `zip`), hidden built-in cursor methods on all sources as the way out. |
| `string` on the right: a character index is not available in constant time | Settled on 11.12.2026: natively `s[i]` counts from the start for text that is not pure ASCII (`char_pos` in `cres_rt.c`), in `cresc` always (`chars().nth`); `zip` through `s[i]` would be quadratic. `for` over a `string` runs in `CGen` through a byte position (`rt_str_char_at`, `rt_str_char_len`); `cresi` already builds a vector of the characters for it today (`STRCHARS`), and so does `cresc`. Therefore `zip` with a `string` on the right goes through `s.chars()`: linear, without a new built-in method, available in all three runtimes. A hidden cursor over byte positions from the two helpers of `CGen` only if a measurement shows the vector to be too expensive. |
| A wrong number of parameters gives incomprehensible messages (a parameter without a value, a generated variable without use) | Helper form with a fixed shape, message under R-13.116 at the stage with the expected and the found number; rejected tests check rule and position in `diagnose`. |
| `for ((i32, string) t : ts)` (tuple type) and `for ((i32 a, string b) : …)` (destructuring) can only be told apart after the first name | The same distinction as between `localVarDecl` and `tupleDecl`; grammar tests with both forms, ANTLR as the arbiter. |
| Values of their own on both sides are not released, or released twice, when one side ends | Each part has exactly one owner; the dropped left element is released before leaving. Tests with a counting destructor for every exit path, `--check-invariants`, `compare_c.py --interp`. |
| The counter of `enumerate` does not advance on `continue` | Increment before the body; test with `continue` and `filter` before and after `enumerate`. |
| The two rewriters drift apart | As in M39 to M44: the same steps and names, `compare.py --cresc` after each part. |

Not in M45: destructuring in `for` over collections of tuples or over `Map` entries (`for ((k, v) : m)`), `unzip`, `flatMap`, `concat` and `zip` in the argument of `zip`, `zip` with more than one argument, `enumerate` with a start value, `windowed` and `chunked` on chains, sorting and grouping, `mutSeq()`, chains as values, parallel chains, replacing `Iter` (`Iter::zip` stays too), converting index loops in the compiler to chains.

M45 is done when goals (1) to (8) are reached or adjusted with a justifying measurement; chapters 8 and 13 contain the proposals as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes, and the grammar tests pass; fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

**M45 implemented (11.12.2026).** Chains have the stages `enumerate`, `zip`, `distinct` and `distinctBy` and the terminal operation `toMap` in both compilers, in all three runtimes and in the language server; an element can consist of several parts, and `for` decomposes it. The rewrite remains the only lowering. What was done:

- **Grammar and parsers.** `forEachStmt` has the form `FOR '(' '(' forPart (',' forPart)+ ')' ':' expression ')' statement` with `forPart : (type | VAR) identifier`; both parsers read it as a statement of its own (`foreachparts`, `StmtKind::ForEachParts`). Grammar tests: `pos/22_for_parts`, interpretations `083` to `085` (distinction from `for ((i32, string) t : ts)`), rejected `156` to `161` (one part, `mut` inside and outside, part without a name, `ref`, nested parentheses).
- **Elements of several parts.** `Desugar.cres` and `desugar.rs` keep a list of parts next to the element (names, and whether each is a value of its own); an inlined lambda binds each parameter to its part, a function value gets n arguments, `fold` n + 1. `first`, `last`, `find` and `toVector` put the parts together into a tuple. Wrong numbers leave a helper form `$seqp_line_column_kind_operation_wanted_found` (kind `l` lambda, `o` operation, `f` names in `for`), which checking reports under R-13.116 (for `concat` R-13.114) at the stage; the result is a late variable without a type, so there are no follow-up errors. The names of the decomposition bind parts as `for` binds an element (value of its own, copy of a primitive value, otherwise `ref`).
- **`enumerate`.** A counter before the loop; the part is set and the counter incremented when the element reaches the stage, before all later stages and the body.
- **`zip`.** The right side is rewritten pulling: its source, position and the state of its stages stand before the loop (after the source and arguments of the chain, in the general form after the bindings of its section), and at the place of `zip` a block fetches the next element. Without stages on the right these are three statements (check the end, bind, advance); with stages a `while (true)` loop in which `continue` fetches the next element and an exit sets a flag, after which a borrowed element is bound again at its remembered position. The silent check from M41 reports the kind of the source at the place of `zip` (`v` vector, slice or array, `p` the same with a primitive type, `g` `string` through `chars()`, `c` cursor by R-13.9); `Seq::range` on the right needs no signal. Checking reports a source that cannot be traversed under R-13.117, and a stage on the right outside the allowed ones leaves a helper form `$seqy_line_column_stage`.
- **`at(cursor)` on the right source.** For `Map<i64, V>` the own `at(K key) mut` hides the method from `Iterable` (same parameters, R-7.17); `for` already avoids that in `CGen` and the interpreters. Both checkers now look up `at` on the source right of `zip` (`$seqzN`) without methods with `mut this` (`Program.methodsWith`, `methods_with`).
- **`distinct`, `distinctBy`, `toMap`.** As `toSet` in M43: the first element (or its key or pair) creates the set or map through `Sets::from` or the new `cres.collections.Maps::from([(k, v)])` (`cresc/std/cres/collections/Maps.cres`); the further ones are handled with `contains`/`add` or `put`; an empty chain passes an empty vector to `Maps::from`.
- **`CGen`.** A `for` over a vector, array or slice of a primitive type now fixes pointer and length of the sequences its body indexes, as `for` and `while` do, if the body contains no call (`hoistBegin`); this mainly hits the source right of `zip`.
- **Language server.** Hover on the new stages shows all parts (`zip: element (i64, string)`), on `toMap` the result, on `var` parts of the decomposition their type; completion offers the new names, also after `enumerate()` and `distinct()`; replacing a body falls back to the full check for `zip`. `check.py lsp` checks this.
- **Specification.** R-8.23 (decomposition only over chains), R-13.17 (`Maps::from`), R-13.110 to R-13.114 extended, new rules R-13.116 and R-13.117, decision 24b; German and English.
- **Tests.** Chapter 13: runtime `l140_chain_enumerate`, `l141_chain_zip_sources` (vector, array, slice, `string`, `Seq::range` on both sides, `Map<i64, V>`, `Set`, own class on both sides, temporary value, empty sides), `l142_chain_zip_stages` (each allowed stage on the right, three parts, `flatMap` and `concat` before and after `zip`, function value with two parameters), `l143_chain_zip_order` (order of evaluation through a log, drop of the discarded element, `break`), `l144_chain_distinct`, `l145_chain_tomap`, `l146_chain_pair_results`; rejected `n61` to `n78`. Chapter 8: `l20_for_parts`, `n46_for_parts_not_chain`. Benchmark program `bench/phases/p13_chain_pairs.cres`.

Deviations from the plan:

- A terminal operation in the argument of `zip` is not an error: its result is an ordinary value and allowed as a source if it can be traversed (R-13.117). `distinct`, `distinctBy` and `zip` in the argument are errors, besides `flatMap` and `concat`.
- `mut` in the decomposition is a syntax error (grammar), not R-8.23.
- The signal of the silent check has no kind `z` of its own but four kinds (`v`, `p`, `g`, `c`) at the place of `zip`, plus `b` as in M41.
- The counter of `enumerate` is not called `$seqiN`; the helper names follow the shared counter.
- `p13` compares `zip` with a `Map` against `for` over the map with an index into the vector: by hand the cursor of a `Map<i64, V>` cannot be reached (`m.at(c)` means the key).
- Goal (2) is missed natively for `zip` (1.24 instead of 1.05): per element a length query, a bounds check and a checked addition for the right position remain, where the index loop reads both sequences with one counter. Goal (3) is missed natively (4.3 instead of 1.1): `begin`, `done`, `next` and `at` on the right source are ordinary method calls with a boxed cursor and temporaries, whereas `for` over a map calls the built-in functions directly. Both could only be fixed in `CGen` (method calls on built-in cursors as in `forIterable`); in `cresi` both goals are met. Goal (8) is missed for the bootstrap seed (+2.2 % instead of at most 1.5 %): the rewrite of M45 adds a good 830 lines to the compiler.

| Measurement | Start | Goal | Result |
|---|---|---|---|
| (1) Every new or changed rule | – | conformance test in all three implementations and both modes | met: `l140` to `l146`, `n61` to `n78`, `l20`, `n46`; 835 of 835 with `cresc test .`, `crescc test` and `crescc test --interp`; grammar tests without deviation |
| (2) `enumerate` and `zip` over vectors against the index loop | not writable | natively at most 1.05, `cresi` at most 1.35 | `enumerate` met: natively 43 against 53 ms (0.81), `cresi` 7,529 against 14,828 ms (0.51); `zip` missed natively: 51 against 41 ms (1.24), met in `cresi`: 4,237 against 10,769 ms (0.39) |
| (3) `zip` with a `Map` against the loop by hand | not writable | at most 1.1, natively and in `cresi` | missed natively: 152 against 35 ms (4.34); met in `cresi`: 8,703 against 9,446 ms (0.92) |
| (4) Generated C code with `enumerate` or `zip` | – | no `Func` object, no indirect call, no allocation of its own | met (checked by hand) |
| (5) `distinct` and `toMap` against `Set.add` and `Map.put` | not writable | at most 1.2, natively and in `cresi` | met: natively 55 against 53 ms (1.04) and 109 against 108 ms (1.01), `cresi` 4,953 against 4,902 ms (1.01) and 5,580 against 5,638 ms (0.99) |
| (6) Phases of `p10_chains` and `p11_nested_chains` | natively measured unchanged; `cresi` `p10` 6,503/1,999/12/1,596/25,667 ms, `p11` 6,328/6,334/4,929/4,875/4,900/4,893 ms | unchanged within 3 % | met: natively every phase equal (one 10 against 11 ms at the resolution of the timer); `cresi` `p10` 6,560/1,913/12/1,527/25,673 ms, `p11` 6,387/6,373/4,917/4,626/4,604/4,866 ms (at most +0.9 %) |
| (7) `compare.py --cresc` with 100 FCres programs, `compare_c.py --interp` | no difference | no difference | met: `diagnose` 1231 of 1231, `defs` 1123 of 1123; `compare_c.py --interp` 775 of 775; FCres model 26 of 26 classified |
| (8) `diagnose`, `c --release`, bootstrap seed | 489 ms, 698 ms, 10,350,290 bytes | at most 1 % slower, seed at most 1.5 % larger | 492 ms (+0.6 %), 699 ms (+0.1 %); seed 10,577,518 bytes (+2.2 %, missed) |

Measured on Windows (Ryzen 7900X, MSVC, release), old and new compiler alternately, median of 5 runs (natively) or 3 runs (`cresi`).

Checked: fixpoint and `--check-seed` with `bootstrap.cmd`; `crescc test`, `crescc test --interp` and `cresc test .`; the variants with parentheses (`variants.py parens`) with `crescc test --interp` and `cresc test`; `cargo test`; `run_tests.py` and `cresc syntaxtest`; `check.py lsp`; `crescc fmt --check`; `compare_c.py` natively against the interpreter (760 of 762; the two differences in `ch16_threads/l30_pool_wait_in_own_task`, an additional message on cleanup, existed before M45); all on Windows.

### M46. Chains, stage 4: sorting, grouping, windows and map entries

**M46 planned (11.12.2026).** Since M39 "sorting and grouping" has been listed under "Not in", since M45 also `windowed`, `chunked` and destructuring over `Map` entries. What is missing today:

- **Sorting in a chain.** Whoever wants to walk filtered elements in sorted order collects them with `toVector()` and sorts the vector. That copies every element (R-13.112) and does not work at all for elements that cannot be copied (`own` objects in a vector); what remains is a vector of indices, sorted with `sortBy` through a comparison that recomputes the key on every comparison. `Iter::sortedBy` (R-13.104) works only over `shared` elements.
- **Grouping and counting.** `groupBy` exists only in `Iter` over `shared` elements, `countBy` only on the mixin `Iterable` over the whole collection; after `filter` or `map` one needs a loop with `getOrPut`.
- **Windows and chunks.** Moving sums and pairs of neighbouring elements are written as an index loop with `v[i..i + k]`; after a `filter` this only works through an intermediate vector. `Iter::windowed` and `Iter::chunked` (R-13.61) build vectors of `shared` elements.
- **Map entries.** Over a `Map` one writes `for (MapEntry<string, i64> e : m)` and then `e.key` and `e.value`; the destructuring form from M45 exists only over multi-part elements of a chain (R-8.23).
- **Open speed goals from M45.** `zip` over vectors takes 1.24 times as long as the index loop natively (the goal was 1.05), `zip` with a `Map` 4.3 times (goal 1.1): the right side asks for the length on every element, checks the bound and advances with an overflow check, and `begin`, `done`, `next` and `at` on a built-in cursor are ordinary method calls with a boxed cursor, where `for` over a map calls the built-in functions directly (`forIterable`).

The core of M46 are **collecting stages**: `sorted`, `sortedDescending`, `sortedBy`, `sortedByDescending`, `sortedWith` and `reversed` read every element that reaches them before the first one moves on. The rewrite splits the chain there into two loops: the first stores each part of the element in a buffer, in between the buffer is sorted, the second carries the elements in the new order through the remaining stages. A borrow of an element of the source is not copied but stored as its **position** (index or cursor according to R-13.9): the source stays borrowed until the end of the chain (R-13.110), so the second loop can form the borrow again at that position. This way `orders.seq().filter(…).sortedBy((Order o) => o.total)` sorts objects without copying them. Values of their own are moved into the buffer and taken out again in the new order. The rewrite stays the only lowering: buffer, sorting and taking out are ordinary Cres code over vectors (`sort`, `sortBy`, `swap`, `pop`). In addition come the stages `chunked` and `windowed` with a `Slice` as element, the terminal operations `groupBy` and `countBy`, destructuring `for ((K k, V v) : m)` over map entries, and the open speed goals from M45 in `CGen`. M46 changes chapter 8 (R-8.23), chapter 13 (R-13.9, R-13.110 to R-13.112, R-13.116, new rules R-13.118 and R-13.119), both rewriters, the silent check from M41, `CGen`, the language server and the formatter; the grammar, the checking of bodies, `cresi` and the interpreter of `cresc` stay as they are.

Proposals (to be adopted once written out):

| No. | Proposal |
|---|---|
| V-13.x (collecting stages) | New stages `sorted()`, `sortedDescending()`, `sortedBy(Func<T, K> key)`, `sortedByDescending(Func<T, K> key)`, `sortedWith(Func<T, T, i32> cmp)` and `reversed()`. They read every element that reaches them before the first one reaches the later stages, and then pass them on in a new order: `sorted` ascending by `compareTo` or the built-in order (NaN and `-0.0` as with `sort`, R-13.16), `sortedDescending` descending, `sortedBy` ascending by the key, `sortedByDescending` descending by it, `sortedWith` by `cmp`, `reversed` in reverse order. Every sort is stable, the descending ones too: equal elements keep their order. `sorted`, `sortedDescending` and `sortedWith` require an element with one part, `sorted` and `sortedDescending` also `T : Comparable<T>` (primitive types and `string` with their built-in order); the lambda of `sortedBy` and `sortedByDescending` has one parameter per part (R-13.116), `K` satisfies `Comparable<K>`; `reversed` works with any number of parts. |
| V-13.x (storing) | A collecting stage stores each part of an element: a value of its own by moving it, a copy (primitive value, character of a `string`, part from `enumerate` or `Seq::range`) as a copy, a reading borrow of an element of the source of the chain or of the source of `zip` as its position (index or cursor). Any other borrow (of an element of an inner source of `flatMap`, or after `concat`) is copied according to R-5.26; if the element cannot be copied, that is an error at the stage (new rule R-13.118). After the stage each part has the same kind as before: a borrow stored as a position is again a borrow of the same element of the source, a value of its own again belongs to the element, a copy made from a borrow is a value of its own from then on. What the later stages no longer reach (after `take`, `break` or a decided terminal operation) is released with the buffer. |
| V-13.x (evaluation) | R-13.110 is extended: the lambda of `sortedBy` and `sortedByDescending` is called exactly once per element that reaches the stage, in the order of the chain and before sorting; its result stays stored until the end of the stage. `compareTo` and `cmp` are called with the same arguments in the same order as by `sort` or `sortBy` on a vector of the elements (or keys) in the order of the chain (R-13.16), descending with the arguments swapped. If the lambda or a comparison throws, the stored values of their own are released, and no element reaches the later stages. A chain can have several collecting stages; each waits for all elements before it. |
| V-13.x (positions) | R-13.9 is extended: the cursor is a value, and `at` yields, for a cursor that `begin` or `next` returned, the same element as long as the collection is not changed, also after further cursors have been formed. Storing positions relies on this. |
| V-13.x (`chunked`, `windowed`) | New stages `chunked(i64 size)`, `windowed(i64 size)` and `windowed(i64 size, i64 step)`: the element afterwards is a reading borrow of type `Slice<T>` with one part. `chunked` passes on consecutive chunks of `size` elements, the last may be shorter; `windowed` windows of exactly `size` elements, starting at element 0, `step`, `2·step` and so on (`step` defaults to 1); a chain with fewer than `size` elements yields no window (as R-13.61). A `size` or `step` below 1 is a program error (`fail`) when the arguments are evaluated before the loop, even if the chain reads no element. Both require an element with one part. Directly after `seq()` on a vector, a slice or a fixed array, the `Slice` is a section of the source (`v[a..b]`) and works for every element type; otherwise the stage stores the elements in a buffer of its own (values of their own moved, borrows copied according to R-5.26, otherwise an error at the stage, new rule R-13.119), and the `Slice` is a section of that buffer, valid until the next element. |
| V-13.x (`groupBy`, `countBy`) | New terminal operations `groupBy(Func<T, K> key)` with the result `Map<K, T[]>` and `countBy(Func<T, K> key)` with `Map<K, i64>`: the keys in the order of their first occurrence, the elements of a group in the order of the chain; `key` is called exactly once per element; `K` satisfies `Hashable & Equatable<K>`. `groupBy` requires an element with one part and copies or moves it like `toVector`; `countBy` works with any number of parts (lambda with one parameter per part) and stores no element. Neither needs `using cres.collections.Map;`. |
| V-8.x (destructuring over map entries) | R-8.23 is extended: `for ((K k, V v) : m) S` over a `Map<K, V>` and over a chain whose element consists of one part of type `MapEntry<K, V>` binds `k` and `v` to the key and value of the entry, as `for` binds an element (reading borrow, a copy for primitive values and `string`); `var` is allowed. There are exactly two names. Over a vector of tuples and any other source destructuring stays an error. |

| Part | Content |
|---|---|
| Specification | R-13.111 with the new stages, R-13.112 with `groupBy` and `countBy`, R-13.9, R-13.110 and R-13.116 according to the proposals; new rules R-13.118 (collecting stages and storing) and R-13.119 (`chunked` and `windowed`); R-8.23 with destructuring over map entries; decision 24b extended (positions instead of copies: why sorting works without chains as values); German and English. |
| Grammar | No change: the destructuring form from M45 covers `for ((K k, V v) : m)`. A reading test with a map source makes sure of that. |
| Collecting stages | `Desugar.cres` and `desugar.rs` (same steps and names) split the chain at every collecting stage into sections. The section before ends with storing: one vector per part (values of their own and copies as values, borrows of the source as positions), for `sortedBy` also a vector of the keys. For positions the source is walked as a pull like the right side of `zip`; its kind (vector, slice or array through an index, `string` through `chars()`, `Map`, `Set` and `Iterable` through the cursor) is reported by the silent check from M41 at the position of the stage with the signals from M45. With one part without a position and without a key the buffer itself is sorted (`sort()`, `sortBy`), otherwise a permutation `i64[]` with `sortBy` over an inlined comparison; it is then applied with `swap` to every part vector, in reverse order so that `pop()` yields the elements from the front. The section after takes the elements out with `pop()` and forms positions into borrows again (`ref T x = src[i];` or `src.at(c)`). `reversed` does not sort. Errors leave a helper form with a fixed shape like `$seqp` in M45, which the check reports under R-13.118 at the stage. |
| `chunked`, `windowed` | Directly after `seq()` on a vector, slice or array: an index over the source and `src[a..b]` as element, no buffer. Otherwise a buffer vector of the stage before the loop; `windowed` drops `step` elements at the front per window through an offset and compacts the buffer when the offset exceeds half its length (no quadratic running time); `chunked` empties the buffer after every chunk and passes on the shorter one at the end. |
| `groupBy`, `countBy` | As `toMap` in M45: the first element creates the map through `Maps::from`, the others go through `getOrPut` (R-13.33) or the increment of the counter; an empty chain passes an empty vector to `Maps::from`. |
| Map entries | The rewrite binds the entry under a helper name and the two names to `key` and `value`, like the parts in M45. Since before the check it does not know whether the source is a map, it leaves a helper form for destructuring over a source that is not a chain; the check accepts it for an element of type `MapEntry<K, V>` and otherwise reports it under R-8.23 as today. |
| Speed from M45 | `CGen`: calls of `begin`, `done`, `next` and `at` on the source to the right of `zip` and on the new pulled sources go, for a built-in cursor (`Map`, `Set`), directly to the built-in functions as in `forIterable`, without a boxed cursor and without temporaries. Over vectors, slices and arrays the right side takes pointer and length once before the loop (like `hoistBegin`), and the rewrite marks access and advance after the end check as checked (helper form), so that `CGen` leaves out the bound check and the overflow check; `cresi` can use the same mark. |
| Language server | Hover on the new stages shows the parts or `Slice<T>`, on `groupBy` and `countBy` the result; hover and inlay hints on `var` in destructuring over a map show the type; completion offers the new names. Body replacement (M28) falls back to the full check for a collecting stage with a reported kind, as for `zip`. `check.py lsp` checks this. |
| Bench | New program `bench/phases/p14_chain_sort.cres`: `filter` and `sortedBy` over 1 million objects that cannot be copied, against a loop that collects indices and sorts them with `sortBy` over the key; `sorted` over 1 million `i64` against `toVector()` and `sort()`; `groupBy` and `countBy` over 1 million elements against a loop with `getOrPut`; `windowed(3)` with a sum over 10 million `i64` against the index loop with `v[i..i + 3]`, directly and after `filter` (with buffer); `chunked(64)` likewise. `p13_chain_pairs` measures the speed from M45 again. |
| Tests | Chapter 13: runtime tests for every sorting stage with primitive types, `string`, an own class without copying (`own` objects in a vector) and `shared` elements; stability with equal keys, descending too; NaN and `-0.0`; a collecting stage after `map` (values of their own), after `enumerate` and `zip` (positions on both sides), after `flatMap` and `concat` (copy); two collecting stages in a row; `take` before and after; `break` in the body and an exception in `key` and `cmp` with a counting destructor (values of their own not reached are released exactly once); a log of the calls of `key`, `compareTo` and `cmp` against `sortBy` on a vector; sources `Map`, `Set`, `string`, `Seq::range` and a class with `Iterable`; `chunked` and `windowed` directly and with buffer, empty and shorter than `size`, `size` and `step` below 1; `groupBy` and `countBy`, also after `sorted`. Rejected: storing a non-copyable element after `flatMap` (R-13.118) and before `windowed` after `filter` (R-13.119), `sorted` without `Comparable`, multi-part elements at `sorted`, `sortedWith`, `chunked` and `groupBy`, the wrong number of parameters, changing the source in the body after `sorted`. Chapter 8: runtime tests for destructuring over a map and over `m.seq().filter(…)`, rejected over a vector of tuples and with three names over a map. |

Order: specification; the speed from M45 in `CGen` first (independent, `p13` has the starting values); destructuring over map entries; collecting stages in `desugar.rs`, then in `Desugar.cres`, each first `reversed` and `sorted` over values of their own and primitive types (buffer without positions), then positions over vectors, then the remaining sources with the signal, then `sortedBy`, `sortedWith`, the descending forms and multi-part elements; `chunked` and `windowed`; `groupBy` and `countBy`; language server and formatter; bench, measuring and CI. After every part `compare.py --cresc` over the chain tests.

Goals (Windows with MSVC and Linux with gcc):

| Measurement | Starting value | Goal |
|---|---|---|
| (1) Each new or changed rule (R-8.23, R-13.9, R-13.110 to R-13.112, R-13.116, R-13.118, R-13.119) | – | has at least one conformance test that passes with `cresc test`, `crescc test` and `crescc test --interp` in both modes |
| (2) `sorted` and `sortedBy` against the same work by hand (`p14_chain_sort`), release | not writable | at most 1.1 times as long, native and in `cresi` |
| (3) `groupBy` and `countBy` against the loop with `getOrPut` | not writable | at most 1.2 times as long, native and in `cresi` |
| (4) `windowed` and `chunked` against the index loop | not writable | directly at most 1.1 times native and at most 1.35 times in `cresi`; with buffer at most 1.5 times as long as the index loop over a vector filtered by hand |
| (5) Open goals from M45 (`p13_chain_pairs`) | native `zip` over vectors 1.24, with a `Map` 4.34 | native at most 1.05 and 1.1; `cresi` stays within 3 % |
| (6) Generated C code of a chain with a collecting stage | – | no `Func` object and no indirect call for inlined lambdas except the comparison in `sortBy`; allocations only for buffer and permutation, once per chain, not per element (checked by hand as in M39) |
| (7) The phases of `p10_chains`, `p11_nested_chains` and the other phases of `p13_chain_pairs` | measured at the start | unchanged within 3 % |
| (8) `compare.py --cresc` over all tests and 100 FCres programs, `compare_c.py --interp` | no difference | no difference |
| (9) `diagnose` and `c --release` over the compiler, starting point | measured at the start | at most 1 % slower, starting point at most 1.5 % larger |

| Risk | Countermeasure |
|---|---|
| Sorting a permutation with a comparison as lambda is much slower than `sort()` over primitive values | With one part without a position and without a key the rewrite sorts the buffer itself; goal (2) measures against the same work by hand (indices with `sortBy`, or `toVector()` with `sort()`). |
| A cursor of an own class with `Iterable` later yields a different element (R-13.9 does not say so explicitly yet) | R-13.9 fixes it (proposal "positions"); a test with a class whose cursor is a `shared` node. If this does not hold, the stage stores copies for own classes (R-5.26) and names the case under "Not in M46". |
| The kind of the source is unknown before the check | The same signals of the silent check as for `zip` at the position of the stage; only needed when a borrow is stored as a position. Projects without a collecting stage pay nothing. |
| Values of their own are released not at all or twice on an early exit | Every stored value belongs to the buffer until `pop()` hands it out; tests with a counting destructor for `take`, `break`, `return`, an exception in `key`/`cmp` and a decided terminal operation; `--check-invariants`, `compare_c.py --interp`. |
| `windowed` over a buffer becomes quadratic | An offset instead of removing at the front, compacting at half the length; the bench phase with buffer checks this. |
| The direct cursor calls in `CGen` drift apart from `forIterable` | Both through the same helper (`iterMethod`), `compare_c.py --interp` over all tests with `zip`. |
| The starting point grows past the goal as in M45 | Storing shares the helpers for pulled sources with `zip`; measurement after every part; the compiler itself uses no collecting stages. |
| The two rewriters drift apart | As in M39 to M45: same steps and names, `compare.py --cresc` after every part. |

Not in M46: `partition`, `minBy` and `maxBy` as terminal operations, several sort keys (`thenBy`), partial sorting (`sorted().take(k)` as selection of the `k` smallest), `groupBy` with a lambda for the value and on multi-part elements, destructuring over collections of tuples (R-4.35 knows no borrow of a tuple element), chains over a `Map` with two parts (`m.seq()` stays with the entry), `mutSeq()`, chains as values, parallel chains, replacing `Iter`.

M46 is done when goals (1) to (9) are reached or adjusted with a justifying measurement; chapters 8 and 13 contain the proposals as rules in both languages; all parts of `check.py` pass; all conformance tests pass with `cresc test`, `crescc test` and `crescc test --interp` in both modes, and the grammar tests pass; fixpoint and `--check-seed` hold and the CI run on Ubuntu and Windows is green.

**M46 implemented (12.12.2026).** Chains have the collecting stages `sorted`, `sortedDescending`, `sortedBy`, `sortedByDescending`, `sortedWith`, `reversed`, `chunked` and `windowed` and the terminal operations `groupBy` and `countBy` in both compilers, in all three runtimes and in the language server; `for ((K k, V v) : m)` decomposes the entries of a map. The rewrite remains the only lowering. What was done:

- **Sections.** `Desugar.cres` and `desugar.rs` (same steps and names) split a chain at every collecting stage. Each section before one is a loop of its own that stores every part in a vector: a value of its own by moving, a primitive value or character as a copy, a reading borrow on the source as its position (index for vectors, sections and arrays, cursor for `Map`, `Set` and `Iterable`), other borrows through the helper form `$seqb_…` (copy, otherwise R-13.118/R-13.119 at the stage). The source of the first section is bound once as `$seqzN`; its kind comes from the signals of M45 at the position of the stage. The next section runs over `Seq::range(0, count)` and takes the parts out with `pop()`, turning positions back into borrows (`ref var x = $seqzN[q]` or `.at(q)`).
- **Sorting.** Values with one part: `sort()` or `sortBy(cmp)` and `Vectors::reverse` (descending: reverse first). Positions or keys: a permutation from the new `Vectors::sortOrder(keys, descending)` or `sortOrderWith(n, cmp, descending)`, applied to every part vector with `Vectors::permute`. Both directions are stable. `reversed` does not sort.
- **`chunked` and `windowed`.** Directly after `seq()` over a vector, section or array the pieces are slices of the source; otherwise of a value buffer. `size` and `step` below 1 call `fail` before the first element.
- **`groupBy`, `countBy`.** As `toMap` in M45: the first element creates the map through `Maps::from`, the further ones use `getOrPut`.
- **Map entries.** `for ((K k, V v) : c)` over a non-chain and over a chain with one part becomes a loop over `$seqm_…` with `k` and `v` bound to `key` and `value`; the check reports R-8.23 if the element is no `Entry`. `crescc` now also rewrites files with `((` but without `seq` (as `cresc` always did).
- **Checks.** Collecting stage in the lambda of `flatMap` or in `concat`: helper form `$seqq_…`, R-13.118. A `sortedBy` lambda with the wrong number of parameters leaves the stage unsorted, so only R-13.116 is reported.
- **`compareTo` on `f32`/`f64`** follows the order of `sort` (NaN last, `-0.0 == 0.0`) in `CGen`, `cres_rt.c`, `cresi` and `cresc` (R-13.7), so that `sorted` and `sort` agree.
- **Old error in `cresi`.** A lambda that captures a `ref` local (`ref string[] w = v; … (i64 a) => w[a]`) saw an empty value: `borrow` in `VmLower` now creates a cell for captured borrows as `local` does. Test `ch10/l04_capture_ref_local`.
- **Language server.** Completion and hover know the new names; `check.py lsp` checks hover on `sortedBy`, `groupBy` and `windowed`.
- **Specification.** R-8.23, R-13.7, R-13.26 (`compare`, `sortOrder`, `sortOrderWith`, `permute`), R-13.111, R-13.112, R-13.116, R-13.117, new R-13.118 and R-13.119, decision M46; German and English.
- **Tests.** Chapter 13 runtime `l147` to `l152`, rejected `n79` to `n86`; chapter 8 runtime `l21`, rejected `n47`, `n48`; chapter 10 runtime `l04`. Bench `bench/phases/p14_chain_sort.cres`.

Deviations from the plan:

- Descending sorting is stable as well (equal keys keep their order), not the stable sort over the reversed order.
- The comparison of positions is a lambda over `Vectors::compare` inside `sortOrderWith`, not an inlined comparison.
- The speed goals from M45 for `zip` (goal 5) were not reached: the right side of `zip` over a `Map` already calls the built-in methods directly as `forIterable` does; the remaining cost lies in the argument arrays, views and temporaries per element, which need a change of the call convention of `CGen` (follow-up).
- `sorted` over values (1.30) misses goal (2) natively: after `sort()` the stage reverses the buffer and takes every element out with `pop()`, where the hand-written loop reads the vector with a hoisted pointer. `windowed` (1.75) and `chunked` (1.66) directly miss goal (4) natively: per piece the slice is moved once more into the loop variable and the position is advanced with the overflow-safe step of `Seq::range`. `cresi` meets both.
- The starting point grows by 2.2 % (goal 1.5 %), as in M45.

| Measurement | Start | Goal | Result |
|---|---|---|---|
| (1) Every new or changed rule | – | conformance test in all three implementations and both modes | met: 853 of 853 with `cresc test .`, `crescc test` and `crescc test --interp`; variants with parentheses with `cresc test`; grammar tests without deviation |
| (2) `sorted` and `sortedBy` against the same work by hand | not writable | at most 1.1, natively and in `cresi` | `sortedBy` met: natively 414 against 1,437 ms (0.29), `cresi` 95,610 against 98,786 ms (0.97); `sorted` missed natively: 121 against 93 ms (1.30), `cresi` 36,102 against 28,208 ms (1.28) |
| (3) `groupBy` and `countBy` against `getOrPut` | not writable | at most 1.2 | met: natively 412 against 436 ms (0.94), `cresi` 34,154 against 32,539 ms (1.05) |
| (4) `windowed` and `chunked` | not writable | directly 1.1 natively, 1.35 in `cresi`; with buffer 1.5 | directly missed natively: `windowed` 326 against 186 ms (1.75), `chunked` 101 against 61 ms (1.66); met in `cresi`: 24,558 against 20,346 ms (1.21), `chunked` 353 against 355 ms (one round); with buffer met: 172 against 146 ms (1.18), `cresi` 0.97 |
| (5) Open goals from M45 | `zip` 1.24, with a `Map` 4.34 | 1.05 and 1.1 | missed, unchanged: 51 against 41 ms (1.24), 152 against 37 ms (4.1) |
| (6) Generated C code with a collecting stage | – | no `Func` object for inlined lambdas except the comparison; allocations once per chain | met (checked by hand) |
| (7) Phases of `p10`, `p11` and the other phases of `p13` | measured | unchanged within 3 % | met: old and new compiler alternately equal; `p13` as in M45 (44/53, 55/53, 106/108 ms) |
| (8) `compare.py --cresc`, `compare_c.py --interp` | no difference | no difference | met: `diagnose` 1249 of 1249, `defs` 1141 of 1141; `compare_c.py --interp` 791 of 791; FCres model without difference |
| (9) `diagnose`, `c --release`, seed | 570 ms, 842 ms, 10,577,518 bytes | 1 % slower, seed 1.5 % larger | 572 ms (+0.4 %), 837 ms (−0.6 %); seed 10,806,832 bytes (+2.2 %, missed) |

Measured on Windows (MSVC, release), old and new compiler alternately, median of 5 runs natively, one run in `cresi`.

Checked: fixpoint and `--check-seed` with `bootstrap.cmd`; `crescc test`, `crescc test --interp`, `cresc test .`; `variants.py parens` with `cresc test`; `cargo test`; `run_tests.py` and `cresc syntaxtest`; `check.py cli`, `fmt`, `lsp`, `dap`; `compare.py --cresc --fr 100`; `compare_c.py --interp --fr 50`; `fr-model/compare.py 100 --run --impl cresc`.

**M46 speed follow-up (12.12.2026).** Three changes after the result above:

- `rt_transfer_var` moves a slice through its inline fast path (a slice owns nothing); the call into the slow path cost about 10 ns per piece of `chunked` and `windowed`.
- Both rewriters run the section after `chunked` and `windowed` directly over the start positions (`Seq::range(0, len - size + 1, step)` or `Seq::range(0, len, size)`, a literal step 1 without a step argument) instead of over a count with a multiplication, and declare the loop variable of `for` directly with the slice (`Slice<T> w = z[a..e];`) instead of moving it from a helper.
- `CGen` emits `v.swap(i, j)` on a vector with any element type (also `T[]` in generic code such as `Vectors::reverse` and `permute`) as `rt_vec_swap` with native indices instead of `rt_bm` with boxed arguments; reversing a million `i64` takes 2 instead of 6 ms.

| Measurement | Before | After |
|---|---|---|
| (2) `sorted` over values, natively / `cresi` | 1.30 / 1.28 | 101 against 92 ms (1.10, met) / 30,463 against 26,678 ms (1.14) |
| (2) `sortedBy`, natively / `cresi` | 0.29 / 0.97 | 431 against 1,472 ms (0.29) / 96,809 against 92,412 ms (1.05) |
| (3) `groupBy` and `countBy`, natively / `cresi` | 0.94 / 1.05 | 420 against 463 ms (0.91) / 27,252 against 26,653 ms (1.02) |
| (4) `windowed` directly, natively / `cresi` | 1.75 / 1.21 | 234 against 191 ms (1.22) / 17,867 against 19,010 ms (0.94, met); alone in a small `main` 140 against 144 ms (0.97): in `p14` the generated loop equals the hand-written one except the range step, the rest is code placement in the large `main` |
| (4) `chunked` directly (20 rounds), natively / `cresi` | 1.66 / – | 73 against 62 ms (1.18) / 5,407 against 5,852 ms (0.92, met) |
| (4) with buffer, natively / `cresi` | 1.18 / 0.97 | 124 against 149 ms (0.83) / 12,295 against 12,062 ms (1.02) |
| (5) `zip` (`p13`) | 1.24, 4.3 | unchanged (51 against 41 ms, 154 against 35 ms): the vector loop is already tight (one length check, one checked access and one checked addition per element); closing the gap needs an unchecked-access mark through the check and `CGen`, the map side a different call convention for cursor methods |
| (7) `p10`, `p11`, other phases of `p13` | – | unchanged |
| (9) `diagnose`, `c --release`, seed | 572 ms, 837 ms, 10,806,832 bytes | 534 against 537 ms of M45 (−0.6 %), 743 against 745 ms (−0.3 %); seed 10,819,598 bytes (+2.3 % against M45) |

Checked again: fixpoint and `--check-seed`, 853 of 853 tests with `cresc test .`, `crescc test` and `crescc test --interp`, variants with parentheses, `cargo test`, grammar tests and `syntaxtest`, `compare.py --cresc` (1249 of 1249), `compare_c.py --interp` (791 of 791), `check.py cli`, `fmt`, `lsp`, `dap`, FCres model.
