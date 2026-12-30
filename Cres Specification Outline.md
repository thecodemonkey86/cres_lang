# Cres Specification Outline

[Deutsch](Cres%20Specification%20Outline.de.md)

This document is the overview of the language specification and contains Chapters 2 (Lexical structure) and 3 (Grammar); all other chapters are documents of their own. The grammar is an executable ANTLR4 file, [`cres-grammar/Cres.g4`](cres-grammar/Cres.g4), and is checked by a test run (see Section 3.4). The reasons for each decision are in the [“Cres Design Decisions”](Cres%20Design%20Decisions.md).

## Conventions

- Every normative rule has a number of the form `R-<chapter>.<running number>`, for example `R-5.3`.
- For every rule there are test programs in the conformance test suite: where it makes sense, one that must be accepted and one that must be rejected, otherwise a runtime test (Chapter 14, R-14.6).
- The compiler reports violations as **errors** (the program is not compiled). Where the specification requires it, it also reports **warnings**; they do not prevent compilation (Chapter 8, R-8.1).
- The grammar is written in ANTLR4 notation: `:` definition, `|` alternative, `?` optional, `*` any number of times, `+` at least once, `'...'` terminal.

## Chapter overview

| No. | Chapter | Content | Rules |
|---|---|---|---|
| 1 | [Introduction](Cres%20Introduction.md) | Goals, terms, conformance | `R-1.n` |
| 2 | Lexical structure | Characters, identifiers, keywords, literals, comments | Section 2 of this document |
| 3 | Grammar | Context-free syntax | Section 3 of this document and `Cres.g4` |
| 4 | [Types](Cres%20Types.md) | Basic types, class, array, tuple, function and nullable types, shared values | `R-4.n` |
| 5 | [Ownership and Borrowing](Cres%20Ownership%20Core%20Calculus.md) | Ownership forms, moves, borrows, exclusivity; as a core calculus with inference rules, plus an executable model in `fr-model/` and proofs in Lean | `R-5.n` |
| 6 | [Null Safety](Cres%20Null%20Safety.md) | Nullable types, checks, type narrowing | `R-6.n` |
| 7 | [Classes, Mixins, Type Parameters](Cres%20Classes%20and%20Generics.md) | Members, inheritance, import, constraints | `R-7.n` |
| 8 | [Statements and Expressions](Cres%20Statements%20and%20Expressions.md) | Semantics, order of evaluation, operators | `R-8.n` |
| 9 | [Exceptions](Cres%20Exceptions.md) | Throwing, catching, unwinding, program errors | `R-9.n` |
| 10 | [Lambdas](Cres%20Lambdas.md) | Capture by borrow and by value, function types | `R-10.n` |
| 11 | [Packages and Projects](Cres%20Packages%20and%20Projects.md) | `package`, `using`, `export`, project file, dependencies, central registry, conditional compilation | `R-11.n` |
| 12 | [Execution Model](Cres%20Execution%20Model.md) | Debug and release mode, permitted differences, start and end of a program | `R-12.n` |
| 13 | [Standard Library](Cres%20Standard%20Library.md) | `string`, arrays, exceptions and `Func`; collections, chains, math, text, files, processes, time, network, TLS | `R-13.n` |
| 14 | [Conformance Tests](Cres%20Conformance%20Tests.md) | Structure of the test suite, mapping to rules | `R-14.n` |
| 15 | [C Interop](Cres%20C%20Interop.md) | `extern` classes, handles, types across the boundary, callbacks, safety boundary | `R-15.n` |
| 16 | [Threads](Cres%20Threads.md) | `cres.sync`: threads, scopes, transfer between threads, channels, order, thread pools, time limits, shared state | `R-16.n` |

