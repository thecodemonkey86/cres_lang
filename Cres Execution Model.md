# Cres Execution Model (Chapter 12)

[Deutsch](Cres%20Execution%20Model.de.md)

This document is Chapter 12 of the language specification; the “Cres Specification Outline” lists all chapters. It defines how debug and release mode are related, which behavior of a program is observable, in what the modes may differ, how a program starts and ends, and what happens when resources are exhausted.

All decisions are final (see “Cres Design Decisions”, Sections 1 and 25). Every normative rule has a number `R-12.n`. The conformance tests are in `conformance/ch12_execution/`.

## 0. Additions made while writing the chapter (accepted on 21.11.2026)

| No. | Decision |
|---|---|
| V-12.1 | `args` in `main` contains only the arguments, not the name of the program (as in Java and C#). |
| V-12.2 | Every implementation guarantees at least 10,000 nested method calls before a stack overflow may occur. |

## 1. Two modes, one language

**R-12.1 (Modes).** A program is translated in **debug mode** or in **release mode**; without an option, debug mode applies. The mode decides about checks at run time (R-12.5) and about conditional compilation (R-11.24). The implementation that executes the program is independent of it (made precise on 24.12.2026): `crescc` translates it to a native program, the interpreter `cresi` runs it without a C compiler, and the interpreter in `cresc` serves as a cross-check. A conforming implementation (R-1.5) knows both modes; one with only one mode conforms for that mode at most (R-14.7; made precise on 28.12.2026).

**R-12.2 (Common path).** Both modes go through the same front end: conditional compilation, parsing, name resolution, type check, ownership check and null check. A program that is rejected in one mode is also rejected in the other, unless the difference lies in a branch that is active only in one mode (`#if debug`). How an implementation translates the checked program further is left to it; what is required is the same observable behavior (R-12.4, R-12.5; made precise on 24.12.2026).

**R-12.3 (Reference).** The interpreter in Cres (since M21; since M32 the program `cresi`, which `crescc run --interp` also starts; before that the one in `cresc`, which remains as a cross-check) is the reference implementation. The code generator of `crescc` is tested against it. If only one behavior is allowed for a program, the code generator is at fault if the behavior of the compiled program differs observably (R-12.4) outside the allowed differences (R-12.5). With several threads, several behaviors may be allowed (R-12.6), and a run of the interpreter shows only one of them. Then the code generator is at fault only if the compiled program shows a behavior that is not allowed, that is, if something happens in an order that R-16.18 rules out. Another order of unordered outputs is not an error (made precise on 28.12.2026).

## 2. Observable behavior

**R-12.4 (What is observable).** Observable are
- the output on the standard output and on the error output, in its order,
- the contents of files and directories that were written,
- the input that was read, in its order,
- the exit code and whether the program ends.

A single call that writes to standard output or standard error, or reads from standard input, is not interleaved with such a call of another thread (R-16.18).

Not observable are the running time, the memory use, the addresses of objects, and the order of operations that have none of the effects above.

**R-12.5 (Allowed differences).** Debug and release mode must show the same observable behavior; if several are allowed (R-12.6), both modes allow the same ones (made precise on 28.12.2026). They may differ only in these points:

| Point | Debug | Release | Rule |
|---|---|---|---|
| Integer overflow | program error | calculation modulo 2ⁿ | R-4.14 |
| Shift width outside the range | program error | modulo the bit width | R-4.16 |
| `cast` between integers outside the target range | program error | lower bits | R-4.9 |
| `cast` from floating point outside the range, NaN | program error | saturation, NaN → 0 | R-4.10 |
| Stack trace in messages | always, except in the cases of R-9.16 | left to the implementation | R-9.16 |
| Stack overflow, lack of memory | program error | program error, but possibly at another place | R-12.10 |
| Code in `#if debug` or `#if release` | active or inactive | the other way round | R-11.24 |
| Missing C library or missing symbol if the library has neither `files` nor `optional: true`; with one of them both modes behave the same (R-15.21, R-15.22; made precise on 29.12.2026) | program error before `main` (`NativeError`) | error when building | R-15.12 |

Program errors cannot be caught in any mode (Chapter 9, R-9.14). If one mode reports a program error and the other goes on calculating, the error therefore never chooses a `catch` branch. This restriction does not apply to conditionally compiled code (R-11.24): under `#if debug` and `#if release`, a program may throw different exceptions in each mode and so take different `catch` branches in the same `try` statement (made precise on 28.12.2026).

What `Env::executablePath()` returns depends not on the mode but on the implementation: in an interpreted program the interpreter, in a compiled one the program itself (R-13.44; added on 24.12.2026). Which methods of `Native` exist also depends on the implementation (Chapter 13, Section 28).

**R-12.6 (No undefined behavior).** For every translated program, the specification defines the observable behavior, except for the points in R-12.5 and the places where Chapter 13 expressly leaves a result open, for example because `equals` or `compareTo` of a key does not keep to its conditions (R-13.16, R-13.17, R-13.124); there, too, the result is one of those named (made precise on 1.1.2027). There is no undefined behavior: no invalid memory access (Chapter 5), no null dereference (Chapter 6), no uninitialized values (R-4.46), a fixed order of evaluation (R-8.2) and defined behavior on overflow. For programs with C code or `cres.native`, this holds only under the conditions of R-15.16. A program with several threads may have several permitted behaviors: every interleaving that respects the order of R-16.18 is permitted (Chapter 16, V-16.8).

**R-12.7 (Floating point).** Floating-point operations are executed bit for bit by IEEE 754 in both modes: every operation on its own with rounding to the nearest value, without combining operations into an FMA and without extended intermediate precision. Debug and release give the same bits. The mathematical functions of the standard library for floating-point numbers give the same results in both modes (for those with integers, R-4.14 applies on overflow; made precise on 1.1.2027); the transcendental ones may differ between platforms (R-13.37, R-13.41).

## 3. Program start and end

**R-12.8 (Start).** A program begins with the call of `main(args)`. `args` contains the command line arguments without the name of the program (V-12.1), as `string` values in UTF-8; where an argument is not text, it contains U+FFFD (added on 24.12.2026). There are no global variables and no initialization before `main`: `static const` values are fixed at compile time; a program error in them and a constant that depends on itself are compile errors (Chapter 7, R-7.3).

**R-12.9 (End).** The program ends
- with the return value of `main` as the exit code, after the local variables of `main` have been released;
- with exit code 1 if an exception leaves `main` (R-9.15);
- with exit code 2 on a program error (R-9.14).

On Windows the exit code is the whole `i32`. Linux and macOS pass on only its low 8 bits, so `return 300;` ends with 44 there. But a return value other than 0 appears nowhere as 0: if its low 8 bits are 0, as for 256, the exit code there is 1 (added on 24.12.2026).

There is no function to end the program early (V-13.3), except `Native::exit` in projects with `native: true` (R-13.95). All output is written completely before the end; if that fails, the program ends with the program error `OutputError` (R-13.21), unless it already ends with an error (added on 24.12.2026).

**R-12.10 (Resources).** A stack overflow and a lack of memory are program errors: the program ends with a message and exit code 2. After a stack overflow, cleanup is done as far as it is still possible; the call that cannot begin releases its arguments (R-9.11; added on 24.12.2026). If memory is lacking (`OutOfMemoryError`), the program ends at once and without cleanup, because that would need memory as well: no destructors, `catch` blocks or `finally` blocks run any more in any thread, what has already been output stays output, and the message has no stack trace, not even in debug mode (R-9.16). The same holds if a program asks for more than there is with a single call (`Fmt::padLeft("a", 4611686018427387904)`). A capacity is not a demand: with `reserve` (R-13.99), a channel (R-16.14), a buffer (R-13.138) and as a limit when reading (`Console::read`, R-13.21; `readBytes`, R-13.129; `read` and `readWithin` of a connection, R-13.76), a program may name any number (made precise on 24.12.2026). Every implementation guarantees at least 10,000 nested method calls (V-12.2).

## 4. Memory and threads

**R-12.11 (Release).** Objects are released deterministically as soon as their owner gives them up (Chapter 5); there is no garbage collection. Destructors run in the fixed order (V-7, also for the parts of a value; for the collections of the library R-13.17, R-13.18, R-13.32, R-13.120, R-13.121 and R-13.123); temporary values of a statement are released at its end, the last one created first (M54); if it is aborted, this also holds for every finished owned value that has not been handed to an owner yet (Chapter 9, R-9.11; added on 24.12.2026); a field initializer and a lambda body made of an expression count as a statement of their own here (added on 24.12.2026). Objects in cycles of `shared` references or of handles of `cres.sync` (R-16.4; added on 24.12.2026) are never released.

**R-12.12 (Threads).** A program starts in one thread and can start more with `cres.sync` (Chapter 16). Each object belongs to exactly one thread or to a lock (R-16.38 to R-16.45); the state of a lock is used only by the thread holding it. Another thread receives only values of transferable types (R-16.7), whose tree contains no `shared` or `weak` references (Chapter 5, Section 7), except for the content of a `Parcel` (R-13.94). Strings are exempt from this and need an atomic counter, as do the handles of locks and atomics.

## 5. Conformance tests

The runtime tests are in `conformance/ch12_execution/runtime/` and define the expected behavior per mode (format: Chapter 14). `crescc test` runs them as native programs, `crescc test --interp` with `cresi`, and `cresc test` as a cross-check.

| Rules | Runtime test |
|---|---|
| R-12.5 overflow, shift width | `l01_overflow.cres`, `l12_constructor_argument_overflow.cres`; per type and operation `l13_overflow_ui8_add.cres` to `l43_overflow_f32_cast.cres` |
| R-12.5 cast | `l02_cast.cres` |
| R-12.5 cast at the limits of `i64` and `ui64` (24.12.2026) | `l47_cast_float_at_i64_limit.cres`, `l48_cast_float_at_ui64_limit.cres` |
| R-12.5 the first values outside every integer type (29.12.2026) | `l52_operations_beyond_every_limit.cres`, `l53_cast_beyond_every_limit.cres` |
| R-12.5 overflow with large values in `ui64` and `i64`, one case each in debug mode (29.12.2026) | `l57_overflow_ui64_small_minus_large.cres` to `l69_cast_float_far_below_i64.cres` |
| R-12.5 `cast<char>` without a valid character (29.12.2026) | `l54_char_from_first_surrogate.cres`, `l55_char_from_last_surrogate.cres`, `l56_char_from_number_beyond_unicode.cres`, `l70_char_from_negative_number.cres` |
| R-12.5 shift width outside the type (29.12.2026) | `l71_shift_width_outside_every_type.cres`, `l72_shift_width_i32.cres` to `l75_shift_width_ui64.cres` |
| R-12.5 conditionally compiled code chooses the `catch` branch (28.12.2026) | `l51_catch_chosen_by_conditional_code.cres` |
| R-12.7 floating point | `l03_floating_point.cres`, `l46_product_and_sum_rounded_separately.cres` |
| R-12.8 start | `l08_arguments.cres` |
| R-12.9 exit codes | `l04_exit_code.cres`, `l05_exception_from_main.cres`, `l06_program_error.cres` |
| R-12.10, R-12.11 depth of calls through `try`, `catch` and `finally`, release of long chains (24.12.2026) | `l44_nested_calls_with_try.cres`, `l45_release_of_long_chain.cres` |
| R-12.10 resources | `l09_call_depth.cres`, `l10_stack_overflow.cres`, `l49_out_of_memory.cres`, `l76_deep_constructors.cres`; cleanup after a stack overflow (24.12.2026): `l50_cleanup_after_stack_overflow.cres` |
| R-12.11 order of release | `l07_destructors.cres`, `l11_static_initialization.cres`; Chapter 5: `l181_release_order_of_parts.cres` |
| R-12.11 cycle of `shared` references that arises in a block (2.1.2027) | `l77_cycle_in_a_block.cres` |
