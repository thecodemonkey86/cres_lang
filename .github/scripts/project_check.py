"""Command lines, project files, builds, registries and the build cache: what no conformance test can
show, because it happens before or outside of the program. `check.py` calls these functions.

  check_command_line  cli           options, --help and --version, the standard library as an argument,
                                    warnings of `run`, exit codes, unreadable files, malformed tests
  check_builds        native        output files, a missing main, exit codes and warnings of native
                                    programs, names and directories beyond ASCII, a C compiler
                                    with a long error output, `crescc test` while programs that
                                    ran are held open
  check_publish       registry      which change needs which version, both modes, names, `withdraw`,
                                    `publish` at the same time, an aborted `publish`
  check_network       registry-net  file names, redirects, addresses, the cache of the registry
  check_switches      cache         switches of the code generator, C libraries in the cache
"""

import contextlib
import hashlib
import http.server
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STD = ROOT / "cresc" / "std"
WINDOWS = sys.platform == "win32"
EXE = ".exe" if WINDOWS else ""

HELLO = 'i32 main(string[] args) {\n    print("hello");\n    return 0;\n}\n'
ECHO = "i32 main(string[] args) {\n    for (string a : args) {\n        print(a);\n    }\n    return 0;\n}\n"
ACME = 'registry: reg\ndependencies:\n  - name: acme.a\n    version: "1.0"\n'
WARNS = 'i32 main(string[] args) {\n    print("a");\n    return 0;\n    print("b");\n}\n'


def need(ok, what, got=""):
    if not ok:
        raise RuntimeError(f"{what}: {got!r}" if got != "" else what)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))


def call(command, *, cwd=None, env=None, timeout=300):
    r = subprocess.run([str(c) for c in command], cwd=cwd, input=b"", capture_output=True, timeout=timeout,
                       env=dict(os.environ, **{k: str(v) for k, v in (env or {}).items()}))
    return (r.returncode, r.stdout.decode("utf-8", "replace").replace("\r\n", "\n"),
            r.stderr.decode("utf-8", "replace").replace("\r\n", "\n"))


def expect(command, code, *texts, out=None, err=None, **options):
    """Exit code, texts anywhere in the output, and optionally the whole output of a stream."""
    got = call(command, **options)
    shown = f"{' '.join(str(c) for c in command)} returned {got!r}"
    need(got[0] == code, f"{shown}, expected exit code {code}")
    for text in texts:
        need(text in got[1] + got[2], f"{shown}, expected {text!r}")
    need(out is None or got[1] == out, f"{shown}, expected the output {out!r}")
    need(err is None or got[2] == err, f"{shown}, expected the error output {err!r}")
    return got


def project(name, extra="", *, kind="executable", version="0.1.0"):
    main = "main: src/main.cres\n" if kind == "executable" else ""
    return f"name: {name}\nversion: {version}\ntype: {kind}\n{main}sources:\n  - src\n{extra}"


def exit_code(value):
    """The exit code of a program whose main returns value (R-12.9)."""
    if WINDOWS:
        return value % 2 ** 32
    return value % 256 or (1 if value else 0)


# --- the command line ---------------------------------------------------------------------------


def check_command_line(crescc, cresc):
    crescc = str(crescc)
    cresi = str(Path(crescc).parent / f"cresi{EXE}")
    programs = [("crescc", crescc), ("cresi", cresi)] + ([("cresc", str(cresc))] if cresc else [])
    with tempfile.TemporaryDirectory(prefix="cres-cli-") as tmp:
        work = Path(tmp)
        write(work / "echo.cres", ECHO)
        write(work / "warns.cres", WARNS)
        check_options(programs, work)
        check_library_argument(programs, work)
        check_run(programs, work)
        check_unreadable(programs, work)
        check_project_warnings(programs, work)
        check_paths(programs, work)
        check_lone_cr(programs, work)
        check_ends({name: lambda source, args=(), run=[program, "run"] + (["--interp"] if name == "crescc" else []): [*run, source, "--", *args]
                    for name, program in programs}, work / "ends")
        check_test_headers(programs, work)
        check_check_only(cresi, work / "only")


def check_check_only(cresi, work):
    """`cresi run --check-only` says whether a program can be built in a mode and does not start it (T-4.7)."""
    write(work / "prints.cres", f'i32 main(string[] args) {{\n    print({LIKE_A_BUILD_ERROR});\n    return 1;\n}}\n')
    write(work / "warns.cres", WARNS)
    write(work / "wrong.cres", WRONG)
    write(work / "nomain.cres", "class A { }\n")
    write(work / "app/cres.yaml", project("app", "native: true"))
    write(work / "app/src/main.cres", 'extern("missinglib") class C {\npublic:\n    static i32 f();\n}\n\n' + BODY)
    for release in ([], ["--release"]):
        run = [cresi, "run", "--check-only", *release]
        expect([*run, work / "prints.cres"], 0, out="", err="")
        expect([*run, work / "warns.cres"], 0, "[R-8.27] Unreachable code", out="")
        expect([*run, work / "wrong.cres"], 1, "[R-4.22]")
        expect([*run, work / "nomain.cres"], 2, out="", err="Missing main\n")
        # only release mode links when building (R-15.12)
        expect([*run, work / "app"], 1 if release else 0, "[R-15.12]" if release else "")
    print("cresi run --check-only: five programs in both modes, none of them started.")


def check_options(programs, work):
    for name, program in programs:
        code, out, err = call([program, "--version"])
        need(code == 0 and re.fullmatch(name + r" \d+\.\d+\.\d+\n", out) and err == "", f"{name} --version", (code, out, err))
        expect([program, "nonsense"], 2, "unknown command nonsense", "Usage:\n  " + name, out="")
        commands = {"crescc": ["build", "run", "test", "fmt", "lsp", "dap", "lock", "publish", "withdraw", "registry", "cache",
                               "tokens", "pre", "ast", "project", "defs", "diagnose", "c"],
                    "cresi": ["run", "dap"],
                    "cresc": ["check", "run", "test", "lock", "tokens", "pre", "ast", "project", "defs", "diagnose"]}[name]
        for command in commands:
            expect([program, command, "--help"], 0, "Usage:", err="")
        run = [program, "run"] + (["--interp"] if name == "crescc" else [])
        echo = work / "echo.cres"
        # a misspelled option is not an argument of the program, a plain word is
        for option in ("--relase", "-x", "-5", "--release=1"):
            expect([*run, echo, option], 2, f"unexpected argument {option} after the program; arguments that begin with - follow --",
                   out="")
        expect([*run, "--relase", echo], 2, "unexpected argument --relase", out="")
        expect([*run], 2, "missing argument PATH", out="")
        expect([*run, echo, "one", "--release", "--", "--relase", "--help", "--"], 0, out="one\n--relase\n--help\n--\n", err="")
        expect([*run, echo, "-", "--", "-5"], 0, out="-\n-5\n", err="")
    print("Command lines: --help, --version, unknown commands and misspelled options passed.")


def check_library_argument(programs, work):
    for name, program in programs:
        empty = work / "empty"
        empty.mkdir(exist_ok=True)
        text = "is not the standard library; it has no directory cres/core"
        if name == "cresi":
            commands = [["dap", "--std", empty]]
        else:
            commands = [[c, empty, work / "echo.cres"] for c in ("project", "defs", "diagnose")]
        if name == "crescc":
            commands += [["c", empty, work / "echo.cres", work / "echo.c"], ["lsp", "--std", empty]]
        for command in commands:
            expect([program, *command], 2, f"{name} {command[0]}: ", text, out="")
        need(not (work / "echo.c").exists(), f"{name} wrote C code without a standard library")
    print("Command lines: a directory that is not the standard library is an error.")


def check_run(programs, work):
    for name, program in programs:
        run = [program, "run"] + (["--interp"] if name == "crescc" else [])
        # R-8.1: warnings do not get into the output of the program
        for _ in range(2):
            expect([*run, work / "warns.cres"], 0, "[R-8.27] Unreachable code", out="a\n")
        # R-12.9: the exit code is the i32, at least where the system passes it on
        for value in (7, 300, 256, -1, -256, -2 ** 31):
            source = work / "exit.cres"
            write(source, "i32 main(string[] args) {\n    return " + ("i32::MIN" if value == -2 ** 31 else str(value)) + ";\n}\n")
            expect([*run, source], exit_code(value), out="", err="")
        write(work / "nomain.cres", "class A { }\n")
        expect([*run, work / "nomain.cres"], 2, "Missing main", out="")
    print("Command lines: warnings on standard error, exit codes and a missing main passed.")


def link(place, target):
    """A link to a directory; on Windows a junction, which needs no special right."""
    if WINDOWS:
        import _winapi
        _winapi.CreateJunction(str(target), str(place))
    else:
        place.symlink_to(target, target_is_directory=True)


def unlink(place):
    if WINDOWS:
        os.rmdir(place)  # removes the junction only, not what it names
    else:
        place.unlink()


def check_unreadable(programs, work):
    """Files that no conformance test can hold, because they are not text."""
    cases = {
        "no-project": ({"src/main.cres": HELLO}, "[R-11.13] The project directory does not contain cres.yaml"),
        "latin-project": ({"cres.yaml": project("demo").encode() + b"# \xe4\n", "src/main.cres": HELLO},
                          "[R-11.13] cres.yaml cannot be read; it must be a text file in UTF-8"),
        "latin-source": ({"cres.yaml": project("demo"), "src/main.cres": HELLO.encode() + b"// \xe4\n"},
                         "[R-11.1] Could not read file: the file is not text in UTF-8"),
        "latin-lock": ({"cres.yaml": project("demo", ACME), "reg/acme.a/1.0.0/cres.yaml": project("acme.a", kind="library", version="1.0.0"),
                        "reg/acme.a/1.0.0/src/acme/a/A.cres": "package acme.a;\nexport class A { }\n",
                        "src/main.cres": HELLO, "cres.lock": b"# \xe4\n"},
                       "[R-11.20] cres.lock cannot be read; it must be a text file in UTF-8"),
    }
    for folder, (files, message) in cases.items():
        for path, text in files.items():
            write(work / folder / path, text)
        seen = {}
        for name, program in programs:
            if name != "cresi":
                seen[name] = expect([program, "diagnose", STD, work / folder], 0, message)
            run = [program, "run"] + (["--interp"] if name == "crescc" else [])
            expect([*run, work / folder], 1, message.split("] ")[1])
        need(len(set(seen.values())) == 1, f"{folder}: different messages", seen)
        # the same through a link: the path in the message is relative to the project either way
        link(work / "link", work / folder)
        for name, program in programs:
            if name != "cresi":
                expect([program, "diagnose", STD, work / "link"], 0, message, out=seen[name][1])
        unlink(work / "link")
    # no directory entry at all
    for name, program in programs:
        if name != "cresi":
            expect([program, "diagnose", STD, work / "missing.cres"], 0, "[R-11.1] Could not read file: the file does not exist")
    # R-11.13: a byte order mark is not part of cres.yaml and cres.lock
    mark, marked = b"\xef\xbb\xbf", work / "marked"
    write(marked / "cres.yaml", mark + project("demo", ACME).encode())
    write(marked / "src/main.cres", HELLO)
    write(marked / "reg/acme.a/1.0.0/cres.yaml", mark + project("acme.a", kind="library", version="1.0.0").encode())
    write(marked / "reg/acme.a/1.0.0/src/acme/a/A.cres", "package acme.a;\nexport class A { }\n")
    lock = marked / "cres.lock"
    for name, program in programs:
        if name != "cresi":
            lock.unlink(missing_ok=True)
            expect([program, "lock", marked], 0)
            write(lock, mark + lock.read_bytes())
        expect([program, "run"] + (["--interp"] if name == "crescc" else []) + [marked], 0, out="hello\n", err="")
    print("Project files: files that are missing or not UTF-8 are reported alike.")


