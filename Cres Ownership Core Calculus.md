# Cres Ownership Core Calculus (Chapter 5)

[Deutsch](Cres%20Ownership%20Core%20Calculus.de.md)

This document is Chapter 5 of the language specification; the “Cres Specification Outline” lists all chapters. It describes ownership and borrowing as a small core language **FCres** with typing rules, evaluation rules and a safety theorem, modeled on Featherweight Java.

Section 7 maps the surface language to FCres. The rules there are normative for the compiler; FCres itself is a tool for specification and proof, not a language that anyone writes.

Section 2 contains decisions that became necessary while the details were worked out, beyond the earlier design decisions. They were made on 18.11.2026 (see “Cres Design Decisions”, Section 17).

## 1. Idea in three sentences

1. **Ownership tree.** Every object has exactly one owner: a local variable, a field of another object or, for `shared`, a reference counter. An object is released exactly when its owner gives it up.
2. **Lexical borrows.** Borrows are never stored in fields. A method can return a borrow, but only one that starts from `this` (V-4); at the call site it counts as a loan on the receiver. Every borrow therefore lives exactly as long as a call, a statement or a block. So instead of lifetimes the compiler manages a simple set of active “loans”, and for their duration it forbids every access that could change the ownership path.
3. **Dynamic lock for `shared`.** Several variables that the compiler cannot tell apart can refer to the same `shared` object. For them the exclusivity rule therefore applies at run time: the object carries a lock state, and a conflict is a program error (`BorrowError`, R-9.2). Programs without `shared` have no runtime check (Theorem 5.3).

## 2. New decisions

V-1 to V-11 are decided; V-3 was extended by `take` compared with the first proposal. V-12 arose during the first implementation and was accepted on 21.11.2026; V-13 was noticed in the comparison with the model and accepted on 21.11.2026; V-14 arose with the interpreter (milestone M4) and was accepted on 22.11.2026. V-15 arose in milestone M5 and was accepted on 22.11.2026.

| No. | Decision | Reason |
|---|---|---|
| V-1 | `shared` objects are mutable. Exclusivity is checked for them at run time (lock state per object); a violation throws `BorrowError`, in **both** modes, because memory safety depends on the check. | Without the check, a vector that is being iterated over could grow through a second `shared` alias. Alternative: `shared` objects are read-only; then graphs and observer structures cannot be modified. |
| V-2 | A path never goes *through* a `shared` or `weak` field. The compiler translates `this.next.name()` into a local copy: `shared Node t = this.next; t.name();`. The write permission still follows the path as it is written: if `this.next` is read-only there (V-8, table in 3.1), then the auxiliary variable `t` is read-only too (made precise on 24.12.2026). The auxiliary variable lives until the end of the statement that contains the call, the argument or the operand, and ends with its temporary values (V-7); for a `ref` variable, a local slice and the source of a loop it lives as long as they do. If the rest of the statement replaces the reference in the field, the old object is therefore released only at the end of the statement (added on 24.12.2026). | The lock needs a variable that keeps the object alive for the duration of the access. This matches the rule in Section 4 of the design decisions that nullable fields are fetched into a local variable before they are accessed. |
| V-3 | Nothing can be moved out of a field. Instead there are two built-in functions: `replace(mut x.f, newValue)` puts in the new value and returns the old one; `take(mut x.f)` exists only for nullable fields: it sets the field to `null` and returns the old value. Since M54 the same holds for tuple elements: nothing is moved out of `t.i`, `replace(mut t.i, newValue)` and `take(mut t.i)` work (Chapter 4, R-4.49). In general `replace` and `take` take every place that may be a `mut` argument and whose value may be replaced: a variable, a field, an element, a tuple element, a borrow or a result `ref mut T` of a copyable type (R-5.26); not the object behind a `mut` parameter, a `ref mut` binding, a loop variable with `mut` or a result `ref mut T` (made precise on 17.12.2026, all copyable types since 24.12.2026). On a variable they act like an assignment, also on its narrowing (Chapter 6, R-6.11). | A field without a value would be a hole in the object. `take(mut x.f)` means the same as `replace(mut x.f, null)`, so the calculus has no construct of its own for it. |
| V-4 | ~~In version 1, methods do not return borrows.~~ **Changed on 21.11.2026:** A method may return a borrow that starts from `this` (`ref V get(K k)`). At the call site it counts as a loan on the receiver, until the end of the statement or, if bound with `ref`, until the end of the block (R-5.23, R-5.24). | Without returned borrows, `map.get(k)`, `list.first()` and iterators over `own` elements would be impossible. Because the borrow may only start from `this`, a loan on the receiver is enough; lifetimes are still not needed. |
| V-5 | A move may occur in only one branch of an `if`. After that the variable counts as moved; a drop flag decides at run time whether it has to be released. | As in Rust; avoids unnecessary error messages. |
| V-6 | `weak` arises only from `shared` or `weak` (V-13). Access goes through `w.lock()`, which returns `shared T?`; after that the null check of Chapter 6 applies. | No new language construct needed. |
| V-7 | Order of release: local variables at the end of the block, in reverse order of declaration. If a destructor fails while this happens, the release of the rest continues in the same order (Chapter 9, R-9.14; added on 24.12.2026). For an object first the destructor, then the fields in reverse order of declaration, the fields of the base class last. The parts of a tuple, the data of an enum variant and the captured values of an `own` lambda (in the order in which its body first mentions them) go backward like fields; the elements of a vector and of a fixed array, however, go from front to back, also with `clear()` and when the whole value is replaced; Chapter 13 gives the order for the collections of the standard library (added on 24.12.2026). Temporary values of a statement (results of calls and expressions that are not bound to anything) at the end of the statement, the last created first; this also holds for the condition of `if`, `while`, `for`, `do` and `?:` and after `base(…)` (M54, decided on 14.12.2026), and likewise for the init part of a `for` loop, which ends before the condition is checked for the first time, and for its update part in every iteration (in a list, every expression is a statement of its own; added on 24.12.2026). | As in C++. |
| V-8 | A reading borrow protects everything that can be reached over `own` edges. An object reached through a `shared` field stays mutable (with the runtime check of V-1), but only through other holders and through a copy of the reference (`shared Leaf x = this.leaf; x.bump();`). The path itself is read-only: `this.leaf.bump();` is an error in a method without `mut` (R-5.10), and so is the way through a parameter without `mut`, a `ref` variable, a loop variable without `mut` and a result `ref T` (F-10, made precise on 24.12.2026). | Whoever can read a `shared` field can get a `shared` copy of their own anyway; deeper protection could not be enforced. `const` remains a pure check of the surface language. |
| V-9 | Values of type `shared T` are copied implicitly when they are assigned and passed (counter + 1). `own` becomes `shared` only if the target explicitly has the type `shared` (variable, field or parameter): `shared Foo s = f;` moves `f`. Conversely, `shared` never becomes `own`; use `copy(s)` (Chapter 7, R-7.11) for that. Before a tuple with a part that is not copyable, a function type or an enum with data, this creates a shared value (Chapter 4, R-4.53); before a copyable type `shared` changes nothing (R-4.52). | Makes “`shared` is never derived implicitly” precise. |
| V-10 | In a constructor, all fields without a default value must be set before `this` is used for anything other than setting fields; in a subclass the base constructor must have run as well (R-7.6, since 24.12.2026). | Otherwise there would be half-initialized objects. |
| V-11 | An exception that leaves a destructor ends the program. | As in C++; avoids a second exception during unwinding. |
| V-12 | (accepted on 21.11.2026) Clarification of R-5.15 and R-5.16 for the surface language: a branch that does not end normally (Chapter 6, Section 3.3: `return`, `throw`, `break`, `continue`, `fail`) contributes nothing to the state after the `if`; the same holds for `switch`, loops and `try`. After `if (error) { consume(a); return; } a.run();`, `a` is available. A `break` carries its state to the end of the loop, a `continue` to the loop head. If a `finally` block lies in between, the state after that block counts (Chapter 9, R-9.17). | FCres has no `return` and no `throw`, so R-5.15 says nothing about them. The rule is the same as for narrowing (R-6.8) and as in Rust; at run time there is no move on the path that continues, so there is no drop flag problem either. Without the rule, every move before an early exit would be an error. |
| V-13 | (accepted on 21.11.2026) An `own` value at a `weak` target (variable, field, parameter), for example `weak Foo w = new Foo();` or `n.w = a;`, is an error (R-4.41): `weak` arises only from `shared` or `weak` (V-6). This also holds for the own side of a choice whose other side is shared, for example `weak Foo? w = c ? a : s;` (decided on 29.12.2026). Write `shared Foo s = a; weak Foo w = s;`. On the surface, FCres `demote share e` corresponds to this detour through a `shared` variable. | Otherwise the object would be released at once and the `weak` reference would be dead; something like this is almost always a mistake. Noticed in the comparison with the FCres model. |
| V-14 | (accepted on 22.11.2026) Clarification of V-7 for inheritance: first all destructors run, from the class of the object up to the topmost base class; then all fields are released in reverse order of declaration, the fields of the subclass first, those of the base class last. If a constructor throws (R-9.13), the destructors of the finished base part run, and then all fields that have already been set are released in the same way, including those of the subclasses if a base constructor throws (R-7.6). While the destructors run, the object is complete; virtual calls go to the class of the object. | This is what the runtime tests `l02_destructors.cres` (Chapter 7) and `l03_constructor_throws.cres` (Chapter 9) require; the other reading (destructor and fields alternating per class) contradicts the second one. |
| V-15 | (accepted on 22.11.2026) An `own` object of a class without a destructor can be decomposed into its fields: `(K k, V v) = e;` (R-5.25). The object is moved and released without a destructor; its fields pass to the new variables. V-3 still holds: nothing is ever moved out of a single field. This makes it possible to write, for example, `V? Map.remove(K key)` in Cres. Made precise on 18.12.2026 (F-14): if the variable holds an object of a subclass, it is released down to the static class as by `drop` (destructors of the subclasses, then their fields in reverse); only the fields of the static class pass to the variables. | Moves out of single fields (as in Rust) would have required half-moved objects, drop flags per field and extended invariants; decomposing needs only one new statement, and `Γ` and the invariants stay the same. A destructor would see an object without fields, so the rule holds only for classes without a destructor. |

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

Correspondence to the surface: `ref C` is a parameter `Foo`, `mut C` a parameter `mut Foo`, `own C` a local variable `Foo` or a parameter `own Foo`; `μ = mut` is a method with `mut` after the parameter list. Fields have only storage types; so the syntax alone already ensures that borrows are never stored in fields. (The formulas keep the German names of the model, such as `felder` = fields, `methode` = method, `wurzel` = root, `erlaubt` = allowed, `schreibbar` = writable, `ziel` = target, `wert` = value, `sperre` and `freigabe` = lock and unlock, `frei`, `lesend` and `schreibend` = free, reading and writing.)

Assumptions: all variable names of a method body are distinct (otherwise rename them). `D` is the base class, `Object` has no fields and no methods. As in Featherweight Java, `felder(C)` yields the inherited and own fields, and `methode(m, C)` the signature. The class table is well-formed (F-15): class names are distinct, every base class is known, inheritance has no cycle, the names in `felder(C)` are distinct (an inherited field is not declared again), the method names of a class are distinct, and every class in a field or parameter type is known. R-5.22 reports violations.

**Access paths of the surface language (M59).** A place `p` of the calculus is a variable with fields. The surface language writes longer places: an **access path** consists of a **root** and **steps** from the root to the place; a parenthesis is not a step (V-14.6). The place of the calculus on which a loan lies is the longest prefix made of a variable, fields, tuple elements and elements (all elements of a container are one place `p[]`); `as` and a range end it. What a step keeps of the write permission of the place below, whether a loan goes through it to the place below, and what the runtime locks at it (V-1, V-2) is given in the two tables. R-4.49, R-5.7, R-5.9, R-5.17, R-5.24, R-8.18 and R-8.19 refer here where they name forms of places.

