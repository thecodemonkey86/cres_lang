"""Check the English command-line interface, the native compiler and the registry."""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WINDOWS = sys.platform == "win32"
EXE_SUFFIX = ".exe" if WINDOWS else ""
COMPILER = ROOT / "cres-compiler"
RUNTIME = COMPILER / "runtime"
STD = ROOT / "cresc" / "std"
CONFORMANCE = ROOT / "conformance"
ARGUMENTS = CONFORMANCE / "ch12_execution/runtime/l08_arguments.cres"
CONSOLE = CONFORMANCE / "ch13_standard_library/runtime/l04_console.cres"
DIVISION = CONFORMANCE / "ch04_types/runtime/l02_division_by_zero.cres"
NULL_ERROR = CONFORMANCE / "ch06_null_safety/rejected/n08_fallback_not_nullable.cres"
JSON_RUNTIME = CONFORMANCE / "ch13_standard_library/runtime"


def cresc(profile):
    return ROOT / "cresc" / "target" / profile / f"cresc{EXE_SUFFIX}"


def run(command, *, cwd=ROOT):
    result = subprocess.run(command, cwd=cwd, input="", encoding="utf-8",
                            capture_output=True, timeout=120)
    return result.returncode, result.stdout, result.stderr


def expect_output(command, exit_code, message, *, stderr=False):
    code, out, err = run(command)
    stream, other = (err, out) if stderr else (out, err)
    if code != exit_code or message not in stream or other:
        raise RuntimeError(f"{command} returned {(code, out, err)!r}, "
                           f"expected exit {exit_code} and {message!r} on "
                           f"{'stderr' if stderr else 'stdout'}")
    return code, out, err


def check_cli():
    rust = [cresc("debug")]
    compiler = [*rust, "run", COMPILER, "--"]
    expect_output([*rust, "--help"], 0, "Usage:\n  cresc check PATH")
    expect_output([*compiler, "--help"], 0, "Usage:\n  crescc tokens FILE")
    expect_output([*compiler, "diagnose", "--help"], 0, "Show this help")
    expect_output([*compiler, "tokens"], 2, "missing argument FILE", stderr=True)
    expect_output([*compiler, "project", "--unknown"], 2,
                  "unknown option --unknown", stderr=True)
    expect_output([*compiler, "tokens", "file.cres", "extra"], 2,
                  "unexpected argument extra", stderr=True)

    message = "[R-6.18] The left operand of ?? must be nullable, got string"
    expect_output([*rust, "check", NULL_ERROR], 1, f"Error {message}")
    args = ["diagnose", STD, NULL_ERROR]
    rust_diagnostic = expect_output([*rust, *args], 0, message)
    compiler_diagnostic = expect_output([*compiler, *args], 0, message)
    if rust_diagnostic != compiler_diagnostic:
        raise RuntimeError(f"Compiler diagnostics differ: {rust_diagnostic!r} "
                           f"and {compiler_diagnostic!r}")

    code, out, err = run([*compiler, "diagnose", "--timings", STD, ARGUMENTS])
    timings = r"Project loading: \d+ ms\nDeclaration checking: \d+ ms\nBody checking: \d+ ms\n"
    if code != 0 or out or not re.fullmatch(timings, err):
        raise RuntimeError(f"Unexpected timing output: {(code, out, err)!r}")
    print("English help, argument errors, compiler diagnostics, and timings passed.")
    check_live_stdio(rust[0])


