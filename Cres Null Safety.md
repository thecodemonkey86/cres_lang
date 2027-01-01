# Cres Null Safety (Chapter 6)

[Deutsch](Cres%20Null%20Safety.de.md)

This document is Chapter 6 of the language specification; the “Cres Specification Outline” lists all chapters. It defines when a nullable value may be used, how the compiler checks this (type narrowing), and what the short forms `?.` and `??` mean. Which types are nullable is defined in Chapter 4 (Section 11); how narrowing interacts with ownership and borrows, in Chapter 5.

All decisions of this chapter are final (see “Cres Design Decisions”, Sections 4 and 19), including the clarification V-6.1 from the first implementation (Section 9). Every normative rule has a number `R-6.n`. The conformance tests are in `conformance/ch06_null_safety/`.

## 1. Objective

**Theorem 6.1 (no null dereference).** A program that satisfies the rules of this chapter never calls or reads a member of a value that is `null`. There is therefore no `NullPointerException` or comparable runtime error.

The theorem is not proven formally here. It follows from R-6.2 (only non-nullable values are dereferenced) and R-6.4 to R-6.14 (narrowing only where the value has been checked on every path). An extension of the core calculus FCres by `null` would make it provable.

## 2. Basic rules

**R-6.1 (Non-nullable by default).** A type without `?` excludes `null`. `this`, the result of `new`, literals other than `null`, parameters without `?`, and results of methods with a non-nullable return type are also never `null`.

**R-6.2 (Dereferencing).** Field access `x.f`, method calls `x.m(…)`, calls of a function value `x(…)`, indexing `x[i]`, `for (… : x)`, arithmetic and comparisons from Chapter 4, and tuple destructuring require a non-nullable operand. An operand of static type `T?` causes an error unless it is narrowed at that point (Section 3).

**R-6.3 (Comparison with null).** `x == null`, `x != null`, and `null == x` require `x` to have a nullable type. The compiler rejects a comparison for a non-nullable `x` because the result is already known. `null == null` is also an error.

There is no operator that skips the check (no `x!`).

## 3. Type narrowing

### 3.1 What is narrowed

**R-6.4 (Expressions eligible for narrowing).** Narrowing applies to local variables, including `ref` variables and loop variables, and to parameters. Fields (`this.child`, `x.next`), array elements (`list[i]`), and call results may change between checking and use. Assign them to a local variable before checking them (R-6.15).

**R-6.5 (Narrowed type).** When a variable `x` of type `T?` is narrowed, it has type `T` at that point. The narrowing preserves its ownership mode and borrow kind. A `ref Foo? c` becomes `ref Foo`, and a `shared Foo? s` becomes `shared Foo`.

### 3.2 Facts from conditions

For each `bool` expression `c`, the compiler computes two sets of variables. Each member of `W(c)` is non-null when `c` is true. Each member of `F(c)` is non-null when `c` is false.

**R-6.6 (Facts).**

| Expression `c` | `W(c)` | `F(c)` |
|---|---|---|
| `x != null`, `null != x` | `{x}` | `{}` |
| `x == null`, `null == x` | `{}` | `{x}` |
| `!a` | `F(a)` | `W(a)` |
| `a && b` | `W(a) ∪ W(b)` | `F(a) ∩ F(b)` |
| `a \|\| b` | `W(a) ∩ W(b)` | `F(a) ∪ F(b)` |
| `(a)` | `W(a)` | `F(a)` |
| everything else | `{}` | `{}` |

The table lists what the checks against `null` contribute. In general, a fact about `x` holds after a condition if it holds on every path on which the condition becomes true (for `W`) or false (for `F`); facts from before count as well. If `b` in `a && b` or `a || b` ends the narrowing of `x`, for example with `take(mut x)` or in a lambda (R-6.11, R-6.13), no fact from `a` remains: in `if (x != null && eat(take(mut x))) { … }`, `x` is not narrowed. If `b` checks again after that, the new fact holds (made precise on 24.12.2026).

**R-6.7 (Within expressions).** In `a && b`, the compiler checks `b` under `W(a)`. In `a || b`, it checks `b` under `F(a)`. In `c ? a : b`, it checks `a` under `W(c)` and `b` under `F(c)`. Both `x != null && x.ok()` and `x == null || x.empty()` are valid. After a subexpression that is evaluated only sometimes (`b` in `a && b`, `a || b` and `a ?? b`, a branch of `?:`, the rest of a chain behind `?.`), a fact holds only if it holds in both cases (added on 24.12.2026).

### 3.3 Statements

