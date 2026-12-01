#!/usr/bin/env python3
"""Geschwindigkeit des Compilers crescc selbst (Meilenstein M19).

Misst `diagnose cresc/std cres-compiler` mit crescc (Median),
`crescc c --release cresc/std cres-compiler` (Median) und die Größe des Startpunkts.

    python bench/compiler.py [--crescc EXE] [--baseline EXE] [--runs N] [--json DATEI]
    python bench/compiler.py --profile [--gen] [--reuse] [--crescc EXE] [--runs N] [--top N] [--depth N]

--profile (nur Windows, in einer Entwicklerumgebung mit cl): übersetzt den C-Code des Compilers
mit Map-Datei nach bench/out/profile (--reuse nimmt das vorhandene Programm), lässt `diagnose` (mit --gen `c --release`) mit CRES_PROFILE laufen (Stichproben alle 1 ms) und zeigt die
Anteile allein und mit Aufrufern sowie die Aufteilung auf erzeugten Code, Laufzeit und System.
Die Namen der Methoden stammen aus dem C-Code des Debugmodus (rt_enter).
"""
import argparse
import bisect
import collections
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WIN = os.name == "nt"
EXE = ".exe" if WIN else ""
ARGS = ["cresc/std", "cres-compiler"]


def default_crescc():
    return os.path.join(ROOT, "cres-compiler", "build", "crescc" + EXE)


def timed(cmd, env=None):
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, env=env)
    t = time.perf_counter() - t0
    if r.returncode != 0:
        sys.exit("fehlgeschlagen: " + " ".join(cmd) + "\n" + r.stderr.decode("utf-8", "replace")[:2000])
    return t


