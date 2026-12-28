# Cres Packages and Projects (Chapter 11)

[Deutsch](Cres%20Packages%20and%20Projects.de.md)

This document is Chapter 11 of the language specification; the “Cres Specification Outline” lists all chapters. It defines how source files and packages are built, what is visible across package and project boundaries, what the project file `cres.yaml` contains, how dependencies and the registry of libraries work, and how conditional compilation works. The lexical form of the directives is in the Outline (Chapter 2), the visibility within classes in Chapter 7.

All decisions are final (see “Cres Design Decisions”, Sections 13, 13a, 13b and 25). Every normative rule has a number `R-11.n`. The conformance tests are in `conformance/ch11_projects/`.

## 1. Source files and packages

**R-11.1 (Source files).** A source file has the extension `.cres` and is encoded in UTF-8; a BOM (U+FEFF) at the beginning is skipped (added on 24.12.2026). It begins with an optional `package` line, followed by `using` lines and type declarations (classes, mixins, enums, `extern` classes and handle types, Chapter 15) and at most one `main` function. There are no header files.

**R-11.2 (Package and directory).** A file in the directory `a/b` relative to a source folder begins with `package a.b;`. A file directly in the source folder has no `package` line and belongs to the **root package** of the project. Libraries have no root package (R-11.18). A subfolder with its own `cres.yaml` is another project; its files do not belong to this one (added on 24.12.2026).

**R-11.3 (Package names).** Package names consist of identifiers separated by `.`; no part may be a keyword (`package my.package;` is an error).

**R-11.4 (Types in files).** A file may contain any number of types, and its name is free; only the directory must match the package. Within a package, type names are unique, also across files.

**R-11.5 (Cycles).** Packages of a project may use each other, also in a circle. The compiler reads all files of a project before it resolves names; the order of the files does not matter.

## 2. Names and using

**R-11.6 (Full names).** Every type has a full name made of the package and the type name (`cres.collections.Map`). A full name may stand wherever a type is expected.

**R-11.7 (using).** `using a.b.C;` makes the type `C` from the package `a.b` available in the file under the name `C`. `using X = a.b.C;` makes it available under the name `X`. `using` always names a type, never a whole package; there are no wildcards such as `using a.b.*;`. A `using` of a type that does not exist or is not visible is an error. `using` applies only in the file in which it stands.

**R-11.8 (Name resolution).** A simple name is looked up in this order; the first match applies (level 7 added on 24.12.2026):
1. local variables and parameters,
2. members of the class and its base classes, including imported mixin methods,
3. type parameters,
4. types of the own package,
5. names from `using` lines of the file,
6. types from `cres.core` (Chapter 13, V-13.1),
7. in a call, the built-in functions `print` (R-13.21), `assert` (R-6.10), `fail` (R-9.19), `same` (R-4.24), `replace` and `take` (Chapter 5, V-3).

If two names match on the same level 5 (two `using` lines with the same name), this is an error as soon as the name is used; if both name the same type, the second line is superfluous but allowed (added on 24.12.2026). A `using` alias that hides a type of the own package is an error. A local variable or a member with the name of a built-in function hides it completely, also with another signature: in a class with a method `void print(i64 n)`, `print("x")` is an error (R-4.22).

## 3. Visibility across project boundaries

**R-11.9 (Within a project).** Every type is visible in the whole own project, in all packages. There is no “package-private”; within classes, the visibility labels apply (Chapter 7, R-7.2).

**R-11.10 (export).** `export` before `class`, `mixin` or `enum`, also before an `extern` class or a handle type (Chapter 15), makes a type usable in other projects. Its `public` members are visible there and, for subclasses, its `protected` members. Members are not exported one by one.

**R-11.11 (Complete interface).** The signatures of the members of an exported type that are visible in other projects (field types, parameter and return types, base class, imported mixins, constraints) use only exported types, types from `cres.*` and built-in types; otherwise this is an error.

**R-11.12 (Direct dependencies only).** A project can use only types from libraries that are listed in its `cres.yaml`. Types from the dependencies of a library are usable only if the project lists these itself. The libraries under `cres` are available without an entry (V-13.1).