def check_project_warnings(programs, work):
    """A warning about cres.yaml keeps neither a program from running nor `lock` from writing cres.lock."""
    app = work / "allowed"
    write(app / "cres.yaml", project("app", ACME + "  - name: plain\n    path: plain\n    allowNative: true\n"))
    write(app / "src/main.cres", HELLO)
    for folder, name in (("reg/acme.a/1.0.0", "acme.a"), ("plain", "plain")):
        write(app / folder / "cres.yaml", project(name, kind="library", version="1.0.0"))
        write(app / folder / "src" / name.replace(".", "/") / "A.cres", f"package {name};\nexport class A {{ }}\n")
    warning = "[R-15.14] allowNative is set, but 'plain' brings no C code"
    for name, program in programs:
        if name != "cresi":
            (app / "cres.lock").unlink(missing_ok=True)
            expect([program, "lock", app], 0, warning)
            need((app / "cres.lock").exists(), f"{name} lock wrote no cres.lock because of a warning")
        expect([program, "run"] + (["--interp"] if name == "crescc" else []) + [app], 0, "cres.yaml:11:0", warning, out="hello\n")
    print("Project files: a warning does not keep `lock` and `run` from their work.")


def check_paths(programs, work):
    """Paths in cres.yaml may be absolute; two paths to one directory are one project, on Windows also
    if they differ in upper and lower case (R-11.13)."""
    base = work / "paths"
    write(base / "lib/cres.yaml", project("lib", kind="library", version="1.0.0"))
    write(base / "lib/src/lib/A.cres", "package lib;\nexport class A {\npublic:\n    static i64 one() {\n        return 1;\n    }\n}\n")
    write(base / "two/src/two/B.cres", "package two;\nusing lib.A;\nexport class B {\npublic:\n    static i64 two() {\n"
          "        return A::one() + 1;\n    }\n}\n")
    write(base / "app/src/Main.cres" if WINDOWS else base / "app/src/main.cres",
          "using lib.A;\nusing two.B;\n\ni32 main(string[] args) {\n    print((A::one() + B::two()).toString());\n    return 0;\n}\n")
    root = base.as_posix()
    ways = [("../lib", "../lib"), ("../lib", f"{root}/lib"), (f"{root}/two/../lib/.", "../../paths/lib/")]
    if WINDOWS:
        ways += [("../lib", "../LIB"), (f"{root}/Lib", f"{root[0].swapcase()}{root[1:]}/lib")]
    for one, other in ways:
        write(base / "two/cres.yaml", project("two", f"dependencies:\n  - name: lib\n    path: {other}\n", kind="library"))
        write(base / "app/cres.yaml", f"name: app\nversion: 0.1.0\ntype: executable\nmain: {root}/app/src/main.cres\nsources: [{root}/app/src]\n"
              f"dependencies:\n  - name: lib\n    path: {one}\n  - name: two\n    path: {root}/two\n")
        for name, program in programs:
            expect([program, "run"] + (["--interp"] if name == "crescc" else []) + [base / "app"], 0, out="3\n", err="")
    print("Project files: absolute paths, and two paths to one directory.")


def check_lone_cr(programs, work):
    """A single CR ends the comment behind a directive, and what follows belongs to the directive again
    (chapter 2, R-11.23). Neither Git nor every editor would keep such a CR in a conformance test."""
    main = 'i32 main(string[] args) {\n    print("x");\n    return 0;\n}\n'
    sources = {
        "end": ("#if debug\n#endif // text\r rubbish\n" + main, 2, "unexpected 'rubbish' after #endif"),
        "else": ("#if debug\n#else // text\r rubbish\n#endif\n" + main, 2, "unexpected 'rubbish' after #else"),
        "if": ("#if debug // text\r rubbish\n#endif\n" + main, 1, "unexpected 'rubbish'"),
        "elif": ("#if debug\n#elif release // text\r (\n#endif\n" + main, 2, "unexpected '('"),
        # blanks, a second comment and the rest of a condition may follow
        "blank": ("#if debug // a\r\t// b\n#else // c\r\n#endif // d\r\r// e\n" + main, 0, ""),
        "condition": ("#if debug // a\r && release // b\nmissing();\n#endif\n" + main, 0, ""),
    }
    for stem, (text, line, message) in sources.items():
        for ends in ("\n", "\r\n"):
            source = work / f"cr_{stem}.cres"
            write(source, text.replace("\n", ends))
            wanted = f"error cr_{stem}.cres:{line}:0 [Syntax] Directive: {message}\n" if line else ""
            for name, program in programs:
                if name != "cresi":
                    expect([program, "diagnose", STD, source], 0, out=wanted, err="")
    print(f"Directives: a comment that a single CR ends, {len(sources)} sources.")


SCHEDULE = """using cres.sync.Thread;

i32 main(string[] args) {
    Thread t = Thread::spawn(own () => { print("A"); });
    if (args.length > 0) {
        t.join();
        print("B");
        return 0;
    }
    print("B");
    t.join();
    return 0;
}
"""
MEMORY = """using cres.fmt.Fmt;

i32 main(string[] args) {
    try {
        print(Fmt::padLeft("a", 4611686018427387904));
    } finally {
        print("finally");
    }
    return 0;
}
"""
DEADLOCK = """using cres.sync.Channel;
using cres.sync.Receiver;
using cres.sync.Sender;

i32 main(string[] args) {
    (Sender<bool> tx, Receiver<bool> rx) = Channel<bool>::open(1);
    discard rx.receive();
    return 0;
}
"""
INDEX = "i32 main(string[] args) {\n    i64[] v = [7];\n    print(v[v.length].toString());\n    return 0;\n}\n"
# the reader waits for a line while the other thread fails and then takes args[0] milliseconds to clean up
BLOCKED = """using cres.io.Console;
using cres.sync.Channel;
using cres.sync.Receiver;
using cres.sync.Sender;
using cres.sync.Thread;

class Note {
public:
    string text;

    constructor(string text) { this.text = text; }

    destructor() { print("~" + text); }
}

i32 main(string[] args) {
    i64 pause = i64::parse(args[0]);
    (Sender<bool> tx, Receiver<bool> rx) = Channel<bool>::open(1);
    Thread reader = Thread::spawn(own () => {
        Note n = new Note("reader");
        try {
            discard tx.send(true);
            string? line = Console::readLine();
            print("not reached");
        } finally {
            print("reader: finally");
        }
    });
    Thread failing = Thread::spawn(own () => {
        Note n = new Note("failing");
        discard rx.receive();
        Thread::sleep(300);
        try {
            fail("stop");
        } finally {
            Console::write("failing: finally\\n");  // visible at once (R-13.21)
            Thread::sleep(pause);
        }
    });
    failing.join();
    reader.join();
    return 0;
}
"""


def run_open(command, line, env=None):
    """Runs a program whose standard input stays open until it has ended. With `line`, that line is sent as soon as the
    program prints `failing: finally`."""
    p = subprocess.Popen([str(c) for c in command], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         env=dict(os.environ, **{k: str(v) for k, v in (env or {}).items()}))
    limit = threading.Timer(60, p.kill)
    limit.start()
    try:
        out = []
        for printed in p.stdout:
            out.append(printed.decode("utf-8").rstrip("\r\n"))
            if line and out[-1] == "failing: finally":
                p.stdin.write(line.encode("utf-8"))
                p.stdin.flush()
        return p.wait(), out, p.stderr.read().decode("utf-8", "replace").replace("\r\n", "\n")
    finally:
        limit.cancel()
        p.stdin.close()


def check_ends(runners, work, env=None):
    """How programs with several threads and programs with an error end: more than one order may be right, an error output
    may have to lack something, and an input may have to stay open. `runners` give the command for a source and arguments."""
    for name, text in (("schedule", SCHEDULE), ("memory", MEMORY), ("deadlock", DEADLOCK), ("index", INDEX), ("blocked", BLOCKED)):
        write(work / f"{name}.cres", text)
    for name, command in runners.items():
        # R-12.3, R-12.6: both orders are allowed; join leaves only one
        for _ in range(3):
            code, out, err = call(command(work / "schedule.cres"), env=env)
            need(code == 0 and out in ("A\nB\n", "B\nA\n") and err == "", f"{name}: two outputs without an order", (code, out, err))
        expect(command(work / "schedule.cres", ["join"]), 0, out="A\nB\n", err="", env=env)
        # R-9.16, R-12.10, R-16.19: the errors without a stack trace, and one of the others
        expect(command(work / "memory.cres"), 2, out="", err="OutOfMemoryError: Not enough memory\n", env=env)
        expect(command(work / "deadlock.cres"), 2, out="", err="ThreadError: Deadlock: every thread is waiting for another one\n", env=env)
        _, _, err = expect(command(work / "index.cres"), 2, "IndexError: ", out="", env=env)
        need(err.endswith("\n    at main\n"), f"{name}: an index error without a stack trace", err)
        # R-16.6: a thread that stays blocked is not unwound; one whose call returns in time is
        for pause, line, wanted in ((0, None, ["failing: finally", "~failing"]),
                                    (3000, "x\n", ["failing: finally", "reader: finally", "~reader", "~failing"])):
            code, out, err = run_open(command(work / "blocked.cres", [pause]), line, env)
            need(code == 2 and out == wanted and err.startswith("FailError: stop\n"),
                 f"{name}: a thread that {'gets its input in time' if line else 'waits for input for ever'}", (code, out, err))
    print("Ends of programs: orders of threads, errors without a stack trace, a thread that waits for input.")


HEAD = "// Konformitätstest Kapitel 8 – {}.\n// Regel: R-8.1\n"
BODY = "i32 main(string[] args) {\n    print(\"x\");\n    return 0;\n}\n"
WRONG = "i32 main(string[] args) {\n    i32 a = \"x\"; // FEHLER\n    return a;\n}\n"
ONE = "// Erwartet: genau ein Fehler, in der mit FEHLER markierten Zeile (Text).\n"


# R-14.3: a line with a warning (R-8.27) and the headers that announce it
UNREACHABLE = 'class Early { static i32 f() { return 1; print("x"); } } // WARNUNG\n'
ONE_WARNING = "// Erwartet: genau eine Warnung, in der mit WARNUNG markierten Zeile (Text).\n"
SEVERAL_WARNINGS = "// Erwartet: je eine Warnung an den markierten Zeilen\n"
ANNOUNCED = "genau eine Warnung, in der mit WARNUNG markierten Zeile (Text)."
PER_MODE = "// Erwartet (debug): {}\n// Erwartet (release): {}\n"
ONLY_RUNS = "stands only in the header of a runtime test"


