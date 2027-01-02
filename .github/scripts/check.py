"""Check the English command-line interface, the native compiler and the registry."""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import library_check
import process_tree
import project_check
import system_check


ROOT = Path(__file__).resolve().parents[2]
WINDOWS = sys.platform == "win32"
EXE_SUFFIX = ".exe" if WINDOWS else ""
# M52: Faktor für die Wartezeiten des Sprachservers (Antworten, Beenden), etwa für einen crescc
# unter ThreadSanitizer, der ein Vielfaches braucht
TIME_SCALE = float(os.environ.get("CRES_CHECK_TIME_SCALE") or 1)
COMPILER = ROOT / "cres-compiler"
RUNTIME = COMPILER / "runtime"
STD = ROOT / "cresc" / "std"
CONFORMANCE = ROOT / "conformance"
ARGUMENTS = CONFORMANCE / "ch12_execution/runtime/l08_arguments.cres"
CONSOLE = CONFORMANCE / "ch13_standard_library/runtime/l04_console.cres"
DIVISION = CONFORMANCE / "ch04_types/runtime/l02_division_by_zero.cres"
NULL_ERROR = CONFORMANCE / "ch06_null_safety/rejected/n08_fallback_not_nullable.cres"
JSON_RUNTIME = CONFORMANCE / "ch13_standard_library/runtime"


def cresc():
    """The Rust implementation, the independent cross-check, if it has been built with cargo."""
    for profile in ("debug", "release"):
        path = ROOT / "cresc" / "target" / profile / f"cresc{EXE_SUFFIX}"
        if path.is_file():
            return path
    return None


def run(command, *, cwd=ROOT, env=None):
    result = subprocess.run(command, cwd=cwd, input="", encoding="utf-8",
                            capture_output=True, timeout=120,
                            env=dict(os.environ, **env) if env else None)
    return result.returncode, result.stdout, result.stderr


def expect_output(command, exit_code, message, *, stderr=False):
    code, out, err = run(command)
    stream, other = (err, out) if stderr else (out, err)
    if code != exit_code or message not in stream or other:
        raise RuntimeError(f"{command} returned {(code, out, err)!r}, "
                           f"expected exit {exit_code} and {message!r} on "
                           f"{'stderr' if stderr else 'stdout'}")
    return code, out, err


def check_cli(executable):
    compiler = [executable]
    expect_output([*compiler, "--help"], 0, "Usage:\n  crescc tokens FILE")
    expect_output([*compiler, "diagnose", "--help"], 0, "Show this help")
    expect_output([*compiler, "tokens"], 2, "missing argument FILE", stderr=True)
    expect_output([*compiler, "project", "--unknown"], 2,
                  "unknown option --unknown", stderr=True)
    expect_output([*compiler, "tokens", "file.cres", "extra"], 2,
                  "unexpected argument extra", stderr=True)

    message = "[R-6.18] The left operand of ?? must be nullable, got string"
    expect_output([*compiler, "run", "--interp", NULL_ERROR], 1, message)
    compiler_diagnostic = expect_output([*compiler, "diagnose", STD, NULL_ERROR], 0, message)
    rust = cresc()
    if rust:
        expect_output([rust, "--help"], 0, "Usage:\n  cresc check PATH")
        expect_output([rust, "check", NULL_ERROR], 1, f"Error {message}")
        rust_diagnostic = expect_output([rust, "diagnose", STD, NULL_ERROR], 0, message)
        if rust_diagnostic != compiler_diagnostic:
            raise RuntimeError(f"Compiler diagnostics differ: {rust_diagnostic!r} "
                               f"and {compiler_diagnostic!r}")
    expect_output([*compiler, "run", "--bytecode", "--release", ARGUMENTS, "--", "Ada", "two words"],
                  0, "2\nAda\ntwo words\n")
    object_program = CONFORMANCE / "ch05_ownership/runtime/l03_copy_enum_and_tuple.cres"
    expect_output([*compiler, "run", "--bytecode", object_program], 0, "privat 1\nprivat 2\nprivat 3\n3 x\n")

    code, out, err = run([*compiler, "diagnose", "--timings", STD, ARGUMENTS])
    timings = r"Project loading: \d+ ms\nDeclaration checking: \d+ ms\nBody checking: \d+ ms\n"
    if code != 0 or out or not re.fullmatch(timings, err):
        raise RuntimeError(f"Unexpected timing output: {(code, out, err)!r}")
    print("English help, argument errors, compiler diagnostics, and timings passed.")
    check_forwarding(Path(executable))
    check_live_stdio(executable)
    system_check.check_system(("cresc", "cresi"), Path(executable), rust)
    project_check.check_command_line(executable, rust)