| Root | Write permission | Loan | Rules |
|---|---|---|---|
| variable, `this`, field of `this` without `this` | by the kind of the variable (own, `const`, borrow with `ro` or `mut`, loop variable) and the mode of the method | on the place of the calculus | R-5.9, R-5.13, R-5.17, R-8.18 |
| static constant (`K::C`, `C` in the body) | none | bound for reading without a loan, also an element with an index | R-8.18, R-5.17/j (F-8) |
| result `ref T` or `ref mut T` of a method | by `κ`: nothing below `ref T` except the object behind a reference that `T` stands for (F-33), everything below `ref mut T` except the call itself as a target | on the receiver until the end of the statement, until the end of the block when bound | R-5.24 |
| result of type `shared T` that holds a shared object (R-4.52) | everything as below a `shared` variable, except the call itself as a target | none: a place below it is bound for reading and holds the reference until the end of the block (R-5.24/m, R-5.17/g, F-16), not with `ref mut` | R-5.24, V-2 |
| other temporary (literal, value result) | the fields of an object in it; a path of elements only is no target and no `mut` argument | none: no place to bind | R-8.19/u, R-8.19/v, R-5.24/m |
| choice `b ? x : y`, `x ?? y` | that of both sides; a tuple element below it is a target only if every side is shared (F-44) | on both sides, wherever a place would be borrowed (4.2): argument, receiver, operand of a comparison, called function value, subject of a `switch`, source of a loop or chain; as the start of a path for reading while an index, a bound or, for a target, the right-hand side runs. At run time only the source from which the value comes is locked (F-28). `ref` binds a place below it only if every side is shared or `null` (F-35) | R-8.4, R-5.9, R-5.10, R-5.17, R-8.19, R-8.24 |

| Step | Form | Write permission | Loan | Lock |
|---|---|---|---|---|
| field | `p.f` | as `p` | on `p.f`, thus on every prefix | if `p` has type `shared T`, the object of `p` |
| tuple element | `p.i` | as `p`; below a `const` variable that does not itself hold a shared value (R-8.18) and below a temporary no target (part of the value) | on `p.$i` | as field |
| element | `p[e]` | as `p`; the index runs before the right-hand side, the place is determined after it (R-8.4) | on `p[]` | as field |
| range | `p[a..b]` | as `p` (loop and `mut` argument, R-8.19) | on the place where the path starts, for reading until the end of the statement, until the end of the block when bound | the `shared` root of the place below (locks for ranges) |
| safe access | `p?.f`, `p?.i`, also with `[e]` and `[a..b]` behind it (R-6.16) | reading and reading bindings only: no target, no `mut` argument, no `ref mut`, no `replace` or `take` | when bound, on the place where the path starts until the end of the block | as field |
| conversion | `(p as C)` | as `p`; `as` yields a borrow or `null` and no place that holds a `C?`: itself no target and nothing for `replace` and `take` | `ref` binds the place below the `as`; a path behind it borrows the place where it starts | none of its own |

A query on this form decides in the checkers (`AccessPath` in `crescc` and `cresc`) and in both runtimes of `crescc` (`PlaceRt`), where before functions of their own walked down the syntax tree for each form.

### 3.2 Auxiliary terms

**Environment.** `Γ` assigns a type and a state to every variable: `Γ(x) = (τ, z)`, where `τ` is a storage or parameter type and `z ∈ {●, ○}` (available, moved). For checks of places only `●` counts.

**Root and prefix.** `wurzel(p)` is the variable at the beginning of `p`. `p ⊑ q` means that `p` is a prefix of `q` (`x.a ⊑ x.a.b`).

**Object places.** `obj(p) = C` holds if `Γ ⊢ p : τ` and
- `τ ∈ {own C, ref C, mut C}`, or
- `τ = shared C` and `p` is a variable (V-2).

Only through object places may one go further into fields or take a borrow.

**Typing of places** `Γ ⊢ p : τ`:

```
(O-Var)   Γ(x) = (τ, ●)                ⟹   Γ ⊢ x : τ
(O-Feld)  obj(p) = C    S f ∈ felder(C)  ⟹   Γ ⊢ p.f : S
```

**Write permission.** `schreibbar(p)` holds if `Γ(wurzel(p))` does not have the type `ref C`.

**Loans.** `L` is a set of pairs `(κ, p)`: in this frame there is currently a borrow of kind `κ` on the place `p`.

**Overlap.** `p ⋈ q` holds if `wurzel(p) = wurzel(q)` and
- `p ⊑ q` or `q ⊑ p`, or
- the common root has the type `shared C` (a `shared` object is locked as a whole, see 4.3). Before a copyable type `shared` changes nothing (R-4.52): `shared (i64, i64) t` has the places and loans of `(i64, i64) t`.

**Permitted access.** `erlaubt_L(κ, p)` holds if for all `(κ', q) ∈ L`: `¬(p ⋈ q)` or `κ = κ' = ro`.

Reading is an access of kind `ro`; writing, moving and `&mut` are accesses of kind `mut`.

**Union of states.** `Γ₁ ⊔ Γ₂` is defined pointwise: `● ⊔ ● = ●`, otherwise `○`. `Γ₁ ⊒ Γ₂` means that every variable available in `Γ₂` is also available in `Γ₁`. `Γ|V` restricts to the variables `V`.

## 4. Static semantics

Judgments:

- `Γ; L ⊢ e : S ⊣ Γ'` – the expression `e` has the type `S`; afterwards `Γ'` holds (moves are recorded in it).
- `Γ; L ⊢ b : T ⊣ Γ'; L'` – the argument `b` fits the parameter type `T`; `L'` also contains the loan for the duration of the call.
- `Γ; L ⊢ s̄ ⊣ Γ'` – sequence of statements.

Every rule carries the number under which it is listed in the specification and in the test suite.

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

By R-5.3, only a variable with a storage type can be moved. Parameters of type `ref C` or `mut C` and `this` have no storage type and are therefore excluded. Nothing is ever moved out of a field (V-3).

For R-5.7, as for an assignment, the calls and indices of the place are checked first, then `e` and then the place itself (Chapter 8, R-8.4; made precise on 24.12.2026); `replace(x.f, f(move x))` is therefore an error.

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

The receiver and the arguments are checked from left to right; every borrow stays in the loan set until the end of the call. This rules out:

- `p.m(&mut p.f)` for a `mut` method `m` (receiver and argument overlap),
- `f(&mut a, &a)` and `f(&mut a, &mut a)`,
- `f(move a, &a)` (after the move, `a` is no longer available) and `f(&a, move a)` (move during a loan).

`swap(&mut p.links, &mut p.rechts)` is allowed because the places do not overlap.

**What a call borrows (made precise on 23.12.2026).** R-5.9 and R-5.10 hold wherever the surface language calls code of the program:

- Every place from which the value can come is borrowed: for `b ? x : y` and `x ?? y` both sides, for a path behind `(x as C)` the place `x`. `f(b ? a : c, mut a)` is therefore an error like `f(a, mut a)`. This holds for an argument, a receiver, the source of a loop or chain (R-5.17, R-13.110) and the subject of a `switch` with a borrow binding (R-8.24).
- For objects `a == b`, `a != b` and the ordering comparisons call `equals` and `compareTo` (R-4.24, R-13.7): `a` is borrowed like a receiver and `b` like an argument. `it == change()` is an error if `change` may replace the field `it`. The same holds for a tuple that is not copyable and for the two arguments of `same`. A copyable left operand, in contrast, is fixed as soon as it has been evaluated (R-5.26, R-8.2).
- A function value is borrowed like a receiver during its call, already while the arguments are evaluated (R-10.17): `f(eat(f))` is an error if `eat` takes its argument as `own`.
- An ordinary lambda borrows what it captures until the end of the call (R-10.7), thus also during the arguments after it, for every type: `f(() => { n = 9; return n; }, n)` is an error with `i64 n` as well. A copyable value that stands before the lambda has already been copied.
- An argument of a primitive type or `string`, also nullable (`i64?`, `string?`), is a copy and borrows nothing.
- Of the built-in functions only `replace` and `take` change an argument in place: their first one requires `mut` like the argument for a `mut` parameter. At every other argument of `replace`, `print`, `fail`, `assert` and `same`, `mut` is an error (made precise on 24.12.2026).
- Which type the place of a `mut` argument must have is stated in Section 7 (“The type at the place”).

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

- R-5.12 allows assigning to a moved variable; it is then available again. `x = f(move x)` is allowed.
- By R-5.15, a variable counts as moved if it was moved in at least one branch (V-5).
- R-5.16 requires that everything that was available before is available again at the end of the loop body. A move inside the loop is allowed only if the variable gets a new value in the same iteration.
- In R-5.17, every access to `p` that contradicts the loan is forbidden during the block: with `&mut` every access, with `&ro` every write and every move, also on prefixes of `p`.
- If the root of `p` is a `shared` variable that holds a shared object (by R-4.52 not before a copyable type), then by 3.2 all places with this root overlap. What would be a lock conflict at run time is thus already a compile error within a method.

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

R-5.10 applies only to methods whose result has a storage type; a borrow method can be called only through R-5.24. The returned borrow may only start from `this` (R-5.23). At the call site a loan on the receiver `p` is therefore enough, namely with the mode `μ` of the method (for `κ = mut`, `μ = mut`). As long as it exists, `erlaubt_L` forbids every change to `p` and to everything that can be reached from `p` over `own` edges; so the returned object stays alive as well (Lemma 5.4). Returning a borrow on a parameter is forbidden: no loan that lasts beyond the call protects the parameter at the call site (counterexample `n20_borrow_from_parameter.fr`).

**Where a returned borrow comes from (V-13.6, made precise on 23.12.2026).** In the calculus a place with the root `this` follows `return &κ`. On the surface every expression may stand there whose borrow starts from `this`:

- a place from `this` on, also below a result `ref T` whose receiver starts from `this`: `return items[i];`, `return at(i);`, `return map.get(k);`, `return row.at(i).name;`;
- a variable that holds such a borrow, or a place below it: a `ref` variable, the variable of a loop, a part of its decomposition, the data of a variant in a `case`, as long as the branch does not set the binding (otherwise it is a value of its own of the branch, Chapter 8, R-8.24), and an element of a local slice. In a loop over a chain it is the element, as long as it is a borrow on the source (R-13.111), that is, before the first `map` and not where the chain copies values of a primitive type and `string` (after a collecting stage, R-13.118, and as a part from `zip`);
- a choice `b ? x : y` or `x ?? y`, if both sides start from `this`;
- with a result `ref T?` also `null`, for example for “not found”.

A static method has no `this` and therefore cannot return a borrow, not even `null`.

A borrow does not start from `this` if it points to a parameter, a variable of the method, a temporary value, a copy or a static constant. A range that arises in the expression itself is a temporary value, too (`return items[1..3][0];`), as with `ref` (R-5.17). The way also ends behind a `shared` reference (V-2): the object there has further holders, and the loan on the receiver does not keep it alive. If `box` is a `shared` field, then `return box.item;`, `return box.get();`, an element from a loop over `box.items` and also `return box;` are therefore errors. To pass the object on, return a copy of the reference (`shared Box`). In a generic class an element of type `T` is a part of the class, even if `T` stands for a `shared` reference; the result is then a borrow on the slot of the reference.

`return mut e;` requires of `e` what a `mut` argument requires (R-5.9, R-8.19): a mutable place, which includes a variable from `ref mut` or `for (mut …)`, but no choice, no `null` and nothing that is only borrowed for reading, which includes a binding of a `case`. If the variable holds a place of a copyable type, the result is this place and not a copy.

The argument is the same as in the calculus: the place to which the result points can be reached from `this` through `own` edges, so the loan on the receiver protects it (Lemma 5.4).

**Write permission of a result (made precise on 15.12.2026).** In the calculus a borrow result has the mode `κ` and is used through a bound variable (`borrow r = p.m(b̄) { … }`). On the surface it can also stand unbound as the root of a path (`k.get().bump()`), and then the same mode decides:

- Under a result `ref T` (`κ = ro`) nothing is writable: no `mut` method (R-5.10), no field and no element as a target (R-5.13), no `mut` argument (R-5.9), no `replace` or `take` (R-5.7), no `ref mut` and no `for (mut …)` (R-5.17). This also holds through fields, elements, `?.`, `(…)`, `as` and for each branch of `b ? x : y` and `x ?? y`. A `shared` reference on the path starts a place of its own, as for variables (V-2): a copy of the reference (`shared Leaf x = s.peek().leaf;`) is writable (V-8). Directly through the result, however, the object behind a `shared` field stays read-only too (`s.peek().leaf.bump();` is an error), and likewise through a `ref` variable (`r.leaf.bump();`; decided on 17.12.2026). If `T` itself stands for `shared C` (`Holder<shared Box> h`), `h.get()` returns the reference: its slot stays read-only (`replace(mut h.get(), b)` and an argument `mut h.get()` for a parameter `mut shared Box` are errors), but the object behind it is a place of its own, as behind a `shared` variable: `h.get().bump();`, `h.get().n = 5;`, `f(mut h.get())` for a parameter `mut Box` and `ref mut Box b = mut h.get();` are allowed (F-33, decided on 27.12.2026).
- Under a result `ref mut T` (`κ = mut`) and under a result of type `shared T` everything is writable that would be writable under a variable of that kind; only the call itself is no assignment target (R-8.19). `replace(mut k.at(), e)` and `take(mut k.at())` replace the value of a result `ref mut T` if `T` is copyable (V-3); for a vector, an object or a function value this is an error (R-8.19; decided on 23.12.2026). A tuple element under it is a target, like a field (`m.at(1).0 = 5;`; decided on 17.12.2026).
- `ref` binds a result `ref T` or `ref mut T`, `ref mut` only a result `ref mut T` or the object behind a result `ref T` whose `T` stands for `shared C` (made precise on 17.12.2026 and on 27.12.2026, F-33), each also every place below it made of fields, elements and tuple elements (`ref mut i64 a = mut m.at(1).0;`, `ref mut i64 b = mut m.at(1).id;`, `ref i64 c = k.items()[0];`), also behind a further such result (`r.top().get().ns[1]`). This is the same as binding the result and then the place below it (table in Section 7); a `?.` on the path makes it no place for `ref mut`, as with variables; `ref` binds it for reading, and the variable is then a borrow or `null` (Chapter 8, R-8.16). The loan applies to the receiver `p` up to the end of the block; if `p` is a `shared` object, its lock is held for as long (V-1), from the binding on and not already for the call. If the borrow starts from a temporary value (`ref B x = k.other().get();`), binding it is an error: the temporary value is released at the end of the statement (V-7). The same holds for a place below a temporary value (`ref i64 w = Box::make().ns[0];`), unless a value of type `shared T` lies on the path, such as a result of type `shared T` (`ref i64 w = s.both().id;`) or a `shared` field: then `ref` binds for reading, with and without `?.` or `as` (F-16, decided on 20.12.2026), and the runtime holds the last `shared` reference until the end of the block and locks the object behind it as below a `shared` variable (R-5.17/g). `ref mut` does not bind there (`ref mut i64 w = mut s.both().id;`): the result is a value, not a borrow, and is bound to a variable first for that (`shared Box b = s.both();`). A choice is a value of type `shared T` in this sense only if every side is shared or `null`. If one side is not, the choice does have the type `shared T` (R-8.9), but no reference holds the object of that side: with an own `a` and a shared `s`, `ref string[] r = (c ? a : s).items;` is an error, and so are `(c ? new Box() : s).items` and `(n ?? a).items` with `shared Box? n` (F-35, decided on 28.12.2026). If a shared value lies on the path below the choice (`(c ? a : s).k.items` with a `shared` field `k`), the binding holds that one. If there is a `shared` reference on the path below the result, or if the result itself is one, the binding also locks the object behind it until the end of the block and keeps it alive, as below a variable (section “Locks for paths through `shared` references”).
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
- The root is that of the path below the range, also for a range of a range. Behind a result `ref T` it is that of the receiver (R-5.24). For `(b ? v : w)[a..b]`, `b ? v[a..b] : w[a..b]` and `(v ?? w)[a..b]` only the source from which the value comes is locked; statically both are borrowed (changed on 24.12.2026, F-28).
- The lock begins as soon as the value is known, for an argument, a receiver, the source of a loop and a binding alike, with and without a range (changed on 23.12.2026). Arguments are evaluated from left to right (R-8.2), and each locks on its own: `f(k.next(), k.bs)` and `f(mut k.bs[0..k.count()])` run, `f(k.bs, k.next())` throws `BorrowError` if `next` changes the object.
- What stands in the index and in the bounds of a place checks the locks like any other expression, also in an argument and in the source of a loop: whoever writes there (`++`, `replace`, `take`, a `mut` argument, a `mut` method) requires a free object; whoever reads there requires one that nobody has locked for writing. The object of the place itself is free meanwhile (below).
- A built-in method that changes a vector (`push`, `insert`, `pop`, `remove`, `clear`, `sort`, `sortBy`, `append`, `addAll`, `reserve`, `swap`) also requires, after evaluating its arguments, a free object at the `shared` root of its receiver.
- A range without a `shared` root locks and checks nothing; the compiler decides this.

**Locks for paths through `shared` references (decided on 16.12.2026).** A path may go through `shared` fields, elements and results (`h.k.bs`, `ks[0].bs`, `make().bs`, `w.lock()?.bs`). By V-2 the compiler then holds the last `shared` reference on the path in a variable of its own, and this variable is the root of the loan:

- The object in which the borrowed place lies is locked, with the same mode and for the same time as a place with a `shared` variable as its root: a `ref` variable and a local slice until the end of the block, an argument and a receiver for the call, the source of a loop until it ends. It stays alive for as long, even if its field or element gets another reference, in the case of an argument and a receiver until the end of the statement (V-2; made precise on 24.12.2026). A `shared` variable at the start of the path is locked as before; if both are the same object, it is locked once.
- A field of `this` of `shared` type counts as such a reference, as does a choice between `shared` references: `(b ? k : j).bs` locks only the chosen object. With `b ? h.k.bs : g.k.bs` and `x ?? y` the object on the path of the branch that was evaluated is locked, also if the branch starts at a `shared` variable; a branch that does not run holds and locks nothing, and neither does the left side of `x ?? y` if it is `null` (changed on 24.12.2026, F-28).
- Whoever writes to a place behind such a reference (assignment, also as a target `(a, b)`, `++`, `replace`, `take`, a built-in method that changes a vector) requires a free object. Reading a value through a path without borrowing anything (`i64 n = h.k.n;`) does not check the lock, unlike reading through a `shared` variable.
- The locks also hold for whole vectors, without a range: for a result `ref T` (`f(k.get())`), for `b ? x : y` and `x ?? y`, for arguments of a constructor and of a function value, and for the source of a loop.
- Indices and bounds run before the place is determined (Chapter 8, R-8.4). The object before them is free meanwhile; `p.toks[p.advance()]` runs the same with an own and with a shared `p`, and `k.bs[k.clear1()]` ends with `IndexError` if `clear1` empties the vector. Locked is then the object from which the value comes, even if the index has set the variable at the start of the path to another one. The same holds for every further path in the index or in the bounds, for example for `k.ix` in `f(h.vs[k.ix[g(k)..2][0]])`. Only a start that is already fixed stays locked for reading meanwhile: a result `ref T` or `ref mut T` and a choice (changed on 24.12.2026, F-30).
- A vector as the receiver of a built-in method is locked for reading while an argument calls something or the method calls a lambda or a comparison of the elements (`partitionPoint`, `contains`, `indexOf`, `lastIndexOf`). `sort` and `sortBy` lock it for writing during the comparisons. If the method calls code of the program, its argument is locked until it ends as well (`w.contains(h.p)`, `v.sortBy(h.f)`). A built-in method that does neither of these does not lock its receiver, and it does not lock a whole vector or a whole array as an argument. A range as an argument locks its object there too until the method ends, and so does a range further up in the path of the argument: while the object is locked for writing, `string::join(",", h.k.parts)` runs, but `string::join(",", h.k.parts[0..2])` and `string::join(",", h.k.rows[0..1][0].cells)` throw `BorrowError` (made precise on 29.12.2026, F-46). Built-in here means the methods of vectors, arrays, ranges and primitive types and those of `string`; the methods of a class of the standard library (`File::writeBytes`, `Set.addAll`) lock their arguments like methods of the program.
- The same holds for everything that borrows like a call by 4.2 (made precise on 23.12.2026): for the left operand of a comparison of objects while the right one is evaluated, and for both while `equals` or `compareTo` runs; for the first argument of `same` while the second is evaluated; for the source of `copy(h.p)` while a copy constructor runs; and for a function value (`h.f(x)`) until its call ends. A running lambda that replaces or removes itself through another reference therefore throws `BorrowError`.
- In `for (T x : xs)` over elements of type `shared T` the variable `x` borrows the element, like `ref T x = xs[i];`: its object is locked for the pass, for writing with `for (mut T x : mut xs)`. `for (shared T x : xs)` holds a reference of its own and, like any `shared` variable, locks only while something is borrowed from `x`. The same holds for the parts of a decomposition: `D x` borrows the object behind an element of type `shared D`, `shared D x` (also through `var`) holds a reference of its own, in a loop as in a chain (Chapter 8, R-8.23; added on 24.12.2026).
- The static type decides whether a reference is `shared`. Behind a type parameter (`T` with `shared K` as the type argument) nothing is locked, except for `equals`, `compareTo` and `hash` (next item). This holds for a path as well as for a variable, a parameter or a `ref` of type `T` (clarified on 2.1.2027).
- `equals`, `compareTo` and `hash` lock their object even where the static type does not show the reference (laid down on 24.12.2026): If a built-in method (`sort`, `contains`, `indexOf`, `lastIndexOf`), a collection, a chain, the comparison of two tuples or generic code through a constraint (`xs[i].compareTo(x)`, `xs[i] == x` with `T : Comparable<T>`) calls one of them on a reference `shared K`, the object is locked for reading for the duration of the call, and so is the argument. A shared tuple (Chapter 4, R-4.53) is locked while its elements are compared or hashed. An object that is already locked keeps its lock. So whoever changes their own object through another reference in `compareTo` gets `BorrowError` in every case, and no comparison reads a field that it has released itself.

**Locks for `mut` arguments with a primitive type (decided on 16.12.2026).** A `mut` argument with a primitive type or `string` borrows its place like any other `mut` argument. If the place lies in a `shared` object, the object is locked for writing for the duration of the call, whether a method, a constructor, `base(…)` or a function value is called:

- `f(mut k.ns[0], j)` throws `BorrowError` as soon as `f` reads or changes the object through `j`, and so does `f(mut k.ns[0], mut j.ns[1])` if `j` and `k` are the same object. The place thus still exists when the final value is written back.
- `inc(mut k.count)` and every other call that does not touch the object stays allowed. After the call the object is free, also after an exception.
- The same holds for every other copyable value (R-5.26, added on 24.12.2026), also for a reference: `mut shared P` locks not the object behind the reference but the object in which the reference stands. `f(mut k.part)` throws `BorrowError` as soon as `f` replaces the reference through another holder of `k`; otherwise `f` would release the object that it is using.

**Targets of assignments (decided on 16.12.2026, changed on 24.12.2026, F-29).** The target of an assignment borrows and locks nothing while the right-hand side runs: its place is determined only afterwards (Chapter 8, R-8.4), and then the object must be free. If the target starts at a result `ref mut T` or at a choice `b ? x : y` or `x ?? y`, the object there is locked for reading until then. If the right side replaces a `shared` reference on the path (`k.inner.ns[0] = swap(k);`), the value goes into the new object; the old one is released as soon as its last reference disappears.

**Shared values and owning targets (made precise on 16.12.2026).** By V-9 `shared` never becomes `own`. This holds for every expression of type `shared T` or `shared T?`, not only for a variable (R-5.3):

- for a call result (also `m.get(k)`, `w.lock()`, `pop()`, `take`, the result of a function value and of a chain), a field, an element, an element of a tuple and the result of `as` on a `shared` value;
- in every position that owns the value: a declaration with `K`, `own K` or `K?`, an assignment, a field, an element, a vector or tuple literal, the data of an enum variant, a parameter `own K`, `replace`, `return` and the result of a lambda.

Still allowed are a target of type `shared K` or `weak K`, `var` (the variable is then `shared K`), `copy(e)` and lending to a parameter `K` or `mut K` for the duration of the call. A variable of type `K` that in truth holds a `shared` reference would not be the sole owner (I-1), and because the static type decides whether an object is locked, a borrow from it would lock nothing.

In `c ? a : b` and `a ?? b` each side counts on its own: `K x = c ? new K() : make();` is an error at the shared branch, and `h.o` in `shared K x = c ? h.o : k;` is not moved out of its field (V-3). The type of the whole is shared as soon as one side is (R-8.9).

**Borrowed values and shared targets (added on 24.12.2026).** The reverse holds as well: a borrowed value never becomes a shared one. A target of type `shared T` takes over an owned object by moving it (V-9), and an element is not moved out of its collection (R-5.3). If `K` is not copyable, not only `shared K x = ks[0];` is therefore an error over elements of type `K`, but also `for (shared K x : ks)`, a part `shared K x` of a decomposition (R-8.23) and a parameter `(shared K x) => …` of a lambda in a chain (R-13.110). Otherwise the element would have two owners (I-1), `x` and the collection or the chain.

**Downcasts and owning targets (made precise on 16.12.2026).** `e as C` borrows the object unless `e` is `shared`; `as` never passes ownership (Chapter 4, R-4.23). In each of the positions above that owns its value such an expression is an error, also with a target of type `shared C?`. Otherwise the object would have two owners (I-1), and one could release or change it while the other still reads it. A choice with an own side does not count as `shared` here, even if another side is shared: `shared C? x = (b ? a : s) as C;` with an own `a` is an error. No reference counts the object of `a`, and `x` would still read it after `a` has released it. Without `as` every side passes its value (`shared D t = b ? a : s;` moves `a`); `shared C? x = t as C;` is allowed afterwards (decided on 28.12.2026, F-43).

