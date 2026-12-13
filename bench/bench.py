#!/usr/bin/env python3
"""Benchmark-Suite von Meilenstein M17 (b01 bis b08) und M34 (b09, b10).

Baut jedes Programm bench/bNN_*.cres mit crescc im Release- und im Debugmodus und das
Vergleichsprogramm bench/c/bNN_*.c mit dem C-Compiler, prüft, dass alle dieselbe Ausgabe
liefern, und misst den Median der Laufzeit aus mehreren Läufen.

    python bench/bench.py [--crescc EXE] [--baseline EXE] [--runs N] [--modes release,debug]
                          [--only b01,b04] [--layouts K [--layout-first S]] [--interp] [--json DATEI]

Mit --baseline EXE (M52) wird ein zweiter Compiler gemessen, abwechselnd mit dem ersten, und das
Verhältnis neu/alt gezeigt. Mit --layouts K wird jedes Programm in K Lagen der Funktionen
gebunden (layouts.py, beide Compiler mit denselben Lagen); gemeldet wird der Median über die
Mediane der Lagen und die Streuung über die Lagen.

Unter Windows müssen cl und crescc in einer Entwicklerumgebung laufen (vcvars64.bat), wie bei
crescc build. Unter Linux wird gcc verwendet (oder CC).
"""
import argparse
import json
import math
import os
import shutil
import statistics
import subprocess
import sys
import time

import layouts

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WIN = os.name == "nt"
EXE = ".exe" if WIN else ""


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def build_c(src, out):
    if WIN:
        cc = os.environ.get("CC", "cl")
        objdir = out + ".obj"
        r = run([cc, "/nologo", "/O2", "/std:c17", "/Fe:" + out, "/Fo:" + objdir, src])
    else:
        cc = os.environ.get("CC", "gcc")
        r = run([cc, "-O2", "-std=c17", "-D_GNU_SOURCE", "-o", out, src, "-pthread"])
    if r.returncode != 0:
        sys.exit("C-Übersetzung fehlgeschlagen: " + src + "\n" + r.stdout + r.stderr)


def build_cres(crescc, src, out, mode):
    cmd = [crescc, "build"] + (["--release"] if mode == "release" else []) + ["-o", out, src]
    r = run(cmd)
    if r.returncode != 0:
        sys.exit("crescc build fehlgeschlagen (" + mode + "): " + src + "\n" + r.stdout + r.stderr)


