# Cres Werkzeuge

[English](Cres%20Tools.md)

Meilenstein M20 hat dem selbst übersetzenden Compiler `crescc` vier Werkzeuge für Entwickler hinzugefügt, Meilenstein M21 den Interpreter und den Debugger:

| Werkzeug | Zweck |
|---|---|
| `crescc fmt [--check] PFAD...` | Formatiert `.cres`-Dateien im Stil aus Abschnitt 1 |
| `crescc lsp [--std VERZ]` | Sprachserver für Editoren (Language Server Protocol 3.17 über Standardein- und -ausgabe) |
| `crescc build -g`, `crescc run -g` | Debuginformationen, die auf `.cres`-Zeilen verweisen |
| `crescc run --interp`, `crescc test --interp` | Interpreter in Cres, der Debug-Interpreter nach R-12.3 (Abschnitt 4) |
| `crescc dap [--std VERZ]` | Debugger für Editoren (Debug Adapter Protocol über Standardein- und -ausgabe, Abschnitt 5) |
| `editors/vscode` | Erweiterung für Visual Studio Code: Syntaxhervorhebung, ein Client für `crescc lsp` und Debuggen über `crescc dap` |

Der Interpreter `cresc` hat keines dieser Werkzeuge. Interpreter und Debugger stehen in `cres-compiler/src/compiler/interp/`. Der Quelltext steht in `cres-compiler/src/compiler/tools/` (`Formatter.cres`, `LanguageServer.cres`), in `CGen.cres` und `Toolchain.cres` (`-g`) und in `editors/vscode/`.

## 1. Formatierstil

**T-1.1 (Nur Leerraum).** `crescc fmt` ändert nur Leerraum: Einrückung, die Abstände zwischen den Tokens einer Zeile, Leerzeilen und Leerzeichen am Zeilenende. Reihenfolge und Text aller Tokens, Kommentare und Präprozessorzeilen bleiben erhalten, ebenso jeder Zeilenumbruch zwischen zwei Tokens. Lange Zeilen werden nicht umbrochen, kurze nicht zusammengefügt.

**T-1.2 (Prüfung nach dem Formatieren).** Der Formatierer zerlegt das Ergebnis erneut in Tokens und vergleicht sie mit den Tokens der Eingabe: Art und Text jedes Tokens, Kommentare und Direktiven eingeschlossen. Weichen sie ab, meldet er einen internen Fehler und lässt die Datei unverändert. Eine formatierte Datei bleibt beim erneuten Formatieren gleich.

**T-1.3 (Einrückung).** Code wird mit vier Leerzeichen je Stufe eingerückt; Tabulatoren am Zeilenanfang werden ersetzt. Der Inhalt von `{ }`, `( )` und `[ ]` über mehrere Zeilen ist eine Stufe tiefer eingerückt als die Zeile mit der öffnenden Klammer. Eine Zeile, die mit einer schließenden Klammer beginnt, hat die Einrückung der Zeile mit der zugehörigen öffnenden Klammer. In einem `switch` stehen die Marken `case` und `default` eine Stufe tiefer als das `switch`, die Anweisungen darunter eine weitere Stufe tiefer. Zugriffsmarken (`public:`, `private:`, `protected:`) haben die Einrückung der Klasse.

**T-1.4 (Fortsetzungszeilen).** Eine Zeile setzt die vorige Anweisung fort, wenn die vorige Codezeile mit einem anderen Token endet als `;`, `{`, `}`, `,` oder dem Doppelpunkt einer Marke. Eine Fortsetzungszeile ist eine Stufe tiefer eingerückt als der Anfang der Anweisung; weitere Fortsetzungszeilen behalten diese Stufe.

**T-1.5 (Kommentare).** Ein Kommentar, der allein auf seinen Zeilen steht, bekommt die Einrückung der nächsten Codezeile; beginnt diese mit einer schließenden Klammer, eine Stufe mehr (der Kommentar gehört zum Block, der endet). Ein Kommentar hinter Code in derselben Zeile behält seinen Abstand zum Code, wenn er größer als ein Leerzeichen war (ausgerichtete Kommentare bleiben ausgerichtet), sonst ein Leerzeichen. Die inneren Zeilen eines Blockkommentars bleiben, wie sie sind, ohne Leerzeichen am Ende.