def measure(a):
    crescc = os.path.abspath(a.crescc)
    baseline = os.path.abspath(a.baseline) if a.baseline else None
    ta, tb, tc = [], [], []
    out = os.path.join(tempfile.gettempdir(), "cres_m19_gen.c")
    # ein Lauf zum Aufwärmen (Dateicache)
    timed([crescc, "diagnose"] + ARGS)
    if baseline:
        timed([baseline, "diagnose"] + ARGS)
    for _ in range(a.runs):
        ta.append(timed([crescc, "diagnose"] + ARGS))
        if baseline:
            tb.append(timed([baseline, "diagnose"] + ARGS))
    for _ in range(max(3, a.runs // 2)):
        tc.append(timed([crescc, "c", "--release"] + ARGS + [out]))
    seed = os.path.join(ROOT, "cres-compiler", "bootstrap", "crescc.c")
    res = {
        "diagnose_crescc": statistics.median(ta),
        "c_release": statistics.median(tc),
        "seed_bytes": os.path.getsize(seed),
        "runs": a.runs,
    }
    print("diagnose:     crescc %.3f s" % res["diagnose_crescc"])
    if tb:
        res["diagnose_baseline"] = statistics.median(tb)
        res["ratio"] = res["diagnose_crescc"] / res["diagnose_baseline"]
        print("baseline:    %.3f s   ratio %.3f" % (res["diagnose_baseline"], res["ratio"]))
    print("c --release:  %.3f s" % res["c_release"])
    print("Startpunkt:   %.2f MB" % (res["seed_bytes"] / 1e6))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2)


def profile(a):
    if not WIN:
        sys.exit("--profile gibt es nur unter Windows (CRES_PROFILE)")
    crescc = os.path.abspath(a.crescc)
    rt = os.path.join(ROOT, "cres-compiler", "runtime")
    work = os.path.join(HERE, "out", "profile")
    os.makedirs(work, exist_ok=True)
    gen = os.path.join(work, "gen.c")
    dbg = os.path.join(work, "dbg.c")
    exe = os.path.join(work, "p.exe")
    mp = os.path.join(work, "p.map")
    if not (a.reuse and os.path.exists(exe) and os.path.exists(mp) and os.path.exists(dbg)):
        timed([crescc, "c", "--release"] + ARGS + [gen])
        timed([crescc, "c"] + ARGS + [dbg])
        # ohne Optimierung über Funktionsgrenzen hinweg bleiben die Namen der Methoden sichtbar
        r = subprocess.run(["cl", "/nologo", "/std:c17", "/utf-8", "/O2", "/d2OptimizeHugeFunctions", "/Zi", "/I", rt, gen,
                            os.path.join(rt, "cres_rt.c"), "/Fe:" + exe, "/link", "/STACK:16777216",
                            "/MAP:" + mp], cwd=work, capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            sys.exit("cl fehlgeschlagen:\n" + r.stdout[-3000:])
    names = {}
    cur = None
    defre = re.compile(r"^static int ([A-Za-z]+_[0-9A-Za-z_]+)\(.*\) \{")
    with open(dbg, encoding="utf-8") as f:
        for line in f:
            m = defre.match(line)
            if m:
                cur = m.group(1)
                continue
            if cur and 'rt_enter("' in line:
                names[cur] = re.search(r'rt_enter\("([^"]*)"', line).group(1)
                cur = None
    syms = []
    inpub = False
    with open(mp, encoding="latin-1") as f:
        for line in f:
            if "Publics by Value" in line:
                inpub = True
                continue
            p = line.split()
            if inpub and len(p) >= 3 and re.match(r"^[0-9a-f]{4}:[0-9a-f]{8}$", p[0]) \
                    and re.match(r"^[0-9a-f]{16}$", p[2]):
                syms.append((int(p[2], 16) - 0x140000000, p[1], p[-1]))
    syms.sort()
    addrs = [s[0] for s in syms]
    text_end = max((s[0] for s in syms if s[2] != "<linker-defined>"), default=0)

    def sym(rva):
        i = bisect.bisect_right(addrs, rva) - 1
        if i < 0 or rva > text_end:
            return ("(System)", "sys")
        n, obj = syms[i][1], syms[i][2]
        lab = names.get(n) or names.get(re.sub(r"^N_", "M_", n))
        if lab:
            return ("%s [%s]" % (lab, n), "gen")
        if obj.startswith("gen") or re.match(r"^(M|N|K|L|NL|I)_|^MAIN$", n):
            return (n, "gen")
        if obj.startswith("cres_rt"):
            return (n, "rt")
        return (n, "crt")

    selfc, incl, cat = collections.Counter(), collections.Counter(), collections.Counter()
    focus = collections.Counter()
    total = 0
    nfocus = 0
    for i in range(a.runs):
        pf = os.path.join(work, "s%d.txt" % i)
        if not (a.samples and os.path.exists(pf)):
            env = dict(os.environ, CRES_PROFILE=pf, CRES_PROFILE_DEPTH=str(a.depth))
            if a.gen:
                timed([exe, "c", "--release"] + ARGS + [os.path.join(work, "out%d.c" % i)], env=env)
            else:
                timed([exe, "diagnose"] + ARGS, env=env)
        with open(pf) as f:
            for line in f:
                fr = [sym(int(x, 16)) for x in line.split()]
                if not fr:
                    continue
                total += 1
                selfc[fr[0][0]] += 1
                cat[fr[0][1]] += 1
                for n in set(x[0] for x in fr):
                    incl[n] += 1
                if a.focus:
                    # nächster Aufrufer aus dem erzeugten Code oberhalb der ersten Fundstelle
                    idx = next((j for j, x in enumerate(fr) if a.focus in x[0]), -1)
                    if idx >= 0:
                        nfocus += 1
                        up = next((x[0] for x in fr[idx + 1:] if x[1] == "gen" and a.focus not in x[0]), "?")
                        focus[up] += 1
    if total == 0:
        sys.exit("keine Stichproben")
    lab = {"gen": "erzeugter Code", "rt": "Laufzeit cres_rt.c", "crt": "C-Bibliothek", "sys": "System"}
    print("Stichproben: %d (%d Läufe)" % (total, a.runs))
    print("--- Aufteilung")
    for k, c in cat.most_common():
        print("%5.1f %%  %s" % (100 * c / total, lab[k]))
    print("--- allein")
    for n, c in selfc.most_common(a.top):
        print("%5.1f %%  %s" % (100 * c / total, n))
    print("--- mit Aufrufern")
    for n, c in incl.most_common(a.top):
        print("%5.1f %%  %s" % (100 * c / total, n))
    if a.focus:
        print("--- Aufrufer von %s (%.1f %% der Stichproben)" % (a.focus, 100 * nfocus / total))
        for n, c in focus.most_common(a.top):
            print("%5.1f %%  %s" % (100 * c / total, n))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--crescc", default=default_crescc())
    ap.add_argument("--baseline", help="optional second crescc build for comparison")
    ap.add_argument("--runs", type=int, default=15)
    ap.add_argument("--json")
    ap.add_argument("--profile", action="store_true")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--depth", type=int, default=64, help="Aufrufer je Stichprobe")
    ap.add_argument("--reuse", action="store_true", help="das Programm aus bench/out/profile wiederverwenden")
    ap.add_argument("--samples", action="store_true", help="mit --reuse: auch die Stichproben wiederverwenden")
    ap.add_argument("--gen", action="store_true", help="mit --profile: `c --release` statt `diagnose`")
    ap.add_argument("--focus", help="zeigt, aus welchem erzeugten Code diese Funktion erreicht wird")
    a = ap.parse_args()
    if a.profile:
        profile(a)
    else:
        measure(a)


if __name__ == "__main__":
    main()
