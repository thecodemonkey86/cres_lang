"""Compare native programs with crescc run --interp in debug and release mode.

    python cres-compiler/compare_c.py [-v] [--gcc] [--fr N] [--only-fr] [-j N] [--nospec]
                                     [--exe CRESCC] [--cflags FLAGS] [PATTERN ...]
    python cres-compiler/compare_c.py --interp [--check-invariants] [-v] [--fr N] [--only-fr]
                                     [-j N] [--exe CRESCC] [PATTERN ...]

With --interp nothing is compiled: `crescc run --interp` runs against `cresc run` of the
Rust implementation (cresc/target/debug/cresc), the independent cross-check; with
--check-invariants both check the invariants.

With --nospec the C code is generated without versions of generic code per instantiation
(CRES_GEN_NOSPEC=1, M34), the cross-check of the specialization.

Cases run in N threads (-j, default: number of processors, at most 16); cases whose result
depends on time run afterwards one at a time.

Runtime tests use the arguments and input from their headers. For C interop tests
with native libraries, run crescc test first to build the libraries.
"""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_EXE = HERE / "build" / ("crescc.exe" if sys.platform == "win32" else "crescc")
CRESC = ROOT / "cresc" / "target" / "debug" / ("cresc.exe" if sys.platform == "win32" else "cresc")
STD = ROOT / "cresc" / "std"
RUNTIME = HERE / "runtime"
# Umgebung für das Erzeugen des C-Codes; --nospec setzt darin CRES_GEN_NOSPEC
GEN_ENV = None
VCVARS = r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"
GCC = r"C:\Qt\Tools\mingw1310_64\bin\gcc.exe"


def header_of(path):
    if path.is_dir():
        return path / "cres.yaml"
    return path


