# Cres-Grammatik und Testlauf

[English](README.md)

Ausführbare Grammatik der Sprache Cres mit Testprogrammen.

## Inhalt

| Pfad | Zweck |
|---|---|
| `Cres.g4` | Grammatik im ANTLR4-Format (normativ) |
| `tools/preprocess.py` | Bedingte Kompilierung: löst `#if` / `#else` / `#endif` vor dem Parsen auf |
| `tools/run_tests.py` | Testlauf mit dem ANTLR-Parser |
| `tools/difftest.py` | Vergleicht den ANTLR-Parser und `crescc ast` an mutierten Programmen |
| `tools/spec_check.py` | Prüft die Spezifikation selbst: Verweise auf Regeln, Aussagen und Tests, Gleichheit der beiden Sprachfassungen (M55) |
| `tools/variants.py` | Schreibt die Konformitätstests in anderer Schreibweise (`parens`, `rename`, `order`, `fmt`); jedes Urteil muss gleich bleiben (Kapitel 14) |
| `tests/pos/*.cres` | Beispielprogramme, die akzeptiert werden müssen |
| `tests/neg/*.cres` | Programme, die abgelehnt werden müssen (erste Zeile `// Name: …`) |
| `tests/parse_probes/*.cres` | Programme, deren erste Anweisung als eine bestimmte Regel gelesen werden muss (`// Lesart: …`) |
| `../conformance/**/*.cres` | Konformitätstests der Spezifikation; hier wird nur die Syntax geprüft, auch bei den semantisch abzulehnenden Programmen |
| `gen/` | Aus `Cres.g4` erzeugter Python-Parser |
| [`test-report.txt`](test-report.de.txt) | Ausgabe eines früheren Testlaufs (November 2026); die heutigen Zahlen nennt `run_tests.py` am Ende |
| `examples/hello/cres.yaml` | Beispiel: Programm mit Abhängigkeit |
| `examples/mathlib/cres.yaml` | Beispiel: Bibliothek |

## Tests ausführen

Voraussetzung: Python 3 und das Paket `antlr4-python3-runtime` (Version 4.13.2).

```
pip install antlr4-python3-runtime==4.13.2
python3 tools/run_tests.py
```

Nach dem Bootstrap vergleicht `python tools/difftest.py [ANZAHL] [SEED]` die beiden Parser.

## Parser neu erzeugen

Nach einer Änderung an `Cres.g4` muss `gen/` neu erzeugt werden. Mit Node.js:

```
npm install antlr-ng
npx antlr-ng -Dlanguage=Python3 -o gen Cres.g4
```

Alternativ mit dem offiziellen ANTLR-Werkzeug (Java):

```
java -jar antlr-4.13.2-complete.jar -Dlanguage=Python3 -o gen Cres.g4
```

Der Parser in `gen/` wurde mit antlr-ng 1.0.10 erzeugt. Mit dem Java-Werkzeug ist diese Grammatik nicht getestet.
