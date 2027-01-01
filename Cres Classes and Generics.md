# Cres Classes, Mixins and Type Parameters (Chapter 7)

[Deutsch](Cres%20Classes%20and%20Generics.de.md)

This document is Chapter 7 of the language specification; the “Cres Specification Outline” lists all chapters. It defines the structure of classes, constructors, destructors and copies, and how inheritance and overriding, overloading, mixins, and generic types and methods work. Which types result from this and how they relate to each other is defined in Chapter 4; ownership and borrows in Chapter 5; `export` in Chapter 11.

All decisions are final (see “Cres Design Decisions”, Sections 8–10 and 20). Every normative rule has a number `R-7.n`. The conformance tests are in `conformance/ch07_classes/`.

## 1. Classes

**R-7.1 (Structure).** A class consists of fields, methods, constructors, at most one destructor, at most one copy declaration `copy(…)`, mixin imports and visibility labels. Field names are unique within the class and its base classes, parameter names within a method or constructor. A field and a method must not have the same name; inherited methods and those of the imported mixins count as well.

**R-7.2 (Visibility).** A label `public:`, `protected:` or `private:` applies to all following members up to the next label. Members before the first label are `private`.
- `public`: visible wherever the class is visible.
- `protected`: in the class and in all subclasses, also in other projects (Chapter 11).
- `private`: only in the body of the class itself, but there for all its objects.

Mixin imports are outside the visibility rules; the methods of a mixin are always `public` (R-7.18).

**R-7.3 (Fields).** A field can have an initializer (`i32 count = 0;`). Initializers are evaluated in declaration order when an object is created (R-7.6). An initializer reads from `this` only fields of its own class that are declared above it and have an initializer themselves; any other field, an inherited one, a method call on `this` and `this` itself are an error there (R-7.7). `static const` fields need a value that is known at compile time; there are no mutable static fields. For this value (added on 24.12.2026):
- It runs no code of the program. Allowed are literals, other constants, enum variants without data, operators, `cast<T>(…)`, `length`, indices, and tuples, vectors and fixed arrays of such values. A call, including that of an enum variant with data, `new`, a lambda, `++`, `--` and an interpolation literal with a placeholder (R-8.29) are an error in it (`++` and `--` added on 30.12.2026).
- The compiler computes it with the types and rules of Chapter 4 as in debug mode. A program error in it (overflow, division by 0, shift count, `cast` outside the range, index) is a compile error in both modes, at the subexpression, even if nobody reads the constant. A branch of `?:`, `??`, `&&` and `||` that is not evaluated does not count: with `static const i32 M = 0;`, `static const i32 N = M == 0 ? 0 : 100 / M;` is allowed.
- A constant must not depend on itself, neither directly nor through other constants. Every name in the initializer counts here, also in a branch that is not evaluated. Such a cycle is reported once, at the constant that is declared first.
- Its type contains no `shared` and no `weak`, not even in a part (element, tuple part, type below `?`): through such a reference the constant would be mutable, and every thread would reach the same object. `shared` before a copyable type changes nothing (Chapter 4, R-4.52) and stays allowed.
- It stays where it is: nothing is moved out of a constant or its parts. `Box[] v = K::ALL;` is an error (Chapter 5, R-5.3; Chapter 8, R-8.18); `copy(K::ALL)` yields a value of its own, and a parameter without `own` and `ref` borrow it.

**R-7.4 (this).** In methods, constructors, the destructor and `copy`, `this` is the current object. In a method without `mut` it is a reading borrow; in a `mut` method, in the constructor, in the destructor and in `copy` it is a mutable borrow (Chapter 5). Static methods have no `this`.

## 2. Constructors

**R-7.5 (Constructors).** A class can have several constructors with different parameter lists; `new C(args)` chooses one by the rules for overloading (Section 5). If a class has no constructor, it gets one without parameters if every field has an initializer or is nullable; otherwise `new C()` is an error.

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

**R-7.7 (Complete initialization).** At the end of the constructor and at each `return` in it, each non-nullable field is assigned, on each path through the body (made precise on 22.12.2026). The paths are the same as for local variables (R-4.46, R-9.17): a target in a tuple, each branch of `switch` and an assignment before `break` count, a path through `throw` or `fail` need not set anything, and a `finally` block around a `return` still runs before the end. Before this is the case, `this` may only be used to set fields and to read fields that are already set: no method calls on `this`, no passing of `this` (Chapter 5, V-10). Nullable fields without an initializer are `null`.

The base part comes into being only with the base constructor (R-7.6). Before that, thus also in the arguments of `: base(…)`, a constructor may neither read nor set an inherited field nor use `this` in any other way, even if all fields of the class itself are set; a `return` is an error there. In a field initializer only the fields that R-7.3 names count as set.

**R-7.8 (Virtual calls).** When `this` is fully initialized, calls of virtual methods in the constructor are dynamic: the version of the actual class runs. This also holds in the base constructor. It runs only when every subclass has set its fields (R-7.6); a method of the subclass thus finds a complete object there, only the rest of the body of the subclass is still to come.

