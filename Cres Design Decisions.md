# Cres Design Decisions

[Deutsch](Cres%20Design%20Decisions.de.md)

This document specifies what has been decided for the Cres language and what is still open. It is the basis for the document “Cres Specification Outline”. Until milestone M16 the language was called R++ (Section 28).

Status abbreviation: **[E]** expressly decided, **[A]** proposed and accepted without objection, **[O]** open.

## 1. Objectives

- [E] Debug Mode: Code is interpreted or executed via JIT in a VM, for short development cycles.
- [E] Release mode: Compilation to native executables.
- [E] Certain error classes are formally excluded (see Sections 4 and 5).
- [E] Object oriented with classes; syntax close to C/C++/Java/C#, but simpler.
- [E] No macros, but conditional compilation. No header files.
- [A] Both modes share frontend and intermediate representation. Type and ownership check also run in debug mode.
- [A] The debug interpreter serves as a reference implementation against which the native compiler is tested.

## 2. Base Types

- [E] `void`, `bool`, `char`, `byte`, `string`
- [E] Integers: `i8`, `i16`, `i32`, `i64`, `ui8`, `ui16`, `ui32`, `ui64`
- [E] floating point: `f32`, `f64`
- [E] Primitive values are always copied.
- [E] Strings are implicitly shared (excluded from the ownership mechanism) and internally UTF-8.
- [A] `char` is a 32-bit Unicode scalar value.
- [A] Lengths and indices are of type `i64`; there is no type of their own like `usize`.
- [A] Integer overflow: Exception in debug mode, defined wraparound in release mode.
- [E] Conversion between number types: automatically only if each value of the source type is exactly preserved in the target type, e.g. `i8` → `i32`, `ui32` → `i64`, `i32` → `f64`, `f32` → `f64` Not automatically: all downcasts and `i32` ↔ `ui32`, `i64` → `f64`, `i32` → `f32`.
- [E] Explicit Casts: `cast<i32>(x)`.
- [E] Does the value at `cast` not fit into the target type: Exception in debug mode, cutting off the upper bits in release mode (as in the case of integer overflow).
- [E] Number literals get their type from context; the compiler checks whether the value fits (`i8 b = 300;` is an error); without context: integers `i32`, if too large a value `i64`; floating point numbers `f64`.
- [E] Numbers may be separated by `_` (`1_000_000`), but not at the beginning or end. Type suffixes like `42i64` do not exist.
- [E] `bool` is strict: conditions must be `bool`; between numbers and `bool` there is no conversion, even with `cast`.
- [E] `byte` is a separate type for raw data: comparisons and bit operations yes, arithmetic no. Conversion to and from `ui8` with `cast`.
- [E] Mixed arithmetic: both operands are converted to their common type (the smallest type into which both can be automatically converted; `i8 + i32` → `i32`). Integer division and `%` throw by 0 in both modes; division rounds to zero; `%` has the sign of dividend; floating point according to IEEE 754.
- [E] `cast` from floating point to integer cuts the decimal places. Outside the range or for NaN: Exception in debug mode, saturation in release mode (NaN becomes 0).
- [E] `string`: `s.length` is the number of signs, `s[i]` The i-te provides the i-te `char`. Additional `s.byteLength` and `s.byteAt(i)` for the UTF-8 bytes.

## 3. Ownership and Borrowing

- [E] Three ownership modes: `own` (clear ownership, handover by move), `shared` (reference count), `weak` (weak reference, against cycles).
- [E] Parameters without marking are borrowed (borrow) and readable only. Objects are never implicitly copied; copying is explicit.
- [E] Borrows are not allowed to be stored in fields, so there are no lifetime annotations.
- [A] Consequence: fields and local variables without marking have their object uniquely. `own` Stands only on parameters and lambdas; `shared` and `weak` can stand anywhere.
- [E] Loanable is marked with the keyword `mut` before the parameter type: `void rename(mut Foo f)` (changed on 22.11.2026, before `Foo& f`).
- [A] The call point also says `mut`: `rename(mut foo)`.
- [A] Only borrowed parameters are marked. Local variables and fields can be changed without marking.
- [E] Local variables that only borrow are declared as `ref`: `ref Foo f = list[0];`, mutable `ref mut Foo g = mut x;` (see Section 17).
- [A] Methods that change `this` are marked `mut` after the parameter list: `void setName(string n) mut { ... }`.
- [A] Exclusivity: As long as a `mut` Borrow exists, no other access to the object is allowed.

## 4. Null safety

- [E] Types are not nullable by default. Nullable types have a question mark: `Foo?`.
- [E] The compiler reports an error when a nullable value is dereferenced without prior checking, thus excluding null dereferences.
- [E] Type narrowing test: After `if (x != null)` `x` is considered non-nullable in the block; after `if (x == null) { return; }` this is valid for the rest of the function.
- [E] Abbreviations: `x?.methode()` Calls only when `x` is not null; `x ?? ersatz` delivers `ersatz` when `x` is null.
- [E] There is no operator that skips the test (no `x!`).
- [A] The narrowing applies only to local variables and parameters. A nullable field must be fetched into a local variable before access.
- [E] Primitive types and tuples can also be nullable (`i32?`, `(i32, string)?`); with ownership `shared Foo?` and `weak Foo?`. `weak Foo` without `?` is a reference whose goal may be released; `lock()` always provides `shared Foo?`.

## 5. Excluded error classes

- [A] At compile time: use-after-free, double-free, zero dereference, invalid iterators.
- [A] At runtime by exception: Index error for arrays.
- [E]Clarification (21.11.2026): Such runtime tests of the language do not trigger a catchable exception, but a program error that terminates the program after cleaning up (Section 22).
- [A] Data Races: excluded in version 1 by the fact that each object belongs to exactly one thread (section 12).

## 6. Functions and Return Values

- [E] Classical definition without `fn`: `<Rückgabetyp> name(<Typ> p1, <Typ> p2) { ... }`
- [E] Multiple return values in tuple lettering: `(i32, string) f()` and `(i32 a, string b) = f();`
- [E] Tuples are only disassembled in version 1; there is no element access like `t.0`.
- [E] No freely definable functions outside classes; maximum built-in functions such as: `print` The only exception is `main`.
- [E] Static methods with the keyword `static`.
- [E] Static members are addressed with `::` and instance members with `.`: `Math::max(a, b)`, `Shape::PI`, `List<Foo>::create()`; the same applies to enum variants (`Color::Red`, `case Shape::Circle(r):`) and array sizes from other classes (`i32[Limits::N]`). The reason is readability: static access is recognizable at first glance, and packet path and member access are clearly separated (`my.pkg.Registry::count()`).
- [E] `main` is handled separately: it can also be defined outside of a class and returns the exit code. `main` contains.
- [E] Signature of `main`: `i32 main(string[] args)`.
- [E] Static fields are only available in version 1 as constants (`static const`). Variable static fields would be global states and do not conform to exclusivity and the thread rule.

## 7. Arrays, Vectors and Slices

- [E] Three separate types: fixed arrays, dynamic arrays (vectors) and slices.
- [E] Fixed array: `i32[16]` or `i32[N]` with a `static const` constant `N`. The size is fixed at compile time; the elements are directly in the variable or in the object. No `push` or `pop`.
- [E] Vector: `T[]` grows dynamically with methods such as `push`.
- [E] Array literals `[1, 2, 3]` become the type that the context requires; for fixed arrays, the length must fit.
- [E] Slice: Library type `Slice<T>`, a borrowed view of a portion of a fixed array or vector. `mut Slice<T> s`.
- [E]slices are borrows: allowed as parameters and local variables, never as fields.
- [E] As long as a slice exists on a vector, the vector cannot grow or shrink (exclusivity rule).
- [E] Areas with `..`, end exclusive: `a[1..3]`, `a[..3]`, `a[1..]`, `a[..]`.
- [E] Fixed arrays and vectors are automatically borrowed as slices: `sum(fixed)` and `sum(vec)` call the same method `sum(Slice<i32> values)`.
- [E] All three types have `.length`, tested index access and work in `for (x : a)`.
- [A] Unified element type; an empty `[]` gets its type from the context.
- [A] access outside the borders throws an exception; there are no gaps.
- [A] An array has its elements. `arr[i]` delivers a borrow for objects; taking it out of a vector only via `pop()` / `remove(i)` or by copy.
- [A] `push` and other altering methods need `mut` access.

## 8. Classes and heredity

- [E] Classes with `constructor(...)`, visibility over sections `public:`, `private:`, `protected:`.
- [E] Explicit copy of `copy(MyClass other) { ... }`.
- [E] Call of the copy: `Foo b = copy(a);` provides a new object with unique ownership, even if `a` `shared` or only borrowed. If the class does not `copy(...)`, this is a compiler error; thus, classes can be blocked against copying.
- Inheritance in C# spelling: `class A : B`.
- [E] Object generation with `new`: `Foo f = new Foo(...);`
- [A] Simple inheritance plus mixins; overwrite only with the keyword `override`.
- [E] Call of the base constructor as in C#: `constructor(i32 x) : base(x) { ... }`
- [E] Destructor: `destructor() { ... }`
- [E]Classes can have virtual and abstract methods that are overwritten or implemented in subclasses.
- [E] Spelling as in C#: Keywords `virtual` and `abstract`. Methods without `virtual` are not overwritable. A class with abstract methods is declared `abstract class` and cannot be generated with `new`. `override` is also mandatory when implementing an abstract method.
- [E] Properties as in C#(`int number {get; set;}`): deferred to a later version.
- [E] Downcasts as a checking query with the new keyword `as`: `ref Circle? c = s as Circle;` provides `null` when `s` is not `Circle`; then the null check takes effect.
- [E] `==` on objects is only allowed if the class imports the mixin `Equatable`; then `==` calls the method `equals`. Comparison with `null` is always allowed. Identity checks the built-in function `same(a, b)`.

## 9. Mixins

- [E] A mixin brings only methods, not its own state. `import MyMixin;` In the class it acts as if the methods were defined directly there.
- [E] A mixin declares its requirements for the class as methods without a hull. The compiler checks the mixin on the definition and only the requirements when imported.
- [E] A mixin is also a type: it replaces interfaces and serves as a constraint for type parameters (`class List<T : Printable>`).
- [A] Name conflicts between Mixins or with the class are a compiler error that must be explicitly resolved.
- [E] A conflict is resolved by the class itself defining the method with `override`; in this `Printable::describe()` specifically calls the version of a mixin (section 20).

## 10. Type 10 parameters

- [E] Type parameters are possible without the problems of C++ templates and Java type erasure.
- [A] Implementation: Generics are checked against their constraints on the definition. Type arguments are retained in the interpreter at runtime, and in the release their own code is generated per type.
- [E] Several constraints are connected to `&`: `class SortedList<T : Comparable & Printable>`.
- [E] Static access to a generic type: `List<Foo>::create()`.
- [E] Generic types are invariant: `List<Circle>` is not `List<Shape>`.
- [E] Generic methods: `static T max<T : Comparable>(T a, T b) { ... }` Type arguments are only derived from the arguments when called, never written out (`max<i32>(a, b)` would be a comparison).

## 11. Control structures, enums, exceptions, lambdas

