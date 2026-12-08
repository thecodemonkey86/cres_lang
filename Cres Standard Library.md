# Cres Standard Library (Chapter 13)

[Deutsch](Cres%20Standard%20Library.de.md)

As of 29.11.2026, Draft 0.14. This document fills chapter 13 of the Cres Specification Outline with a **first cut**: exactly what a compiler for Cres needs, written in Cres and self-translating (sections 2 to 7). Section 9 describes the further expansion. Sections 10 to 18 specify `cres.random`, the vector algorithms, `cres.math`, the text and file aids, `Deque`, `getOrPut`, `cres.json`, synchronous processes (`cres.process`) and SHA-256 (`cres.hash`); section 19 specifies threads (`cres.sync`). Sections 20 to 23 specify `cres.time`, `cres.regex`, `cres.encoding` and views in `cres.iter` (adopted on 28.11.2026, implemented in M13). Section 24 specifies concurrent processes (M14), section 25 networking with `cres.net` (adopted on 28.11.2026, implemented in M15). Sections 26 and 27 specify TLS (`cres.tls`) and HTTP/1.1 (`cres.http`), implemented in M18.

Normative in this draft are the principles (section 1), the parts on which other chapters are based (`Exception`, `Equatable`, `Comparable`, `Hashable`, `Iterable`), and the expansion packages in sections 10 to 18. The other interfaces are a work status: The libraries under `cres` remain on version 0.x until completion of the self-translation and may change.

Principles that had to be additionally established in writing are in Section 0; they were all adopted on 21.11.2026.

## 0. Supplementary determinations (adopted on 21.11.2026)

| No | Settlement |
|---|---|
| V-13.1 | The standard library consists of several libraries under the owner `cres`: `cres.core`, `cres.text`, `cres.fmt`, `cres.collections`, `cres.io`, `cres.env` They are shipped with the compiler and do not need an entry in `cres.yaml`. The types of `cres.core` are visible everywhere without `using`; the others are integrated with `using`. |
| V-13.2 | Iteration is deterministic: `Map` and `Set` deliver their entries in insert order, `Dir::list` delivers sorted names, so that a compiler always builds the same output when the same input is provided. |
| V-13.3 | There is no function for immediate termination (`exit`). The exit code provides `main`; this is how all destructors run. |
| V-13.4 | `print(text)` writes `text` and a line break to the standard output. |
| V-13.5 | Reading access to a missing key provides `null` (`ref V? get(K key)`); modifiable access with `at` requires an existing key and otherwise triggers a program error (such as an index outside limits). |
| V-13.6 | A Borrow method may also return a Borrow that has a `ref` variable, a loop element or another borrow call of `this` emits (e.g. from a loop over) `this.entries`). This extends R-5.23 in the surface language; the security justification is the same. |
| V-13.7 | For types with `Comparable` `<`, `<=`, `>`, `>=` are allowed and call `compareTo` (extension of Chapter 4, R-4.17, analogous to `==` and `Equatable`). |
| V-13.8 | `File::exists(path)` tells whether there is an ordinary file under `path`; `Path::absolute(p)` provides the absolute path with `/` as separator, `.` and `..` resolved purely textually (references in the file system are not tracked). Both need a compiler that loads projects. |
| V-13.9 | (adopted on 23.11.2026) Expansion principles: New packages under `cres` supplement the library without changing the first cut (sections 2 to 7); they also remain until self-translation to 0.x (R-13.2). When porting from other languages, the translation rules in Section 9 apply: no `Optional`/`Result` (complete `T?`, `try…` and exceptions), borrowing before consuming, determinism, and equal behavior in both modes – the library does not rely on the overflow behavior of the release mode (R-4.14, R-12.5). New packets are written in Cres itself where possible and thus serve as a load test for the compiler in Cres (M6). |
| V-13.10 | (adopted on 23.11.2026) Vector algorithms that can be written in Cres occur as static generic methods of an auxiliary class (`Vectors`, section 11), not as built-in methods `T[]`. Built-in methods would have to be redrawn in the compiler in Cres (M6) and until then generate a divergence; the auxiliary class treat both compilers the same. Built-in methods remain on `T[]`, which Cres cannot efficiently express (as `sort`). Use mutable algorithms `remove`/`insert` (V-3; `swap` on two indices is always considered overlapping, Chapter 5, Section 7) and are therefore quadratic; this is sufficient for the reference. |
| V-13.11 | (adopted on 23.11.2026) `cres.math` (section 12) provides `f64` functions. Rounds (`floor`, `ceil`, `trunc`, `round`) and `clamp` are pure Cres source text; `sqrt` is built in because IEEE 754 requires correctly rounded root pulling and is not efficiently expressable in Cres (pattern `fail("eingebaut")` as in `Fmt`, without M6 divergence). Transcendent functions (`pow`, `exp`, `log`, `sin`, `cos`) follow later; they are platform dependent and not bit-equal (section 9). |
| V-13.12 | A `IOException` carries the affected path in `path`; its text (`message`) indicates the path and describes the error; the exact wording of the description, especially the part coming from the operating system, is not fixed and may differ between implementations and systems. Programs and tests do not evaluate it. (adopted on 23.11.2026) |

## 1. Principles

**R-13.1 (Construction).** The standard library consists of the libraries in Sections 2 to 7 and the expansion libraries in Sections 10 to 18. They are under the reserved owner `cres` (Design Decisions, Section 13b); no one else can publish at `cres`.

**R-13.2 (Version).** Until a compiler written in Cres translates itself, the libraries carry versions 0.x under `cres`. Their interfaces may change during this time without a new main version.

**R-13.3 (Methods on built-in types).** Primitive types and `string` have built-in methods and static members; they are listed in Sections 2 to 4 and are called at the value or with `::` on the type: `n.toString()`, `i32::parse(s)`, `i64::MAX`.

**R-13.4 (Error).** Invalid inputs that a program must expect (text that is not a number; file is missing) are reported by the libraries with exceptions. `try…`-Variation instead `null`. Preconditional violations (index, missing key at `at`) are program errors (chapter 9).

## 2. Cres.core

Without `using` Visible everywhere ()V-13.1).

### 2.1 Exceptions

**R-13.5.** `Exception` is described in chapter 9 (R-9.4).

```
export class FormatException : Exception { … }     // Invalid text during parsing
export class IOException : Exception {             // File and directory errors
public:
    string path;
}
export class ArgumentException : Exception { … }   // Invalid argument reported as an exception
```

### 2.2 Mixins of the language

**R-13.6 (Equatable).**

```
export mixin Equatable<T> {
    nodiscard bool equals(T other);
}
```

`a == b` and `a != b` call `equals` (Chapter 4, R-4.24). Primitive types, `string` and enums without data fulfill `Equatable` by themselves.

**R-13.7 (Comparable).**

```
export mixin Comparable<T> {
    import Equatable<T>;
    nodiscard i32 compareTo(T other);          // < 0, 0, > 0
    bool less(T other) { return compareTo(other) < 0; }
}
```

For types with `Comparable` are: `<`, `<=`, `>`, `>=` Allowed and Called `compareTo` on ()V-13.7Number types, `char`, `string` and `byte` Requirements `Comparable` by itself.

**R-13.8 (Hashable).**

```
export mixin Hashable {
    nodiscard i64 hash();
}
```

Same objects (`equals`) must have the same hash values. Primitive types, `string` and enums without data fulfill `Hashable` by themselves. Hash values are stable within a program run; whether they are the same between runs remains open.

### 2.3 Iteration

**R-13.9 (Iterable).** Classes become iterable using a **cursor protocol**. The cursor is an ordinary value (e.g., a `i64` index or `shared` node), not a borrow; a borrow on an element only returns `at`.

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

The mixin implements the following methods in cursor order, and the callback borrows the respective element by reading.

| Methodology | Behaviour | Empty collection |
|---|---|---|
| `any(Func<T, bool> predicate)` | Finish the search on the first hit. | `false` |
| `all(Func<T, bool> predicate)` | Finishes the test in the first counterexample. | `true` |
| `fold<A>(own A acc, Func<own A, T, A> step)` | Passes the accumulator and the element `step`. The return value becomes the next accumulator. After the last element `fold` returns the accumulator. | Starting value |
| `U[] mapNotNull<U>(Func<T, U?> transform)` | Calls `transform` once per element and collects all results except `null` in a new vector. | Empty vector |
| `Map<K, i64> countBy<K : Hashable & Equatable<K>>(Func<T, K> keySelector)` | Calls `keySelector` exactly once for each element in cursor order. The new map contains the number of its occurrences for each of the different keys according to `equals`. | Empty map |

**R-13.10 (for-each about Iterable).** `for (T x : c) S` with `c` type `Iterable<T, C>` means

```
{
    ref Coll k = c;                                   // c stays borrowed for the entire loop
    for (C cur = k.begin(); !k.done(cur); cur = k.next(cur)) {
        ref T x = k.at(cur);
        S
    }
}
```

`for (mut T x : mut c) S` requires `MutIterable<T, C>`, lends `c` modifiable and binds `ref mut T x = mut k.atMut(cur);`. `break`, `continue` and `return` in `S` function as in any loop. `c` During the loop cannot be changed (Chapter 5, sentence 5.2).

## 3. Built-in methods of primitive types and string

**R-13.11 (Numbers).** For each integer and floating point type `N`:

| Member | Significance |
|---|---|
| `N::MIN`, `N::MAX` | Minimum and maximum value (for floating point: the smallest and the largest finite value, `N::MIN` is `-N::MAX`) |
| `n.toString()` | Decimal representation; for floating point, the shortest one giving an exact reading `n` |
| `N::parse(string s)` | reads a number in the spelling of the literals (chapter 2), without delimiter `_`; throws `FormatException` if `s` is not a valid number or does not fit in `N` |
| `N::tryParse(string s)` | As `parse` but delivers `N?` (`null` instead of exception) |
| `n.abs()`, `a.min(b)`, `a.max(b)` | Amount, minimum, maximum; `abs` of `N::MIN` is an overflow (Chapter 4, R-4.14) |

Floating point text is read in exactly rounded (IEEE 754, to the next representable number).

For each integer type `N` (`i8`, `i16`, `i32`, `i64` and `ui8`, `ui16`, `ui32`, `ui64`) there are additionally the instance methods `N? tryAdd(N b)`, `N? trySub(N b)` and `N? tryMul(N b)` calculating the mathematical sum, difference or product of receiver and argument. If the result is in the closed range from `N::MIN` to `N::MAX`, they provide this value, otherwise `null` This applies equally in debug and release, even if there is a negative difference for an unsigned type.

**R-13.12 (Char).** `c.isLetter()` `c.isDigit()`, `c.isWhitespace()`, `c.isUpper()`, `c.isLower()` according to the Unicode characteristics; `c.toUpper()`, `c.toLower()`; `c.toString()`.

**R-13.13 (String).** In addition `length`, `s[i]`, `byteLength` and `byteAt` (Chapter 4, R-4.19):

