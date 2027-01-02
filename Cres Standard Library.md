# Cres Standard Library (Chapter 13)

[Deutsch](Cres%20Standard%20Library.de.md)

This document is Chapter 13 of the language specification; the “Cres Specification Outline” lists all chapters. It defines the standard library, the packages under `cres` that are shipped with the compiler. Sections 2 to 7 contain the **first cut**: exactly what a compiler for Cres that is written in Cres needs. The extension follows from Section 10 on, one section per package or topic. `cres.regex` (Section 21) and `cres.http` (Section 27) no longer belong to it since 8.12.2026; they are now the external libraries `creslib.regex` and `creslib.http`.

All sections except 8 and 9 are normative (made precise on 24.12.2026). Every normative rule has a number `R-13.n`; the rules are ordered by topic, not by number. The conformance tests are in `conformance/ch13_standard_library/`.

Principles that had to be decided in addition while writing the chapter are in Section 0 (V-13.1 to V-13.12); all of them are accepted. After that the numbering continues with V-13.37, the numbers in between are not used; these decisions on the extension are in the “Cres Design Decisions”.

## 0. Additional decisions (accepted on 21.11.2026)

| No. | Decision |
|---|---|
| V-13.1 | The standard library consists of several packages under the owner `cres`: `cres.core`, `cres.text`, `cres.fmt`, `cres.collections`, `cres.io` and `cres.env` in the first cut, and in the extension `cres.encoding`, `cres.hash`, `cres.iter`, `cres.json`, `cres.math`, `cres.native`, `cres.net`, `cres.process`, `cres.random`, `cres.sync`, `cres.time` and `cres.tls` (list completed on 24.12.2026). They are shipped with the compiler and need no entry in `cres.yaml`. The types of `cres.core` are visible everywhere without `using`; the others are brought in with `using`. |
| V-13.2 | Iteration is deterministic: `Map` and `Set` yield their entries in insertion order, `Dir::list` returns sorted names. So a compiler always produces the same output for the same input. |
| V-13.3 | There is no function that ends the program at once (`exit`). `main` returns the exit code; this way all destructors run. The exception is `Native::exit` in projects with `native: true` (R-13.95). |
| V-13.4 | `print(text)` writes `text` and a line break to the standard output. |
| V-13.5 | Reading access to a missing key returns `null` (`ref V? get(K key)`); mutable access with `at` requires an existing key and otherwise causes a program error (like an index out of bounds). |
| V-13.6 | A borrow method may return every borrow that starts from `this`: also through a `ref` variable, a loop element (for example from a loop over `this.entries`), another borrow call or a choice, and with a result `ref T?` also `null`. This extends R-5.23 in the surface language; the safety argument is the same. Details are in Chapter 5, Section 4.4 (made precise on 23.12.2026). |
| V-13.7 | For types with `Comparable`, `<`, `<=`, `>`, `>=` are allowed and call `compareTo` (extension of Chapter 4, R-4.17, analogous to `==` and `Equatable`). |
| V-13.8 | `File::exists(path)` tells whether there is a regular file at `path`; `Path::absolute(p)` returns the absolute path with `/` as separator, with `.` and `..` resolved purely as text (links in the file system are not followed). A compiler that loads projects needs both. |
| V-13.9 | (accepted on 23.11.2026) Principles of the extension: new packages under `cres` add to the library without changing the first cut (Sections 2 to 7); R-13.2 applies to their version. When porting from other languages, the translation rules in Section 9 apply: no `Optional`/`Result` (`T?`, `try…` and exceptions do that), borrowing before consuming, determinism, and the same behavior in both modes – the library does not rely on the overflow behavior of release mode (R-4.14, R-12.5). Where possible, new packages are written in Cres itself and thus serve as a load test for the compiler in Cres (M6). |
| V-13.10 | (accepted on 23.11.2026) Vector algorithms that can be written in Cres come as static generic methods of a helper class (`Vectors`, Section 11), not as built-in methods on `T[]`. Every implementation has to add a built-in method separately; all of them treat the helper class the same way. What Cres cannot express efficiently (like `sort`) remains a built-in method on `T[]`. Since V-13.73, algorithms that reorder a vector use the built-in method `swap` (R-13.99); in the first version they went through `remove`/`insert` and were therefore quadratic. |
| V-13.11 | (accepted on 23.11.2026) `cres.math` (Section 12) provides `f64` functions. Rounding (`floor`, `ceil`, `trunc`, `round`) and `clamp` are pure Cres source; `sqrt` is built in, because IEEE 754 requires a correctly rounded square root and this cannot be expressed efficiently in Cres (pattern `fail("eingebaut")`, as in `Fmt`). The transcendental functions (`pow`, `exp`, `log`, `sin`, `cos` and others; R-13.37, R-13.41) are built in as well; they depend on the platform and are not bit-identical. |
| V-13.12 | An `IOException` carries the affected path in `path`; its text (`message`) names the path and describes the error. The exact wording of the description, especially the part that comes from the operating system, is not fixed and may differ between implementations and systems. Programs and tests do not evaluate it. (accepted on 23.11.2026) |

## 1. Principles

**R-13.1 (Structure).** The standard library consists of the packages of the first cut (Sections 2 to 7) and those of the extension (from Section 10 on; list in V-13.1). They are under the reserved owner `cres` (Design Decisions, Section 13b); no one else can publish under `cres`. A class of the library that has only static members (such as `Env`, `Dir`, `Process` or `Math`) is a collection of functions: there are no objects of it, `new` and deriving are errors (added on 24.12.2026).

**R-13.2 (Version).** The packages under `cres` belong to the compiler: they are shipped with it and carry its version. As long as that version starts with 0, their interfaces may change without a new major version. The interface is what this specification names, here or in another chapter (`Exception.describe` in Chapter 9, `cres.sync` in Chapter 16); a `public` member in the source of the library that it does not name can be removed at any time (made precise on 24.12.2026 and on 1.1.2027; the first version of this rule named self-compilation as the end of this period, which was reached on 23.11.2026).

**R-13.3 (Methods on built-in types).** Primitive types and `string` have built-in methods and static members; they are listed in Sections 3 and 29 and are called on the value or, with `::`, on the type: `n.toString()`, `i32::parse(s)`, `i64::MAX`.

**R-13.4 (Errors).** The libraries report invalid input that a program has to expect (text that is not a number; a missing file) with exceptions. Where there is a convenient alternative, a `try…` variant returns `null` instead. Violated preconditions (an index, a missing key with `at`) are program errors (Chapter 9). This is the principle; if the rule of a method says something else, that rule applies: `IpAddress::parse` returns `null` (R-13.71), `Fmt::fixed` and `N::parse` with a radix throw an `ArgumentException` for a number that is not allowed (R-13.15, R-13.101; made precise on 1.1.2027).

## 2. cres.core

Visible everywhere without `using` (V-13.1).

### 2.1 Exceptions

**R-13.5.** `Exception` is described in Chapter 9 (R-9.4). In addition there are:

```
export class FormatException : Exception { … }     // invalid text when parsing
export class IOException : Exception {             // errors with files and directories
public:
    string path;
}
export class ArgumentException : Exception { … }   // invalid argument that is not a program error
```

### 2.2 Mixins of the language

**R-13.6 (Equatable).**

```
export mixin Equatable<T> {
    nodiscard bool equals(T other);
}
```

`a == b` and `a != b` call `equals` (Chapter 4, R-4.24). Generic code with `T : Equatable<T>` and the library (`contains`, `indexOf`, `Set`, `Map` and the comparisons of vectors and tuples) call the version that satisfies `Equatable<T>` for their `T`, even if the class imports `Equatable` with other type arguments as well (R-7.22); the same holds for `Comparable` and `Hashable`. Primitive types, `string`, enums without data and tuples whose elements satisfy `Equatable` (Chapter 4, R-4.50) satisfy `Equatable` by themselves.

**R-13.7 (Comparable).**

```
export mixin Comparable<T> {
    import Equatable<T>;
    nodiscard i32 compareTo(T other);          // < 0, 0, > 0
    bool less(T other) { return compareTo(other) < 0; }
}
```

For types with `Comparable`, `<`, `<=`, `>`, `>=` are allowed and call `compareTo` (V-13.7); the right operand is the argument of `compareTo`, and both are borrowed, as with `==` (R-4.24). Number types, `char`, `string`, `byte` and tuples whose elements satisfy `Comparable` (lexicographically, Chapter 4, R-4.50) satisfy `Comparable` by themselves. For `f32` and `f64`, `compareTo` (and `less`) follows one order for all values: NaN after all numbers, two NaN equal, `-0.0` equal to `0.0`; the operators `<`, `<=`, `>`, `>=` keep the IEEE comparison (false with NaN). The sorting stages of a chain (R-13.118) use `compareTo`.

**R-13.8 (Hashable).**

```
export mixin Hashable {
    nodiscard i64 hash();
}
```

Equal objects (`equals`) must have equal hash values. All NaN have the same hash value, and so do `-0.0` and `0.0`, because they are equal as keys (R-13.17; added on 24.12.2026). Primitive types, `string`, enums without data and tuples whose elements satisfy `Hashable` (Chapter 4, R-4.50) satisfy `Hashable` by themselves. Hash values are stable within one run of the program; whether they are the same between runs is left open.

A type that satisfies `Equatable`, `Comparable` or `Hashable` **by itself** meets the constraint of a type parameter; in the generic body, `equals`, `compareTo`, `less` and `hash` can be called on such a value. Elsewhere a value of this type does not have the methods: `s.hash()` with a `string` and `n.compareTo(7)` with an `i64` are errors (R-7.1). Values of primitive types and of `string` are converted to the mixin type, however (R-4.22); tuples and enums without data are not. So if a `hash()` of your own needs the hash value of a text field `name`, write `Hashable h = name; return h.hash();` (made precise on 24.12.2026).

`cres.core` also declares `Copyable`, the built-in constraint for copyable types (R-5.26, R-7.29). It has no methods; it is not satisfied by `import` but by the form of the type.

### 2.3 Iteration

**R-13.9 (Iterable).** Classes become iterable through a **cursor protocol**. The cursor is an ordinary value (for example an `i64` index or a tuple of indices), not a borrow; only `at` returns a borrow of an element, and it starts from `this` (R-5.23), not from the cursor: a `shared` node as cursor can only name a place in `this`, not give out its own element (made precise on 1.1.2027). An iterable class is also the source of a chain (`c.seq()`, R-13.109); a class with `SortedIterable<T, C, K>` additionally offers `seek(K key)`, the cursor of the first element whose key is not smaller than `key`, and is the source of `c.seqFrom(k)` (R-13.122).

```
export mixin Iterable<T, C> {
    nodiscard C begin();
    nodiscard bool done(C cursor);
    nodiscard C next(C cursor);
    ref T at(C cursor);
}

export mixin MutIterable<T, C> {
    import Iterable<T, C>;
    ref mut T atMut(C cursor) mut;
}
```

The mixin implements the following methods in cursor order. The callback borrows each element for reading.

| Method | Behavior | Empty collection |
|---|---|---|
| `any(Func<T, bool> predicate)` | Stops the search at the first match. | `false` |
| `all(Func<T, bool> predicate)` | Stops the check at the first counterexample. | `true` |
| `fold<A>(own A acc, Func<own A, T, A> step)` | Passes the accumulator and the element to `step`. The return value becomes the next accumulator. After the last element `fold` returns the accumulator. | Starting value |
| `U[] mapNotNull<U>(Func<T, U?> transform)` | Calls `transform` once per element and collects all results except `null` in a new vector. Order and duplicates are preserved. | Empty vector |
| `Map<K, i64> countBy<K : Hashable & Equatable<K>>(Func<T, K> keySelector)` | Calls `keySelector` exactly once per element in cursor order. The new map contains, for each distinct key, the number of its occurrences; keys are equal as in every `Map` (R-13.17), so all NaN are one key (corrected on 30.12.2026). When iterating, the keys appear in the order of their first occurrence. | Empty map |

**R-13.10 (for-each over Iterable).** `for (T x : c) S` with `c` of type `Iterable<T, C>` means

```
{
    ref Coll k = c;                                   // c stays borrowed for the whole loop
    for (C cur = k.begin(); !k.done(cur); cur = k.next(cur)) {
        ref T x = k.at(cur);
        S
    }
}
```

`c` can also have the type of a class that imports `Iterable<T, C>`, or that of a type parameter with this constraint (`S : Iterable<T, C>`, R-7.24; added on 24.12.2026). Instead of a collection, `c` can also be a chain (R-13.109) here (R-13.113). `c` may also be a temporary value or a choice (`for (string s : t.split(","))`, `for (i64 x : b ? v : w)`); unlike with the binding `ref Coll k = c;` of R-8.16, the temporary value then lives until the end of the loop and is released after it (made precise on 1.1.2027). `for (mut T x : mut c) S`, on the other hand, requires `MutIterable<T, C>`, borrows `c` mutably and binds `ref mut T x = mut k.atMut(cur);`. `begin`, `done`, `next`, `at` and `atMut` are the methods that satisfy `Iterable<T, C>` or `MutIterable<T, C>`, not overloads of the class with the same name (R-7.22). With a copyable type as `T` (R-5.26), `x` is thus the place that `atMut` returns (Chapter 5, “Primitive borrows”): every assignment to `x` takes effect on the element, also in generic code (R-8.19, R-8.23). `break`, `continue` and `return` in `S` work as in any loop. During the loop `c` cannot be modified (Chapter 5, Theorem 5.2).

## 3. Built-in methods of primitive types and string

**R-13.11 (Numbers).** For every integer and floating point type `N`:

| Member | Meaning |
|---|---|
| `N::MIN`, `N::MAX` | smallest and largest value (for floating point: the smallest and the largest finite value, `N::MIN` is `-N::MAX`) |
| `n.toString()` | decimal representation; for floating point the shortest one that gives exactly `n` when it is read back (below) |
| `N::parse(string s)` | reads a number written like a literal (Chapter 2), without the separator `_`; throws `FormatException` if `s` is not a valid number or does not fit into `N` |
| `N::tryParse(string s)` | like `parse`, but returns `N?` (`null` instead of an exception) |
| `n.abs()`, `a.min(b)`, `a.max(b)` | absolute value, minimum, maximum; for `i8`, `i16`, `i32` and `i64`, the absolute value of `N::MIN` does not fit in `N`, and `abs` is an overflow there (Chapter 4, R-4.14). For the unsigned types it is 0, for floating point `N::MAX` (made precise on 28.12.2026) |

`parse` reads the whole text, without white space: an optional `-` (no `+`), then for integer types decimal digits or `0x` and hexadecimal digits; for floating point types also a floating point literal (digits, point, digits, optional exponent) and the texts `NaN`, `Infinity` and `-Infinity` that `toString` produces. A NUL character is never part of a number. Floating point text is read with exact rounding (IEEE 754): to the nearest representable number, exactly in the middle between two of them to the one with the even mantissa, directly in `N` and with every digit, however long the text is (made precise on 24.12.2026); a value that is not finite in `N` (`f32::parse("1.0e39")`) does not fit. The message of the `FormatException` contains the whole text `s`.

This determines the text of a floating point number completely (made precise on 24.12.2026): of all decimal numbers that `parse` rounds to `n` in `N`, `toString` takes the one with the fewest digits (not counting zeros at the start and at the end), of several the one nearest to `n`, and of two equally near ones the one with the even last digit: `128.100006103515625.toString()` is `"128.10000610351562"`. The text has no exponent, but all the zeros it then needs (`1.0e23` is `"100000000000000000000000"`), at least one digit before the point, and a point only if digits follow it (`2.0` is `"2"`). −0 is `"-0"`; the other texts are `"Infinity"`, `"-Infinity"` and `"NaN"`.

`byte` is not a number type (Chapter 4, R-4.5) but also has `toString()`: the decimal representation of its value from 0 to 255 (added on 24.12.2026).

For floating point types, `a.min(b)` and `a.max(b)` are NaN as soon as one of the two values is NaN, in whichever order. If both values are equal, including `0.0` and `-0.0`, the result is the receiver `a` (V-13.101). `min()` and `max()` of a chain work the same way (R-13.112).

For every integer type `N` (`i8`, `i16`, `i32`, `i64` and `ui8`, `ui16`, `ui32`, `ui64`) there are also the instance methods `N? tryAdd(N b)`, `N? trySub(N b)` and `N? tryMul(N b)`. They compute the mathematical sum, difference or product of receiver and argument. If the result is in the closed range from `N::MIN` to `N::MAX`, they return this value, otherwise `null`. This holds in debug and release alike, also for a negative difference of an unsigned type.

**R-13.12 (char).** `c.isLetter()`, `c.isDigit()`, `c.isWhitespace()`, `c.isUpper()`, `c.isLower()` by the properties `Alphabetic`, Nd (decimal digits), `White_Space`, `Uppercase` and `Lowercase` of Unicode 16.0; `c.toUpper()`, `c.toLower()`; `c.toString()`. `toUpper` and `toLower` return one character again, by the simple mapping of Unicode 16.0. It also applies to a character whose full mapping consists of several: `'\u{1F80}'.toUpper()` is `'\u{1F88}'`. Only a character without a simple mapping stays as it is (`'ß'.toUpper()` is `'ß'`). The methods of `string` use the full mapping (R-13.13): `"\u{1F80}".toUpper()` is `"\u{1F08}\u{399}"`, `"ß".toUpper()` is `"SS"` (changed on 24.12.2026, made precise on 28.12.2026). `bool` also has `b.toString()`: `"true"` or `"false"` (M44).

**R-13.13 (string).** Besides `length`, `s[i]`, `byteLength` and `byteAt` (Chapter 4, R-4.19):

| Method | Result |
|---|---|
| `substring(i64 start, i64 end)` | the characters from `start` up to but not including `end` |
| `indexOf(string part)`, `indexOf(string part, i64 start)` | `i64?`, position of the first occurrence or `null`; with `start` the search begins at that position, and the result still counts from the beginning. `start` outside `0..length` is an `IndexError` |
| `startsWith`, `endsWith`, `contains` | `bool` |
| `split(string sep)` | `string[]` |
| `trim()` | `string` without the white space at the start and at the end. White space is every character for which `isWhitespace()` is true (R-13.12), also the no-break space U+00A0, but not U+200B of zero width (decided on 28.12.2026, F-41) |
| `toUpper()`, `toLower()` | `string`; `toUpper` and `toLower` use the full Unicode mapping, so the length can change: `"straße".toUpper()` is `"STRASSE"`, and a `Σ` at the end of a word becomes `ς` |
| `replace(string old, string new)` | `string`, all occurrences replaced, from left to right and without overlap |
| `bytes()` | `byte[]`, the UTF-8 bytes as a copy |
| `string::fromUtf8(Slice<byte> b)` | `string`; throws `FormatException` for invalid UTF-8 |
| `string::join(string sep, Slice<string> parts)` | `string` |
| `toString()` | `string`, the string itself (M44) |

The empty text occurs at every position, before each character and at the end (added on 24.12.2026): `contains("")`, `startsWith("")` and `endsWith("")` are true, `indexOf("")` is 0 and, with `start`, that position, and `"abc".replace("", "-")` is `"-a-b-c-"`. Strings are `Equatable`, `Comparable` and `Hashable`.

## 4. cres.text

**R-13.148 (StringView).** `new StringView(text)` creates an immutable view of a string. The view keeps the shared text alive, even if the original variable is assigned a new value or goes out of scope. `length()`, `charAt(i)`, `indexOf(part)` and `slice(start, end)` count Unicode scalar values, like `string`. The end of a range is exclusive. Invalid ranges and indices lead to an `IndexError`.

`slice`, `trim()`, `trimEnd()` and `split(sep)` return views of the same memory. `trim()` and `trimEnd()` leave out the same white space as for `string` (R-13.13). Empty parts are kept when splitting. The empty separator matches before every character and at the end: `"äb".split("")` yields `["", "ä", "b", ""]` and `"".split("")` yields `["", ""]`; the same holds for `split` on `string`. `startsWith` and `endsWith` check the section directly. `toString()` returns its content as a string of its own.

`splitOnce(sep)` returns a nullable pair `(StringView, StringView)?`. The views cover the text before and after the first match. Further separators remain in the right part. If there is no match, the result is `null`; a match at the end gives an empty right view. The empty separator matches at the beginning.

**R-13.14 (StringBuilder).** Builds a string step by step:

```
export class StringBuilder {
public:
    constructor();
    nodiscard i64 length();                       // number of characters so far
    void append(string s) mut;
    void appendChar(char c) mut;
    void appendLine(string s) mut;                // s and an LF, on every system
    void clear() mut;
    nodiscard string toString();
}
```

A class can derive from `StringBuilder`, and also from `Map` and `Set` (R-13.17, R-13.18). The runtime creates their objects; such a class, even if it derives indirectly, therefore has no fields of its own. Constants, methods, constructors and imports are allowed.

## 5. cres.fmt

**R-13.15.** Helpers for text output that go beyond `toString()`:

| Function | Result |
|---|---|
| `Fmt::padLeft(string s, i64 width)`, `Fmt::padRight(…)` | padded with spaces to `width` characters, on the left or on the right; a text that is already that long stays unchanged, also with a negative `width` |
| `Fmt::hex(i64 n)`, `Fmt::hex(ui32 n)`, `Fmt::hex(ui64 n)` | hexadecimal with lowercase letters, without prefix and without leading zeros, negative values in two's complement with 64 bits. Values of the types `ui8`, `ui16` and `ui32` take the version for `ui32` (R-7.17; added on 24.12.2026). For a literal, its value decides (R-4.7; made precise on 28.12.2026): from 0 to 2147483647 the version for `ui32`, above that up to 9223372036854775807 and for negative ones the version for `i64`, beyond that the one for `ui64`. `Fmt::hex(255)` is `"ff"` |
| `Fmt::fixed(f64 x, i32 digits)` | floating point with exactly `digits` decimal places, without an upper limit; with 0 there is no point. The exact value of `x` is rounded, a value in the middle to the even digit: `Fmt::fixed(0.125, 2)` is `"0.12"`. The sign stays, also before zero (`"-0.00"`); infinite values and NaN are written as by `toString`. A negative `digits` throws an `ArgumentException` (made precise on 24.12.2026) |
| `Fmt::padZero(string digits, i64 width)` | padded on the left with zeros to `width` characters, after a leading `-` or `+`; a text that does not then start with a digit (`NaN`, `Infinity`) is padded with spaces (M44) |
| `Fmt::forceSign(string digits)` | `+` before a text that does not start with `-`; `NaN` stays unchanged (M44) |

## 6. cres.collections

Vectors (`T[]`) are built in. Their methods and the collections `Map` and `Set` are here.

**R-13.16 (Vectors).** For `T[] v`:

| Method | Meaning |
|---|---|
| `push(own T x) mut`, `insert(i64 i, own T x) mut` | append, insert |
| `pop() mut`, `remove(i64 i) mut` | `own T`, removes the last or the `i`-th element |
| `clear() mut` | release all elements |
| `ref T? first()`, `ref T? last()` | borrow of the first or last element, `null` for an empty vector |
| `contains(T x)`, `indexOf(T x)`, `indexOf(T x, i64 start)` | require `T : Equatable<T>` (also `shared P` with `P`, R-4.42); `indexOf` returns `i64?`, with `start` the search begins at that position (`start` outside `0..length`: `IndexError`) |
| `sort() mut` | ascending by `compareTo` (R-13.7, also for NaN), stable; requires `T : Comparable<T>` |
| `sortBy(Func<T, T, i32> cmp) mut` | stable by `cmp` |
| `partitionPoint(Func<T, bool> pred)` | `i64`, the number of elements at the beginning for which `pred` is true; also on `Slice<T>` (added on 24.12.2026). Requires that all elements for which `pred` is true come before the others, and calls `pred` only for logarithmically many; otherwise the result is some number from 0 to `length` |

