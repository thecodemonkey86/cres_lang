# Cres C Interop (Chapter 15)

[Deutsch](Cres%20C%20Interop.de.md)

This document is Chapter 15 of the language specification; the "Cres Specification Outline" lists all chapters. It defines how a Cres program calls functions of a C library: the declaration with `extern`, which types cross the boundary and how, handles for objects managed by C, loading the library, and the safety boundary that determines which projects may bring C code and which guarantees still hold then.

All decisions are final (see "Cres Design Decisions", Section 12, and the milestones M10, M35 and M64 in the Implementation Plan). V-15.1 to V-15.9 were accepted on 27.11.2026, V-15.10 to V-15.20 (C sources that the compiler builds, optional libraries and callbacks from C to Cres) on 7.12.2026, V-15.21 to V-15.29 (C++ sources and installed packages) on 24.12.2026; the rules that depend on them name them. Every normative rule has a number `R-15.n`. The rules are ordered by content, not everywhere by number: R-15.29 is in Section 2 and R-15.18 in Section 4. The number 23 is not used. The conformance tests are in `conformance/ch15_c_interop/`.

## 0. Additions made while writing the chapter (accepted on 27.11.2026, V-15.10 to V-15.20 on 7.12.2026, V-15.21 to V-15.29 on 24.12.2026)

| No. | Decision |
|---|---|
| V-15.1 | A handle type is written as a type declaration of its own next to the `extern` class: `extern("demo") handle Counter(demo_counter_free);`. `handle` is a keyword only directly after `extern(…)` and remains an ordinary name elsewhere. |
| V-15.2 | The name of a method in an `extern` class is also the name of the C symbol; there is no renaming. Methods of an `extern` class therefore cannot be overloaded. |
| V-15.3 | A parameter `byte[]` or `mut byte[]` becomes **two** parameters in C: a pointer to the first element and the length as `size_t`. |
| V-15.4 | A `string` returned by C still belongs to C: Cres copies it immediately and never frees the pointer. Strings the caller must free are modeled with handles. |
| V-15.5 | All C libraries of a program are loaded and all symbols resolved before `main`. If anything is missing, the program does not run: release mode reports it when building, debug mode at start as a program error (exit code 2). This becomes a new permitted difference in R-12.5. |
| V-15.6 | Before every C call, standard output and standard error of Cres are flushed, so that output from Cres and C appears in the order in which it is produced (R-12.4). For this, C must flush its buffers as well (R-15.11, added on 24.12.2026). |
| V-15.7 | New entry `nativePaths` in `cres.yaml`: folders relative to the project directory that are searched first for C libraries when building and loading. |
| V-15.8 | A library "brings C code" if it is `native: true` or depends on a library that brings C code. Every edge to such a library needs `allowNative: true`. The program thus decides, through its direct dependencies, on all C code below them, and every library in between has allowed its own C dependencies. |
| V-15.9 | New kind of program error `NativeError` (R-9.2) for errors at the boundary: an argument that cannot be converted to C, a result that cannot be converted to Cres, a missing library or a missing symbol at start. |
| V-15.10 | New entry `nativeLibraries` in the `cres.yaml` of a project with `native: true`: a list of entries with `name` (the name from `extern("…")`). An entry with `sources` (C files relative to the project directory) names a library that the compiler builds; with it `include` (folders), `defines` and `libs` (system libraries to link), the last two also per platform (`definesWindows`, `libsLinux`, `libsMacos` and so on). |
| V-15.11 | The compiler compiles the sources with the platform's C compiler as C17 with optimization, the same in both modes. A built program contains them directly (no file of its own next to the program); with `shared: true` on the entry a shared library next to the program is produced instead (R-15.20). Exactly the symbols that `extern` classes and handle types name are exported; the C code needs no annotation for that. If the C compiler is missing or fails, that is an error when building or before `main`, naming the library and the message of the C compiler. |
| V-15.12 | The checksum (R-11.29) of a library with `nativeLibraries` also covers every file in `sources`, every file in and below a folder that contains a source, and every file in and below the folders in `include`; in the project directory itself, only C sources and header files count (R-15.20, corrected on 24.12.2026). A source or an `include` folder outside the project directory is an error. |
| V-15.13 | An entry without `sources` describes a prebuilt library: `files` (also per platform) names file names that are tried in order instead of the name from R-15.4 (`libmariadb.so.3`, `libmysqlclient.so.21`); `optional: true` exempts the library from R-15.12. |
| V-15.14 | An optional library is loaded at the first call of one of its methods or at the first question about it, once per program; all its declared symbols are resolved then. `NativeLibrary::isAvailable(name)` in `cres.native` tells whether that succeeded, `NativeLibrary::problem(name)` otherwise gives the message, `NativeLibrary::file(name)` the loaded file. The name names an optional library of the program; any other name is a program error (`NativeError`). A call into a library that is not available is a program error (`NativeError`). In release mode an optional library is not linked when building. |
| V-15.15 | `Func<P₁, …, Pₙ, R>` is allowed as a parameter of an `extern` method. `Pᵢ` are integer and floating-point types, `bool`, `byte`, `string`, `string?` (copied as in R-15.8) and `byte[]` (pointer and length, copied); `R` is an integer or floating-point type, `bool`, `byte` or `void`. Handles, classes and function types are errors in a callback. |
| V-15.16 | A borrowed parameter `Func<…> f` becomes two parameters in C: the function pointer `R (*)(void* ctx, P₁, …, Pₙ)` and the context `void* ctx`, which C passes back as the first argument. C may call the function only until the call of the `extern` method ends. |
| V-15.17 | A parameter `own Func<…> f` moves the function value to C and becomes three parameters: function pointer, context and `void (*release)(void* ctx)`. C may call the function until it has called `release` exactly once; with that Cres releases the function value, or, if the callback is running, after it has returned (R-15.26, added on 24.12.2026). |
| V-15.18 | C may call a callback and `release` only on the thread that passed the callback, and only while this thread is inside a call of an `extern` method or of the release function of a handle (changed on 23.12.2026; before, any thread inside such a call was enough). A callback from another thread is a program error (`NativeError`). Inside the callback the borrows of the surrounding call continue to hold; the callback may itself call `extern` methods. |
| V-15.19 | If an exception leaves a callback, that is a program error (`NativeError`, the message names the exception): the frames of C cannot be unwound. The callback returns the value 0 to C, and the program ends as soon as the call of the `extern` method returns. R-15.16 allows C to call Cres code only through callbacks according to V-15.16 to V-15.18. |
| V-15.20 | An `extern` method has at most 24 parameters in C (a `byte[]` counts two, a `Func` two or three); more is an error at the declaration, in all implementations. |
| V-15.21 | The extension of a source determines the language: `.c` is C17; `.cpp`, `.cc` and `.cxx` are C++. Case does not matter. Every other extension is an error. A library may mix both languages. |
| V-15.22 | New key `cppStandard` on an entry with C++ sources: `17`, `20` or `latest`, `17` if absent. `latest` is the newest standard that the C++ compiler offers; it changes with the compiler. |
| V-15.23 | C++ is compiled with exceptions and complete unwinding, the same in both modes; `__cplusplus` gives the chosen standard. The compiler links the C++ standard library itself; `libs` does not name it. |
| V-15.24 | No C++ exception may leave a function that an `extern` class or a handle type names. If that happens nevertheless in a library with C++ sources, it is a program error (`NativeError`) whose message names the function and the text of the exception; no `catch` in Cres catches it. |
| V-15.25 | New key `dynamicRuntime: true`, only together with `shared: true`: on Windows the library is built with the dynamic runtime (`/MD`), so that it can link against prebuilt packages. |
| V-15.26 | An entry in `include`, `libPaths` and `binPaths` may start with `${NAME}`: the value of the environment variable `NAME`. Only such an entry may lie outside the project. |
| V-15.27 | New key `libPaths`: folders in which the linker looks first for the libraries from `libs`. `include`, `libPaths` and `binPaths` also exist per platform. |
| V-15.28 | New key `binPaths`: folders with DLLs that a library needs at run time on Windows. `run`, `test` and the interpreter look there before `PATH`; `build` copies nothing. |
| V-15.29 | Folders according to V-15.26 are not part of the checksum (R-11.29) and are not published; their text in `cres.yaml` is. The key of the build cache covers their values and the environment variables that the C compiler, the C++ compiler and the linker read themselves. |