- [E] `if`, `for`, `while`, `do`-`while`, `switch`-`case` as in the C family.
- [A] `switch` without fallthrough and with completeness check.
- [A] Enums with optional data per variant.
- [E] variants without data may have a fixed numerical value: `enum Color { Red = 1, Green = 2 }`. `cast<i32>(c)` provides the value (without indication the position), `cast<Color>(n)` flips when no value fits. `==` is available for enums without data.
- [A] As a stand-alone expression statement, only calls, assignments and `++`/`--` are allowed (such as Java/C#).
- [E] Assignments (also `+=` etc.) are only statements, not expressions; `++` and `--` may also be in expressions (section 21).
- [E] Exceptions.
- [A] Exceptions are unchecked (no `throws` lists); `try`/`catch`/`finally`; Destructors run at Unwinding.
- [E] Only `own` objects of subclasses of `cres.core.Exception` are thrown; program errors are not catchable (Section 22).
- [E] Lambdas in C# spelling: `(i32 a) => ausdruck` or `(i32 a) => { ... }`.
- [E] Normal Lambda: captures variables automatically by borrow (reading or changing, depending on the body) and may only be passed as an argument, not saved.
- [E] `own`-Lambda (`own (i32 x) => x + offset`): recorded by value. Primitive values are copied, strings and `shared` objects are shared, `own` objects are moved in. Only `own`-Lambdas may be returned or stored.
- [E] Function types: `Func<Param1, ..., Rückgabetyp>` Parameters bear the same markings as method parameters: `Func<mut Foo, void>` borrows variable, `Func<own Foo, void>` adopts (Section 23).
- [E]Loop over arrays: `for (string c : colors) { ... }`; the element is borrowed. `for (mut Foo f : mut list) { ... }`.
- [E] Function types without return value: `Func<i32, void>`; without parameters: `Func<void>` or `Func<string>`. `void` is allowed as a type argument only in the last place of `Func`.

## 12. Threads and C-Connection

- [A] Version 1: Each object belongs to one thread; transfer to another thread only by `own`.
- [A] C-link (FFI): reset until the voice core stands.
- [E] C interop as milestone M10 (decided on 27.11.2026; the rules follow in a chapter of their own in the specification):
  - Declaration as an `extern` class: `extern("z") class Zlib { static ui32 crc32(ui32 crc, byte[] data); }`. It contains only static methods without a body; the name in parentheses is the C library without prefix and extension (`z` → `libz.so`, `z.dll`). `extern` becomes a reserved word.
  - Values and handles cross the boundary: integers, `f32`, `f64`, `bool` and `byte`; `string` as copied UTF-8 with a terminating null byte; `byte[]` borrowed for the duration of the call as pointer and length (`mut byte[]` when C writes into it); opaque handles as a type that exists only as `own` and calls a named C function when released. No pointers in Cres, no callbacks, no structs by value, no variadic functions.
  - Safety boundary per project: only a project with `native: true` in `cres.yaml` may declare `extern` classes. Whoever uses such a library must allow it explicitly in `dependencies` (`allowNative: true`); otherwise the requirement is an error. `project` and `cres.lock` show which libraries bring C code. R-12.6 (no undefined behavior) holds for everything outside the called C code.
  - Both compilers execute C calls: the `cresc` interpreter remains the reference (R-12.3) and loads the library at run time (`libloading`, calls via `libffi`); `crescc` generates direct C calls and links the library when building.
- [E] V-15.1 to V-15.9 (Chapter 15, adopted on 27.11.2026): handle types as a declaration of their own `extern("lib") handle H(freeFn);` with `handle` as a keyword only after `extern(…)`; method name equals C symbol, no overloading; `byte[]` becomes pointer and `size_t` in C; a string returned by C still belongs to C and is copied; all libraries are loaded before `main`, a missing one is a build error in release mode and a program error at start in debug mode (new item in R-12.5); standard output and standard error are flushed before every C call; `nativePaths` in `cres.yaml`; permission edge by edge, a library brings C code if it is `native` or depends on such a library; new kind of program error `NativeError`.
- [E] Threads as milestone M11 (decided on 27.11.2026; the rules follow in a chapter of their own in the specification):
  - Two ways to start a thread: `Thread::spawn(own lambda)` returns an `own Thread<T>` whose `join()` returns the result as `own T`; a scope starts threads that may borrow data of the enclosing block for reading, and it ends only when all its threads have ended. What crosses to another thread is an `own` value or a read-only borrow whose tree contains no `shared` or `weak` references (R-12.12); strings get an atomic counter.
  - Threads exchange data only through channels: `Channel<T>` with `send(own T)` and `receive()`; values move by `own`. There is no shared mutable state, no mutex and no atomics; every object keeps belonging to exactly one thread. Lifted by M25 (2.12.2026, see below).
  - Both compilers run real operating system threads; the `cresc` interpreter remains the reference (R-12.3) and becomes thread-safe for this. Conformance tests check only what the language fixes (order within a channel, results after `join`), not the interleaving.
  - An exception that leaves a thread ends it; `join()` throws it again in the waiting thread. A program error ends the whole program as before.
- [E] V-16.1 to V-16.11 (Chapter 16, adopted on 27.11.2026): `Thread` without and `Task<T>` with a result, since `void` is no type argument; `spawnWith(input, body)` for mutable working data; channels as a tuple of `Sender<T>` and `Receiver<T>` with internal synchronization, closing by release, `send` returns `bool`, `receive` returns `T?`; built-in constraint `Transferable`; every exception class must be transferable; new kind of program error `ThreadError`, also for a detected deadlock; several permitted behaviors with threads, ordered only by start, `join`, end of a scope and channels; a program error cancels all other threads at their next cancellation point, and every thread unwinds before the program ends; `Thread::sleep`; `Scope.spawn` without a handle.
- [E] Thread pools as milestone M12 (decided on 28.11.2026; the rules extend chapter 16):
  - `ThreadPool::open(i64 n)` returns an `own ThreadPool` with at most `n` worker threads (`n < 1` is a `ThreadError`). `start(own lambda)` and `submit(own lambda)` accept tasks and check their lambda like `Thread::spawn` (R-16.9). `submit` returns an ordinary `own Task<T>`, for which `join`, rethrowing an exception and R-16.4 hold unchanged; a task may outlive its pool. `wait()` waits for all accepted tasks; releasing the pool waits likewise and then ends its worker threads. There is no global pool and no discarding of accepted tasks.
  - Bounded scopes: `Thread::scope(n, lambda)` runs at most `n` threads of the scope at the same time; the read-only borrows of R-16.12 hold unchanged, and a scope still has no handle.
  - Deadlock: a queued task counts for R-16.19 as a thread that cannot proceed while all worker threads of its pool or scope are busy. If they all wait, that is a `ThreadError`; the pool does not grow by itself.
  - `Thread::cores()` returns the number of processor cores, at least 1.
  - `crescc` runs `Thread::spawn` and scopes internally on reused worker threads (lightweight threads according to R-16.23); this changes only the performance.
- [E] Selection, timeouts and concurrent processes as milestone M14 (decided on 28.11.2026; the rules extend chapter 16 and the `cres.process` section of the Standard Library chapter):
  - Timeouts via `cres.time.Duration`: `Receiver.tryReceive()` and `receiveWithin(d)` return `T?`; after `null`, `isClosed()` tells whether the channel is empty and every sender has been released. That is final, because every channel has exactly one receiver (V-16.3); there is no separate result type. `Thread`, `Task` and `ThreadPool` get `waitWithin(d)`, which returns whether everything has finished; `Thread::sleep(Duration)` complements `sleep(i64)`. Waiting with a timeout does not count as waiting for R-16.19; programs whose output depends on a timeout expiring have several allowed behaviours (V-16.8).
  - Selection without new syntax: `Select` in `cres.sync`. `add(r)` registers a borrowed receiver and returns its index; `wait()` returns the index of a ready receiver (a value is available or the channel is closed), `waitWithin(d)` the same as `i64?` with `null` on expiry. Afterwards `tryReceive()` takes the value without a race, because nobody else receives from that channel. Which of several ready receivers is reported is unspecified. `Select.wait()` without a timeout counts as waiting for R-16.19.
  - Concurrent processes: `Process::start(program, args, workDir)` returns an `own Child` whose standard input (writing text) and standard and error output (reading text line by line like `TextReader`) can be taken out as separate `own` ends and passed to other threads, so that both outputs can be read at the same time. `wait()` returns the exit code, `waitWithin(d)` returns it as `i32?`, `kill()` terminates the process. Releasing a running `Child` closes its standard input and waits for it to end, like releasing a thread handle (R-16.4); whoever does not want to wait calls `kill()` first. Program, arguments, working directory, exit code and start failures as for `run` (R-13.43). Waiting for a process and reading its outputs do not count as waiting for R-16.19, like reading input.
  - Both compilers execute this: the interpreter `cresc` remains the reference (R-12.3) and lets other threads run while waiting with a timeout, in `Select.wait()` and while reading from a process; `crescc` waits on condition variables with a timeout and reads the streams through the system's pipes.
- [E] V-16.16 to V-16.22 (Chapter 16, adopted on 28.11.2026): timeouts as a borrowed `Duration` on the monotonic clock, zero or negative means only check; no separate result type, `isClosed()` distinguishes "closed" from "nothing there"; `waitWithin` on handles consumes nothing and does not throw, on pools it acts like `wait()` when `true`; waiting with a timeout, for processes and at their ends does not count as deadlock; `Select.add` borrows the receiver only for the call and remembers the channel, because borrows never live in fields; readiness stays until a receive, which ready channel is reported is unspecified; a channel without a receiver is never ready.
- [E] Networking with `cres.net` as milestone M15 (decided on 28.11.2026; the rules follow as a new Section 25 of the Standard Library chapter):
  - Scope: TCP, UDP and name resolution over IPv4 and IPv6, blocking; concurrent connections run in their own threads according to chapter 16. No new syntax, no shared mutable state.
  - Addresses: `IpAddress` as a value with `parse`, `toString`, `isV4` and `isLoopback`; `SocketAddress` from address and port. `Dns::resolve(host)` returns `IpAddress[]` in the system's order; a name without an address is a `NetException`.
  - TCP: `TcpStream::connect(host, port)` and `connectWithin(host, port, d)` try the addresses in order and return an `own TcpStream`. As with `Child` (R-13.64), the reading and writing ends can be taken out as separate `own` values with `takeReader()` and `takeWriter()` and given to different threads, so that sending and receiving run at the same time. Bytes and text as UTF-8 are read and written, text also line by line as with `TextReader`. Reading with a timeout (`readWithin`, `readLineWithin`) returns `null` on expiry; afterwards `atEnd()` tells whether the other side has finished, like `isClosed()` on `Receiver`. `shutdownWrite()` or releasing the writing end signals the end to the other side; releasing the last part closes the connection.
  - Server: `TcpListener::bind(host, port)`, port 0 picks a free port, which `localAddress()` reports; `accept()` returns an `own TcpStream`, `acceptWithin(d)` a `TcpStream?`; `peerAddress()` reports the other side.
  - UDP: `UdpSocket::bind(host, port)`, `sendTo(SocketAddress, Slice<byte>)`, `receive()` returns an `own Datagram` with data and sender, `receiveWithin(d)` a `Datagram?`. A datagram has at most 65,507 bytes; loss, duplication and ordering as on the network; programs whose output depends on them have several allowed behaviours (V-16.8).
  - Errors: `NetException` is an `IOException`; `path` carries the target as `host:port`, the wording is not fixed (V-13.12).
  - `TcpStream`, its ends, `TcpListener` and `UdpSocket` can be neither created with `new` nor copied, are transferable (R-16.7) and synchronized internally like the ends of a `Child` (R-13.62). Waiting in `connect`, `accept`, while reading and in `receive` does not count as waiting for R-16.19, like reading input.
  - Both compilers execute this: `cresc` remains the reference (R-12.3), builds on `std::net` and releases the interpreter for other threads while waiting; `crescc` uses Winsock 2 on Windows (started on first use) and BSD sockets on POSIX in `cres_rt.c`, name resolution via `getaddrinfo`, timeouts via `poll` or `WSAPoll`. Only sockets, resolution and reading and writing bytes with a deadline are built in; lines, UTF-8 and parsing addresses are Cres source.
- [E] HTTPS and `cres.http` as milestone M18 (decided on 29.11.2026; the rules follow as new Sections 26 and 27 of the Standard Library chapter):
  - TLS: `cres.tls` with `Tls::connect(host, port, config)` and `connectWithin(host, port, config, d)`, which return an `own TcpStream`, over TCP, TLS 1.2 or newer. The client verifies the certificate chain and the host name against the system's certificate store; `TlsConfig.trust(pem)` additionally accepts certificate authorities as PEM text. Verification cannot be switched off. Server: `TlsListener::bind(host, port, config)` with certificate and key as PEM (`TlsConfig::server(certPem, keyPem)`), `accept()` and `acceptWithin(d)` as with `TcpListener`; the handshake runs in `accept`. Reading, writing, ends that can be taken out, `shutdownWrite()` and timeouts as with `TcpStream`.
  - Errors: handshake, verification and broken connections result in a `TlsException`, which is a `NetException`; `path` carries the target as `host:port`, the wording is not fixed (V-13.12).
  - HTTP: `cres.http` with `Url` (`parse`, schemes `http` and `https`), `Headers` (names case-insensitive, order preserved, names may occur several times), `Request` and `Response` with method or status, headers and a body as bytes or as UTF-8 text. `HttpClient` with `get(url)` and `send(own Request)`, timeouts for connecting and for the response, at most 5 redirects and none from `https` to `http`; when reading, `Content-Length` and `chunked`. A status of 400 or above is not an exception; network errors, an expired timeout and malformed responses result in an `HttpException`, which is a `NetException`.
  - Server: `HttpServer` over a `TcpListener` or `TlsListener`; a handler lambda borrows the `Request` and returns an `own Response`; `accept()` returns a transferable `HttpConnection`, so that a connection can be answered in a thread of its own according to chapter 16. An exception in the handler becomes a 500 response, and the server keeps running. HTTP/1.1 with `Connection: close`.
  - Not in M18: HTTP/2, keep-alive, compression, cookies, proxies, client certificates, ALPN.
  - Both compilers execute this: `cresc` remains the reference (R-12.3) and uses `native-tls` (SChannel on Windows, OpenSSL on Linux); `crescc` uses SChannel on Windows in `cres_tls.h` and on Linux OpenSSL 3, which is loaded only on first use (`dlopen` of `libssl.so.3`). Building from the seed thus still needs only a C compiler, and only programs that actually use TLS need the library. Built in are only the handshake, verification and reading and writing of encrypted bytes; `cres.http` is Cres source.
- [E] Shared state as milestone M25 (decided on 2.12.2026; the rules extend chapter 16), lifts the exclusion from M11:
  - `Mutex<T>` and `RwLock<T>` with transferable `T` own their value; code on it runs only in the thread holding the lock. Access only through a lambda that borrows the value for the duration of the call (`lock`, `lockWhen` in place of condition variables, `lockWhenWithin`, `read`, `write`); the lock is never handed out as an object. This needs no new form of borrow and no new syntax.
  - `AtomicI64` and `AtomicBool` with `load`, `store`, `add` (with overflow check), `swap` and `compareSet`, sequentially consistent only.
  - All four are internally synchronized, transferable handles like `Sender`; `clone()` returns another handle to the same state.
  - Requesting a held lock again is a `ThreadError`; waiting for a lock counts for the deadlock rule R-16.19. An exception in the body releases the lock without poisoning it.

## 13. Source files and project structure

- [E] Source files only. `package my.pkg;` At the beginning of the file.
- [E] Package names must not contain keywords (`package my.package;` is an error).
- [E] Optional `using` statements to use classes without fully qualified names.
- [E] The package name must correspond to the directory relative to the source folder: `src/my/pkg/Foo.cres` contains `package my.pkg;`.
- [E] Project file `cres.yaml` in the project directory with entries `name`, `version`, `type` (`executable` or `library`), `main` (for programs only: source file with `main`), `sources` (source folder), `dependencies` and `symbols` (own icons per mode).
- [E] Dependencies are entered in `dependencies`: local with `name` and `path`, from the central register with `name` and `version` (Section 13b).
- [E] The packages of a library begin with their name (`mathlib.geometry`), so two libraries can never contain the same package.
- [E] Only directly entered dependencies can be used. Types from the dependencies of a library can only use a project if it enters them itself.
- [E] Libraries are shipped in the interim representation, sharing the debug and release modes, so that the release compiler can generate generic types of a library for new type arguments.
- [E]Clarification (21.11.2026): Because `#if` is resolved before parsing, the intermediate representation depends on the mode and operating system. A library is therefore published as source text; the intermediate representation is built from it for each combination (section 13b). The compiler thus always has the intermediate representation available for generic types.
- [E] Conditional compilation over lines beginning with `#`: `#if debug`, `#else`, `#endif`. Inactive branches are skipped during parsing, i.e. checked neither syntactically nor semantically.
- [E] In addition `#elif`; conditions with `!`, `&&`, `||` and brackets, e.g. `#if debug && !windows`.
- [E] Predefined symbols: exactly one of `debug` or `release` and the operating system ()`windows`, `linux`, `macos` Own icons only in the project file, not in the code; there is no `#define`.

## 13a. Export

- [E] `export` ahead `class`, `mixin` or `enum` makes one guy usable in other projects. `export` A guy is only visible in his own project.
- [E] Members are not exported individually. In another project, a member is visible if his type is exported and the member is `public`; for subclasses in other projects, additionally `protected`.
- [E] Public members of exported types may use only exported types in their signature; otherwise, the compiler will report an error.

## Central directory for libraries

Points with [A] are from the proposal and were adopted without objection.

- [E] Name with Owner: A library in the directory is called `besitzer.name` (`acme.json`); the owner is a user or organization account; the library's packages begin with this name (`acme.json.parser`). Owner and library names must not contain keywords.
- [E] Version resolution after Minimal Version Selection (like Go): Each dependency is called a minimum version; for each library, the highest minimum version is taken. per program, each library exists only in one version; if dependencies require different main versions, this is an error. Two main versions side by side are only available under different names (`acme.json2`).
- [E] Source code is published. The directory reproducibly builds the intermediate representation for the six standard combinations (`debug`/`release` × `windows`/`linux`/`macos`). The compiler loads the appropriate variant; if it has its own symbols or a missing variant, it builds it itself.
- [A] Versions follow Semantic Versioning. `cres publish` compares the exported interface (exported types with their `public` and `protected` members) to the previous version; removed or modified parts require a new main version, new parts a new minor version. Otherwise, the list shall reject publication.
- [A] Lock file `cres.lock` with exact version and checksum of each library. A public log of all published checksums makes subsequent exchanges recognizable.
- [A] Published versions are immutable; instead of being deleted, they are marked as withdrawn. Existing lock files continue to build.
- [A] Entry in `cres.yaml`: `dependencies` with `name` and `version` (minimum version) or `path`; optional `registry` for own or mirrored directory.
- [A] Not in version 1: optional functions of a library (such as `features` in Cargo), multiple versions of the same library in a program, scripts that run when built.
- [E] The standard library is under the reserved owner `cres` (`cres.collections`, `cres.io`); no one else can publish under `cres`.
- [E] The directory on the network (decided on 29.11.2026, milestone M18; the rules follow as Section 5b of chapter 11):
  - `registry` in `cres.yaml` and `CRES_REGISTRY` accept a URL as well as a folder: `https` always, `http` only for an address on the local machine.
  - `crescc registry serve <folder>` serves a directory in the file system (R-11.26) read-only over HTTPS (or HTTP on loopback), with port, certificate and key as options. Publishing and withdrawing still happen with `crescc publish` and `withdraw` on the directory's machine; accounts and publishing over the network are not part of M18.
  - Protocol under `/v1/`: the versions of a library with a mark for withdrawn ones, a manifest per version with path and SHA-256 of each file, the individual files and the checksum log.
  - The public checksum log is a sequence of entries (sequence number, library, version, checksum of the library, hash of the previous entry). `publish` and `withdraw` append, nothing is changed. The client remembers the last entry it has seen and rejects a log that does not start with the known one.
  - Downloaded libraries are kept in a cache (`CRES_CACHE`, otherwise a folder in the user directory). A library is used only after it has been checked against the manifest, the log and `cres.lock`. If everything locked is in the cache, the compiler builds without network.
  - Not in M18: signatures, prebuilt intermediate representations, mirrors and the combination of several directories.

## 14. Variables and Constants

- [E] `const` identifies constants.
- [E] Type inference with `var`: The type results from the initialization expression.
- [E] Exactly one variable per declaration; `i32 a, b;` does not exist. Several variables at once are introduced only by Tuple Declaration: `(i32 a, string b) = f();`
- [E] In the `for` head also a Tuple declaration is allowed: `for ((i32 i, i32 j) = (0, n); i < j; i++, j--) { ... }`
- [E] Local `const` variables may be calculated at maturity but not reallocated.
- [E] `const` applies low: No `mut` methods may be invoked on a `const` object.
- [E] `const` fields are set only in the constructor. `static const` Requires a value that is fixed at compile time.
- [E] Parameters do not carry `const`; without `mut` they are only legible anyway.
- [E] Secure initialization: Local variables must be assigned on each path before the first reading; there are no default values. Nullable fields without initializers are `null`; all others are set by the constructor.

## 15. Built-in functions and standard library

- [E] `assert` is tested in both modes and throws at `false` (section 19).
- [E] Built-in functions in version 1: `print(string)` and `assert(bool, string)`, plus `replace` and `take` for fields (section 17, V-3) and `same(a, b)` for the identity of objects (section 8) and `fail(text)` for a deliberate program error (section 22).
- [E] Scope of the standard library: first cut, sufficient for a self-translating compiler (section 24).

## 16. Findings from the Grammar Test

The grammar is available as "Cres.g4" and has been tested.

- [E] Lambdas are at the expression level. The hull reaches to the end of the surrounding expression; as an operand or for a direct call, a lambda must be clamped. `(i32 x) => x + 1` Ambiguous.
- [E] Case marks are literals, constant or variant names and variants with bindings (`case Circle(r):`, qualified `case Shape::Circle(r):`), not any expressions. `Circle(r)` At the same time call and pattern.
- [E] Shift operators consist of two tokens so that `List<List<i32>>` is readable. side effect: `a > > b` with space is accepted.
- [E] To the left of `=` is only a name, field, index access or tuple.

Findings from the test, meanwhile decided:

- [E] Keywords in package names are prohibited (see Section 13).
- [E] The copy is called `copy(a)` (see Section 8).
- [E] `List<Foo>::create()` is permitted (see Section 10; originally with `.`, since 20.11.2026 with `::`).
- [E] All keywords remain reserved, including `shared`, `weak`, `own`, `base` and `cast` The only exception is `main`.

## 17. Determinations from the Ownership Core calculus

In the preparation of Chapter 5 (“Cres Ownership Core Calculus”), the following points were raised and decided on 18.11.2026, where the reasons are in Section 2.

- [E] V-1: `shared` Objects are mutable. The exclusivity is checked for them at runtime; a conflict throws `BorrowError`, in both modes.
- [E] V-2: Accesses never go directly through a `shared`- or `weak`-field; the compiler creates a local auxiliary variable for this. `this.next.name()`.
- [E] V-3: Do not move out of fields, but there are two built-in functions: `replace(mut x.f, neu)` sets the new value and delivers the old one; `take(mut x.f)` is only available for nullable fields, sets the field to `null` and delivers the old value.
- [E] V-4 (as amended on 21.11.2026): Methods may return Borrows which are `this` date of issue `ref V get(K k)`, mutable `ref mut V at(K k) mut` with `return mut …;` At the call point, the Borrow is considered a loan to the recipient until the end of the statement or, with `ref` until the end of the block. Borrows to return parameters remains forbidden. Nuclear calculus R-5.23, R-5.24; tested in the FCres model.
- [E] V-5: A move in only one `if` branch is allowed; after that the variable is considered moved, released by drop flag.
- [E] V-6: `weak` is created only from `shared`; access to `w.lock()` with result `shared T?`.
- [E] V-7: Sharing order: local variables backwards; for objects first destroyer, then fields backwards, base class last.
- [E] V-8: A reading borrow only protects what can be reached via `own` edges; objects reached via `shared` remain changeable (with runtime testing according to V-1).
- [E] V-9: `shared` values are implicitly copied at assignment and handover (counter + 1); from `own` is `shared` only at explicit `shared` target (variable, field or parameter); from `shared` is never `own`, but there is `copy(s)`.
- [E] V-10: In the constructor, all fields must be set before `this` is used other than for setting fields.
- [E] V-11: An exception that leaves a destructor terminates the program.
- [E] Named local borrows (20.11.2026): `ref Foo f = list[0];` borrows reading, `ref mut Foo g = mut x.child;` changeable; `mut` precedes type and initializer as for parameters and calls; the borrow is valid until the end of the surrounding block, as for local slices. The initializer must be a location (variable, field or index access). `ref` Only exists for local variables, not at fields, parameters, `for` header, ownership form, or with `var`. `ref` is a reserved word.

## 18. Determinations from Chapter 4 (Types)

When Chapter 4 (“Cres Types”) was formulated, minor points had to be defined in addition; they were decided on 20.11.2026.

- [E] V-4.0: `i32 + ui32` has the common type `i64` and is not an error (correction of the original example); error only without common type (`i64 + ui64`).
- [E] V-4.1: `char` has comparisons, no arithmetic; `cast<char>(n)` with invalid scalar value raises in both modes.
- [E] V-4.2: Shift count outside the range: Exception in the debug, modulo bit width in the release; `>>` arithmetic for signed types.
- [E] V-4.3: Bit operators for integers only and `byte`; `bool` has only `!`, `&&`, `||`, `==`, `!=`.
- [E] V-4.4: Strings unchangeable; `+` only between strings; `==` by content, `<` lexicographical by scalar values.
- [E] V-4.5: Equality over the generic mixin `Equatable<T>` with `bool equals(T other)`; primitive types, `string` and enums without data are self-evident `Equatable`.
- [E] V-4.6: `as` requires a real subtype; result is a Borrow `C?` or `shared`-target `shared C?`; no downcast with transfer of ownership.
- [E] V-4.7: Enum variants without value: previous value + 1, the first 0.
- [E] V-4.8: Tuples, arrays and function types do not have `==`; Tuple literals take element types from context. Changed on 12.12.2026 (M50): tuples have `==`, `<` and `hash` when their elements allow it (R-4.50), an element access `t.0` as a read place (R-4.49) and destructuring lambda parameters (R-10.19).
- [E] V-4.9: No automatic conversion between `T[N]` and `T[]`; array size ≥ 0.
- [E] V-4.10: Conversion to floating point rounds to the next value and never throws.
- [E] V-4.11: `null` needs a nullable context (`var x = null;` is an error); no `T??`, no `void?`.
- [E] R-4.16 and R-4.7 (clarified on 14.12.2026, audit report of 14.12.2026): the shift count has the context `i32`; a literal there must fit `i32`, a shift count with a type of its own keeps it. The text said "no context" before, under which `a << 2147483648` would have been valid with a shift count of type `i64`; all three implementations already rejected it. No program changes.
- [E] R-4.16 and R-4.14 (clarified on 14.12.2026, audit report): `<<` fills with zeros and drops the bits shifted out in both modes; this is not an overflow under R-4.14 (`i8 a = 64; a << 1` is −128). Reason: a shift works on the bit pattern, debug and release mode stay the same, and `cres.random` already relies on it. All three implementations behaved this way.
- [E] R-4.15 (clarified on 14.12.2026, audit report): `%` on floating point numbers is the remainder of the division rounded toward zero (`fmod`), with the sign of the left operand as for integers, and never throws; `a % 0.0` is NaN. The reference to IEEE 754 alone would have meant its `remainder` (`7.0 % 4.0` would be −1), and the sentence about `%` by 0 did not name the type. All three implementations behaved this way, like C, Java, C# and Rust.

## 19. Determinations from Chapter 6 (null safety)

Decided on 20.11.2026; details in "Cres Null Safety".

- [E] Full flow analysis for the narrowing: right side of `&&` and `||`, `!`, `? :`, `else` branches, `while` and `for` conditions and any branch that does not end normally (`return`, `throw`, `break`, `continue`).
- [E] `assert(c, text)` is active in both modes and then constricts like a fulfilled condition.
- [E] `x == null` and `x != null` with non-nullable `x` are errors; likewise `?.` and `??` on non-nullable values.
- [E] A generic `T?` coincides with `T` when `T` itself is nullable (`T = Foo?` yields `T? = Foo?`).
- [E] A narrowing ends with the next assignment to the variable, after which the type of the new value applies; after `if` no exit, the intersection of both paths applies.
- [E] Nullable fields are fetched for testing: `own` fields with `ref` (or removed with `take`), `shared` fields by copy. Array elements are never narrowed, but also fetched with `ref`.
- [E] `x?.m()` has the type `R?`; for `void` only as statement; for `null`, the rest of the chain is skipped. `a ?? b` is `T` if `b` is not nullable, otherwise `T?`; `b` is evaluated for `null` only.
- [E] No `??=` in version 1.
- [E] `this`, results of `new`, Literals except `null` and parameters without `?` are never `null`.
- [E] (16.12.2026, V-6.2) If a lambda assigns a nullable value to a captured variable, its narrowing ends outside from the position of the lambda on, also within the same expression, and in the body already at its start, because the lambda can run more than once. A target or container that is determined again after the value or the index (R-8.4) must not lie under a variable whose narrowing ends in this way. Rejected: refusing every such assignment, and ending the narrowing only at the call the lambda is passed to.

## 20. Determinations from Chapter 7 (classes, mixins, type parameters)

Decides on 21.11.2026; details in "Cres Classes and Generics".

- [E] Methods and constructors may be overloaded. Variants may differ not only in return type or only in ownership and borrow markings; a static and an instance method may not be the same.
- [E] Resolution by order of precedence per argument: exactly the same type, then literal and number adjustment, then upcast, then `T` → `T?`. The variant is chosen which is nowhere worse and at least once better; non-generic variants beat generic; otherwise ambiguity errors.
- [E] Additional rule (supplemented when formulating, adopted on 21.11.2026): In the case of equal rank, the more special parameter type wins (which can be automatically converted into the other, e.g. `i32` before `i64`, `Circle` before `Shape`). Without it, `f(x)` would be ambiguous with `x : i8` `f(i32)` and `f(i64)`.
- [E] A mixin conflict is solved by the class itself defining the method as `override`; `M::m()` invoking the version of the mixin `M`, `base.m()` that of the base class.
- [E] `copy` is virtual: `copy(a)` copied according to the actual class. If a class `copy`, each subclass must have its own `copy`; the base part is copied with the `copy` of the base class.
- [E] are members before the first visibility label `private`.
- [E] If a class does not have a constructor, there is a parameterless one if each field has an initializer or is nullable.
- [E] `override` requires exactly the same parameter types, ownership modes, `mut` mode and return type; visibility must not become narrower. Overwritten methods remain virtual; no `sealed` in version 1.
- [E] Mixins are allowed to import other mixins. They have no static methods and no constants; all methods are `public`.
- [E] Generic generation via the constraint `new()` as permitted in C#: `class Pool<T : new()>` `new T()`; the type argument requires a parameterless constructor.
- [E] Virtual calls are allowed in the constructor only after complete initialization and then dynamic; in the destructor also dynamic.

## 21. Determinations from Chapter 8 (Statements and expressions)

Decides on 21.11.2026; details in "Cres Statements and Expressions".

- [E] Assignments and compound assignments are only statements (and in the `for` head); `x = y = 0;` and `if ((x = f()) != null)` do not exist. `++` and `--` may be expressed in terms: `i++` delivers the old value, `++i` the new value.
- [E] evaluation from left to right; receiver before arguments; in assignments first the parts of the target, then the right side.
- [E] `x op= e` means `x = x op e` with a single evaluation of `x`; the result must automatically fit into the type of `x`.
- [E] Methods with return type must end with `return` or `throw` on each path.
- [E] `switch` over integers, `char`, `string` and enums; duplicate marks are errors; without `default` only for complete enums.
- [E] `break` directly in a `case` terminates the `switch` (as in C/Java); `continue` always applies the loop.
- [E] Type of `c ? a : b`: common number type or the type of branch to which the other automatically merges; no search for common base class.
- [E] `(a, b) = (b, a);` First evaluates the right side; exchange works.
- [E] `for (x : c)` runs over arrays, vectors, slices, strings and classes with the library mixin `Iterable<T>`.
- [E] An unused result of an appeal is an error. Deliberate rejection: `discard list.pop();` Methods with `nodiscard` cannot be discarded with `discard` either.
- [E] Unreachable code generates a warning; thus, the specification also knows warnings in addition to errors.
- [E] No jump marks (`break outer;`) and no areas on strings in version 1.
- [E] V-8.1: Local variables must not obscure other local variables and parameters; fields already (added when formulating, adopted on 21.11.2026).
- [E] V-8.2: `nodiscard` belongs to the signature and must be adopted when overwriting and fulfilling a requirement; in `void` methods it is an error (added when formulating, adopted on 21.11.2026).
- [E] R-8.4 (clarified on 14.12.2026, audit report of 14.12.2026): with a tuple target the right-hand side is evaluated first; the subexpressions of each target (receiver, index) are evaluated only immediately before it is written, from left to right. With `i == 0`, `(i, a[i]) = (1, 42);` therefore writes to `a[1]`. This is the reverse of the simple assignment, which determines the target first; the rule now says so. Reason: the values must be fixed before the first write (swapping), and determining and writing the targets one after the other needs no remembered places. All three implementations behaved this way.

## 22. Chapter 9 (Exceptions)

Decide on 21.11.2026; details in "Cres Exceptions".

- [E] Two types: Exceptions (triggered with `throw` and catchable with `catch`) and program errors (index, overflow, division by 0, invalid `cast`, `assert`, `BorrowError`, exception from a destructor, `fail`). Program errors are not catchable: destructors and `finally` still run, then the program ends.
- [E] Only `own` objects of subclasses of `cres.core.Exception` (fields `message`, `cause`, `suppressed`) are thrown.
- [E] A `finally` block must not be left with `return`, `break` or `continue`; a direct `throw` in it is an error.
- [E] shall make a call in the `finally` while an exception is already underway, the new one replaces the old one; the old one becomes `suppressed` The new ones are stored.
- [E] The first fitting `catch` catches; a `catch` behind a `catch` of its upper class produces a warning (unreachable).
- [E] The `catch` variable has the exception; `throw e;` it throws on (move).
- [E] When a constructor is thrown, set fields and a finished base portion are released; the class destroyer itself does not run.
- [E] Exit codes: uncaught exception 1, program error 2; message on the error output.
- [E] Stacktrace in debug mode always, left to the implementation in release mode.
- [E] No `using`/try-with-resources; cleaning up destructors.
- [E] New built-in function `fail(text)`: triggers a program error and never returns (counts as `throw` for narrowing, return and accessibility).
- [E] One `try` needs at least one `catch` or one `finally`.

## 23. Determinations from Chapter 10 (Lambdas)

Decide on 21.11.2026; details in "Cres Lambdas".

- [E] Recorded values of a `own` Lambda are immutable; a call never changes the lambda. `shared`-object that remains changeable via the reference (such as V-8).
- [E] In `Func` parameters bear the markings of method parameters: `Func<Foo, …>` Reading, `Func<mut Foo, …>` modifiable, `Func<own Foo, …>` adopted. `mut` is allowed only there.
- [E] A `own` lambda must not be used `this`; you get values into local variables beforehand.
- [E] A `own` lambda without an expected type gets its `Func` type from parameters and hull: `var f = own (i32 x) => x + 1;` is `Func<i32, i32>`.
- [E] A `own` lambda cannot capture a Borrow variable of an object type; write before `copy(x)`.
- [E] A normal lambda borrows a variable mutable when the body changes it, otherwise reading; the borrows are valid for the duration of the call.
- [E] A `own` lambda is detected when the lambda expression is evaluated; `own` values are shifted into it.
- [E] Function values are `own` objects: Assign moves, `shared` is possible, `copy` is not.
- [E] Return type from the print-out body or as a common type of all `return` values; an expected `Func` type is tested.
- [E] Call with `f(args)`, also via fields and parameters; reads only. A `Func` parameter without `own` may be called and passed on as often as desired, but not saved.
- [E] Lambdas do not provide borrows.

## 24. Determinations from Chapter 13 (Standard Library, First Section)

Decided on 21.11.2026; details in "Cres Standard Library".

- [E] The first section covers exactly what a self-translating compiler written in Cres needs, until then the libraries under `cres` remain on version 0.x and are allowed to change.
- [E] Modules: `cres.core` (Exceptions, `Equatable`, `Comparable`, `Hashable`, `Iterable`), `cres.text` (String methods, `StringBuilder`, character classes), `cres.fmt` (Numbers ↔ Text), `cres.collections` (Vector methods, `Map`, `Set`, sorting), `cres.io` (files, directories, paths, console), `cres.env` (Ambient variables, platform).
- [E] iteration of own classes via a cursor protocol: `Iterable<T, C>` with `begin`, `done`, `next` and `ref T at(C)`. The cursor is an ordinary value; the loop borrows the collection. Iterator objects do not exist because they would need borrows in fields.
- [E] Primitive types and `string` have built-in methods and static members: `n.toString()`, `s.substring(1, 3)`, `i32::parse(s)`, `i64::MAX`.
- [E] `N::parse(s)` Throws one `FormatException`; `N::tryParse(s)` delivers `N?`.
- [E] V-13.1: Several libraries at `cres`, shipped with the compiler, without entry in `cres.yaml`; `cres.core` is visible without `using`.
- [E] V-13.2: Deterministic iteration: `Map` and `Set` in insertion order, `Dir::list` sorted.
- [E] V-13.3: None `exit`; provides the exit code `main`.
- [E] V-13.4: `print(text)` writes with a break of lines; without a break of lines `Console::write`.
- [E] V-13.5: `get(k)` provides `ref V?`; `at(k)` requires an existing key, otherwise program error.
- [E] V-13.6: A Borrow method may also return via `ref` variables, loop elements and other Borrow calls originating from `this` (not yet shown in the FCres model). Extended and implemented on 23.12.2026, §24m.
- [E] V-13.7: `<`, `<=`, `>`, `>=` for types with `Comparable` call `compareTo`.

## 24a. Expansion of the standard library and cres.random

Decide on 23.11.2026; details in “Cres Standard Library”, sections 9 and 10.

- [E] V-13.9: New packages under `cres` add to the library without changing the first cut; they remain on 0.x until self-translation. When porting from other languages: no `Optional`/`Result` (`T?`, `try…`, Exceptions do this), borrowing before consuming, determinism, same behavior in both modes (no reliance on the overflow behavior of the release mode). New packages are written in Cres itself where possible and serve as a load test for M6.
- [E] The expansion follows a roadmap in three phases (working status): A next to M6 (vector algorithms, `Deque`, `cres.math`, `cres.random`, text and IO expansion), B after self-translation (`cres.iter`, `cres.regex` according to RE2-Art, `cres.json`, `cres.time`, `cres.encoding`, `cres.hash` with SHA-256 for `cres.lock`), C with the threads (`cres.sync` with channels per `own`, `cres.process`, `cres.net`).
- [E] R-13.23: `cres.random.Random` is a seedable generator with a fixed algorithm: Seeding by SplitMix64, step by `xoshiro256**`; same seed delivers the same sequence on each platform and in both modes. The arithmetic modulo 264 is calculated without overflow.
- [E] R-13.24: `nextUi64()`, `nextInt(bound)` (uniformly distributed without modulo-bias by discard; `bound ≤ 0` is a `FailError`), `nextFloat()` in `[0, 1)` with 53 bits, `nextBool()` as the uppermost bit.
- [E] R-13.25: `shuffle<T>(mut T[] v)` mixes with Fisher-Yates over `remove`/`insert`; an exchange of two indices is not possible (V-3, overlap of unknown indices).
- [E] V-13.10: Vector algorithms that can be written in Cres come up as static generic methods of the auxiliary class `Vectors`, not as built-in methods `T[]` (built-in methods produce a divergence in M6 until redrawing). Built-in methods remain what Cres cannot efficiently express (`sort`). Shiftable algorithms use `remove`/`insert` and are quadratic; this is sufficient for the reference.
- [E] R-13.26: `Vectors.binarySearch` (Comparable, ascending sorted slice, position or `null`) and `Vectors.equals` (Equatable, elemental comparison; fill the gap that arrays do not have `==`).
- [E] R-13.27: `Vectors.reverse`, `retain` (predicate) and `dedup` (consecutive duplicates) modify `mut T[]` via `remove`/`insert`; work for any element type, including `own` objects.
- [E] R-7.26 also enforced for method calls: so far `cresc` Constraints only checked for class instantiation, not generic methods; a call such as `binarySearch` with a type without `Comparable` was accepted and failed only at runtime. When writing to `Vectors` noticed and in `cresc` (`body.rs`) and in the compiler in Cres (`Checker.cres`) Resolved; new test `n08_vectors_ohne_comparable` The specification ()R-7.26) already demanded the exam.
- [E] V-13.11: `cres.math` provides `f64` functions. Rounds and `clamp` are pure Cres source text; `sqrt` is built-in (correctly rounded to IEEE 754, sample `fail("eingebaut")` without M6 divergence).
- [E] R-13.28: `Math.PI`/`Math.E`, `sqrt` (correctly rounded, `x < 0` → NaN), `floor`/`ceil`/`trunc`/`round` (exact integer, `round` at .5 away from zero); NaN/±∞/±0 are retained.
- [E] R-13.29: `Math.clamp(x, lo, hi)` Limited to `[lo, hi]`; `lo > hi` is a `FailError`, NaN remains NaN.
- [E] R-13.30: `cres.text.Text` (pure Cres source text following the pattern of `Fmt`) supplements the string methods with `lines` (CRLF-capable, not a final blank line element), `removePrefix`/`removeSuffix`, `repeat` (`n < 0` → `FailError`) and `splitLimit` (maximum limit parts, last part is the remainder; `limit < 1` or empty sep → `FailError`).
- [E] R-13.31: `File` receives `appendText`, `copyFile`, `moveFile`, `delete`, `size` (built-in, file system access; `IOException` in case of errors). `copy` is a keyword, therefore `copyFile`/`moveFile`. `copyFile`/`moveFile` replace an existing target. Mtime and buffered reading follow later (Mtime needs `cres.time`).
- [E] R-13.32: `Deque<T>` (pure Cres source text, vector-based, `Iterable<T, i64>`) with `pushFront`/`pushBack`, `popFront`/`popBack` (empty → `IndexError`), `front`/`back` (`ref T?`), `length`/`isEmpty`/`clear`. Operations at the beginning are linear; a ring buffer would be a later built-in variant.
- [E] R-13.33: `Map.getOrPut(own K key, Func<V> factory)` delivers `ref mut V`; if the key is missing, it is inserted `factory()` (only called then). Built-in so that `own` keys can also be used (a pure Cres version would have to reuse the moved key after `put`).