# a limit ends a program that waits for a connection that never comes, and one that computes for ever (V-14.4); each name
# has the message expected, None for a test that passes. The first has no limit of its own: for it DEFAULT applies instead of
# 600 s (R-14.5). That is not less, because its output is part of the message, and on a busy computer a program can need more
# than a few seconds to start.
DEFAULT = {"CRES_TEST_LIMIT": "15"}
LIMIT = "// Konformitätstest Kapitel 8 – Laufzeit.\n// Regel: R-8.1\n// Erwartet: Ausgabe \"%s\"; Exit-Code 0\n"
LIMITS = {
    "runtime/l74_waits_for_ever.cres": (LIMIT % "waiting" + "using cres.net.TcpListener;\n\n"
        "i32 main(string[] args) {\n    TcpListener l = TcpListener::bind(\"127.0.0.1\", 0);\n    print(\"waiting\");\n"
        "    discard l.accept();\n    return 0;\n}\n", 'still running after 15 s, stopped; stdout so far "waiting\\n"'),
    "runtime/l75_computes_for_ever.cres": (LIMIT % "0" + "// Höchstdauer: 2 s\ni32 main(string[] args) {\n    i64 n = 0;\n"
        "    while (args.length == 0) {\n        n = (n + 1) % 7;\n    }\n    print(n.toString());\n    return 0;\n}\n",
        "still running after 2 s, stopped"),
    "runtime/l76_ends_in_time.cres": (LIMIT % "first\\nlast" + "// Eingabe: \"first\\n\"\n// Höchstdauer: 60 s\n"
        "using cres.io.Console;\nusing cres.sync.Thread;\nusing cres.time.Duration;\n\ni32 main(string[] args) {\n"
        "    print(Console::readLine() ?? \"none\");\n    Thread::sleep(Duration::ofMillis(200));\n    print(\"last\");\n"
        "    return 0;\n}\n", None),
}

# tests of one mode: the program is another one in release mode, or does not build there
BUILD_ERROR = '// Erwartet (debug): Ausgabe "x"; Exit-Code 0\n// Erwartet (release): Fehler beim Bauen\n'
ONLY_DEBUG = 'i32 main(string[] args) {\n#if debug\n    print("x");\n    return 0;\n#else\n    i32 a = "x";\n    return a;\n#endif\n}\n'
LIKE_A_BUILD_ERROR = '"error src/main.cres:1:7 [R-15.12] Cannot load C library"'
MODES = {
    # the program builds in release mode although the test expects an error there
    "runtime/l70_builds_in_release.cres": (HEAD.format("Laufzeit") + BUILD_ERROR + BODY, "release: expected a build error"),
    "runtime/l71_error_in_release.cres": (HEAD.format("Laufzeit") + BUILD_ERROR + ONLY_DEBUG, None),
    # a program that starts was built, even if it prints what a build error looks like
    "runtime/l72_prints_a_build_error.cres": (HEAD.format("Laufzeit") + BUILD_ERROR + ONLY_DEBUG.replace(
        '    i32 a = "x";\n    return a;\n', f"    print({LIKE_A_BUILD_ERROR});\n    return 1;\n"), "release: expected a build error"),
    "runtime/l73_prints_a_build_error_in_both_modes.cres": (
        HEAD.format("Laufzeit") + "// Erwartet: Fehler beim Bauen\n" + BODY.replace('"x"', LIKE_A_BUILD_ERROR).replace("return 0", "return 1"),
        "debug: expected a build error"),
}


def check_test_headers(programs, work):
    """Both test runners refuse malformed tests with the same words (R-14.2 to R-14.5)."""
    good = HEAD.format("Laufzeit") + '// Erwartet: Ausgabe "x"; Exit-Code 0\n'
    reject = HEAD.format("muss abgelehnt werden").replace("R-8.1", "R-4.1")
    mismatch = reject.replace("R-4.1", "R-4.22")  # the rule that WRONG violates
    accept = HEAD.format("muss übersetzt werden")
    alone = "'Fehler beim Bauen' must stand alone in 'Erwartet'"
    seconds = "'Höchstdauer' must be a whole number of seconds from 1 to 2147483647, such as 10 s"
    cases = {
        "runtime/l01_no_expectation.cres": (HEAD.format("Laufzeit") + BODY, "The header has no line 'Erwartet: …'"),
        "runtime/l02_misspelled_key.cres": (HEAD.format("Laufzeit") + '// Erwartat: Ausgabe "x"\n' + BODY,
                                            "The header has no line 'Erwartet: …'"),
        "runtime/l03_exit_code_in_words.cres": (good.replace("Exit-Code 0", "Exit-Code null") + BODY,
                                                "'Erwartet' contains something unknown: Exit-Code null"),
        "runtime/l04_misspelled_part.cres": (good.replace("Exit-Code 0", "Exitcode 0") + BODY,
                                             "'Erwartet' contains something unknown: Exitcode 0"),
        "runtime/l05_header_ends_early.cres": (HEAD.format("Laufzeit") + '\n// Erwartet: Ausgabe "x"\n' + BODY,
                                               "The header has no line 'Erwartet: …'"),
        "runtime/l06_limit_in_words.cres": (good + "// Höchstdauer: zehn s\n" + BODY, "'Höchstdauer' must be a whole number"),
        "runtime/l07_limit_zero.cres": (good + "// Höchstdauer: 0 s\n" + BODY, "'Höchstdauer' must be a whole number"),
        "runtime/l08_limit_fraction.cres": (good + "// Höchstdauer: 0.001 s\n" + BODY, "'Höchstdauer' must be a whole number"),
        "runtime/l09_input_escape.cres": (good + '// Eingabe: "\\u{41}"\n' + BODY, "'Eingabe' must be a text in double quotes"),
        "runtime/l10_one_mode.cres": (good.replace("Erwartet:", "Erwartet (debug):") + BODY,
                                      "The header has an expectation for one mode only"),
        "runtime/l11_key_twice.cres": (good + "// Regel: R-8.2\n" + BODY, "The header has 'Regel' twice"),
        "runtime/l12_error_mark.cres": (good + BODY.replace("return 0;", "return 0; // FEHLER"),
                                        "A test that must compile contains FEHLER at"),
        "runtime/L13_extension.CRES": (good + BODY, "The name must be in lower case"),
        "rejected/n01_two_marks.cres": (reject + ONE + WRONG.replace("return a;", "return a; // FEHLER"),
                                        "A rejected test has exactly one line with FEHLER, not 2"),
        "rejected/n02_no_rule.cres": (reject.replace("// Regel: R-4.1", "// Regeln: R-4.1") + ONE + WRONG,
                                      "The header has no line 'Regel: …'"),
        "rejected/n03_proposal_first.cres": (reject.replace("R-4.1", "V-4.1, R-4.1") + ONE + WRONG,
                                             "'Regel' of a rejected test begins with the rule of the expected error, such as R-4.7"),
        "rejected/n04_no_expectation.cres": (reject + "// Erwartet: ein Fehler\n" + WRONG,
                                             "'Erwartet' of a rejected test begins with 'genau ein Fehler' or 'je ein Fehler'"),
        "accepted/a01_error_mark.cres": (accept + BODY.replace("return 0;", "return 0; // FEHLER"),
                                         "A test that must compile contains FEHLER at"),
        # R-14.3: the header announces the marked warnings, and only those
        "accepted/a03_warning_without_mark.cres": (accept + ONE_WARNING + BODY,
                                                   "A test with 'genau eine Warnung' has exactly one line with WARNUNG, not 0"),
        "accepted/a04_one_warning_two_marks.cres": (accept + ONE_WARNING + UNREACHABLE + UNREACHABLE.replace("Early", "Late") + BODY,
                                                    "A test with 'genau eine Warnung' has exactly one line with WARNUNG, not 2"),
        "accepted/a05_warnings_without_mark.cres": (accept + SEVERAL_WARNINGS + BODY,
                                                    "A test with 'je eine Warnung' has at least one line with WARNUNG"),
        "accepted/a06_mark_without_expectation.cres": (accept + UNREACHABLE + BODY, "'Erwartet' of an accepted test with WARNUNG begins with"),
        "accepted/a07_mark_beside_other_words.cres": (accept + "// Erwartet: keine Fehler\n" + UNREACHABLE + BODY,
                                                      "'Erwartet' of an accepted test with WARNUNG begins with"),
        "accepted/a08_warning_in_other_words.cres": (accept + "// Erwartet: eine Warnung\n" + UNREACHABLE + BODY,
                                                     "'Erwartet' of an accepted test that names a warning begins with"),
        # R-14.3: modes, arguments, input and limit describe a run
        "accepted/a14_warning_per_mode.cres": (accept + PER_MODE.format(ANNOUNCED, ANNOUNCED) + BODY, f"'Erwartet (debug)' {ONLY_RUNS}"),
        "accepted/a15_marked_warning_per_mode.cres": (accept + PER_MODE.format(ANNOUNCED, ANNOUNCED) + UNREACHABLE + BODY,
                                                      f"'Erwartet (debug)' {ONLY_RUNS}"),
        "accepted/a16_warning_in_release_only.cres": (accept + PER_MODE.format("keine Fehler", ANNOUNCED) + BODY,
                                                      f"'Erwartet (debug)' {ONLY_RUNS}"),
        "accepted/a17_limit.cres": (accept + "// Höchstdauer: 1 s\n" + BODY, f"'Höchstdauer' {ONLY_RUNS}"),
        "accepted/a18_arguments.cres": (accept + "// Argumente: eins\n" + BODY, f"'Argumente' {ONLY_RUNS}"),
        "rejected/n09_expectation_per_mode.cres": (mismatch + ONE + ONE.replace("Erwartet:", "Erwartet (release):") + WRONG,
                                                   f"'Erwartet (release)' {ONLY_RUNS}"),
        "rejected/n10_input.cres": (mismatch + ONE + '// Eingabe: "x"\n' + WRONG, f"'Eingabe' {ONLY_RUNS}"),
        # R-14.5: a build error stands alone, wherever it stands
        "runtime/l14_build_error_first.cres": (good.replace('Ausgabe "x"', "Fehler beim Bauen") + BODY, alone),
        "runtime/l15_build_error_last.cres": (good.replace("Exit-Code 0", "Fehler beim Bauen") + BODY, alone),
        "runtime/l16_build_error_twice.cres": (good.replace('Ausgabe "x"; Exit-Code 0', "Fehler beim Bauen; Fehler beim Bauen")
                                               + BODY, alone),
        # R-14.5: the longest limit is the largest i32
        "runtime/l17_limit_above_the_largest.cres": (good + "// Höchstdauer: 2147483648 s\n" + BODY, seconds),
        "runtime/l18_limit_beyond_64_bits.cres": (good + "// Höchstdauer: 99999999999999999999 s\n" + BODY, seconds),
        "runtime/l19_limit_negative.cres": (good + "// Höchstdauer: -1 s\n" + BODY, seconds),
        "runtime/l20_limit_without_unit.cres": (good + "// Höchstdauer: 10\n" + BODY, seconds),
        # R-14.2: the letter of the kind, at least two digits, '_' and a name
        **{f"{kind}/{stem}.cres": (head + body, f"The name of a test in {kind} begins with '{letter}', at least two digits and '_'")
           for kind, letter, head, body, stems in (
               ("runtime", "l", good, BODY, ("unnumbered", "n80_letter_of_rejected", "l8_one_digit", "l81", "l82-dash", "x_l83_later")),
               ("rejected", "n", reject + ONE, WRONG, ("l84_letter_of_runtime",)),
               ("accepted", "a", accept, BODY, ("n85_letter_of_rejected",)))
           for stem in stems},
    }
    # well-formed headers whose program does something else
    others = {
        "rejected/n05_syntax_error.cres": (reject + ONE + WRONG.replace('i32 a = "x";', "i32 a = ;"), "Expected R-4.1, got:"),
        "rejected/n06_no_syntax_error.cres": (reject + ONE.replace("Text", "Syntaxfehler: Text") + WRONG,
                                              "Expected a syntax error, got:"),
        # R-14.7: the verdict holds in both modes
        "rejected/n07_error_in_debug_only.cres": (mismatch + ONE + WRONG.replace("    i32 a = \"x\"; // FEHLER\n",
                                                  "#if debug\n    i32 a = \"x\"; // FEHLER\n#else\n    i32 a = 1;\n#endif\n"),
                                                  "release: No error reported"),
        "accepted/a02_error_in_release_only.cres": (accept + ONLY_DEBUG, "release: "),
        "runtime/l21_error_in_release_only.cres": (good + ONLY_DEBUG, "release: "),
        "accepted/a09_two_warnings_in_one_line.cres": (accept + ONE_WARNING + UNREACHABLE.replace(" // WARNUNG\n", " ") +
                                                       UNREACHABLE.replace("Early", "Late") + BODY, "Expected one warning (otherwise"),
        "accepted/a10_warning_in_another_line.cres": (accept + ONE_WARNING + UNREACHABLE.replace(" // WARNUNG", "") +
                                                      BODY.replace("return 0;", "return 0; // WARNUNG"), "Unexpected warning:"),
        **{name: case for name, case in [*MODES.items(), *LIMITS.items()] if case[1]},
    }
    # tests that pass
    passing = {
        **{name: text for name, (text, message) in [*MODES.items(), *LIMITS.items()] if not message},
        "rejected/n08_error_in_both_modes.cres": mismatch + ONE + WRONG.replace("    return a;\n",
                                                 "#if debug\n    return a;\n#else\n    return 1;\n#endif\n"),
        "runtime/l22_longest_limit.cres": good + "// Höchstdauer: 2147483647 s\n" + BODY,
        "runtime/l23_limit_with_leading_zeros.cres": good + "// Höchstdauer: 0000000600 s\n" + BODY,
        "runtime/l100_three_digits.cres": good + BODY,
        "accepted/a11_one_warning.cres": accept + ONE_WARNING + UNREACHABLE + BODY,
        "accepted/a12_two_warnings.cres": accept + SEVERAL_WARNINGS + UNREACHABLE + UNREACHABLE.replace("Early", "Late") + BODY,
        "accepted/a13_no_warning.cres": accept + "// Erwartet: keine Fehler\n" + BODY,
        "runtime/l24_warning_in_a_runtime_test.cres": good + UNREACHABLE + BODY,
        # the names of R-14.2 hold for the chapters of the suite, not for the tests of another project
        "../free/runtime/t01_name_of_another_project.cres": good + BODY,
    }
    tree = work / "tests"
    for name, text in {**{name: case[0] for name, case in {**cases, **others}.items()}, **passing}.items():
        write(tree / "conformance/ch08_statements" / name, text)
    write(tree / "conformance/ch08_statements/l90_beside.cres", good + BODY)
    write(tree / "conformance/ch08_statements/runtime/l91_quoted_semicolon.cres",
          good.replace('"x"', '"a;b\\"c\\\\"') .replace("Exit-Code 0", 'Fehlerausgabe enthält "x; y"; Exit-Code 3')
          + "// Argumente: eins\tzwei\n// Höchstdauer: 60 s\n" + "using cres.io.Console;\n\ni32 main(string[] args) {\n"
          "    print(\"a;b\\\"c\\\\\");\n    Console::error(\"x; y\");\n    return cast<i32>(args.length) + 1;\n}\n")
    write(tree / "conformance/ch08_statements/runtime/l92_no_rule.cres", good.replace("// Regel: R-8.1\n", "") + BODY)
    for name, program in programs:
        if name == "cresi":
            continue
        code, out, err = call([program, "test"] + (["--interp"] if name == "crescc" else []) + [tree], env=DEFAULT)
        need(code == 1, f"{name} test over malformed tests", (code, out, err))
        lines = (out + err).splitlines()
        for test, (_, message) in {**cases, **others}.items():
            stem = Path(test).name.rsplit(".", 1)[0]
            at = [i for i, line in enumerate(lines) if stem in line]
            need(at, f"{name} test does not name {test}", out + err)
            text = "\n".join(lines[at[0]:at[0] + 3])
            wanted = message if test in others else "Malformed test: " + message
            need(wanted in text, f"{name} test, {test}: expected {wanted!r}", text)
        need(any("l90_beside" in line for line in lines) and "A test lies directly in accepted, rejected or runtime" in out + err,
             f"{name} test overlooks a test in the wrong directory", out + err)
        need("l91_quoted_semicolon" not in out + err, f"{name} test, parts of the expectation", out + err)
        need("l92_no_rule" not in out + err, f"{name} test, a runtime test without a rule", out + err)
        for test in passing:
            need(Path(test).stem not in out + err, f"{name} test, {test} should pass", out + err)
    print(f"Test runners: {len(cases) + 1} malformed tests and {len(others)} wrong expectations are reported.")


