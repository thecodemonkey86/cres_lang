# FCres — executable ownership core calculus

[Deutsch](README.de.md)

The FCres model checks types and interprets the core language defined in Chapter 5. It implements R-5.1 through R-5.22 and the evaluation rules from Section 5. The random tests exercise Theorems 5.1–5.3. [Ownership core calculus](../Cres%20Ownership%20Core%20Calculus.md)

Run the following commands from this directory with Python 3.10 or later. The model uses only the Python standard library.

```
py -X utf8 run_tests.py                          # Handwritten test programs
py -X utf8 fuzz.py 2000 --size 1.0                # Random tests with 2,000 programs
py -X utf8 fuzz.py 600 --disable-rule loans       # Control run with one rule disabled
py -X utf8 compare.py 5000                        # Compare against crescc after bootstrapping it
py -X utf8 compare.py 300 --disable-rule loans     # Expect mismatches in this control run
py -X utf8 compare.py 2000 --run                   # Also compare execution with invariant checks
```

## Contents

| Path | Purpose |
|---|---|
| `fcres/ast.py` | Abstract syntax (section 3.1) and back-translation into text |
| `fcres/parser.py` | Parser for the text form |
| `fcres/checker.py` | Type checker: Places, Loans, Rules R-5.1 to R-5.22 |
| `fcres/interp.py` | Interpreter: heap, drop flags, lock, release; testing of invariants I-1, I-2, I-4, I-5 |
| `fcres/gen.py` | Random generator for programs |
| `run_tests.py` | Test run for `tests/` |
| `fuzz.py` | Random test for theorems 5.1 to 5.3 |
| `tests/accepted/*.fr` | Programs that are adopted and must deliver a certain result |
| `tests/rejected/*.fr` | Programs that have to be rejected with a certain rule in a certain line |
| [Test report](test-report.txt) · [Deutsch](test-report.de.txt) | Historical output from `run_tests.py` and `fuzz.py` |
| `fcres/to_cres.py` | Translation of FCres into Cres (Chapter 5, Section 7, backwards) |
| `compare.py` | Comparison with `crescc`: same judgment for translated programs |
| [Comparison report](comparison-report.txt) · [Deutsch](comparison-report.de.txt) | Historical comparison against `cresc` |

## Text form

As in section 3.1 of the calculus, a program consists of classes and a block `main { … }`. Methods with return type `ref C` or `mut C` provide a borrow (`return &ro this.f;`); their result is tied to `borrow x = p.m(…) { … }` (R-5.23, R-5.24).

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

The model adds `print(e);` and the `int` operators `+`, `-`, and `<` to support tests. Methods always return a value. Use `return 0;` for a method that would otherwise return `void`.

## Test Programs

The first comment line `// erwartet:` sets the result:

- `// erwartet: Ausgabe 1 2 3` – the consequence of `print` expenditure, including expenditure of destructors
- `// erwartet: BorrowError` – the program ends with a blocking conflict (V-1)
- `// erwartet: Fehler R-5.9 …` – the type test rejects with this rule in the line that bears `// FEHLER`
- `// ohne Typprüfung: Fehlerzustand` (in addition to rejected programs) – the program runs despite rejection and must then really run into an error state (or end with `BorrowError`). This proves that the rule prevents a real error and not only rejects a harmless program.

Accepted programs run with invariant checking after each statement. A failure state in the sense of sentence 5.1 is always a failure, as well as an object left at the end, although nothing was ever shared.

## Random test

`fuzz.py` creates programs with a fixed class table and random method bodies, destructors and main programs. The generator pays rough attention to moves and borrows, but intentionally violates it in about one in ten cases. Each program is tested and executed:

- **Programs adopted** You must never run into an error state and not violate an invariant (sentence 5.1). You must only end with `BorrowError` if an object has been divided (sentence 5.3). Each violation is filed with program text in `fuzz-findings/`.
- **Rejected Programs** And then we count how many of them actually run into a failure state, which shows that the rules intercept real errors.
- “Budget” means that the program has used up its step budget (endless recursion via random methods), which counts as non-termination and is allowed.

`--disable-rule NAME` switches off a rule of the type checker, then infringements must occur; otherwise the random test does not reach the rule.

| Name of name | Deactivated |
|---|---|
| `loans` | `erlaubt_L` (all loan checks) |
| `move` | Condition ○ after a move |
| `join` | Association of branches in R-5.15 |
| `loop` | Condition `Γ₁ ⊒ Γ` in R-5.16 |
| `write-permission` | `schreibbar`: `ref` roots are treated as writable |
| `receiver-loan` | Does not record a loan for the receiver of a call that returns a borrow (R-5.24) |
| `shared-overlap` | Overlap checking for whole shared roots, leaving prefix checks enabled |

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

- `lake build` in `lean/` builds the library with all proofs and the program `fcres-lean` (`check` and `run` for programs in JSON form, `fcres/to_json.py`).
- `python check_proofs.py` in `lean/` shows the axioms of the main theorems (only `propext`, `Quot.sound`, `Classical.choice`) and the `sorry` per file; since M57 (stage C, `shared`) there is none, and every `sorry` is a finding.
- `py -X utf8 compare_lean.py [N]` compares the verdict of `fcres-lean check` with `checker.py` and the evaluation of `fcres-lean run` with `interp.py`, for the test programs and N random programs; with `--cres N` also the verdict of crescc and cresc. Mismatches go to `lean-findings/` (not checked in).
- `py -X utf8 lean/mutants.py --build` builds the cross-checks from Section 10.3 of the calculus: for seven rules one weakened typing rule each, a program it accepts, and the proof that it gets stuck; the copy `Overlap` with all proofs, for which Theorem 5.1 holds without the overlap of whole `shared` roots; and two copies of the semantics without a runtime check (`NoLock`, `NoRc`), under which a well-typed program gets stuck.

What is proven is in the calculus, Section 6.2; the comparisons in Section 10.6.

## Boundaries

- No `null`, no exceptions, no `try`; one `BorrowError` terminates the program.
- No vectors, slices, lambdas and strings; they are mapped to the core language in section 7 of the calculus, but are not implemented here.
- Random tests find errors, but do not prove correctness. Theorem 5.1 is proven in Lean for programs without `share` (section "Lean 4"); with `shared` the proof is pending.
