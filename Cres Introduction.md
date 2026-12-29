# Cres Introduction (Chapter 1)

[Deutsch](Cres%20Introduction.de.md)

This document is Chapter 1 of the language specification; the “Cres Specification Outline” lists all chapters. It describes what Cres is meant for, how the specification is structured, which terms it uses, and what conformance means.

## 1. What is Cres?

Cres is a statically typed, object-oriented language with a simpler syntax close to C, C++, Java, and C#. It has three goals.

1. **Rule out several classes of errors.** A compiled program never accesses freed memory, frees the same allocation twice, dereferences `null`, reads uninitialized values, or uses invalid iterators. Cres uses `own`, `shared`, `weak`, and borrows to manage ownership without lifetime annotations (Chapter 5). It narrows nullable types based on checks (Chapter 6). Index errors, overflow in debug mode, and conflicts involving `shared` objects are checked at runtime and handled as program errors (Chapter 9).
2. **Support short development cycles and fast programs.** An interpreter runs programs without translating them to C; the compiler translates them to native code. Both work in debug mode, which reports more errors at run time, and in release mode. The two modes show the same observable behavior except for a short, fixed list of differences (Chapter 12).
3. **Few surprises.** There is no undefined behavior, no macros, no header files, no implicit copying of objects, and no implicit conversion that changes a value.

## 2. Structure of the specification

| Chapter | Topic | Document |
|---|---|---|
| 1 | Introduction | “Cres Introduction” (this document) |
| 2 | Lexical structure | “Cres Specification Outline”, Section 2 |
| 3 | Grammar | “Cres Specification Outline”, Section 3, and `cres-grammar/Cres.g4` (normative) |
| 4 | Types | “Cres Types” |
| 5 | Ownership and borrowing | “Cres Ownership Core Calculus” |
| 6 | Null safety | “Cres Null Safety” |
| 7 | Classes, mixins, type parameters | “Cres Classes and Generics” |
| 8 | Statements and expressions | “Cres Statements and Expressions” |
| 9 | Exceptions | “Cres Exceptions” |
| 10 | Lambdas | “Cres Lambdas” |
| 11 | Packages and projects | “Cres Packages and Projects” |
| 12 | Execution model | “Cres Execution Model” |
| 13 | Standard library | “Cres Standard Library” |
| 14 | Conformance tests | “Cres Conformance Tests” |
| 15 | C interop | “Cres C Interop” |
| 16 | Threads | “Cres Threads” |

The decisions on which the chapters are based are recorded with date and status in the document [“Cres Design Decisions”](Cres%20Design%20Decisions.md). Chapter 5 is also implemented as an executable model in [`fr-model/`](fr-model/README.md). The document “Cres Tools” describes the tools (formatter, language server, interpreter, debugger) with the rules `T-x.y`; the “Cres Rule Catalog” splits some long rules into single statements that can be tested.

## 3. Conventions

**R-1.1 (Normative and informative).** Normative are the numbered rules `R-x.y`, the grammar `Cres.g4`, Chapters 2 and 3 (Sections 2 and 3 of the Specification Outline), and the tables that a rule refers to. Examples, reasons, overview tables and notes are informative. The specification exists in German and in English, and both versions say the same. If they differ, that is an error in the specification; until it is corrected, the German version applies.

**R-1.2 (Rule numbers).** Every normative rule has a number `R-<chapter>.<running number>`. Numbers are not reused; if a rule is dropped, its number stays unused.

**R-1.3 (Notation).** Syntax is given in ANTLR4 notation (`:` definition, `|` alternative, `?` optional, `*` any number of times, `+` at least once, `'…'` terminal). Chapter 5 also uses inference rules: the premises are above the line, the conclusion is below it.

## 4. Terms

| Term | Meaning |
|---|---|
| Program | A project of type `executable` with all libraries that it uses |
| Project | A directory with a `cres.yaml` and source folders (Chapter 11) |
| Library | A project of type `library`; its exported types can be used in other projects |
| Package | A group of types whose name corresponds to the directory inside the source folder |
| Implementation | A tool that checks Cres programs and runs them in debug mode, release mode, or both |
| Debug mode, release mode | The two modes of execution (Chapter 12) |
| Error | A violation of a rule that the implementation reports before execution; the program is not compiled |
| Warning | A message that the specification requires but that does not prevent compilation (Chapter 8, R-8.1) |
| Exception | A catchable object thrown at run time (Chapter 9) |
| Program error | A violation detected at run time (index, overflow in debug mode, `fail` …) that cannot be caught and ends the program after cleanup (Chapter 9) |
| Ownership, borrow, loan | Who releases an object, who uses it temporarily, and which accesses are blocked meanwhile (Chapter 5) |
| Observable behavior | Output, written files, input that was read, the exit code, and whether the program ends (Chapter 12, R-12.4) |

## 5. Conformance

**R-1.4 (Conforming program).** A program is conforming if it does not violate any rule of the specification. For a conforming program, the specification defines the observable behavior, except for the permitted differences between the modes (R-12.5); with several threads, several behaviors may be allowed (R-12.6; made precise on 28.12.2026).

**R-1.5 (Conforming implementation).** An implementation is conforming if it
- compiles every conforming program and runs it with the specified behavior,
- rejects every non-conforming program with at least one error and names the rule number; if the program violates Chapter 2 or 3, `[Syntax]` stands there instead of a rule number,
- reports the required warnings, and
- works in debug mode and in release mode (Chapter 12, R-12.1) and passes the conformance test suite in both (Chapter 14, R-14.7).

By this, an implementation with only one mode is not conforming; R-14.7 defines what it may say of itself (made precise on 28.12.2026).

If a file violates Chapter 2 or 3 or cannot be read (R-11.1), its declarations are missing. The implementation then reports only the syntax errors of all files and the errors of loading the projects (Chapter 11), but not that something is unknown or that `main` is missing (added on 24.12.2026). The language server goes on checking as far as it has a syntax tree despite the error (Tools, T-2.9).

**R-1.6 (Limits of the implementation).** An implementation may have limits (size of memory, depth of calls) but must meet the minimum values from Chapter 12. If a program exceeds a limit, that is a program error and not undefined behavior.

## 6. Status

The chapters describe what applies. When which part was implemented, measurements and open work are in the “Cres Implementation Plan”; the reasons and their dates are in the “Cres Design Decisions”. There are three implementations: the compiler `crescc` and the interpreter `cresi`, both written in Cres, and, independent of them, `cresc` in Rust. The theorems on memory safety from Chapter 5 are proved in Lean (Chapter 5, Section 10).
