# Cres Konformitätstests (Kapitel 14)

[English](Cres%20Conformance%20Tests.md)

Dieses Dokument ist Kapitel 14 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt fest, wie die Konformitäts-Testsuite aufgebaut ist, wie ein Testprogramm sein erwartetes Ergebnis angibt, wann eine Implementierung konform ist und wie die Abdeckung der Regeln geprüft wird.

Alle Festlegungen sind entschieden (siehe „Cres Designentscheidungen“, Abschnitte 25 und 26), einschließlich der Klarstellungen V-14.2 und V-14.3. Jede normative Regel trägt eine Nummer `R-14.n`.

## 0. Ergänzung beim Schließen der Regelabdeckung (angenommen am 21.11.2026)

| Nr. | Festlegung |
|---|---|
| V-14.1 | Laufzeittests können Kommandozeilenargumente (`// Argumente: …`) und die Standardeingabe (`// Eingabe: "…"`) festlegen (R-14.5). |
| V-14.2 | (angenommen am 21.11.2026, aus Meilenstein M3) Eine Fehlermeldung darf mehrere Regeln nennen: die verletzte Regel und die Regeln, die begründen, warum sie verletzt ist. Beispiel: `x.run()` nach `x = null;` verletzt R-6.2, begründet durch R-6.11; die Meldung nennt `[R-6.2, R-6.11]`. Ein abgelehnter Test ist erfüllt, wenn eine der genannten Regeln die erwartete ist (R-14.7). Ohne diese Klarstellung müsste die Hauptregel je nach Ursache wechseln, obwohl der Verstoß derselbe ist. |
| V-14.3 | (angenommen am 22.11.2026, aus Meilenstein M5) Jeder Laufzeittest läuft je Modus in einem frischen, leeren Arbeitsverzeichnis. Er darf dort Dateien und Verzeichnisse anlegen, lesen und löschen; relative Pfade beziehen sich darauf. Danach wird das Verzeichnis gelöscht. Außerhalb davon schreibt ein Test nichts. Damit lassen sich `cres.io` (R-13.19, R-13.20) ohne vorbereitete Dateien prüfen, und Tests stören sich nicht gegenseitig. |
| V-14.4 | (angenommen am 3.12.2026) Ein Laufzeittest kann mit `// Höchstdauer: N s` festlegen, wie lange ein Lauf je Modus höchstens dauern darf; dauert er länger, ist der Test nicht bestanden (R-14.5). So fällt auf, wenn ein Programm zwar das Erwartete ausgibt, aber auf etwas wartet, das nach der Spezifikation sofort endet, etwa ein Prozess, den die Freigabe beendet (R-13.68). |
| V-14.5 | (angenommen am 10.12.2026) Die Regelabdeckung ist eine Prüfung, kein Bericht: Eine Lücke lässt den Testlauf scheitern. Jede Regel, die `crescc` oder `cresc` in einer Fehlermeldung nennen kann, braucht dazu einen abgelehnten Test, der sie im Kopf nennt (R-14.6). Grund: Die Fehlerberichte vom 8. bis 10.12.2026 fanden viele Programme, die die Compiler zu Unrecht annahmen; eine Regel mit Meldung, aber ohne abgelehnten Test, ist die häufigste Lücke dahinter. |
| V-14.6 | (angenommen am 10.12.2026) Abgewandelte Tests: Ein Werkzeug schreibt die Testsuite in einer anderen Schreibweise neu, die nach der Spezifikation nichts ändert, zuerst mit Gruppierungsklammern um Teilausdrücke (R-8.6). Jeder abgewandelte Test muss dasselbe Urteil haben wie das Original (R-14.7). Ausgenommen sind Klammern, die etwas bedeuten: um den Aufgerufenen eines Aufrufs, um eine Kette mit `?.` (R-6.16) und um ein Zahlliteral hinter einem Minus (R-4.7). Grund: Fünf Befunde vom 10.12.2026 (und einer vom 8.12.2026) waren Klammern, die eine Implementierung anders behandelte als den Ausdruck ohne sie. |
| V-14.7 | (angenommen am 16.12.2026, Meilenstein M55) Aussagenkatalog: Neben den Kapiteln zerlegt der Aussagenkatalog ([Cres Aussagenkatalog](Cres%20Rule%20Catalog.de.md)) eine Regel in Teilaussagen `R-x.y/a`, `R-x.y/b`, …, je mit Wortlaut und Testpflichten (angenommen, abgelehnt, Laufzeit, oder begründet keine). Die Regel im Kapitel bleibt normativ und behält ihre Nummer; der Katalog legt nichts fest, was nicht in ihr steht. Ein Test nennt die Aussagen, die er prüft, in der Kopfzeile `// Aussage: R-x.y/a, …` (R-14.6). Begründung: Der Prüfbericht zu cedc0ce (15.12.2026) fand drei Fehler in R-4.49, einer Regel, die nach R-14.6 abgedeckt war; die Regel enthält über ein Dutzend Festlegungen, und welche davon ein Test prüfte, stand nirgends. |
| V-14.8 | (angenommen am 16.12.2026, M55) Entscheidungstabellen: Für ein Gebiet legt der Katalog Dimensionen und ihre Ausprägungen fest und das erwartete Urteil jeder Kombination (angenommen, abgelehnt mit Regel, Ausgabe). Ungültige Kombinationen werden mit Grund ausgeschlossen. Ein Generator schreibt jede Kombination als Programm und vergleicht das Urteil jeder Implementierung mit dem eines Referenzmodells, das nur aus der Spezifikation entstanden ist (`cres-compiler/combos.py`, `fr-model/places`); ausgewählte Fälle werden Konformitätstests. Begründung: Zufallsprogramme erzeugen nur, was ihr Generator kennt, und die Implementierungen teilen ihre Lesart der Spezifikation, sodass ein Vergleich untereinander keinen Fehler findet, den sie teilen. |
| V-14.9 | (angenommen am 16.12.2026, M55) Invarianten: Der Katalog führt sprachweite Invarianten `INV-n` mit den Prüfungen, die sie sichern; jede hat mindestens eine automatische Prüfung, und eine neue Sprachfunktion wird gegen alle geprüft. |
| V-14.10 | (angenommen am 16.12.2026, M55) Gegenbeispiele: Ein Versuch, eine Regel mit einem kleinen Programm zu widerlegen, endet in einer von fünf Klassen: eindeutig erlaubt, eindeutig verboten, nicht festgelegt, widersprüchlich festgelegt, festgelegt, aber vermutlich unerwünscht. Die letzten drei gehen mit Vorschlag als Frage an den Sprachentwerfer, bevor Code entsteht; die Antwort steht im Katalog und, wenn sie die Sprache ändert, in den Designentscheidungen. |
| V-14.11 | (angenommen am 19.12.2026, M58) Katalog alter Fehler: Jeder behobene Fehler der Codeerzeugung (`CGen` für nativen Code, `VmLower` für `cresi`) wird als kleine Änderung festgehalten, die ihn in den heutigen Stand wieder einsetzt (`cres-compiler/faults/ID.fault`: die Änderung, der Commit der Behebung, die Laufzeit, die Tests der Behebung, woran man ihn sieht, und ein Satz zur Ursache). Ein Eintrag zählt nur, wenn die Tests seiner Behebung mit der Änderung scheitern. Der Katalog misst die Werkzeuge: Jeder Fehler muss von einem Werkzeug gefunden werden, ohne die Tests seiner Behebung. Begründung: Die Werkzeuge wurden bisher an den Fehlern gemessen, die sie fanden; die Fehler, die Menschen fanden, zeigen, was ihnen fehlt. |