Subtypes: from `C <: D` follow `own C <: own D`, `shared C <: shared D`, `weak C <: weak D`, `ref C <: ref D` and `mut C <: mut D`. The last one is safe because through a `mut` borrow of an object one can only set fields but never replace the whole object. A copyable value can be replaced through the borrow, so there is no subtype for it here (Section 7, “The type at the place”).

## 5. Dynamic semantics

### 5.1 Runtime state

```
Wert       v ::= n | own ℓ | sh ℓ | wk ℓ | ref ℓ | ⊥
Heap       H : ℓ ↦ ⟨C, F, k⟩  oder  †
                F : Feldname ↦ Wert
                k = –                bei Objekten mit eindeutigem Besitzer
                k = ⟨rc, β⟩          bei shared-Objekten; rc ∈ ℕ, β ∈ {frei, lesend(n), schreibend}
Rahmen     E : Variable ↦ Wert
```

`†` marks a released object. The model does not reuse addresses; a real implementation keeps a control block for this as long as `weak` references exist. `⊥` is the value of a moved variable and also serves as its drop flag.

An **error state** is reached when an evaluation accesses an address `ℓ` with `H(ℓ) = †`, releases such an address or reads a place with the value `⊥`. The calculus has no rule for this; the evaluation gets stuck.

`⚡` is the result of a lock conflict (exception `BorrowError`). FCres has no `catch`; `⚡` aborts the evaluation and is a safe result.

### 5.2 Places

`ziel(p)` yields the address of the object at an object place:

- `ziel(x) = ℓ` if `E(x) ∈ {own ℓ, sh ℓ, ref ℓ}` and `H(ℓ) ≠ †`.
- `ziel(p.f) = ℓ'` if `H(ziel(p)).F(f) = own ℓ'` and `H(ℓ') ≠ †`.

`wert(x) = E(x)`, `wert(p.f) = H(ziel(p)).F(f)`.

**Check through shared roots.** If `E(wurzel(p)) = sh ℓ₀`, every access of kind `κ` to `p` checks the lock state `β` of `ℓ₀`: `ro` requires `β ≠ schreibend`, `mut` requires `β = frei`. Otherwise the result is `⚡`. For roots of any other kind there is no check.

**Locking.** `sperre(p, κ)`: if `E(wurzel(p)) = sh ℓ₀`, then after the check `β` is set from `frei` or `lesend(n)` to `lesend(n+1)` (for `ro`), or from `frei` to `schreibend` (for `mut`). `freigabe(p, κ)` undoes this. For other roots both do nothing.

### 5.3 Release

`drop(v)`:

| Value | Effect |
|---|---|
| `n`, `ref ℓ`, `wk ℓ`, `⊥` | nothing |
| `own ℓ` | run the destructor of `ℓ` with `this = ref ℓ`, then `drop` on all fields in reverse order, then `H(ℓ) := †` |
| `sh ℓ` | decrease `rc` by 1; if this makes `rc = 0`: as for `own ℓ` |

While the destructor of a `shared` object runs, `rc = 0`; `upgrade` then fails.

### 5.4 Evaluation

Big-step judgments `H, E ⊢ e ⇓ v ⊣ H', E'` and `H, E ⊢ s̄ ⇓ H', E'`; instead, every rule can yield `⚡`, which is passed on unchanged.

| Rule | Construct | Evaluation |
|---|---|---|
| E-Num | `n` | result `n` |
| E-Copy | `copy p` | for `p = q.f` check read access to `p` (`copy x` reads only the variable, not the object, and checks nothing); `v = wert(p)`; for `v = sh ℓ`, `rc` is incremented by 1 |
| E-Move | `move x` | `v = E(x)`; `E(x) := ⊥` |
| E-New | `new C(ē)` | arguments from left to right to `v̄`; new address `ℓ`; `H(ℓ) := ⟨C, f̄ ↦ v̄, –⟩`; result `own ℓ` |
| E-Share | `share e` | `e ⇓ own ℓ`; `k(ℓ) := ⟨1, frei⟩`; result `sh ℓ` |
| E-Demote | `demote e` | `e ⇓ sh ℓ`; result `wk ℓ`; afterwards `drop(sh ℓ)` |
| E-Replace | `replace(p.f, e)` | evaluate calls and indices in `p` (R-8.4; made precise on 24.12.2026); `e ⇓ v`; check write access to `p.f`; `v_alt = wert(p.f)`; set the field to `v`; result `v_alt` |
| E-Call | `p.m(b̄)` | `sperre(p, μ)`; `ℓ = ziel(p)`; arguments from left to right: expressions to values, `&κ q` to `ref ziel(q)` after `sperre(q, κ)`; choose the method by the class of `H(ℓ)`; new frame `this ↦ ref ℓ, xᵢ ↦ vᵢ`; execute the body, the `return` expression to `v`; `drop` all variables of the frame in reverse order; release all locks of the call in reverse order; result `v` |
| E-Decl | `S x = e;` | `e ⇓ v`; `E(x) := v` |
| E-Assign-Var | `x = e;` | `e ⇓ v`; `v_alt = E(x)`; `E(x) := v`; `drop(v_alt)` |
| E-Assign-Field | `p.f = e;` | `replace(p.f, e) ⇓ v_alt`; `drop(v_alt)` |
| E-Expr | `e;` | `e ⇓ v`; `drop(v)` |
| E-Decompose | `(S̄ x̄) = move y;` | `E(y) = own ℓ`, `H(ℓ) = ⟨D, f̄ ↦ v̄, –⟩` with `D <: C` (C the static class of `y`, n fields); if `D ≠ C`, first the destructors of `D` upwards run with `this ↦ ref ℓ` (C and its base classes have none), then `drop` of the fields after the first n in reverse order (F-14, “release down to C”); `E(xᵢ) := vᵢ` for the first n fields; `E(y) := ⊥`; `H(ℓ) := †` |
| E-If, E-While | | as usual; condition `≠ 0` |
| E-Borrow | `borrow x = &κ p { s̄ }` | `sperre(p, κ)`; `E(x) := ref ziel(p)`; execute the block; `freigabe(p, κ)` |
| E-Borrow-Call | `borrow x = p.m(b̄) { s̄ }` | like E-Call, but the lock `sperre(p, μ)` of the receiver stays until the end of the block; the body ends with `return &κ q`, which is evaluated to `ref ziel(q)`; `E(x) := ref ℓ'`; execute the block; then `freigabe(p, μ)` |
| E-Upgrade | `upgrade x = p { s̄₁ } else { s̄₂ }` | `wert(p) = wk ℓ`; if `H(ℓ) ≠ †` and `rc(ℓ) > 0`: increase `rc` by 1, `E(x) := sh ℓ`, block `s̄₁`, then `drop(E(x))`; otherwise block `s̄₂` |
| E-Block | every block | at the end, all variables declared in the block and the locks of its bindings together in reverse order of declaration: `drop` (nothing for `⊥`) or release the lock (made precise on 24.12.2026) |

An assignment first puts in the new value and then releases the old one. A destructor that runs in the process therefore never sees an object with a field that has just been released.

## 6. Safety

### 6.1 Theorems

**Theorem 5.1 (memory safety).** If an FCres program is well-typed, its evaluation reaches no error state. It yields a result, ends with `⚡` or runs forever.

Consequences: no object is used after its release (no use-after-free), none is released twice (no double free), and the destructor of every object runs at most once.

**Theorem 5.2 (iterators).** As long as a borrow on an object exists, no object that can be reached from it over `own` edges is released. For vectors (Section 7) this means: during an iteration, or as long as a slice exists, the vector neither grows nor shrinks.

**Theorem 5.3 (no runtime check without shared).** If a well-typed program contains no types `shared C` and `weak C`, `⚡` does not occur.

Theorem 5.3 follows directly from the fact that only accesses through `shared` roots are checked.

The guarantee does not include that every object is released: cycles of `shared` references or of handles of `cres.sync` (R-12.11, R-16.4) are never released (a leak, but not an error).

### 6.2 Proof sketch

The proof shows that the following invariants are preserved by every step. It is only sketched here; it is machine-checked in Lean 4 (status at the end of this section). The executable model (Section 10) checks I-1, I-2, I-4 and I-5 after every statement.

- **I-1 Unique ownership.** For every live object `ℓ` with `k = –` there is exactly one value `own ℓ`, either in a frame or in a field of a live object. For every live `shared` object there is no value `own ℓ`, and `rc(ℓ)` is the number of values `sh ℓ` in frames, intermediate values and live fields. The fields of an object whose release is in progress do not count (see below). The proof needs only the lower bound for `rc(ℓ)`, because a counter that is too high is a leak and not an error; the model checks equality.
- **I-2 Live owners.** Every value `own ℓ` or `sh ℓ` in a frame or in a live field refers to a live object.
- **I-3 Agreement of Γ and E.** If `Γ(x) = (τ, ●)` holds statically, then `E(x) ≠ ⊥`.
- **I-4 Justified borrows.** Every value `ref ℓ` in a frame goes back to an active loan `(κ, p)` in a frame below it, with `ziel(p) = ℓ` at the time of the borrow.
- **I-5 Locked objects are alive.** If `β(ℓ) ≠ frei`, then a `shared` variable under a loan of a frame holds the object: the lock belongs to that loan (borrow block, argument or receiver of a call), and while it exists the variable can be neither overwritten nor moved. Thus `rc(ℓ) ≥ 1`.

The core of the proof is:

**Lemma 5.4 (path stability).** As long as a loan `(κ, p)` is active in a frame, no ownership edge on the way from `wurzel(p)` to `ziel(p)` and no ownership edge below `ziel(p)` changes, except through the borrow itself if `κ = mut`.

Reasons, by the kind of the root of `p`:

- *Local `own` variable:* by I-1, no other frame reaches the objects on the way, except through borrows that the same frame has given out. All these borrows are compatible with the loan because of `erlaubt_L`, and in the frame itself `erlaubt_L` forbids every write, every move and every contradicting borrow.
- *Borrow variable (`this`, parameter, borrow block):* as above, and for the way up to `ziel(wurzel(p))` the lemma holds by induction for the loan in the calling frame.
- *`shared` variable:* other frames can reach the object through `shared` references of their own. But every access through a `shared` root checks the lock state (5.2), and the loan holds a matching lock. A `mut` loan excludes every access by others, a `ro` loan every write by others. Because of I-5, the counter cannot drop to 0 during the loan.

Destructors are ordinary calls here: a destructor receives only `this` and reaches its own object in no other way, because the owner has already given it up (I-1), or because `rc = 0` and `upgrade` fails.

**Objects being released.** `drop` reads the fields of an object and releases them while the cell is still live and still holds the values. A count over all live fields would count these values twice, and after the cascade they would point to `†`. In a big-step evaluation I-1 therefore holds only if the fields of an object being released do not count, like intermediate values: when the release begins, their values `sh ℓ` pass into the outer share (in Lean the set `Z` of objects being released). Because the counter of such an object is 0, nobody changes it from outside; I-2 no longer holds for its fields.

For R-5.25, I-1 is preserved: the values of the fields pass from the released object into the frame, and afterwards every ownership value exists exactly once again; `y` is `⊥` (I-3), and because the class has no destructor, no code sees the empty object. If `y` holds an object of a subclass `D` of `C`, its destructors run on the complete object, and its remaining fields are released before the fields of `C` pass over (F-14); without this step the ownership values in the fields of `D` would be lost (I-1 violated), and a destructor of `D` would never run. This was found during the proof in Lean (M56); until then the model, crescc and cresc lost the fields. A borrow on `y` or a place below it cannot exist because `erlaubt_L(mut, y)` is required (I-4).

From Lemma 5.4, I-2 and I-4 it follows that `ziel(p)` is defined for every checked place. From I-3 it follows that `⊥` is never read. Because `drop(own ℓ)` is called only when the single value `own ℓ` has just been removed from a frame or a field (I-1), nothing is released twice. This gives Theorem 5.1; Theorem 5.2 is Lemma 5.4 for the loan of the iteration or of the slice.

**Status of the Lean 4 proof (M56 and M57, 18.12.2026).** `fr-model/lean/` contains FCres as Lean definitions (syntax, typing rules, checker, evaluation with fuel), written from this chapter alone, and the proofs under `FCres/Proof/`. Proven without `sorry`, with no axioms besides `propext`, `Quot.sound` and `Classical.choice` (`python check_proofs.py`):

