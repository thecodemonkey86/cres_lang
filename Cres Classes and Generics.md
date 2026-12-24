# Cres Classes, Mixins and Type Parameters (Chapter 7)

[Deutsch](Cres%20Classes%20and%20Generics.de.md)

Status: 11/21/2026, Draft 0.1. This document fills Chapter 7 of the Cres Specification Outline, which regulates the structure of classes, constructors, destructors and copies, inheritance and overwriting, overloading, mixins and generic types and methods. Which types result from this and how they relate to each other is governed by Chapter 4; Ownership and Borrows Chapter 5; `export` Chapter 11.

All determinations have been decided (see Cres Design Decisions, Sections 8–10 and 20). `R-7.n` Conformance tests shall be carried out in: `conformance/ch07_classes/`.

## 1. Class

**R-7.1 (Construction).** A class consists of fields, methods, constructors, at most one destructor, at most one copy declaration `copy(…)`, mixin imports and visibility labels. Field names are unique within the class and its base classes, parameter names within a method or constructor. A field and a method must not have the same name; inherited methods and those of the imported mixins count as well.

**R-7.2 (visibility).** A label `public:`, `protected:` or `private:` applies to all subsequent members until the next label. `private`.
- `public`: Visible wherever the class is visible.
- `protected`: in class and in all subclasses, also in other projects (chapter 11).
- `private`: only in the body of the class itself, but there for all its objects.

Mixin imports are outside the visibility rules; the methods of a mixin are always `public` (R-7.18).

**R-7.3 (Fields).** A field can have an initializer (`i32 count = 0;`). Initializers are evaluated in declaration order when an object is created (R-7.6). An initializer reads from `this` only fields of its own class that are declared above it and have an initializer themselves; any other field, an inherited one, a method call on `this` and `this` itself are an error there (R-7.7). `static const` fields need a value that is fixed at compile time; there are no mutable static fields.

**R-7.4 (This is).** In Methods, Constructors, Destructors and `copy` it denotes `this` the current object. In a method without `mut` it is a reading Borrow, in a `mut` method, in the constructor, in the destructor and in `copy` an alterable Borrow (chapter 5). Static methods do not have `this`.

## 2. Constructors

**R-7.5 (Constructors).** A class can have multiple constructors with different parameter lists; `new C(args)` choose one according to the rules for overloading (section 5); if a class does not have a constructor, it gets a parameterless one if each field has an initializer or is nullable; otherwise `new C()` there is an error.

**R-7.6 (Order of construction).** `new C(args)` proceeds in this order (changed on 24.12.2026):
1. The field initializers of the class in declaration order.
2. The body of the constructor up to the end of the first statement at its top level after which every non-nullable field of the class is set (R-7.7). If all of them already have a value, this is no statement at all.
3. The base constructor by the same steps: the one named with `: base(…)`, otherwise the parameterless one of the base class. If the base class has no parameterless constructor, `: base(…)` is mandatory; the one called without `: base(…)` must be visible as well (R-7.2).
4. The rest of the body.

The arguments of `: base(…)` are evaluated only in step 3. They see the parameters and the fields of the class itself, not the variables of the body. Through a virtual method the base constructor can change these fields too (R-7.8); therefore none of them is borrowed while it runs, not even to an argument. An argument can read numbers and strings from them, while `: base(box)` with a field `Box box` is an error (R-5.9). If the body ends with `throw` or `fail` in step 2, the base constructor does not run.

```cres
class Shape {
public:
    string text;

    constructor(string name) {
        text = name;
        text = $"{name} with area {area()}";
    }

    virtual i64 area() { return 0; }
}

class Rect : Shape {
public:
    i64 w;
    i64 h;

    constructor(i64 w, i64 h) : base("rectangle") {
        this.w = w;
        this.h = h;      // the last own field: now the constructor of Shape runs, area() reads w and h
        print(text);     // rectangle with area 12
    }

    override i64 area() { return w * h; }
}
```

**R-7.7 (Complete initialization).** At the end of the constructor and at each `return` in it, each non-nullable field is assigned, on each path through the body (made precise on 22.12.2026). The paths are the same as for local variables (R-4.46, R-9.17): a target in a tuple, each branch of `switch` and an assignment before `break` count, a path through `throw` or `fail` need not set anything, and a `finally` block around a `return` still runs before the end. Before this is the case, `this` may only be used to set fields and to read fields that are already set: no method calls on `this`, no passing on of `this` (Chapter 5, V-10). Nullable fields without an initializer are `null`.

