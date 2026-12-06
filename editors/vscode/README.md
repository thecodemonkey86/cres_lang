# Cres for Visual Studio Code

Language support for [Cres](https://github.com/thecodemonkey86/cres_lang), a language with ownership (`own`, `shared`, `weak`, borrowed values) that compiles to C. The extension starts the language server of the self-hosted compiler `crescc` and runs and debugs Cres programs.

## Features

- **Diagnostics while you type**, also after a syntax error; a change inside a method body is checked in milliseconds.
- **Completion** of names, members and types. Types of other packages are offered too; choosing one adds the `using` line.
- **Quick fixes**: add a missing `using`, change a misspelled name to a similar one, add `discard` before an unused call result, remove unreachable code or an unreachable `catch`. **Organize imports** removes unused `using` lines and sorts the rest.
- **Inlay hints**: the inferred type after `var x` with its ownership (`: own Foo`), parameter names before literal arguments, and `move` where the value of a variable goes to a new owner, so that the variable cannot be used again.
- **Semantic highlighting** of types, members, parameters and variables, with the modifiers `own`, `shared`, `weak` and `borrowed` for the ownership of a declaration.
- **Navigation**: go to definition and implementation, find references, highlight a name, rename, symbols of the file and of the workspace, type hierarchy and call hierarchy, hover and signature help.
- **Formatting** of a document or a range in the style of `crescc fmt`.
- **Run and debug**: run the current file or project, debug it in the interpreter of `crescc` or natively with the C/C++ debugger.

## Requirements

The extension needs `crescc`, the Cres compiler. Build it from the repository (see `cres-compiler/README.md`) and put it on the `PATH`, or set `cres.server.path` to its full path. If the extension cannot start `crescc`, it says why and offers to open that setting.

`crescc lsp` finds the standard library like `crescc build` does (`CRES_HOME`, or the repository above `crescc`); set `cres.server.std` to the directory `cresc/std` if it cannot.

On Windows, running and native debugging need `cl` from Visual Studio. VS Code need not be started from a developer command prompt: if `cl` is not on the `PATH` and `CRES_CC` is not set, the extension finds the newest Visual Studio with the C++ tools with `vswhere`, runs its `vcvars64.bat` once and passes the environment to `crescc run` and `crescc build -g`. `cres.msvc.vcvars` names another batch file; `cres.msvc.autoDetect: false` turns this off.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `cres.server.path` | `crescc` | Path to `crescc`; the extension starts `crescc lsp`. |
| `cres.server.std` | (empty) | Directory of the standard library. |
| `cres.inlayHints.types` | `true` | Type after `var x`. |
| `cres.inlayHints.parameterNames` | `true` | Parameter names before literal and `new` arguments. |
| `cres.inlayHints.moves` | `true` | `move` where a value goes to a new owner. |
| `cres.msvc.autoDetect` | `true` | Windows: find `vcvars64.bat` with `vswhere`. |
| `cres.msvc.vcvars` | (empty) | Windows: the batch file to use instead. |

Changing a `cres.server` or `cres.inlayHints` setting restarts the language server. **Cres: Restart Language Server** does so by hand.

The ownership modifiers are shown with default styles: `own` bold, `shared` like a support variable, `weak` italic. A theme or `editor.semanticTokenColorCustomizations` can style them differently, for example `"*.borrowed": { "italic": true }`.

## Run and debug

**Cres: Run File** (the run button in the editor title, or Ctrl+F5) saves the file and runs `crescc run` in a terminal. A file inside a project (a directory with `cres.yaml` above it) runs the project.

F5 in a `.cres` file debugs it in the interpreter (`crescc dap`, which starts `cresi` next to `crescc`): breakpoints with conditions, hit counts and log messages, stepping, the call stack of every thread, variables, watches, hover and the debug console. A `launch.json` may contain configurations of type `cres` with `program`, `args`, `cwd`, `env`, `stopAtEntry`, `release` and `input` (a file the program reads as standard input).

With `"native": true` the extension builds the program with `crescc build -g` and starts the debugger of the C/C++ extension (`ms-vscode.cpptools`): `cppvsdbg` on Windows, `cppdbg` with gdb (lldb on macOS) otherwise. Variables then have the names of the generated C code.

## Build the extension from the repository

```sh
cd editors/vscode
npm install
npx @vscode/vsce package
code --install-extension cres-0.1.0.vsix
```

To try changes, open this folder in VS Code and press F5. The CI builds the package with `vsce package` and keeps it as an artifact of each run.

What the language server does, and what it leaves out, is described in the chapter [Cres Tools](https://github.com/thecodemonkey86/cres_lang/blob/master/Cres%20Tools.md) of the specification.