def check_live_stdio(rust):
    pipes = {"stdin": subprocess.PIPE, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
    with subprocess.Popen([rust, "run", ARGUMENTS], cwd=ROOT, **pipes) as process:
        try:
            code = process.wait(timeout=15)
            result = (code, process.stdout.read(), process.stderr.read())
            if result != (0, b"0\n", b""):
                raise RuntimeError(f"Unexpected result with stdin open: {result!r}")
        finally:
            if process.poll() is None:
                process.kill()

    with ThreadPoolExecutor(1) as reader, subprocess.Popen([rust, "run", CONSOLE], cwd=ROOT, **pipes) as process:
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


def generate_c(driver, source, output, *, release=False, timeout=120):
    mode = ["--release"] if release else []
    subprocess.run([*driver, "c", *mode, STD, source, output], cwd=ROOT,
                   input=b"", check=True, timeout=timeout)


def build_native(source, executable):
    if WINDOWS:
        command = [
            "cl.exe", "/nologo", "/std:c17", "/utf-8", "/O1", "/I", RUNTIME,
            source, RUNTIME / "cres_rt.c", f"/Fe:{executable}",
            "/link", "/STACK:16777216",
        ]
    else:
        command = [
            "gcc", "-std=c17", "-D_POSIX_C_SOURCE=200809L", "-O1", "-pthread",
            "-I", RUNTIME, source, RUNTIME / "cres_rt.c", "-lm", "-ldl", "-o", executable,
        ]
    subprocess.run(command, cwd=source.parent, check=True, timeout=1200)


def check_native():
    rust = cresc("debug")
    compiler = [rust, "run", COMPILER, "--"]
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
            expected = run([rust, "run", *mode, source, "--", *args], cwd=work)
            actual = run([executable, *args], cwd=work)
            if actual != expected:
                raise RuntimeError(f"{name}: native {actual!r} differs from interpreter {expected!r}")
            code, out, err = actual
            if code != exit_code or out != stdout or not err.startswith(stderr) or (stderr == "" and err):
                raise RuntimeError(f"{name}: unexpected native result {actual!r}")
            print(f"Native {name} test passed.")


def check_bootstrap():
    driver = [cresc("release"), "run", COMPILER, "--"]
    with tempfile.TemporaryDirectory(prefix="cres-bootstrap-") as directory:
        work = Path(directory)
        outputs = []
        for stage in (1, 2, 3):
            print(f"Generating compiler stage {stage}", flush=True)
            generated = work / f"stage{stage}.c"
            generate_c(driver, COMPILER, generated, release=True, timeout=5400)
            outputs.append(generated)
            if stage < 3:
                print(f"Building compiler stage {stage}", flush=True)
                executable = work / f"stage{stage}{EXE_SUFFIX}"
                build_native(generated, executable)
                driver = [executable]

        second, third = (path.read_bytes() for path in outputs[1:])
        if second != third:
            raise RuntimeError("The second and third compiler stages generated different C code.")
        print(f"Self-hosting fixpoint verified at SHA-256 {hashlib.sha256(third).hexdigest()}.")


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
            rust = cresc("release")
            if rust.exists():
                code, out, err = run([rust, "lock", "--stdout", app])
                if code != 0 or out.encode("utf-8") != first:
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
            expect_any([*crescc, "build", "-o", work / f"app{EXE_SUFFIX}", app], 1, "the library has changed")
    finally:
        if env_backup is not None:
            os.environ["CRES_REGISTRY"] = env_backup
    print("Registry check passed: publish, withdraw, lock and checksums.")


TLS_DIR = CONFORMANCE / "tls"
REGISTRY_ENV = ("CRES_REGISTRY", "CRES_CACHE", "CRES_REGISTRY_TRUST")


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
    for profile in ("release", "debug"):
        if cresc(profile).exists():
            clients.append(("cresc", [str(cresc(profile))]))
            break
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
            if not (work / "cache-crescc" / "http___127.0.0.1_" f"{url.rsplit(':', 1)[1]}" / "acme.geo/1.1.0/cres.yaml").is_file():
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
                old = work / f"cache-{label}" / ("http___127.0.0.1_" + url.rsplit(":", 1)[1])
                new = work / f"cache-{label}" / ("http___127.0.0.1_" + url2.rsplit(":", 1)[1])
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


FMT_TREES = ["conformance", "cres-grammar/tests", "cres-compiler/src", "cresc/std"]
FMT_SYMBOLS = ["debug,windows", "release,linux", "debug,TRACE,macos"]
POSITION = re.compile(r" @\d+:\d+$|^Line \d+:\d+ | end=\d+:\d+", re.M)


def syntax_dump(crescc, symbols, path):
    """Syntax tree (or first error) without positions."""
    code, out, err = run([str(crescc), "ast", symbols, str(path)])
    return POSITION.sub("", out + err)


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
        if code != 0 or err:
            raise RuntimeError(f"crescc fmt failed: {(code, out, err)!r}")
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
        if code != 0 or out or err:
            raise RuntimeError(f"crescc fmt is not idempotent: {(code, out, err)!r}")
        # Zeilenenden, ein offener Kommentar, eine Datei mit Tab und doppelten Leerzeilen
        samples = {
            "lf.cres": b"class A {\n  i32 x;\n\n\n\tvoid f() {   }\n}\n",
            "crlf.cres": b"class A {\r\n  i32 x;\r\n}\r\n",
            "open.cres": b"class A { /* offen\n",
        }
        for name, data in samples.items():
            (work / name).write_bytes(data)
        code, out, err = run([str(crescc), "fmt", str(work / "lf.cres"), str(work / "crlf.cres")])
        if code != 0:
            raise RuntimeError(f"crescc fmt failed on the samples: {(code, out, err)!r}")
        expect = {"lf.cres": b"class A {\n    i32 x;\n\n    void f() { }\n}\n",
                  "crlf.cres": b"class A {\r\n    i32 x;\r\n}\r\n"}
        for name, data in expect.items():
            if (work / name).read_bytes() != data:
                raise RuntimeError(f"{name}: got {(work / name).read_bytes()!r}, expected {data!r}")
        code, out, err = run([str(crescc), "fmt", str(work / "open.cres")])
        if code != 1 or "unterminated block comment" not in err or (work / "open.cres").read_bytes() != samples["open.cres"]:
            raise RuntimeError(f"crescc fmt on an open comment returned {(code, out, err)!r}")
    code, out, err = run([str(crescc), "fmt", "--check", str(COMPILER / "src")])
    if code != 0 or out or err:
        raise RuntimeError(f"cres-compiler/src is not formatted: {(code, out, err)!r}")
    print(f"crescc fmt: {len(pairs)} files, {changed} changed, syntax trees and tokens unchanged, idempotent")


class LspClient:
    """A minimal client for crescc lsp: JSON-RPC with Content-Length over the pipes."""

    def __init__(self, crescc):
        import json, queue, threading
        self.json = json
        self.process = subprocess.Popen([str(crescc), "lsp", "--std", str(STD)], cwd=ROOT,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE)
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
        end = time.monotonic() + timeout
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


def file_uri(path):
    return Path(path).resolve().as_uri()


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
        # A syntax error: only that one message
        client.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": 3},
                                                 "contentChanges": [{"text": "i32 main(string[] args) {\n    i32 x = ;\n}\n"}]})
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
        code = client.process.wait(timeout=10)
        if code != 0:
            raise RuntimeError(f"crescc lsp exited with {code}")
    print(f"crescc lsp: diagnostics as diagnose, definition, hover, symbols, formatting, bad input; "
          f"cres-compiler first check {first:.2f} s, re-check {again:.2f} s (limit {limit:.2f} s, diagnose {diagnose:.2f} s)")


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