def check_forwarding(crescc):
    """M32: `crescc run --interp`, `run --bytecode` and `dap` start cresi next to crescc; output,
    error output, input and exit code are those of cresi."""
    cresi = crescc.parent / f"cresi{EXE_SUFFIX}"
    if not cresi.is_file():
        raise RuntimeError(f"{cresi} is missing; the bootstrap script builds it")
    expect_output([cresi, "--help"], 0, "Usage:\n  cresi run [--release]")
    expect_output([cresi], 2, "Usage:\n  cresi run", stderr=True)

    def both(flags, program, args, data):
        results = []
        for command in ([crescc, "run", *flags, program, "--", *args],
                        [cresi, "run", *[f for f in flags if f != "--interp"], program, "--", *args]):
            r = subprocess.run([str(c) for c in command], cwd=ROOT, input=data, capture_output=True, timeout=120)
            results.append((r.returncode, r.stdout, r.stderr))
        if results[0] != results[1]:
            raise RuntimeError(f"crescc run {flags} {program} returned {results[0]!r}, cresi run {results[1]!r}")
        return results[0]

    runtime = CONFORMANCE / "ch12_execution/runtime"
    cases = [
        (ARGUMENTS, ["Ada", "two words", "--release", "--"], b"", 0),
        (CONSOLE, [], "a\r\n\nGrüße".encode("utf-8"), 0),
        (NULL_ERROR, [], b"", 1),
        (runtime / "l04_exit_code.cres", [], b"", None),
        (runtime / "l05_exception_from_main.cres", [], b"", 1),
        (runtime / "l06_program_error.cres", [], b"", 2),
        (DIVISION, [], b"", 2),
        # static constants live to the end; the leak check of cresi must not count them
        (CONFORMANCE / "ch05_ownership/runtime/l111_static_const_index_ref_binding.cres", [], b"", 0),
    ]
    for program, args, data, code in cases:
        for flags in (["--interp"], ["--interp", "--release"], ["--interp", "--check-invariants"], ["--bytecode"]):
            got = both(flags, program, args, data)
            if code is not None and got[0] != code:
                raise RuntimeError(f"crescc run {flags} {program} returned {got!r}, expected exit code {code}")
    if both(["--interp"], ARGUMENTS, ["Ada"], b"")[1] != b"1\nAda\n":
        raise RuntimeError("crescc run --interp did not pass the arguments on")

    # crescc and cresi from different states of the interface
    code, out, err = run([cresi, "--forwarded-by-crescc=0", "run", ARGUMENTS])
    if code != 2 or out or "crescc and cresi do not match" not in err:
        raise RuntimeError(f"cresi with another interface returned {(code, out, err)!r}")

    # crescc without cresi next to it: the message names the expected path and the command
    with tempfile.TemporaryDirectory(prefix="cres-forward-") as tmp:
        alone = Path(tmp) / crescc.name
        shutil.copy(crescc, alone)
        missing = str(Path(tmp) / cresi.name).replace("\\", "/")
        for command in (["run", "--interp", ARGUMENTS], ["run", "--bytecode", ARGUMENTS], ["dap"], ["test", "--interp"]):
            code, out, err = run([alone, *command], env={"CRES_HOME": str(ROOT)})
            shown = err.replace("\\", "/")
            if code != 2 or out or "Cannot find the interpreter" not in err or Path(missing).name not in shown \
                    or "crescc build --release -o" not in err or "cres-compiler/interp" not in shown:
                raise RuntimeError(f"crescc {command} without cresi returned {(code, out, err)!r}")
    # cresi ends with crescc: when crescc is killed while the program runs, the pipes close
    # (Process::call binds the process it starts to the caller)
    with tempfile.TemporaryDirectory(prefix="cres-forward-") as tmp:
        loop = Path(tmp) / "loop.cres"
        loop.write_text('i32 main(string[] args) {\n    print("started");\n    i64 n = 0;\n    while (n >= 0) {\n'
                        '        n = (n + 1) % 1000;\n    }\n    return 0;\n}\n', encoding="utf-8")
        for flags in (["--interp"], ["--bytecode", "--release"]):
            process = subprocess.Popen([str(crescc), "run", *flags, str(loop)], cwd=ROOT, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            reader = ThreadPoolExecutor(1)
            try:
                first = reader.submit(process.stdout.readline).result(timeout=60)
                if first.strip() != b"started":
                    raise RuntimeError(f"crescc run {flags} of the endless loop printed {first!r}")
                kids = child_processes(process.pid)
                process.kill()
                try:
                    reader.submit(process.stdout.read).result(timeout=20)
                except TimeoutError:
                    for pid in kids:
                        kill_process(pid)
                    raise RuntimeError(f"cresi keeps running after crescc run {flags} was killed") from None
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait()
                reader.shutdown()
                process.stdout.close()
                process.stderr.close()
    print("Forwarding to cresi passed: output, error output, input, exit codes, mismatch, missing cresi "
          "and cresi ending with crescc.")


def child_processes(pid):
    """Process ids of the direct children of a process."""
    if WINDOWS:
        command = ["powershell", "-NoProfile", "-Command",
                   f"(Get-CimInstance Win32_Process -Filter 'ParentProcessId={pid}').ProcessId"]
    else:
        command = ["pgrep", "-P", str(pid)]
    out = subprocess.run(command, capture_output=True, text=True, timeout=60).stdout
    return [int(word) for word in out.split() if word.isdigit()]


def kill_process(pid):
    if WINDOWS:
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
    else:
        subprocess.run(["kill", "-9", str(pid)], capture_output=True)


def check_live_stdio(executable):
    pipes = {"stdin": subprocess.PIPE, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
    driver = [executable, "run", "--interp"]
    with subprocess.Popen([*driver, ARGUMENTS], cwd=ROOT, **pipes) as process:
        try:
            code = process.wait(timeout=15)
            result = (code, process.stdout.read(), process.stderr.read())
            if result != (0, b"0\n", b""):
                raise RuntimeError(f"Unexpected result with stdin open: {result!r}")
        finally:
            if process.poll() is None:
                process.kill()

    with ThreadPoolExecutor(1) as reader, subprocess.Popen([*driver, CONSOLE], cwd=ROOT, **pipes) as process:
        try:
            process.stdin.write(b"a\r\n\n")
            process.stdin.flush()
            # The program writes a response without a newline and then tries to read again.
            expected = b"[a][]"
            output = reader.submit(process.stdout.read, len(expected)).result(timeout=15)
            if output != expected:
                raise RuntimeError(f"Unexpected output before EOF: {output!r}")

            process.stdin.write("Grüße".encode("utf-8"))
            process.stdin.close()
            code = process.wait(timeout=15)
            result = (code, process.stdout.read(), process.stderr.read())
            if result != (0, "[Grüße]\n".encode("utf-8"), b"fertig\n"):
                raise RuntimeError(f"Unexpected result after EOF: {result!r}")
        finally:
            if process.poll() is None:
                process.kill()
    print("Live console input, output before EOF, and redirected input passed.")


def generate_c(compiler, source, output, *, release=False):
    mode = ["--release"] if release else []
    subprocess.run([compiler, "c", *mode, STD, source, output], cwd=ROOT,
                   input=b"", check=True, timeout=120)


def build_native(source, executable):
    # M52: CRES_SANITIZE gilt auch für die hier von Hand gebauten Programme (mit cl nur address)
    sanitize = os.environ.get("CRES_SANITIZE", "")
    if WINDOWS:
        san = ["/fsanitize=address", "/Z7", "/DCRES_SANITIZE"] if sanitize else []
        command = [
            "cl.exe", "/nologo", "/std:c17", "/utf-8", "/O1", *san, "/I", RUNTIME,
            source, RUNTIME / "cres_rt.c", f"/Fe:{executable}",
            "/link", "/STACK:16777216", *(["/DEBUG"] if sanitize else []),
        ]
    else:
        san = [f"-fsanitize={sanitize}", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer", "-g",
               "-DCRES_SANITIZE"] if sanitize else []
        if "address" in sanitize:
            san.append("-fno-sanitize-address-use-after-scope")    # wie crescc (Toolchain)
        command = [
            "gcc", "-std=c17", "-D_POSIX_C_SOURCE=200809L", "-O1", "-pthread", *san,
            "-I", RUNTIME, source, RUNTIME / "cres_rt.c", "-lm", "-ldl", "-o", executable,
        ]
    subprocess.run(command, cwd=source.parent, check=True, timeout=1200)


def build_test_libraries():
    """The C libraries of chapter 15 (conformance/ch15_c_interop/native/*.c) as `crescc test` builds
    them, for checks that run tests of chapter 15 on their own; a library that exists stays."""
    native = CONFORMANCE / "ch15_c_interop/native"
    out = native / "build"
    out.mkdir(exist_ok=True)
    for source in sorted(native.glob("*.c")):
        name = source.stem
        library = out / (f"{name}.dll" if WINDOWS else f"lib{name}.dylib" if sys.platform == "darwin" else f"lib{name}.so")
        if library.is_file():
            continue
        if WINDOWS:
            command = ["cl.exe", "/nologo", "/LD", "/O2", "/std:c17", "/utf-8", source, f"/Fe{library}", f"/Fo{out}\\"]
        else:
            command = ["gcc", "-std=c17", "-O2", "-shared", "-fPIC", "-pthread", source, "-o", library]
        subprocess.run(command, cwd=out, check=True, timeout=600)


def check_callbacks(crescc):
    """M60 (F1, profile ffi): function values that C holds are roots of the invariant check; before,
    a value captured by a stored callback had no own reference (I-1). Part of `native`, because the
    tests need the C library of chapter 15 and with it a C compiler."""
    build_test_libraries()
    callbacks = CONFORMANCE / "ch15_c_interop/runtime"
    for name in ("l19_callback_numbers", "l20_callback_text", "l21_callback_nested", "l22_callback_stored",
                 "l23_callback_exception", "l24_callback_program_error"):
        head = (callbacks / name / "cres.yaml").read_text(encoding="utf-8")
        want = re.search(r"Exit-Code (\d+)", head)
        for flags in (["--check-invariants"], ["--check-invariants", "--release"]):
            r = subprocess.run([str(crescc), "run", "--interp", *flags, str(callbacks / name)], cwd=ROOT,
                               capture_output=True, timeout=300)
            err = r.stderr.decode("utf-8", "replace")
            if "invariant checking" in err or (want and r.returncode != int(want.group(1))):
                raise RuntimeError(f"crescc run --interp {flags} {name} returned {r.returncode}: {err[-400:]}")
    print("Callback tests in cresi with invariant checking passed.")


def check_variables(crescc):
    """M64 (R-15.32): which entries with ${NAME} are allowed. The variables are not set: they are read
    only when the library is built. With cresc, too, if it has been built."""
    good = ["${A}", "${A}/x", "${az}/x", "${AZ}/x", "${09}", "${_}/x/y", "${a_Z9}/include"]
    bad = ["${}", "${}/x", "x${A}", "./${A}", "${A}x", "${A}/${B}", "${A", "$${A}", "${A-B}", "${A B}/x", "${ä}"]
    compilers = [crescc] + ([cresc()] if cresc() else [])
    with tempfile.TemporaryDirectory(prefix="cres-variables-") as directory:
        app = Path(directory).resolve() / "app"
        write(app / "native/one.cpp", 'extern "C" long long tn_one() { return 1; }\n')
        write(app / "src/main.cres", 'extern("tnative") class Lib {\npublic:\n    static i64 tn_one();\n}\n\n'
              "i32 main(string[] args) {\n    return 0;\n}\n")
        for key in ("include", "libPaths", "binPaths"):
            for entry in good + bad:
                write(app / "cres.yaml", "name: app\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nsources:\n"
                      "  - src\nnative: true\nnativeLibraries:\n  - name: tnative\n    sources: [native/one.cpp]\n"
                      f"    {key}: [\"{entry}\"]\n")
                for compiler in compilers:
                    std = [str(STD)]
                    r = subprocess.run([str(compiler), "diagnose", *std, str(app)], cwd=directory, capture_output=True, timeout=300)
                    found = (r.stdout + r.stderr).decode("utf-8", "replace")
                    if ("R-15.32" in found) != (entry in bad) or (entry in good and r.returncode != 0):
                        raise RuntimeError(f"{compiler.name} diagnose, {key} {entry}: {(r.returncode, found)!r}")
        # R-15.19: an entry without sources names a library that is already built
        for key in ("include: [native]", "defines: [A]", "libs: [m]", "libPaths: [native]", "binPaths: [native]",
                    "cppStandard: 17", "shared: true", "dynamicRuntime: true"):
            write(app / "cres.yaml", "name: app\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nsources:\n"
                  f"  - src\nnative: true\nnativeLibraries:\n  - name: tnative\n    {key}\n")
            for compiler in compilers:
                r = subprocess.run([str(compiler), "diagnose", str(STD), str(app)], cwd=directory, capture_output=True, timeout=300)
                found = (r.stdout + r.stderr).decode("utf-8", "replace")
                if "R-15.19" not in found or "require sources" not in found:
                    raise RuntimeError(f"{compiler.name} diagnose, {key} without sources: {(r.returncode, found)!r}")
    print(f"Directories with a variable: {len(good)} forms allowed, {len(bad)} rejected.")


def check_cpp_messages(crescc):
    """M64: two projects bind libraries of the same name with the same symbol (R-15.20: the message
    names the projects), a package with another runtime (R-15.33) and the C++ compiler that belongs to
    CRES_CC (R-15.30)."""
    with tempfile.TemporaryDirectory(prefix="cres-messages-") as directory:
        work = Path(directory).resolve()

        def project(path, name, lib, extra="", kind="library"):
            entry = "main: src/main.cres\n" if kind == "executable" else ""
            return (f"name: {name}\nversion: 0.1.0\ntype: {kind}\n{entry}sources:\n  - src\nnative: true\n"
                    f"nativeLibraries:\n  - name: {lib}\n    sources: [native/one.cpp]\n{extra}")

        def build(app, env=None):
            r = subprocess.run([str(crescc), "build", "--release", "-o", str(work / f"out{EXE_SUFFIX}"), str(app)], cwd=work,
                               env=dict(os.environ, **(env or {})), capture_output=True, timeout=600)
            return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")

        def want(what, got, text):
            if got[0] != 1 or text not in got[1]:
                raise RuntimeError(f"C++ messages, {what}: {got!r}")

        clash = work / "clash"
        for part in ("one", "two"):
            write(clash / part / "cres.yaml", project(clash / part, f"acme.{part}", "util"))
            write(clash / part / "native/one.cpp", 'extern "C" long long cm_same() { return 1; }\n')
            write(clash / part / "src/acme" / part / f"{part.capitalize()}.cres", f"package acme.{part};\n\nextern(\"util\") class Lib {{\npublic:\n"
                  f"    static i64 cm_same();\n}}\n\nexport class {part.capitalize()} {{\npublic:\n"
                  "    static i64 get() {\n        return Lib::cm_same();\n    }\n}\n")
        write(clash / "cres.yaml", "name: app\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nsources:\n  - src\n"
              "dependencies:\n  - name: acme.one\n    path: one\n    allowNative: true\n"
              "  - name: acme.two\n    path: two\n    allowNative: true\n")
        write(clash / "src/main.cres", "using acme.one.One;\nusing acme.two.Two;\n\ni32 main(string[] args) {\n"
              "    print((One::get() + Two::get()).toString());\n    return 0;\n}\n")
        want("same symbol", build(clash), '"util" of acme.one, "util" of acme.two are bound into one program')

        app = work / "app"
        write(app / "src/main.cres", 'extern("tone") class Lib {\npublic:\n    static i64 cm_one();\n}\n\n'
              "i32 main(string[] args) {\n    print(Lib::cm_one().toString());\n    return 0;\n}\n")
        if WINDOWS:
            home = work / "installed"
            home.mkdir()
            write(work / "part.cpp", '#include <string>\nstd::string cm_part() { return "part"; }\n')
            for command in (["cl.exe", "/nologo", "/c", "/EHsc", "/MD", "part.cpp"],
                            ["lib.exe", "/nologo", "/OUT:" + str(home / "part.lib"), "part.obj"]):
                subprocess.run(command, cwd=work, check=True, capture_output=True, timeout=600)
            write(app / "native/one.cpp", "#include <string>\nstd::string cm_part();\n"
                  'extern "C" long long cm_one() { return (long long)cm_part().size(); }\n')
            entry = "    libPaths: [\"${CM_HOME}\"]\n    libs: [part]\n"
            for extra in ("", "    shared: true\n"):
                write(app / "cres.yaml", project(app, "app", "tone", entry + extra, "executable"))
                want(f"other runtime {extra.strip()}", build(app, {"CM_HOME": str(home)}),
                     "A C++ library that is already built uses a different runtime")
            write(app / "cres.yaml", project(app, "app", "tone", entry + "    shared: true\n    dynamicRuntime: true\n", "executable"))
            got = build(app, {"CM_HOME": str(home)})
            if got[0] != 0:
                raise RuntimeError(f"C++ messages, the same runtime: {got!r}")
        else:
            write(app / "native/one.cpp", 'extern "C" long long cm_one() { return 1; }\n')
            write(app / "cres.yaml", project(app, "app", "tone", kind="executable"))
            tools = work / "tools"
            tools.mkdir()
            real = shutil.which("cc")
            for c, cxx in (("cc", "c++"), ("gcc-13", "g++-13"), ("clang-18", "clang++-18"), ("arm-none-gcc", "arm-none-g++")):
                write(tools / c, f'#!/bin/sh\nexec {real} "$@"\n')
                (tools / c).chmod(0o755)
                want(f"CRES_CC {c}", build(app, {"CRES_CC": str(tools / c), "CRES_CXX": ""}),
                     f"Cannot start the C++ compiler {tools / cxx}; install a C++ compiler or set CRES_CXX")
            want("CRES_CXX", build(app, {"CRES_CXX": str(tools / "none")}), f"Cannot start the C++ compiler {tools / 'none'};")
    print("C++ libraries: messages for the same symbol, another runtime and a missing C++ compiler.")


def check_cpp_package(crescc):
    """M64 (R-15.32, R-15.33): a C++ library that is installed outside of the project, found through
    an environment variable, with C++ types in its interface. Under Windows it is a DLL built with
    /MD, so the bridge needs `dynamicRuntime` and the DLL is found through `binPaths`."""
    with tempfile.TemporaryDirectory(prefix="cres-package-") as directory:
        work = Path(directory).resolve()
        home = work / "installed"
        for name in ("include", "lib", "bin"):
            (home / name).mkdir(parents=True)
        (home / "include/shape.hpp").write_text(
            "#pragma once\n#include <string>\n#include <vector>\n"
            "#ifndef _WIN32\n#define SHAPE_API\n#elif defined(SHAPE_BUILD)\n#define SHAPE_API __declspec(dllexport)\n"
            "#else\n#define SHAPE_API __declspec(dllimport)\n#endif\n"
            "class SHAPE_API Shape {\npublic:\n    explicit Shape(int n);\n    ~Shape();\n    std::string name() const;\n"
            "    std::vector<int> sides(int from) const;\nprivate:\n    struct Data;\n    Data* data;\n};\n", encoding="utf-8")
        source = work / "shape.cpp"
        source.write_text(
            "#include <shape.hpp>\n#include <stdexcept>\nstruct Shape::Data { std::string name; int n; };\n"
            "Shape::Shape(int n) : data(nullptr) {\n    if (n < 0) throw std::invalid_argument(\"no shape\");\n"
            "    data = new Data{std::string(40, 's'), n};\n}\nShape::~Shape() { delete data; }\n"
            "std::string Shape::name() const { return data->name; }\n"
            "std::vector<int> Shape::sides(int from) const { return std::vector<int>(data->n, from); }\n", encoding="utf-8")
        if WINDOWS:
            command = ["cl.exe", "/nologo", "/EHsc", "/std:c++17", "/MD", "/O2", "/LD", "/DSHAPE_BUILD", "/I", home / "include", source,
                       f"/Fe{home / 'bin' / 'shape.dll'}", "/link", f"/IMPLIB:{home / 'lib' / 'shape.lib'}"]
        else:
            library = "libshape.dylib" if sys.platform == "darwin" else "libshape.so"
            name = ["-install_name", f"@rpath/{library}"] if sys.platform == "darwin" else []
            command = [os.environ.get("CRES_CXX") or "c++", "-std=gnu++17", "-O2", "-fPIC", "-shared", "-I", home / "include", source,
                       "-o", home / "lib" / library, *name]
        subprocess.run(command, cwd=work, check=True, timeout=600)
        app = work / "app"
        entry = ("name: app\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nsources:\n  - src\nnative: true\n"
                 "nativeLibraries:\n  - name: tshape\n    sources: [native/bridge.cpp]\n"
                 "    include:\n      - ${SHAPE_HOME}/include\n    libPaths: [\"${SHAPE_HOME}/lib\"]\n"
                 "    libs: [shape]\n    shared: true\n    dynamicRuntime: true\n")
        dlls = "    binPathsWindows: [\"${SHAPE_HOME}/bin\"]\n"
        write(app / "cres.yaml", entry + dlls)
        write(app / "native/bridge.cpp", '#include <shape.hpp>\nextern "C" {\n'
              "Shape* sh_new(int n) { return new Shape(n); }\nvoid sh_free(Shape* s) { delete s; }\n"
              "long long sh_sum(const Shape* s) {\n    long long r = (long long)s->name().size();\n"
              "    for (int x : s->sides(10)) r += x;\n    return r;\n}\n}\n")
        write(app / "src/main.cres", 'extern("tshape") handle Shape(sh_free);\n\nextern("tshape") class S {\npublic:\n'
              "    static own Shape? sh_new(i32 n);\n    static i64 sh_sum(Shape s);\n}\n\ni32 main(string[] args) {\n"
              "    Shape? s = S::sh_new(args.length == 0 ? 3 : -1);\n    if (s != null) {\n"
              "        print(S::sh_sum(s).toString());\n    }\n    return 0;\n}\n")
        modes = ([], ["--release"], ["--interp"])

        def go(value, mode, *args):
            env = {k: v for k, v in os.environ.items() if k != "SHAPE_HOME"}
            if value is not None:
                env["SHAPE_HOME"] = str(value)
            r = subprocess.run([str(crescc), "run", *mode, str(app), "--", *args], cwd=work, env=env, capture_output=True, timeout=600)
            return r.returncode, r.stdout.decode("utf-8", "replace").strip(), r.stderr.decode("utf-8", "replace")

        def want(what, got, code, out, err):
            if (code is not None and got[0] != code) or (code is None and got[0] == 0) or got[1] != out or err not in got[2]:
                raise RuntimeError(f"C++ package, {what}: {got!r}")

        for mode in modes:
            want(f"run {mode}", go(home, mode), 0, "70", "")
            want(f"exception {mode}", go(home, mode, "x"), 2, "", "NativeError: A C++ exception left sh_new: no shape")
            want(f"no variable {mode}", go(None, mode), 1, "", "include names ${SHAPE_HOME}/include, but the environment variable SHAPE_HOME is not set")
            want(f"relative {mode}", go("installed", mode), 1, "", "SHAPE_HOME is not an absolute path")
            want(f"no directory {mode}", go(work / "gone", mode), 1, "", "gone/include does not exist")
        if WINDOWS:
            write(app / "cres.yaml", entry)
            for mode in modes:
                want(f"no DLL {mode}", go(home, mode), None, "", "binPaths in nativeLibraries names directories with DLLs")
            write(app / "cres.yaml", (entry + dlls).replace("    dynamicRuntime: true\n", ""))
            want("other runtime", go(home, []), 0, "70", "")
            # R-15.33: without dynamicRuntime the library contains its runtime, with it it needs the DLL
            for text, needs in ((entry + dlls, True), ((entry + dlls).replace("    dynamicRuntime: true\n", ""), False)):
                write(app / "cres.yaml", text)
                out = work / f"out{needs}"
                out.mkdir()
                subprocess.run([str(crescc), "build", "--release", "-o", str(out / "app.exe"), str(app)], cwd=work, check=True,
                               env=dict(os.environ, SHAPE_HOME=str(home)), capture_output=True, timeout=600)
                built = list(out.glob("tshape*.dll"))
                if len(built) != 1 or (b"VCRUNTIME140" in built[0].read_bytes().upper()) != needs:
                    raise RuntimeError(f"C++ package, runtime of the bridge with dynamicRuntime {needs}: {built}")
    print("C++ package outside of the project: found through its variable, clear messages without it.")


def check_native(compiler):
    cases = [
        ("arguments", ARGUMENTS, True, ["Ada", "two words"], 0, "2\nAda\ntwo words\n", ""),
        ("division", DIVISION, False, [], 2, "vorher\n", "DivisionError: Division by zero"),
    ]
    for name, source, expected in (
        ("json-tree", "l41_json_tree.cres", "JSON tree OK\n"),
        ("json-errors", "l42_json_errors.cres", "JSON errors OK\n"),
        ("json-depth", "l43_json_depth.cres", "JSON depth OK\n"),
    ):
        for mode in ("debug", "release"):
            cases.append((f"{name}-{mode}", JSON_RUNTIME / source, mode == "release", [], 0, expected, ""))
    for name, source, release, args, exit_code, stdout, stderr in cases:
        print(f"Building native {name} test", flush=True)
        with tempfile.TemporaryDirectory(prefix="cres-native-") as directory:
            work = Path(directory)
            generated = work / f"{name}.c"
            executable = work / f"{name}{EXE_SUFFIX}"
            generate_c(compiler, source, generated, release=release)
            build_native(generated, executable)

            mode = ["--release"] if release else []
            expected = run([compiler, "run", "--interp", *mode, source, "--", *args], cwd=work)
            actual = run([executable, *args], cwd=work)
            if actual != expected:
                raise RuntimeError(f"{name}: native {actual!r} differs from interpreter {expected!r}")
            code, out, err = actual
            if code != exit_code or out != stdout or not err.startswith(stderr) or (stderr == "" and err):
                raise RuntimeError(f"{name}: unexpected native result {actual!r}")
            print(f"Native {name} test passed.")
    check_callbacks(compiler)
    system_check.check_system(("native",), compiler, None)
    library_check.check_libraries(compiler, cresc())
    project_check.check_builds(compiler)
    check_variables(compiler)
    check_cpp_messages(compiler)
    check_cpp_package(compiler)


GEO_V1 = """package acme.geo;

export class Point {
public:
    i32 x;
    constructor(i32 x) {
        this.x = x;
    }
    i32 twice() {
        return x * 2;
    }
private:
    i32 secret() {
        return 7;
    }
}
"""

APP_MAIN = """using acme.geo.Point;

i32 main(string[] args) {
    Point p = new Point(21);
    print(p.twice().toString());
    return 0;
}
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def library_yaml(version, extra=""):
    return f"name: acme.geo\nversion: {version}\ntype: library\nsources:\n  - src\n{extra}"


def check_registry(compiler):
    """publish, withdraw and lock of crescc with a registry in the file system (M9)."""
    crescc = [str(compiler)]
    env_backup = os.environ.pop("CRES_REGISTRY", None)
    try:
        with tempfile.TemporaryDirectory(prefix="cres-registry-") as directory:
            work = Path(directory)
            registry = work / "registry"
            registry.mkdir()
            lib = work / "geo"
            source = lib / "src/acme/geo/Point.cres"

            def publish(version, text, code, message):
                write(lib / "cres.yaml", library_yaml(version))
                write(source, text)
                expect_any([*crescc, "publish", "--registry", registry, lib], code, message)

            publish("1.0.0", GEO_V1, 0, "Published acme.geo 1.0.0")
            if not (registry / "acme.geo/1.0.0/src/acme/geo/Point.cres").is_file():
                raise RuntimeError("publish did not copy the source file")
            publish("1.0.0", GEO_V1, 1, "already published")
            added = GEO_V1.replace("private:", "    i32 half() {\n        return x / 2;\n    }\nprivate:")
            publish("1.0.1", added, 1, "needs a new minor version (1.1.0")
            publish("1.1.0", added, 0, "Published acme.geo 1.1.0")
            removed = added.replace("    i32 twice() {\n        return x * 2;\n    }\n", "")
            publish("1.2.0", removed, 1, "needs a new major version (2.0.0")
            publish("2.0.0", removed, 0, "Published acme.geo 2.0.0")
            publish("2.0.1", removed.replace("return 7;", "return 8;"), 0, "Published acme.geo 2.0.1")

            write(lib / "cres.yaml", library_yaml("2.1.0", "dependencies:\n  - name: other\n    path: ../other\n"))
            expect_any([*crescc, "publish", "--registry", registry, lib], 1, "cannot have path dependencies")
            write(lib / "cres.yaml", library_yaml("2.1.0").replace("acme.geo", "geo"))
            expect_any([*crescc, "publish", "--registry", registry, lib], 1, "")

            app = work / "app"
            write(app / "cres.yaml", "name: app\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\n"
                  "sources:\n  - src\nregistry: ../registry\ndependencies:\n  - name: acme.geo\n    version: \"1.0\"\n")
            write(app / "src/main.cres", APP_MAIN)
            expect_any([*crescc, "lock", app], 0, "cres.lock: 1 libraries")
            first = (app / "cres.lock").read_bytes()
            if b"version: 1.0.0" not in first:
                raise RuntimeError(f"lock chose the wrong version:\n{first.decode()}")
            expect_any([*crescc, "lock", app], 0, "cres.lock: 1 libraries")
            if (app / "cres.lock").read_bytes() != first:
                raise RuntimeError("cres.lock is not reproducible")
            _, out, _ = expect_output([*crescc, "lock", "--stdout", app], 0, "version: 1.0.0")
            if out.encode("utf-8") != first.replace(b"\r\n", b"\n"):
                raise RuntimeError("cres.lock differs from lock --stdout")
            rust = cresc()
            if rust:
                code, out, err = run([rust, "lock", "--stdout", app])
                if code != 0 or out.encode("utf-8") != first.replace(b"\r\n", b"\n"):
                    raise RuntimeError(f"cresc lock differs from crescc lock: {(code, out, err)!r}")
            expect_any([*crescc, "run", app], 0, "42")

            expect_any([*crescc, "withdraw", "--registry", registry, "acme.geo", "1.0.0"], 0, "Withdrew acme.geo 1.0.0")
            if not (registry / "acme.geo/1.0.0.withdrawn").is_file():
                raise RuntimeError("withdraw did not mark the version")
            expect_any([*crescc, "run", app], 0, "42")
            code, out, _ = run([*crescc, "lock", "--stdout", app])
            if code != 0 or "version: 1.1.0" not in out:
                raise RuntimeError(f"lock should skip the withdrawn version: {(code, out)!r}")

            published = registry / "acme.geo/1.0.0/src/acme/geo/Point.cres"
            published.write_bytes(published.read_bytes().replace(b"x * 2", b"x * 3"))
            expect_any([*crescc, "build", "-o", work / f"program{EXE_SUFFIX}", app], 1, "the library has changed")

            # M35 (R-11.29, R-15.20): the C files of a library with nativeLibraries are published
            # with it and are part of its checksum
            nat = work / "nat"
            write(nat / "cres.yaml", "name: acme.nat\nversion: 1.0.0\ntype: library\nsources:\n  - src\nnative: true\n"
                  "nativeLibraries:\n  - name: natc\n    sources: [native/tri.c]\n    include:\n      - native/inc\n")
            write(nat / "native/tri.c", '#include "natc.h"\n#include "local.h"\n#include "deep/more.h"\n'
                  "long long nat_triple(long long x) { return x * FACTOR + MORE + LOCAL; }\n")
            write(nat / "native/local.h", "#define LOCAL 0\n")
            write(nat / "native/inc/natc.h", "#define FACTOR 3\n")
            write(nat / "native/inc/deep/more.h", "#define MORE 1\n")
            write(nat / "native/notes/size.txt", "below the directory of a source\n")
            write(nat / "native/.hidden", "not part of the library\n")
            write(nat / "docs/unused.txt", "not part of the library\n")
            write(nat / "src/acme/nat/Tri.cres", 'package acme.nat;\n\nextern("natc") class NatC {\npublic:\n'
                  "    static i64 nat_triple(i64 x);\n}\n\nexport class Tri {\npublic:\n"
                  "    static i64 of(i64 x) {\n        return NatC::nat_triple(x);\n    }\n}\n")
            expect_any([*crescc, "publish", "--registry", registry, nat], 0, "Published acme.nat 1.0.0")
            published = registry / "acme.nat/1.0.0"
            for rel in ("native/tri.c", "native/local.h", "native/inc/natc.h", "native/inc/deep/more.h", "native/notes/size.txt"):
                if not (published / rel).is_file():
                    raise RuntimeError(f"publish did not copy the C file {rel}")
            for rel in ("native/.hidden", "docs/unused.txt"):
                if (published / rel).exists():
                    raise RuntimeError(f"publish copied {rel}, which is not part of the C library")
            napp = work / "napp"
            write(napp / "cres.yaml", "name: napp\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\n"
                  "sources:\n  - src\nregistry: ../registry\ndependencies:\n  - name: acme.nat\n"
                  "    version: \"1.0\"\n    allowNative: true\n")
            write(napp / "src/main.cres", "using acme.nat.Tri;\n\ni32 main(string[] args) {\n"
                  "    print(Tri::of(4).toString());\n    return 0;\n}\n")
            expect_any([*crescc, "lock", napp], 0, "cres.lock: 1 libraries")
            locked = (napp / "cres.lock").read_bytes()
            if rust:
                code, out, err = run([rust, "lock", "--stdout", napp])
                if code != 0 or out.encode("utf-8") != locked.replace(b"\r\n", b"\n"):
                    raise RuntimeError(f"cresc lock differs from crescc lock with C files: {(code, out, err)!r}")
            expect_any([*crescc, "run", napp], 0, "13")
            expect_any([*crescc, "run", "--interp", napp], 0, "13")
            header = published / "native/inc/deep/more.h"
            header.write_text("#define MORE 2\n", encoding="utf-8")
            expect_any([*crescc, "run", napp], 1, "the library has changed")
            if rust:
                expect_any([rust, "run", napp], 1, "the library has changed")
        project_check.check_publish(compiler, rust)
    finally:
        if env_backup is not None:
            os.environ["CRES_REGISTRY"] = env_backup
    print("Registry check passed: publish, withdraw, lock and checksums, also with C files.")


TLS_DIR = CONFORMANCE / "tls"
REGISTRY_ENV = ("CRES_REGISTRY", "CRES_CACHE", "CRES_REGISTRY_TRUST")


def cache_folder(url):
    """Name of the directory of a registry in the cache (R-11.35)."""
    return re.sub(r"[^A-Za-z0-9.-]", "_", url)[:100] + "-" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]


def start_registry(crescc, directory, *extra):
    """Start crescc registry serve on a free port; returns the process and its URL."""
    command = [*crescc, "registry", "serve", "--port", "0", *[str(e) for e in extra], str(directory)]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               stdin=subprocess.DEVNULL, encoding="utf-8")
    line = process.stdout.readline().strip()
    match = re.search(r" at (https?://\S+?)/?$", line)
    if not match:
        process.kill()
        _, err = process.communicate(timeout=30)
        raise RuntimeError(f"registry serve did not start: {line!r} {err!r}")
    return process, match.group(1)


def stop_registry(process):
    process.kill()
    process.communicate(timeout=30)


def log_chain_ok(text):
    previous = "0" * 64
    for number, line in enumerate(text.splitlines(), 1):
        fields = line.split(" ")
        if len(fields) != 6 or fields[0] != str(number) or fields[5] != previous:
            return False
        previous = hashlib.sha256((line + "\n").encode("utf-8")).hexdigest()
    return True


def concurrent_fetches(url, expected, count=40):
    """Several idle connections hold workers; parallel requests are still answered quickly."""
    import socket
    import time
    import urllib.request
    host, port = url.rsplit("/", 1)[-1].rsplit(":", 1)
    idle = [socket.create_connection((host, int(port)), timeout=30) for _ in range(3)]
    try:
        start = time.monotonic()
        with ThreadPoolExecutor(16) as pool:
            bodies = list(pool.map(lambda _: urllib.request.urlopen(f"{url}/v1/log", timeout=30).read(), range(count)))
        elapsed = time.monotonic() - start
    finally:
        for s in idle:
            s.close()
    if any(b != expected for b in bodies):
        raise RuntimeError("concurrent requests returned different logs")
    if elapsed > 8:
        raise RuntimeError(f"{count} concurrent requests took {elapsed:.1f} s")


def check_registry_net(compiler):
    """The registry on the network (M18): crescc registry serve, both compilers as clients,
    the checksum log, the cache, offline builds, a rewritten log and HTTPS."""
    crescc = [str(compiler)]
    clients = [("crescc", crescc)]
    rust = cresc()
    if rust:
        clients.append(("cresc", [str(rust)]))
    saved = {name: os.environ.pop(name, None) for name in REGISTRY_ENV}
    servers = []

    def serve(*extra):
        process, url = start_registry(crescc, registry, *extra)
        servers.append(process)
        return process, url

    def each(command_tail, code, message, cache=None):
        """Run a command with every client, each with its own cache."""
        outputs = []
        for label, client in clients:
            os.environ["CRES_CACHE"] = str(cache or work / f"cache-{label}")
            c, out, err = run([*client, *[str(a) for a in command_tail]])
            if c != code or message not in out + err:
                raise RuntimeError(f"{label} {command_tail} returned {(c, out, err)!r}, "
                                   f"expected exit {code} and {message!r}")
            outputs.append(out)
        return outputs

    try:
        with tempfile.TemporaryDirectory(prefix="cres-registry-net-") as directory:
            work = Path(directory)
            registry = work / "registry"
            registry.mkdir()
            lib = work / "geo"

            def publish(version, text):
                write(lib / "cres.yaml", library_yaml(version))
                write(lib / "src/acme/geo/Point.cres", text)
                expect_any([*crescc, "publish", "--registry", registry, lib], 0, f"Published acme.geo {version}")

            publish("1.0.0", GEO_V1)
            added = GEO_V1.replace("private:", "    i32 half() {\n        return x / 2;\n    }\nprivate:")
            publish("1.1.0", added)
            expect_any([*crescc, "withdraw", "--registry", registry, "acme.geo", "1.0.0"], 0, "Withdrew acme.geo 1.0.0")
            log = (registry / "log").read_text(encoding="utf-8")
            events = [line.split(" ")[1:4] for line in log.splitlines()]
            if events != [["publish", "acme.geo", "1.0.0"], ["publish", "acme.geo", "1.1.0"],
                          ["withdraw", "acme.geo", "1.0.0"]] or not log_chain_ok(log):
                raise RuntimeError(f"unexpected checksum log:\n{log}")
            # serve legt ein fehlendes Protokoll neu an, nach Namen und Versionen geordnet
            (registry / "log").unlink()
            process, url = serve()
            log = (registry / "log").read_text(encoding="utf-8")
            events = [line.split(" ")[1:4] for line in log.splitlines()]
            if events != [["publish", "acme.geo", "1.0.0"], ["withdraw", "acme.geo", "1.0.0"],
                          ["publish", "acme.geo", "1.1.0"]] or not log_chain_ok(log):
                raise RuntimeError(f"registry serve did not rebuild the log:\n{log}")

            app = work / "app"
            write(app / "cres.yaml", "name: app\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\n"
                  f"sources:\n  - src\nregistry: {url}\ndependencies:\n  - name: acme.geo\n    version: \"1.0\"\n")
            write(app / "src/main.cres", APP_MAIN)
            locks = each(["lock", "--stdout", app], 0, "version: 1.1.0")
            if len(set(locks)) != 1:
                raise RuntimeError(f"the compilers write different cres.lock files: {locks!r}")
            os.environ["CRES_CACHE"] = str(work / "cache-crescc")
            expect_any([*crescc, "lock", app], 0, "cres.lock: 1 libraries")
            each(["run", app], 0, "42")
            if not (work / "cache-crescc" / cache_folder(url) / "acme.geo/1.1.0/cres.yaml").is_file():
                raise RuntimeError("the cache does not hold acme.geo 1.1.0")
            concurrent_fetches(url, log.encode("utf-8"))
            stop_registry(process)

            # ohne Netz aus dem Zwischenspeicher, ohne ihn ein Fehler
            each(["run", app], 0, "42")
            each(["lock", "--stdout", app], 0, "version: 1.1.0")
            each(["run", app], 1, "cannot be reached and nothing is cached", cache=work / "empty-cache")

            # ein umgeschriebenes Protokoll wird abgelehnt
            lines = log.splitlines(keepends=True)
            sum_110 = lines[2].split(" ")[4]
            second = f"2 publish acme.geo 1.1.0 {sum_110} {hashlib.sha256(lines[0].encode()).hexdigest()}\n"
            (registry / "log").write_bytes((lines[0] + second).encode("utf-8"))
            process, url2 = serve()
            write(app / "cres.yaml", (app / "cres.yaml").read_text(encoding="utf-8").replace(url, url2))
            for label, _ in clients:
                old = work / f"cache-{label}" / cache_folder(url)
                new = work / f"cache-{label}" / cache_folder(url2)
                if old != new:
                    shutil.copytree(old, new)
            each(["lock", "--stdout", app], 1, "has been rewritten")
            stop_registry(process)
            (registry / "log").write_bytes(log.encode("utf-8"))

            # eine veränderte Datei passt nicht mehr zu Protokoll und Manifest
            point = registry / "acme.geo/1.1.0/src/acme/geo/Point.cres"
            original = point.read_bytes()
            point.write_bytes(original.replace(b"x * 2", b"x * 3"))
            process, url3 = serve()
            write(app / "cres.yaml", (app / "cres.yaml").read_text(encoding="utf-8").replace(url2, url3))
            each(["lock", "--stdout", app], 1, "does not match", cache=work / "fresh-cache")
            stop_registry(process)
            point.write_bytes(original)

            # HTTPS mit eigener Zertifizierungsstelle und einer Bibliothek von einigen MB
            big = "package acme.geo;\n" + "".join(f"// Zeile {i:07d} " + "x" * 60 + "\n" for i in range(45000))
            write(lib / "src/acme/geo/Data.cres", big)
            publish("1.1.1", added)
            (lib / "src/acme/geo/Data.cres").unlink()
            if (registry / "acme.geo/1.1.1/src/acme/geo/Data.cres").stat().st_size < 3_000_000:
                raise RuntimeError("the large library was not published")
            process, url4 = serve("--cert", TLS_DIR / "localhost.pem", "--key", TLS_DIR / "localhost.key")
            secure = url4.replace("127.0.0.1", "localhost")
            if not secure.startswith("https://localhost:"):
                raise RuntimeError(f"unexpected URL {url4}")
            # die kleinste passende Version wird gewählt (R-11.28): 1.1.1 verlangen
            write(app / "cres.yaml", (app / "cres.yaml").read_text(encoding="utf-8").replace(url3, secure)
                  .replace('version: "1.0"', 'version: "1.1.1"'))
            (app / "cres.lock").unlink()
            each(["lock", "--stdout", app], 1, "cannot be reached", cache=work / "tls-untrusted")
            os.environ["CRES_REGISTRY_TRUST"] = str(TLS_DIR / "ca.pem")
            each(["lock", "--stdout", app], 0, "version: 1.1.1", cache=work / "tls-cache")
            each(["run", app], 0, "42", cache=work / "tls-cache")
            stop_registry(process)
            del os.environ["CRES_REGISTRY_TRUST"]

            # http nur auf dieser Maschine
            write(app / "cres.yaml", (app / "cres.yaml").read_text(encoding="utf-8").replace(secure, "http://example.org"))
            each(["lock", "--stdout", app], 1, "only allowed for a registry on this machine")

        def serve_directory(folder):
            process, url = start_registry(crescc, folder)
            servers.append(process)
            return url

        project_check.check_network(compiler, rust, serve_directory)
    finally:
        for process in servers:
            if process.poll() is None:
                stop_registry(process)
        for name, value in saved.items():
            os.environ.pop(name, None)
            if value is not None:
                os.environ[name] = value
    names = " and ".join(label for label, _ in clients)
    print(f"Registry network check passed with {names}: serve, concurrent clients, log, cache, offline, "
          "rewritten log, changed file and HTTPS with a library of several MB.")


COMPILER_SOURCES = ["cres-compiler/src", "cres-compiler/front/src", "cres-compiler/interp/src"]
FMT_TREES = ["conformance", "cres-grammar/tests", *COMPILER_SOURCES, "cresc/std"]
FMT_SYMBOLS = ["debug,windows", "release,linux", "debug,TRACE,macos"]
POSITION = re.compile(r" @\d+:\d+$|^Line \d+:\d+ | end=\d+:\d+", re.M)


def syntax_dump(crescc, symbols, path):
    """Syntax tree (or first error) without positions."""
    code, out, err = run([str(crescc), "ast", symbols, str(path)])
    return POSITION.sub("", out + err)


# Samples for `crescc fmt`: input -> output (T-1.3, T-1.6, T-1.7). Every output is stable.
FMT_SAMPLES = {
    # a byte order mark at the start is not part of the text (R-11.1) and goes away
    "byte_order_mark_start": ("\ufeffclass A {\n    i32 x;\n}\n", "class A {\n    i32 x;\n}\n"),
    # the blank line belongs to the comment, not to the {
    "comment_blank": ("class A {\n    // section\n\n    i32 x;\n}\n",
                      "class A {\n    // section\n\n    i32 x;\n}\n"),
    "block_comment_blank": ("class A {\n\n    /* section\n       two */\n\n\n    i32 x;\n}\n",
                            "class A {\n    /* section\n       two */\n\n    i32 x;\n}\n"),
    # a switch that does not start its statement
    "switch_if": ("class A {\nvoid f(bool a, i32 b) {\nif (a) switch (b) {\ncase 1:\ng();\ndefault:\nh();\n}\ng();\n}\n}\n",
                  "class A {\n    void f(bool a, i32 b) {\n        if (a) switch (b) {\n            case 1:\n"
                  "                g();\n            default:\n                h();\n        }\n        g();\n    }\n}\n"),
    "switch_else": ("class A {\nvoid f(bool a, i32 b) {\nif (a) {\ng();\n} else switch (b) {\ncase 1:\ng();\n}\ng();\n}\n}\n",
                    "class A {\n    void f(bool a, i32 b) {\n        if (a) {\n            g();\n        } else switch (b) {\n"
                    "            case 1:\n                g();\n        }\n        g();\n    }\n}\n"),
    "switch_case": ("class A {\nvoid f(i32 x, i32 y) {\nswitch (x) {\ncase 1: switch (y) {\ncase 2:\ng();\n}\ndefault:\nh();\n}\n}\n}\n",
                    "class A {\n    void f(i32 x, i32 y) {\n        switch (x) {\n            case 1: switch (y) {\n"
                    "                case 2:\n                    g();\n            }\n            default:\n"
                    "                h();\n        }\n    }\n}\n"),
    # a switch in the condition of an if, in a lambda and before another block
    "switch_lambda": ("class A {\nvoid f() {\nvar g = (i32 x) => {\nswitch (x) {\ncase 1:\nreturn 1;\n}\nif (x > 1) {\nreturn 2;\n}\nreturn 3;\n};\n}\n}\n",
                      "class A {\n    void f() {\n        var g = (i32 x) => {\n            switch (x) {\n                case 1:\n"
                      "                    return 1;\n            }\n            if (x > 1) {\n                return 2;\n            }\n"
                      "            return 3;\n        };\n    }\n}\n"),
    # a header over several lines: the body counts from the start of the statement
    "header": ("class A {\nvoid f() {\nfor (i32 i = 0;\ni < 3;\ni++) {\ng();\n}\n}\n}\n",
               "class A {\n    void f() {\n        for (i32 i = 0;\n            i < 3;\n            i++) {\n"
               "            g();\n        }\n    }\n}\n"),
    # text in an inactive branch: kept from the first line that cannot be split into tokens, and
    # without influence on the lines after #endif
    "branch_comment": ("#if release\nthis is /* no comment  \n  kept as { it is\t\n#endif\ni32   main(string[] args) { return 0; }\n",
                       "#if release\nthis is /* no comment\n  kept as { it is\n#endif\ni32 main(string[] args) { return 0; }\n"),
    "branch_text": ("class A {\n#if release\nvoid f({\n   \"open {\n     x;\n#else\nvoid f() {\n#endif\ng();\n}\n}\n",
                    "class A {\n#if release\n    void f({\n   \"open {\n     x;\n#else\n    void f() {\n#endif\n        g();\n    }\n}\n"),
    # a comment that closes in its branch is one, also over lines that look like directives
    "branch_closed": ("#if release\n/* a\n   b */ i32   x;\n#endif\nclass A { }\n",
                      "#if release\n/* a\n   b */ i32 x;\n#endif\nclass A { }\n"),
    "comment_bracket": ("class A {\nvoid f() {\ng(/* one */1, 2 /* two */);\n}\n}\n",
                        "class A {\n    void f() {\n        g( /* one */ 1, 2 /* two */ );\n    }\n}\n"),
    # one space after the head of an if, while or for, whatever follows (T-1.8): a ( or [ there
    # belongs to no call or index. After any other ) there is none, also inside a head
    "after_head": ("class A {\nvoid f() {\nif (a)(x, y) = (y, x);\nif (a) [1, 2].seq().forEach(h);\nif (g(a)(b))g(1) (2);\n"
                   "while (a)(p ?? q).run();\ndo ++i; while (a);\nfor (;;)++i;\nfor (i64 k : v)x = k;\n"
                   "for (i64 k :\nv)(x, y) = (y, k);\nif /* c */ (a)return;\nif (a) /* d */ (x, y) = (y, x);\n"
                   "if (a) { } else if ((a) && (b))(x, y) = (y, x);\n}\n}\n",
                   "class A {\n    void f() {\n        if (a) (x, y) = (y, x);\n        if (a) [1, 2].seq().forEach(h);\n"
                   "        if (g(a)(b)) g(1)(2);\n        while (a) (p ?? q).run();\n        do ++i; while (a);\n"
                   "        for (;;) ++i;\n        for (i64 k : v) x = k;\n        for (i64 k :\n            v) (x, y) = (y, k);\n"
                   "        if /* c */ (a) return;\n        if (a) /* d */ (x, y) = (y, x);\n"
                   "        if (a) { } else if ((a) && (b)) (x, y) = (y, x);\n    }\n}\n"),
    # a head that opens before #if and closes in both branches
    "after_head_branch": ("class A {\nvoid f() {\nif (a\n#if debug\n&& b)(x, y) = (y, x);\n#else\n)(x, y) = (y, x);\n#endif\n}\n}\n",
                          "class A {\n    void f() {\n        if (a\n#if debug\n            && b) (x, y) = (y, x);\n#else\n"
                          "        ) (x, y) = (y, x);\n#endif\n    }\n}\n"),
    # an assignment after a bracket; ??= is no token and stays together
    "assignment": ("class A {\nvoid f() {\n(x, y)=(y, x);\nv[0]=1;\nx ??= 1;\n}\n}\n",
                   "class A {\n    void f() {\n        (x, y) = (y, x);\n        v[0] = 1;\n        x ??= 1;\n    }\n}\n"),
}
# Outside the branches of #if every token must be readable; otherwise the file stays as it is (T-1.10)
FMT_REFUSED = {
    "open_text": ("class A {\nvoid f() {\nstring s = \"abc {;\nif (a) {\ng();\n}\n}\n}\n", ":3:11 ", "string literal"),
    "open_comment": ("class A { /* open\n", ":1:10 ", "unterminated block comment"),
    "byte_order_mark": ("class A {\n\ufeffi32 x;\n}\n", ":2:0 ", "unexpected character"),
    "escape": ("class A {\nstring s = \"\\q\";\n}\n", ":2:12 ", "invalid escape sequence"),
    "after_branch": ("#if release\n\"open\n#endif\nclass A {\nstring s = \"abc;\n}\n", ":5:11 ", "string literal"),
}
FMT_ERROR = re.compile(r"error (.+\.cres):\d+:\d+ \S")


def check_fmt_samples(crescc, work):
    """What `crescc fmt` makes of single files, and which ones it leaves alone."""
    for name, (text, expect) in FMT_SAMPLES.items():
        for eol in ("\n", "\r\n"):
            path = work / f"{name}.cres"
            path.write_bytes(text.replace("\n", eol).encode("utf-8"))
            for turn in (1, 2):
                code, out, err = run([str(crescc), "fmt", str(path)])
                got = path.read_bytes().decode("utf-8")
                if code != 0 or out or err or got != expect.replace("\n", eol):
                    raise RuntimeError(f"crescc fmt on {name} (run {turn}): {(code, out, err)!r}, {got!r}")
    # --check names a file whose only fault is the byte order mark
    marked = work / "marked.cres"
    marked.write_bytes("\ufeffclass A { }\n".encode("utf-8"))
    code, out, err = run([str(crescc), "fmt", "--check", str(marked)])
    if code != 1 or out.strip() != str(marked) or err:
        raise RuntimeError(f"crescc fmt --check on a file with a byte order mark returned {(code, out, err)!r}")
    for name, (text, place, message) in FMT_REFUSED.items():
        path = work / f"{name}.cres"
        for mode in ([], ["--check"]):
            path.write_bytes(text.encode("utf-8"))
            code, out, err = run([str(crescc), "fmt"] + mode + [str(path)])
            if code != 1 or out or err.count(f"{path}{place}") != 1 or message not in err \
                    or path.read_bytes() != text.encode("utf-8"):
                raise RuntimeError(f"crescc fmt {mode} on {name} returned {(code, out, err)!r}")
    # Every message names the path once
    missing = work / "missing.cres"
    broken = work / "broken.cres"
    broken.write_bytes(b"class A { } // \xff\n")
    for path in (missing, broken):
        code, out, err = run([str(crescc), "fmt", str(path)])
        if code != 1 or out or err.count(path.name) != 1:
            raise RuntimeError(f"crescc fmt on {path.name} returned {(code, out, err)!r}")
    # Large files with characters outside ASCII: the time grows with the size (run() has a limit)
    line = "Größe über alles, nämlich so"
    for name, text in {
        "large_comment": "/*\n" + f"   {line}\n" * 40000 + "*/\nclass A { }\n",
        "large_lines": "class A {\n" + f"    // {line}\n" * 40000 + "}\n",
        "large_branch": "#if release\n" + "this /* is ä not to be read\n" * 20000 + "#endif\nclass A { }\n",
    }.items():
        path = work / f"{name}.cres"
        path.write_bytes(text.encode("utf-8"))
        code, out, err = run([str(crescc), "fmt", "--check", str(path)])
        if code != 0 or out or err:
            raise RuntimeError(f"crescc fmt --check on {name} returned {(code, out[:200], err[:200])!r}")


SPLICE_USER = """class User {
public:
    i64 first() {
        return Lib::value() + 1;
    }

    i64 second() {
        return Lib::value() + 2;
    }
}
"""
SPLICE_LIB = """class Lib {
public:
    static i64 value() {
        return 40;
    }
}
"""
SPLICE_MAIN = """i32 main(string[] args) {
    User u = new User();
    Other o = new Other();
    Third t = new Third();
    print((u.first() + u.second() + o.first() + t.second()).toString());
    return 0;
}
"""


def lsp_incremental_as_full(crescc, root, texts, steps):
    """Two language servers on the project in root (file name -> text, below src), one of them with
    CRES_LSP_FULL=1. After each step (file name, new text) both must publish the same diagnostics for
    every file. Returns the diagnostics of each step per file, in the order of the names."""
    (root / "src").mkdir()
    (root / "cres.yaml").write_text("name: splice\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nsources:\n  - src\n",
                                    encoding="utf-8")
    for name, text in texts.items():
        (root / "src" / name).write_text(text, encoding="utf-8", newline="")
    clients = [LspClient(crescc), LspClient(crescc, env={"CRES_LSP_FULL": "1"})]
    uris = {}
    states = [{}, {}]

    def settle(c, state, uri):
        """Every publication up to the answer to a request, the last one per file."""
        c.next_id += 1
        c.raw(c.json.dumps({"jsonrpc": "2.0", "id": c.next_id, "method": "textDocument/hover",
                            "params": {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 0}}}))

        def accept(m):
            if m.get("method") == "textDocument/publishDiagnostics":
                state[m["params"]["uri"]] = diag_set(m["params"]["diagnostics"])
            return m.get("id") == c.next_id
        c.wait(accept)

    for c, state in zip(clients, states):
        c.request("initialize", {"processId": None, "rootUri": file_uri(root), "capabilities": {}})
        c.notify("initialized", {})
        for name, text in texts.items():
            uris[name], _ = lsp_open(c, root / "src" / name, text)
    version = 1
    results = []
    for number, (name, text) in enumerate(steps):
        version += 1
        for c, state in zip(clients, states):
            c.notify("textDocument/didChange", {"textDocument": {"uri": uris[name], "version": version},
                                                "contentChanges": [{"text": text}]})
            settle(c, state, uris[name])
        got = [[state.get(uris[n], []) for n in sorted(texts)] for state in states]
        if got[0] != got[1]:
            raise RuntimeError(f"lsp splice: step {number + 1} ({name}): incremental {got[0]!r}, full {got[1]!r}")
        results.append(got[0])
    for c in clients:
        c.request("shutdown", None)
        c.notify("exit", None)
        c.process.stdin.close()
        if c.process.wait(timeout=10 * TIME_SCALE) != 0:
            raise RuntimeError("crescc lsp did not exit cleanly")
    return results


def check_lsp_splice_reuse(crescc):
    """A method body changed in one file (the server swaps the member alone, M28), then a
    declaration changed in another file that the first one uses: the first file is checked again
    as a whole. Its swapped member carries node numbers behind those of its class; the check of
    the class ended with an IndexError and the server with it (M53, found by lsp-fuzz). Each
    step must give the diagnostics of a server that checks everything anew."""
    # three classes use Lib, so that no unit is half of the work and they are checked in
    # parallel, each with its own table over its range of node numbers
    texts = {"User.cres": SPLICE_USER, "Other.cres": SPLICE_USER.replace("class User", "class Other"),
             "Third.cres": SPLICE_USER.replace("class User", "class Third"), "Lib.cres": SPLICE_LIB,
             "main.cres": SPLICE_MAIN}
    steps = [("User.cres", SPLICE_USER.replace("value() + 1", "value() + 10")),
             ("Lib.cres", SPLICE_LIB.replace("static i64 value()", "static i32 value()").replace("return 40", "return 4")),
             ("User.cres", SPLICE_USER.replace("value() + 1", "value() + 100")),
             ("Lib.cres", SPLICE_LIB.replace("static i64 value()", "static string value()").replace("return 40", 'return "x"')),
             ("Lib.cres", SPLICE_LIB)]
    with tempfile.TemporaryDirectory(prefix="cres-lsp53-") as tmp:
        results = lsp_incremental_as_full(crescc, Path(tmp), texts, steps)
    if not any(d for step in results for d in step):
        raise RuntimeError("lsp splice: the step that makes Lib.value a string must give errors in User.cres")
    print(f"crescc lsp splice: {len(steps)} changes of a body and of a declaration it uses, incremental as full")


CONST_LIB = """class Lib {
public:
    static const i64 SIZE = 6 / 2;
}
"""
CONST_NEXT = """class Next {
public:
    static const i64 COUNT = Lib::SIZE + 1;
}
"""
CONST_USER = """class User {
public:
    i64 last() {
        i64[Next::COUNT] xs = [1, 2, 3, 4];
        return xs[3];
    }
}
"""


def check_lsp_constants(crescc):
    """The value of a static constant is part of other constants and of array lengths (R-7.3,
    R-4.32), also in files that do not name it: a change of the value alone checks the whole
    project again. The server swapped the member alone and kept the old messages."""
    texts = {"Lib.cres": CONST_LIB, "Next.cres": CONST_NEXT, "User.cres": CONST_USER,
             "main.cres": "i32 main(string[] args) {\n    print(new User().last().toString());\n    return 0;\n}\n"}
    # expected codes per step, over all files: a cycle, no value, another length, two more lengths
    steps = [("Lib.cres", CONST_LIB.replace("6 / 2", "6 / 0"), ["R-7.3"]),
             ("Lib.cres", CONST_LIB, []),
             ("Lib.cres", CONST_LIB.replace("6 / 2", "6 / 1"), ["R-4.32"]),
             ("Next.cres", CONST_NEXT.replace("+ 1", "- 2"), []),
             ("Lib.cres", CONST_LIB, ["R-4.32"]),
             ("Next.cres", CONST_NEXT, []),
             ("Lib.cres", CONST_LIB.replace("6 / 2", "Next::COUNT"), ["R-4.30", "R-7.3"]),
             ("Lib.cres", CONST_LIB, [])]
    with tempfile.TemporaryDirectory(prefix="cres-lspconst-") as tmp:
        results = lsp_incremental_as_full(crescc, Path(tmp), texts, [(n, t) for n, t, _ in steps])
    for number, (step, got) in enumerate(zip(steps, results)):
        codes = sorted({str(code).split(",")[0] for file in got for _, _, code, _ in file})
        if codes != step[2]:
            raise RuntimeError(f"lsp constants: step {number + 1} ({step[0]}): {got!r}, expected {step[2]!r}")
    print(f"crescc lsp constants: {len(steps)} changes of the value of a constant, incremental as full")


def check_fmt(crescc):
    """crescc fmt keeps every token and the syntax tree, is idempotent and keeps line endings (M20)."""
    with tempfile.TemporaryDirectory(prefix="cres-fmt-") as tmp:
        work = Path(tmp)
        pairs = []
        for tree in FMT_TREES:
            source = ROOT / tree
            target = work / tree
            shutil.copytree(source, target)
            pairs += [(p, target / p.relative_to(source)) for p in sorted(source.rglob("*.cres"))]
        code, out, err = run([str(crescc), "fmt"] + [str(work / t) for t in FMT_TREES])
        # Tests of the lexer: not to be split into tokens, so they stay as they are, and the
        # parser rejects them as well
        refused = set()
        for line in err.splitlines():
            m = FMT_ERROR.match(line)
            if m is None:
                raise RuntimeError(f"crescc fmt failed: {(code, out, err)!r}")
            refused.add(Path(m.group(1)))
        if code != (1 if refused else 0) or out:
            raise RuntimeError(f"crescc fmt failed: {(code, out, err)!r}")
        first_errors = err
        for before, after in pairs:
            if after in refused:
                code, out, err = run([str(crescc), "ast", FMT_SYMBOLS[0], str(before)])
                if not (out + err).startswith("Line ") or before.read_bytes() != after.read_bytes():
                    raise RuntimeError(f"crescc fmt refused {before.relative_to(ROOT)}: {(code, out[:200], err)!r}")
        changed = sum(1 for a, b in pairs if a.read_bytes() != b.read_bytes())

        def compare(pair):
            before, after = pair
            for symbols in FMT_SYMBOLS:
                if syntax_dump(crescc, symbols, before) != syntax_dump(crescc, symbols, after):
                    return f"{before.relative_to(ROOT)} ({symbols})"
            if (b"\r\n" in before.read_bytes()) != (b"\r\n" in after.read_bytes()):
                return f"{before.relative_to(ROOT)}: line endings changed"
            return None

        with ThreadPoolExecutor(max_workers=8) as pool:
            problems = [p for p in pool.map(compare, pairs) if p]
        if problems:
            raise RuntimeError("crescc fmt changed the syntax tree of:\n  " + "\n  ".join(problems))
        code, out, err = run([str(crescc), "fmt", "--check"] + [str(work / t) for t in FMT_TREES])
        if code != (1 if refused else 0) or out or err != first_errors:
            raise RuntimeError(f"crescc fmt is not idempotent: {(code, out, err)!r}")
        (work / "samples").mkdir()
        check_fmt_samples(crescc, work / "samples")
        # Zeilenenden, ein offener Kommentar, eine Datei mit Tab und doppelten Leerzeilen, eine BOM (T-1.1)
        samples = {
            "lf.cres": b"class A {\n  i32 x;\n\n\n\tvoid f() {   }\n}\n",
            "crlf.cres": b"class A {\r\n  i32 x;\r\n}\r\n",
            "bom.cres": b"\xef\xbb\xbfclass A {\n    i32 x;\n}\n",
            "open.cres": b"class A { /* offen\n",
        }
        for name, data in samples.items():
            (work / name).write_bytes(data)
        code, out, err = run([str(crescc), "fmt", str(work / "lf.cres"), str(work / "crlf.cres"), str(work / "bom.cres")])
        if code != 0:
            raise RuntimeError(f"crescc fmt failed on the samples: {(code, out, err)!r}")
        expect = {"lf.cres": b"class A {\n    i32 x;\n\n    void f() { }\n}\n",
                  "crlf.cres": b"class A {\r\n    i32 x;\r\n}\r\n",
                  "bom.cres": b"class A {\n    i32 x;\n}\n"}
        for name, data in expect.items():
            if (work / name).read_bytes() != data:
                raise RuntimeError(f"{name}: got {(work / name).read_bytes()!r}, expected {data!r}")
        code, out, err = run([str(crescc), "fmt", str(work / "open.cres")])
        if code != 1 or "unterminated block comment" not in err or (work / "open.cres").read_bytes() != samples["open.cres"]:
            raise RuntimeError(f"crescc fmt on an open comment returned {(code, out, err)!r}")
        # M53 (found by fuzz_mut.py): an integer literal and a dot stay apart; joined they are the
        # floating-point literal 1.4, and the formatter refused the file ("would change the tokens")
        dotted = b"i32 main(string[] args) {\n    for (i32 x : ([1. 4])) { }\n    i64 n = 1 .toString().length;\n    return 0;\n}\n"
        (work / "dot.cres").write_bytes(dotted.replace(b"(i32 x", b"(i32   x"))
        code, out, err = run([str(crescc), "fmt", str(work / "dot.cres")])
        if code != 0 or (work / "dot.cres").read_bytes() != dotted:
            raise RuntimeError(f"crescc fmt on a dot beside an integer literal: {(code, out, err)!r}, {(work / 'dot.cres').read_bytes()!r}")
        # Other files than .cres are an error and stay as they are (the formatter does not parse
        # and would rewrite cres.yaml); after an error the next file is formatted
        yaml = b'name: demo\ndependencies:\n    - name: acme.x\n      version: "1.0"\n'
        (work / "cres.yaml").write_bytes(yaml)
        (work / "last.cres").write_bytes(samples["crlf.cres"])
        for mode in ([], ["--check"]):
            code, out, err = run([str(crescc), "fmt"] + mode + [str(work / "cres.yaml"), str(work / "last.cres")])
            if code != 1 or "cres.yaml: not a .cres file" not in err or (work / "cres.yaml").read_bytes() != yaml:
                raise RuntimeError(f"crescc fmt {mode} on cres.yaml returned {(code, out, err)!r}")
        if (work / "last.cres").read_bytes() != expect["crlf.cres"]:
            raise RuntimeError(f"crescc fmt did not format the file after cres.yaml: {(work / 'last.cres').read_bytes()!r}")
        locked = work / "locked.cres"
        locked.write_bytes(samples["crlf.cres"])
        (work / "last.cres").write_bytes(samples["crlf.cres"])
        locked.chmod(0o444)
        try:
            if not os.access(locked, os.W_OK):      # root may write it anyway
                code, out, err = run([str(crescc), "fmt", str(locked), str(work / "last.cres")])
                if code != 1 or "locked.cres" not in err or locked.read_bytes() != samples["crlf.cres"]:
                    raise RuntimeError(f"crescc fmt on a read-only file returned {(code, out, err)!r}")
                if (work / "last.cres").read_bytes() != expect["crlf.cres"]:
                    raise RuntimeError("crescc fmt did not format the file after a read-only one")
        finally:
            locked.chmod(0o666)
    code, out, err = run([str(crescc), "fmt", "--check"] + [str(ROOT / t) for t in COMPILER_SOURCES])
    if code != 0 or out or err:
        raise RuntimeError(f"cres-compiler is not formatted: {(code, out, err)!r}")
    print(f"crescc fmt: {len(pairs)} files, {changed} changed, {len(refused)} refused, syntax trees and tokens unchanged, idempotent")


class LspClient:
    """A minimal client for crescc lsp: JSON-RPC with Content-Length over the pipes."""

    def __init__(self, crescc, env=None):
        import json, queue, threading
        self.json = json
        self.process = subprocess.Popen([str(crescc), "lsp", "--std", str(STD)], cwd=ROOT,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE,
                                        env=dict(os.environ, **env) if env else None)
        self.messages = queue.Queue()
        self.next_id = 0
        self.stderr = []
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=lambda: self.stderr.extend(self.process.stderr), daemon=True).start()

    def _read(self):
        stream = self.process.stdout
        while True:
            length = None
            while True:
                line = stream.readline()
                if not line:
                    self.messages.put(None)
                    return
                line = line.strip()
                if not line:
                    break
                if line.lower().startswith(b"content-length:"):
                    length = int(line.split(b":")[1])
            self.messages.put(self.json.loads(stream.read(length).decode("utf-8")))

    def raw(self, body):
        data = body.encode("utf-8")
        self.process.stdin.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
        self.process.stdin.flush()

    def notify(self, method, params):
        self.raw(self.json.dumps({"jsonrpc": "2.0", "method": method, "params": params}))

    def request(self, method, params):
        self.next_id += 1
        self.raw(self.json.dumps({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params}))
        return self.wait(lambda m: m.get("id") == self.next_id)

    def wait(self, accept, timeout=60):
        """Next message that accept() takes; the ones before are dropped."""
        import time
        end = time.monotonic() + timeout * TIME_SCALE
        while True:
            left = end - time.monotonic()
            if left <= 0:
                raise RuntimeError("crescc lsp: no answer in time; stderr: " + b"".join(self.stderr).decode(errors="replace"))
            try:
                message = self.messages.get(timeout=left)
            except Exception:
                continue
            if message is None:
                raise RuntimeError("crescc lsp ended early; stderr: " + b"".join(self.stderr).decode(errors="replace"))
            if accept(message):
                return message

    def diagnostics(self, uri):
        return self.wait(lambda m: m.get("method") == "textDocument/publishDiagnostics"
                         and m["params"]["uri"] == uri)["params"]["diagnostics"]

    def current_diagnostics(self, uri):
        """Diagnostics of uri after all changes sent so far: a request makes the server check
        first, so the last publication before its answer is the current one."""
        found = []
        self.next_id += 1
        self.raw(self.json.dumps({"jsonrpc": "2.0", "id": self.next_id, "method": "textDocument/hover",
                                  "params": {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 0}}}))

        def accept(m):
            if m.get("method") == "textDocument/publishDiagnostics" and m["params"]["uri"] == uri:
                found.append(m["params"]["diagnostics"])
            return m.get("id") == self.next_id
        self.wait(accept)
        if not found:
            raise RuntimeError("crescc lsp: no diagnostics for " + uri + " before the answer")
        return found[-1]


def file_uri(path):
    return Path(path).resolve().as_uri()


def uri_path(uri):
    from urllib.parse import unquote, urlparse
    path = unquote(urlparse(uri).path)
    if WINDOWS and path.startswith("/"):
        path = path[1:]
    return Path(path).resolve()


DIAGNOSTIC = re.compile(r"^(error|warning) (.+?):(\d+):(\d+) \[([^\]]+)\] (.*)$")


def check_lsp(crescc):
    """crescc lsp: diagnostics as diagnose, unsaved texts, definition, hover, symbols,
    formatting, bad input, response time (M20)."""
    import time
    with tempfile.TemporaryDirectory(prefix="cres-lsp-") as tmp:
        work = Path(tmp)
        bad = work / "bad.cres"
        good = "i32 main(string[] args) {\n    i32 x = 1;\n    print(x.toString());\n    return 0;\n}\n"
        broken = ("class A {\n    i32 f() { return \"ä\"; }\n}\n\ni32 main(string[] args) {\n    i64 y = 1;\n"
                  "    i32 z = y;\n    string s = 1;\n    print(unknown);\n    return 0;\n}\n")
        bad.write_text(good, encoding="utf-8")
        client = LspClient(crescc)
        init = client.request("initialize", {"processId": None, "rootUri": file_uri(ROOT), "capabilities": {}})
        caps = init["result"]["capabilities"]
        for key in ("hoverProvider", "definitionProvider", "documentSymbolProvider", "documentFormattingProvider"):
            if not caps.get(key):
                raise RuntimeError(f"initialize: {key} missing in {caps!r}")
        client.notify("initialized", {})

        # Unsaved text with errors: the same messages as diagnose on that text
        uri = file_uri(bad)
        client.notify("textDocument/didOpen", {"textDocument": {"uri": uri, "languageId": "cres", "version": 1, "text": broken}})
        got = client.diagnostics(uri)
        copy = work / "copy" / "bad.cres"
        copy.parent.mkdir()
        copy.write_text(broken, encoding="utf-8")
        code, out, err = run([str(crescc), "diagnose", str(STD), str(copy)])
        expected = sorted({(int(m[3]) - 1, int(m[4]), m[5], m[6]) for m in
                           (DIAGNOSTIC.match(line) for line in (out + err).splitlines()) if m})
        actual = sorted({(d["range"]["start"]["line"], d["range"]["start"]["character"], d["code"], d["message"]) for d in got})
        if not expected or actual != expected:
            raise RuntimeError(f"diagnostics differ from diagnose:\n  lsp:      {actual!r}\n  diagnose: {expected!r}")
        # Fixed in the editor: the list becomes empty
        client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": 2},
                                                 "contentChanges": [{"text": good}]})
        if client.diagnostics(uri):
            raise RuntimeError("diagnostics not cleared after the fix")
        # A syntax error: only that one message (M26: the rest of the file is checked as well)
        client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": 3},
                                                 "contentChanges": [{"text": "i32 main(string[] args) {\n    i32 x = ;\n    return 0;\n}\n"}]})
        syntax = client.diagnostics(uri)
        if len(syntax) != 1 or syntax[0]["range"]["start"]["line"] != 1:
            raise RuntimeError(f"syntax error: {syntax!r}")
        # Formatting of the unsaved text
        client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": 4},
                                                 "contentChanges": [{"text": "i32 main(string[] args) {\nprint(\"a\");\n}\n"}]})
        edits = client.request("textDocument/formatting", {"textDocument": {"uri": uri}, "options": {"tabSize": 4, "insertSpaces": True}})["result"]
        if len(edits) != 1 or edits[0]["newText"] != "i32 main(string[] args) {\n    print(\"a\");\n}\n":
            raise RuntimeError(f"formatting: {edits!r}")

        # Bad input: no JSON, an unknown request, a missing file, a position past the end
        client.raw("{nicht json")
        answer = client.wait(lambda m: "error" in m and m.get("id") is None)
        if answer["error"]["code"] != -32700:
            raise RuntimeError(f"bad JSON: {answer!r}")
        answer = client.request("cres/unbekannt", {})
        if answer.get("error", {}).get("code") != -32601:
            raise RuntimeError(f"unknown request: {answer!r}")
        missing = file_uri(work / "fehlt.cres")
        for method in ("textDocument/hover", "textDocument/definition", "textDocument/documentSymbol"):
            answer = client.request(method, {"textDocument": {"uri": missing}, "position": {"line": 0, "character": 0}})
            if "result" not in answer and answer.get("error", {}).get("code") != -32603:
                raise RuntimeError(f"{method} on a missing file: {answer!r}")
        answer = client.request("textDocument/hover", {"textDocument": {"uri": uri}, "position": {"line": 999, "character": 5}})
        if answer.get("result") is not None:
            raise RuntimeError(f"hover past the end: {answer!r}")

        # cres-compiler: definition, hover and symbols at fixed places, time of a re-check
        main = COMPILER / "src" / "main.cres"
        main_text = main.read_text(encoding="utf-8")
        main_uri = file_uri(main)
        started = time.monotonic()
        client.notify("textDocument/didOpen", {"textDocument": {"uri": main_uri, "languageId": "cres", "version": 1, "text": main_text}})
        if client.diagnostics(main_uri):
            raise RuntimeError("cres-compiler has diagnostics in the language server")
        first = time.monotonic() - started
        lines = main_text.splitlines()

        def place(needle, word):
            for number, line in enumerate(lines):
                if needle in line:
                    return {"line": number, "character": line.index(needle) + needle.index(word)}
            raise RuntimeError(f"{needle!r} not in main.cres")

        target = client.request("textDocument/definition", {"textDocument": {"uri": main_uri},
                                                            "position": place("Formatter::format(", "format(")})["result"]
        formatter = COMPILER / "src" / "compiler" / "tools" / "Formatter.cres"
        if not target or Path(target["uri"].replace("file:///", "").replace("file://", "")).name != "Formatter.cres":
            raise RuntimeError(f"definition of Formatter::format: {target!r}")
        line = formatter.read_text(encoding="utf-8").splitlines()[target["range"]["start"]["line"]]
        if "format(" not in line:
            raise RuntimeError(f"definition of Formatter::format points to {line!r}")
        hover = client.request("textDocument/hover", {"textDocument": {"uri": main_uri},
                                                      "position": place("server.run()", "server")})["result"]
        if not hover or "LanguageServer server" not in hover["contents"]["value"]:
            raise RuntimeError(f"hover on a local: {hover!r}")
        hover = client.request("textDocument/hover", {"textDocument": {"uri": main_uri},
                                                      "position": place("Formatter::format(", "format(")})["result"]
        if not hover or "format(" not in hover["contents"]["value"]:
            raise RuntimeError(f"hover on a method: {hover!r}")
        symbols = client.request("textDocument/documentSymbol", {"textDocument": {"uri": file_uri(formatter)}})["result"]
        names = {s["name"]: [c["name"] for c in s.get("children", [])] for s in symbols}
        if "format" not in names.get("Formatter", []) or "Frame" not in names:
            raise RuntimeError(f"document symbols of Formatter.cres: {names!r}")
        # A change in main.cres: the whole project is checked again within a second on the
        # reference machine (Windows, MSVC). Slower machines such as CI runners get the time
        # of `crescc diagnose` on the same machine plus a margin for the 150 ms of collecting
        # changes and the messages (best of three changes against the median of three runs).
        times = []
        for version in (2, 3, 4):
            started = time.monotonic()
            client.notify("textDocument/didChange", {"textDocument": {"uri": main_uri, "version": version},
                                                     "contentChanges": [{"text": main_text + "\n// geändert %d\n" % version}]})
            client.diagnostics(main_uri)
            times.append(time.monotonic() - started)
        again = min(times)
        runs = []
        for _ in range(3):
            started = time.monotonic()
            run([str(crescc), "diagnose", str(STD), str(COMPILER)])
            runs.append(time.monotonic() - started)
        diagnose = sorted(runs)[1]
        limit = max(1.0, 1.25 * diagnose + 0.25)
        if again > limit:
            raise RuntimeError(f"re-check of cres-compiler took {again:.2f} s (limit {limit:.2f} s, diagnose {diagnose:.2f} s)")

        client.request("shutdown", None)
        client.notify("exit", None)
        client.process.stdin.close()
        code = client.process.wait(timeout=10 * TIME_SCALE)
        if code != 0:
            raise RuntimeError(f"crescc lsp exited with {code}")
    print(f"crescc lsp: diagnostics as diagnose, definition, hover, symbols, formatting, bad input; "
          f"cres-compiler first check {first:.2f} s, re-check {again:.2f} s (limit {limit:.2f} s, diagnose {diagnose:.2f} s)")
    check_lsp_tools(crescc)
    check_lsp_builtins(crescc)
    check_lsp_where(crescc)
    check_lsp_splice_reuse(crescc)
    check_lsp_constants(crescc)
    check_lsp_chains(crescc)
    check_lsp_tuples(crescc)
    check_lsp_interp(crescc)
    check_recovery(crescc)
    check_lsp_comfort(crescc)
    check_lsp_m60(crescc)
    import lsp_checks
    lsp_checks.run(sys.modules[__name__], crescc)


ERROR_LINE = re.compile(r"^Line \d+:\d+ .*$", re.M)


def recovered(crescc, symbols, path):
    """crescc ast with the error recovery of the language server (M26)."""
    code, out, err = run([str(crescc), "ast", symbols, str(path)], env={"CRES_RECOVER": "1"})
    return code, out + err


def compare_recovery(crescc, path):
    """None when the recovering parser agrees with the plain one on this file, else the problem."""
    code, plain, err = run([str(crescc), "ast", "debug,windows", str(path)])
    plain += err
    code2, rec = recovered(crescc, "debug,windows", path)
    if code != 0 or code2 != 0:
        return f"exit {code}/{code2}"
    plain_errors = ERROR_LINE.findall(plain)
    if not plain_errors:
        return None if rec == plain else "tree differs"
    rec_errors = ERROR_LINE.findall(rec)
    if not rec_errors or rec_errors[0] != plain_errors[0]:
        return f"first error {rec_errors[:1]!r}, expected {plain_errors[0]!r}"
    return None


def check_recovery(crescc):
    """Error recovery of the parser (M26): the same tree as without recovery on every file
    that parses, the same first error on every file that does not, and no hang or crash on
    files with a deleted token."""
    import random
    files = [p for tree in FMT_TREES for p in sorted((ROOT / tree).rglob("*.cres"))]
    with ThreadPoolExecutor(max_workers=8) as pool:
        problems = [f"{p.relative_to(ROOT)}: {r}" for p, r in
                    zip(files, pool.map(lambda p: compare_recovery(crescc, p), files)) if r]
    if problems:
        raise RuntimeError("recovering parser differs:\n  " + "\n  ".join(problems[:20]))
    # Ein Klammerfehler in geschachtelten Blöcken: Jede Ebene wird höchstens zweimal gelesen
    with tempfile.TemporaryDirectory(prefix="cres-recovery-") as d:
        deep = Path(d) / "deep.cres"
        for wrong in ("n++; }", "{ n++;"):
            write(deep, "class D {\n    i64 n = 0;\n    void f() mut {\n" + "if (n > 0) { try { n++; " * 60 + wrong
                  + " } finally { n--; } }" * 60 + "\n    }\n}\n")
            start = time.monotonic()
            code, out = recovered(crescc, "", deep)
            if code != 0 or "Line " not in out or time.monotonic() - start > 20:
                raise RuntimeError(f"recovery in nested blocks ({wrong}): exit {code}, {time.monotonic() - start:.1f} s, {out[-200:]!r}")
    # Ein gelöschtes Token je Variante
    rng = random.Random(26)
    sample = rng.sample([p for p in files if "rejected" not in p.parts], 120)
    token = re.compile(r"\w+|\S")
    with tempfile.TemporaryDirectory(prefix="cres-recover-") as tmp:
        variants = []
        for n, path in enumerate(sample):
            text = path.read_text(encoding="utf-8")
            spans = [m.span() for m in token.finditer(text)]
            for k in range(3):
                s, e = rng.choice(spans)
                target = Path(tmp) / f"v{n}_{k}.cres"
                target.write_text(text[:s] + text[e:], encoding="utf-8")
                variants.append(target)
        with ThreadPoolExecutor(max_workers=8) as pool:
            problems = [f"{p.name}: {r}" for p, r in
                        zip(variants, pool.map(lambda p: compare_recovery(crescc, p), variants)) if r]
        if problems:
            raise RuntimeError("recovering parser on files with a deleted token:\n  " + "\n  ".join(problems[:20]))
    print(f"recovering parser: {len(files)} files as without recovery, {len(variants)} variants with a deleted token")


def lsp_open(client, path, text):
    uri = file_uri(path)
    client.notify("textDocument/didOpen", {"textDocument": {"uri": uri, "languageId": "cres", "version": 1, "text": text}})
    return uri, client.diagnostics(uri)


def diag_set(diagnostics):
    return sorted((d["range"]["start"]["line"], d["range"]["start"]["character"], d.get("code"), d["message"])
                  for d in diagnostics)


def check_lsp_tools(crescc):
    """Completion, signature help, references, rename and the incremental check of the
    language server (M26) on a copy of cres-compiler."""
    import json, random, time
    with tempfile.TemporaryDirectory(prefix="cres-lsp26-") as tmp:
        work = Path(tmp) / "cres-compiler"
        shutil.copytree(COMPILER, work, ignore=shutil.ignore_patterns("build", "bootstrap"))
        main = work / "src" / "main.cres"
        formatter = work / "src" / "compiler" / "tools" / "Formatter.cres"
        text = main.read_text(encoding="utf-8")
        lines = text.splitlines()

        def place(needle, word, after=0):
            for number, line in enumerate(lines):
                if needle in line:
                    return {"line": number, "character": line.index(needle) + needle.index(word) + after}
            raise RuntimeError(f"{needle!r} not in main.cres")

        client = LspClient(crescc)
        caps = client.request("initialize", {"processId": None, "rootUri": file_uri(work), "capabilities": {}})["result"]["capabilities"]
        for key in ("completionProvider", "signatureHelpProvider", "referencesProvider",
                    "documentHighlightProvider", "renameProvider"):
            if not caps.get(key):
                raise RuntimeError(f"initialize: {key} missing in {caps!r}")
        client.notify("initialized", {})
        started = time.monotonic()
        uri, diags = lsp_open(client, main, text)
        if diags:
            raise RuntimeError(f"copy of cres-compiler has diagnostics: {diags!r}")
        doc = {"textDocument": {"uri": uri}}
        times = {}

        def timed(name, method, params):
            begin = time.monotonic()
            answer = client.request(method, params)
            times[name] = max(times.get(name, 0.0), time.monotonic() - begin)
            return answer

        # Vervollständigung nach dem Punkt, nach Type:: und für einen Namen
        items = timed("completion", "textDocument/completion", dict(doc, position=place("server.run()", "run", 3)))["result"]["items"]
        if "run" not in {i["label"] for i in items}:
            raise RuntimeError(f"completion after 'server.': {sorted(i['label'] for i in items)[:30]!r}")
        items = timed("completion", "textDocument/completion", dict(doc, position=place("Formatter::format(", "format")))["result"]["items"]
        if "format" not in {i["label"] for i in items}:
            raise RuntimeError(f"completion after 'Formatter::': {sorted(i['label'] for i in items)[:30]!r}")
        items = timed("completion", "textDocument/completion", dict(doc, position=place("server.run()", "server", 3)))["result"]["items"]
        labels = {i["label"] for i in items}
        if "server" not in labels or "return" not in labels:
            raise RuntimeError(f"completion of a name: {sorted(labels)[:40]!r}")
        # Signaturhilfe in einem Aufruf
        help = timed("signature", "textDocument/signatureHelp", dict(doc, position=place("Formatter::format(", "(", 1)))["result"]
        if not help or "format(" not in help["signatures"][0]["label"] or help.get("activeParameter", 0) != 0:
            raise RuntimeError(f"signature help in Formatter::format(: {help!r}")
        # Verweise: die Deklaration in Formatter.cres und der Aufruf in main.cres
        refs = timed("references", "textDocument/references",
                     dict(doc, position=place("Formatter::format(", "format"), context={"includeDeclaration": True}))["result"]
        names = {Path(r["uri"]).name for r in refs}
        if not {"main.cres", "Formatter.cres"} <= names:
            raise RuntimeError(f"references of Formatter::format: {refs!r}")
        lights = client.request("textDocument/documentHighlight", dict(doc, position=place("server.run()", "server")))["result"]
        if len(lights) < 2:
            raise RuntimeError(f"highlight of a local: {lights!r}")
        # M54: an einer Zuweisung ist die Stelle die Art 3 (Schreiben), sonst 1
        lights = client.request("textDocument/documentHighlight", dict(doc, position=place("placed = RegistryStore", "placed")))["result"]
        if sorted({h.get("kind") for h in lights}) != [1, 3]:
            raise RuntimeError(f"highlight of a written local: {lights!r}")
        # Umbenennen über Dateien: eine Methode, eine Klasse, ein Feld, eine lokale Variable;
        # danach prüft diagnose die Kopie ohne Meldung
        def rename(path, needle, old, new, timing=False):
            text_lines = path.read_text(encoding="utf-8").split("\n")
            number = next(n for n, line in enumerate(text_lines) if needle in line)
            position = {"line": number, "character": text_lines[number].index(needle) + needle.index(old)}
            target_doc = {"textDocument": {"uri": file_uri(path)}}
            prepared = client.request("textDocument/prepareRename", dict(target_doc, position=position))["result"]
            if not prepared or prepared.get("placeholder") != old:
                raise RuntimeError(f"prepareRename of {old}: {prepared!r}")
            begin = time.monotonic()
            answer = client.request("textDocument/rename", dict(target_doc, position=position, newName=new))
            if timing:
                times["rename"] = time.monotonic() - begin
            changes = answer.get("result", {}).get("changes")
            if not changes:
                raise RuntimeError(f"rename of {old}: {answer!r}")
            for target, edits in changes.items():
                changed = uri_path(target)
                body = changed.read_bytes().decode("utf-8").split("\n")
                for edit in sorted(edits, key=lambda e: (e["range"]["start"]["line"], e["range"]["start"]["character"]), reverse=True):
                    s, e = edit["range"]["start"], edit["range"]["end"]
                    line = body[s["line"]]
                    if s["line"] != e["line"] or line[s["character"]:e["character"]] != old:
                        raise RuntimeError(f"rename of {old}: edit {edit!r} on {line!r} in {changed.name}")
                    body[s["line"]] = line[:s["character"]] + edit["newText"] + line[e["character"]:]
                changed.write_bytes("\n".join(body).encode("utf-8"))
                if changed == main.resolve():
                    client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": len(times) + 10},
                                                             "contentChanges": [{"text": main.read_text(encoding="utf-8")}]})
                    client.diagnostics(uri)
            return sum(len(v) for v in changes.values())

        rename(main, "Formatter::format(", "format", "formatSource", timing=True)
        rename(formatter, "class Frame {", "Frame", "Rahmen")
        rename(formatter, "bool caseSeen", "caseSeen", "caseFound")
        if rename(main, "LanguageServer server", "server", "sprachServer") < 2:
            raise RuntimeError("rename of a local changed one place only")
        code, out, err = run([str(crescc), "diagnose", str(STD), str(work)])
        if code != 0 or out.strip() or err.strip():
            raise RuntimeError(f"diagnose after the renames: {(code, out, err)!r}")
        # Abgelehnt: ein Name aus std, ein Schlüsselwort, eine Verdeckung
        small = Path(tmp) / "klein.cres"
        small_text = "i32 main(string[] args) {\n    i32 a = 1;\n    i32 b = 2;\n    print(a.toString());\n    return a + b;\n}\n"
        small.write_text(small_text, encoding="utf-8")
        suri, _ = lsp_open(client, small, small_text)
        sdoc = {"textDocument": {"uri": suri}}
        a_pos = {"line": 1, "character": 8}
        for position, name in ((a_pos, "b"), (a_pos, "class"), ({"line": 3, "character": 4}, "drucke")):
            answer = client.request("textDocument/rename", dict(sdoc, position=position, newName=name))
            if answer.get("error", {}).get("code") not in (-32803, -32602) and answer.get("result") is not None:
                raise RuntimeError(f"rename to {name!r} was not refused: {answer!r}")
        answer = client.request("textDocument/rename", dict(sdoc, position=a_pos, newName="c"))
        edits = answer.get("result", {}).get("changes", {}).get(suri, [])
        if len(edits) != 3:
            raise RuntimeError(f"rename of a local: {answer!r}")
        small.unlink()
        client.notify("textDocument/didClose", sdoc)

        # Inkrementell gegen vollständig: dieselbe Folge von Änderungen in main.cres
        full = LspClient(crescc, env={"CRES_LSP_FULL": "1"})
        full.request("initialize", {"processId": None, "rootUri": file_uri(work), "capabilities": {}})
        full.notify("initialized", {})
        text = main.read_text(encoding="utf-8")
        lsp_open(full, main, text)
        client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": 50},
                                                 "contentChanges": [{"text": text}]})
        client.diagnostics(uri)
        rng = random.Random(2026)
        body = [n for n, line in enumerate(text.split("\n")) if line.startswith("        ") and line.rstrip().endswith(";")]
        inserts = ["        i32 neu = \"x\";", "        // nur ein Kommentar", "        unbekannt();",
                   "        i32 = ;", "        string s = 1;", ""]
        # Signaturen: eine neue Methode nach dem Ende einer Methode
        members = [n + 1 for n, line in enumerate(text.split("\n")) if line == "    }"]
        current = text.split("\n")
        body_times = []
        for version in range(51, 72):
            draw = rng.random()
            if version == 71 or draw < 0.2:
                current = text.split("\n")
            elif draw < 0.35:
                at = rng.choice(members)
                current = current[:at] + ["    static i32 neu%d(i32 a) { return a; }" % version] + current[at:]
            else:
                at = rng.choice(body)
                current = current[:at] + [rng.choice(inserts)] + current[at:]
            new_text = "\n".join(current)
            got = []
            for c in (client, full):
                begin = time.monotonic()
                c.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": version},
                                                    "contentChanges": [{"text": new_text}]})
                got.append(diag_set(c.diagnostics(uri)))
                if c is client:
                    body_times.append(time.monotonic() - begin)
            if got[0] != got[1]:
                raise RuntimeError(f"incremental check differs from a full check after change {version}:\n"
                                   f"  incremental: {got[0]!r}\n  full:        {got[1]!r}")
        if got[0]:
            raise RuntimeError(f"diagnostics after returning to the original text: {got[0]!r}")

        # Austausch eines Rumpfs (M28) gegen vollständig: Änderungen in Rümpfen von Program.cres,
        # die Zeilen einfügen und entfernen, davor und dahinter neue Methoden und Syntaxfehler;
        # nach jeder Änderung dieselben Meldungen und dieselben Antworten auf Hover und
        # Definition, auch in einer anderen Datei, die in Program.cres zeigt
        fast = LspClient(crescc, env={"CRES_LSP_TIMINGS": "1"})
        fast.request("initialize", {"processId": None, "rootUri": file_uri(work), "capabilities": {}})
        fast.notify("initialized", {})
        program = work / "front" / "src" / "compiler" / "sema" / "Program.cres"
        ptext = program.read_text(encoding="utf-8")
        puri = file_uri(program)
        for c in (fast, full):
            lsp_open(c, program, ptext)
        checker_path = work / "front" / "src" / "compiler" / "sema" / "Checker.cres"
        checker_lines = checker_path.read_text(encoding="utf-8").split("\n")
        original = ptext.split("\n")
        body_lines = [n for n, line in enumerate(original) if line.startswith("        ") and line.rstrip().endswith(";")]
        ends = [n + 1 for n, line in enumerate(original) if line == "    }"]
        inserts = ["        i32 neu = \"x\";", "        // nur ein Kommentar", "        unbekannt();", "        string s = 1;",
                   "", "        if (true) {\n            i32 z = 1;\n        }", "        i32 = ;"]
        current = original[:]
        member_times = []
        version = 100
        # eigene Generatoren: die Folge der Änderungen hängt nur von Program.cres ab, nicht von
        # der Länge anderer Dateien, aus denen die Proben ziehen
        change_rng = random.Random(2028)
        probe_rng = random.Random(2029)
        # ein eingefügter Syntaxfehler bleibt nur einen Schritt stehen; sonst hinge die Zahl der
        # Rumpf-Austausche davon ab, wann der Zufall zurücksetzt, und damit vom Inhalt von Program.cres
        broken = False
        for step in range(40):
            version += 1
            draw = change_rng.random()
            if step == 39 or draw < 0.1 or broken:
                current = original[:]
                broken = False
            elif draw < 0.2:
                at = change_rng.choice(ends)
                at = min(at, len(current))
                current = current[:at] + ["    static i32 neu%d(i32 a) { return a; }" % version] + current[at:]
            elif draw < 0.45:
                at = min(change_rng.choice(body_lines), len(current) - 1)
                current = current[:at] + current[at + 1:]
            else:
                at = min(change_rng.choice(body_lines), len(current) - 1)
                insert = change_rng.choice(inserts)
                broken = insert == "        i32 = ;"
                current = current[:at] + insert.split("\n") + current[at:]
            new_text = "\n".join(current)
            got = []
            for c in (fast, full):
                c.notify("textDocument/didChange", {"textDocument": {"uri": puri, "version": version},
                                                    "contentChanges": [{"text": new_text}]})
                got.append(diag_set(c.diagnostics(puri)))
            if got[0] != got[1]:
                raise RuntimeError(f"replacing a body differs from a full check after change {version} in Program.cres:\n"
                                   f"  replaced: {got[0]!r}\n  full:     {got[1]!r}")
            for _ in range(5):
                if probe_rng.random() < 0.7:
                    path, lines_now = program, current
                else:
                    path, lines_now = checker_path, checker_lines
                number = probe_rng.randrange(len(lines_now))
                words = list(re.finditer(r"[A-Za-z_][A-Za-z_0-9]*", lines_now[number]))
                if not words:
                    continue
                word = probe_rng.choice(words)
                at = {"textDocument": {"uri": file_uri(path)}, "position": {"line": number, "character": word.start() + 1}}
                for method in ("textDocument/definition", "textDocument/hover"):
                    answers = [c.request(method, at).get("result") for c in (fast, full)]
                    if answers[0] != answers[1]:
                        raise RuntimeError(f"{method} at {path.name}:{number + 1}:{word.start() + 1} ({word.group()}) after "
                                           f"change {version} differs from a full check:\n"
                                           f"  replaced: {answers[0]!r}\n  full:     {answers[1]!r}")
        if got[0]:
            raise RuntimeError(f"diagnostics in Program.cres after returning to the original text: {got[0]!r}")
        stderr = b"".join(fast.stderr).decode(errors="replace")
        member_times = [int(m) for m in re.findall(r"lsp check \(member\): load (\d+) ms", stderr)]
        member_count = len(member_times)
        if member_count < 10:
            raise RuntimeError(f"only {member_count} of 40 changes replaced a body alone:\n{stderr[-3000:]}")
        fast.request("shutdown", None)
        fast.notify("exit", None)
        fast.process.stdin.close()
        if fast.process.wait(timeout=10 * TIME_SCALE) != 0:
            raise RuntimeError("crescc lsp did not exit cleanly")
        for c in (client, full):
            c.request("shutdown", None)
            c.notify("exit", None)
            c.process.stdin.close()
            if c.process.wait(timeout=10 * TIME_SCALE) != 0:
                raise RuntimeError("crescc lsp did not exit cleanly")
    body_times.sort()
    print(f"crescc lsp tools: completion {times['completion']*1000:.0f} ms, signature help {times['signature']*1000:.0f} ms, "
          f"references {times['references']*1000:.0f} ms, rename {times['rename']:.2f} s; "
          f"21 changes incremental as full, median re-check {body_times[len(body_times)//2]*1000:.0f} ms "
          f"(incl. 150 ms collecting changes); 40 changes in Program.cres as full, {member_count} by replacing a body")


BUILTIN_SAMPLE = """using cres.collections.Map;
using cres.collections.Set;
using cres.text.StringBuilder;

class Probe {
public:
    static void run(Slice<i64> sl, i64[4] arr) {
        string s = "x";
        i64[] v = [1];
        Map<string, i64> m = new Map<string, i64>();
        Set<string> st = new Set<string>();
        StringBuilder sb = new StringBuilder();
        i64 n = 1;
        f64 f = 1.0;
        char c = 'a';
        discard s.lastIndexOf("x");
        discard v.lastIndexOf(1);
        discard sl.lastIndexOf(1);
        discard arr.lastIndexOf(1);
        string[] ks = m.keys();
        st.addAll(["a"]);
        sb.appendInt(1);
        discard n.popCount();
        discard f.isNaN();
        var dv = c.digitValue(10);
    }
}

i32 main(string[] args) {
    return 0;
}
"""

# Empfänger, Methode in BUILTIN_SAMPLE, und was die Vervollständigung nach dem Punkt anbieten muss
BUILTIN_MEMBERS = [
    ("s", "lastIndexOf", ["lastIndexOf", "trimStart", "trimEnd", "isEmpty", "chars", "equalsIgnoreCase", "compareIgnoreCase"]),
    ("v", "lastIndexOf", ["isEmpty", "lastIndexOf", "append", "addAll", "reserve", "swap"]),
    ("sl", "lastIndexOf", ["isEmpty", "lastIndexOf"]),
    ("arr", "lastIndexOf", ["isEmpty", "lastIndexOf"]),
    ("m", "keys", ["keys", "values", "isEmpty"]),
    ("st", "addAll", ["toVector", "addAll", "isEmpty"]),
    ("sb", "appendInt", ["appendInt", "appendFloat", "isEmpty"]),
    ("n", "popCount", ["popCount", "leadingZeros", "trailingZeros", "sign", "toString"]),
    ("f", "isNaN", ["isNaN", "isInfinite", "isFinite"]),
    ("c", "digitValue", ["digitValue"]),
]


def check_lsp_builtins(crescc):
    """Completion and signature help for the methods of M36 and M37: built-in methods of
    string, vectors, slices, arrays and numbers, and the new methods of Map, Set and
    StringBuilder."""
    with tempfile.TemporaryDirectory(prefix="cres-lsp37-") as tmp:
        path = Path(tmp) / "probe.cres"
        path.write_text(BUILTIN_SAMPLE, encoding="utf-8")
        lines = BUILTIN_SAMPLE.splitlines()
        client = LspClient(crescc)
        client.request("initialize", {"processId": None, "rootUri": file_uri(ROOT), "capabilities": {}})
        client.notify("initialized", {})
        uri, diags = lsp_open(client, path, BUILTIN_SAMPLE)
        if diags:
            raise RuntimeError(f"the sample for built-in methods has diagnostics: {diags!r}")
        doc = {"textDocument": {"uri": uri}}
        count = 0
        for receiver, method, expected in BUILTIN_MEMBERS:
            needle = f" {receiver}.{method}("
            number = next(n for n, line in enumerate(lines) if needle in line)
            dot = lines[number].index(needle) + len(receiver) + 2
            items = client.request("textDocument/completion", dict(doc, position={"line": number, "character": dot + 1}))["result"]["items"]
            labels = {i["label"] for i in items}
            missing = [e for e in expected if e not in labels]
            if missing:
                raise RuntimeError(f"completion after '{receiver}.' lacks {missing!r}: {sorted(labels)!r}")
            inside = {"line": number, "character": dot + len(method) + 1}
            help = client.request("textDocument/signatureHelp", dict(doc, position=inside))["result"]
            if not help or not help.get("signatures") or f"{method}(" not in help["signatures"][0]["label"]:
                raise RuntimeError(f"signature help in {receiver}.{method}(: {help!r}")
            count += len(expected)
        client.request("shutdown", None)
        client.notify("exit", None)
        client.process.stdin.close()
        if client.process.wait(timeout=10 * TIME_SCALE) != 0:
            raise RuntimeError("crescc lsp did not exit cleanly")
    print(f"crescc lsp built-ins: completion offers {count} methods of M36 and M37 on {len(BUILTIN_MEMBERS)} receivers, "
          f"signature help in {len(BUILTIN_MEMBERS)} calls")


WHERE_SAMPLE = """using cres.collections.Map;

class Node {
public:
    constructor() { }
}

class Bag<T> {
public:
    T[] items = [];
    constructor() { }
    T[] copies() where T : Copyable {
        T[] out = [];
        for (T x : items) {
            out.push(x);
        }
        return out;
    }
}

i32 main(string[] args) {
    Bag<i64> good = new Bag<i64>();
    i64[] a = good.copies();
    Bag<Node> bad = new Bag<Node>();
    Node[] b = bad.copies();
    Map<string, i64> m = new Map<string, i64>();
    string[] k = m.keys();
    return 0;
}
"""


def check_lsp_where(crescc):
    """Methods with a where clause (M38, R-7.30): hover and signature help show the clause,
    completion offers the method, and a receiver whose type argument does not satisfy it is
    reported with R-7.26 on that line only."""
    import json
    with tempfile.TemporaryDirectory(prefix="cres-lsp38-") as tmp:
        path = Path(tmp) / "probe.cres"
        path.write_text(WHERE_SAMPLE, encoding="utf-8")
        lines = WHERE_SAMPLE.splitlines()
        client = LspClient(crescc)
        client.request("initialize", {"processId": None, "rootUri": file_uri(ROOT), "capabilities": {}})
        client.notify("initialized", {})
        uri, diags = lsp_open(client, path, WHERE_SAMPLE)
        bad = next(n for n, line in enumerate(lines) if "bad.copies()" in line)
        found = [(d["range"]["start"]["line"], d.get("code")) for d in diags]
        if found != [(bad, "R-7.26")]:
            raise RuntimeError(f"where: expected one R-7.26 on line {bad + 1}, got {diags!r}")
        doc = {"textDocument": {"uri": uri}}
        checked = 0
        for receiver, method, clause in (("good", "copies", "where T : Copyable"), ("m", "keys", "where K : Copyable")):
            needle = f" {receiver}.{method}("
            number = next(n for n, line in enumerate(lines) if needle in line)
            dot = lines[number].index(needle) + len(receiver) + 2
            hover = client.request("textDocument/hover", dict(doc, position={"line": number, "character": dot + 1}))["result"]
            text = json.dumps(hover)
            if clause not in text:
                raise RuntimeError(f"hover over {receiver}.{method} lacks '{clause}': {hover!r}")
            inside = {"line": number, "character": dot + len(method) + 1}
            help = client.request("textDocument/signatureHelp", dict(doc, position=inside))["result"]
            if not help or not help.get("signatures") or clause not in help["signatures"][0]["label"]:
                raise RuntimeError(f"signature help in {receiver}.{method}( lacks '{clause}': {help!r}")
            items = client.request("textDocument/completion", dict(doc, position={"line": number, "character": dot}))["result"]["items"]
            if method not in {i["label"] for i in items}:
                raise RuntimeError(f"completion after '{receiver}.' lacks {method}")
            checked += 1
        client.request("shutdown", None)
        client.notify("exit", None)
        client.process.stdin.close()
        if client.process.wait(timeout=10 * TIME_SCALE) != 0:
            raise RuntimeError("crescc lsp did not exit cleanly")
    print(f"crescc lsp where: R-7.26 at the call, hover, signature help and completion for {checked} methods with where")


CHAIN_SAMPLE = """using cres.collections.SortedMap;
using cres.collections.Entry;

class Maker {
public:
    constructor() { }
    i64 seq() { return 7; }
}

i32 main(string[] args) {
    i64[] xs = [1, 2, 3];
    i64 n = xs.seq().filter((i64 x) => x > 1).count();
    string s = xs.seq().map((i64 x) => x.toString()).join(",");
    i64 m = new Maker().seq();
    for (i64 r : Seq::range(0, n).take(2)) {
        print(r.toString());
    }
    i64[][] vv = [[1], [2, 3]];
    i64 f = vv.seq().flatMap((i64[] v) => v.seq().map((i64 y) => y * 2)).sum();
    i64 g = xs.seq().concat(xs).count();
    i64 h = xs.seq().toSet().length();
    string[] ys = ["a", "bb"];
    i64 e = xs.seq().enumerate().count();
    i64 z = xs.seq().zip(ys).count();
    i64 d = xs.seq().distinct().count();
    i64 b = ys.seq().distinctBy((string w) => w.length).count();
    var tm = xs.seq().zip(ys).toMap();
    i64 so = ys.seq().sortedBy((string w) => w.length).count();
    var gb = ys.seq().groupBy((string w) => w.length);
    i64 wn = xs.seq().windowed(2).count();
    for ((i64 i, var w) : ys.seq().enumerate()) {
        print(w);
    }
    SortedMap<i64, string> sm = new SortedMap<i64, string>();
    sm.put(2, "b");
    i64 sf = sm.seqFrom(1).count();
    for ((var sk, var sv) : sm) {
        print(sv);
    }
    (i64, string)[] ps = [(1, "a")];
    for ((var pk, var pv) : ps) {
        print(pv);
    }
    i64 up = tm.seq().unpack().filter((i64 uk, string uv) => uk > 0).count();
    (i64[] pe, i64[] po) = xs.seq().partition((i64 x) => x > 1);
    string mb = ys.seq().minBy((string w) => w.length) ?? "";
    i64 tb = ys.seq().sortedBy((string w) => w.length).thenBy((string w) => w).count();
    print(mb + up.toString() + pe.length.toString() + po.length.toString() + tb.toString());
    print(sf.toString() + s + n.toString() + m.toString() + f.toString() + g.toString() + h.toString() + e.toString() + z.toString() + d.toString() + b.toString() + tm.length().toString() + so.toString() + gb.length().toString() + wn.toString());
    return 0;
}
"""


def check_lsp_chains(crescc):
    """Chains (M41, M43, M45, M46, M47, M49, R-13.109, R-13.110, R-13.116): no diagnostics for a program with chains and a class
    with its own seq(); hover on the start, a stage and the terminal operation shows the element
    type or the result; completion after '.seq().' and after a stage offers stages and terminal
    operations."""
    import json
    with tempfile.TemporaryDirectory(prefix="cres-lsp41-") as tmp:
        path = Path(tmp) / "chains.cres"
        path.write_text(CHAIN_SAMPLE, encoding="utf-8")
        lines = CHAIN_SAMPLE.splitlines()
        client = LspClient(crescc)
        client.request("initialize", {"processId": None, "rootUri": file_uri(ROOT), "capabilities": {}})
        client.notify("initialized", {})
        uri, diags = lsp_open(client, path, CHAIN_SAMPLE)
        if diags:
            raise RuntimeError(f"chains: expected no diagnostics, got {diags!r}")
        doc = {"textDocument": {"uri": uri}}

        def at(needle, word):
            number = next(n for n, line in enumerate(lines) if needle in line)
            return {"line": number, "character": lines[number].index(needle) + needle.index(word) + 1}

        checks = (("xs.seq().filter", "seq", "seq: element i64"), ("xs.seq().filter", "filter", "filter: element i64"),
                  (".count()", "count", "count: i64"), (".map((i64 x) => x.toString())", "map", "map: element string"),
                  (".join(", "join", "join: string"), ("Seq::range(0, n)", "range", "range: element i64"),
                  (".take(2)", "take", "take: element i64"), (".flatMap(", "flatMap", "flatMap: element i64"),
                  (".concat(xs)", "concat", "concat: element i64"), (".toSet()", "toSet", "toSet: Set<i64>"),
                  # M45: Teile des Elements, distinct, toMap und var in der Zerlegung
                  ("xs.seq().enumerate().count()", "enumerate", "enumerate: element (i64, i64)"),
                  ("xs.seq().zip(ys).count()", "zip", "zip: element (i64, string)"),
                  (".distinct()", "distinct", "distinct: element i64"),
                  (".distinctBy(", "distinctBy", "distinctBy: element string"),
                  (".toMap()", "toMap", "toMap: Map<i64, string>"),
                  # M46: sammelnde Stufen und groupBy
                  (".sortedBy(", "sortedBy", "sortedBy: element string"),
                  (".groupBy(", "groupBy", "groupBy: Map<i64, string[]>"),
                  (".windowed(", "windowed", "windowed: element Slice<i64>"),
                  ("print(w)", "w", "string"),
                  # M47: seqFrom und die Zerlegung über einer SortedMap
                  ("sm.seqFrom(1)", "seqFrom", "seqFrom: element Entry<i64, string>"),
                  ("print(sv)", "sv", "string"),
                  # M49: Zerlegung über Tupel, unpack, partition, minBy und thenBy
                  ("print(pv)", "pv", "string"),
                  (".unpack()", "unpack", "unpack: element (i64, string)"),
                  (".partition(", "partition", "partition: (i64[], i64[])"),
                  (".minBy(", "minBy", "minBy: string?"),
                  (".thenBy(", "thenBy", "thenBy: element string"))
        for needle, word, want in checks:
            hover = client.request("textDocument/hover", dict(doc, position=at(needle, word)))["result"]
            if want not in json.dumps(hover):
                raise RuntimeError(f"hover on {word} in '{needle}' lacks '{want}': {hover!r}")
        own = client.request("textDocument/hover", dict(doc, position=at("new Maker().seq()", "seq")))["result"]
        if "i64 seq()" not in json.dumps(own) and "seq()" not in json.dumps(own):
            raise RuntimeError(f"hover on Maker.seq is not the method: {own!r}")
        for version, prefix in enumerate(("xs.seq().", "xs.seq().filter((i64 x) => x > 1)."), start=2):
            probe = CHAIN_SAMPLE.replace("    return 0;", "    " + prefix + "\n    return 0;")
            client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": version},
                                                     "contentChanges": [{"text": probe}]})
            plines = probe.splitlines()
            number = next(n for n, line in enumerate(plines) if line.strip() == prefix)
            items = client.request("textDocument/completion", dict(doc, position={"line": number, "character": len(plines[number])}))["result"]["items"]
            labels = {i["label"] for i in items}
            missing = {"filter", "map", "take", "flatMap", "concat", "count", "fold", "toVector", "toSet",
                       "enumerate", "zip", "distinct", "distinctBy", "toMap",
                       "sorted", "sortedBy", "reversed", "chunked", "windowed", "groupBy", "countBy",
                       "toSortedSet", "toSortedMap", "unpack", "thenBy", "thenByDescending", "partition", "minBy",
                       "maxBy"} - labels
            if missing:
                raise RuntimeError(f"completion after '{prefix}' lacks {sorted(missing)!r}: {sorted(labels)[:30]!r}")
        client.request("shutdown", None)
        client.notify("exit", None)
        client.process.stdin.close()
        if client.process.wait(timeout=10 * TIME_SCALE) != 0:
            raise RuntimeError("crescc lsp did not exit cleanly")
    print(f"crescc lsp chains: no diagnostics, hover on {len(checks)} places of chains, completion after a chain")


TUPLE_SAMPLE = """class Run {
public:
    static i64 apply(Func<(i64, string), i64> f, (i64, string) t) { return f(t); }
}

i32 main(string[] args) {
    (i64, (string, f64)) t = (1, ("a", 2.5));
    i64 first = t.0;
    var inner = t.1.0;
    i64 n = Run::apply(((i64 k, string w)) => k + w.length, (2, "zwei"));
    bool same = (1, "a") == (1, "a");
    (i64, string)[] v = [(1, "a"), (2, "b")];
    for ((mut i64 a, string b) : mut v) {
        a += b.length;
    }
    t.0 = 4;
    return 0;
}
"""


def check_lsp_tuples(crescc):
    """Tuples (M50, R-4.49, R-4.50, R-10.19): no diagnostics; hover on t.0 and t.1.0 shows the
    element type and on a name of a destructuring lambda parameter its type; completion after
    't.' offers the elements 0 and 1 with their types; the inlay hint at var from t.1.0 is string.
    M54: in a destructuring for with mut the part without mut is readonly and the part with mut
    is not, and the hidden source ($seqm…) has no token; highlighting t marks t.0 = 4 as a write,
    and renaming t changes it."""
    import json
    with tempfile.TemporaryDirectory(prefix="cres-lsp50-") as tmp:
        path = Path(tmp) / "tuples.cres"
        path.write_text(TUPLE_SAMPLE, encoding="utf-8")
        lines = TUPLE_SAMPLE.splitlines()
        client = LspClient(crescc)
        init = client.request("initialize", {"processId": None, "rootUri": file_uri(ROOT), "capabilities": {}})
        client.notify("initialized", {})
        uri, diags = lsp_open(client, path, TUPLE_SAMPLE)
        if diags:
            raise RuntimeError(f"tuples: expected no diagnostics, got {diags!r}")
        doc = {"textDocument": {"uri": uri}}

        def at(needle, offset):
            number = next(n for n, line in enumerate(lines) if needle in line)
            return {"line": number, "character": lines[number].index(needle) + offset}

        checks = (("t.0;", 2, "i64"), ("t.1.0;", 2, "(string, f64)"), ("t.1.0;", 4, "string"),
                  ("k + w.length", 0, "i64"), ("k + w.length", 4, "string"))
        for needle, offset, want in checks:
            hover = client.request("textDocument/hover", dict(doc, position=at(needle, offset)))["result"]
            if not hover or want not in hover["contents"]["value"]:
                raise RuntimeError(f"hover at {offset} in '{needle}' lacks '{want}': {hover!r}")
        probe = TUPLE_SAMPLE.replace("    return 0;", "    t.\n    return 0;")
        client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": 2},
                                                 "contentChanges": [{"text": probe}]})
        plines = probe.splitlines()
        number = next(n for n, line in enumerate(plines) if line.strip() == "t.")
        items = client.request("textDocument/completion", dict(doc, position={"line": number, "character": len(plines[number])}))["result"]["items"]
        got = {i["label"]: i.get("detail", "") for i in items}
        if got.get("0") != "i64 0" or got.get("1") != "(string, f64) 1" or "2" in got:
            raise RuntimeError(f"completion after 't.' should offer 0 and 1 with types: {got!r}")
        client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": 3},
                                                 "contentChanges": [{"text": TUPLE_SAMPLE}]})
        legend = init["result"]["capabilities"]["semanticTokensProvider"]["legend"]
        data = client.request("textDocument/semanticTokens/full", doc)["result"]["data"]
        for_line = next(n for n, line in enumerate(lines) if "for ((mut" in line)
        marked = {lines[l][c:c + n]: mods for (l, c, n, _, mods) in decode_tokens(data, legend) if l == for_line}
        if set(marked) != {"a", "b", "v"} or "readonly" in marked["a"] or "readonly" not in marked["b"]:
            raise RuntimeError(f"semantic tokens of a destructuring for with mut: {marked!r}")
        lights = client.request("textDocument/documentHighlight", dict(doc, position=at("t.0 = 4", 0)))["result"]
        write_line = next(n for n, line in enumerate(lines) if "t.0 = 4" in line)
        kinds = {h["range"]["start"]["line"]: h.get("kind") for h in lights}
        read_line = next(n for n, line in enumerate(lines) if "i64 first = t.0" in line)
        if kinds.get(write_line) != 3 or kinds.get(read_line) != 1:
            raise RuntimeError(f"highlight of t: the write t.0 = 4 is kind 3, the read t.0 kind 1: {lights!r}")
        # ein Zuweisungsziel ist ein Verweis: Umbenennen ändert auch t.0 = 4 (vor M54 verweigert)
        renamed = client.request("textDocument/rename", dict(doc, position=at("t.0 = 4", 0), newName="tt"))["result"]
        edited = {e["range"]["start"]["line"] for es in renamed["changes"].values() for e in es}
        if not {read_line, write_line} <= edited:
            raise RuntimeError(f"rename of t should change t.0 = 4 and i64 first = t.0: {renamed!r}")
        hints = client.request("textDocument/inlayHint",
                               dict(doc, range={"start": {"line": 0, "character": 0}, "end": {"line": len(lines), "character": 0}}))["result"]
        var_line = next(n for n, line in enumerate(lines) if "var inner" in line)
        labels = [h["label"] for h in hints if h["position"]["line"] == var_line]
        if ": string" not in labels:
            raise RuntimeError(f"inlay hint at var inner = t.1.0 should be ': string': {labels!r}")
        client.request("shutdown", None)
        client.notify("exit", None)
        client.process.stdin.close()
        if client.process.wait(timeout=10 * TIME_SCALE) != 0:
            raise RuntimeError("crescc lsp did not exit cleanly")
    print(f"crescc lsp tuples: no diagnostics, hover on {len(checks)} places, completion after 't.', inlay hint from t.1.0, "
          "readonly only on the part without mut, t.0 = 4 highlighted as a write and renamed")


INTERP_SAMPLE = """class Point {
public:
    i64 x = 3;
    string toString() { return $"P({x})"; }
}

i32 main(string[] args) {
    i64 count = 42;
    f64 ratio = 0.5;
    Point p = new Point();
    string name = "Ada";
    print($"{name:-10}|{count:+05}|{ratio:8.2}|{p}|{count:x}|{{name}}|{(count > 0 ? "a" : "b")}");
    return 0;
}
"""


def check_lsp_interp(crescc):
    """Interpolated literals (M44, R-8.29, R-13.115): no diagnostics; hover on a name in a
    placeholder shows its declaration, hover on a format specifier its meaning; semantic tokens
    mark the names in the placeholders and nothing in the text or the specifiers."""
    import json
    with tempfile.TemporaryDirectory(prefix="cres-lsp44-") as tmp:
        path = Path(tmp) / "interp.cres"
        path.write_text(INTERP_SAMPLE, encoding="utf-8")
        lines = INTERP_SAMPLE.splitlines()
        client = LspClient(crescc)
        init = client.request("initialize", {"processId": None, "rootUri": file_uri(ROOT), "capabilities": {}})
        client.notify("initialized", {})
        uri, diags = lsp_open(client, path, INTERP_SAMPLE)
        if diags:
            raise RuntimeError(f"interpolation: expected no diagnostics, got {diags!r}")
        doc = {"textDocument": {"uri": uri}}
        number = next(n for n, line in enumerate(lines) if "print($" in line)
        line = lines[number]
        checks = (("{name", 1, "string name"), ("{count:+", 1, "i64 count"), ("{ratio", 1, "f64 ratio"),
                  ("{p}", 1, "Point p"), (":-10", 2, "left-aligned in width 10"),
                  (":+05", 2, "always with sign, padded with zeros to width 5"),
                  (":8.2", 3, "2 decimal places, right-aligned in width 8"), (":x}", 1, "hexadecimal"))
        for needle, shift, want in checks:
            position = {"line": number, "character": line.index(needle) + shift}
            hover = client.request("textDocument/hover", dict(doc, position=position))["result"]
            if want not in json.dumps(hover):
                raise RuntimeError(f"hover on '{needle}' lacks '{want}': {hover!r}")
        legend = init["result"]["capabilities"]["semanticTokensProvider"]["legend"]
        data = client.request("textDocument/semanticTokens/full", doc)["result"]["data"]
        marked = [(c, line[c:c + n], kind) for (l, c, n, kind, _) in decode_tokens(data, legend) if l == number]
        words = [w for (_, w, _) in marked]
        if words != ["name", "count", "ratio", "p", "count", "count"]:
            raise RuntimeError(f"semantic tokens in the literal: {marked!r}")
        client.request("shutdown", None)
        client.notify("exit", None)
        client.process.stdin.close()
        if client.process.wait(timeout=10 * TIME_SCALE) != 0:
            raise RuntimeError("crescc lsp did not exit cleanly")
    print(f"crescc lsp interpolation: no diagnostics, hover on {len(checks)} places, semantic tokens only on names")


COMFORT_SAMPLE = """class Base {
public:
    virtual i64 size() { return 1; }
    i64 count() { return 2; }
    nodiscard i64 must() { return 3; }
}

class Derived : Base {
public:
    override i64 size() { return helper() + 1; }
    i64 helper() { return 3; }
}

class User {
public:
    static i64 run(Base b) {
        Map<string, i64> m = new Map<string, i64>();
        i64 total = 0;
        totl = 1;
        b.count();
        b.sise();
        return b.size();
        print("weg");
    }
}

i32 main(string[] args) {
    Derived d = new Derived();
    i64 x = User::run(d);
    try {
        print(x.toString());
    } catch (Exception e) {
        print("a");
    } catch (FormatException e) {
        print("b");
    }
    return 0;
}
"""


M60_PARAMS = """class M {
public:
    static i64 apply(Func<i64, i64> g, i64 v) { return g(v); }
    static i64 f(i64 a) {
        Func<i64, i64> h = own (i64 y) => y * a + y;
        return M::apply((i64 y) => y * a + y, a) + h(a);
    }
    static i64 chain(i64[] xs) {
        return xs.seq().flatMap((i64 x) => [x, x + 1]).count();
    }
}

i32 main(string[] args) {
    print(M::f(args.length).toString());
    print(M::chain([1, 2]).toString());
    print(a. .b());
    return 0;
}
"""


def check_lsp_m60(crescc):
    """The findings of lsp-fuzz in M60, one case each: parameters (also of lambdas and of lambdas
    a chain embeds) are renamed at every use; no hidden name of a chain is a reference; the end of
    semanticTokens/range is exclusive; formatting keeps `a. .b`; after a line inserted before
    every member, definition and references answer the new places; renaming in a library that
    another project uses is refused, from that project it reaches both."""
    def stop(client):
        client.request("shutdown", None)
        client.notify("exit", None)
        client.process.stdin.close()
        client.process.wait(timeout=10 * TIME_SCALE)

    def edits(answer):
        if "error" in answer:
            raise RuntimeError(f"rename refused: {answer['error']!r}")
        return sorted((e["range"]["start"]["line"], e["range"]["start"]["character"], e["range"]["end"]["character"])
                      for es in answer["result"]["changes"].values() for e in es)

    with tempfile.TemporaryDirectory(prefix="cres-lsp60-") as tmp:
        path = Path(tmp) / "m60.cres"
        path.write_text(M60_PARAMS, encoding="utf-8", newline="")
        client = LspClient(crescc)
        caps = client.request("initialize", {"processId": None, "rootUri": file_uri(Path(tmp)), "capabilities": {}})["result"]["capabilities"]
        legend = caps["semanticTokensProvider"]["legend"]
        client.notify("initialized", {})
        uri, _ = lsp_open(client, path, M60_PARAMS)
        doc = {"textDocument": {"uri": uri}}
        lines = M60_PARAMS.split("\n")

        def at(line, word, nth=0):
            found = [m.start() for m in re.finditer(r"\b" + re.escape(word) + r"\b", lines[line])]
            return {"line": line, "character": found[nth]}

        rename = lambda pos, new: client.request("textDocument/rename", dict(doc, position=pos, newName=new))
        got = edits(rename(at(3, "a"), "zz"))
        want = [(3, 21, 22), (4, 46, 47), (5, 39, 40), (5, 46, 47), (5, 53, 54)]
        if got != want:
            raise RuntimeError(f"rename of the parameter a: {got!r}, expected {want!r}")
        if len(edits(rename(at(4, "y"), "zz"))) != 3 or len(edits(rename(at(5, "y"), "zz"))) != 3:
            raise RuntimeError("rename of a lambda parameter does not reach its three places")
        got = edits(rename(at(8, "x"), "zz"))
        if len(got) != 3 or any(e - c != 1 for _, c, e in got):
            raise RuntimeError(f"rename of the parameter x of a lambda in a chain: {got!r}")
        refs = client.request("textDocument/references", dict(doc, position=at(8, "seq"), context={"includeDeclaration": True}))["result"]
        if refs:
            raise RuntimeError(f"references at seq of a chain name a hidden variable: {refs!r}")
        full = decode_tokens(client.request("textDocument/semanticTokens/full", doc)["result"]["data"], legend)
        part = decode_tokens(client.request("textDocument/semanticTokens/range", dict(doc, range={
            "start": {"line": 4, "character": 0}, "end": {"line": 5, "character": 0}}))["result"]["data"], legend)
        if part != [t for t in full if t[0] == 4]:
            raise RuntimeError(f"semanticTokens/range 4:0-5:0 is no slice of line 4: {part!r}")
        fmt = client.request("textDocument/formatting", dict(doc, options={"tabSize": 4, "insertSpaces": True}))
        if "error" in fmt:
            raise RuntimeError(f"formatting of `a. .b`: {fmt['error']!r}")
        before = client.request("textDocument/definition", dict(doc, position=at(14, "chain")))["result"]
        client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": 2}, "contentChanges": [{"text": "// neu\n" + M60_PARAMS}]})
        lines = ["// neu"] + lines
        after = client.request("textDocument/definition", dict(doc, position=at(15, "chain")))["result"]
        if not before or not after or after["range"]["start"]["line"] != before["range"]["start"]["line"] + 1:
            raise RuntimeError(f"definition after a line inserted at the top: {after!r}, before {before!r}")
        got = edits(rename(at(4, "a"), "zz"))
        if got != [(l + 1, c, e) for l, c, e in want]:
            raise RuntimeError(f"rename of the parameter a after a line inserted at the top: {got!r}")
        stop(client)

        # eine Bibliothek in einem Projekt, das sie benutzt
        app = Path(tmp) / "app"
        lib = app / "libs" / "util"
        (app / "src").mkdir(parents=True)
        (lib / "src" / "util").mkdir(parents=True)
        (app / "cres.yaml").write_text("name: app\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nsources:\n  - src\n"
                                       "dependencies:\n  - name: util\n    path: libs/util\n", encoding="utf-8")
        (lib / "cres.yaml").write_text("name: util\nversion: 1.0.0\ntype: library\nsources:\n  - src\n", encoding="utf-8")
        ltext = "package util;\n\nexport class Tool {\npublic:\n    static i64 twice(i64 n) { return n * 2; }\n}\n"
        mtext = "using util.Tool;\n\ni32 main(string[] args) {\n    print(Tool::twice(3).toString());\n    return 0;\n}\n"
        (lib / "src" / "util" / "Tool.cres").write_text(ltext, encoding="utf-8")
        (app / "src" / "main.cres").write_text(mtext, encoding="utf-8")
        client = LspClient(crescc)
        client.request("initialize", {"processId": None, "rootUri": file_uri(app), "capabilities": {}})
        client.notify("initialized", {})
        muri, _ = lsp_open(client, app / "src" / "main.cres", mtext)
        luri, _ = lsp_open(client, lib / "src" / "util" / "Tool.cres", ltext)
        answer = client.request("textDocument/rename", {"textDocument": {"uri": luri}, "position": {"line": 4, "character": 16}, "newName": "double"})
        if answer.get("error", {}).get("code") != -32803:
            raise RuntimeError(f"rename inside a library that a project uses: {answer!r}")
        answer = client.request("textDocument/rename", {"textDocument": {"uri": muri}, "position": {"line": 3, "character": 16}, "newName": "double"})
        if len(edits(answer)) != 2 or len(answer["result"]["changes"]) != 2:
            raise RuntimeError(f"rename from the project that uses the library: {answer!r}")
        stop(client)
    print("crescc lsp: the findings of lsp-fuzz (M60) passed")


def decode_tokens(data, legend):
    """semanticTokens data as (line, column, length, type, set of modifiers)."""
    out = []
    line = col = 0
    for i in range(0, len(data), 5):
        dl, dc, length, kind, mods = data[i:i + 5]
        line += dl
        col = dc if dl else col + dc
        out.append((line, col, length, legend["tokenTypes"][kind],
                    {m for b, m in enumerate(legend["tokenModifiers"]) if mods >> b & 1}))
    return out


def apply_edits(text, edits):
    """Text after LSP text edits (positions in UTF-16 units; the test texts are ASCII)."""
    lines = text.split("\n")
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line) + 1)

    def offset(p):
        if p["line"] >= len(lines):
            return len(text)
        return starts[p["line"]] + p["character"]

    # von hinten; bei gleichem Anfang zuerst die Ersetzung, dann die Einfügung davor
    for e in sorted(edits, key=lambda e: (offset(e["range"]["start"]), offset(e["range"]["end"])), reverse=True):
        s, t = offset(e["range"]["start"]), offset(e["range"]["end"])
        text = text[:s] + e["newText"] + text[t:]
    return text


def action_edits(action, uri):
    return action.get("edit", {}).get("changes", {}).get(uri, [])


def check_lsp_comfort(crescc):
    """Code actions, inlay hints, semantic highlighting, navigation and range formatting of
    the language server (M29) on a copy of cres-compiler, with cross-checks against
    definition, hover, the checker and crescc fmt."""
    import json, random, statistics, time
    rng = random.Random(29)
    times = {}

    def timed(name, client, method, params):
        begin = time.monotonic()
        answer = client.request(method, params)
        times.setdefault(name, []).append(time.monotonic() - begin)
        if "error" in answer:
            raise RuntimeError(f"{method}: {answer['error']!r}")
        return answer.get("result")

    def ms(name):
        return statistics.median(times[name]) * 1000

    with tempfile.TemporaryDirectory(prefix="cres-lsp29-") as tmp:
        work = Path(tmp) / "cres-compiler"
        shutil.copytree(COMPILER, work, ignore=shutil.ignore_patterns("build", "bootstrap"))
        src = work / "src"
        front = work / "front" / "src"
        checker = front / "compiler" / "sema" / "Checker.cres"
        server = src / "compiler" / "tools" / "LanguageServer.cres"
        client = LspClient(crescc)
        init = client.request("initialize", {"processId": None, "rootUri": file_uri(work), "capabilities": {}})["result"]
        caps = init["capabilities"]
        for key in ("codeActionProvider", "inlayHintProvider", "semanticTokensProvider", "workspaceSymbolProvider",
                    "implementationProvider", "typeHierarchyProvider", "callHierarchyProvider",
                    "documentRangeFormattingProvider"):
            if not caps.get(key):
                raise RuntimeError(f"initialize: {key} missing in {caps!r}")
        legend = caps["semanticTokensProvider"]["legend"]
        client.notify("initialized", {})
        checker_text = checker.read_text(encoding="utf-8")
        curi, diags = lsp_open(client, checker, checker_text)
        if diags:
            raise RuntimeError(f"copy of cres-compiler has diagnostics: {diags[:3]!r}")
        cdoc = {"textDocument": {"uri": curi}}
        checker_lines = checker_text.split("\n")

        # ---------------------------------------------------------------- Hervorhebung
        tokens = {}

        def tokens_of(path):
            if path not in tokens:
                data = timed("tokens", client, "textDocument/semanticTokens/full", {"textDocument": {"uri": file_uri(path)}})
                tokens[path] = decode_tokens(data["data"], legend)
            return tokens[path]

        for _ in range(5):
            tokens.pop(checker, None)
            tokens_of(checker)
        for _ in range(5):
            start = rng.randrange(len(checker_lines) - 100)
            timed("tokens100", client, "textDocument/semanticTokens/range",
                  dict(cdoc, range={"start": {"line": start, "character": 0}, "end": {"line": start + 100, "character": 0}}))
        own_tokens = tokens_of(checker)
        if len(own_tokens) < 5000:
            raise RuntimeError(f"only {len(own_tokens)} semantic tokens in Checker.cres")
        kinds_seen = {t[3] for t in own_tokens}
        for kind in ("class", "method", "property", "parameter", "variable", "enum", "enumMember", "namespace"):
            if kind not in kinds_seen:
                raise RuntimeError(f"no {kind} token in Checker.cres: {sorted(kinds_seen)!r}")
        # Gegenprobe: Ein Token mit Definition hat die Art der Deklaration, zu der sie springt
        # (dort das erste Token mit declaration in der Zeile ab der Spalte der Definition)
        checked = 0
        for line, col, length, kind, mods in rng.sample([t for t in own_tokens if "declaration" not in t[4]], 400):
            word = checker_lines[line][col:col + length]
            target = client.request("textDocument/definition", dict(cdoc, position={"line": line, "character": col}))["result"]
            if not target:
                continue
            tpath = uri_path(target["uri"])
            tl, tc = target["range"]["start"]["line"], target["range"]["start"]["character"]
            decls = sorted((t for t in tokens_of(tpath) if t[0] == tl and t[1] >= tc and "declaration" in t[4]),
                           key=lambda t: t[1])
            if not decls:
                continue
            if decls[0][3] != kind:
                raise RuntimeError(f"token {word!r} at Checker.cres:{line + 1}:{col} is {kind}, its declaration at "
                                   f"{tpath.name}:{tl + 1}:{tc} is {decls[0][3]}")
            checked += 1
        if checked < 200:
            raise RuntimeError(f"only {checked} tokens could be compared with their declaration")

        # ---------------------------------------------------------------- Inlay-Hinweise
        server_text = server.read_text(encoding="utf-8")
        suri, _ = lsp_open(client, server, server_text)
        sdoc = {"textDocument": {"uri": suri}}
        server_lines = server_text.split("\n")
        for _ in range(5):
            start = rng.randrange(len(checker_lines) - 100)
            timed("hints100", client, "textDocument/inlayHint",
                  dict(cdoc, range={"start": {"line": start, "character": 0}, "end": {"line": start + 100, "character": 0}}))
        all_hints = []
        for path, doc, lines in ((checker, cdoc, checker_lines), (server, sdoc, server_lines)):
            hints = client.request("textDocument/inlayHint",
                                   dict(doc, range={"start": {"line": 0, "character": 0}, "end": {"line": len(lines), "character": 0}}))["result"]
            all_hints += [(path, doc, lines, h) for h in hints]
        kinds = {("type" if h["label"].startswith(": ") else "move" if h["label"] == "move" else "param")
                 for _, _, _, h in all_hints}
        if kinds != {"type", "move", "param"}:
            raise RuntimeError(f"inlay hints of all three kinds expected, got {kinds!r}")
        # var-Hinweise gleichen dem Typ aus Hover am Namen
        var_hints = [x for x in all_hints if x[3]["label"].startswith(": ")]
        for path, doc, lines, h in rng.sample(var_hints, min(40, len(var_hints))):
            p = h["position"]
            text = lines[p["line"]]
            start = p["character"]
            while start > 0 and (text[start - 1].isalnum() or text[start - 1] == "_"):
                start -= 1
            hover = client.request("textDocument/hover", dict(doc, position={"line": p["line"], "character": start}))["result"]
            # hover shows the type and the name (T-2.5), the hint only the type
            shown = hover["contents"]["value"].split("\n")[1].rsplit(" ", 1)[0] if hover else ""
            label = h["label"][2:]
            if label != shown and label != "own " + shown:
                raise RuntimeError(f"var hint {label!r} at {path.name}:{p['line'] + 1} differs from hover {shown!r}")
        # move-Hinweise: eine Verwendung derselben Variablen in der Zeile danach meldet R-5.3
        moves = []
        for path, doc, lines, h in all_hints:
            if h["label"] != "move":
                continue
            p = h["position"]
            text = lines[p["line"]]
            stripped = text.strip()
            name = h["tooltip"].split(" ", 1)[0]
            if (not stripped.endswith(";") or stripped.startswith(("return", "for", "if", "while", "}", "throw", "else"))
                    or "=>" in text or re.search(r"\b" + re.escape(name) + r"\s*=[^=]", text)
                    or p["line"] + 1 >= len(lines) or lines[p["line"] + 1].strip().startswith(("}", "case", "default"))):
                continue
            moves.append((path, doc, lines, p["line"], name, text[:len(text) - len(text.lstrip())]))
        if len(moves) < 10:
            raise RuntimeError(f"only {len(moves)} move hints usable for the cross-check")
        probes = 0
        for path, doc, lines, line, name, indent in rng.sample(moves, 12):
            changed = lines[:line + 1] + [f"{indent}var probe29 = {name};"] + lines[line + 1:]
            client.notify("textDocument/didChange", {"textDocument": {"uri": doc["textDocument"]["uri"], "version": 100 + probes},
                                                     "contentChanges": [{"text": "\n".join(changed)}]})
            got = client.current_diagnostics(doc["textDocument"]["uri"])
            if not any(d["range"]["start"]["line"] == line + 1 and d["code"].startswith("R-5.3") for d in got):
                raise RuntimeError(f"no R-5.3 after the move of {name} at {path.name}:{line + 1}: {got[:3]!r}")
            probes += 1
            client.notify("textDocument/didChange", {"textDocument": {"uri": doc["textDocument"]["uri"], "version": 200 + probes},
                                                     "contentChanges": [{"text": "\n".join(lines)}]})
            if client.current_diagnostics(doc["textDocument"]["uri"]):
                raise RuntimeError(f"diagnostics after undoing the probe in {path.name}")

        # ---------------------------------------------------------------- Code-Aktionen
        def fixes(client_, uri, diag):
            begin = time.monotonic()
            answer = client_.request("textDocument/codeAction", {"textDocument": {"uri": uri}, "range": diag["range"],
                                                                "context": {"diagnostics": [diag], "only": ["quickfix"]}})
            times.setdefault("actions", []).append(time.monotonic() - begin)
            return answer.get("result") or []

        def diags_after(client_, uri, text, version, original):
            """Diagnostics of text; afterwards the document has the original text again."""
            client_.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": version},
                                                      "contentChanges": [{"text": text}]})
            got = client_.current_diagnostics(uri)
            client_.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": version + 50000},
                                                      "contentChanges": [{"text": original}]})
            client_.current_diagnostics(uri)
            return got

        # (a) jede Art von Korrektur an einem Beispiel
        sample = Path(tmp) / "sample" / "fixes.cres"
        sample.parent.mkdir()
        sample.write_text(COMFORT_SAMPLE, encoding="utf-8")
        xuri, xdiags = lsp_open(client, sample, COMFORT_SAMPLE)
        titles = set()
        version = 300
        for d in xdiags:
            for action in fixes(client, xuri, d):
                titles.add(action["title"].split("'")[0].strip())
                version += 1
                fixed = apply_edits(COMFORT_SAMPLE, action_edits(action, xuri))
                after = diags_after(client, xuri, fixed, version, COMFORT_SAMPLE)
                if any(a["code"] == "Syntax" for a in after):
                    raise RuntimeError(f"{action['title']} leaves a syntax error: {after!r}")
                if sum(1 for a in after if (a["code"], a["message"]) == (d["code"], d["message"])) >= \
                        sum(1 for a in xdiags if (a["code"], a["message"]) == (d["code"], d["message"])):
                    raise RuntimeError(f"{action['title']} does not remove {d['message']!r}: {after!r}")
        for title in ("Add", "Change to", "Add", "Remove unreachable code", "Remove unreachable catch"):
            if title not in titles:
                raise RuntimeError(f"no quick fix {title!r} on the sample; got {sorted(titles)!r}")
        client.notify("textDocument/didClose", {"textDocument": {"uri": xuri}})

        # (b) abgelehnte Konformitätstests: jede angebotene Korrektur beseitigt ihre Meldung
        rejected = sorted(p for p in CONFORMANCE.glob("*/rejected/*.cres"))
        offered = 0
        tests = Path(tmp) / "rejected"
        tests.mkdir()
        for path in rejected:
            text = path.read_text(encoding="utf-8")
            copy = tests / path.name
            copy.write_text(text, encoding="utf-8")
            uri, before = lsp_open(client, copy, text)
            for d in before:
                for action in fixes(client, uri, d):
                    offered += 1
                    version += 1
                    after = diags_after(client, uri, apply_edits(text, action_edits(action, uri)), version, text)
                    if any(a["code"] == "Syntax" for a in after) and not any(b["code"] == "Syntax" for b in before):
                        raise RuntimeError(f"{action['title']} in {path.name} leaves a syntax error")
                    if sum(1 for a in after if (a["code"], a["message"]) == (d["code"], d["message"])) >= \
                            sum(1 for b in before if (b["code"], b["message"]) == (d["code"], d["message"])):
                        raise RuntimeError(f"{action['title']} in {path.name} does not remove {d['message']!r}")
            client.notify("textDocument/didClose", {"textDocument": {"uri": uri}})
        # (c) Zufallsänderungen in cres-compiler: eine gelöschte using-Zeile, ein Tippfehler
        files = sorted(p for p in src.rglob("*.cres")) + sorted(p for p in front.rglob("*.cres"))
        restored = 0
        for path in rng.sample(files, 12):
            text = path.read_text(encoding="utf-8")
            lines = text.split("\n")
            using = [n for n, l in enumerate(lines) if l.startswith("using ") and "=" not in l
                     and not l.startswith("using cres.core.")]
            if not using:
                continue
            n = rng.choice(using)
            deleted = lines[n].strip()
            uri, got = lsp_open(client, path, "\n".join(lines[:n] + lines[n + 1:]))
            found = [d for d in got if d["message"].startswith("Unknown type ")]
            if not found:
                version += 1
                diags_after(client, uri, text, version, text)
                client.notify("textDocument/didClose", {"textDocument": {"uri": uri}})
                continue
            changed = "\n".join(lines[:n] + lines[n + 1:])
            wanted = [a for a in fixes(client, uri, found[0]) if a["title"] == f"Add '{deleted}'"]
            if not wanted:
                raise RuntimeError(f"no fix 'Add {deleted!r}' after deleting it from {path.name}")
            version += 1
            after = diags_after(client, uri, apply_edits(changed, action_edits(wanted[0], uri)), version, changed)
            if after:
                raise RuntimeError(f"{path.name} after adding {deleted!r} again: {after[:3]!r}")
            restored += 1
            version += 1
            diags_after(client, uri, text, version, text)
            client.notify("textDocument/didClose", {"textDocument": {"uri": uri}})
        if restored < 5:
            raise RuntimeError(f"only {restored} deleted using lines could be checked")
        typos = 0
        word = re.compile(r"\b[a-z][A-Za-z]{4,}\b")
        token_source = (COMPILER / "front/src/compiler/lexer/Token.cres").read_text(encoding="utf-8")
        keywords = set(re.findall(r'"([a-z][a-z0-9]*)"', token_source[token_source.index("static string[] texts()"):]))
        for attempt in range(60):
            if typos >= 8:
                break
            path = rng.choice(files)
            text = path.read_text(encoding="utf-8")
            lines = text.split("\n")
            body = [n for n, l in enumerate(lines) if l.startswith("        ") and l.rstrip().endswith(";")
                    and not l.strip().startswith("//")]
            if not body:
                continue
            n = rng.choice(body)
            words = [m for m in word.finditer(lines[n]) if '"' not in lines[n][:m.start()] and m.group() not in keywords]
            if not words:
                continue
            m = rng.choice(words)
            original = m.group()
            i = rng.randrange(1, len(original))
            typo = original[:i] + ("x" if original[i] != "x" else "y") + original[i + 1:]
            changed = lines[:]
            changed[n] = lines[n][:m.start()] + typo + lines[n][m.end():]
            uri, got = lsp_open(client, path, "\n".join(changed))
            here = [d for d in got if d["range"]["start"]["line"] == n and
                    (d["message"].endswith(" is not defined here") or " has no " in d["message"] or d["message"].startswith("Unknown type"))
                    and typo in d["message"]]
            if here:
                titles = [a["title"] for a in fixes(client, uri, here[0])]
                if f"Change to '{original}'" not in titles:
                    raise RuntimeError(f"typo {typo!r} for {original!r} in {path.name}:{n + 1}: fixes {titles!r}")
                typos += 1
            version += 1
            diags_after(client, uri, text, version, text)
            client.notify("textDocument/didClose", {"textDocument": {"uri": uri}})
        if typos < 5:
            raise RuntimeError(f"only {typos} typos could be checked")

        # (d) using ordnen auf jeder Datei: danach diagnose ohne Meldung, ein zweites Mal nichts
        organized = 0
        for path in files:
            answer = client.request("textDocument/codeAction", {"textDocument": {"uri": file_uri(path)},
                                                                "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 0}},
                                                                "context": {"diagnostics": [], "only": ["source.organizeImports"]}})
            for action in answer.get("result") or []:
                text = path.read_bytes().decode("utf-8")
                path.write_bytes(apply_edits(text, action_edits(action, file_uri(path))).encode("utf-8"))
                organized += 1
        code, out, err = run([str(crescc), "diagnose", str(STD), str(work)])
        if code != 0 or out.strip() or err.strip():
            raise RuntimeError(f"diagnose after organizing the using lines: {(code, out[:2000], err[:2000])!r}")
        for c in (client,):
            c.request("shutdown", None)
            c.notify("exit", None)
            c.process.stdin.close()
            c.process.wait(timeout=10 * TIME_SCALE)
        client = LspClient(crescc)
        client.request("initialize", {"processId": None, "rootUri": file_uri(work), "capabilities": {}})
        client.notify("initialized", {})
        curi, _ = lsp_open(client, checker, checker.read_text(encoding="utf-8"))
        cdoc = {"textDocument": {"uri": curi}}
        for path in files:
            answer = client.request("textDocument/codeAction", {"textDocument": {"uri": file_uri(path)},
                                                                "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 0}},
                                                                "context": {"diagnostics": [], "only": ["source.organizeImports"]}})
            if answer.get("result"):
                raise RuntimeError(f"organizing the using lines of {path.name} is not idempotent: {answer['result']!r}")

        # ---------------------------------------------------------------- Navigation
        # Symbole im Arbeitsbereich: jede Deklaration wird über ihren Namen gefunden
        declared = []
        for path in rng.sample(files, 10):
            for s in client.request("textDocument/documentSymbol", {"textDocument": {"uri": file_uri(path)}})["result"]:
                if s["kind"] == 12:
                    # die Funktion main: workspace/symbol listet Typen und ihre Member (T-2.18)
                    continue
                declared.append((path, s["name"], s["selectionRange"]["start"]["line"]))
                for child in s.get("children", []):
                    if child["name"] not in ("constructor", "destructor", "copy"):
                        declared.append((path, child["name"], child["selectionRange"]["start"]["line"]))
        for path, name, line in rng.sample(declared, min(80, len(declared))):
            found = timed("symbols", client, "workspace/symbol", {"query": name})
            if not any(f["name"] == name and uri_path(f["location"]["uri"]) == path.resolve()
                       and f["location"]["range"]["start"]["line"] == line for f in found):
                raise RuntimeError(f"workspace/symbol {name!r} misses {path.name}:{line + 1}: {found[:5]!r}")
            if found and found[0]["name"].lower() != name.lower():
                raise RuntimeError(f"workspace/symbol {name!r}: exact match not first: {found[:3]!r}")
        # Typhierarchie in beiden Richtungen gleich
        type_items = {}
        for path in files:
            for s in client.request("textDocument/documentSymbol", {"textDocument": {"uri": file_uri(path)}})["result"]:
                if s["kind"] in (5, 11):
                    pos = s["selectionRange"]["start"]
                    items = client.request("textDocument/prepareTypeHierarchy", {"textDocument": {"uri": file_uri(path)},
                                                                                 "position": pos})["result"]
                    if items:
                        type_items[items[0]["data"]["name"]] = items[0]
        supers = {}
        for n, it in list(type_items.items()):
            found = client.request("typeHierarchy/supertypes", {"item": it})["result"]
            supers[n] = {x["data"]["name"] for x in found}
            for x in found:
                # Obertypen aus der Standardbibliothek gehören zur Gegenprobe
                type_items.setdefault(x["data"]["name"], x)
        for n, it in type_items.items():
            if n not in supers:
                supers[n] = {x["data"]["name"] for x in client.request("typeHierarchy/supertypes", {"item": it})["result"]}
        subs = {n: {x["data"]["name"] for x in client.request("typeHierarchy/subtypes", {"item": it})["result"]}
                for n, it in type_items.items()}
        for n in type_items:
            for s in supers[n]:
                if s in subs and n not in subs[s]:
                    raise RuntimeError(f"{n} has supertype {s}, but {s} does not list {n} as subtype")
            for s in subs[n]:
                if n not in supers.get(s, {n}):
                    raise RuntimeError(f"{n} has subtype {s}, but {s} does not list {n} as supertype")
        if not any(subs.values()):
            raise RuntimeError("no subtypes in cres-compiler")
        # Aufrufhierarchie: B unter den ausgehenden von A genau dann, wenn A unter den eingehenden von B
        methods = []
        for path in rng.sample(files, 8):
            for s in client.request("textDocument/documentSymbol", {"textDocument": {"uri": file_uri(path)}})["result"]:
                for child in s.get("children", []):
                    if child["kind"] == 6:
                        methods.append((path, child["selectionRange"]["start"]))
        out_cache, in_cache, items = {}, {}, {}

        def item_at(path, pos):
            got = client.request("textDocument/prepareCallHierarchy", {"textDocument": {"uri": file_uri(path)}, "position": pos})["result"]
            return got[0] if got else None

        def outgoing(it):
            k = it["data"]["key"]
            if k not in out_cache:
                out_cache[k] = {x["to"]["data"]["key"]: x["to"] for x in client.request("callHierarchy/outgoingCalls", {"item": it})["result"]}
            return out_cache[k]

        def incoming(it):
            k = it["data"]["key"]
            if k not in in_cache:
                in_cache[k] = {x["from"]["data"]["key"]: x["from"] for x in timed("incoming", client, "callHierarchy/incomingCalls", {"item": it})}
            return in_cache[k]

        edges = 0
        for path, pos in rng.sample(methods, min(40, len(methods))):
            it = item_at(path, pos)
            if not it:
                raise RuntimeError(f"no call hierarchy item for the method at {path.name}:{pos['line'] + 1}")
            for k, callee in outgoing(it).items():
                if it["data"]["key"] not in incoming(callee):
                    raise RuntimeError(f"{it['name']} calls {callee['name']}, but its incoming calls miss {it['name']}")
                edges += 1
            for k, caller in incoming(it).items():
                if it["data"]["key"] not in outgoing(caller):
                    raise RuntimeError(f"{caller['name']} calls {it['name']} by its incoming calls, but not by its outgoing calls")
                edges += 1
        if edges < 40:
            raise RuntimeError(f"only {edges} call edges were checked")
        err_pos = next({"line": n, "character": l.index("void err(") + 5} for n, l in enumerate(checker.read_text(encoding="utf-8").split("\n"))
                       if "    void err(" in l)
        err_item = item_at(checker, err_pos)
        for _ in range(5):
            in_cache.pop(err_item["data"]["key"], None)
            if len(incoming(err_item)) < 20:
                raise RuntimeError("Checker.err has fewer than 20 callers")
        # Implementierungen sind Verweise in Unterklassen
        program = front / "compiler" / "sema" / "Program.cres"
        impl_checked = 0
        for path in (checker, program, server):
            text_lines = path.read_text(encoding="utf-8").split("\n")
            for n, l in enumerate(text_lines):
                m = re.match(r"\s+(?:virtual|abstract) .*?(\w+)\(", l)
                if not m:
                    continue
                pos = {"line": n, "character": l.index(m.group(1) + "(")}
                doc = {"textDocument": {"uri": file_uri(path)}}
                impl = client.request("textDocument/implementation", dict(doc, position=pos))["result"]
                refs = client.request("textDocument/references", dict(doc, position=pos, context={"includeDeclaration": True}))["result"]
                spots = {(uri_path(r["uri"]), r["range"]["start"]["line"], r["range"]["start"]["character"]) for r in refs}
                for i in impl:
                    if (uri_path(i["uri"]), i["range"]["start"]["line"], i["range"]["start"]["character"]) not in spots:
                        raise RuntimeError(f"implementation {i!r} of {m.group(1)} is not among its references")
                impl_checked += len(impl)
        # ---------------------------------------------------------------- Bereich formatieren
        ranges = 0
        # ohne Checker.cres: die Datei bleibt für den Teil danach offen (am Ende der Schleife steht didClose)
        fmt_files = rng.sample([f for f in files if f != checker], 6)
        for k, path in enumerate(fmt_files):
            text = path.read_text(encoding="utf-8")
            lines = text.split("\n")
            messy = [(l.lstrip() if l.strip() and rng.random() < 0.4 else l) for l in lines]
            messy_text = "\n".join(messy)
            uri, _ = lsp_open(client, path, messy_text)
            doc = {"textDocument": {"uri": uri}}
            whole = client.request("textDocument/formatting", dict(doc, options={"tabSize": 4, "insertSpaces": True}))["result"]
            formatted = apply_edits(messy_text, whole) if whole else messy_text
            for _ in range(8):
                a = rng.randrange(len(messy))
                b = min(len(messy) - 1, a + rng.randrange(1, 40))
                edits = timed("rangefmt", client, "textDocument/rangeFormatting",
                              dict(doc, range={"start": {"line": a, "character": 0}, "end": {"line": b, "character": 1}},
                                   options={"tabSize": 4, "insertSpaces": True}))
                result = apply_edits(messy_text, edits).split("\n")
                # die Zahl der Zeilen im Bereich darf sich ändern (Leerzeilen), die Zeilen davor und dahinter nicht
                tail = len(messy) - b - 1
                if (len(result) < a + tail or result[:a] != messy[:a]
                        or result[len(result) - tail:] != messy[b + 1:]):
                    raise RuntimeError(f"range formatting {a + 1}-{b + 1} of {path.name} changed text outside the range")
                ranges += 1
            # Bereich für Bereich ergibt dasselbe wie das ganze Dokument
            current = messy_text
            version += 1
            for a in range(0, len(messy), 37):
                edits = client.request("textDocument/rangeFormatting",
                                       dict(doc, range={"start": {"line": a, "character": 0}, "end": {"line": a + 36, "character": 200}},
                                            options={"tabSize": 4, "insertSpaces": True}))["result"]
                current = apply_edits(current, edits)
                version += 1
                client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": version},
                                                         "contentChanges": [{"text": current}]})
            if current != formatted:
                raise RuntimeError(f"formatting {path.name} range by range differs from formatting the whole document")
            version += 1
            diags_after(client, uri, text, version, text)
            client.notify("textDocument/didClose", doc)

        # ---------------------------------------------------------------- Tempo beim Tippen
        # Wie VS Code: nach jeder Änderung in einem Rumpf von Checker.cres Meldungen, dann Tokens
        # und Hinweise für den sichtbaren Bereich
        body_lines = [n for n, l in enumerate(checker_lines) if l.startswith("        ") and l.rstrip().endswith(";")]
        typing = []
        for step in range(8):
            at = rng.choice(body_lines)
            changed = checker_lines[:at] + ["        i64 tipp%d = %d;" % (step, step)] + checker_lines[at:]
            begin = time.monotonic()
            version += 1
            client.notify("textDocument/didChange", {"textDocument": {"uri": curi, "version": version},
                                                     "contentChanges": [{"text": "\n".join(changed)}]})
            client.current_diagnostics(curi)
            visible = {"start": {"line": max(0, at - 30), "character": 0}, "end": {"line": at + 30, "character": 0}}
            client.request("textDocument/semanticTokens/range", dict(cdoc, range=visible))
            client.request("textDocument/inlayHint", dict(cdoc, range=visible))
            typing.append(time.monotonic() - begin)
        client.request("shutdown", None)
        client.notify("exit", None)
        client.process.stdin.close()
        if client.process.wait(timeout=10 * TIME_SCALE) != 0:
            raise RuntimeError("crescc lsp did not exit cleanly")
    # Grenzen mit Spielraum für langsamere Rechner; die Ziele aus dem Plan gelten für die
    # Referenzmaschine (Windows, MSVC)
    limits = {"tokens": 400, "tokens100": 80, "hints100": 80, "actions": 400, "symbols": 200, "incoming": 600}
    slow = [f"{k} {ms(k):.0f} ms (limit {v} ms)" for k, v in limits.items() if ms(k) > v]
    if slow:
        raise RuntimeError("language server requests too slow: " + ", ".join(slow))
    print(f"crescc lsp comfort: semantic tokens Checker.cres {ms('tokens'):.0f} ms, 100 lines {ms('tokens100'):.0f} ms, "
          f"inlay hints 100 lines {ms('hints100'):.0f} ms, code actions {ms('actions'):.0f} ms, workspace symbols "
          f"{ms('symbols'):.0f} ms, incoming calls {ms('incoming'):.0f} ms, range formatting {ms('rangefmt'):.0f} ms; "
          f"{checked} tokens as their declarations, {probes} moves confirmed, {offered} fixes in rejected tests, "
          f"{restored} using lines restored, {typos} typos fixed, {organized} files organized, {edges} call edges, "
          f"{impl_checked} implementations, {ranges} ranges; typing with tokens and hints median "
          f"{statistics.median(typing) * 1000:.0f} ms")


DEBUG_PROGRAM = """class Rechner {
public:
    static i64 summe(i64 n) {
        i64 s = 0;
        for (i64 i = 1; i <= n; i++) {
            s = s + i;
        }
        return s;
    }
}

i32 main(string[] args) {
    i64 x = Rechner::summe(10);
    print(x.toString());
    return 0;
}
"""


def check_debug(crescc):
    """crescc build -g: the debugger shows .cres lines; without -g the C code has no #line (M20)."""
    with tempfile.TemporaryDirectory(prefix="cres-debug-") as tmp:
        work = Path(tmp)
        source = work / "prog.cres"
        source.write_text(DEBUG_PROGRAM, encoding="utf-8")
        exe = work / f"prog{EXE_SUFFIX}"
        env = dict(os.environ, CRES_HOME=str(ROOT))
        result = subprocess.run([str(crescc), "build", "-g", "-o", str(exe), str(source)], cwd=work, env=env,
                                capture_output=True, encoding="utf-8", timeout=300)
        if result.returncode != 0:
            raise RuntimeError(f"crescc build -g failed: {result.stdout}{result.stderr}")
        out = subprocess.run([str(exe)], capture_output=True, encoding="utf-8", timeout=60).stdout
        if out.strip() != "55":
            raise RuntimeError(f"program built with -g printed {out!r}")
        code, out, err = run([str(crescc), "c", str(STD), str(source), str(work / "plain.c")])
        if code != 0 or "#line" in (work / "plain.c").read_text(encoding="utf-8"):
            raise RuntimeError(f"crescc c without -g: {(code, out, err)!r} or #line in the C code")
        if WINDOWS:
            if not exe.with_suffix(".pdb").exists():
                raise RuntimeError("crescc build -g wrote no .pdb")
            print("crescc build -g: program runs, .pdb written, no #line without -g")
            return
        gdb = shutil.which("gdb")
        if gdb is None:
            if os.environ.get("CI"):
                raise RuntimeError("gdb is missing")
            print("crescc build -g: program runs; gdb not installed, breakpoint not checked")
            return
        result = subprocess.run([gdb, "-batch", "-nx", "-ex", "break prog.cres:6", "-ex", "run",
                                 "-ex", "bt 1", "-ex", "print s", str(exe)],
                                cwd=work, capture_output=True, encoding="utf-8", errors="replace", timeout=120)
        text = result.stdout + result.stderr
        if "Breakpoint 1" not in text or "prog.cres:6" not in text:
            raise RuntimeError(f"gdb did not stop at prog.cres:6:\n{text}")
        print("crescc build -g: gdb stops at prog.cres:6; no #line without -g")


DAP_PROGRAM = """using cres.sync.Thread;
using cres.sync.Task;

class Point {
public:
    i64 x;
    i64 y;
    string[] tags = [];
    constructor(i64 x, i64 y) {
        this.x = x;
        this.y = y;
    }
    i64 sum() {
        return x + y;
    }
    void move(i64 dx) mut {
        x = x + dx;
    }
}

class Line {
public:
    Point from;
    Point to;
    constructor(own Point from, own Point to) {
        this.from = from;
        this.to = to;
    }
}

class Work {
public:
    static i64 twice(i64 n) {
        i64 r = n * 2;
        return r;
    }
    static i64 forever() {
        while (true) {
        }
        return 0;
    }
    static i64 failing() {
        throw new ArgumentException("from watch");
    }
    static i64 take(own Point p) {
        return p.x;
    }
    static i64 boom(i64[] v) {
        return v[10];
    }
}

i32 main(string[] args) {
    Point p = new Point(3, 4);
    p.tags.push("a");
    Line line = new Line(new Point(1, 2), new Point(5, 6));
    i64 total = 0;
    for (i64 i = 0; i < 5; i++) {
        total += Work::twice(i);
    }
    print("total " + total.toString());
    i64 count = 0;
    for (i64 k = 0; k < 6; k++) {
        count += 1;
    }
    Task<i64> t = Thread::spawn(own () => {
        i64 inner = 7;
        return Work::twice(inner);
    });
    print("thread " + t.join().toString());
    try {
        throw new ArgumentException("caught one");
    } catch (ArgumentException e) {
        print("caught");
    }
    if (args.length > 0) {
        throw new ArgumentException("not caught");
    }
    i64[] v = [1, 2, 3];
    print(Work::boom(v).toString());
    return 0;
}
"""


# Two threads with a breakpoint in their loop, and expressions that take long, sleep or wait
DAP_REFUSED_PROGRAM = """class Item {
    string name;

public:
    constructor(string name) {
        this.name = name;
    }

    destructor() {
        print("~" + name);
    }
}

class Down {
public:
    static i64 deep(own Item item, i64 n) {
        return Down::deep(item, n + 1) + 1;
    }
}

i32 main(string[] args) {
    try {
        print(Down::deep(new Item("item"), 0).toString());
    } finally {
        print("end");
    }
    return 0;
}
"""

DAP_THREADS_PROGRAM = """using cres.sync.Thread;
using cres.sync.AtomicI64;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;

class Busy {
public:
    static i64 step(i64 n) {
        return n + 1;
    }
    static i64 many(i64 rounds) {
        i64 n = 0;
        for (i64 i = 0; i < rounds; i++) {
            n = step(n);
        }
        return n;
    }
    static i64 nap() {
        Thread::sleep(3);
        return 7;
    }
    static i64 waits() {
        (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(1);
        i64? v = rx.receive();
        return v ?? -1;
    }
    static own Thread start(own AtomicI64 count, i64 id) {
        return Thread::spawn(own () => {
            for (i64 k = 0; k < 200; k++) {
                discard count.add(id);
            }
        });
    }
}

i32 main(string[] args) {
    AtomicI64 count = AtomicI64::open(0);
    Thread a = Busy::start(count.clone(), 1);
    Thread b = Busy::start(count.clone(), 100);
    a.join();
    b.join();
    print(count.load().toString());
    return 0;
}
"""


class DapClient:
    """Minimal client of the Debug Adapter Protocol for `crescc dap`."""

    def __init__(self, crescc, cwd=None):
        import queue
        import threading
        self.process = subprocess.Popen([str(crescc), "dap"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, cwd=cwd)
        self.seq = 0
        self.messages = queue.Queue()
        self.events = []
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        import json
        stream = self.process.stdout
        while True:
            length = -1
            while True:
                line = stream.readline()
                if not line:
                    self.messages.put(None)
                    return
                line = line.strip()
                if not line:
                    if length >= 0:
                        break
                    continue
                if line.lower().startswith(b"content-length:"):
                    length = int(line.split(b":")[1])
            self.messages.put(json.loads(stream.read(length).decode("utf-8")))

    def _next(self):
        import queue
        try:
            message = self.messages.get(timeout=60 * TIME_SCALE)
        except queue.Empty:
            raise RuntimeError("dap: no answer from crescc dap in time (hang)") from None
        if message is None:
            raise RuntimeError("crescc dap ended: " + self.process.stderr.read().decode("utf-8", "replace"))
        return message

    def request(self, command, arguments=None):
        import json
        self.seq += 1
        body = json.dumps({"seq": self.seq, "type": "request", "command": command,
                           "arguments": arguments or {}}).encode("utf-8")
        self.process.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        self.process.stdin.flush()
        while True:
            message = self._next()
            if message["type"] == "response" and message["request_seq"] == self.seq:
                return message
            self.events.append(message)

    def event(self, name):
        for index, message in enumerate(self.events):
            if message.get("event") == name:
                return self.events.pop(index)
        while True:
            message = self._next()
            if message["type"] == "event" and message["event"] == name:
                return message
            self.events.append(message)

    def output(self, category):
        text = "".join(e["body"]["output"] for e in self.events
                       if e.get("event") == "output" and e["body"].get("category") == category)
        self.events = [e for e in self.events
                       if not (e.get("event") == "output" and e["body"].get("category") == category)]
        return text

    def stopped(self, reason):
        event = self.event("stopped")
        if event["body"]["reason"] != reason:
            raise RuntimeError(f"dap: stopped with {event['body']!r}, expected reason {reason!r}")
        return event["body"]

    def frames(self, thread):
        return self.request("stackTrace", {"threadId": thread})["body"]["stackFrames"]

    def variables(self, reference):
        listed = self.request("variables", {"variablesReference": reference})["body"]["variables"]
        return {v["name"]: v for v in listed}

    def locals(self, frame):
        scopes = self.request("scopes", {"frameId": frame})["body"]["scopes"]
        return self.variables(scopes[0]["variablesReference"])

    def evaluate(self, frame, expression):
        response = self.request("evaluate", {"expression": expression, "frameId": frame, "context": "watch"})
        if response["success"]:
            return True, response["body"]["result"]
        return False, response["message"]

    def close(self):
        self.request("disconnect")
        self.process.stdin.close()
        if self.process.wait(timeout=30) != 0:
            raise RuntimeError("dap: crescc dap did not exit with code 0")


# A second program error while the thread unwinds: the thread stops where it is, main unwinds, and
# the program ends although a thread is left (R-9.14, R-16.6)
DAP_STUCK_PROGRAM = """using cres.sync.Thread;

class Late {
public:
    destructor() {
        fail("second");
    }
}

i32 main(string[] args) {
    Thread t = Thread::spawn(own () => {
        Late l = new Late();
        fail("first");
    });
    t.join();
    return 0;
}
"""

# The destructor of the uncaught exception fails after main has ended (R-9.15)
DAP_AFTER_MAIN_PROGRAM = """class Mine : Exception {
public:
    constructor(string m) : base(m) { }

    destructor() {
        throw new Exception("late");
    }
}

i32 main(string[] args) {
    throw new Mine("first");
}
"""

# cresi keeps the keys and the values of a Map apart and shows its entries all the same (M67)
DAP_MAP_PROGRAM = """using cres.collections.Map;

class Box {
public:
    i64 n;

    constructor(i64 n) {
        this.n = n;
    }
}

i32 main(string[] args) {
    Map<i64, i64> numbers = new Map<i64, i64>();
    for (i64 i = 5; i < 8; i++) {
        numbers.put(i, i * 10);
    }
    discard numbers.remove(6);
    Map<string, Box> boxes = new Map<string, Box>();
    boxes.put("x", new Box(1));
    Map<i64, i64> empty = new Map<i64, i64>();
    print(numbers.length().toString() + boxes.length().toString() + empty.length().toString());
    return 0;
}
"""

DAP_CELL_PROGRAM = """class Box {
public:
    i64 n;

    constructor(i64 n) {
        this.n = n;
    }
}

enum Shape {
    Dot,
    Circle(i64 r)
}

i32 main(string[] args) {
    shared (Box, i64) t = (new Box(1), 2);
    shared (Box, i64) u = t;
    shared Func<i64, i64> f = own (i64 x) => x + 1;
    shared Shape s = Shape::Circle(9);
    weak (Box, i64) w = t;
    (i64, i64) plain = (3, 4);
    u.1 = 5;
    print(t.1.toString() + " " + f(1).toString());
    return 0;
}
"""


def dap_start(crescc, program, breakpoints, *, arguments=(), filters=("uncaught", "errors")):
    client = DapClient(crescc)
    response = client.request("initialize", {"adapterID": "cres"})
    if not response["success"] or not response["body"].get("supportsConditionalBreakpoints"):
        raise RuntimeError(f"dap: initialize returned {response!r}")
    client.event("initialized")
    if not client.request("launch", {"program": str(program), "args": list(arguments)})["success"]:
        raise RuntimeError("dap: launch failed")
    for path, items in breakpoints.items():
        response = client.request("setBreakpoints", {"source": {"path": str(path)}, "breakpoints": items})
        if [b["verified"] for b in response["body"]["breakpoints"]] != [True] * len(items):
            raise RuntimeError(f"dap: setBreakpoints returned {response!r}")
    client.request("setExceptionBreakpoints", {"filters": list(filters)})
    client.request("configurationDone")
    return client


def dap_expect(what, got, want):
    if got != want:
        raise RuntimeError(f"dap: {what}: got {got!r}, expected {want!r}")


def check_dap(crescc):
    """T-5: breakpoints, stepping, variables and read-only evaluation through `crescc dap`."""
    os.environ.setdefault("CRES_HOME", str(ROOT))
    lines = DAP_PROGRAM.splitlines()

    def line_of(text):
        return next(i + 1 for i, line in enumerate(lines) if text in line)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        program = tmp / "prog.cres"
        program.write_text(DAP_PROGRAM, encoding="utf-8")
        at_total = line_of("total += Work::twice(i);")
        client = dap_start(crescc, program, {program: [
            {"line": at_total, "condition": "i == 3"},
            {"line": line_of('print("total "'), "logMessage": "sum is {total} and {p.sum()}"},
            {"line": line_of("count += 1;"), "hitCondition": "4"},
            {"line": line_of("i64 inner = 7;")},
        ]})
        # condition: only the round with i == 3
        body = client.stopped("breakpoint")
        main_thread = body["threadId"]
        frames = client.frames(main_thread)
        dap_expect("frame at the conditional breakpoint", (frames[0]["name"], frames[0]["line"],
                                                          frames[0]["source"]["name"]), ("main", at_total, "prog.cres"))
        frame = frames[0]["id"]
        local = client.locals(frame)
        dap_expect("locals", {n: local[n]["value"] for n in ("i", "total", "p")}, {"i": "3", "total": "6", "p": "Point"})
        # nested objects and vectors
        fields = client.variables(local["p"]["variablesReference"])
        dap_expect("fields of p", (fields["x"]["value"], fields["y"]["value"], fields["tags"]["value"]),
                   ("3", "4", "[1 element]"))
        dap_expect("elements of p.tags", client.variables(fields["tags"]["variablesReference"])["[0]"]["value"], '"a"')
        ends = client.variables(local["line"]["variablesReference"])
        dap_expect("line.to.y", client.variables(ends["to"]["variablesReference"])["y"]["value"], "6")
        # evaluation: field, arithmetic, method call, static call, new
        for expression, want in [("p.x", "3"), ("total + i * 10", "36"), ("p.sum()", "7"), ("line.to.sum()", "11"),
                                 ("p.tags.length", "1"), ("Work::twice(21)", "42"), ("new Point(1, 2).sum()", "3"),
                                 ('"a" + i.toString()', '"a3"'), ("p.tags[0]", '"a"')]:
            dap_expect("evaluate " + expression, client.evaluate(frame, expression), (True, want))
        # read-only: assignment, mut call and move are rejected with their rule
        for expression, rule in [("total = 5", "[R-8.19]"), ("p.x = 9", "[R-5.13]"), ("p.move(1)", "[R-5.10]"),
                                 ("Work::take(p)", "[R-5."), ("nix", "[R-8.16]"), ("1 +", "[Syntax]")]:
            ok, text = client.evaluate(frame, expression)
            if ok or not text.startswith(rule):
                raise RuntimeError(f"dap: evaluate {expression!r} returned {(ok, text)!r}, expected an error with {rule}")
        # an exception and an endless loop during evaluation leave the program untouched
        dap_expect("exception in evaluation", client.evaluate(frame, "Work::failing()"),
                   (False, "ArgumentException: from watch"))
        ok, text = client.evaluate(frame, "Work::forever()")
        if ok or not text.startswith("Timeout"):
            raise RuntimeError(f"dap: the endless loop returned {(ok, text)!r}")
        dap_expect("state after failed evaluations", client.evaluate(frame, "total + p.x"), (True, "9"))
        # stepping
        client.request("stepIn", {"threadId": main_thread})
        client.stopped("step")
        frames = client.frames(main_thread)
        dap_expect("step in", ([f["name"] for f in frames], frames[0]["line"]),
                   (["Work.twice", "main"], line_of("i64 r = n * 2;")))
        client.request("next", {"threadId": main_thread})
        client.stopped("step")
        dap_expect("step over", client.frames(main_thread)[0]["line"], line_of("return r;"))
        client.request("stepOut", {"threadId": main_thread})
        client.stopped("step")
        dap_expect("step out", client.frames(main_thread)[0]["name"], "main")
        # hit count: the fourth round; before it the log message instead of a stop
        client.request("continue", {"threadId": main_thread})
        client.stopped("breakpoint")
        frame = client.frames(main_thread)[0]["id"]
        dap_expect("hit count", client.evaluate(frame, "k"), (True, "3"))
        dap_expect("log message", client.output("console"), "sum is 20 and 7\n")
        dap_expect("program output as events", client.output("stdout"), "total 20\n")
        # a breakpoint in a second thread; main stays visible
        client.request("continue", {"threadId": main_thread})
        other = client.stopped("breakpoint")["threadId"]
        if other == main_thread:
            raise RuntimeError("dap: the breakpoint in the lambda stopped the main thread")
        names = sorted(t["name"] for t in client.request("threads")["body"]["threads"])
        dap_expect("threads", names, ["Thread 1", "main"])
        dap_expect("frames of the thread", [f["name"] for f in client.frames(other)], ["Lambda"])
        dap_expect("frames of main while the thread is stopped", [f["name"] for f in client.frames(main_thread)], ["main"])
        # a program error stops before unwinding
        client.request("continue", {"threadId": other})
        body = client.stopped("exception")
        dap_expect("program error", body["text"], "IndexError: Index 10 is outside 0..3")
        frames = client.frames(body["threadId"])
        dap_expect("frames at the program error", [f["name"] for f in frames], ["Work.boom", "main"])
        dap_expect("evaluate at the program error", client.evaluate(frames[0]["id"], "v.length"), (True, "3"))
        client.request("continue", {"threadId": body["threadId"]})
        dap_expect("exit code", client.event("exited")["body"]["exitCode"], 2)
        client.event("terminated")
        dap_expect("output at the end", client.output("stdout"), "thread 14\ncaught\n")
        if "IndexError" not in client.output("stderr"):
            raise RuntimeError("dap: the program error is missing on stderr")
        client.close()

        # an uncaught exception stops, a caught one does not
        client = dap_start(crescc, program, {}, arguments=["x"])
        body = client.stopped("exception")
        dap_expect("uncaught exception", body["text"], "ArgumentException: not caught")
        client.request("continue", {"threadId": body["threadId"]})
        dap_expect("exit code after an exception", client.event("exited")["body"]["exitCode"], 1)
        client.close()

        # A thread is left when the program ends: the adapter still answers until disconnect
        # (before this was fixed it ended right after the event terminated; found by dap-fuzz).
        program = tmp / "stuck.cres"
        program.write_text(DAP_STUCK_PROGRAM, encoding="utf-8")
        client = dap_start(crescc, program, {})
        body = client.stopped("exception")
        client.request("continue", {"threadId": body["threadId"]})
        dap_expect("exit code with a thread that is left", client.event("exited")["body"]["exitCode"], 2)
        client.event("terminated")
        response = client.request("threads")
        dap_expect("a request after the end", (response["success"], response["message"]), (False, "The program has ended"))
        client.close()

        # An error after the end of main has no frame that could be shown: it is only reported.
        program = tmp / "after.cres"
        program.write_text(DAP_AFTER_MAIN_PROGRAM, encoding="utf-8")
        client = dap_start(crescc, program, {})
        for text in ("Mine: first", "Exception: late"):
            body = client.stopped("exception")
            dap_expect("exception at the end of the program", body["text"], text)
            if not client.frames(body["threadId"]):
                raise RuntimeError(f"dap: stopped without frames at {text}")
            client.request("continue", {"threadId": body["threadId"]})
        dap_expect("exit code after an error in the destructor", client.event("exited")["body"]["exitCode"], 2)
        if any(e.get("event") == "stopped" for e in client.events):
            raise RuntimeError("dap: stopped after the end of main")
        if "DestructorError" not in client.output("stderr"):
            raise RuntimeError("dap: the error of the destructor is missing on stderr")
        client.close()

        # a project with several files: breakpoint in a second file
        project = tmp / "app"
        (project / "src" / "app" / "util").mkdir(parents=True)
        (project / "cres.yaml").write_text("name: app\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\n"
                                           "sources:\n  - src\n", encoding="utf-8")
        helper = project / "src" / "app" / "util" / "Helper.cres"
        helper.write_text("package app.util;\n\nexport class Helper {\npublic:\n    static i64 square(i64 n) {\n"
                          "        i64 result = n * n;\n        return result;\n    }\n}\n", encoding="utf-8")
        (project / "src" / "main.cres").write_text("using app.util.Helper;\n\ni32 main(string[] args) {\n"
                                                   "    print(Helper::square(7).toString());\n    return 0;\n}\n",
                                                   encoding="utf-8")
        client = dap_start(crescc, project, {helper: [{"line": 7}]})
        body = client.stopped("breakpoint")
        frames = client.frames(body["threadId"])
        dap_expect("frames in the project", [(f["name"], f["source"]["name"], f["line"]) for f in frames],
                   [("Helper.square", "Helper.cres", 7), ("main", "main.cres", 4)])
        dap_expect("evaluate in the project", client.evaluate(frames[0]["id"], "result + n"), (True, "56"))
        client.request("continue", {"threadId": body["threadId"]})
        dap_expect("exit code of the project", client.event("exited")["body"]["exitCode"], 0)
        dap_expect("output of the project", client.output("stdout"), "49\n")
        client.close()

        # An evaluation at the stop of a call that cannot begin (StackOverflowError) changes nothing in
        # the program: the arguments of that call are released afterwards. Before this was fixed, the
        # evaluation forgot the call, and the destructor of its argument did not run (found by
        # dap-fuzz, session 103 with seed 0).
        program = tmp / "refused.cres"
        program.write_text(DAP_REFUSED_PROGRAM, encoding="utf-8")
        client = dap_start(crescc, program, {})
        thread = client.stopped("exception")["threadId"]
        frame = client.frames(thread)[0]["id"]
        dap_expect("evaluate where a call cannot begin", client.evaluate(frame, "n > 1000"), (True, "true"))
        client.request("continue", {"threadId": thread})
        dap_expect("exit code after the refused call", client.event("exited")["body"]["exitCode"], 2)
        dap_expect("output after the refused call", client.output("stdout"), "~item\nend\n")
        client.close()

        # While one thread is stopped, an evaluation in it keeps the lock of the interpreter:
        # before this was fixed, a long evaluation gave it up at a cancellation point, the other
        # thread ran to its breakpoint and waited for the editor, and the request to the first
        # thread never got its answer (found by dap-fuzz, session 519 with seed 0).
        program = tmp / "threads.cres"
        program.write_text(DAP_THREADS_PROGRAM, encoding="utf-8")
        at_add = next(i + 1 for i, line in enumerate(DAP_THREADS_PROGRAM.splitlines()) if "discard count.add(id);" in line)
        client = dap_start(crescc, program, {program: [{"line": at_add}]})
        for _ in range(3):
            thread = client.stopped("breakpoint")["threadId"]
            frame = client.frames(thread)[0]["id"]
            before = client.evaluate(frame, "count.load()")
            for _ in range(4):
                dap_expect("a long evaluation in a stopped thread", client.evaluate(frame, "Busy::many(20000)"), (True, "20000"))
            dap_expect("sleeping in an evaluation", client.evaluate(frame, "Busy::nap()"), (True, "7"))
            ok, text = client.evaluate(frame, "Busy::waits()")
            if ok or not text.startswith("ThreadError: The program is stopped"):
                raise RuntimeError(f"dap: waiting in an evaluation returned {(ok, text)!r}")
            dap_expect("no other thread ran during the evaluations", client.evaluate(frame, "count.load()"), before)
            other = [e["body"] for e in client.events if e.get("event") == "stopped"]
            if other:
                raise RuntimeError(f"dap: another thread stopped during an evaluation: {other!r}")
            client.request("continue", {"threadId": thread})
        thread = client.stopped("breakpoint")["threadId"]
        client.request("setBreakpoints", {"source": {"path": str(program)}, "breakpoints": []})
        client.request("continue", {"threadId": thread})
        dap_expect("exit code with two threads", client.event("exited")["body"]["exitCode"], 0)
        dap_expect("output with two threads", client.output("stdout"), "20200\n")
        client.close()

        # The entries of a Map: without the removed one, a number like any other value (M67)
        program = tmp / "maps.cres"
        program.write_text(DAP_MAP_PROGRAM, encoding="utf-8")
        at_print = next(i + 1 for i, line in enumerate(DAP_MAP_PROGRAM.splitlines()) if "print(" in line)
        client = dap_start(crescc, program, {program: [{"line": at_print}]})
        body = client.stopped("breakpoint")
        local = client.locals(client.frames(body["threadId"])[0]["id"])
        shown = {}
        for name in ("numbers", "boxes", "empty"):
            entries = client.variables(local[name]["variablesReference"]) if local[name]["variablesReference"] else {}
            shown[name] = {n: [client.variables(e["variablesReference"])[f]["value"] for f in ("key", "value")] for n, e in entries.items()}
        dap_expect("entries of a Map", shown, {"numbers": {"[0]": ["5", "50"], "[1]": ["7", "70"]}, "boxes": {"[0]": ['"x"', "Box"]}, "empty": {}})
        client.request("continue", {"threadId": body["threadId"]})
        dap_expect("exit code with maps", client.event("exited")["body"]["exitCode"], 0)
        client.close()

        # A shared value (M63, R-4.53) is shown as its value, not as the cell that holds it: two
        # holders show the same tuple, with the parts of the tuple, and a weak reference shows it
        # while a holder lives.
        program = tmp / "cells.cres"
        program.write_text(DAP_CELL_PROGRAM, encoding="utf-8")
        at_print = next(i + 1 for i, line in enumerate(DAP_CELL_PROGRAM.splitlines()) if "print(t.1" in line)
        client = dap_start(crescc, program, {program: [{"line": at_print}]})
        body = client.stopped("breakpoint")
        frame = client.frames(body["threadId"])[0]["id"]
        local = client.locals(frame)
        dap_expect("shared values as variables", {n: (local[n]["value"], local[n].get("type")) for n in ("t", "u", "f", "s", "w")},
                   {"t": ("(Box, 5)", "tuple"), "u": ("(Box, 5)", "tuple"), "f": ("lambda", "Func"),
                    "s": ("Circle(9)", "Shape"), "w": ("weak (Box, 5)", "tuple")})
        parts = client.variables(local["u"]["variablesReference"])
        dap_expect("parts of a shared tuple", {k: (v["value"], v.get("type")) for k, v in parts.items()},
                   {"0": ("Box", "Box"), "1": ("5", "i64")})
        dap_expect("object in a shared tuple",
                   {k: v["value"] for k, v in client.variables(parts["0"]["variablesReference"]).items()}, {"n": "1"})
        dap_expect("data of a shared enum",
                   {k: v["value"] for k, v in client.variables(local["s"]["variablesReference"]).items()}, {"0": "9"})
        for expression, value in (("t", "(Box, 5)"), ("u.0.n", "1"), ("t.1 + u.1", "10"), ("f(4)", "5"),
                                  ("same(t, u)", "true"), ("s", "Circle(9)"), ("w", "weak (Box, 5)"), ("plain", "(3, 4)")):
            dap_expect(f"evaluate {expression} with shared values", client.evaluate(frame, expression), (True, value))
        client.request("continue", {"threadId": body["threadId"]})
        dap_expect("exit code with shared values", client.event("exited")["body"]["exitCode"], 0)
        dap_expect("output with shared values", client.output("stdout"), "5 2\n")
        client.close()
    import dap_checks
    dap_checks.run(sys.modules[__name__], crescc)
    print("dap: breakpoints, stepping, threads, variables and evaluation passed")


def check_jobs(crescc):
    """Messages, generated C code with its parts and test results do not depend on CRES_JOBS
    (T-7.2, M27; parts M30)."""
    repeat = 10
    with tempfile.TemporaryDirectory(prefix="cres-jobs-") as tmp:
        work = Path(tmp)
        # the compiler itself with errors in many classes, so that messages come from many units
        project = work / "project"
        shutil.copytree(COMPILER / "src", project / "src")
        shutil.copy(COMPILER / "cres.yaml", project / "cres.yaml")
        shutil.copytree(COMPILER / "front", project / "front")
        files = sorted((project / "src").rglob("*.cres")) + sorted((project / "front").rglob("*.cres"))
        for i, path in enumerate(files[::4]):
            with open(path, "a", encoding="utf-8", newline="") as f:
                f.write(f"\nclass M27Jobs{i} {{\npublic:\n    i64 f(string s) {{\n        i32 a = s;\n"
                        f"        missing{i}();\n        return s;\n    }}\n}}\n")
        commands = {
            "diagnose with errors": [str(crescc), "diagnose", str(STD), str(project)],
            "diagnose": [str(crescc), "diagnose", str(STD), str(COMPILER)],
            "c --release": [str(crescc), "c", "--release", str(STD), str(COMPILER), str(work / "out.c")],
        }
        for name, command in commands.items():
            seen = {}
            for jobs in (1, 2, 8):
                for _ in range(repeat):
                    code, out, err = run(command, env={"CRES_JOBS": str(jobs)})
                    if name == "c --release":
                        out = (work / "out.c").read_text(encoding="utf-8")
                    seen.setdefault((code, out, err), []).append(jobs)
            if len(seen) != 1:
                raise RuntimeError(f"{name}: the result depends on CRES_JOBS: {[sorted(set(v)) for v in seen.values()]}")
            (code, out, err), = seen
            if name == "c --release":
                parts = re.findall(r"(?m)^#if !defined\(CRES_PART\) \|\| CRES_PART == (\d+)$", out)
                header = re.match(r"/\* .*; Teile: (\d+) \*/", out)
                if len(parts) < 2 or not header or int(header.group(1)) != len(parts) or parts != [str(k) for k in range(len(parts))]:
                    raise RuntimeError(f"{name}: expected the C code in numbered parts, found {len(parts)} markers")
            if name == "diagnose with errors" and out.count("error ") < len(files[::4]):
                raise RuntimeError(f"{name}: expected messages from every changed file, got {out[:400]!r}")
            what = f"{name} (with its parts)" if name == "c --release" else name
            print(f"jobs: {what} the same with CRES_JOBS=1, 2 and 8 ({repeat} runs each)")
        seen = {}
        for jobs in (1, 2, 8):
            for _ in range(3):
                result = subprocess.run([str(crescc), "test", "-v", "--check-only"], cwd=ROOT, input="",
                                        encoding="utf-8", capture_output=True, timeout=600,
                                        env=dict(os.environ, CRES_JOBS=str(jobs)))
                seen.setdefault((result.returncode, result.stdout, result.stderr), []).append(jobs)
        if len(seen) != 1:
            raise RuntimeError(f"test --check-only: the result depends on CRES_JOBS: {[sorted(set(v)) for v in seen.values()]}")
        (code, out, err), = seen
        if code != 0:
            raise RuntimeError(f"test --check-only failed: {out[-2000:]}{err[-2000:]}")
        print("jobs: test --check-only the same with CRES_JOBS=1, 2 and 8 (3 runs each)")


CACHE_CLASSES = 6


def cache_program(params):
    """Source and expected output of a probe program for check_cache: classes with a literal,
    static fields and a method each, a lambda and optionally an extra class."""
    lines, expected = [], []
    for k, (tag, base, mult) in enumerate(params["classes"]):
        lines += [f"class C{k} {{", "public:",
                  f'    static const string TAG = "{tag}";',
                  f"    static const i64 BASE = {base};",
                  "    string f(i64 x) {",
                  f'        return TAG + "-" + (x * {mult} + BASE).toString();',
                  "    }", "}", ""]
        expected.append(f"{tag}-{(k + 1) * mult + base}")
    if params["extra"] is not None:
        lines += ["class Extra {", "public:", "    static string g() {",
                  f'        return "extra {params["extra"]}";', "    }", "}", ""]
        expected.append(f"extra {params['extra']}")
    lines += ["i32 main(string[] args) {"]
    for k in range(len(params["classes"])):
        lines += [f"    C{k} c{k} = new C{k}();", f"    print(c{k}.f({k + 1}));"]
    if params["extra"] is not None:
        lines += ["    print(Extra::g());"]
    lines += [f"    Func<i64, i64> h = own (i64 y) => y + {params['add']};",
              "    print(h(5).toString());", "    return 0;", "}", ""]
    expected.append(str(5 + params["add"]))
    return "\n".join(lines), "\n".join(expected)


# Conformance tests that check_cache runs with small parts. A program then has about 40 parts, each a
# start of the C compiler: 46,600 starts for the 568 runtime tests of 26.12.2026, 41 to more than 60
# minutes on the Windows runner. So the CI spreads them over three jobs (check.py cache --part N).
CACHE_TESTS = {
    1: ("ch04_types", "ch06_null_safety", "ch07_classes"),    # 13,700 starts, those of ch04 take longer
    2: ("ch05_ownership",),    # 15,200, and check_cache_builds
    3: ("ch08_statements", "ch09_exceptions", "ch10_lambdas"),    # 17,700
}


def check_cache(crescc, part=None, limit=2400.0):
    """Builds with the build cache give the same programs as builds without it (chapter Tools,
    section 8, M30): changes, damaged entries, concurrent builds, builds while entries disappear,
    the size limit, C and C++ sources, small parts. part: only this part of the check."""
    if part in (None, 2):
        check_cache_builds(crescc)
    for chapter in sorted(c for p in CACHE_TESTS if part in (None, p) for c in CACHE_TESTS[p]):
        check_cache_tests(crescc, chapter, limit)


def check_cache_tests(crescc, chapter, limit):
    """Conformance tests of a chapter with very small parts (literals, lambdas and data across parts).
    limit: seconds for the chapter."""
    # a virus scanner that still reads a new program must not hide the result behind an error of its own
    with tempfile.TemporaryDirectory(prefix="cres-cache-", ignore_cleanup_errors=True) as tmp:
        cache, root = Path(tmp) / "cache", Path(tmp) / "root"
        shutil.copytree(CONFORMANCE / chapter, root / "conformance" / chapter)
        tests = len(list((root / "conformance" / chapter / "runtime").iterdir()))
        scratch = str(Path(tmp) / "tmp")    # a crescc test that is ended leaves its directories behind
        env = dict(os.environ, CRES_BUILD_CACHE=str(cache), CRES_PART_SIZE="4096", TEMP=scratch, TMP=scratch, TMPDIR=scratch)
        os.mkdir(scratch)
        start = time.monotonic()
        try:
            code, out, err = process_tree.run_tree([str(crescc), "test", str(root)], cwd=ROOT, env=env, limit=limit)
        except process_tree.TimeLimit as e:
            # crescc test prints its results at the end; the programs in the cache show how far it was
            built = sum(1 for _ in (cache / "p").rglob("*.sum"))
            raise RuntimeError(
                f"cache: time limit: the conformance tests of {chapter} with small parts were not finished after {limit:g} s "
                f"and were ended; {built} of about {2 * tests} programs were built\n"
                f"output of crescc test: {(e.stdout[-3000:] + e.stderr[-2000:]).strip() or '(none)'}\n"
                "running at that time:\n  " + "\n  ".join(c[:300] for c in e.running)) from None
        if code != 0:
            raise RuntimeError(f"cache: conformance tests of {chapter} with small parts failed: {out[-3000:]}{err[-2000:]}")
        print(f"cache: conformance tests of {chapter} pass with CRES_PART_SIZE=4096 ({tests} runtime tests, "
              f"{time.monotonic() - start:.0f} s)")


def check_cache_builds(crescc):
    """The parts of check_cache with programs of its own."""
    import copy
    import random
    project_check.check_switches(crescc)
    rng = random.Random(30)
    with tempfile.TemporaryDirectory(prefix="cres-cache-") as tmp:
        work = Path(tmp)
        cache = work / "cache"
        base_env = {"CRES_BUILD_CACHE": str(cache), "CRES_BUILD_CACHE_TRACE": "1"}

        def build(params, name, *, env=None, part_size=None):
            source, expected = cache_program(params)
            src = work / f"{name}.cres"
            exe = work / f"{name}{EXE_SUFFIX}"
            write(src, source)
            e = dict(base_env, **(env or {}))
            if part_size:
                e["CRES_PART_SIZE"] = str(part_size)
            result = subprocess.run([str(crescc), "build", str(src), "-o", str(exe)], cwd=work, input="",
                                    encoding="utf-8", capture_output=True, timeout=600,
                                    env=dict(os.environ, **e))
            if result.returncode != 0:
                raise RuntimeError(f"cache: build of {name} failed: {result.stdout}{result.stderr}")
            code, out, err = run([str(exe)], cwd=work)
            if code != 0 or out.strip().replace("\r", "") != expected:
                raise RuntimeError(f"cache: {name} printed {out!r} (exit {code}, {err!r}), expected {expected!r}")
            return result.stderr

        def counts(trace):
            return (trace.count(") compiled"), trace.count(") hit"), "program hit" in trace)

        # 1. 30 changes in a row, alternately with many small parts and as one part; each
        # build is checked against the output the program must print
        params = {"classes": [(f"t{k}", k * 10, k + 2) for k in range(CACHE_CLASSES)], "extra": None, "add": 1}
        history = []
        partial = 0
        for i in range(30):
            p = copy.deepcopy(params)
            what = i % 6
            if what == 0 and history:
                p = copy.deepcopy(history[rng.randrange(len(history))][0])
            elif what == 1:
                k = rng.randrange(CACHE_CLASSES)
                tag, base, mult = p["classes"][k]
                p["classes"][k] = (f"x{i}", base, mult)
            elif what == 2:
                k = rng.randrange(CACHE_CLASSES)
                tag, base, mult = p["classes"][k]
                p["classes"][k] = (tag, base, mult + i)
            elif what == 3:
                p["extra"] = None if p["extra"] is not None else i
            elif what == 4:
                p["add"] = i
            else:
                k = rng.randrange(CACHE_CLASSES)
                tag, base, mult = p["classes"][k]
                p["classes"][k] = (tag, base + i, mult)
            small = i % 2 == 0
            seen_before = any(h == (p, small) for h in history)
            trace = build(p, "probe", part_size=2048 if small else None)
            compiled, hits, program = counts(trace)
            if seen_before and not program:
                raise RuntimeError(f"cache: change {i}: an unchanged program was built again: {trace}")
            if small and not program and hits > 0 and compiled > 0:
                partial += 1
            history.append((p, small))
            params = p
        if partial == 0:
            raise RuntimeError("cache: no build reused parts of an earlier build")
        print(f"cache: 30 changes built correctly; {partial} builds reused unchanged parts")

        # 2. without the cache the same programs
        for i in range(3):
            p, small = history[-1 - i]
            build(p, "nocache", env={"CRES_BUILD_CACHE": "off"}, part_size=2048 if small else None)
        print("cache: builds without the cache print the same")

        # 3. damaged entries count as missing: every object file changed, every third
        # checksum file cut off, the programs removed
        shutil.rmtree(cache / "p", ignore_errors=True)
        damaged = 0
        for path in sorted((cache / "o").rglob("*")):
            if not path.is_file():
                continue
            if path.suffix == ".sum":
                if damaged % 3 == 0:
                    path.write_bytes(path.read_bytes()[:5])
                continue
            data = bytearray(path.read_bytes())
            data[len(data) // 2] ^= 0x55
            path.write_bytes(bytes(data))
            damaged += 1
        p, small = history[-1]
        trace = build(p, "damaged", part_size=2048 if small else None)
        compiled, hits, program = counts(trace)
        if hits or program or "runtime hit" in trace:
            raise RuntimeError(f"cache: a damaged entry was used: {trace}")
        print(f"cache: {damaged} damaged entries were rebuilt")

        # 4. eight builds at the same time with one cache
        shutil.rmtree(cache, ignore_errors=True)
        jobs = [(history[-1 - (i % 4)][0], f"par{i}") for i in range(8)]
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda job: build(job[0], job[1], part_size=2048), jobs))
        trace = build(history[-1][0], "par0", part_size=2048)
        if "program hit" not in trace:
            raise RuntimeError(f"cache: after concurrent builds the program was not in the cache: {trace}")
        print("cache: 8 concurrent builds with one cache are correct")

        # 4b. builds while entries disappear, as when another run cleans up or stores the same
        #     entry: a hit is copied and checked, and the copy is linked (before, the linker
        #     could miss an entry it had found; LNK1181 under load)
        import random
        import threading
        import time
        stop = threading.Event()
        removed = [0]

        def remover():
            rng = random.Random(4)
            while not stop.is_set():
                files = [f for f in (cache / "o").rglob("*") if f.is_file() and f.suffix != ".sum"]
                if files:
                    try:
                        rng.choice(files).unlink()
                        removed[0] += 1
                    except OSError:
                        pass    # open at this moment (Windows)
                time.sleep(0.005)

        thread = threading.Thread(target=remover)
        thread.start()
        try:
            for _ in range(3):
                with ThreadPoolExecutor(8) as pool:
                    list(pool.map(lambda job: build(job[0], job[1] + "x", part_size=2048), jobs))
        finally:
            stop.set()
            thread.join()
        if removed[0] == 0:
            raise RuntimeError("cache: no entry was deleted during the builds")
        print(f"cache: 24 builds while {removed[0]} entries were deleted are correct")

        # 5. size limit: after a build that stores something the cache shrinks to the limit.
        #    Files that do not come from the cache are neither counted nor deleted, although
        #    they are the oldest ones, also in the directories of the cache
        foreign = [cache / "thesis.txt", cache / "photos/a.jpg", cache / "o/note.txt",
                   cache / "p/photos/b.jpg", cache / "native/src/lib.c",
                   next(d for d in sorted((cache / "o").iterdir()) if d.is_dir()) / "mine.txt"]
        code, before, err = run([str(crescc), "cache", "info"], env=base_env)
        for path in foreign:
            write(path, "x" * 1_000_000)
            os.utime(path, (0, 0))

        def foreign_kept(what):
            missing = [str(p.relative_to(cache)) for p in foreign if not p.is_file()]
            if missing:
                raise RuntimeError(f"cache: {what} deleted files that do not come from the cache: {missing}")

        code, out, err = run([str(crescc), "cache", "info"], env=base_env)
        if out != before:
            raise RuntimeError(f"cache: cache info counts files that do not come from the cache: {before!r}, {out!r}")
        size = int(re.search(r"Size: (\d+) bytes", out).group(1))
        limit = size // 2
        p = copy.deepcopy(history[-1][0])
        p["add"] = 1000
        build(p, "limit", env={"CRES_BUILD_CACHE_SIZE": str(limit)}, part_size=2048)
        code, out, err = run([str(crescc), "cache", "info"], env=dict(base_env, CRES_BUILD_CACHE_SIZE=str(limit)))
        now = int(re.search(r"Size: (\d+) bytes", out).group(1))
        if now > limit:
            raise RuntimeError(f"cache: {now} bytes after cleaning up, limit {limit}: {out}")
        foreign_kept("cleaning up at the limit")
        code, out, err = run([str(crescc), "cache", "clean"], env=base_env)
        if code != 0 or "do not belong to the cache" not in out:
            raise RuntimeError(f"cache: cache clean returned {(code, out, err)!r}")
        foreign_kept("cache clean")
        left = sorted(p for p in cache.rglob("*") if p.is_file())
        if left != sorted(foreign):
            raise RuntimeError(f"cache: files after cache clean: {[str(p.relative_to(cache)) for p in left]}")
        code, out, err = run([str(crescc), "cache", "info"], env=base_env)
        if "Entries: 0" not in out:
            raise RuntimeError(f"cache: not empty after cache clean: {out}")
        shutil.rmtree(cache)
        build(p, "limit", part_size=2048)
        code, out, err = run([str(crescc), "cache", "clean"], env=base_env)
        if code != 0 or cache.exists():
            raise RuntimeError(f"cache: cache clean left the directory: {(code, out, err)!r}")
        print(f"cache: limit {limit} bytes kept ({size} -> {now}); cache clean empties it and keeps other files")

        # 5b. settings: "off" in any case, a size that is none is an error before building
        build(p, "limit", env={"CRES_BUILD_CACHE": "OFF"}, part_size=2048)
        if (work / "OFF").exists():
            raise RuntimeError("cache: CRES_BUILD_CACHE=OFF made a directory")
        for size_text in ("0", "-1", "abc", "1.5G", "99999999999G"):
            for command in (["build", str(work / "limit.cres"), "-o", str(work / "none")], ["cache", "clean"]):
                code, out, err = run([str(crescc)] + command, env=dict(base_env, CRES_BUILD_CACHE_SIZE=size_text))
                if code != 1 or "CRES_BUILD_CACHE_SIZE" not in out + err:
                    raise RuntimeError(f"cache: {command[0]} with CRES_BUILD_CACHE_SIZE={size_text} returned {(code, out, err)!r}")
        print("cache: CRES_BUILD_CACHE=OFF switches it off; a size that is none is an error")

        # 6. C sources of nativeLibraries (M35, R-15.20): a second build compiles no C source, a
        #    change in one of two sources compiles only that one, a header compiles both; two
        #    libraries with the same symbol give the hint about shared: true
        shutil.rmtree(cache, ignore_errors=True)
        app = work / "capp"
        write(app / "cres.yaml", "name: capp\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nsources:\n  - src\n"
              "native: true\nnativeLibraries:\n  - name: cone\n    sources: [native/a.c, native/b.c]\n"
              "    include: [native/inc]\n")
        write(app / "src/main.cres", 'extern("cone") class C {\npublic:\n    static i64 ca(i64 x);\n    static i64 cb(i64 x);\n}\n\n'
              "i32 main(string[] args) {\n    print((C::ca(1) + C::cb(1)).toString());\n    return 0;\n}\n")
        write(app / "native/inc/both.h", "#define BOTH 100\n")
        write(app / "native/a.c", '#include "both.h"\nlong long ca(long long x) { return x + BOTH; }\n')
        write(app / "native/b.c", '#include "both.h"\nlong long cb(long long x) { return x + 2 * BOTH; }\n')

        def cbuild(expected, extra=None):
            exe = work / f"capp_out{EXE_SUFFIX}"
            result = subprocess.run([str(crescc), "build", str(app), "-o", str(exe)], cwd=work, input="",
                                    encoding="utf-8", capture_output=True, timeout=600,
                                    env=dict(os.environ, **base_env, **(extra or {})))
            if expected is None:
                return result.returncode, result.stdout + result.stderr
            if result.returncode != 0:
                raise RuntimeError(f"cache: build of capp failed: {result.stdout}{result.stderr}")
            code, out, err = run([str(exe)], cwd=work)
            if code != 0 or out.strip() != expected:
                raise RuntimeError(f"cache: capp printed {out!r} (exit {code}, {err!r}), expected {expected!r}")
            lines = [line for line in result.stderr.splitlines() if "C source" in line]
            return sorted(line.split("C source ")[1].split(" of ")[0] for line in lines if line.endswith("compiled"))

        if cbuild("302") != ["a.c", "b.c"]:
            raise RuntimeError("cache: the first build did not compile both C sources")
        if cbuild("302") != []:
            raise RuntimeError("cache: the second build compiled a C source again")
        write(app / "native/b.c", '#include "both.h"\nlong long cb(long long x) { return x + 3 * BOTH; }\n')
        again = cbuild("402")
        if again != ["b.c"]:
            raise RuntimeError(f"cache: after a change in b.c these C sources were compiled: {again}")
        write(app / "native/inc/both.h", "#define BOTH 10\n")
        again = cbuild("42")
        if again != ["a.c", "b.c"]:
            raise RuntimeError(f"cache: after a change in the header these C sources were compiled: {again}")
        print("cache: C sources: nothing compiled again without a change, one of two after its change, both after a header")
        #    M64: variables that the compiler reads itself belong to the key (T-8.4)
        other = {"CL": "/DPROBE=1"} if WINDOWS else {"CPATH": str(app / "native")}
        for extra, want in ((other, ["a.c", "b.c"]), (other, []), (None, [])):
            again = cbuild("42", extra)
            if again != want:
                raise RuntimeError(f"cache: with {extra} these C sources were compiled: {again}")
        print("cache: C sources: compiled again when the environment of the compiler changes")

        write(app / "cres.yaml", (app / "cres.yaml").read_text(encoding="utf-8")
              + "  - name: ctwo\n    sources: [other/a.c]\n")
        write(app / "other/a.c", "long long ca(long long x) { return x; }\nlong long cc(long long x) { return x; }\n")
        write(app / "src/main.cres", (app / "src/main.cres").read_text(encoding="utf-8").replace(
            "i32 main", 'extern("ctwo") class D {\npublic:\n    static i64 cc(i64 x);\n}\n\ni32 main'))
        code, text = cbuild(None)
        if code == 0 or "shared: true" not in text or '"cone"' not in text or '"ctwo"' not in text:
            raise RuntimeError(f"cache: two C libraries with the same symbol: exit {code}, {text[-1500:]}")
        write(app / "cres.yaml", (app / "cres.yaml").read_text(encoding="utf-8") + "    shared: true\n")
        code, text = cbuild(None)
        if code != 0:
            raise RuntimeError(f"cache: shared: true did not separate the C libraries: {text[-1500:]}")
        code, out, err = run([str(work / f"capp_out{EXE_SUFFIX}")], cwd=work)
        if code != 0 or out.strip() != "42":
            raise RuntimeError(f"cache: capp with a shared C library printed {out!r} (exit {code}, {err!r})")
        print("cache: two C libraries with the same symbol: hint about shared: true, and it separates them")

        # 7. C++ sources (M64, R-15.30, R-15.31): the generated guards are cached as well; a new
        #    declaration compiles only the calls, another cppStandard all C++ sources
        head = ("name: capp\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nsources:\n  - src\n"
                "native: true\nnativeLibraries:\n  - name: cone\n    sources: [native/a.cpp, native/b.c]\n    include: [native/inc]\n")
        write(app / "cres.yaml", head)
        write(app / "native/a.cpp", '#include "both.h"\nextern "C" long long ca(long long x) { return x + BOTH; }\n'
              'extern "C" long long cs() { return __cplusplus / 100; }\n')
        main = ('extern("cone") class C {\npublic:\n    static i64 ca(i64 x);\n    static i64 cb(i64 x);\n}\n\n'
                "i32 main(string[] args) {\n    print((C::ca(1) + C::cb(1)).toString());\n    return 0;\n}\n")
        write(app / "src/main.cres", main)

        def cpp_build(expected):
            exe = work / f"capp_out{EXE_SUFFIX}"
            result = subprocess.run([str(crescc), "build", str(app), "-o", str(exe)], cwd=work, input="", encoding="utf-8",
                                    capture_output=True, timeout=600, env=dict(os.environ, **base_env))
            if result.returncode != 0:
                raise RuntimeError(f"cache: build with C++ failed: {result.stdout}{result.stderr}")
            code, out, err = run([str(exe)], cwd=work)
            if code != 0 or out.strip() != expected:
                raise RuntimeError(f"cache: capp with C++ printed {out!r} (exit {code}, {err!r}), expected {expected!r}")
            return sorted(line.split(" source ")[1].split(" of ")[0] for line in result.stderr.splitlines()
                          if " source " in line and line.endswith("compiled"))

        steps = [("42", ["(guard)", "(guard)", "a.cpp", "b.c"], None), ("42", [], None),
                 ("2017", ["(guard)"],
                  lambda: write(app / "src/main.cres", main.replace("static i64 ca(i64 x);", "static i64 ca(i64 x);\n    static i64 cs();")
                                .replace("(C::ca(1) + C::cb(1))", "C::cs()"))),
                 ("2020", ["(guard)", "(guard)", "a.cpp"], lambda: write(app / "cres.yaml", head + "    cppStandard: 20\n")),
                 ("2020", [], None)]
        for expected, want, change in steps:
            if change is not None:
                change()
            again = cpp_build(expected)
            if again != want:
                raise RuntimeError(f"cache: C++: compiled {again} instead of {want} (output {expected})")
        print("cache: C++ sources: nothing compiled again without a change, the guards are cached as well")


STACK_DEEP = """using cres.sync.Thread;
using cres.sync.ThreadPool;
using cres.sync.Task;

class Rec {
public:
    static i64 depth(i64 n) {
        if (n == 0) {
            return 0;
        }
        return 1 + depth(n - 1);
    }
}

i32 main(string[] args) {
    print("main " + Rec::depth(10_000).toString());
    Thread t = Thread::spawn(own () => { print("thread " + Rec::depth(10_000).toString()); });
    t.join();
    ThreadPool pool = ThreadPool::open(1);
    Task<i64> k = pool.submit(own () => Rec::depth(10_000));
    print("pool " + k.join().toString());
    return 0;
}
"""

STACK_GUARD = """class Guard {
public:
    string name;
    constructor(string name) { this.name = name; }
    destructor() { print("free " + name); }
}
"""


def stack_endless(locals_count, in_thread):
    """A program that recurses without end; locals_count string variables make the frame large."""
    decls = "".join(f"        string s{i} = n.toString();\n" for i in range(locals_count))
    used = "".join(f" + s{i}.length" for i in range(locals_count))
    call = "print(Rec::endless(0).toString());"
    if in_thread:
        call = "Thread t = Thread::spawn(own () => { print(Rec::endless(0).toString()); });\n    t.join();"
    return ("using cres.sync.Thread;\n\n" if in_thread else "") + STACK_GUARD + f"""
class Rec {{
public:
    static i64 endless(i64 n) {{
        Guard? g = null;
        if (n == 3) {{
            g = new Guard("inner");
        }}
{decls}        return endless(n + 1) + 1{used};
    }}
}}

i32 main(string[] args) {{
    Guard g = new Guard("main");
    {call}
    return 0;
}}
"""


STACK_CHAIN = """class Link {
public:
    Link? next;
    constructor(own Link? next) { this.next = next; }
    destructor() { }
}

i32 main(string[] args) {
    Link? h = null;
    for (i64 i = 0; i < 1000000; i++) {
        h = new Link(h);
    }
    h = null;
    print("free");
    return 0;
}
"""

STACK_ENDED = """using cres.sync.Thread;
using cres.sync.Task;

i32 main(string[] args) {
    i64 n = i64::parse(args[0]);
    i64 sum = 0;
    for (i64 i = 0; i < n; i++) {
        Task<i64> t = Thread::spawn(own () => i + 1);
        sum += t.join();
    }
    print(sum.toString());
    return 0;
}
"""


def peak_memory(command):
    """Exit code and output of a program, and the most memory it used at one time in MB."""
    process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT)
    out = process.stdout.read().decode("utf-8", "replace")
    if WINDOWS:
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in ("peak_set", "set", "peak_paged", "paged", "peak_nonpaged",
                                                     "nonpaged", "commit", "peak_commit")]
        code = process.wait()
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        query = ctypes.windll.psapi.GetProcessMemoryInfo
        if not query(wintypes.HANDLE(int(process._handle)), ctypes.byref(counters), counters.cb):
            raise RuntimeError(f"stack: no memory counters for {command}")
        return code, out, counters.peak_commit / 2**20
    _, status, usage = os.wait4(process.pid, 0)
    process.returncode = code = os.waitstatus_to_exitcode(status)
    return code, out, usage.ru_maxrss / (2**20 if sys.platform == "darwin" else 2**10)


