# bench — Geschwindigkeit von Benutzerprogrammen (M17)

[English](README.md)

Zehn Cres-Programme, jedes mit einem C-Vergleichsprogramm in `c/`, das dieselbe Ausgabe berechnet. Meilenstein M17 vergleicht damit Releasemodus, Debugmodus und C. [Implementierungsplan](../Cres%20Implementation%20Plan.de.md)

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
| `b09_generics` | generische Klassen mit Grundtypen als Typargument: Stapel, Zelle, Bestwert über die Schranke `Comparable` (M34) |
| `b10_hashing` | Prüfsummen über `byte[]` mit `ui32` und `ui64`: xorshift, CRC-32, FNV-1a (M34) |

```
python bench/bench.py [--crescc EXE] [--runs N] [--modes release,debug] [--only b01,b04]
                      [--interp] [--json DATEI] [--timeout SEKUNDEN]
```

Das Skript baut jedes Programm mit `crescc build --release` und `crescc build` und das Vergleichsprogramm mit `cl /O2` (Windows) bzw. `gcc -O2` (sonst, oder `CC`). Es prüft, dass alle dieselbe Ausgabe liefern, und meldet den Median mehrerer Läufe, das Verhältnis release/C, das Verhältnis debug/release und deren geometrische Mittel. Ein Programm über der Zeitgrenze erscheint als `> T` und zählt nicht zu den Mitteln. Unter Windows in einer Entwicklerumgebung starten (`vcvars64.bat`), wie bei `crescc build`. Mit `--interp` wird auch die allgemeine Bytecode-Laufzeit gemessen. Die Bauergebnisse liegen in `bench/out/` (von git ignoriert).

Ohne Nebenlast messen und alten und neuen Stand abwechselnd vergleichen; die Ergebnisse schwanken von Lauf zu Lauf um einige Prozent.

## Numerischer Bytecode

`crescc run --bytecode DATEI` versucht für geeignete Einzeldateien im Debugmodus den numerischen Schnellpfad, darunter `b01_numbers` und `b02_recursion`. Andere Eingaben laufen auf der Register-Maschine (M24). `crescc run --interp` verwendet immer die Register-Maschine.

`python bench/bytecode.py` vergleicht Standardausgabe, Fehlerausgabe, Exit-Code
und Laufzeit beider Bytecode-Pfade ohne Bytecode-Cache. `--checks-only` führt die
kurzen Vergleichsfälle aus.

Der Bytecode für eine Quelldatei wird standardmäßig im Benutzer-Cache gespeichert.
`CRES_BYTECODE_CACHE` legt ein anderes Verzeichnis fest, der Wert `off` (groß oder klein
geschrieben) deaktiviert den Cache. Mit `CRES_BYTECODE_CACHE_TRACE=1` meldet `crescc` Treffer und Fehlschläge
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

## Vorgänge in cresi (M67)

```
python bench/interp.py [--cresi EXE] [--baseline EXE] [--cresc EXE | --no-cresc] [--seconds N] [--no-memory] [--json DATEI]
```

Führt `bench/interp/ops.cres` abwechselnd in `cresi`, mit `--baseline EXE` in einem zweiten `cresi` und in `cresc` aus und meldet je Vorgang (Arithmetik, Umwandlung, Feld, `new`, Vektor, `Map`, SHA-256) Minimum und Median in Nanosekunden je Durchlauf, die Schleife eingeschlossen. Danach folgt der Speicher je Element eines `i64[]`. Das Skript bricht ab, wenn die Ergebnisse der Programme abweichen. Ein Lauf dauert knapp eine Minute; nur ohne Nebenlast messen.

## Phasen (M33, M34)

```
python bench/phases.py [--crescc EXE] [--baseline EXE] [--runs N] [--modes release,debug] [--only p01,p03] [--json DATEI]
```

Die Programme `bench/phases/pNN_*.cres` messen einzelne Phasen mit `ElapsedTimer` und geben je Phase eine Zeile `phase NAME MILLISEKUNDEN` und zur Kontrolle `check NAME WERT` aus; `bench/phases/c/pNN_*.c` tut dasselbe in C. Das Skript baut beide, prüft, dass die Kontrollwerte übereinstimmen, und meldet je Phase den Median. Mit `--baseline EXE` laufen die Programme eines zweiten Compiler-Builds abwechselnd mit, und die Tabelle zeigt das Verhältnis neu zu alt. Ein Programm ohne C-Gegenstück wird ohne die Spalte C gemessen. Zu Phasen, die als Paar `NAME_generic` und `NAME_hand` vorliegen (eine generische Klasse gegen dieselbe Klasse von Hand für den Typ geschrieben), zeigt eine zweite Tabelle das Verhältnis generic/hand je Modus.

| Programm | Phasen |
|---|---|
| `p01_map_int` | `Map<i64, i64>`: `put`, `get` (Treffer und Fehlschlag), Durchlauf, `put` auf vorhandene Schlüssel, `remove` |
| `p02_map_string` | `Map<string, i64>` (`put`, `get`), `Set<string>` (`add`, `contains`) |
| `p03_vectors` | `bool[]` füllen und Sieb; `i64[]` füllen, Summe, Index, `sort`; `f64[]` füllen, Summe, Ändern |
| `p04_retain` | `Vectors::retain` und `dedup` über `i64[]`, `retain` über Objekte |
| `p05_generics` | Paare generisch gegen von Hand: Stapel und Zelle über `i64`, Bestwert über die Schranke `Comparable`, `Deque<i64>` (ohne C-Gegenstück) |
| `p06_generic_objects` | Paare mit einer Klasse als Typargument: Stapel von Objekten, Zählen über die Schranke (ohne C-Gegenstück) |
| `p07_prims` | xorshift mit `i64`, `ui64` und `ui32`; Hash über `byte[]` und `i64[]`; Rechnen mit `f32` und `f64`; je Phase eine eigene Funktion |
| `p08_lambdas` | Aufrufe über `Func` gegen direkte Aufrufe, Lambda in einer Schleife gegen den Rumpf an Ort und Stelle, `Vectors::count` und `any`, eine generische Funktion mit Lambda (ohne C-Gegenstück) |
| `p09_callbacks` | Rückrufe von C nach Cres (M35): eine C-Schleife ruft einen geliehenen und einen übernommenen Funktionswert, mit `i64`, mit erfasstem Zustand und mit `f64`; zum Vergleich der Aufruf von Cres nach C. Ein Projektordner, dessen C-Quelle der Compiler mitbaut |
