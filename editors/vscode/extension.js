// Cres for Visual Studio Code: starts `crescc lsp` as language server (M20),
// runs the current file and debugs it with the C/C++ debugger after `crescc build -g`.
"use strict";

const vscode = require("vscode");
const childProcess = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { LanguageClient, TransportKind } = require("vscode-languageclient/node");

const CPPTOOLS = "ms-vscode.cpptools";

let client;
let output;

function settings() {
  const config = vscode.workspace.getConfiguration("cres");
  return {
    crescc: config.get("server.path") || "crescc",
    std: config.get("server.std") || "",
  };
}

// Environment for crescc build/run: cres.server.std (DIR/cresc/std) gives CRES_HOME = DIR.
function cresEnv(std) {
  const env = Object.assign({}, process.env);
  if (std && !env.CRES_HOME) {
    env.CRES_HOME = path.resolve(std, "..", "..");
  }
  return env;
}

// What to build for a .cres file: the nearest directory above it with cres.yaml, else the file.
function buildTarget(file) {
  let dir = path.dirname(file);
  for (;;) {
    if (fs.existsSync(path.join(dir, "cres.yaml"))) {
      return dir;
    }
    const parent = path.dirname(dir);
    if (parent === dir) {
      return file;
    }
    dir = parent;
  }
}

function stemOf(target) {
  const name = path.basename(target);
  return name.toLowerCase().endsWith(".cres") ? name.slice(0, -5) : name;
}

async function activeCresFile() {
  const editor = vscode.window.activeTextEditor;
  if (!editor || editor.document.languageId !== "cres" || editor.document.uri.scheme !== "file") {
    vscode.window.showErrorMessage("Open a .cres file first.");
    return undefined;
  }
  if (editor.document.isDirty) {
    await editor.document.save();
  }
  return editor.document.uri.fsPath;
}

// Command cres.runFile: `crescc run TARGET` in a terminal (task).
async function runFile(uri) {
  let file = uri && uri.scheme === "file" ? uri.fsPath : undefined;
  if (file) {
    const doc = vscode.workspace.textDocuments.find((d) => d.uri.fsPath === file);
    if (doc && doc.isDirty) {
      await doc.save();
    }
  } else {
    file = await activeCresFile();
  }
  if (!file) {
    return;
  }
  const { crescc, std } = settings();
  const target = buildTarget(file);
  const cwd = fs.statSync(target).isDirectory() ? target : path.dirname(target);
  const task = new vscode.Task(
    { type: "cres", target },
    vscode.TaskScope.Workspace,
    "run " + path.basename(target),
    "cres",
    new vscode.ProcessExecution(crescc, ["run", target], { cwd, env: cresEnv(std) }),
    []
  );
  task.presentationOptions = { reveal: vscode.TaskRevealKind.Always, focus: true, clear: true };
  await vscode.tasks.executeTask(task);
}

// crescc build -g -o EXE TARGET; resolves with the exit code, output goes to the "Cres" channel.
function buildDebug(crescc, std, target, exe, release) {
  const args = ["build", "-g", "-o", exe, target];
  if (release) {
    args.splice(1, 0, "--release");
  }
  output.appendLine("> " + crescc + " " + args.join(" "));
  return new Promise((resolve) => {
    const proc = childProcess.spawn(crescc, args, { env: cresEnv(std), cwd: path.dirname(exe) });
    proc.stdout.on("data", (d) => output.append(d.toString()));
    proc.stderr.on("data", (d) => output.append(d.toString()));
    proc.on("error", (e) => {
      output.appendLine(String(e));
      resolve(-1);
    });
    proc.on("close", (code) => resolve(code === null ? -1 : code));
  });
}

// Debug type "cres": builds with -g and hands over to cppvsdbg (Windows) or cppdbg (gdb/lldb).
const debugProvider = {
  provideDebugConfigurations() {
    return [
      { type: "cres", request: "launch", name: "Debug Cres file", program: "${file}" },
    ];
  },

  async resolveDebugConfiguration(folder, config) {
    if (!config.type && !config.request && !config.name) {
      // F5 without launch.json
      const file = await activeCresFile();
      if (!file) {
        return undefined;
      }
      return { type: "cres", request: "launch", name: "Debug Cres file", program: file };
    }
    return config;
  },

  async resolveDebugConfigurationWithSubstitutedVariables(folder, config) {
    if (!vscode.extensions.getExtension(CPPTOOLS)) {
      const choice = await vscode.window.showErrorMessage(
        "Debugging Cres needs the C/C++ extension (" + CPPTOOLS + ").",
        "Show extension"
      );
      if (choice) {
        vscode.commands.executeCommand("extension.open", CPPTOOLS);
      }
      return undefined;
    }
    let program = config.program;
    if (!program) {
      program = await activeCresFile();
      if (!program) {
        return undefined;
      }
    }
    program = path.resolve(folder ? folder.uri.fsPath : process.cwd(), program);
    for (const doc of vscode.workspace.textDocuments) {
      if (doc.isDirty && doc.languageId === "cres") {
        await doc.save();
      }
    }
    const target = fs.existsSync(program) && fs.statSync(program).isDirectory()
      ? program
      : buildTarget(program);
    const { crescc, std } = settings();
    const outDir = path.join(os.tmpdir(), "cres-debug");
    fs.mkdirSync(outDir, { recursive: true });
    const exe = path.join(outDir, stemOf(target) + (process.platform === "win32" ? ".exe" : ""));

    output.clear();
    const code = await vscode.window.withProgress(
      { location: vscode.ProgressLocation.Window, title: "crescc build -g" },
      () => buildDebug(crescc, std, target, exe, !!config.release)
    );
    if (code !== 0) {
      output.show(true);
      vscode.window.showErrorMessage("crescc build -g failed (exit code " + code + "), see the Cres output.");
      return undefined;
    }

    const cwd = config.cwd ||
      (fs.statSync(target).isDirectory() ? target : path.dirname(target));
    const common = {
      name: config.name || "Debug Cres",
      request: "launch",
      program: exe,
      args: config.args || [],
      cwd,
      stopAtEntry: !!config.stopAtEntry,
      environment: Object.entries(config.env || {}).map(([name, value]) => ({ name, value })),
    };
    if (process.platform === "win32") {
      return Object.assign(common, { type: "cppvsdbg", console: "integratedTerminal" });
    }
    return Object.assign(common, {
      type: "cppdbg",
      MIMode: process.platform === "darwin" ? "lldb" : "gdb",
      externalConsole: false,
    });
  },
};

function activate(context) {
  output = vscode.window.createOutputChannel("Cres");
  context.subscriptions.push(
    output,
    vscode.commands.registerCommand("cres.runFile", runFile),
    vscode.debug.registerDebugConfigurationProvider("cres", debugProvider),
    vscode.debug.registerDebugConfigurationProvider(
      "cres",
      { provideDebugConfigurations: debugProvider.provideDebugConfigurations },
      vscode.DebugConfigurationProviderTriggerKind.Dynamic
    )
  );

  const { crescc, std } = settings();
  const args = ["lsp"];
  if (std) {
    args.push("--std", std);
  }
  const server = { command: crescc, args, transport: TransportKind.stdio };
  client = new LanguageClient("cres", "Cres (crescc lsp)", { run: server, debug: server }, {
    documentSelector: [{ scheme: "file", language: "cres" }],
  });
  context.subscriptions.push(
    vscode.commands.registerCommand("cres.restartServer", () => client.restart())
  );
  return client.start();
}

function deactivate() {
  return client ? client.stop() : undefined;
}

module.exports = { activate, deactivate };
