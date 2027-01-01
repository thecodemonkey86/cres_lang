// Writes the Unicode 16.0 tables of both implementations (R-13.12, R-13.13) from the data that Node.js
// carries (ICU): cres_unicode.h and cres_unicode_ign.h for the C runtime and cres-interp/src/unicode.rs
// for cresc. Node.js must know exactly Unicode 16.0 (ICU 76, for example Node.js 23.5); another version is
// an error, because the specification names 16.0 and a newer version changes existing characters too.
//   node cres-compiler/runtime/gen_unicode.js            writes the three files
//   node cres-compiler/runtime/gen_unicode.js --check    compares them, exit code 1 if one differs
"use strict";
const fs = require("fs");
const path = require("path");

const VERSION = "16.0";
if (process.versions.unicode !== VERSION) {
    console.error(`Node.js ${process.version} carries Unicode ${process.versions.unicode}, needed is ${VERSION}`);
    process.exit(2);
}

const scalars = [];
for (let c = 0; c <= 0x10FFFF; c++) if (c < 0xD800 || c > 0xDFFF) scalars.push(c);
const hex = c => "0x" + c.toString(16).toUpperCase();

function ranges(property) {
    const re = new RegExp(`^\\p{${property}}$`, "u"), out = [];
    for (const c of scalars) {
        if (!re.test(String.fromCodePoint(c))) continue;
        if (out.length && out[out.length - 1][1] === c - 1) out[out.length - 1][1] = c;
        else out.push([c, c]);
    }
    return out;
}

function mapping(map) {
    const out = [];
    for (const c of scalars) {
        const s = String.fromCodePoint(c), m = [...map(s)].map(x => x.codePointAt(0));
        if (m.length !== 1 || m[0] !== c) out.push([c, ...m, 0, 0].slice(0, 4));
    }
    return out;
}

const tables = [
    ["u_alpha", ranges("Alphabetic")], ["u_upper", ranges("Uppercase")], ["u_lower", ranges("Lowercase")],
    ["u_space", ranges("White_Space")], ["u_cased", ranges("Cased")],
    ["u_upmap", mapping(s => s.toUpperCase())], ["u_lowmap", mapping(s => s.toLowerCase())],
];
const ignorable = ["u_ignorable", ranges("Case_Ignorable")];
const note = `written by runtime/gen_unicode.js from Unicode ${VERSION}; do not change by hand`;

const inC = ([name, rows]) => `static const uint32_t ${name}[][${rows[0].length}] = {\n`
    + rows.map(r => `    {${r.map(hex).join(", ")}},\n`).join("")
    + `};\n#define ${name.toUpperCase()}_N ${rows.length}\n`;

function inRust([name, rows]) {
    const text = rows.map(r => `[${r.map(hex).join(", ")}],`), lines = [];
    for (const t of text) {
        if (lines.length && lines[lines.length - 1].length + t.length < 110) lines[lines.length - 1] += " " + t;
        else lines.push("    " + t);
    }
    return `#[rustfmt::skip]\npub static ${name.slice(2).toUpperCase()}: [[u32; ${rows[0].length}]; ${rows.length}] = [\n`
        + lines.join("\n") + "\n];\n";
}

const root = path.join(__dirname, "..", "..");
const files = {
    "cres-compiler/runtime/cres_unicode.h": `/* ${note} */\n#ifndef CRES_UNICODE_H\n#define CRES_UNICODE_H\n`
        + `#include <stdint.h>\n\n${tables.map(inC).join("\n")}\n#include "cres_unicode_ign.h"\n#endif\n`,
    "cres-compiler/runtime/cres_unicode_ign.h": `/* ${note} */\n${inC(ignorable)}`,
    "cresc/crates/cres-interp/src/unicode_tables.rs": `// ${note}\n\n`
        + [...tables, ignorable].map(inRust).join("\n"),
};
let wrong = 0;
for (const [name, text] of Object.entries(files)) {
    const file = path.join(root, name);
    const old = fs.existsSync(file) ? fs.readFileSync(file, "utf8") : "";
    if (process.argv.includes("--check")) {
        const same = old.replace(/\r\n/g, "\n") === text;
        console.log(`${name}: ${same ? "up to date" : "differs"}`);
        wrong += !same;
    } else {
        fs.writeFileSync(file, old.includes("\r\n") ? text.replace(/\n/g, "\r\n") : text);
    }
}
process.exit(wrong ? 1 : 0);
