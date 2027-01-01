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

F-1 to F-13 were decided on 17.12.2026 (Design Decisions §24f), F-14 and F-15 on 18.12.2026 (§24g); the chapters are amended. F-16 on 20.12.2026 (§24h), F-17 to F-19 on 20.12.2026 (§24i), F-20 and F-21 on 21.12.2026 (§24j). F-22 to F-24 were decided on 22.12.2026 (§24k), F-25 to F-27 on 24.12.2026 (§24o). F-28 to F-32 were decided on 24.12.2026 (§24n); the implementation is pending (M65). F-33 and F-34 were decided on 27.12.2026 (§24p, §24q). F-35 was decided on 28.12.2026 (§24r), F-36 to F-42 (§24t), F-43 and F-44 (§24u) on the same day, F-45 (§24v), F-46 (§24w) and F-47 (§24x) on 29.12.2026. F-48 to F-54 (§24y) and F-55 (§24z) were decided on 30.12.2026, F-56 on 31.12.2026 (§24ab). F-57 to F-70 were decided on 1.1.2027 (§24ad). F-71 to F-75 were decided on the same day (§24ae). F-112, F-113, F-115 and F-116 (§24ag) and F-114 (§24af) were decided on the same day. F-117 is open (M69); F-76 to F-111 are taken by M70.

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
| F-112 | R-4.44 (stage 2), R-4.40; after F-62; cases `static/l-pnulln/Tvp`, `static/f-pnulln/Tfpv` | not laid down | Does a tuple literal without a type of its own name anything if it stands in an array literal or is the result of a lambda? With `i64 l`, `[(l, null)]` has no type without a context (R-4.40), and by R-4.44 an argument without a type of its own names none. That the elements of `(l, null)` still count one by one is only said for a tuple literal that is the argument itself. Both checkers accept `f([(l, null)])` with `f<T>((T, T[]?)[] x)` and `f(() => (l, null))` with `f<T>(Func<(T, T[]?)> x)`, with `T = i64`. | (a) Yes, as today: for a tuple type the elements count one by one wherever the literal stands. (b) No. Proposal: (a), because `f((l, null))` and `f([(1, null)])` are allowed. | Decided on 1.1.2027: (a) (§24ag). |
| F-113 | R-7.20, R-7.2, R-7.14; from a mutant of `methods_with` | not laid down | What applies in an abstract class if a method that is not public has the same signature as the requirement of a mixin? By R-7.20 the method that satisfies a requirement is `public`. In a concrete class it is therefore an error. With `mixin Named { i32 f(); }` and `abstract class Base { abstract i32 f(); }`, both checkers accept `abstract class K : Base { import Named; }`, and also an abstract class with a private `abstract i32 f();` of its own. The call `k.f()` from outside is then R-7.2, because it means `Base::f`; through `Named` it works. Yet by R-7.20 an open requirement counts as an abstract method of the class, and mixin methods are always `public` (R-7.2). | (a) An error at the class as in a concrete one: the method that is not public does not satisfy the requirement and must not stand beside it. (b) Allowed, and `k.f()` means the requirement; `base.f()` in a subclass stays the version of `Base`. (c) As today. Proposal: (a), because only a public method resolves the contradiction, and it can stand in `K` as well. | Decided on 1.1.2027: (a) (§24ag). |
| F-114 | R-14.5, V-14.4; from the TLS tests that stopped under load | laid down, change proposed | Should a runtime test without `Höchstdauer` have a limit too? By R-14.5 there is none without this line. A program that hangs then holds up the whole test run, and nobody learns which test it is. The network and TLS tests that wait for a peer have had a `Höchstdauer` since 1.1.2027; most of the other tests with threads, channels, locks and processes have none. | (a) Yes, 600 s if none is given; the test runner stops the program and names the test. `Höchstdauer` can also allow a longer time. (b) No, as today; every test that can wait gets the line. Proposal: (a), because the line is always missing where nobody expects a hang. | Decided on 1.1.2027: (a) (§24af). |
| F-115 | R-7.20, R-7.16, R-7.14; from the neighbours of F-113 | not laid down | What applies in an abstract class if a method differs from an open requirement only in its return type, in the `mut` of the receiver, in the ownership form or borrow marker of a parameter or in the number or constraints of the type parameters? In a concrete class the requirement is then not satisfied (R-7.20), and R-7.16 forbids two such methods of its own. With `mixin Named { i32 f(); }`, both checkers accept `abstract class A { import Named; public: abstract string f(); }`, and also if `f` is inherited or a second mixin demands `string f();`. `a.f()` then means the method of the class, with two mixins that of the first. No subclass can satisfy both. | (a) An error at the class, at the method if it is its own, otherwise at the import. (b) As today: the error only shows at the first concrete subclass. Proposal: (a), because the class can never be used and the fault lies with it. | Decided on 1.1.2027: (a) (§24ag). |
| F-116 | R-7.18, R-7.20, R-7.2, R-7.14; from the neighbours of F-113 | not laid down | What applies in an abstract class if the base class has an abstract method that is not public and a mixin has one with the same signature and a body, without any mixin demanding it? With `mixin Body { i32 f() { return 1; } }` and `abstract class Base { abstract i32 f(); }`, both checkers accept `abstract class G : Base { import Body; }`. From outside `g.f()` is R-7.2 because it means `Base::f`, although mixin methods are always `public` (R-7.18). In a concrete class it is an error (R-7.14), for the body of the mixin does not replace `Base::f`. | (a) An error at the import as in F-113. (b) As today. Proposal: (a), because otherwise `g.f()` hides the method that everybody may call. | Decided on 1.1.2027: (a) (§24ag). |
| F-117 | R-7.13, R-7.14, R-7.16, R-7.20; from the neighbours of F-115 and F-116 | not laid down | In two more cases no class can satisfy both methods. (1) An abstract class inherits an abstract method and imports one with the same parameter list and a body, but a different signature: `abstract class K : Base { import Body; }` with `abstract string f();` in `Base` and `i32 f() { return 1; }` in `Body`. Every concrete subclass must override `Base::f`, and its version does not fit `Body::f` (R-7.13). (2) A mixin imports a method and has or imports beside it one with the same parameter list and a different signature: `mixin M { import Named; string f(); }` with `i32 f();` in `Named`. R-7.16 forbids this among the methods of a mixin, but does not mention imported ones. Every class that imports `M` is an error. Both checkers accept `K` and `M`. | (a) An error at `K` and at `M`, at the method if it is their own, otherwise at the import, with two at the later one. (b) As today: the error only shows at the subclass and at the class that imports `M`. Proposal: (a), for the same reason as in F-115. | Open since 1.1.2027. The checkers behave like (b). |