`pop` and `remove` on an empty vector or with an invalid index are program errors, and so is `insert` with an index outside `0..length`; the value passed to it is released then.

A parameter `T x` of a built-in method is, with `T = shared P`, a reference of its own as in a method of the program (R-5.26) and ends with the call. This also holds for the keys of `Map` and `Set` (`contains`, `get`, `at`, `remove`; added on 24.12.2026).

If a method calls code of the program (`equals`, `compareTo` or its function argument), the vector and the argument are borrowed until it ends, as for every call (Chapter 5, 4.2 and “Locks for paths”). If the elements are references `shared K`, the objects involved are also locked for reading during `equals`, `compareTo` and `hash`; this holds for all collections and chains (added on 24.12.2026).

`sort` and `sortBy` merge from the bottom up: first runs of length 1, then 2, 4 and so on, each time from left to right. Each comparison compares the next element of the left run (receiver of `compareTo`, first argument of `cmp`) with the next element of the right run; the right element is taken only if the result is greater than zero. Both compilers therefore call `compareTo` and `cmp` with the same arguments in the same order, and sorting needs time proportional to `n log n`. If a comparison throws an exception, the vector keeps its previous order.

**R-13.17 (Map).**

```
export class Map<K : Hashable & Equatable<K>, V> {
    import Iterable<Entry<K, V>, i64>;
public:
    constructor();
    nodiscard i64 length();
    nodiscard bool contains(K key);
    ref V? get(K key);                        // null if key is missing (V-13.5)
    ref mut V at(K key) mut;                  // program error (IndexError) if key is missing
    void put(own K key, own V value) mut;     // replaces an existing value (the old one is released)
    V? remove(K key) mut;                     // removes the value and returns it
    void clear() mut;
}

export class Entry<K, V> {
public:
    K key;
    V value;
    constructor(own K key, own V value);
}
```

Entries are traversed in insertion order (V-13.2); `put` with an existing key keeps the position. When the lifetime of the map ends, the entries are released from back to front, with `clear()` from front to back; in every entry the value goes before the key, and so do the arguments of `put` if `hash` or `equals` throws an exception (added on 24.12.2026). A class that derives from `Map` has no fields of its own (R-13.14). If its constructor throws, the entries already put in belong to the finished base part (R-9.13): they are released as at the end of the lifetime, after the destructors of the base classes that were already finished (clarified on 31.12.2026).

Costs with n entries (added on 24.12.2026): `get`, `at(key)`, `contains` and `put` take constant time on average. `remove` searches as fast and then moves at most O(√n) entries in memory on average, wherever the entry stands. `remove` calls `hash` only for the key passed in and `equals` only for keys with the same hash value, in the order of the entries.

The same holds for the other methods with a key (`contains`, `get`, `at(key)`, `put`, `getOrPut`): `hash` runs once per call, for the key passed in, then `equals`, and both happen before any change. If one of them or the factory of `getOrPut` throws an exception, the map stays as it was, and an owned argument already passed in is released. If the hash value of a key changes while it is in the map, or if `equals` is not an equality, that is not a program error: every operation terminates, and every entry is released exactly once; only which keys are found is then unspecified (added on 24.12.2026).

Two keys are equal if `equals` says so. Only for `f32` and `f64`, also as an element of a tuple, the order of `compareTo` (R-13.7) holds instead of the IEEE comparison: all NaN are one key, and so are `-0.0` and `0.0`. This way `get` finds every key again that `put` has stored, and `Map` holds the same keys as `SortedMap`. A class with a floating-point field decides in its own `equals`. `==` and `equals` of two floating-point numbers, and `contains` and `indexOf` of a vector, keep the IEEE comparison (added on 24.12.2026).

`Maps::from<K : Hashable & Equatable<K>, V>(own (K, V)[] entries)` (class `Maps` in `cres.collections`, M45) returns a new map with the pairs of `entries` in their order, by the rule of `put`: a later pair with an equal key replaces the value, and the key keeps the position of its first occurrence. The type arguments follow from the argument. The terminal operation `toMap` of a chain uses it (R-13.112).

`Map` has two methods `at`: its own `at(K key) mut` and, from `Iterable` (R-13.9), `at(i64 cursor)`. Which one a call means is decided by the resolution of R-7.17 from the type of the argument, not from whether the receiver is mutable: for `Map<string, V>`, `m.at(c)` with a cursor `c` yields the entry on a mutable map as well. If `K` itself is `i64`, `m.at(x)` means the key (R-7.17: `at(i64 cursor)` satisfies the requirement of `Iterable` and yields) and requires a mutable map; the entries are then traversed with `for`. If `K` is a number type that converts to `i64` (`i8` to `i32`, `ui8` to `ui32`), `m.at(5)` also means the key, for `K` is the more special type. If `K` is `ui64`, `f32` or `f64`, a literal fits both, and `m.at(5)` is ambiguous (R-7.17); a variable of type `K` or `cast<ui64>(5)` is not (made precise on 1.1.2027).

`at(K key)` is a `mut` method and borrows the map mutably until the statement ends (R-5.23). Two accesses in one statement, such as `m.at("a") + m.at("b")`, are therefore an error (R-5.24); for reading there is `get`, whose result is nullable: `(m.get("a") ?? 0) + (m.get("b") ?? 0)` (made precise on 24.12.2026). With `K = shared P`, a parameter `K key` is a reference of its own that ends with the call (R-13.16).

**R-13.18 (Set).** `Set<T : Hashable & Equatable<T>>` with `add(own T x) mut`, `contains(T x)`, `remove(T x) mut`, `clear() mut`, `length()`; iterable in insertion order and released like `Map` (R-13.17), at the end of its life from back to front, with `clear()` from front to back. If the set already contains an equal element, `add` keeps the existing one in its place and releases the new one at once. `Sets::from<T : Hashable & Equatable<T>>(own T[] items)` (class `Sets` in `cres.collections`) returns a new set with the elements of `items` in their order, by the same rule; the type argument follows from the argument. The terminal operation `toSet` of a chain uses it (R-13.112). A class that derives from `Set` has no fields of its own (R-13.14).

`Set<T>` implements `Equatable<Set<T>>`. Two sets are equal exactly when they contain the same elements, regardless of insertion order.

| Operation | Elements and iteration order of the new set |
|---|---|
| `a.intersect(b)` | All elements of `a` that are also contained in `b`, in the order of `a`. |
| `a.unite(b)` | All elements of `a`, followed by the additional elements of `b` in the order of `b`. |
| `a.subtract(b)` | All elements of `a` that are missing in `b`, in the order of `a`. |

Both operands are kept. Membership can be changed in each set independently. For elements that are equal in both operands, the result keeps the entry of `a`. The elements are copied, so these three methods require `T : Copyable` (R-7.30, `where`), as with `SortedSet` (R-13.121; added on 24.12.2026): a set of owned objects, also in tuples, is the only owner of its elements; a second set cannot use them too. A shared object (`Set<shared K>`, R-4.42, or in a tuple `Set<(shared K, i64)>`) lives until its last entry is removed.

The costs are those of `Map` (R-13.17): `contains` and `add` take constant time on average, `remove` moves at most O(√n) elements in memory on average in addition; only the element passed in is hashed (added on 24.12.2026). The promises about exceptions and equality hold as there: a set holds at most one NaN, and if `hash` or `equals` throws, it stays as it was.

## 7. cres.io and cres.env

`cres.io` contains `File`, `SaveFile`, `Dir`, `DirEntry`, `FileType`, `Path` and `Console`, and also `TextReader` (R-13.31) and the streams of Section 33; `cres.env` contains `Env`, `Os`, `CommandLineParser`, `CommandLineResult` and `ElapsedTimer`.

**R-13.19 (Files).**

```
export class File {
public:
    static own File open(string path);         // throws IOException
    nodiscard string readAllText();            // UTF-8; throws FormatException for invalid UTF-8
    nodiscard byte[] readAllBytes();
    static void writeText(string path, string text);
    static void writeBytes(string path, Slice<byte> data);
    static bool exists(string path);           // is there a regular file? (V-13.8)
    destructor();                              // closes the file
}
```

`writeText` and `writeBytes` create the file or replace its whole content. If writing fails midway, the content afterwards is not specified, and the old one may be lost as well; to avoid that, use `SaveFile`. `writeText` writes exactly the bytes of `text` in UTF-8, and `readAllText` returns the whole content unchanged: on no system does the library translate line ends, and a BOM at the beginning is the character U+FEFF, as with `File::openTextReader` (R-13.146). Each call of `readAllText` and `readAllBytes` reads the file from its beginning to its end at the moment of reading, also after an earlier call and after a `FormatException`.

```
export class SaveFile {
    import ByteWriter;                         // R-13.135
public:
    static own SaveFile open(string path);
    void writeText(string text) mut;
    void writeBytes(Slice<byte> data) mut;
    void commit() mut;
    void cancel() mut;
    destructor();                              // like cancel()
}
```

`SaveFile::open(string path)` starts a write operation in a temporary file of its own in the target directory. `writeText(string text)` appends UTF-8 text, `writeBytes(Slice<byte> data)` appends bytes. Only `commit()` makes the complete content visible at the target path, by an atomic rename. A target file that was missing before also comes into being only then, with the permissions that `File::writeText` would give it; an existing one keeps its permissions on Linux and macOS (added on 24.12.2026).

`cancel()` and the destructor discard an open write operation. This also holds when a block is left by an exception. A write or commit error ends the operation with an `IOException`; an existing target file then keeps its content. Further write or commit attempts on a finished operation also throw an `IOException`. Its `path` is always the path passed to `SaveFile::open`, never that of the temporary file. `cancel()` can be called several times.

A `File` is created only by `File::open`; `new` and deriving are errors. The same holds for `SaveFile` and `SaveFile::open`. `copy` is an error for both as well, and both are transferable (R-16.7). If the file is missing, if `path` is not a regular file or if it cannot be opened for reading, `File::open` itself throws. If reading or writing fails, that is an `IOException` with the path, also in the middle of the file and also if it shows only when the file is closed: no method returns the beginning of a file as if it were the whole, and a method of `File` that writes returns only once the system has accepted everything. A `FileWriter`, in contrast, collects: `flush()` reports an error at the latest, at the release it is lost (R-13.133, R-13.139). A file that the program has open, also through a `TextReader`, `FileReader` or `FileWriter`, can be deleted, renamed and replaced on every system; whoever has it open goes on reading and writing in it (added on 24.12.2026). After deleting and renaming, the name is free again at once, even while the file is open. On Windows this holds on a file system such as NTFS that detaches the name at once; if another program holds on to the file, what R-13.96 says about names still being deleted applies.

**R-13.20 (Directories and paths).** `Dir::list(string path)` returns the names of the entries in sorted order (V-13.2), on every system ascending by `compareTo` of `string`, that is by scalar values: `B` before `a`. `Dir::exists(path)` tells whether there is a directory at `path`. `Dir::create(path)` creates it with all missing parents; an existing directory is no error, but if something else is there or on the way there, it is an `IOException`. If someone else removes `path` or a directory above it in the meantime, `create` tries again, at most 40 times, and waits 25 ms each time while Windows is still deleting the name (R-13.96); if that does not succeed either, it is an `IOException` as well. `Dir::createNew` creates a directory that must not exist yet (R-13.96). `Path::join(a, b)`, `Path::fileName(p)`, `Path::extension(p)`, `Path::parent(p)`, `Path::absolute(p)` (V-13.8). Paths use `/` as the separator; the library converts them on Windows.

A path denotes exactly what its text names, or nothing: the library does not shorten it and does not reinterpret it. Which names mean the same file is up to the system; Windows, for example, ignores dots and spaces at the end of a name and takes `NUL` for a device. With a separator at the end a path names only a directory: `a/` is not the file `a`. Besides `/`, on access `\` is a separator only on Windows; elsewhere the character belongs to the name. A path may be of any length, also on Windows, where otherwise a limit of 260 characters applies. There is nothing at an empty path, at a path with a NUL character and, on Windows, at a path with a colon anywhere but after the drive (it would split off an alternate stream of the file there): `exists` then returns `false`, and any other access to a file or directory throws an `IOException` with this path. Only `Dir::create("")` does nothing, because `""` is the parent path of a name without a separator. The functions of `Path` work on the text alone, accept any and read `\` as a separator on every system; `Path::absolute("")` is the working directory (added on 24.12.2026).

The static methods `join`, `fileName`, `extension` and `parent` work the same on every system and do not simplify the text (added on 24.12.2026):

| Method | Result |
|---|---|
| `Path::join(a, b)` | `a`, `/` and `b`; the `/` is omitted if `a` is empty or already ends with a separator. `b` is always appended, also an absolute one: `join("a", "/b")` is `"a//b"`. If only `b` is empty, the result ends with `/`: `join("a", "")` is `"a/"`, but `join("", "")` is `""` (made precise on 28.12.2026) |
| `Path::fileName(p)` | the part after the last separator, hence `""` if `p` ends with a separator |
| `Path::extension(p)` | the part of `fileName(p)` after its last dot: `"gz"` for `a.tar.gz`. It is `""` if there is no dot, if the dot is at the end or if the only one is at the beginning (`.bashrc`) |
| `Path::parent(p)` | the part before the last separator: `"a"` for `a/b` and `"a/b"` for `a/b/`; `""` if `p` has no separator. A root keeps its separator and is its own parent path: `/a` gives `/`, `C:/Windows` gives `C:/`, `//server/share/a` gives `//server/share/`, and `//server/share` gives itself. Without the second part it is no share: `//server` gives `/` |

`Dir::entries(string path)` returns the direct entries as a `DirEntry[]` in the same order of names as `Dir::list`. Each entry contains `name`, the path `path` with the given directory as its base, and the file type `kind` (`FileType::File`, `Directory`, `Symlink` or `Other`). Symbolic links have the type `Symlink` regardless of their target. An empty directory gives an empty vector. A read error throws an `IOException`. A name that is not text (arbitrary bytes on Linux, a lone surrogate on Windows) contains U+FFFD where it is not; the file cannot be opened under the name returned this way. How many replacement characters there are is not specified. The same holds for the working directory in `Path::absolute` (added on 24.12.2026).

`new Path(text)` creates an immutable path. `toString()` returns its normalized form with `/`. Normalization also accepts backslashes, removes superfluous separators and `.`, and resolves `..` purely as text. Leading `..` are kept in relative paths. An empty path and `new Path()` stand for `.`. Roots follow the rules of the platform, on Windows including drives and UNC shares. A share with both of its parts is a root that `..` does not leave: `new Path("//server/share/../x")` and `Path::absolute` with the same text give `//server/share/x` there, the share alone gives `//server/share/` (added on 24.12.2026).

`Path? relativeTo(Path baseDir)` returns, for a path below `baseDir`, the remaining path components, and `.` for the same path. If the path is outside the base or the roots are different, the result is `null`. The components of the normalized paths are compared; if the rest cannot be named this way, the result is `null` as well (`a` relative to `..`, `../a` relative to `.`). The comparison needs no access to files; it is case-sensitive on every system except for the letter of a drive on Windows. So `new Path("app/src/main.cres").relativeTo(new Path("app"))` gives the path `src/main.cres`.

**R-13.21 (Console).** `print(text)` writes `text` and an LF to the standard output, on every system (V-13.4, V-13.89). `Console::write(text)` writes without an LF, `Console::error(text)` with an LF to the error output. `Console::readLine()` returns `string?` (`null` at the end of the input); the line ends at LF or at the end of the input, a CR directly before the LF is not part of the line, every other CR is kept, also one directly before the end of the input (as with `TextReader`); a BOM at the beginning of the input also stays, as U+FEFF. `Console::read(count)` (added in M20) reads exactly `count` bytes, fewer only at the end of the input, and returns them as text in UTF-8, with invalid bytes replaced by U+FFFD as in `cres.process`; at the end of the input it returns `""`. A negative `count` throws `ArgumentException`. `readLine` and `read` share one buffer, so a program can read a header line by line and then a body of known length, as the Language Server Protocol requires. Before the program waits for input, with `readLine`, `read` or a `ConsoleReader` (R-13.136), also under a wrapper, output written so far with `print` and `Console::write` is visible, and `Console::write` makes its text visible at once, even while another thread waits for input; a program may answer each line before the input ends. If one of the three streams is a console on Windows, all characters arrive regardless of its code page, for output as well as for input; redirected to a file or pipe they are bytes in UTF-8 (added on 24.12.2026).

If the standard output cannot be written, for example because the disk is full, `print` and `Console::write` cause the program error `OutputError` (R-9.2, added on 24.12.2026). An implementation may collect the output of `print`; the error then occurs at a later call, at the latest at the end of the program (R-12.9). The order stays the same (R-12.4): before anything goes to the error output, what went to the standard output earlier has been written. The error occurs once: whatever the program outputs afterwards while cleaning up is lost, and so is what cannot be written while cleaning up after another program error. If nobody reads what the program writes any more (closed pipe), it ends in the same way with exit code 2, but without a message. An error in `Console::error` has no effect, because there is nowhere left to report it; a `ConsoleWriter` reports every error as an `IOException` (R-13.136). If a program is started without one of the three streams, that is no error: whatever it writes there is lost, and the input is at its end.

**R-13.22 (Environment).** `Env::get(string name)` returns `string?`. `Env::os()` returns `Os::Windows`, `Os::Linux` or `Os::MacOS`. There is no `exit` (V-13.3). The class for command lines and the stopwatch in the following paragraphs also belong to this rule.

```
export class CommandLineParser {
public:
    constructor(string command, string description);
    void addPositional(string name) mut;
    void addFlag(string option, string help) mut;
    string helpText();
    CommandLineResult parse(Slice<string> args);
}

export class CommandLineResult {
public:
    bool helpRequested;
    string? error;
    string[] positional;
    bool isSet(string flag);
}

export class ElapsedTimer {
public:
    constructor();
    void start() mut;
    nodiscard i64 elapsed();
    nodiscard i64 restart() mut;
}
```

A `CommandLineResult` comes from `parse`, a `DirEntry` (R-13.20) from `Dir::entries`; a constructor is not part of their interface (R-13.2).

**Command lines in cres.env.** `new CommandLineParser(command, description)` declares a command. `addPositional(name)` adds a mandatory argument, `addFlag("--name", helpText)` a switch without a value. The name of a switch begins with `-` and has at least one more character after it. Any other name, `--`, `-h`, `--help` and one that is already declared throw an `ArgumentException` (added on 24.12.2026). `helpText()` creates the help text from this information.

`parse(Slice<string> args)` expects the arguments after the command name and returns a new `CommandLineResult`. On success, `positional` contains the values in the order of the call, and `isSet("--name")` checks a switch; for one that is not declared it throws an `ArgumentException`. A word that begins with `-` and is longer than one character is a switch, also `-5`; `-` alone is a positional argument. After `--` all further words count as positional arguments. If `-h` or `--help` stands anywhere before it, `helpRequested` is set and `error` is `null`, even if other arguments are wrong (added on 24.12.2026). If an argument is wrong, `error` contains the message. The calling program decides on the output and the exit code.

`new ElapsedTimer()` from `cres.env` starts a monotonic stopwatch. `elapsed()` returns the elapsed time in whole milliseconds as `i64`. `start()` sets the starting point anew. `restart()` returns the duration of the interval that has ended and uses the same measuring point as the start of the next one. Changes of date, time or time zone do not affect the measurement. Intervals below one millisecond give `0`.

## 8. What a compiler in Cres needs of it (not normative)

| Task in the compiler | Library |
|---|---|
| Finding and reading source files | `Dir::list`, `File::open`, `readAllText` |
| Lexer | access to `string`, `char.isLetter()` etc., `i64::parse`, `f64::parse` |
| Symbol and type tables | `Map`, `Set`, `Hashable` |
| Error messages | `StringBuilder`, `toString()`, `Console::error` |
| Writing the generated C code | `SaveFile`, `Fmt` |
| Reading `cres.yaml` | a small parser of its own for the YAML subset that is needed, in the compiler, not in the standard library |

## 9. Extension beyond the first cut (overview, not normative)

Beyond the first cut the library grows in packages under `cres` (V-13.9). This section gives the rules for porting and an overview of the packages. The normative rules on the extension are in the sections from 10 on.

**Translation rules for porting from other languages.** What is copied is not the API but the concept, adapted to Cres:

| Concept in the models | Counterpart in Cres |
|---|---|
| `Option`/`Maybe`/`Optional` (Rust, Swift, Java) | not ported: `T?` with flow analysis (Chapter 6) |
| `Result<T, E>` (Rust) | not ported: exceptions for errors to be expected, `try…` variants return `null` (R-13.4) |
| `into_iter` vs. `iter` (Rust) | methods borrow (`ref`); consuming variants take `own` – the ownership check enforces correctness |
| Lazy iterators / LINQ / Kotlin sequences | chains (Section 30): `c.seq()` with stages and a terminal operation becomes one loop over the cursor protocol at compile time; there are no adapter objects (R-13.109) |
| RAII / `use` / `defer` (C++, Kotlin, Go) | destructors; the pattern is `SaveFile` (R-13.19) |
| APIs that depend on a GC (finalizer queues, cyclic `WeakRef`s) | not ported: there is no garbage collector |
| Determinism | carried through (V-13.2): insertion order, stable sorting, seedable random numbers |

**Packages.** The phase says when a package was planned: A alongside M6 and possible to write in Cres, B after self-compilation, C with the thread library (Chapter 16). All three phases are implemented; what is still open is noted in the row.

| Phase | Package | Content | Models |
|---|---|---|---|
| A | `cres.collections` (extension) | `Vectors` (Section 11), `Deque` and `Map.getOrPut` (Section 15), sorted collections (Section 32); views (`chunked`, `windowed`, `zip`) in `cres.iter` (Section 23, implemented in M13) | Rust `Vec`, Go `slices`, C++ `<algorithm>`, Kotlin, Python |
| A | `cres.math` | `sqrt`, `floor`/`ceil`/`trunc`/`round`, `clamp`, `PI`/`E` and the transcendental functions (Section 12; transcendental functions depend on the platform) | Rust `f64`, Java `Math` |
| A | `cres.random` | seedable random numbers, `shuffle` (Section 10) | Rust `rand`, Go `math/rand` |
| A | `cres.text` (extension) | `Text`: `lines`, `removePrefix`/`removeSuffix`, `repeat`, `splitLimit`, `isBlank`, `substringBefore`/`substringAfter`, `capitalize`, `toUpperCase`/`toLowerCase` (Section 13) | Kotlin, Python, Java, C# |
| A | `cres.io` (extension) | file operations and buffered reading with `TextReader` (Section 14); modification time `File::modified` (Section 20, implemented in M13); byte streams (Section 33) | Java `BufferedReader`, Go `os` |
| B | `cres.iter` | `map`, `filter`, `take`, `flatMap`, `chain` over `Slice<shared T>`, and views (Section 23, implemented in M13); chains compute lazily (Section 30) | Rust Iterator, Kotlin Sequence, C++20 ranges |
| B | `cres.regex` | linear time, no catastrophic backtracking (Section 21, implemented in M13; since 8.12.2026 the external library `creslib.regex`) | RE2 (Go) |
| B | `cres.json` | typed tree, `parse` and `stringify`, parse errors with line and column (Section 16); open: a pull parser | Go `encoding/json`, Rust `serde_json` |
| B | `cres.time` | `Duration`, monotonic `Instant`, `SystemTime`, `DateTime` in UTC and local time (Section 20, implemented in M13) | Rust `std::time`, Java `java.time` |
| B | `cres.encoding` | Base64, hex, UTF-16 (Section 22, implemented in M13) | Go, Rust |
| B | `cres.hash` | SHA-256 for the checksums in `cres.lock` (Section 18, M9); open: further algorithms | Rust `sha2`, Go `crypto/sha256` |
| C | `cres.sync` | `Thread`, `Task`, `Scope`, `ThreadPool`, channels; values move by `own` through the channel; locks and atomics (Section 19, M11, M12 and M25) | Go, Rust |
| A | `cres.process` | synchronous `Process::run` with input and output as text (Section 17, needed for `crescc build` and `crescc test`, M8) | Go `os/exec`, Rust `std::process` |
| C | `cres.process` (extension), `cres.net`, `cres.tls` | concurrent child processes with streams (Section 24, M14); TCP, UDP and name resolution (Section 25, M15); TLS (Section 26, M18). HTTP/1.1 (M18) has been in the external library `creslib.http` since 8.12.2026 (Section 27) | Go `os/exec`, Go `net`, Rust `std::net`, Rust `reqwest` |