## 1. Declaration

**R-15.1 (extern class).** An `extern` class declares functions of a C library:

```
externClassDecl : 'export'? 'extern' '(' STRING ')' 'class' IDENT '{' externMember* '}' ;
externMember    : accessLabel | externMethod ;
externMethod    : 'static' returnType IDENT '(' paramList? ')' ';' ;
```

The string in parentheses is the name of the library (R-15.4). Like every type declaration, the class lives in a package and is used like a class with static methods: `Zlib::crc32(0, data)`. `extern` is a reserved word.

**R-15.2 (Content).** An `extern` class contains only static methods without a body. Fields, constructors, a destructor, `copy`, instance methods, methods with a body, constants, base classes, mixin imports and type parameters are errors. An `extern` class cannot be instantiated, extended or used as the type of a variable. Visibility labels and `export` apply as for other classes (R-7.2, Chapter 11); methods before the first label are therefore `private`.

**R-15.3 (Symbol names).** The name of a method is the name of the C symbol (V-15.2). Two methods with the same name in one `extern` class are an error. If two `extern` classes of a program declare the same symbol of the same library, both declarations must have the same signature; otherwise this is an error at the second one. Two equal names mean the same library if both classes are in the same project or neither of the two projects has an entry for the name (R-15.19). A handle type declares a symbol as well, its release function (R-15.5): a method with this name must read `static void NAME(own H x)` with a handle type `H`, otherwise this is also an error at the second declaration (added on 24.12.2026).

A keyword of C17 such as `register` cannot be a symbol. `main` and all names that begin with `rt_`, `rn_` or `cres_` are reserved as well: they belong to the compiled program. Each of these names is an error at the declaration. Every other name of a C function is allowed, even if an implementation uses it in its own runtime (added on 24.12.2026).

**R-15.4 (Library name).** The name consists of letters, digits, `_`, `-` and `.`, is not empty and contains no path separators. Per platform it becomes a file name: `lib<name>.so` on Linux, `lib<name>.dylib` on macOS, `<name>.dll` on Windows (`<name>.lib` for linking). The folders from `nativePaths` (V-15.7) are searched first, in their order, then the places the system provides for libraries. An entry in `nativeLibraries` (R-15.19) changes this for one library: the compiler builds it itself (R-15.20), or it has other file names (R-15.21).

**R-15.5 (Handle type).** A handle type stands for an object managed by C (V-15.1):

```
externHandleDecl : 'export'? 'extern' '(' STRING ')' 'handle' IDENT '(' IDENT ')' ';' ;
```

The name in parentheses is a C function of the same library with the signature `void f(void*)` that releases the object; R-15.3 applies to it. In C a handle is an opaque pointer (`void*`). A handle type has no members; Cres code can only hold, borrow, pass and release it.

```
extern("demo") handle Counter(demo_counter_free);

extern("demo") class Demo {
public:
    static own Counter? demo_counter_new(i64 start);
    static i64 demo_counter_next(mut Counter c);
}
```

## 2. Types across the boundary

**R-15.6 (Permitted types).** Parameters and return types of methods of an `extern` class map to C as follows:

| Cres | as parameter | as return type |
|---|---|---|
| `i8`, `i16`, `i32`, `i64` | `int8_t` … `int64_t` | same |
| `ui8`, `ui16`, `ui32`, `ui64` | `uint8_t` … `uint64_t` | same |
| `f32`, `f64` | `float`, `double` | same |
| `bool` | `bool` (C99) | same |
| `byte` | `uint8_t` | same |
| `string` | `const char*`, copied (R-15.7) | `const char*`, copied (R-15.8) |
| `string?` | – | like `string`; `NULL` becomes `null` |
| `byte[]` | `const uint8_t*`, `size_t` (R-15.9) | – |
| `mut byte[]` | `uint8_t*`, `size_t` (R-15.9) | – |
| handle `H` (borrowed) | `void*` (R-15.10) | – |
| `mut H` | `void*` (R-15.10) | – |
| `own H` | `void*`, ownership passes to C (R-15.10) | `void*`, ownership passes to Cres |
| `own H?` | – | `void*`; `NULL` becomes `null` |
| `Func<P₁, …, Pₙ, R>` | function pointer and context (R-15.24, R-15.25) | – |
| `own Func<P₁, …, Pₙ, R>` | function pointer, context and `release` (R-15.26) | – |
| `void` | – | `void` |

Other types are an error at the declaration, among them `char`, classes, enums, tuples, function types as return type, arrays of other element types, nullable primitive values, `shared` and `weak`. `own` stands only before handles and before `Func`; before any other type (`own string`) it is an error, because no ownership would pass to C (added on 24.12.2026).

A C function with a variable number of arguments, such as `int printf(const char*, ...)`, cannot be declared, not even with a fixed number of parameters: on some platforms it expects its arguments in other places and would read wrong values. The compiler cannot detect this; it is one of the conditions from R-15.16. A program calls such a function through a C function of its own with fixed parameters (R-15.20) (added on 24.12.2026).

**R-15.29 (Number of parameters).** An `extern` method has at most 24 parameters in C (V-15.20): a `byte[]` counts two, a `Func` two, an `own Func` three, every other parameter one. More is an error at the declaration. The same limit applies to a callback (R-15.24), whose context counts as well.

**R-15.7 (string as parameter).** C receives a read-only view of the string in UTF-8 with a terminating null byte. It is valid only for the duration of the call; C must neither change it nor use it afterwards. It is not specified whether the implementation makes a copy for it. If the string contains the character U+0000, that is a program error (`NativeError`, V-15.9) before C is called.

**R-15.8 (string as return value).** Cres reads the returned pointer up to the first null byte and copies the content into a new string (V-15.4). Invalid UTF-8 is a program error (`NativeError`). `NULL` yields `null` for `string?` and is a program error (`NativeError`) for `string`.

**R-15.9 (byte[]).** A parameter `byte[]` is borrowed read-only for the duration of the call, `mut byte[]` mutably (Chapter 5); C receives a pointer and the number of elements (V-15.3). Through `mut byte[]`, C may change the elements but not the length. With length 0 the pointer may be anything, including `NULL`. What C has written into a `mut byte[]` is in it after the call, even if the call ends with a program error (R-15.28) and only `finally` blocks and destructors still read it (added on 24.12.2026).

**R-15.10 (Handles).** A handle type exists only as an `own` value; `shared H`, `weak H` and `copy` of a handle are errors. A parameter `H` borrows the handle read-only, `mut H` mutably, both only for the duration of the call. A parameter `own H` moves the handle to C: Cres no longer releases it. A return value `own H` belongs to Cres; `NULL` is a program error (`NativeError`) there, and becomes `null` for `own H?`. When Cres releases a handle (Chapter 5, R-12.11), it calls the release function from R-15.5 exactly once. This is a C call as well: Cres flushes its output before it, and inside it C may call callbacks and release them with `release`, as in a call of an `extern` method (R-15.27, R-15.28; added on 24.12.2026).

## 3. Calls

**R-15.11 (Sequence).** A call of a method of an `extern` class proceeds as follows:
1. The arguments are evaluated as for every call (R-8.2).
2. They are converted according to R-15.6 to R-15.10; if that fails, the program ends with `NativeError` and C is not called. Handles and callbacks that were to be passed with `own` have then not gone to C: Cres releases them during cleanup, the last argument first. The same holds if the optional library is missing (R-15.22) (added on 24.12.2026).
3. Standard output and standard error are flushed (V-15.6).
4. The C function is called.
5. The result is converted (R-15.8, R-15.10); then all borrows of the call end, and the views from R-15.7 become invalid.

A C function throws no exceptions, not even those of C++ (R-15.31); it reports errors through its return value, which Cres code checks and turns into an exception where needed.

Cres flushes only its own buffers. If a C function itself writes to standard output or standard error, it flushes its buffers (`fflush`) before it returns or calls a callback; otherwise it is not defined when its output appears. A shared library can have a C runtime of its own, with its own buffers, that Cres cannot reach (added on 24.12.2026).

**R-15.12 (Loading).** All libraries named by `extern` classes and handle types of a program are loaded before `main`, and every declared symbol is resolved (V-15.5), even if the program never calls it. If a library or symbol is missing, release mode reports it when building; debug mode ends the program before `main` with `NativeError` and exit code 2. Optional libraries are exempt (R-15.22); a library with `files` (R-15.21) is loaded at start in both modes and is not linked when building.

## 4. Safety boundary

**R-15.13 (native).** Only a project with `native: true` in its `cres.yaml` may declare `extern` classes and handle types; otherwise every such declaration is an error. This applies to programs and libraries alike.

**R-15.14 (Permission).** A library brings C code if it is `native: true` or depends on a library that brings C code (V-15.8). Every dependency on such a library needs `allowNative: true` in the `cres.yaml` of the depending project, local and from the registry alike:

```yaml
dependencies:
  - name: acme.zlib
    version: "1.2"
    allowNative: true
```

A missing permission is an error at this requirement, naming the library that contains the C code. `allowNative: true` on a dependency without C code causes a warning.