- `check_sound`: what the Lean checker accepts is well-typed according to the typing rules.
- For every well-typed program (stage C, M57): Theorem 5.1 (`no_stuck`, `safety_shared`: evaluation reaches no error state; `⚡` is a safe outcome), preservation of I-1 to I-4 with counters and locks per statement (`frame_preserved`; `FrameOk` combines the invariants for one frame with its loans, `FrameC` the conditions on the regions, `HeapC` the global invariant with counters and locks), Lemma 5.4 (`path_stability`, also for loans over `shared` roots: the target of every loan stays, and under a `ro` loan no object changes except in counter and lock state), Theorem 5.2 (`borrow_alive`) and I-5 (`lock_held`: if a `shared` object is locked, its counter is positive, and the lock is held by a `shared` variable under a loan of the frame or by a waiting frame).
- Without `share` (`NoShare`) also Theorem 5.3 (`no_bErr`) and `run_ok_or_oof`: evaluation yields a result or needs more fuel. `checked_safe` combines the theorems with `check_sound`.

The proof is an induction over the fuel, for all evaluation functions at once (expressions, arguments, calls, statements, blocks, releases, destructors). Next to the invariant of a frame there is a global one (`HeapOk`): every live `shared` object is the root of a tree of its own over `own` edges, its region; the regions are disjoint from each other and from the trees of frames and intermediate values. `rc(ℓ)` is at least the number of values `sh ℓ` in live fields, in the own frame, in the intermediate values and in the outer share, which sums up the values and locks of the waiting frames and stays the same during an evaluation. `β(ℓ)` agrees exactly with the locks held: those that follow from the loans of the own frame over `shared` roots, and those of the waiting frames. Releasing the own locks at the end of a block therefore restores the old state and never gets stuck. `sh ℓ` and `wk ℓ` have no footprint; that their target is live or allocated follows from the count. A call leaves holes in the caller's frame: the objects behind `mut` arguments and the regions the caller has not locked; the callee may change them as long as `HeapOk` holds. Everything else, in particular everything under a `ro` loan, stays the same cell by cell, except for counter and lock state. I-1 is proven in the stronger form the proof needs (finding of the probe): the `own` edges form disjoint trees whose roots lie in frames and intermediate values (for example the first argument of `new C(e₁, e₂)` while `e₂` is evaluated); this rules out cycles of `own` edges, which “exactly one value `own ℓ`” alone does not. Safety does not need every live object to have an owner; a tree without an owner is a leak, not an error. The proof found two gaps in the specification: F-14 (decomposing an object of a subclass) and F-15 (well-formed class table, Section 3.1). Stage C found no further one; made precise are I-1 (objects being released, lower bound for `rc`) and I-5 (the variable is under a loan).

## 7. Mapping the surface language

| Surface | FCres | Rules |
|---|---|---|
| Local variable `Foo x = e;` | `own C x = e;` | R-5.11 |
| Use of `x` (type `own`) as a value, field value or `own` argument | `move x` | R-5.3 |
| Use of `x` as an argument for a parameter `Foo` | `&ro x` | R-5.9 |
| Argument `mut x` for a parameter `mut Foo` | `&mut x` | R-5.9 |
| Parameter `Foo` / `mut Foo` / `own Foo` / `shared Foo` | `ref C` / `mut C` / `own C` / `shared C` | R-5.20 |
| Method with `mut` after the parameter list | `μ = mut` | R-5.10, R-5.20 |
| `shared Foo s = f;` with `f` of type `own` | `shared C s = share move f;` | R-5.5, V-9 |
| `shared Foo t = s;` with `s` of type `shared` | `shared C t = copy s;` | R-5.2 |
| `weak Foo w = s;` | `weak C w = demote copy s;` | R-5.6 |
| `shared Foo? p = w.lock(); if (p != null) { … }` | `upgrade p = w { … } else { }` | R-5.18, V-6 |
| `this.next.name()` with a `shared` field `next` | `shared C t = copy this.next; t.name();` (auxiliary variable of the compiler, writable only if the path is) | V-2 |
| `this.payload = p;` | `this.payload = move p;` | R-5.13 |
| `Foo alt = replace(mut this.payload, neu);` | `own C alt = replace(this.payload, …);` | R-5.7, V-3 |
| `Foo? alt = take(mut this.cache);` (only for a nullable field) | like `replace(this.cache, null)` | R-5.7, V-3 |
| `copy(a)` | call of the copy method with `&ro a`; result `own C` | R-5.10 |
| `(K k, V v) = e;` with `e` of a class type | `(own K k, own V v) = move y;` where `y` is the local variable or an auxiliary variable for a temporary value; fields in order of declaration, inherited ones first; every field must be visible at that point (R-7.2) | R-5.25 |
| `new Foo(args)` with a constructor | constructor as a method that ends with `new C(…)`; all fields set before that | V-10 |
| `for (Foo f : list) { … }` | `borrow l = &ro list { … borrow f = &ro l[i] { … } … }` | R-5.17 |
| `for (mut Foo f : mut list) { … }` | as above with `&mut` | R-5.17 |
| `Slice<T> s = v[1..3];` (local) | `borrow s = &ro v { Rest des Blocks }` | R-5.17 |
| `ref Foo f = p;` | `borrow f = &ro p { Rest des Blocks }` | R-5.17 |
| `ref mut Foo g = mut p;` | `borrow g = &mut p { Rest des Blocks }` | R-5.17 |
| `switch (p) { case V(b): S … }` with a binding `b` that is a borrow | for this branch `borrow g = &ro p { S }`; `b` is a place under `g` (chapter 8, R-8.24; F-24) | R-5.17 |
| Method `ref V get(K k)` / `ref mut V at(K k) mut` | `brw(ro, V) get(…) ro` / `brw(mut, V) at(…) mut`; body ends with `return this…;` or `return mut this…;`; what else starts from `this` is described in 4.4 | R-5.23 |
| `ref V v = map.get(k);` | `borrow v = map.get(k) { Rest des Blocks }` | R-5.24 |
| `ref mut i64 b = mut s.get().id;` | `borrow t = s.get() { borrow b = &mut t.id { Rest des Blocks } }` | R-5.24, R-5.17 |
| `print(map.get(k).name);` (result not bound) | `borrow tmp = map.get(k) { print(tmp.name); }`: the loan lasts until the end of the statement | R-5.24 |
| Parameter `mut Slice<T> s` | `mut` on the vector | R-5.9 |
| Ordinary lambda as an argument | every captured variable is borrowed for the duration of the call, for reading or mutably, depending on the body | R-5.9, R-5.10 |
| `own` Lambda | `new Closure(…)` with one field per capture: primitive values and `shared` copied, `own` moved | R-5.4 |
| `shared (Box, i64) s = t;`, `shared Func<…> f = own …;`, `shared Shape e = …;` (shared value, Chapter 4, R-4.53) | `shared Cell s = share new Cell(move t);` with a class `Cell` with one field `v` for the value; `s.i`, the call, `switch` and decomposition read `s.v`, `s.i = e;` writes `s.v.i` | R-5.5, V-9 |

**Vectors and indices.** A vector owns its elements as an object owns its fields. `a[i]` is a place with an unknown index: `a[i]` and `a[j]` always count as overlapping, so `swap(mut a[i], mut a[j])` is an error. Accesses out of bounds are a program error (`IndexError`, R-9.2). Elements can be taken out only through `mut` methods such as `pop()` and `remove(i)`, which return `own T`.

**Exceptions.** When unwinding, in the aborted statement first the locks of its calls end, then its finished values that have not been handed to an owner yet, the last created first (Chapter 9, R-9.11; added on 24.12.2026); after that the variables and locks of every block that is left end as at the normal end of a block. Drop flags (`⊥`) prevent double releases. If an exception leaves a destructor, the program ends (V-11).

**Threads.** Only an `own` value whose ownership tree contains no `shared` or `weak` fields can go to another thread, because the reference counter is not atomic. Strings are exempt from this and need an atomic counter. The content of a `Parcel` does not count as part of the ownership tree (R-13.94). Chapter 16 states this as transferable types (R-16.7); threads of a scope may additionally borrow transferable values read-only (R-16.12). The state of a lock (R-16.38 to R-16.45) is owned by the lock; a thread borrows it only for the duration of a lambda call while it holds the lock. That is an ordinary borrow parameter of a lambda, so the calculus needs no new rule for it.

**Primitive borrows and other copyable values.** Parameters such as `mut i32 n` and primitive variables captured mutably by lambdas work like borrows on object places; the calculus leaves them out for simplicity. Nothing changes for safety. Every assignment to such a parameter takes effect at the caller's place, also when the call ends with an exception (R-8.19); the place follows the same rules for overlapping borrows as object places (R-5.10), and a `shared` object in which it lies is locked for writing during the call (section “Locks for `mut` arguments with a primitive type”). In generic code the type argument decides (added on 24.12.2026): if `T` stands for a primitive type or `string`, all of this also holds for a parameter `mut T x`, no matter whether its argument is a variable, a field, an element, a part of a tuple or such a parameter itself. Before a copyable type `shared` changes nothing here either (R-4.52): a parameter `mut shared X` with a copyable `X` behaves like `mut X`, and the object in which the place lies is locked. Since M40 the same holds for every mutable borrow on a primitive value or a `string`: a loop variable in `for (mut T x : mut c)`, a variable `ref mut T x = mut place;` and the result of a method `ref mut T` (`return mut items[i];`, `return mut this.count;`). Such a result is the place, not a copy; it can be bound, passed as a `mut` argument (`f(mut c.at(k))`) or be the element of `for (mut …)` over `MutIterable` (`atMut`). The place lives as long as the loan on the receiver (R-5.23, R-5.24); during that time the receiver can neither grow nor shrink (Theorem 5.2), so the place stays valid. A result `ref T` stays a copy. A call is not an assignment target (R-8.19).

The same holds for every copyable type (R-5.26; decided on 23.12.2026), thus also for `i32?`, an enum without data, `shared T`, `weak T` and tuples of them: a `mut` borrow of such a value is the place where it stands, and assignment, `replace` and `take` replace it there. This holds for a `mut` parameter, a `ref mut` variable, a loop variable with `mut`, a result `ref mut T` and the state of a lock (Chapter 16, R-16.40). `mut shared P` is thus the place of the reference and not the object: after `void set(mut shared P x) { x = new P(); }` and `set(mut a);`, `a` holds a new object, and the old one is not locked for that. Code that wants to change the object asks for `mut P`; then it is locked for the borrow (V-1). Values of every other type (objects, vectors, arrays, function values, enums with data, tuples with such parts) are changed through the borrow, but not replaced (R-5.12, R-8.19). For a type parameter `T` the constraint `Copyable` decides: without it, a value of type `T` cannot be replaced through `mut T`.

**The type at the place (added on 24.12.2026).** What is put in through a `mut` borrow has the type of the borrow and stands at the place afterwards. For a copyable type the place must therefore have exactly the required type, also in `?` and in the form of ownership; this holds for a `mut` argument (R-5.9), `ref mut` (R-5.17), the element type in `for (mut T x : mut c)` (Chapter 8, R-8.23) and `return mut e;` (R-5.23).

- `mut i64` takes no variable of type `i32`: a value that is too large would get in through the borrow. `mut i64?` takes none of type `i64`, `mut shared P?` none of type `shared P`, and `mut weak P` none of type `shared P`. Before a copyable type, `shared` changes nothing (Chapter 4, R-4.52): `mut shared i64` and `mut i64` are the same type.
- An object cannot be replaced. There the required type may be wider: `mut Base` for a place of type `Sub`, `mut P?` for `P`, and `mut P` borrows the object behind a reference `shared P`.
- `mut T?` with a type parameter `T` requires a place of type `T?`, also without the constraint `Copyable`: behind the interface `T` may stand for a copyable type.
- A narrowed variable fits with its narrow and with its declared type. With the declared one its narrowing ends, because the called code can put in `null` (Chapter 6, R-6.11).

**Strings** behave like `int` in the calculus: immutable, copyable, without borrows.

**R-5.26 (Copyable types).** A type is *copyable* if assigning, passing and reading from a field or element yield an independent copy and the original value stays available. Copyable are the primitive types, `string`, enums without data, `shared T` and `weak T` (the copy increments the counter, V-9), and `T?` and tuples whose parts are copyable. A type parameter is copyable if it carries the constraint `Copyable` (R-7.29), from its declaration or from a `where` clause of the method (R-7.30); its values are then copied like those of the actual type argument. Not copyable are owned class and mixin types, enums with data, `T[]`, `T[N]`, `Func<…>` and every type parameter without `Copyable`; their values are moved (R-5.3) or copied explicitly with `copy`. The rule names the set whose values have not been moved so far and changes no program. Whether a value is copied or moved is decided by its type, not by the value (M63): a tuple `(shared Box, i64)` is copied element by element, the counter of every shared part goes up by one, and both tuples share the object, as a variable, parameter, field, element and when captured by an `own` lambda. `copy(t)` does the same: with `copy`, too, `shared` and `weak` parts keep their target (Chapter 7, R-7.11; changed on 24.12.2026). Before a copyable type `shared` changes nothing (Chapter 4, R-4.52); a shared value (R-4.53) arises only where the value would otherwise be moved. Library methods that copy elements (`addAll`, `Map.keys`, `Map.values`, `Set.toVector`, `Set.addAll`) are declared with `where … : Copyable` (R-13.100, R-13.105).