## 4. The project file cres.yaml

**R-11.13 (Location and entries).** Every project has a file `cres.yaml` in the project directory with these entries:

| Entry | Required | Meaning |
|---|---|---|
| `name` | yes | name of the project; for libraries in the registry `owner.name` (R-11.17) |
| `version` | yes | version by Semantic Versioning (`1.2.0`) |
| `type` | yes | `executable` or `library` |
| `main` | for `executable` | file with `main`, relative to the project directory |
| `sources` | yes | list of the source folders |
| `dependencies` | no | list of dependencies (R-11.15) |
| `registry` | no | the registry of the libraries: a directory in the file system relative to the project directory (R-11.26) or a URL (R-11.32) |
| `symbols` | no | own symbols for conditional compilation, per mode: `debug: [ … ]`, `release: [ … ]` |
| `native` | no | `true` if the project may declare `extern` classes and handle types (R-15.13); default `false` |
| `nativePaths` | no | list of folders relative to the project directory that are searched first for C libraries (R-15.4) |
| `nativeLibraries` | no | list of the C libraries of the project: sources in C or C++ that the compiler builds along, other file names or optional libraries (R-15.19); only with `native: true` |

Unknown entries are an error, and so is an entry whose value has another form than described here. If the file is missing or is not text in UTF-8, this is an error as well, for a dependency at its entry (R-11.15). The folders in `sources` are different, and none contains another (added on 24.12.2026).

Paths in the file are relative to the project directory; an absolute path is allowed too. The separator is `/`. If two paths name the same directory, it is the same project; on Windows, upper and lower case make no difference here (added on 24.12.2026).

The file uses only the forms of YAML that these entries need. Any other form is an error in its line; it is not read differently than a YAML reader would read it (defined on 24.12.2026):
- The file is UTF-8; a byte order mark at its beginning is skipped. Indentation uses spaces; tabs occur only in comments and between quotes.
- A mapping has one line `key: value` per entry; its keys are written without quotes in the same column, and none occurs twice.
- A list has one line `- value` per element or is written as `[a, b]` in one line. The lines with `-` may begin in the column of their key. An element can be a mapping: `- name: x`, with the further keys below it in the column of `name`.
- A value is written in one line, without quotes, in `'…'` or in `"…"`. In `'…'`, `''` stands for a `'`; in `"…"`, `\"` and `\\` stand for `"` and `\`; there are no other sequences with `\`. A value that contains `: ` or ` #`, ends with `:` or begins with a character that has a meaning of its own in YAML must be in quotes.
- A comment begins with `#` at the start of the line or after a space.

So `{a: b}`, values of several lines (`|`, `>`), anchors, aliases, `!` tags and `---` are not part of it. The same forms apply to `cres.lock` (R-11.30).

**R-11.14 (main).** A project of the type `executable` has exactly one function `i32 main(string[] args)`, in the file that `main` names. A library has no function `main` and no entry `main` (the entry added on 24.12.2026).

**R-11.15 (Dependencies).** A dependency is either local or from the registry:

```yaml
dependencies:
  - name: mathlib            # local
    path: ../mathlib
  - name: acme.json          # from the registry, minimum version
    version: "1.4"
```

A dependency on a library that brings C code additionally needs `allowNative: true` (R-15.14). Each name occurs at most once in the list (added on 24.12.2026).

**R-11.16 (No cycles).** The graph of the dependencies between projects has no cycles; a cycle is an error.

**R-11.17 (Library names).** A library in the registry is called `owner.name`; the owner `cres` is reserved, and in no project may a package be called `cres` or begin with `cres.` (packages added on 24.12.2026). A local library may have any name that contains no keyword; before it is published, it needs a name with an owner.

**R-11.18 (Packages of a library).** All packages of a library begin with its name (`acme.json.parser`). A package belongs to exactly one library: if two libraries of a program contain the same package (possible if the name of one begins with the name of the other, such as `alpha` and `alpha.tools` with the package `alpha.tools`), this is an error. This also applies to the program: it contains no package that belongs to one of its libraries (added on 24.12.2026).

## 5. Versions and registry