def once(cmd, timeout):
    """Ein Lauf: (Sekunden, Ausgabe) oder (None, None) bei Zeitüberschreitung."""
    t0 = time.perf_counter()
    try:
        r = run(cmd, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, None
    dt = time.perf_counter() - t0
    if r.returncode != 0:
        sys.exit("Lauf fehlgeschlagen: " + " ".join(cmd) + "\n" + r.stdout + r.stderr)
    return dt, r.stdout


def measure(cmd, runs, timeout):
    times = []
    output = None
    for _ in range(runs):
        t0 = time.perf_counter()
        try:
            r = run(cmd, timeout=timeout)
        except subprocess.TimeoutExpired:
            return None, None
        dt = time.perf_counter() - t0
        if r.returncode != 0:
            sys.exit("Lauf fehlgeschlagen: " + " ".join(cmd) + "\n" + r.stdout + r.stderr)
        if output is not None and r.stdout != output:
            sys.exit("Ausgabe schwankt: " + " ".join(cmd))
        output = r.stdout
        times.append(dt)
    return statistics.median(times), output


TIMEOUT = [0.0]
# die Programme von M17; ihr Mittel wird neben dem aller Programme gemeldet
OLD = ["b01", "b02", "b03", "b04", "b05", "b06", "b07", "b08"]


def fmt(v, spec=".3f"):
    return format(v, spec) if v is not None else "> " + format(TIMEOUT[0], ".0f")


def ratio(a, b):
    return a / b if a is not None and b is not None else None


def geomean(xs):
    xs = [x for x in xs if x is not None]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float("nan")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--crescc", default=os.path.join(ROOT, "cres-compiler", "build", "crescc" + EXE))
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--modes", default="release,debug")
    ap.add_argument("--only", default="")
    ap.add_argument("--interp", action="store_true", help="zusätzlich den Bytecode-Interpreter messen (ein Lauf)")
    ap.add_argument("--json", default="")
    ap.add_argument("--timeout", type=float, default=120.0, help="Zeitgrenze je Lauf in Sekunden")
    ap.add_argument("--baseline", default="", help="zweiter Compiler zum Vergleich (abwechselnd gemessen)")
    ap.add_argument("--layouts", type=int, default=0, help="K Lagen der Funktionen je Programm (M52)")
    ap.add_argument("--layout-first", type=int, default=0, help="Seed der ersten Lage (M52)")
    args = ap.parse_args()
    if args.baseline or args.layouts:
        return compare(args)

    TIMEOUT[0] = args.timeout
    modes = [m for m in args.modes.split(",") if m]
    names = sorted(f[:-5] for f in os.listdir(HERE) if f.startswith("b") and f.endswith(".cres"))
    if args.only:
        wanted = args.only.split(",")
        names = [n for n in names if any(n.startswith(w) for w in wanted)]
    out = os.path.join(HERE, "out")
    os.makedirs(out, exist_ok=True)

    results = {}
    for name in names:
        src = os.path.join(HERE, name + ".cres")
        row = {}
        cexe = os.path.join(out, name + "_c" + EXE)
        build_c(os.path.join(HERE, "c", name + ".c"), cexe)
        row["c"], expected = measure([cexe], args.runs, args.timeout)
        for mode in modes:
            exe = os.path.join(out, name + "_" + mode + EXE)
            build_cres(args.crescc, src, exe, mode)
            row[mode], got = measure([exe], args.runs, args.timeout)
            if got is not None and got != expected:
                sys.exit(name + " (" + mode + ") liefert eine andere Ausgabe als C:\n" + got + "\nerwartet:\n" + expected)
        if args.interp:
            row["interp"], got = measure([args.crescc, "run", "--interp", src], 1, args.timeout)
            if got is not None and got != expected:
                sys.exit(name + " (interp) liefert eine andere Ausgabe als C")
        results[name] = row
        print(name + "  " + "  ".join(k + " " + fmt(v) + " s" for k, v in row.items()), flush=True)

    cols = ["c"] + modes + (["interp"] if args.interp else [])
    print()
    print("| Programm | " + " | ".join(cols) + (" | release/C" if "release" in modes else "")
          + (" | debug/release" if "release" in modes and "debug" in modes else "") + " |")
    print("|---" * (1 + len(cols) + ("release" in modes) + ("release" in modes and "debug" in modes)) + "|")
    for name, row in results.items():
        cells = [fmt(row[c]) for c in cols]
        if "release" in modes:
            r = ratio(row["release"], row["c"])
            cells.append(format(r, ".2f") if r is not None else "–")
        if "release" in modes and "debug" in modes:
            r = ratio(row["debug"], row["release"])
            cells.append(format(r, ".2f") if r is not None else "–")
        print("| " + name + " | " + " | ".join(cells) + " |")
    if "release" in modes:
        print("\nGeometrisches Mittel release/C: " + format(geomean([ratio(r["release"], r["c"]) for r in results.values()]), ".2f")
              + " (ohne Zeitüberschreitungen)")
        old = [ratio(r["release"], r["c"]) for n, r in results.items() if n[:3] in OLD]
        if len(old) == len(OLD) and len(results) > len(OLD):
            print("Geometrisches Mittel release/C der acht Programme b01 bis b08: " + format(geomean(old), ".2f"))
    if "release" in modes and "debug" in modes:
        print("Geometrisches Mittel debug/release: " + format(geomean([ratio(r["debug"], r["release"]) for r in results.values()]), ".2f"))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=1)