def check_stack(crescc):
    """Depth of calls (R-12.10, R-16.21; M31): 10,000 nested calls succeed on the main thread, in
    a spawned thread and in a pool worker; recursion without end gives StackOverflowError and
    exit code 2 with small and with large frames, on the main thread and in a spawned thread,
    and the destructors on the way run. Debug mode counts calls, release mode compares the
    stack address with a limit per thread; both must behave the same.
    Threads that have ended leave nothing behind in cresi: 16,000 of them one after the other need
    no more memory than 500 (the conformance tests cannot see that). cresi releases a chain of a
    million objects without a stack that grows with it (native code needs some for each)."""
    with tempfile.TemporaryDirectory(prefix="cres-stack-") as tmp:
        work = Path(tmp)
        programs = {
            "deep": (STACK_DEEP, 0, "main 10000\nthread 10000\npool 10000\n", ""),
            "endless-small": (stack_endless(0, False), 2, "free inner\nfree main\n", "StackOverflowError"),
            "endless-large": (stack_endless(200, False), 2, "free inner\nfree main\n", "StackOverflowError"),
            "endless-thread": (stack_endless(0, True), 2, "free inner\n", "StackOverflowError"),
        }
        for name, (text, exit_code, stdout, message) in programs.items():
            source = work / f"{name}.cres"
            write(source, text)
            for mode in ("debug", "release"):
                exe = work / f"{name}-{mode}{EXE_SUFFIX}"
                flags = ["--release"] if mode == "release" else []
                code, out, err = run([str(crescc), "build", *flags, "-o", str(exe), str(source)])
                if code != 0:
                    raise RuntimeError(f"stack: building {name} ({mode}) failed: {out}{err}")
                code, out, err = run([str(exe)])
                if code != exit_code or not out.startswith(stdout) or message not in err or (not message and err):
                    raise RuntimeError(f"stack: {name} ({mode}) returned {(code, out[-300:], err[-300:])!r}, "
                                       f"expected exit {exit_code}, stdout starting with {stdout!r} and {message!r} on stderr")
            print(f"stack: {name} behaves as expected in debug and release mode")
        cresi = Path(crescc).with_name(f"cresi{EXE_SUFFIX}")
        source = work / "chain.cres"
        write(source, STACK_CHAIN)
        got = run([str(cresi), "run", str(source)])
        if got != (0, "free\n", ""):
            raise RuntimeError(f"stack: a chain of a million objects in cresi returned {(got[0], got[1][-300:], got[2][-300:])!r}")
        print("stack: cresi releases a chain of a million objects")
        source = work / "ended.cres"
        write(source, STACK_ENDED)
        used = []
        for count in (500, 16_000):
            code, out, memory = peak_memory([str(cresi), "run", str(source), "--", str(count)])
            if code != 0 or out.strip() != str(count * (count + 1) // 2):
                raise RuntimeError(f"stack: {count} threads one after the other returned {(code, out[-300:])!r}")
            used.append(memory)
        if used[1] - used[0] > 20:
            raise RuntimeError(f"stack: 16,000 ended threads need {used[1]:.0f} MB in cresi, 500 need {used[0]:.0f} MB")
        print(f"stack: threads that have ended leave nothing behind in cresi ({used[0]:.0f} and {used[1]:.0f} MB)")


SAN_PROGRAM = """using cres.collections.Map;
using cres.sync.Thread;

class Box {
public:
    i64 id;
    constructor(i64 id) { this.id = id; }
    destructor() { print("free " + id.toString()); }
}

class Cell<T : Copyable> {
public:
    T value;
    constructor(T value) { this.value = value; }
    T get() { return value; }
}

i32 main(string[] args) {
    // M52: lock() auf einem weak aus einem Aufruf gab die Kopie nie frei (Leck des Objekts)
    shared Box held = new Box(100);
    {
        weak Box wk = held;
        Cell<weak Box> wc = new Cell<weak Box>(wk);
        shared Box? back = wc.get().lock();
        print("lock " + (back != null ? back.id.toString() : "gone"));
    }
    Map<(i64, string), Box> m = new Map<(i64, string), Box>();
    for (i64 i = 0; i < 50; i++) {
        m.put((i % 7, "k" + (i % 3).toString()), new Box(i));
    }
    (i64, i64)[] ts = [];
    for (i64 i = 0; i < 1000; i++) {
        ts.push((i, i * i));
    }
    i64 sum = 0;
    for ((i64 a, i64 b) : ts) {
        sum = sum + a + b % 7;
    }
    i64 t = Thread::spawn(own () => {
        i64 s = 0;
        for (i64 i = 0; i < 1000; i++) {
            s = s + i;
        }
        return s;
    }).join();
    print(m.length().toString() + " " + sum.toString() + " " + t.toString());
    return 0;
}
"""

SAN_CYCLE = """class Node {
public:
    string name;
    shared Node? next = null;
    constructor(string name) { this.name = name; }
}

i32 main(string[] args) {
    shared Node a = new Node("a");
    shared Node b = new Node("b");
    a.next = b;
    b.next = a;
    print("cycle " + a.name + b.name);
    return 0;
}
"""

SAN_NATIVE_YAML = """name: app
version: 0.1.0
type: executable
main: src/main.cres
sources:
  - src
native: true
nativeLibraries:
  - name: tsan_probe
    sources: [native/probe.c]
"""

SAN_NATIVE_MAIN = """extern("tsan_probe") class Probe {
public:
    static i64 probe_read(i64 index);
    static i64 probe_shift(i64 by);
}

i32 main(string[] args) {
    i64 which = args.length > 0 ? 1 : 0;
    if (which == 0) {
        print(Probe::probe_read(4).toString());
    } else {
        print(Probe::probe_shift(40).toString());
    }
    return 0;
}
"""

SAN_NATIVE_C = """#include <stdint.h>
#include <stdlib.h>

/* M52: liest hinter einen Block von vier Werten (index 4) */
int64_t probe_read(int64_t index) {
    int64_t* p = (int64_t*)malloc(4 * sizeof(int64_t));
    for (int i = 0; i < 4; i++) p[i] = i;
    volatile int64_t r = p[index];
    free(p);
    return r & 0;
}

/* M52: schiebt eine int um mehr als ihre Breite */
int64_t probe_shift(int64_t by) {
    volatile int x = 1;
    volatile int s = (int)by;
    return (int64_t)((x << s) & 0);
}
"""


def check_sanitize(crescc):
    """CRES_SANITIZE (M52, T-8.7): wrong values are refused; a program with collections, tuples
    and a thread runs without a report under the sanitizers; a read past a block in a C source
    of nativeLibraries is reported with exit code 99 (the sources are built with the switch); a
    cycle of shared objects is reported as a leak (R-12.11) and nothing else is; with gcc or
    clang also UndefinedBehaviorSanitizer and ThreadSanitizer."""
    msvc = WINDOWS and not os.environ.get("CRES_CC")
    with tempfile.TemporaryDirectory(prefix="cres-sanitize-") as tmp:
        work = Path(tmp)
        program = work / "san.cres"
        write(program, SAN_PROGRAM)
        for value, message in (("bogus", "unknown sanitizer \"bogus\""),
                               ("address,thread", "thread cannot be combined with address")):
            code, out, err = run([str(crescc), "build", str(program)], cwd=work, env={"CRES_SANITIZE": value})
            if code != 1 or message not in err:
                raise RuntimeError(f"sanitize: CRES_SANITIZE={value} returned {(code, out, err)!r}, expected {message!r}")
        if msvc:
            code, out, err = run([str(crescc), "build", str(program)], cwd=work, env={"CRES_SANITIZE": "undefined"})
            if code != 1 or "with cl only address is available" not in err:
                raise RuntimeError(f"sanitize: CRES_SANITIZE=undefined with cl returned {(code, out, err)!r}")
        kinds = ["address"] if msvc else ["address,undefined", "thread"]
        for kind in kinds:
            for mode in ("debug", "release"):
                exe = work / f"san-{mode}{EXE_SUFFIX}"
                flags = ["--release"] if mode == "release" else []
                code, out, err = run([str(crescc), "build", *flags, "-o", str(exe), str(program)], cwd=work,
                                     env={"CRES_SANITIZE": kind})
                if code != 0:
                    raise RuntimeError(f"sanitize: building with {kind} ({mode}) failed: {out}{err}")
                code, out, err = run([str(exe)], cwd=work)
                if code != 0 or err or "\n21 501501 499500\n" not in out or "free 49\n" not in out or not out.startswith("lock 100\n") or not out.endswith("free 100\n"):
                    raise RuntimeError(f"sanitize: {kind} ({mode}) returned {(code, out[-500:], err[-3000:])!r}")
            print(f"sanitize: a program with collections and a thread runs under {kind} without a report")
        # Quellen aus nativeLibraries werden mit dem Schalter übersetzt
        project = work / "native"
        write(project / "cres.yaml", SAN_NATIVE_YAML)
        write(project / "src" / "main.cres", SAN_NATIVE_MAIN)
        write(project / "native" / "probe.c", SAN_NATIVE_C)
        for kind, args, report in [("address", [], "heap-buffer-overflow")] + \
                ([] if msvc else [("undefined", ["shift"], "shift exponent")]):
            exe = work / f"native-{kind}{EXE_SUFFIX}"
            code, out, err = run([str(crescc), "build", "--release", "-o", str(exe), str(project)], cwd=work,
                                 env={"CRES_SANITIZE": kind, "CRES_BUILD_CACHE": str(work / "cache")})
            if code != 0:
                raise RuntimeError(f"sanitize: building the C source with {kind} failed: {out}{err}")
            code, out, err = run([str(exe), *args], cwd=work)
            if code != 99 or report not in err:
                raise RuntimeError(f"sanitize: the C source under {kind} returned {(code, out, err[-2000:])!r}, "
                                   f"expected exit 99 and {report!r}")
            print(f"sanitize: {kind} reports {report!r} in a C source of nativeLibraries with exit code 99")
        if not msvc:
            # LeakSanitizer: nur der Zyklus aus shared ist ein Leck (R-12.11)
            cycle = work / "cycle.cres"
            write(cycle, SAN_CYCLE)
            exe = work / f"cycle{EXE_SUFFIX}"
            code, out, err = run([str(crescc), "build", "-o", str(exe), str(cycle)], cwd=work,
                                 env={"CRES_SANITIZE": "address"})
            if code != 0:
                raise RuntimeError(f"sanitize: building the cycle failed: {out}{err}")
            code, out, err = run([str(exe)], cwd=work)
            if code != 99 or "LeakSanitizer" not in err or out != "cycle ab\n":
                raise RuntimeError(f"sanitize: the cycle returned {(code, out, err[-2000:])!r}, expected a leak")
            code, out, err = run([str(exe)], cwd=work, env={"ASAN_OPTIONS": "detect_leaks=0"})
            if code != 0 or err:
                raise RuntimeError(f"sanitize: the cycle without leak detection returned {(code, out, err[-2000:])!r}")
            print("sanitize: LeakSanitizer reports a cycle of shared objects and nothing else")


LSP_FUZZ_SNIPPETS = ["i32 neu = 1;", "print(neu.toString());", "string s = \"a\" + ;", "if (true) { }", "x.", "Map<string, i64> m = new Map<",
                     "return", "}", "{", "// Kommentar", "neu(", "var y = [1, 2", "$\"{neu", "for (i64 i = 0; i < 3; i++) {"]


class LspFinding(Exception):
    pass


class LspFuzzWorker:
    """A pair of language servers (incremental and with CRES_LSP_FULL=1) that takes edit
    sequences on one file after the other."""

    def __init__(self, crescc, root):
        self.crescc = crescc
        self.root = root
        self.pair = None

    def servers(self):
        if self.pair is None:
            pair = []
            for env in (None, {"CRES_LSP_FULL": "1"}):
                c = LspClient(self.crescc, env=env)
                c.request("initialize", {"processId": None, "rootUri": file_uri(self.root), "capabilities": {}})
                c.notify("initialized", {})
                pair.append(c)
            self.pair = pair
        return self.pair

    def drop(self):
        """After a finding the servers may be dead or out of step: start new ones."""
        if self.pair is not None:
            for c in self.pair:
                try:
                    c.process.kill()
                except OSError:
                    pass
        self.pair = None

    def close(self):
        if self.pair is None:
            return
        for c in self.pair:
            try:
                c.request("shutdown", None)
                c.notify("exit", None)
                c.process.stdin.close()
                c.process.wait(timeout=10 * TIME_SCALE)
            except Exception:
                c.process.kill()
        self.pair = None


def lsp_fuzz_edit(rng, text, original, mutate):
    """One step of a sequence: (name, [texts to send one after the other])."""
    draw = rng.random()
    lines = text.split("\n")
    if draw < 0.08:
        return "reset", [original]
    if draw < 0.45:
        op, new = mutate(rng, text)
        if new is not None:
            return "mutant " + op, [new]
    if draw < 0.65:
        # Tippen: ein Schnipsel Zeichen für Zeichen an einer Zeile
        snippet = rng.choice(LSP_FUZZ_SNIPPETS)
        at = rng.randrange(len(lines))
        indent = lines[at][:len(lines[at]) - len(lines[at].lstrip())]
        texts = []
        for k in range(1, len(snippet) + 1):
            texts.append("\n".join(lines[:at] + [indent + snippet[:k]] + lines[at:]))
        return "typing", texts
    starts = [n for n, line in enumerate(lines) if line.startswith("    ") and not line.startswith("     ")
              and line.rstrip().endswith("{")]
    if draw < 0.8 and starts:
        # eine ganze Methode löschen: von ihrem Kopf bis zur schließenden Klammer in derselben Spalte
        a = rng.choice(starts)
        b = next((n for n in range(a + 1, len(lines)) if lines[n].rstrip() == "    }"), None)
        if b is not None:
            return "delete method", ["\n".join(lines[:a] + lines[b + 1:])]
    ends = [n + 1 for n, line in enumerate(lines) if line.rstrip() == "    }"]
    if draw < 0.92 and ends:
        at = rng.choice(ends)
        k = rng.randrange(1000)
        method = [f"    static i32 neu{k}(i32 a) {{", "        i32 b = a + 1;", "        return b;", "    }"]
        return "insert method", ["\n".join(lines[:at] + method + lines[at:])]
    at = rng.randrange(len(lines))
    return "delete line", ["\n".join(lines[:at] + lines[at + 1:])]


class LspSeq:
    """State of one sequence for the oracles (M60): both servers, the edited file, the texts of
    the program (one file or all .cres files of a project) and the version of the edited file."""

    def __init__(self, fast, full, path, texts, project, oracle_cli, runnable):
        self.fast, self.full = fast, full
        self.path = path
        self.texts = texts
        self.project = project
        self.oracle_cli = oracle_cli
        self.runnable = runnable
        self.version = 1

    def set_text(self, text):
        self.version += 1
        uri = file_uri(self.path)
        for c in (self.fast, self.full):
            c.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": self.version},
                                                "contentChanges": [{"text": text}]})
        self.texts[self.path] = text


