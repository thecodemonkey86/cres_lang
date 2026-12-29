# bench — speed of user programs (M17)

[Deutsch](README.de.md)

Ten Cres programs, each with a C reference program in `c/` that computes the same output. Milestone M17 uses them to compare release mode, debug mode and C. [Implementation plan](../Cres%20Implementation%20Plan.md)

| Program | Content |
|---|---|
| `b01_numbers` | loops over integers and `f64`, shifts, `cast` |
| `b02_recursion` | recursive static methods (`fib`, `tak`, `gcd`) |
| `b03_objects` | objects, fields, virtual and non-virtual methods |
| `b04_vectors` | `push`, indexing, `sort` on `i64[]`, sieve of Eratosthenes |
| `b05_maps` | `Map` with numbers, `Set` with strings |
| `b06_strings` | `StringBuilder`, concatenation, `split`, `contains` |
| `b07_lambdas` | lambdas as values, `Func`, `Vectors::count` and `retain` |
| `b08_threads` | computation spread over a thread pool |
| `b09_generics` | generic classes with primitive types as type argument: stack, cell, best value through the bound `Comparable` (M34) |
| `b10_hashing` | checksums over `byte[]` with `ui32` and `ui64`: xorshift, CRC-32, FNV-1a (M34) |

```
python bench/bench.py [--crescc EXE] [--runs N] [--modes release,debug] [--only b01,b04]
                      [--interp] [--json FILE] [--timeout SECONDS]
```

The script builds each program with `crescc build --release` and `crescc build`, and the reference program with `cl /O2` (Windows) or `gcc -O2` (otherwise, or `CC`). It checks that all of them print the same output and reports the median of several runs, the ratio release/C, the ratio debug/release and their geometric means. A program that exceeds the time limit is shown as `> T` and left out of the means. On Windows, run it in a developer environment (`vcvars64.bat`), as for `crescc build`. With `--interp`, the script also measures the general bytecode interpreter. Build outputs go to `bench/out/` (ignored by git).

Measure without other load and compare old and new builds alternately; results vary by a few percent between runs.

## Numeric bytecode

`crescc run --bytecode FILE` tries the numeric fast path for eligible single source files in debug mode, including `b01_numbers` and `b02_recursion`. Other inputs run on the register machine (M24). `crescc run --interp` always uses the register machine.

`python bench/bytecode.py` compares standard output, standard error, exit
status and elapsed time with the bytecode cache disabled. Use `--checks-only`
to run the short comparison cases.

Bytecode for a source file is saved in the user cache by default. Set
`CRES_BYTECODE_CACHE` to a different directory or to `off` (in upper or lower case) to disable the cache.
With `CRES_BYTECODE_CACHE_TRACE=1`, `crescc` reports hits and misses on standard
error. The key covers the source text, standard library contents and paths,
the format version, the platform, and the compiler executable's metadata.
Source files share a single snapshot of the standard library.

`python bench/bytecode_cache.py` measures a cold start, an unchanged repeat
start, and a start after a source edit using copies of `b01` and `b02` with
minimal computation. Raw results go to `bench/out/bytecode-cache/`.

## The compiler itself (M19)

```
python bench/compiler.py [--crescc EXE] [--baseline EXE] [--runs N] [--json FILE]
python bench/compiler.py --profile [--gen] [--reuse] [--samples] [--focus NAME] [--top N] [--depth N]
```

Measures `diagnose cresc/std cres-compiler` with `crescc` (median of 15 runs after one warm-up run), `crescc c --release cresc/std cres-compiler` and the size of the seed `cres-compiler/bootstrap/crescc.c`. With `--profile` (Windows only, in a developer environment with `cl`) the script compiles the compiler's C code with a map file into `bench/out/profile`, runs `diagnose` (with `--gen`, `c --release`) under `CRES_PROFILE` and shows the share of each method on its own and with callers, as well as the split between generated code, runtime and system; the names come from the debug-mode C code. `--focus NAME` shows from which generated code a function is reached; `--reuse` and `--samples` take the program and samples of the previous run.

With `--baseline EXE`, the script alternates diagnostic runs with a second compiler build.

## Operations in cresi (M67)

```
python bench/interp.py [--cresi EXE] [--baseline EXE] [--cresc EXE | --no-cresc] [--seconds N] [--no-memory] [--json FILE]
```

Runs `bench/interp/ops.cres` alternately in `cresi`, with `--baseline EXE` in a second `cresi`, and in `cresc`, and reports per operation (arithmetic, conversion, field, `new`, vector, `Map`, SHA-256) the minimum and the median in nanoseconds per iteration, the loop included. The memory per element of an `i64[]` follows. The script aborts if the results of the programs differ. A run takes just under a minute; measure only without other load.

## Phases (M33, M34)

```
python bench/phases.py [--crescc EXE] [--baseline EXE] [--runs N] [--modes release,debug] [--only p01,p03] [--json FILE]
```

The programs `bench/phases/pNN_*.cres` measure single phases with `ElapsedTimer` and print one line `phase NAME MILLISECONDS` per phase and, as a check, `check NAME VALUE`; `bench/phases/c/pNN_*.c` does the same in C. The script builds both, checks that the check values agree, and reports the median per phase. With `--baseline EXE` the programs of a second compiler build run alternately, and the table shows the ratio new to old. A program without a C counterpart is measured without the column C. For phases that come as a pair `NAME_generic` and `NAME_hand` (a generic class against the same class written by hand for the type), a second table shows the ratio generic/hand per mode.

| Program | Phases |
|---|---|
| `p01_map_int` | `Map<i64, i64>`: `put`, `get` (hit and miss), iteration, `put` on existing keys, `remove` |
| `p02_map_string` | `Map<string, i64>` (`put`, `get`), `Set<string>` (`add`, `contains`) |
| `p03_vectors` | `bool[]` fill and sieve; `i64[]` fill, sum, index, `sort`; `f64[]` fill, sum, update |
| `p04_retain` | `Vectors::retain` and `dedup` over `i64[]`, `retain` over objects |
| `p05_generics` | pairs generic against hand-written: stack and cell over `i64`, best value through the bound `Comparable`, `Deque<i64>` (no C counterpart) |
| `p06_generic_objects` | pairs with a class as type argument: stack of objects, counting through the bound (no C counterpart) |
| `p07_prims` | xorshift with `i64`, `ui64` and `ui32`; hash over `byte[]` and `i64[]`; arithmetic with `f32` and `f64`; one function per phase |
| `p08_lambdas` | calls through `Func` against direct calls, a lambda in a loop against the body in place, `Vectors::count` and `any`, a generic function with a lambda (no C counterpart) |
| `p09_callbacks` | callbacks from C to Cres (M35): a C loop calls a borrowed and an adopted function value, with `i64`, with captured state and with `f64`; for comparison the call from Cres to C. A project folder whose C source the compiler builds along |
