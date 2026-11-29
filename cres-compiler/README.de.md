# cres-compiler – der Cres-Compiler in Cres

[English](README.md)

Meilenstein M6 (siehe „Cres Implementierungsplan“): Der Compiler wird Schritt für Schritt in Cres geschrieben, mit der ersten Implementierung `cresc` ausgeführt und mit ihr verglichen, bis er sich selbst übersetzt.

Stand 22.11.2026: die ganze Prüfung (Lexer, Präprozessor, Parser, Projekte, Deklarationen, Rümpfe mit Flussanalyse) und ein Codegenerator nach C (`c`).

## Inhalt

| Pfad | Zweck |
|---|---|
| `cres.yaml` | Projekt `crescc` (ausführbar) |
| `src/compiler/lexer/` | Token-Arten, Tokens und Lexer, gleichwertig zu `cresc/crates/cres-syntax/src/lexer.rs` |
| `src/compiler/pre/` | bedingte Kompilierung (R-11.23 bis R-11.25), gleichwertig zu `preprocess.rs` |
| `src/compiler/syntax/Node.cres` | Knoten des Syntaxbaums (Art, Text, Position, Kinder) und seine Textform |
| `src/compiler/syntax/Parser.cres` | Parser (rekursiver Abstieg, Vorrangparser, Rücksetzen über eine Exception), gleichwertig zu `parser.rs`, mit der Prüfung der Ausdrucksanweisungen (R-8.12) |
| `src/compiler/syntax/Source.cres` | eine Quelldatei lesen (Präprozessor, Lexer, Parser, R-8.12); der erste Fehler als `SyntaxError` |
| `src/compiler/project/Yaml.cres` | der YAML-Teil aus R-11.13, gleichwertig zu `yaml.rs` |
| `src/compiler/project/Project.cres` | Projekte, Quellordner, lokale Abhängigkeiten, Standardbibliothek (R-11.13, R-11.15 bis R-11.17), gleichwertig zu `project.rs` |
| `src/compiler/sema/Ty.cres` | semantische Typen (unveränderlich, als `shared Ty` geteilt), gleichwertig zu `ty.rs` |
| `src/compiler/sema/Defs.cres` | Deklarationstabellen: Typen, Felder, Methoden, Konstruktoren, Varianten |
| `src/compiler/sema/Program.cres` | Deklarationsphase: Typen sammeln, Namen auflösen, Membertabellen, Constraints, Regeln auf Ebene von Dateien und Klassen; gleichwertig zu `Program::build` in `defs.rs` |
| `src/compiler/sema/Flow.cres` | Zustand der Flussanalyse: Verengung, Initialisierung, Moves, Orte und Loans; gleichwertig zu `flow.rs` |
| `src/compiler/sema/Checker.cres` | Prüfung der Rümpfe: Anweisungen, Ausdrücke, Aufrufe, Lambdas, Eingebautes, Flussanalyse; gleichwertig zu `body.rs`, dazu die Angaben für die Ausführung |
| `src/compiler/sema/Rt.cres` | Angaben für die Ausführung je Knoten (wie `rt.rs`): Typen, Zieltypen, Moves, Aufrufziele, Erfassungen der Lambdas, Basiskonstruktoren, Typen der Deklarationen |
| `src/compiler/gen/CGen.cres` | Codegenerator nach C: setzt die Auswertung des Debug-Interpreters von `cresc` (`cres-interp`) Stelle für Stelle in C um |
| `runtime/cres_rt.h`, `runtime/cres_rt.c` | Laufzeit für den erzeugten Code (C17, MSVC und gcc): Werte mit Besitzform wie `value.rs`, Freigabe, Exceptions und Programmfehler, Zahlen beider Modi, Strings, Vektoren, eingebaute Teile der Standardbibliothek |
| `src/compiler/tools/` | `crescc fmt` (`Formatter.cres`) und der Sprachserver `crescc lsp` (`LanguageServer.cres`), siehe [Cres Werkzeuge](../Cres%20Tools.de.md) |
| `src/main.cres` | Befehle `tokens`, `pre`, `ast`, `project`, `defs`, `diagnose`, `c`, `build`, `run`, `test`, `fmt`, `lsp` und die Befehle für das Verzeichnis |
| `compare.py` | Vergleich mit `cresc` |
| `compare_c.py`, `tests_c/` | Vergleich der übersetzten Programme mit `cresc run` |