## 8. Limits and possible extensions

- **Returning borrows (V-4).** Implemented in R-5.23 and R-5.24, but only for borrows that start from `this`. Returning borrows on parameters (such as `ref mut T max(mut T a, mut T b)`) would require lifetimes or a rule that says which arguments the loan at the call site covers; this is not part of version 1.
- **Lifetime of named borrows.** A `ref` borrow and a local slice last until the end of the block, not only until their last use. `ref Foo f = list[0]; f.run(); list.push(x);` is therefore an error; put the borrow into a block of its own. A rule “until the last use” (like Rust’s non-lexical lifetimes) would be more convenient, but it requires a data flow analysis and an extension of the calculus.
- **Finer locks.** A `shared` object is locked as a whole; two borrows on different fields of the same `shared` object are therefore an error as soon as at least one of them is mutable. Two reading borrows are compatible, as everywhere (R-5.10).
- **Callbacks to shared objects.** If a `mut` method of a `shared` object calls a method of the same object through a second reference, this throws `BorrowError`. This is the known weakness of this approach (as with `RefCell` in Rust) and the price of V-1.
- **Leaks through cycles** are not prevented; `weak` is the remedy.

## 9. Conformance tests

The test programs are in `conformance/ch05_ownership/`. Programs in `accepted/` must compile, programs in `rejected/` must be rejected with exactly the error named in the header comment, and programs in `runtime/` run and must produce the output named in the header comment. They are checked with `crescc test` and, as a cross-check, `cresc test`.

| Rule | Accepted | Rejected |
|---|---|---|
| R-5.3 Move | `a01_moves.cres` | `n01_use_after_move.cres`, `n10_borrow_in_field.cres` |
| R-5.3 Static constants (R-7.3, R-8.18) | runtime `l166_static_const_copied_and_borrowed.cres` | `n372_static_const_moved_to_variable.cres` to `n377_static_const_part_moved.cres` |
| R-5.7 / R-5.13 Setting a field, `replace`, `take` | `a02_fields.cres` | `n08_move_out_of_field.cres`, `n09_return_field.cres`, `n16_take_non_nullable_field.cres` |
| R-5.9 / R-5.10 Arguments | `a03_borrows.cres` | `n05_duplicate_mut_borrow.cres`, `n06_move_and_borrow_in_call.cres`, `n07_overlapping_receiver.cres` |
| R-5.9 `mut` at built-in functions | `a02_fields.cres` | `n378_take_without_mut.cres`, `n379_replace_without_mut.cres`, `n380_mut_on_built_in_argument.cres` |
| Replacing copyable values through `mut` (R-5.9, R-5.17, R-5.24, R-5.26, R-8.19) | runtime `l168_mut_replaces_copyable_values.cres`, `l169_mut_shared_replaces_the_reference.cres`, `l170_mut_result_survives_destructor.cres`, `l171_mut_object_behind_type_parameter.cres`, `l172_mut_shared_type_parameter.cres`, `l174_mut_place_of_shared_not_locked.cres`, `l167_mut_shared_argument_locks_container.cres`, `l175_mut_shared_argument_locked_in_generic_code.cres`, `l176_mut_shared_argument_locked_for_lambda.cres`, `l199_generic_mut_argument_locks_shared_type_argument.cres` to `l203_generic_mut_element_argument_locks_shared_object.cres`; Chapter 8: `l141_replace_through_method_results.cres`, `l142_for_mut_replaces_copyable_elements.cres`; Chapter 16: `l65_lock_state_copyable_values.cres` | Chapter 8: `n385_replace_vector_in_method_result.cres` to `n390_replace_downcast_result.cres` |
| The type at the place (R-5.9, R-5.17, R-5.23, R-8.23) | `a17_mut_object_of_subtype.cres`; Chapter 6: runtime `l08_mut_narrowed_variable.cres` | `n381_mut_argument_wider_type.cres` to `n388_mut_argument_nullable_type_parameter.cres`, `n417_static_constant_to_mut_of_other_type.cres`, `n418_tuple_element_of_static_to_mut_of_other_type.cres`, `n419_vector_element_of_static_to_mut_of_other_type.cres`; Chapter 6: `n55_mut_nullable_argument_ends_narrowing.cres`, `n56_ref_mut_nullable_ends_narrowing.cres`; Chapter 8: `n384_for_mut_wider_element.cres` |
| R-5.15 If | `a01_moves.cres` | `n02_conditional_move.cres` |
| R-5.16 While | `a01_moves.cres` | `n03_move_in_loop.cres`, `n423_move_before_break_through_finally.cres` |
| R-5.17 Borrow-Block (for, Slice) | `a03_borrows.cres` | `n04_vector_grows_in_loop.cres`, `n11_vector_grows_with_slice.cres` |
| What a call borrows: choice, `as`, comparisons, `same` (4.2) | runtime `l146_copyable_left_operand_keeps_value.cres`, `l147_nullable_primitive_argument_is_copied.cres`, `l148_choice_loans_end_and_spare_others.cres` | `n319_choice_argument_lends_both_sides.cres` to `n338_tuple_literal_left_of_comparison_moves.cres` |
| Write permission | `a03_borrows.cres`, `a12_shared_field_under_ref_result.cres`; runtime `l180_shared_field_written_through_copy.cres` | `n12_write_through_read_only_borrow.cres`, `n196_shared_field_under_ref_result_written.cres`, `n197_shared_field_under_ref_variable_written.cres`, `n394_shared_element_written_through_ref.cres` to `n397_shared_field_written_through_loop_variable.cres`, `n412_field_behind_as_of_shared_parameter.cres`, `n413_element_behind_as_of_shared_parameter.cres`, `n414_safe_access_below_as_borrowed_mut.cres`, `n416_choice_reports_its_first_side.cres`, `n422_element_of_range_above_safe_access_assigned.cres` |
| Overlap for `shared` roots | `a04_shared_weak.cres` | `n13_duplicate_shared_root.cres` |
| Order of release (V-7) | runtime `l181_release_order_of_parts.cres`; after a failed destructor `l185_variable_released_when_temporary_fails.cres`, `l186_parts_released_when_temporary_fails.cres`, `l188_field_value_released_when_temporary_fails.cres`, `l189_lambda_result_released_when_temporary_fails.cres` | – |
| Temporary values and held references until the end of the statement (V-2, R-4.23, 24.12.2026) | runtime `l184_as_keeps_temporary.cres`, `l187_receiver_held_until_statement_ends.cres`, `l191_reference_held_in_heads.cres` | – |
| `shared` reference as an argument of built-in methods (R-5.26, R-13.16, 24.12.2026) | runtime `l183_shared_argument_of_builtin.cres`; Chapter 13: `l299_shared_key_released.cres`, `l300_shared_key_missing_at.cres` | – |
| R-5.5 / R-5.6 / R-5.18 shared, weak | `a04_shared_weak.cres` | `n14_shared_as_own.cres` |
| Lambdas | `a05_lambdas.cres` | `n15_move_out_of_non_own_lambda.cres` |
| V-13 `own` to `weak` | `a04_shared_weak.cres` | `n21_own_to_weak.cres` |
| R-5.25 Decomposing | `a07_destructure.cres`, runtime `l01_destructure.cres`, `l85_destructure_subclass_object.cres` | `n22_destructure_with_destructor.cres`, `n23_destructure_wrong_field_count.cres`, `n24_destructure_borrowed_value.cres`, `n25_destructure_private_fields.cres`, `n26_used_after_destructuring.cres` |
| R-5.26 Copyable types | Chapter 13, runtime `l108_map_keys_values.cres`, `l112_copies_in_generic_body.cres`; chapter 7, runtime `l15_copyable_type_parameter.cres`; runtime `l118_copyable_tuple_with_shared_part.cres` | Chapter 13: `n26_keys_of_owned_keys.cres`, `n30_values_of_enum_with_data.cres`, `n31_keys_of_type_parameter.cres` |
| R-5.26 tuple with a shared part, read through a name for a place (24.12.2026) | runtime `l182_tuple_copied_from_place_name.cres` | – |
| `ref` declaration (R-5.17) | `a06_ref.cres`, `a18_ref_binding_through_as_on_static_constant.cres`; runtime `l179_ref_to_vector_of_shared.cres` | `n392_ref_shared_elements_of_owned_vector.cres`, `n393_vector_of_shared_grown_while_bound.cres`, `n17_ref_lives_to_end_of_block.cres`, `n18_ref_to_temporary.cres`, `n19_mutate_read_only_ref.cres`, `n20_ref_mut_and_direct_access.cres`, `n420_ref_behind_range_of_static_constant.cres`, `n424_as_on_nullable_static_constant.cres` |
| `own` after `ref` (R-5.17, R-8.16, 24.12.2026) | – | `n398_own_after_ref.cres` |
| `ref mut` to a tuple with an owning element (R-5.17, R-4.49, 24.12.2026) | runtime `l177_ref_mut_to_tuple_with_owner.cres` | – |
| Write permission of a result (R-5.9, R-5.10, R-5.13, R-5.17, R-5.24) | `a11_bind_under_result.cres`, `a14_ref_binding_through_safe_access_and_downcast.cres`, runtime `l09_write_through_results.cres`, `l10_borrow_of_shared_result.cres`, `l66_bind_under_result.cres`, `l67_bind_under_shared_result_locked.cres`, `l68_bind_element_under_shared_result_locked.cres`, `l69_bind_through_shared_field_of_result.cres`, `l70_bind_under_shared_result_released.cres`, `l110_ref_through_safe_access_of_shared_result.cres`, `l216_mut_method_on_shared_ref_result.cres`, `l217_borrow_from_mut_method_on_shared_ref_result.cres`, `l222_shared_ref_result_lent_mutably.cres`, `l223_shared_ref_result_bound_mut_locked.cres`, `l220_write_through_shared_element_result.cres` | `n128_field_of_ref_result_bound_mut.cres`, `n129_receiver_read_while_field_bound.cres`, `n421_receiver_changed_while_shared_result_bound_mut.cres`, `n130_vector_grown_while_element_bound.cres`, `n131_field_of_shared_value_result_bound.cres`, `n132_element_of_temporary_bound.cres`, `n133_two_elements_of_result_bound_mut.cres`, `n258_ref_through_safe_access_receiver_changed.cres`, `n259_ref_through_downcast_place_changed.cres`, `n260_ref_through_safe_access_of_temporary.cres`, `n261_ref_binding_of_range_under_result.cres`, `n410_choice_mut_method_lends_receiver.cres`, `n411_borrow_from_mut_method_on_shared_ref_result_moved.cres`, `n36_mut_method_on_ref_result.cres`, `n37_vector_cleared_through_ref_result.cres`, `n38_ref_mut_of_ref_result.cres`, `n39_field_assigned_through_ref_result.cres`, `n40_element_assigned_through_ref_result.cres`, `n41_mut_argument_of_ref_result.cres`, `n42_mut_loop_over_ref_result.cres`, `n43_mut_method_on_first.cres`, `n44_mut_method_on_either_borrow.cres`, `n45_ref_to_value_behind_borrow.cres`, `n46_ref_from_temporary_receiver.cres`, `n47_mut_slice_argument_overlaps_borrow.cres`, `n48_mut_slice_of_readonly_parameter.cres`, `n49_slice_element_assigned_while_borrowed.cres`, `n50_direct_lambda_readonly_argument.cres`, `n415_ref_shared_result_to_mut_shared_argument.cres` |
| Stored result `ref T` (R-5.24, R-5.26) | runtime `l178_borrowed_result_copied_when_stored.cres` | – |
| Receiver read while the result `ref T` of a `mut` method lives (R-5.24; 1.1.2027) | – | `n486_read_while_mut_method_result_lives.cres` |
| Where a returned borrow comes from (R-5.23, V-13.6) | runtime `l158_returned_borrow_of_variable.cres` to `l164_borrow_from_collection_loop.cres`, `l173_return_ref_of_case_binding.cres` | `n339_returned_loop_element_of_parameter.cres` to `n363_returned_copy_of_ref_variable.cres`, `n389_return_mut_of_case_binding.cres`, `n390_return_ref_of_changed_case_binding.cres`, `n391_return_ref_of_changed_text_binding.cres`, `n401_return_ref_of_binding_set_in_loop.cres`; Chapter 9: `n14` to `n16` |
| Local slices (R-5.7, R-5.9, R-5.10, R-5.13, R-5.17, R-8.19) | runtime `l11_local_slice_reads.cres` | `n51_local_slice_element_assigned.cres`, `n52_local_slice_element_increment.cres`, `n53_local_slice_field_assigned.cres`, `n54_local_slice_mut_method.cres`, `n55_local_slice_element_mut_argument.cres`, `n56_local_slice_mut_argument.cres`, `n57_local_slice_element_ref_mut.cres`, `n58_local_slice_mut_loop.cres`, `n59_slice_of_local_slice_assigned.cres`, `n60_nullable_local_slice_assigned.cres`, `n61_local_slice_element_replaced.cres`, `n62_local_slice_tuple_element_assigned.cres`, `n63_local_slice_reassigned.cres`, `n64_local_slice_set_after_declaration.cres`, `n65_local_slice_in_tuple_target.cres`, `n66_own_slice_parameter_assigned.cres`, `n67_local_slice_written_in_lambda.cres`, `n68_const_slice_element_assigned.cres` |
| Local slices: source and duration of the loan (R-5.17, R-5.24, R-10.9) | `a08_slice_positions.cres`; runtime `l12_slice_parameters_and_locals.cres` | `n87_nullable_local_slice_borrows.cres`, `n88_slice_of_temporary.cres`, `n89_slice_of_temporary_field.cres`, `n90_slice_of_conditional_temporary.cres`, `n91_conditional_slice_borrows.cres`, `n92_slice_captured_by_own_lambda.cres`, `n93_slice_of_conditional_argument.cres` |
| Locks for ranges over `shared` objects (R-4.51, R-5.17, R-5.24, V-1) | runtime `l13_shared_range_local.cres`, `l14_shared_range_argument.cres`, `l15_shared_range_loop.cres`, `l16_shared_range_chain.cres`, `l17_shared_range_mut_argument.cres`, `l18_shared_range_path_builtin.cres`, `l19_shared_range_ref_result.cres`, `l20_shared_range_conditional.cres`, `l21_shared_range_constructor.cres`, `l22_shared_range_lambda.cres`, `l23_shared_range_nullable_source.cres`, `l24_shared_range_receiver.cres`, `l25_shared_lock_nested_call.cres`, `l26_shared_range_bound_call.cres`, `l27_shared_range_release.cres`; when the lock begins and what index and bounds may do: `l150_argument_locked_when_evaluated.cres` to `l157_argument_locks_object_of_its_value.cres`, `l224_range_given_to_builtin_locks_object.cres` | – |
| Locks for paths through `shared` references, whole vectors and indices (R-5.17, V-1, V-2) | runtime `l28_shared_path_borrow.cres`, `l29_shared_path_argument.cres`, `l190_shared_field_argument_locked.cres`, `l30_shared_path_loop.cres`, `l31_shared_path_element.cres`, `l32_shared_path_result.cres`, `l33_shared_path_safe_access.cres`, `l34_shared_path_weak.cres`, `l35_shared_path_changed.cres`, `l36_shared_path_assigned.cres`, `l37_shared_path_receiver.cres`, `l38_shared_path_mut_argument.cres`, `l39_shared_path_map.cres`, `l40_shared_path_conditional.cres`, `l41_shared_ref_result_argument.cres`, `l42_shared_conditional_argument.cres`, `l43_shared_constructor_argument.cres`, `l44_shared_lambda_argument.cres`, `l45_shared_builtin_receiver.cres`, `l46_shared_builtin_sort.cres`, `l47_shared_builtin_push_argument.cres`, `l48_shared_index_changes_object.cres`, `l49_shared_index_target_changes_object.cres`, `l50_shared_loop_element.cres`, `l51_shared_loop_element_root.cres`, `l52_shared_path_release.cres`, `l53_shared_increment_locked.cres`, `l54_shared_tuple_target_locked.cres`; comparisons, `same`, `copy`, function values, arguments of built-in methods, nested roots and choices: `l119_comparison_replaces_left_operand.cres` to `l145_operand_locks_end_with_operation.cres`, `l221_builtin_without_callback_locks_nothing.cres`, `l225_receiver_locked_while_argument_constructs.cres`, `l226_receiver_locked_while_argument_copies.cres`, `l230_ref_result_of_shared_field_locked_while_index_runs.cres` | – |
| A choice locks only the source of its value (M65) (R-5.17, R-8.4, V-1, V-2) | runtime `l205_choice_leaves_other_side_free.cres`, `l206_choice_argument_locks_its_source.cres` to `l210_result_locked_during_bound.cres`, `l214_chosen_object_replaced_during_steps.cres`, `l215_null_side_leaves_object_free.cres`, `l227_object_of_default_kept_during_call.cres`, `l228_null_side_of_default_locks_nothing.cres`, `l229_second_arm_locked_while_index_runs.cres`, `l231_null_side_in_index_keeps_start.cres`, `l232_own_shared_result_free_during_index.cres` | `n400_choice_borrows_both_sides.cres` |
| A choice with an own and a shared side: each side counts for itself (R-5.9, R-5.10, R-5.17, R-8.9, V-1, V-2) | runtime `l240_choice_of_own_and_shared_as_argument.cres` to `l245_choice_of_own_and_shared_leaves_other_side_free.cres`; locked: `l246_choice_of_own_and_shared_shared_side_locked.cres` to `l248_choice_of_own_and_shared_mut_receiver_locked.cres`, behind `as` `l253_choice_of_own_and_shared_behind_as_locked.cres`; as the function of a chain stage: `l249_choice_of_own_and_shared_as_chain_function.cres`, `l250_choice_of_own_and_shared_chain_function_locked.cres`; each side holds the reference on its path: `l251_choice_side_holds_its_reference.cres`; with a `shared string` in one side: `l252_shared_string_is_a_value.cres`; kept by the parameter of a function value: `l260_choice_as_argument_of_function_value.cres`, as the first element of a literal: `l261_choice_as_first_element_of_literal.cres` | – |
| `ref` to a place below a choice: only if every side is shared or `null` (R-5.17, R-5.24, R-8.9; F-35) | runtime `l254_ref_below_choice_of_shared_sides.cres` | `n440_ref_below_choice_of_own_and_shared.cres` to `n444_ref_below_nested_choice_with_own_side.cres`, with `?.` and `as` `n445_ref_through_safe_access_below_choice_with_own_side.cres`, `n446_ref_through_downcast_below_choice_with_own_side.cres`, `n447_ref_below_choice_with_narrowed_own_side.cres`, `n448_ref_element_of_choice_of_own_and_shared_tuple.cres` |
| Locks for `equals`, `compareTo` and `hash` behind a type parameter (R-7.26, V-1, V-2, 24.12.2026) | Chapter 13: runtime `l278_sort_locks_compared_objects.cres`, `l279_put_locks_hashed_key.cres`, `l280_sorted_set_locks_compared_objects.cres`, `l281_locks_end_with_comparison.cres`; Chapter 7: runtime `l56_comparison_of_elements_locks_objects.cres`; Chapter 4: runtime `l66_shared_tuple_locked_while_comparing.cres`; Chapter 5: runtime `l265_type_parameter_locks_nothing.cres` (otherwise nothing is locked), `l266_comparison_of_type_parameter_locks.cres` | – |
| `mut` arguments with a primitive type, targets of assignments (R-5.3, R-5.10, R-8.4, R-8.19, V-1) | runtime `l59_mut_primitive_argument_locked.cres`, `l60_mut_string_argument_read_locked.cres`, `l61_mut_primitive_argument_constructor.cres`, `l62_mut_primitive_argument_lambda.cres`, `l63_mut_primitive_argument_released.cres`, `l58_shared_target_cleared_by_value.cres`, `l64_target_result_locked.cres`, `l65_target_choice_locked.cres`, `l235_place_behind_computed_start_lent_to_call.cres`; Chapter 8: `l36` to `l39`, `l215` | `n126_compound_target_moved.cres`, `n127_base_moved_by_index.cres`; Chapter 8: `n71`, `n72` |
| Shared values and owning targets (R-5.3, V-9) | `a09_shared_results.cres`; runtime `l55_shared_branches.cres`, `l56_shared_downcast_locked.cres` | `n94_shared_result_to_variable.cres`, `n95_shared_result_to_own_variable.cres`, `n96_shared_map_value_to_nullable.cres`, `n97_shared_result_assigned.cres`, `n98_shared_field_to_variable.cres`, `n99_shared_element_to_variable.cres`, `n100_shared_result_to_field.cres`, `n101_shared_result_own_argument.cres`, `n102_shared_result_returned.cres`, `n103_shared_result_in_tuple.cres`, `n104_shared_result_in_vector.cres`, `n105_shared_result_pushed.cres`, `n106_shared_result_in_enum_data.cres`, `n107_shared_result_replaced.cres`, `n108_shared_branch_to_variable.cres`, `n109_shared_before_fallback.cres`, `n110_shared_lambda_result.cres`, `n111_shared_downcast_to_variable.cres`, `n112_locked_weak_to_variable.cres`, `n113_own_field_in_shared_conditional.cres`, `n114_taken_shared_field_to_variable.cres`, `n115_shared_chain_result_to_variable.cres` |
| Downcasts and owning targets (R-5.3, R-4.23) | `a10_downcast_borrows.cres`; runtime `l57_downcast_keeps_owner.cres` | `n116_downcast_to_variable.cres`, `n117_downcast_to_var.cres`, `n118_downcast_to_shared_variable.cres`, `n119_downcast_assigned.cres`, `n120_downcast_own_argument.cres`, `n121_downcast_returned.cres`, `n122_downcast_in_branch.cres`, `n123_downcast_from_lambda.cres`, `n124_downcast_of_call_result.cres`, `n125_downcast_element_in_vector.cres` |
| Downcast of a choice with an own side: only borrowed (R-4.23, R-5.3, R-8.9; F-43) | runtime `l256_downcast_of_choice_of_own_and_shared.cres` | `n450_downcast_of_choice_with_own_side.cres` to `n462_downcast_of_choice_with_own_side_before_fallback.cres` |
| Tuple element below a choice as a target: only if every side is shared (R-5.7, R-5.9, R-8.4, R-8.19; F-44) | runtime `l257_tuple_element_below_choice_of_shared_tuples.cres`; locked: `l258_tuple_element_below_choice_locked_during_value.cres`, `l259_tuple_element_below_choice_borrowed.cres` | `n463_element_of_choice_of_own_and_shared_tuple_assigned.cres` to `n471_element_of_choice_with_own_result_assigned.cres` |
| Choice with an own side at a `weak` target: an error (R-4.41, R-8.9, V-6, V-13; F-45) | runtime `l262_weak_from_choice_of_shared_sides.cres` | `n472_weak_from_choice_with_own_side.cres` to `n485_weak_from_coalesce_with_nullable_own_side.cres` |

