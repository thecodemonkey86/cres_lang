# cres-compiler – der Cres-Compiler in Cres

[English](README.md)

`crescc` ist der Compiler für Cres, in Cres geschrieben (seit Meilenstein M6, siehe „Cres Implementierungsplan“). Er übersetzt sich selbst; die Rust-Implementierung [`cresc`](../cresc/README.de.md) prüft ihn unabhängig gegen (M23).

Er prüft Programme (Lexer, Präprozessor, Parser, Projekte, Deklarationen, Rümpfe mit Flussanalyse), erzeugt C und baut daraus native Programme. Das Programm `cresi` daneben enthält den Interpreter und den Debugger.

## Inhalt

| Pfad | Zweck |
|---|---|
| `cres.yaml` | Projekt `crescc` (ausführbar): Codeerzeugung, Bauen, Werkzeuge; hängt lokal von `front` ab |
| `front/cres.yaml` | Bibliothek `compiler` (M32): Lexer, bedingte Kompilierung, Parser, Projekte und Prüfung, gemeinsam für `crescc` und `cresi` |
| `interp/cres.yaml`, `interp/src/main.cres` | Projekt `cresi` (ausführbar, `native: true`, M32): Interpreter und Debugger, Befehle `run` und `dap`; hängt lokal von `front` ab |
| `front/src/compiler/lexer/` | Token-Arten, Tokens und Lexer |
| `front/src/compiler/pre/` | bedingte Kompilierung (R-11.23 bis R-11.25) |
| `front/src/compiler/syntax/Node.cres` | Knoten des Syntaxbaums (Art, Text, Position, Kinder) und seine Textform |
| `front/src/compiler/syntax/Parser.cres` | Parser (rekursiver Abstieg, Vorrangparser, Rücksetzen über eine Exception), mit der Prüfung der Ausdrucksanweisungen (R-8.12) |
| `front/src/compiler/syntax/Source.cres` | eine Quelldatei lesen (Präprozessor, Lexer, Parser, R-8.12); der erste Fehler als `SyntaxError` |
| `front/src/compiler/syntax/Desugar.cres`, `FormatSpec.cres`, `Unparen.cres` | Umschreibungen vor der Prüfung: Ketten (R-13.109 ff.), Formatangaben der Interpolation (R-13.115), Gruppierungsklammern (R-8.6) |
| `front/src/compiler/project/Home.cres`, `Diags.cres` | Suche nach der Wurzel (`CRES_HOME`, sonst aufwärts vom Programm) und Ausgabe der Meldungen, gemeinsam für `crescc` und `cresi` |
| `front/src/compiler/project/Yaml.cres` | der YAML-Teil aus R-11.13 |
| `front/src/compiler/project/Project.cres` | Projekte, Quellordner, lokale Abhängigkeiten, Standardbibliothek (R-11.13, R-11.15 bis R-11.17) |
| `front/src/compiler/project/Registry.cres`, `NetRegistry.cres`, `front/src/compiler/http/` | Verzeichnis im Dateisystem und im Netz, `cres.lock` (R-11.26 bis R-11.38), dazu HTTP als eigene Kopie der Bibliothek `creslib.http` |
| `front/src/compiler/sema/Ty.cres` | semantische Typen als Nummern in einer Typtabelle (M27) |
| `front/src/compiler/sema/Defs.cres` | Deklarationstabellen: Typen, Felder, Methoden, Konstruktoren, Varianten |
| `front/src/compiler/sema/Program.cres` | Deklarationsphase: Typen sammeln, Namen auflösen, Membertabellen, Constraints, Regeln auf Ebene von Dateien und Klassen |
| `front/src/compiler/sema/Flow.cres` | Zustand der Flussanalyse: Verengung, Initialisierung, Moves, Orte und Loans |
| `front/src/compiler/sema/AccessPath.cres`, `PlaceRt.cres` | Zugriffspfade für Schreibrecht und Leihen; Entscheidungen über Orte für beide Laufzeiten (M59) |
| `front/src/compiler/sema/Steps.cres`, `StepLog.cres`, `StepCheck.cres` | Ablauf je Ausdruck (Reihenfolge, Festhalten, Sperren, Umwandeln, Zurückschreiben), Vergleich mit dem erzeugten Code und Prüfer der Listen (M66); nur für `crescc steps` und `CRES_STEPS` |
| `front/src/compiler/sema/Checker.cres` | Prüfung der Rümpfe: Anweisungen, Ausdrücke, Aufrufe, Lambdas, Eingebautes, Flussanalyse; dazu die Angaben für die Ausführung |
| `front/src/compiler/sema/Settle.cres`, `Units.cres` | Abgleich der Ketten nach dem Typ (M41); Prüfeinheiten für die Arbeitsthreads (M27) |
| `front/src/compiler/sema/Rt.cres` | Angaben für die Ausführung je Knoten: Typen, Zieltypen, Moves, Aufrufziele, Erfassungen der Lambdas, Basiskonstruktoren, Typen der Deklarationen |
| `src/compiler/gen/` | C-Codegenerator für die Semantik beider Sprachmodi (`CGen.cres`), seine Eingabe, seine Ergebnisse je Einheit und die Aufteilung in Teile (`GenInput.cres`, `GenPiece.cres`, `CText.cres`) |
| `src/compiler/driver/` | Aufruf des C-Compilers, Bau-Cache und Konformitätstests (`Toolchain.cres`, `BuildCache.cres`, `ConformanceTest.cres`) |
| `runtime/cres_rt.h`, `runtime/cres_rt.c` | Laufzeit für den erzeugten Code (C17, MSVC und gcc): Werte mit Besitzform des Interpreters, Freigabe, Exceptions und Programmfehler, Zahlen beider Modi, Strings, Vektoren, eingebaute Teile der Standardbibliothek |
| `src/compiler/tools/` | `crescc fmt` (`Formatter.cres`), der Sprachserver `crescc lsp` (`LanguageServer.cres`, `LspFeatures.cres`) und die Ausgabe des Ablaufs `crescc steps` (`StepList.cres`), siehe [Cres Werkzeuge](../Cres%20Tools.de.md) |
| `src/main.cres` | Befehle `tokens`, `pre`, `ast`, `project`, `defs`, `diagnose`, `steps`, `c`, `build`, `run`, `test`, `fmt`, `lsp`, `dap`, `cache` und die Befehle für das Verzeichnis |
| `interp/src/compiler/interp/` | Register-Maschine des Interpreters (`Vm*.cres`), Objektmodell und Laufzeit (`ByteRuntime.cres`), DAP-Debugger und numerischer Schnellpfad |
| `compare.py` | Vergleicht die Ausgaben von `crescc` mit `cresc` oder mit einem anderen Compiler-Build |
| `compare_c.py`, `tests_c/` | Vergleicht native Programme mit `crescc run --interp` |
| `combos.py`, `fuzz_*.py`, `reduce.py` | Kombinationstests und Zufallsprogramme für alle Umsetzungen (V-14.8, M52, M53, M60); Verkleinern eines Befunds. Die Erwartungen der Tabellen stammen aus den [Referenzmodellen](../fr-model/README.de.md), die von `--transfer` (Übertragbarkeit, M68) aus `fr-model/transfer` und die von `--calls` (Auflösung und Typableitung, M69) aus `fr-model/calls` |
| `mutate_checker.py`, `mutate_codegen.py`, `mutate_batch.py`, `mutants/`, `faults.py`, `faults/` | Mutanten der Prüfer und der Codeerzeuger (alle in einem Bau, `mutants/` enthält die Weiche dafür), Katalog alter Fehler: findet die Testsuite sie? (M55, M58) |
| `samecode.py` | Vergleicht, was zwei Builds von `crescc` aus denselben Eingaben machen |
| `steps.py` | Vergleicht den Code beider Backends mit dem Ablauf je Ausdruck aus `front` (M66) |
| `sequences/` | Programm mit jeder Unterscheidung des Ablaufs und seine Listen in `expected.txt` (Teil `list` von `steps.py`, `--update` schreibt sie neu); jede Änderung darin gegen die Regeln lesen. `main` nimmt den Namen einer Gruppe: `cresi` vergleicht nur, was läuft, also braucht jede neue Methode dort einen Aufruf |