# --- building -----------------------------------------------------------------------------------


def check_builds(crescc):
    crescc = str(crescc)
    with tempfile.TemporaryDirectory(prefix="cres-build-") as tmp:
        work = Path(tmp)
        env = {"CRES_BUILD_CACHE": work / "cache"}
        check_output_files(crescc, work, env)
        check_native_results(crescc, work, env)
        check_native_ends(crescc, work, env)
        check_native_tests(crescc, work, env)
        check_held_programs(crescc, work, env)
        check_names(crescc, work, env)
        check_noisy_compiler(crescc, work, env)


def check_output_files(crescc, work, env):
    def build(*args, code=0, text="", cwd=work):
        return expect([crescc, "build", *args], code, text, env=env, cwd=cwd)

    # the name without -o (T-8.8)
    for source, program in (("hello.cres", "hello"), ("dotted.x.cres", "dotted.x"), ("UPPER.CRES", "UPPER")):
        write(work / source, HELLO)
        build(source)
        need((work / f"{program}{EXE}").is_file(), f"build {source} did not make {program}{EXE}", os.listdir(work))
        expect([work / f"{program}{EXE}"], 0, out="hello\n")
    # a name without an extension gives the same file with and without the cache
    write(work / "other.cres", HELLO.replace("hello", "other"))
    for _ in range(2):
        build("-o", "named", "other.cres")
        need((work / f"named{EXE}").is_file() and (not WINDOWS or not (work / "named").exists()),
             "build -o named made another file", os.listdir(work))
        expect([work / f"named{EXE}"], 0, out="other\n")
        (work / f"named{EXE}").unlink()
    # nothing but a program is replaced
    text = "exists and is not a program; it is not overwritten"
    build("-o", "hello.cres", "hello.cres", code=1, text=text)
    write(work / "notes.exe", "notes\n")
    build("-o", "notes.exe", "hello.cres", code=1, text=text)
    (work / "folder.d").mkdir()
    build("-o", "folder.d", "hello.cres", code=1, text="is a directory; name a file with -o")
    build("-o", "missing/deep/hello.exe", "hello.cres", code=1, text="does not exist")
    need((work / "hello.cres").read_text(encoding="utf-8") == HELLO and (work / "notes.exe").read_bytes() == b"notes\n"
         and not (work / "missing").exists(), "build changed a file that is not a program")
    write(work / "empty.exe", "")
    build("-o", "empty.exe", "hello.cres")
    build("-o", "empty.exe", "other.cres")
    expect([work / "empty.exe"], 0, out="other\n")
    # crescc c replaces only the C code it has written
    c = [crescc, "c", STD, work / "hello.cres"]
    expect([*c, work / "hello.cres"], 1, "exists and is not C code generated by crescc")
    expect([*c, work], 1, "exists and is not C code generated by crescc")
    for _ in range(2):
        expect([*c, work / "hello.c"], 0, out="", err="")
    need((work / "hello.cres").read_text(encoding="utf-8") == HELLO, "crescc c overwrote its source")
    print("Builds: the names of programs, and only programs and generated C code are replaced.")


def check_native_ends(crescc, work, env):
    def built(source, args=()):
        program = source.with_suffix(EXE or ".run")
        if not program.exists():
            expect([crescc, "build", "-o", program, source], 0, out="", err="", env=env)
        return [program, *args]

    check_ends({"native": built}, work / "ends")


def check_native_tests(crescc, work, env):
    """`crescc test` without --interp: a build error counts in the mode that expects it, and a limit ends a program."""
    tree = work / "modes"
    tests = {**MODES, **LIMITS}
    for name, (text, _) in tests.items():
        write(tree / "conformance/ch08_statements" / name, text)
    code, out, err = call([crescc, "test", tree], env={**env, **DEFAULT})
    for name, (_, message) in tests.items():
        need((message in out + err) if message else Path(name).stem not in out + err, f"crescc test, {name}", (code, out, err))
    need(code == 1, "crescc test over an expected build error that does not come", (code, out, err))
    print("Test runner: expected build errors of native programs, and programs without an end.")


@contextlib.contextmanager
def held_programs(folder):
    """Windows: opens every new program below folder and keeps it open to the end, as a virus scanner does for
    a moment. Others may read and run such a program, but not replace or delete it. Yields the paths held."""
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                   wintypes.DWORD, wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    read, share_read, existing = 0x80000000, 1, 3
    held, end = {}, threading.Event()

    def watch():
        while not end.is_set():
            # os.walk passes over directories that vanish meanwhile
            for path in [os.path.join(base, name) for base, _, names in os.walk(folder) for name in names if name.endswith(EXE)]:
                if path not in held:
                    # fails as long as the linker writes the program
                    handle = kernel.CreateFileW(path, read, share_read, None, existing, 0, None)
                    if handle != wintypes.HANDLE(-1).value:
                        held[path] = handle
            time.sleep(0.002)

    thread = threading.Thread(target=watch)
    thread.start()
    try:
        yield held
    finally:
        end.set()
        thread.join()
        for handle in held.values():
            kernel.CloseHandle(handle)


