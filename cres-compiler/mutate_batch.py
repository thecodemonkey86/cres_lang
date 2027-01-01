#!/usr/bin/env python3
"""All mutants of a target in one compiler: the fast way of mutate_checker.py and mutate_codegen.py.

Building a compiler per mutant takes most of the time of a run. Here one build contains all mutants of a
target: behind every changed function stands one copy per mutant, and a switch at the beginning of the
function picks a copy by a number (0: none, everything as in the sources). The number comes from the file
mutant.txt next to the program, so every mutant gets a folder of its own with links to the same program
(the build cache tells compilers apart by path, size and time only). Copies that the checker rejects are
stillborn, as a mutant that does not build. The additional sources are in cres-compiler/mutants/; they
only ever reach the copy of the sources that this file makes.
"""

import collections
import hashlib
import json
import math
import os
import queue
import random
import re
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXE = ".exe" if os.name == "nt" else ""
STD = os.path.join(ROOT, "cresc", "std")
PARTS = os.path.join(HERE, "mutants")


class Problem(Exception):
    """the tool itself cannot go on: a source has changed in a way it does not expect, or does not build"""


class Undecided(Exception):
    """a check ended without a verdict (its time limit, an error of a tool)"""


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def save(path, data, indent=1):
    """writes a result file. A run that somebody ends meanwhile leaves the old file, never half of the new one: the CI
    hands these files on from night to night"""
    text = json.dumps(data, indent=indent, ensure_ascii=False)
    write(path + ".new", text)
    try:
        os.replace(path + ".new", path)
    except PermissionError:
        # Windows, wenn ein anderes Programm die Datei gerade liest
        write(path, text)


def part(name):
    """a source of cres-compiler/mutants/ with LF"""
    return read(os.path.join(PARTS, name)).replace("\r\n", "\n")


def strip_strings(s):
    return re.sub(r'"(?:[^"\\]|\\.)*"', lambda m: '"' + "_" * (len(m.group(0)) - 2) + '"', s)


def block_end(lines, a):
    """index of the line that closes the block opened in line a"""
    depth = 0
    for j in range(a, len(lines)):
        code = strip_strings(lines[j]).split("//", 1)[0]
        depth += code.count("{") - code.count("}")
        if depth == 0 and j > a:
            return j
    raise Problem(f"no end of the block that begins with {lines[a].strip()!r}")


def split_params(s):
    """the parameters of a parameter list; commas in < >, ( ) and [ ] do not separate"""
    out, depth, a = [], 0, 0
    s = s.replace("->", "\0\0").replace("=>", "\1\1")
    for i, c in enumerate(s):
        if c in "<([":
            depth += 1
        elif c in ">)]":
            depth -= 1
        elif c == "," and depth == 0:
            out.append(s[a:i])
            a = i + 1
    if s[a:].strip():
        out.append(s[a:])
    return [x.replace("\0\0", "->").replace("\1\1", "=>").strip() for x in out]


# ---------------------------------------------------------------------------------------------
# Copies of the changed functions, in Cres and in Rust

CRES_HEAD = re.compile(r"^    (override )?(static )?(.+?) (\w+)\((.*)\)( mut)? \{$")
RUST_HEAD = re.compile(r"^(\s*)(pub(?:\([^)]*\))? )?fn (\w+)(<.*?>)?\((.*) \{$")


def cres_copies(lines, a, fn, mutants):
    """the function with the header in line a, a switch and a copy per mutant [(number, mutant)];
    [(line, number or None)]: the number for the lines of its copy"""
    b = block_end(lines, a)
    m = CRES_HEAD.match(lines[a].rstrip())
    if not m:
        raise Problem(f"not a method header: {lines[a].strip()}")
    static, ret, name, params, mut = m.group(2) or "", m.group(3), m.group(4), m.group(5), m.group(6) or ""
    args = []
    for p in split_params(params):
        words = p.split(" = ")[0].split()
        args.append(("mut " if words[0] == "mut" else "") + words[-1])
    owner = ""
    if static:
        owner = next(re.search(r"\bclass (\w+)", x).group(1) for x in reversed(lines[:a])
                     if re.match(r"^(export )?(abstract )?class \w+", x)) + "::"
    first, last = mutants[0][0], mutants[-1][0]
    out = [(lines[a], None), (f"        i64 mx = cres.env.Env::mutNumber({fn});", None),
           (f"        if (mx >= {first} && mx <= {last}) {{", None)]
    for n, _ in mutants:
        call = f"{owner}{name}Mx{n}({', '.join(args)});"
        out.append((f"            if (mx == {n}) {{", None))
        out += [(f"                {call}", None), ("                return;", None)] if ret == "void" \
            else [(f"                return {call}", None)]
        out.append(("            }", None))
    out.append(("        }", None))
    out += [(x, None) for x in lines[a + 1:b + 1]]
    for n, m in mutants:
        out.append(("", None))
        out.append((f"    {static}{ret} {name}Mx{n}({params}){mut} {{", n))
        out += [(x, n) for x in lines[a + 1:m["line"]] + [m["new"].rstrip("\r")] + lines[m["line"] + 1:b + 1]]
    return b, out


def rust_copies(lines, a, fn, mutants):
    """as cres_copies, for a function of cresc"""
    b = block_end(lines, a)
    m = RUST_HEAD.match(lines[a].rstrip())
    if not m:
        raise Problem(f"not a function header: {lines[a].strip()}")
    indent, pub, name, generics, rest = m.group(1), m.group(2) or "", m.group(3), m.group(4) or "", m.group(5)
    # the parameter list ends at its own parenthesis: a parameter can be a function, and the result a tuple
    depth, end = 1, -1
    while depth:
        end += 1
        depth += {"(": 1, ")": -1}.get(rest[end], 0)
    params, ret = rest[:end], rest[end + 1:]
    args, me = [], "Self::" if indent else ""
    for p in split_params(params):
        if re.match(r"^(&('\w+ )?)?(mut )?self$", p):
            me = "self."
        else:
            args.append(re.match(r"^(?:mut )?(\w+):", p).group(1))
    first, last = mutants[0][0], mutants[-1][0]
    out = [(lines[a], None), (f"{indent}    let mx = crate::mutants::number({fn});", None),
           (f"{indent}    if ({first}..={last}).contains(&mx) {{", None), (f"{indent}        match mx {{", None)]
    out += [(f"{indent}            {n} => return {me}{name}_mx{n}({', '.join(args)}),", None) for n, _ in mutants]
    out += [(f"{indent}            _ => {{}}", None), (f"{indent}        }}", None), (f"{indent}    }}", None)]
    out += [(x, None) for x in lines[a + 1:b + 1]]
    for n, m in mutants:
        out.append(("", None))
        out.append((f"{indent}{pub}fn {name}_mx{n}{generics}({params}){ret} {{", n))
        out += [(x, n) for x in lines[a + 1:m["line"]] + [m["new"].rstrip("\r")] + lines[m["line"] + 1:b + 1]]
    return b, out