## 1. Aufbau

**R-14.1 (Ablage).** Die Testsuite liegt im Verzeichnis `conformance/`, je Kapitel in einem Unterverzeichnis `chNN_topic/` mit bis zu drei Arten von Tests:

| Verzeichnis | Inhalt |
|---|---|
| `accepted/` | Programme, die übersetzt werden müssen, gegebenenfalls mit genau den markierten Warnungen |
| `rejected/` | Programme, die mit genau einem Fehler einer bestimmten Regel in einer bestimmten Zeile abgelehnt werden müssen |
| `runtime/` | Programme mit `main`, die ausgeführt werden und eine festgelegte Ausgabe und einen festgelegten Exit-Code liefern müssen |

Ein Test ist eine einzelne Datei `name.cres`. Tests, die mehrere Dateien oder eine Projektdatei brauchen (vor allem für Kapitel 11), sind ein Verzeichnis `name/` mit `cres.yaml` (**Projekttest**). Die Kopfzeilen stehen dann als YAML-Kommentare (`# Regel: …`) am Anfang dieser `cres.yaml`. Ein Projekttest kann weitere Projekte in Unterverzeichnissen enthalten, etwa Bibliotheken, auf die er mit `path` verweist; sie gehören zum selben Test.

`conformance/tls/` enthält keine Tests, sondern die Zertifikate für die Tests von `cres.tls`; `embed.py` schreibt sie in die Testprogramme, weil ein Laufzeittest nur sein eigenes Arbeitsverzeichnis kennt (V-14.3; ergänzt am 24.12.2026).

