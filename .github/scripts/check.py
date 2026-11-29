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


def expect_any(command, exit_code, message):
    """Exit code and a message on stdout or stderr."""
    code, out, err = run([str(c) for c in command])
    if code != exit_code or message not in out + err:
        raise RuntimeError(f"{command} returned {(code, out, err)!r}, expected exit {exit_code} and {message!r}")


if __name__ == "__main__":
    checks = {"cli": check_cli, "native": check_native, "bootstrap": check_bootstrap, "registry": None,
              "registry-net": None}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=checks)
    parser.add_argument("--compiler", default=str(COMPILER / "build" / f"crescc{EXE_SUFFIX}"),
                        help="crescc for the registry check")
    options = parser.parse_args()
    if options.check == "registry":
        check_registry(Path(options.compiler))
    elif options.check == "registry-net":
        check_registry_net(Path(options.compiler))
    else:
        checks[options.check]()
