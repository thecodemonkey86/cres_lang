# Cres Threads (Chapter 16)

[Deutsch](Cres%20Threads.de.md)

This document is Chapter 16 of the language specification; the "Cres Specification Outline" lists all chapters. It defines how a Cres program runs code in several threads: starting and joining threads, scopes whose threads borrow data of the enclosing block, which values may cross to another thread, channels for exchanging data, locks and atomics for shared state, exceptions and program errors in threads, thread pools and bounded scopes, timeouts and selection over several channels, and what remains observable when several threads run.

All decisions are final (see "Cres Design Decisions", Section 12, and the milestones M11, M12, M14 and M25 in the Implementation Plan). V-16.1 to V-16.11 were accepted on 27.11.2026, V-16.9 in an amended form (all threads unwind), V-16.12 to V-16.15 for thread pools (Section 6) and V-16.16 to V-16.22 for timeouts and selection (Section 7) on 28.11.2026, V-16.23 to V-16.29 for shared state (Section 8) on 2.12.2026; the rules that depend on them name them. Every normative rule has a number `R-16.n`. The conformance tests are in `conformance/ch16_threads/`.

## 0. Additions made while writing the chapter (accepted on 27.11.2026, 28.11.2026 and 2.12.2026)

| No. | Decision |
|---|---|
| V-16.1 | `void` is no type argument (R-4.42), so there are two handle types: `Thread::spawn` with an `own Func<void>` returns an `own Thread` whose `join()` returns nothing; with an `own Func<T>` it returns an `own Task<T>` whose `join()` returns `own T`. This replaces the `own Thread<T>` named in the decision. |
| V-16.2 | An `own` lambda cannot change its captures (R-10.11). For mutable working data, `Thread::spawnWith(own D input, own Func<own D, …> body)` hands `input` to the body as a parameter it owns. |
| V-16.3 | `Channel<T>::open(capacity)` returns a tuple `(own Sender<T>, own Receiver<T>)`. There is one receiver; a sender can be duplicated with `clone()`. `send`, `receive` and `clone` are not `mut` methods: the ends are synchronized internally, so a borrowed end can be used too. |
| V-16.4 | The element type of a channel is not nullable. `receive()` returns `T?`: `null` means the channel is empty and every sender has been released. `send` returns `false` if the receiver has been released; the value is then released. |
| V-16.5 | Whether a type may cross to another thread is expressed by the built-in constraint `Transferable` in `cres.sync`. Every type that satisfies R-16.7 has it automatically; a class cannot import it. Generic code that starts threads with values of a type parameter writes `T : Transferable`. |
| V-16.6 | An exception crosses to the joining thread (R-16.5). Therefore every class derived from `Exception` must be transferable; a field of a non-transferable type in its tree is an error, in programs with and without threads. |
| V-16.7 | New kind of program error `ThreadError` (R-9.2): a second `join`, a thread that waits for itself, a handle that is released although its thread ended with an exception that nobody retrieved, a deadlock (R-16.19), a channel capacity below 1, a thread that cannot be started. Further cases came with Sections 6 to 8; the table in R-9.2 lists all of them (added on 24.12.2026). |
| V-16.8 | With several threads, a program has a set of permitted behaviors instead of exactly one (amendment to R-12.6): every interleaving that respects the order of R-16.18 is permitted. A single output call is never interleaved with another. |
| V-16.9 | A program error in any thread ends the whole program with exit code 2, and every thread unwinds first: the failing thread as in R-9.14, the other threads after they have been cancelled at their next cancellation point (R-16.6). Only a thread that is stuck in reading input or in a C call stops without unwinding. |
| V-16.10 | `Thread::sleep(i64 millis)` lets the current thread wait. Sleeping does not count as waiting in the sense of R-16.19. |
| V-16.11 | `Scope.spawn` returns no handle, so a scope can start threads without `discard` (R-8.13). At the end of the scope, the exception of the first thread in start order that ended with one is thrown again; the others are released. |
| V-16.12 | A pool is a handle `ThreadPool` that its owner creates; there is no global pool. `start`, `submit` and `wait` are not `mut` methods: the pool is synchronized internally like the ends of a channel (V-16.3), so a borrowed pool can accept tasks. `ThreadPool` is transferable. |
| V-16.13 | `submit` returns an ordinary `own Task<T>` (R-16.3 to R-16.5); a task may outlive its pool. The pool keeps the exceptions of tasks accepted with `start`: `wait()` throws the first again, like the end of a scope (V-16.11). Accepted tasks are never discarded. |
| V-16.14 | A task that has not started because its pool or bounded scope is full counts as a thread that cannot continue (R-16.19); a pool does not grow by itself. |
| V-16.15 | `Thread::cores()` returns the number of processor cores. The value depends on the machine; programs whose output depends on it have several permitted behaviors (V-16.8). |
| V-16.16 | A timeout is a borrowed `cres.time.Duration` (R-13.47), measured on the monotonic clock (R-13.48). A duration of zero or a negative duration only checks, without waiting. After expiry a call does not return before the timeout, but may return later; how precisely the system keeps it is unspecified. Whether a timeout expires is part of the permitted behaviors (V-16.8). |
| V-16.17 | No separate result type (`Result` is not ported, Standard Library Section 9): `tryReceive()` and `receiveWithin(d)` return `T?` like `receive()`. Whether `null` means "closed" or "nothing there yet" is then told by `isClosed()`. This is unambiguous as long as no other thread reads from the same receiver (R-16.12; made precise on 24.12.2026); a closed channel never gets a value again. |
| V-16.18 | `waitWithin(d)` on `Thread` and `Task` does not consume the handle and throws no exception of the thread; that comes with `join()`, which then returns immediately. `ThreadPool.waitWithin(d)` acts like `wait()` when it returns `true`, so it rethrows the exception of a task accepted with `start`; on `false` the pool keeps the exceptions. |
| V-16.19 | Waiting with a timeout does not count as waiting for R-16.19, like `Thread::sleep` (V-16.10): it ends by itself. The same holds for waiting for a process and for reading and writing its ends, because another process ends them. |
| V-16.20 | Borrows never live in fields (Ownership Core Calculus, principle 2). `Select.add(r)` therefore borrows the receiver only for the call and remembers its channel, not the receiver; `Select` holds no borrow. This is the reading of `add` in the decision on M14. |
| V-16.21 | A channel is ready when `tryReceive()` would return a value now or `isClosed()` would be `true`. Readiness stays until someone receives; `wait()` followed by `tryReceive()` is therefore free of races as long as no other thread reads from the same receiver (R-16.12; made precise on 24.12.2026). Which of several ready channels is reported is unspecified; an implementation should not pass one over forever. |
| V-16.22 | A channel whose receiver has been released is never ready for `Select`. If the receiver is moved to another thread after `add`, `Select` stays safe, but the reported readiness is then only a hint. |
| V-16.23 | Shared state lives in a lock that owns it (milestone M25; this lifts the exclusion of mutexes and atomics from Design Decisions 12). Code on the state runs only in the thread holding the lock. The lock is never handed out as an object; access is a call with a lambda that borrows the state for the duration of the call. Because borrows are never stored in fields and a lambda returns no borrow, this needs no new form of borrow and no new syntax. |
| V-16.24 | Locks and atomics are handles like `Sender` (V-16.3): they are synchronized internally, have no `mut` methods and are duplicated with `clone()`. The last handle releases the state. |
| V-16.25 | `Mutex.lockWhen(ready, body)` replaces condition variables: it waits until `ready` returns `true` on the state and checks again after every body of another thread. There is no forgotten signal. |
| V-16.26 | An exception in a body releases the lock and leaves the state as it is; the lock is not "poisoned". Code that keeps invariants across several steps restores them with `try`/`finally` in the body. |
| V-16.27 | Locks are not reentrant. A thread that requests a lock it already holds would wait for itself; this is a `ThreadError` (V-16.7) instead of a silent deadlock. |
| V-16.28 | Atomics exist for `i64` and `bool`, with sequentially consistent ordering. Weaker orderings and other types are deferred. |
| V-16.29 | Because `void` is no type argument (V-16.1), `lock`, `lockWhen`, `read` and `write` each have a form for bodies without a result; `lockWhenWithin` returns `bool` in that form. |

