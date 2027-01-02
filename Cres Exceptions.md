# Cres Exceptions (Chapter 9)

[Deutsch](Cres%20Exceptions.de.md)

This document is Chapter 9 of the language specification; the “Cres Specification Outline” lists all chapters. It defines what can be thrown and caught, how `try`, `catch` and `finally` run, what happens during unwinding, and how program errors end the program. Chapter 5 applies to ownership and release, Chapter 6 (R-6.12) to narrowing, Chapter 8 to reachability.

All decisions are final (see “Cres Design Decisions”, Sections 11 and 22). Every normative rule has a number `R-9.n`. The conformance tests are in `conformance/ch09_exceptions/`.

## 0. Addition made while writing the runtime tests (accepted on 21.11.2026)

| No. | Decision |
|---|---|
| V-9.1 | Every kind of program error has a fixed name that appears in the message (table in R-9.2); runtime tests check it. Stack overflow and lack of memory are in the table as the kind “Resources”. |

## 1. Two kinds of errors at run time

**R-9.1 (Exceptions and program errors).**
- An **exception** is raised with `throw` and can be caught with `catch`. Exceptions are unchecked: methods do not state what they throw.
- A **program error** is raised by the language itself or by `fail`. It cannot be caught: the program still cleans up (R-9.14) and then ends.

**R-9.2 (Program errors).** Program errors are:

| Kind | Trigger | Mode | Name in the message (V-9.1) |
|---|---|---|---|
| Index | an index or range outside the bounds (arrays, vectors, slices, strings), a missing key with `at` (R-13.17, R-13.120) | both | `IndexError` |
| Overflow | integer overflow, shift width outside the range | debug only (release: wraparound or modulo) | `OverflowError` |
| Division | integer division or integer `%` by 0 (R-4.15) | both | `DivisionError` |
| Conversion | `cast` outside the target range, NaN to an integer | debug only (release: truncation or saturation) | `CastError` |
| Conversion | `cast<char>` without a valid scalar value, `cast<E>` without a matching variant | both | `CastError` |
| Assertion | `assert(c, text)` with `c == false` | both | `AssertError` |
| Lock | a conflict when accessing a `shared` object (Chapter 5, V-1) | both | `BorrowError` |
| Destructor | an exception leaves a destructor (V-11) | both | `DestructorError` |
| Abort | a call of `fail(text)` (R-9.19) | both | `FailError` |
| Resources | stack overflow, lack of memory (Chapter 12, R-12.10) | both | `StackOverflowError`, `OutOfMemoryError` |
| C interop | an argument, result or callback parameter that cannot be converted, a missing library or a missing symbol, an exception from a callback, a callback after `release` or on a foreign thread (Chapter 15), an unknown optional library (R-13.97), an empty `Parcel` (R-13.94), in an interpreted program a method of `Native` that only compiled programs offer (R-13.95) | both; if a library without `files` and without `optional: true` or one of its symbols is missing, this is a build error in release mode (R-12.5, R-15.12; made precise on 29.12.2026) | `NativeError` |
| Output | the standard output cannot be written (`print`, `Console::write` and the end of the program, R-13.21; added on 24.12.2026) | both | `OutputError` |
| Threads | a second `join` and every wait after it, a thread that waits for itself, an exception that nobody retrieved when a handle or pool is released, a deadlock, a channel capacity, a number of workers or a limit of a scope below 1, waiting for a pool or releasing it in one of its own tasks, a `Select` without a channel, requesting a lock again that is already held, a thread that cannot be started (Chapter 16: R-16.2 to R-16.4, R-16.14, R-16.19, R-16.25 to R-16.28, R-16.34, R-16.35, R-16.37, R-16.43) | both | `ThreadError` |

**R-9.3 (Wording in other chapters).** Where another chapter says for one of these checks that “an exception is thrown”, a program error by R-9.2 is meant. Program errors are not classes; their names (`IndexError`, `OverflowError`, `BorrowError` and so on) appear only in the error message.

