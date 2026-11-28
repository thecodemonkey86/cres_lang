# bench — speed of user programs (M17)

[Deutsch](README.de.md)

Eight Cres programs, each with a C reference program in `c/` that computes the same output. Milestone M17 uses them to compare release mode, debug mode and C. [Implementation plan](../Cres%20Implementation%20Plan.md)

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

```
python bench/bench.py [--crescc EXE] [--runs N] [--modes release,debug] [--only b01,b04]
                      [--cresc EXE] [--json FILE] [--timeout SECONDS]
```

The script builds each program with `crescc build --release` and `crescc build`, and the reference program with `cl /O2` (Windows) or `gcc -O2` (otherwise, or `CC`). It checks that all of them print the same output and reports the median of several runs, the ratio release/C, the ratio debug/release and their geometric means. A program that exceeds the time limit is shown as `> T` and left out of the means. On Windows, run it in a developer environment (`vcvars64.bat`), as for `crescc build`. With `--cresc`, the reference interpreter is measured as well. Build outputs go to `bench/out/` (ignored by git).

Measure without other load and compare old and new builds alternately; results vary by a few percent between runs.