**R-15.15 (Visibility).** The output of `project` shows for every library whether it brings C code. In `cres.lock` (R-11.30), every entry of a library with `native: true` has the line `native: true`; since the checksum covers `cres.yaml` (R-11.29), a marking that is added later is detected as well.

**R-15.16 (Guarantees).** The checks of Chapters 4 to 6 apply unchanged to the Cres code of a program, including at calls of `extern` methods. R-12.6 (no undefined behavior) holds for a program with C code only as long as every called C function keeps to its declaration:
- it has the signature that R-15.6 derives from the declaration, and no variable number of arguments;
- it reads and writes only memory it received, and only within the bounds of R-15.9;
- it keeps no pointer to passed strings or arrays beyond the call;
- it frees no memory owned by Cres, and no borrowed handle;
- no C++ exception leaves it; for libraries with C++ sources R-15.31 specifies what happens then;
- it calls Cres code only through callbacks according to R-15.24 to R-15.28 and starts no threads that touch Cres values after the call;
- it calls a borrowed callback only until the end of the call, an owned one only until its `release`, and `release` exactly once (R-15.25, R-15.26).

For a program that uses `cres.native` (R-15.18), R-12.6 likewise holds only as long as no two threads ever use the content of a `Parcel` at the same time (R-13.94) and every call of `Native` names an address, a signature and arguments that fit the called function or method (R-13.95).

If a program or its C code violates one of these conditions, the specification does not define the behavior of the program. Checking these conditions is not the compiler's task; that is why every place where they must hold has to be explicitly permitted according to R-15.13 and R-15.14.

Calls of C are not locked against each other: if a program calls functions of a library from several threads at the same time (R-16.23), the library must allow that. If it does not, the program ensures that only one thread at a time calls it, for example with a `Mutex` that owns the handle (R-16.38) (added on 24.12.2026).

**R-15.18 (cres.native).** The package `cres.native` of the standard library (R-13.94, R-13.95, R-13.97) bypasses the checks of the language: it carries values across thread boundaries unchecked and calls C functions and built-in methods by name. It therefore belongs to the C side of this boundary: only a project with `native: true` may use a type of `cres.native`; in any other project the `using` or the qualified name is an error. R-15.14 applies to libraries that use it as to any library with `native: true`.

## 5. Building and running

**R-15.17 (Both modes).** C calls behave the same in debug and release mode (R-12.5 with the addition from V-15.5). How an implementation connects the library is up to it (made precise on 24.12.2026): `crescc` generates prototypes and direct calls and links the library when building; the interpreter `cresi` loads it at run time and calls through `Native::callC` (R-13.95, Tools T-4.4); the interpreter of `cresc` loads it at run time and calls through `libffi`. How the built program finds the library at run time (search path, copy next to the program) is up to the implementation, as long as R-15.4 holds. Besides the executable file, a built program needs only the shared libraries it uses: one built from sources is next to it (R-15.20), a prebuilt one it finds by R-15.4. It does not need the build cache, and a later build into another folder does not change it (added on 24.12.2026).

## 6. Libraries in cres.yaml

**R-15.19 (nativeLibraries).** A project with `native: true` can describe C libraries in its `cres.yaml` under `nativeLibraries` (V-15.10, V-15.13). Every entry of the list has a `name`, the name from `extern("…")` (R-15.4), and applies to the `extern` classes and handle types of the project itself. If two projects of a program each have an entry with the same name, or only one of them has it, these are two libraries: every call goes to the library of the project that declares the method. An entry with `sources` names a library that the compiler builds (R-15.20), an entry without `sources` a prebuilt library (R-15.21, R-15.22). A library without an entry is a prebuilt library according to R-15.4 and R-15.12.

| Key | Meaning | allowed |
|---|---|---|
| `name` | name of the library as in `extern("…")` | always, required |
| `sources` | C and C++ files (R-15.30), relative to the project directory | – |
| `cppStandard` | standard of the C++ sources: `17`, `20` or `latest` (R-15.30) | only with a C++ source |
| `include` | folders in which the compiler looks for header files (R-15.32) | only with `sources` |
| `defines` | macros of the form `NAME` or `NAME=VALUE` | only with `sources` |
| `libs` | libraries to link against | only with `sources` |
| `libPaths` | folders in which the linker looks first for the libraries from `libs` (R-15.32) | only with `sources` |
| `binPaths` | folders with DLLs that the library needs at run time (R-15.32) | only with `sources` |
| `shared` | `true`: the library becomes a shared library of its own (R-15.20) | only with `sources` |
| `dynamicRuntime` | `true`: on Windows with the dynamic runtime (R-15.33) | only with `shared: true` |
| `files` | file names that are tried instead of the name from R-15.4 | only without `sources` |
| `optional` | `true`: the library may be missing (R-15.22) | only without `sources` |

`include`, `defines`, `libs`, `libPaths`, `binPaths` and `files` also exist per platform, with the suffix `Windows`, `Linux` or `Macos` (`definesWindows`, `libsLinux`, `filesMacos`); the entries of the current platform are added to the general ones.

Errors are: `nativeLibraries` without `native: true`; an entry without `name`; an unknown key (R-11.13); two entries with the same name; a source or a folder from `include`, `libPaths` or `binPaths` outside the project directory, except by R-15.32; the project directory itself in `libPaths` or `binPaths`; a source that does not exist; the same source twice; an empty list `sources`; `sources` together with `optional` or `files`; a key without `sources` that needs `sources` according to the table. An entry whose name occurs in no `extern` declaration of the project causes a warning.

```yaml
native: true
nativeLibraries:
  - name: demo
    sources: [native/demo.c, native/util.c]
    include: [native/include]
    defines: [DEMO_FAST=1]
    libsLinux: [m]
  - name: mariadb
    optional: true
    filesWindows: [libmariadb.dll]
    filesLinux: [libmariadb.so.3, libmysqlclient.so.21]
```