Die Textform des Syntaxbaums zeigt je Knoten Art, Text und Position.

## Ausführen

Die Befehle laufen nach dem Bootstrap aus der Wurzel des Repositorys. Unter Windows heißt die Datei `crescc.exe`.

```sh
cres-compiler/build/crescc tokens FILE.cres
cres-compiler/build/crescc pre debug,linux FILE.cres
cres-compiler/build/crescc ast debug,linux FILE.cres
cres-compiler/build/crescc project [--release] cresc/std PATH
cres-compiler/build/crescc defs cresc/std PATH
cres-compiler/build/crescc diagnose [--timings] cresc/std PATH
cres-compiler/build/crescc steps [--all] [--check] cresc/std PATH
cres-compiler/build/crescc c [--release] cresc/std PATH OUTPUT.c
```

## Vergleich

`crescc diagnose --timings STD PATH` gibt die Dauer von Projektladen, Deklarationsprüfung und Rumpfprüfung in drei Zeilen auf der Fehlerausgabe aus. Die Werte sind ganze Millisekunden. Sortierung und Ausgabe der Diagnosen liegen außerhalb der Messung. Ohne `--timings` erscheinen nur die regulären Diagnosen.

`crescc steps STD PATH` zeigt für jeden Ausdruck, in welcher Reihenfolge seine Teile laufen und was dabei feststehen, gehalten, gesperrt, umgewandelt und zurückgeschrieben wird (M66). Ohne `--all` fehlen die Ausdrücke, die nichts davon brauchen. `--check` prüft die Listen aller Dateien, auch der Bibliotheken, gegen allgemeine Regeln und gibt nur die Zahlen aus. Der erzeugte Code folgt diesen Listen nicht; `steps.py` vergleicht ihn mit ihnen.

