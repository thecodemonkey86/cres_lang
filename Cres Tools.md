# Cres Tools

[Deutsch](Cres%20Tools.de.md)

Milestone M20 added four tools for developers to the self-hosting compiler `crescc`; milestone M21 added the interpreter and the debugger:

| Tool | Purpose |
|---|---|
| `crescc fmt [--check] PATH...` | Formats `.cres` files in the style described in section 1 |
| `crescc lsp [--std DIR]` | Language server for editors (Language Server Protocol 3.17 over standard input and output) |
| `crescc build -g`, `crescc run -g` | Debug information that refers to `.cres` lines |
| `crescc run --interp`, `crescc test --interp` | Interpreter written in Cres, the debug interpreter of R-12.3 (section 4) |
| `crescc dap [--std DIR]` | Debugger for editors (Debug Adapter Protocol over standard input and output, section 5) |
| `editors/vscode` | Extension for Visual Studio Code: syntax highlighting, a client for `crescc lsp` and debugging through `crescc dap` |

The interpreter `cresc` has none of these tools. The source code is in `cres-compiler/src/compiler/tools/` (`Formatter.cres`, `LanguageServer.cres`), in `CGen.cres` and `Toolchain.cres` (`-g`), in `cres-compiler/src/compiler/interp/` (interpreter and debugger), and in `editors/vscode/`.

## 1. Formatting style

**T-1.1 (Only whitespace).** `crescc fmt` changes only whitespace: indentation, the spaces between the tokens of a line, blank lines and spaces at the end of a line. It keeps the order and text of all tokens, comments and preprocessor lines, and it keeps every line break between two tokens. It does not wrap long lines and does not join short ones.

**T-1.2 (Check after formatting).** The formatter splits the result into tokens again and compares them with the tokens of the input: kind and text of every token, comments and directives included. If they differ, it reports an internal error and leaves the file unchanged. Formatting a formatted file changes nothing.

**T-1.3 (Indentation).** Code is indented with four spaces per level; tabs at the start of a line are replaced. The contents of `{ }`, `( )` and `[ ]` that span several lines are indented by one level from the line with the opening bracket. A line that starts with a closing bracket has the indentation of the line with the matching opening bracket. In a `switch`, `case` and `default` labels have the indentation of the `switch` plus one level, the statements below them one more level. Access labels (`public:`, `private:`, `protected:`) have the indentation of the class.

**T-1.4 (Continuation lines).** A line continues the previous statement when the previous code line ends with a token other than `;`, `{`, `}`, `,` or the colon of a label. A continuation line is indented by one level from the start of the statement; further continuation lines keep that level.

**T-1.5 (Comments).** A comment that stands alone on its lines takes the indentation of the next code line; if that line starts with a closing bracket, one level more (the comment belongs to the block that closes). A comment after code on the same line keeps its distance from the code when it was more than one space (so aligned comments stay aligned), otherwise one space. The inner lines of a block comment are kept as written, without spaces at their ends.

**T-1.6 (Directives).** Lines with `#if`, `#elif`, `#else` and `#endif` start in column 0. The indentation after `#elif` and `#else` continues from the state at `#if`, and after `#endif` from the state at the end of the first branch. A line in an inactive branch that cannot be split into tokens is kept unchanged except for spaces at its end.

**T-1.7 (Blank lines).** Several blank lines in a row become one. A blank line directly after a line that ends with `{` or directly before a line that starts with `}` is removed. The file ends with exactly one line ending; blank lines at its start and end are removed.

**T-1.8 (Spaces in a line).** Between two tokens of a line:

| Case | Space |
|---|---|
| after `(` and `[`, before `)`, `]`, `,` and `;` | none |
| after `,` and `;` (except `;;`, which stays as written) | one |
| around `.`, `?.` and `::` | none |
| around `{` and `}`; `{ }` stays as written | one |
| around `=`, `==`, `!=`, `<=`, `>=`, `&&`, `\|\|`, `??`, compound assignments, `=>`, `/`, `%`, `\|`, `^` | one |
| before `(` after a name, `)`, `]`, `this`, `base`, `constructor`, `destructor`, `copy`, `new` | none |
| before `(` after another keyword (`if (`, `while (`, `catch (`) | one |
| before `[` after a name, `]` or `)` | none |
| between two words (names, keywords, literals) | one |
| around a comment | one |
| all other cases | as written |