**R-15.20 (Library built from sources).** The compiler itself compiles a library with `sources`, with the platform's C compiler, as C17 and with optimization (R-15.30 applies to C++), the same in debug and release mode (V-15.11). The C compiler looks for header files in the folder of the source it compiles, in the folders from `include` and in the places of the system. A built program contains the library directly; no file is produced next to the program for it. With `shared: true` a shared library is produced instead. In both modes it is next to the program and belongs to it; from there the program loads it like a prebuilt one. The build cache holds the version that is copied and that the interpreter loads (Tools T-8.4) (added on 24.12.2026). Exactly the functions that the `extern` classes and handle types of the project name for this library are visible to the program; the C code needs no annotation for that. R-15.12 applies unchanged: a declared symbol that the sources do not define is an error when building or before `main`. If the C compiler is missing or reports an error, that is an error when building, in the interpreter an error before `main`; the message names the library and repeats the message of the C compiler. `diagnose`, `fmt` and the language server never call the C compiler.

Two libraries of a program that are both linked directly into the program must not define the same C symbol; the linker reports that as an error. `shared: true` on one of them separates them. A library that is linked directly must not collide with the compiled program either: none of its sources defines, visible from outside, `main`, a name that begins with `rt_`, `rn_` or `cres_` (R-15.3), or a function of the C standard library. What only its own source uses is not visible from outside when it is `static` in C (added on 24.12.2026).

The library consists of its sources, every file in and below a folder that contains a source, and every file in and below the folders from `include`, `libPaths` and `binPaths`, including those of the other platforms. Folders that start with an environment variable (R-15.32) do not belong to it. If the folder of a source or one from `include` is the project directory itself, only the C sources and header files in it count (extensions `c`, `cc`, `cpp`, `cxx`, `h`, `hh`, `hpp`, `hxx`), not its other files and not its subfolders. Files with the extension `.cres` and everything whose name begins with a dot never count. If a source includes a header file from elsewhere, for example with `#include "../other/e.h"`, that file belongs to the library only if `include` names its folder. The files of the library are part of the checksum of the project (R-11.29, V-15.12) and are published with it (R-11.21) (corrected on 24.12.2026).

If one of these files, the entry in `cres.yaml` or the declared symbols change, the library is rebuilt, and also if the value of an environment variable by R-15.32 changes, or of one that the compiler or linker reads itself (V-15.29). An interpreter that does not build by itself rejects a library that does not match its current files: the program ends before `main` with `NativeError` and exit code 2, and the message names the command that builds it (Tools T-4.7). Several runs may build and use the same library at the same time (added on 24.12.2026).

**R-15.21 (File names).** `files` on a prebuilt library names file names without a path that are tried in order instead of the name from R-15.4, in the same places as there (V-15.13); the first file that can be loaded counts. A file name with a path separator is an error. A library with `files` is loaded only at the start of the program in release mode too (R-15.12); if it or one of its symbols is missing, the program ends before `main` with `NativeError` and exit code 2 in both modes.

**R-15.22 (Optional library).** A library with `optional: true` is exempt from R-15.12 (V-15.13, V-15.14): the program also starts if it is missing. It is loaded when the program calls one of its methods for the first time or asks about it with `NativeLibrary` (R-13.97), at most once per program; all symbols that the program declares for it are resolved then. It is available if the file is loaded and no symbol is missing. Calling a method of a library that is not available is a program error (`NativeError`); the message names the library and the reason. A handle of an optional library can only come into being if it is available. In release mode an optional library is not linked when building; both modes behave the same.

```
using cres.native.NativeLibrary;

if (NativeLibrary::isAvailable("mariadb")) {
    connect();
} else {
    Console::error(NativeLibrary::problem("mariadb") ?? "");
}
```

**R-15.30 (C++ sources).** The extension of a source determines the language (V-15.21): `.c` is C; `.cpp`, `.cc` and `.cxx` are C++, regardless of case. Every other extension is an error. A library may mix both languages; R-15.20 applies to both.

`cppStandard` names the standard of the C++ sources (V-15.22): `17`, `20` or `latest`, `17` if absent. `latest` is the newest standard that the C++ compiler offers. What it contains changes with the compiler; a library that others build therefore better names a fixed standard. Another value is an error, and so is `cppStandard` on an entry without a C++ source.

C++ is compiled the same in both modes (V-15.23): exceptions are switched on, and if one is caught inside the library, the destructors of all objects in between run. The macro `__cplusplus` has the value of the chosen standard. Global objects come into being before `main`. The compiler links the standard library of C++ itself; `libs` does not name it. If the C++ compiler is missing, R-15.20 applies as for the C compiler.

Here too only the types from R-15.6 cross the boundary. A function that an `extern` class or a handle type names is declared with `extern "C"` in C++. Its name must not be a keyword of C++; otherwise building fails.

**R-15.31 (C++ exceptions).** No C++ exception may leave a function that an `extern` class or a handle type names (V-15.24). If one nevertheless leaves the function of a library with C++ sources, that is a program error (`NativeError`):
- The message names the function and, if the exception inherits from `std::exception`, its text from `what()`; bytes in it that are not valid UTF-8 appear as `?`. An implementation may cut the text off after 1,000 bytes.
- No `catch` in Cres catches it. The program ends as for every program error (R-9.2, exit code 2); the destructors of C++ and of Cres run.
- This also holds for a release function (R-15.5) and on every thread of Cres.
- If a callback has failed earlier in the same call (R-15.28), its error remains the reported one.

For a prebuilt library R-15.16 applies: what happens when an exception leaves it is not specified. The same holds for an exception on a thread that C++ itself has started; by the rules of C++ the program then ends.