Four documents without a chapter number belong to them: [“Cres Tools”](Cres%20Tools.md) with the rules `T-x.y`, the [“Cres Rule Catalog”](Cres%20Rule%20Catalog.md) with single statements `R-x.y/a` and invariants `INV-n`, the [“Cres Design Decisions”](Cres%20Design%20Decisions.md) with the proposals `V-x.y` and questions `F-n`, and the [“Cres Implementation Plan”](Cres%20Implementation%20Plan.md) with the milestones and the state of the implementation.

## 2. Lexical structure

- Source text is UTF-8. A byte order mark (BOM, U+FEFF) at the beginning of the file is skipped (added on 24.12.2026).
- Whitespace is the space, the tab, CR and LF. Any other space character of Unicode, including the no-break space, is a syntax error outside comments and literals (added on 24.12.2026).
- Comments: `// to the end of the line` and `/* ... */`. Block comments do not nest; the first `*/` ends them. A line ends with LF or CR LF. A single CR ends a `//` comment but does not count as the end of a line (added on 24.12.2026).
- Identifiers: a letter or `_`, followed by letters, digits or `_`. Letters here are only `A` to `Z` and `a` to `z`; others appear only in comments and in character and string literals.
- Floating-point numbers need a digit before and after the point (`0.5`, not `.5`). An exponent may follow: `e` or `E`, an optional sign `+` or `-`, then digits (`1.0e10`, `1.0e+10`, `2.5E-3`). Without a point there is no exponent: `1e10` is a syntax error. After `.` or `?.`, a sequence of digits is always an integer, even with whitespace or a comment in between: `t.0.1` and `t. 0.1` are two element accesses each (R-4.49). There is no exponent there: `t.0.1e5` is a syntax error (made precise on 24.12.2026).
- Integers are decimal, or hexadecimal with the prefix `0x` (`0xFF`, not `0XFF`). Leading zeros are allowed and change nothing: `0777` is 777.
- Escape sequences in string and character literals: `\n`, `\t`, `\r`, `\0`, `\\`, `\"`, `\'`, `\u` with exactly four hexadecimal digits (`\u00E9`) and `\u{…}` with one to six hexadecimal digits (`\u{1F600}`). The code point is at most `10FFFF` and not a surrogate (`D800` to `DFFF`). Any other sequence after `\`, including `\` before a line break, is a syntax error.
- Digits may be separated by `_` (`1_000_000`, `0xFF_FF`), also by several in a row (`1__0`), but not at the beginning or end of a sequence of digits. There are no type suffixes.
- `..` is a token of its own for ranges. `1..3` is read as `1`, `..`, `3`, not as a floating-point number.
- There are no tokens `<<` and `>>`. Shift operators consist of two consecutive `<` or `>`, so that `List<List<i32>>` stays readable.
- Interpolated literals (M44): `$"…"` is a string literal with placeholders in `{…}`, such as `$"{name}: {n:5}"`. `{{` and `}}` stand for a single brace, whatever follows: `{{` never starts a placeholder, and `$"{{" + x + $"}}"` contains two literals (made precise on 24.12.2026). The other escapes are those of ordinary literals; a line break in the literal is a syntax error, also after `\`. A placeholder contains an expression, which may include characters, strings and further interpolated literals; brackets `()`, `[]` and `{}` are counted, and the placeholder ends at the matching `}`. A single `:` (not part of `::`) outside brackets starts a format specifier (Chapter 13, R-13.115); a conditional expression `a ? b : c` must therefore be in parentheses, otherwise it is a syntax error. An empty placeholder, a comment in a placeholder and a single `}` outside a placeholder are syntax errors (comment added on 24.12.2026). `$""` and literals without placeholders are allowed. The meaning is governed by Chapter 8, R-8.29.

Reserved words:

```
abstract as base bool break byte case cast catch char class const
constructor continue copy default destructor discard do else enum export extern f32 f64 false
finally for i8 i16 i32 i64 if import mixin mut new nodiscard null override own package
private protected public ref return shared static string switch this throw
true try ui8 ui16 ui32 ui64 using var virtual void weak while
```

`main` is not reserved and may also be used as a name. The same holds for `where` and `handle`: `where` is a keyword only after the parameter list of a method (R-7.30), `handle` only after `extern("…")` (V-15.1).

Conditional compilation: a line whose first character after whitespace is a `#` is a directive (`#if condition`, `#elif condition`, `#else`, `#endif`), also in a block comment. Conditions consist of symbols, `true`, `false`, `!`, `&&`, `||` and parentheses; `&&` binds more tightly than `||`. Directives are evaluated before parsing; the lines of inactive branches are skipped and not checked, except for the directives in them. Any other directive is an error, `#define` too. The details are governed by Chapter 11, R-11.23 to R-11.25.