**R-14.2 (Namen).** Dateinamen beginnen mit `a` (akzeptiert), `n` (abgelehnt, „negativ“) oder `l` (Laufzeit), gefolgt von einer Nummer aus mindestens zwei Ziffern und einer kurzen Beschreibung: `n05_return_in_finally.cres`. Eindeutig ist in jedem Verzeichnis der ganze Name; dieselbe Nummer darf mehrmals vorkommen (präzisiert am 24.12.2026). Die Endung `.cres` und der Name `cres.yaml` stehen in Kleinbuchstaben.

## 2. Kopfzeilen und Markierungen

**R-14.3 (Akzeptierte Programme).** Die erste Zeile ist `// Konformitätstest Kapitel N – muss übersetzt werden.` Optional folgt `// Regel: R-x.y, …`. Erwartet das Programm Warnungen, sagt der Kopf das (`// Erwartet: genau eine Warnung, …`), und jede Zeile mit einer Warnung trägt am Ende `// WARNUNG`. Ein akzeptiertes Programm enthält kein `// FEHLER`. Entsprechend beginnen abgelehnte Programme mit `… – muss abgelehnt werden.` und Laufzeittests mit `… – Laufzeit.`; ein kurzer Zusatz ist erlaubt (`muss übersetzt werden und eine Warnung erzeugen.`). Kein Werkzeug wertet diese Zeile aus: Die Art eines Tests bestimmt sein Verzeichnis (präzisiert am 24.12.2026).

Der Kopf eines Tests sind die Kommentarzeilen am Anfang der Datei, bis zur ersten Zeile, die keine ist. Darin steht jeder der Schlüssel `Regel`, `Erwartet`, `Argumente`, `Eingabe` und `Höchstdauer` höchstens einmal, `Erwartet` auch je Modus (R-14.5). Ein Test, dessen Kopf oder Markierungen nicht R-14.2 bis R-14.5 entsprechen, ist nicht bestanden; die Testläufer nennen den Grund, statt den Test auszuführen (ergänzt am 24.12.2026). Fehlt einem Laufzeittest nur die Zeile `Regel`, führen `crescc test` und `cresc test` ihn trotzdem aus: Tests eines anderen Projekts prüfen dessen Verhalten und nicht die Spezifikation.

**R-14.4 (Abgelehnte Programme).** Der Kopf enthält
- `// Regel: R-x.y …` – die erste genannte Regel ist die, deren Fehler erwartet wird, die übrigen erklären den Zusammenhang; sie steht auch vor einem Vorschlag `V-…`;
- `// Erwartet: genau ein Fehler, in der mit FEHLER markierten Zeile (Begründung).`

Genau eine Zeile trägt am Ende `// FEHLER`, in YAML-Dateien eines Projekttests `# FEHLER`. Das Programm enthält sonst keinen Fehler; ohne die markierte Zeile wäre es korrekt oder höchstens unvollständig. Der erwartete Fehler darf ein Syntaxfehler oder ein Fehler einer Direktive sein (etwa für `??=` oder `#define`); dann steht in der Zeile `Erwartet` das Wort `Syntaxfehler` (`… Zeile (Syntaxfehler: ??= gibt es nicht).`), und der erste gemeldete Fehler liegt in der markierten Zeile. Die markierte Zeile darf mehrere Fehler enthalten, wenn der Kopf das sagt (`// Erwartet: je ein Fehler an …`, etwa in `n343_payload_binding_in_switch_over_int`); dann liegt jeder gemeldete Fehler in dieser Zeile, und einer nennt die erwartete Regel. Ein nicht angekündigter Syntaxfehler und ein zweiter Fehler ohne `je ein Fehler` lassen den Test scheitern (präzisiert am 24.12.2026).

**R-14.5 (Laufzeittests).** Der Kopf enthält `// Regel: …` und eine oder zwei Zeilen

