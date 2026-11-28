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
                      [--cresc EXE] [--json DATEI] [--timeout SEKUNDEN]
```

Das Skript baut jedes Programm mit `crescc build --release` und `crescc build` und das Vergleichsprogramm mit `cl /O2` (Windows) bzw. `gcc -O2` (sonst, oder `CC`). Es prüft, dass alle dieselbe Ausgabe liefern, und meldet den Median mehrerer Läufe, das Verhältnis release/C, das Verhältnis debug/release und deren geometrische Mittel. Ein Programm über der Zeitgrenze erscheint als `> T` und zählt nicht zu den Mitteln. Unter Windows in einer Entwicklerumgebung starten (`vcvars64.bat`), wie bei `crescc build`. Mit `--cresc` wird auch der Referenz-Interpreter gemessen. Die Bauergebnisse liegen in `bench/out/` (von git ignoriert).

Ohne Nebenlast messen und alten und neuen Stand abwechselnd vergleichen; die Ergebnisse schwanken von Lauf zu Lauf um einige Prozent.
