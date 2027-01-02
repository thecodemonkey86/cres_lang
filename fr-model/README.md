# FCres — executable ownership core calculus

[Deutsch](README.de.md)

Type checker and interpreter for the core language FCres from the [ownership core calculus](../Cres%20Ownership%20Core%20Calculus.md) (Chapter 5 of the specification). The model implements the rules R-5.1 to R-5.25 and the evaluation rules from Section 5 as literally as possible, so that they can be tried out on programs and Theorems 5.1 to 5.3 can be checked with random tests. It is not a compiler for Cres and does not replace a proof.

It needs Python 3.10 or later and no further packages. All commands run in this directory.

```
py -X utf8 run_tests.py                          # Handwritten test programs
py -X utf8 fuzz.py 2000 --size 1.0                # Random tests with 2,000 programs
py -X utf8 fuzz.py 600 --disable-rule loans       # Cross-check with one rule disabled
py -X utf8 compare.py 5000                        # Comparison with crescc (run the bootstrap first)
py -X utf8 compare.py 300 --disable-rule loans    # Cross-check: now there must be mismatches
py -X utf8 compare.py 2000 --run                  # Also compare execution with crescc run --interp --check-invariants
```

## Contents

| Path | Purpose |
|---|---|
| `fcres/ast.py` | Abstract syntax (Section 3.1) and translation back into text |
| `fcres/parser.py` | Parser for the text form |
| `fcres/checker.py` | Type checker: places, loans, rules R-5.1 to R-5.25 |
| `fcres/interp.py` | Interpreter: heap, drop flags, locks, release; checks the invariants I-1, I-2, I-4, I-5 |
| `fcres/gen.py` | Random generator for programs |
| `run_tests.py` | Test run for `tests/` |
| `fuzz.py` | Random test for Theorems 5.1 to 5.3 |
| `tests/accepted/*.fr` | Programs that must be accepted and produce a certain result |
| `tests/rejected/*.fr` | Programs that must be rejected with a certain rule in a certain line |
| [Test report](test-report.txt) · [Deutsch](test-report.de.txt) | Output of an early run of `run_tests.py` and `fuzz.py` (22.11.2026) |
| `fcres/to_cres.py` | Translation of FCres into Cres (Chapter 5, Section 7, backwards) |
| `compare.py` | Comparison with `crescc`: same verdict for translated programs |
| `places/` | Reference model for places, write permission and loans; `cres-compiler/combos.py` derives the verdicts of the decision tables from it (V-14.8) |
| `transfer/` | Reference model for transferability (R-16.7 to R-16.10, M68), see below |
| `calls/` | Reference model for the resolution of overloaded methods and the inference of type arguments (R-4.44, R-7.16, R-7.17, R-7.28, R-10.18, M69), see below |
| `library/` | Reference model for the pure functions of the standard library (chapter 13, M70), see below |
| [Comparison report](comparison-report.txt) · [Deutsch](comparison-report.de.txt) | Output of the first comparison (21.11.2026, still against `cresc`) |

## Transferability (`transfer/`)

R-16.7 decides which values may go to another thread. The checkers compute with open type parameters and, at some places, with approximations that only reject too much (Design Decisions §24z). The model takes another way: it puts closed types in the place of every open type parameter, forms all classes that then belong to the checked type, and looks for a value among them that is not transferable. If it finds none, a checker may accept the type; if it names one, the checker has to reject it. Every no names the way there.

```
py -X utf8 transfer/test_model.py                         # Model against fixed cases, the cross-check and an exhaustive search
py -X utf8 transfer/compare.py --count 1000               # Random programs of every kind against cresc and crescc
py -X utf8 transfer/compare.py --kind generic --show 5      # One program with the verdicts of the model
py -X utf8 ../cres-compiler/combos.py --transfer          # Decision table (rule catalog 2.2)
```

| Path | Purpose |
|---|---|
| `transfer/terms.py` | Types, classes and programs; output as Cres source text |
| `transfer/model.py` | The model; its head says which sentence of R-16.7 is in which function |
| `transfer/table.py` | Dimensions and cases of the decision table |
| `transfer/programs.py` | Random generators: `closed` (closed types), `generic` (checks in generic code), `growing` (type arguments that grow without end) |
| `transfer/compare.py` | Comparison with the checkers, with `--lean` also with the check in Lean (M71); exit code 1 for a deviation |
| `transfer/to_json.py` | The programs for `transfer-lean` |
| `transfer/test_model.py`, `transfer/crosscheck.txt` | Check of the model; 120 verdicts of a reader who knew only the chapters |

`compare.py` tells apart what it finds. A deviation is a type that a checker accepts and the model does not, or one that it rejects without a named reason. A rejection that rests on an approximation from §24z is counted, but it is no deviation. `open` means that the model itself has no answer because a type grows too fast. If a checker does not answer within `--limit` seconds, that is a deviation.