## 3. Destructor and copy

**R-7.9 (Destructor).** A destructor `destructor() { … }` has no parameters and is never called directly. On release, the destructors run from the actual class up to the topmost base class; after that the fields are released (Chapter 5, V-7). Calls of virtual methods in the destructor are dynamic, because the fields of derived classes are still alive at this time. If an exception leaves a destructor, the program ends (V-11).

**R-7.10 (Copy declaration).** `copy(C other) { … }` specifies how a copy of `C` is made. `other` is a reading borrow of the class itself, for a generic class with its type parameters (`copy(Pair<A, B> other)`): another type, `mut`, `own`, `shared`, `weak` and `?` are errors at this position (made precise on 24.12.2026). The body initializes `this` like a constructor, by the same steps (R-7.6, R-7.7): the field initializers of the class run before it as well, with their side effects. The `copy` of the base class with the same `other` takes the place of the base constructor: it runs as soon as all fields of the class itself are set. If the base class has none, `copy` in the subclass is an error.

**R-7.11 (Copy is virtual).** `copy(a)` selects the copy declaration by the actual class of the object. The result has the static type of `a` as an `own` value and is a complete object of the actual class. Therefore, if a class has a `copy`, every subclass must have its own `copy`. If the static class of `a` has no `copy`, `copy(a)` is an error. `a` is borrowed like an argument while the copy declarations run; if `a` lies in a `shared` object, the object is locked for reading for as long (Chapter 5).

For every other type of `a` and for the parts (added on 24.12.2026):
- `copy(a)` copies a vector, a fixed array, a tuple, a value of type `T?` and an enum with data with all parts, each by the same rules; source and copy are independent afterwards. If a part cannot be copied, `copy(a)` is a compile error, however deep the part is: with `Set<string>[] v`, `copy(v)` makes no sense, because `Set` has no `copy`.
- A value of a copyable type (Chapter 5, R-5.26) is copied as by an assignment. A part of type `shared X` or `weak X` therefore keeps its target, and only its counter goes up: after `shared Foo[] w = copy(v);` both vectors hold the same objects.
- Only the `shared` before the whole value is dropped: `copy(s)` of a value of type `shared X` yields an owned value of type `X` (Chapter 5, V-9). `copy(w)` of a value of type `weak X` is an error, because its target may already be released; only `w.lock()` yields it (Chapter 4, R-4.41).
- The following have no `copy`: a value whose type is a mixin, because the class of the object may be one without `copy`, the classes of the standard library (`Map`, `Set`, `StringBuilder`, `Thread`, …), a handle (Chapter 15, R-15.10), a function value (Chapter 10, R-10.15) and a slice, which is only a borrow (Chapter 4, R-4.51, where `toVector()` yields a vector of its elements).
- A value whose type is a type parameter can only be copied with the constraint `Copyable`, then as by an assignment (R-7.24, R-7.29).
- If the `copy` of a part throws an exception, the finished copies of the other parts are released, and the exception leaves `copy(a)`. The source stays as it was.

## 4. Inheritance and overriding

**R-7.12 (Inheritance).** A class inherits from at most one class (`class A : B`); `B` is a class, not a mixin. Inheritance cycles are an error, and so are cycles of mixin imports, even with other type arguments (`mixin M<T> { import M<T[]>; }`). The subclass inherits all fields and methods.

**R-7.13 (virtual, abstract, override).**
- Only methods with `virtual` or `abstract` can be overridden. An overridden method stays overridable; version 1 has no `sealed`.
- A method that overrides an inherited one or implements an abstract one carries `override`. Without `override`, a method with the same name and the same parameter list (R-7.16) is an error.
- `override` requires the same parameter types including ownership forms and `mut`, the same `mut` mode of the method and the same return type. `own` before a `shared` or `weak` type does not count here, because such a parameter keeps the value even without `own` (Chapter 5, V-9): `shared Item x` overrides `own T x` with `T = shared Item` and also satisfies it in a requirement (R-7.20; added on 24.12.2026). The visibility must not become narrower (`public` stays `public`). A generic method also needs as many type parameters in the same order with the same constraints; their names may differ (`k<U : Copyable>(U x)` overrides `k<T : Copyable>(T x)`). `k<A, B>(B x, A y)` does not override `k<T, U>(T x, U y)` and must not stand beside it either, because the lists are equal (R-7.16; F-69, added on 1.1.2027).
- Static methods are never virtual. A static method therefore overrides nothing, but hides an inherited static one with an equal parameter list (R-7.16), even if the two differ in `own`, `shared`, `weak`, `mut` or the type parameters: a call through the subclass means only its own one. With `f(C x)` in the base class and `f(own C x)` in the subclass `K`, `K::f(c)` is therefore not ambiguous. The return type and the `nodiscard` of the inherited method do not apply to it; through the base class the inherited one stays reachable (F-75, added on 1.1.2027).