Because a program error cannot be caught, debug and release mode never branch differently just because a check fails in debug mode.

## 2. The class Exception

**R-9.4 (Exception).** The standard library provides the class `cres.core.Exception`:

```
export class Exception {
public:
    string message;
    Exception? cause;            // cause, owned by this exception
    Exception[] suppressed;      // suppressed during unwinding (R-9.10)
    constructor(string message);
    constructor(string message, own Exception cause);
    virtual string describe();   // message with causes and suppressed exceptions
}
```

User-defined exceptions inherit directly or indirectly from `Exception` and may have further fields. Because an exception can reach another thread through `join()`, every such class must be transferable (R-16.10): no field in its tree has a type with `weak` or with `shared` before a type that is not copyable; the content of a `Parcel` does not count here (R-13.94).

## 3. throw

**R-9.5 (throw).** `throw e;` requires an expression of the type `own C` with `C <: Exception`. The value is moved; a `shared` value, a borrow or a nullable value cannot be thrown. `throw` is a statement that does not complete normally (Chapter 6, Section 3.3).

## 4. try, catch, finally

**R-9.6 (Structure).** A `try` has at least one `catch` or a `finally`. The type in `catch (C e)` is a class `C <: Exception`, without `?` and without an ownership form.

**R-9.7 (Selection).** If an exception arises in the `try` block, the first `catch` is chosen whose type is the actual class of the exception or one of its superclasses. The type arguments count (R-4.43): `catch (Failed<i32> e)` does not catch an exception of type `Failed<string>`. `catch (Exception e)` catches every exception. A `catch` that stands after a `catch` for one of its superclasses can never be chosen; the compiler reports it as unreachable code (warning, R-8.27). If no `catch` matches, the exception continues.

**R-9.8 (catch variable).** The variable of a `catch` owns the exception (`own`). `throw e;` throws it again (a move); otherwise it is released at the end of the `catch` block.

**R-9.9 (finally).** The `finally` block always runs when the `try` block or a `catch` block is left: at the normal end, through `return`, `break` or `continue`, and while an exception is running. Afterwards, execution continues as it would have continued without `finally`. If the program ends without cleanup, or a blocked thread stops without unwinding (R-9.14 for both), the `try` block is not left, and its `finally` does not run (made precise on 28.12.2026).

**R-9.10 (Leaving finally).** A `finally` block must not be left with `return`; `break` and `continue` must not leave it (inside a loop in the `finally` block they are allowed). A `throw` in the `finally` block is an error, also in an inner `try` whose `catch` would catch the exception (made precise on 24.12.2026); the body of a lambda is not part of the block here, not even that of a lambda on a chain (`v.seq().forEach(…)`; made precise on 30.12.2026). An exception from a call in the `finally` block can be caught there. If it leaves the block while an exception is already running, the new exception replaces the old one; the old one is appended to the field `suppressed` of the new one and is not lost.

## 5. Unwinding

**R-9.11 (Sequence).** While an exception is running, the surrounding blocks are left from the inside out until a matching `catch` is found. When leaving each block and each method,
1. in the statement that is aborted, first the locks of its calls end and then its values, the last created first: the temporary values (V-7) and every finished owned value that has not been handed over yet (added on 24.12.2026). These are the arguments of a call that has not begun (also of a constructor, of `base(…)`, of a built-in method and of a function value), the parts of an unfinished literal or of an unfinished copy, the parts of a tuple that have no target yet in `(a, b) = e;`, also the one whose target does not exist, and the new value of an assignment, of `op=` and of `replace` if its place is missing or locked (R-8.4; added on 26.12.2026); an argument of type `shared T` or `weak T` gives its reference back,
2. the variables and the locks that the block holds (Chapter 5, Section 5.2) end together in reverse order of their declaration (Chapter 5, E-Block; made precise on 24.12.2026); moved variables are skipped thanks to the drop flag,
3. a `finally` block, if there is one, runs.