`crescc project --help` und `crescc tokens --help` zeigen die jeweilige Hilfe auf der Standardausgabe (Exit-Code 0). Bei fehlenden oder überzähligen Argumenten und unbekannten Optionen erscheinen Meldung und Aufruf auf der Fehlerausgabe (Exit-Code 2). Mit `crescc tokens -- -beispiel.cres` lassen sich auch Dateinamen mit führendem Minus übergeben.

`project` zeigt Haupt- und Quelldateien relativ zum Verzeichnis ihres jeweiligen Projekts an. Dateipositionen in Meldungen von `project`, `defs` und `diagnose` beziehen sich auf das Eingabeprojekt, bei Einzeldateien auf deren Verzeichnis. Für Dateien außerhalb dieser Basis erscheint der absolute Pfad.

Vergleiche Diagnose- und Inspektionsausgaben mit einem früheren `crescc`-Build. `--exe` wählt den aktuellen Build, standardmäßig aus `cres-compiler/build/`. Mit `--fr N` kommen N erzeugte FCres-Programme hinzu.

```sh
python cres-compiler/compare.py --baseline /path/to/previous/crescc project lock diagnose
```

## Codegenerator nach C

`crescc c [--release] STD PATH OUTPUT.c` prüft das Programm einschließlich der Standardbibliothek und erzeugt eine C-Datei; sie wird zusammen mit `runtime/cres_rt.c` übersetzt:

```
cl /std:c17 /utf-8 /O2 /I runtime OUTPUT.c runtime/cres_rt.c /link /STACK:16777216
gcc -std=c17 -O2 -ffp-contract=off -D_POSIX_C_SOURCE=200809L -pthread -I runtime OUTPUT.c runtime/cres_rt.c -lm -ldl
```

Der Codegenerator folgt in beiden Modi der Semantik des Interpreters (R-12.1, R-12.3); der Modus wird beim Erzeugen gewählt. Jeder Ausdruck wird zu C-Code, der dieselben Schritte in derselben Reihenfolge ausführt (`eval`, `eval_store`, `transfer`, `temp`, `convert`, `args`). Ein Wert (`rv`) trägt wie `Val` im Interpreter seine Art und bei Objekten die Besitzform am Verweis; Freigabe, Destruktoren (V-7), Sperren (V-1), Unwinding mit `finally`, Programmfehler, Stacktrace und Exit-Codes (R-12.9) verhalten sich wie dort. Fehler laufen als Status durch die Aufrufe; jede Anweisung und jeder Gültigkeitsbereich hat eine Aufräummarke. Generische Klassen und Methoden haben eine allgemeine Fassung, bei der die Typargumente wie im Interpreter am Objekt stehen (R-7.26); für die Belegungen, die ein Programm benutzt, entstehen dazu Fassungen mit nativer Signatur (M34).

`Checker.cres` speichert die Angaben für die Ausführung in `Program::rt` unter der jeweiligen `Node.id`.

Vergleich: `python cres-compiler/compare_c.py [--fr N] [--only-fr] [--gcc] [--exe CRESCC] [--cflags "…"] [PATTERN]` erzeugt, übersetzt (MSVC; mit `--gcc` gcc) und startet jeden Laufzeittest der Konformitätstests und jedes Programm in `tests_c/` in beiden Modi in einem frischen Arbeitsverzeichnis und vergleicht Ausgabe, Fehlerausgabe und Exit-Code mit `crescc run --interp`; mit `--fr N` auch die nach Cres übersetzten FCres-Programme. `--only-fr` beschränkt den Vergleich auf FCres-Programme.

`runtime/gen_unicode.js` schreibt die Unicode-Tabellen beider Implementierungen (`runtime/cres_unicode.h`, `cres_unicode_ign.h` und `unicode_tables.rs` in `cresc/crates/cres-interp/src`) aus den Daten von Node.js und verlangt dafür eine Fassung mit genau Unicode 16.0 (R-13.12), zum Beispiel Node.js 23.5; `--check` vergleicht sie nur. Texte von Betriebssystemfehlern in `IOException` kommen aus der C-Bibliothek (nach V-13.12 nicht festgelegt). Pfade und Kommandozeilenargumente sind UTF-8; unter Windows gehen Dateizugriffe über die `wchar_t`-Fassungen.