The base part comes into being only with the base constructor (R-7.6). Before that, thus also in the arguments of `: base(…)`, a constructor may neither read nor set an inherited field nor use `this` in any other way, even if all fields of the class itself are set; a `return` is an error there. In a field initializer only the fields that R-7.3 names count as set.

**R-7.8 (Virtual calls).** When `this` is fully initialized, calls of virtual methods in the constructor are dynamic: the version of the actual class runs. This also holds in the base constructor. It runs only when every subclass has set its fields (R-7.6); a method of the subclass thus finds a complete object there, only the rest of the body of the subclass is still to come.

## 3. Destructor and Copy

**R-7.9 (Destructor).** A destructor `destructor() { … }` has no parameters and is never called directly; on release, the destructors run from the actual class to the top base class, after which the fields are released (Chapter 5, V-7). Virtual methods in the destructor are dynamic, because the fields of derived classes are still alive at this time.V-11).

**R-7.10 (Copy declaration).** `copy(C other) { … }` specifies how a copy of `C` is made. `other` is a reading borrow. The body initializes `this` like a constructor, by the same steps (R-7.6, R-7.7). The `copy` of the base class with the same `other` takes the place of the base constructor: it runs as soon as all fields of the class itself are set. If the base class has none, `copy` in the subclass is an error.

**R-7.11 (Copy is virtual).** `copy(a)` selects the copy declaration according to the actual class of the object; the result has the static type of `a` as a `own` value and is a complete object of the actual class; therefore, if a class has a `copy`, each subclass must have its own `copy`. If the static class of `a` has no `copy`, `copy(a)` is an error. `a` is borrowed like an argument while the copy declarations run; if `a` lies in a `shared` object, the object is locked for reading for as long (Chapter 5).

## 4. Inheritance and overriding

**R-7.12 (inheritance).** A class inherits from at most one class (`class A : B`); `B` is a class, not a mixin. Inheritance cycles are an error, and so are cycles of mixin imports, even with other type arguments (`mixin M<T> { import M<T[]>; }`). The subclass inherits all fields and methods.

**R-7.13 (virtual, abstract, override).**
- Only methods with `virtual` or `abstract` can be overwritten. An overwritten method remains overwritten; a `sealed` does not exist in version 1.
- A method that overrides an inherited one or implements an abstract one carries `override`.Without `override`, a method of the same name with the same parameter types is an error.
- `override` requires the same parameter types including ownership modes and `mut`, the same `mut` mode of the method and the same return type. The visibility must not become narrower (`public` remains `public`). A generic method also needs as many type parameters with the same constraints; their names may differ (`k<U : Copyable>(U x)` overrides `k<T : Copyable>(T x)`).
- Static methods are never virtual.

**R-7.14 (Abstract classes).** A class with at least one abstract method, whether owned, inherited or as an unfulfilled mixin requirement, must be an `abstract class`. Abstract classes can have constructors, which a subclass calls with `: base(…)`, but they cannot be created with `new`, not even in their own methods.

**R-7.15 (Calling base versions).** In a method of the class `base.m(…)` calls the version of `m` from the base class and `M::m(…)` the one from the imported mixin `M`, both for `this`. If that version has no body (an abstract method or a requirement of the mixin), the call is an error. Outside the class and for objects other than `this` these calls do not exist.

## 5. Overloading

**R-7.16 (Overloaded methods).** Several methods or constructors of a class may be called identical if their lists of parameters differ.
- in the return type; or
- in ownership or borrow marking of the parameters (`f(Foo x)` next to `f(own Foo x)` or `f(mut Foo x)`)

A static and an instance method must not have the same name, even if the other one is inherited or abstract or comes from a mixin: a static method overrides nothing and satisfies no requirement. The same holds among the methods and requirements of a mixin. Inherited methods and those imported from mixins count in the resolution.

**R-7.17 (Dissolution).** In the case of a call, all visible variants with the name and the appropriate number of arguments are considered. A generic variant whose derived type arguments do not satisfy a constraint (R-7.26) is dropped before the ranking as long as another variant fits; if no other fits, the unsatisfied constraint is reported. For each argument, each variant is ranked:

| Rank | Arguments → Parameters |
|---|---|
| 0 – exactly | Same type (ownership according to Chapter 5); Literal with its standard type (`1` → `i32`, `1.0` → `f64`); `null` → nullable type; Lambda with exactly matching parameter types |
| 1 – Adjustment of the number | Literal fits into another number type; automatic number conversion (Chapter 4, R-4.6) |
| 2 – Upcast | Class → Base class or mixin (R-4.22) |
| 3 – Zero | `T` → `T?` (together with one of the above ranks counts the worse) |

If two variants of an argument have the same rank, the one with the **special** parameter type is better: the one that can be automatically converted into the other (`i32` before `i64`, `Circle` before `Shape`).

The variant chosen is the one that is worse on no argument and better on at least one than any other. If there is a tie, a non-generic variant wins against a generic one. If there is no such variant, the call is ambiguous and an error; help with `cast` or a variable of the desired type.

An argument made of `? :`, `??` or parentheses whose ends are all number literals (`b ? 0 : 1`) is ranked like a literal for every variant: if its type without context does not fit the parameter, the worst rank of its ends counts; if one of the ends does not fit, the argument does not fit. With `f(ui8)` and `f(string)`, `f(b ? 0 : 1)` therefore chooses `f(ui8)`, and `f(b ? 1 : 300)` is an error. For a variant the argument already fits with its own type, the rank does not change.

Examples:
- For `f(i32)` and `f(i64)` select `f(1)` `f(i32)` (exact), and `f(x)` with `x : i8` also (both number adjustment, `i32` is more specific).
- For `f(i64)` and `f(f64)` `f(1)` is ambiguous: both are number adjustment, and neither `i64` nor `f64` can be automatically converted into the other.
- For `f(Shape)` and `f(Circle)` select `f(circle)` `f(Circle)`.

## 6. Mixins

**R-7.18 (Construction).** A mixin contains instance methods with hull, requirements (methods without hull) and imports of other mixins. It has no fields, no constructors, no destructor, no `copy`, no static methods and no constants. All of its methods are `public`.A mixin may have type parameters (`mixin Equatable<T>`).

**R-7.19 (Definition test).** The hulls of a mixin are tested once, at the definition. `this` has the type of mixin; only the own methods, the requirements and the methods of imported mixins are available.

**R-7.20 (Imports).** `import M;` in a class acts as if the methods of `M` were in the class. Each requirement of `M` must be met by a method of the class: its own, inherited or from another mixin, with exactly the signature of the requirement, for a generic method including the constraints (R-7.13). If a mixin imports another, the methods and requirements of that one pass on as well. If the same mixin is imported in several ways, it counts once; this also holds if the base class already imports it: its versions stay in force, and the import does not bring the body of the mixin again. The type arguments are part of the identity of a generic mixin: `Source<i32>` and `Source<i32>` are the same mixin, `Source<i32>` and `Source<string>` are two. An abstract class may leave requirements open (R-7.14); they then count as abstract methods and must be met by the first concrete subclass at the latest.

**R-7.21 (Conflicts).** If two imported mixins, a mixin and the class, or a mixin and the base class bring a method with a body with the same name and the same parameter types, this is an error, unless the class itself defines this method with `override`. In it, the class can call one version specifically (`Printable::describe()`, R-7.15). Its own version stands in for each of these mixin methods and must therefore fit each of them, as R-7.13 demands of an overriding method; this also holds beside a method of the base class that it overrides. Same names with different parameter types are not conflicts, but overloads. Two instances of the same generic mixin with different type arguments are two mixins (R-7.20): if `Source<i32>` and `Source<string>` both bring `values()`, this is a conflict, regardless of the order of the imports and even if only the return type differs.

**R-7.22 (Mixin as a type).** A mixin is a type (Chapter 4, R-4.22). Its methods and requirements can be called through a value of the mixin type; the call goes to the version of the actual class that replaces this method or satisfies this requirement. If the class imports a generic mixin with several type arguments, those of the static type decide: through `Source<i32>` the call reaches the version for `Source<i32>`, also in generic code through `Source<T>` and through the constraint `S : Source<T>`. Mixin methods with `virtual` can be overridden in subclasses.

## 7. Type parameters

**R-7.23 (Declaration).** Classes, mixins and methods may have type parameters. The type parameters of a declaration have different names. A constraint is a mixin type, `new()`, `Transferable` (R-16.8) or `Copyable` (R-7.29); several are linked to `&`: `class Pool<T : Comparable<T> & new()>`.

