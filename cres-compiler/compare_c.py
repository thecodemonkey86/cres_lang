"""Compare native programs with crescc run --interp in debug and release mode.

    python cres-compiler/compare_c.py [-v] [--gcc] [--fr N] [--only-fr] [-j N] [--nospec]
                                     [--nocompact] [--exe CRESCC] [--cflags FLAGS]
                                     [--sanitize KIND] [--skip PATTERN] [--part K/N] [PATTERN ...]
    python cres-compiler/compare_c.py --interp [--check-invariants] [-v] [--fr N] [--only-fr]
                                     [-j N] [--exe CRESCC] [PATTERN ...]

With --interp nothing is compiled: `crescc run --interp` runs against `cresc run` of the
Rust implementation (cresc/target/debug/cresc), the independent cross-check; with
--check-invariants both check the invariants.

With --nospec the C code is generated without versions of generic code per instantiation
(CRES_GEN_NOSPEC=1, M34), the cross-check of the specialization. With --nocompact every field
stays a tagged value in the object and loops call cursor methods the general way
(CRES_GEN_NOCOMPACT=1, M48), the cross-check of the compact objects.

With --sanitize KIND (M52, T-8.7) the program and the runtime are built with the sanitizers KIND
(address, undefined, address,undefined or thread; with cl only address), as with
CRES_SANITIZE=KIND. A sanitizer stops the program with exit code 99; its report is shown. FCres
programs run without the leak check (they may build cycles of shared, which leak by R-12.11), and
the warning of AddressSanitizer about a program error ending the program deep in the stack is
removed from stderr. Under
Windows the native programs are built with cl (or with MinGW gcc after --gcc), elsewhere with cc.

--cflags FLAGS are passed on to the C compiler, such as the check switches of the runtime:
-DCRES_NATCHECK (freed blocks are overwritten and held back, forms of compact values are checked),
-DCRES_TEMPCHECK (every function ends with as many temporaries as it began with) and
-DCRES_BIGSLICE (every range has the form that vectors with 2^31 elements and more need).

With --same EXE only the programs run whose C code differs from what the crescc at EXE generates;
the others count as matched (unchanged.py, for faults.py).

Cases run in N threads (-j, default: number of processors, at most 16); cases whose result
depends on time run afterwards one at a time, but are built in N threads as well (M70). --skip PATTERN (also several times) leaves out the
runtime tests whose path contains PATTERN, such as a known difference in the CI. --part K/N keeps
only those whose number leaves the remainder K - 1 when divided by N (M70: chapter 13 in two jobs).

FCres programs (--fr N: the handwritten ones in fr-model/tests and N random programs; only
those crescc accepts) are first run in the FCres model (fr-model/fcres/interp.py) and put in a
class:

  ends          the model ends normally; C and the interpreter must also print what the
                model prints, in both modes (the model is a third oracle)
  BorrowError   the model ends with BorrowError; both must end with exit code 2 and
                BorrowError and match each other. The model stops at the BorrowError,
                Cres then cleans up, and destructors may recurse beyond the guaranteed
                depth while doing so: then StackOverflowError is accepted as well, and
                native code in release mode is compared as in the next class
  deeper than   the model goes beyond the 10,000 nested calls that R-12.10 guarantees; the
  10000 calls   depth of the overflow is left to the implementation, and the output before
                the StackOverflowError and during cleanup depends on it. The interpreters and
                native code in debug mode all count calls up to the same limit and are
                compared in full; native code in release mode measures the stack (M31), so
                there only exit code 2 and StackOverflowError are compared
  out of fuel   the model runs out of steps; compared as before
  model error   the model gets stuck or breaks an invariant: reported as a finding

-v names the class of every program; the counts per class are printed at the end. A program
that ends after more than 1,000 nested calls is reported with NOTE.

Runtime tests use the arguments and input from their headers. For C interop tests
with native libraries, run crescc test first to build the libraries.
"""

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import unchanged  # noqa: E402

ROOT = HERE.parent
DEFAULT_EXE = HERE / "build" / ("crescc.exe" if sys.platform == "win32" else "crescc")
CRESC = ROOT / "cresc" / "target" / "debug" / ("cresc.exe" if sys.platform == "win32" else "cresc")
STD = ROOT / "cresc" / "std"
RUNTIME = HERE / "runtime"
# Umgebung für das Erzeugen des C-Codes; --nospec setzt darin CRES_GEN_NOSPEC
GEN_ENV = None
# --same EXE: unchanged.Unchanged, sonst None
SAME = None
VCVARS = r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat"
WIN = sys.platform == "win32"
GCC = r"C:\Qt\Tools\mingw1310_64\bin\gcc.exe" if WIN else "cc"
# M52: --sanitize KIND; die Schalter wie in Toolchain.cres (T-8.7)
SANITIZE = ""