- [E] V-13.37 (adopted on 26.11.2026): `Math.pow`, `Math.exp`, `Math.log`, `Math.sin`, `Math.cos`, and `Math.tan` as incorporated (`fail("eingebaut")`, Dispatch in `stdlib.rs`); results platform-dependent, not bit-equal; within a platform deterministic, both modes equal.
- [E] V-13.38 (adopted on 26.11.2026): `Vectors.count<T : Equatable<T>>(Slice<T> s, T x)` as a static generic method of auxiliary class `Vectors`; counts the occurrences of `x`, yielding empty slice `0`.
- [E] V-13.39 (adopted 26.11.2026): `Vectors.any<T>(Slice<T> s, Func<T, bool> predicate)`, `Vectors.all<T>(…)` and `Vectors.none<T>(…)` as static generic methods; predicates on the slice, empty slice: `any` → `false`, `all` → `true`, `none` → `true`.
- [E] V-13.40 (adopted on 26.11.2026): `cres.text.Text` adds `isBlank` (about `trim`), `substringBefore`/`substringAfter` (about `splitLimit` with `limit = 2`) and `capitalize`, `toUpperCase` and `toLowerCase` (about `substring` and the Builtins `toUpper`/`toLower`); pure Cres source text, V-13.10, sample `Fmt`.
- [E] V-13.41 (adopted on 26.11.2026): `cres.math.Math` supplemented by the transcendents `log10`, `hypot`, `atan2`, `sinh`, `cosh` and `tanh` (built-in, dispatch in `stdlib.rs`, platform-dependent, not bit-like, V-13.11) and the conversions `toDegrees`/`toRadians` (pure Cres source text, arithmetic about `Math::PI`).
- [E] V-13.42 (adopted on 26.11.2026): `cres.iter.Iter` (pure Cres source text, V-13.10, pattern of `Vectors`) supplemented `cres.iter` with the lazy operations `map`, `filter`, `take`, `flatMap` and `chain` over `Slice<shared T>` with result `shared T[]` (elements divided instead of shifted, R-5.3); Porte: Rust `Iterator`, Kotlin Sequence, C++20 ranges.
- [E] Standard library phase B as milestone M13 (decided on 28.11.2026; the rules follow as new sections in the Standard Library chapter):
  - `cres.time`: `Duration` in nanoseconds, monotonic `Instant`, `SystemTime` since 1970 in UTC, `DateTime` in UTC and in the local time zone of the system (only its offset, no time zone database), ISO 8601. Only the clocks and the local offset are built in; programs whose output depends on the clock or the time zone have several permitted behaviors.
  - `cres.regex`: RE2 subset (classes, greedy and lazy quantifiers, `{m,n}`, alternatives, numbered and named groups, anchors, `\d` `\w` `\s`, Unicode), no backreferences and no lookaround; Pike VM in Cres with running time linear in the length of the input.
  - `cres.encoding`: Base64 (standard and URL, with and without padding), hex and UTF-16 in Cres.
  - In addition `chunked`, `windowed`, `zip` (by V-13.53 in `cres.iter.Iter` instead of `Vectors`) and the modification time of files.
