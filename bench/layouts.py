"""Lagen der Funktionen (M52): dasselbe Programm mehrfach gebunden, jedes Mal in einer anderen Lage.

M50 und M51 haben Phasen bei Befehl für Befehl gleichem Maschinencode um 5 bis 13 % langsamer
gemessen, weil sich die Adressen unveränderter Funktionen verschoben hatten (Lage-Effekt). Ein
Vergleich zweier Compiler mit je einem Bau misst diese Lage mit. Hier wird das C eines Programms
einmal übersetzt und K-mal gebunden: Vor dem Code steht ein Polster zufälliger Größe (eine
Funktion aus 16 bis 4096 Byte, die nie läuft), und die Objektdateien des Programms und der
Laufzeit stehen in zufälliger Reihenfolge. Lage i hat den Seed i (ab --layout-first); zwei
Compiler bekommen dieselben Lagen. /ORDER mit /Gy ordnet nur öffentliche Funktionen; der
erzeugte Code und die Laufzeit bestehen fast nur aus static-Funktionen, deshalb das Polster. bench.py und phases.py messen mit --layouts K jede Lage und melden den Median
über die Lagen und die Streuung.

Unter Windows mit cl (Entwicklerumgebung wie crescc build), sonst mit cc oder CC.
"""
import os
import random
import shutil
import subprocess
import sys

WIN = os.name == "nt"
EXE = ".exe" if WIN else ""


def _run(cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd)
    if r.returncode != 0:
        sys.exit("Fehlgeschlagen: " + " ".join(cmd) + "\n" + r.stdout + r.stderr)
    return r


def _pad_source(seed):
    """Quelltext des Polsters von Lage seed: eine Funktion aus n Speicherbefehlen (je etwa 7 Byte)."""
    rng = random.Random(seed)
    n = rng.randrange(2, 585)
    body = "".join(f"    cres_pad_sink = {k % 251};\n" for k in range(n))
    attr = "" if WIN else "__attribute__((used)) "
    return ("volatile unsigned char cres_pad_sink;\n"
            f"{attr}void cres_pad_{seed}(void) {{\n{body}}}\n")


def home(crescc):
    """Ordner mit cresc/std und cres-compiler/runtime zu einem crescc: CRES_HOME, sonst aufwärts
    vom Ordner des Programms, wie crescc selbst sucht. So misst ein Vergleichscompiler aus einem
    anderen Stand mit seiner eigenen Laufzeit."""
    env = os.environ.get("CRES_HOME")
    if env:
        return env
    d = os.path.dirname(os.path.abspath(crescc))
    while True:
        if os.path.exists(os.path.join(d, "cres-compiler", "runtime", "cres_rt.c")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            sys.exit("Laufzeit zu " + crescc + " nicht gefunden")
        d = parent


def _compile(src, obj, optimize, runtime, extra=()):
    """Mit denselben Schaltern wie crescc build (Toolchain.msvcOpt und gccFlags)."""
    if WIN:
        cc = os.environ.get("CC", "cl")
        _run([cc, "/nologo", "/c", "/std:c17", "/utf-8", "/O2" if optimize else "/O1", *extra,
              "/I", runtime, src, "/Fo" + obj])
    else:
        cc = os.environ.get("CC", "cc")
        _run([cc, "-std=c17", "-O2" if optimize else "-O1", "-ffp-contract=off", "-D_POSIX_C_SOURCE=200809L", "-pthread",
              *extra, "-I", runtime, "-c", src, "-o", obj])


def _link(objs, exe):
    if WIN:
        cc = os.environ.get("CC", "cl")
        _run([cc, "/nologo", *objs, "/Fe" + exe, "/link", "/STACK:16777216"])
    else:
        cc = os.environ.get("CC", "cc")
        _run([cc, "-pthread", *objs, "-o", exe, "-lm", "-ldl"])


def build(crescc, source, out, mode, count, first=0):
    """Baut source mit crescc in count Lagen; Liste der Programme out_L0, out_L1, ... . Ein
    Projektordner mit nativeLibraries wird nur einmal gebaut (die C-Quellen baut nur crescc
    build) und für jede Lage verwendet."""
    release = mode == "release"
    flag = ["--release"] if release else []
    yaml = os.path.join(source, "cres.yaml")
    if os.path.isdir(source) and os.path.exists(yaml) and "nativeLibraries" in open(yaml, encoding="utf-8").read():
        exe = out + "_L" + EXE
        _run([crescc, "build", *flag, "-o", exe, source])
        return [exe] * count
    work = out + "_layouts"
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    obj = ".obj" if WIN else ".o"
    root = home(crescc)
    runtime = os.path.join(root, "cres-compiler", "runtime")
    c_file = os.path.join(work, "prog.c")
    _run([crescc, "c", *flag, os.path.join(root, "cresc", "std"), source, c_file])
    prog = os.path.join(work, "prog" + obj)
    rt = os.path.join(work, "cres_rt" + obj)
    _compile(c_file, prog, release, runtime)
    _compile(os.path.join(runtime, "cres_rt.c"), rt, release, runtime)
    exes = []
    for i in range(first, first + count):
        pad_c = os.path.join(work, f"pad{i}.c")
        with open(pad_c, "w", encoding="utf-8") as f:
            f.write(_pad_source(i))
        pad = os.path.join(work, f"pad{i}" + obj)
        # ohne eigene Abschnitte je Funktion, damit der Binder das Polster nicht entfernt
        _compile(pad_c, pad, False, runtime, ["/Gy-"] if WIN else ["-fno-function-sections"])
        rest = [prog, rt]
        random.Random(i).shuffle(rest)
        exe = f"{out}_L{i}{EXE}"
        _link([pad, *rest], exe)
        exes.append(exe)
    return exes


def spread(values):
    """Streuung der Mediane über die Lagen: (größter − kleinster) / Median."""
    values = sorted(values)
    mid = values[len(values) // 2] if len(values) % 2 else (values[len(values) // 2 - 1] + values[len(values) // 2]) / 2
    return (values[-1] - values[0]) / mid if mid > 0 else 0.0