Der Syntaxbaum ist einheitlich aufgebaut statt mit einer Klasse je Knotenart. Seine Textform (ein Knoten je Zeile mit Art, Text und Position) erzeugt auf der Rust-Seite `cresc/crates/cres-syntax/src/dump.rs` aus dem AST von `cresc`.

## Ausführen

```
cd ../cresc
cargo run -- run ../cres-compiler -- tokens FILE.cres
cargo run -- run ../cres-compiler -- pre debug,linux FILE.cres
cargo run -- run ../cres-compiler -- ast debug,linux FILE.cres
cargo run -- run ../cres-compiler -- project [--release] STD PATH
cargo run -- run ../cres-compiler -- defs STD PATH
cargo run -- run ../cres-compiler -- diagnose [--timings] STD PATH
cargo run -- run ../cres-compiler -- c [--release] STD PATH OUTPUT.c
cargo run -- tokens FILE.cres          # dieselben Ausgaben von cresc
cargo run -- pre debug,linux FILE.cres
cargo run -- ast debug,linux FILE.cres
cargo run -- project [--release] std PFAD
cargo run -- defs std PFAD
cargo run -- diagnose std PFAD
```

## Vergleich

`crescc diagnose --timings STD PATH` gibt die Dauer von Projektladen, Deklarationsprüfung und Rumpfprüfung in drei Zeilen auf der Fehlerausgabe aus. Die Werte sind ganze Millisekunden. Sortierung und Ausgabe der Diagnosen liegen außerhalb der Messung. Ohne `--timings` erscheinen nur die regulären Diagnosen.

`crescc project --help` und `crescc tokens --help` zeigen die jeweilige Hilfe auf der Standardausgabe (Exit-Code 0). Bei fehlenden oder überzähligen Argumenten und unbekannten Optionen erscheinen Meldung und Aufruf auf der Fehlerausgabe (Exit-Code 2). Mit `crescc tokens -- -beispiel.cres` lassen sich auch Dateinamen mit führendem Minus übergeben.

`project` zeigt Haupt- und Quelldateien relativ zum Verzeichnis ihres jeweiligen Projekts an. Dateipositionen in Meldungen von `project`, `defs` und `diagnose` beziehen sich auf das Eingabeprojekt, bei Einzeldateien auf deren Verzeichnis. Für Dateien außerhalb dieser Basis erscheint der absolute Pfad.

```
py -X utf8 compare.py                # alle Teile; -v zeigt jeden Fall; tokens|pre|ast|project|lock|defs|diagnose wählt Teile; --fr N: Anzahl der FCres-Zufallsprogramme
```

Eingaben sind alle `.cres`-Dateien des Projekts (Konformitätstests, Grammatiktests einschließlich der negativen Tests und Lesarten, Standardbibliothek, `cres-compiler` selbst) und Grenzfälle je Teil; `pre` und `ast` laufen mit den Symbolsätzen `debug,linux` und `release,windows`. `project` lädt alle Projektverzeichnisse und Einzeldateien der Konformitätstests, `cres-compiler` selbst und 39 Grenzfälle für `cres.yaml` im Debug- und Releasemodus; die Ausgabe nennt Projekte, Dateien mit deklariertem und erwartetem Paket und Typnamen sowie die Meldungen. `defs` läuft über dieselben Eingaben, die Grammatiktests und 17 Grenzfälle für Deklarationsregeln; die Ausgabe nennt alle Typen mit ihren Membern und Signaturen und die Meldungen der Deklarationsphase. `diagnose` vergleicht alle Meldungen der ganzen Prüfung über dieselben Eingaben ohne `cres-compiler` selbst (im Interpreter zu langsam) und über die nach Cres übersetzten FCres-Programme.

Stand 22.11.2026:

| Teil | gleich | verschieden | Gegenprobe |
|---|---|---|---|
| `tokens` | 521 | 0 | ohne `??` in der Satzzeichenliste: 18 Abweichungen |
| `pre` | 1056 | 0 | – |
| `ast` (Baum oder erster Fehler mit Position) | 1036 | 0 | `+`/`-` stärker als `*`: 10 Abweichungen |
| `project` | 592 | 0 | `name:app` ohne Leerzeichen angenommen: 1 Abweichung |
| `defs` | 501 | 0 | `protected` mit dem Rang von `public`: 1 Abweichung |
| `diagnose` | 782 | 0 | R-6.9 statt R-6.8 nach `if`: 1 Abweichung |

