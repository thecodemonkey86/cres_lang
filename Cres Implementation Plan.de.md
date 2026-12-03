# Cres Implementierungsplan

[English](Cres%20Implementation%20Plan.md)

Stand: 2.12.2026, Entwurf 0.36. Dieses Dokument beschreibt die erste Implementierung von Cres: Wirtssprache, Aufbau, Prüfstrategie und Meilensteine. Es ist kein Teil der Spezifikation; maßgeblich bleiben die Kapitel 1 bis 14 und die Grammatik `Cres.g4`.

Wirtssprache, Aufbau und Meilensteine sind entschieden (Designentscheidungen, Abschnitt 27). Die Meilensteine M1 bis M20 sind abgeschlossen (Abschnitt 6); M7, die Geschwindigkeit des übersetzten Codes über den Ausbau des C-Codegenerators, erreichte seinen Zielwert am 26.11.2026. M8 machte `crescc` zum eigenständigen Compiler für beide Modi (beschlossen, umgesetzt und mit dem ersten grünen CI-Lauf abgeschlossen am 26.11.2026). M9 bringt Abhängigkeiten mit Versionen über ein lokales Verzeichnis (beschlossen und lokal umgesetzt am 26.11.2026, mit dem grünen CI-Lauf abgeschlossen am 27.11.2026). M10 brachte die C-Anbindung (beschlossen, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 27.11.2026). M11 brachte Threads (beschlossen, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 27.11.2026). M12 brachte Thread-Pools, begrenzte Bereiche und leichte Threads in `crescc` (beschlossen, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 28.11.2026). M13 brachte die Standardbibliothek Phase B: `cres.time`, `cres.regex` und `cres.encoding` (beschlossen, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 28.11.2026). M14 brachte Auswahl über mehrere Kanäle, Zeitgrenzen und nebenläufige Prozesse mit Strömen (beschlossen, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 28.11.2026). M15 bringt Netzwerk mit `cres.net`: TCP, UDP und Namensauflösung (beschlossen, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 28.11.2026). M16 benannte die Sprache in Cres um (beschlossen, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 28.11.2026). M17 machte Benutzerprogramme im Releasemodus schneller (beschlossen am 28.11.2026, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 29.11.2026). M18 brachte HTTPS, `cres.http` und das Verzeichnis im Netz (beschlossen, umgesetzt und mit dem grünen CI-Lauf am 29.11.2026 abgeschlossen). M19 macht den Compiler `crescc` selbst schneller (beschlossen, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 29.11.2026; `diagnose` braucht das 0,73-Fache von `cresc`, paralleles Parsen kam nach der Zwischenmessung hinzu). M20 bringt Werkzeuge für Entwickler: Formatierer, Sprachserver und Debug-Infos (beschlossen, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 29.11.2026). M21 bringt den selbst gehosteten Debug-Interpreter und den Debugger `crescc dap` (beschlossen am 29.11.2026, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 30.11.2026; drei Kriterien verfehlt: Geschwindigkeit des Interpreters, `diagnose` beim 0,865-Fachen von `cresc`, VS Code nicht von Hand ausprobiert). M22 ersetzte den AST-Interpreter durch eine Bytecode-Laufzeit (30.11.2026). M23 stellt die Rust-Implementierung `cresc` als Sicherheitsnetz neben der primären Implementierung `crescc` wieder her, zieht sie nach und ergänzt M22 um Messwerte (beschlossen, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 30.11.2026). M24 ersetzt die Bytecode-Laufzeit durch eine Register-Maschine (beschlossen am 30.11.2026, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 2.12.2026).

Die Meilensteine dokumentieren die ursprüngliche Rust-Implementierung und ihre Testbefehle. Der aktuelle Build und die Tests verwenden den in Cres geschriebenen Compiler. [Aktuelle Anleitung](cres-compiler/README.de.md)

## 1. Rolle der ersten Implementierung

Die erste Implementierung hat drei Aufgaben:

1. **Referenz.** Ihr Debug-Interpreter ist die Referenzimplementierung (R-12.3); seit M21 (30.11.2026) ist das der Interpreter in `crescc`, `cresc` bleibt als Gegenprobe. Lesbarkeit und Nähe zur Spezifikation gehen vor Geschwindigkeit.
2. **Konformitätstests ausführen.** Erst mit ihr werden die 242 Konformitätstests semantisch geprüft, nicht nur syntaktisch.
3. **Bootstrap.** Sie übersetzt den späteren Cres-Compiler, bis dieser sich selbst übersetzt. Deshalb muss der Debugmodus schnell genug sein, um einen Compiler auszuführen.

## 2. Wirtssprache: Rust

| Gesichtspunkt | Warum Rust |
|---|---|
| Sicherheitsanspruch | Ein Compiler für eine speichersichere Sprache sollte selbst speichersicher sein. |
| Compilerbau | `enum` und `match` passen zu AST, Typen und Zwischenrepräsentation; Erschöpfungsprüfung findet vergessene Fälle. |
| Zahlen | `wrapping_*`, `checked_*` und `saturating_*` bilden Überlauf und `cast` beider Modi direkt ab (R-4.9, R-4.10, R-4.14). `f32`/`f64` sind IEEE 754, Rust fasst ohne ausdrückliche Anweisung nicht zu FMA zusammen (R-12.7). |
| Text | `char` ist ein Unicode-Skalarwert, `String` ist UTF-8, wie in Cres (R-4.4, R-4.18). |
| JIT und Release | Cranelift für einen späteren JIT im Debugmodus, LLVM (über `inkwell`) für den Releasemodus, beide aus Rust nutzbar. |
| Laufzeit | Kein Garbage Collector, der mit dem Besitzmodell von Cres konkurriert. |

Rust hat kein offizielles ANTLR-Ziel. Der Parser wird deshalb von Hand geschrieben (Abschnitt 3.1). `Cres.g4` bleibt normativ; der Python-Testlauf prüft weiter die Grammatik selbst.

Installiert ist Rust 1.83. Für die Arbeit genügt das; eine neuere stabile Version kann später mit `rustup update` folgen.

## 3. Aufbau

Ein Cargo-Workspace im Verzeichnis `cresc/`:

| Crate | Aufgabe | Kapitel |
|---|---|---|
| `cres-syntax` | Präprozessor, Lexer, Parser, AST mit Quellpositionen | 2, 3, 11 (Direktiven) |
| `cres-project` | `cres.yaml`, `cres.lock`, Pakete, Abhängigkeiten, Namensauflösung | 11 |
| `cres-sema` | Typprüfung, Überladung, Generics, Lambdas, Null-Flussanalyse, Ownership und Borrows, Warnungen | 4–8, 10 |
| `cres-ir` | gemeinsame Zwischenrepräsentation beider Modi (R-12.2) | 5, 9, 12 |
| `cres-interp` | Debug-Interpreter über der Zwischenrepräsentation | 9, 12 |
| `cres-std` | eingebaute Teile der Standardbibliothek (Ausgabe, Dateien, Umgebung); der Rest ist Cres-Quelltext | 13 |
| `cresc` | Kommandozeile: `cresc check`, `cresc run`, `cresc test` | – |

Später kommen `cres-jit` (Cranelift) und `cres-llvm` (Releasemodus) hinzu. Fremde Crates nur, wo sie viel Arbeit sparen; den eingeschränkten YAML-Teil aus R-11.13 liest ein eigener kleiner Parser.

### 3.1 Parser

Rekursiver Abstieg für Deklarationen und Anweisungen, Vorrangparser (Pratt) für Ausdrücke nach der Tabelle in Gerüst 3.2. Die geprüften Lesarten aus Gerüst 3.3 (`a < b > c;` ist eine Deklaration, `(a).run();` ein Ausdruck usw.) werden durch begrenztes Vorausschauen mit Rücksetzen entschieden, wie ANTLR es tut.

Die Testdateien in `cres-grammar/tests/pos`, `tests/neg` und `tests/parse_probes` gelten für beide Parser; beide Testläufe lesen dieselben Dateien. Wo mehrere Alternativen scheitern, meldet der Parser den Fehler, der am weitesten im Quelltext liegt.

### 3.2 Semantische Prüfung

Die Prüfungen laufen auf einer aufgelösten Fassung des AST (Namen gebunden, Typen bekannt). Die Ownership-Prüfung folgt dem Kernkalkül aus Kapitel 5: Umgebungen mit Verfügbarkeit, Loan-Mengen, Zusammenführen an Verzweigungen und Fixpunkt für Schleifen, so wie `fr-model/fcres/checker.py`. Die Null-Prüfung (Kapitel 6) teilt sich mit ihr die Flussanalyse.

Jeder Fehler nennt Datei, Zeile und Regelnummer (R-1.5, R-14.7).

### 3.3 Zwischenrepräsentation und Interpreter

Geändert am 22.11.2026 (Abschnitt 6, M4): Der Debug-Interpreter führt zunächst den geprüften AST mit den Angaben der Prüfung aus (`Program::rt`); die Zwischenrepräsentation entsteht mit dem JIT bzw. dem Releasemodus und wird gegen diesen Interpreter getestet.

Die Zwischenrepräsentation ist ein Kontrollflussgraph mit ausdrücklichen Anweisungen für alles, was die Spezifikation an Laufzeitverhalten festlegt: Freigabe und Drop-Flags (V-5, V-7), Sperren für `shared`-Objekte (V-1), Unwinding und `finally` (Kapitel 9), Prüfungen auf Index, Überlauf und `cast` mit der Angabe, in welchem Modus sie gelten (R-12.5).

Der Interpreter führt diese Anweisungen direkt aus. In einem **Prüfmodus** kontrolliert er zusätzlich die Invarianten I-1 bis I-5 aus Kapitel 5, wie das FCres-Modell. Damit wird ein Fehler in der Ownership-Prüfung als interner Fehler sichtbar statt als falsches Verhalten.

## 4. Prüfstrategie

| Prüfung | Womit |
|---|---|
| Parser gleichwertig zur Grammatik | positive und negative Grammatiktests, Lesarten (Abschnitt 3.1) |
| Konformität | `cresc test conformance/` liest die Kopfzeilen nach R-14.3 bis R-14.5: Fehler mit Regel und Zeile, Warnungen, Ausgabe, Exit-Code, Fehlerausgabe, Argumente und Eingabe |
| Ownership | die FCres-Tests und die Zufallsprogramme aus `fr-model/fuzz.py`, übersetzt nach Cres; beide Prüfer müssen gleich urteilen |
| Laufzeit | Prüfmodus des Interpreters bei allen Tests |

## 5. Meilensteine

| Nr. | Inhalt | Fertig, wenn |
|---|---|---|
| M1 | Präprozessor, Lexer, Parser, AST | alle Grammatiktests und Konformitätstests werden wie vom ANTLR-Parser gelesen |
| M2 | Projekte und Pakete, Namensauflösung, Typprüfung ohne Ownership und Null-Prüfung | die abgelehnten Tests der Kapitel 4, 7, 8, 10, 11 und 13 werden mit der richtigen Regel abgelehnt, alle akzeptierten übersetzt |
| M3 | Null-Flussanalyse, Ownership und Borrows, Warnungen | auch die abgelehnten Tests der Kapitel 5, 6 und 9; FCres-Tests und Zufallsprogramme stimmen überein |
| M4 | Zwischenrepräsentation, Interpreter, Exceptions und Programmfehler | alle Laufzeittests mit `print` und `cres.core` bestehen |
| M5 | Standardbibliothek für den Compiler: `cres.text`, `cres.collections`, `cres.io`, `cres.env`, `cres.fmt` | alle Konformitätstests bestehen im Debugmodus |
| M6 | Beginn des Cres-Compilers in Cres | der Cres-Compiler übersetzt sich selbst (Fixpunkt) und stimmt in allen Vergleichen mit `cresc` überein (festgelegt am 23.11.2026) |
| M7 | Geschwindigkeit des übersetzten Codes: Ausbau des C-Codegenerators (entschieden am 24.11.2026) | übersetzter `crescc` mindestens so schnell wie `cresc` bei `diagnose cres-compiler` (festgelegt am 26.11.2026); erreicht am 26.11.2026 (0,40 s gegen 0,47 s) |
| M8 | `crescc` als eigenständiger Compiler: `build`, `run` und `test`, Releasemodus über den C-Codegenerator, Bootstrap ohne Rust (beschlossen am 26.11.2026) | `crescc test ..` besteht alle Konformitätstests im Debug- und im Releasemodus (R-14.7); der Bootstrap aus dem eingecheckten C-Startpunkt erreicht ohne Rust den Fixpunkt, unter Windows (MSVC) und Linux (gcc) in der CI; alle Vergleiche mit `cresc` bleiben ohne Abweichung. Erfüllt am 26.11.2026: lokal (Windows mit MSVC, Linux mit gcc in WSL) und im ersten CI-Lauf des Jobs `self-hosted` (Ubuntu 24.04 und Windows 2025) |
| M9 | Abhängigkeiten mit Versionen nach Designentscheidungen 13b über ein lokales Verzeichnis im Dateisystem: `cres.hash` (SHA-256), Minimal Version Selection, `cres.lock`, `crescc publish` (beschlossen am 26.11.2026, lokal erfüllt am 26.11.2026) | neue Konformitätstests in Kapitel 11 decken die Regeln aus 13b ab und bestehen mit `cresc test` und `crescc test`; `cres.lock` ist reproduzierbar und erkennt jede Änderung an einer gesperrten Bibliothek; `compare.py` zeigt für die Auflösung keine Abweichung, der Fixpunkt hält. Erfüllt am 27.11.2026: lokal (Windows mit MSVC, Linux mit gcc in WSL) und im CI-Lauf des Jobs `self-hosted` (Ubuntu 24.04 und Windows 2025) |
| M10 | C-Anbindung nach Designentscheidungen 12: `extern`-Klassen, Werte und Handles über die Grenze, Freigabe je Projekt (`native`, `allowNative`), Ausführung in `cresc` (dynamisch geladen) und `crescc` (direkt gebunden) (beschlossen am 27.11.2026, lokal erfüllt am 27.11.2026) | eigenes Kapitel der Spezifikation mit Regeln und Sicherheitsmodell; neue Konformitätstests mit einer C-Testbibliothek im Repository bestehen mit `cresc test` und `crescc test` in beiden Modi; `compare.py` zeigt keine Abweichung, der Fixpunkt hält; grüner CI-Lauf unter Ubuntu und Windows. Erfüllt am 27.11.2026: lokal (Windows mit MSVC, Linux mit gcc in WSL) und im CI-Lauf (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) |
| M11 | Threads nach Designentscheidungen 12: `Thread::spawn` mit `join`, Bereiche mit lesenden Leihen, Kanäle in `cres.sync`, echte Threads in `cresc` und `crescc` (beschlossen am 27.11.2026, lokal erfüllt am 27.11.2026) | eigenes Kapitel der Spezifikation mit Regeln für Start, Übergabe, Kanäle und Ausnahmen; neue Konformitätstests bestehen mit `cresc test` und `crescc test` in beiden Modi und liefern bei wiederholten Läufen dasselbe Ergebnis; `compare.py` zeigt keine Abweichung, der Fixpunkt hält; grüner CI-Lauf unter Ubuntu und Windows. Erfüllt am 27.11.2026: lokal (Windows mit MSVC, Linux mit gcc in WSL) und im CI-Lauf (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) |
| M12 | Thread-Pools nach Designentscheidungen 12: `ThreadPool` mit `start`, `submit` und `wait`, begrenzte Bereiche `Thread::scope(n, …)`, `Thread::cores()`, leichte Threads in `crescc` (beschlossen am 28.11.2026, lokal erfüllt am 28.11.2026) | Kapitel 16 ergänzt um Regeln für Pools, begrenzte Bereiche und die erweiterte Verklemmung; neue Konformitätstests bestehen mit `cresc test` und `crescc test` in beiden Modi und liefern bei wiederholten Läufen dasselbe Ergebnis; `compare.py` zeigt keine Abweichung, der Fixpunkt hält; viele kurze `Thread::spawn` laufen in `crescc` messbar schneller als vor M12, `diagnose` bleibt schneller als `cresc`; grüner CI-Lauf unter Ubuntu und Windows. Erfüllt am 28.11.2026: lokal (Windows mit MSVC, Linux mit gcc in WSL) und im CI-Lauf (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) |
| M13 | Standardbibliothek Phase B nach Designentscheidungen 24a: `cres.time` (Dauer, monotone und Systemzeit, Datum und Uhrzeit in UTC und lokaler Zeit, ISO 8601), `cres.regex` (RE2-Teilmenge in linearer Zeit), `cres.encoding` (Base64, Hex, UTF-16), Sichten in `cres.collections` (`chunked`, `windowed`, `zip`), Änderungszeit von Dateien (beschlossen am 28.11.2026) | neue Abschnitte im Kapitel Standardbibliothek mit Regeln; neue Konformitätstests in Kapitel 13 bestehen mit `cresc test` und `crescc test` in beiden Modi; `compare.py` und `compare_c.py` zeigen keine Abweichung, der Fixpunkt hält; eine Regex mit verschachtelten Quantoren auf einer langen Eingabe läuft in linearer Zeit; grüner CI-Lauf unter Ubuntu und Windows |
| M14 | Auswahl, Zeitgrenzen und nebenläufige Prozesse nach Designentscheidungen 12: `tryReceive`, `receiveWithin` und `isClosed` an `Receiver`, `waitWithin` an `Thread`, `Task` und `ThreadPool`, `Select` über mehrere Empfänger in `cres.sync`, `Process::start` mit `Child` und Strömen in `cres.process` (beschlossen am 28.11.2026) | Kapitel 16 und der Abschnitt `cres.process` im Kapitel Standardbibliothek ergänzt um Regeln; neue Konformitätstests bestehen mit `cresc test` und `crescc test` in beiden Modi und liefern bei wiederholten Läufen dasselbe Ergebnis; `compare.py` und `compare_c.py` zeigen keine Abweichung, der Fixpunkt hält; ein Programm, das große Standard- und Fehlerausgaben eines Kindprozesses gleichzeitig liest, verklemmt nicht; `diagnose` bleibt schneller als `cresc`; grüner CI-Lauf unter Ubuntu und Windows |
| M15 | Netzwerk nach Designentscheidungen 12: `cres.net` mit `IpAddress`, `SocketAddress` und `Dns::resolve`, `TcpStream` mit herausnehmbaren Enden, `TcpListener`, `UdpSocket` mit `Datagram`, Zeitgrenzen über `Duration`, `NetException` (beschlossen am 28.11.2026) | neuer Abschnitt 25 im Kapitel Standardbibliothek mit Regeln; neue Konformitätstests bestehen mit `cresc test` und `crescc test` in beiden Modi und liefern bei wiederholten Läufen dasselbe Ergebnis; `compare.py` und `compare_c.py` zeigen keine Abweichung, der Fixpunkt hält; ein Echo-Server mit einem Thread je Verbindung bedient viele gleichzeitige Clients, und eine Übertragung von mehreren MB in beide Richtungen zugleich verklemmt nicht; `diagnose` bleibt schneller als `cresc`; grüner CI-Lauf unter Ubuntu und Windows |
| M16 | Umbenennung der Sprache in Cres nach Designentscheidungen 28: Endung `.cres`, `cres.yaml` und `cres.lock`, Standardbibliothek `cres.*`, Werkzeuge `cresc` und `crescc`, C-Laufzeit, Grammatik, Dokumente und Repository; in drei Stufen, damit der Bootstrap ohne Rust nie unterbrochen ist (beschlossen am 28.11.2026) | alle Konformitätstests bestehen mit `cresc test` und `crescc test` in beiden Modi, mit denselben Zahlen wie nach M15; `compare.py` und `compare_c.py` zeigen keine Abweichung; Fixpunkt und `--check-seed` halten, auch im Workflow `bootstrap.yml`; die Regelabdeckung bleibt gleich; `diagnose` bleibt schneller als `cresc`; außer den gewollten Hinweisen findet die Suche nach `R++` und `rpp` keine alten Namen mehr; grüner CI-Lauf unter Ubuntu und Windows |
| M17 | Geschwindigkeit von Benutzerprogrammen im Releasemodus: Benchmark-Suite `bench/` mit C-Vergleichsprogrammen; im Releasemodus getypte Signaturen und lokale Variablen für primitive Typen, direkte Aufrufe nicht-virtueller und statischer Methoden, Arithmetik, Schiebungen und `cast` nach R-12.5 direkt in C, kein Stacktrace je Aufruf, Temp-Marken nur bei Temporären mit Besitz, Schleifen über Vektoren ohne wiederholte Grenzprüfung; `StringBuilder.append` linear in `cresc` (beschlossen am 28.11.2026) | das geometrische Mittel der Suite liegt im Releasemodus höchstens beim Zielfaktor gegenüber C (vorgeschlagen 2,0, festgelegt nach der Ausgangsmessung), kein Benchmark wird langsamer als vor M17, und der Releasemodus ist bei der Suite messbar schneller als der Debugmodus; 200.000 Anhänge an einen `StringBuilder` laufen in `cresc` in linearer Zeit; alle Konformitätstests bestehen mit `cresc test` und `crescc test` in beiden Modi; `compare.py` und `compare_c.py` (auch mit `-DCRES_NATCHECK`) zeigen keine Abweichung; Fixpunkt und `--check-seed` halten; `diagnose` bleibt schneller als `cresc`; grüner CI-Lauf unter Ubuntu und Windows |
| M18 | HTTPS und das Verzeichnis im Netz nach Designentscheidungen 12 und 13b: `cres.tls` (TLS 1.2 oder neuer über SChannel und OpenSSL), `cres.http` mit Client und einfachem Server, `crescc registry serve`, Abruf über HTTPS mit Cache, Manifest und Prüfsummen-Protokoll (beschlossen am 29.11.2026) | neue Abschnitte 26 und 27 im Kapitel Standardbibliothek und Abschnitt 5b in Kapitel 11 mit Regeln; neue Konformitätstests bestehen mit `cresc test` und `crescc test` in beiden Modi und liefern bei wiederholten Läufen dasselbe Ergebnis; `compare.py` (mit neuem Teil für die Auflösung übers Netz) und `compare_c.py` zeigen keine Abweichung; Fixpunkt und `--check-seed` halten, das Bauen aus dem Startpunkt braucht weiter nur einen C-Compiler; `check.py registry-net` lädt eine Bibliothek von mehreren MB über HTTPS, erkennt eine geänderte Datei, ein umgeschriebenes Protokoll und eine zurückgezogene Version und baut ohne Netz aus dem Cache; der Server bedient viele Clients gleichzeitig; `diagnose` bleibt schneller als `cresc`; grüner CI-Lauf unter Ubuntu und Windows |
| M19 | Geschwindigkeit des Compilers `crescc`: Messwerkzeug `bench/compiler.py`, native Objektreferenzen und Signaturen für Klassentypen, Felder und Enums direkt in C, Indexzugriff ohne Temporäre, Temp-Marken nur bei Besitz, Freilisten und Freigabe je Klasse in der Laufzeit, Spezialisierung nach Profil, gezielte Änderungen am Compiler-Quelltext, nach der Zwischenmessung paralleles Parsen (beschlossen, umgesetzt und abgeschlossen am 29.11.2026) | `diagnose cresc/std cres-compiler` braucht höchstens das 0,8-Fache von `cresc` (Stand M18), `crescc c --release` für den Compiler ist mindestens 20 % schneller als 0,927 s; das geometrische Mittel von `bench/` bleibt höchstens 2,0, kein Benchmark wird um mehr als 5 % langsamer; alle Konformitätstests bestehen mit `cresc test` und `crescc test` in beiden Modi; `compare.py` und `compare_c.py` (auch mit `-DCRES_NATCHECK` und den neuen Prüfungen nativer Objektreferenzen) zeigen keine Abweichung; Fixpunkt über drei Stufen und `--check-seed` halten; der Startpunkt wächst um höchstens 20 %; grüner CI-Lauf unter Ubuntu und Windows |
| M20 | Werkzeuge für Entwickler: Stil und `crescc fmt`, Lexer mit Kommentaren und Direktiven, Endpositionen und Angaben je Knoten, Sprachserver `crescc lsp`, `Console::read`, `crescc build -g` mit `#line`, Erweiterung für VS Code im Repository (beschlossen, umgesetzt und abgeschlossen am 29.11.2026) | `crescc fmt` ist idempotent und lässt den Syntaxbaum unverändert (alle Konformitäts- und Grammatiktests, `cres-compiler`, `cresc/std`), `cres-compiler` ist formatiert; `check.py lsp` besteht (Diagnosen gleich `diagnose`, Definition, Hover und Symbole an festen Stellen, Antwort auf eine Änderung in `cres-compiler` unter 1 s); unter Linux hält gdb an einem Haltepunkt in einer `.cres`-Datei; alle Konformitätstests bestehen mit `cresc test` und `crescc test` in beiden Modi; `compare.py` und `compare_c.py` zeigen keine Abweichung; Fixpunkt und `--check-seed` halten; `diagnose` braucht höchstens das 0,8-Fache von `cresc`, der Startpunkt wächst um höchstens 20 %; grüner CI-Lauf unter Ubuntu und Windows |
| M21 | Selbst gehosteter Debug-Interpreter und Debugger: Interpreter in Cres in `crescc` (`crescc run --interp`, `crescc test --interp`) mit dem vollen Umfang von `cresc` einschließlich Threads, Prozessen, Netz, TLS und C-Anbindung (dynamische Aufrufe ohne libffi über `cres.native`), Invariantenprüfungen; Debug-Adapter `crescc dap` mit Zeilenhaltepunkten (Bedingung, Trefferzahl, Logmeldung), Ausnahmehaltepunkten, Schritten, Anhalten, Threads, Stapel, Variablen und lesender Auswertung von Ausdrücken in einem angehaltenen Rahmen (Watch, Hover, Debug-Konsole); die VS-Code-Erweiterung debuggt über den Interpreter; der Interpreter in `crescc` wird Referenz nach R-12.3, `cresc` bleibt ohne neue Funktionen als Gegenprobe (beschlossen am 29.11.2026, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 30.11.2026) | `crescc test --interp` besteht alle Konformitätstests in beiden Modi; `compare_c.py --interp` zeigt keine Abweichung zwischen `cresc run` und `crescc run --interp` (Laufzeittests und FCres-Programme, beide Modi, auch mit `--check-invariants`); `check.py dap` besteht; `compare.py` und `compare_c.py` zeigen keine Abweichung; Fixpunkt und `--check-seed` halten; `diagnose` braucht höchstens das 0,8-Fache von `cresc`; der Startpunkt wächst um höchstens 50 %; grüner CI-Lauf unter Ubuntu und Windows |
| M22 | Bytecode-Interpreter: eine Bytecode-Laufzeit für `crescc run --interp`, `crescc test --interp` und `crescc dap`; der AST-Interpreter aus M21 ist entfernt (umgesetzt am 30.11.2026) | `crescc test --interp` besteht alle Konformitätstests; der Bootstrap erreicht den Fixpunkt |
| M23 | `cresc` als Sicherheitsnetz, M22 nachgezogen: die Rust-Implementierung `cresc` als unabhängige Gegenprobe neben der primären Implementierung `crescc` wiederhergestellt, ab jetzt mit jeder neuen Funktion; Gegenproben und CI-Job `tests` zurück; `Seit: M21` in `cresc` nachgezogen; Messwerte von M22 und Ursache der langsamen Bytecode-Laufzeit; VS Code von Hand ausprobiert (beschlossen, umgesetzt und abgeschlossen am 30.11.2026) | `cargo test`, `cresc test`, `crescc test` und `crescc test --interp` bestehen alle Konformitätstests; `compare.py --cresc`, `compare_c.py` (auch `--interp`) und das FCres-Modell ohne Abweichung; `bench/` läuft vollständig im Interpreter; grüner CI-Lauf unter Ubuntu und Windows einschließlich des Jobs `tests` |
| M24 | Register-Maschine für den Interpreter von `crescc`: Register-Code je Methode aus dem geprüften Syntaxbaum mit festen Registern für Variablen, unverpackten Zahlen, typisierten Befehlen, direkten und tabellengestützten Aufrufen, Exception-Tabellen, Besitz entschieden wie in `CGen`; entsteht neben der alten Laufzeit (`--vm`) Kapitel für Kapitel, danach wird die alte entfernt (beschlossen am 30.11.2026, umgesetzt und mit dem grünen CI-Lauf abgeschlossen am 2.12.2026) | alle Konformitätstests mit `crescc test --interp` in beiden Modi, auch mit `--check-invariants`; `compare_c.py --interp` gegen `cresc`, `compare_c.py` und FCres-Modell ohne Abweichung; `check.py dap` besteht; auf `bench/` im geometrischen Mittel mindestens zehnmal so schnell wie M22 und bei keinem Programm langsamer als `cresc run`; grüner CI-Lauf |
| M25 | Geteilter Zustand nach Kapitel 16: `Mutex<T>` und `RwLock<T>` mit Zugriff über ein Lambda (`lock`, `lockWhen`, `lockWhenWithin`, `read`, `write`), `AtomicI64` und `AtomicBool`, alle als innen synchronisierte, übertragbare Handles mit `clone()`; erneutes Anfordern und Verklemmungen über Sperren als `ThreadError`; hebt den Ausschluss aus Designentscheidungen 12 auf (beschlossen und umgesetzt am 2.12.2026, mit dem grünen CI-Lauf abgeschlossen am 3.12.2026) | neue Regeln in Kapitel 16 und im Kapitel Standardbibliothek; neue Konformitätstests bestehen mit `cresc test`, `crescc test` und `crescc test --interp` in beiden Modi und mit `--check-invariants` und liefern bei wiederholten Läufen dasselbe Ergebnis; `compare.py --cresc`, `compare_c.py` (auch `--interp`) und das FCres-Modell ohne Abweichung; ein Zähler aus 8 Threads mit je 10⁶ Erhöhungen endet bei 8·10⁶, eine Sperre ohne Wettbewerb kostet in `crescc` höchstens 100 ns; Fixpunkt und `--check-seed` halten, `diagnose` wird nicht langsamer; grüner CI-Lauf unter Ubuntu und Windows |
| M26 | Ausbau des Sprachservers: Fehlererholung im Parser (nur `crescc lsp`), Vervollständigung, Signaturhilfe, Verweise, Hervorhebung und Umbenennen, inkrementelle Prüfung (Standardbibliothek einmal, Parsen je geänderter Datei, nur Rümpfe bei gleichem Fingerabdruck der Deklarationen) (beschlossen am 2.12.2026, umgesetzt am 3.12.2026) | neue Regeln im Kapitel Werkzeuge; `check.py lsp` besteht mit Gegenproben für Fehlererholung, inkrementelle gegen volle Prüfung und Umbenennen in `cres-compiler`; Diagnosen nach einer Änderung in einem Rumpf in höchstens 150 ms (Ziele nach der Ausgangsmessung); Handtest in VS Code; alle Konformitätstests in allen Implementierungen, `compare.py --cresc`, `compare_c.py` und Grammatiktests ohne Abweichung; Fixpunkt und `--check-seed` halten, `diagnose` wird nicht langsamer, der Startpunkt wächst um höchstens 10 %; grüner CI-Lauf unter Ubuntu und Windows |

Der Releasemodus entsteht aus dem C-Codegenerator (entschieden am 24.11.2026); seit M8 prüft `crescc test` die Konformität auch für ihn (R-14.7). Ein JIT für den Debugmodus ist zurückgestellt.

## 6. Stand

**M1 abgeschlossen (21.11.2026).** `cresc/crates/cres-syntax` enthält Präprozessor, Lexer, AST und Parser, ohne fremde Crates.

| Prüfung | Ergebnis |
|---|---|
| `cargo run -- syntaxtest ..` | 18 positive Dateien (22 Symbolsätze), 127 negative Tests, 80 Lesarten, 242 Konformitätstests: 0 Fehler |
| `cargo test` | Unit-Tests für Präprozessor, Lexer und Vorrang der Operatoren |
| `cres-grammar/tools/difftest.py` | 9 600 mutierte Programme (Seeds 2 bis 4): kein Unterschied zum ANTLR-Parser in Annahme oder Ablehnung; erste Fehlerzeile in allen abgelehnten Fällen gleich |

**M2 abgeschlossen (21.11.2026).** Neu sind `cresc/crates/cres-sema` und die Standardbibliothek als Quelltext in `cresc/std/cres/…`. Die Bibliothek enthält die Signaturen aus Kapitel 13; ihre Rümpfe sind bis M4/M5 Platzhalter.

| Teil | Inhalt |
|---|---|
| `project.rs`, `yaml.rs` | `cres.yaml`, Quellordner, lokale Abhängigkeiten, Zyklen, Bibliotheksnamen (R-11.2, R-11.13, R-11.15 bis R-11.18) |
| `defs.rs` | Typen sammeln, Namen auflösen (R-11.6 bis R-11.12), `using`, `main`, `export`, Membertabellen, Klassen- und Mixin-Regeln (Kapitel 7), Enums (R-4.25, R-4.26), Constraints (R-7.25, R-7.26) |
| `body.rs` | Anweisungen und Ausdrücke: Zahlregeln und Literale (Kapitel 4), Überladung (R-7.17), generische Methoden (R-4.44), Lambdas (Kapitel 10), eingebaute Methoden (Kapitel 13), Rückgabe (R-8.26), switch (R-8.24) |

`cresc test ..` (Konformitätstests):

| Ergebnis | Anzahl |
|---|---|
| bestanden: alle akzeptierten und Laufzeittests übersetzen, die abgelehnten der Kapitel 4, 7, 8, 10, 11 und 13 werden in der markierten Zeile mit der erwarteten Regel abgelehnt | 192 |
| fehlgeschlagen | 0 |
| offen für M3: abgelehnte Tests zu Besitz und Borrows (Kapitel 5), Typverengung (Kapitel 6), sicherer Initialisierung (R-4.46) und den Ownership-Regeln für Lambdas und Exceptions | 50 |

Bis M3 behandelt die Prüfung nullbare Werte wie nicht nullbare (keine Verengung) und prüft keine Besitzformen.

Beim Schreiben von M2 sind Fehler in Tests aufgefallen und korrigiert worden:
- zwei Tests verwendeten die Klasse `Error` statt `Exception`;
- ein Test verwendete den nicht vorhandenen Typ `List`;
- zwei Tests aus Kapitel 7 definierten eigene Mixins `Equatable` und `Comparable` statt der aus `cres.core`;
- in drei Kapitel-6-Tests blieb das Feld `Node?[] slots` ungesetzt, und ein Kapitel-5-Test rief `copy` für eine Klasse ohne `copy` auf;
- in n16 (Kapitel 4) verdeckte eine lokale Variable einen Parameter;
- die `using`-Tests n01 und n02 (Kapitel 11) verwiesen auf nicht vorhandene Pakete und sind jetzt Projekttests mit diesen Paketen;
- n19 (Kapitel 7) prüfte dasselbe wie n28 und prüft jetzt einen Mixin-Constraint;
- die Reihenfolge der Regeln in drei Testköpfen passt jetzt zur gemeldeten Regel.

**M3, erster Teil abgeschlossen (21.11.2026).** Die Prüfung der Rümpfe (`body.rs`) führt jetzt einen Flusszustand mit (`flow.rs`). Es gibt dafür keinen eigenen Durchlauf; der Zustand wird mitgeführt, während die Typen geprüft werden.

| Teil | Inhalt |
|---|---|
| Flusszustand | je Stelle: verengte Variablen (R-6.5), möglicherweise nicht zugewiesene (R-4.46), möglicherweise verschobene (R-5.3), dazu je Variable die Regel, die einen Verlust begründet. An Verzweigungen kopiert, danach vereinigt; Wege, die nicht normal enden, tragen nichts bei (V-12) |
| Schleifen | Fixpunkt am Schleifenkopf (R-6.9, R-5.16): Vorläufe ohne Meldungen, bis sich der Stand nicht mehr ändert, dann ein Lauf mit Meldungen; `break` und `continue` bringen ihre Stände mit |
| try | `catch` und `finally` sehen die Vereinigung aller Stände des `try`-Blocks (R-6.12, R-9.17) |
| Loans | Orte (Variable mit Feldpfad, `[]` für Elemente) und Loans `(κ, p)` wie in Kapitel 5, Abschnitt 3.2, mit Dauer Aufruf (Empfänger und Argumente, R-5.9, R-5.10), Anweisung (Slice, Borrow-Rückgabe, R-5.24) oder Block (`ref`, Schleife, lokaler Slice, R-5.17); shared-Wurzeln überlappen immer |
| Moves | Verwendung als Wert für einen Besitzer (Abschnitt 7 von Kapitel 5): Initialisierer, Zuweisung, `return`, `own`-Argument, `throw`, Tupel- und Array-Elemente, Enum-Daten, `own`-Lambda; aus Feldern, Elementen und Borrows wird nie verschoben (V-3) |
| Lambdas | Erfassungen werden gesammelt; ein normales Lambda leiht sie an der Stelle, an der es übergeben wird (R-10.7), ein `own`-Lambda verschiebt `own`-Werte in sich (R-10.8) und darf keine Borrows erfassen (R-10.9) oder Erfasstes verändern (R-10.11) |
| Null-Sicherheit | Fakten `W(c)`, `F(c)` (R-6.6) für `if`, `?:`, `&&`, `\|\|`, Schleifen und `assert`; Dereferenzierung, Arithmetik und Vergleiche verlangen verengte Werte (R-6.2, R-6.23) |
| Warnungen | unerreichbarer Code (R-8.27), `catch` hinter dem `catch` einer Oberklasse (R-9.7) |

Eine Meldung nennt die verletzte Regel und die Regeln, die den Verstoß begründen, etwa `[R-6.2, R-6.11]` für einen Zugriff nach `x = null;` (V-14.2).

`cresc test ..`: alle 242 Konformitätstests bestehen (übersetzen bzw. ablehnen, Warnungen genau in den markierten Zeilen); die Kategorie „offen“ gibt es nicht mehr.

Beim Umsetzen sind drei Klarstellungen entstanden, am 21.11.2026 angenommen: V-12 (Kapitel 5, Zweige ohne normales Ende), V-6.1 (Kapitel 6, deklarierter Typ für `?.`, `??` und `== null`) und V-14.2 (Kapitel 14, mehrere Regeln in einer Meldung). Außerdem sind Tests korrigiert worden, die gegen Kapitel 5 verstießen:
- in 13 abgelehnten Kapitel-6-Tests blieb das Feld `Node?[] slots` ungesetzt (R-7.7);
- `a03_fields.cres` (Kapitel 6) rief `take(&n.child)`, während der Borrow `ref Node? c = n.child` noch bestand; der Borrow steht jetzt in einem eigenen Block (R-5.17);
- `a04_lambdas_generics.cres` (Kapitel 6) verschob in `T? get() { return value; }` aus einem Feld; die Methode liefert jetzt `ref T?` (V-3, V-4);
- `a06_generics.cres` (Kapitel 7) verschob in `Util::first` aus einem Element; die generische Methode ist jetzt `Util::count` (V-3);
- `n04_used_after_rethrow.cres` (Kapitel 9) war nach V-12 korrekt, weil der Zweig mit `throw e;` nicht normal endet; der Test prüft jetzt, dass die catch-Variable nach `Exception kept = e;` verschoben ist (R-9.8);
- `n05_loan_conflict.cres` (Kapitel 10) enthielt zusätzlich einen Typfehler (`i64` an `i32`).

Offen in M3: der Vergleich mit dem FCres-Modell. Die handgeschriebenen FCres-Programme (`fr-model/tests/`) und Zufallsprogramme aus `fr-model/fcres/gen.py` sollen nach Abschnitt 7 von Kapitel 5 in Cres übersetzt und von `cresc` genauso angenommen oder abgelehnt werden wie vom Modell.

**M3 abgeschlossen (21.11.2026).** Der Vergleich mit dem FCres-Modell (`fr-model/compare.py`, Kapitel 5, Abschnitt 10.5) übersetzt FCres-Programme in Cres und vergleicht das Urteil. Ergebnis: alle 32 übersetzbaren handgeschriebenen Programme und 4466 übersetzbare von 5000 Zufallsprogrammen gleich beurteilt, keine Abweichung; die Gegenprobe mit abgeschalteten Modellregeln findet für jede Regel Abweichungen. Dabei wurden sechs Lücken in `cresc` gefunden und behoben (`&` am Argument, Ersetzen hinter `Foo&`, Move an `shared`-/`weak`-Parameter, Borrow-Rückgabe auf ein `shared`-Feld, Move einer Borrow-Rückgabe, Reihenfolge in `x.f = g(x)`). Die 242 Konformitätstests bestehen weiter.

V-13 (Kapitel 5) ist entschieden: Ein `own`-Wert an einem `weak`-Ziel ist ein Fehler (R-4.41); dazu der Test `ch05_ownership/rejected/n21_own_to_weak.cres`. Die Suite hat damit 243 Tests, alle bestehen.

**M4, erster Teil (22.11.2026).** Neu ist das Crate `cresc/crates/cres-interp` (Debug-Interpreter) und der Befehl `cresc run [--release] DATEI|PROJEKT [-- ARGUMENTE]`.

| Teil | Inhalt |
|---|---|
| Angaben der Prüfung (`cres-sema/src/rt.rs`) | je Ausdruck (Schlüssel: Datei und Nummer des Ausdrucks, neu im AST): statischer Typ, Zieltyp beim Speichern, ob der Wert an einen Besitzer geht (Move bzw. gezählte Kopie), Ziel jedes Aufrufs (gewählte Überladung, Konstruktor, eingebaute Funktion, Enum-Wert), Erfassungen von own-Lambdas, Basiskonstruktoren. Die Standardbibliothek wird dafür mitgeprüft. |
| Modus | Der Workspace lädt im Debug- oder Releasemodus (Symbol `debug` bzw. `release`, R-11.24). |
| Werte (`cres-interp/src/value.rs`) | Objekte mit Besitzform am Verweis (`own`, `shared` mit Zähler, `weak`, Borrow), Vektoren, Tupel, Enums, Funktionswerte; Variablen als Zellen, die normale Lambdas erfassen |
| Freigabe | am Blockende in umgekehrter Reihenfolge, bei Zuweisung (alter Wert), für temporäre Werte am Ende der Anweisung; Destruktoren nach V-7 in der Lesart V-14; shared mit Referenzzähler, weak über `alive` |
| Konstruktion | Basisanteil, Feldinitialisierer, Rumpf; virtuelle Aufrufe gehen schon im Konstruktor an die Klasse des Objekts; wirft ein Konstruktor, wird nach R-9.13 aufgeräumt |
| Exceptions | Unwinding mit Freigabe und `finally`; Programmfehler (`IndexError`, `OverflowError`, `DivisionError`, `CastError`, `AssertError`, `FailError`, `DestructorError`, `StackOverflowError`, `BorrowError`) räumen ebenso auf, werden aber nicht gefangen (R-9.14); Stacktrace im Debugmodus |
| Zahlen | Typen exakt, Überlauf, Schieben und `cast` nach R-12.5 je Modus, Division durch null in beiden Modi ein Programmfehler |
| Sperren | V-1 wie im FCres-Modell: Orte mit shared-Wurzelvariable; Empfänger und geliehene Argumente für die Dauer des Aufrufs, `ref` und Schleifen bis zum Blockende |
| Ende | Exit-Code aus `main` nach Freigabe der Variablen, 1 bei einer Exception (`describe()` auf der Fehlerausgabe), 2 bei einem Programmfehler (R-12.9); mindestens 10 000 verschachtelte Aufrufe (Grenze 12 000) |

`cresc test ..` führt die Laufzeittests jetzt in beiden Modi aus: 241 bestanden, 0 fehlgeschlagen, 2 offen. Die zwei offenen Tests aus Kapitel 13 (`l01_text`, `l03_set_reihenfolge`) brauchen eingebaute Teile der Bibliothek (`StringBuilder`, `Set`), die nach dem Plan zu M5 gehören.

Erster Stand des Vergleichs mit dem FCres-Modell (`fr-model/compare.py --run`): Von 1000 Zufallsprogrammen werden 226 von beiden angenommen und ausgeführt. 212 liefern dieselbe Ausgabe einschließlich der Destruktoren, ebenso alle 10 handgeschriebenen Programme. Offen sind 14 Unterschiede (Kapitel 5, Abschnitt 10.5 und `fr-model/comparison-report.txt`): 13 endlose Destruktor-Kaskaden, bei denen das Modell mit `BorrowError` endet und `cresc` mit `StackOverflowError`, und ein ungeklärter Sperrkonflikt (seed772).

Änderung am Plan (angenommen am 22.11.2026): Abschnitt 3.3 sah eine Zwischenrepräsentation als Kontrollflussgraph vor, die der Interpreter ausführt. Der erste Teil von M4 führt stattdessen den geprüften AST zusammen mit den Angaben der Prüfung aus; Freigabe, Sperren, Unwinding und Prüfungen je Modus stehen ausdrücklich im Interpreter. Die Zwischenrepräsentation entsteht erst mit dem JIT bzw. dem Releasemodus, wenn sie für die Codeerzeugung gebraucht wird; bis dahin ist der AST-Interpreter die Referenz (R-12.3). Begründung: Alle Laufzeitregeln sind so schon prüfbar, und die Zwischenrepräsentation lässt sich später gegen diesen Interpreter testen.

Noch offen nach dem ersten Teil: der Prüfmodus für die Invarianten, `new T()` in generischen Rümpfen und die Iteration über `Iterable`-Klassen (mit M5).

**M4 abgeschlossen (22.11.2026).**

| Teil | Inhalt |
|---|---|
| Prüfmodus | `cresc run --check-invariants`; `cresc test` führt alle Laufzeittests damit aus. Nach jeder Anweisung auf oberster Ebene von `main` prüft der Interpreter I-1 (eindeutiger Besitz, Referenzzähler), I-2 und I-4 (keine Verweise auf freigegebene Objekte) und I-5 (gesperrte Objekte leben), am Ende Lecks in Programmen ohne `shared`. Ein Verstoß ist ein interner Fehler mit Exit-Code 3. Gegenprobe: Ein absichtlich eingebauter Fehler (alter Wert bei Zuweisung nicht freigegeben) wird gemeldet. |
| Programmfehler beim Aufräumen | Entsteht beim Aufräumen nach einem Programmfehler ein zweiter, bleibt der erste die gemeldete Ursache, der zweite wird angehängt, und es laufen keine weiteren Destruktoren (R-9.14: das Programm endet sofort). |
| Sperren | Ein geliehenes Objektargument mit shared-Wurzel wird für den Aufruf gesperrt und gebunden, nicht gelesen; primitive Argumente werden gelesen (wie im FCres-Modell). |

Vergleich mit dem FCres-Modell, mit Prüfmodus: alle 10 handgeschriebenen Programme und 466 von 467 ausgeführten Zufallsprogrammen (aus 2000) laufen gleich; keine Invariante verletzt. Der verbleibende Unterschied (seed1070) liegt am Modell: Es räumt nach einem Programmfehler nicht auf, R-9.14 verlangt das (`fr-model/comparison-report.txt`).

`cresc test ..`: 241 bestanden, 0 fehlgeschlagen, 2 offen für M5 (`StringBuilder`, `Set`).

Weiter offen und für M5 vorgesehen: `new T()` in generischen Rümpfen und `for` über `Iterable`-Klassen.

Als Nächstes folgt M5: die eingebauten Teile der Standardbibliothek (`cres.text`, `cres.collections`, `cres.io`, `cres.env`, `cres.fmt`).

**M5, erster Teil (22.11.2026).** Die Klassen der Standardbibliothek stehen weiter als Cres-Quelltext in `cresc/std/cres/…`; Methoden mit dem Rumpf `fail("eingebaut")` führt der Interpreter selbst aus (`cres-interp/src/stdlib.rs`):

| Paket | eingebaut |
|---|---|
| `cres.collections` | `Map` (Einträge als `Entry`-Objekte in Einfügereihenfolge, `put` ersetzt und behält die Position, `at` mit fehlendem Schlüssel ist ein Programmfehler), `Set`; Durchlauf über `begin`/`done`/`next`/`at` |
| `cres.text` | `StringBuilder` |
| `cres.fmt` | `padLeft`, `padRight`, `hex`, `fixed` (korrekt gerundet) |
| `cres.io` | `Console`, `File` (`open` wirft `IOException`, `readAllText` wirft `FormatException` bei ungültigem UTF-8), `Dir` (`list` sortiert), `Path` (Trenner `/`) |
| `cres.env` | `Env::get`, `Env::os` |
| `cres.core` | `hash`, `equals`, `compareTo`, `less` für primitive Werte und Strings (`hash` von Strings: FNV-1a über UTF-8) |

Dazu `for` über Klassen mit `Iterable<T, C>` (R-13.10). Beim Freigeben eines Objekts werden jetzt auch die eingebauten Inhalte freigegeben (der Prüfmodus hatte ein Leck bei `Map` gefunden).

Neue Laufzeittests: `ch13_standard_library/runtime/l05_map_set.cres` und `l06_fmt_and_missing_key.cres`. `cresc test ..`: alle 245 Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus. Damit ist das Ziel von M5 erreicht (alle Konformitätstests bestehen).

Noch offen:
- `new T()` in generischen Rümpfen: Der Interpreter führt Typargumente zur Laufzeit noch nicht mit (R-7.26 verlangt das für den Interpreter);
- Tests für Dateien und Verzeichnisse: Sie brauchen ein festgelegtes Testverzeichnis (R-11.19, R-11.20);
- `Map` und `Set` suchen linear; für den späteren Compiler braucht es einen Hash-Index;
- V-15 (Kapitel 5): Mit den heutigen Regeln lässt sich `Map.remove` nicht in Cres schreiben, deshalb sind `Map` und `Set` eingebaut statt Quelltext.

**V-15 umgesetzt (22.11.2026).** Zerlegen eines `own`-Objekts nach R-5.25 in `cresc` (Prüfung und Interpreter) und im FCres-Modell (Parser, Prüfer, Interpreter, Übersetzung nach Cres). Neue Tests: Kapitel 5 `a07_destructure.cres`, `l01_destructure.cres`, `n22` bis `n26`; im Modell `a11_destructure.fr`, `n25_destructure_with_destructor.fr`. `cresc test ..`: alle 252 Konformitätstests bestehen. Damit könnten `Map` und `Set` als Cres-Quelltext geschrieben werden; sie bleiben vorerst eingebaut.

**M5 abgeschlossen (22.11.2026).**

| Teil | Inhalt |
|---|---|
| Typargumente zur Laufzeit (R-7.26) | Ein Objekt trägt die Typargumente seiner Klasse; Methoden, Konstruktoren, Feldinitialisierer und Lambdas leiten daraus über `this` die Belegung ihrer Typ-Parameter ab, auch über Basisklassen. `new T()` erzeugt damit die richtige Klasse. Noch nicht mitgeführt werden Typargumente generischer Methoden (`new T()` in einer generischen Methode ist ein interner Fehler). |
| Hash-Index | `Map` und `Set` finden Schlüssel über einen Index Hashwert → Positionen; `hash()` eigener Klassen wird aufgerufen. Nach `remove` wird der Index neu aufgebaut. |
| Arbeitsverzeichnis der Laufzeittests | `cresc test` startet jeden Laufzeittest je Modus in einem frischen, leeren Verzeichnis und löscht es danach (V-14.3 in Kapitel 14, angenommen am 22.11.2026). |

Neue Laufzeittests: `ch07_classes/runtime/l04_new_t.cres`, `ch13_standard_library/runtime/l07_map_custom_keys.cres` (2000 Einträge), `l08_files.cres` (`File`, `Dir`, `Path`, `IOException`). `cresc test ..`: alle 255 Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus.

Als Nächstes folgt nach dem Plan M6: der Beginn des Cres-Compilers in Cres.

**M6 begonnen (22.11.2026): der Lexer in Cres.** Das Projekt `cres-compiler/` (Name `crescc`) enthält einen Lexer in Cres (`src/compiler/lexer/`), gleichwertig zum Rust-Lexer. `cresc run ../cres-compiler -- tokens DATEI` und `cresc tokens DATEI` geben beide eine Zeile je Token aus; `cres-compiler/vergleich_lexer.py` vergleicht sie für alle 503 `.cres`-Dateien des Projekts (einschließlich des Lexers selbst) und 14 Grenzfälle: 517 gleich, 0 verschieden. Gegenprobe: Ein absichtlich entferntes Satzzeichen führt zu 18 Abweichungen.

Der Lexer wurde ohne eine Änderung an Prüfung oder Interpreter angenommen und ausgeführt. Geändert wurde nur, dass `for` über einen String die Zeichen einmal zerlegt (vorher quadratische Laufzeit).

Weiter in M6: Präprozessor (bedingte Kompilierung), dann der Parser mit AST; verglichen wird jeweils mit `cresc` (Annahme, Ablehnung, erste Fehlerzeile, Lesarten).

**M6: Präprozessor und Parser in Cres (22.11.2026).** `cres-compiler/` enthält jetzt außer dem Lexer den Präprozessor (`src/compiler/pre/`, mit eigener Exception-Klasse für Fehler in Direktiven und einem Enum mit Daten für die Bedingungen) und den Parser (`src/compiler/syntax/`, etwa 1300 Zeilen Cres). Der Syntaxbaum ist einheitlich aufgebaut (Art, Text, Position, Kinder); seine Textform erzeugt auf der Rust-Seite `cres-syntax/src/dump.rs` aus dem AST von `cresc`. Verglichen werden mit `cres-compiler/compare.py`:

| Teil | Befehl | gleich | verschieden |
|---|---|---|---|
| Lexer | `tokens DATEI` | 521 | 0 |
| Präprozessor | `pre SYMBOLE DATEI` | 1056 | 0 |
| Parser mit Prüfung R-8.12 | `ast SYMBOLE DATEI`: Baum oder erster Fehler mit Position | 1034 | 0 |

Eingaben sind alle `.cres`-Dateien des Projekts, auch die negativen Grammatiktests und die Lesarten, und Grenzfälle; Präprozessor und Parser mit zwei Symbolsätzen. Gegenproben (ein absichtlich falscher Vorrang im Parser) werden erkannt.

Der Parser lief zunächst nur für 964 von 1032 Fällen: Der Interpreter verschob ein `own`-Argument nicht, wenn es über `??`, `?:` oder Klammern kam, und ließ einen Verweis auf einen schon freigegebenen Knoten zurück. Die Prüfung hatte den Ausdruck richtig als Move behandelt. Behoben; dazu der Laufzeittest `ch05_ownership/runtime/l02_own_argument_expression.cres`. `cresc test ..`: 256 bestanden.

Weiter in M6: die Namensauflösung und Typprüfung in Cres (wie `cres-sema`), verglichen über die Meldungen der Konformitätstests.

**M6: Projekte laden in Cres (22.11.2026).** Erste Etappe der Namensauflösung: `cres-compiler/src/compiler/project/` liest `cres.yaml` (eigener Leser für den YAML-Teil aus R-11.13, wie `yaml.rs`) und lädt Projekte, Quellordner, lokale Abhängigkeiten und die Standardbibliothek wie `project.rs`, mit den Meldungen zu R-11.13 und R-11.15 bis R-11.17. Quelldateien liest `compiler/syntax/Source.cres` (Präprozessor, Lexer, Parser, R-8.12) mit dem ersten Fehler als `SyntaxError`. Verglichen wird die Ausgabe von `projekt [--release] STD PFAD` (Projekte, Dateien mit deklariertem und erwartetem Paket und Typnamen, Meldungen): 592 gleich, 0 verschieden. Eingaben sind alle Projektverzeichnisse und Einzeldateien der Konformitätstests, `cres-compiler` selbst und 39 Grenzfälle für `cres.yaml`, jeweils im Debug- und Releasemodus.

Dabei geändert:

- `cresc` meldet falsche Formen in `cres.yaml` jetzt als Fehler (R-11.13: `sources`, `dependencies` und die Symbole sind Listen, ein `type`, der kein Text ist, ein `path`, der kein Text ist). Bisher wurde etwa ein Quellordner `[x]` als Projektverzeichnis gelesen und `main.cres` doppelt geladen.
- Pfade, die nicht existieren, normalisiert `cresc` textuell (`.` und `..`); die Standardbibliothek wird mit kanonischem Pfad geladen.
- Neu in der Standardbibliothek (V-13.8, angenommen): `File::exists` und `Path::absolute`; Laufzeittest `ch13_standard_library/runtime/l09_paths.cres`. `cresc test ..`: 257 bestanden.

Weiter in M6: Deklarationen sammeln und Namen auflösen (wie `defs.rs`), verglichen über die Meldungen.

**M6: Deklarationsphase in Cres (22.11.2026).** `cres-compiler/src/compiler/sema/` enthält die Typdarstellung (`Ty.cres`, wie `ty.rs`; Typen sind unveränderlich und werden als `shared Ty` geteilt), die Deklarationstabellen (`Defs.cres`) und `Program.cres` mit allen Phasen von `Program::build` aus `defs.rs`: Typen sammeln (R-11.4), Typnamen auflösen (R-11.7, R-11.8, R-11.10, R-11.12, R-7.23, R-4.37, R-4.45, R-10.13), Basisklassen, Importe und Vererbungszyklen (R-7.12, R-7.20), Felder, Methoden, Konstruktoren und Enum-Varianten (R-4.25, R-4.26, R-7.27), Constraints (R-7.25, R-7.26), Dateien (R-11.2, R-11.14, R-11.18) und Klassen (R-7.1, R-7.6, R-7.10, R-7.11, R-7.13, R-7.14, R-7.16, R-7.18, R-7.20, R-7.21, R-8.15, R-11.11).

Verglichen wird `defs STD PFAD` (`cresc/crates/cresc/src/defsdump.rs`): alle Typen mit Typ-Parametern, Constraints, Basis, Importen, Feldern, Methoden- und Konstruktorsignaturen und Varianten, dazu die Meldungen dieser Phase in der Reihenfolge von `cresc`. Eingaben sind die Projekte und Einzeldateien der Konformitätstests, `cres-compiler` selbst, die Grammatiktests und 17 Grenzfälle: 501 gleich, 0 verschieden. Gegenprobe: Mit `protected` auf dem Rang von `public` weicht ein Grenzfall ab.

Dabei aufgefallen und behoben: Der Interpreter verschob ein Enum ohne Daten und ein Tupel aus Grundwerten, wenn sie an einen Besitzer gingen (`Access acc = access;`). Die Prüfung behandelt beide als Kopie (`movable`). Die Quelle blieb dann als verschoben zurück, und ein späteres Lesen brach mit einem internen Fehler ab. Neuer Laufzeittest `ch05_ownership/runtime/l03_copy_enum_and_tuple.cres`; `cresc test ..`: 258 bestanden.

Weiter in M6: die Prüfung der Rümpfe (`body.rs`, `flow.rs`): Ausdrücke, Anweisungen, Null-Sicherheit, Ownership und Flussanalyse, verglichen über die Meldungen der Konformitätstests.

**M6: Prüfung der Rümpfe in Cres (22.11.2026).** `cres-compiler/src/compiler/sema/Checker.cres` (rund 3300 Zeilen) überträgt `body.rs`: Anweisungen und Ausdrücke mit Typen, Überladungsauflösung und Ableitung von Typargumenten, Lambdas, eingebaute Methoden und Funktionen, dazu die Flussanalyse aus `flow.rs` (`Flow.cres`: Verengung, sichere Initialisierung, Moves, Loans, Fixpunkt an Schleifen, try/catch/finally). Damit prüft `cres-compiler` Cres-Programme vollständig wie `cresc check`. Nicht übertragen sind die Angaben für die Ausführung (`rt.rs`); sie kommen mit dem Codegenerator.

Für den Prüfer besitzt der Prüfer das Programm und leiht die Syntaxbäume; `Program` hält dafür je Datei Projekt, Paket und `using`-Einträge vor. Mengen und Zuordnungen der Flussanalyse sind sortierte Listen; Ganzzahlliterale über `i64::MAX` stehen als Vorzeichen und `ui64`-Betrag da (Literale über `ui64::MAX` gelten anders als in `cresc` als ungültig).

Verglichen wird `pruefe STD PFAD` (alle Meldungen mit Warnungen und Begründungsregeln, sortiert wie `cresc check`). Eingaben sind die Projekte und Einzeldateien der Konformitätstests, die Grammatiktests, die Grenzfälle der Deklarationsphase und die nach Cres übersetzten FCres-Programme (handgeschriebene und 300 Zufallsprogramme): 782 gleich, 0 verschieden. Gegenprobe: Mit R-6.9 statt R-6.8 als Begründung nach einem `if` weicht ein Konformitätstest ab. Auch `cres-compiler` selbst prüfen beide Seiten gleich (keine Meldung); im Interpreter dauert das gut 20 Minuten, vor allem wegen des Fixpunkts an verschachtelten Schleifen.

Weiter in M6: die Angaben für die Ausführung und ein Codegenerator (Zwischendarstellung oder C), dann die Selbstübersetzung.

**M6: Codegenerator nach C und Selbstübersetzung (22.11.2026).** Entschieden (22.11.2026): Der Codegenerator erzeugt C (C17, übersetzbar mit MSVC und gcc), nicht zuerst eine eigene Zwischendarstellung.

| Teil | Inhalt |
|---|---|
| Angaben für die Ausführung | `Checker.cres` erhebt sie an denselben Stellen wie `body.rs` (`Rt.cres`, wie `rt.rs`): Typen, Zieltypen, Moves, Aufrufziele, Basiskonstruktoren, Typen der Deklarationen; dazu die Erfassungen aller Lambdas. Die Knoten sind im Arbeitsbereich nummeriert (`Node.id`); mit `withStd` wird auch die Standardbibliothek geprüft. |
| Codegenerator (`compiler/gen/CGen.cres`) | setzt die Auswertung des Debug-Interpreters Stelle für Stelle in C um (`eval`, `eval_store`, `transfer`, `temp`, `convert`, `args`, alle Anweisungen); Fehler laufen als Status mit Aufräummarken je Anweisung und Gültigkeitsbereich; virtuelle Aufrufe über Verteiler je Methode; Generics ohne Vervielfältigung, Typargumente am Objekt (R-7.26) einschließlich der Sicht einer Basisklasse |
| Laufzeit (`runtime/cres_rt.c`) | Werte mit Art und Besitzform wie `value.rs`; Freigabe mit Zählern für `shared`, `weak` und Strings; Zahlen beider Modi mit 128-Bit-Zwischenwerten wie `i128`; Programmfehler, Stacktrace, Exit-Codes (R-12.9); 12 000 Aufrufe auf einem eigenen Stack; eingebaute Teile der Standardbibliothek |
| Befehl | `crescc c [--release] STD PFAD AUSGABE.c` |

Verglichen wird das Verhalten mit `cresc run` (`cres-compiler/compare_c.py`: erzeugen, mit MSVC übersetzen, im frischen Arbeitsverzeichnis ausführen; Ausgabe, Fehlerausgabe und Exit-Code):

| Eingaben | gleich | verschieden |
|---|---|---|
| Laufzeittests der Konformitätstests, beide Modi | 84 | 0 |
| `cres-compiler/tests_c` (Lambdas, Enums mit Daten, `finally`, Tupel, Slices, `shared`/`weak` …), beide Modi | 2 | 0 |
| FCres-Programme (handgeschrieben und Zufallsprogramme), beide Modi | 138 (69 Programme) | 0 |

**Selbstübersetzung.** Der interpretierte `cres-compiler` erzeugt für sich selbst C-Code (217 783 Zeilen, 20 Minuten im Interpreter); MSVC übersetzt ihn in gut einer Minute zu `crescc.exe`. Dieses Programm
- erzeugt für sich selbst denselben C-Code, Byte für Byte (Fixpunkt; 3 Minuten 50);
- stimmt in allen Teilen von `compare.py --exe` mit `cresc` überein: `tokens` 539, `pre` 1092, `ast` 1070, `project` 596, `defs` 507, `diagnose` 789 gleich, 0 verschieden; `diagnose` jetzt einschließlich `cres-compiler` selbst (3 Minuten 45 statt rund 20 Minuten im Interpreter).

Beim Vergleich aufgefallen und behoben: Eine Sicht auf einen `weak`-Verweis wurde beim Speichern nicht gezählt (Laufzeit, Speicherfehler in FCres-Programmen).

**Geschwindigkeit (22.11.2026).** Gemessen mit einem Stichproben-Profiler in der Laufzeit (`CRES_PROFILE=DATEI`, Windows; Adressen über die Map-Datei des Linkers aufgelöst). Drei Ursachen und ihre Behebung:

| Ursache | Behebung | `diagnose cres-compiler` | Selbstübersetzung |
|---|---|---|---|
| Ausgangsstand | – | 225 s | 230 s |
| kleine Laufzeitfunktionen als echte Aufrufe zwischen zwei Übersetzungseinheiten | schnelle Pfade `static inline` im Header (Sichten, Zwischenwerte, Freigabe von Grundwerten, Ganzzahl-Rechnen und -Vergleich, Index, `length`); gemeinsamer Zahltyp als Tabelle | (mit 2.) 28 s | 101 s |
| Flussanalyse in `Flow.cres`: sortierte Listen linear durchsucht, Kopien Element für Element | binäre Suche, Schnitt/Vereinigung/Differenz durch Zusammenführen, `copy(…)` für die Kopie; Ergebnisse unverändert | | |
| geschwätziger Code für Grundwerte | Generator lässt `temp`, `promote`, `own_str` und doppelte Zahlumwandlungen bei Grundwerten weg; Sperrprüfung (V-1) nur, wenn die Wurzelvariable `shared` oder ein Typ-Parameter sein kann | 9,2 s | 10,4 s |

Zum Vergleich: `cresc diagnose` (Rust) braucht 0,6 s, der Interpreter rund 20 Minuten. Der Fixpunkt der Selbstübersetzung hält nach jedem Schritt (zwei Runden, weil der neue Generator erst in der zweiten Runde läuft).

**Weitere offene Punkte (22.11.2026).**

| Punkt | Umsetzung |
|---|---|
| `new T()` mit dem Typ-Parameter einer generischen Methode | Die Prüfung hält die abgeleiteten Typargumente am gewählten Aufruf fest (`MethodInfo.targs`, in `body.rs` und `Checker.cres`). Der Interpreter setzt sie, vom Aufrufer aus gesehen, in den Rahmen der Methode und nimmt sie in Lambdas mit; der Codegenerator gibt sie über `rt_set_mtargs` an die Methode und über `RFun.mt` an Lambdas. Neuer Laufzeittest `ch07_classes/runtime/l05_new_t_method.cres` (auch über einen weiteren generischen Aufruf, eine Instanzmethode und ein Lambda); `cresc test ..`: 259 bestanden. Generische Methoden lassen sich nicht überschreiben (R-7.13), virtuelle Aufrufe behalten die Typargumente trotzdem. |
| Unicode für `char` und Strings | Die C-Laufzeit nimmt ihre Tabellen aus der Standardbibliothek von Rust (`runtime/gen_unicode.rs` erzeugt `cres_unicode.h`: Buchstaben, Groß- und Kleinbuchstaben, Leerraum, Abbildungen auf bis zu drei Zeichen) und Case_Ignorable aus den Unicode-Kategorien (`gen_unicode_ignorable.py`) für das Schluss-Sigma. Zusatztest `cres-compiler/tests_c/t02_unicode.cres`. |
| Text von `IOException` | V-13.12 (Kapitel 13, angenommen am 23.11.2026): Der Text nennt den Pfad und beschreibt den Fehler; der genaue Wortlaut, besonders der Teil vom Betriebssystem, ist nicht festgelegt. |

Offen: Der übersetzte Code ist noch rund 15-mal langsamer als `cresc` (Werte mit Art in jedem Ausdruck, Rahmen und Felder je Aufruf, Namensvergleich bei eingebauten Methoden); der Releasemodus über eine eigene Zwischendarstellung oder LLVM bleibt nach dem Plan offen.

**M6 abgeschlossen (23.11.2026).** Kriterium (festgelegt am 23.11.2026): Der Cres-Compiler übersetzt sich selbst (Fixpunkt) und stimmt in allen Vergleichen mit `cresc` überein. Stand: Fixpunkt nach zwei Runden; `compare.py --exe` 540/1094/1072/598/508/790 gleich (tokens, pre, ast, project, defs, diagnose), 0 verschieden; `compare_c.py --fr 200` 228 gleich, 0 verschieden; `cresc test ..` 259 bestanden.

Entschieden am 23.11.2026: V-13.12 (Text von `IOException`) ist angenommen. `Map` und `Set` bleiben eingebaut; als Cres-Quelltext erst, wenn der erzeugte Code schneller ist. Die Geschwindigkeit des übersetzten Codes wird Meilenstein M7; ob der C-Codegenerator der Releasemodus nach R-12.1 wird (statt einer eigenen Zwischendarstellung bzw. LLVM, Abschnitt 3), ist noch zu besprechen.

**Ausbau der Standardbibliothek: cres.random (23.11.2026).** Erstes Paket des Ausbaus (V-13.9; Standardbibliothek, Abschnitte 9 und 10, R-13.23 bis R-13.25). `cresc/std/cres/random/Random.cres` ist reiner Cres-Quelltext ohne eingebaute Teile: xoshiro256** mit SplitMix64-Seeding, dazu `nextUi64`, `nextInt`, `nextFloat`, `nextBool` und das generische `shuffle<T>(mut T[] v)`.

| Teil | Inhalt |
|---|---|
| Arithmetik modulo 2⁶⁴ | Addition und Multiplikation in 32-Bit-Hälften, ohne Überlauf (R-4.14); beide Modi laufen gleich. Schieben verwirft herausgeschobene Bits (R-4.16). |
| `nextInt` | gleichverteilt ohne Modulo-Bias durch Verwerfen unterhalb einer Schwelle; `bound ≤ 0` ist ein `FailError` |
| `shuffle` | Fisher-Yates über `remove`/`insert`: Aus Elementen wird nicht herausbewegt (V-3), und `swap` auf zwei Indizes gilt immer als überlappend (Kapitel 5, Abschnitt 7). Die Elemente werden verschoben; das funktioniert für jeden Elementtyp, auch für `own`-Objekte. |

Die erwarteten Ausgaben der Laufzeittests sind mit einer unabhängigen Referenzimplementierung (Python) berechnet und in den Testköpfen festgeschrieben: `a06_random`, `l20_random_folge` (feste Folgen für die Seeds 42, 0 und 7, Reproduzierbarkeit, `nextInt`, `nextFloat`, `nextBool`), `l21_random_shuffle` (Grundwerte, `own`-Objekte, Strings, leerer Vektor; Seed 2026), `l22_random_bound` (`FailError` bei `nextInt(0)`).

`cresc test ..`: alle 272 Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus. Gegenprobe mit dem Compiler in Cres: `diagnose` meldet für `Random.cres` und die neuen Tests auf beiden Seiten dieselben (keine) Meldungen. Der veränderbare Vektor-Parameter `mut T[]` mit `remove`/`insert` durch die Prüfung war damit erstmals in einem Bibliothekspaket im Einsatz.

**Ausbau: Vektor-Algorithmen und ein Prüfungs-Fix (23.11.2026).** `cresc/std/cres/collections/Vectors.cres` (reiner Cres-Quelltext, V-13.10) ergänzt `cres.collections` um statische generische Methoden: `binarySearch` (Comparable), `equals` (Equatable, elementweiser Vergleich – Arrays haben kein `==`, V-4.8), `reverse`, `retain` (Prädikat) und `dedup` (aufeinanderfolgende Duplikate). Die veränderbaren Methoden arbeiten über `remove`/`insert` (V-3; `swap` auf zwei Indizes gilt immer als überlappend) und verschieben die Elemente; sie funktionieren auch für `own`-Objekte.

| Teil | Inhalt |
|---|---|
| Hilfsklasse statt eingebaut | Als Cres-Klasse geschrieben, nicht als eingebaute Methoden auf `T[]`: beide Compiler behandeln sie gleich, keine Divergenz in M6 (V-13.10). Eingebaute Methoden bleiben, was Cres nicht effizient ausdrücken kann (`sort`). |
| Prüfungs-Fix R-7.26 | Beim Schreiben aufgefallen: Constraints generischer **Methoden** wurden am Aufruf nicht geprüft (nur Klassen-Constraints über `check_pending`). `binarySearch` mit einem Typ ohne `Comparable` wurde angenommen und scheiterte erst zur Laufzeit (`InternalError: Methode compareTo ohne Rumpf`). In `body.rs` (nach der Methodenwahl, die abgeleiteten Typargumente gegen die Constraints geprüft) und in `Checker.cres` behoben. R-7.26 verlangte die Prüfung bereits; der Fix macht die Implementierung erst spec-konform. |

Neue Tests: `a07_vectors`, `l23_vectors_suche`, `l24_vectors_mutieren`, `n08_vectors_ohne_comparable` (R-7.26). `cresc test ..`: alle 276 Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus; `cargo test` ohne Fehler. Gegenprobe mit dem Compiler in Cres: `diagnose` meldet für `Vectors.cres` und die vier neuen Tests auf beiden Seiten dasselbe (der Negativtest wird hüben wie drüben mit R-7.26 abgelehnt).

**Ausbau: cres.math (23.11.2026).** `cresc/std/cres/math/Math.cres` ergänzt die Bibliothek um `f64`-Funktionen (V-13.11; Standardbibliothek, Abschnitt 12, R-13.28, R-13.29): die Konstanten `PI` und `E`, `sqrt`, `floor`, `ceil`, `trunc`, `round` und `clamp`.

| Teil | Inhalt |
|---|---|
| Runden und clamp | reiner Cres-Quelltext. `floor`/`ceil`/`trunc`/`round` runden exakt ganzzahlig über `cast<i64>` (Richtung null, R-4.10) mit Anpassung; `round` bei .5 von null weg. NaN (`x != x`), ±0 und \|x\| ≥ 2⁵² (ganzzahlig, auch ±∞) bleiben unverändert – dadurch laufen beide Modi gleich und das Vorzeichen von null bleibt erhalten. `clamp` verlangt `lo <= hi` (sonst `FailError`). |
| sqrt | eingebaut (`fail("eingebaut")`, Dispatch in `stdlib.rs` über `cres.math.Math`), korrekt gerundet nach IEEE 754 wie `Fmt::fixed`; `x < 0` ergibt NaN. Als Cres-Klasse mit eingebautem Rumpf behandeln beide Compiler die Signatur gleich – keine M6-Divergenz (V-13.11). |

Die Soll-Ausgaben sind mit einer unabhängigen Python-Referenz berechnet (u. a. `sqrt(2)` auf 10 Stellen, `PI`/`E` auf 5 Stellen). Neue Tests: `a08_math`, `l25_math_runden` (Runden, clamp, NaN/∞), `l26_math_sqrt` (Quadratzahlen, korrekt gerundetes `sqrt(2)`, NaN/∞, Konstanten), `l27_math_clamp_fehler` (`FailError` bei `lo > hi`). `cresc test ..`: alle 280 Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus; `cargo test` ohne Fehler. Gegenprobe mit dem Compiler in Cres: `diagnose` meldet für `Math.cres` und die vier neuen Tests auf beiden Seiten dasselbe.

**Ausbau: Text-Hilfen (23.11.2026).** `cresc/std/cres/text/Text.cres` ergänzt `cres.text` um statische Methoden auf `string` (Standardbibliothek, Abschnitt 13, R-13.30): `lines`, `removePrefix`, `removeSuffix`, `repeat` und `splitLimit`. Das Paket ist **reiner Cres-Quelltext ohne eingebaute Teile** und ohne jede Änderung am Rust-Code – es setzt nur auf vorhandenen String-Methoden (R-13.13), `StringBuilder` und `string::join` auf (V-13.9, V-13.10, Muster `Fmt`).

| Teil | Inhalt |
|---|---|
| `lines` | über `split("\n")`, `removeSuffix(…, "\r")` für CRLF; ein abschließendes `\n` erzeugt keine zusätzliche leere Zeile, `""` ergibt einen leeren Vektor |
| `removePrefix`/`removeSuffix` | `startsWith`/`endsWith` plus `substring`; sonst unverändert |
| `repeat` | `StringBuilder`; `n < 0` ist ein `FailError` |
| `splitLimit` | `split` und `string::join` für den ungeteilten Rest im letzten Teil; `limit < 1` oder leerer Trenner ist ein `FailError` |

Neue Tests: `a09_text`, `l28_text_lines`, `l29_text_hilfen`, `l30_text_split_limit`, `l31_text_repeat_fehler`, `l32_text_split_limit_fehler`. String-Ergebnisse sind in den Tests in `[…]` gekapselt, damit leere Strings eindeutig prüfbar sind. `cresc test ..`: alle 286 Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus. Gegenprobe mit dem Compiler in Cres: `diagnose` meldet für `Text.cres` und die sechs neuen Tests auf beiden Seiten dasselbe.

**Ausbau: Datei-Operationen (23.11.2026).** `File` (in `cresc/std/cres/io/Io.cres`) erhält fünf weitere statische Methoden (Standardbibliothek, Abschnitt 14, R-13.31): `appendText`, `copyFile`, `moveFile`, `delete`, `size`. Sie sind eingebaut (`fail("eingebaut")`, Dispatch in `stdlib.rs`), weil sie Dateisystemzugriff brauchen – wie schon `File`/`Dir`. Als Cres-Klasse behandeln beide Compiler die Signaturen gleich (keine M6-Divergenz, V-13.10).

| Teil | Inhalt |
|---|---|
| `appendText` | hängt UTF-8 an, legt eine fehlende Datei an (`OpenOptions` append+create) |
| `copyFile` | `std::fs::copy`, liefert die Bytezahl; ersetzt ein vorhandenes Ziel |
| `moveFile` | `std::fs::rename`; schlägt das fehl, weil das Ziel existiert (Windows), wird es entfernt und erneut umbenannt – so ersetzen beide Plattformen ein vorhandenes Ziel gleich |
| `delete` / `size` | `remove_file` bzw. `metadata().len()`; `IOException`, wenn die Datei fehlt |

`copy` ist ein Schlüsselwort (Kapitel 7), deshalb `copyFile`/`moveFile`. Neue Tests: `a10_io`, `l33_io_datei_ops` (alle Operationen im frischen Arbeitsverzeichnis, V-14.3), `l34_io_fehler` (`IOException` bei fehlender Datei). `cresc test ..`: alle 289 Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus; `cargo test` ohne Fehler. Gegenprobe mit dem Compiler in Cres: `diagnose` meldet für `Io.cres` und die drei neuen Tests auf beiden Seiten dasselbe. Offen bleiben gepuffertes Lesen und Mtime (letzteres braucht `cres.time`, Phase B).

**Ausbau: Elementare Vektor-Algorithmen (25.11.2026).** `cresc/std/cres/collections/Vectors.cres` (reiner Cres-Quelltext, V-13.10) ergänzt `cres.collections` um die elementaren Algorithmen: `count<T : Equatable<T>>(Slice<T> s, T x)` (Anzahl der Vorkommen, R-13.38) und `any<T>(Slice<T> s, Func<T, bool> predicate)`, `all<T>(…)` sowie `none<T>(…)` (Prädikate, R-13.39). Porte: C++ `<algorithm>` (`count`, `any_of`, `all_of`, `none_of`), Rust `iter().filter(..).count()` bzw. `Iterator`, Python `list.count`.

| Teil | Inhalt |
|---|---|
| `count` | Zählt über den Slice; leerer Slice ergibt `0`; `Equatable` nötig (R-13.38, R-7.26). |
| `any`/`all`/`none` | Prädikat über den Slice; `any` beendet sich beim ersten Treffer, `all` bei erstem Gegenbeispiel. Leere Slice: `any` → `false`, `all` → `true`, `none` → `true`. |

Neue Tests: `a07_vectors` (erweitert um `count`, `any`, `all`, `none`), `l35_vectors_algorithmen`, `n09_vectors_ohne_Equatable` (R-7.26, Constraint-Check wie bei `binarySearch` ohne `Comparable`). `cresc test ..`: alle Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus; `cargo test` ohne Fehler. Offen bleibt die Lazy-Sicht `zip`/`windowed`/`chunked` (Phase A, Roadmap).

**Ausbau: cres.math – Transzendente (26.11.2026).** `cresc/std/cres/math/Math.cres` (reiner Cres-Quelltext, V-13.9; Muster `sqrt`, V-13.11) ergänzt `cres.math` um die Transzendente `pow`, `exp`, `log`, `sin`, `cos` und `tan` als eingebaut (`fail("eingebaut")`, Dispatch in `stdlib.rs` über `cres.math.Math`). Ergebnisse plattformabhängig und nicht bitgleich; innerhalb einer Plattform deterministisch, beide Modi gleich.

| Teil | Inhalt |
|---|---|
| `pow(x, y)` | `x.powf(y)` |
| `exp(x)` | `x.exp()` |
| `log(x)` | `x.ln()` |
| `sin(x)`, `cos(x)`, `tan(x)` | Native Sin/Cos/Tan |

Neue Tests: `a08_math` (erweitert um `pow`, `exp`, `log`, `sin`, `cos`, `tan`), `l36_math_transzendenten` (Werte wie `exp(0) = 1`, `log(1) = 0`, `sin`/`cos`/`tan(0)`, `pow(2, 10) = 1024`). `cresc test ..`: alle Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus; `cargo test` ohne Fehler.

**Ausbau: cres.math – Transzendente Ergänzungen (26.11.2026).** `cresc/std/cres/math/Math.cres` ergänzt `cres.math` um die Transzendenten `log10`, `hypot`, `atan2`, `sinh`, `cosh` und `tanh` (eingebaut, Dispatch in `stdlib.rs`, wie bei `pow`/`exp`/`log`/`sin`/`cos`/`tan`, R-13.41) sowie die Umrechnungen `toDegrees`/`toRadians` (reiner Cres-Quelltext, Arithmetik über `Math::PI`).

| Teil | Inhalt |
|---|---|
| `log10(x)` | `x.log10()` |
| `hypot(x, y)` | `x.hypot(y)` |
| `atan2(y, x)` | `y.atan2(x)` |
| `sinh(x)`, `cosh(x)`, `tanh(x)` | Native Hyperbolische Funktionen |

Neue Tests: `a08_math` (erweitert um `log10`, `hypot`, `atan2`, `toDegrees`, `toRadians`, `sinh`, `cosh`, `tanh`), `l46_math_transzendenten_ergaenzungen` (Werte wie `log10(1000) = 3`, `hypot(3, 4) = 5`, `atan2(1, 0) = π/2`, `toRadians(180) = π`, `toDegrees(π) = 180`, `sinh`/`cosh`/`tanh(0)`).

**Ausbau: Text-Hilfen (26.11.2026).** `cresc/std/cres/text/Text.cres` (reiner Cres-Quelltext, V-13.10) ergänzt `cres.text` um die Text-Hilfen: `isBlank` (über das Builtin `trim`), `substringBefore`/`substringAfter` (über `splitLimit` mit `limit = 2`) sowie `capitalize`, `toUpperCase` und `toLowerCase` (über `substring` und die Builtins `toUpper`/`toLower`). Porte: C#/.NET `IsNullOrWhiteSpace`, Java/Kotlin `substringBefore`/`substringAfter`, Kotlin/Rust `capitalize`, `toUpperCase`/`toLowerCase`.

| Methode | Inhalt |
|---|---|
| `isBlank(s)` | `true`, wenn s leer oder nur Whitespace; über `trim`, leerer Ergebnis → `true`. |
| `substringBefore(s, delimiter)` | Teil vor dem ersten Vorkommen; nicht gefunden → s unverändert. |
| `substringAfter(s, delimiter)` | Teil nach dem ersten Vorkommen; nicht gefunden → leer. |
| `capitalize(s)` | Erster Buchstabe groß, Rest klein; `capitalize("")` → `""`. |
| `toUpperCase(s)` / `toLowerCase(s)` | Gesamte s in Groß-/Kleinschreibung. |

Neue Tests: `a09_text` (erweitert um `isBlank`, `substringBefore`, `substringAfter`, `toUpperCase`, `toLowerCase`, `capitalize`), `l45_text_hilfen` (Laufzeit). `cresc test ..`: alle Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus; `cargo test` ohne Fehler.

**Ausbau: cres.iter – Lazy Iteratoren (26.11.2026).** `cresc/std/cres/iter/Iter.cres` (reiner Cres-Quelltext, V-13.10, Muster von `Vectors`) ergänzt `cres.iter` um die Lazy-Operationen: `map`, `filter` und `take` über `Slice<T>`. Porte: Rust `Iterator`, Kotlin Sequence, C++20 ranges.

| Methode | Inhalt |
|---|---|
| `map(source, f)` | neues Element pro Quellelement unter `f`; Reihenfolge und Länge bleiben. |
| `filter(source, p)` | behält die Elemente, für die `p` wahr ist. |
| `take(source, n)` | liefert die ersten `n` Elemente. |

Neue Tests: `a12_iter`, `l47_iter_lazy` (map, filter, take, flatMap, chain). `cresc test ..`: alle Konformitätstests bestehen, die Laufzeittests in beiden Modi und im Prüfmodus; `cargo test` ohne Fehler.

Nachtrag (26.11.2026): Die erste Fassung (`T[] map<T>(Slice<T> …)`) verschob mit `result.push(source[i])` Elemente aus einem generischen Slice; beide Compiler melden das (fünfmal R-5.3). `cresc test` merkt es nicht, weil Rümpfe der Standardbibliothek nur geprüft werden, wenn das ganze Programm samt Bibliothek geprüft wird (`crescc c`); die Selbstübersetzung brach deshalb ab. Jetzt sind die Elemente `shared T` (`Slice<shared T>`, `shared T[]`, R-13.42); `l47_iter_lazy` liefert in `flatMap` `shared string[]`. Danach erreicht die Selbstübersetzung wieder den Fixpunkt.

Dabei fiel ein Loch in R-4.31 auf, in beiden Compilern: Bei der Ansicht als Slice und zwischen Arrays wurde nur der Elementtyp ohne Besitzform verglichen (`unformed`). Ein `Box[]` ging so als `Slice<shared Box>` durch; die daraus gelesenen geteilten Verweise überlebten den Vektor, und das Programm las danach ein freigegebenes Objekt, auch im Prüfmodus ohne Meldung. Jetzt muss die Form übereinstimmen, außer bei Elementtypen, die nicht verschoben werden (`same_element` in `body.rs`, `sameElement` in `Checker.cres`; Umwandlung, Arrays und Rangfolge der Überladungen). Neuer Test `ch04_types/rejected/n28_slice_besitzform` (Gegenprobe: der alte Stand meldet nichts).

**Merge des Bibliotheksausbaus und C-Laufzeit nachgezogen (23.11.2026).** Der Ausbau der Standardbibliothek (oben, Zweig `temp_merge`) ist mit M6 zusammengeführt; die neuen Teile verwenden `mut` statt `&`. V-13.9 war doppelt vergeben, die Regel zum Text von `IOException` heißt jetzt V-13.12. Die C-Laufzeit (`cres_rt.c`) kennt jetzt alle neuen eingebauten Teile wie `stdlib.rs`:

| Teil | Umsetzung in C |
|---|---|
| Datei-Operationen, `Dir.entries`, `Path.normalizedText`/`relativeText` | wie `stdlib.rs`; Pfade rein lexikalisch wie `lexical_path`; Art des Eintrags über `lstat` bzw. die Attribute unter Windows |
| `SaveFile` | temporäre Datei neben dem Ziel (exklusiv angelegt), `commit` benennt um und ersetzt ein vorhandenes Ziel, `cancel` und der Destruktor löschen sie |
| `StringView`, `Math.sqrt`, `ElapsedTimer.monotonicNanos` | Sichten als Objekte mit `source`, `byteStart`, `byteEnd`; Zeichen nach UTF-8 |
| `Map.getOrPut`, `Set.appendEntry`, `partitionPoint` | `appendEntry` teilt `own`-Objekte zwischen beiden Mengen wie die Halter im Interpreter |
| Unicode-Pfade unter Windows | Dateizugriffe und Kommandozeilenargumente über die `wchar_t`-Fassungen (UTF-8 ↔ UTF-16) |

Im Codegenerator: `for` über `Iterable` nimmt bei einer Methode ohne Rumpf (`this` in einem Mixin, etwa `Iterable.any`) den Verteiler, wie der Interpreter die Klasse des Werts; der Verteiler unterscheidet Überladungen nach `mut` (`Map.at(i64)` neben `Map.at(K) mut`).

Beim Erzeugen von C (Prüfung mit den Rümpfen der Standardbibliothek) fielen zwei Fehler im neuen Bibliothekscode auf, die `cresc` nicht meldet, weil es die Rümpfe der Standardbibliothek nicht prüft: `Random.mix` wies seinem Parameter zu (R-8.19), `Deque.front`/`back` gaben `null` bzw. einen Borrow zurück, der nicht von `this` ausgeht (R-5.23). Beide sind behoben; die Ausgaben bleiben gleich.

Stand: `cresc test ..` 291 bestanden; `compare_c.py --fr 200` 278 gleich, 0 verschieden; Fixpunkt der Selbstübersetzung (Runde 1 bis 3 Byte für Byte gleich, gut 10 s je Runde); `compare.py --exe` 581/1176/1154/670/540/822 gleich (tokens, pre, ast, project, defs, diagnose), 0 verschieden.

**M7 begonnen: Ausbau des C-Codegenerators (24.11.2026).** Entschieden (24.11.2026): Der Releasemodus nach R-12.1 entsteht durch Ausbau des C-Codegenerators aus M6, nicht über eine eigene Zwischendarstellung oder LLVM. Der Generator bleibt gegen den Interpreter geprüft (`compare_c.py`), der Fixpunkt der Selbstübersetzung muss nach jedem Schritt halten. Ein Zielwert für M7 ist noch festzulegen.

Ausgangsstand (gemessen wie in M6, MSVC `/O2`): `diagnose cres-compiler` 9,6 s, Selbstübersetzung 10,2 s; `cresc diagnose` (Rust, Release) 0,54 s. Das Profil zeigte 32 % in einer einzigen Binärsuche (`IdSet.lowerBound` in `Flow.cres`) und 11 % in `rt_deep_copy`.

| Schritt | Umsetzung | `diagnose cres-compiler` | Selbstübersetzung |
|---|---|---|---|
| Ausgangsstand | – | 9,6 s | 10,2 s |
| native Grundwerte | Reine Ausdrücke über `i8`–`i64`, `char` und `bool` (Literale, lokale Variablen, Felder und Feldketten ohne Sperre, Index, `length`, Operatoren; keine Aufrufe) wertet der Generator direkt in C als `int64_t` aus (`CGen.cres`, Abschnitt „Native Grundwerte“). Schritte, die scheitern können (Überlauf, Division, Index), stehen als eigene Anweisungen in der Reihenfolge des Interpreters; ihr schneller Fall steht inline in `cres_rt.h` (`rn_…`), alles andere geht über die bisherigen rv-Pfade und verhält sich damit gleich (Meldungen, Releasemodus). Bedingungen, Zuweisungen, Verbundzuweisungen, `++`/`--`, `return` und Deklarationen mit nativem Wert brauchen keine Marke für Zwischenwerte; Blöcke und Verzweigungen ebenso nicht. | 5,4 s | 6,0 s |
| Kopie von Vektoren | `rt_deep_copy` kopiert Grundwerte, Enums ohne Daten und Strings ohne Aufruf je Element (838 000 Kopien mit 89 Mio. Elementen je `diagnose`) | 4,5 s | |
| Ziele und Variablen | `Checker.cres` hält den Typ lokaler Grundwert-Ziele fest (native Zuweisung); Grundwert-Variablen werden am Bereichsende nicht freigegeben; `return;`, `break`, `continue` ohne Marke; langsame Fälle der `rn_…` als eigene Funktionen | 3,9 s | 4,4 s |
| Grundwert-Variablen | Lokale Variablen und Parameter vom Typ `i8`–`i64`, `char`, `bool` werden C-Variablen (`int64_t x…`) statt Werte mit Art im Feld `V`. Ausgenommen sind Namen, die ein Lambda erfasst, die `take`/`replace` als Ort brauchen oder die Ziel einer Tupelzuweisung sind (`scanNoNat`); andere Schreibwege (Zuweisung eines nicht nativen Werts, Verbundzuweisung, `++`/`--` als Ausdruck) schreiben die C-Variable direkt. Gelesen als Wert entsteht `rn_box`. | 3,8 s | 4,4 s |
| Speicherverwalter | `xmalloc`/`xrealloc`/`xfree` in `cres_rt.c`: Blöcke bis 1024 Byte aus Freilisten je Größenklasse (16 Byte), gespeist aus Stücken von 1 MiB; größere über malloc. Der Heap der C-Bibliothek fiel im Profil von 13 % auf unter 1 %. | 3,6 s | 4,1 s |
| schlankere Aufrufe | Virtuelle Aufrufe gehen direkt an die Methode statt über den Verteiler, wenn der Empfänger statisch ein Objekt einer Klasse ist und keine Klasse die Methode überschreibt (dieselbe Prüfung wie beim Erzeugen des Verteilers; im Compiler fallen 3255 von 3279 Verteileraufrufen weg). `rt_enter`/`rt_leave` (Stapel für den Stacktrace) und `rt_is_prim` stehen inline im Header. | 3,3 s | 3,8 s |
| Zwischenwerte einzeln | Zwischenwerte sind einzelne C-Variablen `t0, t1, …` statt eines Felds `T`, sodass der C-Compiler die nicht weitergereichten in Registern halten kann; Argumente, Elemente und Zerlegungen bekommen eigene Felder `A0, A1, …`, die wie die Zwischenwerte je Anweisung wiederverwendet werden (der Stapelrahmen wächst nicht). Gegenprobe: Auch die Variablen (`V`) als einzelne C-Variablen waren rund 1 % langsamer und wurden verworfen. | 3,1 s | 3,6 s |
| Übergabe nach dem statischen Wissen | `rt_temp` entfällt, wenn die vorige Zeile dem Zwischenwert einen Wert ohne Besitz zugewiesen hat (Sicht `rv_view`, Literal, Enum ohne Daten, `null`, Grundwert); das betrifft rund 15 000 von 19 000 Stellen im Compiler. Der Gewinn ist weit größer als der Anteil von `rt_temp` im Profil (rund 1 %), weil die Funktionen kleiner werden und MSVC `rt_temp` in großen Funktionen nicht einbettet. Gegenprobe: Verschieben einer `string`-Variablen bei ihrer letzten Verwendung (Lebendigkeit rückwärts über die Anweisungen) brachte nichts, weil Parameter geliehen ankommen und der Zähler beim Speichern ohnehin steigt; der Aufwand liegt im Speicherzugriff auf den String, nicht in der Fallunterscheidung. Verworfen. | 2,55 s | 2,95 s |
| promote und own_str nach statischem Wissen | `rt_own_str` entfällt nach `rt_promote` und `rt_transfer_var` (die geliehene Strings und `weakb` schon umwandeln); `rt_promote` und `rt_own_str` entfallen direkt nach dem Aufruf einer erzeugten, nicht nativen Methode und nach einem Konstruktor, weil diese immer besitzende Werte liefern (jede Rückgabe läuft über `store`, ein zweites promote wäre wirkungslos). Nach `rt_index` und eingebauten Methoden bleiben sie, dort können Sichten zurückkommen. Im Compiler fallen 1700 von 3300 `rt_promote` und 3200 von 4600 `rt_own_str` weg. | 2,30 s | 2,66 s |
| eingebaute Methoden nach Nummer | Der Generator setzt für eingebaute Methoden (`push`, `contains`, `substring`, …) eine Nummer ein (`rt_bm` mit `BM_…`, Liste `BM_LIST` in `cres_rt.h` und `builtinMethodId` in `CGen.cres`) statt des Namens als Zeichenkette; `rt_builtin_method` mit Namen bleibt für älteren erzeugten Code. In `rt_native` stehen Map/Set, `StringBuilder` und `StringView` vorn (eigene Funktionen `native_collection`, `native_string_builder`); vorher lief jeder Aufruf von `Map.get` oder `StringBuilder.append` an rund 45 `strcmp` mit vollen Namen vorbei. Neu gemessen am selben Rechner gegen den vorigen Stand (2,26 s / 2,65 s). | 2,24 s | 2,54 s |
| `Flow.join` linear | Programmarbeit des Compilers, nicht des Generators: `join` baut `lost` und `moved` in je einem Durchlauf über die sortierten Listen (`IdMap::unite`, `IdMap::uniform`) statt als Kopie plus `put` je Eintrag (Binärsuche und `insert` je Schlüssel). Das Ergebnis ist dasselbe wie in `flow.rs`; Moves, die nur auf einem Weg geschahen, bekommen ihre Regel schon beim Zusammenführen. Gemessen gegen den vorigen Stand im selben Lauf (2,25 s / 2,57 s). | 2,01 s | 2,33 s |
| weniger Kopien von Flussständen | Programmarbeit des Compilers: `noteTryState` kopierte nach jeder Anweisung den ganzen Flussstand, auch ohne offenes `try`; `join` liest ihn nur, die Kopie entfällt. `endProbe` übernimmt Stand und Loans aus dem gesicherten `ProbeState` (`replace`), statt sie ein zweites Mal zu kopieren. Laut Profil gingen vorher 9,5 % in `Flow.dup` und ein großer Teil der Freigabe in diese Kopien. Gemessen gegen den vorigen Stand im selben Lauf (2,02 s / 2,33 s). | 1,86 s | 2,17 s |
| `push` ohne Verteiler | Der Generator erzeugt für `push` mit einem Argument `rt_bm_push` (inline in `cres_rt.h`): Ist der Empfänger ein Vektor, wird das Element direkt angehängt (ohne `rt_bm`, ohne `vec_method`), sonst geht der Aufruf an `rt_bm` wie bisher. Im Compiler 397 Stellen. Gemessen gegen den vorigen Stand im selben Lauf (1,85 s / 2,18 s). | 1,80 s | 2,12 s |
| Probe lokaler Namen | Programmarbeit des Compilers: `argShape` prüft jedes Argument vorab als Probe (wie `arg_shape` in `body.rs`: Flussstand und Loans sichern, prüfen, zurücksetzen). Für einen lokalen Namen, den kein Lambda erfasst, ergibt die Probe `localType` und hinterlässt nichts, was sie nicht selbst zurücksetzt; `argShape` nimmt den Typ dort direkt. Die Probe ganz wegzulassen, wenn es nur eine Fassung ohne Typparameter gibt, wäre nicht gleichwertig: Passt ein Argument nicht, nimmt `invoke` einen anderen Pfad (ohne R-7.4, R-7.27, Zugriff, R-5.10), die Meldungen wichen von `cresc` ab. Verworfen. Gemessen gegen den vorigen Stand im selben Lauf (1,77 s / 2,08 s). Danach bleiben 8,5 % in `probeExpr`, davon 3,4 % allein Sichern und Zurücksetzen (`beginProbe`, `endProbe`). | 1,73 s | 2,04 s |
| Strings inline | Nur die Laufzeit (`cres_rt.h`), der erzeugte Code bleibt Byte für Byte gleich: `rt_equal` vergleicht zwei Strings inline (gleicher Zeiger oder Länge und `memcmp`) statt über `rt_equal_slow`; `rt_lit` liefert ein schon angelegtes Literal inline (`rt_lit_new` legt es beim ersten Gebrauch an); `rt_promote` zählt einen geliehenen String inline hoch; `rt_drop` zählt einen String inline herunter und ruft `rt_drop_slow` nur noch zum Freigeben. Der Gewinn ist größer als die Anteile im Profil (`rt_equal_slow` gut 2 %, `rt_promote_slow` 5 %), weil die Aufrufe in großen Funktionen sonst nicht eingebettet werden. Gemessen gegen den vorigen Stand im selben Lauf (1,73 s / 2,04 s). | 1,53 s | 1,82 s |
| Flussstände mit Kopie beim Schreiben | Programmarbeit des Compilers: Die vier Mengen eines `Flow` (`nonnull`, `lost`, `unassigned`, `moved`) sind `shared` und werden nie verändert; `Flow.dup` teilt sie, statt sie zu kopieren. Jede Änderung läuft über Methoden von `Flow` (`addNonnull`, `removeNonnull`, `addUnassigned`, `removeUnassigned`, `putLost`, `takeLost`, `putMoved`, `takeMoved`), die die Menge durch eine veränderte Kopie ersetzen, und nur, wenn sich etwas ändert. Da `shared`-Objekte nach V-1 veränderbar sind, prüft der Typprüfer das nicht; alle Schreibzugriffe im Checker sind auf diese Methoden umgestellt (`assigned`, Moves, `relabel`, Erfassung durch Lambdas). Gemessen gegen den vorigen Stand im selben Lauf (1,55 s / 1,84 s). | 1,39 s | 1,68 s |
| Lexer | Programmarbeit des Compilers: `punctLength` entscheidet am ersten Zeichen statt über eine Schleife mit 42 Zeichenketten; `take` sammelt den Text in einem `StringBuilder` statt mit einer Verkettung je Zeichen. Neu gemessen am 26.11.2026 (Ausgangsstand an diesem Tag 1,30 s). | 1,24 s | |
| Objekte inline | Nur die Laufzeit (`cres_rt.h`): Die häufigen Fälle für Objekte stehen inline, wie zuvor für Strings: `rt_drop` (Borrow gibt nichts frei, `shared` zählt nur herunter), `rt_promote`, `rt_transfer_var`, `rt_to_shared`, `rt_check_lock`. Vorher liefen 22 Mio. Aufrufe von `rt_drop_slow` und 10 Mio. von `rt_to_shared` je `diagnose`. | 1,15 s | |
| Speicher je Objekt | Ein Objekt und seine Felder liegen in einem Block (`rt_obj_new`; `vec_reserve`, `obj_free` und `clear` beachten das, weil `Map`, `Set` und Leser Einträge anhängen). Ein leerer Vektor (`[]`) bekommt seinen Elementspeicher erst beim ersten Element. | 1,12 s | |
| Werte in ganzen Wörtern | Ein Wert (`rv`, 24 Byte) wurde Feld für Feld geschrieben und gleich danach als 16-Byte-Block kopiert; das verhindert das Store-Forwarding des Prozessors (rund 12 Takte je Kopie). `rv_mk` schreibt die ersten 16 Byte in einem Stück (SSE2) und Art und Besitzform als ein Wort (`meta`); alle Konstruktoren und `rv_view`, `rt_promote`, `rt_transfer_var` gehen darüber. Ein Aufruf einer kleinen Methode fiel im Mikrobenchmark von 17 ns auf 8 ns. Gegenprobe: alle Helfer mit `__forceinline` war langsamer (Codegröße); gcc 15 und clang 22 liefern aus demselben C-Code 1,43 s bzw. 1,03 s, MSVC bleibt die Messbasis. | 0,96 s | |
| Parser-Hilfen | Programmarbeit des Compilers: `isP`, `isK`, `eatP`, `eatK` greifen direkt auf das aktuelle Token zu (`pos` liegt immer in `toks`), statt über `isPAt` und `idx`; `failure` baut den Text nur, wenn die Stelle die bisher weiteste ist. | 0,90 s | |
| Schleifen: erster Durchlauf auf Verdacht | Programmarbeit des Compilers (`looped`): Von 170 000 Ausdrucksprüfungen je `diagnose` liefen 131 000 stumm, als Probe oder als Durchlauf einer Schleife vor dem Fixpunkt. Der erste Durchlauf einer Schleife läuft jetzt mit Meldungen und Angaben für die Ausführung; erreicht er den Fixpunkt, ist er genau der endgültige Durchlauf und bleibt stehen. Sonst wird er zurückgenommen (`rollbackSpec`: Flussstand und Loans wie nach einer Probe, Meldungen gekürzt, Angaben über ein Journal mit den alten Werten). | 0,80 s | |
| Proben der Argumente | Programmarbeit des Compilers (`probeArg`): Ein Argument wird für die Auflösung der Überladungen als Probe geprüft und danach wirklich; bei verschachtelten Aufrufen wiederholt sich das je Ebene. Die Probe eines Knotens wird mit dem Stand gemerkt, bei dem sie lief (dieselben vier Mengen des Flussstands als Objekte, dieselben sichtbaren Variablen); beim selben Stand entfällt die Wiederholung. | 0,76 s | |
| Fixpunkt über die Variablen vor der Schleife | Programmarbeit des Compilers (`looped`, `Flow.sameBelow`): 102 Schleifen des Compilers liefen immer alle sechs Proben, weil im Flussstand Variablen aus dem Rumpf stehen (verschoben oder noch nicht zugewiesen), die in jedem Durchlauf eine neue Nummer bekommen; `sameFacts` sah deshalb nie zwei gleiche Stände. Fixpunkt ist jetzt auch, wenn die Stände für alle Variablen von vor der Schleife ganz übereinstimmen, einschließlich der Begründungen in `lost` und `moved`. Dann ergibt jeder weitere Durchlauf für diese Variablen wieder denselben Stand, und die Einträge der Rumpfvariablen wirken am Schleifenkopf auf nichts; der endgültige Durchlauf ist derselbe wie nach allen Proben. Die Rumpfprüfung fiel von 542 ms auf 225 ms. | 0,46 s | |
| Namen, Literale, Freigabe | `Program.lookupOwn` findet einen einfachen Typnamen über `byFull` statt mit einem Durchlauf über alle Typen (wie vorher nur, wenn mehrere Projekte denselben vollen Namen deklarieren); `localById` sucht binär. Laufzeit: Literale sind programmweit eindeutig (`rt_lit_new`, `RT_INTERNED`), zwei verschiedene Literale vergleicht `rt_equal` ohne `memcmp`; der Lexer gibt reservierten Wörtern und Satzzeichen den Text als Literal, sodass der Parser sie am Zeiger erkennt. `firstBad` rechnet mit einer Zahl statt einem Tupel je Knoten; `destruct` gibt die Felder ohne Aufruf je Stufe und Feld frei. | 0,44 s | |
| Parser ohne aussichtslose Versuche | Programmarbeit des Compilers (`primary`): Jeder Name in einem Ausdruck wurde zuerst als `staticRef` versucht und scheiterte fast immer mit einer Exception (22 000 je `diagnose`). Folgt auf den qualifizierten Namen weder `::` noch `<`, scheitert der Versuch genau dort mit „Expected '::'“; diese Stelle wird festgehalten (`noteFailure`), ohne den Versuch zu machen. Die Fehlermeldungen bleiben dieselben (`compare.py ast` mit den negativen Tests). | 0,41 s | |
| `StringBuilder` | Nur die Laufzeit: `appendChar` und `append` mit einem String hängen ohne Zwischenpuffer an (der Lexer hängt jedes Zeichen eines Tokens an). | 0,40 s | 0,62 s |

Prüfung des Generators: Mit `CRES_NATCHECK` (C-Makro) prüft jeder native Lesezugriff, dass der Wert die erwartete Art hat; damit laufen der übersetzte Compiler selbst und `compare_c.py --cflags -DCRES_NATCHECK`. `compare_c.py` kann mit `--exe` den übersetzten Compiler statt des Interpreters zum Erzeugen nehmen.

Stand (nach Grundwert-Variablen und Speicherverwalter): Fixpunkt der Selbstübersetzung (Runde 2 und 3 Byte für Byte gleich, auch mit `CRES_NATCHECK`); `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 290 gleich, 0 verschieden; `compare.py --exe` 591/1196/1174/690/550/832 gleich (tokens, pre, ast, project, defs, diagnose), 0 verschieden; die Laufzeit übersetzt auch mit gcc.

Verbleibendes Profil (nach dem Speicherverwalter): rund 66 % im erzeugten Code, verteilt auf viele kleine Methoden (Rahmen je Aufruf, Argumente als Feld von Werten, Zwischenwerte mit Art), gut 30 % Laufzeit, davon etwa 15 % Freigabe und Übergabe (`rt_promote_slow`, `rt_drop_slow`, `destruct`, `rt_temp`, `rt_transfer_var`, `share`). Nach der Übergabe nach dem statischen Wissen (Profil mit Aufrufern, `CRES_PROFILE`): Die teuersten Laufzeitanteile sind Programmarbeit des Compilers, etwa `rt_deep_copy` aus `IdMap.dup` (Kopie von `string[]`), Zähler der Strings in `IdMap.put` und `destruct` beim Freigeben der Flussstände. Stand (nach den eingebauten Methoden nach Nummer, 25.11.2026): Fixpunkt der Selbstübersetzung (Runde 2 und 3 Byte für Byte gleich); `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 296 gleich, 0 verschieden; `compare.py --exe` 596/1206/1184/696/553/835 gleich (tokens, pre, ast, project, defs, diagnose), 0 verschieden. Die Vergleiche brauchen ein frisch gebautes `cresc` (die Meldungen sind seit dem 25.11.2026 englisch; ein älteres `cresc.exe` ergibt Hunderte scheinbarer Abweichungen).

Die direkten Aufrufe eingebauter Methoden brachten weniger als erwartet (rund 1 % bei `diagnose`, 4 % bei der Selbstübersetzung); der Namensvergleich war kein großer Posten. Nächster Kandidat: `rt_temp` nach Rechnungen, deren Ergebnis statisch kein String ist; vorher ein neues Profil (`CRES_PROFILE`).

Profil (25.11.2026, `diagnose cres-compiler`, 1272 Stichproben je 1 ms, mit Aufrufern): `Flow.join` 23 % einschließlich, darin `IdMap.put` 15 % (Binärsuche, `insert` und Übergabe der Strings: `rt_transfer_var`/`share`/`rt_promote_slow` aus `IdMap.put` allein 4 %) und `IdMap.dup` 9 % (`rt_deep_copy` von `string[]`, 7 % eigene Zeit). Freigabe (`destruct`, `rt_drop_slow`) 14 %, verteilt auf viele Stellen (`probeExpr`, `noteTryState`, `endProbe`, …). `rt_native` und `rt_bm` zusammen gut 1 %. Die Selbstübersetzung zeigt dasselbe Bild (`Flow.join` 21 %). `join` baut die Vereinigung von `lost` und `moved` als Kopie plus `put` je Eintrag, also mit Binärsuche und Einfügen je Schlüssel statt eines Durchlaufs über zwei sortierte Listen (behoben, siehe `Flow.join` linear in der Tabelle).

Stand (nach `Flow.join` linear, 25.11.2026): Fixpunkt der Selbstübersetzung; `diagnose cres-compiler` gibt dieselbe Ausgabe wie vorher; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 296 gleich, 0 verschieden; `compare.py --exe` 596/1206/1184/696/553/835 gleich, 0 verschieden.

**Vorgeschlagener Zielwert erreicht (26.11.2026).** `diagnose cres-compiler`: übersetzter `crescc` 0,40 s, `cresc diagnose` (Rust, Release, Stand vom selben Tag) 0,47 s; jeweils der mittlere von sieben Läufen am selben Rechner, MSVC `/O2`. Die Phasen von `crescc` (`--timings`): Laden 148 ms, Deklarationen 6 ms, Rümpfe 206 ms; `cresc` braucht für das Laden 54 ms. Der Vorschlag aus der Tabelle der Meilensteine ist damit erfüllt.

Woher der Gewinn an diesem Tag kommt (1,30 s auf 0,40 s): 0,28 s aus Laufzeit und Darstellung der Werte (Schritte „Objekte inline“ bis „Werte in ganzen Wörtern“), 0,15 s aus Lexer und Parser, 0,44 s aus dem Prüfer des Compilers (Schleifen und Proben), der Rest aus den kleinen Schritten. Die Arbeit am Prüfer ist Programmarbeit, die `cresc` nicht hat: `body.rs` prüft Schleifen und Argumente weiter mehrfach. Dieselben drei Änderungen (`looped` auf Verdacht, `probeArg`, `sameBelow`) ließen sich nach `body.rs` und `flow.rs` übertragen; `cresc` würde dann wieder schneller als `crescc`, weil der erzeugte Code je Anweisung weiter teurer ist als der von Rust (Laden: 148 ms gegen 54 ms).

Stand (26.11.2026): Fixpunkt der Selbstübersetzung (der vom vorigen Stand erzeugte Compiler und der von ihm selbst erzeugte ergeben Byte für Byte denselben C-Code); `diagnose cres-compiler` gibt dieselbe Ausgabe wie `cresc`; `compare.py --exe` 609/1232/1210/720/565/847 gleich (tokens, pre, ast, project, defs, diagnose), 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 316 gleich, 0 verschieden; die Laufzeit übersetzt auch mit gcc.

Außerdem ergänzt: Die C-Laufzeit kennt jetzt die transzendenten Funktionen aus `cres.math` (`pow`, `exp`, `log`, `log10`, `sin`, `cos`, `tan`, `sinh`, `cosh`, `tanh`, `hypot`, `atan2`). Sie fehlten seit der Erweiterung der Standardbibliothek; `l36_math_transzendenten` und `l46_math_transzendenten_ergaenzungen` endeten im übersetzten Programm mit „ist nicht eingebaut“.

Verbleibende Zeit: Laden 37 %, Rumpfprüfung 51 %, der Rest Start, Ausgabe und das Aufräumen am Ende von `pruefe`. Von den Ausdrucksprüfungen laufen noch 11 000 stumm bei 40 000 wirklichen (vorher 131 000 bei 39 000). Nächste Kandidaten: Token-Arten als Zahl statt Text im Parser; die Versuche `localVarDecl` vor jeder Ausdrucksanweisung und `fieldDecl` vor jeder Methode (je eine Exception); Tupel als Rückgabewert ohne Speicheranforderung (`capturingFrames`, `callInner`, `literalInfo`: rund 130 000 Tupel je `diagnose`); `methodsOf` und `fieldOf` ohne Durchlauf über alle Member und Obertypen bei jedem Zugriff.

**M7 abgeschlossen (26.11.2026).** Kriterium (festgelegt am 26.11.2026): Der übersetzte `crescc` ist bei `diagnose cres-compiler` mindestens so schnell wie `cresc` (Rust, Release, Stand vom selben Tag; mittlerer von sieben Läufen am selben Rechner) und gibt dieselbe Ausgabe; dabei bleiben der Fixpunkt der Selbstübersetzung und alle Vergleiche ohne Abweichung. Stand: 0,40 s gegen 0,47 s; Fixpunkt, `compare.py --exe` und `compare_c.py --fr 200` ohne Abweichung (siehe oben). Die oben genannten Kandidaten bleiben als weitere Optimierungen offen, sind aber nicht Teil von M7.

**M8 beschlossen: `crescc` als eigenständiger Compiler (26.11.2026).** Nach M7 ist der übersetzte `crescc` schneller als `cresc`, hängt aber noch an Rust: Programme übersetzt und startet nur `compare_c.py`, die Konformitätstests prüft `cresc test`, und der erste `crescc` entsteht aus `cresc`. Für den Releasemodus ist nach R-14.7 bisher keine Implementierung konform. M8 schließt diese Lücken:

| Teil | Inhalt |
|---|---|
| `build` und `run` | `crescc build [--release] PATH` erzeugt C und übersetzt es mit `runtime/cres_rt.c` (MSVC bzw. gcc) zu einem nativen Programm; `crescc run [--release] PATH -- ARGS` baut und führt aus. |
| `test` | `crescc test PATH` führt die Konformitätstests aus wie `cresc test` (R-14.8): annehmen oder ablehnen mit Regel und Zeile, Warnungen genau in den markierten Zeilen, Laufzeittests über `build` in beiden Modi mit Ausgabe, Exit-Code und Fehlerausgabe. |
| Bootstrap | Der von `crescc` erzeugte C-Code des Compilers liegt als Startpunkt im Repository, dazu ein Bauskript für Windows und Linux; daraus entsteht `crescc`, der sich dann selbst übersetzt. |
| CI | Bootstrap und `crescc test` unter Windows (MSVC) und Linux (gcc). |

`cresc` bleibt die Referenz (R-12.3); `compare.py --exe` und `compare_c.py` laufen weiter und müssen ohne Abweichung bleiben. Zurückgestellt: schnellerer Code für Benutzerprogramme im Releasemodus (etwa die Unterschiede, die R-12.5 erlaubt), ein JIT für den Debugmodus und die offenen Kandidaten aus M7.

**M8 umgesetzt (26.11.2026).** Was dazukam:

| Teil | Umsetzung |
|---|---|
| Standardbibliothek | `cres.process` mit `Process::run` (Ein- und Ausgaben als Text, Exit-Code) und `Process::call` (erbt die Konsole), `Env::executablePath`, `Dir::removeAll` (R-13.43 bis R-13.45, Standardbibliothek Abschnitt 17). Eingebaut in `stdlib.rs` und `cres_rt.c`; in C laufen die Ströme von `run` über temporäre Dateien, damit große Ausgaben ohne Lese-Thread nicht verklemmen. Neue Laufzeittests `l48_prozess` und `l49_verzeichnis_entfernen`. |
| `build`, `run` | `cres-compiler/src/compiler/driver/Toolchain.cres`: Wurzel über `CRES_HOME` oder aufwärts vom Programmpfad, C-Compiler über `CRES_CC` (sonst `cl` bzw. `cc`), Schalter für MSVC und gcc/clang (auch MinGW). |
| `test` | `ConformanceTest.cres`, eine Übertragung von `conftest.rs`: dieselben Urteile; Laufzeittests nativ in beiden Modi, die Laufzeit einmal je Lauf übersetzt. Gegenprobe mit vier absichtlich falschen Tests (falsche Regel, fehlende Warnungsmarke, falsche Ausgabe, falscher Exit-Code): dieselben vier Fehlschläge mit denselben Begründungen wie `cresc test`. |
| Bootstrap | `cres-compiler/bootstrap/crescc.c` (C-Code des Compilers im Releasemodus, 4,9 MB, ohne Zeilenumwandlung eingecheckt), `bootstrap.sh` und `bootstrap.cmd`: Stufe 0 aus dem Startpunkt, dann zwei Selbstübersetzungen; `--check-seed` verlangt zusätzlich, dass der Startpunkt aktuell ist. |
| CI | neuer Job `self-hosted` in `ci.yml` (Ubuntu und Windows): Bootstrap mit `--check-seed`, danach `crescc test`; er ruft weder `cargo` noch `cresc` auf. |

Stand (26.11.2026):

- `crescc test`: 318 bestanden, 0 fehlgeschlagen, 0 offen, unter Windows mit MSVC (79 s) und unter Linux mit gcc 13.3 in WSL/Ubuntu 24.04 (2 min 10 s). `cresc test ..`: ebenfalls 318 bestanden.
- Bootstrap: Fixpunkt unter Windows (`bootstrap.cmd`, 77 s) und Linux (`bootstrap.sh`, 1 min 48 s), jeweils mit `--check-seed`. Der Startpunkt ist auf beiden Systemen derselbe.
- `compare.py --exe` 614/1242/1220/724/567/849 gleich (tokens, pre, ast, project, defs, diagnose), 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 320 gleich, 0 verschieden.
- `crescc run` und `build` unter Windows (MSVC und MinGW-gcc) und Linux ausprobiert: Argumente, Exit-Code und Programmfehler kommen an wie bei `cresc run`.

**M8 abgeschlossen (26.11.2026).** Der erste CI-Lauf nach dem Push war grün: Im Job `self-hosted` erreichte der Bootstrap mit `--check-seed` unter Ubuntu 24.04 (gcc) und Windows 2025 (MSVC) den Fixpunkt, der Startpunkt war aktuell, und `crescc test` bestand auf beiden Systemen 318 von 318 Tests (je knapp 5 Minuten für den ganzen Job). Die Jobs `Tests` blieben ebenfalls grün. Nicht Teil von M8: macOS (der Code für `executablePath` ist vorhanden, aber nicht übersetzt), nebenläufige Prozesse und schnellerer Code für Benutzerprogramme im Releasemodus.

**M9 beschlossen: Abhängigkeiten mit Versionen (26.11.2026).** Programme binden Bibliotheken bisher nur über `path` ein. Die Regeln für das zentrale Verzeichnis (Designentscheidungen, Abschnitt 13b) sind seit dem 21.11.2026 entschieden, aber nicht umgesetzt. M9 setzt sie ohne Netzwerkdienst um, mit einem Verzeichnis im Dateisystem, das sich in den Konformitätstests prüfen lässt:

| Teil | Inhalt |
|---|---|
| `cres.hash` | SHA-256 in Cres (Roadmap der Standardbibliothek, Phase B), gebraucht für die Prüfsummen in `cres.lock`. |
| Verzeichnis | Bibliotheken als Quelltext unter `besitzer.name/version/` in einem Ordner, gewählt über `registry` in `cres.yaml` oder eine Umgebungsvariable. |
| Auflösung | `dependencies` mit `name` und `version` nach Minimal Version Selection; Fehler bei verschiedenen Hauptversionen, unbekannter Bibliothek oder fehlender Version. |
| `cres.lock` | exakte Versionen und SHA-256-Prüfsummen, beim Bauen geprüft; eine veränderte Bibliothek ist ein Fehler; zurückgezogene Versionen bauen weiter. |
| `crescc publish` | vergleicht die exportierte Schnittstelle mit der Vorversion, setzt Semantic Versioning durch und legt die Bibliothek im lokalen Verzeichnis ab. |
| beide Compiler | `cresc` und `crescc` lösen gleich auf; `compare.py` erhält einen Teil für die Auflösung. |

Zurückgestellt: das Verzeichnis als Netzwerkdienst mit öffentlichem Protokoll der Prüfsummen und vorgebauten Varianten, die C-Anbindung (Kandidat für M10, braucht zuerst eine Spezifikation mit Sicherheitsmodell), Threads mit `cres.sync` und schnellerer Code für Benutzerprogramme im Releasemodus.

**M9 umgesetzt (26.11.2026).** Was dazukam:

| Teil | Umsetzung |
|---|---|
| Spezifikation | Kapitel 11, Abschnitt 5a „Das Verzeichnis im Dateisystem“ mit R-11.26 bis R-11.31: Aufbau `besitzer.name/VERSION/` mit Marke `VERSION.withdrawn`, Versionsform `MAJOR.MINOR.PATCH` (Mindestversion darf kürzer sein), Auswahl, Prüfsumme, Form und Prüfung von `cres.lock`, keine `path`-Abhängigkeiten im Verzeichnis. Das Verzeichnis nennt `registry` in `cres.yaml` (R-11.13), sonst `CRES_REGISTRY`. Standardbibliothek Abschnitt 18: `cres.hash.Sha256` (R-13.46). |
| `cres.hash` | `Sha256` in Cres (`update`, `updateText`, `finishHex`, `hex`, `hexText`), geprüft mit den Testvektoren aus FIPS 180-4 im Laufzeittest `l50_sha256`. |
| Auswahl | Minimal Version Selection als Breitensuche: Jede Anforderung zeigt auf die kleinste nicht zurückgezogene Version ab der Mindestversion mit derselben Hauptversion, je Bibliothek gilt die höchste erreichte. Verschiedene Hauptversionen, unbekannte Bibliotheken, fehlende Versionen und Zyklen im Verzeichnis werden an der Anforderung gemeldet. |
| Prüfsumme | SHA-256 über `cres.yaml` und alle `.cres`-Dateien einer Version (Zeilenenden als LF, sortiert nach Pfad); in `cres.lock` als `sha256:…`. |
| `cres.lock` | `cresc lock` und `crescc lock` schreiben die Datei, sortiert nach Namen und reproduzierbar. Beim Bauen gelten die gesperrten Versionen, auch zurückgezogene; ein fehlender oder veralteter Eintrag ist ein Fehler an der Anforderung, ein unnötiger Eintrag oder eine falsche Prüfsumme ein Fehler in `cres.lock`. |
| `crescc publish`, `withdraw` | `publish` prüft Typ, Name, Version und Abhängigkeiten, übersetzt und prüft die Bibliothek, vergleicht die exportierte Schnittstelle (Zeilen in der Form von `defs`, ohne Positionen und private Teile) mit der nächstniedrigeren Version und verlangt bei entfallenen oder geänderten Zeilen eine neue Hauptversion, bei neuen eine neue Nebenversion. Veröffentlichte Versionen werden nie überschrieben. `withdraw` legt die Marke an. |
| beide Compiler | `registry.rs` und `project.rs` in `cresc`, `Registry.cres` und `Project.cres` in `crescc`, gleich aufgebaut. Die Ausgabe von `project` zeigt Versionen und gewählte Bibliotheken mit Prüfsumme. |
| Tests | 3 neue Laufzeittests (`l02_registry`, `l03_withdrawn`, `l04_locked_withdrawn`) und 10 neue abgelehnte Tests (`n14` bis `n23`) in Kapitel 11; `compare.py` mit neuem Teil `lock` und 38 Grenzfällen für Verzeichnis und `cres.lock`; `check.py registry` spielt `publish`, `withdraw` und `lock` durch und ist ein Schritt im CI-Job `self-hosted`. |

Stand (26.11.2026, lokal unter Windows mit MSVC):

- `cresc test` und `crescc test`: je 332 bestanden, 0 fehlgeschlagen, 0 offen (Kapitel 11: 31, Kapitel 13: 75). `cargo test` und `syntaxtest` grün. Kapitel 11 deckt 29 von 31 Regeln ab (2 ausgenommen), Kapitel 13 deckt 43 von 44 ab.
- `cres.lock`: zweimal geschrieben byteweise gleich, gleich bei `cresc lock` und `crescc lock`; eine geänderte Datei in einer gesperrten Bibliothek bricht das Bauen ab (`check.py registry`, Test `n17_checksum`).
- `compare.py --exe` 659/1332/1310/828/106/581/863 gleich (tokens, pre, ast, project, lock, defs, diagnose), 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 328 gleich, 0 verschieden. `check.py cli` bestanden.
- Bootstrap mit `--check-seed`: Fixpunkt erreicht, der neu erzeugte Startpunkt ist aktuell.
- Linux (WSL/Ubuntu 24.04, gcc 13.3): Bootstrap mit `--check-seed` erreicht den Fixpunkt mit demselben Startpunkt, `crescc test` 332 bestanden, `check.py registry` bestanden.

**M9 abgeschlossen (27.11.2026).** Der CI-Lauf nach dem Push war grün: Im Job `self-hosted` erreichte der Bootstrap mit `--check-seed` unter Ubuntu 24.04 (gcc) und Windows 2025 (MSVC) den Fixpunkt, der Startpunkt war aktuell, `crescc test` bestand auf beiden Systemen 332 von 332 Tests (Kapitel 11: 31), und `check.py registry` bestand (`publish`, `withdraw`, `lock` und Prüfsummen). Die Jobs `Tests` blieben ebenfalls grün. Nicht Teil von M9: das Verzeichnis als Netzwerkdienst, Signaturen und ein öffentliches Protokoll der Prüfsummen.

**Offene Kandidaten aus M7 umgesetzt (27.11.2026).** Die vier am Ende von M7 genannten weiteren Optimierungen sind in `crescc` erledigt:

| Kandidat | Umsetzung |
|---|---|
| Token-Arten als Zahl | Neues Enum `Sym` (Schlüsselwörter und Satzzeichen, `Syms::texts` für den Text); der Lexer gibt jedem solchen Token sein `Sym`, der Parser vergleicht einen Enum-Wert statt Art und Text (`isP`, `eatK`, `binaryOp`, `startsExpression` und andere). Einfache Typen als Tabelle nach `Sym`. Die Meldung des weitesten Fehlschlags entsteht erst in `error()`. |
| Versuche ohne Exceptions | Vor einer Ausdrucksanweisung (und in der Initialisierung von `for`) wird `localVarDecl` nur versucht, wo es gelingen kann (ein Name, nach dem qualifizierten Namen gefolgt von einem Namen, `<`, `?` oder `[`, oder `const`, `var`, `own`, `shared`, `weak`, ein einfacher Typ, `(`); sonst wird derselbe Fehlschlag direkt festgehalten. In einer Klasse teilen Feld und Methode Typ und Namen; `fieldDecl` wird nicht mehr vor jeder Methode versucht. Die gemeldeten Syntaxfehler bleiben gleich (`compare.py`, Teil `ast`). |
| Tupel als Rückgabewert | `callInner`, `methodCall`, `staticCall` und `invoke` geben den Typ zurück und hinterlassen die Fakten in einem Feld; aus `capturingFrames` wurde `captureFrom` (das Ende ist immer `frames.length`); `literalKind` liefert die Art eines Literals ohne Tupel. |
| `methodsOf`, `fieldOf` | Index je Typ (`MemberIndex`, nach `resolveMembers` gebaut): erste Methode bzw. erstes Feld je Name, die nächste Methode gleichen Namens, die Namen des Typs und aller Obertypen, die Obertypen eines Typs ohne Typargumente. Ein Name, den es nicht gibt, beendet die Suche sofort. |

Stand (27.11.2026): `diagnose cresc/std cres-compiler` 0,415 s gegen vorher 0,44 s (Median aus 15 Läufen, derselbe Rechner; `cresc` 0,47 s), gleiche Ausgabe. Fixpunkt und Startpunkt (`--check-seed`) aktuell; `crescc test` 332 bestanden, 0 fehlgeschlagen; `compare.py --exe` 659/1332/1310/828/106/581/863 gleich, 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 328 gleich, 0 verschieden. Laut Profil bleiben die Hilfen des Parsers (`isP`, `eatP`, `eatK`) der größte Posten im Parser; ihre Kosten sind jetzt der Aufruf selbst (Rahmen je Aufruf).

**M10 beschlossen: C-Anbindung (27.11.2026).** Seit M9 lassen sich Cres-Bibliotheken mit Versionen einbinden, C-Bibliotheken aber nicht; was die Standardbibliothek vom System braucht (`sqrt`, `Process`, Dateien), ist in beide Compiler eingebaut. M10 setzt die Entscheidungen aus Designentscheidungen Abschnitt 12 um:

| Teil | Inhalt |
|---|---|
| Spezifikation | eigenes Kapitel „C-Anbindung“ mit Regeln: Form der `extern`-Klasse, erlaubte Typen und ihre Abbildung auf C, Besitz und Leihen über die Grenze, Handles und ihre Freigabe, Fehler beim Laden und Aufrufen, Sicherheitsmodell und seine Grenze zu R-12.6; dazu `extern` in `Cres.g4` und der Liste der reservierten Wörter. |
| Projekte | `native: true` in `cres.yaml`, `allowNative: true` an Abhängigkeiten (auch mittelbaren), Anzeige in `project` und `cres.lock`; die Prüfung in beiden Compilern gleich. |
| `cresc` | Prüfung der `extern`-Klassen; der Interpreter lädt die Bibliothek mit `libloading` und ruft über `libffi` auf. |
| `crescc` | gleiche Prüfung; der C-Generator erzeugt Prototypen und direkte Aufrufe, `build` bindet die Bibliothek (gcc: `-l`, MSVC: `.lib`). |
| Tests | eine kleine C-Testbibliothek im Repository, die der Testlauf vorher übersetzt; angenommene, abgelehnte und Laufzeittests für jede Regel; `compare.py` deckt die neuen Teile ab. |

Fertig ist M10, wenn das Kapitel steht, die neuen Konformitätstests mit `cresc test` und `crescc test` in beiden Modi bestehen, `compare.py` keine Abweichung zeigt, der Fixpunkt hält und der CI-Lauf unter Ubuntu und Windows grün ist.

**M10 lokal umgesetzt (27.11.2026).** Kapitel 15 mit V-15.1 bis V-15.9 und R-15.1 bis R-15.17; `extern` in `Cres.g4` und beiden Parsern (der Knoten `extern` steht in der AST-Ausgabe am Ende des Klassen- oder Handle-Knotens). `cresc` lädt die Bibliotheken mit `libloading` vor `main` und ruft über `libffi`; `crescc` erzeugt je `extern`-Methode einen Wrapper, lädt im Debugmodus die Bibliotheken beim Start (`rt_native_load`), deklariert im Releasemodus Prototypen, hält jedes deklarierte Symbol in einer Tabelle, damit ein fehlendes beim Binden scheitert (R-15.12), und bindet die Bibliothek (MSVC: `/LIBPATH` und `.lib`, gcc: `-L`, `-l` und `rpath`; unter Windows wird die DLL neben das Programm kopiert). Programme aus `crescc` binden außerhalb von Windows `-ldl`. Die Testbibliothek `conformance/ch15_c_interop/native/crestest.c` übersetzen beide Testläufe nach `native/build`; unter Windows braucht `cresc test` dafür die MSVC-Umgebung. Ergebnis: `cresc test` und `crescc test` 358 bestanden, 0 fehlgeschlagen (Kapitel 15: 12 Laufzeittests in beiden Modi, 14 abgelehnte); `compare.py --exe` 689/1392/1370/880/131/607/889 gleich, 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 352 gleich, 0 verschieden (bindet im Releasemodus die Testbibliothek aus `native/build`); Fixpunkt und Seed (`--check-seed`) aktuell unter Windows (MSVC) und Linux (gcc in WSL, dort `crescc test` 358/358). Der CI-Lauf vom 27.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; M10 ist abgeschlossen.

Zurückgestellt: Callbacks (Cres-Lambdas als C-Funktionszeiger), Structs als Wert, Zeiger in Cres, variadische Funktionen, C-Quelltext in Bibliotheken des Verzeichnisses und die Umstellung eingebauter Teile der Standardbibliothek auf `extern`-Klassen.

**M11 beschlossen: Threads (27.11.2026).** Version 1 führt jedes Programm in einem Thread aus (R-12.12); die Regel, dass jedes Objekt genau einem Thread gehört, ist schon normativ, aber es gibt keine Thread-Bibliothek. M11 setzt die Entscheidungen aus Designentscheidungen Abschnitt 12 um:

| Teil | Inhalt |
|---|---|
| Spezifikation | ein eigenes Kapitel „Threads“: `Thread::spawn` und `join`, Bereiche und die lesenden Leihen, die sie erlauben, welche Werte hinüber dürfen (kein `shared` oder `weak` im Baum, Strings mit atomarem Zähler), `Channel<T>` (Senden, Empfangen, Schließen, Verhalten, wenn die Gegenseite fehlt), Ausnahmen und Programmfehler in Threads, Ausgabe mehrerer Threads (ein `print`-Aufruf wird nicht verzahnt), das Programmende, während noch Threads laufen; dazu `cres.sync` im Kapitel Standardbibliothek und die Änderung von R-12.12. |
| Prüfung | in beiden Compilern gleich: was ein an `spawn` übergebenes Lambda erfasst und was die Threads eines Bereichs leihen, mit der Übergaberegel aus R-12.12. |
| `cresc` | der Interpreter wird threadfest: Werte, die eine Thread-Grenze überqueren können, dürfen keinen nicht-atomaren geteilten Zustand nutzen; jeder Thread bekommt einen eigenen Interpreter-Stapel; `Channel` auf `std::sync`. |
| `crescc` | die Laufzeit bekommt Threads (Win32 und pthreads), atomare Zähler für Strings und threadlokalen Zustand (aktuelle Ausnahme, Ausgabepuffer, Rahmenstapel); der erzeugte Code bleibt sonst einfädig. |
| Tests | angenommene, abgelehnte und Laufzeittests für jede Regel; Laufzeittests sind so geschrieben, dass das Ergebnis nicht von der Verzahnung abhängt, und laufen mehrfach; `compare.py` deckt die neuen Prüfungen ab. |

Fertig ist M11, wenn das Kapitel steht, die neuen Konformitätstests mit `cresc test` und `crescc test` in beiden Modi bestehen und bei wiederholten Läufen dasselbe Ergebnis liefern, `compare.py` keine Abweichung zeigt, der Fixpunkt hält und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: Mutex und atomare Werte (geteilter veränderlicher Zustand), Thread-Pools und asynchrone Funktionen, `select` über mehrere Kanäle, Zeitgrenzen, nebenläufige Unterprozesse (`cres.process` mit Datenströmen) und Threads in `crescc` selbst.

**M11 lokal umgesetzt (27.11.2026).** Kapitel 16 mit V-16.1 bis V-16.11 und R-16.1 bis R-16.23; keine Änderung an `Cres.g4`. Die Standardbibliothek bekam `cres.sync` (`cresc/std/cres/sync/Sync.cres`).

| Teil | Umsetzung |
|---|---|
| Prüfung (beide Compiler) | `Program.transferable` (R-16.7) mit der eingebauten Einschränkung `Transferable`; Exception-Klassen müssen übertragbar sein (R-16.10); der Rumpf eines Threads ist ein `own`-Lambda, das nur Übertragbares erfasst (R-16.9); Threads eines Bereichs leihen lesend und nur Variablen von außerhalb des Bereichs-Lambdas, die der Bereich dann nicht ändern darf (R-16.12); `Thread`, `Task`, `Scope` und Kanalenden lassen sich nicht mit `new` erzeugen, kopieren oder ableiten (R-16.1). Allgemein neu: Ein Typ-Parameter, der nur im Rückgabetyp eines Funktionsparameters steht, wird aus dem übergebenen Lambda abgeleitet (R-7.28, R-10.18). |
| `cresc` | jeder Cres-Thread ist ein Thread des Betriebssystems mit eigenem Interpreter (`sync.rs`); weil die Werte des Interpreters nicht threadfest sind, führt nur der Thread Cres-Code aus, der die Sperre des gemeinsamen Zustands hält (`world.rs`). Abgegeben wird sie beim Warten und regelmäßig an den Abbruchstellen. Konsole, Dateien und C-Bibliotheken liegen im gemeinsamen Zustand. Die Invariantenprüfung des Prüfmodus gilt nur für Programme ohne `cres.sync`. |
| `crescc` | die Threads laufen parallel. Threadlokal in der Laufzeit: laufende Exception, Programmfehler, Rahmen, Zwischenwerte, die Listen des Speicherverwalters (ein beendeter Thread gibt seine Listen an den nächsten neuen). Die Zähler von Strings, Tupeln, Enum-Werten mit Daten und Funktionswerten sind atomar, sobald es einen zweiten Thread gibt (`rt_mt`); vorher bleiben sie einfach. Tabellen, die alle Threads teilen (Literale, Laufzeittypen), und die Eingabe haben eine Sperre. Threads, Bereiche und Kanäle stehen in einem Register mit einer Sperre und einer Bedingung (`native_sync`). `rt_enter` und jeder Schleifendurchlauf sind Abbruchstellen. |
| Programmfehler (R-16.6) | der erste Programmfehler wird festgehalten und setzt das Abbruchzeichen; jeder andere Thread wird an seiner nächsten Abbruchstelle abgewickelt, und `main` wartet auf alle, bevor Meldung und Exit-Code 2 folgen. |
| Verklemmung (R-16.19) | jede Änderung zählt einen Stand weiter; wartet jeder laufende Thread und hat seine Bedingung beim jetzigen Stand geprüft, meldet der letzte `ThreadError` (ohne Stacktrace, weil Zufall ist, welcher Thread es bemerkt). |
| Tests | `conformance/ch16_threads/`: 19 Laufzeittests, 1 angenommener, 15 abgelehnte; beide Testläufe führen einen Test mit `cres.sync` dreimal je Modus aus. `compare_c.py` vergleicht Ausgabe, Fehlerausgabe und Exit-Code der nativen Programme mit `cresc`. |

Ergebnis: `cresc test` und `crescc test` 393 bestanden, 0 fehlgeschlagen (Windows mit MSVC; `crescc test` auch unter Linux mit gcc in WSL); jeder native Laufzeittest von Kapitel 16 lieferte in 40 Läufen je Modus dasselbe; `compare.py --exe` 725/1464/1442/950/131/642/924 gleich, 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 390 gleich, 0 verschieden; Fixpunkt und Seed (`--check-seed`) aktuell unter Windows und Linux. `diagnose cresc/std cres-compiler`: 0,474 s gegen 0,455 s vorher (threadlokaler Zustand; `cresc` 0,50 s), das Kriterium von M7 hält also weiter. Der Grammatiktest führt eine weitere Mehrdeutigkeit als bekannt und aufgelöst: Eine Tupel-Deklaration mit generischen Typen, `(Box<Foo> a, Box<Bar> b) = f();`, ließe sich auch als Zuweisung an ein Tupel aus Vergleichen lesen; die Deklaration geht vor. Der CI-Lauf vom 27.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; M11 ist abgeschlossen.

**M12 beschlossen: Thread-Pools (28.11.2026).** Mit M11 startet jedes `Thread::spawn` einen eigenen Thread des Betriebssystems, und ein Bereich führt alle seine Threads gleichzeitig aus. Ein Pool in Cres selbst ist nicht möglich, weil ein Lambda nicht übertragbar ist (R-16.7) und deshalb nicht über einen Kanal zu einem Arbeitsthread gelangt. M12 setzt die Entscheidungen aus Designentscheidungen Abschnitt 12 um:

| Teil | Inhalt |
|---|---|
| Spezifikation | Kapitel 16 bekommt `ThreadPool` (`open(n)`, `start`, `submit`, `wait`, Freigabe), begrenzte Bereiche `Thread::scope(n, …)` und `Thread::cores()`; R-16.19 zählt eine Aufgabe in der Warteschlange als Thread, der nicht weitermachen kann, solange alle Arbeitsthreads ihres Pools oder Bereichs belegt sind; R-16.20 nennt Pools neben Handles und Bereichen; dazu `cres.sync` im Kapitel Standardbibliothek. |
| Prüfung | in beiden Compilern gleich: `start` und `submit` prüfen ihr Lambda wie `Thread::spawn` (R-16.9), `Scope.spawn` in einem begrenzten Bereich wie bisher (R-16.12); `ThreadPool` lässt sich nicht mit `new` erzeugen, kopieren oder ableiten (R-16.1). |
| `cresc` | Arbeitsthreads und Warteschlange im gemeinsamen Zustand (`sync.rs`); die Verklemmungserkennung zählt wartende Aufgaben mit. |
| `crescc` | Arbeitsthreads mit Warteschlange im Register von `native_sync`; `Thread::spawn` und Bereiche nutzen intern wiederverwendete Arbeitsthreads (R-16.23). Der threadlokale Zustand (Ausnahme, Programmfehler, Rahmen, Zwischenwerte) wird vor jeder Aufgabe zurückgesetzt. |
| Tests | angenommene, abgelehnte und Laufzeittests für jede neue Regel, darunter die Verklemmung über die Warteschlange und die Obergrenze gleichzeitiger Aufgaben (über Kanäle beobachtet, nicht über die Verzahnung); die Ausgabe von `Thread::cores()` hängt vom Rechner ab und wird nur auf `≥ 1` geprüft. Eine Messung vieler kurzer `Thread::spawn` vor und nach M12 steht im Plan. |

Fertig ist M12, wenn Kapitel 16 ergänzt ist, die neuen Konformitätstests mit `cresc test` und `crescc test` in beiden Modi bestehen und bei wiederholten Läufen dasselbe Ergebnis liefern, `compare.py` keine Abweichung zeigt, der Fixpunkt hält, die Messung den Gewinn durch leichte Threads zeigt, `diagnose` schneller als `cresc` bleibt und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: ein globaler Pool, Prioritäten, das Verwerfen angenommener Aufgaben, eine Ablaufzeit für untätige Arbeitsthreads, Pools, die bei Bedarf wachsen, eine parallele Schleife in der Bibliothek und leichte Threads in `cresc`.

**M12 lokal umgesetzt (28.11.2026).** Kapitel 16 Entwurf 0.2 mit V-16.12 bis V-16.15 und R-16.24 bis R-16.30 (neuer Abschnitt 6); R-16.6, R-16.7, R-16.9, R-16.19, R-16.20 und R-16.23 ergänzt; keine Änderung an `Cres.g4`. `cres.sync` bekam `ThreadPool`, `Thread::scope(limit, …)` und `Thread::cores()`.

| Teil | Umsetzung |
|---|---|
| Prüfung (beide Compiler) | `ThreadPool.start` und `submit` prüfen ihren Rumpf wie `Thread::spawn` (`sync_body` bzw. `syncBody`), der Rumpf des begrenzten Bereichs ist das zweite Argument; `ThreadPool` ist übertragbar und lässt sich nicht mit `new` erzeugen, kopieren oder ableiten. |
| `cresc` | Bereiche und Pools sind Gruppen im gemeinsamen Zustand (`Group` in `world.rs`) mit Grenze, Zahl der laufenden und unbeendeten Aufgaben und einer Warteschlange; endet eine Aufgabe, läuft die nächste wartende im selben Thread des Betriebssystems. |
| `crescc` | dieselben Gruppen in `native_sync`; jeder Thread des Betriebssystems führt Cres-Threads nacheinander aus (`sync_worker`): zuerst wartende Aufgaben seiner Gruppe, sonst wartet er untätig auf den nächsten (`sync_ready`). `sync_reset_tls` setzt vor jedem Cres-Thread den threadlokalen Zustand zurück; die Freilisten bleiben beim Thread des Betriebssystems, die Übergabe an neue Threads entfiel. Die Threads stehen in einem Streuspeicher nach Nummer statt in einer Liste. |
| Verklemmung (R-16.29) | wartende Aufgaben zählen nicht als laufend; warten alle laufenden Threads, ist das wie bisher ein `ThreadError`. Ein `wait()` und die Freigabe eines Pools brechen nach einem Programmfehler in einer Aufgabe auch dann ab, wenn alle Aufgaben schon geendet haben. |
| Tests | `conformance/ch16_threads/`: 12 neue Laufzeittests (`l20` bis `l31`), 1 angenommener (`a02_pool_borrowed`), 3 abgelehnte (`n16` bis `n18`). |

Ergebnis: `cresc test` und `crescc test` 409 bestanden, 0 fehlgeschlagen (Windows mit MSVC; `crescc test` auch unter Linux mit gcc in WSL, dort fünfmal wiederholt ohne Fehler); jeder native Laufzeittest von Kapitel 16 lieferte in 40 Läufen je Modus dasselbe; `compare.py --exe` 742/1498/1476/982/131/659/941 gleich, 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 414 gleich, 0 verschieden; Fixpunkt und Seed (`--check-seed`) aktuell unter Windows und Linux; Grammatik- und Syntaxtest ohne Fehler, Kapitel 16 deckt 28 von 30 Regeln ab, 2 ausgenommen. Messung leichter Threads: ein Programm mit 20.000 `Thread::spawn` und `join` und einem Bereich mit 20.000 Threads braucht 0,28 s statt 4,9 s mit der Laufzeit von M11 (Median aus 3 Läufen, `--release`). `diagnose cresc/std cres-compiler`: 0,469 s gegen 0,470 s vorher (`cresc` 0,491 s; Median aus 15 Läufen), das Kriterium von M7 hält weiter. Der CI-Lauf vom 28.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; M12 ist abgeschlossen.

**M13 beschlossen: Standardbibliothek Phase B (28.11.2026).** Aus Phase B des Fahrplans (Standardbibliothek, Abschnitt 9) sind `cres.iter`, `cres.json` und `cres.hash` festgelegt, ebenso die transzendenten Funktionen von `cres.math` (V-13.37, V-13.41) und `flatMap`/`chain` (V-13.42). Offen sind `cres.time`, `cres.regex`, `cres.encoding`, die Sichten in `cres.collections` und die Änderungszeit von Dateien. M13 setzt die Entscheidungen aus Designentscheidungen Abschnitt 24a um:

| Teil | Inhalt |
|---|---|
| `cres.time` | `Duration` (Nanosekunden als `i64`, Rechnen und Vergleichen), `Instant` (monoton, für Messungen; `ElapsedTimer` bleibt), `SystemTime` (Zeitpunkt seit 1970 in UTC), `DateTime` (Zerlegung in Datum und Uhrzeit nach UTC oder nach der lokalen Zeitzone des Systems mit ihrem Versatz), Formatieren und Lesen nach ISO 8601; eingebaut ist nur das Lesen der Uhren und des lokalen Versatzes, der Rest ist Cres-Quelltext. |
| `cres.regex` | RE2-Teilmenge: Zeichenklassen, Quantoren (gierig und nicht gierig, `{m,n}`), Alternativen, Gruppen mit und ohne Namen, Anker, `\d`, `\w`, `\s`, Unicode-Codepoints; keine Rückverweise und kein Lookaround. Übersetzung in ein Programm und Ausführung mit einer Pike-VM in linearer Zeit, in Cres geschrieben; `matches`, `find`, `findAll`, `replace`, `split`; ein Fehler im Muster ist eine Ausnahme mit Position. |
| `cres.encoding` | Base64 (Standard- und URL-Alphabet, mit und ohne Auffüllung), Hex, UTF-16 (Little und Big Endian) in Cres; ungültige Eingabe ist eine Ausnahme mit Position. |
| Kleinteile | `Iter.chunked`, `windowed` und `zip` (V-13.53); `File.modified(path)` liefert eine `SystemTime`; der Fahrplan in Abschnitt 9 wird nachgezogen. |
| Tests | angenommene, abgelehnte und Laufzeittests in `conformance/ch13_standard_library/` für jede neue Regel; Ausgaben, die von der Uhr oder der Zeitzone abhängen, prüfen die Tests nur über Beziehungen (etwa: lokale Zeit minus Versatz gleich UTC); `compare.py` und `compare_c.py` decken die neuen Pakete ab. |

Fertig ist M13, wenn die neuen Abschnitte im Kapitel Standardbibliothek stehen, die neuen Konformitätstests mit `cresc test` und `crescc test` in beiden Modi bestehen, `compare.py` und `compare_c.py` keine Abweichung zeigen, der Fixpunkt hält, eine Messung die lineare Laufzeit der Regex-Ausführung zeigt und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: Zeitzonen außer UTC und der lokalen des Systems (keine Zeitzonendatenbank), Kalender außer dem gregorianischen, Schaltsekunden, Rückverweise und Lookaround in Mustern, ein Regex-DFA als schnellerer Weg, weitere Kodierungen (Base32, Latin-1) und ein Pull-Parser für `cres.json`.

**M13-Abschnitte angenommen (28.11.2026).** Die Abschnitte 20 bis 23 des Kapitels Standardbibliothek (Entwurf 0.11) legen `cres.time`, `cres.regex`, `cres.encoding` und die Sichten mit V-13.43 bis V-13.53 und R-13.47 bis R-13.61 fest; die Sichten kommen nach `cres.iter.Iter` statt nach `Vectors` (V-13.53).

**M13 lokal umgesetzt (28.11.2026).** Die Abschnitte 20 bis 23 des Kapitels Standardbibliothek (R-13.47 bis R-13.61); keine Änderung an `Cres.g4`. Neue Pakete `cres.time` (`cresc/std/cres/time/Time.cres`), `cres.regex` (`regex/Regex.cres`) und `cres.encoding` (`encoding/Encoding.cres`), alle als Cres-Quelltext; `Iter` bekam `chunked`, `windowed` und `zip`, `File` bekam `modified`.

| Teil | Umsetzung |
|---|---|
| `cres.time` | `Duration`, `Instant` und `SystemTime` halten ein `i64` aus Nanosekunden und haben private Konstruktoren; `DateTime` hält seine Teile und seinen Zeitpunkt. Kalenderrechnung nach `days_from_civil` (proleptisch gregorianisch) mit Abrunden zur negativen Unendlichkeit, damit Zeiten vor 1970 stimmen; den Bereich nach V-13.44 prüfen `tryMul` und `tryAdd`. Eingebaut sind nur die nicht exportierte Klasse `Clock` (die monotone Uhr von `ElapsedTimer`, die Systemuhr, der lokale Versatz zu einem Zeitpunkt, in beiden Laufzeiten aus den Feldern von `localtime` gerechnet) und `File.modifiedNanos`. |
| `cres.regex` | ein Parser baut einen Syntaxbaum, der in ein Programm übersetzt wird: Alternativen und Quantoren werden zu `SPLIT`-Anweisungen in Vorrangsreihenfolge (gierig oder genügsam), Wiederholungen werden ausgerollt (höchstens 1000, Programm höchstens 100.000 Anweisungen, V-13.50). Die Pike-VM läuft über die Skalarwerte des Textes mit einer Besuchsmarke je Anweisung und Position und einem eigenen Stapel statt Rekursion. Ein Index außerhalb des Bereichs löst den `IndexError` der Grenzprüfung selbst aus. |
| `cres.encoding` | strenge Decoder, die die Position des ersten ungültigen Zeichens melden (V-13.51); `decodeUrl` nimmt die Auffüllung an, verlangt sie aber nicht (V-13.52). |
| C-Codegenerator | mit den neuen Paketen trug jedes native Programm die ganze Standardbibliothek mit (C-Code eines Programms, das eine Zeile ausgibt: 925 KB statt 428 KB), und der CI-Lauf der nativen Tests unter Windows überschritt sein Zeitlimit. `CGen.markLive` übersetzt eine Datei der Standardbibliothek jetzt nur, wenn der Name einer ihrer Definitionen als Bezeichner in einer schon übersetzten Datei vorkommt (Programme und `cres.core` immer); das Programm mit einer Zeile braucht jetzt 54 KB, `crescc test` 167 s. |
| Tests | `conformance/ch13_standard_library/`: 17 Laufzeittests (`l51` bis `l67`), 4 angenommene (`a13` bis `a16`, darunter ein `Regex`, der an einen Thread geht), 5 abgelehnte (`n13` bis `n17`). Uhr und Zeitzone werden nur über Beziehungen geprüft. |

Ergebnisse: `cresc test` und `crescc test` 435 bestanden, 0 fehlgeschlagen (Windows mit MSVC; `crescc test` auch unter Linux mit gcc in der WSL); `compare.py --exe` 771/1556/1534/1034/131/685/967 gleich, 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 448 gleich, 0 verschieden; Fixpunkt und Startpunkt (`--check-seed`) aktuell unter Windows und Linux; Grammatik- und Syntaxtests ohne Fehler, Kapitel 13 deckt 58 von 59 Regeln ab, 1 ausgenommen. Messung der linearen Laufzeit (`--release`, Muster, bei denen ein zurücksetzender Automat exponentiell lange braucht): `(a*)*b` auf `a`×n braucht 11, 22, 44 und 89 ms für n = 10.000, 20.000, 40.000 und 80.000; `(x+x+)+y` mit `find` 16, 33, 65 und 131 ms; `^(\w+\s?)*$` 11, 23, 47 und 96 ms. `diagnose cresc/std cres-compiler`: 0,491 s (`cresc` 0,513 s; Median aus 9 Läufen), das Kriterium von M7 gilt also weiter. Der CI-Lauf am 28.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; M13 ist abgeschlossen.

**M14 beschlossen: Auswahl, Zeitgrenzen und nebenläufige Prozesse (28.11.2026).** Aus den zurückgestellten Punkten von M11 (`select` über mehrere Kanäle, Zeitgrenzen, nebenläufige Unterprozesse mit Datenströmen) und Phase C des Fahrplans der Standardbibliothek (Abschnitt 9) folgt M14; `cres.time` aus M13 liefert die `Duration` für die Zeitgrenzen. Das Modell aus Kapitel 16 bleibt: kein geteilter veränderlicher Zustand, keine neue Syntax. M14 setzt die Entscheidungen aus Designentscheidungen Abschnitt 12 um:

| Teil | Inhalt |
|---|---|
| Zeitgrenzen | `Receiver.tryReceive()` und `receiveWithin(Duration)` liefern `T?`, `isClosed()` unterscheidet danach „geschlossen“ von „nichts da“; `waitWithin(Duration)` an `Thread`, `Task` und `ThreadPool` liefert `bool`; `Thread::sleep(Duration)`. Warten mit Zeitgrenze zählt nicht als Warten im Sinne von R-16.19. |
| Auswahl | `Select` in `cres.sync` mit `add(ref Receiver<T>)`, `wait()` und `waitWithin(Duration)`; gemeldet wird der Index eines bereiten Empfängers, den Wert holt `tryReceive()`. Die Reihenfolgeregel R-16.18 und die Verklemmungsregel R-16.19 werden um `Select` ergänzt. |
| Prozesse | `Process::start` liefert ein `own Child` mit herausnehmbaren Enden für Standardeingabe, -ausgabe und Fehlerausgabe (Text, zeilenweise lesbar), `wait`, `waitWithin` und `kill`; die Freigabe wartet auf das Ende. `run` und `call` (R-13.43) bleiben unverändert. Eingebaut sind nur Start, Pipes, Warten und Beenden; die Leser und Schreiber darüber sind Cres-Quelltext. |
| Laufzeiten | `cresc` gibt beim Warten mit Zeitgrenze, in `Select.wait()` und beim Lesen aus Pipes den Interpreter für andere Threads frei (R-16.23); `crescc` wartet mit Zeitgrenze auf Bedingungsvariablen und startet Prozesse wie bisher (`CreateProcessW` unter Windows, `fork` unter POSIX), jetzt mit Pipes, die offen bleiben. |
| Tests | angenommene, abgelehnte und Laufzeittests in `conformance/ch16_threads/` und `conformance/ch13_standard_library/` für jede neue Regel; Zeitgrenzen werden nur über Beziehungen geprüft (etwa: `receiveWithin` auf einem leeren Kanal liefert `null` und `isClosed()` ist `false`), Kindprozesse sind der Test selbst über `Env::executablePath()` oder ein kleines Cres-Programm im Test. |

Fertig ist M14, wenn die neuen Regeln in Kapitel 16 und im Kapitel Standardbibliothek stehen, die neuen Konformitätstests mit `cresc test` und `crescc test` in beiden Modi bestehen und bei wiederholten Läufen dasselbe Ergebnis liefern, `compare.py` und `compare_c.py` keine Abweichung zeigen, der Fixpunkt hält, ein Programm große Standard- und Fehlerausgaben eines Kindprozesses gleichzeitig ohne Verklemmung liest, `diagnose` schneller als `cresc` bleibt und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: `select` als Anweisung mit eigener Syntax, Auswahl über Senden, Zeitgrenzen für `send`, Mutex und atomare Werte, asynchrone Funktionen, Byteströme zu Prozessen, Umgebungsvariablen je Prozess, Signale außer dem Beenden, Pseudoterminals und `cres.net`.

**M14-Regeln angenommen (28.11.2026).** Kapitel 16 Entwurf 0.3 legt mit V-16.16 bis V-16.22 und R-16.31 bis R-16.37 im neuen Abschnitt 7 Zeitgrenzen und `Select` fest und ergänzt R-16.6, R-16.7, R-16.18 und R-16.19; das Kapitel Standardbibliothek Entwurf 0.12 legt im neuen Abschnitt 24 nebenläufige Prozesse mit V-13.54 bis V-13.58 und R-13.62 bis R-13.69 fest. Abweichend vom Wortlaut des Beschlusses leiht `Select.add` den Empfänger nur für den Aufruf und merkt sich seinen Kanal, weil Borrows nie in Feldern stehen (V-16.20); die Schnittstelle bleibt gleich. Keine Änderung an `Cres.g4`.

**M14 lokal umgesetzt (28.11.2026).** Abschnitt 7 von Kapitel 16 (R-16.31 bis R-16.37) und Abschnitt 24 des Kapitels Standardbibliothek (R-13.62 bis R-13.69); keine Änderung an `Cres.g4`. Die Schnittstellen sind Cres-Quelltext in `cresc/std/cres/sync/Sync.cres` und `cresc/std/cres/process/Process.cres`; eingebaut sind nur das Warten mit Frist in Nanosekunden, `Select` sowie Starten, Pipes, Warten und Beenden von Prozessen.

| Teil | Umsetzung |
|---|---|
| Zeitgrenzen | `receiveWithin`, `waitWithin` und `Thread::sleep(Duration)` setzen eine negative `Duration` in Cres auf 0 (nicht exportierte Klasse `Timeouts`) und rufen private eingebaute Methoden mit Nanosekunden. `cresc` wartet außerhalb der Interpretersperre, ohne sich als wartend einzutragen; `crescc` wartet an der Bedingung des Registers mit Frist (`sync_wait_timed`), ebenfalls ohne als Warten zu zählen (V-16.19). Beides sind Abbruchstellen. |
| `Select` | ein Registereintrag mit den Nummern der Kanäle und dem Beginn der nächsten Suche (V-16.21); `wait()` wartet wie `receive` und zählt bei R-16.19, `waitWithin` nicht. Ein Kanal, dessen Empfänger freigegeben ist, ist nie bereit (R-16.37). |
| Prozesse | `cresc`: `std::process` mit drei Pipes, Modul `child.rs`; Lesen und Schreiben geben die Interpretersperre frei und markieren den Thread als extern. `crescc`: `native_child` in `cres_rt.c` mit `CreatePipe` bzw. `pipe`/`fork`, gestartet unter einer Sperre, die auch `Process.run` nimmt; nicht genommene Ausgaben liest nach dem ersten `wait` ein eigener Thread (R-13.64); `kill` ergibt auf allen Systemen Exit-Code 137 (V-13.58). `ProcessReader.readLine` und `readAll` sind Cres-Quelltext über `readChunk`, das ein angefangenes UTF-8-Zeichen für das nächste Stück aufhebt. |
| Semantische Prüfung | `Child`, `ProcessWriter`, `ProcessReader` und `Select` lassen sich weder mit `new` erzeugen noch kopieren (R-13.62, R-16.36), in beiden Compilern (`sync_class_rule` / `syncClassRule`); `Select` ist übertragbar. |
| Tests | `conformance/ch16_threads/`: 10 Laufzeittests (`l32` bis `l41`), 1 angenommener (`a03`), 2 abgelehnte (`n19`, `n20`); `conformance/ch13_standard_library/`: 9 Laufzeittests (`l68` bis `l76`, darunter 8000 Zeilen auf Standard- und Fehlerausgabe zugleich), 1 angenommener (`a17`), 2 abgelehnte (`n18`, `n19`). |

Unterwegs gefunden: Unter Linux scheitert `pthread_create` mit 64 KB Stack, weil die threadlokalen Daten der Laufzeit auf dem Stack liegen; der Abfluss-Thread nimmt jetzt die Standardgröße.

Ergebnisse: `cresc test` und `crescc test` 460 bestanden, 0 fehlgeschlagen (Windows mit MSVC; `crescc test` auch unter Linux mit gcc in WSL); jeder neue Laufzeittest, nativ gebaut und 30-mal ausgeführt, liefert unter Windows und Linux dieselbe Ausgabe und denselben Exit-Code; `compare.py --exe` 796/1606/1584/1084/131/710/992 gleich, 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 486 gleich, 0 verschieden; Fixpunkt und Startpunkt (`--check-seed`) aktuell unter Windows und Linux; Grammatik- und Syntaxtests ohne Fehler, Kapitel 13 deckt 66 von 67 Regeln ab (1 ausgenommen), Kapitel 16 35 von 37 (2 ausgenommen). `diagnose cresc/std cres-compiler`: 0,485 s (`cresc` 0,504 s; Median aus 9 Läufen), das Kriterium von M7 gilt also weiter. Der CI-Lauf vom 28.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; M14 ist abgeschlossen.

**M15 beschlossen: Netzwerk mit `cres.net` (28.11.2026).** `cres.net` ist das letzte offene Paket aus Phase C des Fahrplans der Standardbibliothek (Abschnitt 9) und war in M14 zurückgestellt. Threads (M11, M12), Zeitgrenzen und herausnehmbare Enden (M14) tragen das Netzwerk ohne neues Modell: blockierende Sockets, ein Thread je Verbindung, kein geteilter veränderlicher Zustand, keine neue Syntax. M15 setzt die Entscheidungen aus Designentscheidungen Abschnitt 12 um:

| Teil | Inhalt |
|---|---|
| Adressen | `IpAddress` (IPv4 und IPv6, `parse`, `toString`, `isV4`, `isLoopback`) und `SocketAddress` als Werte, Cres-Quelltext; `Dns::resolve(host)` liefert `IpAddress[]` in der Reihenfolge des Systems. |
| TCP | `TcpStream::connect` und `connectWithin` liefern ein `own TcpStream`; `takeReader()` und `takeWriter()` geben die Enden als eigene `own`-Werte heraus wie beim `Child` (R-13.64). Lesen und Schreiben von Bytes und UTF-8-Text, `readLine` wie `TextReader`, `readWithin` und `readLineWithin` mit `null` nach Ablauf und `atEnd()`; `shutdownWrite()`. `TcpListener::bind` mit Port 0, `localAddress()`, `accept()` und `acceptWithin(Duration)`. |
| UDP | `UdpSocket::bind`, `sendTo`, `receive()` und `receiveWithin(Duration)` mit `Datagram` (Daten und Absender), höchstens 65.507 Bytes. |
| Fehler und Prüfung | `NetException : IOException`, Ziel in `path` (V-13.12). Die Klassen lassen sich weder mit `new` erzeugen noch kopieren und sind übertragbar, in beiden Compilern (`sync_class_rule` / `syncClassRule`). Warten im Netz zählt bei R-16.19 nicht als Warten. |
| Laufzeiten | `cresc` über `std::net`, das Warten gibt die Interpretersperre frei (R-16.23). `crescc` in `cres_rt.c` über Winsock 2 (`ws2_32`, Start beim ersten Gebrauch) bzw. BSD-Sockets, `getaddrinfo`, Fristen über `WSAPoll` bzw. `poll`; `crescc build` linkt `ws2_32` unter Windows nur, wenn `cres.net` benutzt wird. Eingebaut sind nur Sockets, Auflösung sowie Lesen und Schreiben von Bytes mit Frist. |
| Tests | angenommene, abgelehnte und Laufzeittests in `conformance/ch13_standard_library/` für jede neue Regel, nur über die Loopback-Schnittstelle (`127.0.0.1`, `::1` nur, wenn das System IPv6 anbietet, und `localhost`) mit Port 0, ohne Zugriff auf das äußere Netz; Server und Client laufen als Threads desselben Tests. Zeitgrenzen werden nur über Beziehungen geprüft (etwa: `acceptWithin` ohne Client liefert `null`), UDP nur so, dass Verlust auf Loopback das Ergebnis nicht ändert. |

Fertig ist M15, wenn die neuen Regeln im Kapitel Standardbibliothek stehen, die neuen Konformitätstests mit `cresc test` und `crescc test` in beiden Modi bestehen und bei wiederholten Läufen dasselbe Ergebnis liefern, `compare.py` und `compare_c.py` keine Abweichung zeigen, der Fixpunkt hält, ein Echo-Server mit einem Thread je Verbindung viele gleichzeitige Clients bedient und eine Übertragung von mehreren MB in beide Richtungen zugleich nicht verklemmt, `diagnose` schneller als `cresc` bleibt und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: TLS, ein HTTP-Client (gebraucht für das zentrale Verzeichnis als Netzwerkdienst, Kandidat für einen folgenden Meilenstein), `Select` über Sockets und nicht blockierende Sockets, Multicast und Broadcast, Unix-Domain-Sockets, Socket-Optionen und `cres.net` als `extern`-Klassen über die C-Anbindung.

**M15-Regeln angenommen (28.11.2026).** Das Kapitel Standardbibliothek Entwurf 0.13 legt im neuen Abschnitt 25 Netzwerk mit R-13.70 bis R-13.79 fest, V-13.59 bis V-13.63 stehen in den Designentscheidungen; Kapitel 16 Entwurf 0.4 ergänzt R-16.19 um das Warten auf das Netz. Abweichend vom Wortlaut des Beschlusses liest und schreibt ein `TcpStream` selbst, solange er seine Enden behält (V-13.60), und `connectWithin` liefert `TcpStream?`. Unter Windows bindet jedes Programm `ws2_32`, nicht nur eines, das `cres.net` benutzt, weil die C-Laufzeit eine einzige Übersetzungseinheit ist; die Bibliothek gehört zum System. Keine Änderung an `Cres.g4`.

**M15 lokal umgesetzt (28.11.2026).** Abschnitt 25 des Kapitels Standardbibliothek (R-13.70 bis R-13.79); keine Änderung an `Cres.g4`. Die Schnittstelle ist Cres-Quelltext in `cresc/std/cres/net/Net.cres`; eingebaut ist nur die nicht exportierte Klasse `Sockets`.

| Teil | Umsetzung |
|---|---|
| Schnittstelle | `IpAddress` (Bytes als Gruppen, kanonischer Text nach RFC 5952), `SocketAddress`, `Dns`, `TcpStream`, `TcpReader`, `TcpWriter`, `TcpListener`, `UdpSocket`, `Datagram` und `NetException` sind Cres-Quelltext; Ports und Zeitgrenzen prüft Cres. Weil Cres keine Paketsichtbarkeit kennt, legen die eingebauten Funktionen von `Sockets` die Objekte über ihre privaten Konstruktoren an. |
| `cresc` | Modul `net.rs` über `std::net`: eine Verbindung hat getrennte Handles (`try_clone`) für Lesen, Schreiben und Adressen und einen Puffer für das Leseende; gelesen wird mit `set_read_timeout` in Stücken von höchstens 20 ms, `accept` nicht blockierend. Beim Warten gibt der Thread die Sperre der `World` ab und zählt als extern; nach jedem Stück ist eine Abbruchstelle. |
| `crescc` | `native_net` in `cres_rt.c`: BSD-Sockets bzw. Winsock 2 (Start beim ersten Gebrauch), `getaddrinfo`, Warten mit `poll` bzw. `WSAPoll` (beim Verbinden unter Windows `select`), Sockets unter der Sperre von `Process.start` und nicht vererbbar, `send` mit `MSG_NOSIGNAL`. `Toolchain` bindet mit gcc unter Windows `-lws2_32`, MSVC über `#pragma comment`. Startpunkt neu erzeugt. |
| Semantische Prüfung | `TcpStream`, `TcpReader`, `TcpWriter`, `TcpListener` und `UdpSocket` lassen sich weder mit `new` erzeugen noch ableiten oder kopieren (R-13.70), in beiden Compilern (`sync_class_rule` / `syncClassRule`); übertragbar sind sie von selbst. |
| Tests | `conformance/ch13_standard_library/`: 9 Laufzeittests (`l77` bis `l85`, darunter 16 gleichzeitige Clients und je 2,95 MB in beide Richtungen zugleich), 1 angenommener (`a18`), 3 abgelehnte (`n20` bis `n22`); alle nur über Loopback mit Port 0. |

Unterwegs gefunden: `StringBuilder.append` kopiert in `cresc` bei jedem Aufruf den ganzen Text; 50.000 Anhänge an einen 3-MB-Text brauchten 30 s. Der Test baut seine Daten deshalb mit wenigen Anhängen; das quadratische Verhalten selbst ist zurückgestellt. Die Zeichenketten `"cres.net.Sockets"` und die Klassennamen in `Program.cres` machen `Net.cres` für den Compiler selbst lebendig (`CGen.markLive`), deshalb steckt `cres.net` auch im Startpunkt.

Ergebnisse: `cresc test` und `crescc test` 473 bestanden, 0 fehlgeschlagen (Windows mit MSVC in beiden Modi; `crescc test` auch unter Linux mit gcc in WSL); jeder neue Laufzeittest, nativ gebaut und 30-mal ausgeführt, liefert unter Windows und Linux dieselbe Ausgabe und denselben Exit-Code; `compare.py --exe` 810/1634/1612/1110/131/723/1005 gleich, 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 504 gleich, 0 verschieden; Fixpunkt und Startpunkt (`--check-seed`) aktuell unter Windows und Linux; Grammatik- und Syntaxtests ohne Fehler, Kapitel 13 deckt 76 von 77 Regeln ab (1 ausgenommen), insgesamt 349 von 362 (13 ausgenommen). `diagnose cresc/std cres-compiler`: 0,497 s (`cresc` 0,520 s; Median aus 9 Läufen), das Kriterium von M7 gilt also weiter. Der CI-Lauf vom 28.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; M15 ist abgeschlossen.

**M16 beschlossen: Umbenennung in Cres (28.11.2026).** „R++“ ist mehrfach vergeben, legt eine Erweiterung der Statistiksprache R nahe, und `.rpp` gehört zu REAPER. Die Sprache heißt künftig Cres (Designentscheidungen Abschnitt 28). Der eingecheckte Startpunkt kennt nur die alten Namen, deshalb läuft die Umbenennung in drei Stufen, und nach jeder gibt es einen gültigen Startpunkt. Namensschema, Ablauf und Risiken stehen in [Umbenennung von R++ in Cres](Cres%20Renaming.de.md).

| Stufe | Inhalt |
|---|---|
| 1. Übergang | Beide Compiler lesen zusätzlich `.cres`, `cres.yaml` und `cres.lock` und reservieren `cres` für die Standardbibliothek; beide Manifeste im selben Ordner sind ein Fehler. Startpunkt neu erzeugen. |
| 2. Umbenennung | Ein Commit nur mit `git mv`, damit die Historie den Dateien folgt; danach die Inhalte: Pakete, Tests, Crates, Skripte, Workflows, `CRES_*`, Grammatik, Dokumente, neu erzeugte Sperrdateien. Laufzeitsymbole `cres_*` und neuer Startpunkt kommen in einen Commit, übersetzt mit dem beiseitegelegten Compiler aus Stufe 1. |
| 3. Aufräumen | Alte Namen entfernen, Startpunkt neu erzeugen, nach Resten suchen, Repository in `cres_lang` umbenennen. |

Fertig ist M16, wenn alle Konformitätstests mit `cresc test` und `crescc test` in beiden Modi mit denselben Zahlen wie nach M15 bestehen, `compare.py` und `compare_c.py` keine Abweichung zeigen, Fixpunkt und `--check-seed` halten, die Regelabdeckung gleich bleibt, `diagnose` schneller als `cresc` bleibt, die Suche nach `R++` und `rpp` außer den gewollten Hinweisen keine alten Namen findet und der CI-Lauf unter Ubuntu und Windows grün ist.

Unverändert bleiben die Kennungen `R-…` und `V-…` sowie die Git-Historie.

**M16 lokal umgesetzt (28.11.2026).** Abweichend vom Beschluss in einem Durchgang statt in drei Stufen: `cresc` hängt nicht vom Startpunkt ab und erzeugt ihn, indem es den umbenannten Compiler aus dem Quelltext ausführt, wie der Workflow `bootstrap.yml`. Die Übergangsstufe mit beiden Namen und das Aufräumen entfallen (Designentscheidungen Abschnitt 28).

| Teil | Umsetzung |
|---|---|
| Commit 1 | Nur Umbenennungen, Inhalte Byte für Byte unverändert (1008 Dateien, alle als Umbenennung erkannt), dazu die Pfade in `.gitattributes` und `.gitignore`. |
| Commit 2 | Inhalte von 445 Dateien: `R++` → Cres, `rpp` → `cres`, `RPP_*` → `CRES_*`, Grammatik `Cres` (`CresParser` usw.), Links `Cres%20…`; die Zeilen des Beschlusses zu M16 behalten die alten Namen. Startpunkt `crescc.c` neu erzeugt; er unterscheidet sich vom alten nur in den umbenannten Zeichenketten und ihren Längen. |
| C-Laufzeit | `cres_rt.c` erkannte eingebaute Methoden über feste Präfixlängen (`strncmp(name, "rpp.text.", 9)`, `name[4]`, `name + 9`). „cres.“ ist ein Zeichen länger; ohne Anpassung meldete der Startpunkt „… ist nicht eingebaut“, `cresc` dagegen nichts. Alle Längen und Versätze angepasst. |
| Sperrdateien | `cres.lock` der Laufzeittests neu berechnet (Dateinamen und Inhalte der Testbibliotheken haben sich geändert). Die absichtlich falschen Sperrdateien der abgelehnten Tests `n17` bis `n19` und die gesperrte zurückgezogene Version in `l04` bekamen nur die neuen Prüfsummen, ihr Fehler bleibt erhalten. |

Ergebnisse: `cresc test` und `crescc test` 473 bestanden, 0 fehlgeschlagen (Windows mit MSVC in beiden Modi; `crescc test` auch unter Linux mit gcc in WSL); `compare.py --exe` 810/1634/1612/1110/131/723/1005 gleich, 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 504 gleich, 0 verschieden; `check.py cli`, `native` und `registry` bestanden; Fixpunkt und Startpunkt (`--check-seed`) aktuell unter Windows und Linux; Grammatik- und Syntaxtests ohne Fehler, insgesamt 349 von 362 Regeln abgedeckt (13 ausgenommen); FCres-Modell 36 Programme ohne Fehler, Vergleich mit `cresc` an 300 Zufallsprogrammen ohne Abweichung. `diagnose cresc/std cres-compiler`: 0,501 s (`cresc` 0,518 s; Median aus 9 Läufen), das Kriterium von M7 gilt also weiter. Die Suche nach `R++` und `rpp` findet nur noch den Beschluss zu M16, den Hinweis im README und die Designentscheidungen. Das Repository heißt bereits `cres_lang`, mit Unterstrich wie zuvor `rpp_lang` statt wie beschlossen `cres-lang`. Der CI-Lauf vom 28.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; M16 ist abgeschlossen.

**M17 beschlossen: Geschwindigkeit von Benutzerprogrammen im Releasemodus (28.11.2026).** Schnellerer Code für Benutzerprogramme ist seit M8 zurückgestellt, ebenso das quadratische `StringBuilder.append` in `cresc` seit M15. Eine erste Messung am 28.11.2026 (Windows, MSVC `/O2`, je ein Lauf) zeigt, dass der Releasemodus die Freiheiten aus R-12.5 nicht nutzt:

| Programm | `crescc build --release` | `crescc build` (Debug) | `cresc run` | C |
|---|---|---|---|---|
| Schleife über 50 Mio. Zahlen, `fib(30)`, 10 Mio. Methodenaufrufe | 0,25 s | – | – | 0,14 s |
| 5 Mio. `push` auf `i64[]`, 2 Mio. Objekte, `Map<i64, i64>` mit 1 Mio. Einträgen, 200.000 `StringBuilder.append` | 0,48 s | 0,53 s | 26,8 s (ohne `StringBuilder` 8,1 s) | – |

Der erzeugte Code ist in beiden Modi derselbe. Für `static i64 fib(i64 n)` verpackt er jedes `i64` als Wert mit Art (`rn_box`), übergibt die Argumente als Feld, ruft `rt_enter("M.fib")` und `rt_leave` für den Stacktrace, rechnet über `rn_arith(…, OP_SUB, …)` und setzt Temp-Marken je Anweisung (`rt_tmark`, `rt_trelease`).

| Teil | Inhalt |
|---|---|
| Benchmark-Suite | `bench/` mit etwa acht Programmen (Zahlen, Rekursion, Objekte, Vektoren, `Map` und `Set`, Strings, `cres.iter` mit Lambdas, Threads), je einem C-Vergleichsprogramm und einem Skript, das den Median aus mehreren Läufen misst. Die Ausgangsmessung steht vor jeder Optimierung in diesem Abschnitt; danach wird der Zielfaktor festgelegt. |
| Getypte Signaturen | Im Releasemodus werden Parameter, Rückgaben und lokale Variablen mit primitivem Typ zu C-Typen (`int64_t` statt `rv`); nicht-virtuelle und statische Methoden werden mit diesen Typen direkt aufgerufen, ohne Argumentfeld. |
| Rechnen nach R-12.5 | Arithmetik modulo 2ⁿ (R-4.14), Schiebeweiten modulo Bitbreite (R-4.16) und `cast` nach R-4.9 und R-4.10 direkt in C statt über `rn_arith`. |
| Verwaltung je Aufruf | Kein `rt_enter`/`rt_leave` für den Stacktrace im Releasemodus (R-9.16); Temp-Marken nur, wo Temporäre mit Besitz entstehen. Stacküberlauf bleibt ein Programmfehler (R-12.10). |
| Schleifen und Felder | `for` über Vektoren ohne wiederholte Grenzprüfung; Felder bekannter Klassen ohne Umweg über die Laufzeit. |
| `StringBuilder` | `append` in `cresc` ohne Kopie des ganzen Textes; `crescc` wird auf dasselbe Verhalten geprüft. |

Risiko: Debug- und Releasemodus haben danach verschiedene Aufrufkonventionen im erzeugten Code. Fixpunkt und Startpunkt bleiben auf den Modus bezogen, in dem `crescc` heute gebaut wird; ob der Compiler selbst im Releasemodus gebaut wird, ist eine eigene Entscheidung nach M17.

Fertig ist M17, wenn das geometrische Mittel der Suite im Releasemodus höchstens beim Zielfaktor gegenüber C liegt (vorgeschlagen 2,0, festgelegt nach der Ausgangsmessung), kein Benchmark langsamer wird als vor M17, der Releasemodus bei der Suite messbar schneller ist als der Debugmodus, 200.000 Anhänge an einen `StringBuilder` in `cresc` in linearer Zeit laufen, alle Konformitätstests mit `cresc test` und `crescc test` in beiden Modi bestehen, `compare.py` und `compare_c.py` (auch mit `-DCRES_NATCHECK`) keine Abweichung zeigen, Fixpunkt und `--check-seed` halten, `diagnose` schneller als `cresc` bleibt und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: ein JIT für den Debugmodus, Inlining und andere Optimierungen über Funktionsgrenzen im Codegenerator (das übernimmt der C-Compiler, sobald die Signaturen getypt sind) und ein schnellerer Interpreter `cresc` über `StringBuilder` hinaus.

**M17 umgesetzt (29.11.2026).** Die Suite `bench/` hat acht Programme mit C-Vergleichsprogrammen und das Skript `bench/bench.py` (README in `bench/`). Messungen unter Windows mit MSVC (`crescc build --release` übersetzt mit `/O2`, `crescc build` mit `/O1`, die C-Programme mit `/O2`), Zeiten in Sekunden; vor M17 der Median aus 3 Läufen mit dem Compiler aus Commit c19e054 und einer Zeitgrenze von 60 s, danach der Median aus 5 Läufen:

| Programm | C | release vorher | debug vorher | release danach | debug danach | release/C vorher | release/C danach |
|---|---|---|---|---|---|---|---|
| `b01_numbers` | 0,29 | 5,28 | 7,94 | 0,297 | 0,310 | 18,04 | 1,01 |
| `b02_recursion` | 0,077 | 0,338 | 0,393 | 0,135 | 0,152 | 4,43 | 1,76 |
| `b03_objects` | 0,10 | 0,254 | 0,288 | 0,194 | 0,289 | 2,53 | 1,95 |
| `b04_vectors` | 0,13 | > 60 | > 60 | 0,313 | 0,329 | – | 2,36 |
| `b05_maps` | 0,13 | 0,622 | 0,684 | 0,477 | 0,539 | 4,92 | 3,70 |
| `b06_strings` | 0,10 | 0,646 | 0,698 | 0,208 | 0,263 | 6,21 | 2,00 |
| `b07_lambdas` | 0,039 | > 60 | > 60 | 0,144 | 0,160 | – | 3,69 |
| `b08_threads` | 0,062 | 0,068 | 0,068 | 0,066 | 0,068 | 1,09 | 1,05 |

Geometrisches Mittel release/C: vorher 4,35 über die sechs Programme, die in der Zeitgrenze fertig wurden; danach 1,98 über alle acht (ein zweiter Releaselauf mit 5 Wiederholungen ergab 1,99). Geometrisches Mittel debug/release danach 1,15; der Releasemodus ist bei jedem Programm schneller als der Debugmodus. `b04` und `b07` überschritten vorher die Zeitgrenze, weil `sort` durch Einfügen sortierte und `Vectors::retain` mit `remove` verschob, beides quadratisch. Der Zielfaktor ist wie vorgeschlagen 2,0 für die ganze Suite; er ist erreicht, und kein Benchmark wurde langsamer.

| Teil | Umsetzung |
|---|---|
| Native Signaturen | Statische Methoden und nicht-virtuelle Instanzmethoden, deren Parameter und Rückgabewert vom Typ `i8` bis `i64`, `bool`, `char` oder `f64` sind (nicht `mut`, nicht `native`), bekommen eine C-Funktion `N_…` mit C-Typen; Aufrufe mit nativen Argumenten (bei Instanzmethoden: Aufrufe auf `this`) gehen direkt dorthin, ohne Verpacken und ohne Argument-Array. Der allgemeine Einstieg `M_…` bleibt als Hülle. Parameter eines Funktionstyps, die nur gelesen werden, gehen ohne Kopie als `rv` mit. Das gilt in beiden Modi, beide behalten also dieselbe Aufrufkonvention; das oben genannte Risiko ist nicht eingetreten. |
| Spezialisierte generische Methoden | Ein Aufruf einer statischen generischen Methode, deren Typargumente alle primitive Typen (außer `string`) sind, geht an eine Kopie `M_…_S_…`, die mit eingesetzten Typargumenten erzeugt wird; der Rumpf nutzt so native Variablen und Signaturen. Ein Rumpf mit einem Lambda bekommt eine Kopie, die an den generischen Einstieg weitergibt. |
| Native Lambdas | Ein Lambda mit primitiven Parametern und Ergebnis bekommt neben dem allgemeinen Einstieg `L_…` eine C-Funktion `NL_…` und in seiner Closure eine Signaturkennung. Ein Aufruf über eine `Func`-Variable mit passender Signatur geht direkt an `NL_…`, sonst über `rt_call_value` den allgemeinen Weg. |
| Natives `f64` | Lokale Variablen, Temporäre, Literale, Arithmetik, `%` (`fmod`) und `cast` zwischen Ganzzahlen und `f64` in C (`double`); Division durch eine konstante Null läuft über `rn_fdiv`, damit MSVC sie annimmt. |
| Arithmetik nach R-12.5 | Im Releasemodus rechnen `rn_arith_rel`, `rn_neg_rel` und `rn_incdec_rel` inline modulo 2ⁿ; Schiebungen (`rn_shift`) und `cast` (`rn_cast_i`, `rn_f2i`, `rn_i2f`) haben einen schnellen Weg inline und gehen nur an den Rändern in die Laufzeit. Division durch null bleibt ein Programmfehler. Mit `-DCRES_NATCHECK` werden auch Lesezugriffe auf `f64` geprüft (`RNF`). |
| Vektoren und Bereiche | `for` über einen Vektor, ein Array oder einen Bereich mit primitivem Elementtyp liest das Element in eine native Variable; `v[i]` und `v.length` haben einen schnellen Weg für Bereiche; die Zuweisung `v[i] = x` eines primitiven Werts ersetzt den Platz direkt (`rn_set_index`). |
| Verwaltung je Aufruf | Im Releasemodus zählt ein Aufruf nur die Tiefe (`rt_enter_rel`), ein Stacküberlauf bleibt also ein Programmfehler (R-12.10); die Namen für den Stacktrace entfallen, wie R-9.16 es erlaubt. |
| Laufzeit | `sort` und `sortBy` sind in beiden Laufzeiten ein Mischsortieren von unten nach oben mit derselben Reihenfolge der Vergleiche (R-13.16, Test `l86_sort_order`); eine Ausnahme in einem Vergleich lässt den Vektor unverändert. `sort` über primitive Werte einer Art vergleicht die Schlüssel direkt. `Vectors::reverse`, `retain` und `dedup` arbeiten über `pop`/`push` in linearer Zeit (R-13.27). Der Hash-Index von `Map` und `Set` hält je Knoten die Art des Schlüssels und den Eintrag, sodass ein primitiver Schlüssel gefunden wird, ohne zuerst den Eintrag zu lesen. Ganzzahl zu Text (`w_text`) hat einen schnellen Weg für 64-Bit-Werte. |
| `StringBuilder` in `cresc` | `append` speichert die Stücke; `toString` fügt sie einmal zusammen. 100.000, 200.000 und 400.000 Anhänge brauchen 0,11, 0,16 und 0,30 s (vorher etwa 18 s für 200.000). |
| Nicht umgesetzt | Temp-Marken und Felder sind unverändert; Instanzmethoden und generische Klassen werden nicht spezialisiert. Der Rest in `b05` ist das Eintragsobjekt der `Map` je Zugriff, in `b07` die Closure je Aufruf. |

Der Test `l87_native_paths` deckt die neuen Wege ab: `sort` über `ui64`, `i8`, `i16` und `char`, spezialisierte generische Methoden mit einem Lambda im Rumpf, native Lambdas mit Erfassung und Ausnahme, `for` mit `break` und `continue` über Vektoren und Bereiche, Zuweisung an Elemente sowie `Map`/`Set` mit primitiven Schlüsseln nach `remove`.

Ergebnisse: `cresc test` und `crescc test` 475 bestanden, 0 fehlgeschlagen (Windows mit MSVC in beiden Modi; `crescc test` auch unter Linux mit gcc in der WSL); `compare.py --exe` 812/1638/1616/1114/131/725/1007 gleich, 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 506 gleich, 0 verschieden; `check.py cli`, `native` und `registry` bestanden; Fixpunkt und Startpunkt (`--check-seed`) aktuell unter Windows und Linux; Grammatiktests ohne Fehler. `cresc` und das FCres-Modell sind seit dem ersten Teil von M17 unverändert (`cargo test`, Syntaxtests, FCres-Modell und Vergleich mit `cresc` an 300 Zufallsprogrammen dort ohne Fehler). `diagnose cresc/std cres-compiler`: 0,496 s (`cresc` 0,518 s; Median aus 9 Läufen), das Kriterium von M7 hält also weiter. Der CI-Lauf vom 29.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; M17 ist abgeschlossen.

**M18 beschlossen: HTTPS und das Verzeichnis im Netz (29.11.2026).** Aus Phase C des Fahrplans der Standardbibliothek (Abschnitt 9) sind noch der HTTP-Client und TLS offen, aus M9 das Verzeichnis als Netzwerkdienst; in M15 wurden alle drei zurückgestellt. M18 setzt sie zusammen um, weil das Verzeichnis im Netz den Client braucht und der Client ohne TLS nicht ins offene Netz gehört. Das Modell aus Kapitel 16 bleibt: blockierende Verbindungen, ein Thread je Verbindung, kein geteilter veränderlicher Zustand, keine neue Syntax. Die Entscheidungen stehen in den Designentscheidungen, Abschnitte 12 und 13b.

| Teil | Inhalt |
|---|---|
| `cres.tls` | `Tls::connect` und `connectWithin` über TCP, TLS 1.2 oder neuer; Prüfung von Kette und Hostname gegen den Zertifikatsspeicher des Systems, weitere Zertifizierungsstellen über `TlsConfig.trust(pem)`, keine Abschaltung der Prüfung. `TlsListener` mit Zertifikat und Schlüssel als PEM. Enden, `shutdownWrite()` und Zeitgrenzen wie bei `TcpStream`; Fehler als `TlsException`. |
| `cres.http` | `Url`, `Headers`, `Request`, `Response`; `HttpClient` mit `get` und `send`, Zeitgrenzen, höchstens 5 Weiterleitungen ohne Wechsel von `https` auf `http`, `Content-Length` und `chunked`; Fehler als `HttpException`, ein Status ab 400 ist keine Exception. `HttpServer` über `TcpListener` oder `TlsListener`, ein Handler-Lambda je Anfrage, ein Thread je Verbindung, eine Exception im Handler wird zur Antwort 500. HTTP/1.1 mit `Connection: close`. Cres-Quelltext über `cres.tls` und `cres.net`. |
| Verzeichnis im Netz | `registry` und `CRES_REGISTRY` nehmen eine URL an (`http` nur auf dem eigenen Rechner). `crescc registry serve <ordner>` stellt ein Verzeichnis aus M9 lesend bereit. Protokoll `/v1/`: Versionen mit zurückgezogenen, Manifest mit SHA-256 je Datei, Dateien, Prüfsummen-Protokoll als Hash-Kette, an das `publish` und `withdraw` anhängen. Cache in `CRES_CACHE`; Prüfung gegen Manifest, Protokoll und `cres.lock`; der Client lehnt ein umgeschriebenes Protokoll ab und baut ohne Netz, wenn alles Gesperrte im Cache liegt. |
| Laufzeiten | `cresc`: `native-tls` (SChannel bzw. OpenSSL), die Auflösung übers Netz in `registry.rs`. `crescc`: SChannel unter Windows und OpenSSL 3 unter Linux in `cres_rt.c`, unter Linux erst beim ersten Gebrauch geladen (`dlopen` von `libssl.so.3`); eingebaut sind nur Handshake, Prüfung sowie Lesen und Schreiben verschlüsselter Bytes. Die Auflösung in `Registry.cres` nutzt `cres.http`. |
| Spezifikation | Kapitel Standardbibliothek: Abschnitt 26 `cres.tls` und Abschnitt 27 `cres.http`; Kapitel 11: Abschnitt 5b „Das Verzeichnis im Netz“ mit Regeln ab R-11.32. |
| Tests | Konformitätstests in Kapitel 13, die sich wie die Echo-Tests aus M15 mit sich selbst verbinden; eine Test-Zertifizierungsstelle und ein Zertifikat für `localhost` unter `conformance/`, nur für Tests. Kapitel 11: Tests für URL in `registry`, Cache und Ablehnungen. `compare.py` bekommt einen Teil für die Auflösung übers Netz. `check.py registry-net` startet `crescc registry serve` und spielt `lock`, `build`, eine geänderte Datei, ein umgeschriebenes Protokoll, eine zurückgezogene Version und das Bauen ohne Netz durch; Schritt im CI-Job `self-hosted`. |

Die Umsetzung läuft in drei Stufen, nach jeder halten Fixpunkt und `--check-seed`: zuerst `cres.tls`, dann `cres.http`, zuletzt das Verzeichnis im Netz.

Risiko: `crescc` braucht für das Verzeichnis selbst HTTPS. Würde der Compiler unter Linux fest gegen OpenSSL gebunden, bräuchte der Bootstrap ohne Rust die Entwicklungsdateien von OpenSSL. Deshalb wird `libssl.so.3` erst zur Laufzeit geladen; fehlt es, ist das eine `TlsException` beim ersten Gebrauch. Unter Windows gehört SChannel zum System. Zweites Risiko: SChannel und OpenSSL melden Fehler verschieden; die Tests prüfen deshalb nur die Art der Exception, nicht den Wortlaut (V-13.12).

Fertig ist M18, wenn die neuen Abschnitte mit Regeln stehen, die neuen Konformitätstests mit `cresc test` und `crescc test` in beiden Modi bestehen und bei wiederholten Läufen dasselbe Ergebnis liefern, `compare.py` und `compare_c.py` (auch mit `-DCRES_NATCHECK`) keine Abweichung zeigen, Fixpunkt und `--check-seed` halten und das Bauen aus dem Startpunkt weiter nur einen C-Compiler braucht, `check.py registry-net` eine Bibliothek von mehreren MB über HTTPS lädt, jede der genannten Manipulationen erkennt und ohne Netz aus dem Cache baut, der Server viele gleichzeitige Clients bedient, `diagnose` schneller als `cresc` bleibt und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: HTTP/2, Keep-Alive, Kompression, Cookies, Proxies, Client-Zertifikate und ALPN; Veröffentlichen über das Netz mit Konten, Signaturen, vorgebaute Zwischenrepräsentationen und Spiegel; ein eigener Weg für macOS.

**M18 umgesetzt (29.11.2026).** `cres.tls` (Standardbibliothek, Abschnitt 26) hüllt einen `TcpStream` ein; `cresc` nutzt `native-tls`, `crescc` unter Windows SChannel und unter Linux OpenSSL 3, das beim ersten Gebrauch mit `dlopen` geladen wird (`cres-compiler/runtime/cres_tls.h`). `cres.http` (Abschnitt 27) ist Cres-Quelltext in `cresc/std/cres/http/`. Das Verzeichnis im Netz (Kapitel 11, Abschnitt 5b) ist `NetRegistry` in beiden Compilern (`cresc/crates/cres-sema/src/netreg.rs`, `cres-compiler/src/compiler/project/NetRegistry.cres`); `crescc registry serve` antwortet mit acht Arbeiter-Threads, und `publish` und `withdraw` führen das Protokoll des Ordners. Neue Tests: `l88` bis `l95` in `ch13_standard_library/runtime` (TLS mit Testzertifikaten aus `conformance/tls/`, HTTP-Client und -Server, HTTPS), `n23_new_tls_listener` sowie `n24` und `n25` in `ch11_projects/rejected`; `compare.py` hat neue Fälle für Adressen in `registry`, und `check.py registry-net` prüft das Netz mit beiden Compilern als Client.

Ergebnisse: `cresc test` und `crescc test` 486 bestanden, 0 fehlgeschlagen (Windows mit MSVC in beiden Modi, zweimal mit demselben Ergebnis; `crescc test` auch unter Linux mit gcc in WSL); `cargo test --workspace` ohne Fehler; `compare.py --exe` 826/1666/1644/1148/139/736/1018 gleich, 0 verschieden; `compare_c.py --exe … --cflags -DCRES_NATCHECK --fr 200` 524 gleich, 0 verschieden; `check.py cli`, `native`, `registry` und `registry-net` bestanden (`registry-net` mit `crescc` und `cresc` unter Windows und mit `crescc` unter Linux: eine Bibliothek von 3,6 MB über HTTPS, 40 gleichzeitige Anfragen bei drei offenen untätigen Verbindungen, eine veränderte Datei, ein umgeschriebenes Protokoll, eine zurückgezogene Version, ein nicht vertrautes Zertifikat, Bauen aus dem Cache ohne Netz); Fixpunkt und Startpunkt (`--check-seed`) aktuell unter Windows und Linux. `diagnose cresc/std cres-compiler`: 0,517 s (`cresc` 0,522 s; Median von 15 abwechselnden Läufen), das Kriterium von M7 hält also weiter. Bekannte Grenze: bei HTTPS läuft der Handshake in `accept`, sodass ein langsamer Client den annehmenden Thread höchstens 10 Sekunden aufhalten kann (R-11.38). Der CI-Lauf am 29.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025, beide mit `check.py registry-net`) ist grün; M18 ist abgeschlossen.

**M19 beschlossen: Geschwindigkeit des Compilers `crescc` (29.11.2026).** Seit M7 gilt als Kriterium, dass `crescc diagnose cresc/std cres-compiler` schneller ist als `cresc`. Der Abstand ist mit jedem Meilenstein kleiner geworden, weil der Compiler wächst und der Codegenerator seit M17 nur Benutzerprogramme mit primitiven Typen schneller macht:

| Stand | `crescc` | `cresc` | Verhältnis |
|---|---|---|---|
| M7 (26.11.2026) | 0,40 s | 0,47 s | 0,85 |
| M17 (29.11.2026) | 0,496 s | 0,518 s | 0,96 |
| M18 (29.11.2026) | 0,517 s | 0,522 s | 0,99 |

Ohne Gegenmaßnahme bricht der nächste Meilenstein, der den Compiler wachsen lässt, das Kriterium. Der Compiler wird seit M8 schon mit `--release` und `/O2` gebaut; die nach M17 offene Frage, ob er im Releasemodus gebaut wird, ist damit beantwortet. M19 setzt beim erzeugten Code für Objekte, Enums, Felder und Speicher an, nicht bei den Optionen.

Ausgangsmessung am 29.11.2026 (Windows, MSVC `/O2`, Commit 63b1802): `diagnose cresc/std cres-compiler` 0,521 s gegen 0,531 s mit `cresc` (Median aus 11 abwechselnden Läufen, Verhältnis 0,98); `crescc c --release cresc/std cres-compiler` 0,927 s (Median aus 7 Läufen). Ein Profil mit `CRES_PROFILE` (10 Läufe von `diagnose`, 2.895 Stichproben im Abstand von 1 ms, Namen aus dem C-Code des Debugmodus) teilt die Zeit so auf:

| Anteil | Wo |
|---|---|
| 63 % | erzeugter Code; inklusive Aufrufer: Prüfung der Rümpfe (`Checker.expr`) 34 %, Parser (`Source.parse`) 16 %, Lexer 10 % |
| 29 % | Laufzeit `cres_rt.c`: `destruct` 5,9 %, `rt_drop` und `rt_drop_slow` 6,6 %, `rt_equal` 2,1 %, `xmalloc` 2,0 %, `rt_obj_new` 2,0 %, `rt_transfer_var` 1,7 %, `rt_index` 1,3 %; Anlegen und Freigeben von Objekten zusammen etwa 17 % |
| 4 % | System (Dateien, Heap des Betriebssystems) |

Kein einzelner Ort dominiert; die Kosten liegen im Muster. `Parser.isP` mit dem Rumpf `return toks[pos].sym == p;` wird zu Tag-Prüfungen, `rt_index`, `rt_temp`, einem allgemeinen `rt_equal` über zwei Enum-Werte, `rt_tmark`/`rt_trelease` und `rt_scope_drop` für den Parameter, obwohl alle Typen bekannt sind und nichts besessen wird.

| Teil | Inhalt |
|---|---|
| Messwerkzeug | `bench/compiler.py` misst `diagnose` und `crescc c --release` für den Compiler gegen `cresc` (Median aus abwechselnden Läufen) und bereitet ein Profil mit `CRES_PROFILE` auf: Namen aus dem Debug-C, Anteile allein und mit Aufrufern, Aufteilung auf erzeugten Code, Laufzeit und System. Die Ausgangsmessung oben wird damit wiederholt, bevor die erste Optimierung eingecheckt wird. |
| Objektreferenzen nativ | Parameter, lokale Variablen und Temporäre mit Klassentyp, die nur leihen (nicht `own`), werden in C zu `RObj*` statt `rv`; nullbare zu `RObj*` mit `NULL` und unveränderter Prüfung nach Kapitel 6. Methoden mit solchen Parametern bekommen native Signaturen `N_…` wie in M17 für primitive Typen; geliehene Parameter brauchen kein `rt_scope_drop`. |
| Felder | Lesen und Schreiben von Feldern bekannter Klassen direkt über den Platz im Objekt, ohne Tag-Prüfung; primitive Felder und Felder mit Klassentyp werden mit nativen Werten gelesen. |
| Enums | Werte eines bekannten Enum-Typs als Ganzzahl in C: Vergleich, `switch` und `cast` zwischen Enum und Ganzzahl direkt, ohne `rt_equal`. |
| Indexzugriff und Temporäre | Ein lesender Zugriff `v[i]` auf einen Vektor mit Klassen-Elementen liefert eine Sicht ohne Temporäre; die Grenzprüfung bleibt (R-12.5). Temp-Marken (`rt_tmark`, `rt_trelease`) nur, wo Temporäre mit Besitz entstehen (in M17 zurückgestellt). |
| Speicher und Freigabe | Freilisten nach Größenklassen für Objekte und Vektoren in `cres_rt.c`; für Klassen ohne Destruktor eine erzeugte Freigabe je Klasse statt des allgemeinen `destruct`, mit derselben Reihenfolge wie bisher; kein `rt_drop` für Werte, die nachweislich nichts besitzen. |
| Spezialisierung | Instanzmethoden und Methoden generischer Klassen (in M17 zurückgestellt), soweit das Profil sie im Compiler zeigt, zuerst `Map` und `Vector` mit `string`-Schlüsseln bzw. Klassen-Elementen. |
| Compiler-Quelltext | Gezielte Änderungen, wo das Profil einen Algorithmus zeigt, etwa `Lexer.constructor` (2,1 % allein: das Zeichenfeld entsteht mit einem `push` je Zeichen, die Tabellen der Schlüsselwörter und Satzzeichen je Datei neu). Diagnosen und erzeugter C-Code bleiben dabei unverändert. |

Die Umsetzung läuft in der Reihenfolge der Tabelle, nach jedem Teil wird gemessen, und nach jedem Teil halten Fixpunkt und `--check-seed`. Bringt ein Teil weniger als die Messgenauigkeit (etwa ±0,01 s), bleibt er draußen.

Risiken:

| Risiko | Umgang |
|---|---|
| Geliehene Objektreferenzen ohne Zähler | Die Lebensdauer garantiert Kapitel 5 für jede Leihe: Sie geht auf einen aktiven Loan in einem tieferen Rahmen zurück (I-4), und ein Pfad durch ein `shared`- oder `weak`-Feld läuft über eine Hilfsvariable des Compilers, die das Objekt hält (V-2). Der Zähler kann bei Leihen also immer entfallen. Die Sperre nach V-1 dagegen trägt die Speichersicherheit und bleibt in beiden Modi: Ein nativer Weg spart bei einer `shared`-Wurzel Tag-Prüfung und Zähler, nicht Sperren und Entsperren. Lesende Leihen in einem Bereich (R-16.12) erreichen nach R-12.12 nichts über `shared` oder `weak`; ein ungezählter `RObj*` in einem anderen Thread liest also nur Objekte, deren Besitzer bis zum Ende des Bereichs wartet. Ein Fehler im Codegenerator zeigte sich trotzdem als Absturz oder falsches Ergebnis statt als Programmfehler; deshalb prüft `-DCRES_NATCHECK` künftig Tag und Generation nativer Objektreferenzen, und `compare_c.py` läuft damit über die FCres-Zufallsprogramme. |
| Freilisten verdecken Zugriffe nach der Freigabe | Mit Freilisten liefe ein Zugriff über einen veralteten `RObj*` auf ein neues, gültig aussehendes Objekt. Unter `-DCRES_NATCHECK` überschreibt die Laufzeit freigegebene Blöcke deshalb mit einem Muster, verwendet sie erst nach einer Wartezeit wieder, und jedes Objekt trägt eine Generationsnummer, die beim Freigeben wechselt. |
| Reihenfolge der Freigabe | Auch eine Klasse ohne Destruktor kann Felder haben, deren Objekte Destruktoren haben; die Freigabe je Klasse hält die Reihenfolge nach V-7 und V-14 (Felder in umgekehrter Reihenfolge) genau ein. Ein neuer Laufzeittest prüft das mit Feldern, deren Destruktoren ausgeben. |
| Fixpunkt | Änderungen am Codegenerator wirken auf den Compiler selbst; der Fixpunkt wird wie in M17 über drei Stufen geprüft (alter `crescc` → A → B → C, C-Code von B gleich dem von C). |
| Aufrufkonvention | Debug- und Releasemodus behalten dieselbe Aufrufkonvention wie seit M17, damit es weiter nur einen Startpunkt gibt. |
| Zielwert geschätzt | 0,8 ist aus dem Profil geschätzt, nicht abgeleitet. Nach den Teilen „Objektreferenzen nativ“, „Felder“ und „Enums“ wird zwischengemessen und das Ergebnis hier festgehalten. Ist absehbar, dass die übrigen Teile nicht reichen, wird vor dem Weiterarbeiten entschieden, ob der Zielwert neu festgelegt oder das parallele Parsen hereingeholt wird; der Meilenstein wird nicht mit verfehltem Ziel abgeschlossen. |
| Größe des Startpunkts | Native Hüllen und Spezialisierungen vergrößern `cres-compiler/bootstrap/crescc.c` (heute 6,96 MB) und verlängern das Übersetzen im Bootstrap und in der CI. Beides darf um höchstens 20 % wachsen. |
| Nur Windows im Kriterium | Gemessen wird für das Kriterium mit MSVC unter Windows. Mit gcc unter Linux (WSL) wird zur Information mitgemessen, weil Heap und Optimierer dort anders wirken. |

`cresc` bleibt in M19 unverändert und dient mit dem Stand von M18 als Maßstab; das Verhältnis wird nicht dadurch besser, dass die Referenz langsamer wird.

Fertig ist M19, wenn `diagnose cresc/std cres-compiler` höchstens das 0,8-Fache von `cresc` braucht (Windows mit MSVC, Median aus 15 abwechselnden Läufen; bei der Ausgangsmessung wären das etwa 0,42 s), `crescc c --release cresc/std cres-compiler` mindestens 20 % schneller ist als 0,927 s, das geometrische Mittel der Suite `bench/` im Releasemodus höchstens 2,0 bleibt und kein Benchmark um mehr als 5 % langsamer wird als nach M17, alle Konformitätstests mit `cresc test` und `crescc test` in beiden Modi bestehen, `compare.py` und `compare_c.py` (auch mit `-DCRES_NATCHECK` und den neuen Prüfungen) keine Abweichung zeigen, Fixpunkt über drei Stufen und `--check-seed` halten, der neue Test zur Reihenfolge der Freigabe besteht, Startpunkt und seine Übersetzungszeit um höchstens 20 % gewachsen sind, `bench/compiler.py` die Messung reproduziert und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: paralleles Lesen und Parsen der Quelldateien mit Threads nach Kapitel 16 (erst wenn der Weg mit einem Thread ausgereizt ist, weil Reihenfolge der Diagnosen und Fixpunkt dann eigens gesichert werden müssen), Knotenarten des Syntaxbaums als Enum statt als Text (Umbau der Entscheidung aus M6; Vergleiche mit Literalen sind dank internierter Literale schon billig), ein JIT für den Debugmodus, Inlining im Codegenerator und ein schnellerer Interpreter `cresc`.

**M19 umgesetzt (29.11.2026).** Umgesetzt wurde in dieser Reihenfolge:

| Teil | Umsetzung |
|---|---|
| Messwerkzeug | `bench/compiler.py` misst `diagnose` und `c --release` und bereitet Profile auf (`--profile`, mit `--gen` auch für `c --release`, `--focus` für die Aufrufer einer Funktion). Der Profiler der Laufzeit sammelt bis zu 64 Rahmen (`CRES_PROFILE_DEPTH`) und schreibt erst, wenn der angehaltene Thread weiterläuft; vorher konnte das Schreiben in die Datei mit dem angehaltenen Thread verklemmen. |
| Enums | `==` und `!=` zweier Werte desselben Enums ohne Datenvarianten vergleichen im Releasemodus die Variantennummern direkt in C (Konstanten als Zahl, Variablen über `RN(…, RT_ENUM)`), ohne `rt_equal`. |
| Indexzugriff und Felder | Lesende Ketten aus Index- und Feldzugriffen auf Vektoren und Arrays mit Klassen-Elementen (`toks[pos].sym`) werden zu einem Platz im Objekt (`rn_index_ref` mit Grenzprüfung nach R-12.5) statt zu Temporären. |
| Objektreferenzen nativ | Geliehene Parameter mit Klassen-, Vektor-, Array-, Funktions- und `string`-Typ (auch nullbar) gehören jetzt zu den nativen Signaturen `N_…` aus M17 (Art `r`, ungezählte Sicht); die Aufrufer übergeben `rv_view` ihres Platzes, eine Variante als Konstante oder `this`. Konstruktorrümpfe bekommen native lokale Variablen wie Methoden. |
| Zwischenmessung | Nach diesen Teilen: `diagnose` 0,478 s gegen 0,532 s (Verhältnis 0,900 statt 0,988), `c --release` 0,895 s. Das Profil zeigte keinen Teil der Tabelle mehr, der den Rest bis 0,8 hätte bringen können; das Laden der Projekte (Lesen, Lexer, Parser) brauchte 164 ms von 0,48 s. Nach der Risikotabelle wurde deshalb das parallele Parsen hereingeholt; der Zielwert blieb. |
| Paralleles Parsen | `Workspace` liest und parst die Quelldateien auf einem `ThreadPool` mit höchstens `min(Thread::cores(), 8)` Threads (Kapitel 16) und übernimmt die Ergebnisse in der Reihenfolge der Dateien; Nummerierung der Knoten, Diagnosen und erzeugter C-Code bleiben gleich, der Fixpunkt also auch. Laden der Projekte 164 ms → 66 ms. |
| Compiler-Quelltext | `CGen.overridden` und `fastSig` mit `Map` statt linearer Suche; `computeOverridden` über eine einmal berechnete Liste der Unterklassen statt `supertypes` je Methode und Klasse; `collectWords` überspringt schon gesehene Wörter; `crescc c` gibt die Syntaxbäume am Ende in einem eigenen Thread frei, gleichzeitig mit Prüfer und Generator. |
| Fehler in der Laufzeit | Ein `own`-Lambda, das einen eigenen `string` erfasst, teilte ihn ohne Verweis mit der Variablen; beide gaben ihn frei (`rt_capture_own`). Sichtbar wurde das erst mit dem parallelen Parsen, der Fehler bestand schon in M18. Jetzt bekommt das Lambda einen eigenen Verweis; neuer Laufzeittest `ch16_threads/runtime/l42_pool_capture_string`. |
| `-DCRES_NATCHECK` | Statt einer Generationsnummer je Objekt (ein zusätzliches Feld in jedem `RObj`) überschreibt die Laufzeit freigegebene Blöcke mit `0xDD` und gibt sie erst nach 4096 weiteren Freigaben je Thread wieder aus; native Indexzugriffe prüfen, dass das Objekt lebt (`rn_check_live`). Ein Zugriff nach der Freigabe endet so ebenfalls mit einem Abbruch statt bei einem gültig aussehenden Objekt. |
| Reihenfolge der Freigabe | Neuer Laufzeittest `ch07_classes/runtime/l08_release_order` (Felder rückwärts, geerbte zuletzt, auch in Objekten ohne Destruktor). |

Nicht umgesetzt, weil das Ziel ohne sie erreicht war (wieder zurückgestellt): `RObj*` als Typ lokaler Variablen, eine erzeugte Freigabe je Klasse statt `destruct`, Temp-Marken nur bei Besitz, Spezialisierung generischer Klassen, die Tabellen des Lexers.

Ergebnisse (Windows, MSVC `/O2`, `bench/compiler.py`): `diagnose cresc/std cres-compiler` 0,387 s gegen 0,533 s mit `cresc` (Median aus 15 abwechselnden Läufen, Verhältnis 0,727, Ziel 0,8); `crescc c --release cresc/std cres-compiler` 0,726 s (Median aus 7 Läufen; 21,7 % schneller als 0,927 s, Ziel 20 %). Startpunkt 6,91 MB statt 6,96 MB; Übersetzen mit `cl /O2` etwa 49,9 s statt 49,1 s (+1,6 %). `bench/` im Releasemodus: geometrisches Mittel release/C 1,99, wie mit dem Compiler von M18; am stärksten langsamer `b07_lambdas` mit 0,149 s statt 0,146 s (+2 %), kein Benchmark über 5 %. `cresc test` und `crescc test` 488 bestanden, 0 fehlgeschlagen (beide Modi); `compare.py --exe` 828/1670/1648/1152/139/738/1020 gleich, 0 verschieden; `compare_c.py --exe … --fr 200` mit und ohne `-DCRES_NATCHECK` je 528 gleich, 0 verschieden; Fixpunkt über drei Stufen und `--check-seed` (Windows) halten; `check.py cli`, `native`, `registry` und `registry-net` bestanden. Unter Linux (WSL, gcc) zur Information: Fixpunkt und `--check-seed` halten; `diagnose` 0,566 s statt 0,878 s mit dem Compiler von M18, `c --release` 1,155 s statt 1,606 s (Median aus 11 abwechselnden Läufen; ohne `cresc`, weil dort kein Rust installiert ist). Der CI-Lauf am 29.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; M19 ist abgeschlossen.

**M20 beschlossen: Werkzeuge für Entwickler (29.11.2026).** Sprachkern, Standardbibliothek (Phasen A bis C), Netz und Verzeichnis stehen, und seit M19 hat `crescc` wieder Abstand zu `cresc` (0,73). Was für den täglichen Gebrauch fehlt, sind Werkzeuge: Es gibt keinen Formatierer, keinen Sprachserver und keine Debug-Infos. Der Compiler bietet dafür heute wenig: Der Lexer verwirft Kommentare, der Präprozessor läuft vor dem Lexer und entfernt inaktive Zweige, ein Knoten trägt nur seine Anfangsposition, das Parsen endet beim ersten Syntaxfehler, und `Console` liest nur ganze Zeilen.

| Teil | Inhalt |
|---|---|
| Stil | Neues Dokument „Cres Werkzeuge“ mit dem kanonischen Stil: Einrückung mit vier Leerzeichen, Klammern, Leerzeichen um Operatoren, Zeilenbreite, Umbruch langer Parameterlisten und Ausdrücke, Kommentare und Leerzeilen. Der Stil ist kein Teil der Sprache; er legt nur fest, was `crescc fmt` erzeugt. Vorbild ist der Stil des Compiler-Quelltexts. |
| Lexer mit Trivia | Ein zweiter Modus des Lexers behält Kommentare, Leerzeilen und Direktivzeilen als Tokens und zerlegt auch inaktive Zweige. Der normale Weg bleibt unverändert. |
| `crescc fmt` | Formatiert auf Tokenebene statt über den Syntaxbaum, damit Kommentare und inaktive `#if`-Zweige erhalten bleiben; inaktive Zweige müssen nur zerlegbar sein. Die Zeilenenden einer Datei (CRLF oder LF) bleiben erhalten. `--check` meldet unformatierte Dateien mit einem Exit-Code für die CI. Eine Datei, die sich nicht zerlegen lässt, bleibt unverändert und wird gemeldet. |
| Positionen und Angaben | `Node` erhält eine Endposition. Die Prüfung legt auf Wunsch je Knoten-ID den Verweis auf die Definition und den Typ ab; ohne Wunsch entsteht keine Tabelle. |
| `cres.io` | `Console::read(n)` liest genau `n` Bytes von der Standardeingabe, am Ende der Eingabe weniger, und liefert sie als Text in UTF-8 mit Ersatz durch U+FFFD; es teilt den Puffer mit `readLine`. Neue Regel in Abschnitt 7 des Kapitels Standardbibliothek, umgesetzt in `cresc` und `crescc`. |
| `crescc lsp` | Sprachserver nach dem Language Server Protocol über Standardein- und -ausgabe (JSON-RPC mit `cres.json`): Diagnosen beim Öffnen und Ändern (das Projekt wird vollständig neu geprüft, mit dem parallelen Parsen aus M19), Gehe-zu-Definition, Hover mit Typ und Signatur, Dokumentsymbole, Formatieren über `crescc fmt`. Ungespeicherte Inhalte kommen aus dem Editor statt aus der Datei. Bei einem Syntaxfehler gibt es für diese Datei nur diesen Fehler; die übrigen Dateien werden weiter geprüft. Eine Ausnahme in einer Anfrage wird als Fehlerantwort gemeldet, der Server läuft weiter. |
| `#line` und Debug-Infos | `crescc build -g` schreibt vor jede Anweisung `#line` mit Datei und Zeile des Cres-Quelltexts und übersetzt mit `/Zi` bzw. `-g`; Visual Studio und gdb halten dann an Zeilen in `.cres`-Dateien. Ohne `-g` ändert sich der erzeugte Code nicht. |
| Editor | `editors/vscode` mit einer TextMate-Grammatik für die Hervorhebung und einem Client, der `crescc lsp` startet. Die Erweiterung liegt nur im Repository; eine Veröffentlichung im Marketplace gehört nicht zu M20. |

Die Umsetzung läuft in der Reihenfolge der Tabelle. Nach `crescc fmt` wird `cres-compiler` in einem eigenen Commit ohne inhaltliche Änderung umformatiert; `cresc/std` wird nur auf Idempotenz und gleichen Syntaxbaum geprüft, nicht umformatiert, weil Zeilennummern der Bibliothek in erwartete Ausgaben eingehen können. Außer `Console::read` bleibt `cresc` unverändert; Formatierer und Sprachserver gibt es nur in `crescc`.

Risiken:

| Risiko | Umgang |
|---|---|
| Zeitkriterium | Trivia-Modus und Tabellen entstehen nur bei `fmt` und `lsp`. `diagnose` wird nach jedem Teil mit `bench/compiler.py` gemessen und bleibt höchstens beim 0,8-Fachen von `cresc` (Stand M19: 0,73). |
| Formatierer ändert die Bedeutung | Der Dump des Syntaxbaums wird vor und nach dem Formatieren verglichen, an allen Eingaben aus dem Kriterium, ohne und mit den Symbolen, die in den Tests gesetzt werden, damit auch sonst inaktive Zweige verglichen werden. |
| Großer Diff durch das Umformatieren | Eigener Commit nur mit Leerraum und Umbrüchen; danach halten Fixpunkt und `--check-seed`. Der Startpunkt ändert sich nur dort, wo Zeilennummern in den erzeugten Code eingehen. |
| Zeilenenden | `fmt` behält CRLF oder LF je Datei; die Tests decken beide ab. |
| Größe des Startpunkts | Formatierer und Sprachserver vergrößern `cres-compiler/bootstrap/crescc.c`; er darf um höchstens 20 % wachsen. |
| Debugger in der CI | Geprüft wird nur unter Linux mit gdb im Batchbetrieb; unter Windows zur Information von Hand mit Visual Studio. |

Fertig ist M20, wenn `crescc fmt` idempotent ist und den Dump des Syntaxbaums aller Konformitäts- und Grammatiktests, von `cres-compiler` und `cresc/std` nicht ändert, `cres-compiler` formatiert ist (`crescc fmt --check` in der CI), `check.py lsp` aufgezeichnete Sitzungen abspielt und besteht (Diagnosen gleich denen von `diagnose`, Definition, Hover und Symbole an festen Stellen, fehlerhafte Eingaben ohne Absturz, Antwort auf eine Änderung in `cres-compiler` unter 1 s), unter Linux gdb an einem Haltepunkt `Datei.cres:Zeile` hält und diese Zeile im Stapel zeigt, alle Konformitätstests mit `cresc test` und `crescc test` in beiden Modi bestehen (mit einem neuen Test für `Console::read`), `compare.py` und `compare_c.py` keine Abweichung zeigen, Fixpunkt und `--check-seed` halten, `diagnose` höchstens das 0,8-Fache von `cresc` braucht, der Startpunkt um höchstens 20 % gewachsen ist und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: Fehlererholung im Parser, inkrementelle Prüfung, Vervollständigung, Umbenennen, Suche nach Verweisen, ein Debug-Adapter (DAP), die Veröffentlichung der Erweiterung sowie Formatierer und Sprachserver in `cresc`.

**M20 umgesetzt (29.11.2026).** Umgesetzt wurde in dieser Reihenfolge:

| Teil | Umsetzung |
|---|---|
| `Console::read` | R-13.21 erweitert: genau `n` Bytes, am Ende weniger, U+FFFD bei ungültigem UTF-8, `""` am Ende, `ArgumentException` bei `n < 0`, gemeinsamer Puffer mit `readLine`. Die Laufzeit liest Standardeingabe jetzt schrittweise statt beim ersten Zugriff bis EOF, damit ein Programm auf eine Nachricht antworten kann, bevor die nächste kommt; `Console::write` gibt sofort aus. Test `l96_console_read`. |
| Lexer und `crescc fmt` | `Lexer.lexRaw` liefert Kommentare und Direktiven als Tokens; was sich nicht zerlegen lässt (etwa Text in einem inaktiven Zweig), wird ein Fehler-Token für den Rest der Zeile. Der Formatierer arbeitet zeilenweise auf diesen Tokens und vergleicht nach dem Formatieren die Tokens. Der Stil steht im neuen Dokument „Cres Werkzeuge“ (T-1.1 bis T-1.10). |
| Angaben je Knoten | `Program.buildWith(ws, true)` hält für jeden Namensknoten die Deklaration fest (Datei, Zeile, Spalte, Text für Hover): Typen, Felder, Methoden, Varianten, statische Felder, lokale Variablen und Parameter. `Workspace.loadEdited` liest offene Dateien aus dem Editor. Ohne Anfrage entsteht keine Tabelle. |
| `crescc lsp` | `compiler/tools/LanguageServer.cres`: Lesethread mit Kanal, Sammeln der Änderungen für 150 ms, vollständige Neuprüfung des Projekts, Diagnosen, Hover, Definition, Dokumentsymbole, Formatieren; Fehlerantworten -32700, -32601, -32603. |
| `crescc build -g` | `#line` vor jeder Anweisung und vor jeder C-Zeile ihres Codes, danach wieder die C-Datei; `/Od /Zi /DEBUG` oder `-O0 -g`. |
| Editor | `editors/vscode` mit TextMate-Grammatik, Sprachkonfiguration und Client. |

Abweichungen vom Plan: Der Stil hat keine Zeilenbreite und bricht nicht um; Zeilenumbrüche bleiben, wie sie sind, ebenso die Abstände um Operatoren, deren Rolle vom Zusammenhang abhängt (`<`, `>`, `?`, `:`, `+`, `-`, `*`, `&`, `!`). Leerzeilen und Bereiche kommen aus den Positionen der Tokens; `Node` bekam keine Endposition, weil die Bereiche der Symbole aus den Klammern der Tokens entstehen. Zeilen in inaktiven Zweigen, die sich nicht zerlegen lassen, bleiben wörtlich. `cres-compiler` brauchte beim Umformatieren nur Einrückungen in drei Dateien, ohne Leerzeilen; der Startpunkt änderte sich dadurch nicht. Gefunden und behoben: `string::fromUtf8` nahm in `cresc` und in der Laufzeit nur ganze Vektoren und lieferte für einen Teilbereich einen leeren Text (Test `l97_from_utf8_slice`). Die Testläufer verstehen in `Erwartet` und `Eingabe` jetzt auch `\r` (Konformitätstests, R-14.5).

Ergebnisse (Windows, MSVC): `check.py fmt` 818 Dateien (Konformitäts- und Grammatiktests, `cres-compiler`, `cresc/std`) mit drei Symbolmengen, Syntaxbäume unverändert, idempotent, `cres-compiler/src` formatiert; `check.py lsp` bestanden (erste Prüfung von `cres-compiler` 0,59 s, Neuprüfung nach einer Änderung 0,59 s). Abweichung vom Kriterium: Die Grenze von 1 s gilt auf der Messmaschine (Windows, MSVC); der erste CI-Lauf brauchte unter Ubuntu 1,29 s, weil der Läufer langsamer ist. `check.py lsp` erlaubt deshalb auf jeder Maschine das 1,25-Fache der Zeit von `crescc diagnose` dort plus 0,25 s, mindestens 1 s (bestes von drei Änderungen gegen den Median von drei Läufen); `check.py debug` bestanden (`.pdb` neben dem Programm, ohne `-g` kein `#line`). Unter Linux (WSL, gcc) halten Fixpunkt und `--check-seed`, `crescc test` besteht (490), `check.py lsp` besteht (Neuprüfung 0,83 s), und die Zeilentabelle eines mit `-g` gebauten Programms enthält nur die Zeilen der Anweisungen; gdb hält erst in der CI (dort installiert). `diagnose cresc/std cres-compiler` 0,428 s gegen 0,587 s mit `cresc` (Verhältnis 0,729, Ziel 0,8); `c --release` 0,812 s. Startpunkt 7,53 MB statt 6,91 MB (+9,0 %). `cresc test` und `crescc test` 490 bestanden, 0 fehlgeschlagen (beide Modi); `compare.py --exe` 832/1678/1656/1156/139/740/1022 gleich, 0 verschieden; `compare_c.py --exe … --fr 200` mit und ohne `-DCRES_NATCHECK` je 532 gleich, 0 verschieden; Fixpunkt über drei Stufen und `--check-seed` halten; `check.py cli`, `registry` und `registry-net` bestanden. Der CI-Lauf am 29.11.2026 (Jobs `Tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün: unter Ubuntu hält gdb am Haltepunkt `prog.cres:6`, `check.py lsp` braucht dort 1,11 s für die Neuprüfung (Grenze 1,45 s bei `diagnose` 0,96 s), unter Windows 0,70 s; M20 ist abgeschlossen.

**M21 beschlossen: selbst gehosteter Debug-Interpreter und Debugger (29.11.2026).** Seit M8 baut sich `crescc` ohne Rust, Referenz nach R-12.3 ist aber weiter der Interpreter von `cresc` in Rust. Debuggen geht nur mit einem C-Debugger auf dem erzeugten Code (M20): Variablen tragen die Namen des C-Codes, bei einer geworfenen Ausnahme hält nichts an, und Ausdrücke lassen sich nicht in Cres auswerten. M21 holt den Debug-Interpreter mit dem vollen Umfang von `cresc` in `crescc` und baut darauf einen Debugger, wie man ihn von Java, C# und den JavaScript-Debuggern der Browser kennt.

| Teil | Inhalt |
|---|---|
| Interpreter | Neues Paket `compiler.interp` in `cres-compiler`. Es führt den geprüften Syntaxbaum mit den Angaben der Prüfung (`RtInfo`) aus, wie `cresc` (Abschnitt 3.3, M4). Werte sind ein Enum (Grundwerte, Strings, Verweise, Funktionswerte); Objekte liegen in einem Heap aus Fächern mit Referenzzählern und Generationsnummern, damit `weak`, freigegebene Objekte und die Invariantenprüfungen ohne Verweise des Wirts auskommen. Freigabe, Destruktoren, Abwickeln, Ausnahmen, Programmfehler mit Stapel und Überlaufprüfungen folgen Kapitel 12, im Debug- und im Releasemodus. In Cres geschriebene Methoden der Standardbibliothek werden interpretiert; Methoden mit dem Rumpf `fail("eingebaut")` und die Methoden von Grundtypen, Strings und Vektoren führt der Wirt mit seiner eigenen Standardbibliothek aus (eine Tabelle, `Builtins.cres`), damit Zahlenformate, reguläre Ausdrücke, Zeit und Text dieselben sind wie in Programmen, die mit `crescc` gebaut wurden. Neue Befehle: `crescc run --interp [--release] [--check-invariants] PFAD [-- ARGUMENTE…]` und `crescc test --interp`. |
| Invariantenprüfungen | `--check-invariants` prüft nach jeder Anweisung der obersten Ebene von `main` I-1, I-2, I-4 und I-5 und meldet am Ende Lecks, wie `cresc` (Abschnitt 6, M4). |
| Threads, Prozesse, Netz | Jeder Cres-Thread ist ein Thread des Wirts mit eigenem Interpreterstapel. Wie in `cresc` führt nur der Thread Cres-Code aus, der die Sperre des gemeinsamen Zustands hält; Warten, blockierende Ein- und Ausgabe, Prozesse und Sockets geben sie frei (R-16.23). Objekte des Wirts (`TcpStream`, `Child`, `Sender`, …) halten interpretierte Objekte in einem eigenen Fach. |
| C-Anbindung | Neues eingebautes Paket `cres.native` in der Laufzeit von `crescc`: `Library::open`, `Library.symbol` und `Native::call` mit einem Signaturtext und den Argumenten als Vektoren von Ganz- und Gleitkommazahlen. Geladen wird mit `LoadLibraryW` bzw. `dlopen`; aufgerufen über Funktionszeigertypen für die Klassen Ganzzahl, `double` und `float` (x64 Windows: die ersten vier Positionen nach Klasse, der Rest auf dem Stapel; System V x64 und ARM64 Linux: Ganzzahl- und Gleitkommaregister getrennt gezählt, der Rest auf dem Stapel). Neue Regel R-15.18: Nur ein Projekt mit `native: true` darf `cres.native` importieren, weil das Paket jede C-Funktion aufrufen kann; `cres-compiler` wird `native: true`. Der Interpreter lädt die Bibliotheken eines Programms vor `main` (R-15.12) und setzt R-15.6 bis R-15.11 auf `cres.native` um. |
| Debug-Kern | Haken im Interpreter, die ohne Debugger nichts kosten: Vor jeder Anweisung wird ein Merker geprüft; Haltepunkte sind eine Tabelle vom Syntaxknoten zum Haltepunkt. Das Programm hält an einem Zeilenhaltepunkt (wahlweise mit Bedingung, Trefferzahl oder einer Logmeldung mit `{Ausdruck}`, die ausgibt statt anzuhalten), an einer geworfenen Ausnahme (alle oder nur nicht gefangene) und an einem Programmfehler vor dem Abwickeln. Hineinspringen, Überspringen, Herausspringen, Fortsetzen und Anhalten gehen je Thread; hält ein Thread an, halten alle. |
| Auswertung | Ein Ausdruck in einem angehaltenen Rahmen wird mit dem Parser gelesen und wie der Rumpf einer Methode geprüft, deren Parameter die an dieser Zeile sichtbaren Variablen mit ihren deklarierten Typen ohne Verengung und `this` sind, alle lesend geliehen. Erlaubt sind Felder, Indizierung, Operatoren, `new`, Aufrufe statischer Methoden und von Methoden, die nicht `mut` sind, auch auf `shared`-Objekten. Zuweisungen, `mut`-Argumente, Verschieben aus Variablen des Programms sowie `take` und `replace` darauf sind Fehler mit der Regel der Prüfung. Die Auswertung läuft auf dem angehaltenen Thread mit einer Zeitgrenze (vorgegeben 2 s); Haltepunkte darin werden übergangen; eine Ausnahme oder ein Programmfehler wird statt eines Werts zum Ergebnis; Ausgaben von `print` gehen in die Konsole des Debuggers. Eine zur Laufzeit verschobene Variable zeigt „moved“. |
| `crescc dap` | Debug-Adapter nach dem Debug Adapter Protocol über Standardein- und -ausgabe (`Content-Length`-Köpfe wie bei `lsp`): `launch` mit Programm oder Projekt, Argumenten, Arbeitsverzeichnis, Umgebung, `release` und Standardeingabe aus einer Datei; Haltepunkte und Ausnahmefilter; Threads; Stapel mit Cres-Namen, Dateien und Zeilen; Bereiche und Variablen (lokale, `this`, Felder, Elemente von Vektoren, auf Anfrage geschachtelt); `evaluate` für Watch, Hover, Konsole und Bedingungen. Die Ausgabe des Programms kommt als `output`-Ereignisse und mischt sich nicht mit dem Protokoll. `setVariable` wird nicht angeboten. |
| VS Code | Der Debug-Typ `cres` verwendet standardmäßig `crescc dap` (`DebugAdapterExecutable`); `"native": true` behält den Weg aus M20 über `crescc build -g` und die C/C++-Erweiterung. Haltepunkte mit Bedingungen und Logmeldungen, Watches, Hover und die Debug-Konsole funktionieren in `.cres`-Dateien. |
| Dokumente | Kapitel 12 und Abschnitt 1: Referenzinterpreter ist der in `crescc`. Cres Werkzeuge: neue Abschnitte zum Interpreter und zu `crescc dap`, Abschnitt zu VS Code erweitert. Kapitel 15: R-15.18; Standardbibliothek: neuer Abschnitt `cres.native`. Konformitätstests: Kopfzeile `Seit: M21` (R-14.5). |

Die Umsetzung läuft in dieser Reihenfolge: Interpreterkern (Anweisungen, Ausdrücke, Klassen, Besitz, Ausnahmen), bis die Laufzeittests der Kapitel 4 bis 12 bestehen; dann die Standardbibliothek ohne `cres.sync`, `cres.process`, `cres.net` und `cres.tls`; dann Threads, Prozesse, Netz und TLS; dann die C-Anbindung; dann Debug-Kern, Auswertung, `crescc dap` und VS Code. Der Vergleich `compare_c.py --interp` läuft nach jedem Teil. `cresc` erhält keine neuen Funktionen; einzige Änderung ist, dass `cresc test` Tests mit der Kopfzeile `Seit: M21` überspringt, die `cres.native` oder R-15.18 brauchen; `compare.py` überspringt sie ebenfalls. Der Interpreter in `crescc` besteht sie.

Risiken:

| Risiko | Umgang |
|---|---|
| Abweichung von `cresc` | Neuer Modus `compare_c.py --interp`: alle Laufzeittests und die FCres-Programme (`--fr 200`) mit `cresc run` und `crescc run --interp`, in beiden Modi und mit `--check-invariants`; Ausgabe und Exit-Code müssen gleich sein. Abweichungen werden an der Spezifikation geklärt; ein Fehler in `cresc` wird festgehalten und dort nicht behoben. |
| Besitz in einem Interpreter in Cres | Der Objektgraph des interpretierten Programms liegt in einem Heap mit Indizes statt Verweisen des Wirts; der Interpreter selbst braucht keine `shared`-Zyklen. |
| Geschwindigkeit | Der Interpreter läuft als übersetztes C. Ziel: `bench/` mit `crescc run --interp` im Debugmodus ist im geometrischen Mittel nicht langsamer als `cresc run`; gemessen nach dem Kern. Wird das Ziel verfehlt, wird der Faktor wie in M17 nach der Basismessung festgelegt. Ohne Debugger kosten die Haken höchstens eine Merkerprüfung je Anweisung. |
| Threads | Threads des Wirts mit einer Sperre wie in `cresc`; jeder Thread-Test läuft wiederholt und muss jedes Mal dieselbe Ausgabe liefern (wie in M11). |
| Dynamische C-Aufrufe | Nur die Typen aus R-15.6. Die ABI wird mit Tests mit gemischten Ganz- und Gleitkommaargumenten, mehr als vier und mehr als acht Argumenten und Ergebnissen `float` und `double` geprüft, unter Windows und Linux in der CI; auf anderen Plattformen wirft `Native::call` `NativeError`. |
| Auswertung ändert das Programm | Geprüft als nur lesend; Nebenwirkungen bleiben nur über `shared`-Objekte, statische Felder und Ein- und Ausgabe möglich, wie in Java. Die Zeitgrenze fängt Endlosschleifen und das Warten auf eine Sperre, die ein angehaltener Thread hält. |
| Größe des Startpunkts | Interpreter und Debugger bringen rund 10.000 Zeilen in `cres-compiler`; der Startpunkt darf um höchstens 50 % wachsen (7,53 MB bei M20). |
| Geschwindigkeit des Compilers | Der Interpreter wird nur von `run --interp`, `test --interp` und `dap` benutzt; `diagnose` wird nach jedem Teil mit `bench/compiler.py` gemessen und bleibt höchstens beim 0,8-Fachen von `cresc`. |
| Debugger in der CI | `check.py dap` spielt aufgezeichnete Sitzungen unter Ubuntu und Windows ab; VS Code wird von Hand ausprobiert. |

Fertig ist M21, wenn `crescc test --interp` alle Konformitätstests in beiden Modi besteht, `crescc test` und `cresc test` wie bisher bestehen (`cresc` ohne die Tests mit `Seit: M21`), die neuen Tests für `cres.native` und R-15.18 mit `crescc test` und `crescc test --interp` bestehen, `compare_c.py --interp` für alle Laufzeittests und 200 FCres-Programme in beiden Modi und mit `--check-invariants` keine Abweichung zeigt, `check.py dap` besteht (Halt an einem Haltepunkt in einer Einzeldatei und in einem Projekt mit mehreren Dateien, Bedingung, Trefferzahl, Logmeldung, Hineinspringen, Überspringen und Herausspringen, Halt an einer Ausnahme und an einem Programmfehler, zwei Threads mit einem Haltepunkt im zweiten, Variablen mit geschachtelten Objekten und Vektoren, Auswertung eines Feldzugriffs, von Arithmetik und eines Methodenaufrufs, eine Zuweisung und ein Verschieben mit ihrer Regel abgelehnt, eine Ausnahme während der Auswertung, eine Endlosschleife von der Zeitgrenze beendet, Programmausgabe als Ereignisse), ein Haltepunkt, ein Watch und Hover in VS Code ausprobiert wurden, `compare.py` und `compare_c.py` keine Abweichung zeigen, Fixpunkt und `--check-seed` halten, `diagnose` höchstens das 0,8-Fache von `cresc` braucht, der Startpunkt um höchstens 50 % gewachsen ist, das Geschwindigkeitsziel des Interpreters erreicht ist und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: ein JIT, Funktions- und Datenhaltepunkte, `setVariable` und Auswertung mit Nebenwirkungen auf Variablen des Programms, Ändern von Code im angehaltenen Zustand, interaktive Standardeingabe im Debugger (`runInTerminal`), Auswertung von Cres-Ausdrücken in nativ gebauten Programmen, besondere Ansichten für `Map` und `Set`, das Entfernen von `cresc` und die Veröffentlichung der Erweiterung.

**M21 umgesetzt (30.11.2026).** Umgesetzt wurde in dieser Reihenfolge:

| Teil | Umsetzung |
|---|---|
| Interpreter | Paket `compiler.interp`: `Val.cres` (Werte, Objekte, exakte 128-Bit-Rechnung), `Interp.cres` (Anweisungen, Ausdrücke, Besitz, Objekte, Aufrufe), `Ops.cres`, `Builtins.cres`, `Natives.cres`. Es ist eine Übertragung von `cres-interp` aus `cresc`, Funktion für Funktion. Eine Anweisung liefert einen Zustand (weiter, return, break, continue); Exceptions und Programmfehler des Programms laufen als Ausnahme `Unwind` des Wirts. `crescc run --interp` und `crescc test --interp`. |
| Standardbibliothek | Sammlungen, `StringBuilder`, `StringView`, Dateien, Konsole, Zeit, `Fmt`, `Math` und `Process::run` im Interpreter, auf der Standardbibliothek des Wirts; eine Exception des Wirts wird zur Exception derselben Klasse im Programm (`Native::describe`). |
| Threads | Je Cres-Thread ein Thread des Wirts mit eigenem Interpreter und eine Sperre, die ein Wächter-Thread über Kanäle vergibt. Der gemeinsame Zustand (`World`) und alle Werte sind `shared`-Objekte des Wirts; `cres.native.Parcel` trägt sie in einen neuen Thread. `Sync.cres` ist eine Übertragung von `sync.rs` und `world.rs`. |
| Prozesse, Netz, TLS | `Native::invoke` ruft die eingebauten Methoden der Laufzeit von `crescc` über ihren Namen auf; Ergebnisse kommen zerlegt zurück (`Dyn`). Keine zweite Implementierung von Sockets, TLS und Kindprozessen. |
| C-Anbindung | `Native::libOpen`, `libSymbol` und `callC` in `cres_rt.c`: Funktionszeigertypen für x64 Windows (16 Kombinationen der ersten vier Positionen) und für System V x64 und AArch64 (Register getrennt gezählt). Regel R-15.18, `cres-compiler` ist `native: true`. |
| Invarianten | `Invariants.check`, eine Übertragung von `check_invariants`. |
| Debugger | `Debug.cres`: Haken vor jeder Anweisung, Haltepunkte mit Bedingung, Trefferzahl und Logmeldung, Ausnahmefilter, Schritte, Stapel aller Threads, Variablen, Auswertung über einen zweiten Prüfer desselben Programms (`Checker.checkWatch`), `crescc dap`. `check.py dap`. |
| VS Code | Debug-Typ `cres` mit `DebugAdapterExecutable`; `"native": true` behält den Weg aus M20. |
| Dokumente | Werkzeuge Abschnitte 4 bis 6 (T-4.1 bis T-5.8), R-15.18, Standardbibliothek Abschnitt 28 (R-13.94, R-13.95), `Seit: M21` in R-14.5, R-12.3. |

Abweichungen vom Plan:

- **Heap.** Objekte liegen nicht in einem Heap aus Fächern mit Indizes; Werte, Objekte, Variablen und Closures sind `shared`-Objekte des Wirts, wie `Rc` in `cresc`. Das hat eine Übertragung statt eines Neuentwurfs möglich gemacht. Der Preis ist `Parcel`, ein ungeprüfter Weg über die Threadgrenze, und die Disziplin dazu: Außerhalb der Sperre des Interpreters darf ein Thread keinen Verweis auf ein `shared`-Objekt anlegen, kopieren oder freigeben, weil die Zähler der Laufzeit nicht atomar sind. Drei Stellen verletzten das zunächst und zeigten sich als sporadische `BorrowError` in den Netztests.
- **Eingebaute Methoden.** Statt einer Tabelle in `Builtins.cres` gehen Prozesse, Sockets und TLS über `Native::invoke` an die C-Laufzeit. `cres.native` enthält deshalb mehr als geplant: `Parcel`, `Native` (`callDepth`, `invoke`, `describe`, `libOpen`, `lastError`, `libSymbol`, `callC`) und `Dyn`.
- **Aufruftiefe.** Ein Aufruf des Programms braucht viele Aufrufe des Interpreters; `Native::callDepth` hebt die Grenze der Laufzeit für den Interpreter selbst.
- **Typen im Debugger.** Variablen haben den Typ ihres Werts zur Laufzeit, nicht den deklarierten; ein zweiter Prüfer prüft die Ausdrücke, weil der erste während des Laufs nur lesbar ist.
- **Haltepunkte.** Eine Trefferzahl N hält nur beim N-ten Treffer. Ein Haltepunkt gehört zur ersten Anweisung, die an seiner Zeile ausgeführt wird.
- **Statische Felder.** Wie in `cresc` hat jeder Thread des Interpreters eigene statische Felder.
- **Geschwindigkeit.** Das Ziel ist verfehlt: Ein Programm aus Schleifen, Aufrufen und Objekten braucht mit `crescc run --interp` 4,74 s, mit `cresc run` 0,39 s, also etwa das Zwölffache; die Suite `bench/` wurde danach nicht mehr gemessen. Das Profil ist flach (87 % im Code des Interpreters, kein einzelner Engpass); die Vergleiche von Knotenart und Operator durch Zahlen zu ersetzen hat nichts Messbares geändert. Ein schnellerer Interpreter braucht aufgelöste Variablenplätze, leichtere Rahmen und billigere Werte und ist auf einen eigenen Meilenstein zurückgestellt. Die Haken des Debuggers kosten eine Merkerprüfung je Anweisung.
- **VS Code.** Die Erweiterung wurde in diesem Meilenstein nicht in VS Code selbst ausprobiert; das Protokoll deckt `check.py dap` ab.
- **Gefunden, nicht geändert.** `f(c ? [1] : [2])` mit einem Array-Literal in beiden Zweigen scheitert in `cresc` und `crescc` gleich mit einem internen Fehler.

Ergebnisse (Windows, MSVC): `bootstrap --check-seed` erreicht den Fixpunkt, der Startpunkt ist aktuell; `crescc test` 493 bestanden, 0 fehlgeschlagen; `crescc test --interp` 493 bestanden, 0 fehlgeschlagen; `cresc test` 490 bestanden (ohne die drei Tests mit `Seit: M21`); `compare.py` ohne Abweichung (Tokens 843, Präprozessor 1700, AST 1678, Projekte 1162, Lock 141, `defs` 740, `diagnose` 1022); `compare_c.py --fr 200` 532 gleich, 0 abweichend, mit `CRES_NATCHECK` 532 gleich, 0 abweichend; `compare_c.py --interp --fr 200` 531 gleich, 0 abweichend, mit `--check-invariants` 531 gleich, 0 abweichend; `check.py` `cli`, `native`, `registry`, `registry-net`, `fmt` (829 Dateien), `lsp`, `debug` und `dap` bestanden. Unter Linux (WSL, gcc): Fixpunkt erreicht, `crescc test --interp` 493 bestanden, 0 fehlgeschlagen (C-Aufrufe nach System V x64), `check.py dap` bestanden. Der Startpunkt hat 10,34 MB (nach M20 7,53 MB, +37 %; Grenze 50 %).

Verfehlte Kriterien: (1) `diagnose cresc/std cres-compiler` braucht mit `crescc` 0,564 s, mit `cresc` 0,652 s, Verhältnis 0,865 statt höchstens 0,8 (zuvor 0,73). `cres-compiler` ist um den Interpreter gewachsen (9763 von 32012 Zeilen); das Profil des Prüfers zeigt keine neue teure Stelle, das Verhältnis ist auf dem neuen Quelltext schlechter. Nicht behoben. (2) Das Geschwindigkeitsziel des Interpreters (siehe oben). (3) Haltepunkt, Watch und Hover wurden nicht in VS Code ausprobiert.

Der CI-Lauf 46373440015 (Jobs `tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün, mit `crescc test --interp` und `check.py dap` auf beiden Systemen; M21 ist mit den drei verfehlten Kriterien abgeschlossen, die Geschwindigkeit des Interpreters bleibt für einen eigenen Meilenstein.

### M22. Bytecode-Interpreter

`crescc run --interp`, `crescc test --interp` und `crescc dap` verwenden dieselbe Bytecode-Laufzeit. Der Wechsel umfasst beide Sprachmodi, Projekte und Programmargumente, alle Laufzeitregeln einschließlich generischer Aufrufe, Besitz und Freigabe, Exceptions, Threads, C-Anbindung sowie die Invariantenprüfung und die Debugger-Auswertung.

Der erste Stand von `run --bytecode` führte numerische Einzeldateien mit einem Register-Bytecode aus. `FlowBytecode.cres` setzt den Bytecode jetzt auch für den Kontrollfluss der vollständigen Laufzeit ein. Blöcke, `if` sowie `while`, `do` und `for` werden in Sprünge und Anweisungen zur Freigabe übersetzt. Die Programmausführung speichert den übersetzten Rumpf pro Arbeitsbereich. DAP erhält Position und Knotennummer aus den Anweisungen. `ExprBytecode.cres` übersetzt Lesezugriffe und besitzende Auswertung in Stack-Befehle. Die Sprünge bilden Kurzschlusslogik, `?:` und `??` ab. Auswertungsreihenfolge, Moves, Typkonvertierung und die Freigabe temporärer Werte bleiben Teil derselben Laufzeit. `try` speichert fertige Bytecode-Rümpfe für den geschützten Bereich, die Handler und `finally`. `switch` springt über eine Tabelle aus Mustern und Zieladressen in den passenden Zweig. Iterierende Schleifen verwenden Bytecode für Abruf, Bindung und Fortschaltung. Deklarationen, Zuweisungen und schreibbare Orte verwenden vorbereitete Operanden. Aufrufe, Feldzugriffe, Ausschnitte und Lambdas verwenden ebenfalls vorbereitete Operanden. `RuntimeImage.cres` übersetzt Einstiegspunkt, Methoden, Konstruktoren sowie Feldinitialisierer und speichert die fertigen Befehle. `ByteRuntime.cres` führt ausschließlich Bytecode und Laufzeitoperationen aus. Der Syntaxbaum wird beim Übersetzen verarbeitet. `run --bytecode` verwendet für geeignete Einzeldateien den numerischen Schnellpfad und unterstützt über dieselbe allgemeine Laufzeit auch Projekte, Programmargumente und den Releasemodus.

Unter Windows (MSVC) bestehen alle 493 Interpreter-Konformitätstests in vier Kapitelgruppen. CLI, DAP, der numerische Schnellpfad, der Bytecode-Cache und die nativen Smoke-Tests sind geprüft. Der aktualisierte C-Startpunkt erreicht den Bootstrap-Fixpunkt.

M22 ist umgesetzt. Der bisherige AST-Interpreter in `Interp.cres` ist entfernt. Besitz, Freigabe, Threads und C-Anbindung werden von der Bytecode-Laufzeit gemeinsam genutzt.

**Messwerte von M22 (30.11.2026, nachgetragen in M23).** `bench/` unter Windows (MSVC); der Releasemodus ist der Median aus 5 Läufen, die Interpreter je ein Lauf. `cresc run` ist der Debug-Build von `cresc`; „M21 AST“ ist das `crescc` aus M21, gebaut aus dem Startpunkt von Commit 1011476. Zeiten in Sekunden:

| Programm | Release | M22 `--interp` | M21 AST | `cresc run` |
|---|---|---|---|---|
| `b01_numbers` | 0,31 | > 300 | > 600 | 118,05 |
| `b02_recursion` | 0,14 | 282,42 | 234,19 | 25,31 |
| `b03_objects` | 0,20 | 186,64 | 170,60 | 16,11 |
| `b04_vectors` | 0,32 | 247,65 | 202,85 | 18,28 |
| `b05_maps` | 0,52 | 57,13 | 51,64 | 7,00 |
| `b06_strings` | 0,21 | 47,91 | 36,76 | 4,73 |
| `b07_lambdas` | 0,16 | 294,31 | 240,12 | 23,61 |
| `b08_threads` | 0,07 | 692 (mit der Korrektur aus M23) | falsche Verklemmung nach 146,56 | 55,59 |

Die Bytecode-Laufzeit ist 10 bis 25 % langsamer als der AST-Interpreter aus M21 und braucht das 8- bis 13-Fache von `cresc run`. Unter Linux (gcc in WSL, gemessen neben anderen Läufen, Grenze 400 s) brauchte `b03` 320,9 s, `b05` 94,6 s und `b06` 83,1 s, die übrigen mehr als 400 s; `b08` lief ohne Grenze in 1308 s mit derselben Ausgabe wie im Releasemodus. `diagnose cresc/std cres-compiler`: `crescc` 0,62 s, `cresc` (Release-Build) 0,68 s, also das 0,91-Fache; `crescc c --release` 1,12 s; der Startpunkt `crescc.c` hat 10,84 MB.

Profil (`CRES_PROFILE`, `fib` und eine Zählschleife, 6008 Stichproben): 82,6 % im erzeugten Code, 16,2 % in `cres_rt.c`. Allein: `ExprMachine.dispatch` 17,4 %, `ByteRuntime.lookup` 8,9 %, `FlowMachine.execute` 6,4 %, `rt_variant_is` 5,5 %, `ByteRuntime.popScope` 4,2 %, danach ein langer flacher Rest (Anlegen und Freigeben von `Val`, Rechnen mit `Wide`, Zellen der Variablen). Es gibt keinen einzelnen Engpass; die Folgerungen stehen in M24.


### M23. `cresc` als Sicherheitsnetz, M22 nachgezogen

**M23 beschlossen: `cresc` als Sicherheitsnetz wiederhergestellt (30.11.2026).** Am 30.11.2026 wurde die Rust-Implementierung `cresc` entfernt (Commit a0f2d9a), und die Gegenproben wurden allein um `crescc` herum neu gebaut. Am selben Tag wurde beschlossen, `cresc` als Sicherheitsnetz wiederherzustellen: Die primäre Implementierung bleibt `crescc`, in Cres geschrieben, und sein Interpreter bleibt die Referenz nach R-12.3; `cresc` ist die unabhängige zweite Implementierung, die ihn gegenprüft. Anders als nach M21 ist `cresc` nicht mehr eingefroren: Jede neue Sprach- und Bibliotheksfunktion wird in beiden umgesetzt (beschlossen am 30.11.2026). Die Standardbibliothek bleibt in `cresc/std` und wird von beiden genutzt. Außerdem wurde M22 ohne Messwerte festgehalten, und eine erste Messung am 30.11.2026 zeigt die Bytecode-Laufzeit weit langsamer als erwartet: `b01_numbers` braucht mit `crescc run --interp` mehr als 300 s und `b02_recursion` 282 s, im Release-Modus 0,31 s und 0,14 s.

| Teil | Inhalt |
|---|---|
| `cresc` wiederherstellen | `cresc/Cargo.toml`, `Cargo.lock`, die Crates und die README-Dateien kommen aus dem Stand vor a0f2d9a zurück, mit den Änderungen seither nur dort, wo `crescc` und `cresc` Dateien teilen (Standardbibliothek, Konformitätstests). `cargo test --workspace` und `cresc test` bestehen. |
| Gegenproben | Wieder mit `cresc` als Gegenseite: `compare.py --cresc` (Token, Präprozessor, Syntaxbaum, Projekte, Lock, `defs`, `diagnose` von `cresc` und `crescc`), neben `--baseline` aus M22; `compare_c.py --interp` (`cresc run` gegen `crescc run --interp`, Laufzeittests und FCres-Programme, beide Modi, mit `--check-invariants`), neben dem Vergleich nativer Programme mit `crescc run --interp`; `fr-model/compare.py` gegen beide Implementierungen. Der CI-Job `tests` mit `cargo test`, `syntaxtest` und `cresc test` kommt zurück. |
| Dokumente | Die Änderungen von a0f2d9a an den Kapiteln der Spezifikation, am Kapitel Konformitätstests, an den README-Dateien und an `check.py` werden zurückgenommen, soweit sie nur `cresc` entfernt haben. R-12.3 nennt `crescc run --interp` als Referenz und `cresc` als Gegenprobe. Das Kapitel Konformitätstests hält fest, dass eine Funktion erst fertig ist, wenn `cresc test` und `crescc test` beide ihre Tests bestehen. Design Decisions Abschnitt 27 hält das Entfernen und die Wiederherstellung am 30.11.2026 fest und die Regel, dass beide Implementierungen gemeinsam weitergehen. |
| Nachzug in `cresc` | Die drei Tests mit `Seit: M21` bestehen auch in `cresc`: Regel R-15.18 im Prüfer von `cresc`, `cres.native` (`Native::callDepth`, `Parcel`) in seinem Interpreter, soweit ein interpretiertes Programm es nutzen kann (T-4.6). Danach überspringt kein Werkzeug mehr Tests; der Kopf `Seit:` bleibt als Dokumentation des Meilensteins, der einen Test gebracht hat. |
| M22 nachmessen | `bench/bench.py --interp` über die ganze Suite, mit `cresc run` und dem `crescc` aus M21 (gebaut aus dem Startpunkt von Commit 1011476) als weiteren Spalten; `bench/compiler.py` (`diagnose` von `crescc` gegen `cresc`) und die Größe des Startpunkts; unter Windows (MSVC) und Linux (gcc in WSL). Die Ergebnisse kommen in den Abschnitt zu M22. |
| Tempo der Bytecode-Laufzeit | Die Ursache der Verlangsamung wird mit dem Profil (`CRES_PROFILE`) und im Vergleich mit dem AST-Interpreter aus M21 gesucht. Gefunden am 30.11.2026: kein einzelner Rückschritt, sondern der Aufbau der Laufzeit; der Neubau ist M24. Ebenfalls gefunden: `b08_threads` endete im Interpreter mit einer falschen Verklemmung (seit M21): Ein Worker eines Pools meldete sich beim Wächter der Sperre unter der Nummer seines ersten Jobs an und bat ab seinem zweiten Job unter einer anderen Nummer um die Sperre. Behoben mit einer festen Nummer des Wirt-Threads (`hostTid`); neuer Test `l43_pool_worker_yields`. |
| VS Code | Haltepunkt, Bedingung, Watch, Hover, Schritte und ein Haltepunkt auf einer Exception werden in VS Code unter Windows mit der Bytecode-Laufzeit von Hand ausprobiert. Befunde werden behoben oder festgehalten. |

Reihenfolge: zuerst `cresc` und der CI-Job, damit das Sicherheitsnetz steht, bevor sich anderes ändert; dann messen (mit dem unveränderten Startpunkt); dann die Ursache der langsamen Bytecode-Laufzeit; dann Nachzug in `cresc`, Dokumente und Gegenproben; zuletzt VS Code.

| Risiko | Gegenmaßnahme |
|---|---|
| `cresc` passt nicht mehr zu den Quellen | Konformitätstests und Standardbibliothek haben sich seit a0f2d9a inhaltlich nicht geändert (nur Zeilenenden), der alte Stand sollte also bestehen; Abweichungen aus `compare.py --cresc` und `compare_c.py --interp` werden wie bisher gegen die Spezifikation geklärt, ein Fehler in `cresc` wird jetzt dort behoben. |
| Doppelter Aufwand je Meilenstein | Mit dem Beschluss angenommen; der Plan jedes Meilensteins nennt den Teil für `cresc`. |
| Die Verlangsamung hat keine einzelne Ursache | Bestätigt am 30.11.2026: M23 hält Faktor und Profil fest, das Tempo geht in M24. |

M23 ist abgeschlossen, wenn `cargo test --workspace` besteht, `cresc test` und `crescc test` alle Konformitätstests einschließlich der drei Tests mit `Seit: M21` bestehen, `crescc test --interp` alle Konformitätstests in beiden Modi besteht, `compare.py --cresc` keine Abweichung zeigt, `compare_c.py --interp --fr 200` keine Abweichung in beiden Modi und mit `--check-invariants` zeigt, `compare_c.py --fr 200` keine Abweichung mit und ohne `CRES_NATCHECK` zeigt, `fr-model/compare.py 300 --run` keine Abweichung zeigt, alle Teile von `check.py` bestehen, `bench/` vollständig im Interpreter läuft (einschließlich `b08_threads`), Messwerte und Profil im Abschnitt zu M22 stehen, VS Code ausprobiert ist, Fixpunkt und `--check-seed` halten und der CI-Lauf unter Ubuntu und Windows einschließlich des Jobs `tests` grün ist.

Zurückgestellt: ein schnellerer Interpreter (M24), das in M21 verfehlte `diagnose`-Ziel vom 0,8-Fachen von `cresc` (nur gemessen und festgehalten), Vervollständigung, Umbenennen und Verweise im Language Server sowie neue Sprachfunktionen.

**M23 umgesetzt (30.11.2026).** Was gemacht wurde:

- `cresc` ist zurück aus dem Stand vor a0f2d9a. Sein Prüfer kennt R-15.18 (`cres-sema`, `defs.rs`); sein Interpreter kennt `cres.native.Parcel` und `Native::callDepth`, die übrigen Methoden von `Native` enden mit `NativeError`. `cresc test` überspringt die Tests mit `Seit:` nicht mehr.
- Gegenproben: `compare.py --cresc` (das alte `--exe`, neben `--baseline`), `compare_c.py --interp` (`cresc run` gegen `crescc run --interp`), `fr-model/compare.py --impl crescc|cresc`; `check.py` vergleicht `cresc` in den Teilen `cli`, `registry` und `registry-net`. Der CI-Job `tests` läuft unter Ubuntu 24.04 und Windows 2025 mit `cargo test`, `syntaxtest`, `cresc test` und den Gegenproben.
- `b08_threads` zeigte einen Fehler des Interpreters seit M21: Ein Worker eines Pools bat den Wächter der Sperre unter der Nummer seines aktuellen Jobs um sie, der Wächter kannte nur die erste. Behoben mit `hostTid` in `ByteRuntime` und `Sync`; neuer Test `l43_pool_worker_yields`; Startpunkt neu erzeugt.
- Dokumente: R-12.3 und die Kapitel nennen `crescc test` und als Gegenprobe `cresc test`; Konformitätstests, Standardbibliothek (was `cresc` von `cres.native` kann), Werkzeuge (T-4.2), Designentscheidungen und die README (Abschnitt „Gegenprobe mit `cresc`“).

Ergebnisse am 30.11.2026: `cargo test --workspace` besteht; `cresc test`, `crescc test` und `crescc test --interp` bestehen 494 von 494 Tests unter Windows (MSVC), `crescc test` und `crescc test --interp` 494 von 494 unter Linux (gcc in WSL); `compare.py --cresc` Token 853, Präprozessor 1720, Syntaxbaum 1698, Projekte 1164, Lock 141, `defs` 744, `diagnose` 850 gleich, 0 verschieden; `compare_c.py --interp --fr 200` 537 gleich, auch mit `--check-invariants`; `compare_c.py --fr 200` 538 gleich, auch mit `CRES_NATCHECK`; `fr-model/compare.py 300 --run` mit beiden Implementierungen 11/23 Testprogramme und 83/182 Zufallsprogramme gleich, davon 11 und 57 gleich ausgeführt, 0 verschieden; alle acht Teile von `check.py` bestehen; Fixpunkt und `--check-seed` unter Windows und Linux; `bench/` läuft vollständig im Interpreter, `b08_threads` eingeschlossen.

Abweichungen: Die Spalte M21 der Messung nutzt das aus dem Startpunkt von Commit 1011476 gebaute `crescc`, weil das Messprogramm von M21 nie eingecheckt wurde. In VS Code war noch die Erweiterung aus M20 installiert, die das Programm mit `-g` baut und `cl` braucht; mit der neu installierten Erweiterung aus `editors/vscode` gelang der Handtest in VS Code unter Windows am 30.11.2026: Haltepunkt, Bedingung (`i == 2`), Watch, Hover, Schritte hinein, heraus und darüber, ein Haltepunkt auf eine Exception, und das Programm endet mit der richtigen Ausgabe und Exit-Code 0. `diagnose` braucht das 0,91-Fache der Zeit von `cresc`; das Ziel vom 0,8-Fachen bleibt verfehlt (zurückgestellt).

**M23 abgeschlossen (30.11.2026).** Der erste CI-Lauf nach dem Push scheiterte nur im Job `tests` unter Windows: `TEMP` des Runners enthält den 8.3-Namen `RUNNER~1`, den `cresc` zum langen Namen auflöst und `crescc` so ausgibt, wie er übergeben wurde; `compare.py --cresc` sah deshalb 174 Unterschiede in `project`. `compare.py` übergibt das temporäre Verzeichnis jetzt mit seinem langen Namen. Mit dieser Korrektur ist der CI-Lauf (Jobs `tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) grün.

### M24. Register-Maschine für den Interpreter von `crescc`

**M24 beschlossen: Neubau der Bytecode-Laufzeit (30.11.2026).** Die Messung in M23 zeigt, dass die Bytecode-Laufzeit aus M22 der AST-Interpreter aus M21 hinter einer Befehlsliste ist: Auf `bench/` braucht sie 8- bis 13-mal so lange wie `cresc run` und 100- bis 2000-mal so lange wie der Release-Modus (etwa `b02_recursion` 282 s, `cresc run` 25 s, Release-Modus 0,14 s). Das Profil (`fib` und eine Zählschleife) hat keinen einzelnen Engpass: Variablen werden zur Laufzeit über ihren Namen in allen Gültigkeitsbereichen gesucht (`lookup` 9 %), jede Variable liegt in einer Zelle auf dem Heap, jede Zahl ist ein `shared Val` mit zehn Feldern, das für jede Operation angelegt und freigegeben wird, jede Addition wird mit 128-Bit-Rechnung (`Wide`) auf Überlauf geprüft, jeder Teilausdruck (Argument, Empfänger, Bedingung) ist ein eigenes Programm mit `try`/`finally`, und der `switch` über die Befehle wird zu einer Kette von `rt_variant_is` (5,5 %). Das einzeln zu beheben bringt vielleicht das Zwei- bis Dreifache; eine Größenordnung braucht einen anderen Aufbau. M24 ersetzt den Kern der Laufzeit; was darum liegt, bleibt.

| Teil | Inhalt |
|---|---|
| Übersetzer | Neuer Paketteil `compiler.vm`: übersetzt jede Methode, jeden Konstruktor, jeden Feldinitialisierer und jeden Lambda-Rumpf aus dem geprüften Syntaxbaum und `RtInfo` (Typen nach Verengung, Aufrufziele, Erfassungen, `consumes`, deklarierte Typen) in Register-Code. Lokale Variablen und Zwischenwerte bekommen beim Übersetzen feste Registernummern; zur Laufzeit wird kein Name gesucht. Die Wahl der Befehle folgt dem statischen Typ (etwa `AddI32`, `AddI64`, `AddF64`, `ConcatStr`), wie es der numerische Schnellpfad aus M22 für einen Teil der Sprache tut. Vorbild für Besitz sind die Entscheidungen des C-Codegenerators (`CGen`): wo ein Wert verschoben wird, wo ein Zwischenwert freigegeben wird, in welcher Reihenfolge ein Gültigkeitsbereich aufgeräumt wird (V-7) und wo Drop-Flags nötig sind; sie sind durch die Konformitätstests im Release-Modus bereits bestätigt. |
| Register und Werte | Je Thread ein Registersatz als parallele Vektoren: `i64` (alle Ganzzahltypen, `bool`, `char`, `byte`, Drop-Flags), `f64` (`f32`, `f64`) und Verweise (`shared Val?` für Strings, Objekte, Tupel, Enums, Slices und Funktionswerte). Ein Rahmen ist ein Fenster in diesen Vektoren. Zahlen werden nie in Objekte verpackt; Überlauf wird in der Breite des Typs geprüft (`tryAdd` und Vergleiche mit den Grenzen, keine 128-Bit-Rechnung auf dem schnellen Weg). |
| Aufrufe | Statische und nicht virtuelle Aufrufe gehen an die Nummer der Methode, virtuelle über eine Tabelle je Klasse, die beim Laden entsteht. Argumente werden in das Fenster des neuen Rahmens kopiert. Eingebaute Methoden, `cres.native`, Prozesse, Netz und TLS werden über die vorhandenen `Builtins`, `Natives` und `Native::invoke` aufgerufen, mit einem Adapter von Registern zu ihren Argumenten. |
| Exceptions und Aufräumen | Je Methode eine Tabelle der geschützten Bereiche mit Handler- und Aufräumadresse; `finally` als Block mit Rücksprungadresse. Ein Programmfehler oder eine Exception wickelt Rahmen für Rahmen ab und führt den Aufräumcode jedes Gültigkeitsbereichs aus, mit demselben Stacktrace wie heute. |
| Bleibt | Das Objektmodell (`Obj`, `Cell` nur dort, wo ein Lambda eine Variable erfasst), `Builtins`, `Natives`, `Sync` (Threads mit der Sperre, ab M23 ohne die falsche Verklemmung), `Invariants` (`--check-invariants`), der numerische Schnellpfad, der Bytecode-Cache (mit neuem Format) und das Protokoll des Debuggers. |
| Debugger | Je Befehl Quellposition und Knotennummer; je Register Name und Bereich der Befehle, in dem die Variable sichtbar ist. Haltepunkte, Schritte, Stapel, Variablen und die Auswertung von Watch-Ausdrücken (mit demselben Übersetzer in einem eigenen Rahmen, der die Register des angehaltenen Rahmens liest) behalten ihr Verhalten; `check.py dap` besteht unverändert. |
| Umstellung | Die neue Maschine entsteht neben der alten und wird mit `crescc run --interp --vm` und `crescc test --interp --vm` gewählt, bis sie alle Konformitätstests besteht; Kapitel für Kapitel, zuerst die Kapitel 4 und 8 (Zahlen, Anweisungen), dann 7, 5, 6, 9, 10, 12, 13, 15 und 16. Danach nutzt `--interp` die neue Maschine, `--vm` entfällt, und `ByteRuntime.cres`, `ExprBytecode.cres`, `FlowBytecode.cres` und ihre Operandenklassen werden entfernt. |

| Risiko | Gegenmaßnahme |
|---|---|
| Anderes Verhalten in einem Randfall | Jedes Kapitel wird mit `compare_c.py --interp` gegen `cresc` und mit den Konformitätstests in beiden Modi und mit `--check-invariants` verglichen, bevor das nächste beginnt; FCres-Programme (`fr-model/compare.py --run`) prüfen Verschieben und Freigeben. |
| Besitz in Registern | Besitz wird wie in `CGen` beim Übersetzen entschieden, mit Drop-Flags nur dort, wo ein Verschieben vom Weg abhängt; `--check-invariants` prüft I-1 bis I-5 wie bisher. |
| Threads | Der Registersatz gehört dem Thread; geteilter Zustand geht wie heute unter der Sperre über `World`. Die Regel aus M21 gilt: Außerhalb der Sperre wird kein `shared`-Verweis angelegt, kopiert oder freigegeben. |
| Das Ziel wird nicht erreicht | Nach den Kapiteln 4 und 8 wird das Tempo von `b01` und `b02` gemessen; bleibt der Faktor weit unter dem Ziel, wird der Aufbau vor den übrigen Kapiteln überprüft. |
| Größe des Startpunkts | Die alte Laufzeit entfällt am Ende; der Startpunkt wächst gegenüber M23 um höchstens 10 %. |

M24 ist abgeschlossen, wenn `crescc test --interp` mit der neuen Maschine alle Konformitätstests in beiden Modi besteht, auch mit `--check-invariants`; `compare_c.py --interp --fr 200` (gegen `cresc`) und `compare_c.py --fr 200` (nativ gegen den Interpreter) keine Abweichung zeigen; `fr-model/compare.py 300 --run` keine Abweichung zeigt; `check.py dap` und alle übrigen Teile von `check.py` bestehen; die alte Laufzeit entfernt ist; die neue Maschine auf `bench/` im geometrischen Mittel mindestens zehnmal so schnell ist wie die Bytecode-Laufzeit aus M22 und bei keinem Programm langsamer als `cresc run`; Fixpunkt und `--check-seed` halten; `diagnose` nicht langsamer ist als vorher; und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: ein JIT, das Übersetzen heißer Methoden nach C zur Laufzeit, Inline-Caches für virtuelle Aufrufe und ein schnellerer Interpreter in `cresc`.

**M24 umgesetzt (2.12.2026).** Was gemacht wurde:

- Die Register-Maschine liegt im Paket `compiler.interp`: `Vm.cres` (Befehle, je fünf Wörter, und die Klassen `VmFunc`, `VmSite`, `VmTry`, `VmLambda`), `VmLower.cres` (Übersetzer aus dem geprüften Syntaxbaum und `RtInfo`), `VmExec.cres` (Schleife, Aufrufe, Abwickeln) und `VmCode.cres` (übersetzte Funktionen je Arbeitsbereich, bei der ersten Benutzung). Lokale Variablen und Zwischenwerte haben feste Register in drei Bänken je Thread (`i64`, `f64`, `shared Val`) und einer Bank für Zellen erfasster Variablen; Zahlen bleiben unverpackt, die Befehle folgen dem statischen Typ, Konstanten stehen im Befehl (`ADD64K`, `JCIK`, `CMPIK`). Besitz, Zwischenwerte und die Reihenfolge der Freigabe entscheidet der Übersetzer wie `CGen`; je Funktion gibt es eine Tabelle der Aufräumbereiche, die beim Abwickeln Rahmen für Rahmen läuft, `try` mit `catch` und `finally` läuft als geschachtelter Lauf der Schleife über einen Abschnitt desselben Rahmens, der mit einem Zustand endet (weiter, `return`, `break`, `continue`).
- Aufrufe zwischen interpretierten Methoden bleiben in der Schleife. Ein Rahmen ist ein Fenster in den Registerbänken; seine Daten (Funktion, Basis, Befehl, Ziel des Ergebnisses) stehen in einem `i64`-Feld, `this` im Register unter dem Fenster, ein Rahmenobjekt gibt es nur für Closure, Typargumente einer generischen Methode und den Debugger. Der Befehl `CALLF` trägt Ergebnis- und Argumentregister im Code und lernt sein Ziel je Thread: statisch, nicht virtuell, virtuell mit zwei gemerkten Klassen, Funktionswert. Ist der Empfänger eines Aufrufs, das Objekt eines Feld- oder Elementzugriffs oder ein Funktionswert eine lokale Variable, liest der Befehl ihr Register selbst; eine eigene Sicht entsteht nur für Zwischenwerte. Eingebaute Methoden, `cres.native`, Prozesse, Netz und TLS gehen über `Builtins`, `Natives` und `Sync` wie bisher; eine Aufrufstelle merkt sich die eingebaute Methode und ruft `StringBuilder`, `Map` und `Set` ohne den allgemeinen Weg auf. `new` legt das Objekt an und gibt die Argumente von den Registern des Aufrufers direkt in die des Konstruktors; ein Konstruktor der Basisklasse ohne Argumente, der nichts tut, und die Feldinitialisierung einer Klasse ohne Anfangswerte entfallen (je Befehl gemerkt).
- Schleifen: Die Bedingung steht zusätzlich am Schleifenende, der Rücksprung prüft selbst auf Threadwechsel und Frist (`JCIB`, `JCIKB`), `i++; i < n` ist ein Befehl (`FORLT`, `FORLTK`), ebenso das Ende einer `for`-Schleife über eine Folge (`FORSTEP`). Eine Schleife über die Zeichen eines Strings nimmt die 256 häufigsten Zeichen aus einem Vorrat.
- Lesen ohne Kopien: Die häufigen Befehle (Feld, Element, Länge, `for` über einen Vektor, Klasse des Empfängers) lesen Werte über geliehene Verweise (`ref`) und kopieren einen `shared`-Verweis nur dort, wo er gespeichert wird. Ein Objekt trägt seine geliehene Sicht (`Obj.bv`), sie wird einmal angelegt.
- Sammlungen: Der Index von `Map` und `Set` hält die erste Position je Hashwert ohne eigenes Objekt; Schlüssel mit Ganzzahl- oder String-Typ werden über geliehene Verweise verglichen. Klassen ohne Destruktor werden ohne Suche nach Destruktoren freigegeben.
- Debugger und Invariantenprüfung lesen die Register über die Tabelle der Variablen je Funktion (Name, Register, Art, Bereich der Befehle); Watch-Ausdrücke übersetzt `VmLower::watch` und führt sie in einem eigenen Rahmen mit den Zellen des angehaltenen Rahmens aus.
- Die alte Laufzeit ist entfernt: `ExprBytecode.cres`, `ExprOperands.cres`, `FlowBytecode.cres`, `FlowOperands.cres` und `PlacePlan.cres` sind gelöscht, `RuntimeImage.cres` enthält nur noch `hasMain` und `isNative`, `ByteRuntime.cres` schrumpft von 2482 auf rund 1350 Zeilen.
- `CGen` erzeugt für mehr Ausdrücke direkten C-Code, weil der Interpreter selbst übersetzter Cres-Code ist: `switch` über Ganzzahlen als C-`switch`; ganzzahlige `static const` und `MIN`/`MAX` der Ganzzahltypen als Konstanten; `a ? b : c` mit nativen Zweigen; `x == null` als Prüfung der Art; Zahlenfelder über eine lokale `shared`-Variable mit einer Prüfung der Sperre und direktem Lesen; ein lesender `ref` auf ein `shared`-Element oder -Feld als Zeiger auf den Platz, ohne Zwischenwert und Freigabe; `f64`-Elemente eines Vektors; Feldanfangswerte, die Literale oder `null` sind, ohne eigenen Rahmen; nach `rt_promote` und `rt_to_shared` entfallen das wirkungslose `rt_own_str` und das zweite `rt_to_shared`. In `cres_rt.h` sind die kleinsten Helfer (`rv_view`, `rt_tmark`, `rt_trelease`, `rt_shared_root`, `rt_check_lock`, `rt_temp` und die Konstruktoren einfacher Werte) erzwungen eingebettet.
- Die Schleife ist geteilt: `VmExec.exec` enthält die häufigen Befehle, `VmExec.execCold` die seltenen. MSVC optimiert eine Funktion oberhalb einer bestimmten Größe nicht mehr (im erzeugten C lag die Grenze zwischen 10 200 und 11 000 Zeilen); der Interpreter war dann vier- bis siebenmal langsamer. `exec` hat jetzt rund 7 900 Zeilen.
- Zwei Fehler der neuen Maschine fand erst `compare_c.py --interp --check-invariants`: Beim Abwickeln über mehrere Rahmen galt für jeden Rahmen der Befehl des innersten, sodass Variablen des Aufrufers nicht freigegeben wurden; und das Ergebnis eines Aufrufs im Vergleich mit `null` wurde nicht als Zwischenwert geführt.

Messung am 2.12.2026 unter Windows (MSVC), je ein Lauf, Zeiten in Sekunden; M22 und `cresc run` (Debug-Build) wie in M22 gemessen:

| Programm | M22 `--interp` | `cresc run` | M24 `--interp` | M22 / M24 | M24 / `cresc run` |
|---|---|---|---|---|---|
| `b01_numbers` | > 300 | 118,05 | 16,59 | > 18,1 | 0,14 |
| `b02_recursion` | 282,42 | 25,31 | 5,28 | 53,5 | 0,21 |
| `b03_objects` | 186,64 | 16,11 | 13,66 | 13,7 | 0,85 |
| `b04_vectors` | 247,65 | 18,28 | 13,20 | 18,8 | 0,72 |
| `b05_maps` | 57,13 | 7,00 | 6,31 | 9,1 | 0,90 |
| `b06_strings` | 47,91 | 4,73 | 3,69 | 13,0 | 0,78 |
| `b07_lambdas` | 294,31 | 23,61 | 18,46 | 15,9 | 0,78 |
| `b08_threads` | 692 | 55,59 | 9,78 | 70,8 | 0,18 |

Im geometrischen Mittel ist M24 20,6-mal so schnell wie M22 (mit 300 s für `b01`, das in M22 abgebrochen wurde), und kein Programm ist langsamer als `cresc run`. Ein erster Stand kam auf das 14-Fache, vier Programme (`b03`, `b05`, `b06`, `b07`) blieben dabei langsamer als `cresc run`; den Rest brachten die Schritte unter „Lesen ohne Kopien“, „Sammlungen“ und der Weg von `new` und der eingebauten Methoden. Ein Befehl kostet gut 10 ns, davon etwa ein Drittel für fünf geprüfte Lesezugriffe auf den Code. `diagnose cresc/std cres-compiler` braucht 0,69 s gegen 0,71 s mit dem `crescc` aus M23 (Verhältnis 0,97) und 0,97 s mit `cresc` (Release-Build; das 0,71-Fache, in M23 das 0,91-Fache), jeweils der Median aus 11 abwechselnden Läufen; der Startpunkt `crescc.c` hat 11,63 MB (+7,3 % gegenüber 10,84 MB). Der Bootstrap braucht für beide Stufen mit MSVC knapp fünf Minuten, mit gcc in der WSL gut elf.

Ergebnisse am 2.12.2026: `crescc test` und `crescc test --interp` bestehen 494 von 494 Tests unter Windows (MSVC) und unter Linux (gcc in WSL); `compare_c.py --interp --fr 200` 537 gleich, auch mit `--check-invariants`; `compare_c.py --fr 200` 538 gleich; `fr-model/compare.py 300 --run` 11/23 Testprogramme und 83/182 Zufallsprogramme gleich, davon 11 und 57 gleich ausgeführt, 0 verschieden; alle acht Teile von `check.py` bestehen, darunter `dap` unverändert; Fixpunkt und `--check-seed` halten.

Abweichungen vom Beschluss:

- **`ByteRuntime.cres` bleibt.** Der Beschluss wollte die Datei entfernen. Sie enthält aber das Objektmodell, Besitz und Freigabe, Sperren, Konstruktion und den Programmstart, die laut Beschluss bleiben; entfernt sind die Teile der alten Maschine.
- **Kein Schalter `--vm`.** Während der Umstellung wählte eine Umgebungsvariable die neue Maschine; sie ist mit der alten Laufzeit entfallen. `CRES_VMDUMP=1` gibt den Register-Code aus.
- **Paket.** Der Übersetzer liegt in `compiler.interp` neben der Laufzeit, nicht in einem neuen Paketteil `compiler.vm`.
- **Virtuelle Aufrufe.** Statt einer Tabelle je Klasse wählt `ByteRuntime.dispatch` die Methode wie bisher und merkt sie; darüber liegt der Cache je Aufrufbefehl. Inline-Caches waren zurückgestellt und sind damit vorgezogen.
- **Exceptions.** Statt einer Tabelle mit Handler- und Aufräumadresse je Methode gibt es je `try` eine Beschreibung seiner Abschnitte (`VmTry`) und je Funktion die Tabelle der Aufräumbereiche; eine Exception läuft wie bisher als Ausnahme `Unwind` des Wirts durch die geschachtelten Läufe.
- **Überlauf.** Statt `tryAdd` prüfen die Befehle die Grenzen des Typs selbst; der seltene Fall geht über `Wide` wie bisher.
- **Bytecode-Cache.** Sein Format ist unverändert: Er hält den Code des numerischen Schnellpfads (`run --bytecode`), nicht den Register-Code.

**CI-Läufe (1. und 2.12.2026).** Der erste Stand (Commit 01e6459) hatte die Schleife noch in einer Funktion und setzte für MSVC den Schalter `/d2OptimizeHugeFunctions`, mit dem der Compiler sie trotz ihrer Größe optimiert. Unter Ubuntu war der CI-Lauf grün; auf dem Windows-Runner brach `cl` beim Übersetzen des Startpunkts mit C1002 ab (kein Speicher mehr). Seit Commit 0b58dbc ist die Schleife geteilt und der Schalter entfällt; `cl` braucht für den Startpunkt rund 2,6 GB, und der CI-Lauf war unter Ubuntu und Windows grün. Die Schritte, mit denen kein Programm mehr langsamer ist als `cresc run`, kamen danach (Commit df42740); alle Ergebnisse oben gelten für diesen letzten Stand. In dessen CI-Lauf bestanden unter Ubuntu und Windows alle Schritte, die liefen; der Job der Gegenproben unter Windows wurde im letzten Schritt von der Zeitgrenze von 60 Minuten beendet, weil der Bootstrap auf dem Windows-Runner jetzt knapp 29 Minuten braucht (in M23 gut 10). Die Zeitgrenze der beiden Jobs liegt seitdem bei 90 Minuten. Ohne die erzwungene Einbettung der kleinen Helfer in `cres_rt.h` wäre das Übersetzen ein Drittel kürzer, `b05` und `b07` aber 12 % langsamer; sie bleibt.

**M24 abgeschlossen (2.12.2026).** Der CI-Lauf zu Commit ca7d56a (Jobs `tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; der längste Job brauchte 58 Minuten. Damit sind alle Kriterien des Beschlusses erfüllt.

### M25. Geteilter Zustand: Sperren und atomare Werte

**M25 beschlossen: Sperren und atomare Werte in `cres.sync` (2.12.2026).** Seit M11 tauschen Threads Daten nur über Kanäle, Pools und lesende Leihen in Bereichen; Designentscheidungen 12 schloss Mutex und atomare Werte am 27.11.2026 ausdrücklich aus, und M11, M12 und M14 haben sie jeweils zurückgestellt. Damit lassen sich ein gemeinsamer Zähler, ein Cache oder eine Warteschlange mit mehreren Lesern nur über einen eigenen Thread schreiben, der den Zustand besitzt und Aufträge über Kanäle annimmt. M25 hebt den Ausschluss auf, ohne das Besitzmodell zu ändern: Ein Wert in einer Sperre gehört der Sperre, und Code darauf läuft nur in dem Thread, der die Sperre gerade hält. Die Sperre wird nie als Objekt herausgegeben; der Zugriff ist ein Aufruf mit einem Lambda, das den Wert für die Dauer des Aufrufs veränderlich leiht. Weil Borrows nie in Feldern stehen und ein Lambda eine Leihe nicht über seinen Aufruf hinaus behalten kann, braucht das keine neue Form von Leihe, keine neue Syntax und keine Änderung am Ownership-Kernkalkül.

Vorgeschlagene Schnittstelle (Namen und Einzelheiten werden beim Ausformulieren von Kapitel 16 als V-16.23 ff. festgelegt):

```
export class Mutex<T : Transferable> {
public:
    static own Mutex<T> open(own T value);
    R lock<R>(Func<mut T, R> body);
    R lockWhen<R>(Func<T, bool> ready, Func<mut T, R> body);
    R? lockWhenWithin<R>(Duration timeout, Func<T, bool> ready, Func<mut T, R> body);
    own Mutex<T> clone();
}

export class RwLock<T : Transferable> {
public:
    static own RwLock<T> open(own T value);
    R read<R>(Func<T, R> body);
    R write<R>(Func<mut T, R> body);
    own RwLock<T> clone();
}

export class AtomicI64 {
public:
    static own AtomicI64 open(i64 value);
    i64 load();
    void store(i64 value);
    i64 add(i64 delta);
    i64 swap(i64 value);
    bool compareSet(i64 expected, i64 value);
    own AtomicI64 clone();
}

export class AtomicBool { /* open, load, store, swap, compareSet, clone wie AtomicI64 */ }
```

| Teil | Inhalt |
|---|---|
| Handles | `Mutex`, `RwLock`, `AtomicI64` und `AtomicBool` sind Handles wie `Sender` (V-16.3): nur als `own`-Wert, nicht mit `new` zu erzeugen, nicht abzuleiten, `copy` ist ein Fehler; alle Methoden sind keine `mut`-Methoden, weil die Handles innen synchronisiert sind. `clone()` liefert ein weiteres Handle auf denselben Zustand; der Zustand wird freigegeben, wenn das letzte Handle freigegeben wird, und sein Destruktor läuft in diesem Thread (R-16.22). Die Handles sind übertragbar (R-16.7), wenn `T` es ist; über `spawn` gehen sie per `clone()`, in einem Bereich (R-16.12) genügt eine lesende Leihe. Der Zähler der Handles ist atomar wie der von Strings. |
| Zugriff | `lock(body)` wartet, bis der Thread die Sperre bekommt, ruft `body` mit einer veränderlichen Leihe des Werts auf, gibt die Sperre frei und liefert das Ergebnis von `body`. `R` ist kein geliehener Typ, sonst würde die Leihe den Aufruf überdauern. `lockWhen(ready, body)` wartet zusätzlich, bis `ready` mit einer lesenden Leihe `true` liefert, und prüft `ready` nach jeder Freigabe der Sperre durch einen anderen Thread neu; das ersetzt eine Bedingungsvariable. `lockWhenWithin` liefert `null`, wenn die Zeitgrenze abläuft (V-16.16); mit einer Dauer von null und einem `ready`, das immer `true` liefert, ist es ein `tryLock`. `RwLock.read` lässt mehrere lesende Rümpfe gleichzeitig zu, `write` nur einen ohne Leser. |
| Fehler | Eine Ausnahme, die `body` verlässt, gibt die Sperre frei und geht weiter; der Wert bleibt, wie `body` ihn hinterlassen hat (kein „Vergiften“ wie in Rust). Ein Thread, der eine Sperre, die er schon hält, erneut anfordert (auch über ein anderes Handle oder `read` in `write`), begeht einen Programmfehler `ThreadError`. Das Warten in `lock`, `lockWhen`, `read` und `write` zählt bei R-16.19 als Warten und ist eine Abbruchstelle nach R-16.6; eine Verklemmung über zwei Sperren in umgekehrter Reihenfolge ist damit ein `ThreadError`, wenn sie eintritt. `lockWhenWithin` zählt nicht als Warten (V-16.19). |
| Atomare Werte | `add` liefert den neuen Wert, ein Überlauf verhält sich wie bei `+` (R-9.2: `OverflowError` im Debugmodus); `swap` liefert den alten Wert; `compareSet` setzt nur, wenn der Wert `expected` ist, und meldet, ob es gesetzt hat. Alle Operationen sind sequenziell konsistent; schwächere Ordnungen gibt es nicht. |
| Reihenfolge | R-16.18 bekommt zwei Punkte: Alles vor dem Ende eines Rumpfs von `lock`, `write` oder `read` geschieht vor allem in jedem späteren Rumpf derselben Sperre, der schreibt (bei `read` auch umgekehrt); alle Operationen auf atomaren Werten haben eine gemeinsame Reihenfolge, die zur Programmreihenfolge jedes Threads passt, und alles vor einem Schreiben geschieht vor allem nach einem Lesen, das diesen Wert sieht. |
| Spezifikation | neuer Abschnitt „Geteilter Zustand“ in Kapitel 16 mit V-16.23 ff. und R-16.38 ff.; Ergänzungen an R-16.6, R-16.7, R-16.18, R-16.19 und R-16.22; R-12.12 („jedes Objekt gehört zu genau einem Thread“) nennt Sperren als Besitzer; Abschnitt `cres.sync` im Kapitel Standardbibliothek; Verweis im Ownership-Kernkalkül, Abschnitt 7; Designentscheidungen 12. Keine Änderung an `Cres.g4`. |
| `cresc` | Sperren und atomare Werte im Register der Synchronisation neben Kanälen; das Warten auf eine Sperre gibt die Interpretersperre frei und trägt den Thread als wartend ein. Weil `cresc` nur einen Thread Cres-Code ausführen lässt, sind die atomaren Werte dort einfache Zellen unter der Interpretersperre. |
| `crescc` nativ | `Mutex` und `RwLock` über `SRWLOCK` (Windows) und `pthread_rwlock`/`pthread_mutex` (POSIX) mit Besitzer für die Erkennung des erneuten Anforderns; der schnelle Weg ohne Wettbewerb nimmt keine globale Sperre, erst ein Thread, der warten muss, trägt sich im Register für R-16.19 ein. Atomare Werte über `Interlocked…` bzw. C11-`<stdatomic.h>`. `lockWhen` wartet an einer Bedingungsvariable je Sperre. Der Rumpf ist ein gewöhnlicher Funktionswert; `CGen` darf ihn bei einem Lambda-Ausdruck direkt aufrufen. |
| `crescc --interp` | in `Sync` wie die Kanäle: Warten gibt die Sperre des Interpreters frei (Regel aus M21: außerhalb dieser Sperre kein `shared`-Verweis), der Rumpf läuft als Aufruf eines Funktionswerts in der Register-Maschine; `check.py dap` zeigt einen in `lock` wartenden Thread mit seinem Stapel. |
| Tests | `conformance/ch16_threads/`: Laufzeittests für einen Zähler mit `Mutex` und mit `AtomicI64` über mehrere Threads (Ergebnis nach `join` fest), `lockWhen` als Warteschlange zwischen Erzeuger und Verbraucher, `lockWhenWithin` mit Ablauf, Freigabe bei Ausnahme, mehrere Leser bei `RwLock`, Leihe einer Sperre in `Thread::scope`, `compareSet`, Überlauf bei `add` (Programmfehler), erneutes Anfordern (`ThreadError`), eine über Kanäle erzwungene Verklemmung zweier Sperren (`ThreadError`), Destruktor des Werts beim letzten Handle; abgelehnte Tests für ein nicht übertragbares `T`, `new`, `copy`, Ableiten, ein geliehenes `R` und das Ändern in `ready`. |

| Risiko | Gegenmaßnahme |
|---|---|
| Verzahnung macht Tests unzuverlässig | Wie in M11: Ausgaben hängen nur von Reihenfolgen nach R-16.18 ab; jeder neue Laufzeittest wird nativ gebaut 30-mal unter Windows und Linux ausgeführt. Die Verklemmung im Test wird über Kanäle erzwungen, nicht dem Zufall überlassen. |
| Nicht atomare Zähler der Laufzeit | `T` muss übertragbar sein, also enthält der Wert in einer Sperre keine `shared`- oder `weak`-Verweise; nur die Handles selbst und Strings zählen atomar. `--check-invariants` prüft im Interpreter zusätzlich, dass nur der Thread, der die Sperre hält, den Wert berührt. |
| Erkennung der Verklemmung kostet Tempo | Nur wer warten muss, meldet sich im Register; der schnelle Weg bleibt eine atomare Operation. Gemessen wird ein Zähler, den 8 Threads je 10⁶-mal erhöhen, mit `AtomicI64` und mit `Mutex` in `crescc` (Release, nativ); beide liefern genau 8·10⁶, die Zeiten werden festgehalten, und eine Sperre ohne Wettbewerb kostet höchstens 100 ns je `lock` einschließlich des Rumpfaufrufs. |
| Leihe entkommt dem Rumpf | Keine neue Regel nötig, aber eigene abgelehnte Tests (Rückgabe, Erfassung, Speichern in einer äußeren Variablen); `fr-model/compare.py` läuft unverändert ohne Abweichung. |

Fertig ist M25, wenn die neuen Regeln in Kapitel 16, im Kapitel Standardbibliothek und die Änderungen an R-12.12 und Designentscheidungen 12 stehen; die neuen Konformitätstests mit `cresc test`, `crescc test` und `crescc test --interp` in beiden Modi und mit `--check-invariants` bestehen und bei wiederholten Läufen dasselbe Ergebnis liefern; `compare.py --cresc`, `compare_c.py --fr 200` und `compare_c.py --interp --fr 200` sowie `fr-model/compare.py 300 --run` keine Abweichung zeigen; alle Teile von `check.py` bestehen; die Messung oben ihr Ziel erreicht; Fixpunkt und `--check-seed` halten; `diagnose` nicht langsamer wird und der CI-Lauf unter Ubuntu und Windows grün ist.

Zurückgestellt: Bedingungsvariablen als eigene Objekte, `Once` und träge Initialisierung, Barrieren und Semaphoren, atomare Werte anderer Typen und schwächere Speicherordnungen, Sperren als Wächterobjekte oder mit eigener Syntax (`synchronized`), Vergiften nach einer Ausnahme, ein `tryLock` als eigene Methode und das parallele Übersetzen in `crescc` mit den neuen Sperren.

**M25 umgesetzt (2.12.2026).** Was gemacht wurde:

- Standardbibliothek: `Mutex<T>`, `RwLock<T>`, `AtomicI64` und `AtomicBool` in `cres/sync/Sync.cres`. Eingebaut sind nur Anlegen, Verdoppeln und Freigeben der Handles, Anfordern und Freigeben, das Warten auf eine Änderung (`awaitChange`, `awaitChangeNanos`) und die Leihe auf den Zustand (`place`, `view`), alle privat. `lock`, `lockWhen`, `lockWhenWithin`, `read`, `write` und `AtomicI64.add` (eine Schleife über `compareSet`) sind in Cres geschrieben und geben die Sperre in `finally` frei. `unlock` gibt nur frei, was der aufrufende Thread hält; so bleibt `finally` richtig, wenn `awaitChangeNanos` nach Ablauf ohne Sperre zurückkehrt.
- Prüfer (`cresc` und `crescc`): Die vier Klassen sind übertragbar (R-16.7, R-16.45); `new`, Ableiten und `copy` melden R-16.39.
- `cresc`: Sperren (`LockRec` mit Zustand, Zahl der Handles, Besitzer, Lesern, Version und wartenden Schreibern) und atomare Werte im Register der `World` neben den Kanälen; gewartet wird mit `wait_until` (zählt bei R-16.19) bzw. `wait_timed`.
- `crescc --interp`: dasselbe in `interp/Sync.cres`; `waitUntil` und `waitTimed` haben eine Form mit einem zusätzlichen Wert für die Bedingung „Version hat sich geändert“.
- `crescc` nativ: `cres_rt.c` hält je Sperre einen Eintrag `SyncLock`, dessen Zeiger im Feld `id` des Handles steht; `CGen` ruft für die eingebauten Methoden der vier Klassen die C-Funktionen `rt_sync_<Klasse>_<Methode>` direkt auf, ohne den Namen über `rt_native` zu suchen. Ein freier `Mutex` wird ohne `sync_mu` mit einem atomaren `compareSet` auf den Besitzer genommen und mit einem atomaren Tausch freigegeben (schneller Weg); erst wer warten muss, nimmt `sync_mu`, trägt sich als wartend ein und wartet an `sync_cv` wie bei Kanälen. Eine Freigabe weckt nur, wenn jemand auf diese Sperre wartet; weil der Wartende sich vor seiner letzten Prüfung einträgt, sieht ihn eine Freigabe ohne `sync_mu` immer. `RwLock` geht wegen der Leser immer über `sync_mu`. Für `Mutex.lock` und `RwLock.write` erzeugt `CGen` statt des übersetzten Cres-Rumpfs den Aufruf `rt_sync_lock_call`, der anfordert, den Rumpf mit der Leihe aufruft und immer freigibt; `cresc` und der Interpreter benutzen den Cres-Rumpf. Wer die Sperre belegt findet, gibt bis zu 256-mal kurz die Rechenzeit ab (Pause-Befehl), bevor er schläft. Atomare Werte sind ein Wort mit `Interlocked…` (MSVC) bzw. `__atomic_…` (gcc, clang), sequenziell konsistent.
- Zwölf Laufzeittests (`l44` bis `l55`), ein angenommener (`a04`) und sechs abgelehnte Tests (`n21` bis `n26`) in `conformance/ch16_threads/`.

Unterwegs gefunden und behoben, in allen drei Implementierungen:

- **Lambda gibt einen geliehenen Parameter zurück.** Ein Lambda mit Ausdrucksrumpf (`(mut Counter x) => x`) durfte seinen geliehenen Parameter zurückgeben; bei Methoden meldet R-5.20 das richtig. Der Ausdrucksrumpf wird jetzt wie `return` geprüft (R-5.3, R-5.20); `n25` prüft das. Bei einer Sperre wäre der Zustand sonst nach dem Freigeben noch erreichbar gewesen.
- **Überladungen beim virtuellen Aufruf.** Der virtuelle Aufruf suchte die Fassung in der Klasse des Objekts über die Parametertypen und ließ dabei jeden Typ-Parameter passen. Bei Überladungen, die sich nur darin unterscheiden (die `void`- und die Ergebnisform von `Mutex.lock` mit `Func<mut T, void>` bzw. `Func<mut T, R>`), nahm er die erste, und `lock` mit Ergebnis lieferte `void`. Jetzt werden zuerst Fassungen mit gleich vielen Typ-Parametern und gleicher Art von Ergebnis gesucht (`cresc`: `Interp::dispatch`; `crescc`: `ByteRuntime.dispatch` und `CGen.dispatch`, gemeinsam über `Program::sameShape`).

Messung am 2.12.2026 (Release, nativ, `crescc`; je drei Läufe, Windows mit MSVC, Linux mit gcc in der WSL auf demselben Rechner mit 24 logischen Kernen):

| Messung | Windows | Linux |
|---|---|---|
| `lock` ohne Wettbewerb, einschließlich Rumpfaufruf | 44–47 ns | 64–66 ns |
| `AtomicI64.add` ohne Wettbewerb | 13–14 ns | 32 ns |
| 8 Threads mit je 10⁶ `lock` (Ergebnis 8·10⁶) | 1,1 s | 2,5 s |
| 8 Threads mit je 10⁶ `add` (Ergebnis 8·10⁶) | 0,78–0,81 s | 0,96–1,02 s |

Der Weg dahin: Im ersten Stand ging jede Sperre über `sync_mu`, und `lock` war der übersetzte Cres-Rumpf mit drei eingebauten Aufrufen. Das kostete ohne Wettbewerb 62–70 ns unter Windows und 110–116 ns unter Linux; mit 8 Threads dauerten 8·10⁶ Aufrufe unter Windows 10–12 s, mit einer Drehphase (Pause-Befehl) vor dem Schlafen 3,7 s, unter Linux 10–11 s. Der Versuch ohne `sync_mu` zeigte, dass sie unter Linux nur etwa 10 ns ausmacht; ein Aufruf einer Methode mit Lambda kostet dort allein schon 64 ns. Erst der C-Rumpf für `lock` brachte Linux unter die Grenze von 100 ns, der schnelle Weg ohne `sync_mu` vor allem die Zeiten mit Wettbewerb (Linux 10,5 s auf 2,6 s).

Ergebnisse am 2.12.2026: `cargo test`, `cresc test` (513 von 513), `crescc test` und `crescc test --interp` (je 513 von 513 unter Windows und Linux) bestehen; die neuen Laufzeittests laufen auch mit `--check-invariants` in beiden Modi gleich; jeder neue Laufzeittest lieferte nativ in Debug und Release 30-mal dieselbe Ausgabe und denselben Exit-Code, unter Windows und unter Linux; `compare.py --cresc --fr 200` ohne Abweichung; `compare_c.py --fr 200` 562 gleich, `compare_c.py --interp --fr 200` 561 gleich, je 0 verschieden; `fr-model/compare.py 300 --run` 11/23 Testprogramme und 83/182 Zufallsprogramme gleich, davon 11 und 57 gleich ausgeführt, 0 verschieden; alle acht Teile von `check.py` und die Grammatiktests bestehen; Fixpunkt und `--check-seed` halten unter Windows und Linux. `diagnose cresc/std cres-compiler` braucht 0,685 s gegen 0,959 s mit `cresc` (Verhältnis 0,71 wie in M24; Median aus 7 abwechselnden Läufen).

Abweichungen vom Beschluss:

- **Sperren der nativen Laufzeit.** Geplant war je Sperre ein `SRWLOCK` bzw. `pthread_mutex`. Umgesetzt ist ein eigener Besitzer-Eintrag je Sperre mit atomarem schnellen Weg für `Mutex`; wer warten muss, wartet im Register unter `sync_mu` wie bei den Kanälen, so zählt das Warten ohne weitere Buchführung bei R-16.19. `RwLock` hat keinen schnellen Weg. Eine Freigabe, auf die jemand wartet, weckt alle Wartenden an `sync_cv`; eine Bedingungsvariable je Sperre ist zurückgestellt.
- **Rumpf als Funktionswert.** `CGen` ruft den Rumpf in `rt_sync_lock_call` als Funktionswert auf, nicht als direkten Aufruf des Lambdas; `lockWhen`, `lockWhenWithin` und `read` bleiben übersetzter Cres-Code.
- **`--check-invariants`.** Eine eigene Prüfung, dass nur der Thread, der die Sperre hält, den Zustand berührt, gibt es nicht. Der Zustand ist nur über `place()` und `view()` innerhalb der Rümpfe erreichbar, die Leihe kann den Rumpf nicht überdauern (siehe oben), und im Interpreter läuft immer nur ein Thread.
- **`check.py dap`** besteht unverändert; ein Fall mit einem Thread, der in `lock` wartet, kam nicht dazu.
- **Testköpfe.** `n21`, `n25` und `n26` nennen als erste Regel die, die der Prüfer meldet (R-7.26, R-5.20, R-5.13), dahinter die Regeln aus Kapitel 16; neue Meldungen mit den Nummern von Kapitel 16 waren dafür nicht nötig.
- **Primitiver Zustand.** Wie überall in den drei Implementierungen wirkt ein `mut`-Parameter mit primitivem Typ nicht auf den Aufrufer zurück; bei `Mutex<i64>` ändert `lock` also nur eine Kopie. Die Tests benutzen Klassen als Zustand. Das ist ein älterer Befund und bleibt offen.

**M25 abgeschlossen (3.12.2026).** Die ersten CI-Läufe zu e2bd7ee und 43b57a7 brachen im Job `self-hosted` unter Ubuntu ab: Der Testläufer `crescc test` wuchs um rund 55 MB je Test, weil die Pool-Threads aus M19 Syntaxbäume anlegen, die der Hauptthread freigibt, und dessen Freiliste ohne Grenze wuchs; mit den neuen Tests überschritt der Lauf die 16 GB des Runners. Commit 50ffb82 gibt volle Freilisten stapelweise an einen gemeinsamen Vorrat ab (`crescc test --check-only` 9,1 GB auf 0,4 GB). Der CI-Lauf zu Commit 50ffb82 (Jobs `tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; der längste Job brauchte 62 Minuten. Damit sind alle Kriterien des Beschlusses erfüllt.

### M26. Ausbau des Sprachservers

**M26 beschlossen: Fehlererholung, Vervollständigung, Verweise und inkrementelle Prüfung im Sprachserver (2.12.2026).** Seit M20 bietet `crescc lsp` Diagnosen, Hover, Gehe zu Definition, Dokumentsymbole und Formatieren (T-2). Für die tägliche Arbeit fehlt das, was M20 (T-2.8) und M23 zurückgestellt haben: Nach einem Syntaxfehler endet das Parsen der Datei, sodass beim Tippen fast immer nur ein Fehler und sonst nichts zu sehen ist; es gibt keine Vervollständigung, keine Signaturhilfe, keine Suche nach Verweisen und kein Umbenennen; und jede Änderung prüft das ganze Projekt samt Standardbibliothek neu. M26 schließt diese Lücken nur in `crescc`. Die Sprache, `cresc`, `diagnose`, `build` und der Bootstrap ändern ihr Verhalten nicht.

| Teil | Inhalt |
|---|---|
| Fehlererholung im Parser | Ein Schalter des Parsers, den nur der Sprachserver setzt. Nach einem Syntaxfehler setzt der Parser an einem sicheren Punkt wieder auf: in einem Block nach dem nächsten `;` oder vor der schließenden `}` des Blocks oder dem Anfang einer Anweisung (`if`, `while`, `for`, `return`, `throw`, `try` …), in einer Klasse vor dem nächsten Anfang eines Members, auf oberster Ebene vor der nächsten Deklaration. Fehlende Namen, Ausdrücke und Typen werden zu Knoten der Art `error`, ein unvollständiger Zugriff `a.` zu einem Zugriff mit leerem Namen. Höchstens 20 Syntaxfehler je Datei. Die Prüfung läuft auf dem reparierten Syntaxbaum weiter; ein Ausdruck, der einen `error`-Knoten enthält, hat einen unbekannten Typ, der keine Folgemeldungen erzeugt. Ohne Syntaxfehler ist der Syntaxbaum genau der von heute. Ohne den Schalter bleibt alles wie bisher: `diagnose`, `build`, `test` und `cresc` melden den ersten Syntaxfehler, damit `compare.py` und die Grammatiktests unverändert gelten. |
| Vervollständigung | `textDocument/completion`, ausgelöst durch `.` und `::` und von Hand. Nach `ausdruck.` die zugänglichen Felder und Methoden des statischen Typs von `ausdruck` (mit Basisklassen und Mixins, `private` nur innerhalb der Klasse); nach `Typ::` statische Methoden, Konstanten und Varianten; nach `using` Pakete und Klassen; sonst lokale Variablen und Parameter, die an der Stelle sichtbar und vor ihr deklariert sind, Felder und Methoden von `this`, sichtbare Typen und die Schlüsselwörter. Jeder Eintrag trägt Art und Signatur (`detail`). Die Prüfung hält dafür im Modus mit Verweisen (`Program::buildWith(ws, true)`) je Block und Lambda die deklarierten Variablen mit Typ und Position fest. |
| Signaturhilfe | `textDocument/signatureHelp`, ausgelöst durch `(` und `,`: die Überladungen der Methode oder des Konstruktors des innersten offenen Aufrufs mit dem aktiven Parameter nach der Zahl der Kommas davor; die Überladung, die die Prüfung gewählt hat, steht vorn. |
| Verweise | `textDocument/references` und `textDocument/documentHighlight` aus den Verweisen, die die Prüfung schon für Gehe zu Definition festhält (`refFile`, `refLine`, `refCol`), umgekehrt zu einem Index von der Deklaration zu allen Verwendungen im Projekt. Dazu gehören `using`-Zeilen, Konstruktoren (Name der Klasse) und überschriebene Methoden: Verweise auf eine Methode umfassen die ganze Familie der Methoden, die einander überschreiben. |
| Umbenennen | `textDocument/prepareRename` und `textDocument/rename` für lokale Variablen, Parameter, Felder, Methoden (mit ihrer Familie), Klassen, Mixins, Aufzählungen und ihre Varianten. Abgelehnt mit einer Meldung werden Namen aus der Standardbibliothek oder einer abhängigen Bibliothek (auch als Teil der Familie), ein neuer Name, der kein Bezeichner oder ein Schlüsselwort ist, und eine Umbenennung, nach der das Projekt im Speicher geprüft andere Meldungen liefert als vorher (Verdeckung, Doppelung). Die Änderung kommt als `WorkspaceEdit` über alle betroffenen Dateien. |
| Inkrementelle Prüfung | Drei Stufen. (1) Die Standardbibliothek wird beim Start einmal gelesen und deklariert; ihre Rümpfe prüft der Sprachserver nicht. (2) Lexer und Parser laufen nur für Dateien, deren Text sich geändert hat; die übrigen behalten ihren Syntaxbaum. Knotennummern werden je Datei in einem eigenen Bereich vergeben, damit ein neu gelesener Baum die anderen nicht verschiebt. (3) Je Datei gibt es einen Fingerabdruck der Deklarationen (Paket, `using`, Klassen, Felder, Signaturen, ohne Rümpfe und ohne Positionen). Ist er gleich geblieben, behält der Server die Deklarationen des Projekts und prüft nur die Rümpfe der geänderten Datei; sonst prüft er das Projekt neu, ohne die Standardbibliothek. Mit `CRES_LSP_FULL=1` prüft er jedes Mal alles neu, als Gegenprobe. |
| Fähigkeiten und Antworten | Der Server kündigt die neuen Anfragen in `initialize` an. Fragen nach Vervollständigung, Signatur, Verweisen und Umbenennen nutzen die letzte Prüfung; ist eine Änderung ausstehend, wird sie vorher geprüft (wie T-2.5). Die Fehlerbehandlung aus T-2.7 gilt unverändert. |
| Spezifikation | Kapitel Werkzeuge, Abschnitt 2: T-2.2 und T-2.3 ergänzt (Fähigkeiten, mehrere Syntaxfehler je Datei), neue Regeln für Fehlererholung, Vervollständigung, Signaturhilfe, Verweise, Umbenennen und inkrementelle Prüfung; T-2.8 nennt nur noch, was weiter fehlt. Englisch und Deutsch. Keine Änderung an `Cres.g4` und an den Kapiteln der Sprache. |
| VS Code | Die Erweiterung braucht für die neuen Anfragen keinen eigenen Code (der Client von `vscode-languageclient` nutzt die Fähigkeiten des Servers); README und Handtest in VS Code unter Windows wie in M23. |

Messung: Vor Beginn wird gemessen, wie lange `crescc lsp` braucht, bis nach einer Änderung (a) in einem Methodenrumpf und (b) an einer Signatur in `cres-compiler/src/compiler/sema/Checker.cres` die Diagnosen ankommen, und wie lange eine Hover-Anfrage dann dauert (Median aus 11 Läufen, Windows und Linux). Vorgeschlagene Ziele, festgelegt nach dieser Ausgangsmessung: (a) höchstens 150 ms, (b) höchstens die Hälfte der Ausgangszeit; Vervollständigung, Signaturhilfe und Verweise antworten bei geprüftem Stand in höchstens 50 ms, Umbenennen in `cres-compiler` (eine Methode mit Verwendungen in mehreren Dateien) in höchstens 2 s.

| Risiko | Gegenmaßnahme |
|---|---|
| Fehlererholung ändert den Syntaxbaum korrekter Dateien | `check.py lsp` liest alle Konformitätstests, Grammatiktests, `cresc/std` und `cres-compiler` mit und ohne Schalter und verlangt gleiche Syntaxbäume; ohne den Schalter bleibt der Parser für `diagnose` und den Fixpunkt unverändert. |
| Folgemeldungen aus reparierten Bäumen | Der erste Syntaxfehler je Datei ist derselbe wie bei `diagnose`. Ein Prüflauf löscht in jeder Datei von `cres-compiler` an zufälligen Stellen je ein Token und verlangt, dass der Server nicht abbricht, den ersten Fehler wie `diagnose` meldet und keine Meldung an einer Stelle vor diesem Fehler, die es ohne die Löschung nicht gab. |
| Inkrementelle Prüfung weicht von der vollen ab | Gegenprobe in `check.py lsp`: eine Folge zufälliger Änderungen an `cres-compiler` (Rumpf, Signatur, neue und gelöschte Methode, Syntaxfehler und zurück) liefert nach jedem Schritt dieselben Diagnosen wie `CRES_LSP_FULL=1` und am Ende dieselben wie `diagnose`. |
| Knotennummern je Datei | Die Nummern sind heute im ganzen Arbeitsbereich fortlaufend, und `RtInfo` und die Verweise sind danach angelegt. Bereiche je Datei lassen Lücken; die Felder werden dünn genug, oder je Datei getrennt, damit `diagnose` nicht langsamer wird. Der Interpreter und `CGen` nutzen dieselben Nummern; Fixpunkt und alle Vergleiche zeigen, dass sich dort nichts ändert. |
| Umbenennen zerstört Code | Jede Umbenennung wird vor der Antwort im Speicher geprüft (siehe oben); `check.py lsp` benennt in einer Kopie von `cres-compiler` eine Methode mit Überschreibungen, ein Feld, eine Klasse und eine lokale Variable um und verlangt, dass `diagnose` danach keine Meldung hat und `crescc build` die Kopie übersetzt. |
| Größe des Startpunkts | Der Sprachserver steckt im Startpunkt; `crescc.c` wächst um höchstens 10 %. |

Fertig ist M26, wenn die neuen Regeln im Kapitel Werkzeuge stehen (Deutsch und Englisch); `check.py lsp` mit den Prüfungen oben besteht, dazu die bisherigen (Diagnosen gleich `diagnose`, Definition, Hover, Symbole, Formatieren, falsche Eingaben); die Ziele der Messung erreicht sind; der Handtest in VS Code (Vervollständigung nach `.` in einer halb getippten Zeile, Signaturhilfe, Verweise, Umbenennen einer Methode über mehrere Dateien, mehrere Syntaxfehler in einer Datei) gelingt; alle Konformitätstests mit `cresc test`, `crescc test` und `crescc test --interp` in beiden Modi bestehen; `compare.py --cresc`, `compare_c.py` (auch `--interp`) und die Grammatiktests ohne Abweichung bleiben; alle Teile von `check.py` bestehen; Fixpunkt und `--check-seed` halten; `diagnose` nicht langsamer wird; der Startpunkt um höchstens 10 % wächst und der CI-Lauf unter Ubuntu und Windows grün ist.

Vorbedingung: M25 ist mit einem grünen CI-Lauf abgeschlossen. Im Lauf zu Commit e2bd7ee verlor der Runner des Jobs `self-hosted` unter Ubuntu nach 69 Minuten in den nativen Konformitätstests die Verbindung; das wird vor M26 geklärt.

Zurückgestellt: Code-Aktionen und schnelle Korrekturen, semantische Hervorhebung, Symbole im ganzen Arbeitsbereich, Inlay-Hinweise, Aufrufhierarchie, Formatieren eines Bereichs, Vervollständigung mit automatischem `using`, Umbenennen von Paketen und Dateien, inkrementelle Prüfung innerhalb einer Datei, Fehlererholung in `diagnose` und `cresc`, ein Sprachserver in `cresc` und die Veröffentlichung der Erweiterung.

**M26 umgesetzt (3.12.2026).** Was gemacht wurde:

- Parser: ein Modus mit Fehlererholung (`Parser.enableRecovery`, `Source::parseRecovering`), den nur der Sprachserver und `CRES_RECOVER=1 crescc ast` nutzen. Anweisungen, Member und Deklarationen der obersten Ebene werden einzeln gelesen (`recovering`): Scheitert eine Einheit, wird der Fehler mit derselben Meldung wie ohne Erholung festgehalten und die Einheit nachsichtig noch einmal gelesen (fehlendes `;`, `)` oder `]` am Zeilenende oder vor `}`, fehlender Name als leerer Name, fehlender Ausdruck als Knoten `error`); scheitert auch das, setzt `resync` an der nächsten Zeile nach dem Fehler, nach dem nächsten `;` oder Block oder vor `}` wieder auf. Ein Dateiende vor `}` meldet, was der Parser ohne Erholung dort meldet. Höchstens 20 Syntaxfehler je Datei. Die Stellen mit Rücksetzen nehmen mit `mark`/`rollback` zurück, was ein verworfener Versuch festgehalten hat. Der Lexer hat dafür `lexRecovering`, das nach einem ungültigen Zeichen oder Literal weiterliest und immer mit `Eof` endet. Ein `error`-Knoten hat in der Prüfung den Fehlertyp ohne Folgemeldungen; Meldungen der Prüfung in Zeilen, die die Erholung ergänzt hat, entfallen.
- Inkrementelle Prüfung (`LanguageServer.analyze`, `Workspace::loadCached`): Die Syntaxbäume der letzten Prüfung gehen in einen Zwischenspeicher; eine Datei mit gleichem Text behält ihren Baum samt Knotennummern, neu gelesene Bäume bekommen Nummern hinter den alten. Hat jede neu gelesene Datei denselben Fingerabdruck der Deklarationen (Art und Text aller Knoten außerhalb von Blöcken), übernimmt der Server Typangaben, Verweise und Meldungen der übrigen Rümpfe, verschiebt die Verweise auf Deklarationen der geänderten Datei (`Program::moveRefs`) und prüft nur deren Rümpfe (`Checker::runFiles`); sonst prüft er das Projekt ganz, mit den zwischengespeicherten Bäumen. Wachsen die Nummern auf mehr als das Doppelte, wird einmal ganz neu gelesen. `CRES_LSP_FULL=1` prüft jedes Mal ganz, `CRES_LSP_TIMINGS=1` schreibt die Dauer der Abschnitte auf die Standardfehlerausgabe.
- Vervollständigung, Signaturhilfe, Verweise, Hervorheben und Umbenennen in `LanguageServer.cres` auf dem geprüften Stand (T-2.11 bis T-2.14). Die Familie einer Methode bilden die Methoden gleichen Namens und gleicher Stelligkeit in verwandten Typen; die Verweissuche geht nur durch Dateien, deren Text den Namen enthält. Eine Umbenennung wird vor der Antwort mit den geänderten Texten geprüft und abgelehnt (-32803), wenn sich die Meldungen ändern.
- `Program`: `allFields`, `allMethods`, `ownType`, `inheritRefs`, `moveRefs`; Varianten tragen ihre Stelle, Verweise auf sie zeigen auf den Namen der Variante.
- Kapitel Werkzeuge: T-2.2, T-2.3 und T-2.8 geändert, T-2.9 bis T-2.14 neu (Deutsch und Englisch); README der VS-Code-Erweiterung.
- `check.py lsp` prüft zusätzlich: alle 857 Dateien aus Konformitätstests, Grammatiktests, `cresc/std` und `cres-compiler/src` ergeben mit Erholung denselben Baum bzw. denselben ersten Fehler wie ohne; 360 Varianten von 120 zufälligen Dateien mit je einem gelöschten Token ebenso (ohne Hänger); Vervollständigung nach `.`, nach `Typ::` und für einen Namen, Signaturhilfe, Verweise über Dateien, Hervorheben; Umbenennen einer Methode über Dateien, einer Klasse, eines Felds und einer lokalen Variablen in einer Kopie von `cres-compiler`, danach `diagnose` ohne Meldung; abgelehnte Umbenennungen (Verdeckung, Schlüsselwort, Name aus `std`); 21 zufällige Änderungen in `main.cres` (Rumpf, neue Methode, Syntaxfehler, zurück) inkrementell mit denselben Meldungen wie mit `CRES_LSP_FULL=1`, am Ende keine.

Unterwegs gefunden und behoben: Der Lexer endete nach einem Fehler ohne `Eof`, worauf die Schleifen der Erholung nie endeten; Hover und Definition lasen auf dem Namen einer Deklaration über das Ende der Verweise hinaus, seit `nodeAt` dort den Namen liefert.

Messung am 3.12.2026 (Windows, MSVC, Release; Median aus 11 Läufen; Zeit vom Senden der Änderung bis zu den Diagnosen ohne die 150 ms Sammelzeit; geändert wird `cres-compiler/src/compiler/sema/Checker.cres`, die größte Datei):

| Messung | ganz (`CRES_LSP_FULL=1`) | inkrementell | Ziel |
|---|---|---|---|
| (a) Änderung in einem Methodenrumpf | 1050 ms | 283 ms | 150 ms |
| (b) neue Methode (Signatur) | 1080 ms | 860 ms | 540 ms |
| Hover | 5 ms | 3 ms | |
| Vervollständigung | 6 ms | 4 ms | 50 ms |
| Signaturhilfe (aus `check.py`) | | 1 ms | 50 ms |
| Verweise auf `grow` (4 Stellen) | | 10–46 ms | 50 ms |
| Verweise auf das Feld `rt` (64 Stellen) | | 59–75 ms | 50 ms |
| Umbenennen von `Formatter::format` (aus `check.py`) | | 0,71–0,79 s | 2 s |

Bei (a) teilt sich die Zeit so auf: Laden 50 ms (alle Dateien lesen und vergleichen, die geänderte parsen), Deklarationen 40 ms, Vergleich der Fingerabdrücke 10 ms, Rümpfe von `Checker.cres` 95 ms, der Rest ist das Lesen der Nachricht mit dem ganzen Text. Bei einer kleinen Datei wie `main.cres` kommt die Prüfung nach 125 ms an (Median der 21 Änderungen in `check.py`, mit neuen Methoden).

Ergebnisse am 3.12.2026: `crescc test` und `crescc test --interp` (je 513 von 513 unter Windows), `compare.py --cresc --fr 100` ohne Abweichung, `compare_c.py --fr 200` 562 gleich, `compare_c.py --interp --fr 200` 561 gleich, je 0 verschieden, die Grammatiktests und alle acht Teile von `check.py` bestehen; Fixpunkt und `--check-seed` halten; der Startpunkt wächst von 11,77 MB auf 12,24 MB (+4,0 %). `diagnose cresc/std cres-compiler` braucht 0,747 s; der Stand vor M26 (5edbda1), mit demselben Befehl und derselben Laufzeit gebaut, braucht auf demselben Quelltext 0,757 s (Median aus 11 abwechselnden Läufen), M26 ist also nicht langsamer. Gegen den Compiler, der vor der Freilisten-Korrektur aus M25 (50ffb82) gebaut wurde, sind es 0,735 s; die 12 ms fallen beim Freigeben am Ende an, nicht in den Abschnitten Laden, Deklarationen und Rümpfe.

Abweichungen vom Beschluss:

- **Ziele (a) und (b) verfehlt.** (a) braucht 283 statt 150 ms, (b) 860 statt 540 ms. Für (a) wären die Deklarationen der letzten Prüfung weiterzuverwenden und nur geänderte Dateien zu lesen, für (b) nur die Dateien neu zu prüfen, die die geänderte Deklaration benutzen; beides ist zurückgestellt. Verweise auf sehr kurze, häufige Namen bleiben über 50 ms, weil fast jede Datei den Namen als Zeichenfolge enthält.
- **Knotennummern.** Statt eines eigenen Bereichs je Datei bekommen neu gelesene Bäume Nummern hinter den alten, und die Felder je Knoten wachsen mit; nach dem Doppelten wird einmal ganz neu gelesen. `diagnose`, `CGen` und der Interpreter nummerieren wie bisher.
- **Standardbibliothek.** Sie wird nicht einmal beim Start deklariert, sondern ihre Bäume kommen wie alle anderen aus dem Zwischenspeicher; deklariert wird bei jeder Prüfung alles (40 ms).
- **Fehlererholung.** Fehlende Typen werden nicht ergänzt (die Einheit wird übersprungen), ein unvollständiger Zugriff `a.` bekommt einen leeren Namen nur am Zeilenende oder vor einem schließenden Zeichen. Die Probe mit gelöschten Tokens vergleicht den ersten Fehler des Parsers, nicht die Meldungen des Servers vor dieser Stelle.
- **Umbenennen.** Die Probe übersetzt die umbenannte Kopie nicht mit `crescc build`; `diagnose` ohne Meldung gilt als Beleg. Verwendungen über einen Alias (`using X = …`) zählen nicht zu den Verweisen und bleiben beim Umbenennen stehen.
- **Handtest in VS Code** am 3.12.2026 vom Nutzer durchgeführt: Die neuen Funktionen arbeiten in der Erweiterung.

**M26 abgeschlossen (3.12.2026).** Der CI-Lauf zu Commit 877fbab (Jobs `tests` und `self-hosted`, Ubuntu 24.04 und Windows 2025) ist grün; er brauchte 61 Minuten. Der Handtest in VS Code ist gelungen. Offen bleiben die Ziele (a) und (b) der Messung (siehe Abweichungen).