A statement **does not complete normally** if it is `return`, `throw`, `break` or `continue`, a call of `fail` (Chapter 9, R-9.19), a block whose last reachable statement does not complete normally, an `if` with an `else` where neither branch completes normally, an exhaustive `switch` where no case completes normally, an endless loop without a `break` that leaves it, or a `try` whose block and `catch` blocks all do not complete normally or whose `finally` does not complete normally. Endless loops are `while (true)`, `do … while (true)` and `for` without a condition; only the literal `true` counts, no other expression that is always true. (Loops and `try` added on 24.12.2026.)

**R-6.8 (if).** In `if (c) S₁ else S₂`, `S₁` is checked under `W(c)` and `S₂` under `F(c)`. Afterwards the following facts hold:
- if `S₁` does not complete normally: the facts after `S₂` (with a missing `else`: `F(c)`);
- if `S₂` does not complete normally: the facts after `S₁`;
- otherwise: the intersection of both.

The usual form follows from this: after `if (x == null) { return; }`, `x` is narrowed for the rest of the block. The same holds for `switch`: every case is checked under the facts that hold before the `switch`, and afterwards the intersection of the facts holds at the end of all cases that complete normally and at every `break` that leaves the `switch` (added on 24.12.2026).

**R-6.9 (Loops).** In `while (c) S` and `for (…; c; …) S`, the compiler checks `S` under `W(c)`. At the loop header, it uses the largest set of facts that hold before the loop and at the end of every iteration, including at `continue`. After the loop it intersects `F(c)` with the facts at every `break`. The same rule applies to `do S while (c)`, with `S` checked without `W(c)`.

**R-6.10 (assert).** `assert(c, text)` is evaluated in both modes and is a program error (`AssertError`, R-9.2) if `c` is `false`. `W(c)` holds after the assertion. `text` is evaluated only if `c` is false and the program therefore ends; what it changes does not count afterwards (added on 24.12.2026).

**R-6.11 (Assignment).** After `x = e;`, `x` is narrowed exactly when `e` has a non-nullable type or is itself a narrowed variable. `x = null;` clears the narrowing. `x = new Foo();` narrows `x`. If `x` is passed as a `mut` argument with its nullable type `T?` or bound with `ref mut T? r = mut x;`, the narrowing ends as well, because `null` can get into `x` through the borrow; with the narrowed type (`mut T`) it stays (Chapter 5, "The type at the place"; added on 24.12.2026). A move makes `x` unavailable (Chapter 5). `replace(mut x, e)` and `take(mut x)` (Chapter 5, R-5.7) set a variable in the same way, and their effect on its narrowing is that of `x = e;` and `x = null;`. `replace`, too, checks `e` against the declared type of `x`, so it accepts `null` while `x` is narrowed, and it yields the old value with the narrowed type: `if (x != null) { Foo old = replace(mut x, null); … }`. `x op= e;`, `x++` and `x--` read `x` and therefore require a narrowed `x` (R-6.23); afterwards it is narrowed again (added on 24.12.2026).

**R-6.12 (try).** A `catch` block inherits only facts that held before the `try` and that no point of the `try` block ends, not even in the middle of a statement: in `x = make(take(mut x));`, `x` is `null` while `make` runs. For the `finally` block, the `catch` blocks count as well. After the `try`, and after a jump through a `finally` block, the facts hold that hold on every path to that point (Chapter 9, R-9.17; made precise on 24.12.2026).

**R-6.13 (Lambdas).** An ordinary lambda sees the facts at its definition. Its captured variables cannot be changed from outside during the call (Chapter 5). If its body assigns a nullable value to a captured variable, also with `replace` or `take`, or borrows it mutably with its nullable type (R-6.11), also in an inner lambda, the narrowing of that variable ends as after any assignment (R-6.14): outside from the position of the lambda on, also within the same expression, and inside the body already at its start, because the lambda can run more than once. This holds even if the body assigns a non-nullable value afterwards, and likewise for the lambda of a stage or terminal operation of a chain (Chapter 13, R-13.110; made precise on 30.12.2026). If such a lambda stands in a condition, no fact that the condition has established before it holds for the variable (R-6.6): if `x != null && f(() => { x = null; })` is true, `x` is not narrowed. A target is determined after the assigned value, a container after index and bounds (R-8.4); if it lies under a variable whose narrowing the value or the index ends in this way, that is an error. An `own` lambda captures the value with its narrowed type.