- [E] V-13.43 (adopted on 28.11.2026): `Duration`, `Instant`, `SystemTime` and `DateTime` are immutable classes; every operation returns a new `own` value. `Duration`, `Instant` and `SystemTime` import `Comparable` and `Hashable`, so they can be keys of a `Map` and be sorted. Version 1 has no value types, so these are ordinary classes with one `i64` field.
- [E] V-13.44 (adopted on 28.11.2026): The resolution is one nanosecond in an `i64`. That covers about ±292 years: a `SystemTime` lies between 1677-09-21 and 2262-04-11 (UTC). Arithmetic beyond that is an overflow (R-4.14), as for `i64`.
- [E] V-13.45 (adopted on 28.11.2026): `DateTime` uses the proleptic Gregorian calendar and a fixed offset from UTC in whole minutes. The local time zone is read only as its offset at a given instant (`SystemTime.toLocal()`), including daylight saving time; there is no time zone database and no zone name.
- [E] V-13.46 (adopted on 28.11.2026): Text follows the extended form of ISO 8601 only: `2026-11-28T14:05:09Z`, `2026-11-28T15:05:09.25+01:00`, durations as `PT1H30M` or `-PT0.5S`.
- [E] V-13.47 (adopted on 28.11.2026): Leftmost-first semantics as in RE2, Perl, Java and Go: of the matches that start at the leftmost possible position, the one a backtracking engine would find first; alternatives are tried from left to right, a greedy quantifier tries more repetitions first, a lazy one fewer. The Pike VM computes the same result by keeping its threads in priority order.
- [E] V-13.48 (adopted on 28.11.2026): Positions are indices of Unicode scalar values (`char`), like `substring` and `s[i]` (R-4.19, R-13.13), both in the text and in the pattern.
- [E] V-13.49 (adopted on 28.11.2026): `\d`, `\w`, `\s` and `\b` are ASCII only, as in RE2: `[0-9]`, `[0-9A-Za-z_]`, `[\t\n\f\r ]`. `.` and classes match any scalar value. Unicode properties (`\p{L}`), flags such as `(?i)` and multi-line anchors are deferred.
- [E] V-13.50 (adopted on 28.11.2026): Limits instead of slow cases: a repetition count above 1000 and a program of more than 100,000 instructions are errors of the pattern.
- [E] V-13.51 (adopted on 28.11.2026): Errors are an `EncodingException : FormatException` with the position of the first invalid character (for UTF-16: the byte offset). White space, line breaks and non-zero padding bits are invalid (RFC 4648, section 3.5: canonical encoding).
- [E] V-13.52 (adopted on 28.11.2026): `Base64::encode` uses the standard alphabet with padding, `encodeUrl` the URL alphabet without padding; `decode` requires the padding, `decodeUrl` accepts the URL alphabet with and without it. A byte order mark is neither written nor removed by `Utf16`.
- [E] V-13.53 (adopted on 28.11.2026): The views go into `cres.iter.Iter`, not into `Vectors` as the decision for M13 said: like `map` and `chain` (V-13.42) they return new arrays whose elements are shared with the source, so they work for every element type without moving out of the source (R-5.3).
- [E] V-13.54 (adopted on 28.11.2026): The ends of a `Child` are separate `own` values taken out once (`takeInput`, `takeOutput`, `takeErrorOutput`), not fields and not borrows; this lets two threads read standard and error output at the same time, and an end may outlive its `Child`.
- [E] V-13.55 (adopted on 28.11.2026): An end not taken is closed at `wait`, `waitWithin` or the release; an output is then read and discarded. A process thus cannot hang on a full pipe that nobody reads. Passing the outputs through to the caller's console remains reserved for `call`.
- [E] V-13.56 (adopted on 28.11.2026): Writing to a closed standard input returns `false` like `send` instead of throwing an exception; on POSIX, `SIGPIPE` is disabled for the program.
- [E] V-13.57 (adopted on 28.11.2026): Streams are text in UTF-8 with replacement by U+FFFD as with `run`; byte streams are deferred.
- [E] V-13.58 (adopted on 28.11.2026): `kill()` terminates immediately (`SIGKILL`, `TerminateProcess`); the exit code is then 137 everywhere (128 + 9 according to R-13.43, on Windows set as the exit code of `TerminateProcess`). During the unwinding after a program error, releasing a `Child` terminates the process instead of waiting for it.
- [E] V-13.59 (adopted on 28.11.2026): `IpAddress` and `SocketAddress` are values with one canonical text (IPv4 dotted decimal, IPv6 according to RFC 5952 without embedded IPv4), so that both compilers print the same address whatever the system returns; there is no zone index. `parse` returns `null` instead of throwing, like `tryParse`.
- [E] V-13.60 (adopted on 28.11.2026): The ends of a `TcpStream` are taken out like those of a `Child` (V-13.54). A stream that keeps its ends reads and writes itself, so that simple clients need no `null` checks; after taking an end out, the matching members of the stream are a program error, because otherwise two owners would use one end.
- [E] V-13.61 (adopted on 28.11.2026): Writing to a closed connection returns `false` like `send` and `ProcessWriter.write` (V-13.56); a connection reset by the other side counts as its end when reading. Only failures to resolve, connect or bind and unexpected errors of the system are a `NetException`, a subclass of `IOException` whose `path` is the target.
- [E] V-13.62 (adopted on 28.11.2026): Reading with a timeout returns `null` on expiry; `atEnd()` then tells whether the end had been seen, like `isClosed()` after `receiveWithin` (V-16.17). It does not wait, so it only knows an end a read has seen.
- [E] V-13.63 (adopted on 28.11.2026): Connecting and binding use the addresses of a name in the order of the system. Conformance tests use only the loopback interface and port 0 and check UDP only where loss on loopback does not change the result; a datagram has at most 65,507 bytes.
- [E] V-13.64 (adopted on 29.11.2026): A TLS connection is a `TcpStream`, not a class of its own. Code that reads and writes, takes the ends out or sets timeouts works unchanged over TLS, and `cres.http` needs only one path for `http` and `https`. The encryption is a property of the runtime object behind the stream.
- [E] V-13.65 (adopted on 29.11.2026): TLS uses the system's implementation: SChannel on Windows, OpenSSL 3 on Linux and macOS, which `crescc` loads only on first use. Cres implements no cryptography itself, the system's certificate store applies, and security updates come with the system. Wording of error messages and the exact list of cipher suites may therefore differ between systems (V-13.12).
- [E] V-13.66 (adopted on 29.11.2026): Verification cannot be switched off. Test servers and own certificate authorities are trusted with `trust(pem)` instead; a switch would be copied into production code from examples.
- [E] V-13.67 (adopted on 29.11.2026): `cres.http` is Cres source on top of `cres.net` and `cres.tls` with one request per connection. Parsing HTTP is where mistakes are easy; written in Cres it is checked by the language, behaves the same in both compilers and is a test for the standard library. Keep-alive and HTTP/2 can follow without changing the interfaces.
- [E] V-13.68 (adopted on 7.12.2026): V-13.10 is stated more precisely: built in is what cannot be expressed in Cres, or not with the right running time (`reserve`, `swap`, `append`, `addAll`, `lastIndexOf`, `isEmpty` on built-in types, the methods of numbers). Everything else is Cres source in `Vectors`, `Fmt`, `Math`, `Iter` and the classes themselves, so that it behaves the same in all implementations.
- [E] V-13.69 (adopted on 7.12.2026): Methods that copy elements (`addAll`, `chars`) require elements that can be copied: primitive values, `string` and `shared` elements, like `Iter` (R-13.42). For all element types there is the moving form `append(own T[] other) mut`. A call of `addAll` with elements that can only be moved is rejected (R-13.100) instead of copying silently or moving out of a borrowed section.
- [E] V-13.70 (adopted on 7.12.2026): `string` gets `lastIndexOf` (with and without a start position), `trimStart`, `trimEnd`, `isEmpty`, `chars`, `equalsIgnoreCase` and `compareIgnoreCase`. The last two compare character by character after `char.toLower()`, without language rules and without normalization: the result is the same on every system, and comparisons by language rules stay a separate library.
- [E] V-13.71 (adopted on 7.12.2026): `StringView` gets `indexOf(part, start)`, `lastIndexOf`, `contains`, `trimStart` and `isEmpty`; `StringBuilder` gets `isEmpty`, `appendInt`, `appendFloat` and `truncate`. `appendInt` and `appendFloat` are Cres source over `toString()`; avoiding the intermediate string is left to a later measurement.
- [E] V-13.72 (adopted on 7.12.2026, changed while implementing): There is no method `slice` on vectors: the range syntax `v[a..b]` of chapter 4 already yields a borrowed `Slice<T>`, and a second spelling would add nothing. `isEmpty()` and `lastIndexOf(T x)` exist on `T[]`; on `Slice<T>` and `T[N]` they are deferred until a use shows up.
- [E] V-13.73 (adopted on 7.12.2026): `T[]` gets `append`, `addAll`, `reserve` and `swap`. `Vectors::reverse` and `Random.shuffle` use `swap`, which makes `shuffle` linear instead of quadratic with unchanged results for the same seed.
- [E] V-13.74 (adopted on 7.12.2026): `Vectors` gets `minIndex`, `maxIndex`, `sumInt` and `sumFloat`. Positions instead of elements, because a position also works for elements that cannot be copied.
- [E] V-13.75 (adopted on 7.12.2026, reduced while implementing): `Map` and `Set` get `isEmpty()`. `keys()`, `values()`, `Set.addAll` and `toVector()` are deferred: a generic class cannot yet say "a copy of `K` if `K` can be copied" (a constraint `shared K` does not satisfy `Equatable<shared K>`, R-7.26), and limiting them to primitive keys would need a rule of its own. Iterating with `for` and collecting stays the way.
- [E] V-13.76 (adopted on 7.12.2026): `f32` and `f64` get `isNaN`, `isInfinite`, `isFinite` and the constants `NAN`, `INFINITY`, `NEGATIVE_INFINITY`, `EPSILON`. Integer types get `parse`/`tryParse` with a base, `toString(radix)`, `popCount`, `leadingZeros`, `trailingZeros` and `sign`. A base outside 2 to 36 is an `ArgumentException`, not a program error, because the base often comes from input.
- [E] V-13.77 (adopted on 7.12.2026): `char` gets `digitValue(radix)`; `Fmt::padLeft`/`padRight` get a fill character; `Math` gets `powInt` and `gcd`. `Text` gets no `padStart`/`padEnd`; `Fmt` stays the one place for padding.
- [E] V-13.78 (adopted on 7.12.2026): `Env` gets `currentDir`, `tempDir`, `vars`, `set` and `unset`; `File` gets `readText` and `readBytes`, `Dir` gets `remove`, `Path` gets `stem` and `isAbsolute`. `set` and `unset` change the process itself, under a lock of the runtime together with `get`; variables per child process stay deferred. `Path::isAbsolute` is textual and the same on every system, so that programs and tests do not depend on where they run.
- [E] V-13.79 (adopted on 7.12.2026): `Iter` stays with `shared` elements and immediate evaluation. `map` and `flatMap` get a second type parameter for the result; every existing call stays valid because the types are inferred. New are `skip`, `takeWhile`, `skipWhile`, `sumInt`, `sumFloat`, `minBy`, `maxBy`, `sortedBy` and `groupBy`. Lazy iterators stay deferred.
- [E] V-13.80 (adopted on 8.12.2026): `Map` receives `keys()` and `values()`, `Set` receives `toVector()` and `addAll(Slice<T>)`. They are built in and return copies; they require a copyable type (R-5.26), otherwise the call is an error by R-13.100. Reason: in Cres source, copying a value of type `K` fails at R-7.24, and the version over `shared K` from M36 did not fit `Map<string, i64>`.
- [E] R-5.26 (adopted on 8.12.2026): "copyable type" is a term of the language: primitive types, `string`, enums without data, `shared` and `weak` types, and `T?` and tuples of these. It is the set both compilers have not moved so far; the rule changes no program. Which library methods require it stays a fixed list (R-13.100). A constraint `Copyable`, copying values of a type parameter in a generic body and methods with their own constraints on generic classes are a separate, later milestone; the constraint is meant to be satisfied by the same set, so `m.keys()` stays valid then and only the message changes from R-13.100 to R-7.26.
- [E] V-13.81 (adopted on 8.12.2026): `Slice<T>` and `T[N]` receive `isEmpty()` and `lastIndexOf` like `T[]`.
- [E] V-13.82 (adopted on 8.12.2026): on Windows `Env` uses the wide-character functions (`GetEnvironmentVariableW`, `_wputenv_s`, `GetEnvironmentStringsW`); names and values are arbitrary text without NUL on every system. C libraries that call `getenv` still see the ANSI view on Windows.
- [E] V-13.83 (adopted on 8.12.2026): `StringBuilder.appendInt` and `appendFloat` are built in. Measured on 8.12.2026 (Windows, MSVC, release, 10 million calls): 255 ms against 582 ms for `append(n.toString())`, 2.3 times faster; the threshold of 1.5 is met.
- [E] R-7.17 (refined on 8.12.2026): an argument made of `? :`, `??` or parentheses whose ends are all number literals is ranked like a literal, with the worst rank of its ends. Reason: `f(b ? 0 : 1)` for an unsigned parameter failed with "No overload matches" when there were several variants, although every end fits.
- [E] R-8.19 (refined on 8.12.2026, error report of 8.12.2026): the rule separates ordinary, `mut` and `own` parameters. An assignment to a `mut` parameter of a primitive type or `string` takes effect at the caller's place, on every way out of the call. Before, the change was lost in all three implementations, and R-8.19 contradicted Chapter 5. Implemented as a copy in and the final value back; because the place is mutably borrowed during the call (R-5.10), this cannot be told apart from a reference.
- [E] R-8.24 (refined on 8.12.2026, error report): a name as a label is an enum variant or a constant with a literal value, every other name an error; duplicate labels are compared by value; at most one `default`. Before, `case seven` never matched, `case 0` and `case -0` counted as different, and with two `default` branches the interpreter and the native program chose differently.
- [E] R-8.4 (refined on 8.12.2026, error report): a tuple target stands only to the left of `=`, passes its types into a tuple literal on the right and names every variable and field path at most once; elements with an index may still repeat, because their equality shows only at run time.
- [E] R-6.18 and R-4.46 (enforced on 8.12.2026, error report): a fallback of `??` that fits neither `T` nor `T?` is an error; `++` and `--` require an assigned variable. The rules existed, the check was missing.
- [E] V-13.84 (adopted on 8.12.2026): `cres.http` leaves the standard library and becomes the external library `creslib.http` (repository `cres_http`, package `creslib.http`, rules H-1 to H-8 in its README, formerly R-13.86 to R-13.93). The standard library keeps what a program cannot write for itself (networking, TLS) and what the compiler needs; an HTTP client and server are ordinary Cres source on top of `cres.net` and `cres.tls` (V-13.67) and can evolve on their own. The compiler may depend only on the standard library, so it keeps its own copy as `compiler.http` (`cres-compiler/front/src/compiler/http/Http.cres`) for the directory on the network (R-11.32 ff.) and `crescc registry serve`. The rule numbers R-13.86 to R-13.93 are not reused; the tests `l93` to `l95` moved to the library as `t01` to `t03`.
- [E] V-13.85 (adopted on 8.12.2026): `cres.regex` leaves the standard library and becomes the external library `creslib.regex` (repository `cres_regex`, package `creslib.regex`, rules RE-1 to RE-5 in its README, formerly R-13.53 to R-13.57), as `cres.http` did (V-13.84). It is pure Cres source, nothing is built in and neither compiler uses it, so it needs no copy in the compiler. V-13.47 to V-13.50 continue to apply to the library. The rule numbers R-13.53 to R-13.57 are not reused; the tests `a14`, `n16` and `l57` to `l63` moved to the library.
- [E] R-7.29 (adopted on 9.12.2026, M38): `Copyable` is a built-in constraint in `cres.core`, declared as an empty mixin like `Transferable`, but not a type of values and not to be taken over with `import`. It is satisfied only by R-5.26, because copyability depends on the form of a type (`shared Foo` is copyable, `Foo` is not), not on its class. A type parameter with `Copyable` is copyable; in the generic body its values are copied and can be read from fields, elements and borrows. Nothing had to change at run time: the general versions in `CGen`, `cresi` and `cresc` already decide by the actual value and move only owned objects, which a copyable type never contains.
- [E] R-7.30 (adopted on 9.12.2026, M38): a method of a generic class or mixin can state its own constraints for type parameters of the class with `where`. Only on methods with a body that are neither `virtual`, `abstract` nor `override`, so that every call selects the statically checked method; the grammar already excludes `where` on abstract methods and requirements. `where` is a keyword only after the parameter list (`cres-compiler` uses it as a variable name). It is checked at the call against the type arguments of the receiver; in the body its constraints apply in addition to those of the class.
- [E] R-13.100 and R-13.105 (refined on 9.12.2026, M38): `Map.keys`, `Map.values`, `Set.toVector` and `Set.addAll` are declared with `where … : Copyable` and stay built in; `addAll` on `T[]` behaves that way. The special check in both compilers goes away; the message changes from R-13.100 to R-7.26.
- [E] R-13.104 (confirmed on 9.12.2026, M38): `Iter` stays with `shared` elements. The version with `Slice<T>` and `T : Copyable` made existing calls infer other types (`string[]` instead of `shared string[]`, `Map<K, T[]>` instead of `Map<K, shared T[]>`, rejection by R-4.31 in four tests); by the plan `Iter` then stays as it is.