**R-11.19 (Resolution).** For each library, the highest minimum version is chosen that is required anywhere in the dependency graph (Minimal Version Selection). Each library exists only in one version per program. If dependencies require different major versions of the same library, this is an error. A local library likewise comes from only one directory: if two entries name the same library with different directories, the second one is the error (added on 24.12.2026).

**R-11.20 (Lock file).** `cres.lock` in the project directory records, for each library, the chosen version and a checksum of its content. If the checksum is not correct when loading, this is an error.

**R-11.21 (Publishing).** Source code is published: `cres.yaml`, the source files and the C files by R-15.20. The registry rejects a version if the exported interface (R-11.10) changes incompatibly compared with the previous version although the major version does not increase, or if new parts are added without a new minor version. R-11.31 defines what belongs to it and what is incompatible. Published versions are immutable; at most, they are marked as withdrawn.

**R-11.22 (Intermediate representation, outlook).** The compiler translates every library from its source code; the registry delivers only source files (R-11.33). It is planned, but not implemented in version 1, that the registry prebuilds an intermediate representation per mode and operating system (the six standard combinations), from which the compiler also generates generic types for new type arguments; with own symbols or if a variant is missing, it still builds itself (marked as an outlook on 24.12.2026).

## 5a. The registry in the file system

A registry is a directory in the file system (Implementation Plan, milestone M9); a server can offer it on the network (Section 5b). R-11.19 to R-11.21 apply to it unchanged; R-11.26 to R-11.31 define what they leave open. Version 1 has no central registry with a fixed address: without `registry` and `CRES_REGISTRY`, a dependency with `version` is an error (R-11.26).

**R-11.26 (Location and layout).** The program, that is the project being compiled, determines which registry applies: the `registry` entry in its `cres.yaml` (a path by R-11.13), otherwise the environment variable `CRES_REGISTRY`. It applies to all dependencies with `version`, including those of libraries; `registry` in a library has no effect. Version `v` of the library `owner.name` lives in the directory `owner.name/v` as a project with `cres.yaml`; `name` and `version` in it must match. A file `owner.name/v.withdrawn` marks the version as withdrawn. A missing registry, library or version is an error at the dependency. Names that begin with `.` are not libraries; `publish` uses them temporarily (R-11.31, added on 24.12.2026).

**R-11.27 (Versions and names).** A version has the form `MAJOR.MINOR.PATCH` of decimal numbers without leading zeros and with at most nine digits; this applies to `version` in every `cres.yaml`. A minimum version in `dependencies` may omit trailing parts: `"1.4"` stands for `1.4.0`, `"1"` for `1.0.0`. Versions are compared part by part as numbers; the major version is the first part. A dependency with `version` names a library `owner.name` of exactly two ASCII identifiers that are not keywords (R-11.17). Upper and lower case count, but two libraries of a registry do not differ only in case, because in some file systems they would have the same directory (added on 24.12.2026). A library in the registry has no dependencies with `path`.

**R-11.28 (Selection).** A requirement (library, minimum version `m`) points to the smallest version `≥ m` that is not withdrawn and has the same major version as `m`. Starting from the requirements of the program and its local dependencies, the requirements of every version reached this way are followed in the order of the entries (breadth-first); a version that a higher one overrides still contributes its requirements. For each library, the highest version reached is selected (R-11.19). A requirement that names a different major version than the first requirement of the same library is the error. A library cannot be included both locally and from the registry, and cycles are an error in the registry too (R-11.16). The types of the selected libraries are visible only through direct entries (R-11.12).

