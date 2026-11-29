# Cres Werkzeuge

[English](Cres%20Tools.md)

Meilenstein M20 hat dem selbst übersetzenden Compiler `crescc` vier Werkzeuge für Entwickler hinzugefügt:

| Werkzeug | Zweck |
|---|---|
| `crescc fmt [--check] PFAD...` | Formatiert `.cres`-Dateien im Stil aus Abschnitt 1 |
| `crescc lsp [--std VERZ]` | Sprachserver für Editoren (Language Server Protocol 3.17 über Standardein- und -ausgabe) |
| `crescc build -g`, `crescc run -g` | Debuginformationen, die auf `.cres`-Zeilen verweisen |
| `editors/vscode` | Erweiterung für Visual Studio Code: Syntaxhervorhebung und ein Client für `crescc lsp` |

Der Referenzinterpreter `cresc` hat keines dieser Werkzeuge. Der Quelltext steht in `cres-compiler/src/compiler/tools/` (`Formatter.cres`, `LanguageServer.cres`), in `CGen.cres` und `Toolchain.cres` (`-g`) und in `editors/vscode/`.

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

**T-2.2 (Fähigkeiten).** Der Server kündigt vollständige Textsynchronisation, Diagnosen, Hover, Gehe zu Definition, Dokumentsymbole und das Formatieren eines ganzen Dokuments an.

**T-2.3 (Diagnosen).** Nach einer Änderung wartet der Server, bis 150 ms lang keine Nachricht mehr gekommen ist, und prüft dann das ganze Projekt der Datei neu: das Verzeichnis mit der nächsten `cres.yaml` über der Datei, sonst die Datei allein. Für offene Dateien nimmt er den Text aus dem Editor, auch ungespeicherte Änderungen, für alle anderen die Dateien auf der Platte. Die Meldungen sind die von `crescc diagnose`; Schweregrad 1 für Fehler, 2 für Warnungen; `code` ist die Regel. Eine Datei mit einem Syntaxfehler liefert für diese Datei nur diesen Fehler, wie `diagnose`. Dateien, die vorher Meldungen hatten und jetzt keine, und offene Dateien ohne Meldungen bekommen eine leere Liste.

**T-2.4 (Positionen).** Zeilen und Spalten zählen ab 0, Spalten in UTF-16-Einheiten. Eine Meldung umfasst den Namen an ihrer Position oder ein Zeichen.

**T-2.5 (Hover und Definition).** Hover zeigt die Deklaration des Namens unter dem Cursor: bei einer lokalen Variablen oder einem Parameter Typ und Name, bei Feld, Methode, Variante oder Typ die Deklaration; sonst den Typ des Ausdrucks. Gehe zu Definition springt zur Deklaration eines Typs, Felds, einer Methode, einer Variante, lokalen Variablen oder eines Parameters. Beide nutzen die letzte Prüfung des Projekts; eine ausstehende Änderung wird vorher geprüft.

**T-2.6 (Symbole und Formatieren).** Dokumentsymbole listen die Klassen, Mixins, Aufzählungen und Handles einer Datei mit ihren Feldern, Methoden, Konstruktoren, Destruktoren und Varianten sowie `main`; sie kommen aus dem Syntaxbaum des aktuellen Texts. Formatieren liefert eine Änderung, die den ganzen Text durch das Ergebnis von `crescc fmt` ersetzt (keine, wenn der Text schon formatiert ist).

**T-2.7 (Fehler).** Eine Nachricht, die kein JSON ist, wird mit Fehler -32700 beantwortet, eine unbekannte Anfrage mit -32601. Eine Exception beim Beantworten einer Anfrage wird mit Fehler -32603 beantwortet und auf die Standardfehlerausgabe geschrieben; der Server läuft weiter. `exit` beendet den Server nach `shutdown` mit Code 0, sonst mit Code 1.

**T-2.8 (Nicht enthalten).** Vervollständigung, Umbenennen, Verweise suchen, inkrementelles Prüfen und Weiterparsen nach einem Syntaxfehler gehören nicht zu M20.

## 3. Debuginformationen

**T-3.1 (Option).** `crescc build -g` und `crescc run -g` erzeugen vor jeder Anweisung eine `#line`-Direktive mit der `.cres`-Datei und -Zeile und wiederholen sie vor jeder C-Zeile der Anweisung, damit Code ohne eigene Anweisung keiner falschen Zeile zugeordnet wird. Nach jeder Funktion gilt wieder die C-Datei. Der C-Compiler läuft ohne Optimierung und mit Debuginformationen: `/Od /Zi` und `/DEBUG` bei MSVC (die `.pdb` liegt neben dem Programm), `-O0 -g` bei gcc und Clang. Ohne `-g` ist der erzeugte C-Code unverändert.

**T-3.2 (Verwendung).** Ein Debugger setzt Haltepunkte in `.cres`-Dateien und zeigt die Cres-Zeile, etwa `gdb -ex "break prog.cres:6" -ex run ./prog`. Variablen erscheinen mit den Namen des erzeugten C-Codes. Die CI prüft unter Linux, dass gdb an einem Haltepunkt in einer `.cres`-Datei anhält (`check.py debug`).

## 4. Visual Studio Code

`editors/vscode` enthält eine TextMate-Grammatik für `.cres`-Dateien, die Sprachkonfiguration (Kommentare, Klammern) und einen Client, der `crescc lsp` startet (Einstellung `cres.server.path`, Vorgabe `crescc`; `cres.server.std` für die Standardbibliothek). Die Erweiterung wird aus dem Repository gestartet (`npm install`, dann F5 in VS Code) und ist nicht veröffentlicht.