**R-7.24 (Definition test).** A generic hull shall be tested once for all type arguments; at type `T` values only:
- the methods of the mixins from the constraints,
- assignment, move and borrow in accordance with Chapter 5,
- `==` and `!=` if `T : Equatable<T>` (Chapter 4, R-4.42),
- `new T()` if `T : new()`,
- copying a value if `T : Copyable` (R-7.29): assignment and passing copy instead of moving, and a value can be read from a field, an element or a borrow (`ref T`),
- `T?` and the null tests of Chapter 6.

The constraints of a method with a `where` clause (R-7.30) apply in its body in addition to those of the class.

**R-7.25 (New()).** The type argument for a parameter with `new()` must be a non-abstract class with a visible parameterless constructor ()R-7.5Primitive Types `new()` not.

**R-7.26 (instantiation).** Whenever a generic type is used or a generic method is called, the compiler checks whether the type arguments meet the constraints. At the call of a method with a `where` clause it also checks the type arguments of the receiver against the constraints from `where` (R-7.30). Generic types are invariant (R-4.43).

**R-7.27 (Static Members).** Static methods and constants of a generic class are addressed with type arguments: `List<Foo>::create()` A static constant must not depend on a type parameter. In the body of a static method the type parameters of the class stand for the type arguments it was addressed with: `new T()` (R-7.25), `new Keep<T>()` and a target `shared T` (Chapter 4, R-4.53) follow them, also when the method is called without the class name from the class itself. The same holds in an `own` lambda of a method of the class, which has no `this` (R-10.10): it takes the type arguments along when it captures (M63).

**R-7.28 (Generic methods).** Type arguments of a generic method are only derived from the arguments, never written out, and if a type parameter cannot be clearly derived, this is an error; arguments of a fixed type must yield the same type for it, literals adapt (R-4.44). If the class of an argument imports the mixin of the parameter with several type arguments, the argument determines a type parameter only where all of them yield the same type; the order of the imports does not matter. A lambda passed as an argument contributes its parameter types and, where a type parameter of the method occurs in the return type of the function parameter, its return type (R-10.3); `void` is never derived as a type argument (R-4.42).

**R-7.29 (Copyable).** `Copyable` is a built-in constraint in `cres.core`, visible without `using`. It is declared as an empty mixin but is not a type of values, and no class or mixin can take it over with `import`. It is not satisfied through subtyping (R-4.42) but by R-5.26: a type argument satisfies `Copyable` if it is a copyable type, that is a primitive type, `string`, an enum without data, `shared T`, `weak T`, or `T?` or a tuple of copyable types. A type parameter satisfies it if it carries `Copyable` as a constraint itself, from its declaration or from a `where` clause. Copyability depends on the form of a type, not on its class: `shared Foo` is copyable, `Foo` is not. In the generic body the value of a type parameter with `Copyable` is copied like a value of the actual type argument (R-7.24): primitive values and `string` are copied, `shared` and `weak` references increment the count (V-9).

```cres
class Cell<T : Copyable> {
public:
    T[] history = [];
    T at(i64 i) { return history[i]; }   // copy out of an element
}
```

**R-7.30 (where).** A method of a generic class or a generic mixin can state its own constraints for type parameters of the class with `where` after the parameter list (and after `mut`): `V[] values() where V : Copyable { … }`. All constraints from R-7.23 are allowed, joined by `&`; constraints for several type parameters are separated by `,` (`where K : Copyable, V : Copyable`). Each name must be a type parameter of the class or mixin; the method's own type parameters are constrained in `<…>`. In the body, the constraints of the class and those from `where` apply. The class stays valid for every type argument; only the call requires the constraint: at the call, the type arguments of the receiver are checked against the `where` constraints (R-7.26), and in a generic body an open type parameter satisfies them only if it carries the same constraint there. A method with `where` has a body and is neither `virtual`, `abstract` nor `override`; it is not a requirement of a mixin. This way every call selects the statically checked method, and no dispatcher calls a version whose constraints a subclass does not know. `where` is a keyword only in this position; elsewhere it is a name.

## 8. Conformance tests

The test programs are in `conformance/ch07_classes/`; they are tested with `crescc test` and, as cross-check, `cresc test`.

