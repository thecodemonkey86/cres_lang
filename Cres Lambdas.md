# Cres Lambdas and Function Types (Chapter 10)

[Deutsch](Cres%20Lambdas.de.md)

This document is Chapter 10 of the language specification; the “Cres Specification Outline” lists all chapters. It defines what lambdas are, how they capture variables and how function types work. The type rules for `Func` are in Chapter 4 (R-4.37, R-4.38); how capture maps to borrows and moves, in Chapter 5 (Section 7); narrowing in lambdas in Chapter 6 (R-6.13).

All decisions are final (see “Cres Design Decisions”, Sections 11 and 23). Every normative rule has a number `R-10.n`. The conformance tests are in `conformance/ch10_lambdas/`.

## 1. Overview

| | Ordinary lambda | `own` lambda |
|---|---|---|
| Syntax | `(i32 x) => x + offset` | `own (i32 x) => x + offset` |
| Captures | by borrow, reading or mutable | by value: copied, shared or moved |
| May stand | only as an argument of a call or called directly | wherever a `Func` value may stand |
| Lifetime | until the end of the call | like every `own` value |
| Typical use | `list.seq().forEach(…)`, `list.sortBy(…)` | storing callbacks, returning functions |

## 2. Lambdas

**R-10.1 (Syntax).** A lambda consists of a typed parameter list, `=>`, and a body that is either an expression or a block. An initial `own` makes it an `own` lambda. Parameters use the same markers as method parameters. The default is a read-only borrow, `mut` is a mutable borrow, and `own` takes ownership; `mut` and `own` together are an error (decided on 23.12.2026). A parameter may decompose a tuple (R-10.19). There is no explicit capture list.

**R-10.2 (Expression syntax).** A lambda stands at the level of an expression; its body extends to the end of the enclosing expression. Parenthesize a lambda used as an operand or called directly, as in `((i32 a) => a)(3)` (Specification Outline, Section 3.1).

**R-10.3 (Return type).** An expression-bodied lambda returns the type of its expression, including `void`. A block-bodied lambda returns the common type of its `return` values under the rules for `? :` (R-8.9). Without a value-bearing `return`, the type is `void`. A lambda that only yields `null` determines no return type; unless an expected `Func` type names it, this is an error (R-4.40). If a `Func` type is expected, the compiler checks the lambda against it and types its literals using the expected return type.

**R-10.4 (Type without context).** Without an expected function type, an `own` lambda such as `var f = own (i32 x) => x + 1;` has type `Func<P₁, …, Pₙ, R>`, inferred from its parameter types and the return type in R-10.3. Ordinary lambdas can appear as call arguments or direct callees (R-10.7), but not in a tuple or vector that is itself an argument or the result of a lambda: `f(((i32 a) => a, 1))` with `f<T>(T x)` is an error.

**R-10.5 (Body).** A lambda body follows the method-body rules for definite return (R-8.26), unused results (R-8.13), and exceptions (Chapter 9). `return` leaves only the lambda, not the surrounding method. `break` and `continue` cannot leave the lambda. A lambda cannot return a borrow (Chapter 5, V-4); the body of the lambda of `flatMap` names a source and returns no value (R-13.114; made precise on 1.1.2027).

## 3. Capture

**R-10.6 (What is captured).** A lambda captures every local variable and parameter of the enclosing method that its body uses. It also captures `this` if it refers to `this` or accesses a member without an explicit receiver.

**R-10.7 (Ordinary lambdas).** An ordinary lambda captures by borrow:
- **mutable**, if the body assigns to the variable, borrows it mutably (`mut x`) or calls a `mut` method on it, and the same for its fields;
- otherwise **reading**.

An ordinary lambda cannot move a captured variable: it only borrows it and can run more than once. This also holds for an `own` lambda in its body that would have to move the variable into itself (R-10.8): `f((i32 a) => own (i32 z) => v[0] + z)` with an `i32[] v` from outside is an error. It may capture copyable values and variables that are created in the outer lambda (made precise on 24.12.2026).