class Edits:
    """changes to one source file for the batch run, all in terms of its lines of today"""

    def __init__(self, text, name):
        self.name = name
        self.cr = "\r" if "\r\n" in text else ""
        self.lines = [x.rstrip("\r") for x in text.split("\n")]
        self.before = {}
        self.instead = {}

    def find(self, line):
        """the one line with this text (without the spaces around it)"""
        found = [i for i, x in enumerate(self.lines) if x.strip() == line.strip()]
        if len(found) != 1:
            raise Problem(f"{self.name}: the line {line.strip()!r} stands there {len(found)} times instead of once")
        return found[0]

    def insert(self, before, text):
        """text (LF) before the line with this index"""
        self.before.setdefault(before, []).extend(text.rstrip("\n").split("\n"))

    def replace(self, line, text):
        self.instead[self.find(line)] = text.split("\n")

    def into_class(self, name, text):
        """text at the end of the class"""
        found = [i for i, x in enumerate(self.lines) if re.match(rf"^(export )?(abstract )?class {name}\b", x)]
        if len(found) != 1:
            raise Problem(f"{self.name}: class {name} not found")
        self.insert(block_end(self.lines, found[0]), text)

    def using(self, *names):
        """using lines, all on the line of the first one, so that no other line moves"""
        k = next((i for i, x in enumerate(self.lines) if x.startswith("using ")), None)
        if k is None:
            raise Problem(f"{self.name}: no using")
        have = {x[6:].rstrip(";").strip() for x in self.lines if x.startswith("using ")}
        old = self.instead.get(k, [self.lines[k]])
        self.instead[k] = [old[0] + "".join(f" using {n};" for n in names if n not in have and f"using {n};" not in old[0])]

    def render(self, copies):
        """the new text; copies: {header line: (function number, [(number, mutant)])} with the maker of
        the copies. Second result: [number or None] for every line"""
        out, i = [], 0
        while i < len(self.lines):
            out += [(x, None) for x in self.before.get(i, [])]
            if i in copies:
                make, fn, mutants = copies[i]
                b, block = make(self.lines, i, fn, mutants)
                if any(k in self.instead or k in self.before for k in range(i + 1, b + 1)) or i in self.instead:
                    raise Problem(f"{self.name}: the batch run changes the mutated function in line {i + 1}")
                out += block
                i = b + 1
                continue
            out += [(x, None) for x in self.instead.get(i, [self.lines[i]])]
            i += 1
        return (self.cr + "\n").join(x for x, _ in out), [n for _, n in out]


# ---------------------------------------------------------------------------------------------
# Comparing results field by field: the functions follow from the declarations of the classes

PLAIN = {"i64", "i32", "ui64", "ui32", "bool", "string", "char", "byte"}
FIELD = re.compile(r"^    (?:own )?((?:shared )?[\w<>, ()]+?(?:\[\]|\?)*) (\w+)(?: = .*)?;$")


def class_fields(lines, name):
    """[(type, name)] of all fields of the class that are not static"""
    a = next((i for i, x in enumerate(lines) if re.match(rf"^(export )?(abstract )?class {name}\b", x)), None)
    if a is None:
        return None
    out, depth = [], 0
    for x in lines[a:block_end(lines, a)]:
        code = strip_strings(x).split("//", 1)[0].rstrip()
        if depth == 1 and code.endswith(";") and not re.match(r"^    (static|abstract|import)\b", code):
            m = FIELD.match(code)
            if not m:
                raise Problem(f"class {name}: field not understood: {code.strip()}")
            out.append((m.group(1).replace("shared ", ""), m.group(2)))
        depth += code.count("{") - code.count("}")
    return out


def comparisons(sources, wanted, skip=()):
    """Cres functions sameX(X a, X b) for the classes in wanted and those of their fields. sources: the lines of
    the files that declare them; skip: fields "Class.name" that say nothing about the result. A field of a
    class that is not known stops the tool: otherwise a difference in it would be missed"""
    enums = {m.group(1) for lines in sources for x in lines for m in [re.match(r"^(?:export )?enum (\w+)", x)] if m}
    todo, done, out = list(wanted), [], []

    def compare(t, a, b, indent, name):
        """the lines that compare a and b of the type t"""
        pad = " " * indent
        if t in PLAIN or t in enums:
            return [f"{pad}if ({a} != {b}) {{", f"{pad}    return false;", f"{pad}}}"]
        if t == "f64":
            return [f"{pad}if ({a} != {b} && ({a} == {a} || {b} == {b})) {{", f"{pad}    return false;", f"{pad}}}"]
        if t.endswith("[]"):
            i = f"at{indent}"
            return [f"{pad}if ({a}.length != {b}.length) {{", f"{pad}    return false;", f"{pad}}}",
                    f"{pad}for (i64 {i} = 0; {i} < {a}.length; {i}++) {{"] \
                + compare(t[:-2], f"{a}[{i}]", f"{b}[{i}]", indent + 4, name) + [f"{pad}}}"]
        if t.endswith("?") and (t[:-1] in PLAIN or t[:-1] in enums):
            return [f"{pad}if ({a} != {b}) {{", f"{pad}    return false;", f"{pad}}}"]
        base = t.rstrip("?")
        if not re.match(r"^\w+$", base):
            raise Problem(f"field {name}: no comparison for the type {t}")
        if base not in todo and base not in done:
            todo.append(base)
        return [f"{pad}if (!same{base}{'Opt' if t.endswith('?') else ''}({a}, {b})) {{", f"{pad}    return false;", f"{pad}}}"]

    while todo:
        c = todo.pop(0)
        done.append(c)
        fields = next((f for f in (class_fields(lines, c) for lines in sources) if f is not None), None)
        if fields is None:
            raise Problem(f"no class {c} for the comparison of the results")
        out += ["", f"    static bool same{c}({c} a, {c} b) {{"]
        for t, f in fields:
            if f"{c}.{f}" not in skip:
                out += compare(t, f"a.{f}", f"b.{f}", 8, f"{c}.{f}")
        out += ["        return true;", "    }", "", f"    static bool same{c}Opt({c}? a, {c}? b) {{",
                "        if (a == null || b == null) {", "            return a == null && b == null;", "        }",
                f"        return same{c}(a, b);", "    }"]
    return out


# ---------------------------------------------------------------------------------------------
# The build with all mutants

def run(cmd, env=None, cwd=None, timeout=3600):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=cwd,
                       timeout=timeout, stdin=subprocess.DEVNULL)
    return p.returncode, p.stdout + p.stderr


SEMA = "cres-compiler/front/src/compiler/sema/"
INTERP = "cres-compiler/interp/src/compiler/interp/"