Operators whose role depends on the context stay as written: `<` and `>` (comparison or type arguments), `?` and `:` (conditional, nullable type, label), `+`, `-`, `*`, `&`, `!` and `~` (unary or binary). A missing token such as `??=`, which the checker reports, is not separated into `?? =`.

**T-1.9 (Line endings).** A file that contains `\r\n` is written with CRLF, any other file with LF.

**T-1.10 (Command).** `crescc fmt PATH...` formats files and the `.cres` files in directories and their subdirectories in place. With `--check` it changes nothing, prints the path of each file that it would change and exits with code 1 if there is one. A file that cannot be split into tokens (an unterminated block comment) is reported as `error FILE:LINE:COL MESSAGE` and stays unchanged; the exit code is then 1. Formatting does not need a syntactically correct file.

The style applies to `cres-compiler/src` (CI checks it with `crescc fmt --check`). `cresc/std`, the conformance tests and the grammar tests are not reformatted; CI formats copies of them and checks that the syntax tree stays the same (`check.py fmt`).

## 2. Language server

**T-2.1 (Start).** `crescc lsp` speaks the Language Server Protocol over standard input and output (`Content-Length` headers, JSON-RPC 2.0). It finds the standard library like `crescc build`; `--std DIR` names it explicitly. A thread reads the messages with `Console::readLine` and `Console::read` (R-13.21) and passes them to the main thread through a channel.

**T-2.2 (Capabilities).** The server announces full text synchronisation, diagnostics, hover, go to definition, document symbols, formatting of a whole document, completion (also triggered by `.` and `:`), signature help (triggered by `(` and `,`), references, highlighting and rename with a prepare step (M26), and since M29 code actions (kinds `quickfix` and `source.organizeImports`), inlay hints, semantic tokens (`full` and `range`), workspace symbols, go to implementation, type and call hierarchy and formatting of a range.

**T-2.3 (Diagnostics).** After a change the server waits until no message has arrived for 150 ms, then checks the whole project of the file again: the directory with the nearest `cres.yaml` above the file, otherwise the file alone. It uses the text from the editor for open files, including unsaved changes, and the files on disk for all others. The messages are those of `crescc diagnose`; severity 1 for errors, 2 for warnings; `code` is the rule. After a syntax error the server keeps parsing (T-2.9) and reports every syntax error as well as the messages of the check for the rest of the file; messages on lines the recovery repaired are left out. Files that had messages before and have none now, and open files without messages, receive an empty list.

**T-2.4 (Positions).** Lines and columns are counted from 0, columns in UTF-16 code units. A message covers the name at its position, or one character.

**T-2.5 (Hover and definition).** Hover shows the declaration of the name under the cursor: for a local variable or parameter its type and name, for a field, method, variant or type its declaration; otherwise the type of the expression. Go to definition jumps to the declaration of a type, field, method, variant, local variable or parameter. Both use the last check of the project; a pending change is checked first.

**T-2.6 (Symbols and formatting).** Document symbols list the classes, mixins, enumerations and handles of a file with their fields, methods, constructors, destructors and variants, and `main`; they come from the syntax tree of the current text. Formatting returns one edit that replaces the whole text with the result of `crescc fmt` (no edit if the text is already formatted).

**T-2.7 (Errors).** A message that is not JSON is answered with error -32700, an unknown request with -32601. An exception while answering a request is answered with error -32603 and written to standard error; the server keeps running. `exit` ends the server with code 0 after `shutdown`, otherwise with code 1.

**T-2.8 (Not included).** Refactorings (extract method, introduce variable, change signature), renaming files or packages, `semanticTokens/delta`, code lenses, folding and selection ranges, and fixes for ownership and null-checking errors are not part of the language server; changes are always sent as the whole text.

**T-2.9 (Error recovery).** The server parses a file with error recovery. When a statement, a member or a top-level declaration fails, the error is recorded with the same message as in `diagnose` and the unit is read once more leniently: a missing `;`, `)` or `]` at the end of a line or before `}` counts as inserted, a missing name or expression as an error node. If that fails too, the parser resumes at the next line that starts after the error, at the next `;` or balanced block, or before the closing `}`. An end of file before `}` counts as a missing `}`. A file without syntax errors yields the same tree as without recovery; a file with errors yields the same first error as without recovery. Errors of the preprocessor and of the package line end the parsing of the file. `CRES_RECOVER=1 crescc ast` shows the tree with recovery and then one line per error.