An ordinary lambda may appear only as an argument or in a direct call such as `((i32 v) => v + 1)(3)`. Its borrows last for the call and participate in loan checking alongside borrowed arguments (R-5.9 and R-5.10), also towards the arguments after the lambda and for every type, a copyable one included (decided on 23.12.2026): `f(() => { x = new B(9); return 1; }, x)` is an error like `f(mut x, x)`, and so are two lambdas of one call of which one writes what the other uses. `list.sortBy((Foo a, Foo b) => a.x - list[0].x)` is therefore an error, because `list` would be borrowed mutably and for reading at the same time. The stages and terminal operations of a chain (Chapter 13, R-13.109) take ordinary lambdas as arguments; the compiler inserts them into the fused loop.

**R-10.8 (`own` lambdas).** An `own` lambda captures by value, at the moment when the lambda expression is evaluated:
- primitive values are copied,
- strings and `shared` values are shared (count + 1), `weak` values are copied,
- `own` values are moved into the lambda; the variable is moved afterwards (Chapter 5, R-5.3).

The lambda does not see later changes of the variable.

**R-10.9 (Borrows cannot be captured by value).** An `own` lambda cannot capture a variable holding only a borrow of an object. Examples include parameters without `own`, `ref` variables, local slices, loop elements, and variables from borrow blocks. Use `copy(x)` first to make an owned copy. This does not apply to a value of a copyable type (R-5.26): primitive values, strings, `shared` and `weak` values, enums without data, tuples of copyable parts, `T?` over such a type and a type parameter with the constraint `Copyable` are copied, also out of a read parameter, a loop variable or a `case` binding (made precise on 24.12.2026).

**R-10.10 (No this in `own` lambdas).** An `own` lambda must not use `this`, neither directly nor indirectly (through a member without an object), because `this` is a borrow. The values that are needed are first stored in local variables.

**R-10.11 (Immutable captures).** In the body of an `own` lambda the captured values are immutable: no assignment to a captured variable, no move out of it, not even into an inner `own` lambda (R-10.8), and on a captured `own` object neither a `mut` borrow nor a `mut` method. A call therefore never changes the lambda. Objects behind a captured `shared` reference are exempt: they stay mutable, as through every `shared` reference (Chapter 5, V-1 and V-8, with the runtime check). Mutable state is therefore kept in a captured `shared` object.

**R-10.12 (Narrowing).** A captured variable that is narrowed at the lambda expression is also narrowed inside the lambda, unless the lambda assigns a nullable value to it, also with `replace` or `take`; then its narrowing ends in the body and, from the lambda on, also outside (R-6.13).

## 4. Function Types and Function Values

**R-10.13 (Func).** `Func<P₁, …, Pₙ, R>` describes a function with parameters `P₁ … Pₙ` and return type `R`. Its parameters use the markers from R-10.1. `Func<Foo, void>` borrows read-only, `Func<mut Foo, void>` borrows mutably, and `Func<own Foo, void>` takes ownership. `mut` is allowed only for parameters of `Func`, not at the return type and not in other generic types. `void` is allowed only as the final type argument. Function types are structural and invariant (R-4.37).

**R-10.14 (Matching a function type).** A lambda matches `Func<P₁, …, Pₙ, R>` if it has `n` parameters with exactly the types and markers `Pᵢ`, and its return value can be converted to `R`. For `R = void`, it must return no value. The argument of a chain, in contrast, is called with the element and may have wider parameter types, the first parameter of `fold` also without `own` (R-13.111; added on 24.12.2026).