**R-15.32 (Folders of installed packages).** An entry in `include`, `libPaths` and `binPaths` is a folder relative to the project directory and inside it, or it starts with `${NAME}` (V-15.26). It then stands for the value of the environment variable `NAME` and the rest of the entry; `NAME` consists of letters, digits and `_`, the rest is empty or starts with a path separator. `${` in another place and another name are errors.

The variable is read only when the library is built or loaded. If it is not set or empty then, if its value is not an absolute path, or if the folder does not exist, that is an error when building, in the interpreter an error before `main`; the message names the library, the key and the variable. `diagnose`, `fmt`, `lock` and the language server do not read it.

The linker looks first in the folders from `libPaths` for the libraries from `libs` (V-15.27); on Linux and macOS the running program finds them there as well. `binPaths` names folders with DLLs for Windows (V-15.28): if the compiler starts the program (`run`, `test`) or the interpreter executes it, DLLs are looked for there before the folders from `PATH`. A program that you start yourself finds its DLLs in the ways of the system; `build` copies nothing. On other platforms `binPaths` has no effect.

**R-15.33 (Dynamic runtime).** With `dynamicRuntime: true` a library is built on Windows with Microsoft's dynamic runtime (`/MD`) instead of the static one (V-15.25). Prebuilt C++ packages are usually built that way, and the two kinds cannot be linked together. The key needs `shared: true`; without it, it is an error. The Microsoft runtime must then be installed on the target machine. On other platforms the key has no effect.

## 7. Callbacks

**R-15.24 (Function type as parameter).** A parameter of an `extern` method may have the type `Func<P₁, …, Pₙ, R>` (V-15.15); C can then call the function value passed. The types of a callback map as follows:

| Cres | parameter `Pᵢ` of the callback (from C to Cres) | result `R` (from Cres to C) |
|---|---|---|
| integer and floating-point types, `bool`, `byte` | as in R-15.6 | as in R-15.6 |
| `string` | `const char*`; Cres copies up to the first null byte | – |
| `string?` | like `string`; `NULL` becomes `null` | – |
| `byte[]` | `const uint8_t*`, `size_t`; Cres copies the elements | – |
| `void` | – | `void` |

Other types are an error at the declaration, among them handles, classes, function types, `string` as result and parameters with `mut` or `own`. The values the callback receives are copies: they remain valid beyond the callback, and C keeps its memory. `NULL` for a parameter of type `string` and a string that is not valid UTF-8 are program errors (`NativeError`); the callback does not run then. A function type is not a return type of an `extern` method.

**R-15.25 (Borrowed callback).** A parameter `Func<P₁, …, Pₙ, R> f` becomes two parameters in C (V-15.16): the function pointer `R (*)(void* ctx, P₁, …, Pₙ)` and the context `void* ctx`. C passes the context unchanged as the first argument of every call. The function value is borrowed for the duration of the call: C may call the function only until the call of the `extern` method returns, and must not use pointer and context afterwards. The argument is a lambda or an existing function value, as for every parameter of a function type (R-10.16). Methods are not values (Chapter 4); a method is wrapped in a lambda.

```
extern("demo") class Demo {
public:
    static i64 demo_each(byte[] data, Func<byte, bool> visit);
}
```

```c
int64_t demo_each(const uint8_t* data, size_t n, bool (*visit)(void* ctx, uint8_t), void* ctx) {
    int64_t seen = 0;
    for (size_t i = 0; i < n && visit(ctx, data[i]); i++)
        seen++;
    return seen;
}
```

**R-15.26 (Owned callback).** A parameter `own Func<P₁, …, Pₙ, R> f` moves the function value to C (V-15.17) and becomes three parameters: function pointer, context and `void (*release)(void* ctx)`. C may call the function, also in later calls of `extern` methods on the same thread (R-15.27), until it has called `release` with the context; `release` is called exactly once. With `release` Cres releases the function value; the destructors of the captured values run at that moment (R-12.11). C may also call `release` while the callback is running, for example because it unregisters itself or replaces itself with another one: it then runs to its end and keeps using its captured values, and they are released exactly once, as soon as its outermost run returns and before C continues (added on 24.12.2026). A call of the callback after `release` and a second `release` are violations of R-15.16; an implementation that notices them ends the program with `NativeError`.

**R-15.27 (Threads and nesting).** C may call a callback and `release` only on the thread that passed the callback, and only while this thread is inside a call of an `extern` method or of the release function of a handle (R-15.10) (V-15.18). This holds for a borrowed callback (R-15.25) as well as for an owned one (R-15.26). A callback or `release` on another thread is a program error (`NativeError`), whether C itself started the thread or it is a thread of Cres that is inside a call of an `extern` method of its own: the program ends immediately with exit code 2, without the callback running and without destructors running (exception to R-9.14). What a lambda captures therefore need not be transferable (R-16.7): two threads never run the same function value at the same time (made precise on 24.12.2026). Inside the callback the borrows of the surrounding call continue to hold; what this call has lent as `mut`, the lambda cannot capture by the rules of Chapters 5 and 10. A callback may itself call `extern` methods, including ones with callbacks. The output of Cres is flushed before a callback returns to C, as before a C call (R-15.11).

**R-15.28 (Errors in a callback).** The frames of C cannot be unwound (V-15.19). If an exception leaves a callback, that is therefore a program error (`NativeError`) whose message names the class and the message of the exception; no `catch` around the call of the `extern` method catches it. A program error in a callback remains the program error it is. In both cases the callback returns to C with the value 0 of its result type (`false`, `0.0`), further callbacks and `release` of the same program return immediately without Cres code running (what an owned callback has captured is then no longer released), and as soon as the call of the `extern` method returns, the program ends with the program error (R-9.2, exit code 2); the destructors run as for every program error. C must therefore expect a callback to return 0.

## 8. Example

`cres.yaml` of a library that binds zlib:

```yaml
name: acme.zlib
version: 1.0.0
type: library
sources: [src]
native: true
```