## 10. Executable model

The directory `fr-model/` contains a type checker and interpreter for FCres (Python, without further packages). It implements the rules from Sections 3 to 5 as literally as possible; the error messages name the rule number. For test programs, `print(e);` and the int operators `+`, `-`, `<` are added. `fr-model/README.md` describes its use and limits; `fr-model/test-report.txt` is the report of an early run (22.11.2026).

### 10.1 Handwritten programs

- 14 programs that are accepted and must produce a fixed result: moves with drop flags, `replace`, disjoint borrows, `shared`/`weak`/`upgrade`, order of release by V-7, lock conflict and several reading locks by V-1, `upgrade` in the destructor, a cycle as a leak, returned borrows (R-5.23, R-5.24), decomposing (R-5.25), also of an object of a subclass (F-14), and the copy of a reference to a locked object (E-Copy).
- 29 programs that must be rejected with a certain rule in a certain line.
- 11 of them are **provably unsafe**: if they are executed without type checking, 10 run into an error state and one ends with `BorrowError`. This shows for the move rule, the union of the `if` branches, the loop rule, the loan check for calls and borrow blocks, the write permission and the returned borrows (only from `this`, loan on the receiver) that they prevent real errors.

### 10.2 Random tests

`fr-model/fuzz.py` creates programs with a fixed class table and random method bodies, destructors and main programs, checks them and executes them while checking the invariants. Since 21.11.2026 the class table contains borrow methods, and the generator produces `borrow x = p.m(…) { … }`.

Run of 24.12.2026, 2000 programs (seeds 0 to 1999):

| | Count |
|---|---|
| accepted | 650 |
| of which ended normally | 406 |
| of which ended with `BorrowError` (allowed, V-1) | 88 |
| of which ran out of the step budget (allowed) | 156 |
| **of which error state or violated invariant** | **0** |
| rejected | 1350, of which 159 really reach an error state when executed |

Among other things, the run covered 171 024 releases, 11 949 locks through `shared` roots, 9 654 borrow calls, and 138 successful and 4 180 failed `upgrade`s. There was no violation of Theorems 5.1 and 5.3 or of “no leak without `shared`”.