## 24b. Chains instead of iterator objects (M39)

Decided on 9.12.2026; details in "Cres Standard Library", section 30.

- [E] R-13.109: Lazy iteration comes as **chains** (`xs.seq().filter(p).map(f).sum()`) that are not values. An iterator object in the usual sense cannot be written in Cres: it would have to keep a borrow of its source in a field (excluded by principle 2 of the core calculus) and store its lambdas (ordinary lambdas may only be arguments or be called directly, R-10.7; `own` lambdas capture by value and would force `shared` sources). A chain only exists within one expression or loop, so the source stays borrowed as in for-each and the lambdas capture by borrow.
- [E] R-13.110: The compiler fuses a chain into one loop before checking (a rewrite in both compilers, `Desugar.cres` in `front` and `desugar.rs` in `cresc`), so checking, `CGen`, `cresi` and `cresc` need no node of their own and give the same messages. Ordinary lambdas with an expression body are inserted.
- [E] `Iter` stays with eager evaluation (R-13.42); `flatMap`, `concat` and `toSet` on chains, chains as values and `mutSeq()` are not part of M39.
- [E] M43 (11.12.2026): `flatMap`, `concat` and `toSet` (R-13.111, R-13.112, R-13.114). A nested chain is rewritten along instead of passed as a value: the body of the lambda of `flatMap` becomes an inner loop, the argument of `concat` a second loop after the first, and the stages after `concat` stand in a body that both loops insert. Jumps that end the chain leave all loops through a flag (Cres has no labelled `break`, R-8.25). The element after `concat` has the same helper name in both parts, so checking finds a different element type at `concat` (R-13.114). For `toSet` the first element fixes the type of the set through `Sets::from` with a vector of that one element, which infers the element type; the further elements are added directly, and an empty chain takes the way through an empty vector of the same type. The rewrite needs no type in the text and no vector of all elements. Rejected: a lambda with a block body or a function value for `flatMap` (it would be called per element and could not end the chain from inside).
- [E] M45 (11.12.2026): `enumerate`, `zip`, `distinct`, `distinctBy` and `toMap` (R-13.111, R-13.112, R-13.116, R-13.117). M39 had excluded `zip` and `enumerate` because a pair with a borrow would be a tuple with a borrow (core calculus, principle 2; R-4.36). Since the rewrite binds every element as a local variable, no pair is needed: an element has **parts**, bound and dropped one by one, and the lambdas after it have one parameter per part; `for` decomposes them with `for ((T₁ x₁, T₂ x₂) : chain)`. Only `first`, `find` and `toVector` turn the parts into a tuple of copies or values of their own. The right side of `zip` is rewritten **pulling**: its state (index, cursor, counters, flags of its stages) lies before the loop, and at the place of `zip` a block fetches its next element. How it is traversed depends on its type; the silent check from M41 reports it at the place of `zip` (vector, vector of a primitive type, `string`, cursor by R-13.9). That is why the right side only allows stages that accept or discard an element in one step (R-13.117). `at(cursor)` on the right source means the method from `Iterable` as for `for`, also for `Map<i64, V>`, where an own `at(K)` would hide it otherwise (R-7.17). `distinct` and `toMap` create the set or map like `toSet` (M43) at the first element through `Sets::from` or `Maps::from`. Rejected: a tuple as element (borrows in values), `zip` over a vector of all right elements (memory, evaluation without laziness) and an error for a terminal operation in the argument of `zip` (its result is an ordinary value).
- [E] M46 (11.12.2026): collecting stages `sorted`, `sortedDescending`, `sortedBy`, `sortedByDescending`, `sortedWith`, `reversed`, `chunked` and `windowed` (R-13.118, R-13.119), `groupBy` and `countBy` (R-13.112), destructuring over map entries (R-8.23). A collecting stage splits the chain into sections; borrows on the source are stored as positions (index or cursor) and become the same borrow again after the stage, so sorting objects that cannot be copied needs no copy. Other borrows are copied by R-5.26, which keeps the rewrite as the only lowering. `compareTo` on `f32` and `f64` now follows the total order of `sort` (R-13.7), so that `sorted` and `sort` agree on NaN.
- [E] M49 (12.12.2026): destructuring tuples in `for` (R-8.23), `unpack` (R-13.126), `partition`, `minBy`, `maxBy` and `groupBy(key, value)` (R-13.112), `thenBy` and `thenByDescending` (R-13.127). An element of a tuple becomes reachable as a read borrow, the way a field is: the rewrite binds the tuple under a helper name and its elements through a member access with a name only the rewrite can write (`$0`, `$1`, …), which the checker types as an element of the tuple or as key and value of an `Entry`, and which the runtimes read as a view of the slot. How many parts `unpack` yields only the checker knows: as with `zip`, the quiet check from M41 reports the number at the place of `unpack`; without it the rewrite assumes two. An owned tuple before `unpack` is not destructured but kept for the iteration, so all parts stay borrows and follow the same rules as parts from the source (a terminal operation copies them). `thenBy` is no stage of its own but extends the keys of the collecting stage before it; the order comes from `Vectors::sortOrderWith` with a comparison over the key buffers. `minBy` and `maxBy` compare with `compareTo` like `sortedBy`, so `minBy(k)` yields the same element as `sortedBy(k).first()` and `maxBy(k)` the same as `sortedByDescending(k).first()`, also with NaN keys. Rejected: an element access `t.0` (not needed for this), an auxiliary call `$tupat(t, i)` instead of the member access (it would need a node of its own in all three lowerings) and destructuring an owned tuple at `unpack` (a tuple declaration needs written types, which the rewrite does not know).
- [E] M41 (9.12.2026): Whether a chain begins is decided by name resolution and the static type of the receiver, not by the shape of the text: `x.seq()` begins none if the type of `x` has a method `seq()` without parameters of its own, `Seq::range` none if `Seq` is not `cres.core.Seq`. Both compilers keep the rewrite before checking and settle the cases in question with a quiet check over the files with candidates: it reports which candidates are no chains and which sources are places; the affected files are rewritten again with these answers. Rejected: a node `Seq<T>` of its own in checking, because three lowerings would have to follow it. A source with an effect is bound before the loop (`var`, or `ref var` for a place), so it is evaluated exactly once, also with `take(0)`.

## 24c. Primitive places (M40)

Decided on 9.12.2026; details in "Cres Statements and Expressions" (R-8.19, R-8.23), in the core calculus ("Primitive Borrows") and in "Cres Standard Library" (R-13.10).

- [E] A mutable borrow on a primitive value or a `string` means the same as a `mut` parameter: every assignment takes effect at the place. This holds for `for (mut T x : mut c)`, for `ref mut T x = mut place;` and for results `ref mut T`, which return the place instead of a copy. The runtimes know a value "place" (object and slot) for this.
- [E] A loop variable without `mut` is read-only, also of a primitive type. Existing code had no assignment to such a variable; the change only rejects programs whose assignment had no effect before.
- [E] A call is not an assignment target, also not with the result `ref mut T` (`counts.at(key) += 1;` is an error). The place is bound first or passed as a `mut` argument. Reasons: assignments stay limited to names, fields and elements, as decided for Chapter 8; the lifetime of the place is visible at a binding; and an expression that looks like a value changes nothing.
- [E] In generic code the value decides at run time: a `mut` argument whose type is a type parameter writes back a primitive value or `string`, an object not. With this, `Mutex<i64>.lock((mut i64 n) => …)` also changes the state, which was lost before in all three implementations.

## 24d. Text interpolation (M44)

Decided on 11.12.2026; details in Chapter 2 (specification outline), "Cres Statements and Expressions" (R-8.29) and "Cres Standard Library" (R-13.115).

- [E] Text with inserted values comes as a literal `$"…{expression:specifier}…"`, not as a library function `format("{} …", a, b)`. That would need variadic methods, which Cres does not have, and would find a wrong count or specifier only at run time; the literal checks type and specifier at compile time and costs no more than concatenation by hand.
- [E] The prefix `$` is needed because many existing literals contain `{` (above all C text in the compiler); ordinary literals remain unchanged.
- [E] A `:` starts the format specifier only when single and outside brackets; `::` remains static access, and `a ? b : c` is put in parentheses (otherwise a syntax error with a hint).
- [E] The parser rewrites the literal right away into a concatenation with `toString()` and calls of `cres.fmt.Fmt`; no later stage (checker, `CGen`, `cresi`, `cresc`) needs a node of its own. The call that turns a placeholder into text carries a mark; at it the checker reports errors under R-8.29 and R-13.115 at the placeholder instead of as a missing method.
- [E] `x` writes a negative number as `-` and magnitude (`toString(16)`), not as two's complement like `Fmt::hex`: the text then does not depend on the width of the type, and `0` pads after the sign as with decimal numbers.
- [E] `+` is allowed and always shows the sign (not together with `x`); `-` without a width is an error instead of having no effect.
- [E] Rejected for M44: a width from an expression, centring, thousands separators, scientific notation, format specifiers for user classes (a mixin `Formattable`) and `toString` on enums, vectors and tuples.

## 24e. Tuples as places (M54)

Decided on 14.12.2026; details in "Cres Types" (R-4.35, R-4.49), "Cres Statements and Expressions" (R-8.4, R-8.19, R-8.23) and Chapter 5 (V-3, V-7, R-5.23).