**T-2.10 (Incremental check).** The server keeps the syntax trees of the last check and parses again only files whose text changed. If a change touches only the bodies of methods, constructors, destructors and `main` of one file of the project (the shape of the declarations is the same), it checks only the bodies of that file again and keeps the messages and references of the other files. If methods, fields or constructors of classes or mixins of that file are added, removed or changed (and the shape is otherwise the same), it also checks the bodies of every file whose text contains one of the names of these members (for constructors the name of the class; M27). Otherwise it checks the whole project, with the threads of T-7.1. The result is the same as that of a full check; `CRES_LSP_FULL=1` checks fully every time (files whose text is unchanged keep their syntax tree even then, M28).

If the only change since the last check lies inside the body of one member of a class or mixin (a method, constructor, destructor, `copy` or the initializer of a field) and the head of the member stays the same, the server parses only this member again, puts it into the kept syntax tree and checks only it (milestone M28). Declarations, the table of types and the information of all other nodes stay; positions behind the member move by the number of inserted or removed lines. This does not apply when a file was opened or closed since the last check, when the file contains a directive or had a syntax error, or when the member cannot be read on its own; then one of the ways above applies, as it does when a file of the project that is not open in the editor, a `cres.yaml` or the list of files in a source directory changed on disk.

**T-2.11 (Completion).** After `using` the server offers packages and types, after `expression.` the accessible fields and methods of the type of the expression (including inherited ones), after `Type::` the static methods, constructors and variants, otherwise the local variables and parameters visible at that point, the fields and methods of the enclosing class, the types of the file and the keywords. The list is complete (`isIncomplete` is false); the editor filters by the name being typed. Outside `using` lines and member access, types of other packages that the file cannot name yet follow the visible names (those starting with the first letter typed, sorted after them); choosing one adds the `using` line as in T-2.15 (`additionalTextEdits`, M29).

**T-2.12 (Signature help).** Inside the parentheses of a call the server shows the overloads of the called method or constructor, the matching one first; the active parameter is the number of commas before the cursor on the same parenthesis level.

**T-2.13 (References and highlighting).** References return every place in the project that means the same declaration: type, field, method (with the methods of the same name that override it or that it overrides), constructor, variant, local variable or parameter, with the declaration if asked; uses through an alias (`using X = …`) are not included. Highlighting returns the same places within the file.

**T-2.14 (Rename).** Rename changes every place from T-2.13. It is refused (error -32803 with the reason) for a name from the standard library or a dependency, for a new name that is not an identifier or is a keyword, and when the check of the project would give other messages after the rename than before (for example because the new name hides another one or is declared twice). The prepare step returns the range and the old name.

**T-2.15 (Code actions).** For the diagnostics in the requested range the server offers quick fixes (kind `quickfix`, M29), each as a `WorkspaceEdit` of the file:

1. Unknown type (R-11.7, R-11.8): for every type of that name in another package of the project, a dependency or the standard library that the file may use (R-11.9 to R-11.12), "Add `using p.T;`". The line goes among the `using` lines in alphabetical order if they are sorted, otherwise after the last one; without `using` lines after the `package` line, without that at the start of the file. Preferred if it is the only such type.
2. Similar names, "Change to 'x'": for an unknown type, a name that "is not defined here" (R-8.16), a missing field or method (R-7.1) and a missing static method (R-7.27), up to three names with an edit distance of at most 1 (names of up to 4 characters) or 2, nearest first. Candidates are the local variables, parameters, members of the enclosing class and types visible at that point; for members the fields and methods of the type of the receiver (for numbers, characters, strings and arrays their built-in methods); for static methods those of the named type.
3. Unused call result (R-8.13): "Add 'discard'" before the statement, unless the method is `nodiscard` (discarding its result is R-8.15).
4. Unreachable code (R-8.27): "Remove unreachable code" removes the statements from the reported one to the end of the block; for an unreachable `catch` (R-8.27) "Remove unreachable catch" removes that clause.

An action is not offered if the file parses before the edit and would not parse after it. The source action `source.organizeImports` removes the `using` lines whose name the file does not use outside the `using` lines and sorts the rest alphabetically; it yields no edit if nothing changes. The text after it gives the same messages as before.