**R-11.29 (Checksum).** The checksum of a library is computed over its directory. `cres.yaml` and every file with the extension `.cres` below it give one line: the SHA-256 checksum of the content as 64 lowercase hex digits, two spaces, the path relative to the directory with `/`, and an LF. Every CR LF in the content counts as LF, so the checksum does not depend on line-ending conversion at checkout. The lines are sorted by path (UTF-8 byte order) and concatenated. The checksum is `sha256:` followed by the SHA-256 checksum of this text. Other files do not count because the compiler does not read them. If the `cres.yaml` of the library has the entry `nativeLibraries`, every C file according to R-15.20 gives a line as well: every source from `sources`, every file in and below a folder that contains a source, and every file in and below the folders from `include`, `libPaths` and `binPaths`, including those of the other platforms; in the project directory itself, only C sources and header files count, and what begins with a dot never counts (corrected on 24.12.2026). Folders that start with an environment variable (R-15.32) do not count. These files are published with the library (R-11.21). Without the entry nothing changes in the checksum. The names of the files are free (R-11.4), but they do not contain `\`, `:` or control characters (added on 24.12.2026).

**R-11.30 (cres.lock).** The lock file lies next to the `cres.yaml` of the program:

```yaml
libraries:
  - name: acme.json
    version: 1.4.0
    checksum: sha256:…
```

The `lock` command (`cresc lock PROJECT`, `crescc lock PROJECT`) selects according to R-11.28 without reading an existing lock file and rewrites it with the entries sorted by name; the same input gives the same file. If an `cres.lock` exists when compiling, each requirement gets the locked version, even if it has been withdrawn since (R-11.21); it must satisfy the minimum version and have the same major version. Errors are then: a requirement without an entry or with an entry that does not satisfy it; an entry that no requirement names; a checksum that does not match the directory (R-11.20); a lock file that does not have this form. Without `cres.lock`, selection follows R-11.28. Lock files of libraries are not read. The entry of a library with `native: true` additionally contains the line `native: true` after `checksum` (R-15.15).

**R-11.31 (Publishing and withdrawing).** `crescc publish [--registry DIR] PROJECT` publishes a library to the given registry, otherwise to the one from the project's `registry`, otherwise to the one from `CRES_REGISTRY`. It requires the type `library`, a name `owner.name`, a valid version, no dependency with `path`, and a check without errors in debug and in release mode, each with the symbols of the operating system on which `publish` runs; it checks nothing for the others (R-11.24). A version that already exists is an error. `cres.yaml`, the source files that the compiler loads and the C files from R-11.29 are copied. `crescc withdraw [--registry DIR] NAME VERSION` creates the marker from R-11.26; the name and the version must be in the registry. Both append their event to the log of the directory (R-11.34).

`publish` compares the exported interface in both modes with the next lower published version. For each exported type it consists of (defined on 24.12.2026):
- its kind, `abstract`, its type parameters with their constraints, its base class and its mixins;
- its `public` and `protected` fields, methods and constructors with types and markers but without the names of the parameters, including the parameterless constructor that a class without its own constructor has (R-7.5);
- the variants of an enum;
- what a subclass or a class with the mixin must bring itself: abstract methods and requirements (R-7.14, R-7.20) and a `copy` (R-7.11);
- the order of the fields if a value can be destructured outside the library (R-5.25), and whether it may go to another thread (R-16.7). A private field or a destructor can change both.

The new version is incompatible if any of this is removed or changes, and if something is added to an existing type that its users must fulfill: a variant (every `switch` without `default`, R-8.24), an abstract method, a requirement, a `copy` or a type parameter. Then the major version must increase. If only other things are added, a new minor version is enough (R-11.21).

`publish` and `withdraw` change a registry one after the other and as a whole: whoever changes it first creates the directory `.lock` in it, which can exist only once; the others wait up to 30 seconds. A version is built completely in a temporary directory and then moved into place; if the log cannot be continued afterwards, the version is removed again. So no reader sees half a version, and every version of the registry is in the log. If `.lock` is left behind after an abort, the message names the directory (added on 24.12.2026).

## 5b. The registry on the network

Milestone M18 makes a registry reachable over HTTP (Implementation Plan, M18). R-11.26 to R-11.31 apply unchanged to the directory a server offers; R-11.32 to R-11.38 settle how a compiler reads it.

**R-11.32 (Address).** `registry` in `cres.yaml` and `CRES_REGISTRY` accept, besides a directory, a URL `https://host[:port][/path]`. `http://` is allowed only for a registry on this machine (`localhost`, `127.0.0.0/8`, `[::1]`). User information, a query, a fragment and any other scheme are errors at the `registry` line, even if no dependency needs the registry (or at the requirement for `CRES_REGISTRY`). Upper and lower case make no difference in the scheme and the host; a trailing `/` and the port that belongs to the scheme are dropped (added on 24.12.2026). Every value with `://` after a scheme of at least two characters is a URL; everything else is a directory. `publish` and `withdraw` work only on a directory; a registry on the network is filled by publishing into the directory its server offers.