def compare(args):
    """--baseline und --layouts: alle Spalten abwechselnd, je Lauf jede Lage einmal."""
    TIMEOUT[0] = args.timeout
    modes = [m for m in args.modes.split(",") if m]
    nlay = max(1, args.layouts)
    names = sorted(f[:-5] for f in os.listdir(HERE) if f.startswith("b") and f.endswith(".cres"))
    if args.only:
        wanted = args.only.split(",")
        names = [n for n in names if any(n.startswith(w) for w in wanted)]
    out = os.path.join(HERE, "out")
    os.makedirs(out, exist_ok=True)
    cols = ["c"] + modes + (["base_" + m for m in modes] if args.baseline else [])
    results = {}
    spreads = {}
    for name in names:
        src = os.path.join(HERE, name + ".cres")
        exes = {}
        cexe = os.path.join(out, name + "_c" + EXE)
        build_c(os.path.join(HERE, "c", name + ".c"), cexe)
        exes["c"] = [cexe] * nlay
        for mode in modes:
            for col, compiler in [(mode, args.crescc)] + ([("base_" + mode, args.baseline)] if args.baseline else []):
                target = os.path.join(out, name + "_" + col)
                if args.layouts:
                    exes[col] = layouts.build(compiler, src, target, mode, nlay, args.layout_first)
                else:
                    build_cres(compiler, src, target + EXE, mode)
                    exes[col] = [target + EXE]
        samples = {c: [[] for _ in range(nlay)] for c in cols}
        expected = None
        timed_out = set()
        for _ in range(args.runs):
            for lay in range(nlay):
                for c in cols:
                    if c in timed_out:
                        continue
                    dt, got = once([exes[c][lay]], args.timeout)
                    if dt is None:
                        timed_out.add(c)
                        continue
                    if expected is None:
                        expected = got
                    elif got != expected:
                        sys.exit(name + " (" + c + ") liefert eine andere Ausgabe:\n" + got + "\nerwartet:\n" + expected)
                    samples[c][lay].append(dt)
        row = {}
        srow = {}
        for c in cols:
            if c in timed_out:
                row[c] = None
                continue
            per_layout = [statistics.median(xs) for xs in samples[c]]
            row[c] = statistics.median(per_layout)
            srow[c] = layouts.spread(per_layout)
        results[name] = row
        spreads[name] = srow
        print(name + "  " + "  ".join(k + " " + fmt(v) + " s" for k, v in row.items()), flush=True)
    head = ["Programm"] + cols + (["release/C"] if "release" in modes else []) + (["neu/alt " + m for m in modes] if args.baseline else [])
    print()
    print("| " + " | ".join(head) + " |")
    print("|---" * len(head) + "|")
    for name, row in results.items():
        cells = [fmt(row[c]) for c in cols]
        if "release" in modes:
            r = ratio(row["release"], row["c"])
            cells.append(format(r, ".2f") if r is not None else "–")
        if args.baseline:
            for m in modes:
                r = ratio(row[m], row["base_" + m])
                cells.append(format(r, ".3f") if r is not None else "–")
        print("| " + name + " | " + " | ".join(cells) + " |")
    if "release" in modes:
        print("\nGeometrisches Mittel release/C: " + format(geomean([ratio(r["release"], r["c"]) for r in results.values()]), ".2f"))
        if args.baseline:
            print("Geometrisches Mittel base_release/C: " + format(geomean([ratio(r["base_release"], r["c"]) for r in results.values()]), ".2f"))
    if args.layouts:
        scols = [c for c in cols if c != "c"]
        print()
        print("| Streuung über " + str(nlay) + " Lagen | " + " | ".join(scols) + " |")
        print("|---" * (1 + len(scols)) + "|")
        for name in results:
            print("| " + name + " | " + " | ".join(format(spreads[name][c] * 100, ".1f") + " %" if c in spreads[name] else "–" for c in scols) + " |")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"results": results, "spreads": spreads}, f, indent=1)


if __name__ == "__main__":
    main()