Deliberately not ported are `Optional`/`Result` types, reflection, expression trees and `exit` (V-13.3). Transcendental functions in `cres.math` are not bit-identical across platforms; for them the promise of determinism (V-13.2) holds only within one platform.

## 10. cres.random

Seedable pseudo-random numbers, deterministic and the same in both modes (V-13.9). Brought in with `using cres.random.Random;`. The algorithm is fixed so that every implementation yields the same sequence; this also makes it possible to port the FCres fuzzing to Cres reproducibly.

**R-13.23 (Random).**

```
export class Random {
public:
    constructor(ui64 seed);
    nodiscard ui64 nextUi64() mut;
    nodiscard i64 nextInt(i64 bound) mut;
    nodiscard f64 nextFloat() mut;
    nodiscard bool nextBool() mut;
    void shuffle<T>(mut T[] v) mut;
}
```

The state consists of four `ui64` words `s0` to `s3`. All arithmetic in this package is modulo 2⁶⁴; the library avoids overflow (R-4.14), so that debug and release mode show the same behavior (R-12.5). Shifting is logical; bits shifted out are lost (R-4.16). `rotl(x, k)` is `(x << k) | (x >> (64 - k))`.

**Seeding (SplitMix64).** The four state words `s0` to `s3` are derived from `seed`, in this order. A counter starts with `c = seed`; then for each word:

```
c = (c + 0x9E3779B97F4A7C15) mod 2⁶⁴
z = ((c ^ (c >> 30)) * 0xBF58476D1CE4E5B9) mod 2⁶⁴
z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) mod 2⁶⁴
sᵢ = z ^ (z >> 31)
```

`seed = 0` is allowed. The state is never completely zero: a word is zero only for the counter value 0, and the four counter values differ. As a check: `new Random(0)` returns 11091344671253066420 and then 13793997310169335082 as its first results of `nextUi64()` (corrected on 1.1.2027: the formulas used `z` for the counter as well).

**Step (`xoshiro256**`).** `nextUi64()` returns

```
result = (rotl((s1 * 5) mod 2⁶⁴, 7) * 9) mod 2⁶⁴
t = (s1 << 17) mod 2⁶⁴
s2 ^= s0;  s3 ^= s1;  s1 ^= s2;  s0 ^= s3;  s2 ^= t
s3 = rotl(s3, 45)
```

and returns `result`. The same seed means the same sequence, on every platform and in both modes.

**R-13.24 (Drawing numbers).**

| Method | Behavior |
|---|---|
| `nextUi64()` | the next 64-bit value according to R-13.23 |
| `nextInt(bound)` | uniformly distributed in `0` to `bound − 1`, without modulo bias. `bound ≤ 0` is a program error (`FailError`). With `b = cast<ui64>(bound)` and `threshold = ((ui64::MAX % b) + 1) % b`, `x = nextUi64()` is drawn until `x ≥ threshold`; the result is `cast<i64>(x % b)`. The expected number of draws is at most two. |
| `nextFloat()` | `cast<f64>(nextUi64() >> 11) / 2⁵³`, uniformly distributed in `[0, 1)` with a resolution of 53 bits |
| `nextBool()` | `(nextUi64() >> 63) == 1`, the top bit of the number drawn |

**R-13.25 (Shuffling).** `shuffle<T>(mut T[] v)` shuffles a vector with Fisher-Yates from back to front: for `i` from `v.length − 1` to `1`, `j = nextInt(i + 1)` is drawn and the places `i` and `j` are swapped. An empty vector stays unchanged. The result is a permutation; with the same seed, the same order.

The swap is done with the built-in method `swap` (R-13.99, V-13.73); no element leaves the vector (corrected on 24.12.2026, the first version went through `remove` and `insert`). So `shuffle` works for every element type, also for `own` objects, and takes time proportional to the length. The method does not take fixed arrays: its parameter `mut T[]` requires a vector.

## 11. cres.collections: vector algorithms (extension)

Static generic methods of the class `Vectors`, brought in with `using cres.collections.Vectors;`. Pure Cres source (V-13.9, V-13.10); the methods complement the built-in vector methods (R-13.16). They are a helper class instead of built-in methods on `T[]` so that all implementations treat them the same way (V-13.10).

**R-13.26 (Vectors, searching and comparing).**

```
export class Vectors {
public:
    static i64? binarySearch<T : Comparable<T>>(Slice<T> s, T x);
    static i64 lowerBound<T : Comparable<T>>(Slice<T> s, T x);
    static i64 upperBound<T : Comparable<T>>(Slice<T> s, T x);
    static i64? findIndex<T>(Slice<T> s, Func<T, bool> predicate);
    static i64? findLastIndex<T>(Slice<T> s, Func<T, bool> predicate);
    static bool equals<T : Equatable<T>>(Slice<T> a, Slice<T> b);
    static i32 compare<T : Comparable<T>>(T a, T b);
    static i64[] sortOrder<K : Comparable<K>>(Slice<K> keys, bool descending);
    static i64[] sortOrderWith(i64 n, Func<i64, i64, i32> cmp, bool descending);
    static void permute<T>(mut T[] v, Slice<i64> order);
    static void reverse<T>(mut T[] v);
    static void retain<T>(mut T[] v, Func<T, bool> keep);
    static void dedup<T : Equatable<T>>(mut T[] v);
}
```

| Method | Behavior |
|---|---|
| `binarySearch(s, x)` | binary search in the slice `s`, which is **sorted in ascending order** (Comparable); returns the position of a match or `null`. Empty slice: `null`. If there are several equal matches, one of their positions is returned. |
| `lowerBound(s, x)` | First index in the slice sorted in ascending order with `s[i].compareTo(x) >= 0`, otherwise `s.length`. |
| `upperBound(s, x)` | First index in the slice sorted in ascending order with `s[i].compareTo(x) > 0`, otherwise `s.length`. |
| `findIndex(s, predicate)` | Searches the slice in ascending index order and returns the smallest matching index or `null`. |
| `findLastIndex(s, predicate)` | Searches the slice in descending index order and returns the largest matching index or `null`. |
| `equals(a, b)` | element-wise comparison of two slices (Equatable); `true` for the same length and equal elements in the same order. Fills the gap that arrays have no `==` (V-4.8). |
| `compare(a, b)` | `a.compareTo(b)`; lets a lambda compare values of a type parameter or of a primitive type by R-13.7 (M46). |
| `sortOrder(keys, descending)`, `sortOrderWith(n, cmp, descending)` | the positions 0 … n − 1 in the order of a stable sort (R-13.16) by `keys` or `cmp` on positions, **from the back**: the last position comes first, so that `pop()` yields them in order. Descending is stable as well (equal keys keep the order of their positions). Used by the sorting stages (R-13.118). |
| `permute(v, order)` | rearranges `v` in place so that afterwards `v[i]` is the former `v[order[i]]`; if `order` is not a permutation of 0 … `v.length` − 1, this is a program error (`FailError`) before anything changes (made precise on 24.12.2026). |

Both bounds are relative to the slice and take logarithmically many comparisons. For an empty slice both return `0`. All elements that compare equal to `x` are in the half-open range `[lowerBound(s, x), upperBound(s, x))`. If `x` is missing, both return the same insertion position.

`findIndex` and `findLastIndex` count indices from the beginning of the slice that is passed. Both call the predicate exactly once per visited element and end the search as soon as it returns `true`. For an empty slice both return `null` without calling the predicate.

**R-13.27 (Mutating algorithms).** `reverse`, `retain` and `dedup` change a vector in place:

| Method | Behavior |
|---|---|
| `reverse(v)` | reverses the order; an empty vector and one with a single element stay unchanged |
| `retain(v, keep)` | keeps only the elements for which `keep` is true; the others are released. The order of the kept ones is preserved. |
| `dedup(v)` | removes **consecutive** duplicates (Equatable); equal elements that are not consecutive are kept |

Nothing is moved out of elements (V-3). `reverse` therefore swaps them in pairs with the built-in method `swap` (R-13.99, V-13.73; corrected on 24.12.2026). `retain` and `dedup` make one pass over the vector: `keep` or `equals` sees each element as a view, a discarded element is released at once, before the next call, and at the end the kept elements close up. `Vectors` has two built-in private helpers for this, because a vector with empty places cannot be expressed in the language. The elements are moved; the methods work for every element type, also for `own` objects, and take time proportional to the length. If `keep` throws an exception in `retain`, the vector afterwards holds the elements kept so far, followed by the current element and all elements not yet visited, in their previous order; the elements already discarded are released. The same holds if `equals` throws an exception in `dedup`. A slice must not change its length (Theorem 5.2), so `retain` and `dedup` take `mut T[]` and not `mut Slice<T>`; so do `reverse` and `permute`, because they exchange with `swap`, which only the vector has. Sections and fixed arrays cannot be changed this way.

The constraints of the signatures of `Vectors` are checked at the call (R-7.26): `compare`, `binarySearch`, `lowerBound`, `upperBound` and `sortOrder` require `Comparable`, `equals`, `dedup` and `count` (R-13.38) require `Equatable`.

**R-13.38 (Counting).** `Vectors::count<T : Equatable<T>>(Slice<T> s, T x)` returns the number of occurrences of `x` in `s`; an empty slice gives `0`. Requirement: `T : Equatable<T>` (R-7.26).

**R-13.39 (Predicates).** `Vectors::any<T>(Slice<T> s, Func<T, bool> predicate)`, `Vectors::all<T>(…)` and `Vectors::none<T>(…)` check a slice for a predicate; `any` ends at the first element for which it is true, `all` at the first for which it is false, and `none` like `any`. For an empty slice: `any` → `false`, `all` → `true`, `none` → `true`.

## 12. cres.math

Floating point helpers for `f64`, brought in with `using cres.math.Math;`. The rounding and clamping functions are pure Cres source, `sqrt` and the transcendental functions are built in (V-13.11). All functions behave the same in both modes (V-13.9); only the overflow of `powInt` and `gcd` follows R-4.14 (R-13.101; made precise on 1.1.2027). `abs`, `min` and `max` already exist as methods of the number types (R-13.11) and are not repeated here.

**R-13.28 (Math, constants and rounding).**

```
export class Math {
public:
    static const f64 PI;
    static const f64 E;
    static f64 sqrt(f64 x);
    static f64 floor(f64 x);
    static f64 ceil(f64 x);
    static f64 trunc(f64 x);
    static f64 round(f64 x);
    static f64 clamp(f64 x, f64 lo, f64 hi);
}
```

`PI` and `E` are the `f64` values closest to π and e.

| Function | Behavior |
|---|---|
| `sqrt(x)` | correctly rounded square root (IEEE 754). `x < 0`: NaN. `sqrt(±0) = ±0`, `sqrt(+∞) = +∞`, `sqrt(NaN) = NaN`. |
| `floor(x)` | largest integer ≤ x |
| `ceil(x)` | smallest integer ≥ x |
| `trunc(x)` | integer part, toward zero |
| `round(x)` | nearest integer; away from zero at exactly .5 (2.5 → 3, −2.5 → −3) |

The rounding functions `floor`, `ceil`, `trunc` and `round` return exact integer values. For these four: NaN stays NaN, ±∞ stays ±∞, and ±0 stays ±0 (the sign of zero is preserved). A negative value that is rounded to zero gives −0 (`Math::ceil(-0.5)`), a positive one 0, as in IEEE 754 (made precise on 24.12.2026).

**R-13.29 (clamp).** `clamp(x, lo, hi)` limits x to the interval `[lo, hi]`: less than lo → lo, greater than hi → hi, otherwise x. `lo <= hi` is required; otherwise the call is a program error (`FailError`), so also if `lo` or `hi` is NaN (made precise on 28.12.2026). If only x is NaN, the result is NaN.

**R-13.37 (Transcendental functions).** `Math::pow(f64 x, f64 y)`, `Math::exp(f64 x)`, `Math::log(f64 x)` (natural logarithm), `Math::sin(f64 x)`, `Math::cos(f64 x)` and `Math::tan(f64 x)` (`x` in radians) are built in; the results depend on the platform and are not bit-identical, but deterministic within one platform; both modes compute the same.

**R-13.41 (Additions to Math).**

```
export class Math {
public:
    static f64 log10(f64 x);
    static f64 hypot(f64 x, f64 y);
    static f64 atan2(f64 y, f64 x);
    static f64 sinh(f64 x);
    static f64 cosh(f64 x);
    static f64 tanh(f64 x);
    static f64 toDegrees(f64 x);
    static f64 toRadians(f64 x);
}
```

| Method | Behavior |
|---|---|
| `log10(x)` | logarithm to base 10 |
| `hypot(x, y)` | length of the hypotenuse, the square root of `x² + y²` |
| `atan2(y, x)` | angle between the point (`x`, `y`) and the x-axis in radians, between −π and π: the arc tangent of `y / x` in the correct quadrant |
| `sinh(x)`, `cosh(x)`, `tanh(x)` | hyperbolic functions |
| `toDegrees(x)` | converts radians to degrees: `x * 180 / PI` |
| `toRadians(x)` | converts degrees to radians: `x * PI / 180` |

`toDegrees` and `toRadians` are pure Cres source (description corrected on 24.12.2026). The others are built in and, like the functions of R-13.37, depend on the platform and are not bit-identical.

## 13. cres.text: text helpers (extension)

Static methods of the class `Text` on `string`, brought in with `using cres.text.Text;`. Pure Cres source (V-13.9, V-13.10) following the pattern of `Fmt` (R-13.15); they complement the built-in string methods (R-13.13) without changing the first cut.

**R-13.30 (Text).**

```
export class Text {
public:
    static string[] lines(string s);
    static string removePrefix(string s, string prefix);
    static string removeSuffix(string s, string suffix);
    static string repeat(string s, i64 n);
    static string[] splitLimit(string s, string sep, i64 limit);
}
```

| Method | Behavior |
|---|---|
| `lines(s)` | splits s into lines. The separator is `\n`; a `\r` directly before it is dropped (CRLF). Empty lines are kept; a final `\n` does not produce an additional empty line. For `""` the result is an empty vector. |
| `removePrefix(s, prefix)` | removes prefix from the beginning if s starts with it; otherwise s stays unchanged. An empty prefix leaves s unchanged. |
| `removeSuffix(s, suffix)` | removes suffix from the end if s ends with it; otherwise s stays unchanged. An empty suffix leaves s unchanged. |
| `repeat(s, n)` | concatenates s n times. `n >= 0` is required; `n < 0` is a program error (`FailError`). `n = 0` or an empty s gives `""`. |
| `splitLimit(s, sep, limit)` | splits s at sep into at most limit parts; the last part contains the undivided rest. `limit >= 1` and a non-empty sep are required, otherwise it is a program error (`FailError`). `limit = 1` gives `[s]`; if there are fewer parts than limit, all parts are returned. Empty parts are kept. |

`lines` and `splitLimit` return new vectors; the other methods return immutable strings (strings are shared implicitly, R-4.18).

**R-13.40 (Text helpers).**

```
export class Text {
public:
    static bool isBlank(string s);
    static string substringBefore(string s, string delimiter);
    static string substringAfter(string s, string delimiter);
    static string capitalize(string s);
    static string toUpperCase(string s);
    static string toLowerCase(string s);
}
```

| Method | Behavior |
|---|---|
| `isBlank(s)` | returns `true` if s is empty or consists only of white space as for `trim()` (R-13.13); otherwise `false`. |
| `substringBefore(s, delimiter)` | returns the part of s before the first occurrence of delimiter; if delimiter is missing, s stays unchanged. |
| `substringAfter(s, delimiter)` | returns the part of s after the first occurrence of delimiter; if delimiter is missing, the part is empty. |
| `capitalize(s)` | returns s with the first letter in upper case and the rest in lower case; an empty s stays empty. |
| `toUpperCase(s)` | returns s in upper case. |
| `toLowerCase(s)` | returns s in lower case. |

`substringBefore` and `substringAfter` are implemented with `splitLimit` and `limit = 2`; an empty delimiter is therefore a program error as there (`FailError`). `isBlank` checks with `trim`.

## 14. cres.io: file operations (extension)

The class `File` (R-13.19) receives further static methods for file operations on paths. They are built in (`fail("eingebaut")`, access to the file system as in `File`/`Dir`); since they are a Cres class, both compilers treat the signatures the same way (V-13.10). Errors throw `IOException` (R-13.4).

**R-13.31 (File operations).** In addition to R-13.19:

```
static void appendText(string path, string text);
static i64 copyFile(string from, string to);
static void moveFile(string from, string to);
static void delete(string path);
static i64 size(string path);
static own TextReader openTextReader(string path);
```

| Method | Behavior |
|---|---|
| `appendText(path, text)` | appends text as UTF-8 to the file; a missing file is created. `IOException` for write errors. |
| `copyFile(from, to)` | copies the file `from` to `to` (an existing `to` is replaced), on Linux and macOS with its permissions, on Windows without its attributes (a write protection does not pass to the copy), and returns the number of copied bytes. `IOException` with `from` if it is missing, is not a regular file or cannot be read, or if both paths name the same file, also through a link; the file then stays unchanged. `IOException` with `to` if it cannot be written. If copying fails midway, the content of `to` is not specified. |
| `moveFile(from, to)` | renames `from` to `to`. An existing `to` is replaced in one step: whoever opens the path `to` always finds the old or the new file. `IOException` with `from` if it is missing, with `to` if its directory is missing, and if renaming fails otherwise; `to` then keeps its content. This also applies if the paths are on different drives or file systems; a file is moved there with `copyFile` and `delete`. Only a file is replaced, and only by a file: if `to` already exists and either path is a directory, that is an `IOException` with `to`, unless both name the same one. A directory, too, can be moved to a free place (added on 24.12.2026). |
| `delete(path)` | removes the file or the link, also one to a directory; its target stays untouched. `IOException` if there is nothing or a directory, even an empty one, and for every path with a separator at the end, also after a link; `Dir::remove` exists for directories (R-13.103, added on 24.12.2026). |
| `size(path)` | size of the file in bytes. `IOException` if it is missing or not a regular file. |
| `openTextReader(path)` | Opens the file for buffered reading of UTF-8. Each call returns a reader of its own at the beginning of the file. If the file is missing or `path` is a directory, `openTextReader` throws an `IOException` with `path`, and so does an error when reading. |

`copy` is a keyword (Chapter 7), so the methods are called `copyFile` and `moveFile`. Paths use `/` as separator; the library converts them on Windows (R-13.20).

`cres.io.TextReader` keeps the file open until the reader is destroyed. The method `nodiscard string? readLine() mut` reads the next line. As with `Text::lines` (R-13.30), LF separates the lines. A CR directly before LF is dropped, every other CR is kept, also at the end of the file. An empty line gives `""`. After the last line, and for an empty file, every further call returns `null` as long as the file does not grow; what is appended later is returned by the next calls (R-13.140). A final LF does not produce an additional line. A BOM at the start is the character U+FEFF of the first line (R-13.146). Invalid UTF-8 throws a `FormatException` when the affected line is read.

`File::modified` returns the modification time of a file (R-13.52, Section 20).

**R-13.96 (Creating a directory exclusively).** `cres.io.Dir` receives `static bool createNew(string path)`: it creates exactly the directory `path` and returns `true`. If something already exists at `path` (a directory, a file or a link), it changes nothing and returns `false`. Unlike `Dir::create` it does not create missing directories above it; if one is missing or creating fails for another reason, `createNew` throws an `IOException` with the path. Checking and creating are one step: if several threads or processes call `createNew` with the same path at the same time, exactly one gets `true`. This allows claiming a working directory that no other run uses. Windows releases a name only when the deletion of what was there has finished; until then it is neither taken nor free. In this case `createNew` waits and tries again, at most 40 times at intervals of 25 ms, about one second in total. If someone else has created something there in the meantime, the result is `false`. If the name is still not free at the last attempt, for example because another program keeps the deleted directory open, `createNew` throws an `IOException` with the path. If the directory above `path` is being deleted, `createNew` does not wait: it counts as missing.

## 15. cres.collections: Deque and getOrPut (extension)

**R-13.32 (Deque).** `Deque<T>` is a double-ended queue, brought in with `using cres.collections.Deque;`. Pure Cres source (V-13.9), built on two vectors and iterable.

```
export class Deque<T> {
    import Iterable<T, i64>;
public:
    constructor();
    nodiscard i64 length();
    nodiscard bool isEmpty();
    void pushBack(own T x) mut;
    void pushFront(own T x) mut;
    own T popBack() mut;
    own T popFront() mut;
    ref T? front();
    ref T? back();
    void clear() mut;
}
```

| Method | Behavior |
|---|---|
| `pushBack(x)` / `pushFront(x)` | adds x at the back or at the front (takes over `own T`) |
| `popBack()` / `popFront()` | removes and returns the back or front element (`own T`). On an empty deque a program error (`IndexError`). |
| `front()` / `back()` | borrow of the front or back element, `null` for an empty deque |
| `length()` / `isEmpty()` / `clear()` | number of elements, test for empty, release of all elements |

The iteration (`Iterable<T, i64>`) runs from front to back: what `pushFront` has inserted comes before the older elements (corrected on 24.12.2026). The elements are moved; `Deque` works for every element type, also for `own` objects. `pushFront`, `popFront`, `pushBack` and `popBack` take constant time on average (amortized over many calls, M47): the front part is kept reversed in one vector, the back part in another; if the part from which an element is taken is empty, half of the other part moves over. Access through the cursor is an index from the front; an invalid cursor is a program error (`IndexError`) whose message names the position in one of the two vectors, not the cursor. `clear` and the end of the deque release the elements from front to back.

**R-13.33 (getOrPut).** `Map<K, V>` (R-13.17) receives:

```
ref mut V getOrPut(own K key, Func<V> factory) mut;
```

Returns a borrow of the value for the key. If the key is missing, `factory()` is called, the value is inserted and a borrow of it is returned; the factory is called **only** if the key is missing. The return value is a mutable borrow (`ref mut V`). `getOrPut` is built in (`fail("eingebaut")`) so that it also works for `own` keys – a version in pure Cres would have to use the key again after `put`, which is not possible with `own` keys that have been moved. Since it is a Cres method, both compilers treat the signature the same way (V-13.10).

## 16. cres.json

**R-13.34 (JSON tree).** A `Json` node is of exactly one of the six kinds in `JsonKind`. An array owns its elements, an object owns its field values. `append` and `addMember` take over the ownership of the node that is passed. Field names are unique. For an existing key, `addMember` throws an `ArgumentException` and leaves the object unchanged. A `Json` is transferable (R-16.7).

