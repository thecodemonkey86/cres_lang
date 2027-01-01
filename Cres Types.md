# Cres Types (Chapter 4)

[Deutsch](Cres%20Types.de.md)

This document is Chapter 4 of the language specification; the “Cres Specification Outline” lists all chapters. It defines which types there are, which values they have, how they are converted into each other, and which operators apply to them. How types interact with ownership and borrows is defined in Chapter 5 (“Cres Ownership Core Calculus”); how nullable values are checked, in Chapter 6.

Every normative rule has a number `R-4.n`. The conformance tests are in `conformance/ch04_types/`.

## 0. New decisions in this chapter

Most of the rules follow from the “Cres Design Decisions” (Sections 2, 4, 6–11 and 18). While they were written out, some smaller points had to be decided as well. They were decided as follows on 20.11.2026, unless another date is given (see “Cres Design Decisions”, Section 18):

| No. | Decision |
|---|---|
| V-4.0 | Correction: by the “common type” rule (R-4.12), `i32 + ui32` has the type `i64` and is not an error. It is an error only if there is no common type, e.g. `i64 + ui64` or `i64 + f64`. |
| V-4.1 | `char` has comparisons but no arithmetic. `cast<char>(n)` with a value that is not a Unicode scalar value is a program error (`CastError`, R-9.2) in **both** modes, because an invalid `char` would corrupt UTF-8 strings. |
| V-4.2 | Shift operators: a shift count outside `0` to bit width − 1 is a program error in debug mode (`OverflowError`, R-9.2); in release mode it is taken modulo the bit width. `>>` shifts arithmetically for signed types, otherwise logically. |
| V-4.3 | The bit operators (`&`, `\|`, `^`, `~`, `<<`, `>>`) exist only for integers and `byte`. For `bool` there are only `!`, `&&`, `\|\|`, `==` and `!=`. |
| V-4.4 | Strings are immutable. `+` joins two strings; numbers do not become strings automatically. `==` and `!=` compare the content; `<`, `<=`, `>`, `>=` compare lexicographically by Unicode scalar values. |
| V-4.5 | Equality of objects uses the generic library mixin `Equatable<T>` with the requirement `bool equals(T other)`. Primitive types, `string`, enums without data and tuples of such elements (R-4.50) count as `Equatable`. Identity is checked by the built-in function `same(a, b)`. |
| V-4.6 | `e as C`: `C` must be a proper subtype of the static type of `e`, otherwise it is a compile error. The result is a borrow `C?`; if `e` is a `shared` value and the target is explicitly `shared`, it is `shared C?` (counter + 1). Version 1 has no downcast that transfers ownership. |
| V-4.7 | Enum variants without a value get the value of the previous variant + 1; the first one gets the value 0. |
| V-4.8 | Arrays and function types have no `==`; tuples have one since M50 (R-4.50). Tuple literals take the element types from the context; otherwise tuple types must match exactly. |
| V-4.9 | There is no automatic conversion between fixed arrays and vectors; both are only borrowed automatically as `Slice<T>`. The size of a fixed array is ≥ 0. |
| V-4.10 | `cast` from integer to floating point and from `f64` to `f32` rounds to the nearest representable value (ties go to the even mantissa) and never throws; values that are too large become ±∞. |
| V-4.11 | `null` needs a nullable context: `var x = null;` is an error. `T??` and `void?` do not exist. |
| V-4.12 | (accepted on 21.11.2026) An enum value is created without `new`: `Color::Red` for a variant without data, `Shape::Circle(2.0)` for one with data (R-4.25). |
| V-4.13 | (accepted on 21.11.2026) Clarification of R-4.12: if both operands are integers, only integer types are considered as the common type. Without this sentence `i32` and `ui32` would have no common type, because `i64` and `f64` both fit and neither can be converted into the other; the table in R-4.12, however, says `i64`. |
| V-4.14 | (accepted on 21.12.2026) The length of a fixed array has the same value as the constant it names: the compiler calculates with the types from Section 4 as in debug mode; an overflow is a compile error in both modes (R-4.30). |

## 1. Overview

| Kind of type | Examples | Section |
|---|---|---|
| Truth value | `bool` | 2 |
| Integers | `i8` … `i64`, `ui8` … `ui64` | 2 |
| Floating point | `f32`, `f64` | 2 |
| Character, raw data | `char`, `byte` | 2 |
| Character string | `string` | 5 |
| Classes and mixins | `Foo`, `Printable`, `List<Foo>` | 6 |
| Enums | `Color`, `Shape` | 7 |
| Fixed arrays, vectors, slices | `i32[16]`, `Foo[]`, `Slice<i32>` | 8 |
| Tuples | `(i32, string)` | 9 |
| Function types | `Func<i32, bool>` | 10 |
| Nullable types | `Foo?`, `i32?` | 11 |
| Type parameters | `T`, `T : Comparable<T>` | 12 |
| `void` | only as a return type and as the last argument of `Func` | 13 |

Class, array, tuple and function types can be preceded by an ownership form (`own`, `shared`, `weak`) or, on parameters, by `mut`; Chapter 5 defines what these mean. The type rules of this chapter look only at the type without its ownership form, unless they say otherwise.

**R-4.52 (shared before copyable types, 22.12.2026).** Before a copyable type (Chapter 5, R-5.26), `shared` changes nothing: assignment and passing copy the value as they do without `shared`. This holds for primitive types, `string` and enums without data, and likewise for `T?` and tuples of copyable parts (F-22): after `shared (i64, i64) u = t; t.1 = 7;`, `u.1` is unchanged, `same(t, u)` is `false`, and a value of type `(i64, i64)` fits where `shared (i64, i64)` is required, and vice versa. The form is needed because `shared T` with `T = i64` is written this way, for example `shared i64[]` as the result of `Iter::map` (Chapter 13, R-13.42). This holds for places too (22.12.2026): the write permission and the loans are those without `shared`. After `const shared (i64, i64) t = (1, 2);`, `t.1 = 5;` is an error (R-8.18), and so it is on an ordinary parameter, a loop variable without `mut`, in an `own` lambda that captures `t`, and on the value result of a call (R-8.19); on a `case` binding it changes only the binding, as without `shared` (R-8.24); and a borrow of `t.0` does not lock `t.1`. If the type names a type parameter (`shared T`, `shared (T, i64)`), the type argument decides. Generic code may do with such a place only what is allowed with and without a shared value: writing to an element requires the write permission without `shared`, and a borrow of one element locks all of them. A `mut` method on a value of type `shared T` is allowed, because only an object has one, and that object is then shared.

**R-4.53 (Shared values, M63).** Before a tuple type with a part that is not copyable, before a function type and before an enum with data, `shared` makes the value a *shared value*: a value with identity, counter and lock, like a `shared` object of a class with one field that holds the value (Chapter 5, Section 7). It arises where an owned value goes to a target of type `shared X` (V-9), also a lambda expression as the argument for a parameter `shared Func<…>`, and is released when the last holder goes; its parts are released exactly once. All holders see the same value: `same(a, b)` is `true`, and an assignment to an element `a.i` is visible through every holder. Where a value of type `shared X` is used as an `X`, it acts like a field of type `X` in a `shared` object:

- `t.i` is a place (R-4.49) with the run-time check for `shared` (Chapter 5, V-1). `ref` to an element, a borrowed argument for a parameter `X`, a loop over an element and a loop over shared values with a variable of type `X` (`for (X x : v)`, for the iteration at hand, like `ref X x = v[i]`) lock the shared value for reading for that time, `ref mut` and a `mut` argument for writing; an access that violates this ends with `BorrowError`.
- A shared value as the result of a call or as an element of a vector carries a place: `h.get().1 = 9;` and `v[0].1 = 9;` write for all holders (an owned tuple as a temporary value is not a target, R-8.19).
- A shared function value is called (R-10.15), a shared enum is read in `switch` (its data are read-only, R-5.13), a shared tuple is decomposed in `for ((A a, B b) : v)` and `unpack()` without moving it. Its parts that are not copyable cannot be taken out (R-5.3, V-9).
- `==`, `hash` and `compareTo` of a shared tuple compare the elements (R-4.50), also in generic code with `Equatable`, `Hashable` and `Comparable`; identity is asked by `same`. `copy(s)` yields an owned value with copied content if its parts can be copied (Chapter 7, R-7.11); for a function value it stays an error (R-10.15).

In generic code with `shared T` the type argument decides whether a shared value arises: `(null, 2)` becomes one as `(Box?, i64)` and stays a copy as `(i64?, i64)` (R-4.52). For this, the type arguments of a class also hold in its static methods and in an `own` lambda of one of its methods (Chapter 7, R-7.27). A shared value satisfies `Equatable`, `Hashable` and `Comparable` if its content does, like a reference to a shared object (R-4.42; changed on 24.12.2026): `Map<shared (Key, i64), V>` searches by the elements of the tuple. No shared value crosses threads (Chapter 16, R-16.7).

## 2. Primitive types

**R-4.1 (Value ranges).**

| Type | Values |
|---|---|
| `bool` | `true`, `false` |
| `i8`, `i16`, `i32`, `i64` | Two's complement with 8, 16, 32, 64 bits |
| `ui8`, `ui16`, `ui32`, `ui64` | 0 to 2ⁿ − 1 with n = 8, 16, 32, 64 |
| `f32`, `f64` | IEEE 754 binary32 and binary64, including ±0, ±∞ and NaN |
| `char` | Unicode scalar values: 0 to 0x10FFFF without 0xD800 to 0xDFFF |
| `byte` | 8 bits of raw data |

**R-4.2 (Copying).** Values of primitive types are copied when they are assigned, passed and returned. They have no ownership form. `own` before a copyable type (Chapter 5, R-5.26) is allowed and changes nothing about the value; on a parameter it belongs to the signature as usual (R-7.13, R-10.13; decided on 23.12.2026).

**R-4.3 (bool).** The conditions of `if`, `while`, `do`-`while`, `for` and `? :` and the operands of `!`, `&&` and `||` must have the type `bool`. There is no conversion between `bool` and other types, not even with `cast`.

**R-4.4 (char, V-4.1).** For `char` the operators `==`, `!=`, `<`, `<=`, `>` and `>=` are defined (by scalar value), but no arithmetic. `cast<T>(c)` with an integer type `T` yields the scalar value (with the range check of R-4.9). `cast<char>(n)` is a program error in both modes (`CastError`, R-9.2) if `n` is not a scalar value.

**R-4.5 (byte).** `byte` is a type of its own for raw data. Allowed are `==`, `!=`, `<`, `<=`, `>`, `>=` and the bit operators (V-4.3); arithmetic is an error. `cast<ui8>(b)` and `cast<byte>(u)` with `u : ui8` convert without loss and never throw. There are no other conversions to or from `byte`.

## 3. Conversions between number types

**R-4.6 (Automatic conversion).** A number is converted automatically into another number type if every value of the source type can be represented exactly in the target type. This gives exactly these conversions:

| From | Automatically to |
|---|---|
| `i8` | `i16`, `i32`, `i64`, `f32`, `f64` |
| `i16` | `i32`, `i64`, `f32`, `f64` |
| `i32` | `i64`, `f64` |
| `i64` | – |
| `ui8` | `ui16`, `ui32`, `ui64`, `i16`, `i32`, `i64`, `f32`, `f64` |
| `ui16` | `ui32`, `ui64`, `i32`, `i64`, `f32`, `f64` |
| `ui32` | `ui64`, `i64`, `f64` |
| `ui64` | – |
| `f32` | `f64` |
| `f64` | – |

`bool`, `char` and `byte` are never converted automatically. The automatic conversion applies to assignments, initializers, arguments, return values and operands (R-4.12).

**R-4.7 (Literals).** A number literal has the type that the context requires. The compiler checks whether the value fits (`i8 b = 300;` is an error; `f32 x = 0.1;` is allowed and rounds). Without a context, an integer literal is `i32`, or `i64` if the value is too large, and a floating point literal is `f64`; if the value does not fit `i64` either, the literal is an error (`var x = 9223372036854775808;`, added on 24.12.2026). Floating point literals may have an exponent (`6.022e23`, `2.5E-3`, see Chapter 2); if the value is not finite in the target type (`f32 x = 1.0e39;`), this is an error. A literal is rounded as `parse` rounds its text (Chapter 13, R-13.11), with every digit it has (made precise on 24.12.2026). An integer literal in a floating point context may have any length; its value is rounded directly to the target type and checked in the same way (`f64 x = -18446744073709551615;` is −2⁶⁴ after rounding, `-0` is +0). If a literal is an operand next to a value of another number type, that type is the context (`x + 1` with `x : i8` is calculated in `i8`); the shift count of `<<` and `>>` is an exception: its context is always `i32` (R-4.16). A floating point literal never takes an integer type: `m + 2.5` with `m : i32` is an error, write `cast<f64>(m) + 2.5` (added on 24.12.2026).

**R-4.8 (Explicit conversion).** `cast<T>(e)` converts between number types in any direction, and also between `char` and integers (R-4.4), `byte` and `ui8` (R-4.5), and enums with number values and integers (R-4.27). These values have no owner; `own` before `T` is therefore an error (`cast<own i64>(n)`; decided on 23.12.2026).