**R-6.14 (Validity).** A fact holds within the method that establishes it, until the next assignment to the variable. Another check does not end it: in `if (x != null) { if (x == null || b) { … } }`, `x` is narrowed in the whole outer block (added on 24.12.2026).

## 4. Nullable fields and array elements

**R-6.15 (Reading a field or element).** Bring a nullable field or element into a local variable before checking it. The form depends on its ownership mode.

| Field | Fetching it for the check | Remark |
|---|---|---|
| `Foo? child` (own) | `ref Foo? c = this.child;` | a plain `Foo? c = this.child;` would be a move out of the field (Chapter 5, V-3) |
| `Foo? child` (own), taking it out | `Foo? c = take(mut this.child);` | the field is `null` afterwards |
| `shared Foo? next` | `shared Foo? n = this.next;` | copies the reference (counter + 1) |
| `weak Foo w` | `shared Foo? n = this.w.lock();` | |
| Element of `Foo?[] list` | `ref Foo? e = list[i];` | |
| primitive, e.g. `i32? count` | `i32? c = this.count;` | primitive values are copied |

The local variable is then checked as in Section 3.

## 5. Short forms

**R-6.16 (Safe access `?.`).** `x?.m(…)` and `x?.f` require a nullable operand `x`. If `x` is `null`, the result is `null` and evaluation skips the **rest of the chain**, including arguments. In `a?.b.c(f())`, when `a == null`, evaluation skips `.b`, `.c`, and `f()`. For a non-null operand, evaluation proceeds normally.

Besides fields, tuple elements and calls, elements `[i]` and ranges `[a..b]` also belong to the rest of the chain (made more precise on 27.12.2026, F-34). In `p?.v[f()]` and `p?.v[f()..]`, `f()` does not run when `p == null`, and the chain continues behind the index, for example with `p?.items[0].n`. Parentheses end it: `(p?.v)[0]` is an error because `(p?.v)` is nullable (R-6.2). There is no separate form `?[`. If a call behind `?.` returns a function value, calling that value no longer belongs to the chain: `x?.f()(5)` is an error (R-6.2).

The value of `x` is fixed before an argument, an index or a bound behind it runs, and is borrowed for reading until then (R-5.10, R-8.4): if an index changes the variable `p` in `p?.v[…]`, that is an error, and if it changes the `shared` object that is read from, `BorrowError` is thrown.

**R-6.17 (Type of `?.`).** If the chain has type `R` without `?.`, its type with `?.` is `R?`. If `R = S?`, the type remains `S?`. This also holds if the rest is a chain over `seq()` with its terminal operation (R-13.109; added on 24.12.2026). So an element behind `?.` has type `T?` and a range has type `Slice<T>?`. A chain that returns `void` is allowed only as a statement. An `own` field or an own element yields a `ref F?` borrow. Like the result of a call returning `ref T` (Chapter 5, R-5.24), bind it with `ref`; an owning variable, a result or a branch of `??` with an owning destination is an error (`Item? y = b?.item;`, correct is `ref Item? y = b?.item;`).

**R-6.18 (Null coalescing `??`).** `a ?? b` requires a nullable `a` of type `T?` (otherwise an error). On the left of `??` the literal `null` has no type and is an error, even if the target names one; the expression would always be `b`. The same applies to a choice that can only give `null` (`(c ? null : null) ?? 2`) and to the middle of `a ?? null ?? 2` (F-72, added on 1.1.2027). `b` is evaluated only if `a` is `null`. If `b` has type `T` (or is converted implicitly to `T`), the result is `T`; if `b` has type `T?`, it is `T?`. If, the other way round, `T` can be converted to the type of `b` because that is a base class or a mixin of `T`, the result has the type of `b`: with `Circle? c` and `Shape e`, `c ?? e` is a `Shape` (F-74, added on 1.1.2027). This does not apply to numbers: with `i8? q` and `i64 l`, `q ?? l` is an error. If none of this holds, this is an error, even if the target names a common base class (as for `?:`, R-8.9; wording added on 1.1.2027). `??` is right-associative: `a ?? b ?? c` means `a ?? (b ?? c)`. For ownership: if `a` is an `own` variable and the destination is an owner, `a` is moved (Chapter 5). If `a` or `b` is shared, the result is `shared T` or `shared T?` (as in R-8.9); `Foo f = m.get(1) ?? new Foo();` with `shared Foo` in the map is therefore an error.

**R-6.19 (No `??=`).** Version 1 has no assignment operator `??=`; write `x = x ?? y;`.

## 6. Interaction with other chapters