Beim Aufbau des Parsers ist ein Fehler im Interpreter aufgefallen und behoben: Ein `own`-Argument, das über `??`, `?:` oder Klammern kam, wurde geliehen statt verschoben (neuer Laufzeittest `ch05_ownership/runtime/l02_own_argument_expression.cres`).

## Codegenerator nach C

`crescc c [--release] STD PATH OUTPUT.c` prüft das Programm einschließlich der Standardbibliothek und erzeugt eine C-Datei; sie wird zusammen mit `runtime/cres_rt.c` übersetzt:

```
cl /std:c17 /O2 /I runtime OUTPUT.c runtime/cres_rt.c /link /STACK:16777216
gcc -std=c17 -O2 -I runtime OUTPUT.c runtime/cres_rt.c -lm -ldl
```

Der Codegenerator folgt dem Debug-Interpreter von `cresc`, der Referenz nach R-12.3: Jeder Ausdruck wird zu C-Code, der dieselben Schritte in derselben Reihenfolge ausführt (`eval`, `eval_store`, `transfer`, `temp`, `convert`, `args`). Ein Wert (`rv`) trägt wie `Value` im Interpreter seine Art und bei Objekten die Besitzform am Verweis; Freigabe, Destruktoren (V-7), Sperren (V-1), Unwinding mit `finally`, Programmfehler, Stacktrace und Exit-Codes (R-12.9) verhalten sich wie dort. Fehler laufen als Status durch die Aufrufe; jede Anweisung und jeder Gültigkeitsbereich hat eine Aufräummarke. Generics werden nicht vervielfältigt; Typargumente stehen wie im Interpreter am Objekt (R-7.26). Der Modus (debug oder release) wird beim Erzeugen gewählt.

Die Angaben, die der Interpreter aus `Program::rt` liest, erhebt `Checker.cres` an denselben Stellen wie `body.rs` (`Rt.cres`); die Knoten des Syntaxbaums sind dafür nummeriert (`Node.id`).

Vergleich: `py -X utf8 compare_c.py [--fr N] [--only-fr] [--gcc] [--exe CRESCC] [--cflags "…"] [PATTERN]` erzeugt, übersetzt (MSVC; mit `--gcc` gcc) und startet jeden Laufzeittest der Konformitätstests und jedes Programm in `tests_c/` in beiden Modi in einem frischen Arbeitsverzeichnis und vergleicht Ausgabe, Fehlerausgabe und Exit-Code mit `cresc run`; mit `--fr N` auch die nach Cres übersetzten FCres-Programme. `--only-fr` beschränkt den Vergleich auf FCres-Programme.

Unicode-Tabellen (`runtime/cres_unicode.h`, `cres_unicode_ign.h`) entstehen mit `runtime/gen_unicode.rs` aus der Standardbibliothek von Rust und mit `gen_unicode_ignorable.py`; damit verhalten sich `char` und Strings wie im Interpreter. Texte von Betriebssystemfehlern in `IOException` kommen aus der C-Bibliothek (nach V-13.12 nicht festgelegt). Pfade und Kommandozeilenargumente sind UTF-8; unter Windows gehen Dateizugriffe über die `wchar_t`-Fassungen.

Mit `--exe` erzeugt ein übersetzter `crescc` den C-Code statt des Interpreters; `--cflags "-DCRES_NATCHECK"` übersetzt so, dass jeder native Lesezugriff des Generators (M7) die Art des Werts prüft.

Native Grundwerte (M7): Reine Ausdrücke über `i8`–`i64`, `char` und `bool` ohne Aufrufe wertet der Generator direkt in C als `int64_t` aus; der schnelle Fall steht in `cres_rt.h` (`rn_…`), alle anderen Fälle gehen über die rv-Pfade wie im Interpreter. Lokale Variablen und Parameter dieser Typen sind C-Variablen (`int64_t x…`), außer ein Lambda erfasst sie oder `take`/`replace` bzw. eine Tupelzuweisung braucht sie als Ort. Kleine Blöcke verwaltet die Laufzeit selbst (Freilisten je Größenklasse, `xmalloc`/`xfree`).

