#!/usr/bin/env python3
"""Tempo von cresi je Vorgang (Meilenstein M67).

Führt bench/interp/ops.cres abwechselnd in cresi, optional in einem zweiten cresi und in cresc aus
und meldet je Vorgang Minimum und Median in Nanosekunden. Danach der Speicher eines i64[] je Element.

    python bench/interp.py [--cresi EXE] [--baseline EXE] [--cresc EXE | --no-cresc]
                           [--seconds N] [--no-memory] [--json DATEI]

Nur ohne Nebenlast messen. Das Minimum gilt, der Median zeigt die Streuung.
"""
import argparse
import json
import os
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WIN = os.name == "nt"
EXE = ".exe" if WIN else ""
OPS = os.path.join(HERE, "interp", "ops.cres")
MEM = os.path.join(HERE, "interp", "mem.cres")
# der Zwischenspeicher für Bytecode würde den ersten Lauf von den übrigen unterscheiden
ENV = dict(os.environ, CRES_BYTECODE_CACHE="off")
ENV.setdefault("CRES_HOME", ROOT)


def run_ops(exe):
    r = subprocess.run([exe, "run", OPS], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=300)
    if r.returncode != 0 or r.stderr:
        sys.exit("Lauf fehlgeschlagen: " + exe + "\n" + (r.stdout + r.stderr)[-2000:])
    rows = [line.split("\t") for line in r.stdout.splitlines()]
    return {k: int(v) for k, v in rows[:-1]}, rows[-1][1]


def peak_bytes(exe, count):
    """Höchster Speicherbedarf eines Laufs von mem.cres."""
    p = subprocess.Popen([exe, "run", MEM, str(count)], stdout=subprocess.DEVNULL, env=ENV)
    if not WIN:
        return os.wait4(p.pid, 0)[2].ru_maxrss * 1024
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + \
                   [(n, ctypes.c_size_t) for n in ("peak_ws", "ws", "a", "b", "c", "d", "pagefile", "peak_pagefile")]
    p.wait()
    c = Counters()
    c.cb = ctypes.sizeof(c)
    info = ctypes.windll.kernel32.K32GetProcessMemoryInfo
    info.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    if not info(int(p._handle), ctypes.byref(c), c.cb):
        sys.exit("Speicher nicht lesbar")
    return c.peak_pagefile


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cresi", default=os.path.join(ROOT, "cres-compiler", "build", "cresi" + EXE))
    ap.add_argument("--baseline", default="", help="zweites cresi, abwechselnd gemessen")
    ap.add_argument("--cresc", default=os.path.join(ROOT, "cresc", "target", "release", "cresc" + EXE))
    ap.add_argument("--no-cresc", action="store_true")
    ap.add_argument("--seconds", type=float, default=40.0)
    ap.add_argument("--no-memory", action="store_true")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    cols = {"cresi": a.cresi}
    if a.baseline:
        cols["alt"] = a.baseline
    if not a.no_cresc:
        cols["cresc"] = a.cresc
    # CreateProcess sucht einen relativen Pfad mit Schrägstrichen nicht
    cols = {c: os.path.abspath(exe) for c, exe in cols.items()}
    got = {c: {} for c in cols}
    sums = set()
    t0 = time.perf_counter()
    rounds = 0
    while rounds < 3 or time.perf_counter() - t0 < a.seconds:
        for c, exe in cols.items():
            res, s = run_ops(exe)
            sums.add(s)
            for k, v in res.items():
                got[c].setdefault(k, []).append(v)
        rounds += 1
    if len(sums) != 1:
        sys.exit("Ergebnisse weichen ab: " + str(sums))
    out = {c: {k: {"min": min(v), "median": statistics.median(v)} for k, v in g.items()} for c, g in got.items()}
    print("%d Runden, Minimum (Median) in ns" % rounds)
    print("| Vorgang | " + " | ".join(cols) + (" | neu/alt" if a.baseline else "") + " |")
    print("|---" * (1 + len(cols) + bool(a.baseline)) + "|")
    for k in out["cresi"]:
        cells = ["%d (%d)" % (out[c][k]["min"], out[c][k]["median"]) for c in cols]
        if a.baseline:
            cells.append("%.2f" % (out["cresi"][k]["min"] / max(1, out["alt"][k]["min"])))
        print("| " + k + " | " + " | ".join(cells) + " |")
    if not a.no_memory:
        for c, exe in cols.items():
            per = (peak_bytes(exe, 1000000) - peak_bytes(exe, 100000)) / 900000
            out[c]["bytes_per_i64"] = per
            print("Speicher je Element eines i64[] (%s): %.0f Byte" % (c, per))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
