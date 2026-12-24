# Cres Ownership Core Calculus (Chapter 5)

[Deutsch](Cres%20Ownership%20Core%20Calculus.de.md)

This document fills Chapter 5 of the Cres Specification Outlines, describing ownership and borrowing as a small core language **FCres** with type rules, evaluation rules and a security set modeled on Featherweight Java.

The surface language is mapped on FCres in Section 7; the rules there are normative for the compiler; FCres itself is a tool for specification and proof, not a language that someone writes.

Section 2 contains provisions that have become necessary in the elaboration beyond the previous Design Decisions, which were decided on 18.11.2026 (see “Cres Design Decisions”, Section 17).

## 1. Idea in three sentences

1. **Ownership tree.** Each object has exactly one owner: a local variable, a field of another object or – at `shared` – a reference counter.
2. **Lexical Borrows.** Borrows are never in fields. A method can return a borrow, but only one that starts from `this` (V-4); at the call point it counts as a loan on the receiver. Each borrow therefore lives exactly as long as a call, a statement or a block, so the compiler manages a simple set of active “loans” instead of lifetimes and prohibits any access that could change the way it is owned.
3. **Dynamic lock for `shared`.** A `shared` object can show several variables that the compiler cannot distinguish, so the exclusivity rule applies to it at runtime: the object has a locked state, a conflict is a program error (`BorrowError`, R-9.2). Programs without `shared` do not have a runtime test (sentence 5.3).

## 2. New definitions

V-1 to V-11 have been decided; V-3 has been extended by `take` compared with the first proposal. V-12 has been created during implementation in the first implementation and adopted on 21.11.2026; V-13 has been noticed during comparison with the model and adopted on 21.11.2026; V-14 has been created with the interpreter (milestone M4) and adopted on 22.11.2026. V-15 was created in milestone M5 and accepted on 22.11.2026.

| No | Settlement | Justification |
|---|---|---|
| V-1 | `shared` Objects are mutable. Exclusivity is checked for them at runtime (lock state per object); a breach throws `BorrowError` in **both** modes because the check carries the memory security. | Without testing, a vector could grow over a second `shared` alias, over which iteration is currently taking place. alternative: `shared` only by reading; then graphs and observer structures cannot be changed. |
| V-2 | A path never passes *through* a `shared` or `weak` field. `this.next.name()` The compiler translates into a local copy: `shared Node t = this.next; t.name();` | The lock requires a variable that keeps the object alive for the duration of access, corresponding to the rule in Section 4 of the Design Decisions that nullable fields are fetched into a local variable before access. |
| V-3 | There are two built-in functions instead: `replace(mut x.f, neu)` sets the new value and returns the old one; `take(mut x.f)` is only for nullable fields, it sets the field to `null` and returns the old value. Since M54 the same holds for tuple elements: nothing is moved out of `t.i`, `replace(mut t.i, new)` and `take(mut t.i)` work (Chapter 4, R-4.49). In general `replace` and `take` take every place that may be a `mut` argument and whose value may be replaced: a variable, a field, an element, a tuple element, a borrow or a result `ref mut T` of a primitive type or `string`; not the object behind a `mut` parameter, a `ref mut` binding, a loop variable with `mut` or a result `ref mut T` (made precise on 17.12.2026). On a variable they act like an assignment, also on its narrowing (Chapter 6, R-6.11). | A field without value would be a hole in the object. `take(mut x.f)` is synonymous with `replace(mut x.f, null)` and therefore in calculus no construct of its own. |
| V-4 | ~~In version 1 methods do not return Borrows.~~ **Modified on 21.11.2026:** A method may return a Borrow which has been `this` outgoing ()`ref V get(K k)` At the call point, it is considered a loan to the recipient until the end of the statement or, with `ref` bound up to the end of the block ()R-5.23, R-5.24). | Without Borrow return, `map.get(k)`, `list.first()` and iterators via `own` elements would be impossible. Because the Borrow can only start from `this`, a loan is sufficient for the recipient; lifetimes are still not necessary. |
| V-5 | A move must be in only one branch of a `if` after which the variable is considered to be moved; whether it has to be released, a drop flag decides at runtime. | As in Rust; avoids unnecessary error messages. |
| V-6 | `weak` is only produced from: `shared` Access to: `w.lock()`, which `shared T?` Then the zero test from Chapter 6 takes effect. | No new language is needed. |
| V-7 | Sharing order: local variables at the block end in reverse declaration order, first the destructor for an object, then the fields in reverse declaration order, and the fields of the base class last. Temporaries of a statement (results of calls and expressions bound to nothing) at the end of the statement, the last created first; this also holds for the condition of `if`, `while`, `for`, `do` and `?:` and after `base(…)` (M54, decided on 14.12.2026). | Like C++. |
| V-8 | A reading borrow protects everything that can be accessed via `own` edges. Objects reached via a `shared` field remain changeable (with runtime check after V-1). | If you can read a `shared` field, you can get your own `shared` copy anyway; a deeper protection would not be enforceable. `const` remains a pure surface inspection. |
| V-9 | Values of type `shared T` are implicitly copied at assignment and handover (counter + 1); from `own` is moved `shared` only if the target is expressly of type `shared` (variable, field or parameter): `shared Foo s = f;` `f`. Conversely, from `shared` never `own`; for this there is `copy(s)`. Before a tuple with a part that is not copyable, a function type and an enum with data, this creates a shared value (Chapter 4, R-4.53); before a copyable type `shared` changes nothing (R-4.52). | Specifies “shared is never implicitly derived”. |
| V-10 | In the constructor, all fields without a default value must be set before `this` is used other than for setting fields; in a subclass the base constructor must have run as well (R-7.6, since 24.12.2026). | Otherwise, there would be semi-initialized objects. |
| V-11 | An exception that leaves a destructor ends the program. | Like C++; avoids double exceptions when unwinding. |
| V-12 | (adopted on 21.11.2026) Clarification on R-5.15 and R-5.16 for the surface: a branch that does not end normally (Chapter 6, Section 3.3: `return`, `throw`, `break`, `continue`, `fail`), does not contribute to the condition after `if`; likewise `switch`, grinding and `try`. After `if (fehler) { verbrauche(a); return; } a.run();` `a` is available. one `break` brings its state to the end of the loop, one `continue` to the loop head. If a `finally` block lies in between, the state after that block counts (Chapter 9, R-9.17). | FCres has no `return` and no `throw`, so R-5.15 says nothing about it. The rule is the same as for the narrowing (R-6.8) and as in Rust; at runtime there is no move on the continued path, so no drop flag problem. Without them, any move before an early exit would be a mistake. |
| V-13 | (assumed on 21.11.2026) A `own` value at a `weak` target (variable, field, parameter), such as `weak Foo w = new Foo();` or `n.w = a;`, is an error (R-4.41): `weak` arises only from `shared` or `weak` (V-6). You can write `shared Foo s = a; weak Foo w = s;`. FCres `demote share e` The surface of the surface of the lake is the same as that of the surface of the lake. `shared`-variable. | The object would otherwise be released immediately and the `weak`-Reference dead; something like this is almost always an accident. |
| V-14 | (adopted on 22.11.2026) Clarification on V-7 in case of inheritance: first all destructors run, from the class of the object to the top base class; after that all fields are released in reverse declaration order, the fields of the subclass first, those of the base class last. If a constructor throws (R-9.13), the destructors of the finished base part run, after which all fields already set are released in the same way, including those of the subclasses if a base constructor throws (R-7.6). | Thus, the runtime tests `l02_destructors.cres` (Chapter 7) and `l03_constructor_throws.cres` (Chapter 9) require it; the other reading (Destructor and fields per class alternately) contradicts the second. |
| V-15 | (assumed on 22.11.2026) A `own` object of a class without a destructor can be decomposed into its fields: `(K k, V v) = e;` (R-5.25). The object is moved and released without a destructor; its fields pass to the new variables. V-3 remains: From a field is never moved individually, so for example `V? Map.remove(K key)` can be written in Cres. Made precise on 18.12.2026 (F-14): if the variable holds an object of a subclass, it is released down to the static class as by `drop` (destructors of the subclasses, then their fields in reverse); only the fields of the static class pass to the variables. | Moves from individual fields (such as Rust) would have required half-shifted objects, drop flags per field, and extended invariants; the disassembly only needs a new statement, `Γ` and the invariants remain unchanged. A destructor would see an object without fields, so the rule applies only to classes without destructor. |

## 3. The core language FCres

### 3.1 Syntax

```
Programm     P ::= K₁ … Kₙ
Klasse       K ::= class C : D { F₁ … Fₙ  M₁ … Mₖ  destructor() { s̄ } }
Feld         F ::= S f;
Methode      M ::= S m(T₁ x₁, …, Tₙ xₙ) μ { s̄ return e; }
               |  brw(κ, C') m(T₁ x₁, …, Tₙ xₙ) μ { s̄ return &κ q; }    liefert einen Borrow (R-5.23)
Modus        μ ::= ro | mut

Speichertyp  S ::= int | own C | shared C | weak C
Parametertyp T ::= S | ref C | mut C
Borrow-Art   κ ::= ro | mut

Ort          p ::= x | p.f
Ausdruck     e ::= n                     Zahl (steht für alle primitiven Werte und string)
               |  copy p                 Wert kopieren (nur int, shared, weak)
               |  move x                 Besitz übergeben
               |  new C(e₁, …, eₙ)       Objekt erzeugen, ein Wert pro Feld
               |  share e                own C  →  shared C
               |  demote e               shared C  →  weak C
               |  replace(p.f, e)        Feld neu setzen, alter Wert ist das Ergebnis
               |  p.m(b₁, …, bₙ)         Methodenaufruf
Argument     b ::= e | &κ p
Anweisung    s ::= S x = e;              Deklaration
               |  x = e;  |  p.f = e;    Zuweisung, alter Wert wird freigegeben
               |  e;                     Ergebnis wird freigegeben
               |  if (p) { s̄ } else { s̄ }
               |  while (p) { s̄ }
               |  borrow x = &κ p { s̄ }              Borrow mit Block
               |  upgrade x = p { s̄ } else { s̄ }     weak → shared, falls lebendig
               |  borrow x = p.m(b̄) { s̄ }            Borrow-Rückgabe binden (R-5.24)
               |  (S₁ x₁, …, Sₙ xₙ) = move y;          own-Objekt zerlegen (R-5.25)
```

Corresponding to the surface: `ref C` is a parameter `Foo`, `mut C` a parameter `mut Foo`, `own C` a local variable `Foo` or a parameter `own Foo`; `μ = mut` is a method with `mut` behind the parameter list. Fields have only memory types; the fact that Borrows are not in fields is therefore already syntactically enforced.

Assumptions: All variable names of a method body are different (otherwise renam). `D` is the base class, `Object` has no fields and methods. `felder(C)` and `methode(m, C)` provide the inherited and own fields or signature as in Featherweight Java. The class table is well-formed (F-15): class names are distinct, every base class is known, inheritance has no cycle, the names in `felder(C)` are distinct (an inherited field is not declared again), the method names of a class are distinct, and every class in a field or parameter type is known. R-5.22 reports violations.