def lsp_fuzz_sequence(worker, path, original, seed, steps, crescc, scratch, mutate, deep, project=None,
                      texts=None, runnable=False, stats=None):
    """Runs one sequence; returns the number of steps or raises LspFinding. deep: compare with
    `crescc diagnose` whenever the text parses and check the answers against the oracles of
    lsp_oracles.py that need the command line (a program of its own or a project). project: the
    root of a project (texts: all its .cres files), else None (a single file)."""
    import random
    import lsp_oracles
    rng = random.Random(seed)
    path.write_text(original, encoding="utf-8", newline="")
    fast, full = worker.servers()
    uri = file_uri(path)
    history = [original]
    texts = dict(texts or {})
    texts[path] = original
    seq = LspSeq(fast, full, path, texts, project, deep, runnable)
    oracles = lsp_oracles.Oracles(sys.modules[__name__], crescc, scratch, seq)
    try:
        first = None
        for c in (fast, full):
            opened = diag_set(lsp_open(c, path, original)[1])
            first = opened if first is None else first
        text = original
        # requests on the original text first: most edited texts no longer parse, and the oracles
        # that need the command line take only texts without syntax errors
        for _ in range(2):
            try:
                oracles.request(rng, text)
            except LspFinding as exc:
                raise LspFinding(f"before the first step: {exc}") from None
        for step in range(steps):
            name, step_texts = lsp_fuzz_edit(rng, text, original, mutate)
            if step == steps - 1:
                name, step_texts = "reset", [original]
            for t in step_texts[:-1]:
                seq.set_text(t)
            text = step_texts[-1]
            history.append(text)
            seq.set_text(text)
            got = [diag_set(c.current_diagnostics(uri)) for c in (fast, full)]
            if got[0] != got[1]:
                raise LspFinding(f"step {step} ({name}): incremental check differs from a full check:\n"
                                 f"  incremental: {got[0][:6]!r}\n  full:        {got[1][:6]!r}")
            if deep or step % 5 == 4:
                copy = scratch / path.name
                copy.write_text(text, encoding="utf-8", newline="")
                code, out, err = run([str(crescc), "ast", "debug,windows", str(copy)])
                if code != 0:
                    raise LspFinding(f"step {step} ({name}): crescc ast ended with exit code {code}: {(out + err)[-600:]}")
                if deep and not ERROR_LINE.search(out + err):
                    # the project of the edited file (a library or a package of a registry has a
                    # cres.yaml of its own)
                    prog = oracles.unit_copy(seq.texts) if project is not None else copy
                    code, out, err = run([str(crescc), "diagnose", str(STD), str(prog)])
                    rel = path.relative_to(oracles.own_project()).as_posix() if project is not None else path.name
                    # diagnose counts a column in code points, the server in UTF-16 units: a
                    # character outside the BMP before the place counts twice there
                    rows = text.split("\n")
                    def units(line, col):
                        return len(rows[line][:col].encode("utf-16-le")) // 2 if line < len(rows) else col
                    reports = [m for m in map(DIAGNOSTIC.match, (out + err).splitlines()) if m]
                    expected = sorted({(int(m[3]) - 1, units(int(m[3]) - 1, int(m[4])), m[5], m[6]) for m in reports
                                       if m[2].replace("\\", "/").endswith(rel)
                                       and (project is not None or Path(m[2]).name == path.name)})
                    # diagnose ends after a syntax error in any file of the project, the server goes on with the
                    # other files. M54: both report two reports of one error with the further rules united
                    if sorted(set(got[0])) != expected and all(m[5] != "Syntax" for m in reports):
                        raise LspFinding(f"step {step} ({name}): diagnostics differ from crescc diagnose:\n"
                                         f"  lsp:      {got[0][:6]!r}\n  diagnose: {expected[:6]!r}")
            if step % 3 == 2 and step != steps - 1:
                try:
                    oracles.request(rng, text)
                except LspFinding as exc:
                    raise LspFinding(f"step {step} ({name}): {exc}") from None
        if got[0] != first:
            raise LspFinding("diagnostics after returning to the original text differ from those of the first check:\n"
                             f"  first: {first[:6]!r}\n  now:   {got[0][:6]!r}")
        for c in (fast, full):
            c.notify("textDocument/didClose", {"textDocument": {"uri": uri}})
        if stats is not None:
            for k, v in oracles.counts.items():
                stats[k] = stats.get(k, 0) + v
        return steps
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as exc:
        found = LspFinding(f"after {len(history) - 1} steps: {exc}")
        found.history = history
        raise found from None
    except LspFinding as exc:
        exc.history = history
        raise