**R-7.14 (Abstract classes).** A class with at least one abstract method, whether its own, inherited or an unsatisfied mixin requirement, must be an `abstract class`. Abstract classes can have constructors, which a subclass calls with `: base(…)`, but they cannot be created with `new`, not even in their own methods.

**R-7.15 (Calling base versions).** In a method of the class, `base.m(…)` calls the version of `m` from the base class, and `M::m(…)` calls the one from the imported mixin `M`, both on `this`. If that version has no body (an abstract method or a requirement of the mixin), the call is an error. Outside the class and for objects other than `this`, these calls do not exist.

## 5. Overloading

**R-7.16 (Overloaded methods).** Several methods or constructors of a class may have the same name if their parameter lists differ. Not allowed are variants that differ only
- in the return type,
- in the ownership form or borrow marking of the parameters (`f(Foo x)` next to `f(own Foo x)`, `f(mut Foo x)`, `f(shared Foo x)` or `f(weak Foo x)`, likewise `f(Foo? x)` next to `f(shared Foo? x)`) or
- in the names, order, number or constraints of their type parameters (`f<T>(T x)` next to `f<U>(U x)`, `f<T : Comparable<T>>(T x)` or `f<T, U>(T x)`, likewise `f<T, U>(T x, U y)` next to `f<A, B>(B x, A y)`; F-69, added on 1.1.2027).

Inside a type the form counts: `f(Foo[] x)` and `f(shared Foo[] x)` are two variants (`shared` and `weak` added on 24.12.2026), even before a copyable type, for which `shared` changes nothing (`f(i64[] x)` next to `f(shared i64[] x)`). A static and an instance method must not have the same name, even if the other one is inherited or abstract or comes from a mixin: a static method overrides nothing and satisfies no requirement. The whole rule also applies among the methods and requirements of a mixin. Inherited methods and methods imported from mixins take part in the resolution.

**R-7.17 (Resolution).** For a call, all visible variants with the name and the matching number of arguments are candidates. Before the ranking, a variant is dropped as long as another one fits if its type arguments cannot be derived (R-4.44), if a derived type argument is not allowed (a slice, R-4.51) or does not satisfy a constraint (R-7.26), or if the receiver does not satisfy its `where` clause (R-7.30; F-58, F-67, added on 1.1.2027). With `f<T>(T x)` and `f(Slice<i32>? x)`, `f(v[0..1])` therefore chooses the second. If no other fits, the type argument that is not allowed or the unsatisfied constraint or `where` clause is reported, otherwise that no variant fits. This is decided by the signatures of the methods alone. The duty from R-16.14 (Chapter 16) only arises from the bodies and drops no variant: if the body of `f<T>(T x)` opens a `Channel<T>`, `f(q)` with `i32? q` beside `f(i64? x)` still means the first and is an error (F-71, added on 1.1.2027). A variant whose markings the argument cannot satisfy is dropped as well: `mut` stands at the argument exactly if the parameter requires it (Chapter 5, R-5.9), and to a parameter with `own`, `shared` or `weak` the argument must be able to give up its value (R-5.3, V-9, R-4.41), for a choice every branch; an ordinary lambda never can (R-10.16). A lambda is not a location and therefore fits no `mut`, and a `weak` value fits only a `weak` parameter. If this leaves none of the fitting variants, all of these count again, so that the message names what is missing at the call (added on 24.12.2026, wording made precise on 1.1.2027). For each argument, each variant gets a rank:

| Rank | Argument → parameter |
|---|---|
| 0 – exact | same type (ownership form satisfiable by Chapter 5); literal with its default type (`1` → `i32`, `1.0` → `f64`); vector or array → `Slice` with the same element type; `null` → nullable type; lambda that matches under R-10.14 |
| 1 – number adaptation | literal fits into another number type; automatic number conversion (Chapter 4, R-4.6) |
| 2 – upcast | class → base class or mixin (R-4.22); value of a primitive type or `string` → `Equatable<T>`, `Comparable<T>` or `Hashable`, a number literal with its default type (R-4.22; F-48, added on 30.12.2026) |
| 3 – nullable | `T` → `T?`, also with a literal or lambda as the argument (together with one of the ranks above, the worse one counts); `S?` → `T?`, in contrast, counts like `S` → `T` (R-4.40; F-57, added on 1.1.2027) |

If two variants have the same rank for an argument, the one with the **more special** parameter type is better: the one that can be converted automatically into the other (`i32` before `i64`, `Circle` before `Shape`, `i32[]` before `Slice<i32>`). The types are compared after the type arguments are inserted. If they are equal, the argument decides nothing: with `f<T>(T x)` and `f<T>(T[] x)`, `f([1, 2])` is ambiguous. Vectors and tuples are not compared by their parts: with `f(i32[] x)` and `f(i64[] x)`, `f([b])` with `i8 b` is ambiguous (F-64, added on 1.1.2027).

