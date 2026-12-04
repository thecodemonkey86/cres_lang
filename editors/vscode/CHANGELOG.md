# Changelog

## 0.1.0

- Language server `crescc lsp`: diagnostics while typing, completion (with automatic `using`), signature help, go to definition and implementation, references, highlighting, renaming, hover, document and workspace symbols, type and call hierarchy, formatting of a document or a range.
- Quick fixes for missing `using` lines, misspelled names, unused call results and unreachable code; organize imports.
- Inlay hints for inferred types, parameter names and moves.
- Semantic highlighting with the ownership modifiers `own`, `shared`, `weak` and `borrowed`.
- Run the current file; debug in the interpreter (`crescc dap`) or natively with the C/C++ debugger.
- A message with a link to the setting when `crescc` cannot be found.