**T-1.6 (Direktiven).** Zeilen mit `#if`, `#elif`, `#else` und `#endif` beginnen in Spalte 0. Die Einrückung nach `#elif` und `#else` setzt beim Stand am `#if` fort, nach `#endif` beim Stand am Ende des ersten Zweigs. Eine Zeile in einem inaktiven Zweig, die sich nicht in Tokens zerlegen lässt, bleibt bis auf Leerzeichen am Ende unverändert.

**T-1.7 (Leerzeilen).** Mehrere Leerzeilen hintereinander werden zu einer. Eine Leerzeile direkt nach einer Zeile, die mit `{` endet, oder direkt vor einer Zeile, die mit `}` beginnt, entfällt. Die Datei endet mit genau einem Zeilenende; Leerzeilen an ihrem Anfang und Ende entfallen.

**T-1.8 (Abstände in einer Zeile).** Zwischen zwei Tokens einer Zeile:

| Fall | Leerzeichen |
|---|---|
| nach `(` und `[`, vor `)`, `]`, `,` und `;` | keines |
| nach `,` und `;` (außer `;;`, das bleibt, wie es ist) | eines |
| um `.`, `?.` und `::` | keines |
| um `{` und `}`; `{ }` bleibt, wie es ist | eines |
| um `=`, `==`, `!=`, `<=`, `>=`, `&&`, `\|\|`, `??`, zusammengesetzte Zuweisungen, `=>`, `/`, `%`, `\|`, `^` | eines |
| vor `(` nach einem Namen, `)`, `]`, `this`, `base`, `constructor`, `destructor`, `copy`, `new` | keines |
| vor `(` nach einem anderen Schlüsselwort (`if (`, `while (`, `catch (`) | eines |
| vor `[` nach einem Namen, `]` oder `)` | keines |
| zwischen zwei Wörtern (Namen, Schlüsselwörter, Literale) | eines |
| um einen Kommentar | eines |
| alle anderen Fälle | wie geschrieben |

Operatoren, deren Rolle vom Zusammenhang abhängt, bleiben, wie sie geschrieben sind: `<` und `>` (Vergleich oder Typargumente), `?` und `:` (Bedingung, nullbarer Typ, Marke), `+`, `-`, `*`, `&`, `!` und `~` (einstellig oder zweistellig). Ein fehlendes Token wie `??=`, das der Prüfer meldet, wird nicht zu `?? =` getrennt.

**T-1.9 (Zeilenenden).** Eine Datei, die `\r\n` enthält, wird mit CRLF geschrieben, jede andere mit LF.

**T-1.10 (Befehl).** `crescc fmt PFAD...` formatiert Dateien und die `.cres`-Dateien in Verzeichnissen und deren Unterverzeichnissen an Ort und Stelle. Mit `--check` ändert er nichts, gibt den Pfad jeder Datei aus, die er ändern würde, und endet mit Code 1, wenn es eine gibt. Eine Datei, die sich nicht in Tokens zerlegen lässt (ein nicht abgeschlossener Blockkommentar), wird als `error DATEI:ZEILE:SPALTE MELDUNG` gemeldet und bleibt unverändert; der Exit-Code ist dann 1. Formatieren braucht keine syntaktisch korrekte Datei.

Der Stil gilt für `cres-compiler/src` (die CI prüft ihn mit `crescc fmt --check`). `cresc/std`, die Konformitätstests und die Grammatiktests werden nicht umformatiert; die CI formatiert Kopien davon und prüft, dass der Syntaxbaum gleich bleibt (`check.py fmt`).

## 2. Sprachserver

**T-2.1 (Start).** `crescc lsp` spricht das Language Server Protocol über Standardein- und -ausgabe (Kopfzeilen mit `Content-Length`, JSON-RPC 2.0). Er findet die Standardbibliothek wie `crescc build`; `--std VERZ` nennt sie ausdrücklich. Ein Thread liest die Nachrichten mit `Console::readLine` und `Console::read` (R-13.21) und gibt sie über einen Kanal an den Hauptthread weiter.

**T-2.2 (Fähigkeiten).** Der Server kündigt vollständige Textsynchronisation, Diagnosen, Hover, Gehe zu Definition, Dokumentsymbole, das Formatieren eines ganzen Dokuments, Vervollständigung (ausgelöst auch durch `.` und `:`), Signaturhilfe (ausgelöst durch `(` und `,`), Verweise, Hervorheben und Umbenennen mit Vorabprüfung an (M26).

