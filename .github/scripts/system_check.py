"""Programs and the system around them: what no conformance test can show, because it happens outside
of the program. `check.py cli` runs these checks with cresc and cresi, `check.py native` with
native programs, since only that step has a C compiler on Windows.

  console    Windows: a program in a console with code page 850 prints and reads text beyond ASCII
             (R-13.21). Redirected, the bytes are UTF-8 and every other test passes.
  reader     the reader of the standard output goes away: writing throws an IOException, the
             destructors run and the exit code is that of main (R-13.136, V-13.56)
  output     the standard output cannot be written, because nobody reads it or the disk is full: print
             and Console::write end the program with exit code 2, the destructors run, and only a
             full disk is reported. Without a standard output, the text is lost and nothing else
             happens (R-13.21, R-12.9)
  text       arguments, variables and the working directory of the system that are not text arrive as
             text (R-12.8, R-13.20, R-13.107)
  children   a process does not outlive the program that started it, even if a program error ends the
             program while a thread reads from the process (R-13.68, R-16.6)
  input      a program error ends the program although another thread, or the one that runs main,
             waits for input that never comes (R-16.6)
  tls        encrypted connections with OpenSSL on the other side, with TLS 1.3 and with TLS 1.2, and
             the end of the writing direction reported as TLS demands (R-13.82, R-13.84). Windows: a
             client that trusts the authority of the server does not ask whether the computer is
             online; under load this takes longer than a server waits for the handshake (R-13.83)
  claim      four processes at once create a directory with Dir::createNew or, with the one above it,
             with Dir::create and remove it again: none of them gets an exception. Windows: while a
             deleted directory still exists because another program keeps it open, both wait for it,
             about one second at most, and only create also for the directory above (R-13.20, R-13.96)
"""

import json
import os
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from pathlib import Path

WINDOWS = sys.platform == "win32"
EXE_SUFFIX = ".exe" if WINDOWS else ""
CERTIFICATES = Path(__file__).resolve().parents[2] / "conformance" / "tls"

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

OUTPUT = """using cres.io.Console;
using cres.io.ConsoleWriter;
using cres.io.File;
using cres.io.FileWriter;
using cres.sync.Thread;

class Cleanup {
public:
    bool more;
    constructor(bool more) { this.more = more; }
    destructor() {
        if (more) {
            print("lost");
        }
        Console::error("cleaned up");
    }
}

class Fill {
public:
    static void output(bool write) {
        string line = "0123456789012345678901234567890123456789012345678901234567890123456789";
        for (i32 i = 0; i < 200000; i++) {
            if (write) {
                Console::write(line);
            } else {
                print(line);
            }
        }
        Console::error("no error");
    }
}

i32 main(string[] args) {
    string how = args[0];
    Cleanup c = new Cleanup(how != "caught");
    if (how == "print" || how == "write") {
        Fill::output(how == "write");
    }
    if (how == "thread") {
        Thread t = Thread::spawn(own () => { Fill::output(false); });
        t.join();
    }
    if (how == "fail") {
        fail("stop");
    }
    if (how == "caught") {
        ConsoleWriter w = Console::output();
        try {
            w.writeBytes("text".bytes()[0..]);
        } catch (IOException e) {
            Console::error("IOException [" + e.path + "]");
        }
        return 7;
    }
    if (how == "none") {
        FileWriter f = File::openWriter("none.txt");
        print("nowhere");
        f.writeBytes("text".bytes()[0..]);
        Console::write("nowhere");
        return 7;
    }
    print("last line");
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

INPUT = """using cres.io.Console;
using cres.sync.Thread;

class N {
public:
    string name;
    constructor(string name) {
        this.name = name;
    }
    destructor() {
        print("~" + name);
    }
}

i32 main(string[] args) {
    N m = new N("main");
    if (args[0] == "main") {
        Thread t = Thread::spawn(own () => {
            N x = new N("thread");
            Thread::sleep(500);
            fail("stop");
        });
        string? line = Console::readLine();
        print("main goes on");
    } else {
        Thread t = Thread::spawn(own () => {
            N x = new N("thread");
            string? line = Console::readLine();
            print("thread goes on");
        });
        Thread::sleep(500);
        fail("stop");
    }
    return 0;
}
"""

TLS = """using cres.io.File;
using cres.net.TcpStream;
using cres.tls.Tls;
using cres.tls.TlsConfig;
using cres.tls.TlsListener;