Mit `--exe` lässt sich der Compiler-Build auswählen. Bei `--cflags "-DCRES_NATCHECK"` prüft die Laufzeit die Art des Werts bei jedem erzeugten nativen Lesezugriff. Mit `--nocompact` behält der C-Code jedes Feld eines Objekts als Wert mit Marke (`CRES_GEN_NOCOMPACT=1`); sonst liegen Felder eines nativen Grundtyps roh vor dem Objektkopf, und `for` über eine Klasse mit `Iterable` ruft die Cursor-Methoden in ihrer nativen Fassung (M48).

Native Grundwerte (M7): Reine Ausdrücke über `i8`–`i64`, `char` und `bool` ohne Aufrufe wertet der Generator direkt in C als `int64_t` aus; der schnelle Fall steht in `cres_rt.h` (`rn_…`), alle anderen Fälle gehen über die rv-Pfade wie im Interpreter. Lokale Variablen und Parameter dieser Typen sind C-Variablen (`int64_t x…`), außer ein Lambda erfasst sie oder `take`/`replace` bzw. eine Tupelzuweisung braucht sie als Ort. Kleine Blöcke verwaltet die Laufzeit selbst (Freilisten je Größenklasse, `xmalloc`/`xfree`).

Umgebungsvariablen der Laufzeit: `CRES_NOFREE=1` gibt keinen Speicher frei (zum Eingrenzen von Fehlern bei der Freigabe); `CRES_PROFILE=DATEI` schreibt jede Millisekunde den Befehlszähler und bis zu sieben Aufrufer als Adressen relativ zum Modul, eine Stichprobe je Zeile (Windows; auflösen mit der Map-Datei des Linkers, `/MAP`); `CRES_MAINTHREAD=1` läuft ohne eigenen Thread mit großem Stack. Alle Umgebungsvariablen stehen in [Cres Werkzeuge](../Cres%20Tools.de.md), Abschnitt 9.

Geschwindigkeit (26.11.2026, übersetzter `crescc.exe`, MSVC `/O2`): `diagnose cres-compiler` 0,40 s, Selbstübersetzung 0,62 s (25.11.2026: 1,4 s und 1,7 s; 22.11.2026: 9,2 s und 10,4 s); `cresc diagnose` (Release) 0,47 s. Die einzelnen Schritte und spätere Messungen stehen im Implementierungsplan.

## Bauen, Ausführen und Testen (M8)

`crescc` baut native Programme mit der C-Werkzeugkette.

```
crescc build [--release] [-o AUSGABE] PFAD     # prüfen, C erzeugen, mit dem C-Compiler übersetzen
crescc run [--release] PFAD [-- ARGUMENTE]     # in ein temporäres Verzeichnis bauen und ausführen
crescc test [-v] [--check-only] [--interp] [-j N] [WURZEL]  # die Konformitätstests ausführen
```

Die Teile stehen in `src/compiler/driver/`: `Toolchain.cres` sucht die Wurzel (das Verzeichnis mit `cresc/std` und `cres-compiler/runtime`: `CRES_HOME`, sonst aufwärts vom Verzeichnis des laufenden `crescc`) und ruft den C-Compiler auf (`CRES_CC`, sonst `cl` unter Windows und `cc` sonst; für `cl` gelten die Schalter von MSVC, sonst die von gcc und clang). C++-Quellen einer Bibliothek (R-15.30) gehen ebenfalls an `cl`, sonst an `CRES_CXX`; ohne diese Angabe folgt der C++-Compiler aus `CRES_CC` (`gcc` ergibt `g++`, `clang` ergibt `clang++`), sonst ist es `c++`. `build` ohne `-o` legt das Programm im aktuellen Verzeichnis ab, benannt nach der Datei bzw. dem Projektverzeichnis; ersetzt wird nur ein Programm oder eine leere Datei ([Cres Werkzeuge](../Cres%20Tools.de.md), T-8.8). `--release` wählt die Cres-Semantik des Releasemodus und übersetzt das C mit `/O2` bzw. `-O2`, sonst mit `/O1` bzw. `-O1`. `run` startet das Programm mit `Process::call`; es erbt die Konsole, und sein Exit-Code wird der von `crescc`. Hinter dem Pfad gehen Wörter, die nicht mit `-` beginnen, an das Programm, alles andere erst nach `--`. Warnungen stehen auf der Standardfehlerausgabe (R-8.1); fehlt `main`, melden `build` und `run` `Missing main` (Exit-Code 2).