**R-6.20 (Generics).** If a type argument `T` is already nullable, `T?` is the same type. For `T = Foo?`, `T?` means `Foo?`. `Map<K, V>.get(k)` can therefore return `V?` for any `V`. When `V` is nullable, a `null` result can mean either that the key is absent or that the value is `null`.

**R-6.21 (Downcast).** `e as C` returns `C?` (Chapter 4, R-4.23). Narrow it like any other nullable value, as in `ref Circle? c = s as Circle; if (c != null) { … }`.

**R-6.22 (weak).** `w.lock()` returns `shared T?`. Check the result before accessing the object (Chapter 5, V-6).

**R-6.23 (Primitive values).** Nullable primitive values (`i32?`) have no arithmetic and no comparisons except with `null` until they are narrowed: `a + 1` with `a : i32?` is an error; `(a ?? 0) + 1` is allowed.

## 7. Example

```
string describe(Node? n, Shape s) {
    if (n == null) {
        return "leer";
    }
    // n is narrowed from this point
    ref Node? child = n.child;    // Read the field (R-6.15)
    string c = child?.name ?? "-";
    ref Circle? circle = s as Circle;
    if (circle != null && circle.r > 1.0) {
        return n.name + " groß";
    }
    assert(child != null, "Kind fehlt");
    return child.name;            // Narrowed after assert
}
```

## 8. Conformance tests

The test programs are in `conformance/ch06_null_safety/`. `cres-grammar/tools/run_tests.py` checks the syntax, `crescc test` and, as a cross-check, `cresc test` check the semantics.

| Rules | Accepted | Rejected |
|---|---|---|
| R-6.2 Dereferencing | `a01_narrowing.cres`; runtime `l05_checked_function_values.cres` | `n01_unchecked.cres`, `n10_nullable_arithmetic.cres`, `n34_nullable_function_field_called.cres` to `n39_nullable_function_in_tuple_called.cres` |
| R-6.3 Comparison with null | `a01_narrowing.cres` | `n06_compare_non_nullable.cres` |
| R-6.4 Fields, elements | `a03_fields.cres` | `n02_narrow_field.cres`, `n11_narrow_element.cres` |
| R-6.6 – R-6.8 Conditions, `if`, `switch`, `try` | `a01_narrowing.cres`; runtime `l07_facts_after_condition.cres`, `a09_facts_after_loop_try_switch.cres` | `n04_if_without_exit.cres`, `n05_wrong_side_of_or.cres`, `n42_take_in_and_condition.cres` to `n45_take_in_conditional_expression.cres`, `n47_replace_in_right_operand.cres` to `n50_replace_in_fallback.cres`, `n57_loop_with_break_completes.cres`, `n58_fact_missing_in_one_case.cres` |
| R-6.9 Loops | `a01_narrowing.cres`, `a08_loop_chain_keeps_facts.cres` | `n12_loop_invalidates_narrowing.cres`, `n33_loop_fact_lost_after_many_passes.cres` |
| R-6.10 `assert` | `a01_narrowing.cres`; runtime `l07_facts_after_condition.cres` | `n51_replace_in_assert_text.cres`, `n59_assert_or_narrows_nothing.cres`, `n60_assert_of_null_narrows_nothing.cres`; Chapter 9: `n31_program_error_in_assert_text.cres` |
| R-6.11 Assignment | `a01_narrowing.cres`; runtime `l08_mut_narrowed_variable.cres`; runtime `l06_replace_on_narrowed_variable.cres` | `n03_assignment_invalidates_narrowing.cres`, `n55_mut_nullable_argument_ends_narrowing.cres`, `n56_ref_mut_nullable_ends_narrowing.cres`, `n46_replace_with_null.cres`, `n52_target_cleared_by_value.cres`, `n53_container_cleared_by_index.cres`, `n54_null_for_type_without_question_mark.cres`, `n75_first_parameter_nullable_again_after_mut.cres`, `n76_first_variable_nullable_again_after_tuple_target.cres` |
| R-6.12 try, catch, finally | Chapter 9: runtime `l19_state_after_finally.cres`, `l21_exception_inside_statement.cres` | Chapter 9: `n19_finally_clears_before_break.cres`, `n25_exception_after_take.cres`, `n27_exception_between_condition_and_branches.cres` |
| R-6.15 Fetching | `a03_fields.cres` | `n13_move_out_of_field.cres` |
| R-6.16 – R-6.18 `?.`, `??` | `a02_shorthand.cres`; Chapter 13: runtime `l250_chain_behind_safe_access.cres` | `n07_safe_access_on_non_nullable.cres`, `n08_fallback_not_nullable.cres`, `n09_void_as_value.cres`, `n18_coalesce_incompatible_fallback.cres`, `n29_safe_access_own_field_cannot_be_moved.cres`, `n30_safe_access_own_field_of_temporary_cannot_be_moved.cres`, `n31_safe_access_own_field_cannot_be_returned.cres`, `n32_safe_access_own_field_in_coalesce_to_owner.cres`; Chapter 5: `n109_shared_before_fallback.cres`; Chapter 13: `n167_chain_behind_safe_access_in_for.cres` to `n169_chain_behind_safe_access_is_nullable.cres` |
| R-6.18 `null` on the left of `??`, fallback with the type of a base class (§24ae, 1.1.2027) | runtime `l20_coalesce_with_fallback_of_base_class.cres` | `n86_null_left_of_coalesce.cres`, `n87_null_left_of_coalesce_with_target.cres`, `n88_choice_of_nulls_left_of_coalesce.cres`, `n89_null_in_the_middle_of_coalesce.cres`, `n90_null_left_of_coalesce_as_argument.cres`, `n91_coalesce_with_fallback_of_base_class_is_no_subclass.cres`, `n92_coalesce_does_not_widen_numbers.cres`, `n93_fault_left_of_coalesce_is_reported_once.cres` |
| R-6.18 fallback of a sibling class, even if the target names the base class (1.1.2027) | – | `n84_coalesce_fallback_of_sibling_class.cres`, `n85_coalesce_fallback_of_sibling_class_as_argument.cres` |
| R-6.16 function value after `?.` (24.12.2026) | runtime `l09_function_value_after_safe_access.cres` | – |
| R-6.16, R-6.17 index and range after `?.` (27.12.2026) | `a10_index_after_safe_access.cres`; runtime `l10_index_after_safe_access.cres` to `l17_index_after_parenthesised_chain_locks.cres` | `n61_parentheses_end_safe_chain.cres` to `n74_index_after_index_changes_value.cres` |
| R-6.13 Lambdas on a chain (30.12.2026) | runtime `l18_chain_lambda_narrows_again.cres` | `n77_chain_lambda_clears_at_start.cres` to `n83_chain_filter_lambda_clears.cres` |
| R-6.13, R-6.20 Lambdas, generics | `a04_lambdas_generics.cres`, `a07_lambda_assignments.cres`, runtime `l04_lambda_assignments.cres` | `n22_lambda_invalidates_narrowing.cres`, `n23_lambda_body_runs_again.cres`, `n24_lambda_in_assigned_value.cres`, `n25_lambda_in_index.cres`, `n26_lambda_in_condition.cres`, `n27_lambda_before_operand.cres`, `n28_nested_lambda.cres`, `n40_take_in_lambda.cres`, `n41_replace_in_lambda.cres` |