`src/acme/zlib/Zlib.cres`:

```
package acme.zlib;

extern("z") class ZlibC {
public:
    static ui32 crc32(ui32 crc, byte[] data);
}

export class Crc32 {
public:
    static ui32 of(byte[] data) {
        return ZlibC::crc32(0, data);
    }
}
```

A program that uses it gives permission (R-15.14):

```yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
dependencies:
  - name: acme.zlib
    version: "1.0"
    allowNative: true
```

### Binding C++

Cres calls functions with the types from R-15.6, not classes, templates or overloads of C++. A bridge therefore stands between the two: a C++ file with functions in `extern "C"`. A C++ object becomes a handle whose release function calls `delete`. This project binds `std::regex`:

`cres.yaml`:

```yaml
name: acme.pattern
version: 1.0.0
type: library
sources: [src]
native: true
nativeLibraries:
  - name: rx
    sources: [native/rx.cpp]
```

`native/rx.cpp`:

```cpp
#include <exception>
#include <regex>
#include <string>

struct Rx {
    std::regex pattern;
    std::string problem;
};

extern "C" Rx* rx_new(const char* pattern) {
    Rx* rx = new Rx();
    try {
        rx->pattern = pattern;
    } catch (const std::exception& e) {
        rx->problem = e.what();
    }
    return rx;
}

extern "C" void rx_free(Rx* rx) { delete rx; }

extern "C" const char* rx_problem(const Rx* rx) {
    return rx->problem.empty() ? nullptr : rx->problem.c_str();
}

extern "C" bool rx_matches(Rx* rx, const char* text) {
    try {
        return std::regex_match(text, rx->pattern);
    } catch (const std::exception& e) {
        rx->problem = e.what();
        return false;
    }
}
```

`src/acme/pattern/Pattern.cres`:

```
package acme.pattern;

extern("rx") handle Rx(rx_free);

extern("rx") class RxC {
public:
    static own Rx rx_new(string pattern);
    static string? rx_problem(Rx rx);
    static bool rx_matches(mut Rx rx, string text);
}

export class PatternError : Exception {
public:
    constructor(string message) : base(message) { }
}

export class Pattern {
private:
    own Rx rx;

    void check() {
        string? problem = RxC::rx_problem(rx);
        if (problem != null) {
            throw new PatternError(problem);
        }
    }

public:
    constructor(string pattern) {
        rx = RxC::rx_new(pattern);
        check();
    }

    bool matches(string text) mut {
        bool found = RxC::rx_matches(mut rx, text);
        check();
        return found;
    }
}
```

Every function in which C++ can throw catches the exception and stores its text; Cres asks for it and throws its own. If the bridge forgets a `catch`, the program ends with `NativeError` and the text of the exception (R-15.31).

The bridge finds an installed package through an environment variable (R-15.32), here a package `vision` in the folder `VISION_DIR`:

```yaml
native: true
nativeLibraries:
  - name: vision
    sources: [native/vision.cpp]
    shared: true
    dynamicRuntime: true
    include: ["${VISION_DIR}/include"]
    libPaths: ["${VISION_DIR}/lib"]
    binPathsWindows: ["${VISION_DIR}/bin"]
    libs: [vision_core]
```

- Which variable a library needs belongs in its description; the name is only in its `cres.yaml`.
- The side that allocated memory always frees it: handles go to the release function of the bridge, Cres copies texts. So the program and the bridge may have different runtimes.
- A shipped program needs the DLLs of the package next to it or in the search path of the target machine; with `dynamicRuntime` on Windows it also needs the Microsoft runtime, and on Linux the shared standard library of C++.
- If a package is renewed under the same path, the build cache does not notice; `crescc cache clean` empties it.

## 9. Changes to other chapters

With this chapter, the following places have changed (entered on 27.11.2026). `Cres.g4` and the parsers of `cresc` and `crescc` followed with the implementation in M10 (27.11.2026).

| Place | Change |
|---|---|
| Outline, Chapter 2 | `extern` in the list of reserved words |
| `Cres.g4` | `externClassDecl` and `externHandleDecl` as type declarations |
| R-9.2 | new kind `NativeError` (V-15.9) |
| R-11.13 | entries `native` and `nativePaths` (V-15.7) |
| R-11.15 | `allowNative` on dependencies |
| R-11.30 | line `native: true` in `cres.lock` |
| R-12.5 | missing library: when building or at start (V-15.5) |
| R-12.6 | reference to the boundary from R-15.16 |

With the rules R-15.19 to R-15.22 and R-15.24 to R-15.29 (M35, entered on 7.12.2026):

| Place | Change |
|---|---|
| R-11.13 | entry `nativeLibraries` (R-15.19) |
| R-11.21, R-11.29 | the C files according to R-15.20 belong to the published sources and to the checksum |
| R-13.95, R-13.97 | `Native::callCb` for callbacks in the interpreter; `NativeLibrary` |
| R-10.16 | lambdas as arguments of `extern` methods |
| R-15.4, R-15.6, R-15.12, R-15.16 | references to libraries built from sources, optional libraries and callbacks |
| Tools | `fmt` writes `extern("…")` without a space; the cache covers the C sources |

With the rules R-15.30 to R-15.33 (M64, entered on 24.12.2026):

| Place | Change |
|---|---|
| R-11.13, R-11.29 | C++ sources and the folders from `libPaths` and `binPaths` |
| R-13.97 | `NativeLibrary` with equal names in several projects |
| R-15.3, R-15.19 | a library with an entry belongs to its project; equal names in two projects are two libraries |
| R-15.11, R-15.16, R-15.20 | C++ exceptions; C++ next to C; what causes a rebuild |
| Tools | `CRES_CXX`; the cache covers C++ sources and the environment of the compilers (T-8.4) |

## 10. Conformance tests