| Methodology | Result |
|---|---|
| `substring(i64 start, i64 end)` | Signs from `start` to before `end` |
| `indexOf(string part)`, `indexOf(string part, i64 start)` | `i64?` Position of first occurrence or `null`; with `start` the search begins at that position, the result still counts from the beginning. `start` outside `0..length` is an `IndexError` |
| `startsWith`, `endsWith`, `contains` | `bool` |
| `split(string sep)` | `string[]` |
| `trim()`, `toUpper()`, `toLower()` | `string` |
| `replace(string old, string new)` | `string` all occurrences replaced |
| `bytes()` | `byte[]` UTF-8 bytes as a copy |
| `string::fromUtf8(Slice<byte> b)` | `string`; throws `FormatException` at invalid UTF-8 |
| `string::join(string sep, Slice<string> parts)` | `string` |

Strings are `Equatable`, `Comparable` and `Hashable`.

## 4. Cres.text

`new StringView(text)` creates an immutable view of a string, which keeps the common source code alive even when the original variable is reoccupied or leaves its scope. `length()` `charAt(i)`, `indexOf(part)` and `slice(start, end)` count as `string` Unicode scalar values. The end of a range is exclusive. Invalid ranges and indices lead to one `IndexError`.

`slice` `trim()`, `trimEnd()` and `split(sep)` provide views of the same memory. Empty parts are preserved when splitting. `startsWith` and `endsWith` check the section directly. `toString()` provides its contents as a separate string.

`splitOnce(sep)` provides a nullable pair `(StringView, StringView)?`. The views include the text before and after the first hit. Additional separators remain in the right part. If there is no hit, the result is `null`; a hit at the end provides an empty right view. The empty separator hits at the beginning.

**R-13.14 (StringBuilder).** Build a string gradually:

```
export class StringBuilder {
public:
    constructor();
    nodiscard i64 length();                       // Number of characters so far
    void append(string s) mut;
    void appendChar(char c) mut;
    void appendLine(string s) mut;                // Includes a line break
    void clear() mut;
    nodiscard string toString();
}
```

## 5. Cres.fmt

**R-13.15.** Help for text output, if it goes beyond `toString()`:

| Function | Result |
|---|---|
| `Fmt::padLeft(string s, i64 width)`, `Fmt::padRight(…)` | Filled with spaces to `width` characters |
| `Fmt::hex(i64 n)`, `Fmt::hex(ui64 n)` | hexadecimal, without prefix |
| `Fmt::fixed(f64 x, i32 digits)` | Floating point with fixed number of decimal places, correctly rounded |

## 6. Cres.collections

Vectors (`T[]`) are built in. Their methods and the collections `Map` and `Set` are here.

**R-13.16 (Vectors).** For `T[] v`:

| Methodology | Significance |
|---|---|
| `push(own T x) mut`, `insert(i64 i, own T x) mut` | Add, insert |
| `pop() mut`, `remove(i64 i) mut` | `own T` removes the last or `i` th element |
| `clear() mut` | Release all elements |
| `ref T? first()`, `ref T? last()` | Borrow to the first or last element, `null` with empty vector |
| `contains(T x)`, `indexOf(T x)`, `indexOf(T x, i64 start)` | request `T : Equatable<T>`; `indexOf` delivers `i64?`, with `start` the search begins at that position (`start` outside `0..length`: `IndexError`) |
| `sort() mut` | Ascending, stable; required `T : Comparable<T>` |
| `sortBy(Func<T, T, i32> cmp) mut` | Stable after `cmp` |

`pop` and `remove` on an empty vector or with invalid index are program errors.

`sort` and `sortBy` merge from the bottom up: first runs of length 1, then 2, 4 and so on, each time from left to right. Each comparison compares the next element of the left run (receiver of `compareTo`, first argument of `cmp`) with the next element of the right run; the right element is taken only if the result is greater than zero. Both compilers therefore call `compareTo` and `cmp` with the same arguments in the same order, and sorting needs time proportional to `n log n`. If a comparison throws an exception, the vector keeps its previous order.

**R-13.17 (Map).**

```
export class Map<K : Hashable & Equatable<K>, V> {
    import Iterable<Entry<K, V>, i64>;
public:
    constructor();
    nodiscard i64 length();
    nodiscard bool contains(K key);
    ref V? get(K key);                        // null if key is absent (V-13.5)
    ref mut V at(K key) mut;                  // Program error if key is absent
    void put(own K key, own V value) mut;     // Replaces the existing value and releases the old one
    V? remove(K key) mut;                     // Removes and returns the value
    void clear() mut;
}

export class Entry<K, V> {
public:
    K key;
    V value;
}
```

Entries are passed through in insert order (V-13.2); `put` with an existing key retains the position.

`Map` has two methods `at`: its own `at(K key) mut` and, from `Iterable` (R-13.9), `at(i64 cursor)`. Which one a call means is decided by the resolution of R-7.17 from the type of the argument, not from whether the receiver is mutable: for `Map<string, V>`, `m.at(c)` with a cursor `c` yields the entry on a mutable map as well. If `K` itself is `i64`, `m.at(x)` means the key (the class's own method takes precedence over the imported one) and requires a mutable map; the entries are then traversed with `for`.

**R-13.18 (Set).** `Set<T : Hashable & Equatable<T>>` with `add(own T x) mut`, `contains(T x)`, `remove(T x) mut`, `clear() mut`, `length()`; iterable in insertion order.

`Set<T>` Implemented `Equatable<Set<T>>` Two sets are exactly the same if they contain the same elements, irrespective of the order of insertion.

| Operation | Elements and iteration order of the new set |
|---|---|
| `a.intersect(b)` | All elements from `a`, which are also included in `b`, in the order of `a`. |
| `a.unite(b)` | All elements from `a`, followed by the additional elements from `b` in their order. |
| `a.subtract(b)` | All elements from `a`, which are missing in `b`, in the order of `a`. |

Both operands remain intact. Membership can be changed independently in any quantity. Objects taken remain alive until their last entry is removed. For identical elements from both operands, the result retains the entry `a`.

## 7. Cres.io and cres.env

**R-13.19 (Files).**

```
export class File {
public:
    static own File open(string path);         // Throws IOException
    nodiscard string readAllText();            // Reads UTF-8 and throws FormatException for invalid UTF-8
    nodiscard byte[] readAllBytes();
    static void writeText(string path, string text);
    static void writeBytes(string path, Slice<byte> data);
    static bool exists(string path);           // Whether a regular file exists (V-13.8)
    destructor();                              // Closes the file
}
```

`SaveFile::open(string path)` opens a write operation in its own temporary file in the destination directory. `writeText(string text)` attaches UTF-8 text, `writeBytes(Slice<byte> data)` attaches bytes. Only `commit()` makes the complete content visible by atomic renaming on the destination path.

`cancel()` and the destructor discards an open write operation, even when a block is left by an exception; a write or commit error terminates the operation with a `IOException`. Further write or commit attempts on a completed task also throw a `IOException`. `cancel()` can be called several times.

**R-13.20 (Lists and paths).** `Dir::list(string path)` provides the names of the entries sorted (V-13.2); `Dir::exists`, `Dir::create`. `Path::join(a, b)`, `Path::fileName(p)`, `Path::extension(p)`, `Path::parent(p)`, `Path::absolute(p)` (V-13.8). Paths use `/` as a disconnector; the library converts to Windows.

`Dir::entries(string path)` provides the immediate entries as `DirEntry[]` in the same name order as `Dir::list`.Each entry contains `name`, the path `path` with the transferred directory as a basis and the file type `kind` (`FileType::File`, `Directory`, `Symlink` or `Other`). Symbolic links are of type `Symlink` regardless of destination. An empty directory gives an empty vector. A read error triggers a `IOException`.

`new Path(text)` creates an unchanging path. `toString()` provides its normalized spelling with `/`. Normalization also accepts back strokes, removes excess separators and `.` and resolves `..` purely textually. Leads `..` remain in relative paths. An empty path and `new Path()` stand for `.`. Roots follow the rules of the platform, on Windows including drives and UNC shares.

`Path? relativeTo(Path baseDir)` provides the remaining path components for a path below `baseDir` and for the same path `.`.If the path is outside the base or if the roots are different, the result is `null`. The comparison does not require file access, so `new Path("app/src/main.cres").relativeTo(new Path("app"))` gives the path `src/main.cres`.

**R-13.21 (Console).** `print(text)` writes `text` with line break to the standard output (V-13.4). `Console::write(text)` without line break, `Console::error(text)` to the error output, `Console::readLine()` delivers `string?` (`null` at the end of the input). `Console::read(count)` (added in M20) reads exactly `count` bytes, fewer only at the end of the input, and delivers them as text in UTF-8, with invalid bytes replaced by U+FFFD as in `cres.process`; at the end of the input it delivers `""`. A negative `count` throws `ArgumentException`. `readLine` and `read` share one buffer, so a program can read a header line by line and then a body of known length, as the Language Server Protocol requires. Before either waits for input, output written so far with `print` and `Console::write` is visible, and `Console::write` makes its text visible at once, even while another thread waits for input; a program may answer each line before the input ends.

**R-13.22 (Environment).** `Env::get(string name)` delivers `string?`. `Env::os()` delivers `Os::Windows`, `Os::Linux` or `Os::MacOS`. There is no `exit` (V-13.3).

**Command lines in cres.env.** `new CommandLineParser(befehl, beschreibung)` declares a command. `addPositional(name)` adds a duty argument, `addFlag("--name", hilfetext)` a switch without value. `helpText()` generates the help from this information.

`parse(Slice<string> args)` expects the arguments after the command name and delivers a new one `CommandLineResult`; if successful, `positional` contains the values in call order, `isSet("--name")` checks a switch. `-h` and `--help` set up `helpRequested`. After `--` all other words are considered positional arguments. `error` The output and the exit code determine the calling program.

`new ElapsedTimer()` from `cres.env` starts a monotonous stopwatch. `elapsed()` provides the elapsed time in whole milliseconds as `i64`. `start()` resets the starting point. `restart()` provides the duration of the completed interval and uses the same measuring point as the beginning of the next one. Changes in the date, time or time zone do not affect the measurement. `0`.

## 8. What a self-translating compiler covers with it

| Task in the compiler | Library |
|---|---|
| Find and read source files | `Dir::list`, `File::open`, `readAllText` |
| Lexa | `string` accesses, `char.isLetter()` etc., `i64::parse`, `f64::parse` |
| Symbol and type tables | `Map`, `Set`, `Hashable` |
| Error messages | `StringBuilder`, `toString()`, `Console::error` |
| Issuance of the interim representation | `File::writeBytes`, `Fmt` |
| `cres.yaml` Reading | a small own parser for the required YAML subset in the compiler, not in the standard library |

## 9. Extension beyond the first cut (working position)

The first cut remains unchanged until the compiler translates itself, and the library grows in packages under `cres` (V-13.9). This section describes the status of work.

**Translation rules when porting from other languages.** It is not the API that is copied, but the concept adapted to Cres:

| Model concept | Cres correspondence |
|---|---|
| `Option`/`Maybe`/`Optional` (Rust, Swift, Java) | Do not port: `T?` with flow analysis (Chapter 6) |
| `Result<T, E>` (Rust) | Do not port: Exceptions for expected errors, `try…` provide variants `null` (R-13.4) |
| `into_iter` vs. `iter` (Rust) | borrowing methods (`ref`); using consumable variants `own` – the ownership test enforces correctness |
| Lazy Iterators / LINQ / Kotlin Sequences | Adapters over the cursor protocol `Iterable<T, C>`; they hold a borrow on the source, lifetime = block (R-5.17) |
| RAII / `use` / `defer` (C++, Kotlin, Go) | Destructors; pattern is `SaveFile` (R-13.19) |
| GC-dependent APIs (Finalizer queues, cyclic `WeakRef`s) | Do not port: no garbage collector |
| Determinism | Continue (V-13.2): insertion order, stable sorting, seedable random |

**Roadmap.** Phase A runs alongside M6 and can be written in Cres; phase B follows after self-translation; phase C only with the thread library (version 1 is simply threaded, design decisions section 12).

| Phase phase | Package | Content | Models |
|---|---|---|---|
| A | `cres.collections` (upgrading) | `Vectors` (Section 11), `Deque` and `Map.getOrPut` (Section 15), **defined**; views (`chunked`, `windowed`, `zip`) in `cres.iter` (section 23, **specified**, implemented in M13) | Rust `Vec`, Go `slices`, C++ `<algorithm>`, Kotlin, Python |
| A | `cres.math` | `sqrt` `floor`/`ceil`/`trunc`/`round`, `clamp`, `PI`/`E` and the transcendental functions (Section 12, **defined**; transcendental functions platform dependent) | Rust `f64`, Java `Math` |
| A | `cres.random` | Seedable random, `shuffle` (Section 10, **set**) | Rust `rand`, Go `math/rand` |
| A | `cres.text` (upgrading) | `Text`: `lines`, `removePrefix`/`removeSuffix`, `repeat`, `splitLimit`, `isBlank`, `substringBefore`/`substringAfter`, `capitalize`, `toUpperCase`/`toLowerCase` (Section 13, **defined**) | Kotlin, Python, Java, C# |
| A | `cres.io` (upgrading) | File operations and buffered reading with `TextReader` (Section 14, **specified**); modification time `File::modified` (section 20, **specified**, implemented in M13) | Java `BufferedReader`, Go `os` |
| B | `cres.iter` | `map` `filter`, `take`, `flatMap`, `chain` over `Slice<shared T>` (Section 13, **defined**); views (section 23, **specified**, implemented in M13) | Rust Iterator, Kotlin Sequence, C++20 ranges |
| B | `cres.regex` | linear time, no catastrophic backtracking (section 21, **specified**, implemented in M13) | RE2 (Go) |
| B | `cres.json` | Typical tree, `parse` and `stringify`, parse error with row and column (section 16, **set**). | Go `encoding/json`, Rust `serde_json` |
| B | `cres.time` | `Duration`, monotonic `Instant`, `SystemTime`, `DateTime` in UTC and local time (section 20, **specified**, implemented in M13) | Rust `std::time`, Java `java.time` |
| B | `cres.encoding` | Base64, Hex, UTF-16 (section 22, **specified**, implemented in M13) | Go, Rust |
| B | `cres.hash` | SHA-256 for the checksums in `cres.lock` (section 18, **specified**, M9); open: further algorithms | Rust `sha2`, Go `crypto/sha256` |
| C | `cres.sync` | `Thread`, `Task`, `Scope`, `ThreadPool`, channels; values move by `own` through the channel; locks and atomics (section 19, **specified**, M11, M12 and M25) | Go, Rust |
| A | `cres.process` | synchronous `Process::run` with input and output as text (section 17, **defined**, used for `crescc build` and `crescc test`, M8) | Go `os/exec`, Rust `std::process` |
| C | `cres.process` (upgrading), `cres.net` | concurrent subprocesses with streams (section 24, **specified**, M14); TCP, UDP and name resolution (section 25, **specified**, M15); TLS (section 26, **specified**, M18); HTTP/1.1 client and server (section 27, **specified**, M18) | Go `os/exec`, Go `net`, Rust `std::net`, Rust `reqwest` |

Consciously not ported `Optional`/`Result` types, reflection, expression trees and `exit` (V-13.3). Transcendent functions in `cres.math` are not bit-like across platforms; the determinism promise (V-13.2) applies to them only within one platform.

## 10. Cres.random

Seedable pseudo-random, deterministic and the same in both modes (V-13.9). Incorporated with `using cres.random.Random;`. The algorithm is defined so that each implementation delivers the same sequence; thus, the FCres fuzzing can also be ported reproducibly to Cres.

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

The condition is four `ui64`-Words `s0` up to `s3` All arithmetic in this package counts modulo 264; the library avoids overflow ()R-4.14), so that debug and release modes show the same behavior (R-12.5). Sliding is logical; slid bits are omitted (R-4.16). `rotl(x, k)` is `(x << k) | (x >> (64 - k))`.

