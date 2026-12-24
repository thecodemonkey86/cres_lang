# Cres Lambdas and Function Types (Chapter 10)

[Deutsch](Cres%20Lambdas.de.md)

Draft 0.1, 21 November 2026. Chapter 10 specifies lambdas, variable capture, and function types. See R-4.37 and R-4.38 for `Func`, Chapter 5 Section 7 for the mapping from captures to borrows and moves, and R-6.13 for narrowing in lambdas.

The decisions for this chapter appear in Sections 11 and 23 of the design decisions. Rule numbers follow the form `R-10.n`. Tests are in `conformance/ch10_lambdas/`.

## 1. Overview

| | Ordinary Lambda | `own` Lambda |
|---|---|---|
| Syntax | `(i32 x) => x + offset` | `own (i32 x) => x + offset` |
| Captures | By read-only or mutable borrow | By value, copying, sharing, or moving as appropriate |
| Where allowed | As a call argument or in a direct call | Anywhere a `Func` value is allowed |
| lifetime | until the end of the call | Like any `own` value |
| Typical use | `list.forEach(…)`, `sort(…)` | Store callbacks or return functions |

## 2. Lambdas

**R-10.1 (Syntax).** A lambda consists of a typed parameter list, `=>`, and a body that is either an expression or a block. An initial `own` makes it an `own` lambda. Parameters use the same markers as method parameters. The default is a read-only borrow, `mut` is a mutable borrow, and `own` takes ownership. A parameter may decompose a tuple (R-10.19). There is no explicit capture list.

**R-10.2 (Expression syntax).** A lambda body extends to the end of the enclosing expression. Parenthesize a lambda used as an operand or called directly, as in `((i32 a) => a)(3)` (Specification Outline, Section 3.1).

**R-10.3 (Return type).** An expression-bodied lambda returns the type of its expression, including `void`. A block-bodied lambda returns the common type of its `return` values under the rules for `? :` (R-8.9). Without a value-bearing `return`, the type is `void`. A lambda that only yields `null` determines no return type; unless an expected `Func` type names it, this is an error (R-4.40). If a `Func` type is expected, the compiler checks the lambda against it and types its literals using the expected return type.

**R-10.4 (Type without context).** Without an expected function type, an `own` lambda such as `var f = own (i32 x) => x + 1;` has type `Func<P₁, …, Pₙ, R>`, inferred from its parameter types and the return type in R-10.3. Ordinary lambdas can appear as call arguments or direct callees (R-10.7), but not in a tuple or vector that is itself an argument or the result of a lambda: `f(((i32 a) => a, 1))` with `f<T>(T x)` is an error.

**R-10.5 (Body).** A lambda body follows the method-body rules for definite return (R-8.26), unused results (R-8.13), and exceptions (Chapter 9). `return` exits the lambda. `break` and `continue` cannot leave the lambda. A lambda cannot return a borrow (Chapter 5, V-4).

## 3. Capture

**R-10.6 (What is captured).** A lambda captures every local variable and parameter of the enclosing method that its body uses. It also captures `this` if it refers to `this` or accesses a member without an explicit receiver.

**R-10.7 (Ordinary lambdas).** An ordinary lambda captures by borrow.
- A **mutable borrow** is used if the body assigns to the variable, borrows it with `mut x`, or calls a `mut` method on it. The same applies to operations on its fields.
- Other captures are **read-only borrows**.

An ordinary lambda cannot move a captured variable: it only borrows it and can run more than once. This also holds for an `own` lambda in its body that would have to move the variable into itself (R-10.8): `f((i32 a) => own (i32 z) => v[0] + z)` with an `i32[] v` from outside is an error. It may capture copyable values and variables that are created in the outer lambda (made precise on 24.12.2026).

An ordinary lambda may appear only as an argument or in a direct call such as `((i32 v) => v + 1)(3)`. Its borrows last for the call and participate in loan checking alongside borrowed arguments (R-5.9 and R-5.10), also towards the arguments after the lambda and for every type, a copyable one included (decided on 23.12.2026): `f(() => { x = new B(9); return 1; }, x)` is an error like `f(mut x, x)`, and so are two lambdas of one call of which one writes what the other uses. `sort(mut list, (Foo a, Foo b) => a.x < list.length)` is an error because `list` would be borrowed both mutably and read-only at the same time. The stages and terminal operations of a chain (chapter 13, R-13.109) take ordinary lambdas as arguments; the compiler inserts them into the fused loop.

**R-10.8 (`own` lambdas).** An `own` lambda captures by value when the lambda expression is evaluated.
- Copy primitive values.
- Share strings and `shared` values, incrementing the reference count. Copy `weak` values.
- Move `own` values into the lambda. The source variable becomes moved (R-5.3).