## 3. Grammar

Normative are the grammar `Cres.g4` and this chapter (R-1.1). The section records what was laid down during the implementation beyond the design decisions.

### 3.1 Provisions from the implementation

1. **Expression statements.** Only three forms are allowed as a statement: an assignment, `++`/`--`, and an expression that ends with a call. `a + b;`, `foo;` and `new Foo();` are errors. Assignments exist only as statements and in the `for` header, not inside expressions (`x = y = 0;` is a syntax error); `++`/`--` may also stand in expressions.
2. **Assignment target.** To the left of `=` stands a name, an access to a field (`a.f`), an element (`v[i]`) or a tuple element (`t.0`), or a tuple of targets, also nested (`((x, y), z) = e;`), not an arithmetic expression (Chapter 8, R-8.19).
3. **Lambdas.** A lambda stands at expression level; its body reaches to the end of the surrounding expression. As an operand or for a direct call it must be put in parentheses: `((i32 a) => a)(3)`.
4. **Case labels.** Allowed are literals, names of constants or enum variants, and variants with bindings such as `Circle(r)`. A minus sign stands only before a number (`case -1:`), and an interpolated literal is not a label, not even without placeholders (made precise on 24.12.2026). Arbitrary expressions are not allowed.
5. **One variable per declaration.** There is no `i32 a, b;`. Several variables are introduced with a tuple declaration, also in the `for` header: `for ((i32 i, i32 j) = (0, n); i < j; i++, j--)`.
6. **`else`** belongs to the nearest `if`.
7. **Enums** may have a comma after the last variant.
8. **Copy.** `copy(a)` is an expression of its own; `a.copy()` is an error.
9. **Static access with `::`.** Static methods, constants and enum variants are accessed with `::`: `Math::max(a, b)`, `Shape::PI`, `Color::Red`, `List<Foo>::create()`, `my.pkg.Registry<Foo>::count()`. In expressions, type arguments stand only directly before `::`; `x = List<Foo>(a);` remains a comparison. Case labels and array sizes are qualified with `::` too (`case Color::Blue:`, `i32[Limits::N]`); `case Color.Blue:` and `byte[Buffers.SIZE]` are syntax errors.
10. **Generic methods** carry their type parameters after the name: `T max<T : Comparable<T>>(T a, T b)`. No type arguments are written in a call.
11. **Several constraints** are joined with `&`; a comma separates type parameters: `<T : A, B>` declares `T` with the constraint `A` and a second parameter `B`.
12. **`void` as a type argument** is allowed everywhere by the syntax; a later step checks that it stands only in the last position of `Func`.
13. **Fixed arrays.** The size in `T[...]` is an integer literal or a name; expressions such as `i32[2 + 2]` are not allowed. A later step checks whether a name is a constant. That is why `List[Foo] x;` is a fixed array for the syntax.
14. **Ranges** stand only in index brackets: `a[1..3]`, `a[..3]`, `a[1..]`, `a[..]`. `x = 1..3;` is an error.
15. **Slices** have no syntax of their own; `Slice<T>` is an ordinary generic type.
16. **`export`** stands before `class`, `mixin`, `enum` or `extern` (Chapter 15), and before `abstract` for abstract classes: `export abstract class Shape`. It is not allowed on methods, fields, `main` and `using`.