class DapClient:
    """Minimal client of the Debug Adapter Protocol for `crescc dap`."""

    def __init__(self, crescc):
        import queue
        import threading
        self.process = subprocess.Popen([str(crescc), "dap"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE)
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
        message = self.messages.get(timeout=60)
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
    print("dap: breakpoints, stepping, threads, variables and evaluation passed")


def expect_any(command, exit_code, message):
    """Exit code and a message on stdout or stderr."""
    code, out, err = run([str(c) for c in command])
    if code != exit_code or message not in out + err:
        raise RuntimeError(f"{command} returned {(code, out, err)!r}, expected exit {exit_code} and {message!r}")


if __name__ == "__main__":
    checks = {"cli": check_cli, "native": check_native, "bootstrap": check_bootstrap, "registry": None,
              "registry-net": None, "fmt": None, "lsp": None, "debug": None, "dap": None}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=checks)
    parser.add_argument("--compiler", default=str(COMPILER / "build" / f"crescc{EXE_SUFFIX}"),
                        help="crescc for the registry check")
    options = parser.parse_args()
    if options.check == "registry":
        check_registry(Path(options.compiler))
    elif options.check == "registry-net":
        check_registry_net(Path(options.compiler))
    elif options.check == "fmt":
        check_fmt(Path(options.compiler))
    elif options.check == "lsp":
        check_lsp(Path(options.compiler))
    elif options.check == "debug":
        check_debug(Path(options.compiler))
    elif options.check == "dap":
        check_dap(Path(options.compiler))
    else:
        checks[options.check]()
