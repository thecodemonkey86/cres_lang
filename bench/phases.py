#!/usr/bin/env python3
"""Phasenmessungen der Meilensteine M33 und M34.

Jedes Programm bench/phases/pNN_*.cres misst mehrere Phasen (etwa Map.put, Map.get, retain)
mit ElapsedTimer und gibt je Phase eine Zeile "phase NAME MILLISEKUNDEN" und zur Kontrolle
"check NAME WERT" aus. Das Vergleichsprogramm bench/phases/c/pNN_*.c tut dasselbe in C. Das
Skript baut beide, prüft, dass die Kontrollwerte übereinstimmen, und meldet je Phase den Median
aus mehreren Läufen. Ein Programm ohne Vergleichsprogramm wird ohne die Spalte C gemessen. Zu
Phasen, die als Paar NAME_generic und NAME_hand vorliegen (M34: eine generische Klasse gegen
dieselbe von Hand für den Typ), zeigt eine zweite Tabelle das Verhältnis generic/hand.

    python bench/phases.py [--crescc EXE] [--baseline EXE] [--runs N] [--modes release,debug]
                           [--only p01,p04] [--layouts K [--layout-first S]] [--json DATEI]

Mit --baseline EXE wird ein zweiter Compiler gemessen, abwechselnd mit dem ersten, und das
Verhältnis neu/alt je Phase gezeigt. Unter Windows in einer Entwicklerumgebung starten
(vcvars64.bat), wie bench.py.

Mit --layouts K (M52) wird jedes Programm in K Lagen der Funktionen gebunden (layouts.py), beide
Compiler mit denselben Lagen; je Lauf kommt jede Lage einmal dran. Gemeldet wird je Phase der
Median über die Mediane der Lagen, dazu eine Tabelle mit der Streuung über die Lagen. Eine
Phase gilt nur dann als langsamer, wenn sie es über die Lagen ist. --layout-first S nimmt die Lagen
S bis S+K-1 (zwei Läufe mit verschiedenen Lagen zeigen, wie gut die Lage herausgemittelt ist).
"""
import argparse
import json
import os
import statistics
import subprocess
import sys

import layouts

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PHASES = os.path.join(HERE, "phases")
WIN = os.name == "nt"
EXE = ".exe" if WIN else ""


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def build_c(src, out):
    if WIN:
        cc = os.environ.get("CC", "cl")
        r = run([cc, "/nologo", "/O2", "/std:c17", "/Fe:" + out, "/Fo:" + out + ".obj", src])
    else:
        cc = os.environ.get("CC", "gcc")
        r = run([cc, "-O2", "-std=c17", "-D_GNU_SOURCE", "-o", out, src])
    if r.returncode != 0:
        sys.exit("C-Übersetzung fehlgeschlagen: " + src + "\n" + r.stdout + r.stderr)


def build_cres(crescc, src, out, mode):
    cmd = [crescc, "build"] + (["--release"] if mode == "release" else []) + ["-o", out, src]
    r = run(cmd)
    if r.returncode != 0:
        sys.exit("crescc build fehlgeschlagen (" + mode + "): " + src + "\n" + r.stdout + r.stderr)