17. **Named borrows** are declared with `ref`: `ref Foo f = list[0];` (read-only) and `ref mut Foo g = mut x.child;` (mutable, `mut` before the type and the initializer). After `ref` and `ref mut`, `shared` or `weak` stands only before a vector or fixed array and then belongs to the elements: `ref shared Foo[] v = x.items;`. Without an initializer, with any other ownership form, with `var`, as a field, as a parameter and in the `for` header, `ref` is a syntax error. A later step checks whether the initializer yields a borrow (R-5.17).

18. **Downcast with `as`.** `e as T` is a binary expression that binds more tightly than comparisons and more loosely than shift operators: `s as Circle != null` is `(s as Circle) != null`, `a + b as Foo` is `(a + b) as Foo`.
19. **Enum values.** A variant carries either data or a value given by an integer literal, which may be negative: `enum Level { Low = 1, Mid, High = 10 }`. Expressions and names of constants as a value are syntax errors.

20. **Constraint `new()`.** A constraint is a type name or `new()` without parameters: `class Pool<T : Comparable<T> & new()>`.
21. **Mixins** contain methods, requirements and `import` declarations, but no fields, constructors or visibility labels.

22. **`discard`** stands before an expression, as a statement of its own: `discard list.pop();`.
23. **`nodiscard`** stands before `static`, `virtual`, `override` or `abstract` of a method and before mixin requirements, not on fields and constructors.

24. **try** has at least one `catch` or one `finally`; `finally` comes after all `catch` clauses.

25. **`mut` in type arguments** is allowed everywhere by the syntax (`Func<mut Foo, void>`); a later step checks that it stands only on parameters of `Func`.

26. **Returning a borrow.** A return type can be `ref T` or `ref mut T` (`ref V? get(K key)`, `ref mut V at(K key) mut`); `return mut e;` returns a mutable borrow.
27. **Static members of primitive types** are accessed with `::` as for classes: `i32::MAX`, `i32::parse(s)`, `string::join(sep, parts)`.

28. **using** names a type (`using a.b.C;`) or gives it another name (`using X = a.b.C;`); `using a.b.*;` is a syntax error.

29. **`own` in types** stands where a value is owned: on parameters, return types, fields, variables, the data of an enum variant, the parts of a tuple type and type arguments. Before a copyable type it changes nothing about the value (R-4.2). Before a loop variable, after `ref` and `as`, in `cast<…>`, next to `mut` and before a part of a destructuring lambda parameter it is a syntax error (decided on 23.12.2026).

### 3.2 Operators

Precedence from loosest to tightest binding:

| Level | Operators | Associativity |
|---|---|---|
| 1 | Lambda `=>` | – |
| 2 | `? :` | right |
| 3 | `??` | right |
| 4 | `\|\|` | left |
| 5 | `&&` | left |
| 6 | `\|` | left |
| 7 | `^` | left |
| 8 | `&` | left |
| 9 | `==` `!=` | left |
| 10 | `<` `>` `<=` `>=` | left |
| 10a | `as` | left |
| 11 | `<<` `>>` | left |
| 12 | `+` `-` | left |
| 13 | `*` `/` `%` | left |
| 14 | Prefix: `!` `~` `-` `++` `--` | right |
| 15 | Postfix: `.` `?.` `()` `[]` `++` `--` | left |

### 3.3 Tested readings

The ambiguities suspected in the draft are resolved as follows. ANTLR reports real ambiguities only for the three rows that say so in the last column.