**T-2.16 (Inlay hints).** For the requested range the server returns (M29): (1) after the name in `var x = …` the inferred type as hover shows it, with `own` before movable class types (R-4.48), for example `: own Foo`; (2) before arguments that are literals (number, string, character, `true`, `false`, `null`) or `new …` the name of the parameter, `name:`, if the chosen method or constructor has more than one parameter; (3) after the name of a local variable or parameter whose declared type owns its value (not `ref`, not a borrowed parameter) the hint `move` where the check records that its value goes to a new owner (chapter 5, section 7), with the name of the variable in the tooltip; a later use without a new assignment is R-5.3. Counted copies of `shared` values and temporaries get no hint. `initializationOptions.inlayHints` with `types`, `parameterNames` and `moves` (each true by default) switches the kinds off. After every check the server sends `workspace/inlayHint/refresh` if the client supports it.

**T-2.17 (Semantic highlighting).** `textDocument/semanticTokens/full` and `…/range` return tokens for the names of a file (M29). Token types: `namespace`, `class`, `interface` (mixin), `enum`, `enumMember` (variant), `type` (handle, `extern` class), `typeParameter`, `parameter`, `variable`, `property` (field), `method`, `function` (`main`). Modifiers: `declaration`, `static`, `readonly` (`const`), `defaultLibrary` (standard library) and for variables, parameters and fields the ownership of the declared type: `own` (a movable type), `shared`, `weak`, `borrowed` (`ref`, the variable of `for`, parameters without `own`); primitive types and strings get none of them. A name has the kind of the declaration that go to definition reaches; parameters, for which the check records no position, are found through the parameter lists of the enclosing methods, constructors, lambdas and `main` (R-8.17 forbids hiding them), and their ownership comes from the written type. After every check the server sends `workspace/semanticTokens/refresh` if the client supports it.

**T-2.18 (Navigation).** `workspace/symbol` lists the types, fields, methods and variants of the project and its dependencies (not of the standard library) whose name contains the query as a subsequence, ignoring case: exact matches first, then those that start with the query, at most 500 (M29). Go to implementation returns for a type every class that has it as a base class or imports it as a mixin, directly or indirectly, and for a method the methods that override or implement it (as in T-2.13). The type hierarchy returns as supertypes the base class and the imported mixins, as subtypes the classes that name the type directly. The call hierarchy is based on the chosen targets of the calls (`RtInfo`): incoming calls of a method or constructor are the methods, constructors, destructors and `main` with a call whose chosen target is it, with the places of the calls; outgoing calls are the chosen targets of the calls in the body. Calls in lambdas count for the enclosing method; calls in field initializers and inside the standard library are not collected. Both directions agree: B is among the outgoing calls of A exactly when A is among the incoming calls of B.

**T-2.19 (Formatting a range).** `textDocument/rangeFormatting` formats the whole document as in T-2.6 and compares the result line by line with the text, ignoring spaces and tabs (longest common subsequence of lines). Lines that correspond are replaced one by one, only within the range; removed lines are removed only within the range; inserted lines are inserted if their place lies in the range or directly after it; other changed blocks are replaced whole if they touch the range. The lines before and after the range stay the same character for character (unless such a block reaches beyond it), and formatting a document range by range gives the same text as formatting it whole. With a syntax error the server returns no edit.

**T-2.20 (On demand).** The requests of T-2.15 to T-2.19 are answered from the last check of the project, like T-2.5; a pending change is checked first. The check collects nothing extra for them: tokens and hints are computed for the requested range from the syntax tree, the table of types and the information of the check; the call edges of the project are collected on the first request of the call hierarchy and kept until the next check.

## 3. Debug information

**T-3.1 (Option).** `crescc build -g` and `crescc run -g` generate a `#line` directive with the `.cres` file and line before each statement, and repeat it before every C line of the statement, so that code without a statement of its own is not assigned to a wrong line. After each function the C file applies again. The C compiler runs without optimisation and with debug information: `/Od /Zi` and `/DEBUG` for MSVC (the `.pdb` is written next to the program), `-O0 -g` for gcc and Clang. Without `-g` the generated C is unchanged.

**T-3.2 (Use).** A debugger sets breakpoints in `.cres` files and shows the Cres line, for example `gdb -ex "break prog.cres:6" -ex run ./prog`. Variables appear with the names of the generated C code. CI checks on Linux that gdb stops at a breakpoint in a `.cres` file (`check.py debug`).

## 4. Interpreter

**T-4.1 (Command).** `crescc run --interp [--release] [--check-invariants] PATH [-- ARGS…]` checks the program and executes it in the interpreter of `crescc`; no C compiler is needed. With errors of the check it prints them like `diagnose` and exits with code 1; otherwise the exit code is that of the program (R-12.9). `crescc test --interp` runs the runtime tests of the conformance suite through the interpreter, each test in a process of its own.