Die Konformitätstests prüfen Akzeptanz, Fehlerzeilen, Regeln und Warnungen, und zwar in beiden Sprachmodi, wenn eine Datei Direktiven oder eine `cres.yaml` `symbols` enthält (sonst ist es zweimal dasselbe Programm). Laufzeitfälle werden in beiden Sprachmodi in einem frischen Arbeitsverzeichnis ausgeführt. `crescc test --interp` verwendet dafür den Interpreter `cresi`. `crescc test` verteilt die Tests auf N Prozesse (`-j N`, voreingestellt die Zahl der Prozessoren, höchstens 16; jeder führt mit `--shard I/N` jeden N-ten Test aus und schreibt seine Ergebnisse in eine Datei). Laufzeittests, deren Ergebnis von der Zeit abhängt (Dauern, Zeitgrenzen, Warten mit Frist), laufen danach einzeln im Elternprozess. Die Kopfzeile `// Höchstdauer: N s` begrenzt, wie lange ein Lauf dauern darf (V-14.4); ein Programm, das dann noch läuft, wird beendet. Ohne diese Zeile sind es 600 s; die Umgebungsvariable `CRES_TEST_LIMIT` setzt dafür eine andere Zahl von Sekunden. `cresc test` hält es ebenso. Ein Test, der auf eine Verbindung, einen Prozess oder einen anderen Thread wartet, sollte eine kürzere Zeit nennen, damit ein Fehler früher auffällt.

Dafür kam die Standardbibliothek um `cres.process` (`Process::run`, `Process::call`), `Env::executablePath` und `Dir::removeAll` hinzu (R-13.43 bis R-13.45).

## Abhängigkeiten aus dem Verzeichnis (M9)

Abhängigkeiten mit `version` kommen aus einem Verzeichnis im Dateisystem (Kapitel 11, Abschnitt 5a): `VERZEICHNIS/besitzer.name/VERSION/` ist ein Bibliotheksprojekt, `VERSION.withdrawn` daneben markiert es als zurückgezogen. Welches Verzeichnis gilt, sagt `registry` in der `cres.yaml` des Programms, sonst `CRES_REGISTRY`.

```
crescc lock [--stdout] PROJEKT                         # wählen und cres.lock schreiben
crescc publish [--registry VERZEICHNIS] PROJEKT        # Bibliothek prüfen, Version prüfen, ins Verzeichnis kopieren
crescc withdraw [--registry VERZEICHNIS] NAME VERSION  # Version als zurückgezogen markieren
```

Die Teile: `front/src/compiler/project/Registry.cres` (Versionen, Prüfsummen, Form von `cres.lock`) und `Workspace.resolve` in `Project.cres` (Auswahl nach Minimal Version Selection, Prüfung gegen `cres.lock`, Laden der gewählten Versionen). Die Prüfsummen rechnet `cres.hash.Sha256` aus der Standardbibliothek (R-13.46), in Cres geschrieben. `publish` prüft die Bibliothek in beiden Modi und vergleicht in beiden ihre exportierte Schnittstelle mit der Vorversion (`src/compiler/driver/ExportedInterface.cres`, R-11.31): Was entfällt, sich ändert oder von den Nutzern neu erfüllt werden muss, verlangt eine neue Hauptversion, was sonst hinzukommt, eine neue Nebenversion. Solange `publish` oder `withdraw` das Verzeichnis ändert, liegt darin der Ordner `.lock`.

`.github/scripts/check.py registry` spielt `publish`, `withdraw` und `lock` einmal ganz durch.

## C-Anbindung (M10)

`extern("lib") class` und `extern("lib") handle` (Kapitel 15) prüfen `Program.cres` und `Checker.cres`; die Projekteinträge `native`, `nativePaths` und `allowNative` stehen in `Project.cres`, die Zeile `native: true` von `cres.lock` in `Registry.cres`.

`CGen.cres` erzeugt je `extern`-Methode einen Wrapper. Er wandelt die Argumente um (Zeichenketten als UTF-8 mit abschließender NUL, `byte[]` als Zeiger und Länge, Handles als ihr C-Zeiger), leert die Ausgabe des Programms (R-15.11), ruft die C-Funktion und wandelt das Ergebnis zurück. Ein Handle-Objekt trägt seinen Zeiger; sein Destruktor ruft die Freigabefunktion genau einmal.

- Debugmodus: das Programm ruft jede Funktion über einen Zeiger, den `rt_native_load` vor `main` aus den Bibliotheken füllt (Suche: `nativePaths` des deklarierenden Projekts, dann des Programms, dann das System). Fehlt eine Bibliothek oder ein Symbol, endet das Programm mit `NativeError` und Exit-Code 2.
- Releasemodus: die C-Datei deklariert je Symbol einen Prototyp und hält alle in der Tabelle `cres_native_symbols`, damit der Linker ein fehlendes Symbol meldet, auch wenn das Programm es nie ruft (R-15.12). `build` bindet die Bibliotheken: MSVC mit `/LIBPATH` und `NAME.lib`, gcc und clang mit `-L`, `-l` und `-Wl,-rpath`. Unter Windows wird die DLL neben das Programm kopiert.