class Collective:
    """the compiler with all mutants. program: crescc, cresi or cresc; the mutants are the dicts of
    mutants() in the two tools; number: their numbers, from 1 in the order of the list"""

    def __init__(self, program, mutants, base):
        self.program, self.mutants = program, mutants
        self.number = {m["id"]: i + 1 for i, m in enumerate(mutants)}
        self.by_number = {n: i for i, n in self.number.items()}
        self.stillborn = []
        self.dir = os.path.join(base, "all_" + program)
        self.cache = os.path.join(base, "cache_all")
        self.exe = os.path.join(self.dir, "bin", program + EXE)
        # je Funktion (Datei, Kopfzeile) ihre Nummer
        heads = sorted({(m["file"], m["head"]) for m in mutants})
        self.function = {h: i + 1 for i, h in enumerate(heads)}
        self.log = lambda text: print(text, flush=True)

    def functions(self):
        """je Mutant (0 zuerst) die Nummer seiner Funktion"""
        return [0] + [self.function[(m["file"], m["head"])] for m in self.mutants]

    def edits(self):
        """{file: Edits} for the switch and the batch run, without the copies"""
        files = {}

        def file(name):
            if name not in files:
                files[name] = Edits(read(os.path.join(ROOT, name)), name)
            return files[name]

        for m in self.mutants:
            file(m["file"])
        if self.program == "cresc":
            lib = file("cresc/crates/cres-sema/src/lib.rs")
            lib.insert(lib.find("mod consts;"), "pub mod mutants;")
            rt = file("cresc/crates/cres-sema/src/rt.rs")
            rt.insert(rt.find("impl RuntimeInfo {"), part("rt.part"))
            main = file("cresc/crates/cresc/src/main.rs")
            main.insert(main.find('Some("parse") => {'), '        Some("mutants") => {\n'
                        "            cres_sema::mutants::serve(std::path::Path::new(&args[1]));\n"
                        "            ExitCode::SUCCESS\n        }")
            return files
        # die Weiche als eingebaute Methode von cres.env.Env: Eine C-Bibliothek (Kapitel 15) ginge auch, aber
        # ein Programm mit C-Anbindung übersetzt crescc in einem Stück, und das dauert hier viele Minuten
        env = file("cresc/std/cres/env/Env.cres")
        env.insert(env.find('static string executablePath() { fail("eingebaut"); }'),
                   '    static i64 mutNumber(i64 fn) { fail("eingebaut"); }\n    static void mutSet(i64 n) { fail("eingebaut"); }\n'
                   '    static void mutClear() { fail("eingebaut"); }\n    static bool mutRan(i64 n) { fail("eingebaut"); }\n'
                   '    static i64 mutAfter(i64 n) { fail("eingebaut"); }\n    static void mutFound(i64 n) { fail("eingebaut"); }')
        rt = file("cres-compiler/runtime/cres_rt.c")
        entry = rt.find("int rt_native(rv* out, const char* name, rv self, int n, rv* args, int mut_this, int at_cursor) {")
        rt.insert(entry, part("switch.c"))
        rt.insert(entry + 1, '    if (!strncmp(name, "cres.env.Env.mut", 16)) return mut_native(out, name + 16, args);')
        if self.program == "cresi":
            # hinter jeder Übersetzung einer Funktion dieselbe Übersetzung mit jedem Mutanten, der sie berührt
            code = file(INTERP + "VmCode.cres")
            calls = [x for x in code.lines if re.search(r"\bfn = VmLower::\w+\(.*\);$", x)]
            if len(calls) != sum("VmLower::" in x for x in code.lines) or not calls:
                raise Problem("VmCode.cres: a call of VmLower that the batch run does not know")
            for x in calls:
                pad = re.match(" *", x).group(0)
                call = re.search(r"VmLower::.*$", x).group(0)
                code.replace(x, f"{pad}Env::mutClear();\n{x}\n{pad}for (i64 mx = Env::mutAfter(0); mx > 0; mx = Env::mutAfter(mx)) {{\n"
                                f"{pad}    shared VmFunc other = {call}\n{pad}    if (!MutantSame::sameVmFunc(fn, other)) {{\n"
                                f"{pad}        Env::mutFound(mx);\n{pad}    }}\n{pad}}}")
        if self.program == "crescc":
            file(SEMA + "Checker.cres").into_class("Checker", part("Checker.part"))
            gen = file("cres-compiler/src/compiler/gen/CGen.cres")
            gen.into_class("CGen", part("CGen.part"))
            gen.replace("markLive(ws);", "        if (knownLive.length > 0) {\n            live = copy(knownLive);\n"
                                         "        } else {\n            markLive(ws);\n        }")
            gen.using("compiler.sema.Program", "compiler.sema.Types", "compiler.sema.RtInfo")
            steps = file("cres-compiler/src/compiler/tools/StepList.cres")
            for x in [x for x in steps.lines if re.search(r"\bprint\(", x)]:
                steps.replace(x, re.sub(r"\bprint\((.*)\);", r"{ string said1 = \1; put(said1); }", x))
            steps.into_class("StepList", part("StepList.part"))
            steps.using("compiler.sema.Program", "compiler.sema.Types")
            main = file("cres-compiler/src/main.cres")
            main.using("compiler.tools.MutantRun")
            main.insert(main.find('if (command == "projekt") { command = "project"; }'),
                        '    if (command == "mutants") {\n        MutantRun run = new MutantRun(args[1]);\n'
                        "        return run.serve();\n    }")
        return files

    def prepare(self):
        """the copy of the sources, of the standard library and of the runtime (self.dir is the CRES_HOME of the
        build), everything but the changed files"""
        shutil.rmtree(self.dir, ignore_errors=True)
        table = ", ".join(str(f) for f in self.functions())
        if self.program == "cresc":
            self.copy = os.path.join(self.dir, "cresc")
            shutil.copytree(os.path.join(ROOT, "cresc"), self.copy, ignore=shutil.ignore_patterns("target"))
            sema = os.path.join(self.copy, "crates", "cres-sema", "src")
            write(os.path.join(sema, "mutants.rs"), part("mutants.rs"))
            write(os.path.join(sema, "mutants_table.rs"),
                  f"const FUNCTIONS: usize = {len(self.function) + 1};\nstatic FUNCTION: &[u16] = &[{table}];\n")
            return
        self.copy = os.path.join(self.dir, "cres-compiler")
        shutil.copytree(HERE, self.copy, ignore=shutil.ignore_patterns("build", "__pycache__", "tests_c", "faults", "mutants",
                                                                       "sequences", "*.py"))
        shutil.copytree(STD, os.path.join(self.dir, "cresc", "std"))
        write(os.path.join(self.copy, "runtime", "mutants.h"),
              f"enum {{ mut_functions = {len(self.function) + 1} }};\nstatic const short mut_function[] = {{ {table} }};\n")
        if self.program == "cresi":
            interp = os.path.join(self.copy, "interp", "src", "compiler", "interp")
            sources = [read(os.path.join(interp, p)).replace("\r\n", "\n").split("\n") for p in ("Vm.cres", "Val.cres")]
            # eine Konstante ist ein Grundwert: ihre Verweise sind immer leer
            write(os.path.join(interp, "MutantSame.cres"), "\n".join(
                ["// Vergleich zweier Übersetzungen Feld für Feld (erzeugt von mutate_batch.py)", "package compiler.interp;", "",
                 "export class MutantSame {", "public:"]
                + comparisons(sources, ["VmFunc"], skip=("Val.o", "Val.fn", "Val.items")) + ["}", ""]))
        if self.program == "crescc":
            front = os.path.join(self.copy, "front", "src", "compiler")
            sources = [read(os.path.join(front, p)).replace("\r\n", "\n").split("\n")
                       for p in ("sema/Rt.cres", "sema/Defs.cres", "sema/Ty.cres", "project/Project.cres")]
            write(os.path.join(front, "sema", "MutantSame.cres"), "\n".join(
                ["// Vergleich von Ergebnissen der Prüfung Feld für Feld (erzeugt von mutate_batch.py)",
                 "package compiler.sema;", "", "using compiler.project.Diag;", "", "export class MutantSame {", "public:",
                 "    static bool sameDiags(Diag[] a, Diag[] b) {", "        if (a.length != b.length) {",
                 "            return false;", "        }", "        for (i64 i = 0; i < a.length; i++) {",
                 "            if (!sameDiag(a[i], b[i])) {", "                return false;", "            }", "        }",
                 "        return true;", "    }"] + comparisons(sources, ["RtInfo", "Diag"]) + ["}", ""]))
            write(os.path.join(self.copy, "src", "compiler", "tools", "MutantRun.cres"), part("MutantRun.cres"))

    def write_copies(self, mutants):
        """writes the changed files with the copies of these mutants; {file name: [number or None per line]}"""
        lines, make = {}, rust_copies if self.program == "cresc" else cres_copies
        for name, e in self.files.items():
            copies = {}
            for m in mutants:
                if m["file"] == name:
                    copies.setdefault(m["head"], (make, self.function[(name, m["head"])], []))[2].append(
                        (self.number[m["id"]], m))
            text, numbers = e.render(copies)
            write(os.path.join(self.dir, name), text)
            if copies:
                lines[os.path.basename(name)] = numbers
        return lines

    def build(self):
        """builds the compiler; the mutants whose copy the checker rejects are in self.stillborn"""
        started = time.time()
        self.files = self.edits()
        self.prepare()
        left = list(self.mutants)
        while True:
            lines = self.write_copies(left)
            bad, other = self.check(lines)
            if other:
                raise Problem("the build with all mutants fails outside of them:\n" + "\n".join(other[:12]))
            if not bad:
                break
            self.stillborn += [m["id"] for m in left if self.number[m["id"]] in bad]
            left = [m for m in left if self.number[m["id"]] not in bad]
        checked = time.time()
        self.link()
        self.log(f"built all {len(left)} mutants into one {self.program} in {time.time() - started:.0f} s "
                 f"({checked - started:.0f} s for {len(self.stillborn)} that do not build)")

    def env(self):
        if self.program == "cresc":
            # schneller Code mit den Prüfungen des Debug-Builds: Ein Überlauf beendet den Mutanten wie dort
            return dict(os.environ, CARGO_TARGET_DIR=self.cache, CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS="true",
                        CARGO_PROFILE_RELEASE_OVERFLOW_CHECKS="true")
        return dict(os.environ, CRES_HOME=self.dir, CRES_BUILD_CACHE=self.cache, CRES_BUILD_CACHE_SIZE="2G")

    def project(self):
        return os.path.join(self.copy, "interp") if self.program == "cresi" else self.copy

    def check(self, lines):
        """(numbers of the mutants with an error in their copy, errors elsewhere)"""
        if self.program == "cresc":
            code, out = run(["cargo", "check", "--release", "-q", "-p", "cresc", "--message-format", "short"], self.env(), self.copy)
        else:
            code, out = run([os.path.join(HERE, "build", "crescc" + EXE), "diagnose",
                             os.path.join(self.dir, "cresc", "std"), self.project()], self.env())
        bad, other = set(), []
        for x in out.splitlines():
            m = re.match(r"^(?:error )?(.*?\.(?:cres|rs)):(\d+):\d+:? ", x)
            if not m or re.search(r"\b[Ww]arning\b", x):
                continue
            numbers = lines.get(os.path.basename(m.group(1).replace("\\", "/")), [])
            n = numbers[int(m.group(2)) - 1] if int(m.group(2)) <= len(numbers) else None
            if n is not None:
                bad.add(n)
            else:
                other.append(x)
        if code != 0 and not bad and not other:
            other = out.strip().splitlines()[-12:] or [f"exit code {code}"]
        return bad, other

    def link(self):
        os.makedirs(os.path.dirname(self.exe), exist_ok=True)
        if self.program == "cresc":
            code, out = run(["cargo", "build", "--release", "-q", "-p", "cresc"], self.env(), self.copy)
            if code != 0:
                raise Problem(f"the build with all mutants fails:\n{out[-3000:]}")
            shutil.copy2(os.path.join(self.cache, "release", "cresc" + EXE), self.exe)
            return
        code, out = run([os.path.join(HERE, "build", "crescc" + EXE), "build", "--release", "-o", self.exe, self.project()],
                        self.env())
        if code != 0 or not os.path.exists(self.exe):
            raise Problem(f"the build with all mutants fails:\n{out[-3000:]}")


