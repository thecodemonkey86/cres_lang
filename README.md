# Cres

Cres is a statically typed, object-oriented programming language with C-family syntax. It uses ownership and borrowing to manage object lifetimes without lifetime annotations, and distinguishes nullable types such as `string?` from non-nullable types such as `string`.

Use **`crescc`**, the self-hosting compiler written in Cres, to check programs, run them in the interpreter, and build native executables. The language specification is a draft.

Cres, pronounced "kress", was called R++ until milestone M16 (28.11.2026). The name stands for *Corrosion-Resistant Steel*: a nod to Rust, whose ownership and borrowing Cres adopts without lifetime annotations, and the C points to the C-family syntax. [Why the name changed](Cres%20Renaming.md)

## Run your first program

Clone the repository and bootstrap the compiler with a C17 toolchain (GCC or Clang on Linux, or MSVC with the C++ build tools on Windows).

```sh
git clone https://github.com/thecodemonkey86/cres_lang.git
cd cres_lang
sh cres-compiler/bootstrap/bootstrap.sh
```

On Windows, run `.\cres-compiler\bootstrap\bootstrap.cmd`. The examples use `cres-compiler/build/crescc` from the repository root. On Windows the binary is named `crescc.exe`.

Create `hello/src/main.cres` as a UTF-8 file.

```cpp
i32 main(string[] args) {
    string? name = args.length > 0 ? args[0] : null;
    print("Hello, " + (name ?? "world") + "!");
    return 0;
}
```

Run the program in the interpreter. `Console::readLine()` reads the next line from the terminal, a pipe, or a redirected file and returns `null` at EOF.

```sh
cres-compiler/build/crescc run --interp hello/src/main.cres -- Ada
```

This prints `Hello, Ada!`. Omit `-- Ada` to print `Hello, world!`. After `--`, the remaining arguments go to the Cres program.

### Read Cres code

- An executable starts at `i32 main(string[] args)`. Its return value is the process exit code. `print` writes a line to standard output.
- `T?` allows `null`. An `if (value != null)` check can narrow a nullable value within that branch. Use `value?.member` for optional access and `value ?? fallback` to supply a default.
- `own` denotes exclusive ownership, `shared` denotes shared ownership, and `weak` is a non-owning reference to a shared object. Use `ref` and `ref mut` for read-only and mutable borrows. Passing an object to an `own` parameter moves it. [Ownership rules](Cres%20Ownership%20Core%20Calculus.md)
- `T[]` is a growable vector. `using cres.io.Console;` imports a type, and `Console::write("text")` calls a static method. The bundled standard library needs no dependency entries. [Standard library](Cres%20Standard%20Library.md)

## Create a project

When your program spans multiple files, create `hello/cres.yaml` next to `hello/src/`.

```yaml
name: hello
version: 0.1.0
type: executable
main: src/main.cres
sources:
  - src
```

Pass the project directory to the tool.

```sh
cres-compiler/build/crescc diagnose cresc/std hello
cres-compiler/build/crescc run --interp hello -- Ada
```

Paths in the manifest are relative to the project directory. A file under `src/demo/util/` starts with `package demo.util;`. Files directly under `src/` belong to the root package and omit the package declaration.

A reusable library uses `type: library` and omits `main`. Its package names start with the library name, and other projects can use types marked `export`. A local dependency is a `dependencies` entry with `name` and `path`. [Local library example](conformance/ch11_projects/accepted/a04_library), [package and project specification](Cres%20Packages%20and%20Projects.md)

### Use versioned libraries from a registry

A dependency with `version` comes from a registry. A registry is a directory: version `1.4.0` of `acme.json` lives in `REGISTRY/acme.json/1.4.0/` as a library project. Name the directory with `registry`, relative to the project, or set `CRES_REGISTRY`. Both also accept an `https://` URL of a registry on the network (`http://` only on this machine).

```yaml
registry: ../registry
dependencies:
  - name: acme.json
    version: "1.4"      # at least 1.4.0, same major version
```