def check_held_programs(crescc, work, env):
    """`crescc test` never writes a program again that has just run: Windows may still hold the file (LNK1104).
    And it leaves no programs behind."""
    tree, tests = work / "held", 3
    for k in range(tests):
        write(tree / f"conformance/ch08_statements/runtime/l{80 + k}_held.cres",
              HEAD.format("Laufzeit") + f'// Erwartet: Ausgabe "{k}"; Exit-Code 0\n' + BODY.replace('"x"', f'"{k}"'))
    # the second round takes the programs from the cache
    for held_round in (True, True, False):
        scratch = Path(tempfile.mkdtemp(prefix="held-", dir=work))
        run = dict(env, TEMP=scratch, TMP=scratch, TMPDIR=scratch, CRES_BUILD_CACHE=work / "held-cache")
        with held_programs(scratch) if held_round and WINDOWS else contextlib.nullcontext({}) as held:
            result = call([crescc, "test", "-j", "1", tree], env=run)
        need(result[0] == 0, "crescc test while the programs that ran are held open" if held else "crescc test", result)
        if held_round and WINDOWS:
            # with two of them, at least one was held while the next program was built
            need(len(held) >= 2, "programs held open", sorted(held))
        else:
            left = sorted(map(str, scratch.glob("crescc-test*/**/*")))
            need(not left, "crescc test leaves files behind", left)
    print("Test runner: " + ("programs that Windows still holds do not disturb the next build, and " if WINDOWS else "")
          + "no programs are left behind.")


def check_native_results(crescc, work, env):
    write(work / "nomain.cres", "class A { }\n")
    write(work / "nothing.cres", "")
    write(work / "library/cres.yaml", project("lib", kind="library"))
    write(work / "library/src/lib/A.cres", "package lib;\nexport class A { }\n")
    for path in ("nomain.cres", "nothing.cres", "library"):
        for command in (["run", path], ["build", "-o", f"nomain{EXE}", path]):
            expect([crescc, *command], 2, out="", err="Missing main\n", env=env, cwd=work)
    write(work / "warns.cres", WARNS)
    for _ in range(2):
        expect([crescc, "run", "warns.cres"], 0, "[R-8.27] Unreachable code", out="a\n", env=env, cwd=work)
        expect([crescc, "build", "-o", f"warns{EXE}", "warns.cres"], 0, "[R-8.27] Unreachable code", out="", env=env, cwd=work)
    write(work / "exit.cres", "i32 main(string[] args) {\n    return i32::parse(args[0]);\n}\n")
    expect([crescc, "build", "-o", f"exit{EXE}", "exit.cres"], 0, out="", err="", env=env, cwd=work)
    for value in (7, 300, 256, -1, -256, -2 ** 31):
        expect([work / f"exit{EXE}", value], exit_code(value), out="", err="")
        if value in (300, 256, -1):
            expect([crescc, "run", "exit.cres", "--", value], exit_code(value), out="", err="", env=env, cwd=work)
    expect([crescc, "run", "exit.cres", "--relase", "7"], 2, "unexpected argument --relase", out="", env=env, cwd=work)
    print("Builds: a missing main, warnings of cached programs and exit codes of native programs passed.")


def check_names(crescc, work, env):
    """Names beyond ASCII: of the source, of the temporary directory, of the program; with the parts
    compiled and from the cache, so that the C compiler gets them in a response file, too."""
    program = "".join(f"class C{k} {{\npublic:\n    static i64 f(i64 x) {{\n        return x + {k};\n    }}\n}}\n\n" for k in range(40))
    program += "i32 main(string[] args) {\n    print((" + " + ".join(f"C{k}::f(1)" for k in range(40)) + ").toString());\n    return 0;\n}\n"
    want = f"{sum(1 + k for k in range(40))}\n"
    folder = work / "Größe und Ä"
    tmp = folder / "tmp"
    tmp.mkdir(parents=True)
    write(folder / "plain.cres", program)
    write(folder / "größe.cres", program)
    write(folder / "Ελλάδα.cres", program)
    places = {"TEMP": tmp, "TMP": tmp, "TMPDIR": tmp}
    for size in ("", "2048"):
        for name in ("plain", "größe", "Ελλάδα"):
            for cache in (work / "names", "off"):
                expect([crescc, "run", folder / f"{name}.cres"], 0, out=want, err="",
                       env=dict(places, CRES_BUILD_CACHE=cache, CRES_PART_SIZE=size))
        shutil.rmtree(work / "names" / "p", ignore_errors=True)
    expect([crescc, "build", "größe.cres"], 0, out="", err="", env=dict(env, **places), cwd=folder)
    expect([folder / f"größe{EXE}"], 0, out=want)
    # the message of the C compiler is text, whatever code page it uses
    app = folder / "native"
    write(app / "cres.yaml", project("app", "native: true\nnativeLibraries:\n  - name: größe\n    sources: [c/größe.c]\n")
          .replace("name: größe", "name: groesse"))
    write(app / "src/main.cres", 'extern("groesse") class C {\npublic:\n    static i64 f(i64 x);\n}\n\n'
          "i32 main(string[] args) {\n    return cast<i32>(C::f(1));\n}\n")
    write(app / "c/größe.c", "long long f(long long x) { return unbekannt; }\n")
    code, out, err = call([crescc, "run", app], env=dict(env, **places))
    need(code == 1 and "groesse" in err and "unbekannt" in err and "größe.c" in err and "�" not in err,
         "message of the C compiler with a name beyond ASCII", (code, out, err))
    print("Builds: names and directories beyond ASCII passed.")


def check_noisy_compiler(crescc, work, env):
    """A C compiler that writes more to its error output than a pipe holds, before it writes its
    output, does not block the build."""
    write(work / "noisy.cres", "using cres.io.Console;\n\ni32 main(string[] args) {\n    for (i64 i = 0; i < 2000; i++) {\n"
          "        Console::error(\"cl : Command line warning D9002 : ignoring unknown option\");\n    }\n"
          "    print(\"p.c(1): error C2065: noise\");\n    return 2;\n}\n")
    write(work / "quiet.cres", HELLO)
    noisy = work / "noisy" / f"cl{EXE}"
    noisy.parent.mkdir()
    expect([crescc, "build", "-o", noisy, "noisy.cres"], 0, env=env, cwd=work)
    for size in ("", "2048"):
        expect([crescc, "build", "-o", f"never{EXE}", "quiet.cres"], 1, "D9002", "error C2065: noise",
               env=dict(env, CRES_CC=noisy, CRES_PART_SIZE=size), cwd=work, timeout=120)
    print("Builds: a C compiler with a long error output passed.")


# --- publishing ---------------------------------------------------------------------------------


def library(folder, name, version, files, extra=""):
    write(folder / "cres.yaml", project(name, extra, kind="library", version=version))
    shutil.rmtree(folder / "src", ignore_errors=True)
    for file, text in files.items():
        write(folder / "src" / file, text)
    return folder


def log_lines(registry):
    """The lines of the log; every line has the number and the checksum of the one before (R-11.34)."""
    lines = (registry / "log").read_text(encoding="utf-8").splitlines(keepends=True)
    before = "0" * 64
    for number, line in enumerate(lines, 1):
        fields = line.rstrip("\n").split(" ")
        need(len(fields) == 6 and fields[0] == str(number) and fields[5] == before, "the log is not a chain", lines)
        before = hashlib.sha256(line.encode("utf-8")).hexdigest()
    return lines


# a library and what 1.0.1 does to it; the version that this needs: None for 1.0.1 itself
SHAPES = """package acme.x;

export enum Shape {
    Circle(f64 r),
    Empty
}

export class Point {
public:
    i64 x = 1;
    i64 y = 2;
    i64 sum(i64 factor) {
        return (x + y) * factor;
    }
}

export abstract class Base {
public:
    abstract i64 f();
}

export mixin Twice {
    i64 one();

    i64 two() {
        return one() * 2;
    }
}

export class Keeper {
private:
    i64 n = 0;
public:
    constructor() { }
}
"""

CHANGES = [
    ("another variant of an enum", ("    Empty\n", "    Empty,\n    Square(f64 a)\n"), "major", "Shape: variant Square"),
    ("the first constructor", ("    i64 sum(", "    constructor(i64 x) {\n        this.x = x;\n    }\n    i64 sum("), "major",
     "Point: public constructor()"),
    ("another abstract method", ("    abstract i64 f();\n", "    abstract i64 f();\n    abstract i64 g();\n"), "major", "Base: "),
    ("another requirement of a mixin", ("    i64 one();\n", "    i64 one();\n    i64 other();\n"), "major", "Twice: "),
    ("a destructor of a class that can be destructured", ("    i64 sum(", "    destructor() { }\n    i64 sum("), "major",
     "Point: destructured into (i64, i64)"),
    ("a private field that cannot go to another thread", ("    i64 n = 0;\n", "    i64 n = 0;\n    shared Point? p = null;\n"), "major",
     "Keeper: transferable to other threads"),
    ("another type of a parameter", ("i64 sum(i64 factor)", "i64 sum(i32 factor)"), "major", "Point: public i64 sum(i64)"),
    ("a public method that is gone", ("    i64 sum(i64 factor) {\n        return (x + y) * factor;\n    }\n", ""), "major",
     "Point: public i64 sum(i64)"),
    ("another method", ("    i64 sum(", "    i64 half() {\n        return x / 2;\n    }\n    i64 sum("), "minor",
     "Point: public i64 half()"),
    ("another type", ("export enum", "export class More { }\n\nexport enum"), "minor", "More: class"),
    ("another name of a parameter", ("(i64 factor) {\n        return (x + y) * factor;", "(i64 by) {\n        return (x + y) * by;"), None, ""),
    ("another body", ("one() * 2", "one() + one()"), None, ""),
    ("a private method and a type that is not exported",
     ("private:\n", "private:\n    i64 hidden() {\n        return n;\n    }\n"), None, ""),
]


def check_publish(crescc, cresc):
    crescc = str(crescc)
    with tempfile.TemporaryDirectory(prefix="cres-publish-") as tmp:
        work = Path(tmp)
        with ThreadPoolExecutor(1) as beside:
            waiting = beside.submit(check_lock_folder, crescc, work / "locked")
            check_versions(crescc, work / "versions")
            check_modes(crescc, cresc, work / "modes")
            check_library_names(crescc, work / "names")
            check_withdraw(crescc, work / "withdraw")
            check_concurrent(crescc, work / "concurrent")
            check_aborted(crescc, work / "aborted")
            waiting.result()


def check_versions(crescc, work):
    """Which change needs which version (R-11.21, R-11.31)."""
    for i, (what, (old, new), kind, shown) in enumerate(CHANGES):
        registry = work / f"registry{i}"
        registry.mkdir(parents=True)
        publish = [crescc, "publish", "--registry", registry, work / "lib"]
        library(work / "lib", "acme.x", "1.0.0", {"acme/x/X.cres": SHAPES})
        expect(publish, 0, "Published acme.x 1.0.0")
        need(SHAPES.count(old) == 1, f"{what}: {old!r} is not unique")
        changed = {"acme/x/X.cres": SHAPES.replace(old, new)}
        library(work / "lib", "acme.x", "1.0.1", changed)
        if kind is None:
            expect(publish, 0, "Published acme.x 1.0.1")
            continue
        text = "needs a new major version (2.0.0" if kind == "major" else "needs a new minor version (1.1.0"
        expect(publish, 1, text, shown)
        need(not (registry / "acme.x/1.0.1").exists(), f"{what}: the version was published nevertheless")
        if kind == "major":
            library(work / "lib", "acme.x", "1.1.0", changed)
            expect(publish, 1, text)
        library(work / "lib", "acme.x", "2.0.0" if kind == "major" else "1.1.0", changed)
        expect(publish, 0, "Published acme.x " + ("2.0.0" if kind == "major" else "1.1.0"))
    print(f"publish: {len(CHANGES)} changes of the exported interface need the version they should.")