The variant chosen is the one that is not worse for any argument and better for at least one than every other variant. On a tie, a non-generic variant wins against a generic one. A tie means that neither of the two is better for any argument: with `f<T>(T x, Hashable y)` and `f(Hashable x, i32 y)`, `f(1, 2)` is ambiguous because each is better for another argument (F-63, added on 1.1.2027). If there is no such variant, the call is ambiguous and an error; `cast` or a variable of the desired type helps.

Composed arguments count by their parts, because these adapt to the parameter (R-4.7, R-4.32, R-4.35; reworded on 24.12.2026):
- An **array or tuple literal** gets the worst rank of its elements, at any depth, an array literal against a vector, an array of matching length or a slice, a tuple literal against a tuple with the same number of elements: with `f(i32[])` and `f(i64[])`, `f([1, 1])` chooses the first variant and `f([1, 3000000000])` the second. `[]` fits every vector and every slice exactly. If an element does not fit, the literal does not fit. Only the elements count, not the type of the whole literal: `[l, n]` with `i64 l` and `i32 n` has rank 1 for `i64[]` (F-65, added on 1.1.2027).
- For **`? :`, `??` and parentheses**, the type of the whole expression without context counts first. If it has none or this one does not fit, the worst rank of the ends counts. On the left of `??` they count without the `?`, and `null` is not an end there, because it is never the value of the whole: with `f(ui8)` and `f(string)`, `f((b ? 1 : null) ?? 2)` chooses the first variant (F-70, added on 1.1.2027). If one of the ends does not fit, the argument does not fit. Even then the ends need a common type (R-8.9). With `f(ui8)` and `f(string)`, `f(b ? 0 : 1)` therefore chooses `f(ui8)`, and `f(b ? 1 : 300)` is an error.
- A **lambda** fits only a function type with exactly its parameter types into whose return type its result can be converted (R-10.18). Between function types there is neither a rank nor a conversion: with `f(Func<i32>)` and `f(Func<string>)`, `f(() => "a")` chooses the second; with `f(Func<i32>)` and `f(Func<i64>)`, `f(() => 1)` is ambiguous.

In the body of a generic class, only a value of type `T` fits a parameter whose type is the type parameter `T`: with `put(T)` and `put(string)`, `put("a")` chooses the second variant there (added on 24.12.2026).

Type arguments can make two methods of a generic class equal, such as `at(K key)` and `at(i64 cursor)` with `K = i64`. If exactly one of them satisfies a requirement of a mixin, a call means the other (`Map`, R-13.17). Otherwise the call is ambiguous (added on 24.12.2026).

Examples:
- With `f(i32)` and `f(i64)`, `f(1)` chooses `f(i32)` (exact), and `f(x)` with `x : i8` does so too (both are number adaptation, `i32` is more special).
- With `f(i64)` and `f(f64)`, `f(1)` is ambiguous: both are number adaptation, and neither `i64` nor `f64` can be converted automatically into the other.
- With `f(Shape)` and `f(Circle)`, `f(circle)` chooses `f(Circle)`.
- With `f(Hashable)` and `f(i32?)`, `f(1)` chooses `f(Hashable)`, with `f(Hashable)` and `f(i64)`, `f(i64)`. `f(1)` does not match `f(Equatable<i64>)`: the literal counts as `i32` there.

## 6. Mixins

**R-7.18 (Structure).** A mixin contains instance methods with a body, requirements (methods without a body) and imports of other mixins. It has no fields, no constructors, no destructor, no `copy`, no static methods and no constants. All its methods are `public`. A mixin can have type parameters (`mixin Equatable<T>`).

**R-7.19 (Checking at the definition).** The bodies of a mixin are checked once, at the definition. There, `this` has the type of the mixin; only its own methods, the requirements and the methods of imported mixins are available.

**R-7.20 (Import).** `import M;` in a class works as if the methods of `M` were in the class. Every requirement of `M` must be satisfied by a method of the class: its own, inherited or from another mixin, with exactly the signature of the requirement, for a generic method including the constraints (R-7.13). It is `public`, because everyone can call it through the mixin type (R-7.18, R-7.22). `override` is allowed on it but not needed; it is mandatory only if an abstract base class left the requirement open, because the requirement counts as an abstract method there (R-7.13; added on 24.12.2026). If a mixin imports another one, the methods and requirements of that mixin come along. If the same mixin is imported in several ways, it counts once; this also holds if the base class already imports it: its versions stay in force, and the import does not bring the body of the mixin again. The type arguments are part of the identity of a generic mixin: `Source<i32>` and `Source<i32>` are the same mixin, `Source<i32>` and `Source<string>` are two. An abstract class may leave requirements open (R-7.14); they then count as abstract methods and must be satisfied by the first concrete subclass at the latest. But there too, no own or inherited method with the same signature that is not `public` may stand beside a requirement, whether with a body or abstract, and even if another mixin satisfies the requirement: otherwise `k.f()` would have two meanings. A public abstract method may stand beside it (F-113, added on 1.1.2027).

