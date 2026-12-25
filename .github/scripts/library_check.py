"""C libraries that Cres builds from sources (R-15.19, R-15.20): what no conformance test can show,
because it takes several builds or several programs at once. Part of `check.py native`.

  changes    a change in a header below the directory of a source, in the source or in the list of
             sources reaches every implementation; cresi alone, which cannot build, refuses a
             library that is out of date (R-15.20, T-4.7)
  beside     with shared: true the library lies beside the program in both modes: a later build into
             another directory does not change the program, not even while it runs, and the program
             does not need the build cache (R-15.17, R-15.20)
  together   several first starts of a project at once build the library and use it
  names      a C source that defines main is reported with a hint (R-15.20), a keyword of C as the name
             of a symbol at its declaration (R-15.3)
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

WINDOWS = sys.platform == "win32"
EXE_SUFFIX = ".exe" if WINDOWS else ""

YAML = """name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
native: true
nativeLibraries:
  - name: demo
    sources: [{sources}]
"""

MAIN = """using cres.io.Console;

extern("demo") class C {
public:
    static i64 demo_level();
}

i32 main(string[] args) {
    print(C::demo_level().toString());
    if (args.length > 0) {
        string? line = Console::readLine();
        print("end");
    }
    return 0;
}
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def level(value):
    return f"#include <stdint.h>\nint64_t demo_level(void) {{ return {value}; }}\n"


def run(command, env):
    r = subprocess.run([str(c) for c in command], input="", capture_output=True, encoding="utf-8",
                       errors="replace", timeout=600, env=env)
    return r.returncode, r.stdout.strip(), r.stderr


def expect(command, env, output, what):
    result = run(command, env)
    if result[0] != 0 or result[1] != output:
        raise RuntimeError(f"libraries: {what}: expected {output!r}, got {result!r}")


def check_changes(crescc, rust, env, work):
    app = work / "changes"
    write(app / "cres.yaml", YAML.format(sources="native/one.c"))
    write(app / "src/main.cres", MAIN)
    write(app / "native/one.c", '#include <stdint.h>\n#include "cfg/level.h"\nint64_t demo_level(void) { return LEVEL; }\n')
    write(app / "native/two.c", level(4))
    cresi = Path(crescc).with_name(f"cresi{EXE_SUFFIX}")
    starts = [[crescc, "run", "--interp", app], [crescc, "run", app]] + ([[rust, "run", app]] if rust else [])
    states = [
        ("the first header", lambda: write(app / "native/cfg/level.h", "#define LEVEL 1\n"), "1"),
        ("a change in a header below the source", lambda: write(app / "native/cfg/level.h", "#define LEVEL 2\n"), "2"),
        ("a change in the source", lambda: write(app / "native/one.c", level(3)), "3"),
        ("another source in cres.yaml", lambda: write(app / "cres.yaml", YAML.format(sources="native/two.c")), "4"),
    ]
    for what, change, output in states:
        change()
        code, out, err = run([cresi, "run", app], env)
        if code != 2 or out or "is not built from its current sources" not in err:
            raise RuntimeError(f"libraries: cresi after {what} returned {(code, out, err)!r}")
        for start in starts:
            expect(start, env, output, f"{start[0]} {start[1]} after {what}")
        expect([cresi, "run", app], env, output, f"cresi after {what} and a build")


def check_beside(crescc, env, work):
    app = work / "beside"
    write(app / "cres.yaml", YAML.format(sources="native/one.c") + "    shared: true\n")
    write(app / "src/main.cres", MAIN)
    library = "demo.dll" if WINDOWS else "libdemo.dylib" if sys.platform == "darwin" else "libdemo.so"
    for mode in ([], ["--release"]):
        name = mode[0][2:] if mode else "debug"
        programs = [work / f"{name}{k}" / f"app{EXE_SUFFIX}" for k in (1, 2)]
        for k, program in enumerate(programs):
            program.parent.mkdir()
            write(app / "native/one.c", level(k + 1))
            expect([crescc, "build", *mode, "-o", program, app], env, "", f"build {k + 1} in {name} mode")
            if not (program.parent / library).is_file():
                raise RuntimeError(f"libraries: {library} is not beside the program in {name} mode")
            if k == 0:
                # keeps running, with the first library loaded, while the second one is built
                running = subprocess.Popen([str(program), "wait"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                           encoding="utf-8", env=env)
                first = running.stdout.readline().strip()
        out, _ = running.communicate("\n", timeout=60)
        if first != "1" or out.strip() != "end" or running.returncode != 0:
            raise RuntimeError(f"libraries: the running program in {name} mode printed {(first, out)!r}")
        # the program needs neither the build cache nor the project
        moved = work / f"{name}-moved"
        shutil.copytree(programs[0].parent, moved)
        shutil.rmtree(env["CRES_BUILD_CACHE"], ignore_errors=True)
        for program, output in ((programs[0], "1"), (programs[1], "2"), (moved / programs[0].name, "1")):
            expect([program], env, output, f"{program.parent.name} without the build cache")


def check_together(crescc, rust, env, work):
    for label, start in [("crescc", [crescc, "run", "--interp"])] + ([("cresc", [rust, "run"])] if rust else []):
        for k in range(3):
            app = work / f"together-{label}-{k}"
            write(app / "cres.yaml", YAML.format(sources="native/one.c"))
            write(app / "src/main.cres", MAIN)
            write(app / "native/one.c", level(7))
            started = [subprocess.Popen([str(c) for c in [*start, app]], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, encoding="utf-8", errors="replace", env=env)
                       for _ in range(6)]
            results = [(*p.communicate(timeout=600), p.returncode) for p in started]
            wrong = [r for r in results if r[0].strip() != "7" or r[2] != 0]
            if wrong:
                raise RuntimeError(f"libraries: {len(wrong)} of 6 starts of {label} at once failed: {wrong[0]!r}")


def check_names(crescc, env, work):
    app = work / "names"
    write(app / "cres.yaml", YAML.format(sources="native/one.c"))
    write(app / "src/main.cres", MAIN)
    write(app / "native/one.c", level(1) + "int main(void) { return 5; }\n")
    code, out, err = run([crescc, "build", "-o", work / f"program{EXE_SUFFIX}", app], env)
    if code == 0 or not re.search(r"defines main or a name that begins with rt_, rn_ or cres_", out + err):
        raise RuntimeError(f"libraries: a C source with main returned {(code, out, err)!r}")
    # the declaration is reported, not what the linker says about the symbol
    write(app / "native/one.c", level(1))
    write(app / "src/main.cres", MAIN.replace("demo_level", "register"))
    for start in (["run", "--interp"], ["run"]):
        code, out, err = run([crescc, *start, app], env)
        if code != 1 or "The C symbol register is a keyword of C" not in out + err or "LNK" in out + err:
            raise RuntimeError(f"libraries: a keyword as symbol with {start} returned {(code, out, err)!r}")


def check_libraries(crescc, rust):
    """crescc: path to crescc, with cresi beside it; rust: path to cresc or None."""
    with tempfile.TemporaryDirectory(prefix="cres-libraries-") as directory:
        work = Path(directory).resolve()
        temp = work / "temp"
        temp.mkdir()
        # cresc builds in the directory for temporary files, crescc in the build cache
        env = dict(os.environ, CRES_BUILD_CACHE=str(work / "cache"), TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp))
        check_changes(crescc, rust, env, work)
        check_beside(crescc, env, work)
        check_together(crescc, rust, env, work)
        check_names(crescc, env, work)
    print("C libraries from sources: changes, the library beside the program, starts at once and reserved names passed.")