**Access paths of the surface language (M59).** A place `p` of the calculus is a variable with fields. The surface language writes longer places: an **access path** consists of a **root** and **steps** from the root to the place; a parenthesis is not a step (V-14.6). The place of the calculus on which a loan lies is the longest prefix made of a variable, fields, tuple elements and elements (all elements of a container are one place `p[]`); `as` and a range end it. What a step keeps of the write permission of the place below, whether a loan goes through it to the place below, and what the runtime locks at it (V-1, V-2) is given in the two tables. R-4.49, R-5.7, R-5.9, R-5.17, R-5.24, R-8.18 and R-8.19 refer here where they name forms of places.

| Root | Write permission | Loan | Rules |
|---|---|---|---|
| variable, `this`, field of `this` without `this` | by the kind of the variable (own, `const`, borrow with `ro` or `mut`, loop variable) and the mode of the method | on the place of the calculus | R-5.9, R-5.13, R-5.17, R-8.18 |
| static constant (`K::C`, `C` in the body) | none | bound for reading without a loan, also an element with an index | R-8.18, R-5.17/j (F-8) |
| result `ref T` or `ref mut T` of a method | by `κ`: nothing below `ref T`, everything below `ref mut T` except the call itself as a target | on the receiver until the end of the statement, until the end of the block when bound | R-5.24 |
| result of type `shared T` that holds a shared object (R-4.52) | everything as below a `shared` variable, except the call itself as a target | none: a place below it is bound for reading and holds the reference until the end of the block (R-5.24/m, R-5.17/g, F-16), not with `ref mut` | R-5.24, V-2 |
| other temporary (literal, value result) | the fields of an object in it; a path of elements only is no target and no `mut` argument | none: no place to bind | R-8.19/u, R-8.19/v, R-5.24/m |
| choice `b ? x : y`, `x ?? y` | that of both sides | on both sides, wherever a place would be borrowed (4.2): argument, receiver, operand of a comparison, called function value, subject of a `switch`, source of a loop or chain; as the start of a target for reading while the right-hand side runs, and before `[` for reading while the index runs | R-8.4, R-5.9, R-5.10, R-5.17, R-8.24 |

| Step | Form | Write permission | Loan | Lock |
|---|---|---|---|---|
| field | `p.f` | as `p` | on `p.f`, thus on every prefix | if `p` has type `shared T`, the object of `p` |
| tuple element | `p.i` | as `p`; below a `const` variable that does not itself hold a shared value (R-8.18) and below a temporary no target (part of the value) | on `p.$i` | as field |
| element | `p[e]` | as `p`; the index is evaluated before the right-hand side | on `p[]` | as field |
| range | `p[a..b]` | as `p` (loop and `mut` argument, R-8.19) | on the place where the path starts, for reading until the end of the statement, until the end of the block when bound | the `shared` root of the place below (locks for ranges) |
| safe access | `p?.f`, `p?.i` | reading and reading bindings only: no target, no `mut` argument, no `ref mut`, no `replace` or `take` | when bound, on the place where the path starts until the end of the block | as field |
| conversion | `(p as C)` | as `p` | `ref` binds the place below the `as`; a path behind it borrows the place where it starts | none of its own |

A query on this form decides in the checkers (`AccessPath` in `crescc` and `cresc`) and in both runtimes of `crescc` (`PlaceRt`), where before functions of their own walked down the syntax tree for each form.

### 3.2 Auxiliary terms

**environment.** `Γ` assigns each variable a type and a state: `Γ(x) = (τ, z)` with `τ` a memory or parameter type; and `z ∈ {●, ○}` (available, moved) For site checks only `●`.

**Root and prefix.** `wurzel(p)` is the variable at the beginning of `p`. `p ⊑ q` means: `p` is prefix of `q` (`x.a ⊑ x.a.b`).

**spatial locations.** `obj(p) = C` applies if `Γ ⊢ p : τ` and
- `τ ∈ {own C, ref C, mut C}` or
- `τ = shared C` and `p` is a variable (V-2).

Only via object locations can you go further into fields or take a borrow.

**Location typing** `Γ ⊢ p : τ`:

```
(O-Var)   Γ(x) = (τ, ●)                ⟹   Γ ⊢ x : τ
(O-Feld)  obj(p) = C    S f ∈ felder(C)  ⟹   Γ ⊢ p.f : S
```

**Writing right.** `schreibbar(p)` applies if `Γ(wurzel(p))` does not have the type `ref C`.

**Loans.** `L` is a set of couples `(κ, p)`: In this framework there is just one Borrow of kind `κ` on the place `p`.

**overlap.** `p ⋈ q` applies if `wurzel(p) = wurzel(q)` and
- `p ⊑ q` or `q ⊑ p`; or
- the common root is of type `shared C` (a `shared` object is locked as a whole, see 4.3). Before a copyable type `shared` changes nothing (R-4.52): `shared (i64, i64) t` has the places and loans of `(i64, i64) t`.

**Allowed access.** `erlaubt_L(κ, p)` applies if all `(κ', q) ∈ L` applies: `¬(p ⋈ q)` or `κ = κ' = ro`.

Reading is an access of the species `ro`; writing, moving and `&mut` are accesses of the species `mut`.

**Unification of States.** `Γ₁ ⊔ Γ₂` is point by point `● ⊔ ● = ●`, otherwise `○`. `Γ₁ ⊒ Γ₂` means that every variable available in `Γ₂` is also available in `Γ₁`. `Γ|V` Restricts to the variables `V`.

## 4. Static Semantics

Judgments:

- `Γ; L ⊢ e : S ⊣ Γ'` – Expression `e` has type `S`; after that applies `Γ'` (moves are registered).
- `Γ; L ⊢ b : T ⊣ Γ'; L'` – Argument `b` matches parameter type `T`; `L'` additionally contains the loan for the duration of the call.
- `Γ; L ⊢ s̄ ⊣ Γ'` – Order of statement.

Each rule has the number under which it is listed in the specification and test suite.

### 4.1 Expressions

```
R-5.1 (T-Zahl)
    ─────────────────────────
    Γ; L ⊢ n : int ⊣ Γ

R-5.2 (T-Kopie)
    Γ ⊢ p : S    S ∈ {int, shared C, weak C}    erlaubt_L(ro, p)
    ─────────────────────────────────────────────────────────────
    Γ; L ⊢ copy p : S ⊣ Γ

R-5.3 (T-Move)
    Γ(x) = (S, ●)    S ∈ {own C, shared C}    erlaubt_L(mut, x)
    ─────────────────────────────────────────────────────────────
    Γ; L ⊢ move x : S ⊣ Γ[x ↦ (S, ○)]

R-5.4 (T-Neu)
    felder(C) = S₁ f₁ … Sₙ fₙ    Γ₀ = Γ    Γᵢ₋₁; L ⊢ eᵢ : Sᵢ ⊣ Γᵢ  (i = 1…n)
    ──────────────────────────────────────────────────────────────────────────
    Γ; L ⊢ new C(e₁, …, eₙ) : own C ⊣ Γₙ

R-5.5 (T-Share)
    Γ; L ⊢ e : own C ⊣ Γ'
    ──────────────────────────────
    Γ; L ⊢ share e : shared C ⊣ Γ'

R-5.6 (T-Demote)
    Γ; L ⊢ e : shared C ⊣ Γ'
    ──────────────────────────────
    Γ; L ⊢ demote e : weak C ⊣ Γ'

R-5.7 (T-Ersetzen)
    Γ; L ⊢ e : S ⊣ Γ'    Γ' ⊢ p.f : S    schreibbar(p.f)    erlaubt_L(mut, p.f)
    ───────────────────────────────────────────────────────────────────────────
    Γ; L ⊢ replace(p.f, e) : S ⊣ Γ'
```

In case of: R-5.3 Only one variable with a memory type can be moved. `ref C` or `mut C` and `this` have no memory type and are therefore excluded.V-3).

In case of: R-5.7 shall be: `e` first checked and only then the place; `replace(x.f, f(move x))` It is therefore a mistake.

### 4.2 Calls and arguments

```
R-5.8 (T-Arg-Wert)
    Γ; L ⊢ e : S ⊣ Γ'
    ─────────────────────────
    Γ; L ⊢ e : S ⊣ Γ'; L

R-5.9 (T-Arg-Borrow)
    obj(p) = C    erlaubt_L(κ, p)    κ = mut ⟹ schreibbar(p)
    ──────────────────────────────────────────────────────────
    Γ; L ⊢ &κ p : brw(κ, C) ⊣ Γ; L ∪ {(κ, p)}
          mit brw(ro, C) = ref C,  brw(mut, C) = mut C

R-5.10 (T-Aufruf)
    obj(p) = C    methode(m, C) = S m(T₁, …, Tₙ) μ
    erlaubt_L(μ, p)    μ = mut ⟹ schreibbar(p)
    Γ₀ = Γ    L₀ = L ∪ {(μ, p)}
    Γᵢ₋₁; Lᵢ₋₁ ⊢ bᵢ : Tᵢ ⊣ Γᵢ; Lᵢ   (i = 1…n)
    ───────────────────────────────────────────────
    Γ; L ⊢ p.m(b₁, …, bₙ) : S ⊣ Γₙ
```

The recipient and the arguments are checked from left to right; each borrow remains in the loan set until the end of the call, thus excluding:

- `p.m(&mut p.f)` for a `mut` method `m` (recipient and argument overlap),
- `f(&mut a, &a)` and `f(&mut a, &mut a)`,
- `f(move a, &a)` (After the Move) `a` no longer available; and `f(&a, move a)` (Move during a loan).

It is allowed `swap(&mut p.links, &mut p.rechts)` because the places do not overlap.

**What a call borrows (made precise on 23.12.2026).** R-5.9 and R-5.10 hold wherever the surface language calls code of the program:

- Every place from which the value can come is borrowed: for `b ? x : y` and `x ?? y` both sides, for a path behind `(x as C)` the place `x`. `f(b ? a : c, mut a)` is therefore an error like `f(a, mut a)`. This holds for an argument, a receiver, the source of a loop or chain (R-5.17, R-13.110) and the subject of a `switch` with a borrow binding (R-8.24).
- For objects `a == b`, `a != b` and the ordering comparisons call `equals` and `compareTo` (R-4.24, R-13.7): `a` is borrowed like a receiver and `b` like an argument. `it == change()` is an error if `change` may replace the field `it`. The same holds for a tuple that is not copyable and for the two arguments of `same`. A copyable left operand, in contrast, is fixed as soon as it has been evaluated (R-5.26, R-8.2).
- A function value is borrowed like a receiver during its call, already while the arguments are evaluated (R-10.17): `f(eat(f))` is an error if `eat` takes its argument as `own`.
- An ordinary lambda borrows what it captures until the end of the call (R-10.7), thus also during the arguments after it, for every type: `f(() => { n = 9; return n; }, n)` is an error with `i64 n` as well. A copyable value that stands before the lambda has already been copied.
- An argument of a primitive type or `string`, also nullable (`i64?`, `string?`), is a copy and borrows nothing.