## Resolution and type inference (`calls/`)

R-7.17, R-4.44, R-7.28 and R-10.18 decide which variant a call means and which type arguments it has. The model follows these rules sentence by sentence: it derives `T` for each variant, gives every argument a rank, drops variants without a valid type argument and those with an unsatisfied constraint, `where` clause or marking and looks for the best one. The order of the variants and of the arguments does not occur in it. The answer is the variant with the type for `T`, or a reason why there is none (`none`, `ambiguous`, `infer`, `type`, `bound`, `marker`).

```
py -X utf8 calls/test_model.py                            # Model against the cross-check, the examples of the chapters, all orders and the catalog
py -X utf8 ../cres-compiler/combos.py --calls             # Decision table (rule catalog 2.3)
py -X utf8 ../cres-compiler/combos.py --calls --show static/i8,v32/T.Tv
```

| Path | Purpose |
|---|---|
| `calls/table.py` | Arguments, parameter types, ways to call and cases of the decision table; their program text and their output |
| `calls/model.py` | The model; every place names the statement it follows. `READINGS` names the open questions with the other reading (none at present; F-57 to F-75 and F-112 are decided) |
| `calls/test_model.py`, `calls/crosscheck.txt` | Check of the model; 270 verdicts of two readers who knew only the chapters |

## Standard library (`library/`)

What depends only on its arguments in chapter 13 (M70): the methods of the numbers, of `char` and `string`, `Math`, `Text`, `Fmt`, `Base64`, `Hex`, `Utf16` and the charsets; and paths as text, the command line, the sequence of `Random`, JSON with its error positions, SHA-256, `Duration`, `SystemTime` and `DateTime`, the readers, writers and buffers over streams in memory and the addresses of `cres.net`. The model is written in Python from the wording of the rules, without a look at the implementation. Where Python itself knows a standard (Unicode, IEEE 754, RFC 4648, JSON, the calendar, IP addresses), it serves as a second opinion. The transcendental functions are left out with a reason, because their last digits depend on the platform (R-13.37).

```
py -X utf8 library/test_model.py                          # model against examples of the chapters, Python and laws
py -X utf8 library/compare.py --count 1000                # random values against cresc, cresi and native programs in both modes
py -X utf8 library/compare.py --only Base64 --impls cresc # only these functions
```

| Path | Purpose |
|---|---|
| `library/model.py` | the model, first part: numbers, texts and encodings; every function names its rule |
| `library/data.py` | second part: paths, command line, random numbers, JSON, hash, time, streams and addresses |
| `library/table.py` | for each function the rule, the kinds of its arguments, the kind of its result, the expression in Cres and the function of the model; `Draw` draws the arguments, edges preferred |
| `library/compare.py` | comparison with the runtimes; program errors run one by one and must end with their name |
| `library/test_model.py` | check of the model and of its completeness: every function of these classes is in the table or in `LEFT_OUT` with a reason |

## Text form

As in Section 3.1 of the calculus. A program consists of classes and a block `main { … }`. Methods with the return type `ref C` or `mut C` return a borrow (`return &ro this.f;`); their result is bound with `borrow x = p.m(…) { … }` (R-5.23, R-5.24).

```
class A {
    int v;
    int get() ro { return copy this.v; }
    int inc() mut { this.v = copy this.v + 1; return 0; }
    destructor() { print(copy this.v); }
}
main {
    own A a = new A(1);
    shared A s = share new A(2);
    weak A w = demote copy s;
    upgrade t = w { print(t.get()); } else { print(0); }
    borrow x = &mut a { x.inc(); }
}
```

Extensions of the calculus, only for tests: `print(e);` and the int operators `+`, `-`, `<`. Methods always return a value (`return 0;` for “void”).

## Test programs

The first comment line `// erwartet:` states the result:

- `// erwartet: Ausgabe 1 2 3` – the sequence of `print` outputs, including the outputs of destructors
- `// erwartet: BorrowError` – the program ends with a lock conflict (V-1)
- `// erwartet: Fehler R-5.9 …` – the type checker rejects with this rule in the line that carries `// FEHLER`
- `// ohne Typprüfung: Fehlerzustand` (in addition, for rejected programs) – the program is executed although it was rejected, and must then really reach an error state (or end with `BorrowError`). This shows that the rule prevents a real error and does not only reject a harmless program.

Accepted programs run with a check of the invariants after every statement. An error state in the sense of Theorem 5.1 is always a failure, and so is an object that is left at the end although nothing was ever shared.

## Random test

`fuzz.py` creates programs with a fixed class table and random method bodies, destructors and main programs. The generator roughly respects moves and borrows but violates them on purpose in about one of ten cases. Every program is checked and executed:

- **Accepted programs** must never reach an error state or violate an invariant (Theorem 5.1). They may end with `BorrowError` only if an object was shared (Theorem 5.3). Without shared objects, nothing may be left at the end. Every violation is stored with the program text in `fuzz-findings/`.
- **Rejected programs** are executed nevertheless. The test counts how many of them really reach an error state; this shows that the rules catch real errors.
- “Budget” means that the program has used up its step budget (endless recursion through random methods). This counts as non-termination and is allowed.

`--disable-rule NAME` switches off one rule of the type checker. Violations must then occur; otherwise the random test does not reach the rule.

| Name | Switched off |
|---|---|
| `loans` | `erlaubt_L` (all loan checks) |
| `move` | State ○ after a move |
| `join` | Union of the branches in R-5.15 |
| `loop` | Condition `Γ₁ ⊒ Γ` in R-5.16 |
| `write-permission` | `schreibbar`: `ref` roots count as writable |
| `receiver-loan` | R-5.24 records no loan on the receiver of a borrow call |
| `shared-overlap` | Overlap of whole shared roots (prefix only) |

## Comparison with native code

`cres-compiler/compare_c.py --fr N` also runs the FCres programs that `crescc` accepts: natively against `crescc run --interp`, or with `--interp` the interpreter against `cresc run`, in debug and release mode. Before that, the model runs each program (with at most 10,000 nested calls and 1,000,000 steps) and puts it in a class:

| Class | Meaning | Compared |
|---|---|---|
| ends | the model ends normally | the two implementations with each other and with the output of the model |
| BorrowError | the model ends with `BorrowError` | the two implementations with each other; both end with exit code 2 and `BorrowError`; if the cleanup after it recurses beyond the guaranteed depth (the model does not clean up), with `StackOverflowError` and as in the next class |
| deeper than 10000 calls | the program goes beyond the depth that R-12.10 guarantees | in full in debug mode and with `--interp`; natively in release mode only exit code 2 and `StackOverflowError` |
| out of fuel | the model runs out of steps | the two implementations with each other |
| model error | the model gets stuck or breaks an invariant | reported as a finding |

Why the third class is compared more weakly: the random generator often produces endless recursion. R-12.10 guarantees 10,000 nested calls and leaves the depth of the overflow to the implementation. The interpreters and native code in debug mode count calls up to 12,000; native code in release mode measures the stack and stops only when it is full (M31). The output before the `StackOverflowError` and while cleaning up depends on that depth, so it is behaviour the specification leaves open. Programs that end stay far below the limit (at most a few calls); one that ends after more than 1,000 calls is reported with `NOTE`.

## Lean 4

`lean/` contains FCres a second time, as Lean 4 definitions written from the calculus alone (`FCres/Syntax.lean`, `Typing.lean`, `Check.lean`, `Semantics.lean`), and the proofs under `FCres/Proof/` (M56). Lean 4.37.1 comes via `elan` (`lean-toolchain`); Mathlib is not needed.

- `lake build` in `lean/` builds both libraries with all proofs and the programs `fcres-lean` (`check` and `run` for programs in JSON form, `fcres/to_json.py`) and `transfer-lean`.
- `python check_proofs.py` in `lean/` shows the axioms of the main theorems (only `propext`, `Quot.sound`, `Classical.choice`) and the `sorry` per file; since M57 (stage C, `shared`) there is none, and every `sorry` is a finding.
- `py -X utf8 compare_lean.py [N]` compares the verdict of `fcres-lean check` with `checker.py` and the evaluation of `fcres-lean run` with `interp.py`, for the test programs and N random programs; with `--cres N` also the verdict of crescc and cresc. Mismatches go to `lean-findings/` (not checked in).
- `py -X utf8 lean/mutants.py --build` builds the cross-checks from Section 10.3 of the calculus: for seven rules one weakened typing rule each, a program it accepts, and the proof that it gets stuck; the copy `Overlap` with all proofs, for which Theorem 5.1 holds without the overlap of whole `shared` roots; and two copies of the semantics without a runtime check (`NoLock`, `NoRc`), under which a well-typed program gets stuck. For transferability (Section 11.5) there are four weakened checks, for each of which one theorem is proven not to hold.

What is proven is in the calculus, Section 6.2; the comparisons in Section 10.6.

`lean/Transfer/` contains transferability (R-16.7, M71) as a relation (`Relation.lean`), as a check (`Check.lean`) and with the proofs that the two fit together; `Examples.lean` shows a program for every theorem, `Judge.lean` says what the verdict of `transfer-lean` means (calculus, Section 11). `py -X utf8 compare_lean.py COUNT --transfer` compares it with `transfer/model.py` and both checkers on COUNT random programs of each kind, with `--impl none` without the checkers, with `--table` also on the decision table.

## Limits

- No `null`, no exceptions, no `try`; a `BorrowError` ends the program.
- No vectors, slices, lambdas and strings; Section 7 of the calculus maps them to the core language, but they are not implemented here.
- Random tests find errors but do not prove correctness. Theorem 5.1 is proven in Lean, since M57 also for programs with `shared` (Section “Lean 4”).