**R-10.15 (Function values).** A value of the type `Func<…>` is an `own` object; it arises only from an `own` lambda. Assigning it and passing it to an `own` parameter move it. It can become `shared` (`shared Func<i32, i32> f = …;`) and is then a shared value (Chapter 4, R-4.53): all holders call the same function, `same` compares the identity, `weak Func<…>` refers to it, and the captured values are released once, after the last holder. An `own` lambda as the argument for a parameter `shared Func<…>` becomes a shared value as well. A function value cannot be copied (`copy(f)` is an error), not even as a part of another value (Chapter 7, R-7.11).

**R-10.16 (Parameters of type Func).** A parameter `Func<…> f` takes an ordinary lambda, an `own` lambda, or an existing function value as a read-only borrow. The method may call `f` any number of times or pass it as an argument. It cannot store or return it. An `own Func<…> f` parameter takes ownership and accepts only `own` lambdas and function values. An ordinary lambda is an error at every other place that keeps the function value as well, because its borrows end with the call: at a parameter with `shared`, at `own T` if `T` is the function type (`same<R>(own R x)`), when it is inserted into a collection (`all.push(() => k)`), and at an `own` parameter of a function value. The only exception is the function of a thread in a scope (Chapter 16, R-16.12; clarified on 24.12.2026). The same holds for parameters of an `extern` method: a `Func` parameter borrows the function value for the duration of the C call, an `own Func` parameter moves it to C until C releases it (R-15.25, R-15.26).

**R-10.17 (Calling a function value).** Use `f(a₁, …, aₙ)` for a variable or parameter, or call a field such as `this.handler(x)` or a tuple element such as `t.0(x)` (element added on 24.12.2026). The function value must not be nullable (R-6.2), whether it comes from a variable, a field, an element or a result: `h.f(5)` with a field `Func<i64, i64>? f` is an error. The arguments follow the rules for method calls (Chapters 5 and 8). A call only reads the function value and is possible through every borrow. It borrows the function value like a receiver, already while the arguments are evaluated (Chapter 5, 4.2; decided on 23.12.2026): `f(eat(f))` with an `own` parameter is an error. If the function value lies in a `shared` object, the object is locked for reading until the call ends; a lambda that replaces or removes itself while it runs throws `BorrowError`. If the call returns a value, R-8.13 applies (an unused result is an error, `discard` drops it).

**R-10.18 (Overloading).** A lambda argument is an exact match for an overload if it matches the parameter type under R-10.14. Otherwise the candidate is inapplicable (R-7.17). This includes its result: variants with the same parameter types differ by the return type into which it can be converted. If it fits several of them, the call is ambiguous. An error in the body that remains with every variant is reported as such, not as an error in the choice (added on 24.12.2026). Where an overload derives a type parameter from the return type of the lambda (R-7.28), a lambda that returns a value does not match a function type that returns `void`, and vice versa.

**R-10.19 (Destructuring parameter).** A parameter of a lambda may decompose a tuple: `((T₁ a, …, Tₙ z)) => …` has one parameter of type `(T₁, …, Tₙ)`. Without a marker the names are reading borrows of the elements by R-4.49 (copies for primitive types and `string`); with `own` before the parenthesis the tuple taken over is decomposed by R-4.36, and the names own their elements. `own` does not stand before a single part, because the tuple is borrowed or taken over as a whole (added on 24.12.2026). `mut` before a destructuring parameter is an error. The number of names must match the number of elements, and the types must match without conversion (R-4.34). Mixing with ordinary parameters is allowed: `(i64 i, (string k, i64 v)) => …`. The names are in scope in the whole body; an expression body of a `void` lambda may, as usual, be an expression without a value (R-10.3).

## 5. Example