**T-4.2 (Reference).** Since M21 this interpreter is the debug interpreter of R-12.3. Since M22 it translates the checked syntax tree with the information of the check into bytecode and executes it in one runtime that `run --interp`, `test --interp` and `dap` share (`cres-compiler/src/compiler/interp/`); `cresc` remains the independent cross-check. It covers statements and expressions, ownership with deterministic release, exceptions, program errors with stack trace, and numbers in debug and release semantics (R-12.5). Classes of the standard library written in Cres are interpreted. Built-in methods are executed by the runtime of `crescc`, so that messages and formats are those of programs built with `crescc build`: collections, text and files directly in the interpreter, processes, sockets and TLS through `Native::invoke` (R-13.95).

**T-4.3 (Threads).** Every Cres thread is a thread of the host with an interpreter of its own. Only one of them runs Cres code at a time: a keeper thread hands out the lock of the interpreter in the order of the requests. A thread gives it up while it waits (`join`, channels, `sleep`, input, sockets, processes, C calls) and regularly at the cancellation points (R-16.6, R-16.23). Deadlocks are detected as in R-16.19.

**T-4.4 (C calls).** The libraries of a program are loaded before `main` and every declared symbol is resolved (R-15.12). A call converts the arguments as in R-15.6 to R-15.10 and goes through `Native::callC` (R-13.95) without libffi. This works on x64 Windows, System V x64 and AArch64 Linux, with at most twelve argument positions (a `byte[]` takes two); elsewhere a call is a `NativeError`.

**T-4.5 (Invariants).** `--check-invariants` checks the invariants I-1, I-2, I-4 and I-5 of Chapter 5 after every top-level statement of `main` and reports objects that are still alive at the end of a program without `shared`; a violation is an internal error with exit code 3. Programs that use `cres.sync` are not checked.

**T-4.6 (Limits).** The interpreter allows 12,000 nested calls (R-12.10 guarantees 10,000; `Native::callDepth` raises the limit). Of `cres.native`, an interpreted program can use `Parcel` and `Native::callDepth`. The interpreter is slower than `cresc`; the measured factor is recorded in the Implementation Plan (M21).

## 5. Debugger

**T-5.1 (Start).** `crescc dap [--std DIR]` is a debug adapter: it speaks the Debug Adapter Protocol over standard input and output (`Content-Length` headers) and runs the program in the interpreter (T-4). `launch` takes `program` (a `.cres` file or a project directory), `args`, `release`, `stopOnEntry` and `input`. The program is checked first; errors of the check arrive as output, and the program ends with exit code 1.

**T-5.2 (Output and input).** What the program writes arrives as `output` events with the category `stdout` or `stderr`; log messages and messages of the debugger have the category `console`. Standard input of the adapter belongs to the protocol: the program reads the contents of the file `input`, or an empty input. A child process that inherits the streams (`Process::call`) and a C library that writes to standard output disturb the protocol.

**T-5.3 (Breakpoints).** A line breakpoint stops before the first statement that is executed at its line, every time that statement runs; further statements of the same line do not stop again. With `condition` it stops only when the expression is `true` (an error in the condition stops and is reported). With `hitCondition` N it stops only at the N-th hit. With `logMessage` it does not stop but prints the message, with every `{expression}` replaced by its value. Exception filters: `all` stops when an exception is thrown, `uncaught` (default) when no `try` statement of the thread that is being executed has a matching `catch`, `errors` (default) at a program error before unwinding.

**T-5.4 (Evaluation).** An expression (`evaluate` for watch, hover and the debug console, conditions and log messages) is evaluated in a stopped frame without changing the program. It is parsed and checked like the body of a method whose parameters are the variables of the frame, borrowed for reading, with the type their value has at run time; `this` is borrowed for reading as well. Fields, indexing, operators, `new`, static calls and calls of methods that are not `mut` are evaluated. An assignment, a `mut` call and moving a variable are rejected with the rule of the check, a name that is unknown or moved likewise; assignments and `++`/`--` are never evaluated. The evaluation runs in the stopped thread, without breakpoints, for at most two seconds (`Timeout`). An exception or a program error during evaluation becomes the answer and leaves the program as it was. Effects through `shared` objects, static fields and input and output remain, as in other debuggers. Values created by an evaluation live until the program continues.