```cpp
export enum JsonKind { Null, Boolean, Number, String, Array, Object }

export class JsonParseException : FormatException {
public:
    i64 line;
    i64 column;
    constructor(string message, i64 line, i64 column);
}

export class Json {
public:
    nodiscard static Json parse(string text);
    nodiscard static string stringify(Json value);
    nodiscard static Json newNull();
    nodiscard static Json fromBoolean(bool boolean);
    nodiscard static Json fromNumber(string text);
    nodiscard static Json fromString(string text);
    nodiscard static Json newArray();
    nodiscard static Json newObject();
    nodiscard JsonKind kind();
    nodiscard bool asBoolean();
    nodiscard string asNumberText();
    nodiscard string asString();
    nodiscard i64 length();
    ref Json at(i64 index);
    ref Json? get(string key);
    nodiscard string keyAt(i64 index);
    void append(own Json value) mut;
    void addMember(string key, own Json value) mut;
}
```

`length()` counts the elements of an array or the fields of an object. `at(index)` returns a borrow of an array element. `keyAt(index)` returns the field name at the given position in insertion order. Both indices start at 0. `get(key)` returns a borrow of the field value, or Cres `null` if the key is missing. An existing field with JSON `null` yields a node of kind `JsonKind::Null`. Keys are compared by their decoded string contents. Calls for the wrong kind of node are program errors (`FailError`). Invalid indices lead to an `IndexError`.

Numbers store their valid JSON number text, including sign, decimal places and exponent. `fromNumber(text)` checks exactly one number according to R-13.35, without surrounding white space, and otherwise throws `JsonParseException`. `asNumberText()` returns the original spelling. So numbers outside the built-in Cres number types are also preserved exactly. If needed, callers can convert the text to a suitable Cres number type with `tryParse`.

**R-13.35 (Reading).** `Json::parse` reads exactly one JSON value from a Cres `string`. Any kind of node may be at the root. Outside strings, spaces, tabs, CR and LF count as white space. The literals are `null`, `true` and `false`. Arrays separate values with commas; objects separate fields with commas and put a colon between the key, which is written as a string, and its value. Both containers may be empty. A trailing comma, a duplicate key, a comment, a BOM or further text after the value are syntax errors.

```text
number = '-'? ('0' | [1-9][0-9]*) ('.' [0-9]+)? ([eE] [+-]? [0-9]+)?
```

Strings are in double quotes. Permitted escapes are `\"`, `\\`, `\/`, `\b`, `\f`, `\n`, `\r`, `\t` and `\u` with exactly four hexadecimal digits. A high surrogate must be followed directly by a low surrogate written as `\u`. The pair gives one Unicode scalar value. Lone surrogates and unescaped control characters from U+0000 to U+001F are syntax errors.

A syntax error throws `JsonParseException`. `line` and `column` start at 1 and give the position of the error in Unicode scalar values. CR, LF and CRLF each count as one line break. If the input ends unexpectedly, the position is directly behind the last character. For a duplicate key it points to the opening quotation mark of the second key.

Up to 128 arrays and objects may be open at the same time. A container at the root counts as one. Scalars do not increase the nesting depth. At the 129th opening container, `parse` throws a `JsonParseException` at its opening bracket.

**R-13.36 (Writing).** `Json::stringify` writes compact JSON, without white space between the parts. Arrays follow the order of their elements, objects the insertion order. Numbers are written in their stored spelling. Strings and keys are put in quotation marks. Quotation marks appear as `\"`, backslashes as `\\`. Control characters from U+0000 to U+001F appear as `\u00xx` with lower-case hex digits. All other Unicode scalar values appear directly. If the nesting depth defined in R-13.35 is exceeded, `stringify` throws an `ArgumentException`.

## 17. cres.process: processes (extension)

A compiler that generates C and calls a C compiler must be able to start other programs and to find its own files (Implementation Plan, M8). This section defines a **synchronous** form for that: the caller waits until the process ends. `run` collects the output, `call` passes the console through. Section 24 defines concurrent processes with streams. The methods are built in (`fail("eingebaut")`, like `File` and `Dir`); since they are Cres classes, both compilers treat the signatures the same way (V-13.10).

**R-13.43 (Processes).** `cres.process` contains:

```
export class ProcessResult {
public:
    i32 exitCode;
    string output;
    string errorOutput;
    constructor(i32 exitCode, string output, string errorOutput);
}

export class Process {
public:
    static own ProcessResult run(string program, string[] args, string input, string? workDir);
    static i32 call(string program, string[] args, string? workDir);
}
```

`run` starts `program` with the arguments `args`, gives it `input` as UTF-8 on the standard input, waits for its end and returns the exit code, the standard output (`output`) and the error output (`errorOutput`). The following holds:

| Point | Rule |
|---|---|
| Program | A name without a path separator is searched in the directories of `PATH`, and only there: neither in the working directory nor next to the running program, on Windows as well. A path with a separator applies relative to the caller's working directory, not to `workDir`. On Windows `.exe` may be missing; if the name contains a dot, the name as it is comes first, otherwise the one with `.exe` (added on 24.12.2026). |
| Arguments | They reach the program unchanged as individual arguments; no shell is involved. On Windows they are written to the command line according to the rules of the Windows C runtime, in quotation marks only if an argument is empty or has a space or tab. A batch file (`.bat`, `.cmd`) is started by Windows through `cmd.exe`: its arguments are escaped so that `cmd.exe` neither executes nor substitutes any part of them; each of them is exactly one parameter of the file (`%1`, `%2` and so on). The file sees in quotation marks an empty argument, one that ends with `\`, and every one that has ASCII characters other than letters, digits and `#$*+-./:?@\_` or contains a control character; quotation marks inside it are doubled, and so are backslashes immediately before a quotation mark and at the end. A CR or LF cannot be passed to it and is an `IOException`, and so is a NUL character in the program or in an argument everywhere (added on 24.12.2026). |
| Working directory | `workDir`, with `null` that of the caller. The environment variables are inherited. |
| Inherited | Apart from the environment, the process gets only its three standard streams. It does not inherit files and connections that the program has open (added on 24.12.2026). |
| Exit code | the exit code of the process; if it ends through a signal (POSIX), `128` plus the number of the signal. On Windows these are its 32 bits read as an `i32`: a crash with 0xC0000005 gives -1073741819. |
| Output | Standard output and error output are collected completely, even if they are large; the call does not deadlock. Bytes that are not valid UTF-8 are replaced by U+FFFD; how many replacement characters result is not specified. |
| End | `run` and `call` end with the process they started, not only with processes that it leaves behind. What those output afterwards is not part of the result. Both are cancellation points (R-16.6): if a program error in another thread cancels the caller, the process is terminated as well (added on 24.12.2026). |
| `call` | like `run`, but the process inherits the standard input, standard output and error output of the caller; only the exit code comes back. What the caller has written before appears before the output of the process. If the caller ends while it waits (for example because another program terminates it), the system also terminates the started process on Windows and Linux; that process's own child processes are not affected, except one for which it is itself waiting in `call`. |
| Errors | If the process cannot be started (program not found; `workDir` is missing, is empty, has a NUL character or is not a directory; for `run` also: nothing can be created in the directory for temporary files, or `input` does not fit there), `run` throws an `IOException` with `program` as the path (V-13.12). An exit code other than 0 is not an error of `run`. Neither is it one if the process does not read `input`, or only part of it; the rest is lost. |

**R-13.44 (Program path).** `cres.env.Env` receives `static string executablePath()`: the absolute path of the running program with `/` as separator (R-13.20). If an interpreter executes the program (`cresi`, `cresc run`), this is the interpreter, otherwise the compiled program itself, in both modes (R-12.5; corrected on 24.12.2026).

**R-13.45 (Removing a directory).** `cres.io.Dir` receives `static void removeAll(string path)`: it removes the directory `path` with all its contents. Symbolic links and directory links in the tree are themselves removed; their target stays untouched. If `path` is not a directory (is missing, is a file or a link, also with a separator after it) or if something cannot be removed, `removeAll` throws an `IOException` with `path` as the path, even if an entry in it is the reason. The read-only attribute does not prevent it on Windows, neither on an entry nor on `path` itself.

## 18. cres.hash: SHA-256 (extension)

The checksums of the lock file (chapter 11, R-11.29) need SHA-256 (Implementation Plan, M9). The class is written in Cres, not built in: the 32-bit words are held in `ui64` and masked to 32 bits after every operation, so no overflow ever occurs (R-4.14) and both modes compute the same result.

**R-13.46 (SHA-256).** `cres.hash` contains:

```
export class Sha256 {
public:
    constructor();
    void update(Slice<byte> data) mut;
    void updateText(string text) mut;
    nodiscard string finishHex() mut;
    static string hex(Slice<byte> data);
    static string hexText(string text);
}
```

`update` appends bytes to the input, `updateText` the UTF-8 encoding of a string; both may be called any number of times and mixed. `finishHex` finishes and returns the checksum according to FIPS 180-4 as 64 lowercase hex digits. Calling `update`, `updateText` or `finishHex` again afterwards is a program error (`fail`). `hex` and `hexText` compute the checksum in one step.

## 19. cres.sync: threads and channels (extension)

The package `cres.sync` provides `Thread`, `Task<T>`, `Scope`, `ThreadPool`, `Channel<T>`, `Sender<T>`, `Receiver<T>`, `Select`, `Mutex<T>`, `RwLock<T>`, `AtomicI64`, `AtomicBool` and the built-in constraint `Transferable`. Its interface and all rules are in Chapter 16 ("Cres Threads", R-16.1 to R-16.45; pools, bounded scopes and `Thread::cores()` in section 6, timeouts and `Select` in section 7, locks and atomics in section 8); this section only lists it in the standard library.

## 20. cres.time: durations, clocks and calendar time (extension)

`ElapsedTimer` (section 7) measures whole milliseconds. `cres.time` adds durations with nanosecond resolution, a monotonic clock, the system clock and dates with time of day. Only reading the two clocks and the offset of the local time zone is built in (`fail("eingebaut")`); everything else is Cres source (V-13.10). The clocks and the local time zone depend on the machine and on the moment: a program whose output depends on them has several permitted behaviors (R-12.6). Values of `Duration`, `Instant`, `SystemTime` and `DateTime` are created only by the methods listed: `new` is an error (R-7.5, with arguments R-7.2), and they do not satisfy the bound `new()` (R-7.25).

**R-13.47 (Duration).** `cres.time.Duration` is a signed length of time in nanoseconds:

```
export class Duration {
    import Comparable<Duration>;
    import Hashable;
public:
    static own Duration ofNanos(i64 n);
    static own Duration ofMillis(i64 n);
    static own Duration ofSeconds(i64 n);
    static own Duration ofMinutes(i64 n);
    static own Duration ofHours(i64 n);
    nodiscard i64 nanos();
    nodiscard i64 millis();
    nodiscard i64 seconds();
    nodiscard own Duration plus(Duration other);
    nodiscard own Duration minus(Duration other);
    nodiscard own Duration times(i64 factor);
    nodiscard own Duration negated();
    nodiscard bool isNegative();
    nodiscard string toString();
}
```

`millis()` and `seconds()` truncate towards zero. A result outside `i64` nanoseconds is an overflow (R-4.14, V-13.44). `toString()` writes `PT` followed by hours `H`, minutes `M` and seconds `S`, leaving out parts that are zero; the seconds carry, if needed, a fraction after a point with at most nine digits and no trailing zeros, preceded by the whole seconds, even if they are `0` (`PT1H0.5S`). A zero duration is `PT0S`, a negative one starts with `-` (`-PT1M30S`, `-PT0.5S`); hours are not converted to days. Equality and order follow the number of nanoseconds with its sign: `Duration::ofMillis(1000)` and `Duration::ofSeconds(1)` are equal, and every negative duration is less than `PT0S`.

**R-13.48 (Monotonic clock).** `cres.time.Instant` is a point of the monotonic clock that `ElapsedTimer` also uses:

```
export class Instant {
    import Comparable<Instant>;
    import Hashable;
public:
    static own Instant now();
    nodiscard own Duration since(Instant earlier);
    nodiscard own Duration elapsed();
    nodiscard own Instant plus(Duration d);
}
```

A later `now()` is never smaller than an earlier one, also in another thread if the calls are ordered by R-16.18. Changes of date, time or time zone do not affect the clock. Its origin is unspecified; an `Instant` cannot be converted to calendar time. `since` returns `this − earlier`, which may be negative, `elapsed()` returns `now() − this`. Equality and order follow the reading of the clock; a later point is greater. `Instant` also counts nanoseconds in an `i64`; a result of `plus`, `since` or `elapsed()` outside of it is an overflow (R-4.14, V-13.44).

**R-13.49 (System clock).** `cres.time.SystemTime` is a point in time in UTC, counted in nanoseconds since 1970-01-01T00:00:00Z without leap seconds:

```
export class SystemTime {
    import Comparable<SystemTime>;
    import Hashable;
public:
    static own SystemTime now();
    static own SystemTime ofEpochNanos(i64 n);
    static own SystemTime ofEpochMillis(i64 n);
    static own SystemTime ofEpochSeconds(i64 n);
    static own SystemTime parse(string text);
    nodiscard i64 epochNanos();
    nodiscard i64 epochMillis();
    nodiscard i64 epochSeconds();
    nodiscard own SystemTime plus(Duration d);
    nodiscard own SystemTime minus(Duration d);
    nodiscard own Duration since(SystemTime earlier);
    nodiscard own DateTime toUtc();
    nodiscard own DateTime toLocal();
    nodiscard own DateTime atOffset(i32 offsetMinutes);
    nodiscard string toString();
}
```

A `SystemTime` lies between `1677-09-21T00:12:43.145224192Z` and `2262-04-11T23:47:16.854775807Z`. A result of `ofEpochMillis`, `ofEpochSeconds`, `plus` or `minus` outside that range is an overflow (R-4.14, V-13.44), and so is a distance from `since` outside `i64` nanoseconds. `plus` and `minus` shift by `d`, also by a negative duration; `since` returns `this − earlier`, which is negative if `earlier` is later. Equality and order follow `epochNanos()`; a later instant is greater.

`now()` reads the system clock; it may jump when the clock is set, and its resolution depends on the system. `epochMillis()` and `epochSeconds()` round towards negative infinity, so that they agree with `toUtc()` for times before 1970. `toLocal()` uses the offset of the local time zone at this instant, truncated towards zero to whole minutes; if the system cannot tell it, the offset is 0. `atOffset` uses the given offset (−1439 to 1439 minutes, otherwise `ArgumentException`). `toString()` is `toUtc().toString()`, `parse(text)` is `DateTime::parse(text).toSystemTime()`.

**R-13.50 (Date and time).** `cres.time.DateTime` is a date and time of day with an offset from UTC:

```
export class DateTime {
    import Equatable<DateTime>;
public:
    static own DateTime of(i32 year, i32 month, i32 day, i32 hour, i32 minute, i32 second, i32 nano, i32 offsetMinutes);
    static own DateTime parse(string text);
    nodiscard i32 year();
    nodiscard i32 month();
    nodiscard i32 day();
    nodiscard i32 hour();
    nodiscard i32 minute();
    nodiscard i32 second();
    nodiscard i32 nano();
    nodiscard i32 offsetMinutes();
    nodiscard i32 dayOfWeek();
    nodiscard i32 dayOfYear();
    nodiscard own SystemTime toSystemTime();
    nodiscard string toString();
}
```

`of` checks every part: month 1 to 12, a day that exists in that month (leap years after the Gregorian rule), hour 0 to 23, minute and second 0 to 59, nano 0 to 999,999,999, offset −1439 to 1439; it also checks that the point in time lies in the range of `SystemTime` (V-13.44). A violation is an `ArgumentException`. `dayOfWeek()` counts from 1 (Monday) to 7 (Sunday), `dayOfYear()` from 1; both refer to the date of this value, not to the one in UTC. `toSystemTime()` subtracts the offset. Two `DateTime` values are equal if all parts including the offset are equal; the same instant at different offsets is not equal (compare `toSystemTime()` for that).

**R-13.51 (ISO 8601).** `DateTime.toString()` writes `YYYY-MM-DDThh:mm:ss`, then a fraction `.f` with at most nine digits and no trailing zeros if `nano()` is not 0, then `Z` for offset 0 and `±hh:mm` otherwise. `DateTime::parse` accepts exactly this form, with `Z` or `±hh:mm` (`hh` from `00` to `23`, `mm` from `00` to `59`; `+00:00` and `-00:00` mean offset 0) and with or without a fraction; the fraction has one to nine digits and, unlike in `toString()`, may end in zeros (`.500`, `.0`). Anything else, including a missing second, a lowercase `t` or `z`, a space instead of `T`, a digit other than `0` to `9`, a part outside the ranges of R-13.50 and an instant outside the range of `SystemTime` (R-13.49), is a `FormatException`.

**R-13.52 (Modification time).** `cres.io.File` receives `static own SystemTime modified(string path)`: the last modification time of the file or directory `path`, as precise as the file system stores it. If it is outside the range of `SystemTime` (V-13.44), the result is the nearest boundary, that is the earliest or the latest point in time (added on 24.12.2026). A missing `path` is an `IOException` (R-13.31).

## 21. cres.regex: moved out (formerly regular expressions)

Until 8.12.2026 this section specified `cres.regex`, regular expressions in linear time (milestone M13, rules R-13.53 to R-13.57). It is now the external library `creslib.regex` (V-13.85); its README carries the rules as RE-1 to RE-5. The rule numbers R-13.53 to R-13.57 are not reused.

## 22. cres.encoding: Base64, hex and UTF-16 (extension)

The classes of `cres.encoding` are Cres source (V-13.10). Decoders are strict: anything that the matching encoder would not produce is rejected. The only exceptions are uppercase hex digits (R-13.59) and the padding with `=` in `Base64::decodeUrl` (V-13.52; made precise on 30.12.2026).

**R-13.58 (Base64).** `cres.encoding` contains:

```
export class EncodingException : FormatException {
public:
    i64 position;
    constructor(string message, i64 position);
}

export class Base64 {
public:
    static string encode(Slice<byte> data);
    static string encodeUrl(Slice<byte> data);
    static byte[] decode(string text);
    static byte[] decodeUrl(string text);
}
```

The encoding follows RFC 4648 (sections 4 and 5). `encode` writes the standard alphabet with padding (`=`), `encodeUrl` the URL alphabet without it; `decode` requires the padding, `decodeUrl` accepts text with and without it (V-13.52; included on 1.1.2027).

**R-13.59 (Hex).** `Hex::encode(Slice<byte> data)` returns two lowercase hex digits per byte; `Hex::decode(string text)` accepts upper- and lowercase digits. A character that is not a hex digit is an `EncodingException` at its position, with several of them at the first one. If all characters are digits and their number is odd, it is one at position `text.length`: `"00g"` reports 2, `"abc"` reports 3 (F-52, made precise on 30.12.2026).

**R-13.60 (UTF-16).** `Utf16::encode(string text, bool bigEndian)` returns the UTF-16 code units of `text` as bytes in the given byte order; `Utf16::decode(Slice<byte> data, bool bigEndian)` reads them back. `Utf16::units(string text)` returns the code units as `ui16[]`, `Utf16::fromUnits(Slice<ui16> units)` reads them. An odd number of bytes, a high surrogate without a following low surrogate and a single low surrogate are an `EncodingException`. Its position counts in the units of the input, so in `ui16` for `fromUnits` and in bytes for `decode`, and points at the start of the faulty part: `[0x41, 0xDC00]` reports 1, the same units as bytes report 2 (F-53, made precise on 30.12.2026). `Utf16` writes no BOM and removes none either: when reading, it is the character U+FEFF (V-13.52; included on 1.1.2027).

**R-13.143 (Character sets).** `cres.encoding` contains, as Cres source:

```
export enum Charset { Utf8, Utf16Le, Utf16Be, Latin1, Windows1252, Ascii }

export class Charsets {
public:
    static string decode(Charset charset, Slice<byte> data);
    static byte[] encode(Charset charset, string text);
    static Charset? detect(Slice<byte> head);
    static byte[] bom(Charset charset);
}
```

| Character set | Bytes and characters |
|---|---|
| `Utf8` | UTF-8 as in RFC 3629: overlong forms, encoded surrogates and values above U+10FFFF are invalid |
| `Utf16Le`, `Utf16Be` | UTF-16 with the low or the high byte of every unit first, like `Utf16` (R-13.60) |
| `Latin1` | ISO 8859-1: the byte with the value `v` is the character with the code point `v`; U+0000 to U+00FF can be represented |
| `Windows1252` | like Latin-1, but the bytes 0x80 to 0x9F follow the table of Windows-1252 (0x80 is `€`); the five bytes 0x81, 0x8D, 0x8F, 0x90 and 0x9D mean nothing, and the characters U+0080 to U+009F cannot be represented (V-13.95) |
| `Ascii` | the bytes 0x00 to 0x7F |

`decode(charset, data)` reads `data` as text, `encode(charset, text)` returns the bytes of `text`. Both are strict, and nothing is replaced: a byte or a sequence that means nothing in the character set (also an odd number of bytes and a lone surrogate in UTF-16) is an `EncodingException` whose `position` is the place of the first affected byte in `data` (for a sequence its start, even if it fails only at a later byte); a character that the character set cannot represent is an `EncodingException` whose `position` is the place of the first such character in `text`. For every text that `encode` accepts, `decode` returns it from the result, and for all bytes that `decode` accepts, `encode` returns them from the result. In UTF-8 and UTF-16 every text can be represented. There are no code pages of the system and no further character sets (F-21).

**R-13.144 (BOM).** `Charsets::detect(head)` returns the character set whose BOM stands at the start of `head`: `Utf8` for `EF BB BF`, `Utf16Le` for `FF FE`, `Utf16Be` for `FE FF`; otherwise `null`, also when `head` is too short. `Charsets::bom(charset)` returns these bytes, and an empty vector for `Latin1`, `Windows1252` and `Ascii`. `decode` and `encode` do not treat a BOM: that of their own character set (UTF-8, UTF-16) is the character U+FEFF there; in `Latin1` and `Windows1252` its bytes are ordinary bytes, in `Ascii` invalid ones (made precise on 1.1.2027). `detect` does not recognise UTF-32.

## 23. cres.iter: helpers and views (extension)

**R-13.42 (Iter: helpers with eager evaluation).** Chains (R-13.109) provide lazy evaluation without intermediate vectors.

```
export class Iter {
public:
    static shared U[] map<T, U>(Slice<shared T> source, Func<shared T, shared U> f);
    static shared T[] filter<T>(Slice<shared T> source, Func<shared T, bool> p);
    static shared T[] take<T>(Slice<shared T> source, i64 n);
    static shared U[] flatMap<T, U>(Slice<shared T> source, Func<shared T, shared U[]> f);
    static shared T[] chain<T>(Slice<shared T> source, Slice<shared T> second);
}
```

The elements are `shared T`: a result shares them with the source (counter + 1, V-9) instead of moving them out of it (R-5.3). With `Slice<T>` and `T[]`, every `push(source[i])` would be a move out of an element and would be rejected. Every method returns a new vector; the evaluation is not lazy. Before a copyable element type, `shared` changes nothing (R-4.52): `Slice<shared T>` also takes `i64[]` and `(i64, string)[]`. Function types and nested vectors that differ only in it are different types, though (R-4.43, R-10.14; made precise on 1.1.2027). A lambda for `flatMap` returns `shared U[]` (vectors distinguish the form of their elements, R-4.31). R-13.104 names further helpers.

| Method | Behavior |
|---|---|
| `map(source, f)` | returns the result of `f` for every source element; order and length are preserved. |
| `filter(source, p)` | returns the source elements for which `p` is true, in their order. |
| `take(source, n)` | returns at most the first `n` source elements: all if there are fewer, none for a negative `n`. |
| `flatMap(source, f)` | concatenates the vectors that `f` returns for the source elements. |
| `chain(source, second)` | the elements of `source`, then those of `second`. |