**Seeding (SplitMix64).** Excise `seed` The four state words are created: `z = seed`; then per word:

```
z = (z + 0x9E3779B97F4A7C15) mod 2⁶⁴
z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) mod 2⁶⁴
z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) mod 2⁶⁴
sᵢ = z ^ (z >> 31)
```

`seed = 0` The state is never completely zero: the constant is odd, and a word can only be used for a single `z`-value become zero.

**Step (`xoshiro256**`).** `nextUi64()` returns

```
result = (rotl((s1 * 5) mod 2⁶⁴, 7) * 9) mod 2⁶⁴
t = (s1 << 17) mod 2⁶⁴
s2 ^= s0;  s3 ^= s1;  s1 ^= s2;  s0 ^= s3;  s2 ^= t
s3 = rotl(s3, 45)
```

and gives `result` Same seed is the same sequence, on each platform and in both modes.

**R-13.24 (Drawing numbers).**

| Methodology | Behaviour |
|---|---|
| `nextUi64()` | the nearest 64-bit value after R-13.23 |
| `nextInt(bound)` | is equal in `0` to `bound − 1`, without modulo-bias. `bound ≤ 0` is a program error (`FailError`); with `b = cast<ui64>(bound)` and `threshold = ((ui64::MAX % b) + 1) % b` is drawn `x = nextUi64()` until `x ≥ threshold`; the result is `cast<i64>(x % b)`. Expect a maximum of two trains. |
| `nextFloat()` | `cast<f64>(nextUi64() >> 11) / 2⁵³`, evenly distributed in `[0, 1)` with 53 bit resolution |
| `nextBool()` | `(nextUi64() >> 63) == 1` The top bit of the drawn number |

**R-13.25 (Mixing).** `shuffle<T>(mut T[] v)` mixes a vector with Fisher-Yates from rear to front: for `i` from `v.length − 1` to `1`, draw `j = nextInt(i + 1)` and change places `i` and `j`. An empty vector remains unchanged. The result is a permutation; with the same seed, the same order.

The exchange is done by taking out and putting in (`remove`/`insert`, R-13.16), not by exchanging two indices: it is not moved out of elements (V-3), and `swap(mut v[i], mut v[j])` is always considered to be overlapping (Chapter 5, Section 7). The elements are moved; `shuffle` works for any element type, including `own` objects. Fixed arrays cannot be mixed in version 1 because a slice must not change the length (set 5.2).

## 11. Cres.collections: vector algorithms (upgrading)

Static generic methods of the class `Vectors`, incorporated with `using cres.collections.Vectors;` Pure Cres source text (V-13.9, V-13.10); the methods complement the built-in vector methods (R-13.16). They stand up as auxiliary classes instead of built-in methods `T[]`, so that both compilers treat them equally (V-13.10).

**R-13.26 (Vectors, Search and Compare).**

```
export class Vectors {
public:
    static i64? binarySearch<T : Comparable<T>>(Slice<T> s, T x);
    static i64 lowerBound<T : Comparable<T>>(Slice<T> s, T x);
    static i64 upperBound<T : Comparable<T>>(Slice<T> s, T x);
    static i64? findIndex<T>(Slice<T> s, Func<T, bool> predicate);
    static i64? findLastIndex<T>(Slice<T> s, Func<T, bool> predicate);
    static bool equals<T : Equatable<T>>(Slice<T> a, Slice<T> b);
    static void reverse<T>(mut T[] v);
    static void retain<T>(mut T[] v, Func<T, bool> keep);
    static void dedup<T : Equatable<T>>(mut T[] v);
}
```

| Methodology | Behaviour |
|---|---|
| `binarySearch(s, x)` | binary search in the **ascendingly sorted** slice `s` (Comparable); provides the position of a hit or `null`. Empty slice: `null`. |
| `lowerBound(s, x)` | First index in the ascending slice with `s[i].compareTo(x) >= 0`, otherwise `s.length`. |
| `upperBound(s, x)` | First index in the ascending slice with `s[i].compareTo(x) > 0`, otherwise `s.length`. |
| `findIndex(s, predicate)` | Search the slice in ascending index order and provide the smallest matching index or `null`. |
| `findLastIndex(s, predicate)` | Search the slice in descending index order and provide the largest matching index or `null`. |
| `equals(a, b)` | Elemental comparison of two slices (equatable); `true` with the same length and the same elements in the same order. fills the gap that arrays do not have a `==` (V-4.8). |

Both limits are relative to the slice and require logarithmically many comparisons. `0` All with `x` equally comparative elements lie in the semi-open region `[lowerBound(s, x), upperBound(s, x))`. Missing `x`, both provide the same insertion position.

`findIndex` and `findLastIndex` count indices from the beginning of the handed slice, both calling up the predicate exactly once for each item visited and ending the search immediately as soon as it delivers `true`. With an empty slice, both deliver `null`, without calling the predicate.

**R-13.27 (Changeable algorithms).** `reverse` `retain` and `dedup` change a vector in place:

| Methodology | Behaviour |
|---|---|
| `reverse(v)` | reverses the order; an empty vector and one with an element remain unchanged |
| `retain(v, keep)` | retains only those elements for which `keep` is true; the others are released; the order of those retained remains. |
| `dedup(v)` | removed **consecutive** duplicates (equatable); non-consecutive identical elements are preserved |

Elements are not moved out of (V-3), and `swap` on two indices is always considered to be overlapping (Chapter 5, Section 7). `reverse` therefore takes all elements out of the vector and puts them back. `retain` and `dedup` make one pass over the vector: `keep` or `equals` sees each element as a view, a discarded element is released at once, before the next call, and at the end the retained elements close up. `Vectors` has two built-in private helpers for this, because a vector with empty places cannot be expressed in the language. The elements are moved; the methods work for each element type, including for `own` objects, and need time proportional to the length. If `keep` throws an exception in `retain`, the vector afterwards holds the elements kept so far, followed by the current element and all elements not yet visited, in their previous order; the elements already discarded are released. The same holds if `equals` throws an exception in `dedup`. A slice must not change its length (sentence 5.2), therefore the methods take `mut T[]` and not `mut Slice<T>`; fixed arrays cannot be changed in this way.

The constraints are examined at the call (R-7.26). `binarySearch`, `lowerBound` and `upperBound` request `Comparable`, `equals` and `dedup` request `Equatable`.