def check_modes(crescc, cresc, work):
    """Both modes are checked and compared (R-11.31)."""
    registry = work / "registry"
    registry.mkdir(parents=True)
    publish = [crescc, "publish", "--registry", registry, work / "lib"]
    source = ("package acme.m;\n\nexport class M {\npublic:\n    static i64 f() {\n        return 1;\n    }\n"
              "#if {0}\n    static i64 g() {{\n        return {1};\n    }}\n#endif\n}\n")

    def lib(version, mode, value, extra=""):
        library(work / "lib", "acme.m", version, {"acme/m/M.cres": source.replace("{0}", mode).replace("{1}", value)
                                                  .replace("{{", "{").replace("}}", "}") + extra})

    lib("1.0.0", "release", "missing")
    expect(publish, 1, "missing is not defined here", "publish: the library has errors in release mode")
    lib("1.0.0", "debug", "missing")
    expect(publish, 1, "missing is not defined here", "publish: the library has errors\n")
    need(not (registry / "acme.m").exists(), "publish kept a version with errors")
    lib("1.0.0", "release", "2")
    expect(publish, 0, "Published acme.m 1.0.0")
    for mode in ("debug", "windows && linux"):
        lib("1.0.1", mode, "2")
        expect(publish, 1, "needs a new major version (2.0.0", "M: public static i64 g()")
    lib("1.0.1", "release", "3")
    expect(publish, 0, "Published acme.m 1.0.1")
    print("publish: errors and changes in release mode are found.")


def check_library_names(crescc, work):
    registry = work / "registry"
    registry.mkdir(parents=True)
    publish = [crescc, "publish", "--registry", registry, work / "lib"]
    library(work / "lib", "acme.geo", "1.0.0", {"acme/geo/P.cres": "package acme.geo;\nexport class P { }\n"})
    expect(publish, 0, "Published acme.geo 1.0.0")
    library(work / "lib", "acme.Geo", "1.1.0", {"acme/Geo/P.cres": "package acme.Geo;\nexport class P { }\n"})
    expect(publish, 1, "publish: the registry already has the library acme.geo; names that differ only in upper and lower case")
    need(os.listdir(registry / "acme.geo") == ["1.0.0"], "publish changed the other library", os.listdir(registry / "acme.geo"))
    if not WINDOWS:
        for name in ("a:b.cres", "a\\b.cres", "a\nb.cres"):
            library(work / "lib", "acme.odd", "1.0.0", {f"acme/odd/{name}": "package acme.odd;\nexport class P { }\n"})
            expect(publish, 1, "cannot be published")
        need(not (registry / "acme.odd").exists(), "publish kept a version with a name that nobody can load")
    print("publish: names that no registry can offer are refused.")


def check_withdraw(crescc, work):
    registry = work / "registry"
    registry.mkdir(parents=True)
    library(work / "lib", "acme.geo", "1.0.0", {"acme/geo/P.cres": "package acme.geo;\nexport class P { }\n"})
    expect([crescc, "publish", "--registry", registry, work / "lib"], 0, "Published acme.geo 1.0.0")

    def files():
        return sorted(str(p.relative_to(work)) for p in work.rglob("*"))

    before = files()
    log = (registry / "log").read_bytes()
    for name, version in (("..", "registry"), ("acme.geo", ".."), ("acme.geo", "1.0.0/src"), ("acme.geo", "1.0.1"),
                          ("acme.geo", "1.0"), ("acme.Geo", "1.0.0"), ("acme.geo/1.0.0", "src"), (".", "acme.geo"), ("", "1.0.0")):
        expect([crescc, "withdraw", "--registry", registry, name, version], 1,
               f"withdraw: {name} {version} is not in the registry", out="")
        need(files() == before and (registry / "log").read_bytes() == log, f"withdraw {name} {version} changed files", files())
    for _ in range(2):
        call([crescc, "withdraw", "--registry", registry, "acme.geo", "1.0.0"])
    need(len(log_lines(registry)) == 2 and (registry / "acme.geo/1.0.0.withdrawn").is_file(), "withdraw twice", log_lines(registry))
    print("withdraw: only versions of the registry.")


def check_concurrent(crescc, work):
    """publish at the same time: one version comes from one directory, no event of the log is lost,
    and the log only grows (R-11.31, R-11.34)."""
    registry = work / "registry"
    registry.mkdir(parents=True)
    for side in "ab":
        library(work / side, "acme.x", "1.0.0",
                {f"acme/x/T{k}.cres": f"package acme.x;\n// {side}\nexport class T{k} {{ }}\n" for k in range(12)})
    others = [library(work / f"lib{k}", f"acme.y{k}", "1.0.0", {f"acme/y{k}/T.cres": f"package acme.y{k};\nexport class T {{ }}\n"})
              for k in range(4)]
    jobs = [work / side for side in "ababab"] + others
    grown = []
    stop = threading.Event()

    def watch():
        """What a client sees of the log meanwhile."""
        while not stop.is_set():
            with contextlib.suppress(OSError):
                text = (registry / "log").read_bytes()
                if not grown or grown[-1] != text:
                    grown.append(text)
            stop.wait(0.002)

    watcher = threading.Thread(target=watch)
    watcher.start()
    try:
        with ThreadPoolExecutor(len(jobs)) as pool:
            results = list(pool.map(lambda lib: call([crescc, "publish", "--registry", registry, lib]), jobs))
    finally:
        stop.set()
        watcher.join()
    done = [r for r in results[:6] if r[0] == 0]
    need(len(done) == 1 and all("already published" in r[1] + r[2] for r in results[:6] if r[0] != 0),
         "publish of the same version at the same time", results[:6])
    need(all(r[0] == 0 for r in results[6:]), "publish of different libraries at the same time", results[6:])
    sides = {f.read_text(encoding="utf-8").splitlines()[1] for f in (registry / "acme.x/1.0.0").rglob("*.cres")}
    need(len(sides) == 1 and len(list((registry / "acme.x/1.0.0").rglob("*.cres"))) == 12, "a version mixed from two directories", sides)
    names = sorted(line.split(" ")[2] for line in log_lines(registry))
    need(names == ["acme.x"] + [f"acme.y{k}" for k in range(4)], "the log after publishing at the same time", names)
    need(all(new.startswith(old) for old, new in zip(grown, grown[1:])), "the log was rewritten", grown)
    left = [p.name for p in registry.iterdir() if p.name.startswith(".")]
    need(not left, "publish left files in the registry", left)
    print("publish: ten runs at the same time, one version each, and the log only grows.")


def check_aborted(crescc, work):
    """If the log cannot be continued, the version is not published either."""
    registry = work / "registry"
    registry.mkdir(parents=True)
    library(work / "lib", "acme.x", "1.0.0", {"acme/x/T.cres": "package acme.x;\nexport class T { }\n"})
    expect([crescc, "publish", "--registry", registry, work / "lib"], 0, "Published acme.x 1.0.0")
    (registry / "log").rename(work / "log")
    (registry / "log").mkdir()
    write(registry / "log/keep.txt", "x")
    library(work / "lib", "acme.x", "1.0.1", {"acme/x/T.cres": "package acme.x;\nexport class T { }\n"})
    expect([crescc, "publish", "--registry", registry, work / "lib"], 1, "publish: ")
    need(sorted(os.listdir(registry / "acme.x")) == ["1.0.0"], "publish kept a version that is not in the log",
         os.listdir(registry / "acme.x"))
    shutil.rmtree(registry / "log")
    (work / "log").rename(registry / "log")
    expect([crescc, "publish", "--registry", registry, work / "lib"], 0, "Published acme.x 1.0.1")
    need(len(log_lines(registry)) == 2, "the log after an aborted publish", log_lines(registry))
    print("publish: without a log there is no version.")


def check_lock_folder(crescc, work):
    """A lock that nobody takes away: publish waits, then names the directory (R-11.31)."""
    registry = work / "registry"
    (registry / ".lock").mkdir(parents=True)
    library(work / "lib", "acme.x", "1.0.0", {"acme/x/T.cres": "package acme.x;\nexport class T { }\n"})
    got = expect([crescc, "publish", "--registry", registry, work / "lib"], 1, "The registry is in use by another publish or withdraw", ".lock")
    need(not (registry / "acme.x").exists(), "publish without the lock", got)


# --- the registry on the network ----------------------------------------------------------------


class Site(http.server.ThreadingHTTPServer):
    """Registries under several paths, redirects, and what was asked for. `routes` maps the first
    part of a path to a directory or to a function that gives the target of a redirect."""

    daemon_threads = True
    # Windows refuses a connection when the queue is full; before 3.15 Python takes only five
    request_queue_size = 128

    def __init__(self):
        super().__init__(("127.0.0.1", 0), SiteHandler)
        self.routes = {}
        self.asked = []
        self.url = f"http://127.0.0.1:{self.server_address[1]}"
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def handle_error(self, request, client_address):
        """A client that closes its connection early is no error."""


class SiteHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.asked.append(self.path)
        for prefix, route in self.server.routes.items():
            if not self.path.startswith(prefix + "/v1/"):
                continue
            rest = self.path[len(prefix) + 4:]
            if callable(route):
                self.send_response(302)
                self.send_header("Location", route(rest))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            body = answer(route, urllib.parse.unquote(rest))
            if body is not None:
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()


def answer(registry, path):
    """What the server of a registry answers for a path behind /v1/ (R-11.33), None for 404."""
    if path == "log":
        return (registry / "log").read_bytes()
    name, version, rest = path.split("/", 2)
    folder = registry / name / version
    if rest == "manifest":
        lines = []
        for f in sorted((p for p in folder.rglob("*") if p.is_file()), key=lambda p: p.relative_to(folder).as_posix().encode()):
            data = f.read_bytes().replace(b"\r\n", b"\n")
            lines.append(f"{hashlib.sha256(data).hexdigest()}  {f.relative_to(folder).as_posix()}\n")
        return "".join(lines).encode("utf-8")
    file = folder / rest.removeprefix("files/")
    return file.read_bytes() if file.is_file() else None


def application(folder, registry, dependency, main, extra=""):
    write(folder / "cres.yaml", project("app", f"registry: {registry}\ndependencies:\n  - name: {dependency}\n    version: \"1.0\"\n{extra}"))
    write(folder / "src/main.cres", main)
    return folder


def check_network(crescc, cresc, serve):
    """serve(directory) starts `crescc registry serve` and returns its URL."""
    crescc = str(crescc)
    clients = [("crescc", crescc)] + ([("cresc", str(cresc))] if cresc else [])
    site = Site()
    try:
        with tempfile.TemporaryDirectory(prefix="cres-net-") as tmp:
            work = Path(tmp)
            check_file_names(crescc, clients, work / "names", serve)
            check_server(crescc, work / "names/registry", serve)
            check_sites(crescc, clients, work / "sites", site)
            check_redirects(crescc, clients, work / "redirects", site)
            check_addresses(crescc, clients, work / "addresses", site)
            check_registry_cache(crescc, clients, work / "cache", site)
    finally:
        site.shutdown()
        site.server_close()


