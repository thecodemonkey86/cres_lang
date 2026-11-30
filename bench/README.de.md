# bench — Geschwindigkeit von Benutzerprogrammen (M17)

[English](README.md)

Acht Cres-Programme, jedes mit einem C-Vergleichsprogramm in `c/`, das dieselbe Ausgabe berechnet. Meilenstein M17 vergleicht damit Releasemodus, Debugmodus und C. [Implementierungsplan](../Cres%20Implementation%20Plan.de.md)

| Programm | Inhalt |
|---|---|
| `b01_numbers` | Schleifen über Ganzzahlen und `f64`, Verschiebungen, `cast` |
| `b02_recursion` | rekursive statische Methoden (`fib`, `tak`, `gcd`) |
| `b03_objects` | Objekte, Felder, virtuelle und nicht virtuelle Methoden |
| `b04_vectors` | `push`, Indizes, `sort` auf `i64[]`, Sieb des Eratosthenes |
| `b05_maps` | `Map` mit Zahlen, `Set` mit Strings |
| `b06_strings` | `StringBuilder`, Verkettung, `split`, `contains` |
| `b07_lambdas` | Lambdas als Werte, `Func`, `Vectors::count` und `retain` |
| `b08_threads` | Rechenarbeit auf einem Thread-Pool verteilt |

```
python bench/bench.py [--crescc EXE] [--runs N] [--modes release,debug] [--only b01,b04]
                      [--interp] [--json DATEI] [--timeout SEKUNDEN]
```

Das Skript baut jedes Programm mit `crescc build --release` und `crescc build` und das Vergleichsprogramm mit `cl /O2` (Windows) bzw. `gcc -O2` (sonst, oder `CC`). Es prüft, dass alle dieselbe Ausgabe liefern, und meldet den Median mehrerer Läufe, das Verhältnis release/C, das Verhältnis debug/release und deren geometrische Mittel. Ein Programm über der Zeitgrenze erscheint als `> T` und zählt nicht zu den Mitteln. Unter Windows in einer Entwicklerumgebung starten (`vcvars64.bat`), wie bei `crescc build`. Mit `--interp` wird auch die allgemeine Bytecode-Laufzeit gemessen. Die Bauergebnisse liegen in `bench/out/` (von git ignoriert).

Ohne Nebenlast messen und alten und neuen Stand abwechselnd vergleichen; die Ergebnisse schwanken von Lauf zu Lauf um einige Prozent.

## Numerischer Bytecode

`crescc run --bytecode DATEI` versucht für geeignete Einzeldateien im Debugmodus den numerischen Schnellpfad, darunter `b01_numbers` und `b02_recursion`. Andere Eingaben verwenden die allgemeine Bytecode-Laufzeit. `crescc run --interp` wählt immer die allgemeine Laufzeit.

`python bench/bytecode.py` vergleicht Standardausgabe, Fehlerausgabe, Exit-Code
und Laufzeit beider Bytecode-Pfade ohne Bytecode-Cache. `--checks-only` führt die
kurzen Vergleichsfälle aus.

Der Bytecode für eine Quelldatei wird standardmäßig im Benutzer-Cache gespeichert.
`CRES_BYTECODE_CACHE` legt ein anderes Verzeichnis fest, der Wert `off` deaktiviert
den Cache. Mit `CRES_BYTECODE_CACHE_TRACE=1` meldet `crescc` Treffer und Fehlschläge
auf der Fehlerausgabe. Der Schlüssel berücksichtigt den Quelltext, die Inhalte
und Pfade der Standardbibliothek, Formatversion, Plattform und die Metadaten
des Compilerprogramms.
Die Momentaufnahme der Standardbibliothek wird zwischen Quelldateien geteilt.

`python bench/bytecode_cache.py` misst den Kaltstart, den unveränderten Wiederholungsstart
und den Start nach einer Quelltextänderung an Kopien von `b01` und `b02` mit
minimaler Rechenarbeit. Die Rohdaten liegen in `bench/out/bytecode-cache/`.

## Der Compiler selbst (M19)

```
python bench/compiler.py [--crescc EXE] [--baseline EXE] [--runs N] [--json DATEI]
python bench/compiler.py --profile [--gen] [--reuse] [--samples] [--focus NAME] [--top N] [--depth N]
```

Misst `diagnose cresc/std cres-compiler` mit `crescc` (Median aus 15 Läufen nach einem Aufwärmlauf), `crescc c --release cresc/std cres-compiler` und die Größe des Startpunkts `cres-compiler/bootstrap/crescc.c`. Mit `--profile` (nur Windows, in einer Entwicklerumgebung mit `cl`) übersetzt das Skript den C-Code des Compilers mit Map-Datei nach `bench/out/profile`, lässt `diagnose` (mit `--gen` `c --release`) mit `CRES_PROFILE` laufen und zeigt die Anteile je Methode allein und mit Aufrufern sowie die Aufteilung auf erzeugten Code, Laufzeit und System; die Namen stammen aus dem C-Code des Debugmodus. `--focus NAME` zeigt, aus welchem erzeugten Code eine Funktion erreicht wird, `--reuse` und `--samples` nehmen Programm und Stichproben des letzten Laufs.

Mit `--baseline EXE` misst das Skript die Diagnose abwechselnd mit einem zweiten Compiler-Build.