def lsp_fuzz_projects():
    """Projects for sequences over several files: every conformance test with cres.yaml."""
    return sorted(p.parent for p in ROOT.glob("conformance/ch*/*/*/cres.yaml"))


def check_lsp_fuzz(crescc, sequences=200, steps=20, seed=53, jobs=4, max_time=0.0, keep=None, only=None,
                   projects=0.25):
    """Random edit sequences against the language server (M53, M60): after every step the server
    answers, the incremental check gives the diagnostics of a full check (CRES_LSP_FULL=1) and,
    where the text has no syntax error, those of `crescc diagnose`; every third step a random
    request (lsp_oracles.REQUESTS, all requests the server answers) at a random place, checked
    against the oracles of lsp_oracles.py: incremental as full, rename and formatting keep the
    meaning (diagnose, cresi, syntax tree, crescc fmt), navigation consistent, hierarchies and
    workspace symbols as crescc defs, token ranges as slices. Of the sequences, the share
    `projects` edits a file of a project with several files (conformance tests with cres.yaml,
    and projects of cres-compiler/fuzz_packages.py if it exists); of the rest, four of five
    edit a program of its own (bench/, conformance tests in one file), one a file of
    cres-compiler. A pair of servers takes many single-file sequences one after the other; a
    project gets a pair of its own. --only N runs sequence N alone with a fresh pair."""
    import random, threading, time
    sys.path.insert(0, str(COMPILER))
    sys.path.insert(0, str(ROOT / "cres-grammar" / "tools"))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import fuzz_mut
    try:
        import fuzz_packages
    except ImportError:
        fuzz_packages = None
    keep = Path(keep) if keep else COMPILER / "build" / "fuzz" / "lsp"
    started = time.monotonic()
    deadline = started + max_time if max_time > 0 else None
    small = sorted((ROOT / "bench").glob("*.cres")) + [
        p for kind in ("accepted", "rejected", "runtime") for p in sorted(ROOT.glob(f"conformance/ch*/{kind}/*.cres"))
        if p.stat().st_size < 20000]
    project_dirs = lsp_fuzz_projects()
    with tempfile.TemporaryDirectory(prefix="cres-lspfuzz-") as tmp:
        tmp = Path(tmp)
        work = tmp / "cres-compiler"
        shutil.copytree(COMPILER, work, ignore=shutil.ignore_patterns("build", "bootstrap", "__pycache__"))
        big = [p for tree in ("src", "front/src", "interp/src") for p in sorted((work / tree).rglob("*.cres"))
               if p.stat().st_size < 60000]
        lock = threading.Lock()
        findings = []
        counts = {"sequences": 0, "steps": 0, "skipped": 0, "projects": 0}
        queue = list(only) if only else list(range(sequences))
        stats = {}

        def worker_run(k):
            scratch = tmp / f"scratch{k}"
            scratch.mkdir()
            single = tmp / f"single{k}"
            single.mkdir()
            small_worker = LspFuzzWorker(crescc, single)
            big_worker = LspFuzzWorker(crescc, work)
            try:
                while True:
                    # the next sequence from a common queue: sequences on files of cres-compiler
                    # take much longer than the others
                    with lock:
                        if not queue:
                            break
                        n = queue.pop(0)
                    if deadline is not None and time.monotonic() > deadline:
                        with lock:
                            counts["skipped"] += 1
                        continue
                    rng = random.Random(seed * 1000003 + n)
                    project = None
                    texts = None
                    runnable = False
                    own_worker = None
                    if rng.random() < projects:
                        # a project: a copy with a pair of servers of its own
                        proj = tmp / f"proj{k}"
                        if proj.exists():
                            shutil.rmtree(proj, ignore_errors=True)
                        if fuzz_packages is not None and rng.random() < 0.5:
                            files, _ = fuzz_packages.generate(rng.randrange(1 << 30))
                            if not isinstance(files, dict):
                                files = {"src/main.cres": files, "cres.yaml": "name: app\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nsources:\n  - src\n"}
                            for rel, t in files.items():
                                (proj / rel).parent.mkdir(parents=True, exist_ok=True)
                                (proj / rel).write_text(t, encoding="utf-8", newline="")
                            label = f"fuzz_packages project {n}"
                            runnable = True
                        else:
                            src_dir = rng.choice(project_dirs)
                            shutil.copytree(src_dir, proj)
                            label = str(src_dir.relative_to(ROOT))
                            runnable = src_dir.parent.name == "runtime" and "ch15" not in label and "registry" not in label
                        cres = sorted(proj.rglob("*.cres"))
                        if not cres:
                            continue
                        path = rng.choice(cres)
                        # as an editor sends it: without a byte order mark (T-2.4)
                        texts = {p: p.read_bytes().decode("utf-8-sig").replace("\r\n", "\n") for p in cres}
                        original = texts[path]
                        project = proj
                        own_worker = LspFuzzWorker(crescc, proj)
                        worker = own_worker
                        deep = True
                    else:
                        deep = n % 5 != 4
                        if deep:
                            src = rng.choice(small)
                            path = single / src.name
                            original = src.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
                            worker = small_worker
                            label = str(src.relative_to(ROOT))
                            runnable = src.parent.name == "runtime"
                        else:
                            path = rng.choice(big)
                            original = path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
                            worker = big_worker
                            project = work
                            label = str(path.relative_to(tmp))
                    try:
                        done = lsp_fuzz_sequence(worker, path, original, seed * 1000003 + n, steps, crescc,
                                                 scratch, fuzz_mut.mutate, deep, project=project,
                                                 texts=texts, runnable=runnable, stats=stats)
                        with lock:
                            counts["sequences"] += 1
                            counts["steps"] += done
                            if own_worker is not None:
                                counts["projects"] += 1
                    except LspFinding as exc:
                        worker.drop()
                        d = keep / f"seq{n}"
                        if d.exists():
                            shutil.rmtree(d, ignore_errors=True)
                        d.mkdir(parents=True, exist_ok=True)
                        history = getattr(exc, "history", [original])
                        for i, t in enumerate(history[-3:]):
                            (d / f"text{len(history) - len(history[-3:]) + i}_{path.name}").write_text(t, encoding="utf-8", newline="")
                        if project is not None and project is not work:
                            shutil.copytree(project, d / "project", dirs_exist_ok=True)
                        (d / "finding.txt").write_text(f"sequence {n} (seed {seed}) on {label}, file {path.name}\n{exc}\n",
                                                       encoding="utf-8")
                        with lock:
                            counts["sequences"] += 1
                            if own_worker is not None:
                                counts["projects"] += 1
                            findings.append(f"sequence {n} on {label} ({path.name}): {exc}")
                    finally:
                        if own_worker is not None:
                            own_worker.close()
            finally:
                small_worker.close()
                big_worker.close()

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            list(pool.map(worker_run, range(jobs)))
    rest = f", {counts['skipped']} not started (--max-time)" if counts["skipped"] else ""
    requests = sum(v for k, v in stats.items() if k.startswith("request "))
    checked = ", ".join(f"{k} {v}" for k, v in sorted(stats.items()) if not k.startswith("request "))
    summary = (f"crescc lsp-fuzz: {counts['sequences']} sequences of {steps} steps (seed {seed}), "
               f"{counts['projects']} of them in projects{rest} in {time.monotonic() - started:.0f} s; "
               f"{requests} requests ({len([k for k in stats if k.startswith('request ')])} kinds); oracles: {checked}")
    if findings:
        raise RuntimeError(summary + f": {len(findings)} findings, kept in {keep}\n  " + "\n  ".join(f[:1500] for f in findings[:20]))
    print(summary + ": server alive, incremental as full, as diagnose where the text parses, answers as the oracles")