**R-4.9 (cast between integers).** If the value fits into the target type, it is kept. Otherwise it is a program error in debug mode (R-9.2, R-12.5); in release mode the lower bits are kept (two's complement).

**R-4.10 (cast from floating point to integer).** The digits after the decimal point are cut off (rounding toward zero). If the result is outside the target type or the value is NaN, it is a program error in debug mode (R-9.2, R-12.5); in release mode the result is the largest or smallest value of the target type (saturation), and NaN becomes 0.

**R-4.11 (cast to floating point, V-4.10).** Integer → floating point and `f64` → `f32` round to the nearest representable value; ties go to the even mantissa. Values that are too large become ±∞. These conversions never throw.

## 4. Operators on primitive types

**R-4.12 (Common type, V-4.0).** For binary arithmetic operators and comparisons, both operands are converted to their **common type**: the type `T` into which both can be converted automatically (R-4.6) and which itself can be converted into every other such type; if both operands are integers, only integer types are considered (V-4.13). If there is none, the expression is an error and needs a `cast`. Examples:

| Operands | Common type |
|---|---|
| `i8`, `i32` | `i32` |
| `i8`, `ui8` | `i16` |
| `i32`, `ui32` | `i64` |
| `i32`, `f32` | `f64` |
| `i64`, `ui64` | none – error |
| `i64`, `f64` | none – error |
| `ui64`, `f32` | none – error |

This also makes mixed comparisons mathematically correct: `cast<i32>(-1) < cast<ui32>(3_000_000_000)` is `true`.

**R-4.13 (Arithmetic).** `+`, `-`, `*`, `/`, `%` and unary `-` exist for integer and floating point types. The result has the common type. `++` and `--` exist only for integer types (R-8.8). Unary `-` on an unsigned type is an error.

**R-4.14 (Overflow).** If the mathematical result of an integer operation is outside the result type, this is a program error in debug mode (`OverflowError`, R-9.2, R-12.5) that cannot be caught; release mode calculates modulo 2ⁿ. This also holds for `i32::MIN / -1`. `<<` is an exception (R-4.16).

**R-4.15 (Division).** Integer division rounds toward zero; `a % b` has the sign of `a`, and `(a / b) * b + a % b == a` holds. Integer division and integer `%` by 0 are a program error in both modes (`DivisionError`, R-9.2). Floating point operations follow IEEE 754 (division by 0 gives ±∞ or NaN) and never throw, not even `%` by 0. `%` on floating point numbers is the remainder of the division rounded toward zero (`fmod` in C), not the `remainder` operation of IEEE 754: for finite `a` and `b` other than 0, `a % b` equals `a − n · b` with the quotient `n` rounded toward zero, computed exactly, and has the sign of `a` (`7.0 % 4.0` is 3, `-7.0 % 4.0` is −3, `5.5 % -2.0` is 1.5). `a % 0.0`, `±∞ % b` and every remainder with NaN are NaN; `a % ±∞` is `a` for finite `a`.

**R-4.16 (Bit operators, V-4.2, V-4.3).** `&`, `|`, `^`, `~` exist for integer types (common type) and for `byte`. `<<` and `>>` have the type of the left operand; the right one is an integer of any integer type and is not adapted to the left one. The shift count has the context `i32`, whatever the left operand is: a literal there is `i32` and must fit into `i32` (R-4.7; `a << 2147483648` is an error); a shift count with a type of its own, such as `i64 n`, keeps it. If the shift count is outside 0 to bit width − 1, it is a program error in debug mode (R-9.2, R-12.5); in release mode it is taken modulo the bit width. `>>` is arithmetic for signed types, otherwise logical. `<<` fills with zeros from the right; bits shifted out are dropped in both modes, and the remaining bit pattern is read in the type of the left operand. This is not an overflow under R-4.14: with `i8 a = 64;`, `a << 1` is −128 in both modes.

**R-4.17 (Comparisons).** `==`, `!=`, `<`, `<=`, `>`, `>=` exist for number types (common type), `char` and `byte`; `==` and `!=` also for `bool`. The result is `bool`. Comparisons with NaN are always `false`, except for `!=`.

## 5. string

**R-4.18 (Values).** A `string` is an immutable sequence of Unicode scalar values, stored as UTF-8. Strings are shared implicitly and take no part in ownership and borrows (Chapter 5); assigning and passing them copies only the reference.

**R-4.19 (Access).**

| Expression | Type | Meaning |
|---|---|---|
| `s.length` | `i64` | Number of characters (scalar values) |
| `s[i]` | `char` | i-th character, from 0 |
| `s.byteLength` | `i64` | Number of bytes in the UTF-8 form |
| `s.byteAt(i)` | `byte` | i-th byte, from 0 |
| `for (char c : s)` | | Iteration over the characters |

An index outside the range is a program error (`IndexError`, R-9.2). `s[i] = c` is an error because strings are immutable. With UTF-8, `s.length` and `s[i]` can take time proportional to the length; an implementation may cache helper data for this.

**R-4.20 (Operators, V-4.4).** `a + b` joins two strings. Other operands are not converted automatically (`"n=" + 3` is an error). `==` and `!=` compare the content; `<`, `<=`, `>`, `>=` compare lexicographically by scalar values.

## 6. Classes and mixins

**R-4.21 (Nominal types).** Every class and every mixin is a type of its own. Two class types are equal only if they have the same declaration and the same type arguments.

**R-4.22 (Subtypes).** `C <: D` holds if
- `C = D`, or
- `C` inherits directly from `D` (`class C : D`), or
- `C` imports the mixin `D` (`import D;`), or
- there is an `E` with `C <: E` and `E <: D`.

A value of type `C` may stand wherever `D` is required; this holds with the same ownership form (Chapter 5, Section 4.4). If an `own` object is passed this way, it is moved. Primitive types and `string` are not subtypes, but their values are converted to `Equatable<T>`, `Comparable<T>` and `Hashable` where they satisfy the mixin by themselves (Chapter 13, R-13.8). A number literal counts with its default type here (R-4.7): `Equatable<i32> e = 1;` is allowed, `Equatable<i64> e = 1;` is an error (made precise on 30.12.2026).

**R-4.23 (Downcast, V-4.6).** `e as C` checks at run time whether the object that `e` denotes has the type `C` (or a subtype of it). Its type arguments belong to the type (R-4.43): `b as Box<string>` is `null` if `b` denotes a `Box<i64>`.
- `C` is a class or mixin type without `?` and a proper subtype of the static type of `e`; otherwise the expression is an error. No ownership form stands before `C`, not even `own`: the form of the result follows from `e` (`own` decided on 23.12.2026).
- If `e` is a place, the result is a borrow of type `C?`: `ref Circle? c = s as Circle;`. It counts as a borrow of `e` in the sense of Chapter 5.
- If `e` has the type `shared D`, the result is `shared C?`. A target that is explicitly `shared`, or `var`, increments the counter: `shared Circle? c = s as Circle;`; `ref Circle? c = s as Circle;` borrows and locks the object. `Circle? c = s as Circle;` is an error, because `shared` never becomes `own` (V-9).
- If the type does not fit, the result is `null`. `as` never throws.
- A downcast that passes ownership (`own Base` → `own Derived`) does not exist in version 1. Unless `e` is `shared`, the result must therefore not stand in any position that owns its value: `Circle? c = s as Circle;` and `var c = s as Circle;` are errors, and so are an assignment, an `own` argument, `return`, the result of a lambda, an element of a literal and a target `shared Circle?`. This also holds when `e` is not a place (`make() as Circle`). Allowed are `ref`, a borrowed parameter `Circle?`, the comparison with `null` and `?.`.
- A choice with an own side counts as not `shared` here, even if another side is shared and it therefore has the type `shared D` (R-8.9): with an own `a` and a shared `s`, `shared Circle? c = (b ? a : s) as Circle;` is an error, and so it is with `new Circle()` as the own side. The downcast may be borrowed: as an ordinary argument, with `?.` and in the comparison with `null`. If the result is to be kept, the choice first goes into a variable, which also takes over the own object: `shared Shape t = b ? a : s; shared Circle? c = t as Circle;` (decided on 28.12.2026, F-43).

**R-4.24 (Equality of objects, V-4.5).** `a == b` and `a != b` are allowed for objects only if the class of `a` imports the library mixin `Equatable<T>` and `b` is an argument for its `equals`. `b` need not be an object: it is treated like the argument of `equals(T other)`, so a literal adapts to `T`. If the class imports `Equatable` with several type arguments, the choice among them is made as among overloads (R-7.17); an ambiguous comparison is an error. `a == b` then means `a.equals(b)`, and `a != b` means `!a.equals(b)`; the operands are also borrowed and locked like the receiver and the argument of this call (Chapter 5, 4.2). The right-hand side must therefore not replace the left operand. Comparing a nullable value with `null` is always allowed (Chapter 6). The built-in function `same(a, b)` yields `true` if `a` and `b` denote the same object; it takes two borrows of objects (R-5.9).

## 7. Enums

**R-4.25 (Variants).** An enum is a nominal type with a fixed set of variants. A variant carries data (`Circle(f64 radius)`), a fixed number value (`Red = 1`) or nothing. An enum with number values has no variants with data. The data of a variant have different names. A value is created without `new` as `E::V` or, with data, as `E::V(a₁, …, aₙ)`; the arguments are passed as for a constructor (V-4.12).

**R-4.26 (Number values, V-4.7).** Number values are integer literals, also negative ones, in the range of `i32`, and unique within an enum. In an enum without data, a variant without a value has the value of the previous variant + 1; the first one has the value 0.

**R-4.27 (Conversion).** Enums are never converted automatically. For an enum without data, `cast<T>(e)` with an integer type `T` yields the number value of the variant (range check as in R-4.9). `cast<E>(n)` yields the variant with the value `n`; if there is none, this is a program error in both modes (`CastError`, R-9.2). For enums with data there is no conversion.

**R-4.28 (Equality).** `==` and `!=` are allowed for enums without data and compare the variant. Enums with data are compared with `switch`.

**R-4.29 (Ownership).** An enum value owns its data. `mut` before the data of a variant is therefore an error (`V(mut Box b)`; added on 24.12.2026). Enums without data are copied like primitive values; enums with data behave like objects (Chapter 5).

## 8. Fixed arrays, vectors and slices

**R-4.30 (Types).** `T[N]` is a fixed array with `N` elements; `N` is an integer literal or a `static const` integer constant ≥ 0 and at most the largest value of `i64` (made precise on 24.12.2026). `T[]` is a vector. `Slice<T>` is a borrowed view of a section of a fixed array or vector. All elements have the type `T`. `T[N]` and `T[M]` are the same type only if `N = M`.

The constant stands in the class itself or in a base class (`N`) or in a named class (`C::N`); it must be visible at this point (R-7.2). It can serve as a length if its value is a constant expression (V-4.14): integer literals, other such constants, `T::MIN` and `T::MAX` of an integer type, `cast<T>(e)` to an integer type, `-`, `~`, `+`, `*`, `/`, `%`, `&`, `|`, `^`, `<<`, `>>` and parentheses. The calculation uses the types and rules of Sections 3 and 4 as in debug mode. If the expression is a program error there (overflow, division by 0, shift count, `cast` outside the range), the constant itself is a compile error in both modes (Chapter 7, R-7.3), and the array is not reported again: with `static const i8 A = 100;` and `static const i8 N = A + A;` the error is at `A + A` and not at `i32[N]` (changed on 24.12.2026). A negative value and one outside `i64` are errors at the array.

**R-4.31 (Conversions, V-4.9).** `T[N]` and `T[]` are automatically borrowed as `Slice<T>` (for reading; with `mut` for writing). There is no automatic conversion between `T[N]` and `T[]`. Arrays are invariant: `Circle[]` is not a `Shape[]`. The ownership form of the elements must match as well: `Box[]` is not a `Slice<shared Box>` and `shared Box[N]` is not a `Box[N]`, because otherwise there would be shared references to objects that are released together with their container (Chapter 5, V-9). Before a copyable element type the form means nothing (R-4.52); `i64[]` is also a `Slice<shared i64>`. Between `i64[]` and `shared i64[]` as vectors, however, there is no conversion (R-4.43; made precise on 1.1.2027).

**R-4.32 (Literals).** An array literal `[a, b, c]` has the type that the context requires; each element is converted to the element type. For fixed arrays the number of elements must be right. If the context gives no element type (`var v = […];`, the source of a loop or of a chain, an argument from which a type parameter is still to be inferred), the literal is a vector and its first element determines the element type: it has the type it has without a context (R-4.7), and every other element is converted to that type (made precise on 24.12.2026). In an argument of a generic method this holds for a type parameter only if the literal contains more than number literals for it; otherwise all the numbers together determine it (R-4.44): `h([1, 2.5])` with `h<T>(T[] v)` has `T = f64` (made precise on 28.12.2026). So `[n, null]` with `n : i64?` is an `i64?[]`, and `[new A(), new B()]` with `B <: A` is an `A[]`; `[null, n]` (R-4.40), `[new B(), new A()]` (R-4.22) and `[1, 2.5]` (R-4.7) are errors. `[]` needs a context.

**R-4.33 (Length and index).** `.length` has the type `i64`. Indices are integers that can be converted automatically to `i64`; an index outside `0` to `length − 1` is a program error (`IndexError`, R-9.2). Arrays have no `==` (V-4.8).

**R-4.51 (Slices only as parameters and local variables, made precise on 15.12.2026).** A slice is a borrow (R-4.30) and does not become part of another value. `Slice<T>` and `Slice<T>?` are types of parameters (also of a lambda and in `Func<Slice<T>, R>`) and of local variables. In every other position they are an error: as an element of a vector, of a fixed array, of a tuple or of a slice, as a field, as data of an enum variant, as a type argument, with `shared` or `weak`, and as a return type, `ref Slice<T>` included. The same holds when the type is inferred, no matter how deep the slice stands in it: `var t = (v[0..1], 1);`, `var q = [v[0..1]];`, `f(v[0..1])` and `f((v[0..1], 1))` with `f<T>(T x)`, and a lambda that yields a slice or a tuple with a slice. The reason is the loan: it belongs to the local variable (Chapter 5, "Local slices"); a value containing the slice would outlive it and read a source that has been changed or released in the meantime. Instead of a slice, pass on its bounds, or copy the elements. The pieces of `chunked` and `windowed` (Chapter 13, R-13.119) are slices while the chain runs; they are not a result of the chain, so not through `first()`, `minBy`, `toVector()` or `groupBy` either, nor in a tuple that `map` yields.

## 9. Tuples

**R-4.34 (Types).** `(T₁, …, Tₙ)` with n ≥ 2 is a tuple type. Two tuple types are the same if they have the same number of elements with the same types. There are no subtypes between tuples, and a tuple value is not converted automatically (R-4.6), neither in an assignment nor when it is decomposed: with `a : (i32, i32)`, `(i64, i64) b = a;` and `(i64 x, i64 y) = a;` are errors, as is `(Animal, i32) t = d;` with `d : (Dog, i32)`. A tuple literal, by contrast, takes over the element types from the context (R-4.35, V-4.8) and converts each element on its own: `(i32 x, i32 y) = a; (i64, i64) b = (x, y);`. Whether two tuples are equal and how they are ordered is governed by R-4.50.

**R-4.35 (Use).** Tuples come from a return value (`(i32, string) f()`) or from a literal (`(1, "a")`). A tuple literal takes over the element types from the context (V-4.8), also from a nullable target `(T₁, …, Tₙ)?` (M50). A tuple is decomposed: `(i32 a, string b) = t;` or `(a, b) = t;`. A tuple that lies in a collection is decomposed without moving it by `for ((T₁ x₁, …, Tₙ xₙ) : c)` (Chapter 8, R-8.23) and in a chain by `unpack()` (Chapter 13, R-13.126): each element is then a read borrow like a borrow of a field (Chapter 5), for primitive types and `string` a copy, as `shared T x` over an element of type `shared T` a reference of its own (added on 24.12.2026), and the tuple stays where it is (M49); with `mut` before a part and before the source, the part is the place of its element (R-8.23, M54). A single element is read by the element access `t.0` (R-4.49) without decomposing the tuple; comparison and hashing are governed by R-4.50.

**R-4.36 (Ownership).** A tuple owns its elements. When it is decomposed, they pass to the new variables. The same notation decomposes an `own` object of a class without a destructor into its fields (Chapter 5, R-5.25).

**R-4.49 (Element access).** `t.i` with an integer `i` without suffix, without a leading zero and without `_`, `0 ≤ i < n`, is element `i` of a tuple `t` of type `(T₁, …, Tₙ)` and has type `Tᵢ₊₁`. It is a place like a field `x.f` (Chapter 5, M54): read, a copy for primitive types and `string`, otherwise a borrow with the same loan as `t`. Its write permission follows that of `t` (R-8.19): if `t` is writable (an own local variable, a `mut` parameter, a `ref mut` binding, a loop variable with `mut`, a field through a mutable `this` or object, an element `v[k]` of a mutable vector, again an element `u.j`), then `t.i = e;`, `t.i += e;`, `t.i++`, `f(mut t.i)` and `ref mut T r = mut t.i;` are allowed, through an object in the tuple also `t.i.f = e;` and a call of a `mut` method `t.i.m()`; otherwise they are errors with the rule that takes the write permission, as for a field. A `const` variable and a static constant are immutable with their elements (R-8.18); the fields of an object in an element of a `const` variable are as little writable as those of an object in the variable itself (`const` applies deeply; decided on 17.12.2026). If the variable itself holds a shared value (R-4.53), only the reference is constant (R-8.18): after `const shared (Box, i64) t = …;`, `t.1 = 7;` and `t.0.v = 7;` are allowed. A `shared` reference in an element does not lift `const`, however: with `const (shared Box, i64) t`, `t.0.v = 7;` is an error (made precise on 22.12.2026). An assignment to an element with ownership releases the old value. Nothing is moved out of `t.i`, not even out of an owned tuple; decomposing does that (R-4.36), and as for fields `replace(mut t.i, new)` and for a nullable element `take(mut t.i)` (V-3). A borrow of `t.i` is a loan on the path `t.i`: it locks `t` and `t.i`, not `t.j` (Chapter 5). A copy of a copyable tuple is independent (R-5.26): after `b = a; b.0 = 9;`, `a.0` is unchanged. `t?.i` is not an assignment target, and a call stays none (R-8.19). A tuple element under a call, however, is a target like a field under it (decided on 17.12.2026): `m.at(k).0 = e;`, `m.at(k).0 += e;` and `m.at(k).0++` write into the element when the result is `ref mut T`; under a result `ref T` they are errors like every write (R-5.24). An element of a result `ref T` or `ref mut T` may be bound like the result itself, and with `ref mut T` passed as a `mut` argument (`ref mut i64 a = mut m.at(k).0;`, `inc(mut m.at(k).0)`); the loan is the one on the receiver (R-5.24). An element of a tuple literal or of a call that returns a value is no target and no `mut` argument (R-8.19), except when the result is a shared value (`h.get().1 = 9;`, R-4.53). A variable of tuple type is assigned only once it is assigned as a whole (R-4.46). Like a field, an element is not narrowed (Chapter 6, R-6.4). `t?.i` on a `(T₁, …, Tₙ)?` yields `Tᵢ₊₁?` (Chapter 6). An index out of range is a compile-time error; there is no computed index. A sequence of digits after `.` or `?.` is an integer, even with whitespace or a comment in between: `t.0.1` and `t. 0.1` are element 1 of element 0. An exponent is an error there (`t.0.1e5`; made precise on 24.12.2026). `t.i(…)` calls a function value in an element like one in a field (Chapter 10, R-10.17). Types other than tuples have no element access, `Entry` included. Which steps a path has and what each keeps of the write permission, the loan and the lock is summarised by the table in chapter 5, section 3.1 (M59).

**R-4.50 (Comparison and hashing).** A tuple type satisfies `Equatable`, `Hashable` and `Comparable` by itself if each of its elements satisfies them (Chapter 13, R-13.6 to R-13.8), also as a constraint of a type parameter (R-4.42). `a == b` requires two tuples of the same type; it compares the elements from the left with `==` and stops at the first difference. `compareTo` orders lexicographically by `compareTo` of the elements (floating point numbers as in R-13.7); `<`, `<=`, `>` and `>=` follow from it. With a NaN element the two disagree, unlike for single numbers (R-4.17): for `==`, NaN is not equal to NaN, for `compareTo` it is. So with `t : (f64, i32)` and NaN in `t.0`, `t == t` is false, while `t <= t` and `t >= t` are true (made precise on 24.12.2026). `hash` combines the hash values of the elements; the formula is not part of the rule (R-13.8). Tuples are thus keys of `Map`, `Set`, `SortedMap` and `SortedSet`, elements of `sort`, `sorted()` and `distinct()` and keys of `minBy` and `maxBy`; `min()` and `max()` of a chain stay with numbers and `string` (R-13.112). A tuple with an element that lacks the property (a class without `Equatable`, a `Func`, a vector, `bool` for `Comparable`) does not satisfy it; then `==` or `<` is an error. A tuple literal on one side takes over the element types of the other side (R-4.35): `t == (1, "a")` with `t : (i64, string)`.

## 10. Function types

**R-4.37 (Func).** `Func<P₁, …, Pₙ, R>` is the type of a function with the parameters `P₁ … Pₙ` and the return type `R`; `Func<R>` has no parameters. `void` may stand only in the last position. Parameters can be marked like method parameters (`Func<mut Foo, void>`, `Func<own Foo, void>`; Chapter 10, R-10.13). Function types are structural and invariant: `Func<A, B>` and `Func<C, D>` are equal only if `A = C` and `B = D`.

**R-4.38 (Values).** Values of a function type come only from lambdas. A parameter of type `Func<…>` takes ordinary lambdas and `own` lambdas; variables, fields and return values take only `own` lambdas (Chapter 5, Section 7). Function types have no `==`.

## 11. Nullable types

**R-4.39 (Formation, V-4.11).** For every type `T` except `void` there is the nullable type `T?`; it contains all values of `T` and `null`. `T??` does not exist, not even with whitespace or a comment between the question marks (`i32? ?`; made precise on 24.12.2026). Primitive types (`i32?`), tuples (`(i32, string)?`), arrays (`Foo[]?`) and types with an ownership form (`shared Foo?`, `weak Foo?`) become nullable too. `Foo?[]` is a vector of nullable elements, `Foo[]?` is a nullable vector.

**R-4.40 (Conversion).** `T` is converted automatically to `T?`; the way back leads only through the checks of Chapter 6. If `S` can be converted automatically to `T`, so can `S?` to `T?`: `i32?` to `i64?`, `Circle?` to `Shape?`, `i32[]?` to `Slice<i32>?` (F-57, added on 1.1.2027). The literal `null` needs a context of nullable type; `var x = null;` is an error. Nor is there such a context where the type is only inferred from the value: `var t = (null, 1);`, `f([null])` with `f<T>(T x)`, and `map((i64 x) => null)` in a chain are errors.

**R-4.41 (weak).** `weak Foo` is a reference that is never `null`, but its target may have been released. `w.lock()` therefore always yields `shared Foo?`. A `weak` value arises only from `shared` or `weak` (Chapter 5, V-6, V-13); `weak Foo w = new Foo();` is an error. This holds for every side of a choice: `weak Foo? w = c ? a : s;` with an own `a` and a shared `s` is an error, although the choice has the type `shared Foo` (Chapter 8, R-8.9; decided on 29.12.2026). A comparison with `==`, `!=`, `<`, `<=`, `>` or `>=` also requires `lock()` first; without `lock()`, only a nullable `weak` reference can be compared with `null` (made precise on 24.12.2026). `weak` needs a type with identity. Before a tuple with a part that is not copyable, a function type and an enum with data, `weak X` refers to the shared value (R-4.53), and `lock()` yields `shared X?` as long as a holder lives. Before a written-out copyable type (Chapter 5, R-5.26), `weak` is an error: `weak i64`, `weak (i64, i64)`, `weak (shared Box, i64)`, `weak Color` with an enum without data (F-23). If the type names a type parameter (`weak T`, `weak (T, i64)`), it is allowed, and the type after inserting all type arguments decides: if it is copyable, the reference holds a copy, and `lock()` always yields it; otherwise it refers to the shared value. `weak (T, Box)` with `T = i64` and a class `Box` is therefore a reference, although `i64` is copyable.

## 12. Type parameters

**R-4.42 (Constraints).** A type parameter `T` stands for any type except `void`, also for primitive types. With constraints `T : M₁ & … & Mₙ`, the type argument must be a subtype of every `Mᵢ`. In the body, only the operations that the constraints promise are allowed on `T`; `==` requires `T : Equatable<T>`. Primitive types, `string`, enums without data and tuples of such elements (R-4.50) satisfy `Equatable` by themselves; Chapter 13 says what this means (R-13.8). If `X` satisfies one of the constraints `Equatable`, `Comparable` and `Hashable`, `shared X` satisfies it as well (so `shared P` satisfies `Comparable<shared P>` if `P` satisfies `Comparable<P>`), in the collections and chains of the library as in a program's own code: the methods of these mixins only borrow, the object is compared and hashed, and `same` asks for the identity. `shared X` does not satisfy another mixin that `X` imports, because its methods can be `mut` or take over their argument. `weak X` satisfies none of these constraints, not as `weak T` or as an element of a tuple either, because the object may already have been released (changed on 24.12.2026). The built-in constraint `Transferable` is satisfied by every transferable type (R-16.7, R-16.8), the built-in constraint `Copyable` by every copyable type (R-5.26, R-7.29). A value of type `T` can be copied in the generic body only if `T` carries the constraint `Copyable`, from its declaration or from a `where` clause of the method (R-7.30); otherwise a type parameter is not a copyable type (R-5.26).

**R-4.43 (Invariance).** Generic types are invariant: `List<Circle>` is not a subtype of `List<Shape>`, even if `Circle <: Shape`. Likewise, `List<shared i32>` and `List<i32>` are different types, also for `as` (R-4.23), although `shared` before `i32` changes nothing about a value (R-4.52; made precise on 30.12.2026).

**R-4.44 (Inference).** For generic methods, the type arguments are inferred only from the arguments. If a type parameter cannot be inferred unambiguously, this is an error. The order of the arguments does not matter. A type parameter `T` is determined by the first of these stages on which an argument names a type for it (made precise on 28.12.2026):

1. Arguments whose type must fit exactly because `T` stands below another type in the parameter type (`T[]`, `Box<T>`, `(T, i32)`, `Func<T>`, but not `T?` and `shared T`), and the parameter types of a lambda. For `Equatable<T>` and `Comparable<T>`, a value of a primitive type or a `string` also names its type if it fits the mixin (R-4.22), and a number literal or a choice of number literals names the type that it has without a context: with `f<T>(Equatable<T> x)`, `f(1)` has `T = i32` (F-60, added on 1.1.2027). A value whose type is itself a type parameter names for a mixin what the mixins of its constraints say there (R-7.24): in the body of `class K<U : Comparable<U>>`, `f(x)` with `U x` has `T = U`. If the constraints name different types, it names none, like a class with two such imports (R-7.28; F-73, added on 1.1.2027). A value that can be `null` names on this stage the same as without the `?`; whether it fits is decided only when it is passed.
2. In such places an array or tuple literal with the type it has without a context (R-4.32) and a lambda with its return type (R-10.3), if it contains more than number literals for `T` (`[n, 1]`, `() => n`). A lambda with a block body always counts here: `() => { return 1; }` names `i32`. Of a tuple literal for a tuple type, each element counts on its own: with `f<T>((T, T) x)`, `i64 l` and `i8 b`, `f((1, l))` has `T = i64`, and `f((l, b))` is an error because two elements name different types (F-62, added on 1.1.2027).
3. Arguments for a parameter of type `T`, `T?`, `shared T` or `weak T` that are not number literals. For `T?`, a value of type `Circle?` names the type `Circle`; R-7.28 says what a shared value names. An array or tuple literal counts as a whole here: `one([1, 2])` with `one<T>(T x)` has `T = i32[]`. If there is no such argument, the function type of a lambda counts (R-10.4).
4. The number literals, all together, also those in array and tuple literals and as the result of an expression-bodied lambda. A choice (`? :`, `??`, parentheses) that only number literals can come from counts like them: with `f<T>(T x, T y)` and `i8 b`, `f(b, yes ? 1 : 2)` has `T = i8` (F-59, added on 1.1.2027). A number in a tuple literal also counts if another element names nothing: for `(T, T[]?)`, `(1, null)` has `T = i32` (wording made precise on 1.1.2027). If only this stage names `T`, `T` is `f64` if a floating-point literal is among them, otherwise `i64` if a number does not fit into `i32`, otherwise `i32`.

If two arguments on the same stage name different types, this is an error, even if one could be converted into the other: `f<T>(T a, T b)` with an `i8` and an `i64`. An argument without a type of its own (`null`, `[]`, `(n, null)`) names none; for a tuple type the elements of `(n, null)` still count one by one, wherever the literal stands, also in an array literal and as the result of a lambda: with `f<T>((T, T[]?)[] x)` and `i64 l`, `f([(l, null)])` has `T = i64` (F-112, added on 1.1.2027). A narrowed variable counts with its narrow type (wording made precise on 1.1.2027). Once `T` is determined, the other arguments are passed as in every call: number literals adapt (R-4.7), other values are converted (R-4.6). With `g<T>(T a, T[] b)`, `i8 n` and `i64[] v`, `T` is therefore `i64` in `g(n, v)`, but `i8` in `g(n, [1])`, and `g(n, [300])` is an error. In `f(1, 2147483648)`, `T` is the type `i64`, in `f(1, 2.5)` the type `f64`.

## 13. void

**R-4.45 (void).** `void` is allowed only as the return type of a method and as the last type argument of `Func`. There are no values and no variables of type `void`. Inference does not introduce it anywhere else either: `(print("x"), 1)`, `[print("x")]`, and `map((string s) => print(s))` in a chain are errors.

## 14. Initialization and type inference

**R-4.46 (Definite initialization).** A local variable must be assigned on every path before it is read. There are no default values; `i32 x; print(x);` is an error. `x++` and `x--` read the variable before they write it; before the first assignment they are an error like `x += 1`.

**R-4.47 (Fields).** A nullable field without an initializer is `null`. Every other field without an initializer must be set in the constructor before `this` is used in any other way and before the base constructor runs (V-10 from Chapter 5, R-7.6).

**R-4.48 (var).** `var x = e;` gives `x` the type of `e`, including the ownership form: `var f = new Foo();` is `own Foo`, `var s = t;` with `t : shared Foo` is `shared Foo`. A literal without further context gets the default type from R-4.7, an array literal the one from R-4.32. `var` requires an initializer.

## 15. Conformance tests

The test programs are in `conformance/ch04_types/`. `cres-grammar/tools/run_tests.py` checks the syntax, `crescc test` and, as a cross-check, `cresc test` check the semantics.

| Rules | Accepted | Rejected |
|---|---|---|
| R-4.3 bool | `a01_primitive.cres` | `n01_int_as_condition.cres`, `n02_cast_to_bool.cres` |
| R-4.4, R-4.5 char, byte | `a01_primitive.cres` | `n03_byte_arithmetic.cres`, `n04_char_arithmetic.cres` |
| R-4.2, R-4.8, R-4.23 `own` before copyable types, in `cast` and after `as` (24.12.2026) | runtime `l68_own_where_a_value_is_owned.cres` | `n126_own_after_as.cres`, `n127_own_in_cast.cres` |
| R-4.6, R-4.7 Conversion, literals | `a02_conversions.cres`; runtime `l56_borrow_of_wider_type.cres` | `n05_i64_to_f64.cres`, `n06_literal_out_of_range.cres` |
| R-4.7 integer literals without context and above `i64` (24.12.2026) | runtime `l64_long_integer_literals.cres` | `n114_literal_without_context_above_i64.cres` to `n117_long_literal_in_integer_context.cres` |
| R-4.7 sign of the exponent (30.12.2026) | runtime `l78_exponent_sign_optional.cres` | – |
| R-4.7 floating point literal next to an integer (24.12.2026) | – | `n130_float_literal_beside_integer.cres` |
| R-4.12, R-4.17 common type, comparison with NaN | `a02_conversions.cres`; runtime `l55_nan_compared_with_other_types.cres` | `n07_no_common_type.cres` |
| R-4.12, R-4.13 `i32` and `ui32` with `f32` (24.12.2026) | runtime `l53_int_with_f32_uses_f64.cres` | – |
| R-4.13, R-4.14 Arithmetic | runtime `l61_product_overflow_names_number.cres` | `n08_unsigned_negation.cres` |
| R-4.12, R-4.13, R-4.14 Arithmetic up to the limits of every integer type (29.12.2026) | runtime `l75_integer_operations_at_limits.cres`; Chapter 12, runtime `l52_operations_beyond_every_limit.cres` | – |
| R-4.4, R-4.5, R-4.8, R-4.9, R-4.10 `cast` up to the limits of every type (29.12.2026) | runtime `l76_cast_at_limits.cres`; Chapter 12, runtime `l53_cast_beyond_every_limit.cres` | – |
| R-4.16 `<<` and `>>` at the limits of every integer type (29.12.2026) | runtime `l77_shifts_at_limits.cres`; Chapter 12, runtime `l71_shift_width_outside_every_type.cres` | – |
| R-4.19, R-4.20 string | `a03_string.cres` | `n09_assign_to_string_index.cres`, `n10_string_plus_number.cres` |
| R-4.23, R-4.24 as, equality | `a04_classes.cres`; runtime `l51_downcast_type_arguments.cres`, `l52_equality_with_other_type.cres`; Chapter 5: `a10_downcast_borrows.cres`, runtime `l56_shared_downcast_locked.cres`, `l57_downcast_keeps_owner.cres` | `n11_as_unrelated_type.cres`, `n12_equality_without_equatable.cres`, `n73_as_shared_target_from_owner.cres` to `n75_as_weak_target.cres`; Chapter 5: `n111_shared_downcast_to_variable.cres`, `n116_downcast_to_variable.cres` to `n125_downcast_element_in_vector.cres`, of a choice `n450_downcast_of_choice_with_own_side.cres` to `n462_downcast_of_choice_with_own_side_before_fallback.cres` |
| R-4.25 – R-4.28 Enums | `a05_enums.cres` | `n13_duplicate_enum_value.cres`, `n14_compare_data_carrying_enum.cres`, `n110_duplicate_enum_data_name.cres` |
| R-4.29 `mut` before the data of a variant (24.12.2026) | – | `n129_mut_payload.cres` |
| R-4.31 Arrays | `a06_arrays_tuples.cres` | `n15_array_covariance.cres`, `n28_slice_ownership.cres` |
| R-4.30 length of a fixed array (24.12.2026) | `a12_largest_array_length.cres` | `n120_array_length_out_of_range.cres`, `n121_array_length_beyond_64_bits.cres` |
| R-4.32 Element type of a literal without a context | runtime `l62_array_literal_element_type.cres`; Chapter 5: runtime `l261_choice_as_first_element_of_literal.cres` | `n101_null_before_nullable_element.cres`, `n112_array_literal_first_element_derived_class.cres`, `n113_array_literal_first_element_integer.cres` |
| R-4.52 shared before copyable types | runtime `l32_shared_basic_values.cres`, `l43_shared_copyable_pair.cres`, `l47_noop_shared_places.cres`, `l48_generic_shared_mut_method.cres`, `l71_nullable_place_with_shared_copyable.cres` | `n89_noop_shared_const_element.cres`, `n90_noop_shared_const_element_ref_mut.cres`, `n91_noop_shared_parameter_element.cres`, `n92_noop_shared_loop_variable_element.cres`, `n93_noop_shared_case_binding_returned.cres`, `n94_noop_shared_captured_element.cres`, `n95_noop_shared_result_element_target.cres`, `n96_noop_shared_result_element_mut_argument.cres`, `n97_generic_shared_tuple_element_target.cres`, `n98_generic_shared_tuple_borrow_blocks_sibling.cres` |
| R-4.53 Shared values | runtime `l34_shared_tuple_two_holders.cres`, `l35_shared_tuple_weak.cres`, `l36_shared_tuple_loop_borrow_error.cres`, `l37_shared_tuple_ref_borrow_error.cres`, `l38_shared_tuple_ref_mut_borrow_error.cres`, `l39_shared_enum_with_data.cres`, `l40_shared_tuple_compare_hash_copy.cres`, `l41_shared_weak_type_parameter.cres`, `l42_shared_values_at_places.cres`, `l44_shared_tuple_result_target.cres`, `l45_shared_tuple_loop_and_call_result.cres`, `l46_shared_tuple_result_range_target.cres`, `l66_shared_tuple_locked_while_comparing.cres`; chapter 10: runtime `l08_shared_function_value.cres`; chapter 7: runtime `l26_class_type_arguments_static.cres`, `l72_chosen_shared_tuple_locked_during_call.cres`, `l73_copy_of_shared_tuple_and_enum.cres` | `n87_shared_tuple_unpack.cres` |
| R-4.41 weak before copyable types (F-23) | `a10_weak_type_parameter.cres`, `a11_weak_before_enum.cres`, `a14_weak_enum_declared_later.cres`; runtime `l41_shared_weak_type_parameter.cres`, `l49_generic_weak_mixed_tuple.cres` | `n85_weak_before_copyable_type.cres`, `n86_weak_before_copyable_tuple.cres`, `n88_weak_before_plain_enum.cres`, `n111_weak_before_enum.cres` |
| R-4.41 Comparison only after `lock()` (24.12.2026) | runtime `l65_compare_after_lock.cres` | `n118_compare_weak_references.cres` |
| R-4.41 Choice with an own side (29.12.2026) | Chapter 5: runtime `l262_weak_from_choice_of_shared_sides.cres` | Chapter 5: `n472_weak_from_choice_with_own_side.cres` to `n485_weak_from_coalesce_with_nullable_own_side.cres` |
| R-4.42 enums under constraints (30.12.2026) | – | `n141_plain_enum_under_comparable.cres`, `n142_enum_with_data_under_equatable.cres` |
| R-4.42 `shared X` and `weak X` under constraints (24.12.2026) | Chapter 13: runtime `l275_shared_elements_under_constraints.cres`, `l276_shared_tuple_as_key.cres` | `n119_compare_tuple_with_weak_part.cres`; Chapter 7: `n166_shared_argument_own_mixin.cres`, `n167_weak_type_parameter_under_constraint.cres`; Chapter 13: `n173_contains_of_weak_elements.cres` |
| R-4.51 Slices only as parameters and locals | Chapter 5: `a08_slice_positions.cres`; runtime `l12_slice_parameters_and_locals.cres` | `n131_slice_result_of_second_lambda.cres`; Chapter 5: `n69_slice_in_tuple.cres`, `n70_slice_in_inferred_tuple.cres`, `n71_slice_from_tuple_literal.cres`, `n72_vector_of_slices.cres`, `n73_slice_in_vector_literal.cres`, `n74_array_of_slices.cres`, `n75_slice_field.cres`, `n76_slice_in_enum_variant.cres`, `n77_slice_return_type.cres`, `n78_ref_slice_return_type.cres`, `n79_slice_type_argument.cres`, `n80_slice_inferred_type_argument.cres`, `n81_func_returning_slice.cres`, `n82_chain_lambda_returning_slice.cres`, `n83_chain_first_slice.cres`, `n84_chain_vector_of_slices.cres`, `n85_shared_slice.cres`, `n86_slice_of_slices.cres`, `n364_slice_in_tuple_type_argument.cres` to `n371_chain_map_not_null_slice.cres` |
| R-4.33, R-4.51 Index and bounds | runtime `l57_slice_index_near_largest_number.cres`, `l58_slice_of_objects_index_near_largest_number.cres`, `l59_borrow_index_error_names_bounds.cres` | – |
| R-4.34, R-4.35 Tuples | `a06_arrays_tuples.cres`, `l14_tuple_rebuilt_with_other_types.cres`, `l30_tuple_literal_shares_element.cres` | `n43_tuple_element_count_differs.cres`, `n45_tuple_value_widened.cres`, `n46_tuple_element_upcast.cres`, `n47_tuple_destructured_into_wider_types.cres` |
| R-4.49 Element access | `l17_tuple_element_access.cres`, `l60_vector_of_long_tuples.cres` | `n49_tuple_element_out_of_range.cres`, `n50_tuple_element_leading_zero.cres`, `n52_tuple_element_moved.cres`, `n53_entry_element_access.cres`, `n55_element_access_on_non_tuple.cres` |
| R-4.49 number after whitespace, exponent, number too large (24.12.2026) | runtime `l67_tuple_element_after_blank.cres` | `n125_tuple_element_with_exponent.cres`, `n128_large_tuple_element_number.cres` |
| R-4.49 Element as a place (M54) | runtime `l25_tuple_element_assigned.cres`, `l26_tuple_element_places.cres`, `l27_tuple_element_of_map_value.cres`, `l28_tuple_element_of_result_bound.cres` | `n57_tuple_element_read_borrow.cres`, `n58_tuple_element_of_const.cres`, `n59_tuple_element_loop_without_mut.cres`, `n60_tuple_element_safe_target.cres`, `n61_tuple_element_of_call.cres`, `n62_tuple_element_before_assignment.cres`, `n63_tuple_element_static_const.cres`, `n64_tuple_element_of_ref_result.cres`, `n65_tuple_literal_element_assigned.cres`, `n66_tuple_literal_element_target.cres`, `n67_tuple_element_of_value_result_mut.cres`, `n68_tuple_element_replace_ref_result.cres`, `n69_tuple_element_borrow_blocks_receiver.cres` |
| R-4.49 deeply nested and wide tuples (24.12.2026) | runtime `l54_deep_and_wide_tuple_places.cres` | – |
| R-4.50 Comparison and hashing | `l18_tuple_equality_order_hash.cres`, `l63_nan_in_tuple.cres` | `n16_tuple_comparison.cres`, `n54_tuple_less_without_comparable.cres`, `n143_tuple_under_mixin_constraint.cres` |
| R-4.40 null | `a07_nullable.cres`; runtime `l50_null_in_literals_with_context.cres` | `n17_var_null.cres`, `n99_null_in_inferred_tuple.cres` to `n101_null_before_nullable_element.cres`, `n106_null_in_type_argument.cres`, `n107_null_in_result_type_argument.cres`; Chapter 10: `n50` to `n52`; Chapter 13: `n122`, `n123`, `n126`, `n127` |
| R-4.39 second question mark (24.12.2026) | `a13_nullable_at_every_level.cres` | `n122_second_question_mark.cres`, `n123_second_question_mark_in_field.cres`, `n124_second_question_mark_in_type_argument.cres` |
| R-4.43 Invariance | runtime `l80_downcast_shared_type_argument.cres` | `n18_generic_covariance.cres`, `n140_shared_number_type_argument.cres` |
| R-4.44 Inference (28.12.2026) | runtime `l74_type_argument_from_numbers.cres`; Chapter 7, runtime `l18_overload_resolution.cres`, `l39_type_argument_from_lambda.cres` | `n132_number_outside_type_named_by_argument.cres`, `n133_array_literals_name_two_types.cres`, `n134_lambda_results_name_two_types.cres`, `n135_lambdas_of_two_types_for_type_parameter.cres`, `n136_type_argument_lent_shared_of_another_class.cres`, `n137_null_alone_names_no_type_argument.cres`, `n138_empty_array_names_no_type_argument.cres`, `n139_vectors_name_two_types.cres` |
| R-4.44 a tuple literal without a type of its own in an array literal and as the result of a lambda (§24ag, 1.1.2027) | runtime `l88_tuple_without_type_inside_literal_and_lambda.cres` | – |
| R-4.44 constraints of a type parameter, numbers in tuple literals beside other elements, values that can be `null` (§24ae, 1.1.2027) | runtime `l86_type_argument_from_constraints_of_type_parameter.cres`, `l87_number_in_tuple_literal_beside_other_elements.cres` | `n149_constraints_name_two_types.cres`, `n150_constraint_without_the_mixin_of_the_parameter.cres`, `n151_nullable_vector_names_type_but_does_not_fit.cres` |
| R-4.44 choices, mixins and tuple literals, R-4.32 array literal for `Slice<T>?`, R-4.41 `weak T?` (§24ad, 1.1.2027) | runtime `l81_type_argument_from_choice_of_numbers.cres`, `l82_type_argument_from_number_at_mixin.cres`, `l83_type_argument_from_tuple_elements.cres`, `l84_array_literal_for_nullable_slice.cres`, `l85_shared_elements_of_tuple_literal_name_types.cres` | `n144_tuple_elements_name_two_types.cres`, `n145_bool_names_no_type_at_comparable.cres`, `n146_vector_and_choice_name_two_types.cres`, `n147_choice_with_null_names_its_type.cres`, `n148_own_nullable_object_for_weak_parameter.cres` |
| R-4.46 Initialization | `a07_nullable.cres` | `n19_read_before_assignment.cres`, `n29_increment_before_assignment.cres` |
| R-4.45 void | – | `n20_void_before_end.cres`, `n102_void_in_inferred_vector.cres` to `n105_void_of_safe_call_in_vector.cres`, `n108_void_in_type_argument.cres`, `n109_void_names_no_type_argument.cres`; Chapter 13: `n124`, `n125` |
