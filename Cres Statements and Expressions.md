# Cres Statements and Expressions (Chapter 8)

[Deutsch](Cres%20Statements%20and%20Expressions.de.md)

Status: 11/21/2026, Draft 0.1. This document fills Chapter 8 of the Cres Specification Outline, which regulates the meaning of expressions and statements, the order of evaluation and the control structures. The syntax is in grammar (scaffold, chapter 3); the operator type rules in chapter 4; ownership and borrows in chapter 5; zero exams in chapter 6; method selection when overloading in chapter 7; exceptions in chapter 9; lambdas in chapter 10.

All determinations have been decided (see Cres Design Decisions, Sections 11 and 21), including two minor additions from the formulation (section 0), which have also been adopted. `R-8.n`. The conformance tests are in `conformance/ch08_statements/`.

## 0. Amendments to the formulation (adopted on 21.11.2026)

| No | Settlement |
|---|---|
| V-8.1 | A local variable must not obscure another visible local variable or parameter (as in C#). `this.name`. |
| V-8.2 | `nodiscard` Belongs to the signature: An overriding method or a mix-in method that meets a requirement must `nodiscard` take over if the overwritten method or requirement bears it. `nodiscard` A `void` method is a mistake. |
| V-8.3 | (Adopted on 21.11.2026) A class method that meets a `nodiscard` requirement of a mixin (`i64 hash()` for `Hashable`) need not be repeated `nodiscard`; its result is nevertheless `nodiscard`. For overriding methods, V-8.2 remains: there must be `nodiscard`. |

## 1. Diagnoses

**R-8.1 (Errors and warnings).** A compiler reports violations of the specification as **error**; a program with errors is not translated. In addition, there are **warnings**: they must be reported but do not prevent translation. The specification specifies where a warning is mandatory; in version 1 only for unreachable code (R-8.27).

## 2. Evaluation order

**R-8.2 (Left to right).** Partial expressions are evaluated from left to right: the operands of two-digit operators, the arguments of a call, the elements of array and tuple literals, and the arguments of `new`.

**R-8.3 (Short circuit).** `a && b` evaluates `b` only if `a` is true; `a || b` only if `a` is false. `c ? a : b` evaluates exactly one of the two branches. `a ?? b` evaluates `b` only if `a` `null` is true; `x?.…` skippes the rest of the chain if `x` `null` is false (Chapter 6).

**R-8.4 (Allocation).** In `ziel = e;` the partial expressions of the target are evaluated first (in `a[i()].f = g();`, then `a`, then `i()`), then `e`, then assigned. In `(a, b) = e;` the order is the reverse: first `e` is evaluated fully, then the targets are assigned from left to right. The subexpressions of a target (receiver and index) are evaluated only immediately before it is written, that is after `e` and after the assignments to the targets before it: with `i32 i = 0;`, `(i, a[i]) = (1, 42);` writes to `a[1]`. Whether a variable is assigned, available and narrowed there (R-4.46, R-5.3, R-6.11) also depends on this moment: `(s, a[s.length]) = (null, 1);` is an error even under `if (s != null)`. `(a, b) = (b, a);` therefore swaps the values, for `own` values with two moves. A tuple target stands only to the left of `=`; a compound operator as in `(a, b) += e;` is an error. A tuple literal on the right-hand side takes the element types of the targets (R-4.35), so `(a, b) = (1, 2);` is valid for two `i8`. The same variable or the same field path may occur only once in a tuple target (`(x, x) = e;` is an error); elements with an index as in `(a[i], a[j]) = (a[j], a[i]);` stay allowed and are assigned from left to right. A tuple element may be a target (R-4.49, M54): `(t.0, t.1) = (t.1, t.0);` swaps. Element paths follow the rule for field paths: the same path occurs only once, and a path and its prefix (`(t, t.0) = e;`, `(t.0, t.0.1) = e;`) do not stand together in a tuple target.

If `e` calls something, it can replace or empty the container in which the target lies (decided on 16.12.2026). For `ziel = e;` and `ziel op= e;` this therefore holds:

- Before `e` the calls and indices of the target are evaluated, and the place is checked: if the element is missing at that point, `IndexError` is thrown and `e` does not run.
- After `e` the place is determined again with the same values, without evaluating anything a second time. The value goes into the container that stands there now; if the element no longer exists, `IndexError` is thrown. `k.ns[0] = k.nextId();` is thus allowed, even if `nextId` replaces the vector `k.ns`. A compound assignment calculates with the value that the target had before `e` (R-8.20).
- If the target starts at a call result (`k.all()[0] = e;`) or at a choice (`(b ? x : y).ns[0] = e;`, `(x ?? y).n = e;`), its start cannot be determined again. It stays borrowed until `e` is known: if `e` changes it, that is an error for own values and `BorrowError` for a `shared` object (Chapter 5).
- If `e` moves the variable under which the target lies, the target is no longer valid (R-5.3), also with `op=`. Likewise it is an error if a lambda in `e` assigns a nullable value to this variable while it is narrowed (R-6.13).

In the same way, in `a[i]`, read or written, the container `a` is determined again after an index that calls something; a `string` is a value and stays the old one. If the index moves the variable that is read from, that is an error (R-5.3), and likewise if a lambda in the index ends its narrowing (R-6.13). In programs whose calls do not change the target none of this is visible.

## 3. Expressions

**R-8.5 (Species).** Expressions are literals, names, field accesses, element accesses on tuples (`t.0`, Chapter 4, R-4.49), method calls, static accesses with `::`, index accesses, operators according to Chapter 4, `? :`, `??`, `?.`, `as`, `cast`, `copy`, `new`, array and tuple literals and lambdas. Assignments are **not** expressions (R-8.19).

**R-8.6 (Priority).** Priority and associativity of operators are listed in the table of the framework (section 3.2). R-8.2.

**R-8.7 (Index access and ranges).** `a[i]` is defined for fixed arrays, vectors, slices and strings (Strings: Chapter 4, R-4.19); an out-of-range index is a program error (`IndexError`, R-9.2); ranges `a[i..j]`, `a[..j]`, `a[i..]`, `a[..]` are only available for fixed arrays, vectors and slices; they provide a `Slice<T>` as Borrow (Chapter 5). There are no sections on strings; partial strings are supplied by the standard library. The bounds `i` and `j` follow the same type rule as an index: they must convert to `i64` automatically (R-4.6); `ui64` therefore requires `cast`. `0 ≤ i ≤ j ≤ length` must hold, otherwise an exception is thrown.

**R-8.8 (`++` and `--`).** `++` and `--` exist for integers; their operand is a variable, a field or an element; they may also stand in expressions: `i++` gives the old value, `++i` the new value. The operand is evaluated only once. The operand is subject to the same restrictions as an assignment target (R-8.19; made precise on 17.12.2026). Overflow according to Chapter 4, R-4.14.

**R-8.9 (Conditional expression).** In `c ? a : b` is `c` of type `bool`.
- in the case of number types, the common type of `a` and `b` (R-4.12),
- Otherwise, the type of branch into which the other is automatically converted (`Circle` and `Shape` gives `Shape`; `Foo` and `null` gives `Foo?`).

If there is no such type, the expression is an error; a common base class is not sought.

If one of the branches is `shared`, so is the whole, whatever their order (made precise on 16.12.2026): with `shared Foo s` both `c ? s : new Foo()` and `c ? new Foo() : s` have the type `shared Foo`. A target of type `Foo` cannot take such a value (V-9, Chapter 5 "Shared values and owning targets").

**R-8.10 (Literals).** Array literals `[a, b]` and Tuple Literals `(a, b)` take their type out of context (chapter 4), R-4.32 and R-4.35The elements shall be: R-8.2 evaluated; `own`-values are shifted into it.

**R-8.11 (Other expressions).** `cast`: Chapter 4, Section 3; `as`: Chapter 4, R-4.23; `copy` and `new`: Chapter 7; `?.` and `??`: Chapter 6; Lambdas: Chapter 10.

**R-8.29 (Interpolated literals).** An interpolated literal `$"…"` (Chapter 2) has type `string`: the text of the literal with the text of each placeholder in its place. The placeholders are evaluated from left to right, each exactly once (R-8.2). Their value is only read; nothing is moved, and a temporary value is released at the end of the statement as in any expression (the temporaries of a statement in reverse order of their creation, also in the condition of `if`, `while`, `for`, `do` and `?:` and after `base(…)`; V-7, M54). Allowed are `string`, integer and floating-point types, `char`, `bool`, and class and mixin types with a public method `toString()` without parameters returning `string`; the text of the placeholder is the result of `toString()` (Chapter 13, R-13.11 to R-13.13). A placeholder with a type `T?` is an error (check for `null` first or use `??`), as is one with any other type (vector, tuple, function value, enum, type parameter); the error is reported at the expression of the placeholder. If a placeholder throws, no string is created. A format specifier after `:` is governed by Chapter 13, R-13.115. Concatenation with `+` remains limited to strings (Chapter 4, R-4.20); an implementation may concatenate a chain `a + b + …` of strings in one step if order and result stay the same.

## 4. Statements

### 4.1 Printing statements

**R-8.12 (Permitted forms).** Only one call (also `x?.m()`), `++`/`--` and one assignment (R-8.19) are used as an expression statement. `a + b;`, `x;` and `new Foo();` are errors.

**R-8.13 (Unused results).** If a call provides a value as an statement (not a return type `void`), this is an error, even for built-in functions such as `replace` and `take`; the rule does not apply to `++`/`--` as an statement.

**R-8.14 (`discard`).** `discard e;` evaluates `e` and discards the result; a `own` value is released (chapter 5). `e` is a call with a return type except `void`; otherwise `discard` is an error.

**R-8.15 (`nodiscard`).** A method with the addition `nodiscard` (`nodiscard i32 parse(string s)`) has a result that must always be used: `discard parse(s);` is an error. `nodiscard` is preceded `static`, `virtual`, `override` and `abstract` and is also allowed to meet mixin requirements. For override and `void` see V-8.2.

### 4.2 Declarations and assignments

**R-8.16 (Local variables).** A declaration introduces exactly one variable (`T x = e;`, `const T x = e;`, `var x = e;`, `ref T x = p;`) or several by tuple (`(T₁ a, T₂ b) = e;`), and its scope extends from the declaration to the end of the surrounding block. Before the first reading, it must be assigned on each path (Chapter 4, R-4.46). The initializer of `ref T x = p;` is a place: a variable, a field, a static constant, an element, or a result `ref T` or `ref mut T` that can be bound, also a place under it (Chapter 5, R-5.24); `ref mut` requires a writable place. `ref` without `mut` may also bind a path with `?.` (`ref Item? x = b?.item;`): the variable is then a borrow or `null`, as after `as` (Chapter 4, R-4.23). Such a binding through `?.` or `as` borrows the place where the path starts until the end of the block, like every other `ref` binding: below a result `ref T` the receiver (R-5.24), otherwise the place below the `as`; if the path starts at a temporary value (`ref Item? x = make()?.item;`), the binding is an error, unless a value of type `shared T` lies on the path: then the object behind the last such reference is locked and kept alive until the end of the block (`ref Item[]? r = w.lock()?.items;`, Chapter 5, “Locks for paths through `shared` references”). Made precise on 19.12.2026. Static constant and `?.` decided on 17.12.2026.

**R-8.17 (concealment, V-8.1).** A local variable must not obscure any other visible local variable or parameter, even in an inner block.

**R-8.18 (const).** A `const` variable is set at the declaration and is never reassigned. `const` applies deeply: no `mut` methods can be called through it and no fields can be set, also not through elements and fields below it (`t.v = 7;`, `t.0.v = 7;` and `t.v.bump();` are errors; made precise on 17.12.2026). On a variable of type `shared X` that holds a shared object or a shared value (R-4.53), `const` fixes only the reference: `const shared Box b = …; b = c;` is an error, `b.v = 7;` and `b.bump();` are allowed as through every other holder (Chapter 5, V-8; F-1; made precise on 22.12.2026). Before a copyable type `shared` changes nothing, and `const` applies to the whole value (R-4.52). Moving out of a `const` variable is allowed (`Box o = t;`); the new owner decides whether the object is mutable (decided on 17.12.2026). A static constant is a constant in every position: `K::SIZES[0] = 4;`, `K::SIZES.push(4);` and `f(mut K::LIMIT)` are errors.

**R-8.19 (Allocations).** Assignments are statements and are otherwise only in the head of a `for` loop. Target is a variable, a field, an element of an array or vector, a tuple element (R-4.49, M54) or a tuple of targets; a place through `?.` is none (R-6.16). Value is converted according to Chapter 4; for ownership, Chapter 5 applies. An assignment to a string index, a `const` variable, an ordinary parameter, a `ref` variable without `mut`, a loop variable without `mut`, a local slice after its declaration (Chapter 5, "Local slices") or a call is an error. A tuple element under a call, however, is a target like a field under it (`m.at(k).0 = e;` with the result `ref mut T`; decided on 17.12.2026). Unlike a target, a result `ref mut T` or `shared T` can be passed as a `mut` argument and bound with `ref mut`, a place under it too, and a field of an object in it is writable except under `ref T` (Chapter 5 "Write permission of a result", decision 24e). For parameters the kind decides: Which roots and steps a target can have and what they keep of the write permission is summarised by the table in chapter 5, section 3.1 (M59).
- An ordinary parameter (without `mut` and `own`) is read-only, also a primitive one.
- A `mut` parameter of a primitive type or `string` is writable, and every assignment takes effect at the caller's place (Chapter 5, "Primitive Borrows"): after `void set(mut i32 n) { n = 7; }` and `set(mut x);`, `x` is 7. The caller sees the value assigned last on every way out of the call, also after a `return` in the middle of the body and after an exception. A `mut` parameter of an object type, also nullable (`T?`), changes the object through its fields and `mut` methods; the object itself cannot be replaced, not even by `null` (R-5.12; "also nullable" made precise on 17.12.2026).
- An `own` parameter is writable and belongs to the method.

The argument for a `mut` parameter is a writable place: a variable, a field, an element or a call with the result `ref mut T` (Chapter 5, "Primitive Borrows"). For a parameter `mut Slice<T>` the argument may also be a range of a writable source (`fill(mut v[3..5])`, R-8.7); it borrows the source mutably for the duration of the call. Primitive places follow the same rules for overlapping borrows as object places (R-5.10); if the place lies in a `shared` object, the object is locked for writing during the call (Chapter 5, “Locks for `mut` arguments with a primitive type”).

A temporary value is no place (made precise on 15.12.2026): a literal, a computed expression, `new C()` and a call whose result is neither `ref T` nor `ref mut T` are errors as a `mut` argument (`inc(mut 5)`, `inc(mut x + 1)`, `inc(mut k.size())`), also when the call returns a `shared` value; and a target that consists of elements and indices only under a temporary value is an error (`(1, 2).0 = 5;`, `[1, 2][0] = 5;`), because the assignment would be lost. The object in a temporary value is a place: `new B().bump();` and `make().id = 5;` stay allowed. Under a result `ref T` nothing is writable (Chapter 5, "Write permission of a result").

Borrow variables of a primitive type or `string` behave like `mut` parameters (since M40):
- A loop variable without `mut` is read-only, also of a primitive type and also in `for (T x : mut c)`: `x = v;`, `x++` and `f(mut x)` are errors. In `for (mut T x : mut c)` `x` is writable, and every assignment takes effect at the element, on every way out of the iteration (`continue`, `break`, `return`, exception; R-8.23).
- `ref mut T x = mut place;` is writable: `x = v;`, `x += v;`, `x++` and `f(mut x)` change the place, also when the block ends with an exception. `ref T x = place;` stays read-only. With an object type, also nullable (`T?`), a `ref mut` variable changes the object through its fields and `mut` methods; the object cannot be replaced, not even by `null` (R-5.12).
- A call is not an assignment target, also not with the result `ref mut T`: `counts.at(key) += 1;` is an error. The place is bound first (`ref mut i64 n = mut counts.at(key); n += 1;`) or passed as a `mut` argument (`inc(mut counts.at(key))`).

**R-8.20 (Compound assignment).** `x op= e;` with `op` from `+ - * / %` means `x = x op e;`, the partial expressions of `x` being evaluated only once; the result of `x op e` must be capable of being automatically converted to the type of `x`: At `i8 x` is allowed `x += 1;` (the literal adjusts), `x += n;` with `n : i32` is an error.

### 4.3 Branchings and loops

**R-8.21 (if).** The condition has the type `bool`. `else` belongs to the nearest `if`.

**R-8.22 (While, do, for).** The conditions are of type `bool`. At `do S while (c);` runs `S` at least once. In `for (init; c; update) S` runs `init` once; before each run is tested `c` (missing `c`, it is considered true); after each run and at `continue` run `update`. Variables from `init` apply only in the loop.

**R-8.23 (for-each).** `for (T x : c) S` Is running over
- fixed arrays, vectors and slices (elements in index order),
- Strings (signs as `char`) and
- any class importing the library mixin `Iterable<T>` (form of `Iterable`: Chapter 13).

`c` is borrowed read-only for the whole loop, `x` is a reading borrow on the element (primitive values and strings: a copy) and read-only (R-8.19). With `for (mut T x : mut c)` the collection and the element are borrowed mutably; `for (mut T x : c)` without `mut` before the source is an error (made precise in M55); with a primitive type or `string` as `T`, `x` is the place of the element: every assignment to `x` (also `x++`, `x += v` and `f(mut x)`) takes effect at the element, on every way out of the iteration, also after `continue`, `break`, `return` and an exception, as with a `mut` parameter (R-8.19). Over a `string`, `for (mut char ch : mut s)` is an error: its characters are not places. During the loop, `c` cannot grow or shrink (Chapter 5, sentence 5.2).

The decomposition `for ((T₁ x₁, …, Tₙ xₙ) : c) S` with n ≥ 2 (M45) exists only when `c` is a chain whose element has several parts (Chapter 13, R-13.113, R-13.116), or, with exactly two names (M46), when the element of `c` is an `Entry<K, V>` (M47): a `Map<K, V>`, a `SortedMap<K, V>` (Chapter 13, R-13.120), a class with `Iterable<Entry<K, V>, C>` or a chain whose element is an `Entry<K, V>` (one part): `for ((K k, V v) : m) S` binds `k` to the key and `v` to the value of each entry, as `ref` on the entry (a primitive type as a copy); each type may be `var`. With n names (M49) it also exists when the element of `c` has the tuple type `(T₁, …, Tₙ)`: a fixed array, a vector or a slice of tuples, a class with `Iterable` whose element is a tuple, or a chain whose element is one part of tuple type. `xᵢ` binds to the i-th element of the tuple, like key and value of an entry as `ref` (a primitive type and `string` as a copy, R-4.35); the tuple stays in the collection, which is borrowed for the loop as above. Over any other source, over a nullable element, with another number of names than the tuple has elements and with other than two names over entries it is an error. A part without a name and nested parentheses are syntax errors.

Decomposition with `mut` (M54): `for ((mut T₁ x₁, T₂ x₂) : mut c) S` over a fixed array, a vector or a slice of tuples binds a part with `mut` to the place of its element, for a primitive type or `string` like `for (mut T x : mut c)` (every assignment takes effect at the element, on every way out of the iteration), otherwise as a `ref mut` borrow. Parts without `mut` stay read-only. `mut` before a part requires `mut` before the source; `mut` before the source without a part with `mut` borrows the collection mutably like `for (T x : mut c)`. Over a chain, over entries (`Entry<K, V>`), over a class with `Iterable` or `MutIterable` and in a decomposing lambda parameter (R-10.19), `mut` is an error.

**R-8.24 (Switch switch).** `switch (e)` is allowed for integers, `char`, `string` and enums.
- Each `case` names one or more labels: literals, constants or enum variants, even with bindings (`case Shape::Circle(r):`). A name as a label is a variant of the enum switched over, otherwise a constant: a local `const` variable or a `static const` field of a class (`case limit:`, `case Config::limit:`) whose initializer is a literal and whose type converts implicitly to the type of the `switch` (R-4.6). The declared type counts, not the value: `const i64 k = 7;` is no label in a `switch` over `i32`, just as `i32 n = k;` is an error (made precise on 22.12.2026). A literal takes on the type of the `switch` (R-4.7). Every other name is an error.
- Duplicate labels are an error. The value is compared: `0` and `-0`, `7` and `0x7`, and a constant and a literal of the same value are the same label.
- A `switch` has at most one `default` branch; a second one is an error.
- There is no fallthrough: after the last command of a `case` ends the `switch`.
- Without `default` a `switch` must name over an enum all variants; over other types `default` is mandatory.
- Tied data are read borrows on the data of the variant; primitive values and `string` are copied. The copy keeps its value even if the branch replaces `e`. All other data are borrows, also those of a copyable type (R-5.26): an enum without data, a tuple, `T?`, `shared T` and `weak T` (made precise on 22.12.2026). A binding that is a borrow is not the target of an assignment (like a `ref` variable, R-8.19; made precise in M55); a copy of a primitive value or of a `string` may be set.
- A branch whose labels bind at least one borrow lends the subject `e` read-only until the end of the branch, like `ref` (chapter 5, R-5.17; F-24, 22.12.2026). If `e` is a place, assigning, moving, `replace`, a `mut` argument, a method with `mut` and `ref mut` on `e` or on a prefix of it are errors there, even after the last use of a binding. If `e` lies in a shared object (under a `shared` variable or behind a `shared` reference on the path), the object is locked for reading for the branch; whoever writes into it through another holder gets a `BorrowError`. The lock ends with the branch on every way out. A branch without bindings, or with copies only (primitive values and `string`), lends nothing and may change `e`. If `e` is not a place, the value lives until the end of the `switch`; after a result `ref T` the receiver is already lent for the whole statement (R-5.24).
- If a `case` names several labels with bindings, all labels must bind the same names with the same types (`case Shape::Circle(r), Shape::Ball(r):`); the body has exactly these names. A label without bindings next to one with bindings, different names or different types are an error; so is the same name twice in one label, also when the `case` names only this one (`case Pair(x, x):`); `_` is a name like any other here.

**R-8.25 (Break and Continue).** `break` terminates the innermost surrounding loop or the innermost surrounding loop `switch`, whichever is nearer. `continue` continues the innermost surrounding loop, even out of a `switch`. Jump marks (`break outer;`) do not exist in version 1. `break` and `continue` outside a loop or a `switch` are errors.

### 4.4 Return and accessibility

**R-8.26 (Return).** In a `void` method, `return` is without value and is not necessary at the end; in a method with return type `R` `return e;` is `e` convertible to `R`, and any path through the hull ends with `return` or `throw`; otherwise this is an error. Before returning, the local variables are released (chapter 5).

**R-8.27 (Unreachable code).** A statement directly following a statement that does not end normally (Chapter 6, Section 3.3: `return`, `throw`, `break`, `continue` and composed thereof) is unreachable and the compiler reports a **warning** (R-8.1) and translates the program. In unreachable code it checks names and types as elsewhere, but not the rules for ownership and borrows (Chapter 5): the code never runs (decided on 17.12.2026).

**R-8.28 (Throw, try).** Exceptions are governed by Chapter 9.

## 5. Conformance tests

The test programs are in `conformance/ch08_statements/`; they are checked with `crescc test` and, as cross-check, `cresc test`. Programs with `// WARNUNG` must be translated and generate a warning at this point.

| Rules | Accepted | Rejected |
|---|---|---|
| R-8.2 – R-8.4, R-8.8 evaluation, `++` | `a01_evaluation.cres`; runtime `l43_string_operand_kept_across_call.cres` | `n01_increment_float.cres` |
| R-8.4, R-8.20 target after a call | runtime `l36_target_after_replaced_container.cres`, `l37_target_after_cleared_container.cres`, `l38_target_checked_before_value.cres`, `l39_index_replaces_container.cres`, `l40_target_checked_before_failing_value.cres`, `l41_target_checked_before_element_read.cres`; Chapter 5: `l58_shared_target_cleared_by_value.cres`, `l64_target_result_locked.cres`, `l65_target_choice_locked.cres` | `n71_conditional_target_changed.cres`, `n72_coalesce_target_changed.cres`; Chapter 5: `n126_compound_target_moved.cres`, `n127_base_moved_by_index.cres` |
| R-8.9 Conditional expression | `a01_evaluation.cres`; runtime `l34_assigned_value_takes_target_type.cres`, `l35_assigned_value_to_wider_kind.cres` | `n02_no_common_type.cres`; Chapter 5: `n108_shared_branch_to_variable.cres`, `n113_own_field_in_shared_conditional.cres` |
| R-8.7 Areas | `a01_evaluation.cres` | `n03_range_on_string.cres` |
| R-8.13 – R-8.15 results, `discard`, `nodiscard` | `a03_discard.cres` | `n04_unused_result.cres`, `n05_discard_nodiscard.cres`, `n06_discard_void.cres`, `n07_nodiscard_void.cres`, `n08_override_without_nodiscard.cres` |
| R-8.17 – R-8.20 Declaration, assignment | `a01_evaluation.cres`; runtime `l08_mut_primitive_parameters.cres`, `l09_mut_parameter_exception.cres`, `l42_base_mut_argument_written_back.cres`, `l14_ref_mut_places.cres`, `l33_compound_assign_element_places.cres`, `l132_const_shared_object_mutable.cres` | `n09_shadowing.cres`, `n10_assign_to_const.cres`, `n11_compound_assignment_narrows.cres`, `n30_assign_to_loop_variable.cres`, `n31_increment_loop_variable_without_mut.cres`, `n32_mut_argument_from_loop_variable.cres`, `n33_assign_to_ref_variable.cres`, `n34_call_as_assignment_target.cres`, `n361_const_shared_reassigned.cres`; Chapter 5: `n63_local_slice_reassigned.cres`, `n64_local_slice_set_after_declaration.cres`, `n65_local_slice_in_tuple_target.cres` |
| R-8.4, R-8.19 Tuple targets | runtime `l11_tuple_target_types.cres`, `l31_tuple_target_elements.cres` | `n23_tuple_target_compound_operator.cres`, `n24_tuple_target_twice.cres`, `n56_tuple_target_element_twice.cres`, `n57_tuple_target_element_overlap.cres` |
| R-5.9, R-8.18, R-8.19 Temporary values and static constants | Chapter 5, runtime `l09_write_through_results.cres` | `n63_mut_argument_literal.cres`, `n64_mut_argument_expression.cres`, `n65_mut_argument_value_result.cres`, `n66_mut_argument_static_const.cres`, `n67_static_const_vector_element.cres`, `n68_static_const_vector_push.cres`, `n69_vector_literal_element_assigned.cres`, `n70_direct_lambda_literal_argument.cres` |
| R-8.23 for-each | `a02_control_flow.cres`; runtime `l13_mut_loop_write_through.cres`, `l24_for_parts_tuples.cres`, `l32_for_parts_mut.cres` | `n12_foreach_over_non_iterable.cres`, `n35_change_collection_in_loop.cres`, `n36_mut_loop_over_string.cres`, `n49_for_parts_tuple_names.cres`, `n50_for_parts_tuple_change.cres`, `n51_for_parts_tuple_move.cres`, `n52_for_parts_tuple_nullable.cres`, `n58_for_parts_mut_without_mut_source.cres`, `n59_for_parts_mut_over_chain.cres`, `n60_for_parts_mut_over_map.cres`, `n61_for_parts_mut_over_iterable.cres`, `n62_for_parts_part_without_mut.cres` |
| R-8.24 R-8.25 switch, break | `a02_control_flow.cres`; runtime `l10_case_constants.cres`, `l17_case_labels_share_binding.cres`, `l125_case_copy_binding_leaves_subject_free.cres`, `l126_case_shared_subject_locked.cres`, `l127_case_shared_path_locked.cres`, `l128_case_lock_ends_with_branch.cres`, `l129_case_temporary_subject_lives.cres`, `l130_case_string_binding_survives.cres`, `l131_case_string_binding_two_labels.cres`, `l133_case_constant_of_narrower_type.cres` | `n38_case_labels_bind_different_names.cres`, `n39_case_labels_bind_different_types.cres`, `n13_duplicate_label.cres`, `n14_missing_default.cres`, `n15_non_exhaustive_enum.cres`, `n16_break_outside_loop.cres`, `n25_second_default.cres`, `n26_case_label_not_constant.cres`, `n27_duplicate_label_by_value.cres`, `n28_constant_label_duplicates_literal.cres`; lending the subject (F-24): `n347_case_subject_assigned.cres`, `n348_case_subject_field_mut_method.cres`, `n349_case_subject_moved.cres`, `n350_case_subject_element_container_changed.cres`, `n351_case_subject_field_of_this.cres`, `n352_case_subject_assigned_after_last_use.cres`, `n353_case_subject_replaced.cres`, `n354_case_subject_shared_assigned.cres`, `n355_case_subject_mut_argument.cres`, `n356_case_subject_owner_replaced.cres`, `n357_case_name_twice_in_label.cres`, `n358_case_name_twice_different_types.cres`, `n359_case_name_twice_in_second_label.cres`, `n360_case_constant_of_wider_type.cres` |
| R-8.26 Return | `a04_return.cres` | `n17_missing_return.cres` |
| R-8.27 Unreachable code | `a05_warning.cres` | – |
| R-8.29 Interpolated literals | runtime `l18_interpolation.cres`, `l19_interpolation_order.cres` | `n40_placeholder_nullable.cres`, `n41_placeholder_vector.cres`, `n42_placeholder_tuple.cres`, `n43_placeholder_enum.cres`, `n44_placeholder_type_parameter.cres`, `n45_placeholder_class_without_tostring.cres` |