**T-2.3 (Diagnosen).** Nach einer Änderung wartet der Server, bis 150 ms lang keine Nachricht mehr gekommen ist, und prüft dann das ganze Projekt der Datei neu: das Verzeichnis mit der nächsten `cres.yaml` über der Datei, sonst die Datei allein. Für offene Dateien nimmt er den Text aus dem Editor, auch ungespeicherte Änderungen, für alle anderen die Dateien auf der Platte. Die Meldungen sind die von `crescc diagnose`; Schweregrad 1 für Fehler, 2 für Warnungen; `code` ist die Regel. Nach einem Syntaxfehler parst der Server weiter (T-2.9) und meldet jeden Syntaxfehler sowie die Meldungen der Prüfung für den Rest der Datei; Meldungen in Zeilen, die die Erholung ergänzt hat, entfallen. Dateien, die vorher Meldungen hatten und jetzt keine, und offene Dateien ohne Meldungen bekommen eine leere Liste.

**T-2.4 (Positionen).** Zeilen und Spalten zählen ab 0, Spalten in UTF-16-Einheiten. Eine Meldung umfasst den Namen an ihrer Position oder ein Zeichen.

**T-2.5 (Hover und Definition).** Hover zeigt die Deklaration des Namens unter dem Cursor: bei einer lokalen Variablen oder einem Parameter Typ und Name, bei Feld, Methode, Variante oder Typ die Deklaration; sonst den Typ des Ausdrucks. Gehe zu Definition springt zur Deklaration eines Typs, Felds, einer Methode, einer Variante, lokalen Variablen oder eines Parameters. Beide nutzen die letzte Prüfung des Projekts; eine ausstehende Änderung wird vorher geprüft.

**T-2.6 (Symbole und Formatieren).** Dokumentsymbole listen die Klassen, Mixins, Aufzählungen und Handles einer Datei mit ihren Feldern, Methoden, Konstruktoren, Destruktoren und Varianten sowie `main`; sie kommen aus dem Syntaxbaum des aktuellen Texts. Formatieren liefert eine Änderung, die den ganzen Text durch das Ergebnis von `crescc fmt` ersetzt (keine, wenn der Text schon formatiert ist).

**T-2.7 (Fehler).** Eine Nachricht, die kein JSON ist, wird mit Fehler -32700 beantwortet, eine unbekannte Anfrage mit -32601. Eine Exception beim Beantworten einer Anfrage wird mit Fehler -32603 beantwortet und auf die Standardfehlerausgabe geschrieben; der Server läuft weiter. `exit` beendet den Server nach `shutdown` mit Code 0, sonst mit Code 1.

**T-2.8 (Nicht enthalten).** Code-Aktionen, schnelle Korrekturen, semantische Hervorhebung, Einrückhinweise (Inlay Hints) und das Umbenennen von Dateien oder Paketen gehören nicht zum Sprachserver; Änderungen werden immer als ganzer Text übertragen.

**T-2.9 (Fehlererholung).** Der Server parst eine Datei mit Fehlererholung. Scheitert eine Anweisung, ein Mitglied oder eine Deklaration der obersten Ebene, wird der Fehler mit derselben Meldung wie bei `diagnose` vermerkt und die Einheit noch einmal nachsichtig gelesen: ein fehlendes `;`, `)` oder `]` am Zeilenende oder vor `}` gilt als ergänzt, ein fehlender Name oder Ausdruck als Fehlerknoten. Gelingt auch das nicht, setzt der Parser an der nächsten Zeile, die nach dem Fehler beginnt, am nächsten `;` oder ausgeglichenen Block oder vor der schließenden `}` wieder auf. Ein Dateiende vor `}` gilt als fehlende `}`. Eine Datei ohne Syntaxfehler ergibt denselben Baum wie ohne Erholung, eine mit Fehler als ersten Fehler denselben wie ohne Erholung. Fehler des Präprozessors und der Paketzeile beenden das Parsen der Datei. `CRES_RECOVER=1 crescc ast` zeigt den Baum mit Erholung und danach je Fehler eine Zeile.