When the call begins, the arguments belong to its parameters. A call that cannot begin because of a stack overflow or because its thread is cancelled releases them as well, the last one first. Item 2 holds for every way out of a block, also at its normal end and through `return`, `break` and `continue`. A `return` computes its value before the block ends; if a program error takes its place afterwards (also from a `finally` block), the value is released first, before whatever is still alive (added on 24.12.2026).

**R-9.12 (Destructors).** During unwinding, destructors run as when a block is left normally. If an exception leaves a destructor, this is a program error (R-9.2). If a destructor or a `finally` block itself catches exceptions, also in methods it calls, the running exception or the running program error is not affected (added on 24.12.2026).

**R-9.13 (Constructors).** If a constructor throws, the object was never completed. The fields already set are released and, if the base constructor had already finished, the base part; the destructors of the base classes run for it. The destructor of the class itself does not run. If the base constructor throws, the fields of the subclass are already set (R-7.6) and are released first; if the body throws before that, there is no base part yet. The same applies to `copy`.

## 6. Program errors and the end of the program

**R-9.14 (Abort).** On a program error, cleanup is done as in R-9.11: variables are released, destructors and `finally` blocks run, but no `catch` is chosen. Then the program ends with a message on the error output and the exit code **2**. Two program errors end the whole program at once, without cleanup in any thread: a lack of memory (Chapter 12, R-12.10) and a callback from C on a foreign thread (R-15.27). A single thread that is blocked in a call when another one has a program error, and that stays there, for example while waiting for input, is something else: only this thread is not unwound, all the others clean up (R-16.6; made precise on 28.12.2026). If another program error arises during cleanup, or an exception leaves a destructor or a `finally` block, the program ends immediately; if there are other threads, only the unwinding of this thread ends, and the program ends when the others have unwound as well (R-16.6; made precise on 24.12.2026).

If a release fails while no program error is running yet, this is the first one, and cleanup continues after it as well (added on 24.12.2026): the destructors of the base classes still run, the fields of the object, the remaining parts of a value and the remaining elements of a collection (also with `clear()`) are released, and then the remaining temporary values and variables. If an exception was already running, the program error takes its place; the exception is released as soon as the variable or temporary value in which the error arose has been released completely. Only the second program error ends the program immediately, and the message then names both: `X: …; during cleanup also Y: …`. After a stack overflow, destructors and `finally` blocks may go 1000 nested calls further than the program did before.

**R-9.15 (Uncaught exception).** If an exception leaves `main`, the program ends after cleaning up with `describe()` of the exception on the error output and the exit code **1**. If `describe()` itself throws an exception, the error output instead shows the class name with the field `message` of the original exception and the addition `(describe() threw X)`, where `X` is the class name of the second exception; the second exception is released, and the exit code stays 1. If a program error arises in `describe()` or while the exception is released, the exception is reported (after a program error in `describe()` with its class name and the field `message`) and then the program error; the exit code is then 2 (added on 24.12.2026).

**R-9.16 (Stack trace).** In debug mode, every exception and every program error carries a stack trace that appears in the message and names at least one call. The only program errors without a stack trace are those that lack the memory for it or that arise in no call of the program (made precise on 28.12.2026): a lack of memory (Chapter 12, R-12.10), a deadlock (R-16.19), a callback from C on a foreign thread (R-15.27) and a library that cannot be loaded before `main` or in which a symbol is missing then (R-15.12, R-15.21; made precise on 29.12.2026). In release mode, a stack trace is left to the implementation.

## 7. Interaction with other chapters