Umgebungsvariablen der Laufzeit: `CRES_NOFREE=1` gibt keinen Speicher frei (zum Eingrenzen von Fehlern bei der Freigabe); `CRES_PROFILE=DATEI` schreibt jede Millisekunde den Befehlszähler und bis zu sieben Aufrufer als Adressen relativ zum Modul, eine Stichprobe je Zeile (Windows; auflösen mit der Map-Datei des Linkers, `/MAP`); `CRES_MAINTHREAD=1` läuft ohne eigenen Thread mit großem Stack.

Geschwindigkeit (26.11.2026, übersetzter `crescc.exe`, MSVC `/O2`): `diagnose cres-compiler` 0,40 s, Selbstübersetzung 0,62 s (25.11.2026: 1,4 s und 1,7 s; 22.11.2026: 9,2 s und 10,4 s); `cresc diagnose` (Release) 0,47 s. Die einzelnen Schritte stehen im Implementierungsplan, Abschnitt 6.

## Bauen, Ausführen und Testen (M8)

`crescc` baut native Programme selbst; Rust wird dafür nicht gebraucht:

```
crescc build [--release] [-o AUSGABE] PFAD     # prüfen, C erzeugen, mit dem C-Compiler übersetzen
crescc run [--release] PFAD [-- ARGUMENTE]     # in ein temporäres Verzeichnis bauen und ausführen
crescc test [-v] [--check-only] [WURZEL]       # Konformitätstests wie `cresc test`
```

Die Teile stehen in `src/compiler/driver/`: `Toolchain.cres` sucht die Wurzel (das Verzeichnis mit `cresc/std` und `cres-compiler/runtime`: `CRES_HOME`, sonst aufwärts vom Verzeichnis des laufenden `crescc`) und ruft den C-Compiler auf (`CRES_CC`, sonst `cl` unter Windows und `cc` sonst; für `cl` gelten die Schalter von MSVC, sonst die von gcc und clang). `build` ohne `-o` legt das Programm im aktuellen Verzeichnis ab, benannt nach der Datei bzw. dem Projektverzeichnis. `--release` wählt die Cres-Semantik des Releasemodus und übersetzt das C mit `/O2` bzw. `-O2`, sonst mit `/O1` bzw. `-O1`. `run` startet das Programm mit `Process::call`; es erbt die Konsole, und sein Exit-Code wird der von `crescc`.

`ConformanceTest.cres` folgt `cresc/crates/cresc/src/conftest.rs`: Annehmen oder Ablehnen prüft der Compiler im selben Prozess (Debugmodus), mit denselben Regeln für Fehlerzeilen, erwartete Regel und Warnungen. Laufzeittests werden in beiden Modi erzeugt, mit der einmal übersetzten Laufzeit gebunden und in einem frischen, leeren Arbeitsverzeichnis ausgeführt (V-14.3); verglichen werden Ausgabe, Exit-Code und Fehlerausgabe. Die Ausgabe hat dieselbe Form wie die von `cresc test`. Ein ganzer Lauf dauert unter Windows (MSVC) gut 80 s, unter Linux (gcc, WSL) gut 2 Minuten.

Dafür kam die Standardbibliothek um `cres.process` (`Process::run`, `Process::call`), `Env::executablePath` und `Dir::removeAll` hinzu (R-13.43 bis R-13.45).

## Abhängigkeiten aus dem Verzeichnis (M9)

Abhängigkeiten mit `version` kommen aus einem Verzeichnis im Dateisystem (Kapitel 11, Abschnitt 5a): `VERZEICHNIS/besitzer.name/VERSION/` ist ein Bibliotheksprojekt, `VERSION.withdrawn` daneben markiert es als zurückgezogen. Welches Verzeichnis gilt, sagt `registry` in der `cres.yaml` des Programms, sonst `CRES_REGISTRY`.

```
crescc lock [--stdout] PROJEKT                         # wählen und cres.lock schreiben (wie cresc lock)
crescc publish [--registry VERZEICHNIS] PROJEKT        # Bibliothek prüfen, Version prüfen, ins Verzeichnis kopieren
crescc withdraw [--registry VERZEICHNIS] NAME VERSION  # Version als zurückgezogen markieren
```