Later assignments to the original variable do not affect the captured value.

**R-10.9 (Borrows cannot be captured by value).** An `own` lambda cannot capture a variable holding only a borrow of an object. Examples include parameters without `own`, `ref` variables, local slices, loop elements, and variables from borrow blocks. Use `copy(x)` first to make an owned copy. This restriction leaves primitive values, strings, `shared` and `weak` values eligible for capture: they are copyable (R-5.26), also out of a read parameter.

**R-10.10 (`this` in `own` lambdas).** An `own` lambda cannot use `this` directly or through an implicit member receiver because `this` is a borrow.

**R-10.11 (Immutable captures).** An `own` lambda cannot assign to a captured variable or move it, not even into an inner `own` lambda (R-10.8). It cannot borrow a captured `own` object mutably or call its `mut` methods, so calls leave the lambda unchanged. Captured `shared` objects retain their normal runtime-checked mutability (Chapter 5, V-1 and V-8). A lambda can hold mutable state in such an object.

**R-10.12 (Narrowing).** A captured variable that is narrowed at the lambda expression is also narrowed inside the lambda, unless the lambda assigns a nullable value to it, also with `replace` or `take`; then its narrowing ends in the body and, from the lambda on, also outside (R-6.13).

## 4. Function Types and Function Values

**R-10.13 (Func).** `Func<P₁, …, Pₙ, R>` describes a function with parameters `P₁ … Pₙ` and return type `R`. Its parameters use the markers from R-10.1. `Func<Foo, void>` borrows read-only, `Func<mut Foo, void>` borrows mutably, and `Func<own Foo, void>` takes ownership. `mut` is allowed only for parameters of `Func`. `void` is allowed only as the final type argument. Function types are structural and invariant (R-4.37).

**R-10.14 (Matching a function type).** A lambda matches `Func<P₁, …, Pₙ, R>` if it has `n` parameters with exactly the types and markers `Pᵢ`, and its return value can be converted to `R`. For `R = void`, it must return no value.

**R-10.15 (Function values).** Only `own` lambdas create owned objects of type `Func<…>`. Assignment to an owner or passing the object to an `own` parameter moves it. The object can be shared (`shared Func<i32, i32> f = …;`) and is then a shared value (Chapter 4, R-4.53): all holders call the same function, `same` compares identity, `weak Func<…>` refers to it, and the captured values are released once, after the last holder. An `own` lambda as the argument for a parameter `shared Func<…>` becomes a shared value as well. A function value cannot be copied (`copy(f)` is an error).

**R-10.16 (Parameters of type Func).** A parameter `Func<…> f` takes an ordinary lambda, an `own` lambda, or an existing function value as a read-only borrow. The method may call `f` any number of times or pass it as an argument. It cannot store or return it. An `own Func<…> f` parameter takes ownership and accepts only `own` lambdas and function values. The same holds for parameters of an `extern` method: a `Func` parameter borrows the function value for the duration of the C call, an `own Func` parameter moves it to C until C releases it (R-15.25, R-15.26).

**R-10.17 (Calling a function value).** Use `f(a₁, …, aₙ)` for a variable or parameter, or call a field such as `this.handler(x)`. The function value must not be nullable (R-6.2), whether it comes from a variable, a field, an element or a result: `h.f(5)` with a field `Func<i64, i64>? f` is an error. Arguments follow the method-call rules (Chapters 5 and 8). A call borrows the function value like a receiver, already while the arguments are evaluated (Chapter 5, 4.2; decided on 23.12.2026): `f(eat(f))` with an `own` parameter is an error. If the function value lies in a `shared` object, the object is locked for reading until the call ends; a lambda that replaces or removes itself while it runs throws `BorrowError`. R-8.13 requires a result to be used or explicitly discarded with `discard`.

**R-10.18 (Overloading).** A lambda argument is an exact match for an overload if it matches the parameter type under R-10.14. Otherwise the candidate is inapplicable (R-7.17). Where an overload derives a type parameter from the return type of the lambda (R-7.28), a lambda that returns a value does not match a function type that returns `void`, and vice versa.

**R-10.19 (Destructuring parameter).** A parameter of a lambda may decompose a tuple: `((T₁ a, …, Tₙ z)) => …` has one parameter of type `(T₁, …, Tₙ)`. Without a marker the names are read borrows of the elements per R-4.49 (copies for primitive types and `string`); with `own` before the parenthesis the tuple taken over is decomposed per R-4.36, and the names own their elements. `mut` before a destructuring parameter is an error. The number of names must match the number of elements, and the types must match without conversion (R-4.34). Mixing with ordinary parameters is allowed: `(i64 i, (string k, i64 v)) => …`. The names are in scope in the whole body; an expression body of a `void` lambda may, as usual, be an expression without a value (R-10.3).