## 9. Clarifications from the implementation

| No. | Proposal |
|---|---|
| V-6.1 | (accepted on 21.11.2026) Whether an expression “has a nullable type” (R-6.3, R-6.16, R-6.18) depends, for a variable, on its declared type, not on the narrowed one. After `Node? v = new Node();`, `v` is narrowed (R-6.11), but `v?.run()`, `v ?? w` and `v == null` stay allowed. For fields, elements and calls, their type counts. Reason: otherwise every narrowing would invalidate nearby code that was correct before; the runtime test `l02_safe_access.cres` uses exactly this form. |
| V-6.2 | (decided on 16.12.2026) R-6.13 only said which facts a lambda sees, not what an assignment in its body does. Both checkers discarded the state of the body entirely: `K? n = new K(); if (n != null) { U::call(() => { n = null; }); print(n.ns[0].toString()); }` was accepted, the native program read address 0, `cresc` and `cresi` ended with `InternalError`. The assignment in the lambda now ends the narrowing like any other (R-6.14), with the additions in R-6.13. Rejected: refusing every assignment to a narrowed captured variable (too strict, since `n = null;` in the lambda is harmless, only the later use is not) and ending the narrowing only at the call the lambda is passed to (more precise for arguments after the lambda, but at a position one cannot see in the text of the lambda). A `mut` argument was not affected at that time: a nullable variable could not be set to `null` through a borrow. Since 24.12.2026 it can if its type is copyable (R-8.19); a `mut` argument and a `ref mut` binding of type `T?` therefore count like the assignment (R-6.11). `take(mut x)` and `replace(mut x, null)` on the captured variable itself had been overlooked; since 24.12.2026 they count like the assignment (R-6.11). |