Die Teile: `src/compiler/project/Registry.cres` (Versionen, Prüfsummen, Form von `cres.lock`; Gegenstück `cresc/crates/cres-sema/src/registry.rs`) und `Workspace.resolve` in `Project.cres` (Auswahl nach Minimal Version Selection, Prüfung gegen `cres.lock`, Laden der gewählten Versionen; Gegenstück `project.rs`). Die Prüfsummen rechnet `cres.hash.Sha256` aus der Standardbibliothek (R-13.46), in Cres geschrieben. `publish` vergleicht die exportierte Schnittstelle mit der Vorversion in der Form von `defs` (exportierte Typen, ihre `public`- und `protected`-Teile, ohne Positionen); entfallene oder geänderte Zeilen verlangen eine neue Hauptversion, neue Zeilen eine neue Nebenversion.

`compare.py` prüft die Auflösung in den Teilen `project` (Projekte mit Version, gewählte Bibliotheken mit Prüfsumme, Meldungen; dazu 38 Grenzfälle für Verzeichnis und `cres.lock`) und `lock` (Text von `lock --stdout`). `.github/scripts/check.py registry` spielt `publish`, `withdraw` und `lock` einmal ganz durch.

## C-Anbindung (M10)

`extern("lib") class` und `extern("lib") handle` (Kapitel 15) prüfen `Program.cres` und `Checker.cres` wie `cresc` (`defs.rs`, `body.rs`); die Projekteinträge `native`, `nativePaths` und `allowNative` stehen in `Project.cres`, die Zeile `native: true` von `cres.lock` in `Registry.cres`.

`CGen.cres` erzeugt je `extern`-Methode einen Wrapper. Er wandelt die Argumente um (Zeichenketten als UTF-8 mit abschließender NUL, `byte[]` als Zeiger und Länge, Handles als ihr C-Zeiger), leert die Ausgabe des Programms (R-15.11), ruft die C-Funktion und wandelt das Ergebnis zurück. Ein Handle-Objekt trägt seinen Zeiger; sein Destruktor ruft die Freigabefunktion genau einmal.

- Debugmodus: das Programm ruft jede Funktion über einen Zeiger, den `rt_native_load` vor `main` aus den Bibliotheken füllt (Suche: `nativePaths` des deklarierenden Projekts, dann des Programms, dann das System). Fehlt eine Bibliothek oder ein Symbol, endet das Programm mit `NativeError` und Exit-Code 2.
- Releasemodus: die C-Datei deklariert je Symbol einen Prototyp und hält alle in der Tabelle `cres_native_symbols`, damit der Linker ein fehlendes Symbol meldet, auch wenn das Programm es nie ruft (R-15.12). `build` bindet die Bibliotheken: MSVC mit `/LIBPATH` und `NAME.lib`, gcc und clang mit `-L`, `-l` und `-Wl,-rpath`. Unter Windows wird die DLL neben das Programm kopiert.

Außerhalb von Windows nutzt die Laufzeit `dlopen`; jedes Programm bindet deshalb `-ldl`. C-Funktionen dürfen nicht mit `rt_` oder `cres_` beginnen; diese Namen gehören der Laufzeit. `crescc test` übersetzt die Testbibliothek `conformance/ch15_c_interop/native/crestest.c` wie `cresc test` (`Toolchain.sharedLib`).

## Threads (M11, M12)

`cres.sync` (Kapitel 16) prüfen `Program.cres` (`transferable`, die Einschränkung `Transferable`) und `Checker.cres` (`syncBody`, `syncRole`, `syncCaptures`) wie `cresc`. Die Methoden von `Thread`, `Task`, `Scope`, `ThreadPool`, `Channel`, `Sender` und `Receiver` sind in die Laufzeit eingebaut (`native_sync` in `cres_rt.c`).

Programme führen ihre Threads parallel auf Threads des Betriebssystems aus (Win32-Threads oder pthreads). Ein Thread des Betriebssystems, dessen Cres-Thread geendet hat, bleibt und führt den nächsten aus (R-16.23): zuerst eine wartende Aufgabe seines Pools oder begrenzten Bereichs, sonst einen, den `sync_start` einem untätigen Thread gibt (`sync_ready`). 40.000 kurze Threads brauchen 0,28 s statt 4,9 s vor M12.

