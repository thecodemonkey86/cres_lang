# cresc – die Rust-Implementierung von Cres

[English](README.md)

Rust-Workspace mit der ersten Implementierung von Cres (Parser, Prüfung, Interpreter) und der Standardbibliothek in `std/`. Seit M23 ist `cresc` die unabhängige Gegenprobe: Der Compiler [`crescc`](../cres-compiler/README.de.md) ist die primäre Implementierung und sein Interpreter `cresi` die Referenz (R-12.3); jede Funktion von Sprache und Bibliothek wird auch in `cresc` umgesetzt, und die CI vergleicht beide (siehe „Cres Implementierungsplan“).

## Inhalt

| Pfad | Zweck |
|---|---|
| `crates/cres-syntax/src/preprocess.rs` | bedingte Kompilierung (`#if` … `#endif`), wie `cres-grammar/tools/preprocess.py` |
| `crates/cres-syntax/src/lexer.rs` | Lexer nach den Lexer-Regeln von `Cres.g4` |
| `crates/cres-syntax/src/ast.rs` | abstrakter Syntaxbaum |
| `crates/cres-syntax/src/parser.rs` | Parser: rekursiver Abstieg, Vorrangparser für Ausdrücke, Rücksetzen wo ANTLR mit voller Vorausschau entscheidet |
| `crates/cres-syntax/src/lib.rs` | Einstieg `cres_syntax::parse`, Prüfung der Ausdrucksanweisungen (R-8.12), Unit-Tests zum Vorrang |
| `crates/cres-syntax/src/desugar.rs`, `interp.rs`, `unparen.rs`, `dump.rs` | Umschreibung der Ketten (R-13.109 ff.), Formatangaben der Interpolation (R-13.115), Gruppierungsklammern (R-8.6), Textform des Syntaxbaums |
| `crates/cres-sema/src/` | Projekte und Verzeichnisse (`project.rs`, `yaml.rs`, `registry.rs`, `netreg.rs`), Deklarationen und Klassenregeln (`defs.rs`), Typen (`ty.rs`), Rümpfe mit Flussanalyse (`body.rs`), Flusszustand, Orte und Loans (`flow.rs`) |
| `crates/cres-sema/src/rt.rs` | Angaben der Prüfung für die Ausführung (`Program::rt`) |
| `crates/cres-interp/src/` | Interpreter: Werte und Besitzformen (`value.rs`), Ausführung, Freigabe, Exceptions, Sperren (`lib.rs`), Threads (`sync.rs`, `world.rs`), C-Anbindung (`ffi.rs`), Prozesse, Netz und TLS (`child.rs`, `net.rs`, `tls.rs`) |
| `std/cres/…` | Standardbibliothek als Cres-Quelltext (Kapitel 13), gemeinsam für `cresc` und `crescc`; eingebaute Methoden stehen dort mit dem Rumpf `fail("eingebaut")`, `cresc` führt sie in `crates/cres-interp/src/stdlib.rs` aus |
| `crates/cresc/src/conftest.rs` | semantischer Konformitätstestlauf `cresc test` |
| `crates/cresc/src/main.rs` | Kommandozeile |
| `crates/cresc/src/syntaxtest.rs` | Syntax-Testlauf mit denselben Fällen wie `cres-grammar/tools/run_tests.py` |
| [`test-report.txt`](test-report.de.txt) | Ausgabe eines früheren Syntax-Testlaufs (November 2026) |
| [`test-run.txt`](test-run.de.txt) | Ausgabe eines früheren semantischen Testlaufs (November 2026) |

## Bauen und testen

Voraussetzung: Rust (getestet mit 1.83). Für Aufrufe in C-Bibliotheken (Kapitel 15) nutzt der Interpreter die Crates `libloading` und `libffi`; `libffi` wird aus den Quellen gebaut und braucht einen C-Compiler. TLS läuft über SChannel unter Windows und OpenSSL unter Linux: `cres.tls` direkt (`windows-sys`, `openssl`), Verzeichnisse über HTTPS mit `native-tls`. Unter Linux müssen beim Bauen die Entwicklungsdateien von OpenSSL installiert sein. Weitere Crates braucht `cresc` nicht.

```
cargo build
cargo test
cargo run -- syntaxtest ..
```

`syntaxtest` liest aus dem Projektverzeichnis (`..`):

- `cres-grammar/tests/pos/*.cres` – müssen akzeptiert werden, teils mit mehreren Symbolsätzen
- `cres-grammar/tests/neg/*.cres` – müssen abgelehnt werden
- `cres-grammar/tests/parse_probes/*.cres` – die erste Anweisung muss als die angegebene Grammatikregel gelesen werden
- `conformance/**` – müssen syntaktisch gültig sein; ein abgelehnter Test darf nur in der mit `FEHLER` markierten Zeile scheitern

Einzelne Dateien parsen oder prüfen:

```
cargo run -- parse --symbols debug,linux DATEI.cres
cargo run -- check DATEI.cres|PROJEKTVERZEICHNIS
```