- [E] A tuple element is a place like a field; its write permission follows that of the tuple. The lock from M49 that rejected every write through an element is gone. Changing an element thus needs no rebuilt tuple, and an object in a tuple is no longer frozen.
- [E] A `const` variable and a static constant are immutable with their elements: a path of only elements under them is not writable (R-8.18). The fields of an object in an element stay as writable as those of an object in the variable itself. Changed on 17.12.2026 (F-1, section 24f): `const` applies deeply, also to these fields.
- [E] A call stays no assignment target, also through an element (`m.at(k).0 = e;`; changed on 17.12.2026, F-9 in section 24f: a tuple element under a call is a target); `mut` arguments and `ref mut` bindings through an element of a call result stay allowed as since M40.
- [E] Made precise on 15.12.2026 (bug report on cedc0ce): writing through a call result needs the result `ref mut T` or `shared T`; under `ref T` nothing is writable, and a temporary value is neither a `mut` argument nor a target through an element (R-8.19, Chapter 5 "Write permission of a result"). Until then neither checker tested the root of a path that is a call or a literal, so `k.items().clear()` in a loop over the same vector read released objects natively. An object in a temporary value stays changeable (`new B().bump();`). Literally after R-8.19, `f(mut new B())` and a `shared` value result as a `mut` argument are now errors too.
- [E] Decided on 16.12.2026: `ref` and `ref mut` bind every place made of fields, elements and tuple elements below a result `ref T` or `ref mut T` that can itself be bound (`ref mut i64 b = mut m.at(1).id;`, `ref mut i64 c = mut k.items()[0];`; Chapter 5 “Write permission of a result”). As for the result, the loan applies to the receiver until the end of the block; the loan forbids every change to anything reachable via `own` edges and thereby also keeps the place below valid. Until then only the result and tuple elements in it could be bound, although the same was already allowed in two steps (`ref mut Box x = mut m.at(1); ref mut i64 b = mut x.id;`) and as a range (`Slice<i64> s = k.view().ns[0..1];`). Excluded remain places below a temporary value (V-7) and below a result of type `shared T`, which is a value and is bound to a variable first. Staying with the error and only improving the message was considered; but the limit had no reason in safety, and the runtimes implemented the new forms correctly without change.
- [E] Made precise on 15.12.2026: a local slice is always reading and is set only in its declaration (Chapter 5 "Local slices", R-8.19). Until then both checkers accepted writing through it and a later assignment; `s[0] = new B(2);` released an object that `ref B r = v[0];` still read, and `s = k[0..1]; k.clear(); s[0].id` crashed natively. A writable local form (`ref mut Slice<T> s = mut v[0..2];`) was considered and not introduced: the parameter `mut Slice<T>` serves that purpose.
- [E] Made precise on 15.12.2026: `Slice<T>` and `Slice<T>?` exist only as parameters and local variables (R-4.51), as decided in Section 7; not as an element, field, type argument or return type, inferred or not. A nullable local slice borrows like any other, and a range of a temporary value cannot be bound (Chapter 5 "Local slices"). Until then both checkers accepted these forms without borrowing the source; `(Slice<B>, i64) t = (v[0..1], 1); v.clear(); t.0[0].id` read a released object. Letting tuples, vectors and nullable variables with slices borrow was considered; without lifetimes on types that would have ended at the first method boundary.
- [E] Decided on 15.12.2026: a range over a field of a `shared` object (`k.bs[0..1]` with `shared K k`) locks the object at run time like the field itself, as a local slice until the end of the block, as an argument for the call and as the source of a loop or chain until it ends (Chapter 5 "Locks for ranges"). Until then none of the three runtimes locked it, and `Slice<B> r = k.bs[0..1]; j.clr(); r[0].id` with `shared K j = k;` read a released object. With two possible sources (`?:`, `??`) both are locked; locking only the chosen one was considered, but then the value of the condition would decide whether a program throws `BorrowError`, and the static check borrows both anyway. `k.bs.clear()` and the other built-in methods that change a vector now check the lock as well.
- [E] Decided on 16.12.2026: the forms that did not lock even without a range lock as well (Chapter 5 "Locks for paths through `shared` references"). These are a path through a `shared` field, element or result (`h.k.bs`, `ks[0].bs`, `make().bs`), a whole vector as a result `ref T` or from `?:` and `??`, as an argument of a constructor or function value and as the receiver of `partitionPoint` or `sortBy`, and an index whose evaluation changes the object (`k.rows[0][j.clr1()]`). Until then such programs read released objects or failed with a misleading `IndexError`. Locked is the object behind the last `shared` reference on the path, not every object before it: the others only hold the reference, and the object is kept alive for as long as the lock holds. The price is that programs which changed an object while borrowing from it, and were lucky, now throw `BorrowError`: `k.ns.push(k.nextId())`, `p.toks[p.advance()]` and `for (K x : ks)` with a change to the object of `x` inside the loop. Not covered are type parameters (the lock depends on the static type) and reading a value through a path without borrowing; both were weighed against their cost at run time.
- [E] Made precise on 16.12.2026: V-9 ("`shared` never becomes `own`") holds for every expression, not only for variables (Chapter 5 "Shared values and owning targets"). Until then both checkers checked only names; `K x = H::sh(k);`, `K? x = m.get(1);`, `K x = h.k;` and `K x = ks[0];` were accepted. Such a variable did not lock at run time, and `ref B[] q = x.bs; j.clr(); q[0].id` read a released object. `c ? a : b` and `a ?? b` are now shared as soon as one side is; before, the order of the branches decided. The result of `as` on a `shared` value is `shared C?`, as R-4.23 already said for a `shared` target.
- [E] Made precise on 16.12.2026: the downcast of a value that is not `shared` is always a borrow and must not go into an owner (R-4.23, V-4.6). The rule was already there, but both checkers accepted `Circle? c = s as Circle;` and `keep(s as Circle)`. The object then had two owners; once one of them gave it away, the other read a released object, and the native program crashed. `var c = s as Circle;` is an error as well and does not silently become a borrow, as with a call that returns `ref T` (R-5.24).
- [E] Decided on 16.12.2026: if the right-hand side of an assignment calls something, the place of the target is determined again afterwards with the same indices (R-8.4). Until then the native program remembered the address of the target before the right-hand side; `w.rows[0][0] = H::mw(mut w);` wrote into a released vector if `mw` emptied it, `cresc` ended with an internal error, and `cresi` reported `IndexError`. Considered and rejected: locking the object of the target during the right-hand side, because then common programs such as `k.ns[0] = k.nextId();` would throw `BorrowError`; and evaluating the target only after the right-hand side, because that would reverse the order of evaluation in R-8.4. A target that starts at a call result or at `?:` or `??` cannot be determined again and stays borrowed. The same rule holds for the container before `[` if the index calls something.
- [E] Decided on 16.12.2026: a `mut` argument with a primitive type or `string` locks the `shared` object in which its place lies for writing during the call, as `mut B[]`, `mut` tuples and `ref mut i64 x = mut k.ns[0];` already did (Chapter 5 “Locks for `mut` arguments with a primitive type”). Until then the call only checked that the object was free; `f(mut k.ns[0], j)` natively wrote the final value into released memory if `f` emptied the vector through `j`. The price: a call that only reads through `j` now throws `BorrowError` as well. Determining the place again before writing back would have given the parameter a different meaning from every other `mut` borrow.
- [E] Decomposition with `mut` only over arrays, vectors and slices; over chains, entries, classes with `Iterable` and in lambda parameters it stays an error. The mutable decomposition over `Map` and `SortedMap` (V-13.x of the plan) is deferred.
- [E] Questions from M53: (1) temporaries of a statement are released at its end, the last created first, also in conditions and after `base(…)` (V-7, R-8.29, R-12.11). (2) `return mut e;` in a method without the result `ref mut` is an error (R-5.23). (3) Two reports at the same place with the same first rule and the same text are one, with the further rules united in the order of their occurrence (both compilers, the language server).

## 24f. Questions on the specification from M55

Decided on 17.12.2026; the questions F-1 to F-13 stand with their cases in the statement catalog, section 4. Details in "Cres Types" (R-4.49), "Cres Statements and Expressions" (R-8.8, R-8.16, R-8.18, R-8.19, R-8.27) and Chapter 5 (V-3, "Write permission of a result", "Targets of assignments").

- [E] F-1: `const` applies deeply, also to the fields of an object in an element (`const (B, i64) t; t.0.v = 7;` is an error, R-8.18). On the way it turned out that both checkers also accepted `const B t; t.v = 7;` and `t.v.bump()` through a field, although R-8.18 always forbade it: they checked `const` only for a path of elements. Now every write through a path under a `const` variable is an error, except through a `shared` reference (V-2). Made precise on 22.12.2026: this means the variable itself (`const shared Box b`) or a copy of the reference; a `shared` reference in an element or field below it does not lift `const` (R-8.18, §24l).
- [E] F-2: A nullable object type `T?` is an object type in the sense of R-8.19: the object behind a `mut` parameter or a `ref mut` variable of type `T?` cannot be replaced, not even by `null`.
- [E] F-3: The operand of `++` and `--` is subject to the same restrictions as an assignment target (R-8.8).
- [E] F-4: `replace` and `take` take every place that may be a `mut` argument and whose value may be replaced, also a variable, an element and a result `ref mut T` of a primitive type; not the object behind a borrow (V-3).
- [E] F-5: Moving out of a `const` variable is allowed; the new owner decides whether the object is mutable. `const` protects the variable, not the object for its whole lifetime.
- [E] F-6: `ref` binds a result `ref T` or `ref mut T` for reading, `ref mut` only a result `ref mut T`; the loan on the receiver has the mode of the method (R-5.24).
- [E] F-7: R-8.8 "The operand is evaluated only once" holds in both language versions (added in M55).
- [E] F-8: A static constant and its elements are places for a reading binding (`ref i64 b = K::SC;`, R-8.16). Both checkers rejected this until then; all three runtimes ran it correctly without a change.
- [E] F-9: A tuple element under a call is a target like a field or a vector element under it (`m.at(k).0 = e;`, `+=`, `++`) when the result is `ref mut T`. The call itself stays none. The exception from 24e had no reason in safety: a field and a vector element under the same result were already targets.
- [E] F-10: Under a result `ref T` and through a `ref` variable, the object behind a `shared` field stays read-only too (`s.peek().leaf.bump();` is an error). To write, one first copies the reference (`shared Leaf x = s.peek().leaf;`), which is writable as a place of its own (V-2, V-8). Allowing the write directly was considered; it would have changed both checkers without enabling anything the copy does not already allow.
- [E] F-11: `ref` without `mut` may bind a path with `?.` (`ref Item? x = b?.item;`); the variable is then a borrow or `null`, as after `as` (R-4.23). `ref mut` through `?.` stays an error.
- [E] Made precise on 19.12.2026 (to F-11): a reading `ref` binding through `?.` or `as` borrows the place where the path starts until the end of the block, like every other `ref` binding (R-8.16, R-5.17/k). This followed from F-11 and R-4.23, but both checkers kept no loan when the path started at a result `ref T` (`ref Item? x = s.get()?.item;`) or had an `as` in the middle (`ref Item? x = (v as Box)?.item;`), and they accepted a path below a temporary value (`ref Item? x = make()?.item;`). A path through a value of type `shared T` stays allowed (`w.lock()?.items`): the runtime locks the object behind the last such reference and keeps it alive. The receiver or the variable could then be changed while `x` was alive, and `x` read a released object. Found through a surviving mutant of the checker (`element_of_call`, M55).
- [E] F-12: R-8.4 stays as it stands: the objects on the path of the target stay alive until the end of the statement. All three runtimes released an object that the right side replaced on the path at once; now they keep it until the end of the statement (follow-up B-1, implemented on the same day). It is visible in the order of the destructors.
- [E] F-13: Unreachable code is checked for names and types, not for the rules on ownership and borrows; it never runs (R-8.27). Both checkers already behaved this way.

## 24g. Questions on the specification from M56

- [E] F-14 (decided on 18.12.2026): if `y : own C` holds an object of a subclass of `C` when it is decomposed with `(S₁ x₁, …) = move y;` (R-5.25), it is released down to `C` as by `drop`: first the destructors of its class run upwards on the complete object (`C` and its base classes have none), then the fields after those of `C` are released in reverse; the fields of `C` pass to the variables (calculus E-Zerlegen, V-15). Until then the remaining fields were lost in the model, crescc and cresc, and a destructor of the subclass never ran (I-1 violated); found during the proof of Theorem 5.1 in Lean. Considered: allowing decomposition only when no class inherits from `C`, purely static, but it rejects safe programs and needs the whole program. A runtime check of the class was rejected because it would bring a runtime error without `shared` (Theorem 5.3).

- [E] F-15 (decided on 18.12.2026): Section 3.1 of the calculus tacitly assumed a well-formed class table. It now states explicitly: class names distinct, every base class known, no cyclic inheritance, the names in `felder(C)` distinct (no inherited field declared again), the method names of a class distinct, every class in a field or parameter type known; R-5.22 reports violations. Without these conditions `felder(C)` and the subclass relation are not well-defined, and the Lean proof of Theorem 5.1 needs them (field access by index in `felder(C)`, finiteness of the base class chain). The model already rejected these programs; the tests `n26` to `n29` are new.

## 24h. Questions on the specification from M59

- [E] F-16 (decided on 20.12.2026): a reading `ref` binding of a place that starts at a temporary value and has a value of type `shared T` on its path (a result of type `shared T`, a `shared` field or element) is allowed with and without `?.` or `as`: `ref i64 w = s.both().id;` like `ref Item? x = s.both()?.item;`. The runtime holds the last `shared` reference until the end of the block and locks the object behind it as below a `shared` variable (R-5.17/g); it already did so in both cases. `ref mut` still does not bind there (R-5.24/m, test `n131`). Chapter 5 (calculus), R-5.24/m and R-5.17/k amended; both checkers and the model `fr-model/places`; tests `l115`, `l116`.

## 24i. Questions on the specification from M61

- [E] F-17 (decided on 20.12.2026): the destructor of `BufferedWriter` and `TextWriter` writes the bytes in its buffer out to the inner stream. If that fails, they are lost without an exception, as with `fclose` and as when writing to a closed connection (V-13.61); an exception from the destructor would end the program (V-11). Whoever wants to see errors calls `flush()` first, which throws. The same holds during unwinding after an exception.
- [E] F-18 (decided on 20.12.2026): `writeBytes` from `ByteWriter` throws if not everything can be written: a `NetException` on the network (also to a closed or aborted connection and after `shutdownWrite`), an `IOException` to a process that has closed its standard input or ended. Generic code over `ByteWriter` thus sees every error. `write`, `writeText` and `writeLine` keep their behaviour and return `false` (V-13.61 applies only to them).
- [E] F-19 (decided on 20.12.2026): transferability under R-16.7 is the greatest fixpoint of the rules. A mixin type is transferable as long as no importing class is non-transferable for another reason (a field with `shared` or `weak` or of a non-transferable type, in it, a base class or a subclass); a field of the mixin's own type, also in a cycle through other classes and mixins, does not make it non-transferable. Both checkers compute this the same way; test in `ch16_threads`.

Decisions made while implementing M61 (21.12.2026); details in "Cres Standard Library", section 33.

- [E] V-13.86 (accepted on 21.12.2026): the common interface of the byte streams is a set of mixins (`ByteReader`, `ByteWriter`, `Seekable`), not a base class: the classes of the ends cannot be derived from (R-13.62, R-13.70), but they can import a mixin. The requirements are called `readInto` and `writeBytes` because `read` and `write` already have other signatures at the ends (R-7.21). Text does not belong in the mixins but in `TextReader` and `TextWriter` on top. There is no `close()`; the release closes. Helper classes of the implementation (`Streams`, `LineBuffer`, `StreamLines`, `FileLines`) are not exported (R-11.10).
- [E] V-13.87 (accepted on 21.12.2026): `FileReader` reads without a buffer in the runtime, deviating from the draft of M61: every `readInto` is one read from the system. Large pieces (`copyTo`, `readToEnd`) need no buffer, small ones get it with `BufferedReader` in Cres source; two buffers in a row would copy twice, and `position()` and `seek` stay free of special cases. `FileWriter` buffers 64 KiB in the runtime, because many small `writeBytes` would otherwise each be a write to the system.
- [E] V-13.88 (accepted on 21.12.2026): `File::openTextReader` stays built in, `TextReader::of` is Cres source. Measured on 21.12.2026 (Windows, 1 million lines, 100 MB): natively, `readLine` through `TextReader::of` is faster than the built-in path (191 against 358 ms), but in `cresi` it is 7.3 times as slow (100,000 lines: 2.06 s against 0.28 s). The compiler does not read its sources line by line, but other programs in `cresi` do. `TextReader` gets `readAll()` for both paths.
- [E] V-13.89 (accepted on 21.12.2026): the console streams are bytes. Under Windows, standard input, standard output and standard error are in binary mode in all three implementations; `print` and `Console::write` have always written LF, not CR LF.
- [E] V-13.90 (accepted on 21.12.2026, implements F-18): `writeBytes` of the connections and of `ProcessWriter` throws where `write` returns `false`. The `path` of the `NetException` is the target of the connection as in R-13.78, that of the `IOException` the program; `message` is not specified (V-13.12).
- [E] V-13.91 (accepted on 21.12.2026, implements F-17): the destructor of `BufferedWriter` catches every exception from writing out and discards it; it does not call `flush()` of the inner stream. After a failed `flush()` the buffer is empty, so that neither a second `flush()` nor the destructor writes a part twice.

