# Cres for Visual Studio Code

Syntax highlighting for `.cres` files and the `crescc` language server: diagnostics while you type, go to definition, hover, the outline of a file and formatting (`crescc fmt`).

## Use it from the repository

Build `crescc` first (see `cres-compiler/README.md`), then install the client library and open this folder in VS Code:

```sh
cd editors/vscode
npm install
code .
```

Press F5 to start a VS Code window with the extension. If `crescc` is not on the `PATH`, set `cres.server.path` to its full path. `crescc lsp` finds the standard library like `crescc build` does; set `cres.server.std` to `cresc/std` if it cannot.

The extension is not published. What the server does, and what it leaves out, is described in [Cres Tools](../../Cres%20Tools.md).