**R-13.37 (Transcendents).** `Math.pow(f64 x, f64 y)` `Math.exp(f64 x)`, `Math.log(f64 x)`, `Math.sin(f64 x)`, `Math.cos(f64 x)` and `Math.tan(f64 x)` are present as built-in (`fail("eingebaut")`, Dispatch in `stdlib.rs` above `cres.math.Math`); the results are platform-dependent and not bit-like, deterministic within a platform; both modes run the same.

**R-13.38 (Counting).** `Vectors.count<T : Equatable<T>>(Slice<T> s, T x)` The number of occurrences of `x` in `s`; an empty slice results `0` Conditions: `T : Equatable<T>` (R-7.26).

**R-13.39 (Predicates).** `Vectors.any<T>(Slice<T> s, Func<T, bool> predicate)` `Vectors.all<T>(…)` and `Vectors.none<T>(…)` test a slice for a predicate; `any` terminates at the first true result, `all` provides the judgment of all elements. For an empty slice: `any` → `false`, `all` → `true`, `none` → `true`.

## 12. Cres.math

Floating point aids for: `f64`, integrated with `using cres.math.Math;` The rounding and limiting functions are pure Cres source text, `sqrt` is installed ()V-13.11All functions behave the same in both modes ()V-13.9). `abs` `min` and `max` already exist as methods of number types (R-13.11) and are not repeated here.

**R-13.28 (Math, Constants and Rounds).**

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

| Function | Behaviour |
|---|---|
| `sqrt(x)` | correctly rounded square root (IEEE 754). `x < 0`: NaN. `sqrt(±0) = ±0`, `sqrt(+∞) = +∞`, `sqrt(NaN) = NaN`. |
| `floor(x)` | Maximum integer ≤ x |
| `ceil(x)` | Minimum integer ≥ x |
| `trunc(x)` | Integer component direction zero |
| `round(x)` | next integer; away from zero at exactly .5 (2.5 → 3, −2.5 → −3) |

The rounding functions provide exact integer values; for all of them, NaN remains NaN, ±∞ remains ±∞, and ±0 remains ±0 (the sign of zero is retained).

**R-13.29 (clamp).** `clamp(x, lo, hi)` limits x to the interval `[lo, hi]`: smaller than lo → lo, larger than hi → hi, otherwise x. `lo <= hi` is required; `lo > hi` is a program error (`FailError`).

Transcendent functions (`pow`, `exp`, `log`, `sin`, `cos`, `tan`) are defined by R-13.37 (section 12); the result is platform dependent and not bit-like.

## 13. Cres.text: Text helps (extension)

Static methods of the class `Text` on `string`, integrated with `using cres.text.Text;` Pure Cres source text (V-13.9, V-13.10) following the pattern of `Fmt` (R-13.15); they complement the built-in string methods (R-13.13), without changing the first cut.

**R-13.30 (Text text).**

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

| Methodology | Behaviour |
|---|---|
| `lines(s)` | Divided s into rows. Separator is `\n`; one `\r` immediately preceding it is omitted (CRLF). Blank rows remain; a final `\n` does not produce an additional empty row. For `""`, the result is an empty vector. |
| `removePrefix(s, prefix)` | removes prefix from the beginning if s starts with it; otherwise, s remains unchanged. An empty prefix leaves s unchanged. |
| `removeSuffix(s, suffix)` | removes suffix from the end if s ends with it; otherwise s remains unchanged. An empty suffix leaves s unchanged. |
| `repeat(s, n)` | `n >= 0` is required; `n < 0` is a program error (`FailError`). `n = 0` or an empty s is given `""`. |
| `splitLimit(s, sep, limit)` | divides s to sep into maximum limit parts; the last part contains the undivided remainder. `limit >= 1` and a non-empty sep are required, otherwise program errors (`FailError`). `limit = 1` results `[s]`; if the partial number is less than limit, all parts are supplied. Empty parts remain. |

`lines` and `splitLimit` provide new vectors; the other methods return immutable strings (strings are divided implicitly, R-4.18).

**R-13.40 (Text aids).**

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

| Methodology | Behaviour |
|---|---|
| `isBlank(s)` | delivers `true`, if s is empty or consists only of whitespace; otherwise `false`. |
| `substringBefore(s, delimiter)` | provides the part of s before the first occurrence of delimiter; if delimiter is missing, s remains unchanged. |
| `substringAfter(s, delimiter)` | delivers the part of s after the first occurrence of delimiter; if delimiter is missing, the part is empty. |
| `capitalize(s)` | delivers s with first letter large and the rest small; with empty s, s remains empty. |
| `toUpperCase(s)` | It gives s in capital letters. |
| `toLowerCase(s)` | It gives s in lower case. |

`substringBefore` and `substringAfter` are implemented above `splitLimit` with `limit = 2`; an empty delimiter or `limit < 1` is, as in `splitLimit`, a program error (`FailError`). `isBlank` checks over `trim`.

**R-13.41 (Math supplements).**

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

| Methodology | Behaviour |
|---|---|
| `log10(x)` | Logarithm to base 10; platform-dependent, not bit-equal (R-13.37). |
| `hypot(x, y)` | Length of the hypotenuse; platform-dependent, not bit-equal. |
| `atan2(y, x)` | Arcu rod sinus; platform dependent, not bit-equal. |
| `sinh(x)`, `cosh(x)`, `tanh(x)` | Hyperbolic functions; platform-dependent, not bit-equal. |
| `toDegrees(x)` | Conversion degree → Radiant: `x * 180 / PI`. |
| `toRadians(x)` | Conversion radians → degrees: `x * PI / 180`. |

The transcendents (`log10`, `hypot`, `atan2`, `sinh`, `cosh`, `tanh`) are present as incorporated (`fail("eingebaut")`, Dispatch in `stdlib.rs` above `cres.math.Math`); `toDegrees` and `toRadians` are pure Cres source text (arithmetic above `Math::PI`).

**R-13.42 (Lazy iterators).**

```
export class Iter {
public:
    static shared T[] map<T>(Slice<shared T> source, Func<shared T, shared T> f);
    static shared T[] filter<T>(Slice<shared T> source, Func<shared T, bool> p);
    static shared T[] take<T>(Slice<shared T> source, i64 n);
    static shared T[] flatMap<T>(Slice<shared T> source, Func<shared T, shared T[]> f);
    static shared T[] chain<T>(Slice<shared T> source, Slice<shared T> second);
}
```

The elements are: `shared T`: A result shares it with the source (counter + 1,) V-9And instead of moving them out of it.R-5.3. With `Slice<T>` and `T[]` would be any `push(source[i])` a move from one element and rejected. Each method yields a new vector; the evaluation is not delayed. For basic values and `string` does not change `shared`. A lambda for `flatMap` yields `shared T[]` (vectors distinguish the shape of their elements, R-4.31).

| Methodology | Behaviour |
|---|---|
| `map(source, f)` | delivers a new element per source element under `f`; order and length are preserved. |
| `filter(source, p)` | It is the source elements for which `p` is true. |
| `take(source, n)` | provides the first `n` source elements (n does not exceed the length). |
| `flatMap(source, f)` | concatenates the sequence of each element (`f` provides an array); length is obtained from the subsets. |
| `chain(source, second)` | Source followed by `second`; the elements of both sources in order. |

Porte: Rust `Iterator`, Kotlin Sequence, C++20 ranges.

## 14. Cres.io: File operations (extension)

The class `File` (R-13.19) receives additional static methods for file operations on paths. They are built-in (`fail("eingebaut")`, file system access as in `File`/`Dir`); as an Cres class, both compilers treat the signatures the same, no M6 divergence (V-13.10) arises. Throwing errors `IOException` (R-13.4).

**R-13.31 (File operations).** In addition to R-13.19:

```
static void appendText(string path, string text);
static i64 copyFile(string from, string to);
static void moveFile(string from, string to);
static void delete(string path);
static i64 size(string path);
static own TextReader openTextReader(string path);
```

| Methodology | Behaviour |
|---|---|
| `appendText(path, text)` | attaches text as UTF-8 to the file; a missing file is created. `IOException` for spelling errors. |
| `copyFile(from, to)` | copies the file from nach to (an existing to is replaced) and provides the number of copied bytes. `IOException`, if from is missing. |
| `moveFile(from, to)` | Names from after to (an existing to be replaced). `IOException`, if from is missing. |
| `delete(path)` | remove the file. `IOException`, if it is missing. |
| `size(path)` | File size in bytes. `IOException`, if it is missing. |
| `openTextReader(path)` | Opens the file for buffered reading of UTF-8. Each call provides its own reader at the top of the file. `IOException` with the affected path. |

`copy` is a keyword (chapter 7), therefore the methods are called `copyFile` and `moveFile`. use paths `/` as separators; the library converts to Windows (R-13.20).

`cres.io.TextReader` keeps the file open until the reader is destroyed. `nodiscard string? readLine() mut` Read the next line. `Text::lines` (R-13.30) LF separates the lines. One CR immediately before LF is omitted, every other CR remains, even at the end of the file. A blank line gives `""`. After the last line and an empty file, each one provides a further call `null`. A final LF does not generate an additional line. Invalid UTF-8 throws a `FormatException` when reading the affected line.

The modification time follows with `cres.time` as `File::modified` (R-13.52, section 20).

## 15. Cres.collections: Deque and getOrPut (extension)

**R-13.32 (Dequeque).** `Deque<T>` is a double-sided queue, integrated with `using cres.collections.Deque;` Pure Cres source text (V-13.9), vector-based and iterable.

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

| Methodology | Behaviour |
|---|---|
| `pushBack(x)` / `pushFront(x)` | hangs x at the rear or front (takes over `own T`) |
| `popBack()` / `popFront()` | Removes and delivers the rear or front element (`own T`) and a program error (`IndexError`) on an empty deque. |
| `front()` / `back()` | Borrow on the front or rear element, `null` with empty deque |
| `length()` / `isEmpty()` / `clear()` | Number, blank test, release all elements |

The iteration (`Iterable<T, i64>`) runs from front to back in insert order. The elements are moved; `Deque` works for any element type, including `own` objects. The reference is vector-based: operations at the beginning (`pushFront`, `popFront`) require linear time (V-13.10); a constant-time ring buffer would be a later built-in variant.

**R-13.33 (getOrPut).** `Map<K, V>` (R-13.17) is given:

```
ref mut V getOrPut(own K key, Func<V> factory) mut;
```

If the key is missing, `factory()` is called, the value is inserted and its borrow returned; the factory is called **only** in the missing case. The return value is a variable borrow (`ref mut V`). `getOrPut` is built-in (`fail("eingebaut")`) for it to work for `own` keys as well – a pure Cres version would have to reuse the key after `put`, which is not possible with shifted `own` keys. As an Cres method, both compilers treat the signature the same way (V-13.10).

## 16. Cres.json

**R-13.34 (JSON tree).** A `Json` node has exactly one of the six types `JsonKind`. An array has its elements, an object has its field values. `append` and `addMember` take ownership of the transferred node. The field names are unique. `addMember` throws one `ArgumentException` at an existing key and leaves the object unchanged.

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