def once(exe):
    """Ein Lauf: ({Phase: ms}, {Phase: Kontrollwert}), Phasen in der Reihenfolge der Ausgabe."""
    r = run([exe], timeout=600)
    if r.returncode != 0:
        sys.exit("Lauf fehlgeschlagen: " + exe + "\n" + r.stdout + r.stderr)
    times, checks = {}, {}
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == "phase":
            times[parts[1]] = int(parts[2])
        elif len(parts) == 3 and parts[0] == "check":
            checks[parts[1]] = parts[2]
    return times, checks


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--crescc", default=os.path.join(ROOT, "cres-compiler", "build", "crescc" + EXE))
    ap.add_argument("--baseline", default="", help="zweiter Compiler zum Vergleich (abwechselnd gemessen)")
    ap.add_argument("--runs", type=int, default=7)
    ap.add_argument("--modes", default="release")
    ap.add_argument("--only", default="")
    ap.add_argument("--json", default="")
    ap.add_argument("--layouts", type=int, default=0, help="K Lagen der Funktionen je Programm (M52)")
    ap.add_argument("--layout-first", type=int, default=0, help="Seed der ersten Lage (M52)")
    args = ap.parse_args()
    nlay = max(1, args.layouts)

    modes = [m for m in args.modes.split(",") if m]
    # ein Programm ist eine Datei pNN_*.cres oder ein Projektordner pNN_* mit cres.yaml (M35)
    names = sorted([f[:-5] for f in os.listdir(PHASES) if f.startswith("p") and f.endswith(".cres")]
                   + [f for f in os.listdir(PHASES) if f.startswith("p") and os.path.exists(os.path.join(PHASES, f, "cres.yaml"))])
    if args.only:
        wanted = args.only.split(",")
        names = [n for n in names if any(n.startswith(w) for w in wanted)]
    out = os.path.join(HERE, "out", "phases")
    os.makedirs(out, exist_ok=True)

    # Spalten: C, je Modus der Compiler und (mit --baseline) der Vergleichscompiler
    cols = ["c"] + modes + (["base_" + m for m in modes] if args.baseline else [])
    order = []
    results = {}
    spreads = {}
    for name in names:
        exes = {}
        source = os.path.join(PHASES, name)
        if not os.path.isdir(source):
            source += ".cres"
        csrc = os.path.join(PHASES, "c", name + ".c")
        if os.path.exists(csrc):
            exes["c"] = [os.path.join(out, name + "_c" + EXE)]
            build_c(csrc, exes["c"][0])
            exes["c"] = exes["c"] * nlay
        for mode in modes:
            for col, compiler in [(mode, args.crescc)] + ([("base_" + mode, args.baseline)] if args.baseline else []):
                target = os.path.join(out, name + "_" + col)
                if args.layouts:
                    exes[col] = layouts.build(compiler, source, target, mode, nlay, args.layout_first)
                else:
                    build_cres(compiler, source, target + EXE, mode)
                    exes[col] = [target + EXE]
        mine = [c for c in cols if c in exes]
        samples = {c: [{} for _ in range(nlay)] for c in mine}
        expected = None
        for _ in range(args.runs):
            for lay in range(nlay):
                for c in mine:      # abwechselnd, damit Schwankungen alle Spalten gleich treffen
                    times, checks = once(exes[c][lay])
                    if expected is None:
                        expected = checks
                    elif checks != expected:
                        sys.exit(name + " (" + c + ") liefert andere Kontrollwerte:\n" + str(checks) + "\nerwartet:\n" + str(expected))
                    for ph, ms in times.items():
                        samples[c][lay].setdefault(ph, []).append(ms)
                        if ph not in results:
                            results[ph] = {}
                            spreads[ph] = {}
                            order.append(ph)
        for c in mine:
            for ph in samples[c][0]:
                per_layout = [statistics.median(samples[c][lay][ph]) for lay in range(nlay)]
                results[ph][c] = statistics.median(per_layout)
                spreads[ph][c] = layouts.spread(per_layout)
        print(name + " gemessen", flush=True)

    def cell(row, c):
        return format(row[c], ".0f") if c in row else "–"

    def ratio(row, a, b):
        if a in row and b in row and row[b] > 0:
            return format(row[a] / row[b], ".2f")
        return "–"

    head = ["Phase (ms)"] + cols
    if "release" in modes:
        head.append("release/C")
    if args.baseline:
        head += ["neu/alt " + m for m in modes]
    print()
    print("| " + " | ".join(head) + " |")
    print("|---" * len(head) + "|")
    for ph in order:
        row = results[ph]
        cells = [cell(row, c) for c in cols]
        if "release" in modes:
            cells.append(ratio(row, "release", "c"))
        if args.baseline:
            cells += [ratio(row, m, "base_" + m) for m in modes]
        print("| " + ph + " | " + " | ".join(cells) + " |")

    if args.layouts:
        scols = [c for c in cols if c != "c"]
        print()
        print("| Streuung über " + str(nlay) + " Lagen | " + " | ".join(scols) + " |")
        print("|---" * (1 + len(scols)) + "|")
        for ph in order:
            print("| " + ph + " | " + " | ".join(format(spreads[ph][c] * 100, ".1f") + " %" if c in spreads[ph] else "–" for c in scols) + " |")

    # Paare NAME_generic / NAME_hand: Verhältnis je Spalte
    pairs = [ph[:-8] for ph in order if ph.endswith("_generic") and ph[:-8] + "_hand" in results]
    if pairs:
        pcols = [c for c in cols if c != "c"]
        print()
        print("| generic/hand | " + " | ".join(pcols) + " |")
        print("|---" * (1 + len(pcols)) + "|")
        for p in pairs:
            g, h = results[p + "_generic"], results[p + "_hand"]
            cells = [format(g[c] / h[c], ".2f") if c in g and c in h and h[c] > 0 else "–" for c in pcols]
            print("| " + p + " | " + " | ".join(cells) + " |")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=1)


if __name__ == "__main__":
    main()