## 1. Threads

**R-16.1 (cres.sync).** The package `cres.sync` of the standard library provides threads and channels:

```
export class Thread {
public:
    static own Thread spawn(own Func<void> body);
    static own Task<T> spawn<T : Transferable>(own Func<T> body);
    static own Thread spawnWith<D : Transferable>(own D input, own Func<own D, void> body);
    static own Task<T> spawnWith<D : Transferable, T : Transferable>(own D input, own Func<own D, T> body);
    static void scope(Func<mut Scope, void> body);
    static void sleep(i64 millis);
    void join() mut;
}

export class Task<T : Transferable> {
public:
    own T join() mut;
}

export class Scope {
public:
    void spawn(Func<void> body) mut;
}

export class Channel<T : Transferable> {
public:
    static (own Sender<T>, own Receiver<T>) open(i64 capacity);
}

export class Sender<T : Transferable> {
public:
    bool send(own T value);
    own Sender<T> clone();
}

export class Receiver<T : Transferable> {
public:
    T? receive();
}
```

None of these classes can be constructed with `new` or derived from. `Thread`, `Task`, `Sender` and `Receiver` exist only as `own` values; `copy` is an error for all of them.

**R-16.2 (Start).** `Thread::spawn` and `Thread::spawnWith` start a new thread that runs `body` concurrently with the calling thread and with all other threads; `spawnWith` passes `input` to `body` as its parameter (V-16.2). The call returns as soon as the thread has been started. The lambda and `input` belong to the new thread from then on. If the thread cannot be started, this is a program error `ThreadError`.

**R-16.3 (Join).** `join()` waits until the thread has ended. `Task<T>.join()` returns the result of `body` as `own T`; `Thread.join()` returns nothing. A handle can be joined once; a second `join()` is a program error `ThreadError`, as is a `join()` by the thread on its own handle.

**R-16.4 (Releasing a handle).** Releasing a `Thread` or `Task` that has not been joined waits until its thread has ended; a result is then released. If the thread ended with an exception (R-16.5), releasing its handle is a program error `ThreadError` whose message contains `describe()` of the exception. A handle can therefore never outlive the end of the program without its thread having ended (R-16.20). A cycle of handles, such as a `Mutex` whose state contains a clone of itself or a channel that holds its own receiver, is never released, like a cycle of `shared` references (R-12.11). At its end the program still waits for the threads whose handles are in it; an exception with which one of them ended is lost (added on 24.12.2026).

**R-16.5 (Exceptions).** An exception that leaves `body` ends the thread after unwinding (R-9.11). `join()` throws it again in the joining thread; the exception object moves to that thread (V-16.6). In debug mode, the stack trace (R-9.16) shows the trace of the ending thread.

**R-16.6 (Program errors).** A program error in any thread cancels all other threads and ends the program after every thread has unwound, except those that stay in a blocking call (V-16.9). A lack of memory and a callback on a foreign thread, in contrast, end the program at once, without unwinding any thread (R-9.14). For every other program error, the following applies (made precise on 28.12.2026):
- the failing thread unwinds as in R-9.14;
- every other thread is cancelled at its next cancellation point: a method call, the next iteration of a loop, the return from a C call, or a wait in `join()`, at the release of a handle, a pool or a `Child`, at the end of `Thread::scope`, in `ThreadPool.wait()`, in `send`, `receive` or `Thread::sleep`, in a method with a timeout (R-16.31), in `Select.wait()`, in `Child.wait()` and `Child.waitWithin` (R-13.67), in `Process::run` and `Process::call` (R-13.43), while waiting on the network (R-13.79) or while waiting for a lock (R-16.40 to R-16.42; added on 24.12.2026). If it waits for the process of a `Child` that it releases, the release terminates that process (R-13.68), also if the `Child` is a field of an object or is released in a destructor. A body that unwinds releases its lock. From there it unwinds like a program error: destructors and `finally` blocks run, no `catch` is selected;
- the cancellation comes before what the thread waits for: if unwinding another thread releases the last sender of a channel, `receive()` does not return `null`, and execution does not continue after a `Thread::scope` whose threads have ended (added on 24.12.2026);
- there is no cancellation point in a destructor or in a `finally` block, nor in what they call or in the release of the object's fields; the cancellation happens at the first cancellation point afterwards (added on 24.12.2026);
- a thread or a task that would only start after the program error does not run its body (added on 24.12.2026);
- a thread that waits for input, reads or writes at the ends of a process (R-13.69), resolves a host name (R-13.79) or is inside a C call is blocked there and can be cancelled only when that call returns. What counts is whether that happens in time (made precise on 28.12.2026):
  - if the call returns while other threads are still unwinding, or shortly afterwards, the thread is cancelled at this point and unwound like any other: its destructors and `finally` blocks run;
  - if the thread stays blocked, it stops without unwinding shortly after all other threads have ended or wait only for such threads, including the thread that runs `main`: its destructors and `finally` blocks do not run, and nobody waits for it any longer. The message and the exit code stay the same;
- if unwinding a thread raises another program error, or an exception leaves a destructor or a `finally` block meanwhile (R-9.14), only the unwinding of that thread ends; the others go on cleaning up (added on 24.12.2026);
- then the program ends with the message of the first program error on standard error and exit code 2. Further program errors during the unwinding are not reported.

## 2. Transfer between threads