**R-7.21 (Conflicts).** If two imported mixins, a mixin and the class, or a mixin and the base class bring a method with a body with the same name and the same parameter list (R-7.16), this is an error, unless the class itself defines this method with `override`. In it, the class can call one version explicitly (`Printable::describe()`, R-7.15). Its own version stands in for each of these mixin methods and must therefore fit each of them, as R-7.13 demands of an overriding method: the same signature, and it stays `public` (made precise on 24.12.2026). This also holds beside a method of the base class that it overrides. The same name with different parameter types is not a conflict but an overload. Two instances of the same generic mixin with different type arguments are two mixins (R-7.20): if `Source<i32>` and `Source<string>` both bring `values()`, this is a conflict, regardless of the order of the imports and even if only the return type differs.

**R-7.22 (Mixin as a type).** A mixin is a type (Chapter 4, R-4.22). Its methods and requirements can be called on a value of the mixin type; the call goes to the version of the actual class that replaces this method or satisfies this requirement. If the class imports a generic mixin with several type arguments, those of the static type decide: through `Source<i32>` the call reaches the version for `Source<i32>`, also in generic code through `Source<T>` and through the constraint `S : Source<T>`. Mixin methods with `virtual` can be overridden in subclasses.

## 7. Type parameters

**R-7.23 (Declaration).** Classes, mixins and methods can have type parameters. The type parameters of a declaration have different names. A constraint is a mixin type, `new()`, `Transferable` (R-16.8) or `Copyable` (R-7.29); several are joined with `&`: `class Pool<T : Comparable<T> & new()>`.

**R-7.24 (Checking at the definition).** A generic body is checked once for all type arguments. On values of type `T`, only these are allowed:
- the methods of the mixins from the constraints and the conversion to these mixins and to those they import (R-4.42), as an argument with rank 2 (R-7.17): with `T : Comparable<T>`, a value of type `T` fits `Comparable<T>` and `Equatable<T>`, but not `Hashable` (F-68, added on 1.1.2027),
- assignment, move and borrow by Chapter 5,
- `==` and `!=` if `T : Equatable<T>` (Chapter 4, R-4.42),
- `new T()` if `T : new()`,
- copying a value if `T : Copyable` (R-7.29): assignment and passing copy instead of moving, and a value can be read from a field, an element or a borrow (`ref T`); without the constraint `copy(x)` is an error, too (R-7.11),
- `T?` and the null checks from Chapter 6.

In the body of a method with a `where` clause (R-7.30), its constraints apply in addition to those of the class.

**R-7.25 (new()).** The type argument for a parameter with `new()` must be a non-abstract class with a visible parameterless constructor (R-7.5). Primitive types do not satisfy `new()`. A type parameter satisfies it only if it carries the constraint `new()` itself, from its declaration or from a `where` clause (made precise on 30.12.2026).

**R-7.26 (Instantiation).** Whenever a generic type is used or a generic method is called, the compiler checks whether the type arguments satisfy the constraints. This also holds for the type of the base class, for imports and for the types of fields, parameters and results, wherever the classes and enums stand that they name (made precise on 30.12.2026). At the call of a method with a `where` clause it also checks the type arguments of the receiver against the constraints from `where` (R-7.30). Generic types are invariant (R-4.43). Whether the compiler generates separate code for a type argument or carries the type arguments along at run time cannot be seen in the behaviour (made precise on 24.12.2026).

**R-7.27 (Static members).** Static methods and constants of a generic class are addressed with type arguments: `List<Foo>::create()`. A static constant must not depend on a type parameter. In the body of a static method the type parameters of the class stand for the type arguments it was addressed with: `new T()` (R-7.25), `new Keep<T>()` and a target `shared T` (Chapter 4, R-4.53) follow them, also when the method is called without the class name from the class itself. The same holds in an `own` lambda of a method of the class, which has no `this` (R-10.10): it takes the type arguments along when it captures (M63).

**R-7.28 (Generic methods).** Type arguments of a generic method are only derived from the arguments, never written out. If a type parameter cannot be derived uniquely, this is an error. R-4.44 says which arguments determine it and which are converted or adapt afterwards. `shared` and `weak` belong to the derived type where they stand in a part of the argument type and where the parameter takes over the value: with `shared P[]` for `T[]`, and with a `shared P` for `own T` or `own T?`, `T` is the type `shared P`. An argument of type `shared P` that is only borrowed, in contrast, names `P` for the parameter `T`, and beside another one that names `shared P` on the same stage it names `shared P` as well. If another one names a third type, R-4.44 applies: with `f<T>(T x, T y)`, `f(s, e)` with `shared Circle s` and `Shape e` is an error. For `shared T` and `weak T` the form already stands at the parameter, also under `?`: `shared Circle` names `Circle` there and `shared Circle?` names `Circle?`. There is no `weak (P?)` for a value that can be `null`: `f<T>(weak T x)` takes no `shared Circle?`, `f<T>(weak T? x)` takes it with `T = Circle`. If `T` stands for `shared P`, a parameter `T` also takes an object owned by the caller; the object is moved and becomes shared (R-4.52, V-9), and one that is only borrowed is an error there (R-5.3; F-61, F-66, made precise on 1.1.2027). If the class of an argument imports the mixin of the parameter with several type arguments, the argument determines a type parameter only where all of them yield the same type; the order of the imports does not matter. A lambda passed as an argument always contributes its parameter types and, where a type parameter of the method occurs in the return type of the function parameter, its return type (R-10.3). If the parameter itself has type `T`, `T` is the whole function type of the lambda (R-10.4; added on 24.12.2026); `void` is never derived as a type argument (R-4.42).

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