`length()` Counts the elements of an array or the fields of an object. `at(index)` Provides a borrow on an array element. `keyAt(index)` Provides the field name at the specified position in insert order. Both indices start at 0. `get(key)` returns a borrow to the field value or Cres-`null` if the key is missing; an existing field with JSON-`null` returns a node of the type `JsonKind::Null`. Keys are compared according to the decoded string contents. Calls for the wrong type of node are program errors. Invalid indices lead to a `IndexError`.

Numbers store their valid JSON numerical text including sign, decimal places and exponent. `fromNumber(text)` checks exactly one number according to R-13.35 without surrounding void space and throws it `JsonParseException`. `asNumberText()` provides the original spelling, which means that numbers outside of the built-in Cres number types are also exactly preserved. Callers can convert the text with `tryParse` into a matching Cres number type if necessary.

**R-13.35 (Reading).** `Json::parse` reads exactly one JSON value from an Cres`string`. Any node type may be at the root. Outside strings, spaces, tabs, CR and LF are considered to be voids. Literals `null`, `true` and `false`. Arrays separate values with commas, objects separate fields with commas and set a colon between the key written as a string and its value, both containers may be empty, a final comma, a duplicate key, a comment, a BOM or other text after the value are syntax errors.

```text
number = '-'? ('0' | [1-9][0-9]*) ('.' [0-9]+)? ([eE] [+-]? [0-9]+)?
```

Strings are in double quotes. Allowed escapes are `\"`, `\\`, `\/`, `\b`, `\f`, `\n`, `\r`, `\t` and `\u` with exactly four hexadecimal digits. A high surrogate must be followed immediately by a low surrogate written as `\u`. The pair yields a Unicode scalar value, and individual surrogates and unmasked control characters from U+0000 to U+001F are syntax errors.

A syntax error flips `JsonParseException`. `line` and `column` begin at 1 and denote the point of failure in Unicode scalar values. CR, LF and CRLF each count as a line break. In the case of a double key, it points to the opening quotation mark of the second key.

Up to 128 simultaneously open arrays and objects are allowed. A container at the root counts as one. Scalars do not increase the nesting depth. `parse` With the 129th opening container throws a `JsonParseException` at its opening bracket.

**R-13.36 (Letters).** `Json::stringify` outputs compact JSON. Arrays follow the order of elements, objects follow the order of insertion, numbers are output in their stored spelling, strings and keys are placed in quotation marks. Quotations and re-strokes shall be masked; control characters from U+0000 to U+001F shall appear as `\u00xx` with lower case hex digits; the remaining Unicode scalar values shall appear directly; if the nesting depth specified in R-13.35 is exceeded `stringify`, a `ArgumentException` shall be thrown.

## 17. Cres.process: Processes (extension)

A compiler that generates C and calls a C compiler must be able to start other programs and find its own files (implementation plan, M8). This section sets a **synchronous** form for this: the caller waits until the process ends. `run` collects the outputs, `call` passes through the console. Concurrent processes with streams are specified in section 24. The methods are built-in (`fail("eingebaut")`, as `File` and `Dir`); as Cres classes, both compilers treat the signatures equally (V-13.10).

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

`run` starts `program` with the arguments `args`, gives it `input` as UTF-8 on the standard input, waits for its end and provides exit code, standard output (`output`) and error output (`errorOutput`). The following shall apply:

| Point | Settlement |
|---|---|
| Program | A name without a path separator is searched in the search path of the system ()`PATH`; under Windows may `.exe` A path with disconnector applies relative to the caller's working directory, not to `workDir`. |
| Arguments | They reach the program unchanged as individual arguments; there is no shell involved. On Windows, they are written to the command line according to the rules of the C runtime of Windows. |
| Working list | `workDir` in the case of `null` that of the caller. the environment variables are inherited. |
| Exit code | the exit code of the process; it ends with a signal (POSIX), `128` plus the signal number |
| Expenditure | Standard and error outputs are fully collected, even if they are large; the call does not jam; bytes that are not valid UTF-8 are replaced by U+FFFD; the number of substitute characters created is not specified. |
| `call` | like `run`, but the process inherits the caller's default input, output and error output; only the exit code comes back. If the caller ends while it waits (for example because another program terminates it), the system also terminates the started process on Windows and Linux; that process's own child processes are not affected. |
| Error | If the process cannot be started (program not found, `workDir` Missing, tosses `run` one of the following: `IOException` with `program` as a path ()V-13.12An exit code unequal to 0 is not an error of `run`. |

**R-13.44 (Program path).** `cres.env.Env` receives `static string executablePath()`: the absolute path of the running program with `/` as separator (R-13.20).In debug mode with interpreter, this is the interpreter, in release mode the translated program.

**R-13.45 (Remove the list).** `cres.io.Dir` receives `static void removeAll(string path)`: It removes the directory `path` with all its contents. Symbolic links and directory references in the tree are themselves removed, their destination remains untouched. If `path` there is no directory (is missing, is a file or a reference) or cannot be removed, `removeAll` throws a `IOException` with the path.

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

`ElapsedTimer` (section 7) measures whole milliseconds. `cres.time` adds durations with nanosecond resolution, a monotonic clock, the system clock and dates with time of day. Only reading the two clocks and the offset of the local time zone is built in (`fail("eingebaut")`); everything else is Cres source (V-13.10). The clocks and the local time zone depend on the machine and on the moment: a program whose output depends on them has several permitted behaviors (R-12.6).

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

`millis()` and `seconds()` truncate towards zero. A result outside `i64` nanoseconds is an overflow (V-13.44). `toString()` writes `PT` followed by hours `H`, minutes `M` and seconds `S`, leaving out parts that are zero; the seconds carry a fraction with at most nine digits and no trailing zeros. A zero duration is `PT0S`, a negative one starts with `-` (`-PT1M30S`); hours are not converted to days.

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

A later `now()` is never smaller than an earlier one, also in another thread if the calls are ordered by R-16.18. Changes of date, time or time zone do not affect the clock. Its origin is unspecified; an `Instant` cannot be converted to calendar time. `since` returns `this − earlier`, `elapsed()` returns `now() − this`.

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

`now()` reads the system clock; it may jump when the clock is set, and its resolution depends on the system. `epochMillis()` and `epochSeconds()` round towards negative infinity, so that they agree with `toUtc()` for times before 1970. `toLocal()` uses the offset of the local time zone at this instant, truncated to whole minutes; if the system cannot tell it, the offset is 0. `atOffset` uses the given offset (−1439 to 1439 minutes, otherwise `ArgumentException`). `toString()` is `toUtc().toString()`, `parse(text)` is `DateTime::parse(text).toSystemTime()`.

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

`of` checks every part: month 1 to 12, a day that exists in that month (leap years after the Gregorian rule), hour 0 to 23, minute and second 0 to 59, nano 0 to 999,999,999, offset −1439 to 1439; it also checks that the point in time lies in the range of `SystemTime` (V-13.44). A violation is an `ArgumentException`. `dayOfWeek()` counts from 1 (Monday) to 7 (Sunday), `dayOfYear()` from 1. `toSystemTime()` subtracts the offset. Two `DateTime` values are equal if all parts including the offset are equal; the same instant at different offsets is not equal (compare `toSystemTime()` for that).

**R-13.51 (ISO 8601).** `DateTime.toString()` writes `YYYY-MM-DDThh:mm:ss`, then a fraction `.f` with at most nine digits and no trailing zeros if `nano()` is not 0, then `Z` for offset 0 and `±hh:mm` otherwise. `DateTime::parse` accepts exactly this form with a fraction of one to nine digits and `Z` or `±hh:mm` (`+00:00` and `-00:00` mean offset 0); anything else, including a missing second, a lowercase `t` or `z`, a space instead of `T` and a part outside the ranges of R-13.50, is a `FormatException`.

**R-13.52 (Modification time).** `cres.io.File` receives `static own SystemTime modified(string path)`: the last modification time of the file or directory `path`, as precise as the file system stores it. A missing `path` is an `IOException` (R-13.31). This closes the gap noted in section 14.

## 21. cres.regex: regular expressions (extension)

`cres.regex` matches regular expressions in time linear in the length of the text: the pattern is compiled into a program, and a Pike VM runs all alternatives side by side instead of backtracking. The package is Cres source (V-13.10); nothing is built in.

**R-13.53 (Interface).** `cres.regex` contains:

```
export class RegexException : FormatException {
public:
    i64 position;
    constructor(string message, i64 position);
}

export class Regex {
public:
    static own Regex compile(string pattern);
    static string escape(string text);
    nodiscard string pattern();
    nodiscard i64 groupCount();
    nodiscard bool matches(string text);
    nodiscard own Match? find(string text, i64 from);
    nodiscard own Match[] findAll(string text);
    nodiscard string replace(string text, string replacement);
    nodiscard string replaceFirst(string text, string replacement);
    nodiscard string[] split(string text);
}

export class Match {
public:
    nodiscard i64 start();
    nodiscard i64 end();
    nodiscard string text();
    nodiscard i64 groupCount();
    nodiscard string? group(i64 index);
    nodiscard i64? groupStart(i64 index);
    nodiscard i64? groupEnd(i64 index);
    nodiscard string? named(string name);
}
```

`compile` throws a `RegexException` whose `position` is the index in the pattern where the error was found. `escape(text)` returns a pattern that matches exactly `text`. A `Regex` does not change after `compile` and is transferable (R-16.7).

**R-13.54 (Syntax).** A pattern consists of:

| Form | Meaning |
|---|---|
| a character | itself; the metacharacters `\ . + * ? ( ) [ ] { } | ^ $` must be escaped with `\` |
| `.` | any scalar value except LF |
| `[abc]`, `[a-z]`, `[^…]` | a class: listed characters and ranges, `^` at the start negates; inside, `\` escapes and `\d`, `\w`, `\s`, `\D`, `\W`, `\S` are allowed; a `]` right after `[` or `[^` and a `-` at the start or end are literal |
| `\d`, `\w`, `\s`, `\D`, `\W`, `\S` | digit, word character, white space and their complements (V-13.49) |
| `\t`, `\n`, `\r`, `\f`, `\v`, `\xhh`, `\x{h…}` | tab, LF, CR, form feed, vertical tab, a scalar value in hex (at most `10FFFF`, no surrogate) |
| `^`, `$` | start and end of the text |
| `\b`, `\B` | word boundary and its complement (ASCII) |
| `x*`, `x+`, `x?` | zero or more, one or more, zero or one |
| `x{n}`, `x{n,}`, `x{n,m}` | exactly `n`, at least `n`, `n` to `m` repetitions (`n ≤ m ≤ 1000`, V-13.50) |
| a quantifier followed by `?` | the lazy form of it |
| `xy`, `x|y` | sequence, alternative (lowest precedence) |
| `(x)` | numbered group, counted by its opening parenthesis from 1 |
| `(?<name>x)`, `(?P<name>x)` | named group; it is numbered as well; names follow the rules for identifiers, at most once per pattern |
| `(?:x)` | group without number |

Every other use of `\` before a letter or digit, an unclosed parenthesis or class, a quantifier without operand, a reversed range or a repeated group name is an error of the pattern.

**R-13.55 (Matching).** `matches(text)` is `true` if the whole text matches. `find(text, from)` returns the first match that starts at index `from` or later, chosen by V-13.47, or `null`; `from` outside `0` to `text.length` is an `IndexError`. `findAll(text)` returns the matches from left to right that do not overlap: the next search begins at the end of the previous match, and after an empty match one character later; an empty match directly at the end of the previous match is skipped. In a `Match`, group 0 is the whole match; a group that took no part is `null`; a group inside a repetition holds its last iteration. `group`, `groupStart` and `groupEnd` with an index outside `0` to `groupCount()` are an `IndexError`, `named` with an unknown name is a program error (`fail`).

**R-13.56 (Replacing and splitting).** `replace` replaces every match of `findAll`, `replaceFirst` only the first. In `replacement`, `$n` (one or more digits) and `${n}` insert group `n`, `${name}` the named group, `$$` a `$`; a group that took no part inserts nothing. A `$` in any other form or a group that does not exist is an `ArgumentException`. `split(text)` returns the pieces before, between and after the matches of `findAll`; an empty match at the start or the end of the text adds no empty piece. The empty text gives `[""]`.

**R-13.57 (Running time).** `matches`, `find` and every step of `findAll`, `replace` and `split` take time proportional to the length of the program times the length of the examined text, never more. `compile` takes time proportional to the length of the pattern times the repetition counts in it (bounded by V-13.50).

## 22. cres.encoding: Base64, hex and UTF-16 (extension)

The classes of `cres.encoding` are Cres source (V-13.10). Decoders are strict: anything that the matching encoder would not produce is rejected.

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

The encoding follows RFC 4648 (sections 4 and 5) with the variants of V-13.52.

**R-13.59 (Hex).** `Hex::encode(Slice<byte> data)` returns two lowercase hex digits per byte; `Hex::decode(string text)` accepts upper- and lowercase digits. An odd length is an `EncodingException` at position `text.length`.

**R-13.60 (UTF-16).** `Utf16::encode(string text, bool bigEndian)` returns the UTF-16 code units of `text` as bytes in the given byte order; `Utf16::decode(Slice<byte> data, bool bigEndian)` reads them back. `Utf16::units(string text)` returns the code units as `ui16[]`, `Utf16::fromUnits(Slice<ui16> units)` reads them. An odd number of bytes, a high surrogate without a following low surrogate and a single low surrogate are an `EncodingException`.

## 23. cres.iter: views (extension)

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

**R-13.63 (Start).** `start` starts `program` like `run` (R-13.43: search for the program, arguments without a shell, working directory, inherited environment, `IOException` if the start fails) and returns as soon as the process runs. Its standard input, output and error output are pipes to the caller.

**R-13.64 (Ends).** `takeInput`, `takeOutput` and `takeErrorOutput` return the respective end as a separate `own` value on the first call, `null` afterwards (V-13.54). A taken end stays valid even when its `Child` has been released. An end that has not been taken at the first `wait`, `waitWithin` or at the release of the `Child` is closed by the runtime: the standard input of the process reaches its end, an output is read and discarded from then on; the `take…` returns `null` afterwards (V-13.55).

**R-13.65 (Writing).** `write(text)` writes `text` as UTF-8 to the standard input of the process, `writeLine(line)` writes `line` and an LF. Both wait until everything has been written, do not buffer and return `true`. If the process has closed its standard input or has ended, they return `false`, like `send` (R-16.15); the program receives no signal (V-13.56). Releasing the `ProcessWriter` closes the standard input.

**R-13.66 (Reading).** `readLine()` reads the next line like `TextReader.readLine()` (R-13.31: LF separates the lines, a CR immediately before LF is dropped, a trailing LF produces no further line) and returns `null` when the process has closed the output and everything has been read. `readAll()` reads everything not yet read up to the end of the output; at the end it returns `""`. Both wait until data arrives or the output ends. Bytes that are not valid UTF-8 are replaced by U+FFFD as with `run` (V-13.57). An error while reading throws an `IOException` with `program` as the path. Releasing a `ProcessReader` closes its end; what happens to the process writing after that is up to its system.

**R-13.67 (Waiting and terminating).** `wait()` waits until the process has ended and returns its exit code like `run` (R-13.43); further calls return the same value. `waitWithin(timeout)` waits at most `timeout` (R-16.32) and returns the exit code or `null` on expiry. `kill()` terminates the process immediately, without letting it clean up; its exit code is then 137 on all systems (V-13.58). If the process has already ended, `kill()` does nothing. Only this process is terminated, not the processes it started.

**R-13.68 (Release).** Releasing a `Child` closes the ends not taken (R-13.64) and waits like `wait()` until the process has ended, like releasing a thread handle (R-16.4); there is no process that outlives its `Child`. Whoever does not want to wait calls `kill()` first. During the unwinding after a program error (R-16.6), the release itself calls `kill()` before it waits (V-13.58).

**R-13.69 (Processes and threads).** Waiting in `wait()` and `waitWithin` as well as reading and writing at the ends do not count as waiting for R-16.19 (V-16.19). `wait()` and `waitWithin` are cancellation points (R-16.6); a thread that reads or writes at an end is cancelled like when reading input, as soon as the call returns. What a process outputs is ordered with the program only through its streams and `wait`; programs whose output depends on the interleaving have several permitted behaviors (V-16.8).

## 25. cres.net: TCP, UDP and name resolution (extension)

This section specifies networking over IPv4 and IPv6 (milestone M15). Sockets block; concurrent connections run in threads of their own (chapter 16), there is no selection over sockets and no new syntax. Built in (`fail("eingebaut")`) are only sockets, name resolution and reading and writing bytes with a deadline; addresses, lines, UTF-8 and the classes on top are Cres source (V-13.10). `Duration` is `cres.time.Duration` (R-13.47); `IOException` and `ArgumentException` are those of `cres.core`.

**R-13.70 (Interface).** `cres.net` contains:

```
export class NetException : IOException { constructor(string message, string path); }

export class IpAddress {                     // Equatable<IpAddress>, Hashable
public:
    static own IpAddress? parse(string text);
    bool isV4();
    bool isLoopback();
    string toString();
}

export class SocketAddress {                 // Equatable<SocketAddress>
public:
    static own SocketAddress of(own IpAddress address, i32 port);
    static own SocketAddress? parse(string text);
    ref IpAddress address();
    i32 port();
    string toString();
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
    own SocketAddress localAddress();
    own SocketAddress peerAddress();
    // the members of TcpReader and TcpWriter, and:
    void shutdownWrite() mut;
}

export class TcpReader {
public:
    byte[] read(i64 max);
    byte[]? readWithin(i64 max, Duration timeout);
    string? readLine();
    string? readLineWithin(Duration timeout);
    string readAll();
    bool atEnd();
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
    own SocketAddress localAddress();
    own TcpStream accept();
    own TcpStream? acceptWithin(Duration timeout);
}

export class UdpSocket {
public:
    static const i64 MAX_DATAGRAM = 65507;
    static own UdpSocket bind(string host, i32 port);
    own SocketAddress localAddress();
    void sendTo(SocketAddress target, Slice<byte> data);
    own Datagram receive();
    own Datagram? receiveWithin(Duration timeout);
}

export class Datagram {
public:
    byte[] data;
    SocketAddress sender;
}
```

`TcpStream`, `TcpReader`, `TcpWriter`, `TcpListener` and `UdpSocket` cannot be created with `new` or derived from, `copy` is an error, and they exist only as `own` values. They are transferable (R-16.7) and synchronized internally like the ends of a `Child` (R-13.62). Releasing a `TcpListener` or `UdpSocket` closes its socket.

**R-13.71 (Addresses).** `IpAddress::parse` accepts IPv4 in dotted decimal notation (four numbers from 0 to 255 without leading zeros) and IPv6 in the notation of RFC 4291 (eight groups of one to four hex digits, at most one `::`, optionally an IPv4 address in the last two groups); anything else, including a zone index, returns `null`. `toString()` gives the canonical form: IPv4 as read, IPv6 according to RFC 5952 (lowercase, no leading zeros, the longest run of at least two zero groups as `::`, the first one on a tie, no embedded IPv4) (V-13.59). `isLoopback()` is true for `127.0.0.0/8` and `::1`. Two addresses are equal when they have the same family and the same bytes. `SocketAddress::of` combines an address with a port from 0 to 65535; a port outside this range throws an `ArgumentException` here and in every function of this section that takes a port. `SocketAddress::parse` reads `1.2.3.4:80` and `[::1]:80`, `toString()` writes this form. `Dns::resolve(host)` returns the addresses of `host` in the order of the system without duplicates; an address literal returns itself. A name without an address is a `NetException` with `host` as the path.

**R-13.72 (Connecting).** `TcpStream::connect(host, port)` resolves `host` like `Dns::resolve` and tries its addresses in this order until a connection is established; if none succeeds, it throws a `NetException` (R-13.78). `connectWithin` does the same but waits at most `timeout` in total and returns `null` when the time has run out while waiting for an address. `localAddress()` and `peerAddress()` return the addresses of both sides of the connection.

**R-13.73 (Listening).** `TcpListener::bind(host, port)` binds to the first address of `host` that can be bound and listens for connections; port 0 chooses a free port, which `localAddress()` reports. Connections wait in a queue of the system until `accept()` takes the next one; `accept()` waits until one arrives, `acceptWithin(timeout)` returns `null` on expiry. A port that is already in use is a `NetException`.

**R-13.74 (Ends).** `takeReader` and `takeWriter` return the reading and writing end of a connection as a separate `own` value on the first call, `null` afterwards, so that one thread can read while another writes (V-13.60). As long as it keeps an end, a `TcpStream` reads or writes itself with the same members; after `takeReader` its reading members, after `takeWriter` its writing members and `shutdownWrite` are a program error. A taken end stays valid when its `TcpStream` has been released. Releasing a `TcpWriter`, or a `TcpStream` that still has its writing end, ends the writing direction like `shutdownWrite`; when both ends are released, the connection is closed.

**R-13.75 (Writing).** `write(data)` sends the bytes of `data`, `writeText(text)` the UTF-8 encoding of `text`, `writeLine(line)` `line` and an LF. All three wait until everything has been handed to the system, do not buffer and return `true`. If the writing direction has been ended or the connection has been closed or reset by the other side, they return `false` instead of throwing an exception; the program receives no signal (V-13.61). `shutdownWrite()` tells the other side that nothing more follows; the other side then reads to the end. Further writing returns `false`.

**R-13.76 (Reading).** `read(max)` waits until at least one byte is available and returns at most `max` bytes; at the end of the connection it returns an empty vector. `max` below 1 throws an `ArgumentException`. `readLine()` reads the next line like `TextReader.readLine()` (R-13.31) and returns `null` at the end; `readAll()` reads everything up to the end. Lines and `readAll` are decoded as UTF-8, invalid bytes are replaced by U+FFFD as with processes (R-13.66). `readWithin` and `readLineWithin` wait at most `timeout` and return `null` on expiry; a line that has not been completed by then stays in the reader. `atEnd()` does not wait: it is `true` when a read has already seen the end of the connection and nothing unread is left (V-13.62). A connection reset by the other side counts as its end. Bytes and text may be read alternately; both take from the same buffer.

**R-13.77 (UDP).** `UdpSocket::bind(host, port)` binds to the first address of `host` that can be bound; port 0 chooses a free port. `sendTo(target, data)` sends `data` as one datagram; more than `MAX_DATAGRAM` bytes throw an `ArgumentException`, an empty datagram is allowed. `receive()` waits for the next datagram and returns it with its sender, `receiveWithin(timeout)` returns `null` on expiry. A datagram arrives whole or not at all; datagrams can be lost, duplicated or arrive in a different order, and programs whose output depends on it have several permitted behaviors (V-16.8, V-13.63).

**R-13.78 (Errors).** A failure to resolve, connect or bind and an unexpected error of the system throw a `NetException`. Its `path` is the target: `host:port` for connecting and binding (`[host]:port` when `host` contains `:`), `host` for resolving, the peer address for an accepted connection. The wording of `message` is not specified (V-13.12). Writing to a closed connection and reading a reset connection are not errors (R-13.75, R-13.76).

**R-13.79 (Network and threads).** Waiting in `connect`, `accept`, when reading, when writing and in `receive` does not count as waiting for R-16.19, like reading input (V-16.19). Every wait is a cancellation point (R-16.6): a thread that waits on the network is cancelled within a short time once another thread has failed. A timeout is measured on the monotonic clock as for channels (R-16.32): zero or negative only checks what is available now. What another program sends is ordered with this program only through the connection; programs whose output depends on timing have several permitted behaviors (V-16.8).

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
    own SocketAddress localAddress();
    own TcpStream accept();
    own TcpStream? acceptWithin(Duration timeout);
}
```

`TlsListener` cannot be created with `new` or derived from, `copy` is an error, and it exists only as an `own` value; it is transferable and synchronized internally like `TcpListener` (R-13.70). Releasing it closes its socket.

**R-13.81 (Configuration).** `TlsConfig::client()` verifies against the certificate store of the system. `trust(pem)` adds further certificate authorities as PEM text; verification against the system store still applies, and there is no way to switch verification off (V-13.66). `TlsConfig::server(certPem, keyPem)` takes the certificate chain and the private key (PKCS #8, `-----BEGIN PRIVATE KEY-----`) as PEM text. Text without a `CERTIFICATE` block, a key without a `PRIVATE KEY` block, `trust` on a server configuration and `trust` without a certificate throw an `ArgumentException`.

**R-13.82 (Connecting).** `Tls::connect(host, port, config)` connects like `TcpStream::connect` (R-13.72) and runs the handshake with TLS 1.2 or newer; `host` is sent as the server name (SNI) unless it is an IP address. The client verifies the chain up to a trusted certificate authority, the validity period, the use for server authentication and that the certificate names `host` (a DNS name or, for an address, an IP entry). If one of these checks fails, it throws a `TlsException`. `connectWithin` waits at most `timeout` for the connection and the handshake together and returns `null` on expiry. A server configuration throws an `ArgumentException`.

**R-13.83 (Listening).** `TlsListener::bind(host, port, config)` binds like `TcpListener::bind` (R-13.73) and requires a server configuration (otherwise `ArgumentException`); a key that does not belong to the certificate, or a certificate the system cannot read, throws a `TlsException`. `accept()` and `acceptWithin(timeout)` take the next connection and run the handshake there; a connection whose handshake fails or does not finish within 10 seconds is closed and skipped, and the call waits for the next one. `acceptWithin` returns `null` when `timeout` expires. A client that rejects the certificate only after the handshake (as SChannel does) appears to the server as a connection that ends without data.

**R-13.84 (The connection).** Reading and writing encrypt and decrypt transparently; everything in R-13.74 to R-13.76 and R-13.79 applies. `shutdownWrite()` ends the writing direction of the TCP connection without a TLS alert, so that the other side can still answer. When both ends are released, and the writing end last, the runtime first sends `close_notify`. The end of the connection without `close_notify` counts as its end, as in R-13.76; the protocol above must recognise truncated data itself (HTTP does so through `Content-Length`, R-13.90).

**R-13.85 (Errors).** A failed handshake, a failed verification and a damaged record throw a `TlsException`; it is a `NetException`, so code that handles network errors also handles these. Its `path` is `host:port` as in R-13.78; the wording of `message` is not specified (V-13.12) but names the reason, for example an untrusted certificate or a wrong host name.

## 27. cres.http: HTTP/1.1 (extension)

This section specifies an HTTP/1.1 client and a small server (milestone M18). The package is Cres source on top of `cres.net` and `cres.tls` (V-13.67); nothing is built in. Every connection carries one request (`Connection: close`); there is no keep-alive, no compression, no cookies and no proxy.

**R-13.86 (Url).**

```
export class Url {
public:
    static own Url parse(string text);
    string scheme();       // "http" or "https"
    string host();         // without the brackets of an IPv6 address
    i32 port();
    string path();         // at least "/"
    string query();        // without "?", "" if there is none
    string target();       // path and "?query" as in the request line
    string authority();    // host and, if it is not the standard one, the port
    string toString();
    own Url resolve(string reference);
}
```

`parse` accepts `scheme://authority[path][?query][#fragment]` with the schemes `http` and `https` (case-insensitive). The authority is a host name, an IPv4 address or `[IPv6]`, optionally followed by `:port` (0 to 65535); the standard ports are 80 and 443. Scheme and host are converted to lowercase, the fragment is dropped, an empty path becomes `/`. User information (`@`), a missing host, an invalid port, spaces and control characters throw an `ArgumentException`. `toString()` gives `scheme://authority` followed by `target()`. `resolve(reference)` resolves a reference relative to the URL as in RFC 3986 (absolute URLs, `//host`, absolute and relative paths with `.` and `..`, `?query` and `#fragment`).

**R-13.87 (Headers).**

```
export class Headers {
public:
    constructor();
    void add(string name, string value) mut;
    void set(string name, string value) mut;    // replaces all lines with this name
    void remove(string name) mut;
    string? get(string name);                    // value of the first line
    string[] getAll(string name);
    bool has(string name);
    i64 length();
    string name(i64 i);
    string value(i64 i);
}
```

Header lines keep their order; names are compared without regard to case and keep their spelling. Values are stored without leading and trailing whitespace. A name that is not an HTTP token and a value with CR, LF or NUL throw an `ArgumentException`, so that no header can be injected.

**R-13.88 (Request).**

```
export class Request {
public:
    string method;
    Url url;
    Headers headers;
    byte[] body;
    constructor(string method, own Url url);
    void setText(string text) mut;   // UTF-8, Content-Type text/plain if missing
    string bodyText();
}
```

**R-13.89 (Response).**

```
export class Response {
public:
    i32 status;
    string reason;
    Headers headers;
    byte[] body;
    constructor(i32 status);         // 100 to 999, otherwise ArgumentException
    static own Response text(i32 status, string text);
    static own Response bytes(i32 status, own byte[] body, string contentType);
    string bodyText();
}
```

The constructor sets the standard reason phrase of the status (empty for an unknown one). `bodyText()` decodes the body as UTF-8 and throws a `FormatException` if it is not.

**R-13.90 (Client).**

```
export class HttpClient {
public:
    static const i32 MAX_REDIRECTS = 5;
    constructor();
    void trust(string pem) mut;
    void setTimeout(own Duration timeout) mut;
    own Response get(string url);
    own Response send(Request request);
}
```

`send` connects to `url.host()` and `url.port()`, with `Tls` for `https` (verification as in R-13.82, further certificate authorities through `trust`), and sends the request line, `Host`, `User-Agent: cres-http/1` unless the request has one, the headers of the request, `Content-Length` when there is a body or the method is `POST`, `PUT` or `PATCH`, and `Connection: close`. The request's own `Host`, `Content-Length`, `Connection` and `Transfer-Encoding` lines are not sent. The response is read with `Content-Length`, `Transfer-Encoding: chunked` or up to the end of the connection; interim responses (1xx) are skipped; `HEAD`, 204 and 304 have no body. Every status is returned as a `Response`, also 4xx and 5xx. The timeout (30 seconds unless set) applies to connecting and to every read.

Redirects (301, 302, 303, 307, 308 with `Location`) are followed up to `MAX_REDIRECTS` times. 303, and 301 and 302 after `POST`, continue with `GET` without a body; 307 and 308 keep method and body. A redirect from `https` to `http` and one more redirect than allowed throw an `HttpException`. `Authorization` and `Cookie` are not sent to another origin.

**R-13.91 (Server).**

```
export class HttpServer {
public:
    static const i64 MAX_BODY = 16777216;
    static own HttpServer bind(string host, i32 port);
    static own HttpServer bindTls(string host, i32 port, TlsConfig config);
    own SocketAddress localAddress();
    void setTimeout(own Duration timeout) mut;
    own HttpConnection accept();
    own HttpConnection? acceptWithin(Duration timeout);
    void handle(Func<Request, Response> handler);
    bool handleWithin(Duration timeout, Func<Request, Response> handler);
    void serve(i64 count, Func<Request, Response> handler);
}

export class HttpConnection {
public:
    constructor(own TcpStream stream, string scheme, own Duration timeout);
    own SocketAddress peerAddress();
    void handle(Func<Request, Response> handler) mut;
}
```

`bind` and `bindTls` listen like `TcpListener` and `TlsListener`. `accept()` takes the next connection as an `HttpConnection`; it is transferable, so a server that serves several clients at once hands it to a thread of its own (R-16.2). `handle(handler)` on a connection reads one request, calls `handler` with it and writes its response with `Content-Length` and `Connection: close`; for `HEAD` without the body. A second call is a program error. A malformed request line or header, an invalid length and a body longer than `MAX_BODY` are answered with 400 without calling `handler`; an exception that leaves `handler` is answered with 500. A client that sends nothing within the timeout (10 seconds unless set) is closed without an answer. The URL of the request is built from the scheme of the server, the `Host` header (otherwise the local address) and the request target. `HttpServer.handle` and `handleWithin` accept one connection and handle it in the calling thread; `serve(count, handler)` does this `count` times, without end for a negative `count`.

**R-13.92 (Errors).** A malformed response, a connection that ends inside the head or body, a timeout while reading, too many redirects and a redirect from `https` to `http` throw an `HttpException`; it is a `NetException` with the URL of the request as `path`. Errors of the connection itself are `NetException` and `TlsException` as in R-13.78 and R-13.85. Invalid arguments throw an `ArgumentException`.

**R-13.93 (Threads).** `HttpClient`, `HttpServer` and `HttpConnection` are transferable. Waiting in the client and the server is waiting on the network as in R-13.79: it does not count as waiting for R-16.19 and is a cancellation point.

## 28. cres.native: past the checks (extension)

`cres.native` belongs to the C side of the safety boundary (R-15.18): only a project with `native: true` can use it. The interpreter in `crescc` is written with it. `crescc` has all of it built in; in `cresc` an interpreted program can use `Parcel` and `Native::callDepth`, the other methods of `Native` end with a program error (`NativeError`).

**R-13.94 (Parcel).** A `Parcel<T>` carries one value of any type across a thread boundary:

```
export class Parcel<T> {
public:
    static own Parcel<T> wrap(own T value);
    own T open() mut;
}
```

A `Parcel<T>` is transferable whatever `T` is (R-16.7 looks at the fields of the class, and the content is not a field). `wrap` takes the value, `open` returns it once; opening an empty parcel is a program error (`NativeError`). Whoever uses a parcel makes sure that no two threads ever use its content at the same time: the counters of `shared` objects are not atomic, so even copying or releasing a reference in two threads at once is undefined (R-15.16).

**R-13.95 (Native and Dyn).** `Native` offers what the interpreter needs from the runtime:

```
export class Native {
public:
    static void callDepth(i64 depth);
    static own Dyn invoke(string name, string selfClass, i64 selfId, Dyn[] args);
    static own Dyn describe(Exception e);
    static i64 libOpen(string lib, string file, string[] dirs);
    static string lastError();
    static i64 libSymbol(i64 library, string name);
    static own Dyn callC(i64 address, string ret, Dyn[] args);
    static own Dyn callCb<S>(i64 address, string ret, Dyn[] args, mut S state, Func<mut S, i64, Dyn[], Dyn> handler);
}
```

`callDepth(n)` allows `n` nested calls for the program instead of the limit of R-12.10 (never fewer than that limit); the stack of the operating system limits it further. `invoke` calls a built-in method of the standard library by its full name, for example `"cres.net.Sockets.resolve"`, for a receiver given by its class and the number in its first field; a result object comes back taken apart into class name and fields, without its destructor having run. `describe` takes an exception apart in the same way. `libOpen` loads a C library, first from the folders `dirs`, then through the search of the system (R-15.4), and returns 0 if that fails (`lastError` has the message); `libSymbol` returns the address of a symbol or 0. `callC` calls the C function at an address with integers, `bool`, `byte`, `f32`, `f64`, strings, vectors of `byte` and pointers, and returns a vector of the result and the bytes of every vector argument after the call; nobody checks the signature. `callC` passes at most 24 arguments (R-15.29). `callCb` calls like `callC` and allows the C function callbacks (R-15.24 to R-15.28): an argument with `kind == Dyn::CALLBACK` becomes function pointer and context in C, with `f != 0` also `release`; `i` is a number that the caller assigns, `s` the signature `"RESULT;PARAMETER,…"` made of the names of the primitive types, `str`, `strn` (`string?`), `bytes` and `void`. When C calls the callback, `handler` runs with `state`, the number and the arguments and returns the result; for `release` it receives `-(number + 1)` and no arguments. `handler` must not throw an exception. A `Dyn` is a value without a static type: `kind` (constants `Dyn::NULL` to `Dyn::CALLBACK`), `i`, `f`, `s` and `items`.

**R-13.97 (NativeLibrary).** `NativeLibrary` in `cres.native` asks about an optional C library of the program (R-15.22):

```
export class NativeLibrary {
public:
    static bool isAvailable(string name);
    static string? problem(string name);
    static string? file(string name);
}
```

`name` is the name from `extern("…")` of a library that is listed in `nativeLibraries` with `optional: true`. Each of the three methods loads the library if the program has not tried that yet. `isAvailable` tells whether it is loaded and every declared symbol was found. `problem` otherwise returns the message (the library is missing, or which symbol is missing) and `null` if it is available. `file` returns the loaded file and `null` if it is not available. A name that names no optional library of the program is a program error (`NativeError`). Like everything in `cres.native` the class requires `native: true` (R-15.18).

**R-13.96 (Create a directory exclusively).** `cres.io.Dir` receives `static bool createNew(string path)`: It creates exactly the directory `path` and returns `true`. If something already exists at `path` (a directory, a file or a reference), it changes nothing and returns `false`. Unlike `Dir::create` it does not create missing directories above it; if one is missing or creating fails for another reason, `createNew` throws an `IOException` with the path. Checking and creating are one step: if several threads or processes call `createNew` with the same path at the same time, exactly one gets `true`. This allows claiming a working directory that no other run uses.

## 29. Basic functions (extension)

This section adds basic functions to the types of sections 3 to 7, 11, 12 and 23 (milestone M36, V-13.68 to V-13.79). Built in is what cannot be expressed in Cres, or not with the right running time; everything else is Cres source in the classes named (V-13.68). Existing programs stay valid: only methods and overloads are added.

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
| `reserve(i64 capacity) mut` | `void` | Makes room for `capacity` elements; no visible effect other than running time and memory. A negative `capacity` throws an `ArgumentException` |
| `swap(i64 i, i64 j) mut` | `void` | Swaps the elements at `i` and `j`; equal positions are allowed, a position outside the vector is an `IndexError` |

A section of a vector is written with the range syntax `v[a..b]` of chapter 4; there is no method `slice` (V-13.72).

**R-13.100 (Copying elements; Vectors).** `addAll(Slice<T> other) mut` on `T[]` appends copies of the elements of `other`. It requires a copyable element type (R-5.26), such as primitive values, `string` and `shared` elements. If the elements could only be moved (an own class, a vector of such), the call is an error; `append` is the form for them (V-13.69). The same condition holds for `Map.keys`, `Map.values`, `Set.toVector` and `Set.addAll` (R-13.105); which methods impose it is a fixed list of the library. `other` must not be a section of the receiver (R-5.10). `cres.collections.Vectors` receives `minIndex` and `maxIndex` (`i64?`, require `Comparable`, `null` for an empty section, the smallest position on a tie), `sumInt(Slice<i64>)` (overflow by R-4.14) and `sumFloat(Slice<f64>)` (addition from left to right; 0 for an empty section). `Vectors::reverse` and `Random.shuffle` use `swap`; their results are unchanged, and `shuffle` takes time proportional to the length (V-13.73, V-13.74).

**R-13.101 (Numbers, char, Fmt, Math).** `f32` and `f64` receive `isNaN()`, `isInfinite()` and `isFinite()` and the constants `NAN`, `INFINITY`, `NEGATIVE_INFINITY` and `EPSILON` (the distance from 1 to the next larger value). Every integer type `N` receives:

| Member | Result | Meaning |
|---|---|---|
| `N::parse(string s, i32 radix)` | `N` | Like `parse(s)` in base `radix`; digits beyond 9 are letters in either case, no prefix; throws `FormatException` |
| `N::tryParse(string s, i32 radix)` | `N?` | Like `parse`, `null` instead of the exception |
| `toString(i32 radix)` | `string` | The value in base `radix` with lower-case letters, a `-` in front of negative values, no prefix |
| `popCount()`, `leadingZeros()`, `trailingZeros()` | `i32` | Set bits, zero bits above the highest and below the lowest set bit, in the width of the type; for 0 the last two yield the width |
| `sign()` | `N` | −1, 0 or 1 |

`radix` lies between 2 and 36; any other value throws an `ArgumentException` (V-13.76). `char` receives `digitValue(i32 radix)` (`i32?`): the value of the character as a digit in base `radix`, `null` if it is none. `Fmt::padLeft` and `Fmt::padRight` receive an overload with a third parameter `char fill`. `Math` receives `powInt(i64 x, i64 exponent)` (overflow by R-4.14; `powInt(0, 0)` is 1; a negative exponent is a `FailError`) and `gcd(i64 a, i64 b)` (never negative; `gcd(0, 0)` is 0) (V-13.77).

**R-13.102 (Map and Set).** `Map` and `Set` receive `isEmpty()` (V-13.75).

**R-13.103 (Environment and files).** `cres.env.Env` receives:

| Method | Result | Meaning |
|---|---|---|
| `currentDir()` | `string` | The working directory, absolute and with `/` |
| `tempDir()` | `string` | The directory for temporary files, absolute: `TEMP` or `TMP` on Windows, otherwise `TMPDIR`; without the variable `C:/Windows/Temp` or `/tmp` |
| `set(string name, string value)` | `void` | Sets a variable of the running process |
| `unset(string name)` | `void` | Removes it; a missing variable is no error |
| `vars()` | `Map<string, string>` | All variables, sorted by name (V-13.2) |

`set` and `unset` act on the running process and on child processes started afterwards. An empty name and a name with `=` or a NUL character throw an `ArgumentException`. The runtime executes `set`, `unset`, `get` and `vars` under one lock; C libraries that read the environment themselves stay outside it (V-13.78). `File` receives `static string readText(string path)` and `static byte[] readBytes(string path)`, which read a whole file like `open` followed by `readAllText` or `readAllBytes`. `Dir` receives `static void remove(string path)`: it removes exactly one empty directory; a directory with content, a file and a missing path throw an `IOException`. `Path` receives `stem(p)` (the file name without its extension: `b.tar` for `a/b.tar.gz`) and `isAbsolute(p)`, which is textual and the same on every system: `/x`, `//server/share` and `C:/x` (also with backslashes) are absolute, `x`, `./x`, `C:x` and the empty path are not.

**R-13.104 (Iter).** `Iter` stays with `shared` elements and immediate evaluation (R-13.42). `map` and `flatMap` receive a second type parameter for the result:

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
| `sortedBy(source, cmp)` | `shared T[]` | A new vector, stably sorted by `cmp`; the source stays |
| `groupBy(source, key)` | `Map<K, shared T[]>` | The elements by key; keys in the order of their first occurrence, elements in their order |

(V-13.79)

**R-13.105 (Keys, values and elements as a vector).** `Map<K, V>` and `Set<T>` receive:

| Method | Result | Meaning |
|---|---|---|
| `Map.keys()` | `K[]` | Copies of the keys as a new vector, in insertion order (R-13.17) |
| `Map.values()` | `V[]` | Copies of the values in the same order |
| `Set.toVector()` | `T[]` | Copies of the elements in insertion order |
| `Set.addAll(Slice<T> other) mut` | `void` | Adds copies of the elements of `other` that are still missing, in their order |

The results are independent of the collection: changing the vector leaves the collection as it is. The methods are built in and require a copyable type (R-5.26, R-13.100): `keys()` for `K`, `values()` for `V`, `toVector()` and `addAll` for `T`. For other types, also for an open type parameter in a generic body, the call is an error; iterating with `for` remains the way there (V-13.80).

**R-13.106 (Sections and fixed arrays).** `Slice<T>` and `T[N]` receive `isEmpty()` and `lastIndexOf(T x)` with the meaning of R-13.99; `lastIndexOf` requires `Equatable` (R-13.16), and the position counts from the start of the section (V-13.81).

**R-13.107 (Environment and character set).** Names and values of environment variables are arbitrary text without NUL characters on every system; `Env::set`, `get`, `unset` and `vars` keep it unchanged, and a child process started afterwards reads it. On Windows `Env` uses the wide-character functions of the system for this. C libraries that call `getenv` still see the view in the ANSI code page there; characters outside it do not reach them (V-13.82).

**R-13.108 (Appending numbers).** `StringBuilder.appendInt` and `appendFloat` are built in and append exactly the text of `toString()`, without creating an intermediate string (V-13.83).