**R-11.33 (Protocol).** A registry on the network answers `GET` below `/v1/` of its address:

| Path | Content |
|---|---|
| `/v1/log` | the log (R-11.34) |
| `/v1/NAME/versions` | the published versions, one per line, a withdrawn one followed by ` withdrawn` |
| `/v1/NAME/VERSION/manifest` | the text from R-11.29 whose SHA-256 checksum is the checksum of the version |
| `/v1/NAME/VERSION/files/PATH` | a file listed in the manifest |

Every other path is answered with 404, a request with another method than `GET` or `HEAD` with 405. A compiler reads only the log, the manifest and the files; redirects (301, 302, 303, 307, 308 with `Location`) are followed at most five times and never from `https` to `http` (formerly by reference to R-13.90, now rule H-5 of `creslib.http`, V-13.84). The target satisfies R-11.32: a redirect leads to `http` only on this machine. Any other redirect is an error, like a sixth one (R-11.36). In `PATH`, every character other than `A`–`Z`, `a`–`z`, `0`–`9`, `-`, `.`, `_`, `~` and `/` is written as `%XX` for each byte of its UTF-8 form (added on 24.12.2026).

**R-11.34 (Log).** The log is UTF-8 text with one line per event, each ending in LF, of six fields separated by single spaces: a sequence number starting at 1, `publish` or `withdraw`, the library, the version, the checksum (R-11.29) and the SHA-256 checksum, as 64 lowercase hex digits, of the previous line including its LF (`0` repeated 64 times for the first line). A version is published at most once; a `withdraw` names a published version with its checksum. The log only grows: each new log begins with the previous one. `publish` and `withdraw` on a directory append their line to the file `log` in it (R-11.31); `registry serve` first adds missing lines for versions that are in the directory but not in the log, in order of library and version.

**R-11.35 (Cache).** A compiler keeps what it reads in a cache: the directory in `CRES_CACHE`, otherwise `%LOCALAPPDATA%\cres\cache` on Windows, otherwise `$XDG_CACHE_HOME/cres`, otherwise `~/.cache/cres`. Each registry has a subdirectory whose name consists of two parts with `-` between them: the first 100 characters of its address (R-11.32) with every character other than `A`–`Z`, `a`–`z`, `0`–`9`, `.` and `-` replaced by `_`, and the first 16 hex digits of the SHA-256 checksum of the address, so that two addresses never share a directory (the checksum added on 24.12.2026); it holds the last log as `log` and every loaded version as `NAME/VERSION` with the layout of R-11.26. A version is loaded completely into a temporary directory and only then moved into place; a version whose `cres.yaml` exists in the cache is complete and is not loaded again.

**R-11.36 (Checks).** The compiler loads the log on the first requirement for the registry, at most once per compilation. It is an error, at the requirement, if the log does not have the form of R-11.34, if it does not begin with the cached log (the log has been rewritten), if the manifest does not match the checksum in the log, if a file does not match its line of the manifest, or if the directory of a version does not match the checksum (R-11.20), be it just loaded or already in the cache; the message then names the directory to delete. It is also an error at the requirement if the cache cannot be written; a cached log that cannot be read is loaded again (added on 24.12.2026). Versions and withdrawals (R-11.28) come from the log; with `cres.lock`, R-11.30 applies with the checksum from the lock file. Further certificate authorities for `https` can be given as a PEM file in `CRES_REGISTRY_TRUST`; verification follows R-13.82 and cannot be switched off.

**R-11.37 (Offline).** If the registry cannot be reached (no connection, a TLS error, a status of 500 or above), the compiler uses the cached log; with `cres.lock` and all locked versions in the cache, it does not need the network at all. If neither is there, it is an error at the requirement that names the registry. A redirect that R-11.33 forbids does not mean that the registry cannot be reached: it is always an error (added on 24.12.2026). A status of 404 for `/v1/log` means the address is not a Cres registry.