```
// Erwartet: Ausgabe "…"; Exit-Code n; Fehlerausgabe enthält "…"
// Erwartet (debug): …
// Erwartet (release): …
```

Ein Laufzeittest startet je Modus in einem frischen, leeren Arbeitsverzeichnis, das er beschreiben darf und das danach gelöscht wird (V-14.3).

Optional legen drei weitere Kopfzeilen fest, womit das Programm gestartet wird (V-14.1):

```
// Argumente: eins zwei
// Eingabe: "a\nb\n"
// Höchstdauer: 10 s
```

Ein Test kann die Kopfzeile `// Seit: M21` (oder einen anderen Meilenstein) tragen: Sie hält fest, mit welchem Meilenstein kam, was der Test braucht. Kein Werkzeug überspringt einen solchen Test; seit M23 wird jede neue Funktion in `crescc` und `cresc` gleichermaßen umgesetzt, und beide führen alle Tests aus.

`Argumente` sind durch Leerzeichen oder Tabulatoren getrennte Wörter, die `main` in `args` erhält; `Eingabe` ist der vollständige Text der Standardeingabe in Anführungszeichen. Fehlen sie, gibt es keine Argumente und eine leere Eingabe. `Höchstdauer` ist eine ganze Zahl von Sekunden ab 1, die ein Lauf je Modus höchstens dauern darf, gemessen vom Start bis zum Ende des Programms ohne das Übersetzen (V-14.4); fehlt sie, gibt es keine Grenze.

Ohne Modus gilt die Erwartung für beide Modi, sonst gibt es für jeden eine Zeile. Sie besteht aus den Teilen `Ausgabe`, `Exit-Code` und `Fehlerausgabe enthält`, getrennt durch `;` außerhalb der Anführungszeichen; `Fehler beim Bauen` allein heißt, dass sich das Programm in diesem Modus nicht bauen lässt (R-15.12). `Ausgabe` ist der vollständige Text der Standardausgabe; Zeilen werden durch `\n` getrennt, der letzte Zeilenumbruch fehlt. In den Texten in Anführungszeichen bei `Erwartet` und `Eingabe` stehen `\n`, `\r` und `\t` für Zeilenvorschub, Wagenrücklauf und Tabulator, `\"` und `\\` für `"` und `\`; andere Folgen mit `\` gibt es nicht (präzisiert am 24.12.2026). `Fehlerausgabe enthält` prüft nur, ob der Text vorkommt, weil Meldungen sonst je Implementierung abweichen dürfen. Fehlt `Ausgabe`, wird die Standardausgabe nicht geprüft. Ein Laufzeittest, der `cres.sync` benutzt, läuft je Modus dreimal (Kapitel 16).

**R-14.6 (Regelabdeckung).** Jede Regel `R-x.y` aus den Kapiteln soll in der Kopfzeile mindestens eines Tests genannt sein, wo es sinnvoll ist in einem akzeptierten und einem abgelehnten. Jede Regel, die eine Implementierung in einer Fehlermeldung nennen kann, ist zudem im Kopf mindestens eines abgelehnten Tests genannt (V-14.5). Der Testlauf (R-14.8) vergleicht die in den Kapiteldokumenten definierten Regeln mit den in Testköpfen genannten und die Regeln aus den Fehlermeldungen im Quelltext von `crescc` und `cresc` mit den Köpfen der abgelehnten Tests; jede Lücke ist ein Fehlschlag, ebenso eine Regel in einer Meldung, die kein Kapitel definiert. Die Regeln der Kapitel 1 und 14 betreffen die Spezifikation und die Testsuite selbst und zählen nicht mit. Regeln, die sich mit einem einzelnen Testprogramm nicht prüfen lassen, stehen mit Begründung in Abschnitt 5, Fehlerregeln ohne abgelehnten Test in Abschnitt 5.1; sie gelten nicht als Lücke. Ein Test darf zudem Teilaussagen des Aussagenkatalogs in der Kopfzeile `// Aussage: R-x.y/a, …` nennen (V-14.7); jede Testpflicht einer katalogisierten Aussage muss ein Test dieser Art erfüllen, der sie nennt (eine Pflicht „angenommen“ auch ein Laufzeittest), und jede Aussage, die ein Test nennt, muss es geben. Der Testlauf prüft beides.

## 3. Konformität