Konformitätstests semantisch prüfen (übersetzen oder ablehnen, Warnungen nur in `WARNUNG`-Zeilen; `-v` zeigt jeden Test):

```
cargo run -- test ..
```

Laufzeittests werden dabei in beiden Modi und im Prüfmodus ausgeführt (Ausgabe, Exit-Code, Fehlerausgabe). Jeder Laufzeittest läuft in einem frischen, leeren Arbeitsverzeichnis (V-14.3).

Vor den Tests eines Kapitels mit einem Ordner `native/` übersetzt der Testlauf jede Datei `native/*.c` zu einer gemeinsam genutzten Bibliothek in `native/build/` (`cl /LD` unter Windows, sonst `cc -shared`); unter Windows muss `test` deshalb in der MSVC-Umgebung laufen (`vcvars64.bat`). Laufzeittests solcher Projekte laufen als eigener Prozess `cresc run`, damit ein Absturz in C den Testlauf nicht beendet. Der Interpreter lädt vor `main` jede Bibliothek, die `extern`-Deklarationen nennen, und löst alle Symbole auf (R-15.12); im Releasemodus gilt eine fehlende Bibliothek oder ein fehlendes Symbol als Fehler beim Bauen.

Threads (Kapitel 16): Jeder Cres-Thread ist ein Thread des Betriebssystems mit eigenem Interpreter (`cres-interp/src/sync.rs`). Die Werte des Interpreters sind nicht threadfest; deshalb führt nur der Thread Cres-Code aus, der die Sperre des gemeinsamen Zustands hält (`world.rs`), und gibt sie beim Warten und regelmäßig bei Aufrufen und Schleifendurchläufen ab. Threads laufen hier also nicht parallel, anders als in Programmen aus `crescc`. Pools und begrenzte Bereiche halten ihre wartenden Aufgaben im gemeinsamen Zustand; endet eine Aufgabe, läuft die nächste im selben Thread des Betriebssystems. Ein Test mit `cres.sync` läuft dreimal je Modus, und die Invariantenprüfung von `--check-invariants` gilt nur für Programme ohne `cres.sync`.

Ein Programm ausführen; die Eingabe ist eine Datei oder ein Projektverzeichnis. `Console::readLine()` liest bei Bedarf von der Standardeingabe, auch aus einer Pipe oder Datei. Argumente nach dem zweiten `--` gehen an das Programm; ohne dieses `--` nur Wörter, die nicht mit `-` beginnen. `cresc --help` zeigt alle Befehle, `cresc --version` die Version. `check` schreibt Warnungen auf die Standardausgabe, `run` und `lock` auf die Standardfehlerausgabe (R-8.1).

```
cargo run -- run DATEI.cres|PROJEKTVERZEICHNIS -- eins zwei
cargo run -- run --release DATEI.cres
cargo run -- run --check-invariants DATEI.cres      # Prüfmodus: Invarianten I-1, I-2, I-4, I-5 aus Kapitel 5
cargo run -- tokens DATEI.cres              # Tokens, eine Zeile je Token (Vergleich mit cres-compiler)
cargo run -- pre debug,linux DATEI.cres     # bedingte Kompilierung angewendet
cargo run -- ast debug,linux DATEI.cres     # Syntaxbaum in Textform (cres-syntax/src/dump.rs)
cargo run -- project std PFAD              # geladene Projekte, Dateien, Meldungen (--release vor std)
cargo run -- defs std PFAD                 # Deklarationstabellen und Meldungen der Deklarationsphase
cargo run -- diagnose std PFAD               # alle Meldungen der Prüfung mit Warnungen und Begründungen
cargo run -- lock PROJEKT                  # Abhängigkeiten aus dem Verzeichnis auflösen, cres.lock schreiben (--stdout: nur ausgeben)
```

Eine Meldung nennt die verletzte Regel und, wo es hilft, die Regeln, die den Verstoß begründen:

```
n03_assignment_invalidates_narrowing.cres:26:8: Error [R-6.2, R-6.11] z has nullable type Node? and has not been checked here
```

## Gleichwertigkeit mit der Grammatik

Der Python-Testlauf (`cres-grammar/tools/run_tests.py`) prüft dieselben Fälle mit dem aus `Cres.g4` erzeugten ANTLR-Parser. Zusätzlich vergleicht der Differenztest beide Parser an zufällig mutierten Programmen:

```
cd ..
py cres-grammar/tools/difftest.py 3000 2
```

Stand 21.11.2026: 9 600 Mutanten mit drei Seeds, kein Unterschied in Annahme oder Ablehnung, die erste Fehlerzeile stimmt in allen abgelehnten Fällen überein.

## Vergleich mit dem FCres-Modell

`fr-model/compare.py` übersetzt FCres-Programme in Cres und prüft, ob `cresc` sie genauso annimmt oder ablehnt wie das Modell (braucht `target/debug/cresc`):

```
cd ../fr-model
py -X utf8 compare.py 5000
```

Stand 21.11.2026: keine Abweichung bei allen übersetzbaren handgeschriebenen Programmen und 4466 übersetzbaren von 5000 Zufallsprogrammen (`fr-model/comparison-report.txt`).