- Threadlokal: laufende Exception, Programmfehler, Rahmen, Zwischenwerte und die Freilisten des Speicherverwalters. Ein Block darf in einem anderen Thread freigegeben werden. Vor jedem Cres-Thread setzt `sync_reset_tls` den threadlokalen Zustand zurück; die Freilisten bleiben beim Thread des Betriebssystems.
- Geteilte Werte sind unveränderlich und gezählt: Strings, Tupel, Enum-Werte mit Daten, Funktionswerte. Ihre Zähler sind atomar, sobald es einen zweiten Thread gibt (`rt_mt`), vorher einfach; Programme ohne Threads zahlen nur für den threadlokalen Zustand.
- Threads (in einem Streuspeicher nach Nummer), Gruppen (Bereiche und Pools) und Kanäle stehen in einem Register mit einer Sperre und einer Bedingung. `join`, `send`, `receive`, das Bereichsende, `ThreadPool.wait` und die Freigabe eines Handles oder Pools warten dort; eine erkannte Verklemmung ist ein `ThreadError` (R-16.19). Eine wartende Aufgabe einer vollen Gruppe zählt nicht als laufend, deshalb wird auch eine Verklemmung über die Warteschlange erkannt (R-16.29).
- Ein Programmfehler trägt sich als erster ein und setzt `rt_cancel`. `rt_enter` (jeder Aufruf) und jeder Schleifendurchlauf sind Abbruchstellen; ein abgebrochener Thread wird abgewickelt wie nach einem eigenen Programmfehler (R-16.6). `main` wartet auf alle Threads, bevor es endet.

C-Funktionen, die aus mehreren Threads gerufen werden, müssen selbst threadfest sein (R-15.16).

## Standardbibliothek Phase B (M13)

`cres.time`, `cres.regex`, `cres.encoding` und die Sichten in `cres.iter` (Standardbibliothek, Abschnitte 20 bis 23) sind Cres-Quelltext in `cresc/std/cres/` und werden geprüft und übersetzt wie jeder andere Code. Eingebaut sind nur die Uhren und der Versatz der lokalen Zeitzone (`cres.time.Clock`: `mono_nanos`, `sys_nanos`, `local_offset` in `cres_rt.c`; der Versatz wird aus den Feldern von `localtime` gerechnet, ohne `tm_gmtoff`) und die Änderungszeit einer Datei (`File.modifiedNanos`, unter Windows aus `GetFileAttributesExW`). `cresc` tut dasselbe in `stdlib.rs` (`mod clock`).

`cres.regex` übersetzt ein Muster in ein Programm aus höchstens 100.000 Anweisungen (`Program.emit`); eine Pike-VM (`Program.run`) führt es über die Skalarwerte des Textes aus und hält ihre Fäden in Vorrangsreihenfolge, das ergibt Leftmost-first-Ergebnisse ohne Zurücksetzen.
`crescc c` übersetzt nur die Dateien der Standardbibliothek, deren Namen im Programm oder in schon übersetzten Dateien vorkommen (`CGen.markLive`); `cres.core` ist immer dabei. Die Laufzeit von `cres.regex` wächst linear mit dem Text: `(a*)*b` auf 80.000 `a` braucht im Releasemodus 89 ms, auf 40.000 halb so lange.

## Zeitgrenzen, Auswahl und Prozesse (M14)

`tryReceive`, `receiveWithin`, `isClosed`, `waitWithin` an `Thread`, `Task` und `ThreadPool`, `Thread::sleep(Duration)` und `Select` sind in `native_sync` eingebaut (`native_sync_more` in `cres_rt.c`). Ein Warten mit Zeitgrenze wartet an der Bedingung des Registers mit Frist und zählt bei der Prüfung auf Verklemmung nicht als Warten (V-16.19); `Select.wait()` ohne Zeitgrenze zählt. `Select` merkt sich die Nummern seiner Kanäle und beginnt jede Suche hinter dem zuletzt gemeldeten Empfänger (V-16.21).