**R-14.7 (Konforme Implementierung).** Eine Implementierung ist konform, wenn sie für jeden Test der Suite in jedem Modus, in dem sie arbeitet, das Erwartete tut:
- akzeptierte Programme übersetzt sie, mit genau den markierten Warnungen und keinen weiteren;
- abgelehnte Programme lehnt sie mit einem Fehler der genannten Regel in der markierten Zeile ab (die Regel darf als Begründung neben der verletzten Regel stehen, V-14.2);
- Laufzeittests führt sie im Debug- und im Releasemodus aus und liefert Ausgabe, Exit-Code und Fehlerausgabe wie erwartet.

Eine Implementierung, die nur einen Modus anbietet, ist für diesen Modus konform. Die Regelnummer eines Fehlers gibt die Implementierung in ihrer Meldung an; der Wortlaut ist frei.

## 4. Werkzeuge und Stand

**R-14.8 (Testläufe).** Diese Werkzeuge prüfen die Testsuite:

| Werkzeug | Prüft |
|---|---|
| `cres-grammar/tools/run_tests.py` | dass alle Testprogramme syntaktisch gültig sind, einschließlich aller Dateien eines Projekttests; dass ein erwarteter Syntaxfehler in der markierten Zeile liegt; die Markierungen und die Köpfe aller Tests (R-14.2 bis R-14.5); die Regelabdeckung (R-14.6) |
| `fr-model/run_tests.py`, `fr-model/fuzz.py` | die Regeln von Kapitel 5 an der Kernsprache FCres, einschließlich Ausführung und Zufallstests |
| `fr-model/compare.py` | dass `crescc` (mit `--impl cresc` auch `cresc`) FCres-Programme, übersetzt nach Abschnitt 7 von Kapitel 5, genauso annimmt oder ablehnt wie das Modell (handgeschriebene und Zufallsprogramme) |
| `crescc test` | Annahme, Ablehnung und Warnungen nach R-14.7. Laufzeittests werden in beiden Modi nativ gebaut und in frischen Arbeitsverzeichnissen ausgeführt. |
| `crescc test --interp` | dasselbe; die Laufzeittests laufen in beiden Modi in der Bytecode-Laufzeit, der Referenz nach R-12.3, einschließlich der Invariantenprüfung. |
| `cresc test` (Rust-Implementierung, die unabhängige Gegenprobe) | dasselbe Urteil je Test wie `crescc test`; Laufzeittests führt der Interpreter von `cresc` in beiden Modi aus. |
| `cres-grammar/tools/variants.py parens`, danach `crescc test --interp` und `cresc test` auf der Kopie | dass jeder Test sein Urteil, seine Ausgabe und seinen Exit-Code behält, wenn Gruppierungsklammern seine Teilausdrücke umgeben (R-8.6); das Werkzeug schreibt eine Kopie von `conformance/`, in der sich nur die Schreibweise ändert (V-14.6) |
| `cres-grammar/tools/spec_check.py` | die Spezifikation selbst (M55): jeder Verweis auf eine Regel, Aussage, Invariante, einen Vorschlag, eine Entscheidung und eine Zeile führt auf etwas, das es gibt; jedes Dokument und seine deutsche Fassung haben dieselben Regeln, Vorschläge, Aussagen, Überschriften, Tabellenzeilen und denselben Code, je Abschnitt gleich viele Absätze und je Absatz ungefähr gleich viele Sätze (seit 24.12.2026); jeder Test, den ein Dokument nennt, existiert |
| `.github/scripts/check.py cli` und `native`, darin `system_check.py` | was kein Testprogramm zeigen kann, weil es außerhalb des Programms geschieht: eine Konsole von Windows mit fremder Codeseite (R-13.21), eine Standardausgabe, die niemand mehr liest (R-13.136), die sich nicht schreiben lässt oder die es nicht gibt (R-13.21), Argumente, Umgebungsvariablen und ein Arbeitsverzeichnis, die kein Text sind (R-12.8, R-13.20, R-13.107), und Prozesse nach einem Programmfehler (R-13.68); die Kommandozeilen der drei Programme, Exit-Codes je Betriebssystem (R-12.9), Warnungen beim Bauen und Ausführen (R-8.1) und die Meldungen der Testläufer zu fehlerhaften Tests (R-14.3) |
| `cres-compiler/combos.py` | die Entscheidungstabellen (V-14.8): jede zulässige Kombination der Dimensionen als Programm, Urteil und Ausgabe in `cresc`, `crescc`, `cresi` und nativ gegen das Referenzmodell `fr-model/places` (`fr-model/places/test_model.py` prüft das Modell an der handgeprüften Tabelle und an den Invarianten). Mit `--shared` (M63) die geteilten Werte (R-4.52, R-4.53, R-4.41): jede Art von `T` (Grundtyp, `string`, Enum ohne Daten, Klasse, Vektor, festes Array, Tupel mit Objekt, kopierbares Tupel, Tupel mit geteiltem Teil, Tupel mit nullbarem Element, Funktionstyp, Enum mit Daten) an jeder Stelle (Variable, Feld, Parameter, Element, Map-Wert, erfasst von einem `own`-Lambda, nullbar, `weak`), ausgeschrieben als `shared X` und in allgemeinem Code als `shared T`; je Fall `same`, der Wert über den zweiten Halter nach einer Änderung über den ersten und `lock()` vor und nach dem letzten Halter, in `cresc`, `cresi` und nativ gegen eine Erwartung aus einem Bit je Art (Identität oder Kopie). Mit `--noop-shared` die Entscheidungstabellen noch einmal für jeden Fall mit kopierbarem Typ, vereinbart als `shared T`: Jedes Urteil und jede Ausgabe ist die ohne `shared` (R-4.52). Mit `--loans` (23.12.2026) die Leihen von Werten, die kein Ort sein müssen (Kapitel 5, 4.2): woher der Wert kommt (Name, Feld, Element, Auswahl, `??`, `?.`, `as`, Ergebnis `ref T`, auch verschachtelt), sein Typ, was ihn benutzt (Argument, Empfänger, Lambda davor oder danach, Vergleich, `same`, Funktionswert, Bereich, Schleife, Kette, `switch`, seit dem 24.12.2026 auch ein Index dahinter, gelesen und geschrieben) und was währenddessen an welchem Ort geändert wird; Urteil, Regel und Ausgabe überall gegen zwei Fragen: Kann der Wert vom geänderten Ort kommen, und hält die Verwendung für diesen Typ eine Leihe (vor `[` nur auf einer Auswahl, R-8.4)? Mit `--returns` (23.12.2026) die Borrows, die eine Methode zurückgibt (Kapitel 5, 4.4): wo der Borrow beginnt (`this`, ein Feld, ein Element, ein Ergebnis, eine Auswahl, hinter `shared`, ein Parameter, eine eigene Variable, ein Zwischenwert), auf welchem Weg er zum `return` kommt (Ort, Aufruf, `ref`-Variable, Schleife, Zerlegung, `case`, Slice, Kette, Auswahl, Kopie), sein Typ und `ref T` oder `ref mut T`; Urteil und Regel gegen vier Fragen: Beginnt er bei `this`, ohne durch einen `shared`-Verweis zu führen? Ist er ein Borrow und keine Kopie? Ist der Ort für `return mut` veränderbar? Hat er dann genau den Typ des Ergebnisses, auch das `?`, wo der Aufrufer den Wert ersetzen kann? Jeder angenommene Fall liest oder schreibt danach überall durch das Ergebnis. Mit `--inferred` (24.12.2026) die Typen, die niemand hinschreibt (R-4.40, R-4.45, R-4.51, R-10.4): welcher Wert (Zahl, Objekt, Vektor, Tupel, `own`-Lambda, `T?`, `null`, ein Aufruf ohne Ergebnis, auch mit `?.`, eine Slice, eine Auswahl zwischen Slice und `null`, ein normales Lambda), worin er steht (allein, in einer Auswahl, als Element eines Tupels oder Vektors, auch geschachtelt, als Ergebnis eines `own`-Lambdas) und wo der Typ abgeleitet wird (`var`, Typargument an einem Parameter mit und ohne `own`, Ergebnis eines Lambdas als Ausdruck oder Block, Stufen und Endoperationen einer Kette, Schleife), dazu Funktionswerte für einen Parameter `own Func<…>` (R-10.16); Urteil und Regel gegen zwei Fragen: Hat der Wert ohne Kontext überhaupt einen Typ? Und wenn er ein Borrow ist, steht er allein an einer Stelle, die ihn halten darf? Mit `--locks` (23.12.2026) dieselben Verwendungen mit Werten aus geteilten Objekten (Kapitel 5, „Sperren für Pfade durch `shared`-Verweise“), die währenddessen ein zweiter Halter ändert oder der gerufene Code selbst (Kopierkonstruktor, `equals`, `compareTo`, Vergleichsfunktion, Funktionswert), auch im Index eines Arguments, das an einem anderen Objekt beginnt: Die Prüfer nehmen jeden Fall an, die Laufzeit bricht mit `BorrowError` ab, wenn es dasselbe Objekt ist und die Verwendung einen Wert dieses Typs leiht, sonst zählt der Wert von vor der Änderung. Die Fälle `lw/…` fragen umgekehrt, was der Index eines Orts selbst tun darf (R-5.17/n): 22 Verwendungen des Orts, zehn Operationen im Index (`replace`, `take`, `++`, `mut`-Argument, Aufruf, Lesen) und acht Halter des Objekts, an das die Operation geht. Je Fall ein Lauf in `cresc`, `cresi` und nativ. Mit `--operands` (24.12.2026) die Auswertung von links nach rechts (R-8.2, R-8.4): Ein späterer Operand ändert den Ort, an dem ein früherer gelesen wurde. Was den Wert benutzt (Argument jeder Aufrufart, Enum-Variante, Tupel, Array, Rechnung, Vergleich, Text, Index, Grenze eines Bereichs, Ziel, `op=`, `replace`), sein kopierbarer Typ, woher er kommt (Variable, Parameter, `ref mut`, Schleife, Feld, Element, Tupelteil, auch in einem Lambda oder von einem erfasst) und wie der spätere Operand den Ort ändert (`++`, `replace`, `take`, `mut`-Argument, Lambda, Auswahl); die Ausgabe überall gegen das Modell: Die Verwendung sieht den Wert von vor der Änderung, was danach gelesen wird, den neuen. Mit `--aborts` (24.12.2026) die fertigen Werte beim Abbruch (R-9.11): Zwei eigene Werte warten auf ihre Übergabe an einen Aufruf, ein Literal, ein `return` oder ein Ziel, und ein späterer Teil wirft (oder keiner, oder erst der Gerufene). Wie sie verwendet werden, was sie sind (neues Objekt, Variable, Ergebnis, Verweis, nullbar, Tupel, Vektor, Funktionswert), was scheitert und wo die Anweisung steht; jeder Destruktor schreibt in ein Protokoll, das mit dem Modell verglichen wird |
| `cres-compiler/mutate_checker.py` | die Testsuite selbst (M55): gezielte Änderungen an den Funktionen für Orte, Schreibrecht, Besitz und Flussanalyse beider Prüfer; eine Änderung, die kein Fall von `combos.py` und kein Konformitätstest bemerkt, ist eine Lücke der Tests oder steht begründet als äquivalent in einer Liste |
| `cres-compiler/faults.py` | die Werkzeuge selbst (M58, V-14.11): setzt jeden Fehler des Katalogs in eine Kopie ein, prüft mit `--check`, dass die Tests seiner Behebung scheitern, und lässt mit `--run` die Werkzeuge ohne diese Tests laufen, zuerst das im Eintrag genannte (`tool:`), dann das billigste (`combos.py`, der Prüfmodus von `cresi` nach T-4.8, `fuzz_lang.py --profile alias`, `compare_c.py` unter AddressSanitizer, `fuzz_lang.py`, `combos.py --locks`, `combos.py --operands` und `combos.py --aborts`); nur der Exit-Code 1 eines Werkzeugs ist ein Fund (0: keiner, 2: ein Fehler des Werkzeugs selbst); ein Werkzeug, das an seiner Zeitgrenze abbricht, hat keinen Fund, und ein Fehler, den kein Werkzeug fand, weil eines scheiterte, zählt weder als gefunden noch als nicht gefunden; berichtet, welches Werkzeug ihn nach wie viel Zeit fand |
| `cres-compiler/mutate_codegen.py` | die Testsuite für die Codeerzeugung (M58): gezielte Änderungen an den Funktionen von `CGen` und `VmLower`, die entscheiden, was weggelassen werden darf (eine Sicht oder einen Pfad halten, zählen, sperren, ein Ziel neu bestimmen, die Reihenfolge der Freigabe); getötet ist ein Mutant, wenn die Laufzeittests (nativ, unter AddressSanitizer oder in `cresi` im Prüfmodus), `combos.py` oder ein fester Satz Seeds von `fuzz_lang.py --profile alias` abweichen (Exit-Code 1; eine Zeitgrenze oder ein Fehler des Werkzeugs entscheidet nichts); jede Stufe muss mit den unveränderten Quellen bestehen (die teuren werden geprüft, wenn sie zum ersten Mal einen Mutanten töten), und Quellen und Tests werden für jeden Lauf neu kopiert; gleichwertige Mutanten stehen begründet in derselben Liste wie bei `mutate_checker.py` |