Each library is used in one version per program: the highest minimum version that any dependency asks for (minimal version selection). Versions marked as withdrawn are skipped. `lock` writes `cres.lock` with the exact versions and SHA-256 checksums; with a lock file, builds use the locked versions and report a library whose files have changed.

```sh
cres-compiler/build/crescc lock hello
cres-compiler/build/crescc publish --registry registry acme-json       # copy a library into the registry
cres-compiler/build/crescc withdraw --registry registry acme.json 1.4.0
```

`publish` checks the library, refuses to overwrite a published version, and compares the exported interface with the previous version: removed or changed parts need a new major version, new parts a new minor version. [Registry rules](Cres%20Packages%20and%20Projects.md#5a-the-registry-in-the-file-system), [example with a lock file](conformance/ch11_projects/runtime/l02_registry)

`crescc registry serve` offers a registry directory read-only over HTTP or, with a certificate, HTTPS:

```sh
cres-compiler/build/crescc registry serve --port 8443 --cert site.pem --key site.key registry
```

Compilers fetch libraries from it into a cache (`CRES_CACHE`) and check each file against the manifest and the registry's append-only checksum log; a log that has been rewritten is rejected. With `cres.lock` and everything in the cache, builds work without the network. `CRES_REGISTRY_TRUST` names a PEM file with further certificate authorities. [Network registry rules](Cres%20Packages%20and%20Projects.md#5b-the-registry-on-the-network)

### Call C libraries

A project with `native: true` may declare `extern` classes: static methods without a body that name functions of a C library. `extern ... handle` wraps a C pointer that Cres owns and releases once with the named function. Permitted types are integers, floats, `bool`, `string`, `byte[]` and handles; the library is searched in `nativePaths`, then by the system.

```cpp
extern("crestest") handle Counter(tl_counter_free);

extern("crestest") class Lib {
public:
    static own Counter? tl_counter_new(i64 start);
    static i64 tl_counter_next(mut Counter c);
}
```

Both modes behave the same: debug mode loads the library at start, release mode links it when building. A dependency that brings C code needs `allowNative: true` in the dependency entry of the project that uses it, and `cres.lock` marks it with `native: true`. C code runs outside the guarantees of Cres. [C interop rules](Cres%20C%20Interop.md), [example with a handle](conformance/ch15_c_interop/runtime/l02_handle_release)

`nativeLibraries` in `cres.yaml` lists C sources that the compiler builds along (no build script, the files are part of the checksum of the library), other file names for a prebuilt library, or marks a library as `optional`, so that the program starts without it and asks with `NativeLibrary::isAvailable`. A parameter of type `Func<…>` passes a Cres function to C as a function pointer with a context; with `own Func<…>` C keeps it until it calls `release`. [Built from sources](conformance/ch15_c_interop/runtime/l14_built_from_sources), [optional library](conformance/ch15_c_interop/runtime/l15_optional_library), [callbacks](conformance/ch15_c_interop/runtime/l19_callback_numbers), [stored callback](conformance/ch15_c_interop/runtime/l22_callback_stored)

### Run code in threads

`cres.sync` starts threads and connects them with channels. A thread gets its data by `own`: `Thread::spawn` takes an `own` lambda, `spawnWith` hands it working data, and `join()` returns the result. Values with `shared` or `weak` references cannot cross to another thread, so there are no data races. Threads of a `Thread::scope` may borrow variables of the enclosing block read-only; the scope ends when all of them have ended.

```cpp
using cres.sync.Thread;
using cres.sync.Task;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;

i32 main(string[] args) {
    (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(4);
    Task<i64> total = Thread::spawnWith(rx, own (own Receiver<i64> r) => {
        i64 sum = 0;
        i64? v = r.receive();
        while (v != null) {
            sum += v;
            v = r.receive();
        }
        return sum;
    });
    Thread producer = Thread::spawnWith(tx, own (own Sender<i64> s) => {
        for (i64 i = 1; i <= 10; i++) {
            discard s.send(i * i);
        }
    });
    producer.join();
    print(total.join().toString());     // 385
    return 0;
}
```

An exception that leaves a thread is thrown again by `join()`. A program error in any thread ends the program after all threads have unwound, and a deadlock is reported as `ThreadError`. Programs built with `crescc` run their threads in parallel; the `cresc` interpreter runs one thread at a time. [Thread rules](Cres%20Threads.md), [example with a scope](conformance/ch16_threads/runtime/l09_scope_borrows.cres)

A `ThreadPool` runs at most a given number of tasks at the same time; `submit` returns a `Task` like `Thread::spawn`, `start` a task without result, and `wait()` waits for all of them. `Thread::scope(limit, …)` limits a scope in the same way:

```cpp
using cres.sync.Thread;
using cres.sync.ThreadPool;
using cres.sync.Task;

i32 main(string[] args) {
    ThreadPool pool = ThreadPool::open(Thread::cores());
    Task<i64>[] parts = [];
    for (i64 i = 0; i < 8; i++) {
        parts.push(pool.submit(own () => i * i));
    }
    i64 sum = 0;
    for (i64 i = 0; i < parts.length; i++) {
        sum += parts[i].join();
    }
    print(sum.toString());     // 140
    return 0;
}
```

[Example with a pool](conformance/ch16_threads/runtime/l21_pool_start_wait.cres)

Waiting can have a time limit: `receiveWithin`, `tryReceive` and `waitWithin` take a `cres.time.Duration` and return `null` or `false` when nothing came in time. `Select` waits for the first of several receivers ([example](conformance/ch16_threads/runtime/l37_select.cres)). `Process::start` runs a program alongside the caller and hands out its input and outputs as streams:

```cpp
using cres.process.Process;
using cres.process.Child;
using cres.process.ProcessReader;
using cres.time.Duration;

i32 main(string[] args) {
    Child git = Process::start("git", ["log", "--oneline", "-3"], null);
    ProcessReader? out = git.takeOutput();
    if (out != null) {
        string? line = out.readLine();
        while (line != null) {
            print("> " + line);
            line = out.readLine();
        }
    }
    i32? code = git.waitWithin(Duration::ofSeconds(10));
    print(code == null ? "still running" : "exit " + code.toString());
    return 0;
}
```

Releasing a `Child` waits for the program to end; after a program error it is terminated first. [Process rules](Cres%20Standard%20Library.md)

`cres.net` speaks TCP and UDP over IPv4 and IPv6. Sockets block, so a server gives each connection a thread of its own:

```cpp
using cres.net.TcpListener;
using cres.net.TcpStream;
using cres.sync.Thread;
using cres.sync.Task;

i32 main(string[] args) {
    TcpListener listener = TcpListener::bind("127.0.0.1", 0);
    i32 port = listener.localAddress().port();
    Task<string> server = Thread::spawnWith(listener, own (own TcpListener l) => {
        TcpStream s = l.accept();
        string line = s.readLine() ?? "";
        discard s.writeLine(line.toUpper());
        return line;
    });
    TcpStream c = TcpStream::connect("localhost", port);
    discard c.writeLine("hello");
    print(c.readLine() ?? "closed");      // HELLO
    print("server got " + server.join());
    return 0;
}
```

`takeReader()` and `takeWriter()` hand out the two directions of a connection, so that one thread reads while another writes ([example](conformance/ch13_standard_library/runtime/l80_net_both_directions.cres)); `readLineWithin`, `acceptWithin` and `receiveWithin` take a `Duration`. [Network rules](Cres%20Standard%20Library.md)

`cres.tls` encrypts a connection with the system's TLS (SChannel on Windows, OpenSSL 3 on Linux); `Tls::connect` returns an ordinary `TcpStream`, and certificate verification cannot be switched off. An HTTP/1.1 client and small server on top of it are the external library [creslib.http](https://github.com/thecodemonkey86/cres_http) (until 8.12.2026 `cres.http` in the standard library). [TLS rules](Cres%20Standard%20Library.md)

## Build a native executable

The bootstrap scripts build the generated C seed in `cres-compiler/bootstrap/crescc.c`, then compile two generations of `crescc` and check that both generate identical C. The new `crescc` then builds `cresi`, the interpreter and debugger, into the same directory. The binary finds the standard library and the C runtime in the checkout above it. Keep it there or set `CRES_HOME` to the repository root.

```sh
cres-compiler/build/crescc run hello -- Ada
cres-compiler/build/crescc build --release -o hello-app hello
./hello-app Ada
```

`crescc` calls `cc` on Linux and `cl` on Windows. On Windows, run it from a Developer Command Prompt so that `cl` is on `PATH`. Set `CRES_CC` to choose another C compiler, such as `gcc` or `clang`. A library can bring C++ sources as well; `CRES_CXX` chooses their compiler outside of MSVC, by default the one that matches `CRES_CC`. `--release` selects Cres release semantics and optimizes the C code; without it, the program has Cres debug semantics. Use `crescc run --interp --release` to try release semantics in the interpreter.

After `PATH`, `crescc run` passes words that do not begin with `-` to the program; anything else for the program goes after `--`. `build` and `run` print warnings on standard error. `build` only replaces a program or an empty file, never a source file. `crescc`, `cresi` and `cresc` show their usage with `--help` and their version with `--version`.

To generate the C file yourself, use `crescc c [--release] cresc/std hello hello.c` and compile it with the runtime in `cres-compiler/runtime/cres_rt.c`. [Compiler, runtime, and bootstrap details](cres-compiler/README.md)

## Tool commands

| Command | Purpose |
| --- | --- |
| `crescc diagnose [--timings] STD PATH` | Print diagnostics and optionally report phase timings. |
| `crescc tokens FILE` | Dump lexer tokens. |
| `crescc pre SYMBOLS FILE` / `crescc ast SYMBOLS FILE` | Show preprocessed source or the syntax tree for comma-separated symbols such as `debug,linux`. |
| `crescc project [--release] STD PATH` / `crescc defs [--release] STD PATH` | Inspect project loading or declaration tables. |
| `crescc lock [--stdout] PROJECT` | Resolve registry dependencies and write `cres.lock` or print it. |
| `crescc build [--release] [-g] [-o OUTPUT] PATH` | Check a program, generate C, and compile it to a native executable. `-g` adds debug information that refers to `.cres` lines. |
| `crescc run [--release] [-g] PATH [-- ARGS…]` | Build into a temporary directory and run the executable with the console attached. |
| `crescc test [-v] [--check-only] [-j N] [ROOT]` | Run the conformance suite. Runtime cases are built natively and run in debug and release mode. `--check-only` skips them. The cases run in N processes (default: number of processors, at most 16); cases whose result depends on time run afterwards one at a time. |
| `crescc c [--release] STD PATH OUTPUT.c` | Generate C without compiling it. An existing file is replaced only if it is empty or was generated by `crescc c`. |
| `crescc fmt [--check] PATH...` | Format `.cres` files, or with `--check` list the files that are not formatted. |
| `crescc run --interp [--release] [--check-invariants] [--check-access] PATH [-- ARGS…]` | Run a source file or project in the interpreter, without a C compiler. `--check-invariants` checks the ownership invariants, `--check-access` checks every access for released objects and lost locks. `crescc test --interp` runs the runtime cases this way. The interpreter and the debugger are the program `cresi` next to `crescc`, which the bootstrap scripts build; `crescc` starts it with the same arguments. |
| `crescc run --bytecode [--release] [--check-invariants] PATH [-- ARGS…]` | Like `run --interp`, but eligible single files in debug mode run on a numeric fast path. [Fast path and cache settings](bench/README.md#numeric-bytecode) |
| `crescc dap [--std DIR]` | Run the debugger for editors (Debug Adapter Protocol): breakpoints, stepping, variables and read-only evaluation of expressions. [Tools](Cres%20Tools.md) |
| `crescc lsp [--std DIR]` | Run the language server for editors; [`editors/vscode`](editors/vscode/README.md) contains a client for VS Code. |
| `crescc publish [--registry DIR] PROJECT` | Publish a library to a registry directory after checking it in debug and release mode and comparing its interface with the previous version. |
| `crescc withdraw [--registry DIR] NAME VERSION` | Mark a published version as withdrawn. |
| `crescc registry serve [--host HOST] [--port PORT] [--cert FILE --key FILE] DIR` | Serve a registry directory over HTTPS or, on this machine only, over HTTP. |
| `crescc cache info` / `crescc cache clean` | Show or empty the build cache, which holds compiled parts of the generated C code. [Build cache](Cres%20Tools.md) |

Use `crescc --help` to list the commands. With `crescc diagnose --timings STD PATH`, the compiler also reports how long project loading and each checking phase took. Existing scripts can still use the legacy German spellings.

`PATH` is a `.cres` file or a directory containing `cres.yaml`. `STD` is `cresc/std` when running from the repository root. Compiler diagnostics are in English and generally include a source location and a specification rule such as `R-6.2`.

## Work on the compiler

Run the conformance suite from the repository root. It checks accepted and rejected programs, expected warnings, and runtime results in debug and release mode. The interpreter run also checks ownership invariants.

```sh
cres-compiler/build/crescc test
cres-compiler/build/crescc test --interp
```

The ANTLR grammar tests have their own Python runner. [Grammar tests](cres-grammar/README.md#run-the-tests)

After changing the compiler or the standard library, refresh the bootstrap seed so that it matches the source again:

```sh
cres-compiler/build/crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c
```

The CI workflow bootstraps `crescc` on Linux and Windows, verifies the seed, and runs grammar, conformance, CLI, registry, and editor-tool checks. Run `python .github/scripts/check.py --help` to see the local smoke checks. For checks that build native programs on Windows, use a Developer Command Prompt. The manual bootstrap workflow runs the same seed and fixpoint check. [CI workflow](.github/workflows/ci.yml) · [Bootstrap workflow](.github/workflows/bootstrap.yml)

### Cross-check with `cresc`

`crescc` is the primary implementation, and its interpreter `cresi` is the reference for program behavior (R-12.3). The Rust implementation `cresc` in [`cresc/`](cresc/README.md) is an independent second implementation that checks it: every language and library feature is implemented in both, and the CI compares them. Build it with Rust and Cargo (it uses the crates `libffi`, `libloading` and `native-tls`), then run the conformance suite and the comparisons from the repository root:

```sh
cargo build --manifest-path cresc/Cargo.toml
cargo run --manifest-path cresc/Cargo.toml -- test .
python -X utf8 cres-compiler/compare.py --cresc
python -X utf8 cres-compiler/compare_c.py --interp --fr 200
```

`compare.py --cresc` compares tokens, syntax trees, projects, lock files, declaration tables and diagnostics of both; `compare_c.py --interp` compares `cresc run` with `crescc run --interp` on the runtime tests and random FCres programs. `compare.py --baseline EXE` compares two builds of `crescc` instead. The standard library in `cresc/std` is shared by both implementations.

### Sanitizers and the collection fuzzer

With `CRES_SANITIZE` set to `address`, `undefined`, `address,undefined` or `thread`, `crescc build`, `run` and `test` build the program, the runtime and the C sources of `nativeLibraries` with the sanitizers of gcc or clang; with `cl` only `address` exists. A report ends the program with exit code 99. [T-8.7 in the tool chapter](Cres%20Tools.md) The CI job `sanitizers` runs the conformance tests, Chapter 16, `compare_c.py --sanitize`, the collection fuzzer and `crescc` and `cresi` themselves under the sanitizers on Linux.

```sh
CRES_SANITIZE=address,undefined cres-compiler/build/crescc test
python -X utf8 cres-compiler/fuzz_coll.py --seeds 200 --sanitize address,undefined
```

`fuzz_coll.py` generates random programs from operations on vectors, slices, `Map`, `Set`, the sorted collections, `Deque` and `PriorityQueue` and compares the interpreter with native programs in both modes, with `CRES_GEN_NOCOMPACT`, with `CRES_GEN_NOSPEC` and with `cresc` if it is built. It shrinks a program that shows a difference and writes it to `cres-compiler/build/fuzz_coll`. `bench/bench.py` and `bench/phases.py` take `--baseline EXE` to measure a second compiler in turn and `--layouts K` to link each program in K layouts of its functions and report the median over the layouts.

### Fuzzing the compiler

Three sources of programs that nobody wrote check the compilers themselves (M53). None of them needs an expected output: the implementations must agree, no tool may crash, hang or report `InternalError`, and a rewriting that keeps the meaning must not change the result of a test.

```sh
python -X utf8 cres-compiler/fuzz_lang.py --seeds 200 --native 5
python -X utf8 cres-compiler/fuzz_mut.py --n 5000 --seed 1
python -X utf8 .github/scripts/check.py lsp-fuzz --sequences 200
python -X utf8 cres-grammar/tools/variants.py rename
cres-compiler/build/crescc test --interp cres-compiler/build/variants/rename
```

`fuzz_lang.py` generates a typed program per seed (classes with inheritance, mixins, generics with bounds, enums, ownership, nullable types, exceptions, lambdas, tuples, collections, chains, interpolation, arithmetic at the limits of the number types; `--show SEED` prints it) and compares `diagnose` of both compilers, `cresc run` with `crescc run --interp` in both modes and, for every K-th seed (`--native K`), native programs in both modes, with `CRES_GEN_NOCOMPACT` and with `CRES_GEN_NOSPEC`, on Linux also under `--sanitize address,undefined`. One seed in ten ignores its own bookkeeping once, so that programs to reject arise too. `--profile NAME` picks another source of programs: `alias` (places reached through a second name), `forms` (dense programs of the forms behind the old faults in `cres-compiler/faults`), `threads`, `world` (files), `packages` and `ffi` (callbacks from C). `fuzz_mut.py` mutates the conformance tests, the programs in `bench/` and the files of the compiler (a token deleted, doubled, swapped or replaced, an ownership or null annotation added or removed, two statements swapped) and runs `ast`, `fmt` and `diagnose` on each mutant, with `--asan EXE` also a `crescc` built under the sanitizers; a mutant of a runtime test that both compilers accept runs in both interpreters. `check.py lsp-fuzz` sends random sequences of edits to two language servers and compares the incremental check with a full one (`CRES_LSP_FULL=1`) after every step and with `crescc diagnose` where the text parses; `--only N` repeats one sequence. `variants.py` writes the conformance tests in another form to `cres-compiler/build/variants/NAME`: `parens` (grouping parentheses), `rename` (other names), `order` (types and members in another order) and `fmt` (through `crescc fmt`). `reduce.py FILE -- COMMAND` shrinks a program while the command still succeeds; the fuzzers call it and keep each finding with the command to repeat it under `cres-compiler/build/fuzz`. The CI job `fuzz` runs all of them with fixed seeds on Linux.

The interpreter `cresi` (a program of its own since M32, in `cres-compiler/interp`) supports `run --interp`, interpreter conformance, and the debugger. Since M24 it compiles every method on first use to the code of a register machine. The debugger uses the same machine and compiles watch expressions before evaluating them. [Interpreter in the compiler README](cres-compiler/README.md#interpreter)

| Where to look | What you will find |
| --- | --- |
| [`cresc/std/`](cresc/std/) | Bundled standard library source. |
| [`cres-compiler/`](cres-compiler/) | Self-hosting compiler, C runtime, and Python scripts that compare compiler builds and check native execution against the interpreter. |
| [`cres-grammar/`](cres-grammar/README.md) | Normative ANTLR grammar, parser tests, and differential testing against the `crescc` parser. |
| [`conformance/`](conformance/) | Small Cres examples organized by specification chapter. Start with the `accepted` and `runtime` directories. |
| [`fr-model/`](fr-model/README.md) | Executable model of the ownership rules, with its own tests and comparison tools. |

## Documentation

See the [language specification](Cres%20Specification%20Outline.md), the [conformance test rules](Cres%20Conformance%20Tests.md), the [tools](Cres%20Tools.md) (formatting style, language server, debug information), and the [implementation plan](Cres%20Implementation%20Plan.md). Each translated document links to its German edition.

Die deutschen Fassungen aller Kapitel verlinkt das [Spezifikationsgerüst](Cres%20Specification%20Outline.de.md).

## License

[MIT License](LICENSE)