### 4.3 Statements

```
R-5.11 (T-Dekl)
    x ∉ dom(Γ)    Γ; L ⊢ e : S ⊣ Γ'
    ─────────────────────────────────────────
    Γ; L ⊢ S x = e; ⊣ Γ', x ↦ (S, ●)

R-5.12 (T-Zuw-Var)
    Γ(x) = (S, z)    Γ; L ⊢ e : S ⊣ Γ'    erlaubt_L(mut, x)
    ─────────────────────────────────────────────────────────
    Γ; L ⊢ x = e; ⊣ Γ'[x ↦ (S, ●)]

R-5.13 (T-Zuw-Feld)
    Γ; L ⊢ replace(p.f, e) : S ⊣ Γ'
    ─────────────────────────────────
    Γ; L ⊢ p.f = e; ⊣ Γ'

R-5.14 (T-Ausdr)
    Γ; L ⊢ e : S ⊣ Γ'
    ─────────────────────
    Γ; L ⊢ e; ⊣ Γ'

R-5.15 (T-If)
    Γ ⊢ p : int    erlaubt_L(ro, p)    Γ; L ⊢ s̄₁ ⊣ Γ₁    Γ; L ⊢ s̄₂ ⊣ Γ₂
    ──────────────────────────────────────────────────────────────────────
    Γ; L ⊢ if (p) { s̄₁ } else { s̄₂ } ⊣ (Γ₁ ⊔ Γ₂)|dom(Γ)

R-5.16 (T-While)
    Γ ⊢ p : int    erlaubt_L(ro, p)    Γ; L ⊢ s̄ ⊣ Γ₁    Γ₁|dom(Γ) ⊒ Γ
    ────────────────────────────────────────────────────────────────────
    Γ; L ⊢ while (p) { s̄ } ⊣ Γ

R-5.17 (T-Borrow)
    obj(p) = C    erlaubt_L(κ, p)    κ = mut ⟹ schreibbar(p)
    Γ, x ↦ (brw(κ, C), ●);  L ∪ {(κ, p)} ⊢ s̄ ⊣ Γ'
    ──────────────────────────────────────────────────────────
    Γ; L ⊢ borrow x = &κ p { s̄ } ⊣ Γ'|dom(Γ)

R-5.18 (T-Upgrade)
    Γ ⊢ p : weak C    erlaubt_L(ro, p)
    Γ, x ↦ (shared C, ●); L ⊢ s̄₁ ⊣ Γ₁    Γ; L ⊢ s̄₂ ⊣ Γ₂
    ──────────────────────────────────────────────────────
    Γ; L ⊢ upgrade x = p { s̄₁ } else { s̄₂ } ⊣ (Γ₁|dom(Γ)) ⊔ Γ₂

R-5.19 (T-Folge)
    Γ; L ⊢ s ⊣ Γ''    Γ''; L ⊢ s̄ ⊣ Γ'
    ─────────────────────────────────────          Γ; L ⊢ ε ⊣ Γ
    Γ; L ⊢ s s̄ ⊣ Γ'
```

Remarks:

- R-5.12 allows assignment to a moved variable; it is then available again. `x = f(move x)` is allowed.
- After R-5.15 a variable is considered moved if it has been moved in at least one branch (V-5).
- R-5.16 requires that at the end of the loop body everything that was previously available be made available again; a move in the loop is only allowed if the variable is reoccupied in the same run.
- In R-5.17 all access to `p` that contradicts the loan is forbidden during the block: in `&mut` every access, in `&ro` every letter and every move – also on prefixes of `p`.
- If the root of `p` is a `shared` variable that holds a shared object (by R-4.52 not before a copyable type), all locations overlap with this root after 3.2. What would be a blocking conflict at runtime is therefore already a compiler error within a method.

### 4.4 Methods and classes