**R-16.7 (Transferable types).** A type is transferable if a value of it contains no reference that another thread could use at the same time. Where the question depends on itself because a type contains itself (`class Node { Node? next; }`), the greatest fixpoint holds: it is transferable as long as nothing else speaks against it. In detail (made precise on 31.12.2026, without a change to the verdicts):
- primitive types, `string`, enums without data and handle types (Chapter 15) are transferable; an enum with data is transferable if the types of its data are;
- `T?`, `T[]`, `T[N]` and tuples are transferable if their element types are;
- `shared` before a copyable type changes nothing here either (R-4.52): `shared i32` is transferable like `i32`, and so is a field `shared T` with `T = i32`. Before any other type `shared` makes it non-transferable, `weak` always does. In the body of generic code, `shared T` is transferable only if `T` has the constraints `Copyable` and `Transferable` (F-49, 30.12.2026);
- a class type is transferable if no field of the class, of its base classes and of any subclass in the program has a non-transferable type; for generic classes, with the type arguments substituted. A subclass counts with every choice of its type arguments under which its base type is the checked type, also if a type parameter stands deeper in it: with `class Child<U> : Base<U[]>`, that is the class `Child<i32>` for `Base<i32[]>`; with `class Child<U> : Base<U?>`, both `Child<i32>` and `Child<i32?>` count for `Base<i32?>` (R-6.20). It does not count if none of its values can be a value of the checked type. That is so if its base type is always another one (`Base<U[]>` for `Base<i32>`, and also `Base<shared i32>` for `Base<i32>`, R-4.43), and if the type arguments do not satisfy a constraint (R-7.25, R-7.26). Only the constraint `Transferable` excludes nothing, neither a class nor a type that a type parameter stands for (F-55, F-56), and neither does the duty from R-16.14. If a subclass counts, its constraints also hold for the types of its fields: with `class Child<U : Need> : Base<U>` and a field `W<U>? w`, `U` stands there only for types that satisfy `Need`. In generic code, a type has to be transferable with every type argument allowed there; so a subclass counts if its base type is the checked type with any of them. What is known about a type parameter also holds for the parts of the type it stands for: if `T` with `T : Transferable` stands for `U?`, `U` is transferable too. If `T` stands for a class such as `List<U>`, nothing follows for `U` (made precise on 30.12.2026). This holds only as long as `T` is open: if the type of the base class determines what `T` stands for, that type counts. So with `class Child<U> : Pair<U, shared Box>` and a field `U? value`, `Pair<T, T>` is not transferable. For a type parameter of a subclass that the checked type determines, only what is known about it there counts, not its own constraint `Transferable`: with `class Child<U : Transferable> : Base<U?>` and a field `U? value`, `Base<T>` is transferable only with `T : Transferable` (F-56, 31.12.2026). If the type of the base class does not determine a type parameter of a subclass (`class Named<T> : Base`), even if a constraint would (`class Child<U : Of<V>, V> : Base<U>`), the parameter counts as in the body (R-16.8): without `Transferable` as non-transferable, whatever type arguments the program uses it with (made precise on 24.12.2026); that a method constrains it with `where` changes nothing about this (R-7.30). If the type arguments of a class grow without end in its own fields or subclasses (`class Node<T> { Node<T[]>? next; }`), the check compares only the upper part of a type grown in this way. The rest has to be transferable itself with all its parts, even if no field uses it, and counts as not copyable behind `shared`; otherwise the type is not transferable, and neither is it if the answer stays open even so (30.12.2026). `Map<K, V>` and `Set<T>` do not hold their entries in fields; their type arguments have to be transferable. The other classes of the standard library, `SortedMap`, `SortedSet` and `StringBuilder` included, are classes like any other;
- a mixin type is transferable if every class in the program that imports the mixin with these type arguments, itself or through another mixin, is; with which type arguments a class counts, and when it does not count, follows as for a subclass (made precise on 30.12.2026). Where the question depends on itself because an importing class has a field of the mixin type (a buffer around another stream, `own ByteReader inner`), the greatest fixpoint holds: the mixin type is transferable as long as no importing class is non-transferable for another reason (a field of a non-transferable type); a field of the mixin type itself does not make it non-transferable. A single importing class that is not transferable makes the mixin type non-transferable in the whole program; the message under R-7.26 names it. A type parameter with `R : M & Transferable` is transferable regardless (R-16.8);
- `Sender<T>`, `Receiver<T>`, `Task<T>`, `Thread`, `ThreadPool`, `Select`, `Mutex<T>`, `RwLock<T>`, `AtomicI64` and `AtomicBool` (R-16.45) are transferable, and so are `Child`, `ProcessWriter` and `ProcessReader` from `cres.process`, `TcpStream`, `TcpReader`, `TcpWriter`, `TcpListener` and `UdpSocket` from `cres.net`, `TlsListener` from `cres.tls`, `File`, `SaveFile`, `FileReader`, `FileWriter`, `ConsoleReader` and `ConsoleWriter` from `cres.io` and `Parcel<T>` from `cres.native` (R-13.94); `Scope` and `Func<…>` are not.

Strings are shared internally; implementations count their references atomically (R-12.12).

**R-16.8 (Transferable constraint).** `Transferable` (V-16.5) is a constraint like a mixin type (R-7.23) that every transferable type satisfies. It cannot be imported and is not a type of values. A type parameter with this constraint is transferable; a type parameter without it is not. In a method, the constraint can also come from `where` (R-7.30).

**R-16.9 (What crosses at the start).** For `Thread::spawn`, `spawnWith`, `ThreadPool.start` and `submit`, the `own` lambda must capture only values of transferable types (R-10.8), and `D` and `T` must be transferable. An ordinary lambda or an existing function value is not accepted: `body` must be an `own` lambda expression at the call, so that its captures can be checked. A type argument `D` or `T` that is not transferable is reported under R-7.26. If a subclass or a class that imports a mixin is the reason, the message names it, also for a capture (added on 24.12.2026); `T` is derived from the return type of the lambda (R-7.28).

**R-16.10 (Exceptions cross).** Every class derived from `Exception` must be transferable (V-16.6). A field with a type that is not transferable under R-16.7 (such as `weak`, or `shared` before a class) in such a class or in one of its subclasses is an error at the field. A generic exception class is checked like generic code: a field of type `T?` requires `T : Transferable`.

## 3. Scopes

**R-16.11 (Scope).** `Thread::scope(body)` calls `body` with a new `Scope` and returns only after `body` has ended and every thread started with `Scope.spawn` has ended. `Scope.spawn(f)` starts a thread that runs `f`; it returns no handle (V-16.11).

**R-16.12 (Borrows in a scope).** The lambda passed to `Scope.spawn` must be a lambda expression at the call. It may be an `own` lambda; then R-16.9 applies. An ordinary lambda is allowed only inside the lambda expression passed to `Thread::scope`, on its `Scope` parameter. It may only borrow read-only, and only variables that the lambda passed to `Thread::scope` captures; their types must be transferable. These variables count as borrowed read-only by `body` for the whole call of `Thread::scope` (R-10.7), so `body` cannot change them either. A mutable borrow, a borrow of a local variable of `body` and `this` with a non-transferable type are errors.

**R-16.13 (Exceptions in a scope).** An exception that leaves `body` or a thread of the scope does not end the other threads of the scope. When all have ended, `Thread::scope` throws the exception of `body` if there is one, otherwise that of the first thread in start order that ended with an exception; all other exceptions are released (V-16.11).

## 4. Channels