i32 main(string[] args) {
    if (args[0] == "server") {
        TlsListener l = TlsListener::bind("127.0.0.1", 0, TlsConfig::server(File::readText(args[1]), File::readText(args[2])));
        File::writeText("port.txt", l.localAddress().port().toString() + "\\n");
        for (i64 i = 0; i < i64::parse(args[3]); i++) {
            TcpStream s = l.accept();
            discard s.writeText("answer to " + (s.readLine() ?? "null"));
            s.shutdownWrite();
            print("server got " + s.readAll());
        }
        return 0;
    }
    TlsConfig c = TlsConfig::client();
    c.trust(File::readText(args[2]));
    TcpStream s = Tls::connect("localhost", i32::parse(args[1]), c);
    discard s.writeText("question");
    s.shutdownWrite();
    print("client got " + s.readAll());
    return 0;
}
"""


CLAIM = """using cres.io.Dir;
using cres.io.File;
using cres.sync.AtomicI64;
using cres.sync.Thread;
using cres.time.Instant;

class Ticker {
public:
    // counts until stop is no longer 0
    static own Thread start(own AtomicI64 ticks, own AtomicI64 stop) {
        return Thread::spawn(own () => {
            while (stop.load() == 0) {
                discard ticks.add(1);
                Thread::sleep(10);
            }
        });
    }
}

class Tidy {
public:
    // another process may have removed it already or put something into it
    static void remove(string path) {
        try {
            Dir::remove(path);
        } catch (IOException e) {
        }
    }
}

i32 main(string[] args) {
    string path = args[1];
    if (args[0] == "race") {
        // one process may never get the directory: another one can hold it all the time
        for (i64 i = 0; i < 4000; i++) {
            if (Dir::createNew(path)) {
                Dir::remove(path);
            }
        }
        print("done");
        return 0;
    }
    if (args[0] == "together") {
        for (i64 i = 0; i < 2000; i++) {
            Dir::create(path + "/in");
            Tidy::remove(path + "/in");
            Tidy::remove(path);
        }
        print("done");
        return 0;
    }
    AtomicI64 ticks = AtomicI64::open(0);
    AtomicI64 stop = AtomicI64::open(0);
    Thread t = Ticker::start(ticks.clone(), stop.clone());
    File::writeText("started.txt", "");
    Instant start = Instant::now();
    i64 before = ticks.load();
    string result = "";
    try {
        if (args[0] == "create") {
            Dir::create(path);
            result = Dir::exists(path) ? "created" : "missing";
        } else {
            result = Dir::createNew(path).toString();
        }
    } catch (IOException e) {
        result = "IOException [" + e.path + "]";
    }
    print(result + " " + start.elapsed().millis().toString() + " " + (ticks.load() - before).toString());
    stop.store(1);
    t.join();
    return 0;
}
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


def without_reader():
    """The writing end of a pipe nobody reads any more, before the program starts: one that writes
    only a few bytes could otherwise be faster than the end that is closed after the start."""
    reading, writing = os.pipe()
    os.close(reading)
    return os.fdopen(writing, "wb")


def check_output(command, work):
    ways = {"print": (2, []), "write": (2, []), "thread": (2, []), "late": (2, []),
            "fail": (2, ["FailError: stop"]), "caught": (7, ["IOException [stdout]"])}
    sinks = ["closed"] + (["/dev/full"] if os.path.exists("/dev/full") else [])
    for sink in sinks:
        for how, (exit_code, lines) in ways.items():
            with open(sink, "wb") if sink != "closed" else without_reader() as out:
                process = subprocess.Popen([*command, how], cwd=work, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.PIPE)
            try:
                err = process.stderr.read().decode("utf-8", "replace").replace("\r\n", "\n")
                code = process.wait(timeout=60)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                process.stderr.close()
            got = [re.sub(r"(cannot write to standard output): .+", r"\1", line) for line in err.splitlines() if not line.startswith("    at ")]
            want = [*lines, "cleaned up"] if how == "caught" else ["cleaned up", *lines]
            if exit_code == 2 and not lines and sink != "closed":
                want.append("OutputError: cannot write to standard output")
            if (code, got) != (exit_code, want):
                raise RuntimeError(f"{command} {how} with a standard output that is {sink} returned {code} and {err!r}, expected {exit_code} and {want}")
    # started without the three streams; elsewhere than on Windows also without the standard output
    # alone, whose number the first file opened would get
    if WINDOWS:
        without = subprocess.STARTUPINFO()
        without.dwFlags = subprocess.STARTF_USESTDHANDLES
        starts = [{"startupinfo": without, "creationflags": subprocess.DETACHED_PROCESS}]
    else:
        starts = [{"stderr": subprocess.DEVNULL, "preexec_fn": lambda missing=missing: [os.close(fd) for fd in missing]}
                  for missing in (range(3), [1])]
    for options in starts:
        (work / "none.txt").unlink(missing_ok=True)
        code = subprocess.run([*command, "none"], cwd=work, timeout=120, **options).returncode
        text = (work / "none.txt").read_text(encoding="utf-8")
        if (code, text) != (7, "text"):
            raise RuntimeError(f"{command} without standard streams returned {code} and wrote {text!r} to its file")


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