**T-2.10 (Inkrementelles Prüfen).** Der Server behält die Syntaxbäume der letzten Prüfung und parst nur Dateien neu, deren Text sich geändert hat. Ändert eine Änderung nur Rümpfe von Methoden, Konstruktoren, Destruktoren und `main` einer Datei des Projekts (die Form der Deklarationen ist gleich), prüft er nur die Rümpfe dieser Datei neu und übernimmt die Meldungen und Verweise der übrigen Dateien. Kommen in Klassen oder Mixins dieser Datei Methoden, Felder oder Konstruktoren hinzu, fallen weg oder ändern sich (sonst bleibt die Form gleich), prüft er außerdem die Rümpfe aller Dateien, deren Text einen der Namen dieser Member enthält (bei Konstruktoren den Namen der Klasse; M27). Sonst prüft er das Projekt ganz, mit den Threads aus T-7.1. Das Ergebnis ist dasselbe wie bei einer vollständigen Prüfung; `CRES_LSP_FULL=1` prüft jedes Mal ganz (Dateien mit unverändertem Text behalten auch dann ihren Syntaxbaum, M28).

Liegt die einzige Änderung seit der letzten Prüfung im Rumpf eines Members einer Klasse oder eines Mixins (Methode, Konstruktor, Destruktor, `copy` oder Initialisierung eines Felds) und bleibt der Kopf des Members gleich, liest der Server nur diesen Member neu, setzt ihn in den behaltenen Syntaxbaum ein und prüft nur ihn (Meilenstein M28). Deklarationen, Typtabelle und die Angaben aller übrigen Knoten bleiben; Stellen hinter dem Member rücken um die Zahl der eingefügten oder entfernten Zeilen. Das gilt nicht, wenn seit der letzten Prüfung eine Datei geöffnet oder geschlossen wurde, die Datei eine Direktive enthält oder einen Syntaxfehler hatte oder sich der Member nicht allein lesen lässt; dann gilt einer der Wege oben, ebenso, wenn sich auf der Platte eine Datei des Projekts, die nicht im Editor geöffnet ist, eine `cres.yaml` oder die Liste der Dateien in einem Quellverzeichnis geändert hat.

**T-2.11 (Vervollständigung).** Nach `using` bietet der Server Pakete und Typen an, nach `ausdruck.` die zugänglichen Felder und Methoden des Typs des Ausdrucks (mit geerbten), nach `Typ::` die statischen Methoden, Konstruktoren und Varianten, sonst die lokalen Variablen und Parameter, die an der Stelle sichtbar sind, die Felder und Methoden der umgebenden Klasse, die Typen der Datei und die Schlüsselwörter. Die Liste ist vollständig (`isIncomplete` ist falsch); der Editor filtert nach dem angefangenen Namen.

**T-2.12 (Signaturhilfe).** In den Klammern eines Aufrufs zeigt der Server die Überladungen der aufgerufenen Methode oder des Konstruktors, die passende zuerst; der aktive Parameter ist die Zahl der Kommas vor dem Cursor auf derselben Klammerebene.

**T-2.13 (Verweise und Hervorheben).** Verweise liefern alle Stellen im Projekt, die dieselbe Deklaration meinen: Typ, Feld, Methode (mit den Methoden gleichen Namens, die sie überschreiben oder von ihr überschrieben werden), Konstruktor, Variante, lokale Variable oder Parameter, auf Wunsch mit der Deklaration; Verwendungen über einen Alias (`using X = …`) zählen nicht dazu. Hervorheben liefert dieselben Stellen in der Datei.

**T-2.14 (Umbenennen).** Umbenennen ändert alle Stellen aus T-2.13. Abgelehnt (Fehler -32803 mit dem Grund) wird ein Name aus der Standardbibliothek oder einer Abhängigkeit, ein neuer Name, der kein Bezeichner oder ein Schlüsselwort ist, und eine Umbenennung, nach der die Prüfung des Projekts andere Meldungen ergäbe als vorher (etwa weil der neue Name einen anderen verdeckt oder doppelt wäre). Die Vorabprüfung liefert den Bereich und den alten Namen.

## 3. Debuginformationen

**T-3.1 (Option).** `crescc build -g` und `crescc run -g` erzeugen vor jeder Anweisung eine `#line`-Direktive mit der `.cres`-Datei und -Zeile und wiederholen sie vor jeder C-Zeile der Anweisung, damit Code ohne eigene Anweisung keiner falschen Zeile zugeordnet wird. Nach jeder Funktion gilt wieder die C-Datei. Der C-Compiler läuft ohne Optimierung und mit Debuginformationen: `/Od /Zi` und `/DEBUG` bei MSVC (die `.pdb` liegt neben dem Programm), `-O0 -g` bei gcc und Clang. Ohne `-g` ist der erzeugte C-Code unverändert.