| Input | Reading | Reason |
|---|---|---|
| `a < b > c;` | Declaration of `c` with the type `a<b>` | A comparison is not a valid statement |
| `x = a < b > (c);` | Comparison | There are no type arguments in expressions |
| `List<List<Foo>> x = ...;` | Declaration | There is no token `>>` |
| `Foo? f = flag ? a : b;` | Declaration with a conditional expression | `Foo? f` is not an expression |
| `a?.b();` | Call with a null check | `?.` is a token of its own; `.5` is not a literal |
| `(i32 a, i32 b) = f();` | Tuple declaration | Type followed by a name |
| `(Box<Foo> a, Box<Bar> b) = f();` | Tuple declaration | Type followed by a name; ANTLR reports the reading as an assignment to a tuple of comparisons as an ambiguity, the declaration takes precedence |
| `(i32, i32) t = f();` | Variable with a tuple type | |
| `(a, b) = f();` | Assignment to existing variables | |
| `f((i32 x) => x + 1, y);` | Lambda with the body `x + 1`, then a second argument | Lambda at expression level |
| `List<Foo>::create();` | Static call | After `>` comes `::`, which cannot be a comparison |
| `x = flag ? Color::Red : Color::Blue;` | Conditional expression with two static accesses | `::` is a token of its own and is never read as two `:` |
| `x = a < b > c.d();` | Comparison | No `.` follows the `>` |
| `x = max < a > (b);` | Comparison | Type arguments are not written in a call |
| `x = a as B<c> > d;` | Comparison of `a as B<c>` with `d` | A type follows `as`, and its type arguments take precedence; ANTLR reports the reading `(a as B) < (c >> d)` as an ambiguity |
| `x = null == s as C ? $"{n}" : "b";` | Conditional expression | If an expression follows `?` after the type, the `?` does not belong to the type; an interpolated literal starts one too |
| `a[N] b;` | Declaration of a fixed array | A name follows the type |
| `a[N] = b;` | Assignment to an element | `=` follows the bracket |
| `if (a) if (b) f(); else g();` | `else` belongs to the inner `if` | `else` belongs to the nearest `if` (3.1, no. 6); ANTLR reports the reading with the outer `if` as an ambiguity |

### 3.4 Test run

The test run `cres-grammar/tools/run_tests.py` reads the files in `cres-grammar/tests` (positive, negative and readings) and all conformance tests with the ANTLR parser and checks the rule coverage (Chapter 14, R-14.6). It runs in the CI and must end without a failure and without an unexpected ambiguity. The parser was generated with antlr-ng 1.0.10 (Python target); the grammar has not been tested with the Java tool of ANTLR. `crescc` and `cresc` read the same conformance tests with their own parsers; `cres-grammar/tools/difftest.py` compares `crescc ast` and ANTLR on changed programs.

Rules that the grammar does not express and that a later checking step must take over:

- An expression statement without an assignment must end with a call, `++` or `--` (already checked in the test run).
- `discard` only before a call; an interpolated literal is not one (Chapter 8, R-8.14).
- The content of a placeholder in an interpolated literal is an expression, followed by at most one format specifier (Section 2).
- `var` and `const` only with an initializer.
- No second `?` after a nullable type, not even with whitespace or a comment in between (`T? ?`; Chapter 4, R-4.39).
- No `mut` before the data of an enum variant (Chapter 4, R-4.29).
- `void` as a type argument only in the last position of `Func`.
- The package name matches the directory of the file.
- The size of a fixed array is a constant that is known at compile time.
- `Slice<T>` never as the type of a field.
- Public members of exported types use only exported types in their signature.
- The packages of a library start with the name of the library.
- At most one `main` in a program.
- The initializer of a `ref` declaration yields a borrow (R-5.17): it is a place or a call with the result `ref T`, not an owned temporary value.
- Before `::` stands a type, before `.` a value or a package name. That is why `Foo.create()` for a static method is an error only at name resolution: `foo.create()` looks the same to the syntax.

### 3.5 Findings

All points that came up during testing are decided (see “Cres Design Decisions”, Section 16). It is accepted on purpose that `a > > b` with a space is read as the shift operator.