The test programs are in `conformance/ch07_classes/`. `cres-grammar/tools/run_tests.py` checks the syntax, `crescc test` and, as a cross-check, `cresc test` check the semantics.

| Rules | Accepted | Rejected |
|---|---|---|
| R-7.1 Structure | – | `n96_duplicate_parameter.cres`, `n97_duplicate_constructor_parameter.cres`, `n102_field_named_like_mixin_method.cres`, `n103_import_brings_name_of_inherited_field.cres` |
| R-7.2 Visibility | `a01_classes.cres` | `n01_private_access_from_outside.cres`, `n02_default_visibility_is_private.cres` |
| R-7.3 Static constants | `a09_static_const_without_shared_part.cres`; runtime `l42_static_const_unevaluated_branches.cres`, `l43_static_const_conversions.cres`, `l54_static_const_forms.cres`, `l60_static_const_tuple_comparisons.cres` | `n57_static_const_calls.cres`, `n162_static_const_interpolation.cres`, `n163_static_const_variant_with_data.cres`, `n121_static_const_shared.cres` to `n123_static_const_vector_of_shared.cres`, `n130_static_const_overflow.cres` to `n140_static_const_cycle_in_branch.cres`, `n165_static_const_from_long_literal.cres`, `n174_static_const_array_of_shared.cres`, `n176_static_const_equal_zeros_in_tuple.cres` to `n180_static_const_shared_enum.cres` |
| R-7.3, R-7.5 – R-7.8 Constructors | `a01_classes.cres`, `a08_base_constructor_after_fields.cres`, `a10_base_arguments_free_after_base_constructor.cres` | `n03_no_default_constructor.cres`, `n04_missing_base_call.cres`, `n05_uninitialized_field.cres`, `n69_constructor_returns_early.cres` to `n84_field_lent_to_base_constructor.cres`, `n88_private_base_constructor.cres`, `n89_private_base_constructor_without_call.cres`, `n172_field_lent_during_implicit_base_constructor.cres`, `n173_first_field_read_without_parameters.cres`; runtime `l25_constructor_sets_fields_on_every_path.cres`, `l27_base_constructor_after_own_fields.cres`, `l28_base_constructor_calls_down.cres`, `l62_constructors_that_only_store.cres` |
| R-7.6 temporaries in field initializers (24.12.2026) | runtime `l55_temporaries_of_field_initializers.cres` | – |
| R-7.10, R-7.11 `copy` | `a03_copy.cres` | `n06_missing_copy_in_subclass.cres`, `n90_copy_reads_inherited_field.cres`, `n124_copy_parameter_other_class.cres` to `n129_copy_parameter_other_type_argument.cres`, `n141_copy_vector_of_class_without_copy.cres` to `n152_copy_slice.cres`, `n175_copy_of_enum_with_uncopyable_inner_enum.cres`; runtime `l29_copy_order.cres`, `l44_copy_parts_with_copy.cres` to `l48_copy_failure_releases_parts.cres`, `l52_initializers_before_copy_body.cres` |
| R-7.12 Cycles of mixins | – | `n100_mixin_import_cycle.cres`, `n101_mixin_imports_itself_wider.cres` |
| R-7.13 – R-7.15 Overriding | `a02_inheritance.cres`; runtime `l30_call_reaches_fulfilling_method.cres`, `l34_generic_method_fulfils_and_overrides.cres` | `n07_missing_override.cres`, `n08_non_virtual.cres`, `n09_different_mode.cres`, `n10_narrower_visibility.cres`, `n11_instantiate_abstract_class.cres`, `n85_base_call_without_body.cres` to `n87_abstract_class_creates_itself.cres`, `n91_mixin_call_before_fields.cres`, `n111_override_with_stricter_constraint.cres`, `n155_override_with_shared_parameter.cres` |
| R-7.16, R-7.17 Overloading | `a05_overloading.cres` | `n12_return_type_only.cres`, `n13_ownership_only.cres`, `n14_ambiguous.cres`, `n31_literal_branch_does_not_fit.cres`, `n93_static_method_beside_abstract_method.cres` to `n95_static_method_beside_requirement.cres`, `n104_mixin_declares_method_twice.cres`, `n105_mixin_requirement_beside_body.cres`, `n113_overload_empty_literal_ambiguous.cres` to `n118_overload_no_marker_fits.cres`, `n160_overload_by_shared_form.cres`, `n161_overload_by_nullable_shared_form.cres`; runtime `l13_argument_typed_by_parameter.cres`, `l14_literal_branches_overload.cres`, `l19_unmet_bound_drops_candidate.cres`, `l35_overload_with_literals.cres` to `l37_overload_by_markers.cres`, `l40_overload_type_parameter_exact.cres`, `l51_overload_exact_type.cres`; R-4.44: `n60_inference_fixed_types_differ.cres`, `n61_inference_fixed_types_differ_reversed.cres` |
| R-7.17, R-7.27 error in an argument instead of “no matching method” (24.12.2026) | – | `n168_unknown_name_in_overloaded_call.cres`, `n169_unknown_method_in_overloaded_argument.cres`, `n170_unknown_name_in_inferred_call.cres` |
| R-7.3 `++` and `--` in the value of a constant (30.12.2026) | – | `n181_static_const_initializer_increments.cres`, `n182_static_const_initializer_decrements_after.cres` |
| R-7.17, R-4.22 number literal at a mixin parameter (30.12.2026) | runtime `l63_number_for_mixin_parameter.cres`, `l64_number_for_mixin_parameter_of_base.cres` | `n183_number_for_two_mixin_parameters.cres`, `n184_number_for_mixin_of_other_type.cres` |
| R-7.17 two constructors on one line (24.12.2026) | runtime `l49_constructors_on_one_line.cres` | – |
| R-7.17 literal that fits no parameter type (24.12.2026) | – | `n164_no_overload_for_long_literal.cres` |
| R-7.17 methods made equal by type arguments (24.12.2026) | runtime `l41_overloads_made_equal.cres` | `n120_overloads_made_equal.cres` |
| R-7.17, R-7.28, R-4.44 resolution against the reference model (1.1.2027) | runtime `l68_overload_ranks_and_ties.cres`, `l69_overload_weak_and_choices.cres`, `l70_type_argument_from_two_imports.cres`, `l71_overload_argument_without_type.cres`, `l72_overload_null_and_wide_literal.cres`, `l73_overload_shapes_of_arguments.cres` | `n198_overload_marker_missing.cres`, `n199_overload_bound_before_lambda.cres`, `n200_overload_weak_value_for_objects.cres`, `n201_overload_choice_with_own_branch_for_weak.cres`, `n202_class_for_parameter_of_other_class.cres`, `n203_number_for_mixin_of_wider_type.cres`, `n204_void_is_no_type_argument.cres`, `n205_wrong_number_of_arguments.cres`, `n209_no_overload_with_this_number_of_arguments.cres`, `n210_error_in_argument_before_wrong_number.cres`, `n211_nested_empty_array_names_no_type.cres`, `n212_slice_variable_as_type_argument.cres`, `n214_wrong_lambda_at_same_function_type.cres`, `n215_unknown_name_in_lambda_for_void.cres`, `n216_lambda_parameter_of_another_type.cres`, `n217_lambda_parameter_with_mut.cres`, `n218_unknown_parameter_type_beside_base_class.cres` |
| R-7.17, R-7.24, R-7.28, R-7.30 decisions on resolution and inference (§24ad, 1.1.2027) | runtime `l74_variants_without_valid_type_argument.cres`, `l75_overload_nullable_values.cres`, `l76_shared_arguments_name_types.cres`, `l77_type_parameter_at_its_constraints.cres`, `l78_null_left_of_coalesce_is_no_end.cres`, `l79_choice_with_null_does_not_fit_mixin.cres`, `l80_ranks_of_ends_and_elements.cres` | `n226_each_variant_better_once.cres`, `n227_equal_types_after_inference.cres`, `n228_vectors_are_not_compared_by_elements.cres`, `n229_rank_of_literal_from_elements_only.cres`, `n230_nullable_shared_for_weak_type_parameter.cres`, `n231_borrowed_object_for_shared_type_argument.cres`, `n232_shared_object_beside_base_class.cres`, `n233_type_parameter_at_mixin_beside_its_constraint.cres`, `n234_only_fitting_variant_with_unmet_where.cres`, `n237_where_clause_with_unknown_type_argument.cres` |
| R-7.15 `base.m()` with a mixin that has a body (1.1.2027) | runtime `l82_base_call_reaches_body_from_second_mixin.cres` | – |
| R-7.20 a method that is not public beside a requirement in an abstract class (§24ag, 1.1.2027) | runtime `l83_public_method_beside_open_requirement.cres` | `n239_private_abstract_method_beside_requirement.cres`, `n240_inherited_protected_method_beside_requirement.cres`, `n241_inherited_abstract_method_beside_requirement.cres`, `n242_protected_method_beside_requirement_of_generic_mixin.cres`, `n243_protected_generic_method_beside_requirement.cres`, `n244_abstract_method_beside_requirement_met_by_mixin.cres` |
| R-7.13, R-7.17 static methods hide inherited ones with an equal parameter list; resolution by the signatures alone (§24ae, 1.1.2027) | runtime `l81_static_method_hides_inherited_one.cres`; Chapter 8: `a12_discard_result_of_hiding_static_method.cres` | `n238_hidden_static_method_does_not_stand_in.cres`; Chapter 8: `n449_discard_inherited_static_nodiscard.cres`; Chapter 16: `n118_channel_duty_does_not_drop_a_variant.cres` |
| R-7.16, R-7.13, R-7.21 equal parameter lists despite other type parameters (§24ad, 1.1.2027) | `a12_overloads_by_use_of_type_parameters.cres`, `a13_overloads_by_type_parameter_of_class.cres` | `n219_type_parameters_in_another_order.cres`, `n220_more_type_parameters.cres`, `n221_override_with_type_parameters_in_another_order.cres`, `n222_more_type_parameters_than_inherited.cres`, `n223_mixin_method_with_type_parameters_in_another_order.cres`, `n224_two_mixins_with_type_parameters_in_another_order.cres`, `n225_mixin_beside_inherited_method_with_more_type_parameters.cres`, `n235_static_and_instance_method_with_one_name.cres`, `n236_override_with_unused_type_parameter.cres` |
| R-7.4, R-7.25, R-7.27 the chosen variant and its receiver (1.1.2027) | – | `n206_instance_method_in_static_method.cres`, `n207_static_method_through_object.cres`, `n208_where_new_unsatisfied_at_call.cres`, `n213_unknown_type_in_where.cres` |
| R-7.18 – R-7.22 Mixins | `a04_mixins.cres`; runtime `l31_mixin_with_different_type_arguments.cres`, `l32_mixin_imported_again.cres`, `l50_override_on_requirement.cres`, `l53_own_parameter_with_shared_type.cres` | `n15_mixin_conflict.cres`, `n16_missing_requirement.cres`, `n17_static_mixin_member.cres`, `n58_generic_mixin_two_type_arguments.cres`, `n59_generic_mixin_two_type_arguments_reversed.cres`, `n106_mixin_against_inherited_method.cres` to `n110_override_fits_base_but_not_mixin.cres`, `n112_requirement_with_other_constraint.cres`, `n153_requirement_met_by_private_method.cres`, `n154_requirement_met_by_inherited_protected_method.cres`, `n156_requirement_with_shared_parameter.cres` to `n159_mixin_method_made_private.cres` |
| R-7.23 – R-7.28 Generics | `a06_generics.cres`; runtime `l26_class_type_arguments_static.cres`, `l33_many_type_arguments.cres`, `l38_type_arguments_keep_shared.cres`, `l39_type_argument_from_lambda.cres`, `l61_type_argument_lent_and_taken_shared.cres` | `n18_new_without_constraint.cres`, `n19_unsatisfied_constraint.cres`, `n20_method_without_constraint.cres`, `n92_type_argument_from_two_imports.cres`, `n98_duplicate_type_parameter.cres`, `n99_duplicate_method_type_parameter.cres`, `n119_type_argument_shared_and_own.cres`, `n197_constant_with_function_of_type_parameter.cres` |
| R-7.25, R-7.26 constraints in the head of a class, in an import, at fields and in signatures, also with a type parameter as the type argument (30.12.2026) | `a11_bounds_in_heads.cres` | `n185_constraint_in_class_head.cres` to `n193_constraint_beside_where_method_new.cres` |
| R-7.26 constraint with another type argument (30.12.2026) | – | `n196_constraint_with_another_argument.cres` |
| R-11.8 unknown type in a constraint (30.12.2026) | – | `n194_unknown_constraint.cres`, `n195_unknown_type_in_constraint.cres` |
| R-7.26 `shared X` and `weak X` as type arguments (24.12.2026) | runtime `l56_comparison_of_elements_locks_objects.cres` | `n166_shared_argument_own_mixin.cres`, `n167_weak_type_parameter_under_constraint.cres` |
| R-7.29 Copyable | runtime `l15_copyable_type_parameter.cres` | `n32_copyable_owned_class.cres`, `n33_copyable_enum_with_data.cres`, `n34_copyable_vector.cres`, `n35_copyable_func.cres`, `n36_copyable_open_parameter.cres`, `n41_copyable_as_type.cres`, `n42_import_copyable_in_class.cres`, `n43_import_copyable_in_mixin.cres`, `n45_copy_of_parameter_without_copyable.cres` |
| R-7.30 where | runtime `l16_where_clause.cres` | `n37_where_unsatisfied_at_call.cres`, `n38_where_on_virtual_method.cres`, `n39_where_on_override.cres`, `n40_where_unknown_parameter.cres`, `n44_where_method_from_method_without_where.cres` |