| Rules | Accepted | Rejected |
|---|---|---|
| R-7.1 Structure | – | `n96_duplicate_parameter.cres`, `n97_duplicate_constructor_parameter.cres`, `n102_field_named_like_mixin_method.cres`, `n103_import_brings_name_of_inherited_field.cres` |
| R-7.2 Visibility | `a01_classes.cres` | `n01_private_access_from_outside.cres`, `n02_default_visibility_is_private.cres` |
| R-7.3, R-7.5 – R-7.8 Constructors | `a01_classes.cres`, `a08_base_constructor_after_fields.cres` | `n03_no_default_constructor.cres`, `n04_missing_base_call.cres`, `n05_uninitialized_field.cres`, `n69_constructor_returns_early.cres` to `n84_field_lent_to_base_constructor.cres`, `n88_private_base_constructor.cres`, `n89_private_base_constructor_without_call.cres`; runtime `l25_constructor_sets_fields_on_every_path.cres`, `l27_base_constructor_after_own_fields.cres`, `l28_base_constructor_calls_down.cres` |
| R-7.10, R-7.11 Copy | `a03_copy.cres` | `n06_missing_copy_in_subclass.cres`, `n90_copy_reads_inherited_field.cres`; runtime `l29_copy_order.cres` |
| R-7.12 Cycles of mixins | – | `n100_mixin_import_cycle.cres`, `n101_mixin_imports_itself_wider.cres` |
| R-7.13 – R-7.15 Override | `a02_inheritance.cres`; runtime `l30_call_reaches_fulfilling_method.cres`, `l34_generic_method_fulfils_and_overrides.cres` | `n07_missing_override.cres`, `n08_non_virtual.cres`, `n09_different_mode.cres`, `n10_narrower_visibility.cres`, `n11_instantiate_abstract_class.cres`, `n85_base_call_without_body.cres` to `n87_abstract_class_creates_itself.cres`, `n91_mixin_call_before_fields.cres`, `n111_override_with_stricter_constraint.cres` |
| R-7.16, R-7.17 Overloading | `a05_overloading.cres` | `n12_return_type_only.cres`, `n13_ownership_only.cres`, `n14_ambiguous.cres`, `n31_literal_branch_does_not_fit.cres`, `n93_static_method_beside_abstract_method.cres` to `n95_static_method_beside_requirement.cres`, `n104_mixin_declares_method_twice.cres`, `n105_mixin_requirement_beside_body.cres`; runtime `l13_argument_typed_by_parameter.cres`, `l14_literal_branches_overload.cres`, `l19_unmet_bound_drops_candidate.cres`; R-4.44: `n60_inference_fixed_types_differ.cres`, `n61_inference_fixed_types_differ_reversed.cres` |
| R-7.17 two constructors on one line (24.12.2026) | runtime `l1217_constructors_on_one_line.cres` | – |
| R-7.18 – R-7.22 Mixins | `a04_mixins.cres`; runtime `l31_mixin_with_different_type_arguments.cres`, `l32_mixin_imported_again.cres` | `n15_mixin_conflict.cres`, `n16_missing_requirement.cres`, `n17_static_mixin_member.cres`, `n58_generic_mixin_two_type_arguments.cres`, `n59_generic_mixin_two_type_arguments_reversed.cres`, `n106_mixin_against_inherited_method.cres` to `n110_override_fits_base_but_not_mixin.cres`, `n112_requirement_with_other_constraint.cres` |
| R-7.23 – R-7.28 Generics | `a06_generics.cres`; runtime `l26_class_type_arguments_static.cres`, `l33_many_type_arguments.cres` | `n18_new_without_constraint.cres`, `n19_unsatisfied_constraint.cres`, `n20_method_without_constraint.cres`, `n92_type_argument_from_two_imports.cres`, `n98_duplicate_type_parameter.cres`, `n99_duplicate_method_type_parameter.cres` |
| R-7.29 Copyable | runtime `l15_copyable_type_parameter.cres` | `n32_copyable_owned_class.cres`, `n33_copyable_enum_with_data.cres`, `n34_copyable_vector.cres`, `n35_copyable_func.cres`, `n36_copyable_open_parameter.cres`, `n41_copyable_as_type.cres`, `n42_import_copyable_in_class.cres`, `n43_import_copyable_in_mixin.cres`, `n45_copy_of_parameter_without_copyable.cres` |
| R-7.30 where | runtime `l16_where_clause.cres` | `n37_where_unsatisfied_at_call.cres`, `n38_where_on_virtual_method.cres`, `n39_where_on_override.cres`, `n40_where_unknown_parameter.cres`, `n44_where_method_from_method_without_where.cres` |
