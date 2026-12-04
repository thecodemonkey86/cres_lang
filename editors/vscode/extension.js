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
    msvcAuto: config.get("msvc.autoDetect", true),
    vcvars: config.get("msvc.vcvars") || "",
  };
}

// Value of an environment variable, ignoring case of the name (Windows: "Path").
function envKey(env, name) {
  return Object.keys(env).find((k) => k.toUpperCase() === name.toUpperCase());
}

// Is cl.exe in one of the directories of PATH?
function clOnPath(env) {
  const key = envKey(env, "PATH");
  if (!key) {
    return false;
  }
  return env[key].split(";").some((dir) => dir && fs.existsSync(path.join(dir, "cl.exe")));
}

function execText(file, args, options) {
  return new Promise((resolve, reject) => {
    childProcess.execFile(file, args, Object.assign({ maxBuffer: 16 * 1024 * 1024 }, options),
      (err, stdout, stderr) => (err ? reject(new Error(String(stderr || err.message).trim())) : resolve(stdout)));
  });
}

// vcvars64.bat of the newest Visual Studio with the C++ tools (vswhere), or undefined.
async function findVcvars() {
  const base = process.env["ProgramFiles(x86)"] || process.env.ProgramFiles || "C:\\Program Files (x86)";
  const vswhere = path.join(base, "Microsoft Visual Studio", "Installer", "vswhere.exe");
  if (!fs.existsSync(vswhere)) {
    output.appendLine("vswhere not found: " + vswhere);
    return undefined;
  }
  const out = await execText(vswhere, ["-latest", "-products", "*", "-requires",
    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"]);
  const install = out.split(/\r?\n/).map((l) => l.trim()).find((l) => l);
  if (!install) {
    output.appendLine("vswhere found no Visual Studio with the C++ tools (VC.Tools.x86.x64).");
    return undefined;
  }
  const vcvars = path.join(install, "VC", "Auxiliary", "Build", "vcvars64.bat");
  return fs.existsSync(vcvars) ? vcvars : undefined;
}

// Runs vcvars64.bat in cmd and returns the resulting environment.
async function vcvarsEnv(vcvars) {
  const command = "\"chcp 65001 >nul & call \"" + vcvars + "\" >nul && set\"";
  const out = await execText(process.env.ComSpec || "cmd.exe", ["/d", "/s", "/c", command],
    { windowsVerbatimArguments: true });
  const env = {};
  for (const line of out.split(/\r?\n/)) {
    const i = line.indexOf("=");
    if (i > 0) {
      env[line.slice(0, i)] = line.slice(i + 1);
    }
  }
  if (!clOnPath(env)) {
    throw new Error(vcvars + " did not put cl.exe on the PATH");
  }
  return env;
}

let msvcCache; // { key, promise }

// Windows: environment with cl, INCLUDE and LIB from vcvars64.bat, unless cl is already on
// the PATH, CRES_CC is set or cres.msvc.autoDetect is off. Computed once per setting.
function msvcEnv(s) {
  if (process.platform !== "win32" || !s.msvcAuto || process.env.CRES_CC || clOnPath(process.env)) {
    return Promise.resolve(undefined);
  }
  const key = s.vcvars;
  if (!msvcCache || msvcCache.key !== key) {
    const promise = (async () => {
      const vcvars = s.vcvars || (await findVcvars());
      if (!vcvars) {
        output.appendLine("No vcvars64.bat found; crescc uses the environment of VS Code.");
        return undefined;
      }
      output.appendLine("MSVC environment from " + vcvars);
      return vcvarsEnv(vcvars);
    })().catch((e) => {
      output.appendLine("MSVC environment: " + e.message);
      msvcCache = undefined; // try again next time
      return undefined;
    });
    msvcCache = { key, promise };
  }
  return msvcCache.promise;
}

// Environment for crescc build/run: MSVC (see msvcEnv), and cres.server.std (DIR/cresc/std)
// gives CRES_HOME = DIR.
async function cresEnv(s) {
  const env = (await msvcEnv(s)) || Object.assign({}, process.env);
  if (s.std && !envKey(env, "CRES_HOME")) {
    env.CRES_HOME = path.resolve(s.std, "..", "..");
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
  const s = settings();
  const target = buildTarget(file);
  const cwd = fs.statSync(target).isDirectory() ? target : path.dirname(target);
  const task = new vscode.Task(
    { type: "cres", target },
    vscode.TaskScope.Workspace,
    "run " + path.basename(target),
    "cres",
    new vscode.ProcessExecution(s.crescc, ["run", target], { cwd, env: await cresEnv(s) }),
    []
  );
  task.presentationOptions = { reveal: vscode.TaskRevealKind.Always, focus: true, clear: true };
  await vscode.tasks.executeTask(task);
}

// crescc build -g -o EXE TARGET; resolves with the exit code, output goes to the "Cres" channel.
function buildDebug(crescc, env, target, exe, release) {
  const args = ["build", "-g", "-o", exe, target];
  if (release) {
    args.splice(1, 0, "--release");
  }
  output.appendLine("> " + crescc + " " + args.join(" "));
  return new Promise((resolve) => {
    const proc = childProcess.spawn(crescc, args, { env, cwd: path.dirname(exe) });
    proc.stdout.on("data", (d) => output.append(d.toString()));
    proc.stderr.on("data", (d) => output.append(d.toString()));
    proc.on("error", (e) => {
      output.appendLine(String(e));
      resolve(-1);
    });
    proc.on("close", (code) => resolve(code === null ? -1 : code));
  });
}

// Debug type "cres": by default the program runs in the interpreter of crescc, which is the
// debug adapter itself (`crescc dap`, see debugAdapterFactory). With "native": true the
// program is built with -g and handed over to cppvsdbg (Windows) or cppdbg (gdb/lldb).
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
    if (!config.native) {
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
      return Object.assign({}, config, {
        program: target,
        args: config.args || [],
        release: !!config.release,
        stopOnEntry: !!(config.stopOnEntry || config.stopAtEntry),
        input: config.input ? path.resolve(folder ? folder.uri.fsPath : process.cwd(), config.input) : "",
      });
    }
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
    const s = settings();
    const outDir = path.join(os.tmpdir(), "cres-debug");
    fs.mkdirSync(outDir, { recursive: true });
    const exe = path.join(outDir, stemOf(target) + (process.platform === "win32" ? ".exe" : ""));

    output.clear();
    const code = await vscode.window.withProgress(
      { location: vscode.ProgressLocation.Window, title: "crescc build -g" },
      async () => buildDebug(s.crescc, await cresEnv(s), target, exe, !!config.release)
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

// The debug adapter is crescc itself: `crescc dap` speaks the Debug Adapter Protocol over
// standard input and output and runs the program in its interpreter.
const debugAdapterFactory = {
  async createDebugAdapterDescriptor(session) {
    const s = settings();
    const args = ["dap"];
    if (s.std) {
      args.push("--std", s.std);
    }
    const config = session.configuration;
    const env = Object.assign({}, await cresEnv(s), config.env || {});
    const options = { env };
    if (config.cwd) {
      options.cwd = config.cwd;
    }
    return new vscode.DebugAdapterExecutable(s.crescc, args, options);
  },
};

function activate(context) {
  output = vscode.window.createOutputChannel("Cres");
  context.subscriptions.push(
    output,
    vscode.commands.registerCommand("cres.runFile", runFile),
    vscode.debug.registerDebugConfigurationProvider("cres", debugProvider),
    vscode.debug.registerDebugAdapterDescriptorFactory("cres", debugAdapterFactory),
    vscode.debug.registerDebugConfigurationProvider(
      "cres",
      { provideDebugConfigurations: debugProvider.provideDebugConfigurations },
      vscode.DebugConfigurationProviderTriggerKind.Dynamic
    )
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("cres.restartServer", restartServer),
    vscode.workspace.onDidChangeConfiguration((e) => {
      // the server reads these when it starts (initializationOptions)
      if (e.affectsConfiguration("cres.server") || e.affectsConfiguration("cres.inlayHints")) {
        restartServer();
      }
    })
  );
  return startServer();
}

// Full path of program if it exists or is found on the PATH; null otherwise.
function findProgram(program) {
  const exts = process.platform === "win32" ? ["", ...(process.env.PATHEXT || ".EXE;.CMD;.BAT").split(";")] : [""];
  const exists = (p) => exts.some((e) => fs.existsSync(p + e) && fs.statSync(p + e).isFile());
  if (path.isAbsolute(program) || program.includes("/") || program.includes("\\")) {
    return exists(program) ? program : null;
  }
  const key = envKey(process.env, "PATH");
  const dirs = key ? process.env[key].split(path.delimiter) : [];
  for (const dir of dirs) {
    if (dir && exists(path.join(dir, program))) {
      return path.join(dir, program);
    }
  }
  return null;
}

async function serverMissing(reason) {
  const choice = await vscode.window.showErrorMessage(
    "Cres: the language server could not be started. " + reason +
      " Set cres.server.path to the full path of crescc.",
    "Open Setting"
  );
  if (choice === "Open Setting") {
    vscode.commands.executeCommand("workbench.action.openSettings", "cres.server.path");
  }
}

async function startServer() {
  const { crescc, std } = settings();
  if (!findProgram(crescc)) {
    serverMissing("crescc was not found" + (crescc === "crescc" ? " on the PATH." : ": " + crescc + "."));
    return;
  }
  const args = ["lsp"];
  if (std) {
    args.push("--std", std);
  }
  const hints = vscode.workspace.getConfiguration("cres.inlayHints");
  const server = { command: crescc, args, transport: TransportKind.stdio };
  client = new LanguageClient("cres", "Cres (crescc lsp)", { run: server, debug: server }, {
    documentSelector: [{ scheme: "file", language: "cres" }],
    initializationOptions: {
      inlayHints: {
        types: hints.get("types", true),
        parameterNames: hints.get("parameterNames", true),
        moves: hints.get("moves", true),
      },
    },
  });
  try {
    await client.start();
  } catch (e) {
    client = undefined;
    serverMissing("`" + crescc + " lsp` failed: " + (e && e.message ? e.message : e) + ".");
  }
}

async function restartServer() {
  if (client) {
    const old = client;
    client = undefined;
    try {
      await old.stop();
    } catch (e) {
      // the server may already have ended
    }
  }
  await startServer();
}

function deactivate() {
  return client ? client.stop() : undefined;
}

module.exports = { activate, deactivate };