def check_input(command, work):
    for who, want in (("main", "~thread"), ("thread", "~main")):
        process = subprocess.Popen([*command, who], cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            # the standard input stays open, so nothing ends the wait for it
            code = process.wait(timeout=60)
            out, err = process.stdout.read().decode("utf-8", "replace").split(), process.stderr.read()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            for stream in (process.stdin, process.stdout, process.stderr):
                stream.close()
        if (code, out) != (2, [want]) or b"FailError: stop" not in err:
            raise RuntimeError(f"{command} {who} returned {code}, {out} and {err!r}, expected the program error and {want}")


def tls_versions():
    """TLS 1.3 exists on Windows from Windows 11 and Windows Server 2022."""
    if not WINDOWS or sys.getwindowsversion().build >= 20348:
        yield ssl.TLSVersion.TLSv1_3
    yield ssl.TLSVersion.TLSv1_2


def check_offline(command, process):
    """Windows: only the check against the certificates of the system loads cryptnet.dll."""
    listed = subprocess.run(["tasklist", "/fi", f"PID eq {process.pid}", "/m", "crypt*", "/fo", "csv", "/nh"],
                            capture_output=True, timeout=60).stdout.decode("ascii", "replace").lower()
    if "crypt32.dll" not in listed or "cryptnet.dll" in listed:
        raise RuntimeError(f"{command} as a client has loaded {listed.strip()!r}, expected crypt32.dll without cryptnet.dll")


def check_tls(command, work):
    versions = list(tls_versions())
    ca, certificate, key = (str(CERTIFICATES / name) for name in ("ca.pem", "localhost.pem", "localhost.key"))

    def start(*arguments):
        return subprocess.Popen([*command, *arguments], cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def finish(process, want):
        out = process.communicate(timeout=60)[0].decode("utf-8", "replace").replace("\r\n", "\n")
        if (process.returncode, out) != (0, want):
            raise RuntimeError(f"{command} with TLS returned {process.returncode} and {out!r}, expected {want!r}")

    def read_all(connection):
        # suppress_ragged_eofs=False below: an end that TLS has not reported raises an exception here
        data = b""
        while part := connection.recv(1000):
            data += part
        return data

    port, limit = work / "port.txt", time.monotonic() + 60
    port.unlink(missing_ok=True)
    process = start("server", certificate, key, str(len(versions)))
    try:
        while not (port.exists() and port.read_text().endswith("\n")) and process.poll() is None and time.monotonic() < limit:
            time.sleep(0.05)
        if process.poll() is not None:
            finish(process, "")
        for version in versions:
            context = ssl.create_default_context(cafile=ca)
            context.verify_flags &= ~ssl.VERIFY_X509_STRICT  # the test certificates name no key identifiers
            context.minimum_version = context.maximum_version = version
            with socket.create_connection(("127.0.0.1", int(port.read_text())), timeout=60) as raw:
                with context.wrap_socket(raw, server_hostname="localhost", suppress_ragged_eofs=False) as s:
                    s.sendall(b"question\nrest")
                    got = read_all(s)
                    if got != b"answer to question":
                        raise RuntimeError(f"{command} as a server answers {got!r} over {version.name}")
                    s.unwrap()
        finish(process, "server got rest\n" * len(versions))
    finally:
        process.kill()
        process.wait()
        process.stdout.close()
    for version, ask in ((v, a) for v in versions for a in (False, True)):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certificate, key)
        if ask:  # the client has no certificate and says so
            context.load_verify_locations(ca)
            context.verify_mode = ssl.CERT_OPTIONAL
        context.minimum_version = context.maximum_version = version
        with socket.create_server(("127.0.0.1", 0)) as listener:
            listener.settimeout(60)
            process = start("client", str(listener.getsockname()[1]), ca)
            try:
                raw = listener.accept()[0]
                raw.settimeout(60)
                with raw, context.wrap_socket(raw, server_side=True, suppress_ragged_eofs=False) as s:
                    got = read_all(s)
                    if got != b"question":
                        raise RuntimeError(f"{command} as a client sends {got!r} over {version.name}{' to a server that asks for a certificate' * ask}")
                    if WINDOWS and not ask:
                        check_offline(command, process)
                    s.sendall(b"answer")
                    s.unwrap()
                finish(process, "client got answer\n")
            finally:
                process.kill()
                process.wait()
                process.stdout.close()


def deleted_but_open(path):
    """Deletes a directory on Windows and returns the handle that keeps it: until it is closed, the
    name is neither taken nor free. Without POSIX semantics the deletion waits for every handle."""
    import ctypes
    from ctypes import wintypes as w
    delete, share_all, open_existing, backup_semantics, disposition_info = 0x10000, 7, 3, 0x02000000, 4
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    kernel.CreateFileW.restype = w.HANDLE
    kernel.SetFileInformationByHandle.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
    kernel.CloseHandle.argtypes = [w.HANDLE]
    handle = kernel.CreateFileW(str(path), delete, share_all, None, open_existing, backup_semantics, None)
    if handle == w.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    if not kernel.SetFileInformationByHandle(handle, disposition_info, ctypes.byref(ctypes.c_ubyte(1)), 1):
        raise ctypes.WinError(ctypes.get_last_error())
    return lambda: kernel.CloseHandle(handle)


def claim_at_once(command, work, how="race", path="lock"):
    running = [subprocess.Popen([*command, how, path], cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT) for _ in range(4)]
    got = []
    try:
        for process in running:
            out = process.communicate(timeout=300)[0].decode("utf-8", "replace").strip()
            got.append((process.returncode, out))
    finally:
        for process in running:
            process.kill()
            process.wait()
            process.stdout.close()
    if got != [(0, "done")] * 4:
        raise RuntimeError(f"{command}: four processes creating the same directory ({how}) returned {got}")


def create_at_once(command, work):
    claim_at_once(command, work, "together", "both")


def claim_deleted(command, work):
    # which directory is being deleted, how and what the program creates, whether the deletion ends
    # soon, and the result with the shortest and longest time in milliseconds
    for gone, how, path, ends, want, least, most in (
            ("soon", "createNew", "soon", True, "true", 0, 900),
            ("held", "createNew", "held", False, "IOException [held]", 900, None),
            ("above", "createNew", "above/x", False, "IOException [above/x]", 0, 900),
            ("later", "create", "later", True, "created", 0, 900),
            ("over", "create", "over/x/y", True, "created", 0, 900),
            ("kept", "create", "kept/x", False, "IOException [kept/x]", 900, None)):
        started = work / "started.txt"
        started.unlink(missing_ok=True)
        (work / gone).mkdir()
        close = deleted_but_open(work / gone)
        process = subprocess.Popen([*command, how, path], cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT)
        try:
            limit = time.monotonic() + 60
            while ends and not started.exists() and process.poll() is None and time.monotonic() < limit:
                time.sleep(0.01)
            if ends:
                time.sleep(0.1)
                close()
            out = process.communicate(timeout=60)[0].decode("utf-8", "replace").strip()
        finally:
            process.kill()
            process.wait()
            process.stdout.close()
            if not ends:
                close()
        found = re.fullmatch(re.escape(want) + r" (\d+) (\d+)", out)
        if process.returncode != 0 or not found:
            raise RuntimeError(f"{command} creating {path} while {gone} is being deleted returned {process.returncode} and {out!r}, expected {want}")
        millis, ticks = int(found[1]), int(found[2])
        if millis < least or most is not None and millis > most:
            raise RuntimeError(f"{command} creating {path} while {gone} is being deleted took {millis} ms")
        if want == "created" and not (work / path).is_dir():
            raise RuntimeError(f"{command} creating {path} while {gone} is being deleted reports success, but it is missing")
        if least and ticks < 5:
            raise RuntimeError(f"{command}: while {how} waited {millis} ms, another thread stood still ({ticks} steps)")


def check_claim(command, work):
    claim_at_once(command, work)
    create_at_once(command, work)
    if WINDOWS:
        claim_deleted(command, work)


def check_system(names, crescc, cresc):
    """names: which of cresc, cresi and native to run; cresc is left out if it has not been built."""
    checks = [("reader", READER, check_reader), ("output", OUTPUT, check_output), ("text", TEXT, check_text),
              ("children", CHILDREN, check_children), ("input", INPUT, check_input), ("claim", CLAIM, check_claim)]
    if sys.platform in ("win32", "linux"):  # elsewhere the system's library may stop at TLS 1.2
        checks.append(("tls", TLS, check_tls))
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
                work = directory / name
                work.mkdir()
                check(command, work)
                ran.append(f"{title} ({name})")
    print("Programs and the system passed: " + ", ".join(ran) + ".")
