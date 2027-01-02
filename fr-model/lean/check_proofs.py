"""Prüfung der Sätze (M56, M57, M71): Axiome der Hauptsätze und offene `sorry` je Datei.

`#print axioms` darf für jeden Hauptsatz nur `propext`, `Quot.sound` und `Classical.choice`
nennen, kein `sorryAx`. Die Liste `THEOREMS` nennt die Hauptsätze; seit M57 (Stufe C) darf
keiner mehr offen sein (`ALLOW_SORRY` ist leer), und jedes `sorry` unter `FCres/` und `Transfer/`
außer den erzeugten Gegenproben (`Mut/`) ist ein Befund.

Aufruf aus `fr-model/lean/` nach `lake build`: `python check_proofs.py`. Exit-Code 1, wenn ein
Hauptsatz ein anderes Axiom braucht.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

ALLOWED = {"propext", "Quot.sound", "Classical.choice"}

# Hauptsatz, Wortlaut im Kalkül bzw. Plan
THEOREMS = [
    ("FCres.check_sound", "check P = ok → WellTyped P (M56, Ziel 3)"),
    ("FCres.allSpec", "Aussagen aller Auswertungsfunktionen, mit shared (Stufe C)"),
    ("FCres.no_stuck", "Satz 5.1: kein Fehlerzustand, auch mit shared"),
    ("FCres.no_bErr", "Satz 5.3: kein Laufzeitfehler der Sperre ohne share"),
    ("FCres.run_ok_or_oof", "Ergebnis oder unendlicher Lauf"),
    ("FCres.frame_preserved", "Erhalt von I-1 bis I-4 mit Zähler und Sperren je Anweisung"),
    ("FCres.path_stability", "Lemma 5.4: Pfadstabilität, auch über shared-Wurzeln"),
    ("FCres.borrow_alive", "Satz 5.2: Ziel eines Loans lebt"),
    ("FCres.checked_safe", "check P = ok: Satz 5.1, ohne share auch 5.3"),
    ("FCres.lock_held", "I-5: gesperrtes shared-Objekt hat Zähler > 0 und einen Halter"),
    ("FCres.safety_shared", "Satz 5.1 mit shared (Stufe C)"),
    ("FCres.Toy.safety", "Probe: Satz 5.1 im Spielzeugfragment"),
    ("FCres.Probe.Count.drop_safe", "Probe M57 (a): Freigabe mit Zähler und äußerem Anteil"),
    ("FCres.Probe.Locks.block_restores", "Probe M57 (b): Sperre, Block, Aufheben stellt den Zustand her"),
    ("FCres.Probe.Locks.drop_keeps_locks", "Probe M57 (a)+(b): Freigabe erhält die Sperren (I-5)"),
    ("Transfer.match_sound", "M71: jede gefundene Belegung stimmt"),
    ("Transfer.match_complete", "M71: keine Belegung fehlt"),
    ("Transfer.transfer_sound", "M71: was die Prüfung annimmt, ist übertragbar"),
    ("Transfer.transfer_complete", "M71: was übertragbar ist und nicht wächst, nimmt sie an"),
    ("Transfer.Programs.transferable_bound_paradox", "M71: F-55, schlösse `Transferable` Klassen aus"),
    ("Transfer.transferable_iff", "M71: die Relation ist ein Fixpunkt"),
    ("Transfer.greatest", "M71: und zwar der größte"),
    ("Transfer.judge_accepted", "M71: `accepted` von transfer-lean"),
    ("Transfer.judge_refuted", "M71: `refuted` von transfer-lean"),
    ("Transfer.judge_exact", "M71: mit `+` ist das Urteil genau"),
]

ALLOW_SORRY: set[str] = set()


def lean_env():
    env = dict(os.environ)
    elan = os.path.join(os.path.expanduser("~"), ".elan", "bin")
    env["PATH"] = elan + os.pathsep + env.get("PATH", "")
    lake = shutil.which("lake", path=env["PATH"]) or "lake"
    return env, lake


def axioms():
    env, lake = lean_env()
    src = "import FCres\nimport Transfer\n" + "".join(f"#print axioms {n}\n" for n, _ in THEOREMS)
    fd, path = tempfile.mkstemp(suffix=".lean", dir=HERE)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(src)
    try:
        r = subprocess.run([lake, "env", "lean", path], cwd=HERE, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
    finally:
        os.remove(path)
    out = r.stdout + r.stderr
    if r.returncode != 0:
        print(out)
        sys.exit("lean ist fehlgeschlagen")
    found = {}
    for m in re.finditer(r"'([^']+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)",
                         out):
        found[m.group(1)] = {a.strip() for a in (m.group(2) or "").split(",") if a.strip()}
    return found


def count_sorry():
    res = {}
    for lib in ("FCres", "Transfer"):
        for root, dirs, files in os.walk(os.path.join(HERE, lib)):
            dirs[:] = [d for d in dirs if d != "Mut"]
            for fn in files:
                if not fn.endswith(".lean"):
                    continue
                p = os.path.join(root, fn)
                text = open(p, encoding="utf-8").read()
                # Kommentare entfernen
                text = re.sub(r"/-.*?-/", "", text, flags=re.S)
                text = re.sub(r"--[^\n]*", "", text)
                n = len(re.findall(r"\bsorry\b", text))
                res[os.path.relpath(p, HERE).replace(os.sep, "/")] = n
    return res


def main():
    bad = 0
    found = axioms()
    print("Axiome der Hauptsätze:")
    for name, what in THEOREMS:
        ax = found.get(name)
        if ax is None:
            print(f"  FEHLT {name}")
            bad += 1
            continue
        extra = ax - ALLOWED
        ok = not extra or (name in ALLOW_SORRY and extra == {"sorryAx"})
        mark = "ok   " if not extra else ("offen" if ok else "FEHL ")
        print(f"  {mark} {name}: {', '.join(sorted(ax)) or '-'}   ({what})")
        if not ok:
            bad += 1
    print("sorry je Datei:")
    total = 0
    for f, n in sorted(count_sorry().items()):
        total += n
        if n:
            print(f"  {n:4d}  {f}")
    print(f"  {total:4d}  gesamt")
    if total and not ALLOW_SORRY:
        bad += 1
    print(f"Result: {'0 Befunde' if not bad else f'{bad} Befunde'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