def check_file_names(crescc, clients, work, serve):
    """Every file that a library may have can be loaded from the network, C files, too (R-11.33)."""
    registry = work / "registry"
    registry.mkdir(parents=True)
    names = ["Mein Typ", "Größe", "a+b", "x%20y", "100% (neu)", "Ελλάδα", "a#b", "a&b=c;d"]
    files = {f"acme/nat/{name}.cres": f"package acme.nat;\nexport class T{k} {{\npublic:\n    static i64 of() {{\n        return {k};\n    }}\n}}\n"
             for k, name in enumerate(names)}
    files["acme/nat/C.cres"] = ('package acme.nat;\n\nextern("tiny") class C {\npublic:\n    static i64 tiny(i64 x);\n}\n\n'
                                "export class Tiny {\npublic:\n    static i64 of(i64 x) {\n        return C::tiny(x);\n    }\n}\n")
    library(work / "lib", "acme.nat", "1.0.0", files, "native: true\nnativeLibraries:\n  - name: tiny\n    sources: [c/tiny.c]\n    include: [c/inc]\n")
    write(work / "lib/c/tiny.c", '#include "größe.h"\nlong long tiny(long long x) { return x + ADD; }\n')
    write(work / "lib/c/inc/größe.h", "#define ADD 100\n")
    expect([crescc, "publish", "--registry", registry, work / "lib"], 0, "Published acme.nat 1.0.0")
    main = "".join(f"using acme.nat.T{k};\n" for k in range(len(names))) + "using acme.nat.Tiny;\n\ni32 main(string[] args) {\n"
    main += "    print((" + " + ".join(f"T{k}::of()" for k in range(len(names))) + ").toString());\n    print(Tiny::of(5).toString());\n    return 0;\n}\n"
    app = application(work / "app", serve(registry), "acme.nat", main, "    allowNative: true\n")
    locks = {name: expect([program, "lock", "--stdout", app], 0, "acme.nat", env={"CRES_CACHE": work / name})[1] for name, program in clients}
    need(len(set(locks.values())) == 1, "the compilers write different lock files", locks)
    want = f"{sum(range(len(names)))}\n105\n"
    expect([crescc, "run", app], 0, out=want, env={"CRES_CACHE": work / "crescc"})
    expect([crescc, "run", "--interp", app], 0, out=want, env={"CRES_CACHE": work / "crescc"})
    print("Registry network: names of files with spaces, umlauts and signs, and C files.")


def check_server(crescc, registry, serve):
    url = serve(registry)
    for path, code in (("/v1/log", 200), ("/v1/acme.nat/1.0.0/manifest", 200), ("/", 404), ("/v1", 404), ("/v1/", 404), ("/log", 404),
                       ("/v1/ACME.NAT/1.0.0/manifest", 404), ("/v1/acme.nat/1.0.0/files/C/tiny.c", 404),
                       ("/v1/acme.nat/1.0.0/files/../../log", 404), ("/v1/acme.nat/1.0.0/files/%2e%2e/%2e%2e/log", 404)):
        try:
            got = urllib.request.urlopen(url + path, timeout=30).status
        except urllib.error.HTTPError as e:
            got = e.code
        need(got == code, f"registry serve, {path}: expected {code}", got)
    # without TLS only this machine is served: no compiler accepts anything else
    for host in ("", " ", "0.0.0.0", "::", "192.0.2.1", "example.org"):
        expect([crescc, "registry", "serve", "--host", host, "--port", "0", registry], 2, "registry serve: --host", out="", timeout=60)
    print("Registry network: paths of the server; no address of another machine without TLS.")


def simple_registry(crescc, work, value, name="acme.x"):
    """A registry with one library whose method X::of() returns value."""
    registry = work / f"registry{value}"
    registry.mkdir(parents=True)
    package = name.replace(".", "/")
    library(work / f"lib{value}", name, "1.0.0", {f"{package}/X.cres": f"package {name};\nexport class X {{\npublic:\n    static i64 of() {{\n"
                                                  f"        return {value};\n    }}\n}}\n"})
    expect([crescc, "publish", "--registry", registry, work / f"lib{value}"], 0, f"Published {name} 1.0.0")
    return registry


USE_X = "using acme.x.X;\n\ni32 main(string[] args) {\n    print(X::of().toString());\n    return 0;\n}\n"


def interpret(name, program, app):
    return [program, "run", *(["--interp"] if name == "crescc" else []), app]


def check_sites(crescc, clients, work, site):
    """Two registries never share a directory of the cache (R-11.35)."""
    site.routes = {"/team/x": simple_registry(crescc, work, 1), "/team_x": simple_registry(crescc, work, 2)}
    long = "/" + "a" * 120
    site.routes[long + "1"] = simple_registry(crescc, work, 3)
    site.routes[long + "2"] = simple_registry(crescc, work, 4)
    for name, program in clients:
        env = {"CRES_CACHE": work / f"cache-{name}"}
        for value, path in ((1, "/team/x"), (2, "/team_x"), (1, "/team/x/"), (3, long + "1"), (4, long + "2")):
            app = application(work / "app", site.url + path, "acme.x", USE_X)
            expect(interpret(name, program, app), 0, out=f"{value}\n", err="", env=env)
        folders = sorted(os.listdir(work / f"cache-{name}"))
        address = f"{site.url}/team/x"
        want = re.sub(r"[^A-Za-z0-9.-]", "_", address)[:100] + "-" + hashlib.sha256(address.encode()).hexdigest()[:16]
        need(len(folders) == 4 and want in folders, f"{name}: directories of the cache, expected {want}", folders)
    print("Registry network: two addresses, two directories of the cache.")


def check_redirects(crescc, clients, work, site):
    registry = simple_registry(crescc, work, 7)
    other = Site()
    other.routes = {"/moved": registry}
    refused = {
        "/ftp": lambda rest: "ftp://x/" + rest,
        "/user": lambda rest: f"http://me:secret@127.0.0.1:1/{rest}",
        "/away": lambda rest: "http://registry.invalid/v1/" + rest,
        "/https": lambda rest: "https://127.0.0.1:1/v1/" + rest,
        "/loop": lambda rest: "/loop/v1/" + rest,
        "/none": lambda rest: "http://",
    }
    texts = {"/ftp": "redirect to an invalid address", "/user": "redirect to an invalid address", "/none": "redirect to an invalid address",
             "/away": "refusing redirect to http://registry.invalid/v1/log", "/loop": "too many redirects", "/https": "cannot be reached"}
    try:
        site.routes = {"/here": registry, "/moves": lambda rest: f"{other.url}/moved/v1/{rest}",
                       "/relative": lambda rest: "/here/v1/" + rest, **refused}
        for name, program in clients:
            for path in ("/here", "/moves", "/relative"):
                app = application(work / "app", site.url + path, "acme.x", USE_X)
                expect(interpret(name, program, app), 0, out="7\n", err="", env={"CRES_CACHE": work / f"cache-{name}"})
            for path, text in texts.items():
                site.asked.clear()
                app = application(work / "app", site.url + path, "acme.x", USE_X)
                expect([program, "diagnose", STD, app], 0, "cres.yaml:10:0 [R-11.36]", text, env={"CRES_CACHE": work / f"cache-{name}"})
                need(path != "/loop" or len(site.asked) == 6, f"{name}: requests for an endless redirect", site.asked)
        # a refused redirect is no missing network: the cached log does not hide it
        for name, program in clients:
            app = application(work / "app", site.url + "/here", "acme.x", USE_X)
            site.routes["/here"] = refused["/away"]
            expect([program, "diagnose", STD, app], 0, "refusing redirect", env={"CRES_CACHE": work / f"cache-{name}"})
            site.routes["/here"] = registry
    finally:
        other.shutdown()
        other.server_close()
    print("Registry network: redirects are followed five times, and only where a registry may be.")


def check_addresses(crescc, clients, work, site):
    registry = simple_registry(crescc, work, 8)
    site.routes = {"": registry}
    port = site.server_address[1]
    good = [f"HTTP://127.0.0.1:{port}", f"http://LOCALHOST:{port}/", f"{site.url}//"]
    bad = {"ftp://127.0.0.1/x": "the URL must begin with https:// or http://",
           "file:///tmp/x": "the URL must begin with https:// or http://",
           f"http://127.0.0.1:+{port}": "[R-11.32]", f"http://127.0.0.1:{port}?a": "[R-11.32]", f"http://127.0.0.1:{port}/#a": "[R-11.32]",
           f"http://me@127.0.0.1:{port}": "[R-11.32]", "http://": "[R-11.32]", "http://192.0.2.1/": "only allowed for a registry on this machine"}
    for name, program in clients:
        env = {"CRES_CACHE": work / f"cache-{name}"}
        for address in good:
            app = application(work / "app", address, "acme.x", USE_X)
            expect(interpret(name, program, app), 0, out="8\n", err="", env=env)
        for address, text in bad.items():
            app = application(work / "app", f'"{address}"', "acme.x", USE_X)
            got = expect([program, "diagnose", STD, app], 0, "cres.yaml:7:0 [R-11.32]", text, env=env)
            need(got[1].count("cres.yaml:") == 1, f"{name}, {address}: one message", got)
            # also without a dependency that needs the registry
            write(app / "cres.yaml", project("app", f'registry: "{address}"\n'))
            write(app / "src/main.cres", HELLO)
            expect([program, "diagnose", STD, app], 0, "cres.yaml:7:0 [R-11.32]", text, env=env)
    print("Registry network: the forms of an address.")


@contextlib.contextmanager
def preliminary(cache):
    """The names of the preliminary directories that show up in the cache meanwhile."""
    names, done = set(), threading.Event()

    def look():
        while not done.wait(0.002):
            with contextlib.suppress(OSError):
                names.update(p.name for p in cache.glob("*/acme.x/.part-*"))

    thread = threading.Thread(target=look)
    thread.start()
    try:
        yield names
    finally:
        done.set()
        thread.join()