def unquote(s):
    s = s.strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            out.append({"n": "\n", "t": "\t"}.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def runtime_header(path):
    text = header_of(path).read_text(encoding="utf-8", errors="replace")
    modes = []
    args = []
    stdin = ""
    build_error = set()
    for line in text.splitlines()[:12]:
        l = line.strip().lstrip("/").lstrip("#").strip()
        if l.startswith("Erwartet (debug):"):
            modes.append("debug")
        elif l.startswith("Erwartet (release):"):
            modes.append("release")
            if "Fehler beim Bauen" in l:
                build_error.add("release")
        elif l.startswith("Erwartet:"):
            modes += ["debug", "release"]
        elif l.startswith("Argumente:"):
            args = l[len("Argumente:"):].split()
        elif l.startswith("Eingabe:"):
            stdin = unquote(l[len("Eingabe:"):])
    return sorted(set(modes)), args, stdin, build_error


def native_libs(path):
    """C-Bibliotheken eines Tests aus Kapitel 15: (Ordner, Namen) aus KAPITEL/native/build,
    gebaut von `crescc test`. Gebunden wird nur im Releasemodus (R-15.12)."""
    if not path.is_dir():
        return None, []
    build = path.parent.parent / "native" / "build"
    if not (path.parent.parent / "native").is_dir():
        return None, []
    if not build.is_dir():
        raise SystemExit(f"{build} fehlt: zuerst `crescc test` laufen lassen")
    names = sorted(f.stem for f in (path.parent.parent / "native").glob("*.c"))
    return build, names


def run_in_fresh_dir(cmd, stdin):
    work = tempfile.mkdtemp(prefix="cresc-c-")
    try:
        p = subprocess.run(cmd, cwd=work, input=stdin.encode("utf-8"), capture_output=True, timeout=120)
        return p.stdout.decode("utf-8", errors="replace"), p.stderr.decode("utf-8", errors="replace"), p.returncode
    except subprocess.TimeoutExpired:
        return "", "Zeitüberschreitung (120 s)", -1
    finally:
        shutil.rmtree(work, ignore_errors=True)


class Compiler:
    def __init__(self, use_gcc, build, cflags=""):
        self.gcc = use_gcc
        self.cflags = cflags
        self.build = build
        self.rt_obj = None

    def prepare(self):
        """Übersetzt die C-Laufzeit einmal für alle Fälle (nur MSVC)."""
        if self.gcc or self.rt_obj is not None:
            return
        rt_obj = self.build / "cres_rt.obj"
        bat = self.build / "rt.bat"
        bat.write_text(f'@echo off\ncall "{VCVARS}" >nul\ncl /nologo /std:c17 /O2 /W3 {self.cflags} /c /I "{RUNTIME}" "{RUNTIME / "cres_rt.c"}" /Fo:"{rt_obj}"\n', encoding="cp1252")
        p = subprocess.run(["cmd", "/c", str(bat)], capture_output=True)
        if p.returncode != 0:
            raise SystemExit("Could not compile the C runtime:\n" + (p.stdout + p.stderr).decode("cp1252", errors="replace"))
        self.rt_obj = rt_obj

    def compile(self, c_file, exe, lib_dir=None, libs=()):
        if lib_dir is not None:
            for name in libs:
                shutil.copyfile(lib_dir / (name + ".dll"), exe.parent / (name + ".dll"))
        if self.gcc:
            linked = [f"-L{lib_dir}"] + [f"-l{n}" for n in libs] if lib_dir is not None else []
            cmd = [GCC, "-std=c17", "-O1", "-w", *self.cflags.split(), "-I", str(RUNTIME), str(c_file), str(RUNTIME / "cres_rt.c"), "-o", str(exe), *linked, "-lm", "-lwinmm", "-lws2_32", "-lsecur32", "-lcrypt32", "-lncrypt", "-Wl,--stack,16777216"]
            p = subprocess.run(cmd, capture_output=True)
            return p.returncode == 0, (p.stdout + p.stderr).decode("utf-8", errors="replace")
        self.prepare()
        obj = exe.with_suffix(".obj")
        linked = "".join(f' "{n}.lib"' for n in libs)
        if lib_dir is not None:
            linked = f' /LIBPATH:"{lib_dir}"' + linked
        bat = exe.parent / "cc.bat"
        bat.write_text(f'@echo off\ncall "{VCVARS}" >nul\ncl /nologo /std:c17 /O1 /W1 /wd4101 /wd4102 {self.cflags} /I "{RUNTIME}" "{c_file}" "{self.rt_obj}" /Fo:"{obj}" /Fe:"{exe}" /link /STACK:16777216{linked}\n', encoding="cp1252")
        p = subprocess.run(["cmd", "/c", str(bat)], capture_output=True)
        return p.returncode == 0, (p.stdout + p.stderr).decode("cp1252", errors="replace")


def cases(patterns):
    out = []
    for d in sorted((ROOT / "conformance").glob("*/runtime/*")):
        out.append(d)
    extra = HERE / "tests_c"
    if extra.is_dir():
        out += sorted(p for p in extra.iterdir() if p.suffix == ".cres" or p.is_dir())
    if patterns:
        out = [p for p in out if any(m in str(p).replace("\\", "/") for m in patterns)]
    return out


def fr_programs(compiler, tmp, count):
    """Übersetzte FCres-Programme als Dateien, die crescc annimmt."""
    sys.path.insert(0, str(ROOT / "fr-model"))
    from fcres import ParseError, parse
    from fcres.gen import generate
    from fcres.to_cres import Untranslatable, translate
    progs = []
    for path in sorted((ROOT / "fr-model" / "tests").glob("*/*.fr")):
        try:
            progs.append(parse(path.read_text(encoding="utf-8")))
        except ParseError:
            continue
    for seed in range(count):
        progs.append(generate(seed))
    out = []
    for prog in progs:
        try:
            text, _ = translate(prog)
        except Untranslatable:
            continue
        f = tmp / f"fr_{len(out)}.cres"
        f.write_bytes(text.encode("utf-8"))
        p = subprocess.run([compiler, "diagnose", str(STD), str(f)], capture_output=True, input=b"", check=True)
        if not any(line.startswith(b"error ") for line in p.stdout.splitlines()):
            out.append(f)
        else:
            f.unlink()
    return out


def builds_c_sources(path):
    """Hat das Projekt eine C-Bibliothek mit sources in nativeLibraries (R-15.20)?"""
    yaml = path / "cres.yaml"
    if not path.is_dir() or not yaml.is_file():
        return False
    text = yaml.read_text(encoding="utf-8", errors="replace")
    at = text.find("\nnativeLibraries:")
    return at >= 0 and "sources:" in text[at:]


def alone(path):
    """Zeitabhängige Tests (Zeitgrenzen, Warten, Dauern) laufen nach den anderen allein, damit
    die Last paralleler Läufe ihr Ergebnis nicht verfälscht."""
    files = [path] if path.is_file() else [f for f in path.rglob("*") if f.is_file()]
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        if any(w in text for w in ALONE_WORDS):
            return True
    return False


ALONE_WORDS = ("Duration", "sleep", "Within", "Instant", "timeout", "Höchstdauer")


def stack_overflow_text(stderr):
    """Die Meldung eines Stapelüberlaufs ohne ihren Text: Der Interpreter und der Debugmodus
    zählen Aufrufe, der erzeugte Code im Releasemodus misst den Stapel (M31); R-12.10 legt nur
    den Namen des Fehlers fest."""
    return "\n".join("StackOverflowError" if line.startswith("StackOverflowError: ") else line
                     for line in stderr.split("\n"))


def compare_one(path, mode, compiler, comp, check, interp, build, verbose):
    """Vergleicht einen Fall in einem Modus; (gleich?, Zeilen der Ausgabe) oder None, wenn der
    Fall in diesem Modus entfällt."""
    modes, args, stdin, build_error = runtime_header(path)
    lib_dir, libs = native_libs(path)
    try:
        rel = path.relative_to(ROOT).as_posix()
    except ValueError:
        rel = "FCres " + path.name
    flag = ["--release"] if mode == "release" else []
    lines = []
    if interp:
        if mode in build_error:
            return None
        got = run_in_fresh_dir([compiler, "run", "--interp"] + flag + check + [str(path.resolve()), "--"] + args, stdin)
        want = run_in_fresh_dir([str(CRESC), "run"] + flag + check + [str(path.resolve()), "--"] + args, stdin)
        got = (got[0].replace("\r\n", "\n"), got[1].replace("\r\n", "\n"), got[2])
        want = (want[0].replace("\r\n", "\n"), want[1].replace("\r\n", "\n"), want[2])
        if got == want:
            if verbose:
                lines.append(f"match {rel} ({mode})")
            return True, lines
        lines.append(f"MISMATCH {rel} ({mode})")
        for name, a, b in (("stdout", got[0], want[0]), ("stderr", got[1], want[1]), ("exit code", str(got[2]), str(want[2]))):
            if a != b:
                lines.append(f"  {name}:\n    crescc: {a[:600]!r}\n    cresc:  {b[:600]!r}")
        return False, lines
    # jeder Fall in einem eigenen Ordner, damit parallele Läufe sich nicht stören
    own = pathlib.Path(tempfile.mkdtemp(prefix="case-", dir=build))
    try:
        c_file = own / "prog.c"
        exe = own / "prog.exe"
        if builds_c_sources(path):
            # M35 (R-15.20): Die C-Quellen des Projekts baut nur crescc build mit; dafür muss der
            # C-Compiler im Suchpfad stehen.
            built = subprocess.run([compiler, "build"] + flag + ["-o", str(exe), str(path.resolve())], capture_output=True, timeout=3600, input=b"", env=GEN_ENV)
            ok, msg = built.returncode == 0, (built.stdout + built.stderr).decode("utf-8", "replace")
        else:
            gen = subprocess.run([compiler, "c"] + flag + [str(STD), str(path.resolve()), str(c_file)], capture_output=True, timeout=3600, input=b"", env=GEN_ENV)
            if gen.returncode != 0 or not c_file.exists():
                lines.append(f"MISMATCH {rel} ({mode}): C code generation failed\n{gen.stdout.decode('utf-8', 'replace')}{gen.stderr.decode('utf-8', 'replace')}")
                return False, lines
            if mode == "release" and lib_dir is not None:
                ok, msg = comp.compile(c_file, exe, lib_dir, libs)
            else:
                ok, msg = comp.compile(c_file, exe)
        if mode in build_error:
            # R-15.12: das Programm darf sich in diesem Modus nicht bauen lassen
            if ok:
                lines.append(f"MISMATCH {rel} ({mode}): expected a build error")
                return False, lines
            if verbose:
                lines.append(f"match {rel} ({mode}): build error")
            return True, lines
        if not ok:
            lines.append(f"MISMATCH {rel} ({mode}): C compilation failed\n{msg[:3000]}")
            return False, lines
        got = run_in_fresh_dir([str(exe)] + args, stdin)
        want = run_in_fresh_dir([compiler, "run", "--interp"] + flag + [str(path.resolve()), "--"] + args, stdin)
        got = (got[0], stack_overflow_text(got[1]), got[2])
        want = (want[0], stack_overflow_text(want[1]), want[2])
        if got == want:
            if verbose:
                lines.append(f"match {rel} ({mode})")
            return True, lines
        lines.append(f"MISMATCH {rel} ({mode})")
        for name, a, b in (("stdout", got[0], want[0]), ("stderr", got[1], want[1]), ("exit code", str(got[2]), str(want[2]))):
            if a != b:
                lines.append(f"  {name}:\n    C:      {a[:600]!r}\n    Interp: {b[:600]!r}")
        return False, lines
    finally:
        shutil.rmtree(own, ignore_errors=True)


def main():
    verbose = "-v" in sys.argv
    use_gcc = "--gcc" in sys.argv
    fr_count = 0
    argv = sys.argv[1:]
    if "--fr" in argv:
        k = argv.index("--fr")
        fr_count = int(argv[k + 1])
        del argv[k:k + 2]
    compiler = str(DEFAULT_EXE)
    if "--exe" in argv:
        k = argv.index("--exe")
        compiler = str(pathlib.Path(argv[k + 1]).resolve())
        del argv[k:k + 2]
    cflags = ""
    if "--cflags" in argv:
        k = argv.index("--cflags")
        cflags = argv[k + 1]
        del argv[k:k + 2]
    jobs = min(os.cpu_count() or 4, 16)
    if "-j" in argv:
        k = argv.index("-j")
        jobs = max(1, int(argv[k + 1]))
        del argv[k:k + 2]
    interp = "--interp" in argv
    if "--nospec" in argv:
        global GEN_ENV
        GEN_ENV = dict(os.environ)
        GEN_ENV["CRES_GEN_NOSPEC"] = "1"
    check = ["--check-invariants"] if "--check-invariants" in argv else []
    if check and not interp:
        raise SystemExit("--check-invariants needs --interp")
    if interp and not CRESC.is_file():
        raise SystemExit(f"{CRESC} was not found. Run cargo build in cresc/ first.")
    if not pathlib.Path(compiler).is_file():
        raise SystemExit(f"{compiler} was not found. Build crescc with the bootstrap script first.")
    patterns = [a for a in argv if not a.startswith("-")]
    build = pathlib.Path(tempfile.mkdtemp(prefix="cresc-c-build-"))
    comp = Compiler(use_gcc, build, cflags)
    same = diff = 0
    only_fr = "--only-fr" in argv or "--nur-fr" in argv
    todo = [] if only_fr else cases(patterns)
    if fr_count or only_fr:
        frdir = build / "fr"
        frdir.mkdir()
        todo += fr_programs(compiler, frdir, fr_count)
    try:
        if not interp:
            comp.prepare()
        parallel = []
        serial = []
        for path in todo:
            modes = runtime_header(path)[0] or ["debug", "release"]
            for mode in modes:
                (serial if alone(path) else parallel).append((path, mode))

        def report(result):
            nonlocal same, diff
            if result is None:
                return
            ok, lines = result
            if ok:
                same += 1
            else:
                diff += 1
            for line in lines:
                print(line, flush=True)

        with ThreadPoolExecutor(jobs) as pool:
            futures = [pool.submit(compare_one, p, m, compiler, comp, check, interp, build, verbose) for p, m in parallel]
            for f in futures:
                report(f.result())
        for p, m in serial:
            report(compare_one(p, m, compiler, comp, check, interp, build, verbose))
    finally:
        shutil.rmtree(build, ignore_errors=True)
    print(f"c: {same} matched, {diff} mismatched")
    return 0 if diff == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