**R-16.14 (Opening).** `Channel<T>::open(capacity)` creates a channel that holds up to `capacity` values and returns its two ends. The capacity is only an upper limit: a channel occupies memory for the values it holds (made precise on 24.12.2026). A capacity below 1 is a program error `ThreadError`. `T` must not be a nullable type (V-16.4). The duty passes to every type parameter that serves as the element type of a channel: if a generic class or method with the type parameter `T` names the type `Channel<T>`, `Sender<T>` or `Receiver<T>` (or a generic type that does so in turn), a nullable type argument for `T` is an error at the place where it is inserted (`Factory<i32?>`). If a version of a generic method carries the duty, so do the method that it overrides and the requirement that it satisfies (R-7.13, R-7.20): a call through the base class or the mixin can reach this version.

**R-16.15 (Sending).** `send(value)` moves `value` into the channel and returns `true`. If the channel is full, the call waits until there is room. If the receiver has been released, `send` releases `value` and returns `false`, also while waiting.

**R-16.16 (Receiving).** `receive()` takes the oldest value out of the channel and returns it. If the channel is empty, the call waits until a value arrives. If the channel is empty and every sender has been released, `receive()` returns `null`, also while waiting.

**R-16.17 (Senders).** `clone()` returns another sender of the same channel. The values of one sender arrive in the order in which it sent them; values of different senders may arrive in any order that respects R-16.18.

## 5. Order and the end of the program

**R-16.18 (Order).** Within a thread, everything happens in program order (R-8.2). Between threads, exactly these orders hold:
- everything before `spawn`, `spawnWith` or `Scope.spawn` happens before everything in the started thread;
- everything in a thread happens before the return of its `join()`, before the release of its handle (R-16.4) and before the end of its `Thread::scope`;
- everything before a `send` happens before everything after the `receive` that takes this value;
- everything before the release of the last sender happens before everything after the `receive` that returns `null`;
- `tryReceive` and `receiveWithin` order like `receive`; everything before the release of the last sender also happens before everything after an `isClosed()` that returns `true`;
- everything in a thread happens before the return of a `waitWithin` of its handle that returns `true`, and everything in a task before the return of a `ThreadPool.waitWithin` that returns `true` (R-16.34, R-16.35);
- everything before the end of a body holding a lock happens before everything in every later body holding the same lock and in every later call of `ready` on it; "later" means: the body gets the lock after the first one released it (R-16.40 to R-16.42);
- all methods of all atomics happen in one common order consistent with the program order of each thread; everything before a `store`, `add`, `swap` or successful `compareSet` happens before everything after a method that sees the value so written (R-16.44).

Effects that are not ordered by these rules may happen in any order (V-16.8). A single call that writes to standard output or standard error, or reads from standard input, is not interleaved with another such call.

**R-16.19 (Deadlock).** If every thread of the program waits in `join()`, at the release of a handle or a pool, at the end of `Thread::scope`, in `ThreadPool.wait()`, in `send`, in `receive`, in `Select.wait()` or while waiting for a lock in `lock`, `lockWhen`, `read` or `write`, and none of them can continue, this is a program error `ThreadError`. Tasks that have not started count as waiting (R-16.29). `Thread::sleep`, reading input, methods with a timeout (R-16.31) as well as waiting for a process and reading and writing its ends (R-13.69) and waiting on the network (R-13.79) do not count as waiting (V-16.10, V-16.19). `Select.wait()` can continue as soon as one of its channels can become ready (R-16.37). A thread waiting for a lock can continue as soon as the thread holding it can continue, and a reader that gives way to a waiting writer (R-16.42) as soon as that writer can (made precise on 24.12.2026); a thread in `lockWhen` only when another thread can run a body on the same lock (R-16.41). `lockWhenWithin` does not count as waiting (V-16.19).

**R-16.20 (End of the program).** R-12.9 applies unchanged. Because every thread belongs to a handle, a scope or a pool, and releasing the handles and pools of `main` waits for their threads (R-16.4, R-16.27), the program ends only after all threads have ended, except after a program error (R-16.6).

**R-16.21 (Resources).** R-12.10 applies to every thread: each thread allows at least 10,000 nested method calls (V-12.2).

**R-16.22 (Destructors).** A destructor runs in the thread that releases the object; the state of a lock or an atomic is released by the thread that releases the last handle (R-16.39). An object therefore never runs code in two threads at the same time.

**R-16.23 (Both modes).** Threads behave the same in debug and release mode: both allow the same interleavings (R-12.5, R-16.18). Which of them a run shows may differ from run to run, also in the same mode (made precise on 28.12.2026). C code may be called from any thread; R-15.16 applies to each call. How an implementation maps threads onto the system is up to it: it may run each thread as an operating system thread or as a lightweight thread (coroutine) with its own stack that a scheduler of the runtime places on fewer operating system threads, as long as R-16.18 and R-16.19 hold. With lightweight threads, other threads run while a thread waits in `join()`, `send`, `receive`, at the end of `Thread::scope`, in `Thread::sleep`, for a lock or for input and output; a thread that computes for a long time must not keep the others from running forever. This keeps the way open to many concurrent waits without new syntax such as `async` and `await`. In the first implementation, every thread runs as an operating system thread (corrected on 24.12.2026): programs translated by `crescc` run their threads in parallel and reuse an operating system thread whose thread has ended for later threads and tasks; the interpreters `cresi` and `cresc` let only one thread at a time run Cres code and hand over while waiting and regularly at the cancellation points of R-16.6.

## 6. Thread pools and bounded scopes

**R-16.24 (Thread pools).** `cres.sync` also provides a pool, a bounded scope and the number of processor cores:

```
export class ThreadPool {
public:
    static own ThreadPool open(i64 workers);
    void start(own Func<void> body);
    own Task<T> submit<T : Transferable>(own Func<T> body);
    void wait();
}

export class Thread {
public:
    static void scope(i64 limit, Func<mut Scope, void> body);
    static i64 cores();
    // and the members of R-16.1
}
```

As for the classes of R-16.1, `ThreadPool` cannot be constructed with `new` or derived from, and `copy` is an error; it exists only as an `own` value (V-16.12).

**R-16.25 (Accepting tasks).** `ThreadPool::open(workers)` creates a pool that runs at most `workers` tasks at the same time; a value below 1 is a program error `ThreadError`. `start(body)` and `submit(body)` accept a task and return at once. R-16.9 applies to `body`. A task runs like a thread started with `Thread::spawn` (R-16.2) as soon as fewer than `workers` tasks of the pool are running; waiting tasks start in the order in which they were accepted. `submit` returns a `Task<T>` for which R-16.3 to R-16.5 hold; it may outlive its pool (V-16.13). `start` returns no handle.

**R-16.26 (Waiting for a pool).** `wait()` waits until no task of the pool runs or waits any more, including tasks that the pool accepted only meanwhile (made precise on 24.12.2026). If a task accepted with `start` ended with an exception since the last `wait()`, `wait()` throws the exception of the first such task in acceptance order again; all others are released (V-16.13). Exceptions of tasks accepted with `submit` stay with their `Task`. A `wait()` by a task of the same pool is a program error `ThreadError`.