**Stand.** Die Zahl der Tests und die Abdeckung je Kapitel geben die Werkzeuge bei jedem Lauf aus: `run_tests.py` nennt je Kapitel die Regeln mit Test, `crescc test` und `cresc test` nennen die Zahl der Tests. Die Tabelle mit dem Stand vom 21.11.2026, die hier stand, ist deshalb am 24.12.2026 entfallen. Projekttests zählen als ein Test. Jede Regel der Kapitel 4 bis 13, 15 und 16 ist in mindestens einem Testkopf genannt oder in Abschnitt 5 begründet.

## 5. Regeln ohne eigenen Test

Diese Regeln lassen sich nicht mit einem einzelnen Testprogramm prüfen (R-14.6). Der Testlauf liest die Tabelle und zählt sie nicht als Lücke.

| Regel | Begründung |
|---|---|
| R-8.11 | Verweis auf die Kapitel 4, 6, 7 und 10; geprüft durch deren Tests |
| R-8.28 | Verweis auf Kapitel 9; geprüft durch dessen Tests |
| R-11.31 | `publish` und `withdraw` sind Befehle und keine Programme; geprüft von `.github/scripts/check.py registry` (Kapitel 11, Abschnitt 8) |
| R-11.22 | Ausblick, in Version 1 nicht umgesetzt; eine Zwischenrepräsentation wäre zudem nicht beobachtbar (R-12.4) |
| R-11.33 | Protokoll eines Verzeichnisses im Netz; geprüft von `.github/scripts/check.py registry-net` |
| R-11.34 | Protokoll der Ereignisse; geprüft von `.github/scripts/check.py registry-net` (Inhalt, Neuaufbau durch `serve`) |
| R-11.35 | Zwischenspeicher des Compilers; geprüft von `.github/scripts/check.py registry-net` |
| R-11.36 | Prüfungen des Protokolls; geprüft von `.github/scripts/check.py registry-net` (umgeschriebenes Protokoll, veränderte Datei) |
| R-11.37 | Übersetzen ohne Netz; geprüft von `.github/scripts/check.py registry-net` |
| R-11.38 | `crescc registry serve` ist ein Befehl, kein Programm; geprüft von `.github/scripts/check.py registry-net` |
| R-12.1 | Begriffsbestimmung |
| R-12.2 | durch R-14.7 abgedeckt: jeder Test gilt für beide Modi |
| R-12.3 | betrifft die Entwicklung der Implementierung, nicht ein Programm |
| R-12.12 | Zusammenfassung von Kapitel 16; durch dessen Tests abgedeckt |
| R-13.2 | betrifft die Versionierung der Bibliothek, nicht ein Programm |
| R-15.16 | Grenze der Zusagen für C-Code; abgedeckt durch den Vergleich beider Modi in allen Laufzeittests von Kapitel 15 |
| R-15.17 | durch R-14.7 abgedeckt: jeder Laufzeittest von Kapitel 15 gilt für beide Modi |
| R-16.21 | wiederholt R-12.10 für jeden Thread; ein Stapelüberlauf wird nicht getestet (R-12.10) |

### 5.1 Fehlerregeln ohne abgelehnten Test

Diese Regeln nennen `crescc` oder `cresc` in einer Fehlermeldung, ohne dass ein abgelehnter Test sie auslösen kann (R-14.6, V-14.5).

| Regel | Begründung |
|---|---|
| R-11.1 | gemeldet, wenn eine Quelldatei nicht lesbar ist; die Testsuite enthält nur gültiges UTF-8, weil ihre Werkzeuge jede Datei als UTF-8 lesen |
| R-15.12 | eine fehlende C-Bibliothek ist ein Fehler beim Bauen im Releasemodus, nicht bei der Prüfung; abgedeckt durch die Laufzeittests von Kapitel 15 |
