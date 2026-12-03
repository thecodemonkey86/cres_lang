# Cres for Visual Studio Code

Syntax highlighting for `.cres` files and the `crescc` language server: diagnostics while you type (also after a syntax error), completion, signature help, go to definition, find references, highlighting of a name, renaming, hover, the outline of a file and formatting (`crescc fmt`). It also runs and debugs Cres programs.

## Use it from the repository

Build `crescc` first (see `cres-compiler/README.md`), then install the client library and open this folder in VS Code:

```sh
cd editors/vscode
npm install
code .
```

Press F5 to start a VS Code window with the extension. If `crescc` is not on the `PATH`, set `cres.server.path` to its full path. `crescc lsp` finds the standard library like `crescc build` does; set `cres.server.std` to `cresc/std` if it cannot.

## Install it

```sh
cd editors/vscode
npm install
npx @vscode/vsce package --skip-license
code --install-extension cres-0.1.0.vsix
```

## Run and debug

**Cres: Run File** (the run button in the editor title, or Ctrl+F5) saves the file and runs `crescc run` in a terminal. A file inside a project (a directory with `cres.yaml` above it) runs the project.

F5 in a `.cres` file debugs it in the interpreter of `crescc`: the extension starts `crescc dap` as the debug adapter. Breakpoints (with conditions, hit counts and log messages), stepping, the call stack of every thread, variables, watches, hover and the debug console work in `.cres` files; expressions are evaluated without changing the program. A `launch.json` may contain configurations of type `cres` with `program`, `args`, `cwd`, `env`, `stopAtEntry`, `release` and `input` (a file the program reads as standard input; without it the input is empty). The output of the program appears in the debug console.

With `"native": true` the extension instead builds the program with `crescc build -g` into the temporary directory (`cres-debug`), shows the compiler output in the **Cres** output channel and starts the debugger of the C/C++ extension (`ms-vscode.cpptools`): `cppvsdbg` on Windows, `cppdbg` with gdb (lldb on macOS) otherwise. Variables then have the names of the generated C code. If `cres.server.std` is set and `CRES_HOME` is not, the commands set `CRES_HOME` to the directory two levels above it.

On Windows `crescc` needs `cl` with the environment of `vcvars64.bat`. VS Code need not be started from a developer command prompt: if `cl` is not on the `PATH` and `CRES_CC` is not set, the extension finds the newest Visual Studio with the C++ tools with `vswhere`, runs its `vcvars64.bat` once and passes the environment to `crescc run` and `crescc build -g`. `cres.msvc.vcvars` names another batch file; `cres.msvc.autoDetect: false` turns this off. The **Cres** output channel shows which file was used.

The extension is not published. What the server does, and what it leaves out, is described in [Cres Tools](../../Cres%20Tools.md).