**R-9.17 (Moves and assignments in try).** An exception or a program error (R-9.14) can arise at any point of a block, even in the middle of a statement. From this follows what the compiler assumes where execution continues (made precise on 24.12.2026):
- At the start of a `catch` block, a variable counts as moved if it may have been moved at any point of the `try` block, even if the same statement assigns it again right away: in `try { f = make(f); } catch (Exception e) { … }`, `f` is moved in the `catch` block because `make` can throw. It counts as assigned only if it was assigned before the `try`. For narrowing, R-6.12 applies.
- At the start of the `finally` block, the same holds for the `try` block and the `catch` blocks together. What a `return e;` or `throw e;` in them moves is already moved there: `try { return f; } finally { print(f.v); }` is an error.
- After the `try`, what holds is what holds on every path that arrives there: from the normal end of the `try` block and of the `catch` blocks, each with what the `finally` block still changes after it. After `i32 y; try { y = 1; } finally { … }`, `y` is therefore assigned.
- A `break` or `continue` arrives at its target with the state that every `finally` block it runs through leaves behind (R-9.9): if the `finally` block moves `f`, `f` is moved after the loop, even if the `break` stands before the move.

At runtime, drop flags decide (Chapter 5, V-5). If a `return` in the `try` block or in a `catch` block returns a borrow (Chapter 5, R-5.23), the places it starts from stay borrowed for reading in the `finally` block, because the borrow lasts beyond it: `try { return it; } finally { it = new I(); }` is an error. For a loop element this is the source of the loop, for a result the receiver of the call, for a choice both sides (made precise on 23.12.2026).

**R-9.18 (No try-with-resources).** There is no `using` and no try-with-resources. Resources such as files are released by their destructor; it also runs during unwinding.

**R-9.19 (fail).** The built-in function `fail(string text)` raises a program error with the message `text` and never returns. A call of `fail` therefore does not complete normally: it counts like `throw` for narrowing (Chapter 6, Section 3.3), for the guaranteed return (R-8.26) and for unreachable code (R-8.27). `assert` does not count like this, because it completes normally if the condition holds.

## 8. Example

```
class ParseError : Exception {
public:
    i64 line;
    constructor(string message, i64 line) : base(message) {
        this.line = line;
    }
}

class Loader {
public:
    Config load(string path) {
        File f = File::open(path);        // the destructor closes the file, also after exceptions
        try {
            return parse(f.readAllText());
        } catch (ParseError e) {
            throw new Exception("Konfiguration ungültig: " + path, e);   // e becomes the cause
        }
    }

    Config parse(string text) {
        if (text.length == 0) {
            throw new ParseError("leer", 1);
        }
        …
    }
}
```

## 9. Conformance tests

The test programs are in `conformance/ch09_exceptions/`. `cres-grammar/tools/run_tests.py` checks the syntax, `crescc test` and, as a cross-check, `cresc test` check the semantics. The example from Section 8 is the runtime test `l28_example_config_loader`.