**R-16.27 (Releasing a pool).** Releasing a pool waits like `wait()`. If a task accepted with `start` ended with an exception that no `wait()` has thrown, the release is a program error `ThreadError` whose message contains `describe()` of the exception, as in R-16.4. Releasing a pool in one of its own tasks is a program error `ThreadError`.

**R-16.28 (Bounded scopes).** `Thread::scope(limit, body)` behaves like `Thread::scope(body)` (R-16.11 to R-16.13), but at most `limit` threads of the scope run at the same time; further threads started with `Scope.spawn` wait and start in the order of their `Scope.spawn` calls. A value below 1 is a program error `ThreadError`.

**R-16.29 (Waiting tasks).** A task of a pool or a thread of a bounded scope that has not started yet counts for R-16.19 as a waiting thread as long as its pool or scope runs as many tasks as it allows (V-16.14). Everything before `start`, `submit` or `Scope.spawn` happens before everything in the task (R-16.18); everything in a task happens before the return of the `wait()` that waits for it and before the end of the release of its pool.

**R-16.30 (Number of cores).** `Thread::cores()` returns the number of processor cores the program can use, at least 1 (V-16.15).

## 7. Timeouts and selection

**R-16.31 (Timeouts).** `cres.sync` gets methods with a timeout; `Duration` is `cres.time.Duration` (R-13.47):

```
export class Thread {
public:
    static void sleep(Duration time);
    nodiscard bool waitWithin(Duration timeout);
    // and the members of R-16.1 and R-16.24
}

export class Task<T : Transferable> {
public:
    nodiscard bool waitWithin(Duration timeout);
}

export class ThreadPool {
public:
    nodiscard bool waitWithin(Duration timeout);
}

export class Receiver<T : Transferable> {
public:
    T? tryReceive();
    T? receiveWithin(Duration timeout);
    nodiscard bool isClosed();
}
```

**R-16.32 (Expiry).** A method with a timeout waits until its condition holds or `timeout` has elapsed on the monotonic clock (R-13.48), whichever comes first. If the condition holds at the call, it returns immediately; if `timeout` is zero or negative, it only checks. After expiry it does not return before `timeout`, but as soon as possible afterwards (V-16.16). `Thread::sleep(time)` waits `time` as precisely as the system allows; a duration of zero or a negative one does not wait.

**R-16.33 (Receiving without waiting and with a timeout).** `tryReceive()` takes the oldest value if there is one and otherwise returns `null` immediately. `receiveWithin(timeout)` waits like `receive()` (R-16.16), for at most `timeout`, and returns `null` on expiry. `isClosed()` returns `true` if the channel is empty and every sender has been released; it does not wait. Once it returns `true`, it always returns `true` afterwards (V-16.17).

**R-16.34 (Waiting for a thread with a timeout).** `Thread.waitWithin(timeout)` and `Task.waitWithin(timeout)` wait at most `timeout` until the thread has ended and return `true` if it has ended. They do not consume the handle and throw no exception of the thread: a following `join()` returns immediately and returns the result or throws the exception (R-16.3, R-16.5, V-16.18). After `join()`, `waitWithin` is a program error `ThreadError`, as is a thread calling it on its own handle.

**R-16.35 (Waiting for a pool with a timeout).** `ThreadPool.waitWithin(timeout)` waits like `wait()` (R-16.26), for at most `timeout`. If it returns `true`, it has the same effect as `wait()`, including the rethrow; if it returns `false`, it does not throw, and the pool keeps the exceptions for a later `wait()` or `waitWithin` (V-16.18). From a task of the same pool it is a program error `ThreadError`.

**R-16.36 (Selection).** `cres.sync` also provides `Select`:

```
export class Select {
public:
    static own Select open();
    i64 add<T : Transferable>(Receiver<T> receiver) mut;
    nodiscard i64 wait();
    nodiscard i64? waitWithin(Duration timeout);
}
```

Like the other classes of `cres.sync`, `Select` exists only as an `own` value; `new`, deriving and `copy` are errors. `add(receiver)` registers the channel of `receiver` and returns its index, starting at 0 in the order of the calls. The borrow of `receiver` ends with the call (V-16.20). A channel may be registered several times and then has several indices.

**R-16.37 (Waiting for readiness).** A registered channel is ready if it contains a value or is closed (R-16.33); a channel whose receiver has been released is never ready (V-16.21, V-16.22). `wait()` waits until a registered channel is ready and returns its index; `waitWithin(timeout)` does the same, but returns `null` on expiry (R-16.32). If several are ready, which index is reported is unspecified. `wait()` and `waitWithin` take no value; `tryReceive()` on the receiver fetches it. `wait()` on a `Select` without a registered channel is a program error `ThreadError`.

## 8. Shared state

**R-16.38 (Locks and atomics).** `cres.sync` also provides locks and atomics (V-16.23 to V-16.29):

```
export class Mutex<T : Transferable> {
public:
    static own Mutex<T> open(own T value);
    void lock(Func<mut T, void> body);
    R lock<R>(Func<mut T, R> body);
    void lockWhen(Func<T, bool> ready, Func<mut T, void> body);
    R lockWhen<R>(Func<T, bool> ready, Func<mut T, R> body);
    nodiscard bool lockWhenWithin(Duration timeout, Func<T, bool> ready, Func<mut T, void> body);
    R? lockWhenWithin<R>(Duration timeout, Func<T, bool> ready, Func<mut T, R> body);
    own Mutex<T> clone();
}

export class RwLock<T : Transferable> {
public:
    static own RwLock<T> open(own T value);
    void read(Func<T, void> body);
    R read<R>(Func<T, R> body);
    void write(Func<mut T, void> body);
    R write<R>(Func<mut T, R> body);
    own RwLock<T> clone();
}

export class AtomicI64 {
public:
    static own AtomicI64 open(i64 value);
    nodiscard i64 load();
    void store(i64 value);
    i64 add(i64 delta);
    i64 swap(i64 value);
    bool compareSet(i64 expected, i64 value);
    own AtomicI64 clone();
}

export class AtomicBool {
public:
    static own AtomicBool open(bool value);
    nodiscard bool load();
    void store(bool value);
    bool swap(bool value);
    bool compareSet(bool expected, bool value);
    own AtomicBool clone();
}
```

`Mutex` and `RwLock` together are called locks, `AtomicI64` and `AtomicBool` atomics; the value in a lock or an atomic is called its state.

**R-16.39 (Handles).** Locks and atomics are handles to their state. Like the other classes of `cres.sync` they exist only as `own` values; `new`, deriving and `copy` are errors. None of their methods is a `mut` method (V-16.24): a borrowed handle can be used as well, for example in a scope (R-16.12). `open(value)` takes `value` as the state. `clone()` returns another handle to the same state. The state is released when the last handle to it is released, in the thread that releases it (R-16.22).