Models: Rust `Iterator`, Kotlin Sequence, C++20 ranges.

**R-13.61 (Views).** `Iter` receives:

```
static shared T[][] chunked<T>(Slice<shared T> source, i64 size);
static shared T[][] windowed<T>(Slice<shared T> source, i64 size, i64 step);
static (shared A, shared B)[] zip<A, B>(Slice<shared A> first, Slice<shared B> second);
```

| Method | Result |
|---|---|
| `chunked(source, size)` | consecutive pieces of `size` elements; the last one may be shorter; an empty source gives no piece |
| `windowed(source, size, step)` | windows of exactly `size` elements, starting at 0, `step`, `2·step`, …; a source shorter than `size` gives no window |
| `zip(first, second)` | pairs of elements at the same index, as many as the shorter source has |

A `size` or `step` below 1 is a program error (`fail`).

## 24. cres.process: concurrent processes (extension)

Section 17 specifies a synchronous form. This section adds processes that run alongside the caller and are connected to it through streams (milestone M14). Built in (`fail("eingebaut")`) are starting, reading and writing the pipes, waiting and terminating; splitting into lines is Cres source (V-13.10). `Duration` is `cres.time.Duration` (R-13.47).

**R-13.62 (Concurrent processes).** `cres.process` gets:

```
export class Process {
public:
    static own Child start(string program, string[] args, string? workDir);
    // and the members of R-13.43
}

export class Child {
public:
    own ProcessWriter? takeInput() mut;
    own ProcessReader? takeOutput() mut;
    own ProcessReader? takeErrorOutput() mut;
    i32 wait();
    nodiscard i32? waitWithin(Duration timeout);
    void kill();
}

export class ProcessWriter {
public:
    bool write(string text);
    bool writeLine(string line);
}

export class ProcessReader {
public:
    nodiscard string? readLine() mut;
    nodiscard string readAll() mut;
}
```

`Child`, `ProcessWriter` and `ProcessReader` cannot be created with `new` or derived from, `copy` is an error, and they exist only as `own` values. They are transferable (R-16.7) and synchronized internally like the ends of a channel.

**R-13.63 (Start).** `start` starts `program` like `run` (R-13.43: search for the program, arguments without a shell, working directory, inherited environment and otherwise only the three streams, `IOException` if the start fails) and returns as soon as the process runs. Its standard input, output and error output are pipes to the caller.

**R-13.64 (Ends).** `takeInput`, `takeOutput` and `takeErrorOutput` return the respective end as a separate `own` value on the first call, `null` afterwards (V-13.54). A taken end stays valid even when its `Child` has been released. An end that has not been taken at the first `wait`, `waitWithin` or at the release of the `Child` is closed by the runtime: the standard input of the process reaches its end, an output is read and discarded from then on; the `take…` returns `null` afterwards (V-13.55).

**R-13.65 (Writing).** `write(text)` writes `text` as UTF-8 to the standard input of the process, `writeLine(line)` writes `line` and an LF. Both wait until everything has been written, do not buffer and return `true`. If several threads write, the text of each call stays together (added on 24.12.2026). If the process has closed its standard input or has ended, they return `false`, like `send` (R-16.15); the program receives no signal (V-13.56). Releasing the `ProcessWriter` closes the standard input.

**R-13.66 (Reading).** `readLine()` reads the next line like `TextReader.readLine()` (R-13.31: LF separates the lines, a CR immediately before LF is dropped, a trailing LF produces no further line) and returns `null` when the process has closed the output and everything has been read. `readAll()` reads everything not yet read up to the end of the output; at the end it returns `""`. Both wait until data arrives or the output ends. Bytes that are not valid UTF-8 are replaced by U+FFFD as with `run` (V-13.57). An error while reading throws an `IOException` with `program` as the path. Releasing a `ProcessReader` closes its end; what happens to the process writing after that is up to its system.

**R-13.67 (Waiting and terminating).** `wait()` waits until the process has ended and returns its exit code like `run` (R-13.43); further calls return the same value, also if several threads wait at the same time. `waitWithin(timeout)` waits at most `timeout` (R-16.32) and returns the exit code or `null` on expiry. `kill()` terminates the process immediately, without letting it clean up; its exit code is then 137 on all systems (V-13.58). If the process has already ended, `kill()` does nothing. Only this process is terminated, not the processes it started.

**R-13.68 (Release).** Releasing a `Child` closes the ends not taken (R-13.64) and waits like `wait()` until the process has ended, like releasing a thread handle (R-16.4); there is no process that outlives its `Child`. Whoever does not want to wait calls `kill()` first. During the unwinding after a program error (R-16.6), the release itself calls `kill()` before it waits (V-13.58). If the program ends without a `Child` having been released, the runtime first terminates its process and does not wait for it: if a thread is left standing without unwinding, for example because it reads from an end, if the program ends at once (R-9.14), and if the `Child` lies in a cycle (R-12.11; added on 24.12.2026, made precise on 1.1.2027).

**R-13.69 (Processes and threads).** Waiting in `wait()` and `waitWithin` as well as reading and writing at the ends do not count as waiting for R-16.19 (V-16.19). `wait()`, `waitWithin` and the release of a `Child` are cancellation points (R-16.6); a thread that reads or writes at an end is cancelled like when reading input, as soon as the call returns; it does not hold up the end of the program (made precise on 24.12.2026). What a process outputs is ordered with the program only through its streams and `wait`; programs whose output depends on the interleaving have several permitted behaviors (V-16.8).

## 25. cres.net: TCP, UDP and name resolution (extension)

This section specifies networking over IPv4 and IPv6 (milestone M15). Sockets block; concurrent connections run in threads of their own (chapter 16), there is no selection over sockets and no new syntax. Built in (`fail("eingebaut")`) are only sockets, name resolution and reading and writing bytes with a deadline; addresses, lines, UTF-8 and the classes on top are Cres source (V-13.10). `Duration` is `cres.time.Duration` (R-13.47); `IOException` and `ArgumentException` are those of `cres.core`.

**R-13.70 (Interface).** `cres.net` contains:

```
export class NetException : IOException { constructor(string message, string path); }
export class TimeoutException : NetException { constructor(string message, string path); }   // R-13.142

export class IpAddress {                     // Equatable<IpAddress>, Hashable
public:
    static own IpAddress? parse(string text);
    nodiscard bool isV4();
    nodiscard bool isLoopback();
    nodiscard string toString();
}

export class SocketAddress {                 // Equatable<SocketAddress>
public:
    static own SocketAddress of(own IpAddress address, i32 port);
    static own SocketAddress? parse(string text);
    ref IpAddress address();
    nodiscard i32 port();
    nodiscard string toString();
}

export class Dns {
public:
    static IpAddress[] resolve(string host);
}

export class TcpStream {
public:
    static own TcpStream connect(string host, i32 port);
    static own TcpStream? connectWithin(string host, i32 port, Duration timeout);
    own TcpReader? takeReader() mut;
    own TcpWriter? takeWriter() mut;
    nodiscard own SocketAddress localAddress();
    nodiscard own SocketAddress peerAddress();
    // the members of TcpReader and TcpWriter, and:
    void shutdownWrite() mut;
}

export class TcpReader {
public:
    nodiscard byte[] read(i64 max);
    nodiscard byte[]? readWithin(i64 max, Duration timeout);
    nodiscard string? readLine();
    nodiscard string? readLineWithin(Duration timeout);
    nodiscard string readAll();
    nodiscard bool atEnd();
    void setReadTimeout(Duration? timeout) mut;   // R-13.142
    nodiscard own Duration? readTimeout();
}

export class TcpWriter {
public:
    bool write(Slice<byte> data);
    bool writeText(string text);
    bool writeLine(string line);
}

export class TcpListener {
public:
    static own TcpListener bind(string host, i32 port);
    nodiscard own SocketAddress localAddress();
    own TcpStream accept();
    own TcpStream? acceptWithin(Duration timeout);
}

export class UdpSocket {
public:
    static const i64 MAX_DATAGRAM = 65507;
    static own UdpSocket bind(string host, i32 port);
    nodiscard own SocketAddress localAddress();
    void sendTo(SocketAddress target, Slice<byte> data);
    own Datagram receive();
    own Datagram? receiveWithin(Duration timeout);
}

export class Datagram {
public:
    byte[] data;
    SocketAddress sender;
    constructor(own byte[] data, own SocketAddress sender);
}
```

`TcpStream`, `TcpReader`, `TcpWriter`, `TcpListener` and `UdpSocket` cannot be created with `new` or derived from, `copy` is an error, and they exist only as `own` values. They are transferable (R-16.7) and synchronized internally like the ends of a `Child` (R-13.62). Releasing a `TcpListener` or `UdpSocket` closes its socket. `IpAddress` and `SocketAddress` come only from `parse`, `of`, `Dns::resolve` and the methods of the sockets; `new` is an error.

**R-13.71 (Addresses).** `IpAddress::parse` accepts IPv4 in dotted decimal notation (four numbers from 0 to 255 without leading zeros) and IPv6 in the notation of RFC 4291 (eight groups of one to four hex digits, at most one `::`, optionally an IPv4 address in the last two groups); anything else, including a zone index, returns `null`. `toString()` gives the canonical form: IPv4 as read, IPv6 according to RFC 5952 (lowercase, no leading zeros, the longest run of at least two zero groups as `::`, the first one on a tie, no embedded IPv4) (V-13.59). `isV4()` is true if the address belongs to the family IPv4; `::ffff:1.2.3.4` belongs to IPv6. `isLoopback()` is true for `127.0.0.0/8` and `::1`. Two `IpAddress` are equal when they have the same family and the same bytes, two `SocketAddress` when address and port are equal. There is no empty host name, none with a NUL character and none in square brackets (`[::1]` belongs only to the notation with a port); every method that takes a host name throws a `NetException` for them (R-13.78, added on 24.12.2026). `SocketAddress::of` combines an address with a port from 0 to 65535; a port outside this range throws an `ArgumentException` here and in every function of this section that takes a port. `SocketAddress::parse` reads `1.2.3.4:80` and `[::1]:80`: an address as `IpAddress::parse` accepts it, IPv6 in square brackets and IPv4 without, then `:` and a port from 0 to 65535 in decimal digits without a leading zero; anything else returns `null`. `toString()` writes this form. `Dns::resolve(host)` returns the addresses of `host` in the order of the system without duplicates; an address literal returns itself. A name without an address is a `NetException` with `host` as the path.

**R-13.72 (Connecting).** `TcpStream::connect(host, port)` resolves `host` like `Dns::resolve` and tries its addresses in this order until a connection is established; if none succeeds, it throws a `NetException` (R-13.78). `connectWithin` does the same but waits at most `timeout` in total and returns `null` when the time has run out while waiting for an address. `localAddress()` and `peerAddress()` return the addresses of both sides of the connection, even after the other side has ended or reset it (made precise on 24.12.2026) and when both ends have been taken and released.

**R-13.73 (Listening).** `TcpListener::bind(host, port)` binds to the first address of `host` that can be bound and listens for connections; port 0 chooses a free port, which `localAddress()` reports. Connections wait in a queue of the system until `accept()` takes the next one; `accept()` waits until one arrives, `acceptWithin(timeout)` returns `null` on expiry. A port that is already in use is a `NetException`. With the release of the `TcpListener` its port is free for a new `bind`, even if connections that it accepted still exist.

**R-13.74 (Ends).** `takeReader` and `takeWriter` return the reading and writing end of a connection as a separate `own` value on the first call, `null` afterwards, so that one thread can read while another writes (V-13.60). As long as it keeps an end, a `TcpStream` reads or writes itself with the same members; after `takeReader` its reading members, after `takeWriter` its writing members and `shutdownWrite` are a program error (`FailError`); the reading members include `atEnd`, whereas `flush()` always does nothing (R-13.137). A taken end stays valid when its `TcpStream` has been released. Releasing a `TcpWriter`, or a `TcpStream` that still has its writing end, ends the writing direction like `shutdownWrite`; when both ends are released, the connection is closed. If the other side has sent something that nobody has read, the release discards it: it ends the writing direction, keeps reading for a short time, until the other side reports its end, until nothing arrives for 200 milliseconds or for one second at most, and then closes. Otherwise the system would reset the connection, and the other side would lose what it has not read yet. After a program error the release does not wait (added on 24.12.2026). An end is reachable only through its object: the standard library has no member that addresses a connection by a number, and only whoever owns or has borrowed an end reads from it.

**R-13.75 (Writing).** `write(data)` sends the bytes of `data`, `writeText(text)` the UTF-8 encoding of `text`, `writeLine(line)` `line` and an LF. All three wait until everything has been handed to the system, do not buffer and return `true`. If several threads write, the bytes of each call stay together (added on 24.12.2026). If the writing direction has been ended or the connection has been closed or reset by the other side, they return `false` instead of throwing an exception; the program receives no signal (V-13.61). That the other side has closed the connection the program learns only from the system: when reading it looks the same as after the other side's `shutdownWrite()`, and a write shortly afterwards can still succeed; its bytes are lost. `shutdownWrite()` tells the other side that nothing more follows; the other side then reads to the end. Further writing with `write`, `writeText` or `writeLine` returns `false`; `writeBytes` and `writeByte` throw (R-13.137). If the writing direction has already been ended or the connection has been closed or reset, `shutdownWrite()` does nothing (made precise on 1.1.2027).

**R-13.76 (Reading).** `read(max)` waits until at least one byte is available and returns at most `max` bytes; at the end of the connection it returns an empty vector. `max` below 1 throws an `ArgumentException`. `readLine()` reads the next line like `TextReader.readLine()` (R-13.31) and returns `null` at the end; `readAll()` reads everything up to the end. Lines and `readAll` are decoded as UTF-8, invalid bytes are replaced by U+FFFD as with processes (R-13.66). `readWithin` and `readLineWithin` wait at most `timeout` and return `null` on expiry; a line that has not been completed by then stays in the reader. `atEnd()` does not wait: it is `true` when a read has already seen the end of the connection and nothing unread is left (V-13.62). A connection reset by the other side counts as its end. Bytes and text may be read alternately; both take from the same buffer.

**R-13.77 (UDP).** `UdpSocket::bind(host, port)` binds to the first address of `host` that can be bound; port 0 chooses a free port. `sendTo(target, data)` sends `data` as one datagram; more than `MAX_DATAGRAM` bytes throw an `ArgumentException`, an empty datagram is allowed. `receive()` waits for the next datagram and returns it with its sender, `receiveWithin(timeout)` returns `null` on expiry. That a datagram which was sent reached nobody is reported neither by `sendTo` nor by a later `receive`. A datagram arrives whole or not at all; datagrams can be lost, duplicated or arrive in a different order, and programs whose output depends on it have several permitted behaviors (V-16.8, V-13.63).

**R-13.78 (Errors).** A failure to resolve, connect or bind and an unexpected error of the system throw a `NetException`. Its `path` is the target: `host:port` for connecting and binding (`[host]:port` when `host` contains `:`), `host` alone only for `Dns::resolve`, `target.toString()` for `sendTo`, the `host:port` given to `bind` for `accept` and `receive` (port 0 stays 0) and the peer address for an accepted connection; every later error on a connection names the same target. If the resolution already fails while connecting or binding, it stays `host:port`, even for a host name that does not exist (`[::1]` with port 80 gives `[[::1]]:80`; made precise on 1.1.2027). The wording of `message` is not specified (V-13.12). Writing to a closed connection with `write`, `writeText` or `writeLine` and reading a reset connection are not errors (R-13.75, R-13.76).

**R-13.79 (Network and threads).** Waiting in `connect`, `accept`, when reading, when writing and in `receive` does not count as waiting for R-16.19, like reading input (V-16.19). Every wait outside a destructor or `finally` block is a cancellation point (R-16.6); inside one it lasts until it ends by itself, and a program that waits on the network there uses a timeout. A thread that waits on the network is cancelled within a short time once another thread has failed. A timeout is measured on the monotonic clock as for channels (R-16.32): zero or negative only checks what is available now. Reading and writing on the same connection do not hold each other up. Reading, accepting and receiving are indivisible per call, like writing (R-13.75): if several threads call `read`, `readLine`, `readAll` or their forms with a timeout on the same connection, one takes its turn after the other, and exactly one gets a connection from `accept` or a datagram with its sender; which one goes first is unspecified. A helper of `ByteReader` (R-13.129) calls `readInto` several times and is not indivisible as a whole. `readInto` and `shutdownWrite` are `mut` methods; several threads cannot call them on the same connection at the same time (R-16.12; made precise on 1.1.2027). A timeout of the call includes waiting for the turn, the read limit (R-13.142) does not. A cancellation does not interrupt the resolution of a host name (R-16.6; added on 24.12.2026). What another program sends is ordered with this program only through the connection; programs whose output depends on timing have several permitted behaviors (V-16.8).

**R-13.142 (Read limit).** `setReadTimeout(timeout)` on `TcpStream` and `TcpReader` gives the reading end of the connection a read limit, `setReadTimeout(null)` removes it; `readTimeout()` returns it, and `null` if there is none. A connection starts without a read limit. The limit applies to every read without a time of its own: `readInto` and with it all helpers of the mixin `ByteReader` (R-13.129), `read`, `readLine` and `readAll`. If such a read waits longer than the limit for bytes of the peer, it throws a `TimeoutException`, a `NetException` with the target of the connection as `path` (R-13.78). The limit applies per wait, not to the whole call: `readAll`, `readFully` and `copyTo` may take any time in total as long as the peer keeps delivering before the limit expires. After the exception from `readInto`, `read`, `readLine` or `readAll` no byte is lost (for the helpers of the mixin R-13.145 applies), the connection stays usable, and the next read continues: a line that is incomplete so far stays in the reader as with `readLineWithin` (R-13.76), and what `readAll` has read so far is delivered by the next read as well. `readWithin` and `readLineWithin` keep their own time and return `null` after it, even when a read limit is set; `atEnd()` does not wait. The limit belongs to the reading end: `takeReader()` takes it along, and afterwards `setReadTimeout` and `readTimeout` on the `TcpStream` are a program error like its reading members (R-13.74). Over TLS (Section 26) it applies to the decrypted bytes: if it expires in the middle of a record, the session keeps the record it has begun and continues on the next read; whether bytes of a record that is still incomplete restart the wait is not specified. The handshake still has the time of `connectWithin`. A duration of zero or below throws an `ArgumentException`. The wait remains a cancellation point and measures the monotonic clock (R-13.79). Processes, files and the console have no read limit, and there is none for writing (V-13.93).

## 26. cres.tls: encrypted connections (extension)

This section specifies TLS over TCP (milestone M18). An encrypted connection is a `TcpStream` from `cres.net` (V-13.64): reading, writing, the ends, `shutdownWrite` and the timeouts of section 25 stay the same. Built in are only the handshake, the verification and encrypting and decrypting; on Windows the runtime uses SChannel, on Linux and macOS OpenSSL 3 (V-13.65). `crescc` loads `libssl.so.3` only when a program uses TLS, so building from the seed still needs only a C compiler.

**R-13.80 (Interface).** `cres.tls` contains:

```
export class TlsException : NetException { constructor(string message, string path); }

export class TlsConfig {
public:
    static own TlsConfig client();
    static own TlsConfig server(string certPem, string keyPem);
    void trust(string pem) mut;
    bool isServer();
}

export class Tls {
public:
    static own TcpStream connect(string host, i32 port, TlsConfig config);
    static own TcpStream? connectWithin(string host, i32 port, TlsConfig config, Duration timeout);
}

export class TlsListener {
public:
    static own TlsListener bind(string host, i32 port, TlsConfig config);
    nodiscard own SocketAddress localAddress();
    own TcpStream accept();
    own TcpStream? acceptWithin(Duration timeout);
}
```

`TlsListener` cannot be created with `new` or derived from, `copy` is an error, and it exists only as an `own` value; it is transferable and synchronized internally like `TcpListener` (R-13.70). Releasing it closes its socket. A `TlsConfig` comes only from `client` and `server`; `new` is an error. It is transferable (R-16.7); several threads may borrow it at the same time and connect with it.

