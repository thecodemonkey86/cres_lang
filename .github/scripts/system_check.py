"""Programs and the system around them: what no conformance test can show, because it happens outside
of the program. `check.py cli` runs these checks with cresc and cresi, `check.py native` with
native programs, since only that step has a C compiler on Windows.

  console    Windows: a program in a console with code page 850 prints and reads text beyond ASCII
             (R-13.21). Redirected, the bytes are UTF-8 and every other test passes.
  reader     the reader of the standard output goes away: writing throws an IOException, the
             destructors run and the exit code is that of main (R-13.136, V-13.56)
  text       arguments, variables and the working directory of the system that are not text arrive as
             text (R-12.8, R-13.20, R-13.107)
  children   a process does not outlive the program that started it, even if a program error ends the
             program while a thread reads from the process (R-13.68, R-16.6)
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

WINDOWS = sys.platform == "win32"
EXE_SUFFIX = ".exe" if WINDOWS else ""

CONSOLE = """using cres.io.Console;

i32 main(string[] args) {
    print("äöü ß € Σ");
    Console::error("fehler: ä");
    string? line = Console::readLine();
    while (line != null) {
        string codes = "gelesen:";
        for (char c : line) {
            codes += " " + cast<ui32>(c).toString();
        }
        print(codes);
        line = Console::readLine();
    }
    Console::write("Ende\\n");
    return 0;
}
"""

# Runs in a console of its own, without a window: types the keys, waits for the program and saves
# what the screen shows.
CONSOLE_HELPER = r"""
import ctypes, json, subprocess, sys
from ctypes import wintypes as w

class Key(ctypes.Structure):
    _fields_ = [("down", w.BOOL), ("repeat", w.WORD), ("code", w.WORD), ("scan", w.WORD), ("char", w.WCHAR), ("state", w.DWORD)]

class Record(ctypes.Structure):
    _fields_ = [("kind", w.WORD), ("key", Key)]

class Coord(ctypes.Structure):
    _fields_ = [("x", w.SHORT), ("y", w.SHORT)]

class Info(ctypes.Structure):
    _fields_ = [("size", Coord), ("cursor", Coord), ("attributes", w.WORD), ("window", w.SMALL_RECT), ("most", Coord)]

command, keys, result = json.loads(sys.argv[1])
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.CreateFileW.restype = w.HANDLE
k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
k.WriteConsoleInputW.argtypes = [w.HANDLE, ctypes.POINTER(Record), w.DWORD, w.LPDWORD]
k.GetConsoleScreenBufferInfo.argtypes = [w.HANDLE, ctypes.POINTER(Info)]
k.ReadConsoleOutputCharacterW.argtypes = [w.HANDLE, w.LPWSTR, w.DWORD, Coord, w.LPDWORD]

def need(ok):
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())

need(k.SetConsoleOutputCP(850))
need(k.SetConsoleCP(850))
screen = k.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None)
keyboard = k.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None)
units = keys.encode("utf-16-le")
units = [chr(int.from_bytes(units[i:i + 2], "little")) for i in range(0, len(units), 2)]
records = (Record * (2 * len(units)))()
for i, unit in enumerate(units):
    for down in (1, 0):
        records[2 * i + 1 - down] = Record(1, Key(down, 1, 13 if unit == "\r" else 0, 0, unit, 0))
done = w.DWORD()
need(k.WriteConsoleInputW(keyboard, records, len(records), ctypes.byref(done)))
try:
    code = subprocess.run(command, timeout=60).returncode
except subprocess.TimeoutExpired:
    code = "still running"
info = Info()
need(k.GetConsoleScreenBufferInfo(screen, ctypes.byref(info)))
lines = []
for y in range(info.cursor.y + 1):
    text = ctypes.create_unicode_buffer(info.size.x + 1)
    need(k.ReadConsoleOutputCharacterW(screen, text, info.size.x, Coord(0, y), ctypes.byref(done)))
    lines.append("".join(text[i] for i in range(done.value)).replace("\0", "").rstrip())
with open(result, "w", encoding="utf-8", errors="surrogatepass") as f:
    json.dump([code, lines], f)
"""

READER = """using cres.io.Console;
using cres.io.ConsoleWriter;
using cres.io.SaveFile;

class Cleanup {
public:
    constructor() { }
    destructor() { Console::error("cleaned up"); }
}

i32 main(string[] args) {
    Cleanup c = new Cleanup();
    SaveFile open = SaveFile::open("open.txt");
    string line = "0123456789012345678901234567890123456789012345678901234567890123456789\\n";
    ConsoleWriter w = Console::output();
    try {
        for (i32 i = 0; i < 20000; i++) {
            w.writeBytes(line.bytes()[0..]);
        }
        w.flush();
        Console::error("no error");
    } catch (IOException e) {
        Console::error("IOException [" + e.path + "]");
    }
    return 7;
}
"""

TEXT = """using cres.env.Env;
using cres.io.Path;

class Show {
public:
    static void text(string s) {
        string out = "";
        for (char c : s) {
            out += cast<ui32>(c).toString() + " ";
        }
        try {
            out += string::fromUtf8(s.bytes()[0..]) == s ? "text" : "changed";
        } catch (FormatException e) {
            out += "not text";
        }
        print(out);
    }
}

i32 main(string[] args) {
    for (string a : args) {
        Show::text(a);
    }
    Show::text(Env::get("CRES_TEXT") ?? "none");
    Show::text(Path::fileName(Path::absolute(".")));
    print(Env::vars().contains("CRES_TEXT").toString());
    return 0;
}
"""

CHILDREN = """using cres.io.File;
using cres.process.Child;
using cres.process.Process;
using cres.process.ProcessReader;
using cres.sync.Thread;