**R-16.40 (Locking).** `lock(body)` waits until no other thread holds the lock, and then holds it. It then calls `body` in the calling thread with a mutable borrow of the state, releases the lock and returns what `body` returns. `body` may replace a state of a copyable type (R-5.26), such as `i64?` or an enum without data (`m.lock((mut i64? x) => { x = null; })`, R-8.19; for types other than primitive types and `string` since 24.12.2026). The lock is also released when `body` ends with an exception or unwinds (R-16.6); the exception propagates, and the state stays as `body` left it (V-16.26). A borrow of the state cannot outlive the call, because borrows are never stored in fields and a lambda returns no borrow of a parameter (Ownership Core Calculus, principle 2; R-5.23). While a thread holds the lock, no other thread uses the state.

**R-16.41 (Waiting for a condition).** `lockWhen(ready, body)` holds the lock like `lock` and then calls `ready` with a reading borrow of the state. If `ready` returns `true`, it calls `body` like `lock`. Otherwise it releases the lock and waits until another thread has finished a body of `lock`, `lockWhen` or `lockWhenWithin` on the same lock, and then tries again (V-16.25). `ready` runs in the waiting thread while it holds the lock and may be called any number of times. `lockWhenWithin(timeout, ready, body)` waits in the same way, at most `timeout` long (R-16.32): if it calls `body`, the form without a result returns `true` and the form with a result returns the value of `body`; if the timeout expires first, they return `false` or `null` without calling `body`. With a duration of zero or a negative duration `lockWhenWithin` checks only once (V-16.16); if the lock is held at that moment, that counts as expiry.

**R-16.42 (Reading and writing).** `RwLock.write(body)` behaves like `Mutex.lock` (R-16.40). `read(body)` waits until no thread holds the lock for writing or waits to do so, and calls `body` with a reading borrow of the state; several threads may read at the same time. Waiting writers thus go before new readers: if `body` waits for a thread that has yet to request the same lock for reading, this is a deadlock as soon as a writer waits (R-16.19; made precise on 24.12.2026). Which waiting thread otherwise goes next is unspecified.

**R-16.43 (Requesting again).** If a thread requests a lock that it already holds, this is a program error `ThreadError` (V-16.27): a call of `lock`, `lockWhen`, `lockWhenWithin`, `read` or `write` on the same lock through any handle in `body` or `ready`, including `read` within `read`.

**R-16.44 (Atomics).** Every method of an atomic is indivisible. `load()` returns the state, `store(value)` replaces it. `add(delta)` adds `delta` and returns the new value; overflow behaves as with `+` (R-4.14), and in debug mode the state is then left unchanged. `swap(value)` replaces the state and returns the old one. `compareSet(expected, value)` replaces the state only if it equals `expected`, and returns whether it did. All methods are sequentially consistent (V-16.28).

**R-16.45 (Transferable).** Locks and atomics are transferable (R-16.7); by R-16.38 their type parameter always is. A handle reaches another thread like any transferable value: as a capture of an `own` lambda, through `spawnWith` or a channel, usually as the result of `clone()`.

Example: a consumer takes values from a shared stock as soon as there are any; an atomic counts along.

```
using cres.sync.Thread;
using cres.sync.Mutex;
using cres.sync.AtomicI64;

class Stock {
public:
    i64[] items = [];
}

i32 main(string[] args) {
    Mutex<Stock> stock = Mutex<Stock>::open(new Stock());
    AtomicI64 taken = AtomicI64::open(0);
    Mutex<Stock> forConsumer = stock.clone();
    AtomicI64 countForConsumer = taken.clone();
    Thread consumer = Thread::spawn(own () => {
        for (i64 i = 0; i < 3; i++) {
            i64 item = forConsumer.lockWhen((Stock s) => s.items.length > 0,
                                            (mut Stock s) => s.items.remove(0));
            discard countForConsumer.add(item);
        }
    });
    for (i64 i = 1; i <= 3; i++) {
        stock.lock((mut Stock s) => s.items.push(i * 10));
    }
    consumer.join();
    print(taken.load().toString());     // 60
    return 0;
}
```

`lockWhen` replaces the condition variable: the consumer waits without a loop of its own until a `lock` of the main thread has filled the stock. After `join()` the main thread sees all increments (R-16.18).

## 9. Example

```
using cres.sync.Thread;
using cres.sync.Task;
using cres.sync.Scope;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;

class Squares {
public:
    static i64 sumTo(i64 n) {
        (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(4);
        Task<i64> total = Thread::spawnWith(rx, own (own Receiver<i64> r) => {
            i64 sum = 0;
            i64? v = r.receive();
            while (v != null) {
                sum += v;
                v = r.receive();
            }
            return sum;
        });
        Squares::produce(tx, n);          // takes the sender and releases it at its end
        return total.join();
    }

    static void produce(own Sender<i64> tx, i64 n) {
        for (i64 i = 1; i <= n; i++) {
            discard tx.send(i * i);
        }
    }
}

i32 main(string[] args) {
    print(Squares::sumTo(10).toString());     // 385
    i64[] data = [1, 2, 3, 4];
    Thread::scope((mut Scope s) => {
        s.spawn(() => print("first " + data[0].toString()));
        s.spawn(() => print("last " + data[3].toString()));
    });
    return 0;
}
```

`sumTo` moves the receiver into the thread with `spawnWith`, because the body changes its working data (V-16.2). `produce` owns the sender; when it returns, the sender is released, the last `receive()` returns `null` (R-16.16), and the result arrives through `join()`. In `main`, both threads of the scope borrow `data` read-only; the two lines may appear in either order (R-16.18), each as a whole.

## 10. Changes to other chapters

With this chapter, the following places have changed (entered on 27.11.2026):

| Place | Change |
|---|---|
| R-4.42, R-7.23 | the built-in constraint `Transferable` (V-16.5) |
| R-7.28, R-10.18 | a type parameter that occurs only in the return type of a function parameter is derived from the lambda passed |
| R-9.2 | new kind `ThreadError` (V-16.7) |
| R-9.4 | classes derived from `Exception` must be transferable (V-16.6, R-16.10) |
| R-12.4, R-12.6 | several permitted behaviors with threads; output calls are not interleaved (V-16.8) |
| R-12.12 | refers to this chapter instead of "version 1 has no threads" |
| Standard library | new section `cres.sync` with the interface of R-16.1 and R-16.24 (the latter on 28.11.2026); roadmap phase C |
| Standard library, Section 24 | concurrent processes (R-13.62 to R-13.69); R-16.6, R-16.7 and R-16.19 name their waiting and their ends (entered on 28.11.2026) |
| Ownership Core Calculus, Section 7 | reference to R-16.7 and R-16.12; locks own their state (R-16.40, entered on 2.12.2026) |
| R-12.12 | an object belongs to one thread or to a lock (R-16.38 to R-16.45, entered on 2.12.2026) |
| Standard library, Section 19 | `Mutex`, `RwLock`, `AtomicI64` and `AtomicBool` (entered on 2.12.2026) |

No change to `Cres.g4`: threads, scopes, pools, channels, selection, locks and atomics are classes of the standard library.

## 11. Conformance tests

The runtime tests are written so that their output does not depend on the interleaving: either only one thread writes, or the order follows from R-16.18. Counters over locks and atomics print only after `join()`. The test run executes every runtime test of this chapter three times in each mode.