**T-3.2 (Verwendung).** Ein Debugger setzt Haltepunkte in `.cres`-Dateien und zeigt die Cres-Zeile, etwa `gdb -ex "break prog.cres:6" -ex run ./prog`. Variablen erscheinen mit den Namen des erzeugten C-Codes. Die CI prüft unter Linux, dass gdb an einem Haltepunkt in einer `.cres`-Datei anhält (`check.py debug`).

## 4. Interpreter

**T-4.1 (Befehl).** `crescc run --interp [--release] [--check-invariants] PFAD [-- ARGUMENTE…]` prüft das Programm und führt es im Interpreter von `crescc` aus; ein C-Compiler ist nicht nötig. Bei Fehlern der Prüfung gibt er sie wie `diagnose` aus und endet mit Code 1; sonst ist der Exit-Code der des Programms (R-12.9). `crescc test --interp` führt die Laufzeittests der Konformitätssammlung über den Interpreter aus, jeden Test in einem eigenen Prozess.

**T-4.2 (Referenz).** Seit M21 ist dieser Interpreter der Debug-Interpreter nach R-12.3. Seit M22 übersetzt er den geprüften Syntaxbaum mit den Angaben der Prüfung in Bytecode und führt ihn in einer Laufzeit aus, die `run --interp`, `test --interp` und `dap` gemeinsam nutzen (`cres-compiler/src/compiler/interp/`); `cresc` bleibt die unabhängige Gegenprobe. Er umfasst Anweisungen und Ausdrücke, Besitz mit deterministischer Freigabe, Exceptions, Programmfehler mit Stapel und Zahlen in Debug- und Releasesemantik (R-12.5). In Cres geschriebene Klassen der Standardbibliothek werden interpretiert. Eingebaute Methoden führt die Laufzeit von `crescc` aus, damit Meldungen und Formate die von Programmen sind, die `crescc build` gebaut hat: Sammlungen, Text und Dateien direkt im Interpreter, Prozesse, Sockets und TLS über `Native::invoke` (R-13.95).

**T-4.3 (Threads).** Jeder Cres-Thread ist ein Thread des Wirts mit eigenem Interpreter. Nur einer davon führt zu einer Zeit Cres-Code aus: Ein Wächter-Thread vergibt die Sperre des Interpreters in der Reihenfolge der Bitten. Ein Thread gibt sie ab, solange er wartet (`join`, Kanäle, `sleep`, Eingabe, Sockets, Prozesse, C-Aufrufe), und regelmäßig an den Abbruchstellen (R-16.6, R-16.23). Verklemmungen werden wie in R-16.19 erkannt.

**T-4.4 (C-Aufrufe).** Die Bibliotheken eines Programms werden vor `main` geladen und jedes deklarierte Symbol wird aufgelöst (R-15.12). Ein Aufruf wandelt die Argumente wie in R-15.6 bis R-15.10 um und geht ohne libffi über `Native::callC` (R-13.95). Das geht unter x64 Windows, System V x64 und AArch64 Linux mit höchstens zwölf Argumentpositionen (ein `byte[]` belegt zwei); sonst ist ein Aufruf ein `NativeError`.

**T-4.5 (Invarianten).** `--check-invariants` prüft nach jeder Anweisung der obersten Ebene von `main` die Invarianten I-1, I-2, I-4 und I-5 aus Kapitel 5 und meldet am Ende eines Programms ohne `shared` Objekte, die noch leben; ein Verstoß ist ein interner Fehler mit Exit-Code 3. Programme, die `cres.sync` benutzen, werden nicht geprüft.

**T-4.6 (Grenzen).** Der Interpreter lässt 12.000 verschachtelte Aufrufe zu (R-12.10 garantiert 10.000; `Native::callDepth` hebt die Grenze). Von `cres.native` kann ein interpretiertes Programm `Parcel` und `Native::callDepth` benutzen. Der Interpreter ist langsamer als `cresc`; der gemessene Faktor steht im Implementierungsplan (M21).

## 5. Debugger