**R-11.38 (Serving).** `crescc registry serve [--host HOST] [--port PORT] [--cert FILE --key FILE] DIR` offers the directory `DIR` read-only according to R-11.33, by default on `127.0.0.1:8080`, with `--cert` and `--key` (PEM, R-13.81) over HTTPS. Without them, `--host` accepts only this machine (`localhost`, `127.0.0.0/8`, `::1`): no compiler could use it otherwise over `http` (R-11.32, added on 24.12.2026). It prints `Serving DIR at URL` and answers until it is stopped. Eight threads answer requests; a connection that sends nothing within 10 seconds is closed. With HTTPS, the handshake runs while accepting (R-13.83), so a slow client can delay the next connections by at most that time. Files outside the manifest of a version are not served.

## 6. Conditional compilation

**R-11.23 (Directives).** A line whose first character after white space (Chapter 2) is `#` is a directive: `#if B`, `#elif B`, `#else`, `#endif`. There is no white space between `#` and the word, and nothing follows `#else` and `#endif` (made precise on 24.12.2026). The word reaches as far as an identifier: `#if_debug` is an unknown directive, `#if(debug)` is not (made precise on 28.12.2026). Conditions `B` consist of symbols, `true`, `false`, `!`, `&&`, `||` and parentheses; `&&` binds more strongly than `||`. Every other directive, also `#define`, is an error. A line comment may follow a directive (`#if debug // only for testing`).

**R-11.24 (Symbols).** Set are exactly one of `debug` and `release`, exactly one of `windows`, `linux` and `macos`, and the own symbols from `symbols` for the chosen mode. An own symbol is an identifier of ASCII characters, not a keyword and none of those named above; otherwise its line is an error, also in the other mode (added on 24.12.2026). Symbols cannot be defined in the code. A symbol that is not set is false. In a condition `true` is true and `false` is false; every other keyword (Chapter 2) is an error there, even if the result is already certain (`#if true || null`). A name that only resembles a keyword (`_true`, `True`, `if_`) is a symbol (decided on 28.12.2026, F-40).

**R-11.25 (Evaluation).** Directives are evaluated before parsing and line by line, without regard to comments: a line in a block comment that begins with `#` is a directive too (made precise on 24.12.2026). The lines of inactive branches are skipped and checked neither for syntax nor for semantics; only the directives in them must be correct, including their conditions (made precise on 24.12.2026). `#if` and `#endif` must pair up within a file.

## 7. Example

```
hello/
├── cres.yaml
├── cres.lock
└── src/
    ├── main.cres              // root package, contains main
    └── hello/
        └── app/
            └── Greeter.cres   // package hello.app;
```

```yaml
name: hello
version: 0.1.0
type: executable
main: src/main.cres
sources:
  - src
dependencies:
  - name: mathlib
    path: ../mathlib
  - name: acme.json
    version: "1.4"
symbols:
  debug: [TRACE]
  release: []
```

## 8. Conformance tests

The test programs are in `conformance/ch11_projects/`. `cres-grammar/tools/run_tests.py` checks the syntax, `crescc test` and, as a cross-check, `cresc test` check the semantics. Because Chapter 11 is mainly about projects and files, many tests are a folder with several files; the table then gives its name. The tests for the registry (Section 5a) bring their registry along as a folder `registry/`.

