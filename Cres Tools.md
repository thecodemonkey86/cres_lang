# Cres Tools

[Deutsch](Cres%20Tools.de.md)

Milestone M20 added four tools for developers to the self-hosting compiler `crescc`:

| Tool | Purpose |
|---|---|
| `crescc fmt [--check] PATH...` | Formats `.cres` files in the style described in section 1 |
| `crescc lsp [--std DIR]` | Language server for editors (Language Server Protocol 3.17 over standard input and output) |
| `crescc build -g`, `crescc run -g` | Debug information that refers to `.cres` lines |
| `editors/vscode` | Extension for Visual Studio Code: syntax highlighting and a client for `crescc lsp` |

The reference interpreter `cresc` has none of these tools. The source code is in `cres-compiler/src/compiler/tools/` (`Formatter.cres`, `LanguageServer.cres`), in `CGen.cres` and `Toolchain.cres` (`-g`), and in `editors/vscode/`.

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

**T-2.2 (Capabilities).** The server announces full text synchronisation, diagnostics, hover, go to definition, document symbols and formatting of a whole document.

**T-2.3 (Diagnostics).** After a change the server waits until no message has arrived for 150 ms, then checks the whole project of the file again: the directory with the nearest `cres.yaml` above the file, otherwise the file alone. It uses the text from the editor for open files, including unsaved changes, and the files on disk for all others. The messages are those of `crescc diagnose`; severity 1 for errors, 2 for warnings; `code` is the rule. A file with a syntax error yields only that error for the file, as `diagnose` does. Files that had messages before and have none now, and open files without messages, receive an empty list.

**T-2.4 (Positions).** Lines and columns are counted from 0, columns in UTF-16 code units. A message covers the name at its position, or one character.

**T-2.5 (Hover and definition).** Hover shows the declaration of the name under the cursor: for a local variable or parameter its type and name, for a field, method, variant or type its declaration; otherwise the type of the expression. Go to definition jumps to the declaration of a type, field, method, variant, local variable or parameter. Both use the last check of the project; a pending change is checked first.

**T-2.6 (Symbols and formatting).** Document symbols list the classes, mixins, enumerations and handles of a file with their fields, methods, constructors, destructors and variants, and `main`; they come from the syntax tree of the current text. Formatting returns one edit that replaces the whole text with the result of `crescc fmt` (no edit if the text is already formatted).

**T-2.7 (Errors).** A message that is not JSON is answered with error -32700, an unknown request with -32601. An exception while answering a request is answered with error -32603 and written to standard error; the server keeps running. `exit` ends the server with code 0 after `shutdown`, otherwise with code 1.

**T-2.8 (Not included).** Completion, renaming, finding references, incremental checking and continuing to parse after a syntax error are not part of M20.

## 3. Debug information

**T-3.1 (Option).** `crescc build -g` and `crescc run -g` generate a `#line` directive with the `.cres` file and line before each statement, and repeat it before every C line of the statement, so that code without a statement of its own is not assigned to a wrong line. After each function the C file applies again. The C compiler runs without optimisation and with debug information: `/Od /Zi` and `/DEBUG` for MSVC (the `.pdb` is written next to the program), `-O0 -g` for gcc and Clang. Without `-g` the generated C is unchanged.

**T-3.2 (Use).** A debugger sets breakpoints in `.cres` files and shows the Cres line, for example `gdb -ex "break prog.cres:6" -ex run ./prog`. Variables appear with the names of the generated C code. CI checks on Linux that gdb stops at a breakpoint in a `.cres` file (`check.py debug`).

## 4. Visual Studio Code

`editors/vscode` contains a TextMate grammar for `.cres` files, the language configuration (comments, brackets) and a client that starts `crescc lsp` (setting `cres.server.path`, default `crescc`; `cres.server.std` for the standard library). The command **Cres: Run File** runs `crescc run` for the file, or for the project when a `cres.yaml` lies above it, in a terminal. The debug type `cres` builds the same target with `crescc build -g` into the temporary directory and hands the program to the debugger of the C/C++ extension (`cppvsdbg` on Windows, otherwise `cppdbg` with gdb or lldb); breakpoints can be set in `.cres` files. On Windows, when `cl` is not on the `PATH` and `CRES_CC` is not set, both take the environment of `vcvars64.bat` from the newest Visual Studio with the C++ tools, found with `vswhere` (settings `cres.msvc.autoDetect`, `cres.msvc.vcvars`). The extension is started from the repository (`npm install`, then F5 in VS Code) and is not published.