**T-5.1 (Start).** `crescc dap [--std VERZ]` ist ein Debug-Adapter: Er spricht das Debug Adapter Protocol über Standardein- und -ausgabe (`Content-Length`-Köpfe) und führt das Programm im Interpreter aus (T-4). `launch` nimmt `program` (eine `.cres`-Datei oder ein Projektverzeichnis), `args`, `release`, `stopOnEntry` und `input`. Das Programm wird zuerst geprüft; Fehler der Prüfung kommen als Ausgabe an, und das Programm endet mit Exit-Code 1.

**T-5.2 (Aus- und Eingabe).** Was das Programm schreibt, kommt als `output`-Ereignis mit der Kategorie `stdout` oder `stderr` an; Logmeldungen und Meldungen des Debuggers haben die Kategorie `console`. Die Standardeingabe des Adapters gehört dem Protokoll: Das Programm liest den Inhalt der Datei `input` oder eine leere Eingabe. Ein Kindprozess, der die Ströme erbt (`Process::call`), und eine C-Bibliothek, die auf die Standardausgabe schreibt, stören das Protokoll.

**T-5.3 (Haltepunkte).** Ein Zeilenhaltepunkt hält vor der ersten Anweisung, die an seiner Zeile ausgeführt wird, und zwar jedes Mal, wenn diese Anweisung läuft; weitere Anweisungen derselben Zeile halten nicht noch einmal. Mit `condition` hält er nur, wenn der Ausdruck `true` ergibt (ein Fehler in der Bedingung hält an und wird gemeldet). Mit `hitCondition` N hält er nur beim N-ten Treffer. Mit `logMessage` hält er nicht, sondern gibt die Meldung aus; jedes `{Ausdruck}` wird durch seinen Wert ersetzt. Ausnahmefilter: `all` hält, wenn eine Exception geworfen wird, `uncaught` (Vorgabe), wenn keine gerade ausgeführte `try`-Anweisung des Threads ein passendes `catch` hat, `errors` (Vorgabe) bei einem Programmfehler vor dem Abwickeln.

**T-5.4 (Auswertung).** Ein Ausdruck (`evaluate` für Watch, Hover und Debug-Konsole, Bedingungen und Logmeldungen) wird in einem angehaltenen Rahmen ausgewertet, ohne das Programm zu ändern. Er wird gelesen und geprüft wie der Rumpf einer Methode, deren Parameter die Variablen des Rahmens sind, lesend geliehen und mit dem Typ, den ihr Wert zur Laufzeit hat; auch `this` ist lesend geliehen. Ausgewertet werden Felder, Indizierung, Operatoren, `new`, statische Aufrufe und Aufrufe von Methoden, die nicht `mut` sind. Eine Zuweisung, ein `mut`-Aufruf und das Verschieben einer Variablen werden mit der Regel der Prüfung abgelehnt, ebenso ein unbekannter oder verschobener Name; Zuweisungen und `++`/`--` werden nie ausgewertet. Die Auswertung läuft im angehaltenen Thread, ohne Haltepunkte, höchstens zwei Sekunden (`Timeout`). Eine Exception oder ein Programmfehler während der Auswertung wird zur Antwort und lässt das Programm, wie es war. Wirkungen über `shared`-Objekte, statische Felder und Ein- und Ausgabe bleiben, wie in anderen Debuggern. Werte, die eine Auswertung anlegt, leben, bis das Programm weiterläuft.

**T-5.5 (Schritte und Threads).** `stepIn` hält an der nächsten Anweisung, `next` an der nächsten Anweisung desselben oder eines äußeren Aufrufs, `stepOut` nach der Rückkehr aus dem laufenden Aufruf; `continue` und `pause` wie üblich, wobei `pause` an der nächsten Anweisung irgendeines Threads wirkt. Hält ein Thread, halten alle: Der angehaltene Thread hält die Sperre des Interpreters (T-4.3). `threads` nennt `main` und die laufenden Threads. Für einen wartenden Thread zeigt der Stapel den Stand, bei dem er die Sperre zuletzt abgegeben hat.

**T-5.6 (Variablen).** Ein Rahmen hat einen Bereich `Locals` mit `this` und den sichtbaren Variablen, die innersten zuerst. Strings erscheinen in Anführungszeichen, Objekte mit ihrer Klasse, Vektoren mit ihrer Länge; Objekte, Vektoren, Tupel und Enum-Werte mit Daten lassen sich aufklappen. Eine verschobene Variable zeigt `moved`.