| Rules | Accepted | Rejected |
|---|---|---|
| R-9.4, R-9.5 Exception, throw | `a01_throw_and_catch.cres` | `n01_non_exception_type.cres`, `n02_throw_shared.cres` |
| R-9.6 – R-9.8 catch | `a01_throw_and_catch.cres`, `a02_rethrow.cres`; runtime `l18_catch_type_arguments.cres` | `n03_catch_non_exception_type.cres`, `n11_catch_nullable_type.cres`, `n12_catch_ownership_mode.cres`, `n04_used_after_rethrow.cres` |
| R-9.7 unreachable catch | `a04_warning.cres` | – |
| R-9.9, R-9.10 finally | `a01_throw_and_catch.cres`, `l01_finally.cres`, `l09_finally_exception_suppresses.cres`, `l27_exception_caught_inside_finally.cres` | `n05_return_in_finally.cres`, `n06_throw_in_finally.cres`, `n07_break_from_finally.cres`, `n33_throw_in_try_inside_finally.cres` |
| R-9.10 `throw` in the lambda of a chain and beside it (30.12.2026) | runtime `l55_throw_in_chain_lambda_in_finally.cres` | `n36_throw_in_loop_over_chain_in_finally.cres` to `n38_throw_in_finally_in_chain_lambda.cres` |
| R-9.10 `continue` out of `finally` (24.12.2026) | – | `n34_continue_from_finally.cres` |
| R-9.11, R-9.12 unwinding | `l02_unwinding.cres`, `l06_exception_from_destructor.cres`, `l30_destructor_catches_while_unwinding.cres` | – |
| R-9.11 finished values before they are handed over (24.12.2026) | runtime `l37_aborted_call_releases_arguments.cres` to `l45_argument_of_call_that_does_not_start.cres`, `l46_failed_release_in_tuple_assignment.cres`, `l47_aborted_nested_tuple_target.cres`, `l48_argument_of_constructor_that_does_not_start.cres` to `l50_temporaries_of_aborted_tuple_target.cres`; Chapter 5: `l197_call_locks_end_before_values.cres`; Chapter 7: `l48_copy_failure_releases_parts.cres`, `l57_copy_body_throws.cres`, `l59_copy_failure_in_vector_of_tuples.cres`; Chapter 15: `l49_aborted_call_releases_handle`; Chapter 16: `l91_aborted_call_closes_channel.cres` | – |
| R-9.11 variables and locks together (24.12.2026) | Chapter 5, runtime `l192_block_ends_in_reverse_order.cres` to `l196_lock_ends_before_older_variable.cres` | – |
| R-9.13 constructors | `l03_constructor_throws.cres`, `l36_failed_destructor_of_unfinished_object.cres`, `l54_constructor_fails_at_every_step.cres` | – |
| R-9.2, R-9.14 program errors | `l04_uncatchable_program_error.cres`, `l07_exception_leaves_finally_after_program_error.cres`, `l08_second_program_error_during_cleanup.cres` | – |
| R-9.14 message for a second program error (24.12.2026) | runtime `l29_text_of_second_program_error.cres` | – |
| R-9.15, R-9.16 uncaught exception, stack trace | `l05_stacktrace.cres`, `l12_describe_throws.cres` | – |
| R-9.9, R-9.11 `try` under locks (24.12.2026) | runtime `l25_try_under_locks.cres` | – |
| R-9.17 state after exceptions and jumps | `a02_rethrow.cres`; runtime `l19_state_after_finally.cres` to `l24_finally_reads_returned_borrow.cres`, `l53_finally_after_chain_break_sets_moved.cres` | `n08_move_in_try.cres`, `n35_chain_break_inside_try.cres`, `n13_finally_replaces_returned_borrow.cres`, `n17_finally_moves_before_break.cres` to `n32_constructor_break_without_field.cres`, `n14_finally_clears_source_of_returned_loop_element.cres`, `n15_finally_clears_receiver_of_returned_result.cres`, `n16_finally_replaces_side_of_returned_choice.cres` |
| R-9.18 no try-with-resources | – | `n10_try_with_resources.cres` |
| R-9.14 Program error during cleanup | runtime `l26_second_error_names_line.cres` | – |
| R-9.14 Release of the rest after the first program error (24.12.2026) | runtime `l33_failed_destructor_releases_rest.cres`, `l34_failed_destructor_in_nested_values.cres`, `l35_program_error_replaces_exception.cres`; Chapter 5: `l185_variable_released_when_temporary_fails.cres`, `l186_parts_released_when_temporary_fails.cres`; Chapter 13: `l302_clear_continues_after_failure.cres`, `l303_map_clear_continues_after_failure.cres` | – |
| R-9.15 Program error while the exception is reported (24.12.2026) | runtime `l31_program_error_in_describe.cres`, `l32_destructor_of_uncaught_exception_throws.cres` | – |
| R-9.14 with other threads (24.12.2026) | Chapter 16: runtime `l80_second_error_while_unwinding`, `l81_error_in_lost_exception_of_scope` | – |
| R-9.19 fail, assert | `a03_fail.cres` | `n09_assert_does_not_exit.cres` |