Außerhalb von Windows nutzt die Laufzeit `dlopen`; jedes Programm bindet deshalb `-ldl`. C-Funktionen dürfen nicht mit `rt_` oder `cres_` beginnen; diese Namen gehören der Laufzeit. `crescc test` übersetzt die Testbibliothek `conformance/ch15_c_interop/native/crestest.c` (`Toolchain.sharedLib`).

## Threads (M11, M12)

`cres.sync` (Kapitel 16) prüfen `Program.cres` (`transferable`, die Einschränkung `Transferable`) und `Checker.cres` (`syncBody`, `syncRole`, `syncCaptures`). Die Methoden von `Thread`, `Task`, `Scope`, `ThreadPool`, `Channel`, `Sender` und `Receiver` sind in die Laufzeit eingebaut (`native_sync` in `cres_rt.c`).

Programme führen ihre Threads parallel auf Threads des Betriebssystems aus (Win32-Threads oder pthreads). Ein Thread des Betriebssystems, dessen Cres-Thread geendet hat, bleibt und führt den nächsten aus (R-16.23): zuerst eine wartende Aufgabe seines Pools oder begrenzten Bereichs, sonst einen, den `sync_start` einem untätigen Thread gibt (`sync_ready`). 40.000 kurze Threads brauchen 0,28 s statt 4,9 s vor M12.

- Threadlokal: laufende Exception, Programmfehler, Rahmen, Zwischenwerte und die Freilisten des Speicherverwalters. Ein Block darf in einem anderen Thread freigegeben werden. Vor jedem Cres-Thread setzt `sync_reset_tls` den threadlokalen Zustand zurück; die Freilisten bleiben beim Thread des Betriebssystems.
- Geteilte Werte sind unveränderlich und gezählt: Strings, Tupel, Enum-Werte mit Daten, Funktionswerte. Ihre Zähler sind atomar, sobald es einen zweiten Thread gibt (`rt_mt`), vorher einfach; Programme ohne Threads zahlen nur für den threadlokalen Zustand.
- Threads (in einem Streuspeicher nach Nummer), Gruppen (Bereiche und Pools) und Kanäle stehen in einem Register mit einer Sperre und einer Bedingung. `join`, `send`, `receive`, das Bereichsende, `ThreadPool.wait` und die Freigabe eines Handles oder Pools warten dort; eine erkannte Verklemmung ist ein `ThreadError` (R-16.19). Eine wartende Aufgabe einer vollen Gruppe zählt nicht als laufend, deshalb wird auch eine Verklemmung über die Warteschlange erkannt (R-16.29).
- Ein Programmfehler trägt sich als erster ein und setzt `rt_cancel`. `rt_enter` (jeder Aufruf) und jeder Schleifendurchlauf sind Abbruchstellen; ein abgebrochener Thread wird abgewickelt wie nach einem eigenen Programmfehler (R-16.6). `main` wartet auf alle Threads, bevor es endet.

C-Funktionen, die aus mehreren Threads gerufen werden, müssen selbst threadfest sein (R-15.16).

## Standardbibliothek Phase B (M13)

`cres.time`, `cres.encoding` und die Sichten in `cres.iter` (Standardbibliothek, Abschnitte 20, 22 und 23) sind Cres-Quelltext in `cresc/std/cres/` und werden geprüft und übersetzt wie jeder andere Code. Eingebaut sind nur die Uhren und der Versatz der lokalen Zeitzone (`cres.time.Clock`: `mono_nanos`, `sys_nanos`, `local_offset` in `cres_rt.c`; der Versatz wird aus den Feldern von `localtime` gerechnet, ohne `tm_gmtoff`) und die Änderungszeit einer Datei (`File.modifiedNanos`, unter Windows aus `GetFileAttributesExW`).

`crescc c` übersetzt nur die Dateien der Standardbibliothek, deren Namen im Programm oder in schon übersetzten Dateien vorkommen (`CGen.markLive`); `cres.core` ist immer dabei.

## Zeitgrenzen, Auswahl und Prozesse (M14)

`tryReceive`, `receiveWithin`, `isClosed`, `waitWithin` an `Thread`, `Task` und `ThreadPool`, `Thread::sleep(Duration)` und `Select` sind in `native_sync` eingebaut (`native_sync_more` in `cres_rt.c`). Ein Warten mit Zeitgrenze wartet an der Bedingung des Registers mit Frist und zählt bei der Prüfung auf Verklemmung nicht als Warten (V-16.19); `Select.wait()` ohne Zeitgrenze zählt. `Select` merkt sich die Nummern seiner Kanäle und beginnt jede Suche hinter dem zuletzt gemeldeten Empfänger (V-16.21).