**T-5.5 (Stepping and threads).** `stepIn` stops at the next statement, `next` at the next statement of the same or an outer call, `stepOut` after returning from the current call; `continue` and `pause` as usual, `pause` taking effect at the next statement of any thread. When one thread stops, all stop: the stopped thread holds the lock of the interpreter (T-4.3). `threads` lists `main` and the running threads. For a thread that is waiting, the stack shows the state at which it last gave up the lock.

**T-5.6 (Variables).** A frame has one scope `Locals` with `this` and the visible variables, innermost first. Strings appear quoted, objects with their class, vectors with their length; objects, vectors, tuples and enum values with data can be expanded. A moved variable shows `moved`.

**T-5.7 (End).** When the program ends, the adapter sends `exited` with the exit code and `terminated`. `disconnect` and `terminate` unwind a running program and end the adapter with exit code 0.

**T-5.8 (Not included).** `setVariable`, function and data breakpoints, changing code while stopped, interactive standard input (`runInTerminal`), and evaluating Cres expressions in natively built programs are not part of M21. CI replays sessions against `crescc dap` (`check.py dap`).

## 6. Visual Studio Code

`editors/vscode` contains a TextMate grammar for `.cres` files, the language configuration (comments, brackets) and a client that starts `crescc lsp` (setting `cres.server.path`, default `crescc`; `cres.server.std` for the standard library). The command **Cres: Run File** runs `crescc run` for the file, or for the project when a `cres.yaml` lies above it, in a terminal. The debug type `cres` starts `crescc dap` (section 5) for the same target: breakpoints with conditions and log messages, watches, hover and the debug console work in `.cres` files, and `input` names a file for the standard input of the program. With `"native": true` in the configuration the extension instead builds with `crescc build -g` into the temporary directory and hands the program to the debugger of the C/C++ extension (`cppvsdbg` on Windows, otherwise `cppdbg` with gdb or lldb). On Windows, when `cl` is not on the `PATH` and `CRES_CC` is not set, both take the environment of `vcvars64.bat` from the newest Visual Studio with the C++ tools, found with `vswhere` (settings `cres.msvc.autoDetect`, `cres.msvc.vcvars`). The client passes the settings `cres.inlayHints.types`, `.parameterNames` and `.moves` to the server (T-2.16) and restarts it when a `cres.server` or `cres.inlayHints` setting changes. If `crescc` cannot be found or started, a message gives the reason and offers to open the setting `cres.server.path`. The ownership modifiers of T-2.17 are declared to VS Code and mapped to default styles (`semanticTokenScopes`: `own` bold, `shared` like a support variable, `weak` italic).

The extension is ready for publishing (M29): `package.json` with repository, icon, categories and keywords, a `README.md` for the Marketplace with the features and how to set up `crescc`, `CHANGELOG.md`, `LICENSE` and `.vscodeignore`. The CI builds the package with `vsce package` and keeps it as an artifact; no package is checked in. Publishing on the Marketplace or Open VSX is a decision of the project; until then the extension is installed from such a package or started from the repository (`npm install`, then F5 in VS Code).

## 7. Parallel checking

**T-7.1 (Threads).** `crescc` checks the bodies of methods, constructors, destructors, field initializers and `main` on several threads (milestone M27). A class or mixin is one unit, and so is the body of `main` of a file. `CRES_JOBS=N` sets the number of threads; by default it is the number of processor cores, at most 8. With `CRES_JOBS=1` the units are checked one after the other in one thread. Each thread builds the declarations of the program for itself and checks units until none is left, the largest first.

**T-7.2 (Same result).** Messages and their order, the information of the check for code generation and the interpreter, the generated C code and the results of `crescc test` do not depend on the number of threads or on which thread checks which unit. The results of the units are combined in the order in which one thread checks them; a type that a unit creates gets its number in the shared table of types when it is combined. `check.py jobs` compares `diagnose` (with and without errors), `c --release` and `crescc test --check-only` with `CRES_JOBS=1`, 2 and 8.

**T-7.3 (Generating C code on threads).** `crescc c`, `build`, `run` and `test` generate the C code of the live classes and of `main` on the threads of T-7.1 (milestone M28). A class is one unit, and so is `main` of a file; each thread builds the declarations for itself and generates units until none is left, the largest first. The texts of the units are joined in the order in which one thread generates them; specializations of generic methods, dispatchers for virtual calls and the tables follow in one thread. T-7.2 holds for the generated C code: string literals are named after their unit, signatures of native lambdas after their content, and C symbols and signatures are declared once after the prototypes.