```
R-5.20 (T-Methode)
    Γ₀ = this ↦ (brw(μ, C), ●), x₁ ↦ (T₁, ●), …, xₙ ↦ (Tₙ, ●)
    Γ₀; ∅ ⊢ s̄ ⊣ Γ₁    Γ₁; ∅ ⊢ e : S ⊣ Γ₂
    ──────────────────────────────────────────────────────────
    S m(T₁ x₁, …, Tₙ xₙ) μ { s̄ return e; }  ok in C

R-5.21 (T-Destruktor)
    this ↦ (mut C, ●); ∅ ⊢ s̄ ⊣ Γ'
    ────────────────────────────────
    destructor() { s̄ }  ok in C

R-5.22 (T-Überschreiben)
    methode(m, D) = S m(T̄) μ  ⟹  die Methode m in C hat genau die Signatur S m(T̄) μ
    ────────────────────────────────────────────────────────────────────────────────
    class C : D { … }  ok

R-5.23 (T-Borrow-Methode); `return &mut q` (in source `return mut q;`) stands only in a method with result `brw(mut, C')`, otherwise it is an error (M54, decided on 14.12.2026)
    Γ₀ wie in R-5.20    Γ₀; ∅ ⊢ s̄ ⊣ Γ₁
    wurzel(q) = this    Γ₁ ⊢ obj(q) = C''    C'' <: C'    κ = mut ⟹ μ = mut
    ─────────────────────────────────────────────────────────────────────────
    brw(κ, C') m(T₁ x₁, …, Tₙ xₙ) μ { s̄ return &κ q; }  ok in C

R-5.25 (T-Zerlegen)
    Γ(y) = (own C, ●)    erlaubt_L(mut, y)    keine Klasse in C und ihren Basisklassen hat einen Destruktor
    felder(C) = S'₁ f₁ … S'ₙ fₙ    S'ᵢ <: Sᵢ    x₁ … xₙ ∉ dom(Γ), paarweise verschieden
    ──────────────────────────────────────────────────────────────────────────────────────
    Γ; L ⊢ (S₁ x₁, …, Sₙ xₙ) = move y; ⊣ Γ[y ↦ (own C, ○)], x₁ ↦ (S₁, ●), …, xₙ ↦ (Sₙ, ●)

R-5.24 (T-Borrow-Aufruf)
    p.m(b̄) erfüllt die Voraussetzungen von R-5.10 mit Ergebnis brw(κ, C') ⊣ Γ'
    x ∉ dom(Γ')    Γ', x ↦ (brw(κ, C'), ●);  L ∪ {(μ, p)} ⊢ s̄ ⊣ Γ''
    ───────────────────────────────────────────────────────────────────
    Γ; L ⊢ borrow x = p.m(b̄) { s̄ } ⊣ Γ''|dom(Γ')
```

R-5.10 is considered as a return only for methods with memory type; a Borrow method can only be accessed via R-5.24; the returned Borrow must only originate from `this` (R-5.23); therefore, at the call point, a loan to the recipient `p` is sufficient, using the mode `μ` of the method (where `κ = mut` is `μ = mut`). As long as it exists, `erlaubt_L` prohibits any change to `p` and anything that can be reached via `own` edges of `p`; thus the returned object remains alive (Lemma 5.4). Returning a borrow to a parameter is forbidden: the parameter is not protected at the call point by a loan that applies beyond the call (counterexample `n20_borrow_from_parameter.fr`).

**Where a returned borrow comes from (V-13.6, made precise on 23.12.2026).** In the calculus a place with the root `this` follows `return &κ`. On the surface every expression may stand there whose borrow starts from `this`:

- a place from `this` on, also below a result `ref T` whose receiver starts from `this`: `return items[i];`, `return at(i);`, `return map.get(k);`, `return row.at(i).name;`;
- a variable that holds such a borrow, or a place below it: a `ref` variable, the variable of a loop, a part of its decomposition, the data of a variant in a `case`, and an element of a local slice. In a loop over a chain it is the element, as long as it is a borrow on the source (R-13.111), that is, before the first `map` and not where the chain copies values of a primitive type and `string` (after a collecting stage, R-13.118, and as a part from `zip`);
- a choice `b ? x : y` or `x ?? y`, if both sides start from `this`;
- with a result `ref T?` also `null`, for example for “not found”.

A static method has no `this` and therefore cannot return a borrow, not even `null`.

A borrow does not start from `this` if it points to a parameter, a variable of the method, a temporary value, a copy or a static constant. A range that arises in the expression itself is a temporary value, too (`return items[1..3][0];`), as with `ref` (R-5.17). The way also ends behind a `shared` reference (V-2): the object there has further holders, and the loan on the receiver does not keep it alive. If `box` is a `shared` field, then `return box.item;`, `return box.get();`, an element from a loop over `box.items` and also `return box;` are therefore errors. To pass the object on, return a copy of the reference (`shared Box`). In a generic class an element of type `T` is a part of the class, even if `T` stands for a `shared` reference; the result is then a borrow on the slot of the reference.

`return mut e;` requires of `e` what a `mut` argument requires (R-5.9, R-8.19): a mutable place, which includes a variable from `ref mut` or `for (mut …)`, but no choice, no `null` and nothing that is only borrowed for reading. If the variable holds a place of a primitive type or `string`, the result is this place and not a copy.

The argument is the same as in the calculus: the place to which the result points can be reached from `this` through `own` edges, so the loan on the receiver protects it (Lemma 5.4).

**Write permission of a result (made precise on 15.12.2026).** In the calculus a borrow result has the mode `κ` and is used through a bound variable `borrow r = p.m(b̄) { … }`. On the surface it can also stand unbound as the root of a path (`k.get().bump()`), and then the same mode decides:

- Under a result `ref T` (`κ = ro`) nothing is writable: no `mut` method (R-5.10), no field and no element as a target (R-5.13), no `mut` argument (R-5.9), no `replace` or `take` (R-5.7), no `ref mut` and no `for (mut …)` (R-5.17). This also holds through fields, elements, `?.`, `(…)`, `as` and for each branch of `b ? x : y` and `x ?? y`. A `shared` reference on the path starts a place of its own, as for variables (V-2): a copy of the reference (`shared Leaf x = s.peek().leaf;`) is writable (V-8). Directly through the result, however, the object behind a `shared` field stays read-only too (`s.peek().leaf.bump();` is an error), and likewise through a `ref` variable (`r.leaf.bump();`; decided on 17.12.2026).
- Under a result `ref mut T` (`κ = mut`) and under a result of type `shared T` everything is writable that would be writable under a variable of that kind; only the call itself is no assignment target (R-8.19). A tuple element under it is one, like a field (`m.at(1).0 = 5;`; decided on 17.12.2026).
- `ref` binds a result `ref T` or `ref mut T`, `ref mut` only a result `ref mut T` (made precise on 17.12.2026), each also every place below it made of fields, elements and tuple elements (`ref mut i64 a = mut m.at(1).0;`, `ref mut i64 b = mut m.at(1).id;`, `ref i64 c = k.items()[0];`), also behind a further such result (`r.top().get().ns[1]`). This is the same as binding the result and then the place below it (table in Section 7); a `?.` on the path makes it no place for `ref mut`, as with variables; `ref` binds it for reading, and the variable is then a borrow or `null` (Chapter 8, R-8.16). The loan applies to the receiver `p` up to the end of the block; if `p` is a `shared` object, its lock is held for as long (V-1), from the binding on and not already for the call. If the borrow starts from a temporary value (`ref B x = k.other().get();`), binding it is an error: the temporary value is released at the end of the statement (V-7). The same holds for a place below a temporary value (`ref i64 w = Box::make().ns[0];`), unless a value of type `shared T` lies on the path, such as a result of type `shared T` (`ref i64 w = s.both().id;`) or a `shared` field: then `ref` binds for reading, with and without `?.` or `as` (F-16, decided on 20.12.2026), and the runtime holds the last `shared` reference until the end of the block and locks the object behind it as below a `shared` variable (R-5.17/g). `ref mut` does not bind there (`ref mut i64 w = mut s.both().id;`): the result is a value, not a borrow, and is bound to a variable first for that (`shared Box b = s.both();`). If there is a `shared` reference on the path below the result, the binding also locks the object behind it until the end of the block and keeps it alive, as below a variable (section “Locks for paths through `shared` references”).
- A range as a `mut` argument (`f(mut v[0..2])`) borrows `v` mutably while the call runs, and it needs a writable `v` (R-5.9, R-8.19).
- The arguments of a lambda that is called directly (`((mut T a) => …)(mut x)`) follow the same rules as those of a method (R-10.17).

**Local slices (made precise on 15.12.2026).** A local variable of type `Slice<T>` or `Slice<T>?` is the reading borrow `borrow s = &ro v` (Section 7), also with `var`, with `const`, as a range of another slice and as a parameter `own Slice<T>`. It follows:

- Nothing is writable through it, as through a `ref` variable: no element and no field below it as a target (R-5.13), no `mut` method (R-5.10), no `mut` argument, not even the slice itself or a range of it (R-5.9), no `replace` or `take` (R-5.7), no `ref mut` and no `for (mut …)` (R-5.17). As with a reading parameter this also holds for `shared` elements; a copy of the reference (`shared T x = s[i];`) or the loop variable is a place of its own.
- It is set only in its declaration. A later assignment is an error, also the first one after `Slice<T> s;` (R-8.19, R-5.17): the borrow belongs to the block of the declaration, and a new source would not be borrowed.
- Writing goes through the source itself once the block of the slice has ended, directly through a range (`v[0..2][0] = e;`) or through a parameter `mut Slice<T>` (`f(mut v[0..2])`). There is no writable local slice.
- A nullable local slice also borrows its source until the end of the block (R-5.17). Other values hold no slice: no tuple, no vector, no field, no type argument and no return value (Chapter 4, R-4.51).
- The source of a bound range (`Slice<T> s = e[a..b];`) lives until the end of the block, like that of a `ref` variable: it starts at a variable, at `this`, at a static constant or at a result `ref T` that can be bound (R-5.24). A range of a temporary value (`make()[0..1]`, `new Row().cells[0..1]`) is an error (R-5.17); as an argument or as the source of a loop it stays allowed, because there the temporary value lives long enough. A whole vector that is converted for `s` (`Slice<T> s = make();`) belongs to `s` and lives as long as `s`.
- For `(b ? v : w)[a..b]` and `(v ?? w)[a..b]` both possible sources are borrowed, also for the duration of a call.
- An `own` lambda does not capture a local slice (Chapter 10, R-10.9).

**Locks for ranges (made precise on 15.12.2026).** A range over a place with a `shared` root (`k.bs[a..b]` with `shared K k`) locks the object like the place without the range (V-1, 5.2 `sperre`), with the same `BorrowError` message:

- A local slice locks for reading until the end of its block, an argument for the duration of the call (method, constructor, `base(…)`, function value), the source of a loop or chain until it ends, and the receiver of a method for its call. `f(mut k.bs[a..b])` and `for (mut T x : mut k.bs[a..b])` lock for writing. The lock also ends on `break`, `continue`, `return` and an exception.
- The root is that of the path below the range, also for a range of a range. Behind a result `ref T` it is that of the receiver (R-5.24). For `(b ? v : w)[a..b]`, `b ? v[a..b] : w[a..b]` and `(v ?? w)[a..b]` both possible sources are locked, just as both are borrowed statically.
- The lock begins as soon as the value is known, for an argument, a receiver, the source of a loop and a binding alike, with and without a range (changed on 23.12.2026). Arguments are evaluated from left to right (R-8.2), and each locks on its own: `f(k.next(), k.bs)` and `f(mut k.bs[0..k.count()])` run, `f(k.bs, k.next())` throws `BorrowError` if `next` changes the object.
- What stands in the index and in the bounds of a place checks the locks like any other expression, also in an argument and in the source of a loop: whoever writes there (`++`, `replace`, `take`, a `mut` argument, a `mut` method) requires a free object; whoever reads there requires one that nobody has locked for writing. If the index calls something, the object of the place itself is locked for reading meanwhile (below).
- A built-in method that changes a vector (`push`, `insert`, `pop`, `remove`, `clear`, `sort`, `sortBy`, `append`, `addAll`, `reserve`, `swap`) also requires, after evaluating its arguments, a free object at the `shared` root of its receiver.
- A range without a `shared` root locks and checks nothing; the compiler decides this.

**Locks for paths through `shared` references (decided on 16.12.2026).** A path may go through `shared` fields, elements and results (`h.k.bs`, `ks[0].bs`, `make().bs`, `w.lock()?.bs`). By V-2 the compiler then holds the last `shared` reference on the path in a variable of its own, and this variable is the root of the loan:

- The object in which the borrowed place lies is locked, with the same mode and for the same time as a place with a `shared` variable as its root: a `ref` variable and a local slice until the end of the block, an argument and a receiver for the call, the source of a loop until it ends. It stays alive for as long, even if its field or element gets another reference. A `shared` variable at the start of the path is locked as before; if both are the same object, it is locked once.
- A field of `this` of `shared` type counts as such a reference, as does a choice between `shared` references: `(b ? k : j).bs` locks only the chosen object. With `b ? h.k.bs : g.k.bs` and `x ?? y` the object on the path of the branch that was evaluated is locked; `shared` variables are locked as the roots of both branches.
- Whoever writes to a place behind such a reference (assignment, also as a target `(a, b)`, `++`, `replace`, `take`, a built-in method that changes a vector) requires a free object. Reading a value through a path without borrowing anything (`i64 n = h.k.n;`) does not check the lock, unlike reading through a `shared` variable.
- The locks also hold for whole vectors, without a range: for a result `ref T` (`f(k.get())`), for `b ? x : y` and `x ?? y`, for arguments of a constructor and of a function value, and for the source of a loop.
- If an index or a bound calls something, the object of the place before `[` is locked for reading while it is evaluated; `k.bs[k.clear1()]` throws `BorrowError`. If the object belongs to an ordinary variable, or if the container lies behind a further reference that the index exchanges, it is determined again after the index; a choice at the start of the path is borrowed for that time instead (Chapter 8, R-8.4). Locked is then the object from which the value comes, even if the index has set the variable at the start of the path to another one.
- A vector as the receiver of a built-in method is locked for reading while an argument calls something or the method calls a lambda or a comparison of the elements (`partitionPoint`, `contains`, `indexOf`, `lastIndexOf`). `sort` and `sortBy` lock it for writing during the comparisons. If the method calls code of the program, its argument is locked until it ends as well (`w.contains(h.p)`, `v.sortBy(h.f)`). Built-in methods that do neither lock nothing.
- The same holds for everything that borrows like a call by 4.2 (made precise on 23.12.2026): for the left operand of a comparison of objects while the right one is evaluated, and for both while `equals` or `compareTo` runs; for the first argument of `same` while the second is evaluated; for the source of `copy(h.p)` while a copy constructor runs; and for a function value (`h.f(x)`) until its call ends. A running lambda that replaces or removes itself through another reference therefore throws `BorrowError`.
- Every root locks on its own: if an argument or the source of a loop contains a further path with a root of its own, for example in the index of `f(h.vs[k.ix[g(k)..2][0]])`, the object of that path is locked too while its index or its bounds are evaluated.
- In `for (T x : xs)` over elements of type `shared T` the variable `x` borrows the element, like `ref T x = xs[i];`: its object is locked for the pass, for writing with `for (mut T x : mut xs)`. `for (shared T x : xs)` holds a reference of its own and, like any `shared` variable, locks only while something is borrowed from `x`.
- The static type decides whether a reference is `shared`. Behind a type parameter (`T` with `shared K` as the type argument) nothing is locked.

**Locks for `mut` arguments with a primitive type (decided on 16.12.2026).** A `mut` argument with a primitive type or `string` borrows its place like any other `mut` argument. If the place lies in a `shared` object, the object is locked for writing for the duration of the call, whether a method, a constructor, `base(…)` or a function value is called:

- `f(mut k.ns[0], j)` throws `BorrowError` as soon as `f` reads or changes the object through `j`, and so does `f(mut k.ns[0], mut j.ns[1])` if `j` and `k` are the same object. The place thus still exists when the final value is written back.
- `inc(mut k.count)` and every other call that does not touch the object stays allowed. After the call the object is free, also after an exception.

**Targets of assignments (decided on 16.12.2026).** The target of an assignment does not lock its object while the right-hand side runs. So that nothing is written into a released container anyway, the runtime determines the place again after a call on the right (Chapter 8, R-8.4). Only then must the object be free. If the target starts at a result `ref mut T` or at a choice `b ? x : y` or `x ?? y`, the object there is locked for reading until then. The objects on the path of the target stay alive until the end of the statement: if the right side replaces a `shared` reference on the path (`k.inner.ns[0] = swap(k);`), the value goes into the new object, and the old one is released only at the end of the statement (implemented on 17.12.2026).

**Shared values and owning targets (made precise on 16.12.2026).** By V-9 `shared` never becomes `own`. This holds for every expression of type `shared T` or `shared T?`, not only for a variable (R-5.3):

- for a call result (also `m.get(k)`, `w.lock()`, `pop()`, `take`, the result of a function value and of a chain), a field, an element, an element of a tuple and the result of `as` on a `shared` value;
- in every position that owns the value: a declaration with `K`, `own K` or `K?`, an assignment, a field, an element, a vector or tuple literal, the data of an enum variant, a parameter `own K`, `replace`, `return` and the result of a lambda.

Still allowed are a target of type `shared K` or `weak K`, `var` (the variable is then `shared K`), `copy(e)` and lending to a parameter `K` or `mut K` for the duration of the call. A variable of type `K` that in truth holds a `shared` reference would not be the sole owner (I-1), and because the static type decides whether an object is locked, a borrow from it would lock nothing.

In `c ? a : b` and `a ?? b` each side counts on its own: `K x = c ? new K() : make();` is an error at the shared branch, and `h.o` in `shared K x = c ? h.o : k;` is not moved out of its field (V-3). The type of the whole is shared as soon as one side is (R-8.9).

**Downcasts and owning targets (made precise on 16.12.2026).** `e as C` borrows the object unless `e` is `shared`; `as` never passes ownership (Chapter 4, R-4.23). In each of the positions above that owns its value such an expression is an error, also with a target of type `shared C?`. Otherwise the object would have two owners (I-1), and one could release or change it while the other still reads it.

Subtypes: From `C <: D` follows `own C <: own D`, `shared C <: shared D`, `weak C <: weak D`, `ref C <: ref D` and `mut C <: mut D`. The last one is certain because you can only put fields over a `mut`-Borrow, but never replace the whole object.

## 5. Dynamic Semantics

### 5.1 Duration state

```
Wert       v ::= n | own ℓ | sh ℓ | wk ℓ | ref ℓ | ⊥
Heap       H : ℓ ↦ ⟨C, F, k⟩  oder  †
                F : Feldname ↦ Wert
                k = –                bei Objekten mit eindeutigem Besitzer
                k = ⟨rc, β⟩          bei shared-Objekten; rc ∈ ℕ, β ∈ {frei, lesend(n), schreibend}
Rahmen     E : Variable ↦ Wert
```

`†` marks a shared object. Addresses are not reused in the model; a true implementation holds a control block for this as long as `weak` references exist. `⊥` is the value of a shifted variable and also serves as a drop flag.

A **error state** is reached when an evaluation accesses an address `ℓ` with `H(ℓ) = †`, releases such an address or reads a location with value `⊥`. The calculation has no rule for this; the evaluation remains stuck.

`⚡` is the result of a blocking conflict (exception `BorrowError`). In FCres there is no `catch`; `⚡` breaks off the evaluation and is a safe result.

### 5.2 Locations

`ziel(p)` provides the address of the object at a location:

- `ziel(x) = ℓ` If `E(x) ∈ {own ℓ, sh ℓ, ref ℓ}` and `H(ℓ) ≠ †`.
- `ziel(p.f) = ℓ'` If `H(ziel(p)).F(f) = own ℓ'` and `H(ℓ') ≠ †`.

`wert(x) = E(x)`, `wert(p.f) = H(ziel(p)).F(f)`.

**Examination of shared roots.** When `E(wurzel(p)) = sh ℓ₀`, each access of the species `κ` checks `p` the restricted state `β` of `ℓ₀`: `ro` required `β ≠ schreibend`, `mut` required `β = frei`; otherwise the result is `⚡`.

**Locking.** `sperre(p, κ)` If `E(wurzel(p)) = sh ℓ₀`, after the test `β`, set from `frei` or `lesend(n)` to `lesend(n+1)` (at `ro`) or from `frei` to `schreibend` (at `mut`), respectively. `freigabe(p, κ)` Reverse this. With other roots, both do nothing.

### 5.3 Release

`drop(v)`:

| Value | Effects |
|---|---|
| `n`, `ref ℓ`, `wk ℓ`, `⊥` | Nothing |
| `own ℓ` | Destructor of `ℓ` with `this = ref ℓ` execute, then `drop` to all fields in reverse order, then `H(ℓ) := †` |
| `sh ℓ` | `rc` Decrease by 1; is `rc = 0`: as in `own ℓ` |

As long as the destructor of a `shared` object is running, `rc = 0`; `upgrade` fails.

### 5.4 Evaluation

Big step judgments `H, E ⊢ e ⇓ v ⊣ H', E'` and `H, E ⊢ s̄ ⇓ H', E'`; each rule can instead deliver `⚡`, which is passed on unchanged.

| Rules | Constructure | Evaluation |
|---|---|---|
| E number | `n` | Result `n` |
| E-copy | `copy p` | for `p = q.f` check read access to `p` (`copy x` reads only the variable, not the object, and checks nothing); `v = wert(p)`; for `v = sh ℓ`, `rc` is incremented by 1 |
| E-move | `move x` | `v = E(x)`; `E(x) := ⊥` |
| E-New | `new C(ē)` | arguments from left to right to `v̄`; new address `ℓ`; `H(ℓ) := ⟨C, f̄ ↦ v̄, –⟩`; result `own ℓ` |
| E-share | `share e` | `e ⇓ own ℓ`; `k(ℓ) := ⟨1, frei⟩`; Result `sh ℓ` |
| E-Demote | `demote e` | `e ⇓ sh ℓ`; result `wk ℓ`; thereafter `drop(sh ℓ)` |
| E-replacements | `replace(p.f, e)` | `e ⇓ v`; check write access to `p.f`; `v_alt = wert(p.f)`; set field to `v`; result `v_alt` |
| E-call | `p.m(b̄)` | `sperre(p, μ)`; `ℓ = ziel(p)`; arguments from left to right: expressions to values, `&κ q` to `ref ziel(q)` according to `sperre(q, κ)`; method to choose the class of `H(ℓ)`; new frame `this ↦ ref ℓ, xᵢ ↦ vᵢ`; torso execute `return` expression to `v`; all variables of the frame in reverse order `drop`; release all blocks of the call in reverse order; result `v` |
| E-Decl | `S x = e;` | `e ⇓ v`; `E(x) := v` |
| E-Zuw-Var | `x = e;` | `e ⇓ v`; `v_alt = E(x)`; `E(x) := v`; `drop(v_alt)` |
| E-Zuw field | `p.f = e;` | `replace(p.f, e) ⇓ v_alt`; `drop(v_alt)` |
| E-expressors | `e;` | `e ⇓ v`; `drop(v)` |
| E-decomposition | `(S̄ x̄) = move y;` | `E(y) = own ℓ`, `H(ℓ) = ⟨D, f̄ ↦ v̄, –⟩` with `D <: C` (C the static class of `y`, n fields); if `D ≠ C`, first the destructors of `D` upwards run with `this ↦ ref ℓ` (C and its base classes have none), then `drop` of the fields after the first n in reverse order (F-14, "release down to C"); `E(xᵢ) := vᵢ` for the first n fields; `E(y) := ⊥`; `H(ℓ) := †` |
| E-If, E-While | | as usual; condition `≠ 0` |
| E-Borrow | `borrow x = &κ p { s̄ }` | `sperre(p, κ)`; `E(x) := ref ziel(p)`; Execute block; `freigabe(p, κ)` |
| E-Borrow call | `borrow x = p.m(b̄) { s̄ }` | as e-call, but the receiver's lock `sperre(p, μ)` remains until the end of the block; the fuselage ends with `return &κ q` being evaluated to `ref ziel(q)`; `E(x) := ref ℓ'`; execute block; then `freigabe(p, μ)` |
| E-Upgrade | `upgrade x = p { s̄₁ } else { s̄₂ }` | `wert(p) = wk ℓ`; is `H(ℓ) ≠ †` and `rc(ℓ) > 0`: `rc` increase by 1, `E(x) := sh ℓ`, block `s̄₁`, thereafter `drop(E(x))`; otherwise block `s̄₂` |
| E-block | each block | at the end all variables declared in the block in reverse order `drop` (for `⊥` nothing) |

Assignments use the new value and release the old one, so a destructor running on it never sees an object with a field that has just been released.

## 6. Safety

### 6.1 Sentences

**Clause 5.1 (Storage security).** If a FCres program is well-typed, its evaluation does not reach an error state; it provides a result, ends with `⚡` or runs infinitely.

Conclusions: No object is used after sharing (no use-after-free), none is released twice (no double-free), and the destructor of each object runs at most once.

**Sentence 5.2 (Iterators).** As long as a borrow insists on an object, no object reachable by it via `own` edges is released; for vectors (section 7), this means that during an iteration or as long as a slice exists, the vector does not grow or shrink.

**Sentence 5.3 (No runtime test without shared).** If a well-typed program does not contain any types `shared C` and `weak C`, `⚡` does not occur.

Sentence 5.3 follows directly from the fact that only accesses over `shared` roots are checked.

Not part of the guarantee is that every object is released: cycles from `shared` references are never released (leak, but no error).

### 6.2 Sketch of evidence

The proof shows that the following invariants are preserved at each step, only outlined here; it is machine-checked in Lean 4 (status at the end of this section).

- **I-1 Clear ownership.** For each living object `ℓ` with `k = –` there is exactly one value `own ℓ`, either in a frame or in a field of a living object; for each living `shared` object there is no value `own ℓ`, and `rc(ℓ)` is the number of values `sh ℓ` in frames, intermediate values and living fields. The fields of an object whose release is in progress do not count (see below). The proof needs only the lower bound for `rc(ℓ)`, because a counter that is too high is a leak and not an error; the model checks equality.
- **I-2 Living owners.** Any value `own ℓ` or `sh ℓ` in a frame or living field refers to a living object.
- **I-3 Consistency of Γ and E.** If it is static `Γ(x) = (τ, ●)`, then `E(x) ≠ ⊥`.
- **I-4 Justified Borrows.** Each value `ref ℓ` in a frame goes back to an active loan `(κ, p)` in a deeper frame, with `ziel(p) = ℓ` at the time of borrow.
- **I-5 Locked Objects Live.** If `β(ℓ) ≠ frei`, then a `shared` variable under a loan of a frame holds the object: the lock belongs to that loan (borrow block, argument or receiver of a call), and while it exists the variable can be neither overwritten nor moved. Thus `rc(ℓ) ≥ 1`.

The core of the evidence is:

**Lemma 5.4 (path stability).** As long as a loan `(κ, p)` is active in a frame, no ownership edge changes on the way from `wurzel(p)` to `ziel(p)` and no ownership edge below `ziel(p)` – except via the Borrow itself if `κ = mut`.

Justification by type of root of `p`:

- *Local `own` variable:* After I-1, no other frame reaches the objects on the way, except via Borrows, which is issued by the same frame, all of these Borrows are compatible with the Loan because of `erlaubt_L` and within the frame itself `erlaubt_L` prohibits any writing, move or contradictory Borrow.
- *Borrow variable (`this`, parameter, borrow block):* as above, and for the path up to `ziel(wurzel(p))`, the lemma per induction applies to the loan in the calling frame.
- *`shared` variable:* Other frames can reach the object via their own `shared` references, but each access via a `shared` root checks the locked state (5.2) and the loan holds a suitable lock. A `mut` Loan excludes any foreign access, a `ro` Loan excludes any foreign writing.

Destructors are common calls: a destructor only gets `this` and does not reach his own object by any other way, because the owner has already abandoned it (I-1) or `rc = 0` is and `upgrade` fails.

**Objects being released.** `drop` reads the fields of an object and releases them while the cell is still live and still holds the values. A count over all live fields would count these values twice, and after the cascade they would point to `†`. In a big-step evaluation I-1 therefore holds only if the fields of an object being released do not count, like intermediate values: when the release begins, their values `sh ℓ` pass into the outer share (in Lean the set `Z` of objects being released). Because the counter of such an object is 0, nobody changes it from outside; I-2 no longer holds for its fields.

For R-5.25 I-1 is retained: the values of the fields pass from the shared object into the frame, each ownership value is then exactly once; `y` is `⊥` (I-3), and because the class has no destructor, no code sees the empty object. If `y` holds an object of a subclass `D` of `C`, its destructors run on the complete object, and its remaining fields are released before the fields of `C` pass over (F-14); without this step the ownership values in the fields of `D` would be lost (I-1 violated), and a destructor of `D` would never run. This was found during the proof in Lean (M56); until then the model, crescc and cresc lost the fields. A borrow on `y` or a place below it cannot exist because `erlaubt_L(mut, y)` is required (I-4).

From Lemma 5.4, I-2 and I-4 it follows that `ziel(p)` is defined for each location tested. From I-3 it follows that `⊥` is never read. Because `drop(own ℓ)` is only called when the single value `own ℓ` has just been removed from the frame or field (I-1), nothing is released twice. This results in sentence 5.1; sentence 5.2 is Lemma 5.4 for the loan of the iteration or slice.

**Status of the Lean 4 proof (M56 and M57, 18.12.2026).** `fr-model/lean/` contains FCres as Lean definitions (syntax, typing rules, checker, evaluation with fuel), written from this chapter alone, and the proofs under `FCres/Proof/`. Proven without `sorry`, with no axioms besides `propext`, `Quot.sound` and `Classical.choice` (`python check_proofs.py`):

- `check_sound`: what the Lean checker accepts is well-typed according to the typing rules.
- For every well-typed program (stage C, M57): Theorem 5.1 (`no_stuck`, `safety_shared`: evaluation reaches no error state; `⚡` is a safe outcome), preservation of I-1 to I-4 with counters and locks per statement (`frame_preserved`; `FrameOk` combines the invariants for one frame with its loans, `FrameC` the conditions on the regions, `HeapC` the global invariant with counters and locks), Lemma 5.4 (`path_stability`, also for loans over `shared` roots: the target of every loan stays, and under a `ro` loan no object changes except in counter and lock state), Theorem 5.2 (`borrow_alive`) and I-5 (`lock_held`: if a `shared` object is locked, its counter is positive, and the lock is held by a `shared` variable under a loan of the frame or by a waiting frame).
- Without `share` (`NoShare`) also Theorem 5.3 (`no_bErr`) and `run_ok_or_oof`: evaluation yields a result or needs more fuel. `checked_safe` combines the theorems with `check_sound`.

The proof is an induction over the fuel, for all evaluation functions at once (expressions, arguments, calls, statements, blocks, releases, destructors). Next to the invariant of a frame there is a global one (`HeapOk`): every live `shared` object is the root of a tree of its own over `own` edges, its region; the regions are disjoint from each other and from the trees of frames and intermediate values. `rc(ℓ)` is at least the number of values `sh ℓ` in live fields, in the own frame, in the intermediate values and in the outer share, which sums up the values and locks of the waiting frames and stays the same during an evaluation. `β(ℓ)` agrees exactly with the locks held: those that follow from the loans of the own frame over `shared` roots, and those of the waiting frames. Releasing the own locks at the end of a block therefore restores the old state and never gets stuck. `sh ℓ` and `wk ℓ` have no footprint; that their target is live or allocated follows from the count. A call leaves holes in the caller's frame: the objects behind `mut` arguments and the regions the caller has not locked; the callee may change them as long as `HeapOk` holds. Everything else, in particular everything under a `ro` loan, stays the same cell by cell, except for counter and lock state. I-1 is proven in the stronger form the proof needs (finding of the probe): the `own` edges form disjoint trees whose roots lie in frames and intermediate values (for example the first argument of `new C(e₁, e₂)` while `e₂` is evaluated); this rules out cycles of `own` edges, which "exactly one value `own ℓ`" alone does not. Safety does not need every live object to have an owner; a tree without an owner is a leak, not an error. The proof found two gaps in the specification: F-14 (decomposing an object of a subclass) and F-15 (well-formed class table, Section 3.1). Stage C found no further one; made precise are I-1 (objects being released, lower bound for `rc`) and I-5 (the variable is under a loan).

## 7. Reproduction of surface language

| Surface surface | FCres | Rules |
|---|---|---|
| Local variable `Foo x = e;` | `own C x = e;` | R-5.11 |
| Use of `x` (type `own`) as value, cell value or `own` argument | `move x` | R-5.3 |
| Use of `x` as argument for parameters `Foo` | `&ro x` | R-5.9 |
| Argument `mut x` for parameters `mut Foo` | `&mut x` | R-5.9 |
| Parameters `Foo` / `mut Foo` / `own Foo` / `shared Foo` | `ref C` / `mut C` / `own C` / `shared C` | R-5.20 |
| Method with `mut` according to the parameter list | `μ = mut` | R-5.10, R-5.20 |
| `shared Foo s = f;` with `f` type `own` | `shared C s = share move f;` | R-5.5, V-9 |
| `shared Foo t = s;` with `s` type `shared` | `shared C t = copy s;` | R-5.2 |
| `weak Foo w = s;` | `weak C w = demote copy s;` | R-5.6 |
| `shared Foo? p = w.lock(); if (p != null) { … }` | `upgrade p = w { … } else { }` | R-5.18, V-6 |
| `this.next.name()` with `shared` field `next` | `shared C t = copy this.next; t.name();` (Auxiliary variable of the compiler) | V-2 |
| `this.payload = p;` | `this.payload = move p;` | R-5.13 |
| `Foo alt = replace(mut this.payload, neu);` | `own C alt = replace(this.payload, …);` | R-5.7, V-3 |
| `Foo? alt = take(mut this.cache);` (only for nullable field) | as `replace(this.cache, null)` | R-5.7, V-3 |
| `copy(a)` | Calling the copy method with `&ro a`; result `own C` | R-5.10 |
| `(K k, V v) = e;` with `e` of the type of class | `(own K k, own V v) = move y;` with `y` the local variable or an auxiliary variable for a temporary value; fields in declaration order, inherited first; each field must be visible at the location (R-7.2) | R-5.25 |
| `new Foo(args)` with constructor | Constructor as a method ending with `new C(…)`; fields previously fully set | V-10 |
| `for (Foo f : list) { … }` | `borrow l = &ro list { … borrow f = &ro l[i] { … } … }` | R-5.17 |
| `for (mut Foo f : mut list) { … }` | as above with `&mut` | R-5.17 |
| `Slice<T> s = v[1..3];` (local) | `borrow s = &ro v { Rest des Blocks }` | R-5.17 |
| `ref Foo f = p;` | `borrow f = &ro p { Rest des Blocks }` | R-5.17 |
| `ref mut Foo g = mut p;` | `borrow g = &mut p { Rest des Blocks }` | R-5.17 |
| `switch (p) { case V(b): S … }` with a binding `b` that is a borrow | for this branch `borrow g = &ro p { S }`; `b` is a place under `g` (chapter 8, R-8.24; F-24) | R-5.17 |
| Method `ref V get(K k)` / `ref mut V at(K k) mut` | `brw(ro, V) get(…) ro` / `brw(mut, V) at(…) mut`; body ends with `return this…;` or `return mut this…;`; what else starts from `this` is described in 4.4 | R-5.23 |
| `ref V v = map.get(k);` | `borrow v = map.get(k) { Rest des Blocks }` | R-5.24 |
| `ref mut i64 b = mut s.get().id;` | `borrow t = s.get() { borrow b = &mut t.id { Rest des Blocks } }` | R-5.24, R-5.17 |
| `print(map.get(k).name);` (Result not bound) | `borrow tmp = map.get(k) { print(tmp.name); }`: The loan is valid until the end of the statement | R-5.24 |
| Parameters `mut Slice<T> s` | `mut` on the vector | R-5.9 |
| Normal Lambda as an Argument | each variable covered shall be borrowed, read or modifiable for the duration of the call depending on the body | R-5.9, R-5.10 |
| `own` Lambda | `new Closure(…)` with one field per capture: primitive values and `shared` copied, `own` moved | R-5.4 |
| `shared (Box, i64) s = t;`, `shared Func<…> f = own …;`, `shared Shape e = …;` (shared value, Chapter 4, R-4.53) | `shared Cell s = share new Cell(move t);` with a class `Cell` with one field `v` for the value; `s.i`, the call, `switch` and decomposition read `s.v`, `s.i = e;` writes `s.v.i` | R-5.5, V-9 |

**Vectors and indices.** A vector has its elements like an object has its fields. `a[i]` is a place with an unknown index: `a[i]` and `a[j]` are always considered to be overlapping, `swap(mut a[i], mut a[j])` is therefore an error. Boundary violations are a program error (`IndexError`, R-9.2). Excluding only goes through `mut` methods such as `pop()` and `remove(i)` that deliver `own T`.

**Exceptions.** Unwinding releases locks and releases the variables of each abandoned block as at the normal block end; drop flags `⊥` If an exception leaves a destructor, the program ends.V-11).

**Threads.** A different thread is provided only with a `own` value whose tree does not contain any `shared` or `weak` fields because the reference counter is not atomic, but strings are excluded and require an atomic counter. Chapter 16 states this as transferable types (R-16.7); threads of a scope may additionally borrow transferable values read-only (R-16.12). The state of a lock (R-16.38 to R-16.45) is owned by the lock; a thread borrows it only for the duration of a lambda call while it holds the lock. That is an ordinary borrow parameter of a lambda, so the calculus needs no new rule for it.

**Primitive Borrows.** Parameters such as `mut i32 n` and variably recorded primitive variables function like borrows on object locations; the calculation leaves them out for simplification. Every assignment to such a parameter takes effect at the caller's place, also when the call ends with an exception (R-8.19); the place follows the same rules for overlapping borrows as object places (R-5.10), and a `shared` object in which it lies is locked for writing during the call (section “Locks for `mut` arguments with a primitive type”). Since M40 the same holds for every mutable borrow on a primitive value or a `string`: a loop variable in `for (mut T x : mut c)`, a variable `ref mut T x = mut place;` and the result of a method `ref mut T` (`return mut items[i];`, `return mut this.count;`). Such a result is the place, not a copy; it can be bound, passed as a `mut` argument (`f(mut c.at(k))`) or be the element of `for (mut …)` over `MutIterable` (`atMut`). The place lives as long as the loan on the receiver (R-5.23, R-5.24); during that time the receiver can neither grow nor shrink (sentence 5.2), so the place stays valid. A result `ref T` stays a copy. A call is not an assignment target (R-8.19).

**Strings** In calculus, they behave as `int`: unchangeable, copyable, without Borrows.

**R-5.26 (Copyable types).** A type is *copyable* if assigning, passing and reading from a field or element yield an independent copy and the original value stays available. Copyable are the primitive types, `string`, enums without data, `shared T` and `weak T` (the copy increments the counter, V-9), and `T?` and tuples whose parts are copyable. A type parameter is copyable if it carries the constraint `Copyable` (R-7.29), from its declaration or from a `where` clause of the method (R-7.30); its values are then copied like those of the actual type argument. Not copyable are owned class and mixin types, enums with data, `T[]`, `T[N]`, `Func<…>` and every type parameter without `Copyable`; their values are moved (R-5.3) or copied explicitly with `copy`. The rule names the set whose values have not been moved so far and changes no program. Whether a value is copied or moved is decided by its type, not by the value (M63): a tuple `(shared Box, i64)` is copied element by element, the counter of every shared part goes up by one, and both tuples share the object, as a variable, parameter, field, element and when captured by an `own` lambda. `copy(t)`, in contrast, also copies shared parts deeply (a new `Box`). Before a copyable type `shared` changes nothing (Chapter 4, R-4.52); a shared value (R-4.53) arises only where the value would otherwise be moved. Library methods that copy elements (`addAll`, `Map.keys`, `Map.values`, `Set.toVector`, `Set.addAll`) are declared with `where … : Copyable` (R-13.100, R-13.105).

## 8. Limits and possible extensions

- **Return Borrows (V-4).** Implemented in R-5.23 and R-5.24, but only for Borrows starting from `this`. Returning Borrows to parameters (such as `ref mut T max(mut T a, mut T b)`) would require Lifetimes or a rule which arguments the loan includes at the call point; this is not part of version 1.
- **Durability of named borrows.** A `ref` Borrow and a local slice are valid until the block ends, not only until the last use. `ref Foo f = list[0]; f.run(); list.push(x);` is therefore a mistake; you set your own block. A rule “until the last use” (such as Rust’s Non-Lexical Lifetimes) would be more convenient, but requires data flow analysis and an extension of the calculation.
- **Finer barriers.** A `shared` object is locked as a whole; two borrows on different fields of the same `shared` object are therefore an error as soon as at least one of them is mutable. Two read borrows are compatible as everywhere (R-5.10).
- **Call back to shared objects.** If a `mut` method of a `shared` object calls a method of the same object via a second reference, this throws `BorrowError`.This is the known weakness of this approach (as `RefCell` in Rust) and the price for V-1.
- **Leakage through cycles** are not prevented; `weak` is the means against it.

## 9. Conformance tests

The test programs are in `conformance/ch05_ownership/` Programs in `accepted/` must be translated, programs in `rejected/` must be rejected with exactly the error mentioned in the head comment. They are tested with `crescc test` and, as cross-check, `cresc test`.

| Rules | Accepted | Rejected |
|---|---|---|
| R-5.3 Move | `a01_moves.cres` | `n01_use_after_move.cres`, `n10_borrow_in_field.cres` |
| R-5.7 / R-5.13 Place field, `replace`, `take` | `a02_fields.cres` | `n08_move_out_of_field.cres`, `n09_return_field.cres`, `n16_take_non_nullable_field.cres` |
| R-5.9 / R-5.10 Arguments | `a03_borrows.cres` | `n05_duplicate_mut_borrow.cres`, `n06_move_and_borrow_in_call.cres`, `n07_overlapping_receiver.cres` |
| R-5.15 If | `a01_moves.cres` | `n02_conditional_move.cres` |
| R-5.16 While | `a01_moves.cres` | `n03_move_in_loop.cres` |
| R-5.17 Borrow-Block (for, Slice) | `a03_borrows.cres` | `n04_vector_grows_in_loop.cres`, `n11_vector_grows_with_slice.cres` |
| What a call borrows: choice, `as`, comparisons, `same` (4.2) | runtime `l146_copyable_left_operand_keeps_value.cres`, `l147_nullable_primitive_argument_is_copied.cres`, `l148_choice_loans_end_and_spare_others.cres` | `n319_choice_argument_lends_both_sides.cres` to `n338_tuple_literal_left_of_comparison_moves.cres` |
| Writing right | `a03_borrows.cres` | `n12_write_through_read_only_borrow.cres` |
| Overlap in shared roots | `a04_shared_weak.cres` | `n13_duplicate_shared_root.cres` |
| R-5.5 / R-5.6 / R-5.18 shared, weak | `a04_shared_weak.cres` | `n14_shared_as_own.cres` |
| Lambdas | `a05_lambdas.cres` | `n15_move_out_of_non_own_lambda.cres` |
| V-13 `own` On `weak` | `a04_shared_weak.cres` | `n21_own_to_weak.cres` |
| R-5.25 Disassembly | `a07_destructure.cres` Duration `l01_destructure.cres`, `l85_destructure_subclass_object.cres` | `n22_destructure_with_destructor.cres`, `n23_destructure_wrong_field_count.cres`, `n24_destructure_borrowed_value.cres`, `n25_destructure_private_fields.cres`, `n26_used_after_destructuring.cres` |
| R-5.26 Copyable types | Chapter 13, runtime `l108_map_keys_values.cres`, `l112_copies_in_generic_body.cres`; chapter 7, runtime `l15_copyable_type_parameter.cres`; runtime `l118_copyable_tuple_with_shared_part.cres` | Chapter 13: `n26_keys_of_owned_keys.cres`, `n30_values_of_enum_with_data.cres`, `n31_keys_of_type_parameter.cres` |
| `ref` Declaration (R-5.17) | `a06_ref.cres` | `n17_ref_lives_to_end_of_block.cres`, `n18_ref_to_temporary.cres`, `n19_mutate_read_only_ref.cres`, `n20_ref_mut_and_direct_access.cres` |
| `ref mut` to a tuple with an owning element (R-5.17, R-4.49, 24.12.2026) | runtime `l1224_ref_mut_to_tuple_with_owner.cres` | – |
| Write permission of a result (R-5.9, R-5.10, R-5.13, R-5.17, R-5.24) | `a11_bind_under_result.cres`, `a14_ref_binding_through_safe_access_and_downcast.cres`, runtime `l09_write_through_results.cres`, `l10_borrow_of_shared_result.cres`, `l66_bind_under_result.cres`, `l67_bind_under_shared_result_locked.cres`, `l68_bind_element_under_shared_result_locked.cres`, `l69_bind_through_shared_field_of_result.cres`, `l70_bind_under_shared_result_released.cres`, `l110_ref_through_safe_access_of_shared_result.cres` | `n128_field_of_ref_result_bound_mut.cres`, `n129_receiver_read_while_field_bound.cres`, `n130_vector_grown_while_element_bound.cres`, `n131_field_of_shared_value_result_bound.cres`, `n132_element_of_temporary_bound.cres`, `n133_two_elements_of_result_bound_mut.cres`, `n258_ref_through_safe_access_receiver_changed.cres`, `n259_ref_through_downcast_place_changed.cres`, `n260_ref_through_safe_access_of_temporary.cres`, `n261_ref_binding_of_range_under_result.cres`, `n36_mut_method_on_ref_result.cres`, `n37_vector_cleared_through_ref_result.cres`, `n38_ref_mut_of_ref_result.cres`, `n39_field_assigned_through_ref_result.cres`, `n40_element_assigned_through_ref_result.cres`, `n41_mut_argument_of_ref_result.cres`, `n42_mut_loop_over_ref_result.cres`, `n43_mut_method_on_first.cres`, `n44_mut_method_on_either_borrow.cres`, `n45_ref_to_value_behind_borrow.cres`, `n46_ref_from_temporary_receiver.cres`, `n47_mut_slice_argument_overlaps_borrow.cres`, `n48_mut_slice_of_readonly_parameter.cres`, `n49_slice_element_assigned_while_borrowed.cres`, `n50_direct_lambda_readonly_argument.cres` |
| Where a returned borrow comes from (R-5.23, V-13.6) | runtime `l158_returned_borrow_of_variable.cres` to `l164_borrow_from_collection_loop.cres` | `n339_returned_loop_element_of_parameter.cres` to `n363_returned_copy_of_ref_variable.cres`; Chapter 9: `n14` to `n16` |
| Local slices (R-5.7, R-5.9, R-5.10, R-5.13, R-5.17, R-8.19) | runtime `l11_local_slice_reads.cres` | `n51_local_slice_element_assigned.cres`, `n52_local_slice_element_increment.cres`, `n53_local_slice_field_assigned.cres`, `n54_local_slice_mut_method.cres`, `n55_local_slice_element_mut_argument.cres`, `n56_local_slice_mut_argument.cres`, `n57_local_slice_element_ref_mut.cres`, `n58_local_slice_mut_loop.cres`, `n59_slice_of_local_slice_assigned.cres`, `n60_nullable_local_slice_assigned.cres`, `n61_local_slice_element_replaced.cres`, `n62_local_slice_tuple_element_assigned.cres`, `n63_local_slice_reassigned.cres`, `n64_local_slice_set_after_declaration.cres`, `n65_local_slice_in_tuple_target.cres`, `n66_own_slice_parameter_assigned.cres`, `n67_local_slice_written_in_lambda.cres`, `n68_const_slice_element_assigned.cres` |
| Local slices: source and duration of the loan (R-5.17, R-5.24, R-10.9) | `a08_slice_positions.cres`; runtime `l12_slice_parameters_and_locals.cres` | `n87_nullable_local_slice_borrows.cres`, `n88_slice_of_temporary.cres`, `n89_slice_of_temporary_field.cres`, `n90_slice_of_conditional_temporary.cres`, `n91_conditional_slice_borrows.cres`, `n92_slice_captured_by_own_lambda.cres`, `n93_slice_of_conditional_argument.cres` |
| Locks for ranges over `shared` objects (R-4.51, R-5.17, R-5.24, V-1) | runtime `l13_shared_range_local.cres`, `l14_shared_range_argument.cres`, `l15_shared_range_loop.cres`, `l16_shared_range_chain.cres`, `l17_shared_range_mut_argument.cres`, `l18_shared_range_path_builtin.cres`, `l19_shared_range_ref_result.cres`, `l20_shared_range_conditional.cres`, `l21_shared_range_constructor.cres`, `l22_shared_range_lambda.cres`, `l23_shared_range_nullable_source.cres`, `l24_shared_range_receiver.cres`, `l25_shared_lock_nested_call.cres`, `l26_shared_range_bound_call.cres`, `l27_shared_range_release.cres`; when the lock begins and what index and bounds may do: `l150_argument_locked_when_evaluated.cres` to `l157_argument_locks_object_of_its_value.cres` | – |
| Locks for paths through `shared` references, whole vectors and indices (R-5.17, V-1, V-2) | runtime `l28_shared_path_borrow.cres`, `l29_shared_path_argument.cres`, `l30_shared_path_loop.cres`, `l31_shared_path_element.cres`, `l32_shared_path_result.cres`, `l33_shared_path_safe_access.cres`, `l34_shared_path_weak.cres`, `l35_shared_path_changed.cres`, `l36_shared_path_assigned.cres`, `l37_shared_path_receiver.cres`, `l38_shared_path_mut_argument.cres`, `l39_shared_path_map.cres`, `l40_shared_path_conditional.cres`, `l41_shared_ref_result_argument.cres`, `l42_shared_conditional_argument.cres`, `l43_shared_constructor_argument.cres`, `l44_shared_lambda_argument.cres`, `l45_shared_builtin_receiver.cres`, `l46_shared_builtin_sort.cres`, `l47_shared_builtin_push_argument.cres`, `l48_shared_index_changes_object.cres`, `l49_shared_index_target_changes_object.cres`, `l50_shared_loop_element.cres`, `l51_shared_loop_element_root.cres`, `l52_shared_path_release.cres`, `l53_shared_increment_locked.cres`, `l54_shared_tuple_target_locked.cres`; comparisons, `same`, `copy`, function values, arguments of built-in methods, nested roots and choices: `l119_comparison_replaces_left_operand.cres` to `l145_operand_locks_end_with_operation.cres` | – |
| `mut` arguments with a primitive type, targets of assignments (R-5.3, R-5.10, R-8.4, R-8.19, V-1) | runtime `l59_mut_primitive_argument_locked.cres`, `l60_mut_string_argument_read_locked.cres`, `l61_mut_primitive_argument_constructor.cres`, `l62_mut_primitive_argument_lambda.cres`, `l63_mut_primitive_argument_released.cres`, `l58_shared_target_cleared_by_value.cres`, `l64_target_result_locked.cres`, `l65_target_choice_locked.cres`; Chapter 8: `l36` to `l39` | `n126_compound_target_moved.cres`, `n127_base_moved_by_index.cres`; Chapter 8: `n71`, `n72` |
| Shared values and owning targets (R-5.3, V-9) | `a09_shared_results.cres`; runtime `l55_shared_branches.cres`, `l56_shared_downcast_locked.cres` | `n94_shared_result_to_variable.cres`, `n95_shared_result_to_own_variable.cres`, `n96_shared_map_value_to_nullable.cres`, `n97_shared_result_assigned.cres`, `n98_shared_field_to_variable.cres`, `n99_shared_element_to_variable.cres`, `n100_shared_result_to_field.cres`, `n101_shared_result_own_argument.cres`, `n102_shared_result_returned.cres`, `n103_shared_result_in_tuple.cres`, `n104_shared_result_in_vector.cres`, `n105_shared_result_pushed.cres`, `n106_shared_result_in_enum_data.cres`, `n107_shared_result_replaced.cres`, `n108_shared_branch_to_variable.cres`, `n109_shared_before_fallback.cres`, `n110_shared_lambda_result.cres`, `n111_shared_downcast_to_variable.cres`, `n112_locked_weak_to_variable.cres`, `n113_own_field_in_shared_conditional.cres`, `n114_taken_shared_field_to_variable.cres`, `n115_shared_chain_result_to_variable.cres` |
| Downcasts and owning targets (R-5.3, R-4.23) | `a10_downcast_borrows.cres`; runtime `l57_downcast_keeps_owner.cres` | `n116_downcast_to_variable.cres`, `n117_downcast_to_var.cres`, `n118_downcast_to_shared_variable.cres`, `n119_downcast_assigned.cres`, `n120_downcast_own_argument.cres`, `n121_downcast_returned.cres`, `n122_downcast_in_branch.cres`, `n123_downcast_from_lambda.cres`, `n124_downcast_of_call_result.cres`, `n125_downcast_element_in_vector.cres` |

## 10. Executable model

In the directory `fr-model/`, there is a type checker and interpreter for FCres (Python, without further packets) and implements the rules from Sections 3 to 5 as literally as possible; the error messages indicate the rule number. For test programs `print(e);` and the int operators `+`, `-`, `<` are added. Operation and limits describes `fr-model/README.md`, the last run `fr-model/test-report.txt`.

### 10.1 Handwritten programs

- 10 programs that are accepted and must deliver a set result: Moves with drop flags, `replace`, disjointed Borrows, `shared`/`weak`/`upgrade`, release order after V-7, lock conflict and multiple reading lock after V-1, `upgrade` in the destructor, cycle as leak, Borrow return (R-5.23, R-5.24).
- 24 programs that have to be rejected with a certain rule in a certain line.
- 11 of them are **provenly uncertain**: If they are executed without type check, 10 run into an error state and one ends with `BorrowError`. Thus, for the Move rule, the `if` association, the loop rule, the loan check for calls and Borrow blocks, the write right and the Borrow return (only from `this`, Loan to the receiver) prove that they prevent real errors.

### 10.2 Random tests

`fr-model/fuzz.py` creates programs with a fixed class table and random method bodies, destructors and main programs, checks them and executes them with invariant testing; since 21.11.2026 the class table contains Borrow methods, and the generator generates `borrow x = p.m(…) { … }`.

Run of 21.11.2026, 2000 Programs:

| | Number |
|---|---|
| Accepted | 644 |
| of which normally terminated | 384 |
| of which `BorrowError` (permitted, V-1) | 94 |
| of which step budget exhausted (permitted) | 166 |
| **thereof fault state or injured invariant** | **0** |
| Rejected | 1356, of which 151 are actually in the fault state when executed |

Covered were, among other things, 155 954 releases, 13 435 locks over `shared` Roots, 9 084 Borrow calls and 110 successful and 5 138 failed `upgrade` Against sentence 5.1 and 5.3 and against “without” `shared` No leak, there was no breach. An earlier run without Borrow return (20.11.2026, 2000 programs, 816 accepted) was also without violation.

### 10.3 Cross-checks

For each cross-test, a rule of the type checker is switched off and the random test is repeated with 600 programs:

| Deactivated | Infringements | Assessment |
|---|---|---|
| Loan test (`erlaubt_L`) | 5 (I-4: Borrow on shared object) | Rule required, reached by the random test |
| Condition ○ after Move | 12 (reading of ⊥) | Rule required, reached by the random test |
| Writing right | 1 (I-4) | Rule required, reached by the random test; in addition `n19_write_through_alias.fr` |
| Loan on the recipient in R-5.24 | 1 (I-4) | Rule required, reached by the random test; in addition `n21_receiver_modified.fr` |
| Union in R-5.15 | 0 | Random test does not reach the sample; evidence by `n02_conditional_move.fr` |
| Loop condition in R-5.16 | 0 | Random test does not reach the sample; evidence by `n03_move_in_loop.fr` |
| Overlap of whole `shared` roots | 0 | The rule is not safety-relevant, the runtime lock intercepts all cases (see 4.3); `n11_duplicate_shared_root.fr` ends without it with `BorrowError`. Proven in Lean (M57): Theorem 5.1 also holds for the relation without this rule |

Conversely, the runtime checks are needed, and this too is proven in Lean (M57): without the lock check the well-typed program `a06_shared_conflict.fr` gets stuck, because a lock is set twice and its release no longer fits. Without `rc > 0` at `upgrade`, `a14_upgrade_in_destructor_keeps.fr` gets stuck: the destructor brings back its own object and stores a reference to it, which points to `†` after the release.

The fact that Borrows can only assume from `this` (R-5.23) cannot be switched off with the random test, because the class table must be well-typed; the proof is provided `n20_borrow_from_parameter.fr`.

### 10.4 Findings

- There was nothing to correct about the calculation: type testers and interpreters could be built from the rules without additional stipulations; this also applies to the extension to include Borrow returns.
- The assumption in 4.3 that the static overlap of entire `shared` roots only anticipates runtime conflicts and does not carry safety is confirmed.
- Gap of the tests: For union and loop rule, the document depends on a handwritten program; the random generator generates the necessary patterns too rarely.
- The surface rule V-13.6 (Borrow return via `ref` variables and loop elements starting from `this`) is not shown in the model because FCres `return` is only known at the end of a method body. `cres-compiler/combos.py --returns` checks its cases against a model of its own (origin, way, type and kind of the result, 4,911 cases).
- Random tests find errors, but do not prove correctness. Theorem 5.1 has been proven in Lean for programs without `share` since M56 (Section 6.2); with `shared` it remains open.

### 10.5 Comparison with the first implementation

`fr-model/compare.py` translates FCres programs backwards into Cres (`fcres/to_cres.py`) according to the table in Section 7 and checks whether `cresc` accepts or rejects them as the model. `move x` For an int, weak or shared variable, a copy (V-9) is on the surface; then the normal form is compared with `copy x`. Without surface correspondence, paths remain through `shared` fields (V-2 allowed there), assignments to parameters without `own` (R-8.19) and unbound Borrow returns as statement; these programs count separately.

Status 21.11.2026 (`fr-model/comparison-report.txt`): All 32 translatable handwritten programs and 4466 out of 5000 random programs (1564 adopted, 2902 rejected) are judged equally; there is no deviation. For the cross-check, one rule in the model is switched off (as in 10.3); for each of the seven attenuations, the comparison finds deviations.

The comparison has found six gaps in `cresc` that have been fixed: the missing `&` argument for `Foo&` (R-5.9), the replacement of the object behind a `Foo&` parameter (R-8.19, Section 4.4), the missing move of a `own` value to a `shared` or `weak` parameter (V-9), the Borrow return to a `shared` field (R-5.23, V-2), the move of a Borrow return (R-5.24), and the order in `x.f = g(x)` (R-5.7). After V-13 the comparison `demote share e` translates via an auxiliary method, which only puts the value into a `shared` variable.

With `--run` programs that both accept run also in the model and interpreter of `cresc` (milestone M4, with test mode for I-1, I-2, I-4 and I-5). as of 22.11.2026: all 10 handwritten and 466 of 467 executed random programs deliver the same output including the destructors and the same end with `BorrowError`; no invariant is injured. One difference is explained: the model does not clean up after a program error, R-9.14 it requires. Addendum 10.12.2026: a second difference (`seed118`) was due to the model. For `copy x` of a `shared` variable it checked the lock state of the object, although only the count rises and the object is not read; the implementations do not check there. Since then E-copy checks only paths through the object (`copy x.f`).

### 10.6 Third comparison: FCres in Lean 4

`fr-model/lean/` contains FCres a second time, as Lean 4 definitions written from this chapter alone, not from `checker.py`, `interp.py` or the compilers (M56). The program `fcres-lean` judges (`check`) and evaluates (`run`, with fuel and without type checking); `fr-model/compare_lean.py` compares it with the model and, with `--cres`, also the verdict with `crescc` and `cresc`. What is proven about these definitions is in Section 6.2.

Status 18.12.2026 (M57): all 14 accepted and 29 rejected handwritten programs are judged the same, with the same rule and line, and produce the same output unchecked, including the destructors; the 11 unsafe ones get stuck in Lean, one ends with `BorrowError`. Of 10,000 random programs (3,203 accepted, 6,797 rejected) all are judged the same; 7,579 run comparably and with the same result, for the rest the model exhausts its step budget. With `--cres 300`, Lean, `crescc` and `cresc` judge all 314 translatable programs the same (106 accepted, 208 rejected). The cross-checks from 10.3 are proven in Lean (`lean/mutants.py --build`): for each of the seven rules the weakened checker accepts a program that is well-typed under the weakened relation and gets stuck. Since M57 there are three more: Theorem 5.1 holds for the relation without the overlap of whole `shared` roots, and without the lock check or without `rc > 0` at `upgrade` one well-typed program each gets stuck.

Mismatches the comparison found while it was being built are fixed. The proof found two gaps in the calculus (F-14 and F-15, Section 6.2); after F-14 the model, `crescc` and `cresc` were changed (test `l85`).
