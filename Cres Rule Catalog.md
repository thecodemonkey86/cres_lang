# Cres Rule Catalog

[Deutsch](Cres%20Rule%20Catalog.de.md)

The catalog splits the rules about places, write permissions, assignment targets and the order of evaluation into single **statements**, each with an id `R-x.y/a`, `/b`, … in the order in which the provisions stand in the rule (after `/z` come `/aa`, `/ab`, …). Purpose: a conformance test names in its header not only the rule but the statement it checks (`// Aussage: R-4.49/c`), and the column "Obligations" says which kind of test must at least exist for a statement. This shows which parts of a long rule no test touches.

The chapters stay normative. The catalog lays down nothing that is not in them (V-14.7); if a statement deviates from its chapter, the chapter holds and the statement is to be corrected. Where the chapters are unclear or contradictory, Section 4 says so instead of deciding it here; the decision then stands in the chapter and in the Design Decisions.

Obligations: `accepted` (an accepted test names the statement), `rejected` (a rejected test), `runtime` (a runtime test), `none: <reason>` (no test of its own needed or possible). Several are separated by commas.

The reference model `fr-model/places/model.py` derives the verdicts of the combination tests (`cres-compiler/combos.py`) from these statements and names, for each verdict, the statements it follows from. For transferability (R-16.7 to R-16.10), `fr-model/transfer/model.py` does so (M68), for overloading and inference `fr-model/calls/model.py` (M69).

## 1. Statements

### R-4.22 Subtypes (part about arguments)

| Statement | Content | Obligations |
|---|---|---|
| R-4.22/a | A value of type `C` fits a parameter of type `D` if `C <: D` holds, also over several steps and through an imported mixin. | rejected, runtime |
| R-4.22/b | A value of a primitive type or a `string` fits `Equatable<T>`, `Comparable<T>` and `Hashable` as far as its type satisfies the mixin; an `i32` does not fit `Equatable<i64>`. | rejected, runtime |
| R-4.22/c | A number literal counts with its default type there: `1` does not fit `Equatable<i64>`, `3000000000` does. | rejected, runtime |

### R-4.23 Downcast

| Statement | Content | Obligations |
|---|---|---|
| R-4.23/a | `e as C` checks at run time whether the object that `e` denotes has the type `C` with its type arguments or a subtype of it. | runtime |
| R-4.23/b | `C` is a class or mixin type without `?` and a true subtype of the static type of `e`; otherwise the expression is an error. | accepted, rejected |
| R-4.23/c | If `e` is a place, the result is a borrow of type `C?`; for Chapter 5 it counts as a borrow on `e`. | accepted, rejected |
| R-4.23/d | If `e` has the type `shared D`, the result is `shared C?`; a target that is explicitly `shared`, or `var`, increments the counter. | runtime |
| R-4.23/e | `ref C? c = s as C;` with a `shared` `s` borrows the object and locks it. | runtime |
| R-4.23/f | `C? c = s as C;` with a `shared` `s` is an error, because `shared` never becomes `own` (V-9). | rejected |
| R-4.23/g | If the type does not fit, the result is `null`; `as` never throws. | runtime |
| R-4.23/h | If `e` is not `shared`, the result stands in no position that owns its value: not in a variable `C?`, not with `var`, in an assignment, as an `own` argument, in `return`, as the result of a lambda, as an element of a literal or in a target `shared C?`. | rejected |
| R-4.23/i | R-4.23/h also holds when `e` is not a place (`make() as C`). | rejected |
| R-4.23/j | Allowed are `ref`, a borrowed parameter `C?`, the comparison with `null` and `?.`. | accepted |
| R-4.23/k | No ownership form stands before `C`: `own`, `shared` and `weak` after `as` are errors (`own` decided on 23.12.2026). | rejected |
| R-4.23/l | A choice is `shared` in the sense of R-4.23/d and R-4.23/h only if every side is shared: `shared C? x = (b ? a : s) as C;` with an own `a` and a shared `s` is an error, and so it is with a new object in a side. As an ordinary argument, with `?.` and in the comparison with `null` the downcast is allowed (F-43). | rejected, runtime |

### R-4.41 weak (part about copyable types)

| Statement | Content | Obligations |
|---|---|---|
| R-4.41/a | `weak` before a written-out copyable type is an error: before a basic type, before a tuple of copyable parts (also with a `shared` part) and before an enum without data (F-23). | rejected |
| R-4.41/b | If the type names a type parameter, `weak` is not an error; before a tuple with a part that is not copyable, a function type and an enum with data it is allowed. | accepted |
| R-4.41/c | Through `weak T` the reference holds a copy if the type is copyable after inserting all type arguments, and `lock()` always yields it. | runtime |
| R-4.41/d | `weak X` on a shared value refers to it: `lock()` yields it as long as a holder lives, `null` afterwards. | runtime |
| R-4.41/e | A comparison with `==` or an ordering operator requires `lock()` first; a nullable `weak` reference can be compared with `null` (24.12.2026). | rejected, runtime |
| R-4.41/f | Every side of a choice at a `weak` target is `shared`, `weak` or `null`: `weak C? w = b ? a : s;` with an own `a` and a shared `s` is an error, and so it is with a new object in a side, with `??` and at every other target that keeps a value (F-45). | rejected, runtime |
| R-4.41/g | A `weak` value arises only from `shared` or `weak`, also at a parameter: an own object, a new one and a new function value (`own () => 1`) are an error there. | rejected |

### R-4.44 Inference

| Statement | Content | Obligations |
|---|---|---|
| R-4.44/a | The type arguments of a generic method come only from the arguments, never from the target of the result. | rejected |
| R-4.44/b | The order of the arguments changes neither the verdict nor `T`. | runtime |
| R-4.44/c | Stage 1: where `T` stands below another type in the parameter type (`T[]`, `Box<T>`, `(T, i32)`, `Func<T>`), an argument with a type of its own names the type that stands there; so do the parameter types of a lambda. `T?` and `shared T` do not count here. | runtime |
| R-4.44/d | Stage 2: at such places an array or tuple literal names the type from its type without a context, and a lambda its return type, if there is more than number literals for `T` in it. A lambda with a block body always counts here. | runtime |
| R-4.44/e | Stage 3: an argument for `T`, `T?` or `shared T` that is no number literal names its type, an array or tuple literal its type as a whole. | runtime |
| R-4.44/f | If no other argument names a type on stage 3, the function type of a lambda does. | runtime |
| R-4.44/g | Stage 4: the number literals determine `T` together, also those in literals, as the result of an expression body and in a choice that only number literals can come from: `f64` with a floating-point literal, otherwise `i64` if a number does not fit `i32`, otherwise `i32`. | runtime |
| R-4.44/h | The first stage on which an argument names `T` determines it; later ones no longer count. | runtime |
| R-4.44/i | If two arguments on the same stage name different types, that is an error. | rejected |
| R-4.44/j | Once `T` is determined, the other arguments are passed as in every call: number literals adapt, values are converted, and what does not fit is an error. | rejected, runtime |
| R-4.44/k | An argument without a type of its own (`null`, `[]`, `(n, null)`) names no type. If no argument names one, that is an error. | rejected, runtime |
| R-4.44/l | For `Equatable<T>` and `Comparable<T>`, a value of a primitive type or a `string` also names its type on stage 1 if it fits the mixin, and a number literal or a choice of number literals the type that it has without a context. | rejected, runtime |
| R-4.44/m | Of a tuple literal for a tuple type each element counts on its own, also in an array literal and as the result of a lambda, number literals on stage 4, others on stage 2. If two elements name different types, that is an error. | rejected, runtime |
| R-4.44/n | A value whose type is a type parameter names for a mixin on stage 1 what the mixins of its constraints say there, also from a `where` clause. If they say different things, it names nothing. | rejected, runtime |

### R-4.49 Element access

| Statement | Content | Obligations |
|---|---|---|
| R-4.49/a | `t.i` with an integer `i` without suffix, without a leading zero and without `_`, `0 ≤ i < n`, is element `i` of a tuple `t` of type `(T₁, …, Tₙ)` and has type `Tᵢ₊₁`. | accepted, rejected |
| R-4.49/b | The element is a place like a field `x.f` (Chapter 5, M54). | accepted |
| R-4.49/c | Read, the element is a copy for primitive types and `string`. | runtime |
| R-4.49/d | Read, the element is otherwise a borrow with the same loan as `t`. | accepted, rejected |
| R-4.49/e | The write permission of the element follows that of `t` (R-8.19). | accepted, rejected |
| R-4.49/f | `t` is writable if it is an own local variable, a `mut` parameter, a `ref mut` binding, a loop variable with `mut`, a field through a mutable `this` or object, an element `v[k]` of a mutable vector, or again an element `u.j` of a writable tuple. | runtime |
| R-4.49/g | If `t` is writable, `t.i = e;`, `t.i += e;`, `t.i++`, `f(mut t.i)` and `ref mut T r = mut t.i;` are allowed. | runtime |
| R-4.49/h | Through an object in the tuple, `t.i.f = e;` and a call of a `mut` method `t.i.m()` are then allowed as well. | runtime |
| R-4.49/i | Otherwise these forms are errors with the rule that takes the write permission, as for a field. | rejected |
| R-4.49/j | A `const` variable and a static constant are immutable with their elements (R-8.18); if the variable itself holds a shared value, R-8.18/g applies. | rejected |
| R-4.49/k | The fields of an object in an element of a `const` variable are not writable either, no more than those of an object in the variable itself (`const` applies deeply, F-1), even if the element is a `shared` reference; if the variable itself holds a shared value, R-8.18/g applies. | rejected |
| R-4.49/l | An assignment to an element with ownership releases the old value. | runtime |
| R-4.49/m | Nothing is moved out of `t.i`, not even out of an owned tuple. | rejected |
| R-4.49/n | For that there is decomposition (R-4.36) and, as for fields, `replace(mut t.i, new)` and for a nullable element `take(mut t.i)` (V-3). | runtime |
| R-4.49/o | A borrow of `t.i` is a loan on the path `t.i`: it locks `t` and `t.i`, not `t.j`. | accepted, rejected |
| R-4.49/p | A copy of a copyable tuple is independent (R-5.26): after `b = a; b.0 = 9;`, `a.0` is unchanged. | runtime |
| R-4.49/q | `t?.i` is not an assignment target. | rejected |
| R-4.49/r | A call stays no assignment target, but a tuple element under it is one, like a field: `m.at(k).0 = e;`, `+=` and `++` write into the element when the result is `ref mut T` (F-9). | runtime |
| R-4.49/s | The way is `ref mut (i64, i64) p = mut m.at(k); p.0 = e;`. | runtime |
| R-4.49/t | An element of a result `ref T` or `ref mut T` may be bound like the result itself. | accepted, runtime |
| R-4.49/u | An element of a result `ref mut T` may be passed as a `mut` argument (`inc(mut m.at(k).0)`). | runtime |
| R-4.49/v | The loan of such a binding or argument is the one on the receiver (R-5.24). | rejected |
| R-4.49/w | An element of a tuple literal or of a call that returns a value is no target and no `mut` argument (R-8.19), unless the value is shared (R-4.53/f). | rejected |
| R-4.49/x | A variable of tuple type is assigned only once it is assigned as a whole (R-4.46). | rejected |
| R-4.49/y | Like a field, an element is not narrowed (R-6.4). | rejected |
| R-4.49/z | `t?.i` on a `(T₁, …, Tₙ)?` yields `Tᵢ₊₁?`. | accepted |
| R-4.49/aa | An index out of range is a compile-time error. | rejected |
| R-4.49/ab | There is no computed index. | rejected |
| R-4.49/ac | A sequence of digits after `.` or `?.` is an integer, also after whitespace or a comment: `t.0.1` and `t. 0.1` are element 1 of element 0. | accepted |
| R-4.49/ad | Types other than tuples have no element access, `Entry` included. | rejected |
| R-4.49/ae | After `.` and `?.` an exponent is an error: `t.0.1e5` (24.12.2026). | rejected |
| R-4.49/af | `t.i(…)` calls a function value in the element as in a field (R-10.17; 24.12.2026). | runtime |

Decision: Design Decisions §24e (tuples as places, M54), made precise on 15 and 16.12.2026; R-4.49/k and /r changed on 17.12.2026 (§24f).

### R-4.51 Slices only as parameters and local variables

| Statement | Content | Obligations |
|---|---|---|
| R-4.51/a | A slice is a borrow and does not become part of another value. | none: principle; checked through R-4.51/b to /e |
| R-4.51/b | `Slice<T>` and `Slice<T>?` are types of parameters (also of a lambda and in `Func<Slice<T>, R>`) and of local variables. | accepted |
| R-4.51/c | In every other position they are an error: as an element of a vector, a fixed array, a tuple or a slice, as a field, as data of an enum variant, as a type argument, with `shared` or `weak`, and as a return type, `ref Slice<T>` included. | rejected |
| R-4.51/d | The same holds when the type is inferred, no matter how deep the slice stands in it: `var t = (v[0..1], 1);`, `var q = [v[0..1]];`, `f(v[0..1])` and `f((v[0..1], 1))` with `f<T>(T x)` and a lambda that yields a slice or a tuple with a slice. | rejected |
| R-4.51/e | The pieces of `chunked` and `windowed` are slices while the chain runs; they are no result of the chain, also not through `first()`, `minBy`, `toVector()` or `groupBy`, nor in a tuple that `map` yields. | rejected |
| R-4.51/f | A local variable of type `Slice<T>` or `Slice<T>?` is the reading borrow `borrow s = &ro v`, also with `var`, with `const`, as a range of another slice and as a parameter `own Slice<T>`. | accepted |
| R-4.51/g | Nothing is writable through a local slice: no element and no field below it as a target, no `mut` method, no `mut` argument (not even the slice or a range of it), no `replace` or `take`, no `ref mut` and no `for (mut …)`, also for `shared` elements. | rejected |
| R-4.51/h | A local slice is set only in its declaration; a later assignment is an error, also the first one after `Slice<T> s;`. | rejected |
| R-4.51/i | Writing goes through the source once the block of the slice has ended, directly through a range (`v[0..2][0] = e;`) or through a parameter `mut Slice<T>`; there is no writable local slice. | runtime |
| R-4.51/j | A nullable local slice also borrows its source until the end of the block. | rejected |
| R-4.51/k | The source of a bound range lives until the end of the block, like that of a `ref` variable; it starts at a variable, at `this`, at a static constant or at a result `ref T` that can be bound. | accepted |
| R-4.51/l | A range of a temporary value as a local slice is an error; as an argument or as the source of a loop it stays allowed; a whole vector converted for `s` belongs to `s`. | accepted, rejected |
| R-4.51/m | For `(b ? v : w)[a..b]` and `(v ?? w)[a..b]` both possible sources are borrowed, also for the duration of a call. | rejected |
| R-4.51/n | An `own` lambda does not capture a local slice (R-10.9). | rejected |

R-4.51/f to /n stand in Chapter 5, Section "Local slices". Decision: §24e (15.12.2026).

### R-4.52 and R-4.53 Shared values

| Statement | Content | Obligations |
|---|---|---|
| R-4.52/a | Before a copyable type `shared` changes nothing: assignment, passing, field and element copy the value, also for `T?` and tuples of copyable parts (F-22). | runtime |
| R-4.52/b | `same` of two such values is `false`. | runtime |
| R-4.52/c | This holds for the write permission of a place too: below a `const` variable, an ordinary parameter, a loop variable without `mut`, a variable captured by an `own` lambda and a value result an element is not writable, even if the type is `shared` before a copyable tuple; a `case` binding is a value of its own, as without `shared` (R-8.24/i). | rejected |
| R-4.52/d | Likewise for the loans: a borrow of `t.i` does not lock `t.j`; where the element is a place without `shared`, the assignment writes to it. | runtime |
| R-4.52/e | If the type names a type parameter, generic code may do with a place only what is allowed with and without a shared value: writing to an element requires the write permission without `shared`, a borrow of one element locks all of them. | rejected |
| R-4.52/f | A `mut` method on a value of type `shared T` is allowed in generic code, also through a parameter, a `const` variable and a loop variable; every holder sees the change. | runtime |
| R-4.53/a | An owned tuple with a part that is not copyable, a function value and an enum with data become a shared value at a target of type `shared X`; all holders see the same value, and `same` is `true`. | runtime |
| R-4.53/b | An assignment to an element `t.i` is visible through every holder. | runtime |
| R-4.53/c | The value is released when the last holder goes, its parts exactly once. | runtime |
| R-4.53/d | `ref` to an element, a loop over an element, and a loop over shared values with a variable of the type below lock the shared value for reading; writing during that time ends with `BorrowError`. | runtime |
| R-4.53/e | `ref mut` to an element locks it for writing; an access during that time ends with `BorrowError`. | runtime |
| R-4.53/f | A shared value as the result of a call or as an element of a vector carries a place: the assignment to its element writes for all holders. | runtime |
| R-4.53/g | A shared function value is called through every holder; a lambda expression for a parameter `shared Func<…>` becomes a shared function value. | runtime |
| R-4.53/h | A shared enum is read in `switch` without moving it. | runtime |
| R-4.53/i | A shared tuple is decomposed in `for ((A a, B b) : v)` without moving it. | runtime |
| R-4.53/j | The parts of a shared tuple that are not copyable cannot be taken out. | rejected |
| R-4.53/k | `==`, `hash` and `compareTo` of a shared tuple compare the elements, also in generic code; identity is asked by `same`. A shared value satisfies the constraints `Equatable`, `Hashable` and `Comparable` if its content does (24.12.2026). | runtime |
| R-4.53/l | `copy(s)` yields an owned value with copied content. | runtime |
| R-4.53/m | In generic code with `shared T` the type argument decides whether a shared value arises, also in a static method of the class and in an `own` lambda. | runtime |

### R-5.3 Move

| Statement | Content | Obligations |
|---|---|---|
| R-5.3/a | Only an available variable with the storage type `own C` or `shared C` is moved. | accepted, rejected |
| R-5.3/b | Moving requires `erlaubt_L(mut, x)`: there is no loan on `x`. | rejected |
| R-5.3/c | `ref C`, `mut C` and `this` have no storage type and are not moved. | rejected |
| R-5.3/d | Nothing is moved out of fields; `replace` and `take` serve instead (V-3). | rejected |
| R-5.3/e | Elements are taken out of a vector only through `mut` methods such as `pop()` and `remove(i)` that return `own T` (Chapter 5, Section 7). | rejected |
| R-5.3/f | Nothing is moved out of a static constant or its parts (R-7.3, R-8.18); `copy` yields a value of its own, `ref` and a parameter without `own` borrow it. | rejected, runtime |

### R-5.7 Replace

| Statement | Content | Obligations |
|---|---|---|
| R-5.7/a | `replace(mut p.f, e)` sets the field to the new value and returns the old one. | runtime |
| R-5.7/b | `replace` requires `schreibbar(p.f)` and `erlaubt_L(mut, p.f)`. | rejected |
| R-5.7/c | After the calls and indices of the place, `e` is checked, then the place itself: `replace(mut x.f, f(x))` is an error if the parameter of `f` is declared with `own` (in the calculus `replace(x.f, f(move x))`). | rejected |
| R-5.7/d | `take(mut x.f)` exists only for nullable fields; it means `replace(mut x.f, null)`. | runtime, rejected |
| R-5.7/e | Since M54 the same holds for tuple elements: `replace(mut t.i, new)` and `take(mut t.i)` (V-3). | runtime |
| R-5.7/f | `replace` and `take` take every place that may be a `mut` argument and whose value may be replaced: a variable, a field, an element, a tuple element, a borrow or a result `ref mut T` of a copyable type (R-5.26); not the object behind a `mut` parameter, a `ref mut` binding, a loop variable with `mut` or a result `ref mut T` (V-3, F-4). | runtime, rejected |
| R-5.7/g | An expression with `?.` is no place for `replace` and `take`, as for a `mut` argument (R-6.16): `take(mut a?.f)` and `replace(mut a?.f, e)` are errors, also under parentheses, an element or behind `as` (M59). | rejected |

### R-5.9 Borrow argument

| Statement | Content | Obligations |
|---|---|---|
| R-5.9/a | A borrow argument `&κ p` requires an object place `p` and `erlaubt_L(κ, p)`. | rejected |
| R-5.9/b | A mutable borrow argument requires `schreibbar(p)`. | rejected |
| R-5.9/c | The loan stays in the loan set until the end of the call. | rejected |
| R-5.9/d | The argument `x` for a parameter `Foo` is `&ro x`, the argument `mut x` for a parameter `mut Foo` is `&mut x` (Chapter 5, Section 7). | accepted |
| R-5.9/e | An argument that is not a place borrows every place from which its value can come: both sides of `b ? x : y` and `x ?? y`, for a path behind `(x as C)` the place `x`. The same holds for receivers and for sources of loops. | rejected, runtime |
| R-5.9/f | An argument of a primitive type or `string`, also nullable, is a copy and borrows nothing. | runtime |
| R-5.9/g | Both arguments of `same` are borrowed, the first one while the second is evaluated. | rejected, runtime |
| R-5.9/h | `replace` and `take` require `mut` at their first argument; at every other argument of a built-in function `mut` is an error. | rejected |
| R-5.9/i | The place of a `mut` argument of a copyable type has exactly the type of the parameter, also in `?` and in the form of ownership; for another type, the type at the place may be narrower (subclass, without `?`, `shared P` for `mut P`). | rejected, accepted |
| R-5.9/j | `mut shared P` borrows the place of the reference and does not lock the object; `mut P` borrows the object behind it and locks it (V-1). | runtime |
| R-5.9/k | A narrowed variable fits `mut` with its narrow and with its declared type; with the declared one its narrowing ends (R-6.11). | runtime, rejected |

### R-5.10 Call

| Statement | Content | Obligations |
|---|---|---|
| R-5.10/a | Receiver and arguments are checked from left to right; each borrow stays in the loan set until the end of the call. | rejected |
| R-5.10/b | A call of a `mut` method requires `erlaubt_L(mut, p)` and `schreibbar(p)` for the receiver `p`. | rejected |
| R-5.10/c | This excludes `p.m(mut p.f)` for a `mut` method `m`, `f(mut a, a)`, `f(mut a, mut a)` and `f(a, a)` if one of the two parameters is declared with `own` (in the calculus `f(move a, a)` and `f(a, move a)`); `swap(mut p.left, mut p.right)` is allowed. | accepted, rejected |
| R-5.10/d | Only a method with a storage type returns its result as a value; a borrow result is used only through R-5.24 (remark after R-5.24). | accepted |
| R-5.10/e | A comparison of objects (`==`, `!=`, ordering) borrows the left operand like a receiver and the right one like an argument, also in a tuple that is not copyable. | rejected, runtime |
| R-5.10/f | A copyable left operand is fixed as soon as it has been evaluated: the value it had then is compared. | runtime |
| R-5.10/g | A function value is borrowed like a receiver during its call, already while the arguments are evaluated (R-10.17). | rejected, runtime |

### R-5.12 Assignment to a variable

| Statement | Content | Obligations |
|---|---|---|
| R-5.12/a | `x = e;` requires that `x` has a storage type and `e` that type; a borrow variable (`ref C`, `mut C`) is not reassigned, and the object behind it is not replaced. | rejected |
| R-5.12/b | The assignment requires `erlaubt_L(mut, x)`. | rejected |
| R-5.12/c | A moved variable may be assigned and is available again afterwards; `x = f(x)` with an `own` parameter is allowed (in the calculus `x = f(move x)`). | accepted |

### R-5.13 Assignment to a field

| Statement | Content | Obligations |
|---|---|---|
| R-5.13/a | `p.f = e;` means `replace(p.f, e)` and releases the old value; it thus requires `schreibbar(p.f)` and `erlaubt_L(mut, p.f)`. | runtime, rejected |
| R-5.13/b | `schreibbar(p)` holds if the root of `p` does not have the type `ref C` (Chapter 5, Section 3.2). | rejected |
| R-5.13/c | A reading borrow protects everything reachable through `own` edges. A path through a `shared` field is read-only below it too; the object behind it stays mutable through other holders and through a copy of the reference (V-8, F-10). | rejected |

### R-5.17 Borrow with block

| Statement | Content | Obligations |
|---|---|---|
| R-5.17/a | `borrow x = &κ p { … }` requires an object place `p` and `erlaubt_L(κ, p)`. | rejected |
| R-5.17/b | A mutable borrow requires `schreibbar(p)`. | rejected |
| R-5.17/c | During the block every access to `p` that contradicts the loan is forbidden: with `&mut` every access, with `&ro` every write and every move, also through prefixes of `p`. | rejected |
| R-5.17/d | `ref Foo f = p;` is `borrow f = &ro p`, `ref mut Foo g = mut p;` is `borrow g = &mut p`, each until the end of the block (Chapter 5, Section 7). | accepted |
| R-5.17/e | The initializer of a `ref` binding is a place (variable, field, static constant or index access); a `ref` declaration exists only for local variables. | rejected |
| R-5.17/f | A named borrow is valid until the end of the block, not until its last use (Chapter 5, Section 8). | rejected |
| R-5.17/g | If a path goes through `shared` fields, elements or results, the compiler holds the last `shared` reference in a variable of its own; the object behind it is locked with the same mode and for the same time as under a `shared` variable and stays alive for as long. | runtime |
| R-5.17/h | Whoever writes to a place behind a `shared` reference (assignment, also as a tuple target, `++`, `replace`, `take`, a built-in method that changes a vector) requires a free object; reading a value without a borrow does not check the lock. | runtime |
| R-5.17/i | `ref` without `mut` may bind a path with `?.` (`ref Item? x = b?.item;`); the variable is then a borrow or `null`, as after `as` (F-11). | accepted |
| R-5.17/j | A static constant and its elements are places for a reading binding (`ref i64 b = K::SC;`, F-8), also an element with an index (`ref i64 b = K::SIZES[0];`, M59). | runtime |
| R-5.17/k | A reading binding through `?.` or `as` borrows the place where the path starts until the end of the block: below a result `ref T` the receiver (R-5.24/k), otherwise the place below the `as` (R-4.23/c). If the path starts at a temporary value, the binding is an error (R-5.24/m), unless a value of type `shared T` lies on the path (R-5.17/g; for a choice R-5.17/q); the same holds without `?.` and `as` (F-16). | accepted, rejected, runtime |
| R-5.17/l | The operands of a comparison of objects, the source of `copy`, a called function value and the argument of a built-in method that calls code of the program also lock the `shared` object in which they lie for reading until the operation ends, also through an exception. | runtime |
| R-5.17/m | Indices and bounds run before the place is determined; the `shared` object before them is free meanwhile, also that of a further path in an index or in bounds. Locked is then the object from which the value comes. Only a start that is already fixed (a result `ref T` or `ref mut T`, a choice) stays locked for reading meanwhile (F-30). | runtime |
| R-5.17/n | An argument, a receiver and the source of a loop lock their `shared` object as soon as their value is known, arguments thus from left to right. Writing and reading in their index and their bounds check the locks as in any other expression. | runtime |
| R-5.17/o | The place of `ref mut T x = mut p;` with a copyable `T` has exactly the type `T` (R-5.9/i). | rejected |
| R-5.17/p | A choice (`b ? x : y`, `x ?? y`) locks at run time only the source from which its value comes; the other branch holds and locks nothing. At compile time both sides are borrowed (F-28). | rejected, runtime |
| R-5.17/q | A choice is a value of type `shared T` in the sense of R-5.17/k and R-5.24/m only if every branch is shared or `null`. Otherwise binding a place below it is an error (`ref string[] r = (c ? a : s).items;` with an own `a` and a shared `s`), because no reference holds the object of `a`, unless a shared value lies on the path below the choice (`(c ? a : s).k.items` with a `shared` field `k`; F-35). | rejected, runtime |
| R-5.17/r | A built-in method of a vector, array, range or primitive type or of `string` that calls no code of the program (`string::join`, `string::fromUtf8`, `addAll`) does not lock a whole vector as an argument. If a range stands in the path of the argument, it locks its `shared` object for reading there too until the method ends (F-46). | runtime |

R-5.17/e stands in Chapter 8 (R-8.16; Design Decisions §17, "Named local borrows"); R-5.17/g, /h, /l and /m in Chapter 5, Section "Locks for paths through `shared` references" (§24e, 16.12.2026; /l and /m §24m, 23.12.2026), R-5.17/n in Section "Locks for ranges" (§24m, 23.12.2026); R-5.17/m changed and R-5.17/p added on 24.12.2026 (§24n); R-5.17/q added on 28.12.2026 (§24r), R-5.17/r on 29.12.2026 (§24w).

### R-5.23 Borrow method

| Statement | Content | Obligations |
|---|---|---|
| R-5.23/a | A borrow method returns a borrow that starts from `this`, such as a place `q` with the root `this`. | accepted, rejected |
| R-5.23/b | The class of `q` is a subtype of the class of the result. | rejected |
| R-5.23/c | A mutable borrow as the result (`ref mut T`) requires a `mut` method. | rejected |
| R-5.23/d | `return mut q;` stands only in a method with the result `ref mut T`; otherwise it is an error (M54). | rejected |
| R-5.23/e | A borrow of a parameter is not returned. | rejected |
| R-5.23/f | A variable that holds such a borrow may be returned, and so may a place below it: `ref` variable, loop variable, part of a decomposition, data of a variant in a `case`, element of a local slice, element of a chain before the first `map` (V-13.6). | runtime, rejected |
| R-5.23/g | Likewise a result `ref T` whose receiver starts from `this`, and a place below it (V-13.6). | runtime, rejected |
| R-5.23/h | A choice `b ? x : y` or `x ?? y` starts from `this` if both sides do; `null` is allowed with a result `ref T?`, except in a static method. | runtime, rejected |
| R-5.23/i | Behind a `shared` reference no borrow starts from `this` any more, not even the reference itself (V-2). | rejected |
| R-5.23/j | `return mut e;` requires of `e` what a `mut` argument requires: no choice, no `null`, no read-only binding. A mutable variable of a copyable type returns its place, not a copy, and the place has exactly the type of the result (R-5.9/i). | runtime, rejected |
| R-5.23/k | A `case` binding that the branch sets is a value of its own of the branch and no longer starts from `this`; changing the object behind a `shared` reference of the binding, also with `for (mut …)`, does not set it; for `return mut` a `case` binding is never a place (R-8.24). | runtime, rejected |

R-5.23/a and /f to /k stand in Chapter 5, Section 4.4 ("Where a returned borrow comes from", §24m, 23.12.2026), R-5.9/i to /k and R-5.17/o in the section "The type at the place" (24.12.2026).

### R-5.24 Borrow call and write permission of a result

| Statement | Content | Obligations |
|---|---|---|
| R-5.24/a | `ref T x = p.m(…);` binds the result; the loan applies to the receiver `p` in the mode of the method until the end of the block. | accepted, rejected |
| R-5.24/b | Unbound, the loan on the receiver lasts until the end of the statement (V-4). | rejected |
| R-5.24/c | A borrow result is no value with a storage type and is not moved. | rejected |
| R-5.24/d | Under a result `ref T` nothing is writable: no `mut` method (R-5.10), no field and no element as a target (R-5.13), no `mut` argument (R-5.9), no `replace` or `take` (R-5.7), no `ref mut` and no `for (mut …)` (R-5.17). | rejected |
| R-5.24/e | R-5.24/d also holds through fields, elements, `?.`, `(…)`, `as` and for each branch of `b ? x : y` and `x ?? y`. | rejected |
| R-5.24/f | A `shared` reference on the path starts a place of its own, as for variables (V-2), also if the result `ref T` itself is the reference (`T` stands for `shared C`); its slot stays read-only (F-33). | accepted |
| R-5.24/g | Under a result `ref mut T` and under a result of type `shared T` everything is writable that would be writable under a variable of that kind. | runtime |
| R-5.24/h | The call itself is no assignment target (R-8.19); a tuple element under it is one, like a field (F-9). | rejected, runtime |
| R-5.24/i | `ref` binds a result `ref T` or `ref mut T`, `ref mut` only a result `ref mut T` (F-6) or the object behind a result `ref T` whose `T` stands for `shared C` (F-33), each also every place below it made of fields, elements and tuple elements, also behind a further such result. | accepted, runtime |
| R-5.24/j | This is the same as binding the result and then the place below it; a `?.` on the path makes it no place for `ref mut`. | rejected |
| R-5.24/k | The loan of such a binding applies to the receiver until the end of the block; if the receiver is a `shared` object, its lock is held for as long, from the binding on. | runtime, rejected |
| R-5.24/l | If the borrow starts from a temporary value (`ref B x = k.other().get();`), binding it is an error: the temporary value is released at the end of the statement (V-7). | rejected |
| R-5.24/m | Likewise binding a place below a temporary value is an error (`ref i64 w = Box::make().ns[0];`), except a reading binding with a value of type `shared T` on its path, such as a result of type `shared T` (`ref i64 w = s.both().id;`; for a choice R-5.17/q): it holds the last reference until the end of the block (R-5.17/g, F-16). `ref mut` does not bind there. | rejected, runtime |
| R-5.24/n | If there is a `shared` reference on the path below the result, the binding also locks the object behind it until the end of the block and keeps it alive. | runtime |
| R-5.24/o | A range as a `mut` argument (`f(mut v[0..2])`) borrows `v` mutably while the call runs and requires a writable `v`. | rejected |
| R-5.24/p | The arguments of a lambda that is called directly follow the same rules as those of a method (R-10.17). | rejected |
| R-5.24/q | A result `ref mut T` of a copyable type is the place, not a copy; it can be bound, passed as a `mut` argument, replaced with `replace` and `take` or be the element of `for (mut …)` over `MutIterable`. | runtime |
| R-5.24/r | The place lives as long as the loan on the receiver; during that time the receiver can neither grow nor shrink. | rejected |
| R-5.24/s | A result `ref T` with a primitive type or `string` stays a copy. | runtime |
| R-5.24/t | Directly through a result `ref T` and through a `ref` variable, the object behind a `shared` field stays read-only too (`s.peek().leaf.bump();`); a copy of the reference is writable (F-10). | rejected |

R-5.24/d to /p stand in Chapter 5, Section "Write permission of a result" (15 and 16.12.2026, §24e), R-5.24/q to /s in Section "Primitive borrows" (§24c).

### R-6.16 Safe access `?.` (part about elements and ranges)

| Statement | Content | Obligations |
|---|---|---|
| R-6.16/a | An element and a range behind `?.` belong to the rest of the chain: `p?.v[i]` has type `T?`, `p?.v[a..b]` has type `Slice<T>?`, and the chain continues behind them (`p?.items[0].n`). The `?.` covers only `p`: a nullable container and a nullable element need a `?.` of their own (F-34). | accepted, rejected, runtime |
| R-6.16/b | For `null`, neither the index nor a bound nor anything behind them runs. Parentheses end the chain: `(p?.v)[i]` is an error. | rejected, runtime |
| R-6.16/c | The value before `?.` is fixed before an index or a bound behind it runs, and is borrowed for reading until then: if the index changes the variable, that is an error, if it changes the `shared` object, `BorrowError`. | rejected, runtime |

### R-6.17 Type of `?.` (part about moving)

| Statement | Content | Obligations |
|---|---|---|
| R-6.17/a | An `own` field reached through `?.` yields a borrow `ref F?` and is not moved: an owning variable, a result or a branch of `??` with an owning destination is an error (`Item? y = b?.item;`), also behind `as` and on a temporary value; `ref` binds it (found by `fuzz_mut.py` after M59). | rejected |
| R-6.17/b | The same holds for an own element behind `?.` (`Item? y = b?.items[0];`; F-34). | rejected |

### R-7.4 this

| Statement | Content | Obligations |
|---|---|---|
| R-7.4/a | In methods, constructors, destructors and `copy`, `this` denotes the current object; static methods have no `this`. | accepted, rejected |
| R-7.4/b | In a method without `mut`, `this` is a reading borrow. | rejected |
| R-7.4/c | In a `mut` method, in the constructor, in the destructor and in `copy`, `this` is a mutable borrow. | runtime |

### R-7.6 Order of construction

| Statement | Content | Obligations |
|---|---|---|
| R-7.6/a | First the field initializers of the class run in declaration order, then the body up to the end of the statement at its top level after which every non-nullable field of the class is set, then the base constructor, then the rest of the body. | accepted, runtime |
| R-7.6/b | If all fields already have a value after the initializers, the base constructor runs before the first statement; without `: base(…)` the parameterless one runs. | accepted, runtime |
| R-7.6/c | The arguments of `: base(…)` are evaluated only when the base constructor runs; they read parameters and the fields of the class itself. | accepted, runtime |
| R-7.6/d | They do not see the variables of the body. | rejected |
| R-7.6/e | While the base constructor runs, no field of the class itself is borrowed, not even to an argument; a `string` from a field is a value and stays the same if a virtual method changes the field. | rejected, runtime |
| R-7.6/f | The base constructor called without `: base(…)` must be visible as well (R-7.2). | rejected |

### R-7.7 Complete initialization

| Statement | Content | Obligations |
|---|---|---|
| R-7.7/a | At each exit of the constructor, at its end and at each `return`, each non-nullable field without an initializer is set; a local variable with the same name does not set the field. | rejected |
| R-7.7/b | A path that ends with `throw` or `fail` need not set anything. | runtime |
| R-7.7/c | A `finally` block around a `return` still runs before the end: what it sets counts as set at this `return`. | rejected, runtime |
| R-7.7/d | A field is also set by a tuple target, each branch of `switch`, `try` with each `catch`, and an assignment before `break` in `while (true)`. | runtime |
| R-7.7/e | In a field initializer only those fields of the class itself are set that are declared above it and have an initializer themselves; any other field, a method call on `this` and `this` itself are an error (R-7.3). | accepted, rejected |
| R-7.7/f | Before the base constructor has run, also in the arguments of `: base(…)`, an inherited field can neither be read nor written, and `this` is only the access to the fields of the class itself. | rejected |
| R-7.7/g | A `return` before the base constructor is an error. | rejected |

### R-7.10 Copy declaration (part on the order)

| Statement | Content | Obligations |
|---|---|---|
| R-7.10/a | A copy declaration runs by the same steps as a constructor (R-7.6); the `copy` of the base class with the same `other` takes the place of the base constructor. | runtime |

### R-7.16 Overloaded methods

| Statement | Content | Obligations |
|---|---|---|
| R-7.16/a | Methods and constructors of a class may have the same name if their parameter lists differ in the number or the types of the parameters. | accepted |
| R-7.16/b | Variants that differ only in the return type are an error. | rejected |
| R-7.16/c | Variants that differ only in the ownership form or borrow marking of the parameters (`own`, `mut`, `shared`, `weak`, also `shared Foo?` beside `Foo?`) are an error. | rejected |
| R-7.16/d | Inside a type the form counts: `f(Foo[] x)` and `f(shared Foo[] x)` are two variants. | runtime |
| R-7.16/e | A static method and an instance method may not have the same name, even if the other one is inherited or abstract or comes from a mixin. | rejected |
| R-7.16/f | The rule also applies to the methods and requirements of a mixin among themselves. | rejected |
| R-7.16/g | Inherited and imported methods take part in the resolution. | runtime |
| R-7.16/h | Variants that differ only in the names, order, number or constraints of their type parameters are an error, also between a class and its base class (R-7.13) and for mixins (R-7.21). | rejected |

### R-7.17 Resolution

| Statement | Content | Obligations |
|---|---|---|
| R-7.17/a | All visible variants with the name and the matching number of arguments are candidates; if none fits, the call is an error. | rejected, runtime |
| R-7.17/b | Rank 0 – exact: the same type, a literal with its default type, a vector or array at a `Slice` with the same element type, `null` at a nullable type, a fitting lambda. | runtime |
| R-7.17/c | Rank 1 – number adaptation: a literal fits another number type, or a value is converted by R-4.6. | runtime |
| R-7.17/d | Rank 2 – upcast: a class at a base class or mixin; a value of a primitive type or `string` at `Equatable<T>`, `Comparable<T>` or `Hashable`. | runtime |
| R-7.17/e | Rank 3 – nullable: `T` at `T?`, also together with another conversion. | runtime |
| R-7.17/f | With equal ranks the more special parameter type is better: the one that can be converted into the other automatically. The types are compared after the type arguments are inserted; equal types decide nothing, and vectors and tuples are not compared by their parts. | runtime |
| R-7.17/g | The variant is chosen that, compared with every other one, is worse for no argument and better for at least one. | runtime |
| R-7.17/h | On a tie, a non-generic variant wins against a generic one. A tie means that neither of the two is better for any argument. | runtime |
| R-7.17/i | If there is no such variant, the call is ambiguous and an error. | rejected |
| R-7.17/j | A generic variant whose type arguments cannot be derived, are not allowed (a slice) or do not satisfy a constraint drops out before the comparison as long as another one fits; otherwise the type argument or the constraint is reported and, if `T` cannot be derived, that no variant fits. | rejected, runtime |
| R-7.17/k | `mut` stands at the argument exactly if the parameter demands it; a variant where this does not hold drops out. | runtime |
| R-7.17/l | The argument must be able to give its value to a parameter with `own`, `shared` or `weak`, for a choice every branch; a regular lambda never can. Otherwise the variant drops out. | runtime |
| R-7.17/m | If the markings leave none, all count again, and the message names what is missing at the call. | rejected |
| R-7.17/n | The order in which the variants are declared changes nothing. | runtime |
| R-7.17/o | An array or tuple literal has the worst rank of its elements, to any depth; `[]` fits exactly. If an element does not fit, the literal does not fit. | rejected, runtime |
| R-7.17/p | For `? :`, `??` and parentheses the type of the whole expression without a context counts first, otherwise the worst rank of the ends, for `??` on the left without the `?` and without `null`. If one end does not fit, the argument does not fit. | rejected, runtime |
| R-7.17/q | A lambda fits only a function type with exactly its parameter types whose return type its result can be converted to; there is no rank between function types. | rejected, runtime |
| R-7.17/r | In the body of a generic class only a value of type `T` fits a parameter of the type parameter `T`. Such a value fits the mixins of its constraints with rank 2. | runtime |
| R-7.17/s | If only the type arguments make two methods of a generic class equal, a call means the one that fulfils no requirement of a mixin; otherwise it is ambiguous. | rejected, runtime |
| R-7.17/t | A variant whose `where` clause the receiver does not satisfy drops out in the same way. | rejected, runtime |
| R-7.17/u | A nullable value fits another nullable type with the rank that the conversion without the `?` has. | runtime |
| R-7.17/v | Resolution depends only on the signatures: a duty that only arises from a body (R-16.14) drops no variant. | rejected |
| R-7.17/w | A static method hides an inherited static one with an equal parameter list (R-7.16); a call through the subclass means only its own one, even if markers or type parameters differ. | rejected, runtime |

### R-7.26 Instantiation (part about calls)

| Statement | Content | Obligations |
|---|---|---|
| R-7.26/a | At the call of a generic method the derived type arguments have to satisfy the constraints of its type parameters. | rejected, runtime |
| R-7.26/b | At the call of a method with a `where` clause the type arguments of the receiver have to satisfy its constraints. | rejected |

### R-7.28 Generic methods

| Statement | Content | Obligations |
|---|---|---|
| R-7.28/a | Where `shared` or `weak` stands in a part of the argument type, it belongs to the derived type: `shared P[]` for `T[]` gives `T = shared P`. | runtime |
| R-7.28/b | If the parameter takes the value (`own T`, `own T?`), `shared` belongs to the derived type: a `shared P` gives `T = shared P`. | runtime |
| R-7.28/c | An only borrowed argument of type `shared P` names the type `P` for the parameter `T`, and beside another one that names `shared P` on the same stage `shared P` as well. | runtime |
| R-7.28/d | If the class of the argument imports the mixin of the parameter with several type arguments, it names a type only where they all give the same one; the order of the imports does not count. | rejected, runtime |
| R-7.28/e | A lambda names its parameter types and, where a type parameter stands in the return type of the function parameter, its return type. | runtime |
| R-7.28/f | If the parameter itself has the type `T`, `T` is the whole function type of the lambda. | runtime |
| R-7.28/g | `void` is never derived as a type argument. | rejected |
| R-7.28/h | For `shared T` and `weak T` the form stands at the parameter, also under `?`: `shared P` names `P`, `shared P?` names `P?`. No value that can be `null` fits `weak T`; `weak T?` takes it. | rejected, runtime |
| R-7.28/i | If `T` stands for `shared P`, a parameter `T` also takes an object owned by the caller: it is moved and becomes shared. One that is only borrowed is an error. | rejected, runtime |

### R-8.2 Left to right

| Statement | Content | Obligations |
|---|---|---|
| R-8.2/a | Subexpressions are evaluated from left to right: the operands of binary operators, the arguments of a call, the elements of array and tuple literals and the arguments of `new`. | runtime |
| R-8.2/b | In a method call, the receiver is evaluated first, then the arguments, then the method is called. | runtime |
| R-8.2/c | The compiler checks moves and borrows in the same order, also when a tuple literal on the left takes its element types from the right side. | rejected |

### R-8.4 Assignment: targets and order

| Statement | Content | Obligations |
|---|---|---|
| R-8.4/a | In `target = e;` first the call or the choice at the start of the target, every index and every bound run from left to right, each once, then `e`; then the place is determined and written (in `a[i()].f = g();` first `i()`, then `g()`). | runtime |
| R-8.4/b | In `(a, b) = e;` first `e` is evaluated fully, then the targets are assigned from left to right. | runtime |
| R-8.4/c | The subexpressions of a target (receiver and index) are evaluated only immediately before it is written, after `e` and after the assignments to the targets before it: with `i32 i = 0;`, `(i, a[i]) = (1, 42);` writes to `a[1]`. | runtime |
| R-8.4/d | `(a, b) = (b, a);` swaps the values, for `own` values with two moves. | runtime |
| R-8.4/e | A tuple target stands only to the left of `=`; `(a, b) += e;` is an error. | rejected |
| R-8.4/f | A tuple literal on the right-hand side takes the element types of the targets: `(a, b) = (1, 2);` is valid for two `i8`. | accepted |
| R-8.4/g | The same variable or the same field path occurs only once in a tuple target, also not in two inner tuples; `(x, x) = e;` is an error. | rejected |
| R-8.4/h | Elements with an index as in `(a[i], a[j]) = (a[j], a[i]);` stay allowed and are assigned from left to right. | runtime |
| R-8.4/i | A tuple element may be a target: `(t.0, t.1) = (t.1, t.0);` swaps. | runtime |
| R-8.4/j | Element paths follow the rule for field paths: the same path occurs only once, and a path and its prefix (`(t, t.0) = e;`, `(t.0, t.0.1) = e;`) do not stand together in a tuple target. | rejected |
| R-8.4/k | In `target = e;` the place is checked only after `e`: if the element is missing, `IndexError` is thrown, if its object is locked, `BorrowError`; `e` has run by then, and its value is released. | runtime |
| R-8.4/l | The value goes to the place that the target denotes after `e`, that is into the container that stands there then; nothing in the target runs a second time. | runtime |
| R-8.4/m | A compound assignment reads the target before `e`, calculates with this value and writes to the place that the target denotes after `e` (R-8.20). | runtime |
| R-8.4/n | If the target starts at a call result or at a choice (`?:`, `??`), its start stays borrowed until `e` is known: if `e` changes it, that is an error for own values and `BorrowError` for a `shared` object. Likewise during an index or a bound in any path (R-8.4/q). | rejected, runtime |
| R-8.4/o | If `e` moves the variable under which the target lies, the target is no longer valid (R-5.3), also with `op=`. | rejected |
| R-8.4/p | If `e` sets this variable to a nullable value while it is narrowed, in a lambda (R-6.13) or with `take` or `replace` (R-6.11), that is an error. | rejected |
| R-8.4/q | In `a[i]` and `a[i..j]`, whether read or written, index and bounds run before the container `a` is determined, the same for own and shared objects; a `string` is a value, is read before the index and stays the old one. If another container starts at a call result or at a choice, its start stays borrowed until index and bounds are known, as in R-8.4/n. | rejected, runtime |
| R-8.4/r | If an index or a bound moves the variable that is read from, or ends its narrowing, in a lambda or with `take` or `replace`, that is an error. | rejected |
| R-8.4/s | The target of an assignment borrows and locks nothing while the right-hand side runs, except at its start as in R-8.4/t; only when it is written must the object be free. | runtime |
| R-8.4/t | If the target starts at a result `ref mut T` or at a choice, the object there is locked for reading until then. | runtime |
| R-8.4/u | If the right-hand side replaces a `shared` reference on the path of the target, the old object is released as soon as its last reference disappears, not only at the end of the statement (F-29). | runtime |
| R-8.4/v | Whether a variable in the subexpressions of a tuple target is assigned, available and narrowed depends on the state after `e` and after the assignments to the targets before it: `(s, a[s.length]) = (null, 1);` is an error even when `s` is narrowed. | rejected, runtime |
| R-8.4/w | In a nested tuple target such as `((x, y), z) = e;` the order from left to right applies across all levels (24.12.2026). | runtime |
| R-8.4/x | `replace(mut target, e)`, like `target = e;`, first evaluates the calls and indices of the target, once, then `e`, then determines the place and exchanges; the old value is the one that then stands at the place. `take(mut target)` likewise evaluates the target once. | runtime |
| R-8.4/y | All calls, indices and bounds of a path run before any part of it is checked: `v[9].ns[a / b]` reports the division for `b == 0` and not the missing element. | runtime |
| R-8.4/z | A range in the middle of a path (`x.ns[0..2][i()]`) is borrowed at compile time from its bounds on: if an index behind it changes the source of an own value, that is an error. | rejected |

Decisions: §21 (R-8.4 made precise on 8 and 14.12.2026) and §24e (16.12.2026); the start before an index (R-8.4/n and /q) added on 24.12.2026; "first calculate, then determine the place" (R-8.4/a, /k to /n, /q to /u and /x to /z) §24n (24.12.2026). R-8.4/s to /u stand in Chapter 5, Section "Targets of assignments".

### R-8.8 `++` and `--`

| Statement | Content | Obligations |
|---|---|---|
| R-8.8/a | `++` and `--` exist for integers; their operand is a variable, a field or an element. | rejected |
| R-8.8/b | `i++` yields the old value, `++i` the new one; both may stand in expressions. | runtime |
| R-8.8/c | The operand is evaluated only once. | runtime |
| R-8.8/d | Overflow follows R-4.14. | runtime |
| R-8.8/e | The operand is subject to the same restrictions as an assignment target (R-8.19, F-3). | rejected |
| R-8.8/f | A nullable variable is an operand only while it is narrowed (R-6.23), and it stays so afterwards (R-6.11). | rejected, runtime |

### R-8.18 const

| Statement | Content | Obligations |
|---|---|---|
| R-8.18/a | A `const` variable is set at its declaration and never reassigned. | rejected |
| R-8.18/b | `const` applies deeply: no `mut` methods are called through a `const` variable (exception: /g). | rejected |
| R-8.18/c | No fields are set through a `const` variable (exception: /g). | rejected |
| R-8.18/d | A static constant is constant in every position: `K::SIZES[0] = 4;`, `K::SIZES.push(4);` and `f(mut K::LIMIT)` are errors, and so they are in the class and its subclasses under the simple name (`LIMIT = 8;`, `LIMIT++;`; 30.12.2026). | rejected |
| R-8.18/e | This holds through elements and fields below it too: `t.v = 7;`, `t.0.v = 7;` and `t.v.bump();` are errors (F-1), also through a `shared` reference in an element or field; the exception /g applies only to the variable itself. | rejected |
| R-8.18/f | Moving out of a `const` variable is allowed; the new owner decides whether the object is mutable (F-5). | runtime |
| R-8.18/g | For a `const` variable that holds a shared object or a shared value only the reference is constant: it is not assigned again, the object behind it stays mutable (V-8). | runtime, rejected |
| R-8.18/h | `const i32 x;` without an initializer is an error, also in the head of `for` (24.12.2026). | rejected |

Decisions: §14 (`const` applies deeply), §24e (elements of a `const` variable), §24f (F-1, F-5; 17.12.2026), §24l (`const shared`; 22.12.2026).

### R-8.19 Assignments

| Statement | Content | Obligations |
|---|---|---|
| R-8.19/a | Assignments are statements and otherwise stand only in the head of a `for` loop. | rejected |
| R-8.19/b | A target is a variable, a field, an element of an array or vector, a tuple element or a tuple of targets, also nested. | runtime |
| R-8.19/c | A place through `?.` is no target (R-6.16), not even with an element or range behind it; nor is it a `mut` argument, and it cannot be bound with `ref mut`. | rejected |
| R-8.19/d | The value is converted according to Chapter 4; for ownership, Chapter 5 applies. | accepted |
| R-8.19/e | An assignment to a string index is an error. | rejected |
| R-8.19/f | An assignment to a `const` variable is an error. | rejected |
| R-8.19/g | An assignment to an ordinary parameter is an error. | rejected |
| R-8.19/h | An assignment to a `ref` variable without `mut` is an error. | rejected |
| R-8.19/i | An assignment to a loop variable without `mut` is an error. | rejected |
| R-8.19/j | An assignment to a local slice after its declaration is an error. | rejected |
| R-8.19/k | An assignment to a call is an error. | rejected |
| R-8.19/l | An ordinary parameter (without `mut` and `own`) is read-only, also a primitive one. | rejected |
| R-8.19/m | A `mut` parameter of a copyable type (R-5.26) is writable, and every assignment takes effect at the caller's place. | runtime |
| R-8.19/n | The caller sees the value assigned last on every way out of the call, also after a `return` in the middle of the body and after an exception. | runtime |
| R-8.19/o | A `mut` parameter of a type that is not copyable (object, vector, array, function value, enum with data, tuple with such a part), also nullable (`T?`, F-2), changes the object through its fields and `mut` methods; the object itself cannot be replaced, not even by `null` (R-5.12). | runtime, rejected |
| R-8.19/p | An `own` parameter is writable and belongs to the method. | accepted |
| R-8.19/q | The argument for a `mut` parameter is a writable place: a variable, a field, an element or a call with the result `ref mut T`, for a parameter `mut C` also a call with the result `ref T` whose `T` stands for `shared C` (F-33). | runtime, rejected |
| R-8.19/r | For a parameter `mut Slice<T>` the argument may also be a range of a writable source; it borrows the source mutably for the duration of the call. | runtime |
| R-8.19/s | Primitive places follow the same rules for overlapping borrows as object places (R-5.10). | rejected |
| R-8.19/t | If the place of a `mut` argument lies in a `shared` object, the object is locked for writing during the call. | runtime |
| R-8.19/u | A temporary value is no place: a literal, a computed expression, `new C()` and a call whose result is neither `ref T` nor `ref mut T` are errors as a `mut` argument, also when the call returns a `shared` value. | rejected |
| R-8.19/v | A target that consists of elements and indices only under a temporary value is an error (`(1, 2).0 = 5;`, `[1, 2][0] = 5;`), because the assignment would be lost. | rejected |
| R-8.19/w | The object in a temporary value is a place: `new B().bump();` and `make().id = 5;` stay allowed. | accepted |
| R-8.19/x | Under a result `ref T` nothing is writable (Chapter 5, "Write permission of a result"). | rejected |
| R-8.19/y | A loop variable without `mut` is read-only, also of a primitive type and also in `for (T x : mut c)`: `x = v;`, `x++` and `f(mut x)` are errors. | rejected |
| R-8.19/z | In `for (mut T x : mut c)`, `x` is writable, and every assignment takes effect at the element, on every way out of the iteration. | runtime |
| R-8.19/aa | `ref mut T x = mut place;` is writable: `x = v;`, `x += v;`, `x++` and `f(mut x)` change the place, also when the block ends with an exception. | runtime |
| R-8.19/ab | `ref T x = place;` stays read-only. | rejected |
| R-8.19/ac | With a type that is not copyable, also nullable (`T?`, F-2), a `ref mut` variable changes the object through its fields and `mut` methods; the object cannot be replaced, not even by `null` (R-5.12). | runtime, rejected |
| R-8.19/ad | A call is not an assignment target, also not with the result `ref mut T`: `counts.at(key) += 1;` is an error. | rejected |
| R-8.19/ae | The place is bound first (`ref mut i64 n = mut counts.at(key); n += 1;`) or passed as a `mut` argument (`inc(mut counts.at(key))`). | runtime |
| R-8.19/af | In generic code R-8.19/m holds for `mut T x` with every copyable type argument: what `f(mut x)` changes is afterwards at the caller's place. | runtime |
| R-8.19/ag | A loop variable over a chain and the name of a part are read-only, also when they own the value; they can be moved (R-13.113, R-13.116). | rejected, runtime |
| R-8.19/ah | `mut shared P x` is the place of the reference: `x = e;` and `replace(mut x, e)` replace the caller's reference and not the object. | runtime |
| R-8.19/ai | The result of `as` is a borrow or `null` and no place for `replace` and `take`. | rejected |
| R-8.19/aj | A tuple element below a choice is a target, a `mut` argument and a place for `replace` only if every side is shared; the change then reaches the chosen tuple. `(c ? u : w).1 = 7;` with an own `u` and a shared `w` is an error, `(c ? u : w).0.n = 7;` is not (F-44). | rejected, runtime |

Decisions: §21 (R-8.19 made precise on 8.12.2026), §24c (primitive places, M40), §24e (tuples as places and temporary values, 15.12.2026).

### R-8.20 Compound assignment

| Statement | Content | Obligations |
|---|---|---|
| R-8.20/a | `x op= e;` means `x = x op e;`, the subexpressions of `x` being evaluated only once. | runtime |
| R-8.20/b | The result of `x op e` must convert automatically to the type of `x`. | rejected |
| R-8.20/c | A nullable variable `x` must be narrowed (R-6.23); afterwards it is narrowed again, even if `e` ends the narrowing (R-6.11). | rejected, runtime |

### R-8.23 for-each (parts about places)

| Statement | Content | Obligations |
|---|---|---|
| R-8.23/a | `c` is borrowed read-only for the whole loop; `x` is a reading borrow on the element (primitive values and strings: a copy) and read-only. | rejected |
| R-8.23/b | With `for (mut T x : mut c)` the collection and the element are borrowed mutably. | runtime |
| R-8.23/c | With a copyable type as `T`, `x` is the place of the element: every assignment to `x` takes effect at the element, on every way out of the iteration. | runtime |
| R-8.23/d | Over a `string`, `for (mut char ch : mut s)` is an error: its characters are not places. | rejected |
| R-8.23/e | During the loop, `c` cannot grow or shrink. | rejected |
| R-8.23/f | In a decomposition with `mut` over a fixed array, a vector or a slice of tuples, a part with `mut` is the place of its element (copyable type) or a `ref mut` borrow; parts without `mut` stay read-only. | runtime, rejected |
| R-8.23/g | `mut` before a part requires `mut` before the source. | rejected |
| R-8.23/h | Over a chain, over entries, over a class with `Iterable` or `MutIterable` and in a decomposing lambda parameter, `mut` is an error. | rejected |
| R-8.23/i | `for (mut T x : c)` without `mut` before the source is an error. | rejected |
| R-8.23/j | Over elements of a collection of a type `T` that is not copyable, a loop variable or a part of a decomposition with the type `shared T` is an error; over elements of type `shared T`, a loop variable of this type holds a reference of its own. | runtime, rejected |
| R-8.23/k | In `for (mut T x : mut c)`, `T` is exactly the element type if that is copyable (R-5.9/i). | rejected |
| R-8.23/l | `own` before `T` or before a part of the decomposition is an error (decided on 23.12.2026). | rejected |
| R-8.23/m | A part of a decomposition of type `shared T` over an element of this type holds a reference of its own and locks nothing, also over a chain; a part `T x` borrows the object and locks it for reading during the iteration. | runtime, rejected |

Only the parts of R-8.23 about places; the sources of the loop and decomposition without `mut` are in the chapter.

### R-8.24 switch (part about bindings, lending the subject and constants)

| Statement | Content | Obligations |
|---|---|---|
| R-8.24/a | A branch whose labels bind at least one borrow lends the subject read-only until the end of the branch, like `ref` (R-5.17/d): assigning, moving, `replace`, a `mut` argument and a method with `mut` on the subject or on a prefix of it are errors there. | rejected |
| R-8.24/b | The loan lasts until the end of the branch, not until the last use of a binding (R-5.17/f). | rejected |
| R-8.24/c | A branch without bindings, or with copies only (primitive values and `string`), lends nothing: it may change the subject, even if another branch of the same `switch` binds a borrow. The copy keeps its value. | runtime |
| R-8.24/d | If the subject lies in a shared object (under a `shared` variable or behind a `shared` reference on the path, R-5.17/g), it is locked for reading for the branch: writing through another holder is a `BorrowError`. The lock ends with the branch on every way out. | runtime |
| R-8.24/e | If the subject is not a place, its value lives until the end of the `switch`; the bindings stay valid for as long. | runtime |
| R-8.24/f | The same name does not appear twice in one label. | rejected |
| R-8.24/g | A constant is a label if its declared type converts implicitly to the type of the `switch`; whether its value would fit does not count. | runtime, rejected |
| R-8.24/h | If the subject is a choice (`b ? x : y`, `x ?? y`) or a result `ref T` on a choice, R-8.24/a holds for both sides at compile time; at run time only the object from which the subject comes is locked (F-28). | rejected, runtime |
| R-8.24/i | A binding of a copyable type may be set by the branch, also in one element, as a `mut` argument, with `ref mut`, `replace` and `take`; the value of the enum stays as it is. A binding of any other type is no target. | runtime, rejected |
| R-8.24/j | In a label, a minus sign stands only before a number, not before a character or a string (24.12.2026). | runtime, rejected |
| R-8.24/k | An interpolated literal is not a label, not even without placeholders (24.12.2026). | rejected |

Only these parts of R-8.24; duplicate labels, exhaustiveness and equal bindings of several labels are in the chapter. Decisions: §24k (F-24, 22.12.2026), §24l (22.12.2026).

### R-8.27 Unreachable code

| Statement | Content | Obligations |
|---|---|---|
| R-8.27/a | A statement directly after one that does not end normally is unreachable; the compiler reports a warning and translates the program. | accepted |
| R-8.27/b | In unreachable code the compiler checks names and types, not the rules for ownership and borrows (F-13). | accepted |

Decision: §24f (F-13, 17.12.2026).

### R-9.13 Constructors and exceptions

| Statement | Content | Obligations |
|---|---|---|
| R-9.13/a | If a constructor or a copy declaration throws, the destructors of the base classes run whose constructor had finished; the destructor of the class itself does not run. | runtime |
| R-9.13/b | After that all fields already set are released, those of the subclasses first, also if the base constructor throws. | runtime |

### R-10.18 Overloading with lambdas

| Statement | Content | Obligations |
|---|---|---|
| R-10.18/a | A lambda fits with rank 0 if it fits the parameter type by R-10.14; otherwise the variant is no candidate. | rejected, runtime |
| R-10.18/b | Variants whose function types have the same parameter types are told apart by the return type that the result can be converted to. | runtime |
| R-10.18/c | If the lambda fits several of them, the call is ambiguous. | rejected |
| R-10.18/d | An error in the body that stays with every variant is reported as such, not as an error in the choice. | rejected |
| R-10.18/e | If a variant derives a type parameter from the return type, a lambda with a result does not fit a function type with `void`, and the other way round. | runtime |

### R-13.1 Structure

| Statement | Content | Obligations |
|---|---|---|
| R-13.1/a | The library consists of the packages `cres.core`, `cres.text`, `cres.fmt`, `cres.collections`, `cres.io`, `cres.env`, `cres.encoding`, `cres.hash`, `cres.iter`, `cres.json`, `cres.math`, `cres.native`, `cres.net`, `cres.process`, `cres.random`, `cres.sync`, `cres.time` and `cres.tls`. A type from them can be brought in with `using`; no entry in `cres.yaml` is needed. | accepted |
| R-13.1/b | The types of `cres.core` are visible without `using`: the exceptions, the mixins `Equatable`, `Comparable`, `Hashable`, `Iterable`, `MutIterable` and `SortedIterable`, the bound `Copyable`, and `Seq`. | runtime |
| R-13.1/c | The owner `cres` is reserved: no other project can publish packages under this name. | none: a test of one file has no owner and publishes nothing; R-11.17 tests the reserved name |
| R-13.1/d | There are no objects of a library class that has only static members (`Env`, `Dir`, `Process`, `Math`): `new` is an error. The name can be used as a type, but a variable `Math? m` can only hold `null`. | rejected, runtime |
| R-13.1/e | A library class that has only static members cannot be derived from. | rejected |

### R-13.2 Version

| Statement | Content | Obligations |
|---|---|---|
| R-13.2/a | The packages under `cres` are shipped with the compiler and carry its version. | none: a property of the delivery that a program cannot observe |
| R-13.2/b | While the version of the compiler starts with 0, the interfaces of the library may change without a new major version. | none: a rule for later versions; a program sees only one version |
| R-13.2/c | The interface of the library is what this specification names. Any other `public` member in the source of the library can disappear at any time. | none: it says what may disappear later; which members exist is tested at their own rules |

### R-13.3 Methods on built-in types

| Statement | Content | Obligations |
|---|---|---|
| R-13.3/a | Every number type, `byte`, `char`, `bool` and `string` has built-in methods that are called on the value (`n.toString()`). The value may be a variable, a literal, a field, an element, a result or an expression in parentheses. | runtime |
| R-13.3/b | Static members of a built-in type follow `::` on the type: methods such as `i32::parse(s)` and `string::join(sep, parts)`, constants such as `i64::MAX` and `f64::NAN`. | runtime |
| R-13.3/c | A built-in type has no members other than those that sections 3 and 29 name for it: `n.isLetter()` with an `i64` and `byte::MAX` are errors. | rejected |
| R-13.3/d | The built-in methods belong to a value of the type itself. On a value of type `i64?` that has not been checked for `null`, and on a value of a type parameter `T` without a matching bound, `x.toString()` is an error. | rejected |

### R-13.4 Errors

| Statement | Content | Obligations |
|---|---|---|
| R-13.4/a | The libraries report invalid input that a program has to expect with an exception that can be caught: text that is not a number (the empty text too) with `FormatException`, a missing file with `IOException`. | runtime |
| R-13.4/b | Where there is a variant whose name starts with `try` (`i64::tryParse`), it returns `null` in the same cases instead of the exception, and otherwise the same value. | runtime |
| R-13.4/c | An index less than 0, equal to the length or beyond it is the program error `IndexError` in both modes. No `catch` catches it, and the program ends with exit code 2. | runtime |
| R-13.4/d | `at` with a key that the map does not contain is a program error: no `catch` catches it, and the program ends with exit code 2. | runtime |
| R-13.4/e | The program error for a missing key is called `IndexError`, for `Map` as for `SortedMap`. | runtime |
| R-13.4/f | A method without `try` in its name returns `null` or an `error` field for invalid text only if its own rule says so, as `IpAddress::parse` and `CommandLineParser.parse` do. | runtime |
| R-13.4/g | A number that is not allowed as an argument is an `ArgumentException` where the rule of the function says so, for example for `Fmt::fixed(x, -1)`. Otherwise it is a program error. | runtime |

### R-13.5 Exceptions

| Statement | Content | Obligations |
|---|---|---|
| R-13.5/a | `cres.core` contains `FormatException`, `IOException` and `ArgumentException`, each derived directly from `Exception`. `catch (Exception e)` catches all three; a `catch` naming one of them catches neither of the other two. | runtime |
| R-13.5/b | `FormatException` reports invalid text when parsing, for example in `i64::parse`. | runtime |
| R-13.5/c | `IOException` reports errors with files and directories. Its field `path` contains the path concerned, and `message` names it; the rest of the wording is open. | runtime |
| R-13.5/d | `ArgumentException` reports an invalid argument that is not a program error, for example a radix outside 2 to 36. It can be caught. | runtime |
| R-13.5/e | The three classes have the fields `message`, `cause` and `suppressed` of `Exception`. | runtime |
| R-13.5/f | Programs can throw the three classes and derive from them. `FormatException` and `ArgumentException` have the constructor `(string message)`, `IOException` has `(string message, string path)`; there is none with a `cause`. (F-85, open) | runtime |

### R-13.6 Equatable

| Statement | Content | Obligations |
|---|---|---|
| R-13.6/a | `Equatable<T>` is a mixin with the requirement `bool equals(T other)`. A class that imports it and does not fulfil the requirement is an error. | rejected, runtime |
| R-13.6/b | The result of `equals` is `nodiscard`, even if the class does not repeat the word: `discard a.equals(b);` is an error. | rejected |
| R-13.6/c | `a == b` is `a.equals(b)`, and `a != b` is its negation. `equals` runs once per comparison, with the left operand as the receiver and the right one as the argument. Both are locked meanwhile: if `equals` changes one of the objects through another reference, this is the program error `BorrowError`. | runtime |
| R-13.6/d | If an operand can be `null`, `a == b` is an error. Only the comparison with `null` is allowed, and it does not call `equals`. | rejected |
| R-13.6/e | `==` and `!=` also work on a value whose static type is itself a mixin that is `Equatable<T>` or imports it. (F-86, open) | runtime |
| R-13.6/f | If a class imports `Equatable` with several type arguments, generic code with `T : Equatable<T>` calls the version for its `T`, through `a.equals(b)` as through `a == b`. | runtime |
| R-13.6/g | `contains` and `indexOf` of a vector, `Set`, `Map`, `Vectors::equals` and `==` of tuples also call the version that fulfils `Equatable<T>` for the element type `T`, never one for another type argument. | runtime |
| R-13.6/h | The same holds for `compareTo`, `less` and `hash`: generic code and the library (`sort`, `SortedSet`, `Set`) call the version that fulfils `Comparable<T>` or `Hashable`, not the one for another type argument and no overload of the same name. | runtime |
| R-13.6/i | Primitive types, `string`, enums without data, and tuples whose elements satisfy `Equatable` satisfy `Equatable` by themselves and are equal if their value is equal. Strings compare their scalar values without normalization, `-0.0` equals `0.0`, and a tuple with NaN is not equal to itself under `==`. | runtime |
| R-13.6/j | `equals` of `f32` and `f64` is the IEEE 754 comparison, like `==`: two NaN are not equal, in generic code and in `Vectors::equals` too. (F-86, open) | runtime |
| R-13.6/k | No other type satisfies `Equatable` by itself: not a vector, a function value, an enum with data, a class without the import or `weak X`, nor a tuple with such an element. As a type argument for `T : Equatable<T>` they are an error. | rejected |
| R-13.6/l | If `X` satisfies `Equatable`, so does `shared X`. The object is compared, not the reference: two different objects with equal content are one element in `Set<shared X>`. | runtime |

### R-13.7 Comparable

| Statement | Content | Obligations |
|---|---|---|
| R-13.7/a | `Comparable<T>` imports `Equatable<T>` and also requires `i32 compareTo(T other)`. If the class lacks `equals` or `compareTo`, the import is an error; if it fulfils both, `==` and the bound `Equatable<T>` work too. | rejected, runtime |
| R-13.7/b | `compareTo` is `nodiscard`, `less` is not: `discard a.compareTo(b);` is an error, `discard a.less(b);` is not. A call of `less` as a statement without `discard` is an error. | rejected, runtime |
| R-13.7/c | `less` comes with a body from the mixin and is true exactly if `compareTo` is less than 0. A class may replace it with `override`; the operators still call `compareTo`. | runtime |
| R-13.7/d | On a class with `Comparable`, each of the operators `<`, `<=`, `>` and `>=` calls `compareTo` once and compares the result with 0. Only the sign counts, for `i32::MIN` and `i32::MAX` too. | runtime |
| R-13.7/e | With all four operators the left operand is the receiver and the right one is the argument, for `>` and `>=` too. Both are only borrowed and can still be used afterwards. | runtime |
| R-13.7/f | Number types, `char`, `string`, `byte`, and tuples whose elements satisfy `Comparable` satisfy `Comparable` by themselves. Numbers and `byte` are ordered by their value, `char` and `string` by scalar values (a prefix comes before the longer text), tuples lexicographically from the left. | runtime |
| R-13.7/g | `bool`, enums, tuples with such an element, and classes that import only `Equatable` do not satisfy `Comparable`. As a type argument for `T : Comparable<T>` they are an error. | rejected |
| R-13.7/h | `compareTo` and `less` of `f32` and `f64` put NaN after all numbers, after `Infinity` too. Two NaN count as equal, and so do `-0.0` and `0.0`. | runtime |
| R-13.7/i | The operators `<`, `<=`, `>` and `>=` on values of type `f32` and `f64` follow IEEE 754: with a NaN on one side or both they are false. | runtime |
| R-13.7/j | On tuples the operators follow `compareTo`, with a NaN in them too: for a tuple `t` with NaN, `t == t` is false, `t <= t` and `t >= t` are true, and `t < t` is false. | runtime |
| R-13.7/k | `sorted`, `sortedDescending` and `sortedBy` order by `compareTo` of the elements or keys, not by `less` or the operators. NaN comes last in ascending order and first in descending order. | runtime |
| R-13.7/l | On a value of type `T` with `T : Comparable<T>`, `<`, `<=`, `>` and `>=` are allowed and mean the same as with the type put in: for a class they call `compareTo`, with `T = f64` they compare by IEEE, so `NaN <= NaN` is false, and for a tuple R-4.50 applies. `compareTo` still puts NaN after all numbers. (F-86, open) | runtime |
| R-13.7/m | The four operators also work on a value whose static type is itself a mixin that is `Comparable<T>` or imports it; on `Comparable<f64>` they compare by IEEE. (F-86, open) | runtime |
| R-13.7/n | For built-in types and tuples `compareTo` returns exactly −1, 0 or 1. (F-86, open) | runtime |

### R-13.8 Hashable

| Statement | Content | Obligations |
|---|---|---|
| R-13.8/a | `Hashable` is a mixin with the requirement `i64 hash()`. A class that imports it and does not fulfil the requirement is an error. | rejected, runtime |
| R-13.8/b | The result of `hash` is `nodiscard`: `discard p.hash();` is an error. | rejected |
| R-13.8/c | Equal values of a built-in type have equal hash values, no matter how they came about, a concatenated `string` and a tuple too. | runtime |
| R-13.8/d | A class of the program has to return the same hash value for objects that `equals` calls equal. | none: a duty of the program; R-13.17 says what a violation does, and there the result is open |
| R-13.8/e | All NaN of a type `f32` or `f64` have the same hash value, computed and negative ones too. `-0.0` and `0.0` have the same one, and both hold for an element of a tuple too. | runtime |
| R-13.8/f | Primitive types, `string`, enums without data, and tuples whose elements satisfy `Hashable` satisfy `Hashable` by themselves. | runtime |
| R-13.8/g | A vector, a function value, a tuple with such an element and a class without the import do not satisfy `Hashable`, even if the class has a matching method `hash`. As a type argument for `T : Hashable` they are an error. | rejected |
| R-13.8/h | If a program asks the same built-in value for its hash value several times in one run, the answer is the same each time. | runtime |
| R-13.8/i | Whether hash values are equal between two runs is open; a program must not rely on it. | none: deliberately left open |
| R-13.8/j | In a generic body `equals`, `compareTo`, `less` and `hash` can be called on a value of type `T` as far as the bound names them, even if `T` stands for a primitive type, `string` or a tuple. | runtime |
| R-13.8/k | Outside a generic body values of these types do not have the four methods: `s.hash()` with a `string` and `n.compareTo(7)` with an `i64` are errors. | rejected |
| R-13.8/l | A value of a primitive type or of `string` is converted to the mixin type `Equatable<T>`, `Comparable<T>` or `Hashable` and has its methods there. `Hashable h = name; return h.hash();` returns the same hash value as in a generic body. | runtime |
| R-13.8/m | A tuple or an enum without data is not converted to the mixin type: `Hashable h = t;` with a tuple `t` is an error. | rejected |
| R-13.8/n | A value is converted only to a mixin that its type satisfies, so `Comparable<bool>` is an error. A number literal counts with its default type: `Equatable<i32> e = 1;` is allowed, `Equatable<i64> e = 1;` is an error. | rejected, runtime |
| R-13.8/o | In a generic body a value of type `T` with `T : Equatable<T>` is converted to the mixin type, even if `T` stands for a tuple or an enum without data. (F-86, open) | runtime |
| R-13.8/p | `Copyable` is a bound without methods and is visible without `using`. Primitive types, `string`, enums without data, `shared T`, `weak T`, and `T?` and tuples of such types satisfy it. | runtime |
| R-13.8/q | `import Copyable;` is an error, and so is `Copyable` as the type of a variable. A class does not satisfy `Copyable`, even if all its fields are copyable. | rejected |

### R-13.9 Iterable

| Statement | Content | Obligations |
|---|---|---|
| R-13.9/a | `Iterable<T, C>` requires `C begin()`, `bool done(C cursor)`, `C next(C cursor)` and `ref T at(C cursor)`. If the class lacks one of them, the import is an error. | rejected, runtime |
| R-13.9/b | The cursor type `C` may be any ordinary type: a number, a tuple, a nullable type or a class, a class that is not copyable too. A program may store a cursor and run the protocol itself. | runtime |
| R-13.9/c | A cursor is not a borrow: `Iterable<T, Slice<T>>` is an error. | rejected |
| R-13.9/d | A `shared` node as a cursor only names a place in the collection; `at` still has to form the borrow from `this` and must not return a field of the node. | runtime |
| R-13.9/e | `at` returns a borrow of the element in the collection and no copy of an object. A computed value (`return c * c;`) is an error, because it does not originate from `this`. | rejected, runtime |
| R-13.9/f | On every class with `Iterable`, `c.seq()` starts a chain over the elements in cursor order. If the class has a method `seq()` of its own, it is an ordinary call. | runtime |
| R-13.9/g | `SortedIterable<T, C, K>` requires the method `C seek(K key)` in addition to `Iterable<T, C>`. It returns the cursor of the first element whose key is not less than `key`, and a cursor with `done` if there is none; NaN comes after all numbers. | rejected, runtime |
| R-13.9/h | On a class with `SortedIterable`, `c.seqFrom(k)` starts a chain at the cursor `c.seek(k)`. `begin` does not run. | runtime |
| R-13.9/i | `MutIterable<T, C>` imports `Iterable<T, C>` and also requires `ref mut T atMut(C cursor) mut`. A class with it also satisfies the bound `Iterable<T, C>`; without `atMut` the import is an error. | rejected, runtime |
| R-13.9/j | `begin`, `done` and `next` are `nodiscard`: `discard c.begin();` is an error. | rejected |
| R-13.9/k | `any`, `all`, `fold`, `mapNotNull` and `countBy` come with a body from the mixin and call their lambda in cursor order. The lambda borrows the element for reading only; an assignment to its parameter is an error. | rejected, runtime |
| R-13.9/l | `any(p)` is true if `p` is true for an element, and does not call `p` again after the first hit. Without a hit and over an empty collection it is false. | runtime |
| R-13.9/m | `all(p)` is false if `p` is false for an element, and does not call `p` again after that. Without a counterexample and over an empty collection it is true. | runtime |
| R-13.9/n | `fold(acc, step)` calls `step(acc, element)` for each element; the result is the next accumulator and at the end the result of `fold`. Over an empty collection it is the start value. The accumulator may have another type than the element, one that is not copyable too. | runtime |
| R-13.9/o | `mapNotNull(f)` calls `f` once per element and returns the results except `null` in their order and with duplicates. If `f` never returns `null`, it is all of them; if it always returns `null` or the collection is empty, the vector is empty. | runtime |
| R-13.9/p | `countBy(f)` calls `f` once per element and returns a `Map` with the number per key, in the order of first occurrence; over an empty collection it is empty. All NaN are one key, and so are `-0.0` and `0.0`. | runtime |
| R-13.9/q | The lambda of `fold` takes over the accumulator: its first parameter needs `own`. `(i64 acc, i64 x) => acc + x` is an error, unlike in a chain. | rejected |
| R-13.9/r | The collection is borrowed for the whole call. A lambda that changes it is an error; if it changes a shared collection through another reference, this is the program error `BorrowError`. | rejected, runtime |
| R-13.9/s | If the lambda throws, the exception goes to the caller, and the accumulator of `fold` is freed exactly once. After that the collection is no longer borrowed. | runtime |
| R-13.9/t | A class may replace one of the five methods with `override`; that version also applies behind the mixin type. Without `override` a method with the same name and parameter list is an error; with other parameters it is an overload. | rejected, runtime |
| R-13.9/u | The result of the five methods must be used: a call as a statement is an error (R-8.13), and because they are `nodiscard`, so is `discard` in front of it (R-8.15). (F-90, open) | rejected |
| R-13.9/v | The key type of `countBy` has to satisfy `Hashable` and `Equatable<K>`; another one is an error. | rejected |
| R-13.9/w | `any`, `all`, `fold`, `mapNotNull` and `countBy` call `begin`, `done`, `at` and `next` as `for (T x : this)` does; after the first hit of `any` and the first counterexample of `all`, `next` does not run again. (F-88, open) | runtime |
| R-13.9/x | `Set<T>` is iterable as `Iterable<T, i64>`. (F-90, open) | runtime |
| R-13.9/y | The cursor of `Map`, `Set`, `Deque` and `PriorityQueue` is the position from 0 in the order of the traversal, that of `SortedMap` and `SortedSet` is not promised. `at` with a cursor at which no element stands is the program error `IndexError`; what `done` and `next` do with a foreign cursor is not promised. (F-89, open) | runtime |

### R-13.10 for-each over Iterable

| Statement | Content | Obligations |
|---|---|---|
| R-13.10/a | `for (T x : c) S` calls `begin` once and then `done`, `at`, `S` and `next` for each pass, each once and in this order. `continue` goes through `next`, `break` does not. The cursor belongs to the loop: `next` replaces it, and it is freed at the end. | runtime |
| R-13.10/b | Over an empty collection only `begin` and one `done` run; `at`, `next` and `S` do not. | runtime |
| R-13.10/c | The source `c` is evaluated exactly once, before the first pass. | runtime |
| R-13.10/d | `c` may have the type `Iterable<T, C>`, that of a mixin or class that imports or inherits it, or that of a type parameter with this bound. A chain is allowed too. | runtime |
| R-13.10/e | A class that has the four methods but does not import `Iterable` is not a source. A value that can be `null` is one only after a check. | rejected |
| R-13.10/f | Without `mut`, `x` is read-only: an assignment to `x` is an error, for a primitive type too. | rejected |
| R-13.10/g | `x` may have a wider number type than the element and then holds the converted value; with `mut` this is an error. Over elements of type `shared T`, `shared T x` holds a reference of its own; over elements of type `T` it is an error. | rejected, runtime |
| R-13.10/h | `for (mut T x : mut c) S` requires `MutIterable<T, C>` and calls `atMut` instead of `at`, otherwise in the same order. Over a class that imports only `Iterable`, such as `Deque`, it is an error, and so is `mut` on a part of a decomposition. | rejected, runtime |
| R-13.10/i | `mut` before the variable also requires `mut` before the source: `for (mut T x : c)` is an error. | rejected |
| R-13.10/j | With a copyable type `T`, `x` is the place that `atMut` returns: `=`, `+=`, `++` and `f(mut x)` change the element, in generic code too. This holds on every way out of the pass, with `continue`, `break`, `return` and an exception too. | runtime |
| R-13.10/k | With a type `T` that is not copyable, `x` is a mutable borrow: fields and `mut` methods act on the object in the collection. The object cannot be replaced through `x`. | rejected, runtime |
| R-13.10/l | The loop calls the methods that fulfil `Iterable<T, C>` or `MutIterable<T, C>`, no overloads of the same name. This also holds in a `Map<i64, V>`, where `m.at(k)` with an `i64` means the key. | runtime |
| R-13.10/m | `break`, `continue` and `return` act as in every loop, in nested loops over the same collection too. After the end of the loop, through an exception too, `c` is no longer borrowed. | runtime |
| R-13.10/n | During the loop a `mut` method on `c` is an error, and so is an assignment to `c`. | rejected |
| R-13.10/o | If `c` is shared and the body changes the object through another reference, this is the program error `BorrowError` in both modes. Reading through the other reference is allowed, and so is changing it after the loop. | runtime |
| R-13.10/p | `for (T x : mut c) S` requires `MutIterable<T, C>`, borrows `c` mutably and calls `atMut`; `x` stays read-only. If a class has only `Iterable`, `mut` before it is an error at the source (R-8.23). (proposal for F-95) | none: open, F-95 |
| R-13.10/q | `c` may also be a temporary or a choice. A temporary lives until the end of the loop and is freed after it. | runtime |

### R-13.11 Numbers

| Statement | Content | Obligations |
|---|---|---|
| R-13.11/a | `N::MIN` and `N::MAX` are the smallest and the largest value of every number type `N`. For `f32` and `f64` they are the smallest and the largest finite value, and `N::MIN` is `-N::MAX`. | runtime |
| R-13.11/b | For integer types, `n.toString()` is the decimal representation: a `-` before negative values, no leading zeros, `0` for zero. | runtime |
| R-13.11/c | `N::tryParse(s)` returns the same value for every text that `parse` reads, and `null` instead of an exception for every other text. | runtime |
| R-13.11/d | `n.abs()` is the absolute value. At `N::MIN` it is 0 for unsigned types and `N::MAX` for floating point; of infinite values it is `Infinity`, of NaN it is NaN. | runtime |
| R-13.11/e | `N::MIN.abs()` is an overflow for `i8`, `i16`, `i32` and `i64`: an `OverflowError` in debug mode, and in release mode the result is `N::MIN` (R-4.14). | runtime |
| R-13.11/f | The absolute value of `-0.0` is `0.0`, without a sign. (F-81, open) | runtime |
| R-13.11/g | `a.min(b)` and `a.max(b)` are the minimum and the maximum of the two values by `<`, also with infinite values. An argument of a narrower number type is converted by R-4.6. | runtime |
| R-13.11/h | For integer types, `N::parse(s)` reads an optional `-` and then decimal digits or `0x` with hexadecimal digits; leading zeros change nothing, and `-0` is 0 also for an unsigned type. A value that does not fit into `N`, also in hexadecimal digits, throws `FormatException`. | runtime |
| R-13.11/i | `parse` reads the whole text. The empty text, white space before, after or inside it, a `+`, `_`, a NUL character, `0X`, other decimal digits of Unicode and anything left after the number give a `FormatException`. | runtime |
| R-13.11/j | For `f32` and `f64`, `parse` also reads integer and hexadecimal text, floating point literals with digits on both sides of the point and an optional exponent, and exactly the texts `NaN`, `Infinity` and `-Infinity`. `1e10`, `1.`, `.5` and `nan` are not valid numbers. | runtime |
| R-13.11/k | Before `NaN` and `Infinity`, `parse` accepts only the `-` of `-Infinity`: `-NaN` and `--Infinity` are not valid numbers. (F-81, open) | runtime |
| R-13.11/l | Floating point text is rounded with every digit and directly in `N` to the nearest representable number, exactly in the middle to the one with the even mantissa; a value that is too small becomes 0. A value that is not finite after that does not fit and throws `FormatException`. | runtime |
| R-13.11/m | For `f32` and `f64`, `parse` reads a `-` before zero as −0, also before integer and hexadecimal text: `f64::parse("-0")` is −0, unlike the literal `-0` (R-4.7). (F-81, open) | runtime |
| R-13.11/n | The `message` of the `FormatException` of `parse` contains the whole text `s`. | runtime |
| R-13.11/o | What the `message` of the `FormatException` contains besides the text `s` is not specified. (F-84, open) | none: the wording is left open |
| R-13.11/p | Of all decimal numbers that `parse` rounds to a floating point number in `N`, `toString` takes the one with the fewest digits, of several the nearest one, and of two equally near ones the one with the even last digit. `f32` and `f64` therefore have different texts for the same value. | runtime |
| R-13.11/q | The text of a floating point number has no exponent but all the zeros, at least one digit before the point, and a point only before digits (`2.0` is `"2"`). −0 is `"-0"`; the other texts are `"Infinity"`, `"-Infinity"` and `"NaN"`. | runtime |
| R-13.11/r | `toString()` on `byte` is the decimal representation of its value from 0 to 255. | runtime |
| R-13.11/s | For floating point types, `a.min(b)` and `a.max(b)` are NaN as soon as one of the two values is NaN, on either side. | runtime |
| R-13.11/t | If both values are equal, including `0.0` and `-0.0`, `a.min(b)` and `a.max(b)` return the receiver `a`. `min()` and `max()` of a chain work the same way: NaN prevails, and of equal elements the first one stays (R-13.112). | runtime |
| R-13.11/u | `tryAdd`, `trySub` and `tryMul` of every integer type return the mathematical result if it lies from `N::MIN` to `N::MAX`, both bounds included, otherwise `null`. This holds in both modes, also for a negative difference without a sign and for `N::MIN` times −1. | runtime |

### R-13.12 char

| Statement | Content | Obligations |
|---|---|---|
| R-13.12/a | `isLetter`, `isDigit`, `isWhitespace`, `isUpper` and `isLower` are true for exactly the characters with the property `Alphabetic`, Nd, `White_Space`, `Uppercase` and `Lowercase`, respectively. A NUL character has none of them. | runtime |
| R-13.12/b | The properties are those of Unicode 16.0: a character that came with 16.0 has its properties, one that only came later has none. | runtime |
| R-13.12/c | `c.toUpper()` and `c.toLower()` return exactly one character by the simple mapping of Unicode, even if the full mapping gives several: `'\u{1F80}'.toUpper()` is `'\u{1F88}'`. | runtime |
| R-13.12/d | A character without a simple mapping stays as it is: `'ß'.toUpper()` is `'ß'`. | runtime |
| R-13.12/e | The mappings of `toUpper` and `toLower` on `char` are those of Unicode 16.0 as well. | runtime |
| R-13.12/f | `c.toString()` is the text of exactly this character, also for NUL and for a character above U+FFFF. | runtime |
| R-13.12/g | `b.toString()` on `bool` is `"true"` or `"false"`. | runtime |

### R-13.13 string

| Statement | Content | Obligations |
|---|---|---|
| R-13.13/a | `substring(start, end)` returns the characters (scalar values) from `start` up to but not including `end`; with `start` equal to `end`, also at `length`, the result is empty. | runtime |
| R-13.13/b | `substring` requires `0 ≤ start ≤ end ≤ length`; anything else is an `IndexError`. (F-83, open) | runtime |
| R-13.13/c | `indexOf(part)` returns the position of the first occurrence, counted in characters, or `null`. With `start`, only an occurrence that begins there or later counts, and the result still counts from the beginning. | runtime |
| R-13.13/d | A `start` outside `0..length` is an `IndexError` for `indexOf`, also when the empty text is searched for; `length` itself is allowed. | runtime |
| R-13.13/e | `startsWith`, `endsWith` and `contains` tell whether the text occurs at the start, at the end or anywhere; a text longer than the string does not occur. | runtime |
| R-13.13/f | `split(sep)` splits at every occurrence of `sep`, from left to right and without overlap. Empty parts are kept, and without an occurrence the result is one part with the whole text. (F-83, open) | runtime |
| R-13.13/g | `trim()` leaves out exactly the characters for which `isWhitespace()` is true at the start and at the end, also U+00A0 but not U+200B; white space in the middle stays. | runtime |
| R-13.13/h | `toUpper()` and `toLower()` use the full Unicode mapping, so the length can change: `"straße".toUpper()` is `"STRASSE"`. | runtime |
| R-13.13/i | `toLower()` turns a `Σ` after a letter with upper and lower case at the end of a word into `ς`, and before another such letter into `σ`. | runtime |
| R-13.13/j | Whether `toLower()` turns a `Σ` into `ς` is always decided by the condition Final_Sigma of Unicode: a `Σ` without a letter with upper and lower case before it becomes `σ`, one between such a letter and a digit becomes `ς`; characters such as `'` between them do not count. (F-77, open) | runtime |
| R-13.13/k | The mappings of `toUpper()` and `toLower()` on `string` are those of Unicode 16.0 and do not depend on the language of the system. (F-77, open) | runtime |
| R-13.13/l | `replace(old, new)` replaces every occurrence from left to right and without overlap; inserted text is not searched again. Without an occurrence the text stays the same. | runtime |
| R-13.13/m | `bytes()` returns the bytes of the UTF-8 representation as a vector of its own; changing it does not change the string. | runtime |
| R-13.13/n | `string::fromUtf8(b)` returns the text of the bytes, and a BOM stays as the character U+FEFF. Invalid UTF-8 throws `FormatException`: a lone continuation byte, a truncated or overlong sequence, a surrogate, and a value above U+10FFFF. | runtime |
| R-13.13/o | The `message` of the `FormatException` of `string::fromUtf8` is not specified. (F-84, open) | none: the wording is left open |
| R-13.13/p | `string::join(sep, parts)` joins the parts in their order and puts `sep` only between two parts; without parts the result is `""`. (F-83, open) | runtime |
| R-13.13/q | `toString()` on `string` returns the string itself. | runtime |
| R-13.13/r | The empty text occurs at every position, also in the empty string: `contains("")`, `startsWith("")` and `endsWith("")` are true, `indexOf("")` is 0 and `indexOf("", start)` is `start`, also at `length`. | runtime |
| R-13.13/s | `replace("", new)` puts `new` before every character and at the end: `"abc".replace("", "-")` is `"-a-b-c-"`, `"".replace("", "x")` is `"x"`. | runtime |
| R-13.13/t | `string` satisfies `Equatable`, `Comparable` and `Hashable` by itself: equal means equal content, the order is lexicographic by scalar values, and equal texts have equal hash values. | runtime |

### R-13.14 StringBuilder

| Statement | Content | Obligations |
|---|---|---|
| R-13.14/a | `new StringBuilder()` starts empty, and `length()` is the number of characters (scalar values) it contains so far. | runtime |
| R-13.14/b | `append(s)` adds the text `s` at the end, `appendChar(c)` the character `c`; the empty text changes nothing, and a NUL character counts like any other. | runtime |
| R-13.14/c | `appendLine(s)` adds `s` and a line break after it. | runtime |
| R-13.14/d | The line break of `appendLine` is a single LF on every system. (F-83, open) | runtime |
| R-13.14/e | `clear()` empties the `StringBuilder`; after that `length()` is 0, and it can be used further. | runtime |
| R-13.14/f | `toString()` returns the content so far and does not change it; what is added afterwards does not change the returned string. | runtime |
| R-13.14/g | `length()` and `toString()` are `nodiscard`: `discard b.length();` is an error (R-8.15). | rejected |
| R-13.14/h | `append`, `appendChar`, `appendLine` and `clear` are `mut` methods and an error on a `StringBuilder` that is only borrowed for reading (R-5.10). | rejected |
| R-13.14/i | A class can derive from `StringBuilder`, `Map` and `Set`, also indirectly; static constants, methods, constructors and imports are allowed. It cannot have a `copy`, because the base class has none (R-7.10). | rejected, runtime |
| R-13.14/j | A class that derives directly or indirectly from `StringBuilder`, `Map` or `Set` has no fields of its own; a field is an error. | rejected |
| R-13.14/k | A class that derives from `StringBuilder`, `Map` or `Set` may have a destructor; it runs before the content is released (R-7.9). (F-96, open) | runtime |

### R-13.15 cres.fmt

| Statement | Content | Obligations |
|---|---|---|
| R-13.15/a | `Fmt::padLeft(s, width)` and `Fmt::padRight(s, width)` pad `s` with spaces to `width` characters (scalar values). A text that is already that long or longer stays unchanged, also with 0 and with a negative `width`. | runtime |
| R-13.15/b | `Fmt::padLeft` puts the spaces before the text, `Fmt::padRight` after it. | runtime |
| R-13.15/c | `Fmt::hex(n)` writes `n` in hexadecimal and without a prefix; a negative value of any integer type is written in two's complement with 64 bits. | runtime |
| R-13.15/d | Values of `ui8`, `ui16` and `ui32` take the version of `hex` for `ui32`. So does a literal from 0 to 2147483647; a larger one up to 9223372036854775807 and a negative one take the version for `i64`, a still larger one the version for `ui64`. A larger literal, a floating point value, a `char` and a `byte` fit no version and are an error (R-7.17). | rejected, runtime |
| R-13.15/e | `Fmt::hex` writes lowercase letters and no leading zeros; 0 is `"0"`. | runtime |
| R-13.15/f | `Fmt::fixed(x, digits)` writes the exact value of `x` with exactly `digits` decimal places, without an upper limit, and with 0 without a point. It rounds to the nearest number, exactly in the middle to the even digit. | runtime |
| R-13.15/g | With `Fmt::fixed` the sign stays also before zero, for −0 and for a negative value that is rounded to zero (`"-0.00"`). NaN and infinite values are written as by `toString`, without decimal places. | runtime |
| R-13.15/h | A negative `digits` makes `Fmt::fixed` throw an `ArgumentException`, also if `x` is NaN. | runtime |
| R-13.15/i | The `message` of the `ArgumentException` of `Fmt::fixed` is not specified. (F-84, open) | none: the wording is left open |
| R-13.15/j | `Fmt::padZero(digits, width)` pads a text that starts with a decimal digit on the left with zeros to `width` characters; if a `-` or `+` stands before it, the zeros come after the sign. | runtime |
| R-13.15/k | `Fmt::padZero` pads `NaN`, `Infinity` and the empty text, which do not start with a digit, on the left with spaces. | runtime |
| R-13.15/l | If no digit follows a sign, the spaces of `Fmt::padZero` stand before the sign: `Fmt::padZero("-Infinity", 12)` is `"   -Infinity"`. (F-82, open) | runtime |
| R-13.15/m | For `Fmt::padZero`, a hexadecimal digit counts as a digit as well: `Fmt::padZero("ff", 4)` is `"00ff"`. (proposal for F-82) | none: open, F-82 |
| R-13.15/n | A text that already has `width` characters or is longer stays unchanged with `Fmt::padZero`, also with a negative `width`. (F-82, open) | runtime |
| R-13.15/o | `Fmt::forceSign(digits)` puts `+` before every text that does not start with `-`, also before `0`, `Infinity`, the empty text and a text that already starts with `+`. `NaN` and a text with `-` at the start stay unchanged. | runtime |

### R-13.16 Vectors

| Statement | Content | Obligations |
|---|---|---|
| R-13.16/a | `push(x)` appends `x` at the end, `insert(i, x)` inserts it before element `i`. For `insert`, 0 and `length` are allowed as well; `length` inserts at the end. Both take over `x` (`own T`). | runtime |
| R-13.16/b | `pop()` removes the last element, `remove(i)` the `i`-th one, and returns it as `own T`. The elements behind a gap move up. | runtime |
| R-13.16/c | `clear()` releases all elements from front to back, including the remaining ones if a destructor fails (V-7, R-9.14). Afterwards the vector is empty; on an empty vector it does nothing. | runtime |
| R-13.16/d | The vector is already empty when the first destructor called by `clear()` runs; what a destructor appends through another reference is kept. (F-91, open) | runtime |
| R-13.16/e | `first()` and `last()` borrow the first and the last element and return `null` for an empty vector. If `T` is nullable, an element that is `null` looks the same (R-6.20); a primitive value is copied. | runtime |
| R-13.16/f | `contains(x)` is true if an element equals `x`; `indexOf(x)` returns the position of the first equal element or `null`. `indexOf(x, start)` searches from position `start`; the result still counts from the start of the vector. | runtime |
| R-13.16/g | `start` may be 0 to `length`; with `length` the result is `null`. Any other value is a program error (`IndexError`). | runtime |
| R-13.16/h | `contains` and `indexOf` require `T : Equatable<T>`; otherwise the call is an error (R-7.26). `shared P` satisfies the bound if `P` does, and the comparison uses `equals`, not identity (R-4.42). | rejected, runtime |
| R-13.16/i | How often and on which element `contains`, `indexOf` and `lastIndexOf` call `equals` is not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |
| R-13.16/j | `sort()` orders ascending by `compareTo` and is stable: equal elements keep their order. It requires `T : Comparable<T>`; otherwise the call is an error (R-7.26), for example with `bool`. | rejected, runtime |
| R-13.16/k | For `f32` and `f64`, `sort()` puts NaN behind all numbers, including `INFINITY`. Two NaN count as equal, and so do `-0.0` and `0.0`; they keep their order. | runtime |
| R-13.16/l | `sortBy(cmp)` orders stably by `cmp`. A vector with at most one element does not call `cmp`. | runtime |
| R-13.16/m | `partitionPoint(pred)` returns the number of elements at the start for which `pred` is true, from 0 to `length`, also on `Slice<T>`. If these elements come before all others, it calls `pred` for only logarithmically many. | runtime |
| R-13.16/n | `partitionPoint` exists on vectors and slices, not on fixed arrays. For which elements it calls `pred` is not promised, but the same in all runtimes (R-12.5). (F-87, F-90, open) | rejected, runtime |
| R-13.16/o | If the elements for which `pred` is true do not come before all others, the result of `partitionPoint` is some number from 0 to `length`. This is not a program error. | runtime |
| R-13.16/p | `remove(i)` with `i` outside 0 to `length - 1`, so always for an empty vector, and `insert(i, x)` with `i` outside `0..length` are program errors (`IndexError`, R-9.2). `insert` releases the passed value in that case. | runtime |
| R-13.16/q | `pop()` on an empty vector is a program error with the name `IndexError`. (F-89, open) | runtime |
| R-13.16/r | With `T = shared P`, a parameter `T x` of a built-in method is a reference of its own and ends with the call, not only with the statement. This also holds for `contains`, `get`, `at` and `remove` of `Map` and `Set`. | runtime |
| R-13.16/s | If a method calls `equals`, `compareTo` or its function argument, the vector and the argument are borrowed until it ends; for `sort` and `sortBy` the vector is borrowed mutably. A conflicting access is a compile error (R-5.10), and through another `shared` holder a `BorrowError`. | rejected, runtime |
| R-13.16/t | If the elements are references `shared K`, the objects involved are locked for reading during `equals`, `compareTo` and `hash`, in vectors, in all collections and in chains. Code that changes one of them meanwhile gets a `BorrowError`. | runtime |
| R-13.16/u | `sort` and `sortBy` merge runs of length 1, then 2, 4 and so on, each time from left to right. Each comparison has the next element of the left run as the receiver of `compareTo` or the first argument of `cmp`, and the next one of the right run as the other. The right one is taken only if the result is greater than zero. | runtime |
| R-13.16/v | Sorting takes time proportional to `n log n`. | none: no conformance test measures cost |
| R-13.16/w | If a comparison in `sort` or `sortBy` throws an exception, the vector keeps its previous order, even if runs have already been merged. | runtime |
| R-13.16/x | If a comparison in `sort` or `sortBy` ends with a program error, `finally` blocks and destructors see the vector in its previous order. (F-91, open) | runtime |
| R-13.16/y | `lastIndexOf` compares floating-point numbers by IEEE like `contains` and `indexOf`: it never finds NaN, and `-0.0` and `0.0` are equal. This also holds on `Slice<T>` and `T[N]` (R-13.106). (F-86, open) | runtime |

### R-13.17 Map

| Statement | Content | Obligations |
|---|---|---|
| R-13.17/a | The key type `K` satisfies `Hashable & Equatable<K>`; otherwise the type `Map<K, V>` is an error (R-7.26). `V` has no bound. | rejected |
| R-13.17/b | `Map<K, V>` is an `Iterable<Entry<K, V>, i64>`: `for` yields one `Entry` per entry with the public fields `key` and `value`. `new Entry<K, V>(key, value)` creates one of its own. | runtime |
| R-13.17/c | `new Map<K, V>()` is empty. `length()` is the number of entries, `contains(key)` tells whether there is one with this key. | runtime |
| R-13.17/d | `get(key)` borrows the value of the key for reading and returns `null` if the key is missing. If `V` is nullable, a value that is `null` looks the same (R-6.20). | runtime |
| R-13.17/e | `at(key)` returns a mutable borrow of the value: changes made through it are in the map afterwards. | runtime |
| R-13.17/f | If the key is missing, `at(key)` is a program error with the name `IndexError` (R-13.120). | runtime |
| R-13.17/g | `put(key, value)` creates a new entry or replaces the value of an existing key; the old value is released in the process. | runtime |
| R-13.17/h | For an existing key, `put` keeps the key of the map. First the old value is released, then the passed key. (F-91, open) | runtime |
| R-13.17/i | `remove(key)` removes the entry and returns its value as `V?`. If the key is missing, the result is `null` and the map stays as it is. | runtime |
| R-13.17/j | `remove(key)` releases the key of the entry before it returns the value. (F-91, open) | runtime |
| R-13.17/k | Entries are visited in insertion order. `put` with an existing key keeps its position; a key that was removed and inserted again comes last. | runtime |
| R-13.17/l | At the end of the map's lifetime the entries are released from back to front, with `clear()` from front to back. Within each entry the value goes before the key. | runtime |
| R-13.17/m | After `clear()` the map is empty and can still be used; on an empty map it does nothing. | runtime |
| R-13.17/n | If `hash` or `equals` throws an exception in `put`, the passed value is released first and then the passed key. | runtime |
| R-13.17/o | A class that derives from `Map`, even indirectly, has no fields of its own; declaring one is an error (R-13.14). Constants, methods, constructors and imports are allowed. | rejected, runtime |
| R-13.17/p | A class that derives from `Map` may have a destructor. It runs before the entries are released, also in a base class when the constructor of the derived class throws. (F-96, open) | runtime |
| R-13.17/q | If the constructor of a class derived from `Map` throws, the entries already inserted are released as at the end of the lifetime: from back to front, the value before the key. | runtime |
| R-13.17/r | `get`, `at(key)`, `contains` and `put` take constant time on average; `remove` additionally moves at most O(√n) entries in memory on average. | none: no conformance test measures cost |
| R-13.17/s | `contains`, `get`, `at(key)`, `put`, `remove` and `getOrPut` call `hash` once per call, for the passed key. After that they call `equals` only for keys with the same hash value, in the order of the entries, and both happen before any change. | runtime |
| R-13.17/t | Whether `equals` is called on the key in the map or on the one passed, and how often, is not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |
| R-13.17/u | If `hash`, `equals` or the factory of `getOrPut` throws an exception, the map stays as it was, and an owned argument that was already passed is released. | runtime |
| R-13.17/v | If `hash`, `equals` or the factory of `getOrPut` ends with a program error, `finally` blocks and destructors see the map as it was before the call. (F-91, open) | runtime |
| R-13.17/w | If the hash value of a key changes while it is in the map, or if `equals` is not an equivalence, this is not a program error: every operation ends, and every entry is released exactly once. Which keys are found is then unspecified. | runtime |
| R-13.17/x | Two keys are equal if `equals` says so. For `f32` and `f64`, also inside a tuple, the order of `compareTo` applies: all NaN are one key, and so are `-0.0` and `0.0`. | runtime |
| R-13.17/y | A class with a floating-point field decides in its own `equals` which keys are equal. `contains` and `indexOf` of a vector compare by IEEE: they never find NaN, not even inside a tuple, and `-0.0` equals `0.0`. | runtime |
| R-13.17/z | `Maps::from(entries)` returns a new map with the pairs in their order. A later pair with an equal key replaces the value, the position stays that of the first. The type arguments follow from the argument; if it names none, like `[]`, the call is an error (R-4.44). | rejected, runtime |
| R-13.17/aa | If `hash` or `equals` throws in `Maps::from`, first the pair ends at which it happened, then the half-finished map, and last the pairs not yet put in, from back to front. (F-91, open) | runtime |
| R-13.17/ab | Which `at` a call means is decided by the type of the argument (R-7.17), not by whether the map is mutable: with `Map<string, V>`, `m.at(c)` with a cursor `c` returns the entry, also on a mutable map. | runtime |
| R-13.17/ac | The cursor of a `Map` is the position of the entry in the order of insertion, from 0. `at` with a cursor outside 0 to `length() - 1` is a program error (`IndexError`). (F-89, open) | runtime |
| R-13.17/ad | If `K` itself is `i64`, `m.at(x)` means the key and requires a mutable map; on a map that is borrowed only for reading the call is an error (R-5.10). | rejected, runtime |
| R-13.17/ae | If `K` is one of the types `ui64`, `f32` and `f64`, an integer literal fits both the key and the cursor, and `m.at(5)` is ambiguous and therefore an error (R-7.17). With a variable of type `K` or with `cast<ui64>(5)` the key is meant. | rejected, runtime |
| R-13.17/af | If `K` is one of the types `i8`, `i16`, `i32`, `ui8`, `ui16` and `ui32`, `m.at(5)` with a literal means the key: with `i32` it fits exactly, with the others `K` is the more specific type (R-7.17). | runtime |
| R-13.17/ag | `at(key)` borrows the map mutably until the statement ends: two accesses with `at(key)` in one statement are an error (R-5.24). Two accesses with `get` are allowed. | rejected, runtime |

### R-13.18 Set

| Statement | Content | Obligations |
|---|---|---|
| R-13.18/a | The element type `T` satisfies `Hashable & Equatable<T>`; otherwise the type `Set<T>` is an error (R-7.26). | rejected |
| R-13.18/b | `new Set<T>()` is empty. `add(x)` adds a new element, `remove(x)` removes the equal one, `clear()` all of them; `contains(x)` tells whether an equal one is contained, `length()` returns the count. | runtime |
| R-13.18/c | `add`, `remove` and `clear` return nothing (`void`), `contains` returns `bool` and `length` `i64`. `remove` of an element that is missing changes nothing. (F-90, open) | runtime |
| R-13.18/d | A set is visited in insertion order; an element that was removed and added again comes last. | runtime |
| R-13.18/e | `Set<T>` is an `Iterable<T, i64>`. The cursor is the position in the order of insertion, from 0; `at` with a cursor outside 0 to `length() - 1` is a program error (`IndexError`). (F-89, F-90, open) | runtime |
| R-13.18/f | At the end of the set's lifetime the elements are released from back to front, with `clear()` from front to back. | runtime |
| R-13.18/g | If the set already contains an equal element, `add` keeps the existing one in its place, and the passed one is released at once. | runtime |
| R-13.18/h | `Sets::from(items)` returns a new set with the elements in their order; of equal ones the first stays and the later ones are released. The type argument follows from the argument. | runtime |
| R-13.18/i | If `hash` or `equals` throws in `Sets::from`, first the element ends at which it happened, then the half-finished set, and last the elements not yet taken, from back to front. (F-91, open) | runtime |
| R-13.18/j | A class that derives from `Set`, even indirectly, has no fields of its own; declaring one is an error (R-13.14). Methods and constants are allowed. | rejected, runtime |
| R-13.18/k | A class that derives from `Set` may have a destructor. It runs before the elements are released. (F-96, open) | runtime |
| R-13.18/l | `Set<T>` satisfies `Equatable<Set<T>>`: `a == b` is true exactly if both contain the same elements, regardless of insertion order. Two empty sets are equal. | runtime |
| R-13.18/m | `a.intersect(b)` contains the elements of `a` that are also in `b`, `a.subtract(b)` those missing in `b`, both in the order of `a`. `a.unite(b)` contains all of `a`, followed by the additional ones of `b` in their order. | runtime |
| R-13.18/n | `intersect`, `unite` and `subtract` leave both operands as they are, and the result changes independently of them. For equal elements from both operands the result holds the entry from `a`. | runtime |
| R-13.18/o | `intersect`, `unite` and `subtract` require `T : Copyable`; on a set of owned objects they are an error (R-7.26). | rejected |
| R-13.18/p | Several sets can contain the same shared object, also inside a tuple. It is released only when the last entry is removed and no other reference holds it. | runtime |
| R-13.18/q | `contains` and `add` take constant time on average; `remove` additionally moves at most O(√n) elements in memory on average. | none: no conformance test measures cost |
| R-13.18/r | `contains`, `add` and `remove` call `hash` once per call, only for the passed element. | runtime |
| R-13.18/s | Whether and in which order `==`, `intersect`, `unite` and `subtract` call `hash` and `equals` is not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |
| R-13.18/t | If `hash` or `equals` throws, the set stays as it was, and the passed element is released. Equality is that of the keys of `Map`: a set holds at most one NaN and only one of `-0.0` and `0.0`. | runtime |
| R-13.18/u | If `hash` or `equals` throws in the middle of `addAll` (R-13.105), the elements added so far stay in the set. (F-91, open) | runtime |

### R-13.26 Vectors, searching and comparing

| Statement | Content | Obligations |
|---|---|---|
| R-13.26/a | `binarySearch`, `lowerBound`, `upperBound` and `compare` require `T : Comparable<T>`, `sortOrder` requires `K : Comparable<K>`, `equals` requires `T : Equatable<T>`. A call with a type that does not satisfy the bound is an error (R-7.26). `findIndex`, `findLastIndex`, `sortOrderWith` and `permute` need no bound. | rejected |
| R-13.26/b | `Vectors::binarySearch(s, x)` returns, in a slice sorted in ascending order, the position of an element that compares equal to `x`, and `null` if there is none. An empty slice gives `null`. The position counts from the start of the slice passed in. | runtime |
| R-13.26/c | If several elements compare equal to `x`, `binarySearch` returns the position of one of them. Which one is not promised, but the same in all runtimes (R-12.5); `lowerBound` returns the first match. (F-93, open) | runtime |
| R-13.26/d | If the slice is not sorted in ascending order, that is not a program error: `lowerBound` and `upperBound` return some number from 0 to `s.length`, `binarySearch` the position of some match or `null`. (F-93, open) | runtime |
| R-13.26/e | `Vectors::lowerBound(s, x)` returns the first index at which `s[i].compareTo(x) >= 0` holds, and `s.length` if there is none. The element is the receiver, `x` the argument. | runtime |
| R-13.26/f | `Vectors::upperBound(s, x)` returns the first index at which `s[i].compareTo(x) > 0` holds, and `s.length` if there is none. The element is the receiver, `x` the argument. | runtime |
| R-13.26/g | `Vectors::findIndex(s, predicate)` tests the elements in ascending order and returns the smallest index whose element makes the predicate `true`, otherwise `null`. | runtime |
| R-13.26/h | `Vectors::findLastIndex(s, predicate)` tests the elements in descending order and returns the largest index whose element makes the predicate `true`, otherwise `null`. | runtime |
| R-13.26/i | `Vectors::equals(a, b)` is `true` exactly when both slices have the same length and equal elements by `equals` at every position. Two empty slices are equal. | runtime |
| R-13.26/j | For `f32` and `f64`, `Vectors::equals` compares by IEEE: a NaN is equal to no element, not even to a NaN, and `-0.0` is equal to `0.0`. A vector containing a NaN is therefore not equal to itself. (F-86, open) | runtime |
| R-13.26/k | How often `Vectors::equals` calls `equals` is not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |
| R-13.26/l | `Vectors::compare(a, b)` returns the result of `a.compareTo(b)`, unchanged for a class of the program. For primitive types, `string` and tuples it is negative, 0 or positive by R-13.7: NaN comes after all numbers, two NaN are equal, `-0.0` is equal to `0.0`. | runtime |
| R-13.26/m | For `binarySearch`, `lowerBound` and `upperBound`, `compareTo` decides (R-13.7): in a slice of `f64` a NaN is found after all numbers, and `-0.0` matches a `0.0`. | runtime |
| R-13.26/n | For types that satisfy `Comparable` by themselves (numeric types, `char`, `string`, `byte`, tuples of these), `Vectors::compare` returns exactly −1, 0 or 1. (F-86, open) | runtime |
| R-13.26/o | `Vectors::sortOrder(keys, false)` returns the positions 0 to n − 1 in the order of a stable ascending sort by `keys`, back to front: successive `pop()` calls give the position of the smallest key first, and for equal keys the smaller position first. Sorting uses `compareTo`, so NaN comes at the end of the sequence. An empty slice gives an empty vector. | runtime |
| R-13.26/p | With `descending = true`, successive `pop()` calls give the position of the largest key first. Even then the smaller position comes first for equal keys. | runtime |
| R-13.26/q | `Vectors::sortOrderWith(n, cmp, descending)` returns the same kind of vector as `sortOrder`, ordered by `cmp`, which receives two positions from 0 to n − 1, stable in both directions. `n = 0` gives an empty vector. | runtime |
| R-13.26/r | A negative `n` counts as 0 in `sortOrderWith`: the result is an empty vector, and `cmp` is not called. (F-93, open) | runtime |
| R-13.26/s | The calls of `compareTo` and `cmp` in `sortOrder` and `sortOrderWith` are not promised, but the same in all runtimes (R-12.5). Also in descending order every result of `cmp` is valid, also `i32::MIN`. (F-87, open) | runtime |
| R-13.26/t | `Vectors::permute(mut v, order)` rearranges `v` in place: afterwards `v[i]` is the former `v[order[i]]`. No element is released. An empty vector with an empty `order` stays empty. | runtime |
| R-13.26/u | If `order` is not a permutation of 0 to `v.length` − 1, `permute` is a program error (`FailError`): with a duplicate, a negative or a too large position and with a length other than that of `v`. The error comes before `v` changes. | runtime |
| R-13.26/v | `lowerBound` and `upperBound` count from the start of the slice passed in; for an empty one both return 0. The elements that compare equal to `x` are exactly those from `lowerBound(s, x)` up to but not including `upperBound(s, x)`; if `x` is missing, both return the same insertion point. | runtime |
| R-13.26/w | The number and order of the calls of `compareTo` in `binarySearch`, `lowerBound` and `upperBound` are not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |
| R-13.26/x | `lowerBound` and `upperBound` need logarithmically many comparisons. | none: no conformance test measures cost |
| R-13.26/y | `findIndex` and `findLastIndex` call the predicate exactly once per visited element and stop at the first `true`. The indices count from the start of the slice passed in. For an empty slice the result is `null` without running the predicate. | runtime |

### R-13.27 Mutating algorithms

| Statement | Content | Obligations |
|---|---|---|
| R-13.27/a | `Vectors::reverse(mut v)` reverses the order of the elements in place. An empty vector and one with a single element stay unchanged. | runtime |
| R-13.27/b | `Vectors::retain(mut v, keep)` keeps exactly the elements for which `keep` returns `true`, in their order; the length is then their number. `keep` runs once per element, from front to back, and never for an empty vector. | runtime |
| R-13.27/c | `Vectors::dedup(mut v)` leaves one element of each group of consecutive equal elements. Equal elements with a different one between them stay. | runtime |
| R-13.27/d | `dedup` compares each element from the second on with the last one kept; if they are equal, the current one is dropped, so the first of a group stays. Which of the two is the receiver of `equals` is not promised, but the same in all runtimes (R-12.5). (F-93, open) | runtime |
| R-13.27/e | Consecutive NaN are no duplicates for `dedup`, because `equals` compares `f32` and `f64` by IEEE; `-0.0` and `0.0` are. (F-86, open) | runtime |
| R-13.27/f | `retain` releases a dropped element at once, before the next call of `keep`. | runtime |
| R-13.27/g | `dedup` releases a dropped element at once, before the next call of `equals`. | runtime |
| R-13.27/h | `reverse`, `retain` and `dedup` work with every element type, also with objects the vector owns alone. Reversing and closing up release no kept element. | runtime |
| R-13.27/i | `reverse`, `retain` and `dedup` take time proportional to the length. | none: no conformance test measures cost |
| R-13.27/j | If `keep` throws in `retain`, the vector afterwards contains the elements kept so far, the current one and all not yet visited, in their previous order. Those already dropped are released. | runtime |
| R-13.27/k | If `equals` throws in `dedup`, the vector afterwards contains the elements kept so far, the current one and all not yet visited, in their previous order. Those already dropped are released. | runtime |
| R-13.27/l | `retain` and `dedup` take only a vector `mut T[]`. A slice (`mut v[a..b]`) or a fixed array in this place is an error (R-4.31). | rejected |
| R-13.27/m | `reverse` and `permute` also take only a vector `mut T[]`, although they change no length: a slice or a fixed array is an error (R-4.31). | rejected |
| R-13.27/n | `dedup` requires `T : Equatable<T>`; a call with an element type that does not satisfy it is an error (R-7.26). `reverse` and `retain` have no bound. | rejected |

### R-13.28 Math, constants and rounding

| Statement | Content | Obligations |
|---|---|---|
| R-13.28/a | `Math` has only static members. `new Math()` and a class derived from it are errors (R-13.1). | rejected |
| R-13.28/b | `Math::PI` and `Math::E` are constants of type `f64` with the `f64` values nearest to π and e; their texts are `3.141592653589793` and `2.718281828459045`. | runtime |
| R-13.28/c | `sqrt`, `floor`, `ceil`, `trunc` and `round` take an `f64` and return an `f64`. An argument of type `i32` or `f32` is converted, one of type `i64` is an error (R-4.6). | rejected, runtime |
| R-13.28/d | `sqrt(x)` is the square root, correctly rounded as in IEEE 754, also for `f64::MAX` and the smallest positive value. | runtime |
| R-13.28/e | `sqrt(x)` is NaN for every finite `x < 0`. The root of −0 is −0, of 0 it is 0, of +∞ it is +∞ and of NaN it is NaN. | runtime |
| R-13.28/f | `sqrt(-∞)` is NaN; the sentence that ±∞ stays ±∞ means only the four rounding functions. | runtime |
| R-13.28/g | `floor(x)` is the largest integer that is not greater than `x`, so −3 for −2.5. | runtime |
| R-13.28/h | `ceil(x)` is the smallest integer that is not less than `x`, so −2 for −2.5. | runtime |
| R-13.28/i | `trunc(x)` is the integer part of `x` towards zero: 2 for 2.6 and −2 for −2.6. | runtime |
| R-13.28/j | `round(x)` is the nearest integer; exactly in the middle it rounds away from zero (0.5 becomes 1, 2.5 becomes 3, −2.5 becomes −3). | runtime |
| R-13.28/k | `floor`, `ceil`, `trunc` and `round` return the exact value also at the edge of precision: `round(0.49999999999999994)` is 0, `round(2251799813685249.5)` is 2251799813685250, and a value that is already an integer stays as it is, also `f64::MAX` and `f64::MIN`. | runtime |
| R-13.28/l | For `floor`, `ceil`, `trunc` and `round` NaN stays NaN, ±∞ stays ±∞, and ±0 stays ±0 with its sign. | runtime |
| R-13.28/m | A negative value that `ceil`, `trunc` or `round` rounds to zero gives −0; a positive value that `floor`, `trunc` or `round` rounds to zero gives 0. | runtime |
| R-13.28/n | The functions of `cres.math` in section 12 return the same in debug and release mode; for `powInt` and `gcd` (R-13.101) R-4.14 applies on overflow. | runtime |

### R-13.29 clamp

| Statement | Content | Obligations |
|---|---|---|
| R-13.29/a | `clamp(x, lo, hi)` with `lo <= hi` returns `lo` for `x < lo`, `hi` for `x > hi` and otherwise `x`. This also holds for ±∞ as `x` or as a bound and for `lo == hi`. | runtime |
| R-13.29/b | 0 and −0 count as equal: `clamp(-0.0, 0.0, 1.0)` returns `x`, so −0, and a call with `lo` 0 and `hi` −0 is valid and returns the bound with its sign. | runtime |
| R-13.29/c | If `lo` is greater than `hi`, the call is a program error (`FailError`) in both modes. | runtime |
| R-13.29/d | If `lo` or `hi` is NaN, the call is a program error (`FailError`), also if `x` is NaN. | runtime |
| R-13.29/e | If only `x` is NaN, the result is NaN. | runtime |
| R-13.29/f | The message names `FailError`; the rest of its wording is not fixed. (F-84, open) | none: the wording is left open, so no test can refute it |

### R-13.30 Text

| Statement | Content | Obligations |
|---|---|---|
| R-13.30/a | `lines(s)` splits `s` at each `\n`; a `\r` immediately before that `\n` is dropped, of several only the last. | runtime |
| R-13.30/b | No other character separates lines: a `\r` without a following `\n`, also at the end, and U+0085, U+2028, U+000C and `\0` stay in the line. | runtime |
| R-13.30/c | `lines` keeps empty lines; a `\n` at the end of `s` does not create another one. So `"\n"` gives one empty line, `"\n\n"` two. | runtime |
| R-13.30/d | `lines("")` is an empty vector. | runtime |
| R-13.30/e | `removePrefix(s, prefix)` returns `s` without `prefix` at the beginning, removed once; if `s` does not start with `prefix` or `prefix` is empty, the result is `s`. | runtime |
| R-13.30/f | `removeSuffix(s, suffix)` returns `s` without `suffix` at the end, removed once; if `s` does not end with `suffix` or `suffix` is empty, the result is `s`. | runtime |
| R-13.30/g | `repeat(s, n)` joins `n` copies of `s`; with `n` equal to 0 the result is `""`, with an empty `s` for every `n >= 0`, also `i64::MAX`. | runtime |
| R-13.30/h | `repeat(s, n)` with a non-empty `s` and `n < 0` is a program error (`FailError`) in both modes. | runtime |
| R-13.30/i | `repeat("", n)` with `n < 0` is a program error (`FailError`) as well. (F-79, open) | runtime |
| R-13.30/j | `splitLimit(s, sep, limit)` splits `s` from the left at `sep` into at most `limit` parts; the last part contains the rest with all further `sep`. | runtime |
| R-13.30/k | `splitLimit` with `limit` equal to 1 and a non-empty `sep` returns `[s]`. If there are fewer parts than `limit`, it returns all of them, also with `limit` equal to `i64::MAX`. | runtime |
| R-13.30/l | `splitLimit` keeps empty parts at the beginning, in the middle and at the end; for `s` equal to `""` the result is a vector with one empty part. | runtime |
| R-13.30/m | `splitLimit` with `limit < 1` and `splitLimit` with an empty `sep` and `limit` greater than 1 are a program error (`FailError`) in both modes. | runtime |
| R-13.30/n | `splitLimit` with an empty `sep` is a program error (`FailError`) also with `limit` equal to 1. (F-79, open) | runtime |
| R-13.30/o | `lines` and `splitLimit` return a new vector on every call: what the program changes in one result is not seen by a second call with the same arguments. | runtime |

### R-13.32 Deque

| Statement | Content | Obligations |
|---|---|---|
| R-13.32/a | `new Deque<T>()` is empty. `length()` is the number of elements, `isEmpty()` tells whether it is 0; after `clear()` the deque is empty and can still be used. | runtime |
| R-13.32/b | `pushBack(x)` appends `x` at the back, `pushFront(x)` at the front. Iteration goes from front to back: what `pushFront` inserted comes before the older elements. | runtime |
| R-13.32/c | `popBack()` removes and returns the element at the back, `popFront()` the one at the front, no matter from which side the elements came. | runtime |
| R-13.32/d | `popBack()` and `popFront()` on an empty deque are a program error (`IndexError`). | runtime |
| R-13.32/e | `front()` and `back()` borrow the element at the front and at the back and return `null` for an empty deque. If `T` is nullable, an element that is `null` looks the same (R-6.20). | runtime |
| R-13.32/f | `clear()` and the end of the deque release the elements from front to back, no matter from which side they came. | runtime |
| R-13.32/g | `Deque<T>` is an `Iterable<T, i64>`: it fits a parameter of this type, and `for` and the methods of the mixin run from front to back. | runtime |
| R-13.32/h | The elements are moved: `Deque` works for every element type, also for owned objects, and `popBack` and `popFront` hand ownership to the caller. | runtime |
| R-13.32/i | The cursor is the index from the front, starting at 0; after `pushFront` the new element is at position 0. `at` with a cursor outside 0 to `length() - 1` is a program error (`IndexError`). | runtime |
| R-13.32/j | `at` with a cursor outside 0 to `length() - 1` is a program error (`IndexError`); which number the message names is not laid down. (F-84, open) | runtime |
| R-13.32/k | `done` and `next` take only cursors returned by `begin` or `next`; what they do with other values is not promised. (F-89, open) | runtime |
| R-13.32/l | `pushFront`, `popFront`, `pushBack` and `popBack` take constant time on average over many calls. | none: no conformance test measures cost |

### R-13.33 getOrPut

| Statement | Content | Obligations |
|---|---|---|
| R-13.33/a | If the key is present, `getOrPut(key, factory)` returns a borrow of its value and does not call `factory`, even if the value is `null`. | runtime |
| R-13.33/b | If the key is missing, `getOrPut` calls the factory once, inserts its value under the key and returns a borrow of it. The new entry comes last in insertion order (R-13.17). | runtime |
| R-13.33/c | The result is a mutable borrow: changes through `ref mut`, as a `mut` argument or with a `mut` method are in the map afterwards. The call itself is not the target of an assignment (R-8.19). | rejected, runtime |
| R-13.33/d | `getOrPut` also works with owned objects as keys: a new key goes into the map. If an equal one is already there, it stays, and the passed one is released with the call. | runtime |
| R-13.33/e | `getOrPut` is a `mut` method: on a map borrowed only for reading the call is an error (R-5.10), and so is a factory that reads the map. If it reads the map through another `shared` holder, this is a `BorrowError`. | rejected, runtime |

### R-13.37 Transcendental functions

| Statement | Content | Obligations |
|---|---|---|
| R-13.37/a | `Math::pow(x, y)`, `Math::exp(x)`, `Math::log(x)`, `Math::sin(x)`, `Math::cos(x)` and `Math::tan(x)` take `f64` and return as `f64` an approximation of `x` to the power `y`, e to the power `x`, the natural logarithm, and the sine, cosine and tangent of `x` in radians. | runtime |
| R-13.37/b | The results may differ between platforms and are not bit-identical. | none: a permission, which no program can refute |
| R-13.37/c | On one platform the same call with the same arguments always returns the same value. | runtime |
| R-13.37/d | On one platform debug and release mode compute the same. | none: the value depends on the platform, so no test can name it; comparing the modes takes a tool |
| R-13.37/e | The special cases follow Annex F of the C standard: `pow(x, 0)` and `pow(1, y)` are 1, also with NaN, `log(0)` is −∞, `log(x)` with `x < 0` and `sin`, `cos`, `tan` of ±∞ are NaN. An overflow gives ±∞, and none of the functions throws or causes a program error. (F-78, open) | runtime |
| R-13.37/f | How accurate a result is that does not fall under R-13.37/e is not promised. (F-78, open) | none: no program can distinguish it |

### R-13.38 Counting

| Statement | Content | Obligations |
|---|---|---|
| R-13.38/a | `Vectors::count(s, x)` returns how many elements of the slice are equal to `x` by `equals`. An empty slice and a value that does not occur give 0. | runtime |
| R-13.38/b | `count` requires `T : Equatable<T>`; a call with a type that does not satisfy it is an error (R-7.26). | rejected |
| R-13.38/c | `count` compares `f32` and `f64` by IEEE: the number of occurrences of NaN is always 0, and `-0.0` counts as `0.0`. (F-86, open) | runtime |
| R-13.38/d | How `count` calls `equals` is not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |

### R-13.39 Predicates

| Statement | Content | Obligations |
|---|---|---|
| R-13.39/a | `Vectors::any(s, predicate)` is `true` if the predicate is true for at least one element. It tests the elements from the front and stops at the first one for which it is true. | runtime |
| R-13.39/b | `Vectors::all(s, predicate)` is `true` if the predicate is true for every element. It tests the elements from the front and stops at the first one for which it is false. | runtime |
| R-13.39/c | `Vectors::none(s, predicate)` is `true` if the predicate is true for no element. It tests the elements from the front and stops at the first one for which it is true. | runtime |
| R-13.39/d | For an empty slice `any` returns `false`, `all` returns `true` and `none` returns `true`, whatever the predicate. | runtime |

### R-13.40 Text helpers

| Statement | Content | Obligations |
|---|---|---|
| R-13.40/a | `isBlank(s)` is true if `s` is empty or consists only of white space as for `trim()`, also of U+00A0; otherwise it is false, also for U+200B and `\0`. | runtime |
| R-13.40/b | `substringBefore(s, delimiter)` returns the part of `s` before the first occurrence of `delimiter`; if `delimiter` is missing, the result is `s`. | runtime |
| R-13.40/c | `substringAfter(s, delimiter)` returns the part of `s` after the first occurrence of `delimiter`; if `delimiter` is missing, the result is `""`. | runtime |
| R-13.40/d | `capitalize(s)` with a letter at the beginning returns it in upper case and all further letters in lower case; `capitalize("")` is `""`. | runtime |
| R-13.40/e | At the beginning `capitalize` changes only the first character: if it is not a letter, it stays, and the rest becomes lower case (`"1ABC"` becomes `"1abc"`). (F-77, open) | runtime |
| R-13.40/f | `capitalize` converts the first character like `toUpper()` of `string`, with the full mapping and not to title case: `"ßa"` becomes `"SSa"`. (F-77, open) | runtime |
| R-13.40/g | `capitalize` puts the rest in lower case on its own, without looking at the first character: `"ΑΣ"` becomes `"Ασ"`, `"ΑΒΣ"` becomes `"Αβς"`. (F-77, open) | runtime |
| R-13.40/h | `toUpperCase(s)` and `toLowerCase(s)` convert every letter with a mapping to one character into its upper or lower case form; all other characters stay, and `""` stays empty. | runtime |
| R-13.40/i | `toUpperCase(s)` is `s.toUpper()` and `toLowerCase(s)` is `s.toLower()`, with the full mapping (R-13.13): `toUpperCase("straße")` is `"STRASSE"`. (F-77, open) | runtime |
| R-13.40/j | `substringBefore` and `substringAfter` with an empty `delimiter` are a program error (`FailError`) in both modes. | runtime |

### R-13.41 Additions to Math

| Statement | Content | Obligations |
|---|---|---|
| R-13.41/a | `log10(x)` is the logarithm to base 10: about 3 for 1000 and about −2 for 0.01. | runtime |
| R-13.41/b | `hypot(x, y)` is the root of `x² + y²`, whatever signs the arguments have. | runtime |
| R-13.41/c | `hypot` does not overflow in intermediate values: `hypot(1.0e200, 1.0e200)` is finite. If an argument is ±∞, the result is +∞, also beside NaN. (F-78, open) | runtime |
| R-13.41/d | `atan2(y, x)` takes `y` first and then `x` and returns the angle of the point (`x`, `y`) to the x-axis in radians, between −π and π and in the right quadrant. | runtime |
| R-13.41/e | On the y-axis (`x` equal to 0) `atan2(y, x)` is about π/2 for `y > 0` and about −π/2 for `y < 0`. | runtime |
| R-13.41/f | With ±0, ±∞ and NaN `atan2` follows IEEE 754, section 9.2: `atan2(0.0, 0.0)` is 0, `atan2(0.0, -1.0)` is about π and `atan2(-0.0, -1.0)` about −π. (F-78, open) | runtime |
| R-13.41/g | `sinh(x)`, `cosh(x)` and `tanh(x)` are the hyperbolic sine, cosine and tangent of `x`. | runtime |
| R-13.41/h | The special cases of `log10`, `sinh`, `cosh` and `tanh` follow Annex F of the C standard: `log10(0)` is −∞, `log10(x)` with `x < 0` is NaN, `tanh(±∞)` is ±1, and an overflow gives ±∞. None of the functions throws or causes a program error. (F-78, open) | runtime |
| R-13.41/i | `toDegrees(x)` is exactly the value of `x * 180 / PI`, computed from left to right in `f64`, on every platform. | runtime |
| R-13.41/j | `toRadians(x)` is exactly the value of `x * PI / 180`, computed from left to right in `f64`, on every platform. | runtime |
| R-13.41/k | For `toDegrees` and `toRadians` the formula also holds at the edges: NaN stays NaN, ±∞ stays ±∞, ±0 stays ±0, and if the product overflows, the result is ±∞. | runtime |
| R-13.41/l | The results of `log10`, `hypot`, `atan2`, `sinh`, `cosh` and `tanh` may differ between platforms and are not bit-identical. | none: a permission, which no program can refute |

### R-13.42 Iter: helpers with eager evaluation

| Statement | Content | Obligations |
|---|---|---|
| R-13.42/a | The results of `filter`, `take` and `chain` share the elements with the source: they are the same objects (`same`), and they live on when the source ends. | runtime |
| R-13.42/b | The source is `Slice<shared T>`. A vector that owns its objects alone (`Box[]`) is no source; the call is an error (R-4.31). | rejected |
| R-13.42/c | `map`, `filter`, `take`, `flatMap` and `chain` always return a new vector, even if it contains all elements of the source: a later change of one does not change the other. The lambdas run during the call, not when the result is read. | runtime |
| R-13.42/d | In front of primitive values and `string`, `shared` means nothing: an `i64[]` or `string[]` is a source for `Slice<shared T>`, and the result contains the values. | runtime |
| R-13.42/e | In front of the other copyable types (R-5.26) as well, that is tuples, `T?` and enums without data, `shared` changes nothing: an `(i64, string)[]` is a source for `Slice<shared T>`. | runtime |
| R-13.42/f | A lambda `(i64 x) => x + 1` fits `Func<shared i64, shared i64>`, because `shared` changes nothing before a copyable type. A function value of type `Func<i64, i64>` does not fit: the two function types are different (R-4.43, R-10.14). | rejected, runtime |
| R-13.42/g | `Iter::map(source, f)` returns the result of `f` for each element of the source, in the same order and number; the type of the result may be a different one. An empty source gives an empty vector. | runtime |
| R-13.42/h | `Iter::filter(source, p)` returns the elements for which `p` is true, in their order, and an empty vector if there is none. | runtime |
| R-13.42/i | `Iter::take(source, n)` returns the first `n` elements, all of them if the source has fewer (also with `i64::MAX`), and none for `n = 0` and a negative `n`. | runtime |
| R-13.42/j | `Iter::flatMap(source, f)` concatenates the vectors `shared U[]` that `f` returns for the elements, in the order of the source. An empty vector contributes nothing. | runtime |
| R-13.42/k | `Iter::chain(source, second)` returns the elements of `source`, then those of `second`. Either source may be empty. | runtime |
| R-13.42/l | `map`, `filter` and `flatMap` call `f` or `p` exactly once per element, in the order of the source. (F-88, open) | runtime |

### R-13.58 Base64

| Statement | Content | Obligations |
|---|---|---|
| R-13.58/a | `EncodingException` is a `FormatException` with the public field `position` of type `i64`; its constructor takes the message and the position. | runtime |
| R-13.58/b | `Base64::encode` returns the standard alphabet of RFC 4648 (with `+` and `/`) and pads the last group to four characters with `=`; without bytes the result is `""`. | runtime |
| R-13.58/c | `Base64::encodeUrl` returns the URL alphabet, with `-` and `_` instead of `+` and `/`. | runtime |
| R-13.58/d | `Base64::encodeUrl` does not pad: one byte gives two characters, two bytes give three. | runtime |
| R-13.58/e | `Base64::decode` returns the same bytes from the result of `encode`, and `Base64::decodeUrl` from that of `encodeUrl`; from `""` an empty vector. | runtime |
| R-13.58/f | `Base64::decode` rejects with an exception what `encode` does not produce: white space and line breaks, `-` and `_`, every other foreign character, missing, incomplete or surplus padding, `=` in the middle and text after the padding. | runtime |
| R-13.58/g | `Base64::decodeUrl` rejects with an exception white space, `+` and `/`, every other foreign character, `=` in the middle and a last group of only one character. | runtime |
| R-13.58/h | Both decoders reject a last group whose surplus bits are not zero (`"Zh=="`, `"Zm9="`, with `decodeUrl` also `"Zh"`). | runtime |
| R-13.58/i | `Base64::decodeUrl` accepts a text without padding and with complete padding: `"Zg"` and `"Zg=="` give the same byte. | runtime |
| R-13.58/j | `Base64::decodeUrl` rejects every other number of `=`: `"Zg="` and `"Zm9v="` are an `EncodingException`. (F-76, open) | runtime |
| R-13.58/k | The exception of both decoders is an `EncodingException`. `position` is the place of the foreign character, of the misplaced `=` or of the character with the surplus bits; for an incomplete last group it is `text.length`, even if its last character carries surplus bits. Otherwise, of several errors the smallest position counts. (F-76, open) | runtime |
| R-13.58/l | The wording of `message` of an `EncodingException` thrown by the library is not fixed. (F-84, open) | none: the wording is left open, so no test can refute it |

### R-13.59 Hex

| Statement | Content | Obligations |
|---|---|---|
| R-13.59/a | `Hex::encode` returns exactly two hex digits per byte, the higher one first and with lower-case letters; without bytes the result is `""`. | runtime |
| R-13.59/b | `Hex::decode` reads two hex digits each as one byte and accepts upper-case and lower-case letters, also mixed; `""` becomes an empty vector. | runtime |
| R-13.59/c | If the text contains a character that is not a hex digit, `Hex::decode` throws an `EncodingException` whose `position` is the place of that character, of the first one if there are several. This also holds if the number of characters is odd: `"00g"` reports 2. | runtime |
| R-13.59/d | Hex digits are only `0` to `9`, `a` to `f` and `A` to `F`: white space, an `x` as in `0x00`, `\0` and digits outside ASCII are rejected. | runtime |
| R-13.59/e | If all characters are hex digits and their number is odd, `Hex::decode` throws an `EncodingException` with `text.length` as `position`: `"abc"` reports 3. | runtime |
| R-13.59/f | `Hex::encode` returns `string` and `Hex::decode` returns `byte[]`; neither method is `nodiscard`. (F-90, open) | accepted |

### R-13.60 UTF-16

| Statement | Content | Obligations |
|---|---|---|
| R-13.60/a | `Utf16::encode(text, bigEndian)` returns two bytes per code unit of `text`, with `true` the high one first, with `false` the low one. A character above U+FFFF gives two units, the high surrogate first. | runtime |
| R-13.60/b | `Utf16::decode(data, bigEndian)` reads bytes in the same order back as text; without bytes the result is `""`. | runtime |
| R-13.60/c | `Utf16::units(text)` returns the code units of `text` as `ui16[]`, and `Utf16::fromUnits` returns the text from them. | runtime |
| R-13.60/d | `Utf16::decode` throws an `EncodingException` for an odd number of bytes, `decode` and `fromUnits` throw one for a high surrogate without a following low one and for a single low surrogate. | runtime |
| R-13.60/e | For a surrogate without its partner `position` is the place of its unit, counted in units for `fromUnits` and in bytes for `decode`: `[0x41, 0xDC00]` reports 1, the same units as bytes report 2. | runtime |
| R-13.60/f | For an odd number of bytes `position` is the place of the last byte, if there is no error before it. (F-76, open) | runtime |
| R-13.60/g | If the input of `decode` or `fromUnits` contains several errors, the one with the smallest `position` counts. (F-76, open) | runtime |
| R-13.60/h | `Utf16` writes no BOM and removes none: at the beginning of the input it is the character U+FEFF. | runtime |
| R-13.60/i | `Utf16::encode` returns `byte[]`, `Utf16::decode` and `Utf16::fromUnits` return `string`; no method of `Utf16` is `nodiscard`. (F-90, open) | accepted |

### R-13.61 Views

| Statement | Content | Obligations |
|---|---|---|
| R-13.61/a | `Iter::chunked(source, size)` splits the source into consecutive chunks of `size` elements; only the last may be shorter. If `size` is at least the length, there is one chunk with all elements; an empty source gives none. | runtime |
| R-13.61/b | `Iter::windowed(source, size, step)` returns the windows of exactly `size` elements that start at 0, `step`, 2 · `step`, … and lie completely in the source. `step` may be larger than `size`; a source shorter than `size` gives none. `i64::MAX` is allowed for both and does not overflow. | runtime |
| R-13.61/c | `Iter::zip(first, second)` returns the pairs of the elements at the same index, as many as the shorter source has elements, whichever of the two it is. If one is empty, the result is empty. | runtime |
| R-13.61/d | Chunks, windows and pairs share the elements with the source (`shared T`): they are the same objects, even if one appears in several windows. | runtime |
| R-13.61/e | The results have the type with `shared` for copyable element types as well: `i64[][] c = Iter::chunked(n, 2);` and `(i64, string)[] z = Iter::zip(n, w);` are errors (R-4.31). | rejected |
| R-13.61/f | A `size` or `step` below 1 is a program error (`FailError`) in `chunked` and `windowed`, even if the source is empty or shorter than `size`. | runtime |

### R-13.98 string, StringView, StringBuilder

| Statement | Content | Obligations |
|---|---|---|
| R-13.98/a | `string.lastIndexOf(part)` gives the position of the last occurrence of `part`, counted in characters, and `null` if there is none. The empty text is found at `length`, so at 0 in the empty text. | runtime |
| R-13.98/b | `string.lastIndexOf(part, start)` gives the last occurrence that begins at or before `start`; it may end after `start`. If there is none, the result is `null`; the empty text is found at `start`. | runtime |
| R-13.98/c | `string.lastIndexOf(part, start)` allows every `start` from 0 up to and including `length`. Any other value is an `IndexError`, even if `part` is empty or does not occur. | runtime |
| R-13.98/d | `string.trimStart()` drops the whitespace at the start, `string.trimEnd()` that at the end; the other end stays. Whitespace is the same as for `trim()`: every character with `isWhitespace()`, U+00A0 too, but not U+200B. | runtime |
| R-13.98/e | `string.isEmpty()` is true exactly when `length` is 0; a text of one space or one NUL character is not empty. | runtime |
| R-13.98/f | `string.chars()` gives the characters of the text in their order as a new `char[]`, one element per character. A change to the vector does not change the text. | runtime |
| R-13.98/g | `string.equalsIgnoreCase(other)` is true exactly when both texts have the same number of characters and the two characters at each position are equal after `char.toLower()`. The simple mapping applies, without language rules and without normalization: `ß` is not `SS`, `Σ` is not `ς`, but the Kelvin sign U+212A is `k`. | runtime |
| R-13.98/h | `string.compareIgnoreCase(other)` gives −1, 0 or 1 by the first pair of characters that differ after `toLower()`, compared by their scalar value. If one text is an initial part of the other, it is smaller. | runtime |
| R-13.98/i | `StringView.isEmpty()` is true exactly when the view has no character. `StringView.contains(part)` is true exactly when `part` occurs entirely within the view; text before and after it does not count, and the empty text always occurs. | runtime |
| R-13.98/j | `StringView.indexOf(part, start)` searches the view from position `start` and gives the position of the first occurrence or `null`. `start` and the result count from the start of the view; the empty text is found at `start`. | runtime |
| R-13.98/k | For `StringView.indexOf(part, start)`, a `start` outside 0 up to and including the length of the view is an `IndexError`, even if the source text still has characters there. | runtime |
| R-13.98/l | `StringView.lastIndexOf(part)` gives the position of the last occurrence within the view, counted from its start, or `null`. The empty text is found at the length of the view. | runtime |
| R-13.98/m | `StringView.trimStart()` drops the whitespace at the start of the view, the same as `string.trimStart()`; the end stays. | runtime |
| R-13.98/n | The result of `StringView.trimStart()` is a `StringView` on the same source text, as for `trim()` and `trimEnd()` (R-13.148). (F-90, open) | runtime |
| R-13.98/o | `StringBuilder.isEmpty()` is true exactly when `length()` is 0: at the beginning, after appending only empty texts, and after `truncate(0)` or `clear()`. | runtime |
| R-13.98/p | `StringBuilder.appendInt(n)` and `appendFloat(x)` append the text of `n.toString()` and `x.toString()` at the end; what is already there stays (details in R-13.108). | runtime |
| R-13.98/q | `appendInt` and `appendFloat` are `mut` methods like `append`: through a reading borrow the call is an error by R-5.10. (F-90, open) | rejected |
| R-13.98/r | `StringBuilder.truncate(length)` keeps the first `length` characters and removes the rest; it counts characters, not bytes. With `length()` it changes nothing, with 0 the empty text remains, and appending continues afterwards. | runtime |
| R-13.98/s | `StringBuilder.truncate(length)` with a `length` below 0 or above `length()` is an `IndexError`. | runtime |
| R-13.98/t | `StringBuilder.truncate` is a `mut` method: through a reading borrow the call is an error by R-5.10. | rejected |
| R-13.98/u | `StringBuilder.isEmpty()` is `nodiscard` like `length()` and `toString()`: `discard b.isEmpty();` is an error by R-8.15. (F-90, open) | rejected |

### R-13.99 Vectors

| Statement | Content | Obligations |
|---|---|---|
| R-13.99/a | `T[].isEmpty()` is true exactly when `length` is 0, and works for every element type. | runtime |
| R-13.99/b | `T[].lastIndexOf(x)` gives the position of the last element equal to `x`, and `null` if none is equal, also for the empty vector. Equal means the same as for `indexOf`: by `equals` of the element type, for `shared P` by `equals` of `P` and not by identity. | runtime |
| R-13.99/c | `T[].lastIndexOf` requires `T : Equatable<T>`: if the element type does not satisfy the bound, the call is an error by R-7.26. | rejected |
| R-13.99/d | How often and on which element `lastIndexOf` calls `equals` is not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |
| R-13.99/e | For `f32` and `f64`, `lastIndexOf` compares by IEEE 754 like `==`, `contains` and `indexOf` (R-13.17): a NaN is never found, and `0.0` finds `-0.0`. (F-86, open) | runtime |
| R-13.99/f | `T[].append(other)` moves all elements of `other` in their order to the end of the receiver, also into an empty vector and from an empty one. It works for every element type, including owned objects and vectors. | runtime |
| R-13.99/g | `append` takes over `other` (`own T[]`): a variable passed to it is moved afterwards, and reading it is an error by R-5.3. Passing the receiver itself is an error as well. | rejected |
| R-13.99/h | `T[].reserve(capacity)` changes neither length nor elements, whether `capacity` is 0, smaller or larger than the length. More than the machine can provide has no effect and is not a program fault. | runtime |
| R-13.99/i | `T[].reserve` with a negative `capacity` throws an `ArgumentException`; the vector stays as it was. | runtime |
| R-13.99/j | `T[].swap(i, j)` exchanges the elements at `i` and `j`, for every element type and in either order of the two positions. With `i == j` it changes nothing. | runtime |
| R-13.99/k | `T[].swap(i, j)` is an `IndexError` if `i` or `j` is below 0 or not below `length`, even if both are equal. | runtime |
| R-13.99/l | `append`, `reserve` and `swap` are `mut` methods: through a reading borrow the call is an error by R-5.10. | rejected |
| R-13.99/m | A vector has no method `slice`: `v.slice(0, 1)` is an error by R-7.1. A section is written `v[a..b]` (R-4.30). | rejected |

### R-13.100 Copying elements; Vectors

| Statement | Content | Obligations |
|---|---|---|
| R-13.100/a | `T[].addAll(other)` appends copies of the elements of `other` in their order; `other` is a vector, a section or a fixed array and stays unchanged. It works for every copyable element type: primitive values, `string`, `T?`, copyable tuples and `shared` elements. | runtime |
| R-13.100/b | For `shared` elements the copy is the reference: after `addAll` both vectors share the same objects. | runtime |
| R-13.100/c | If the element type is not copyable, such as an owned class or a vector, `addAll` is an error by R-7.26. | rejected |
| R-13.100/d | In a generic body, `addAll` on a `T[]` is only allowed if `T` carries the bound `Copyable`, from the class or from a `where` clause; otherwise the call is an error by R-7.26. | rejected, runtime |
| R-13.100/e | `other` must be neither the receiver itself nor a section of it: `v.addAll(v[0..1])` is an error by R-5.10. If a section is one of the receiver only at run time, through a second `shared` reference to the same object, the call is a `BorrowError` (chapter 5). | rejected, runtime |
| R-13.100/f | `T[].addAll` is a `mut` method: through a reading borrow the call is an error by R-5.10. | rejected |
| R-13.100/g | If `other` is at run time the same vector as the receiver, reached through a second `shared` reference, `addAll` appends the elements that the vector had before the call. (F-92, open) | runtime |
| R-13.100/h | `Vectors::minIndex(s)` and `Vectors::maxIndex(s)` give the position of the smallest and of the largest element by `compareTo`, counted from the start of `s`. On a tie it is the smallest position, for an empty section `null`; the elements need not be copyable. | runtime |
| R-13.100/i | `Vectors::minIndex` and `Vectors::maxIndex` require `T : Comparable<T>`; otherwise the call is an error by R-7.26. | rejected |
| R-13.100/j | With NaN too, `minIndex` and `maxIndex` follow the order of `compareTo` (R-13.7): NaN is larger than every number, and `-0.0` and `0.0` are equal. (F-86, open) | runtime |
| R-13.100/k | `Vectors::sumInt(s)` gives the sum of the elements, 0 for an empty section. | runtime |
| R-13.100/l | If the sum does not fit into `i64`, `Vectors::sumInt` is an `OverflowError` in debug mode; in release mode it computes modulo 2⁶⁴. | runtime |
| R-13.100/m | `Vectors::sumInt` adds from left to right, and each single addition follows R-4.14: an intermediate sum outside `i64` is an `OverflowError` in debug mode too. (F-94, open) | runtime |
| R-13.100/n | `Vectors::sumFloat(s)` adds the elements from left to right and rounds after each addition; for an empty section the result is 0. | runtime |
| R-13.100/o | The sum of `Vectors::sumFloat` starts at `0.0`: over nothing but `-0.0` it is `0.0` and not `-0.0`. (F-94, open) | runtime |
| R-13.100/p | `Vectors::reverse(v)` reverses the order (R-13.27), and `Random.shuffle(v)` gives for a seed exactly the order of R-13.25; both work for every element type. | runtime |
| R-13.100/q | `Random.shuffle` takes time proportional to the length of the vector. | none: a conformance test does not measure cost |

### R-13.101 Numbers, char, Fmt, Math

| Statement | Content | Obligations |
|---|---|---|
| R-13.101/a | On `f32` and `f64`, `isNaN()` is true only for NaN, `isInfinite()` only for plus and minus infinity, and `isFinite()` for every other value, including `-0.0` and `N::MAX`. Exactly one of them is true for each value. | runtime |
| R-13.101/b | `f32` and `f64` have the constants `NAN`, `INFINITY` and `NEGATIVE_INFINITY` with the texts `NaN`, `Infinity` and `-Infinity`. | runtime |
| R-13.101/c | `N::EPSILON` is the distance from 1 to the next larger value of `N`: 2⁻⁵² for `f64` and 2⁻²³ for `f32`. | runtime |
| R-13.101/d | `N::parse(s, radix)` reads for every integer type `N` in base `radix`, with `a` to `z` and `A` to `Z` for the digits from 10 on. A `-` in front and leading zeros are allowed; the whole range of `N` can be read. | runtime |
| R-13.101/e | `N::parse(s, radix)` throws a `FormatException` for empty text, `-` alone, a `+`, a prefix such as `0x`, whitespace, `_`, a digit that the base does not have, and a value outside `N`. In base 36 the `x` in `0x10` is a digit and not a prefix. | runtime |
| R-13.101/f | `N::tryParse(s, radix)` gives what `parse(s, radix)` gives, and `null` where `parse` throws a `FormatException`. | runtime |
| R-13.101/g | `n.toString(radix)` gives the value in base `radix` without leading zeros and without a prefix, digits from 10 on as lower-case letters. Negative values start with `-`, `N::MIN` too; 0 is `0`. | runtime |
| R-13.101/h | `popCount()`, `leadingZeros()` and `trailingZeros()` count in the width of the type, negative values in two's complement: the set bits, the zero bits above the highest set bit and those below the lowest. For 0 the last two give the width; the result is an `i32`. | runtime |
| R-13.101/i | `n.sign()` gives −1, 0 or 1 in the type of `n`, so 0 or 1 for an unsigned type. | runtime |
| R-13.101/j | `N::parse(s, radix)` and `n.toString(radix)` accept every base from 2 to 36. Any other, including 0 and a negative one, throws an `ArgumentException`. | runtime |
| R-13.101/k | `N::tryParse(s, radix)` too throws an `ArgumentException` for a base outside 2 to 36; `null` only replaces the `FormatException`. (F-80, open) | runtime |
| R-13.101/l | `c.digitValue(radix)` gives the value of the digit for `0` to `9` if it is less than `radix`, otherwise `null`. A character that is neither a digit nor a letter also gives `null`. | runtime |
| R-13.101/m | For `digitValue` as for `parse(s, radix)`, digits from 10 on are only the letters `a` to `z` and `A` to `Z`. Any other character, including a decimal digit or a letter outside ASCII, gives `null`. (F-80, open) | runtime |
| R-13.101/n | `digitValue` with a base outside 2 to 36 throws an `ArgumentException`, even if the character is not a digit. (F-80, open) | runtime |
| R-13.101/o | `Fmt::padLeft(s, width, fill)` and `Fmt::padRight(s, width, fill)` pad on the left and on the right with `fill` to `width` characters. A text that is already that long stays unchanged, also for a negative `width` (R-13.15). | runtime |
| R-13.101/p | `Math::powInt(x, exponent)` gives `x` to the power `exponent`; with exponent 0 it is 1, also for `powInt(0, 0)`. If the result fits into `i64`, there is no overflow: `powInt(-2, 63)` is `i64::MIN`. | runtime |
| R-13.101/q | `Math::powInt` with a negative exponent is a `FailError`, also for the base 1. | runtime |
| R-13.101/r | If the result of `Math::powInt` does not fit into `i64`, it is an `OverflowError` in debug mode; in release mode it is the result modulo 2⁶⁴. | runtime |
| R-13.101/s | `Math::gcd(a, b)` gives the greatest common divisor, not negative for any signs of `a` and `b`. `gcd(a, 0)` and `gcd(0, a)` are the absolute value of `a`, and `gcd(0, 0)` is 0; `i64::MIN` is allowed as an argument too if the result fits. | runtime |
| R-13.101/t | `gcd(i64::MIN, 0)`, `gcd(0, i64::MIN)` and `gcd(i64::MIN, i64::MIN)` are an `OverflowError` in debug mode; in release mode the result is −2⁶³. | runtime |

### R-13.102 Map and Set

| Statement | Content | Obligations |
|---|---|---|
| R-13.102/a | `Map.isEmpty()` is true exactly when `length()` is 0: for a new map, after `clear()` and once the last entry is removed. | runtime |
| R-13.102/b | `Set.isEmpty()` is true exactly when `length()` is 0: for a new set and after `clear()`, not while it has an element. | runtime |
| R-13.102/c | `Map.isEmpty()` and `Set.isEmpty()` are `nodiscard` like `length()`: `discard m.isEmpty();` is an error by R-8.15. (F-90, open) | rejected |
| R-13.102/d | A class that derives from `Map`, `Set` or `StringBuilder` and declares a method `nodiscard bool isEmpty()` itself is an error by R-7.13, even if it was valid before this section. | rejected |

### R-13.103 Environment and files

| Statement | Content | Obligations |
|---|---|---|
| R-13.103/a | `Env::currentDir()` gives the working directory as an absolute path with `/` as the separator: the same as `Path::absolute("")`, and a relative path names the same file below it. | runtime |
| R-13.103/b | If the working directory no longer exists, `Env::currentDir()` throws an `IOException`. (proposal for F-98) | none: open, F-98 |
| R-13.103/c | If the name of the working directory is not text, the result of `Env::currentDir()` contains U+FFFD where it is not, as for `Path::absolute` (R-13.20). (F-98, open) | none: no library function creates a directory whose name is not text |
| R-13.103/d | `Env::tempDir()` gives the value of `TEMP` or `TMP` on Windows if one of them is set, and that of `TMPDIR` on Linux and macOS. It reads the variable at the call, so it sees what `Env::set` has set. | runtime |
| R-13.103/e | If none of these variables is set, `Env::tempDir()` gives `C:/Windows/Temp` on Windows and `/tmp` otherwise. | runtime |
| R-13.103/f | If both `TEMP` and `TMP` are set on Windows, `TEMP` applies. (F-98, open) | runtime |
| R-13.103/g | `Env::tempDir()` is always absolute and written with `/`: a relative value of the variable is resolved as by `Path::absolute`, and an empty variable counts as missing. (proposal for F-98) | none: open, F-98 |
| R-13.103/h | `Env::set(name, value)` sets a variable of the running process; `get` gives `value` afterwards, and a second `set` replaces it. | runtime |
| R-13.103/i | `Env::unset(name)` removes the variable; afterwards `get` gives `null`, and it is missing from `vars()`. A variable that does not exist is not an error. | runtime |
| R-13.103/j | `Env::vars()` gives all variables with their values as a `Map` that is iterated in ascending order of the names, including those set with `Env::set`, in whatever order. | runtime |
| R-13.103/k | The order of the names in `vars()` is on every system that of `<` on `string` (R-4.20), also on Windows, where case does not count. (F-97, open) | runtime |
| R-13.103/l | The hidden variables of Windows whose name starts with `=` (`=C:`) are missing from `vars()`. (F-97, open) | runtime |
| R-13.103/m | `set` and `unset` affect every child process started afterwards: it sees a variable that was set and no longer sees one that was removed. | runtime |
| R-13.103/n | `Env::set` and `Env::unset` throw an `ArgumentException` if the name is empty or contains a `=` or a NUL character at any position; the environment stays as it was. | runtime |
| R-13.103/o | `Env::get` does not throw for an empty name or one with `=` but gives `null`, even if a hidden variable of that name exists on Windows (`=C:`). (proposal for F-97) | none: open, F-97 |
| R-13.103/p | `Env::set` throws an `ArgumentException` for a NUL character in the value too. (F-97, open) | runtime |
| R-13.103/q | `set`, `unset`, `get` and `vars` may be called by several threads at once; each call takes effect as a whole. | runtime |
| R-13.103/r | C libraries that read the environment themselves are not protected by the lock. | none: it only says what the runtime does not protect |
| R-13.103/s | On Windows `get`, `set` and `unset` find a variable in any combination of upper and lower case, and `set` keeps the spelling of an existing one. On Linux and macOS, names with other case are other variables. | runtime |
| R-13.103/t | The `Map` from `vars()` contains the name in the spelling of the variable and finds it only that way, also on Windows. | runtime |
| R-13.103/u | `File::readText(path)` and `File::readBytes(path)` give the whole content of a file, also of an empty one, like `open` with `readAllText` and `readAllBytes`. A missing file, a directory, the empty path and one with a NUL character are an `IOException` with the path, invalid UTF-8 a `FormatException` for `readText` and no error for `readBytes`. | runtime |
| R-13.103/v | `Dir::remove(path)` removes exactly the empty directory `path`; the directories above it stay, even if they become empty. | runtime |
| R-13.103/w | `Dir::remove` throws an `IOException` for a directory with content, even if that is only an empty directory, for a file, for a link, even to an empty directory, and for a missing path, including the empty one and one with a NUL character. It changes nothing then. | runtime |
| R-13.103/x | With a separator after the link too, `Dir::remove` throws an `IOException`; link and target stay, as for `removeAll` (R-13.45). | runtime |
| R-13.103/y | `Path::stem(p)` gives `fileName(p)` without its last extension: `b.tar` for `a/b.tar.gz`. If the name has no extension by `extension`, it stays whole, `.bashrc` too; if `p` ends with a separator, the result is empty. | runtime |
| R-13.103/z | If the last dot is at the end of the name, the extension is empty and `stem` is the whole name: `a.` for `a.` and `..` for `..`. (F-99, open) | runtime |
| R-13.103/aa | `Path::isAbsolute(p)` works purely on the text and the same on every system: `/x`, `//server/share` and `C:/x` are absolute, also with backslashes; `x`, `./x`, `C:x` and the empty path are not. | runtime |
| R-13.103/ab | A path is absolute exactly if it begins with a separator, or with a letter `A` to `Z` or `a` to `z`, a colon and a separator; `1:/x` and `ä:/x` are not. (proposal for F-99) | none: open, F-99 |

### R-13.104 Iter

| Statement | Content | Obligations |
|---|---|---|
| R-13.104/a | The methods of `Iter` evaluate at the call and give a new vector that shares the objects with the source; the source stays unchanged. | runtime |
| R-13.104/b | `Iter::map(source, f)` gives the results of `f` in the order of the source as `shared U[]`; `U` may be a type other than `T`. | runtime |
| R-13.104/c | `Iter::flatMap(source, f)` joins the vectors that `f` gives, in the order of the source; an empty one contributes nothing, and `U` may be a type other than `T`. | runtime |
| R-13.104/d | `Iter::skip(source, n)` gives everything after the first `n` elements: all for `n` equal to 0 or negative, none if `n` reaches or exceeds the length. | runtime |
| R-13.104/e | `Iter::skipWhile(source, p)` gives the elements from the first for which `p` returns `false`, including it, and also later ones for which `p` is true again. If `p` is true for all, the result is empty. | runtime |
| R-13.104/f | `Iter::takeWhile(source, p)` gives all elements if `p` returns `false` for none, also for an empty source. | runtime |
| R-13.104/g | `Iter::takeWhile(source, p)` gives the elements before the first for which `p` returns `false`; that one is not included. (F-88, open) | runtime |
| R-13.104/h | `Iter::sumInt(source, f)` and `Iter::sumFloat(source, f)` give the sum of `f` over the elements as `i64` and `f64`, added from left to right; an empty source gives 0. | runtime |
| R-13.104/i | If an addition in `Iter::sumInt` does not fit into `i64`, R-4.14 applies: an `OverflowError` in debug mode, computation modulo 2⁶⁴ in release mode. | runtime |
| R-13.104/j | `Iter::minBy(source, key)` and `Iter::maxBy(source, key)` give the element with the smallest and the largest key by `compareTo`, on a tie the first, and `null` for an empty source. It is the object of the source, not a copy. | runtime |
| R-13.104/k | The key of `minBy` and `maxBy` satisfies `Comparable`; otherwise, for example with `bool`, the call is an error by R-7.26. | rejected |
| R-13.104/l | If a key of `minBy` or `maxBy` is NaN, the order of `compareTo` applies (R-13.7): NaN is larger than every number. (F-86, open) | runtime |
| R-13.104/m | `Iter::sortedBy(source, cmp)` gives a new vector, sorted in ascending order by `cmp`; elements for which `cmp` gives 0 keep their order. The source keeps its own. | runtime |
| R-13.104/n | `Iter::groupBy(source, key)` gives a `Map` from the key to the vector of its elements. The keys are in the order of their first occurrence, the elements in that of the source; an empty source gives an empty `Map`. Keys are equal as in every `Map` (R-13.17), so all NaN are one key. | runtime |
| R-13.104/o | The key of `groupBy` satisfies the bounds of `Map`, `Hashable` and `Equatable` (R-13.17); otherwise the call is an error by R-7.26. | rejected |
| R-13.104/p | `minBy`, `maxBy` and `groupBy` call `key` exactly once per element in the order of the source; `takeWhile` and `skipWhile` do not call `p` again after the first `false`, and `sortedBy` calls `cmp` like `sortBy` (R-13.16). (F-88, open) | runtime |

### R-13.105 Keys, values and elements as a vector

| Statement | Content | Obligations |
|---|---|---|
| R-13.105/a | `Map.keys()` gives copies of the keys as a new `K[]` in insertion order, an empty one for an empty map. A `put` with an existing key does not change its position. | runtime |
| R-13.105/b | `Map.values()` gives copies of the values as a new `V[]` in the order of `keys()`. For `shared` values the vector shares the objects with the map. | runtime |
| R-13.105/c | `Set.toVector()` gives copies of the elements as a new `T[]` in insertion order, an empty one for an empty set. | runtime |
| R-13.105/d | `Set.addAll(other)` takes up copies of the elements of `other` that are still missing, in their order; equal elements in `other` count once, NaN too (R-13.18). An element already in the set stays in its place with its object; `other` stays unchanged. | runtime |
| R-13.105/e | If the set and `other` lie in the same `shared` object, `Set.addAll` is a `BorrowError`: it locks its arguments like a method of the program (chapter 5). | runtime |
| R-13.105/f | The results of `keys`, `values` and `toVector` are independent: changes to the vector do not change the collection, and later changes to the collection do not change the vector. | runtime |
| R-13.105/g | `keys` requires a copyable key type, `values` a copyable value type, `toVector` and `Set.addAll` a copyable element type. With any other, such as an owned class, the call is an error by R-7.26. | rejected |
| R-13.105/h | In a generic body these calls are only allowed if the type parameter carries `Copyable`, from the class or from a `where` clause of the method itself; otherwise they are an error by R-7.26. | rejected, runtime |
| R-13.105/i | `Set.addAll` is a `mut` method: through a reading borrow the call is an error by R-5.10. | rejected |
| R-13.105/j | If `hash` or `equals` throws during `Set.addAll`, the elements already taken up stay in the set, as after one `add` per element. (F-91, open) | runtime |

### R-13.106 Sections and fixed arrays

| Statement | Content | Obligations |
|---|---|---|
| R-13.106/a | `isEmpty()` on `Slice<T>` and `T[N]` is true exactly when `length` is 0, so for an empty section of a full vector and for a fixed array of size 0. | runtime |
| R-13.106/b | `lastIndexOf(x)` on `Slice<T>` searches only the section and counts the position from its start; `null` means that no element in it is equal, even if there is one outside. | runtime |
| R-13.106/c | `lastIndexOf(x)` on `T[N]` gives the position of the last equal element or `null`, as on `T[]`. | runtime |
| R-13.106/d | `lastIndexOf` on `Slice<T>` and `T[N]` requires `T : Equatable<T>`; otherwise the call is an error by R-7.26. | rejected |
| R-13.106/e | `append`, `reserve`, `swap` and `addAll` exist only on `T[]` (R-13.99, R-13.100): on `Slice<T>`, also a `mut` parameter, and on `T[N]` the call is an error. | rejected |

### R-13.107 Environment and character set

| Statement | Content | Obligations |
|---|---|---|
| R-13.107/a | Names and values may contain every character except NUL on every system, also outside the BMP, whitespace at the ends, line breaks and, in the value, `=`. `get` and `vars` give them back unchanged and without normalization. | runtime |
| R-13.107/b | The empty text is a value: after `Env::set(name, "")` the variable exists, `get` gives `""` and not `null`, and `vars()` contains it. | runtime |
| R-13.107/c | A child process started afterwards reads name and value unchanged, also with characters outside ASCII. | runtime |
| R-13.107/d | On Windows, C libraries that call `getenv` still see the view in the ANSI code page. | none: it describes what code outside Cres sees, which the ANSI code page decides |
| R-13.107/e | On Windows, `Env::set` accepts names and values of at most 32,767 UTF-16 units each; a character outside the BMP counts as two. Beyond that it throws an `ArgumentException`, and an existing variable keeps its value; on Linux and macOS this limit does not apply. | runtime |
| R-13.107/f | `Env::get` with a name that is too long on Windows gives `null` and does not throw. | runtime |
| R-13.107/g | `Env::get` with a NUL character in the name gives `null` and does not throw; nor does it find the variable whose name stands before the NUL. (F-97, open) | runtime |
| R-13.107/h | `Env::unset` with a name that is too long on Windows does nothing, as for a missing variable. (F-97, open) | runtime |
| R-13.107/i | If another program has set a value that is not text, it contains U+FFFD where it is not; a variable whose name is not text is missing from `vars()`. | none: a test program cannot start with an environment that is not text |

### R-13.108 Appending numbers

| Statement | Content | Obligations |
|---|---|---|
| R-13.108/a | `StringBuilder.appendInt(n)` appends exactly the text of `n.toString()`, also for 0, negative values, `i64::MIN` and `i64::MAX`. A value of a smaller integer type is converted to `i64` first (R-4.6); a `ui64` is an error. | rejected, runtime |
| R-13.108/b | `StringBuilder.appendFloat(x)` appends exactly the text of `x.toString()`: without an exponent, `2` for `2.0`, `-0` for `-0.0`, and `NaN`, `Infinity` and `-Infinity`. An `f32` is converted to `f64` first (R-4.6), and the text is that of the `f64`. | runtime |
| R-13.108/c | `appendInt` and `appendFloat` create no intermediate string. | none: a conformance test does not measure allocations |

### R-13.109 Chains

| Statement | Content | Obligations |
|---|---|---|
| R-13.109/a | A chain starts with `seq()` without arguments, with `seqFrom(k)` on a source with `SortedIterable` at the first element whose key is not less than `k`, or with `Seq::range(from, to)` and `Seq::range(from, to, step)`, also written in full as `cres.core.Seq::range`. Parentheses around a piece of the chain change nothing. | runtime |
| R-13.109/b | A source is anything that `for` can traverse without `mut`: a vector, a section, a fixed array, a `Map` (entries), a `Set`, a `string` (one character per Unicode scalar value) and a class with `Iterable<T, C>`, also when empty. Any other source and a nullable one (R-6.2) are an error, and so is `seqFrom` on a source without `SortedIterable` (R-13.125). | rejected, runtime |
| R-13.109/c | The source may also be a field, an element, a section or a result `ref T` below a temporary value or a choice, before every stage. | runtime |
| R-13.109/d | A chain is not a value: storing it in a variable (also with `var`), passing it to a method, returning it, writing it as a branch of `?:` and writing it as a statement without a terminal operation are errors. | rejected |
| R-13.109/e | Without a terminal operation a chain stands only as the receiver of a stage or terminal operation, as the source of `for`, as the argument of `concat` and `zip` and as the body of the lambda of `flatMap`. | runtime |
| R-13.109/f | `x.seq()` starts a chain exactly when the static type of `x` has no method `seq` without parameters (declared, inherited or, for a type parameter, from its constraints) and no field `seq` with a function type without parameters. Otherwise it is an ordinary call, whatever follows it; its visibility is checked as usual (R-7.2). A method `seq` with parameters does not count. | rejected, runtime |
| R-13.109/g | `x.seqFrom(k)` is an ordinary call when the static type of `x` has a method `seqFrom` with one parameter of its own. | runtime |
| R-13.109/h | `x.seqFrom(k)` is also an ordinary call when the static type of `x` has a field `seqFrom` with a function type with one parameter; R-13.125 does not apply to it. | runtime |
| R-13.109/i | A field `seq` or `seqFrom` with a nullable function type counts as well: the call is an ordinary one and, without narrowing, an error (R-6.2). (F-100, open) | rejected |
| R-13.109/j | `Seq::range` starts a chain exactly when `Seq` resolves to `cres.core.Seq`; with a class `Seq` of the program it is an ordinary call, and `cres.core.Seq::range` still starts a chain. | runtime |
| R-13.109/k | Also under another name from `using S = cres.core.Seq;`, `S::range` starts a chain. (F-100, open) | runtime |
| R-13.109/l | A link of a chain that is neither a stage nor a terminal operation, and one with a wrong number of arguments, are errors at that link. | rejected |
| R-13.109/m | Behind `?.` a chain with a terminal operation has the type `R?` of its result `R` (with `void` it is only a statement). If the receiver is `null`, the result is `null`, and neither the source nor an argument of a stage is evaluated. | runtime |
| R-13.109/n | Behind `?.` a chain without a terminal operation is an error, also as the source of `for`, `flatMap`, `concat` and `zip`. | rejected |

### R-13.110 Evaluation

| Statement | Content | Obligations |
|---|---|---|
| R-13.110/a | In a chain without a collecting stage each element passes through all stages and the terminal operation before the next one is read. A stage calls its lambda only for elements that reach it, so never for an empty source. | runtime |
| R-13.110/b | With collecting stages (R-13.118) this holds per section: each element passes through all stages up to the next collecting one before the next one is read. | runtime |
| R-13.110/c | After the `n`-th element of `take(n)` and as soon as `any`, `first` or `find` is decided, no further element is read from the source before it, and no lambda before it runs again. | runtime |
| R-13.110/d | Only `any` (at the first true `p`), `all` and `none` (at the first counterexample), `first` and `find` end early; every other terminal operation reads each element, also `min` and `max` after a NaN. (F-102, open) | runtime |
| R-13.110/e | After the first element for which `takeWhile` finds its `p` false, no further element is read from the source before it, and `p` is not called again. (F-102, open) | runtime |
| R-13.110/f | `take`, `takeWhile` and `zip` only end the reading of the sources before them; a later `concat` yields its elements afterwards. (F-102, open) | runtime |
| R-13.110/g | The source of the chain and those of `concat` and `zip` are evaluated exactly once, all before the first element, even if the chain reads no element from them (`take(0)`, an empty range). | runtime |
| R-13.110/h | After the source, the arguments of the stages and of the terminal operation are evaluated in the order of the text, each once; the source of `concat` and `zip` with the arguments of its own stages stands at the place of that stage. | runtime |
| R-13.110/i | Only after all arguments is the first element read, also behind a collecting stage: a `take(n)` reads the value `n` had before the chain, even if a lambda before it changes `n`. | runtime |
| R-13.110/j | With `take(0)` the source is evaluated, but none of the methods `begin`, `done` and `at` of `Iterable` is called. If a collecting stage stands before it, that stage still reads everything that reaches it. | runtime |
| R-13.110/k | The same holds for `take(n)` with every `n` below 0. (F-103, open) | runtime |
| R-13.110/l | A chain reads a class with `Iterable` like `for` (R-13.10): `begin` once before the first element, then `done` and `at` once each per element, and `next` only when a further element is needed. (F-103, open) | runtime |
| R-13.110/m | The source of the chain, those of `concat` and `zip` and a function value given as the argument of a stage are borrowed from their evaluation until the end of the chain, for a choice both sides. Changing them in a lambda or in the loop body is an error. | rejected |
| R-13.110/n | Changing the source in an argument to its right is an error as well (`v.seq().take(grow(mut v))`), and so is changing it in `k` of `seqFrom(k)` (R-13.122). | rejected |
| R-13.110/o | If the source lies in a `shared` object, the object is locked for reading until the end of the chain as in a loop; changing it through another reference is a program error (`BorrowError`). | runtime |
| R-13.110/p | A `string` as source is borrowed until the end of the chain like every other source: setting its variable anew in a lambda or in the loop body is an error. (F-101, open) | rejected |
| R-13.110/q | A function value given as the argument of the terminal operation is borrowed until the end of the chain as well. (F-101, open) | rejected |
| R-13.110/r | The inner source of `flatMap` is borrowed from its evaluation until the end of the inner chain. (F-101, open) | rejected |
| R-13.110/s | What a lambda of a chain captures it borrows only for its own call: another lambda of the same chain and a later argument may change it, and the current value is read. If a later argument moves a captured variable, the lambda that uses it is an error (R-5.3). (F-101, open) | rejected, runtime |
| R-13.110/t | A temporary value that the source lies below lives at least until the end of the chain, also through the whole loop of `for`. If the inner source of `flatMap` lies below one, it ends with the inner chain, before the next outer element. | runtime |
| R-13.110/u | The chain releases the temporary value under the source at its end, not only the statement: `new Store().items.seq().count() + g()` releases it before `g()`. For other temporary values of the statement V-7 applies. (F-104, open) | runtime |
| R-13.110/v | A function value given as the argument of a stage or terminal operation is called exactly once per element that reaches it, like a lambda. | runtime |
| R-13.110/w | The parameter of a lambda borrows the element, and locks a `shared` object in it, only until the end of the body of the lambda, whether the body is an expression or a block. (F-106, open) | runtime |
| R-13.110/x | A lambda of a chain cannot move what it captures (R-10.7). | rejected |
| R-13.110/y | If a lambda throws, the chain ends, and the elements it owns are dropped before a `catch` runs. A `throw` in a lambda is not part of a `finally` block around the chain and is allowed there. | runtime |
| R-13.110/z | If the body of a lambda ends the narrowing of a variable, it holds neither after the chain nor at the start of that body. | rejected |
| R-13.110/aa | A narrowing that one lambda of a chain ends holds in no lambda of the same chain, not even in an earlier one. (F-101, open) | rejected |
| R-13.110/ab | `Seq::range(from, to, step)` yields `from`, `from + step`, … as `i64` while the value is less than `to`; `step` is 1 by default. With `from >= to` or `step <= 0` the range is empty. If the next value would lie beyond `i64`, the range ends without an overflow. | runtime |
| R-13.110/ac | The body of the lambda of `flatMap`, that is the inner source and then the arguments of the inner stages, is evaluated exactly once per element that reaches `flatMap`, before the first inner element is read. | runtime |
| R-13.110/ad | A `take`, `skip`, `takeWhile` or `skipWhile` of the inner chain starts afresh for every outer element. | runtime |
| R-13.110/ae | Every other stage of the inner chain starts afresh for every outer element as well: `enumerate` counts from 0 again, `distinct` and `distinctBy` start with an empty set, and `zip` reads its right side from the start. (F-102, open) | runtime |
| R-13.110/af | After a satisfied `take` behind `flatMap` or `concat`, or a decided terminal operation, neither a further inner nor a further outer element is read, and the source of `concat` is no longer traversed. | runtime |
| R-13.110/ag | For each element that reaches it, `zip` reads the next element of the right side and passes it through its stages; the lambdas of the right side run only for elements that are read. If the right side ends, also through its `take` or `takeWhile`, the element of the chain already read is discarded and dropped, and neither side is read any further. | runtime |

### R-13.111 Stages

| Statement | Content | Obligations |
|---|---|---|
| R-13.111/a | `filter(p)` keeps, in their order, the elements for which `p` is true, also none or all. `p` returns `bool`; `bool?` is an error. | rejected, runtime |
| R-13.111/b | `map(f)` replaces each element by `f(element)`. An `f` that returns nothing (R-4.45), only `null` (R-4.40) or a slice (R-4.51), or that gives back a borrowed element that is not copyable (R-5.3), is an error. | rejected, runtime |
| R-13.111/c | `mapNotNull(f)` replaces each element by `f(element)` and drops `null` results; after it the element has the type `U`. If `f` returns a `U` that is never `null`, it works like `map`. | runtime |
| R-13.111/d | `take(n)` yields the first `n` elements, none with `n <= 0` and all with an `n` from the length on. | runtime |
| R-13.111/e | `skip(n)` yields all elements except the first `n`; an `n` below 0 counts as 0, and from the length on none remains. The lambdas before it also run for skipped elements. | runtime |
| R-13.111/f | `takeWhile(p)` yields the elements before the first one for which `p` is false, `skipWhile(p)` the elements from that one on. If `p` is false for the first one already, `takeWhile` yields none and `skipWhile` all; if `p` is never false, it is the other way round. | runtime |
| R-13.111/g | `skipWhile` does not call `p` again after the first element for which it is false. (F-102, open) | runtime |
| R-13.111/h | `flatMap(f)` replaces each element by the elements of `f(element)` in their order; an empty inner source yields nothing. | runtime |
| R-13.111/i | `concat(q)` yields the elements of `q` after all elements so far, also if one side is empty or both have the same source. The stages before it apply only to the first part, those after it to both. | runtime |
| R-13.111/j | `enumerate()` puts a part of type `i64` before the parts of the element: its position from 0 among the elements that reach `enumerate`. An element that an earlier stage discards does not count; applied several times it adds a part each time. | runtime |
| R-13.111/k | `zip(q)` appends the parts of the next element of `q` to the parts of the element; the two sides may have different types. It yields as many elements as the shorter side, none with an empty side. | runtime |
| R-13.111/l | `unpack()` turns an element with one part of type `(T₁, …, Tₙ)` with 2 to 9 elements into its n parts, and an `Entry<K, V>` of a `Map`, a `SortedMap` or a class with `Iterable<Entry<K, V>, C>` into key and value. An element with several parts, another type, a nullable tuple and a tuple with more than 9 elements are errors at `unpack` (R-13.126). | rejected, runtime |
| R-13.111/m | `unpack()` takes an `Entry<K, V>` from every source, also from a vector or after a `map`. | runtime |
| R-13.111/n | `distinct()` drops each element that equals an earlier one and keeps the first. The element has one part, satisfies `Hashable & Equatable<T>` and is copyable; otherwise it is an error. | rejected, runtime |
| R-13.111/o | For `distinct` elements, and for `distinctBy` keys, are equal as in a `Set` (R-13.18): all NaN are equal, and so are `-0.0` and `0.0`. | runtime |
| R-13.111/p | `distinctBy(key)` drops each element whose key equals that of an earlier one; `key` runs exactly once per element that reaches the stage. The key satisfies `Hashable & Equatable<K>`, the element itself need not and may also be one that is not copyable. If `key`, `hash` or `equals` throws, the chain ends. | runtime |
| R-13.111/q | `sorted()` orders the elements ascending, `sortedDescending()` descending by `compareTo`; both are stable, equal elements keep their order. For `f32` and `f64` NaN stands after all numbers (before them when descending), and `-0.0` and `0.0` are equal. | runtime |
| R-13.111/r | `sortedBy(key)` and `sortedByDescending(key)` order by `key(element)`, both stable, also descending. `key` runs exactly once per element, in the order of the chain and before the first element leaves the stage. With several parts `key` has one parameter per part. | runtime |
| R-13.111/s | `thenBy(key)` and `thenByDescending(key)` order elements with equal earlier keys by `key(element)`, stably; `key` runs exactly once per element, after the earlier keys of the same element. They stand only directly after `sortedBy`, `sortedByDescending`, `thenBy` or `thenByDescending`; otherwise it is an error at `thenBy` (R-13.127). | rejected, runtime |
| R-13.111/t | `sortedWith(cmp)` orders the elements by the sign of `cmp`, stably; the size of the result does not count, not even for `i32::MIN` and `i32::MAX`. | runtime |
| R-13.111/u | With which arguments and how often the sorting stages call `compareTo` and `cmp` is not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |
| R-13.111/v | `reversed()` yields the elements in reverse order, with any number of parts. A borrow on an element of an inner source of `flatMap`, or after `concat`, that cannot be copied is an error at the stage, as with every collecting one (R-13.118). | rejected, runtime |
| R-13.111/w | If `key`, `cmp` or `compareTo` throws in a collecting stage, all stored elements are dropped once each, and no element reaches a later stage (R-13.118). | runtime |
| R-13.111/x | `chunked(size)` yields consecutive pieces of `size` elements as `Slice<T>`, the last one possibly shorter, one with a `size` from the length on and none for an empty chain. A `size` below 1 is a program error (`FailError`) right after its evaluation, also for an empty chain (R-13.119). A piece cannot leave the chain (R-4.51). | rejected, runtime |
| R-13.111/y | `windowed(size, step)` yields only full windows of `size` elements as `Slice<T>`, each `step` elements further; `step` is 1 by default and may be greater than `size`. With fewer than `size` elements there is none. A `size` or `step` below 1 is a program error (`FailError`) right after its evaluation (R-13.119). | runtime |
| R-13.111/z | Before the first `map` the element is a read borrow on the element of the source: one that is not copyable cannot be handed out (R-5.3). After `map` and `mapNotNull` it is a value of its own and can be moved. | rejected, runtime |
| R-13.111/aa | A terminal operation gives out the characters of a `string` and the values of `Seq::range` as copies. A method with a result `ref T` may return a character of a `string` source that starts from `this`. (F-109, open) | runtime |
| R-13.111/ab | After `flatMap` the element is that of the inner chain: a read borrow on the element of the inner source, after a `map` in the inner chain a value of its own. | rejected, runtime |
| R-13.111/ac | After `concat` the element is a value of its own if both sides yield values of their own, otherwise a read borrow. A value of its own from one side is then dropped at the end of its iteration. | rejected, runtime |
| R-13.111/ad | With several parts `concat` decides this per part: a part is a value of its own if it is one on both sides. (F-108, open) | rejected, runtime |
| R-13.111/ae | The part from `enumerate` is a value of its own. The parts from `zip` are of the same kind as the element of `q`, so after a `map` in `q` values of their own. | runtime |
| R-13.111/af | After `unpack` each part is a read borrow on the tuple or the entry and cannot be handed out if it is not copyable. If the tuple was a value of its own, it is dropped once at the end of the iteration (R-13.126). | rejected, runtime |
| R-13.111/ag | `distinct`, `distinctBy` and the collecting stages do not change the kind of a part: a value of its own stays one and can be moved afterwards, a borrow on the source stays a borrow. Only a copy is a value of its own after a collecting stage. | rejected, runtime |
| R-13.111/ah | A parameter that takes the element may have any type the element can be converted to as an argument: a wider number type, `T?`, a base class or a mixin, also for other function values, for `sortedBy` and for `sortedWith`. The element keeps its type. The first parameter of `fold` may stand without `own` and determines the type of the accumulator. | runtime |
| R-13.111/ai | If the type of a parameter does not fit, it is an error at the argument. | rejected |
| R-13.111/aj | A parameter `own T` of a lambda takes an element that is a value of its own at every place except in `flatMap`, where it is an error (R-13.114); if the element is still needed afterwards (for example after `filter`), that is the error R-5.3. A parameter `shared T` is an error on an object of its own. (F-107, open) | rejected, runtime |
| R-13.111/ak | A value of its own that a later `map` replaces, `flatMap` consumes or `filter`, `takeWhile` and `skip` discard is dropped at the end of the iteration of its element. (F-104, open) | runtime |
| R-13.111/al | Several parts of an element that are values of their own are dropped backwards, the last part first. (F-104, open) | runtime |
| R-13.111/am | The keys of `sortedBy` and `thenBy` are released with the end of the chain, in the order in which they arrived, those of `distinctBy` then with their set. (F-105, open) | runtime |
| R-13.111/an | If the element or the key does not satisfy what a stage requires, there is one error per violated constraint at that stage; for the key of `thenBy` that is `thenBy`. | rejected |

### R-13.112 Terminal operations

| Statement | Content | Obligations |
|---|---|---|
| R-13.112/a | `count()` returns the number of elements as an `i64`; for an empty chain that is 0. Like every result of a terminal operation it must not stay unused (R-8.13). | rejected, runtime |
| R-13.112/b | `any(p)` is true if `p` is true for at least one element, `all(p)` if for every one, and `none(p)` if for none. For an empty chain `any` is false, `all` and `none` are true. | runtime |
| R-13.112/c | `forEach(f)` calls `f` once per element in the order of the chain and returns no value. A lambda that returns a value, or one with a `mut` parameter, does not fit and is an error (R-10.14). | rejected, runtime |
| R-13.112/d | `fold(acc, step)` replaces the accumulator per element, in the order of the chain, by `step(acc, element)` and returns the last one. Without an element it returns `acc` itself, also a value that can only be moved. | runtime |
| R-13.112/e | The first parameter of the lambda of `fold` may be written without `own`; the accumulator is then borrowed read-only in the lambda. | runtime |
| R-13.112/f | `sum()` returns the sum in the element type, 0 for an empty chain. If the sum does not fit this type, R-4.14 applies: an `OverflowError` in debug mode, the value modulo 2ⁿ in release mode. If a floating-point element is NaN, the sum is NaN. | runtime |
| R-13.112/g | `sum()` computes `0 + e₁ + e₂ + …` in the order of the chain, each addition in the element type. An overflow in an intermediate value is therefore one by R-4.14 even if the whole sum would fit, and the sum of nothing but `-0.0` is `0.0`. (proposal for F-94) | none: open, F-94 |
| R-13.112/h | `min()` and `max()` return the smallest and the largest element by `<` and `>`, for `string` by scalar values, and `null` for an empty chain. Of equal elements both return the first, also of `0.0` and `-0.0`. | runtime |
| R-13.112/i | `min()` and `max()` return NaN as soon as one floating-point element is NaN, whether it stands at the start, in the middle or at the end. | runtime |
| R-13.112/j | `min()` and `max()` read all elements even after the first NaN; only `any`, `all`, `none`, `first` and `find` end before the end of the chain. (F-102, open) | runtime |
| R-13.112/k | `minBy(key)` and `maxBy(key)` call `key` exactly once per element and return the element with the smallest or largest key by `compareTo`, of equal keys the first, and `null` for an empty chain. It is the same element as with `sortedBy(key).first()` or `sortedByDescending(key).first()`. NaN keys stand after all numbers. | runtime |
| R-13.112/l | `minBy` and `maxBy` release the losing key and the losing element, if it is a value of its own, before the next element is read: if the new one loses, first the key; if the best so far loses, first the element. The last key is released by the end of the chain. How they call `compareTo` is not promised, but the same in all runtimes (R-12.5). (F-105, open) | runtime |
| R-13.112/m | `first()` returns the first element, `last()` the last one and `find(p)` the first for which `p` is true; if there is none, the result is `null`. For a nullable element type the type stays `T?`, and a found `null` cannot be told from a missing element. | runtime |
| R-13.112/n | `toVector()` returns a new vector `T[]` with all elements in the order of the chain, an empty one for an empty chain. | runtime |
| R-13.112/o | `partition(p)` calls `p` once per element and returns a tuple of two vectors: first the elements for which `p` is true, then the others, both in the order of the chain. A side without an element is an empty vector. | runtime |
| R-13.112/p | `toSet()` returns a `Set<T>` with the elements in the order of the chain; of equal elements (by R-13.18, so also two NaN) the first stays. No `using` for `Set` is needed. | runtime |
| R-13.112/q | `join(sep)` concatenates `string` elements in the order of the chain and puts `sep` only between two elements. A single element stays without a separator, an empty chain gives the empty text. | runtime |
| R-13.112/r | `toMap()` on two parts (key, value) and `toMap(key, value)` on one part return a `Map<K, V>`; both lambdas run once per element, `key` first. An equal key replaces the value, and the keys are in the order of their first occurrence. No `using` for `Map` is needed. | runtime |
| R-13.112/s | Of two equal keys the first stays in the map with `toMap`, `groupBy` and `countBy`; the later one is released. (F-88, open) | runtime |
| R-13.112/t | `toSortedSet()` returns a `SortedSet<T>` with the elements ascending by `compareTo` (NaN after all numbers); of equal elements the first stays. No `using` is needed. | runtime |
| R-13.112/u | `toSortedMap()` on two parts and `toSortedMap(key, value)` on one part return a `SortedMap<K, V>` ascending by `compareTo` of the keys. An equal key replaces the value, the key of the first stays. No `using` is needed. | runtime |
| R-13.112/v | `groupBy(key)` returns a `Map<K, T[]>` with the elements, `groupBy(key, value)` a `Map<K, V[]>` with the values `value(element)`, in groups by `key`. The keys are in the order of their first occurrence, each group in that of the chain; `key` runs once per element and before `value`. An empty chain gives an empty map. | runtime |
| R-13.112/w | `countBy(key)` returns a `Map<K, i64>` with the number of elements per key, the keys in the order of their first occurrence. The element is not copied, so it may be a non-copyable one of the source. | runtime |
| R-13.112/x | How often and when `toSet`, `toMap`, `groupBy` and `countBy` call `hash` and `equals` is not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |
| R-13.112/y | The constraints hold by R-7.26, otherwise the call is an error: `Comparable<K>` for the key of `minBy`, `maxBy` and `toSortedMap` and for the element of `toSortedSet`, `Hashable & Equatable` for the element of `toSet` and the key of `toMap`, `groupBy` and `countBy`. | rejected |
| R-13.112/z | An operation that hands out an element copies it if it is a borrow from the source: the source stays unchanged, and the copy of an element `shared T` is another reference to the same object. | runtime |
| R-13.112/aa | If an operation hands out a borrowed element that is not copyable (an object of a class, a vector, an `Entry`), that is an error by R-5.3. | rejected |
| R-13.112/ab | Of `groupBy`, `toMap` and `toSortedMap` only `groupBy(key)`, `toMap()` and `toSortedMap()` hand out the element. The versions with `value` only read it and also work on borrowed elements that are not copyable. | runtime |
| R-13.112/ac | After `map` the element is a value of its own and is moved into the result, also if it is not copyable. An element of its own that is not handed out is released exactly once, also if a lambda throws. | runtime |
| R-13.112/ad | `sum` requires numbers, `min` and `max` numbers or `string`, `join` `string` elements. Every other element type (also `byte`, `char`, a tuple and a nullable type) is an error at the terminal operation. | rejected |
| R-13.112/ae | On an element with n ≥ 2 parts, `first`, `last`, `find`, `minBy` and `maxBy` return a tuple `(T₁, …, Tₙ)?` and `toVector` a vector `(T₁, …, Tₙ)[]`. Each part is copied (borrow) or moved (value of its own) for it one by one. | runtime |

### R-13.113 for over a chain

| Statement | Content | Obligations |
|---|---|---|
| R-13.113/a | `for (T x : chain) S` runs `S` once per element of the chain, in its order, never for an empty chain. `T` may be a wider number type than that of the element. | runtime |
| R-13.113/b | Before the first `map`, `x` is a read borrow on the element of the source and cannot be moved; `shared T x` over such an element of type `T` is an error. Directly after a `map`, `x` owns the element for one iteration: it can be moved or taken over as `shared T x`, otherwise it is dropped at the end of the iteration, also after `break` and an exception. | rejected, runtime |
| R-13.113/c | Whether `x` owns the element depends on the kind of the element at the end of the chain (R-13.111), not on whether there is a `map` somewhere: after `concat` with a borrowing side, `flatMap` over a source and `unpack`, `x` is a borrow again. | rejected, runtime |
| R-13.113/d | `x` is read-only, also if it owns the element, and so is each name of a decomposition: an assignment, `++` and `mut x` are errors (R-8.19). | rejected |
| R-13.113/e | `break`, `continue` and `return` in `S` act on this loop, also after `flatMap` and `concat`: `break` ends the whole chain, `continue` goes on with the next element, also within the inner chain. | runtime |
| R-13.113/f | `mut` before the loop variable over a chain is an error, `own` a syntax error (R-8.23). | rejected |
| R-13.113/g | `mut` only before the chain (`for (T x : mut v.seq())`) is an error as well. (F-108, open) | rejected |
| R-13.113/h | Over an element with n ≥ 2 parts, `for ((T₁ x₁, …, Tₙ xₙ) : chain) S` decomposes the element: `xᵢ` binds part i like `x`, as a borrow, a copy or a value of its own for one iteration. Each `Tᵢ` may be `var`. | runtime |
| R-13.113/i | A name of type `shared D`, written or through `var`, holds a reference of its own and locks nothing, and so does a parameter of this type in the lambda of a stage or terminal operation: the object can be changed through another reference during the iteration. A name `D` over an element of type `shared D` locks the object for reading during the iteration; changing it is a `BorrowError` (R-8.23). | runtime |
| R-13.113/j | If the element has n ≥ 2 parts, the decomposition has exactly n names; another number and a single variable are errors at `for` (R-13.116). | rejected |
| R-13.113/k | If the element has one part of type `Entry<K, V>` or a tuple type, `for` decomposes it by R-8.23 with two names or one name per tuple element. | runtime |
| R-13.113/l | In every decomposition of `for`, `Tᵢ` may be a wider type than the part, as for a single loop variable, also over tuples and entries. The decomposition `(T₁ x₁, …) = t;`, by contrast, does not convert (R-4.34). (F-108, open) | rejected, runtime |
| R-13.113/m | Temporary values in the arguments of the stages in the head of `for` are dropped before the first iteration; only those that a source lies below live until the end of the loop. (F-104, open) | runtime |

### R-13.114 Arguments of `flatMap` and `concat`

| Statement | Content | Obligations |
|---|---|---|
| R-13.114/a | The argument of `flatMap` is an ordinary lambda with an expression as its body; a lambda with a block body, an `own` lambda and another function value are errors. | rejected |
| R-13.114/b | The body of the lambda and the argument of `concat` are a source, also a temporary value such as `s.split(",")`, or a chain without a terminal operation, also `Seq::range`. | runtime |
| R-13.114/c | If the body or the argument cannot be traversed, the same error applies as for `for` over it (R-8.23). | rejected |
| R-13.114/d | Both sides of `concat` have the same element type, without conversion: `i64` and `i32`, or `Box` and `Box?`, are an error at `concat`, also if the stages after it would be valid with both types. | rejected |
| R-13.114/e | The left side does not give an array literal as the argument of `concat` an element type: next to `i64[] v`, `v.seq().concat([2, 3])` is an error at `concat`, because the literal is an `i32[]`, and `concat([])` is an error by R-4.32. | rejected, runtime |
| R-13.114/f | With elements of several parts the lambda of `flatMap` has one parameter per part. Both sides of `concat` then have the same number of parts with the same type each; a different number is an error at `concat`. | rejected, runtime |
| R-13.114/g | A collecting stage in the lambda of `flatMap` or in the argument of `concat` is an error at that stage (R-13.118). | rejected |
| R-13.114/h | The ownership form does not count when the element types are compared: `Item[]` and `shared Item[]` can be joined. The element is then a reading borrow of `Item`; giving it to a shared or owning target is an error (R-5.3). (F-111, open) | rejected, runtime |

### R-13.115 Format specifiers

| Statement | Content | Obligations |
|---|---|---|
| R-13.115/a | In a placeholder, the first single `:` outside brackets starts the format specifier, made of `-`, `+`, `0`, width, `.n` and `x` in this order, each part optional. An empty specifier, an unknown character and a different order are an error at the specifier. | rejected |
| R-13.115/b | A width `w` pads the text on the left with spaces to `w` characters (scalar values); longer text is not cut. It is allowed for every type that R-8.29 allows in a placeholder; a value of type `T?` remains an error also with a specifier. | rejected, runtime |
| R-13.115/c | The width is between 1 and 999 and has no leading zero; any other width is an error. | rejected, runtime |
| R-13.115/d | `-` pads on the right instead of the left, for every type of R-8.29. Without a width it is an error. | rejected, runtime |
| R-13.115/e | `0` pads a number whose text starts with a decimal digit on the left with zeros, after a sign. Without a width and together with `-` it is an error. | rejected, runtime |
| R-13.115/f | `0` also pads a hexadecimal text that starts with a letter with zeros: `{n:04x}` with 255 gives `00ff`, with −255 and width 5 it gives `-00ff`. (proposal for F-82) | none: open, F-82 |
| R-13.115/g | With `0`, `NaN` and the infinite values are padded on the left with spaces, before a sign. (F-82, open) | runtime |
| R-13.115/h | `+` puts `+` before a number whose text does not start with `-`, also before `0`; −0 keeps its `-`, and `NaN` stays without a sign. Together with `x` it is an error. | rejected, runtime |
| R-13.115/i | `.n` writes `n` decimal places like `Fmt::fixed`, with 0 without a point. `n` has one to three decimal digits, also with leading zeros (`.007`); no or more digits, and `x` next to it, are an error. | rejected, runtime |
| R-13.115/j | `x` writes an integer in hexadecimal with lowercase letters and without a prefix, a negative one as `-` and magnitude, also `N::MIN`. Next to `+` and `.n` it is an error. | rejected, runtime |
| R-13.115/k | First the text is created (`toString()`, `.n` or `x`), then `+` applies, padding comes last: `{n:+05}` with 42 gives `+0042`. | runtime |
| R-13.115/l | A `0` at the start (after `-` and `+`) is the padding and never a part of the width: `{n:03}` with 7 gives `007`, `{n:00}` and `{n:003}` are errors. | rejected, runtime |
| R-13.115/m | A specifier on a type for which it is not allowed is an error: `0` and `+` exist only for numbers (not for `byte`), `.n` only for floating point types, and `x` only for integer types. | rejected |
| R-13.115/n | Width and number of digits are literals; a name or an expression in their place is an error. | rejected |

### R-13.116 Elements of several parts

| Statement | Content | Obligations |
|---|---|---|
| R-13.116/a | An element has one or more parts, without an upper limit. Each part is a read borrow or a value of its own by itself: next to the position from `enumerate`, a value of its own, the object of the source stays a borrow of the same object. | runtime |
| R-13.116/b | The parts of an element that are values of their own, and the elements that `map` has replaced, end at the end of the iteration, the value created last first and each exactly once. (F-104, open) | runtime |
| R-13.116/c | The name of a part is read-only, in the lambda and in the decomposition of `for`, also for a value of its own; an assignment to it is an error (R-8.19). | rejected |
| R-13.116/d | In the body of `for`, a part that is a value of its own can be moved (R-13.113) although its name is read-only; in the lambda of a stage or terminal operation it cannot. | runtime |
| R-13.116/e | On n parts a lambda of `filter`, `map`, `mapNotNull`, `takeWhile`, `skipWhile`, `flatMap`, `distinctBy`, `sortedBy`, `sortedByDescending`, `thenBy`, `thenByDescending`, `any`, `all`, `none`, `find`, `minBy`, `maxBy`, `groupBy(key, value)`, `countBy` and `forEach` has exactly n parameters in the order of the parts. A parameter that decomposes a tuple (R-10.19) counts as one. | runtime |
| R-13.116/f | On n parts the lambda of `fold` has n + 1 parameters: first the accumulator, then the parts in their order. | runtime |
| R-13.116/g | A function value that is not a lambda in the text (such as a variable of type `Func<T₁, …, Tₙ, R>`) is called with the n parts as arguments, for `fold` with the accumulator before them. | runtime |
| R-13.116/h | `take`, `skip`, `enumerate`, `zip`, `concat`, `reversed`, `sortedBy`, `sortedByDescending`, `thenBy`, `thenByDescending`, `count`, `first`, `last`, `minBy`, `maxBy`, `groupBy(key, value)`, `countBy` and `toVector` work with any number of parts and keep all of them; `enumerate` puts one in front, `zip` appends those of the right side. | runtime |
| R-13.116/i | `sum`, `min`, `max`, `join`, `toSet`, `toSortedSet`, `distinct`, `sorted`, `sortedDescending`, `sortedWith`, `chunked`, `windowed`, `unpack`, `partition`, `groupBy(key)`, `toMap(key, value)` and `toSortedMap(key, value)` require one part; on several parts they are an error at this operation. | rejected |
| R-13.116/j | `toMap()` and `toSortedMap()` require exactly two parts; on one part, also of the type of a pair, and on three parts they are an error at this operation. | rejected |
| R-13.116/k | After `map` and `mapNotNull` the element has one part, after `flatMap` as many as an element of the inner source or chain, after `unpack` as many as the tuple has elements, and two for an `Entry`. | runtime |
| R-13.116/l | Every stage of the inner chain of `flatMap` starts anew for each outer element: `enumerate` counts from 0 again, and `distinct` and `distinctBy` forget what they have seen. (F-102, open) | runtime |
| R-13.116/m | A lambda with a different number of parameters on an element with several parts is an error at its stage or terminal operation, for `fold` also one that lacks one of the parts. | rejected |
| R-13.116/n | Over an element with several parts, a decomposition with a different number of names and `for (T x : chain)` with only one name are errors at `for`. | rejected |
| R-13.116/o | If the element has one part of a tuple type or `Entry`, `for` with several names counts the elements of this tuple, or key and value (R-8.23), not the one part. | runtime |

### R-13.117 Argument of `zip`

| Statement | Content | Obligations |
|---|---|---|
| R-13.117/a | The argument of `zip` is a source, also a temporary value, or a chain without a terminal operation whose stages are only `filter`, `map`, `mapNotNull`, `take`, `skip`, `takeWhile`, `skipWhile` and `enumerate`, also starting with `seqFrom(k)` or `Seq::range`. | runtime |
| R-13.117/b | `flatMap`, `concat`, `zip`, `distinct`, `distinctBy` and the collecting stages (R-13.118) in the argument are errors at `zip`. | rejected |
| R-13.117/c | `unpack` in the argument is an error at `zip` as well. | rejected |
| R-13.117/d | An expression with a terminal operation is a value and allowed as a source if it can be traversed (`toVector()`). An expression that cannot be traversed is an error at `zip`, also a result such as that of `count()`. | rejected, runtime |
| R-13.117/e | The source of the argument stays borrowed until the end of the chain; changing it in the body of `for` or in a lambda is an error. | rejected |

### R-13.118 Collecting stages

| Statement | Content | Obligations |
|---|---|---|
| R-13.118/a | `sorted`, `sortedDescending`, `sortedBy`, `sortedByDescending`, `sortedWith`, `reversed`, `chunked` and `windowed` read every element that reaches them before the first one leaves them, also if `take(0)` stands behind them. A `take` before them limits what reaches them. | runtime |
| R-13.118/b | `thenBy` and `thenByDescending` belong to the sorting stage before them: all keys of an element are computed in the order of the text before the next element is read. | runtime |
| R-13.118/c | The order compares the keys one after the other, each in its own direction, and the first difference decides. Elements with all keys equal keep their order, also in descending order. | runtime |
| R-13.118/d | Each collecting stage separates two sections; a section runs completely, with its lambdas and keys, before the first element of the next one is read. The arguments of all stages, also of the later ones, are evaluated before the first element of the chain. | runtime |
| R-13.118/e | For which pairs the sorting stages call `cmp` and `compareTo`, also in descending order and with `thenBy`, is not promised, but the same in all runtimes (R-12.5). They do so before the first element leaves the stage. (F-87, open) | runtime |
| R-13.118/f | A collecting stage stores a value of its own by moving it, also one that is not copyable and a `Slice<T>` from `chunked`, and a primitive value, a `string`, a character, a position from `enumerate` and a number from `Seq::range` as a copy. | runtime |
| R-13.118/g | It stores a read borrow on an element of the source of the chain or of the source of `zip` as its position; afterwards it is the same borrow of the same object. The element need not be copyable for that. | runtime |
| R-13.118/h | With a source with `Iterable` a collecting stage keeps only the cursor and calls `at` again when it needs the element. How often is not promised, but the same in all runtimes (R-12.5). (F-103, open) | runtime |
| R-13.118/i | If the cursor type of a source with `Iterable<T, C>` is not copyable, a stage that stores an element as a position is an error at this stage. (F-103, open) | rejected |
| R-13.118/j | Every other borrow, on an element of an inner source of `flatMap` or after `concat`, is copied and therefore outlives a temporary value as the inner source. If the element cannot be copied, that is an error at the stage. | rejected, runtime |
| R-13.118/k | The source stays borrowed until the end of the chain also behind a collecting stage; changing it in the body of `for` or in a later lambda is an error, even if the elements are copies. | rejected |
| R-13.118/l | Elements that are values of their own and that the later stages no longer reach (after `take`, `break` or a decided terminal operation) are released with the store at the end of the chain, each exactly once. | runtime |
| R-13.118/m | What is left in the store of a sorting stage is released from back to front in the sorted order, in every other store and after an exception in the order of arrival. If an element has several parts that are values of their own, each lies in a store of its own, and that of the last part goes first. (F-105, open) | runtime |
| R-13.118/n | The keys of `sortedBy` and `thenBy` end with the chain, those of the last stage first, each in the order in which they arrived. (F-105, open) | runtime |
| R-13.118/o | An exception in a key, in `cmp` or in `compareTo` releases every element that is a value of its own exactly once, the current one and the stored ones, and no element reaches a later stage. | runtime |
| R-13.118/p | A collecting stage of the chain that the lambda of `flatMap` yields, or that is the argument of `concat` or `zip`, is an error. | rejected |
| R-13.118/q | If the expression in the lambda of `flatMap` or in the argument of `concat` or `zip` ends with a terminal operation (`w.seq().sorted().toVector()`), it is an ordinary source and may contain collecting stages. | runtime |

### R-13.119 `chunked` and `windowed`

| Statement | Content | Obligations |
|---|---|---|
| R-13.119/a | Each piece and each window is a `Slice<T>` of consecutive elements read, in their order. Being a slice, it is not a result of the chain: `first()`, `minBy`, `toVector()` and a `map` that returns it are errors by R-4.51. | rejected, runtime |
| R-13.119/b | Directly after `seq()` on a vector, a section or a fixed array they are slices of the source: their elements are those of the source itself and may be non-copyable. | runtime |
| R-13.119/c | Otherwise (on a `string`, a `Set`, `Seq::range`, a class with `Iterable` or after another stage) they are slices of a store of their own: values of their own are moved into it, also non-copyable ones, and each is released exactly once; other elements are copied. | runtime |
| R-13.119/d | If a borrowed element is not copyable and `chunked` or `windowed` does not stand directly after `seq()` on a vector, a section or a fixed array (such as after `filter` or on a `Map`), that is an error at the stage. (F-109, open) | rejected |
| R-13.119/e | A non-copyable borrow on an element of an inner source of `flatMap` or after `concat` is an error at the stage before `chunked` and `windowed`, as before any collecting stage. | rejected |
| R-13.119/f | `chunked(size)` yields ⌈n / size⌉ pieces from n elements: each has `size` elements, only the last one possibly fewer. If `size` is at least n, up to `i64::MAX`, it is one piece, and an empty chain yields none. | runtime |
| R-13.119/g | `windowed(size, step)` yields ⌊(n − size) / step⌋ + 1 windows of `size` elements each for n ≥ `size`, each shifted by `step`, and none otherwise; `step` is 1 if not given. If `step` is larger than `size`, the elements between are in no window; with `i64::MAX` there is only one. | runtime |
| R-13.119/h | `size` and `step` are evaluated once each, in the order of the text and before the first element, also for an empty chain. | runtime |
| R-13.119/i | A value of `size` or `step` below 1 is a program error (`FailError`) right after its evaluation, also for an empty chain: no element is read and no later argument is evaluated, with a wrong `size` not even `step`. | runtime |
| R-13.119/j | The store of its own keeps all elements until the end of the chain and then releases them from front to back, also the elements of pieces already delivered. (F-105, open) | runtime |
| R-13.119/k | `chunked` and `windowed` may follow `chunked` and `windowed`: the store of a chain may contain slices, unlike a vector (R-4.51). The type of such a piece cannot be written, only `for (var s : …)`. (F-109, open) | rejected, runtime |
| R-13.119/l | A method with the result `ref T` may return an element of a piece if the piece is a slice of the source and the source starts at `this`; from a store of its own that is an error (R-5.23). (F-109, open) | rejected, runtime |

### R-13.120 `SortedMap`

| Statement | Content | Obligations |
|---|---|---|
| R-13.120/a | `SortedMap<K, V>` requires `K : Comparable<K>`; a key type that does not satisfy it is an error (R-7.26). There is no bound on `V`. | rejected |
| R-13.120/b | Iterating over a `SortedMap` gives its entries `Entry<K, V>` in ascending order of the keys, whatever the order of insertion. In `for` the entry can be destructured into key and value. | runtime |
| R-13.120/c | Two keys are equal if `compareTo` returns 0; `equals` is not asked. For `f32` and `f64`, `-0.0` and `0.0` are the same key, and all NaN are one key after all numbers. | runtime |
| R-13.120/d | `length()` returns the number of entries, `isEmpty()` whether there are none, `contains(k)` whether there is a key equal to `k`. All three are `nodiscard`: `discard` on them is an error (R-8.15). | rejected, runtime |
| R-13.120/e | `get(k)` returns a borrow of the value of the key equal to `k`, and `null` if there is none. | runtime |
| R-13.120/f | `at(k)` returns a mutable borrow of the value: an assignment to the bound `ref mut` variable changes the value in the map. | runtime |
| R-13.120/g | `at(k)` with a key that does not exist is a program error (`IndexError`). | runtime |
| R-13.120/h | `put(k, v)` inserts the entry at its place. If there is an equal key, its value is replaced and the old one released at once; the existing key stays, the new one is released, and the length does not change. | runtime |
| R-13.120/i | When `put` replaces a value, the old value is released first, then the new key. (F-91, open) | runtime |
| R-13.120/j | `getOrPut(k, f)` returns a mutable borrow of the value for `k`. If the key is missing, `f()` is called once and its result inserted; otherwise `f` does not run. | runtime |
| R-13.120/k | If the factory throws in `getOrPut`, the map stays as it was, and the key passed in is released. (F-91, open) | runtime |
| R-13.120/l | `remove(k)` removes the entry with the equal key, releases that key and returns the value as an owned one. If there is none, the result is `null`, and the map stays as it is. | runtime |
| R-13.120/m | `first()` and `last()` return a borrow of the entry with the smallest or largest key, `null` for an empty map. | runtime |
| R-13.120/n | `floor(k)` returns the entry with the largest key that is at most `k`, `ceiling(k)` the one with the smallest that is at least `k`. If `k` exists, both return that entry; if there is no such entry, they return `null`. | runtime |
| R-13.120/o | `lower(k)` returns the entry with the largest key below `k`, `higher(k)` the one with the smallest above `k`, so never the one with `k` itself. If there is no such entry, they return `null`. | runtime |
| R-13.120/p | `popFirst()` and `popLast()` remove the entry with the smallest or largest key and return it as an owned one; it is released only with its variable. For an empty map the result is `null`. | runtime |
| R-13.120/q | `SortedMaps::from(entries)` returns a new map with the pairs, inserted in their order as with `put`: of equal keys the first stays, with the value of the last pair. Keys and values are moved; an empty vector gives an empty map. | runtime |
| R-13.120/r | The end of the map and `clear()` release the entries in ascending order of the keys, for each entry first the value, then the key. After `clear()` the map is empty and can still be used. | runtime |
| R-13.120/s | For `K = i64`, `m.at(x)` means the key; through a type parameter with the bound `SortedIterable` one reaches the `at` of the cursor, which returns the entry. For another `K` the type of the argument decides: an `i64` is a cursor, and a number literal is ambiguous for another numeric type such as `ui64` (R-7.17). | rejected, runtime |
| R-13.120/t | The value of a cursor of `SortedMap` and `SortedSet` is not promised, only the sequence of `begin`, `next`, `seek` and `done`. A cursor at which no element stands is a program error in `at` (`IndexError`). (F-89, open) | runtime |
| R-13.120/u | The number, order and receiver of the calls of `compareTo` in `SortedMap`, `SortedSet` and `PriorityQueue` are not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |

### R-13.121 `SortedSet`

| Statement | Content | Obligations |
|---|---|---|
| R-13.121/a | `SortedSet<T>` requires `T : Comparable<T>`; an element type that does not satisfy it is an error (R-7.26). | rejected |
| R-13.121/b | A `SortedSet` holds each element once and gives them in ascending order by `compareTo` when iterated. For `f32` and `f64`, `-0.0` and `0.0` are one element, and all NaN are one after all numbers. | runtime |
| R-13.121/c | `new SortedSet<T>()` returns an empty set. | runtime |
| R-13.121/d | `add(x)` inserts `x`. If the set already contains an equal element, the existing one stays, and the new one is released at once, before the next statement. | runtime |
| R-13.121/e | `add`, `remove` and `clear` have the result type `void`. `remove(x)` removes the equal element and releases it; if there is none, nothing changes. `contains`, `length` and `isEmpty` are `nodiscard` as in `SortedMap`. (F-90, open) | runtime |
| R-13.121/f | `contains(x)` says whether there is an element equal to `x`, `length()` returns the number of elements and `isEmpty()` whether there are none. | runtime |
| R-13.121/g | `clear()` removes all elements; afterwards the set is empty and can still be used. | runtime |
| R-13.121/h | `first`, `last`, `floor`, `ceiling`, `lower` and `higher` return, as in `SortedMap`, the smallest, the largest, the largest one not greater, the smallest one not less, the next smaller and the next greater element, here as `ref T?`. If there is none, the result is `null`. | runtime |
| R-13.121/i | `popFirst()` and `popLast()` remove the smallest or largest element and return it as an owned one, `null` for an empty set. | runtime |
| R-13.121/j | `SortedSets::from(items)` returns a new set with the elements of `items`, equal ones only once. An empty vector gives an empty set. | runtime |
| R-13.121/k | `SortedSets::from` inserts the elements in their order: of equal ones the first stays, the later ones are released at once. (F-91, open) | runtime |
| R-13.121/l | `a == b` is true exactly when both sets have the same length and each element of one has an element in the other that is equal by `compareTo`, whatever the order of insertion; `a != b` is the opposite. Two empty sets are equal, and so are two sets with one NaN each. | runtime |
| R-13.121/m | `a.intersect(b)`, `a.unite(b)` and `a.subtract(b)` return new sorted sets: the elements in both, in either, in `a` and not in `b`. Of equal elements the result contains the one from `a`. Both operands stay unchanged. | runtime |
| R-13.121/n | `intersect`, `unite` and `subtract` require `T : Copyable`. On a set that owns its objects alone the call is an error (R-7.30); the set itself stays allowed. | rejected |
| R-13.121/o | The end of the set and `clear()` release the elements in ascending order, not in the order of insertion. | runtime |

### R-13.122 `SortedIterable` and `seqFrom`

| Statement | Content | Obligations |
|---|---|---|
| R-13.122/a | `SortedIterable<T, C, K>` is a mixin in `cres.core`, visible without `using`; it imports `Iterable<T, C>` and requires `nodiscard C seek(K key)`. A class of the program may import it; if it has no `seek`, that is an error (R-7.20). `SortedMap` and `SortedSet` import it and satisfy it as a bound. | rejected, runtime |
| R-13.122/b | `seek` is `nodiscard`: `discard s.seek(k)` is an error (R-8.15). | rejected |
| R-13.122/c | `seek(k)` of `SortedMap` and `SortedSet` returns the cursor of the first element whose key is not less than `k`, so also that of `k` itself. If there is none, `done` is true for the cursor. | runtime |
| R-13.122/d | `c.seqFrom(k)` starts a chain like `c.seq()`, but at the cursor `c.seek(k)`; `begin` is not called. It gives all elements from there to the end, and none if all keys are less than `k` or the collection is empty. | runtime |
| R-13.122/e | If the class has several matching methods `seek`, `c.seqFrom(k)` chooses like a call `c.seek(k)` in the program (R-7.17). If it is ambiguous, that is an error at `seqFrom`. (F-110, open) | runtime |
| R-13.122/f | After `seqFrom(k)` all stages and terminal operations work as after `seq()`, including the collecting ones. The chain may be the source of `for` and the right side of `zip`. | runtime |
| R-13.122/g | With `c.seqFrom(k)`, `c` is evaluated first, then `k`, and right after that `seek(k)` runs, before the arguments of the stages. Each of these happens exactly once, even with `take(0)`, which reads no element. | runtime |
| R-13.122/h | The source is borrowed from its evaluation to the end of the chain. Changing it in the expression for `k` is an error (R-5.17). | rejected |
| R-13.122/i | `c.seqFrom(lo).takeWhile(p)` gives the section from `lo` up to but not including the first element for which `p` is false. | runtime |
| R-13.122/j | A section with `seqFrom` and `takeWhile` takes the time of `seek` and one step per element delivered. | none: no conformance test measures cost |

### R-13.123 `PriorityQueue`

| Statement | Content | Obligations |
|---|---|---|
| R-13.123/a | `PriorityQueue<T>` requires `T : Comparable<T>`; an element type that does not satisfy it is an error (R-7.26). | rejected |
| R-13.123/b | A queue created with `new PriorityQueue<T>()` always gives the smallest element present by `compareTo` with `pop()`, one created with `new PriorityQueue<T>(true)` the largest. NaN comes after all numbers. | runtime |
| R-13.123/c | `new PriorityQueue<T>(false)` behaves like `new PriorityQueue<T>()`. (F-90, open) | runtime |
| R-13.123/d | `push(x)` adds `x`, even if there is already an equal element. `pop()` removes the next element and returns it as an owned one; `push` and `pop` may alternate freely. | runtime |
| R-13.123/e | `push` and `clear` have the result type `void`; `length` and `isEmpty` are `nodiscard`, `peek` with its borrow is not: `discard q.peek();` is allowed. (F-90, open) | accepted |
| R-13.123/f | `pop()` on an empty queue is a program error (`IndexError`). | runtime |
| R-13.123/g | `peek()` returns a borrow of the element that `pop()` gives next, without removing it, and `null` for an empty queue. `length()` and `isEmpty()` tell the number of elements; `clear()` empties the queue. | runtime |
| R-13.123/h | In which order elements of equal rank come out is not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |
| R-13.123/i | A `PriorityQueue` is iterable and gives each element exactly once without removing it. The order is the internal one of the heap. | runtime |
| R-13.123/j | The inner order in which the queue is traversed is not promised, but the same in all runtimes (R-12.5). (F-87, open) | runtime |
| R-13.123/k | The end of the queue and `clear()` release the elements in the same order in which an iteration immediately before gives them. | runtime |

### R-13.124 Promises around comparison

| Statement | Content | Obligations |
|---|---|---|
| R-13.124/a | If `compareTo` throws during `put`, `getOrPut`, `add` or `push`, the collection stays as it was, because the comparisons happen before any change. The owned argument already passed is released before a `catch` of the caller runs; the factory of `getOrPut` does not run. | runtime |
| R-13.124/b | If `compareTo` throws during `remove`, `pop`, `floor`, `ceiling`, `lower`, `higher` or `seek`, the exception reaches the caller, and the collection afterwards contains the same elements as before. | runtime |
| R-13.124/c | The same holds for all other operations that compare: `get`, `at`, `contains`, `==`, `intersect`, `unite` and `subtract`. A partly built result is released. (F-91, open) | runtime |
| R-13.124/d | If `compareTo` throws during `SortedMaps::from` or `SortedSets::from`, all elements passed in are released exactly once, those already inserted and the rest, before a `catch` of the caller runs. | runtime |
| R-13.124/e | First the current element is released, then the partial collection in its order, and last the elements not yet put in, from back to front (R-13.17). (F-91, open) | runtime |
| R-13.124/f | If `compareTo` is not an order (not transitive, with changing answers, or never 0), that is not a program error. Every operation terminates, and every element is released exactly once. | runtime |
| R-13.124/g | If `compareTo` is not an order, the sequence, the elements found and the number of entries are not promised. With the same answers of `compareTo` they are the same in all runtimes. (F-87, open) | runtime |
| R-13.124/h | `compareTo` cannot change the collection. If it reaches it through a `shared` reference to its holder, a change during an operation is a `BorrowError`, and reading during an operation that only reads is allowed. | runtime |

### R-13.125 `seqFrom` without `SortedIterable`

| Statement | Content | Obligations |
|---|---|---|
| R-13.125/a | `x.seqFrom(k)` is an error at `seqFrom` if the static type of `x` has neither `SortedIterable` nor its own method `seqFrom` with one parameter. This concerns vectors, slices, `Map`, `Set` and `string`, a class that imports only `Iterable`, even if it has a method `seek`, and one whose method `seqFrom` has a different number of parameters. | rejected |
| R-13.125/b | If the static type of `x` has its own or an inherited method `seqFrom` with one parameter, `x.seqFrom(k)` is an ordinary call of this method and starts no chain. This also holds if the class imports `SortedIterable`; `seek` does not run then. | runtime |
| R-13.125/c | If the static type has a field `seqFrom` with a function type with one parameter, `x.seqFrom(k)` is the call of this function value and not an error (R-13.109). | runtime |
| R-13.125/d | `get`, `contains`, the neighbours, `seek`, `put`, `add`, `remove`, `push` and `pop` compare O(log n) times; a step of the cursor, `first`, `last` and `popLast` take constant time. `put`, `add` and `remove` move at most 512 entries and the references of O(n / 256) blocks. | none: no conformance test measures cost |

### R-13.126 `unpack`

| Statement | Content | Obligations |
|---|---|---|
| R-13.126/a | `unpack()` turns one part of type `(T₁, …, Tₙ)` with 2 ≤ n ≤ 9 into the parts `T₁, …, Tₙ`, and an `Entry<K, V>` (from a `Map`, a `SortedMap` or a class with `Iterable`) into the parts `K` and `V`. An element that is itself a tuple stays one part; a shared tuple is decomposed too (R-4.53). | runtime |
| R-13.126/b | Each part is a read borrow on the element of the tuple, or on key or value of the entry: nothing is moved or copied, and a non-copyable object in it is the same object. | runtime |
| R-13.126/c | A method with a result `ref T` may return a part that is a borrow of an element of the source, also a primitive value and a `string`. (F-109, open) | runtime |
| R-13.126/d | If the part before `unpack` was a value of its own, the tuple or entry lives until the element has passed the chain, also behind a later `map`, and is then released exactly once, before the next element is read. | runtime |
| R-13.126/e | A terminal operation that hands out the parts copies them, also from a tuple of its own; the source stays whole. If a part is not copyable, that is an error by R-5.3. | rejected, runtime |
| R-13.126/f | A collecting stage after `unpack` stores copies of the parts, also if the tuple lies in the source. If a part is not copyable, that is an error at the collecting stage. | rejected, runtime |
| R-13.126/g | Errors at `unpack` are an element with several parts, a part of another type, also a nullable tuple, and a tuple with more than 9 elements. | rejected |
| R-13.126/h | `unpack` also takes apart a shared entry (`shared Entry<K, V>`), which is locked for reading during the iteration; not an object of a subclass of `Entry<K, V>`. (F-109, open) | rejected, runtime |
| R-13.126/i | `unpack` in the argument of `zip` is an error at `zip`, because R-13.117 allows only the stages named there. | rejected |

### R-13.127 `thenBy`

| Statement | Content | Obligations |
|---|---|---|
| R-13.127/a | `thenBy(key)` and `thenByDescending(key)` stand directly after `sortedBy`, after `sortedByDescending` and after another `thenBy` or `thenByDescending`, any number of times and in any mix of directions. Parentheses around the chain before them do not change that. | runtime |
| R-13.127/b | They extend the order by another key: it orders, ascending or descending, only elements whose earlier keys are equal by `compareTo`, also two NaN or `0.0` and `-0.0`. On several parts its lambda has one parameter per part. | runtime |
| R-13.127/c | Anywhere else, at the start of a chain, after `sorted`, `sortedDescending`, `sortedWith`, `reversed` or another stage such as `filter`, even if `sortedBy` stands further in front, `thenBy` and `thenByDescending` are an error at this stage. | rejected |

### R-13.142 Read limit of a connection

| Statement | Content | Obligations |
|---|---|---|
| R-13.142/a | A connection starts without a read limit: `readTimeout()` is `null`, and every read waits without end. `setReadTimeout(null)` restores that. | runtime |
| R-13.142/b | With a read limit, every read without a time of its own (`readInto` and the helpers of the mixin, `read`, `readLine`, `readAll`) throws a `TimeoutException` with the target of the connection as `path` if it waits longer than the limit for bytes of the peer; it is a `NetException`. | runtime |
| R-13.142/c | The limit applies per wait, not to the whole call. | runtime |
| R-13.142/d | After the exception no byte is lost: an incomplete line stays in the reader, and what `readAll` has read comes along with the next read. | runtime |
| R-13.142/e | `readWithin` and `readLineWithin` keep their own time and return `null`. | runtime |
| R-13.142/f | The limit belongs to the reading end: `takeReader()` takes it along. | runtime |
| R-13.142/g | Over TLS the session continues, also when the limit expires in the middle of a record. | runtime |
| R-13.142/h | A duration of zero or below throws an `ArgumentException`. | runtime |
| R-13.142/i | `setReadTimeout` requires `mut`, and its argument is a `Duration` or `null`. | rejected |

Decision: §24j (F-20, 21.12.2026).

### R-13.143 Character sets

| Statement | Content | Obligations |
|---|---|---|
| R-13.143/a | `Charset` is an enum without data with exactly the six variants `Utf8`, `Utf16Le`, `Utf16Be`, `Latin1`, `Windows1252` and `Ascii`, in this order. There are no further character sets and no code pages of the system. | runtime |
| R-13.143/b | `Utf8` is UTF-8 as in RFC 3629. `decode` rejects overlong forms, encoded surrogates, values above U+10FFFF, truncated sequences and single continuation bytes with an `EncodingException`. | runtime |
| R-13.143/c | `Utf16Le` and `Utf16Be` are UTF-16 with the low or the high byte of each unit first and read and write the same bytes as `Utf16` with `false` or `true`. | runtime |
| R-13.143/d | In `Latin1` every byte with the value `v` is the character with the code point `v`, also 0x80 to 0x9F; exactly U+0000 to U+00FF can be represented. | runtime |
| R-13.143/e | `Windows1252` reads and writes 0x00 to 0x7F and 0xA0 to 0xFF like `Latin1` and the other bytes by the table of Windows-1252, so 0x80 as `€`. | runtime |
| R-13.143/f | In `Windows1252` the bytes 0x81, 0x8D, 0x8F, 0x90 and 0x9D mean nothing, and the characters U+0080 to U+009F cannot be represented; both are an `EncodingException`. | runtime |
| R-13.143/g | `Ascii` knows exactly the bytes 0x00 to 0x7F and the characters with the same code point; a byte from 0x80 and a character from U+0080 are an `EncodingException`. | runtime |
| R-13.143/h | If a byte or a sequence means nothing, `decode` throws an `EncodingException` and replaces nothing. `position` is the place of the first affected byte in `data`, so for a sequence that of its first byte. | runtime |
| R-13.143/i | An odd number of bytes and a single surrogate in UTF-16 are an `EncodingException` in `decode` as well; for the surrogate `position` is the place of its first byte. | runtime |
| R-13.143/j | If the number of bytes in UTF-16 is odd and there is no error before, `position` is the place of the last byte. (F-76, open) | runtime |
| R-13.143/k | If the character set cannot represent a character, `encode` throws an `EncodingException` and replaces nothing. `position` is the place of the character in `text`, counted in characters. | runtime |
| R-13.143/l | If several characters cannot be represented in `encode`, `position` is the place of the first. (F-76, open) | runtime |
| R-13.143/m | For every text that `encode` accepts, `decode` returns it from the result, and for all bytes that `decode` accepts, `encode` returns them from the result. | runtime |
| R-13.143/n | In `Utf8`, `Utf16Le` and `Utf16Be` `encode` accepts every text, also `\0`, characters above U+FFFF and U+10FFFF. | runtime |

### R-13.144 BOM

| Statement | Content | Obligations |
|---|---|---|
| R-13.144/a | `Charsets::detect(head)` returns `Utf8` if `head` begins with `EF BB BF`, `Utf16Le` for `FF FE` and `Utf16Be` for `FE FF`, whatever follows. | runtime |
| R-13.144/b | Otherwise `detect` returns `null`: for empty and too short input, for other bytes and for a BOM that is not at the beginning. | runtime |
| R-13.144/c | `Charsets::bom(charset)` returns for `Utf8`, `Utf16Le` and `Utf16Be` the bytes that `detect` recognizes, and for `Latin1`, `Windows1252` and `Ascii` an empty vector. | runtime |
| R-13.144/d | In `Utf8`, `Utf16Le` and `Utf16Be` `Charsets::decode` reads the BOM of the character set as the character U+FEFF, and `Charsets::encode` writes none on its own; U+FEFF in the text gives its bytes. | runtime |
| R-13.144/e | In `Latin1` and `Windows1252` the bytes of a BOM are ordinary bytes, in `Ascii` invalid ones. U+FEFF cannot be represented in any of the three. | runtime |
| R-13.144/f | `detect` does not recognize UTF-32: `FF FE 00 00` gives `Utf16Le` and `00 00 FE FF` gives `null`. | runtime |

### R-13.145 Wrappers and exceptions

| Statement | Content | Obligations |
|---|---|---|
| R-13.145/a | If `readInto` of the inner stream throws, a `BufferedReader` is afterwards in the state before the call; further reading delivers every byte exactly once. | runtime |
| R-13.145/b | The same holds for a `TextReader` over a stream, with and without a character set and with `detect`, for `readLine` and `readAll`. | runtime |
| R-13.145/c | `copyTo` has written what it has read; a second call copies the rest. | runtime |
| R-13.145/d | With `readFully` the bytes read are in `buf`, their number is lost; what `readToEnd` and `skip` have read is consumed. | runtime |

Decision: §24j (V-13.94, 21.12.2026).

### R-13.146 Text in a character set

| Statement | Content | Obligations |
|---|---|---|
| R-13.146/a | Lines are separated by LF in the unit of the character set; in UTF-16 a byte 0x0A at the wrong place of a unit does not separate. | runtime |
| R-13.146/b | Invalid bytes throw an `EncodingException` with the place from the start of the stream; after `readLine` the line is consumed, the next one comes. | runtime |
| R-13.146/c | `of` with a character set does not treat a BOM; `detect` reads it, determines the character set from it and drops it; without a BOM it reads UTF-8. | runtime |
| R-13.146/d | `TextReader::of(inner)` and `File::openTextReader` stay with UTF-8 and the `FormatException`. | runtime |
| R-13.146/e | The character set is a `Charset`, not a text. | rejected |
| R-13.146/f | `readAll` has consumed nothing after invalid bytes: a further `readAll` throws again, and `readLine` returns the lines before and after. | runtime |
| R-13.146/g | `detect` reads on for the BOM only as long as the first bytes can still be its start: a complete first line comes without a further read. | runtime |
| R-13.146/h | A BOM that the stream delivers in several pieces is recognised; a stream that ends with the start of a BOM or continues it differently is UTF-8. | runtime |

Decision: §24j (F-21, 21.12.2026).

### R-13.148 StringView

| Statement | Content | Obligations |
|---|---|---|
| R-13.148/a | `new StringView(text)` creates a view of the string. It keeps its content even if the variable is assigned a new value or ends; the same holds for every view made from it. | runtime |
| R-13.148/b | `length()`, `charAt(i)`, `indexOf(part)` and `slice(start, end)` count Unicode scalar values from the start of the view; the end of a range is exclusive. Without an occurrence `indexOf` returns `null`, and for the empty text it returns 0. | runtime |
| R-13.148/c | `charAt` with an index outside 0 up to but not including `length()`, and `slice` with a range that begins before 0 or ends after `length()`, are an `IndexError`, even if the underlying text has characters there. | runtime |
| R-13.148/d | `slice(start, end)` with `start` greater than `end` is an `IndexError`. (F-83, open) | runtime |
| R-13.148/e | `slice`, `trim()`, `trimEnd()` and `split(sep)` return views again, with the same methods and with positions that start at 0 in each of them. | runtime |
| R-13.148/f | These views use the memory of the underlying text and do not copy it. | none: shared memory is not observable in a program |
| R-13.148/g | `trim()` and `trimEnd()` leave out the same white space as `trim()` of `string` (R-13.13), `trimEnd()` only at the end. | runtime |
| R-13.148/h | `split(sep)` on a view keeps empty parts, at the edges and between two separators; without a match, also on the empty view, the result is one part. | runtime |
| R-13.148/i | For `split`, the empty separator matches before every character and at the end: `"äb".split("")` gives `["", "ä", "b", ""]`, `"".split("")` gives `["", ""]`. This holds on `StringView` and on `string`. | runtime |
| R-13.148/j | `startsWith` and `endsWith` check only the section: characters of the underlying text before and after it do not count. The empty text is always a start and an end. | runtime |
| R-13.148/k | `toString()` returns the content of the view as a string of its own that outlives the view. | runtime |
| R-13.148/l | `splitOnce(sep)` returns the views before and after the first match as a pair; further separators remain in the right part. | runtime |
| R-13.148/m | Without a match, the result of `splitOnce` is `null`. A match at the end gives an empty right view, a match at the start an empty left view. | runtime |
| R-13.148/n | With the empty separator, `splitOnce` matches at the beginning: the empty view is on the left, the whole text on the right, also for the empty view. | runtime |
| R-13.148/o | The arguments `part` and `sep` and those of `startsWith` and `endsWith` have the type `string`; the results are `i64`, `char`, `i64?`, `StringView`, `StringView[]`, `bool`, `string` and `(StringView, StringView)?`. Every method is `nodiscard`. (F-90, open) | rejected, runtime |

### R-16.7 Transferable types (mixin types, `Map` and `Set`)

| Statement | Content | Obligations |
|---|---|---|
| R-16.7/a | A mixin type is transferable if every class in the program that imports the mixin is transferable: an `own` value of the mixin type goes into another thread with `spawnWith` and through a channel. | runtime |
| R-16.7/b | If an importing class has a field of the mixin type itself (`own ByteReader inner`), the greatest fixpoint holds: the field makes neither the class nor the mixin type non-transferable (F-19). | runtime |
| R-16.7/c | An importing class, also one that imports the mixin through another one, with a field of a non-transferable type (`weak`, `shared` before a type that is not copyable) makes the mixin type non-transferable in the whole program; the message (R-7.26) names the class. | rejected |
| R-16.7/d | A type parameter with the bound `M & Transferable` is transferable even if the mixin type `M` is not in the program. | accepted |
| R-16.7/e | `Map<K, V>` and `Set<T>` are transferable exactly if their type arguments are, also as a field of a class. `SortedMap`, `SortedSet` and `StringBuilder` are classes like any other. | accepted, rejected |
| R-16.7/f | A subclass counts with the type arguments under which its base type is the checked type, an importing class likewise with those of its mixin; if that cannot be, it does not count. `Base<shared i32>` and `Base<i32>` are different types here (R-4.43). | accepted, rejected |
| R-16.7/g | A type parameter of the class that the checked type does not determine counts as in the body: without `Transferable` as non-transferable, even if a method constrains it with `where` or a constraint of another type parameter names it (`U : Of<V>`). | rejected |
| R-16.7/h | `shared` before a copyable type changes nothing, also after substituting type arguments (`shared T` with `T = i32`); before any other type it makes the type non-transferable (F-49). | accepted, rejected, runtime |
| R-16.7/i | `U?` is the type `X?` with `U = X` and with `U = X?` (R-6.20): the class counts with both type arguments. | accepted, rejected, runtime |
| R-16.7/j | A class does not count with type arguments that do not satisfy a constraint; only `Transferable` excludes nothing, nor does what follows from it: with `T : Transferable`, `Base<T>` is also a `Child<U : Need> : Base<shared U>` (F-55, F-56). | accepted, rejected, runtime |
| R-16.7/k | Type arguments count at every depth. Only if they grow without end in the own fields or subclasses of a class, the upper part of the type is enough; the rest has to be transferable with all its parts, even if no field uses it. If that leaves the answer open, the type counts as non-transferable. | accepted, rejected |
| R-16.7/l | In generic code, a class counts with every type argument allowed there. What is known about `T` also holds for the parts of the type `T` stands for (`U` in `U?`), not for type arguments of a class (`U` in `List<U>`). | accepted, rejected |
| R-16.7/m | A class or an enum that contains itself, also through other classes, is transferable as long as nothing else speaks against it (greatest fixpoint). | accepted |
| R-16.7/n | If a class counts, its constraints also hold for the types of its fields: if `Child<U : Need>` has a field `Plain<U>`, no subclass of `Plain<i32>` counts for it if `i32` does not satisfy the constraint. | accepted |
| R-16.7/o | If the checked type determines a type parameter of a class, only what stands there counts for it, not its own constraint `Transferable` and not the order of the type arguments: with `Child<U : Transferable> : Base<U?>`, `Base<T>` is transferable only with `T : Transferable`. If the header in turn determines what `T` stands for, that type counts (F-56). | accepted, rejected |
| R-16.10/a | A generic exception class is checked at its definition like generic code: a field of type `T?` requires `T : Transferable`, whatever type arguments the program uses it with. | accepted, rejected |

Decision: §24i (F-19, 20.12.2026); R-16.7/e: §24m; R-16.7/f to /h: §24y; R-16.7/i to /l: §24z; R-16.7/m, /n and R-16.10/a: §24aa; R-16.7/o and the addition in /j: §24ab.

## 2. Decision tables

### 2.1 Places and write permissions

The combination tests (`cres-compiler/combos.py`) build small cases from five dimensions; each case is a class with a static method `run()`. The id of a case is `root/access/op/elem/effect`. The values of the access dimension are the steps of an access path (Chapter 5, Section 3.1; since M59 all steps and the choice).

| Dimension | Value | Meaning |
|---|---|---|
| root | `local` | own local variable `T t` |
| root | `const_local` | local `const` variable |
| root | `static_const` | static constant `CN::SC` |
| root | `param_ro` | parameter without `mut` (`T x`) |
| root | `param_mut` | `mut` parameter (`mut T x`) |
| root | `ref_bind` | `ref` binding `ref T x = t;` |
| root | `refmut_bind` | `ref mut` binding `ref mut T x = mut t;` |
| root | `loop_ro` | loop variable without `mut` (`for (T x : v)`) |
| root | `loop_mut` | loop variable with `mut` (`for (mut T x : mut v)`) |
| root | `field_this_ro` | field `this.t` in a method without `mut` |
| root | `field_this_mut` | field `this.t` in a `mut` method |
| root | `field_obj` | field `h.t` of an own object |
| root | `field_ref_obj` | field `g.t` through a reading borrow `ref CN g = h;` |
| root | `vec_elem` | element `v[0]` of an own vector |
| root | `map_at` | value of a `Map` through `m.at(1)` |
| root | `call_ref` | result `ref T` of a call (`h.view()`) |
| root | `call_refmut` | result `ref mut T` of a call (`h.at()`) |
| root | `call_value` | value result of a call (`h.get()`) |
| root | `literal` | tuple literal |
| root | `shared_field` | field `s.t` of a `shared` object |
| access | `self` | the root itself is the place (`R`) |
| access | `elem` | tuple element `R.0` |
| access | `paren` | parenthesized `(R).0` |
| access | `nested` | nested `R.0.0` |
| access | `field` | field of an object in the element `R.0.v` |
| access | `safe` | tuple element through `?.` (`R?.0`, `R` nullable; M59) |
| access | `safefield` | field through `?.` (`R?.v`, `R` a nullable object; M59) |
| access | `safeindex` | element of a vector behind `?.` (`R?.0[0]`, `R` nullable; F-34) |
| access | `as` | field behind `as` (`(R as X)?.v`; M59) |
| access | `index` | element `R[0]` of a vector (M59) |
| access | `range` | element of a range `R[0..2][0]` (M59) |
| access | `choice` | tuple element of a choice `(c ? R : R).0` (M59) |
| access | `shared` | field of a `shared` object in the element `R.0.v` (M59) |
| op | `read` | read |
| op | `assign` | `P = e;` |
| op | `compound` | `P += e;` |
| op | `incdec` | `P++;` |
| op | `mut_arg` | `mut` argument `inc(mut P)` |
| op | `ref_bind` | `ref E b = P;` |
| op | `refmut_bind` | `ref mut E b = mut P;` and a write through `b` |
| op | `mut_method` | call of a `mut` method `P.bump()` |
| op | `tuple_target` | tuple target `(P, w) = (e, f);` |
| op | `replace` | `replace(mut P, e)` |
| op | `take` | `take(mut P)` |
| op | `move` | move `Box o = P;` (behind `?.` and `as`: `Box? o = P;`) |
| op | `bind_write` | `ref E b = P;`, then the root is assigned anew (M59) |
| op | `loop` | source of a loop `for (i64 x : P)` (M59) |
| op | `loop_mut` | source of a loop with `mut` (`for (mut i64 x : mut P)`; M59) |
| op | `range_bind` | source of a bound range `Slice<i64> s = P[0..1];` (M59) |
| op | `range_mut` | range as a `mut` argument `incAll(mut P[0..2])` (M59) |
| elem | `i64` | primitive type `i64` |
| elem | `f64` | primitive type `f64` |
| elem | `string` | `string` |
| elem | `obj` | own object `Box` |
| elem | `nobj` | nullable object `Box?` |
| elem | `vec` | vector `i64[]` (source of a loop or a range; M59) |
| elem | `ni64` | nullable primitive type `i64?` (copyable; with the six below only the write permission of the whole value, 24.12.2026) |
| elem | `enum` | enum without data `Color` (copyable) |
| elem | `sbox` | reference `shared Box` (copyable) |
| elem | `pair` | tuple `(i64, string)` (copyable) |
| elem | `func` | function value `Func<i64>` |
| elem | `data` | enum with data `Blob` |
| elem | `btup` | tuple with an owned part `(Box, i64)` |
| effect | `none` | none |
| effect | `index` | index with an effect `v[k++]` |
| effect | `rhs_same` | the right-hand side changes the same place (`P = P++ + 1;`, `P += P++;`) |
| effect | `rhs_sibling` | the right-hand side changes a neighbouring place (`P = S++;`, `P += S++;`) |

Hand-checked core table (element type `i64`, no further borrow conflicts). ✓ means accepted, ✗ rejected with the rule named (and the statements in parentheses). After each cell stands the case that checks it.

| Place | Read | Assignment | `mut` argument | `ref mut` binding |
|---|---|---|---|---|
| own variable `t.0` | ✓ `local/elem/read/i64/none` | ✓ `local/elem/assign/i64/none` | ✓ `local/elem/mut_arg/i64/none` | ✓ `local/elem/refmut_bind/i64/none` |
| `const` variable `t.0` | ✓ `const_local/elem/read/i64/none` | ✗ R-8.18 (R-8.18/a, R-4.49/j) `const_local/elem/assign/i64/none` | ✗ R-8.18 (R-4.49/j, R-4.49/i) `const_local/elem/mut_arg/i64/none` | ✗ R-8.18 (R-4.49/j, R-4.49/i) `const_local/elem/refmut_bind/i64/none` |
| reading borrow `r.0` (`ref` binding) | ✓ `ref_bind/elem/read/i64/none` | ✗ R-8.19 (R-8.19/h, R-8.19/ab, R-4.49/i) `ref_bind/elem/assign/i64/none` | ✗ R-8.19 (R-8.19/ab, R-5.9/b) `ref_bind/elem/mut_arg/i64/none` | ✗ R-5.17 (R-8.19/ab, R-5.17/b) `ref_bind/elem/refmut_bind/i64/none` |
| writing borrow `r.0` (`ref mut` binding) | ✓ `refmut_bind/elem/read/i64/none` | ✓ `refmut_bind/elem/assign/i64/none` | ✓ `refmut_bind/elem/mut_arg/i64/none` | ✓ `refmut_bind/elem/refmut_bind/i64/none` |
| reading call `get().0` (result `ref T`) | ✓ `call_ref/elem/read/i64/none` | ✗ R-5.24 (R-5.24/d, R-5.24/e) `call_ref/elem/assign/i64/none` | ✗ R-5.24 (R-5.24/d, R-5.24/e) `call_ref/elem/mut_arg/i64/none` | ✗ R-5.24 (R-5.24/d, R-5.24/e) `call_ref/elem/refmut_bind/i64/none` |
| mutable call `m.at(k).0` (`Map.at`, result `ref mut T`) | ✓ `map_at/elem/read/i64/none` | ✓ `map_at/elem/assign/i64/none` | ✓ `map_at/elem/mut_arg/i64/none` | ✓ `map_at/elem/refmut_bind/i64/none` |
| literal `(1, 2).0` | ✓ `literal/elem/read/i64/none` | ✗ R-8.19 (R-8.19/v, R-4.49/w) `literal/elem/assign/i64/none` | ✗ R-8.19 (R-8.19/u, R-4.49/w) `literal/elem/mut_arg/i64/none` | ✗ R-5.24 (R-5.24/m) `literal/elem/refmut_bind/i64/none` |

The full table of all admissible cases with the verdict of the model is written by `python -X utf8 cres-compiler/combos.py --table FILE`.

### 2.2 Values for another thread

`combos.py --transfer` (M68) checks R-16.7 to R-16.10. A case is a checked type `Base<…>`, a class `Kid` below it and a place where a value goes to another thread. The identifier is `relation/head/constraint/field/argument/fit/use`; verdict, rule and the class that the message names are compared.

| Dimension | Value | Meaning |
|---|---|---|
| relation | `sub` | `Kid` is a subclass of `Base` |
| relation | `sub2` | `Kid` is a subclass of `Mid`, and `Mid<W>` one of `Base<W>` |
| relation | `imp` | `Kid` imports the mixin `Base` |
| relation | `self` | as `imp`, and it has a field `own Base<…>? inner` (F-19) |
| head | `u`, `nullable`, `vector`, `list`, `pair`, `shared` | `Base<U>`, `Base<U?>`, `Base<U[]>`, `Base<List<U>>`, `Base<(U, V)>`, `Base<shared U>` |
| head | `twice` | `Base<U, U>`: one type parameter at two places |
| head | `fixed`, `other` | `Base<X>` with the type of the argument, `Base<Y>` with another one |
| head | `none` | `Base` has no type parameter |
| constraint | `none`, `transferable`, `copyable`, `new` | none, `Transferable`, `Copyable`, `new()` on `U` |
| constraint | `need`, `comparable` | a mixin that only one class imports; `Comparable<U>` |
| constraint | `of` | `Of<V>`: names the second type parameter |
| field | `none`, `shared`, `weak`, `value`, `sharedu` | none, `shared Box?`, `weak Box?`, `U?`, `shared U?` |
| field | `both` | `shared Box?`, and `Base` itself has such a field; the message then names no class |
| field | `inner` | `W<U>?`; only the subclass of `W<i32?>` has a field `shared Box?` |
| field | `grow`, `growbase` | `Node<U>?` and `Base<…>?`, whose type arguments grow without end |
| argument | `i32`, `i32n`, `yes`, `arg`, `self` | `i32`, `i32?`, a class that meets the constraint and one that does not, a class with a field of the checked type |
| argument | `deep` | `i32` with nine times `[]` |
| argument | `t`, `tt` | the type parameter `T` of the checking class, without and with `Transferable` |
| fit | `same`, `plain` | the head with the argument for `U`; `Base<…>` with the argument itself |
| use | `inside` | in a vector of arrays of `X?` (`X?[3][]`) as the type argument for `T : Transferable`: R-7.26, and the message names the class all the same |
| use | `bound`, `with`, `channel` | type argument for `T : Transferable`, input of `spawnWith`, element of a channel: R-7.26 |
| use | `spawn` | captured in `Thread::spawn`: R-16.9 |
| use | `exception` | field of an exception class: R-16.10 |

The model puts closed types in the place of every open type parameter instead of computing with open ones like the checkers; so its verdicts follow from the definition in R-16.7 and not from the procedure of the checkers. Before the first run, a reader who knew only chapters 4, 6, 7 and 16 and this catalog judged 120 cases spread over all values (`fr-model/transfer/crosscheck.txt`): 113 verdicts agree, six concern the rest of types that grow without end (R-16.7/k, made precise since), one concerns question F-56. Since its decision (§24ab), the checked type is rejected with a constraint `T : Transferable` also if a class counts only with a `T` that is not transferable. `fr-model/transfer/compare.py` compares random programs with the same model.

### 2.3 Resolution and inference

`combos.py --calls` (M69) checks R-4.44, R-7.17, R-7.28 and R-10.18. A case is a call with its arguments and the variants it can mean. The identifier is `call/arguments/variants`: `static/i8,lit/T.T+i64.i64` is `f(b, 1)` with `f<T>(T, T)` and `f(i64, i64)`. Compared are the verdict, the chosen variant, `T` and the kind of error, the two orders of the variants and those of the arguments, and in the runtimes what arrives in the method.

| Dimension | Value | Meaning |
|---|---|---|
| Call | `static`, `method`, `ctor`, `base` | static method, instance method, constructor with `new` and with `base(…)` |
| Call | `mixin`, `asmixin` | method with a body from a mixin, called through the class and through the mixin type |
| Call | `inherited`, `imported`, `hidden` | the first variant is inherited, imported or not visible from outside |
| Call | `above` | the first variant is a static method of the base class, the others stand in the subclass |
| Call | `where`, `holds` | the first variant has a `where` clause that the receiver does not satisfy or satisfies |
| Call | `body`, `bound`, `given` | `T` belongs to the class: a call in the body of `K<T>` and `K<T : Comparable<T>>`, also of methods with a `U` of their own; a call through `K<i64>` |
| Argument | 67 values | variables, number literals, `null`, `[]`, array and tuple literals, choices, lambdas, classes with one or two mixins |
| Argument | 20 values with `p-`, `l-`, `f-` | tuple and array literals and lambdas with `null` or a second type in one of their parts |
| Argument | 19 values with `h-` | what an argument can give away: own, borrowed, new, shared and weak objects, `mut`, choices, lambdas |
| Parameter type | 70 values | basic types, classes, mixins, nullable types, vectors, slices, tuples, function types and the same with `T`, also with several `T` inside each other and with `U` beside the `T` of the class; `Tneed`, `Tcmp` and `Tnew` have a constraint |
| Marker | `mut:`, `own:`, `shared:`, `weak:` | before the parameter type |

Complete are one argument against one and against two variants, with and without markers, two arguments at one generic variant, the literals with several parts at parameter types with several `T`, and the cases with the `T` of the class. Three variants, two arguments with several variants and the other calls are samples with a fixed seed. The model (`fr-model/calls/model.py`) works with terms and knows no checker. Before the comparison, 150 spread cases were judged by a reader who knew only chapters 4 to 8, 10 and 13 (`fr-model/calls/crosscheck.txt`): all verdicts and targets agree, in five cases only the reason has another name. The reader's questions are F-57 to F-69 in section 4; the decisions of 1.1.2027 change none of these 150 cases. After the decisions a second reader judged 120 more cases from the new text alone, 70 of them with a changed answer: here too all verdicts and targets agree, and in seven cases the reader names another reason.

## 3. Invariants

| Invariant | Content | Checks |
|---|---|---|
| INV-1 | A reading borrow creates no write permission: under a parameter without `mut`, a `ref` binding, a loop variable without `mut`, `this` in a method without `mut` and a result `ref T` no place is writable, not even through elements, fields and `shared` references on the path (in the combinations since M59 the access `shared`); only a copy of such a reference is writable (V-8). Supported by R-5.13/b, R-5.13/c, R-5.24/d, R-5.24/t, R-4.49/e, R-4.49/i, R-8.19/l, R-8.19/y, R-8.19/ab. | `combos.py`, `fr-model/places/test_model.py`, `crescc test`, `cresc test` |
| INV-2 | An access (tuple element, field) does not extend the permissions of its origin: what is allowed through `R.0`, `R.0.0` or `R.0.v` requires a write permission on `R` or an object in a temporary value. Supported by R-4.49/e, R-4.49/k, R-8.18/e and R-8.19/w (since the decision on F-1). | `combos.py`, `fr-model/places/test_model.py` |
| INV-3 | A temporary value (literal, call with a value result) and its elements are no writable place: no target, no `mut` argument, no binding; only an object in it is a place. Supported by R-8.19/u, R-8.19/v, R-8.19/w, R-4.49/w, R-5.24/l, R-5.24/m. | `combos.py`, `fr-model/places/test_model.py`, `crescc test`, `cresc test` |
| INV-4 | An invalid write is rejected at compile time, with an error on the line of the operation; at run time only accesses through `shared` roots are checked (V-1, Theorem 5.3). Supported by R-8.1 and Theorems 5.1 to 5.3. | `combos.py`, `fuzz_mut.py`, `crescc test`, `cresc test` |
| INV-5 | A valid program causes no internal compiler error; every program ends with a verdict under R-8.1. Not stated explicitly; follows from R-8.1 (violations are errors, a program without errors is translated) and R-12.6. | `fuzz_lang.py`, `fuzz_mut.py`, `combos.py` |
| INV-6 | Grouping parentheses do not change the meaning (V-14.6, R-5.24/e): `(R).0` has the same verdict and the same output as `R.0`. Exceptions by V-14.6: parentheses around the callee of a call, around a chain with `?.` and around a number literal after a minus. | `variants.py parens`, `combos.py`, `fr-model/places/test_model.py` |
| INV-7 | The three runtimes (`cresc run`, `cresi`, the native program) behave the same in both modes, except for the differences of R-12.5. Supported by R-14.7, R-12.2 to R-12.5. | `combos.py`, `compare_c.py`, `crescc test`, `cresc test` |
| INV-8 | Compaction, specialization and release mode preserve behavior. The chapters do not know compaction and specialization; supported only indirectly by R-12.4 and R-12.5, because they are not among the allowed differences. | `combos.py`, `compare_c.py`, `crescc test` |
| INV-9 | Expressions with effects follow the order of R-8.4 and Chapter 12: calls and indices of the target before the right-hand side, its place after it, a compound assignment with the old value, a tuple target after the right-hand side, every subexpression exactly once. Supported by R-8.2/a, R-8.4/a to /c, R-8.4/m, R-8.8/c, R-8.20/a and R-12.6. | `combos.py`, `fr-model/places/test_model.py`, `crescc test`, `cresc test` |
| INV-10 | Every accepted call has exactly one target. Supported by R-7.17/g, R-7.17/i. `crescc` checks it after every check without errors and otherwise stops with an internal error (R-1.5). | `combos.py`, `crescc test` |

## 4. Questions on the specification

F-1 to F-13 were decided on 17.12.2026 (Design Decisions §24f), F-14 and F-15 on 18.12.2026 (§24g); the chapters are amended. F-16 on 20.12.2026 (§24h), F-17 to F-19 on 20.12.2026 (§24i), F-20 and F-21 on 21.12.2026 (§24j). F-22 to F-24 were decided on 22.12.2026 (§24k), F-25 to F-27 on 24.12.2026 (§24o). F-28 to F-32 were decided on 24.12.2026 (§24n); the implementation is pending (M65). F-33 and F-34 were decided on 27.12.2026 (§24p, §24q). F-35 was decided on 28.12.2026 (§24r), F-36 to F-42 (§24t), F-43 and F-44 (§24u) on the same day, F-45 (§24v), F-46 (§24w) and F-47 (§24x) on 29.12.2026. F-48 to F-54 (§24y) and F-55 (§24z) were decided on 30.12.2026, F-56 on 31.12.2026 (§24ab). F-57 to F-70 were decided on 1.1.2027 (§24ad). F-71 to F-75 were decided on the same day (§24ae). F-112, F-113, F-115 and F-116 (§24ag), F-114 (§24af) and F-117 (§24ah) were decided on the same day. F-76 to F-111 (M70) and F-118 and F-119 (M69) are open.

| Question | Case/statement | Class | Question | Proposal | Decision |
|---|---|---|---|---|---|
| F-1 | R-4.49/k against R-8.18/b, R-8.18/c; cases `const_local/field/*` with a writing operation and `const_local/{elem,paren,nested}/{mut_method,mut_arg,refmut_bind}/{obj,nobj}` (model: open) | laid down contradictorily | R-8.18 says `const` applies deeply: no fields are set and no `mut` methods are called through the variable. R-4.49 says the fields of an object in an element of a `const` variable "stay writable like those of an object in the variable itself", §24e "as writable as". By R-8.18/c the fields of an object in the variable itself are exactly not writable. Is `t.0.v = 7;` (and `t.0.bump()`, `inc(mut t.0)` with an object) allowed for `const (HI, i64) t`? | Align R-4.49 with R-8.18: "The fields of an object in an element of a `const` variable are as little writable as those of an object in the variable itself (R-8.18: `const` applies deeply)." If it is meant otherwise, R-8.18 must name the exception itself. | Adopted: `const` applies deeply, also to fields of an object in an element (R-4.49/k, R-8.18/e). Both checkers also accepted `t.v = 7;` through a field of a `const` variable; fixed. |
| F-2 | `*/*/refmut_bind/nobj/*` (model: error on the line `b = null;`); `*/*/assign/nobj/*` and `take` with `self` under `param_mut`, `refmut_bind`, `loop_mut`, `map_at`, `call_refmut` (model: error); R-8.19/o, R-8.19/ac, R-5.12/a | not laid down | R-8.19/o and R-8.19/ac forbid replacing the object behind a `mut` parameter or a `ref mut` variable "of an object type"; Chapter 5 gives the reason with subtyping (through a `mut` borrow only fields are set, the whole object is never replaced). The chapters do not say explicitly that a nullable object type `Box?` is an object type in this sense; the model assumes it, because the reason holds just as well. Then `b = null;` after `ref mut Box? b = mut P;` is an error in every case, and the cases `refmut_bind/nobj` check only that line. (The helper `U::incN` in `combos.py` no longer replaces the object since 16.12.2026.) | Write "object type, also nullable (`T?`)" in R-8.19. In `combos.py` make the write line of `refmut_bind` for `nobj` `if (b != null) { b.n += 100; }`, so that the cases check the place `P` again. | Adopted: R-8.19/o and R-8.19/ac say "also nullable"; `combos.py` writes through `b` with `if (b != null) { b.n += 100; }`. |
| F-3 | `map_at`, `call_refmut` with `incdec` on `R.0`; `S++` under a call or a temporary value with `rhs_sibling`; R-8.8/a, R-5.24/h, R-4.49/r, R-8.19/v (model: error) | not laid down | R-8.8 allows "an element" as the operand of `++`, and R-4.49/g counts `t.i++` among the write forms. R-5.24/h, R-4.49/r and R-8.19/v speak only of "assignment targets" or "targets". Is `m.at(1).0++` or `h.get().1++` an error? The model treats the operand of `++`/`--` like an assignment target (R-8.12 names both side by side, R-4.46 treats `x++` like `x += 1`). | Add to R-8.8: "The operand is subject to the same restrictions as an assignment target (R-8.19)." | Adopted (R-8.8/e). |
| F-4 | `replace`/`take` with a variable, a vector element, a borrow with a primitive type or a result `ref mut T` as the argument (`replace(mut t, 7)`, `take(mut v[0])`, `replace(mut h.at(), 7)`); R-5.7, V-3, R-8.19/q (model: allowed, except for the object behind a borrow) | not laid down | V-3 and R-5.7 name only fields and, since M54, tuple elements. R-8.13 calls `replace` and `take` built-in functions whose argument is `mut`, and R-8.19/q says what a `mut` argument may be. Does `replace` apply to every place that may be a `mut` argument? | State in R-5.7 (or V-3): "`replace` and `take` take every place that may be a `mut` argument and whose value may be replaced: a variable, a field, an element, a tuple element, a borrow or a result `ref mut T` with a primitive type or `string`; not the object behind a `mut` parameter, a `ref mut` binding, a loop variable with `mut` or a result `ref mut T`." As of M55: both checkers now reject replacing the object behind a borrow with `replace` or `take` (R-8.19/o, R-8.19/ac; tests `n142`–`n146` in Chapter 5); before, they accepted it and the object then had two owners. The rest of the question stays open. | Adopted (V-3, R-5.7/f); since 24.12.2026 for every copyable type instead of only a primitive type and `string`. |
| F-5 | `const_local/self/move/obj/none` (model: accepted) | not laid down | May one move out of a `const` variable (`const Box t = …; Box o = t;`)? R-8.18 forbids only reassignment, `mut` methods and setting fields; afterwards the object would be changeable through `o`. | Allow it explicitly: "Moving out of a `const` variable is allowed; the new owner decides about mutability." Or forbid it explicitly if `const` is to protect the value for its whole lifetime. | Allowed (R-8.18/f). |
| F-6 | `map_at/*/ref_bind/*`, `call_refmut/*/ref_bind/*`; R-5.24/i (model: allowed) | not laid down | R-5.24/i: "`ref` and `ref mut` bind a result `ref T` or `ref mut T` respectively". May `ref` bind a result `ref mut T` for reading (`ref i64 b = m.at(1);`)? "respectively" can be read as a pairing. | "`ref` binds a result `ref T` or `ref mut T`, `ref mut` only a result `ref mut T`; the loan on the receiver has the mode of the method." | Adopted (R-5.24/i). |
| F-7 | R-8.8/c | laid down contradictorily | The German version of R-8.8 says "Der Operand wird nur einmal ausgewertet" (the operand is evaluated only once), the English one does not. The model follows the German one (`v[k++]++` increments `k` once). | Add the sentence to the English version. As of M55: done, the sentence is now in the English version too. | Done in M55. |
| F-8 | `static_const/*/ref_bind/*`; R-5.17/e, R-4.51/k (model: allowed) | not laid down | §17 says the initializer of a `ref` binding is "a place (variable, field or index access)". Is a static constant (`ref i64 b = K::SC;`) such a place? "Local slices" names it as the source of a range. | In R-8.16 or Chapter 5, Section 7: "The initializer of `ref` is a variable, a field, a static constant, an element or a result that can be bound (R-5.24)." As of M55: both compilers reject it (no place); the verdict of the model is "open" until it is decided. | Adopted (R-8.16, R-5.17/j); both checkers changed. |
| F-9 | `map_at/elem/assign/*` against R-8.4 (`k.all()[0] = e;`); R-5.24/h | laid down, but presumably undesired | Under a result `ref mut T` a vector element is an assignment target (`k.all()[0] = e;` stands in R-8.4 as a valid target), a tuple element is not (`m.at(k).0 = e;`), although by R-4.49/b both are "a place like a field" and a field below is a target (`m.at(k).0.v = e;`). The reason in §24c ("an expression that looks like a value changes nothing") applies to both alike. | Either allow tuple elements under `ref mut T` as targets like fields and vector elements, or give the reason for the exception in R-5.24/h. The model follows the text (error). | Tuple elements under `ref mut T` are targets (R-4.49/r, R-5.24/h); both checkers changed. |
| F-10 | R-5.24/f, V-8; `a12_shared_field_under_ref_result.cres` | not laid down | May one write through a `shared` field under a result `ref T` or under a `ref` variable (`s.peek().leaf.bump();`, `r.leaf.bump();`)? V-2 (a path through `shared` becomes a local copy) and V-8 (objects behind a `shared` field stay changeable) speak for it, and so does "Local slices" (a copy of the reference is a place of its own). Both checkers reject it (R-5.10, R-5.13, R-5.9); the test takes the detour `shared Leaf x = s.peek().leaf;`. | Either state in Chapter 5, Section "Write permission of a result", that `κ = ro` also holds through `shared` fields, or apply V-8 there explicitly and adapt both checkers. | First option: reading applies through `shared` fields too (R-5.24/t); the way is a copy of the reference. |
| F-11 | R-5.17/e, R-5.24/j; `ref Item? x = b?.item;` | laid down contradictorily | R-5.17/e requires a place for a `ref` binding, and R-5.24/j says that with `?.` the path is no place. Both checkers still accept the reading binding through `?.` (they reject `ref mut`, n160). | Either allow the reading binding through `?.` explicitly, as for `as` (R-4.23/j) (the result is a borrow or `null`), or reject it in both checkers. | The reading binding through `?.` is allowed (R-5.17/i). |
| F-12 | R-8.4/u; follow-up B-1 | laid down, but not implemented | "The objects on the path of the target stay alive until the end of the statement." When the right side replaces, through a second reference, the `shared` object that the target goes through (`k.inner.ns[0] = Util::swap(j);`), all three runtimes release the old object at once, not at the end of the statement. The value goes correctly into the new one (R-8.4/l). | The runtimes keep the objects on the path until the end of the statement (follow-up B-1), or the statement is weakened to "until the right side has been evaluated". | R-8.4/u stays; all three runtimes now keep the objects until the end of the statement (B-1 implemented). Taken back with F-29 (24.12.2026): the old object is released as soon as its last reference disappears. |
| F-13 | R-8.27, R-5.3; found while going through the mutants of `consume` | not laid down | Do the rules for ownership and borrows hold in unreachable code? `ref Box r = a; return 1; Box b = r;` gives only the warning R-8.27 in both checkers; the flow analysis does not check unreachable statements for ownership, though it does check their types. R-8.27 only says that the program is compiled. | State that unreachable code is checked only for types (then an accepted test with `WARNUNG`), or that all rules hold. | Only names and types are checked (R-8.27/b). |
| F-14 | R-5.25, E-Decompose, I-1; found during the proof of Theorem 5.1 in Lean (M56) | laid down contradictorily | R-5.25 allows decomposing `y : own C` when `C` and its base classes have no destructor. If `y` holds an object of a subclass, E-Decompose loses its fields, and its destructor never runs; Theorem 5.1 (I-1) then does not hold. | Release down to `C`: first the destructors of the subclasses, then their fields in reverse; or decompose only without subclasses of `C`. | Release down to `C` (E-Decompose, V-15, test `l85`; 18.12.2026). |
| F-15 | R-5.22, calculus Section 3.1; found during the proof of Theorem 5.1 in Lean (M56) | not laid down | Section 3.1 tacitly assumes a well-formed class table. Which conditions belong to it (cycles, unknown base classes, inherited fields declared again, unknown classes in types)? | State the conditions explicitly and report them under R-5.22. | As proposed (calculus 3.1, tests `n26` to `n29`; 18.12.2026). |
| F-16 | R-5.24/m, R-5.17/g, R-5.17/k; tests `l34` and `n131`; noticed while planning M59 | not laid down consistently | A reading `ref` binding of a place below a result of type `shared T` is allowed with `?.` or `as` on the path (R-5.17/g, `l34`, `l113`) and an error without them (R-5.24/m, `n131`), although the runtime holds and locks the last `shared` reference until the end of the block in both cases. Should the binding without `?.` be allowed too, or the one with `?.` be forbidden too? | Allow both (R-5.24/m then names only other temporaries); the runtime already does it. Or forbid both, then `l34` is rejected. | Both allowed (20.12.2026, §24h): the reading binding through a value of type `shared T` is allowed without `?.` and `as` too (R-5.24/m, tests `l115`, `l116`); `ref mut` stays an error (`n131`). |
| F-17 | M61, `BufferedWriter`, `TextWriter`; V-11, V-13.61; noticed while planning M61 | not laid down | What does the destructor of a buffered writer do with bytes still in its buffer? An exception in a destructor ends the program (V-11). | (a) write out, an error is lost without an exception; (b) write out, an error ends the program; (c) program error if bytes remain in the buffer outside an unwinding. | (a) (20.12.2026, §24i): the destructor writes out, an error is lost without an exception; `flush()` throws. |
| F-18 | M61, `ByteWriter.writeBytes`; R-13.65, R-13.75, V-13.61; noticed while planning M61 | not laid down | `write` to a closed connection or to a process that has closed its input returns `false` without an exception. Should `writeBytes` from `ByteWriter`, which returns `void`, do the same silently or throw? | Throw (`NetException` or `IOException`), because generic code notices nothing otherwise; or silently do nothing like `write`. | Throw (20.12.2026, §24i); `write`, `writeText` and `writeLine` keep returning `false`. |
| F-19 | R-16.7; M61, `BufferedReader` with a field `own ByteReader`; noticed while planning M61 | not laid down | A mixin type is transferable if every importing class is; a class is transferable if its field types are. If an importing class has a field of the mixin's type, the answer depends on itself. | Greatest fixpoint: transferable as long as no importing class is non-transferable for another reason; or least: not transferable. | Greatest fixpoint (20.12.2026, §24i). |
| F-20 | M62; R-13.76, R-13.128, Section 33 ("time limits in the mixin"); noticed while planning M62 | not laid down | `readWithin` and `readLineWithin` exist only on TCP; `readInto` waits without a limit, and with it every wrapper over a connection (buffer, text, an inflating reader, HTTP). How does general code over `ByteReader` get a time limit? | (a) a settable read limit at the end (`setReadTimeout` on `TcpStream` and `TcpReader`), after which every read without a time of its own throws a `TimeoutException` without losing a byte; (b) no new limit, HTTP reads the body through a class of its own with `readWithin`; (c) a mixin of its own with `readIntoWithin`, also for processes and the console. | (a) (21.12.2026, §24j); processes and the console stay without a limit. |
| F-21 | M62; R-13.31, R-13.60, R-13.140, R-13.141; noticed while planning M62 | not laid down | Text over streams is UTF-8. Which character sets do `TextReader` and `TextWriter` read and write besides, and what happens to bytes and characters that do not exist in the character set? | (a) a fixed set in Cres source (UTF-8, UTF-16 LE and BE, Latin-1, Windows-1252, ASCII), strict with `EncodingException`; (b) in addition the code pages of the system through built-in functions; (c) only UTF-16 and Latin-1. | (a) (21.12.2026, §24j). |
| F-22 | R-4.52, R-5.26; noticed while planning M63 | not laid down | What does `shared` before a copyable tuple or `T?` mean: an object of its own with a counter and a lock, or only a copy? | (a) a copy as today, according to the parts of the tuple; (b) an identity for every tuple under `shared`. | (a) (22.12.2026, §24k): before a copyable type, `shared` changes nothing (R-4.52). |
| F-23 | R-4.41; noticed while planning M63 | not laid down | What does `weak` before a copyable type mean? `lock()` yielded `null` there in all runtimes. | (a) an error where the type is written out, and a copy through `weak T` in general code; (b) a copy everywhere; (c) an error everywhere. | (a) (22.12.2026, §24k; R-4.41/a to R-4.41/c). |
| F-24 | R-8.24, R-5.17; noticed while working on M63 | not laid down | Does a `case` branch that binds a borrow on the data of the variant lend the subject of the `switch`? Both checkers accepted `switch (s) { case Named(b): s = Shape::Dot; print(b.n); }`, and afterwards `b` pointed to a freed object. | (a) a loan until the end of the branch that binds; (b) a loan in every branch; (c) a loan until the last use of a binding. | (a) (22.12.2026, §24k; R-8.24/a to R-8.24/d). |
| F-28 | R-8.24/h; Chapter 5, "Locks for ranges" and "Locks for paths through `shared` references"; noticed while planning M65 | not laid down consistently | Which source does a choice lock at run time? For `f((c ? h : k).p, …)` and `f(c ? g.h.p : g.k.p, …)` only the chosen object is locked, for `f(c ? h.p : k.p, …)`, for `(c ? v : w)[a..b]` and for `switch (c ? h.s : k.s)` both are. | (a) everywhere only the chosen one, at compile time both stay borrowed; (b) everywhere both. | Decided on 24.12.2026: (a) (§24n). Implemented with M65 (26.12.2026). |
| F-29 | R-8.4/a, R-8.4/k to R-8.4/m, R-8.4/u, R-8.20; E-Replace in Chapter 5; noticed while planning M65 | laid down, but presumably undesired | When is the target of an assignment determined? R-8.4 checks it before the right-hand side and determines it again afterwards with the same indices; the calculus determines it once, after the value. | (a) once, after the value, while calls and indices of the target still run before the right-hand side, also for `op=`, `replace` and `take`; (b) once, before the value, and protected until it is known; (c) twice as before. | Decided on 24.12.2026: (a) (§24n). This takes back R-8.4/k and R-8.4/u (F-12). Implemented with M65 (26.12.2026). |
| F-30 | R-8.4/q, R-5.17/m; Chapter 5, "Locks for paths through `shared` references"; noticed while planning M65 | not laid down consistently | When is the container before `[` determined, and what is protected until then? An own one is determined again after an index that calls something, a shared one is locked meanwhile: `p.toks[p.advance()]` runs with an own `p` and throws `BorrowError` with `shared P p`. The source of a range is already borrowed while the bounds run: `f(x.ns[0..x.fresh()])` is an error. | (a) once, after the index and after the bounds, the same for own and shared objects; (b) only after the index, ranges as before; (c) before the index, and protected meanwhile for own objects as well. | Decided on 24.12.2026: (a) (§24n). Implemented with M65 (26.12.2026). |
| F-31 | R-13.110, R-13.122 against R-8.2; noticed while planning M65 | laid down, but presumably undesired | In which order do the source and the arguments of a chain run? `src().seq().take(limit()).sum()` calls `limit` first, then `src`; elsewhere evaluation goes from left to right. `v.seq().take(H::grow(mut v))` therefore changes the source that stands to its left. | (a) first the source, then the arguments in the order of the text, the source of `concat` and `zip` at the position of its stage; (b) as before. | Decided on 24.12.2026: (a) (§24n); an argument that changes a source to its left is then an error (R-5.17). Implemented with M65 (26.12.2026). |
| F-32 | R-13.118, R-13.119; noticed while planning M65 | laid down, but presumably undesired | When do the arguments behind a collecting stage run? So far only after the section before it: in `v.seq().filter((i64 x) => { n++; return x > 1; }).sorted().take(n)` `take` reads the number of elements read, without `sorted` the value before the chain. | (a) all arguments of the chain before the first element; (b) per section as before. | Decided on 24.12.2026: (a) (§24n). Implemented with M65 (26.12.2026). |
| F-33 | R-5.24/f against R-5.24/i and R-8.19/q; cases `rs/{get,turn,first,chain}/{direct,paren}/-/{argobj,bindmut,fbindmut}/*` of `combos.py --results` (model: open); noticed while extending `combos.py` | not laid down | With `Holder<shared Box> h`, `h.get()` (result `ref T`) is a reading borrow of the slot of the reference; the object behind it is a place of its own (R-5.24/f), so `h.get().bump();` and `h.get().n = 5;` are allowed. Does this also hold for `f(mut h.get())` with a parameter `mut Box`, for `ref mut Box b = mut h.get();` and for `ref mut i64 w = mut h.get().n;`? R-8.19/q and R-5.24/i name only results `ref mut T` there. | (a) Allow it as below a `shared` variable; R-8.19/q and R-5.24/i then also name a result `ref T` with `T = shared C`. (b) Forbid it; the way is a copy of the reference (`shared Box b = h.get();`). State of 27.12.2026: both checkers accept all three forms, and every runtime changes the object. | Decided on 27.12.2026: (a) (§24p). Nothing changes in the checkers. |
| F-34 | R-6.16; noticed with the source of a chain behind `as` | not laid down | Does an index behind `?.` belong to the rest of the chain? R-6.16 names fields and calls as the rest (`a?.b.c(f())`) and says nothing about `[`. Both compilers rejected `p?.v[i]` with R-6.2, because they read `p?.v` before it as a whole expression of type `T[]?`; `p?.v.at(i)` on an own class was allowed. | (a) Yes: `p?.v[i]` has type `T?`, `p?.v[a..b]` has type `Slice<T>?`, and for `null` the index and the bounds do not run. (b) No: `[` ends the chain, and the way is a narrowed variable. | Decided on 27.12.2026: (a) (§24q). |
| F-35 | R-5.17/k, R-5.24/m and F-16 against R-8.9; noticed while fixing the choice with an own and a shared side | not laid down | A choice has the type `shared T` as soon as one side is shared (R-8.9). Does that make it a “value of type `shared T`” below which `ref` may bind a place? Both checkers accepted `ref string[] r = (c ? a : s).items;` with an own `a` and a shared `s`, and also `(c ? new Box() : s).items` and `(n ?? a).items` with `shared Box? n`. If the value comes from the own side, no reference holds it, and `r` then reads a freed object. | (a) An error, as with two own sides. (b) Allow it and lend `a` until the end of the block; a new object in the side stays an error. | Decided on 28.12.2026: (a) (§24r). Both checkers are adapted (R-5.17/q, tests `n440` to `n448`, `l254`). |
| F-36 | R-4.44; review of the state 5fdcb7f5 (CRES-016) | laid down contradictorily | Which type does `T` get in `f<T>(T a, T b)` if only number literals name it and they would have different types by themselves? By R-4.44 the order of the arguments does not matter; nevertheless `f(2147483648, 1)` was allowed and `f(1, 2147483648)` an error. | (a) The widest type, and numbers in array literals count as well; (b) an error as with two variables; (c) the first literal decides as in `[1, 2147483648]`. | Decided on 28.12.2026: (a) (§24t). |
| F-37 | R-4.44; `l18_overload_resolution.cres`; the same review (CRES-020) | laid down, but presumably undesired | May an argument for `T` be converted if another one determines `T` as `T[]`, `Box<T>` or in a function type (`f(v, n)` with `f<T>(T[] v, T x)`, `i64[] v` and `i32 n`)? R-4.44 forbade every conversion between the arguments, both compilers allowed this one. | (a) Yes, lay it down; (b) no, the types must be equal. | Decided on 28.12.2026: (a) (§24t). |
| F-38 | R-8.16, R-8.21, R-8.22; the same review (CRES-022) | not laid down | What holds for a declaration that forms the whole branch or loop body by itself (`if (c) i32 x = 1;`)? The rule named only the end of the surrounding block. | (a) Branch and body count as a block of their own (this is how it was implemented); (b) forbid it. | Decided on 28.12.2026: (b) (§24t). |
| F-39 | R-13.115; the same review (CRES-033) | not laid down | May the width of a format specifier begin with a zero (`{n:00}`, `{n:003}`)? | (a) No, it goes from 1 to 999; (b) yes, the first zero is always the padding, and any digits follow. | Decided on 28.12.2026: (a) (§24t). |
| F-40 | R-11.23, R-11.24; the same review (CRES-034) | not laid down | Which names may a condition of `#if` contain, and where does the word of a directive end? Every keyword counted as a symbol that is not set (`#if true` was false), and `#if_debug` meant `#if _debug`. | (a) `true` and `false` have their value, every other keyword is an error; (b) every keyword is an error; (c) as before. In (a) and (b) the word reaches as far as an identifier. | Decided on 28.12.2026: (a) (§24t). |
| F-41 | R-13.13, R-13.98, `Text::isBlank`; the same review (CRES-035) | not laid down | Which characters are white space for `trim`, `trimStart`, `trimEnd` and `isBlank`? | (a) The 25 for which `char.isWhitespace()` is true (this is how it was implemented); (b) the four of Chapter 2. | Decided on 28.12.2026: (a) (§24t). |
| F-42 | Chapter 13, Section 4; R-1.1; the same review (CRES-036) | not laid down | Three paragraphs about `StringView` had no rule number and were therefore not binding. Where should they stand? | (a) In a rule of their own; (b) in R-13.13. | Decided on 28.12.2026: (a) as R-13.148 (§24t). |
| F-43 | R-4.23/d and R-4.23/h against R-8.9; noticed while fixing the choice with an own and a shared side | not laid down | A choice has the type `shared T` as soon as one side is shared (R-8.9). Does `as` pass it on because of that? Both checkers accepted `shared Der? r = (c ? a : s) as Der;` with an own `a` and a shared `s` without moving `a`. If the value comes from `a`, no reference counts it, and `r` then reads a freed object. | (a) An error, like `shared Der? r = a as Der;`. (b) `a` moves into `r`; if the type does not fit, the object is released. | Decided on 28.12.2026: (a) (§24u). Both checkers are adapted (R-4.23/l, tests `n450` to `n462`, `l256`). |
| F-44 | R-8.19 against R-8.9; noticed at the same time | not laid down | Is a tuple element below a choice with an own and a shared side a target? With two own tuples `(c ? u : v).1 = 7;` is an error, with two shared ones it is not. With an own `u` and a shared `w` both checkers accepted `(c ? u : w).1 = 7;`; if `u` was chosen, the assignment was lost without a message. | (a) An error as soon as one side is own. (b) Never a target below a choice. (c) The assignment reaches the chosen tuple, then also with two own ones. | Decided on 28.12.2026: (a) (§24u). Both checkers are adapted (R-8.19/aj, tests `n463` to `n471`, `l257` to `l259`). |
| F-45 | R-4.41 and V-13 against R-8.9; noticed in the checks for F-43 and F-44 | not laid down | A choice has the type `shared T` as soon as one side is shared (R-8.9). Does it fit a `weak` target because of that? Both checkers accepted `weak Box? w = c ? a : s;` with an own `a` and a shared `s` and moved `a`. If the value came from `a`, `w.lock()` always yielded `null`, although `w` still held the object. `weak Box? w = a;` is an error. | (a) An error, like `weak Box? w = a;`. (b) Allowed; `w` is then dead at once. | Decided on 29.12.2026: (a) (§24v). Both checkers are adapted (R-4.41/f, tests `n472` to `n485`, `l262`). |
| F-46 | R-5.17, two passages in Chapter 5: "Locks for ranges" against "Locks for paths through `shared` references"; noticed in the run of all mutants | laid down contradictorily | Does a range as an argument of a built-in method that calls nothing lock its object? By one passage every argument locks for the duration of the call, by the other such methods lock nothing. In `cresc`, `cresi` and natively `string::join(",", h.k.parts[0..2])` locks the object and `string::join(",", h.k.parts)` does not. | (a) It stays that way, and the text says so. (b) The whole vector locks as well. (c) The range does not lock either. | Decided on 29.12.2026: (a) (§24w). No program behaves differently because of it (R-5.17/r, tests `l221`, `l224`). |
| F-47 | R-14.2; follow-up of the review at the state 4ac003a7 (CRES-044) | not laid down | Does an underscore belong between the number and the description of a test name? R-14.2 did not name it and showed it only in the example; all tools rejected `l01probe.cres`. | (a) Yes, and the description is not empty; (b) no, the tools accept `l01probe.cres` as well. | Decided on 29.12.2026: (a) (§24x). |
| F-48 | R-7.17 against R-4.22; review at the state eac5363d (CRES-048) | not laid down | Which rank does a value of a primitive type or a `string` have at a parameter of type `Equatable<T>`, `Comparable<T>` or `Hashable`, and does a number literal match? The table named only classes. | (a) Rank 2, a literal counts with its default type; (b) a rank of its own after the upcast. | Decided on 30.12.2026: (a) (§24y). |
| F-49 | R-16.7 against R-4.52; the same review (CRES-054) | laid down contradictorily | Does `shared` before a copyable type make a value non-transferable? R-4.52 says that it changes nothing, R-16.7 counted every `shared`. A class with a field `shared i32` was blocked, a variable of this type was not. | (a) No, the type behind it counts; (b) yes, everywhere. | Decided on 30.12.2026: (a) (§24y). |
| F-50 | R-13.116 against R-13.114; the same review (CRES-056) | laid down contradictorily | How many parts does an element have after `flatMap`? The text said one, all runtimes took those of the inner chain. | (a) As many as the inner chain; (b) one, inner chains with several parts are an error. | Decided on 30.12.2026: (a) (§24y). |
| F-51 | R-13.111; the same review (CRES-058) | not laid down | What does `skip(n)` on a chain yield with `n` below 0? | (a) All elements, like `Iter::skip`; (b) `ArgumentException`. | Decided on 30.12.2026: (a) (§24y). |
| F-52 | R-13.59; the same review (CRES-059) | not laid down | Which position does `Hex::decode` report for an odd length and an invalid character? | (a) The first invalid character, the end only if there is none; (b) always the end. | Decided on 30.12.2026: (a) (§24y). |
| F-53 | R-13.60, V-13.51; the same review (CRES-060) | not laid down | In which unit does the position of an `EncodingException` count for `Utf16::fromUnits`? | (a) In `ui16` units, in bytes for `decode`; (b) in bytes everywhere. | Decided on 30.12.2026: (a) (§24y). |
| F-54 | R-13.138; the same review (CRES-062) | not laid down | Does an input that exactly fills the empty buffer of a `BufferedWriter` go past the buffer? | (a) No, it stays in it until the buffer is written out the next time; (b) yes. | Decided on 30.12.2026: (a) (§24y). |
| F-55 | R-16.7 against R-7.26 and R-16.8; noticed in the counter-check of the same review | not laid down | A subclass does not count if its type arguments do not satisfy a constraint. Does that also hold for the constraint `Transferable`? With `class Child<U : Transferable> : Base<U>`, which has a field with `shared`, and `class Item { Base<Item>? other; }`, `Item` would then be transferable exactly if `Item` is not. | (a) No, `Transferable` excludes no class; (b) yes, and a contradiction makes the type non-transferable. | Decided on 30.12.2026: (a) (§24z). |
| F-56 | R-16.8 and R-16.7 with F-55; case `sub2/other/new/shared/tt/same/channel` and all cases with the argument `tt` that the model then rejected only with the reading `any`; noticed in the cross-check for M68 and in the random comparison (seeds 13697 and 15727 of the kind `generic`) | not laid down | Does the constraint `Transferable` count when other types are in question? *In the checking method:* with `class Kid : Base<shared Box>`, which has a field with `shared`, and `void f<T : Transferable>(Base<T> x)`, `Base<T>` is non-transferable only if `T` can stand for `shared Box`. A call with this type argument is an error under R-7.26; both checkers reject `Base<T>` in `f` all the same. *At the class below:* with `class Kid<U : Transferable> : Base<U?>` and a field `U?`, both reject `Base<shared Box?>` (F-55), but accept `Base<T>` without a constraint on `T`, although `T` can stand for `shared Box?`. With two type arguments it depends on their order: with `class Kid<U : Transferable> : Base<U?, U?>`, `Base<T, T?>` is allowed and `Base<T?, T>` is not. | (a) Yes: only types count that can be transferable; more generic code is allowed. (b) No, `Transferable` excludes nothing anywhere; the checkers then also reject `Base<T>` and `Base<T, T?>` from the second example. (c) It stays as it is. | Decided on 31.12.2026: (b) (§24ab). None of this was unsafe: there is no value of the class `Kid<shared Box>` with a violated constraint (R-7.26). |
| F-57 | R-7.17, R-4.40, R-4.22, R-4.6; cases `static/i32q/i64q`, `static/circleq/shapeq` | not laid down | Does a nullable value fit another nullable type? R-4.40 only names `T` at `T?`. With `f(Shape? x)` and a variable `Circle? c`, `f(c)` is allowed today, and so are `i32?` at `i64?` and `i32[]?` at `Slice<i32>?`. The conversion below the `?` counts as the rank (`i32?` at `i64?`: 1). With `f(Circle? x)` and `f(Shape? x)`, `f(new Circle())` and `f(null)` choose the first variant, because `Circle?` counts as more special. | (a) Yes, as today: if `S` can be converted to `T`, so can `S?` to `T?`, with the same rank. (b) Only for objects, not for numbers. (c) No. Proposal: (a). | Decided on 1.1.2027: (a) (§24ad). |
| F-58 | R-7.17, R-4.44, R-4.51; case `static/empty/Tv+s32` | not laid down | Does a generic variant drop out whose `T` cannot be derived, if another one fits? R-7.17 says so only for constraints that are not satisfied. Today yes: with `f<T>(T[] x)` and `f(Slice<i32> x)`, `f([])` chooses the second one. If `T` can be derived but is no allowed type argument, the variant does not drop out today: with `f<T>(T x)` and `f(Slice<i32>? x)`, `f(v[0..1])` is the error R-4.51. | (a) Both drop out. (b) As today. (c) Both are errors. Proposal: (a); a call cannot mean a variant without a valid `T`. | Decided on 1.1.2027: (a) (§24ad). |
| F-59 | R-4.44 (stages 3 and 4), R-7.17, R-8.9; case `static/i64,cond/T.T` | not laid down | Does a choice between number literals count like a number literal when deriving? With `f<T>(T x, T y)` and `i8 b`, `f(b, 1)`, `f(b, (1))` and `f(b, -1)` are allowed today, but `f(b, yes ? 1 : 2)` is an error: the choice names `i32` on stage 3. With `f(i8 x, i8 y)` the same call is allowed, and as elements (`yes ? [1] : [2, 3]` for `T[]`) the numbers count like literals. | (a) Yes, a choice of number literals only counts on stage 4. (b) No, as today. Proposal: (a). | Decided on 1.1.2027: (a) (§24ad). |
| F-60 | R-4.44 (stage 1), R-4.22, R-13.8; case `static/i32/Teq` | not laid down | Does a value of a primitive type name `T` for `Equatable<T>` or `Comparable<T>`? With `f<T>(Equatable<T> x)`, `f(n)` with `i32 n` is the error R-4.44 today, although `n` fits `Equatable<i32>`. A class that imports `Equatable<Foo>` names `Foo`. With `f<T>(Equatable<T> x, T y)`, `f(1, b)` with `i8 b` is an error, because only `b` counts. | (a) Yes, on stage 1, a number literal with its default type. (b) No, as today. Proposal: (a). | Decided on 1.1.2027: (a) (§24ad). |
| F-61 | R-7.28 against R-4.44, R-4.41, R-4.52, R-6.20; cases `static/h-sharedq/shared:T`, `static/h-sharedq/weak:T` | laid down inconsistently | What does a shared argument name? (1) R-7.28: a borrowed `shared Circle` names `Circle` "if no other argument determines `T`". R-4.44: two arguments on stage 3 with different types are an error. With `f<T>(T x, T y)`, `f(s, e)` with `shared Circle s` and `Shape e` is an error today. (2) At `shared T` and `weak T`, `shared Circle` names `Circle` today, but `shared Circle?` names `shared Circle?`; `f<T>(weak T x)` therefore rejects it. No sentence says anything about either. (3) That `Circle?` names the type `Circle` for `T?` is not said anywhere either. | (a) R-4.44 holds, and the form of the parameter takes up the same one of the argument, also below `?`: `shared Circle?` names the type `Circle?` at `shared T` and `weak T`. (b) As today, added to the text. Proposal: (a). `f<T>(weak T x)` then still rejects `shared Circle?`, because `weak (Circle?)` is no type for a value that can be `null`. | Decided on 1.1.2027: (a) (§24ad). |
| F-62 | R-4.44 (stage 2), R-4.35, R-4.40; cases `static/pairll/Tpp`, `static/pairbl/Tpp`, `static/pairnull/Tpq` | not laid down | Which element of a tuple literal names `T`? Today the first one that has a type: with `f<T>((T, T) x)` and `i64 l`, `f((l, 1))` is allowed, but `f((1, l))` is an error because `1` already names `i32`; `f((l, b))` with `i8 b` is allowed, `f((b, l))` is not. By the text the type of the whole literal without a context counts. Then `f((l, b))` would be an error, and with `f<T>((T, string?) x)` so would `f((l, null))`; both are allowed today. | (a) Every element counts like an argument of its own: `f((1, l))` gives `i64`, `f((l, b))` and `f((b, l))` are errors (two types on one stage). (b) As today. Proposal: (a); the order then does not count here either. | Decided on 1.1.2027: (a) (§24ad). |
| F-63 | R-7.17; cases `static/lit,lit/T.hash+hash.i32`, `static/lit,lit/hash.i32+eq32.i64` | not laid down | What is a tie? (1) With `f<T>(T x, Hashable y)` and `f(Hashable x, i32 y)`, for `f(1, 2)` each variant is better at one place. Today that is no tie, so the call is ambiguous. (2) With `f(Hashable x, i32 y)` and `f(Equatable<i32> x, i64 y)`, for `f(1, 1)` both have rank 2 in the first argument and neither type is more special. Today that counts as equally good, and the first variant wins through the second argument. | (a) Both as today: a tie means that neither of the two variants is better for any argument. (b) In (1) the non-generic one wins. (c) In (2) the call is ambiguous. Proposal: (a). | Decided on 1.1.2027: (a) (§24ad). |
| F-64 | R-7.17; cases `static/list/T+Tv`, `static/circleq/T+Tq` | not laid down | When is a parameter type more special? (1) If the types are equal after inserting `T`, nothing decides today: with `f<T>(T x)` and `f<T>(T[] x)`, `f([1, 2])` is ambiguous, and so is `T` beside `T?` with a nullable value. (2) Vectors and tuples are not compared by their parts: with `f(i32[] x)` and `f(i64[] x)`, `f([b])` with `i8 b` is ambiguous, although with `f(i32 x)` and `f(i64 x)`, `f(b)` chooses the first one. | (a) Both as today, with an example in the text. (b) In (1) the more exact pattern wins (`T[]` before `T`). (c) In (2) the parts count. Proposal: (a); (b) and (c) can be added later without changing a valid program. | Decided on 1.1.2027: (a) (§24ad). |
| F-65 | R-7.17 (rank 0 and composed arguments), decision of 24.12.2026 on R-7.17; case `static/listn/v64+a64` | laid down inconsistently | Which rank has an array literal whose type without a context is already the parameter type, but whose elements are converted? `[l, n]` with `i64 l` and `i32 n` has the type `i64[]`. By rank 0 ("the same type", "a literal with its default type") it fits `i64[]` exactly; by the paragraph on composed arguments it has the worst rank of its elements, that is 1. Today the second holds: with `f(i64[] x)` and `f(i64[2] x)`, `f([l, n])` is ambiguous. | (a) The worst rank of the elements, as today. (b) Rank 0. Proposal: (a), with a sentence in the text that for literals only their elements count. | Decided on 1.1.2027: (a) (§24ad). |
| F-66 | R-4.44, R-4.52, V-9; case `static/h-vecshared,h-own/Tv.T` | not laid down | May an own object go to a parameter `T` if `T` stands for `shared Circle`? With `f<T>(T[] x, T y)`, `shared Circle[] v` and `Circle c`, `f(v, c)` is allowed today: `T` is `shared Circle`, and `c` becomes a shared value in the process, so it is moved. V-9 demands that the target is "explicitly" `shared`, R-4.52 lets the type argument decide. | (a) Yes, as today. (b) No, the argument has to be `shared` already. Proposal: (a); `List<shared Circle>` behaves the same with `add(T x)`. | Decided on 1.1.2027: (a) (§24ad). |
| F-67 | R-7.17, R-7.26, R-7.30 | not laid down | Does a variant drop out whose `where` clause the receiver does not satisfy? With `class Q<T> { void f(i32 x) where T : Copyable { } void f(i64 x) { } }` and `Q<Circle> q`, `q.f(1)` chooses the first variant today and reports R-7.26, although the second one fits. For the constraints of a method's own type parameters R-7.17 says that the variant drops out. | (a) Yes, as with its own constraints. (b) No, as today. Proposal: (a). | Decided on 1.1.2027: (a) (§24ad). |
| F-68 | R-7.24, R-4.42, R-4.22, R-13.8; case `bound/tx/Teq` | not laid down | Does a value of the type parameter `T` fit the mixins of its constraints? In `class R<T : Comparable<T>>` with `T x`, `a(x)` for `a(Comparable<T> x)` and `b(x)` for `b(Equatable<T> x)` are allowed today, `h(x)` for `h(Hashable x)` is not. R-7.24 does not list the conversion among what is allowed, R-4.42 calls `T` a subtype of its constraints. R-13.8 does not convert a tuple to `Equatable<…>`; through generic code it works. | (a) Yes, as today, with rank 2. (b) No. Proposal: (a), added to R-7.24. | Decided on 1.1.2027: (a) (§24ad). |
| F-69 | R-7.16, R-7.13, R-4.52 | not laid down | When are two parameter lists equal if type parameters or inheritance are involved? Today: (1) names and constraints of the type parameters make no difference: `f<T>(T x)` beside `f<U>(U x)` or `f<T : Comparable<T>>(T x)` is an error. (2) Their number does: `f<T>(T x)` beside `f<T, U>(T x)` is allowed, although `U` can never be derived. (3) `f<T, U>(T x, U y)` beside `f<A, B>(B x, A y)` is allowed, and every call is ambiguous. (4) `f(i64[] x)` beside `f(shared i64[] x)` is allowed, although `shared` before `i64` changes nothing. (5) `f(own Circle x)` in a subclass beside the inherited `f(Circle x)` reports R-7.13 instead of R-7.16. | (a) Lists are equal if they differ only in the names, order, number and constraints of their type parameters; (4) stays allowed (R-4.43). (b) As today. Proposal: (a), because no program can call the variants from (2) and (3). | Decided on 1.1.2027: (a) (§24ad). |
| F-70 | R-7.17, R-6.18 | not laid down | Is `null` on the left of `??` an end of the choice? With `one(ui64 x)` alone, `one((b ? 1 : null) ?? 2)` is allowed, because every end adapts. With `n(ui64 x)` and `n(string x)`, `n((b ? 1 : null) ?? 2)` fits no variant today: without a context the choice has type `i32`, so the ends count, and `null` does not fit `ui64`. R-7.17 only says that the `?` on the left does not count. | (a) `null` does not count there, because it is never the value of `??`; `n` chooses `ui64`. (b) As today. Proposal: (a). | Decided on 1.1.2027: (a) (§24ad). |
| F-71 | R-7.17, R-16.14; after F-58 | not laid down | Does a generic variant drop out whose type parameter becomes the element type of a channel if a nullable `T` is derived? With `f<T>(T x)`, whose body calls `Channel<T>::open(1)`, and `f(i64? x)`, `f(q)` with `i32? q` chooses the first variant today and reports R-16.14. F-58 only names type arguments that their type forbids; the obligation from R-16.14 arises from the bodies. | (a) No, as today: resolution depends on the signatures only. (b) Yes. Proposal: (a), because with (b) a body would change which variant a call means. | Decided on 1.1.2027: (a) (§24ae). |
| F-72 | R-6.18, R-4.40; case `static/elsenull/T` without the choice | not laid down | What is `null ?? 2` without a target? R-6.18 demands a type `T?` on the left, but by R-4.40 `null` has none. `var x = null ?? 2;` is allowed today and has the type `i32?`; `ui64 x = null ?? 2;` is the error R-6.1. | (a) An error: `null` on the left of `??` has no type. (b) The type of `b`. (c) As today. Proposal: (a), because the expression is always `b`. | Decided on 1.1.2027: (a) (§24ae). |
| F-73 | R-4.44 (stage 1), R-7.24; after F-60 | not laid down | In the body of `class K<T : Comparable<T>>`, does a value of type `T` name the type `U` for `g<U>(Comparable<U> x)`? It fits `Comparable<T>` (F-68), and a class and, since F-60, also a number name their type there. Today `g(x)` is the error R-4.44. | (a) Yes, `U = T`. (b) No, as today. Proposal: (a). | Decided on 1.1.2027: (a) (§24ae). |
| F-74 | R-6.18 against R-8.9; case `static/elseobj/shape` | laid down contradictorily | May the fallback of `??` have a base class? With `Circle? c` and `Shape e`, `e` fits neither `Circle` nor `Circle?`; by R-6.18 `c ?? e` is therefore an error. The same sentence says "as for `?:`", and by R-8.9 `yes ? c : e` has the type `Shape`. Both checkers accept `c ?? e` with the type `Shape`; for numbers (`i8? q`, `q ?? 300`) it is an error. | (a) Allowed, with the type of the base class, added to the text. (b) An error. Proposal: (a), as today. | Decided on 1.1.2027: (a) (§24ae). |
| F-75 | R-7.13, R-7.16, R-7.17; after F-69 | not laid down | What applies to static methods with equal parameter lists in a class and its base class? Today the one of the subclass hides the inherited one if the lists are also equal in their markers. If only `own` stands between them (`f(own Circle x)` beside `f(Circle x)`) or another order of the type parameters, both are visible and a call is ambiguous. R-7.13 only says that static methods are never virtual. | (a) Equal lists by R-7.16 hide, in these cases too. (b) They are an error at the declaration. (c) As today. Proposal: (a). | Decided on 1.1.2027: (a) (§24ae). |
| F-76 | R-13.58, R-13.59, R-13.60, R-13.143 | not laid down | Which `position` does the `EncodingException` of an invalid text carry, and which of several errors is reported? Today it is, for `Base64`, the position of the first character that does not fit: a foreign character, a surplus `=` or characters behind the padding (`QQ==QQ==`: 4, `QUJD=`: 4, `====`: 0), with leftover bits that are set the last character before the padding (`QR==`: 1), with missing padding the length (`QQ`: 2, `QQ=`: 3), also if leftover bits are set at the same time (`QR`: 2). `decodeUrl` takes no padding or exactly the fitting one. In UTF-16 an odd number of bytes counts at the last byte. Otherwise the first error in the order of the input is reported everywhere. | (a) As today, added to the text. (b) Leave the position open. Proposal: (a); `position` is a value for programs. | Open since 1.1.2027. |
| F-77 | R-13.13, R-13.40 | not laid down | How does a Σ become lower case, and what is the “first letter” of `capitalize`? Today the condition Final_Sigma of Unicode applies: `Σ` alone becomes `σ`, behind a letter with upper and lower case at the end of a word `ς`, also in `ΑΣ1`. `capitalize` puts the first character into upper case, even if it is no letter, with the full mapping (`ßA` becomes `SSa`, `ǆ` becomes `Ǆ`), and the rest into lower case on its own (`ΑΣ` becomes `Ασ`). | (a) As today. (b) `capitalize` looks for the first letter and keeps the context of the word (`ΑΣ` becomes `Ας`). Proposal: (a). | Open since 1.1.2027. |
| F-78 | R-13.37, R-13.41 | not laid down | What do `exp`, `log`, `pow`, the trigonometric functions and `hypot` give for NaN, ±0, ±∞ and outside their domain? The chapter names none of it. Today they are the values of IEC 60559 (annex F of C): `pow(1, NaN)` and `pow(NaN, 0)` are 1, `log(0)` is −∞, `log(-1)` and `sin(∞)` are NaN, `atan2(0, -1)` is π, `atan2(-0.0, -1)` is −π, `hypot` does not overflow in an intermediate value, and `hypot(∞, NaN)` is ∞. | (a) Lay down these values and leave the accuracy of the others open explicitly (the last digits depend on the C library). (b) Leave everything open. Proposal: (a). | Open since 1.1.2027. |
| F-79 | R-13.30 | laid down contradictorily | What takes precedence if an argument is forbidden and the result would be certain anyway? By one sentence `repeat("", -1)` is a program error, by the next one it is `""`; likewise `splitLimit(s, "", 1)` with an empty separator. Today both are a `FailError`. | (a) The program error takes precedence, as today. (b) The result. Proposal: (a). | Open since 1.1.2027. |
| F-80 | R-13.101 | laid down contradictorily | What do `tryParse`, `digitValue` and `toString` do with a radix outside 2 to 36, and which characters are digits? By the table `tryParse` gives `null` instead of the exception, by the paragraph behind it every other value of the radix throws an `ArgumentException`. Today all three throw. Only `0` to `9`, `a` to `z` and `A` to `Z` are digits. | (a) As today: `null` only replaces the `FormatException`; a wrong radix is a mistake of the program. (b) `tryParse` and `digitValue` give `null`. Proposal: (a). | Open since 1.1.2027. |
| F-81 | R-13.11 | not laid down | Which sign does zero have, and does `parse` read `-NaN`? Today `(-0.0).abs()` is 0, `min` and `max` give the receiver for `0.0` and `-0.0`, `f64::parse` reads `-0`, `-0x0` and a negative value that is too small (`-1.0e-400`) as −0 (as `toString` writes it, unlike the literal `-0`), and `-NaN`, `--Infinity` and `+5` are no numbers; `-Infinity` is one. | (a) As today. (b) `min` and `max` order −0 before 0. Proposal: (a), because both are equal (R-13.7). | Open since 1.1.2027. |
| F-82 | R-13.15, R-13.115 | laid down contradictorily | With what does `{n:04x}` pad if the hexadecimal text begins with a letter? By R-13.115 with zeros, by the function `Fmt::padZero` named there with spaces, because `f` is no digit. Today `$"{255:04x}"` writes two spaces and `ff`, but `$"{16:04x}"` writes `0010`. Today spaces stand before the sign (`-Infinity` on 12: three spaces before it), and a width that is too small or negative changes nothing. | (a) Only `NaN`, `Infinity` and `-Infinity` are padded with spaces; `{255:04x}` is `00ff`, `{-255:05x}` is `-00ff`. This changes the output. (b) As today. Proposal: (a), the rest as today. | Open since 1.1.2027. |
| F-83 | R-13.13, R-13.14, R-13.148 | not laid down | What do `split`, `join`, `substring` and `appendLine` give at their edges? Today `split` keeps empty parts (`",a,".split(",")` has three, `"".split(",")` one), `join` without parts is `""`, `substring` with `start < 0`, `end > length` or `start > end` is an `IndexError`, and `appendLine` appends an LF on every system. | (a) As today. (b) Other values. Proposal: (a). | Open since 1.1.2027. |
| F-84 | R-13.5, R-13.11, R-13.29, R-13.32, R-13.58 | not laid down | Does the wording of `message` and of the report of a program error belong to the behaviour that is laid down? R-12.6 lays down the observable behaviour except for R-12.5, and a message is observable. Today the texts agree in all runtimes but are written nowhere. | (a) The wording is not promised, nor is a number in it (such as the position in the report for an invalid cursor of `Deque`); the class of the exception and its fields are. R-12.5 says so. (b) Lay down every text. Proposal: (a). | Open since 1.1.2027. |
| F-85 | R-13.5 | not laid down | Which constructors do `FormatException`, `ArgumentException` and `IOException` have? Programs throw them and derive from them, but no chapter names them. Today they are `(string message)`, for `IOException` `(string message, string path)`; there is no version with `cause`. | (a) As today, as a declaration in the text. (b) In addition a version with `cause`. Proposal: (a); new methods do not belong to M70. | Open since 1.1.2027. |
| F-86 | R-13.6, R-13.7, R-13.8, R-13.26, R-13.38, R-13.99, R-13.100, R-13.104, R-7.24 | laid down contradictorily | How does generic code compare, and what about NaN? R-7.24 lists only `==` and `!=` for `T : Comparable<T>`, R-13.7 also `<`, `<=`, `>`, `>=`. Today all six are allowed, also on a value whose type is a mixin that imports `Equatable` or `Comparable`. With `T = f64` the operators and `equals` compare by IEEE (`NaN <= NaN` and `NaN == NaN` are false, `0.0` equals `-0.0`; for a tuple R-4.50 applies), also on a value of type `Comparable<f64>`, likewise `Vectors::equals`, `count`, `dedup`, `contains`, `indexOf` and `lastIndexOf`; `compareTo` and `less` order NaN behind all numbers, likewise `minIndex`, `maxIndex`, `minBy` and `maxBy`. `compareTo` of a primitive type, a `string` and a tuple gives −1, 0 or 1. | (a) As today. (b) In generic code the order of `compareTo` applies to the operators. Proposal: (a), so that an expression with `T = f64` means the same as with `f64`. | Open since 1.1.2027. |
| F-87 | R-12.5, R-12.6, R-13.16, R-13.17, R-13.18, R-13.26, R-13.104, R-13.111, R-13.118, R-13.123 | not laid down | How often, in which order and with whom as the receiver does the library call `hash`, `equals`, `compareTo`, the `cmp` of a sort and the predicate of `partitionPoint`? A program can observe it, so R-12.6 demands that it is laid down. R-13.16 and R-13.123 say for `sort` and `PriorityQueue` that it is equal in all implementations; for the other methods this is missing. Today it is equal everywhere, because all of them run the same source (`distinctBy`, for instance, computes the hash of a new key twice). | (a) One sentence for all: number, order and receiver of these calls and the inner order of `PriorityQueue` that depends on them are equal in all implementations and both modes, but they do not belong to the interface and may change with a version of the library; R-12.5 names it. (b) Lay down every sequence on its own. Proposal: (a). | Open since 1.1.2027. |
| F-88 | R-13.9, R-13.42, R-13.104, R-13.105, R-13.112 | not laid down | How often and in which order do `any`, `all`, `fold`, `mapNotNull` and `countBy` of `Iterable`, the helpers in `Iter` and the terminal operations with a key call their lambdas? Today each runs like a `for` loop over the source: the lambda once per element in the order of the source, `any` and `all` end with the decision, `takeWhile` with the first element for which `p` is false (it is not included). `groupBy`, `countBy` and `toMap` call `key` and then `value` per element; of equal keys the first one stays. | (a) As today. (b) Leave it open. Proposal: (a). | Open since 1.1.2027. |
| F-89 | R-13.9, R-13.16, R-13.17, R-13.18, R-13.32, R-13.120, R-13.121, R-13.123 | not laid down | What does the cursor of a collection mean, and what does a foreign one do? Only `Deque` says it. Today it is the position in the pass from 0 for `Map`, `Set`, `Deque` and `PriorityQueue`; `SortedMap` and `SortedSet` pack block and position into it (`seek` behind the last element gives 4294967296). `at` with a cursor without an element is an `IndexError` everywhere, `done` and `next` check nothing. Likewise `pop` on an empty vector and `insert` and `remove` outside are an `IndexError`. | (a) The value is promised only for `Map`, `Set`, `Deque` and `PriorityQueue` (position from 0), not for the sorted collections. `at` without an element is an `IndexError`; what `done` and `next` give for a foreign cursor is not promised. (b) The position from 0 everywhere. Proposal: (a), because (b) costs the sorted collections a search at every step. | Open since 1.1.2027. |
| F-90 | R-13.18, R-13.59, R-13.60, R-13.98, R-13.99, R-13.102, R-13.121, R-13.123, R-13.148 | not laid down | Which declarations do the methods have that the chapter only names (`Set`, `SortedSet`, `PriorityQueue`, `Hex`, `Utf16`, `StringView`, `isEmpty`, `appendInt`, `appendFloat`)? Today `add`, `remove` and `push` give nothing, `remove` of a missing element changes nothing, `Set<T>` imports `Iterable<T, i64>`, `PriorityQueue(false)` is like the constructor without an argument, reading methods of the collections that do not return a borrow (so not `peek`) and all methods of `StringView` are `nodiscard`, as are `any`, `all`, `fold`, `mapNotNull` and `countBy` from `Iterable`. Not `nodiscard` are the methods of `Hex`, `Utf16`, `Fmt`, of the numbers, of `char` and `string` (except `parse`, R-8.15). Moreover, `StringView.trimStart()` and `trimEnd()` give views, and `appendInt` and `appendFloat` are `mut`. `partitionPoint` exists on vectors and slices, not on fixed arrays. | (a) As today, as declarations in the text. (b) `Set.add` and `remove` give `bool`. Proposal: (a); new results do not belong to M70. | Open since 1.1.2027. |
| F-91 | R-13.16, R-13.17, R-13.18, R-13.105, R-13.120, R-13.121, R-13.124 | not laid down | In which order do the collections free, and what remains after an exception? Today: `put` on an existing key first frees the old value, then the new key, the old key stays; `remove` frees the key within the call; a vector is already empty when the first destructor runs in `clear()`; `addAll` acts per element (if the second one throws, the first one stays). If `hash`, `equals` or `compareTo` throws in a `from`, first the current element goes, then the partial collection, then the rest from back to front. `from` inserts in the order of `items`. If the factory of `getOrPut` throws, a `SortedMap`, too, stays as it was. | (a) As today, equal for all collections. (b) Leave the order after an exception open. Proposal: (a). | Open since 1.1.2027. |
| F-92 | R-13.100, R-5.10 | laid down contradictorily | What does `v.addAll(w)` do if `w` is the same vector, reached through a second `shared` reference? R-13.100 calls it forbidden, by chapter 5 a built-in method without a lambda locks nothing. Today it doubles the content (`1, 2` becomes `1, 2, 1, 2`). | (a) As today: the elements that the vector had before the call are appended; written directly (`v.addAll(v)`) it stays an error at compile time. (b) A `BorrowError`. Proposal: (a). | Open since 1.1.2027. |
| F-93 | R-13.26, R-13.27 | not laid down | What do the searches give for several hits and on an unsorted slice, what stays in `dedup`, and what does `sortOrderWith` do with a negative `n`? Today `binarySearch([1, 1, 1, 1], 1)` gives position 2; on an unsorted slice all of them give some position or `null`, without a program error; `dedup` compares with the last element kept, and of every group the first one stays; `sortOrderWith(-1, …)` gives an empty vector. | (a) As today: which position `binarySearch` gives for several hits, and what the three searches give on an unsorted slice, is not promised but equal everywhere (like F-87). (b) `binarySearch` gives the first hit. Proposal: (a); `lowerBound` gives the first one. | Open since 1.1.2027. |
| F-94 | R-13.100, R-13.104, R-13.112 | laid down contradictorily | With what does a sum begin, and how is it added? Today `Vectors::sumFloat` and `Iter::sumFloat` begin with 0, `sum()` of a chain with the first element: `[-0.0]` gives `0` there and `-0` here. All of them add from the front in the element type, every addition by R-4.14: `[100, 100, -100]` as `i8` is an `OverflowError` in debug mode and 100 in release mode. | (a) All of them compute `0 + e₁ + e₂ + …`; `sum()` of `[-0.0]` is then `0`. This changes an edge case. (b) As today. Proposal: (a). | Open since 1.1.2027. |
| F-95 | R-13.10, R-8.23 | not laid down | What does `for (T x : mut c)` with `mut` only before the source demand if `c` is a class? Today both checkers accept every class with `Iterable` (`Deque`, `Map`, `Set` and own ones), and every runtime ends with `InternalError: the class is not iterable`. With `MutIterable` the loop runs and calls `atMut`. | (a) `mut` before the source demands `MutIterable`, otherwise it is the error R-8.23 at the source; `x` stays read-only. (b) `Iterable` suffices; `c` is borrowed mutably, reading uses `at`. Proposal: (a), because in (b) `mut` would have no effect. | Open since 1.1.2027. |
| F-96 | R-13.14, R-13.17, R-13.18, R-13.148 | laid down contradictorily | What may a class have that derives from a class of the library? For `StringBuilder`, `Map` and `Set` R-13.14 does not list a destructor among what is allowed, R-13.17 presupposes it. Today it is allowed and runs before the entries are freed. Allowed constants are only `static const`; a `const` field without `static` is a field and thus an error. One may derive from `StringView`, also with own fields. | (a) As today. (b) A destructor is an error. Proposal: (a). | Open since 1.1.2027. |
| F-97 | R-13.103, R-13.107 | laid down contradictorily | What do `Env::get`, `set`, `unset` and `vars` do with names and values that the system does not know? Today `get` gives `null` for an empty name and one with NUL, but on Windows it finds the hidden variable `=C:` if it exists (for example after a start from `cmd`), although `vars` leaves it out and `set` and `unset` reject a name with `=`. `set` throws an `ArgumentException` also for a NUL in the value; `unset` with a name that is too long does nothing on Windows. `vars` sorts with `<`, also where the system ignores case. | (a) A name with `=` is a missing variable for `get`, too, as for `vars`; the rest as today. This changes `get("=C:")`. (b) Everything as today. (c) `get` throws as well. Proposal: (a). | Open since 1.1.2027. |
| F-98 | R-13.20, R-13.103 | laid down contradictorily | What do `tempDir()` and `currentDir()` give if the environment does not fit? Today `tempDir()` takes `TEMP`, else `TMP`, on Windows and resolves the value against the working directory. But if `TEMP` is empty, it gives `C:/Windows/Temp`, even if `TMP` is set. If the working directory no longer exists (only possible on Linux and macOS), `currentDir()` and `Path::absolute` with a relative path give a wrong path without a report. A name that is no text contains U+FFFD. | (a) An empty variable counts as a missing one, also `TEMP` before `TMP`; without a working directory `currentDir()` and `Path::absolute` throw an `IOException`; otherwise as today. This changes both cases. (b) As today. Proposal: (a), because a wrong path can end up in `Dir::removeAll`. | Open since 1.1.2027. |
| F-99 | R-13.20, R-13.103 | not laid down | Which characters are a drive, and what is the stem of `a.`? `Path::isAbsolute` is described only by examples. Today every letter of Unicode is a drive (`ä:/x` is absolute), a digit is not. `stem("a.")` is `a.`, because the extension is empty. | (a) A drive is a letter `A` to `Z` or `a` to `z`; `stem` is the file name if `extension` is empty. This changes `isAbsolute("ä:/x")`. (b) As today. Proposal: (a). | Open since 1.1.2027. |
| F-100 | R-13.109, R-11.7, R-10.17 | not laid down | Does `S::range(0, 3)` after `using S = cres.core.Seq;` begin a chain, and does a nullable field `Func<R>? seq` count as a field with a function type? Today both yes: `S::range` begins a chain, and `x.seq()` with the nullable field is a call of the field, thus without a check the error R-6.2. | (a) As today. (b) A nullable field does not count. Proposal: (a), because otherwise `x.seq()` would mean something else after a narrowing. | Open since 1.1.2027. |
| F-101 | R-13.110, R-10.7, R-6.13, R-5.3 | not laid down | What does a chain borrow, and for how long? The text names the sources of the chain, of `concat` and of `zip` and a function value as the argument of a stage. Today also: the inner source of `flatMap` is borrowed until the end of the inner chain, a `string` as the source like any other, a function value also as the argument of the terminal operation. What a lambda captures it borrows only for its own call: `filter((i64 x) => { n++; … }).map((i64 x) => x + n)` is allowed and reads the current value. If a later argument moves a captured variable or another lambda ends a narrowing, the lambda that uses it is an error (R-5.3, R-6.2). | (a) As today. (b) Every lambda borrows what it captures until the end of the chain; counting in one stage and reading in the next would be an error. Proposal: (a). | Open since 1.1.2027. |
| F-102 | R-13.110, R-13.111, R-13.112, R-13.122 | laid down contradictorily | Which stages and terminal operations stop early, and what ends then? The text names `take` and an open list. Today only `any`, `all`, `none`, `first` and `find` end early, `min` and `max` read on after a NaN. `take`, `takeWhile` and `zip` read no further in their source, a `concat` behind them runs all the same (`[1, 2, 3].seq().take(2).concat([9])` has three elements). `skipWhile` does not call `p` any more after the first `false`. In the inner chain of `flatMap` every stage begins anew for every outer element, also `enumerate`, `distinct` and `zip`. | (a) As today. (b) After `take` the whole chain ends. Proposal: (a). | Open since 1.1.2027. |
| F-103 | R-13.110, R-13.118, R-13.9 | not laid down | When does a chain call `begin`, `done`, `at` and `next` of a source with `Iterable`? Today like the loop of R-13.10, `at` once per element, even if `count()` or `skip` do not need it. After the last element of `take(n)`, `takeWhile` and a decided terminal operation neither `next` nor `done` follows; with `take(n)` and `n <= 0` none of the four. `zip` begins on the right first, then on the left, reads the left before the right per element, and moves on with the right before the left. A collecting stage stores only the cursor and calls `at` again later, several times while comparing. If the cursor cannot be copied, this is an error at the stage (today with the message for R-5.3). | (a) As today; how often a collecting stage calls `at` is not promised, as in F-87. (b) `at` exactly once per element, there too. Proposal: (a), because (b) would keep borrows across foreign calls. | Open since 1.1.2027. |
| F-104 | R-13.110, R-13.111, R-13.116, R-12.11, V-7 | laid down contradictorily | When does an intermediate value of a chain end? V-7 says: with the statement; R-13.110: with the chain. Today the value under which the source lies ends with the chain (`new Store().items.seq().count() + g()` frees it before `g()`), the intermediate value of an argument (`take(new Lim(2).n)`) before the first element. An own element that `map` replaces, `filter` drops or `flatMap` uses up ends with its pass, several own values of a pass in reverse order, also the parts of an element. | (a) As today, named as an exception in V-7 and R-12.11. (b) Everything until the end of the statement. Proposal: (a), because the source, too, is borrowed only that long. | Open since 1.1.2027. |
| F-105 | R-13.111, R-13.112, R-13.118, R-13.119 | not laid down | When and in which order does a chain free what it keeps: the keys of `sortedBy`, `thenBy`, `distinctBy`, `minBy` and `maxBy`, the store of a collecting stage? Today with the end of the chain. The keys go in the order in which they arrived, those of `thenBy` before those of `sortedBy`, those of `distinctBy` like a `Set`; `minBy` and `maxBy` free the losing key at once, before the element if the new one loses, otherwise after it. What is left in the store goes from back to front in the sorted order for the sorting stages, otherwise and after an exception in the order of arrival; of elements with several parts all last parts go first. `chunked` and `windowed` keep own values until the end of the chain. | (a) As today. (b) Promise only the end of the chain, leave the order among them open. Proposal: (a), so that R-12.6 stays without an exception. | Open since 1.1.2027. |
| F-106 | R-13.110, R-5.17 | not laid down | How long does the inserted lambda of a stage lock a `shared` element? R-13.110 binds the parameter as `ref T p = element;`, and such a binding otherwise holds until the end of the block. Today it ends with the body of the lambda: after `filter((D d) => d.ok)`, `forEach((shared D e) => { e.bump(); })` may change the object, in both spellings of the lambda. | (a) As today. (b) Until the end of the pass. Proposal: (a), because the insertion should not be visible. | Open since 1.1.2027. |
| F-107 | R-13.111, R-10.14, V-9 | not laid down | May a parameter of a stage's lambda be `own T` or `shared T` if the element is an own value? Today `own T` takes the element at every place except in `flatMap`, where it is an error by R-13.114; if it is still needed afterwards (`filter((own Box b) => eat(b)).toVector()`), this is the error R-5.3. `shared T` is an error as long as the element is an own object, although `for (shared T x : chain)` accepts it. | (a) As today; sharing works with `own` and an assignment to a shared target, or with `map`. (b) `shared T` is allowed at the last use as well. Proposal: (a). | Open since 1.1.2027. |
| F-108 | R-13.111, R-13.113, R-13.116 | not laid down | Three questions about elements with several parts and about `mut`. Does `concat` decide per part whether it is an own value? Today yes. May a name of the destructuring have a wider type than the part (`for ((i64 i, i64 x) : v.seq().enumerate())` over `i32[] v`)? Today yes, also in `for` over tuples and entries (`for ((i64 a, i64 b) : t)` over `(i32, i32)[] t`), although R-4.34 allows no conversion when a tuple is taken apart; `(i64 a, i64 b) = t[0];` is an error. Is `mut` before the chain an error, even if the loop variable has no `mut`? Today yes (R-13.113), likewise `concat(mut w)` (R-13.109). | (a) As today; R-4.34 and R-8.23 say that it holds only in `for`. (b) The destructuring does not convert, not in `for` either. Proposal: (a), because every part is bound on its own like a loop variable. | Open since 1.1.2027. |
| F-109 | R-13.118, R-13.119, R-13.126, R-4.51, R-5.23 | laid down contradictorily | Four questions about `chunked` and `unpack`. Does `chunked` behind another stage store an element that cannot be copied? R-13.118 says yes (as a position), R-13.119 no; today an error at the stage. May `chunked` follow `chunked`, although R-4.51 forbids a slice as an element? Today yes. May a borrow method return a part from `unpack()` or an element of a piece directly behind `seq()`? Today yes, also a primitive value, a `string` and a character of a `string`. Does `unpack` take apart a shared entry? Today yes, an object of a subclass of `Entry` not (R-13.126). | (a) As today; R-4.51 names the store of a chain as an exception. (b) `chunked` behind `chunked` is an error. Proposal: (a); the slices live as long as the chain. | Open since 1.1.2027. |
| F-110 | R-13.122, R-7.17 | not laid down | Which method does `c.seqFrom(k)` take if a class imports `SortedIterable` with two key types or overloads `seek`? Today `seek(k)` is resolved like a written call (R-7.17). | (a) As today. (b) An error at `seqFrom`. Proposal: (a). | Open since 1.1.2027. |
| F-111 | R-13.114, R-4.34, R-4.52 | not laid down | Is the element type for `concat` the same if one side gives `Item` and the other `shared Item`? R-13.114 demands the same type “without conversion” and does not say whether the ownership form belongs to it. Today both checkers accept `items.seq().concat(others)` with `Item[]` and `shared Item[]`, likewise `i64[]` with `shared i64[]`: the element is then a reading borrow of `Item`, and giving it to a `shared Item` is the error R-5.3. `Item` and `Item?` are different. | (a) As today, added to the text: the ownership form does not count. (b) Different ownership forms are an error at `concat`. Proposal: (a), because for reading both are the same, and every other use is reported at its place. | Open since 1.1.2027. |
| F-112 | R-4.44 (stage 2), R-4.40; after F-62; cases `static/l-pnulln/Tvp`, `static/f-pnulln/Tfpv` | not laid down | Does a tuple literal without a type of its own name anything if it stands in an array literal or is the result of a lambda? With `i64 l`, `[(l, null)]` has no type without a context (R-4.40), and by R-4.44 an argument without a type of its own names none. That the elements of `(l, null)` still count one by one is only said for a tuple literal that is the argument itself. Both checkers accept `f([(l, null)])` with `f<T>((T, T[]?)[] x)` and `f(() => (l, null))` with `f<T>(Func<(T, T[]?)> x)`, with `T = i64`. | (a) Yes, as today: for a tuple type the elements count one by one wherever the literal stands. (b) No. Proposal: (a), because `f((l, null))` and `f([(1, null)])` are allowed. | Decided on 1.1.2027: (a) (§24ag). |
| F-113 | R-7.20, R-7.2, R-7.14; from a mutant of `methods_with` | not laid down | What applies in an abstract class if a method that is not public has the same signature as the requirement of a mixin? By R-7.20 the method that satisfies a requirement is `public`. In a concrete class it is therefore an error. With `mixin Named { i32 f(); }` and `abstract class Base { abstract i32 f(); }`, both checkers accept `abstract class K : Base { import Named; }`, and also an abstract class with a private `abstract i32 f();` of its own. The call `k.f()` from outside is then R-7.2, because it means `Base::f`; through `Named` it works. Yet by R-7.20 an open requirement counts as an abstract method of the class, and mixin methods are always `public` (R-7.2). | (a) An error at the class as in a concrete one: the method that is not public does not satisfy the requirement and must not stand beside it. (b) Allowed, and `k.f()` means the requirement; `base.f()` in a subclass stays the version of `Base`. (c) As today. Proposal: (a), because only a public method resolves the contradiction, and it can stand in `K` as well. | Decided on 1.1.2027: (a) (§24ag). |
| F-114 | R-14.5, V-14.4; from the TLS tests that stopped under load | laid down, change proposed | Should a runtime test without `Höchstdauer` have a limit too? By R-14.5 there is none without this line. A program that hangs then holds up the whole test run, and nobody learns which test it is. The network and TLS tests that wait for a peer have had a `Höchstdauer` since 1.1.2027; most of the other tests with threads, channels, locks and processes have none. | (a) Yes, 600 s if none is given; the test runner stops the program and names the test. `Höchstdauer` can also allow a longer time. (b) No, as today; every test that can wait gets the line. Proposal: (a), because the line is always missing where nobody expects a hang. | Decided on 1.1.2027: (a) (§24af). |
| F-115 | R-7.20, R-7.16, R-7.14; from the neighbours of F-113 | not laid down | What applies in an abstract class if a method differs from an open requirement only in its return type, in the `mut` of the receiver, in the ownership form or borrow marker of a parameter or in the number or constraints of the type parameters? In a concrete class the requirement is then not satisfied (R-7.20), and R-7.16 forbids two such methods of its own. With `mixin Named { i32 f(); }`, both checkers accept `abstract class A { import Named; public: abstract string f(); }`, and also if `f` is inherited or a second mixin demands `string f();`. `a.f()` then means the method of the class, with two mixins that of the first. No subclass can satisfy both. | (a) An error at the class, at the method if it is its own, otherwise at the import. (b) As today: the error only shows at the first concrete subclass. Proposal: (a), because the class can never be used and the fault lies with it. | Decided on 1.1.2027: (a) (§24ag). |
| F-116 | R-7.18, R-7.20, R-7.2, R-7.14; from the neighbours of F-113 | not laid down | What applies in an abstract class if the base class has an abstract method that is not public and a mixin has one with the same signature and a body, without any mixin demanding it? With `mixin Body { i32 f() { return 1; } }` and `abstract class Base { abstract i32 f(); }`, both checkers accept `abstract class G : Base { import Body; }`. From outside `g.f()` is R-7.2 because it means `Base::f`, although mixin methods are always `public` (R-7.18). In a concrete class it is an error (R-7.14), for the body of the mixin does not replace `Base::f`. | (a) An error at the import as in F-113. (b) As today. Proposal: (a), because otherwise `g.f()` hides the method that everybody may call. | Decided on 1.1.2027: (a) (§24ag). |
| F-117 | R-7.13, R-7.14, R-7.16, R-7.20; from the neighbours of F-115 and F-116 | not laid down | In two more cases no class can satisfy both methods. (1) An abstract class inherits an abstract method and imports one with the same parameter list and a body, but a different signature: `abstract class K : Base { import Body; }` with `abstract string f();` in `Base` and `i32 f() { return 1; }` in `Body`. Every concrete subclass must override `Base::f`, and its version does not fit `Body::f` (R-7.13). (2) A mixin imports a method and has or imports beside it one with the same parameter list and a different signature: `mixin M { import Named; string f(); }` with `i32 f();` in `Named`. R-7.16 forbids this among the methods of a mixin, but does not mention imported ones. Every class that imports `M` is an error. Both checkers accept `K` and `M`. | (a) An error at `K` and at `M`, at the method if it is their own, otherwise at the import, with two at the later one. (b) As today: the error only shows at the subclass and at the class that imports `M`. Proposal: (a), for the same reason as in F-115. | Decided on 1.1.2027: (a) (§24ah). |
| F-118 | R-7.20, R-7.13, R-7.16; from the neighbours of F-117 | not laid down | What applies if only the type arguments of the base class make two inherited methods equal and the abstract class contributes nothing itself? (1) `abstract class K<T> { import Named<T>; public: abstract string f(i32 x); }` with `i32 f(T x);` in `Named<T>` is allowed, `abstract class L : K<i32> { }` then inherits two methods `f(i32 x)` with different return types. By R-7.20 they must not stand side by side, but the rule names only the own method and the import as the place, and `L` has neither. (2) `abstract class S : B<i32> { }` with `abstract string f(T x);` and `abstract i32 f(i32 x);` in `B<T>`: no mixin takes part here, and no rule mentions the case. In both cases no subclass can satisfy both. Both checkers accept `L` and `S`. | (a) An error at the head of `L` and `S`, but only where the type arguments make the methods equal in the first place. (b) As today: the error shows at the first concrete subclass. Proposal: (a), for the same reason as in F-115 and F-117. | Open since 1.1.2027. The checkers behave like (b). |
| F-119 | R-7.13, R-7.21, R-7.22, R-7.14; from the table for F-117 | not laid down | May a subclass override if it inherits a public abstract method and beside it a mixin method with the same signature and a body without `virtual`? With `mixin Body { i32 f() { return 1; } }`, `abstract class Base { public: abstract i32 f(); }` and `abstract class K : Base { import Body; }`, the body does not replace the abstract method (R-7.14). A concrete subclass of `K` must therefore override `f`, but by R-7.22 may do so only if the mixin method is `virtual`. Both checkers allow it (`l84`), but reject it with R-7.13 as soon as an empty abstract class stands between `Base` and `K`. | (a) Allowed, however far up the abstract method stands: `k.f()` means it, and whoever overrides it also replaces the body that stands behind it. (b) Not allowed: an error at the subclass and already at `K` if `K` does not override it itself and the mixin method is not `virtual`. Proposal: (a), because then only the cases change that are rejected today because of the empty class. | Open since 1.1.2027. Depending on the class in between, the checkers behave like (a) or like (b). |

## 5. Definitions in one place

Each of these definitions stands in exactly one rule, the normative one. The other places name at most the consequence for their case and refer to it (M70, Q06). `spec_check.py` checks in both languages that every place listed names its normative rule. Whoever finds another double definition chooses the normative rule, shortens the other places and enters them here.

| Definition | Normative rule | Places that refer to it |
|---|---|---|
| `shared` before a copyable type changes nothing | R-4.52 | R-4.31, R-4.43, R-5.26, R-7.3, R-7.28, R-8.18, R-8.23, R-13.42, R-16.7 |
| Which types are copyable | R-5.26 | R-4.52, R-7.29, R-13.8, R-13.111 |
| Overflow of integers in both modes | R-4.14 | R-8.8, R-12.7, R-13.11, R-13.23, R-13.47, R-13.100, R-13.101, R-13.112, R-16.44 |
| Order of the floating-point numbers with NaN and `-0.0` | R-13.7 | R-4.50, R-13.16, R-13.17, R-13.111 |
| Equal keys and elements in collections with hash values | R-13.17 | R-13.8, R-13.9, R-13.18 |
| Equal elements of a set, also for `distinct` and `toSet` | R-13.18 | R-13.111, R-13.112 |
| Stable sorting | R-13.16 | R-13.26, R-13.104, R-13.111 |
| White space at the edge of a text | R-13.13 | R-13.40, R-13.148 |
| Duration and kind of the loan of a source during a traversal | R-13.10 | R-13.109, R-13.110, R-13.117 |