**R-13.81 (Configuration).** `TlsConfig::client()` verifies against the certificate store of the system. `trust(pem)` adds further certificate authorities as PEM text; verification against the system store still applies, and there is no way to switch verification off (V-13.66). Only a certificate that signs itself makes a chain trusted here, including that of the server if it does so; one that another authority has signed is not enough. A block reaches from `-----BEGIN …-----` to the next `-----END …-----`; if the end is missing, it is not a block. Text besides the blocks is skipped; a block that the system cannot read as a certificate throws a `TlsException` when connecting (added on 24.12.2026). Every system reads a block according to RFC 7468, with the markers on lines of their own and without indentation; not every one reads other notations. `TlsConfig::server(certPem, keyPem)` takes the certificate chain and the private key (PKCS #8, `-----BEGIN PRIVATE KEY-----`) as PEM text. The own certificate comes first; the server sends the others along as the chain (made precise on 24.12.2026). Of the key, the first `PRIVATE KEY` block counts. Text without a `CERTIFICATE` block (for `server` and for `trust`), a key without a `PRIVATE KEY` block and `trust` on a server configuration throw an `ArgumentException`. A `TlsConfig` does not hand out the private key again (made precise on 24.12.2026).

**R-13.82 (Connecting).** `Tls::connect(host, port, config)` connects like `TcpStream::connect` (R-13.72) and runs the handshake with TLS 1.3 or, if the other side or the system supports only that, with TLS 1.2 (on Windows, TLS 1.3 exists from Windows 11 and Windows Server 2022; made precise on 24.12.2026); `host` is sent as the server name (SNI) unless it is an IP address as `IpAddress::parse` accepts it; for this and for the comparison with the certificate `host` is not changed, not even a trailing dot. Both roles refuse a renegotiation in TLS 1.2, and a server issues no session tickets (decision of 24.12.2026). The client verifies the chain up to a trusted certificate authority, the validity period, the use for server authentication and that the certificate names `host` (a DNS name or, for an address, an IP entry). If one of these checks fails, it throws a `TlsException`; it checks before it completes the handshake, so that the handshake fails for the server as well (made precise on 24.12.2026). `connectWithin` waits at most `timeout` for the connection and the handshake together and returns `null` on expiry. A server configuration throws an `ArgumentException`.

**R-13.83 (Listening).** `TlsListener::bind(host, port, config)` binds like `TcpListener::bind` (R-13.73) and requires a server configuration (otherwise `ArgumentException`); a key that does not belong to the certificate, or a certificate or key the system cannot read, throws a `TlsException`. `accept()` and `acceptWithin(timeout)` take the next connection and run the handshake there (with TLS 1.3 or 1.2 as in R-13.82; a client that supports only older versions fails); a connection whose handshake fails or does not finish within 10 seconds is closed and skipped, and the call waits for the next one. `acceptWithin` returns `null` when `timeout` expires, even in the middle of a handshake, which continues with the next call, also with a `timeout` of zero or below: then the call only does what is possible without waiting. The 10 seconds start when a call takes the connection, and they also run while nobody calls `accept`; what has arrived by the next call still counts. Several handshakes run side by side: a client that stays silent does not hold up the others (added on 24.12.2026). A client that rejects the certificate only after the handshake appears to the server as a connection that ends without data.

**R-13.84 (The connection).** Reading and writing encrypt and decrypt transparently; everything in R-13.74 to R-13.76 and R-13.79 applies. `shutdownWrite()` and the release of the writing end send `close_notify` and then end the writing direction of the TCP connection; the other side reads to the end and can still answer (changed on 24.12.2026). A client that is connected over TLS 1.3 and has not read anything since the handshake waits for the same short time as in R-13.74 on release: a server can still send messages of its own after the handshake (added on 24.12.2026). The end of the connection without `close_notify` counts as its end, as in R-13.76, even in the middle of a record; the protocol above must recognise truncated data itself (HTTP does so through `Content-Length`).

**R-13.85 (Errors).** A failed handshake when connecting (when accepting, R-13.83 applies), a failed verification and a damaged record throw a `TlsException`; it is a `NetException`, so code that handles network errors also handles these. With TLS 1.3 `connect` may already have returned when the handshake fails at the server; then the connection ends without data, or reading throws the `TlsException`. A record is damaged if it has arrived completely and cannot be decrypted. If the TLS library of the system is missing, `Tls::connect`, `Tls::connectWithin` and `TlsListener::bind` throw a `TlsException` as well. What arrived correctly before a damaged record is still delivered by reading; only then does it throw (made precise on 24.12.2026). Its `path` is the target as in R-13.78; the wording of `message` is not specified (V-13.12) but names the reason, for example an untrusted certificate or a wrong host name.

## 27. cres.http: moved out (formerly HTTP/1.1)

Until 8.12.2026 this section specified `cres.http`, an HTTP/1.1 client and small server (milestone M18, rules R-13.86 to R-13.93). It is now the external library `creslib.http` (V-13.84); its README carries the rules as H-1 to H-8. The rule numbers R-13.86 to R-13.93 are not reused.

## 28. cres.native: past the checks (extension)

`cres.native` belongs to the C side of the safety boundary (R-15.18): only a project with `native: true` can use it. The interpreter in `crescc` is written with it. A compiled program can use all of it. In a program run by `cresi` or `cresc`, `Parcel`, `Dyn`, `NativeLibrary` and `Native::callDepth` can be used; the other methods of `Native` end there with a program error (`NativeError`).

**R-13.94 (Parcel).** A `Parcel<T>` carries one value of any type across a thread boundary:

```
export class Parcel<T> {
public:
    static own Parcel<T> wrap(own T value);
    own T open() mut;
}
```

A `Parcel<T>` is transferable whatever `T` is (R-16.7 looks at the fields of the class, and the content is not a field). `wrap` takes the value, `open` returns it once; opening an empty parcel is a program error (`NativeError`), whatever value it contained (made precise on 24.12.2026). Whoever uses a parcel makes sure that no two threads ever use its content at the same time: the counters of `shared` objects are not atomic, so even copying or releasing a reference in two threads at once is undefined (R-15.16).

**R-13.95 (Native and Dyn).** `Native` offers what the interpreter needs from the runtime:

```
export class Native {
public:
    static void callDepth(i64 depth);
    static own Dyn invoke(string name, string selfClass, i64 selfId, Dyn[] args);
    static own Dyn invokeStoppable(string name, string selfClass, i64 selfId, Dyn[] args);
    static void stopWaits();
    static void turnStart();
    static void turnTake();
    static void turnGive();
    static void turnWait(i64 key, i64 nanos);
    static void turnWake(i64 key);
    static void exit(i32 code);
    static own Dyn describe(Exception e);
    static i64 libOpen(string lib, string file, string[] dirs);
    static string lastError();
    static i64 libSymbol(i64 library, string name);
    static own Dyn callC(i64 address, string ret, Dyn[] args);
    static own Dyn callCb<S>(i64 address, string ret, Dyn[] args, mut S state, Func<mut S, i64, Dyn[], Dyn> handler);
}
```

`callDepth(n)` allows `n` nested calls for the program instead of the limit of R-12.10 (never fewer than that limit); the stack of the operating system limits it further. `invoke` calls a built-in method of the standard library by its full name, for example `"cres.net.Sockets.resolve"`, for a receiver given by its class and the number in its first field; a result object comes back taken apart into class name and fields, without its destructor having run. `invokeStoppable` calls in the same way; if the method waits for a process or the network, the wait ends after `stopWaits()`, and the result has `kind == Dyn::STOPPED`. `stopWaits` also applies to every later wait in `invokeStoppable`, in every thread, until `turnStart` is called; an ordinary call such as `child.wait()` keeps waiting (R-13.67). With the turn, only one of several threads runs at a time: `turnStart` makes the calling thread the first one, `turnTake` queues it and waits, `turnGive` hands the turn on. `turnWait(key, nanos)` hands it on and takes it again as soon as another thread calls `turnWake(key)` or `nanos` nanoseconds have passed (negative: without a limit). `exit(code)` ends the process immediately, without waiting for other threads or cleaning up; what the program has output is written by then, and its child processes end (added on 24.12.2026). `describe` takes an exception apart in the same way. `libOpen` loads a C library, first from the folders `dirs`, then through the search of the system (R-15.4), and returns 0 if that fails (`lastError` has the message); `libSymbol` returns the address of a symbol or 0. `callC` calls the C function at an address with integers, `bool`, `byte`, `f32`, `f64`, strings, vectors of `byte` and pointers, and returns a vector of the result and the bytes of every vector argument after the call; nobody checks the signature. `callC` passes at most 24 arguments (R-15.29). `callCb` calls like `callC` and allows the C function callbacks (R-15.24 to R-15.28): an argument with `kind == Dyn::CALLBACK` becomes function pointer and context in C, with `f != 0` also `release`; `i` is a number that the caller assigns, `s` the signature `"RESULT;PARAMETER,…"` made of the names of the primitive types, `str`, `strn` (`string?`), `bytes` and `void`. When C calls the callback, `handler` runs with `state`, the number and the arguments and returns the result; for `release` it receives `-(number + 1)` and no arguments. `handler` must not throw an exception. A `Dyn` is a value without a static type: `kind` (constants `Dyn::NULL` to `Dyn::STOPPED`), `i`, `f`, `s` and `items`. It is transferable as long as no subclass in the program speaks against it (R-16.7).

**R-13.97 (NativeLibrary).** `NativeLibrary` in `cres.native` asks about an optional C library of the program (R-15.22):

```
export class NativeLibrary {
public:
    static bool isAvailable(string name);
    static string? problem(string name);
    static string? file(string name);
}
```

`name` is the name from `extern("…")` of a library that is listed in `nativeLibraries` with `optional: true`. Each of the three methods loads the library if the program has not tried that yet. `isAvailable` tells whether it is loaded and every declared symbol was found. `problem` otherwise returns the message (the library is missing, or which symbol is missing) and `null` if it is available. `file` returns the loaded file and `null` if it is not available. If several projects describe an optional library with this name (R-15.19), the name is available if every one of them is. `file` then returns the file of the first one, and `problem` otherwise the message of the first one that is not available; the dependencies of a project come before the project itself (added on 25.12.2026). A name that names no optional library of the program is a program error (`NativeError`), even if an entry in `nativeLibraries` names it but no `extern` declaration does. Like everything in `cres.native` the class requires `native: true` (R-15.18).

## 29. Basic functions (extension)

This section adds basic functions to the types of sections 3 to 7, 11, 12 and 23 (milestone M36, V-13.68 to V-13.79). Built in is what cannot be expressed in Cres, or not with the right running time; everything else is Cres source in the classes named (V-13.68). Only methods and overloads are added; existing programs stay valid unless a class derived from `StringBuilder`, `Map` or `Set` already has a method of the same name with the same parameters (R-7.13; made precise on 1.1.2027).

**R-13.98 (string, StringView, StringBuilder).** `string` receives:

| Method | Result | Meaning |
|---|---|---|
| `lastIndexOf(string part)` | `i64?` | Position of the last occurrence of `part`, `null` if there is none; the empty text is found at `length` |
| `lastIndexOf(string part, i64 start)` | `i64?` | The last occurrence that begins at or before `start`; `start` outside `0..length` is an `IndexError` |
| `trimStart()`, `trimEnd()` | `string` | Like `trim()`, but only at the start or only at the end |
| `isEmpty()` | `bool` | `length == 0` |
| `chars()` | `char[]` | The characters as a new vector |
| `equalsIgnoreCase(string other)` | `bool` | Equal after `char.toLower()` of every character (R-13.12) |
| `compareIgnoreCase(string other)` | `i32` | −1, 0 or 1 by the characters after `toLower()`; a prefix is smaller |

Positions count characters as everywhere in `string`. `equalsIgnoreCase` and `compareIgnoreCase` use the simple mapping per character, without language rules and without normalization (V-13.70). `StringView` receives `isEmpty()`, `contains(string part)`, `indexOf(string part, i64 start)`, `lastIndexOf(string part)` and `trimStart()`; positions count from the start of the view, and `start` outside `0..length` is an `IndexError`. `StringBuilder` receives `isEmpty()`, `appendInt(i64 n)` and `appendFloat(f64 x)` (the text of `toString()`), and `truncate(i64 length) mut`, which keeps the first `length` characters; `length` outside `0..length()` is an `IndexError` (V-13.71).

**R-13.99 (Vectors).** `T[]` receives:

| Method | Result | Meaning |
|---|---|---|
| `isEmpty()` | `bool` | `length == 0` |
| `lastIndexOf(T x)` | `i64?` | Position of the last element equal to `x`; requires `Equatable` like `indexOf` (R-13.16) |
| `append(own T[] other) mut` | `void` | Moves all elements of `other` to the end, in their order; works for every element type |
| `reserve(i64 capacity) mut` | `void` | Makes room for `capacity` elements; no visible effect other than running time and memory. More than the machine can provide has no effect and is not a lack of memory (R-12.10; made precise on 24.12.2026). A negative `capacity` throws an `ArgumentException` |
| `swap(i64 i, i64 j) mut` | `void` | Swaps the elements at `i` and `j`; equal positions are allowed, a position outside the vector is an `IndexError` |

A section of a vector is written with the range syntax `v[a..b]` of chapter 4; there is no method `slice` (V-13.72).

**R-13.100 (Copying elements; Vectors).** `addAll(Slice<T> other) mut` on `T[]` appends copies of the elements of `other`. It requires a copyable element type (R-5.26), such as primitive values, `string` and `shared` elements. If the elements could only be moved (an own class, a vector of such), the call is an error by R-7.26; `append` is the form for them (V-13.69). `addAll` behaves as if declared with `where T : Copyable` (R-7.30); `Map.keys`, `Map.values`, `Set.toVector` and `Set.addAll` are declared that way (R-13.105). The condition is therefore no special list of the library but follows from R-7.26 (since M38). `other` must not be a section of the receiver (R-5.10). `cres.collections.Vectors` receives `minIndex` and `maxIndex` (`i64?`, require `Comparable`, `null` for an empty section, the smallest position on a tie), `sumInt(Slice<i64>)` (overflow by R-4.14) and `sumFloat(Slice<f64>)` (addition from left to right; 0 for an empty section). `Vectors::reverse` and `Random.shuffle` use `swap`; their results are unchanged, and `shuffle` takes time proportional to the length (V-13.73, V-13.74).

**R-13.101 (Numbers, char, Fmt, Math).** `f32` and `f64` receive `isNaN()`, `isInfinite()` and `isFinite()` and the constants `NAN`, `INFINITY`, `NEGATIVE_INFINITY` and `EPSILON` (the distance from 1 to the next larger value). Every integer type `N` receives:

| Member | Result | Meaning |
|---|---|---|
| `N::parse(string s, i32 radix)` | `N` | Like `parse(s)` in base `radix`; digits beyond 9 are letters in either case, no prefix; throws `FormatException` |
| `N::tryParse(string s, i32 radix)` | `N?` | Like `parse`, `null` instead of the exception |
| `toString(i32 radix)` | `string` | The value in base `radix` with lower-case letters, a `-` in front of negative values, no prefix |
| `popCount()`, `leadingZeros()`, `trailingZeros()` | `i32` | Set bits, zero bits above the highest and below the lowest set bit, in the width of the type; for 0 the last two yield the width |
| `sign()` | `N` | −1, 0 or 1 |

`radix` lies between 2 and 36; any other value throws an `ArgumentException` (V-13.76). `char` receives `digitValue(i32 radix)` (`i32?`): the value of the character as a digit in base `radix`, `null` if it is none. `Fmt::padLeft` and `Fmt::padRight` receive an overload with a third parameter `char fill`. `Math` receives `powInt(i64 x, i64 exponent)` (overflow by R-4.14; `powInt(0, 0)` is 1; a negative exponent is a `FailError`) and `gcd(i64 a, i64 b)` (V-13.77): the result is never negative if it fits in `i64`, and `gcd(0, 0)` is 0. Only 2⁶³ does not fit, for `gcd(i64::MIN, 0)`, `gcd(0, i64::MIN)` and `gcd(i64::MIN, i64::MIN)`. This is an overflow as with `abs` (R-4.14): an `OverflowError` in debug mode, and in release mode the result is −2⁶³ (made precise on 28.12.2026). The sign rules of `parse(s)` apply to `parse(s, radix)`.

**R-13.102 (Map and Set).** `Map` and `Set` receive `isEmpty()` (V-13.75).

**R-13.103 (Environment and files).** `cres.env.Env` receives:

| Method | Result | Meaning |
|---|---|---|
| `currentDir()` | `string` | The working directory, absolute and with `/` |
| `tempDir()` | `string` | The directory for temporary files, absolute: `TEMP` or `TMP` on Windows, otherwise `TMPDIR`; without the variable `C:/Windows/Temp` or `/tmp` |
| `set(string name, string value)` | `void` | Sets a variable of the running process |
| `unset(string name)` | `void` | Removes it; a missing variable is no error |
| `vars()` | `Map<string, string>` | All variables, sorted by name (V-13.2) |

`set` and `unset` act on the running process and on child processes started afterwards. An empty name and a name with `=` or a NUL character throw an `ArgumentException`. The runtime executes `set`, `unset`, `get` and `vars` under one lock; C libraries that read the environment themselves stay outside it (V-13.78). Windows does not distinguish case in the names of variables: `get`, `set` and `unset` find a variable there in any spelling, and an existing one keeps its spelling on `set`. The `Map` from `vars()` contains this spelling and distinguishes it from others. On Linux and macOS these are different variables (added on 24.12.2026). `File` receives `static string readText(string path)` and `static byte[] readBytes(string path)`, which read a whole file like `open` followed by `readAllText` or `readAllBytes`. `Dir` receives `static void remove(string path)`: it removes exactly one empty directory; a directory with content, a file, a link, also with a separator after it, and a missing path throw an `IOException`. `Path` receives `stem(p)` (the file name without its extension: `b.tar` for `a/b.tar.gz`) and `isAbsolute(p)`, which is textual and the same on every system: `/x`, `//server/share` and `C:/x` (also with backslashes) are absolute, `x`, `./x`, `C:x` and the empty path are not.

**R-13.104 (Iter).** `Iter` stays with `shared` elements and immediate evaluation (R-13.42). A signature over copyable elements (`Slice<T>` with `T : Copyable`, R-7.29) was examined in M38 and rejected: existing calls would infer other types (`string[]` instead of `shared string[]`, `Map<K, T[]>` instead of `Map<K, shared T[]>`). `map` and `flatMap` receive a second type parameter for the result:

```cres
static shared U[] map<T, U>(Slice<shared T> source, Func<shared T, shared U> f)
static shared U[] flatMap<T, U>(Slice<shared T> source, Func<shared T, shared U[]> f)
```

New are:

| Method | Result | Meaning |
|---|---|---|
| `skip(source, n)` | `shared T[]` | Everything after the first `n` elements; `n` below 0 counts as 0 |
| `takeWhile(source, p)`, `skipWhile(source, p)` | `shared T[]` | The elements up to, or from, the first one for which `p` is `false` |
| `sumInt(source, f)`, `sumFloat(source, f)` | `i64`, `f64` | The sum of `f` over the elements, from left to right |
| `minBy(source, key)`, `maxBy(source, key)` | `shared T?` | The element with the smallest or largest key (`Comparable`); the first on a tie, `null` for an empty source |
| `sortedBy(source, cmp)` | `shared T[]` | A new vector, sorted by `cmp` as with `sortBy` (R-13.16); the source stays |
| `groupBy(source, key)` | `Map<K, shared T[]>` | The elements by key; keys in the order of their first occurrence, elements in their order |

(V-13.79)

**R-13.105 (Keys, values and elements as a vector).** `Map<K, V>` and `Set<T>` receive:

| Method | Result | Meaning |
|---|---|---|
| `Map.keys()` | `K[]` | Copies of the keys as a new vector, in insertion order (R-13.17) |
| `Map.values()` | `V[]` | Copies of the values in the same order |
| `Set.toVector()` | `T[]` | Copies of the elements in insertion order |
| `Set.addAll(Slice<T> other) mut` | `void` | Adds copies of the elements of `other` that are still missing, in their order |

The results are independent of the collection: changing the vector leaves the collection as it is. The methods are built in and declared with a `where` clause (R-7.30): `K[] keys() where K : Copyable`, `V[] values() where V : Copyable`, `T[] toVector() where T : Copyable` and `void addAll(Slice<T> other) mut where T : Copyable`. For other types the call is an error by R-7.26; so is a call in a generic body whose type parameter does not carry `Copyable` (R-7.29), from the class or from a `where` clause of its own. A generic class can state the same condition for its own methods (V-13.80).

**R-13.106 (Sections and fixed arrays).** `Slice<T>` and `T[N]` receive `isEmpty()` and `lastIndexOf(T x)` with the meaning of R-13.99; `lastIndexOf` requires `Equatable` (R-13.16), and the position counts from the start of the section (V-13.81).

**R-13.107 (Environment and character set).** Names and values of environment variables are arbitrary text without NUL characters on every system; `Env::set`, `get`, `unset` and `vars` keep it unchanged, and a child process started afterwards reads it. On Windows `Env` uses the wide-character functions of the system for this. C libraries that call `getenv` still see the view in the ANSI code page there; characters outside it do not reach them (V-13.82). On Windows a name and a value each have at most 32,767 UTF-16 units; beyond that `set` throws an `ArgumentException`. A variable that cannot exist this way (a name that is too long or contains a NUL character) is a missing one for `get`. If another program has set a value that is not text, it contains U+FFFD where it is not; a variable whose name is not text is absent from `vars()` (added on 24.12.2026).

**R-13.108 (Appending numbers).** `StringBuilder.appendInt` and `appendFloat` are built in and append exactly the text of `toString()`, without creating an intermediate string (V-13.83).

## 30. Chains: lazy iteration (extension)

A chain processes the elements of a source one by one through a series of stages and ends in a terminal operation or a `for` loop. It allocates no intermediate vector and creates no iterator object: the compiler fuses the whole chain into one loop over the source. A chain is therefore not a value; it exists only within the expression or loop that uses it.

```
i64 total = orders.seq().filter((Order o) => o.open).map((Order o) => o.amount).sum();
string names = users.seq().take(3).map((User u) => u.name).join(", ");
for (i64 i : Seq::range(0, 100, 7).skip(1)) { print(i.toString()); }
```

**R-13.109 (Chains).** A chain starts with `seq()` without arguments on a source, with `seqFrom(k)` on a source with `SortedIterable` (R-13.122) or with `Seq::range(i64 from, i64 to)` or `Seq::range(from, to, step)` (`Seq` from `cres.core`, also written in full as `cres.core.Seq::range`). A source is anything that `for` can traverse without `mut` (R-13.10): vectors, sections, fixed arrays, `Map` (entries), `Set`, `string` (characters) and classes with `Iterable<T, C>`. This holds before every stage, and also for a field, an element, a section or a result `ref T` below a temporary value or a choice (`new Store().items.seq()`, `(b ? x : y).items.seq()`; made precise on 24.12.2026). A chain is not a value: it may only be the receiver of a stage (R-13.111) or terminal operation (R-13.112), the source of `for` (R-13.113), the argument of `concat` or `zip` and the body of the lambda of `flatMap` (R-13.114, R-13.117; made precise on 1.1.2027). Every other use of a chain start is an error, among them storing, passing, returning, `var` and `?:`. Whether a call starts a chain is decided by name resolution and the static type, not by the form of the text: `x.seq()` starts a chain exactly when the static type of `x` has no method `seq` without parameters of its own (declared or inherited, R-7.13; for a type parameter, from its constraints) and no field `seq` with a function type without parameters (added on 24.12.2026), `x.seqFrom(k)` exactly when it has neither a method `seqFrom` with one parameter of its own nor a field `seqFrom` with a function type with one parameter, and `Seq::range` starts a chain exactly when `Seq` resolves to `cres.core.Seq` (R-11.8). Otherwise the call is an ordinary call, whatever follows it: a class's own method `seq()` or `seqFrom(k)`, such a field and a class `Seq` of the program (in the same package or through `using`) start no chain. A link of a chain that is neither a stage nor a terminal operation, and one with a wrong number of arguments, are errors at that link.

Behind `?.` (R-6.16) a chain stands only with its terminal operation (added on 24.12.2026): `x?.items.seq().map(f).count()` has the type `R?` of its result `R` by R-6.17. If `x` is `null`, the whole rest is skipped, including the source and the arguments of the stages. Without a terminal operation it is an error, also as the source of `for`, `flatMap`, `concat` and `zip`: the source could be missing.

**R-13.110 (Evaluation).** A chain is evaluated lazily and exactly once: each element passes through all stages up to the next collecting one (R-13.118) before the next one is read, a stage calls its lambda only for elements that reach it, and after `take(n)` or a decided terminal operation (`any`, `first`, `find` …) no further element is read. First the source is evaluated, exactly once, even if the chain reads no element (`take(0)`, an empty range). Then follow, in the order of the text, the arguments of the stages and of the terminal operation (lambdas, `n`, `acc`, `sep`), each once. The source of `concat` or `zip` stands with the arguments of its own stages at the place of that stage: `a.zip(b).concat(c.zip(d)).zip(e)` evaluates `a`, `b`, `c`, `d`, `e`. Only then is the first element read, even if the chain contains collecting stages (R-13.118): in `v.seq().filter((i64 x) => { n++; return x > 1; }).sorted().take(n)`, `take` reads the value `n` had before the chain (changed on 26.12.2026). With `take(0)` the source is evaluated, but none of the methods `begin`, `done` and `at` of `Iterable` (R-13.9) is called; if a collecting stage stands before it, that stage still reads everything that reaches it (R-13.118). From its evaluation on, the source is borrowed until the end of the chain as in R-13.10, and so are the sources of `concat` and `zip` and a function value given as the argument of a stage (`map(f)`), for a choice (`(b ? v : w).seq()`, `map(b ? f : g)`) both sides; changing them in a lambda or in the loop body is an error (Chapter 5, Theorem 5.2), and so is changing them in an argument to their right: `v.seq().take(grow(mut v))` (R-5.17; changed on 26.12.2026). A temporary value that the source lies below lives until the end of the chain (made precise on 24.12.2026); for the inner source of `flatMap` that is the inner chain, so it ends before the next outer element. An ordinary lambda with an expression body is inserted into the loop, its parameter bound as `ref T p = element;`; other function values are called once per element. Inserted, it is still an ordinary lambda: it cannot move what it captures (R-10.7; made precise on 24.12.2026), a `throw` in it is not part of a `finally` block around the chain (R-9.10), and a narrowing that its body ends holds neither after the chain nor at the start of the body (R-6.13; made precise on 30.12.2026). `Seq::range(from, to, step)` yields `from`, `from + step`, … while the value is less than `to`; with `step <= 0` the range is empty; `step` is 1 by default. If the next value would lie beyond `i64`, the range ends there; the step never overflows (R-4.14 does not apply to it). The source of `concat` (R-13.111) is evaluated exactly once like the source of the chain, before the first element, also when the chain reads no element from it. The body of the lambda of `flatMap` (the inner source with the arguments of the inner stages) is evaluated once per element that reaches `flatMap`, in the same order, before the first inner element is read; a `take`, `skip`, `skipWhile` or `takeWhile` of the inner chain starts afresh for every outer element. After a `take` behind `flatMap` or `concat`, or a decided terminal operation, neither a further inner nor a further outer element is read, and the source of `concat` is no longer traversed. The source of `zip` and the arguments of its stages are evaluated exactly once, before the first element, even if the chain reads no element; the lambdas of the right side are only called for elements it reads. For each element that reaches `zip`, the next element of the right side is read and passed through its stages; if the right side ends (also after its `take` or `takeWhile`), the element of the chain already read is discarded and dropped, and neither side is read any further.

**R-13.111 (Stages).**

| Stage | Meaning |
|---|---|
| `filter(Func<T, bool> p)` | keeps the elements for which `p` is true |
| `map(Func<T, U> f)` | replaces each element by `f(element)`; from then on the element is a value of its own |
| `mapNotNull(Func<T, U?> f)` | as `map`, drops `null` results; the element has the type `U` afterwards. `f` may also return a `U` that is never `null` |
| `take(i64 n)` | the first `n` elements; `n <= 0` yields none |
| `skip(i64 n)` | all but the first `n` elements; `n` below 0 counts as 0, as for `Iter::skip` (F-51, 30.12.2026) |
| `takeWhile(Func<T, bool> p)` | elements up to the first for which `p` is false |
| `skipWhile(Func<T, bool> p)` | elements from the first for which `p` is false |
| `flatMap(f)` | replaces each element by the elements of `f(element)`, in order; the body of `f` is a source or a chain without a terminal operation (R-13.114) |
| `concat(q)` | after all elements so far, the elements of the source or chain `q`; the stages after `concat` apply to both parts (R-13.114) |
| `enumerate()` | a part of type `i64` comes before the parts of the element: the position of the element among those that reach `enumerate`, from 0 (R-13.116); an element that an earlier stage discards does not count |
| `zip(q)` | the parts of the next element of `q` are added after the parts of the element; the chain ends as soon as one side ends (R-13.110, R-13.117) |
| `unpack()` | an element with one part of tuple type `(T₁, …, Tₙ)` gets n parts, the elements of the tuple; an element of type `Entry<K, V>` (for example from a `Map`, a `SortedMap` or a class with `Iterable<Entry<K, V>, C>`) gets two parts, key and value (R-13.116, R-13.126) |
| `distinct()` | leaves out an element equal to an earlier one, as in a `Set` (R-13.18, so all NaN are equal); the element has one part, satisfies `Hashable & Equatable<T>` (R-7.26) and is copyable (R-5.26), because a copy stays in a set |
| `distinctBy(Func<T, K> key)` | leaves out an element whose key equals that of an earlier one; `key` is called exactly once per element that reaches the stage, and its result stays in a set; `K` satisfies `Hashable & Equatable<K>`, the element itself need not |
| `sorted()`, `sortedDescending()` | the elements in ascending or descending order by `compareTo` (R-13.7); stable like `sort` (R-13.16): equal elements keep their order. The element has one part and satisfies `Comparable<T>` (R-7.26); collecting stage (R-13.118) |
| `sortedBy(Func<T, K> key)`, `sortedByDescending(Func<T, K> key)` | the elements ordered by `key(element)`, stable; `key` is called exactly once per element, in the order of the chain and before the first element leaves the stage; `K` satisfies `Comparable<K>`. Descending is stable as well: elements with equal keys keep their order. With several parts the lambda has one parameter per part (R-13.116); collecting stage |
| `thenBy(Func<T, K> key)`, `thenByDescending(Func<T, K> key)` | only directly after `sortedBy`, `sortedByDescending` or another `thenBy` or `thenByDescending` (R-13.127): elements with equal earlier keys are ordered by `key(element)`, ascending or descending, stable; part of the collecting stage before it (R-13.118); `key` is called exactly once per element, after the earlier keys of the same element; `K` satisfies `Comparable<K>`; with several parts one parameter per part |
| `sortedWith(Func<T, T, i32> cmp)` | the elements ordered by `cmp` (< 0, 0, > 0), stable; one part; collecting stage |
| `reversed()` | the elements in reverse order; any number of parts; collecting stage |
| `chunked(i64 size)` | consecutive pieces of `size` elements as a `Slice<T>`, the last one possibly shorter; one part; `size < 1` is a program error (`fail`, R-9.19) before the first element; collecting stage (R-13.119) |
| `windowed(i64 size)`, `windowed(i64 size, i64 step)` | windows of `size` consecutive elements as a `Slice<T>`, starting every `step` elements (default 1); only full windows; `size < 1` or `step < 1` is a program error before the first element; collecting stage (R-13.119) |

Before the first `map` the element is a read borrow on the element of the source (for `Seq::range` an `i64`). After `flatMap` the element is that of the inner chain: a read borrow on the element of the inner source, after a `map` in the inner chain a value of its own. After `concat` it is a value of its own if both parts yield values of their own, otherwise a read borrow (on the element of a source, or on the value of its own of one part, which is dropped at the end of the iteration). After `enumerate` and `zip` the element has several parts (R-13.116): the part from `enumerate` is a value of its own, the parts from `zip` are those of the element of `q` by the same rules (before a `map` in `q` a read borrow; for primitive types, `string`, the characters of a `string` and `Seq::range` a copy). After `unpack` each part is a read borrow on an element of the tuple or on key or value of the entry (R-13.126). `distinct` and `distinctBy` leave the element unchanged. After a collecting stage (R-13.118) each part has the same kind as before, except that a copy made from a borrow is a value of its own from then on; after `chunked` and `windowed` the element is a `Slice<T>` of its own. If the element or a key does not satisfy a constraint of the table, that is an error at the stage (made precise on 1.1.2027).

The function types of this table and of the one in R-13.112 name the type of the element. A parameter that takes the element may instead have any type the element can be converted to as an argument (R-4.6, R-4.22; added on 24.12.2026): a wider number type, `T?`, a base class or a mixin. This holds for lambdas and other function values, also for the comparison of `sortedWith` and the key of `sortedBy`; the first parameter of `fold` may stand without `own`, and the accumulator has its type. For a chain calls the function itself with the element, like an ordinary call, and hands it to no parameter that requires exactly its types by R-10.14. The element itself keeps its type. If the type of a parameter does not fit, it is an error at the argument.

**R-13.112 (Terminal operations).**

| Operation | Result |
|---|---|
| `count()` | `i64`, number of elements |
| `any(p)`, `all(p)`, `none(p)` | `bool`; `all` and `none` are true for an empty chain |
| `forEach(Func<T, void> f)` | `void`; calls `f` per element |
| `fold(own A acc, Func<own A, T, A> step)` | `A`; `acc` replaced by `step(acc, element)` per element; the first parameter may stand without `own` (R-13.111) |
| `sum()` | element type (numbers); 0 for an empty chain; overflow by R-4.14 |
| `min()`, `max()` | `T?` by `<` and `>` (numbers and `string`); `null` for an empty chain; the first of equal elements; for floating-point elements NaN as soon as one element is NaN, wherever it stands |
| `minBy(Func<T, K> key)`, `maxBy(Func<T, K> key)` | `T?`: the element with the smallest or largest `key(element)` by `compareTo` (R-13.7), of elements with equal keys the first; `null` for an empty chain; `key` exactly once per element; `K` satisfies `Comparable<K>`. `minBy(k)` gives the same element as `sortedBy(k).first()` and `maxBy(k)` the same as `sortedByDescending(k).first()`, also with NaN keys (NaN after all numbers). With n ≥ 2 parts `key` has n parameters and the result is `(T₁, …, Tₙ)?` |
| `first()`, `last()`, `find(p)` | `T?`; `null` if there is none. For a nullable element type the result stays `T?` (R-4.39): a found `null` and a missing element both give `null`; `count()` or `any(p)` tell them apart |
| `toVector()` | `T[]` in the order of the chain |
| `partition(Func<T, bool> p)` | `(T[], T[])`: first the elements for which `p` is true, then the others, each in the order of the chain; `p` once per element; one part; the element is moved or copied as with `toVector` |
| `toSet()` | `Set<T>` (R-13.18) with the elements in the order of the chain; of equal elements the first stays. The element satisfies `Hashable & Equatable<T>` (R-7.26); `toSet` needs no `using cres.collections.Set;` |
| `join(string sep)` | `string` for `string` elements, separated by `sep` |
| `toMap()`, `toMap(Func<T, K> key, Func<T, V> value)` | `Map<K, V>` (R-13.17): `toMap()` on an element with two parts (key, value), `toMap(key, value)` on an element with one part (both lambdas once per element, `key` first). An equal key replaces the value as with `put`; the keys are in the order of their first occurrence. `K` satisfies `Hashable & Equatable<K>`; `toMap` needs no `using cres.collections.Map;` |
| `toSortedSet()` | `SortedSet<T>` (R-13.121) like `toSet`, through `SortedSets::from`: ascending by `compareTo`, of equal elements the first stays. The element satisfies `Comparable<T>`; needs no `using` (M47) |
| `toSortedMap()`, `toSortedMap(Func<T, K> key, Func<T, V> value)` | `SortedMap<K, V>` (R-13.120) like `toMap`, through `SortedMaps::from`: ascending by `compareTo` of the keys; an equal key replaces the value as with `put`, the key of the first stays. `K` satisfies `Comparable<K>`; needs no `using` (M47) |
| `groupBy(Func<T, K> key)`, `groupBy(Func<T, K> key, Func<T, V> value)` | `Map<K, T[]>` or `Map<K, V[]>`: the elements, or with `value` the values `value(element)`, in groups by `key`, the keys in the order of their first occurrence, a group in the order of the chain; `key` once per element, before `value`. `groupBy(key)` needs one part, and the element is moved or copied as with `toVector`; with `value` any number of parts, both lambdas with one parameter per part. `K` satisfies `Hashable & Equatable<K>` (R-7.26). Needs no `using` |
| `countBy(Func<T, K> key)` | `Map<K, i64>`: per key the number of elements, keys in the order of their first occurrence; any number of parts (R-13.116; corrected on 30.12.2026); the element is not copied. `K` satisfies `Hashable & Equatable<K>` (R-7.26). Needs no `using` |

Operations that hand out an element (`min`, `max`, `minBy`, `maxBy`, `first`, `last`, `find`, `toVector`, `partition`, `groupBy(key)`, `toSet`, `toMap()`, `toSortedSet`, `toSortedMap()`) copy it if it is a borrow from the source (the versions with `key` and `value` only read the element and store the results of the lambdas; made precise on 1.1.2027); that requires a copyable element (R-5.26), otherwise the move out of the borrow is an error (R-5.3). An element that is a value of its own by R-13.111, for example after `map`, is moved. If the element does not have the type that `sum`, `min`, `max` or `join` requires, it is an error at the terminal operation. On an element with n ≥ 2 parts (R-13.116), `first`, `last`, `find`, `minBy` and `maxBy` return a tuple `(T₁, …, Tₙ)?` and `toVector` a `(T₁, …, Tₙ)[]`; each part is copied or moved for it by these rules.

**R-13.113 (for over a chain).** `for (T x : chain) S` runs `S` per element of the chain. If the element is a value of its own by R-13.111 (for example after `map`, `mapNotNull` or `chunked`), `x` owns it for one iteration; otherwise `x` binds as `ref T` on the element of the source (made precise on 1.1.2027). In both cases `x` is read-only like every loop variable without `mut` (Chapter 8, R-8.19); an element that `x` owns can be moved in `S` (`all.push(x);`, made precise on 24.12.2026). `break`, `continue` and `return` in `S` act on this loop as in any loop. `for (mut T x : …)` over a chain is an error, because it borrows its elements read-only. This holds unchanged for chains with `flatMap` and `concat`: `break` ends the whole chain, `continue` goes on with the next element, also within the inner chain. Over an element with n ≥ 2 parts (R-13.116), `for ((T₁ x₁, …, Tₙ xₙ) : chain) S` decomposes the element: `xᵢ` binds part i like `x` above, as `ref Tᵢ` on a borrow, as a copy for a part that the chain copies (R-13.111), or as a value of its own for one iteration; each `Tᵢ` may be `var`. If `Tᵢ` is a type `shared D`, `xᵢ` holds a reference of its own and locks nothing, and so does a parameter of this type in the lambda of a stage or terminal operation (`unpack().forEach((i64 k, shared D x) => …)`; Chapter 8, R-8.23; added on 24.12.2026). The number of names must equal the number of parts; if the element has one part of a tuple type or of the type `Entry<K, V>`, the loop decomposes that part by R-8.23 (made precise on 1.1.2027).

**R-13.114 (Arguments of `flatMap` and `concat`).** The argument of `flatMap` is an ordinary lambda with one parameter and an expression as its body (R-10.7); a lambda with a block body, an `own` lambda or another function value is an error. The body of the lambda and the argument of `concat` are a source (anything `for` without `mut` can traverse, R-13.10, also a temporary value such as `s.split(",")`) or a chain without a terminal operation and without a collecting stage (`(Order o) => o.lines.seq().filter(…)`, `(i64 n) => Seq::range(0, n)`; a collecting stage in it is an error at that stage, R-13.118). An expression with a terminal operation is a value and allowed as a source (`w.seq().sorted().toVector()`; made precise on 1.1.2027). For an expression that is neither, the same error applies as for `for` over it (R-8.23). Both parts of `concat` have the same element type, without conversion (as for tuples, R-4.34), and the left one does not give the argument an element type: the literal in `v.seq().concat([2, 3])` is an `i32[]` (R-4.32; made precise on 1.1.2027); otherwise it is an error at `concat`, also if the stages after it would be valid with both types. With elements of several parts (R-13.116), the lambda of `flatMap` has one parameter per part, and both parts of `concat` have the same number of parts with the same type each; a different number of parts is an error at `concat`.

**R-13.116 (Elements of several parts).** An element of a chain has one or more parts. Each part is a read borrow or a value of its own; the parts are not a tuple and not a value, they are bound one by one and dropped one by one. The name of a part is read-only like a parameter without `mut`, also for a value of its own (Chapter 8, R-8.19); a value of its own can be moved only in the body of `for` (R-13.113; made precise on 1.1.2027). For an element with n parts, a lambda of `filter`, `map`, `mapNotNull`, `takeWhile`, `skipWhile`, `flatMap`, `distinctBy`, `sortedBy`, `sortedByDescending`, `thenBy`, `thenByDescending`, `any`, `all`, `none`, `find`, `minBy`, `maxBy`, `groupBy(key, value)`, `countBy` and `forEach` has exactly n parameters in the order of the parts, the lambda of `fold` n + 1 (the accumulator first); another function value is called with n arguments. `take`, `skip`, `enumerate`, `zip`, `concat`, `reversed`, `sortedBy`, `sortedByDescending`, `thenBy`, `thenByDescending`, `count`, `first`, `last`, `minBy`, `maxBy`, `groupBy(key, value)`, `countBy` and `toVector` work with any number of parts. `sum`, `min`, `max`, `join`, `toSet`, `toSortedSet`, `distinct`, `sorted`, `sortedDescending`, `sortedWith`, `chunked`, `windowed`, `unpack`, `partition`, `groupBy(key)`, `toMap(key, value)` and `toSortedMap(key, value)` require an element with one part, `toMap()` and `toSortedMap()` one with two parts. After `map` and `mapNotNull` the element has one part again, after `flatMap` as many as an element of the inner source or chain (`flatMap((T x) => w.seq().enumerate())`: two; F-50, corrected on 30.12.2026), after `unpack` as many as the tuple has elements (two for an `Entry`). Errors, each at the stage or terminal operation: a lambda with a different number of parameters on an element with several parts, and an operation on an element with the wrong number of parts; at `for`: a decomposition with the wrong number of names (R-13.113, R-8.23), and `for (T x : chain)` over an element with several parts (R-13.113).

**R-13.117 (Argument of `zip`).** The argument of `zip` is a source (anything `for` without `mut` can traverse, R-13.10, also a temporary value) or a chain without a terminal operation whose stages are only `filter`, `map`, `mapNotNull`, `take`, `skip`, `takeWhile`, `skipWhile` and `enumerate`. Another stage in the argument (`flatMap`, `concat`, `zip`, `unpack`, `distinct`, `distinctBy` and the collecting stages of R-13.118) and an expression that cannot be traversed are errors at `zip`. An expression with a terminal operation is not a chain but a value (such as the vector from `toVector()`) and allowed as a source if it can be traversed. The source stays borrowed until the end of the chain; changing it in the body of `for` or in a lambda is an error (Chapter 5, Theorem 5.2).

**R-13.118 (Collecting stages).** `sorted`, `sortedDescending`, `sortedBy`, `sortedByDescending`, `sortedWith`, `reversed`, `chunked` and `windowed` are collecting stages: they read every element that reaches them before the first one leaves them. `thenBy` and `thenByDescending` directly after `sortedBy` or `sortedByDescending` belong to that stage (R-13.127): all keys of an element are computed in the order of the chain before the next element is read, and the order compares the keys one after the other, each in its own direction; the first difference decides, and elements with all keys equal keep their order. The chain is thus split into sections; a section is read completely (with its lambdas and, for `sortedBy`, the keys) before the first element of the next one is read; arguments are not part of it: those of the later stages, too, are evaluated before the first element of the chain (R-13.110; changed on 26.12.2026). A collecting stage stores each part of an element: a value of its own by moving it, a copy (primitive value, `string`, character of a `string`, part from `enumerate` or `Seq::range`) as a copy, and a reading borrow on an element of the source of the chain or of the source of `zip` as its position (index or cursor), so that it is again the same borrow after the stage. Any other borrow (on an element of an inner source of `flatMap`, after `concat`) is copied by R-5.26; if the element cannot be copied, that is an error at the stage. The source stays borrowed until the end of the chain (R-13.110), also behind a collecting stage. Elements the later stages no longer reach (after `take`, `break` or a decided terminal operation) are released with the store, each exactly once; an exception in `key` or `cmp` releases the stored elements, and no element reaches a later stage. A collecting stage of the chain that is the body of the lambda of `flatMap` or the argument of `concat` or `zip` is an error (R-13.114, R-13.117).

**R-13.119 (`chunked` and `windowed`).** The pieces and windows are slices (`Slice<T>`, R-4.31) of the elements read, in their order. Directly after `seq()` on a vector, a section or a fixed array they are slices of the source; otherwise they are slices of a store of their own, which follows R-13.118 (values of their own are moved, other elements are copied; an element that cannot be copied is an error at the stage). `chunked(size)` yields ⌈n / size⌉ pieces, `windowed(size, step)` yields ⌊(n − size) / step⌋ + 1 windows for n ≥ size and none otherwise. `size` and `step` are evaluated once before the first element like every argument (R-13.110); a value below 1 is a program error there, right after its evaluation, also for an empty chain (changed on 26.12.2026).

**R-13.126 (`unpack`).** `unpack()` requires an element with one part whose type is a tuple type `(T₁, …, Tₙ)` with 2 ≤ n ≤ 9 or `Entry<K, V>`, not nullable. Afterwards the element has the parts `T₁, …, Tₙ`, or `K` and `V`. Each part is a read borrow on the element of the tuple, or on key or value of the entry, like a borrow of a field (Chapter 4, R-4.35); if the part before `unpack` was a value of its own, the tuple or entry is kept until the element has passed the chain and is then released once. The rules for borrows apply to the new parts: a terminal operation that hands them out copies them (R-13.112), a collecting stage stores a copy (R-13.118). Errors at `unpack`: an element with several parts, a part of another type (also a nullable tuple) and a tuple with more than 9 elements.

**R-13.127 (`thenBy`).** `thenBy(key)` and `thenByDescending(key)` stand only directly after `sortedBy`, `sortedByDescending` or another `thenBy` or `thenByDescending`; there they extend the order of that collecting stage by another key (R-13.111, R-13.118). Anywhere else, at the start of a chain, after `sorted`, `sortedDescending`, `sortedWith`, `reversed` or another stage, it is an error at `thenBy`.

## 31. Format specifiers in interpolated literals (M44)

**R-13.115 (Format specifiers).** A placeholder of an interpolated literal (Chapter 8, R-8.29) can carry a format specifier after a `:`. It consists of these parts in this order, each optional, but not all omitted: `-`, `+`, `0`, a width of 1 to 999 without a leading zero, `.` with a number of digits of one to three decimal digits, `x`.

| Specifier | Meaning | allowed for |
|---|---|---|
| width `w` | text padded on the left with spaces to `w` characters (`Fmt::padLeft`); characters are counted, longer text is not cut | all types of R-8.29 |
| `-` | pad on the right instead of the left (`Fmt::padRight`); only together with a width | all types of R-8.29 |
| `0` | pad on the left with zeros after a sign (`Fmt::padZero`, `-0042`), `NaN` and the infinite values with spaces; only together with a width, not together with `-` | numbers |
| `+` | `+` before a number whose text does not start with `-`, also before `0` (`Fmt::forceSign`); `NaN` stays without a sign; not together with `x` | numbers |
| `.n` | `n` decimal places, correctly rounded (`Fmt::fixed`); not together with `x` | floating-point types |
| `x` | hexadecimal with lowercase letters and without prefix; a negative number as `-` and magnitude (`toString(16)`, R-13.101) | integer types |

First the text is created (`toString()`, `.n` or `x`), then `+` applies, padding comes last: `{n:+05}` with `42` gives `+0042`, `{x:-8.2}` with `3.14159` gives `3.14    `. A `0` at the start is therefore always the padding with zeros, never a part of the width: `{n:03}` with `7` gives `007`, `{n:00}` and `{n:003}` are errors (decided on 28.12.2026, F-39). Any other specifier is an error, reported at the specifier: an unknown character, an empty specifier, a different order, a width outside 1 to 999 or with a leading zero, a number of digits that is too long, an excluded combination, and a specifier on a type for which it is not allowed. Width and digits are literals; there is no width from an expression.

## 32. cres.collections: sorted collections (M47)

`SortedMap`, `SortedSet` and `PriorityQueue` are pure Cres source (V-13.9) in `cres.collections`, like `Deque`: one implementation that `cresc`, `crescc` and `cresi` execute alike, so that the order, the calls of `compareTo` and the releases agree in all implementations. They order by `compareTo` (R-13.7): two keys or elements are equal when `compareTo` returns 0, not by `equals`. For `f32` and `f64` the order of `sort` applies (R-13.16): `-0.0` and `0.0` are the same key, all NaN one key after all numbers.

**R-13.120 (`SortedMap`).** `SortedMap<K : Comparable<K>, V>`, brought in with `using cres.collections.SortedMap;`, holds entries `Entry<K, V>` (the class of `Map`, R-13.17) in ascending order of their keys and is iterable as `SortedIterable<Entry<K, V>, i64, K>` (R-13.122).

```
export class SortedMap<K : Comparable<K>, V> {
    import SortedIterable<Entry<K, V>, i64, K>;
public:
    constructor();
    nodiscard i64 length();
    nodiscard bool isEmpty();
    nodiscard bool contains(K key);
    ref V? get(K key);
    ref mut V at(K key) mut;
    void put(own K key, own V value) mut;
    ref mut V getOrPut(own K key, Func<V> factory) mut;
    V? remove(K key) mut;
    void clear() mut;
    ref Entry<K, V>? first();
    ref Entry<K, V>? last();
    ref Entry<K, V>? floor(K key);
    ref Entry<K, V>? ceiling(K key);
    ref Entry<K, V>? lower(K key);
    ref Entry<K, V>? higher(K key);
    Entry<K, V>? popFirst() mut;
    Entry<K, V>? popLast() mut;
}
```

| Method | Behavior |
|---|---|
| `get(k)`, `contains(k)` | borrow on the value of the key equal to `k`, `null` if there is none; whether there is one |
| `at(k)` | mutable borrow on the value; a missing key is a program error (`IndexError`) as with `Map` |
| `put(k, v)` | inserts the entry; for an equal key the value is replaced (the old one released) and the existing key stays, the new key is released |
| `getOrPut(k, f)` | as R-13.33: `f()` is called only if the key is missing |
| `remove(k)` | removes the entry and returns its value (the key is released), `null` if there is none |
| `first()`, `last()` | borrow on the entry with the smallest or largest key |
| `floor(k)`, `ceiling(k)` | the entry with the largest key ≤ `k`, with the smallest key ≥ `k` |
| `lower(k)`, `higher(k)` | the entry with the largest key < `k`, with the smallest key > `k` |
| `popFirst()`, `popLast()` | removes the first or last entry and returns it (moved), `null` if the map is empty |

The neighbours, `first` and `last` return `null` when there is no such entry. `SortedMaps::from<K : Comparable<K>, V>(own (K, V)[] entries)` (class `SortedMaps`) returns a new map with the pairs of `entries` in their order, by the rules of `put`; keys and values are moved. The end of the map and `clear` release the entries in the order of the keys, for each entry first the value, then the key (added on 24.12.2026). As with `Map` (R-13.17), `SortedMap` has its own `at(K key) mut` and `at(i64 cursor)` from `Iterable`: for `K = i64`, `m.at(x)` means the key; the cursor's `at` is reached through a type parameter with `SortedIterable` as its constraint or through `for` and chains.

**R-13.121 (`SortedSet`).** `SortedSet<T : Comparable<T>>`, brought in with `using cres.collections.SortedSet;`, holds elements in ascending order and is iterable as `SortedIterable<T, i64, T>` and `Equatable<SortedSet<T>>`: `add(own T x) mut` (an equal element stays, the new one is released at once, as in R-13.18), `contains`, `remove(T x) mut`, `clear`, `length`, `isEmpty`, `first`, `last`, `floor`, `ceiling`, `lower`, `higher` (`ref T?`, as in R-13.120) and `popFirst`, `popLast` (`T?`, moved). `SortedSets::from<T : Comparable<T>>(own T[] items)` (class `SortedSets`) returns a new set with the elements of `items` by the rule of `add`. Two sets are equal (`==`) when they hold equal elements in the same number. `a.intersect(b)`, `a.unite(b)` and `a.subtract(b)` return new sets in sorted order (elements in both; in either; in `a` and not in `b`); of equal elements the result holds the one from `a`. Both operands stay unchanged; the elements are copied, so these three methods require `T : Copyable` (R-7.30, `where`), as with `Set` (R-13.18). The end of the set and `clear` release the elements in sorted order (added on 24.12.2026).

**R-13.122 (`SortedIterable` and `seqFrom`).** The mixin `SortedIterable<T, C, K>` in `cres.core` imports `Iterable<T, C>` (R-13.9) and requires `nodiscard C seek(K key)`: the cursor of the first element whose key is not smaller than `key`, a cursor with `done` if there is none. `SortedMap` and `SortedSet` import it; a class of the program may as well. For a source `c` with `SortedIterable<T, C, K>`, `c.seqFrom(k)` starts a chain (R-13.109) like `c.seq()`, but at the cursor `c.seek(k)` instead of `c.begin()`. All stages, terminal operations, `for` (R-13.113), the right side of `zip` (R-13.117) and the collecting stages (R-13.118) apply unchanged. For `c.seqFrom(k)`, `c` is evaluated first, then `k`, and right after it `seek(k)` runs, all of it before the arguments of the stages and exactly once, also for `take(0)` (R-13.110; changed on 26.12.2026). The source stays borrowed until the end of the chain, already while `k` is evaluated. An upper bound is set with `takeWhile`, which ends the chain at the first element outside: `m.seqFrom(lo).takeWhile((Entry<K, V> e) => e.key < hi)` takes the time of `seek` plus one step per element delivered.

**R-13.123 (`PriorityQueue`).** `PriorityQueue<T : Comparable<T>>`, brought in with `using cres.collections.PriorityQueue;`, is a binary heap. `constructor()` yields the smallest element first, `constructor(bool largestFirst)` with `true` the largest. `push(own T x) mut`, `pop() mut` (`own T`; on an empty queue a program error `IndexError` as with `Deque.popFront`), `peek()` (`ref T?`), `length`, `isEmpty`, `clear`. Elements of equal rank come out in no fixed order, but in the same order in all implementations, because it follows from the library source. The queue is iterable as `Iterable<T, i64>` in the inner order of the heap, which is not sorted; to take the elements in order, one calls `pop`. The end of the queue and `clear` release the elements in the same inner order (added on 24.12.2026).

**R-13.124 (Promises around comparison).** If `compareTo` throws an exception during `put`, `getOrPut`, `add`, `push`, `remove`, `pop`, a neighbour query, `seek` or `from`, the collection stays as it was, and an owned argument already passed in is released; `from` releases the elements not yet inserted and the partial collection. The comparisons happen before any change. If `compareTo` is not an order (for example not transitive, or with changing answers for the same pair; made precise on 24.12.2026), that is not a program error: every operation terminates and every element is released exactly once; only the order and which elements are found are then unspecified. `compareTo` cannot change the collection, which is borrowed during the operation (Chapter 5, Theorem 5.2). If it reaches the collection through a `shared` reference, the lock of that applies (V-1): reading is allowed during a reading operation, every other access is a `BorrowError` (made precise on 1.1.2027).

**R-13.125 (`seqFrom` without `SortedIterable`).** `x.seqFrom(k)` on a source whose static type has neither `SortedIterable` nor a method `seqFrom` with one parameter of its own nor a field `seqFrom` with a function type with one parameter (R-13.109; a vector, a `Map`, a `Set`, a `string`) is an error at `seqFrom`.

Costs, with n entries or elements, for the collections of R-13.120, R-13.121, R-13.123 and R-13.32: `SortedMap` and `SortedSet` keep blocks of at most 512 entries, each a sorted vector, in a vector of blocks; a full block is split in halves, a block below 128 entries is merged with a neighbour if both fit into one. `get`, `at`, `contains`, the neighbours and `seek` compare O(log n) times; `put`, `getOrPut`, `add` and `remove` compare O(log n) times and move at most 512 entries within a block plus, when a block is split or merged, the references of O(n / 256) blocks; a step of the cursor and `first` take constant time, `last` and `popLast` as well. `PriorityQueue` compares O(log n) times in `push` and `pop`. `Deque` takes constant time on average per operation (R-13.32). A `for` loop over one of these classes calls `begin`, `done` and `next` directly with the cursor as a machine integer (M48). Measured natively with 1 million `i64` entries against a red-black tree and a binary heap in C (M48): a walk over a `SortedMap` takes 0.9 times as long, `put`, `get` and `remove` 2.6 to 3.2 times, `push` and `pop` of a `PriorityQueue<i64>` 3.7 times.

## 33. cres.io: byte streams (M61)

Every source and every sink of bytes has the same small interface: the mixins `ByteReader` and `ByteWriter` in `cres.io`, plus `Seekable` for streams with a position that can be set. Code written against them (copying, buffering, reading lines, computing a checksum, speaking a protocol) runs with files, in-memory streams, TCP and TLS connections, processes and the console. The mixins are types (R-7.22): a parameter `mut ByteReader r` accepts every object of a class that imports `ByteReader`, an `own` value moves into a field or variable `own ByteReader` without a copy (R-4.22), and generic code writes `R : ByteReader` (R-7.23). Only the open files, the console streams and the writing and reading of the ends are built in; everything else is Cres source (V-13.9) that `cresc`, `crescc` and `cresi` execute alike. There is no `close()`: releasing the value closes, as with all ends (V-13.86).

```
export mixin ByteReader {
    nodiscard i64 readInto(mut Slice<byte> buf) mut;      // the requirement

    nodiscard byte? readByte() mut;
    nodiscard byte[] readBytes(i64 max) mut;
    i64 readFully(mut Slice<byte> buf) mut;
    nodiscard byte[] readToEnd() mut;
    i64 skip(i64 n) mut;
    i64 copyTo(mut ByteWriter out) mut;
}

export mixin ByteWriter {
    void writeBytes(Slice<byte> data) mut;                // the requirement

    void writeByte(byte b) mut;
    virtual void flush() mut { }
}

export mixin Seekable {
    nodiscard i64 position();
    void seek(i64 pos) mut;
    nodiscard i64 size();
}
```

**R-13.128 (`ByteReader`).** A class that imports `ByteReader` provides `readInto(buf)`: it waits until at least one byte is available or the stream ends, puts at most `buf.length` bytes at the start of `buf` and returns their number. The rest of `buf` stays as it is. The result is 0 exactly when the stream has ended or `buf` is empty; with an empty `buf`, `readInto` does not wait. A result below `buf.length` does not mean that the stream ends: a connection, a process and the console deliver what is there. After the end every further call returns 0 as long as the end stays where it is: a connection and a process end once. For a stream with a position (R-13.131) the end is the position `size()` at the moment of reading; if `seek` moves the position back or the file grows (R-13.132), `readInto` returns bytes again. A call with an empty `buf` says nothing about the end. The wrappers of the standard library therefore do not remember the end: a `BufferedReader` and a `TextReader` ask their stream on every read that needs more than they hold. A system error is an `IOException`, on the network a `NetException` (R-13.78).

**R-13.129 (What `ByteReader` brings along).** The other methods are Cres source over `readInto`:

| Method | Effect |
|---|---|
| `readByte()` | the next byte, `null` at the end |
| `readBytes(max)` | one call of `readInto` with a buffer of at most `max` and at most 65,536 bytes: a vector with the bytes read, empty at the end and for `max` 0; a negative `max` throws `ArgumentException` |
| `readFully(buf)` | calls `readInto` until `buf` is full or the stream ends, and returns the number of bytes; fewer than `buf.length` only at the end |
| `readToEnd()` | all bytes up to the end in one vector |
| `skip(n)` | reads and discards at most `n` bytes and returns their number; fewer than `n` only at the end; `n` below 1 skips nothing |
| `copyTo(out)` | writes all bytes up to the end to `out` with `out.writeBytes`, in pieces of at most 65,536 bytes, and returns their number; it does not call `out.flush()` |

**R-13.130 (`ByteWriter`).** A class that imports `ByteWriter` provides `writeBytes(data)`: it writes all bytes of `data` or throws. When it returns, the stream has accepted all bytes; a buffered stream may not have passed them on yet. An error is an `IOException`, on the network a `NetException`. `writeByte(b)` writes one byte with one call of `writeBytes`. `flush()` hands what the stream itself still holds to its target; it is `virtual` and does nothing unless the class overrides it (R-7.21). Both requirements demand `mut`: `readInto`, `writeBytes` and the helpers cannot be called through a read-only borrow. The ends' own methods that are declared without `mut`, such as `TcpReader.read` and `ProcessWriter.write` (R-13.62, R-13.70), can.

**R-13.131 (`Seekable`).** `position()` is the position of the next byte, counted from 0, `size()` the length of the stream in bytes. `seek(pos)` sets the position; `pos` below 0 or above `size()` throws an `ArgumentException`, `seek(size())` stands at the end. `FileReader` and `BytesReader` import `Seekable`; connections, processes and the console have no position.

**R-13.132 (`FileReader`).** `File::openReader(path)` opens the file `path` for reading and returns `own FileReader`, a `ByteReader` and `Seekable`. The file stays open until the release. Every call of `readInto` is one read from the system with no buffer in between (V-13.87); whoever reads many small pieces puts a `BufferedReader` on top (R-13.138). `size()` asks the system and follows a file that grows, and so does `readInto`: at the end it returns 0, and once someone has appended, the next call returns the new bytes, without `seek` (R-13.128). If the file becomes shorter, the `FileReader` keeps its position: `readInto` returns 0 until the file grows beyond it, and `seek` with this position throws as long as it is above `size()`. If the file is missing or `path` is a directory, `openReader` throws an `IOException` with `path` (R-13.4); so does an error while reading. A `FileReader` cannot be created with `new`, cannot be derived from and cannot be copied, exists only as an `own` value, and is transferable (R-16.7).

**R-13.133 (`FileWriter`).** `File::openWriter(path)` creates the file `path` or replaces its content, `File::openAppender(path)` creates it or appends; both return `own FileWriter`, a `ByteWriter`. `writeBytes` collects in a runtime buffer of 64 KiB; `flush()` hands it to the system, and so does the release, which also closes the file. An error while opening or writing is an `IOException` with `path`; an error during the release is lost (R-13.139). Unlike with `SaveFile`, the content is visible to others while it is written, and an abort leaves half a file. For `new`, deriving, copying and threads the same holds as for `FileReader`.

**R-13.134 (In-memory streams).** `new BytesReader(own byte[] data)` reads the bytes of a vector and is `ByteReader` and `Seekable`. `new BytesWriter()` collects what is written: `size()` is the number of bytes it holds, that is, those written since its creation or the last `take()`, `toBytes()` a copy of them, `take() mut` hands the vector out and leaves the stream empty. Both are pure Cres source.

**R-13.135 (`SaveFile`).** `SaveFile` (R-13.19) imports `ByteWriter`; its `writeBytes` satisfies the requirement unchanged. `flush()` does nothing: the content becomes visible only with `commit()`.

**R-13.136 (Console).** `Console::input()` returns `own ConsoleReader`, a `ByteReader` over standard input; `Console::output()` and `Console::errorOutput()` return `own ConsoleWriter`, a `ByteWriter` over standard output and standard error. Every call returns a new object for the same stream; the release closes nothing. `ConsoleReader` reads from the same buffer as `Console::readLine` and `Console::read` (R-13.21); they may be used alternately. What a `ConsoleWriter` writes stands in call order between what `print`, `Console::write` and `Console::error` write. This holds across both outputs: if they go to the same target, everything stands there in call order (R-12.4). It is visible at the latest after `flush()`, at the end of the program and before the program waits for input. The console streams are bytes: under Windows no implementation translates line ends (V-13.89). If nobody reads any more what a `ConsoleWriter` writes, that is an `IOException` like any error while writing; its path is `stdout` or `stderr`. The program does not receive a signal that ends it on any system (V-13.56, added on 24.12.2026). `ConsoleReader` and `ConsoleWriter` cannot be created with `new`, cannot be derived from and cannot be copied, and are transferable.

**R-13.137 (Connections and processes).** `TcpStream` and `TcpReader` import `ByteReader`, `TcpStream` and `TcpWriter` `ByteWriter` (section 25); a TLS connection is a `TcpStream` (V-13.64) and so has both. `ProcessReader` imports `ByteReader`, `ProcessWriter` `ByteWriter` (section 24). No existing signature changes.

- `readInto` reads from the same buffer as `read`, `readLine`, `readAll`, `readWithin` and `readLineWithin` of the class; bytes and text may be read alternately (R-13.76). Bytes arrive unchanged, from a process too: only `readLine`, `readLineWithin` and `readAll` turn them into text and replace invalid UTF-8 with U+FFFD (R-13.66, R-13.76).
- `writeBytes` throws where `write` returns `false`: on a connection whose write direction is finished or that the peer has closed or reset, as soon as the system reports it (R-13.75), a `NetException` with the target of the connection as `path` (R-13.78); to a process that has closed its standard input or ended, an `IOException` with `program` as `path`. `write`, `writeText` and `writeLine` keep returning `false` (V-13.61, V-13.90).
- `flush()` does nothing: these classes do not buffer.
- For an end that was taken out R-13.74 holds: after `takeReader()` or `takeWriter()`, `readInto` or `writeBytes` on the `TcpStream` is a program error.

**R-13.138 (Buffers).** `new BufferedReader(own ByteReader inner)` and `new BufferedWriter(own ByteWriter inner)` put a buffer of 64 KiB in front of a stream, with a second argument `i64 capacity` a buffer of up to that size; `capacity` below 1 throws an `ArgumentException`. `capacity` is an upper limit, not a demand (made precise on 24.12.2026): the buffer starts with at most 64 KiB and grows only with the bytes it takes in. The inner stream belongs to the buffer and is released with it.

- If `out` is empty, `BufferedReader.readInto(out)` returns 0 without asking the inner stream (R-13.128). Otherwise it serves from the buffer while that holds bytes, likewise without asking the inner stream. When the buffer is empty, one call of the inner stream's `readInto` fills it; if the last filling used all of it, it is twice as large for this one, at most `capacity`. If `out` is not smaller than `capacity`, the call instead bypasses the buffer and goes directly into `out`.
- `BufferedWriter.writeBytes(data)` collects in the buffer as long as the buffer holds at most `capacity` bytes with `data`; so an input that exactly fills the empty buffer stays in it as well, until the buffer is written out the next time. If the buffer would hold more than `capacity` bytes with `data`, it first writes what is in the buffer to the inner stream in one piece. After that `data` goes to the inner stream directly if it is not smaller than `capacity`, otherwise into the empty buffer (F-54, made precise on 30.12.2026). The order of the bytes is kept.
- `BufferedWriter.flush()` writes the buffer out and calls `flush()` of the inner stream. If the inner stream throws while the buffer is written out, the buffer is empty afterwards: a part may already have been written, and a second attempt would write it twice.

**R-13.139 (Releasing buffered writers).** The destructor of `BufferedWriter` writes out what is still in the buffer but does not call `flush()` of the inner stream; that one is released right afterwards and does what its own release does. If writing out fails, the bytes are lost without an exception (V-13.91): an exception from a destructor would end the program (V-11). The same holds for `TextWriter` and for the runtime buffer in `FileWriter`. Whoever wants to see errors calls `flush()` first.

**R-13.140 (`TextReader` over a stream).** `TextReader::of(own ByteReader inner)` returns a `TextReader` (R-13.31) over any stream. `readLine()` reads as with a file: LF separates the lines, a CR directly before LF is dropped, every other CR stays, a final LF creates no further line, after the last line every call returns `null` as long as nothing is added, and invalid UTF-8 throws a `FormatException` when the affected line is read; the line is consumed afterwards. The end is that of the stream at the moment of reading (R-13.128): over a file that grows, `readLine` returns the new lines after `null`, also with `File::openTextReader` (V-13.99). A last line without LF that has already been returned is not continued; what is added is the next line. The reader holds bytes it has already taken from the stream; the stream belongs to it. Every `TextReader`, including the one from `File::openTextReader`, gets `nodiscard string readAll() mut`: everything from the next unread line to the end, unchanged (with all CR and LF), `""` at the end; invalid UTF-8 throws a `FormatException`, and `readAll` has then consumed nothing: the reader stands as before the call, a further `readAll` throws again as long as nothing is added that completes a sequence broken off at the end, and `readLine` returns the lines one by one, those before and those after (the affected one throws and is consumed). A `TextReader` is created only through `File::openTextReader`, `TextReader::of` and `TextReader::detect` (R-13.146).

**R-13.141 (`TextWriter`).** `TextWriter::of(own ByteWriter inner)` returns a `TextWriter` that writes text as UTF-8 into a buffer like `BufferedWriter`: `write(text)`, `writeLine(line)` (`line` and an LF, on every system) and `flush()` as in R-13.138. A `TextWriter` arises only from `TextWriter::of`; `new` and deriving are errors, as for `TextReader`. For the release R-13.139 holds.

Cost: a call through a mixin type looks up the version of the actual class at run time; generic code with `R : ByteReader` is generated per type argument and calls it directly (R-7.26). Whoever reads or writes byte by byte puts a buffer on top; `copyTo` and `readToEnd` work in pieces of 64 KiB.

Threads: the mixin types `ByteReader`, `ByteWriter` and `Seekable` are transferable as long as no class in the program that imports them is non-transferable for another reason (R-16.7). The same condition holds for the classes that keep a stream in a field: for `BufferedReader` and `TextReader`, including the one from `File::openTextReader`, with `ByteReader`, for `BufferedWriter` and `TextWriter` with `ByteWriter`. The other classes of this section are always transferable. A user class with a `shared` field and `import ByteReader;` makes `ByteReader` non-transferable in the whole program; the message names it. Generic code with `R : ByteReader & Transferable` is not affected.

**R-13.145 (Wrappers and exceptions).** If `readInto` of a stream throws and the stream delivers again afterwards, as a connection with a read limit does (R-13.142), the wrappers of the standard library continue: after an exception from `readInto` of a `BufferedReader` and from `readLine` or `readAll` of a `TextReader` over a stream (`TextReader::of` with and without a character set, `TextReader::detect`) the wrapper is in the state before the call, and further reading delivers every byte of the stream exactly once, in its order. For the helpers of the mixin (R-13.129), also on a `BufferedReader`, what their signature allows holds (V-13.94): `readByte` and `readBytes` have read nothing; `copyTo` has written to `out` what it has read, and a second call copies the rest, only the number of bytes of the first call is lost; with `readFully` the bytes read so far are in `buf`, their number is lost; what `readToEnd` and `skip` have read so far is consumed. To continue after an exception, read with `readInto`, also that of a `BufferedReader`, or through a `TextReader`.

**R-13.146 (Reading text in a character set).** `TextReader::of(own ByteReader inner, Charset charset)` returns a `TextReader` over `inner` that reads its bytes in `charset` (R-13.143). `readLine()` and `readAll()` behave as in R-13.140, with two differences: lines are separated by LF in the unit of the character set, in UTF-16 the two bytes of the unit U+000A at a unit boundary, and a CR in the same unit directly before it is dropped; and invalid bytes throw an `EncodingException` instead of the `FormatException`, also in `Utf8`. Its `position` is the place of the first affected byte as in R-13.143, counted from the start of the stream. After an error in `readLine` the affected line is consumed, and the next read delivers the following one; `readAll` has consumed nothing after an error (R-13.140). An odd number of bytes at the end of a stream in UTF-16 is such an error of the last line. `of` does not treat a BOM at the start (R-13.144): that of the character set itself is the character U+FEFF at the start of the first line, as with `TextReader::of(inner)` and `File::openTextReader`, which stay as they are (R-13.140); the bytes of any other mean what they mean in this character set: in `Latin1` `EF BB BF` gives the text `ï»¿`, in `Ascii` these bytes are invalid.

`TextReader::detect(own ByteReader inner)` determines the character set on the first read from the first bytes of the stream (R-13.144): if a BOM of UTF-8 or UTF-16 stands there, the `TextReader` reads in that character set and the BOM is dropped: the first line starts behind it, and a stream that consists only of a BOM is empty; otherwise it reads UTF-8 from the first byte. In both cases the previous paragraph holds, including the `EncodingException`; the BOM counts in `position`. For the BOM the `TextReader` reads on only as long as the first bytes can still be the start of a BOM (`EF`, `EF BB`, `FE` or `FF`): a first line that is already there comes without a further read, even if it is shorter than a BOM. A stream shorter than a BOM is UTF-8; as long as it has delivered no byte, nothing is settled.

**R-13.147 (Writing text in a character set).** `TextWriter::of(own ByteWriter inner, Charset charset)` returns a `TextWriter` (R-13.141) that writes text in `charset`. `writeLine(line)` writes `line` and an LF in the unit of the character set. The writer writes no BOM; to have one, write `Charsets::bom(charset)` to the stream before handing it over. If a character cannot be represented, `write` throws an `EncodingException` with the place of the first such character in the text of this call and writes nothing of this text; with `writeLine` the LF is missing then as well. What earlier calls have written stays in the buffer. `TextWriter::of(inner)` still writes UTF-8.

Not included: events and non-blocking reading, a time limit in the mixin (the read limit exists on connections, R-13.142; `readWithin` stays on TCP), compression and archives (the library `creslib.compress`, V-13.92), code pages of the system and further character sets, random-access writing, and files for reading and writing at once.