# ---------------------------------------------------------------------------------------------
# Processes

def no_dumps():
    """a program that crashes writes no core dump. For a kernel that hands the dump to another program (apport, WSL)
    a limit of 0 has no effect, but 1 has; under WSL a dump takes 6 to 35 seconds"""
    if os.name != "nt":
        import resource
        hard = resource.getrlimit(resource.RLIMIT_CORE)[1]
        resource.setrlimit(resource.RLIMIT_CORE, (min(1, hard) if hard >= 0 else 1, hard))


def kill_tree(p):
    """ends p and every process it started (a test program that hangs keeps the pipes open)"""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def spawn(cmd, env, timeout, cwd=None):
    """exit code and output of cmd; after timeout seconds the whole process tree ends (None)"""
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    p = subprocess.Popen(cmd, env=env, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", **kw)
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out
    except subprocess.TimeoutExpired:
        kill_tree(p)
        try:
            out, _ = p.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            out = ""
        return None, out or ""


# ---------------------------------------------------------------------------------------------
# The batch run: one process checks a program for many mutants

class Server:
    """a compiler with all mutants that answers one request after the other (mutants/MutantRun.cres). It ends
    with a mutant that lets the compiler crash or hang; the next request starts it again"""

    def __init__(self, cmd, env, patience):
        self.cmd, self.env, self.patience = cmd, env, patience
        self.process = None

    def start(self):
        self.process = subprocess.Popen(self.cmd, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        self.lines = queue.SimpleQueue()

        def pump(out, lines):
            for x in out:
                lines.put(x.rstrip("\n"))
            lines.put(None)

        threading.Thread(target=pump, args=(self.process.stdout, self.lines), daemon=True).start()

    def stop(self):
        if self.process:
            self.process.kill()
            self.process.wait()
            self.process = None

    def ask(self, *fields):
        """({number: what is different}, None or (the mutant that ended the process, how), traces left)"""
        if self.process is None or self.process.poll() is not None:
            self.start()
        found, current, other, traces = {}, None, [], False
        try:
            self.process.stdin.write("\t".join(fields) + "\n")
            self.process.stdin.flush()
        except OSError:
            pass
        while True:
            try:
                x = self.lines.get(timeout=self.patience)
            except queue.Empty:
                self.stop()
                return found, (current, "time limit"), traces
            if x is None:
                self.stop()
                return found, (current, "crash: " + " | ".join(other[-2:])), traces
            word, _, rest = x.partition(" ")
            if word == "run":
                current = int(rest)
            elif word == "diff":
                n, _, what = rest.partition(" ")
                found[int(n)] = what
            elif word == "end":
                return found, None, traces
            elif word == "trace":
                traces = True
            else:
                other.append(x)

    def examine(self, fields, numbers, *more):
        """asks about these mutants until each has an answer: {number: what is different}, also "time limit" and
        "crash: …" for a mutant that ends the compiler"""
        found, left = {}, list(numbers)
        while left:
            some, end, traces = self.ask(*fields, ",".join(map(str, left)), *more)
            if traces and len(left) > 1:
                # Einer hat Spuren hinterlassen: in zwei Hälften noch einmal, bis er allein läuft
                half = len(left) // 2
                found.update(self.examine(fields, left[:half], *more))
                found.update(self.examine(fields, left[half:], *more))
                return found
            found.update(some)
            if end is None:
                return found
            n, how = end
            if n is None:
                raise Problem(f"the unchanged compiler ends at {fields}: {how}")
            found[n] = how
            left = [x for x in left if x not in found]
        return found


class Folders:
    """a folder per mutant with links to the programs and its number; 0: no mutant"""

    def __init__(self, base, programs):
        self.base, self.programs = base, programs
        self.lock = threading.Lock()
        shutil.rmtree(base, ignore_errors=True)

    def of(self, n):
        d = os.path.join(self.base, str(n))
        with self.lock:
            if not os.path.isdir(d):
                os.makedirs(d)
                for p in self.programs:
                    try:
                        os.link(p, os.path.join(d, os.path.basename(p)))
                    except OSError:
                        shutil.copy2(p, d)
                write(os.path.join(d, "mutant.txt"), str(n))
        return d

    def exe(self, n, name="crescc"):
        return os.path.join(self.of(n), name + EXE)


def digest(data):
    return hashlib.sha256(data).hexdigest()[:12]


def test_id(path):
    """what Known calls the test in this file or directory: where it is and a hash of what is in it (line endings do
    not count)"""
    text = b""
    for f in [path] if os.path.isfile(path) else sorted(os.path.join(d, x) for d, _, files in os.walk(path) for x in files):
        with open(f, "rb") as r:
            text += os.path.relpath(f, path).encode() + b"\0" + r.read().replace(b"\r\n", b"\n") + b"\0"
    return os.path.relpath(path, ROOT).replace(os.sep, "/") + " " + digest(text)


def entry_id(mutant):
    """what Known calls a listed mutant: its change and the text of its function determine it"""
    return "entry " + digest("\n".join((mutant["id"], mutant["new"].strip(), mutant["text"])).encode())


class Known:
    """which tests the listed mutants have passed, in the stages where they take only some of the programs. An entry of
    mutants-equivalent.txt becomes wrong above all by a new or changed test or by a change of its function. So after its
    stages a run lets every listed mutant take the tests that it has not passed yet (Run.finish). What is still open
    then, the file path keeps for the next run:
      {stage: {"entries": the listed mutants, "tests": {test: the mutants that it is open for}}}
    For a stage that is not in the file, git decides: open is what has changed after the last commit that HEAD shares with
    origin/master. With since, what has changed after this commit is open as well"""

    def __init__(self, path, entries, since=None):
        # entries: {eingetragener Mutant: was entry_id ihn nennt}
        self.path, self.entries, self.since, self.all = path, entries, since, set(entries.values())
        self.file, self.now, self.fresh = {}, {}, {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.file = json.load(f)
        self.base = (self.git("merge-base", "HEAD", since or "origin/master") or "").strip()
        if since and not self.base:
            raise Problem(f"--since: git knows no commit {since}")
        # was sich seit diesem Commit geändert hat: Dateien mit ihren Ordnern. before: was es damals gab, ohne selbst
        # eine Datei zu sein, also die Fälle von combos.py und die Einträge ("entry"); das trägt das Werkzeug ein
        self.changed, self.before = set(), set()
        if self.base:
            files = self.git("diff", "--name-only", self.base) + self.git("ls-files", "--others", "--exclude-standard")
            self.changed = {x[:k] for x in files.splitlines() for k in range(len(x) + 1) if x[k:k + 1] in ("", "/")} | {"entry"}

    @staticmethod
    def git(*args):
        p = subprocess.run(["git", "-c", "core.quotePath=off", *args], cwd=ROOT, capture_output=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL)
        return p.stdout if p.returncode == 0 else None

    def then(self, name):
        """the text of a file in the commit that decides what has changed; None without one"""
        return self.git("show", f"{self.base}:{name}") if self.base else None

    def new(self, x):
        """whether git says that x has changed; x: "FILE HASH" (test_id) or "entry HASH" (entry_id)"""
        return x not in self.before and x.rsplit(" ", 1)[0] in self.changed

    def open(self, stage, test):
        """the listed mutants (entry_id) that have not passed this test in this stage"""
        tests = self.now.setdefault(stage, {})
        if test not in tests:
            past, ask = self.file.get(stage), bool(self.since) or stage not in self.file
            if stage not in self.fresh:
                self.fresh[stage] = {x for x in self.all if past and x not in past["entries"] or ask and self.new(x)}
            if past and test not in past["tests"] or ask and self.new(test):
                tests[test] = self.all
            else:
                tests[test] = self.fresh[stage] | (self.all.intersection(past["tests"][test]) if past else set())
        return tests[test]

    def note(self, stage, programs, passed):
        """after a stage; passed: (program, listed mutant) for all that they have passed in this run. A test that is in
        several programs (debug and release) stays open until the mutant has passed all of them"""
        left = {}
        for p in programs:
            for x in p.tests:
                left.setdefault(x, set()).update(e for e in self.open(stage, x) if (p.name, e) not in passed)
        self.now[stage] = left
        self.file[stage] = {"entries": sorted(self.all), "tests": {x: sorted(left[x]) for x in sorted(left)}}
        save(self.path, self.file, 0)


class Program:
    """a program that the mutants go through. name: how the results call it; path: what the batch run checks;
    data: what the old check needs; tests: what Known calls the tests in it (none: the sources of the compiler, random
    programs)"""

    def __init__(self, name, path, data=None, tests=()):
        self.name, self.path, self.data, self.tests = name, path, data, tests
        # ein Anhalt für die Dauer, solange keine Prüfung gemessen ist (Engine.run)
        self.size = os.path.getsize(path) if os.path.isfile(path) else sum(
            os.path.getsize(os.path.join(d, f)) for d, _, files in os.walk(path) for f in files if f.endswith(".cres"))


class Stage:
    """programs with their check. ask(server, program, numbers): {number: what is different}, the batch run;
    confirm(n, program): None if the mutant passes the old check, otherwise its result. A listed mutant takes only
    this share of the programs and leaves the stage after sample programs with a difference (None: all of them; less
    than 1, for costly checks: only this part of the listed mutants takes part, with one program each)"""

    def __init__(self, name, programs, ask, confirm, sample=None, share=1):
        self.name, self.programs, self.ask, self.confirm, self.sample, self.share = name, programs, ask, confirm, sample, share


# der Verdacht gegen das Programm, das einen Mutanten beim letzten Mal getötet hat
AGAIN = "as last time"


class Engine:
    """takes the mutants through the stages. A difference in the batch run is only a suspicion: the old check
    decides it, with the folder of the mutant, and it must pass without a mutant"""

    def __init__(self, functions, listed, servers, record, deadline=None, seed=0):
        # functions: {number: name of its function}, die lebenden Mutanten in ihrer Reihenfolge
        self.alive = dict(functions)
        self.listed, self.servers, self.record, self.deadline = listed, servers, record, deadline
        self.seed, self.dice = seed, random.Random(seed)
        self.lock = threading.Condition()
        # je Programm, auch je Funktion und Programm: wie viele nicht eingetragene Mutanten es geprüft und getötet hat
        self.checks = collections.Counter()
        self.kills = collections.Counter()
        self.seconds = {}          # (Stufe, Programm): so lange hat die letzte Prüfung gebraucht
        self.failing = {}          # (Stufe, Programm): was auch ohne Mutant scheitert
        self.passed = set()        # (Stufe, Programm, eingetragener Mutant): was er bestanden hat
        self.verdicts = collections.defaultdict(dict)     # je Stufe: {derselbe Code: sein Ergebnis} (key)
        self.unsure = {}           # Mutanten mit einer Prüfung ohne Ergebnis: ihre Meldung
        self.changed = collections.Counter()
        self.tried = collections.Counter()
        self.times = collections.Counter()
        self.confirmed = 0
        self.late = False
        self.thorough = False      # die eingetragenen Mutanten nehmen alle Programme
        self.hints = {}            # je Mutant der Name des Programms, das ihn letztes Mal getötet hat

    def failing_programs(self):
        return [f"{p} ({stage})" for (stage, p), r in self.failing.items() if r]

    def expired(self):
        self.late = self.late or bool(self.deadline and time.time() > self.deadline)
        return self.late

    def run(self, stage, first=0, group=40, due=None):
        """the living mutants through the programs of the stage. first: so many programs in groups of mutants, one
        group per request; there most of them end, and every one that lets the compiler crash starts it again. due:
        {name of a program: the listed mutants that take it}; nothing else is done then"""
        programs, started = [p for p in stage.programs if due is None or p.name in due], time.time()
        # eingetragene Mutanten nehmen einen Teil der Programme oder die ersten, bei denen sie etwas ändern: jede
        # Nacht andere, bei demselben --seed dieselben
        chance = random.Random(f"{self.seed} {stage.name}")
        whole = self.thorough or due is not None
        most = math.inf if stage.sample is None or whole else stage.sample
        if stage.sample is not None:
            # gemischt, denn jedes Kapitel zeigt andere Mutanten; die wenigen sehr großen zuletzt, wenn nur noch
            # wenige Mutanten leben (l05_int_tables in Kapitel 4: 100 kB, cl braucht dafür 2 GB)
            chance.shuffle(programs)
            large = 10 * statistics.median(p.size for p in programs)
            programs.sort(key=lambda p: p.size > large)
        some = set(programs if stage.share == 1 or whole
                   else chance.sample(programs, math.ceil(len(programs) * stage.share)))
        out = set() if most >= 1 else set(chance.sample(sorted(self.listed), int(len(self.listed) * (1 - most))))
        numbers = list(self.alive)
        parts = max(1, len(numbers) // group)
        asks = [(p, numbers[k::parts]) for p in programs[:first] for k in range(parts)] \
            + [(p, None if due is None else due[p.name]) for p in programs[first:]]
        every, told = len(asks), [started]
        busy, running, verdicts, errors = collections.Counter(), set(), self.verdicts[stage.name], []
        # je Mutant: [(Programm, was anders ist)]; zuerst, was ihn letztes Mal getötet hat
        names = {p.name: p for p in programs}
        suspects = {n: [(names[self.hints[n]], AGAIN)] for n in self.alive if self.hints.get(n) in names and due is None}
        seen, tries = collections.Counter(), collections.Counter()
        active = [0]

        usual = statistics.median(p.size + 50000 for p in programs)

        def cost(p, times, typical):
            """seconds for a check of this program: as long as the last one took, otherwise estimated from its size"""
            return times.get(p.name) or typical * (p.size + 50000) / usual

        def worth(n, x, times, typical):
            """what this check of the mutant n is worth: the chance that it kills, from the checks of the program so
            far (above all those of mutants of the same function) and from those that n has passed, per second"""
            if x[1] == AGAIN or self.key(*x) in verdicts:
                return math.inf
            name, same = x[0].name, (self.alive[n], x[0].name)
            chance = (self.kills[name] + 10 * self.kills[same] + 1) / (self.checks[name] + 10 * self.checks[same] + 3)
            return chance * 3 / (3 + tries[n]) / cost(x[0], times, typical)

        def suspicion(times, typical):
            """(mutant, its suspicion that is worth most), no longer in suspects. While there are programs to ask
            about, a check waits that is worth much less than the first one of a usual program (many mutants have
            passed the program, this one has passed many, or it takes twenty seconds instead of one), and so do the
            listed mutants, which pass nearly everything: the requests are cheap and show where to look"""
            least = 1 / 15 / typical if asks else 0
            for n in sorted(suspects, key=lambda n: (n in self.listed, busy[n], tries[n])):
                if n not in self.alive or not suspects[n]:
                    del suspects[n]
                # einer, der schon viele Prüfungen bestanden hat, nimmt mehrere zugleich: Manche ändern jedes Programm,
                # und nur eines zeigt sie; nacheinander wären das hunderte
                elif busy[n] * 4 <= tries[n]:
                    value, k = max(((worth(n, x, times, typical), -k) for k, x in enumerate(suspects[n])
                                    if self.key(*x) not in running), default=(-1, 0))
                    if value == math.inf or value >= least and not (asks and n in self.listed):
                        return n, suspects[n].pop(-k)
            return None

        def spared(n, x, times, typical):
            """a listed mutant with a sample leaves out most programs that take more than five times as long as
            usual: such a program then costs all of them together no more than another one"""
            return n in self.listed and most < math.inf and worth(n, x, times, typical) < math.inf \
                and self.dice.random() * cost(x[0], times, typical) > 5 * typical

        def pick():
            """the next job: a suspicion first, otherwise the next program"""
            times = {p: t for (s, p), t in self.seconds.items() if s == stage.name}
            typical = statistics.median(times.values()) if times else 1
            while (job := suspicion(times, typical)) is not None:
                n, x = job
                if not spared(n, x, times, typical):
                    busy[n] += 1
                    tries[n] += 1
                    if self.key(*x):
                        running.add(self.key(*x))
                    return job
            while asks:
                p, numbers = asks.pop(0)
                numbers = [n for n in (self.alive if numbers is None else numbers) if n in self.alive
                           and (n not in self.listed or p in some and n not in out and seen[n] < most)]
                if numbers:
                    return p, numbers
            return None

        def loop(server):
            while True:
                with self.lock:
                    job = None if errors or self.expired() else pick()
                    if job is None:
                        if errors or self.late or (active[0] == 0 and not suspects):
                            self.lock.notify_all()
                            return
                        self.lock.wait(0.5)
                        continue
                    active[0] += 1
                    if time.time() > told[0] + 300:
                        told[0] = time.time()
                        print(f"  {stage.name}: {every - len(asks)} of {every} requests after {told[0] - started:.0f} s, "
                              f"{len(self.alive)} left", flush=True)
                began, asking = time.time(), isinstance(job[0], Program)
                try:
                    if asking:
                        found = stage.ask(server, *job)
                        with self.lock:
                            for n, what in found.items():
                                if n in self.alive:
                                    self.changed[n] += 1
                                    seen[n] += 1
                                    suspects.setdefault(n, []).append((job[0], what))
                            self.passed.update((stage.name, job[0].name, n) for n in job[1] if n in self.listed and n not in found)
                    else:
                        self.decide(stage, *job, verdicts)
                except Exception as e:
                    errors.append(e)
                except SystemExit as e:
                    # ein Werkzeug (combos.py) gibt auf: In einem Thread bliebe das sonst unbemerkt, und die Stufe
                    # endete ohne ihre Prüfungen
                    errors.append(Problem(f"{stage.name}: a tool ends with exit code {e.code}"))
                finally:
                    with self.lock:
                        self.times["ask" if asking else "confirm"] += time.time() - began
                        if not asking:
                            busy[job[0]] -= 1
                            running.discard(self.key(*job[1]))
                        active[0] -= 1
                        self.lock.notify_all()

        threads = [threading.Thread(target=loop, args=(s,)) for s in self.servers]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if errors:
            raise errors[0]

    @staticmethod
    def confirmed_by(stage, n, program):
        """the old check, once more if it ends without a verdict: under load that is often only a time limit"""
        try:
            return stage.confirm(n, program)
        except Undecided:
            return stage.confirm(n, program)

    @staticmethod
    def key(program, what):
        """the same C code is the same program: what holds for one mutant holds for the other; None: no such key"""
        return (program.name, what) if what.startswith("code ") else None

    def decide(self, stage, n, suspicion, verdicts):
        program, what = suspicion
        key = self.key(program, what)
        with self.lock:
            self.tried[n] += 1
        both = [program.name, (self.alive.get(n), program.name)] if n not in self.listed else []
        if key in verdicts:
            r = verdicts[key]
        else:
            started = time.time()
            try:
                r = self.confirmed_by(stage, n, program)
            except Undecided as e:
                self.unsure[n] = f"{stage.name}, {program.name}: {e}"
                return
            finally:
                with self.lock:
                    self.seconds[stage.name, program.name] = max(0.1, time.time() - started)
                    self.checks.update(both)
                    self.confirmed += 1
            if r:
                with self.lock:
                    known = self.failing.get((stage.name, program.name))
                if known is None:
                    try:
                        known = self.confirmed_by(stage, 0, program) or False
                    except Undecided as e:
                        self.unsure[n] = f"{stage.name}, {program.name}, without a mutant: {e}"
                        return
                    self.failing[stage.name, program.name] = known
                    if known:
                        print(f"  {program.name} fails without a mutant: {known}", flush=True)
                if known:
                    r = None
            if key:
                verdicts[key] = r
        if r:
            with self.lock:
                if n not in self.alive or self.late:
                    return
                self.kills.update(both)
                del self.alive[n]
            self.record(n, dict({"status": "killed", "by": stage.name, "program": program.name}, **r, what=what[:200]))
        elif n in self.listed and not self.failing.get((stage.name, program.name)):
            with self.lock:
                self.passed.add((stage.name, program.name, n))


class Run:
    """one batch run: the compiler with the chosen mutants, a folder per mutant, a server per worker.
    record(id, result) gets every decided mutant. partner: other programs that belong into each folder; hints: the
    program that killed a mutant last time (killers), which comes first; known: the tests that the listed mutants have
    passed (Known), if there are stages where they take only some"""

    # so lange darf ein Programm oder ein Test laufen, auch wenn er nur wartet; länger, wenn er schon ohne Mutant
    # lange braucht (limited)
    PATIENCE = 150

    def __init__(self, program, every, todo, listed, base, jobs, record, deadline=None, seed=0, partner=(), env=None,
                 seconds=10, gigabytes=1, hints=None, known=None):
        # Ein Mutant, der den Compiler länger rechnen lässt oder mehr Speicher nimmt, gilt als endlos (Weiche:
        # switch.c, mutants.rs)
        no_dumps()
        shutil.rmtree(os.path.join(base, "run"), ignore_errors=True)
        self.listed, self.record = listed, record
        # immer mit allen Mutanten: So kommt der Bau auch für wenige von ihnen aus dem Cache des letzten Laufs
        self.all = Collective(program, every, base)
        self.all.build()
        chosen = [m["id"] for m in todo]
        rest = [m["id"] for m in every if m["id"] not in set(chosen) and m["id"] not in listed and m["id"] not in self.all.stillborn]
        self.extra = set(rest[::max(1, len(rest) // 5)][:5])
        for i in chosen:
            if i in self.all.stillborn:
                self.decided(self.all.number[i], {"status": "stillborn"})
        self.work = os.path.join(base, "run")
        os.makedirs(self.work)
        # auch für combos.py und steps.py, die die Umgebung dieses Prozesses nehmen
        os.environ.update(CRES_HOME=ROOT, CRES_JOBS="1", MUT_LIMIT=str(seconds), MUT_GB=str(gigabytes),
                          CRES_BUILD_CACHE=os.path.join(self.work, "cache"), CRES_BYTECODE_CACHE="off", **(env or {}))
        self.env = dict(os.environ)
        self.answers = {}
        self.limits = {}
        self.partly = False        # auf Wunsch nur ein Teil der Stufen: Dann darf etwas offen bleiben
        # Kopien der übrigen Programme: Ein neuer Bootstrap während des Laufs überschreibt sonst auch die Verweise
        others = os.path.join(self.work, "others")
        os.makedirs(others)
        self.folders = Folders(os.path.join(self.work, "m"), [self.all.exe, *(shutil.copy2(p, others) for p in partner)])
        # die Mutanten dieses Laufs mit dem Namen ihrer Funktion
        alive = {n: i.split(":")[1] for n, i in self.all.by_number.items()
                 if (i in self.extra or i in set(chosen)) and i not in self.all.stillborn}
        self.plain = sum(self.all.by_number[n] not in listed for n in alive)
        self.killed = 0
        self.engine = Engine(alive, {n for n in alive if self.all.by_number[n] in listed},
                             [Server([self.all.exe, "mutants", STD], self.env, 2 * self.PATIENCE) for _ in range(max(1, jobs))],
                             self.decided, deadline, seed)
        self.engine.hints = {n: hints[i]["program"] for n, i in self.all.by_number.items() if i in (hints or {})}
        # known: dazu die Nummern der Einträge und die Stufen, in denen sie nur einen Teil der Programme nehmen
        self.known, self.again = known, []
        self.entry = {n: known.entries[i] for n, i in self.all.by_number.items() if i in known.entries} if known else {}

    def decided(self, n, result):
        i = self.all.by_number[n]
        if result["status"] == "killed" and i not in self.listed:
            self.killed += 1
        if i not in self.extra:
            self.record(i, result)

    def stage(self, stage, first=0, group=40):
        if self.engine.alive and stage.programs and not self.engine.expired():
            self.through(stage, first, group)
            if self.known and (stage.sample is not None or stage.share < 1) and any(p.tests for p in stage.programs):
                self.again.append(stage)
                self.note(stage)

    def through(self, stage, first=0, group=40, due=None):
        t = time.time()
        self.engine.times.clear()
        self.engine.confirmed = 0
        mutants = self.engine.alive if due is None else set().union(*due.values())
        text = f"{stage.name}: {len(stage.programs)} programs" if due is None else f"{stage.name}, not passed yet: {len(due)} programs"
        text += f" for {len(mutants)} {'' if due is None else 'listed '}mutants in "
        self.engine.run(stage, first, group, due)
        print(f"{text}{time.time() - t:.0f} s, {sum(n in self.engine.alive for n in mutants)} left (all workers: "
              f"{self.engine.times['ask']:.0f} s for the batch run, {self.engine.times['confirm']:.0f} s for "
              f"{self.engine.confirmed} checks)", flush=True)

    def note(self, stage):
        self.known.note(stage.name, stage.programs, {(p, self.entry[n]) for s, p, n in self.engine.passed if s == stage.name})

    def due(self, stage):
        """{name of a program: the living listed mutants that have not passed it}"""
        out = {}
        for p in stage.programs:
            left = set().union(*(self.known.open(stage.name, x) for x in p.tests))
            mine = [n for n, e in self.entry.items()
                    if e in left and n in self.engine.alive and (stage.name, p.name, n) not in self.engine.passed]
            if mine:
                out[p.name] = mine
        return out

    def finish(self):
        """lets the listed mutants take the tests that they have not passed yet, records what is left; an error text if the
        run cannot have checked anything or leaves mutants undecided: without it nobody would notice a gap that stays
        there every night. What --limit leaves of those tests is no error: the next run goes on with it"""
        late = self.engine.late
        for stage in self.again:
            if (due := self.due(stage)) and not self.engine.expired():
                self.through(stage, due=due)
                self.note(stage)
            if due := self.due(stage):
                print(f"{stage.name}: {len(set().union(*due.values()))} listed mutants still have to take {len(due)} programs; the "
                      "next run goes on with them", flush=True)
        for s in self.engine.servers:
            s.stop()
        open_ = []
        for n in list(self.engine.alive):
            why = "--limit" if late else self.engine.unsure.get(n)
            if why:
                # was ihn letztes Mal getötet hat, bleibt für den nächsten Lauf stehen
                again = {"program": self.engine.hints[n]} if n in self.engine.hints else {}
                self.decided(n, dict({"status": "inconclusive", "by": why[:200]}, **again))
                open_ += [why] if self.all.by_number[n] not in self.extra else []
            else:
                self.decided(n, {"status": "survived", "changed": self.engine.changed[n], "tried": self.engine.tried[n]})
        if self.engine.failing_programs():
            return "programs that fail without a mutant: " + ", ".join(self.engine.failing_programs()[:5])
        if self.plain >= 5 and not self.killed and not late:
            return f"none of {self.plain} mutants that are not listed was killed: the run does not notice anything"
        return f"{len(open_)} mutants are undecided ({open_[0]})" if open_ and not self.partly else None

    @staticmethod
    def joined(parts):
        """the answers of several requests about one program as one: the C code of all of them together"""
        out = {}
        for n in {n for found in parts for n in found}:
            what = [found.get(n, "code -") for found in parts]
            other = [x for x in what if not x.startswith("code ")]
            out[n] = other[0] if other else "code " + " ".join(x[5:] for x in what)
        return out

    def checked(self, *requests):
        """the messages and what follows from them: ("notes",) what the checker of cresc notes for its interpreter,
        ("code", mode) the C code of crescc in debug or release mode; crescc test runs a program in both"""
        empty = os.path.join(self.work, "empty.cres")
        write(empty, "i32 main(string[] args) { return 0; }\n")
        numbers = sorted(self.engine.alive)
        # was die Rümpfe der Standardbibliothek ändert, ändert jedes Programm: Diese Mutanten gehen immer den ganzen Weg
        whole = [",".join(str(n) for n in sorted(self.engine.servers[0].examine(("std", *r[1:], empty), numbers))) for r in requests]
        return lambda server, p, numbers: self.joined([server.examine((*r, p.path), numbers, w) for r, w in zip(requests, whole)])

    def generated(self, *modes):
        """the C code in these modes for mutants of the code generator: nothing before it calls their functions"""
        def one(server, p, mode, numbers):
            # zwei Stufen fragen nach denselben Programmen
            known = self.answers.setdefault((mode, p.path), {})
            new = [n for n in numbers if n not in known]
            if new:
                found = server.examine(("gen", mode, p.path), new)
                known.update((n, found.get(n)) for n in new)
            return {n: known[n] for n in numbers if known[n]}
        return lambda server, p, numbers: self.joined([one(server, p, m, numbers) for m in modes])

    def fresh(self, kind, n):
        """a folder of its own for one check of the mutant n"""
        d = os.path.join(self.work, kind, f"{n}_{threading.get_ident()}")
        shutil.rmtree(d, ignore_errors=True)
        return d

    def lowered(self, command):
        """for cresi, which translates a function when it first runs: the program of command(p) runs once without
        a mutant, and behind every translation the same one follows with every mutant whose function it has
        called (VmCode.cres in Collective.edits)"""
        def ask(server, p, numbers):
            found, left = {}, sorted(numbers)
            while left:
                d = self.fresh("lowered", 0)
                write(os.path.join(d, "list"), " ".join(map(str, left)))
                code, out = spawn(command(p), dict(self.env, MUT_LIST=os.path.join(d, "list"), MUT_OUT=os.path.join(d, "out")),
                                  2 * self.PATIENCE)
                files = {x: read(os.path.join(d, x)) for x in os.listdir(d) if x.startswith("out")}
                found.update((int(x), "code") for x in files.get("out", "").split())
                # je Prozess (ein Test läuft in beiden Modi) der Mutant, bei dem er geendet hat: Mit ihm bricht die
                # Übersetzung ab oder hat kein Ende
                ended = {int(x) for name, x in files.items() if name != "out" and x.strip()} - {0}
                if not ended:
                    if code != 0 and code != spawn(command(p), self.env, 2 * self.PATIENCE)[0]:
                        print(f"  {p.name} ends with {code} when its functions are translated for {len(left)} mutants: "
                              + " | ".join(out.strip().splitlines()[-2:])[:200], flush=True)
                    break
                found.update((n, "crash") for n in ended)
                left = [n for n in left if n not in found]
            return found
        return ask

    def limited(self, n, p, kind, command, env=None):
        """exit code (None: it does not end) and output of command(n), one check of the program p. The time limit
        is five times what the same check takes without a mutant, but at least PATIENCE"""
        key = (kind, p.name)
        env = dict(self.env, **(env or {}))
        if n == 0:
            started = time.time()
            r = spawn(command(0), env, 1800)
            self.limits[key] = max(self.PATIENCE, 5 * (time.time() - started))
            return r
        code, out = spawn(command(n), env, self.limits.get(key, self.PATIENCE))
        if code is None and key not in self.limits:
            self.limited(0, p, kind, command, env)
            if self.limits[key] > self.PATIENCE:
                code, out = spawn(command(n), env, self.limits[key])
        if code is None:
            return None, f"no end after {self.limits.get(key, self.PATIENCE):.0f} s"
        # der Mutant hat sich selbst beendet (switch.c, mutants.rs)
        endless = re.search(r"\bmutant \d+: more than [\d.]+ \w+.*", out)
        return (None, endless.group(0)) if endless else (code, out)

    @staticmethod
    def twice(check):
        """the result of a check that fails twice: under load one fails now and then that has nothing to do with
        the mutant; what has no end does not run again"""
        r = check()
        return r if r is None or r.get("exit", 0) is None else check()

    def test(self, n, p, *args, env=None):
        """crescc test (cresc test) for one conformance test; None if it passes"""
        name = "cresc" if self.all.program == "cresc" else "crescc"
        if name == "crescc":
            args += ("-j", "1")

        def once():
            code, out = self.limited(n, p, (args, tuple(env or ())),
                                     lambda k: [self.folders.exe(k, name), "test", *args, self.tree(k, p.data)], env)
            m = re.search(r"^\s*total\s+(\d+)\s+(\d+)\s+(\d+)", out, re.M)
            if m and int(m.group(2)) + int(m.group(3)) == 0:
                return None
            bad = [x.strip() for x in out.splitlines() if "FAIL" in x][:2] or [" | ".join(out.strip().splitlines()[-2:])[:300]]
            return {"exit": code, "example": bad}
        return self.twice(once)

    def tree(self, n, key):
        """a tree with only the test key (chapter, kind, entry), new for every run: tests write files"""
        d = self.fresh("trees", n)
        src, dst = os.path.join(ROOT, "conformance", *key), os.path.join(d, "conformance", *key)
        os.makedirs(os.path.dirname(dst))
        (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, dst)
        return d


def killers(results, mutants):
    """what killed these mutants in the results of an earlier run: {id: an entry without a verdict that names the
    program}, for the hints of the next run. Until a mutant is decided, its entry stands in the result file, so that
    a run that breaks off loses nothing. The text finds a mutant whose line in the function has changed"""
    def text(i, r):
        return i.split(":")[1], r["old"].strip(), r["new"]
    known = {text(i, r): r for i, r in results.items() if r.get("program")}
    out = {}
    for m in mutants:
        same = results.get(m["id"], {})
        r = same if same.get("program") and same["new"] == m["new"] else known.get(text(m["id"], m))
        if r:
            out[m["id"]] = {"status": "inconclusive", "by": "not checked yet", "program": r["program"],
                            "new": m["new"], "old": m["old"].strip()}
    return out


def test_programs(kinds, chapters=None):
    """the conformance tests of these kinds, files and project directories"""
    out = []
    for ch in sorted(os.listdir(os.path.join(ROOT, "conformance"))):
        for kind in kinds:
            d = os.path.join(ROOT, "conformance", ch, kind)
            if (chapters and ch not in chapters) or not os.path.isdir(d):
                continue
            for x in sorted(os.listdir(d)):
                path = os.path.join(d, x)
                if x.endswith(".cres") or os.path.isfile(os.path.join(path, "cres.yaml")):
                    out.append(Program(f"{ch}/{kind}/{x}", path, (ch, kind, x), [test_id(path)]))
    return out


def compare(results, path, impl):
    """lines about verdicts that differ from those of another run: a result file of either way, or the folder with
    those of all targets. After a change of the function an ID can mean another mutant: such a pair does not count"""
    path = os.path.join(path, impl + ".json") if os.path.isdir(path) else path
    with open(path, encoding="utf-8") as f:
        other = json.load(f)
    both = [i for i in results if i in other and "inconclusive" not in (results[i]["status"], other[i]["status"])
            and all(results[i][k].strip() == other[i][k].strip() for k in ("old", "new"))]
    lines = [f"  DIFFERS {i}: {other[i]['status']} -> {results[i]['status']}" for i in both
             if other[i]["status"] != results[i]["status"]]
    return [f"compared with {path}: {len(both)} mutants in both, {len(lines)} verdicts differ"] + lines


if __name__ == "__main__":
    sys.exit("mutate_batch.py is the common part of mutate_checker.py and mutate_codegen.py")