## 24j. Questions on the specification from M62

- [E] F-20 (decided on 21.12.2026): time limits reach general streams through a settable read limit at the end, not through a mixin. `TcpStream` and `TcpReader` gain `setReadTimeout(Duration? timeout)`; with that it also applies over TLS (V-13.64). If a read without a time of its own (`readInto`, `read`, `readLine`, `readAll`) waits longer than the limit for the next byte, it throws a `TimeoutException` (a `NetException`); no byte is lost, the connection stays usable, the next read continues. `readWithin` and `readLineWithin` keep their own time and yield `null`. So buffers, text, inflating readers and HTTP stay general over `ByteReader` and still have a limit; a mixin with `readIntoWithin` would have demanded a second version of every wrapper. Processes and the console stay without a limit. Not chosen: no new limit (HTTP with a class of its own for the body); a mixin of its own.
- [E] F-21 (decided on 21.12.2026): `TextReader` and `TextWriter` read and write a fixed set of character sets, in Cres source in `cres.encoding`: UTF-8, UTF-16 LE and BE, Latin-1 (ISO 8859-1), Windows-1252 and ASCII. They are strict like the existing decoders (V-13.10): invalid bytes and characters that cannot be represented throw an `EncodingException`, nothing is replaced. The result is the same in all runtimes and on all systems. Not chosen: the code pages of the system (built-in functions in three runtimes, the result would depend on the machine); only UTF-16 and Latin-1.
- [E] V-13.92 (decided on 21.12.2026): compression and archives do not belong in the standard library. They come as an external library `creslib.compress` under `cres_libraries`, in pure Cres source like `Sha256` (V-13.10): CRC-32, Adler-32, deflate, zlib and gzip as streams over `ByteReader` and `ByteWriter`, plus ZIP and tar as the last, separable part of M62. The standard library stays lean (as with `cres.http` and `cres.regex`, V-13.84, V-13.85), all runtimes produce the same bytes, and the runtime stays without foreign code. The price is the speed in debug mode: measured on 21.12.2026, CRC-32 in Cres source runs natively at about 570 MB/s, in `cresi` at about 0.37 MB/s. Not chosen: a package `cres.compress` of the standard library that `cresi` calls through the host; built-in code in C and Rust. `creslib.http` does not depend on `creslib.compress`, so that the twin `compiler.http` stays the same.
- [E] V-13.93 (accepted on 21.12.2026, implements F-20): the read limit lives in the runtime at the reading end of the connection, not in a field of the Cres class. That way it applies per wait also in `readLine` and `readAll`, which wait several times inside the runtime, it travels with `takeReader()` without further ado, and all three runtimes throw the `TimeoutException` at the same place. `TimeoutException` is a `NetException`, so that code that catches network errors catches it as well and its `path` is the target. There is no limit for writing, for processes and for the console: there the system waits, and a write that was aborted would already have sent a part. Whether bytes of an incomplete TLS record restart the wait stays open, because the libraries beneath the runtimes differ in it; a program can see the difference only with a peer that spreads one record over more than the limit.
- [E] V-13.94 (accepted on 21.12.2026): the collecting helpers of the mixin `ByteReader` cannot continue after an exception. `readFully`, `readToEnd` and `skip` deliver their result only at the end; if `readInto` throws before that, it is lost (with `readFully` the bytes are in `buf`, but not their number). An exception that carries the partial result was rejected: it would turn every `IOException` into two kinds and three small helpers into an interface with state. The classes that have state can continue: `BufferedReader` and `TextReader`. The trial for M62 checked for every place of the exception that they lose no byte and deliver none twice (666 cases) and found no error; rule R-13.145 records what the source has done since M61.
- [E] V-13.95 (accepted on 21.12.2026, implements F-21): Windows-1252 follows the table of the vendor. The five unassigned bytes 0x81, 0x8D, 0x8F, 0x90 and 0x9D are an error, and the control characters U+0080 to U+009F cannot be represented. The standard of the browsers maps them onto each other instead; that would not be strict (V-13.10) and would turn every byte stream into valid text. The codecs of Python do it like Cres, and it is checked against them.
- [E] V-13.96 (accepted on 21.12.2026): `TextReader::detect` determines the character set on the first read, not on creation. Over a connection with a read limit, reading the first bytes can fail; then the reader stays as it was, and the next attempt recognises the BOM (R-13.145). Without a BOM `detect` reads UTF-8 and does not guess. `of` with a character set leaves a BOM in place: whoever names the character set gets every byte as text, and `Charsets::decode` and the `TextReader` deliver the same for the same bytes. The place in an `EncodingException` counts bytes from the start of the stream, the BOM included, so that it can be found in a file. A `TextWriter` writes no BOM, because for UTF-8 it is mostly unwanted; `Charsets::bom` provides it to whoever wants it.
- [E] V-13.97 (accepted on 21.12.2026): `TextReader` holds the way with a character set as a third field next to file and stream, and `cres.io` thereby names `cres.encoding`. A program that uses `File` therefore compiles `Charsets`, `Utf16`, `Base64` and `Hex` as well: 124 KB more C code (40 %), the finished program grows by 9 KB (1.3 %), and the cold build takes 0.8 % longer. Splitting `Encoding.cres` would save 0.5 KB of that and was not done. A class of its own next to `TextReader` was rejected: code that reads lines should not have to know in which character set. The branch for the character set is a member of its own in `readLine`; with three borrowed fields in one function the way without a character set read 13 to 17 % slower natively.
- [E] V-13.98 (decided on 21.12.2026, review of M62): `readAll` of a `TextReader` consumes nothing after invalid bytes. Until then everything was consumed afterwards, in each of the four readers (over a file, over a stream, with a character set, with `detect`), and valid text behind the error could no longer be reached; R-13.146, on the other hand, promised “the next line”. Now the reader stands as before the call, and `readLine` fetches the lines one by one; that fits R-13.142/d and R-13.145, where an exception loses nothing either. A second `readAll` throws again: `readAll` delivers everything or nothing. Rejected: consuming up to the end of the faulty line (the valid lines before it would be lost without the exception carrying them) and fixing the old behaviour in the rule.
- [E] V-13.99 (decided on 21.12.2026, review of M62): the end of a file is its end at the moment of reading. R-13.128 demanded 0 forever after the end; but `FileReader` read from the system on every call and delivered appended bytes, and so did `BufferedReader` and `File::openTextReader`, only `TextReader::of` remembered the end. Now all of them follow the file, including `File::openTextReader` on Linux, where the C library otherwise remembers the end. For this the wrappers ask their stream once more on every read after the end; for a connection or a process that changes nothing, they return 0 again. R-13.132 already let `size()` follow a growing file, and after `seek` a stream with a position had to deliver again anyway. Rejected: holding the end everywhere (a flag in `FileReader` that `seek` resets, and no way to follow a file that someone else writes).
- [E] V-13.100 (accepted on 21.12.2026, review of M62): `TextReader::detect` reads on for the BOM only as long as the bytes it has can still be the start of a BOM. Before, it demanded three bytes or the end of the stream: a first line of one character or an empty one waited over a connection for bytes that did not come, and ran into the read limit. The helpers of `TcpReader` that addressed a connection by its number (`readBytes`, `readBytesWithin`, `readSome`, `setLimit`, `limit`) now live in the non-exported class `TcpEnd`: they were public, and a program could read with a guessed number from an end that someone else owns.

## 24k. Review of 21.12.2026

- [E] V-4.14 (accepted on 21.12.2026): The length of a fixed array is calculated with the types and rules from Chapter 4, like the constant itself. Before, `i32[N]` with `static const i8 N = A + A;` had the length 200, while `N` was an overflow in debug mode and −56 in release mode; bit operators, intermediate values above 2³¹, inherited constants and constants of other classes were rejected. An overflow is now a compile error in both modes, because a length must not depend on the mode. Choices (`?:`) stay excluded. R-7.2 also applies to array lengths.
- [E] V-13.101 (accepted on 21.12.2026): `min` and `max` of the floating point types are NaN as soon as one value is NaN, and the receiver if the values are equal. Before, the result depended on the order (`NaN.min(1.0)` was NaN, `1.0.min(NaN)` was 1), and `max` returned the argument for equal values. The methods now agree with the chains (R-13.112). Rejected: the order of `compareTo` (NaN greater than all numbers) and skipping NaN like `fmin` in C.
- [E] R-8.4 (made precise on 21.12.2026): Whether a variable in the subexpressions of a tuple target is assigned, available and narrowed depends on the state after the right-hand side and after the targets before it (R-8.4/v). The runtimes already worked this way; both checkers checked all targets before the first assignment.
- [E] Chapter 4 calls program errors by their names (`CastError`, `OverflowError`, `DivisionError`, `IndexError`) instead of "throws an exception"; by R-9.3 this was always what was meant. On 22.12.2026 likewise in Chapters 5, 6 and 8.
- [E] R-7.7 (made precise on 22.12.2026): The fields must also be set at each `return` of the constructor, and the paths are the same as for local variables (R-7.7/a to R-7.7/d). Before, both checkers only searched the text of the body for assignments: a constructor with an early `return` or with a local variable of the same name was accepted and the native program crashed; tuple targets, `switch` and `finally` were wrongly rejected.
- [E] R-4.52 (22.12.2026): `shared` before primitive types, `string` and enums without data stays allowed and changes nothing. Forbidding it in the source was rejected because programs must write `shared i64[]` for the results of `Iter` (R-4.31, R-13.42).
- [E] `shared` and `weak` before tuples, function types and enums with data (decided on 22.12.2026): The form stays allowed and is implemented in all three runtimes (milestone M63). A ban was rejected: chapter 4, R-10.15 and R-4.29 promise the form, and general code with `shared T` would otherwise have to check every type argument. Before M63 the second use crashed natively. F-22 and F-23 are decided (the next two entries). Implemented with M63 as R-4.53: a shared value is, in every runtime, a counted object with one slot that is opened at the boundary where `shared X` is used as an `X`. A type with `shared` before it satisfies no constraint `Equatable`, `Hashable` or `Comparable` as a type argument; a shared tuple is therefore not a key of a `Map`, like `shared Key` (the Rust checker accepted the tuple and has been aligned).
- [E] F-22 (decided on 22.12.2026): Before a copyable type (R-5.26) `shared` changes nothing; R-4.52 thus also holds for tuples and `T?` of copyable parts. Only a tuple with a part that is not copyable, a function value and an enum with data get a counter and a lock. Both checkers and all runtimes already work this way (13 probes: assignment in both directions, parameters, decomposition, `(i64, i64)[]` as `Slice<shared (i64, i64)>`), and tuples behave according to their parts without `shared` too (`(i64, i64)` is copied, `(Box, i64)` is moved). Rejected: an identity for every tuple under `shared`; it would have changed running programs. Since M63 the rule stands in chapter 4 (R-4.52).
- [E] F-23 (decided on 22.12.2026): `weak` before a copyable type is an error where the type is written out (`weak i64`, `weak (i64, i64)`); through `weak T` in general code the reference holds a copy, and `lock()` always yields it. Before, `lock()` yielded `null` there in all runtimes. Rejected: a copy everywhere, because the typo `weak i64` then goes unnoticed, and an error everywhere, because general code with `weak T` would then have to check every type argument. No test, no library and no benchmark program writes the form. Since M63 the rule stands in chapter 4 (R-4.41).
- [E] F-24 (decided on 22.12.2026): A `case` branch that binds a borrow on the data of the variant lends the subject of the `switch` read-only until its end, like `ref` (R-8.24, R-5.17). Before, both checkers accepted `switch (s) { case Named(b): s = Shape::Dot; print(b.n); }`, and afterwards `b` pointed to a freed object in all three runtimes; likewise with a field, an element, a field of `this`, with a move and through a second holder of a shared object. For an owned subject changing it is now a compile-time error; if it lies in a shared object, the runtime locks the object for reading for the branch (`BorrowError` through another holder). Branches without bindings, or with copies of primitive values only, stay free. Rejected: the loan in every branch (it forbids `case Idle: state = State::Running;` and `mut` calls on `this` in a `switch` over a field; two places in the compiler would have been affected) and a loan only until the last use of a binding (it would be the first one that depends on the flow; `ref` and `for` lend until the end of the block). No existing test and no place in the compiler, in the standard library or in the five libraries was affected.

## 24l. Review of 22.12.2026

Decided on 22.12.2026 after the review of M63 and F-24 (state 56eec3d).

- [E] R-8.18: `const` on a variable that holds a shared object or a shared value fixes only the reference; the object stays mutable through it (`const shared Box b; b.v = 7;`). Both checkers already did it this way, and V-8 and F-1 say so; R-8.18 did not name the exception. Rejected: an error there too. A copy of the reference (`shared Box c = b; c.v = 7;`) would bypass it, and an ordinary parameter `shared Box b` is just as writable. The exception applies only to the variable itself: a `shared` reference in an element or field below it (`const (shared Box, i64) t; t.0.v = 7;`) stays read-only, as below a read-only parameter and below `ref` (F-10); the tests `n332` to `n342` and `n362` in Chapter 8 pin it down.
- [E] R-4.52 holds for places too: before a copyable type `shared` changes neither the write permission nor the loans. Before, every place below a type `shared X` counted as writable and as one single place: `const shared (i64, i64) t; t.1 = 5;` was accepted, `ref i64 r = t.0; t.1 = 5;` was rejected, and with `for (shared (i64, i64) t : v) t.1 = 5;` and a `case` binding the native code wrote to the original, the interpreters to a copy.
- [E] R-4.52 in generic code: if a type argument decides whether a shared value arises (`shared (T, i64)`), only what is allowed in both cases is allowed. Rejected: checking per instantiation, because an error would then only show up at the user of the class. `mut` methods on `shared T` stay allowed. No test and no project (compiler, standard library, five libraries) was affected.
- [E] R-8.24: A binding of type `string` is a copy like one of a primitive value; every other one is a borrow, also of a copyable type. Before, the native code held the text only as a view and read freed memory after the subject was replaced.
- [E] R-8.24: For a constant as a label its declared type counts, not its value: `const i64 k = 7;` is no label in a `switch` over `i32`. Rejected: the range of the value, because then `case k:` would be allowed and `i32 n = k;` an error (R-4.6).
- [E] R-4.41: Whether `weak` in generic code holds a copy is decided by the type after inserting all type arguments, not by the single type argument (`weak (T, Box)` with `T = i64` is a reference). The runtimes already did it this way.

## 24m. In-depth check of 23.12.2026

Decided on 23.12.2026 while fixing the findings of the in-depth check of state 23bc288.

- [E] R-16.7: `Map<K, V>` and `Set<T>` are transferable if their type arguments are. Both checkers looked only at fields and therefore accepted every map, also with `shared`, `weak` and function values; a second thread could thus change a counter at the same time and free an object that the first one was still reading.
- [E] R-13.31, R-13.19: `moveFile` and `SaveFile.commit()` replace the target in one step. Before, they deleted it and then renamed; if that failed, the old content was lost.
- [E] R-13.31: `moveFile` only renames. If source and target are on different drives or file systems, this is an `IOException` everywhere. Before, `cresi` and the native code silently copied on Windows; the target was incomplete for a while, and on a full disk its old content would have been lost. Rejected: copying everywhere and then deleting the source, because that is not a single step and both files can remain after an interruption.
- [E] R-13.31: `copyFile` onto the same file is an `IOException`. Rejected: leaving the file unchanged and returning its size, because a program would then not notice that it has no copy.
- [E] T-1.10: `crescc fmt` formats only files with the extension `.cres`. The formatter does not need a syntactically correct file and therefore does not recognise a foreign one; `crescc fmt *` made `cres.yaml` unusable.
- [E] T-8.4, T-8.5: The build cache counts and deletes only files whose names it gives itself. Before, `crescc cache clean` deleted the whole directory from `CRES_BUILD_CACHE`, and above the size limit even a build could delete other files in it.
- [E] R-10.7: What an ordinary lambda captures is borrowed until the end of the call, also for the arguments after it and for every type. Before, the loan held only towards the arguments before it; `f(() => { x = new B(9); … }, x)` then read a freed object. Rejected: exempting copyable types, because the order of the arguments would then decide which value a call sees, and two lambdas over the same `string` variable accessed freed text natively.
- [E] R-10.17, R-5.10: A function value is borrowed like a receiver during its call; in a `shared` object the object is locked for as long. If a running lambda replaces itself, this is a `BorrowError`. Rejected: keeping the running value alive with a reference of its own until it ends, because a method call does not do so either, and the lambda would then go on with values that no longer belong to the program.
- [E] R-4.24, R-13.7, R-7.11: Comparisons of objects and `copy` are calls; their operands are borrowed and locked like the receiver and the argument of the method they call. This follows from “`a == b` means `a.equals(b)`”; before, only the written-out form locked.
- [E] R-5.9, R-5.17: An argument and the source of a loop lock their `shared` object only when their value is known, as already held for constructors and function values and as the model says (E-call, Chapter 5, 5.4). Before, a method call locked the objects of all arguments before it evaluated the first one, and a loop that of its source. So that an argument could still read its own place, every check was switched off inside it, for other objects too: `f(h.vs[zero(replace(mut k.p, p))])` replaced an object from which something was borrowed at that moment. With the new order `f(k.next(), k.p)` and `f(mut k.bs[0..k.count()])`, which ended with `BorrowError`, run as well. Rejected: to keep locking early and to remember per argument which lock it holds itself. That is more code in every runtime, rejects programs without reason and locks the wrong object if the index changes the variable at the start of the path.
- [E] R-5.23, V-13.6: A borrow method returns every borrow that starts from `this`: also a loop element, a `ref` variable, the result of another borrow call, a choice with two such sides, and `null` with a result `ref T?`. Of this only a path from `this` on was implemented: a class could not pass on an entry of its `Map` at all, and “not found” needed a field that is always `null`. At the same time both checkers now reject what R-5.23 with V-2 already forbade, a borrow behind a `shared` reference (`return box.item;`); before, only `return this.box;` was noticed, and the caller could read a freed object. Rejected: allowing borrows on parameters, because the call point would then have to know which argument the result borrows (V-4).