| Rules | Accepted | Rejected |
|---|---|---|
| R-11.2, R-11.3, R-11.5 | `a03_packages_and_cycles`, `a06_nested_project_is_left_out` | `n05_package_mismatch`, `n06_keyword_as_package_name` |
| R-11.1; Chapter 1, R-1.5 (24.12.2026) | `l07_byte_order_mark` (runtime) | `n37_syntax_error_in_other_file`, `n38_syntax_error_in_main_file` |
| R-11.4, R-11.7, R-11.8 | `a01_using`, `a07_same_using_twice`, `l05_using_alias_func_slice` and `l06_names_of_built_in_functions` (runtime) | `n01_using_conflict`, `n02_alias_shadowed`, `n32_using_unknown_type`, `n33_type_declared_twice`, `n35_unknown_type_beside_warning`, `n36_method_hides_built_in_function` |
| R-11.10, R-11.11 | `a02_export` | `n03_export_with_internal_type`, `n26_export_internal_mixin`, `n27_export_internal_constraint`, `n34_type_not_exported` |
| R-11.12, R-11.16 to R-11.18 | `a04_library` | `n07_unlisted_dependency`, `n08_dependency_cycle`, `n09_reserved_cres_owner`, `n10_library_wrong_package`, `n31_package_in_two_libraries`, `n64_program_in_reserved_package`, `n65_program_in_package_of_library` |
| R-11.13 | `l08_forms_of_values`, `l09_byte_order_mark_in_project_file` (runtime) | `n11_unknown_entry`, `n30_dependency_unknown_entry`, `n45_entry_twice` to `n60_source_directory_in_another` |
| R-11.15 | – | `n28_local_dependency_wrong_name`, `n29_dependency_path_and_version`, `n62_dependency_twice`, `n63_dependency_without_project_file` |
| R-11.14 | – | `n04_two_main_functions`, `n61_library_with_main_entry` |
| R-11.19, R-11.20, R-11.26, R-11.28 | `l02_registry` (runtime: the highest minimum version wins, with `cres.lock`) | `n14_major_versions`, `n16_no_matching_version`, `n66_library_from_two_directories` |
| R-11.21, R-11.28, R-11.30 | `l03_withdrawn`, `l04_locked_withdrawn` (runtime) | `n18_stale_lock_file`, `n19_unneeded_entry` |
| R-11.20, R-11.29 | `l10_checksum_with_c_files` | `n17_checksum`, `n71_changed_header_below_source` |
| R-11.26 | – | `n15_unknown_library` |
| R-11.27 | – | `n20_incomplete_version`, `n21_path_in_registry` |
| R-11.16 and R-11.12 in the registry | – | `n22_cycle_in_registry`, `n23_direct_dependencies_only` |
| R-11.32 | – | `n24_http_registry_elsewhere`, `n25_registry_url_with_query`, `n70_registry_with_another_scheme` |
| R-11.23 to R-11.25 | `l01_conditional_compilation` (runtime) | `n12_unknown_directive`, `n13_if_without_endif`, `n67_symbol_set_by_compiler`, `n68_symbol_is_keyword`, `n69_symbol_with_hyphen` |
| R-11.23, R-11.24 word of the directive, `true`, `false` and keywords (28.12.2026) | `l11_truth_values_in_conditions.cres` (runtime) | `n72_underscore_after_directive.cres`, `n73_digit_after_directive.cres`, `n74_keyword_in_condition.cres`, `n75_type_name_in_condition.cres`, `n76_letter_outside_ascii_in_condition.cres` |
| R-11.23, R-11.25 whitespace, comments and inactive branches (24.12.2026) | `a05_blanks_around_directives.cres` | `n39_directive_in_block_comment.cres`, `n40_text_after_endif.cres`, `n41_text_after_else.cres`, `n42_blank_after_number_sign.cres`, `n43_directive_in_inactive_branch.cres`, `n44_condition_in_inactive_branch.cres` |

`publish` and `withdraw` (R-11.31) are commands, not programs; `.github/scripts/check.py registry` checks them: publishing with the rules for major and minor versions, immutable versions, withdrawing, a reproducible `cres.lock` with which a withdrawn version still builds, detecting a changed library, the version that each of thirteen changes of the interface needs, both modes, names, ten calls at the same time and an aborted `publish`. `.github/scripts/check.py registry-net` checks R-11.33 to R-11.38 with both compilers as clients: `registry serve` over HTTP and HTTPS, the log with its hash chain and its reconstruction, the cache, concurrent clients, builds without the network, the errors for a rewritten log, a changed file, also in the cache, an untrusted certificate and `http` to another machine, and also file names with umlauts and spaces, C files, redirects and the forms of an address. `.github/scripts/check.py cli` checks project files that are not text and paths that depend on the place of the project.