def expect_any(command, exit_code, message):
    """Exit code and a message on stdout or stderr."""
    code, out, err = run([str(c) for c in command])
    if code != exit_code or message not in out + err:
        raise RuntimeError(f"{command} returned {(code, out, err)!r}, expected exit {exit_code} and {message!r}")


if __name__ == "__main__":
    checks = {
        "cli": check_cli, "native": check_native, "registry": check_registry,
        "registry-net": check_registry_net, "fmt": check_fmt, "lsp": check_lsp,
        "debug": check_debug, "dap": check_dap, "jobs": check_jobs, "cache": check_cache,
        "stack": check_stack, "sanitize": check_sanitize, "lsp-fuzz": check_lsp_fuzz,
        "dap-fuzz": None,
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=checks)
    parser.add_argument("--compiler", type=Path, default=COMPILER / "build" / f"crescc{EXE_SUFFIX}",
                        help="path to crescc")
    parser.add_argument("--sequences", type=int, default=200, help="lsp-fuzz: number of edit sequences")
    parser.add_argument("--steps", type=int, default=20, help="lsp-fuzz: steps per sequence")
    parser.add_argument("--seed", type=int, default=53, help="lsp-fuzz: seed of the sequences")
    parser.add_argument("-j", "--jobs", type=int, default=4, help="lsp-fuzz: pairs of servers side by side")
    parser.add_argument("--max-time", type=float, default=0.0, help="lsp-fuzz: start no sequence after so many seconds")
    parser.add_argument("--keep", type=Path, default=None, help="lsp-fuzz: directory for the findings")
    parser.add_argument("--only", type=int, action="append", help="lsp-fuzz: run only this sequence (repeatable)")
    parser.add_argument("--projects", type=float, default=0.25,
                        help="lsp-fuzz: share of the sequences in projects with several files (M60)")
    parser.add_argument("--part", type=int, choices=sorted(CACHE_TESTS), default=None,
                        help="cache: only this part of the check (the CI runs the parts side by side)")
    parser.add_argument("--test-limit", type=float, default=2400.0,
                        help="cache: seconds for the conformance tests of one chapter")
    options = parser.parse_args()
    # In the CI stdout is a file: without this every line of a step carries the time of its end
    sys.stdout.reconfigure(line_buffering=True)
    if options.check == "cache":
        check_cache(options.compiler.resolve(), options.part, options.test_limit)
    elif options.check == "lsp-fuzz":
        check_lsp_fuzz(options.compiler.resolve(), options.sequences, options.steps, options.seed, options.jobs,
                       options.max_time, options.keep, options.only, options.projects)
    elif options.check == "dap-fuzz":
        # M60: Fuzzer für den Debug-Adapter in eigenem Modul neben check.py
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import dap_fuzz
        dap_fuzz.main(options.compiler.resolve(), options.sequences, options.seed, options.jobs,
                      options.max_time, options.keep, options.only)
    else:
        checks[options.check](options.compiler.resolve())