## 5. Example

```
class Button {
private:
    Func<void>? onClick;              // Stored callback: own lambdas only
public:
    void setHandler(own Func<void> f) mut {
        this.onClick = f;
    }
    void click() {
        ref Func<void>? h = this.onClick;   // Borrow the nullable own field with ref (R-6.15)
        if (h != null) {
            h();
        }
    }
}

class Demo {
public:
    void run(mut Foo[] list, mut Button b, shared Counter c) {
        i32 limit = 10;
        i32 sum = 0;
        list.forEach((Foo f) => { if (f.x < limit) { sum += f.x; } });   // Read-only borrow of limit, mutable borrow of sum
        list.forEach((mut Foo f) => f.bump());                            // Func<mut Foo, void>
        b.setHandler(own () => { c.increment(); });                       // Shares c
        var square = own (i32 x) => x * x;                                // Func<i32, i32>
        i32 n = square(4);
    }
}
```

`click` shows the interplay with chapters 5 and 6: `Func<void>? h = this.onClick;` would be a move from the field; therefore, to call it, get the nullable field `ref` and check it. `run` In the `own` lambda changes the counter via the detected `shared` reference `c` (R-10.11).

## 6. Conformance tests

The test programs are in `conformance/ch10_lambdas/`; they are tested with `crescc test` and, as cross-check, `cresc test`.

| Rules | Accepted | Rejected |
|---|---|---|
| R-10.3 R-10.4 Return type, `var` | `a01_basics.cres`; runtime `l11_own_lambdas_in_inferred_types.cres` | `n01_non_own_lambda_in_var.cres`, `n02_return_type_mismatch.cres`, `n46_regular_lambda_in_tuple_argument.cres` to `n52_called_lambda_result_null.cres` |
| R-10.5 Tortoise | `a01_basics.cres` | `n03_break_from_lambda.cres` |
| R-10.7 Normal Lambda | `a02_capture.cres`, runtime `l10_lambda_loans_end_with_call.cres` | `n04_store_non_own_lambda.cres`, `n05_loan_conflict.cres`, `n31_lambda_loan_covers_later_argument.cres` to `n41_lambda_loan_covers_argument_of_direct_call.cres`, `n45_string_argument_in_second_lambda.cres`, `n1040_own_lambda_moves_out_of_lambda.cres` |
| R-10.7 captured: a `case` binding, `ref mut` to a variable, a parameter in the argument of `base` and a variable of type `T` (24.12.2026) | runtime `l1212_lambda_uses_case_binding.cres`, `l1213_lambda_captures_ref_mut_of_variable.cres`, `l1214_lambda_in_base_arguments.cres`, `l1215_ref_mut_to_captured_variable.cres`, `l1216_captured_type_parameter_as_mut_argument.cres` | – |
| R-10.8 – R-10.11 `own` Lambda | `a02_capture.cres`; runtime `l1042_own_lambda_inside_lambda.cres` | `n06_borrow_by_value.cres`, `n07_this_in_own_lambda.cres`, `n08_mutate_captured_value.cres`, `n09_moved_after_capture.cres`, `n1041_own_lambda_moves_out_of_own_lambda.cres` |
| R-10.13 R-10.14 Func | `a03_function_types.cres` | `n10_mut_on_return_type.cres`, `n11_mut_in_other_type.cres`, `n12_parameter_mismatch.cres` |
| R-10.15 – R-10.17 Functional values | `a03_function_types.cres`, runtime `l06_direct_call_arguments.cres`, `l08_shared_function_value.cres`, `l09_function_types_run.cres`; Chapter 5: runtime `l133_running_function_value_replaces_itself.cres` to `l135_function_value_replaced_by_its_argument.cres` | `n13_copy_func.cres`, `n14_store_parameter.cres`, `n15_unused_result.cres`, `n30_copy_shared_func.cres`, `n42_function_value_moved_by_own_argument.cres` to `n44_function_value_of_choice_moved_by_argument.cres`; Chapter 6: `n34` to `n39` |
| R-10.17 function value in a field with `mut` and `own` parameters (24.12.2026) | runtime `l1226_function_value_in_field_with_mut.cres` | – |
| R-10.1, R-10.19 Destructuring parameter | `l05_destructuring_parameter.cres` | `n21_destructuring_parameter_mut.cres`, `n22_destructuring_parameter_count.cres`, `n23_destructuring_parameter_widened.cres` |