### 10.3 Cross-checks

For each cross-check, one rule of the type checker is switched off and the random test is repeated with 600 programs (runs of 24.12.2026):

| Switched off | Violations | Assessment |
|---|---|---|
| Loan check (`erlaubt_L`) | 3 (I-4: borrow of a released object) | rule needed, reached by the random test |
| State ○ after a move | 19 (reading ⊥) | rule needed, reached by the random test |
| Write permission | 1 (I-4) | rule needed, reached by the random test; in addition `n19_write_through_alias.fr` |
| Loan on the receiver in R-5.24 | 1 (I-4) | rule needed, reached by the random test; in addition `n21_receiver_modified.fr` |
| Union in R-5.15 | 0 | the random test does not reach the pattern; shown by `n02_conditional_move.fr` |
| Loop condition in R-5.16 | 1 (reading ⊥) | rule needed, reached by the random test; in addition `n03_move_in_loop.fr` |
| Overlap of whole `shared` roots | 0 | safety does not depend on this rule, the runtime lock catches all cases (see 4.3); without it, `n11_duplicate_shared_root.fr` ends with `BorrowError`. Proven in Lean (M57): Theorem 5.1 also holds for the relation without this rule |

Conversely, the runtime checks are needed, and this too is proven in Lean (M57): without the lock check the well-typed program `a06_shared_conflict.fr` gets stuck, because a lock is set twice and its release no longer fits. Without `rc > 0` at `upgrade`, `a14_upgrade_in_destructor_keeps.fr` gets stuck: the destructor brings back its own object and stores a reference to it, which points to `†` after the release.

That borrows may only start from `this` (R-5.23) cannot be switched off in the random test, because the class table must be well-typed; `n20_borrow_from_parameter.fr` shows it.

### 10.4 Findings

- Building the model showed nothing to correct in the calculus. The type checker and the interpreter could be built from the rules without additional decisions; this also holds for the extension by returned borrows. Two gaps were found only by the proof in Lean (F-14 and F-15, Section 6.2).
- The assumption from 4.3 is confirmed: the static overlap of whole `shared` roots only anticipates runtime conflicts, and safety does not depend on it.
- Gap in the tests: for the union in R-5.15, the evidence in 10.3 depends on one handwritten program; the random generator produces the necessary pattern too rarely. The comparison with the compiler (10.5) reaches it.
- The surface rule V-13.6 (returning a borrow through `ref` variables and loop elements that start from `this`) is not covered by the model, because FCres knows `return` only at the end of a method body. `cres-compiler/combos.py --returns` checks its cases against a model of its own (origin, way, type and kind of the result, 5,589 cases).
- Random tests find errors but do not prove correctness. Theorem 5.1 is proven in Lean, since M57 also for programs with `shared` (Section 6.2).

### 10.5 Comparison with the compiler

`fr-model/compare.py` translates FCres programs back into Cres by the table in Section 7 (`fcres/to_cres.py`) and checks whether `crescc` accepts or rejects them like the model. `move x` for an int, weak or shared variable is a copy on the surface (V-9); the normal form with `copy x` is compared then. Paths through `shared` fields (allowed there by V-2), assignments to parameters without `own` (R-8.19) and unbound returned borrows as a statement have no counterpart on the surface; these programs are counted separately.

Status 24.12.2026: all 41 translatable handwritten programs (14 accepted, 27 rejected) and all 4488 translatable programs out of 5000 random programs (1592 accepted, 2896 rejected) are judged the same; there is no mismatch. As a cross-check, one rule at a time is switched off in the model (as in 10.3); for each of the seven weakenings, the comparison with 300 random programs and the test programs finds mismatches. The first run (21.11.2026, still against `cresc`) is in `fr-model/comparison-report.txt`.

The first comparison found six gaps in `cresc`, which are fixed: the missing `mut` at the argument for a `mut` parameter (R-5.9), replacing the object behind a `mut` parameter (R-8.19, Section 4.4), the missing move of an `own` value to a `shared` or `weak` parameter (V-9), returning a borrow of a `shared` field (R-5.23, V-2), moving a returned borrow (R-5.24), and the order in `x.f = g(x)` (R-5.7). Following V-13, the comparison translates `demote share e` through a helper method that first puts the value into a `shared` variable.

With `--run`, programs that both accept also run in the model and with `crescc run --interp --check-invariants` (checking mode for I-1, I-2, I-4 and I-5). Status 24.12.2026: all 14 handwritten programs and 487 of 488 comparable programs out of 2000 random programs produce the same output including the destructors, or the same end with `BorrowError`; no invariant is violated. The one difference (`seed1070`) is explained: the model does not clean up after a program error, R-9.14 demands it, and in doing so a destructor of the program runs into an endless loop. Addendum 10.12.2026: another difference (`seed118`) was due to the model. For `copy x` of a `shared` variable it checked the lock state of the object, although only the count rises and the object is not read; the implementations do not check there. Since then, E-Copy checks only paths through the object (`copy x.f`).

### 10.6 Third comparison: FCres in Lean 4

`fr-model/lean/` contains FCres a second time, as Lean 4 definitions written from this chapter alone, not from `checker.py`, `interp.py` or the compilers (M56). The program `fcres-lean` judges (`check`) and evaluates (`run`, with fuel and without type checking); `fr-model/compare_lean.py` compares it with the model and, with `--cres`, also the verdict with `crescc` and `cresc`. What is proven about these definitions is in Section 6.2.

Status 18.12.2026 (M57): all 14 accepted and 29 rejected handwritten programs are judged the same, with the same rule and line, and produce the same output unchecked, including the destructors; the 11 unsafe ones get stuck in Lean, one ends with `BorrowError`. Of 10,000 random programs (3,203 accepted, 6,797 rejected) all are judged the same; 7,579 run comparably and with the same result, for the rest the model exhausts its step budget. With `--cres 300`, Lean, `crescc` and `cresc` judge all 314 translatable programs the same (106 accepted, 208 rejected). The cross-checks from 10.3 are proven in Lean (`lean/mutants.py --build`): for each of the seven rules the weakened checker accepts a program that is well-typed under the weakened relation and gets stuck. Since M57 there are three more: Theorem 5.1 holds for the relation without the overlap of whole `shared` roots, and without the lock check or without `rc > 0` at `upgrade` one well-typed program each gets stuck.

Mismatches the comparison found while it was being built are fixed. The proof found two gaps in the calculus (F-14 and F-15, Section 6.2); after F-14 the model, `crescc` and `cresc` were changed (test `l85`).

## 11. Transferability in Lean 4

Whether a value may go to another thread is laid down in Chapter 16 (R-16.7, R-16.8). FCres has no type parameters; so the rule is in a library of its own beside FCres, `fr-model/lean/Transfer/` (M71): as a relation, as a check that answers, and with the proofs that the two fit together. It says nothing about evaluation. “A transferable value allows no data race” is not a theorem here, because FCres has only one thread.

### 11.1 Types and the class table

```
t ::= X | X? | c⟨t₁, …, tₙ⟩ | c⟨t₁, …, tₙ⟩?
c ::= prim | cls | vec | arr n | tup | shared | weak | func | alien
```

`prim` is a primitive type, `cls` a class, a mixin or an enum. `?` is a mark on the type. So there is no double `?`, and `U?? = U?` (R-6.20) holds by itself. A type without type parameters is called closed. A declaration names its type parameters with their constraints, the types above it (base class and mixins) and the types of its fields, for an enum those of its data. `alien` is a class that is not part of the program: it satisfies every constraint that a class can satisfy, and it is not transferable.

### 11.2 The relation

`S ⊢ t → S' ⊢ s` means: a value of the closed type `t` can hold one of the type `s`. `S` contains types that are transferable by assumption.

| Rule | A step leads from `t` to `s` if |
|---|---|
| Part | `t` is a vector, array, tuple or `shared`, and `s` one of its arguments; `S' = S` |
| Field | `s` is the type of a field of `t` or of a base class, with the type arguments substituted; `S' = S` |
| Below | there are a class `d`, a type `h` above it and an allowed choice `σ` of its type parameters, so that `h` with `σ` is the type `t` (without its `?`) and `s` is the type of a field of `d` with `σ`; `S'` also contains `σ(V)` for every type parameter `V : Transferable` that `h` leaves open |

Forbidden are `weak`, a function value, a foreign type and `shared` before a type that is not copyable. A type is **transferable** if no path leads from it to a forbidden type that goes only through types that are not in `S` and not part of one that is. This is the greatest fixpoint of R-16.7, written as unreachability; `greatest` and `transferable_iff` prove that it is one and the greatest.

A choice is allowed if every type satisfies the constraints of its type parameter. If a constraint names another type parameter that `h` leaves open, it is enough that it can be satisfied (R-16.7/g, §24z), and `Transferable` excludes nothing (F-55).

In three places R-16.7 rejects more than the relation:

- For type arguments that grow without end, only the upper part of a type counts, and the rest has to be transferable even if no field uses it (R-16.7/k).
- For an open `T : Transferable`, a class that fixes `T` to a type that is not transferable counts as well (R-16.7/o, F-56).
- An open type parameter without `Transferable` always counts as not transferable (R-16.7/g), in the relation only if its constraints permit such a type. This makes a difference only for `Copyable` beside `Equatable` or `Comparable` of another type; it depends on F-164.

The theorems say nothing about this. That the check rejects there too is shown by examples in Lean and by the comparison (11.6).

### 11.3 The check

`check` computes with placeholders. One stands for a type parameter of the asking method, for one that the type above a class leaves open, or for the rest of a type that is deeper than a limit. It fits every head that its constraints permit. The check collects all types that a value can hold, each once, and rejects as soon as a forbidden one is among them; what the cutting leaves out it checks with all its parts on its own. This is not the procedure of `cresc` or `crescc`; the verdicts are compared.

### 11.4 Theorems

All theorems hold without `sorry` and with no axioms except `propext`, `Quot.sound` and `Classical.choice`.

| Theorem | Statement |
|---|---|
| `match_sound` | Every choice that the check finds for a closed type makes the head this type. If the head fixes all type parameters, it also satisfies their constraints. |
| `match_complete` | Every choice that does so is a special case of one that was found. |
| `transfer_sound` | If the check accepts a type, it is transferable with every allowed choice of its type parameters. This holds for every program, also in generic code and for growing types. |
| `transfer_complete` | It accepts a transferable closed type, with limits that are large enough, if only finitely many types are reachable from it and every class below one of them is determined by it. |
| `transferable_bound_paradox` | If the constraint `Transferable` excluded classes too, the program of F-55 would have no verdict: neither “transferable” nor “not transferable” would satisfy the rule. |

So for `U?` against `X?` there are exactly two choices, `U = X` and `U = X?`; that one of them was missing was CRES-065. The second precondition of `transfer_complete` excludes classes that leave a type parameter open (R-16.7/g). For them a separate procedure proves many rejections one by one (`refute_sound`). `judge` combines this: its yes is always proven, its no with `refuted` as well, and if the type fulfils the preconditions, every verdict is exact (`judge_accepted`, `judge_refuted`, `judge_exact`). For every theorem, `Examples.lean` has a program that fulfils its preconditions.

### 11.5 Cross-checks

Each one weakens the check in one place. Lean proves that the theorem does not hold for the weakened version (`lean/mutants.py --build`).

| Weakened | Theorem that is then false | Program |
|---|---|---|
| only one choice for `U?` | `transfer_sound` | `n47_nullable_argument_base` (CRES-065) |
| without the constraints of the type parameters | `transfer_complete` | `a14_transferable_excluded_by_bound` (CRES-052) |
| a cut rest fits no head instead of every one | `transfer_sound` | after `n43_growing_type_with_shared_part` |
| `Base<shared i32>` counts as `Base<i32>` | `transfer_complete` | `n39_derived_from_base_with_shared_number` |

### 11.6 Comparison

`transfer-lean` reads the programs of `fr-model/transfer` and judges beside the model, `cresc` and `crescc` (`fr-model/compare_lean.py COUNT --transfer`).

Status 2.1.2027: In the comparison over 10,200 programs with 54,545 verdicts, none deviates from another. For 13,265 of the 16,547 closed types that do not grow, the verdict in Lean is proven to be exact; for 4, Lean and the checkers reject only by approximation (§24z). On the 27,342 checked types of the decision table (rule catalog 2.2), Lean and the model agree. As a test of the comparison, it judged the four weakened checks of 11.5 and reported deviations for each.

A reader who knew only the chapters read the relation against R-16.7 twice, without the check and the proofs. After the first time it became stricter in two places: a foreign type also satisfies `Equatable<i32>`, and the constraint of another type parameter does not fix an open one. The model lacked both as well; the checkers and the check in Lean already rejected there. Two more points became the questions F-164 and F-165.