```
class Button {
private:
    Func<void>? onClick;              // stored callback: own lambdas only
public:
    void setHandler(own Func<void> f) mut {
        this.onClick = f;
    }
    void click() {
        ref Func<void>? h = this.onClick;   // get the nullable own field with ref (R-6.15)
        if (h != null) {
            h();
        }
    }
}

class Demo {
public:
    static void each(mut Foo[] list, Func<mut Foo, void> f) {
        for (mut Foo x : mut list) {
            f(mut x);
        }
    }

    void run(mut Foo[] list, mut Button b, shared Counter c) {
        i32 limit = 10;
        i32 sum = 0;
        list.seq().forEach((Foo f) => { if (f.x < limit) { sum += f.x; } });   // borrows limit for reading, sum mutably
        Demo::each(mut list, (mut Foo f) => f.bump());                         // Func<mut Foo, void>
        b.setHandler(own () => { c.increment(); });                            // c is shared
        var square = own (i32 x) => x * x;                                     // Func<i32, i32>
        i32 n = square(4);
    }
}
```

`click` shows the interplay with Chapters 5 and 6: `Func<void>? h = this.onClick;` would be a move out of the field; to call it, the nullable field is therefore fetched with `ref` and checked. In `run`, the `own` lambda changes the counter through the captured `shared` reference `c` (R-10.11).

## 6. Conformance tests

The test programs are in `conformance/ch10_lambdas/`. `cres-grammar/tools/run_tests.py` checks the syntax, `crescc test` and, as a cross-check, `cresc test` check the semantics. The example from Section 5 is the runtime test `l20_example_lambdas`.