## 24n. Questions on the specification from M65

Decided on 24.12.2026 while planning M65. The five rules hold with the implementation; until then the chapters hold in their current wording. The questions stand in the statement catalog, section 4; examples, measurement and drafts of the rule texts stand in the implementation plan at M65.

- [E] F-28 (decided on 24.12.2026): A choice (`b ? x : y`, `x ?? y`) holds and locks at run time only the source the value comes from. At compile time both sides stay borrowed. This changes the decision of 15.12.2026 on ranges (§24e). It locked both, so that it would not depend on the value of the condition whether a program throws `BorrowError`; since 16.12.2026 it depends on it anyway for `(c ? h : k).p` and for paths through a `shared` field. Rejected: locking both everywhere, because a program then fails because of an object that it does not use at all in this pass.
- [E] F-29 (decided on 24.12.2026): The target of an assignment is determined once, after the value, and likewise for `op=`, `replace` and `take`. Calls and indices of the target still run before the right-hand side. R-8.4 thus agrees with the calculus and with the tuple target, and without a call or an index in the target `ziel = e;` means the same as `T t = e; ziel = t;`. This takes back two decisions: the check before the right-hand side of 16.12.2026 (§24e) and F-12 (§24f); an object that the right-hand side replaces on the path is released as soon as its last reference disappears. The price: an invalid target is noticed only after the right-hand side has run, and if both fail, the right-hand side is reported. Rejected: protecting the target until the value is known. `k.ns[0] = k.nextId();` would then be an error, 34 assignments in the compiler would be invalid, and the check would be stricter than the calculus. This is not the version rejected on 16.12.2026, which evaluated the whole target only after the right-hand side: only determining and checking moves behind it.
- [E] F-30 (decided on 24.12.2026): The container before `[` is determined once, after the index and after the bounds of a range, the same for own and shared objects. While they run it is neither borrowed nor locked; only a start that is already fixed (a call result or a choice) stays protected. `p.toks[p.advance()]` thus also runs with `shared P p`, and `f(x.ns[0..x.fresh()])` is no longer an error. This changes the decision of 16.12.2026 to lock the object during the index (§24e), and carries on the one of 23.12.2026, by which an argument locks its object only once its value is known (§24m). A `string` is a value: it is read before the index, and after that nothing is locked. Rejected: only after the index, because ranges would then stay an exception; and protecting the container during the index for own objects as well, because valid programs would then become compile errors.
- [E] F-31 (decided on 24.12.2026): A chain begins with its source. After it the arguments of the stages and of the terminal operation run in the order of the text; the source of `concat` and `zip` stands at the position of its stage. So far the arguments run first; this stems from the rewriting in M39 and contradicts the order from left to right (R-8.2). The price: an argument that changes a source to its left (`v.seq().take(H::grow(mut v))`) becomes an error (R-5.17). Rejected: keeping the order so far; outside the tests and benchmark programs there is no chain yet that would change.
- [E] F-32 (decided on 24.12.2026): All arguments of a chain run before the first element, also those behind a collecting stage (`sorted`, `chunked`). One sentence then suffices for all chains, and nobody has to know which stage collects. This changes R-13.118 from M46. The price: in `v.seq().filter((i64 x) => { n++; return x > 1; }).sorted().take(n)` `take` no longer reads the number of elements read but the value before the chain, and no error points it out. Rejected: evaluating the arguments per section as before.

## 25. Determinations from Chapters 1, 11, 12 and 14

Decide on 21/11/2026; details in “Cres Introduction”, “Cres Packages and Projects”, “Cres Execution Model” and “Cres Conformance Tests”.

- [E] `using` binds individual types (`using a.b.C;`) or under other names (`using X = a.b.C;`); no wildcards.
- [E] A file can contain any number of types, its name is free; only the directory must fit the package. Files directly in the source folder belong to the root packet without `package` line.
- [E] Packages of a project may use each other; the dependency graph between projects is cycle-free.
- [E] Name resolution: local names → Members → Type parameters → own package → `using` → `cres.core` Two of the same names `using` They are a mistake when used.
- [E] Stack overflow and memory deficiency are program errors (exit code 2).
- [E] floating point bitaccurate according to IEEE 754 in both modes, without FMA summary and advanced accuracy.
- [E] Version 1 is simple-threaded; the thread rules remain normative, a thread library comes later.
- [E] The test suite has runtime tests with expected output and expected exit code per mode in addition to accepted and rejected programs.
- [E] The test run checks which rules are not mentioned in any test head and reports the gaps.
- [E] An implementation is compliant if it passes all tests of the suite.
- [E] V-12.1: `args` contains the arguments without the program name (adopted on 21.11.2026).
- [E] V-12.2: At least 10,000 nested method calls are guaranteed (adopted on 21.11.2026).
- [E] floating pointiterals may have an exponent, but only after digits with point: `1.0e10`, `2.5E-3`; `1e10` a syntax error remains so that each floating pointiteral is recognizable at its point (decided on 21.11.2026).

## 26. Rule coverage of conformance tests

On 21.11.2026 when closing the gaps in rule coverage; details in "Cres Conformance Tests".

- [E] Tests that require multiple files or projects are directories with `cres.yaml` (project tests); in YAML `# FEHLER` marks the error line.
- [E] A rejected test may fail due to a syntax error or directive if the first error is in the marked line.
- [E] Rules that cannot be tested with a test program are listed in Chapter 14 with justification and do not count as a gap.
- [E] After a directive, there may be a line commentary (`#if debug // …`).
- [E] V-4.12 (assumed on 21.11.2026): Enum values are produced without `new`: `Color::Red`, `Shape::Circle(2.0)`.
- [E] V-9.1 (adopted on 21.11.2026): Each type of program error has a fixed name for the message (`IndexError`, `OverflowError`, `DivisionError`, `CastError`, `AssertError`, `BorrowError`, `DestructorError`, `FailError`, `StackOverflowError`, `OutOfMemoryError`). Runtime tests test these names; so far, only three of them were mentioned as examples.
- [E] V-14.1 (assumed on 21.11.2026): Runtime tests can set command line arguments and standard input (`// Argumente: …`, `// Eingabe: "…"`).

## 27. First implementation

Decided on 21.11.2026; details in "Cres Implementation Plan".

- [E] The first implementation (frontend, debug interpreter as reference, later JIT and release mode) is written in Rust. It remains the bootstrap compiler until Cres translates itself.
- [E] Construction and milestones according to “Cres Implementation Plan” (adopted on 21.11.2026 with the start of M1): Cargo-Workspace `cresc/`, Parser by hand (recursive descent and precedence parser), joint interim representation, interpreter with test mode for the invariants from chapter 5, milestones M1 to M6.
- [E] The negative grammar tests and readings are files in `cres-grammar/tests/neg` and `tests/parse_probes`; the ANTLR test run and the Rust parser read the same files.
- [E] Milestone M1 is completed: The Rust parser recognizes the same language as `Cres.g4` tested with all grammar and conformance tests and a differential test on mutated programs.
- [E] Milestone M2 is completed: Projects, name resolution and type testing; pass all conformance tests except those for M3.
- [E] V-4.13 (adopted on 21.11.2026): Clarification on R-4.12 that for two integers only integer types can be of common type (otherwise would have been `i32`, `ui32` none).
- [E] V-8.3 (adopted on 21.11.2026): A class method meeting a `nodiscard` requirement need not be repeated `nodiscard`; its result remains `nodiscard`.
- [E] Milestone M3, first part: flow analysis for narrowing, safe initialization, moves and borrows, and warnings; pass all 242 conformance tests.
- [E] V-12 (Chapter 5, adopted on 21.11.2026): A branch that does not end normally contributes nothing to the condition after `if`, `switch`, loop or `try`, as in the case of narrowing (R-6.8).
- [E] V-6.1 (Chapter 6, adopted on 21.11.2026): For R-6.3, R-6.16 and R-6.18 variables count the declared type; a narrowing does not make `v?.m()`, `v ?? w` and `v == null` an error.
- [E] V-14.2 (Chapter 14, adopted on 21.11.2026): A message may state reasons besides the violated rule; a rejected test is satisfied if one of them is the expected one.
- [E] Milestone M3 is completed: Flow analysis in `cresc`, pass all conformance tests, and `cresc` assessed translated FCres programs as the model (5000 random programs without deviation).
- [E] V-13 (Chapter 5, adopted on 21.11.2026): A `own` value at a `weak` target is an error (R-4.41); `weak` arises only from `shared` or `weak`.
- [E] Milestone M4 has begun: debug interpreters `cres-interp`, `cresc run`; all runtime tests except two that require built-in parts of the library (M5) pass in both modes.
- [E] V-14 (Chapter 5, adopted on 22.11.2026): Reading of V-7 in case of inheritance – first all destructors (class to base), then all fields in reverse order; also when cleaning up for a throwing constructor.
- [E] Implementation plan (accepted on 22.11.2026): The interim representation comes only with JIT or release mode; until then, the interpreter executes the tested AST.
- [E] Milestone M4 is completed: Debug interpreter with test mode for the invariants from Chapter 5; all runtime tests with `print` and `cres.core` pass in both modes; execution the same as in the FCres model except for one explained case.
- [E] Milestone M5, first part: built-in parts of the standard library in the interpreter; all 245 conformance tests pass in both modes.
- [E] V-15 (Chapter 5, adopted on 22.11.2026): `own`-Object of a class without a destructor can be `(K k, V v) = e;` cut down into its fields (separated)R-5.25); Moves from individual fields remain prohibited (V-3).
- [E] Milestone M5 is completed: built-in standard library, type arguments at runtime, hash index; all 255 conformance tests pass in both modes.
- [E] V-14.3 (Chapter 14, adopted on 22.11.2026): Runtime tests run in a fresh, empty working directory that they may describe.
- [E] Milestone M6 has begun: The compiler in Cres is created in `cres-compiler/`, step by step and compared against `cresc`; the first part is the Lexer.
- [E] M6: The parser in Cres builds a uniform syntax tree (type, text, position, children) instead of one class per node type; it is compared via a common text form.
- [E] M6: The loading of projects is transferred to Cres and equivalent to `cresc`; incorrect forms in `cres.yaml` (no list, no text) are errors after R-11.13.
- [E] V-13.8 (Chapter 13, adopted on 22.11.2026): `File::exists(path)` and `Path::absolute(p)` in `cres.io`.
- [E] M6: The declaration phase is transferred to Cres; types are there immutable, divided values (`shared Ty`).
- [E] M6: The test of the hulls is carried over to Cres; the inspector owns the program and borrows the syntax trees.
- [E] Keyword `mut` (adopted on 22.11.2026): variability is marked `mut` as in Rust instead of `&`, which was at the same time bitwise and constraints. `mut` It precedes the type (`mut Foo f`, `Func<mut Foo, void>`, `ref mut Foo g`, `ref mut V at(K k)`), before the expression (`rename(mut foo)`, `= mut x`, `return mut …;`, `for (mut Foo f : mut list)`) and after the parameter list of modifying methods (`void clear() mut`). `mut` is a reserved word. `&` means only bitwise And and connects constraints (`T : A & B`).
- [E] Milestone M7 (adopted on 24.11.2026): The speed of the translated code is created by removing the C code generator from M6; it becomes the release mode after R-12.1, instead of its own intermediate representation or LLVM. Each step keeps the fixed point of self-translation and all comparisons with `cresc`.
- [E] Milestone M19 (decided on 29.11.2026): The compiler `crescc` itself becomes faster, because its margin over `cresc` in `diagnose` has shrunk from 0.85 (M7) to 0.98. The approach is the generated code for object references, fields, enums, temporaries and memory, plus targeted changes to the compiler source guided by the profile; the target is at most 0.8 times the time of `cresc`. `cresc` stays unchanged. Parallel parsing with threads is deferred. Implemented on 29.11.2026: after enums, index and field accesses and borrowed reference parameters the ratio was 0.90; as planned for this case, parallel parsing was added (a pool of at most eight threads, results in file order, so diagnostics and fixpoint stay unchanged). Result 0.73; `crescc c --release` for the compiler 22 % faster. `-DCRES_NATCHECK` detects accesses after release through overwritten blocks reused only after a delay and a check that the object is alive, instead of a generation number that would have enlarged every object.
- [E] Milestone M20 (decided on 29.11.2026): developer tools in `crescc`: formatter `crescc fmt` with a fixed style (new document "Cres Tools"), language server `crescc lsp` following the Language Server Protocol (diagnostics, definition, hover, document symbols, formatting), `crescc build -g` with `#line` for debuggers, and a VS Code extension in the repository. The formatter works on tokens instead of the syntax tree, so that comments and inactive `#if` branches are preserved. `cresc` only gets `Console::read`, which the protocol needs. Deferred: error recovery in the parser, incremental checking, completion, rename, a debug adapter.
- [E] M20 implemented (29.11.2026): the formatting style ("Cres Tools", T-1.1 to T-1.10) changes only whitespace and keeps line breaks as they are; there is no line width and no automatic wrapping. Spaces around operators whose role depends on the context (`<`, `>`, `?`, `:`, `+`, `-`, `*`, `&`, `!`) stay as written, because the formatter works on tokens without a syntax tree. The language server checks the whole project again after each change; with `-g`, `#line` precedes every C line of a statement.
- [E] `cresc` as safety net (decided on 30.11.2026): On 30.11.2026 the Rust implementation `cresc` was removed and restored on the same day. The primary implementation is `crescc`, written in Cres; its interpreter is the reference of R-12.3. `cresc` is the independent second implementation that cross-checks it and, unlike after M21, is no longer frozen: every new language and library feature is implemented in both. The standard library stays in `cresc/std` and is shared by both. Details in M23 of the implementation plan.

## 28. Name of the language

Decided on 28.11.2026; procedure in [Renaming R++ to Cres](Cres%20Renaming.md).

- [E] The language will be called **Cres** (pronounced "kress"), for *Corrosion-Resistant Steel*: a nod to Rust, whose ownership and borrowing the language adopts without lifetime annotations. The C points to the C-family syntax. Reasons: "R++" is taken several times over, suggests an extension of the statistics language R and is hard to search for; the extension `.rpp` belongs to REAPER project files.
- [E] Spelling: "Cres" for the language, lowercase for tools, files and packages.
- [E] New names: extension `.cres`, manifest `cres.yaml`, lock file `cres.lock`, standard library `cres.*`, tools `cresc` (Rust reference) and `crescc` (self-hosting compiler), directories `cresc/`, `cres-compiler/` and `cres-grammar/`, grammar `Cres.g4`, environment variables and macros `CRES_*`, C runtime `cres_rt.c` with symbols `cres_*`. FR++ becomes FCres, the repository `cres_lang`.
- [E] The identifiers `R-…` and `V-…` stay; "R" stands for rule.
- [E] The old names are removed without a transition period. The README and the design decisions mention "formerly Cres".
- [E] Carried out as milestone M16 before further features, in three stages, after each of which the bootstrap from the checked-in seed keeps working.
- [E] Deviating from this, carried out in a single pass (28.11.2026): `cresc` runs the renamed compiler and so generates the new seed, as the `bootstrap.yml` workflow does. The transition stage with both names and the cleanup after it are dropped; every commit has a matching seed.