**T-5.7 (Ende).** Endet das Programm, sendet der Adapter `exited` mit dem Exit-Code und `terminated`. `disconnect` und `terminate` wickeln ein laufendes Programm ab und beenden den Adapter mit Exit-Code 0.

**T-5.8 (Nicht enthalten).** `setVariable`, Funktions- und Datenhaltepunkte, das Ändern von Code im angehaltenen Zustand, interaktive Standardeingabe (`runInTerminal`) und die Auswertung von Cres-Ausdrücken in nativ gebauten Programmen gehören nicht zu M21. Die CI spielt Sitzungen gegen `crescc dap` ab (`check.py dap`).

## 6. Visual Studio Code

`editors/vscode` enthält eine TextMate-Grammatik für `.cres`-Dateien, die Sprachkonfiguration (Kommentare, Klammern) und einen Client, der `crescc lsp` startet (Einstellung `cres.server.path`, Vorgabe `crescc`; `cres.server.std` für die Standardbibliothek). Der Befehl **Cres: Run File** führt `crescc run` für die Datei oder das Projekt in einem Terminal aus. Der Debug-Typ `cres` startet für dasselbe Ziel `crescc dap` (Abschnitt 5): Haltepunkte mit Bedingungen und Logmeldungen, Watches, Hover und die Debug-Konsole funktionieren in `.cres`-Dateien, und `input` nennt eine Datei für die Standardeingabe des Programms. Mit `"native": true` in der Konfiguration baut die Erweiterung stattdessen mit `crescc build -g` ins temporäre Verzeichnis und übergibt das Programm an den Debugger der C/C++-Erweiterung (`cppvsdbg` unter Windows, sonst `cppdbg` mit gdb oder lldb). Die Erweiterung wird aus dem Repository gestartet (`npm install`, dann F5 in VS Code) und ist nicht veröffentlicht.

## 7. Parallele Prüfung

**T-7.1 (Threads).** `crescc` prüft die Rümpfe von Methoden, Konstruktoren, Destruktoren, Feldinitialisierern und `main` auf mehreren Threads (Meilenstein M27). Eine Klasse oder ein Mixin ist eine Einheit, ebenso der Rumpf von `main` einer Datei. `CRES_JOBS=N` stellt die Zahl der Threads ein; voreingestellt ist die Zahl der Prozessorkerne, höchstens 8. Mit `CRES_JOBS=1` werden die Einheiten nacheinander in einem Thread geprüft. Jeder Thread baut die Deklarationen des Programms für sich auf und prüft Einheiten, bis keine mehr übrig ist, die größten zuerst.

**T-7.2 (Gleiches Ergebnis).** Meldungen und ihre Reihenfolge, die Angaben der Prüfung für Codegenerator und Interpreter, der erzeugte C-Code und die Ergebnisse von `crescc test` hängen nicht von der Zahl der Threads ab und nicht davon, welcher Thread welche Einheit prüft. Die Ergebnisse der Einheiten werden in der Reihenfolge zusammengeführt, in der ein Thread sie prüft; ein Typ, den eine Einheit neu bildet, bekommt seine Nummer in der gemeinsamen Typtabelle beim Zusammenführen. `check.py jobs` vergleicht `diagnose` (mit und ohne Fehler), `c --release` und `crescc test --check-only` mit `CRES_JOBS=1`, 2 und 8.

**T-7.3 (C-Code auf Threads erzeugen).** `crescc c`, `build`, `run` und `test` erzeugen den C-Code der lebendigen Klassen und von `main` auf den Threads aus T-7.1 (Meilenstein M28). Eine Klasse ist eine Einheit, ebenso `main` einer Datei; jeder Thread baut die Deklarationen für sich auf und erzeugt Einheiten, bis keine mehr übrig ist, die größten zuerst. Die Texte der Einheiten werden in der Reihenfolge zusammengefügt, in der ein Thread sie erzeugt; Spezialisierungen generischer Methoden, Verteiler für virtuelle Aufrufe und die Tabellen folgen in einem Thread. T-7.2 gilt für den erzeugten C-Code: Zeichenkettenliterale heißen nach ihrer Einheit, Signaturen nativer Lambdas nach ihrem Inhalt, C-Symbole und Signaturen werden einmal nach den Prototypen deklariert.