`Process::start`, `Child`, `ProcessWriter` und `ProcessReader` stehen in `native_child`: drei Pipes (unter Windows `CreatePipe` mit nicht vererbbaren Enden des Aufrufers, unter POSIX `pipe` mit `FD_CLOEXEC` und `fork`), gestartet unter einer Sperre, die auch `Process.run` nimmt, damit kein Kindprozess die Pipe-Enden eines anderen erbt. `SIGPIPE` wird ignoriert, Schreiben in eine geschlossene Pipe liefert also `false`. Das erste `wait` schließt die Enden, die niemand genommen hat, und liest die nicht genommenen Ausgaben in einem eigenen Thread bis zum Ende (R-13.64); `waitWithin` fragt regelmäßig nach. `readChunk` hebt ein angefangenes UTF-8-Zeichen für das nächste Stück auf; `readLine` und `readAll` sind Cres-Quelltext. `kill` beendet mit `TerminateProcess` und Exit-Code 137 bzw. `SIGKILL`. Die Freigabe eines `Child` wartet auf sein Ende und beendet es nach einem Programmfehler (R-13.68).

## Netzwerk (M15)

`cres.net` ist Cres-Quelltext über der eingebauten Klasse `Sockets` (`native_net` in `cres_rt.c`): Sockets, Namensauflösung mit `getaddrinfo` sowie Lesen und Schreiben von Bytes mit Frist; Adressen, Ports und Zeitgrenzen sind Cres-Quelltext. Winsock 2 startet beim ersten Gebrauch (unter Windows wird `ws2_32` gebunden: `#pragma comment` für MSVC, `-lws2_32` für gcc), unter POSIX sind es BSD-Sockets. Jedes Warten fragt in Stücken von höchstens 20 ms nach (`poll`, `WSAPoll`; `select` beim Verbinden unter Windows) und ist danach eine Abbruchstelle; ein wartender Thread zählt bei der Prüfung auf Verklemmung als extern (R-13.79). Sockets entstehen unter der Sperre, die auch `Process.start` nimmt, und werden nicht an Kindprozesse vererbt. Eine Verbindung hat einen Puffer für ihr Leseende, deshalb lassen sich Zeilen und Bytes abwechselnd lesen; `send` benutzt `MSG_NOSIGNAL`, eine abgebrochene Verbindung gilt als zu Ende. Die eingebauten Funktionen legen die Objekte selbst an (`rt_std_new`), weil Cres keine Paketsichtbarkeit für Konstruktoren kennt.

## Werkzeuge für Entwickler (M20)

`crescc fmt` formatiert auf den Tokens von `Lexer.lexRaw`, die Kommentare und Präprozessorzeilen behalten; er ändert nur Leerraum und vergleicht die Tokens vorher und nachher. `crescc lsp` prüft nach jeder Änderung mit den Texten aus dem Editor (`Workspace.loadEdited`), seit M26 nur, was die Änderung betrifft (T-2.10); `Program.buildWith(ws, true)` hält für jeden Namensknoten die Deklaration fest, auf die er verweist (Datei, Position, Text für Hover). `crescc build -g` lässt `CGen` vor jede Anweisung ein `#line` setzen und übersetzt mit `/Od /Zi` oder `-O0 -g`. Die Regeln stehen in [Cres Werkzeuge](../Cres%20Tools.de.md); `python .github/scripts/check.py fmt`, `lsp` und `debug` prüfen sie.

## Interpreter

Der Interpreter und der Debugger sind seit M32 das Programm `cresi` (`interp/`); `crescc run --interp`, `crescc run --bytecode` und `crescc dap` starten `cresi` aus dem Verzeichnis von `crescc` mit denselben Argumenten und geben dessen Exit-Code zurück, `crescc test --interp` ruft `cresi run` je Test. Fehlt `cresi`, nennt `crescc` den erwarteten Pfad und den Befehl, der es baut (Exit-Code 2).