The test programs are in `conformance/ch15_c_interop/`. The tests bring a small C library `native/crestest.c`, which the test run compiles with the platform's C compiler before the tests; the test projects name its folder in `nativePaths`. Tests for R-15.20 bring their C sources in their own folder.

| Rules | Accepted or runtime | Rejected |
|---|---|---|
| R-15.1, R-15.2 | `l01_call_integers` | `n01_extern_with_body`, `n02_extern_field`, `n03_extern_instance`, `n28_extern_base_class`, `n29_shared_extern_class` |
| R-15.3 | `l28_same_symbol_two_libraries`, `l29_symbol_named_like_local`, `l58_symbols_named_like_the_runtime`, `l59_free_function_as_method` | `n04_overloaded_symbol`, `n05_conflicting_signatures`, `n38_c_keyword_as_symbol`, `n39_reserved_symbol`, `n40_main_as_symbol`, `n41_reserved_free_function`, `n43_free_function_other_signature`, `n44_free_function_borrows_handle` |
| R-15.4 | – | `n06_library_name_with_path` |
| R-15.5, R-15.10 | `l02_handle_release`, `l03_handle_to_c`, `l62_free_function_calls_and_releases_callback`; `l57_handle_after_failed_callback`, `l63_callback_fails_in_free_function` (runtime: `NativeError`) | `n07_shared_handle`, `n08_handle_copy` |
| R-15.6 | `l04_floats_and_bool`, `l64_cpp_all_types` | `n09_class_parameter`, `n10_char_parameter`, `n17_function_result`, `n42_own_string_parameter` |
| R-15.7, R-15.8 | `l05_strings`; `l06_null_string`, `l11_invalid_utf8`, `l12_nul_in_string` (runtime: `NativeError`) | – |
| R-15.9 | `l07_byte_arrays`; `l56_bytes_after_failed_callback` (runtime: `NativeError`) | `n11_byte_array_return` |
| R-15.11 | `l08_output_order`; `l54_arguments_of_a_failed_call`, `l55_arguments_for_a_missing_library` (runtime: `NativeError`) | – |
| R-15.12 | `l09_missing_symbol`, `l69_missing_library_beside_file_names` (runtime: exit code 2 in debug mode, build error in release mode) | – |
| R-15.13 | – | `n12_extern_without_native` |
| R-15.14, R-15.15 | `l10_allowed_dependency`, `a01_allow_native_without_c_code` | `n13_not_allowed`, `n14_not_allowed_indirect`, `n30_lock_without_native` |
| R-15.18 | `l13_native_parcel` | `n15_native_package_without_native`, `n47_new_native`, `n48_new_native_library` |
| R-13.94 (24.12.2026) | `a04_parcel_transferable`, `l48_parcel_holds_any_value` (runtime: `NativeError`) | – |
| R-15.19 | `a02_native_library_not_used`, `l39_library_name_in_two_projects`, `l40_library_name_in_two_projects_shared`; `l43_library_name_without_entry` (runtime: `NativeError`) | `n21_source_outside_project`, `n22_built_and_optional`, `n23_native_libraries_without_native`, `n24_library_listed_twice`, `n26_missing_source`, `n27_unknown_library_entry`, `n35_library_directory_outside`, `n49_library_directory_is_project`, `n45_source_listed_twice`, `n46_empty_sources` |
| R-15.20 | `l14_built_from_sources`, `l60_sources_with_the_same_name`, `l61_shared_beside_linked_library`, `l65_cpp_same_class_shared` | – |
| R-15.21 | `l18_file_names`; `l67_file_names_missing`, `l68_file_names_without_symbol` (runtime: `NativeError` in both modes) | `n25_file_name_with_path` |
| R-15.22, R-13.97 | `l15_optional_library`, `l30_optional_library_threads`, `l66_optional_library_in_two_projects`, `l70_library_file_path`; `l16_optional_missing_call`, `l17_optional_missing_symbol` (runtime: `NativeError`) | – |
| R-15.24, R-15.25 | `l19_callback_numbers`, `l20_callback_text`, `l26_callback_bad_text` (runtime: `NativeError`) | `n16_handle_in_callback`, `n19_callback_string_result`, `n20_callback_mut_parameter` |
| R-15.26 | `l22_callback_stored`, `l50_callback_releases_itself`; `l52_destructor_fails_after_release` (runtime: `DestructorError`) | – |
| R-15.27 | `l21_callback_nested`, `l41_callback_in_release`, `l47_callbacks_per_thread`; runtime with `NativeError`: `l25_callback_foreign_thread`, `l44_callback_other_cres_thread` to `l46_callback_lent_other_thread` | – |
| R-15.28 | `l23_callback_exception`, `l24_callback_program_error`, `l42_error_while_thread_in_c`, `l51_callback_throws_after_release`, `l53_release_after_failed_callback` (runtime: exit code 2) | – |
| R-15.29 | `l27_many_parameters` | `n18_too_many_parameters` |
| R-15.30 | `l31_cpp_sources`, `l37_cpp_standard_20`, `l38_cpp_standard_latest`, `l64_cpp_all_types`, `l65_cpp_same_class_shared` | `n31_source_neither_c_nor_cpp`, `n32_unknown_cpp_standard`, `n33_cpp_standard_without_cpp` |
| R-15.31 | `l32_cpp_exception`, `l33_cpp_exception_without_text`, `l34_cpp_exception_in_release`, `l35_cpp_exception_in_thread`, `l36_cpp_exception_through_callback` (runtime: `NativeError`) | – |
| R-15.32 | – | `n36_variable_inside_path`, `n37_variable_name` |
| R-15.33 | – | `n34_dynamic_runtime_not_shared` |

`check.py native` checks folders outside the project (R-15.32) and `dynamicRuntime` (R-15.33) with a small package that it builds itself.

R-15.16 and R-15.17 cannot be checked by individual programs; they are covered by comparing both modes in all runtime tests of this chapter.