def check_registry_cache(crescc, clients, work, site):
    """The cache: changed versions, unreadable files, a place that cannot be written, and several
    compilers at the same time (R-11.35, R-11.36)."""
    registry = work / "registry"
    registry.mkdir(parents=True)
    # each file is a connection of its own, and Windows keeps the port of each for two minutes
    big = {f"acme/x/T{k}.cres": f"package acme.x;\nexport class T{k} {{ }}\n" for k in range(40)}
    big["acme/x/X.cres"] = "package acme.x;\nexport class X {\npublic:\n    static i64 of() {\n        return 1;\n    }\n}\n"
    library(work / "lib", "acme.x", "1.0.0", big)
    expect([crescc, "publish", "--registry", registry, work / "lib"], 0, "Published acme.x 1.0.0")
    site.routes = {"/r": registry}
    app = application(work / "app", site.url + "/r", "acme.x", USE_X)
    for name, program in clients:
        cache = work / f"cache-{name}"
        env = {"CRES_CACHE": cache}
        diagnose = [program, "diagnose", STD, app]
        # Six runs at the same time, with an empty cache and with the rest of a version, which only one
        # of them may take away. A run may not use the name of a directory that another one had: that
        # one may still be deleting it, and so may Windows.
        used = set()
        for rest in (False, True, False, True):
            if rest:
                (version / "cres.yaml").unlink()
                write(version / "src/acme/x/Old.cres", "package acme.x;\nclass Old { }\n")
            else:
                shutil.rmtree(cache, ignore_errors=True)
            with preliminary(cache) as names, ThreadPoolExecutor(6) as pool:
                results = list(pool.map(lambda _: call(diagnose, env=env), range(6)))
            state = "the rest of a version" if rest else "an empty cache"
            need(all(r == (0, "", "") for r in results), f"{name}: runs at the same time with {state}", results)
            need(not names & used, f"{name}: preliminary directories with the name of an earlier one", sorted(names & used))
            used |= names
            version, = cache.glob("*/acme.x/1.0.0")
            left = [p.name for p in version.parent.iterdir() if p.name != "1.0.0"]
            need(len(list(version.rglob("*.cres"))) == 41 and not left, f"{name}: the cache afterwards", left)
        need(used, f"{name}: no preliminary directory was seen")
        # somebody changes a version in the cache
        file = version / "src/acme/x/X.cres"
        original = file.read_bytes()
        text = f"does not match the checksum in the registry log; delete the directory {version.as_posix()}"
        for change in (lambda: file.write_bytes(original.replace(b"return 1;", b"return 666;")), file.unlink,
                       lambda: write(version / "src/acme/x/More.cres", "package acme.x;\nclass More { }\n")):
            change()
            expect(interpret(name, program, app), 1, "[R-11.36] The cached copy of acme.x 1.0.0 " + text, env=env)
            expect([program, "lock", app], 1, "[R-11.36] The cached copy of acme.x 1.0.0 " + text, env=env)
            need(not (app / "cres.lock").exists(), f"{name}: lock wrote the checksum of a changed version")
            file.write_bytes(original)
            (version / "src/acme/x/More.cres").unlink(missing_ok=True)
        shutil.rmtree(version)
        expect(interpret(name, program, app), 0, out="1\n", err="", env=env)
        # a cached log that is no text is loaded again
        log, = cache.glob("*/log")
        log.write_bytes(b"\xff\xfe\x00")
        expect(interpret(name, program, app), 0, out="1\n", err="", env=env)
        need(log.read_bytes() == (registry / "log").read_bytes(), f"{name}: the log was not loaded again")
        # a cache that is a file
        write(work / "file", "x")
        expect(diagnose, 0, "cres.yaml:10:0 [R-11.36]", env={"CRES_CACHE": work / "file"})
    print("Registry network: the cache with changed, unreadable and concurrent files.")


# --- the build cache ----------------------------------------------------------------------------


def check_switches(crescc):
    crescc = str(crescc)
    source = """class Point {
public:
    i64 x = 1;
    f64 y = 2.5;
    bool on = true;
}

class Box<T> {
public:
    T value;
    constructor(own T value) {
        this.value = value;
    }
    i64 twice(i64 n) {
        return n * 2;
    }
}

i32 main(string[] args) {
    Point p = new Point();
    Box<i64> b = new Box<i64>(20);
    print((b.twice(b.value) + p.x).toString() + " " + p.y.toString() + " " + p.on.toString());
    return 0;
}
"""
    with tempfile.TemporaryDirectory(prefix="cres-switches-") as tmp:
        work = Path(tmp)
        write(work / "p.cres", source)
        cached = {"CRES_BUILD_CACHE": work / "cache", "CRES_BUILD_CACHE_TRACE": "1"}
        programs = {}
        # T-8.4: every switch of the code generator is part of the key
        for round_ in range(2):
            for switch in ({}, {"CRES_GEN_NOCOMPACT": "1"}, {"CRES_GEN_NOSPEC": "1"}, {"CRES_PART_SIZE": "2048"}):
                exe = work / f"p{EXE}"
                got = expect([crescc, "build", "-o", exe, work / "p.cres"], 0, env=dict(cached, **switch))
                need(("program hit" in got[2]) == (round_ == 1), f"build {round_ + 1} with {switch}", got)
                expect([exe], 0, out="41 2.5 true\n", err="")
                programs.setdefault(tuple(switch), []).append(exe.read_bytes())
        need(all(a == b for a, b in programs.values()), "the program from the cache is another one")
        different = len({a for a, _ in programs.values()})
        need(different == 4, "the switches made no difference", different)
        print("cache: a program for each combination of switches")
        check_cached_libraries(crescc, work / "libraries")


def check_cached_libraries(crescc, work):
    """Shared libraries built from C sources: one entry each, deleted like any other two hours after its last use (T-8.4)."""
    cache = work / "cache"
    env = {"CRES_BUILD_CACHE": cache}
    apps = []
    for k in range(2):
        app = work / f"app{k}"
        write(app / "cres.yaml", project(f"app{k}", "native: true\nnativeLibraries:\n  - name: tiny\n    sources: [c/tiny.c]\n    shared: true\n"))
        write(app / "c/tiny.c", f"long long tiny(long long x) {{ return x + {k}; }}\n")
        write(app / "src/main.cres", 'extern("tiny") class C {\npublic:\n    static i64 tiny(i64 x);\n}\n\n'
              "i32 main(string[] args) {\n    print(C::tiny(5).toString());\n    return 0;\n}\n")
        apps.append(app)

    def entries(**more):
        out = expect([crescc, "cache", "info"], 0, "Entries: ", env=dict(env, **more))[1]
        return int(re.search(r"Entries: (\d+)", out).group(1)), int(re.search(r"Size: (\d+) bytes", out).group(1))

    before, _ = entries()
    need(before == 0, "a new cache has entries", before)
    for k, app in enumerate(apps):
        expect([crescc, "run", "--interp", app], 0, out=f"{5 + k}\n", err="", env=env)
        need(entries()[0] == k + 1, "cache info does not count the C library", entries())
    folders = sorted(cache.glob("native/*/tiny"))
    need(len(folders) == 2 and all(re.fullmatch("[0-9a-f]{16}", f.parent.name) and (f / "key.txt").is_file() for f in folders),
         "directories of the C libraries", folders)
    exe = work / f"app{EXE}"
    expect([crescc, "build", "-o", exe, apps[0]], 0, env=env)
    # over the limit libraries used in the last two hours stay: cresi loads them after the build
    write(work / "hello.cres", HELLO)
    expect([crescc, "run", work / "hello.cres"], 0, out="hello\n", env=dict(env, CRES_BUILD_CACHE_SIZE="1K"))
    need(all((f / "key.txt").is_file() for f in folders), "cleaning up deleted a C library", folders)
    need(entries()[0] == 2, "cleaning up kept other entries", entries())
    # one of them was last used three hours ago: it goes, and the program has its own copy
    old = time.time() - 3 * 3600
    for f in folders[0].iterdir():
        os.utime(f, (old, old))
    expect([crescc, "run", work / "hello.cres"], 0, out="hello\n", env=dict(env, CRES_BUILD_CACHE_SIZE="1K"))
    need(not folders[0].exists() and (folders[1] / "key.txt").is_file(), "cleaning up by the last use", folders)
    expect([exe], 0, out="5\n", err="")
    # a use refreshes the entry, and a missing library is built again
    for f in folders[1].iterdir():
        os.utime(f, (old, old))
    for k, app in enumerate(apps):
        expect([crescc, "run", "--interp", app], 0, out=f"{5 + k}\n", err="", env=env)
    expect([crescc, "run", work / "hello.cres"], 0, out="hello\n", env=dict(env, CRES_BUILD_CACHE_SIZE="1K"))
    need(all((f / "key.txt").is_file() for f in folders), "a used C library was deleted", folders)
    # cache clean deletes what the cache has put there and nothing else
    write(folders[0] / "mine.txt", "x")
    write(folders[1].parent / "notes/mine.txt", "x")
    expect([crescc, "cache", "clean"], 0, "It still holds files that do not belong to the cache", env=env)
    left = sorted(p.relative_to(cache).as_posix() for p in cache.rglob("*") if p.is_file())
    need(left == sorted(p.relative_to(cache).as_posix() for p in (folders[0] / "mine.txt", folders[1].parent / "notes/mine.txt")),
         "files after cache clean", left)
    need(entries()[0] == 0, "entries after cache clean", entries())
    expect([crescc, "run", "--interp", apps[1]], 0, out="6\n", err="", env=env)
    print("cache: C libraries are counted, go by their last use and with cache clean; other files next to them stay")

    # two projects with a library of the same name: their files are named after the project as well
    env = {"CRES_BUILD_CACHE": work / "cache2"}
    twins = ROOT / "conformance/ch15_c_interop/runtime/l40_library_name_in_two_projects_shared"
    expect([crescc, "run", "--interp", twins], 0, out="11 22\n", err="", env=env)
    need(entries()[0] == 2, "cache info with two libraries of the same name", entries())
    expect([crescc, "cache", "clean"], 0, env=env)
    left = [p.relative_to(work).as_posix() for p in (work / "cache2").rglob("*") if p.is_file()]
    need(not left, "files after cache clean, two libraries of the same name", left)

    # without a cache nothing is left in the current directory
    (work / "empty").mkdir()
    expect([crescc, "run", "--interp", apps[0]], 0, out="5\n", err="", cwd=work / "empty", env={"CRES_BUILD_CACHE": "off"})
    need(not list((work / "empty").iterdir()), "CRES_BUILD_CACHE=off left files", list((work / "empty").iterdir()))

    # another environment of the C compiler builds the library again in the same directory (T-8.4); Windows
    # cannot replace a library that a program is using, and the old one must not run instead
    app = work / "waits"
    write(app / "cres.yaml", project("waits", "native: true\nnativeLibraries:\n  - name: tiny\n    sources: [c/tiny.c]\n    shared: true\n"))
    write(app / "c/tiny.c", "#ifndef TINY\n#define TINY 1\n#endif\nlong long tiny(long long x) { return x + TINY; }\n")
    write(app / "src/main.cres", 'using cres.io.Console;\n\nextern("tiny") class C {\npublic:\n    static i64 tiny(i64 x);\n}\n\n'
          'i32 main(string[] args) {\n    print(C::tiny(5).toString());\n    if (args.length > 0) {\n'
          '        discard Console::readLine();\n    }\n    return 0;\n}\n')
    write(work / "with/tiny.h", "")
    changed = dict(env, CL="/DTINY=7") if WINDOWS else dict(env, CPATH=work / "with")
    first = subprocess.Popen([str(crescc), "run", "--interp", str(app), "wait"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             env=dict(os.environ, **{k: str(v) for k, v in env.items()}))
    try:
        need(first.stdout.readline().strip() == b"6", "the waiting program")
        if WINDOWS:
            expect([crescc, "run", "--interp", app], 1, "Cannot replace", "a running program may still use it", env=changed)
        else:
            expect([crescc, "run", "--interp", app], 0, out="6\n", err="", env=changed)
    finally:
        first.communicate(b"\n", timeout=60)
    need(first.returncode == 0, "the waiting program", first.returncode)
    expect([crescc, "run", "--interp", app], 0, out="12\n" if WINDOWS else "6\n", err="", env=changed)
    print("cache: libraries of the same name, no cache, and a library in use while the environment changes")
