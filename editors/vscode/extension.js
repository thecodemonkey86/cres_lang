// Cres for Visual Studio Code: starts `crescc lsp` as language server (M20).
"use strict";

const vscode = require("vscode");
const { LanguageClient, TransportKind } = require("vscode-languageclient/node");

let client;

function activate(context) {
  const config = vscode.workspace.getConfiguration("cres");
  const command = config.get("server.path") || "crescc";
  const std = config.get("server.std") || "";
  const args = ["lsp"];
  if (std) {
    args.push("--std", std);
  }
  const server = { command, args, transport: TransportKind.stdio };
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