def sanitize_flags(msvc):
    if not SANITIZE:
        return []
    if msvc:
        return ["/fsanitize=address", "/Z7", "/DCRES_SANITIZE"]
    flags = [f"-fsanitize={SANITIZE}", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer", "-g", "-DCRES_SANITIZE"]
    if "address" in SANITIZE:
        flags.append("-fno-sanitize-address-use-after-scope")
    return flags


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
    """C-Bibliotheken eines Tests aus Kapitel 15: (Ordner, Namen) aus KAPITEL/native/build.
    `crescc test` baut sie; fehlt der Ordner, baut dieses Skript sie wie Toolchain.sharedLib.
    Gebunden wird nur im Releasemodus (R-15.12)."""
    if not path.is_dir():
        return None, []
    native = path.parent.parent / "native"
    build = native / "build"
    if not native.is_dir():
        return None, []
    sources = sorted(native.glob("*.c"))
    if not build.is_dir():
        build_native_libs(sources, build)
    return build, [f.stem for f in sources]


def build_native_libs(sources, build):
    """Wie Toolchain.sharedLib in crescc: NAME.dll mit NAME.lib unter Windows (cl), sonst
    libNAME.so (cc); ohne Sanitizer, wie unter crescc test"""
    build = build.resolve()
    build.mkdir(parents=True, exist_ok=True)
    for src in (s.resolve() for s in sources):
        if WIN:
            cmd = ["cl", "/nologo", "/LD", "/O2", "/std:c17", "/utf-8", str(src),
                   "/Fe" + str(build / (src.stem + ".dll")), "/Fo" + str(build) + "\\"]
        else:
            cmd = [os.environ.get("CC") or "cc", "-std=c17", "-O2", "-shared", "-fPIC", "-pthread", str(src),
                   "-o", str(build / ("lib" + src.stem + (".dylib" if sys.platform == "darwin" else ".so")))]
        p = subprocess.run(cmd, cwd=build, capture_output=True, text=True)
        if p.returncode != 0:
            shutil.rmtree(build, ignore_errors=True)
            tool_error(f"C-Testbibliothek {src.name} nicht gebaut: {p.stdout}{p.stderr}")


def run_in_fresh_dir(cmd, stdin, env=None):
    work = tempfile.mkdtemp(prefix="cresc-c-")
    try:
        p = subprocess.run(cmd, cwd=work, input=stdin.encode("utf-8"), capture_output=True, timeout=120, env=env)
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

    def gcc_flags(self):
        if WIN:
            return ["-std=c17", "-O1", "-ffp-contract=off", "-w", *self.cflags.split(), *sanitize_flags(False), "-I", str(RUNTIME)]
        return ["-std=c17", "-O1", "-ffp-contract=off", "-w", "-D_POSIX_C_SOURCE=200809L", "-pthread", *self.cflags.split(),
                *sanitize_flags(False), "-I", str(RUNTIME)]

    def prepare(self):
        """Übersetzt die C-Laufzeit einmal für alle Fälle."""
        if self.rt_obj is not None:
            return
        if self.gcc:
            rt_obj = self.build / "cres_rt.o"
            p = subprocess.run([GCC, *self.gcc_flags(), "-c", str(RUNTIME / "cres_rt.c"), "-o", str(rt_obj)], capture_output=True)
            if p.returncode != 0:
                tool_error("Could not compile the C runtime:\n" + (p.stdout + p.stderr).decode("utf-8", errors="replace"))
            self.rt_obj = rt_obj
            return
        rt_obj = self.build / "cres_rt.obj"
        bat = self.build / "rt.bat"
        san = " ".join(sanitize_flags(True))
        bat.write_text(f'@echo off\ncall "{VCVARS}" >nul\ncl /nologo /std:c17 /O2 /W3 {self.cflags} {san} /c /I "{RUNTIME}" "{RUNTIME / "cres_rt.c"}" /Fo:"{rt_obj}"\n', encoding="cp1252")
        p = subprocess.run(["cmd", "/c", str(bat)], capture_output=True)
        if p.returncode != 0:
            tool_error("Could not compile the C runtime:\n" + (p.stdout + p.stderr).decode("cp1252", errors="replace"))
        self.rt_obj = rt_obj

    def compile(self, c_file, exe, lib_dir=None, libs=()):
        if lib_dir is not None and WIN:
            for name in libs:
                shutil.copyfile(lib_dir / (name + ".dll"), exe.parent / (name + ".dll"))
        if self.gcc:
            # die Laufzeit einmal übersetzt (prepare), hier nur gebunden
            self.prepare()
            linked = [f"-L{lib_dir}"] + [f"-l{n}" for n in libs] if lib_dir is not None else []
            if WIN:
                system = ["-lm", "-lwinmm", "-lws2_32", "-lsecur32", "-lcrypt32", "-lncrypt", "-Wl,--stack,16777216"]
            else:
                if lib_dir is not None:
                    linked.append(f"-Wl,-rpath,{lib_dir}")
                system = ["-lm", "-ldl"]
            cmd = [GCC, *self.gcc_flags(), str(c_file), str(self.rt_obj), "-o", str(exe), *linked, *system]
            p = subprocess.run(cmd, capture_output=True)
            return p.returncode == 0, (p.stdout + p.stderr).decode("utf-8", errors="replace")
        self.prepare()
        obj = exe.with_suffix(".obj")
        linked = "".join(f' "{n}.lib"' for n in libs)
        if lib_dir is not None:
            linked = f' /LIBPATH:"{lib_dir}"' + linked
        bat = exe.parent / "cc.bat"
        san = " ".join(sanitize_flags(True))
        dbg = " /DEBUG" if SANITIZE else ""
        bat.write_text(f'@echo off\ncall "{VCVARS}" >nul\ncl /nologo /std:c17 /O1 /W1 /wd4101 /wd4102 {self.cflags} {san} /I "{RUNTIME}" "{c_file}" "{self.rt_obj}" /Fo:"{obj}" /Fe:"{exe}" /link /STACK:16777216{dbg}{linked}\n', encoding="cp1252")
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


def fr_programs(compiler, tmp, count, jobs, verbose):
    """Übersetzte FCres-Programme als Dateien, die crescc annimmt, mit ihrer Klasse im Modell:
    {Pfad: (Klasse, Ausgabe oder Meldung, Tiefe)}."""
    sys.path.insert(0, str(ROOT / "fr-model"))
    from fcres import ParseError, parse
    from fcres.to_cres import Untranslatable, translate
    origins = []
    for path in sorted((ROOT / "fr-model" / "tests").glob("*/*.fr")):
        try:
            parse(path.read_text(encoding="utf-8"))
        except ParseError:
            continue
        origins.append(("file", str(path)))
    origins += [("seed", seed) for seed in range(count)]
    out = []
    for origin in origins:
        try:
            text, _ = translate(fr_program(origin))
        except Untranslatable:
            continue
        f = tmp / f"fr_{fr_name(origin)}.cres"
        f.write_bytes(text.encode("utf-8"))
        p = subprocess.run([compiler, "diagnose", str(STD), str(f)], capture_output=True, input=b"", check=True)
        if not any(line.startswith(b"error ") for line in p.stdout.splitlines()):
            out.append((f, origin))
        else:
            f.unlink()
    with ProcessPoolExecutor(jobs) as pool:
        classes = list(pool.map(fr_classify, [o for _, o in out]))
    result = {}
    for (f, origin), c in zip(out, classes):
        result[f] = c
        if verbose:
            print(f"class FCres {f.name}: {FR_LABEL[c[0]]} (depth {c[2]})", flush=True)
    return result


# M42: Einordnung der FCres-Programme im Modell. R-12.10 garantiert 10.000 verschachtelte
# Aufrufe und überlässt die Tiefe des Überlaufs der Implementierung: cresi, cresc und der
# Debugmodus zählen bis 12.000, nativer Code im Releasemodus misst den Stapel (M31). Was vor
# dem StackOverflowError ausgegeben wird, hängt von dieser Tiefe ab.
FR_DEPTH = 10000
FR_FUEL = 1_000_000
# endende Programme bleiben weit darunter; eines über dieser Tiefe wird eigens gemeldet
FR_NEAR = 1000
FR_STACK = 200 * 1024 * 1024
FR_LABEL = {
    "ends": "ends",
    "borrow": "BorrowError",
    "deep": f"deeper than {FR_DEPTH} calls",
    "fuel": "out of fuel",
    "model": "model error",
}


def fr_name(origin):
    kind, ident = origin
    if kind == "seed":
        return f"seed{ident}"
    path = pathlib.Path(ident)
    return f"{path.parent.name}_{path.stem}"


def fr_program(origin):
    sys.path.insert(0, str(ROOT / "fr-model"))
    from fcres import parse
    from fcres.gen import generate
    kind, ident = origin
    if kind == "seed":
        return generate(ident)
    return parse(pathlib.Path(ident).read_text(encoding="utf-8"))


def fr_run_model(origin):
    sys.path.insert(0, str(ROOT / "fr-model"))
    from fcres import BorrowError, Checker, InvariantViolation, Interp, OutOfFuel, Stuck, TooDeep
    from fcres.to_cres import translate
    prog = fr_program(origin)
    translate(prog)          # verglichen wird die Normalform, wie in fr-model/compare.py
    it = Interp(prog, fuel=FR_FUEL, checker=Checker(prog), max_depth=FR_DEPTH)
    try:
        it.run()
        return "ends", [str(x) for x in it.out], it.deepest
    except BorrowError:
        return "borrow", None, it.deepest
    except TooDeep:
        return "deep", None, it.deepest
    except OutOfFuel:
        return "fuel", None, it.deepest
    except (Stuck, InvariantViolation, RecursionError) as exc:
        return "model", f"{type(exc).__name__}: {exc}", it.deepest


def fr_classify(origin):
    """Klasse eines FCres-Programms (läuft in einem eigenen Prozess): das Modell in einem
    Thread mit großem Stapel und hoher Rekursionsgrenze, damit es 10.000 Aufrufe tief kommt."""
    result = []

    def work():
        try:
            result.append(fr_run_model(origin))
        except Exception as exc:
            result.append(("model", f"{type(exc).__name__}: {exc}", 0))

    sys.setrecursionlimit(1_000_000)
    old = threading.stack_size(FR_STACK)
    try:
        t = threading.Thread(target=work)
        t.start()
        t.join()
    finally:
        threading.stack_size(old)
    return result[0]


def fr_problems(fr, res):
    """Abweichungen eines Laufs (stdout, stderr, Exit-Code) vom Modell."""
    kind, value, _ = fr
    if kind == "ends":
        if res[2] != 0 or res[0].split() != value:
            return [f"  model:\n    expected output {' '.join(value)!r} and exit code 0"]
    elif kind == "borrow":
        # Das Modell endet am BorrowError; Cres räumt danach auf, und die Destruktoren können
        # dabei über die garantierte Tiefe hinaus rekursieren (seed118, seed376).
        if res[2] != 2 or ("BorrowError" not in res[1] and "StackOverflowError" not in res[1]):
            return ["  model:\n    expected exit code 2 and BorrowError (or StackOverflowError while cleaning up)"]
    return []


def builds_c_sources(path):
    """Hat das Projekt oder eine Bibliothek darunter (libs/, registry/) eine C- oder C++-Bibliothek
    mit sources in nativeLibraries (R-15.20, R-15.30)?"""
    if not path.is_dir():
        return False
    for yaml in path.rglob("cres.yaml"):
        text = yaml.read_text(encoding="utf-8", errors="replace")
        at = text.find("\nnativeLibraries:")
        if at >= 0 and "sources:" in text[at:]:
            return True
    return False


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


# M52: Beendet ein Programmfehler das Programm tief im Stapel (abort_now, _exit), meldet
# AddressSanitizer nur, dass er den Stapel nicht abräumt; kein Befund
ASAN_NO_RETURN = re.compile(r"==\d+==WARNING: ASan is ignoring requested __asan_handle_no_return[^\n]*\n"
                            r"False positive error reports may follow\n"
                            r"For details see https://github.com/google/sanitizers/issues/189\n")


def sanitizer_env(fr):
    """Umgebung des nativen Programms: FCres-Programme dürfen Zyklen aus shared anlegen, die nach
    R-12.11 lecken; für sie prüft LeakSanitizer nicht (die Konformitätstests prüfen Lecks)."""
    if not SANITIZE or fr is None:
        return None
    env = dict(os.environ)
    env["ASAN_OPTIONS"] = (env.get("ASAN_OPTIONS", "") + ":detect_leaks=0").lstrip(":")
    return env


WARNING = re.compile(r"^(?:warning .+?:\d+:\d+ |.+?:\d+:\d+: Warning )\[[^\]\r\n]+\] .*\n", re.M)


def without_warnings(stderr):
    """Die Fehlerausgabe von `run` ohne die Warnungen des Übersetzers (R-8.1): cresc schreibt sie in
    seiner eigenen Form, ein fertiges Programm gar nicht."""
    return WARNING.sub("", stderr)


def stack_overflow_text(stderr):
    """Die Meldung eines Stapelüberlaufs ohne ihren Text: Der Interpreter und der Debugmodus
    zählen Aufrufe, der erzeugte Code im Releasemodus misst den Stapel (M31); R-12.10 legt nur
    den Namen des Fehlers fest."""
    return "\n".join("StackOverflowError" if line.startswith("StackOverflowError: ") else line
                     for line in stderr.split("\n"))


# M70: Der Ursprung der Uhr ist offen (R-13.47), also auch der Wert, mit dem eine Rechnung überläuft
CLOCK = re.compile(r"(?<=OverflowError: Overflow: )-?\d+(?= is outside the range of i64\n    at Instant\.)")
# R-13.95: cresi bietet nicht jede Methode von Native und endet schon an ihrem Aufruf. Nativer Code läuft weiter; die Tests
# dazu sind so geschrieben, dass beide gleich viel ausgeben und mit demselben Exit-Code enden.
NOT_OFFERED = re.compile(r"NativeError: Native\.\w+ is only available in crescc\n")


def without_open_text(got, want):
    """got (nativer Code oder crescc) und want ohne das, was die Spezifikation an der Fehlerausgabe offenlässt"""
    got, want = ((x[0], CLOCK.sub("N", x[1]), x[2]) for x in (got, want))
    if NOT_OFFERED.match(want[1]):
        return (got[0], "", got[2]), (want[0], "", want[2])
    return got, want


def compare_one(*args):
    """Vergleicht einen Fall in einem Modus; (gleich?, Zeilen der Ausgabe) oder None, wenn der
    Fall in diesem Modus entfällt."""
    return finish(compare_steps(*args))


def finish(steps):
    while True:
        try:
            next(steps)
        except StopIteration as end:
            return end.value


def start(steps):
    """Baut einen Fall; (True, None), wenn er noch laufen muss, sonst (False, Ergebnis)"""
    try:
        next(steps)
    except StopIteration as end:
        return False, end.value
    return True, None


def compare_steps(path, mode, compiler, comp, check, interp, build, verbose, fr=None):
    """Die Schritte von compare_one: hält an, wenn gebaut ist, bevor die Programme laufen. fr ist die
    Klasse eines FCres-Programms im Modell."""
    modes, args, stdin, build_error = runtime_header(path)
    lib_dir, libs = native_libs(path)
    try:
        rel = path.relative_to(ROOT).as_posix()
    except ValueError:
        rel = "FCres " + path.name
        if fr is not None and fr[0] in ("ends", "borrow") and fr[2] > FR_NEAR:
            lines.append(f"NOTE {rel}: {FR_LABEL[fr[0]]} after {fr[2]} nested calls in the model")
    flag = ["--release"] if mode == "release" else []
    lines = []
    if interp:
        if mode in build_error:
            return None
        yield
        got = run_in_fresh_dir([compiler, "run", "--interp"] + flag + check + [str(path.resolve()), "--"] + args, stdin)
        want = run_in_fresh_dir([str(CRESC), "run"] + flag + check + [str(path.resolve()), "--"] + args, stdin)
        got = (got[0].replace("\r\n", "\n"), without_warnings(got[1].replace("\r\n", "\n")), got[2])
        want = (want[0].replace("\r\n", "\n"), without_warnings(want[1].replace("\r\n", "\n")), want[2])
        got, want = without_open_text(got, want)
        problems = fr_problems(fr, want) if fr is not None else []
        if got == want and not problems:
            if verbose:
                lines.append(f"match {rel} ({mode})")
            return True, lines
        lines.append(f"MISMATCH {rel} ({mode})")
        for name, a, b in (("stdout", got[0], want[0]), ("stderr", got[1], want[1]), ("exit code", str(got[2]), str(want[2]))):
            if a != b or problems:
                lines.append(f"  {name}:\n    crescc: {a[:600]!r}\n    cresc:  {b[:600]!r}")
        lines += problems
        return False, lines
    # jeder Fall in einem eigenen Ordner, damit parallele Läufe sich nicht stören
    own = pathlib.Path(tempfile.mkdtemp(prefix="case-", dir=build))
    try:
        c_file = own / "prog.c"
        exe = own / "prog.exe"
        if SAME is not None and SAME.native(path.resolve(), mode == "release", GEN_ENV, own / "same.c"):
            if verbose:
                lines.append(f"match {rel} ({mode}): same C code")
            return True, lines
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
        yield
        got = run_in_fresh_dir([str(exe)] + args, stdin, sanitizer_env(fr))
        if SANITIZE:
            got = (got[0], ASAN_NO_RETURN.sub("", got[1].replace("\r\n", "\n")), got[2])
        if SANITIZE and got[2] == 99:
            lines.append(f"MISMATCH {rel} ({mode}): sanitizer report")
            lines += ["    " + line for line in got[1].replace("\r\n", "\n").splitlines()[:60]]
            return False, lines
        want = run_in_fresh_dir([compiler, "run", "--interp"] + flag + [str(path.resolve()), "--"] + args, stdin)
        want = (want[0], without_warnings(want[1]), want[2])
        if fr is not None and mode == "release" and (fr[0] == "deep" or fr[0] == "borrow" and "StackOverflowError" in want[1]):
            # jenseits der Garantie aus R-12.10 (auch beim Aufräumen nach einem BorrowError):
            # nativer Code hält erst an, wenn der Stapel voll ist; verglichen wird nur, dass
            # beide mit StackOverflowError enden
            bad = [f"  {who}: exit code {r[2]}, stderr {r[1][-300:]!r}" for who, r in (("C", got), ("Interp", want))
                   if r[2] != 2 or "StackOverflowError" not in r[1]]
            if not bad:
                if verbose:
                    lines.append(f"match {rel} ({mode}): StackOverflowError, output not compared")
                return True, lines
            lines.append(f"MISMATCH {rel} ({mode}): expected exit code 2 and StackOverflowError")
            return False, lines + bad
        got = (got[0], stack_overflow_text(got[1].replace("\r\n", "\n")), got[2])
        want = (want[0], stack_overflow_text(want[1].replace("\r\n", "\n")), want[2])
        got, want = without_open_text(got, want)
        problems = fr_problems(fr, want) if fr is not None else []
        if got == want and not problems:
            if verbose:
                lines.append(f"match {rel} ({mode})")
            return True, lines
        lines.append(f"MISMATCH {rel} ({mode})")
        for name, a, b in (("stdout", got[0], want[0]), ("stderr", got[1], want[1]), ("exit code", str(got[2]), str(want[2]))):
            if a != b or problems:
                lines.append(f"  {name}:\n    C:      {a[:600]!r}\n    Interp: {b[:600]!r}")
        lines += problems
        return False, lines
    finally:
        shutil.rmtree(own, ignore_errors=True)


def main():
    verbose = "-v" in sys.argv
    use_gcc = "--gcc" in sys.argv or not WIN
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
    if "--sanitize" in argv:
        k = argv.index("--sanitize")
        global SANITIZE, GEN_ENV
        SANITIZE = argv[k + 1]
        del argv[k:k + 2]
        if SANITIZE not in ("address", "undefined", "address,undefined", "thread"):
            tool_error("--sanitize: address, undefined, address,undefined or thread")
        if not use_gcc and SANITIZE != "address":
            tool_error("--sanitize: with cl only address")
        # crescc build (Tests mit C-Quellen) baut mit denselben Sanitizern
        GEN_ENV = dict(os.environ)
        GEN_ENV["CRES_SANITIZE"] = SANITIZE
    # M52: --skip PATTERN (auch mehrfach) lässt Fälle aus, etwa einen bekannten Unterschied in der CI
    skip = []
    while "--skip" in argv:
        k = argv.index("--skip")
        skip.append(argv[k + 1])
        del argv[k:k + 2]
    part = None
    if "--part" in argv:
        k = argv.index("--part")
        part = re.fullmatch(r"([1-9])/([1-9])", argv[k + 1])
        if not part or int(part[1]) > int(part[2]):
            tool_error("--part: K/N with K from 1 to N")
        del argv[k:k + 2]
    jobs = min(os.cpu_count() or 4, 16)
    if "-j" in argv:
        k = argv.index("-j")
        jobs = max(1, int(argv[k + 1]))
        del argv[k:k + 2]
    same = None
    if "--same" in argv:
        k = argv.index("--same")
        same = argv[k + 1]
        del argv[k:k + 2]
        if not pathlib.Path(same).is_file():
            tool_error(f"{same} was not found.")
    interp = "--interp" in argv
    if "--nospec" in argv:
        if GEN_ENV is None:
            GEN_ENV = dict(os.environ)
        GEN_ENV["CRES_GEN_NOSPEC"] = "1"
    if "--nocompact" in argv:
        if GEN_ENV is None:
            GEN_ENV = dict(os.environ)
        GEN_ENV["CRES_GEN_NOCOMPACT"] = "1"
    check = ["--check-invariants"] if "--check-invariants" in argv else []
    if check and not interp:
        tool_error("--check-invariants needs --interp")
    if interp and not CRESC.is_file():
        tool_error(f"{CRESC} was not found. Run cargo build in cresc/ first.")
    if not pathlib.Path(compiler).is_file():
        tool_error(f"{compiler} was not found. Build crescc with the bootstrap script first.")
    cresi = pathlib.Path(compiler).with_name("cresi" + (".exe" if WIN else ""))
    if interp and not cresi.is_file():
        tool_error(f"{cresi} was not found: crescc run --interp needs cresi next to crescc.")
    if same is not None and not interp:
        global SAME
        SAME = unchanged.Unchanged(compiler, same)
    patterns = [a for a in argv if not a.startswith("-")]
    build = pathlib.Path(tempfile.mkdtemp(prefix="cresc-c-build-"))
    comp = Compiler(use_gcc, build, cflags)
    same = diff = 0
    only_fr = "--only-fr" in argv or "--nur-fr" in argv
    todo = [] if only_fr else cases(patterns)
    todo = [p for p in todo if not any(m in str(p).replace("\\", "/") for m in skip)]
    if part:
        number = lambda p: int(next((m[1] for m in re.finditer(r"/l(\d+)_", p.as_posix())), 0))
        todo = [p for p in todo if number(p) % int(part[2]) == int(part[1]) - 1]
    fr_classes = {}
    if fr_count or only_fr:
        frdir = build / "fr"
        frdir.mkdir()
        fr_classes = fr_programs(compiler, frdir, fr_count, jobs, verbose)
        todo += list(fr_classes)
        for path, (kind, value, _) in fr_classes.items():
            if kind == "model":
                # ein Fehler des Modells ist ein eigener Befund
                print(f"MODEL ERROR FCres {path.name}: {value}", flush=True)
                diff += 1
    try:
        if not interp:
            comp.prepare()
        parallel = []
        serial = []
        for path in todo:
            native_libs(path)    # fehlende C-Testbibliotheken einmal vorab bauen, nicht im Pool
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
            futures = [pool.submit(compare_one, p, m, compiler, comp, check, interp, build, verbose, fr_classes.get(p)) for p, m in parallel]
            for f in futures:
                report(f.result())
            # die übrigen in Gruppen: gebaut wird nebeneinander, dann läuft eines nach dem anderen
            for at in range(0, len(serial), 4 * jobs):
                group = [compare_steps(p, m, compiler, comp, check, interp, build, verbose, fr_classes.get(p)) for p, m in serial[at:at + 4 * jobs]]
                for steps, (runs, result) in zip(group, list(pool.map(start, group))):
                    report(finish(steps) if runs else result)
    finally:
        shutil.rmtree(build, ignore_errors=True)
    if fr_classes:
        counts = {k: sum(1 for c in fr_classes.values() if c[0] == k) for k in FR_LABEL}
        print("FCres: " + ", ".join(f"{n} {FR_LABEL[k]}" for k, n in counts.items() if n or k != "model"))
    print(f"c: {same} matched, {diff} mismatched")
    return 0 if diff == 0 else 1


# Exit-Code der Prüfwerkzeuge (M58, Review M58-001): 0 ohne Befund, 1 mit Befund, 2 Werkzeugfehler
# (fehlendes Programm, nicht übersetzbare Laufzeit, Ausnahme im Werkzeug). faults.py und
# mutate_codegen.py zählen nur 1 als Fund.
def tool_error(msg):
    print(msg, file=sys.stderr, flush=True)
    sys.exit(2)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (SystemExit, KeyboardInterrupt):
        raise
    except BaseException:
        traceback.print_exc()
        sys.exit(2)