| Rules | Accepted | Rejected |
|---|---|---|
| R-10.3, R-10.4 return type, `var` | `a01_basics.cres`; runtime `l11_own_lambdas_in_inferred_types.cres` | `n01_non_own_lambda_in_var.cres`, `n02_return_type_mismatch.cres`, `n17_inferred_lambda_missing_return.cres` to `n19_inferred_lambda_value_and_empty_return.cres`, `n46_regular_lambda_in_tuple_argument.cres` to `n52_called_lambda_result_null.cres` |
| R-10.5 body | `a01_basics.cres` | `n03_break_from_lambda.cres` |
| R-10.7 ordinary lambda | `a02_capture.cres`, runtime `l02_lambda_writes_outer.cres`, `l10_lambda_loans_end_with_call.cres`, `l13_lambda_sets_bound_names.cres` | `n04_store_non_own_lambda.cres`, `n05_loan_conflict.cres`, `n25_regular_lambda_moves_captured.cres`, `n31_lambda_loan_covers_later_argument.cres` to `n41_lambda_loan_covers_argument_of_direct_call.cres`, `n45_string_argument_in_second_lambda.cres`, `n53_own_lambda_moves_out_of_lambda.cres`; Chapter 13: `n158_chain_first_moves_captured.cres` to `n160_chain_source_of_for_moves_captured.cres` |
| R-10.7 captured: a `case` binding, `ref mut` to a variable, a parameter in the argument of `base` and a variable of type `T` (24.12.2026) | runtime `l14_lambda_uses_case_binding.cres`, `l15_lambda_captures_ref_mut_of_variable.cres`, `l16_lambda_in_base_arguments.cres`, `l17_ref_mut_to_captured_variable.cres`, `l18_captured_type_parameter_as_mut_argument.cres` | –, `n56_comparator_reads_sorted_vector.cres` |
| R-10.8 – R-10.11 `own` lambda | `a02_capture.cres`; runtime `l12_own_lambda_inside_lambda.cres`, runtime `l01_capture.cres`, `l03_capture_weak_parameter.cres`, `l04_capture_ref_local.cres` | `n06_borrow_by_value.cres`, `n07_this_in_own_lambda.cres`, `n08_mutate_captured_value.cres`, `n09_moved_after_capture.cres`, `n54_own_lambda_moves_out_of_own_lambda.cres`, `n24_own_lambda_moves_captured.cres`, `n26_own_lambda_mut_method_on_captured.cres` to `n29_own_lambda_captured_mut_argument.cres` |
| R-10.9 values of a copyable type (24.12.2026) | runtime `l28_own_lambda_captures_copied_values.cres` | `n64_own_lambda_captures_borrowed_tuple.cres` |
| R-10.13, R-10.14 Func | `a03_function_types.cres`; Chapter 13: runtime `l252_chain_wider_parameter_types.cres`, `l253_chain_sorted_with_wider_types.cres` | `n10_mut_on_return_type.cres`, `n11_mut_in_other_type.cres`, `n12_parameter_mismatch.cres`, `n20_lambda_parameter_form.cres`; Chapter 13: `n171_chain_sorted_with_narrower_type.cres`, `n172_chain_sorted_by_narrower_type.cres` |
| R-10.15 – R-10.17 function values | `a03_function_types.cres`, runtime `l06_direct_call_arguments.cres`, `l08_shared_function_value.cres`, `l09_function_types_run.cres`; Chapter 5: runtime `l133_running_function_value_replaces_itself.cres` to `l135_function_value_replaced_by_its_argument.cres`, `l260_choice_as_argument_of_function_value.cres` | `n13_copy_func.cres`, `n14_store_parameter.cres`, `n15_unused_result.cres`, `n30_copy_shared_func.cres`, `n42_function_value_moved_by_own_argument.cres` to `n44_function_value_of_choice_moved_by_argument.cres`; Chapter 6: `n34` to `n39` |
| R-10.17 function value in a field with `mut` and `own` parameters (24.12.2026) | runtime `l19_function_value_in_field_with_mut.cres` | – |
| R-10.2, R-10.3, R-10.8 `own` lambda called at once (24.12.2026) | runtime `l26_own_lambda_called_at_once.cres`, `l27_result_type_of_called_lambda.cres` | – |
| R-10.5, R-10.8, R-10.15 temporaries in the body, function values as temporaries, captured tuples (24.12.2026) | runtime `l22_own_lambda_copies_ref_mut_name.cres`, `l23_temporaries_of_lambda_bodies.cres`, `l24_function_values_as_temporaries.cres`, `l25_replaced_function_value.cres` | – |
| R-10.17 function value in a tuple element (24.12.2026) | runtime `l29_call_of_tuple_element.cres` | `n67_call_of_tuple_element_without_function.cres`, `n68_call_of_nullable_tuple_element.cres`, `n69_unused_result_of_tuple_element_call.cres` |
| R-10.16 an ordinary lambda for a parameter that keeps the function value; type parameters with the type of a lambda (24.12.2026) | runtime `l21_lambda_types_type_parameter.cres` | `n57_regular_lambda_for_own_parameter.cres` to `n62_regular_lambda_for_function_value.cres`; R-4.51: `n63_inferred_lambda_returns_slice.cres` |
| R-10.18 overloading | `a04_overloading.cres` | `n16_lambda_matches_no_overload.cres` |
| R-5.9, R-4.41, R-10.18 lambda at a `mut` or `weak` parameter, error in the body (1.1.2027) | – | `n72_lambda_for_mut_parameter.cres`, `n73_mut_before_lambda.cres`, `n74_own_lambda_for_weak_parameter.cres`, `n75_error_in_lambda_body_stays.cres` |
| R-10.10 method of `this` without a receiver in an `own` lambda (1.1.2027) | – | `n76_method_of_this_in_own_lambda.cres` |
| R-10.17 number of arguments (1.1.2027) | – | `n77_function_value_with_too_few_arguments.cres`, `n78_lambda_called_with_too_many_arguments.cres` |
| R-10.1, R-10.19 destructuring parameter | `l05_destructuring_parameter.cres` | `n21_destructuring_parameter_mut.cres`, `n22_destructuring_parameter_count.cres`, `n23_destructuring_parameter_widened.cres`, `n55_lambda_part_parameter_assigned.cres` |
| R-10.1, R-10.19 `own` next to `mut` and before a part (24.12.2026) | `a05_own_beside_owned_tuple.cres` | `n65_own_next_to_mut.cres`, `n66_own_part_of_borrowed_tuple.cres`, `n70_own_part_of_owned_tuple.cres`, `n71_own_second_part_of_owned_tuple.cres` |