`Process::start`, `Child`, `ProcessWriter` und `ProcessReader` stehen in `native_child`: drei Pipes (unter Windows `CreatePipe` mit nicht vererbbaren Enden des Aufrufers, unter POSIX `pipe` mit `FD_CLOEXEC` und `fork`), gestartet unter einer Sperre, die auch `Process.run` nimmt, damit kein Kindprozess die Pipe-Enden eines anderen erbt. `SIGPIPE` wird ignoriert, Schreiben in eine geschlossene Pipe liefert also `false`. Das erste `wait` schließt die Enden, die niemand genommen hat, und liest die nicht genommenen Ausgaben in einem eigenen Thread bis zum Ende (R-13.64); `waitWithin` fragt regelmäßig nach. `readChunk` hebt ein angefangenes UTF-8-Zeichen für das nächste Stück auf; `readLine` und `readAll` sind Cres-Quelltext. `kill` beendet mit `TerminateProcess` und Exit-Code 137 bzw. `SIGKILL`. Die Freigabe eines `Child` wartet auf sein Ende und beendet es nach einem Programmfehler (R-13.68).

## Netzwerk (M15)

`cres.net` ist Cres-Quelltext über der eingebauten Klasse `Sockets` (`native_net` in `cres_rt.c`): Sockets, Namensauflösung mit `getaddrinfo` sowie Lesen und Schreiben von Bytes mit Frist; Adressen, Ports und Zeitgrenzen sind Cres-Quelltext. Winsock 2 startet beim ersten Gebrauch (unter Windows wird `ws2_32` gebunden: `#pragma comment` für MSVC, `-lws2_32` für gcc), unter POSIX sind es BSD-Sockets. Jedes Warten fragt in Stücken von höchstens 20 ms nach (`poll`, `WSAPoll`; `select` beim Verbinden unter Windows) und ist danach eine Abbruchstelle; ein wartender Thread zählt bei der Prüfung auf Verklemmung als extern (R-13.79). Sockets entstehen unter der Sperre, die auch `Process.start` nimmt, und werden nicht an Kindprozesse vererbt. Eine Verbindung hat einen Puffer für ihr Leseende, deshalb lassen sich Zeilen und Bytes abwechselnd lesen; `send` benutzt `MSG_NOSIGNAL`, eine abgebrochene Verbindung gilt als zu Ende. Die eingebauten Funktionen legen die Objekte selbst an (`rt_std_new`), weil Cres keine Paketsichtbarkeit für Konstruktoren kennt.

## Werkzeuge für Entwickler (M20)

`crescc fmt` formatiert auf den Tokens von `Lexer.lexRaw`, die Kommentare und Präprozessorzeilen behalten; er ändert nur Leerraum und vergleicht die Tokens vorher und nachher. `crescc lsp` prüft nach jeder Änderung das ganze Projekt neu, mit den Texten aus dem Editor (`Workspace.loadEdited`); `Program.buildWith(ws, true)` hält für jeden Namensknoten die Deklaration fest, auf die er verweist (Datei, Position, Text für Hover). `crescc build -g` lässt `CGen` vor jede Anweisung ein `#line` setzen und übersetzt mit `/Od /Zi` oder `-O0 -g`. Die Regeln stehen in [Cres Werkzeuge](../Cres%20Tools.de.md); `python .github/scripts/check.py fmt`, `lsp` und `debug` prüfen sie.

## Bootstrap ohne Rust

`bootstrap/crescc.c` ist der C-Code des Compilers selbst, erzeugt mit `crescc c --release cresc/std cres-compiler bootstrap/crescc.c` (Startpunkt, ohne Zeilenumwandlung eingecheckt). Die Skripte bauen daraus den Compiler:

```
sh cres-compiler/bootstrap/bootstrap.sh [--check-seed]       # gcc oder clang ($CC, sonst cc)
cres-compiler\bootstrap\bootstrap.cmd [--check-seed]          # MSVC, notfalls über vswhere gefunden
```

Stufe 0 ist der übersetzte Startpunkt. Er übersetzt den Compiler aus dem Quelltext (gen1, Stufe 1), Stufe 1 tut es noch einmal (gen2). Fixpunkt heißt: gen1 und gen2 sind Byte für Byte gleich. Mit `--check-seed` muss außerdem gen1 gleich dem Startpunkt sein; das prüft die CI. Nach Änderungen am Compiler oder an der Standardbibliothek den Startpunkt deshalb neu erzeugen:

```
cres-compiler/build/crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c
```

Das Ergebnis ist `cres-compiler/build/crescc` (`crescc.exe`); das Verzeichnis `build/` ist nicht eingecheckt. Der Startpunkt ist auf allen Plattformen derselbe: Unter Windows (MSVC) und Linux (gcc) erzeugt der Compiler aus demselben Quelltext denselben C-Code.