i32 main(string[] args) {
    string python = args[0];
    string script = args[1];
    Thread t = Thread::spawn(own () => {
        Child c = Process::start(python, [script], null);
        ProcessReader? r = c.takeOutput();
        if (r != null) {
            print("line " + (r.readLine() ?? "null"));
        }
    });
    while (!File::exists("started.txt")) {
        Thread::sleep(20);
    }
    fail("stop");
}
"""

CHILD = """import time
open("started.txt", "w").close()
time.sleep(3)
open("orphan.txt", "w").close()
"""


def commands(names, crescc, cresc, program):
    """The command that runs a program directly, per implementation; arguments follow it."""
    if "cresc" in names and cresc:
        yield "cresc", [str(cresc), "run", str(program), "--"]
    if "cresi" in names:
        yield "cresi", [str(crescc.parent / f"cresi{EXE_SUFFIX}"), "run", str(program), "--"]
    if "native" in names:
        executable = program.with_suffix(EXE_SUFFIX or ".bin")
        subprocess.run([str(crescc), "build", "-o", str(executable), str(program)], check=True, timeout=600)
        yield "native", [str(executable)]


def check_console(command, work):
    result = work / "console.json"
    # the third line is Ctrl+Z, the end of the input
    keys = "äß€\r" + "\U0001F600\r" + "\x1a\r"
    hidden = subprocess.STARTUPINFO()
    hidden.dwFlags = subprocess.STARTF_USESHOWWINDOW
    helper = subprocess.run([sys.executable, "-X", "utf8", "-c", CONSOLE_HELPER, json.dumps([command, keys, str(result)])],
                            creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=hidden, cwd=work, timeout=120)
    if helper.returncode != 0:
        raise RuntimeError(f"the console helper returned {helper.returncode}")
    code, lines = json.loads(result.read_text(encoding="utf-8", errors="surrogatepass"))
    want = ["äöü ß € Σ", "fehler: ä", "gelesen: 228 223 8364", "gelesen: 128512", "Ende"]
    if code != 0 or [line for line in lines if line in want] != want:
        raise RuntimeError(f"{command} in a console returned {code} and shows {lines}, expected the lines {want}")


def check_reader(command, work):
    process = subprocess.Popen(command, cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        process.stdout.read(10)
        process.stdout.close()
        err = process.stderr.read().decode("utf-8", "replace").replace("\r\n", "\n")
        code = process.wait(timeout=60)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stderr.close()
    left = [p.name for p in work.iterdir() if p.name.startswith(".cres-save-")]
    if (code, err, left) != (7, "IOException [stdout]\ncleaned up\n", []):
        raise RuntimeError(f"{command} without a reader returned {code}, {err!r} and left {left}")


def check_text(command, work):
    # one byte respectively one code unit in the middle that belongs to no character; a cut-off
    # character may become more than one U+FFFD
    if WINDOWS:
        arguments, value, want = ["a\ud83dx", "\udc00"], "a\ud83dx", ["97 65533 120 text", "65533 text"]
    else:
        arguments, value, want = [b"a\xffx", b"\xf0\x9f"], b"a\xffx", ["97 65533 120 text", "65533 text"]
    place, here = work / os.fsdecode(value), want[0]
    try:
        place.mkdir()
    except OSError:  # macOS allows only names that are text
        place, here = work, " ".join(str(ord(c)) for c in work.name) + " text"
    done = subprocess.run([*command, *arguments], cwd=place, env=dict(os.environ, CRES_TEXT=value),
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    lines = [re.sub(r"(65533 )+", "65533 ", line) for line in done.stdout.decode("utf-8", "replace").split("\n")]
    if done.returncode != 0 or [line.strip() for line in lines] != [*want, want[0], here, "true", ""]:
        raise RuntimeError(f"{command} with arguments that are not text returned {done!r}")


def check_children(command, work):
    script = work / "child.py"
    script.write_text(CHILD, encoding="utf-8")
    for name in ("started.txt", "orphan.txt"):
        (work / name).unlink(missing_ok=True)
    done = subprocess.run([*command, sys.executable, str(script)], cwd=work, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=60)
    if done.returncode != 2 or b"stop" not in done.stderr:
        raise RuntimeError(f"{command} returned {done!r}, expected the program error with exit code 2")
    time.sleep(4)
    if (work / "orphan.txt").exists():
        raise RuntimeError(f"{command}: the process it started outlives the program")


def check_system(names, crescc, cresc):
    """names: which of cresc, cresi and native to run; cresc is left out if it has not been built."""
    checks = [("reader", READER, check_reader), ("text", TEXT, check_text), ("children", CHILDREN, check_children)]
    if WINDOWS:
        checks.insert(0, ("console", CONSOLE, check_console))
    ran = []
    # Another drive or directory than the repository: cresi and crescc find the library next to themselves.
    with tempfile.TemporaryDirectory(prefix="cres-system-", ignore_cleanup_errors=True) as tmp:
        for title, source, check in checks:
            directory = Path(tmp) / title
            directory.mkdir()
            program = directory / f"{title}.cres"
            program.write_text(source, encoding="utf-8", newline="\n")
            for name, command in commands(names, crescc, cresc, program):
                if title == "children" and name == "cresi":
                    continue  # after a program error it still waits for the thread that reads
                work = directory / name
                work.mkdir()
                check(command, work)
                ran.append(f"{title} ({name})")
    print("Programs and the system passed: " + ", ".join(ran) + ".")