| Rules | Accepted or runtime | Rejected |
|---|---|---|
| R-16.1 to R-16.3 | `l01_spawn_join`, `l02_task_result` | `n01_new_thread`, `n02_copy_task`, `n15_derive_thread` |
| R-16.2, V-16.2 | `l03_spawn_with_input` | – |
| R-16.2, R-16.11 temporaries in the body (24.12.2026) | `l72_temporaries_of_thread_body` | – |
| R-16.3 | `l04_join_twice` (runtime: `ThreadError`) | – |
| R-16.4 | `l05_release_waits`, `l06_release_with_exception` (runtime: `ThreadError`) | – |
| R-16.4 with R-12.11 and R-16.20 (24.12.2026) | `l89_cycle_of_handles` | – |
| R-16.5 | `l07_join_rethrows` | – |
| R-16.6 | `l08_program_error_in_thread` (runtime: exit code 2; the destructors of the other thread run), `l70_program_error_while_scopes_open` (runtime: exit code 2), `l61_cancel_at_loop_end` (runtime: exit code 2) | – |
| R-16.6 cancellation points (24.12.2026) | `l76_error_comes_before_awaited_value`, `l77_error_ends_scope_of_caller`, `l78_error_while_main_accepts`, `l79_error_while_main_writes`, `l83_cleanup_is_not_cancelled`, `l84_waiting_task_does_not_start_after_error` (runtime: exit code 2); Chapter 13: `l294_error_in_thread_ends_running_process` | – |
| R-16.6 threads inside C calls (24.12.2026) | `l74_error_while_thread_is_in_c`, `l75_error_while_main_is_in_c`, `l93_error_before_c_call_returns` (runtime: exit code 2) | – |
| R-16.6, R-16.13, R-16.27 with R-9.14 (24.12.2026) | `l80_second_error_while_unwinding`, `l81_error_in_lost_exception_of_scope`, `l82_error_in_lost_exception_of_pool` (runtime: exit code 2) | – |
| R-16.7 to R-16.9 | `a01_transferable_generic`, `a05_stream_generic_transferable`, `a06_transferable_collections`, `a07_transferable_derived`, `l57_thread_body_in_parentheses`, `l58_generic_base_transfer`, `l63_streams_across_threads` (mixin type with itself as a field type), `a41_transferable_type_containing_itself`, `a44_transferable_sorted_collections` | `n03_capture_shared`, `n04_field_weak`, `n05_subclass_shared`, `n06_ordinary_lambda`, `n07_generic_without_constraint`, `n13_import_transferable`, `n30_stream_with_shared_field`, `n31_map_with_shared_value`, `n32_set_with_shared_part`, `n36_derived_not_transferable`, `n102_importer_through_another_mixin`, `n106_sorted_map_with_shared_value`, `n119_shared_field_with_hidden_subclass`, `n120_growing_type_beside_shared_tuple` |
| R-16.7 tuples, enums and fields of base classes (30.12.2026) | `a40_transferable_enum_and_tuple` | `n93_tuple_with_shared_element` to `n95_shared_field_in_base_class` |
| R-16.7 type arguments of subclasses and mixins (30.12.2026) | `a08_transferable_matching_base`, `a09_transferable_matching_mixin`, `a12_transferable_shared_number_argument`, `a21_transferable_other_type_forms`, `a35_transferable_other_argument_types` | `n37_derived_from_vector_base_with_shared` to `n42_importer_with_shared_field`, `n63_where_bound_of_checked_method`, `n70_array_argument_of_same_size`, `n71_shared_argument_of_base`, `n86_shared_field_in_class_and_subclass`, `n91_function_type_argument` |
| R-16.7, R-6.20 more than one choice of type arguments: `U?` with `U = X?` (30.12.2026) | `a13_transferable_nullable_argument`, `a15_transferable_nullable_argument_and_bound`, `l95_matching_subclasses_across_threads`, `a42_transferable_subclass_with_first_binding` | `n47_nullable_argument_base` to `n52_nullable_argument_fixed_elsewhere`, `n101_subclass_with_second_binding` |
| R-16.7, R-7.26 constraints exclude classes, `Transferable` does not (30.12.2026) | `a14_transferable_excluded_by_bound`, `a25_transferable_class_is_not_copyable`, `a26_transferable_bounds_of_equal_parameters`, `a33_transferable_bounds_in_generic_code`, `a36_transferable_three_bounds_of_equal_parameters`, `a43_transferable_bounds_in_fields_of_subclass` | `n53_bound_met_by_import` to `n62_bound_transferable_in_generic_code`, `n72_bound_met_in_generic_code`, `n82_copyable_beside_another_bound`, `n88_new_constraint_in_generic_code` to `n90_copyable_and_hashable_in_generic_code`, `n100_open_parameters_with_two_constraints` |
| R-16.7 deeply nested and growing type arguments (30.12.2026) | `a11_transferable_growing_type`, `a16_transferable_deep_arguments` to `a19_transferable_growing_type_shared_number`, `a28_transferable_open_parameter_grows`, `a29_transferable_many_growing_types`, `a31_transferable_deep_arguments_in_generic_code`, `a34_transferable_deep_base_of_growing_class`, `a38_transferable_growing_over_four_classes`, `a46_transferable_as_many_growing_types_as_possible`, `a47_transferable_as_many_parts_as_possible`, `a48_transferable_deep_argument_through_two_mixins`, `a49_transferable_growing_types_with_open_argument`, `a50_transferable_parts_below_the_eighth_level` | `n43_growing_type_with_shared_part`, `n64_deep_arguments_base` to `n67_growing_wide_arguments`, `n69_growing_arguments_shared_field`, `n74_growing_arguments_hidden_part`, `n79_open_parameter_grows`, `n80_many_growing_types_hidden`, `n92_hidden_part_of_growing_type`, `n99_shared_tuple_with_hidden_object`, `n104_growing_arguments_without_use`, `n107_eight_levels_base`, `n108_seven_levels_mixin`, `n109_too_many_parts_of_growing_type` |
| R-16.7 type parameters in generic code (30.12.2026) | `a20_transferable_repeated_argument_in_generic_code`, `a23_transferable_nullable_type_parameter`, `a24_transferable_equal_type_parameters`, `a27_transferable_open_parameter_in_a_circle`, `a30_transferable_many_bounds`, `a32_transferable_shared_part_of_type_parameter`, `a37_transferable_element_of_type_parameter`, `a39_transferable_type_parameter_fixed_by_match` | `n73_nullable_repeated_argument_in_generic_code`, `n75_open_parameter_differs_by_place` to `n78_type_argument_of_transferable_type`, `n81_open_tuple_satisfies_bound`, `n83_nullable_argument_beside_itself` to `n85_type_parameter_only_in_nested_argument`, `n87_nullable_argument_beside_itself_left_open`, `n103_bound_does_not_fix_parameter` |
| R-16.7 handle types (30.12.2026), classes of the library (31.12.2026) | Chapter 15: `a03_handle_transferable`; `a51_transferable_classes_of_the_library` | `n110_scope_is_not_transferable` |
| R-16.7, R-16.8 `Transferable` excludes nothing, not in generic code either (F-56, 31.12.2026) | `a52_transferable_bound_of_a_class_below`, `a53_transferable_type_named_for_another_parameter` | `n111_bound_of_a_class_below_says_nothing` to `n115_head_names_the_type_of_a_parameter` |
| R-16.7 open type parameters of a subclass whose constraints permit little or that a head fixes (M71, 2.1.2027) | – | `n121_open_parameter_equal_to_number` to `n123_class_fixes_open_transferable_parameter` |
| R-7.26 with `Transferable`, beside a method with `where` (30.12.2026) | – | `n68_transferable_beside_where_method` |
| R-16.7, R-16.10 `shared` before copyable types (30.12.2026) | `a10_transferable_shared_copyable`, `l94_shared_copyable_across_threads` | `n44_shared_tuple_with_object` to `n46_shared_type_parameter_in_generic_code` |
| R-16.10 | `a45_generic_exception_class` | `n08_exception_with_shared`, `n33_exception_with_function_map`, `n105_generic_exception_without_constraint` |
| R-16.11 to R-16.13 | `l09_scope_borrows`, `l10_scope_exception`, `l56_map_shared_readers`, `l59_map_views_readers`, `l60_string_methods_first_in_threads` | `n09_scope_mut_borrow`, `n10_scope_local_borrow`, `n11_scope_change_borrowed`, `n14_scope_spawn_outside`, `n34_scope_borrows_shared_map` |
| R-16.11 with R-12.8 | `l69_constants_first_read_in_threads` | – |
| R-16.14 to R-16.17 | `a22_nullable_argument_beside_channel`, `l11_channel_order`, `l12_channel_closed`, `l13_receiver_gone`, `l14_clone_sender` | `n12_nullable_element`, `n29_nullable_element_through_parameter`, `n35_nullable_element_through_override` |
| R-16.14 at the types of sender and channel (30.12.2026) | – | `n96_nullable_element_of_sender` to `n98_nullable_element_of_own_sender` |
| R-16.14 resolution by the signatures (R-7.17, §24ae, 1.1.2027) | – | `n118_channel_duty_does_not_drop_a_variant` |
| R-16.14 type parameter as a type argument of a method (1.1.2027) | – | `n116_type_parameter_becomes_element_of_a_channel` |
| R-16.9 plain lambda at `spawnWith` (1.1.2027) | – | `n117_plain_lambda_for_spawn_with` |
| R-16.14 | `l15_capacity_zero` (runtime: `ThreadError`), `l73_channel_with_large_capacity` | – |
| R-16.18 | `l16_order_through_channel` | – |
| R-16.15, V-16.10 (24.12.2026) | `l87_very_long_sleep` (runtime: exit code 2), `l88_many_threads_wait` | – |
| R-16.19 | `l17_deadlock` (runtime: `ThreadError`) | – |
| R-16.20 to R-16.22 | `l18_end_waits`, `l19_destructor_thread` | – |
| R-16.5, R-16.13 with R-9.12 (24.12.2026) | `l90_destructor_catches_in_thread` | – |
| R-16.21, R-16.23 (24.12.2026) | `l67_nested_calls_with_try_in_thread`, `l68_threads_one_after_another` | – |
| R-16.24, R-16.25 | `a02_pool_borrowed`, `l20_pool_submit`, `l22_pool_one_worker`, `l29_task_outlives_pool`, `l42_pool_capture_string`, `l43_pool_worker_yields`, `l62_generic_new_in_threads` | `n16_new_pool`, `n17_pool_ordinary_lambda`, `n18_pool_capture_shared` |
| R-16.25 | `l26_pool_workers_zero` (runtime: `ThreadError`) | – |
| R-16.26 | `l21_pool_start_wait`, `l23_pool_wait_rethrows`, `l30_pool_wait_in_own_task` (runtime: `ThreadError`) | – |
| R-16.26, R-16.35 tasks accepted later (24.12.2026) | `l85_wait_includes_later_tasks` | – |
| R-16.27 | `l24_pool_release_exception` (runtime: `ThreadError`) | – |
| R-16.28 | `l27_bounded_scope`, `l31_scope_limit_zero` (runtime: `ThreadError`) | – |
| R-16.29 | `l25_pool_deadlock` (runtime: `ThreadError`) | – |
| R-16.30 | `l28_cores` | – |
| R-16.31, R-16.33 | `l32_try_receive`, `a03_select_add_borrow` | `n20_wait_within_unused` (R-8.15) |
| R-16.32 | `l33_receive_within`, `l64_first_clock_use_in_threads` | – |
| R-16.34 | `l34_wait_within_thread`, `l35_wait_within_after_join` (runtime: `ThreadError`) | – |
| R-16.35 | `l36_pool_wait_within` | – |
| R-16.36, R-16.37 | `l37_select`, `l38_select_within`, `l39_select_without_channel` (runtime: `ThreadError`) | `n19_new_select` |
| R-16.19 with R-16.32 and R-16.37 | `l40_select_deadlock` (runtime: `ThreadError`), `l41_timeout_no_deadlock` | – |
| R-16.38 to R-16.40, R-16.45 | `l44_mutex_counter`, `l48_lock_exception_releases`, `l55_lock_value_destructor`, `l65_lock_state_copyable_values`, `a04_lock_result` | `n21_mutex_not_transferable`, `n22_new_mutex`, `n23_copy_mutex`, `n24_derive_mutex`, `n25_lock_borrow_escapes`, `n27_shared_thread`, `n28_shared_atomic` |
| R-16.40, R-16.42 release of the value (24.12.2026) | `l66_lock_value_tuple_released` | – |
| R-16.38, R-16.40, R-16.42 a tuple as the state (24.12.2026) | `l71_tuple_as_lock_state` | – |
| R-16.41 | `l46_lock_when_queue`, `l47_lock_when_within` | `n26_ready_changes_state` |
| R-16.42 | `l49_rwlock_readers` | – |
| R-16.42 with R-16.19 (24.12.2026) | `l86_waiting_writer_goes_first` (runtime: `ThreadError`) | – |
| R-16.39 with R-16.12 | `l50_lock_in_scope` | – |
| R-16.43 | `l53_lock_twice` (runtime: `ThreadError`) | – |
| R-16.44 | `l45_atomic_counter`, `l51_compare_set`, `l52_atomic_overflow` (runtime: `OverflowError`, debug mode only) | – |
| R-16.19 with R-16.40 | `l54_lock_deadlock` (runtime: `ThreadError`; channels force the order of the locks) | – |

R-16.21 cannot be checked by a single program: it repeats R-12.10 for every thread. R-16.23 is checked by all runtime tests of this chapter together, because they run in both modes, and by `l43_pool_worker_yields` for a thread that computes for a long time.

The tests for Section 7 check timeouts only through relations, for example: `receiveWithin` on an empty, open channel returns `null`, and `isClosed()` is `false` afterwards. The tests for concurrent processes (R-13.62 to R-13.69) are in `conformance/ch13_standard_library/` (`l68` to `l76`, `a17`, `n18`, `n19`).