`cresi run`, `crescc test --interp` und `cresi dap` verwenden die Register-Maschine (M24). `VmLower.cres` übersetzt den Einstiegspunkt und jede Methode, jeden Konstruktor, jeden Feldinitialisierer und jeden Lambda-Rumpf bei der ersten Verwendung in Register-Code (`Vm.cres`): feste Register für Variablen und Zwischenwerte, unverpackte Zahlen in typisierten Befehlen, Besitz beim Übersetzen entschieden wie in `CGen`. `VmExec.cres` führt den Code in einer Schleife je Thread aus; ein Rahmen ist ein Fenster in den Registerbänken des Threads, und Aufrufe zwischen interpretierten Methoden bleiben in der Schleife, ebenso `new`, der Konstruktor der Basisklasse und Feldinitialisierer. Einen Konstruktor, der nur Parameter und feste Werte in Felder legt, erkennt `VmCode.plainCtor`; ab dem zweiten Mal läuft er ohne Rahmen nach einem Plan. Eingebaute Methoden haben Nummern (`Bm`, `Nat` in `Vm.cres`): An einem Vektor, einem Text oder einer Zahl führt sie der Befehl `BUILTIN` aus (`ByteRuntime.builtin`), bei `Map`, `Set`, `StringBuilder` und `Math` lernt `CALLF` die Nummer beim ersten Aufruf (`ByteRuntime.native`). Beide lassen die Argumente in den Registern. Was sie nicht selbst können, auch jeden Fehlerfall, übernimmt der allgemeine Weg mit verpackten Argumenten (`Builtins`, `Natives`). In der Schleife steht je Befehl nur der häufige, kurze Weg; der Rest ist eine Methode von `ByteRuntime` oder, bei seltenen Befehlen, `execCold`, weil der C-Compiler für sehr große Funktionen unverhältnismäßig lange braucht (M67). Die Plätze eines Objekts oder Vektors liest und schreibt alles außerhalb dieser Wege über Funktionen von `Obj` (`Val.cres`); die Ausnahmen stehen am Feld `slots`. Felder und Elemente vom Grundtyp ohne `?` liegen dort als Zahlen (`ints` und `floats`; welche es sind, sagt `raws`), nicht als `Val`. Passt ein Wert nicht dorthin, etwa `null` in einem `i64?[]`, bringt `Obj.box` das Objekt in die verpackte Form zurück. Mit dem Debugger bleiben Felder verpackt. Eine `Map` hält keine Einträge: Ihre Werte liegen im Objekt wie die Elemente eines Vektors, ihre Schlüssel im Index (`Host`), Ganzzahlen dort nur als Hashwert. Einen `Entry` bildet `ByteRuntime.entryOf`, wenn jemand ihn ansieht; eine Schleife benutzt sein Objekt in jedem Durchlauf wieder. Eine `static const`, deren Wert ein Literal ist, steht als Zahl im Code (`VmLower.constant`). `crescc test --interp` prüft jeden Zugriff und geht deshalb nicht die kurzen Wege; die prüft `compare_c.py --interp`. `VmCode.cres` hält die übersetzten Funktionen, `ByteRuntime.cres` das Objektmodell, Besitz und Freigabe, Sperren und den Programmstart. DAP nutzt die Quellpositionen der Befehle und übersetzt Watch-Ausdrücke mit demselben Übersetzer. `CRES_VMDUMP=1` gibt den Register-Code auf stderr aus. `crescc run --bytecode PFAD` unterstützt auch Projekte, Releasemodus, Invariantenprüfung und Programmargumente. Geeignete Einzeldateien im Debugmodus verwenden den numerischen Schnellpfad mit Cache. [Schnellpfad und Cache](../bench/README.de.md#numerischer-bytecode)

## Bootstrap ohne Rust

`bootstrap/crescc.c` ist der C-Code des Compilers selbst, erzeugt mit `crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c` (Startpunkt, ohne Umwandlung der Zeilenenden eingecheckt). Die Skripte bauen daraus den Compiler:

```
sh cres-compiler/bootstrap/bootstrap.sh [--check-seed]       # gcc oder clang ($CC, sonst cc)
cres-compiler\bootstrap\bootstrap.cmd [--check-seed]          # MSVC, notfalls über vswhere gefunden
```

Stufe 0 ist der übersetzte Startpunkt. Er übersetzt den Compiler aus dem Quelltext (gen1, Stufe 1), Stufe 1 tut es noch einmal (gen2). Fixpunkt heißt: gen1 und gen2 sind Byte für Byte gleich. Mit `--check-seed` muss außerdem gen1 gleich dem Startpunkt sein; das prüft die CI. Nach Änderungen am Compiler oder an der Standardbibliothek den Startpunkt deshalb neu erzeugen:

```
cres-compiler/build/crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c
```

Danach baut das neue `crescc` den Interpreter `cresi` aus `cres-compiler/interp` (`crescc build --release`, mit dem Bau-Cache); `cresi` hat keinen eigenen Startpunkt, und der Startpunkt enthält nur `crescc`.

Das Ergebnis sind `cres-compiler/build/crescc` und `cres-compiler/build/cresi` (`crescc.exe`, `cresi.exe`); das Verzeichnis `build/` ist nicht eingecheckt. Der Startpunkt ist auf allen Plattformen derselbe: Unter Windows (MSVC) und Linux (gcc) erzeugt der Compiler aus demselben Quelltext denselben C-Code.
