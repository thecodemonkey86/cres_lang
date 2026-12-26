# Prüfbefunde zu Cres vom 23. Dezember 2026

Geprüft wurden die Spezifikation, der Compiler `crescc`, der Interpreter `cresi` und die Gegenprobe `cresc`, jeweils auf dem Stand `23bc288` (`master`, 22. Dezember 2026). Bei der Prüfung blieben Quelltext, Spezifikation und Tests unverändert. Behoben wird seit dem 23. Dezember 2026 in Paketen; wie der Stand vermerkt ist, steht in Abschnitt 1 unter „Stand der Behebung“.

## 1. Lesehilfe

**Aufbau.** Abschnitt 2 fasst zusammen, Abschnitt 3 ist die Übersicht als Tabelle, Abschnitt 4 enthält jeden Befund einzeln. Was beim Beheben dazukam, steht in Abschnitt 9. Die Teile A bis J richten sich danach, wo die Ursache liegt. Darin stehen Pakete, die sich vermutlich gemeinsam beheben lassen, und in jedem Paket die schweren Befunde zuerst.

**Schwere.**

- *schwer*: Ein angenommenes Programm stürzt ab, greift auf freigegebenen oder fremden Speicher zu, rechnet still falsch, verliert Daten oder endet nie. Oder ein gewöhnliches gültiges Programm scheitert in `crescc` oder `cresi`.
- *mittel*: Ein sinnvolles Programm wird zu Unrecht abgelehnt, Werte werden nie freigegeben, eine Prüfung fehlt ohne Folgen für den Speicher, oder die Umsetzungen weichen in seltenen Fällen voneinander ab.
- *niedrig*: seltene Fälle, falsche oder ungenaue Meldungen, Laufzeit in Randfällen, Lücken im Text ohne praktische Folge.
- *redaktionell*: nur Text.

Fehler, die nur in `cresc` stecken, sind höchstens *mittel*, weil `cresc` die Gegenprobe ist. Was allein vom Zeitablauf zwischen Threads abhängt, ist nach der Folge eingestuft, nicht nach der Häufigkeit.

**Betrifft.** *Prüfer* heißt: beide Prüfer (`Checker.cres` und `body.rs` samt Flussanalyse und Ketten-Umschreibung) urteilen gleich falsch, also sind alle Umsetzungen betroffen. *alle* heißt: `cresc`, `cresi` und nativ verhalten sich zur Laufzeit gleich falsch. *nativ*, *cresi*, *cresc* und *crescc* (Werkzeuge) nennen die betroffene Umsetzung. *verschieden* heißt: Die Umsetzungen weichen voneinander ab, und die Spezifikation sagt nicht, welche recht hat. *Regel* heißt: Zuerst ist eine Entscheidung zur Spezifikation nötig.

**Beleg.** Jeder Befund ist zweimal geprüft: beim Finden und noch einmal beim Zusammenstellen dieser Datei, als Programm ausgeführt oder am Text und Quelltext nachgelesen. Wie oft ein Wettlauf auftritt, steht beim Befund. Zeiten und Trefferzahlen großer Zufallsreihen stammen meist aus einem einzigen Lauf. Was nur gelesen und nicht ausgeführt wurde, ist beim Befund so gekennzeichnet.

**Programme.** Die Programme in Abschnitt 4 sind vollständige einzelne Dateien, wenn sie ein `main` haben. Beginnt ein Codeblock mit `//-- pfad`, enthält er mehrere Dateien eines Projekts. Wie man sie ausführt, steht in Abschnitt 8. „ASan“ steht für den nativen Bau mit AddressSanitizer.

**Vorschläge** sind nicht erprobt. Stellenangaben wie `CGen.cres:4711` gelten für den genannten Stand.

**Stand der Behebung.** Ein erledigter Befund trägt in der Übersicht (Abschnitt 3) **[behoben]** vor dem Titel und in Abschnitt 4 als ersten Punkt eine Zeile „Stand …“: was geändert ist, welche Tests es prüfen, was offen blieb und ob es eingecheckt ist. Alle anderen Befunde sind offen. Entscheidungen stehen in Abschnitt 2 bei der jeweiligen Frage; sie gelten, sind aber erst umgesetzt, wenn der zugehörige Befund als behoben vermerkt ist. Der Text eines behobenen Befunds bleibt, wie er war: Er beschreibt den Stand `23bc288`.

## 2. Zusammenfassung

422 Befunde: 105 schwer, 140 mittel, 158 niedrig, 19 redaktionell.

| Teil | schwer | mittel | niedrig | redaktionell | gesamt |
|---|---:|---:|---:|---:|---:|
| A – Prüfer (in `crescc` und `cresc` gleich, also in allen Umsetzungen) | 41 | 29 | 19 |  | 89 |
| B – Freigabe, Abwickeln und Sperren | 7 | 12 | 5 |  | 24 |
| C – Nativer Code und C-Laufzeit | 20 | 3 | 6 |  | 29 |
| D – Interpreter `cresi` | 18 | 6 | 2 |  | 26 |
| E – Gegenprobe `cresc` |  | 14 | 3 |  | 17 |
| F – Standardbibliothek | 14 | 25 | 25 |  | 64 |
| G – Threads und C-Anbindung | 2 | 11 | 15 |  | 28 |
| H – Lexer, Parser und Meldungen |  | 5 | 18 |  | 23 |
| I – Werkzeuge | 3 | 29 | 33 | 1 | 66 |
| J – Spezifikation: Lücken, Ungenauigkeiten, Widersprüche |  | 6 | 32 | 18 | 56 |

### Die Muster hinter den schweren Befunden

1. **Fehlende Leihen (A1).** Ist ein Argument eine Auswahl (`b ? x : y`, `x ?? y`), der Gegenstand eines `switch` ein Borrow-Ergebnis oder das Argument ein Lambda, merkt sich der Prüfer keine Leihe. Das Programm wird angenommen und greift auf Freigegebenes zu ([PB-001](#pb-001), [PB-002](#pb-002), [PB-003](#pb-003), [PB-004](#pb-004), [PB-005](#pb-005)).
2. **Typfehler ohne Meldung (A2).** Bekommt ein Ausdruck einen Fehlertyp oder einen unzulässigen abgeleiteten Typ, ohne dass jemand etwas meldet, prüft danach niemand mehr. So entstehen Typverwechslungen und Lambdas, die ihre Variablen überleben ([PB-013](#pb-013), [PB-014](#pb-014), [PB-015](#pb-015), [PB-016](#pb-016), [PB-017](#pb-017), [PB-018](#pb-018)).
3. **Flussanalyse (A4).** `finally`, `throw` im `try`, `take` in Lambdas und Bedingungen sowie Schleifen mit mehr als sechs Durchläufen der Analyse führen zu Zugriffen auf verschobene oder leere Variablen ([PB-027](#pb-027), [PB-028](#pb-028), [PB-029](#pb-029), [PB-030](#pb-030), [PB-031](#pb-031), [PB-032](#pb-032)).
4. **Überladen und Überschreiben (A7).** `==`, `<`, die Bibliothek und virtuelle Aufrufe wählen bei mehreren `equals`, `compareTo` oder generischen Fassungen die falsche Methode; `as` und `catch` beachten Typargumente nicht ([PB-052](#pb-052), [PB-053](#pb-053), [PB-054](#pb-054)).
5. **Nativ zu spät gelesen (Teil C).** Ein schon ausgewerteter Operand bleibt eine Sicht oder ein C-Ausdruck und wird erst nach dem nächsten Aufruf gelesen ([PB-114](#pb-114), [PB-115](#pb-115), [PB-116](#pb-116), [PB-117](#pb-117), [PB-125](#pb-125), [PB-124](#pb-124)).
6. **`cresi`: Register und Orte (Teil D).** Ein späteres Argument überschreibt ein früheres, und der Endwert eines `mut`-Arguments landet am falschen Ort oder geht verloren ([PB-148](#pb-148), [PB-149](#pb-149), [PB-152](#pb-152), [PB-153](#pb-153), [PB-154](#pb-154), [PB-151](#pb-151), [PB-155](#pb-155)). Gewöhnliche Lambdas und Ketten, die eine `case`-Bindung benutzen, brechen ab ([PB-145](#pb-145)). Ausdrücke mit etwa 30 Operanden hängen ([PB-143](#pb-143)).
7. **Fehlende Sperren zur Laufzeit (Teil B).** `==`, `contains`, `copy` und `sortBy` rufen Cres-Code, ohne ihre Operanden hinter `shared` zu sperren ([PB-094](#pb-094), [PB-095](#pb-095), [PB-096](#pb-096)).
8. **Datenverlust bei Dateien (F3).** `moveFile` löscht das Ziel, auch wenn die Quelle fehlt; `SaveFile` ist unter Windows nicht atomar; Schreib- und Lesefehler bleiben nativ unbemerkt; `copyFile` auf sich selbst leert die Datei ([PB-207](#pb-207), [PB-208](#pb-208), [PB-209](#pb-209), [PB-210](#pb-210), [PB-211](#pb-211), [PB-212](#pb-212)).
9. **Prozesse (F4).** Argumente an Batchdateien werden als Befehl ausgeführt, Programme werden zuerst im Arbeitsverzeichnis gesucht, Kindprozesse erben offene Dateien ([PB-226](#pb-226), [PB-227](#pb-227), [PB-228](#pb-228)).
10. **Threads (A8, C2, F5, G).** `Map` und `Set` gelten immer als übertragbar, die monotone Uhr und `static const` haben beim ersten Zugriff ein Datenrennen ([PB-072](#pb-072), [PB-130](#pb-130), [PB-129](#pb-129), [PB-240](#pb-240)).
11. **Werkzeuge (Teil I).** `crescc cache clean` löscht fremde Dateien, `crescc fmt` zerstört andere Dateiarten, Umbenennen im Editor ändert still das Verhalten ([PB-321](#pb-321), [PB-335](#pb-335), [PB-341](#pb-341)).

Ein großer Teil der Muster 1 bis 4 entgeht der Gegenprobe, weil `cresc` dieselben Regeln gleich umsetzt. Muster 6 wiegt schwer, weil R-12.3 `cresi` zur Referenz macht.

### Fragen, die zuerst zu entscheiden sind

An diesen Punkten legt die Spezifikation das Verhalten nicht oder widersprüchlich fest. Die Behebung hängt von der Antwort ab.

- **Konstruktoren:** Darf ein Basiskonstruktor virtuelle Methoden rufen, bevor die Felder der Unterklasse gesetzt sind, und ein Feldinitialisierer `this` benutzen? ([PB-020](#pb-020), [PB-021](#pb-021))
  - **Entschieden am 23.12.2026 (PB-020):** Reihenfolge wie in Swift. Die Klasse setzt zuerst ihre eigenen Felder, danach läuft der Basiskonstruktor; ändert R-7.6, R-7.8 und V-14 (Destruktor der Basis nach abgebrochenem Konstruktor der Unterklasse). Gemessen: 30 Konstruktoren mit `: base(…)` in Compiler, Standardbibliothek und Bibliotheken, 66 in Tests.
  - **Entschieden am 23.12.2026 (PB-021):** Ein Feldinitialisierer liest nur schon gesetzte Felder: weiter oben stehende mit Initialisierer. Geerbte Felder fallen wegen der Reihenfolge aus PB-020 weg. Spätere Felder, eigene Methoden und die Weitergabe von `this` sind ein Fehler beim Übersetzen. Trifft kein vorhandenes Programm.
  - **Entschieden am 23.12.2026 (PB-020, Schreibweise):** `: base(…)` bleibt im Kopf. Der Basiskonstruktor läuft, sobald alle eigenen Felder gesetzt sind: vor der ersten Anweisung des Rumpfs, wenn alle schon einen Wert haben, sonst nach der Anweisung (auf der obersten Ebene des Rumpfs), die das letzte setzt. Dasselbe gilt für den parameterlosen Basiskonstruktor, wenn kein `: base(…)` dasteht. Vorher sind nur die eigenen Felder nutzbar, danach alles. Die Argumente von `: base(…)` werden erst zu diesem Zeitpunkt ausgewertet (eigene Festlegung, folgt aus der Antwort); für `copy` in Unterklassen gilt dasselbe (R-7.10).
- **Funktionswerte:** Was gilt, wenn ein Funktionswert ersetzt wird, während er läuft oder seine Argumente ausgewertet werden: halten, sperren oder verbieten? ([PB-005](#pb-005))
  - **Entschieden am 23.12.2026 (PB-005):** Leihen und sperren. Der Funktionswert ist während des Aufrufs geliehen wie ein Empfänger (R-5.10), einschließlich der Auswertung der Argumente; liegt er in einem `shared`-Objekt, ist es so lange lesend gesperrt (`BorrowError`). Trifft kein vorhandenes Programm. Umgesetzt.
  - **Entschieden am 23.12.2026 (PB-003):** Ein gewöhnliches Lambda als Argument leiht für den Aufruf alles, was es benutzt, auch Werte kopierbarer Typen wie `i64` und `string` (R-10.7); spätere Argumente sehen diese Leihen. Damit lehnt der Prüfer auch die Programme aus PB-125 ab. Gemessen: ch08 `l43` Zeile 61 und `l48` Zeilen 107 und 109, sonst kein vorhandenes Programm. Umgesetzt.
- **Abbruch mitten in einem Ausdruck:** Was wird freigegeben, wenn ein späteres Argument, ein `finally`-Block, ein Kopierkonstruktor oder ein Destruktor wirft? R-9.11 nennt nur Variablen. ([PB-090](#pb-090), [PB-098](#pb-098), [PB-099](#pb-099), [PB-110](#pb-110))
  - **Entschieden am 23.12.2026 (PB-090, PB-098, PB-099):** R-9.11 wird ergänzt. Jeder fertige eigene Wert, der noch nicht übergeben ist (Argumente, Teile von Literalen, der schon berechnete Rückgabewert, fertige Teile einer Kopie), wird beim Abbruch freigegeben, der zuletzt entstandene zuerst und vor den Variablen des Blocks.
  - **Entschieden am 23.12.2026 (PB-110):** Verlässt eine Exception einen Destruktor, gibt das Objekt seine Felder und seine Basisklasse noch frei, `clear()` auch die übrigen Elemente; danach endet das Programm mit Exit-Code 2. Erst ein zweiter Fehler beim Aufräumen beendet es sofort (R-9.14).
- **`return` eines Borrows aus `try`**, dessen `finally`-Block die Quelle ändert ([PB-009](#pb-009))
  - **Entschieden am 23.12.2026 (PB-009):** `finally` zählt als Verwendung nach dem `return`; ein Schreibzugriff auf den zurückgegebenen Ort ist ein Fehler beim Übersetzen. Trifft kein vorhandenes Programm. Umgesetzt.
- **Blockende:** Enden Sperren vor oder nach der Freigabe der Variablen? Wann enden die Zwischenwerte aus dem Kopf einer `for`-Schleife? ([PB-101](#pb-101), [PB-100](#pb-100))
  - **Entschieden am 23.12.2026 (PB-101):** Variablen und Sperren enden gemeinsam in umgekehrter Reihenfolge ihrer Deklaration, wie im Kalkül (E-Block) und heute in cresi. R-9.11 nennt beides in einem Punkt; nativ und cresc werden angepasst.
  - **Entschieden am 23.12.2026 (PB-100):** Der Anfangsteil einer `for`-Schleife ist eine eigene Anweisung; seine Zwischenwerte enden vor der ersten Prüfung der Bedingung, wie heute in cresi. Nativ und cresc werden angepasst.
- **`mut` neben Besitzformen, nullbaren Werten und Enums:** erlauben, verbieten oder anders deuten? ([PB-042](#pb-042), [PB-043](#pb-043), [PB-040](#pb-040))
  - **Entschieden am 23.12.2026 (PB-040, PB-042, PB-043):** Über einen `mut`-Borrow (Parameter, `ref mut`-Variable, Schleifen- und `case`-Bindung, Ergebnis `ref mut T`, Zustand von `Mutex`/`RwLock`) lassen sich Werte jedes kopierbaren Typs (R-5.26) ersetzen, mit Zuweisung, `replace` und `take`: auch `i32?`, Enums ohne Daten, Tupel daraus, `shared T` und `weak T`. `mut shared P` ist der Ort des Verweises, das Objekt wird dabei nicht gesperrt. Alles andere (Objekte, Vektoren, Arrays, Funktionswerte, Enums mit Daten, Tupel mit solchen Teilen) ist überall ein Fehler nach R-8.19, auch an einem Ergebnis `ref mut T`. Trifft kein vorhandenes Programm.
- **Zerlegung `for ((K k, shared D x) : m)`:** Hält `x` einen eigenen Verweis oder nur eine Lesesperre? ([PB-108](#pb-108))
  - **Entschieden am 23.12.2026 (PB-108):** Ein als `shared D x` (oder mit `var` dieses Typs) geschriebener Teil hält einen eigenen Verweis und sperrt nichts, wie die einfache Schleifenvariable. Mit `D x` bleibt die Lesesperre.
- **`static const` mit geteiltem Wert** ist seit M63 veränderbarer globaler Zustand ([PB-039](#pb-039))
  - **Entschieden am 23.12.2026 (PB-039):** Eine `static const` darf kein `shared` und kein `weak` enthalten, auch nicht in einem Teil (R-7.3). Trifft kein vorhandenes Programm.
- **C-Rückrufe auf fremden Threads:** Müssen die erfassten Werte übertragbar sein? ([PB-073](#pb-073))
  - **Entschieden am 23.12.2026 (PB-073):** Ein an C übergebener Rückruf (geliehen oder `own`) und sein `release` laufen nur auf dem Thread, der ihn übergeben hat; sonst `NativeError` (R-15.27, V-15.18). Erfasst werden darf weiter alles. Trifft kein vorhandenes Programm.
- **Abbruch von Threads:** Laufen Destruktoren und `finally`-Blöcke dabei zu Ende? ([PB-104](#pb-104), [PB-250](#pb-250), [PB-251](#pb-251))
  - **Entschieden am 23.12.2026 (PB-104):** In Destruktoren und `finally`-Blöcken liegt keine Abbruchstelle; der Abbruch kommt an der ersten danach (R-16.6). PB-250 und PB-251 sind Umsetzungsfehler gegen R-16.6 und brauchten keine Entscheidung.
- **`ThreadPool.wait()` und `RwLock.read`:** Regel oder Umsetzung ändern? ([PB-253](#pb-253), [PB-254](#pb-254))
  - **Entschieden am 23.12.2026 (PB-253):** Die Regel wird angepasst (R-16.26): `wait()` wartet, bis keine Aufgabe des Pools mehr läuft oder wartet, auch keine später angenommene.
  - **Entschieden am 23.12.2026 (PB-254):** Die Regel wird angepasst (R-16.42, R-16.19): Wartende Schreiber haben Vorrang vor neuen Lesern.
- **Ketten:** Wird eine Funktionsvariable einmal vor der Schleife oder je Element gelesen, und ist die Quelle von `concat` geliehen? ([PB-011](#pb-011), [PB-010](#pb-010))
  - **Entschieden am 23.12.2026 (PB-010, PB-011):** Funktionsvariablen einer Stufe und die Quelle von `concat` sind bis zum Ende der Kette geliehen, wie die erste Quelle; eine Änderung ist ein Fehler (R-5.17, R-13.110). Gemessen für beides: kein vorhandenes Programm betroffen. Umgesetzt.
- **`replace(mut ziel, wert)`:** Welche Teilausdrücke zuerst? ([PB-300](#pb-300))
  - **Entschieden am 23.12.2026 (PB-300):** Zuerst die Teilausdrücke des Ziels, dann der Wert, dann der Austausch, wie bei der Zuweisung (R-8.4); für `take` gilt dasselbe sinngemäß. Alle drei Umsetzungen werden geändert.
- **Zahlen als Text:** Welche der gleich kurzen Darstellungen gewinnt? ([PB-188](#pb-188), [PB-186](#pb-186))
  - **Entschieden am 23.12.2026 (PB-186, PB-188):** Von mehreren gleich kurzen Texten gilt der nächstgelegene, bei Gleichstand der mit gerader letzter Ziffer (R-13.11). cresc wird im Gleichstand angepasst; cresi und nativ suchen auch an Zweierpotenzen den kürzesten.
- **Dateien unter Windows:** offene Dateien löschen, lange Pfade, UNC-Pfade, Elternpfad der Wurzel ([PB-217](#pb-217), [PB-216](#pb-216), [PB-215](#pb-215), [PB-213](#pb-213))
  - **Entschieden am 23.12.2026 (PB-217, PB-216):** Cres öffnet Dateien unter Windows so, dass Löschen, Umbenennen und Ersetzen möglich bleibt (`FILE_SHARE_DELETE`); Pfade über 260 Zeichen gehen überall (intern `\\?\`). Beides kommt in die Regeln R-13.19/R-13.20, cresi und nativ werden angepasst.
  - **Festgelegt am 23.12.2026 (PB-213, PB-215), keine Auswahl nötig:** `Path::parent` behält die Wurzel (`/a` → `/`, `C:/Windows` → `C:/`; der Elternpfad einer Wurzel ist die Wurzel selbst), UNC-Pfade behalten ihre Freigabe wie heute in cresc.
  - **Entschieden am 23.12.2026 (zu PB-207):** `File::moveFile` benennt nur um und ersetzt ein vorhandenes Ziel in einem Schritt, ohne Parameter dafür. Liegen Quelle und Ziel auf verschiedenen Laufwerken oder Dateisystemen, wirft es in allen Umsetzungen `IOException`; dorthin verschiebt man mit `copyFile` und `delete` (R-13.31). Umgesetzt.
- **Speichermangel:** `OutOfMemoryError` steht in drei Kapiteln und in keiner Umsetzung ([PB-371](#pb-371))
  - **Entschieden am 23.12.2026 (PB-371):** Die Regel wird umgesetzt: Meldung `OutOfMemoryError`, Exit-Code 2, ohne Aufräumen (R-12.10).
- **`own` in Typen:** überall erlauben oder nur an Parametern und Lambdas? ([PB-288](#pb-288))
  - **Entschieden am 23.12.2026 (PB-288):** `own` bleibt erlaubt, wo ein Wert besessen wird (Parameter, Rückgabetyp, Felder, Variablen, Typargumente, auch vor kopierbaren Typen ohne Wirkung wie in `(own i64 acc, i64 x) => …`). Vor einer Schleifenvariable, hinter `as`, in `cast<…>` und neben `mut` ist es ein Fehler. Outline 3.4, Kopf von `Cres.g4` und Designentscheidungen werden berichtigt.
- **Vergleiche, `copy(x)` und Argumente hinter `shared`** (beim Beheben von A1 aufgekommen): Sperren sie das ganze Objekt, auch wenn der gerufene Code nur ein anderes Feld ändert? ([PB-004](#pb-004), [PB-094](#pb-094), [PB-095](#pb-095))
  - **Entschieden am 23.12.2026 (PB-004, PB-094, PB-095):** Ja, wie die ausgeschriebene Methode (`a == b` wie `a.equals(b)`). Der Preis ist bekannt: `x.current == y.next()` endet mit `BorrowError`, auch wenn `next()` nur einen Zähler im selben Objekt erhöht. Ausweg: den Wert vorher in eine Variable legen. Umgesetzt.

- **Argumente und Schleifenquellen hinter `shared`** (beim Beheben von A1 aufgekommen): Sperrt auch ein Methodenaufruf erst, wenn der Wert des Arguments feststeht? ([PB-423](#pb-423))
  - **Entschieden am 23.12.2026 (PB-423):** Ja, eine Regel für alle Aufrufe und Schleifen, wie bei Konstruktoren und Funktionswerten und im Modell. `f(k.next(), k.p)` und `f(mut k.bs[0..k.count()])` laufen dann, statt mit `BorrowError` zu enden. Umgesetzt.
- **Rückgabe von Borrows** ([PB-012](#pb-012)): Was darf eine Methode mit dem Ergebnis `ref T` außer einem Pfad ab `this` zurückgeben?
  - **Entschieden am 23.12.2026 (PB-012):** Alle vier Formen, solange der Borrow von `this` ausgeht: eine Variable (Schleifenelement, `ref`-Variable), das Ergebnis eines weiteren Borrow-Aufrufs (`return map.get(k);`), `null` bei `ref T?` und eine Auswahl.

### Vorschlag für die Reihenfolge

1. Die Fragen oben, weil sie die Prüfer, beide Laufzeiten und den Lean-Teil betreffen können. **Entschieden am 23.12.2026.**
2. Kleine Eingriffe gegen große Schäden, voneinander unabhängig: [PB-207](#pb-207), [PB-211](#pb-211), [PB-321](#pb-321), [PB-335](#pb-335), [PB-130](#pb-130), [PB-143](#pb-143), [PB-030](#pb-030), [PB-072](#pb-072). **Erledigt am 23.12.2026, zusammen mit [PB-208](#pb-208); eingecheckt als d615ec2.**
3. Die Prüfer: A1, A2 und A4, danach A5 bis A8. Jede Änderung zugleich in `cresc`, mit neuen Tests in `conformance` und neuen Mustern in `combos.py`. **A1 behoben am 23.12.2026 ([PB-001](#pb-001) bis [PB-011](#pb-011), dazu [PB-081](#pb-081), [PB-094](#pb-094), [PB-095](#pb-095), [PB-096](#pb-096), [PB-125](#pb-125)), eingecheckt als 9cb3353. [PB-423](#pb-423) (dabei neu gefunden) behoben, eingecheckt als 64586c6. [PB-012](#pb-012) mit [PB-425](#pb-425) und [PB-399](#pb-399) behoben, eingecheckt als 7ee07de. A2 behoben am 24.12.2026 ([PB-013](#pb-013) bis [PB-019](#pb-019)), eingecheckt als 0769920, danach [PB-431](#pb-431), eingecheckt als 44d7411.**
4. Nativer Code (C1, C2) und `cresi` (Teil D), am besten je Ursache statt je Befund (Abschnitt 5).
5. Freigabe und Sperren (Teil B), Dateien und Prozesse (F3, F4), Threads und C (Teil G).
6. Werkzeuge (Teil I), Gegenprobe (Teil E), Meldungen (Teil H) und Text (Teil J).

**Stand am 25.12.2026: Alle Befunde sind behoben, zwei davon überholt ([PB-117](#pb-117), [PB-263](#pb-263)).** Der Rest von 3 und die Punkte 4 bis 6 sind in Paketen behoben, die je einen Teil der Befunde umfassen; welcher Commit einen Befund behebt, steht bei ihm. [PB-264](#pb-264) und [PB-267](#pb-267) kamen mit M64, das seit dem 25.12.2026 in `master` ist.

**M65 und M66 (24.12.2026).** Beide Meilensteine stehen im Umsetzungsplan; die Regeln F-28 bis F-32 sind entschieden (Entwurfsentscheidungen §24n). Zuerst sollten die folgenden Befunde auf sie warten. Der Auftrag vom selben Tag, alle übrigen Befunde zu beheben, ist jünger: Auch sie sind einzeln behoben, ihre Regeln sind die aus F-29, F-31 und F-32, und M65 und M66 haben entsprechend weniger zu tun (Umsetzungsplan). Die Zuordnung von damals:

- **M65** sollte [PB-085](#pb-085) und [PB-300](#pb-300) beheben und nach dem Rest von A4 beginnen, weil beide `replace`, `take` und die Zuweisung in den Prüfern ändern. Zu beachten waren dabei [PB-427](#pb-427) und [PB-428](#pb-428). [PB-431](#pb-431) ist davor eigens behoben (24.12.2026).
- **Auf die Entscheidung nach Stufe 1 von M66** sollten 17 schwere Befunde warten, hier nach den Gruppen aus M66: (a) Operanden: [PB-037](#pb-037), [PB-114](#pb-114), [PB-115](#pb-115), [PB-116](#pb-116), [PB-117](#pb-117), [PB-124](#pb-124), [PB-144](#pb-144), [PB-148](#pb-148), [PB-149](#pb-149) und [PB-158](#pb-158); (b) Ziele: [PB-159](#pb-159); (c) Endwerte von `mut`-Argumenten: [PB-119](#pb-119), [PB-121](#pb-121), [PB-152](#pb-152), [PB-153](#pb-153) und [PB-154](#pb-154); (e) Schleifen: [PB-122](#pb-122). Dazu kommt Gruppe (f), die Freigabe beim Abbruch: [PB-090](#pb-090), [PB-098](#pb-098), [PB-099](#pb-099), [PB-100](#pb-100) und [PB-101](#pb-101).
- **Offen** war, ob [PB-145](#pb-145), [PB-146](#pb-146), [PB-147](#pb-147) und [PB-150](#pb-150) (erfasste Variablen) dazugehören.
- Alle übrigen Befunde zu nativem Code und `cresi` galten als Einzelfehler.

**Stand am 26.12.2026:** Stufe 1 von M66 ist umgesetzt. Wieder eingesetzt, zeigt der Vergleich 14 der 17 zugeordneten Befunde; die Gründe für [PB-117](#pb-117), [PB-119](#pb-119) und [PB-152](#pb-152) stehen im Umsetzungsplan. Er fand außerdem vier neue Fehler, ein fünfter fiel bei den Mutanten auf; alle sind behoben. Die erfassten Variablen ([PB-145](#pb-145), [PB-146](#pb-146), [PB-147](#pb-147), [PB-150](#pb-150)) gehören nicht zum Ablauf. Stufe 2 folgt nach dem Maßstab des Plans nicht.

## 3. Übersicht

Jede Nummer führt zum Befund in Abschnitt 4. Die Titel sind hier teils gekürzt.

### Teil A – Prüfer (in `crescc` und `cresc` gleich, also in allen Umsetzungen)

**A1 Fehlende Leihen: angenommene Programme greifen auf freigegebenen Speicher zu**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-001](#pb-001) | schwer | Prüfer | **[behoben]** Auswahl `b ? x : y`, `x ?? y` oder Pfad hinter `(x as C)` ist als Argument, Empfänger, Schleifenquelle nicht geliehen |
| [PB-002](#pb-002) | schwer | Prüfer | **[behoben]** `switch` über eine Auswahl oder ein Borrow-Ergebnis auf einer Auswahl leiht nichts |
| [PB-003](#pb-003) | schwer | Prüfer | **[behoben]** Leihen eines Lambda-Arguments gelten nicht für die Argumente danach |
| [PB-004](#pb-004) | schwer | Prüfer | **[behoben]** `a == f()` auf Klassen: der linke Operand ist nicht geliehen, die rechte Seite darf ihn ersetzen |
| [PB-005](#pb-005) | schwer | Regel, Prüfer | **[behoben]** Ein Funktionswert kann freigegeben werden, während seine Argumente laufen oder während er selbst läuft |
| [PB-006](#pb-006) | schwer | nativ | **[behoben]** Vergleich eines Tupels, das die rechte Seite ersetzt: der linke Operand ist nativ nur eine Sicht |
| [PB-007](#pb-007) | schwer | Prüfer | **[behoben]** Vergleich mit einem Tupel-Literal links: geprüft wird rechts zuerst, ausgewertet links zuerst |
| [PB-008](#pb-008) | schwer | nativ | **[behoben]** Nullbares Grundwert-Argument aus einem ersetzten `shared`-Objekt: Sperre wird im freigegebenen Objekt gelöst |
| [PB-009](#pb-009) | schwer | Regel, Prüfer | **[behoben]** `return` eines Borrows aus `try`, dessen Quelle der `finally`-Block ersetzt |
| [PB-010](#pb-010) | mittel | Prüfer | **[behoben]** Die Quelle von `concat` ist nicht geliehen: Lambdas davor können sie ändern, gelesen wird der neue Stand |
| [PB-011](#pb-011) | mittel | alle | **[behoben]** Eine Funktionsvariable als Argument einer Stufe wird je Element neu gelesen statt einmal vor der Schleife |
| [PB-012](#pb-012) | mittel | Prüfer | **[behoben]** V-13.6 (Rückgabe eines Borrows über eine `ref`-Variable oder eine Schleifenvariable) ist nicht umgesetzt |

**A2 Ausdrücke mit Fehlertyp und abgeleitete Typen, die niemand mehr prüft**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-013](#pb-013) | schwer | Prüfer | **[behoben]** Kette: Liefert das Lambda von `map` `null` oder `void`, prüft danach niemand mehr die Typen |
| [PB-014](#pb-014) | schwer | Prüfer | **[behoben]** Slice in Tupel oder Vektor wird angenommen, sobald der Typ abgeleitet ist |
| [PB-015](#pb-015) | schwer | Prüfer | **[behoben]** `map`/`mapNotNull` mit `b ? slice : null` liefert eine Slice, auch eines Zwischenwerts |
| [PB-016](#pb-016) | schwer | Prüfer | **[behoben]** Gewöhnliches Lambda in Tupel oder Vektor wird angenommen, sobald der Typ abgeleitet ist |
| [PB-017](#pb-017) | schwer | Prüfer | **[behoben]** „Unknown type“ verschwindet, wenn irgendeine andere Meldung dieselbe Zeile und Spalte hat |
| [PB-018](#pb-018) | schwer | Prüfer | **[behoben]** Aufruf eines nullbaren Funktionswerts über Feld, Element oder Ergebnis ohne Nullprüfung |
| [PB-019](#pb-019) | mittel | Prüfer | **[behoben]** `void` als Elementtyp: Array-, Tupel- und Kettenelemente dürfen `void` sein |

**A3 Konstruktoren und Initialisierung**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-020](#pb-020) | schwer | Regel, Prüfer | **[behoben]** Der Basiskonstruktor kann Methoden der Unterklasse rufen, bevor deren Felder gesetzt sind |
| [PB-021](#pb-021) | schwer | Regel, Prüfer | **[behoben]** Feldinitialisierer dürfen `this` benutzen, bevor irgendein Feld gesetzt ist |
| [PB-022](#pb-022) | schwer | Prüfer | **[behoben]** Argumente von `: base(…)` lesen eigene und geerbte Felder, bevor sie gesetzt sind |
| [PB-023](#pb-023) | mittel | Prüfer | **[behoben]** `base.m()` auf eine abstrakte Methode und `M::m()` auf eine Anforderung ohne Rumpf werden angenommen |
| [PB-024](#pb-024) | mittel | Prüfer | **[behoben]** `new` der eigenen abstrakten Klasse ist in deren Methoden erlaubt |
| [PB-025](#pb-025) | mittel | Prüfer | **[behoben]** Eine abstrakte Basisklasse mit eigenem Konstruktor lässt sich nicht beerben |
| [PB-026](#pb-026) | niedrig | Prüfer | **[behoben]** Ein privater parameterloser Basiskonstruktor wird implizit gerufen |

**A4 Flussanalyse: Zuweisung, Verschieben, Verengung**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-027](#pb-027) | schwer | Prüfer | **[behoben]** `break`, `continue` und `return` aus einem `try` übergehen die Wirkung des `finally`-Blocks |
| [PB-028](#pb-028) | schwer | Prüfer | **[behoben]** `throw e;` im `try`: der `finally`-Block darf `e` noch lesen |
| [PB-029](#pb-029) | schwer | Prüfer | **[behoben]** Exception mitten in einer Anweisung, die verschiebt und neu belegt |
| [PB-030](#pb-030) | schwer | Prüfer | **[behoben]** Die Flussanalyse von Schleifen hört nach sechs Durchläufen auf |
| [PB-031](#pb-031) | schwer | Prüfer | **[behoben]** `take(mut x)` in einem gewöhnlichen Lambda hebt die Verengung außen nicht auf |
| [PB-032](#pb-032) | schwer | Prüfer | **[behoben]** `take(mut x)` in derselben Bedingung: der Fakt `x != null` gilt danach wieder |
| [PB-033](#pb-033) | niedrig | Prüfer | **[behoben]** `try { y = 1; } finally { }`: `y` gilt danach als nicht zugewiesen |
| [PB-034](#pb-034) | niedrig | Prüfer | **[behoben]** `replace(mut x, null)` bei verengtem `x` wird abgelehnt |
| [PB-035](#pb-035) | niedrig | Prüfer | **[behoben]** `x += 1` und `x++` auf einer verengten Variable werden mit falscher Begründung abgelehnt |

**A5 `mut`, Weitung und Konstanten**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-036](#pb-036) | schwer | Prüfer | **[behoben]** `mut` und `ref mut` binden an einen Ort mit engerem Typ |
| [PB-037](#pb-037) | schwer | nativ | **[behoben]** `ref f64` an einem f32- oder i32-Ort liest nativ falsche Bits |
| [PB-038](#pb-038) | schwer | Prüfer | **[behoben]** Eine `static const` mit Vektor, Tupel oder Array lässt sich herausbewegen und danach ändern |
| [PB-039](#pb-039) | schwer | Regel, Prüfer | **[behoben]** `static const` mit geteiltem Tupel ist veränderbarer globaler Zustand, den alle Threads erreichen |
| [PB-040](#pb-040) | schwer | Prüfer | **[behoben]** `replace`/`take` an einem Ergebnis `ref mut T` mit Vektor, Tupel, Funktionswert, `shared X?`: neuer Wert geht verloren |
| [PB-041](#pb-041) | mittel | Prüfer | **[behoben]** Fehler im Wert einer `static const` fallen erst beim ersten Lesen auf |
| [PB-042](#pb-042) | mittel | Regel, Prüfer | **[behoben]** Parameter `mut shared P`: jeder Zugriff im Rumpf endet mit `BorrowError`; `mut` mit Besitzform ist nirgends geregelt |
| [PB-043](#pb-043) | mittel | Regel, Prüfer | **[behoben]** Ein `mut`-Borrow auf einen nullbaren Wert oder ein Enum lässt sich nicht zum Ändern benutzen |
| [PB-044](#pb-044) | mittel | Prüfer | **[behoben]** Schleifenvariable über einer Kette mit eigenen Werten ist beschreibbar |
| [PB-045](#pb-045) | niedrig | Prüfer | **[behoben]** `case`-Bindung mit Grundtyp: Zuweisung erlaubt, `mut`-Argument und `ref mut` nicht |
| [PB-046](#pb-046) | niedrig | Prüfer | **[behoben]** `take(x)`, `replace(x, v)` ohne `mut` und `print(mut x)` werden angenommen |

**A6 `copy`**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-047](#pb-047) | schwer | Prüfer | **[behoben]** `copy(T o)`: Typ und Form des Parameters werden nicht geprüft – Typverwechslung und Use-after-free |
| [PB-048](#pb-048) | schwer | Prüfer | **[behoben]** `copy(v)` prüft bei Vektor, Tupel, Enum und `T` nicht, ob die Teile kopierbar sind, und kopiert `shared`/`weak` falsch |
| [PB-049](#pb-049) | schwer | nativ, cresi | **[behoben]** `copy(e)` eines Enums mit Daten kopiert die Daten nativ und in cresi nicht |
| [PB-050](#pb-050) | schwer | nativ | **[behoben]** Kopie eines Objekts ohne eigenes `copy` zählt `string`-Felder nativ zu niedrig |
| [PB-051](#pb-051) | mittel | alle | **[behoben]** Kopie eines Objekts ohne eigenes `copy` führt die Feldinitialisierer aus und verliert deren Werte |

**A7 Überladung, Überschreiben, Typargumente**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-052](#pb-052) | schwer | alle | **[behoben]** `==`, `<` und die Bibliothek rufen bei überladenem `equals`/`compareTo` die falsche Fassung |
| [PB-053](#pb-053) | schwer | alle | **[behoben]** Dynamischer Aufruf wählt die falsche Überladung, sobald ein Parametertyp einen Typ-Parameter enthält |
| [PB-054](#pb-054) | schwer | alle | **[behoben]** `e as C<T>` und `catch (E<T> e)` beachten die Typargumente nicht |
| [PB-055](#pb-055) | schwer | alle | **[behoben]** `x.hash()`/`x.equals(y)` in allgemeinem Code mit einem Enum als Typargument: `InternalError` |
| [PB-056](#pb-056) | schwer | nativ | **[behoben]** Laufzeittypen mit mehr als 16 Argumenten: Lesen hinter dem Feld, Typverwechslung, Speicher überschrieben |
| [PB-057](#pb-057) | schwer | alle | **[behoben]** Unterklassen von `Map`, `Set`, `StringBuilder` mit eigenen Feldern: Felder und Inhalt teilen sich den Speicher |
| [PB-058](#pb-058) | mittel | alle | **[behoben]** `a == "1"` bei `Equatable<string>` ist immer `false`, `a.equals("1")` nicht |
| [PB-059](#pb-059) | mittel | Prüfer | **[behoben]** Generische Methoden erfüllen keine Anforderung und lassen sich nicht überschreiben |
| [PB-060](#pb-060) | mittel | Prüfer | **[behoben]** Tupel- und Vektorliterale scheitern, sobald eine Methode überladen ist |
| [PB-061](#pb-061) | mittel | Prüfer | **[behoben]** Eine statische Methode überschreibt still eine virtuelle, abstrakte oder geforderte Methode |
| [PB-062](#pb-062) | mittel | Prüfer | **[behoben]** Doppelte Namen von Parametern, Typ-Parametern und Enum-Daten |
| [PB-063](#pb-063) | mittel | Prüfer | **[behoben]** Import-Zyklen zwischen Mixins: Absturz oder Endlosschleife des Compilers |
| [PB-064](#pb-064) | mittel | Prüfer | **[behoben]** Keine Klasse kann von `Map<i64, V>` oder `SortedMap<i64, V>` erben |
| [PB-065](#pb-065) | mittel | Prüfer | **[behoben]** Ableitung der Typargumente lässt `shared`/`weak` fallen: `Vectors`, `Maps::from`, `toMap` gehen nicht mit `shared` |
| [PB-066](#pb-066) | mittel | Prüfer | **[behoben]** `for` und Ketten über einen Typ-Parameter mit der Schranke `Iterable` werden abgelehnt |
| [PB-067](#pb-067) | niedrig | Prüfer | **[behoben]** Überladung nach dem Ergebnistyp eines Lambdas wird als mehrdeutig abgelehnt |
| [PB-068](#pb-068) | niedrig | Prüfer | **[behoben]** R-7.17: „Besitzform nach Kapitel 5 erfüllbar“ wird beim Überladen nicht beachtet |
| [PB-069](#pb-069) | niedrig | Prüfer | **[behoben]** `own`-Lambda als Argument vom Typ `R` wird direkt nicht abgeleitet, als Teil eines größeren Ausdrucks schon |
| [PB-070](#pb-070) | niedrig | Prüfer | **[behoben]** Feld mit dem Namen einer Mixin-Methode |
| [PB-071](#pb-071) | niedrig | Prüfer | **[behoben]** Doppelte Methoden in einem Mixin werden nicht gemeldet |

**A8 Übertragbarkeit zwischen Threads**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-072](#pb-072) | schwer | Prüfer | **[behoben]** `Map<K, V>` und `Set<T>` gelten immer als übertragbar, auch mit `shared`-, `weak`- und Funktionswerten |
| [PB-073](#pb-073) | schwer | Regel, Prüfer | **[behoben]** Rückrufe von C dürfen auf einem anderen Thread laufen, ihre erfassten Werte müssen nicht übertragbar sein |
| [PB-074](#pb-074) | niedrig | Prüfer | **[behoben]** Eine generische Unterklasse macht ihre Basisklasse (und `Iterable<i64, i64>`) immer unübertragbar |

**A9 Ketten**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-075](#pb-075) | mittel | alle | **[behoben]** `chunked`/`windowed` rufen eine eigene Methode oder Variable namens `fail` statt des Programmfehlers |
| [PB-076](#pb-076) | mittel | Prüfer | **[behoben]** Lambda-Parameter von `flatMap` darf sichtbare Variablen verdecken und doppelt vorkommen |
| [PB-077](#pb-077) | mittel | Prüfer | **[behoben]** `concat` nach `mapNotNull` (und umgekehrt) wird abgelehnt, weil der Elementtyp als `U?` gilt |
| [PB-078](#pb-078) | mittel | Prüfer | **[behoben]** Erfasste Variable in einer Stufe verschieben: am Anweisungsanfang angenommen, im Ausdruck abgelehnt |
| [PB-079](#pb-079) | mittel | Prüfer | **[behoben]** Kette hinter `?.` wird abgelehnt, mit einer Meldung, die nicht zutrifft |
| [PB-080](#pb-080) | mittel | Prüfer | **[behoben]** Quelle unter einem Zwischenwert (`f().v.seq()`): mit `map`/`filter` angenommen, mit `take`, `sorted`, `zip` abgelehnt |
| [PB-081](#pb-081) | mittel | Prüfer | **[behoben]** Eine Kettenstufe lehnt `c ? g : f` und `n ?? f` als Funktionswert ab |
| [PB-082](#pb-082) | mittel | Prüfer | **[behoben]** Prüfzeit wächst exponentiell mit der Schachtelung von Ketten und Interpolationen |
| [PB-083](#pb-083) | niedrig | Prüfer | **[behoben]** `for` über `concat`/`flatMap`: Verschieben mit anschließendem `break` wird abgelehnt |
| [PB-084](#pb-084) | niedrig | Prüfer | **[behoben]** Ketten nehmen Lambdas und Funktionswerte an, deren Parametertypen nach R-10.14 nicht passen |
| [PB-085](#pb-085) | niedrig | Regel | **[behoben]** Reihenfolge der Quellen, wenn `zip` vor `concat` steht |
| [PB-086](#pb-086) | niedrig | Prüfer | **[behoben]** `distinct()` über nicht kopierbare Werte: mit `count()` angenommen, sonst mit internem Namen abgelehnt |
| [PB-087](#pb-087) | niedrig | Prüfer | **[behoben]** `mapNotNull` mit nicht nullbarem Lambda-Ergebnis: Meldung über einen Vergleich, den niemand geschrieben hat |
| [PB-088](#pb-088) | niedrig | Prüfer | **[behoben]** Meldungen in Ketten zeigen auf den Anfang der Kette statt auf die fehlerhafte Stufe |
| [PB-089](#pb-089) | niedrig | Prüfer | **[behoben]** Funktionswert in einem Feld namens `seq` lässt sich mit `x.seq()` nicht aufrufen |

### Teil B – Freigabe, Abwickeln und Sperren

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-090](#pb-090) | schwer | alle | **[behoben]** Wirft ein späteres Argument, werden schon ausgewertete eigene Werte nie freigegeben |
| [PB-091](#pb-091) | schwer | nativ | **[behoben]** Fängt ein Destruktor beim Abwickeln eine Exception, geht nativ die laufende verloren und das Programm endet |
| [PB-092](#pb-092) | schwer | alle | **[behoben]** `contains`, `indexOf`, `lastIndexOf` auf `shared P[]` geben den Verweis des Arguments nie frei |
| [PB-093](#pb-093) | schwer | alle | **[behoben]** `(f() as B)` an einem Zwischenwert: das Objekt wird nie freigegeben |
| [PB-094](#pb-094) | schwer | alle | **[behoben]** `==`, `<`, `contains`, `indexOf` auf Objekte hinter einem `shared`-Pfad sperren ihre Operanden nicht |
| [PB-095](#pb-095) | schwer | alle | **[behoben]** `copy(h.p)`: Quelle hinter einem `shared`-Pfad ist während des Kopierkonstruktors nicht gesperrt |
| [PB-096](#pb-096) | schwer | nativ, cresc | **[behoben]** `sortBy(h.f)`, `partitionPoint(h.f)`: Funktionswert aus einem `shared`-Pfad ist während des Aufrufs nicht gesperrt |
| [PB-097](#pb-097) | mittel | alle | **[behoben]** Zwischenwerte in der Fortschaltung einer `for`-Schleife werden nie freigegeben |
| [PB-098](#pb-098) | mittel | alle | **[behoben]** `return` im `try`, danach wirft der `finally`-Block: der berechnete Rückgabewert wird nie freigegeben |
| [PB-099](#pb-099) | mittel | alle | **[behoben]** `copy()` eines Vektors, Arrays, Tupels oder Objekts, das mittendrin wirft, verliert die fertigen Teile |
| [PB-100](#pb-100) | mittel | verschieden | **[behoben]** Zwischenwerte aus der Initialisierung einer `for`-Schleife: cresi gibt sofort frei, cresc und nativ nach der Schleife |
| [PB-101](#pb-101) | mittel | nativ, cresc | **[behoben]** Sperren enden am Blockende vor statt nach der Freigabe der Variablen |
| [PB-102](#pb-102) | mittel | alle | **[behoben]** Ungefangene Exception: Fehler in `describe()` oder im Destruktor der Exception werden verschluckt |
| [PB-103](#pb-103) | mittel | alle | **[behoben]** Programmfehler im Destruktor einer verworfenen Exception wird in `Thread::scope` übergangen |
| [PB-104](#pb-104) | mittel | alle | **[behoben]** Abbruch eines Threads schneidet laufende Destruktoren und `finally`-Blöcke ab |
| [PB-105](#pb-105) | mittel | verschieden | **[behoben]** `Map.put`: wirft `hash()`/`equals()`, werden Schlüssel und Wert in verschiedener Reihenfolge freigegeben |
| [PB-106](#pb-106) | mittel | nativ | **[behoben]** Wirft `hash()` in `intersect`/`unite`/`subtract` beim Eintragen, geht der Eintrag nativ verloren |
| [PB-107](#pb-107) | mittel | cresi | **[behoben]** cresi: wirft der zweite Aufruf von `hash()` beim Eintragen, gehen Schlüssel und Wert verloren |
| [PB-108](#pb-108) | mittel | Regel, alle | **[behoben]** `for ((K k, shared D x) : m)`: `x` ist im ganzen Durchlauf lesend gesperrt, jede Änderung darüber endet mit `BorrowError` |
| [PB-109](#pb-109) | niedrig | cresi | **[behoben]** Wirft der Destruktor eines Zwischenwerts, geht der gerade berechnete Wert der Deklaration verloren |
| [PB-110](#pb-110) | niedrig | Regel, alle | **[behoben]** Wirft ein Destruktor, bleiben übrige Felder, Basisklasse und bei `clear()` die übrigen Elemente liegen |
| [PB-111](#pb-111) | niedrig | verschieden | **[behoben]** Nach einem Stacküberlauf laufen Destruktoren und `finally`-Blöcke, die eine Methode rufen, nicht überall |
| [PB-112](#pb-112) | niedrig | verschieden | **[behoben]** Freigabezeitpunkt des geteilten Empfängers verschieden, wenn ein späterer Operand sein Feld ersetzt |
| [PB-113](#pb-113) | niedrig | Regel | **[behoben]** Reihenfolge der Freigabe von Elementen steht nirgends; `Map`/`Set` am Blockende rückwärts, bei `clear()` vorwärts |

### Teil C – Nativer Code und C-Laufzeit

**C1 Falsche Werte**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-114](#pb-114) | schwer | nativ | **[behoben]** `++`/`--` in der Bedingung von `?:` ändert nativ schon gelesene Operanden, Argumente, Indizes und Ziele |
| [PB-115](#pb-115) | schwer | nativ | **[behoben]** Bit-Operation auf `ui32` als linker Operand oder Argument wird erst nach einem Aufruf rechts gelesen |
| [PB-116](#pb-116) | schwer | nativ | **[behoben]** `s += f()` über string: nativ Use-after-free bzw. falscher Text, wenn die rechte Seite `s` neu belegt |
| [PB-117](#pb-117) | schwer | nativ | **[überholt]** `f(args)` mit `f` als Feld: der Funktionswert wird erst nach den Argumenten gelesen |
| [PB-118](#pb-118) | schwer | nativ | **[behoben]** Tupelzuweisung an Felder in einer Schleife: nativ veralteter Feldwert, Use-after-free |
| [PB-119](#pb-119) | schwer | nativ | **[behoben]** Zwei `mut`-Argumente auf Elemente desselben Tupels in einem Vektor: nur das letzte wird geschrieben |
| [PB-120](#pb-120) | schwer | alle | **[behoben]** `mut`-Argument mit einem Typ-Parameter als Typ: Änderung an einem Feld oder Element geht verloren |
| [PB-121](#pb-121) | schwer | nativ | **[behoben]** `mut o` vom Typ `T` an eine weitere generische Methode: Änderung geht nativ verloren |
| [PB-122](#pb-122) | schwer | nativ | **[behoben]** for-each mit weiterem Elementtyp: Element wird nativ nicht umgewandelt (`f64?`, `f64` über `Set<i32>`) |
| [PB-123](#pb-123) | schwer | nativ | **[behoben]** Vergleiche verschiedener Zahltypen mit NaN: `<=` und `>=` sind nativ `true` |

**C2 Speicherfehler und Wettläufe**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-124](#pb-124) | schwer | nativ | **[behoben]** Ergebnis `ref T` einer Methode wird beim Speichern nativ nicht kopiert: `shared` ungezählt, Tupel doppelt benannt |
| [PB-125](#pb-125) | schwer | nativ | **[behoben]** `string`-Argument im Rumpf eines Lambdas, dessen Quelle ein anderes Lambda ersetzt: nativ falscher Text |
| [PB-126](#pb-126) | schwer | nativ | **[behoben]** `Map.values()`, `Set.toVector()`, `addAll` in allgemeinem Code legen Tupel mit `shared`-Teilen als Sicht ab |
| [PB-127](#pb-127) | schwer | nativ | **[behoben]** `Set.unite`, `intersect`, `subtract` mit Tupeln, die eigene Objekte halten: Ergebnis zeigt auf Freigegebenes |
| [PB-128](#pb-128) | schwer | nativ | **[behoben]** `Set.unite`/`intersect`/`subtract` teilen eigene Objekte zwischen zwei Mengen: Wettlauf über Threads |
| [PB-129](#pb-129) | schwer | nativ | **[behoben]** Erster Zugriff auf eine `static const` aus mehreren Threads: Datenrennen |
| [PB-130](#pb-130) | schwer | nativ | **[behoben]** Erste Benutzung der monotonen Uhr aus mehreren Threads: Zeitgrenze wartet Tage statt Millisekunden |
| [PB-131](#pb-131) | schwer | nativ | **[behoben]** Index nahe `i64::MAX` an einer Slice: Zugriff außerhalb der Slice |
| [PB-132](#pb-132) | schwer | nativ | **[behoben]** Bereich `v[a..b]` eines Vektors mit mehr als 2³¹ Elementen: Grenzen auf 32 Bit gekürzt |
| [PB-133](#pb-133) | schwer | nativ | **[behoben]** Abbruch beim Anlegen des `Scope`-Objekts: Laufzeit gibt einen nicht belegten Wert frei |

**C3 Übriges**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-134](#pb-134) | mittel | nativ | **[behoben]** Nativ steht die Fehlerausgabe vor der früher geschriebenen Standardausgabe |
| [PB-135](#pb-135) | mittel | alle | **[behoben]** `Map.remove` und `Set.remove` kosten O(n): der ganze Index wird nach jedem Entfernen neu aufgebaut |
| [PB-136](#pb-136) | mittel | nativ | **[behoben]** Nativer Bau unter Windows scheitert ab 247 `else if` (auch `?:`, `??`, geschachtelte `if`) |
| [PB-137](#pb-137) | niedrig | nativ | **[behoben]** `indexOf`, `contains`, `split`, `replace` suchen nativ in O(n·m) |
| [PB-138](#pb-138) | niedrig | nativ | **[behoben]** `ref mut` auf ein Element außerhalb des Vektors: Meldung nativ ohne Index und Länge |
| [PB-139](#pb-139) | niedrig | nativ | **[behoben]** Vektor aus Tupeln mit mehr als acht Elementen: Schieben um 32 und mehr Bit |
| [PB-140](#pb-140) | niedrig | nativ, cresc | **[behoben]** Überlaufmeldung bei `ui64 * ui64` nennt eine falsche (negative) Zahl |
| [PB-141](#pb-141) | niedrig | nativ | **[behoben]** Zweiter Programmfehler beim Aufräumen: nativ fehlt in der angehängten Meldung die Zeile |
| [PB-142](#pb-142) | niedrig | nativ | **[behoben]** Mit clang auf ARM64 rechnet das native Programm mit FMA |

### Teil D – Interpreter `cresi`

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-143](#pb-143) | schwer | cresi | **[behoben]** `cresi` hängt bei Ausdrücken mit etwa 30 Operanden: exponentielle Laufzeit |
| [PB-144](#pb-144) | schwer | cresi | **[behoben]** i32/ui32 mit f32: cresi rechnet und vergleicht in f32 statt in f64 |
| [PB-145](#pb-145) | schwer | cresi | **[behoben]** cresi: ein gewöhnliches Lambda oder eine Kette, die eine `case`-Bindung benutzt, bricht ab |
| [PB-146](#pb-146) | schwer | cresi | **[behoben]** cresi: ein Lambda, das eine `ref mut`-Bindung an eine lokale Variable erfasst, endet mit IndexError |
| [PB-147](#pb-147) | schwer | cresi | **[behoben]** Lambda in `base(…)`-Argumenten, das Konstruktorparameter erfasst: cresi bricht ab |
| [PB-148](#pb-148) | schwer | cresi | **[behoben]** Aufruf eines Funktionswerts: ein späteres Argument ändert ein früheres |
| [PB-149](#pb-149) | schwer | cresi | **[behoben]** Argumente einer Enum-Variante: string-Variable wird von einem späteren Argument geändert |
| [PB-150](#pb-150) | schwer | cresi | **[behoben]** `ref mut` auf eine erfasste Variable in einem gewöhnlichen Lambda: das Schreiben geht verloren |
| [PB-151](#pb-151) | schwer | cresi | **[behoben]** cresi: `take(mut m.at(k))` und `replace(mut m.at(k), null)` lassen den alten Wert stehen |
| [PB-152](#pb-152) | schwer | cresi | **[behoben]** Endwert eines `mut`-Parameters wird vom Destruktor eines davor stehenden Parameters überschrieben |
| [PB-153](#pb-153) | schwer | cresi | **[behoben]** Lambda in allgemeinem Code gibt erfasste Variable vom Typ `T` als `mut`-Argument weiter: Änderung geht verloren |
| [PB-154](#pb-154) | schwer | cresi | **[behoben]** `f(mut v[i], …)`: ändert ein späteres Argument den Index, landet der Endwert an einem anderen Element |
| [PB-155](#pb-155) | schwer | cresi | **[behoben]** `mut s[i]` an einer Slice schreibt nach einer Exception den Endwert an die falsche Stelle |
| [PB-156](#pb-156) | schwer | nativ, cresi | **[behoben]** `n += Kette` liest `n` in crescc und cresi erst nach der Kette: falscher Wert |
| [PB-157](#pb-157) | schwer | cresi | **[behoben]** Element eines Tupels ab sechs Ebenen als Ort: cresi InternalError |
| [PB-158](#pb-158) | schwer | cresi | **[behoben]** Slice-Grenze aus einer verengten nullbaren Variable, die die zweite Grenze leert: 0 als Anfang |
| [PB-159](#pb-159) | schwer | cresi | **[behoben]** `replace(mut v[f(mut s)], s)`: der schon ausgewertete Text wird vom Index des Ziels geändert |
| [PB-160](#pb-160) | schwer | cresi | **[behoben]** `x = Vectors::compare(x, y)`: Operand wird vor dem Vergleich überschrieben |
| [PB-161](#pb-161) | mittel | cresi | **[behoben]** cresi: zwei Konstruktoren einer Klasse auf derselben Zeile werden verwechselt |
| [PB-162](#pb-162) | mittel | cresi | **[behoben]** cresi: nach `lock` oder `write` wird ein Tupel im `Mutex` oder `RwLock` nie mehr freigegeben |
| [PB-163](#pb-163) | mittel | cresi | **[behoben]** Weniger als die zugesagten 10.000 verschachtelten Aufrufe, wenn die Methoden `try` enthalten |
| [PB-164](#pb-164) | mittel | cresi | **[behoben]** Prüfmodus meldet jeden `try` in einem gesperrten Bereich als Verstoß |
| [PB-165](#pb-165) | mittel | cresi | **[behoben]** cresi `--check-invariants`: falscher Alarm I-1 bei `ref mut` auf ein Tupel mit eigenem Teil |
| [PB-166](#pb-166) | mittel | crescc | **[behoben]** `crescc test --interp` prüft die Invarianten nicht |
| [PB-167](#pb-167) | niedrig | cresi | **[behoben]** cresi behält für jeden beendeten Thread rund 3,6 KB bis zum Ende des Programms |
| [PB-168](#pb-168) | niedrig | cresi | **[behoben]** cresi: Freigabe einer langen Kette von Objekten mit Destruktor läuft in einen Stacküberlauf |

### Teil E – Gegenprobe `cresc`

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-169](#pb-169) | mittel | cresc | **[behoben]** cresc: `cast<i64>(2^63)` und `cast<ui64>(2^64)` ergeben auch im Release den falschen Rand |
| [PB-170](#pb-170) | mittel | cresc | **[behoben]** cresc (Debug-Bau) stürzt ab, sobald eine Datei mehr als 4095 erzeugte Knoten für Ketten enthält |
| [PB-171](#pb-171) | mittel | cresc | **[behoben]** cresc: negatives Literal in einer Stufe nach `concat` → Interner Fehler zur Laufzeit |
| [PB-172](#pb-172) | mittel | cresc | **[behoben]** cresc: ein `own`-Lambda erfasst eine `ref mut`-Variable als Verweis statt als Wert |
| [PB-173](#pb-173) | mittel | cresc | **[behoben]** cresc: Änderungen an einem Tupel im `Mutex` oder `RwLock` gehen verloren |
| [PB-174](#pb-174) | mittel | cresc | **[behoben]** Zwischenwerte im Ausdrucksrumpf eines Lambdas werden erst am Ende der rufenden Anweisung freigegeben |
| [PB-175](#pb-175) | mittel | cresc | **[behoben]** cresc: ein Funktionswert, der als Zwischenwert sofort aufgerufen wird, wird nie freigegeben |
| [PB-176](#pb-176) | mittel | cresc | **[behoben]** `return x;` mit einem `ref mut`-Namen auf ein Tupel mit `shared`-Teil gibt eine ungezählte Sicht zurück |
| [PB-177](#pb-177) | mittel | cresc | **[behoben]** `cresc`: ein `own`-Lambda mit Erfassung, das direkt aufgerufen wird, endet mit `InternalError` |
| [PB-178](#pb-178) | mittel | cresc | **[behoben]** `lastIndexOf(part, start)` übersieht in cresc überlappende Vorkommen |
| [PB-179](#pb-179) | mittel | cresc | **[behoben]** Ganzzahlliteral über dem Bereich von `ui64` ohne Kontext wird angenommen, falscher Wert |
| [PB-180](#pb-180) | mittel | cresc | **[behoben]** Schreiben zwei Threads an dieselbe Verbindung, liefert `write` grundlos `false`, und Daten fehlen |
| [PB-181](#pb-181) | mittel | cresc | **[behoben]** Schreiben zwei Threads an denselben `ProcessWriter`, liefert `write` grundlos `false` |
| [PB-182](#pb-182) | mittel | cresc | **[behoben]** cresc: Verbinden zu `127.0.0.1` oder `::1` scheitert, wenn es der erste Netzaufruf des Programms ist |
| [PB-183](#pb-183) | niedrig | alle | **[behoben]** `print` meldet Schreibfehler nicht: Ausgabe geht still verloren, Exit-Code 0 |
| [PB-184](#pb-184) | niedrig | cresc | **[behoben]** cresc: `Console::read` mit großer Zahl bricht ab, bevor gelesen wird |
| [PB-185](#pb-185) | niedrig | cresc | **[behoben]** `cresc` zählt Spalten nur bis 1 048 575 |

### Teil F – Standardbibliothek

**F1 Zahlen und Text**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-186](#pb-186) | mittel | nativ, cresi | **[behoben]** `f64`/`f32.toString()` ist an Zweierpotenzen nicht die kürzeste Darstellung; Umsetzungen verschieden |
| [PB-187](#pb-187) | mittel | nativ, cresi | **[behoben]** `f32.toString()` ergibt für einen Wert einen Text, der sich als anderer Wert einliest |
| [PB-188](#pb-188) | mittel | verschieden | **[behoben]** `f64.toString()`: Bei zwei gleich kurzen, gleich nahen Darstellungen wählen die Umsetzungen verschieden |
| [PB-189](#pb-189) | mittel | nativ, cresi | **[behoben]** Gleitkommaliteral und `parse` an einer genauen Mitte: unter Windows nicht zur geraden Mantisse gerundet |
| [PB-190](#pb-190) | mittel | alle | **[behoben]** `Fmt::fixed` und `{x:.n}` liefern still höchstens 300 Nachkommastellen |
| [PB-191](#pb-191) | mittel | alle | **[behoben]** `char.toUpper()` liefert bei mehrteiliger Großschreibung deren erstes Zeichen: `'ß'` wird `'S'` |
| [PB-192](#pb-192) | niedrig | alle | **[behoben]** `Fmt::fixed`/`{x:.2}`: `inf` statt `Infinity`, Mitten werden zur geraden Ziffer gerundet |
| [PB-193](#pb-193) | niedrig | alle | **[behoben]** `Fmt::padLeft/padRight` mit sehr kleiner Breite: OverflowError in debug, endlos in release |
| [PB-194](#pb-194) | niedrig | alle | **[behoben]** `Fmt::hex` ist mit einem Literal und mit `ui8`/`ui32` nicht aufrufbar (mehrdeutig) |
| [PB-195](#pb-195) | niedrig | alle | **[behoben]** `Text::repeat("", n)` durchläuft n Runden statt sofort `""` zu liefern |
| [PB-196](#pb-196) | niedrig | nativ | **[behoben]** `"abc".substring(-5, 2)`: Meldung nennt nativ einen anderen Bereich |
| [PB-197](#pb-197) | niedrig | alle | **[behoben]** Vorzeichen der Null bei `ceil(-0.5)`, `trunc(-0.3)`, `round(-0.3)`: Ergebnis `0`, nicht `-0` |
| [PB-198](#pb-198) | niedrig | alle | **[behoben]** `isDigit()` kennt die Ziffern aus Unicode 16 nicht, `isLetter()`/`toUpper()` schon; Fassung steht nirgends |
| [PB-199](#pb-199) | niedrig | alle | **[behoben]** `join` einer Kette hat quadratische Laufzeit, `string::join` nicht |

**F2 Sammlungen**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-200](#pb-200) | schwer | alle | **[behoben]** `Map.remove`/`Set.remove`: wirft `hash()` eines anderen Schlüssels, ist der Eintrag verloren und der Index kaputt |
| [PB-201](#pb-201) | mittel | alle | **[behoben]** `SortedMap`/`SortedSet`: nicht wiederholbarer Vergleich endet mit `IndexError` statt wie zugesagt |
| [PB-202](#pb-202) | mittel | alle | **[behoben]** `Iter::windowed(source, size, step)` läuft bei großem `step` über |
| [PB-203](#pb-203) | niedrig | nativ | **[behoben]** `reserve(n)`: große positive Werte werfen `ArgumentException` bzw. beenden nur nativ das Programm |
| [PB-204](#pb-204) | niedrig | alle | **[behoben]** `Vectors::permute` mit doppelter Stelle endet nie |
| [PB-205](#pb-205) | niedrig | Regel, alle | **[behoben]** NaN als Schlüssel von `Map`/`Set`: jeder `put` legt einen unauffindbaren Eintrag an |
| [PB-206](#pb-206) | niedrig | Prüfer | **[behoben]** `shared`-Elemente unter Schranken: bei `sort`, `contains` erlaubt, bei `Map`, `Set`, `distinct`, `min` nicht |

**F3 Dateien und Pfade**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-207](#pb-207) | schwer | alle | **[behoben]** `File::moveFile` löscht das Ziel, wenn das Umbenennen scheitert (auch bei fehlender Quelle) |
| [PB-208](#pb-208) | schwer | nativ, cresi | **[behoben]** `SaveFile.commit()` ist unter Windows nicht atomar und kann das alte Ziel vernichten |
| [PB-209](#pb-209) | schwer | nativ, cresi | **[behoben]** `File::writeText`, `writeBytes` und `appendText` verschlucken Schreibfehler |
| [PB-210](#pb-210) | schwer | nativ, cresi | **[behoben]** Lesen und `copyFile` liefern nach einem Lesefehler einen abgeschnittenen Inhalt |
| [PB-211](#pb-211) | schwer | nativ, cresi | **[behoben]** `File::copyFile` auf sich selbst leert die Datei |
| [PB-212](#pb-212) | schwer | nativ, cresi | **[behoben]** Ein NUL-Zeichen schneidet Pfade, Programmnamen und Argumente ab |
| [PB-213](#pb-213) | mittel | alle | **[behoben]** `Path::parent` verliert die Wurzel |
| [PB-214](#pb-214) | mittel | nativ, cresi | **[behoben]** `Path` wirft nativ still Teile weg: ab dem 513. Teil und ab 4096 Bytes |
| [PB-215](#pb-215) | mittel | nativ, cresi | **[behoben]** UNC-Pfade verlieren nativ ihre Wurzel |
| [PB-216](#pb-216) | mittel | nativ, cresi | **[behoben]** Pfade über 260 Zeichen gehen unter Windows nur in cresc |
| [PB-217](#pb-217) | mittel | nativ, cresi | **[behoben]** Offene Dateien löschen, umbenennen, ersetzen: unter Windows nur in cresc möglich |
| [PB-218](#pb-218) | mittel | nativ, cresi | **[behoben]** `Dir::create` meldet Erfolg, wenn unter dem Pfad eine Datei liegt |
| [PB-219](#pb-219) | mittel | nativ, cresi | **[behoben]** `Dir::list("")` und `Dir::entries("")` lesen nativ das Wurzelverzeichnis |
| [PB-220](#pb-220) | mittel | nativ, cresi | **[behoben]** `File::modified` läuft außerhalb von 1677–2262 still über |
| [PB-221](#pb-221) | niedrig | alle | **[behoben]** `new File()` und eine Ableitung von `File` sind erlaubt |
| [PB-222](#pb-222) | niedrig | verschieden | **[behoben]** Kleine Unterschiede bei Pfaden und Dateien |
| [PB-223](#pb-223) | niedrig | alle | **[behoben]** Dateioperationen: ungeregelte Fälle |
| [PB-224](#pb-224) | niedrig | nativ | **[behoben]** Linux: `File::delete` entfernt auch ein leeres Verzeichnis |
| [PB-225](#pb-225) | niedrig | cresi | **[behoben]** `TextReader::of` in cresi: Jede Zeilensuche durchsucht den ganzen Puffer |

**F4 Prozesse, Umgebung, Konsole**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-226](#pb-226) | schwer | nativ, cresi | **[behoben]** Argumente an Batchdateien werden ausgeführt (Befehlseinschleusung) |
| [PB-227](#pb-227) | schwer | nativ, cresi | **[behoben]** Programmname ohne Trenner wird zuerst im eigenen und im Arbeitsverzeichnis gesucht, nicht in `PATH` |
| [PB-228](#pb-228) | schwer | nativ, cresi | **[behoben]** Kindprozesse erben alle offenen Dateien des Programms |
| [PB-229](#pb-229) | schwer | nativ, cresi | **[behoben]** `Env::set` und `Env::unset` beenden das Programm bei langen Namen oder Werten |
| [PB-230](#pb-230) | schwer | nativ, cresi | **[behoben]** Windows-Konsole: Umlaute als Zeichensalat, eingegebene Zeichen außerhalb von ASCII gehen verloren |
| [PB-231](#pb-231) | mittel | nativ, cresi | **[behoben]** `cmd.exe` mit Pfad lässt sich nativ nicht starten: der Programmpfad behält `/` |
| [PB-232](#pb-232) | mittel | nativ, cresi | **[behoben]** Kommandozeile und Umgebung mit ungültigem UTF-8 unter Linux: `string`, der kein UTF-8 ist |
| [PB-233](#pb-233) | mittel | nativ | **[behoben]** Linux: Warten mehrere Threads auf denselben `Child`, liefert `wait()` einen falschen Exit-Code |
| [PB-234](#pb-234) | mittel | nativ | **[behoben]** Linux: Schließt der Leser die Standardausgabe, beendet `SIGPIPE` das native Programm ohne Destruktoren |
| [PB-235](#pb-235) | mittel | verschieden | **[behoben]** `Process::run` kehrt verschieden zurück, wenn der Prozess Kindprozesse hinterlässt |
| [PB-236](#pb-236) | niedrig | alle | **[behoben]** Ein Kindprozess überlebt das Programm, wenn der Thread mit seinem `Child` gerade dessen Ausgabe liest |
| [PB-237](#pb-237) | niedrig | alle | **[behoben]** `CommandLineParser`: Hilfe geht nach einem Fehler verloren, Deklarationen bleiben ungeprüft |
| [PB-238](#pb-238) | niedrig | alle | **[behoben]** Umgebungsvariablen unter Windows: Groß- und Kleinschreibung der Namen |
| [PB-239](#pb-239) | niedrig | nativ | **[behoben]** Linux: Texte vom System können ungültiges UTF-8 enthalten |

**F5 Netz und TLS**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-240](#pb-240) | schwer | alle | **[behoben]** Zwei Threads eines Bereichs lesen aus derselben Verbindung: Speicherfehler, falsche Daten, Hänger |
| [PB-241](#pb-241) | schwer | alle | **[behoben]** `accept`, `acceptWithin` und `receive` aus zwei Threads |
| [PB-242](#pb-242) | mittel | alle | **[behoben]** Schließen mit ungelesenen Daten: Die Gegenseite verliert Daten, deren `write` schon `true` war |
| [PB-243](#pb-243) | mittel | nativ, cresi | **[behoben]** TLS 1.3 fehlt in nativen Programmen unter Windows |
| [PB-244](#pb-244) | mittel | verschieden | **[behoben]** Zertifikatsketten: cresc lehnt sie ab, native Programme unter Windows senden nur das Blatt |
| [PB-245](#pb-245) | mittel | alle | **[behoben]** `TlsListener.acceptWithin` hält seine Zeitgrenze nicht ein |
| [PB-246](#pb-246) | niedrig | nativ | **[behoben]** Linux: `peerAddress()` wirft, sobald die Gegenseite die Verbindung abgebrochen hat |
| [PB-247](#pb-247) | niedrig | alle | **[behoben]** TLS: Nach `shutdownWrite()` kann eine OpenSSL-Gegenseite nicht mehr antworten |
| [PB-248](#pb-248) | niedrig | verschieden | **[behoben]** TLS: kleine Unterschiede zwischen den Umsetzungen |
| [PB-249](#pb-249) | niedrig | alle | **[behoben]** Leerer Rechnername |

### Teil G – Threads und C-Anbindung

**G1 Threads**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-250](#pb-250) | mittel | alle | **[behoben]** Nach einem Programmfehler läuft ein wartender Thread weiter und sieht „Kanal geschlossen“, „Bereich fertig“ |
| [PB-251](#pb-251) | mittel | alle | **[behoben]** Steckt `main` in Eingabe, C-Aufruf oder Netz, endet das Programm nach einem Programmfehler nicht |
| [PB-252](#pb-252) | mittel | cresi | **[behoben]** Nach einem Programmfehler bleibt der Prozess stehen, wenn ein Thread in Eingabe oder C-Code steckt |
| [PB-253](#pb-253) | mittel | alle | **[behoben]** `ThreadPool.wait()` wartet auch auf Aufgaben, die erst nach dem Aufruf angenommen werden |
| [PB-254](#pb-254) | mittel | alle | **[behoben]** `RwLock.read` wartet schon auf einen nur wartenden Schreiber: falsche Verklemmung |
| [PB-255](#pb-255) | mittel | alle | **[behoben]** `Parcel<i64>` lässt sich nie öffnen |
| [PB-256](#pb-256) | mittel | verschieden | **[behoben]** Zweiter Programmfehler beim Abwickeln: nativ endet sofort, cresc und cresi wickeln die anderen Threads ab |
| [PB-257](#pb-257) | niedrig | Regel | **[behoben]** V-16.21 und V-16.17 gelten nicht, wenn mehrere Threads denselben Empfänger leihen |
| [PB-258](#pb-258) | niedrig | alle | **[behoben]** Nach der Rückkehr aus einem C-Aufruf läuft ein abgebrochener Thread noch weiter |
| [PB-259](#pb-259) | niedrig | Regel | **[behoben]** Zyklen aus Handles (ohne `shared`) werden nie freigegeben |
| [PB-260](#pb-260) | niedrig | nativ | **[behoben]** `Channel::open` mit großer Kapazität: nativ „Internal error: out of memory“ (Exit 3), cresc/cresi laufen |
| [PB-261](#pb-261) | niedrig | nativ | **[behoben]** `Thread::sleep` ohne weitere Threads schneidet nativ unter Windows auf 32 Bit Millisekunden ab |
| [PB-262](#pb-262) | niedrig | cresi | **[behoben]** `cresi` ist mit vielen wartenden Threads sehr langsam |
| [PB-263](#pb-263) | niedrig | cresi | **[überholt]** Meldung von `cresi` rät zu einem Schritt, der nichts ändert |

**G2 C-Anbindung**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-264](#pb-264) | schwer | alle | **[behoben]** Zwei Projekte mit gleichnamigem Eintrag in `nativeLibraries`: Aufrufe gehen an die falsche C-Funktion |
| [PB-265](#pb-265) | schwer | alle | **[behoben]** `release`, während der Rückruf selbst läuft: drei verschiedene Verhalten, nativ Zugriff auf Freigegebenes |
| [PB-266](#pb-266) | mittel | alle | **[behoben]** Kopfdateien unterhalb des Ordners einer C-Quelle gehören nicht zur Bibliothek: veraltete Ergebnisse |
| [PB-267](#pb-267) | mittel | nativ | **[behoben]** Rückruf oder `release` in der Freigabefunktion eines Handles: nativ `NativeError`, sonst erlaubt |
| [PB-268](#pb-268) | mittel | nativ, cresc | **[behoben]** `release` nach einem gescheiterten Rückruf führt nativ und in cresc Cres-Code aus |
| [PB-269](#pb-269) | mittel | nativ | **[behoben]** `shared: true` im Debugmodus: älteres Programm rechnet nach dem nächsten Bau mit dem neuen C-Code |
| [PB-270](#pb-270) | niedrig | cresc, cresi | **[behoben]** `own`-Argumente eines C-Aufrufs, dessen Umwandlung scheitert, werden in cresc und cresi nicht freigegeben |
| [PB-271](#pb-271) | niedrig | verschieden | **[behoben]** Änderungen an `mut byte[]` nach einem gescheiterten Rückruf: nativ sichtbar, in cresc/cresi nicht |
| [PB-272](#pb-272) | niedrig | nativ | **[behoben]** Symbolnamen, die mit Namen der Laufzeit oder C-Schlüsselwörtern zusammenfallen, scheitern erst im C-Compiler |
| [PB-273](#pb-273) | niedrig | cresc, cresi | **[behoben]** Ausgaben von C ohne `fflush` erscheinen in den Interpretern erst am Programmende |
| [PB-274](#pb-274) | niedrig | Regel | **[behoben]** Variadische C-Funktionen sind nirgends erwähnt und liefern still falsche Werte |
| [PB-275](#pb-275) | niedrig | cresc, cresi | **[behoben]** Zwei C-Quellen gleichen Dateinamens in verschiedenen Ordnern lassen sich in den Interpretern nicht bauen |
| [PB-276](#pb-276) | niedrig | cresc, cresi | **[behoben]** Mehrere gleichzeitige erste Starts eines Projekts mit C-Quellen scheitern im Interpreter gelegentlich |
| [PB-277](#pb-277) | niedrig | Prüfer | **[behoben]** Kleine Lücken der Deklarationsregeln |

### Teil H – Lexer, Parser und Meldungen

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-278](#pb-278) | mittel | Prüfer | **[behoben]** `case` mit `-` vor einem Zeichen, String, bool oder `null`: das Vorzeichen wird still übergangen |
| [PB-279](#pb-279) | mittel | Prüfer | **[behoben]** `x as T ? $"…" : …` wird als Syntaxfehler abgelehnt |
| [PB-280](#pb-280) | mittel | Grammatik | **[behoben]** `Cres.g4`: Token `InterpLiteral` ist mehrdeutig; ANTLR liest gültige Programme anders oder lehnt sie ab |
| [PB-281](#pb-281) | mittel | Prüfer | **[behoben]** `own`-Lambda darf kopierbare Tupel, Enums und `T : Copyable` aus Parametern nicht erfassen |
| [PB-282](#pb-282) | mittel | Prüfer | **[behoben]** Länge eines festen Arrays über dem Bereich von i64: falsch angenommen, beide Prüfer verschieden |
| [PB-283](#pb-283) | niedrig | alle | **[behoben]** Eine Meldung der Prüfer und mehrere Texte von Exceptions sind deutsch, alle anderen englisch |
| [PB-284](#pb-284) | niedrig | Prüfer | **[behoben]** `T? ?` (mit Leerzeichen oder Kommentar) wird angenommen |
| [PB-285](#pb-285) | niedrig | Prüfer | **[behoben]** `const T x;` ohne Initialisierer wird angenommen |
| [PB-286](#pb-286) | niedrig | Grammatik | **[behoben]** `case $"…":` – Grammatik erlaubt es, beide Parser lehnen es ab |
| [PB-287](#pb-287) | niedrig | Grammatik | **[behoben]** Elementzugriff `t.0.1`: Grammatik, Kapitel 2 und R-4.49 beschreiben drei verschiedene Lexer |
| [PB-288](#pb-288) | niedrig | Prüfer | **[behoben]** `own` wird an jeder Stelle eines Typs angenommen, der Text erlaubt es nur an Parametern und Lambdas |
| [PB-289](#pb-289) | niedrig | Prüfer | **[behoben]** Geschachteltes Tupelziel `((x, y), z) = …`: nach R-8.19 ein Ziel, beide Prüfer lehnen es ab |
| [PB-290](#pb-290) | niedrig | Prüfer | **[behoben]** Interpolationsliteral als Anweisung und hinter `discard`: Umschreibung wird sichtbar |
| [PB-291](#pb-291) | niedrig | Prüfer | **[behoben]** `t.0()` ruft den Funktionswert in einem Tupel nicht |
| [PB-292](#pb-292) | niedrig | Prüfer | **[behoben]** Fehlendes `;` nach einem Namen: „Expected '::', found …“ |
| [PB-293](#pb-293) | niedrig | Prüfer | **[behoben]** Nach einem Syntaxfehler melden beide Prüfer falsche Folgefehler in anderen Dateien |
| [PB-294](#pb-294) | niedrig | Prüfer | **[behoben]** Eine Datei mit UTF-8-BOM wird abgelehnt, mit einer Meldung, die man nicht lesen kann |
| [PB-295](#pb-295) | niedrig | Regel | **[behoben]** Direktiven: Leerraum, `\r`, Blockkommentare und Restzeichen |
| [PB-296](#pb-296) | niedrig | Prüfer | **[behoben]** Eine Meldung für sechs Fehler im Interpolationsliteral, Kommentare im Platzhalter uneinheitlich |
| [PB-297](#pb-297) | niedrig | Prüfer | **[behoben]** Falsche Begründung in vier Meldungen |
| [PB-298](#pb-298) | niedrig | Prüfer | **[behoben]** Ein Fehler im Argument eines überladenen Aufrufs wird nur als „ambiguous“ gemeldet |
| [PB-299](#pb-299) | niedrig | Regel | **[behoben]** R-8.29: `byte` und `toString() mut` im Platzhalter sind nicht geregelt |
| [PB-300](#pb-300) | niedrig | Regel, alle | **[behoben]** `replace(mut ziel, wert)` wertet zuerst den Wert, dann die Teilausdrücke des Ziels aus |

### Teil I – Werkzeuge

**I1 Projektdatei, Pakete, Verzeichnis**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-301](#pb-301) | mittel | crescc, cresi | **[behoben]** Warnung R-15.14 (`allowNative` ohne C-Code) ist in crescc und cresi ein Fehler, `lock` schreibt nichts |
| [PB-302](#pb-302) | mittel | alle | **[behoben]** `build`, `run`, `cresi run` und `cresc run` melden Warnungen nie |
| [PB-303](#pb-303) | mittel | alle | **[behoben]** `cres.yaml`, die sich nicht lesen lässt, wird stillschweigend übergangen |
| [PB-304](#pb-304) | mittel | alle | **[behoben]** `symbols` darf vordefinierte Symbole setzen: `debug` und `release` zugleich wahr |
| [PB-305](#pb-305) | mittel | alle | **[behoben]** Der YAML-Leser deutet gültige YAML-Schreibweisen still anders; die Teilmenge ist nirgends festgelegt |
| [PB-306](#pb-306) | mittel | verschieden | **[behoben]** Pfade in `cres.yaml`: Groß-/Kleinschreibung und absolute Pfade behandeln crescc und cresc verschieden |
| [PB-307](#pb-307) | mittel | alle | **[behoben]** Zwei lokale Ordner mit derselben Bibliothek: angenommen (zwei Versionen) oder irreführend abgelehnt |
| [PB-308](#pb-308) | mittel | alle | **[behoben]** Typen eines Programms in einem Paket einer Bibliothek oder unter `cres.*` ersetzen still fremde Typen |
| [PB-309](#pb-309) | mittel | crescc | **[behoben]** Unverträgliche Änderungen gehen als neue Nebenversion durch |
| [PB-310](#pb-310) | mittel | alle | **[behoben]** Bibliotheken mit `nativeLibraries` lassen sich aus einem Verzeichnis im Netz nicht laden |
| [PB-311](#pb-311) | mittel | crescc | **[behoben]** `publish` ist nicht gegen gleichzeitige Aufrufe geschützt |
| [PB-312](#pb-312) | mittel | alle | **[behoben]** Eine veränderte Version im Zwischenspeicher wird ohne Meldung benutzt und von `lock` festgeschrieben |
| [PB-313](#pb-313) | mittel | crescc | **[behoben]** `publish` prüft nur `debug` und das eigene Betriebssystem |
| [PB-314](#pb-314) | niedrig | alle | **[behoben]** Doppelte oder überlappende `sources` führen zu irreführenden Fehlern |
| [PB-315](#pb-315) | niedrig | crescc | **[behoben]** `withdraw` prüft Name und Version nicht: Dateien außerhalb des Verzeichnisses, falsche Erfolgsmeldung |
| [PB-316](#pb-316) | niedrig | crescc | **[behoben]** Fehler am Zwischenspeicher brechen crescc mit einer Exception ohne Stelle ab |
| [PB-317](#pb-317) | niedrig | crescc | **[behoben]** Kleinere Abweichungen bei Adressen und beim Server |
| [PB-318](#pb-318) | niedrig | alle | **[behoben]** Zwei Registry-Adressen teilen sich einen Zwischenspeicher |
| [PB-319](#pb-319) | niedrig | crescc | **[behoben]** `crescc` bricht bei Weiterleitungen auf eine ungültige Adresse mit einer unbehandelten Exception ab |
| [PB-320](#pb-320) | niedrig | alle | **[behoben]** Projektdatei: Angaben, die still angenommen oder unter falscher Regel gemeldet werden |

**I2 Bauen, Ausführen, Zwischenspeicher, Kommandozeile**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-321](#pb-321) | schwer | crescc | **[behoben]** `crescc cache clean` löscht das ganze Verzeichnis aus `CRES_BUILD_CACHE`, auch fremde Dateien |
| [PB-322](#pb-322) | mittel | crescc | **[behoben]** `crescc build -o QUELLE QUELLE` überschreibt die Quelldatei mit dem Programm |
| [PB-323](#pb-323) | mittel | crescc | **[behoben]** `crescc build`/`run` ohne `main` enden mit einem Linkerfehler des C-Compilers |
| [PB-324](#pb-324) | mittel | crescc | **[behoben]** Gleichzeitige Übersetzungen mit leerem Zwischenspeicher zerstören sich gegenseitig (crescc) |
| [PB-325](#pb-325) | mittel | crescc | **[behoben]** `crescc build`/`run` scheitern unter Windows an Umlauten in Pfaden, sobald eine Antwortdatei benutzt wird |
| [PB-326](#pb-326) | mittel | crescc | **[behoben]** `crescc build` ohne `-o` nennt das Programm `NAME..exe` (Linux: `NAME.`) |
| [PB-327](#pb-327) | mittel | crescc | **[behoben]** Programm-Cache kennt `CRES_GEN_NOCOMPACT` und `CRES_GEN_NOSPEC` nicht: Gegenproben prüfen das falsche Programm |
| [PB-328](#pb-328) | mittel | cresi | **[behoben]** `cresi run` benutzt nach einer Änderung an C-Quellen still die alte Bibliothek |
| [PB-329](#pb-329) | niedrig | crescc | **[behoben]** `cache info` und die Größengrenze zählen gebaute C-Bibliotheken nicht; T-8.4 beschreibt sie als Eintrag |
| [PB-330](#pb-330) | niedrig | crescc | **[behoben]** Der Name des Programms bei `-o NAME` ohne Endung hängt unter Windows davon ab, ob es im Cache liegt |
| [PB-331](#pb-331) | niedrig | crescc, cresc | **[behoben]** Testläufer: fehlerhafte Testköpfe und falsche Markierungen gehen still durch |
| [PB-332](#pb-332) | niedrig | crescc, cresc | **[behoben]** Tippfehler hinter dem Pfad werden still zu Programmargumenten |
| [PB-333](#pb-333) | niedrig | crescc | **[behoben]** Fehlendes Standardbibliotheks-Verzeichnis bleibt unbemerkt, `registry serve` bietet ohne TLS nach außen an |
| [PB-334](#pb-334) | niedrig | cresc | **[behoben]** Exit-Code von `main`: `cresc` kürzt auf 8 Bit; der zulässige Bereich ist nicht festgelegt |

**I3 Formatierer**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-335](#pb-335) | schwer | crescc | **[behoben]** `crescc fmt` zerstört Dateien, die keine Cres-Dateien sind |
| [PB-336](#pb-336) | niedrig | crescc | **[behoben]** Formatierer: Leerzeile nach einem Kommentar am Blockanfang wird gelöscht |
| [PB-337](#pb-337) | niedrig | crescc | **[behoben]** Formatierer: Einrückung unter `case`, wenn `switch` nicht am Anfang der Anweisung steht |
| [PB-338](#pb-338) | niedrig | crescc | **[behoben]** Formatierer: `/*` in einem inaktiven Zweig macht die Datei unformatierbar |
| [PB-339](#pb-339) | niedrig | crescc | **[behoben]** Formatierer: Tempo quadratisch bei großen Blockkommentaren mit Umlauten |
| [PB-340](#pb-340) | redaktionell | crescc | **[behoben]** T-1.3 und T-1.8 beschreiben den Stil ungenau |

**I4 Sprachserver und VS Code**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-341](#pb-341) | schwer | crescc | **[behoben]** Umbenennen ändert still das Verhalten des Programms, wenn der neue Name verdeckt oder überlädt |
| [PB-342](#pb-342) | mittel | crescc | **[behoben]** Sprachserver: `exit` beendet den Prozess nicht, solange die Standardeingabe offen ist |
| [PB-343](#pb-343) | mittel | crescc | **[behoben]** Vervollständigung: häufige Fälle liefern nichts |
| [PB-344](#pb-344) | mittel | crescc | **[behoben]** Signaturhilfe: aktiver Parameter falsch, keine Hilfe bei generischen Konstruktoren |
| [PB-345](#pb-345) | mittel | crescc | **[behoben]** „Organize imports“ entfernt `using`-Zeilen, die nur in einer Text-Interpolation gebraucht werden |
| [PB-346](#pb-346) | mittel | crescc | **[behoben]** Einrückhinweise verraten die umgeschriebenen Ketten: `v.seq: i32: i32().map(…)` |
| [PB-347](#pb-347) | mittel | crescc | **[behoben]** Sprachserver löscht die Meldungen anderer Projekte, deren Pfad gleich beginnt |
| [PB-348](#pb-348) | niedrig | crescc | **[behoben]** Sprachserver: eine Nachricht ohne `params` (oder mit einem Feld als `params`) beendet den Server |
| [PB-349](#pb-349) | niedrig | crescc | **[behoben]** Umbenennen und Verweise übersehen inaktive Zweige; `references` beachtet `includeDeclaration` nicht |
| [PB-350](#pb-350) | niedrig | crescc | **[behoben]** Hover zeigt an Deklarationen nicht, was T-2.5 zusagt |
| [PB-351](#pb-351) | niedrig | crescc | **[behoben]** Schnelle Korrekturen: `discard` vor `for`, fehlende Fälle |
| [PB-352](#pb-352) | niedrig | crescc | **[behoben]** Semantische Tokens: angekündigte Arten fehlen |
| [PB-353](#pb-353) | niedrig | crescc | **[behoben]** Aufrufhierarchie lässt sich an Konstruktoren und `main` nicht öffnen |
| [PB-354](#pb-354) | niedrig | crescc | **[behoben]** Bereich formatieren: einzelnes `\r` bei CRLF, Änderungen trotz Syntaxfehler |
| [PB-355](#pb-355) | niedrig | crescc | **[behoben]** Sprachserver bemerkt Änderungen auf der Platte erst beim nächsten Tippen |
| [PB-356](#pb-356) | niedrig | crescc | **[behoben]** Sprachserver zeigt nach `p.` am Zeilenende eine zweite Meldung mit leerem Namen |
| [PB-357](#pb-357) | niedrig | crescc | **[behoben]** Dokumentsymbole verschwinden bei jedem Syntaxfehler |
| [PB-358](#pb-358) | niedrig | crescc | **[behoben]** Fehlererholung des Sprachservers: dieselbe Meldung doppelt |
| [PB-359](#pb-359) | niedrig | VS Code | **[behoben]** Hervorhebung in VS Code kennt andere Zahlen und Zeichen als die Sprache |

**I5 Debugger**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-360](#pb-360) | mittel | crescc | **[behoben]** Debugger: `next` und `stepIn` überspringen alle weiteren Durchläufe einer Schleife mit einzeiligem Rumpf |
| [PB-361](#pb-361) | mittel | crescc | **[behoben]** Debugger: das Programm liest nicht den Inhalt von `input` |
| [PB-362](#pb-362) | mittel | crescc | **[behoben]** Debugger: Bedingungen mit `null` lassen sich nicht auswerten |
| [PB-363](#pb-363) | niedrig | crescc | **[behoben]** Debugger: eine Kette als ganzer Ausdruck wird mit falscher Meldung abgelehnt |
| [PB-364](#pb-364) | niedrig | crescc | **[behoben]** Debugger: Haltepunkte, die nie oder anders halten, ohne dass es jemand erfährt |
| [PB-365](#pb-365) | niedrig | crescc | **[behoben]** Debugger: Bedingung in tiefer Rekursion quadratisch, Rahmen ab 10.000 leer |
| [PB-366](#pb-366) | niedrig | crescc | **[behoben]** Debugger: nicht belegte Zahlvariable zeigt 0 |

### Teil J – Spezifikation: Lücken, Ungenauigkeiten, Widersprüche

**J1 Offene Fragen und Widersprüche**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-367](#pb-367) | mittel | Spezifikation | **[behoben]** Die Operatortabelle in Kapitel „Gerüst“, Abschnitt 3.2, ist zerstört |
| [PB-368](#pb-368) | mittel | Spezifikation | **[behoben]** R-8.19 widerspricht sich: Ergebnis `shared T` als `mut`-Argument und an `ref mut` |
| [PB-369](#pb-369) | mittel | Spezifikation | **[behoben]** V-8, V-2, R-5.13/c und INV-1 widersprechen R-5.24/t: Objekte hinter einem `shared`-Feld unter lesendem Borrow |
| [PB-370](#pb-370) | mittel | Spezifikation | **[behoben]** Borrow auf einen Vektor mit geteilten Elementen lässt sich als Variable und Ergebnis nicht schreiben |
| [PB-371](#pb-371) | niedrig | Spezifikation | **[behoben]** Speichermangel: der verlangte Programmfehler `OutOfMemoryError` existiert in keiner Umsetzung |
| [PB-372](#pb-372) | niedrig | Spezifikation | **[behoben]** R-9.10: Was heißt „ein `throw` direkt im `finally`-Block“? |
| [PB-373](#pb-373) | niedrig | Spezifikation | **[behoben]** R-7.17 schweigt zu Vektor- und Tupelliteralen, `[]`, `shared` und `weak` |
| [PB-374](#pb-374) | niedrig | Spezifikation | **[behoben]** Kapitel 6, Abschnitt 3.3: Es fehlen `try`, Endlosschleifen und der Stand nach `switch` |
| [PB-375](#pb-375) | niedrig | Spezifikation | **[behoben]** Tupel mit NaN: `==` ist `false`, `<=` ist `true` |
| [PB-376](#pb-376) | niedrig | Spezifikation | **[behoben]** Die Freigabereihenfolge der Teile von Vektor, Tupel, Enum, `Map` und Lambda ist nicht festgelegt |
| [PB-377](#pb-377) | niedrig | Spezifikation | **[behoben]** R-7.10 sagt nicht, dass Feldinitialisierer auch vor dem Rumpf von `copy` laufen |
| [PB-378](#pb-378) | niedrig | Spezifikation | **[behoben]** Eine private Methode erfüllt eine Mixin-Anforderung und ist damit von außen aufrufbar |
| [PB-379](#pb-379) | niedrig | Spezifikation | **[behoben]** Lücke: `override` an einer Methode, die nur eine Mixin-Anforderung erfüllt |
| [PB-380](#pb-380) | niedrig | Spezifikation | **[behoben]** Kein Kapitel zählt die eingebauten Funktionen auf, R-11.8 nennt ihren Platz in der Namenssuche nicht |
| [PB-381](#pb-381) | niedrig | Spezifikation | **[behoben]** Was „erfüllt `Hashable`/`Equatable`/`Comparable` von selbst“ außerhalb einer Schranke bedeutet |
| [PB-382](#pb-382) | niedrig | Spezifikation | **[behoben]** Verhalten, das der Text nicht festlegt (alle Umsetzungen gleich) |
| [PB-383](#pb-383) | niedrig | Spezifikation | **[behoben]** Fehlende oder überholte Angaben zu `Entry`, `Deque`, `Iter::map`, `Map<ui64, V>.at`, `hash()` |
| [PB-384](#pb-384) | niedrig | Spezifikation | **[behoben]** Deutsche Fassung hinter der englischen: vier Stellen |
| [PB-385](#pb-385) | niedrig | Spezifikation | **[behoben]** Beispiele, die nach den Regeln nicht gültig sind |
| [PB-386](#pb-386) | niedrig | Spezifikation | **[behoben]** Die Auslöser von `ThreadError` in R-9.2 und V-16.7 sind unvollständig |
| [PB-387](#pb-387) | niedrig | Spezifikation | **[behoben]** R-16.6 zählt die Abbruchstellen auf, ohne das Warten auf das Netz; R-13.79 beruft sich dafür auf R-16.6 |
| [PB-388](#pb-388) | niedrig | Spezifikation | **[behoben]** R-8.26 und R-8.27 nennen `fail` nicht, R-9.19 beruft sich auf sie |
| [PB-389](#pb-389) | niedrig | Spezifikation | **[behoben]** Kleine Widersprüche und überholte Sätze in den Kapiteln (Sammelbefund) |
| [PB-390](#pb-390) | niedrig | Spezifikation | **[behoben]** Designentscheidungen, die überholt sind, ohne so gekennzeichnet zu sein |
| [PB-391](#pb-391) | niedrig | Spezifikation | **[behoben]** `partitionPoint` auf `T[]` und `Slice<T>` ist benutzbar, steht aber in keinem Kapitel der Bibliothek |
| [PB-392](#pb-392) | niedrig | Spezifikation | **[behoben]** Netz und TLS: Die Signaturen im Text lassen `nodiscard` weg |
| [PB-393](#pb-393) | niedrig | Spezifikation | **[behoben]** Öffentliche Member, die keine Regel nennt |

**J2 Englische Fassung**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-394](#pb-394) | mittel | Spezifikation | **[behoben]** Englische Fassung: Regeln mit umgekehrter oder falscher Aussage |
| [PB-395](#pb-395) | mittel | Spezifikation | **[behoben]** Englische Fassung: normative Sätze fehlen |
| [PB-396](#pb-396) | redaktionell | Spezifikation | **[behoben]** Englische Fassung: zerstörte Sätze und falsche Fachwörter |
| [PB-397](#pb-397) | redaktionell | Spezifikation | **[behoben]** Englische Fassung: fehlende Sätze und beschädigter Text |

**J3 Überholte und redaktionelle Stellen**

| Nr. | Schwere | Betrifft | Befund |
|---|---|---|---|
| [PB-398](#pb-398) | niedrig | Spezifikation | **[behoben]** V-4.8 sagt, Tupel hätten kein `==`, R-4.50 gibt ihnen eines |
| [PB-399](#pb-399) | niedrig | Spezifikation | **[behoben]** Kernkalkül 1.2: „Borrows … nie zurückgegeben werden“ |
| [PB-400](#pb-400) | niedrig | Spezifikation | **[behoben]** Kernkalkül 10.4: „mit `shared` bleibt er offen“ |
| [PB-401](#pb-401) | niedrig | Spezifikation | **[behoben]** R-12.1 und R-12.2 beschreiben Modi und einen gemeinsamen Zwischencode, die es so nicht gibt |
| [PB-402](#pb-402) | niedrig | Spezifikation | **[behoben]** R-11.22 (vorgebaute Zwischenrepräsentation) ist nicht umgesetzt und widerspricht R-11.33 |
| [PB-403](#pb-403) | niedrig | Spezifikation | **[behoben]** R-6.10 (`assert`) hat keinen Test, der abgelehnt werden muss |
| [PB-404](#pb-404) | niedrig | Spezifikation | **[behoben]** Kapitel 13: Geltungsbereich, Stand und Abschnittsnummern überholt |
| [PB-405](#pb-405) | niedrig | Spezifikation | **[behoben]** R-13.25, R-13.27 und V-13.10 beschreiben `shuffle` und `reverse` noch über `remove`/`insert` |
| [PB-406](#pb-406) | niedrig | Spezifikation | **[behoben]** R-13.42: Signaturen von `Iter.map` und `Iter.flatMap` überholt; `take` mehrdeutig |
| [PB-407](#pb-407) | redaktionell | Spezifikation | **[behoben]** R-13.41: Beschreibungen von `toDegrees` und `toRadians` vertauscht |
| [PB-408](#pb-408) | redaktionell | Spezifikation | **[behoben]** Abschnitt 9 beschreibt verzögerte Iteratoren als Adapterobjekte und führt HTTP weiter unter `cres.net` |
| [PB-409](#pb-409) | redaktionell | Spezifikation | **[behoben]** R-13.140 widerspricht R-13.146 |
| [PB-410](#pb-410) | redaktionell | Spezifikation | **[behoben]** Angaben, die R-13.20 und R-13.21 fehlen |
| [PB-411](#pb-411) | redaktionell | Spezifikation | **[behoben]** Texte: veraltete Zahlen, Lücken und Reste |
| [PB-412](#pb-412) | redaktionell | Spezifikation | **[behoben]** R-4.53: fehlendes Komma verdreht den Satz |
| [PB-413](#pb-413) | redaktionell | Spezifikation | **[behoben]** Veraltete Kopfzeilen und Statusabsätze |
| [PB-414](#pb-414) | redaktionell | Spezifikation | **[behoben]** R-8.19: ein eingeschobener Satz zerreißt die Aufzählung |
| [PB-415](#pb-415) | redaktionell | Spezifikation | **[behoben]** R-8.7: „sonst wird eine Exception geworfen“ bei Bereichsgrenzen |
| [PB-416](#pb-416) | redaktionell | Spezifikation | **[behoben]** Nummern, Verweise, Testköpfe (Sammelbefund) |
| [PB-417](#pb-417) | redaktionell | Spezifikation | **[behoben]** Aussagenkatalog: überholte Hinweise |
| [PB-418](#pb-418) | redaktionell | Spezifikation | **[behoben]** Testtabellen nennen vorhandene Tests nicht |
| [PB-419](#pb-419) | redaktionell | Spezifikation | **[behoben]** Kleine Unstimmigkeiten in Kapitel 15 und seinen Verweisen |
| [PB-420](#pb-420) | redaktionell | Spezifikation | **[behoben]** Kapitel 11: Bestandsliste und Exportregel sind unvollständig |
| [PB-421](#pb-421) | redaktionell | Spezifikation | **[behoben]** Kapitel 14 beschreibt den Stand vom November |
| [PB-422](#pb-422) | redaktionell | Spezifikation | **[behoben]** README und Werkzeugkapitel: veraltete und fehlende Angaben |

## 4. Befunde im Einzelnen

## Teil A – Prüfer (in `crescc` und `cresc` gleich, also in allen Umsetzungen)

Beide Prüfer sind Satz für Satz gleich gebaut. Jeder Befund hier steckt deshalb in `Checker.cres`, `Flow.cres`, `Program.cres` oder `Desugar.cres` und ebenso in `body.rs`, `flow.rs`, `defs.rs` oder `desugar.rs`. Die Gegenprobe meldet nichts, weil beide dasselbe annehmen.

### A1 Fehlende Leihen: angenommene Programme greifen auf freigegebenen Speicher zu

Gemeinsam ist: Der Prüfer hält eine Leihe nicht oder nicht lange genug fest. Danach darf ein anderer Teil desselben Ausdrucks den geliehenen Wert ersetzen oder verschieben.

<a id="pb-001"></a>
#### PB-001 Eine Auswahl `b ? x : y` / `x ?? y` oder ein Pfad hinter `(x as C)` ist als Argument, Empfänger, Schleifen- und Kettenquelle nicht geliehen

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Beide Prüfer leihen jeden Ort, von dem ein Wert kommen kann (`sources` und `lend_sources` in `body.rs`, `lendSources` in `Checker.cres`): beide Seiten einer Auswahl, auch verschachtelt, den Ort hinter `as` und `?.` und den Empfänger eines Ergebnisses `ref T`; als Argument, Empfänger, Schleifen- und Kettenquelle. Kapitel 5, 4.2 „Was ein Aufruf leiht“, Aussage R-5.9/e. Tests: ch05 `n319` bis `n331`, `l148`, ch13 `n117`. Neue Tabelle `combos.py --loans` (6.174 Fälle): Vor der Änderung nahmen beide Prüfer 2.505 der 3.233 abzulehnenden Fälle an, jetzt keinen.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Fehler in beiden Prüfern; Speicherfehler in allen Umsetzungen
- Regel/Stelle: R-5.9 und R-5.10 (Leihe auf Argument und Empfänger bis zum Ende des Aufrufs), R-5.17 (die Schleife leiht ihre Quelle), Tabelle der Wurzeln (`Cres Ownership Core Calculus.de.md:89`: Zeile „Auswahl `b ? x : y`, `x ?? y`“, Leihe „auf beiden Seiten“) und der Schritte (`:101`: ein Pfad hinter `as` leiht den Ort, an dem er beginnt), V-1. Ursachen: `Checker.cres:7648–7655` (`checkArgs`: `placeOf(x)` ist null → `continue` ohne Leihe; `lendBelow` nur bei `mut`), `6396` (`pendingRecv = placeOf(object)`) mit `7514–7531` und `7543–7547` (`recvPlace == null` → keine Leihe, auch nicht für ein Ergebnis `ref T`), `3409–3480` (`foreachStmt`: ohne `mut` keine Leihe; mit `mut` reicht `lendBelowPath` 2686–2688 bei einer Auswahl `lend = false` weiter); gleich in `cresc` `body.rs:4929, 4971–5029`.
- Programm:
```
class A { public: i64[] w = [1, 2, 3]; }
class U { public: static i64 eat(own A a) { return 1; } static i64 g(A a, i64 q) { return a.w.length * 10 + q; } }
i32 main(string[] args) { A a = new A(); A b = new A(); bool c = args.length == 0; print(U::g(c ? a : b, U::eat(a)).toString()); return 0; }
```
- Programm (Schleife):
```
class P { public: string s; constructor(string s) { this.s = s; } }
i32 main(string[] args) {
    P[] v = [new P("a"), new P("b")]; P[] w = [new P("c")];
    for (P x : (args.length < 9 ? v : w)) { v = [new P("neu")]; print(x.s); }
    return 0;
}
```
- Weitere Formen, alle angenommen und mit Zugriff auf Freigegebenes:
  - Argument: `a ?? b` mit `take(mut a)`, `a as B`; Lesen und `mut` auf dasselbe Objekt `U::two(c ? a : b, mut a)` (der lesende Parameter ändert sich).
  - Schleife: `for (P p : (c ? a : b).v) { a = new A(); … }`, `for (P p : a?.v ?? w) { a = null; … }`, `for ((P p, i64 n) : c ? v : w) { v.clear(); … }`, `for (mut P p : mut (c ? v : w)) { v.clear(); p.s = "x"; }`, `for (P p : (a as B)?.v ?? w) { a = new A(); … }`.
  - Empfänger, den ein Lambda während des Aufrufs ersetzt: `(c ? a : b).each(() => { a = new A(…); });`, `(a as B)?.each(…)`, `(c ? v : w).sortBy((P a, P b) => { v.clear(); return a.n - b.n; })`.
  - Kette: `(c ? v : w).seq().map((P p) => { v.clear(); return p.s; }).toVector()`, ebenso mit `forEach` und mit einer Methode, die `v` als `mut`-Argument bekommt.
  - Ergebnis `ref T` einer Methode auf einer Auswahl: `for (string s : (c ? a : b).lst()) { a = new A(); print(s); }` (nur AddressSanitizer meldet den Zugriff).
- Erwartet: Ablehnung wie mit dem Namen (`for (P p : v) { v.clear(); }` → R-5.17; `U::two(a, mut a)` → R-5.9; `v.sortBy(…)` → R-5.10).
- Beobachtet: angenommen; cresc eine leere Zeile oder `InternalError`, cresi ein Wert aus einem freigegebenen Objekt oder `InternalError` (`--check-access`: „read of a field of a freed object“), nativ Zugriffsverletzung. In einer Matrix aus 11 Formen, 7 Änderungen und 11 Stellen (500 Fälle) wurden 284 Fälle angenommen, davon 159 mit Zugriff auf ein freigegebenes Objekt; beide Prüfer entscheiden in allen 500 gleich. Mit bloßem Namen, Klammer und Element gibt es keinen Speicherfehler, und eine Slice aus einer Auswahl (`(c ? v : w)[0..2]`) wird richtig geliehen.
- Vorschlag: An allen Stellen dieselbe Abfrage „beide Seiten leihen“ benutzen (`lendChoice`, `Checker.cres:2695`, tut das schon für Ziele). `combos.py` kennt die Auswahl nur als `(c ? R : R).0` und belegt die Wurzel danach nur bei `bind_write` neu; Argument, Empfänger, Schleife und `switch` mit späterer Änderung der Wurzel kommen dort nicht vor.

<a id="pb-002"></a>
#### PB-002 `switch` über eine Auswahl (`c ? e : f`, `e ?? f`) oder ein Borrow-Ergebnis auf einer Auswahl leiht nichts

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Der Gegenstand eines `switch` mit Borrow-Bindung wird mit derselben Funktion geliehen wie bei PB-001. Dazu fehlte zur Laufzeit in allen Umsetzungen die Sperre, wenn beide Seiten der Auswahl in geteilten Objekten liegen (im Befund nicht genannt, von `combos.py --locks` gefunden). Aussage R-8.24/h. Tests: ch08 `n363` bis `n365`, `l135` bis `l138`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Fehler in beiden Prüfern (gleiche Wurzel wie PB-001, eigene Stelle)
- Regel/Stelle: R-8.24 (`Cres Statements and Expressions.de.md:122`: ein Zweig mit Borrow-Bindung leiht den Gegenstand bis zum Ende des Zweigs; ist er kein Ort, lebt der Wert bis zum Ende des `switch`), F-24, Tabelle der Wurzeln (`Cres Ownership Core Calculus.de.md:89`). Ursache: `Checker.cres:4566–4575`: `placeBelowAs()` ist bei einer Auswahl null, `readBase` (2551–2600) kennt keine Auswahl und leiht nichts; der Kommentar „ein Ergebnis ref T leiht den Empfänger schon für die ganze Anweisung“ stimmt nur, wenn der Empfänger selbst ein Ort ist (`recvPlace != null`, 7543).
- Programm (ebenso mit `e ?? f` und `e = null`, mit `a?.e ?? f` und `a = null`, mit `(c ? a : b).get()`):
```
class P { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
enum E { V(P p), N }
i32 main(string[] args) { E e = E::V(new P("e")); E f = E::V(new P("f")); bool c = args.length == 0; switch (c ? e : f) { case V(p): { e = E::N; print(p.s); } default: { print("d"); } } return 0; }
```
- Erwartet: Ablehnung wie bei `switch (e)` (R-8.24) und `switch (a.get())` (R-5.24).
- Beobachtet: angenommen; cresc `~e`, leere Zeile, `~f`; cresi `~e`, `e` (Text aus dem freigegebenen Objekt), `~f`; `cresi --check-access` „read of a field of a freed object“; nativ Zugriffsverletzung. Mit einer Bindung vom Grundtyp richtig, weil sie eine Kopie ist.

<a id="pb-003"></a>
#### PB-003 Die Leihen eines Lambda-Arguments gelten nicht für die Argumente danach: angenommen, Zugriff nach der Freigabe in allen drei Umsetzungen

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Die Leihen eines Lambdas bleiben in beiden Prüfern bis zum Ende des Aufrufs stehen und gelten auch für die Argumente danach, für jeden Typ (R-10.7, Entwurfsentscheidungen §24m). Tests: ch10 `n31` bis `n41`, `l10`; in ch08 `l43` und `l48` sind die Zeilen, die jetzt Fehler sind, durch erlaubte ersetzt.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüfungslücke (beide Prüfer gleich)
- Regel/Stelle: R-10.7 („Seine Borrows gelten für die Dauer dieses Aufrufs und gehen in die Loan-Prüfung des Aufrufs ein wie Borrow-Argumente (Kapitel 5, R-5.9 und R-5.10)“), Kernkalkül Abschnitt 7 („jede erfasste Variable wird für die Dauer des Aufrufs ausgeliehen“). Ursache: `Checker.cres:8467-8492` (`lambdaCaptures`) vergleicht die Erfassungen nur mit den schon bestehenden Leihen; `Checker.cres:7640-7663` (`checkArgs`) legt für ein Lambda keine eigenen an (`placeOf(x) == null` → `continue`). Ebenso `cres-sema/src/body.rs:5587-5597` und `5017-5023`
- Programm:
```
class B { public: i32 v; constructor(i32 x) { v = x; } destructor() { print("~" + v.toString()); } }
class U { public: static i32 fb(Func<i32> f, B b) { i32 a = f(); return a * 100 + b.v; }
    static i32 fown(Func<i32> f, own B b) { i32 a = f(); return a * 100 + b.v; } }
i32 main(string[] args) {
    B x = new B(1);
    i32 r = U::fb(() => { x = new B(9); return 1; }, x);      // angenommen
    B y = new B(2);
    i32 q = U::fown(() => { return y.v; }, y);                // angenommen
    print((r + q).toString()); return 0; }
```
- Erwartet: Fehler R-5.9 bzw. R-5.3 am zweiten Argument, wie bei umgekehrter Reihenfolge (`U::bf(x, () => { x = new B(9); … })`: `[R-10.7, R-5.9] The lambda uses x, which is currently borrowed read-only`) und wie bei `mut` statt Lambda (`U::m(mut x, x.n)`: `[R-5.9] x is borrowed mutably and cannot be read here`)
- Beobachtet: cresc und crescc nehmen beide an (die Ergebnisse je Aufruf einzeln ausgeführt; im ganzen Programm endet cresc schon beim ersten, cresi und nativ beim zweiten Aufruf). Erster Aufruf: `b` ist freigegeben, cresc `InternalError: Arithmetik auf diesen Werten`, cresi und nativ rechnen mit dem Rest (`101`), cresi mit `--check-access` und ASan melden den Zugriff. Zweiter Aufruf: cresc/cresi `InternalError` („nicht verfügbar“), nativ Absturz 0xC0000005
- Ebenso: `mut B b` (Schreibzugriff auf freigegebenen Speicher), `i32[]` (IndexError im leeren Rest), Slice (cresc Rust-Panik `cres-interp/src/lib.rs:226`, cresi IndexError, nativ `100`), Konstruktor, Methode, Funktionswert, direkt aufgerufenes Lambda, Feld, Element; zwei Lambdas, von denen eines ersetzt und das andere liest und dem Aufgerufenen das erste weiterreicht (teils mit nativem Absturz). Ketten sind nicht betroffen: Eine spätere Stufe, die die innere Quelle von `flatMap`, `zip`, `concat` ändert, wird abgelehnt
- Abgrenzung: PB-001 ist die fehlende Leihe bei einer Auswahl `c ? x : y`, `x ?? y`, `(x as C)` als Argument oder Empfänger; hier ist das Argument ein bloßer Name
- Frage: Der Konformitätstest `ch08` `l48` nimmt genau diese Form mit einem `string` an (`U::early(() => { s = "x" + "y"; }, s)`, Zeile 107, und zwei Lambdas, Zeile 109), obwohl `U::m4(mut s, s)` abgelehnt wird. Entweder gilt R-10.7 auch für `string` und Grundtypen (dann ist der Test zu ändern und PB-125 erledigt), oder R-10.7 nimmt kopierbare Werte aus; für Objekte, Vektoren, Tupel, Enums mit Daten und Slices muss die Leihe in jedem Fall gelten
- Programme zu den weiteren Formen (alle von beiden Prüfern angenommen):
  - zwei Lambdas, das zweite reicht das erste weiter: cresc `InternalError: Arithmetik auf diesen Werten`, cresi und nativ `~1`, `101`, `~9` (Rest des freigegebenen Objekts), ASan heap-use-after-free
```
class B { public: i32 v; constructor(i32 x) { v = x; } destructor() { print("~" + v.toString()); } }
class U { public: static i32 ap(B a, Func<i32> f) { i32 r = f(); return r * 100 + a.v; } static i32 hf(Func<i32> f, Func<Func<i32>, i32> g) { return g(f); } }
i32 main(string[] args) { B x = new B(1); print(U::hf(() => { x = new B(9); return 1; }, (Func<i32> h) => U::ap(x, h)).toString()); return 0; }
```
  - nullbare Variable, ein Lambda setzt sie auf `null`, das andere hat sie verengt: cresc und cresi `InternalError`, nativ Absturz 0xC0000005
```
class B { public: i32 v; constructor(i32 x) { v = x; } destructor() { print("~" + v.toString()); } }
class U { public: static i32 hf(Func<i32> f, Func<Func<i32>, i32> g) { return g(f); } }
i32 main(string[] args) { B? x = new B(1); print(U::hf(() => { x = null; return 1; }, (Func<i32> h) => { if (x != null) { i32 r = h(); return r + x.v; } return 0; }).toString()); return 0; }
```
  - `mut B`, `Slice<i32>` und `i32[]` nach dem Lambda: `104` (in ein freigegebenes Objekt geschrieben, `cresi --check-access`: „write of a field of a freed object“), dann nativ `100` aus dem geleerten Vektor, wo cresi `IndexError: Index 0 is outside 0..0` meldet und cresc mit einer Rust-Panik endet (`crates/cres-interp/src/lib.rs:226`), zuletzt `IndexError` statt des Werts des alten Vektors
```
class B { public: i32 v; constructor(i32 x) { v = x; } destructor() { print("~" + v.toString()); } void set(i32 x) mut { v = x; } }
class U { public: static i32 fm(Func<i32> f, mut B b) { b.set(3); i32 a = f(); b.set(4); return a * 100 + b.v; } static i32 fv(Func<i32> f, i32[] b) { i32 a = f(); return a * 100 + b[0]; } static i32 fs(Func<i32> f, Slice<i32> b) { i32 a = f(); return a * 100 + b[0]; } }
i32 main(string[] args) { B x = new B(1); print(U::fm(() => { x = new B(9); return 1; }, mut x).toString()); i32[] y = [1, 2]; print(U::fs(() => { y.clear(); return 1; }, y[0..2]).toString()); i32[] z = [1, 2]; print(U::fv(() => { z = [5]; return 1; }, z).toString()); return 0; }
```
  - ebenso: Konstruktor `new Q(() => { x = new B(9); return 1; }, x)`, Methode `y.with2(() => { x = new B(9); return 1; }, x)`, Funktionswert, direkt aufgerufenes Lambda, ein Feld von `this` statt der Variablen, ein Element `x[0]` nach `() => { x.clear(); return 1; }`
  - Schleife über den Vektor und `ref` im zweiten Lambda, während das erste den Vektor ersetzt: cresc und cresi `6`, `z5`, `1`, `101`; nativ `InternalError: length auf diesem Wert` (Exit 2), ASan heap-use-after-free. Einzeln ausgeführt gibt nativ die erste Schleife still `3` statt `6` aus, die dritte endet im Debug-Bau mit `OverflowError: Overflow: 17697675630720 is outside the range of i32`
```
class U { public: static i32 two(Func<i32> f, Func<Func<i32>, i32> g) { return g(f); } }
class M { public: string[] vs = ["elem" + 1.toString(), "zwei" + 1.toString()]; i32[] vi = [1, 2, 3]; string t = ""; constructor() { }
    i32 w() mut { vs = ["z" + 5.toString(), "zz" + 6.toString()]; vi = [10, 20, 30, 40]; t = "f" + 3.toString(); return 1; }
    void go() mut {
        print(U::two(() => w(), (Func<i32> h) => { i32 r = 0; for (string x : vs) { r += h() + cast<i32>(x.length); } return r; }).toString());
        print(U::two(() => w(), (Func<i32> h) => { ref string x = vs[0]; i32 r = h(); print(x); return r; }).toString());
        print(U::two(() => w(), (Func<i32> h) => { i32 r = 0; for (i32 x : vi) { r += x * 10 + h(); } return r; }).toString());
    } }
i32 main(string[] args) { M m = new M(); m.go(); return 0; }
```
  - richtig abgelehnt: der Empfänger (`x.with(() => { x = new B(9); return 1; })`: R-10.7, R-5.10) und jedes Argument vor dem Lambda (R-10.7, R-5.9)

<a id="pb-004"></a>
#### PB-004 `a == f()` auf Klassen: der linke Operand ist nicht geliehen, die rechte Seite darf ihn ersetzen

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Ein linker Operand, der nicht kopierbar ist, ist in beiden Prüfern geliehen wie ein Empfänger, solange der rechte ausgewertet wird; ebenso das erste Argument von `same`. R-4.24, R-13.7, Aussagen R-5.9/g und R-5.10/e. Tests: ch05 `n332` bis `n337`. Mit geteilten Operanden sperrt die Laufzeit: `l125` bis `l130`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Fehler in beiden Prüfern; Zugriff nach der Freigabe in allen Umsetzungen
- Regel/Stelle: R-4.24 (`a == b` ist `a.equals(b)`), R-8.2, R-5.9, R-5.10 (der Empfänger ist während der Argumente geliehen). Als Argument oder Empfänger (`C::show(p, change())`, `v.contains(change())`, `it.equals(change())`) lehnt der Prüfer dasselbe richtig ab.
- Programm:
```
class I { import Equatable<I>; public: string s; constructor(string x) { s = x; } bool equals(I o) { return s == o.s; } destructor() { print("~" + s); } }
class C { public:
    I it = new I("alt" + 1.toString());
    constructor() { }
    I change() mut { it = new I("neu" + 2.toString()); return new I("alt1"); }
    bool go() mut { return it == change(); }
}
i32 main(string[] args) { C c = new C(); print(c.go().toString()); return 0; }
```
- Erwartet: Fehler R-5.10 wie bei `it.equals(change())`.
- Beobachtet: angenommen; `~alt1` läuft vor dem Vergleich; cresc `false`, cresi und nativ `true`; `cresi --check-access` „read of a field of a freed object“, AddressSanitizer `heap-use-after-free`.
- Weitere Formen: `it < change()` mit `Comparable` (cresc `InternalError`, cresi `true`, nativ `false`); `v[0] == change()`, wenn `change()` den Vektor leert; mit einem Feld `shared I` (nativ Absturz 0xC0000005).

<a id="pb-005"></a>
#### PB-005 Ein Funktionswert kann freigegeben werden, während seine Argumente laufen oder während er selbst läuft

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Der Funktionswert ist in beiden Prüfern während seines Aufrufs geliehen wie ein Empfänger; in einem geteilten Objekt ist es in allen drei Laufzeiten bis zum Ende des Aufrufs lesend gesperrt. R-10.17, Aussage R-5.10/g. Tests: ch10 `n42` bis `n44`, ch05 `l133` bis `l135`.
- Schwere: **schwer** · Betrifft: Regel, Prüfer
- Art: Prüferfehler und Lücke in der Spezifikation; Folgen je Umsetzung verschieden
- Regel/Stelle: R-10.17 (Aufruf), R-5.10, R-5.17, R-12.6. Ursache: `Checker.cres:6303` (`callValue`) leiht den Funktionswert nicht; zur Laufzeit hält ihn während des Laufs niemand (`cres_rt.c:2952–2957`, `rt_call_value` ruft `c->fn` ohne eigenen Verweis; der Rumpf liest danach `c->cells`; ebenso `ByteRuntime`).
- Programm:
```
class U { public: static i32 eat(own Func<i32, i32> g) { return 1; } }
class A { public: Func<i32> h; constructor() { h = own () => 0; } }
i32 main(string[] args) {
    string s = "a" + args.length.toString();
    Func<i32, i32> f = own (i32 x) => x + cast<i32>(s.length);
    print(f(U::eat(f)).toString());
    shared A a = new A(); weak A w = a;
    a.h = own () => { shared A? x = w.lock(); if (x != null) { x.h = own () => 1; } return cast<i32>(s.length); };
    print(a.h().toString());
    return 0;
}
```
- Programm (Funktionswert in einem Vektor):
```
class O { public: Func<void>[] v = []; constructor() { } }
class B { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
i32 main(string[] args) {
    shared O o = new O(); weak O w = o; B b = new B("b" + args.length.toString());
    Func<void> f = own () => { shared O? p = w.lock(); if (p != null) { p.v.clear(); } print("noch " + b.s); };
    o.v.push(f); o.v[0](); print("ende " + o.v.length.toString());
    return 0;
}
```
- Erwartet: `f(U::eat(f))` wird abgelehnt (`f` ist während des Aufrufs geliehen). Dass ein laufendes Lambda sich selbst über einen `weak`-Verweis ersetzt oder entfernt, braucht eine Regel: `BorrowError` wie bei einem Methodenaufruf, oder der laufende Wert bleibt bis zum Ende bestehen (`noch b0`, `~b0`, `ende 0`).
- Beobachtet: angenommen. Erstes Programm: cresc `3` und `2`, cresi und nativ `InternalError`, mit AddressSanitizer `heap-use-after-free` in beiden Fällen. Zweites Programm: cresc `noch b0`, `ende 0`, der Destruktor von `b` läuft nie; cresi `~b0`, `InternalError: Variable ist nicht verfügbar`; nativ Zugriffsverletzung. Dasselbe, wenn das Lambda sein eigenes Tupelelement ersetzt (`p.v[0].0 = own () => …`). Richtig sind ein über `ref` gebundenes Feld und ein geteilter Funktionswert, dessen letzter Verweis im Lauf fällt.
- Vorschlag: Den Funktionswert im Prüfer wie einen Empfänger leihen und zur Laufzeit während des Aufrufs einen Verweis halten (`rc++`/`rc--` in `rt_call_value`).
- Hält der Funktionswert ein geteiltes Objekt, läuft dessen Destruktor in cresc nie:
```
class B { public: Func<void>[] cbs = []; destructor() { print("~B"); } }
class P { public: string s = "p"; destructor() { print("~P"); } }
i32 main(string[] args) {
    shared B b = new B();
    weak B w = b;
    { shared P p = new P(); b.cbs.push(own () => { shared B? q = w.lock(); if (q != null) { q.cbs.clear(); } print("nach " + p.s); }); }
    b.cbs[0]();
    print("ende " + b.cbs.length.toString());
    return 0;
}
```
  cresc `nach p`, `ende 0`, `~B` ohne `~P`; cresi `~P`, `~B`, `InternalError: Variable ist nicht verfügbar`; nativ Zugriffsverletzung. Über eine Leihe (`ref Func<void>? f = cb; f()`, `b.n?.run(h)`, `K::g(h.v[0], h)`, Schleife über den Vektor) melden alle drei richtig `BorrowError`; nur der direkte Aufruf über ein Element oder Feld nimmt keine Sperre.

<a id="pb-006"></a>
#### PB-006 Vergleich eines Tupels, das die rechte Seite ersetzt: der linke Operand ist nativ nur eine Sicht

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Ein kopierbarer linker Operand steht nativ fest, bevor die rechte Seite läuft (`copyViewLevel` und `holdView` in `CGen.cres`, wie vorher nur bei `string`); ein nicht kopierbarer ist jetzt geliehen (PB-004). Aussage R-5.10/f. Tests: ch05 `l146`, `n336`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Fehler im nativen Code (debug und release)
- Regel/Stelle: R-8.2 (der linke Operand steht fest), R-4.35. Ursache: `CGen.cres:10514–10518` (`binary`): `holdStr` hält nur einen `string` über einen späteren Aufruf, ein Tupel, Objekt oder Enum bleibt eine Sicht auf den Platz.
- Programm:
```
class C { public:
    (string, i32) p;
    constructor() { p = ("alt" + 1.toString(), 1); }
    (string, i32) change() mut { p = ("neu" + 2.toString(), 2); return ("alt1", 1); }
    bool go() mut { return p == change(); }
}
i32 main(string[] args) { C c = new C(); print(c.go().toString()); return 0; }
```
- Erwartet: `true` ohne Zugriff auf freigegebenen Speicher.
- Beobachtet: cresc und cresi `true`; nativ mit AddressSanitizer `heap-use-after-free`, ohne ihn hier zufällig richtig. Mit einem Feld `(i32, i32)` liefert nativ still `false` statt `true`. `same(it, change())` liefert nativ `true` statt `false`, wenn das neue Objekt an der Adresse des freigegebenen liegt (`same`: `CGen.cres:11806–11814`).
- Betroffen sind `==` und `!=` auch dann, wenn das Tupel in einem geteilten Feld, einem Vektor- oder Tupelelement, einer erfassten oder einer nullbaren Variable steht (in einer Reihe aus 1332 Fällen je Tupeltyp 9 bis 75 falsche Ergebnisse nativ, keines in cresi und cresc).

<a id="pb-007"></a>
#### PB-007 Vergleich mit einem Tupel-Literal links: geprüft wird rechts zuerst, ausgewertet links zuerst

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Beide Prüfer gehen auch dann von links nach rechts vor, wenn links ein Tupel-Literal steht. Test: ch05 `n338`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-8.2. Ursache: `Checker.cres:5836` (`operandsRaw`) prüft das Literal nach dem rechten Operanden, um dessen Typ als Kontext zu benutzen; die Flussanalyse läuft damit in falscher Reihenfolge.
- Programm:
```
class Foo { public: i32 v = 3; }
class U { public: static i32 eat(own Foo f) { return 1; } static (i32, i32) pair(i32 v) { return (1, v); } }
i32 main(string[] args) { Foo f = new Foo(); print(((U::eat(f), 3) == U::pair(f.v)).toString()); return 0; }
```
- Erwartet: R-5.4 an `f.v`.
- Beobachtet: angenommen; cresc und cresi `InternalError`, nativ Zugriffsverletzung.

<a id="pb-008"></a>
#### PB-008 Nullbares Grundwert-Argument (`i32?`, `string?`) aus einem `shared`-Objekt, das ein späteres Argument ersetzt: die Sperre wird im freigegebenen Objekt gelöst und verändert fremde Daten

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Ein nullbarer Grundwert und `string?` sind als Argument eine Kopie; keine Laufzeit sperrt dafür mehr (`lends` entscheidet in allen dreien nach dem Kern des Typs, wie die Prüfer). Aussage R-5.9/f. Test: ch05 `l147`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Fehler im nativen Code (Schreibzugriff auf freigegebenen Speicher); Prüfer und Laufzeiten sind sich uneins, ob das Argument geliehen ist
- Regel/Stelle: R-5.26 (`T?` aus kopierbaren Teilen ist kopierbar), R-5.9, Kapitel 5 „Sperren für Pfade“ (ein gesperrtes Objekt bleibt am Leben). Ursache: `CGen.cres:9688–9694` (`lends`: `c.types.kind(t) != TK::Prim`, ohne `core`; ebenso `VmLower.cres:2264`, `cres-interp/src/lib.rs:4256`) gegen den Prüfer `Checker.cres:7660` (`types.kind(types.core(at)) != TK::Prim`): Der Prüfer leiht `i32?` und `string?` nicht und erlaubt die Änderung, der native Code sperrt trotzdem. `PlaceRt.cres:286–301` (`keepRef`) verlässt sich darauf, dass „die Prüfung die Änderung ausschließt“, und hält das Objekt nicht; `rt_unlock` (`cres_rt.c:2526`) schreibt danach in den freigegebenen Block.
- Programm:
```
using cres.text.StringBuilder;
class Box { public: string? o = "drei"; i64 a = 1; constructor() { } }
class U { public: static string two(string? a, i32 b) { return (a ?? "-") + b.toString(); }
    static string rep(i64 n) { StringBuilder s = new StringBuilder(); for (i64 i = 0; i < n; i++) { s.append("a"); } return s.toString(); } }
class M { public: shared Box h = new Box(); string[] keep = [];
    i32 ci(i32 r) mut { h = new Box(); for (i64 n = 40; n < 160; n++) { keep.push(U::rep(n)); } return r; }
    void go() mut { print(U::two(h.o, ci(1))); for (string t : keep) { if (t != U::rep(t.length)) { print(t); } } } }
i32 main(string[] args) { M m = new M(); m.go(); return 0; }
```
- Erwartet: `drei1`, sonst nichts (cresc, cresi).
- Beobachtet: nativ zusätzlich ein Text aus `a` mit einem fremden Zeichen darin: Ein unbeteiligter Text hat sich geändert, weil die Zahl der Sperre mitten in ihm um 1 verringert wird. Mit `i32? o` hängt das debug-Programm, release meldet einen Text als ungleich. AddressSanitizer: `heap-use-after-free` in `rt_unlock`. Ebenso `oh?.n`, `h.vo[0]` (`i32?[]`), der Konstruktor `new K(h.o, ci(1))`, der Funktionswert `fv(h.o, ci(1))`, Elemente eines Vektors `shared Box[]`, `c ? h.on : oh?.on` und ein Parameter `T` einer generischen Methode.
- Folge ohne Speicherfehler, in allen Umsetzungen: `U::w(h.o, h)` mit `static void w(i32? a, shared Box b) { b.v = 1; }` endet mit `BorrowError`, mit `i32 a` nicht.
- Vorschlag: Überall dieselbe Entscheidung; mit `core` in `lends` entfällt die Sperre, der Wert wird kopiert. Für Enums ohne Daten und Tupel aus Grundwerten, die R-5.26 ebenfalls kopierbar nennt, leiht auch der Prüfer.

<a id="pb-009"></a>
#### PB-009 `return` eines Borrows aus `try`, dessen Quelle der `finally`-Block ersetzt

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Der Ort eines zurückgegebenen Borrows bleibt im `finally`-Block lesend geliehen. R-9.17. Test: ch09 `n13`.
- Schwere: **schwer** · Betrifft: Regel, Prüfer
- Art: Lücke im Prüfer (beide) und in der Spezifikation; Zugriff nach der Freigabe in allen Umsetzungen
- Regel/Stelle: R-5.23, R-9.9 (`finally` läuft nach dem Auswerten des Ergebnisses); R-9.17 nennt nur Verschieben und Zuweisen, nicht Borrows.
- Programm:
```
class I { public: string s; constructor(string x) { s = x; } destructor() { print("~" + s); } }
class C { public:
    I it = new I("alt" + 1.toString());
    constructor() { }
    ref I get() mut { try { return it; } finally { it = new I("neu" + 2.toString()); } }
}
i32 main(string[] args) { C c = new C(); print(c.get().s); return 0; }
```
- Erwartet: Fehler des Prüfers, denn der zurückgegebene Borrow lebt über den `finally`-Block hinaus.
- Beobachtet: angenommen; cresc gibt einen leeren Text aus, cresi liest das freigegebene Objekt (`--check-access`: „read of a field of a freed object“), nativ Absturz 0xC0000005. Ergebnisse vom Typ `string` und Tupel sind richtig.
- Vorschlag: `finally` wie eine Verwendung nach dem `return` prüfen: Ein Schreibzugriff auf den zurückgegebenen Ort ist ein Fehler.

<a id="pb-010"></a>
#### PB-010 Die Quelle von `concat` ist nicht geliehen: Lambdas davor können sie ändern, gelesen wird der neue Stand

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Die Quellen von `concat` und `zip` werden vor der Schleife gebunden und sind bis zum Ende der Kette geliehen, auch hinter einer sammelnden Stufe (`bindLoop` in `Desugar.cres`, Zwilling `desugar.rs`). R-13.110. Tests: ch13 `n118`, `l194`. In Compiler, Standardbibliothek und Bibliotheken ist kein Programm betroffen.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Implementierungsfehler (falsche Annahme mit abweichendem Ergebnis, alle Umsetzungen gleich)
- Regel/Stelle: R-13.110: „Die Quelle von `concat` (R-13.111) wird wie die Quelle der Kette genau einmal ausgewertet, nach ihr und vor dem ersten Element“; „Die Quelle bleibt bis zum Ende der Kette geliehen …; sie in einem Lambda oder im Schleifenrumpf zu ändern ist ein Fehler (Kapitel 5, Satz 5.2)“; Plan :2714 „Loan der Quelle über den ganzen Ausdruck“. Ursache: Namen und Felder gelten als „reine“ Quelle (`Desugar.cres:1733 pure`, `finishGeneral`/`openSub`) und stehen erst in der zweiten Schleife.
- Programm:
```
i32 main(string[] args) {
    i64[] w = [5];
    i64[] v = [1, 2];
    print(v.seq().map((i64 x) => { w = [9, 9]; return x; }).concat(w.seq()).map((i64 x) => x.toString()).join(","));
    return 0;
}
```
- Erwartet: Ablehnung (wie bei der ersten Quelle: „[R-10.7, R-5.17] The lambda uses w, which is currently borrowed read-only“; `zip(w)` wird ebenso abgelehnt), jedenfalls nicht `9,9`
- Beobachtet: angenommen; alle Umsetzungen liefern `1,2,9,9`. Mit `w.push(9)` im Lambda `1,2,5,9,9`, mit `replace(mut w, [])` `1`, mit einem Feld, das eine `mut`-Methode ersetzt, ebenso der neue Stand. Ist die Quelle ein Aufruf (`concat(S::mk(w).seq())`) oder `Seq::range(0, n)`, gilt dagegen der Stand vor dem ersten Element.
- Verwandt: Hinter einer sammelnden Stufe ist die Leihe bei `concat` ganz aufgehoben, bei einer einzelnen Quelle nicht: `v.seq().concat(w.seq()).sorted().map((i64 x) => { w.push(1); return x; }).count()` wird angenommen, `w.seq().map((i64 x) => x).sorted().map((i64 x) => { w.push(1); return x; }).count()` abgelehnt (R-10.7, R-5.17). Speicherfehler entstehen daraus nicht, weil `concat` vor einer sammelnden Stufe nur kopierbare Elemente zulässt (R-13.118).

<a id="pb-011"></a>
#### PB-011 Eine Funktionsvariable als Argument einer Stufe wird je Element neu gelesen statt einmal vor der Schleife

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Der Funktionswert einer Stufe wird einmal vor der Schleife ausgewertet und ist bis zum Ende der Kette geliehen; ihn im Rumpf oder in einer späteren Stufe zu ersetzen ist ein Fehler. R-13.110. Tests: ch13 `n119` bis `n121`, `l195`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (alle Umsetzungen gleich), Widerspruch zur Regel
- Regel/Stelle: R-13.110: „Die Argumente der Stufen und der Endoperation (Lambdas, `n`, `acc`, `sep`) werden einmal vor der Schleife ausgewertet“. Ursache: `funValue` setzt einen Namen unverändert ein (`Desugar.cres:3744–3763`, Zweig `fn.kind == "name"`; ebenso `desugar.rs`); jeder andere Ausdruck wird vorher mit `ref` gebunden.
- Programm:
```
i32 main(string[] args) {
    own Func<i64, i64> f = own (i64 x) => x * 10;
    i64[] v = [1, 2, 3];
    for (i64 x : v.seq().map(f)) { print(x.toString()); f = own (i64 y) => y * 1000; }
    return 0;
}
```
- Erwartet: 10, 20, 30 – oder eine Ablehnung, weil `f` für die Kette geliehen ist. Mit `map(c.f)` (Feld eines Objekts) wird die Zuweisung im Rumpf tatsächlich mit R-5.17 abgelehnt.
- Beobachtet: 10, 2000, 3000 in allen Umsetzungen (die Umschreibung ist gemeinsam). Ebenso in einer späteren Stufe (`.map(f).map((i64 x) => { f = …; return x; })`), mit `filter(f)` und mit einem eigenen Feld `f` ohne `this.`, auch wenn eine Methode es im Rumpf neu setzt.

<a id="pb-012"></a>
#### PB-012 V-13.6 (Rückgabe eines Borrows über eine `ref`-Variable oder eine Schleifenvariable) ist nicht umgesetzt

- **Stand 23.12.2026: behoben, eingecheckt als 7ee07de.** Umgesetzt wie entschieden: V-13.6, dazu `return null;` und die Auswahl `return b ? x : y;`, solange der Borrow von `this` ausgeht.
  - Beide Prüfer bestimmen jetzt die Herkunft des Borrows (`borrow_source`, `borrowSource`): von `this`, von hinter einem `shared`-Verweis oder von anderswo. Eine `ref`-, Schleifen- oder `case`-Variable, ein Teil einer Zerlegung und eine lokale Slice merken sich ihre. Die Regel steht in Kapitel 5, 4.4 („Woher ein zurückgegebener Borrow kommt“), dazu V-13.6, R-9.17, §24m und die Aussagen R-5.23/f bis /j.
  - Für `return mut x;` mit einer Variable vom Grundtyp, `string` oder Tupel geben die drei Laufzeiten jetzt den Ort zurück statt einer Kopie.
  - Die Hilfsfelder, die immer `null` waren, sind aus `Deque`, `PriorityQueue`, `SortedMap` und `SortedSet` entfernt.
  - Tests: ch05 `l158` bis `l164`, `n339` bis `n363`, ch09 `n14` bis `n16`; Tabelle `combos.py --returns`.
  - Nachgestellt, beide Prüfer gleich (R-5.23): Abgelehnt werden das Schleifenelement, die `ref`-Variable, `return byName.get(name);`, `return entries.first();` und der eigene Borrow-Aufruf `return at(i);`, die V-13.6 nennt; ebenso `return null;` bei einem Ergebnis `ref T?` und die Auswahl `b ? entries[1] : this.none`, die V-13.6 nicht nennt. Eine Klasse kann einen Eintrag ihrer `Map` also gar nicht als Borrow weitergeben, und „nicht gefunden“ braucht ein Feld, das immer `null` ist (so in `Deque`, `PriorityQueue`, `SortedMap` und `SortedSet`).
  - Versuch außerhalb des Projekts: Ohne die Meldung der Prüfer liefern die lesenden Formen in `cresc`, in `cresi` mit Zugriffsprüfung und nativ mit AddressSanitizer das Richtige. Für `return mut x;` mit einer Schleifen- oder `ref mut`-Variable vom Grundtyp, `string` oder Tupel gaben alle drei Laufzeiten dagegen eine Kopie statt des Orts zurück; sie sind mit zu ändern.
  - Dazu gehört [PB-425](#pb-425): Hinter `shared` prüfen beide Prüfer die Herkunft nicht.
  - Verboten bleiben müssen Borrows auf Parameter, eigene lokale Werte, Zwischenwerte und alles hinter `shared`; bei `return` in `try … finally` bleiben die Quellen geliehen (R-9.17).
- Schwere: **mittel** · Betrifft: Prüfer
- Art: falsche Ablehnung oder veralteter Beschluss (beide Prüfer gleich)
- Regel/Stelle: V-13.6 (`Cres Standard Library.de.md:20`, `Cres Design Decisions.de.md:412`) gegen R-5.23 (`Cres Ownership Core Calculus.de.md:296 ff.`); `Checker.cres:3505–3535` (`returnStmt` verlangt `pl.root == -1`).
- Programm:
```
class D { public: i64 k = 1; }
class A { public: D[] v = [new D()]; ref D at(i64 i) { ref D r = v[i]; return r; } ref D find() { for (D d : v) { return d; } return v[0]; } }
i32 main(string[] args) { print(new A().at(0).k.toString()); return 0; }
```
- Erwartet: angenommen (V-13.6).
- Beobachtet: beide Prüfer lehnen mit R-5.23 ab.

### A2 Ausdrücke mit Fehlertyp und abgeleitete Typen, die niemand mehr prüft

Gemeinsam ist: Ein Ausdruck erhält einen Fehlertyp oder einen Typ, den man nicht hinschreiben dürfte, und es erscheint keine Meldung. Alles, was davon abhängt, gilt danach als in Ordnung.

<a id="pb-013"></a>
#### PB-013 Kette: Liefert das Lambda von `map` `null` oder keinen Wert (`void`), schaltet das die Typprüfung für alles danach ab – Zahl als Objekt gelesen, Absturz

- **Stand 24.12.2026: behoben, eingecheckt als 0769920.** Die Ursache war breiter und ist für [PB-013](#pb-013) bis [PB-016](#pb-016) und [PB-019](#pb-019) gemeinsam behoben.
  - Ein Typ mit einer Lücke (Fehlertyp, `null` oder `void` im Inneren; `unfinished` in `ty.rs` und `Ty.cres`) ist kein Kontext mehr für die zweite Prüfung: nicht für die spät typisierte Hilfsvariable einer Kette, nicht als Typargument und nicht für einen Parameter, dessen Typ damit offen ist. Sie meldet deshalb, was die stille Probe fand.
  - `null` ohne Kontext (R-4.40) und ein Aufruf ohne Ergebnis (R-4.45) werden dort gemeldet, wo sie stehen: in einer Kette, als Element eines Vektor- oder Tupelliterals und als einziges Ergebnis eines Lambdas (`no_value`, `noValue`).
  - Die vorgeschlagene Sicherung haben jetzt beide Prüfer: Bleibt ein solcher Typ ohne Fehlermeldung stehen, melden sie einen internen Fehler (R-1.5), und `crescc diagnose` sagt nicht „ok“ (`require_types`, `requireTypes`).
  - Kapitel 4 (R-4.40, R-4.45) und 10 (R-10.3) sagen es genauer. Tests: ch04 `n99` bis `n109`, `l50`; ch10 `n50` bis `n52`; ch13 `n122` bis `n127`, `l196`; Tabelle `combos.py --inferred`, die 12 Werte, 14 Hüllen und 22 Stellen zusammensetzt (3.450 Fälle). Der Stand davor nahm 1.132 der 1.609 falschen Fälle an.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfer gleich)
- Regel/Stelle: R-4.40 („Das Literal `null` braucht einen Kontext mit nullbarem Typ“), R-4.45 („Es gibt keine Werte … vom Typ `void`“), R-13.111 (`map(Func<T, U> f)`), Satz 5.1. Ursache: `cres-compiler/front/src/compiler/sema/Checker.cres`:4208–4210 und `cresc/crates/cres-sema/src/body.rs`:2493: Die spät typisierte Hilfsvariable der Kette bekommt bei `Null`/`Void` den **Fehlertyp, ohne dass etwas gemeldet wird**. Der Fehlertyp ist mit allem verträglich, also schweigen alle folgenden Prüfungen. (Für ein gewöhnliches `var x = null;`/`void` meldet Checker.cres:3837–3846 richtig R-4.40/R-4.45.)
- Programm:
```
class B { public: string s; constructor() { s = "b"; } }
i32 main(string[] args) {
    i32[] v = [1, 2];
    var x = v.seq().map((i32 a) => null).toVector();
    x.push(12345678);      // beliebiger Typ
    B q = x[2];            // beliebiger Typ
    print(q.s);
    return 0;
}
```
  Kürzer: `v.seq().map((i32 a) => null).forEach((B b) => print(b.s));` · `for (B q : v.seq().map((i32 a) => print("p"))) { print(q.s); }`
- Erwartet: Fehler R-4.40 bzw. R-4.45 am Lambda.
- Beobachtet: beide Prüfer nehmen an. Nativ (debug und release) Zugriffsverletzung 0xC0000005; ASan: „access-violation on unknown address 0x000000bc617e“ = 12345678 + 0x30, die gewählte Zahl wird als Zeiger benutzt. cresi und cresc: `InternalError`. Ohne Absturz, aber falsch: `i32 q = x[0]` ist nativ `0`, in cresc `null`; `.map((string b) => b.length)`, `.sum()`, `.join(",")` nach `map(… null)`/`map(… void)` enden mit `InternalError`; `.map((i32 a) => null).concat(v)` mischt Elementtypen (R-13.114); `x.foo().bar` wird angenommen. Auch über `filter`, `fold`, `enumerate`, `zip`, `reversed`, `partition`, `mapNotNull` und mit Blocklambda (`{ return null; }`), Funktionswert (`var g = own (i32 a) => { return null; };`) oder einem Rumpf, der nur wirft.
- Dazu, ohne Folgen zur Laufzeit (Teil `void` auch PB-019): `void` und `null` als Elementtyp eines Literals ohne Kontext werden angenommen: `var a = [print("x")];` (Typ `void[]`), `var t = (print("x"), 2);`, `var n = [null];`, `var u = (null, 1);`, `own () => { return null; }` (gegen R-4.45, R-4.40); ebenso als abgeleitetes Typargument: `T::id((null, 1))`, `T::id([null])`, `T::id([print("y")])` mit `static own R id<R>(own R a)`.
- Vorschlag: an der genannten Stelle R-4.40/R-4.45 melden (Stelle des Lambdas), ebenso in `arrayLiteral` und im Tupelliteral; dazu eine Sicherung im Prüfer: Entsteht ein Fehlertyp, ohne dass eine Meldung ausgegeben wurde, ist das ein interner Fehler (`crescc diagnose` darf dann nicht „ok“ sagen).

<a id="pb-014"></a>
#### PB-014 Slice in einem Tupel oder Vektor wird angenommen, sobald der Typ abgeleitet ist (generische Methode, Kette): Zugriff nach der Freigabe und Typverwechslung

- **Stand 24.12.2026: behoben, eingecheckt als 0769920.** Mit [PB-013](#pb-013) behoben: Beide Prüfer melden die Slice, wo sie steht (R-4.51), beliebig tief. Die Tabelle fand dazu ein `own`-Lambda, dessen abgeleitetes Ergebnis eine Slice ist, in einem Tupel oder Vektor; auch das ist jetzt ein Fehler. R-4.51, Aussagen R-4.51/d und /e. Tests: ch05 `n364` bis `n369`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfer gleich)
- Regel/Stelle: R-4.51 („An jeder anderen Stelle sind sie ein Fehler: als Element eines Vektors, … eines Tupels … Das gilt ebenso, wenn der Typ abgeleitet wird“; „ein Ergebnis der Kette sind sie nicht, also auch nicht über `first()`, `minBy`, `toVector()`“), Satz 5.1. Ursache: Der Typ wird zuerst in einer stillen Probe bestimmt; dabei wird die Slice im Tupel durch den Fehlertyp ersetzt (`Checker.cres`:5007–5009, 5480–5485), die Meldung aber unterdrückt. Danach wird derselbe Ausdruck mit diesem Typ als Erwartung geprüft, und die Bedingung `(et < 0 || !types.isError(et)) && sliceStored(…)` unterdrückt die Meldung noch einmal; `arrayLiteral` prüft mit erwartetem Elementtyp gar nicht auf Slices (5457–5469). `types.isError(arg)` sieht einen Fehlertyp **im Inneren** (`(i64, <Fehler>)`) nicht. Das Element hat danach den Fehlertyp und ist mit allem verträglich. `body.rs` ebenso (`array_literal`, Tupel, 3355 ff.).
- Programm 1 (naheliegend: Abschnitte mit Nummer sammeln):
```
i32 main(string[] args) {
    i32[] v = [1, 2, 3, 4, 5];
    var parts = v.seq().map((i32 a) => a * 10).chunked(2).enumerate().toVector();
    for (i64 i = 0; i < parts.length; i++) { print($"{parts[i].0}: {parts[i].1[0]}"); }
    return 0;
}
```
- Programm 2 (ohne Kette):
```
class T { public: static own R id<R>(own R a) { return a; } }
i32 main(string[] args) {
    i32[] v = [1, 2, 3];
    var x = T::id((1, v[0..2]));
    v = [7, 8, 9];
    Slice<i32> s = x.1;        // ebenso: i64 n = x.1;  B b = x.1;  x.1 = 12345678;
    print(s[0].toString());
    return 0;
}
```
- Programm 3 (still falscher Wert; statt `42` nativ zum Beispiel `3078061359536`):
```
i32 main(string[] args) {
    i64[] v = [40, 41, 42];
    var p = v.seq().map((i64 a) => a).chunked(2).enumerate().last();
    if (p != null) { i64 r = p.1[0]; print(r.toString()); }
    return 0;
}
```
- Programm 4 (gewählte Zahl als Objekt):
```
class B { public: string s; constructor(string a) { s = a; } }
class T { public: static own R id<R>(own R a) { return a; } }
i32 main(string[] args) {
    i32[] v = [1, 2, 3];
    var x = T::id((1, v[0..2]));
    x.1 = 12345678;
    B b = x.1;
    print(b.s);
    return 0;
}
```
- Erwartet: R-4.51 wie bei `var x = (1, v[0..2]);` und bei `(i64, Slice<i32>)[] parts = …`.
- Beobachtet: beide Prüfer nehmen an. Programm 1 und 2: nativ (debug, release) Zugriffsverletzung 0xC0000005, ASan `heap-use-after-free`; Programm 3 und dasselbe mit `.find(…)`/`.minBy(…)` geben nativ still falsche Zahlen aus (Exit-Code 0, bei jedem Lauf andere), ASan `heap-use-after-free`; cresi `IndexError: Index 0 is outside 0..0`, cresc bricht mit einem Rust-`panic` ab (Exit 3). `B b = x.1; print(b.s);`: ASan `heap-buffer-overflow`, nativ leere Ausgabe mit Exit 0; Programm 4: Zugriff auf Adresse 0xbc617e (12345678 + 0x30), nativ 0xC0000005, cresc und cresi `InternalError`; `i64 n = x.1;` gibt eine Adresse aus. Zum Nachstellen: Ein Aufruf direkt am Element ohne Typ (`p.1[0].toString()` statt `i64 r = p.1[0];`) endet nativ schon vorher mit `InternalError: Feld toString auf diesem Wert`; ebenso in PB-016.
  Ebenso: `T::id([v[0..2]])`, `T::ap((i32 a) => (a, v[0..2]))` mit `ap<R>(Func<i32, R> f)`, `v.seq().map((i64 a) => (a, v[0..a])).toVector()`, `… .map((i64 a) => [v[0..a]])`, `groupBy(k, …)`, `windowed(2).enumerate().last()`.
  Umfang (4802 Programme: 7 unzulässige Werte × 14 Hüllen aus Tupel, Vektor, `? :`, Klammern × 49 Zusammenhänge): Eine Slice in Tupel oder Vektor wird in 22 bis 27 Zusammenhängen angenommen, und zwar in allen mit abgeleitetem Typ: Argument und Lambda einer generischen Methode, `map`, `groupBy`, `toMap`, `sortedBy`, `minBy`, `distinctBy`, `zip`, `enumerate`, `reversed`, `Maps::from`, `for` und Kette über `T::id(…)`. Richtig abgelehnt werden `[]` ohne Typ, Borrows auf Objekte und Funktionsparameter in allen Zusammenhängen.
- Vorschlag: Fehlertypen im Inneren erkennen (abgeleitetes Typargument und spät typisierte Hilfsvariable: enthält der Typ einen Fehler, den Ausdruck noch einmal ohne Erwartung und nicht still prüfen); `sliceStored` in `arrayLiteral` immer aufrufen. Tests zu `n70`, `n73`, `n80`, `n84` je mit generischer Methode, Lambda und mehrteiligem Element.

<a id="pb-015"></a>
#### PB-015 `map`/`mapNotNull` mit `b ? slice : null`: Lambda liefert eine Slice, auch eines Zwischenwerts – Zugriff nach der Freigabe

- **Stand 24.12.2026: behoben, eingecheckt als 0769920.** Mit [PB-013](#pb-013) behoben: Eine nullbare Slice bleibt nur noch dann ungemeldet, wenn die Hilfsvariable ein schon gemeldetes Ergebnis weitergibt (etwa von `first`). R-4.51. Tests: ch05 `n370`, `n371`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfer gleich)
- Regel/Stelle: R-4.51 („ein Lambda, das eine Slice liefert“ ist ein Fehler), R-5.17. Ursache: `Checker.cres`:4245 `if (chainVar && !types.isNullable(vt))` überspringt die Prüfung für nullbare Typen, weil sie „erst die Weitergabe eines schon gemeldeten Ergebnisses“ seien; bei einem eingesetzten Lambda mit `? … : null` ist das falsch.
- Programm:
```
i32 main(string[] args) {
    i64[] w = [1, 2, 3];
    w.seq().mapNotNull((i64 a) => a > 1 ? [cast<i32>(a), 2][0..1] : null).forEach((Slice<i32> s) => print(s[0].toString()));
    return 0;
}
```
  Zweites Programm:
```
i32 main(string[] args) {
    i32[] v = [3, 1, 2]; i64[] w = [1, 2, 3];
    var x = w.seq().map((i64 a) => a > 0 ? v[0..a] : null).last();
    v = [9];
    if (x != null) { print(x[0].toString()); }
    return 0;
}
```
  Auch `for (Slice<i32> s : w.seq().mapNotNull((i64 a) => a > 1 ? v[0..a] : null)) { v = [5]; print(s[0].toString()); }` (die Quelle wird im Rumpf ersetzt, weil keine Leihe besteht).
- Erwartet: R-4.51 wie bei `map((i64 a) => v[0..a])` und bei einem Blocklambda (`{ if (a > 1) { return v[0..a]; } return null; }`), die beide richtig abgelehnt werden.
- Beobachtet: beide Prüfer nehmen an; nativ 0xC0000005, ASan `heap-use-after-free`, cresi `IndexError`, cresc `panic`.
- Vorschlag: die Ausnahme auf Werte beschränken, die selbst eine Hilfsvariable der Kette sind (`value.kind == "name" && value.text.startsWith("$")`).

<a id="pb-016"></a>
#### PB-016 Gewöhnliches Lambda in einem Tupel oder Vektor wird angenommen, sobald der Typ abgeleitet ist: es überlebt seine erfassten Variablen, sein Wert hat keinen Typ

- **Stand 24.12.2026: behoben, eingecheckt als 0769920.** Mit [PB-013](#pb-013) behoben: Ein gewöhnliches Lambda in einem Tupel oder Vektor ist auch bei abgeleitetem Typ ein Fehler (R-10.4, R-10.7). Tests: ch10 `n46` bis `n49`; mit `own` erlaubt: `l11`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfer gleich); dieselbe Ursache wie PB-014 (stille Probe, danach Fehlertyp im Inneren), andere Regel
- Regel/Stelle: R-10.7 („darf nur Argument sein oder direkt aufgerufen werden“), R-10.4; Satz 5.1.
- Programm:
```
class B { public: string s; constructor(string a) { s = a; } }
i32 main(string[] args) {
    var x = [1, 2].seq().map((i32 a) => new B($"o{a}")).map((B o) => [(i32 b) => o.s + b.toString()]).toVector();
    string r = x[0][0](1);
    print(r);
    return 0;
}
```
  Programm 2 (still falscher Wert), Programm 3 (`? :` aus zwei Lambdas), Programm 4 (ohne Kette), Programm 5 (gewählte Zahl als Objekt; ebenso `T::id(((i32 b) => b + k, 1))`):
```
i32 main(string[] args) {
    var fs = [1, 2].seq().map((i32 a) => [(i32 b) => b + a]).toVector();
    i32 r = fs[0][0](1); i32 s = fs[1][0](1);
    print($"{r} {s}");
    return 0;
}
```
```
i32 main(string[] args) {
    bool c = args.length == 0;
    var fs = [1, 2].seq().map((i32 a) => c ? (i32 b) => b + a : (i32 b) => b - a).toVector();
    i32 r = fs[0](1); i32 s = fs[1](1);
    print($"{r} {s}");
    return 0;
}
```
```
class T { public: static own R ap<R>(Func<i32, R> f) { return f(1); } }
i32 main(string[] args) {
    var x = T::ap((i32 a) => [(i32 b) => b + a]);
    i32 r = x[0](1);
    print(r.toString());
    return 0;
}
```
```
class T { public: static own R id<R>(own R a) { return a; } }
class B { public: string s; constructor(string a) { s = a; } }
i32 main(string[] args) {
    i32 k = 5;
    var q = T::id([(i32 b) => b + k]);
    q[0] = 12345678;
    B b = q[0];
    print(b.s);
    return 0;
}
```
- Erwartet: R-10.7/R-10.4 wie bei `var q = [(i32 b) => b + k];` und `var q = ((i32 b) => b + k, 1);` (beide werden abgelehnt).
- Beobachtet: beide Prüfer nehmen an. Programm oben: nativ 0xC0000005, ASan `heap-use-after-free` (das erfasste Objekt ist mit dem Ende der Runde frei), `cresi --check-invariants` „read of a field of a freed object“, `cresi` gibt still `o11` aus, cresc `InternalError: o ist nicht verfügbar`. Programm 2 liefert nativ `3 3` statt `2 3` (Verweis auf die Variable der Schleife), `cresi`/`cresc` `InternalError: Variable ist nicht verfügbar`; Programm 3 nativ `3 3` statt `2 3`, ASan `heap-use-after-free`; Programm 4 im nativen Debug-Bau `OverflowError: 140695734825611 …` (gelesener Stapelrest), im Release-Bau `2`; Programm 5 greift auf 0xbc617e zu (nativ 0xC0000005).
  Umfang wie PB-014. Dazu ohne Tupel und Vektor: Liefert das Lambda von `map` ein `? :` aus zwei gewöhnlichen Lambdas (Programm 3), wird das angenommen; `map((i32 a) => (i32 b) => b + k)` meldet richtig R-10.7.
- Vorschlag: mit PB-014 gemeinsam beheben.

<a id="pb-017"></a>
#### PB-017 „Unknown type“ verschwindet, wenn irgendeine andere Meldung dieselbe Zeile und Spalte hat

- **Stand 24.12.2026: behoben, eingecheckt als 0769920.** „Unknown type“ entfällt nur noch, wenn der Name mehrdeutig und das schon gemeldet ist (`lookup_simple` in `defs.rs`, `lookupSimple` in `Program.cres`), nicht mehr nach Zeile und Spalte. Damit hängt nichts mehr von `CRES_JOBS` ab. Test: ch11 `n35_unknown_type_beside_warning`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-1.5, R-11.8. Ursache: `Program.cres:1085` (`resolveNamed`) und `defs.rs:868` unterdrücken die Meldung, wenn es schon eine Diagnose „an derselben Stelle“ gibt; verglichen werden nur Zeile und Spalte, nicht die Datei und nicht, ob es ein Fehler oder nur eine Warnung ist.
- Programm: Projekt mit zwei Dateien; `Foo` gibt es nicht.
```
//-- cres.yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
//-- src/app/Second.cres
package app;
export class Second {
public:
  static i32 mk() {
    return 1;
    i32 y = 5;
  }
}
//-- src/main.cres
using app.Second;
i32 main(string[] args) {
    print("a");
    i32 k = Second::mk();

    Foo x = null;
    print("b");
    return 0;
}
```
- Erwartet: `Unknown type Foo` in `main.cres` 6:4.
- Beobachtet: Die Warnung über unerreichbaren Code in `Second.cres` 6:4 schluckt den Fehler. `cresc check` und `crescc diagnose` melden nur die Warnung, `cresc run` läuft durch und gibt `a`, `b` aus. `crescc build` und `cresi run` nehmen es mit `CRES_JOBS=1` ebenso an, mit mehreren Aufträgen melden sie den Fehler: Das Ergebnis hängt von der Zahl der Aufträge ab.
- Vorschlag: Beim Unterdrücken Datei und Schwere mitvergleichen; besser den Typ einmal auflösen und das Ergebnis merken.

<a id="pb-018"></a>
#### PB-018 Aufruf eines nullbaren Funktionswerts über Feld, Element oder Ergebnis ohne Nullprüfung

- **Stand 24.12.2026: behoben, eingecheckt als 0769920.** Der Aufruf verlangt überall einen nicht nullbaren Funktionswert: Feld, Element, Ergebnis, `?.`, Auswahl und Teil eines Tupels. R-6.2 und R-10.17 nennen den Aufruf jetzt. Tests: ch06 `n34` bis `n39`, `l05`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-6.2. Ursache: `Checker.cres` `methodCall` (≈6758) und `callInner` rufen `callValue(f.ty)` ohne `nonNullOperand`.
- Programm:
```
class Foo { public: Func<i32, i32>? h = null; }
i32 main(string[] args) { Foo f = new Foo(); print(f.h(5).toString()); return 0; }
```
- Erwartet: R-6.2 wie bei einer lokalen Variable oder bei `h(5)` in der eigenen Klasse.
- Beobachtet: angenommen; `InternalError: Aufruf eines Werts, der keine Funktion ist` in allen Umsetzungen. Ebenso `v[0](5)` und `n()(5)`.

<a id="pb-019"></a>
#### PB-019 `void` als Elementtyp: Array-, Tupel- und Kettenelemente dürfen `void` sein

- **Stand 24.12.2026: behoben, eingecheckt als 0769920.** Mit [PB-013](#pb-013) behoben: `void` als Element, als Ergebnis von `map` und als Wert von `groupBy` ist ein Fehler (R-4.45). Tests: ch04 `n102` bis `n105`, `n108`, `n109`; ch13 `n124`, `n125`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfungen gleich)
- Regel/Stelle: R-4.45 (`Cres Types.de.md`:239: „Es gibt keine Werte und keine Variablen vom Typ `void`“), V-4.11 (kein `void?`), R-13.104/R-13.110 für `map`
- Programm:
```
i32 main(string[] args) {
    var q = [print("a"), print("b")];            // void[] – angenommen
    var t = (print("a"), 1);                     // (void, i32) – angenommen
    for (var x : [print("c")]) { print("d"); }   // Variable vom Typ void – angenommen
    i64[] v = [1, 2];
    print(v.seq().map((i64 x) => print("e")).count().toString());   // 2, angenommen
    return 0;
}
```
- Erwartet: Fehler [R-4.45] an jedem Element ohne Wert (wie bei `var w = print("a");`, das beide mit „A variable cannot have type void“ ablehnen).
- Beobachtet: cresc und crescc nehmen an und führen aus (alle Läufe gleich, nativ kein Absturz): `[print("a")]`, `[c ? print("a") : print("b")]`, `[z?.clear()]`, `(print("a"), 1)`, `for (var x : [print("a")])`, `map` mit `void`-Lambda oder Blocklambda ohne `return` in Verbindung mit `count`, `toVector`, `reversed`, `enumerate`, `zip`, `concat`, `flatMap`, `groupBy(k, void)`. Ein vergessenes `return` in `map((i64 x) => { S::f(x); })` fällt so nicht auf. Abgelehnt werden nur `first`/`last` (R-4.40), `toMap`, `distinctBy`, `Sets::from` und `Iter::map` (R-4.44) – mit Meldungen, die `void` nicht nennen.
- Vorschlag/Frage: `void` als Elementtyp von Array-/Tupel-Literalen und als Ergebnis von `map`/`groupBy(…, wert)` mit R-4.45 ablehnen.

### A3 Konstruktoren und Initialisierung

<a id="pb-020"></a>
#### PB-020 Der Basiskonstruktor kann Methoden der Unterklasse rufen, bevor deren Felder gesetzt sind

- **Stand 24.12.2026: behoben, eingecheckt als 5b0e2871.** Eine Klasse setzt zuerst ihre eigenen Felder, dann läuft der Basiskonstruktor (R-7.6, R-7.8 neu gefasst): nach der Anweisung auf der obersten Ebene des Rumpfs, die das letzte eigene Feld setzt. Beide Prüfer bestimmen diese Stelle, alle drei Laufzeiten rufen dort. Ein `return` davor ist ein Fehler, und eigene Felder dürfen dabei nicht geliehen sein. Bricht ein Konstruktor ab, werden alle schon gesetzten Felder frei, die der Unterklassen zuerst (R-9.13). Für `copy` gilt dasselbe (R-7.10). Tests: Kapitel 7, `a08`, `n77`, `n78`, `n82`, `n84`, `n90`, `n91`, Laufzeit `l27` bis `l29`; Kapitel 9, Laufzeit `l17`.
- Schwere: **schwer** · Betrifft: Regel, Prüfer
- Art: Lücke in der Spezifikation und in beiden Prüfern
- Regel/Stelle: R-7.7, R-7.8, V-10, R-12.6. R-7.8 sagt, Aufrufe auf `this` seien im Basiskonstruktor „nach R-7.7 ohnehin nicht möglich, solange der Basiskonstruktor läuft“. Das stimmt nicht: R-7.7 verlangt nur, dass die Felder der *eigenen* Klasse gesetzt sind. Sind sie es, darf der Basiskonstruktor `this` benutzen und weitergeben, und jeder dynamische Aufruf landet in der Unterklasse, deren Felder noch fehlen.
- Programm:
```
class Base {
public:
    constructor() { hook(); }
    virtual void hook() { }
}
class Derived : Base {
public:
    string s;
    constructor() : base() { s = "abc" + "def"; }
    override void hook() { print("[" + s + "]"); }
}
i32 main(string[] args) { Derived d = new Derived(); print(d.s); return 0; }
```
- Erwartet: ein Fehler beim Übersetzen, oder ein festgelegtes Verhalten.
- Beobachtet: beide Prüfer nehmen an. cresc und cresi enden mit `InternalError`, nativ liest den noch nicht belegten Platz (`[]`, mit `i64[]` statt `string` ein `InternalError`). Dasselbe, wenn der Basiskonstruktor `this` an eine andere Methode gibt. (Nachgeprüft am 23.12.2026: In ein `weak`-Feld lässt sich `this` im Konstruktor nicht legen, das lehnen beide Prüfer ab, R-4.41.)
- Vorschlag/Frage: Wie wird das geregelt? (a) Wie in C++: Während der Basiskonstruktor läuft, gilt für dynamische Aufrufe die Klasse dieses Konstruktors. (b) In einer Klasse, von der geerbt werden kann, bleibt `this` im Konstruktor bis zum Ende gesperrt, erlaubt sind nur Felder und nicht virtuelle Methoden, die selbst nichts Virtuelles rufen. (c) Umgekehrte Reihenfolge wie in Swift: erst die eigenen Felder, dann `base(…)`. (a) braucht eine Klassenangabe je Konstruktorstufe, (b) ist reine Prüfung, trifft aber gängige Muster.
- Liest die überschriebene Methode ein `string`-Feld in einer Verkettung wie hier, lautet der interne Fehler in cresc und cresi `Arithmetik auf diesen Werten`.

<a id="pb-021"></a>
#### PB-021 Feldinitialisierer dürfen `this` benutzen, bevor irgendein Feld gesetzt ist

- **Stand 24.12.2026: behoben, eingecheckt als 5b0e2871.** Ein Feldinitialisierer liest nur Felder der eigenen Klasse, die weiter oben stehen und selbst einen Initialisierer haben; `this`, eigene Methoden, spätere und geerbte Felder sind dort ein Fehler (R-7.3). Tests: Kapitel 7, `n74` bis `n76`.
- Schwere: **schwer** · Betrifft: Regel, Prüfer
- Art: Lücke in der Spezifikation und in beiden Prüfern
- Regel/Stelle: R-7.3, R-7.6, R-7.7, V-10. R-7.7 spricht nur vom Rumpf des Konstruktors. Ursache: `Checker.cres:1577` (`fieldInit`) prüft den Ausdruck wie in einer gewöhnlichen Methode; dasselbe in `body.rs`.
- Programm:
```
class A { public: i64 a = b + 1; i64 b = 7; }
class B { public: i32 a = g(); i32 b = 7; i32 g() { return b; } }
i32 main(string[] args) { print(new A().a.toString()); print(new B().a.toString()); return 0; }
```
- Erwartet: Fehler wie im Rumpf des Konstruktors (R-7.7): `b` ist noch nicht gesetzt, `g()` ist ein Aufruf auf `this`.
- Beobachtet: beide Prüfer nehmen an. cresc `InternalError` bzw. leere Ausgabe, cresi `InternalError`, nativ still `1` und `0`. Ebenso `f = U::m(this)` und das Lesen eines Feldes, das erst der Konstruktor setzt.
- Vorschlag: Im Initialisierer nur die Felder zulassen, die nach R-7.6 schon gesetzt sind (geerbte und weiter oben stehende mit Initialisierer), und `this` sonst sperren. R-7.7 um einen Satz ergänzen.

<a id="pb-022"></a>
#### PB-022 Argumente von `: base(…)` lesen eigene und geerbte Felder, bevor sie gesetzt sind

- **Stand 24.12.2026: behoben, eingecheckt als 5b0e2871.** Die Argumente von `: base(…)` werden erst ausgewertet, wenn die eigenen Felder gesetzt sind (PB-020), und sehen Parameter und eigene Felder. Geerbte Felder, `this`, eigene Methoden und Variablen des Rumpfs sind dort ein Fehler (R-7.6, R-7.7). Tests: Kapitel 7, `n79` bis `n81`, `n83`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-7.6 (Ablauf der Erzeugung), R-7.7, V-10. Ursache: `Checker.cres` (`ctorLike`, `ctorNames`) kennt als „noch nicht gesetzt“ nur die Felder *ohne* Initialisierer der eigenen Klasse; Felder mit Initialisierer, geerbte Felder, `this` und eigene Methoden gelten in den Argumenten als benutzbar, obwohl nach R-7.6 die Basis zuerst fertig wird.
- Programm:
```
class A { public: i32 n; constructor(i32 n) { this.n = n; } }
class B : A { public: i32 k = 5; constructor() : base(k) { } }
class C : A { public: constructor() : base(n) { } }
i32 main(string[] args) { print(new C().n.toString()); print(new B().n.toString()); return 0; }
```
- Erwartet: R-7.7 an `k` und an `n`.
- Beobachtet: angenommen. cresc gibt Leerzeilen aus, cresi bricht mit `InternalError` ab, nativ liest `0`. Mit `string` statt `i32` Leertext oder `InternalError`. Auch `base(this)` und `base(eigeneMethode())` gehen durch.
- Vorschlag: In den Argumenten von `base(…)` und in Lambdas darin alle Felder und `this` sperren.

<a id="pb-023"></a>
#### PB-023 `base.m()` auf eine abstrakte Methode und `M::m()` auf eine Anforderung ohne Rumpf werden angenommen

- **Stand 24.12.2026: behoben, eingecheckt als 5b0e2871.** `base.m()` und `M::m()` auf eine Methode ohne Rumpf sind ein Fehler beim Übersetzen (R-7.15). Tests: Kapitel 7, `n85`, `n86`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-7.15. Weder Regel noch Prüfer sagen, dass es einen Rumpf geben muss. Ursache: `Checker.cres:2551–2600` (`readBase`).
- Programm:
```
abstract class B { public: abstract string m(); }
class C : B { public: override string m() { return "C" + base.m(); } }
i32 main(string[] args) { print(new C().m()); return 0; }
```
- Erwartet: Fehler beim Übersetzen (die Methode hat keinen Rumpf).
- Beobachtet: cresc und cresi `InternalError` zur Laufzeit, der native Bau scheitert im Linker (`LNK2019`).
- Vorschlag: Regel R-7.15 ergänzen und melden.

<a id="pb-024"></a>
#### PB-024 `new` der eigenen abstrakten Klasse ist in deren Methoden erlaubt

- **Stand 24.12.2026: behoben, eingecheckt als 5b0e2871.** `new` der eigenen abstrakten Klasse ist auch in ihren Methoden ein Fehler; der Aufruf des Basiskonstruktors geht nicht mehr über `new` mit einer Ausnahme (R-7.14). Test: Kapitel 7, `n87`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-7.14. Ursache: `Checker.cres:8124` (`newObject`, `inOwnCtor`) und `body.rs:5214`: Die Ausnahme für `: base(…)` erkennt „im Konstruktor“ daran, dass die umgebende Methode `void` liefert und die Klasse dieselbe ist. Das trifft auch jede `void`-Methode.
- Programm:
```
abstract class Shape {
public:
    abstract i32 area();
    static void make() { Shape s = new Shape(); print(s.area().toString()); }
}
i32 main(string[] args) { Shape::make(); return 0; }
```
- Erwartet: R-7.14.
- Beobachtet: angenommen; alle Umsetzungen enden mit `InternalError` beim Aufruf von `area`.

<a id="pb-025"></a>
#### PB-025 Eine abstrakte Basisklasse mit eigenem Konstruktor lässt sich nicht beerben

- **Stand 24.12.2026: behoben, eingecheckt als 5b0e2871.** Mit PB-024 lässt sich eine abstrakte Basisklasse mit eigenem Konstruktor beerben. Test: Kapitel 7, `a08`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Prüferfehler (beide), falsche Ablehnung
- Regel/Stelle: R-7.14 erlaubt abstrakten Klassen ausdrücklich Konstruktoren, R-7.6 verlangt dann `: base(…)`. Gleiche Stelle wie PB-024.
- Programm:
```
abstract class S { public: i32 n; constructor(i32 n) { this.n = n; } abstract i32 area(); }
class C : S { public: constructor() : base(3) { } override i32 area() { return n; } }
i32 main(string[] args) { print(new C().area().toString()); return 0; }
```
- Erwartet: `3`.
- Beobachtet: beide Prüfer `[R-7.14] S is abstract` an `base(3)`. Damit ist ein sehr übliches Muster (abstrakte Klasse mit gemeinsamen Feldern) nur über nachträgliches Setzen möglich.
- Vorschlag: Aufruf des Basiskonstruktors als eigenen Fall behandeln statt über `newObject` mit Ausnahme; das behebt auch PB-024.

<a id="pb-026"></a>
#### PB-026 Ein privater parameterloser Basiskonstruktor wird implizit gerufen

- **Stand 24.12.2026: behoben, eingecheckt als 5b0e2871.** Ein privater parameterloser Basiskonstruktor ist auch ohne `: base()` ein Fehler, gemeldet am Konstruktor der Unterklasse, ohne einen am Namen der Klasse (R-7.2, R-7.6). Tests: Kapitel 7, `n88`, `n89`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-7.2, R-7.5, R-7.6. Ursache: `Program.cres:2468` (`hasDefaultCtor`) prüft die Sichtbarkeit nicht.
- Programm:
```
class A { public: i32 n = 1; private: constructor() { n = 2; } }
class B : A { }
i32 main(string[] args) { print(new B().n.toString()); return 0; }
```
- Erwartet: derselbe Fehler wie bei ausgeschriebenem `constructor() : base() { }` („constructor of A is private“).
- Beobachtet: angenommen, `2`.

### A4 Flussanalyse: Zuweisung, Verschieben, Verengung

Angenommen werden hier Programme, die verschobene, leere oder nicht zugewiesene Variablen lesen. Drei Befunde am Ende sind falsche Ablehnungen.

<a id="pb-027"></a>
#### PB-027 `break`, `continue` und `return` aus einem `try` übergehen die Wirkung des `finally`-Blocks

- **Stand 24.12.2026: behoben, eingecheckt als 0dec68e9.** Ein `break` oder `continue`, das ein `try` mit `finally` verlässt, läuft in beiden Prüfern jetzt durch jeden dieser `finally`-Blöcke; an seinem Ziel gilt der Stand danach (R-9.17 neu gefasst, V-12). Geprüft wird ein `finally`-Block einmal unter allem, womit er beginnen kann, einschließlich dessen, was `return f;` schon verschoben hat, und danach ohne Meldungen je Weg. Das gilt auch für verschachtelte `finally`-Blöcke, `switch` in Schleifen und Verengungen. Beginnt ein Weg mit demselben Stand wie die erste Prüfung, entfällt die zweite; sonst verdoppelte sich die Arbeit mit jedem `finally` in einem `finally`. Was ein `return` im `try` als Borrow zurückgibt, ist im `finally`-Block wie bisher nur lesend geliehen. Tests: Kapitel 9, `n17` bis `n22` und `n30`, Laufzeit `l19`, `l20`, `l23`, `l24`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-6.9, R-6.12, R-9.9, R-9.17. Ursache: `Checker.cres:3560–3580` (`jumpStmt`) legt den Stand der Flussanalyse an der Sprungstelle ab, ohne die umgebenden `finally`-Blöcke anzuwenden; bei `return` (3482–3536) sieht umgekehrt der `finally`-Block den Move des Rückgabewerts nicht. Dasselbe in `flow.rs`/`body.rs`.
- Programm:
```
class Foo { public: i32 v = 3; }
class U { public:
    static void eat(own Foo f) { }
    static Foo go() { Foo f = new Foo(); try { return f; } finally { print(f.v.toString()); } }
}
i32 main(string[] args) {
    Foo f = new Foo();
    while (true) { try { break; } finally { U::eat(f); } }
    print(f.v.toString());
    return 0;
}
```
- Erwartet: `f` ist nach der Schleife verschoben (R-5.4), und im `finally` von `go` ist `f` schon übergeben.
- Beobachtet: angenommen; cresc und cresi `InternalError`, nativ Zugriffsverletzung. Gleiches bei `continue` (zweiter Durchlauf), bei `s = null` im `finally` (Verengung bleibt bestehen) und bei verschachtelten `finally`. `return f` mit `finally { U::eat(f); }` gibt ein leeres Objekt weiter. Nur ein `break` im `catch` wird richtig behandelt.
- Vorschlag: Beim Sprung den Stand durch jeden verlassenen `finally`-Block führen (wie R-9.9 ihn ausführt) und den `finally`-Block auch unter dem Stand nach dem Sprung prüfen.

<a id="pb-028"></a>
#### PB-028 `throw e;` im `try`: der `finally`-Block darf `e` noch lesen

- **Stand 24.12.2026: behoben, eingecheckt als 0dec68e9.** Jeder Move und jede aufgehobene Verengung geht sofort in den Stand aller umgebenden `try`-Blöcke ein, nicht erst am Ende der Anweisung; `throw e;` ist damit im `finally`-Block und in einem äußeren `catch` ein Move von `e` (R-9.17). Test: Kapitel 9, `n23`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-9.17. Ursache: `Checker.cres:3211` (`stmt`) markiert den Weg nach `throw` als tot, bevor `noteTryState` den Stand festhält; der Move in die Exception fehlt.
- Programm:
```
class E : Exception { public: string s = "a" + "b"; constructor() : base("m") { } }
i32 main(string[] args) {
    E e = new E();
    try { try { throw e; } finally { print(e.s); } } catch (Exception x) { print("c"); }
    return 0;
}
```
- Erwartet: R-5.4/R-9.17 an `e.s`.
- Beobachtet: angenommen; cresc und cresi `InternalError`, nativ Zugriffsverletzung.

<a id="pb-029"></a>
#### PB-029 Exception mitten in einer Anweisung, die verschiebt und neu belegt

- **Stand 24.12.2026: behoben, eingecheckt als 0dec68e9.** Dieselbe Änderung wie bei PB-028: In `f = make(f);`, `x = make(take(mut x));`, `(a, b) = g(a, b);` und `if (eat(f)) { f = mk(); } else { f = mk(); }` ist die Variable im `catch`- und im `finally`-Block verloren, auch bei einem Programmfehler mitten in der Anweisung (R-9.17, R-6.12). Tests: Kapitel 9, `n24` bis `n29` und `n31`; gültige Nachbarformen in `l21`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-9.17 („an irgendeiner Stelle des `try`-Blocks verschoben werden kann“), R-6.12. Ursache: `Checker.cres:3226` (`noteTryState`) hält den Stand nur am Ende jeder Anweisung fest. In `f = make(f)` ist `f` am Ende wieder belegt, wirft aber `make`, ist es verschoben.
- Programm:
```
class Foo { public: i32 v = 3; }
class U { public: static Foo make(own Foo f) { throw new Exception("x"); } }
i32 main(string[] args) {
    Foo f = new Foo();
    try { f = U::make(f); } catch (Exception e) { print("c"); }
    print(f.v.toString());
    return 0;
}
```
- Erwartet: R-5.4 an `f.v`.
- Beobachtet: angenommen; `c`, danach cresc und cresi `InternalError`, nativ Zugriffsverletzung. Dieselbe Lücke bei `x = make(take(mut x))` (Verengung), `(a, b) = g(a, b)`, `if (eat(f)) { f = mk(); } else { f = mk(); }` und bei einem Programmfehler mitten in der Anweisung, wenn ein `finally` die Variable liest.
- Vorschlag: Den Stand nach jedem Move und nach jeder aufgehobenen Verengung innerhalb der Anweisung in den `try`-Stand mischen, nicht erst am Anweisungsende.

<a id="pb-030"></a>
#### PB-030 Die Flussanalyse von Schleifen hört nach sechs Durchläufen auf

- **Stand 23.12.2026: behoben, eingecheckt als d615ec2.** Der Stand am Schleifenkopf wird mit jedem Rücksprung vereinigt, bis sich nichts mehr ändert, ohne feste Grenze (`looped` in `Checker.cres` und `body.rs`). Die Meldungen aller vorhandenen Tests sind gleich geblieben. Tests: ch06 `n33_loop_fact_lost_after_many_passes`, `a08_loop_chain_keeps_facts`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-6.9 („größte Menge von Fakten, die … wieder gilt“). Ursache: `Checker.cres:2912` (`looped`, `i < 6`), ebenso in `body.rs`: Wird bis dahin kein stabiler Stand erreicht, gilt der letzte, obwohl er noch zu viele Fakten enthält.
- Programm:
```
i32 main(string[] args) {
    string? a = "1" + ""; string? b = "2" + ""; string? c = "3" + ""; string? d = "4" + "";
    string? e = "5" + ""; string? f = "6" + ""; string? g = "7" + ""; string? h = "8" + "";
    for (i32 n = 0; n < 12; n++) {
        print(a.length.toString());
        a = b; b = c; c = d; d = e; e = f; f = g; g = h; h = null;
    }
    return 0;
}
```
- Erwartet: R-6.2 an `a.length`.
- Beobachtet: angenommen; nach acht Durchläufen `InternalError` (mit Objekten nativ Zugriffsverletzung).
- Vorschlag: Bis zum Fixpunkt rechnen. Er existiert, weil Fakten nur wegfallen; als Obergrenze genügt die Zahl der Fakten am Schleifenkopf. Wird eine feste Grenze behalten, müssen danach alle in der Schleife geänderten Fakten verworfen werden.

<a id="pb-031"></a>
#### PB-031 `take(mut x)` in einem gewöhnlichen Lambda hebt die Verengung außen nicht auf

- **Stand 24.12.2026: behoben, eingecheckt als 0dec68e9.** `take(mut x)` und `replace(mut x, e)` laufen in beiden Prüfern über dieselbe Stelle wie eine Zuweisung und beenden die Verengung deshalb auch aus einem Lambda heraus (R-6.11, R-6.13). V-6.2 ist berichtigt. Bei einer Variable ohne `?` melden beide Prüfer nur noch die Zuweisung selbst (R-6.1), nicht zusätzlich, dass die Variable danach `null` sein könnte. Tests: Kapitel 6, `n40`, `n41`, `n54`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide); die Begründung in V-6.2 trifft nicht zu
- Regel/Stelle: R-6.13, V-6.2 („Ein `mut`-Argument war nicht betroffen: Über einen Borrow lässt sich eine nullbare Variable nicht auf `null` setzen“). `take(mut x)` tut genau das. Ursache: `Checker.cres:8893` (`take`) meldet dem umgebenden Lambda keine aufgehobene Verengung (`lambdaCleared`).
- Programm:
```
class Foo { public: i32 v = 3; }
class U { public: static void call(Func<void> f) { f(); } }
i32 main(string[] args) {
    Foo? x = new Foo();
    if (x != null) { U::call(() => { Foo? y = take(mut x); }); print(x.v.toString()); }
    return 0;
}
```
- Erwartet: R-6.2 an `x.v`.
- Beobachtet: angenommen; cresc und cresi `InternalError`, nativ Zugriffsverletzung.
- Vorschlag: `take` wie eine Zuweisung von `null` behandeln und V-6.2 berichtigen.

<a id="pb-032"></a>
#### PB-032 `take(mut x)` in derselben Bedingung: der Fakt `x != null` gilt danach wieder

- **Stand 24.12.2026: behoben, eingecheckt als 0dec68e9.** Die Fakten von `&&` und `||` entstehen jetzt am Ende der Auswertung aus dem, was auf jedem Weg zu diesem Ergebnis gilt (R-6.6, R-6.7). Hebt ein Operand die Verengung auf, mit `take`, `replace` oder in einem Lambda, bleibt kein Fakt aus den Operanden davor; das gilt ebenso in `while` und `?:`. Umgekehrt gelten Fakten von vor der Bedingung weiter, auch wenn sie dieselbe Variable noch einmal prüft (R-6.14); das lehnten beide Prüfer vorher ab. Tests: Kapitel 6, `n42` bis `n45`, Laufzeit `l07`.
  - Dieselbe Ursache hatten vier Formen, in denen ein `replace` mit einem Wert ohne `?` nur manchmal läuft und `x` danach trotzdem als verengt galt: im rechten Operand, in den Argumenten hinter `?.` (auch weiter hinten in der Kette), im Ersatzwert von `??` und im Text von `assert` (R-6.7, R-6.10, R-6.16). Ebenfalls behoben; Tests `n47` bis `n51`. Setzt der Wert oder der Index einer Zuweisung mit `take` die Variable auf `null`, unter der das Ziel liegt, melden das jetzt beide Prüfer (R-8.4/p, /r; `n52`, `n53`).
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-6.6, R-6.7, R-6.11. Ursache: Die Fakten `W(c)`/`F(c)` werden nach dem Prüfen der ganzen Bedingung eingetragen; herausgenommen werden nur Variablen, die ein *Lambda* in der Bedingung geändert hat (`lambdaCleared`), nicht die, die `take` oder ein Move geleert hat.
- Programm:
```
class Foo { public: i32 v = 3; }
class U { public: static bool eat(own Foo? f) { return true; } }
i32 main(string[] args) {
    Foo? x = new Foo();
    if (x != null && U::eat(take(mut x))) { print(x.v.toString()); }
    return 0;
}
```
- Erwartet: R-6.2 an `x.v`.
- Beobachtet: angenommen; cresc und cresi `InternalError`, nativ Zugriffsverletzung. Ebenso mit `||`, in `while` und in `?:`.

<a id="pb-033"></a>
#### PB-033 `try { y = 1; } finally { }`: `y` gilt danach als nicht zugewiesen

- **Stand 24.12.2026: behoben, eingecheckt als 0dec68e9.** Nach dem `try` gilt, was auf jedem Weg gilt, der dort normal ankommt, mit dem, was der `finally`-Block daran ändert; nach `try { y = 1; } finally { … }` ist `y` zugewiesen (R-9.17). Das gilt auch für Verengungen, für neu belegte Variablen und für Felder im Konstruktor (R-7.7). Tests: Kapitel 9, Laufzeit `l19`, `l22`, abgelehnt `n32`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüfer zu streng; Wortlaut der Regel unklar
- Regel/Stelle: R-9.17 („als zugewiesen nur, wenn sie es schon vor dem `try` war“) gilt „für die Prüfung von `catch`- und `finally`-Blöcken und der Anweisungen danach“. Für die Anweisungen danach machen beide Prüfer eine Ausnahme, wenn es ein `catch` gibt (`try { x = 1; } catch (Exception e) { x = 2; }` ist erlaubt), aber nicht, wenn es nur ein `finally` gibt.
- Programm:
```
i32 main(string[] args) { i32 y; try { y = 1; } finally { print("f"); } print(y.toString()); return 0; }
```
- Erwartet: angenommen; jeder normale Weg hinter das `try` hat `y` gesetzt.
- Beobachtet: `[R-4.46] y is not assigned on every path`.
- Vorschlag: Für die Anweisungen danach gilt, was auf jedem normalen Weg gilt; die Regel so formulieren.

<a id="pb-034"></a>
#### PB-034 `replace(mut x, null)` bei verengtem `x` wird abgelehnt

- **Stand 24.12.2026: behoben, eingecheckt als 0dec68e9.** `replace(mut x, e)` prüft `e` bei einer Variable gegen ihren deklarierten Typ und liefert den alten Wert mit dem verengten; danach ist `x` nach dem Typ von `e` verengt oder nicht (R-6.11, V-3). Tests: Kapitel 6, Laufzeit `l06` (Objekte, Zahlen, `string`, `shared`, Tupel, Vektoren), `n46`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüfer zu streng
- Regel/Stelle: V-3 nennt `take(mut x)` gleichwertig zu `replace(mut x, null)`; R-6.11.
- Programm:
```
class Foo { public: i32 v = 3; }
i32 main(string[] args) {
    Foo? x = new Foo();
    if (x != null) { Foo? y = replace(mut x, null); print(y == null ? "n" : "da"); }
    return 0;
}
```
- Erwartet: `da`.
- Beobachtet: `[R-6.1] null is incompatible with Foo`. `x = null;` und `take(mut x)` gehen an derselben Stelle. Ursache: `Checker.cres:8917` (`replace`) prüft gegen den verengten statt gegen den deklarierten Typ.

<a id="pb-035"></a>
#### PB-035 `x += 1` und `x++` auf einer verengten Variable werden mit falscher Begründung abgelehnt

- **Stand 24.12.2026: behoben, eingecheckt als 0dec68e9.** `x op= e;`, `x++` und `x--` rechnen bei einer verengten Variable mit dem Typ ohne `?`, und sie bleibt verengt; auch in einem Lambda und bei `f64?` und `string?` (R-8.8, R-8.20). Ohne Verengung melden beide Prüfer R-6.23 statt einer falschen Begründung. Die Laufzeiten brauchten keine Änderung. Tests: Kapitel 8, Laufzeit `l140`, `n381`, `n382`; neue Aussagen R-8.8/f und R-8.20/c im Aussagenkatalog.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüfer zu streng, falsche Meldung
- Regel/Stelle: R-6.2, R-8.6, R-8.8
- Programm:
```
i32 main(string[] args) { i32? x = 1; if (x != null) { x += 1; } print((x ?? 0).toString()); return 0; }
```
- Erwartet: `2`, oder eine zutreffende Meldung.
- Beobachtet: „x has nullable type i32? and has not been checked here“, obwohl `x` geprüft ist und `x = x + 1` geht. Bei `string?` ebenso; `x++` meldet „require integers, got i32?“.
- Ebenso `f64?` und innerhalb eines Lambdas.

### A5 `mut`, Weitung und Konstanten

<a id="pb-036"></a>
#### PB-036 `mut` und `ref mut` binden an einen Ort mit engerem Typ

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Wo ein `mut`-Borrow einen kopierbaren Wert ersetzen kann, muss der Ort genau den verlangten Typ haben, auch in `?` und in der Besitzform; sonst R-8.19 mit der Regel der Stelle: R-5.9 (Argument), R-5.17 (`ref mut`), R-8.23 (Schleife), R-5.23 (`return mut`). Erlaubt bleiben `mut Base` für `Sub`, `mut P?` für `P` und `mut P` für `shared P`, denn ein Objekt lässt sich nicht ersetzen. Eine verengte Variable passt mit engem und mit vereinbartem Typ; mit dem vereinbarten endet die Verengung (R-6.11). Neue Stelle „Der Typ am Ort“ in Kapitel 5, Aussagen R-5.9/i und /k, R-5.17/o, R-8.23/k. Tests: Kapitel 5, `n381` bis `n388`, angenommen `a17`; Kapitel 6, `n55`, `n56`, Laufzeit `l08`; Kapitel 8, `n384`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-5.9, R-5.17, R-8.19, R-8.23. Ein veränderbarer Borrow muss genau den Typ des Ortes haben, sonst wird ein zu großer Wert hineingeschrieben. Ursache: `Checker.cres` prüft in `checkArgs` (7648), `refDecl`, `foreachStmt` (3409) und `returnStmt` (3482) nur „zuweisbar“, nicht „gleicher Typ“; dasselbe in `body.rs`.
- Programm:
```
class U { public: static void set(mut i64 x) { x = 5000000000; } }
i32 main(string[] args) {
    i32 a = 1; U::set(mut a); print(a.toString());
    i32[] v = [1]; for (mut i64 x : mut v) { x = 5000000000; } print(v[0].toString());
    i32 b = 1; { ref mut i64 r = mut b; r = 5000000000; } print(b.toString());
    return 0;
}
```
- Erwartet: Typfehler an allen drei Stellen.
- Beobachtet: angenommen. cresc `5000000000` dreimal, cresi `705032704`, `5000000000`, `705032704`, nativ `5000000000`, `705032704`, `5000000000`: Eine `i32`-Variable enthält danach einen Wert, den es in `i32` nicht gibt. `mut f64` an ein `i32`-Element ergibt `2.5`, `2` oder `0`, `ref mut f64` an ein `i8`-Element schreibt 2.5 in das Byte.
- Vorschlag: Bei `mut` und `ref mut` Typgleichheit verlangen (auch bei `T` nach `T?` und Unterklasse nach Basisklasse, soweit der Ort ersetzt werden darf). Zusammen mit PB-037 (`ref f64` lesend an einem `f32`-Ort) entscheiden, ob `ref` überhaupt weiten darf.

<a id="pb-037"></a>
#### PB-037 `ref f64` an einem f32- oder i32-Ort liest nativ falsche Bits

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** `ref T x = ort;` mit einem engeren Typ am Ort hält nativ den umgewandelten Wert (`itemConv`), an Variablen, Feldern, Elementen, Tupelteilen und Orten mit `shared` (R-4.52). Der Nebenbefund ist auch behoben: `r.toString()` und `$"{r}"` richten sich in allen drei Umsetzungen nach dem Typ der Variablen. R-8.16 sagt das jetzt. Test: Kapitel 4, Laufzeit `l56`; Fehlerkatalog `cgen-ref-wider-type`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nativ); Nebenbefund in allen dreien
- Regel/Stelle: R-4.6/R-5.24 (lesendes `ref` mit Weitung wird angenommen). Ursache: src/compiler/gen/CGen.cres:5058–5110 (`refStmt`): Für ein lesendes `ref` auf ein Register, ein Feld oder ein Element fehlt die Umwandlung in den vereinbarten Typ (`convert(v, xt)`); im C-Code steht `V[1] = rv_f32(x0)`, gelesen wird `RNF(V[1])` als `f64`.
- Programm:
```
i32 main(string[] args) { f32 n = 0.5; ref f64 r = n; f64 s = r; print(s.toString()); print((r > 0.25).toString()); return 0; }
```
- Erwartet: `0.5`, `true`. Beobachtet: cresc, cresi richtig; nativ `5.1e-315` u. ä. und `false`; ebenso als Argument `U::dbl(r)`, im Tupel, an Feld und Element.
- Nebenbefund [niedrig, alle drei]: `r.toString()` und `$"{r}"` geben für ein `ref f64` an einem f32-Ort mit 0.1 den Text `0.1` aus, `f64 s = r; s.toString()` dagegen `0.10000000149011612`; der Typ von `r` ist f64. VmLower.cres:1711 (`regLike(d)` übernimmt den Tag des Orts).
- Programm (Feld, ganze Zahl und Element; erwartet `0.5`, `3`, `0.5`, nativ falsche Bits):
```
class A { public: f32 k = 0.5; i32 n = 3; }
i32 main(string[] args) { A a = new A(); ref f64 r = a.k; f64 s = r; print(s.toString()); ref f64 q = a.n; f64 z = q; print(z.toString()); f32[] v = [0.25, 0.5]; ref f64 e = v[1]; f64 w = e; print(w.toString()); return 0; }
```

<a id="pb-038"></a>
#### PB-038 Eine `static const` mit Vektor, Tupel oder Array lässt sich herausbewegen und danach ändern

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Aus einer statischen Konstante und ihren Teilen wird nicht verschoben. Beide Prüfer melden `R-5.3` mit `R-8.18` und nennen `copy(K::A)` als Ausweg: als Wert einer Variable, als `own`-Argument, in ein Feld, mit `append`, beim Zerlegen und für einen Teil (`K::P.0`). Lesen, `ref`, ein Parameter ohne `own` und das Kopieren kopierbarer Elemente bleiben frei. R-5.3/f neu, R-7.3 und R-8.18 ergänzt. Tests: Kapitel 5, `n372` bis `n377`, Laufzeit `l166`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-7.3, R-8.18, R-5.3. Ursache: `Checker.cres:2734` (`consume`) kennt Namen, Felder, Elemente und `this`, aber nicht den Fall „static“. Ein Move aus einem Feld ist verboten, aus einer statischen Konstante geht er durch; zur Laufzeit wird nichts verschoben, beide Seiten zeigen auf denselben Vektor.
- Programm:
```
class K { public: static const string[] A = ["a", "b"]; }
i32 main(string[] args) {
    string[] b = K::A;
    b.push("c"); b[0] = "neu";
    print(K::A.length.toString() + K::A[0]);
    return 0;
}
```
- Erwartet: R-5.3 an `string[] b = K::A;` (`copy(K::A)` nötig).
- Beobachtet: alle Umsetzungen geben `3neu` aus. Ebenso als `own`-Argument (`eat(K::A)` mit `v.clear()` leert die Konstante), beim Ablegen in ein Feld, mit `v.append(K::A)` und beim Zerlegen eines Tupels. In der eigenen Klasse (`string[] b = A;`) wird es richtig abgelehnt. Über Threads ist das ein Datenrennen.

<a id="pb-039"></a>
#### PB-039 `static const` mit einem geteilten Wert (`shared` Tupel, M63) ist veränderbarer globaler Zustand, den alle Threads ohne Erfassen erreichen: Datenrennen, Absturz

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Nach der Entscheidung vom 23.12.2026: Eine `static const` darf kein `shared` und kein `weak` enthalten, auch nicht in einem Teil (R-7.3). Vor einem kopierbaren Typ ändert `shared` nichts (R-4.52), `static const shared i64` bleibt also erlaubt. Kein vorhandenes Programm war betroffen. Tests: Kapitel 7, `n121` bis `n123`, angenommen `a09`.
- Schwere: **schwer** · Betrifft: Regel, Prüfer
- Art: Lücke (seit M63), von allen Prüfern so übernommen; Umsetzungen verschieden
- Regel/Stelle: R-7.3 („veränderbare statische Felder gibt es nicht“), Designentscheidungen Zeile 80 („Veränderbare statische Felder wären globaler Zustand und
  vertragen sich nicht mit Exklusivität und der Thread-Regel“), R-12.12 („Jedes Objekt gehört zu genau einem Thread oder zu einer Sperre“), R-4.53, R-16.9 (prüft nur Erfasstes).
- Programm:
```
using cres.sync.Thread;
class K { public: static const shared (i64[], i64) X = ([1, 2], 2);
    static i64 spin(i64 times) { i64 sum = 0; for (i64 i = 0; i < times; i++) { shared (i64[], i64) c = K::X; sum += c.1; } return sum; } }
i32 main(string[] args) {
    Thread t = Thread::spawn(own () => { print(K::spin(3000000).toString()); });
    i64 r = K::spin(3000000);
    t.join();
    print("main " + r.toString());
    return 0;
}
```
- Erwartet: Ablehnung an der Konstanten (kein `shared` an einer `static const`, auch nicht in ihren Teilen, wenn das Typargument nicht kopierbar ist).
- Beobachtet: angenommen. Nativ Debug und Release in je 9 von 10 Läufen Absturz 0xC0000005, ASan `heap-use-after-free` in `rt_promote` (Zähler nicht atomar, die Konstante
  wird freigegeben). Auch ohne Threads ist die Konstante änderbar: `shared (i64[], i64) c = K::X; c.1 = 7; c.0.push(3);` – danach liefert `K::X.1` 7 und `K::X.0.length` 3 (alle Umsetzungen),
  während `K::X.1 = 7` mit R-8.18 abgelehnt wird. Zwei Threads, die je 500 000-mal `c.1 += 1` rechnen: nativ 1 000 000 oder Absturz, cresc/cresi 500 000 (dort hat jeder Thread eine eigene Kopie der Konstanten).
- Abgrenzung: Dass sich eine `static const` mit Vektor herausbewegen lässt (PB-038), hat eine andere Ursache (Prüfung von Moves); hier genügt eine gewöhnliche Zuweisung.
- Programm (zwei Threads ändern die Konstante):
```
using cres.sync.Thread;
class K { public: static const shared (i64[], i64) X = ([1, 2], 0);
    static void inc(i64 n) { for (i64 i = 0; i < n; i++) { shared (i64[], i64) c = K::X; c.1 += 1; } } }
i32 main(string[] args) {
    Thread t = Thread::spawn(own () => { K::inc(500000); });
    K::inc(500000);
    t.join();
    print(K::X.1.toString());
    return 0;
}
```

<a id="pb-040"></a>
#### PB-040 `replace`/`take` an einem Ergebnis `ref mut T` mit Vektor, Array, Funktionswert, Tupel oder `shared X?`: beide Prüfer nehmen es an; der neue Wert geht verloren, cresi bricht ab

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Nach der Entscheidung vom 23.12.2026: `replace` und `take` an einem Ergebnis `ref mut T` gehen nur mit kopierbarem `T`; für Vektoren, Objekte, Funktionswerte, Enums mit Daten und Tupel mit solchen Teilen melden beide Prüfer R-8.19 mit R-5.12. Dasselbe gilt für das Ergebnis von `as`, das einen Borrow oder `null` liefert (R-8.19/ai neu). Tests: Kapitel 8, `n385` bis `n388`, `n390`, Laufzeit `l141`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfer nehmen zu viel an; Folgen in allen Umsetzungen verschieden)
- Regel/Stelle: R-5.7, F-4 (Cres Design Decisions.de.md:562, Cres Rule Catalog.de.md:558: „ein Ergebnis `ref mut T` mit Grundtyp oder `string`; nicht das Objekt hinter … einem Ergebnis `ref mut T`“), R-8.19, R-5.12. Ursache: Checker.cres:8936–8945 (`noBorrowedObject`, Zweig `call`): abgelehnt wird nur, wenn `types.stripNull(types.unformed(t))` eine Klasse oder ein Enum ist (`TK::Named`); Vektor, festes Array, Funktionstyp, Tupel und `shared P?` (unter `?` bleibt die Form `shared` stehen) kommen durch. Für Namen (`ref mut`-Variable, `mut`-Parameter) prüft derselbe Code richtig `!= TK::Prim` (8930). cresc nimmt dieselben Programme an.
- Programm 1 (Vektor):
```
class K { public: i64[] f = [1]; ref mut i64[] at() mut { return mut f; } }
i32 main(string[] args) { K k = new K(); i64[] o = replace(mut k.at(), [2, 3]); print(o.length.toString() + " " + k.f.length.toString()); return 0; }
```
- Programm 1b (dasselbe mit `Map`, ein übliches Muster, um einen Vektor ohne Kopie zu entnehmen; erwartet `3 0` oder eine Ablehnung, cresc und nativ `3 3`, cresi InternalError):
```
using cres.collections.Map;
i32 main(string[] args) { Map<string, i64[]> m = new Map<string, i64[]>(); m.put("a", [1, 2, 3]); i64[] alt = replace(mut m.at("a"), []); print(alt.length.toString() + " " + m.at("a").length.toString()); return 0; }
```
- Programm 2 (Vektor mit eigenen Objekten; der neue Vektor wird nie freigegeben, `~b` und `~c` fehlen):
```
class P { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class K { public: P[] f = [new P("a")]; ref mut P[] at() mut { return mut f; } }
i32 main(string[] args) { { K k = new K(); P[] o = replace(mut k.at(), [new P("b"), new P("c")]); print(o.length.toString() + " " + k.f.length.toString()); } print("ende"); return 0; }
```
- Programm 3 (`shared P?`; mit `shared P` richtig abgelehnt):
```
class P { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class Box<T> { T v; public: constructor(own T v) { this.v = v; } ref T get() { return v; } ref mut T at() mut { return mut v; } }
i32 main(string[] args) { Box<shared P?> d = new Box<shared P?>(new P("a")); shared P? o = replace(mut d.at(), new P("b")); print(o?.s ?? "null"); print(d.get()?.s ?? "null"); return 0; }
```
- Programm 3b (`Map<i64, shared P?>`; erwartet `a`, `~a`, `true`; cresc und nativ `a`, `false`, `~a`; cresi InternalError):
```
using cres.collections.Map;
class P { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
i32 main(string[] args) { Map<i64, shared P?> m = new Map<i64, shared P?>(); m.put(1, new P("a")); { shared P? o = take(mut m.at(1)); print(o?.s ?? "null"); } print((m.at(1) == null).toString()); return 0; }
```
- Programm 4 (Funktionswert):
```
class K { public: Func<i64> f = own () => 1; ref mut Func<i64> at() mut { return mut f; } }
i32 main(string[] args) { K k = new K(); Func<i64> o = replace(mut k.at(), own () => 2); print(o().toString() + " " + k.f().toString()); return 0; }
```
- Programm 5 (Tupel mit eigenem Teil) und Programm 6 (kopierbares Tupel):
```
class P { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class K { public: (P, i64) f = (new P("a"), 1); ref mut (P, i64) at() mut { return mut f; } }
i32 main(string[] args) { { K k = new K(); (P, i64) o = replace(mut k.at(), (new P("b"), 2)); print(o.0.s + " " + k.f.0.s); } print("ende"); return 0; }
```
```
class K { public: (i64, string) f = (1, "a"); ref mut (i64, string) at() mut { return mut f; } }
i32 main(string[] args) { K k = new K(); (i64, string) o = replace(mut k.at(), (2, "b")); print(o.1 + k.f.1); return 0; }
```
- Programm 7 (`take` je nullbarem Typ):
```
class K { public: string? f = "a"; (i64, i64)? t = (1, 2); i64[]? v = [1]; ref mut string? at() mut { return mut f; } ref mut (i64, i64)? tt() mut { return mut t; } ref mut i64[]? vv() mut { return mut v; } }
i32 main(string[] args) { K k = new K(); string? o = take(mut k.at()); print((o ?? "null") + (k.f ?? "null")); (i64, i64)? p = take(mut k.tt()); print((p == null).toString() + (k.t == null).toString()); i64[]? q = take(mut k.vv()); print((q == null).toString() + (k.v == null).toString()); return 0; }
```
- Erwartet: Ablehnung mit R-8.19/R-5.12 wie bei `replace(mut k.at(), new P("b"))` mit `ref mut P at()`; oder, wenn Tupel und nullbare Grundtypen erlaubt sein sollen, überall dasselbe richtige Ergebnis.
- Beobachtet:

| Ergebnis `ref mut T` mit T = | cresc | cresi | nativ |
|---|---|---|---|
| `i64[]`, `P[]`, `i64[2]`, `Func<i64>`, `shared P?`, `weak P?`, `shared Func<i64>` (auch ohne `?`) | alter Wert kommt zurück, der Ort bleibt unverändert, der neue Wert geht verloren und wird nie freigegeben | `InternalError: kein Zuweisungsziel` | wie cresc |
| `(P, i64)`, `(i64, string)`, auch mit `?` | richtig ersetzt (`a b`, `ab`) | richtig ersetzt | Ort unverändert (`a a`, `aa`), neuer Wert verloren |
| `(i64, i64)?`, `(P, i64)?` mit `take` | geleert | nicht geleert (PB-151, mit eigenem Teil Zugriff auf Freigegebenes) | nicht geleert |
| `i64[]?` mit `take` | nicht geleert | `InternalError` | nicht geleert |
| `shared (P, i64)`, mit und ohne `?` | Ort unverändert, neuer Wert verloren | ebenso, ohne Meldung (eigene Methode, `Map.at`); mit `Deque.at` `InternalError` | wie cresc |
- Matrix: dasselbe an einer eigenen Methode, einem generischen Behälter (auch über `shared`), `Map.at` und `Deque.at`; alle übrigen Orte (Variable, Feld, Element, Tupelelement, erfasste Variable, `replace(mut h.at().f, …)`) sind richtig.
- Frage: Gehören nullbare Grundtypen (`i64?`, `string?`) und kopierbare Tupel hier zu „Grundtyp“? An Namen lehnen beide Prüfer sie ab, an Ergebnissen nehmen sie sie an.

<a id="pb-041"></a>
#### PB-041 Fehler im Wert einer `static const` fallen erst beim ersten Lesen auf

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Beide Prüfer werten den Wert jeder `static const` beim Übersetzen aus (`Consts.cres`, `consts.rs`). Überlauf, Division durch 0, Schiebeweite, `cast` außerhalb des Zielbereichs, ein ungültiger Index und ein Zyklus sind jetzt Fehler am Teilausdruck, an dem sie entstehen, mit R-7.3 und der Regel des Fehlers (ein Zyklus einmal, an der zuerst deklarierten Konstante, mit R-12.8). Teile, die nie berechnet werden (`false && …`, der andere Zweig von `?:`), zählen beim Rechnen nicht, bei Zyklen schon. Tests: Kapitel 7, `n130` bis `n140`, Laufzeit `l42`, `l43`; in Kapitel 4 nennen `n79` bis `n82` jetzt auch R-7.3. Dazu prüft der Sprachserver nach einer Änderung an einer statischen Konstante das Projekt ganz (T-2.10): Er tauschte den Member allein aus und ließ alte Meldungen stehen, auch bei der Länge eines Arrays; Probe in `check.py lsp`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Widerspruch zwischen Regel und Umsetzung
- Regel/Stelle: R-7.3 („einen Wert, der zur Compilezeit feststeht“), R-12.8
- Programm:
```
class K { public: static const i32 X = 2147483647 + 1; static const i32 A = B + 1; static const i32 B = A + 1; }
i32 main(string[] args) { print("start"); print(K::X.toString()); print(K::A.toString()); return 0; }
```
- Erwartet: zwei Fehler beim Übersetzen (Überlauf, Zyklus).
- Beobachtet: angenommen. Debug: `start`, dann `OverflowError`; Release: still `-2147483648`, danach `StackOverflowError` für den Zyklus. Division durch 0, Index und `cast` ebenso.
- Vorschlag/Frage: Entweder die Regel an die Umsetzung anpassen („wird beim ersten Zugriff ausgewertet“, Zyklus als eigener Programmfehler) oder die Konstanten beim Übersetzen auswerten; der Bytecode-Übersetzer steht dafür in `cresi` bereit. Zyklen lassen sich in jedem Fall statisch melden.

<a id="pb-042"></a>
#### PB-042 Parameter `mut shared P`: angenommen, aber jeder Zugriff im Rumpf endet mit `BorrowError`; `mut` mit einer Besitzform ist nirgends geregelt

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Nach der Entscheidung vom 23.12.2026: `mut shared P` ist der Ort des Verweises. Zuweisung, `replace` und `take` ersetzen ihn beim Aufrufer in allen drei Laufzeiten, die Zähler stimmen, und das Objekt wird dafür nicht gesperrt (R-5.9/j, R-8.19/ah neu); wer das Objekt ändern will, verlangt `mut P`. Auch `replace` und `take` an einer Variable fragen nicht mehr nach der Sperre des Objekts hinter dem Verweis. Tests: Kapitel 5, `n385` bis `n387`, Laufzeit `l169`, `l172`, `l174`.
- Schwere: **mittel** · Betrifft: Regel, Prüfer
- Art: Lücke mit Folge (alle Umsetzungen gleich)
- Regel/Stelle: Die Grammatik lässt die Form zu (`cres-grammar/Cres.g4`: `param : MUT? type identifier`, `type : ownership? …`). Kapitel 4 kennt nur das eine oder das andere (`Cres Types.de.md:49`), R-8.19 zählt gewöhnliche, `mut`- und `own`-Parameter auf, der Kernkalkül (`:51`) `T ::= S | ref C | mut C`. Kein Kapitel sagt, was `mut shared B` bedeutet.
- Programm:
```
class P { public: i64 n; constructor(i64 n) { this.n = n; } }
class S { public: static void m(mut shared P w) { print(w.n.toString()); } }
i32 main(string[] args) { shared P z = new P(5); S::m(mut z); return 0; }
```
- Erwartet: `5` oder ein Fehler bei der Deklaration.
- Beobachtet: angenommen; in allen Umsetzungen `BorrowError: The shared object is locked for writing`, Exit 2, schon beim Lesen. Der Aufruf sperrt das Objekt schreibend, der Rumpf greift über den geteilten Verweis zu und trifft auf die eigene Sperre. Dasselbe beim Schreiben, bei Methodenaufrufen, beim Weiterreichen, in Lambdas und am Feld eines `shared`-Objekts. Ohne Fehler läuft es am Feld eines eigenen Objekts (`mut h.b`), an einem Element (`mut v[0]`) und in `for (mut shared P w : mut v)`. Den Verweis zu ersetzen (`w = new P(7)`), der einzige mögliche Nutzen, lehnt R-8.19 ab. `mut own B x` verhält sich wie `mut B x`, bei `mut weak B x` bleibt nur `lock()`.
- Frage: `mut` mit einer Besitzform vor Klassentypen als Parameter ablehnen (Hinweis „`mut B` genügt“), oder den Fall in R-8.19 beschreiben und die Sperre anpassen? `mut shared Val[]` ist etwas anderes: `mut` gilt dort dem Vektor, `shared` dem Element.

<a id="pb-043"></a>
#### PB-043 Ein `mut`-Borrow auf einen nullbaren Wert oder ein Enum lässt sich nicht zum Ändern benutzen

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Nach der Entscheidung vom 23.12.2026: Über Parameter, `ref mut`, Schleifen- und `case`-Bindungen, Ergebnisse `ref mut T` und den Zustand von `Mutex` und `RwLock` lässt sich jeder kopierbare Wert (R-5.26) ersetzen, auch `i64?`, Enums ohne Daten und Tupel daraus; alles andere ist ein Fehler nach R-8.19. Umgesetzt in beiden Prüfern und drei Laufzeiten, im Referenzmodell und in `combos.py` (sieben neue Elementarten). Tests: Kapitel 5, Laufzeit `l168`, `l170`, `l171`; Kapitel 8, Laufzeit `l142`, `n389`; Kapitel 16, Laufzeit `l65`.
- Schwere: **mittel** · Betrifft: Regel, Prüfer
- Art: Lücke, die Meldung trifft nicht zu (beide Prüfer gleich)
- Regel: R-8.19 erlaubt das Ersetzen über `mut` nur bei „primitivem Typ oder `string`“ und verbietet es bei „Objekttyp, auch nullbar“. Was für `i32?`, `string?`, `bool?` und Enums gilt, steht nicht da.
- Programm:
```
enum C { R, G }
class U { public: static void f(mut i32? x) { x = 5; } static void g(mut C x) { x = C::G; } }
i32 main(string[] args) {
    i32? a = 1; U::f(mut a); C c = C::R; U::g(mut c);
    i32?[] v = [1, null]; for (mut i32? x : mut v) { x = 7; }
    return 0;
}
```
- Erwartet: `i32?` und Enums ohne Daten sind kopierbare Werte wie `i32`; ein `mut`-Borrow darauf ist sonst nutzlos.
- Beobachtet: `[R-8.19, R-5.12] x is a borrow, so the object cannot be replaced` an allen drei Zuweisungen. Eine Schleife kann nullbare Zahlen in einem Vektor damit nicht ändern, und der Zustand eines `Mutex<i32?>` oder `Mutex<C>` ist unveränderlich (siehe unten). Als Element eines Tupels (`x.0 = 5` mit `mut (i32?, C) x`) geht es.
- Frage: Soll das Ersetzen für alle kopierbaren Typen (R-5.26) erlaubt sein? Das wäre die einfachste Regel, sie deckt auch Tupel und `shared T` ab.
- Folge für `Mutex` und `RwLock` (R-16.38, R-16.40): `Mutex<A?>::open(null)`, `Mutex<i64?>` und `Mutex<Color>` werden angenommen, der Zustand lässt sich aber nie ändern, auch nicht mit `replace` oder `take`; man muss ihn in eine Klasse hüllen. Kapitel 16 sagt es nicht:
```
using cres.sync.Mutex;
enum Color { Red, Green }
i32 main(string[] args) {
    Mutex<Color> a = Mutex<Color>::open(Color::Red);
    a.lock((mut Color x) => { x = Color::Green; });
    print((a.lock((mut Color x) => x) == Color::Green).toString());
    return 0;
}
```

<a id="pb-044"></a>
#### PB-044 Schleifenvariable über einer Kette mit eigenen Werten ist beschreibbar

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Die Umschreibung einer Kette merkt sich, welche Variable eine Schleifenvariable, ein Teil einer Zerlegung oder ein Lambda-Parameter ist. Beide Prüfer lehnen Zuweisung, `++`, `mut` und den Aufruf einer `mut`-Methode darauf überall mit R-8.19 ab, gleich ob die Variable das Element besitzt oder leiht („x is a loop variable without mut and is read-only“, „Parameter x is read-only“). Verschieben lässt sich ein eigenes Element weiter (R-13.113). R-8.19/ag neu, R-8.19 und R-13.113 ergänzt. Tests: Kapitel 13, `n131` bis `n136`, `n137`, Laufzeit `l202`; Kapitel 8, `n383`; Kapitel 10, `n55`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: falsche Annahme bzw. Widerspruch R-8.19 ↔ R-13.113 (beide Prüfungen gleich)
- Regel/Stelle: R-8.19 (`Cres Statements and Expressions.de.md`:92: „Eine Schleifenvariable ohne `mut` ist nur lesbar, auch bei einem primitiven Typ …: `x = v;`, `x++` und `f(mut x)` sind Fehler“) nennt keine Ausnahme; R-13.113 (`Cres Standard Library.de.md`:1390) sagt nur, dass `x` das Element nach dem ersten `map` „für einen Durchlauf besitzt“. Ursache: `Desugar.cres:2690–2697` (`bindPart`: `local` ohne `const` bei eigenem Wert), Zwilling `desugar.rs:2773–2784`.
- Programm:
```
i32 main(string[] args) {
    i64[] v = [1, 2];
    for (i64 x : v.seq().map((i64 y) => y + 1)) { x = 3; print(x.toString()); }   // angenommen: 3 3
    for (i64 x : Seq::range(0, 2)) { x++; }                                       // angenommen, ohne Wirkung auf die Schleife
    for (i64 x : v.seq().filter((i64 y) => y > 0)) { x = 3; }                     // Fehler [R-8.18] x is const
    return 0;
}
```
- Erwartet: überall Fehler [R-8.19] „x is a loop variable without mut and is read-only“ wie bei `for (i64 x : v) { x = 3; }` – oder eine Ausnahme in R-8.19/R-13.113.
- Beobachtet: alle Umsetzungen nehmen die Zuweisung an, sobald das Element ein eigener Wert ist (nach `map`, bei `Seq::range`, bei `enumerate` für den Index), auch `x = new P(9)` und `x.inc()` an Objekten; bei geliehenen Elementen wird abgelehnt, aber mit anderer Regel und Meldung ([R-8.18] „x is const“).
- Vorschlag/Frage: Soll die Variable nur lesbar (aber verschiebbar) sein, oder soll R-13.113 die Schreibbarkeit festlegen?

<a id="pb-045"></a>
#### PB-045 Eine case-Bindung mit Grundtyp darf zugewiesen, aber nicht als `mut`-Argument übergeben oder an `ref mut` gebunden werden

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Der Zweig darf eine `case`-Bindung mit kopierbarem Typ setzen, auch in einem Element, als `mut`-Argument, mit `ref mut`, `replace` und `take`; das ändert nur die Bindung, nie den Wert des Enums (R-8.24/i neu). Setzt er sie irgendwo, ist sie im ganzen Zweig ein eigener Wert und lässt sich nicht als `ref` zurückgeben (R-5.23/k neu); `return mut` einer Bindung ist immer ein Fehler. Tests: Kapitel 8, `n391`, Laufzeit `l143`, `l144`; Kapitel 5, `n389`, `n390`, `n391`, Laufzeit `l173`; Kapitel 10, Laufzeit `l13`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Ungenauigkeit/falsche Ablehnung (beide Prüfer gleich)
- Regel/Stelle: R-8.24 (Cres Statements and Expressions.de.md:121: „eine Kopie eines Grundwerts oder eines `string` darf gesetzt werden“), R-8.19 (:85 ff., `mut`-Argument ist „eine Variable …“, deren Wert ersetzt werden darf).
- Programm:
```
enum E { V(i64 a, string b), N }
class U { public: static void inc(mut i64 x) { x++; } }
i32 main(string[] args) { E e = E::V(1, "s"); switch (e) { case V(p, q): { p = 9; p++; U::inc(mut p); print(p.toString() + q); } case N: { } } return 0; }
```
- Erwartet: angenommen, `11s` (wer `p++` schreiben darf, darf nach R-8.19 auch `U::inc(mut p)`), oder ein Satz in R-8.24, der es ausschließt.
- Beobachtet: beide Prüfer `[R-5.9] p is borrowed read-only`; ohne die Zeile `U::inc(mut p)` angenommen und in allen Umsetzungen richtig.

<a id="pb-046"></a>
#### PB-046 `take(x)`, `replace(x, v)` ohne `mut` und `print(mut x)` werden angenommen

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** `take` und `replace` verlangen `mut` am ersten Argument, und an jedem anderen Argument einer eingebauten Funktion (`print(mut x)`) ist `mut` ein Fehler, beides mit R-5.9 (R-5.9/h neu). Tests: Kapitel 5, `n378` bis `n380`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-5.7, R-5.9, V-3 schreiben `mut` am Argument vor und verbieten es an lesenden Parametern.
- Programm:
```
i32 main(string[] args) { string x = "a"; string y = replace(x, "b"); print(mut x); print(y); return 0; }
```
- Erwartet: R-5.9 an `replace(x, …)` und an `print(mut x)`.
- Beobachtet: angenommen, `b` und `a`.

### A6 `copy`

<a id="pb-047"></a>
#### PB-047 `copy(T o)`: Typ und Form des Parameters werden nicht geprüft – Typverwechslung und Use-after-free

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Der Parameter von `copy` ist genau ein lesender Borrow auf die eigene Klasse mit ihren eigenen Typ-Parametern. Jeder andere Typ und jede Markierung (`own`, `shared`, `weak`, `mut`, `?`) ist ein Fehler nach R-7.10 an der Deklaration. Tests: Kapitel 7, `n124` bis `n129`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfer)
- Regel/Stelle: R-7.10 (`Cres Classes and Generics.de.md`:41: „`copy(C other) { … }` … `other` ist ein lesender Borrow“); Grammatik `copyDecl : COPY '(' param ')' block` lässt jeden Parameter zu. Ursache: `front/src/compiler/sema/Checker.cres`:1098–1105 löst den Typ des Parameters auf und bindet ihn, ohne ihn mit der Klasse zu vergleichen (Besitzform und `mut` gehen verloren); `Program.cres`:1743–1752 und `cresc/crates/cres-sema/src/defs.rs`:1213–1220 prüfen nur „höchstens eine“.
- Programm:
```
class A {
public:
    i64 v;
    constructor(i64 x) { v = x; }
    copy(i32 o) { v = o; }          // auch copy(string o), copy(C o), copy((i64, string) o), copy(i64[] o)
}
i32 main(string[] args) { A a = new A(5); A b = copy(a); print(b.v.toString()); return 0; }
```
  und mit der richtigen Klasse, aber Besitzform:
```
class A {
public:
    i64 v; shared A? o;
    constructor(i64 x) { v = x; }
    copy(shared A p) { v = p.v + 1; o = p; }     // p ist in Wahrheit nur geliehen
}
class U { public: static A make() { A a = new A(5); A b = copy(a); return b; } }
i32 main(string[] args) { A k = U::make(); shared A? q = k.o; if (q != null) { print(q.v.toString()); } return 0; }
```
- Erwartet: Fehler R-7.10 an der Deklaration (Parametertyp ist die Klasse selbst, ohne `own`/`shared`/`weak`/`mut`/`?`).
- Beobachtet: beide Prüfer nehmen an.
  `copy(i32 o)`: nativ wird die Adresse des Objekts als Zahl gelesen (`1804820144424`, bei jedem Lauf anders), cresi 0, cresc leer. `copy(C o)` mit fremder Klasse: nativ `heap-buffer-overflow` (ASan, `cres__Y_123` ← `rt_deep_copy`), sonst InternalError oder stille falsche Werte (cresi liest das Feld gleicher Lage: Zahl 5 als string). `copy(shared A p)`: nativ `heap-use-after-free` (ASan, `rt_promote`), cresi `--check-invariants`: „read of a field of a freed object“, cresc gibt eine leere Zeile aus. `copy(mut A o)` wird angenommen, `o` ist trotzdem nur lesbar („o is borrowed read-only“); `copy(own A o)` ebenso.
- Vorschlag/Frage: In der Deklarationsphase verlangen, dass der Parametertyp genau der eigene Klassentyp mit den eigenen Typ-Parametern ist und keine Markierung trägt; Test in `ch07_classes/rejected`. R-7.10 um diesen Satz ergänzen.

<a id="pb-048"></a>
#### PB-048 `copy(v)` prüft bei Vektor, Array, Tupel, Enum und Typ-Parameter nicht, ob die Teile kopierbar sind, und kopiert `shared`-, `weak`- und Bibliotheksteile falsch

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** `copy(e)` hat jetzt eine Regel (R-7.11): Nur das `shared` vor dem ganzen Wert fällt weg; Vektor, Array, Tupel, `T?` und Enum mit Daten werden mit allen Teilen kopiert. Ein kopierbarer Teil (R-5.26) wird kopiert wie beim Zuweisen, also behalten `shared`- und `weak`-Teile ihr Ziel, ein Objekt braucht ein `copy` seiner Klasse. Alles andere ist ein Fehler an `copy(e)`, gleich wie tief es steht: Klassen ohne `copy`, Bibliotheksklassen, Funktionswerte, Handles, Mixin-Werte, Slices, `weak X` und ein Typ-Parameter ohne `Copyable`. Wirft das `copy` eines Teils, werden die fertigen Kopien freigegeben. Gleich umgesetzt in beiden Prüfern und drei Laufzeiten. Tests: Kapitel 7, `n141` bis `n152`, Laufzeit `l44`, `l45`, `l47`, `l48`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide), Fehler in allen Laufzeiten, Lücke in der Spezifikation
- Regel/Stelle: R-7.11 („Hat die statische Klasse von `a` kein `copy`, ist `copy(a)` ein Fehler“), R-10.15 (Funktionswerte sind nicht kopierbar), R-4.22, R-5.13 und V-9 (ein `shared`-Verweis hält das Objekt). Kein Text regelt `copy` von Behältern. Ursachen: `Checker.cres:5174` (`copyExpr`) prüft nur, wenn der Ausdruck selbst eine Klasse ist; `rt_deep_copy` (`cres_rt.c:2805–2891`) und `deepCopy` (`ByteRuntime.cres:1433–1483`) öffnen Teile jeder Form und legen das Ergebnis als eigenes Objekt ab; für eine Klasse der Laufzeit (`Map`, `Set`, `StringBuilder`) entsteht ein neues, leeres Objekt, weil deren Inhalt in `o->native` und `slots` liegt.
- Programm 1 (nicht kopierbarer Teil):
```
i32 main(string[] args) {
    string s = "a" + args.length.toString();
    Func<i64>[] v = [own () => s.length];
    Func<i64>[] w = copy(v);
    v.clear();
    print(w[0]().toString());
    return 0;
}
```
- Programm 2 (`shared`-Teile):
```
class Foo { public: string v; constructor(string v) { this.v = v; } copy(Foo other) { this.v = other.v + "!"; } }
i32 main(string[] args) {
    shared Foo[] a = [new Foo("eins")]; shared Foo[] c = copy(a); shared Foo x = c[0];
    c.clear();
    print(x.v);
    return 0;
}
```
- Programm 3 (Bibliotheksklasse als Teil):
```
using cres.collections.Set;
i32 main(string[] args) {
    Set<string>[] v = [new Set<string>()]; v[0].add("a");
    Set<string>[] w = copy(v); w[0].add("b");
    print(w[0].length().toString() + " " + v[0].length().toString() + " " + w[0].contains("a").toString());
    return 0;
}
```
- Erwartet: 1. Fehler an `copy(v)`. 2. Die Kopie hält dieselben Objekte (`same(a[0], c[0])`, Zähler + 1 wie bei jeder Zuweisung); jedenfalls lebt `x` nach `c.clear()` noch. 3. Ablehnung (`Set` hat kein `copy`, `copy(Set)` selbst wird abgelehnt) oder `2 1 true`.
- Beobachtet: 1. cresi und nativ `InternalError`, AddressSanitizer `heap-use-after-free`. 2. Der `copy`-Rumpf läuft, `same(a[0], c[0])` ist `false`, und `c.clear()` gibt das Objekt trotz `x` frei: nativ 0xC0000005, `cresi --check-access` „read of a field of a freed object“, cresc leere Zeile; ebenso `(shared Foo, i32)[]`. 3. `1 1 false`; ebenso `Map[]`, `StringBuilder[]` und Enums mit `Map` als Daten, je Umsetzung verschieden. `copy(weak P[])` kopiert das Ziel, das sofort freigegeben wird: `lock()` liefert `null`, der Destruktor läuft zweimal. `copy(Thread[])` liefert Threads, die schon abgeholt sind (`ThreadError`); Klassen ohne `copy` werden feldweise kopiert (PB-050, PB-051).
- Vorschlag: Eine Regel „`copy(a)` ist erlaubt, wenn jeder Teil kopierbar ist oder ein `copy` hat; `shared` und `weak` zählen als kopierbar und behalten ihr Ziel“ und eine Prüfung darüber. Für Typ-Parameter entweder `Copyable` verlangen oder je Belegung prüfen.

<a id="pb-049"></a>
#### PB-049 `copy(e)` eines Enums mit Daten kopiert die Daten nativ und in cresi nicht; in cresi liest die Kopie danach freigegebene Objekte

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** `copy` eines Enums mit Daten kopiert nativ und in `cresi` jetzt die Daten einzeln, wie in `cresc`, auch als Teil eines Vektors, Tupels oder Felds. Tests: Kapitel 7, Laufzeit `l46`, `l48`.
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ und cresi; cresc richtig; debug und release)
- Regel/Stelle: R-5.26 (Enums mit Daten werden „ausdrücklich mit `copy` kopiert“), V-9, R-7.10/R-7.11. Ursache nativ
  `cres_rt.c:2805–2891` (`rt_deep_copy` hat keinen Zweig für `RT_ENUMD`; ganz unten `*out = share(v)`, die Daten werden also geteilt);
  cresi `cres-compiler/interp/src/compiler/interp/ByteRuntime.cres:1475` (`if (v.k == Tag::ENUM && v.owning())`: das Argument von
  `copy` ist geliehen, `owning()` also falsch, es kommt derselbe Wert ohne eigenen Verweis zurück).
- Programm:
```
class D { public: i32 n; constructor(i32 n) { this.n = n; } copy(D other) { n = other.n + 10; } destructor() { print("~" + n.toString()); } }
enum E { A, B(D d, i32 k), C(i32[] v) }
i32 main(string[] args) {
    E a = E::B(new D(1), 2);
    E b = copy(a);
    a = E::A;
    print("nach a");
    switch (b) { case E::B(d, k): print(d.n.toString()); default: print("?"); }
    return 0;
}
```
- Erwartet (cresc): `~1`, `nach a`, `11`, `~11`
- Beobachtet: nativ `nach a`, `1`, `~1` (Kopierdeklaration und ein Destruktor laufen nicht; wirft die Kopierdeklaration, fehlt die
  Exception); cresi `~1`, `nach a`, `1` und kein Destruktor für die Kopie, mit `--check-invariants` „Internal error (access checking):
  read of a field of a freed object“; mit `E::C([1, 2])` statt `B`: cresi `IndexError: Index 1 is outside 0..0`. Dasselbe bei `copy`
  eines Vektors, Tupels oder Objekts mit einem solchen Enum darin.
- Vorschlag: eigener Zweig für `RT_ENUMD` in `rt_deep_copy`, der die Daten einzeln kopiert; in `ByteRuntime.deepCopy` die Bedingung `owning()` weglassen.

<a id="pb-050"></a>
#### PB-050 Nativ: Kopie eines Objekts ohne eigenes `copy` (in Vektor, Tupel oder generischem Code) zählt string-Felder zu niedrig

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Die Kopie eines Objekts ohne eigenes `copy` gibt es nicht mehr (siehe PB-048); der Weg in `copy_levels`, der den Text ohne eigenen Verweis ablegte, ist weg. Ein `string` als Teil wird mitgezählt. Mit AddressSanitizer geprüft. Test: Kapitel 7, Laufzeit `l44`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Laufzeitfehler (nativ)
- Regel/Stelle: R-7.10, V-9. Ursache: `cres_rt.c:2780` (`copy_levels`) legt den Text der Kopie mit `rt_own_copy` ab, ohne den Verweis mitzuzählen.
- Programm:
```
class A { public: string s; constructor(string s) { this.s = s; } }
i32 main(string[] args) {
    A[] v = [new A("a" + args.length.toString())];
    { A[] w = copy(v); print(w[0].s); }
    print(v[0].s);
    return 0;
}
```
- Erwartet: zweimal derselbe Text.
- Beobachtet: mit AddressSanitizer `heap-use-after-free`; ohne ihn fällt es nur auf, wenn der Speicher neu vergeben wird.

<a id="pb-051"></a>
#### PB-051 Kopie eines Objekts ohne eigenes `copy` führt die Feldinitialisierer aus und verliert deren Werte

- **Stand 24.12.2026: behoben, eingecheckt als 19b03d4e.** Folgt aus PB-048: Eine Klasse ohne `copy` lässt sich nicht kopieren, auch nicht als Teil; die feldweise Kopie ist in allen drei Laufzeiten entfernt. Tests: Kapitel 7, `n141` bis `n144`.
- Schwere: **mittel** · Betrifft: alle
- Art: Laufzeitfehler (alle Umsetzungen), Lücke in der Spezifikation
- Regel/Stelle: R-7.10, R-7.11 (PB-048: solche Kopien dürfte es gar nicht geben)
- Programm:
```
class R { public: string n; constructor(string n) { this.n = n; print("+" + n); } copy(R o) { n = o.n; } destructor() { print("~" + n); } }
class A { public: R r = new R("i"); }
i32 main(string[] args) { { A[] v = [new A()]; A[] w = copy(v); print("x"); } print("e"); return 0; }
```
- Erwartet: ein Übersetzungsfehler (A hat kein `copy`), oder zwei Objekte und zwei Freigaben.
- Beobachtet: `+i` zweimal, dazu die Kopie; eines der drei Objekte wird nie freigegeben (`cresi --check-invariants` meldet I-1).

### A7 Überladung, Überschreiben, Typargumente

<a id="pb-052"></a>
#### PB-052 `==`, `<` und die Bibliothek rufen bei überladenem `equals`/`compareTo` die falsche Fassung – falsche Werte, Abbruch, nativ Heap-Überlauf

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Eine Regel in beiden Prüfern (`implOf` in `Program.cres`, `impl_of` in `defs.rs`) bestimmt, welche Methode eine Anforderung mit bestimmten Typargumenten erfüllt; die drei Laufzeiten fragen sie, statt nach Name und Zahl der Parameter zu suchen. Das gilt für `==`, `<` und die übrigen Vergleiche, für `contains`, `indexOf`, `sort`, `Map` und `Set` und für die Schritte von `for` (R-13.6, R-13.10, R-7.22). Tests: Kapitel 13, Laufzeit `l197` bis `l199`; Kapitel 7, Laufzeit `l30`, `l31`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei Umsetzungen)
- Regel/Stelle: R-4.24 (`a == b` bedeutet `a.equals(b)` aus `Equatable<T>`), R-13.6, R-13.7, V-13.7, R-7.16/R-7.21 (Überladungen mit anderem Parametertyp sind erlaubt), R-7.20 (Anforderung „mit genau der Signatur“). Ursache: Die Methode wird zur Laufzeit nur nach Name und Zahl der Parameter gesucht, die erste passende der tatsächlichen Klasse gewinnt, ihr Parametertyp wird nicht geprüft: `cresc/crates/cres-interp/src/lib.rs:3880` und `:3923`; `cres-compiler/interp/src/compiler/interp/Ops.cres:350–361` (`findMethod`); `cres-compiler/src/compiler/gen/CGen.cres:4414–4424` (`methodRef`, benutzt in der Klassentabelle :4502).
- Programm 1 (Reihenfolge der Deklaration):
```
class K {
public:
    import Equatable<K>;
    i64 n;
    constructor(i64 n) { this.n = n; }
    bool equals(i64 x) { print("falsch"); return true; }
    bool equals(K o) { return n == o.n; }
}
i32 main(string[] args) {
    K a = new K(1);
    K b = new K(3);
    print((a == b).toString());
    return 0;
}
```
- Programm 2 (Unterklasse mit eigener Überladung – ein übliches Muster):
```
class Animal { public: import Equatable<Animal>; string name; constructor(string n) { name = n; }
    bool equals(Animal o) { return name == o.name; } }
class Dog : Animal { public: string tag; constructor(string n) : base(n) { tag = "t"; }
    bool equals(Dog o) { return tag == o.tag; } }
i32 main(string[] args) {
    Animal a = new Dog("x");
    Animal b = new Animal("x");
    print((a == b).toString());
    return 0;
}
```
- Erwartet: Programm 1 `false`; Programm 2 `true` (gerufen wird `equals(Animal)`)
- Beobachtet: Programm 1 in allen Umsetzungen „falsch“ und `true` (das Objekt wird als `i64` übergeben). Programm 2: cresc „InternalError: Feld tag fehlt“, cresi „IndexError: Index 1 is outside 0..1“, nativ `false`, mit ASan **heap-buffer-overflow** in `rt_equal_slow` (`cres_rt.c:3211`), bei `<` und `sort` in `rt_compare_slow` (`:3283`). Betroffen sind `==`, `!=`, `<` … `>=`, `contains`, `indexOf`, `lastIndexOf`, `sort`, `sorted()`, `Vectors::dedup/binarySearch`, `Map`, `Set`, `SortedMap`, `SortedSet`, Tupelvergleich, nullbare Werte, generischer Code und `less` aus `Comparable`. Auch ein in der Unterklasse überschriebenes `equals(Animal)` hilft nicht, wenn dort zuerst `equals(Dog)` steht. Steht die richtige Fassung zuerst und in derselben Klasse, stimmt alles. `hash()` und die Cursor-Methoden (`begin`, `done`, `next`, `at`) wählen richtig.
- Vorschlag/Frage: die Fassung beim Prüfen festlegen (die Methode, die die Anforderung `equals(T)`/`compareTo(T)` des importierten Mixins erfüllt, samt Überschreibungen) und in Klassentabelle und Interpretern genau diese benutzen.

<a id="pb-053"></a>
#### PB-053 Dynamischer Aufruf wählt die falsche Überladung, sobald ein Parametertyp einen Typ-Parameter enthält: falsche Methode, Typverwechslung

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Mit derselben Regel wie PB-052: Ein dynamischer Aufruf erreicht die Methode, die nach dem Einsetzen der Typargumente überschreibt oder erfüllt. Mit der Rangfolge aus PB-060 (`f(T)` neben `f(string)`) auch der Fall `new A<i32>().f("q")`. Tests: Kapitel 7, Laufzeit `l30`, `l31`, `l40`.
- Schwere: **schwer** · Betrifft: alle
- Art: Fehler in allen Umsetzungen, nativ in mehr Formen als in den Interpretern (verwandt mit PB-052, eigene Ursache im Verteiler)
- Regel/Stelle: R-7.13, R-7.17, R-7.20, R-7.22 (der Aufruf geht an die Methode, die die Anforderung erfüllt oder überschreibt). Ursache: `dispatch` hält zwei Parametertypen für gleich, sobald einer einen Typ-Parameter erwähnt (`mentionsParam`), und nimmt die erste Fassung; die Typargumente des Obertyps werden nicht eingesetzt: `CGen.cres:4136–4172` (benutzt von `overridden` 4187, `genDispatcher` 4252, `genNativeDispatcher` 4316), `ByteRuntime.cres:1644–1685`, `cres-interp/src/lib.rs:4652–4660`.
- Programm 1 (alle Umsetzungen falsch):
```
mixin Sink<T> { void put(T x); void twice(T x) { put(x); } }
class C { public: import Sink<string>; void put(string x) { print("s " + x); } }
class D : C { public: void put(i64 x) { print("falsch"); } }
i32 main(string[] args) { D d = new D(); d.twice("x"); return 0; }
```
- Programm 2 (nur nativ falsch):
```
mixin Handler<T> { string handle(T x); }
class H {
    import Handler<i32>; import Handler<string>;
public:
    string handle(i32 x) { return "i" + x.toString(); }
    string handle(string s) { return "s" + s; }
}
class K { public:
    static string run(Handler<i32> h) { return h.handle(5); }
    static string runs(Handler<string> h) { return h.handle("q"); }
}
i32 main(string[] args) { H h = new H(); print(K::run(h)); print(K::runs(h)); return 0; }
```
- Erwartet: 1. `s x`. 2. `i5`, `sq`.
- Beobachtet: 1. In allen Umsetzungen `falsch`: Der Text wird als `i64` übergeben. Mit zwei Klassen als Parametertypen cresc `InternalError: Feld d fehlt`, cresi `IndexError`, nativ `InternalError`, mit AddressSanitizer `heap-buffer-overflow`. 2. nativ `i5` und dann ein Zeiger als Zahl; cresc und cresi richtig.
- Weitere Formen: generische Basisklassen, `Box<T, S : Sink<T>>`, generische Methoden `go<T>(T x, Sink<T> s)`, `a.less(b)` bei überladenem `compareTo`, `class A<T> { string f(T x) {…} string f(string x) {…} }` mit `new A<i32>().f("q")` (ruft in allen Umsetzungen `f(T)`), `class Derived : Base<string>`, die `f(i64)` vor `f(string)` überschreibt. Nur nativ: `class NBox : Box<i32>` mit `set(own string)`: `b.set(7)` ruft die eigene Methode mit einer Zahl als `string`; `f(i32)` vor `f(T[])`: `a.f(v)` druckt einen Zeiger; `b.f("x")` auf `Base<string>`.
- Vorschlag: Die überschreibende oder erfüllende Methode je Klasse im Prüfer bestimmen (Vergleich nach Einsetzen der Typargumente der Basis) und von allen Laufzeiten übernehmen, statt zur Laufzeit zu raten.

<a id="pb-054"></a>
#### PB-054 `e as C<T>` und `catch (E<T> e)` beachten die Typargumente nicht: Typverwechslung, Zugriff hinter das Objekt

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** `as` und `catch` vergleichen die Typargumente des Objekts, über die Basisklassen eingesetzt (R-4.23, R-9.7). Tests: Kapitel 4, Laufzeit `l51`; Kapitel 9, Laufzeit `l18`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei)
- Regel/Stelle: R-4.23 („prüft zur Laufzeit, ob das Objekt … den Typ `C` hat“), R-9.7, R-4.43 (generische Typen sind invariant), R-7.26 (Typargumente bleiben zur Laufzeit erhalten). Ursache cresi: `VmExec.cres:747–759` (AS) und `VmExec.cres:3276–3280` (catch), beide `ByteRuntime.isSubclass(cls, def)` (`ByteRuntime.cres:483`) nur mit der Nummer der Klasse; nativ `cres_rt.c:2469` (`rt_is_subclass`), 2923; cresc `lib.rs:771, 2490, 3560`.
- Programm 1:
```
class A { public: virtual string n() { return "A"; } }
class G<T> : A { public: T t; constructor(own T t) { this.t = t; } }
i32 main(string[] args) {
    A a = new G<string>("abc");
    ref G<i64>? i = a as G<i64>;
    if (i != null) { i64 x = i.t; print((x == 0).toString()); print((x + 1 == x).toString()); }
    return 0;
}
```
- Programm 2:
```
class Small { public: i64 v = 1; constructor() { } }
class Big { public: i64 v = 1; i64 a = 2; i64 b = 3; i64 c = 4; string s = "big"; i64[] w; constructor() { w = [1, 2]; } }
class E<T : new()> : Exception { public: constructor() : base("e") { } T make() { return new T(); } }
i32 main(string[] args) {
    try { throw new E<Small>(); }
    catch (E<Big> e) { Big b = e.make(); print(b.c.toString()); print(b.s); b.w.push(3); }
    catch (E<Small> e) { print("small"); }
    return 0;
}
```
- Erwartet: Programm 1: `a as G<i64>` ist `null` (keine Ausgabe); Programm 2: `small`.
- Beobachtet: 1: Der Cast gelingt in allen dreien; `i.t` ist nativ der Zeiger des Textes als Zahl, in cresi 0, in cresc debug `OverflowError … range of string` (auch über eine Unterklasse `S : G<string>` und aus einem Mixin-Typ). 2: `catch (E<Big>)` fängt `E<Small>`; ASan **heap-buffer-overflow**, nativ `0` und `InternalError: Methode push`, cresi `IndexError: Index 3 is outside 0..1`, cresc `InternalError: Feld c fehlt`. Kein Unterschied zwischen debug und release.
- Vorschlag/Frage: Typargumente des Objekts (über die Basisklassen eingesetzt) vergleichen, oder `as`/`catch` mit einer generischen Klasse verbieten.
- Weitere Programme (gelaufen in debug und release, Ausgaben in Kurzform):
  - Klassen verschiedener Größe, Schreiben über den falschen Typ. Erwartet: keine Ausgabe (`g` ist `null`). cresc `InternalError: Feld c fehlt`; cresi `IndexError: Index 3 is outside 0..1`; nativ `0`, dann `InternalError: Methode push`.
```
class A { public: virtual string n() { return "A"; } }
class G<T> : A { public: T t; constructor(own T t) { this.t = t; } }
class Small { public: i64 v = 1; }
class Big { public: i64 v = 1; i64 a = 2; i64 b = 3; i64 c = 4; string s = "big"; i64[] w = [1, 2]; }
i32 main(string[] args) {
    A a = new G<Small>(new Small());
    ref mut G<Big>? g = mut a as G<Big>;
    if (g != null) { print(g.t.c.toString()); print(g.t.s); g.t.c = 99; g.t.w.push(1); }
    return 0;
}
```
  - Typargument steht in der Basisklasse fest. Erwartet `false true false true`. Alle drei: `false false false false`.
```
class A { public: virtual string n() { return "A"; } }
class G<T> : A { public: T t; constructor(own T t) { this.t = t; } }
class S : G<string> { public: constructor() : base("s") { } }
class I : G<i64> { public: constructor() : base(5) { } }
i32 main(string[] args) {
    A a = new S();
    A b = new I();
    ref G<string>? x = a as G<string>;
    ref G<i64>? y = a as G<i64>;
    ref G<i64>? z = b as G<i64>;
    ref G<string>? u = b as G<string>;
    print($"{x == null} {y == null} {z == null} {u == null}");
    return 0;
}
```
  - Aus einem Mixin-Typ. Erwartet `true false`. Alle drei: `false false`.
```
mixin M { string n(); }
class G<T> { import M; public: T t; constructor(own T t) { this.t = t; } string n() { return "G"; } }
i32 main(string[] args) {
    M m = new G<string>("abc");
    ref G<i64>? y = m as G<i64>;
    print((y == null).toString());
    ref G<string>? x = m as G<string>;
    print((x == null).toString());
    return 0;
}
```

<a id="pb-055"></a>
#### PB-055 `x.hash()` und `x.equals(y)` in allgemeinem Code enden mit einem Enum als Typargument in einem `InternalError`

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** `hash()`, `equals()` und `compareTo()` an einem Wert vom Typ-Parameter rechnen auch mit einem Enum oder Tupel als Typargument (R-13.7). Test: Kapitel 13, Laufzeit `l198`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei)
- Regel/Stelle: R-13.6 und R-13.8 („… Enums ohne Daten … erfüllen `Equatable` von selbst“, ebenso `Hashable`), R-7.26. Ursache: `ByteRuntime.cres:1700` (`self.k < Tag::OBJ || self.k == Tag::TUPLE`: ein Enum geht nicht über `Builtins::primMixin`), cresc `lib.rs:4682` (`prim_of_value(v).is_some() || Tuple`), nativ `CGen.cres:4295/4364` (Verteiler ohne Zweig für Enums).
- Programm:
```
enum Color { Red, Green, Blue }
class G { public: static i64 h<T : Hashable>(T x) { return x.hash(); } }
i32 main(string[] args) {
    print((G::h(Color::Red) == G::h(Color::Red)).toString());
    return 0;
}
```
- Erwartet: `true`
- Beobachtet: Beide Prüfer nehmen es an. cresc und nativ `InternalError: Methode hash ohne Rumpf`, cresi `InternalError: cres.core.Hashable.hash ist nicht eingebaut`, Exit 2. Ebenso `x.equals(y)` mit `T : Equatable<T>`; `x == y` in demselben Code geht, ebenso `Map<Color, …>`.
- Vorschlag/Frage: Enums ohne Daten in den drei Stellen wie Grundtypen behandeln (Hash aus der Nummer der Variante).
- Weitere Programme (gelaufen in debug und release, Ausgaben in Kurzform):
  - Dasselbe mit `equals`. Erwartet `true false`. cresc und nativ `InternalError: Methode equals ohne Rumpf`, cresi `InternalError: cres.core.Equatable.equals ist nicht eingebaut`.
```
enum Color { Red, Green, Blue }
class G { public: static bool e<T : Equatable<T>>(T x, T y) { return x.equals(y); } }
i32 main(string[] args) {
    print(G::e(Color::Red, Color::Red).toString() + " " + G::e(Color::Red, Color::Blue).toString());
    return 0;
}
```

<a id="pb-056"></a>
#### PB-056 Laufzeittypen mit mehr als 16 Argumenten: Lesen hinter dem Feld, Typverwechslung, Speicher überschrieben

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Laufzeittypen haben keine feste Grenze von 16 Argumenten mehr. Test: Kapitel 7, Laufzeit `l33`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ)
- Regel/Stelle: R-12.6, R-4.34 (keine Obergrenze für Tupel), R-7.23 (keine für Typ-Parameter), R-4.52. Ursachen: (a) `cres-compiler/runtime/cres_rt.c:8651–8658` (`rt_tyv`: `const RTy* a[16]`, danach `rt_ty(1, def, n, a)` mit dem ungekürzten `n`, also Lesen von `a[16…]`), gleich in `rt_tyt` (8660–8667); (b) `cres-compiler/src/compiler/gen/CGen.cres:4604` (`tyFrom`: ein Tupel mit mehr als 16 Elementen wird zu `rt_ty(0, 0, 0, NULL)`; `rt_ty_cp` sagt dafür „nicht kopierbar“, `rt_to_shared_c` legt eine Zelle an, der übrige Code liest den Wert aber nach dem statischen Typ als Tupel).
- Programm (a):
```
class Box { public: i64 n = 7; constructor() { } }
class Big<A, B, C, D, E, F, G, H, I, J, K, L, M, N, O, P, T : new()> { public: constructor() { } T mk() { return new T(); } }
class Mk<T : new()> { public: constructor() { } T mk() { return new T(); } }
class Der<X : new()> : Mk<Big<i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, i64, X>> {
public: constructor() : base() { }
}
i32 main(string[] args) { Der<Box> d = new Der<Box>(); print(d.mk().mk().n.toString()); return 0; }
```
  Programm (b): `class Keep<T> { public: shared T a; constructor(own T x) { a = x; } }`, `class D<T> : Keep<(T, i64, … 17 mal)>`, dann `k.a.17` lesen und `k.a.9 = 5;` schreiben.
- Erwartet: (a) `7`; (b) die Elemente des Tupels.
- Beobachtet: cresc, cresi richtig (mit 16 Typ-Parametern auch nativ). Nativ (a) Zugriffsverletzung 0xC0000005 (ASan: `rt_new_param cres_rt.c:8676`), mit 20 Typ-Parametern stattdessen `InternalError: new T(): T ist zur Laufzeit nicht bekannt`; (b) liest leeren Text und `0 0`, danach `InternalError: Arithmetik auf diesen Werten`, ASan: `heap-buffer-overflow` 304 Bytes hinter der Zelle. Mit 17 Elementen ist `same(a, b)` `true` statt `false`, und `k.b.1` liefert `1` statt `2`.
- Vorschlag: Feld nach `n` anlegen (oder CGen schreibt ein Feld statt der Variadik); die Grenze 16 in `tyFrom` entfernen.

<a id="pb-057"></a>
#### PB-057 Unterklassen von `Map`, `Set` und `StringBuilder` mit eigenen Feldern: Felder und Inhalt teilen sich denselben Speicher

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Eine Klasse, die von `Map`, `Set` oder `StringBuilder` ableitet, hat keine eigenen Felder (R-13.14, R-13.17, R-13.18); ohne sie arbeitet sie in allen drei Umsetzungen gleich. Tests: Kapitel 13, `a22`, `n128` bis `n130`, Laufzeit `l200`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (`Map`/`Set` in allen drei Umsetzungen, `StringBuilder` nur in cresc)
- Regel/Stelle: R-7.12 (jede Klasse darf Basisklasse sein; die Bibliothek nennt nur für `Child`, `TcpStream`, `TlsListener` und ähnliche ein Verbot, `Cres Standard Library.de.md:1006, 1110, 1164`). Ursache: Einträge liegen hinter bzw. zwischen den Feldern in `slots`: cresc `stdlib.rs:1118` (`len = o.slots.len()`), `:1070` (`clear` leert alle Felder), Interpreter `Natives.cres` (`Collections::call`, `o.slots.length`), Laufzeit `cres_rt.c:6078` (`o->len / 2`) und `find_key_hv` (`cres_rt.c:4850`). Nativ sind nur Felder mit Zahlen und `bool` sicher, weil sie vor dem Objektkopf liegen.
- Programm:
```
using cres.collections.Map;
class P { public: i64 n; constructor(i64 n) { this.n = n; } }
class M : Map<string, i64> { public: P f; constructor() : base() { f = new P(5); } }
i32 main(string[] args) { M m = new M(); m.put("a", 1); m.clear(); print(m.f.n.toString()); return 0; }
```
- Erwartet: `5`
- Beobachtet: cresc: Panic „index out of bounds: the len is 0 but the index is 0“ (lib.rs:226); cresi: „IndexError: Index 0 is outside 0..0“; nativ: Absturz 0xC0000005, ASan „access-violation“ (mit `shared`-Feld **heap-buffer-overflow**). Weitere Folgen: `length()` zählt Felder mit (leere Menge mit einem Textfeld: 1 in allen Umsetzungen; mit einem `i64`-Feld: 1 in cresc/cresi, 0 nativ), die Iteration liefert Felder als Einträge (nativ `t=1250724925904`, Interpreter `InternalError`), `get("a")` findet nativ den Eintrag nicht (`-1`), `contains` stürzt nativ ab (access-violation in `find_key_hv`). `StringBuilder` in cresc: `toString()` enthält das Textfeld, `append` überschreibt es, danach Panic (lib.rs:1761). Ohne eigene Felder ist alles richtig; `Deque`, `PriorityQueue`, `SortedMap`, `SortedSet`, `StringView` und `Exception` sind auch mit Feldern richtig.
- Vorschlag/Frage: Inhalt getrennt von den Feldern halten, oder das Ableiten von diesen drei Klassen mit einer Regel verbieten.

<a id="pb-058"></a>
#### PB-058 `a == "1"` bei `Equatable<string>` (oder `Equatable<i32>`) ist immer `false`, obwohl `a.equals("1")` `true` liefert

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Der rechte Operand eines Vergleichs zählt als Argument von `equals` oder `compareTo` (R-4.24, R-13.7); ein mehrdeutiger Vergleich ist ein Fehler. Test: Kapitel 4, Laufzeit `l52`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (alle drei Umsetzungen)
- Regel/Stelle: R-4.24: erlaubt, wenn die Klasse `Equatable<T>` importiert und `b` in `T` umwandelbar ist; bedeutet `a.equals(b)`.
  Nativ `rt_equal` (`cres_rt.h:1065`, `cres_rt.c:3211`): verschiedene Tags gelten als ungleich, `equals` wird nicht gerufen.
- Programm:
```
class A {
    import Equatable<string>;
public:
    i32 n;
    constructor(i32 n) { this.n = n; }
    bool equals(string s) { return s == n.toString(); }
}
i32 main(string[] args) {
    A a = new A(1);
    print((a == "1").toString() + (a != "1").toString() + a.equals("1").toString());
    return 0;
}
```
- Erwartet: `truefalsetrue`
- Beobachtet: `falsetruetrue` in cresc, cresi und nativ. `<` über `Comparable<i32>` ruft dagegen `compareTo` auf (`a < 5` richtig).
- Vorschlag: bei einem Objekt links `equals` auch dann rufen, wenn die rechte Seite eine andere Art hat (wie `<` mit `compareTo`).

<a id="pb-059"></a>
#### PB-059 Generische Methoden erfüllen keine Anforderung und lassen sich nicht überschreiben

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Eine generische Methode überschreibt und erfüllt mit gleich vielen Typ-Parametern und denselben Schranken; die Namen der Typ-Parameter zählen nicht (R-7.13, R-7.20). Tests: Kapitel 7, Laufzeit `l34`, `n111`, `n112`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Prüferfehler (beide), falsche Ablehnung
- Regel/Stelle: R-7.13, R-7.17, R-7.20, R-7.21. Ursache: `Program.cres:745` (`fulfils`), `methodsOf` und `mixinMethods` vergleichen die Signaturen, ohne die Typ-Parameter der Methoden aufeinander abzubilden (`alignedTo` fehlt).
- Programm:
```
mixin M { i32 id<T>(T x); }
class C { import M; public: i32 id<U>(U x) { return 4; } }
class A { public: virtual i32 k<T>(T x) { return 1; } }
class B : A { public: override i32 k<U>(U x) { return 2; } }
i32 main(string[] args) { print(new C().id(3).toString()); print(new B().k("a").toString()); return 0; }
```
- Erwartet: `4`, `2`.
- Beobachtet: `[R-7.20] The requirement id of M is not satisfied`, `[R-7.17] The call to id is ambiguous`, `[R-7.17] The call to k is ambiguous`. Auch mit gleichem Namen des Typ-Parameters; `override` einer generischen Mixin-Methode meldet R-7.13.

<a id="pb-060"></a>
#### PB-060 Tupel- und Vektorliterale scheitern, sobald eine Methode überladen ist

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Array- und Tupel-Literale zählen beim Überladen nach ihren Elementen, beliebig tief (R-7.17). Tests: Kapitel 7, Laufzeit `l35`, `l40`, `n113`, `n114`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Prüfer zu streng
- Regel/Stelle: R-7.17, R-4.35, R-4.31
- Programm:
```
class U { public: static void f(i64[] x) { print("v"); } static void f(string x) { print("s"); } }
i32 main(string[] args) { U::f([1, 1]); return 0; }
```
- Erwartet: `v`; mit nur einer Fassung geht der Aufruf.
- Beobachtet: `[R-7.17] No overload of f matches the arguments`. Ebenso `(1, 1)` für `(i64, i32)` und `[new S()]` für `own B[]`.
- Vorschlag: Literale beim Überladen elementweise gegen den Parametertyp prüfen, wie es für Zahlliterale schon geschieht; R-7.17 nennt sie bisher nicht (PB-373).

<a id="pb-061"></a>
#### PB-061 Eine statische Methode überschreibt still eine virtuelle, abstrakte oder geforderte Methode

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Eine statische Methode neben einer geerbten, abstrakten oder geforderten Methode gleichen Namens ist ein Fehler (R-7.16). Tests: Kapitel 7, `n93` bis `n95`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-7.13, R-7.14, R-7.20. Ursache: `Program.cres:2689` (`methodsWith`) mischt statische und Instanzmethoden, `classFindings` (3132) überspringt statische bei allen Prüfungen.
- Programm:
```
abstract class A { public: abstract i32 f(i32 x); }
class B : A { public: static i32 f(i32 x) { return 2; } }
i32 main(string[] args) { A a = new B(); print(a.f(1).toString()); return 0; }
```
- Erwartet: `B` erfüllt `f` nicht (Fehler R-7.14).
- Beobachtet: angenommen, `2`: Der dynamische Aufruf landet in der statischen Methode. Auch `virtual i32 f` ohne `override` und Mixin-Anforderungen.

<a id="pb-062"></a>
#### PB-062 Doppelte Namen von Parametern, Typ-Parametern und Enum-Daten

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Parameter einer Methode, Typ-Parameter einer Deklaration und Daten einer Enum-Variante heißen verschieden (R-7.1, R-7.23, R-4.25). Tests: Kapitel 7, `n96` bis `n99`; Kapitel 4, `n110`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Prüferfehler (beide) und Lücke in der Spezifikation
- Regel/Stelle: Für Lambdas verbietet R-8.17 doppelte Parameternamen, für Methoden, Konstruktoren, Typ-Parameter und die Daten einer Enum-Variante sagt keine Regel etwas.
- Programm:
```
class A { public: static i32 f(i32 a, i32 a) { return a; } }
class B<T, T> { public: i32 n = 1; }
enum E { X(i32 a, i32 a), Y }
i32 main(string[] args) { B<i32, string> b = new B<i32, string>(); print(A::f(1, 2).toString()); return 0; }
```
- Erwartet: drei Fehler.
- Beobachtet: angenommen; bei Methoden und Konstruktoren gilt still der letzte Parameter (`2`).

<a id="pb-063"></a>
#### PB-063 Import-Zyklen zwischen Mixins: Absturz oder Endlosschleife des Compilers

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Importe von Mixins im Kreis sind ein Fehler, auch mit wachsenden Typargumenten (R-7.12). Tests: Kapitel 7, `n100`, `n101`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Prüferfehler (beide) und Lücke in der Spezifikation
- Regel/Stelle: R-7.12 verbietet Zyklen nur bei der Vererbung von Klassen. Ursache: `Program.cres:2407` (`mixinIncludes`) hat keinen Zyklenschutz, `supertypes` (2434) wächst unbegrenzt.
- Programm:
```
mixin Z { i32 z(); }
mixin A { import B; i32 a() { return 1; } }
mixin B { import A; i32 b() { return 2; } }
class H<X : Z> { public: X? x = null; }
class D<T : A> { public: H<T>? h = null; }
class C { import A; }
i32 main(string[] args) { D<C> d = new D<C>(); print("ok"); return 0; }
```
- Erwartet: eine Meldung am Zyklus.
- Beobachtet: `cresc` stirbt mit Stapelüberlauf (0xC00000FD), `crescc` mit `StackOverflowError`. Ohne die Schranke `X : Z` wird der Zyklus still angenommen. `mixin A<T> { import A<T[]>; … }` lässt beide endlos laufen, auch im Sprachserver.
- Vorschlag: R-7.12 um Mixin-Importe ergänzen (auch mit wachsenden Typargumenten) und vor allen anderen Prüfungen melden.

<a id="pb-064"></a>
#### PB-064 Keine Klasse kann von `Map<i64, V>` oder `SortedMap<i64, V>` erben: „The requirement at of Iterable is not satisfied“

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Die Anforderung `at` von `Iterable` erfüllt die Methode mit den passenden Typargumenten (PB-052), auch neben `at(K)`. Tests: Kapitel 13, `a22`, Laufzeit `l200`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Implementierungsfehler (falsche Ablehnung, beide Prüfer gleich); allgemein bei generischen Klassen, deren Überladungen nach dem Einsetzen gleich werden
- Regel/Stelle: R-7.20 (die Anforderung ist geerbt erfüllt: `Iterable`-`at(i64 cursor)` steht in `Map`), R-13.17 (Absatz zu den zwei Methoden `at`); Ursache: Prüfung der Anforderungen in `Program.cres:3387–3399` bzw. `cresc/crates/cres-sema/src/defs.rs:2341` über `methodsOf`, das von zwei gleichen Fassungen nur die eigene behält.
- Programm:
```
using cres.collections.Map;
class M : Map<i64, string> { public: constructor() : base() { } }
i32 main(string[] args) { return 0; }
```
- Erwartet: angenommen (wie `Map<string, V>`, `Map<i32, V>` und `class M<K : Hashable & Equatable<K>, V> : Map<K, V>` mit `new M<i64, string>()`)
- Beobachtet: beide Prüfer „[R-7.20] The requirement at of Iterable is not satisfied“, gemeldet an der Spalte 0 der Klasse. Dasselbe mit einer eigenen Klasse `G<K> { import It<i64>; ref mut i64 at(K k) mut …; string at(i64 c) … }` und `class H : G<i64>`.

<a id="pb-065"></a>
#### PB-065 Ableitung der Typargumente lässt `shared`/`weak` fallen: `Vectors`, `Random.shuffle`, `Maps::from`, `toMap`, `toSortedMap` gehen nicht mit `shared`-Elementen

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** `shared` und `weak` gehören zum abgeleiteten Typ, wo sie in einem Teil des Argumenttyps stehen und wo der Parameter den Wert übernimmt (R-7.28). Tests: Kapitel 7, Laufzeit `l38`, `n119`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: falsche Ablehnung (beide Prüfer)
- Regel/Stelle: R-4.42/R-4.44/R-7.28 (Typ-Parameter steht für einen beliebigen Typ, abgeleitet aus dem Argument), R-13.25 („`shuffle` funktioniert damit für jeden Elementtyp“), R-13.27 („die Methoden funktionieren für jeden Elementtyp“), R-13.17 (`Maps::from`: „Die Typargumente folgen aus dem Argument“), R-13.112 (`toMap(key, value)` liefert `Map<K, V>`). Ursache: `Checker.cres:7970–7977` (`unify`: `i64 arg = types.unformed(arg0);` … `map.vals.push(arg)`), ebenso `cresc/crates/cres-sema/src/body.rs:6295` (`let arg = arg.unformed();`): Aus `shared P[]` wird `T = P`, danach passt das Argument selbst nicht mehr. Bei einem äußeren `shared T` ist das Weglassen richtig, bei einem Teil (Element, Typargument, Tupelelement) nicht.
- Programm:
```
class P { public: i64 n = 1; }
i32 main(string[] args) {
    shared P[] v = [new P(), new P()];
    cres.collections.Vectors::reverse(mut v);                                   // [R-4.31] shared P[] is incompatible with P[]
    cres.collections.Map<i64, shared P> m = v.seq().toMap((shared P p) => p.n, (shared P p) => p);
    return 0;                                                                   // [R-4.31] (i64, shared P)[] is incompatible with (i64, P)[] und zwei Folgefehler
}
```
- Erwartet: angenommen mit `T = shared P` bzw. `V = shared P`
- Beobachtet: beide Prüfer lehnen ab; ebenso `Vectors::retain`, `findIndex`, `any` (mit `(shared P x)` und mit `(P x)`), `Random.shuffle`, `Maps::from((string, shared P)[])`, jede eigene Methode `f<T>(T[] v)`, `f<K, V>(Map<K, V> m)`, `f<A, B>((A, B) t)` und `weak P[]`. Ausschreiben kann man Typargumente nicht (R-7.28), es gibt also keinen Ausweg. `groupBy` (mit anderem Schlüssel), `partition`, `sortedBy`, `v.seq().sorted()` der Ketten gehen; `v.seq().map((shared P p) => p).sorted().toVector()` dagegen nicht (`[R-4.31] shared P[] is incompatible with P[]`).
- Systematisch (18 Operationen × 4 Quellen über `shared P[]`): `sorted`, `sortedBy` hinter `map`, `concat` oder `flatMap` werden abgelehnt (direkt nach `seq()` angenommen), `toSet`, `toSortedSet` und `distinct` immer (siehe PB-206), mit derselben Meldung „shared P[] is incompatible with P[]“ an der Quelle statt an der Stufe. `toVector`, `partition`, `reversed`, `chunked`, `windowed`, `groupBy`, `first`, `minBy`, `find`, `enumerate` gehen überall.

<a id="pb-066"></a>
#### PB-066 `for` und Ketten über einen Typ-Parameter mit der Schranke `Iterable` werden abgelehnt

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** `for` und Ketten laufen auch über einen Wert, dessen Typ ein Typ-Parameter mit der Schranke `Iterable<T, C>` ist, mit `mut` über einen mit `MutIterable<T, C>` (R-8.23, R-13.10). Test: Kapitel 13, Laufzeit `l201`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: falsche Ablehnung / Widerspruch zwischen den Regeln
- Regel/Stelle: R-13.10 („`for (T x : c) S` mit `c` vom Typ `Iterable<T, C>` bedeutet …“), R-13.109 („Quelle ist alles, was `for` ohne `mut` durchlaufen kann“); R-8.23 spricht dagegen von „jede Klasse, die das Bibliotheks-Mixin `Iterable<T>` importiert“ (und nennt nur ein Typargument). Ursache: `Checker.cres:4469–4488` (`elementType`): nur `TK::Named`, keine Typ-Parameter mit ihren Schranken.
- Programm: (mit `static i64 sum(Iterable<i64, i64> c)` statt des Typ-Parameters angenommen, Ergebnis `12`; `c.seq().sum()` verhält sich ebenso)
```
class R { public: import Iterable<i64, i64>; i64 v = 4; i64 begin() { return 0; } bool done(i64 c) { return c >= 3; } i64 next(i64 c) { return c + 1; } ref i64 at(i64 c) { return v; } }
class S { public: static i64 sum<C : Iterable<i64, i64>>(C c) { i64 s = 0; for (i64 x : c) { s += x; } return s; } }
i32 main(string[] args) { print(S::sum(new R()).toString()); return 0; }
```
- Erwartet: alle drei angenommen: `begin`, `done`, `next`, `at`, `any`, `fold` lassen sich an `C c` rufen.
- Beobachtet: beide Prüfer lehnen `a` und `b` ab; der Parameter vom Mixin-Typ selbst geht (Ausgabe 5 bzw. 10).

<a id="pb-067"></a>
#### PB-067 Überladung nach dem Ergebnistyp eines Lambdas wird als mehrdeutig abgelehnt

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Ein Lambda passt nur zu einem Funktionstyp, in dessen Rückgabetyp sich sein Ergebnis umwandeln lässt (R-7.17, R-10.18). Tests: Kapitel 7, Laufzeit `l36`, `n115` bis `n117`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüfer zu streng
- Regel/Stelle: R-7.17, R-10.14, R-10.18
- Programm:
```
class U { public: static void f(Func<i32> g) { print("1"); } static void f(Func<string> g) { print("2"); } }
i32 main(string[] args) { U::f(() => "a"); return 0; }
```
- Erwartet: `2`; nur `Func<string>` passt.
- Beobachtet: `[R-7.17] The call to f is ambiguous`. Auch ein Block ohne Wert unterscheidet `Func<string>` und `Func<void>` nicht.
- Frage: Soll das Ergebnis eines Lambdas beim Überladen zählen? Dann in R-7.17 aufnehmen, sonst dort ausdrücklich ausschließen.

<a id="pb-068"></a>
#### PB-068 R-7.17: „Besitzform nach Kapitel 5 erfüllbar“ wird beim Überladen nicht beachtet

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Eine Variante, deren `mut`, `own`, `shared` oder `weak` das Argument nicht erfüllen kann, scheidet aus, solange eine andere bleibt (R-7.17). Tests: Kapitel 7, Laufzeit `l37`, `n118`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-7.17 (Rang 0)
- Programm:
```
class U { public: static void f(mut i32 x) { print("1"); } static void f(i64 x) { print("2"); } }
i32 main(string[] args) { U::f(7); return 0; }
```
- Erwartet: `2`; `mut i32` ist mit dem Wert `7` nicht erfüllbar.
- Beobachtet: `f(mut i32)` wird gewählt und danach mit R-5.9 abgelehnt. Ebenso `f(mut Base)`/`f(Sub)` mit `f(mut k)` und `f(Base)`/`f(own Sub)` mit einem nur geliehenen Argument.

<a id="pb-069"></a>
#### PB-069 `own`-Lambda direkt als Argument eines Parameters vom Typ `R` wird nicht abgeleitet, als Teil eines größeren Ausdrucks schon

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Ist der Parameter selbst vom Typ-Parameter, ist sein Typargument der ganze Funktionstyp des Lambdas (R-7.28, R-10.4). Test: Kapitel 7, Laufzeit `l39`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Lücke / Ungenauigkeit (beide Prüfer gleich)
- Regel/Stelle: R-10.4 („Steht ein Lambda ohne erwarteten Funktionstyp, etwa in `var f = own (i32 x) => x + 1;`, bekommt es den Typ `Func<…>`“) gegen R-7.28 („Ein als Argument übergebenes Lambda trägt seine Parametertypen bei …“; was bei einem Parameter gilt, dessen Typ der Typ-Parameter selbst ist, steht nirgends). Ursache: `argShape` (`Checker.cres`:7065) gibt einem Lambda nur seine Parametertypen mit, keinen Typ.
- Programm:
```
class T { public: static own R id<R>(own R a) { return a; } }
i32 main(string[] args) {
    var f = T::id(own (i32 b) => b + 1);
    print(f(1).toString());
    return 0;
}
```
- Erwartet: `R` ist `Func<i32, i32>`.
- Beobachtet: „[R-4.44] The type arguments for id cannot be inferred“, auch mit Klammern um das Lambda. Angenommen werden dagegen `T::id(c ? own (i32 b) => b + 1 : own (i32 b) => b)`, `T::id([own (i32 b) => b + 1])`, `T::id((own (i32 b) => b + 1, 1))` und der Umweg über eine Variable.

<a id="pb-070"></a>
#### PB-070 Feld mit dem Namen einer Mixin-Methode

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Ein Feld darf nicht wie eine geerbte oder importierte Methode heißen (R-7.1). Tests: Kapitel 7, `n102`, `n103`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-7.1 (Felder und Methoden einer Klasse heißen verschieden). Methoden aus Mixins werden dabei nicht betrachtet.
- Programm:
```
mixin M { i32 run(i32 x) { return 1; } }
class C { import M; public: Func<i32, i32> run = own (i32 x) => 7; }
i32 main(string[] args) { print(new C().run(3).toString()); return 0; }
```
- Erwartet: R-7.1.
- Beobachtet: angenommen, `1`; das Feld ist über `c.run(…)` nicht erreichbar.

<a id="pb-071"></a>
#### PB-071 Doppelte Methoden in einem Mixin werden nicht gemeldet

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Die Regeln zu gleichen Parameterlisten gelten auch unter den Methoden und Anforderungen eines Mixins (R-7.16). Tests: Kapitel 7, `n104`, `n105`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüferfehler (beide)
- Regel/Stelle: R-7.16. Ursache: `Program.cres:3108` (`mixinFindings`) prüft doppelte Signaturen nur bei Klassen.
- Programm:
```
mixin M { i32 f(i32 a) { return 1; } i32 f(i32 b) { return 2; } }
class C { import M; }
i32 main(string[] args) { print(new C().f(1).toString()); return 0; }
```
- Erwartet: R-7.16 („declared more than once“) wie in einer Klasse.
- Beobachtet: angenommen, die erste gilt. Auch Methoden, die sich nur im Ergebnistyp oder nur in der Besitzform unterscheiden, und eine Anforderung neben einem Rumpf gleicher Signatur.

### A8 Übertragbarkeit zwischen Threads

<a id="pb-072"></a>
#### PB-072 `Map<K, V>` und `Set<T>` gelten immer als übertragbar, auch mit `shared`-, `weak`- und Funktionswerten

- **Stand 23.12.2026: behoben, eingecheckt als d615ec2.** Die Typargumente von `Map` und `Set` zählen in beiden Prüfern wie Feldtypen. R-16.7 ergänzt, Aussage R-16.7/e, Entwurfsentscheidungen §24m. Tests: ch16 `a06_transferable_collections`, `n31` bis `n34`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Implementierungsfehler
- Regel/Stelle: R-16.7 (Klassentyp: „bei generischen Klassen mit eingesetzten Typargumenten“), R-16.9, R-16.10, R-16.14.
  Ursache: `Map`/`Set` sind eingebaut und haben in `cresc/std/cres/collections/Map.cres:15,41` kein einziges Feld;
  `ownFieldsTransferable`/`fieldsTransferable` (`cres-compiler/front/src/compiler/sema/Program.cres`, um 2325–2385, und
  `cresc/crates/cres-sema/src/defs.rs` um 1415–1580) prüfen nur Felder, die Typargumente eines feldlosen eingebauten Typs also nie.
- Programm:
```
using cres.sync.Thread;
using cres.collections.Map;
class S { public: i64 n = 2; destructor() { print("~S"); } }
class U { public:
    static i64 spin(shared S s, i64 times) {
        i64 sum = 0;
        for (i64 i = 0; i < times; i++) { shared S c = s; sum += c.n; }
        return sum;
    }
}
i32 main(string[] args) {
    shared S s = new S();
    Map<string, shared S> v = new Map<string, shared S>();
    v.put("a", s);
    Thread t = Thread::spawn(own () => {
        shared S? x = v.get("a");
        if (x != null) { print(U::spin(x, 3000000).toString()); }
    });
    i64 r = U::spin(s, 3000000);
    t.join();
    print("main " + r.toString());
    return 0;
}
```
- Erwartet: Ablehnung mit R-16.9 wie bei `Deque<shared S>`, `SortedMap<string, shared S>` und `shared S[]`.
- Beobachtet: cresc und crescc nehmen an. Nativ läuft der Destruktor `~S` VOR der Benutzung (Datenrennen am Zähler), mit ASan
  `heap-use-after-free` in `rt_check_lock`. Ebenso angenommen: `Channel<Map<string, shared S>>`, `Mutex<Map<string, shared S>>`,
  `T : Transferable` mit `Map<string, shared S>`, `Map<string, Func<i64>>`, `Map<string, weak S>`, eine Klasse mit einem Feld
  `Map<string, shared S>` und ein solches Feld in einer Unterklasse von `Exception` (R-16.10).
  Ebenso in einem Bereich (R-16.12): Vier Threads, die `v` leihen und `v.get("a")` benutzen, ergeben nativ `~S` vor „end“, einmal `~S` doppelt, und mit ASan `heap-use-after-free`, während ein geliehenes Objekt mit `shared`-Feld richtig abgelehnt wird.
  Auch `Cache<shared S>` mit einem Feld `Map<string, V>`, `Map<string, own Map<string, shared S>>` und `Map<string, Func<void>>` über einen Kanal gehen durch. Im letzten Fall ändern zwei Threads dasselbe
  geteilte Objekt je 300.000-mal; im ASan-Bau kommen 386.970 und 398.571 statt 600.000 heraus. `Entry<K, V>`, `Deque`, `SortedMap`, `PriorityQueue` werden richtig geprüft.
- Vorschlag: Typargumente eingebauter Sammlungen ohne Felder wie Feldtypen prüfen (oder in `Map.cres` Scheinfelder `K[]`, `V[]` angeben).

<a id="pb-073"></a>
#### PB-073 Rückrufe von C dürfen auf einem anderen Cres-Thread laufen, ihre erfassten Werte müssen aber nicht übertragbar sein: Datenrennen und Speicherfehler

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Umgesetzt wie entschieden: Ein Rückruf und sein `release` laufen nur auf dem Thread, der den Rückruf übergeben hat; sonst endet das Programm sofort mit `NativeError` (V-15.18, R-15.27). Alle drei Laufzeiten merken sich dazu den Thread beim Übergeben. Tests: Kapitel 15, Laufzeit `l44` bis `l47`.
- Schwere: **schwer** · Betrifft: Regel, Prüfer
- Art: Lücke in der Spezifikation, von den Prüfern so übernommen
- Regel/Stelle: R-15.26 („C darf die Funktion aufrufen, auch in späteren Aufrufen von `extern`-Methoden“), R-15.27/V-15.18 („auf einem Thread …, der gerade
  in einem Aufruf einer `extern`-Methode steht“ – irgendeinem Thread, nicht dem, der den Rückruf übergeben hat), R-15.16 (C hält alle
  Bedingungen ein) gegen R-12.6, R-12.12 und R-16.7/R-16.9 (an andere Threads gehen nur Werte übertragbarer Typen).
- Programm 1 (`cb_concurrent_same_closure`; C: `d_store` merkt sich f, `d_fire_n(n)` ruft es n-mal):
```
class S { public: i64 n = 0; string t = ""; }
class U { public: static void store(shared S s) { C::d_store(own (i64 x) => { s.n += 1; s.t = "v" + x.toString(); return s.n; }); } }
i32 main(string[] args) {
    shared S s = new S();
    U::store(s);
    Thread t = Thread::spawn(own () => { discard C::d_fire_n(200000); });
    discard C::d_fire_n(200000);
    t.join();
    print(s.n.toString());
    C::d_release();
    return 0;
}
```
- Programm 2: geliehener Rückruf `(i64 x) => { n += 1; return n; }`; während der
  Aufruf auf main läuft, ruft ihn ein zweiter Cres-Thread innerhalb seines eigenen `extern`-Aufrufs (Muster „Arbeitsschleife“ einer C-Bibliothek).
- Erwartet: Ablehnung (Erfasstes nicht übertragbar, R-16.9) oder `NativeError` auf dem falschen Thread; nach R-12.6 jedenfalls kein undefiniertes Verhalten.
- Beobachtet: cresc und crescc nehmen an. Programm 1 nativ in 6 von 6 Läufen Absturz (0xC0000005), ASan „attempting double-free“ in `rt_drop_slow`;
  mit nur gelesenem `shared` läuft `~S` vor der letzten Benutzung, ASan `heap-use-after-free`. `release` auf einem anderen Thread führt dort den Destruktor
  aus (alle Umsetzungen). Programm 2 nativ: verlorene Additionen (z. B. 3 609 290 statt 4 000 000), mit `v.push(x)` Heap-Fehler 0xC0000374 in 4 von 8 Läufen.
  Die Interpreter sind nur durch ihre globale Sperre richtig.
- Vorschlag: `own Func`-Argumente einer `extern`-Methode wie Thread-Funktionen prüfen (nur Übertragbares erfasst) und verbieten, dass zwei Threads
  zugleich rufen; oder in R-15.27 „auf dem Thread, der den Rückruf übergeben hat“ verlangen und zur Laufzeit prüfen (`RtCb` merkt sich den Thread).
- Programm `cb_concurrent_same_closure`, vollständig:
```
//-- src/main.cres
using cres.sync.Thread;
extern("demo") class C { public: static void d_store(own Func<i64, i64> f); static i64 d_fire_n(i64 n); static void d_release(); }
class S { public: i64 n = 0; string t = ""; }
class U { public: static void store(shared S s) { C::d_store(own (i64 x) => { s.n += 1; s.t = "v" + x.toString(); return s.n; }); } }
i32 main(string[] args) {
    shared S s = new S();
    U::store(s);
    Thread t = Thread::spawn(own () => { discard C::d_fire_n(200000); });
    discard C::d_fire_n(200000);
    t.join();
    print(s.n.toString());
    C::d_release();
    return 0;
}
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
typedef int64_t (*fn64)(void*, int64_t);
typedef void (*relfn)(void*);
static fn64 g_f = NULL;
static void* g_ctx = NULL;
static relfn g_rel = NULL;
void d_store(fn64 f, void* c, relfn r) { g_f = f; g_ctx = c; g_rel = r; }
int64_t d_fire_n(int64_t n) { int64_t s = 0; for (int64_t i = 0; i < n; i++) s += g_f(g_ctx, i); return s; }
void d_release(void) { g_rel(g_ctx); }
```
- Vollständiges Programm:
```
//-- src/main.cres
using cres.sync.Thread;
extern("demo") class C { public: static i64 d_share_call(Func<i64, i64> f, i64 n); static i64 d_share_help(i64 n); }
i32 main(string[] args) {
    Thread t = Thread::spawn(own () => { discard C::d_share_help(2000000); });
    i64 n = 0;
    discard C::d_share_call((i64 x) => { n += 1; return n; }, 2000000);
    t.join();
    print(n.toString());
    return 0;
}
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
typedef int64_t (*fn64)(void*, int64_t);
void d_sleep(int64_t ms) { Sleep((DWORD)ms); }
static volatile fn64 g_sf = NULL;
static void* volatile g_sc = NULL;
static volatile long g_done = 0;
int64_t d_share_call(fn64 f, void* c, int64_t n) {
    g_done = 0; g_sc = c; g_sf = f;
    int64_t s = 0;
    for (int64_t i = 0; i < n; i++) s += f(c, i);
    while (!g_done) d_sleep(1);
    return s;
}
int64_t d_share_help(int64_t n) {
    while (!g_sf) d_sleep(1);
    fn64 f = g_sf; void* c = g_sc; int64_t s = 0;
    for (int64_t i = 0; i < n; i++) s += f(c, i);
    g_sf = NULL; g_done = 1;
    return s;
}
```

<a id="pb-074"></a>
#### PB-074 Eine generische Unterklasse macht ihre Basisklasse immer unübertragbar; auch Mixin-Typen mit generischen Importeuren der Standardbibliothek (`Iterable<i64, i64>`)

- **Stand 24.12.2026: behoben, eingecheckt als a74b18ed.** Eine generische Unterklasse macht ihre Basisklasse nur noch unübertragbar, wenn eines ihrer eigenen Felder es ist; ein Typ-Parameter ohne `Transferable` gilt dabei als nicht übertragbar (R-16.7). Die Meldung nennt die Klasse (R-16.9). Tests: Kapitel 16, `a07`, `n36`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Ungenauigkeit
- Regel/Stelle: R-16.7 („keiner Unterklasse im Programm … bei generischen Klassen mit eingesetzten Typargumenten“; „die Meldung nach R-7.26 nennt sie“) – welche Typargumente für eine nur als
  Unterklasse bekannte generische Klasse gelten, steht nicht da.
- Programm:
```
class Base { public: i64 k = 1; virtual void f() { print("base"); } }
class Sub<T> : Base { public: T v; constructor(own T v) { this.v = v; } override void f() { print("sub"); } }
i32 main(string[] args) { Base b = new Sub<i64>(3); Thread t = Thread::spawn(own () => { b.f(); }); t.join(); return 0; }
```
- Beobachtet: beide Prüfer R-16.9 „b has type Base, which cannot be transferred to another thread“, obwohl im Programm nur `Sub<i64>` vorkommt. Die Ablehnung ist die sichere Lesart; die Meldung nennt aber
  weder `Sub` noch den Grund (bei Mixin-Typen und R-7.26 wird die Klasse genannt). Folge: Ein Paket, das irgendwo eine generische Unterklasse einführt, macht eine fremde Klasse im ganzen Programm unübertragbar.
- Vorschlag: in R-16.7 ergänzen („ein Typ-Parameter ohne `Transferable` gilt dabei als nicht übertragbar“) und die blockierende Klasse in der Meldung zu R-16.9 nennen.
- Vollständiges Programm:
```
using cres.sync.Thread;
class Base { public: i64 k = 1; virtual void f() { print("base"); } }
class Sub<T> : Base { public: T v; constructor(own T v) { this.v = v; } override void f() { print("sub"); } }
i32 main(string[] args) {
    Base b = new Sub<i64>(3);
    Thread t = Thread::spawn(own () => { b.f(); });
    t.join();
    return 0;
}
```

### A9 Ketten

<a id="pb-075"></a>
#### PB-075 `chunked`/`windowed` rufen eine eigene Methode oder Variable namens `fail` statt des Programmfehlers

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** `chunked(n)` und `windowed(n)` rufen das eingebaute `fail` über den Hilfsnamen `$fail`; eine eigene Methode `fail` der Klasse zählt nicht mehr. Test l239.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (Namenshygiene der Umschreibung, alle Umsetzungen gleich)
- Regel/Stelle: R-13.119 („ein Wert unter 1 ist ein Programmfehler vor dem ersten Element“, wie R-13.61); Ursache: `Desugar.cres:3135–3141` (`belowOne`: `call.add(name("fail"))`), Zwilling `desugar.rs:3134–3144` – der eingebaute Aufruf wird als einfacher Name erzeugt und im Gültigkeitsbereich des Programms aufgelöst. Bibliotheksklassen werden dagegen voll ausgeschrieben (`cres.collections.Vectors::…`), dort gibt es das Problem nicht (geprüft mit eigenen Klassen `Vectors`, `Sets`, `Maps`).
- Programm:
```
class S { public:
    static void fail(string m) { print("eigenes fail: " + m); }
    static i64 f(i64[] v, i64 n) { return v.seq().chunked(n).count(); } }
i32 main(string[] args) { print(S::f([1, 2, 3], 0).toString()); return 0; }
```
- Erwartet: Programmende mit „FailError: chunked: size must be at least 1“ (Exit 2)
- Beobachtet: alle Umsetzungen geben „eigenes fail: chunked: size must be at least 1“ und `0` aus, Exit 0. Mit einer Methode `fail(i64 code)` oder `bool fail(string)` in der Klasse wird jede Verwendung von `chunked`/`windowed` abgelehnt ([R-4.22] „string is incompatible with i64“ bzw. [R-10.14] „The function of forEach must not return a value …“), ebenso bei einer lokalen Variablen `i64 fail = 2;` ([R-10.17] „i64 is not a function“).
- Vorschlag/Frage: eine reservierte Form erzeugen, die die Prüfung unabhängig vom Gültigkeitsbereich als eingebautes `fail` auflöst.

<a id="pb-076"></a>
#### PB-076 Der Parameter des Lambdas von `flatMap` darf sichtbare Variablen verdecken, zwei gleichnamige Parameter werden angenommen

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Beide Prüfer melden R-8.17 auch für den umbenannten Parameter von `flatMap` (verdeckte Variable, Methodenparameter, inneres `flatMap`, zweimal derselbe Name). Tests n149 bis n152, gültige Nachbarform l246.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfungen gleich)
- Regel/Stelle: R-8.17 (`Cres Statements and Expressions.de.md`:78); Ursache: Die Umschreibung benennt den Parameter vor der Prüfung in `name$N` um, `Desugar.cres:1911–1922` (`renameParam`), Zwilling `desugar.rs:2097–2112` (`HideParam`). Danach sieht die Prüfung den doppelten Namen nicht mehr.
- Programm:
```
i32 main(string[] args) {
    i64[] v = [1, 2]; i64 x = 5;
    print(v.seq().flatMap((i64 x) => [x]).count().toString());                        // angenommen: 2
    print(v.seq().enumerate().flatMap((i64 a, i64 a) => [a]).map((i64 q) => q.toString()).join(","));   // angenommen: 0,1
    return 0;
}
```
- Erwartet: Fehler [R-8.17] „x shadows a visible variable“ wie bei `map`, `filter`, `groupBy`, `fold`, `forEach`, bei Stufen nach `concat` und rechts von `zip` und wie bei `Iter::flatMap` (alle geprüft: abgelehnt).
- Beobachtet: `flatMap` angenommen in cresc und crescc (auch bei Verdecken eines Methodenparameters, der Quelle selbst `v.seq().flatMap((i64 v) => [v])` und im inneren `flatMap` eines `flatMap`); bei `(i64 a, i64 a)` gilt im Rumpf der erste Parameter, der zweite ist unerreichbar.
- Vorschlag/Frage: Verdecken vor dem Umbenennen prüfen (oder der Prüfung den sichtbaren Namen mitgeben: der Hilfsname `name$N` trägt ihn schon).

<a id="pb-077"></a>
#### PB-077 `concat` nach `mapNotNull` (und umgekehrt) wird abgelehnt, weil der Elementtyp als `U?` gilt

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Der Teil aus `mapNotNull` kommt vor `concat` (links und rechts) in eine Hilfsvariable ohne `?`. Test l240.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: falsche Ablehnung (beide Prüfer)
- Regel/Stelle: R-13.111 (`mapNotNull(Func<T, U?> f)` „wie `map`, lässt `null`-Ergebnisse weg“ → Elemente vom Typ `U`), R-13.114 (gleicher Elementtyp)
- Programm:
```
class S { public: static string? o(string x) { if (x == "") { return null; } return x; } }
i32 main(string[] args) {
    string[] v = ["a", "", "b"]; string[] w = ["c"];
    print(v.seq().mapNotNull((string x) => S::o(x)).concat(w.seq()).join(","));
    return 0;
}
```
- Erwartet: angenommen, `a,b,c`
- Beobachtet: `[R-13.114] concat needs the same element type in both parts, not string? and string`. Mit `toVector()` statt `concat` entsteht richtig ein `string[]`; nach einer sammelnden Stufe (`sorted()`, `sortedBy(…)`) gilt der Typ dagegen als `string`, dann scheitert umgekehrt `concat(… mapNotNull …)`.
- Vorschlag/Frage: Elementtyp nach `mapNotNull` ohne `?` vergleichen.

<a id="pb-078"></a>
#### PB-078 Erfasste Variable in einer Stufe verschieben: angenommen am Anfang einer Anweisung, abgelehnt innerhalb eines Ausdrucks

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Ein eingesetztes Lambda behält seine Grenze (Blockende `0:1`): Bewegt es eine Variable von außen, melden beide Prüfer R-10.7 wie bei jedem normalen Lambda. Tests n158 bis n160, gültige Nachbarform l247.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: falsche Annahme (beide Prüfer) bzw. Widerspruch
- Regel/Stelle: R-10.7 (ein gewöhnliches Lambda leiht seine Erfassungen und kann sie nicht verschieben), R-13.110 („Ein normales Lambda mit Ausdrucksrumpf wird in die Schleife eingesetzt“ – das ist eine Umsetzung, keine Lockerung von R-10.7)
- Programm: (angenommen; mit `print((a.seq().map((i64 x) => S::take(q)).first() ?? 0).toString());` statt der letzten beiden Anweisungen abgelehnt: „[R-10.7] A regular lambda borrows q and cannot move it“)
```
class P { public: i64 n; constructor(i64 n) { this.n = n; } }
class S { public: static i64 take(own P p) { return p.n; } }
i32 main(string[] args) {
    i64[] a = [1, 2];
    P q = new P(7);
    i64? r = a.seq().map((i64 x) => S::take(q)).first();
    print((r ?? 0).toString());
    return 0;
}
```
- Erwartet: beide Male derselbe Fehler R-10.7
- Beobachtet: die erste Form nehmen beide Prüfer an und alle Umsetzungen führen sie aus (Ausgabe `7`; mit einem Destruktor in `P` erscheint vorher `~7`); steht dieselbe Kette in einem Argument oder hat das Lambda einen Blockrumpf, wird sie mit R-10.7 abgelehnt; mit `sum()`/`any` am Anfang der Anweisung mit der fremden Begründung `[R-5.3, R-5.16] q was moved`. Speicherfehler folgen daraus nicht (die Flussanalyse der Schleife prüft mit).
- Vorschlag/Frage: R-10.7 auch auf eingesetzte Rümpfe anwenden (oder in R-13.110 festhalten, dass eingesetzte Rümpfe zur Umgebung gehören – dann in jeder Stellung).

<a id="pb-079"></a>
#### PB-079 Kette hinter `?.` wird abgelehnt, mit einer Meldung, die nicht zutrifft

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Eine Kette mit Endoperation hinter `?.` hat den Typ `R?`; bei `null` entfällt der Rest samt Argumenten. Als Quelle von `for`, `zip` oder `concat` und als Wert bleibt sie ein Fehler (R-13.109). Tests l250, n167 bis n169.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: falsche Ablehnung bzw. Lücke
- Regel/Stelle: R-6.16 („der Rest der Kette wird übersprungen, einschließlich der Argumente“), R-6.17 („Hat die Kette ohne `?.` den Typ `R`, hat sie mit `?.` den Typ `R?`“), R-13.109 (Quelle ist alles, was `for` durchlaufen kann; über `?.` steht dort nichts)
- Programm:
```
i32 main(string[] args) {
    string? s = "a,b";
    i64? q = s?.split(",").seq().count();
    print(q == null ? "null" : q.toString());
    return 0;
}
```
- Erwartet: `2` (`s?.split(",").length` geht und liefert `i64?`); wenn Ketten hinter `?.` nicht erlaubt sein sollen, eine passende Meldung und eine Regel
- Beobachtet: beide Prüfer: `[R-13.109] A chain is not a value: seq() must be followed by stages and a terminal operation, or be the source of for` – obwohl eine Endoperation folgt.
- Vorschlag/Frage: entscheiden, ob `x?.quelle.seq()…` den Typ `R?` hat; sonst R-13.109 ergänzen und Meldung anpassen.

<a id="pb-080"></a>
#### PB-080 Quelle unter einem Zwischenwert (`f().v.seq()`): mit `map`/`filter` angenommen, mit `take`, `sorted`, `reversed`, `zip`, `concat` abgelehnt

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Quelle ist nun jeder Ort und jedes Ergebnis, auch unter einem Zwischenwert oder einer Auswahl: Gebunden wird zuerst die Wurzel des Pfads, dann der Ort. Tests l248, l249, l251, n170.
- **Hinweis 23.12.2026:** offen. Derselbe Fehler trifft einen Ort unter einer Auswahl: `(c ? h : k).view().seq()` und `(c ? h : k).v.seq()` in `concat` und `zip`, `map((c ? h : k).f)`. Weg zur Behebung: zuerst die Wurzel des Pfads binden (`var` für einen Zwischenwert, `ref` für eine Auswahl), dann den Ort darunter mit `ref`. `combos.py --loans` und `--locks` lassen diese Fälle bis dahin aus (`ln_excluded`, `lk_cases`). Ebenso ein Feld unter einem Ergebnis `ref T` vor einer sammelnden Stufe (`this.view().v.seq().sortedBy(…)`: „Cannot move out of a field“); `--returns` lässt es aus (`rt_excluded`).
- Schwere: **mittel** · Betrifft: Prüfer
- Art: falsche Ablehnung (beide Prüfungen gleich), unpassende Meldung
- Regel/Stelle: R-13.109 („Quelle ist alles, was `for` ohne `mut` durchlaufen kann“, :1334), R-13.114/R-13.117 („auch ein Zwischenwert“); Ursache: Muss die Umschreibung die Quelle vor der Schleife binden (`Desugar.cres:1674–1693` `makeLoop`, `finishGeneral`, `bindSource`; Zwillinge in `desugar.rs`), nimmt sie `var $seqs = <Quelle>`, bis die Prüfung mit dem Signal `b` einen Ort meldet; `Checker.cres:3829–3835` meldet ihn nur für `ref`-Aufrufe und für Felder/Elemente *ohne* Aufruf im Pfad (`callFreePlace`); für ein Feld, ein Element oder ein `ref`-Ergebnis unter einem Zwischenwert ist das ein Verschieben aus einem Ort.
- Programm:
```
class O { public: i64[] v = [3, 1, 2]; ref i64[] r() { return this.v; } static O mk() { return new O(); } }
i32 main(string[] args) {
    for (i64 x : O::mk().v) { print(x.toString()); }                    // angenommen
    print(O::mk().v.seq().map((i64 x) => x * 2).sum().toString());      // angenommen: 12
    print(O::mk().v.seq().take(2).sum().toString());                    // [R-5.3, V-3] Cannot move out of a field (use replace, take, or copy)
    print(O::mk().r().seq().take(2).sum().toString());                  // [R-5.17] ref requires a location (variable, field, or element), not a temporary value
    return 0;
}
```
- Erwartet: alle vier angenommen (4 für die letzten beiden) oder alle nach derselben Regel abgelehnt; die Zahl der Stufen ändert nichts daran, was Quelle sein darf.
- Beobachtet: beide Prüfungen wie oben; ebenso `sorted`, `sortedBy`, `reversed`, `chunked`, die Quelle rechts von `zip` und in `concat`, Tupelstellen (`S::f().0.seq().take(2)`), Elemente (`[f()][0].seq().take(2)`), auch wenn `mk()` ein `shared O` liefert (dort erlaubt F-16 sogar die `ref`-Bindung). `flatMap((i64 q) => O::mk().v)` geht. Kopierbare Quellen (`string`) gehen immer.

<a id="pb-081"></a>
#### PB-081 Eine Kettenstufe lehnt `c ? g : f` und `n ?? f` als Funktionswert ab

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Mit PB-011 behoben: Als Funktionswert einer Stufe geht auch eine Auswahl und ein Ergebnis `ref T` (`map(c ? g : f)`, `map(n ?? f)`, `map(h.view())`). Tests: ch13 `l193`, `l195`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Implementierungsfehler (falsche Ablehnung, beide Prüfer gleich) mit unpassender Meldung
- Regel/Stelle: R-13.110 (Argumente der Stufen „werden einmal vor der Schleife ausgewertet“; „andere Funktionswerte werden je Element einmal aufgerufen“); Ursache: Die Umschreibung bindet den Funktionswert mit `ref`, und R-5.17 lässt `ref` an eine Auswahl nicht zu.
- Programm:
```
i32 main(string[] args) {
    own Func<i64, i64> f = own (i64 x) => x + 1;
    own Func<i64, i64> g = own (i64 x) => x * 10;
    bool c = args.length > 0;
    i64[] v = [1, 2];
    print(v.seq().map(c ? g : f).sum().toString());
    return 0;
}
```
- Erwartet: `5` (ein gewöhnlicher Aufruf `S::ap(c ? g : f)` mit Parameter `Func<i64, i64>` wird angenommen und läuft)
- Beobachtet: beide Prüfer: „[R-5.17] ref requires a location (variable, field, or element), not a temporary value“, ebenso mit Klammern und mit `n ?? f`. Angenommen und richtig sind `map(f)`, `map(fs[1])`, `map(o.f)` und `map(S::mk(3))`.

<a id="pb-082"></a>
#### PB-082 Prüfzeit wächst exponentiell mit der Schachtelung von Ketten und Interpolationen: eine HTML-Vorlage mit vier Ebenen braucht in `cresc` 25 s, mit sechs in `crescc`

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Beide Prüfer merken sich Proben je Knoten, Zusammenhang, Flussstand und sichtbaren Variablen; Schleifen und Lambdas werden auf Verdacht gleich endgültig geprüft. Die Formen des Befunds brauchen bei Tiefe 20 unter 0,8 s (auch unter Last) statt mehr als 10 s. `diagnose` über den Compiler: cresc 1,70 s CPU (vorher 1,73 s), crescc 3,48 s (vorher 3,56 s). Rest: Schleifen, die alle ihre eigene Verengung löschen, verdoppeln die Zeit weiter je Ebene (vorher verdreifacht; Tiefe 14: rund 1 s nativ, 0,5 s in cresc). Test l254.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfer; `cresi` und der Sprachserver benutzen den von `crescc`)
- Regel/Stelle: Ursache: Jede Ebene wird zuerst zur Probe und danach wirklich geprüft, ohne Gedächtnis: `Checker.placeholderFailsAt` (`Checker.cres`:5128 ff.: `probeExpr(x)`, `probeExpr(e)`, danach `expr`), die spät typisierte Hilfsvariable einer Kette (`Checker.cres`:4206 `probeExpr(value)`), der Rückgabetyp eines Lambdas (`lambdaResult`, zweiter Durchlauf) und das Lambda als Argument einer generischen Methode. In `cresc` kommen Schleifen und jedes Lambda dazu. Für Argumente von Aufrufen gibt es das Gedächtnis schon (M7, M53: `probe_arg`).
- Programm (drei Ebenen, wie man Tabellen ausgibt; eine vierte innen):
```
i32 main(string[] args) {
    i32[] v = [1, 2]; string x = "q";
    print($"<t1>{v.seq().map((i32 a1) => $"<i>{a1}{$"<t2>{v.seq().map((i32 a2) => $"<i>{a2}{$"<t3>{v.seq().map((i32 a3) => $"<i>{a3}{x}</i>").join("")}</t3>"}</i>").join("")}</t2>"}</i>").join("")}</t1>");
    return 0;
}
```
- Erwartet: Die Prüfzeit wächst mit der Größe des Programms, nicht exponentiell mit der Tiefe. Eine Regel dazu gibt es nicht.
- Beobachtet (`diagnose`, Sekunden; Grundzeit 0,1):

| Form | `cresc` | `crescc` |
|---|---|---|
| Vorlage wie oben, Ebenen 3 / 4 / 5 / 6 | 0,7 / 24,6 / >25 | 0,1 / 0,6 / 4,6 / >25 |
| dieselbe mit Blocklambda, 3 / 4 | 5,5 / >25 | 0,2 / 0,5 |
| Kette im Lambda einer Kette (`a + v.seq().map(…).sum()`), 6 / 8 / 12 / 15 / 20 | 2,3 / >15 | 0,2 / 0,2 / 0,8 / 6,7 / >15 |
| `T::g((i32 a) => a + T::g(…))` mit `g<R>(Func<i32, R> f)`, 10 / 12 / 15 / 20 | 3,9 / >15 | 0,1 / 0,3 / 2,0 / >15 |
| `$"<{$"<{…}>"}>"`, 15 / 20 | 1,0 / 11,8 | 1,8 / >15 |
| geschachtelte `while`, 15 / 20 | 1,6 / >15 | 0,3 / 0,7 |
| geschachtelte `for`, 20 | 9,7 | 0,1 |

  Lange, nicht geschachtelte Ketten (40 Stufen), 40 geschachtelte Aufrufe, Tupel, Literale, `switch`, `try`, `?:`, `??` sind unauffällig.
- Vorschlag: das Ergebnis einer Probe je Knoten und Flussstand merken wie bei `argShape`; in `placeholderFailsAt` genügt eine Probe (der Typ von `x` und die Suche nach `toString`).
- Dazu: In `cresc` genügen auch geschachtelte Lambdas ohne Kette (`K::ap(() => { i64 l0 = x; return l0 + K::ap(() => { … }); })`): 18 Ebenen 6,6 s, 20 Ebenen 15 s, 22 Ebenen über 40 s; geschachtelte `for` ebenso (18 Ebenen 6,5 s). `crescc` und `cresi` brauchen dafür unter 1 s; `if` und `try` sind unauffällig.

<a id="pb-083"></a>
#### PB-083 `for` über `concat`/`flatMap`: Verschieben mit anschließendem `break` wird abgelehnt

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** `break` in `for` über eine Kette verlässt alle Schleifen der Umschreibung; was davor verschoben wird, gilt nicht als Move in einem weiteren Durchlauf. Test l247, n166.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: falsche Ablehnung (beide Prüfer)
- Regel/Stelle: R-13.113 (`for` über eine Kette wie über eine Quelle), R-5.16; Ursache: die Umschreibung in mehrere Schleifen mit Merkern, die die Flussanalyse nicht versteht
- Programm:
```
class P { public: i64 n; constructor(i64 n) { this.n = n; } }
class S { public: static i64 take(own P p) { return p.n; } }
i32 main(string[] args) {
    P q = new P(7); i64[] a = [1, 2];
    for (i64 x : a.seq().concat(a.seq())) { print(S::take(q).toString()); break; }
    return 0;
}
```
- Erwartet: angenommen, wie `for (i64 x : a)` und `for (i64 x : a.seq())` mit demselben Rumpf
- Beobachtet: `[R-5.3, R-5.16] q was moved and is no longer available`; mit `return` oder `throw` statt `break` angenommen.

<a id="pb-084"></a>
#### PB-084 Ketten nehmen Lambdas und Funktionswerte an, deren Parametertypen nach R-10.14 nicht passen

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Die Lockerung steht in R-13.111: Ein Parameter darf jeden Typ haben, in den sich das Element nach R-4.6 umwandeln lässt. `sortedWith` gilt jetzt mit demselben Maß, auch über eigenen Werten (Signal `w`, dann je Paar gerufen statt `sortBy`). Tests l252, l253, n171, n172.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Lücke (beide Prüfer gleich)
- Regel/Stelle: R-13.111/112 nennen die Argumente als `Func<T, bool>`, `Func<T, U>`, `Func<own A, T, A>`; R-10.14 verlangt Parameter „mit genau den Typen und Markierungen `Pᵢ`“
- Programm:
```
i32 main(string[] args) {
    i32[] v = [1, 3, 2];
    print(v.seq().filter((f64 x) => x / 2.0 > 0.6).count().toString());
    own Func<i64, i64> f = own (i64 x) => x + 1;
    print(v.seq().map(f).sum().toString());
    return 0;
}
```
- Erwartet: nach R-10.14 ein Fehler, wie bei `Vectors::findIndex(v[..], (i64 x) => …)`, `Iter::map` und `sortedWith((i64 a, i64 b) => …)`
- Beobachtet: angenommen (Umwandlung je Element); ebenso `(string? s)` über `string`, `(A x)` über Elemente der Unterklasse, `fold(0, (i64 a, …))` ohne `own` und mit breiterem Typ als der Startwert (`l140_chain_enumerate` benutzt das). Nur `sortedWith` prüft streng.
- Vorschlag/Frage: die Lockerung in R-13.110 festhalten („umwandelbar nach R-4.6“) oder prüfen.

<a id="pb-085"></a>
#### PB-085 Reihenfolge der Quellen, wenn `zip` vor `concat` steht

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** Alle drei Umsetzungen hatten dieselbe Reihenfolge; R-13.110 (Kapitel 13) legt sie jetzt fest: erst die Argumente aller Stufen in der Reihenfolge der Kette, dann die Quelle und die von `concat`, dann die von `zip`. Kein Code geändert. Test: Kapitel 13, Laufzeit `l296`. Mit M65 gilt nach F-31 (a) die Textreihenfolge; Regeltext und Test sind dann zu ändern.
- Schwere: **niedrig** · Betrifft: Regel
- Art: Ungenauigkeit
- Regel/Stelle: R-13.110: „Die Quelle von `zip` … nach Quelle und Argumenten der Kette (in deren Reihenfolge, also auch nach der Quelle von `concat` davor)“ – für `a.zip(b).concat(c.zip(d)).zip(e)` ist damit offen, ob `b` vor oder nach `c` kommt.
- Programm:
```
class T { public: static i64[] v(string n, own i64[] x) { print(n); return x; } }
i32 main(string[] args) {
    print(T::v("a", [1]).seq().zip(T::v("b", [2]).seq()).concat(T::v("c", [3]).seq().zip(T::v("d", [4]).seq())).zip(T::v("e", [1, 2]).seq()).count().toString());
    return 0;
}
```
- Beobachtet (alle sieben Läufe gleich): `a c b e d` – erst alle Quellen der Kette (`a`, `c`), dann die von `zip` in den äußeren Schleifen, zuletzt die in den Teilen von `concat`.

<a id="pb-086"></a>
#### PB-086 `distinct()` über eigene, nicht kopierbare Werte: mit `count()` angenommen, sonst mit einem internen Namen abgelehnt

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** `distinct()` über nicht kopierbare Elemente meldet R-13.111 (dazu R-5.26) an `distinct`, in jeder Kette einmal und ohne internen Namen. Test n153.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Implementierungsfehler (falsche Annahme ohne Folgen, Meldung), beide Prüfer gleich
- Regel/Stelle: R-13.111 (Tabelle, `Cres Standard Library.de.md:1354`: das Element „ist kopierbar (R-5.26)“), R-7.26
- Programm: (mit `.map((P p) => p.n).sum()` statt `.count()` abgelehnt)
```
class P { public: import Hashable; import Equatable<P>; i64 n; constructor(i64 n) { this.n = n; } nodiscard override i64 hash() { return n; } nodiscard override bool equals(P o) { return n == o.n; } }
i32 main(string[] args) { i64[] v = [1, 1, 2]; print(v.seq().map((i64 n) => new P(n)).distinct().count().toString()); return 0; }
```
- Erwartet: Fehler nach R-13.111/R-7.26 (P ist nicht kopierbar)
- Beobachtet: angenommen, Ergebnis richtig in allen Läufen. Mit `.map((P p) => p.n)`, `.toVector()` oder in `for` dagegen „[R-5.3, R-5.10] $seq2 was moved and is no longer available“ – der Name kommt im Programm nicht vor (vgl. PB-088).

<a id="pb-087"></a>
#### PB-087 `mapNotNull` mit einem Lambda, dessen Ergebnis nicht nullbar ist, wird mit einer Meldung über einen Vergleich abgelehnt, den niemand geschrieben hat

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Das Ergebnis des Lambdas wird zu `U?`; ein Lambda, das nie `null` liefert, passt. Test l241.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Implementierungsfehler / Ungenauigkeit (beide Prüfer gleich)
- Regel/Stelle: R-13.111 (`mapNotNull(Func<T, U?> f)`), R-10.14 (ein Lambda passt, wenn sein Rückgabewert in `R` umgewandelt werden kann; `i32` wird automatisch zu `i32?`, R-4.40)
- Programm:
```
i32 main(string[] args) {
    i32[] v = [1, 2, 3];
    print(v.seq().mapNotNull((i32 a) => a + 1).sum().toString());
    return 0;
}
```
- Beobachtet: „[R-6.3] i32 is non-nullable, so its comparison with null is constant“ am Anfang der Kette. In generischem Code fällt das auf, sobald das Lambda für manche Typen nie `null` liefert.
- Erwartet: Annahme (nach dem Wortlaut) oder eine Meldung, die `mapNotNull` nennt und auf `map` verweist, mit Stelle am Lambda.

<a id="pb-088"></a>
#### PB-088 Meldungen in Ketten zeigen auf den Anfang der Kette statt auf die fehlerhafte Stufe

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Ein unbekanntes Glied einer Kette und eine falsche Zahl von Argumenten stehen mit R-13.109 an ihrer eigenen Stelle; falsche Parametertypen am Parameter. Tests n161 bis n166.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Ungenauigkeit (beide Prüfer gleich; ergänzt PB-079)
- Regel/Stelle: R-13.109, R-13.111; `Desugar.cres` gibt den erzeugten Knoten die Stelle der Kette.
- Programm (Tippfehler `mpa` in Zeile 5):
```
i32 main(string[] args) {
    i32[] v = [1, 2, 3];
    var x = v.seq()
        .filter((i32 a) => a > 1)
        .mpa((i32 a) => a)
        .count();
    print(x.toString());
    return 0;
}
```
- Beobachtet: Zeile **3**: „A chain is not a value: seq() must be followed by stages and a terminal operation, or be the source of for“ – der falsch geschriebene Name kommt nicht vor (es sind sogar Stufen und eine Endoperation da). Dieselbe Meldung bei falscher Zahl von Argumenten (`count(1)`, `map(f, 1)`, `map()`, `toMap(f)`). Passt der Parametertyp nicht (`.map((string a) => a)` als dritte Stufe), steht „[R-4.22] i32 is incompatible with string“ in der Zeile mit `v.seq()`; `ints.seq().join(",")` meldet „[R-4.20] + concatenates two strings. Use toString() for numbers“, `sum()` über `bool` zwei Meldungen.
- Erwartet: Stelle und Name der Stufe („`mpa` is not a stage or terminal operation“).
- Dazu interne Namen: Mit einem `own`- oder `mut`-Parameter in einer Stufe, die das Element behält (`filter`, `takeWhile`, `find`, `minBy`, `sortedBy`, `distinctBy`, `groupBy`, `partition`, erster Parameter von `toMap`), heißt es `[R-5.3] $seq6 was moved and is no longer available` oder `[R-5.9] $seq1 is borrowed read-only`. `for (mut P p : mut v.seq().filter(…))` meldet „A chain is not a value: … or be the source of for“, obwohl sie die Quelle von `for` ist (R-13.113 verbietet nur `mut`); `take(1.5)` meldet „[R-4.7] A floating-point literal is outside the range of i64“.

<a id="pb-089"></a>
#### PB-089 Funktionswert in einem Feld namens `seq` lässt sich mit `x.seq()` nicht aufrufen

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Hat der Typ ein Feld `seq` (bzw. `seqFrom`) mit einem Funktionstyp und null (bzw. einem) Parametern, ist `x.seq()` dessen Aufruf. Test l243.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Lücke / Widerspruch
- Regel/Stelle: R-10.17 („wird mit `f(a₁, …)` aufgerufen, auch als Feld“) gegen R-13.109 („beginnt genau dann eine Kette, wenn der statische Typ von `x` keine eigene **Methode** `seq` ohne Parameter hat“)
- Programm:
```
class X { public: Func<i32> seq; Func<i32> sek; constructor() { seq = own () => 5; sek = own () => 6; } }
i32 main(string[] args) {
    X x = new X();
    print((x.seq)().toString()); print(x.sek().toString());
    print(x.seq().toString());
    return 0;
}
```
- Erwartet: `5`, `6`, `5` (R-10.17: Aufruf des Felds).
- Beobachtet: beide an Zeile 5 „[R-13.109] A chain is not a value …“; mit jedem anderen Feldnamen geht es (`x.sek()`), ebenso `(x.seq)()` und ein Feld `Func<i32, i32> seq` mit einem Argument. `X` ist keine Quelle, eine Kette könnte hier also nie gemeint sein.
- Vorschlag: „keine eigene Methode und kein Feld mit Funktionstyp“ in R-13.109.

## Teil B – Freigabe, Abwickeln und Sperren

Hier geht es um Werte, die nie, doppelt oder in einer anderen Reihenfolge freigegeben werden, und um Sperren, die fehlen oder zu früh enden.

<a id="pb-090"></a>
#### PB-090 Wirft ein späteres Argument, werden schon ausgewertete eigene Werte nie freigegeben

- **Stand 24.12.2026: behoben, eingecheckt als b3c9d5dd.** Jeder fertige eigene Wert, der noch keinem Besitzer übergeben ist, endet beim Abbruch, der zuletzt entstandene zuerst und vor den Variablen des Blocks (R-9.11, R-12.10, R-12.11, Kalkül E-Block): Argumente aller Aufrufarten, auch `shared`, `weak` und Handles. `cresc`: Rahmen wartender Werte je Anweisung; nativ `CGen.await`/`handOver` mit Sprungmarken, die nur entstehen, wenn danach noch etwas scheitern kann; `cresi` Bereiche `WAIT` in der Tabelle der Aufräumstellen. Tests: Kapitel 9 `l37`, `l40`, `l42`, `l43`, `l45`, `l48`, `l49`, Kapitel 15 `l49`, Kapitel 16 `l91`, `l92`. Fehlerkatalog: `cgen-waiting-value-lost`, `vml-waiting-value-lost`, `*-refused-call-arguments`.
- Schwere: **schwer** · Betrifft: alle
- Art: Laufzeitfehler (alle Umsetzungen), Lücke in der Spezifikation
- Regel/Stelle: R-9.11 nennt beim Aufräumen nur „die dort deklarierten Variablen“, R-12.11; Invariante I-1. Zwischenwerte, schon ausgewertete Argumente und fertige Teile eines Literals kommen nicht vor.
- Programm:
```
class R { public: string n; constructor(string n) { this.n = n; } destructor() { print("~" + n); } }
class U { public: static R bad() { throw new Exception("bad"); } static void f(own R a, own R b) { } }
i32 main(string[] args) {
    try { U::f(new R("1"), U::bad()); } catch (Exception e) { print("c1"); }
    try { R r = new R("2"); U::f(r, U::bad()); } catch (Exception e) { print("c2"); }
    try { R[] v = [new R("3"), U::bad()]; } catch (Exception e) { print("c3"); }
    return 0;
}
```
- Erwartet: `~1`, `c1`, `~2`, `c2`, `~3`, `c3`.
- Beobachtet: alle Umsetzungen geben nur `c1`, `c2`, `c3` aus; kein Destruktor läuft, auch nicht am Programmende. Betroffen sind Methoden, Konstruktoren, `base(…)`, virtuelle Aufrufe, Funktionswerte, Vektor-, Tupel- und Enum-Literale, `shared`-Argumente (der Zähler bleibt zu hoch) und Tupelziele (`(a, b[i()]) = …`), ebenso bei einem Programmfehler. Richtig sind geliehene Argumente, Empfänger und Interpolationen. Ein Dateihandle oder eine Sperre in einem solchen Argument bleibt offen.
- Vorschlag: R-9.11 um „noch nicht übergebene eigene Zwischenwerte, in umgekehrter Reihenfolge ihrer Entstehung“ ergänzen; in CGen und VmLower ausgewertete eigene Argumente bis zum Aufruf als Zwischenwerte des Blocks führen.
- Dazu: Bei Tupelzielen bleibt auch das Element liegen, das noch keinem Ziel zugewiesen war: `(h.a, v[U::boom()]) = (new D("1"), new D("2"));` gibt `D("2")` nie frei (`VmLower.cres:2821–2838`). In Ketten gilt dasselbe (`….map((i64 x) => (T::mk(x), T::boom()))`). `cresi --check-invariants` meldet jeden Fall als I-1. M44 verlangt genau dieses Aufräumen für Platzhalter schon ausdrücklich (`Cres Implementation Plan.de.md:3144`).
- Folgen für Kapitel 15 und 16: Ein verlorenes Handle erreicht seine Freigabefunktion nie, ein verlorenes Kanalende schließt den Kanal nicht. Das folgende Programm endet in allen Umsetzungen mit `ThreadError: Deadlock`, obwohl es keinen Sender mehr gibt; erwartet ist `closed`:
```
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;
class U { public: static string name(bool b) { if (b) { throw new Exception("arg"); } return "n"; }
    static void work(own Sender<i64> s, string name) { discard s.send(1); } }
i32 main(string[] args) {
    (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(4);
    try { U::work(tx, U::name(true)); } catch (Exception e) { print(e.message); }
    i64? v = rx.receive();
    print(v == null ? "closed" : "value");
    return 0;
}
```

<a id="pb-091"></a>
#### PB-091 Nativ: fängt ein Destruktor beim Abwickeln eine Exception, geht die laufende verloren und das Programm endet

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** Während ein Destruktor läuft, liegt die laufende Exception nicht mehr im Platz des Threads (`run_dtor` in `cres_rt.c`). Ein `finally`-Block hob sie schon vorher selbst auf; `tryStmt` nimmt sie jetzt auch aus dem Platz, ohne sichtbare Wirkung. `cresc` und `cresi` waren richtig. R-9.12 sagt es jetzt. Tests: Kapitel 9, Laufzeit `l30`; Kapitel 16, Laufzeit `l90`. Kein Eintrag im Fehlerkatalog, der Fehler lag in der C-Laufzeit.
- Schwere: **schwer** · Betrifft: nativ
- Art: Laufzeitfehler (nativ)
- Regel/Stelle: R-9.11, R-9.12. Die laufende Exception wird beim Fangen einer zweiten überschrieben und freigegeben.
- Programm:
```
class R { public: destructor() { try { throw new Exception("x"); } catch (Exception e) { print("in"); } } }
i32 main(string[] args) {
    try { R r = new R(); throw new Exception("y"); } catch (Exception e) { print("out " + e.message); }
    return 0;
}
```
- Erwartet: `in`, `out y`.
- Beobachtet: cresc und cresi richtig. Nativ (debug, release) `in`, danach endet das Programm mit Exit 1 und der leeren Meldung `: `; kein `catch` wird mehr erreicht. Es genügt, dass der Destruktor eine Methode ruft, die intern fängt, zum Beispiel eine mit `try { return i32::parse(s); } catch …`. Ebenso, wenn ein `finally`-Block beim Abwickeln eine solche Methode ruft.

<a id="pb-092"></a>
#### PB-092 `contains`, `indexOf`, `lastIndexOf` auf `shared P[]` geben den Verweis des Arguments nie frei: Objekt lebt ewig, Destruktor läuft nie

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** Der eigene Verweis eines Parameters `T x` mit `T = shared P` endet jetzt mit dem Aufruf der eingebauten Methode, auch wenn sie wirft, in allen dreien an der Aufrufstelle (`CGen.endArgs`, `VmSite.frameless`, `end_args`): `contains`, `indexOf`, `lastIndexOf` an Vektoren, Arrays und Slices, die Schlüssel von `Map` und `Set`, auch aus allgemeinem Code. R-13.16 und R-13.17 ergänzt. Tests: Kapitel 5, Laufzeit `l183`; Kapitel 13, Laufzeit `l299`, `l300`. Fehlerkatalog: `both-builtin-parameter-kept`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei Umsetzungen), Speicherleck
- Regel/Stelle: R-13.16 (:217), R-13.99/R-13.106 (`lastIndexOf`), R-5.26/V-9 (Zähler), Destruktor nach dem letzten Verweis; Ursache in cresi: `cres-compiler/interp/src/compiler/interp/VmLower.cres:4912–4917` (`takes = … || isSharedTy(params[i].ty)`): Der Parameter `T x` ist mit `T = shared P` ein `shared`-Parameter, das Argument wird mit eigenem Zähler übergeben, aber die eingebaute Methode (`Builtins.cres:456–500`) hat keinen Rahmen, der ihn am Ende freigibt. Dasselbe Muster in `cresc` (`cres-interp/src/lib.rs`, `args` vor `builtin_method`) und nativ.
- Programm:
```
class P { public: import Equatable<P>; i64 n; constructor(i64 n) { this.n = n; } bool equals(P o) { return n == o.n; } destructor() { print("~" + n.toString()); } }
i32 main(string[] args) {
    { shared P x = new P(1); shared P[] v = [x, new P(2)]; print(v.contains(x).toString()); }
    print("ende");
    return 0;
}
```
- Erwartet: `true`, `~1`, `~2`, `ende`
- Beobachtet: `true`, `~2`, `ende` in cresc, cresi, nativ, debug und release, ebenso unter ASan (dort ohne Leckmeldung, weil sie unter Windows aus ist); `cresi --check` meldet danach „Internal error (invariant checking): I-1: shared P has rc=1, with 0 shared references and 0 own references“. Je Aufruf bleibt ein Verweis mehr hängen (Schleife mit drei Aufrufen: rc=3). Ebenso `indexOf(x)`, `indexOf(x, start)`, `lastIndexOf(x)`, an `shared P[N]` und Abschnitten, mit `x`, `new P(2)`, `v[0]`, `o.feld`, Parameter und mit einer eigenen Variable `P x` als Argument. `P[]` mit denselben Argumenten und `(shared P, i64)[]` sind in Ordnung. Folgen: Dateien, Sperren und Verbindungen in Destruktoren werden nie geschlossen, `weak`-Verweise bleiben gültig, der Speicher wächst.

<a id="pb-093"></a>
#### PB-093 `(f() as B)` an einem Zwischenwert: das Objekt wird nie freigegeben

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** `as` meldet seinen Operanden als Zwischenwert an (`CGen`, `VmLower`, `cresc`), wie es V-7 verlangt. Test: Kapitel 5, Laufzeit `l184`. Fehlerkatalog: `both-as-temporary-lost`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler in allen drei Umsetzungen (Leck, Destruktor läuft nie)
- Regel/Stelle: V-7, R-12.11; Ursache nativ: CGen.cres:10119–10129 (`as`): `v` aus `eval` wird nicht als Zwischenwert angemeldet
  (kein `tempEmit(v)`), das Ergebnis `r` ist nur eine Sicht
- Programm (auch mit `shared`):
```
class A { public: virtual i32 n() { return 1; } destructor() { print("~A"); } }
class B : A { public: override i32 n() { return 2; } i32 m() { return 3; } destructor() { print("~B"); } }
class U { public: static A make(bool b) { if (b) { return new B(); } return new A(); } }
i32 main(string[] args) {
    print((U::make(true) as B)?.m().toString() ?? "null");
    print("ende");
    return 0;
}
```
- Erwartet: nach `3` die Ausgaben `~B`, `~A` (Ende der Anweisung), dann `ende`
- Beobachtet: `3`, `ende`; kein Destruktor läuft (cresc, cresi, nativ), auch bei `null` als Ergebnis (`U::make(false) as B`) und bei
  `if ((U::make(true) as B) != null)`. `cresi --check-invariants` meldet I-1.
- Weitere Formen: ebenso `shared B? b = U::make() as B;` (Zähler bleibt zu hoch, das Objekt lebt bis zum Programmende ohne
  Destruktor) und `U::f(U::make() as B)`.
- Programme zu den weiteren Formen:
  - in eine `shared`-Variable: erwartet `3`, `~B`, `~A`, `ende`; alle drei `3`, `ende`; `cresi --check-invariants`: „I-1: shared B has rc=1, with 0 shared references and 0 own references“
```
class A { public: i32 k = 1; virtual i32 n() { return 1; } destructor() { print("~A"); } }
class B : A { public: override i32 n() { return 2; } i32 m() { return 3; } destructor() { print("~B"); } }
class U { public: static shared A make() { return new B(); } }
i32 main(string[] args) {
    { shared B? b = U::make() as B; print(b?.m().toString() ?? "null"); }
    print("ende");
    return 0;
}
```
  - als Argument: erwartet `3`, `~B`, `~A`, `ende`; alle drei `3`, `ende`
```
class A { public: i32 k = 1; virtual i32 n() { return 1; } destructor() { print("~A"); } }
class B : A { public: override i32 n() { return 2; } i32 m() { return 3; } destructor() { print("~B"); } }
class U { public: static A make() { return new B(); } static string f(B? b) { return b == null ? "null" : b.m().toString(); } }
i32 main(string[] args) {
    print(U::f(U::make() as B));
    print("ende");
    return 0;
}
```

<a id="pb-094"></a>
#### PB-094 `==`, `!=`, `<`, `contains`, `indexOf`, `lastIndexOf` auf Objekte hinter einem `shared`-Pfad: Die Operanden sind während `equals`/`compareTo` weder gesperrt noch gehalten – use-after-free

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Die Operanden von Vergleichen und die Argumente von `contains`, `indexOf` und `lastIndexOf` sperren ihr geteiltes Objekt lesend, solange `equals` oder `compareTo` läuft, in allen drei Laufzeiten. Kapitel 5 „Sperren für Pfade“, Aussage R-5.17/l, R-13.16. Tests: ch05 `l119` bis `l124`, `l145`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle Umsetzungen; nativ Speicherfehler)
- Regel/Stelle: Kernkalkül V-1, V-2 und 4.3 (`Cres Ownership Core Calculus.de.md:23–24`) (ein Zugriff auf eigene Teile eines geteilten Objekts leiht es für die Dauer des Aufrufs; ein Schreibzugriff währenddessen ist ein `BorrowError`), R-4.33 (`==` ruft `equals`), R-13.16. Der gleichwertige direkte Aufruf `h.p.equals(q)` sperrt richtig, ebenso `m.get(h.p)`, `m.contains(h.p)`, `m.remove(h.p)`, `Set.contains(h.p)`, `SortedSet.contains(h.p)`. Verwandt mit PB-004 (dort ersetzt der rechte Operand beim Auswerten den linken; hier ersetzt die Vergleichsmethode selbst den Operanden, und beide Prüfer können das nicht erkennen).
- Programm:
```
class H { public: P p; constructor() { p = new P(1); } }
class P { public: import Equatable<P>; i64 n; shared H? h = null; constructor(i64 n) { this.n = n; }
  nodiscard override bool equals(P o) { shared H? k = h ?? o.h; if (k != null) { k.p = new P(7); } return n == o.n; } }
i32 main(string[] args) { shared H h = new H(); h.p.h = h; P q = new P(1); print((h.p == q).toString()); return 0; }
```
- Erwartet: `BorrowError: The shared object is locked for reading (line 3)`, wie bei `h.p.equals(q)` in allen Umsetzungen
- Beobachtet: cresc `false`, cresi und nativ `true`, `cresi --check-access`: „read of a field of a freed object“, ASan **heap-use-after-free**.
- Weitere Formen, gleiche Klassen:
  - `P[] w = [new P(1)]; print(w.contains(h.p).toString());` – gleiches Bild; `indexOf` ebenso, `lastIndexOf` und `!=` nur in den Interpretern geprüft (Prüfmodus: freigegebenes Objekt)
  - `h.v[0] == q` und `w.indexOf(h.v[0])`, wenn `equals` den Vektor `h.v` leert – ASan heap-use-after-free, `indexOf` nativ Absturz 0xC0000005, cresc und cresi `InternalError: k ist nicht verfügbar`
  - `h.t == q` mit `(P, P) t`, wenn `equals` das Tupelfeld ersetzt – nativ Absturz 0xC0000005
  - `h.p < q` mit `Comparable<P>`, wenn `compareTo` das Feld ersetzt – ASan heap-use-after-free
  - ist das Feld selbst geteilt (`shared P p;`), gilt für `h.p == q` und `w.contains(h.p)` dasselbe: ASan heap-use-after-free, mit einem Textfeld in `P` nativ Absturz 0xC0000005; `h.p.equals(q)` liefert auch hier `BorrowError`
- Vollständiges Programm für `indexOf` (nativ Absturz):
```
class H { public: P[] v = []; }
class P { public: import Equatable<P>; i64 n; shared H? h = null; constructor(i64 n) { this.n = n; }
  nodiscard override bool equals(P o) { shared H? k = h ?? o.h; if (k != null) { k.v.clear(); } return n == o.n; } }
i32 main(string[] args) { shared H h = new H(); h.v.push(new P(1)); h.v[0].h = h; P[] w = [new P(2), new P(1)]; print((w.indexOf(h.v[0]) ?? -1).toString()); return 0; }
```
- Vorschlag/Frage: Operanden eingebauter Vergleiche und die Argumente der eingebauten Vektormethoden wie Argumente eines Methodenaufrufs sperren, sobald der Vergleich Cres-Code ausführt.

<a id="pb-095"></a>
#### PB-095 `copy(h.p)`: Die Quelle hinter einem `shared`-Pfad ist während des Kopierkonstruktors nicht gesperrt – use-after-free

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Die Quelle von `copy` ist wie ein Argument gesperrt, solange ein Kopierkonstruktor läuft. R-7.11. Tests: ch05 `l131`, `l132`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle Umsetzungen; nativ Speicherfehler)
- Regel/Stelle: Kernkalkül V-1, V-2 und 4.3 (`Cres Ownership Core Calculus.de.md:23–24`) (Leihe über einen `shared`-Verweis sperrt für die Dauer des Aufrufs), R-7.10/R-7.11 (`Cres Classes and Generics.de.md:43`). Dasselbe Argument an `new C(h.p)`, `base(g.p)` und `S::f(h.p)` wird richtig gesperrt (`BorrowError: The shared object is locked for reading`). Gleiche Ursache wie PB-094 wahrscheinlich (eingebaute Operation, die Cres-Code ausführt, ohne ihre Operanden zu sperren).
- Programm:
```
class H { public: P p; constructor() { p = new P("a"); } }
class P { public: string s; shared H? h = null; constructor(string s) { this.s = s; }
  copy(P o) { shared H? k = o.h; if (k != null) { k.p = new P("b"); } s = o.s; } }
i32 main(string[] args) { shared H h = new H(); h.p.h = h; P w = copy(h.p); print(w.s); return 0; }
```
- Erwartet: `BorrowError` beim Zuweisen an `k.p`, wie bei `new C(h.p)`
- Beobachtet: cresc gibt eine Leerzeile aus (das Feld des freigegebenen Objekts ist leer), cresi `a`, `cresi --check-access`: „read of a field of a freed object“, nativ Absturz 0xC0000005, ASan **heap-use-after-free**.
- Weitere Formen mit demselben Bild (ASan heap-use-after-free, nativ Absturz 0xC0000005): `copy(h.v)` und `copy(h.v[0])`, wenn der Kopierkonstruktor des Elements `h.v` leert; `copy(h.t)` mit einem Tupelfeld `(P, P)`; `copy(h.w)` für eine Klasse, deren `copy` ihre Felder mit `copy(o.a)` kopiert. In cresc endet `copy(h.v)` mit `InternalError: k ist nicht verfügbar`. Ebenso `copy(h.p)`, wenn das Feld selbst `shared P p;` ist.

<a id="pb-096"></a>
#### PB-096 `sortBy(h.f)` und `partitionPoint(h.f)`: Der Funktionswert aus einem `shared`-Pfad ist während des Aufrufs weder gesperrt noch gehalten – nativ use-after-free

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** `sortBy` und `partitionPoint` sperren das geteilte Objekt, in dem ihr Funktionswert liegt, bis sie enden. R-13.16. Tests: ch05 `l136`, `l137`.
- Schwere: **schwer** · Betrifft: nativ, cresc
- Art: Implementierungsfehler (nativ Speicherfehler, cresc ohne Prüfung; cresi richtig)
- Regel/Stelle: Kernkalkül V-1, V-2 und 4.3 (`Cres Ownership Core Calculus.de.md:23–24`) (eine Leihe über einen `shared`-Verweis sperrt das Objekt bis zum Ende des Aufrufs; ein Schreibzugriff währenddessen ist ein `BorrowError`), R-13.16. Betroffen sind nur die beiden eingebauten Vektormethoden mit Funktionsargument; `Vectors::retain(mut v, h.f)`, `m.getOrPut(k, h.f)` und Kettenstufen (`map(h.f)`, `any(h.f)`) sperren richtig. Verwandt mit PB-005, aber anderer Weg.
- Programm:
```
class H { public: Func<i64, i64, i32> f; constructor() { f = own (i64 a, i64 b) => a < b ? -1 : 1; } }
i32 main(string[] args) {
    shared H h = new H(); shared H g = h;
    string t = "abc" + args.length.toString();
    h.f = own (i64 a, i64 b) => { g.f = own (i64 c, i64 d) => 1; return a < b ? -1 * cast<i32>(t.length) : 1; };
    i64[] v = [3, 1, 2];
    v.sortBy(h.f);
    print(v[0].toString());
    return 0;
}
```
- Erwartet: `BorrowError` (der Vergleich ersetzt den Funktionswert, der gerade ausgeliehen ist)
- Beobachtet: cresi `BorrowError: The shared object is locked for reading` (allerdings mit „line 656“ in einem Programm mit neun Zeilen); cresc sortiert ohne Fehler (`1`); nativ Absturz 0xC0000005, ASan **heap-use-after-free** (72 Bytes in den 112 Bytes des freigegebenen Funktionswerts). `v.partitionPoint(h.f)` mit einem Prädikat, das `h.f` ersetzt: cresc `3`, cresi `BorrowError`, nativ `InternalError: length auf diesem Wert`, ASan heap-use-after-free.

<a id="pb-097"></a>
#### PB-097 Zwischenwerte in der Fortschaltung einer `for`-Schleife werden nie freigegeben

- **Stand 24.12.2026: behoben, eingecheckt als b3c9d5dd.** Zwischenwerte der Fortschaltung enden in jedem Durchlauf (V-7, R-8.22). Test: Kapitel 8 `l180`. Fehlerkatalog: `vml-for-update-temporaries`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (alle drei Umsetzungen gleich)
- Regel/Stelle: V-7 („Zwischenwerte einer Anweisung … am Ende der Anweisung“), R-12.11; Ursache `CGen.cres:5266–5275`
  (`rt_tdiscard` verwirft die angemeldeten Zwischenwerte ohne Freigabe, Kommentar „temps.pop (ohne Freigabe)“)
- Programm:
```
class F {
public:
    i32 n;
    constructor(i32 n) { this.n = n; }
    destructor() { print("~" + n.toString()); }
    i32 val() { return n; }
}
i32 main(string[] args) {
    for (i32 i = 0; i < 3; i += new F(1).val()) { print("b" + i.toString()); }
    print("end");
    return 0;
}
```
- Erwartet: nach jedem `b…` ein `~1`
- Beobachtet: cresc, cresi, nativ: kein Destruktor läuft, der Speicher bleibt liegen; `cresi --check-invariants` bricht mit
  „Internal error (invariant checking): I-1: F has 0 own references and 0 shared references“ ab (Exit 3).
- Vorschlag: wie bei der Bedingung je Durchlauf freigeben (`rt_trelease`), in allen drei Umsetzungen; V-7 sollte die Fortschaltung nennen (siehe PB-100).
- Dazu: ebenso bei `shared`-Zwischenwerten (der Zähler bleibt oben) und wenn der Ausdruck eine Exception wirft. Ursache in cresi `VmLower.cres:1586–1595` (`advance`: MARK/FORGET vergisst die Zwischenwerte, statt sie freizugeben). In den Bedingungen von `for`, `while` und `do` ist es richtig. Eine Ausnahme von V-7 für die Fortschaltung steht nirgends.

<a id="pb-098"></a>
#### PB-098 `return` im `try`, danach wirft der `finally`-Block: der berechnete Rückgabewert wird nie freigegeben

- **Stand 24.12.2026: behoben, eingecheckt als b3c9d5dd.** Fertige Teile von Tupel-, Vektor-, Array- und Enum-Literalen und die Teile einer Tupelzuweisung ohne Ziel (auch in geschachtelten Zielen) enden beim Abbruch, nach den Zwischenwerten der Ziele. Tests: Kapitel 9 `l38`, `l41`, `l46`, `l47`, `l50`. Fehlerkatalog: `vml-tuple-target-temporaries`.
- Schwere: **mittel** · Betrifft: alle
- Art: Laufzeitfehler (alle Umsetzungen), Lücke in der Spezifikation
- Regel/Stelle: R-9.9, R-9.10, R-9.11; kein Satz sagt, was mit dem schon berechneten Wert geschieht
- Programm:
```
class Foo { public: destructor() { print("~Foo"); } }
class U { public:
    static void t() { throw new Exception("b"); }
    static Foo go() { try { return new Foo(); } finally { t(); } }
}
i32 main(string[] args) { try { Foo f = U::go(); } catch (Exception e) { print(e.message); } return 0; }
```
- Erwartet: `~Foo`, `b`.
- Beobachtet: nur `b`; der Destruktor läuft nie. `cresi --check-invariants`: „I-1: Foo has 0 own references“.

<a id="pb-099"></a>
#### PB-099 `copy()` eines Vektors, Arrays, Tupels oder Objekts, das mittendrin wirft, verliert die fertigen Teile

- **Stand 24.12.2026: behoben, eingecheckt als b3c9d5dd.** Der schon berechnete Wert eines `return` endet, wenn ihn ein Programmfehler oder ein `finally` ersetzt; die fertigen Felder einer Kopie enden, wenn der Rumpf von `copy` wirft. Scheitert das `copy` eines Elements, enden die fertigen Kopien eines Vektors jetzt in `cresi` und nativ von hinten (vorher von vorn), auch bei Vektoren aus Tupeln. Tests: Kapitel 9 `l39`, `l44`, Kapitel 7 `l48` (Reihenfolge geändert), `l57`, `l58`, `l59`, Kapitel 5 `l145` (ergänzt). Fehlerkatalog: `cgen-return-value-lost`, `vml-return-value-lost`.
- **Hinweis 23.12.2026:** offen. Der Test ch05 `l145` prüft deshalb nicht, dass die Sperre auch endet, wenn ein Kopierkonstruktor wirft; nach der Behebung dort ergänzen.
- Schwere: **mittel** · Betrifft: alle
- Art: Laufzeitfehler (alle Umsetzungen)
- Regel/Stelle: R-9.13 („Für `copy` gilt dasselbe“)
- Programm:
```
class R {
public:
    string n;
    constructor(string n) { this.n = n; }
    copy(R o) { if (o.n == "bad") { throw new Exception("copy"); } n = o.n + "'"; }
    destructor() { print("~" + n); }
}
i32 main(string[] args) {
    R[] p = [new R("1"), new R("bad")];
    try { R[] q = copy(p); } catch (Exception e) { print("caught"); }
    return 0;
}
```
- Erwartet: `~1'`, `caught`, dann `~1`, `~bad`.
- Beobachtet: `~1'` fehlt überall. Ebenso die schon gesetzten Felder, wenn der Rumpf von `copy` selbst wirft; bei einem Konstruktor ist es richtig.
- LeakSanitizer unter Linux bestätigt den Verlust für `copy` von Vektor, Tupel, geschachteltem Vektor und Objekt mit eigenem `copy`-Rumpf.

<a id="pb-100"></a>
#### PB-100 Zwischenwerte aus dem Kopf von `for` (Initialisierung): `cresi` gibt sofort frei, `cresc` und nativ erst nach der Schleife

- **Stand 24.12.2026: behoben, eingecheckt als b3c9d5dd.** Der Anfangsteil einer `for`-Schleife ist eine eigene Anweisung (R-8.22). Test: Kapitel 8 `l181`.
- Schwere: **mittel** · Betrifft: verschieden
- Art: Umsetzungen verschieden; die Regel lässt offen, was hier die „Anweisung“ ist
- Regel/Stelle: V-7, R-12.11 („Zwischenwerte einer Anweisung werden an ihrem Ende freigegeben“). Nativ hat der Initialisierer keine eigene
  Marke: `CGen.cres:5231–5242` (`forStmt` ruft `localVar`/`tupleDecl`/`exprStmt` direkt, die Marke gehört der ganzen `for`-Anweisung);
  `VmLower.cres` gibt nach dem Initialisierer frei.
- Programm:
```
class T { public: i32 n; constructor(i32 n) { this.n = n; } destructor() { print("~" + n.toString()); } i32 get() { return n; } }
i32 main(string[] args) {
    for (i32 i = new T(1).get(); i < 3; i++) { print("b" + i.toString()); }
    print("ende");
    return 0;
}
```
- Erwartet: in allen dreien gleich; nach V-7 naheliegend `~1` vor `b1` (die Deklaration im Kopf ist selbst eine Anweisung, wie in C++)
- Beobachtet: cresi `~1 b1 b2 ende`; cresc und nativ `b1 b2 ~1 ende`. Ebenso bei `for (j = f(), k = g(); …)`.
- Frage: Wann enden die Zwischenwerte der Initialisierung? (Bedingung: je Prüfung, steht in V-7; Fortschaltung: PB-097)

<a id="pb-101"></a>
#### PB-101 Sperren enden am Blockende vor statt nach der Freigabe der Variablen

- **Stand 24.12.2026: behoben, eingecheckt als b3c9d5dd.** Variablen und Sperren eines Blocks enden gemeinsam in umgekehrter Reihenfolge ihrer Deklaration, auf jedem Weg hinaus; Sperren eines Aufrufs vor den Werten seiner Anweisung. Tests: Kapitel 5 `l192` bis `l196`, `l197`. Fehlerkatalog: `cgen-locks-before-variables`, `vmexec-call-locks-in-order`.
- Schwere: **mittel** · Betrifft: nativ, cresc
- Art: Implementierungsfehler (crescc nativ und cresc); cresi verhält sich anders
- Regel/Stelle: R-9.11 (1. Variablen, 2. Sperren) mit R-9.12 („Destruktoren laufen beim Unwinding wie beim normalen Verlassen eines Blocks“), Kalkül E-Borrow/E-Block; Ursache nativ:
  CGen.cres:1831–1868 (`popScope`: erst `rt_unlock`, dann `rt_scope_drop`)
- Programm:
```
class K { public: i32[] items = [1, 2, 3]; }
class D { shared K k; public: constructor(shared K a) { k = a; } destructor() { print("~D"); k.items.push(9); print("nach push"); } }
i32 main(string[] args) {
    shared K k = new K();
    {
        ref i32[] r = k.items;
        D d = new D(k);
        print(r.length.toString());
    }
    print(k.items.length.toString());
    return 0;
}
```
- Erwartet: `d` wird vor der Leihe `r` freigegeben (umgekehrte Reihenfolge), sein Destruktor schreibt also in ein gesperrtes Objekt: BorrowError
- Beobachtet: cresi BorrowError (Exit 2); cresc und nativ laufen durch (`nach push`, 4)

<a id="pb-102"></a>
#### PB-102 Ungefangene Exception: Programmfehler in `describe()` und Fehler im Destruktor der Exception werden verschluckt

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** Ein Programmfehler in `describe()` oder im Destruktor der ungefangenen Exception wird nach ihr gemeldet, Exit-Code 2 (R-9.15). Tests: Kapitel 9, Laufzeit `l31`, `l32`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (alle drei Umsetzungen gleich)
- Regel/Stelle: R-9.14 („Bei einem Programmfehler … endet das Programm mit einer Meldung auf der Fehlerausgabe und dem Exit-Code 2“), R-9.12 (verlässt eine Exception einen Destruktor, ist das ein Programmfehler), R-9.15 (die Ausnahme davon gilt nur für eine **Exception** aus `describe()`). Ursache nativ: `cres-compiler/runtime/cres_rt.c:2900–2914` (`rt_describe` behandelt `ST_FATAL` wie einen Erfolg und liefert `ST_OK`), `cres_rt.c:11971–11985` (`run_main_body`: der Status von `rt_drop(ex)` wird nicht beachtet, danach fest `m->exit = 1`). cresi: `interp/src/compiler/interp/ByteRuntime.cres:1010–1033` (`catch (Unwind u)` mit `u.fatal`).
- Programm:
```
class My : Exception {
public:
    constructor(string m) : base(m) { }
    override string describe() { i32[] v = []; return v[3].toString(); }   // n4
    // oder: destructor() { print("d"); fail("im Destruktor"); }           // n4d
    // oder: destructor() { print("d"); throw new Exception("zweite"); }   // n4c
}
i32 main(string[] args) { print("vor"); throw new My("meine"); }
```
- Erwartet: Exit-Code 2 und die Meldung des Programmfehlers (`IndexError: Index 3 is outside 0..0`, `FailError: im Destruktor`, `DestructorError …`).
- Beobachtet: alle drei Umsetzungen in beiden Modi: nur `My: meine`, Exit-Code 1; kein Hinweis auf den Programmfehler.
- Vorschlag: Programmfehler durchreichen (Meldung zusätzlich, Exit 2), oder in R-9.15 festlegen, dass der Exit-Code 1 bleibt, und den Programmfehler wenigstens nennen.

<a id="pb-103"></a>
#### PB-103 Programmfehler im Destruktor einer verworfenen Exception wird in `Thread::scope` übergangen; das Programm läuft weiter

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** `Thread::scope` und der Pool beachten das Ergebnis, wenn sie eine nicht weitergeworfene Exception freigeben: Ein Programmfehler in ihrem Destruktor bricht das Programm ab, kein `catch` fängt danach noch etwas. Alle drei Laufzeiten. Tests `l81`, `l82`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (alle drei); bei `ThreadPool.wait()` verschiedene Umsetzungen
- Regel/Stelle: R-16.13 („alle anderen Ausnahmen werden freigegeben“), R-9.14/R-16.6 (nach einem Programmfehler wird abgewickelt, kein `catch`
  wird gewählt). Ursache: nativ `sync_scope` ruft `rt_drop(rest[i])` ohne den Status zu beachten (`cres_rt.c` ~9340) und liefert danach
  `ST_THROW`; cresi `dropQuiet` (`Sync.cres`), cresc `let _ = self.drop_value(ex)` (`sync.rs`, `scope`, `pool_wait`).
- Programm:
```
class E : Exception { public: i64 k; constructor(i64 k) : base("e") { this.k = k; } destructor() { if (k == 2) { fail("dtor"); } } }
…
try {
    Thread::scope((mut Scope s) => {
        s.spawn(own () => { throw new E(1); });
        s.spawn(own () => { throw new E(2); });
    });
} catch (E e) { print("caught " + e.k.toString()); }
for (i64 i = 0; i < 3; i++) { n = U::work(n); }
print("end " + n.toString());
```
- Erwartet: `FailError: dtor` bricht das Programm am Ende des Bereichs ab (Exit-Code 2, kein `catch`, kein weiterer Code).
- Beobachtet: alle drei geben „caught 1“, „work 0“ … „work 2“, „end 3“ aus und enden erst danach mit `FailError: dtor`, Exit-Code 2.
  Beim Pool bricht nativ richtig ab; cresc und cresi laufen nach `p.wait()` weiter („end“, ohne die Exception E(1) zu werfen).
- Vorschlag: Ergebnis von `rt_drop` kombinieren (wie `rt_combine` in `sync_pool_wait`) und bei `fatal_pending` abwickeln.
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.sync.Scope;
class E : Exception { public: i64 k; constructor(i64 k) : base("e") { this.k = k; } destructor() { if (k == 2) { fail("dtor"); } } }
class U { public: static i64 work(i64 n) { print("work " + n.toString()); return n + 1; } }
i32 main(string[] args) {
    i64 n = 0;
    try {
        Thread::scope((mut Scope s) => {
            s.spawn(own () => { throw new E(1); });
            s.spawn(own () => { throw new E(2); });
        });
    } catch (E e) { print("caught " + e.k.toString()); }
    for (i64 i = 0; i < 3; i++) { n = U::work(n); }
    print("end " + n.toString());
    return 0;
}
```
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.sync.ThreadPool;
class E : Exception { public: i64 k; constructor(i64 k) : base("e") { this.k = k; } destructor() { if (k == 2) { fail("dtor"); } } }
i32 main(string[] args) {
    ThreadPool p = ThreadPool::open(1);
    p.start(own () => { throw new E(1); });
    p.start(own () => { throw new E(2); });
    try { p.wait(); } catch (E e) { print("caught " + e.k.toString()); }
    print("end");
    return 0;
}
```

<a id="pb-104"></a>
#### PB-104 Der Abbruch eines Threads schneidet gerade laufende Destruktoren und `finally`-Blöcke ab; die Felder des Objekts werden dann gar nicht mehr freigegeben

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Wie entschieden: keine Abbruchstelle in Destruktoren und `finally`-Blöcken, auch nicht in dem, was sie aufrufen, und nicht in der Freigabe der Felder (R-16.6). In `cresc` waren außerdem die Zweige von `if` Abbruchstellen; das ist entfallen. Test `l83`.
- Schwere: **mittel** · Betrifft: alle
- Art: Lücke mit Folgen (alle drei Umsetzungen gleich)
- Regel/Stelle: R-16.6 („jeder andere Thread wird an seiner nächsten Abbruchstelle abgebrochen: einem Methodenaufruf … Destruktoren und `finally`-Blöcke laufen“), R-9.14. Nicht geregelt ist, was gilt, wenn der Thread den
  Destruktor oder `finally`-Block in diesem Augenblick ganz normal ausführt. Nativ ist schon der Eintritt in den Destruktor eine Abbruchstelle (`rt_enter("R.destructor")`), und `destruct` (`cres_rt.c:2587–2624`) gibt
  nach einem Fehlerstatus die Felder nicht mehr frei (`if (!st)`).
- Programm (drei Fassungen, dazu ein Skript, das den Lauf viele Male wiederholt): Fünf Threads legen in einer Schleife ein Objekt an und geben es frei; Konstruktor und Destruktor zählen mit
  `AtomicI64`. Ein weiterer Thread ruft `fail`. Ein vor allen Threads angelegtes Objekt gibt am Ende den Zählerstand aus.
- Erwartet: Für jedes fertig angelegte Objekt ist der Destruktor ganz gelaufen, der Stand ist 0.
- Beobachtet (`dtorcancel`): Stand 1 bis 5 nativ in 48 von 80, cresi in 34 von 40, cresc in 32 von 40 Läufen. Mit einem Destruktor aus mehreren Aufrufen und einem Feld mit eigenem Destruktor: Der Destruktor hört nach dem ersten Aufruf auf („cut off in destructor: 1..3“) und die
  Destruktoren der Felder laufen nicht („inner alive: 1..4“). `fincancel`: `finally`-Blöcke hören in der Mitte auf (nativ 79 von 90 Läufen, cresc 12 von 12).
- Folge: Aufräumarbeiten (temporäre Datei löschen, Sperrdatei entfernen, Verbindung ordentlich schließen) fallen je nach Zeitpunkt aus, obwohl die Regel sie zusagt.
- Frage/Vorschlag: In R-16.6 festlegen, dass in einem Destruktor und in einem `finally`-Block keine Abbruchstelle liegt (der Abbruch kommt an der ersten danach), oder ausdrücklich erlauben, dass sie abgeschnitten werden.
- Programm `dtorcancel` (Argument: Schleifendurchläufe bis `fail`, je Lauf ein anderer Wert, z. B. 1000 bis 200000):
```
using cres.sync.Thread;
using cres.sync.AtomicI64;
class R { public: AtomicI64 live; constructor(AtomicI64 l) { this.live = l.clone(); discard live.add(1); } destructor() { discard live.add(-1); } }
class Report { public: AtomicI64 live; constructor(AtomicI64 l) { this.live = l.clone(); } destructor() { print("live " + live.load().toString()); } }
class W { public:
    static void run(AtomicI64 l) { while (true) { R r = new R(l); } }
}
i32 main(string[] args) {
    i64 spin = args.length > 0 ? i64::parse(args[0]) : 1000;
    AtomicI64 live = AtomicI64::open(0);
    Report rep = new Report(live);
    Thread[] ts = [];
    for (i64 k = 1; k < 6; k++) { AtomicI64 c = live.clone(); ts.push(Thread::spawn(own () => W::run(c))); }
    ts.push(Thread::spawn(own () => { i64 x = 0; for (i64 i = 0; i < spin; i++) { x = (x + i) % 1000; } fail("stop"); }));
    for (mut Thread t : mut ts) { t.join(); }
    return 0;
}
```
- Programm `fincancel` (Argument ebenso):
```
using cres.sync.Thread;
using cres.sync.AtomicI64;
class U { public: static i64 nop(i64 x) { i64 y = 0; for (i64 i = 0; i < 20; i++) { y += x * i; } return y; } }
class Report { public: AtomicI64 t; AtomicI64 b; AtomicI64 e; constructor(AtomicI64 t, AtomicI64 b, AtomicI64 e) { this.t = t.clone(); this.b = b.clone(); this.e = e.clone(); }
    destructor() { print("finally skipped: " + (t.load() - b.load()).toString() + ", cut off: " + (b.load() - e.load()).toString()); } }
class W { public:
    static void run(AtomicI64 t, AtomicI64 b, AtomicI64 e) {
        while (true) {
            try { discard t.add(1); discard U::nop(1); } finally { discard b.add(1); discard U::nop(3); discard U::nop(4); discard e.add(1); }
        }
    }
}
i32 main(string[] args) {
    i64 spin = args.length > 0 ? i64::parse(args[0]) : 1000;
    AtomicI64 t = AtomicI64::open(0); AtomicI64 b = AtomicI64::open(0); AtomicI64 e = AtomicI64::open(0);
    Report rep = new Report(t, b, e);
    Thread[] ts = [];
    for (i64 k = 1; k < 6; k++) { AtomicI64 t1 = t.clone(); AtomicI64 b1 = b.clone(); AtomicI64 e1 = e.clone(); ts.push(Thread::spawn(own () => W::run(t1, b1, e1))); }
    ts.push(Thread::spawn(own () => { i64 x = 0; for (i64 j = 0; j < spin; j++) { x = (x + j) % 1000; } fail("stop"); }));
    for (mut Thread q : mut ts) { q.join(); }
    return 0;
}
```

<a id="pb-105"></a>
#### PB-105 `Map.put`: wirft `hash()`/`equals()`, werden Schlüssel und Wert in verschiedener Reihenfolge freigegeben

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** Behält `put`, `getOrPut` oder `add` nichts, enden der Wert und dann der Schlüssel, in allen dreien (R-13.17). Test: Kapitel 13, Laufzeit `l297`; `l277` ist an die Reihenfolge angepasst.
- Schwere: **mittel** · Betrifft: verschieden
- Art: Implementierungsfehler (Umsetzungen verschieden)
- Regel/Stelle: R-13.17 mit der Freigabe von Parametern in umgekehrter Reihenfolge (Kapitel 9, Zeile 79; Kernkalkül E-Aufruf); `SortedMap.put` (Cres-Quelltext) gibt überall erst den Wert, dann den Schlüssel frei.
- Programm:
```
using cres.collections.Map;
class K { public: import Hashable; import Equatable<K>; destructor() { print("~k"); } nodiscard override i64 hash() { throw new Exception("hash"); } nodiscard override bool equals(K o) { return true; } }
class V { public: destructor() { print("~v"); } }
i32 main(string[] args) { Map<K, V> m = new Map<K, V>(); try { m.put(new K(), new V()); } catch (Exception e) { print(e.message); } return 0; }
```
- Erwartet: `~v`, `~k`, `hash` (erst `value`, dann `key`)
- Beobachtet: cresc `~v ~k hash`; cresi und nativ `~k ~v hash`.
- Vorschlag/Frage: in C-Laufzeit und `cresi` die Reihenfolge der Freigabe umdrehen.

<a id="pb-106"></a>
#### PB-106 nativ: wirft `hash()` in `intersect`/`unite`/`subtract` beim Eintragen, geht der Eintrag verloren (kein Destruktor)

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** Das Programm des Befunds wird inzwischen abgelehnt (`T : Copyable`). Der Kern, ein `hash()`, das mitten in einer Operation wirft, verliert nichts mehr; seit `hash` je Operation einmal läuft (R-13.17), kann das Eintragen danach nicht scheitern. Test: Kapitel 13, Laufzeit `l298`.
- Schwere: **mittel** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ)
- Regel/Stelle: R-13.18, Kapitel 5 (jede Freigabe genau einmal); `cres_rt.c:6400–6404`: `x = rt_own_copy(…)` erhöht den Zähler, bei `rt_hash(&hv, x) != 0` kehrt `appendEntry` ohne `rt_drop(x)` zurück.
- Programm:
```
using cres.collections.Set;
class Sw { public: i64 n = -1; }
class P { public: import Hashable; import Equatable<P>; i64 n; shared Sw sw; constructor(i64 n, shared Sw sw) { this.n = n; this.sw = sw; } destructor() { print("~" + n.toString()); }
  nodiscard override i64 hash() { shared Sw s = sw; if (s.n > 0) { s.n = s.n - 1; } if (s.n == 0) { throw new Exception("hash"); } return n; } nodiscard override bool equals(P o) { return n == o.n; } }
i32 main(string[] args) {
    shared Sw sw = new Sw();
    { Set<P> a = new Set<P>(); Set<P> b = new Set<P>(); a.add(new P(1, sw)); b.add(new P(1, sw));
      sw.n = 2; try { Set<P> c = a.intersect(b); print("ok"); } catch (Exception e) { print(e.message); } sw.n = -1; }
    print("ende");
    return 0;
}
```
- Erwartet: `hash`, `~1`, `~1`, `ende` (beide Objekte werden freigegeben; so cresc und cresi)
- Beobachtet: nativ und ASan-Bau `hash`, `~1`, `ende`: Das Objekt aus `a` wird nie freigegeben (sein Destruktor läuft nicht).
- Vorschlag/Frage: Hash vor der Kopie berechnen (wie cresc/cresi).

<a id="pb-107"></a>
#### PB-107 cresi: wirft der zweite Aufruf von `hash()` beim Eintragen, gehen Schlüssel und Wert verloren

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** `cresi` gibt bei einem Fehler in `hash` oder `equals` beide übergebenen Werte frei. Tests: Kapitel 13, Laufzeit `l297`, `l298`.
- Schwere: **mittel** · Betrifft: cresi
- Art: Implementierungsfehler (nur cresi)
- Regel/Stelle: Kapitel 5 I-1; R-13.17/R-13.18; cresc und nativ geben sie frei. `cres-compiler/interp/src/compiler/interp/Natives.cres:1981–1982` (`addOne` ruft `addToIndex` ohne `try`; bei Objekten rechnet `addToIndex` den Hash ein zweites Mal), ebenso in `put`.
- Programm: (`Map.put` ebenso; dort gehen Schlüssel und Wert verloren)
```
using cres.collections.Set;
class Sw { public: i64 n = -1; }
class P { public: import Hashable; import Equatable<P>; i64 n; shared Sw sw; constructor(i64 n, shared Sw sw) { this.n = n; this.sw = sw; } destructor() { print("~" + n.toString()); }
  nodiscard override i64 hash() { shared Sw s = sw; if (s.n > 0) { s.n = s.n - 1; } if (s.n == 0) { throw new Exception("hash"); } return n; } nodiscard override bool equals(P o) { return n == o.n; } }
i32 main(string[] args) {
    shared Sw sw = new Sw(); Set<P> a = new Set<P>();
    sw.n = 2; try { a.add(new P(2, sw)); print("ok"); } catch (Exception e) { print(e.message); } sw.n = -1;
    print("ende");
    return 0;
}
```
- Erwartet: `~2`, `hash`, `ende`, wie cresc und nativ
- Beobachtet: cresi d/r: `hash`, `ende` – der Destruktor läuft nie; `cresi --check`: `Internal error (invariant checking): I-1: P has 0 own references and 0 shared references`, Exit 3. Auch über `toSet()` einer Kette.
- Weitere Wege (Ausnahme beim k-ten Aufruf, je mit Zähler lebender Objekte): die Kettenoperationen `toSet`, `countBy` und `groupBy` mit Objekten als Schlüssel verlieren in cresi das Objekt, dessen zweiter `hash()`-Aufruf wirft.
- Vorschlag/Frage: den schon berechneten Hash verwenden oder den Aufruf mit `dropTaken` absichern.

<a id="pb-108"></a>
#### PB-108 `for ((K k, shared D x) : m)`: ein Teil vom Typ `shared D` ist für den ganzen Durchlauf lesend gesperrt; jede Änderung über `x` wird angenommen und endet immer mit BorrowError

- **Stand 24.12.2026: behoben, eingecheckt als b3c9d5dd.** Ein Teil `shared D x` hält einen eigenen Verweis und sperrt nichts, in Schleifen und Ketten; `D x` sperrt lesend, und beide Prüfer lehnen Änderungen ab (R-8.23, R-4.35, R-13.113, Kalkül). Tests: Kapitel 8 `l183`, `l185`, `n416`, Kapitel 13 `l304`. Fehlerkatalog: `cgen-shared-part-borrowed`, `vml-shared-part-borrowed`.
- Schwere: **mittel** · Betrifft: Regel, alle
- Art: Widerspruch/Lücke in der Spezifikation mit Folgen (alle Umsetzungen gleich)
- Regel/Stelle: Cres Ownership Core Calculus.de.md:351: „`for (shared T x : xs)` hält einen eigenen Verweis und sperrt wie jede `shared`-Variable nur, solange etwas aus `x` geliehen ist.“ Dagegen R-8.23 (Cres Statements and Expressions.de.md:111) und R-4.35 (Cres Types.de.md:207): In der Zerlegung bindet jeder Teil außer Grundtyp und `string` „als `ref`“, auch wenn `shared D x` geschrieben ist. Die Prüfer sehen in `x` einen `shared`-Verweis und erlauben `x.chg()`, `x.n += …` (über einen `shared`-Verweis ist das Objekt veränderbar, V-1); zur Laufzeit gilt `x` als `ref D` mit Lesesperre.
- Programm 1 (Werte einer Map ändern, ein übliches Muster):
```
using cres.collections.Map;
class D { public: string n; constructor(string n) { this.n = n; } void chg() mut { n += "m"; } }
i32 main(string[] args) { Map<i64, shared D> m = new Map<i64, shared D>(); m.put(1, new D("a")); for ((i64 k, shared D x) : m) { x.chg(); print(x.n); } return 0; }
```
- Programm 2 (Vektor aus Tupeln):
```
class D { public: string n; constructor(string n) { this.n = n; } }
i32 main(string[] args) { (shared D, i64)[] v = [(new D("a"), 1), (new D("b"), 2)]; for ((shared D x, i64 k) : v) { x.n += "f"; print(x.n); } return 0; }
```
- Programm 3 (auch eine eigene Kopie des Verweises hilft nicht):
```
class D { public: string n; constructor(string n) { this.n = n; } void chg() mut { n += "m"; } }
i32 main(string[] args) { (shared D, i64)[] v = [(new D("a"), 1)]; for ((shared D x, i64 k) : v) { shared D y = x; y.chg(); print(y.n); } return 0; }
```
- Programm 4 (Kette mit zwei Teilen; ebenso `v.seq().unpack().forEach((shared D x, i64 k) => { x.chg(); })`):
```
class D { public: string n; constructor(string n) { this.n = n; } void chg() mut { n += "m"; } }
i32 main(string[] args) { shared D[] v = [new D("a"), new D("b")]; for ((i64 i, shared D x) : v.seq().enumerate()) { x.chg(); print(i.toString() + x.n); } return 0; }
```
- Zum Vergleich Programm 5 (ohne Zerlegung, richtig: `afg`, `bfg`):
```
class D { public: string n; constructor(string n) { this.n = n; } }
class U { public: static void run(Func<void> f) { f(); } }
i32 main(string[] args) { shared D[] v = [new D("a"), new D("b")]; for (shared D x : v) { x.n += "f"; U::run(() => { x.n += "g"; }); print(x.n); } return 0; }
```
- Erwartet: wie Programm 5, also Programm 1 `am`; oder eine Ablehnung durch die Prüfer. Beobachtet: beide Prüfer nehmen alles an; cresc, cresi (auch chk) und nativ, debug und release: Exit 2, `BorrowError: The shared object is locked for reading`, nicht fangbar. `var x` statt `shared D x` ebenso. `(shared D x, i64 k) = (…);` als Deklaration ist richtig.
- Vorschlag/Frage: Ein Teil, der als `shared T` geschrieben ist (oder mit `var` diesen Typ hat), sollte wie die einfache Schleifenvariable einen eigenen Verweis halten; mit `D x` bleibt die Lesesperre, und die Prüfer lehnen Änderungen ab.

<a id="pb-109"></a>
#### PB-109 Wirft der Destruktor eines Zwischenwerts, geht der gerade berechnete Wert der Deklaration verloren

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** In `cresi` beginnen die Variablen einer Deklaration (auch einer Zerlegung), bevor ihre Zwischenwerte enden (`closeTemps`, `dropTemps`). Dazu gehört der Wert eines Feldinitialisierers oder eines Lambdas aus einem Ausdruck, der verloren ging, wenn danach ein Zwischenwert scheiterte (`cresi` beide, nativ das Lambda, `cresc` beide). Tests: Kapitel 5, Laufzeit `l185`, `l186`, `l188`, `l189`. Fehlerkatalog: `vml-variables-after-temporaries` (nur die einfache Deklaration: der alte Ablauf bei der Zerlegung zeigt sich am heutigen Stand an keinem Test mehr), `both-lambda-result-lost`.
- Schwere: **niedrig** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-9.12, R-9.14 („Variablen werden freigegeben“). Ursache VmLower.cres:1614–1629 (`local`) und 1661 (`tupleDecl`): `endTemps` läuft, bevor die Variable eingetragen ist.
- Programm:
```
class R { public: destructor() { print("d1"); } }
class T { public: destructor() { throw new Exception("t"); } R mk() { return new R(); } }
i32 main(string[] args) { R r = new T().mk(); return 0; }
```
- Erwartet: `d1` vor der Meldung `DestructorError` (Exit 2). Beobachtet: cresc, nativ mit `d1`; cresi ohne. Folgenarm, weil das Programm ohnehin endet.
- Programm (Zerlegung; erwartet `d1` vor der Meldung `DestructorError`, cresi ohne `d1`):
```
class R { public: string n; constructor(string n) { this.n = n; } destructor() { print("d" + n); } }
class T { public: destructor() { throw new Exception("t"); } R mk() { return new R("1"); } }
i32 main(string[] args) { try { (R r, i32 k) = (new T().mk(), 5); print("no"); } catch (Exception e) { print("c " + e.message); } print("end"); return 0; }
```

<a id="pb-110"></a>
#### PB-110 Wirft ein Destruktor, bleiben die übrigen Felder und die Basisklasse des Objekts, bei `clear()` auch die übrigen Elemente liegen; die Regeln sagen dazu nichts

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** Nach dem ersten Programmfehler beim Aufräumen laufen die Destruktoren der Basisklassen und enden alle übrigen Felder, Teile, Elemente, Zwischenwerte und Variablen, auch bei `clear()` und nach einem abgebrochenen Konstruktor; eine ersetzte Exception wird freigegeben. Erst der zweite Fehler beendet sofort. R-9.12, R-9.14 und V-7 ergänzt. Tests: Kapitel 9, Laufzeit `l33`, `l34`, `l35`, `l36`; Kapitel 13, Laufzeit `l302`, `l303`. Fehlerkatalog: `cgen-constructor-cleanup-stops`.
- Schwere: **niedrig** · Betrifft: Regel, alle
- Art: Lücke (alle drei Umsetzungen gleich)
- Regel/Stelle: R-9.12 (Verlässt eine Exception einen Destruktor, ist das ein Programmfehler), R-9.14 („wie in R-9.11 aufgeräumt: Variablen werden freigegeben, Destruktoren … laufen“; „endet … sofort“ gilt nur für einen *weiteren* Fehler beim Aufräumen), V-7. Ursache cresi: `ByteRuntime.cres:764–797` (`destructObject` bricht nach dem gescheiterten Rumpf ab), `ByteRuntime.cres:665–680` (Freigabe eines ganzen Vektors läuft weiter), `ByteRuntime.cres:358–372` (`merge` lässt die ersetzte Exception liegen).
- Programm 1 (Felder und Basisklasse):
```
class A { public: Fld g = new Fld("g"); destructor() { print("~A"); } }
class B : A { public: Fld f = new Fld("f"); destructor() { print("~B"); throw new Exception("B"); } }
class Fld { public: string n; constructor(string n) { this.n = n; } destructor() { print("~Fld " + n); } }
i32 main(string[] args) {
    Fld z = new Fld("z");
    { B b = new B(); }
    print("nie");
    return 0;
}
```
- Programm 2 (`clear`):
```
class Foo { public: i64 v; constructor(i64 v) { this.v = v; } destructor() { print("~" + v.toString()); if (v == 2) { throw new Exception("d2"); } } }
i32 main(string[] args) {
    Foo[] f = [new Foo(1), new Foo(2), new Foo(3)];
    f.clear();
    print("nach " + f.length.toString());
    return 0;
}
```
- Programm 3 (ersetzte Exception):
```
class E : Exception { public: constructor(string m) : base(m) { } destructor() { print("~E"); } }
class D { public: destructor() { print("~D"); i64[] v = []; print(v[0].toString()); } }
i32 main(string[] args) {
    try { D d = new D(); throw new E("m"); } catch (Exception e) { print("nie"); }
    return 0;
}
```
- Erwartet: Nach R-9.14 räumt das Programm nach dem ersten Fehler auf. Naheliegend wäre 1: `~B`, `~Fld f`, `~A`, `~Fld g`, `~Fld z`; 2: `~1`, `~2`, `~3`; 3: `~D`, `~E`. Festgelegt ist es nicht.
- Beobachtet (cresc, cresi, nativ, debug und release gleich, Exit 2): 1: `~B`, `~Fld z`, `DestructorError: An exception escaped a destructor: B`; die Destruktoren von `f`, `A` und `g` laufen nie. 2: `~1`, `~2`, `DestructorError: … d2`; `~3` läuft nie. Endet stattdessen der Block, in dem der Vektor steht (`{ Foo[] f = [new Foo(1), new Foo(2), new Foo(3)]; }` statt `f.clear()`), laufen `~1`, `~2`, `~3` und danach dieselbe Meldung. 3: `~D`, `IndexError: Index 0 is outside 0..0`; `~E` läuft nie.
- Vorschlag/Frage: In R-9.12 oder R-9.14 festlegen, ob ein Objekt, dessen Destruktor scheitert, seine Teile noch freigibt, und `clear()` und das Blockende gleich behandeln.

<a id="pb-111"></a>
#### PB-111 Stacküberlauf: im Debugmodus und in cresc/cresi laufen Destruktoren und `finally`-Blöcke, die eine Methode rufen, nicht mehr

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** Nach einem Stacküberlauf gilt eine um 1000 Aufrufe höhere Grenze, Destruktoren und `finally` laufen (R-9.14, R-12.10). Die Meldung heißt überall `X: …; during cleanup also Y: …`. Test: Kapitel 12, Laufzeit `l50`; `l26` angepasst.
- Schwere: **niedrig** · Betrifft: verschieden
- Art: Ungenauigkeit / Umsetzungen verschieden
- Regel/Stelle: R-12.10 („Aufgeräumt wird, soweit es noch möglich ist“), R-9.14. Ursache: `cres-compiler/runtime/cres_rt.c:1038–1046` (`rt_enter_slow`: die Grenze 12 000 gilt auch beim Abwickeln; nach dem Überlauf scheitert der erste Aufruf in einem Destruktor an derselben Tiefe, das ist ein zweiter Programmfehler, und R-9.14 beendet das Programm sofort). Der Releasemodus rückt die Grenze dafür um 16 MB (`RT_STACK_UNWIND`, c:1059; M31: „damit Destruktoren und finally-Blöcke beim Abwickeln laufen“); der Zähler im Debugmodus, cresc (`MAX_DEPTH`) und cresi tun das nicht.
- Programm:
```
class R { public: i64 n; constructor(i64 n) { this.n = n; } destructor() { K::count(n); } }
class K {
public:
    static void count(i64 n) { if (n < 3) { print("frei " + n.toString()); } }
    static i64 deep(i64 n) { R r = new R(n); return deep(n + 1) + r.n; }
}
i32 main(string[] args) { print("vor"); print(K::deep(0).toString()); return 0; }
```
- Erwartet: wie im Releasemodus `vor`, `frei 2`, `frei 1`, `frei 0`, dann die Meldung.
- Beobachtet: nativ release so; nativ debug, cresc, cresi (beide Modi): kein Destruktor läuft, Meldung `StackOverflowError: More than 12000 nested calls; beim Aufräumen außerdem StackOverflowError: More than 12000 nested calls`. Ein Destruktor weit oben im Stapel (Datei schließen, Sperre lösen) entfällt damit ebenfalls. Der Zusatz „beim Aufräumen außerdem“ ist deutsch, die übrigen Meldungen sind englisch (`cres_rt.c:655, 726`; `VmExec.cres:3308`).
- Vorschlag: die Grenze nach dem ersten Überlauf auch im Zähler anheben (z. B. um 1000 Aufrufe).

<a id="pb-112"></a>
#### PB-112 Freigabezeitpunkt des geteilten Empfängers verschieden, wenn ein späterer Operand sein Feld ersetzt

- **Stand 24.12.2026: behoben, eingecheckt als c2bbe288.** Ein Verweis, den ein Empfänger, Argument oder Vergleich durch ein `shared`-Feld oder -Element festhält, lebt überall bis zum Ende der Anweisung oder Bedingung (V-2). `PlaceRt.changesLater` sagt nativ und in `cresi`, wo er entfallen darf, weil der Halter nicht mehr wechseln kann; `cresc` war richtig. Tests: Kapitel 5, Laufzeit `l187`, `l191`. Fehlerkatalog: `both-held-reference-ends-early`.
- Schwere: **niedrig** · Betrifft: verschieden
- Art: Ungenauigkeit; Umsetzungen verschieden
- Regel/Stelle: V-2 und Kapitel 5 „Sperren für Pfade“ („hält der Compiler … in einer eigenen Variable“, „So lange bleibt es auch am Leben“ für den Aufruf); wann diese Variable endet, steht nirgends. Ursache: `PlaceRt.cres:289-301` (`keepRef` nein bei Feld von `this`, ja bei zwei `shared`-Verweisen)
- Programm (ebenso mit einem Element):
```
class Box { public: string n; constructor(own string s) { n = s; } i32 gv() { return 1; } destructor() { print("~" + n); } }
class M { public: shared Box h = new Box("alt"); constructor() { } i32 ci() mut { h = new Box("neu"); print("ersetzt"); return 1; }
    void go() mut { i32 x = h.gv() + ci(); print(x.toString()); } }
i32 main(string[] args) { M m = new M(); m.go(); return 0; }
```
- Erwartet: überall dieselbe Reihenfolge
- Beobachtet: cresc `ersetzt ~alt 2 ~neu` (bis zum Ende der Anweisung gehalten), cresi und nativ `~alt ersetzt 2 ~neu`. Bei `q.b.gv() + ci()` über zwei `shared`-Felder halten alle drei bis zum Ende der Anweisung
- Vorschlag/Frage: V-2 ergänzen (Ende der Anweisung wie F-12 für Ziele, oder Ende des Aufrufs) und angleichen
- Programme zu den weiteren Formen:
  - Empfänger ist ein Element: cresc `geleert`, `~alt`, `2`; cresi und nativ `~alt`, `geleert`, `2`
```
class Box { public: string n; constructor(own string s) { n = s; } i32 gv() { return 1; } destructor() { print("~" + n); } }
class M { public: shared Box[] h = []; constructor() { h.push(new Box("alt")); } i32 ci() mut { h.clear(); print("geleert"); return 1; }
  void go() mut { i32 x = h[0].gv() + ci(); print(x.toString()); } }
i32 main(string[] args) { M m = new M(); m.go(); return 0; }
```
  - Pfad über zwei `shared`-Felder: alle drei `~Q`, `ersetzt`, `~alt`, `2`, `~Q`, `~alt`, das Objekt wird also bis zum Ende der Anweisung gehalten
```
class Box { public: string n; constructor(own string s) { n = s; } i32 gv() { return 1; } destructor() { print("~" + n); } }
class Q { public: shared Box b = new Box("alt"); constructor() { } destructor() { print("~Q"); } }
class M { public: shared Q q = new Q(); constructor() { } i32 ci() mut { q = new Q(); print("ersetzt"); return 1; }
  void go() mut { i32 x = q.b.gv() + ci(); print(x.toString()); } }
i32 main(string[] args) { M m = new M(); m.go(); return 0; }
```

<a id="pb-113"></a>
#### PB-113 Reihenfolge der Freigabe von Elementen steht nirgends; `Map`/`Set` geben am Blockende rückwärts, bei `clear()` vorwärts frei

- **Stand 24.12.2026: behoben, eingecheckt als 24f4f4b8.** Die Reihenfolge ist jetzt für alle Sammlungen festgelegt, und zwar so, wie alle drei Laufzeiten schon gerechnet haben: V-7 nennt sie für Tupel, Enum-Daten, erfasste Werte, Vektoren und feste Arrays, R-13.17, R-13.18, R-13.32, R-13.120, R-13.121 und R-13.123 für die Sammlungen der Bibliothek, auch den Unterschied zwischen `clear()` und dem Ende der Sammlung bei `Map` und `Set`. Tests: Kapitel 5, Laufzeit `l181`; Kapitel 13, Laufzeit `l236`.
- Schwere: **niedrig** · Betrifft: Regel
- Art: Lücke
- Regel/Stelle: V-7 (Kapitel 5) nennt nur Variablen und Felder; R-13.32 legt die Reihenfolge für `Deque` fest („von vorn nach hinten“), für `T[]`, `Map`, `Set`, `SortedMap`, `SortedSet` gibt es keine Angabe. Determinismus V-13.2.
- Programm: (mit `Set`, `SortedMap`, `SortedSet`, `Deque` und Neuzuweisung ebenso geprüft)
```
using cres.collections.Map; using cres.collections.Deque;
class P { public: i64 n; constructor(i64 n) { this.n = n; } destructor() { print("~" + n.toString()); } }
i32 main(string[] args) {
    { P[] v = []; for (i64 i = 1; i < 4; i++) { v.push(new P(i)); } print("Vektor"); }
    { Map<i64, P> m = new Map<i64, P>(); for (i64 i = 1; i < 4; i++) { m.put(i, new P(i)); } print("Map"); }
    Map<i64, P> c = new Map<i64, P>(); for (i64 i = 1; i < 4; i++) { c.put(i, new P(i)); } print("Map clear"); c.clear();
    return 0;
}
```
- Beobachtet (alle Umsetzungen gleich): Blockende und Neuzuweisung: Vektor, Deque, SortedMap, SortedSet `~1 ~2 ~3`, aber `Map` (Schlüssel wie Werte) und `Set` `~3 ~2 ~1`; nach `clear()` alle `~1 ~2 ~3`.
- Vorschlag/Frage: Reihenfolge festlegen (und `Map`/`Set` am Blockende an `clear()` angleichen) oder ausdrücklich offen lassen.

## Teil C – Nativer Code und C-Laufzeit

Diese Befunde zeigen sich nur in übersetzten Programmen. `cresc` und `cresi` rechnen richtig, wenn nichts anderes dabeisteht.

### C1 Falsche Werte

<a id="pb-114"></a>
#### PB-114 `++`/`--` in der Bedingung von `?:` ändert nativ schon gelesene Operanden, Argumente, Indizes und Ziele

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Ob eine Bedingung in `?:`, `&&`, `||` und `??` etwas ändert, prüft `natRuns` jetzt am Ausdruck (`++`, `--`, Aufruf, `new`); früher gelesene Operanden, Argumente, Indizes und Ziele werden dann vorher festgehalten (R-8.2, R-8.4, R-8.20), auch das Ziel von `v[k] = …`, `op=`, `insert`, `swap` und Argumente von Konstruktoren und Funktionswerten. Damit ist auch der Speicherfehler mit `new X(mut v)` in der Bedingung weg. Ein Generator (Operand × spätere Stelle × Typ) fand in einer Stichprobe von 1.091 Fällen keine Abweichung zwischen `cresc` und nativem Code. Tests: Kapitel 8, Laufzeit `l157`, `l158`; Fehlerkatalog `cgen-cond-changes-operand`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nativ; debug und release)
- Regel/Stelle: R-8.2, R-8.4, R-8.20; Ursache `CGen.cres:7428` (`natOk` für `cond` prüft nur die beiden Zweige, nicht die Bedingung)
  mit `CGen.cres:8513` (Bedingung über `cond()`, also mit beliebigen Wirkungen) und den Stellen, die einen mit `x` beginnenden
  C-Namen (native Variable) für unveränderlich halten: `CGen.cres:8628` (linker Operand), `natCallFor` (Argumente),
  `CGen.cres:10892` (`new`), `natExprStmt` 8895–8990 (`op=`, Index des Ziels), `natPush` 7639 (`insert`), `swap` 9004.
  Bei Feldern dasselbe, weil `natHasCall` das `++` nicht als Wirkung zählt.
- Programm:
```
class K { public: static i32 f(i32 a, i32 b, i32 c) { return a * 10000 + b * 100 + c; } }
i32 main(string[] args) {
    i32 i = 5;
    print(K::f(i, i++ > 0 ? 1 : 2, i).toString());   // 50106
    i32 j = 5;
    i32 q = j + (j++ > 0 ? 1 : 2) + j;
    print(q.toString());                              // 12
    i32[] v = [0, 0, 0];
    i32 k = 1;
    v[k] = (k++ > 0 ? 7 : 8);
    print(v[1].toString() + v[2].toString());         // 70
    return 0;
}
```
- Erwartet: `50106`, `12`, `70` (cresc, cresi; links nach rechts, Ziel vor der rechten Seite)
- Beobachtet: nativ `60106`, `13`, `07`; ebenso falsch: `j == (j++ > 0 ? 5 : 2)`, `i += (i++ > 0 ? 1 : 2)`, `s << (s-- > 0 ? 1 : 2)`,
  `return i - (i++ > 0 ? 1 : 0)`, `new P(i, i++ > 0 ? 1 : 2)`, `v.insert(k, k-- > 0 ? 3 : 4)`, `v.swap(p, p++ == 0 ? 3 : 2)`,
  Felder `v + (v++ > 0 ? 1 : 2) + v`, `b.v += (b.v++ > 0 ? 1 : 2)`.
- Vorschlag: `natOk` soll ein `cond` nur annehmen, wenn die Bedingung nichts ändert (`++`, `--`, Aufruf); sonst die schon gelesenen Operanden festhalten.
- Dazu (Speicherfehler): Mit `new X(mut v)` in der Bedingung zieht der Vektor um, während der native Weg schon einen Zeiger in ihn hält: `v[0].0 = (new X(mut v).ok ? 7 : 8);` (X fügt 100 Elemente an) schreibt nativ in freigegebenen Speicher; `n + (new F(mut n).ok ? 1 : 2)` ergibt 102 statt 2. Ursache zusätzlich `placeEx` (`CGen.cres:7252–7308`) und `natHasCall` (7774 kennt nur `call`, nicht `new`). `w[k++ == 0 ? 0 : 1] += 5` wertet den Index zweimal aus (8895 und 8899) und schreibt in das falsche Element.
- Vorschlag: `cond` nur dann nativ, wenn die Bedingung keine Wirkung hat (`PlaceRt::updates`, `runsCode`), sonst der allgemeine Weg.

<a id="pb-115"></a>
#### PB-115 Bit-Operation auf `ui32` als linker Operand oder Argument wird erst nach einem Aufruf rechts gelesen

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Literale erkennt `CGen` am Knoten, nicht mehr am Textanfang `((int64_t)`; `a & m` mit `ui32` wird vor einem Aufruf rechts gelesen, auch als Argument einer Methode, eines Konstruktors und eines Funktionswerts (R-8.2). Test: Kapitel 8, Laufzeit `l159`; Fehlerkatalog `cgen-operand-kept-by-text`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nativ; debug und release)
- Regel/Stelle: R-8.2; Ursache `CGen.cres:8628` und `CGen.cres:10892`, `natCallFor` (~8280): Ein C-Ausdruck, der mit
  `((int64_t)` beginnt, gilt als Literal und wird nicht festgehalten; `CGen.cres:8673` liefert für `&`, `|`, `^` auf `ui32`
  aber `((int64_t)((uint32_t)FELD op (uint32_t)…))`, also einen Ausdruck, der das Feld erst später liest.
- Programm:
```
class A {
public:
    ui32 a = 6;
    ui32 m = 7;
    ui32 bump() mut { a = 1; return 100; }
    ui32 f() mut { return (a & m) + bump(); }
}
i32 main(string[] args) { A a = new A(); print(a.f().toString()); return 0; }
```
- Erwartet: `106` (cresc, cresi)
- Beobachtet: nativ `101`; ebenso `S::add(a & m, bump())` (1100 statt 6100), `(a & m) == bump()`, `(a ^ m) * bump()`,
  `new P(a & 7, bump())`. Mit i32, i64, ui64, ui8, ui16 richtig.
- Vorschlag: „ist ein Literal“ am Syntaxbaum prüfen (`isPlainLiteral`), nicht am Textanfang `((int64_t)`.
- Dazu: ebenso bei Argumenten von Funktionswerten (`CGen.cres:8152`).
- Vorschlag: Literale am Knoten erkennen (`isIntLit`, `constOf`) statt am Text.

<a id="pb-116"></a>
#### PB-116 `s += f()` über string: nativ Use-after-free bzw. falscher Text, wenn die rechte Seite `s` neu belegt

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** `s += f()` hält den alten Text, sobald die rechte Seite etwas ausführt, auch bei lokalen Variablen und Feldern von `this` (R-8.20, R-8.4). Test: Kapitel 8, Laufzeit `l160`; Fehlerkatalog `cgen-compound-old-text`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nativ; debug und release)
- Regel/Stelle: R-8.20 (`x op= e` bedeutet `x = x op e`), R-8.4; Ursache `CGen.cres:6447–6455` (`assign`, zusammengesetzt): `cur` ist nur
  eine Sicht (`rv_view(*slot)`) auf den alten String; die rechte Seite gibt ihn frei. `s = s + f()` ist richtig (holdStr), und
  `assignRuns` hält den alten Wert, wird aber für lokale Variablen und bei `fixedPlace` (Feld von `this` oder einer Variablen) umgangen.
- Programm:
```
class K {
public:
    string f = "f";
    string chf() mut { f = "neu" + f; return "z"; }
    void run() mut { f += chf(); print(f); }
}
i32 main(string[] args) {
    K k = new K();
    k.f = "f" + args.length.toString();
    k.run();
    return 0;
}
```
- Erwartet: `f0z` (cresc, cresi)
- Beobachtet: nativ `zz` (Bytes des schon freigegebenen Strings); mit ASan heap-use-after-free in `rt_arith_slow` (cres_rt.c:3036).
  Ebenso `k.f += k.chf()`, lokal `s += K::chg(mut s)` (nativ `a0` statt `a0y`) und `s += K::call(() => { s = "neu" + s; return "y"; })`
  (nativ `yy` statt `a0y`). Mit Ganzzahlen und bei `v[0] += …` richtig.
- Vorschlag: den alten Text wie bei `s = s + f()` festhalten, sobald die rechte Seite einen Aufruf enthält.
- Vorschlag: den alten Text vor der rechten Seite wie in `assignRuns` halten (`rt_promote`, 9617–9621), wenn die rechte Seite etwas ausführt.

<a id="pb-117"></a>
#### PB-117 `f(args)` mit `f` als Feld: der Funktionswert wird erst nach den Argumenten gelesen

- **Stand 24.12.2026: überholt.** Die Programme des Befunds werden seit der Regel zu gebundenen Funktionswerten abgelehnt: `f(change())` mit einem Feld `f`, das `change` ersetzt, ist ein Fehler nach R-5.10 (beide Prüfer; Tests Kapitel 10 `n42` bis `n44`). Eine gültige Form, in der ein späteres Argument den Funktionswert ersetzt, habe ich nicht gefunden; der native Weg liest den Funktionswert trotzdem vor den Argumenten.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (crescc, debug und release)
- Regel/Stelle: R-8.2 (links nach rechts, der Funktionswert vor den Argumenten); Ursache: CGen.cres:8140–8204 (`natValueCall` setzt den
  Ort `fv` erst in den Aufruf ein, nachdem die Argumente gelaufen sind; `natValueCallOk` 8104 erlaubt Argumente mit Aufruf)
- Programm:
```
class A {
public:
    Func<i32, i32> f;
    i32 n = 3;
    constructor() { f = own (i32 x) => x + 1; }
    i32 change() mut { i32 k = n; f = own (i32 x) => x * 100 + k; return 1; }
    i32 go() mut { return f(change()); }
}
i32 main(string[] args) { A a = new A(); print(a.go().toString()); return 0; }
```
- Erwartet: 2 (der alte Funktionswert)
- Beobachtet: cresc und cresi 2, nativ 103; bei `void` `neu4` statt `alt1`. `this.f(change())`, eine Signatur mit `string` und eine lokale Variable sind richtig.
- Abgrenzung: PB-005 (Funktionswert während des Aufrufs freigegeben) betrifft alle drei Umsetzungen; hier rechnet nur nativ mit dem neuen Wert.
- Weitere Formen: auch mit einem Feld `shared Func<i32, i32> f` (R-4.53): `i32 a = f(ch(1));`, wobei `ch` das Feld `f` ersetzt, ergibt nativ 101 statt 2 (cresc/cresi richtig).
- Programme zu den weiteren Formen:
  - `void`: erwartet `alt1`; nativ `neu4`
```
class A {
public:
    Func<i32, void> f;
    i32 n = 3;
    constructor() { f = own (i32 x) => { print("alt" + x.toString()); }; }
    i32 change() mut { i32 k = n; f = own (i32 x) => { print("neu" + (x + k).toString()); }; return 1; }
    void go() mut { f(change()); }
}
i32 main(string[] args) { A a = new A(); a.go(); return 0; }
```
  - `shared Func` (gekürzt): erwartet `2101`; nativ `101101`
```
class C { public: shared Func<i32, i32> f; constructor() { f = own (i32 x) => x + 1; } i32 ch(i32 v) mut { f = own (i32 x) => x + 100; return v; }
    i32 go() mut { i32 a = f(ch(1)); i32 b = f(1); return a * 1000 + b; } }
i32 main(string[] args) { C c = new C(); print(c.go().toString()); return 0; }
```

<a id="pb-118"></a>
#### PB-118 Tupelzuweisung an Felder in einer Schleife: nativ veralteter Feldwert, Use-after-free

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Der Zwischenspeicher für Felder in Schleifen (`FC…`) beachtet Tupelziele, auch verschachtelte, und Orte hinter Klammern, `as`, einem Bereich oder einer Auswahl (`targetRebinds`, `rootIs`; R-8.4, R-8.22). Test: Kapitel 8, Laufzeit `l161`; Fehlerkatalog `cgen-field-cache-tuple-target`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nativ; debug und release)
- Regel/Stelle: R-8.4, R-8.18; Ursache `CGen.cres:5326` (`fieldCacheBegin`) mit `CGen.cres:3159` (`nameRebound`): Der
  Feld-Zwischenspeicher `FC<n>` (rv-Felder vor der Schleife geladen, wenn der Rumpf nichts aufruft) fragt mit `nameRebound`, ob
  das Feld in der Schleife neu belegt wird. `nameRebound` betrachtet nur `rootName(ziel)`; bei einem Tupelziel ist das "",
  also gilt das Feld als unverändert.
- Programm:
```
class A {
public:
    i64[] s = [1, 2];
    i64[] t = [3, 4];
    i64 run(i32 n) mut {
        i64 acc = 0;
        for (i32 i = 0; i < n; i++) {
            (s, t) = ([5, 6], [7, 8]);
            acc = acc * 10 + s[0];
        }
        return acc;
    }
}
i32 main(string[] args) { A a = new A(); print(a.run(3).toString()); return 0; }
```
- Erwartet: `555` (cresc, cresi)
- Beobachtet: nativ `IndexError: Index 0 is outside 0..0` (Exit 2), mit ASan heap-use-after-free (Lesen in `cres__N_…`, freigegeben
  von `rt_drop` in derselben Schleife). Mit `string`-Feldern (`(s, t) = (t, s); acc = acc + s;`) still falsch: nativ `xxxx` statt
  `yxyx`; mit `i32?`-Feld `111` statt `246`; `while` mit dynamischen Strings: ASan heap-use-after-free in `rt_str_concat`.
- Vorschlag: `nameRebound` (und `nameWritten`) Tupelziele rekursiv betrachten lassen.

<a id="pb-119"></a>
#### PB-119 Zwei `mut`-Argumente auf Elemente desselben Tupels in einem kompakten Vektor: nur das letzte wird geschrieben

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Ein `mut`-Argument auf ein Tupelelement in einem kompakten Vektor schreibt nach dem Aufruf nur dieses Element zurück, nicht das ganze Tupel (`rt_index_tup`; R-4.49, R-8.19). Gilt für Methoden, Konstruktoren, Funktionswerte, feste Längen, verschachtelte Vektoren und Texte; auch eine Nebenwirkung auf das Nachbarelement bleibt erhalten. Test: Kapitel 8, Laufzeit `l162`; Fehlerkatalog `cgen-tuple-elements-as-arguments`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ)
- Regel/Stelle: R-4.49 (Tupelelement als Ort), R-5.9/R-5.10 (verschiedene Elemente eines Tupels sind verschiedene Orte), Ursache `CGen.cres:1915-1941` (`mutArg`: je Argument eine eigene Zelle aus `rt_index_cell`, 6633-6644; nach dem Aufruf schreibt jede Zelle das GANZE Tupel zurück, die zweite überschreibt die Änderung der ersten)
- Programm:
```
class U { public: static void two(mut i32 a, mut i32 b) { a = a + 1; b = b * 2; } }
i32 main(string[] args) {
    (i32, i32)[] v = [(1, 2), (3, 4)];
    U::two(mut v[1].0, mut v[1].1);
    print($"{v[1].0} {v[1].1}");
    return 0;
}
```
- Erwartet: `4 8` (alle Prüfer nehmen das Programm an)
- Beobachtet: cresc und cresi `4 8`; nativ debug und release `3 8`. Ebenso `(string, i32, f64)[]` (nur das letzte Element geändert), `(i32, f64)[]`, mut-Methode, Konstruktor `new C(mut w[0].0, mut w[0].1)`, Funktionswert. Lokales Tupel, Tupelfeld, verschachteltes Tupel und zwei Felder eines Objekts sind richtig.
  Weitere Formen (mit ASan): `(string, string)[]` verliert die Änderung am ersten Element (`a0 b0?` statt `a0! b0?`, kein Speicherfehler), Arrays `(i32, i32)[2]` und `(i32,i32)[][]`; auch die Nebenwirkung eines Wert-Arguments auf das Nachbarelement geht verloren: `U::one(mut w[0].0, w[0].1++)` lässt `w[0].1` bei 6 statt 7, `U::one(mut w[0].0, U::inc(mut w[0].1))` rechnet mit dem alten Stand weiter (126 statt 152). `for (mut …)` über den Vektor ist richtig.
- Programme zu den weiteren Formen (cresc, cresi richtig; nativ debug und release falsch):
  - Methode: erwartet `6 12`; nativ `5 12`
```
class U { public: (i32, i32)[] v = [(1, 2), (3, 4)]; void two(mut i32 a, mut i32 b) { a = a + 1; b = b * 2; } }
i32 main(string[] args) { U u = new U(); (i32, i32)[] w = [(5, 6)]; u.two(mut w[0].0, mut w[0].1); print($"{w[0].0} {w[0].1}"); return 0; }
```
  - Konstruktor und Funktionswert: erwartet `6 12 18`, `7 24`; nativ `5 12 18`, `5 24`
```
class C { public: i32 s; constructor(mut i32 a, mut i32 b) { a = a + 1; b = b * 2; s = a + b; } }
i32 main(string[] args) { (i32, i32)[] w = [(5, 6)]; C c = new C(mut w[0].0, mut w[0].1); print($"{w[0].0} {w[0].1} {c.s}"); Func<mut i32, mut i32, void> f = own (mut i32 a, mut i32 b) => { a = a + 1; b = b * 2; }; f(mut w[0].0, mut w[0].1); print($"{w[0].0} {w[0].1}"); return 0; }
```
  - Texte: erwartet `a0! b0?`, `a0!? b0?!`; nativ `a0 b0?`, `a0? b0?`
```
class U { public: static void two(mut string a, mut string b) { a = a + "!"; b = b + "?"; } }
i32 main(string[] args) { (string, string)[] v = [("a" + args.length.toString(), "b" + args.length.toString())]; U::two(mut v[0].0, mut v[0].1); print($"{v[0].0} {v[0].1}"); U::two(mut v[0].1, mut v[0].0); print($"{v[0].0} {v[0].1}"); return 0; }
```
  - Wert-Argument mit Nebenwirkung auf das Nachbarelement: erwartet `66`, `11 7`, `152`, `19 8`; nativ `66`, `11 6`, `126`, `18 6`
```
class U { public: static i32 one(mut i32 a, i32 b) { a = a + b; return a * b; } static i32 inc(mut i32 a) { a = a + 1; return a; } }
i32 main(string[] args) { (i32, i32)[] w = [(5, 6)]; print(U::one(mut w[0].0, w[0].1++).toString()); print($"{w[0].0} {w[0].1}"); print(U::one(mut w[0].0, U::inc(mut w[0].1)).toString()); print($"{w[0].0} {w[0].1}"); return 0; }
```
  - Array `(i32, i32)[2]` und Vektor von Vektoren `(i32, i32)[][]` mit `mut v[0][1].0, mut v[0][1].1`: erwartet `4 8`; nativ `3 8`
```
class U { public: static void two(mut i32 a, mut i32 b) { a = a + 1; b = b * 2; } }
i32 main(string[] args) { (i32, i32)[2] v = [(1, 2), (3, 4)]; U::two(mut v[1].0, mut v[1].1); print($"{v[1].0} {v[1].1}"); return 0; }
```

<a id="pb-120"></a>
#### PB-120 `mut`-Argument mit einem Typ-Parameter als Typ: Änderung an einem Feld oder Element geht verloren

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** In allgemeinem Code entscheidet der Wert zur Laufzeit, in allen dreien und für jede Form des Arguments: Variable, Feld, Element, Tupelteil, Bindung `ref mut T`, Schleifenvariable `mut T`, Ergebnis `ref mut T` (R-8.19). `mut shared X` mit einem kopierbaren Wert verhält sich wie `mut X` (R-4.52). Liegt der Ort in einem geteilten Objekt, ist es für den Aufruf gesperrt. Regeltext: R-8.19, Aussage R-8.19/af, Kapitel 5 „Primitive Borrows“. Tests: Kapitel 8, Laufzeit `l163`, `l165`, `l166`; Fehlerkatalog `both-generic-mut-argument`, `cgen-version-mut-argument`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei, in verschiedenem Umfang; debug und release)
- Regel/Stelle: R-8.19, Kernkalkül „Primitive Borrows“, Entscheidung 24c („In generischem Code entscheidet der Wert zur Laufzeit: Ein
  `mut`-Argument mit einem Typparameter als Typ schreibt einen Grundwert oder `string` zurück“). Ursache nativ
  `CGen.cres:1949–1959` (`dynPlaceArg`): Zurückgeschrieben wird nur, wenn das Argument ein Aufruf oder eine Variable in einem
  rv-Platz ist; ein Feld (`a`), ein Element (`v[0]`) und ein Tupelteil (`t.0`) vom Typ `T` gehen als Kopie an den Aufruf (Aufrufstellen
  10757 und 11712). Fehlt ebenso in cresc und cresi.
- Programm:
```
class H { public: static i32 via<T>(mut T o, Func<mut T, i32> f) { return f(mut o); } }
class G<T : Copyable> {
public:
    T a;
    T[] v;
    constructor(T x) { a = x; v = [x, x]; }
    i32 f1(Func<mut T, i32> f) mut { return H::via(mut a, f); }
    i32 f4(Func<mut T, i32> f) mut { return f(mut v[1]); }
    i32 f6(Func<mut T, i32> f) mut { ref mut T r = mut v[0]; return H::via(mut r, f); }
}
i32 main(string[] args) {
    G<i32> g = new G<i32>(1);
    print(g.f1((mut i32 q) => { q += 3; return q; }).toString() + " " + g.a.toString());
    print(g.f4((mut i32 q) => { q += 3; return q; }).toString() + " " + g.v[1].toString());
    print(g.f6((mut i32 q) => { q += 3; return q; }).toString() + " " + g.v[0].toString());
    return 0;
}
```
- Erwartet: `4 4`, `4 4`, `4 4` (so ohne Generik, mit `i32` statt `T`)
- Beobachtet: cresc und cresi `4 1`, `4 1`, `4 4`; nativ `4 1`, `4 4`, `4 1`. Mit `T = string` gehen die Änderungen auch nativ bei
  `f(mut v[1])` und `f(mut t.0)` verloren; mit `T = (i32, string)` an `f(mut a)`/`f(mut v[1])` in cresc/cresi, nativ nicht.
- Vorschlag: im Prüfer/Program als Ort behandeln wie `ref mut T r = mut a; f(mut r)` und in allen drei Laufzeiten einen Ort übergeben.
- Dazu: Ursache in cresi `VmLower.cres` `mutDynArg` (gibt −1 zurück, wenn das Argument kein bloßer Name ist), gerufen aus `args` (4943) und `invokeValue` (5131). Mit einem Tupel als `T` geht in cresc und cresi eine Änderung an einem Element (`x.0 = 6` im gerufenen Lambda) auch dann verloren, wenn das Argument eine lokale Variable oder ein Parameter ist; nativ ist das richtig. Nativ verloren sind auch `ref mut T q = mut v;` und `for (mut T x : mut w)`, wenn die Variable danach an eine Mixin-Methode `upd(mut T x)` geht.

<a id="pb-121"></a>
#### PB-121 Spezialisierte Fassung: `mut o` vom Typ `T` an eine weitere generische Methode, Änderung geht nativ verloren

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Reicht eine Fassung für einen Grundtyp `mut o` weiter, schreibt sie den Endwert auch in ihre native Variable zurück, bei Methoden, virtuellen Methoden, Konstruktoren, Schleifenvariablen und lokalen Variablen (R-8.19). Test: Kapitel 8, Laufzeit `l164`; Fehlerkatalog wie PB-120.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ; debug und release)
- Regel/Stelle: R-8.19, Entscheidung 24c; Ursache `CGen.cres:1959` (`dynPlaceArg`: `… && !lookup(u.text).startsWith("x")`). In der
  Fassung `_S_i32` ist der Parameter `o` eine native C-Variable `x0`; `args` (10755) schreibt den Endwert nur bei einem Parameter
  mit Grundtyp (`mutPrimArg`) oder über `dynMutArg` zurück, hier trifft keins von beiden zu. Im C-Code von `outer` fehlt nach dem
  Aufruf `x0 = RN((A0)[0], RT_I32);`. Ohne Fassungen (`CRES_GEN_NOSPEC=1`) steht `rt_mut_back_dyn` da.
- Programm:
```
class H {
public:
    static i32 inner<T>(mut T o, Func<mut T, i32> f) { return f(mut o); }
    static i32 outer<T>(mut T o, Func<mut T, i32> f) { return H::inner(mut o, f); }
}
i32 main(string[] args) {
    i32 x = 1;
    print(H::outer(mut x, (mut i32 q) => { q += 3; return q; }).toString() + " " + x.toString());
    return 0;
}
```
- Erwartet: `4 4` (cresc, cresi)
- Beobachtet: nativ `4 1`. Ebenso in einer Schleife `for (mut T r : mut v) { s += H::inner(mut r, f); }` mit `T = i32`: nativ bleiben
  die Elemente unverändert (`9 12` statt `9 45`), und `ref mut T r = mut v[0]; H::inner(mut r, f)`. Mit `T = string` richtig.
  Genauso verloren geht die Änderung, wenn die Fassung `mut o` an einen Konstruktor (`new C<T>(mut o, f)`: `1` statt `4`), an eine
  virtuelle (`c.vf(mut o, f)`: `1 4` statt `4 4`, f64 `1.5` statt `3`) oder an eine gewöhnliche Methode einer generischen Klasse
  (`nv(mut o, f)`: `1 4` statt `4 4`) weiterreicht, und wenn eine lokale Variable `T y` so übergeben wird (`14` statt `112`).
- Vorschlag: in `args` nach dem Aufruf auch in eine native Variable zurückschreiben, wenn der Parametertyp in der Fassung ein Grundtyp wird.

<a id="pb-122"></a>
#### PB-122 for-each mit weiterem Elementtyp: Element wird nativ nicht umgewandelt (`f64?`, `f64` über `Set<i32>`)

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Schleifenvariablen werden in ihren Typ umgewandelt wie bei `T x = e;`: über Vektoren, Mengen, Maps, eigene `Iterable` und Tupelteile, auch in nullbare Typen (R-8.23, R-4.6). In `cresc` hielt die Variable `f64` über `f32[]` noch den `f32`-Wert (`0.1` statt `0.10000000149011612`), auch das ist behoben. Test: Kapitel 8, Laufzeit `l167`; Fehlerkatalog `cgen-loop-variable-type`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nativ; debug und release)
- Regel/Stelle: R-8.23, R-4.6; Ursache `CGen.cres:5629–5641` (`foreachStmt` wandelt nur bei einem Grundtyp als Deklarationstyp um,
  nicht bei `f64?`) und `CGen.cres:5771–5784, 5811–5818, 5853–5861` (`forIterable`: gar keine Umwandlung der Schleifenvariable)
- Programm:
```
using cres.collections.Set;
i32 main(string[] args) {
    i32[] v = [1, 2];
    for (f64? x : v) { if (x != null) { print((x / 4.0).toString()); } }
    Set<i32> s = new Set<i32>();
    s.add(3); s.add(4);
    f64 sum = 0.5;
    for (f64 x : s) { sum += x; }
    print(sum.toString());
    return 0;
}
```
- Erwartet: `0.25`, `0.5`, `7.5` (cresc, cresi)
- Beobachtet: nativ `0`, `0`, `0.5` (das Bitmuster der Ganzzahl wird als double gelesen); ebenso `for (f64? x : f32[])`,
  Map-Einträge `for ((i64? k, f64? v) : Map<i32, i32>)`, Tupelteile `for ((i64? a, f64? b) : (i32, f32)[])`.
- Vorschlag: die Schleifenvariable in `foreachStmt` und `forIterable` wie in `localVar` über `convertFrom` in den deklarierten Typ wandeln.

<a id="pb-123"></a>
#### PB-123 Vergleiche verschiedener Zahltypen mit NaN: `<=` und `>=` sind nativ `true`

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Vergleiche zwischen verschiedenen Zahltypen rechnen nativ im gemeinsamen Typ (R-4.12); ist einer der Operanden NaN, sind `<=` und `>=` jetzt `false` (R-4.17), auch in allgemeinem Code. Test: Kapitel 4, Laufzeit `l55`; Fehlerkatalog `cgen-nan-other-type`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ)
- Regel/Stelle: R-4.17 („Vergleiche mit NaN sind außer `!=` immer `false`“), R-4.12, R-12.7. Ursache: `cres-compiler/runtime/cres_rt.c:3290–3294` (`rt_compare_slow`, letzter Zweig: `*out = x < y ? -1 : x > y ? 1 : 0;` meldet für NaN „gleich“); der erzeugte Code prüft danach `B[0] <= 0` bzw. `>= 0` (CGen nimmt diesen Weg immer, wenn die beiden Operanden nicht denselben Typ haben; bei zwei `f64` rechnet er direkt).
- Programm:
```
class R {
public:
    static bool inRange(f64 x) { return x >= 0 && x <= 100; }        // Ganzzahlliterale
    static bool inRange2(f64 x) { return x >= 0.0 && x <= 100.0; }
}
i32 main(string[] args) {
    f64 nan = 0.0 / 0.0;
    i32 k = 3;
    f32 a = 1.0;
    print(R::inRange(nan).toString() + " " + R::inRange2(nan).toString() + " " + (k <= nan).toString() + " " + (a >= nan).toString());
    return 0;
}
```
- Erwartet: `false false false false`.
- Beobachtet: cresc, cresi (debug/release) `false false false false`; nativ (debug und release) `true false true true`. Betroffen sind `<=` und `>=` zwischen `f64` und einem Ganzzahlliteral ohne Punkt (`x <= 100`), einer `i8…i32`/`ui8…ui32`-Größe oder `f32`, ebenso `f32` mit `i8/i16/ui8/ui16` und mit Ganzzahlliteralen, auch in Bedingungen, Schleifen, Lambdas und für Elemente (`v[0] <= 5`). `<`, `>`, `==`, `!=` stimmen. Die übliche Bereichsprüfung `x >= 0 && x <= 100` lässt nativ also NaN durch, im Interpreter nicht.
- Vorschlag: für Gleitkomma einen eigenen Wert „ungeordnet“ liefern oder die Operatoren wie im gleichartigen Fall direkt erzeugen (beide Operanden nach R-4.12 umwandeln).

### C2 Speicherfehler und Wettläufe

<a id="pb-124"></a>
#### PB-124 nativ: Ergebnis `ref T`/`ref mut T` einer Methode wird beim Speichern nicht kopiert: `shared`-Verweis ohne Zählung (Use-after-free), Tupel als zweiter Name desselben Speichers

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Das Ergebnis einer Methode `ref T` oder `ref mut T` gilt nativ nicht mehr als eigener Wert; beim Speichern wird es kopiert oder gezählt (R-5.26, R-5.24). Betraf auch `Deque.front()` und die sortierten Sammlungen. Test: Kapitel 5, Laufzeit `l178`; Fehlerkatalog `cgen-borrowed-result-owned`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nur `crescc`-Code, debug und release); trifft auch die Standardbibliothek (`Deque.front()` u. a.)
- Regel/Stelle: R-5.26 (kopierbare Typen, auch `shared T` und Tupel aus kopierbaren Teilen, werden kopiert), V-3, V-9, R-5.24. Ursache: src/compiler/gen/CGen.cres:11673–11676: nach jedem direkten Aufruf `cres__M_…` gilt das Ergebnis als besitzend (`markOwned(r)`, Kommentar „erzeugte Methoden liefern immer besitzende Werte“); bei `m.ret.kind == RetKind::Ref` ist es eine Sicht. `transfer` (9973) lässt deshalb `rt_promote` weg (`promoteEmit`, 1688). `Map.at` ist richtig, weil es eine Laufzeitmethode ist (`isNative`).
- Programm 1 (nur Standardbibliothek):
```
using cres.collections.Deque;
class P { public: string s; constructor(string s) { this.s = s; } }
i32 main(string[] args) { Deque<shared P> d = new Deque<shared P>(); d.pushBack(new P("a")); shared P? x = d.front(); d.clear(); print(x?.s ?? "null"); return 0; }
```
- Programm 2 (Tupel):
```
class K { public: (i64, i64) f = (1, 2); ref (i64, i64) get() { return f; } }
i32 main(string[] args) { K k = new K(); (i64, i64) d = k.get(); d.0 = 9; print(k.f.0.toString() + " " + d.0.toString()); return 0; }
```
- Erwartet: `a` und `1 9` (cresc, cresi). Beobachtet: Programm 1 nativ Zugriffsverletzung (Exit 3221225477), mit ASan heap-use-after-free; Programm 2 nativ `9 9`.
- Umfang: `shared P`, `shared P?`, `shared (P, i64)`, `shared Func<…>` in einer Klasse mit Typparameter und `ref T get()` (alle Absturz), Zuweisung an ein Feld `h.p = b.get()`, `h.p = b.at()` mit `ref mut T`, Tupel mit `string` (`x3 x3 x3` statt `x3 a1 neu2`) und mit `shared`-Teil (Destruktor zu früh), `T?` mit Tupel. Matrix (27 Quellen × 28 Senken, vier Tupeltypen, je 1190 laufende Fälle): cresi (debug, release) und cresc 0 Abweichungen, nativ 50 je Typ, alle mit `ref T`/`ref mut T` als Quelle; Senken: Deklaration, `var`, Zuweisung, Feld, Tupelelement, Tupelliteral, Enum-Daten, `T?`, `Map.put`, Tupelziel, `replace`, `?:`, `??`, `own`-Argument. Bei `shared P` dazu Element, `push`, Vektor- und Arrayliteral. Richtig sind `weak T`, `string`, Enum ohne Daten, Grundtypen, `Map.at`/`Map.get`, und ein lesendes Argument. Die Rückgabe `return k.get();` aus einer Methode mit Wertergebnis kopiert ebenfalls nicht; sie fällt nur auf, wenn der Behälter danach endet (Programm „Rückgabe“ unten).
- Typische Programme: `cur = d.front(); discard d.popFront();` mit `Deque<shared P>` in einer Klasse → Absturz; `shared P? y = d.back(); shared P z = d.at(d.begin()); d.clear();` → Absturz; `(i64, i64)? x = q.first(); if (x != null) { x.0 = 100; }` mit `SortedSet<(i64, i64)>` ändert die Menge selbst: `false`, `100/2` statt `true`, `1/2`; in allgemeinem Code `T old = get(); v = n; return old;` und `return [get(), get()];` → Absturz; virtuelle Methode `ref T get()` → Absturz. Richtig: Ketten (`d.seq().first()`, `.toVector()`), Schleifen, eine Kopie über eine verengte Variable, Vektormethoden.
- Matrix mit `shared P` (30 Quellen × 34 Senken, danach Quelle neu belegt, zerstört oder Senke neu belegt; 2845 laufende Fälle): cresi (debug, chk) und cresc 0 Abweichungen, nativ 141, alle mit einem Ergebnis `ref T`/`ref mut T` (`get()`, `at()`, virtuell, `Deque.at`, `Deque.front`) und in 17 Senken; mit ASan (debug) ebenfalls 141, alle heap-use-after-free. Ebenso `shared P?`, `shared (P, i64)`, `shared Func<string>` und `(shared P, i64)` mit denselben Quellen; `string` und `weak P` 0.
- Hinweis: Solange der Behälter lebt, fällt der Fehler nicht auf, weil die Variable nur eine Sicht hält und nichts freigibt.
- Programm (Rückgabe `d.front()` einer lokalen Sammlung; erwartet `a1`, nativ Zugriffsverletzung):
```
using cres.collections.Deque;
class P { public: string s; constructor(string s) { this.s = s; } }
class U { public: static shared P? mk() { Deque<shared P> d = new Deque<shared P>(); d.pushBack(new P("a" + 1.toString())); return d.front(); } }
i32 main(string[] args) { shared P? x = U::mk(); print(x?.s ?? "null"); return 0; }
```
- Programm (Änderung der Kopie ändert die Menge; erwartet `true`, `1/2`, nativ `false`, `100/2`):
```
using cres.collections.SortedSet;
i32 main(string[] args) { SortedSet<(i64, i64)> q = new SortedSet<(i64, i64)>(); q.add((1, 2)); (i64, i64)? x = q.first(); if (x != null) { x.0 = 100; } print(q.contains((1, 2)).toString()); for ((i64 a, i64 b) : q) { print(a.toString() + "/" + b.toString()); } return 0; }
```
- Programm (`cur = d.front(); discard d.popFront();`; erwartet `a`, `b`, nativ Zugriffsverletzung):
```
using cres.collections.Deque;
class P { public: string s; constructor(string s) { this.s = s; } }
class H { public: shared P? cur = null; Deque<shared P> d = new Deque<shared P>(); void step() mut { cur = d.front(); discard d.popFront(); } }
i32 main(string[] args) { H h = new H(); h.d.pushBack(new P("a")); h.d.pushBack(new P("b")); h.step(); print(h.cur?.s ?? "null"); h.step(); print(h.cur?.s ?? "null"); return 0; }
```
- Programm (allgemeiner Code; erwartet `a`, `bb`, `11`, nativ Zugriffsverletzung):
```
class P { public: string s; constructor(string s) { this.s = s; } }
class Box<T : Copyable> { T v; public: constructor(own T v) { this.v = v; } ref T get() { return v; } T swapIn(own T n) mut { T old = get(); v = n; return old; } T[] three() { return [get(), get(), get()]; } }
i32 main(string[] args) { Box<shared P> b = new Box<shared P>(new P("a")); shared P o = b.swapIn(new P("b")); print(o.s); shared P[] v = b.three(); discard b.swapIn(new P("c")); print(v[0].s + v[2].s); Box<(i64, i64)> c = new Box<(i64, i64)>((1, 2)); (i64, i64)[] w = c.three(); w[0].0 = 7; print(w[1].0.toString() + c.get().0.toString()); return 0; }
```

<a id="pb-125"></a>
#### PB-125 `string`-Argument im Rumpf eines Lambdas: Ersetzt ein anderes Lambda während des Aufrufs das Feld von `this` oder die erfasste Variable, liest das native Programm freigegebenen Speicher und gibt still falschen Text aus

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Mit PB-003 behoben: Beide Prüfer lehnen alle Programme des Befunds ab (R-10.7). Test: ch10 `n45`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nativ), Lücke der Nacharbeit vom 18.12.2026 („`string`-Parameter während des Aufrufs“)
- Regel/Stelle: R-8.2, R-5.26 (`string` ist ein Wert, die Übergabe kopiert). Zwei Ursachen:
  - `CGen.cres:7910-7928` (`rArgOk`, `rArg`) mit `7969` ff., `8050-8056` (`natCallOkFor`): Der direkte native Aufruf übergibt eine Variable als Sicht und prüft nur, ob ein *anderes Argument* etwas aufruft (`hasR && natHasCall(a)`), nicht wie `args`, ob der *Aufgerufene* den Platz ändern kann (`argLevel`, `sharedPlace`)
  - `CGen.cres:9764-9797` (`sharedPlace`): erkennt nur Zellen (`(*C->cells[`) und Wege über `shared`/`weak`; ein Feld des erfassten `this` gilt als gesperrt (Kommentar 9739). Im Lambda ist `this` aber nicht gesperrt, und ein zweites Lambda derselben Methode schreibt dasselbe Feld
- Programm (ebenso ohne `this`):
```
class U { public: static i32 ap(string a, Func<i32> f) { i32 r = f(); print(a); return r; }
    static i32 both(Func<i32> f, Func<Func<i32>, i32> g) { return g(f); } }
class M { public: string s = "lang" + 1.toString(); string t = ""; constructor() { }
    void go() mut { i32 r = U::both(() => { s = "x" + 2.toString(); t = "kurz" + 3.toString(); return 1; },
        (Func<i32> h) => U::ap(s, h)); print(r.toString()); } }
i32 main(string[] args) { M m = new M(); m.go(); return 0; }
```
- Erwartet: `lang1`, `1` (cresc, cresi); so verlangt es auch der Konformitätstest `ch08` `l48`, Zeile 109, dessen Aufgerufener einen `string` liefert und deshalb nicht den nativen Weg nimmt
- Beobachtet: nativ debug und release ohne Sanitizer `3`, `1` (Rest eines anderen Textes); ASan: heap-use-after-free. Von 18 Formen sind 16 falsch: Argument `s`, `b.n`, `tp.0`, `o ?? "-"`, `vs[0]` (Felder von `this`) an eine statische Methode, eine Methode von `this`, einen Konstruktor, einen Funktionswert, ein direkt aufgerufenes Lambda, mit Ergebnis `i32` oder `string`; erfasste Variable an eine Methode mit nativer Signatur. Richtig: Operanden von `+` und Interpolation
- Vorschlag: in `sharedPlace` im Rumpf eines Lambdas auch Orte unter `this` melden; in `rArgOk` ablehnen, wenn `sharedPlace(a)` gilt und die Methode einen `Func`-Parameter hat (oder allgemein Code ausführt). Fällt weg, wenn PB-003 so entschieden wird, dass der Prüfer die beiden Lambdas ablehnt
- Programm mit den weiteren Formen (Feld, Feld eines Feldes, Tupelelement, Vektorelement, `string?`-Feld an `string?`-Parameter, Konstruktor, erfasste Variable):
```
class B { public: string n; constructor(string x) { n = x; } }
class K { public: string z; constructor(string a, Func<i32> f) { i32 r = f(); z = a + r.toString(); } }
class U { public: static string ss(string a, Func<i32> f) { i32 r = f(); return a + r.toString(); } static string so(string? a, Func<i32> f) { i32 r = f(); return (a ?? "-") + r.toString(); }
    static i32 sf(string a, Func<i32> f) { i32 r = f(); print(a); return r; } static i32 two(Func<i32> f, Func<Func<i32>, i32> g) { return g(f); } }
class M { public: string s = "alt" + 1.toString(); string? o = "null" + 1.toString(); B b = new B("nnn" + 5.toString()); (string, i32) tp = ("tupel" + 1.toString(), 1); string[] vs = ["elem" + 1.toString()]; string t = ""; constructor() { }
    i32 w() mut { s = "n" + 2.toString(); b = new B("m" + 9.toString()); tp = ("x" + 3.toString(), 2); o = "y" + 4.toString(); vs = ["z" + 5.toString()]; t = "f" + 3.toString(); return 1; }
    void go() mut {
        discard U::two(() => w(), (Func<i32> h) => { print(U::ss(s, h)); return 0; });
        discard U::two(() => w(), (Func<i32> h) => { print(U::ss(b.n, h)); return 0; });
        discard U::two(() => w(), (Func<i32> h) => { print(U::ss(tp.0, h)); return 0; });
        discard U::two(() => w(), (Func<i32> h) => { print(U::ss(vs[0], h)); return 0; });
        discard U::two(() => w(), (Func<i32> h) => { print(U::so(o, h)); return 0; });
        discard U::two(() => w(), (Func<i32> h) => { print(new K(s, h).z); return 0; });
        string x = "lokal" + 1.toString();
        discard U::two(() => { x = "neu" + 7.toString(); return w(); }, (Func<i32> h) => U::sf(x, h)); } }
i32 main(string[] args) { M m = new M(); m.go(); return 0; }
```
  - Erwartet (cresc, cresi): `alt11`, `m91`, `x31`, `z51`, `y41`, `n21`, `lokal1`; nativ debug und release ohne Sanitizer: `x1`, `x31`, `y41`, `f31`, `z51`, `m91`, `n2`, also in jeder Zeile ein anderer Text; mit ASan heap-use-after-free
  - ebenso falsch: Argument `o ?? "-"`, eine Methode von `this` als Aufgerufener (`mm(s, h)`), ein Funktionswert (`g(s, h)` mit `Func<string, Func<i32>, string> g`), ein direkt aufgerufenes Lambda `((string a) => { i32 r = h(); return a + r.toString(); })(s)`
  - richtig: eine erfasste Variable (`string` oder `string?`), wenn der Aufgerufene einen `string` liefert (kein nativer Weg; mit Ergebnis `i32` ist auch `string?` falsch), und `string y = s;` vor dem Aufruf

<a id="pb-126"></a>
#### PB-126 `Map.values()`, `Set.toVector()`, `Vektor.addAll` in allgemeinem Code legen Tupel mit `shared`-/`weak`-Teilen als Sicht ab: Use-after-free

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** `Map.keys()`, `Map.values()`, `Set.toVector()`, `Set.addAll` und `addAll` eines Vektors in allgemeinem Code kopieren Tupel mit geteilten Teilen, statt eine Sicht abzulegen (`rt_own_copy`; R-13.100, R-13.105, R-5.26). Test: Kapitel 13, Laufzeit `l203`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ)
- Regel/Stelle: R-5.26 (ein Tupel aus kopierbaren Teilen, auch `(shared Box, i64)`, ist kopierbar), R-13.100, R-13.105 („Kopien der Elemente in der Reihenfolge des Einfügens“). Ursache: `cres-compiler/runtime/cres_rt.c:1722–1726` (`rt_transfer_var_slow`: ein geliehenes Tupel, das nicht `rt_plain` ist, kommt mit `if (cur.form == F_BORROW) return cur;` unverändert zurück), gerufen aus `cres_rt.c:6415` (`keys`/`values`/`toVector`), `6427` (`Set.addAll`) und `4151` (`addAll` eines Vektors ohne kompakte Tupelablage, also in allgemeinem Code mit `where T : Copyable`). Richtig wäre `rt_copy_var_slow` (M63).
- Programm:
```
using cres.collections.Map;
class Box { public: i64 n; constructor(i64 n) { this.n = n; } destructor() { print("~Box " + n.toString()); } }
i32 main(string[] args) {
    Map<string, (shared Box, i64)> m = new Map<string, (shared Box, i64)>();
    { shared Box b = new Box(1); m.put("a", (b, 2)); }
    (shared Box, i64)[] v = m.values();
    m.at("a").1 = 77;
    print(v[0].1.toString());                       // 2 erwartet
    m.clear();
    print("cleared");
    print(v[0].0.n.toString() + " " + v[0].1.toString());
    return 0;
}
```
- Erwartet: `2`, `cleared`, `1 2`, danach `~Box 1` (Kopie, Zähler + 1).
- Beobachtet: cresc und cresi (debug und release) wie erwartet. Nativ (debug und release) `77`, `~Box 1`, `cleared`, `1 77`: Der Vektor sieht spätere Änderungen in der Map, und das Objekt ist schon freigegeben, während `v` es noch hält. Mit AddressSanitizer `heap-use-after-free` (gelesen im main, freigegeben in `coll_clear` → `drop_agg`); ohne ASan wurde bei verschachtelten Tupeln (`((shared Box, i64), string)`) sichtbar falscher Text ausgegeben (`1 2 ~Box ` statt `1 2 x0`).
- Vorschlag: an den drei Stellen `rt_copy_var_slow` bzw. `rt_own_copy` rufen; `l108_map_keys_values.cres` um Tupel mit geteilten Teilen ergänzen.

<a id="pb-127"></a>
#### PB-127 `Set.unite`, `intersect` und `subtract` mit Tupeln, die eigene Objekte halten: das Ergebnis zeigt auf freigegebene Objekte

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** `Set.unite`, `intersect` und `subtract` verlangen `T : Copyable` wie `SortedSet` (eigene Festlegung, R-13.18, R-7.26): Zwei Mengen können ein eigenes Objekt nicht gemeinsam besitzen. Das Programm des Befunds wird damit abgelehnt. Für `Set<(shared K, i64)>` kopiert die Laufzeit die Tupel und zählt die Objekte. Tests: Kapitel 13 `n138`, `n139`, Laufzeit `l204`; `l16_set_operations` benutzt jetzt `Set<(shared Key, i64)>`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ)
- Regel/Stelle: R-13.18 („Übernommene Objekte bleiben bis zum Entfernen ihres letzten Eintrags am Leben“), R-12.6. Ursache: `cres_rt.c:6399–6400` (`Set.appendEntry`): `rt_to_shared(src->slots[i])` macht nur ein Objekt an der Stelle selbst zum geteilten, nicht die Objekte in einem Tupel; `rt_own_copy(rv_view(…))` legt dann ein neues Tupel an, dessen eigene Objekte als Sicht (`F_BORROW`) stehen bleiben (`cres_rt.c:1636–1645`, Objekt mit `rc == 0`).
- Programm:
```
using cres.collections.Set;
class Key {
    import Equatable<Key>;
    import Hashable;
public:
    i64 n;
    constructor(i64 n) { this.n = n; }
    bool equals(Key other) { return n == other.n; }
    i64 hash() { return n; }
    destructor() { print("~Key " + n.toString()); }
}
class U {
public:
    static Set<(Key, i64)> make() {
        Set<(Key, i64)> a = new Set<(Key, i64)>();
        Set<(Key, i64)> b = new Set<(Key, i64)>();
        a.add((new Key(1), 2));
        b.add((new Key(3), 4));
        Set<(Key, i64)> r = a.unite(b);
        print("made");
        return r;
    }
}
i32 main(string[] args) {
    Set<(Key, i64)> r = U::make();
    print("len " + r.length().toString());
    for ((Key, i64) t : r) { print(t.0.n.toString() + " " + t.1.toString()); }
    return 0;
}
```
- Erwartet: `made`, `len 2`, `1 2`, `3 4`, dann `~Key 3`, `~Key 1`.
- Beobachtet: cresc und cresi wie erwartet. Nativ laufen beide Destruktoren schon am Ende von `make()`, danach liest `main` freigegebenen Speicher (AddressSanitizer: `heap-use-after-free`, debug und release). Dasselbe bei `intersect` nach `a.clear()` und bei verschachtelten Tupeln.
- Vorschlag: beim Übernehmen die Objekte in den Tupeln der Quelle rekursiv zu geteilten machen (wie an der Stelle selbst) oder den Eintrag als geteilten Wert (Zelle) in beide Mengen legen.

<a id="pb-128"></a>
#### PB-128 nativ: `Set.unite`/`intersect`/`subtract` teilen eigene Objekte zwischen zwei Mengen – über Threads hinweg ein Wettlauf mit Zugriff nach der Freigabe

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Wie PB-127: Eigene Objekte lassen sich nicht mehr zwischen zwei Mengen teilen, die Laufzeit schreibt nicht mehr in die gelesene Menge. Mengen mit `shared`-Teilen sind nicht übertragbar (R-16.7), der Wettlauf ist damit ausgeschlossen. Das ist auch die Ursache von PB-106 (nativer Teil).
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nativ), zugleich Widerspruch im Entwurf
- Regel/Stelle: R-13.18 („Übernommene Objekte bleiben bis zum Entfernen ihres letzten Eintrags am Leben“) gegen R-16.7 („übertragbar, wenn ein Wert von ihm keine Referenz enthält, die ein anderer Thread gleichzeitig benutzen könnte“; `Set<P>` gilt als übertragbar) und R-16.12 (lesende Leihe in mehreren Threads). `cres_rt.c:6394–6408`: `appendEntry` schreibt dabei auch in die nur lesend geliehene Quelle (`src->slots[i] = rt_to_shared(…)`) und zählt `o->rc` ohne Atomarität (Zeile 1637).
- Programm:
```
using cres.collections.Set; using cres.sync.Thread; using cres.sync.Scope; using cres.sync.AtomicI64;
class P { import Hashable; import Equatable<P>; public: i64 n; constructor(i64 n) { this.n = n; } i64 hash() { return n; } bool equals(P o) { return n == o.n; } destructor() { print("~" + n.toString()); } }
i32 main(string[] args) {
    Set<P> a = new Set<P>(); Set<P> b = new Set<P>();
    for (i64 i = 0; i < 4; i++) { a.add(new P(i)); }
    Thread::scope((mut Scope s) => {
        s.spawn(() => { for (i64 k = 0; k < 20000; k++) { Set<P> u = a.unite(b); if (u.length() != 4) { print("falsch"); } } });
        s.spawn(() => { for (i64 k = 0; k < 20000; k++) { Set<P> u = a.unite(b); if (u.length() != 4) { print("falsch"); } } });
    });
    print("ende " + a.length().toString());
    i64 sum = 0;
    for (P p : a) { sum += p.n; }
    print(sum.toString());
    return 0;
}
```
- Erwartet: vier Objekte, jeder Destruktor einmal am Ende (`~3 ~2 ~1 ~0`)
- Beobachtet: nativ laufen Destruktoren schon vor `ende`, von Lauf zu Lauf verschieden (debug `~3 ~2`, release `~2 ~3` oder alle vier; Objekte freigegeben, obwohl `a` sie hält), danach Lesen freigegebenen Speichers; ASan debug: `~1`, `~2` fehlen bzw. `heap-use-after-free` in `rt_own_copy`/`rt_open`. cresc und cresi in diesen Läufen richtig. Angenommen von beiden Prüfern, ohne `shared` im Programm.
- Vorschlag/Frage: `T : Copyable` verlangen wie bei `SortedSet` (R-13.121) oder die Zähler solcher Einträge atomar führen und die Quelle nicht umschreiben (Umwandlung schon bei `add`).

<a id="pb-129"></a>
#### PB-129 Erster Zugriff auf eine `static const` aus mehreren Threads: Datenrennen, sporadischer InternalError oder falscher Wert

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Der erste Zugriff auf eine `static const` legt den Wert unter einer Sperre an und setzt den Merker mit Release, gelesen wird er mit Acquire (`rt_static_set`; R-12.8, R-7.3). Test: Kapitel 16, Laufzeit `l69`; Fehlerkatalog `cgen-static-const-race`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ; belegt im Releasemodus)
- Regel/Stelle: R-12.8 („`static const`-Werte stehen zur Compilezeit fest“), R-7.3, Kapitel 16. Ursache `CGen.cres:4079–4103`
  (`genStaticField`): Der Getter legt den Wert beim ersten Lesen an, ohne Sperre und ohne Release/Acquire:
  `if (cres__SI_k) { *out = rv_view(cres__SV_k); … } … cres__SV_k = v; cres__SI_k = 1;`. MSVC `/O2` zieht das Setzen des Merkers
  vor das Schreiben des Werts (`mov DWORD PTR cres__SI_122_F, 1` steht vor `movdqu XMMWORD PTR cres__SV_122_F, xmm1`); ein zweiter
  Thread liest dann einen halb geschriebenen `rv`. Bei Literalen (`rt_lit`, M52) und dem leeren String (M53) ist dasselbe behoben.
  Ganzzahlige Konstanten mit Literal sind nicht betroffen (sie stehen als C-Literal im Code).
- Programm (gebaut mit `crescc build --release`, die `.exe` danach einige hundert Mal starten):
```
using cres.sync.Thread;
using cres.sync.Scope;
using cres.sync.AtomicI64;
class K {
public:
    static const string C0 = "s0"; static const string C1 = "s1"; static const string C2 = "s2";
    static const string C3 = "s3"; static const string C4 = "s4"; static const string C5 = "s5";
    static const string C6 = "s6"; static const string C7 = "s7"; static const string C8 = "s8";
    static const string C9 = "s9"; static const string C10 = "s10"; static const string C11 = "s11";
    static const string C12 = "s12"; static const string C13 = "s13"; static const string C14 = "s14";
    static const string C15 = "s15"; static const string C16 = "s16"; static const string C17 = "s17";
    static const string C18 = "s18"; static const string C19 = "s19";
}
class R {
public:
    static i64 p0() {
        i64 bad = 0;
        if (K::C0.length != 2) { bad++; } if (K::C1.length != 2) { bad++; } if (K::C2.length != 2) { bad++; }
        if (K::C3.length != 2) { bad++; } if (K::C4.length != 2) { bad++; } if (K::C5.length != 2) { bad++; }
        if (K::C6.length != 2) { bad++; } if (K::C7.length != 2) { bad++; } if (K::C8.length != 2) { bad++; }
        if (K::C9.length != 2) { bad++; } if (K::C10.length != 3) { bad++; } if (K::C11.length != 3) { bad++; }
        if (K::C12.length != 3) { bad++; } if (K::C13.length != 3) { bad++; } if (K::C14.length != 3) { bad++; }
        if (K::C15.length != 3) { bad++; } if (K::C16.length != 3) { bad++; } if (K::C17.length != 3) { bad++; }
        if (K::C18.length != 3) { bad++; } if (K::C19.length != 3) { bad++; }
        return bad;
    }
    static i64 all() { i64 bad = 0; bad += R::p0(); return bad; }
}
i32 main(string[] args) {
    AtomicI64 ready = AtomicI64::open(0);
    AtomicI64 bad = AtomicI64::open(0);
    Thread::scope((mut Scope s) => {
        for (i32 k = 0; k < 6; k++) {
            s.spawn(() => {
                discard ready.add(1);
                while (ready.load() < 6) { }
                i64 b = R::all();
                discard bad.add(b);
            });
        }
    });
    print(bad.load().toString());
    return bad.load() == 0 ? 0 : 1;
}
```
- Erwartet: `0`, Exit 0 (cresc, cresi)
- Beobachtet (nativ, `--release`): in zwei Reihen zu je 400 Läufen enden 8 und 11 mit `InternalError: length auf diesem Wert`,
  Exit 2; mit 600 string- und
  600 f64-Konstanten nach demselben Muster 96 von 100 Läufen. Im Debugmodus nicht nachgestellt.
- Vorschlag: Merker mit Release schreiben und mit Acquire lesen (wie `RT_STLIT`/`RT_LDLIT`) und das Anlegen sperren, oder alle
  `static const` vor `main` anlegen.
- Nachgestellt: das Programm oben in 7 von 800 Läufen nacheinander, mit 600 string- und 600 f64-Konstanten in 97 von 100 Läufen. Vier Prozesse nebeneinander: 0 von 400.

<a id="pb-130"></a>
#### PB-130 Erste Benutzung der monotonen Uhr aus mehreren Threads zugleich: eine Methode mit Zeitgrenze wartet unter Windows Tage statt Millisekunden

- **Stand 23.12.2026: behoben, eingecheckt als d615ec2.** Die Uhr startet in `rt_main`, bevor ein zweiter Thread läuft (`mono_start` in `cres_rt.c`). Gemessen mit dem neuen Test, vier Prozesse nebeneinander: vorher hingen 69 von 240 Läufen, nachher keiner. Test: ch16 `l64_first_clock_use_in_threads`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ, Windows)
- Regel/Stelle: R-16.32 (Zeitgrenze auf der monotonen Uhr), R-16.33, V-16.10 (`sleep`), R-13.48. Ursache: `mono_nanos` (`cres_rt.c:5641–5648`) legt die statischen Werte `freq` und `origin` beim ersten Aufruf ohne Sperre an:
  `if (!freq.QuadPart) { QueryPerformanceFrequency(&freq); QueryPerformanceCounter(&origin); }`. Ein zweiter Thread sieht `freq` schon gesetzt und `origin` noch 0; er rechnet die Zeit seit dem Start des Rechners. Sein Ende
  (`sync_deadline`) liegt damit um die Laufzeit des Rechners (hier 11 Tage) in der Zukunft, denn alle späteren Aufrufe rechnen mit dem richtigen `origin`.
- Programm: 16 Threads warten auf ein Startzeichen (`AtomicBool`) und rufen dann je
```
(Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(1);
i64? v = rx.receiveWithin(Duration::ofMillis(5));   // erste Benutzung der Uhr im Programm
discard done.add(1);
```
  `main` schläft 2 s und prüft `done`.
- Erwartet: alle 16 Threads sind nach 2 s zurück.
- Beobachtet: nativ (release) in 7 von 99 Läufen „after 2 s only 15 of 16 threads are back“ (zweimal 14 von 16); ohne die Prüfung hängt das Programm (3 von 69 Läufen über 5 s, abgebrochen).
  Gegenprobe mit demselben Programm, gleich bis auf eine Benutzung der Uhr in `main` vor den Threads: 0 von 99. Nachweis der Ursache mit einer Kopie der Laufzeit, die `origin == 0` meldet: 163 von 174 Läufen endeten
  richtig und ohne Meldung, 11 blieben stecken; jeder davon ausgegebene (9) meldet „origin noch 0, liefert 948208 s“ (Laufzeit des Rechners). Der Rechner war dabei belastet; ohne Last ist das Fenster kleiner.
  Mit `Thread::sleep`, `ElapsedTimer` und `Instant::now()` als erster Benutzung wurde das Fenster in je 330 bis 390 Läufen nicht getroffen; diese Fälle folgen nur aus dem Quelltext.
- Betroffen sind nach dem Quelltext alle Nutzer der Uhr: `sleep`, `receiveWithin`, `lockWhenWithin`, `waitWithin`, Zeitgrenzen im Netz und bei Prozessen, `Instant::now()` und `ElapsedTimer` (falsche, auch negative Dauer). Unter Linux wird `origin`
  zwar ebenso ungeschützt gesetzt, die Abweichung ist dort nur der Abstand der beiden Aufrufe.
- Vorschlag: die Uhr in `rt_main` vor dem Programm einmal anstoßen.
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.sync.AtomicBool;
using cres.sync.AtomicI64;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;
using cres.time.Duration;
using cres.env.ElapsedTimer;
i32 main(string[] args) {
    
    AtomicBool go = AtomicBool::open(false); AtomicI64 ready = AtomicI64::open(0); AtomicI64 done = AtomicI64::open(0);
    Thread[] ts = [];
    for (i64 k = 0; k < 16; k++) {
        AtomicBool g = go.clone(); AtomicI64 r = ready.clone(); AtomicI64 dn = done.clone();
        ts.push(Thread::spawn(own () => {
            (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(1);
            Duration d = Duration::ofMillis(5);
            discard r.add(1);
            while (!g.load()) { }
            i64? v = rx.receiveWithin(d);
            if (v != null) { print("value"); }
            discard dn.add(1);
        }));
    }
    while (ready.load() < 16) { }
    go.store(true);
    Thread::sleep(2000);
    if (done.load() < 16) { fail("after 2 s only " + done.load().toString() + " of 16 threads are back from receiveWithin(5 ms)"); }
    for (mut Thread t : mut ts) { t.join(); }
    return 0;
}
```

- Dieselbe Ursache lässt die Uhr rückwärts laufen (gegen R-13.48): Rufen acht Threads gleichzeitig zum ersten Mal `Instant::now()`, ist ein zweiter Aufruf in 5 von 240 Starts kleiner als der erste. Acht Threads, die gleichzeitig `acceptWithin(20 ms)` rufen, hingen in 14 von 140 Starts. Betroffen sind alle Zeitgrenzen über `sync_deadline`: `acceptWithin`, `connectWithin`, `readWithin`, `receiveWithin`, `waitWithin`.
- Nachgestellt mit dem vollständigen Programm, drei Prozesse nebeneinander: 11 von 60 Läufen brechen mit der Meldung ab, einmal waren nur 9 von 16 Threads zurück.

<a id="pb-131"></a>
#### PB-131 Index nahe `i64::MAX` an einer Slice: nativ wird außerhalb der Slice gelesen und geschrieben, cresi nennt falsche Zahlen

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Der Index einer Slice wird gegen ihre Länge geprüft, bevor der Anfang dazukommt (nativ `vec_locate`, `cresi` ebenso); Index und Grenzen der Meldung stimmen (R-4.33, R-4.51). Tests: Kapitel 4, Laufzeit `l57`, `l58`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nativ; cresi nur Meldung)
- Regel/Stelle: R-4.33, R-4.51. Ursache nativ: `cres_rt.c:2212` (`vec_locate`: `a + i >= b`, die Summe läuft über; die Prüfung besteht und `*pos` wird negativ); cresi: `VmExec.cres:2449–2453` und `ByteRuntime.cres:1140` (`ov.y + i` läuft im Wirt um).
- Programm:
```
class K { public: static void set(mut Slice<i32> s, i64 i) { s[i] = 77; } }
i32 main(string[] args) {
    i32[] v = [1, 2, 3, 4];
    K::set(mut v[2..4], 9223372036854775807);
    print($"{v[0]} {v[1]} {v[2]} {v[3]}");
    return 0;
}
```
- Erwartet: `IndexError: Index 9223372036854775807 is outside 0..2`, Exit 2.
- Beobachtet: nativ (debug und release, auch unter ASan ohne Meldung) Exit 0 und `1 77 3 4`; Lesen liefert `v[1]`, auch bei Objekten. cresi: `IndexError: Index -9223372036854775807 is outside 0..4` (Index und Grenze falsch). cresc richtig.
- Vorschlag/Frage: `i < 0 || i >= b - a` prüfen, bevor addiert wird (die schnellen Wege in `cres_rt.h` tun das schon).
- Weitere Programme (gelaufen in debug und release, Ausgaben in Kurzform):
  - Lesen eines Objekts. Erwartet `IndexError: Index 9223372036854775807 is outside 0..2`. nativ (debug, release, ASan ohne Meldung) `2`, also `v[1]`; cresi `IndexError: Index -9223372036854775807 is outside 0..4`; cresc richtig.
```
class Foo {
public:
    i64 v;
    constructor(i64 v) { this.v = v; }
}
class K {
public:
    static i64 at(Slice<Foo> s, i64 i) { return s[i].v; }
}
i32 main(string[] args) {
    Foo[] v = [new Foo(1), new Foo(2), new Foo(3), new Foo(4)];
    print(K::at(v[2..4], 9223372036854775807).toString());
    return 0;
}
```

<a id="pb-132"></a>
#### PB-132 Bereich `v[a..b]` eines Vektors mit mehr als 2³¹ Elementen: Grenzen werden auf 32 Bit gekürzt, Zugriff weit vor dem Vektor

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Bereiche über mehr als 2³¹ Elemente gehen jetzt (eigene Festlegung statt eines Programmfehlers; R-4.30): Passen Anfang und Ende nicht in 32 Bit, liegt der Bereich in einem eigenen kleinen Block. Kein Konformitätstest, weil er 2,6 GB Speicher braucht; der Prüfschalter `-DCRES_BIGSLICE` legt jeden Bereich in dieser Form an.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nativ, auch im Releasemodus ohne Meldung)
- Regel/Stelle: R-4.30, R-4.33 (`length` und Index sind `i64`, eine Höchstlänge nennt die Spezifikation nicht). Ursache: `cres-compiler/runtime/cres_rt.c:2756–2757` (`r.x = (int32_t)(base + a); r.y = (int32_t)(base + b);`), weil `rv` für `RT_SLICE` nur `int32_t x, y` hat (`cres_rt.h:111`). Ab dem Element 2³¹ ist `x` negativ, und `s[i]` liest und schreibt an `slots + x + i`. Betroffen sind kompakte Vektoren mit kleinen Elementen (`byte[]`, `ui8[]`, `bool[]`: gut 2 GB Speicher).
- Programm: `byte[] v` mit 2,6 Milliarden Elementen, `i64 a = 2500000000;` `v[a + 3]` (direkt) und `f(v[a..a + 10], 3)` mit `static ui8 f(Slice<byte> s, i64 i) { return cast<ui8>(s[i]); }`.
- Erwartet: beide Male dasselbe Element.
- Beobachtet: direkt `103` (richtig), `v[a..a + 10].length` ist `10`, der Zugriff über die Slice endet mit einer Zugriffsverletzung (0xC0000005): gelesen wird 1,79 GB **vor** dem Vektor; liegt dort Speicher, sind es fremde Daten.
- Vorschlag: Beim Anlegen des Bereichs prüfen und mit einem Programmfehler abbrechen, oder Anfang und Länge in 64 Bit halten (z. B. Anfang als Zeiger, Länge in `x`/`y`).

<a id="pb-133"></a>
#### PB-133 Abbruch genau beim Anlegen des `Scope`-Objekts: die native Laufzeit gibt einen nicht belegten Wert frei (Zugriff auf freigegebenen Speicher); bei `Mutex::open` (unbelegt) geht der Zustand verloren

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** `rt_std_new` belegt das Ergebnis vor dem Konstruktor; scheitert er, geben `Scope`, `Mutex`, `RwLock`, Atomare und `Child` ihren Zustand oder ihr Handle frei (R-16.6, R-9.14, R-12.6). Test: Kapitel 16, Laufzeit `l70`.
- Schwere: **schwer** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ)
- Regel/Stelle: R-16.6, R-9.14, R-12.6. Ursache: `sync_scope` (`cres_rt.c:9287`) legt `rv so;` ohne Anfangswert an und ruft `sync_object` → `rt_std_new`. Der erzeugte Konstruktoraufruf ist eine Abbruchstelle
  (`rt_enter`); scheitert er, kehrt `rt_std_new` zurück, ohne `*out` zu belegen. Danach prüft `sync_scope` in Zeile 9339 `so.tag == RT_OBJ` auf Resten des Stapels, meist dem `Scope` des vorigen Aufrufs an derselben
  Stelle, und gibt ihn ein zweites Mal frei.
- Programm:
```
class W { public: static void run() { while (true) { Thread::scope((mut Scope s) => { s.spawn(() => { }); }); } } }
// main: sechs Threads mit W::run(), ein weiterer ruft nach kurzer Zeit fail("stop")
```
- Erwartet: `FailError: stop`, Exit-Code 2, ohne Speicherfehler.
- Beobachtet: mit `CRES_SANITIZE=address` (debug) 56 von 300 Läufen `heap-use-after-free` in `destruct` ← `rt_drop` ← `sync_scope cres_rt.c:9339`, „freed by“ derselbe Thread an derselben Zeile im vorigen Durchlauf. Ohne Sanitizer in 1.900 Läufen keine sichtbare Folge (Meldung und Exit-Code richtig); trifft der alte Zeiger ein inzwischen neu angelegtes Objekt derselben Größe, gibt die Laufzeit ein
  lebendes Objekt frei. cresc und cresi (mit `--check-invariants --check-access`) ohne Befund.
- Dieselbe Lücke in `lock_new` (`cres_rt.c`, um 10010) und `atom_new`: Scheitert `sync_object`, gibt niemand den schon übernommenen Zustand frei; ebenso ginge bei `Child` (Zeile 10833) das Handle eines schon
  gestarteten Prozesses verloren. Dieser Teil ist nur gelesen und **unbelegt** (ein Versuch über die Aufruftiefe ergab keinen Unterschied zwischen den Umsetzungen).
- Vorschlag: `rv so = rv_void();`, und in `lock_new` bei einem Fehler `rt_drop(state)` und den Eintrag freigeben; allgemein `rt_std_new` am Anfang `*out = rv_void()` setzen lassen.
- Vollständiges Programm (Argument: Schleifendurchläufe bis `fail`, je Lauf ein anderer Wert):
```
using cres.sync.Thread;
using cres.sync.Scope;
class S { public: i64 n = 0; }
class Node { public: i64 a = 1; string s = "x"; destructor() { a = a + 1; } }
class W { public:
    static void run() {
        while (true) {
            Thread::scope((mut Scope s) => { s.spawn(() => { }); });
            Node n = new Node();
            Node[] v = [new Node(), new Node()];
        }
    }
}
i32 main(string[] args) {
    i64 spin = args.length > 0 ? i64::parse(args[0]) : 1000;
    Thread[] ts = [];
    for (i64 k = 0; k < 6; k++) { ts.push(Thread::spawn(own () => W::run())); }
    ts.push(Thread::spawn(own () => { i64 x = 0; for (i64 i = 0; i < spin; i++) { x = (x + i) % 1000; } fail("stop"); }));
    for (mut Thread t : mut ts) { t.join(); }
    return 0;
}
```
- Das Fenster braucht Last: 300 Läufe mit drei Prozessen nebeneinander blieben ohne Meldung, bei 24 nebeneinander meldete ASan in 27 von 400 Läufen `heap-use-after-free` in `sync_scope`.

### C3 Übriges

<a id="pb-134"></a>
#### PB-134 Nativ steht die Fehlerausgabe vor der früher geschriebenen Standardausgabe

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Vor jedem Schreiben auf die Fehlerausgabe leert die Laufzeit den Puffer der Standardausgabe (R-12.4, R-13.136). Test: Kapitel 13, Laufzeit `l205`.
- Schwere: **mittel** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ, beide Modi)
- Regel/Stelle: R-12.4 (beobachtbar ist „die Ausgabe auf Standard- und Fehlerausgabe in ihrer Reihenfolge“), R-13.136 („Was ein `ConsoleWriter` schreibt, steht in der Reihenfolge der Aufrufe zwischen dem, was `print`, `Console::write` und `Console::error` schreiben“). Ursache: `cres-compiler/runtime/cres_rt.c:12080–12081` puffert `stdout` immer mit 64 KB (auch an der Konsole), aber `Console.error` (`cres_rt.c:7663–7669`) und `consoleWrite` mit `error` (`cres_rt.c:7600 ff.`) schreiben nach `stderr`, ohne vorher `fflush(stdout)` zu rufen. Programmfehler und die Meldung einer ungefangenen Exception leeren den Puffer richtig.
- Programm:
```
using cres.io.Console;
i32 main(string[] args) {
    for (i64 i = 0; i < 3; i++) { print("o" + i.toString()); Console::error("e" + i.toString()); }
    return 0;
}
```
  mit `programm > log.txt 2>&1`.
- Erwartet: `o0 e0 o1 e1 o2 e2`.
- Beobachtet: cresc und cresi so; nativ `e0 e1 e2 o0 o1 o2`. Dasselbe mit `Console::errorOutput().writeBytes(…)` nach `print`. An der Konsole erscheinen Fortschrittsmeldungen mit `print` deshalb auch erst am Programmende oder nach 64 KB.
- Vorschlag: vor jedem Schreiben nach `stderr` den Puffer von `stdout` leeren; an einem Terminal zeilenweise puffern.

<a id="pb-135"></a>
#### PB-135 `Map.remove` und `Set.remove` kosten O(n): der ganze Index wird nach jedem Entfernen neu aufgebaut

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** `Map.remove` und `Set.remove` bauen den Index nicht mehr neu auf, in allen dreien: Der Eintrag hinterlässt eine Lücke, verdichtet wird erst, wenn es im Verhältnis viele sind. Je `remove` werden im Mittel höchstens O(√n) Einträge im Speicher verschoben, gehasht wird nur der übergebene Schlüssel. R-13.17 und R-13.18 nennen die Kosten. Ein Zufallstest gegen Vektoren (76 Läufe mit je 3.000 Schritten, acht Schlüssel- und fünf Wertarten, auch Schlüssel mit gleichem Hashwert) liefert nativ (debug, release, ASan; vor dem Zusammenführen) und in `cresi` (debug, release, mit `--check-access`; danach) dasselbe wie `cresc`. Damit entfällt die Ursache von PB-200. Tests: Kapitel 13, Laufzeit `l206`, `l207`.
- Schwere: **mittel** · Betrifft: alle
- Art: Ungenauigkeit / Umsetzung (alle drei gleich; quadratisches Verhalten beim Leeren, bei Warteschlangen und Zwischenspeichern)
- Regel/Stelle: R-13.17, R-13.18 nennen keine Kosten (anders als R-13.124 ff. für `SortedMap`). Der Plan sagt „Nach `remove` wird der Index neu aufgebaut“ (M3, unverändert seit M33). Ursache: `cres-compiler/runtime/cres_rt.c:6026–6028` (`memmove` der Einträge, dann `reindex`) und `cres_rt.c:4694–4716` (`reindex`: `memset` über die ganze Tabelle und `hidx_fill` über alle Einträge, auch wenn der letzte Eintrag entfernt wird; bei eigenen Schlüsseln wird jeder verbliebene Schlüssel neu gehasht).
- Programm: `for (i64 i = 0; i < n; i++) { m.put(i, i); } for (i64 i = n - 1; i >= 0; i--) { i64? x = m.remove(i); }` mit `Map<i64, i64>`.
- Erwartet: O(1) je `remove` (mindestens am Ende), wie bei `put` und `get`.
- Beobachtet: nativ, release: Füllen und Leeren dauert bei 10 000, 20 000 und 40 000 Einträgen 0,08 s, 0,26 s und 1,07 s, also viermal so lange bei doppelter Größe; 400 000 `put` allein brauchen 0,2 s. Der Aufrufzähler zeigt dasselbe: Bei 12 Schlüsseln mit eigenem `hash` ruft `remove` des **letzten** Schlüssels `hash` 12-mal (einmal für die Suche, 11-mal für den Rest), in allen drei Umsetzungen.
- Vorschlag: Eintrag im Index als gelöscht markieren und Positionen erst beim nächsten Vergrößern verdichten (Lücken in `slots`), oder wenigstens den letzten Eintrag ohne Neuaufbau entfernen; sonst die Kosten in R-13.17/R-13.18 nennen. Damit entfiele auch die Ursache von PB-200.

<a id="pb-136"></a>
#### PB-136 Nativer Bau unter Windows scheitert ab 247 `else if` (auch `?:`, `??`, geschachtelte `if`)

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** `else if`, `?:`, `??`, `||`-Ketten, lange Summen und Texte und tief geschachtelte Blöcke werden flach ausgegeben (ab 100 Ebenen als Sprünge), Gleitkommaliterale ab 400 Zeichen als Zahl geschrieben (R-1.5). Damit `cl` lange Anweisungen und Blöcke in vernünftiger Zeit übersetzt, rufen sie die Hilfen der Laufzeit auf, statt sie einzubetten; sehr große Funktionen übersetzt `cl` ohne Optimierung. Bauzeiten vorher und nachher: 1.000 Anweisungen in einer Funktion im Release über 563 s und 24 s, 250 Anweisungen im Debug 22,7 s und 1,9 s. Tests: Kapitel 8, Laufzeit `l168`, `l169`, `l170`; Fehlerkatalog `cgen-nested-c-blocks`, `cgen-nested-c-expression`.
- Schwere: **mittel** · Betrifft: nativ
- Art: Implementierungsfehler / Lücke (Grenze nirgends genannt)
- Regel/Stelle: R-1.5 (jedes konforme Programm wird übersetzt), R-1.6 nennt als Grenzen nur Speicher und Tiefe der Aufrufe; keine Regel nennt eine Höchstzahl von Zweigen. `diagnose` meldet nichts. Ursache: CGen erzeugt je Zweig einen weiter eingerückten Block; `cl` erlaubt rund 250 Ebenen (C1061). `gcc` 13 unter Linux nimmt dasselbe C an (`-fsyntax-only`, 300 und 3000 Zweige); `clang` kennt eine ähnliche Grenze (`-fbracket-depth`, Vorgabe 256), hier nicht ausprobiert. Dasselbe Programm lässt sich also unter Linux bauen und unter Windows nicht.
- Programm: von diesem Python-Skript erzeugt (`python gen.py 247 > e247.cres`; Zeile für Zeile ein `else if`, keine Schachtelung im Quelltext):
```python
import sys
n = int(sys.argv[1])
print("i32 main(string[] args) {\n    i64 a = args.length; i64 r = -1;")
print("    if (a == 0) { r = 0; }" + "".join(f"\n    else if (a == {i}) {{ r = {i}; }}" for i in range(1, n)))
print("    print(r.toString()); return 0;\n}")
```
- Erwartet: Übersetzung wie in `cresc` und `cresi` (beide liefern auch für 5000 Zweige das Ergebnis) oder eine Cres-Meldung mit Stelle.
- Beobachtet: `crescc run`/`build`: `C compiler failed (cl, exit code 2): … fatal error C1061: Compilerlimit: zu tiefe Schachtelung von Blöcken`; mit 246 Zweigen geht es (Ausgabe `0`). Gleiche Schwelle (246/247) für `a ? 1 : b ? 2 : …` und `a ?? b ?? …`. 5000 `case` in einem `switch`, 3000 lokale Variablen, 3000 Elemente eines Literals und 300 000 Zeichen in einem String gehen nativ.
  Andere Grenze, gleiche Folge: ein Gleitkommaliteral mit 3000 Ziffern gibt C1064 („Überlauf des internen Puffers durch Token“), weil CGen den Text des Literals übernimmt (1000 Ziffern gehen).
- Vorschlag: `else if` flach ausgeben (`goto` an eine gemeinsame Marke oder `else if` in C, wo die Bedingung keine Anweisungen braucht).
- Dazu: eine `||`-Kette mit 2000 Gliedern endet mit `C1026: Stapelüberlauf im Parser` (300 gehen); eine `+`-Kette über `string` mit 600 Teilen oder über `i32` mit 1200 Gliedern beschäftigt `cl` mehr als fünf Minuten (Ursache: ein einziger C-Ausdruck, `CGen.cres` `binary`; `else if`: `CGen.cres:4739–4749`).
- Echte Schachtelung trifft dieselbe Grenze: 150 Paare aus `if` und `try` … `finally` ineinander scheitern mit C1061, 75 gehen. Große Funktionen und Ausdrücke kosten bei `cl` außerdem viel Zeit (400 Summanden 56 s, 4000 Anweisungen in einer Funktion über 440 s); der C-Code ist richtig.

<a id="pb-137"></a>
#### PB-137 `indexOf`, `contains`, `split`, `replace` suchen nativ in O(n·m)

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Die Textsuche ist linear: `memchr` auf das erste Byte, und wenn zu viele Vergleiche scheitern, weiter mit Knuth-Morris-Pratt (`find_kmp`); auch für `byte[]` (R-13.13). Test: Kapitel 13, Laufzeit `l208`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Umsetzungen verschieden (nur Laufzeit)
- Regel/Stelle: R-13.13 (keine Kosten genannt). Ursache: `cres-compiler/runtime/cres_rt.c:3448–3453` (`str_find64`) und `cres_rt.c:5767–5772` (`bytes_find`): an jeder Bytestelle ein `memcmp` über die ganze Länge des Suchtexts.
- Programm: `a` = 2ᵏ-mal `"a"`, `b` = 2ᵏ⁻¹-mal `"a"` und ein `"b"`; `a.indexOf(b)`.
- Beobachtet (Programm samt Start): nativ 0,4 s (k = 18), 1,7 s (19), 7,2 s (20), in cresc (Suche der Rust-Bibliothek, linear) unter der Messgrenze. Für Text von außen (Protokolle, HTTP-Körper) ist das ein Angriffspunkt.
- Vorschlag: Two-Way- oder Knuth-Morris-Pratt-Suche ab einer Mindestlänge des Suchtexts, oder `memchr` auf das erste Byte als erste Stufe (hilft nur im gewöhnlichen Fall).

<a id="pb-138"></a>
#### PB-138 `ref mut` auf ein Element außerhalb des Vektors: Meldung nativ ohne Index und Länge

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** `ref mut` auf ein Element außerhalb des Vektors oder der Slice nennt nativ Index und Länge wie alle anderen Wege (R-4.33, R-9.2). Test: Kapitel 4, Laufzeit `l59`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Umsetzungen verschieden (Meldungstext)
- Regel/Stelle: R-4.33, R-9.2. Ursache: `cres-compiler/runtime/cres_rt.c:2291` und `2294` (`rt_place_index`: `"Index outside the vector"`, `"Index outside the slice"` statt `Index %lld is outside 0..%lld` wie in `vec_locate`).
- Programm: `i32 main(string[] args) { i64[] v = [1, 2]; ref mut i64 x = mut v[2 + args.length]; x = 5; return 0; }`
- Beobachtet: cresc, cresi `IndexError: Index 2 is outside 0..2`; nativ `IndexError: Index outside the vector`. Alle anderen Wege (Argument, Zuweisung, `+=`, `++`, `replace`, `swap`, Slice, Tupelelement) melden gleich.

<a id="pb-139"></a>
#### PB-139 Vektor aus Tupeln mit mehr als acht Elementen: Schieben um 32 und mehr Bit (undefiniertes Verhalten), mit `CRES_SANITIZE=undefined` bricht ein richtiges Programm ab

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Die Gestalt eines Tupels mit mehr als acht Elementen wird nicht mehr geschoben, sondern als 0 gelesen (`RT_SHP_K`; R-12.6). Test: Kapitel 4, Laufzeit `l60`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ)
- Regel/Stelle: R-12.6, T-8.7. Ursache: `cres-compiler/runtime/cres_rt.h:339–346` (`RT_SHP_K(code, k)` schiebt um `4 * k`; `rt_shp_off` läuft über alle `n` Elemente, auch wenn die Gestalt für `n > 8` immer 0 ist), gerufen aus `cres_rt.c:1998` (`vec_new_t`), `2014 ff.` (`tup_store`), `2057 ff.`, `2070` u. a. Der Kommentar in `cres_rt.h` sagt „Höchstens 8 Elemente“, die Schleifen beachten das nicht.
- Programm: `i32 main(string[] args) { (i64, i64, i64, i64, i64, i64, i64, i64, i64)[] v = [(1, 2, 3, 4, 5, 6, 7, 8, 9)]; print(v[0].8.toString()); return 0; }`
- Erwartet: `9`.
- Beobachtet: Unter Linux (gcc 13, `-fsanitize=undefined`, dieselben Schalter wie `CRES_SANITIZE`) `cres_rt.h:342:40: runtime error: shift exponent 32 is too large for 32-bit type 'unsigned int'`, Exit-Code 99. Ohne Sanitizer stimmt das Ergebnis (gcc -O2, MSVC), weil 0 geschoben wird; ein Compiler darf aus dem Schieben aber schließen, dass die Schleife höchstens acht Durchläufe hat.
- Vorschlag: `rt_shp_off` für `code == 0` direkt `k * sizeof(rv)` liefern lassen; `RT_SHP_K` für `k >= 8` als 0 festlegen.

<a id="pb-140"></a>
#### PB-140 Überlaufmeldung bei `ui64 * ui64` nennt eine falsche (negative) Zahl

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Das Produkt zweier `ui64` steht in der Überlaufmeldung mit der richtigen Zahl, nativ und in `cresc` (R-4.14, R-9.2). Test: Kapitel 4, Laufzeit `l61`.
- Schwere: **niedrig** · Betrifft: nativ, cresc
- Art: Implementierungsfehler (cresc und nativ; nur Meldungstext, debug)
- Regel/Stelle: R-4.13/R-9.2 (OverflowError); die Zahl der Meldung wird in 64/128 Bit gerechnet und läuft selbst über
- Programm:
```
i32 main(string[] args) { ui64 h = 18446744073709551615; print((h * h).toString()); return 0; }
```
- Erwartet: `Overflow: 340282366920938463426481119284349108225 is outside the range of ui64` (cresi)
- Beobachtet: cresc und nativ `Overflow: -36893488147419103231 is outside the range of ui64`
- Vorschlag: das Produkt zweier `ui64` für die Meldung vorzeichenlos in 128 Bit rechnen oder die Zahl in der Meldung weglassen.

<a id="pb-141"></a>
#### PB-141 Zweiter Programmfehler beim Aufräumen: nativ fehlt in der angehängten Meldung die Zeile

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** Die Zeile steht in der Meldung eines Sperrfehlers, bevor sie angehängt wird; der zweite Fehler beim Aufräumen nennt sie also auch nativ (R-9.14, V-1). Test: Kapitel 9, Laufzeit `l26`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ, nur Meldungstext)
- Regel/Stelle: R-9.14, V-1; den Wortlaut legt keine Regel fest, alle übrigen `BorrowError`-Meldungen nennen aber die Zeile. Ursache: `cres-compiler/runtime/cres_rt.c:644–662`: `fatal_v` hängt den zweiten Fehler an und beendet das Programm sofort mit `abort_now()`; die Zeile fügt aber erst `rt_fatal_at` (`cres_rt.c:703–711`, gerufen in 2514–2515) nach der Rückkehr hinzu.
- Programm:
```
class O { public: i64 v = 1; }
i32 main(string[] args) {
    shared O a = new O();
    shared O p = a;
    ref O o = a;
    try {
        p.v = 2;
    } finally {
        p.v = 3;
    }
    print(o.v.toString());
    return 0;
}
```
- Erwartet: `BorrowError: The shared object is locked for reading (line 7); beim Aufräumen außerdem BorrowError: The shared object is locked for reading (line 9)`, Exit 2.
- Beobachtet: cresc und cresi (debug, release, mit Prüfungen) wie erwartet; nativ (debug und release) ohne `(line 9)` am Ende. Exit-Code überall 2.
- Vorschlag: die Zeile vor `fatal_v` in die Meldung setzen (der Sperrfehler kennt sie schon).

<a id="pb-142"></a>
#### PB-142 Mit clang auf ARM64 rechnet das native Programm mit FMA

- **Stand 24.12.2026: behoben, eingecheckt als 94151f42.** `-ffp-contract=off` steht für gcc und clang überall, wo erzeugter Code oder die Laufzeit übersetzt wird (`Toolchain.cres`, `bootstrap.sh`, Werkzeuge, README; R-12.7). Test: Kapitel 12, Laufzeit `l46` (scheitert nur auf einem Ziel mit FMA); auf ARM64 nicht geprüft, weil keins da ist.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Implementierungsfehler (Schalter fehlt)
- Regel/Stelle: R-12.7 („ohne Zusammenfassen zu einer FMA-Operation“, `Cres Execution Model.de.md:53`); Ursache `cres-compiler/src/compiler/driver/Toolchain.cres:1156-1168` (`gccFlags`: nur `-std=c17 -O2`, kein `-ffp-contract=off`) zusammen mit `CGen.cres`, das `a * b + c` als einen C-Ausdruck schreibt (`((x0 * x1) + x2)`)
- Programm: `static f64 f(f64 a, f64 b, f64 c) { return a * b + c; }`
- Erwartet: Multiplikation und Addition je einzeln gerundet, mit jedem Compiler, den README (`CRES_CC=clang`) und Implementation Plan (AArch64 bei der C-Anbindung) nennen
- Beobachtet: gcc fasst mit `-std=c17` nicht zusammen (richtig). clang nimmt seit Version 14 `-ffp-contract=on` an; mit genau den Schaltern von crescc und einem Ziel mit FMA entsteht `vfmadd213sd` (geprüft mit clang 20 und `-mfma`, da kein ARM64-Ziel vorhanden; auf ARM64 gehört FMA zum Grundumfang), mit `-ffp-contract=off` getrennte Befehle. Auf x86-64 ohne `-mfma` kein Fehler
- Vorschlag: `-ffp-contract=off` in `gccFlags` und für die C-Quellen der Laufzeit
- Vollständiges Programm (Zeuge für getrenntes Runden): erwartet `0`; cresc, cresi, nativ mit cl `0`
```
class U { public: static f64 f(f64 a, f64 b, f64 c) { return a * b + c; } }
i32 main(string[] args) { f64 n = args.length > 100 ? 3.0 : 134217728.0; f64 x = 1.0 + 1.0 / n; print(U::f(x, x, -1.0 - 2.0 / n).toString()); return 0; }
```
- Nachweis mit clang 20 (kein ARM64-Ziel vorhanden, deshalb x86-64 mit `-mfma`): die Funktion genau so, wie CGen sie schreibt, `double f(double x0, double x1, double x2) { return ((x0 * x1) + x2); }`, mit x0 = x1 = 1 + 2^-27 und x2 = -1 - 2^-26 aufgerufen: `-std=c17 -O2` ergibt `0`, `-std=c17 -O2 -mfma` ergibt `5.5511151231257827e-17` (Befehl `vfmadd213sd`), `-std=c17 -O2 -mfma -ffp-contract=off` ergibt `0`

## Teil D – Interpreter `cresi`

Diese Befunde zeigen sich nur in `cresi` und in allem, was darauf aufbaut (`crescc run --interp`, `crescc test --interp`, `crescc dap`). Nativ und `cresc` rechnen richtig, wenn nichts anderes dabeisteht.

<a id="pb-143"></a>
#### PB-143 `cresi` (auch `crescc run --interp`, `crescc test --interp`, `crescc dap`) hängt bei Ausdrücken mit etwa 30 Operanden: exponentielle Laufzeit

- **Stand 24.12.2026: behoben, eingecheckt als 24f4f4b8.** Der Eintrag im Fehlerkatalog ist nachgetragen (`vml-maytemp-children-twice`), und `fuzz_lang.py` erzeugt Ketten mit 30 bis 80 Operanden.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (Interpreter)
- Regel/Stelle: Ursache `cres-compiler/interp/src/compiler/interp/VmLower.cres:1094-1117` (`mayTemp`): Bei `binary` mit einem Operanden, der kein Ort ist, werden die Kinder zweimal durchlaufen, erst im `if`-Zweig, dann noch einmal in der allgemeinen Schleife; bei einer linksseitigen Kette `a + a + … + a` verdoppelt sich die Arbeit je Glied
- Programm:
```
i32 main(string[] args) { i32 a = 1; i32 x = a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a + a; print(x.toString()); return 0; }
```
- Erwartet: Ausgabe `30` sofort
- Beobachtet: `cresi run` braucht für 20 Glieder 0,9 s, 24 Glieder 3,8 s, 25 Glieder 8,8 s, 26 Glieder 15,7 s, ab etwa 30 Gliedern praktisch endlos (Abbruch nach 40 s). Gleich bei `string`-Verkettung mit `+` (24 Glieder: 11,5 s) und bei Ketten aus `&&` (24 Glieder: 6,6 s). `crescc diagnose`, `crescc c`, natives Programm und `cresc` sind auch mit 200 Gliedern schnell.
- Vorschlag: den Sonderfall streichen (die allgemeine Schleife tut dasselbe) oder dort zurückkehren

<a id="pb-144"></a>
#### PB-144 i32/ui32 mit f32: cresi rechnet und vergleicht in f32 statt in f64

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Rechnung und Vergleich zwischen Registern nehmen den gemeinsamen Typ aus `Tag::common` (R-4.12), `i32` und `ui32` mit `f32` also `f64`. Test: Kapitel 4, Laufzeit `l53` (alle Rechenarten und Vergleiche, dazu kleine Ganzzahltypen, die bei `f32` bleiben).
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-4.12 (Cres Types.de.md:114, Tabelle: `i32`, `f32` → `f64`), R-4.13. Ursache VmLower.cres:4164–4168 (`arith`: für `Vk::I` neben f32 immer `p = Tag::F32`, auch bei i32/ui32).
- Programm:
```
i32 main(string[] args) { i32 n = 16777217; f32 z = 0.0; f32 e = 16777216.0; print((n + z).toString()); print((n == e).toString()); if (n > e) { print("gt"); } return 0; }
```
- Erwartet: `16777217`, `false`, `gt`. Beobachtet: cresc, nativ richtig; cresi `16777216`, `true`, kein `gt`. Auch das Ergebnis einer einfachen Rechnung ist sichtbar anders (`7 + 0.1f` → `7.1` statt `7.100000001490116`, denn der Typ ist f64). i8/i16/ui8/ui16 mit f32 sind richtig.
- Dazu: betroffen sind `+ - * / %` und alle sechs Vergleiche in jedem Zusammenhang, wenn beide Operanden in Registern liegen; ist einer von einem Lambda erfasst, ist das Ergebnis richtig. `4294967295 (ui32) + 0.0` ergibt `4294967300`. In einer Matrix aus 14.121 Fällen sind 405 falsch, alle `i32`/`ui32` mit `f32`.
- Vorschlag: in `arith` `p = Tag::common(ta, tb)` verwenden.
- Umfang: In einer Reihe von 14.121 erzeugten Rechnungen und Vergleichen über alle Zahltypen gibt es 405 Abweichungen dieser Art, alle mit `i32` oder `ui32` neben `f32`.

<a id="pb-145"></a>
#### PB-145 cresi: ein gewöhnliches Lambda oder eine Kette, die eine `case`-Bindung benutzt, bricht ab

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** `case`-Bindungen, `catch`-Namen, Schleifenvariablen, Zerlegungen und Parameter bekommen ihren Platz jetzt über dieselben Funktionen (`declare`, `declareLent`), die fragen, ob ein Lambda oder eine Kette den Namen erfasst (R-10.7). Test: Kapitel 10, Laufzeit `l14`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Interpreterfehler
- Regel/Stelle: R-8.20, R-10.7. Ursache: `VmLower.cres:3341–3380` (`switchStmt`) legt jede Bindung in ein gewöhnliches Register (`Vk::V`), ohne zu fragen, ob ein Lambda sie als Zelle braucht (`isCellName`); das Lambda liest dann eine leere Zelle.
- Programm:
```
enum E { V(i64 k), N }
class U { public: static void run(Func<void> f) { f(); } }
i32 main(string[] args) {
    E e = E::V(5);
    switch (e) { case V(k): U::run(() => { print(k.toString()); }); case N: print("n"); }
    return 0;
}
```
- Erwartet: `5`.
- Beobachtet: cresc und nativ richtig; `cresi run`, `crescc test --interp` und der Debugger: `IndexError: Index 0 is outside 0..0` aus dem Interpreter selbst. Gilt für jeden Typ, auch für Ketten im Zweig (`xs.seq().filter((i64 x) => x > k)`). `own`-Lambdas und Schleifenvariablen gehen. Kein Test im Repo deckt den Fall ab.

<a id="pb-146"></a>
#### PB-146 cresi: ein Lambda, das eine `ref mut`-Bindung an eine lokale Variable erfasst, endet mit IndexError

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Bindet `ref` oder `ref mut` eine ganze Variable und erfasst ein Lambda den neuen Namen, bekommt auch die Variable dahinter eine Zelle (`gatherCells` folgt den Bindungen, auch über mehrere). Test: Kapitel 10, Laufzeit `l15`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (nur cresi: debug, release, Prüfmodus)
- Regel/Stelle: R-10.7/R-5.17 (gewöhnliche Lambdas dürfen den Borrow lesen und schreiben, beide Prüfungen nehmen an); Ursache: `cres-compiler/interp/src/compiler/interp/VmLower.cres:1797–1819` (`borrowPlace`, Zweig `srcName != ""`): Der zweite Name übernimmt Register und Art der Quelle (`vKinds.push(ak)`), auch wenn `isCellName(name)` gilt. `lambda()` (`:4473–4486`) erfasst dann `srcKind = 1` (kein Zellplatz), der Rumpf erwartet eine Zelle. Alle anderen Wege in `borrowPlace` und `refBinding` legen die Zelle an.
- Programm:
```
class S { public: static i64 ap(Func<i64, i64> f) { return f(1); } }
i32 main(string[] args) {
    i64 r = 5;
    ref mut i64 q = mut r;
    q = S::ap((i64 x) => q - x);
    print(q.toString());
    return 0;
}
```
- Erwartet: `4`
- Beobachtet: cresc `4`; cresi (debug, release, chk) „IndexError: Index 0 is outside 0..0“, Exit 2. Ebenso bei `string`, Tupeln, Typparametern (`ref mut T`), `ref mut` auf einen `mut`-Parameter oder auf eine andere `ref mut`-Bindung, verschachtelten Lambdas, sofort aufgerufenen Lambdas und bei Ketten, deren Lambda aufgerufen statt eingesetzt wird (`i64 z = v.seq().map((i64 x) => q - x).max() ?? 0;`). Richtig ist es, wenn auch die Quelle `r` von einem Lambda erfasst wird (dann ist sie schon eine Zelle), bei Elementen, Feldern, `Map.at`, `for (mut …)`, `mut`-Parametern selbst und lesendem `ref`. Nativ richtig.

<a id="pb-147"></a>
#### PB-147 Lambda in `base(…)`-Argumenten, das Konstruktorparameter erfasst: cresi bricht ab

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Die Suche nach erfassten Namen geht über den ganzen Konstruktor einschließlich der Argumente von `base(…)` (R-7.6, R-10.8). Test: Kapitel 10, Laufzeit `l16` (Lambdas und Ketten, auch in einer eigenen Exception).
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-7.6, R-10.8; Ursache VmLower.cres:71 (`l.collectCells(node.kids[node.kids.length - 1]);` sucht erfasste Namen nur im Rumpf des Konstruktors, nicht in den Argumenten von `base`).
- Programm:
```
class A { public: i64 r; constructor(Func<i64> f) { r = f(); } }
class B : A { public: constructor(i64 n, own i64[] w) : base(() => n + w.length) { print(n.toString()); } }
i32 main(string[] args) { B b = new B(4, [1, 2, 3]); print(b.r.toString()); return 0; }
```
- Erwartet: `4`, `7`. Beobachtet: cresc, nativ richtig; cresi Exit 2 `IndexError: Index 0 is outside 0..0`.
- Programm (`mut`-Parameter; erwartet `9`, `9`, cresi `IndexError`):
```
class A { public: constructor(Func<i64> f) { discard f(); } }
class B : A { public: constructor(mut i64 n) : base(() => { n = 9; return n; }) { print(n.toString()); } }
i32 main(string[] args) { i64 z = 1; B b = new B(mut z); print(z.toString()); return 0; }
```
- Dazu: Es genügt eine Kette ohne ein einziges Lambda im Quelltext, etwa `constructor(i32[] v) : base(v.seq().count())`, oder in einer eigenen Exception `constructor(string[] p) : base(p.seq().join(","))`; das ist ein häufiges Muster.
- Vorschlag: `collectCells` auch über die Argumente von `base` laufen lassen; ein Konformitätstest mit einer Kette in `base(…)`.

<a id="pb-148"></a>
#### PB-148 Aufruf eines Funktionswerts: ein späteres Argument ändert ein früheres

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Argumente eines Funktionswerts laufen durch dieselbe Stelle wie die einer Methode (`settled`): Kann ein späteres Argument die Variable ändern, deren Register der Operand wäre, wird der Wert kopiert (R-8.2). Test: Kapitel 8, Laufzeit `l146`; dazu die Tabelle `combos.py --operands`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-8.2 (Cres Statements and Expressions.de.md:23). Ursache: VmLower.cres:5112–5156 (`invokeValue`): Das Register einer Variablen wird unverändert als Argument übernommen; die Prüfung „ändert ein späteres Argument diese Variable?“ mit Kopie, die `args` in VmLower.cres:4960–4971 macht, fehlt.
- Programm:
```
class U { public:
    static i64 bump(mut i64 x) { x = x * 10; return x; }
    static string run(Func<i64, i64, string> f) { i64 i = 1; string s = f(i, ++i); i = 1; return s + "|" + f(i, bump(mut i)); }
}
i32 main(string[] args) { print(U::run((i64 a, i64 b) => a.toString() + "," + b.toString())); return 0; }
```
- Erwartet: `1,2|1,10` (Argumente von links nach rechts ausgewertet)
- Beobachtet: cresc, nativ `1,2|1,10`; cresi (debug, release, chk) `2,2|10,10`. Betroffen: Parameter vom Typ Func, lokale own-Lambdas, direkt gerufenes Lambda `((i64 a, i64 b) => …)(i, ++i)`, Funktionswerte in Feld und Element, alle Registerarten (i64, f64, string).
- Matrix (8 Orte × 8 Änderungsarten × 4 Formen × 15–21 Stellen je Typ): Abweichung bei allen Typen (i64, i32, ui8, ui64, f64, f32, bool, char, string, string?), wenn das frühere Argument eine lokale Variable oder ein `ref mut`-Name auf sie ist und das spätere sie mit `++`, `mut`-Argument, `replace` oder `take` ändert. Alle übrigen Stellen (Methoden, Konstruktoren, Operatoren, Literale, Indizes, Interpolation) sind richtig; cresc und nativ haben in der ganzen Matrix keine Abweichung.
- Typverletzung: Ist `string? x` im `if (x != null)` verengt, kommt mit `fn(x, take(mut x))` im Lambda `null` in einem Parameter vom Typ `string` an; Rechnen damit endet mit `InternalError: Arithmetik auf diesen Werten`.
- Vorschlag: dieselbe Behandlung wie in `args` (oder `args` benutzen).
- Programm (Typverletzung bei Verengung; erwartet `t1,t1` wie cresc und nativ, cresi `InternalError: Arithmetik auf diesen Werten`):
```
class U { public: static string run(Func<string, string?, string> f, string? s) { string? x = s; if (x != null) { return f(x, take(mut x)); } return "leer"; } }
i32 main(string[] args) { print(U::run((string a, string? b) => a + "," + (b ?? "null"), "t" + 1.toString())); return 0; }
```

<a id="pb-149"></a>
#### PB-149 Argumente einer Enum-Variante: string-Variable wird von einem späteren Argument geändert

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Wie PB-148 für die Argumente einer Enum-Variante, auch bei `string?`, `shared` und verengten Variablen, die ein späteres Argument mit `take` leert. Test: Kapitel 8, Laufzeit `l147`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-8.2 (Cres Statements and Expressions.de.md:23); Ursache VmLower.cres:4658–4673 (`v = boxed(v); s.args.push(v);` – für V-Register einer Variablen ist `boxed` keine Kopie).
- Programm:
```
enum E { Q(string a, string b), Z }
class U { public: static string app(mut string x) { x = x + "b"; return x; } }
i32 main(string[] args) { string t = "a"; E e = E::Q(t, U::app(mut t)); switch (e) { case Q(a, b): print(a + "," + b); break; default: break; } return 0; }
```
- Erwartet: `a,ab`. Beobachtet: cresc, nativ `a,ab`; cresi `ab,ab`. Ganzzahlen sind nicht betroffen (sie werden beim Einpacken kopiert). Ebenso mit `string?` und mit einer verengten nullbaren Variable, die das spätere Argument mit `take` leert.
- Programm (verengt; erwartet `t1,t1` wie cresc und nativ, cresi `InternalError: Arithmetik auf diesen Werten`):
```
enum E { Q(string a, string? b), Z }
class U { public: static string? mk(string s) { return s + "1"; } }
i32 main(string[] args) { string? x = U::mk("t"); if (x != null) { E e = E::Q(x, take(mut x)); switch (e) { case Q(a, b): print(a + "," + (b ?? "null")); break; default: break; } } return 0; }
```

<a id="pb-150"></a>
#### PB-150 `ref mut` auf eine erfasste Variable in einem gewöhnlichen Lambda: das Schreiben geht verloren

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Eine erfasste Variable wird in `ref mut` als Ort gebunden (neuer Befehl `CELLREF`), auch ein Tupel und die Variable eines äußeren Lambdas. Test: Kapitel 10, Laufzeit `l17`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-8.16, R-8.19 (`ref mut T x = mut ort;` ändert den Ort), R-5.24. Ursache VmLower.cres:1757–1777 (`borrowPlace`) mit VmLower.cres:937–984 (`evalPlace`): Die erfasste Variable (Zelle) wird als Wert statt als Ort gebunden.
- Programm:
```
class U { public: static void run(Func<void> f) { f(); } }
i32 main(string[] args) { i64 x = 1; U::run(() => { ref mut i64 r = mut x; r = 42; }); print(x.toString()); return 0; }
```
- Erwartet: `42`. Beobachtet: cresc, nativ `42`; cresi `1`. Ebenso mit string (`a` statt `ab`), mit einem Tupel (`ref mut (i64, i64) r = mut t; r.0 = 5;` bleibt `1 2`), über einen Aufruf `U::inc(mut r)` und bei einer Variablen des äußeren Lambdas (2 statt 7). `ref mut i64 r = mut t.1` (Element) ist richtig.
- Programm (Tupel; erwartet `5 2`, `5 8`, `70 9`; cresi `1 2`, `1 8`, `70 9`):
```
class U { public: static void run(Func<void> f) { f(); } static void inc(mut i64 q) { q++; } static void tup(mut (i64, i64) q) { q.0 = 70; } }
i32 main(string[] args) { (i64, i64) t = (1, 2); U::run(() => { ref mut (i64, i64) r = mut t; r.0 = 5; }); print($"{t.0} {t.1}"); U::run(() => { ref mut i64 r = mut t.1; r = 8; }); print($"{t.0} {t.1}"); U::run(() => { t.0++; U::inc(mut t.1); U::tup(mut t); }); print($"{t.0} {t.1}"); return 0; }
```
- Programm (Variable des äußeren Lambdas; erwartet `7`, cresi `2`):
```
class U { public: static void run(Func<void> f) { f(); } }
i32 main(string[] args) { U::run(() => { i64 x = 1; U::run(() => { x++; ref mut i64 r = mut x; r += 5; }); print(x.toString()); }); return 0; }
```

<a id="pb-151"></a>
#### PB-151 cresi: `take(mut m.at(k))` und `replace(mut m.at(k), null)` lassen den alten Wert stehen

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Ein Ergebnis `ref mut T` bleibt auch dann ein Ort, wenn dort gerade ein Wert ohne Daten steht oder hineinkommt: `take` und `replace` schreiben `null` (R-5.7, V-3). Test: Kapitel 8, Laufzeit `l155`. Neu gefunden, nicht behoben, weil es `cresc` und den nativen Code betrifft: `replace` an einem solchen Ergebnis, das gerade `null` hält, verliert dort das Schreiben (`programme/null_place_result.cres`).
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-5.7, V-3, F-4 (Cres Design Decisions.de.md:562: `replace` und `take` nehmen auch ein Ergebnis `ref mut T` mit Grundtyp). Ursache: VmExec.cres:3506–3510 (`placeSet`): `if (p.k != Tag::PLACE || ((v.k < Tag::BOOL || v.k > Tag::STR) && …)) { return; }`. `null` (Tag NULL liegt vor BOOL) wird deshalb nie an den Ort geschrieben; gerufen aus VmLower.cres:5236–5242 (`qKind == 6`, PLACEGET/PLACESET).
- Programm 1 (nur Standardbibliothek):
```
using cres.collections.Map;
class U { public: static i64? nul() { return null; } }
i32 main(string[] args) { Map<i64, i64?> m = new Map<i64, i64?>(); m.put(1, 5); m.put(2, 6); i64? o = take(mut m.at(1)); i64? p = replace(mut m.at(2), U::nul()); print((o?.toString() ?? "null") + (p?.toString() ?? "null")); print((m.at(1)?.toString() ?? "null")); print((m.at(2)?.toString() ?? "null")); return 0; }
```
- Programm 2 (eigene Klasse, `take`):
```
class K { public: i64? f = 5; ref mut i64? at() mut { return mut f; } }
i32 main(string[] args) { K k = new K(); i64? o = take(mut k.at()); print((o ?? 0).toString() + (k.f ?? 0).toString()); return 0; }
```
- Erwartet: Programm 1 `56`, `null`, `null`; Programm 2 `50`. Beobachtet: cresc und nativ (debug, release) richtig; cresi (debug, release, chk) `56`, `5`, `6` und `55`: Der Wert wird geliefert und bleibt zugleich am Ort, ohne Fehler.
- Umfang (`i64?` und `string?`): Ergebnis `ref mut T?` einer eigenen Methode, eines generischen Behälters (auch über `shared`) und von `Map.at`. `replace` mit einem Wert ungleich null ist richtig, ebenso `take` an Variable, Feld, Element, Tupelelement und erfasster Variable. Mit nullbaren Tupeln und `shared X?` siehe PB-040.
- Hinweis: Hinter einem Namen (`ref mut i64? r`, Parameter `mut i64? x`) lehnen beide Prüfer `take` und `replace` ab (R-8.19, R-5.12), an einem Ergebnis nehmen sie es an. Der Satz aus F-4 nennt `take` an einem Ergebnis `ref mut T` ausdrücklich, und `take` gibt es nur für nullbare Orte; deshalb gilt das Programm hier als erlaubt. Wäre die Ablehnung gewollt, fehlte sie in beiden Prüfern.
- Schlimmster Fall (Tupel mit eigenem Teil, nur Standardbibliothek): Das Objekt gehört danach zwei Stellen, cresi liest es nach der Freigabe:
```
using cres.collections.Map;
class P { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
i32 main(string[] args) { Map<i64, (P, i64)?> m = new Map<i64, (P, i64)?>(); m.put(1, (new P("a" + 1.toString()), 1)); { (P, i64)? o = take(mut m.at(1)); print((o == null).toString()); } print("nach"); (P, i64)? q = take(mut m.at(1)); if (q != null) { print("noch da " + q.0.s); } else { print("leer"); } return 0; }
```
  cresc: `false`, `~a1`, `nach`, `leer` (richtig). cresi debug und release: `false`, `~a1`, `nach`, `noch da a1`; cresi-chk: `Internal error (access checking): read of a field of a freed object`. Nativ: `false`, `nach`, `noch da a1`, `~a1` (die Entnahme liefert nur eine Sicht, das Tupel bleibt in der Map; siehe PB-040).

<a id="pb-152"></a>
#### PB-152 Endwert eines `mut`-Parameters wird vom Destruktor eines davor stehenden own-/shared-Parameters überschrieben

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Der Endwert steht beim Verlassen im Fenster des gerufenen Rahmens und wird vor den Destruktoren der Parameter beiseitegelegt, wenn es welche gibt; der gemeinsame Puffer `back` ist weg (R-8.19, V-7). Test: Kapitel 8, Laufzeit `l153` (Methoden, Konstruktoren, Funktionswerte, auch nach einer Exception).
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-8.19 (Cres Statements and Expressions.de.md:85 ff.), V-7. Ursache VmLower.cres:697–711 (`paramMode`: Die Rückgabe BACKPUT läuft beim Verlassen vor dem DROP des früheren Parameters) und VmExec.cres:56 (`backPut` legt in den gemeinsamen Puffer `it.back[Argumentindex]`, den jeder Aufruf im Destruktor wieder benutzt).
- Programm (ebenso mit Konstruktor, Exception, `shared` und Lambda):
```
class D { public: destructor() { i32 q = 7; U::g(1, mut q); } }
class U { public: static void g(i32 y, mut i32 x) { x = 500 + y; } static void f(own D d, mut i32 a) { a = 42; } }
i32 main(string[] args) { i32 z = 1; U::f(new D(), mut z); print(z.toString()); return 0; }
```
- Erwartet: `42`. Beobachtet: cresc, nativ `42`; cresi `501`. Nötig ist nur, dass der Destruktor einen Aufruf mit einem `mut`-Grundwert am selben Argumentindex macht.
- Programm (Konstruktor; erwartet `d501`, `42`, cresi `501` statt `42`):
```
class D { public: destructor() { i32 q = 7; U::g(1, mut q); print("d" + q.toString()); } }
class U { public: static void g(i32 y, mut i32 x) { x = 500 + y; } }
class C { public: constructor(own D d, mut i32 a) { a = 42; } }
i32 main(string[] args) { i32 z = 1; C c = new C(new D(), mut z); print(z.toString()); return 0; }
```
- Programm (own-Lambda; ebenso):
```
class D { public: destructor() { i32 q = 7; U::g(1, mut q); print("d" + q.toString()); } }
class U { public: static void g(i32 y, mut i32 x) { x = 500 + y; } }
i32 main(string[] args) { i32 z = 1; Func<own D, mut i32, void> f = own (own D d, mut i32 a) => { a = 42; }; f(new D(), mut z); print(z.toString()); return 0; }
```

<a id="pb-153"></a>
#### PB-153 Allgemeiner Code: ein gewöhnliches Lambda gibt eine erfasste Variable vom Typ `T` als `mut`-Argument weiter – cresi verliert die Änderung

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Variablen in Zellen und in der Umgebung eines Lambdas sind im allgemeinen Code Orte wie Variablen in Registern (`placeArg`). Test: Kapitel 10, Laufzeit `l18`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: wie PB-120, R-10.8. Ursache VmLower.cres `mutDynArg`: `if (vi < 0 || vKinds[vi] != Vk::V) { return -1; }` – eine Variable in einer Zelle (erfasst) oder in der Umgebung des Lambdas wird nicht als Ort behandelt.
- Programm:
```
class U { public: static void run(Func<void> f) { f(); } static own T c<T>(own T a, Func<mut T, void> g) { run(() => { g(mut a); }); return a; } }
i32 main(string[] args) { print(U::c(4, (mut i32 x) => { x++; }).toString()); return 0; }
```
- Erwartet: `5`. Beobachtet: cresc, nativ `5`; cresi `4`; danach auch außerhalb des Lambdas (`g(mut b)` an einer Variablen, die irgendwo erfasst wird: 4 statt 6).

<a id="pb-154"></a>
#### PB-154 `f(mut v[i], …)`: ändert ein späteres Argument den Index, schreibt cresi den Endwert an ein anderes Element

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Objekt und Index eines `mut`-Arguments werden bei seiner Auswertung festgehalten, wenn ein späteres Argument sie ändern kann (`argsUpdate`); der Endwert geht an diesen Ort (R-8.2, R-8.19). Test: Kapitel 8, Laufzeit `l151`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-8.2 (Cres Statements and Expressions.de.md:23, Argumente von links nach rechts), R-8.19 (:82, „jede Zuweisung wirkt am Ort des Aufrufers“). Ursache VmLower.cres:751–782 (`mutPrimArg` merkt für das Zurückschreiben mit `wbI.push(pIdx)` das Register der Indexvariablen selbst, nicht seinen Wert; die Kopie in `args`, 4960–4971, und die fehlende in `invokeValue` betreffen nur den Wert des Arguments).
- Programm:
```
class U { public: static void add(mut i64 a, i64 b) { a += b; } }
i32 main(string[] args) { i64[] v = [10, 20, 30, 40]; i64 i = 1; U::add(mut v[i], ++i); print($"{v[0]} {v[1]} {v[2]} {v[3]}"); return 0; }
```
- Erwartet: `10 22 30 40`. Beobachtet: cresc, nativ `10 22 30 40`; cresi (debug, release, chk) `10 20 22 40` – der Wert von `v[1]` plus 2 steht in `v[2]`, `v[1]` ist unverändert. Liegt der neue Index hinter dem Ende, endet das Programm mit einem falschen `IndexError` (`v[i][i]` in der Matrix).
- Betroffen: Vektor, festes Array, Slice, Vektor in einem Feld, `v[k][i]`; statische und Instanzmethode, Konstruktor, Funktionswert; Index als Variable von i64/i32/ui8 oder `ref mut`-Alias; Änderung durch `++i` oder einen Aufruf `g(mut i)`. Richtig: `f(mut v[i], mut i)`, Index `i + 0`, Feld, Element, erfasste Variable, `v[i].z`, `v[i].0`, Zuweisungen und Verbundzuweisungen (13 Indexarten × 15 Träger × 12 Operationen: ohne die `mut`-Argumente 3288 Fälle, davon 2829 angenommen, 0 Abweichungen in cresi und nativ).
- Programm (neuer Index hinter dem Ende; erwartet `10 22`, cresi `IndexError: Index 2 is outside 0..2`):
```
class U { public: static void add(mut i64 a, i64 b) { a += b; } }
i32 main(string[] args) { i64[] v = [10, 20]; i64 i = 1; U::add(mut v[i], ++i); print($"{v[0]} {v[1]}"); return 0; }
```

<a id="pb-155"></a>
#### PB-155 cresi: `mut s[i]` an einer Slice schreibt nach einer Exception den Endwert an die falsche Stelle des Vektors

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Das Zurückschreiben nach einer Exception rechnet den Anfang der Slice ein und läuft über dieselbe Funktion wie ohne Exception (R-8.19, R-4.51). Test: Kapitel 8, Laufzeit `l152`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (nur cresi)
- Regel/Stelle: R-8.19 („Der Aufrufer sieht den zuletzt zugewiesenen Wert auf jedem Weg …, auch nach einer Exception“), R-4.51. Ursache: `VmExec.cres:3683–3694` (`backPlace` benutzt den Index ohne den Anfang `ov.y` der Slice).
- Programm:
```
class K {
public:
    static void set(mut i32 x) { x = 99; throw new Exception("e"); }
    static void go(mut Slice<i32> s) { try { set(mut s[1]); } catch (Exception e) { } }
}
i32 main(string[] args) {
    i32[] v = [1, 2, 3, 4];
    K::go(mut v[2..4]);
    print($"{v[0]} {v[1]} {v[2]} {v[3]}");
    return 0;
}
```
- Erwartet: `1 2 3 99`
- Beobachtet: cresi `1 99 3 4` (debug, release, `--check-access` ohne Meldung); cresc und nativ `1 2 3 99`. Ohne Exception ist cresi richtig. Der Schreibzugriff trifft ein Element außerhalb der übergebenen Slice.
- Vorschlag/Frage: `ov.y` addieren und die Grenze der Slice prüfen.

<a id="pb-156"></a>
#### PB-156 `n += Kette` liest `n` in crescc und cresi erst nach der Kette: falscher Wert

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Die Umschreibung von Ketten zieht die Kette nur bei `=` vor die Anweisung, nicht bei `op=` (`Desugar.hoistable`, wie `desugar.rs`); das Ziel wird vorher gelesen (R-8.2). Betraf `cresi` und den nativen Code. Test: Kapitel 8, Laufzeit `l154`.
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (cresi und nativ; cresc richtig)
- Regel/Stelle: R-8.2 (Auswertung von links nach rechts); Ursache: `Desugar.cres:664–668` (`hoistable`: `x.kind == "assign" && x.kids[0].kind == "name"` ohne Prüfung des Operators) – die Kette wird auch bei `+=`, `-=`, `*=` … vor die Anweisung gezogen. `desugar.rs:287` verlangt `AssignOp::Assign`.
- Programm:
```
class C { public: i64 total = 1;
    i64 bump(i64 x) mut { total = 100; return x; }
    void run() mut { i64[] v = [1, 2]; total += v.seq().map((i64 x) => bump(x)).sum(); } }
i32 main(string[] args) { C c = new C(); c.run(); print(c.total.toString()); return 0; }
```
- Erwartet: `4` (1 zuerst gelesen, dann 3), wie bei `this.total += …`, `total = total + …` und jedem anderen Ausdruck rechts
- Beobachtet: cresc `4`; cresi und nativ (debug und release) `103`. Ebenso `n += …` mit einer erfassten lokalen Variablen, `s += ….join("")` (`Zbc` statt `abc`), `n += ….fold(n, …)` (54 statt 5).

<a id="pb-157"></a>
#### PB-157 Element eines Tupels ab sechs Ebenen als Ort: cresi InternalError

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Wege durch Tupel stehen in einer Tabelle je Funktion (`VmPath`), ohne Grenze für Tiefe und Breite (R-4.49). Test: Kapitel 4, Laufzeit `l54`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-4.49; VmLower.cres:2645–2671 (Pfad hat fünf Stufen, sonst `internal("Element eines Tupels zu tief verschachtelt")`).
- Programm:
```
i32 main(string[] args) { ((((((i32, i32), i32), i32), i32), i32), i32) t = ((((((1, 2), 3), 4), 5), 6), 7); t.0.0.0.0.0.0 = 50; print(t.0.0.0.0.0.0.toString()); return 0; }
```
- Erwartet: `50`. Beobachtet: cresc, nativ `50`; cresi `InternalError: Element eines Tupels zu tief verschachtelt`.
- Dieselbe Ursache, andere Grenze: Auch ein Element mit dem Index 255 oder höher ist kein Ort. `t.255 = 7;` an einem Tupel mit 256 Elementen, `ref mut i64 r = mut t.298;`, `U::inc(mut t.298)` und `v[0].0.0.0.0.0.0 = 50;` enden in cresi mit demselben InternalError; cresc und nativ richtig. Index 254, fünf Ebenen, Lesen (`t.298`) und Schreiben in ein Objekt am Ende (`t.0.0.0.0.0.0.v = 50`) gehen. Eine Grenze für Tupel nennt die Spezifikation nicht.

<a id="pb-158"></a>
#### PB-158 Slice-Grenze aus einer verengten nullbaren Variable, die die zweite Grenze leert: cresi nimmt 0 als Anfang

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Wie PB-148 für die Grenzen einer Slice und eines Bereichs (R-8.2, R-8.7). Test: Kapitel 8, Laufzeit `l148`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-8.2, R-8.7. Ursache VmLower.cres:4414–4437 (`slice`: `lo = boxed(lo)` ist für ein V-Register einer Variablen keine Kopie; die spätere Grenze ändert das Register).
- Programm:
```
class U { public: static i64? mk(i64 x) { return x; } }
i32 main(string[] args) { i64[] v = [0, 1, 2, 3, 4, 5, 6, 7]; i64? n = U::mk(2); if (n != null) { Slice<i64> s = v[n..take(mut n) + 3]; print(s.length.toString() + " " + s[0].toString()); } return 0; }
```
- Erwartet: `3 2`. Beobachtet: cresc, nativ `3 2`; cresi `5 0`. Mit i64-Grenzen (`v[i..++i]`) richtig; Rechnen und Literale mit derselben Variable richtig.

<a id="pb-159"></a>
#### PB-159 `replace(mut v[f(mut s)], s)`: der schon ausgewertete Text wird vom Index des Ziels geändert

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Wie PB-148 für den Wert von `replace`: Er bleibt, wie er war, wenn die Auswertung des Ziels die Variable ändert. Test: Kapitel 8, Laufzeit `l149`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: E-Ersetzen (Cres Ownership Core Calculus.de.md:185, 430: erst `e`, dann der Ort; siehe PB-300). Ursache VmLower.cres:5191–5195: `v = value(wert, true, -1); v = boxed(v)` ist bei einer `string`-Variable deren Register, keine Kopie; das danach ausgewertete Ziel ändert es.
- Programm:
```
class U { public: static i64 chg(mut string x) { x = "xyz"; return 1; } }
i32 main(string[] args) { string[] v = ["a", "b", "c"]; string s = "s"; string o = replace(mut v[U::chg(mut s)], s); print(o + v[1] + s); return 0; }
```
- Erwartet: `bsxyz` (Wert zuerst, wie cresc, nativ und wie cresi selbst mit i64). Beobachtet: cresi `bxyzxyz`.

<a id="pb-160"></a>
#### PB-160 `x = Vectors::compare(x, y)` mit `i32`: cresi überschreibt den Operanden vor dem Vergleich, falsches Ergebnis

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** `Vectors::compare` schreibt sein Ergebnis erst nach dem letzten Lesen seiner Operanden in das Ziel (R-13.26). Test: Kapitel 8, Laufzeit `l150`.
- Schwere: **schwer** · Betrifft: cresi
- Art: Implementierungsfehler (cresi)
- Regel/Stelle: R-13.26 (`Vectors.compare`, Cres Standard Library.de.md:412 ff.), R-8.2. Ursache: VmLower.cres:4571–4600 (`intCompare`): `d = dest(Vk::I, Tag::I32, dst)` ist bei einer Zuweisung das Register der Variablen; der erste Befehl `KI d, -1` (4590) steht vor `JCI a, b`, das `a` oder `b` aus demselben Register liest. Dieselbe Falle ist bei `&&`/`||` seit M53 behoben (Kommentar in `binary`), hier nicht; alle anderen Stellen mit `dest(…, dst)` schreiben das Ziel mit dem letzten Befehl.
- Programm:
```
using cres.collections.Vectors;
i32 main(string[] args) { i32 x = 5; i32 y = 3; x = Vectors::compare(x, y); print(x.toString()); x = 3; y = 5; y = Vectors::compare(x, y); print(y.toString()); return 0; }
```
- Erwartet: `1`, `-1` (cresc, nativ). Beobachtet: cresi (debug, release, chk) `-1`, `1`.
- Betroffen ist nur `i32` (Ziel und Operand in einem Register); mit `i64` als Ziel richtig, weil dort ein eigenes Register entsteht.

<a id="pb-161"></a>
#### PB-161 cresi: zwei Konstruktoren einer Klasse auf derselben Zeile werden verwechselt

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Der Konstruktor wird über seine Nummer in der Klasse gefunden, nicht über die Zeile (R-7.5). Test: Kapitel 7, Laufzeit `l49`.
- Schwere: **mittel** · Betrifft: cresi
- Art: Interpreterfehler
- Regel/Stelle: R-7.5. Ursache: `VmLower.cres:433` (`ctorParamTy`) sucht den Konstruktor nur nach der Zeile, nicht nach der Spalte.
- Programm:
```
class A { public: i32 k; constructor(i32 x) { k = x; } constructor(own A x) { k = x.k + 10; } }
i32 main(string[] args) { print(new A(new A(5)).k.toString()); return 0; }
```
- Erwartet: `15`.
- Beobachtet: cresc und nativ richtig, cresi falsche Werte, Lecks oder `InternalError`, je nach Parametertypen.

<a id="pb-162"></a>
#### PB-162 cresi: nach `lock` oder `write` wird ein Tupel im `Mutex` oder `RwLock` nie mehr freigegeben

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Die Sicht, die `lock` und `write` dem Lambda geben, wird nach dem Block nicht mehr an die Stelle des eigenen Tupels geschrieben; nur geänderte Teile gehen zurück. Test: Kapitel 16, Laufzeit `l66`.
- Schwere: **mittel** · Betrifft: cresi
- Art: Interpreterfehler
- Regel/Stelle: R-16.10 ff., Invariante I-1 (der Prüfmodus bemerkt es nicht)
- Programm:
```
using cres.sync.Mutex;
class Box { public: destructor() { print("~Box"); } }
i32 main(string[] args) {
    { Mutex<(Box, i32)> m = Mutex<(Box, i32)>::open((new Box(), 2)); m.lock((mut (Box, i32) x) => { x.1 = 5; }); }
    print("ende");
    return 0;
}
```
- Erwartet: `~Box`, `ende`.
- Beobachtet: cresc und nativ richtig; in cresi läuft der Destruktor nie. Ohne den Aufruf von `lock`, mit `Mutex<Box>`, `Mutex<Box[2]>` und `Mutex<(Box, i32)[]>` ist es richtig. Vermutung: Das Zurückschreiben des Tupels in den Zustand (`Tag::PLACE`, `Sync.cres:1482–1492`) legt eine Sicht statt des Eigentums ab.

<a id="pb-163"></a>
#### PB-163 cresi hält die zugesagten 10.000 verschachtelten Aufrufe nicht ein, wenn die Methoden `try` enthalten: im Thread ab etwa 9.000, bei zwei `try` je Methode auch in `main`

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Die Abschnitte eines `try` laufen in derselben Befehlsschleife wie der Rest der Methode; offene `try` stehen in einer Liste, und eine Exception sucht dort (R-12.10). Damit erreicht `cresi` überall 10 000 Aufrufe, in `main` und in Threads, mit einem oder mehreren `try` je Methode, in `catch` und `finally`. Für Rückrufe aus eingebauten Methoden (`sort`) reserviert ein Thread jetzt 2 GB Adressraum; dazu setzt `cresi` die Größe vor seinem ersten Thread, weil Windows sonst einen kleineren weiterbenutzte. Tests: Kapitel 12, Laufzeit `l44`; Kapitel 16, Laufzeit `l67`.
- Schwere: **mittel** · Betrifft: cresi
- Art: Implementierungsfehler (nur cresi; cresc und nativ richtig)
- Regel/Stelle: R-12.10 (Cres Execution Model.de.md:66: „Jede Implementierung garantiert mindestens 10 000 verschachtelte Methodenaufrufe“), R-16.21 (gilt für jeden Thread). Ursache: Jeder Rumpf eines `try`, `catch` und `finally` und jeder Rückruf aus einer eingebauten Methode (`sort`) läuft als eigener Aufruf von `VmExec.exec` auf dem Stapel des Wirts (`protect`, `cres-compiler/interp/src/compiler/interp/VmExec.cres:3243–3338`); ein solcher Aufruf belegt rund 107 KB. Der Stapel des Hauptthreads (nutzbar 1983 MB) reicht damit für etwa 18.500 Ebenen, der eines anderen Threads (959 MB) für knapp 9.000. Die Zählung der Aufrufe (12.000) greift erst später.
- Programm:
```
using cres.sync.Thread; using cres.sync.Task;
class K {
public:
    static i64 f(i64 n) {
        if (n == 0) { return 0; }
        try { return 1 + K::f(n - 1); } catch (Exception e) { return -1; }
    }
}
i32 main(string[] args) {
    Task<i64> t = Thread::spawn(own () => K::f(9500));
    print(t.join().toString());
    return 0;
}
```
- Erwartet: `9500`.
- Beobachtet: cresc und nativ (debug/release) `9500`; cresi (debug, release, chk) `StackOverflowError: The call stack is larger than 959 MB`, Exit 2. Größte erreichte Tiefe in cresi (Ziel 9990; nativ und cresc erreichen sie überall):

  | Rekursion | `main` | Thread |
  |---|---|---|
  | ohne `try`, über Konstruktor, Destruktor, `toString`, `partitionPoint` | ≥ 9990 | ≥ 9990 |
  | im `try` (mit `catch` oder `finally`), im `catch`, im `finally` | ≥ 9990 | 8975 |
  | `sort` im `compareTo` | ≥ 9990 | 8467 |
  | zwei `try` ineinander je Methode | 9287 | 4487 |
  | drei `try` ineinander | 6165 | 2965 |

- Vorschlag: Abschnitte ohne neuen Aufruf von `exec` ausführen (Stapel der offenen Abschnitte im Rahmen), oder den Rahmen von `exec` verkleinern; `check.py stack` um `try` und Threads in cresi erweitern.

<a id="pb-164"></a>
#### PB-164 Prüfmodus `--check-access`/`--check-invariants` meldet jeden `try` in einem gesperrten Bereich als Verstoß

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Mit PB-163 endet mit einem Abschnitt eines `try` kein Aufruf mehr; die Prüfung der Sperren läuft nur am Ende der Methode (T-4.8). Test: Kapitel 9, Laufzeit `l25`.
- Schwere: **mittel** · Betrifft: cresi
- Art: Implementierungsfehler (nur cresi, nur Prüfmodus)
- Regel/Stelle: T-4.8 („Nach jedem Aufruf prüft der Modus, dass der Thread wieder genau die Sperren vom Eintritt hält“). Ursache: `cres-compiler/interp/src/compiler/interp/VmExec.cres:2136–2143`: Der Befehl `LEAVE` ruft `lockCheck` immer, auch wenn er nur den Rumpf eines `try`, `catch` oder `finally` beendet (`protect`, `VmExec.cres:3243–3338`, führt diese Abschnitte mit `exec` im selben Rahmen aus; `VmLower.cres:1010, 1056, 1082, 3230, 3249, 3254`). Verglichen wird dann mit dem Stand beim Eintritt in die Methode, die Sperren einer umgebenden Schleife oder `ref`-Variablen gelten als zu viel.
- Programm:
```
class H { public: i64[] v = [1, 2, 3]; }
i32 main(string[] args) {
    shared H h = new H();
    ref i64[] r = h.v;
    try { print(r.length.toString()); } catch (Exception e) { print("e"); }
    return 0;
}
```
- Erwartet: `3`, Exit 0, auch im Prüfmodus.
- Beobachtet: cresc, cresi (debug/release) richtig; `cresi run --check-access` bzw. `--check-invariants`: `Internal error (access checking): a call ends with 1 lock(s) more than it started with`, Exit 3. Betroffen ist jeder `try` (auch ohne `finally`, auch `finally` allein, `return`/`break`/`continue` daraus) unter `for` über ein geteiltes Objekt, `ref`/`ref mut` in ein geteiltes Objekt. Ohne `shared` und bei Sperren des Aufrufers keine Meldung.
- Vorschlag: in `LEAVE` nur prüfen, wenn der Rahmen wirklich endet (Zustand aus dem obersten `exec` des Rahmens), oder `protect` merkt sich den Stand beim Eintritt in den Abschnitt.
- Weitere Programme (gelaufen in debug und release, Ausgaben in Kurzform):
  - `try` in einer `for`-Schleife über ein geteiltes Objekt. cresi ohne Prüfung, cresc und nativ richtig; mit `--check-access` Exit 3 wie oben.
```
class H { public: i64[] v = [1, 2, 3]; }
i32 main(string[] args) {
    shared H h = new H();
    for (i64 x : h.v) {
        try { print(x.toString()); } catch (Exception e) { print("e"); }
    }
    return 0;
}
```

<a id="pb-165"></a>
#### PB-165 cresi `--check-invariants`: falscher Alarm I-1 bei `ref mut` auf ein Tupel mit eigenem Teil

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Ein geliehenes Tupel im Register gilt für die Invariantenprüfung nicht als Besitzer (T-4.5). Test: Kapitel 5, Laufzeit `l177`.
- Schwere: **mittel** · Betrifft: cresi
- Art: Implementierungsfehler (Werkzeug, T-4.5; nur Prüfmodus von cresi)
- Regel/Stelle: T-4.5 (`Cres Tools.de.md:128`), R-5.17, R-4.49; Ursache: `VmLower.cres:1763–1900` (`borrowPlace`) liest das Tupel mit `PLACEGET`/`TUPGET` in ein Register und schreibt es am Blockende zurück; dazwischen steht der eigene Teil zweimal (Register und Platz). `Natives.cres:2397 ff.` (`Invariants::check`) zählt beide als `own`.
- Programm:
```
class P { public: i64 n; constructor(i64 n) { this.n = n; } }
i32 main(string[] args) {
    (P, i64)[] zz = [(new P(5), 1)];
    ref mut (P, i64) w = mut zz[0];
    i64 x = 10;
    print((x + w.0.n).toString());
    return 0;
}
```
- Erwartet: `15`, Exit 0
- Beobachtet: cresc, cresi ohne Prüfmodus und nativ `15`; `cresi run --check-invariants` „Internal error (invariant checking): I-1: P has 2 own references and 0 shared references“, Exit 3. Wird `w.0` ersetzt, bevor geprüft wird, bleibt der Alarm aus. Werte, Freigaben und Rückschreiben selbst stimmen (geprüft mit Destruktoren, `return`, Exception, Lambda, Feld, `mut`-Parameter, `for (mut …)`).

<a id="pb-166"></a>
#### PB-166 `crescc test --interp` prüft die Invarianten nicht

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** `crescc test --interp` gibt `--check-invariants` weiter; T-4.1 sagt es in beiden Sprachen. Bei Programmen mit `cres.sync` entfällt die Prüfung wie bisher (T-4.5).
- Schwere: **mittel** · Betrifft: crescc
- Art: Widerspruch
- Regel/Stelle: Kapitel 14, Zeile 94 („einschließlich der Invariantenprüfung“), `README.md:273` („The interpreter run also checks ownership invariants“) gegen `ConformanceTest.cres:747-752` (`run [--release] PFAD --`).
- Beobachtet: Befehlszeile des Kindes während eines Laufs: `cresi.exe run …/l01_sleep.cres --`, ohne `--check-invariants`. Nur `cresc test` prüft (`conftest.rs:312`). Die CI setzt für diesen Lauf nur `CRES_CHECK_ACCESS=1`, und nur unter Linux (`ci.yml:190`). Für `cresi` prüft die Invarianten der Laufzeittests nur `compare_c.py --interp --check-invariants`, wenn man es von Hand startet (die CI ruft es ohne den Schalter auf, `ci.yml:81`); `fuzz_lang.py:3561-3563` prüft sie an Zufallsprogrammen.
- Vorschlag/Frage: `--check-invariants` in `runArgs` aufnehmen (und für Programme mit `cres.sync` wie T-4.5 übergehen) oder die beiden Texte ändern.

<a id="pb-167"></a>
#### PB-167 cresi behält für jeden beendeten Thread rund 3,6 KB bis zum Ende des Programms

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Ein beendeter Thread meldet sich ab, und der nächste Start räumt ihn weg; der Speicher bleibt bei 500 bis 32 000 nacheinander gestarteten Threads zwischen 61 und 71 MB (vorher 60 MB bei 500 und 108 MB bei 16 000). Test: Kapitel 16, Laufzeit `l68` (Ablauf), dazu eine Messung in `.github/scripts/check.py stack`.
- Schwere: **niedrig** · Betrifft: cresi
- Art: Implementierungsfehler (nur cresi)
- Regel/Stelle: keine Regel verletzt (R-12.10 regelt nur den Speichermangel selbst). Ursache (gelesen): `cres-compiler/interp/src/compiler/interp/Sync.cres:726` (`launch` legt das Handle jedes Threads des Wirts in `World.hostThreads` ab); geleert wird die Liste erst in `shutdown` (`Sync.cres:1039`).
- Programm (Argument: Zahl der Threads `n`):
```
using cres.sync.Thread;
using cres.sync.Task;

i32 main(string[] args) {
    i64 n = i64::parse(args[0]);
    i64 h = 0;
    for (i64 i = 0; i < n; i++) {
        Task<i64> t = Thread::spawn(own () => i + 1);
        h += t.join();
    }
    print(h.toString());
    return 0;
}
```
- Erwartet: Speicherbedarf unabhängig von `n`, weil nie mehr als ein Thread lebt.
- Beobachtet: höchster Speicherbedarf (Commit) von cresi bei `n` = 500 / 2000 / 4000 / 8000: 63,0 / 68,7 / 78,2 / 90,2 MB. Ebenso `ThreadPool.submit` mit `join`, `Thread::scope` und Threads, die mit einer Exception enden (je 1000 → 8000 Threads: 66 → 90 bis 94 MB). `Mutex.lock` und Kanäle ohne Threads bleiben bei 61 MB. Nativ gleichbleibend 3 MB (1000 und 8000 Threads), cresc 13 MB (1000 und 4000 Threads). Betriebssystem-Handles sammeln sich nicht an (90 nach 1000 und nach 4000 Threads).
- Vorschlag: beendete Threads beim nächsten `launch` aus der Liste nehmen.

<a id="pb-168"></a>
#### PB-168 cresi: Freigabe einer langen Kette von Objekten mit Destruktor läuft in einen Stacküberlauf

- **Stand 24.12.2026: behoben, eingecheckt als ea5d771f.** Ab 64 verschachtelten Freigaben arbeitet `cresi` die übrigen Objekte aus einer Liste ab, in derselben Reihenfolge wie vorher, auch bei Destruktoren, geteilten Zellen, Vektoren und Tupeln (R-12.10, V-7). Tests: Kapitel 12, Laufzeit `l45`; eine Million Objekte mit Destruktor prüft `check.py stack`.
- Schwere: **niedrig** · Betrifft: cresi
- Art: Laufzeitfehler (cresi)
- Regel/Stelle: R-12.10
- Programm:
```
class N { public: N? next; constructor(own N? n) { next = n; } destructor() { } }
i32 main(string[] args) {
    N? h = null; for (i32 i = 0; i < 1000000; i++) { h = new N(h); }
    h = null; print("ok"); return 0;
}
```
- Erwartet: `ok`.
- Beobachtet: cresc und nativ richtig; cresi `StackOverflowError`. Ohne Destruktor geht es auch in cresi.
- Dazu (niedriger, weil erst bei mehr Gliedern): Eine Kette über geteilte Zellen läuft auch ohne Destruktor rekursiv (`dropValue` → `destruct`, `ByteRuntime.cres:626–700`):
```
class S { public: shared (S?, i64)? next = null; }
i32 main(string[] args) {
    S? h = null;
    for (i64 i = 0; i < 600000; i++) { S s = new S(); shared (S?, i64) t = (h, i); s.next = t; h = s; }
    print("a");
    return 0;
}
```
  cresi gibt `a` aus und endet dann mit `StackOverflowError`; 400.000 Glieder gehen noch, dieselbe Kette über ein gewöhnliches Feld geht mit 800.000.

## Teil E – Gegenprobe `cresc`

Fehler, die nur `cresc` hat. Sie schwächen die Gegenprobe, betreffen aber keine übersetzten Programme.

<a id="pb-169"></a>
#### PB-169 cresc: `cast<i64>(2^63)` und `cast<ui64>(2^64)` ergeben auch im Release den falschen Rand

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** `cast<i64>` und `cast<ui64>` von Gleitkomma verglichen mit `<= MAX`, das als f64 schon 2^63 bzw. 2^64 ist. Jetzt gilt die Obergrenze ausschließlich (R-4.10). Tests l47, l48 (Kapitel 12); die Nachbarwerte knapp darunter bleiben gültig.
- Schwere: **mittel** · Betrifft: cresc
- Art: Implementierungsfehler (nur cresc)
- Regel/Stelle: R-4.10 (Release: Sättigung auf den größten Wert; Debug: Programmfehler); Ursache: `cresc/crates/cres-interp/src/lib.rs:3978–3986`: `x.trunc() > hi as f64` – `hi as f64` rundet `i64::MAX` auf 2^63 und `ui64::MAX` auf 2^64, der Vergleich ist für genau diese Werte falsch, danach schneidet `make_int` ab.
- Programm:
```
i32 main(string[] args) { f64 x = 18446744073709551616.0; print(cast<ui64>(x).toString()); return 0; }
```
```
i32 main(string[] args) { f64 y = 9223372036854775808.0; print(cast<i64>(y).toString()); return 0; }
```
- Erwartet: Debug CastError; Release `18446744073709551615` bzw. `9223372036854775807`
- Beobachtet: cresc debug und release `0` bzw. `-9223372036854775808` (auch aus `f32`); cresi und nativ sind richtig (debug `CastError`, release gesättigt).

<a id="pb-170"></a>
#### PB-170 cresc (Debug-Bau) stürzt ab, sobald eine Datei mehr als 4095 erzeugte Knoten für Ketten enthält

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Die Nummer erzeugter Stellen läuft nicht mehr in die Zeile: Spalten haben 64 Bit (`SPAN_SYNTH`), die Nummer steht darüber. Test l245 (90 Ketten in einer Methode).
- Schwere: **mittel** · Betrifft: cresc
- Art: Implementierungsfehler (nur cresc)
- Regel/Stelle: `cresc/crates/cres-syntax/src/desugar.rs:3767` (ebenso 2575 und 3801): `SPAN_SYNTH * (self.synth % 0xFFFF + 1)` mit `SPAN_SYNTH = 1 << 20` (`lexer.rs:14`). Ab Nummer 4096 passt das Produkt nicht in `u32`; gemeint war offenbar `% 0xFFF`.
- Programm: (die markierte Zeile im Programm wirklich 80-mal hinschreiben; mit 60 Wiederholungen läuft es, mit 70 stürzt cresc ab)
```
i32 main(string[] args) {
    i64[] v = [1, 2, 3];
    i64 s = 0;
    s = (s + v.seq().map((i64 x) => x + 1).sum()) % 1000;   // diese Zeile 80-mal hintereinander
    print(s.toString());
    return 0;
}
```
- Erwartet: `cresc check` und `cresc run` nehmen das Programm an.
- Beobachtet: `cresc check`: `thread '<unnamed>' panicked at crates\cres-syntax\src\desugar.rs:3767:55: attempt to multiply with overflow`, Exit 101 (keine Diagnose). Im Release-Bau von cresc läuft die Zahl um (gleiche Nummern für verschiedene Knoten, hier ohne sichtbare Folge); cresi und nativ sind nicht betroffen.
- Vorschlag/Frage: Bits aufteilen oder `u64`; Test mit einer Datei mit vielen Ketten.

<a id="pb-171"></a>
#### PB-171 cresc: negatives Literal in einer Stufe nach `concat` → Interner Fehler zur Laufzeit

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** `Renum` trägt auch die Zahl unter einem Vorzeichen nach. Test l242.
- Schwere: **mittel** · Betrifft: cresc
- Art: Implementierungsfehler (nur cresc)
- Regel/Stelle: R-13.114; Ursache `cresc/crates/cres-syntax/src/desugar.rs:4073–4083` (`Renum::expr` trägt für die Kopie der Stufen nach `concat` nur `ExprKind::Literal` als Literalstelle ein; ein negatives Zahlliteral hat seine Stelle aber am Knoten der Negation, `parser.rs:1248`, `LiteralContext::NegatedNumber`).
- Programm:
```
i32 main(string[] args) {
    print([3].seq().concat([1].seq()).filter((i32 x) => x > -2).count().toString());
    return 0;
}
```
- Erwartet: `2`
- Beobachtet: cresc (d/r): `Internal interpreter error: index out of bounds: the len is … but the index is 4294967295` (`cres-interp/src/literals.rs:47`), Exit 3. cresi (und nativ) richtig. Ebenso in `map`, `flatMap`, `fold`, im Rumpf von `for (i32 x : a.seq().concat(b.seq())) { … -1 … }`, mit `-1.5` und `-9223372036854775808`; `case -1` ist nicht betroffen.
- Vorschlag/Frage: in `Renum::expr` auch den Negationsknoten nachtragen.

<a id="pb-172"></a>
#### PB-172 cresc: ein `own`-Lambda erfasst eine `ref mut`-Variable als Verweis statt als Wert

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Ein own-Lambda, das einen Namen für einen Ort (ref mut, mut-Parameter, Schleifenvariable) mit kopierbarem Tupel erfasst, kopiert den Wert statt den Ort (R-10.8, R-10.9, R-5.26). Test l22.
- Schwere: **mittel** · Betrifft: cresc
- Art: Fehler in der Gegenprobe (cresc)
- Regel/Stelle: R-10.8, R-10.9. Ursache: `cres-interp/src/lib.rs:4756–4767` (`lambda`): `c.borrow().clone()` kopiert bei einer Variable, die einen Ort hält, den Ort statt des Wertes.
- Programm:
```
i32 main(string[] args) {
    string[] v = ["a" + "b"]; Func<string> g = own () => "leer";
    { ref mut string x = mut v[0]; g = own () => x; }
    v.clear();
    print(g());
    return 0;
}
```
- Erwartet: `ab`.
- Beobachtet: cresi und nativ richtig; cresc bricht mit einer Rust-Panik ab (`index out of bounds`), nach einer Änderung über `x` liefert das Lambda den neuen Wert.

<a id="pb-173"></a>
#### PB-173 cresc: Änderungen an einem Tupel im `Mutex` oder `RwLock` gehen verloren

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Ein Tupel als Zustand von Mutex/RwLock geht als Ort an den mut-Rumpf, in allen Methoden mit mut-Rumpf (R-16.38 bis R-16.43). Test l71. Tupel als `mut T` in generischem Quelltext sind bei PB-120 behoben.
- Schwere: **mittel** · Betrifft: cresc
- Art: Fehler in der Gegenprobe (cresc)
- Regel/Stelle: R-16.10 ff., R-4.49. Ursache in der Umgebung von `cres-interp/src/sync.rs:866–871` (`Mutex.place` liefert für ein Tupel einen Ort) und dem Aufruf des Funktionswerts mit `mut place()`; mit einer eigenen `ref mut T`-Methode ist es richtig.
- Programm:
```
using cres.sync.Mutex;
i32 main(string[] args) {
    Mutex<(i64, i64)> m = Mutex<(i64, i64)>::open((1, 2));
    m.lock((mut (i64, i64) x) => { x.0 += 5; });
    m.lock((mut (i64, i64) x) => { print(x.0.toString()); });
    return 0;
}
```
- Erwartet: `6`.
- Beobachtet: cresi und nativ richtig, cresc `1`. Grundwerte, `string`, Vektoren und Arrays als Zustand sind auch in cresc richtig.

<a id="pb-174"></a>
#### PB-174 cresc: Zwischenwerte im Ausdrucksrumpf eines Lambdas werden erst am Ende der rufenden Anweisung freigegeben

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Zwischenwerte in Lambda-Rümpfen aus einem Ausdruck, im Rumpf eines Threads und in Feldinitialisierern werden an deren Ende freigegeben (R-12.11, V-7). Tests l23, l72, l55. Die Fortschaltung von `for` gehört zu PB-097.
- Schwere: **mittel** · Betrifft: cresc
- Art: Fehler in der Gegenprobe (cresc)
- Regel/Stelle: V-7 (Zwischenwerte einer Anweisung werden an ihrem Ende freigegeben). Ursache: `call_closure` (`cres-interp/src/lib.rs:4861`) wertet `LambdaBody::Expr` mit `eval_store` aus, ohne eine eigene Liste für Zwischenwerte anzulegen; sie landen in der Liste des Rufers.
- Programm:
```
class B { public: i64 n; constructor(i64 n) { this.n = n; } destructor() { print("~" + n.toString()); } }
class U { public: static string sh(B b) { return "b" + b.n.toString(); } static void run(Func<i64, string> f) { print(f(1)); print("nach"); } }
i32 main(string[] args) { U::run((i64 i) => U::sh(new B(i))); return 0; }
```
- Erwartet: `~1`, `b1`, `nach` (wie bei einer Methode und bei einem Blockrumpf `{ return U::sh(new B(i)); }`).
- Beobachtet: cresi und nativ so, cresc `b1`, `~1`, `nach`. Bei zwei Aufrufen in einer Anweisung (`f(3) + zeige(4)`) läuft der Destruktor entsprechend nach `zeige`.

<a id="pb-175"></a>
#### PB-175 cresc: ein Funktionswert, der als Zwischenwert sofort aufgerufen wird, wird nie freigegeben

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Ein Funktionswert, den ein Ausdruck liefert und gleich aufruft, ist ein Zwischenwert und wird samt seinen Erfassungen am Ende der Anweisung freigegeben; ein gelesener Funktionswert gehört weiter seinem Feld und wird beim Ersetzen sofort freigegeben (R-10.15, R-12.11). Tests l24, l25.
- Schwere: **mittel** · Betrifft: cresc
- Art: Fehler in der Gegenprobe (cresc)
- Regel/Stelle: V-7 (Zwischenwerte einer Anweisung werden an ihrem Ende freigegeben), R-10.10. Ursache: `call` (`cres-interp/src/lib.rs:4437–4449`) wertet den Funktionswert mit `eval(callee)` aus und gibt ihn an `call_value`, ohne ihn mit `temp` als Zwischenwert einzutragen; die Destruktoren der erfassten Werte laufen dann nie.
- Programm:
```
class B { public: i64 n; constructor(i64 n) { this.n = n; } destructor() { print("~" + n.toString()); } string show() { return "b" + n.toString(); } }
class U { public:
    static Func<string> mk(i64 n) { B b = new B(n); return own () => b.show(); }
    static Func<string>? opt(i64 n) { return n > 0 ? U::mk(n) : null; }
}
i32 main(string[] args) {
    print(U::mk(1)());
    print((args.length == 0 ? U::mk(2) : U::mk(3))());
    print((U::opt(4) ?? U::mk(5))());
    print("e");
    return 0;
}
```
- Erwartet: `b1`, `~1`, `b2`, `~2`, `b4`, `~4`, `e`.
- Beobachtet: cresi und nativ so; cresc (debug und release) `b1`, `b2`, `b4`, `e`. Ein Element oder Feld eines Zwischenwerts (`[U::mk(6)][0]()`, `new H(U::mk(7)).f()`) gibt cresc richtig frei.

<a id="pb-176"></a>
#### PB-176 cresc: `return x;` mit einem `ref mut`-Namen auf ein lokales Tupel mit `shared`-Teil gibt eine ungezählte Sicht zurück

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Ein Tupel mit geteiltem Teil, über einen Namen für einen Ort gelesen, wird an jeder Stelle kopiert, an der ein Wert entsteht (Zuweisung, push, Tupelelement, Literale, Feld, Argument, ?:, Enumdaten, return; R-5.26). Test l182.
- Schwere: **mittel** · Betrifft: cresc
- Art: Implementierungsfehler (nur die Gegenprobe `cresc`, debug und release; cresi und nativ richtig)
- Regel/Stelle: R-5.26 (ein Tupel aus kopierbaren Teilen wird kopiert, der `shared`-Verweis zählt mit), V-9. Ursache (gelesen, nicht durch Änderung belegt): cresc/crates/cres-interp/src/lib.rs:3269 (`transfer`): `Value::Place(p) => p.read(Value::view)` liefert bei einem `ref mut`-Namen die geliehene Sicht des Tupels; `own_copy`/`promote` fehlt an dieser Stelle. Deklaration, Zuweisung und alle anderen Senken sind richtig (3288 Fälle).
- Programm 1:
```
class P { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class U { public: static (shared P, i64) r() { (shared P, i64) y = (new P("alt"), 1); ref mut (shared P, i64) x = mut y; return x; } }
i32 main(string[] args) { (shared P, i64) d = U::r(); print(d.0.s); return 0; }
```
- Programm 2 (Element eines lokalen Vektors):
```
class P { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class U { public: static (shared P, i64) r() { (shared P, i64)[] v = [(new P("alt"), 1)]; ref mut (shared P, i64) x = mut v[0]; return x; } }
i32 main(string[] args) { (shared P, i64) d = U::r(); print(d.0.s); return 0; }
```
- Programm 3 (Schleifenvariable mit `mut`):
```
class P { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class U { public: static (shared P, i64) r() { (shared P, i64)[] v = [(new P("alt"), 1)]; for (mut (shared P, i64) x : mut v) { return x; } return (new P("neu"), 2); } }
i32 main(string[] args) { (shared P, i64) d = U::r(); print(d.0.s); return 0; }
```
- Erwartet: `alt`, `~alt` (cresi in allen Modi und nativ). Beobachtet: cresc gibt zuerst `~alt` und dann eine leere Zeile aus, ohne Meldung: Das Objekt ist beim Verlassen der Methode freigegeben. Mit `return d.0.s;` in einer Methode kommt stattdessen `InternalError: s ist nicht verfügbar`. Ebenso in einem own-Lambda. Richtig sind `ref` statt `ref mut`, ein Tupel mit `string`, `return y;` ohne Alias und der Umweg `(shared P, i64) z = x; return z;`.

<a id="pb-177"></a>
#### PB-177 `cresc`: ein `own`-Lambda mit Erfassung, das direkt aufgerufen wird, endet mit `InternalError`

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Ein sofort aufgerufenes Lambda bekommt seine Erfassungen und seinen Funktionstyp vermerkt; das Ergebnis wird in den Rückgabetyp umgewandelt (R-10.2, R-10.3, R-10.8). Tests l26, l27.
- Schwere: **mittel** · Betrifft: cresc
- Art: Implementierungsfehler (nur `cresc`, debug und release)
- Regel/Stelle: R-10.2 („Als Operand oder für einen direkten Aufruf wird es geklammert: `((i32 a) => a)(3)`“), R-10.8 (Erfassung per Wert). Ursache: `cresc/crates/cres-sema/src/body.rs`:4204–4219 prüft das direkt aufgerufene Lambda über `lambda_body`, ohne wie der allgemeine Weg (3118–3129) `record_captures` aufzurufen; der Interpreter (`cres-interp/src/lib.rs`:4739) findet dann keine Erfassungen.
- Programm:
```
i32 main(string[] args) {
    i32 k = 5;
    i32 x = (own (i32 a) => a + k)(1);
    print(x.toString());
    return 0;
}
```
- Erwartet: `6` (cresi, nativ).
- Beobachtet: `cresc run`: `InternalError: k ist unbekannt`, Exit-Code 2; ebenso mit Blockrumpf, als Anweisung, mit Text, Objekt, `shared` und geschachtelt. Ohne Erfassung, ohne `own` und über eine Variable, einen Vektor oder ein Ergebnis ist es richtig.

<a id="pb-178"></a>
#### PB-178 `lastIndexOf(part, start)` übersieht in cresc überlappende Vorkommen

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** `lastIndexOf(part, start)` sucht bis start + Länge von part, also auch Vorkommen, die über start hinausreichen (R-13.98). Test l255.
- Schwere: **mittel** · Betrifft: cresc
- Art: Implementierungsfehler (cresc)
- Regel/Stelle: R-13.98 („Das letzte Vorkommen, das bei oder vor `start` beginnt“); Ursache `cresc/crates/cres-interp/src/lib.rs` ~4997 (`rmatch_indices` liefert nur nicht überlappende Treffer von hinten).
- Programm:
```
i32 main(string[] args) {
    i64? a = "aaa".lastIndexOf("aa", 0);
    i64? b = "ababa".lastIndexOf("aba", 1);
    print((a == null ? "null" : a.toString()) + " " + (b == null ? "null" : b.toString()));
    return 0;
}
```
- Erwartet: `0 0` (an Stelle 0 beginnt je ein Vorkommen)
- Beobachtet: cresc (d/r) `null null`; cresi und nativ (d/r) `0 0`.
- Vorschlag/Frage: in cresc bis `start + part.length` abschneiden und `rfind` nehmen.

<a id="pb-179"></a>
#### PB-179 Ganzzahlliteral über dem Bereich von `ui64` ohne Kontext: `cresc` nimmt an und rechnet mit einem falschen Wert, `crescc` meldet R-4.7

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Ein Ganzzahlliteral ohne Kontext, das auch in i64 nicht passt, ist in beiden Prüfern ein Fehler nach R-4.7 mit Wert und Typ (Regeltext ergänzt), auch in `$"{…}"`, vor `.toString()`, als Element, Konstante, Operand und unter `cast`; mit Kontext gilt der Zieltyp, im Gleitkommakontext jede Länge. Literale zwischen i64 und ui64 ergaben vorher still negative Zahlen, in allen drei Umsetzungen. Eine Überladung, in deren Parameter das Literal nicht passt, scheidet aus (R-7.17). Tests n114 bis n117, l64 (Kapitel 4), n164 (Kapitel 7). 302 erzeugte Fälle: vorher 120 verschieden, jetzt keiner. Ein Literal als Länge eines Arrays über i64 ist PB-282.
- Schwere: **mittel** · Betrifft: cresc
- Art: Implementierungsfehler (`cresc`), Umsetzungen verschieden (ergänzt den bekannten Befund I4)
- Regel/Stelle: R-4.7: „Ohne Kontext ist ein Ganzzahlliteral `i32`, bei zu großem Wert `i64`“ – für Werte über `i64` sagt die Regel nichts (Lücke), stiller Überlauf ist aber sicher falsch.
- Programm:
```
i32 main(string[] args) { var a = 99999999999999999999999; print(a.toString()); return 0; }
```
- Erwartet: Fehler nach R-4.7.
- Beobachtet: `cresc check`: in Ordnung, `cresc run` gibt `200376420520689663` aus; `crescc`: „[R-4.7] Invalid literal“. Dasselbe bei `99…9 + 1`, `cast<i32>(99…9)`, `cast<f64>(18446744073709551616)`, `$"{99…9}"` und `var x = -99…9;`. Wo beide ablehnen, unterscheiden sich die Texte („… is outside the range of i64“ gegen „Invalid literal“).
- Vorschlag: Regel um „passt der Wert auch nicht in `i64`, ist das ein Fehler“ ergänzen und in `cresc` prüfen.
- Dazu die Werte zwischen `i64` und `ui64`: `var a = 18446744073709551615; print(a.toString());` gibt in allen Umsetzungen `-1` aus, `9223372036854775808` ergibt `-9223372036854775808`, auch in `$"{…}"` und vor `.toString()`. Kein Prüfer meldet etwas.

<a id="pb-180"></a>
#### PB-180 cresc: Schreiben zwei Threads an dieselbe Verbindung, liefert `write` grundlos `false`, und Daten fehlen

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Schreibt ein anderer Thread gerade an dieselbe Verbindung, wartet `write` (Abbruchstelle, R-13.79), statt false zu liefern; über TLS wird erst verschlüsselt, wenn der Thread an der Reihe ist (R-13.75, R-13.84). Tests l256, l257.
- Schwere: **mittel** · Betrifft: cresc
- Art: Implementierungsfehler (cresc)
- Regel/Stelle: R-13.75 (`false` nur, wenn die Schreibrichtung beendet ist oder die Gegenseite geschlossen hat), R-13.70 („intern synchronisiert“); Ursache `net.rs`, `conn_write`
  (`c.write.take()` ist `None`, solange ein anderer Thread schreibt, und wird wie eine geschlossene Verbindung behandelt)
- Programm: zwei Threads eines Bereichs schreiben an denselben `TcpStream`, die Gegenseite zählt.
```cres
using cres.sync.Thread;
using cres.sync.Scope;
using cres.sync.AtomicI64;
using cres.net.TcpListener;
using cres.net.TcpStream;
class W {
public:
    static void work(TcpStream c, AtomicI64 lost) {
        for (i64 i = 0; i < 5000; i++) {
            if (!c.writeLine((100000 + i).toString())) { discard lost.add(1); }
        }
    }
}
i32 main(string[] args) {
    TcpListener l = TcpListener::bind("127.0.0.1", 0);
    i32 port = l.localAddress().port();
    AtomicI64 lost = AtomicI64::open(0);
    AtomicI64 n = AtomicI64::open(0);
    Thread::scope((mut Scope s) => {
        s.spawn(() => {
            TcpStream a = l.accept();
            while (true) {
                string? x = a.readLine();
                if (x == null) { break; }
                if (x.length == 6) { discard n.add(1); }
            }
        });
        TcpStream c = TcpStream::connect("127.0.0.1", port);
        Thread::scope((mut Scope t) => {
            t.spawn(() => { W::work(c, lost); });
            t.spawn(() => { W::work(c, lost); });
        });
    });
    print("abgewiesen: " + (lost.load() > 0).toString() + ", angekommen: " + n.load().toString());
    return 0;
}
```
- Erwartet: `abgewiesen: false, angekommen: 10000`
- Beobachtet: cresi und nativ wie erwartet. cresc debug `abgewiesen: true, angekommen: 2343`, release `… 695`. Wer `false` als „Gegenseite weg“ liest (so steht es in der Regel), bricht ab.
- Über TLS zerstört es die Verbindung: Schreiben zwei Threads je drei Zeilen an denselben `TcpStream` aus `Tls::connect`, verwirft cresc bereits verschlüsselte Datensätze; der Empfänger bekommt eine Zeile und dann
  `TlsException … nicht entschlüsselt`. cresi und nativ liefern alle Zeilen (dort gibt es eine Schreibsperre, `wmu`, `cres_rt.c:11651`).

<a id="pb-181"></a>
#### PB-181 cresc: Schreiben zwei Threads an denselben `ProcessWriter`, liefert `write` grundlos `false`, und Daten fehlen

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Dasselbe für `ProcessWriter` (R-13.65). Test l258. Dabei gefunden und behoben: Nativ (und damit in `cresi`) gerieten unter Linux Texte ineinander, die nicht auf einmal in die Pipe passten, wenn zwei Threads zugleich an denselben Prozess schrieben; jetzt wartet der zweite Aufruf wie bei einer Verbindung. Regeltexte R-13.65 und R-13.75 sagen, dass jeder Aufruf zusammenbleibt. Test l260 (unter Linux vorher 134 zerrissene Zeilen, jetzt keine).
- Schwere: **mittel** · Betrifft: cresc
- Art: Implementierungsfehler (cresc); gleiches Muster wie PB-180, andere Stelle
- Regel/Stelle: R-13.65, Cres Standard Library.de.md:1012 (`false` nur, wenn der Prozess seine Eingabe geschlossen oder geendet hat), :1006 („innen synchronisiert wie die Enden eines Kanals“);
  Ursache `cresc/crates/cres-interp/src/child.rs:184` (`let Some(mut pipe) = slot.take() else { return Ok(Value::Bool(false)) }`)
- Programm:
```cres
using cres.process.Process;
using cres.process.Child;
using cres.process.ProcessWriter;
using cres.process.ProcessReader;
using cres.sync.Thread;
using cres.sync.Scope;
using cres.sync.AtomicI64;
i32 main(string[] args) {
    Child c = Process::start("sort", [], null);
    ProcessWriter? w0 = c.takeInput();
    ProcessReader? r0 = c.takeOutput();
    if (w0 == null || r0 == null) { return 1; }
    AtomicI64 bad = AtomicI64::open(0);
    {
        ProcessWriter w = take(w0);
        Thread::scope((mut Scope s) => {
            s.spawn(() => { for (i32 i = 0; i < 3000; i++) { if (!w.writeLine("a" + i.toString())) { discard bad.add(1); } } });
            s.spawn(() => { for (i32 i = 0; i < 3000; i++) { if (!w.writeLine("b" + i.toString())) { discard bad.add(1); } } });
        });
    }
    i32 a = 0; i32 b = 0; i32 o = 0;
    ProcessReader r = take(r0);
    string? l = r.readLine();
    while (l != null) { if (l.startsWith("a") && l.length <= 5) { a++; } else if (l.startsWith("b") && l.length <= 5) { b++; } else { o++; } l = r.readLine(); }
    print("abgewiesen " + bad.load().toString() + ", a " + a.toString() + ", b " + b.toString() + ", andere " + o.toString());
    return 0;
}
```
- Erwartet: `abgewiesen 0, a 3000, b 3000, andere 0` (cresi, nativ)
- Beobachtet: cresc debug und release verwerfen Zeilen, zum Beispiel `abgewiesen 5542, a 333, b 125` oder `abgewiesen 3407, a 1471, b 1122`. `slot.take()` in `child.rs:216` (Lesen), `net.rs:202, 349, 400, 444` folgt demselben Muster (PB-240 bis PB-241).

<a id="pb-182"></a>
#### PB-182 cresc: Verbinden zu `127.0.0.1` oder `::1` scheitert, wenn es der erste Netzaufruf des Programms ist

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** `loopback.rs` startet Winsock selbst. Rust-Test `loopback::tests::first_network_call_of_the_process` (scheitert ohne die Änderung mit 10093); ein Konformitätstest kann es nicht zeigen, weil `cresc test` alle Tests in einem Prozess ausführt.
- Schwere: **mittel** · Betrifft: cresc
- Art: Implementierungsfehler (cresc unter Windows)
- Regel/Stelle: R-13.72; Ursache `cresc/crates/cres-interp/src/loopback.rs`, `win::connect` (Kommentar „std hat Winsock beim Auflösen der Adresse schon gestartet“): Für eine Adresse als Text löst `to_socket_addrs` nichts auf
  und ruft `WSAStartup` nicht, der eigene Aufruf von `WSASocketW` scheitert mit 10093
- Programm (Argument: Port eines fremden Servers; sonst kein Netzaufruf davor):
```cres
using cres.net.TcpStream; using cres.net.NetException;
i32 main(string[] args) {
    try { TcpStream s = TcpStream::connect("127.0.0.1", i32::parse(args[0])); print(s.readLine() ?? "null"); } catch (NetException e) { print("NetException " + e.message); }
    return 0;
}
```
```python
import socket
s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(); print(s.getsockname()[1])
c = s.accept()[0]; c.sendall(b"hallo\n"); c.close()
```
- Erwartet: die Zeile des Servers
- Beobachtet: cresi und nativ `hallo`; cresc `NetException 127.0.0.1:PORT: … WSAStartup nicht aufgerufen … (os error 10093)`, ebenso `connectWithin`, `::1` und `Tls::connect("127.0.0.1", …)`. Mit `localhost` oder nach
  einem `TcpListener::bind` geht es; alle Tests öffnen zuerst einen Listener und bemerken es deshalb nicht.

<a id="pb-183"></a>
#### PB-183 `print` meldet Schreibfehler nicht: Ausgabe geht still verloren, Exit-Code 0; `cresc` bricht dagegen mit einem internen Fehler ab

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Lässt sich die Standardausgabe nicht schreiben, ist das bei `print` und `Console::write` der Programmfehler `OutputError` mit Exit-Code 2, einmal und spätestens am Ende des Programms; die Destruktoren laufen. Bei einer geschlossenen Pipe endet das Programm ebenso, aber ohne Meldung, auf jedem System gleich. Was beim Aufräumen nach einem anderen Programmfehler nicht zu schreiben ist, geht verloren. Fehlende Ströme sind kein Fehler; unter Linux schrieb `print` dann in die erste geöffnete Datei (behoben). Regeltexte R-9.2, R-12.9, R-13.21. Kein Konformitätstest möglich; `system_check.py` (in `check.py cli` und `native`) prüft es mit einer geschlossenen Pipe, `/dev/full` und ohne Ströme.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke; Umsetzungen verschieden
- Regel/Stelle: R-13.21 sagt nichts über Schreibfehler (R-13.136 nur über Geschlossenes); R-12.4. Ursache: `cres-compiler/runtime/cres_rt.c:3435–3441` (`rt_print` prüft `fwrite` nicht), `cres_rt.c:11964–11968` und `12063` (`fflush(stdout)` am Ende ohne Prüfung); cresc `cresc/crates/cres-interp/src/console.rs:114` (Panic).
- Programm: 100 000 Zeilen mit `print` nach `/dev/full` bzw. in eine Pipe, deren Leser schließt.
- Beobachtet: nativ unter Linux `> /dev/full` Exit-Code 0, nichts geschrieben, keine Meldung; Pipe unter Linux: Ende durch `SIGPIPE` (141); unter Windows laufen nativ und cresi weiter bis zum Ende (Exit-Code des Programms), cresc endet mit `could not write to stdout … Internal interpreter error`, Exit-Code 3. Hat das Programm vorher einen Prozess oder eine Verbindung benutzt, ist `SIGPIPE` abgeschaltet (`cres_rt.c:10566, 10987`), und eine Schleife mit `print` in eine geschlossene Pipe (`programm | head -1`) läuft auch unter Linux weiter: Dieselbe Schleife endet ohne Prozess sofort mit 141, nach einem `Process::start` musste es nach 8 s abgebrochen werden.
- Vorschlag/Frage: In R-13.21 festlegen (zum Beispiel: Ein Schreibfehler auf der Standardausgabe beendet das Programm mit einer Meldung und Exit-Code 2; eine geschlossene Pipe beendet es still).
- Dazu: cresi und nativ laufen bei einer geschlossenen Pipe unter Windows bis zum Ende weiter und liefern den Exit-Code von `main`; auch eine volle Platte bei `programm > datei` bemerkt niemand. `Console::output().writeBytes(…)` wirft dagegen in allen drei Umsetzungen richtig `IOException [stdout]`.
- In cresc laufen beim Abbruch auch die Destruktoren der lebenden Variablen nicht.

<a id="pb-184"></a>
#### PB-184 cresc: `Console::read` mit großer Zahl bricht ab, bevor gelesen wird

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** `Console::read(count)` legt nicht mehr count Bytes vorab an (R-13.21). Test l259.
- Schwere: **niedrig** · Betrifft: cresc
- Art: Implementierungsfehler (cresc)
- Regel/Stelle: R-13.21, Cres Standard Library.de.md:295 („liest genau `count` Bytes, weniger nur am Ende der Eingabe“); Ursache `cresc/crates/cres-interp/src/console.rs` (Puffer der Größe `count` wird vorab angelegt)
- Programm: `print("[" + Console::read(9223372036854775807) + "]");` mit leerer Eingabe
- Erwartet: `[]` (cresi, nativ). Beobachtet: cresc `memory allocation of 9223372036854775807 bytes failed`, Exit-Code 3221226505

<a id="pb-185"></a>
#### PB-185 `cresc` zählt Spalten nur bis 1 048 575

- **Stand 24.12.2026: behoben, eingecheckt als 04215320.** Eine Spalte hat 64 Bit; die laufende Nummer erzeugter Stellen steht in der oberen Hälfte und wiederholt sich nicht mehr. Rust-Test `lexer::tests::weite_spalten`; sechs erzeugte Programme mit Fehlern hinter Spalte 1 048 576 (auch in Platzhaltern und Ketten) melden beide Prüfer an derselben Stelle.
- Schwere: **niedrig** · Betrifft: cresc
- Art: Implementierungsfehler (nur `cresc`)
- Regel/Stelle: `cresc/crates/cres-syntax/src/lexer.rs`:14–25 (`SPAN_SYNTH = 1 << 20`, Ausgabe `col % SPAN_SYNTH`)
- Programm: von Python erzeugt: `open("c.cres","w",newline="\n").write("i32 main(string[] args) {" + " "*1048595 + "x; return 0; }\n")`
- Erwartet: Spalte 1 048 620 wie in `crescc`.
- Beobachtet: Fehler in Spalte 1 048 620 einer Zeile: `cresc` nennt Spalte 44, `crescc` die richtige. Nur bei erzeugtem Quelltext mit Zeilen über 1 MB.

## Teil F – Standardbibliothek

### F1 Zahlen und Text

<a id="pb-186"></a>
#### PB-186 `f64`/`f32.toString()` ist an Zweierpotenzen nicht die kürzeste Darstellung; Umsetzungen verschieden

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** Nativ und in `cresi` sucht `toString` den kürzesten Text jetzt mit ganzen Zahlen beliebiger Länge; unter gleich langen nimmt es den näheren, unter gleich nahen den mit gerader letzter Ziffer. `cresc` nimmt bei gleich nahen ebenfalls die gerade Ziffer (Rust rundet dort auf). R-13.11 legt den Text eindeutig fest. Test: Kapitel 13, Laufzeit `l261`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (cresi, nativ) + Lücke (Gleichstand)
- Regel/Stelle: R-13.11, Tabelle Zeile 140 („bei Gleitkomma die kürzeste, die beim Einlesen genau `n` ergibt“); Ursache `cres-compiler/runtime/cres_rt.c:1374` (`shortest`): Es wird nur der zu `x` nächste Wert mit p Ziffern (`%.*e`) probiert. An Zweierpotenzen ist das Rundungsintervall nach unten halb so breit; dort gibt es kürzere Texte, die nicht der p-stellig gerundete Wert sind.
- Programm:
```
i32 main(string[] args) {
    f64 x = 1.0 / 16777216.0;   // 2^-24
    print(x.toString());
    return 0;
}
```
- Erwartet: `0.00000005960464477539063` (16 Ziffern, liest sich als genau 2^-24 ein)
- Beobachtet: cresc (d/r) `0.00000005960464477539063`; cresi (d/r/chk) und nativ (d/r) `0.000000059604644775390625` (17 Ziffern). Betroffen sind 44 der Zweierpotenzen von f64, u. a. 2^-24, 2^-44, 2^89, 2^122. Außerdem f32: 2^-12 ist in cresc `0.00024414063`, in cresi/nativ `0.00024414062` (beide 8 Ziffern, beide lesen sich richtig ein – die Regel sagt nicht, welche von mehreren gleich kurzen gilt).
- Vorschlag/Frage: `shortest` nach dem Fund mit p Ziffern auch den p-1-stelligen Nachbarn (auf- und abgerundet) prüfen (oder Ryu/Grisu); in R-13.11 festlegen: „von mehreren gleich kurzen die nächstgelegene, bei Gleichstand die mit gerader letzter Ziffer“.

<a id="pb-187"></a>
#### PB-187 `f32.toString()` ergibt für einen Wert einen Text, der sich als anderer Wert einliest

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `f32` läuft durch dieselbe Suche mit den Grenzen von `f32`, der Text liest sich immer zum selben Wert. Test: `l261`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (cresi, nativ)
- Regel/Stelle: R-13.11, Tabelle Zeile 140 („die beim Einlesen genau `n` ergibt“), R-4.11 (f32 direkt gerundet); Ursache `cres-compiler/runtime/cres_rt.c:1379` – die Prüfung `(float)strtod(tmp) == (float)x` rundet doppelt (Text → f64 → f32), `f32::parse` rundet direkt.
- Programm:
```
i32 main(string[] args) {
    f32 x = cast<f32>(7.038531308148791e-26);
    string s = x.toString();
    f32 y = f32::parse(s);
    print(s);
    print((x == y).toString());
    return 0;
}
```
- Erwartet: `true` (kürzester richtiger Text `0.000000000000000000000000070385313`)
- Beobachtet: cresc `…070385313` / `true`; cresi (d/r/chk) und nativ (d/r) `0.00000000000000000000000007038531` / `false` (y = 7.0385307e-26).
- Vorschlag/Frage: `strtof` statt `(float)strtod` benutzen.

<a id="pb-188"></a>
#### PB-188 `f64.toString()`: Bei zwei gleich kurzen, gleich nahen Darstellungen wählen cresc und nativ/cresi verschieden

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** Wie PB-186, für `f32`. Test: `l261`.
- Schwere: **mittel** · Betrifft: verschieden
- Art: Umsetzungen verschieden; Regel offen (R-13.11 sagt nur „die kürzeste“)
- Regel/Stelle: wie PB-186; nativ/cresi runden im Gleichstand auf die gerade Ziffer (`snprintf`), cresc (Rust `Display`) nach oben. Der
  Gleichstand ist bei Werten, die aus `f32` geweitet sind, nicht selten (2 von 96 gemischten Rechnungen).
- Programm:
```
i32 main(string[] args) {
    f64 y = 128.100006103515625; print(y.toString());
    f32 z = 0.1; f64 w = cast<f64>(128 + z); print(w.toString());
    return 0;
}
```
- Erwartet: in allen dreien gleich
- Beobachtet: cresc zweimal `128.10000610351563`, nativ und cresi zweimal `128.10000610351562`
- Frage: Welche der beiden Darstellungen gilt? (JavaScript und C: die mit gerader letzter Ziffer)

<a id="pb-189"></a>
#### PB-189 Gleitkommaliteral und `parse` an einer genauen Mitte: unter Windows nicht zur geraden Mantisse gerundet; Literal und `parse` desselben Textes ergeben verschiedene Werte

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `parse`, `tryParse` und Literale runden für `f32` und `f64` genau, zur geraden Mantisse, bei jeder Länge des Texts, nativ ohne `strtod`. Gleitkommaliterale stehen im erzeugten C hexadezimal, der C-Compiler rundet nicht mehr mit. R-13.11 und R-4.7. Test: `l262`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (cresi, nativ unter Windows)
- Regel/Stelle: R-4.7 (Literal rundet), R-13.11 („Gleitkomma-Text wird exakt gerundet eingelesen (IEEE 754, zur nächsten darstellbaren Zahl, direkt in `N`)“), R-4.11 (Gleichstand zur geraden Mantisse). Ursache: `strtof`/`strtod` der UCRT (`cres_rt.c`:4283, 1379) und der Leser von `cl.exe`, dem CGen den Text des Literals unverändert übergibt. Gegen exakte Rechnung vermessen (90 Zweierpotenzen für f32, 200 für f64, je 400 Mitten): falsch gerundet werden genau die Mitten mit 2¹⁵ ≤ x < 2¹⁷ (`f32`) und 2⁴⁴ ≤ x < 2⁴⁶ (`f64`), dort etwa jede zweite.
- Programm:
```
i32 main(string[] args) {
    f32 a = 57055.947265625;                        // Mitte zwischen …9453125 (gerade) und …94921875
    f64 x = 57055.947265625; f32 y = cast<f32>(x);
    f64 d = 35019254905569.603515625; f64 e = f64::parse("35019254905569.603515625");
    print($"{a:.10} {a == y} {d == e}");
    return 0;
}
```
- Erwartet: `57055.9453125000 true true` (cresc)
- Beobachtet: nativ (debug, release) `57055.9492187500 false false`; cresi `57055.9492187500 false true` (dort ist auch das Literal `d` falsch: `…6054687500` statt `…6015625000`).
  gcc 13 mit glibc (WSL) rundet dieselben Texte richtig, als Literal und mit `strtof`/`strtod`: Dasselbe Programm liefert unter Linux andere Werte als unter Windows.
- Dazu: Bei Literalen mit mehr als 768 Ziffern schneiden die Leser ebenso ab, und zwar in cresi (`f32`, `f64`) und nativ für `f32` (`f32 a = 16777217.0…01;` mit 1000 Nullen ergibt `16777216` statt `16777218`), nativ für `f64` stimmt es.
- Vorschlag: Der Prüfer kennt den Wert schon (er prüft den Bereich); CGen und Bytecode sollten den gerundeten Wert bitgenau ablegen (Hex-Gleitkomma oder Bitmuster) statt des Textes. Das beseitigt auch die Grenze bei langen Literalen (PB-136). Für `parse` ein eigener, exakt rundender Leser.
- Dazu lange Texte: `strtod` der UCRT schneidet hinter 768 Ziffern ab. `f64::parse("9007199254740993.0" + 1000 Nullen + "1")` ergibt in cresi und nativ `9007199254740992` statt `9007199254740994`.

<a id="pb-190"></a>
#### PB-190 `Fmt::fixed` und `{x:.n}` liefern still höchstens 300 Nachkommastellen

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `Fmt::fixed` rechnet genau und kennt keine Obergrenze für `digits`; ein negatives `digits` wirft `ArgumentException`. R-13.15. Test: `l263`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (alle drei) / Lücke
- Regel/Stelle: R-13.15 („Gleitkomma mit fester Anzahl Nachkommastellen, korrekt gerundet“), R-13.115 (`.n`: Stellenzahl aus einer bis drei Dezimalziffern, also bis 999); Ursache `cres-compiler/runtime/cres_rt.c` ~8520 (Fmt.fixed kappt bei 300), `cresc/crates/cres-interp/src/stdlib.rs` ~974–991 ebenso.
- Programm:
```
i32 main(string[] args) {
    f64 x = 1.0;
    print($"{x:.999}".length.toString());
    print($"{x:.301}".length.toString());
    return 0;
}
```
- Erwartet: `1001`, `303`
- Beobachtet: überall `302`, `302`. Ebenso `Fmt::fixed(4.9e-324, 1074)` → 302 Zeichen, nur Nullen. `digits < 0` wird still zu 0 (`Fmt::fixed(15.0, -1)` = `15`), beides steht nicht in der Spezifikation.
- Vorschlag/Frage: Grenze streichen (mindestens bis 999) oder in R-13.15/R-13.115 festlegen; negatives `digits` festlegen.

<a id="pb-191"></a>
#### PB-191 `char.toUpper()` liefert bei mehrteiliger Großschreibung deren erstes Zeichen: `'ß'` wird `'S'`

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `toUpper` und `toLower` von `char` nehmen die einfache Abbildung, von `string` die volle. `'ß'.toUpper()` ist damit `ß`. R-13.12. Test: `l264`; `l237` angepasst.
- Schwere: **mittel** · Betrifft: alle
- Art: still falscher Wert / Lücke in R-13.12
- Regel/Stelle: R-13.12 sagt nur „`c.toUpper()`, `c.toLower()`“; V-13.70 und Abschnitt 29 (Zeile 1245) nennen für Zeichen die „einfache Abbildung je Zeichen“ – nach Unicode ist sie für `ß`, `ﬁ`, `ŉ` das Zeichen selbst (so auch Java `Character.toUpperCase`). Ursache: `cresc/crates/cres-interp/src/lib.rs:5070` (`c.to_uppercase().next()`), `cres_rt.c:1360 ff.` („erstes Zeichen von to_uppercase“). Der Plan nennt Zeichen mit abweichender einfacher Abbildung als nicht geprüft (Implementation Plan, Zeile 2484).
- Programm:
```
i32 main(string[] args) {
    char a = 'ß';
    print(a.toUpper().toString() + " " + "straße".toUpper() + " " + "straße".seq().map((char x) => x.toUpper().toString()).join(""));
    return 0;
}
```
- Erwartet: `ß STRASSE STRAßE`
- Beobachtet: alle drei gleich `S STRASSE STRASE` (ebenso `'ﬁ'` → `F`, `'ŉ'` → `ʼ`) – zeichenweise geht ein Buchstabe verloren; `string.toUpper()` benutzt die volle Abbildung und ist richtig.
- Vorschlag/Frage: Zeichen unverändert lassen, wenn die volle Abbildung mehrteilig ist (bzw. die einfache aus UnicodeData nehmen), und dies in R-13.12 nennen; bei `string.toUpper()` die volle Abbildung nennen.

<a id="pb-192"></a>
#### PB-192 `Fmt::fixed`/`{x:.2}`: `inf` statt `Infinity`, Mitten werden zur geraden Ziffer gerundet

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `Fmt::fixed` rundet Mitten zur geraden Ziffer und schreibt `Infinity`, `-Infinity`, `NaN`; `padZero` ebenso. R-13.15. Tests: `l263`, `l265`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke/Uneinheitlichkeit
- Regel/Stelle: R-13.15 („korrekt gerundet“), R-13.115; `toString()` liefert `Infinity` (R-13.11), `Math::round` rundet .5 von null weg (R-13.28)
- Programm:
```
using cres.fmt.Fmt;
i32 main(string[] args) { print(Fmt::fixed(f64::INFINITY, 2) + " " + f64::INFINITY.toString() + " " + Fmt::fixed(0.125, 2) + " " + Fmt::fixed(2.5, 0)); return 0; }
```
- Beobachtet (alle gleich): `inf Infinity 0.12 2`
- Vorschlag/Frage: Rundungsregel für exakte Mitten nennen; `Infinity` überall gleich schreiben (R-13.15 nennt in der Tabelle selbst `inf`).
- Dazu: `f64::tryParse("inf")` ist `null`; was `{x:.2}` schreibt, liest `parse` also nicht wieder ein.

<a id="pb-193"></a>
#### PB-193 `Fmt::padLeft/padRight(s, width, fill)` mit sehr kleiner Breite: OverflowError in debug, endlos in release

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `padLeft` und `padRight` rechnen die Zahl der Füllzeichen nur aus, wenn die Breite größer als die Länge ist. Test: `l265`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Implementierungsfehler (alle drei, Quelltext der Bibliothek)
- Regel/Stelle: R-13.101 (Überladung mit Füllzeichen), V-13.9/R-13.15; `cresc/std/cres/fmt/Fmt.cres:9–10` (`filler(width - s.length, fill)`), R-4.14.
- Programm:
```
using cres.fmt.Fmt;
i32 main(string[] args) {
    print("[" + Fmt::padLeft("abc", i64::MIN + 2, 'x') + "]");
    return 0;
}
```
- Erwartet: `[abc]` (wie `Fmt::padLeft("abc", i64::MIN)` ohne Füllzeichen, das `[abc]` liefert)
- Beobachtet: cresc-d, cresi-d, cresi-chk, nat-d: `OverflowError: Overflow: -9223372036854775809 is outside the range of i64`; cresc-r, cresi-r, nat-r: läuft über auf 2^63-1 Füllzeichen, endlos (Zeitgrenze 60 s, Speicher wächst).
- Vorschlag/Frage: `if (width <= s.length) { return s; }` voranstellen. Nebenbefund: `filler` baut den Text quadratisch auf (`out = out + one`).

<a id="pb-194"></a>
#### PB-194 `Fmt::hex` ist mit einem Literal und mit `ui8`/`ui32` nicht aufrufbar (mehrdeutig)

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `Fmt::hex` hat eine dritte Fassung für `ui32`; `Fmt::hex(255)` ist damit eindeutig. R-13.15. Test: `l265`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke (Schnittstelle)
- Regel/Stelle: R-13.15 (`Fmt::hex(i64 n)`, `Fmt::hex(ui64 n)`) mit R-7.17
- Programm:
```
using cres.fmt.Fmt;
i32 main(string[] args) {
    print(Fmt::hex(255));
    ui32 a = 255;
    print(Fmt::hex(a));
    return 0;
}
```
- Erwartet: `ff` `ff` (der naheliegende Gebrauch)
- Beobachtet: beide Prüfer: `[R-7.17] The call to hex is ambiguous`; `Fmt::hex(-1)` geht.
- Vorschlag/Frage: Überladung `hex(ui32)`/`hex(i32)` ergänzen, bei gleich guten Weitungen `i64` bevorzugen, oder R-13.15 auf `toString(16)` verweisen lassen.

<a id="pb-195"></a>
#### PB-195 `Text::repeat("", n)` durchläuft n Runden statt sofort `""` zu liefern

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `Text::repeat("", n)` liefert sofort den leeren Text. R-13.30. Test: `l265`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Implementierungsfehler (Quelltext der Bibliothek)
- Regel/Stelle: R-13.30, Tabelle („`n = 0` oder ein leerer s ergibt `""`“); `cresc/std/cres/text/Text.cres:35–40`
- Programm:
```
using cres.text.Text;
i32 main(string[] args) {
    print("[" + Text::repeat("", 4000000000000) + "]");
    return 0;
}
```
- Erwartet: `[]` ohne merkliche Laufzeit
- Beobachtet: alle sieben Läufe über der Zeitgrenze von 60 s.
- Vorschlag/Frage: `if (s.length == 0) { return ""; }`.

<a id="pb-196"></a>
#### PB-196 `"abc".substring(-5, 2)`: Meldung nennt nativ einen anderen Bereich

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** Die Meldung zu einem ungültigen Bereich nennt die Grenzen, die im Programm stehen. Test: `l266`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Meldungstext
- Programm:
```
i32 main(string[] args) { print("abc".substring(-5, 2)); return 0; }
```
- Beobachtet: cresc/cresi `IndexError: Range -5..2 …`, nativ `Range -1..2 …`

<a id="pb-197"></a>
#### PB-197 Vorzeichen der Null bei `ceil(-0.5)`, `trunc(-0.3)`, `round(-0.3)`: Ergebnis `0`, nicht `-0`

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `Math::round`, `ceil` und `trunc` behalten bei einem Ergebnis 0 das Vorzeichen. R-13.28. Test: `l267`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke
- Regel/Stelle: R-13.28: „±0 bleibt ±0 (das Vorzeichen von null bleibt erhalten)“ sagt nichts über negative Werte, die auf null gerundet werden; IEEE 754 (roundToIntegral), C, Rust und Java liefern `-0.0`. `Math.cres:17–47` rechnet über `i64`.
- Programm:
```
using cres.math.Math;
i32 main(string[] args) { print(Math::ceil(-0.5).toString() + " " + (1.0 / Math::ceil(-0.5)).toString()); return 0; }
```
- Beobachtet: alle drei Umsetzungen gleich `0`; `1.0 / Math::ceil(-0.5)` ist `Infinity` statt `-Infinity`.

<a id="pb-198"></a>
#### PB-198 `isDigit()` kennt die Ziffern aus Unicode 16 nicht, `isLetter()`/`isUpper()`/`toUpper()` schon; Fassung und Eigenschaften stehen nicht in der Spezifikation

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** Alle drei benutzen Unicode 16.0 für `isDigit`; R-13.12 nennt die Fassung. Die Tabellen von `cresc` kommen aus der Rust-Bibliothek; ein neuerer Rust-Compiler bringt Unicode 17 mit, die CI legt ihn nicht fest. Test: `l264`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Ungenauigkeit / Lücke (alle drei Umsetzungen gleich)
- Regel/Stelle: R-13.12 („nach den Unicode-Eigenschaften“). Ursache: `cres-compiler/runtime/cres_rt.c:1333–1343` (`u_digit0`: von Hand aus Unicode 15.0 übernommen, 68 Läufe = 680 Ziffern), die übrigen Tabellen stammen aus Rust 1.83 (Unicode 16.0, dort 760 Ziffern der Kategorie Nd); cresc hat dieselbe Tabelle (`is_unicode_digit`, `cresc/crates/cres-interp/src/lib.rs:5066`).
- Programm: Zähler über alle Skalarwerte.
- Erwartet: alle Eigenschaften aus derselben Unicode-Fassung.
- Beobachtet: 680 Ziffern (Unicode 15.0), aber 142 759 Buchstaben (Eigenschaft Alphabetic aus Unicode 16.0). Es fehlen die Ziffern von Garay (U+10D40–10D49), Myanmar Extended-C (U+116D0–116E3), Sunuwar (U+11BF0–11BF9), Gurung Khema (U+16130–16139), Kirat Rai (U+16D70–16D79), U+1CCF0–1CCF9 und Ol Onal (U+1E5F1–1E5FA), obwohl die Buchstaben derselben Schriften erkannt werden (`cast<char>(0x10D40).isDigit()` `false`, `cast<char>(0x10D4A).isLetter()` `true`, in allen drei Umsetzungen).
- Vorschlag/Frage: Tabelle nachziehen; in R-13.12 Fassung und Eigenschaften nennen (`isLetter` = Alphabetic, also auch Zeichen aus Nl/Mn, nicht nur Kategorie L; `isDigit` = Nd; `isUpper`/`isLower` = Uppercase/Lowercase; `isWhitespace` = White_Space) und festlegen, dass `char.toUpper()` bei mehrteiligem Ergebnis das **erste** Zeichen liefert (`'ß'.toUpper()` ist `'S'`, `'ﬁ'.toUpper()` ist `'F'`), oder besser das Zeichen selbst.

<a id="pb-199"></a>
#### PB-199 `join` einer Kette hat quadratische Laufzeit, `string::join` nicht

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `join` einer Kette sammelt die Teile und setzt sie einmal zusammen. Test: `l268`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Ungenauigkeit/Laufzeit (Spezifikation nennt keinen Aufwand)
- Regel/Stelle: R-13.112, `join` (:1381); `cres-compiler/front/src/compiler/syntax/Desugar.cres:1622–1633` erzeugt `r = r + sep; r = r + cur;`, ebenso `desugar.rs` (Endoperation `join`). Für `StringBuilder.append` und `Random.shuffle` wurde dasselbe Verhalten als Fehler behandelt (Plan :816, V-13.73).
- Programm:
```
i32 main(string[] args) { print(Seq::range(0, 400000).map((i64 i) => "abcdefghijk").join(",").length.toString()); return 0; }
```
- Erwartet: Aufwand wie `string::join(",", v)` (400 000 Teile sofort fertig)
- Beobachtet: 400 000 Teile zu 11 Zeichen enden in keiner Umsetzung innerhalb von 60 s, auch nativ release nicht; `string::join(",", v)` über dieselben Teile endet überall. Bei 100 000 Teilen nur cresc über 60 s.
- Vorschlag: im erzeugten Code einen `StringBuilder` (oder Teile sammeln und `string::join`) verwenden.

### F2 Sammlungen

<a id="pb-200"></a>
#### PB-200 `Map.remove`/`Set.remove`: wirft `hash()` eines *anderen* Schlüssels, ist der Eintrag verloren und der Index kaputt

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** Der Index wird beim Entfernen nicht mehr neu aufgebaut. Dazu kommt: `hash` läuft je Aufruf genau einmal, und wirft `hash` oder `equals`, bleibt die Sammlung, wie sie war; ein übergebenes eigenes Argument wird freigegeben. Das gilt für alle Methoden von `Map` und `Set`, auch mit Lücken im Index (R-13.17, R-13.18). Tests: `l277`; `l282` lässt `hash` und `equals` an zufälligen Stellen werfen und vergleicht nach jedem Schritt mit einem Modell.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei, jeweils anders) + Lücke (keine Zusage wie R-13.124 für `Map`/`Set`; dass `remove` alle übrigen Schlüssel neu hasht, steht nirgends)
- Regel/Stelle: R-13.17 („entfernt und liefert den Wert“), R-13.18, I-1 (jedes Objekt wird genau einmal freigegeben), Kapitel 9 (Freigabe beim Abwickeln). Ursache: Nach dem Herausnehmen wird der Index neu aufgebaut, und eine Exception daraus überspringt Freigabe/Rückgabe des Eintrags: `cres-compiler/runtime/cres_rt.c:6017–6035` (`coll_remove` → `reindex` 4694), `cresc/crates/cres-interp/src/stdlib.rs` `reindex` (alter Index bleibt mit verschobenen Positionen stehen) und `key_at` (Zugriff außerhalb).
- Programm (Kern):
```
using cres.collections.Map; using cres.collections.Entry;
class Sw { public: bool on = false; }
class K { import Hashable; import Equatable<K>; public: i64 k; shared Sw sw;
  constructor(i64 k, shared Sw sw) { this.k = k; this.sw = sw; } destructor() { print("~k" + k.toString()); }
  i64 hash() { if (sw.on && k == 2) { throw new Exception("hash2"); } return k; } bool equals(K o) { return k == o.k; } }
class V { public: string n; constructor(string n) { this.n = n; } destructor() { print("~" + n); } }
i32 main(string[] args) {
    shared Sw sw = new Sw();
    Map<K, V> m = new Map<K, V>();
    m.put(new K(1, sw), new V("v1")); m.put(new K(2, sw), new V("v2")); m.put(new K(3, sw), new V("v3"));
    K q = new K(1, sw);
    sw.on = true;
    try { V? r = m.remove(q); } catch (Exception e) { print("E " + e.message); }
    sw.on = false;
    K q3 = new K(3, sw);
    print(m.length().toString() + " " + m.contains(q3).toString());
    return 0;
}
```
- Erwartet: entweder bleibt die Map, wie sie war (3 Einträge), oder der Eintrag ist entfernt und freigegeben (`~v1 ~k1`) und der Rest auffindbar (`2 true`).
- Beobachtet: nach der Exception `length() == 2`;
  - cresc (d/r): der nächste Zugriff `contains(q3)` beendet das Programm mit `Internal interpreter error: index out of bounds: the len is 2 but the index is 2` (Exit 3);
  - cresi (d/r): `contains(q3)` ist `false`, obwohl die Iteration den Eintrag 3 zeigt; `~v1`/`~k1` des entfernten Eintrags laufen nie; `cresi --check-invariants`: `Internal error (invariant checking): I-1: Entry has 0 own references and 0 shared references`;
  - nativ (d/r): `contains(q3)` ist `true`, aber Schlüssel und Wert des entfernten Eintrags werden nie freigegeben (Destruktoren laufen nicht, Speicher bleibt).
  - `Set.remove` genauso: das entfernte Element wird in keiner Umsetzung freigegeben, `cresi-chk` meldet I-1.
- Vorschlag/Frage: Hashwerte der Schlüssel im Index mitführen und beim Entfernen nur Positionen verschieben (kein `hash()`-Aufruf auf andere Schlüssel); dazu eine Regel für `Map`/`Set` nach dem Muster von R-13.124.

<a id="pb-201"></a>
#### PB-201 `SortedMap`/`SortedSet`: ein nicht wiederholbarer Vergleich endet mit `IndexError`, obwohl R-13.124 „kein Programmfehler: Jede Operation endet“ zusagt

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** Liefert `compareTo` bei demselben Vergleich etwas anderes, bleiben `SortedSet` und `SortedMap` im gültigen Bereich. R-13.124. Test: `l269`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (Quelltext der Bibliothek, alle drei gleich) oder Ungenauigkeit der Regel
- Regel/Stelle: R-13.124; `cresc/std/cres/collections/SortedSet.cres:46–47,112–113`, `SortedMap.cres:50–51,138–139,157–158` (nach `posIn` wird `blocks[b][i]` ohne Prüfung `i < blocks[b].length` gelesen; `posIn` kann die Blocklänge liefern, wenn `compareTo` beim zweiten Fragen anders antwortet).
- Programm:
```
using cres.collections.SortedSet;
class Cnt { public: i64 n = 0; i32 next() mut { n = (n * 1103515245 + 12345) % 2147483648; return cast<i32>((n >> 16) % 3) - 1; } }
class K { import Comparable<K>; public: i64 k; shared Cnt c; constructor(i64 k, shared Cnt c) { this.k = k; this.c = c; }
  bool equals(K o) { return k == o.k; } i32 compareTo(K o) { shared Cnt x = c; return x.next(); } }
i32 main(string[] args) {
    shared Cnt c = new Cnt();
    SortedSet<K> m = new SortedSet<K>();
    for (i64 i = 0; i < 2000; i++) { m.add(new K(i, c)); }
    print("ok");
    return 0;
}
```
- Erwartet: `ok` (Menge in unbestimmter Reihenfolge)
- Beobachtet: alle Umsetzungen `IndexError: Index 40 is outside 0..40`, Exit 2 (Programmfehler, nicht fangbar). Nicht transitive, aber wiederholbare Vergleiche enden richtig.
- Vorschlag/Frage: nach `posIn` `i == blocks[b].length` wie „kein Treffer“ behandeln, oder R-13.124 auf wiederholbare Vergleiche beschränken.

<a id="pb-202"></a>
#### PB-202 `Iter::windowed(source, size, step)` läuft bei großem `step` über

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `windowed` rechnet die nächste Stelle ohne Überlauf. Test: `l270`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (Quelltext der Bibliothek, alle drei)
- Regel/Stelle: R-13.61 (Fenster ab 0, `step`, `2·step`, …; „eine Quelle kürzer als …“), V-13.9 (beide Modi gleich); `cresc/std/cres/iter/Iter.cres:163–173` (`start + size`, `start + step` ohne Prüfung). Die Kettenstufe `windowed(2, i64::MAX)` ist richtig.
- Programm:
```
using cres.iter.Iter;
i32 main(string[] args) {
    shared string[] v = ["a", "b", "c"];
    print(Iter::windowed(v, 2, i64::MAX - 1).length.toString());
    return 0;
}
```
- Erwartet: `1` (nur das Fenster ab 0)
- Beobachtet: debug (alle) `OverflowError: Overflow: 9223372036854775808 is outside the range of i64`; release (alle) `IndexError: Index -4 is outside 0..3`.
- Vorschlag/Frage: `while (source.length - start >= size)` und vor dem Weiterzählen `if (step > source.length - start) { break; }`.

<a id="pb-203"></a>
#### PB-203 `reserve(n)`: große positive Werte werfen `ArgumentException` bzw. beenden nur nativ das Programm

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `reserve` ist nur ein Wunsch: Was der Rechner nicht hergibt, bleibt ohne Wirkung. R-13.99. Test: `l272`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Widerspruch / Umsetzungen verschieden
- Regel/Stelle: R-13.99 („keine sichtbare Wirkung außer Laufzeit und Speicher. Ein negatives `capacity` wirft eine `ArgumentException`“); `cres-compiler/interp/src/compiler/interp/Builtins.cres` (`w.lo > 1099511627776`), `cres_rt.c` ~4108.
- Programm:
```
i32 main(string[] args) {
    i64[] v = [1];
    try { v.reserve(2199023255552); print("ok"); } catch (ArgumentException e) { print("AE " + e.message); }
    v.reserve(1099511627776);
    print("ok");
    return 0;
}
```
- Erwartet: nach R-13.99 werfen nur negative Werte
- Beobachtet: `reserve(2^41)` und `reserve(i64::MAX)`: überall `ArgumentException` „reserve: ungültige Kapazität“ (Grenze 2^40 steht nicht in der Spezifikation). `reserve(2^40)`: cresc/cresi `ok`, nativ `Internal error: out of memory`, Exit 3.
- Vorschlag/Frage: Grenze in R-13.99 nennen; „out of memory“ ist kein „Internal error“.

<a id="pb-204"></a>
#### PB-204 `Vectors::permute` mit doppelter Stelle endet nie; mit zu kurzer Ordnung `IndexError` nach teilweiser Änderung

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** `Vectors::permute` prüft die Reihenfolge, bevor es etwas ändert; eine ungültige ist ein Programmfehler. R-13.26. Test: `l271`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke/Implementierung (alle drei)
- Regel/Stelle: R-13.26: „`order` ist eine Permutation von 0 … `v.length` − 1“ ohne Folge bei Verstoß; `cresc/std/cres/collections/Vectors.cres:142 ff.`
- Programm:
```
using cres.collections.Vectors;
i32 main(string[] args) { i64[] v = [10, 20, 30]; i64[] o = [1, 1, 2]; Vectors::permute(mut v, o[..]); print(v[0].toString()); return 0; }
```
- Erwartet: ein Programmfehler (etwa `FailError`), wie bei anderen verletzten Voraussetzungen
- Beobachtet: alle neun Läufe Endlosschleife (Abbruch nach 60 s); `o = [1, 0]`: `IndexError: Index 2 is outside 0..2`.

<a id="pb-205"></a>
#### PB-205 NaN als Schlüssel von `Map`/`Set`: jeder `put` legt einen neuen Eintrag an, der nie gefunden oder entfernt wird

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** Alle NaN sind ein Schlüssel, auch in Tupeln und in Ketten; `==`, `contains` und `indexOf` bleiben bei IEEE (eigene Festlegung). R-13.8, R-13.17, R-13.18. Test: `l274`.
- Schwere: **niedrig** · Betrifft: Regel, alle
- Art: Lücke
- Regel/Stelle: R-13.7 (`NaN.equals(NaN)` ist `false`), R-13.17, R-13.18, R-13.111/112 (`distinct`, `toSet`, `countBy`, `groupBy`) erwähnen es nicht; Abschnitt 32 nennt dagegen „alle NaN ein Schlüssel“ für `SortedMap`/`SortedSet`.
- Programm:
```
using cres.collections.Map;
i32 main(string[] args) {
    Map<f64, i64> m = new Map<f64, i64>();
    m.put(f64::NAN, 1);
    m.put(f64::NAN, 2);
    print(m.length().toString() + m.contains(f64::NAN).toString());
    return 0;
}
```
- Beobachtet (alle gleich): `2false`; `m.remove(f64::NAN)` ist `null`, der Eintrag bleibt bis `clear()`; `[NaN, NaN, NaN].seq().distinct().count()` ist 3, `toSortedSet()` hat 1 NaN.
- Vorschlag/Frage: in R-13.17 festhalten (oder NaN-Schlüssel gleich setzen wie in Abschnitt 32).

<a id="pb-206"></a>
#### PB-206 `shared`-Elemente unter Schranken: `sort`, `sorted`, `contains`, `indexOf`, `lastIndexOf` erlaubt, `Map`/`Set`/`SortedSet`/`SortedMap`/`PriorityQueue`, `distinct`, `toSet`, `min`/`max` nicht

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** Erfüllt `X` eine der Schranken `Equatable`, `Comparable` und `Hashable`, erfüllt `shared X` sie auch, überall; `weak X` erfüllt keine und lässt sich erst nach `lock()` vergleichen (eigene Festlegung). Beide Prüfer entscheiden das in `satisfies`. R-4.41, R-4.42, R-4.53, R-13.16. Tests: `l275`, `l276`, `l65`, `n118` bis `n167`. Dazu gehört: Solange `equals`, `compareTo` oder `hash` eines geteilten Objekts läuft, ist es gesperrt, auch in `sort`, in Sammlungen, Ketten und Tupeln und hinter einem Typparameter (Kapitel 5, V-1, V-2). Ohne das las der native Code freigegebenen Speicher. Tests: `l278` bis `l281`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Ungenauigkeit/Lücke
- Regel/Stelle: R-4.53 (`Cres Types.de.md`:60: „genügt ein Typ mit `shared` davor der Schranke nicht“) gegen R-13.16 (:217/218: `sort` „verlangt `T : Comparable<T>`“, `contains`/`indexOf` „verlangen `T : Equatable<T>`“) und R-13.111 (`sorted`: „erfüllt `Comparable<T>` (R-7.26)“); `Checker.cres` `builtinConstraints` prüft ausdrücklich `types.unformed(e)`, also ohne `shared`
- Programm: (das erste wird angenommen, das zweite abgelehnt; `v.seq().distinct()` und `v.seq().min()` werden ebenfalls abgelehnt, siehe Beobachtung)
```
class P { public: import Comparable<P>; i64 n; constructor(i64 n) { this.n = n; } nodiscard override bool equals(P o) { return n == o.n; } nodiscard override i32 compareTo(P o) { return n < o.n ? -1 : n > o.n ? 1 : 0; } }
i32 main(string[] args) { shared P[] v = [new P(2), new P(1)]; v.sort(); print(v.contains(v[0]).toString() + v.seq().sorted().count().toString()); return 0; }
```
```
using cres.collections.SortedSet;
class P { public: import Comparable<P>; i64 n; constructor(i64 n) { this.n = n; } nodiscard override bool equals(P o) { return n == o.n; } nodiscard override i32 compareTo(P o) { return n < o.n ? -1 : n > o.n ? 1 : 0; } }
i32 main(string[] args) { SortedSet<shared P> s = new SortedSet<shared P>(); print(s.length().toString()); return 0; }
```
- Erwartet: eine Aussage in R-13.16/R-13.111, dass die eingebauten Vergleiche bei `shared P` die Schranke an `P` prüfen, oder dieselbe Ablehnung überall; für `distinct`/`toSet` eine Meldung mit der verletzten Schranke
- Beobachtet: beide Prüfungen gleich, wie oben.
- Nebenbei: `cresi run --check-invariants` bricht das erste Programm mit „I-1: shared P has rc=2, with 1 shared references and 0 own references“ ab. Das ist PB-092 (`contains` gibt den Verweis seines Arguments nie frei).

### F3 Dateien und Pfade

`cresi` ist selbst mit `crescc` übersetzt und benutzt dieselbe C-Laufzeit. Was nativ falsch ist, ist es deshalb meist auch in `cresi`; `cresc` benutzt die Bibliothek von Rust.

<a id="pb-207"></a>
#### PB-207 `File::moveFile` löscht das Ziel, wenn das Umbenennen scheitert (auch bei fehlender Quelle)

- **Stand 23.12.2026: behoben, eingecheckt als d615ec2.** `moveFile` ersetzt das Ziel in einem Schritt und löscht es nicht mehr vorher (`u_rename` in `cres_rt.c`, `stdlib.rs`). Zwischen zwei Laufwerken oder Dateisystemen wirft es in allen Umsetzungen `IOException`; vorher kopierten `cresi` und nativer Code dort unter Windows. R-13.31 ergänzt, Entwurfsentscheidungen §24m. Test: ch13 `l192_failed_move_and_copy_keep_files`, unter Linux auch mit einem echten zweiten Dateisystem.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei Umsetzungen gleich)
- Regel/Stelle: R-13.31, Cres Standard Library.de.md:611–627 („`IOException`, wenn from fehlt“); Ursache `cres-compiler/runtime/cres_rt.c:5749`
  (`replace_file`: scheitert `u_rename`, wird das Ziel gelöscht und noch einmal umbenannt), `cresc/crates/cres-interp/src/stdlib.rs:733–744` (dasselbe Muster)
- Programm:
```cres
using cres.io.File;
i32 main(string[] args) {
    File::writeText("target.txt", "wichtig");
    try { File::moveFile("missing.txt", "target.txt"); print("moved"); }
    catch (IOException e) { print("IOException path=" + e.path); }
    print("exists " + File::exists("target.txt").toString());
    return 0;
}
```
- Erwartet: `IOException path=missing.txt`, `exists true` – ein gescheitertes Umbenennen lässt das Ziel in Ruhe.
- Beobachtet: cresc, cresi, nativ (debug und release): `IOException path=missing.txt`, `exists false`. Der Inhalt von `target.txt` ist verloren.
  Derselbe Weg greift, wenn die Quelle da ist, aber ein anderer Prozess sie offen hält (Virenscanner, Indexdienst): Ausnahme, Quelle bleibt,
  Ziel weg. Unter Linux (WSL, gcc) dasselbe: `moveFile("missing.txt", "target.txt")` löscht `target.txt`.
- Vorschlag/Frage: Umbenennen mit Ersetzen in einem Schritt (`MoveFileExW` mit `MOVEFILE_REPLACE_EXISTING`; Rusts `fs::rename` ersetzt schon selbst), kein Löschen davor.

<a id="pb-208"></a>
#### PB-208 `SaveFile.commit()` ist unter Windows nicht atomar und kann das alte Ziel vernichten

- **Stand 23.12.2026: behoben, eingecheckt als d615ec2.** `commit()` benutzt denselben Weg wie PB-207. Gemessen mit dem Programm unten: vorher fehlte das Ziel in 3.641 von 30.943 Abfragen, nachher nativ in 0 von 21.581 und in `cresi` in 0 von 32.298. Hält ein anderer Prozess die temporäre Datei offen, wirft `commit()` weiter `IOException`, das Ziel behält seinen Inhalt. R-13.19 ergänzt. Test: ch13 `l192_failed_move_and_copy_keep_files`.
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi; cresc richtig)
- Regel/Stelle: R-13.19, Cres Standard Library.de.md:283 („Erst `commit()` macht den vollständigen Inhalt durch atomares Umbenennen am Zielpfad
  sichtbar“); Ursache `cres_rt.c:5749` (`replace_file`: `_wrename` scheitert bei vorhandenem Ziel, dann `u_remove(to)` und zweites `u_rename`)
- Programm (daneben fragt ein anderer Prozess in einer Schleife `os.path.exists("ziel.txt")` ab; ist vorher da):
```cres
using cres.io.SaveFile;
i32 main(string[] args) {
    i64 bad = 0;
    for (i64 i = 0; i < 400; i++) {
        try { SaveFile s = SaveFile::open("ziel.txt"); s.writeText("Inhalt " + i.toString()); s.commit(); } catch (IOException e) { bad += 1; }
    }
    print("Fehler beim Commit: " + bad.toString());
    return 0;
}
```
  Zweiter Fall: Vor `s.commit()` öffnet ein anderer Prozess die temporäre Datei `.cres-save-….tmp` nur zum Lesen und hält sie offen.
- Erwartet: Das Ziel ist zu jedem Zeitpunkt da (alt oder neu). Scheitert `commit()`, bleibt der alte Inhalt.
- Beobachtet: cresc: 0 von 46.030 Abfragen ohne Ziel; cresi: 2.479 von 15.952; nativ: 2.500 von 13.367 Abfragen finden das Ziel nicht
  (zweiter Lauf mit dem Programm oben: 0 von 99.215, 1.647 von 16.542, 12.643 von 41.702). `commit()` meldet dabei keinen Fehler.
  Hält ein anderer Prozess die temporäre Datei offen, wirft `commit()` überall `IOException`; danach ist das Ziel mit cresc unverändert
  (`alter Inhalt`), mit cresi und nativ **gelöscht**.
- Vorschlag/Frage: wie PB-207; `SaveFile` ist genau das Muster, das dafür empfohlen wird (Abschnitt 9, „RAII“).

<a id="pb-209"></a>
#### PB-209 `File::writeText`, `writeBytes` und `appendText` verschlucken Schreibfehler

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** `File::writeText`, `writeBytes` und `appendText` prüfen in der C-Laufzeit jeden Schreibaufruf und das Schließen und werfen eine `IOException` mit dem Pfad. R-13.19 sagt jetzt, dass eine schreibende Methode nur zurückkehrt, wenn das System alles angenommen hat. Test: `l209_file_errors_in_the_middle.cres` (Windows: ein zweiter Prozess sperrt einen Bereich der Datei; Linux: `/dev/full`).
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi; cresc richtig)
- Regel/Stelle: R-13.31 („`IOException` bei Schreibfehler“), R-13.19; Ursache `cres_rt.c:7890–7891` (`if (b.n) fwrite(…); fclose(f);` ohne Prüfung)
  und `cres_rt.c:8021–8022` (`appendText` ebenso)
- Programm; ein anderer Prozess hält Sperren auf beiden Dateien:
```cres
using cres.io.File;
i32 main(string[] args) {
    try { File::appendText("log.txt", "neue Zeile\n"); print("appendText ohne Fehler"); } catch (IOException e) { print("appendText IOException"); }
    try { File::writeText("neu.txt", "neuer Inhalt"); print("writeText ohne Fehler"); } catch (IOException e) { print("writeText IOException"); }
    print(File::size("log.txt").toString() + " " + File::size("neu.txt").toString());
    return 0;
}
```
```python
import msvcrt
open("log.txt", "wb").write(b"alt\n" * 10); open("neu.txt", "wb").close()
f = open("log.txt", "r+b"); f.seek(40); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1000)     # hinter dem Dateiende
g = open("neu.txt", "r+b"); msvcrt.locking(g.fileno(), msvcrt.LK_NBLCK, 1000); input()
```
  Dasselbe geschieht bei vollem Datenträger (unter Linux mit `/dev/full` belegt, siehe unten).
- Erwartet: `IOException` mit dem Pfad
- Beobachtet: cresc zweimal `IOException`; cresi und nativ `appendText ohne Fehler`, `writeText ohne Fehler`, `40 0`. `log.txt` ist unverändert;
  eine gesperrte Datei, auf die `writeText` trifft, ist danach leer (0 Bytes), auch wenn sie vorher Inhalt hatte.
- Unter Linux ohne Sperren nachzustellen: `File::writeText("/dev/full", …100000 Zeichen…)` und `appendText` kehren ohne Fehler zurück, `FileWriter` wirft `IOException`.
- Vorschlag/Frage: `fwrite` und `fclose` prüfen wie in `copyFile` und `SaveFile`; `FileWriter` prüft richtig (geprüft).

<a id="pb-210"></a>
#### PB-210 `readAllText`, `readAllBytes`, `readText`, `readBytes` und `copyFile` liefern nach einem Lesefehler einen abgeschnittenen Inhalt

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Ein Lesefehler nach dem Öffnen ist kein Dateiende mehr: `readAllText`, `readAllBytes`, `readText`, `readBytes` und `copyFile` werfen eine `IOException` mit dem Pfad der Quelle (R-13.19). Test: `l209_file_errors_in_the_middle.cres` (Linux: `/proc/self/mem`).
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi; cresc richtig)
- Regel/Stelle: R-13.19, R-13.31, R-13.103; Ursache `cres_rt.c:7851` (`while ((k = fread(…)) > 0)` ohne `ferror`), `cres_rt.c:8040` (`copyFile`)
- Programm; ein anderer Prozess sperrt 10 Bytes in der Mitte der Datei:
```cres
using cres.io.File;
i32 main(string[] args) {
    print("size " + File::size("big.bin").toString());
    try { print("readBytes " + File::readBytes("big.bin").length.toString()); } catch (IOException e) { print("readBytes IOException"); }
    try { print("readText " + File::readText("big.bin").length.toString()); } catch (IOException e) { print("readText IOException"); }
    try { print("copyFile " + File::copyFile("big.bin", "copy.bin").toString()); } catch (IOException e) { print("copyFile IOException"); }
    return 0;
}
```
```python
import msvcrt
open("big.bin", "wb").write(b"a" * 200000)
f = open("big.bin", "r+b"); f.seek(150000); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 10); input()
```
- Erwartet: `IOException big.bin`
- Beobachtet: cresc wirft in allen drei Fällen; cresi und nativ liefern ohne Fehler 131.072 von 200.000 Bytes (`readBytes`, `readText`), und
  `copyFile` meldet 131.072 und hinterlässt eine abgeschnittene Kopie.
- Vorschlag/Frage: nach der Schleife `ferror(f)` prüfen. `FileReader`, `TextReader` werfen richtig.

<a id="pb-211"></a>
#### PB-211 `File::copyFile` auf sich selbst leert die Datei

- **Stand 23.12.2026: behoben, eingecheckt als d615ec2.** `copyFile` vergleicht vor dem Öffnen des Ziels, ob beide Pfade dieselbe Datei nennen, auch über einen Link, und wirft dann `IOException` (`same_file`). R-13.31 ergänzt, Entwurfsentscheidungen §24m. Test: ch13 `l192_failed_move_and_copy_keep_files`.
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi), Lücke in der Regel
- Regel/Stelle: R-13.31 (Cres Standard Library.de.md:625, der Fall ist nicht genannt); Ursache `cres_rt.c:8026–8038` (öffnet das Ziel mit `"wb"`, bevor gelesen ist)
- Programm:
```cres
using cres.io.File;
i32 main(string[] args) {
    File::writeText("c.txt", "inhalt");
    try { print("copied " + File::copyFile("c.txt", "./c.txt").toString()); }
    catch (IOException e) { print("IOException path=" + e.path); }
    print("size " + File::size("c.txt").toString());
    return 0;
}
```
- Erwartet: Fehler oder unveränderte Datei
- Beobachtet: cresc `IOException path=c.txt`, `size 6`; cresi und nativ `copied 0`, `size 0` – der Inhalt ist weg, ohne Fehler.
- Unter Linux ebenso (`copied 0`, `size 0`).
- Vorschlag/Frage: Regel ergänzen (gleiche Datei: `IOException`), vor dem Öffnen prüfen (`GetFileInformationByHandle`, `st_dev`/`st_ino`) oder über eine temporäre Datei kopieren.

<a id="pb-212"></a>
#### PB-212 Ein NUL-Zeichen schneidet Pfade, Programmnamen und Argumente ab

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Alle Pfade gehen durch eine Prüfung vor dem ersten Systemaufruf; ein NUL-Zeichen ist eine `IOException` mit dem ganzen Pfad, `exists` liefert `false`. Dasselbe gilt für Programm, Argumente und `workDir` eines Prozesses, für Rechnernamen ist es eine `NetException`, für `Env::get` eine fehlende Variable (R-13.20, R-13.43, R-13.71, R-13.107). Tests: `l210_paths_with_nul.cres`, `l211_host_names_with_nul.cres`.
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi; cresc richtig), Lücke in der Regel
- Regel/Stelle: R-13.19, R-13.20, R-13.31, R-13.43 („unverändert“); nur für `Env` ist NUL geregelt (R-13.103); Ursache: alle Pfade gehen als C-Text (`->data`) in die Laufzeit
- Programm:
```cres
using cres.io.File;
i32 main(string[] args) {
    File::writeText("n13.txt", "geheim");
    string p = "n13.txt\0.png";
    print(File::exists(p).toString());
    try { File::delete(p); print("deleted"); } catch (IOException e) { print("IOException"); }
    print(File::exists("n13.txt").toString());
    return 0;
}
```
- Erwartet: `false`, `IOException`, `true`
- Beobachtet: cresc wie erwartet; cresi und nativ `true`, `deleted`, `false`: Es wird eine andere Datei gelesen, geschrieben und gelöscht, als der Text nennt.
  Eine Prüfung auf die Endung (`Path::extension(p) == "png"`) lässt sich so umgehen. Ein Argument `"abc\0def"` erreicht das Programm als `abc`.
  Ebenso `Dns::resolve("127.0.0.1\0.example.com")` → `127.0.0.1` und `TcpListener::bind("127.0.0.1\0x", 0)` bindet (cresc: `NetException`), `Env::get("LB_X\0rest")` liefert den Wert von `LB_X`.
- Vorschlag/Frage: Pfade, Programmnamen, Argumente und Rechnernamen mit NUL ablehnen (`IOException`, wie Rust) und das in R-13.20 und R-13.43 sagen.

<a id="pb-213"></a>
#### PB-213 `Path::parent` verliert die Wurzel

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** `Path::parent` behält die Wurzel (`/a` ergibt `/`, `C:/Windows` ergibt `C:/`, `//srv/share/a` ergibt `//srv/share/`), auf jedem System gleich; eine Wurzel ist ihr eigener Elternpfad. R-13.20 beschreibt es. Schleifen über `Path::parent` im Compiler halten schon an, wenn sich der Pfad nicht mehr ändert. Test: `l212_parent_keeps_the_root.cres`.
- Schwere: **mittel** · Betrifft: alle
- Art: Lücke und Implementierungsfehler (alle drei; das Folgeverhalten ist verschieden)
- Regel/Stelle: R-13.20, Cres Standard Library.de.md:287 (nennt `Path::parent(p)` ohne jede Angabe zu Randfällen), :291 („Ein leerer Pfad … steh[t] für `.`“); Ursache `cres_rt.c:7999–8010`,
  `cresc/crates/cres-interp/src/stdlib.rs:906`
- Programm: `print("[" + Path::parent("/a") + "] [" + Path::join(Path::parent("/a"), Path::fileName("/a")) + "]");`
- Erwartet: `[/] [/a]`
- Beobachtet: `[] [a]` in allen Umsetzungen. `""` steht sonst für das aktuelle Verzeichnis: Aus `/a` wird die Datei `a` im Arbeitsverzeichnis. Unter Windows liefert `Path::parent("C:/Windows")` `C:` (das aktuelle Verzeichnis
  des Laufwerks, nicht seine Wurzel); `Dir::list` darauf zeigt in cresc das Arbeitsverzeichnis, in cresi und nativ `C:/`.
- Unter Linux ebenso `[] [a]` für `/a` – dort liegt der Fall näher.

<a id="pb-214"></a>
#### PB-214 `Path` wirft nativ still Teile weg: ab dem 513. Teil und ab 4096 Bytes

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Die Pfadfunktionen der C-Laufzeit arbeiten ohne feste Puffer und ohne Grenze für die Zahl der Teile, auch `Dir::create`, `Dir::list`, `Dir::removeAll` und `SaveFile`. Test: `l213_deep_and_long_paths.cres`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi), still falscher Wert
- Regel/Stelle: R-13.20; Ursache feste Felder in `cres_rt.c:5113` (`normalize_path`, 4096 Bytes, 512 Teile) und `cres_rt.c:5552` (`lex_path`, 512 Teile)
- Programm: Ein Pfad aus 600 Teilen, `new Path(s).toString() == s`; `Path::absolute` mit 600 Teilen und mit 6.302 Bytes
```cres
using cres.io.Path;
using cres.text.StringBuilder;
i32 main(string[] args) {
    StringBuilder sb = new StringBuilder();
    for (i32 i = 0; i < 600; i++) { if (i > 0) { sb.append("/"); } sb.append(i.toString()); }
    string s = sb.toString();
    Path p = new Path(s);
    string t = p.toString();
    print(s.length.toString() + " " + t.length.toString() + " " + (s == t).toString());
    string[] parts = t.split("/");
    print(parts.length.toString() + " last " + parts[parts.length - 1]);
    Path b = new Path("0/1/2");
    Path? r = p.relativeTo(b);
    if (r != null) { print(r.toString().split("/").length.toString()); }
    return 0;
}
```
  Ausgabe cresc `2289 2289 true`, `600 last 599`, `597`; cresi und nativ `2289 1937 false`, `512 last 511`, `509`.
- Erwartet: gleich
- Beobachtet: cresc gleich; cresi und nativ liefern 512 Teile bzw. 4.095 Bytes ohne Meldung.
- Unter Linux ebenso (512 Teile, 4095 von 6302 Bytes), obwohl das System längere Pfade erlaubt.
- Vorschlag/Frage: Puffer wachsen lassen (`Buf`) oder einen Fehler werfen. `make_dirs`, `Dir::list` und `SaveFile` haben ebenfalls 4096-Byte-Felder (`cres_rt.c:5012`, `7895`, `SaveState`, `:5722`).

<a id="pb-215"></a>
#### PB-215 UNC-Pfade verlieren nativ ihre Wurzel

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Freigaben bleiben als Wurzel erhalten, in `new Path`, `Path::absolute`, `relativeTo` und beim Programmpfad (R-13.20). Dabei behoben: `Path::absolute("//?/UNC/srv/share")` verlor in `cresc` den Trenner der Wurzel, und `//?/UNC/srv` ohne Freigabe war dort eine Wurzel; es ist dasselbe wie `//srv`. Test: `l214_network_shares.cres`; er prüft nur die Rechnung mit dem Text.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi), Ungenauigkeit
- Regel/Stelle: R-13.20, Cres Standard Library.de.md:291 („Wurzeln folgen den Regeln der Plattform, unter Windows einschließlich Laufwerken und UNC-Freigaben“);
  Ursache `cres_rt.c:5552` (`lex_path`), `cres_rt.c:5113` (`normalize_path`)
- Programm: `print(new Path("//srv/share/a").toString()); print(Path::absolute("//srv/share/x/../y"));` und `new Path("//srv/share/a").relativeTo(new Path("/srv/share"))`
- Erwartet: `//srv/share/a`, `//srv/share/y`, `null` (verschiedene Wurzeln)
- Beobachtet: cresc wie erwartet; cresi und nativ `/srv/share/a`, `/srv/share/y`, `a`. Der entstandene Pfad zeigt auf ein Verzeichnis des aktuellen Laufwerks.
  Damit scheitern auch Programmpfade auf Freigaben (`Process::run` normalisiert mit derselben Funktion) und `Env::executablePath()` von einer Freigabe.
  Nebenbei: cresc liefert für die Freigabe selbst `//srv/share/` mit Schrägstrich am Ende, für `C:/` ebenso; ob das gewollt ist, sagt die Regel nicht.
- Mit einer echten Freigabe (`//localhost/c$/Windows/System32/hostname.exe`): cresc startet das Programm; cresi und nativ werfen `IOException`, und
  `File::exists(Path::absolute(p))` ist `false`, obwohl `File::exists(p)` `true` liefert.
- Vorschlag/Frage: Der Test `l12_relative_paths` vergleicht nur `//host/share/src/a` gegen `//host/share` und bemerkt den Fehler deshalb nicht.

<a id="pb-216"></a>
#### PB-216 Pfade über 260 Zeichen gehen unter Windows nur in cresc

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Unter Windows öffnet die Laufzeit lange Pfade mit `\\?\`, auch Verzeichnisse, `SaveFile`, `copyFile`, `moveFile` und das Arbeitsverzeichnis eines Prozesses bis zur Grenze des Systems. R-13.20 sagt, dass ein Pfad beliebig lang sein darf. Test: `l213_deep_and_long_paths.cres`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler / Lücke
- Regel/Stelle: R-13.20 (keine Grenze genannt); Ursache: die Laufzeit ruft die Breitzeichenfunktionen ohne `\\?\`, das erzeugte Programm hat kein Manifest mit `longPathAware`
- Programm (relativer Pfad mit 324 Zeichen: `Dir::create`, `File::writeText`, `readText`, `exists`, `Dir::list`)
```cres
using cres.io.File;
using cres.io.Dir;
using cres.text.StringBuilder;
i32 main(string[] args) {
    string part = "abcdefghijklmnopqrstuvwxyz0123456789abcdefghijklmnop";
    string p = "long04";
    for (i32 i = 0; i < 6; i++) { p += "/" + part; }
    print(p.length.toString());
    try { Dir::create(p); print("created " + Dir::exists(p).toString()); } catch (IOException e) { print("create IOException"); }
    try { File::writeText(p + "/x.txt", "ok"); print("write ok"); } catch (IOException e) { print("write IOException"); }
    try { print(File::readText(p + "/x.txt")); } catch (IOException e) { print("read IOException"); }
    print("exists " + File::exists(p + "/x.txt").toString());
    try { print("size " + File::size(p + "/x.txt").toString()); } catch (IOException e) { print("size IOException"); }
    try { print("list " + Dir::list(p).length.toString()); } catch (IOException e) { print("list IOException"); }
    try { Dir::removeAll("long04"); print("removed"); } catch (IOException e) { print("removeAll IOException"); }
    print("left " + Dir::exists("long04").toString());
    return 0;
}
```
- Erwartet: gleiches Verhalten in allen Umsetzungen
- Beobachtet: cresc legt an, schreibt und liest; cresi und nativ werfen überall `IOException`, `exists` ist `false`.
- Vorschlag/Frage: absolute Pfade mit `\\?\` öffnen wie Rust, oder die Grenze in der Regel nennen.

<a id="pb-217"></a>
#### PB-217 Offene Dateien löschen, umbenennen, ersetzen: unter Windows nur in cresc möglich

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Alle Dateien werden unter Windows mit `FILE_SHARE_DELETE` geöffnet, und Umbenennen ersetzt auch ein offenes Ziel (POSIX-Semantik von `SetFileInformationByHandle`), in der C-Laufzeit und in `cresc`, das das Ersetzen bisher auch nicht konnte. R-13.19 legt es für alle Systeme fest. Test: `l215_open_files_can_be_replaced.cres`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Lücke (Umsetzungen verschieden)
- Regel/Stelle: R-13.19, R-13.31, R-13.132 („Die Datei bleibt bis zur Freigabe offen“), R-13.133; nicht geregelt
- Programm: `TextReader r = File::openTextReader("a.txt"); File::delete("a.txt"); print(r.readLine() ?? "null");`
```cres
using cres.io.File; using cres.io.TextReader; using cres.io.FileReader; using cres.io.FileWriter;
i32 main(string[] args) {
    File::writeText("a.txt", "abc\ndef\n");
    {
        TextReader r = File::openTextReader("a.txt");
        try { File::delete("a.txt"); print("geloescht"); } catch (IOException e) { print("delete IOException"); }
        print(r.readLine() ?? "null");
    }
    File::writeText("a.txt", "neu"); File::writeText("b.txt", "alt");
    {
        TextReader r = File::openTextReader("b.txt");
        try { File::moveFile("a.txt", "b.txt"); print("ersetzt"); } catch (IOException e) { print("replace IOException"); }
    }
    return 0;
}
```
  Ausgabe cresc `geloescht`, `abc`, `ersetzt`; cresi und nativ `delete IOException`, `abc`, `replace IOException`.
- Beobachtet: cresc: `delete`, `moveFile` und Ersetzen gelingen, der offene Leser liest weiter (Rust öffnet mit `FILE_SHARE_DELETE`); cresi und nativ:
  `IOException`. Ein Programm, das in einer Sitzung mit `cresc` läuft, scheitert übersetzt.
- Vorschlag/Frage: Entweder mit `_wsopen_s`/`CreateFileW` und `FILE_SHARE_DELETE` öffnen oder festhalten, dass das vom System abhängt.

<a id="pb-218"></a>
#### PB-218 `Dir::create` meldet Erfolg, wenn unter dem Pfad eine Datei liegt

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** `Dir::create` wirft eine `IOException`, wenn unter dem Pfad oder auf dem Weg dorthin etwas anderes als ein Verzeichnis liegt. R-13.20 beschreibt `Dir::create` jetzt. Test: `l216_create_directories.cres`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi; cresc richtig)
- Regel/Stelle: R-13.20; Ursache `cres_rt.c:5012` (`make_dirs` wertet `EEXIST` immer als Erfolg)
- Programm: `File::writeText("file9", "x"); Dir::create("file9"); print(Dir::exists("file9").toString());`
- Erwartet: `IOException` mit `file9`
- Beobachtet: cresc `IOException`; cresi und nativ kein Fehler, danach `Dir::exists` `false`.
- Vorschlag/Frage: nach `EEXIST` prüfen, ob es ein Verzeichnis ist. In R-13.20 fehlt überhaupt, was `Dir::create` tut (fehlende Eltern anlegen, vorhandenes Verzeichnis ist kein Fehler); das steht nur mittelbar in R-13.96.

<a id="pb-219"></a>
#### PB-219 `Dir::list("")` und `Dir::entries("")` lesen nativ das Wurzelverzeichnis

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Der leere Pfad ist für jeden Zugriff eine `IOException`, `exists` liefert `false`; nur `Dir::create("")` tut nichts (eigene Festlegung, R-13.20). Test: `l216_create_directories.cres`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi)
- Regel/Stelle: R-13.20; Ursache `cres_rt.c:7899` (Muster `"%s/*"` wird zu `/*`), ebenso `Dir.entries`
- Programm: `print(Dir::list("").length.toString());`
- Erwartet: `IOException` mit leerem Pfad (wie `Dir::exists("") == false`)
- Beobachtet: cresc `IOException`; cresi und nativ liefern die Einträge von `C:\`.
- Vorschlag/Frage: Ein leerer Pfad ist überall ein Fehler; `Dir::create("")` meldet dagegen in allen drei Umsetzungen Erfolg, ohne etwas zu tun.

<a id="pb-220"></a>
#### PB-220 `File::modified` läuft außerhalb von 1677–2262 still über

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** `File::modified` bleibt außerhalb des Bereichs von `SystemTime` am Rand stehen, wie bisher `cresc` (R-13.52). Test: `l217_modified_out_of_range.cres`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi), Umsetzungen verschieden
- Regel/Stelle: R-13.52, Cres Standard Library.de.md:892; V-13.44 (Cres Design Decisions.de.md:448: „Rechnen darüber hinaus ist ein Überlauf (R-4.14) wie bei `i64`“);
  Ursache `cres_rt.c:5699–5712` (`file_mtime`: `(t - 116444736000000000LL) * 100` ohne Prüfung, in C zudem undefiniertes Verhalten; unter Linux `tv_sec * 1000000000LL` ebenso)
- Programm: `print(File::modified("alt.txt").toString());`, die Datei vorher in PowerShell mit `(Get-Item alt.txt).LastWriteTime = '2500-01-01'` geändert
  (Dateien aus Archiven und von Werkzeugen, die 1601 oder 9999 als „unbekannt“ eintragen, kommen vor)
- Erwartet: ein Fehler oder ein festgelegter Randwert, in allen Umsetzungen derselbe
- Beobachtet: cresi und nativ (debug und release) `1915-06-14T00:25:26…Z`, für 2.1.1601 `2185-07-22T…`; cresc bleibt am Rand stehen (`2262-04-11T23:47:16.854775807Z`, `1677-09-21T…`). Keine Umsetzung meldet etwas.
- Vorschlag/Frage: Randwert wie cresc oder `IOException`; in R-13.52 festhalten. Wer nach „neuer als“ entscheidet (Bau-Werkzeuge), bekommt sonst das Gegenteil.

<a id="pb-221"></a>
#### PB-221 `new File()` und eine Ableitung von `File` sind erlaubt

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** `File` und alle Klassen der Bibliothek mit nur statischen Membern haben private Konstruktoren; `new` und Ableiten sind Fehler nach R-7.2 (R-13.1, R-13.19). `Native` und `NativeLibrary` aus `cres.native` folgten am 25.12.2026 mit der Einführung von M64 (ch15 `n47`, `n48`). Tests: `n142_new_file.cres`, `n143_derive_directory.cres`, `n144_new_static_class.cres`, `a23_static_library_classes.cres`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke/falsche Annahme (alle drei gleich)
- Regel/Stelle: R-13.19, Cres Standard Library.de.md:268–281 (kein Konstruktor genannt), `cresc/std/cres/io/Io.cres:7–42` (kein privater Konstruktor, anders als `SaveFile`, `FileReader`, `TextReader`)
- Programm: `File f = new File(); print(f.readAllText());`
- Beobachtet: wird übersetzt; `readAllText` wirft `IOException` mit leerem Pfad. Ebenso lassen sich reine Sammelklassen anlegen (`new Dir()`, `new Env()`, `new Dns()`).

<a id="pb-222"></a>
#### PB-222 Kleine Unterschiede bei Pfaden und Dateien

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Alle fünf Unterschiede sind weg: `relativeTo` unterscheidet nur beim Laufwerksbuchstaben keine Groß- und Kleinschreibung, `Path::absolute("")` ist das Arbeitsverzeichnis, `//?/C:/x` ergibt `C:/x`, ein Trenner am Ende nennt keine Datei, und eine Größe hat nur eine gewöhnliche Datei. Dabei behoben: `Path::absolute("//?/C:/a/..")` ergab `C:` statt `C:/`; `Dir::list` scheiterte nativ an einem Pfad mit `\\?\` davor; Dateien, die Windows ganz sperrt (`C:/pagefile.sys`), gab es für nativen Code nicht, für `cresc` schon; `new Path("a/C:")` und `Path::absolute` ergaben in `cresc` nur `C:`. Alle Pfadfunktionen sind für 114.000 Texte aus 13 Teilen in `cresc` und nativ verglichen. Unter Linux gehört `\` beim Zugriff zum Namen: `Dir::create("x/a\b")` legte daneben `x/a` an, und `Dir::entries` nannte einen Pfad, den es nicht gab. Tests: `l219_path_details.cres`, `l234_backslash_in_names.cres`.
- Schwere: **niedrig** · Betrifft: verschieden
- Art: Umsetzungen verschieden (Windows)
- Regel/Stelle: R-13.20, V-13.8, R-13.31
- Programm:
```cres
using cres.io.File; using cres.io.Path; using cres.io.SaveFile;
i32 main(string[] args) {
    Path? r = new Path("C:/a/b").relativeTo(new Path("c:/a"));
    print("1 " + (r == null ? "null" : r.toString()));
    print("2 leer " + (Path::absolute("") == "").toString());
    print("3 " + Path::absolute("//?/C:/x"));
    File::writeText("s.txt", "x");
    try { SaveFile c = SaveFile::open("s.txt/"); c.commit(); print("4 angenommen"); } catch (IOException e) { print("4 IOException"); }
    try { print("5 " + File::size("NUL").toString()); } catch (IOException e) { print("5 IOException"); }
    return 0;
}
```
- Beobachtet:
  1. `new Path("C:/a/b").relativeTo(new Path("c:/a"))`: cresc `b`, cresi und nativ `null` (Laufwerksbuchstabe groß und klein).
  2. `Path::absolute("")`: cresc `""`, cresi und nativ das Arbeitsverzeichnis.
  3. `Path::absolute("//?/C:/x")`: cresc `C:/x`, cresi und nativ `/?/C:/x`.
  4. `SaveFile::open("s09.txt/")`: cresc nimmt den Pfad an, cresi und nativ `IOException`.
  5. `File::size("NUL")`: cresc `IOException`, cresi und nativ `0`.

<a id="pb-223"></a>
#### PB-223 Dateioperationen: ungeregelte Fälle

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** `copyFile` nennt den Pfad, an dem es scheitert; `moveFile` ersetzt nur eine Datei durch eine Datei; ein Doppelpunkt hinter dem Laufwerk ist unter Windows ein Fehler statt eines Nebenstroms; `Dir::create("")` tut nichts und ist beschrieben (R-13.20, R-13.31). Dabei behoben: Unter Windows ersetzte `moveFile("neu", "datei/")` die Datei, auch durch ein Verzeichnis; ein Trenner am Ende nennt jetzt nur ein Verzeichnis. Jede Methode von `File`, `Dir` und `SaveFile` ist mit 21 Pfadformen in `cresc` und nativ verglichen (525 Fälle, gleich). Tests: `l218_move_and_copy_targets.cres`, `l233_separator_at_the_end.cres`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke (alle drei gleich)
- Regel/Stelle: R-13.31, Cres Standard Library.de.md:611–627; R-13.20
- Programm:
```cres
using cres.io.File; using cres.io.Dir;
i32 main(string[] args) {
    File::writeText("c.txt", "inhalt");
    try { discard File::copyFile("c.txt", "nodir/x.txt"); } catch (IOException e) { print("1 path=" + e.path); }
    Dir::create("d"); File::writeText("t.txt", "wichtig");
    File::moveFile("d", "t.txt");
    print("2 Datei " + File::exists("t.txt").toString() + " Verzeichnis " + Dir::exists("t.txt").toString());
    Dir::create(""); print("3 ohne Fehler");
    Dir::create("e"); File::writeText("e/ab:c", "verborgen"); print("4 " + string::join(",", Dir::list("e")[0..]) + " " + File::size("e/ab").toString());
    return 0;
}
```
- Beobachtet:
  1. Lässt sich das Ziel von `copyFile` nicht anlegen, trägt die `IOException` trotzdem den Pfad der Quelle; V-13.12 verlangt den betroffenen Pfad.
  2. `moveFile` verschiebt auch Verzeichnisse und ersetzt dabei eine vorhandene Datei durch das Verzeichnis (die Datei ist weg).
  3. `Dir::create("")` kehrt ohne Wirkung zurück.
  4. `File::writeText("e/ab:c", …)` schreibt unter Windows in einen Nebenstrom der Datei `ab`; `Dir::list` zeigt `ab` mit Größe 0 (ein einzelner Buchstabe vor dem Doppelpunkt wäre ein Laufwerk).

<a id="pb-224"></a>
#### PB-224 Linux: `File::delete` entfernt auch ein leeres Verzeichnis

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** `File::delete` entfernt nie ein Verzeichnis (`unlink`, R-13.31). Verwandt und mit behoben: Einen Verweis auf ein Verzeichnis entfernt `File::delete` jetzt auch unter Windows, und `Dir::remove` lehnt ihn dort ab wie unter Linux. Tests: `l220_delete_removes_files_only.cres`, `l221_remove_all_keeps_link_targets.cres`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Implementierungsfehler (native Programme unter Linux), Umsetzungen verschieden
- Regel/Stelle: R-13.31, Cres Standard Library.de.md:627 (`delete(path)`: „entfernt die Datei“), R-13.20 (`Dir::remove` ist für Verzeichnisse da); Ursache `cres_rt.c:4967` (`u_remove` ruft unter POSIX das C-`remove`, das für
  Verzeichnisse `rmdir` ist) und `:8065`
- Programm:
```cres
using cres.io.File; using cres.io.Dir;
i32 main(string[] args) {
    Dir::create("leer");
    try { File::delete("leer"); print("geloescht"); } catch (IOException e) { print("IOException"); }
    print(Dir::exists("leer").toString());
    return 0;
}
```
- Erwartet: `IOException`, `true` (so unter Windows in cresc, cresi und nativ)
- Beobachtet: Linux nativ `geloescht`, `false`. Ein Verzeichnis mit Inhalt ergibt auch dort `IOException`. cresc ruft `std::fs::remove_file` (`stdlib.rs:749`), das unter Linux Verzeichnisse ablehnt (nicht ausgeführt).
- Vorschlag/Frage: unter POSIX `unlink` benutzen.

<a id="pb-225"></a>
#### PB-225 `TextReader::of` in cresi: Jede Zeilensuche durchsucht den ganzen Puffer

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Die Suche nach dem Zeilenende endet am letzten gelesenen Byte (`Streams.cres`, für UTF-8 und UTF-16). Test: `l231_lines_from_small_pieces.cres`.
- Schwere: **niedrig** · Betrifft: cresi
- Art: Tempo (kein falsches Ergebnis)
- Regel/Stelle: Ursache `cresc/std/cres/io/Streams.cres:67–74` (`LineBuffer.findLf`: `buf.indexOf(lf, pos + scanned)` sucht bis `buf.length` = 64 KB statt bis `len`; ebenso `findLf16`, :270)
- Programm:
```cres
using cres.io.ByteReader; using cres.io.TextReader;
class Klein {                     // liefert ein Byte je Aufruf, alle 100 Bytes ein LF
    import ByteReader;
public:
    i64 rest;
    constructor(i64 rest) { this.rest = rest; }
    nodiscard i64 readInto(mut Slice<byte> buf) mut {
        if (rest == 0) { return 0; }
        rest -= 1;
        buf[0] = cast<byte>(cast<ui8>(rest % 100 == 0 ? 10 : 120));
        return 1;
    }
}
i32 main(string[] args) {
    TextReader r = TextReader::of(new Klein(20000));
    i64 n = 0;
    string? l = r.readLine();
    while (l != null) { n++; l = r.readLine(); }
    print(n.toString());
    return 0;
}
```
- Beobachtet: Liefert der innere Strom kleine Stücke, durchsucht der Leser nach jedem Stück den Rest des 64-KB-Puffers. 9800 kleine Fälle dauerten in cresi 738 s, nativ 3 s. Das Programm oben (20.000 Bytes einzeln)
  brauchte samt Start in cresi 2,5 s, in cresc 0,8 s, nativ 0,4 s. Zeiten der Prüfläufe, keine Messung.
- Vorschlag: in `buf[pos + scanned..len]` suchen.

### F4 Prozesse, Umgebung, Konsole

<a id="pb-226"></a>
#### PB-226 Argumente an Batchdateien werden ausgeführt (Befehlseinschleusung)

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Batchdateien startet die C-Laufzeit über `cmd.exe` mit denselben Regeln zum Maskieren wie die Standardbibliothek von Rust; ein Zeilenende in einem Argument ist eine `IOException` (R-13.43). Test: `l222_batch_file_arguments.cres`.
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi), Lücke in der Regel
- Regel/Stelle: R-13.43, Cres Standard Library.de.md:757 („Sie erreichen das Programm unverändert …; es ist keine Shell beteiligt“); Ursache `cres_rt.c:5187–5198`
  (`win_quote` kennt nur die Regeln der C-Laufzeit; `CreateProcessW` startet `.bat`/`.cmd` über `cmd.exe`)
- Programm: `still07.bat` enthält nur `@echo off` / `echo fertig` und benutzt seine Argumente nicht.
```cres
print(Process::run("./still07.bat", ["\"&echo INJECTED&\""], "", null).output);
```
- Erwartet: `fertig`
- Beobachtet: cresc `fertig` (Rust maskiert seit CVE-2024-24576); cresi und nativ `fertig` und `INJECTED` – der Text des Arguments läuft als Befehl.
  Auch `%OS%` wird nur dort ersetzt (`arg1=[Windows_NT]` statt `%OS%`).
- Vorschlag/Frage: Batchdateien erkennen und nach den Regeln von `cmd.exe` maskieren oder mit `IOException` ablehnen; der Satz „keine Shell“ stimmt für sie nicht.

<a id="pb-227"></a>
#### PB-227 Ein Programmname ohne Trenner wird nativ zuerst im eigenen Verzeichnis und im Arbeitsverzeichnis gesucht, nicht in `PATH`

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Ein Programmname ohne Trenner wird nur in `PATH` gesucht, in `cresc` und in der C-Laufzeit mit derselben eigenen Suche (R-13.43). Test: `l223_program_search.cres`; er schaltet die Umgebungsvariable `NoDefaultCurrentDirectoryInExePath` ab, die den alten Fehler verdeckte.
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi; cresc richtig)
- Regel/Stelle: R-13.43, Cres Standard Library.de.md:756 („Ein Name ohne Pfadtrenner wird im Suchpfad des Systems gesucht (`PATH`; …)“); Ursache `cres_rt.c:5308`, `10528`
  (`CreateProcessW(NULL, …)` mit der Suchreihenfolge von Windows)
- Programm: `d4/prog/pl.cres`: `print(Process::run(args[0], [], "", null).output.trim());` in einem Verzeichnis, in dem eine fremde `hostname.exe` liegt
- Erwartet: Das Programm aus `PATH`; ein Programm, das nur im Arbeitsverzeichnis liegt, wird nicht gefunden (`IOException`).
- Beobachtet: cresc startet `hostname` aus `PATH` und wirft für das nur lokal vorhandene Programm `IOException`; cresi und nativ starten beide Male die
  Datei aus dem Arbeitsverzeichnis. Ein Programm, das in einem fremden Ordner läuft und `git` oder `cl` aufruft, führt so eine untergeschobene `git.exe` aus.
  (Nur wenn die Umgebungsvariable `NoDefaultCurrentDirectoryInExePath` gesetzt ist, entfällt das Arbeitsverzeichnis; das Verzeichnis des Programms bleibt.)
- Vorschlag/Frage: `PATH` selbst durchsuchen und den gefundenen Pfad übergeben; dann stimmen auch `crescc`/`cresi` selbst (sie rufen `cl` ohne Pfad).

<a id="pb-228"></a>
#### PB-228 Kindprozesse erben alle offenen Dateien des Programms

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Ein Kindprozess erbt nur seine drei Ströme: unter Windows über eine Liste der vererbten Handles, unter POSIX mit `O_CLOEXEC` für alle Dateien, Pipes und Sockets (R-13.43). Test: `l224_children_inherit_only_streams.cres`.
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi; cresc richtig), Lücke in der Regel
- Regel/Stelle: R-13.43, R-13.63, R-13.132 („bleibt bis zur Freigabe offen“), R-13.19; Ursache: Dateien werden mit `_wfopen`/`_wopen` vererbbar geöffnet
  (`cres_rt.c`, `u_fopen`, `create_new`), und `CreateProcessW(…, TRUE, …)` vererbt alle Handles (`cres_rt.c:5308`, `10528`). Unter Linux ebenso (ohne `O_CLOEXEC`): `ls -l /proc/self/fd` im Kind zeigt die temporäre Datei der `SaveFile`, den offenen `FileWriter` und die Zwischendateien von `run`.
- Programm:
```cres
using cres.process.Process; using cres.process.Child; using cres.io.File; using cres.io.SaveFile;
i32 main(string[] args) {
    File::writeText("z13.txt", "alt");
    own Child? c = null;
    {
        SaveFile s = SaveFile::open("z13.txt");
        s.writeText("neu");
        c = Process::start("ping", ["-n", "4", "127.0.0.1"], null);
        try { s.commit(); print("commit"); } catch (IOException e) { print("commit IOException"); }
    }
    print("Ziel da: " + File::exists("z13.txt").toString());
    if (c != null) { c.kill(); discard c.wait(); }
    return 0;
}
```
- Erwartet: `commit`, `Ziel da: true` – der Kindprozess bekommt nur seine drei Ströme.
- Beobachtet: cresc `commit`, `Ziel da: true`. cresi und nativ: `commit IOException`, `Ziel da: false` – das Kind hält die temporäre Datei offen,
  das Umbenennen scheitert, und mit PB-208 ist auch der alte Inhalt weg. Ebenso lässt sich eine Datei nach Freigabe ihres `FileWriter` nicht löschen,
  solange ein vorher gestarteter Prozess läuft (cresc `deleted`, sonst `delete IOException`). In einem Programm mit mehreren Threads genügt es,
  dass ein anderer Thread irgendwann einen Prozess startet.
- Vorschlag/Frage: Dateien mit `N` in der Betriebsart (`_wfopen(…, L"rbN")`), `_O_NOINHERIT` bzw. `O_CLOEXEC` öffnen oder die Liste der vererbten Handles
  festlegen (`PROC_THREAD_ATTRIBUTE_HANDLE_LIST`); in R-13.43 sagen, was ein Kind erbt. Sockets erbt es in keiner Umsetzung (geprüft).

<a id="pb-229"></a>
#### PB-229 `Env::set` und `Env::unset` beenden das Programm bei langen Namen oder Werten

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** `Env::set` und `unset` rufen unter Windows `SetEnvironmentVariableW`; Namen und Werte bis 32.767 Einheiten gehen, darüber gibt es eine `ArgumentException` (R-13.107). Test: `l225_environment_limits.cres`.
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi; cresc richtig)
- Regel/Stelle: R-13.107, Cres Standard Library.de.md:1320 („Namen und Werte … beliebiger Text ohne NUL-Zeichen; `Env::set`, `get`, `unset` und `vars` erhalten ihn unverändert“);
  Ursache `cres_rt.c:8397` (`_wputenv_s` ruft ab 32767 UTF-16-Einheiten den „invalid parameter handler“ der C-Laufzeit, statt einen Fehler zu liefern)
- Programm:
```cres
using cres.env.Env; using cres.text.Text;
i32 main(string[] args) {
    string big = Text::repeat("x", 32767);
    try { Env::set("LB_BIG", big); print("ok " + ((Env::get("LB_BIG") ?? "") == big).toString()); }
    catch (Exception e) { print("Exception"); }
    return 0;
}
```
- Erwartet: `ok true` (cresc), mindestens aber eine Ausnahme, die sich fangen lässt.
- Beobachtet: cresc `ok true`. cresi und nativ (debug und release) enden mit Exit-Code 3221226505 (0xC0000409) ohne jede Meldung; `catch` greift nicht.
  Mit 32766 Zeichen geht es. Dasselbe bei einem Namen mit 40000 Zeichen in `set` und in `unset` (`get` liefert dort richtig `null`).
- Vorschlag/Frage: `SetEnvironmentVariableW` benutzen (oder die Länge vorher prüfen) und `get` aus derselben Umgebung lesen; eine Obergrenze gehört in R-13.107.

<a id="pb-230"></a>
#### PB-230 Windows-Konsole: nativ und in `cresi` erscheinen Umlaute als Zeichensalat, und über die Tastatur eingegebene Zeichen außerhalb von ASCII gehen verloren

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Ist ein Strom unter Windows eine Konsole, schreibt und liest die C-Laufzeit in UTF-16 (`WriteConsoleW`, `ReadConsoleW`), ohne die Codeseite zu ändern; umgeleitet bleiben es Bytes (R-13.21). Kein Konformitätstest kann das zeigen; `check.py cli` und `check.py native` prüfen es in einer eigenen unsichtbaren Konsole mit Codeseite 850 (`.github/scripts/system_check.py`).
- Schwere: **schwer** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, damit auch `cresi` und `crescc`); Umsetzungen verschieden
- Regel/Stelle: R-13.21 (`print(text)` schreibt `text`, `Console::readLine()` liefert die Zeile), R-12.4. Ursache: `cres-compiler/runtime/cres_rt.c:12075–12081` (`rt_main` setzt nur den Binärmodus; weder `SetConsoleOutputCP(CP_UTF8)`/`SetConsoleCP` noch `WriteConsoleW`/`ReadConsoleW`), `rt_print` (`cres_rt.c:3435–3441`) und `console_read_line` schreiben und lesen Bytes in UTF-8, die Konsole deutet sie nach ihrer Codeseite (Voreinstellung auf einem deutschen Windows: 850). cresc benutzt die Rust-Bibliothek, die an einer Konsole in UTF-16 schreibt und liest.
- Programm (in einem Konsolenfenster ohne Umleitung starten, dann `äß€` eingeben):
```
using cres.io.Console;
i32 main(string[] args) {
    print("äöü ß € Σ");
    Console::error("fehler: ä");
    string? s = Console::readLine();
    if (s != null) {
        string r = "";
        for (char c : s) { r = r + cast<i64>(c).toString() + " "; }
        print("gelesen: " + r);
    }
    return 0;
}
```
- Erwartet: `äöü ß € Σ`, `fehler: ä`, `gelesen: 228 223 8364`.
- Beobachtet (eigene unsichtbare Konsole, Codeseite 850, Bildschirmpuffer ausgelesen): cresc richtig; nativ und cresi zeigen `├ñ├Â├╝ ├ƒ Ôé¼ ╬ú` und lesen `65533 65533 63`, also zweimal U+FFFD und `?`. Umgeleitet in eine Datei oder Pipe ist alles richtig, deshalb fällt es in keinem Test auf. In derselben Ausgabe steht nativ die Fehlerausgabe vor der Standardausgabe (PB-134).
- Vorschlag: Wenn `stdout`/`stderr`/`stdin` eine Konsole ist (`GetConsoleMode`), in UTF-16 umwandeln und `WriteConsoleW`/`ReadConsoleW` benutzen. `SetConsoleOutputCP(65001)` allein genügt für die Eingabe nicht und verändert die Konsole des Benutzers über das Programmende hinaus.

<a id="pb-231"></a>
#### PB-231 `cmd.exe` mit Pfad lässt sich nativ nicht starten: der Programmpfad behält `/`

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Der Programmpfad steht in der Kommandozeile mit `\`. Dabei behoben: Unter Linux löste die Laufzeit `..` im Programmpfad im Text auf und startete hinter einem Verweis eine andere Datei, als `File` unter demselben Pfad liest. Test: `l226_program_paths.cres`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ, cresi; cresc richtig)
- Regel/Stelle: R-13.20 („die Bibliothek wandelt auf Windows um“), R-13.43; Ursache `cres_rt.c:8326` (`normalize_path` macht aus jedem Trenner `/`, der Pfad geht so in die Kommandozeile)
- Programm:
```cres
ProcessResult r = Process::run("C:\\Windows\\System32\\cmd.exe", ["/c", "echo hallo"], "", null);
print(r.exitCode.toString() + " [" + r.output.trim() + "]");
```
- Erwartet: `0 [hallo]`
- Beobachtet: cresc `0 [hallo]`; cresi und nativ `1 []` (cmd meldet „Syntaxfehler“), mit `/` wie mit `\` im Quelltext. `cmd.exe` liest seinen eigenen
  Programmpfad `C:/Windows/…` als Schalter; dasselbe trifft jede Kopie von `cmd.exe` und Programme, die ihre Kommandozeile selbst zerlegen.
- Vorschlag/Frage: den Programmpfad vor `CreateProcessW` auf `\` umstellen.

<a id="pb-232"></a>
#### PB-232 Kommandozeilenargumente und Umgebungsvariablen mit ungültigem UTF-8: unter Linux entsteht ein `string`, der kein UTF-8 ist; `cresc` bricht ab

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Argumente und Werte von Variablen bekommen U+FFFD, wo sie kein Text sind, auf jedem System; `cresc` bricht nicht mehr ab (R-12.8, R-13.107). Prüfung: `check.py cli` und `check.py native` (Teil `text`).
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ und `cresi` unter Linux; cresc überall) / Lücke
- Regel/Stelle: R-12.8 („als `string`-Werte in UTF-8“), R-4.18 (Folge von Unicode-Skalarwerten), R-4.1 (`char` ohne 0xD800 bis 0xDFFF; V-4.1: „weil ein ungültiges `char` UTF-8-Strings verderben würde“), R-13.107. Ursache: `cres-compiler/runtime/cres_rt.c:11958` (`rt_str_c(m->argv[i])` ohne Prüfung) und `cres_rt.c:8378` (`getenv` → `sv(v)`); Windows ersetzt in `w2u8` durch U+FFFD. cresc: `cresc/crates/cresc/src/main.rs:53` (`std::env::args()` bricht mit einem Rust-Panic ab).
- Programm: je Argument `length`, `byteLength`, die Zeichen mit `for (char c : a)` und `string::fromUtf8(a.bytes())`.
- Beobachtet unter Linux (WSL, gcc, ASan/UBSan ohne Befund): Argument `$'\xf0\x9f'`: `length` 1, aber zwei Schleifendurchläufe (`65533 65533`); `$'\xed\xa0\x80'`: ein `char` mit dem Wert 55296 (Surrogat); `string::fromUtf8(a.bytes())` wirft `FormatException` für die eigenen Bytes des Strings; `CRES_T=$'a\xffb'` ebenso ohne Meldung übernommen. Unter Windows ergibt ein einzelnes Surrogat nativ und in cresi U+FFFD, `cresc run f.cres <Argument>` endet mit `panicked at std\src\env.rs … Result::unwrap()`, Exit-Code 101.
- Vorschlag/Frage: ungültige Folgen wie unter Windows durch U+FFFD ersetzen und das in R-12.8 und R-13.107 sagen; cresc: `args_os` mit `to_string_lossy`.
- Verwandt: PB-239 (dieselbe Lücke bei Dateinamen aus `Dir::list`).

<a id="pb-233"></a>
#### PB-233 Linux: Warten mehrere Threads auf denselben `Child`, liefert `wait()` einen falschen Exit-Code

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Abholen und Merken des Exit-Codes stehen unter einer Sperre je Prozess (R-13.67). Test: `l228_many_threads_wait_for_one_child.cres`.
- Schwere: **mittel** · Betrifft: nativ
- Art: Implementierungsfehler (native Programme unter Linux; cresi benutzt dieselbe C-Laufzeit, dort nicht ausgeführt)
- Regel/Stelle: R-13.67, Cres Standard Library.de.md:1016 („liefert seinen Exit-Code wie `run` (R-13.43); weitere Aufrufe liefern denselben Wert“); Ursache `cres_rt.c:10693–10716` (`proc_poll`): `p->exited` und `p->code` haben keine
  Sperre. Holt ein Thread den Prozess mit `waitpid` ab, nachdem ein anderer `p->exited` schon geprüft hat, bekommt dessen `waitpid` `ECHILD`; er setzt `p->code = -1` und überschreibt den richtigen Wert für alle späteren Aufrufe.
- Programm:
```cres
using cres.process.Process; using cres.process.Child; using cres.sync.Thread; using cres.sync.Scope; using cres.sync.AtomicI64;
i32 main(string[] args) {
    AtomicI64 bad = AtomicI64::open(0);
    i32 late = 0;
    for (i32 i = 0; i < 500; i++) {
        Child c = Process::start("sh", ["-c", "exit 7"], null);     // Windows: "cmd", ["/c", "exit 7"]
        Thread::scope((mut Scope s) => {
            s.spawn(() => { if (c.wait() != 7) { discard bad.add(1); } });
            s.spawn(() => { if (c.wait() != 7) { discard bad.add(1); } });
            s.spawn(() => { if (c.wait() != 7) { discard bad.add(1); } });
            s.spawn(() => { if (c.wait() != 7) { discard bad.add(1); } });
        });
        if (c.wait() != 7) { late++; }
    }
    print("falsche Exit-Codes: " + bad.load().toString() + " von 2000, danach " + late.toString() + " von 500");
    return 0;
}
```
- Erwartet: `falsche Exit-Codes: 0 von 2000, danach 0 von 500`
- Beobachtet: Linux (WSL, gcc 13, `--release`-C) in drei Läufen 339 von 2000, danach 23 von 500; 194 von 2000, danach 8 von 500; 331 von 2000, danach 16 von 500. Der falsche Wert ist `-1`. Schon mit zwei wartenden Threads kommt es vor (2 von 300). Windows: cresc, cresi und nativ
  0 von 240 (dort liefert `GetExitCodeProcess` jedem Thread den richtigen Wert).
- ThreadSanitizer meldet dazu einen Wettlauf in `proc_settle` (`cres_rt.c:10684`, `p->settled` ohne Sperre), gerufen aus `proc_wait`. Laufen zwei Threads dort zugleich durch, könnten beide dieselbe Pipe schließen; das ist nur
  nach dem Quelltext möglich, in 6000 Versuchen unter Linux (die Hälfte mit gleichzeitigem Start der Threads) ließ es sich nicht beobachten.
- Vorschlag/Frage: Abholen und Merken des Exit-Codes unter eine Sperre je Prozess nehmen.

<a id="pb-234"></a>
#### PB-234 Linux: Schließt der Leser die Standardausgabe, beendet `SIGPIPE` das native Programm ohne Destruktoren

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Die Laufzeit schaltet `SIGPIPE` beim Programmstart ab; ein Kindprozess beginnt wieder mit der Vorgabe (R-13.136). Prüfung: `check.py cli` und `check.py native` (Teil `reader`).
- Schwere: **mittel** · Betrifft: nativ
- Art: Implementierungsfehler (native Programme unter Linux), Lücke bei `print`
- Regel/Stelle: V-13.56, Cres Design Decisions.de.md:460 („unter POSIX ist `SIGPIPE` für das Programm abgeschaltet“); R-13.136, Cres Standard Library.de.md:1533 (`Console::output()` ist ein `ByteWriter`, Schreibfehler sind eine `IOException`);
  Ursache `cres_rt.c:10566` (`proc_spawn`) und `:10987` (`net_init`): `signal(SIGPIPE, SIG_IGN)` steht nur dort, also erst nach dem ersten `Process::start` oder der ersten Benutzung des Netzes
- Programm:
```cres
using cres.io.Console; using cres.io.ConsoleWriter; using cres.io.SaveFile; using cres.process.Process; using cres.process.Child;
class G { public: constructor() { } destructor() { Console::error("aufgeraeumt"); } }
i32 main(string[] args) {
    G g = new G();
    SaveFile offen = SaveFile::open("offen.txt");
    if (args.length > 0) { Child c = Process::start(args[0], [], null); discard c.wait(); }
    string line = "0123456789012345678901234567890123456789012345678901234567890123456789\n";
    ConsoleWriter w = Console::output();
    try { for (i32 i = 0; i < 20000; i++) { w.writeBytes(line.bytes()[0..]); } w.flush(); }
    catch (IOException e) { Console::error("IOException [" + e.path + "]"); }
    return 7;
}
```
  Aufruf: `./prog | head -c 10` und `./prog true | head -c 10`
- Erwartet: beide Male `IOException [stdout]`, `aufgeraeumt`, Exit-Code 7 (so unter Windows in allen drei Umsetzungen)
- Beobachtet (Linux, nativ): ohne Argument endet das Programm durch Signal 13, ohne Meldung; der Destruktor läuft nicht, die Temporärdatei `.cres-save-….tmp` der offenen `SaveFile` bleibt liegen. Mit Argument, also nach `Process::start`, kommt
  `IOException [stdout]`, `aufgeraeumt`, Exit-Code 7. Ebenso nach `TcpListener::bind`; nach `Process::run` dagegen weiter Signal 13. Bei `print` statt `writeBytes` dasselbe: Signal 13 oder, nach `start`, stilles
  Schreiben ins Leere (siehe PB-183).
- Vorschlag/Frage: `SIGPIPE` einmal beim Programmstart abschalten.

<a id="pb-235"></a>
#### PB-235 `Process::run` kehrt verschieden zurück, wenn der Prozess Kindprozesse hinterlässt

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** `Process::run` endet in allen Umsetzungen mit dem gestarteten Prozess; `cresc` sammelt die Ausgabe dafür wie die C-Laufzeit in temporären Dateien (R-13.43). Test: `l229_run_ends_with_its_process.cres`. Der Testlauf von `crescc` verließ sich darauf, dass `run` auch auf hinterlassene Prozesse wartet: Hielt einer das Arbeitsverzeichnis noch fest, brach unter Windows der ganze Lauf ab. Jeder Lauf bekommt jetzt ein neues Verzeichnis, und das Aufräumen versucht es mehrmals (`ConformanceTest.cres`).
- Schwere: **mittel** · Betrifft: verschieden
- Art: Lücke (Umsetzungen verschieden)
- Regel/Stelle: R-13.43, Cres Standard Library.de.md:752, 760 („wartet auf sein Ende“, „Standard- und Fehlerausgabe werden vollständig gesammelt“)
- Programm: `Process::run("cmd", ["/c", "start /b ping -n 5 127.0.0.1 & echo fertig"], "", null)`
- Beobachtet: cresi und nativ kehren sofort zurück, die Ausgabe von `ping` fehlt; cresc wartet etwa vier Sekunden, bis auch der Enkel die Pipe schließt, und
  liefert dessen Ausgabe mit. Startet der Prozess einen Dienst, der weiterläuft, kehrt `run` in cresc nie zurück.
- Vorschlag/Frage: festlegen, dass das Ende des Prozesses zählt und nicht das seiner Kinder.

<a id="pb-236"></a>
#### PB-236 Ein Kindprozess überlebt das Programm, wenn der Thread mit seinem `Child` gerade dessen Ausgabe liest

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Am Ende des Programms beendet die Laufzeit jeden Prozess, dessen `Child` noch nicht freigegeben ist, in allen drei Laufzeiten (R-13.68; in `cresi` seit der Korrektur von PB-252). Prüfung: `check.py cli` und `check.py native` (Teil `children`).
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke/Widerspruch
- Regel/Stelle: R-13.68 („einen Prozess, der sein `Child` überdauert, gibt es nicht … Während der Abwicklung nach einem Programmfehler (R-16.6) ruft die Freigabe selbst `kill()`“) gegen R-16.6/R-13.69 (ein Thread, der an einem Ende liest,
  hält ohne Abwicklung an, sein `Child` wird also nie freigegeben).
- Programm: Ein Thread startet einen Prozess, der 4 s läuft und dann eine Datei schreibt, und liest dessen Ausgabe; `main` ruft nach 1,2 s `fail`.
- Beobachtet: nativ und cresc enden nach 1,3 s mit Exit-Code 2; der Prozess läuft weiter und schreibt seine Datei (alle 6 Läufe). `cresi` gibt die Meldung aus und endet gar nicht, auch nicht nach dem Ende des Kindes (PB-252). Mit `Process::call` gestartete Prozesse beendet die Laufzeit in dieser Lage (Job bzw. `PR_SET_PDEATHSIG`).
- Frage: Soll die Laufzeit vor dem Ende nach R-16.6 alle noch laufenden `Child`-Prozesse beenden, oder soll R-13.68 die Ausnahme nennen?
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.process.Process;
using cres.process.Child;
using cres.process.ProcessReader;
class N { public: string s; constructor(string t) { this.s = t; } destructor() { print("~" + s); } }
i32 main(string[] args) {
    N m = new N("main");
    Thread t = Thread::spawn(own () => {
        Child c = Process::start("python", ["-c", "import time; time.sleep(4); open('orphan.txt','a').write('x')"], null);
        ProcessReader? r = c.takeOutput();
        if (r != null) { print("line " + (r.readLine() ?? "null")); }
    });
    Thread::sleep(1200);
    fail("stop");
}
```

<a id="pb-237"></a>
#### PB-237 `CommandLineParser`: Hilfe geht nach einem Fehler verloren, Deklarationen bleiben ungeprüft

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** `-h` und `--help` vor `--` gewinnen gegen jeden Argumentfehler; Schalternamen, die nie zutreffen könnten, und `isSet` mit einem nicht deklarierten Schalter werfen eine `ArgumentException` (R-13.22, eigene Festlegung). Test: `l230_command_line_help_and_declarations.cres`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke (alle drei gleich)
- Regel/Stelle: Cres Standard Library.de.md:299–301 („`-h` und `--help` setzen `helpRequested`“)
- Programm:
```cres
using cres.env.CommandLineParser; using cres.env.CommandLineResult;
i32 main(string[] args) {
    CommandLineParser p = new CommandLineParser("tool", "tut etwas");
    p.addPositional("eingabe");
    p.addFlag("--verbose", "mehr Ausgabe");
    p.addFlag("ohne", "ohne Striche"); p.addFlag("", "leer"); p.addFlag("--verbose", "doppelt"); p.addFlag("--help", "eigene Hilfe");
    for (string x : ["--nix --help", "--help --nix", "a b --help", "-5", "-"]) {
        CommandLineResult r = p.parse(x.split(" ")[0..]);
        print("(" + x + ") help=" + r.helpRequested.toString() + " err=" + (r.error ?? "null") + " pos=" + r.positional.length.toString() + " " + r.isSet("--tippfehler").toString());
    }
    return 0;
}
```
- Beobachtet: `--nix --help` und `a b --help` (ein Positionsargument ist deklariert) ergeben `helpRequested == false` und einen Fehler, `--help --nix` dagegen Hilfe ohne Fehler: Das erste Wort entscheidet, die Regel sagt das nicht. `-5` ist eine unbekannte Option,
  `-` ein Positionsargument. `isSet("--tippfehler")` für einen nie deklarierten Schalter liefert still `false`. `addFlag("verbose", …)` (ohne Striche), `addFlag("", …)`, doppelte Namen und ein eigenes `--help` nimmt der Parser an.

<a id="pb-238"></a>
#### PB-238 Umgebungsvariablen unter Windows: Groß- und Kleinschreibung der Namen

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Das Verhalten bleibt, R-13.103 beschreibt es jetzt: Unter Windows finden `get`, `set` und `unset` eine Variable in jeder Schreibweise, `vars()` enthält die vorhandene. Test: `l225_environment_limits.cres`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke (alle drei gleich)
- Regel/Stelle: R-13.103, R-13.107, Cres Standard Library.de.md:1275–1286, :1320
- Programm: `Env::set("Lb_Xy", "1"); Env::get("LB_XY")` → `1`, `Env::vars().get("LB_XY")` → `null`; `Env::set("LB_XY", "2")` ändert die vorhandene Variable, die weiter `Lb_Xy` heißt.
- Beobachtet: Unter Windows unterscheidet `get` die Schreibweise nicht, die `Map` aus `vars()` schon. Unter Linux sind es verschiedene Variablen. Keine Regel erwähnt das.

<a id="pb-239"></a>
#### PB-239 Linux: Texte vom System können ungültiges UTF-8 enthalten

- **Stand 24.12.2026: behoben, eingecheckt als f142956f.** Dateinamen aus `Dir::list` und `Dir::entries` bekommen U+FFFD, wo sie kein Text sind; ein `string` ist immer gültiges UTF-8 (R-13.20). Test: `l227_names_that_are_not_text.cres`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Implementierungsfehler (native Programme unter Linux), Lücke
- Regel/Stelle: R-4.18, Cres Types.de.md:140 („Ein `string` ist eine unveränderliche Folge von Unicode-Skalarwerten, intern UTF-8“); R-13.20, R-13.107 und die Argumente von `main` sagen nichts über Bytes, die kein UTF-8 sind;
  Ursache `cres_rt.c:11958` (Argumente), `:7934` (`Dir::list`), `:8377` (`Env::get`): Die Bytes werden ungeprüft übernommen.
- Programm, gestartet in einem Verzeichnis, das nur eine Datei mit den Namensbytes `61 FF 78` enthält (Python: `open(b"a\xffx", "w")`):
```cres
using cres.io.File; using cres.io.Dir;
i32 main(string[] args) {
    for (string n : Dir::list(".")) {
        print(n.length.toString() + " " + n.byteLength.toString() + " " + cast<ui32>(n[1]).toString() + " " + File::exists(n).toString());
        try { string t = string::fromUtf8(n.bytes()[0..]); print("gueltig"); } catch (FormatException e) { print("ungueltig"); }
        File::writeText("../t.txt", n);
        try { print(File::readText("../t.txt").length.toString()); } catch (FormatException e) { print("readText FormatException"); }
    }
    return 0;
}
```
- Beobachtet: `3 3 65533 true`, `ungueltig`, `readText FormatException`: `n[1]` ist U+FFFD, `n.bytes()` liefert aber `FF`. Dasselbe für `args` und `Env::get`. Eine Datei, in die ein solcher Text geschrieben wird, lässt sich mit
  `readText` nicht mehr lesen. Speicherfehler gibt es dabei nicht (ASan und UBSan still, auch bei abgeschnittenen Folgen am Ende). `File::exists(n)` findet die Datei. cresc ersetzt solche Bytes in `Dir::list` durch U+FFFD
  (`stdlib.rs:809`, `to_string_lossy`), findet die Datei dann aber nicht; `Env::vars` lässt den Eintrag dort weg (`:935`). cresc unter Linux nur gelesen, nicht ausgeführt.
- Vorschlag/Frage: festlegen, etwa Ersetzen durch U+FFFD (Name dann nicht mehr zu öffnen) oder `Dir::list` mit Ausnahme.
- Verwandt: PB-232 (Argumente und Umgebung).

### F5 Netz und TLS

<a id="pb-240"></a>
#### PB-240 Zwei Threads eines Bereichs lesen aus derselben Verbindung: Speicherfehler, falsche Daten, Hänger

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Je Verbindung gibt es ein Recht zu lesen und eines zu schreiben; ein Lesevorgang ist im Ganzen unteilbar (R-13.79). Gilt auch über TLS. Tests `l283`, `l284`; Belastungstest mit je zwei Lesern und Schreibern.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei, verschieden)
- Regel/Stelle: R-13.70, Cres Standard Library.de.md:1110 („`TcpStream`, `TcpReader` … sind übertragbar (R-16.7) und intern synchronisiert wie die Enden eines `Child`“), R-16.12 (Threads eines
  Bereichs leihen lesend; `read`, `readLine`, `readAll` sind keine `mut`-Methoden); Ursache `cres_rt.c:11498–11620` (`net_fill`, `net_read`, `net_read_line`, `net_consume` ändern
  `c->buf`, `c->nbuf`, `c->cap` samt `realloc` ohne Sperre, dasselbe in `tls_feed`), `cresc/crates/cres-interp/src/net.rs` (`conn_fill`: `c.read.take()` ist beim zweiten Thread `None`,
  die Funktion meldet „fertig“, und `conn_read_line` dreht sich, ohne die Sperre der `World` abzugeben)
- Programm:
```cres
using cres.sync.Thread;
using cres.sync.Scope;
using cres.sync.AtomicI64;
using cres.net.TcpListener;
using cres.net.TcpStream;
class W {
public:
    static void work(TcpStream c, AtomicI64 sum, AtomicI64 n, AtomicI64 broken) {
        while (true) {
            string? l = c.readLine();
            if (l == null) { return; }
            try { discard sum.add(i64::parse(l)); discard n.add(1); } catch (FormatException e) { discard broken.add(1); }
        }
    }
}
i32 main(string[] args) {
    TcpListener l = TcpListener::bind("127.0.0.1", 0);
    i32 port = l.localAddress().port();
    AtomicI64 sum = AtomicI64::open(0);
    AtomicI64 n = AtomicI64::open(0);
    AtomicI64 broken = AtomicI64::open(0);
    Thread::scope((mut Scope s) => {
        s.spawn(() => {
            TcpStream a = l.accept();
            for (i64 i = 0; i < 20000; i++) { discard a.writeLine((100000 + i).toString()); }
        });
        TcpStream c = TcpStream::connect("127.0.0.1", port);
        Thread::scope((mut Scope t) => {
            t.spawn(() => { W::work(c, sum, n, broken); });
            t.spawn(() => { W::work(c, sum, n, broken); });
        });
    });
    print(n.load().toString() + " Zeilen, Summe richtig: " + (sum.load() == 2199990000).toString() + ", zerstoert: " + (broken.load() > 0).toString());
    return 0;
}
```
- Erwartet: `20000 Zeilen, Summe richtig: true` – oder, wenn das nicht gewollt ist, eine Ablehnung durch die Prüfer.
- Beobachtet: beide Prüfer nehmen das Programm an. cresi: Zugriffsverletzung (Exit-Code 3221225477). nativ debug: 20001 Zeilen, Summe falsch; release: 20000 Zeilen,
  Summe falsch; ein weiterer Lauf (debug) endete mit zerstörtem Speicher (Exit-Code 3221226356 = 0xC0000374). cresc: endlos (nach 60 s abgebrochen, auch die übrigen Threads stehen).
- Mit ASan (nativ debug und release): `negative-size-param: (size=-7)` in `net_consume` (`cres_rt.c:11557`), gerufen aus `net_read_line`.
- Vorschlag/Frage: Sperre je Leseende – oder die lesenden Methoden `mut` machen wie bei `ProcessReader` (R-13.62), dann lehnt der Prüfer solche Programme ab.

<a id="pb-241"></a>
#### PB-241 `accept`, `acceptWithin` und `receive` aus zwei Threads

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** `accept` und `receive` nehmen ohne zu blockieren und warten getrennt davon; Daten und Absender eines Datagramms kommen aus einem Aufruf. Wer leer ausgeht, behält seine Zeitgrenze. Tests `l285`, `l286`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (cresc bei Listener und UDP; nativ und cresi bei UDP)
- Regel/Stelle: R-13.70 („intern synchronisiert“), R-13.73, R-13.77 („liefert es mit seinem Absender“); Ursache `net.rs`, `accept_raw` und `net_receive` (`slot.take()`/`u.sock.take()` liefert dem
  zweiten Thread `None` → `null`); `cres_rt.c:11833–11870` (der Absender steht in `u->sender`, einem Feld des Sockets, und `receive` in `Net.cres` holt ihn erst danach mit `Sockets::sender(id)`)
- Programm 1 (UDP, `receive`):
```cres
using cres.sync.Thread;
using cres.sync.Scope;
using cres.net.UdpSocket;
using cres.net.Datagram;
i32 main(string[] args) {
    UdpSocket r = UdpSocket::bind("127.0.0.1", 0);
    UdpSocket a = UdpSocket::bind("127.0.0.1", 0);
    Thread::scope((mut Scope s) => {
        s.spawn(() => { Datagram d = r.receive(); print("empfangen " + d.data.length.toString()); });
        s.spawn(() => { Datagram d = r.receive(); print("empfangen " + d.data.length.toString()); });
        Thread::sleep(200);
        a.sendTo(r.localAddress(), "A".bytes()[0..]);
        a.sendTo(r.localAddress(), "B".bytes()[0..]);
    });
    return 0;
}
```
  Programm 2 (`acceptWithin`):
```cres
using cres.sync.Thread;
using cres.sync.Scope;
using cres.net.TcpListener;
using cres.net.TcpStream;
using cres.time.Duration;
i32 main(string[] args) {
    TcpListener l = TcpListener::bind("127.0.0.1", 0);
    i32 port = l.localAddress().port();
    Thread::scope((mut Scope s) => {
        s.spawn(() => { TcpStream? a = l.acceptWithin(Duration::ofSeconds(5)); print((a != null).toString()); });
        s.spawn(() => { TcpStream? a = l.acceptWithin(Duration::ofSeconds(5)); print((a != null).toString()); });
        Thread::sleep(300);
        TcpStream c = TcpStream::connect("127.0.0.1", port);
        TcpStream d = TcpStream::connect("127.0.0.1", port);
        Thread::sleep(300);
    });
    return 0;
}
```
  Programm 3 (passt der Absender zum Inhalt?):
```cres
using cres.sync.Thread;
using cres.sync.Scope;
using cres.sync.AtomicI64;
using cres.net.UdpSocket;
using cres.net.Datagram;
using cres.net.SocketAddress;
using cres.time.Duration;
class W {
public:
    static void work(UdpSocket r, i32 pa, AtomicI64 good, AtomicI64 bad) {
        while (true) {
            Datagram? d = r.receiveWithin(Duration::ofMillis(300));
            if (d == null) { return; }
            bool isA = cast<i64>(cast<ui8>(d.data[0])) == 65;
            bool fromA = d.sender.port() == pa;
            if (isA == fromA) { discard good.add(1); } else { discard bad.add(1); }
        }
    }
}
i32 main(string[] args) {
    UdpSocket r = UdpSocket::bind("127.0.0.1", 0);
    UdpSocket a = UdpSocket::bind("127.0.0.1", 0);
    UdpSocket b = UdpSocket::bind("127.0.0.1", 0);
    SocketAddress to = r.localAddress();
    i32 pa = a.localAddress().port();
    AtomicI64 good = AtomicI64::open(0);
    AtomicI64 bad = AtomicI64::open(0);
    Thread::scope((mut Scope s) => {
        s.spawn(() => { W::work(r, pa, good, bad); });
        s.spawn(() => { W::work(r, pa, good, bad); });
        for (i32 i = 0; i < 3000; i++) {
            a.sendTo(to, "A".bytes()[0..]);
            b.sendTo(to, "B".bytes()[0..]);
            if (i % 20 == 0) { Thread::sleep(1); }
        }
    });
    print("falsch zugeordnet: " + (bad.load() > 0).toString() + ", empfangen: " + (good.load() > 0).toString());
    return 0;
}
```
- Erwartet: `empfangen 1` zweimal; bei `accept`/`acceptWithin` nimmt jeder Thread eine Verbindung an; jedes Datagramm trägt seinen eigenen Absender.
- Beobachtet:
  - cresc: `receive()` endet mit `FailError: receive without a time limit returned null` (Exit-Code 2, der Text stammt aus der Bibliothek); `acceptWithin(5 s)` liefert dem zweiten Thread sofort `null`.
  - cresi und nativ: Empfangen zwei Threads, gehören Daten und Absender mitunter zu verschiedenen Datagrammen (`falsch zugeordnet: true`) – wer an `d.sender` antwortet, antwortet dem Falschen.
- Vorschlag/Frage: Absender zusammen mit den Daten zurückgeben; in cresc das zweite Warten hinter dem ersten einreihen.

<a id="pb-242"></a>
#### PB-242 Schließen mit ungelesenen Daten: Die Gegenseite verliert Daten, deren `write` schon `true` war

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Die Freigabe einer Verbindung mit ungelesenen Daten beendet die Schreibrichtung, liest höchstens eine Sekunde mit und schließt dann (eigene Festlegung, R-13.74). Test `l287`.
- Schwere: **mittel** · Betrifft: alle
- Art: Lücke
- Regel/Stelle: R-13.74, R-13.75, R-13.76 (Cres Standard Library.de.md:1118–1122): Sie beschreiben die Freigabe, nicht aber, was mit gesendeten Daten geschieht, wenn beim Schließen noch Empfangenes ungelesen ist.
- Programm: Der Server schreibt eine große Antwort und gibt den `TcpStream` frei, ohne die Zeile des Clients gelesen zu haben.
```cres
using cres.net.TcpListener;
using cres.net.TcpStream;
using cres.sync.Thread;
using cres.text.Text;
i32 main(string[] args) {
    TcpListener l = TcpListener::bind("127.0.0.1", 0);
    i32 port = l.localAddress().port();
    Thread t = Thread::spawn(own () => {
        TcpStream a = l.accept();
        Thread::sleep(100);
        print("geschrieben " + a.writeText(Text::repeat("0123456789", 30000)).toString());
    });
    TcpStream c = TcpStream::connect("127.0.0.1", port);
    discard c.writeLine("anfrage");
    t.join();
    string all = c.readAll();
    print("angekommen " + (all.length == 300000).toString());
    return 0;
}
```
- Erwartet: `geschrieben true`, `angekommen true` – oder ein Fehler auf einer der beiden Seiten
- Beobachtet: cresc, cresi, nativ (debug und release, auch unter Linux): `geschrieben true`, `angekommen false`, ohne Ausnahme. Alle schließen den Socket sofort, wegen der ungelesenen Zeile schickt das System RST statt FIN,
  und was der Client noch nicht abgeholt hat, ist verloren; `readAll` wertet den Abbruch als Ende (R-13.76). Eine kleine Antwort (30.000 Bytes) kam in allen Läufen an. Hat der Server die Zeile
  gelesen, kommt auch die große ganz an. Über TLS bekommt ein fremder Client in cresc und nativ `ConnectionResetError`, in cresi kam im selben Lauf alles an (Frage der Zeit); unter Linux nativ 81.920 von 300.000 Bytes.
- Vorschlag/Frage: Entweder beim Freigeben die Schreibrichtung beenden und kurz auslesen (wie es Webserver tun) oder in R-13.74 den Rat aufnehmen, vor dem Schließen bis zum Ende zu lesen. Ein Client kann eine abgebrochene
  Antwort derzeit nicht von einer vollständigen unterscheiden.

<a id="pb-243"></a>
#### PB-243 TLS 1.3 fehlt in nativen Programmen unter Windows

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** TLS 1.3 unter Windows über `SCH_CREDENTIALS`, sonst TLS 1.2. Geprüft gegen OpenSSL 3.5 (Python) in beiden Rollen, mit neuen Sitzungskarten und Schlüsselwechseln. Teil `tls` in `system_check.py`.
- Schwere: **mittel** · Betrifft: nativ, cresi
- Art: Implementierungsfehler (nativ und cresi unter Windows), Umsetzungen verschieden
- Regel/Stelle: R-13.82, Cres Standard Library.de.md:1168 („TLS 1.2 oder neuer“), R-13.83; Ursache `cres_tls.h`, `tls_client_new` (`SP_PROT_TLS1_2_CLIENT`) und `tls_srv_new` (`SP_PROT_TLS1_2_SERVER`):
  Beide erlauben ausschließlich 1.2, vermutlich wegen `SCHANNEL_CRED`, das 1.3 nicht kennt (dafür gibt es `SCH_CREDENTIALS`). Der Weg für Linux (OpenSSL) kann 1.3 (ausgeführt).
- Programm (Argument: Port; `ca.pem`, `localhost.pem` und `localhost.key` aus `conformance/tls`) gegen einen Server, der nur TLS 1.3 zulässt:
```cres
using cres.io.File; using cres.net.TcpStream; using cres.tls.Tls; using cres.tls.TlsConfig; using cres.tls.TlsException;
i32 main(string[] args) {
    TlsConfig c = TlsConfig::client(); c.trust(File::readText("ca.pem"));       // conformance/tls/ca.pem
    try { TcpStream s = Tls::connect("localhost", i32::parse(args[0]), c); print(s.readLine() ?? "null"); } catch (TlsException e) { print("TlsException " + e.message); }
    return 0;
}
```
```python
import socket, ssl
x = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); x.load_cert_chain("localhost.pem", "localhost.key"); x.minimum_version = ssl.TLSVersion.TLSv1_3
s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(); print(s.getsockname()[1])
t = x.wrap_socket(s.accept()[0], server_side=True); t.sendall(b"hallo\n"); t.close()
```
- Erwartet: Verbindung (cresc: `TLSv1.3`)
- Beobachtet: cresi und nativ `TlsException … TLS handshake failed (0x80090302)`. Umgekehrt überspringt `TlsListener.accept` Clients, die nur 1.3 sprechen, stillschweigend.
- Vorschlag/Frage: Server, die nur 1.3 anbieten, werden häufiger; mindestens die Einschränkung in R-13.82 nennen.

<a id="pb-244"></a>
#### PB-244 Zertifikatsketten: cresc lehnt sie ab, native Programme unter Windows senden nur das Blatt

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Server schicken ihre Zwischenzertifikate mit, und `cresc` nimmt Ketten an. Test `l289`.
- Schwere: **mittel** · Betrifft: verschieden
- Art: Implementierungsfehler (cresc und nativ/cresi unter Windows, verschieden)
- Regel/Stelle: R-13.81, Cres Standard Library.de.md:1166 (`TlsConfig::server(certPem, keyPem)` „nimmt Zertifikatskette und privaten Schlüssel“); Ursache `cresc/crates/cres-interp/src/tls.rs` mit `native-tls` 0.2.18 (`imp/schannel.rs:134–140` nimmt das letzte
  Zertifikat als das eigene) und `cres_tls.h`, `tls_srv_new` (liest nur den ersten Block CERTIFICATE)
- Programm (Argument: Verzeichnis `conformance/tls`; der zweite Teil gehört zu PB-245):
```cres
using cres.io.File; using cres.net.TcpStream; using cres.tls.TlsListener; using cres.tls.TlsConfig; using cres.tls.TlsException;
using cres.time.Duration; using cres.env.ElapsedTimer;
i32 main(string[] args) {
    string dir = args[0];          // conformance/tls
    string leaf = File::readText(dir + "/localhost.pem"); string ca = File::readText(dir + "/ca.pem"); string key = File::readText(dir + "/localhost.key");
    try { TlsListener l = TlsListener::bind("127.0.0.1", 0, TlsConfig::server(leaf + ca, key)); print("Kette: gebunden"); } catch (TlsException e) { print("Kette: " + e.message); }
    TlsListener l = TlsListener::bind("127.0.0.1", 0, TlsConfig::server(leaf, key));
    TcpStream stumm = TcpStream::connect("127.0.0.1", l.localAddress().port());     // verbindet sich und schweigt
    ElapsedTimer t = new ElapsedTimer();
    TcpStream? s = l.acceptWithin(Duration::ofMillis(500));
    print("acceptWithin(500 ms): " + (s == null ? "null" : "verbunden") + " nach etwa " + ((t.elapsed() + 500) / 1000).toString() + " s");
    return 0;
}
```
- Erwartet: Der Server startet und schickt beide Zertifikate.
- Beobachtet: cresc `TlsException 127.0.0.1:0: private key does not match the certificate` (auch bei zweimal demselben Blatt); cresi und nativ starten, der Client erhält aber nur ein Zertifikat. Mit einer Zwischenstelle, dem
  Normalfall im Netz, kann ein Client die Kette deshalb nicht prüfen. Kein Test bindet mit mehr als einem Zertifikat.
- Unter Linux (OpenSSL) schickt der native Server beide Zertifikate.

<a id="pb-245"></a>
#### PB-245 `TlsListener.acceptWithin` hält seine Zeitgrenze nicht ein

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Die Zeitgrenze von `acceptWithin` umfasst den Handshake; Handshakes laufen nebeneinander und gehen beim nächsten Aufruf weiter (R-13.83). Test `l288`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (alle drei)
- Regel/Stelle: R-13.83, Cres Standard Library.de.md:1170, R-13.73; Ursache `cresc/crates/cres-interp/src/tls.rs`, `tls_accept` (Grenze für den Handshake ist immer `ACCEPT_HANDSHAKE` = 10 s, die Zeitgrenze des Aufrufs gilt nur für das Warten
  auf die Verbindung), nativ gleich gebaut
- Programm: zweiter Teil des Programms in PB-244: `l.acceptWithin(Duration::ofMillis(500))`, während ein Client sich verbindet und schweigt
- Erwartet: `null` nach etwa 500 ms
- Beobachtet: `null` nach 10 s (cresc, cresi, nativ). Ohne Client kommt `null` nach 0,5 s. Ein einzelner schweigender Client hält einen Server, der mit `acceptWithin` nebenbei anderes erledigt, je Verbindung 10 s auf.
- Unter Linux ebenso 10 s.

<a id="pb-246"></a>
#### PB-246 Linux: `peerAddress()` wirft, sobald die Gegenseite die Verbindung abgebrochen hat

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Die Adresse der Gegenseite wird beim Verbinden gemerkt. Test `l290`. Er besteht auch unter Linux, wo der Befund auftrat.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Lücke, Systeme verschieden
- Regel/Stelle: R-13.72, Cres Standard Library.de.md:1114 („`localAddress()` und `peerAddress()` liefern die Adressen beider Seiten der Verbindung“, keine Ausnahme genannt); Ursache `cres_rt.c:11712` (`getpeername` erst beim Aufruf)
- Programm:
```cres
using cres.net.TcpListener; using cres.net.TcpStream; using cres.net.NetException; using cres.sync.Thread;
i32 main(string[] args) {
    TcpListener l = TcpListener::bind("127.0.0.1", 0);
    TcpStream c = TcpStream::connect("127.0.0.1", l.localAddress().port());
    { TcpStream a = l.accept(); discard c.writeText("ungelesen"); Thread::sleep(50); }
    Thread::sleep(50);
    print("[" + c.readAll() + "]");
    try { print((c.peerAddress().port() == l.localAddress().port()).toString()); } catch (NetException e) { print("NetException"); }
    try { print(c.localAddress().address().isLoopback().toString()); } catch (NetException e) { print("NetException"); }
    return 0;
}
```
- Beobachtet: Windows (alle drei) `[]`, `true`, `true`; Linux nativ `[]`, `NetException`, `true`. `localAddress()` geht auf beiden. Ein Server, der nach dem Lesen protokolliert, wer verbunden war, bekommt so bei jedem Abbruch eine Ausnahme.
- Vorschlag/Frage: Adresse beim Verbinden und Annehmen merken oder die Ausnahme in R-13.72 nennen.

<a id="pb-247"></a>
#### PB-247 TLS: Nach `shutdownWrite()` kann eine OpenSSL-Gegenseite nicht mehr antworten

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** `shutdownWrite()` sendet `close_notify`, bevor es die Schreibrichtung beendet (R-13.84). Test `l291`, Teil `tls` in `system_check.py`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Ungenauigkeit/Frage (alle drei gleich)
- Regel/Stelle: R-13.84, Cres Standard Library.de.md:1172 (`shutdownWrite` beendet die Schreibrichtung, damit die Gegenseite noch antworten kann)
- Programm (Argument: Port) gegen einen Python-Server (OpenSSL 3), der bis zum Ende liest und dann antwortet:
```cres
using cres.io.File; using cres.net.TcpStream; using cres.tls.Tls; using cres.tls.TlsConfig; using cres.tls.TlsException;
i32 main(string[] args) {
    TlsConfig c = TlsConfig::client(); c.trust(File::readText("ca.pem"));       // conformance/tls/ca.pem
    TcpStream s = Tls::connect("localhost", i32::parse(args[0]), c);
    print(s.writeText("frage\n").toString());
    s.shutdownWrite();
    try { print("[" + s.readAll() + "]"); } catch (TlsException e) { print("TlsException " + e.message); }
    return 0;
}
```
```python
import socket, ssl
x = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); x.load_cert_chain("localhost.pem", "localhost.key")
s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(); print(s.getsockname()[1])
t = x.wrap_socket(s.accept()[0], server_side=True)
while t.recv(100): pass
t.sendall(b"hallo\n"); t.close()
```
- Erwartet: `true` und die Antwort `hallo`
- Beobachtet: Es wird nur der TCP-Weg halb geschlossen, kein `close_notify` geschickt. Der Server sieht das Ende, sein `send` scheitert aber mit `SSLEOFError: EOF occurred in violation of protocol`; der Client bekommt
  `TlsException … could not decrypt`.
- Unter Linux (OpenSSL auf beiden Seiten) ebenso.
- Vorschlag/Frage: vor dem Halbschließen `close_notify` senden (TLS 1.3 erlaubt danach weiteres Lesen).

<a id="pb-248"></a>
#### PB-248 TLS: kleine Unterschiede zwischen den Umsetzungen

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Alle vier Unterschiede: Ein unlesbarer Block in `trust` scheitert beim Verbinden, Anker sind nur selbst unterschriebene Zertifikate, Text vor dem Schlüssel ist erlaubt, richtige Daten vor einem beschädigten Datensatz werden noch geliefert (R-13.81, R-13.85). Test `l292`; der beschädigte Datensatz nur mit einer Probe außerhalb der Tests.
- Schwere: **niedrig** · Betrifft: verschieden
- Art: Umsetzungen verschieden
- Regel/Stelle: R-13.81, R-13.82, R-13.85
- Programm (Argument: Verzeichnis `conformance/tls`):
```cres
using cres.io.File; using cres.net.TcpStream; using cres.sync.Thread; using cres.time.Duration;
using cres.tls.Tls; using cres.tls.TlsListener; using cres.tls.TlsConfig; using cres.tls.TlsException;
class T {
public:
    static void go(string name, string cert, string key, string trust) {
        try {
            TlsListener l = TlsListener::bind("127.0.0.1", 0, TlsConfig::server(cert, key));
            i32 port = l.localAddress().port();
            Thread t = Thread::spawn(own () => { TcpStream? s = l.acceptWithin(Duration::ofSeconds(2)); if (s != null) { discard s.writeText("hallo\n"); string rest = s.readAll(); } });
            TlsConfig c = TlsConfig::client();
            c.trust(trust);
            try { TcpStream s = Tls::connect("localhost", port, c); print(name + ": " + (s.readLine() ?? "null")); } catch (TlsException e) { print(name + ": Client TlsException"); }
        } catch (TlsException e) { print(name + ": Server " + e.message); }
    }
}
i32 main(string[] args) {
    string dir = args[0];          // conformance/tls
    string leaf = File::readText(dir + "/localhost.pem"); string ca = File::readText(dir + "/ca.pem"); string key = File::readText(dir + "/localhost.key");
    T::go("richtig", leaf, key, ca);
    T::go("trust kaputt + gut", leaf, key, "-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----\n" + ca);
    T::go("trust = Blatt", leaf, key, leaf);
    T::go("Kommentar vor dem Schluessel", leaf, "# Kommentar\n" + key, ca);
    return 0;
}
```
- Beobachtet (Windows):
  1. `trust` mit einem kaputten und einem guten Block: cresc `TlsException`, cresi und nativ überspringen den kaputten.
  2. `trust` auf das Blattzertifikat selbst statt auf eine Stelle: cresc nimmt die Verbindung an, cresi und nativ `certificate is not trusted`.
  3. Schlüsseltext mit einer Leerzeile, einem Kommentar oder einem BOM vor `-----BEGIN PRIVATE KEY-----`: cresc `not a PKCS#8 key`, cresi und nativ nehmen ihn. Ebenso eine PEM-Datei, die Schlüssel und Zertifikat enthält.
  4. Kommt eine richtige Zeile zusammen mit einem beschädigten Datensatz an, werfen cresi und nativ sofort, und die Zeile ist verloren; kommt der beschädigte Datensatz etwas später, liefern sie die Zeile. In cresc war die Zeile immer da.
- Unter Linux nativ (OpenSSL): 1 wie cresc `TlsException`, 2 `TlsException`, 3 angenommen.

<a id="pb-249"></a>
#### PB-249 Leerer Rechnername

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Leere Rechnernamen und solche in eckigen Klammern sind eine `NetException` (R-13.71). Test `l293`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke
- Regel/Stelle: R-13.70, R-13.77
- Programm:
```cres
using cres.net.TcpListener; using cres.net.Dns; using cres.net.NetException;
i32 main(string[] args) {
    try { print("leer: " + (Dns::resolve("").length > 0).toString()); } catch (NetException e) { print("leer: NetException"); }
    try { TcpListener l = TcpListener::bind("[::1]", 0); print("gebunden"); } catch (NetException e) { print("NetException"); }
    return 0;
}
```
- Beobachtet (Windows, alle drei): `Dns::resolve("")` liefert die Adressen des eigenen Rechners statt einer Ausnahme, `TcpListener::bind("[::1]", 0)` bindet, obwohl die Klammern zur Schreibweise `host:port` gehören. Unter Linux werfen
  im nativen Programm beide `NetException`.

## Teil G – Threads und C-Anbindung

### G1 Threads

<a id="pb-250"></a>
#### PB-250 Nach einem Programmfehler in einem anderen Thread läuft ein wartender Thread weiter und sieht „Kanal geschlossen“, „Empfänger weg“, „Bereich fertig“

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Der Abbruch wird vor der Bedingung geprüft, auf die ein Thread wartet, auch am Ende von `Thread::scope` und bei der Freigabe von Handles. Tests `l76`, `l77`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (alle drei, je nach Wartestelle verschieden und nativ zufällig)
- Regel/Stelle: R-16.6 (Abbruchstellen `receive`, `send`, Methoden mit Zeitgrenze, `Select.wait()`, Ende von `Thread::scope`), V-16.9.
  Ursache: Die Warteschleifen prüfen zuerst die Bedingung und erst danach den Abbruch; die Abwicklung des fehlerhaften Threads
  gibt dessen Kanalende frei und macht die Bedingung wahr. Nativ `sync_send`/`sync_receive` (`cres_rt.c` ~9505–9548),
  `sync_receive_timed` (~9754), `sync_select_wait` (~9858), `sync_scope` (~9287, prüft `rt_cancel` nach dem Warten gar nicht);
  cresi `Sync.cres` `waitUntilWith`/`waitTimedWith` (~590–665: `ready` vor `cancel`); cresc `sync.rs` `wait_until`/`wait_timed`.
- Programm:
```
(Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(1);
Thread t = Thread::spawnWith(tx, own (own Sender<i64> s) => {
    discard s.send(1); Thread::sleep(200);
    i64[] v = []; discard s.send(v[3]);          // IndexError
});
print("first " + (rx.receive() ?? -1).toString());
i64? r = rx.receive();                            // hier wartet main
if (r == null) { print("sender is done, all data received"); }
print("still running");
```
- Erwartet: main wird in `receive` abgebrochen; nach „first 1“ kommt nur die Meldung `IndexError`, Exit-Code 2.
- Beobachtet: nativ in 21 von 40 Läufen zusätzlich „sender is done, all data received“ und „still running“; cresi immer; cresc nie
  (dort aber `Select.wait`, `receiveWithin` immer und das Bereichsende in 3 von 10 Läufen). Ebenso: `send` liefert `false`
  („receiver is gone“, nativ 20/40, cresi immer), `Select.wait()` meldet bereit (alle), `receiveWithin` kehrt mit `null` zurück (alle),
  Code nach `Thread::scope` läuft (nativ 5/40, cresc 3/10). Exit-Code am Ende ist 2, aber das Programm hält einen abgebrochenen
  Datenstrom für vollständig und kann bis zur nächsten Abbruchstelle danach handeln (Datei schreiben, bestätigen, …).
- Nachtrag Bereichsende: Scheitert ein Thread eines `Thread::scope`, läuft der Code direkt nach dem Bereich, bis ein Aufruf einer eigenen Methode (oder eine Abbruchstelle der Bibliothek) folgt.
  Eingebaute Aufrufe wie `File::writeText`, `File::delete` und `print` sind keine. `scope_marker_after_fatal`: Der Teil „copy“ scheitert mit `IndexError`, `main` schreibt danach trotzdem `done.txt` („all parts done“) –
  cresc und cresi immer, nativ debug 10/10, release 8/10. `scope_delete_after_fatal`: Die Quelldatei wird gelöscht, obwohl das Kopieren gescheitert ist – cresc und cresi immer, nativ 19/20.
  `join()` und `ThreadPool.wait()` brechen in derselben Lage richtig ab, die Freigabe eines `Thread`-Handles am Blockende nicht.
- Vorschlag: in allen Warteschleifen nach dem Aufwachen (und beim Eintritt) zuerst den Abbruch prüfen; am Bereichsende ebenso.
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;
i32 main(string[] args) {
    (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(1);
    Thread t = Thread::spawnWith(tx, own (own Sender<i64> s) => {
        discard s.send(1);
        Thread::sleep(200);
        i64[] v = [];
        discard s.send(v[3]);
    });
    print("first " + (rx.receive() ?? -1).toString());
    i64? r = rx.receive();
    // R-16.6: main war beim Programmfehler in receive und muss dort abgebrochen werden
    if (r == null) { print("sender is done, all data received"); }
    print("still running");
    return 0;
}
```
- Programm `scope_marker_after_fatal`, vollständig:
```
using cres.sync.Thread;
using cres.sync.Scope;
using cres.io.File;
class U { public: static void check() { print("done.txt: " + (File::exists("done.txt") ? "written" : "missing")); } }
class R { public: destructor() { print("done.txt: " + (File::exists("done.txt") ? "written" : "missing")); if (File::exists("done.txt")) { File::delete("done.txt"); } } }
i32 main(string[] args) {
    R r = new R();
    i64[] data = [1, 2, 3];
    { Thread::scope((mut Scope s) => { s.spawn(() => { i64 x = data[7]; print(x.toString()); }); });
      File::writeText("done.txt", "all parts done"); print("main goes on"); }
    U::check();
    return 0;
}
```
- Programm `scope_delete_after_fatal`, vollständig:
```
using cres.sync.Thread;
using cres.sync.Scope;
using cres.io.File;
class R { public: destructor() { print("source: " + (File::exists("source.txt") ? "still there" : "deleted")); } }
i32 main(string[] args) {
    R r = new R();
    File::writeText("source.txt", "data");
    Thread::scope((mut Scope s) => { s.spawn(() => { fail("copy failed"); }); });
    File::delete("source.txt");
    return 0;
}
```

<a id="pb-251"></a>
#### PB-251 Steckt `main` beim Programmfehler eines anderen Threads in einer Eingabe, einem C-Aufruf, beim Lesen von einem Prozess oder beim Schreiben ins Netz, endet das Programm nicht und meldet auch nichts

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Steckt der Thread von `main` in Eingabe, C oder einem Kindprozess, endet das Programm nach 200 ms Frist mit Meldung und Exit-Code 2. Tests `l75`, `l79`, Teil `input` in `system_check.py`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (alle drei Umsetzungen gleich)
- Regel/Stelle: R-16.6, dritter Punkt: „haben alle anderen Threads ihre Abwicklung beendet und steckt er noch in einem solchen Aufruf, hält er ohne Abwicklung an; dann endet das Programm mit der Meldung des ersten Programmfehlers“;
  V-16.9 ebenso, R-13.69, R-13.79 („beim Schreiben … Jedes Warten ist eine Abbruchstelle“). Ursache: Nur `main` beendet das Programm und gibt die Meldung aus (`sync_end_main` in `cres_rt.c:11881`, `Sync::endThreads` in
  `interp/…/Sync.cres:973`, `end_threads` in `cres-interp/src/sync.rs:255`); steckt `main` selbst fest, tut es niemand. `net_send_all` (`cres_rt.c` um 11169) prüft während des Wartens den Abbruch nicht.
- Programm (die Eingabe muss offen und stumm bleiben):
```
using cres.sync.Thread;
using cres.io.Console;
i32 main(string[] args) {
    Thread t = Thread::spawn(own () => { Thread::sleep(300); fail("stop"); });
    string? l = Console::readLine();          // niemand tippt etwas
    return 0;
}
```
- Erwartet: Nach etwa 0,3 s `FailError: stop`, Exit-Code 2.
- Beobachtet: nativ (debug/release), cresi und cresc laufen nach 12 s noch, ohne eine Meldung auf der Fehlerausgabe; erst eine Eingabezeile beendet das Programm. Ebenso: `main` in einem C-Aufruf von 6 s (`c_main_thread_fails`:
  Ende nach 6,3 s), `main` in `ProcessReader.readLine()` eines stillen Kindes (Ende erst mit dem Kind), `main` in `TcpStream.writeText` an eine Gegenseite, die nicht liest (nach 15 s noch nicht beendet).
  Der umgekehrte Fall (Thread steckt, `main` scheitert) ist nativ und in cresc richtig. Kein Konformitätstest deckt diesen Punkt der Regel ab.
- Vorschlag: Der letzte Thread, der seine Abwicklung beendet, gibt Meldung und Exit-Code aus, wenn `main` extern ist; `net_send_all` in Stücken mit Abbruchprüfung wie das Lesen.
- Programm `c_main_thread_fails`, vollständig:
```
using cres.sync.Thread;
extern("demo") class C { public: static void d_sleep(i64 ms); }
class N { public: string s; constructor(string t) { this.s = t; } destructor() { print("~" + s); } }
i32 main(string[] args) {
    N m = new N("main");
    Thread t = Thread::spawn(own () => { N x = new N("thread"); Thread::sleep(300); fail("stop"); });
    C::d_sleep(6000); print("back");
    return 0;
}
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
void d_sleep(int64_t ms) { Sleep((DWORD)ms); }
```
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.net.TcpListener;
using cres.net.TcpStream;
class N { public: string s; constructor(string t) { this.s = t; } destructor() { print("~" + s); } }
i32 main(string[] args) {
    N m = new N("main");
    TcpListener l = TcpListener::bind("127.0.0.1", 0);
    TcpStream c = TcpStream::connect("127.0.0.1", l.localAddress().port());
    TcpStream s = l.accept();
    Thread t = Thread::spawn(own () => { Thread::sleep(1500); fail("stop"); });
    string big = "0123456789abcdef"; for (i64 j = 0; j < 20; j++) { big = big + big; }
    for (i64 i = 0; i < 40; i++) { if (!c.writeText(big)) { print("closed"); break; } }
    print("written");
    return 0;
}
```
- Dazu: Betroffen ist der übliche Aufbau von Diensten und Sprachservern: `main` liest Anfragen, Arbeiter rechnen. Stirbt ein Arbeiter an einem Programmfehler, bleibt das Programm stumm stehen. `Process::run` und `Process::call` nennt weder R-16.6 noch R-13.43; alle drei Umsetzungen warten nach dem Programmfehler auf das Ende des Prozesses.

<a id="pb-252"></a>
#### PB-252 `cresi`: nach einem Programmfehler bleibt der Prozess für immer stehen, wenn ein Thread in Eingabe oder C-Code steckt; Warten im Netz und auf Prozesse ist dort keine Abbruchstelle

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** `cresi` hat je Cres-Thread einen Thread des Wirts und kann Netz und Prozesse abbrechen. Die Ausnahme im Teil `children` von `system_check.py` ist entfallen. Tests `l74`, `l78`.
- Schwere: **mittel** · Betrifft: cresi
- Art: Implementierungsfehler (nur cresi)
- Regel/Stelle: R-16.6, R-13.69 („`wait()` und `waitWithin` sind Abbruchstellen“), R-13.79. Ursache 1: `Sync::shutdown` (`interp/…/Sync.cres:1027`) kehrt bei `w.external.length > 0` zurück und behält die Sperre des Interpreters; danach
  gibt `main` von `cresi` den `World` frei und damit die Handles in `hostThreads`, deren Freigabe nach R-16.4 auf den Thread wartet, der die Sperre nie bekommt. Ursache 2: `Dyn`-Aufrufe über `Native::invoke`
  (`Natives.cres:1613`) laufen in der Laufzeit des Wirts, deren `rt_cancel` vom Programmfehler des interpretierten Programms nichts weiß; `checkCancel` kommt erst nach der Rückkehr.
- Programm:
```
using cres.sync.Thread;
using cres.net.TcpListener;
i32 main(string[] args) {
    TcpListener l = TcpListener::bind("127.0.0.1", 0);
    Thread t = Thread::spawn(own () => { Thread::sleep(300); fail("stop"); });
    discard l.accept();
    return 0;
}
```
- Erwartet: Meldung und Exit-Code 2 nach etwa 0,3 s, wie nativ und in cresc.
- Beobachtet (cresi debug und release, je 2 Läufe):

| Lage | nativ, cresc | cresi |
|---|---|---|
| Thread in `Console::readLine()`, `main` scheitert | 0,4 s | Meldung erscheint, Prozess endet nicht (12 s) |
| Thread 6 s in einem C-Aufruf, `main` scheitert | 0,5 bis 1 s | Meldung erscheint, Prozess endet nie (25 s, also auch nach der Rückkehr aus C nicht) |
| Thread schläft in einem Rückruf aus C, `main` scheitert | 0,7 s | wie vorige Zeile |
| `main` in `accept()`, `readLine()` einer Verbindung, `UdpSocket.receive()`, Thread scheitert | 0,5 s | keine Meldung, Prozess endet nicht (25 s) |
| `main` in `Child.wait()` (Kind läuft 5 s), Thread scheitert | 0,8 s, Kind beendet | 5,4 s: wartet das Kind ab, ohne es zu beenden |

- Vorschlag: am Ende von `runVm` mit festhängenden Threads die Ausgabe leeren und den Prozess hart beenden (wie `abort_now`); für `Native::invoke` einen Abbruchschalter an den Wirt durchreichen oder in Stücken mit Zeitgrenze warten.
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.io.Console;
class N { public: string s; constructor(string t) { this.s = t; } destructor() { print("~" + s); } }
i32 main(string[] args) {
    N m = new N("main");
    Thread t = Thread::spawn(own () => { N x = new N("reader"); string? l = Console::readLine(); print("read " + (l ?? "null")); });
    Thread::sleep(300);
    fail("stop");
}
```
- Vollständiges Programm:
```
using cres.sync.Thread;
extern("demo") class C { public: static void d_sleep(i64 ms); }
class N { public: string s; constructor(string t) { this.s = t; } destructor() { print("~" + s); } }
i32 main(string[] args) {
    N m = new N("main");
    Thread t = Thread::spawn(own () => { N x = new N("c"); C::d_sleep(6000); print("back"); });
    Thread::sleep(300);
    fail("stop");
}
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
void d_sleep(int64_t ms) { Sleep((DWORD)ms); }
```
- Dazu: ebenso `Tls::connect(…)`, `TlsListener.accept()` und `ProcessWriter.write` an einen Prozess, der nicht liest.

<a id="pb-253"></a>
#### PB-253 `ThreadPool.wait()` (und `waitWithin`, Freigabe) wartet auch auf Aufgaben, die erst nach dem Aufruf angenommen werden

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Wie entschieden: R-16.26 angepasst. Nativ hob eine später angenommene Aufgabe die Zeitgrenze von `waitWithin` auf; auch das ist behoben. Test `l85`.
- Schwere: **mittel** · Betrifft: alle
- Art: Widerspruch Regel/Umsetzung (alle drei gleich)
- Regel/Stelle: R-16.26 „`wait()` wartet, bis jede bisher vom Pool angenommene Aufgabe geendet hat“. Umsetzung: Schleife bis
  `unfinished == 0` (`cres_rt.c` `sync_pool_wait` ~9357, `sync_pool_wait_timed` ~9809; `Sync.cres` `GROUP_DONE`; `sync.rs` `pool_wait`).
- Programm: Ein Thread des Bereichs leiht den Pool und nimmt während `pool.wait()` eine Aufgabe an, die
  auf einen Wert wartet, den main erst nach `wait()` sendet.
- Erwartet: `wait()` kehrt zurück, sobald die vorher angenommene Aufgabe geendet hat; Ausgabe „wait returned“, „end“.
- Beobachtet: alle drei `ThreadError: Deadlock`; mit fortlaufend neuen Aufgaben kehrt `wait()` nie zurück,
  `waitWithin(1 s)` liefert `false`, obwohl die bisherige Aufgabe nach 50 ms fertig war.
- Zusatz (Lesen, nicht erzwungen): nativ gibt `sync_pool_wait_timed` die Sperre frei und ruft dann `sync_pool_wait` ohne Zeitgrenze;
  eine dazwischen angenommene Aufgabe hebt die Zeitgrenze auf.
- Frage: Wortlaut („bis der Pool leer ist“) oder Umsetzung ändern?
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.sync.Scope;
using cres.sync.ThreadPool;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;
i32 main(string[] args) {
    ThreadPool pool = ThreadPool::open(4);
    (Sender<i64> go, Receiver<i64> goRx) = Channel<i64>::open(1);
    (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(1);
    pool.start(own () => { Thread::sleep(300); });
    Thread::scope((mut Scope s) => {
        s.spawn(() => {
            Thread::sleep(100);
            // nach dem Aufruf von wait() angenommen; endet erst, wenn main weiter ist
            pool.start(own () => { discard rx.receive(); });
        });
        pool.wait();
        print("wait returned");
        discard tx.send(1);
    });
    print("end");
    return 0;
}
```
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.sync.Scope;
using cres.sync.ThreadPool;
using cres.sync.AtomicBool;
using cres.time.Duration;
i32 main(string[] args) {
    ThreadPool pool = ThreadPool::open(4);
    AtomicBool stop = AtomicBool::open(false);
    pool.start(own () => { Thread::sleep(50); });
    Thread::scope((mut Scope s) => {
        s.spawn(() => {
            i64 n = 0;
            while (!stop.load() && n < 40) {
                pool.start(own () => { Thread::sleep(100); });
                Thread::sleep(50);
                n++;
            }
        });
        Thread::sleep(10);
        bool ok = pool.waitWithin(Duration::ofMillis(1000));
        print("ok " + ok.toString());
        stop.store(true);
    });
    print("end");
    return 0;
}
```

<a id="pb-254"></a>
#### PB-254 `RwLock.read` wartet schon auf einen nur wartenden Schreiber und meldet dadurch eine Verklemmung, die es nach R-16.42 nicht gibt

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Wie entschieden: Vorrang wartender Schreiber steht in R-16.42 und R-16.19. Test `l86`.
- Schwere: **mittel** · Betrifft: alle
- Art: Widerspruch Regel/Umsetzung (alle drei)
- Regel/Stelle: R-16.42 „`read(body)` wartet, bis kein Thread die Sperre zum Schreiben hält“, R-16.19. Umsetzung: Leser warten zusätzlich auf
  `writers_waiting == 0` (`cres_rt.c` `lock_acquire_read` ~10167; `Sync.cres` `LOCK_READ`; `sync.rs` `lock_acquire_read`).
- Programm: main hält `read` und wartet im Rumpf auf einen Wert, den Thread R nach seinem `read` sendet;
  Thread W wartet seit 200 ms in `write`.
- Erwartet: R darf lesen (niemand HÄLT zum Schreiben), main bekommt den Wert: „got 5“, „end“.
- Beobachtet: alle drei `ThreadError: Deadlock`, Exit-Code 2 (cresc/cresi geben vorher noch „got -1“ und „end“ aus, siehe PB-250).
- Frage: Vorrang wartender Schreiber in R-16.42 und R-16.19 aufnehmen (dann ist das Programm fehlerhaft) oder Leser durchlassen, solange
  andere lesen? Heute steht nur „eine Implementierung soll keinen Schreiber dauerhaft übergehen“.
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.sync.RwLock;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;
using cres.time.Duration;
class T { public: i64 n = 5; }
i32 main(string[] args) {
    RwLock<T> l = RwLock<T>::open(new T());
    RwLock<T> lw = l.clone();
    RwLock<T> lr = l.clone();
    (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(1);
    Thread? w = null;
    Thread? r = null;
    l.read((T t) => {
        w = Thread::spawn(own () => { lw.write((mut T q) => { q.n = 6; }); });
        Thread::sleep(200);
        r = Thread::spawn(own () => { discard tx.send(lr.read((T q) => q.n)); });
        i64? got = rx.receive();
        print("got " + (got ?? -1).toString());
    });
    print("end");
    return 0;
}
```

<a id="pb-255"></a>
#### PB-255 `Parcel<i64>` lässt sich nie öffnen

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** `Parcel` merkt sich in einem eigenen Feld, ob es gefüllt ist, statt es am Wert zu erkennen (R-13.94). Test `l48`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler (alle drei gleich)
- Regel/Stelle: R-13.94, Cres Standard Library.de.md:1184–1194 („trägt einen Wert beliebigen Typs …; `open` gibt ihn einmal heraus“); Ursache: Das leere Paket ist als `i64` im Feld `content` vermerkt, und `open` prüft nur die Art des Werts:
  `cres_rt.c:8263–8265` (`if (o->slots[0].tag == RT_I64) return rt_fatal(…)`), `cresc/crates/cres-interp/src/stdlib.rs:413–416`, `Natives.cres:253`
- Programm (Projekt mit `native: true`):
```cres
using cres.native.Parcel;
i32 main(string[] args) {
    Parcel<i64> p = Parcel<i64>::wrap(-1);
    print(p.open().toString());
    return 0;
}
```
- Erwartet: `-1`
- Beobachtet: cresc, cresi, nativ `NativeError: The parcel is empty`, Exit-Code 2. `Parcel<i32>`, `ui8`, `ui64`, `bool`, `f64`, `char`, `byte`, `string`, Tupel, Vektoren und Klassen gehen.

<a id="pb-256"></a>
#### PB-256 Zweiter Programmfehler (oder eine Exception aus einem Destruktor) beim Abwickeln des fehlerhaften Threads: nativ endet das Programm sofort, cresc und cresi wickeln die anderen Threads noch ab

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Ein zweiter Programmfehler beim Aufräumen beendet nur die Abwicklung seines Threads; gemeldet wird der erste (R-9.14, R-16.6). Test `l80`.
- Schwere: **mittel** · Betrifft: verschieden
- Art: Widerspruch mit Folgen (Umsetzungen weichen ab)
- Regel/Stelle: R-9.14 („Entsteht beim Aufräumen ein weiterer Programmfehler oder verlässt eine Exception einen Destruktor …, endet das Programm sofort“) gegen R-16.6 („beendet das Programm, nachdem
  jeder Thread abgewickelt ist“, „Weitere Programmfehler während der Abwicklung werden nicht gemeldet“) und V-16.9 („vorher wird jeder Thread abgewickelt“). Nativ `fatal_v` → `abort_now()` und
  `rt_cleanup_abort` → `abort_now()` (`cres_rt.c` um 646–728) beenden mit `_exit(2)`, ohne auf andere Threads zu warten.
- Programm:
```
using cres.sync.Thread;
class D { public: destructor() { print("~D"); fail("dtor"); } }
class N { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
i32 main(string[] args) {
    N n = new N("main");
    Thread t = Thread::spawn(own () => { D d = new D(); fail("first"); });
    t.join();
    return 0;
}
```
- Beobachtet: nativ (debug, release, ASan; 24 von 24 Läufen) `~D` und Ende; der Destruktor `~main` läuft nicht. cresc und cresi: `~D`, `~main`, Ende. Mit einem dritten Thread, der gerade schläft, laufen dessen Destruktoren nativ mal mit, mal nicht (nat-r 1 von 5 ohne `~w`). Meldung und Exit-Code sind überall gleich (`FailError: first`, 2).
- Frage: Gilt „sofort“ aus R-9.14 für den Thread oder für das Programm? R-16.6 sollte es sagen; danach nativ oder die Interpreter anpassen.

<a id="pb-257"></a>
#### PB-257 V-16.21 und V-16.17 gelten nicht, wenn mehrere Threads denselben Empfänger leihen

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Nur Wortlaut: V-16.17 und V-16.21 gelten, solange kein anderer Thread aus demselben Empfänger liest.
- Schwere: **niedrig** · Betrifft: Regel
- Art: Ungenauigkeit
- Regel/Stelle: V-16.21 („`wait()` gefolgt von `tryReceive()` ist deshalb ohne Wettlauf, solange der Thread, der `wait()` aufruft, den Empfänger besitzt oder leiht“), V-16.17 („eindeutig, weil nur der eine
  Empfänger Werte nimmt“). `receive`, `tryReceive` und `Select.wait` sind keine `mut`-Methoden; zwei Threads eines Bereichs dürfen `rx` und `sel` deshalb gleichzeitig leihen (R-16.12).
- Programm (zwei Bereichs-Threads: `sel.wait()`, dann `rx.tryReceive()`; ein Sender mit 20.000 Werten).
- Beobachtet: nativ liefert `tryReceive()` nach `wait()` in 23 von 24 Läufen mindestens einmal `null`, obwohl der Kanal offen ist; in cresc und cresi nicht beobachtet (dort läuft immer nur ein Thread).
- Vorschlag: „solange kein anderer Thread aus demselben Empfänger liest“. Oder `Receiver.receive`/`tryReceive` und `Select.wait` zu `mut`-Methoden machen, dann stimmt der Satz.
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.sync.Scope;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;
using cres.sync.Select;
using cres.sync.AtomicI64;
i32 main(string[] args) {
    (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(1);
    Select sel = Select::open();
    discard sel.add(rx);
    AtomicI64 nulls = AtomicI64::open(0);
    Thread p = Thread::spawnWith(tx, own (own Sender<i64> s) => { for (i64 i = 0; i < 20000; i++) { discard s.send(i); } });
    Thread::scope((mut Scope s) => {
        for (i64 k = 0; k < 2; k++) {
            s.spawn(() => {
                while (true) {
                    i64 idx = sel.wait();
                    i64? v = rx.tryReceive();
                    if (v == null) { if (rx.isClosed()) { break; } discard nulls.add(1 + idx); }
                }
            });
        }
    });
    p.join();
    print("spurious " + (nulls.load() > 0).toString());
    return 0;
}
```

<a id="pb-258"></a>
#### PB-258 Nach der Rückkehr aus einem C-Aufruf läuft ein abgebrochener Thread noch weiter

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Die Rückkehr aus einem C-Aufruf ist eine Abbruchstelle, ebenso `Process::run` und `Process::call`; der Prozess endet dann. Test `l294`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Implementierungsfehler (alle), kleiner Unterschied der Umsetzungen
- Regel/Stelle: R-16.6: Ein Thread, der in einem C-Aufruf steckt, „wird abgebrochen, wenn dieser Aufruf zurückkehrt“.
- Programm: `C::d_sleep(6000); print("back");`, während ein anderer Thread `fail` ruft.
- Beobachtet: `back` erscheint in allen drei Umsetzungen; abgebrochen wird erst am nächsten Methodenaufruf oder Schleifendurchlauf. Bei `Process::run` prüft die native Laufzeit nach der Rückkehr
  (`~main`, kein „ended“), cresi und cresc nicht: Sie geben „ended“ aus und lassen dann den Destruktor von `main` aus (Folge von PB-104).
- Vorschlag: nach jedem `extern`-Aufruf und `Process::run`/`call` einmal `rt_cancel_point()`.
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.process.Process;
using cres.process.ProcessResult;
class N { public: string s; constructor(string t) { this.s = t; } destructor() { print("~" + s); } }
i32 main(string[] args) {
    N m = new N("main");
    Thread t = Thread::spawn(own () => { Thread::sleep(500); fail("stop"); });
    ProcessResult r = Process::run("python", ["-c", "import time; time.sleep(5); open('alive3.txt','w').write('x')"], "", null);
    print("ended");
    return 0;
}
```

<a id="pb-259"></a>
#### PB-259 Zyklen aus Handles (ohne `shared`) werden nie freigegeben; die Exception eines Threads geht dabei still verloren

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Nur Wortlaut: Zyklen aus Handles werden nie freigegeben, wie Zyklen aus `shared`-Verweisen (R-16.4, R-12.11, Kernkalkül Abschnitt 5). Test `l89`.
- Schwere: **niedrig** · Betrifft: Regel
- Art: Ungenauigkeit
- Regel/Stelle: R-16.4 („Endete der Thread mit einer Ausnahme …, ist die Freigabe seines Handles ein Programmfehler“), R-16.20 (Begründung „weil jeder Thread zu einem Handle … gehört
  und die Freigabe der Handles … wartet“), R-16.39 („Der Zustand wird freigegeben, wenn das letzte Handle … freigegeben wird“); R-12.11 und Ownership-Kernkalkül Abschnitt 5 nennen als Leck nur
  „Zyklen aus `shared`-Verweisen“.
- Programm:
```
class H { public: Mutex<H>? self = null; destructor() { print("~H"); } }
i32 main(string[] args) {
    Mutex<H> m = Mutex<H>::open(new H());
    m.lock((mut H h) => { h.self = m.clone(); });
    print("end");
    return 0;
}
```
- Beobachtet (alle Umsetzungen gleich): `~H` läuft nie. Liegt ein Thread-Handle in einem Kanal, dessen Empfänger im selben Kanal liegt, endet das Programm mit Exit 0, obwohl der Thread mit einer
  Exception endete, die niemand abgeholt hat (R-16.4 verlangt `ThreadError`).
- Vorschlag: Zyklen über Handles in R-12.11, Kapitel 5 (Abschnitt 5) und R-16.4 nennen.
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;
class Item { public: Receiver<Item>? r = null; Thread? t = null; destructor() { print("~item"); } }
i32 main(string[] args) {
    (Sender<Item> tx, Receiver<Item> rx) = Channel<Item>::open(4);
    Item last = new Item();
    last.r = rx;
    last.t = Thread::spawn(own () => { Thread::sleep(50); throw new Exception("lost"); });
    discard tx.send(last);
    print("end");
    return 0;
}
```

<a id="pb-260"></a>
#### PB-260 `Channel::open` mit großer Kapazität: nativ „Internal error: out of memory“ (Exit 3), cresc/cresi laufen

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** Der Ring eines Kanals wächst mit den Werten, die er hält. R-16.14. Test: Kapitel 16, `l73`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Umsetzungen verschieden / Lücke (Obergrenze der Kapazität)
- Regel/Stelle: R-16.14. Ursache: nativ `calloc(cap * 16)` schon beim Öffnen (`cres_rt.c`, `Channel.open` in `native_sync` ~9621).
- Programm: `Channel<i64>::open(100000000000)`, ein `send`, ein `receive`.
- Erwartet: gleich in allen Umsetzungen; „1“.
- Beobachtet: nativ Exit 3 „Internal error: out of memory“, cresc/cresi „1“, Exit 0. „Kapazität praktisch unbegrenzt“ lässt sich so nicht ausdrücken.
- Vorschlag: Puffer wachsen lassen, oder eine Höchstkapazität mit `ThreadError` festlegen.
- Vollständiges Programm:
```
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;
i32 main(string[] args) {
    (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(100000000000);
    discard tx.send(1);
    print((rx.receive() ?? 0).toString());
    return 0;
}
```

<a id="pb-261"></a>
#### PB-261 `Thread::sleep` ohne weitere Threads schneidet nativ unter Windows auf 32 Bit Millisekunden ab

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** `Thread::sleep` wartet nativ in Schritten auf eine Frist der monotonen Uhr; sehr lange Dauern laufen nicht mehr über. Test `l87`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Implementierungsfehler (nur nativ, Windows)
- Regel/Stelle: V-16.10, R-16.32 („kehrt nicht vor `timeout` zurück“, „wartet `time`“). Ursache: `Sleep((DWORD)ms)` in `sync_sleep` (`cres_rt.c` ~9477)
  und `Sleep((DWORD)((ns + 999999) / 1000000))` in `sync_sleep_ns` (~9730; `ns + 999999` läuft nahe `i64::MAX` zusätzlich über).
- Programm: `Thread::sleep(4294967296); print("woke");` und `Thread::sleep(Duration::ofMillis(4294967296))`.
- Erwartet: schläft rund 49,7 Tage. Beobachtet: nativ sofort „woke“; mit Threads und in cresc/cresi richtig.
- Vollständiges Programm:
```
using cres.sync.Thread;
i32 main(string[] args) { Thread::sleep(4294967296); print("woke"); return 0; }
```

<a id="pb-262"></a>
#### PB-262 `cresi` ist mit vielen wartenden Threads sehr langsam

- **Stand 24.12.2026: behoben, eingecheckt als c5fd5db3.** Wartende Threads schlafen in `cresi`, bis sie gemeint sind; das Befundprogramm mit 300 Threads braucht 1,4 s samt Start. Test `l88`.
- Schwere: **niedrig** · Betrifft: cresi
- Art: Ungenauigkeit der Umsetzung (Tempo; keine Regel verletzt)
- Regel/Stelle: R-16.19; Ursache: `Sync.cres` `waitUntilWith` (~590–640) trägt sich bei jeder Änderung neu in `w.waiting` ein und kopiert und vergleicht die ganze Tabelle, sobald alle Threads warten. Jede Änderung weckt alle Threads.
- Programm: 300 Threads schlafen 100 ms und senden je einen Wert in einen Kanal der Kapazität 1.
- Beobachtet: nativ 0,6 bis 1,7 s, cresc ähnlich, cresi 13 s bis über 30 s.
- Vorschlag: wie nativ nur einen Zähler der Wartenden je Generation führen.
- Vollständiges Programm:
```
using cres.sync.Thread;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;
i32 main(string[] args) {
    (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(1);
    Thread[] ts = [];
    for (i64 i = 0; i < 300; i++) { Sender<i64> c = tx.clone(); ts.push(Thread::spawnWith(c, own (own Sender<i64> s) => { Thread::sleep(100); discard s.send(1); })); }
    i64 sum = 0;
    for (i64 i = 0; i < 300; i++) { sum += rx.receive() ?? 0; }
    print(sum.toString());
    return 0;
}
```

<a id="pb-263"></a>
#### PB-263 Meldung von `cresi` rät zu einem Schritt, der nichts ändert

- **Stand 24.12.2026: überholt.** Das Paket zur C-Anbindung hat die Meldung schon geändert; sie nennt jetzt nur noch `crescc run --interp`, das wirkt.
- Schwere: **niedrig** · Betrifft: cresi
- Art: Implementierungsfehler (Text)
- Regel/Stelle: R-15.20 (Interpreter).
- Beobachtet: `cresi run m1` → `NativeError: The C library "demo" is built from sources; run the program with crescc run --interp or build it with crescc build first`. Nach `crescc build` und
  `crescc build --release` kommt dieselbe Meldung; nur `crescc run --interp` legt die Bibliothek an, die `cresi` lädt.
- Vollständig, Projekt:
```
//-- cres.yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
native: true
nativeLibraries:
  - name: demo
    sources: [native/x.c]
//-- src/main.cres
extern("demo") class C { public: static i64 one(); }
i32 main(string[] args) { print(C::one().toString()); return 0; }
//-- native/x.c
#include <stdint.h>
int64_t one(void) { return 1; }
```

### G2 C-Anbindung

<a id="pb-264"></a>
#### PB-264 Zwei Projekte mit je einem Eintrag gleichen Namens in `nativeLibraries`: Aufrufe gehen still an die falsche C-Funktion oder der Bau scheitert

- **Stand 24.12.2026: behoben mit M64, eingecheckt als 0823c5f1.** Eine Bibliothek mit Eintrag ist durch Projekt und Name bestimmt (R-15.3, R-15.19); Objektdateien, gebaute Bibliotheken und die Tabellen der Laufzeiten richten sich danach. Nennt ein Projekt den Namen ohne Eintrag, meint es die Bibliothek des Systems. Direkt gebunden bleibt ein doppeltes Symbol ein Fehler des Binders (R-15.20); die Meldung nennt jetzt die Projekte. Tests: ch15 `l39`, `l40`, `l43`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei, verschieden) und Lücke
- Regel/Stelle: R-15.19 („Jeder Eintrag der Liste hat einen `name` … und gilt für die `extern`-Klassen und Handle-Typen des eigenen Projekts“), R-15.20 (gleiches Symbol zweier gebundener Bibliotheken: „der Binder meldet das als
  Fehler. `shared: true` an einer der beiden trennt sie“). Ursache nativ: `Toolchain.cres:912` nennt die Objektdatei `native_<Name>_<k>` ohne das Projekt; die der zweiten Bibliothek überschreibt die der ersten, und der Binder
  bekommt dieselbe Datei zweimal (`LNK4042`). In cresi, cresc und beim Binden gemeinsam genutzter Bibliotheken (`Toolchain.cres:239 nativeLibs`) gilt der Name allein als Schlüssel.
- Programm: Das Programm hängt von `acme.a` und `acme.b` ab. Beide haben in ihrer `cres.yaml` den Eintrag `- name: util` mit `sources: [native/util.c]`, eine nicht exportierte Klasse
  `extern("util") class U… { static i64 u_get(); }` und eine exportierte Klasse, die sie ruft. In `acme.a` liefert `u_get` 11, in `acme.b` 22. `main` gibt beide aus.
- Erwartet: `11 22`, oder der Fehler aus R-15.20 über das doppelte Symbol; mit `shared: true` an beiden sicher `11 22`.
- Beobachtet:

| Variante | nativ debug | nativ release | cresc, cresi |
|---|---|---|---|
| gleiches Symbol, gleiche oder verschiedene Quelldateinamen | `22 22` | `22 22` | `11 11` |
| gleiches Symbol, beide `shared: true` | `11 11` | `11 11` | `11 11` |
| gleiches Symbol, nur `acme.b` mit `shared: true` | `11 22` (richtig) | `11 11` | `11 11` |
| verschiedene Symbole `a_get`, `b_get` | Binderfehler (`a_get` fehlt) | ebenso | `NativeError: Symbol b_get not found in C library "util"` |
| gleiches Symbol, andere Signatur | alle: Fehler R-15.3 an der zweiten Bibliothek | | |
| `util` im Programm und in einer Abhängigkeit, verschiedene Symbole | Binderfehler | Binderfehler | `NativeError` |
| nur die Abhängigkeit hat den Eintrag, das Programm nennt `extern("util")` ohne Eintrag | `NativeError: Cannot load C library "util"` | läuft (`11 12`) | `Symbol a_other not found` |

- Zwei unabhängige Pakete mit einer Hilfsbibliothek `util`, `helper` oder `native` sind wahrscheinlich; ihr Nutzer kann nichts dagegen tun.
- Vorschlag/Frage: Festlegen, dass eine Bibliothek mit Eintrag durch Projekt und Name bestimmt ist (auch für R-15.3), und die Objektdateien, gebauten DLL und Tabellen der Laufzeiten danach benennen; oder gleiche Namen in zwei
  Projekten eines Programms als Fehler melden. Klären, was `extern("util")` in einem Projekt ohne Eintrag bedeutet, wenn eine Abhängigkeit `util` baut.
- Vollständiges Programm:
```
//-- cres.yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
dependencies:
  - name: acme.a
    path: libs/a
    allowNative: true
  - name: acme.b
    path: libs/b
    allowNative: true
//-- src/main.cres
using acme.a.Aa;
using acme.b.Bb;
i32 main(string[] args) { print(Aa::get().toString() + " " + Bb::get().toString()); return 0; }
//-- libs/a/cres.yaml
name: acme.a
version: 1.0.0
type: library
sources: [src]
native: true
nativeLibraries:
  - name: util
    sources: [native/util.c]
//-- libs/a/src/acme/a/Aa.cres
package acme.a;
extern("util") class Ua { public: static i64 u_get(); }
export class Aa { public: static i64 get() { return Ua::u_get(); } }
//-- libs/a/native/util.c
#include <stdint.h>
int64_t u_get(void) { return 11; }
//-- libs/b/cres.yaml
name: acme.b
version: 1.0.0
type: library
sources: [src]
native: true
nativeLibraries:
  - name: util
    sources: [native/util.c]
//-- libs/b/src/acme/b/Bb.cres
package acme.b;
extern("util") class Ub { public: static i64 u_get(); }
export class Bb { public: static i64 get() { return Ub::u_get(); } }
//-- libs/b/native/util.c
#include <stdint.h>
int64_t u_get(void) { return 22; }
```

<a id="pb-265"></a>
#### PB-265 `release`, während der Rückruf selbst läuft (C meldet sich im Rückruf ab): nativ Zugriff auf freigegebenen Speicher und falsche Werte, cresc verliert die Destruktoren, cresi `BorrowError`

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Jede Laufzeit zählt die laufenden Aufrufe eines Rückrufs (`RtCb.running`, `World.cbRuns`, `CbData.running`). Ruft C dabei `release`, läuft der Rückruf zu Ende; der Funktionswert und alles Erfasste werden mit dem Ende des äußersten Laufs genau einmal frei, bevor C weiterläuft (R-15.26). Das gilt auch, wenn der Rückruf gleich einen neuen anmeldet oder sich über C verschachtelt aufruft. Tests: `l50_callback_releases_itself`, `l51_callback_throws_after_release`, `l52_destructor_fails_after_release`; Eintrag `vml-callback-released-in-run` im Katalog alter Fehler; `fuzz_ffi.py` erzeugt solche Rückrufe jetzt selbst. Dabei gefunden und mitbehoben: Rief C in der Freigabefunktion eines Handles einen Rückruf oder gab es ihn dort frei, beendete nativer Code das Programm mit `NativeError`. Er leerte vor der Freigabefunktion auch die Ausgaben nicht; `cresc` und `cresi` machten beides richtig. R-15.10, R-15.27 und V-15.18 nennen die Freigabefunktion jetzt. Tests: `l62_free_function_calls_and_releases_callback`, `l63_callback_fails_in_free_function`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler, drei verschiedene Verhalten; die Spezifikation sagt zu diesem Fall nichts Ausdrückliches
- Regel/Stelle: R-15.26 („bis es `release` … aufgerufen hat; `release` wird genau einmal aufgerufen … die Destruktoren der erfassten Werte laufen in diesem Moment“),
  R-15.27 („Ein Rückruf darf selbst `extern`-Methoden aufrufen“). C verletzt keine Bedingung aus R-15.16.
  Ursache: `rt_native_cb_release` (`cres_rt.c` ~12395) gibt den Funktionswert sofort frei, `rt_native_cb_enter` hält ihn nicht fest;
  cresc `release_callback` (`cres-interp/src/lib.rs` ~1486) nimmt nur einen von zwei `Rc`-Verweisen weg, der andere (`run_callback`) fällt ohne Cres-Destruktoren;
  cresi `runCallback` (`Natives.cres` ~1438) hält den Funktionswert gesperrt. Verwandt mit PB-005 (Funktionswert wird während seines Aufrufs freigegeben), hier aber ausgelöst durch C.
- Programm:
```
class U { public: static void store(i64 k) { C::d_store(own (i64 x) => { C::d_release(); return x + k; }); } }
i32 main(string[] args) { U::store(100); print(C::d_fire(3).toString()); print("end"); return 0; }
```
- Erwartet: „103“, „end“ (der Rückruf läuft zu Ende, danach wird der Funktionswert frei) oder ein festgelegter `NativeError`.
- Beobachtet: nativ Debug und Release geben still **3** statt 103 aus (ASan `heap-use-after-free` im Lambda); mit einem erfassten Objekt Absturz 0xC0000005; wird
  im Rückruf gleich ein neuer Rückruf gespeichert, liest der alte dessen erfasste Werte („still neu“ statt „still alt“). cresc: 103, aber
  der Destruktor des erfassten Objekts läuft nie. cresi: `BorrowError: The shared object is locked for reading (line 656)` (Zeile des Interpreters, nicht des Programms).
- Vorschlag: In `rt_native_cb_enter`/`rt_native_cb_leave` zählen und die Freigabe bis zur Rückkehr des Rückrufs aufschieben; in R-15.26 festlegen (Einmal-Rückrufe, die sich selbst abmelden, sind in C üblich).
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") class C { public: static void d_store(own Func<i64, i64> f); static i64 d_fire(i64 x); static void d_release(); }
class U { public: static void store(i64 k) { C::d_store(own (i64 x) => { C::d_release(); return x + k; }); } }
i32 main(string[] args) { U::store(100); print(C::d_fire(3).toString()); print("end"); return 0; }
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
typedef int64_t (*fn64)(void*, int64_t);
typedef void (*relfn)(void*);
static fn64 g_f = NULL;
static void* g_ctx = NULL;
static relfn g_rel = NULL;
void d_store(fn64 f, void* c, relfn r) { g_f = f; g_ctx = c; g_rel = r; }
int64_t d_fire(int64_t x) { return g_f(g_ctx, x); }
void d_release(void) { g_rel(g_ctx); }
```
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") class C { public: static void d_store(own Func<i64, i64> f); static i64 d_fire(i64 x); static void d_release(); }
class N { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class U { public: static void store(string t) { N n = new N(t); C::d_store(own (i64 x) => { C::d_release(); U::store("neu"); print("still " + n.s); return x; }); } }
i32 main(string[] args) { U::store("alt"); print(C::d_fire(3).toString()); C::d_release(); print("end"); return 0; }
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
typedef int64_t (*fn64)(void*, int64_t);
typedef void (*relfn)(void*);
static fn64 g_f = NULL;
static void* g_ctx = NULL;
static relfn g_rel = NULL;
void d_store(fn64 f, void* c, relfn r) { g_f = f; g_ctx = c; g_rel = r; }
int64_t d_fire(int64_t x) { return g_f(g_ctx, x); }
void d_release(void) { g_rel(g_ctx); }
```

<a id="pb-266"></a>
#### PB-266 Kopfdateien unterhalb des Ordners einer C-Quelle gehören nicht zur Bibliothek: veraltete Ergebnisse nach einer Änderung, unvollständige Veröffentlichung

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Zur Bibliothek gehört jede Datei in und unter dem Ordner einer Quelle und den Ordnern aus `include` (R-15.20, V-15.12, R-11.29); im Projektverzeichnis selbst zählen nur C-Quellen und Kopfdateien und nichts darunter. Prüfsumme, Veröffentlichen, Schlüssel des Bau-Caches und `cresc` benutzen dieselbe Liste. Dabei behoben: Der Schlüssel der gemeinsam genutzten Bibliothek enthielt die Liste `sources` nicht, der der Objektdateien `include` nicht, und `include: [.]` fehlte im Paket. Tests: Kapitel 11 `l10_checksum_with_c_files`, `n71_changed_header_below_source`; `library_check.py` (changes) und `check.py registry`. Eine Bibliothek mit C-Quellen in Unterordnern bekommt eine neue Prüfsumme; die in `cres_libraries` betrifft es nicht.
- Schwere: **mittel** · Betrifft: alle
- Art: Lücke mit Folgen
- Regel/Stelle: R-15.20 („ihre Quellen, jede weitere Datei in einem Ordner, in dem eine Quelle liegt, und jede Datei in und unter den Ordnern aus `include`“), V-15.12, R-11.29. Derselbe Absatz sagt, der C-Compiler suche Kopfdateien
  „im Ordner der jeweiligen Quelle“; `#include "d/d.h"` neben `native/h.c` geht also, zählt aber nicht.
- Programm: `native/h.c` enthält `#include "d/d.h"` (Datei `native/d/d.h`) und `#include "../other/e.h"`; ohne `include`-Eintrag dafür.
- Beobachtet: Nach einer Änderung dieser beiden Dateien liefern `crescc build` (debug und release), `run --interp`, cresi und cresc weiter den alten Wert (`22211` statt `22222`), bis `h.c` selbst geändert wird. Änderungen in `inc/`,
  `inc/sub/` und `native/` wirken richtig.
- `crescc publish` (Verzeichnis nur im eigenen Arbeitsordner) nimmt die Bibliothek an und lässt `native/d/d.h` weg; beim Nutzer scheitert der Bau mit „d/d.h: No such file or directory“. Eine veröffentlichte Version ist unveränderlich.
- Umgekehrt: Liegt die C-Quelle im Projektverzeichnis selbst (`sources: [x.c]`), werden nach derselben Regel alle Dateien dort mitveröffentlicht, auch `.env`, `notes.txt` und `old.exe`, ohne Hinweis.
- Vorschlag: „in und unter einem Ordner, in dem eine Quelle liegt“, aber eine Quelle direkt im Projektverzeichnis ablehnen oder dort nur `.c`/`.h` nehmen; `publish` könnte die Dateiliste ausgeben und die Bibliothek aus der Kopie probeweise bauen.
- Vollständig, Projekt `hdr` (Ablauf: alle fünf Konstanten zuerst auf 1 setzen und bauen, dann nacheinander auf 2 ändern und jeweils neu bauen):
```
//-- cres.yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
native: true
nativeLibraries:
  - name: h
    sources: [native/h.c]
    include: [inc]
//-- src/main.cres
extern("h") class H { public: static i64 h_get(); }
i32 main(string[] args) { print(H::h_get().toString()); return 0; }
//-- native/c.h
#define C 2
//-- native/h.c
#include <stdint.h>
#include <a.h>
#include <sub/b.h>
#include "c.h"
#include "d/d.h"
#include "../other/e.h"
int64_t h_get(void) { return A * 10000 + B * 1000 + C * 100 + D * 10 + E; }
/* touch */
//-- native/d/d.h
#define D 2
//-- other/e.h
#define E 2
//-- inc/a.h
#define A 2
//-- inc/sub/b.h
#define B 2
```

<a id="pb-267"></a>
#### PB-267 Rückruf oder `release` in der Freigabefunktion eines Handles: nativ `NativeError`, cresc/cresi erlauben es

- **Stand 24.12.2026: behoben mit M64, eingecheckt als 0823c5f1.** Der Aufruf der Freigabefunktion zählt als Aufruf einer `extern`-Methode (R-15.27); nativ ist er jetzt ebenso geklammert, auch für R-15.28. Test: ch15 `l41`.
- Schwere: **mittel** · Betrifft: nativ
- Art: Umsetzungen verschieden / Lücke
- Regel/Stelle: R-15.27 (nur auf einem Thread, „der gerade in einem Aufruf einer `extern`-Methode steht“) – ob der Aufruf der Freigabefunktion (R-15.5, R-15.10) dazu zählt,
  sagt kein Satz. Ursache nativ: `genHandle` (`cres-compiler/src/compiler/gen/CGen.cres`, um 3546) ruft die Freigabefunktion ohne `rt_native_flush`/`native_depth++` und ohne `rt_native_end`;
  cresc (`lib.rs` ~1320) und cresi (`Natives.cres` `freeHandle`) lassen es mit dem Kommentar „die Freigabefunktion darf gespeicherte Rückrufe freigeben (R-15.26)“ ausdrücklich zu.
- Programm: Handle `Reg` hält den Rückruf aus `d_reg_new(own Func<i64, i64> f, i64 mode)`, `d_reg_free` ruft `release` – die
  naheliegende Bauweise für ein C-Objekt mit Rückruf.
```
{ Reg r = C::d_reg_new(own (i64 x) => { print("called"); return x; }, 2); print("before free"); }
print("end");
```
- Erwartet: gleich in allen Umsetzungen; sinnvoll: erlaubt.
- Beobachtet: cresc/cresi: „before free“, „C: reg free“, „end“, Exit 0. Nativ (Debug, Release): `NativeError: C called a callback on a thread that is not inside a call of an extern method`, sofortiges Ende
  mit Exit 2 ohne Destruktoren. Wird das Handle in einem `extern`-Aufruf frei, geht es auch nativ. Ein Programm, das im Interpreter getestet ist, scheitert also erst als gebautes Programm.
- Vorschlag: Freigabefunktion in R-15.27 aufnehmen und nativ wie einen `extern`-Aufruf klammern (dann gilt auch R-15.28 dafür).
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") handle Reg(d_reg_free);
extern("demo") class C { public: static own Reg d_reg_new(own Func<i64, i64> f, i64 mode); static i64 d_reg_fire(Reg r, i64 x); }
class N { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class U { public: static own Reg make(i64 mode) { N n = new N("cap" + mode.toString()); return C::d_reg_new(own (i64 x) => { print(n.s + " called " + x.toString()); return x; }, mode); } }
i32 main(string[] args) {
    { Reg r = U::make(2); print(C::d_reg_fire(r, 5).toString()); print("before free"); }
    print("end");
    return 0;
}
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
typedef int64_t (*fn64)(void*, int64_t);
typedef void (*relfn)(void*);
typedef struct { fn64 f; void* c; relfn r; int64_t mode; } Reg;
void* d_reg_new(fn64 f, void* c, relfn r, int64_t mode) { Reg* g = (Reg*)malloc(sizeof(Reg)); g->f = f; g->c = c; g->r = r; g->mode = mode; return g; }
int64_t d_reg_fire(void* p, int64_t x) { return ((Reg*)p)->f(((Reg*)p)->c, x); }
void d_reg_free(void* p) {
    Reg* g = (Reg*)p;
    if (g->mode & 1) g->f(g->c, 42);
    if (g->mode & 2) printf("C: reg free\n"), fflush(stdout);
    g->r(g->c);
    free(g);
}
```
- Dazu: Weil vor der Freigabefunktion `rt_native_flush` fehlt, stehen Ausgaben von C in falscher Reihenfolge (V-15.6): Mit `shared: true` (eigene C-Laufzeit der DLL) ergeben `print("c")` und danach die Freigabe nativ `free 1`, `c`, in cresc und cresi `c`, `free 1`.

<a id="pb-268"></a>
#### PB-268 `release` nach einem gescheiterten Rückruf führt nativ und in cresc Cres-Code aus

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Nach einem gescheiterten Rückruf gibt `release` in keiner Laufzeit mehr etwas frei, es läuft also kein Destruktor (R-15.28). Nativ bleiben diese Rückrufe über eine Liste erreichbar, damit LeakSanitizer sie nicht als Leck meldet. Test: `l53_release_after_failed_callback`.
- Schwere: **mittel** · Betrifft: nativ, cresc
- Art: Implementierungsfehler (nativ, cresc); cresi richtig
- Regel/Stelle: R-15.28 „weitere Rückrufe und `release` desselben Programms kehren sofort zurück, ohne dass Cres-Code läuft“. Ursache: `rt_native_cb_release` (`cres_rt.c` ~12395) prüft `native_cb_failed`
  nur für die Meldung „more than once“; `release_callback` in `lib.rs` ebenso. cresi `onCallback` (`Natives.cres` ~1387) kehrt zurück.
- Programm: gespeicherter Rückruf mit erfasstem Objekt `N("stored")`; `C::d_call_then_release((i64 x) => { throw new Exception("boom"); })` ruft f und danach `release`.
- Erwartet: „~main“ und die Meldung; `~stored` läuft nicht.
- Beobachtet: nativ (d/r) und cresc (d/r) geben „~stored“, „~main“ aus, cresi nur „~main“.
- Frage: Umsetzung an R-15.28 anpassen oder die Regel (das Objekt wird sonst nie frei)?
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") class C { public: static void d_store(own Func<i64, i64> f); static i64 d_call_then_release(Func<i64, i64> f); }
class N { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class U { public: static void store() { N n = new N("stored"); C::d_store(own (i64 x) => { print(n.s); return x; }); } }
i32 main(string[] args) {
    U::store();
    N m = new N("main");
    i64 r = C::d_call_then_release((i64 x) => { throw new Exception("boom"); });
    print("not reached");
    return 0;
}
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
typedef int64_t (*fn64)(void*, int64_t);
typedef void (*relfn)(void*);
static fn64 g_f = NULL;
static void* g_ctx = NULL;
static relfn g_rel = NULL;
void d_store(fn64 f, void* c, relfn r) { g_f = f; g_ctx = c; g_rel = r; }
int64_t d_call_then_release(fn64 f, void* c) { int64_t r = f(c, 1); g_rel(g_ctx); return r; }
```

<a id="pb-269"></a>
#### PB-269 `shared: true` im Debugmodus: das gebaute Programm lädt die Bibliothek aus dem Bau-Cache; ein älteres Programm rechnet nach dem nächsten Bau still mit dem neuen C-Code

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Mit `shared: true` liegt die Bibliothek in beiden Modi neben dem Programm, das sie von dort lädt (R-15.20); im Debugmodus über den Ordner des Programms, im Releasemodus unter Linux über `$ORIGIN`, unter macOS über `@executable_path`. Der Bau-Cache hält je Fassung einen eigenen Ordner, der wie jeder andere Eintrag aufgeräumt wird, frühestens zwei Stunden nach seiner letzten Benutzung (T-8.4, T-8.5). Tests: `l61_shared_beside_linked_library`, `library_check.py` (beside), `check.py cache`. macOS ist nicht geprüft.
- Schwere: **mittel** · Betrifft: nativ
- Art: Implementierungsfehler (`crescc build` ohne `--release`) / Lücke
- Regel/Stelle: R-15.17 („C-Aufrufe verhalten sich im Debug- und im Releasemodus gleich“), R-15.20 („eine gemeinsam genutzte Bibliothek, die das Programm wie eine fertige lädt“). Im Releasemodus legt `crescc build` die `demo.dll` neben das Programm (dort ersetzt sie nur ein Bau in denselben Ordner), im Debugmodus nicht; das Programm merkt sich den Ordner `native/<Hash des Projekts>/demo/` im Bau-Cache, und jeder Bau überschreibt die Datei dort.
- Erwartet: Ein gebautes Programm ändert sich durch spätere Bauläufe nicht, wie ohne `shared: true` und wie im Releasemodus.
- Beobachtet (`one()` liefert erst 1, dann 2; `v1.exe` und `v2.exe` nacheinander gebaut): Debug: `v1.exe` gibt zuerst 1 und nach dem Bau von `v2.exe` 2 aus. Release: `v1.exe` bleibt bei 1, wenn `v2.exe` in einen anderen Ordner gebaut wird. Nach dem Löschen des Bau-Caches (oder auf einem anderen
  Rechner) endet das Debugprogramm mit `NativeError: Cannot load C library "demo" (demo.dll): error 126`, ohne dass `crescc build` darauf hinweist. Solange ein Debugprogramm läuft, scheitert nach einer Änderung der C-Quelle jeder Bau des Projekts,
  auch mit `--release` („Cannot replace … a running program may still use the C library "demo"“).
- Vorschlag: auch im Debugmodus neben das Programm kopieren, oder den Hash der Quellen in den Ordnernamen aufnehmen; in R-15.17 sagen, was ein Programm außer der ausführbaren Datei braucht.
- Vollständig, Projekt (C-Quelle in der zweiten Fassung mit `return 2`; bauen mit `crescc build -o v1.exe .`, ändern, `crescc build -o v2.exe .`, dann `v1.exe` starten):
```
//-- cres.yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
native: true
nativeLibraries:
  - name: demo
    sources: [native/x.c]
    shared: true
//-- src/main.cres
using cres.sync.Thread;
extern("demo") class C { public: static i64 one(); }
i32 main(string[] args) { print(C::one().toString()); if (args.length > 0) { Thread::sleep(6000); } return 0; }
//-- native/x.c
#include <stdint.h>
int64_t one(void) { return 1; }
```

<a id="pb-270"></a>
#### PB-270 `own`-Argumente eines C-Aufrufs, dessen Umwandlung scheitert, werden in cresc und cresi nicht freigegeben

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Scheitert ein Aufruf, bevor C läuft (U+0000 in einem String, fehlende optionale Bibliothek), gehören die Argumente mit `own` noch Cres und werden überall beim Aufräumen frei, das letzte zuerst (R-15.11). Tests: `l54_arguments_of_a_failed_call`, `l55_arguments_for_a_missing_library`; Eintrag `cgen-failed-call-argument-order`.
- Schwere: **niedrig** · Betrifft: cresc, cresi
- Art: Umsetzungen verschieden (cresc, cresi falsch)
- Regel/Stelle: R-15.11 Schritt 2 (C wird nicht aufgerufen, der Besitz ging also nicht an C), R-9.14/R-9.11 (Aufräumen), R-15.10 (Freigabefunktion genau einmal). Ursache: `call_c` (`lib.rs` ~1520 ff.) und `callC` (`Natives.cres` ~1157 ff.)
  verlassen die Methode, ohne die Argumentwerte aufzuräumen; nativ räumt die Marke `XD`.
- Programm: `C::d_res_take_text(C::d_res_new(7), "a\u{0}b")` bzw. `C::d_store_named(own (i64 x) => { print(n.s); return x; }, "a\u{0}b")`.
- Erwartet: „C: free 7“ bzw. „~cap“ vor der Meldung `NativeError … contains the character U+0000`.
- Beobachtet: nativ so; in cresc und cresi fehlen die Freigabefunktion und der Destruktor.
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") handle Res(d_res_free);
extern("demo") class C { public: static own Res d_res_new(i64 v); static i64 d_res_take_text(own Res r, string s); static i64 d_live(); }
i32 main(string[] args) {
    Res r = C::d_res_new(7);
    string s = "a\u{0}b";
    print(C::d_res_take_text(r, s).toString());
    return 0;
}
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
typedef struct { int64_t v; int64_t id; } Res;
static int64_t g_live = 0, g_ids = 0;
void* d_res_new(int64_t v) { Res* r = (Res*)malloc(sizeof(Res)); r->v = v; r->id = ++g_ids; g_live++; return r; }
void d_res_free(void* r) { printf("C: free %lld\n", (long long)((Res*)r)->v); fflush(stdout); free(r); g_live--; }
int64_t d_res_take_text(void* r, const char* s) { int64_t v = ((Res*)r)->v + (int64_t)strlen(s); free(r); g_live--; return v; }
int64_t d_live(void) { return g_live; }
```
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") class C { public: static void d_store_named(own Func<i64, i64> f, string name); static void d_store_named2(string name, own Func<i64, i64> f); }
class N { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class U { public: static void go(string name) { N n = new N("cap"); C::d_store_named(own (i64 x) => { print(n.s); return x; }, name); } }
i32 main(string[] args) { N m = new N("main"); U::go("a\u{0}b"); print("nr"); return 0; }
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
typedef int64_t (*fn64)(void*, int64_t);
typedef void (*relfn)(void*);
static fn64 g_f = NULL;
static void* g_ctx = NULL;
static relfn g_rel = NULL;
void d_store_named(fn64 f, void* c, relfn r, const char* name) { g_f = f; g_ctx = c; g_rel = r; (void)name; }
void d_store_named2(const char* name, fn64 f, void* c, relfn r) { g_f = f; g_ctx = c; g_rel = r; (void)name; }
```

<a id="pb-271"></a>
#### PB-271 Änderungen an `mut byte[]` nach einem gescheiterten Rückruf: nativ sichtbar, in cresc/cresi nicht

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Was C in ein `mut byte[]` geschrieben und was es mit `own` übernommen hat, gilt auch nach einem gescheiterten Rückruf (R-15.28), jetzt auch in `cresc` und `cresi`. Tests: `l56_bytes_after_failed_callback`, `l57_handle_after_failed_callback`.
- Schwere: **niedrig** · Betrifft: verschieden
- Art: Umsetzungen verschieden / Lücke
- Regel/Stelle: R-15.9, R-15.11 Schritt 5, R-15.28. Nativ schreibt `rt_native_bytes_end` immer zurück, cresc und cresi brechen vorher ab.
- Programm: `byte[] b = [1]; try { C::d_mut_from(mut b, (i64 x) => { throw new Exception("boom"); }); } finally { print(b[0]) }`, C setzt vorher `b[0] = 9`.
- Beobachtet: nativ „9“, cresc/cresi „1“ (sichtbar in `finally` und in Destruktoren).
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") class C { public: static void d_mut_from(mut byte[] b, Func<i64, i64> f); }
i32 main(string[] args) {
    byte[] b = [cast<byte>(cast<ui8>(1))];
    try { C::d_mut_from(mut b, (i64 x) => { throw new Exception("boom"); }); } finally { print(cast<ui8>(b[0]).toString()); }
    return 0;
}
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
typedef int64_t (*fn64)(void*, int64_t);
void d_mut_from(uint8_t* p, size_t n, fn64 f, void* c) { for (size_t i = 0; i < n; i++) p[i] = 9; f(c, 1); }
```

<a id="pb-272"></a>
#### PB-272 Symbolnamen, die mit Namen der Laufzeit oder mit C-Schlüsselwörtern zusammenfallen, scheitern erst im C-Compiler mit Meldungen aus dem erzeugten Code

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Schlüsselwörter von C17, `main` und Namen mit `rt_`, `rn_`, `cres_` lehnen beide Prüfer an der Deklaration ab (R-15.3). Jeder andere Name geht, auch `rv`, `ST_OK` oder `RObj`: Der erzeugte Code ruft C-Funktionen unter einem eigenen Namen, den MSVC mit `/alternatename` und gcc und clang mit `__asm__` auf das Symbol abbilden; der Aufruf bleibt direkt. Alle nach außen sichtbaren Namen der Laufzeit beginnen mit einer der drei Vorsilben. Unter Linux exportiert eine mitgebaute Bibliothek nur noch die deklarierten Symbole, wie unter Windows. `crescc run --interp` baut die Bibliothek vor der Prüfung und lässt dabei abgelehnte Namen weg, sodass auch dort der Fehler an der Deklaration steht. Gemessen (Release, 10 Millionen Aufrufe): rund 22 ns je C-Aufruf wie vorher. Tests: `l58_symbols_named_like_the_runtime`, `n38` bis `n41`, `library_check.py` (names); Eintrag `cgen-c-function-name`.
- Schwere: **niedrig** · Betrifft: nativ
- Art: Umsetzungen verschieden / Lücke (keine Regel über gültige Symbolnamen)
- Regel/Stelle: R-15.3, V-15.2, R-15.20. `cCallee` (`CGen.cres`) schreibt `extern RET NAME(…)` in dieselbe Datei, die `cres_rt.h` einbindet.
- Programm:
```
extern("demo") class C { public: static i64 rv(i64 x); static i64 ST_OK(i64 x); static i64 RObj(i64 x); }
```
  mit passender C-Quelle; ferner `static i64 register(i64 x)` und eine nicht deklarierte globale Hilfsfunktion `rt_str_from` in der C-Quelle.
- Beobachtet: `rv`, `ST_OK`, `RObj` sind gültige C-Namen: cresc/cresi laufen („6“), `crescc build` scheitert in beiden Modi mit `error C2365: "rv": Erneute Definition` aus `app.c`.
  Eine globale C-Funktion mit Namen `rt_…`/`rn_…` ergibt nativ LNK2005 gegen `cres_rt.obj` (R-15.20 nennt nur Konflikte zweier Bibliotheken); `fuzz_ffi.py` umgeht das bewusst („never rt_* or cres_*“), die Spezifikation nennt es nicht.
  Ein C-Schlüsselwort als Methodenname (`register`, `volatile`) wird von beiden Prüfern angenommen, obwohl es kein solches Symbol geben kann.
- Vorschlag: reservierte Vorsilben (`rt_`, `rn_`, `rv_`, `cres_`) und Namen in Kapitel 15 nennen und C-Schlüsselwörter an der Deklaration ablehnen; Prototypen in einer eigenen Übersetzungseinheit ohne `cres_rt.h` erzeugen.
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") class C { public: static i64 rv(i64 x); static i64 ST_OK(i64 x); static i64 RObj(i64 x); }
i32 main(string[] args) { print((C::rv(1) + C::ST_OK(2) + C::RObj(3)).toString()); return 0; }
//-- native/demo.c
#include <stdint.h>
int64_t rv(int64_t x) { return x; }
int64_t ST_OK(int64_t x) { return x; }
int64_t RObj(int64_t x) { return x; }
```
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") class C { public: static i64 d_one(i64 x); }
i32 main(string[] args) { print(C::d_one(1).toString()); return 0; }
//-- native/demo.c
#include <stdint.h>
int64_t rt_drop_slow(int64_t x) { return x; }
int64_t rt_str_from(int64_t x) { return x; }
int64_t d_one(int64_t x) { return rt_drop_slow(x) + rt_str_from(x); }
```

<a id="pb-273"></a>
#### PB-273 Ausgaben von C ohne `fflush` erscheinen in den Interpretern erst am Programmende

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Als Regel: C leert seine Ausgabepuffer selbst, bevor es zurückkehrt oder einen Rückruf ruft (R-15.11). Eine Bibliothek kann eine eigene C-Laufzeit haben, deren Puffer Cres nicht erreicht. Kein Code geändert.
- Schwere: **niedrig** · Betrifft: cresc, cresi
- Art: Umsetzungen verschieden / Ungenauigkeit
- Regel/Stelle: V-15.6 („damit Ausgaben von Cres und C in der Reihenfolge erscheinen, in der sie entstehen“), R-15.17 („verhalten sich … gleich“). Cres leert nur seine eigenen Puffer.
- Programm: `print("1"); C::p_noflush("2"); print("3"); C::p_noflush("4"); print("5");`, C ruft nur `printf`.
- Beobachtet (Ausgabe in eine Pipe): nativ 1 2 3 4 5 (gemeinsames `FILE*`), cresc und cresi 1 3 5 2 4.
- Vorschlag: In R-15.11 sagen, dass C seine Puffer selbst leeren muss (oder die Interpreter rufen nach dem Aufruf `fflush(NULL)` der C-Bibliothek).
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") class C { public: static void p_noflush(string s); }
i32 main(string[] args) { print("1"); C::p_noflush("2"); print("3"); C::p_noflush("4"); print("5"); return 0; }
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
void p_noflush(const char* s) { printf("C: %s\n", s); }
```

<a id="pb-274"></a>
#### PB-274 Variadische C-Funktionen sind nirgends erwähnt; mit fester Signatur deklariert liefern sie still falsche Werte

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Als Regel: Funktionen mit veränderlicher Zahl von Argumenten lassen sich nicht deklarieren, eine C-Funktion mit festen Parametern hüllt sie ein (R-15.6, R-15.16). Prüfen kann der Compiler es nicht, weil er die C-Quellen nicht liest.
- Schwere: **niedrig** · Betrifft: Regel
- Art: Lücke
- Regel/Stelle: R-15.1/R-15.6/R-15.16 (nur indirekt: „sie hat die Signatur, die R-15.6 … ergibt“).
- Programm: `extern("msvcrt") class M { public: static i32 printf(string f, f64 x); … } M::printf("%.2f\n", 1.5)`.
- Beobachtet: nativ Debug und cresi „0.00“, cresc „1.50“, nativ Release Binderfehler (`printf` nicht gefunden). Grundlage: Windows x64 verlangt bei variadischen Funktionen Gleitkommawerte zusätzlich im Ganzzahlregister.
- Der Umsetzungsplan führt variadische Funktionen als „Nicht in M35“ und „zurückgestellt“; das Kapitel selbst sagt davon nichts, und der Compiler kann es nicht erkennen.
- Vorschlag: in R-15.16 oder R-15.6 ausdrücklich sagen, dass variadische Funktionen nicht deklariert werden dürfen (eine Hülle in C ist nötig).
- Vollständiges Programm:
```
//-- src/main.cres
extern("msvcrt") class M { public: static i32 printf(string f, f64 x); static i32 fflush(ui64 zero); }
i32 main(string[] args) { discard M::printf("%.2f\n", 1.5); discard M::fflush(0); return 0; }
//-- cres.yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
native: true
```

<a id="pb-275"></a>
#### PB-275 Zwei C-Quellen gleichen Dateinamens in verschiedenen Ordnern lassen sich in den Interpretern nicht bauen

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Jede Quelle wird einzeln übersetzt, ihre Objektdatei durchgezählt, in `crescc` und `cresc`. Dieselbe Quelle zweimal ist ein Fehler R-15.19 an der `cres.yaml`. Tests: `l60_sources_with_the_same_name`, `n45_source_listed_twice`.
- Schwere: **niedrig** · Betrifft: cresc, cresi
- Art: Implementierungsfehler
- Regel/Stelle: R-15.20 (keine Einschränkung der Dateinamen).
- Programm: `sources: [native/a/x.c, native/b/x.c]`.
- Beobachtet: `crescc build` geht (Ausgabe 3). `cresc run` und `crescc run --interp` scheitern: `cl` schreibt beide Objektdateien nach `x.obj` in denselben Ordner („Objekt mehrmals angegeben“,
  danach „Nicht aufgelöstes externes Symbol "two"“).
- Vorschlag: Objektdateien wie beim nativen Bauen durchzählen.

- Nachtrag: Steht dieselbe Quelle zweimal in `sources`, scheitert der native Bau am Binder (`LNK2005`), die Interpreter laufen. Kein Hinweis an der `cres.yaml`. Ein leeres `sources: []` gilt still
  als fertige Bibliothek und endet mit „Cannot load C library "demo" (demo.dll)“; R-15.19 sagt zu beidem nichts.
- Vollständiges Programm:
```
//-- cres.yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
native: true
nativeLibraries:
  - name: demo
    sources: [native/a/x.c, native/b/x.c]
//-- native/a/x.c
int two(void);
int one(void) { return two() + 1; }
//-- native/b/x.c
int two(void) { return 2; }
//-- src/main.cres
extern("demo") class C { public: static i32 one(); }
i32 main(string[] args) { print(C::one().toString()); return 0; }
```

<a id="pb-276"></a>
#### PB-276 Mehrere gleichzeitige erste Starts eines Projekts mit C-Quellen scheitern im Interpreter gelegentlich

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Jede Fassung einer Bibliothek hat einen eigenen Ordner (Hash aus Projektverzeichnis, Eintrag, Dateien und Symbolen); Dateien kommen durch Umbenennen dorthin. Verliert ein Lauf das Rennen, benutzt er die Datei des anderen. Test: `library_check.py` (together, sechs erste Starts zugleich).
- Schwere: **niedrig** · Betrifft: cresc, cresi
- Art: Implementierungsfehler (cresc, seltener `crescc run --interp`)
- Regel/Stelle: R-15.20, R-15.12. Der Interpreter baut die Bibliothek in einen Ordner je Projekt (`%TEMP%/cresc-native/<Hash>/demo/demo.dll` bzw. `native/<Hash>` im Bau-Cache). Startet ein zweiter Prozess dasselbe Projekt zugleich, baut er
  ebenfalls und kann die Datei des ersten, schon geladenen nicht ersetzen, obwohl der Inhalt gleich wäre.
- Programm: ein frisches Projekt (wie in PB-263, C-Funktion `one`), sechsmal zugleich gestartet, viermal wiederholt.
- Beobachtet: `cresc run` in 6 und in 9 von 24 Starts `NativeError: Cannot replace …\demo.dll (… von einem anderen Prozess verwendet …); a running program may still use the C library "demo"`, Exit-Code 2; `crescc run --interp` in 1 von 24 (später noch einmal gezählt: 1 und 5 von 24, dabei auch `Cannot load C library "demo" (demo.dll): error 126`);
  `crescc build` in 0 von 48. Trifft etwa Testläufe, die dasselbe Projekt parallel starten.
- Vorschlag: nach dem Scheitern prüfen, ob die vorhandene Datei schon zum Hash der Quellen passt, oder den Hash der Quellen in den Dateinamen nehmen.
- Vollständig, Projekt (danach im frischen Ordner sechsmal zugleich starten: `for i in 1 2 3 4 5 6; do cresc run . & done; wait`):
```
//-- cres.yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
native: true
nativeLibraries:
  - name: demo
    sources: [native/x.c]
//-- src/main.cres
extern("demo") class C { public: static i64 one(); }
i32 main(string[] args) { print(C::one().toString()); return 0; }
//-- native/x.c
#include <stdint.h>
int64_t one(void) { return 1; }
```

<a id="pb-277"></a>
#### PB-277 Kleine Lücken der Deklarationsregeln

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** `own` gibt es bei `extern` nur vor Handles und `Func` (R-15.6); eine Methode mit dem Namen einer Freigabefunktion lautet `static void NAME(own H x)` (R-15.3, R-15.5); `sources: []` ist ein Fehler R-15.19. Tests: `l59_free_function_as_method`, `n42` bis `n44`, `n46_empty_sources`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Lücke
- R-15.3/R-15.5: Ist die Freigabefunktion eines Handle-Typs zugleich als `extern`-Methode mit anderer Signatur deklariert (`handle Res(d_res_free)` und `static i64 d_res_free(i64 x)`), meldet keine
  Umsetzung etwas; R-15.3 verlangt gleiche Signaturen nur zwischen Methoden.
- R-15.6: Die Tabelle kennt `own` nur vor Handles und `Func`. Beide Prüfer nehmen auch `own string` und `own i64` als Parameter an und behandeln sie wie `string`/`i64`.
- R-15.20: Definiert eine mitgebaute C-Quelle `main` oder einen anderen Namen, den die Laufzeit selbst definiert, scheitert nur das native Binden (`LNK2005: main ist bereits in native_demo_0.obj definiert`);
  in cresc und cresi läuft das Programm (`source_c_uses_runtime_macro`; vgl. PB-272). Die Regel nennt nur Zusammenstöße zwischen zwei Bibliotheken.
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") handle Res(d_res_free);
extern("demo") class C { public: static own Res d_res_new(i64 v); static i64 d_res_free(i64 v); }
i32 main(string[] args) { { Res r = C::d_res_new(5); } print("end"); return 0; }
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
typedef struct { int64_t v; int64_t id; } Res;
static int64_t g_live = 0, g_ids = 0;
void* d_res_new(int64_t v) { Res* r = (Res*)malloc(sizeof(Res)); r->v = v; r->id = ++g_ids; g_live++; return r; }
void d_res_free(void* r) { printf("C: free %lld\n", (long long)((Res*)r)->v); fflush(stdout); free(r); g_live--; }
```
- Vollständiges Programm:
```
//-- src/main.cres
extern("demo") class C { public: static i64 d_len(own string s); }
i32 main(string[] args) { print(C::d_len("abc").toString()); return 0; }
```
  C-Quelle `native/demo.c` dazu (Projekt wie in Abschnitt 8):
```
int64_t d_len(const char* s) { return (int64_t)strlen(s); }
```
- Programm `source_c_uses_runtime_macro`, vollständig:
```
//-- cres.yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
native: true
nativeLibraries:
  - name: demo
    sources: [native/x.c]
//-- native/x.c
int one(void) { return 1; }
int main(void) { return 77; }
//-- src/main.cres
extern("demo") class C { public: static i32 one(); }
i32 main(string[] args) { print(C::one().toString()); return 0; }
```

## Teil H – Lexer, Parser und Meldungen

<a id="pb-278"></a>
#### PB-278 `case` mit `-` vor einem Zeichen, String, bool oder `null`: das Vorzeichen wird still übergangen

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** In einer Marke steht `-` nur noch vor einer Zahl (R-8.24, Gerüst 3.1 Nr. 4). Geändert sind beide Parser (`pattern`) und `Cres.g4`. Tests: Kapitel 8, `n401`, `n402`, Laufzeit `l173`; Grammatik `neg`, `pos/25`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Implementierungsfehler / Ungenauigkeit der Grammatik
- Regel/Stelle: R-8.24 (doppelte Marken werden nach ihrem Wert verglichen), R-4.13 (unäres `-` nur für Zahlen), Outline 3.1 Nr. 4 „Literale (auch negativ)“; `Cres.g4` `pattern : '-'? literal`.
- Programm:
```
i32 main(string[] args) {
    string c = "a";
    switch (c) { case -"a": print("neg"); case "a": print("pos"); default: print("def"); }
    char d = 'a';
    switch (d) { case -'a': print("neg"); default: print("def"); }
    return 0;
}
```
- Erwartet: Fehler an `-"a"` und `-'a'` (wie in Ausdrücken R-4.13), mindestens R-8.24 für die doppelte Marke.
- Beobachtet: alle drei Umsetzungen nehmen an und geben `neg` aus; `case -"a"` trifft also `"a"`, die zweite Marke `"a"` ist tot und wird nicht als doppelt gemeldet. Bei `bool` und `null` fällt es nur auf, weil der `switch` dort ohnehin verboten ist.
- Vorschlag: Grammatik `'-'? (IntLiteral | FloatLiteral) | literal`, Parser und Prüfer entsprechend.

<a id="pb-279"></a>
#### PB-279 `x as T ? $"…" : …` wird als Syntaxfehler abgelehnt

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** `startsExpression`/`starts_expression` kennen das Interpolationsliteral; `s as T ? $"…" : …` ist ein Bedingungsausdruck. Tests: Kapitel 8, Laufzeit `l174`; Lesart in Gerüst 3.3 und `parse_probes`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Parser gleich, Grammatik richtig)
- Regel/Stelle: `Cres.g4` `conditionalExpr`, `primary : literal` (mit `InterpLiteral`); R-8.29. Ursache: `front/src/compiler/syntax/Parser.cres`:1012 `startsExpression` und `cresc/crates/cres-syntax/src/parser.rs`:669 `starts_expression` zählen das Interpolationsliteral nicht zu den Anfängen eines Ausdrucks; das `?` nach dem Typ gilt deshalb als Nullbar-Zeichen.
- Programm:
```
class S { public: constructor() {} }
class C : S { public: constructor() : base() {} }
i32 main(string[] args) {
    S s = new C(); i32 n = 1;
    string u = null == s as C ? $"kein C {n}" : "C";
    print(u);
    return 0;
}
```
- Erwartet: `C` (wie mit `"kein C"` statt `$"kein C {n}"` und wie ANTLR).
- Beobachtet: beide Prüfer `[Syntax] Expected ';', found '$"kein C {n}"'`. Alle 34 anderen Anfänge eines Ausdrucks gehen (`"…"`, Zahl, `(`, `[`, `-`, `!`, `new`, `cast`, Lambda, `i32::…`).
- Vorschlag: `Kind::Interp` in beide Listen aufnehmen; Lesart in `cres-grammar/tests` ergänzen.

<a id="pb-280"></a>
#### PB-280 `Cres.g4`: Token `InterpLiteral` ist mehrdeutig; ANTLR liest gültige Programme anders oder lehnt sie ab

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** `Cres.g4` liest `{{` nie als Anfang eines Platzhalters (Token `HoleStart`), wie Kapitel 2 und beide Compiler. Tests: Kapitel 8, Laufzeit `l175`; Grammatik `pos/24` und Lesarten.
- Schwere: **mittel** · Betrifft: Grammatik
- Art: Widerspruch (normative Grammatik gegen Text und Umsetzung)
- Regel/Stelle: `Cres.g4`:358–366 `InterpLiteral : '$"' (InterpText | '{{' | '}}' | InterpHole)* '"'`, `HoleItem : … | '{' HoleItem* '}'`. `{{` lässt sich auch als Platzhalter lesen, der mit `{` beginnt; ANTLR nimmt das längste Token. Outline Kap. 2: „`{{` und `}}` stehen für eine einzelne Klammer“.
- Programm:
```
class T { public: static void f(string a, string b, string c) { print(a + b + c); } }
i32 main(string[] args) {
    string x = "-";
    T::f($"{{", x, "}}");
    string s = $"{{" + x + $"}}";
    print(s);
    return 0;
}
```
  und in einem Rumpf die Zeile `print($"{{"); string i = "}}";`
- Erwartet: drei Argumente, eine Verkettung aus drei Teilen, zwei Anweisungen (so lesen es cresc und crescc; Ausgabe `{-}}` und `{-}`).
- Beobachtet: ANTLR liest `$"{{", x, "}}"` als **ein** Literal (ein Argument), ebenso `$"{{" + x + $"}}"`, und lehnt die letzte Zeile ab („no viable alternative“). Der Referenztest (`run_tests.py`) bemerkt es nicht, weil er keinen Fall mit `{{` und späterem `}}` in derselben Zeile hat.
- Vorschlag: `InterpHole : '{' HoleStart HoleItem* '}'`, wobei `HoleStart` kein `{` ist (ein Ausdruck beginnt nie mit `{`).

<a id="pb-281"></a>
#### PB-281 `own`-Lambda darf kopierbare Tupel, Enums ohne Daten und `T : Copyable` aus Parametern und Schleifenvariablen nicht erfassen

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Beide Prüfer fragen bei der Erfassung in ein `own`-Lambda wie bei einer Zuweisung, ob der Typ kopierbar ist (R-10.9, R-5.26). An den Laufzeiten war nichts zu ändern (`l28` ist in `cresc`, `cresi` und nativ richtig). Die Meldung rät nur noch zu `copy`, wenn das hilft. Tests: Kapitel 10, Laufzeit `l28`, `n64`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Implementierungsfehler (falsche Ablehnung in beiden Prüfern) oder Widerspruch zwischen R-5.26 und R-10.9
- Regel/Stelle: R-5.26 („Ob ein Wert kopiert oder verschoben wird, entscheidet sein Typ …: Ein Tupel `(shared Box, i64)` wird elementweise kopiert, … als Variable, Parameter, Feld, Element und bei der Erfassung in einem `own`-Lambda“), R-10.9 (verboten ist nur ein Borrow „auf ein Objekt“; „Für primitive Werte, Strings, `shared`- und `weak`-Werte gilt das nicht: Sie sind kopierbar (R-5.26), auch aus einem lesenden Parameter heraus“; Tupel, Enums ohne Daten und `Copyable` fehlen in der Aufzählung). Ursache: `cres-compiler/front/src/compiler/sema/Checker.cres:5552` (`plain` = `Prim`, `shared` oder `weak` statt der Frage „kopierbar?“), gleich in `cresc/crates/cres-sema/src/body.rs:3446`.
- Programm: `class U { public: static own Func<i64> mk((i64, i64) t) { return own () => t.0 + t.1; } } i32 main(string[] args) { Func<i64> f = U::mk((1, 2)); print(f().toString()); return 0; }`
- Erwartet: `3`.
- Beobachtet: beide Prüfer `[R-10.9] t is borrowed and cannot be captured by value (use copy)`; ebenso `enum C { A, B }` als Parameter `C c` und `C? d`, die Schleifenvariable `(i64, string) t`, die `case`-Bindung eines Tupels und ein Parameter `T t` mit `T : Copyable`. `i64?`, `string?`, `shared B?`, `weak B` gehen. Mit einer lokalen Zwischenvariablen `(i64, i64) u = t;` (ohne `copy`) läuft es überall, ebenso die Zuweisung an ein Feld, `push` und `return` als `own`. Der Rat „use copy“ wäre bei einem Tupel mit `shared`-Teil falsch, weil `copy(t)` das geteilte Objekt tief kopiert.
- Vorschlag: im Prüfer dieselbe Frage nach der Kopierbarkeit stellen wie bei Zuweisung und Übergabe; R-10.9 mit „kopierbare Typen (R-5.26)“ formulieren.

<a id="pb-282"></a>
#### PB-282 Länge eines festen Arrays als Literal über dem Bereich von i64: falsch angenommen, beide Prüfer verschieden

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Eine Länge über dem größten `i64` ist ein Fehler R-4.30 am Literal, in beiden Prüfern gleich. Tests: Kapitel 4, `a12`, `n120`, `n121`.
- Schwere: **mittel** · Betrifft: Prüfer
- Art: Implementierungsfehler
- Regel/Stelle: R-4.30, V-4.14 (Länge hat den Wert der Konstante, Überlauf ist ein Übersetzungsfehler); `.length` ist `i64` (R-4.33). Ursache: `Program.cres`:1265–1269 `return ok ? v : -1;` (−1 heißt „steht nicht fest“, es folgt aber keine Meldung), `defs.rs`:591 `int_value(v).map(|v| v as u64)` rechnet modulo 2^64.
- Programm 1:
```
i32 main(string[] args) {
    i32[99999999999999999999] x = [1];
    i32[99999999999999999999] y = [1, 2, 3];
    x = y;
    print(x.length.toString());
    return 0;
}
```
- Programm 2:
```
i32 main(string[] args) {
    i32[18446744073709551617] x = [1];
    print(x.length.toString());
    return 0;
}
```
- Erwartet: R-4.30/R-4.7: Die Länge liegt außerhalb des Bereichs von i64.
- Beobachtet: Programm 1: crescc/cresi/nativ nehmen an und geben `3` aus; der Typ verträgt sich mit jeder Länge (ein Literal mit einem und eins mit drei Elementen, Zuweisung zwischen beiden, Argument `i32[1]` für Parameter `i32[99999999999999999999]`). cresc meldet „The array has 7766279631452241919 elements, but the literal has 1“ (Wert modulo 2^64). Programm 2: alle nehmen an und geben `1` aus. Über eine Konstante (`static const i64 N = 9999…`) lehnen beide richtig ab.
- Vorschlag: Literal > i64::MAX in `arraySize`/`array_size` melden.

<a id="pb-283"></a>
#### PB-283 Eine Meldung der Prüfer und mehrere Texte von Exceptions sind deutsch, alle anderen englisch

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Alle Texte der Prüfer, Laufzeiten, der Standardbibliothek und der Ausgaben von `defs`, `project` und `publish` sind englisch; ein Skript über alle String-Literale findet nur noch die gewollten Reste (Kopfwörter der Tests, `--zeiten`, Kommentar im erzeugten C). Angepasst sind auch die Leser `lsp_oracles.py` und `compare.py`. Tests: Kapitel 9, Laufzeit `l29`; Kapitel 13, Laufzeit `l295`.
  - Umlaute von `cl`: `crescc` liest dessen Ausgabe als Bytes und wandelt sie, wenn sie kein UTF-8 ist, nach der Codepage der Konsole (`Toolchain.execute`, `consoleText`). Prüfung: `check.py native`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Ungenauigkeit
- Regel/Stelle: `Checker.cres`:1500, `body.rs`:442 („… endet ohne return“, R-8.26; für Lambdas steht dort „The lambda ends without returning a value“). Zur Laufzeit `FormatException` „keine Zahl: x1“ (`cres_rt.c`:4328, `Builtins.cres`:700, `lib.rs`:5372), „kein gültiges UTF-8“, „Schreibvorgang ist beendet“, „ist ein Verzeichnis“; Programmfehler dagegen „Index 5 is outside 0..1“.
- Programme (jedes für sich):
```
class T { public: static i32 f(bool b) { if (b) { return 1; } } }
i32 main(string[] args) { return 0; }

i32 main(string[] args) { print(i32::parse("x1").toString()); return 0; }
```
- Erwartet: Alle Meldungen in einer Sprache, also englisch wie die übrigen.
- Beobachtet: Programm 1 „[R-8.26] f endet ohne return“, Programm 2 „FormatException: keine Zahl: x1“; alle Umsetzungen gleich, Sprache gemischt.
- Alle Stellen: Prüfer (R-8.26, siehe oben); `keine Zahl: x1`, `kein gültiges UTF-8`, `Schreibvorgang ist beendet`, `ist ein Verzeichnis`, `ungültiger Name einer Umgebungsvariablen` (`cres_rt.c:8386–8390`), `reserve: ungültige Kapazität` in der Laufzeit; `beim Aufräumen außerdem` zwischen zwei Programmfehlern (`cres_rt.c:655, 726`, `ByteRuntime.cres:363`, `VmExec.cres:3308`, `lib.rs:712, 2513`); in der Bibliothek `math/Math.cres:50, 59`, `random/Random.cres:70`, `text/Text.cres:36, 45, 46`; in `crescc publish` das Wort `methode` (`main.cres:265`). Dazu kommen interne Fehler wie `Arithmetik auf diesen Werten` oder `kein Objekt für ein Feld`.
- Nebenbei: Umlaute in Meldungen von `cl` werden durch U+FFFD ersetzt, weil die Ausgabe des C-Compilers als UTF-8 gelesen wird (R-15.20 verspricht dessen Meldung).
- Weitere Fundstellen: `Builtins.cres:204, 505, 700, 732`, `Natives.cres:939`, `cres_rt.c:3525, 4113, 4328, 4361, 7766, 7803, 7862, 8132, 8387, 8390, 8407`.

<a id="pb-284"></a>
#### PB-284 `T? ?` (mit Leerzeichen oder Kommentar) wird angenommen

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** `T? ?` ist ein Fehler R-4.39 am zweiten `?`, an jeder Stelle eines Typs. Tests: Kapitel 4, `a13`, `n122` bis `n124`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Implementierungsfehler
- Regel/Stelle: R-4.39, V-4.11: „`T??` gibt es nicht.“ `i32??` scheitert nur, weil `??` ein Token ist. `Cres.g4`:122/133 (`type : ownership? baseType typeSuffix*`, `typeSuffix : '?' | …`) lässt es zu; die Liste „Regeln, die die Grammatik nicht ausdrückt“ (Outline 3.4) nennt es nicht.
- Programm:
```
class B { public: constructor() {} }
class C { public: B?/**/? f; constructor() {} static i32? ? g(i32? ? a) { return a; } }
i32 main(string[] args) {
    i32? ? x = null;
    x = C::g(5);
    print(x == null ? "null" : x.toString());
    return 0;
}
```
- Erwartet: Fehler R-4.39.
- Beobachtet: beide Prüfer nehmen an und behandeln den Typ wie `T?` (als Parameter, Feld, Ergebnis, lokal, auch `shared B? ?` und `i32? ? ?`); das Programm gibt überall `5` aus.

<a id="pb-285"></a>
#### PB-285 `const T x;` ohne Initialisierer wird angenommen

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** `const T x;` ohne Initialisierer ist ein Fehler R-8.18, auch im Kopf von `for`; Gerüst 3.4 nennt es. Tests: Kapitel 8, `n403`, `n404`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Implementierungsfehler / Lücke
- Regel/Stelle: R-8.18 „Eine `const`-Variable wird bei der Deklaration gesetzt“, R-8.16 (`const T x = e;`); `Cres.g4` `localVarDecl : CONST? (type | VAR) identifier ('=' expression)?` erlaubt es, die Liste „Regeln, die die Grammatik nicht ausdrückt“ (Outline 3.4) nennt nur `var`.
- Programm:
```
i32 main(string[] args) {
    const i32 x;
    for (const i32 y; args.length > 5; ) { }
    print("ok");
    return 0;
}
```
- Erwartet: Fehler wie bei `var x;` (R-4.48).
- Beobachtet: angenommen, Ausgabe `ok`; die Variable kann danach weder gesetzt (R-8.18) noch gelesen werden (R-4.46). Folgenlos, aber die Meldung kommt an der falschen Stelle.

<a id="pb-286"></a>
#### PB-286 `case $"…":` – Grammatik erlaubt es, beide Parser lehnen es ab

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Die Grammatik schließt ein Interpolationsliteral als Marke aus, beide Parser melden „An interpolated string literal cannot be a case label“. Test: Kapitel 8, `n405`; Grammatik `neg`.
- Schwere: **niedrig** · Betrifft: Grammatik
- Art: Widerspruch Grammatik/Umsetzung
- Regel/Stelle: `Cres.g4`:204–207 `pattern : '-'? literal`, `literal` (Z. 295) enthält `InterpLiteral`; Outline Kap. 2: „`$"…"` ist ein String-Literal … Literale ohne Platzhalter sind erlaubt“; R-8.24 „Marken: Literale, …“. Parser: `literalAt` (`Parser.cres`:1485) / `literal_at` (`parser.rs`:1318) kennen das Interpolationsliteral nicht.
- Programm (auch `case $"a{b}":`, `case -$"a":`):
```
i32 main(string[] args) {
    string s = "a";
    switch (s) { case $"a": print("a"); default: print("d"); }
    return 0;
}
```
- Erwartet: entweder Annahme für Literale ohne Platzhalter oder eine Grammatik, die es ausschließt.
- Beobachtet: ANTLR nimmt an; cresc und crescc: „Expected name, found '$"a"'“ (die Meldung nennt keinen Grund).
- Vorschlag: In der Grammatik ein eigenes `caseLiteral` ohne `InterpLiteral` (zusammen mit PB-278) und eine Meldung „ein Interpolationsliteral ist keine Marke“.

<a id="pb-287"></a>
#### PB-287 Elementzugriff `t.0.1`: Grammatik, Kapitel 2 und R-4.49 beschreiben drei verschiedene Lexer

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Kapitel 2, R-4.49 und `Cres.g4` (eigene Token für die Nummer eines Elements) sagen dasselbe wie die Lexer: hinter `.` und `?.` steht eine Ganzzahl, auch nach Leerraum oder Kommentar, ohne Exponent. Tests: Kapitel 4, Laufzeit `l67`, `n125`.
- Schwere: **niedrig** · Betrifft: Grammatik
- Art: Widerspruch / Lücke
- Regel/Stelle: R-4.49 (letzter Satz): „Folgt eine Ziffernfolge direkt auf `.` oder `?.`, ist sie eine Ganzzahl“. `Cres.g4`:247–250 dagegen: „`t.0.1` liest der Lexer als `t . 0.1` (FloatLiteral)“, `postfixOp : ('.' | '?.') (identifier | IntLiteral | FloatLiteral)`. Outline Kap. 2 (Gleitkommazahlen) nennt die Ausnahme nicht.
- Programm 1:
```
i32 main(string[] args) {
    ((i32, i32), i32) t = ((1, 2), 3);
    i32 x = t.0.1e5;
    print(x.toString());
    return 0;
}
```
- Programm 2 (Leerraum und Kommentar nach dem Punkt):
```
i32 main(string[] args) {
    ((i32, i32), i32) t = ((1, 2), 3);
    i32 x = t. 0.1 + t./*c*/0.1;
    print(x.toString());
    return 0;
}
```
- Erwartet: überall dasselbe Urteil.
- Beobachtet: ANTLR nimmt Programm 1 (`t.0.1e5`, ebenso `t.1.0e10.2`) an; beide Umsetzungen (`afterDot` im Lexer) lesen `1 e5` und melden „Expected ';', found 'e5'“. Das „direkt“ aus R-4.49 gilt in der Umsetzung auch über Leerraum und Kommentare hinweg (Programm 2 wird angenommen und gibt `4` aus).
- Vorschlag: Regel in Kapitel 2 aufnehmen; in der Grammatik ein Token ohne Exponenten verwenden oder den Kommentar um den Prüfschritt ergänzen.

<a id="pb-288"></a>
#### PB-288 `own` wird an jeder Stelle eines Typs angenommen; Outline 3.4, `Cres.g4` und die Designentscheidungen erlauben es nur an Parametern und Lambdas

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** `own` ist nach der Entscheidung vom 23.12.2026 nur noch erlaubt, wo ein Wert besessen wird; an den übrigen Stellen melden beide Parser den Grund (vor Schleifenvariablen, hinter `as` und `ref`, in `cast<…>`, neben `mut`, vor einem Teil eines geliehenen Tupels). Gerüst 3.1 Nr. 29 und 3.4, Kopf von `Cres.g4`, R-4.2, R-4.8, R-4.23, R-8.23, R-10.1 und R-10.19 sind berichtigt. Tests: Kapitel 4 `n126`, `n127`, Laufzeit `l68`; Kapitel 5 `n398`; Kapitel 8 `n406`; Kapitel 10 `n65`, `n66`; Grammatik `pos/26` und `neg`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Widerspruch (Spezifikation gegen Umsetzung und gegen sich selbst)
- Regel/Stelle: `Cres Specification Outline.de.md`:159 („`own` nur an Parametern und Lambdas.“, als Regel, „die ein späterer Prüfschritt übernehmen muss“), `Cres.g4`:9–10 („"own" ist nur an Parametern und Lambdas erlaubt“), `Cres Design Decisions.de.md`:45. Dagegen schreibt die Standardbibliothek überall `own T pop()`, `own Thread<T>` und `Func<own Foo, void>` (R-4.37), und R-4.2 sagt „Werte primitiver Typen … haben keine Besitzform“.
- Programm (wird ohne Meldung angenommen, Ausgabe `x` und `1`):
```
class B { public: constructor() {} }
class C { public: own B b; constructor() { b = new B(); } static own i32 f() { return 1; } }
i32 main(string[] args) { own i32 a = C::f(); own C c = new C(); B[] v = [new B()]; for (own B x : v) { print("x"); } print(a.toString()); return 0; }
```
  Ebenso angenommen: `static const own i32 X = 1;`, `(own B, i32) t`, `enum E { V(own B b) }`, `cast<own i64>(1)`, `b as own C`, `mut own B b`. In `for (own B x : v)` ist `x` trotz `own` ein lesender Borrow.
- Erwartet: eine Meldung oder ein Text, der die erlaubten Stellen nennt (Parameter, Rückgabetyp, Typargumente von `Func`, Lambdas).
- Beobachtet: beide Prüfer nehmen alles an; zur Laufzeit wirkt `own` dort nicht (keine falschen Werte, kein Speicherfehler, ASan geprüft). Abgelehnt wird es nur bei `catch (own E e)` (R-9.6), `ref own B`, `own shared B`, `new own B()`.
- Vorschlag: Outline 3.4 und Kopf der Grammatik berichtigen; `own` vor einer Schleifenvariablen, vor kopierbaren Typen und hinter `as`/`cast<` ablehnen (es behauptet dort etwas Falsches).
- Dazu die Texte: `Cres Types.de.md:49` erlaubt `own` vor jedem Klassen-, Array-, Tupel- und Funktionstyp; die Bibliothek schreibt es am Rückgabetyp (`cresc/std/cres/io/Io.cres:9` `static own File open(string path)`, `collections/Deque.cres:50` `own T popBack() mut`), der Compiler auch am Feld. `for (own B b : v)` wird sogar über `shared B[]` angenommen.

<a id="pb-289"></a>
#### PB-289 Geschachteltes Tupelziel `((x, y), z) = …`: nach R-8.19 ein Ziel, beide Prüfer lehnen es ab

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Umgesetzt statt ausgeschlossen: Ein Tupelziel darf Tupelziele enthalten (R-8.4, R-8.19), in beiden Prüfern und allen Laufzeiten; der falsche Folgefehler mit dem Typ `?` ist weg. Tests: Kapitel 8, Laufzeit `l176`, `l177`, `n407`, `n408`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Ungenauigkeit der Regel
- Regel/Stelle: R-8.19 (`Cres Statements and Expressions.de.md`:82): „Ziel ist eine Variable, ein Feld, …, ein Tupelelement … oder ein Tupel aus Zielen“ – ein Tupel aus Zielen ist danach selbst ein Ziel. Grammatik nimmt es an (`tupleExpr` links von `=`). Checker.cres:4446, body.rs:2701.
- Programm:
```
i32 main(string[] args) {
    i32 x = 0; i32 y = 0; i32 z = 0;
    ((x, y), z) = ((1, 2), 3);
    print($"{x} {y} {z}");
    return 0;
}
```
- Erwartet: Zuweisung an drei Variablen, oder ein Text, der Schachtelung ausschließt.
- Beobachtet: beide „[R-8.19] Invalid assignment target“ am inneren Tupel und als Folgemeldung „[R-4.34] ((i32, i32), i32) is incompatible with (?, i32)“ (ein Typ `?`, den es nicht gibt).
- Vorschlag: „oder ein Tupel aus solchen Zielen, selbst nicht geschachtelt“; Folgemeldung unterdrücken.

<a id="pb-290"></a>
#### PB-290 Interpolationsliteral als Anweisung und hinter `discard`: Umschreibung wird sichtbar

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Die Umschreibung der Interpolation trägt einen Vermerk (`$pad`), an dem beide Compiler sehen, dass kein Aufruf dasteht: `discard $"{a}";` ist R-8.14, `$"{a}";` ein Syntaxfehler wie `$"x{a}";` (R-8.12). Tests: Kapitel 8, `n409` bis `n411`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfer gleich)
- Regel/Stelle: R-8.12 (nur Aufruf, `++`/`--`, Zuweisung), R-8.14 („`e` ist ein Aufruf …; sonst ist `discard` ein Fehler“), Outline 3.1 Nr. 1. Ursache: `Parser.interpolation` ersetzt `$"{a}"` schon beim Parsen durch den Aufruf `a.toString()`.
- Programme (jedes für sich):
```
i32 main(string[] args) { i32 a = 1; discard $"{a}"; discard $"{a:5}"; return 0; }
i32 main(string[] args) { i32 a = 1; discard $"x{a}"; return 0; }
i32 main(string[] args) { i32 a = 1; $"{a}"; return 0; }
i32 main(string[] args) { i32 a = 1; $"x{a}"; return 0; }
```
- Erwartet: überall dieselbe Meldung (kein Aufruf).
- Beobachtet: `discard $"{a}";` und `discard $"{a:5}";` werden angenommen (Programm 1), `discard $"x{a}";` (Programm 2) und `discard $"";` sind „[R-8.14] discard requires a call“; `$"{a}";` meldet „[R-8.13] The call result is unused (use discard to ignore it)“, `$"x{a}";` „[Syntax] Expression cannot be used as a statement“.

<a id="pb-291"></a>
#### PB-291 `t.0()` ruft den Funktionswert in einem Tupel nicht

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** `t.0(x)` ruft den Funktionswert im Element auf (R-10.17, R-4.49), auch hinter `?.`, unter Feldern, Indizes und Aufrufen; Meldungen nennen `.0` statt `$0`. Tests: Kapitel 10, Laufzeit `l29`, `n67` bis `n69`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüfer zu streng, Meldung zeigt einen internen Namen
- Regel/Stelle: R-10.17, R-4.49
- Programm:
```
i32 main(string[] args) { (Func<i32>, i32) t = (own () => 7, 1); print(t.0().toString()); return 0; }
```
- Erwartet: `7`; `(t.0)()` und `v[0]()` gehen.
- Beobachtet: `[R-7.1] (Func<i32>, i32) has no method $0`.

<a id="pb-292"></a>
#### PB-292 Fehlendes `;` nach einem Namen: „Expected '::', found …“

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Nach einem Namen steht jetzt „Expected ';'“ (oder `)`, `}`) statt „Expected '::'“. Die Programme des Befunds und 18 weitere Zeilen mit fehlendem Trennzeichen ergeben in `cresc` und `crescc` dieselben Meldungen.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Ungenauigkeit (Meldungstext, beide Parser gleich)
- Regel/Stelle: `Parser.cres`:2434 `error` (längste gelesene Alternative); nach einem Namen ist das die Typangabe vor `::`.
- Programm:
```
i32 main(string[] args) {
    i32 b = 1;
    i32 a = b
    i32 c = 2;
    return 0;
}
```
- Beobachtet: `4:4 [Syntax] Expected '::', found 'i32'`; nach einer Zahl, `)` oder einem Aufruf steht dort richtig „Expected ';'“. Gleiche irreführende Meldung bei den häufigsten Tippfehlern: `return b }`, `if (b = 1)`, `f(a b)`, `x = a b;`, `A::id<i32>(1)`, `1 + (i32 a) => a`, `$"{a b}"`.
- Erwartet: „Expected ';'“ (bzw. `)`), höchstens ergänzt um `'::'`.

<a id="pb-293"></a>
#### PB-293 Nach einem Syntaxfehler melden beide Prüfer falsche Folgefehler in anderen Dateien, zuerst „The executable has no main“

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Hat eine Datei keinen Syntaxbaum, melden beide Compiler nur die Syntaxfehler aller Dateien und die Fehler beim Laden (R-1.5). Tests: Kapitel 11, `n37`, `n38`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Ungenauigkeit (Fehlererholung)
- Regel/Stelle: R-11.14, R-11.7, R-11.8. Eine Datei mit Syntaxfehler liefert keine Deklarationen; die Prüfung läuft trotzdem weiter.
- Programm: Projekt, dessen `src/main.cres` nur `i32 main(string[] args) { i32 a = ; return 0; }` enthält, mit dieser `cres.yaml`:
```
name: p
version: 0.1.0
type: executable
main: src/main.cres
sources:
  - src
```
- Beobachtet: erste Zeile `cres.yaml:1:0 [R-11.14] The executable has no main`, erst danach der Syntaxfehler. Steht der Fehler in `src/a/Item.cres`, folgt je Verwendung `[R-11.7] Unknown type a.Item`, `[R-11.8] Unknown type Item`. Derselbe erste Satz erscheint bei einer Datei mit BOM (PB-294).
- Erwartet: Bei einem Syntaxfehler keine Meldungen darüber, was in der Datei fehlt.

<a id="pb-294"></a>
#### PB-294 Eine Datei mit UTF-8-BOM wird abgelehnt, mit einer Meldung, die man nicht lesen kann

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Eine BOM am Dateianfang wird überlesen, auch vor `#if` (Kapitel 2, R-11.1); für `cres.yaml` und `cres.lock` siehe PB-305. `crescc fmt` schreibt die Datei ohne BOM zurück. Test: Kapitel 11, Laufzeit `l07_byte_order_mark`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Lücke
- Regel/Stelle: R-11.1 („in UTF-8 kodiert“) und Outline Kap. 2 sagen nichts zur BOM (Windows-Werkzeuge wie PowerShell 5 `Out-File -Encoding utf8` schreiben sie).
- Programm: die Bytes `EF BB BF`, danach `i32 main(string[] args) { return 0; }` (erzeugen mit Python: `open("b.cres","wb").write(b"\xef\xbb\xbfi32 main(string[] args) { return 0; }\n")`).
- Erwartet: Die BOM am Dateianfang wird überlesen, oder die Meldung nennt sie. Eine Regel dazu fehlt.
- Beobachtet: beide `1:0 [Syntax] Expected type declaration, unexpected character '﻿'` (das Zeichen ist unsichtbar); beginnt die Datei mit `#if`, lautet die Meldung „#endif without a matching #if“, weil die erste Zeile nicht als Direktive gilt.
- Vorschlag: BOM am Dateianfang überlesen oder eigens melden („Datei beginnt mit einer BOM“).

<a id="pb-295"></a>
#### PB-295 Direktiven: Leerraum, `\r`, Blockkommentare und Restzeichen

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** R-11.23 und R-11.25 legen Leerraum, Kommentare, Text hinter `#else` und `#endif` und inaktive Zweige fest; die Meldungen nennen den Grund, und beide Umsetzungen schreiben unlesbare Zeichen gleich (`U+00A0`). Tests: Kapitel 11, `a05`, `n39` bis `n44`; Unit-Tests in `cres-syntax`.
- Schwere: **niedrig** · Betrifft: Regel
- Art: Lücke / Ungenauigkeit (beide Umsetzungen und `tools/preprocess.py` gleich, 1500 Zufallsprogramme ohne Abweichung)
- Regel/Stelle: R-11.23 („erstes Zeichen nach Leerraum“), Outline Kap. 2
- Programme (jedes für sich; zu Punkt 2 und Punkt 4):
```
i32 main(string[] args) {
/*
# Titel
*/
    return 0;
}
```
```
#if true
i32 main(string[] args) { return 0; }
#endif foo
```
- Erwartet: Eine Festlegung zu Punkt 1 bis 3; bei Punkt 4 eine Meldung, die den Rest der Zeile nennt; bei Punkt 5 derselbe Text in beiden Umsetzungen.
- Beobachtet:
  1. Leerraum vor `#` ist hier jedes Unicode-Leerzeichen (NBSP, U+3000, Seitenvorschub), überall sonst sind diese Zeichen „unexpected character“.
  2. Eine Zeile mit `#` in einem Blockkommentar gilt als Direktive: `/*` / `# Titel` / `*/` ergibt „unknown directive # Titel“, ein `#if x` darin „unterminated block comment“. Der Text sagt es nur mittelbar („vor dem Parsen“).
  3. Ein einzelnes `\r` beendet einen `//`-Kommentar und gilt als Leerraum, zählt aber nicht als Zeilenende (Zeilennummern, Direktiven).
  4. `#else foo`, `#else if x` und `#endif foo` melden „#else without a matching #if“, obwohl ein `#if` offen ist; der Grund ist der Rest der Zeile. `# if x` (in C üblich) ist „unknown directive“, ohne Hinweis auf das Leerzeichen.
  5. Der Text der Meldung `invalid condition "…"` ist bei `\` und `\r` in der Bedingung verschieden: cresc gibt sie maskiert aus (`\\`, `\r`), crescc roh (ein `\r` steht dann im Meldungstext).
- Dazu inaktive Zweige: `#if release` ⏎ `#define X` ⏎ `#endif` und `#if (` in einem inaktiven Zweig sind Fehler, obwohl R-11.25 inaktive Zeilen ungeprüft lässt. Nur ein Kommentar im Kopf von `Preprocessor.cres` sagt, dass die Bedingungen von Direktiven immer geprüft werden.
- Vorschlag: in R-11.25 festhalten, dass Direktiven zeilenweise vor den Kommentaren erkannt und auch in inaktiven Zweigen geprüft werden; eine eigene Meldung für Text hinter `#else` und `#endif`.

<a id="pb-296"></a>
#### PB-296 Meldungen im Interpolationsliteral: eine Meldung für sechs Fehler, Kommentare im Platzhalter uneinheitlich

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Jeder Fehler in einem Interpolationsliteral hat seinen eigenen Grund und seine Stelle; Kommentare in einem Platzhalter sind verboten (Kapitel 2, R-8.29). Tests: Kapitel 8, `n412` bis `n414`, Laufzeit `l178`; ein Unit-Test in `cres-syntax` hält 24 Meldungen mit Spalte fest.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Ungenauigkeit / Lücke (beide Umsetzungen gleich)
- Regel/Stelle: Outline Kap. 2 (Interpolationsliterale). `Lexer.cres`:296–330 `interpEnd` sucht das Ende, ohne Kommentare zu kennen.
- Programme (jedes für sich): 1. falsche Escape-Folge weit hinten, 2. Kommentare, die angenommen werden (Ausgabe `1`, `1`), 3. ein Kommentar, der abgelehnt wird
```
i32 main(string[] args) {
    i32 a = 1;
    print($"ein langer Text mit {a} und \q am Ende");
    return 0;
}
```
```
i32 main(string[] args) {
    i32 a = 1;
    print($"{a /* : */}");
    print($"{a // x}");
    return 0;
}
```
```
i32 main(string[] args) {
    i32 a = 1;
    print($"{a /* } */}");
    return 0;
}
```
- Erwartet: Meldung mit Grund und Stelle wie beim gewöhnlichen String; eine Aussage in Kapitel 2, ob Kommentare im Platzhalter erlaubt sind.
- Beobachtet:
  1. Falsche Escape-Folge, einzelnes `}`, offener Platzhalter, Zeilenumbruch, falscher String im Platzhalter und fehlendes `"` melden alle nur „invalid interpolated string literal“ am **Anfang** des Literals (Programm 1: Spalte 10, der Fehler steht 30 Zeichen weiter). Ein gewöhnlicher String sagt „invalid escape sequence“. Bei langen Literalen ist die Stelle nicht zu finden.
  2. Kommentare: `$"{a /* : */}"`, `$"{a /* ( */}"` und `$"{a // x}"` werden angenommen, `$"{a /* } */}"` und `$"{a /* " */}"` abgelehnt. Kapitel 2 sagt nichts über Kommentare im Platzhalter; `run_tests.py` lehnt auch die ersten beiden ab.
- Vorschlag: Kommentare im Platzhalter verbieten oder überall überlesen; Meldung mit Grund und Stelle.

<a id="pb-297"></a>
#### PB-297 Falsche Begründung in vier Meldungen

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Alle vier Meldungen nennen den Grund: zu große Elementnummer (R-4.49), `break` und `continue` aus `finally` (R-9.10), `mut` vor den Daten einer Variante an der Deklaration (R-4.29), Gleitkommaliteral neben einer Ganzzahl mit dem Rat `cast<f64>` (R-4.7). Tests: Kapitel 4, `n128` bis `n130`; Kapitel 9, `n34`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Ungenauigkeit (beide Prüfer gleich)
- Regel/Stelle: R-4.49; R-9.10; R-5.9 und R-4.29; R-4.7
- Programme (jedes für sich, zu Punkt 1 bis 4):
```
i32 main(string[] args) { (i32, i32) t = (1, 2); print(t.4294967296.toString()); return 0; }

i32 main(string[] args) { while (true) { try { } finally { break; } } return 0; }

class B { public: constructor() {} }
enum E { V(mut B b), N }
i32 main(string[] args) { B b = new B(); E e = E::V(mut b); return 0; }

i32 main(string[] args) { i32 m = 3; f64 t = m + 2.5; print(t.toString()); return 0; }
```
- Erwartet: Meldungen, die den wirklichen Grund nennen (je Punkt unten).
- Beobachtet:
  1. R-4.49: `t.4294967296` → „The element number 4294967296 must be written without a leading zero and without _“ (hat weder das eine noch das andere; `t.2` meldet richtig „has no element 2“).
  2. R-9.10: `while (true) { try { } finally { break; } }` → „break outside a loop“ (es gibt eine Schleife; `return` meldet an derselben Stelle richtig „would exit a finally block“).
  3. R-5.9: Enum mit `V(mut B b)` und `E::V(mut b)` → „The payload field b is not a mutable borrow“, obwohl es genau so deklariert ist. `mut` in der Nutzlast nehmen beide Prüfer an, es hat aber keine Wirkung (`E::V(new B())` geht); die Grammatik lässt es zu (`enumVariant: identifier ('(' paramList ')')?`), R-4.29 sagt aber „Ein Enum-Wert besitzt seine Daten“. Besser an der Deklaration ablehnen.
  4. R-4.7: `i32 m = 3; f64 t = m + 2.5;` (auch `m < 3.5`, `m * 0.5`, `i32 k = 2.0;`) → „A floating-point literal is outside the range of i32“. 2.5 liegt im Bereich; der Grund ist, dass der andere Operand den Typ bestimmt und ein Gleitkommaliteral nie einen Ganzzahltyp annimmt. Ein Hinweis auf `cast<f64>(m)` hilft; R-4.7 sagt diesen häufigen Fall auch nur mittelbar.

<a id="pb-298"></a>
#### PB-298 Ein Fehler im Argument eines überladenen Aufrufs wird nur als „ambiguous“ gemeldet

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** Nach dem Neubau der Auflösung blieb: Ein für sich falsches Argument ergab weiter nur „ambiguous“ oder „no matching“. Jetzt meldet der Prüfer den Fehler des Arguments, auch bei abgeleiteten Typargumenten. `A::h([])` bleibt mehrdeutig. Tests: Kapitel 7, `n168` bis `n170`.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Ungenauigkeit (Meldung)
- Regel/Stelle: R-7.17 (Sprache), hier wegen der Diagnose im Editor und in `diagnose`.
- Programm:
```
class A {
public:
    static void f(i32 a) { }
    static void f(string a) { }
}
i32 main(string[] args) {
    A::f(unbekannt);
    return 0;
}
```
- Erwartet: `[R-8.16] unbekannt is not defined here`, wie ohne die zweite Überladung.
- Beobachtet: beide Compiler nur `[R-7.17] The call to f is ambiguous`; ebenso `A::f(A::nix())` und `Thread::sleep(Duration::gibtsnicht(5))` (die eigentliche Ursache, ein Tippfehler im Namen der Methode, steht nirgends). Bei einem nicht überladenen Aufruf ist die Meldung richtig (R-7.27, R-8.16).

<a id="pb-299"></a>
#### PB-299 R-8.29: `byte` und `toString() mut` im Platzhalter sind nicht geregelt

- **Stand 24.12.2026: behoben, eingecheckt als a8a315d1.** R-8.29 und R-13.11 nennen `byte`; ein `toString()` mit `mut` zählt im Platzhalter nicht und ist dort ein Fehler. Tests: Kapitel 8, Laufzeit `l179`, `n415`.
- Schwere: **niedrig** · Betrifft: Regel
- Art: Lücke
- Regel/Stelle: R-8.29 zählt auf: „`string`, Ganzzahl- und Gleitkommatypen, `char`, `bool` sowie Klassen- und Mixin-Typen“ und „Ein Platzhalter mit einem Typ `T?` ist ein Fehler …, ebenso einer mit einem anderen Typ (Vektor, Tupel, Funktionswert, Enum, Typ-Parameter)“; R-13.11 legt `toString()` „für jeden Ganzzahl- und Gleitkommatyp“ fest; `byte` ist nach R-4.5 keiner von beiden. „Ihr Wert wird nur gelesen“.
- Programm:
```
class A { i32 n; public: constructor() { n = 0; } string toString() mut { n++; return n.toString(); } }
i32 main(string[] args) {
    byte b = cast<byte>(cast<ui8>(200)); A a = new A();
    print($"{b}{b:5}"); print($"{a}{a}");
    return 0;
}
```
- Erwartet: Nach dem Wortlaut wäre `byte` im Platzhalter ein Fehler; gewollt ist wohl die Annahme, dann muss R-8.29 es nennen.
- Beobachtet: alle Umsetzungen geben `200  200` bzw. `12` aus; der zweite Platzhalter verändert also das Objekt. An einem nur geliehenen Wert folgt richtig R-5.10.
- Vorschlag: `byte` in R-8.29 und R-13.11 aufnehmen; sagen, ob ein `mut toString()` zählt.

<a id="pb-300"></a>
#### PB-300 `replace(mut ziel, wert)` wertet zuerst den Wert, dann die Teilausdrücke des Ziels aus

- **Stand 24.12.2026: behoben, eingecheckt als b3c9d5dd.** `replace(mut ziel, wert)` und `take`: erst die Aufrufe und Indizes des Ziels, dann der Wert, dann der Austausch am neu bestimmten Ort (R-8.4, E-Ersetzen). Tests: Kapitel 8 `l149` (umgekehrt), `l182`, `l184`. Fehlerkatalog: `cgen-replace-value-first`, `vml-replace-value-first`.
- Schwere: **niedrig** · Betrifft: Regel, alle
- Art: Widerspruch
- Regel/Stelle: R-8.2 („die Argumente eines Aufrufs“ von links nach rechts, Cres Statements and Expressions.de.md:23) gegen E-Ersetzen (Cres Ownership Core Calculus.de.md:185, 430: `e` zuerst). VmLower.cres:5191–5204.
- Programm: `string old = replace(mut v[U::p("idx", 1)], U::p("val", 5).toString());`
- Beobachtet: alle drei `val` vor `idx`; `i64 i = 0; replace(mut v[i], (++i).toString())` trifft v[1].
- Frage: Kapitel 8 sollte `replace` (und `take`) bei der Auswertungsreihenfolge nennen.
- Programm (vollständig; Ausgabe in allen dreien `val`, `idx`, `b5`, `5a1`; mit den Argumenten von links nach rechts wäre es `idx`, `val`, `b5`, `a15`):
```
class U { public: static i64 p(string s, i64 v) { print(s); return v; } }
i32 main(string[] args) { string[] v = ["a", "b"]; string old = replace(mut v[U::p("idx", 1)], U::p("val", 5).toString()); print(old + v[1]); i64 i = 0; old = replace(mut v[i], (++i).toString()); print(old + v[0] + v[1]); return 0; }
```
- Dazu die Zuweisung zum Vergleich: `a[c.inc("ort")] = c.inc("wert")` ergibt `ort1`, `wert2`, `replace(mut a[c.inc("ort")], c.inc("wert"))` dagegen `wert1`, `ort2`.

## Teil I – Werkzeuge

### I1 Projektdatei, Pakete, Verzeichnis

<a id="pb-301"></a>
#### PB-301 Warnung R-15.14 (`allowNative` ohne C-Code) ist in crescc und cresi ein Fehler, `lock` schreibt nichts

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** `Program` übernimmt die Meldungen des Ladens samt Merkmal `warning`; `lock` bricht nur bei Fehlern ab, `project` zeigt `warning` (crescc, cresi, cresc). R-8.1 nennt R-15.14 und R-15.19. Tests: `a01_allow_native_without_c_code`, `a02_native_library_not_used` (Kapitel 15, `# WARNUNG`), `check.py cli`.
- Schwere: **mittel** · Betrifft: crescc, cresi
- Art: Implementierungsfehler
- Regel/Stelle: R-15.14 („`allowNative: true` an einer Abhängigkeit ohne C-Code ist eine Warnung.“), R-8.1 („verhindern die Übersetzung aber nicht“). Ursache: `cres-compiler/front/src/compiler/sema/Program.cres:383-385` kopiert `ws.diags` mit `new Diag(d.file, d.line, d.col, d.rule, d.message)` und verliert `warning`; `cres-compiler/src/main.cres:552` (`lock`) und Rust `cresc/src/main.rs:280` brechen bei jeder Meldung ab, auch bei Warnungen; `main.cres:476` (`project`) zeigt sie als `error`.
- Programm: Projekt mit
```yaml
dependencies:
  - name: lib
    path: ../lib
    allowNative: true      # lib ist nicht native
```
- Erwartet: Warnung, Programm läuft und gibt `1` aus; `lock` schreibt `cres.lock`.
- Beobachtet: `crescc diagnose/run/build/build -g/c` und `cresi run`: `error cres.yaml:8:0 [R-15.14] allowNative is set, but 'lib' brings no C code`, Exit-Code 1. `cresc check/run`: `Warning`, läuft. `crescc lock` und `cresc lock`: geben die Warnung aus, Exit-Code 1, keine `cres.lock`.
- Vorschlag/Frage: Flag mitkopieren; `lock` nur bei Fehlern abbrechen; Test `accepted/` mit `WARNUNG` in ch15 fehlt.
- Der Fall tritt schon ein, wenn eine neue Fassung einer Bibliothek ihren C-Code verliert.
- Projekt dazu:
```
//-- cres.yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
dependencies:
  - name: a
    path: libs/a
    allowNative: true
//-- src/main.cres
using a.A;
i32 main(string[] args) { print(A::one().toString()); return 0; }
//-- libs/a/cres.yaml
name: a
version: 0.1.0
type: library
sources: [src]
//-- libs/a/src/a/A.cres
package a;
export class A { public: static i32 one() { return 1; } }
```

<a id="pb-302"></a>
#### PB-302 `build`, `run`, `cresi run` und `cresc run` melden Warnungen nie

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** `build`, `run`, `run --interp`, `cresi run` und `cresc run` geben Warnungen auf der Standardfehlerausgabe aus (R-8.1); ein Programm mit Warnungen kommt nicht als Ganzes in den Bau-Cache und nicht in den Bytecode-Cache, damit jeder Lauf sie zeigt (T-8.4). R-8.1 zählt jetzt alle Pflichtwarnungen auf. Prüfung: `check.py cli` und `native`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler / Widerspruch
- Regel/Stelle: R-8.1: Warnungen „müssen gemeldet werden“; Introduction (Aufgaben eines Compilers: „die verlangten Warnungen meldet“). Ursache: `cres-compiler/src/main.cres:345-356` gibt Meldungen nur aus, wenn ein Fehler dabei ist; ebenso `interp/src/main.cres:51`.
- Programm: `i32 main(string[] args) { print("a"); return 0; print("b"); }`
- Erwartet: `crescc build`/`run` melden R-8.27 (z. B. auf stderr) und bauen.
- Beobachtet: `crescc diagnose`/`cresc check` melden `src/main.cres:4:4 [R-8.27] Unreachable code`; `crescc build`, `crescc run`, `cresi run`, `cresc run` geben nichts aus.
- Vorschlag/Frage: Warnungen beim Bauen auf stderr ausgeben. Nebenbei widerspricht sich R-8.1: „in Version 1 nur bei unerreichbarem Code (R-8.27)“ – verlangt sind auch R-9.7 (catch hinter Oberklasse) und R-15.14.

<a id="pb-303"></a>
#### PB-303 `cres.yaml`, die sich nicht lesen lässt, wird stillschweigend übergangen; ein Ordner ohne `cres.yaml` gilt als „ok“

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Eine fehlende oder unlesbare `cres.yaml` ist ein Fehler R-11.13, bei einer Abhängigkeit an ihrem Eintrag (R-11.15), in allen drei Programmen mit demselben Text. Tests: `n63_dependency_without_project_file`, `check.py cli` (Latin-1, fehlende Datei).
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler
- Regel/Stelle: R-11.13 („Jedes Projekt hat … eine Datei `cres.yaml`“); `cres-compiler/front/src/compiler/project/Project.cres:928-933` (loadProject liefert -1 ohne Meldung), Rust gleich.
- Programm: gültiges Projekt, dessen `cres.yaml` ein Latin-1-Zeichen im Kommentar enthält (`# \xe4`), oder `crescc diagnose @STD ORDNER_OHNE_YAML`.
- Erwartet: Fehler an `cres.yaml` (nicht lesbar bzw. fehlt), wie bei nicht lesbaren Quelldateien (`[R-11.1] Could not read file`).
- Beobachtet: `cresc check`: `ok`, Exit-Code 0; `crescc diagnose`: keine Meldung; danach `Missing main` (cresc, cresi) bzw. der Linkerfehler aus PB-323 (crescc).

<a id="pb-304"></a>
#### PB-304 `symbols` darf vordefinierte Symbole setzen: `debug` und `release` zugleich wahr

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Eigene Symbole müssen ASCII-Bezeichner sein, keine Schlüsselwörter und keines der vom Compiler gesetzten Symbole (R-11.24), auch in der Liste des anderen Modus. Tests: `n67_symbol_set_by_compiler`, `n68_symbol_is_keyword`, `n69_symbol_with_hyphen`; die gültige Nachbarform deckt `l01_conditional_compilation`.
- Schwere: **mittel** · Betrifft: alle
- Art: Lücke / Implementierungsfehler
- Regel/Stelle: R-11.24 („Gesetzt ist genau eines von `debug` und `release`, genau eines von `windows`, `linux` und `macos`“); keine Prüfung in `Project.cres` / `project.rs:606-621`.
- Programm: `symbols:\n  debug: [release, linux]` und `#if release … #endif #if debug … #endif #if linux … #endif`
- Erwartet: Fehler an der Zeile (Name vergeben) oder eine Regel dazu.
- Beobachtet: alle drei: `release`, `debug`, `linux` gelten unter Windows gleichzeitig. Auch `foo-bar`, `""`, `1x`, `if` (keine Bezeichner, in `#if` nicht verwendbar) werden ohne Meldung angenommen.

<a id="pb-305"></a>
#### PB-305 Der YAML-Leser deutet gültige YAML-Schreibweisen still anders; die Teilmenge ist nirgends festgelegt

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Beide YAML-Leser nehmen genau die in R-11.13 festgelegte Teilmenge und melden alles andere an seiner Zeile mit gleichem Text (doppelte Schlüssel, offene Anführungszeichen, Tabulatoren, `{…}`, `---`, …); Anführungszeichen, `#` und Kommas darin zählen richtig. Eine BOM am Anfang von `cres.yaml` und `cres.lock` wird überlesen. Tests: `n45_…` bis `n60_…`, `l08_forms_of_values`, `l09_byte_order_mark_in_project_file`, `check.py cli`.
- Schwere: **mittel** · Betrifft: alle
- Art: Lücke / Implementierungsfehler
- Regel/Stelle: R-11.13 („nur die YAML-Formen, die für diese Einträge nötig sind“) legt weder Anführungszeichen noch Einrückung, doppelte Schlüssel oder Kommentare fest. `front/src/compiler/project/Yaml.cres:45-55, 102-145`, `cres-sema/src/yaml.rs` (beide gleich).
- Beobachtet (beide Compiler gleich):
  - Doppelter Schlüssel ohne Meldung: bei `name`, `version`, `dependencies` gilt der **erste** Eintrag, bei `symbols: debug:` der **letzte**. Ein zweiter Block `dependencies:` geht still verloren; gemeldet wird nur `Unknown type two.B` in der Quelldatei.
  - `sources: ["a, b"]` wird an dem Komma in den Anführungszeichen geteilt (`"a` und `b"`), `- 'src # x'` am `#` abgeschnitten (nur `"` zählt als Anführungszeichen).
  - `name: "demo` (nicht geschlossen) wird angenommen, der Wert enthält das `"`.
  - `-   name: lib` mit passend eingerückten Folgezeilen: `Unexpected indentation`; `name:<Tab>demo`: `Expected a key`; `"name": demo`: `Unknown entry '"name"'`; `---` am Anfang: `Expected a key`.
  - Eine BOM am Anfang (Windows-Editoren) ergibt `Unknown entry '<unsichtbar>name'` und `Missing entry 'name'`; in `cres.lock` `Expected a key`; in einer `.cres`-Datei `unexpected character '<unsichtbar>'`. R-11.1 sagt zu einer BOM nichts.
- Erwartet: Was nicht zur Teilmenge gehört, ist ein Fehler an seiner Zeile; doppelte Schlüssel sind ein Fehler (YAML 1.2 verlangt eindeutige Schlüssel).
- Vorschlag/Frage: Teilmenge in R-11.13 festlegen (Schreibweisen, Anführungszeichen, doppelte Schlüssel, BOM) und Abweichungen ablehnen.
- Dazu: `defines: ["NAME=\"x\""]` erreicht den C-Compiler mit den Rückstrichen und scheitert dort (alle Umsetzungen gleich); `'NAME="x"'` und die Blockliste gehen. Auch das gehört in die Festlegung der Teilmenge (R-15.19 verweist darauf).

<a id="pb-306"></a>
#### PB-306 Pfade in `cres.yaml`: Groß-/Kleinschreibung und absolute Pfade behandeln crescc und cresc verschieden

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Projektordner und `main` vergleicht `crescc` wie `cresc` über den aufgelösten Pfad, unter Windows ohne Rücksicht auf die Schreibung; absolute Pfade sind überall erlaubt (R-11.13). Symbolische Links löst weiterhin nur `cresc` auf. Prüfung: `check.py cli`.
- Schwere: **mittel** · Betrifft: verschieden
- Art: Implementierungsfehler (Umsetzungen verschieden) und Lücke
- Regel/Stelle: R-11.13, R-11.15, R-11.26 („ein Pfad relativ zum Projektverzeichnis“) sagen nichts zu absoluten Pfaden und zur Schreibung unter Windows. `Project.cres:914` vergleicht Projektordner als Text, `project.rs` kanonisiert; `Path::join` hängt einen absoluten Pfad an, Rust `Path::join` ersetzt.
- Programm/Beobachtet (Windows):
  - Diamant: Programm nennt `path: ../lib`, Bibliothek `two` nennt `path: ../LIB`: `crescc`/`cresi`: `error src/main.cres:1:0 [R-11.12] lib.A cannot be used here`; `cresc`: läuft, Ausgabe 3.
  - `main: src/Main.cres` bei der Datei `src/main.cres`: `crescc`/`cresi`: R-11.14, `cresc`: läuft.
  - Zyklus über `../LIB`: Meldung an verschiedenen Stellen.
  - Absoluter Pfad (`path: C:/…/lib`, `sources`, `main`, `registry: C:/…/reg`): `cresc` nimmt ihn an, `crescc`/`cresi` melden `…/two/C:/…/lib does not contain cres.yaml` („absoluter Pfad in registry“).
- Vorschlag/Frage: absolute Pfade ausdrücklich erlauben oder verbieten; Projektordner unter Windows ohne Rücksicht auf die Schreibung vergleichen.

<a id="pb-307"></a>
#### PB-307 Zwei lokale Ordner mit derselben Bibliothek: angenommen (zwei Versionen) oder irreführend abgelehnt

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Dieselbe Bibliothek aus zwei Ordnern ist ein Fehler R-11.19 am zweiten Eintrag, derselbe Name zweimal in einer Datei R-11.15. Tests: `n62_dependency_twice`, `n66_library_from_two_directories`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler
- Regel/Stelle: R-11.19 („Jede Bibliothek gibt es pro Programm nur in einer Version“), R-11.18 („Ein Paket gehört zu genau einer Bibliothek: Enthalten zwei Bibliotheken eines Programms dasselbe Paket …, ist das ein Fehler“).
- Programm: `dependencies: [lib → ../lib1 (1.0.0)], [lib → ../lib2 (2.0.0)]`, beide mit `package lib;`, eine enthält `A`, die andere `B`; Programm benutzt beide.
- Erwartet: Fehler an der zweiten Abhängigkeit (dieselbe Bibliothek zweimal, verschiedene Versionen, dasselbe Paket).
- Beobachtet: alle drei nehmen an und führen aus. Kommen die Ordner auf verschiedenen Wegen (über `one` und `two`) und enthalten denselben Typ, erscheint `one/src/one/T.cres:2:0 [R-11.12] lib.A cannot be used here` in einer unbeteiligten, richtigen Bibliothek. Kommt der eine direkt, der andere indirekt, laufen beide Versionen nebeneinander (Ausgabe der 2.0.0, obwohl das Programm die 1.0.0 einträgt).

<a id="pb-308"></a>
#### PB-308 Typen eines Programms in einem Paket einer Bibliothek oder unter `cres.*` ersetzen still fremde Typen

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Pakete `cres` und `cres.*` sind in jedem Projekt außer der Standardbibliothek gesperrt (R-11.17), und ein Paket gehört auch gegenüber dem Programm genau einem Projekt (R-11.18). Tests: `n64_program_in_reserved_package`, `n65_program_in_package_of_library`.
- Schwere: **mittel** · Betrifft: alle
- Art: Lücke / Implementierungsfehler
- Regel/Stelle: R-11.17/R-11.18 regeln nur Bibliotheken. Für das Programm fehlt eine Regel; die Typtabelle hat je vollständigem Namen einen Eintrag, der zuletzt geladene gewinnt.
- Programm/Beobachtet (alle drei):
  - Programm mit eigener Klasse `lib.A` und Abhängigkeit `lib` (hat `export class A`): `using lib.A;` meint still die eigene Klasse. Benutzt eine andere Bibliothek `two` das `lib.A` aus `lib`, meldet der Compiler in **deren** Quelltext `two/src/two/T.cres:2:0 [R-11.12] lib.A cannot be used here`.
  - Programm mit `package cres.math; class Math { … }`: `using cres.math.Math;` und `Math::max(1, 2)` nehmen die eigene Klasse (Ausgabe -1).
  - Programm mit `package cres.core; class Exception { … }`: `crescc diagnose` und `cresc check`/`run` nehmen es an, `crescc build/run` und `cresi run` melden über 60 Fehler in der Standardbibliothek (`EncodingException is not an Exception`, …).
- Vorschlag/Frage: Pakete `cres.*` für jedes Projekt außer `std` sperren (R-11.17) und R-11.18 auf „zwei Projekte eines Programms“ erweitern.

<a id="pb-309"></a>
#### PB-309 Unverträgliche Änderungen gehen als neue Nebenversion durch

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** R-11.31 legt die Schnittstelle fest und was unverträglich ist: Entfallenes, Geändertes und alles, was Nutzer neu erfüllen müssen (Varianten, abstrakte Methoden, Anforderungen, `copy`, Typ-Parameter), dazu der parameterlose Konstruktor, die Zerlegbarkeit und die Übertragbarkeit. Parameternamen zählen nicht. Neu: `ExportedInterface.cres`. Prüfung: `check.py registry` mit 13 Änderungen.
- Schwere: **mittel** · Betrifft: crescc
- Art: Ungenauigkeit / Widerspruch
- Regel/Stelle: R-11.21 verlangt eine neue Hauptversion, „wenn sich die exportierte Schnittstelle … inkompatibel ändert“; R-11.31 definiert das als „Entfallen oder ändern sich Teile“. Hinzugekommene Teile können aber unverträglich sein. `main.cres:597-640, 742-756`.
- Beobachtet (`crescc publish` 1.0.0 → 1.1.0 angenommen): neue Variante in `export enum` (Nutzer: `[R-8.24] switch on an enum omits variants and has no default`), erster ausdrücklicher Konstruktor (Nutzer: `[R-7.5] P has no parameterless constructor`), neue abstrakte Methode in einer exportierten abstrakten Klasse (Nutzer: `[R-7.14] h is abstract, so the class must be abstract`); ebenso eine neue Anforderung in einem `export mixin` und ein neuer `destructor`. In jedem dieser Fälle wird ein Programm, das mit 1.0.0 übersetzt, mit 1.1.0 abgelehnt. Gegenrichtung: Umbenennen eines Parameters gilt als unverträglich (neue Hauptversion), obwohl Cres keine benannten Argumente hat.
- Hinweis: Die Designentscheidungen (Zeile 229, Status [A]) teilen ebenso ein („neue Teile eine neue Nebenversion“), nennen im selben Satz aber Semantic Versioning als Grundlage; der Widerspruch steckt also schon dort.
- Vorschlag/Frage: Liste der Fälle in R-11.21/R-11.31 festlegen und diese Zusätze als unverträglich werten.

<a id="pb-310"></a>
#### PB-310 Bibliotheken mit `nativeLibraries` (und Dateinamen mit Leerzeichen, Umlaut, `+`) lassen sich aus einem Verzeichnis im Netz nicht laden

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Dateinamen im Manifest sind frei bis auf `\\`, `:` und Steuerzeichen; in Adressen stehen sie prozentkodiert (R-11.29, R-11.33), C-Dateien eingeschlossen. `publish` lehnt Namen ab, die niemand laden könnte. Prüfung: `check.py registry-net`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler
- Regel/Stelle: R-11.29/R-15.20 (C-Dateien stehen im Manifest und werden mitveröffentlicht), R-11.33, R-11.36. Ursache: `front/src/compiler/project/NetRegistry.cres:278-294` (`validRel`) und `cres-sema/src/netreg.rs:378-382` lassen nur `cres.yaml` und ASCII-Pfade auf `.cres` zu.
- Programm: Bibliothek `acme.nat` mit `native: true`, `nativeLibraries: [- name: tiny, sources: [c/tiny.c]]`; `crescc publish`, `crescc registry serve`, Programm mit `registry: http://127.0.0.1:PORT`.
- Erwartet: wie aus dem Ordner (Ausgabe 5). Der Implementierungsplan (Zeile 2321) geht davon aus: „Der Netzweg des Verzeichnisses folgt dem Manifest und brauchte keine Änderung“.
- Beobachtet: aus dem Ordner richtig, aus dem Netz in beiden Compilern `[R-11.36] The manifest of acme.nat 1.0.0 is malformed`. Ebenso für `Mein Typ.cres`, `Größe.cres`, `a+b.cres`, die `publish` ohne Hinweis annimmt (R-11.4: „ihr Name ist frei“).

<a id="pb-311"></a>
#### PB-311 `publish` ist nicht gegen gleichzeitige Aufrufe geschützt: vermischte Version, umgeschriebenes Protokoll, Abbruch nach dem Kopieren

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** `publish` und `withdraw` arbeiten unter der Sperre `.lock` im Verzeichnis, bauen die Version in einem vorläufigen Ordner, verschieben sie und nehmen sie zurück, wenn sich das Protokoll nicht fortsetzen lässt (R-11.31); das Protokoll wächst nur. Prüfung: `check.py registry` (zehn gleichzeitige Läufe, Abbruch, liegen gebliebene Sperre).
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: R-11.21 („Veröffentlichte Versionen sind unveränderlich“), R-11.31 („eine schon vorhandene Version ist ein Fehler“), R-11.34 („Das Protokoll wächst nur“). `cres-compiler/src/main.cres:716-792` prüft `Dir::exists(target)` und kopiert dann Datei für Datei an den endgültigen Platz; `RegistryLog::sync` (`NetRegistry.cres:141-202`) liest, ergänzt und ersetzt `log` ohne Sperre.
- Beobachtet:
  - Sechs gleichzeitige `publish` derselben Version aus zwei verschiedenen Ordnern: 4–6 melden `Published acme.x 1.0.0` mit bis zu vier verschiedenen Prüfsummen; im Ordner liegen Dateien aus beiden Quellen gemischt (`A.cres` von a, `B.cres` von b).
  - Vier gleichzeitige `publish` verschiedener Bibliotheken: in 11 von 16 Runden enden ein oder zwei mit `IOException: …/reg/log: File exists (os error 17)`, `No such file or directory` oder `Permission denied`, Exit-Code 1, obwohl die Version schon im Verzeichnis liegt (ein zweiter Versuch meldet dann „already published“).
  - Das Protokoll wird überschrieben statt verlängert (von 966 bzw. 483 auf 1288 Zeichen, ohne mit dem vorigen Stand zu beginnen); ein Client, der den Zwischenstand gespeichert hat, lehnt das Verzeichnis danach dauerhaft ab: `The log of registry … has been rewritten`.
  - Auch ohne Gleichzeitigkeit: Ist `log` nicht beschreibbar, endet `publish` mit `IOException: …/reg/log: Permission denied`, Exit-Code 1, die Version 1.0.1 liegt aber im Verzeichnis, wird benutzt und lässt sich nicht noch einmal veröffentlichen; im Protokoll fehlt sie, bis `registry serve` startet.
- Vorschlag/Frage: in einen vorläufigen Ordner kopieren, verschieben, `log` unter einer Sperrdatei fortschreiben.

<a id="pb-312"></a>
#### PB-312 Eine veränderte Version im Zwischenspeicher wird ohne Meldung benutzt und von `lock` festgeschrieben

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Die Prüfsumme einer Version im Zwischenspeicher wird immer mit dem Protokoll verglichen; passt sie nicht, ist das ein Fehler R-11.36, der den Ordner nennt, auch bei `lock`. Prüfung: `check.py registry-net`.
- Schwere: **mittel** · Betrifft: alle
- Art: Implementierungsfehler / Ungenauigkeit
- Regel/Stelle: R-11.36 („Ein Fehler … ist es, … wenn der geladene Ordner nicht zur Prüfsumme passt (R-11.20)“) gegen R-11.35 („eine Version, deren `cres.yaml` im Zwischenspeicher liegt, ist vollständig“). Die Prüfsumme wird ohnehin berechnet (`project.rs:902`, `Project.cres` ebenso), aber ohne `cres.lock` nicht mit dem Protokoll verglichen; mit `lock` auch nicht.
- Programm: Version laden, im Zwischenspeicher `return 1;` durch `return 666;` ersetzen, erneut übersetzen, dann `lock`.
- Erwartet: Fehler nach R-11.36.
- Beobachtet: `crescc run`, `cresc run`: Ausgabe 666, keine Meldung; `crescc lock`/`cresc lock` schreiben die Prüfsumme der **veränderten** Bibliothek in `cres.lock` (`sha256:798a…` statt der aus dem Protokoll). Fehlt eine Datei im Zwischenspeicher, erscheint nur `Unknown type acme.ok.P`.

<a id="pb-313"></a>
#### PB-313 `publish` prüft nur `debug` und das eigene Betriebssystem

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** `publish` prüft und vergleicht beide Modi mit den Symbolen des eigenen Betriebssystems; R-11.31 nennt diese Grenze. Prüfung: `check.py registry`.
- Schwere: **mittel** · Betrifft: crescc
- Art: Lücke
- Regel/Stelle: R-11.31 („Verlangt sind … eine fehlerfreie Prüfung“, ohne Angabe von Modus und System), R-11.21, R-11.24; `cres-compiler/src/main.cres`, `publish` (ein Arbeitsbereich mit den Symbolen des Debugmodus und des eigenen Systems).
- Programm: Bibliothek mit
```
export class P {
public:
#if release
    static i32 f() { return unbekannt; }
#else
    static i32 f() { return 1; }
#endif
}
```
- Erwartet: Eine veröffentlichte Version ist unveränderlich (R-11.21), also sollte `publish` jede Fassung ablehnen, die sich in einem der Modi nicht übersetzen lässt, oder der Text nennt die Grenze.
- Beobachtet: `Published acme.rel 1.0.0`, Exit-Code 0. Wer die Bibliothek mit `--release` benutzt, bekommt `error …/reg/acme.rel/1.0.0/src/acme/rel/A.cres:6:28 [R-8.16] unbekannt is not defined here`; ein Fehler unter `#if linux` geht unter Windows ebenso durch. Eine öffentliche Methode unter `#if release` oder `#if linux`, die in 1.0.1 fehlt, nimmt `publish` als Patch-Version an, dieselbe Methode unter `#if debug` lehnt es richtig ab („this needs a new major version (2.0.0, R-11.21)“).
- Hinweis: Die Designentscheidungen (Zeile 228, [E]) gehen von sechs Kombinationen je Version aus (`debug`/`release` × `windows`/`linux`/`macos`).
- Vorschlag: beide Modi prüfen und beide Schnittstellen vergleichen; für andere Systeme wenigstens in R-11.31 sagen, dass nur das eigene geprüft wird.

<a id="pb-314"></a>
#### PB-314 Doppelte oder überlappende `sources` führen zu irreführenden Fehlern; verschachtelte Projekte werden still übergangen

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Gleiche und ineinanderliegende Quellordner sind Fehler R-11.13; R-11.2 sagt, dass ein Unterordner mit eigener `cres.yaml` nicht dazugehört. Tests: `n59_source_directory_twice`, `n60_source_directory_in_another`, `a06_nested_project_is_left_out`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke
- Regel/Stelle: R-11.13 (`sources`), R-11.2.
- Beobachtet (beide Compiler gleich): `sources: [src, src]`: `[R-11.14] An executable must declare exactly one main`; `sources: [src, src/sub]`: `[R-11.2] The file requires no package declaration` und `Type sub.A is already declared`. Ein Unterordner von `sources` mit eigener `cres.yaml` wird ohne Meldung übergangen (auch wenn er Quelltext mit Fehlern enthält); die Spezifikation nennt das nicht.
- Vorschlag/Frage: gleichen/verschachtelten Quellordner als R-11.13 melden; Ausnahme für verschachtelte Projekte in R-11.2 aufnehmen.

<a id="pb-315"></a>
#### PB-315 `withdraw` prüft Name und Version nicht: Dateien außerhalb des Verzeichnisses, falsche Erfolgsmeldung

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** `withdraw` nimmt nur einen Namen und eine Version, die im Verzeichnis stehen; sonst `… is not in the registry`, Exit-Code 1, ohne eine Datei anzulegen. Prüfung: `check.py registry`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: R-11.31, R-11.26, R-11.34; `cres-compiler/src/main.cres:885-906`.
- Programm: `crescc withdraw --registry reg .. reg`, `crescc withdraw --registry reg acme.geo ..`, `crescc withdraw --registry reg acme.geo 1.0.0/src`
- Erwartet: `… is not in the registry`, Exit-Code 1.
- Beobachtet: Exit-Code 0, `Withdrew .. reg`; angelegt werden `reg.withdrawn` **neben** dem Verzeichnis, `reg/acme.geo.withdrawn`, `reg/acme.geo/..withdrawn` und `reg/acme.geo/1.0.0/src.withdrawn` im Ordner einer veröffentlichten Version; ins Protokoll kommt nichts.

<a id="pb-316"></a>
#### PB-316 Fehler am Zwischenspeicher brechen crescc mit einer Exception ohne Stelle ab

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Fehler am Zwischenspeicher sind Fehler R-11.36 an der Anforderung; ein unlesbares gespeichertes Protokoll wird neu geladen. Prüfung: `check.py registry-net`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: R-11.36 („Ein Fehler an der Anforderung“); `NetRegistry.cres:466-494` liest/schreibt außerhalb der Behandlung von `RegistryError`.
- Beobachtet: gespeichertes Protokoll mit ungültigem UTF-8: `FormatException: …/log: kein gültiges UTF-8`; `CRES_CACHE` zeigt auf eine Datei oder einen ungültigen Namen: `IOException: …: No such file or directory (os error 2)`; jeweils Exit-Code 1 ohne `cres.yaml:Zeile`. `cresc` meldet `cres.yaml:10:0 [R-11.36] …` und lädt im ersten Fall das Protokoll neu.

<a id="pb-317"></a>
#### PB-317 Kleinere Abweichungen bei Adressen und beim Server

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Schema und Rechner einer Adresse gelten ohne Rücksicht auf Großschreibung, andere Schemata sind ein Fehler R-11.32 an der Zeile `registry`, auch ohne Abhängigkeit mit `version`; Ports bestehen nur aus Ziffern. Der Server antwortet auf jeden anderen Pfad mit 404 und vergleicht Namen genau. Test: `n70_registry_with_another_scheme`, `check.py registry-net`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: R-11.32, R-11.33.
- Beobachtet: `registry: ftp://127.0.0.1/x` und `HTTP://127.0.0.1:PORT` werden als Ordner behandelt (`[R-11.26] Registry directory …/q/ftp:/127.0.0.1/x does not exist` statt „jedes andere Schema“ nach R-11.32; das Schema ist nach RFC 3986 ohne Rücksicht auf Großschreibung). `http://127.0.0.1:+61755` nimmt `cresc` an, `crescc` nicht. `GET /`, `/v1`, `/v1/` antworten mit 200 `Cres registry`, R-11.33 verlangt „Jeder andere Pfad wird mit 404 beantwortet“. Unter Windows liefert `/v1/ACME.GEO/1.0.0/manifest` 200, obwohl die Bibliothek `acme.geo` heißt.
- Nebenbei: `registry` mit ungültiger Adresse wird gar nicht gemeldet, solange keine Abhängigkeit mit `version` da ist, obwohl R-11.32 einen „Fehler an der Zeile `registry`“ nennt.

<a id="pb-318"></a>
#### PB-318 Zwei Registry-Adressen teilen sich einen Zwischenspeicher

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Der Ordner eines Verzeichnisses im Zwischenspeicher trägt zusätzlich die ersten 16 Hexziffern des SHA-256 seiner Adresse (R-11.35). Prüfung: `check.py registry-net`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke
- Regel/Stelle: R-11.35 (Name des Ordners: andere Zeichen werden `_`).
- Beobachtet: `http://127.0.0.1:P/team/x` und `http://127.0.0.1:P/team_x` benutzen beide `http___127.0.0.1_P_team_x`; das zweite Verzeichnis wird mit `The log of registry … has been rewritten` (R-11.36) abgelehnt, obwohl niemand etwas umgeschrieben hat; in `crescc` und `cresc` gleich.

<a id="pb-319"></a>
#### PB-319 `crescc` bricht bei Weiterleitungen auf eine ungültige Adresse mit einer unbehandelten Exception ab

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Beide Compiler folgen Weiterleitungen selbst und melden verbotene, ungültige und endlose als R-11.36; `http` nur zu diesem Rechner (R-11.33, R-11.37). `HttpClient` hat dafür `sendOnce`. Prüfung: `check.py registry-net`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler / Lücke
- Regel/Stelle: R-11.33 („Weiterleitungen (301, 302, 303, 307, 308 mit `Location`) folgt er höchstens fünfmal und nie von `https` zu `http`“), R-11.36, R-11.32; `cres-compiler/front/src/compiler/http/Http.cres:455-480` (`Url::parse`/`resolve` werfen `ArgumentException`, `NetRegistry.cres` fängt sie nicht), Gegenstück `cresc/crates/cres-sema/src/netreg.rs:237-263`.
- Beobachtet (Server auf `127.0.0.1`): Antwortet das Verzeichnis mit `Location: ftp://x/` oder einer Adresse mit Benutzerangaben, endet `crescc` mit `ArgumentException: URL scheme must be http or https: ftp://x/` bzw. `ArgumentException: URL must not contain user information …`, ohne Datei, Zeile und Regel; `cresc` meldet `cres.yaml:10:0: Error [R-11.36] Registry …`. Eine Weiterleitung auf einen anderen Port und eine Schleife (je Compiler sechs Anfragen, also fünf Weiterleitungen) behandeln beide richtig.
- Lücke (nach dem Quelltext, nicht ausgeführt, weil fremde Rechner nicht erlaubt waren): Verboten ist nur der Wechsel von `https` zu `http`. Ein `http`-Verzeichnis auf diesem Rechner darf also auf `http://anderer-rechner` weiterleiten, obwohl R-11.32 `http` auf diesen Rechner beschränkt.

<a id="pb-320"></a>
#### PB-320 Projektdatei: Angaben, die still angenommen oder unter falscher Regel gemeldet werden

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** `main` in einer Bibliothek ist ein Fehler R-11.14, dieselbe Abhängigkeit zweimal R-11.15, `name: [demo]` R-11.13; zweimal dasselbe `using` ist erlaubt (R-11.8). `publish` lehnt einen Namen ab, der sich nur in der Schreibung unterscheidet (R-11.27). Tests: `n57_name_is_a_list`, `n61_library_with_main_entry`, `n62_dependency_twice`, `a07_same_using_twice`, `check.py registry`.
- Schwere: **niedrig** · Betrifft: alle
- Art: Lücke
- Regel/Stelle: R-11.8, R-11.13 bis R-11.15.
- Beobachtet, in beiden Compilern gleich:
  - `main:` in einer Bibliothek wird ohne Hinweis angenommen, obwohl R-11.13 den Eintrag nur „bei `executable`“ nennt und R-11.14 einer Bibliothek `main` verbietet;
  - zweimal dieselbe Abhängigkeit und zweimal dasselbe `using a.X;` werden angenommen; R-11.8 und R-11.15 sagen nichts dazu;
  - `name: [demo]` ergibt `[R-11.17] Invalid name ''` statt R-11.13;
  - die Bibliotheken `acme.geo` und `acme.Geo` treffen sich unter Windows im selben Ordner des Verzeichnisses; `publish` lehnt die zweite mit einer Meldung über eine unverträgliche Schnittstelle ab, nicht über den Namen.

### I2 Bauen, Ausführen, Zwischenspeicher, Kommandozeile

<a id="pb-321"></a>
#### PB-321 `crescc cache clean` löscht das ganze Verzeichnis aus `CRES_BUILD_CACHE`, auch fremde Dateien

- **Stand 24.12.2026: überholt.** Schon vor diesem Paket behoben (d615ec2); nachgeprüft mit `check.py cache`. Dazu gekommen: In den Ordnern gebauter C-Bibliotheken löscht `cache clean` jetzt auch nur Dateien, die der Cache selbst angelegt hat.
- Schwere: **schwer** · Betrifft: crescc
- Art: Implementierungsfehler / Lücke
- Regel/Stelle: T-8.5 („löscht den Cache“); `cres-compiler/src/compiler/driver/BuildCache.cres:319-328` (`Dir::removeAll(dir)`).
- Beobachtet: Zeigt `CRES_BUILD_CACHE` auf einen Ordner mit eigenen Dateien (`diplomarbeit.txt`, `unter/foto.jpg`), legt `crescc run` seine Unterordner `o`, `p`, `cc` daneben; `crescc cache clean` löscht danach den Ordner samt den fremden Dateien und meldet „Emptied …“.
- Einstufung: schwer wegen Datenverlust; Voraussetzung ist, dass die Variable auf einen Ordner mit eigenen Dateien zeigt.
- Erwartet: nur `o/`, `p/`, `cc/` und `native/` löschen (oder den Ort nur annehmen, wenn er leer oder als Cache gekennzeichnet ist).
- Dazu: `CRES_BUILD_CACHE=OFF` (groß) schaltet nicht ab, sondern legt im Arbeitsverzeichnis einen Ordner `OFF` an; ungültige Werte von `CRES_BUILD_CACHE_SIZE` (`0`, `-5`, `abc`, `1.5G`, `1 G`, `9999999999G`) gelten ohne Meldung als 2 GB.

<a id="pb-322"></a>
#### PB-322 `crescc build -o QUELLE QUELLE` überschreibt die Quelldatei mit dem Programm; `-o` in einen fehlenden Ordner gibt den rohen Linkerfehler

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** `build` ersetzt nur ein Programm oder eine leere Datei und verlangt, dass der Ordner da ist; `crescc c` ersetzt nur eine leere Datei oder eigenen C-Code (T-8.8). Prüfung: `check.py native`.
- Schwere: **mittel** · Betrifft: crescc
- Art: Lücke; Einstufung mittel: Datenverlust, aber nur bei einem offensichtlichen Bedienfehler
- Stelle: `main.cres:1003-1013` prüft den Ausgabepfad nicht.
- Beobachtet: `crescc build -o p.cres p.cres` endet mit 0, `p.cres` beginnt danach mit `MZ`; der Quelltext ist weg (gcc lehnt das mit „input file is the same as output file“ ab). `-o neu/tief/x.exe`: `C compiler failed (cl, exit code 2): LINK : fatal error LNK1104: Datei … kann nicht geöffnet werden` statt einer eigenen Meldung.

<a id="pb-323"></a>
#### PB-323 `crescc build`/`run` ohne `main` enden mit einem Linkerfehler des C-Compilers

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Ohne `main` melden `build` und `run` `Missing main`, Exit-Code 2, wie `cresi` und `cresc`. Prüfung: `check.py native`.
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: R-11.14; README „run“/„build“. `cres-compiler/src/main.cres:330-372` prüft nicht, ob es ein `main` gibt (cresc `main.rs` und `cresi`: „Missing main“, Exit-Code 2).
- Programm: `crescc run a.cres` mit `class A { }`; ebenso `crescc run ORDNER` ohne `cres.yaml`, `crescc run BIBLIOTHEK` und eine leere Datei.
- Erwartet: Meldung wie `Missing main`, Exit-Code 2.
- Beobachtet: `C compiler failed (cl, exit code 2): … LNK2019: Verweis auf nicht aufgelöstes externes Symbol "cres__MAIN"`, Exit-Code 1. `cresc run`/`cresi run`: `Missing main`, 2.

<a id="pb-324"></a>
#### PB-324 Gleichzeitige Übersetzungen mit leerem Zwischenspeicher zerstören sich gegenseitig (crescc)

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Eine Version wird in einem vorläufigen Ordner geladen und dann verschoben; das gespeicherte Protokoll schreiben beide Compiler so, dass gleichzeitige Läufe sich nicht stören. Prüfung: `check.py registry-net` (sechs Läufe zugleich mit leerem Zwischenspeicher, je Compiler vier Runden).
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: R-11.35 („Eine Version wird vollständig in einen vorläufigen Ordner geladen und erst dann an ihren Platz verschoben“). `NetRegistry.cres:348-369` löscht den Zielordner (`Dir::removeAll(dir)`) und schreibt direkt hinein; `netreg.rs:505-541` macht es wie beschrieben.
- Programm: Bibliothek mit 120 Dateien, 6 × gleichzeitig `crescc diagnose` mit demselben leeren `CRES_CACHE`.
- Erwartet: alle sechs ohne Meldung (so `cresc`, bis auf drei Runden, siehe unten).
- Beobachtet: in jeder von 12 Runden scheitern 3 bis 6 der 6 Prozesse: `IOException: …/acme.big/1.0.0: Permission denied`, `…/C57.cres: No such file or directory`, `[R-11.36] acme.big 1.0.0 does not match the checksum in the registry log`; danach ist der Zwischenspeicher in 6 von 12 Runden leer. Bei `cresc` scheiterten in 3 von 12 Runden zwei bis vier Prozesse am Schreiben von `log` (`Zugriff verweigert (os error 5)`).

<a id="pb-325"></a>
#### PB-325 `crescc build`/`run` scheitern unter Windows an Umlauten in Dateinamen und im temporären Verzeichnis, sobald eine Antwortdatei benutzt wird

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Objektdateien heißen `part_K` und stehen in der Antwortdatei ohne Pfad, der C-Compiler läuft im Arbeitsordner; seine Meldungen werden aus der Codeseite der Konsole gelesen. Prüfung: `check.py native` (Umlaute und griechische Buchstaben in Datei, Ordner und TEMP, mit und ohne Cache).
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: `cres-compiler/src/compiler/driver/Toolchain.cres:662-671` und `805-815`: `objects.rsp` wird als UTF-8 ohne BOM geschrieben, `cl`/`link` lesen sie in der ANSI-Codepage.
- Programm: zwei Dateien mit gleichem Inhalt, `a.cres` und `größe.cres`.
- Erwartet: beide laufen (README: `build` … „benannt nach der Datei“; `cresi`/`cresc` führen sie aus).
- Beobachtet: Kommt der einzige Teil neu übersetzt, geht es (dann steht der Name auf der Befehlszeile). Kommt er aus dem Cache (gleicher Quelltext unter anderem Namen, oder nur die Laufzeit neu) oder hat das Programm mehrere Teile, endet der Lauf mit `LINK : fatal error LNK1181: Eingabedatei "…\gr├ƒÔÇªYe..obj" kann nicht geöffnet werden`, Exit-Code 1, und zwar bei jedem weiteren Versuch. Liegt `TEMP` in einem Pfad mit Umlaut (Benutzername mit Umlaut!), scheitert **jedes** nicht im Cache liegende Programm: `…\cres_rt.obj kann nicht geöffnet werden`, auch mit `CRES_BUILD_CACHE=off`.
- Dazu: Meldungen von `cl`/`link` in deutscher Sprache liest `crescc` als UTF-8 und gibt U+FFFD aus: `kann nicht ge�ffnet werden` (Bytes `ef bf bd` in der Ausgabe von `crescc`).
- Vorschlag/Frage: Antwortdatei als UTF-16 mit BOM (oder UTF-8 mit BOM) schreiben, Objektnamen ohne den Namen der Quelldatei.

<a id="pb-326"></a>
#### PB-326 `crescc build` ohne `-o` nennt das Programm `NAME..exe` (Linux: `NAME.`)

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Der Name des Programms ist der Dateiname ohne `.cres`, ohne Rücksicht auf die Schreibung der Endung (T-8.8). Prüfung: `check.py native`.
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: `cres-compiler/src/main.cres:908-915` (`programStem`): `name.substring(0, name.length - 4)`, übrig aus der Zeit der Endung `.rpp`; `.cres` hat fünf Zeichen. README.de.md:103: „`build` ohne `-o` legt das Programm im aktuellen Verzeichnis ab, benannt nach der Datei“.
- Programm: `crescc build hello.cres`
- Erwartet: `hello.exe` bzw. `hello`.
- Beobachtet: `hello..exe`; für `punkt.x.cres` `punkt.x..exe`, für `UP.CRES` `UP.CRES.exe` (Endung wird nur klein erkannt).

<a id="pb-327"></a>
#### PB-327 Der Programm-Cache kennt `CRES_GEN_NOCOMPACT` und `CRES_GEN_NOSPEC` nicht: die Gegenproben mit diesen Schaltern prüfen das unveränderte Programm

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** `CRES_GEN_NOSPEC`, `CRES_GEN_NOCOMPACT` und `CRES_PART_SIZE` gehören zum Schlüssel eines Programms (T-8.4). Prüfung: `check.py cache`.
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler (betrifft vor allem die Absicherung)
- Regel/Stelle: T-8.4/T-8.6 (Schlüssel „unter dem SHA-256 aller ihrer Eingaben“); `cres-compiler/src/compiler/driver/Toolchain.cres:582-604` (`programKey`) nimmt die Schalter nicht auf, gelesen werden sie erst in `gen/CGen.cres:812-813` (ebenso `CRES_PART_SIZE`, `gen/CText.cres:31`). Betroffen: `crescc build`, `run` und `ConformanceTest.build` (`ConformanceTest.cres:858`).
- Programm: eine Klasse mit `i64`/`f64`/`bool`-Feldern und eine generische Klasse; `crescc build -o a.exe p.cres`, danach `CRES_GEN_NOCOMPACT=1 crescc build -o b.exe p.cres`.
- Erwartet: `b.exe` aus dem Code ohne kompakte Felder (ohne Cache unterscheiden sich die drei Programme: 436736, 438272 und 437248 Byte).
- Beobachtet: `build cache: program hit`, alle drei Programme sind byteweise gleich. `crescc test` mit `CRES_GEN_NOCOMPACT=1` bzw. `CRES_GEN_NOSPEC=1` nach einem gewöhnlichen Lauf: kein neuer Eintrag im Cache, 1,9 s statt 12,7 s – gelaufen ist das alte Programm.
- Folge (gemessen an `crescc build` und `crescc test`; für die folgenden Werkzeuge aus ihrem Quelltext geschlossen, keines setzt den Cache selbst): Alle Werkzeuge, die erst gewöhnlich und dann mit dem Schalter über `crescc build/run/test` bauen und denselben Cache haben, prüfen die Schalter nicht: `fuzz_lang.py:3529` und `fuzz_coll.py:472` (Varianten `nocompact`, `nospec` nach `native`), `combos.py:685-687` (CI: `--shared --impls cresc,cresi,native,release,nocompact,nospec` mit einem `CRES_BUILD_CACHE`), `crescc test` mit dem Schalter (Angaben „909 von 909 … mit `CRES_GEN_NOCOMPACT=1`“ im Implementierungsplan). `compare_c.py` ist nicht betroffen (`crescc c`).
- Vorschlag/Frage: die Schalter in `programKey` aufnehmen; die Gegenproben einmal mit leerem Cache wiederholen.

<a id="pb-328"></a>
#### PB-328 `cresi run` benutzt nach einer Änderung an C-Quellen still die alte Bibliothek

- **Stand 24.12.2026: behoben, eingecheckt als d34a2c9d.** Der Ordner der Bibliothek hängt von den heutigen Dateien ab; `cresi run` und `crescc dap` finden eine veraltete deshalb nicht mehr. Das Programm endet vor `main` mit `NativeError`, und die Meldung nennt `crescc run --interp`, das baut (T-4.7, R-15.20). Test: `library_check.py` (changes).
- Schwere: **mittel** · Betrifft: cresi
- Art: Widerspruch
- Regel/Stelle: R-15.20 („Ändert sich eine von ihnen, wird die Bibliothek neu gebaut“), T-4.7.
- Programm: Projekt mit `nativeLibraries: sources: [c/x.c]`; einmal `crescc run --interp`, dann in `x.c` `+ 100` durch `+ 200` ersetzen, dann `cresi run PROJEKT`.
- Erwartet: neue Ausgabe oder ein Fehler, dass die Bibliothek veraltet ist.
- Beobachtet: `cresi run` gibt weiter den alten Wert aus (105 statt 205), ohne Hinweis, bis `crescc run --interp` läuft. Ebenso `crescc dap`, also jede Debug-Sitzung aus VS Code: nach der Änderung von `tiny.c` weiter `5` statt `105`; `prepareInterp` läuft nur für `run` (`cres-compiler/src/main.cres:1318`), nicht für `dap`. Dass der Adapter C-Quellen nicht selbst baut, ist entschieden (Implementierungsplan, Zeile 2338); dass er eine veraltete Bibliothek ohne Hinweis nimmt, steht dort nicht.

<a id="pb-329"></a>
#### PB-329 `cache info` und die Größengrenze zählen gebaute C-Bibliotheken nicht; T-8.4 beschreibt sie als Eintrag

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Gebaute C-Bibliotheken sind Einträge, die `cache info` und die Größengrenze mitzählen; das Aufräumen löscht sie frühestens zwei Stunden nach der letzten Benutzung, `cache clean` sofort, und zwar nur die eigenen Dateien darin. T-8.4 beschreibt ihren Ort, auch bei `off`. Prüfung: `check.py cache`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Widerspruch Text/Umsetzung
- Regel/Stelle: T-8.4 (Tabelle, Zeile „gemeinsam genutzte Bibliothek aus `sources`“: „unter dem SHA-256 aller ihrer Eingaben“), T-8.5; `BuildCache.cres:228` betrachtet nur `o` und `p`; `Project.cres:118-136` (`builtDir`) legt die Bibliothek unter `native/<Kennung des Projekts>/NAME` ab, und zwar auch bei `CRES_BUILD_CACHE=off` am voreingestellten Ort.
- Beobachtet: `cache info` zeigt 3 Einträge, während unter `native/` drei weitere Dateien liegen; mit `CRES_BUILD_CACHE=off` entstehen sie unter `%LOCALAPPDATA%\cres\build\native\…`.

<a id="pb-330"></a>
#### PB-330 Der Name des Programms bei `-o NAME` ohne Endung hängt unter Windows davon ab, ob es im Cache liegt

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Unter Windows bekommt ein Name ohne Endung `.exe`, mit und ohne Cache (T-8.8). Prüfung: `check.py native`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-8.6; `main.cres:1007`, `Toolchain.cres:677` (`cl` hängt `.exe` an), `BuildCache.fetch` kopiert ohne Endung.
- Beobachtet: `crescc build -o prog p.cres` mit leerem Cache legt `prog.exe` an (und kann das Programm nicht ablegen: „cannot store … File not found: …/prog“, also jedes Mal neu gebunden); liegt das Programm schon im Cache, entsteht eine Datei `prog` ohne Endung, die sich in `cmd` nicht starten lässt. Das README empfiehlt `-o hello-app`.

<a id="pb-331"></a>
#### PB-331 Testläufer: fehlerhafte Testköpfe und falsche Markierungen gehen still durch

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Beide Testläufer lesen den ganzen Kopf streng und melden einen fehlerhaften Test mit gleichem Text, statt ihn auszuführen; ein Syntaxfehler und mehrere Fehler müssen im Kopf angekündigt sein (R-14.2 bis R-14.5). `run_tests.py` prüft dieselben Regeln. 59 vorhandene Tests sind angepasst. Prüfung: `check.py cli`.
- Schwere: **niedrig** · Betrifft: crescc, cresc
- Art: Lücke / Widerspruch
- Regel/Stelle: R-14.4 („genau ein Fehler“, Markierung `FEHLER`), R-14.5 (Kopfzeilen); `ConformanceTest.cres`, `cresc/crates/cresc/src/conftest.rs`.
- Beobachtet (eigene kleine Testbäume; beide Läufer gleich, wo nicht anders gesagt), jeweils „passed“:
  - Laufzeittest ohne `Erwartet`, mit Tippfehler `Erwartat:`, mit `Exit-Code null`, `Ausgabe: "x"; Exitcode 0`, mit `Erwartet` in Zeile 13;
  - `Höchstdauer: zehn s` und `0.001 s` werden übergangen; `Höchstdauer: 0 s` heißt in `crescc` „keine Grenze“, in `cresc` „immer überschritten“;
  - abgelehnter Test mit zwei `FEHLER`-Markierungen, einer nicht getroffenen Markierung oder mehreren Fehlern in derselben Zeile; mit Syntaxfehler statt der genannten Regel; `Regel` in Zeile 7 oder als `//Regel:`; angenommener Test mit `FEHLER`-Markierung;
  - Dateien mit der Endung `.CRES` werden übergangen.
- Nicht ausdrückbar: `Ausgabe "a;b"` und `Fehlerausgabe enthält "x; y"` (an `;` geteilt); R-14.5 sagt das nicht. R-14.5 widerspricht sich bei `Eingabe`: „in der Schreibweise eines String-Literals“, zwei Sätze weiter „ein Backslash vor einem anderen Zeichen für dieses Zeichen“; umgesetzt ist der zweite Satz, `\u{41}` ergibt `u{41}` und `\0` ergibt `0`. `Argumente` mit Tabulator trennt nur `cresc`. `Fehler beim Bauen` und die drei Läufe der Thread-Tests stehen nicht in R-14.5 (die drei Läufe nur in Kapitel 16).
- Einordnung: Für das Repo selbst prüft `cres-grammar/tools/run_tests.py:372-395` einen Teil davon (eine Markierung, `Erwartet` in den ersten 8 Zeilen), nicht aber den Inhalt von `Erwartet`.

<a id="pb-332"></a>
#### PB-332 Kommandozeile: Tippfehler hinter dem Pfad werden still zu Programmargumenten; `cresc run` hält Schalter für Dateinamen

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Hinter dem Pfad nimmt `run` einfache Wörter als Argumente des Programms, alles mit `-` erst nach `--`; sonst ein Fehler, Exit-Code 2, in allen drei Programmen. `--help` gilt bei jedem Befehl, `--version` ist neu. Prüfung: `check.py cli`.
- Schwere: **niedrig** · Betrifft: crescc, cresc
- Art: Lücke
- Regel/Stelle: `README.md` (Aufruf `crescc run … PATH [-- ARGS…]`), `cres-compiler/src/main.cres:1280-1330`.
- Beobachtet: `crescc run p.cres --relase` übergibt `--relase` dem Programm, `crescc run p.cres --release` und `--help` nimmt dagegen der Compiler; ohne `--` ist also nicht erkennbar, was wohin geht, dokumentiert ist nur die Form mit `--`. `cresc run --relase p.cres` und `cresc run --help` melden `Could not read file: Das System kann die angegebene Datei nicht finden` (Schalter als Dateiname, deutscher Systemtext in englischer Meldung). `crescc ast|lsp|cache --help` endet mit 2; `--version` gibt es in keinem Programm.

<a id="pb-333"></a>
#### PB-333 Kommandozeile: fehlendes Standardbibliotheks-Verzeichnis bleibt unbemerkt, `registry serve` bietet auch ohne TLS nach außen an

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Ein Verzeichnis ohne `cres/core` ist als Standardbibliothek ein Fehler, Exit-Code 2 (T-2.1); `registry serve` ohne TLS nimmt nur diesen Rechner (R-11.38). Prüfung: `check.py cli` und `registry-net`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Lücke
- Regel/Stelle: `README.md` (`crescc diagnose … STD PATH`), T-2.1, R-11.38 (`--host RECHNER`, Standard `127.0.0.1`).
- Beobachtet: `crescc diagnose NIXSTD a.cres`, `crescc c NIXSTD …` und `crescc lsp --std NIX` sagen nicht, dass das Verzeichnis fehlt: Ein Programm ohne `using` gilt als richtig, sonst sind `Map` oder `Exception` „Unknown type“. `crescc registry serve --host "" --port 0 DIR` bindet jede Schnittstelle (`Serving … at http://:54915/`), ohne TLS und ohne Hinweis. Nach dem Quelltext (`main.cres`, `registry serve`) gilt das für jeden `--host`; `README.md` beschreibt den Befehl dagegen als „HTTP (loopback) or HTTPS“, und kein Client darf ein solches Verzeichnis benutzen (R-11.32).

<a id="pb-334"></a>
#### PB-334 Exit-Code von `main`: `cresc` kürzt auf 8 Bit, `return 256` gilt dort als Erfolg; der zulässige Bereich ist nicht festgelegt

- **Stand 24.12.2026: behoben, eingecheckt als a092d80e.** Unter Windows ist der Exit-Code der ganze `i32`, unter Linux und macOS dessen niedrige 8 Bit, wobei ein Ergebnis ungleich 0 nie 0 wird (R-12.9); gleich in cresc, cresi und nativen Programmen. Prüfung: `check.py cli` und `native`.
- Schwere: **niedrig** · Betrifft: cresc
- Art: Implementierungsfehler (cresc) / Lücke
- Regel/Stelle: R-12.9 („mit dem Rückgabewert von `main` als Exit-Code“). Ursache: `cresc/crates/cresc/src/main.rs:117` (`Ok(exit) => ExitCode::from(exit as u8)`).
- Programm: `i32 main(string[] args) { return 256; }`
- Beobachtet (Windows): cresc Exit-Code `0`, cresi und nativ `256`; `return -1`: cresc `255`, sonst `4294967295`; `return i32::MIN`: cresc `0`, sonst `2147483648`.
- Vorschlag/Frage: cresc: `std::process::exit(exit)`. In R-12.9 sagen, dass das Betriebssystem den Wert kürzen darf (Linux: untere 8 Bit, `return 256` ist dort in jeder Umsetzung `0`).
- Weitere Werte: `return 300;` ergibt in cresc `44`, sonst `300`. Unter POSIX sieht der Aufrufer immer nur die unteren acht Bits; dasselbe Programm meldet dort also Erfolg, unter Windows nicht.

### I3 Formatierer

<a id="pb-335"></a>
#### PB-335 `crescc fmt` zerstört Dateien, die keine Cres-Dateien sind (`crescc fmt *` im Projektordner macht `cres.yaml` unbrauchbar)

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** War vor diesem Paket schon behoben (d615ec2): `crescc fmt` meldet eine genannte Datei ohne die Endung `.cres` und lässt sie unverändert; nach einem Lese- oder Schreibfehler geht es mit der nächsten Datei weiter. Geprüft von `check.py fmt`.
- Schwere: **schwer** · Betrifft: crescc
- Art: Lücke; Einstufung schwer wegen Datenverlust: die Datei wird an Ort und Stelle ersetzt, ohne Sicherung und Meldung
- Regel/Stelle: T-1.10 („formatiert Dateien und die `.cres`-Dateien in Verzeichnissen“); `cres-compiler/src/main.cres:1103 ff.` nimmt eine genannte Datei ohne Blick auf die Endung.
- Programm: `crescc fmt cres.yaml` (oder `crescc fmt *`, das die Shell zu `cres.yaml src README.md` auflöst).
- Erwartet: Fehler oder Übergehen einer Datei, die nicht auf `.cres` endet (`gofmt`/`rustfmt` melden einen Fehler, weil sie parsen; `crescc fmt` parst nicht).
- Beobachtet: Exit-Code 0, keine Meldung; die Einrückung ist weg (`dependencies:` ⏎ `    - name: acme.x` ⏎ `    version: "1.0"`, `main: src / main.cres`), danach meldet `diagnose` `cres.yaml:2:0 [R-11.13] Unexpected indentation`. `README.md` wird ebenso umgeschrieben (Codeblöcke neu eingerückt).
- Dazu: eine schreibgeschützte Datei bricht den ganzen Aufruf mit `IOException: ro.cres: Permission denied (os error 13)` ab, die Dateien dahinter bleiben unformatiert, ohne dass das gesagt wird; eine Datei mit ungültigem UTF-8 oder offenem Kommentar wird dagegen gemeldet und der Lauf geht weiter.

<a id="pb-336"></a>
#### PB-336 Formatierer: Leerzeile nach einem Kommentar am Blockanfang wird gelöscht

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Eine Leerzeile entfällt nur noch direkt hinter einer Zeile, die mit `{` endet; ein Kommentar dazwischen gilt als eigene Zeile. Prüfung: `check_fmt_samples` (`comment_blank`, `block_comment_blank`), scheitert mit dem alten Programm.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-1.7 („Eine Leerzeile direkt nach einer Zeile, die mit `{` endet, … entfällt“); `Formatter.cres`, Schleife in `format`: `prevOpens` wird nach einer reinen Kommentarzeile nicht zurückgesetzt (`if (!onlyComments) { … prevOpens = … }`).
- Programm: `class A {` ⏎ `    // Abschnitt` ⏎ (Leerzeile) ⏎ `    i32 x;` ⏎ `}`
- Erwartet: Leerzeile bleibt (die Zeile davor endet nicht mit `{`).
- Beobachtet: Leerzeile weg, der Kommentar klebt am ersten Mitglied.

<a id="pb-337"></a>
#### PB-337 Formatierer: Einrückung unter `case`, wenn `switch` nicht am Anfang der Anweisung steht; Zeilen mit fehlerhaftem Token stören die Einrückung des Rests

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Ein `switch` zählt auch dann, wenn es seine Anweisung nicht beginnt (hinter `if (…)`, `else`, einer Marke oder in einem Lambda). Eine Datei, die sich außerhalb der Zweige von `#if` nicht in Tokens zerlegen lässt, wird mit Stelle gemeldet und bleibt unverändert, statt mit verschobener Einrückung zurückgeschrieben zu werden (T-1.10 präzisiert). In einem Zweig bleibt der Text ab der ersten solchen Zeile, wie er ist (T-1.6). Eine BOM am Dateianfang gehört nicht zum Text und entfällt (T-1.9). Prüfung: `check_fmt_samples` (`switch_…`, `branch_…`, `byte_order_mark…`, `FMT_REFUSED`).
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-1.3 („die Anweisungen darunter eine weitere Stufe tiefer“); `Formatter.cres` ~335 (`fr.isSwitch = st.stmtFirst == Sym::Switch`).
- Programm/Beobachtet: `if (a) switch (b) {`, `} else switch (b) {` und `case 1: switch (y) {` – die Anweisungen unter `case` stehen auf derselben Stufe wie `case` (switch_if, switch_else, switch_case).
- Eine Zeile mit einem fehlerhaften Token (nicht geschlossener Text mit `{` dahinter, BOM am Dateianfang) wird übersprungen, ohne die Klammern zu zählen: der Rest der Datei verliert eine Stufe (unterminated, bom). T-1.10 sagt „Formatieren braucht keine syntaktisch korrekte Datei“; die Datei ist danach umgebaut, sobald man während des Tippens formatiert.

<a id="pb-338"></a>
#### PB-338 Formatierer: `/*` in einem inaktiven Zweig macht die Datei unformatierbar

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Ein `/*`, das in einem Zweig von `#if` beginnt und nicht vor dessen Ende schließt, endet für den Formatierer mit der Zeile; der Rest des Zweigs bleibt unverändert, dahinter wird weiter formatiert (T-1.6). Prüfung: `check_fmt_samples` (`branch_comment`).
- Schwere: **niedrig** · Betrifft: crescc
- Art: Widerspruch T-1.6 gegen T-1.10
- Regel/Stelle: T-1.6 („Eine Zeile in einem inaktiven Zweig, die sich nicht in Tokens zerlegen lässt, bleibt … unverändert“).
- Programm: `#if release` ⏎ `das ist /* kein Kommentar` ⏎ `#endif` ⏎ `i32 main(string[] args) { return 0; }`
- Beobachtet: `crescc diagnose` nimmt die Datei an, `crescc fmt` meldet `unterminated block comment` und ändert nichts.

<a id="pb-339"></a>
#### PB-339 Formatierer: Tempo quadratisch bei großen Blockkommentaren mit Umlauten

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Die Endspalte eines Kommentars wird beim Zerlegen mitgezählt statt mit Zeichenindizes gesucht; die Zeit wächst mit der Größe (40.000 Kommentarzeilen mit Umlauten unter einer Sekunde statt Minuten). Prüfung: `check_fmt_samples` (`large_comment`, `large_lines`, `large_branch`) über die Zeitgrenze jedes Aufrufs.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler (Tempo)
- Beobachtet: ein Blockkommentar mit 500 / 1000 / 2000 Zeilen mit Umlauten braucht 0,8 / 2,6 / 34 s, derselbe Kommentar in ASCII 0,1–0,4 s; `crescc ast` und `cresc check` brauchen unter 0,4 s. Betrifft auch „Dokument formatieren“ im Editor. Ursache vermutlich `endCol` (Zeichenindex in Text mit Mehrbytezeichen).

<a id="pb-340"></a>
#### PB-340 T-1.3 und T-1.8 beschreiben den Stil ungenau

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** T-1.3 und T-1.8 beschreiben jetzt, was der Formatierer tut: Für `{` zählt der Anfang der Anweisung, die Tabelle hat eine Reihenfolge und eigene Zeilen für Kommentare neben Klammern, `t. 0` und `Func<i32 (i32)>`. Der Formatierer selbst ändert sich dadurch nicht.
- Schwere: **redaktionell** · Betrifft: crescc
- Art: Ungenauigkeit
- T-1.8: Die Zeilen „nach `(` und `[`, vor `)` … keines“ und „um einen Kommentar eines“ widersprechen sich für `f(/* eins */ 1)`; das Programm schreibt `f( /* eins */ 1)`, `f(1 /* zwei */ )`, `[ /* leer */ ]`. „um `.` … keines“ gilt nicht nach einem Namen vor einer Zahl: `t . 0` bleibt `t. 0`. Typargumente mit Funktionstyp: `Func<i32( i32 )>` wird `Func<i32 (i32)>`.
- T-1.3: „Eine Zeile, die mit einer schließenden Klammer beginnt, hat die Einrückung der Zeile mit der zugehörigen öffnenden Klammer“ und „eine Stufe tiefer … als die Zeile mit der öffnenden Klammer“ stimmen nicht bei Köpfen und Bedingungen über mehrere Zeilen: dort zählt der Anfang der Anweisung.

### I4 Sprachserver und VS Code

<a id="pb-341"></a>
#### PB-341 Umbenennen ändert still das Verhalten des Programms, wenn der neue Name verdeckt oder überlädt

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Vor dem Ändern prüft der Server das Projekt mit dem neuen Namen und vergleicht nicht nur die Meldungen, sondern auch, was jeder Name meint und welche Überladung jeder Aufruf wählt (`LspRename.cres`). Weicht etwas ab, lehnt er mit -32803 ab und nennt den Grund. Ebenso bei einem Namen, den ein Member der Klasse, einer Ober- oder Unterklasse schon trägt. Eine Verdeckung ohne Folgen bleibt erlaubt (T-2.14). Prüfung: `lsp_checks.py`, Gruppe `rename`; dazu vergleicht `check_lsp_tools` für zufällige Umbenennungen das Ergebnis mit `crescc defs`.
- Schwere: **schwer** · Betrifft: crescc
- Art: Implementierungsfehler / Lücke
- Regel/Stelle: T-2.14 („Abgelehnt … wird … eine Umbenennung, nach der die Prüfung des Projekts andere Meldungen ergäbe als vorher (etwa weil der neue Name einen anderen verdeckt …)“); `LanguageServer.cres`, `rename` (~3010-3140) vergleicht nur die Meldungen vorher/nachher, nicht die Ziele der Namen.
- Programm:
```
class A {
public:
    i32 x;
    constructor(i32 x) { this.x = x; }
    i32 f(i32 y) { return x * 10 + y; }
}
```
  Umbenennen des Parameters `y` in `x`.
- Erwartet: Ablehnung (der neue Name verdeckt das Feld; die Fehlermeldung des Servers heißt sogar „would change the meaning of the program“).
- Beobachtet (Verhalten vor/nach der Änderung mit `cresi` verglichen): angenommen, danach `return x * 10 + x;`, `f(2)` liefert 22 statt 12, keine Meldung. Ebenso: lokale Variable → Name eines Felds (17 → 77), Feld → Name eines Parameters oder einer lokalen Variablen (alle Verwendungen des Felds werden zur lokalen), Methode `f(i32)` → `g`, wenn es `g(i64)` gibt (Aufrufe `g(n)` wählen danach die andere Überladung; statisch und Instanz).
- Abgrenzung: nicht die offenen Punkte `lsp-07`, `lsp-08` und `lsp-12` aus dem Umsetzungsplan (dort verweigert der Server das Umbenennen); der Implementierungsplan (Zeile 1351) zählt die Verdeckung ausdrücklich zu den Fällen, die abgelehnt werden sollen.
- Vorschlag/Frage: nach der Probeprüfung auch vergleichen, dass jeder Name dieselbe Deklaration meint wie vorher (`refFile/refLine/refCol`, verschoben um die Umbenennung).

<a id="pb-342"></a>
#### PB-342 Sprachserver: `exit` beendet den Prozess nicht, solange die Standardeingabe offen ist

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** `exit` beendet den Server, `disconnect` und `terminate` den Debug-Adapter, auch wenn der Client die Eingabe offen lässt (T-2.7, T-5.7). Der Lesethread hört nach dieser Nachricht auf zu lesen; vorher hielt er den Prozess fest. Prüfungen: `lsp_checks.py`, Gruppe `protocol`; `dap_checks.py`, Gruppe `ending` (`crescc dap` und `cresi dap`, vor dem Start, am Haltepunkt, nach dem Programmende).
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-2.7 („`exit` beendet den Server nach `shutdown` mit Code 0, sonst mit Code 1“); `cres-compiler/src/compiler/tools/LanguageServer.cres:3803` startet den Leser-Thread, `run()` kehrt nach `exit` mit `exitCode` zurück, wartet aber am Ende auf den Thread, der in `Console::readLine` hängt.
- Programm: `initialize`, `shutdown`, `exit` senden, stdin offen lassen.
- Erwartet: Prozessende mit Code 0 (bzw. 1 ohne `shutdown`).
- Beobachtet: Prozess lebt nach 15 s noch, auch eine weitere Nachricht beendet ihn nicht; erst das Schließen von stdin ergibt Code 0 bzw. 1. Ein Client, der nur `exit` schickt und auf das Ende wartet (LSP verlangt nicht, stdin zu schließen), hängt oder lässt einen verwaisten Prozess zurück. `check.py` schließt nach jedem `exit` ausdrücklich `client.process.stdin.close()` (Zeilen 778, 1074, …), deshalb fällt es dort nicht auf.
- Dasselbe beim Debug-Adapter (T-5.7: „`disconnect` und `terminate` wickeln ein laufendes Programm ab und beenden den Adapter mit Exit-Code 0“): Antwort, `exited` und `terminated` kommen, der Prozess (`cresi dap` wie `crescc dap`) läuft weiter, bis stdin geschlossen wird; ein weiteres `disconnect` bleibt ohne Antwort (Leser-Thread in `Debug.cres`, `serve`).

<a id="pb-343"></a>
#### PB-343 Vervollständigung: häufige Fälle liefern nichts

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Die Vervollständigung liest den Ausdruck vor dem Punkt aus den Tokens statt aus Zeichen (`LspComplete.cres`): `?.`, Aufrufe, `cast`, `new`, Texte, `base.`, Pakete, Leerraum und Zeilenumbrüche. Lambdaparameter (auch in Ketten) und `case`-Bindungen werden angeboten, `protected` von außen, die gerade geschriebene Variable und alles in Kommentaren, Texten, Zahlen und Direktiven nicht. Die Schlüsselwörter kommen aus dem Lexer (T-2.11). Prüfung: Gruppe `write`.
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-2.11 („nach `ausdruck.` die zugänglichen Felder und Methoden des Typs des Ausdrucks (mit geerbten)“, „die lokalen Variablen und Parameter, die an der Stelle sichtbar sind“); `LanguageServer.cres` `receiverStart` (1841 ff.), `memberItems` (2006 ff.), `visibleLocals`.
- Beobachtet (geprüftes Projekt ohne andere Fehler):
  - keine Einträge nach `q?.` (auch `q?.‸sum()`), nach `Point::origin().`, `cast<i64>(5).`, `new Map<string, i32>().`, `"abc".`, `base.`, nach einem Zeilenumbruch vor dem Punkt (`p` ⏎ `.`; die übliche Schreibweise von Ketten: `v.seq()` ⏎ `.`), nach `geo.`;
  - `p . ` (Leerzeichen) bietet lokale Namen und Schlüsselwörter statt der Member;
  - Parameter eines Lambdas in einer Kette werden nicht angeboten (`v.seq().map((i32 elem) => ‸)`, `forEach((i32 elem) => { ‸ })`, `any(…)`); ebenso in jedem Lambda mit Ausdruck als Rumpf (`T::nimm((i32 elem) => ‸elem, 1)`); mit Block (`{ return ‸; }`) geht es;
  - Bindungen eines `case` (`case Mix(ma, mb): ‸`) fehlen;
  - von außen werden `protected`-Felder und -Methoden angeboten (`b.‸` in `main` zeigt `halb`, `hm`), T-2.11 sagt „die zugänglichen“;
  - in `i32 selbst = ‸;` wird `selbst` selbst angeboten; in Kommentaren und Texten kommen lokale Namen und Schlüsselwörter; nach `using P = geo.` nichts.
  - von den Schlüsselwörtern fehlen überall `virtual`, `override`, `as` und `nodiscard` (sowie `where` und `handle`), die Liste `KEYWORDS` (`LanguageServer.cres:1822`) ist nicht die des Lexers (`Token.cres:44-49`); `import` wird angeboten.

<a id="pb-344"></a>
#### PB-344 Signaturhilfe: aktiver Parameter falsch bei Kommas in Texten und Typargumenten, keine Hilfe bei generischen Konstruktoren

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Die Signaturhilfe zählt Kommas in Tokens und überspringt Typargumente, Texte und Kommentare; sie kennt `new T<…>(…)`, `base(…)`, `base.m(…)`, `?.m(…)` und Varianten. Eingebaute Methoden zeigen die Parameternamen aus Kapitel 13 (T-2.12). Prüfung: Gruppe `write`.
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-2.12 („In den Klammern eines Aufrufs zeigt der Server die Überladungen der aufgerufenen Methode oder des Konstruktors …; der aktive Parameter ist die Zahl der Kommas vor dem Cursor auf derselben Klammerebene“); `openCall` (2322 ff.) liest rohe Zeichen, `signaturesIn` (2392 ff.) verlangt einen Namen direkt vor `(`.
- Beobachtet: `sm(1, "a, b", ‸)` → aktiv 3 statt 2; ebenso `','` und Kommas in `/* a, b */` und in `new Map<string, i32>()`; `sm(1, "a(", ‸)` und `sm(1, "a)", ‸)` → keine Hilfe; nichts bei `new Box<i32>(1, ‸)`, `new Map<string, i32>(‸)`, `base(‸)`, `base.two(‸)`, `Color::Mix(1, ‸)`, `q?.sum(‸)` und hinter einem Lambda mit Block (`T::nimm((i32 e) => { return e; }, ‸1)`). Bei eingebauten Methoden heißen die Parameter `p0`, `p1` (`string substring(i64 p0, i64 p1)`).

<a id="pb-345"></a>
#### PB-345 „Organize imports“ entfernt `using`-Zeilen, die nur in einer Text-Interpolation gebraucht werden

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Namen in Platzhaltern (auch geschachtelten), in inaktiven Zweigen und in Text, der sich nicht in Tokens zerlegen lässt, gelten als verwendet; eine `using`-Zeile mit einer Meldung bleibt stehen (T-2.15). Prüfung: Gruppe `edits`.
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-2.15 („entfernt die `using`-Zeilen, deren Namen die Datei außerhalb der `using`-Zeilen nicht verwendet … Der Text danach ergibt dieselben Meldungen wie vorher“); `LspFeatures.cres`, `organizeImports` (1325 ff.): sammelt `Kind::Ident` aus `lexRaw`, ein `$"…{Allein::stat()}…"` ist dort ein einziges Token.
- Programm:
```
using alt.Allein;

i32 main(string[] args) {
    print($"{Allein::stat()}");
    return 0;
}
```
- Erwartet: `using alt.Allein;` bleibt.
- Beobachtet: die Zeile wird entfernt, danach `[R-11.8] Unknown type Allein`. Mit `editor.codeActionsOnSave` geschieht das bei jedem Speichern.
- Dazu: eine `using`-Zeile mit Tippfehler (`using geo.Pont;`, R-11.7) wird ebenfalls entfernt, die Meldung verschwindet also („dieselben Meldungen“ stimmt nicht).

<a id="pb-346"></a>
#### PB-346 Einrückhinweise verraten die umgeschriebenen Ketten: `v.seq: i32: i32().map(…)`

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Namen und Aufrufe, die nur aus der Umschreibung einer Kette stammen, bekommen keine Hinweise; negative Zahlen und eingebaute Methoden bekommen den Parameternamen. Behoben im Sprachserver, `Desugar.cres` ist unverändert. Die Aufrufe der Kette selbst (`Seq::range(0, 3)`) bleiben ohne Parameternamen, so steht es jetzt in T-2.16. Prüfung: Gruppe `shown`.
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-2.16 (nur `var`, Parameternamen, `move`); `LspFeatures.cres:655-664` (`hintsIn`) übergeht Namen mit `$` nicht (anders als `localDecls`, `tokensIn`; dieselbe Ursache wie `lsp-03` in M60, dort für Verweise, Definition und Hover behoben).
- Programm: `i32 a = v.seq().map((i32 e) => e + 1).sum();`
- Erwartet: kein Hinweis (kein `var`, kein Literal, kein Move).
- Beobachtet: zwei Hinweise `: i32` mitten in `seq()`, bei `toVector` `: i32[]`, bei `max` `: i32` und `: i32?`, bei `sorted` `: i32[]` und `: i32`, bei `join` `: string`, bei `Seq::range(0, 3)` `: i64` hinter `::`. Fast jede Kette zeigt im Editor solche Einschübe.
- Dazu: eingebaute Methoden zeigen `p0:`, `p1:` (`"abc".substring(p0: 0, p1: 1)`); bei negativen Zahlen (`K::z(-1, …)`) fehlt der Name, obwohl T-2.16 „Literale (Zahl …)“ sagt.

<a id="pb-347"></a>
#### PB-347 Sprachserver löscht die Meldungen anderer Projekte, deren Pfad gleich beginnt

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Zu welchem Projekt eine Datei gehört, sagt die nächste `cres.yaml` über ihr; nur Dateien des geprüften Projekts bekommen eine leere Liste (T-2.3). Prüfung: Gruppe `protocol` (`app` und `app2`, Projekt im Ordner eines anderen).
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-2.3 („Dateien, die vorher Meldungen hatten und jetzt keine, … bekommen eine leere Liste“); `cres-compiler/src/compiler/tools/LanguageServer.cres:1444-1455`, `publish`: `e.key.startsWith(rootKey)` ohne Trennzeichen und ohne zu prüfen, ob die Datei zu diesem Projekt gehört.
- Beispiel: zwei unabhängige Projekte `app` und `app2` im selben Ordner; `app2/src/main.cres` offen, mit dem Fehler `nix is not defined here`; dann `app/src/main.cres` (fehlerfrei) öffnen oder darin tippen.
- Erwartet: Die Meldung in `app2` bleibt stehen, dort hat sich nichts geändert.
- Beobachtet: Der Server schickt für `app2/src/main.cres` eine leere Liste, die Datei gilt im Editor als fehlerfrei, bis dort wieder getippt wird; ein Projekt `zapp` ist nicht betroffen. Ebenso bei einem eigenständigen Projekt im Unterordner eines anderen – so liegt im eigenen Repo `cres-compiler/interp` unter `cres-compiler`.
- Vorschlag: je Prüfung merken, welche Dateien sie gemeldet hat, und nur diese leeren.

<a id="pb-348"></a>
#### PB-348 Sprachserver: eine Nachricht ohne `params` (oder mit einem Feld als `params`) beendet den Server

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Keine Nachricht beendet den Server mehr: Angaben mit falscher Form ergeben -32602, falsche Nachrichten -32600, vor `initialize` -32002, nach `shutdown` -32600; für Benachrichtigungen gibt es keine Antwort (T-2.7). Prüfung: Gruppe `protocol` (jede Anfrage ohne `params`, mit `[]`, `{}` und mit Feldern falscher Art).
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-2.7 („der Server läuft weiter“).
- Beobachtet: `textDocument/rangeFormatting`, `typeHierarchy/supertypes|subtypes`, `callHierarchy/incomingCalls|outgoingCalls` und die Benachrichtigung `textDocument/didChange` ohne `params` oder mit `"params": []` → `FailError: Unexpected JSON kind` auf stderr, Prozessende mit Code 2 (ein Programmfehler ist keine `Exception`, die -32603-Behandlung greift nicht). Die übrigen Anfragen beantworten dieselbe Eingabe mit einem leeren Ergebnis oder einer Fehlermeldung.
- Dazu: Nachrichten, die JSON, aber kein Objekt sind (`[]`, `42`, `null`, Stapelanfrage), Objekte ohne `method` und Anfragen mit `"id": null` bekommen gar keine Antwort (JSON-RPC 2.0: -32600). Anfragen vor `initialize` und nach `shutdown` werden normal beantwortet (LSP: -32002 bzw. -32600). T-2.7 sagt dazu nichts (Anfragen vor `initialize` und nach `shutdown`).

<a id="pb-349"></a>
#### PB-349 Umbenennen und Verweise übersehen inaktive Zweige; `references` beachtet `includeDeclaration` nicht

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** `includeDeclaration` wirkt, und am Wort `constructor` stehen die `new T(…)` und `base(…)`, die den Konstruktor wählen. Inaktive Zweige liest der Server weiter nicht; T-2.13 sagt das jetzt, und kommt der alte Name in einem solchen Zweig vor, wird das Umbenennen abgelehnt statt den Release-Bau zu brechen (T-2.14). Prüfungen: Gruppen `names` und `rename`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Lücke / Implementierungsfehler
- Regel/Stelle: T-2.13 („auf Wunsch mit der Deklaration“), T-2.14.
- Beobachtet: `context.includeDeclaration: false` liefert dieselbe Liste wie `true`, die Deklaration ist immer dabei (`references` in `LanguageServer.cres` liest das Feld nicht). Ein Feld, das auch in einem `#if release`-Zweig vorkommt, wird dort nicht umbenannt, der Release-Bau scheitert danach (`K has no field wert`), ohne Hinweis beim Umbenennen. Weder T-2.13 noch T-2.14 nennt diese Grenze. Verweise auf einen Konstruktor (T-2.13 nennt „Konstruktor“) gibt es nicht: am Wort `constructor` ist die Liste leer, an `new Point(…)` kommt die Klasse (so der Implementierungsplan, Zeile 1350; der Text von T-2.13 sagt es nicht).

<a id="pb-350"></a>
#### PB-350 Hover zeigt an Deklarationen nicht, was T-2.5 zusagt

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Hover zeigt an der Deklaration dasselbe wie an den Verwendungen, bei Variablen und Parametern Typ und Name, auch in `using`-Zeilen, Marken und an Typparametern. Gehe zu Definition springt auf den Namen, der Bereich umfasst ihn (T-2.5). Prüfung: Gruppe `names`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Widerspruch Text/Umsetzung
- Regel/Stelle: T-2.5 („Hover zeigt die Deklaration des Namens unter dem Cursor: bei einer lokalen Variablen oder einem Parameter Typ und Name, bei Feld, Methode, Variante oder Typ die Deklaration“).
- Beobachtet: auf dem Namen einer Methode, eines Felds, eines Typs, einer Variante oder eines Parameters **an seiner Deklaration** nichts (`origin`, `area`, `Mix(i32 a`, `abstract class Shape`, `constructor(i32 x`, `args`, `main`); auf einer lokalen Variablen an der Deklaration nur der Typ ohne Namen (`Point`, `i32`); auf Typnamen in `using geo.Point;` nichts. Gehe zu Definition springt bei Typen auf das Wort `class`/`enum` (`Point.cres:4:7`), nicht auf den Namen, und der Bereich ist immer leer (Anfang = Ende).

<a id="pb-351"></a>
#### PB-351 Schnelle Korrekturen: `discard` vor `for`, fehlende Fälle

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** `discard` steht vor dem Aufruf, wo er auch steht (hinter `if (…)`, `else`, einer Marke, im Lambda), nie im Kopf eines `for`. Jede Aktion wird vor dem Anbieten mit dem Parser geprüft. Neu sind Korrekturen für `using`-Zeilen (R-11.7) und unerreichbaren Code in einem `case` (T-2.15). Prüfung: Gruppe `edits`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler / Widerspruch
- Regel/Stelle: T-2.15 (3), (1), (2) und „Eine Aktion wird nicht angeboten, wenn die Datei vor der Änderung fehlerfrei gelesen wird und danach nicht mehr“; `LspFeatures.cres:1234-1241` und `1304-1316` (nur „Remove …“ wird geprüft).
- Beobachtet: bei `for (i32 i = 0; i < 1; a.zahl()) { … }` bietet der Server als **bevorzugte** Korrektur `discard for (…)` an, danach `[Syntax] Expected expression, found 'for'`. Kein Angebot, wenn der Aufruf nicht am Zeilenanfang steht (`if (true) a.zahl();`, `else a.zahl();`, `forEach((i32 e) => { a.zahl(); })`, `case 1: a.zahl();`), obwohl T-2.15 (3) nur `nodiscard` ausnimmt. Unerreichbarer Code in einem `case` auf einer Zeile: kein Angebot. Für R-11.7 (`using geoo.Point;`, `using geo.Pont;`) gibt es keine Korrektur, obwohl (1) die Regel nennt.

<a id="pb-352"></a>
#### PB-352 Semantische Tokens: angekündigte Arten fehlen

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Tokens gibt es jetzt auch für `main`, Varianten in Marken, ihre Bindungen, Verwendungen von Typparametern und den Alias in `using`; Parameter von Lambdas in Ketten sind `parameter` (T-2.17). Prüfung: Gruppe `shown`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Widerspruch Text/Umsetzung
- Regel/Stelle: T-2.17.
- Beobachtet: kein Token für `main` (T-2.17 nennt `function` (`main`); `T_FUNCTION` wird nirgends vergeben); keine Tokens für Varianten in `case Red:`/`case Mix(x, y):` und für die Bindungen `x`, `y` samt ihren Verwendungen; Verwendungen eines Typparameters (`T wert`, `own T w`) bleiben ohne Token, nur die Deklaration hat eines; Parameter von Lambdas in Ketten sind `variable` statt `parameter`; der Alias in `using PP = geo.Color;` hat keines.

<a id="pb-353"></a>
#### PB-353 Aufrufhierarchie lässt sich an Konstruktoren und `main` nicht öffnen

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Die Aufrufhierarchie öffnet sich auf `constructor`, `destructor`, `copy`, `main` und auf dem Typ in `new T(…)` (T-2.18). Prüfung: Gruppe `shown`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Lücke
- Regel/Stelle: T-2.18 („eingehende Aufrufe einer Methode oder eines Konstruktors“); `prepareCallHierarchy` (`LanguageServer.cres:3533`) nimmt `targetsAt`, das für Konstruktoren nichts liefert.
- Beobachtet: am Wort `constructor`, an `new Quadrat(3)`, `destructor` und `main` Ergebnis `null`; als Aufrufer erscheinen `Quadrat.constructor`, `Quadrat.destructor` und `main` dagegen in den eingehenden Aufrufen.

<a id="pb-354"></a>
#### PB-354 Bereich formatieren: einzelnes `\r` bei CRLF, Änderungen trotz Syntaxfehler

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Gelöschte Zeilen am Dateiende nehmen bei CRLF das ganze Zeilenende mit. Zum Syntaxfehler gilt jetzt der Text der Umsetzung: Wie `crescc fmt` braucht das Formatieren eines Bereichs nur Tokens, keinen Syntaxbaum (T-2.19 präzisiert). Prüfung: Gruppe `edits` (Bereich für Bereich gleich dem Ganzen, mit LF und CRLF).
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler / Widerspruch
- Regel/Stelle: T-2.19 („ein Dokument Bereich für Bereich zu formatieren ergibt denselben Text wie es ganz zu formatieren“, „Bei einem Syntaxfehler liefert der Server keine Änderung“); `LspFeatures.cres:2059-2070` (`deleteLines` beginnt hinter dem `\r` der Zeile davor).
- Beobachtet: `"i32 x;\r\n\r\n"`, erst Zeilen 1–3, dann 0–1 formatiert: `"i32 x;\r\n\n"` statt `"i32 x;\r\n"` (12 von 12 kleinen CRLF-Texten mit Leerzeilen am Ende; ein Fall in 255 zufälligen Dokumenten; mit LF keiner). Bei Texten mit Syntaxfehler (`i32 x = ;`, fehlende `}`) liefert `rangeFormatting` trotzdem Änderungen.

<a id="pb-355"></a>
#### PB-355 Sprachserver bemerkt Änderungen auf der Platte erst beim nächsten Tippen

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Der Server wertet `workspace/didChangeWatchedFiles` und `textDocument/didSave` aus und meldet sich bei Clients dafür an, die das unterstützen (VS Code); die Erweiterung braucht keine Änderung (T-2.3). Prüfung: Gruppe `protocol` (neue, geänderte und gelöschte Datei, fehlerhafte und wieder richtige `cres.yaml`, Speichern).
- Schwere: **niedrig** · Betrifft: crescc
- Art: Lücke
- Regel/Stelle: T-2.3; `dispatch` (`LanguageServer.cres:3676 ff.`) kennt `workspace/didChangeWatchedFiles` und `textDocument/didSave` nicht, auch `editors/vscode/extension.js` meldet keine Dateien.
- Beobachtet: neue Datei mit Fehler, gelöschte Datei, fehlerhafte `cres.yaml` → trotz `didChangeWatchedFiles` bleiben die alten Meldungen stehen, bis in einer offenen `.cres`-Datei getippt wird. Danach stimmt alles. Wer `cres.yaml` im Editor ändert und speichert oder den Git-Zweig wechselt, sieht veraltete Meldungen; der Text sagt es nicht.

<a id="pb-356"></a>
#### PB-356 Sprachserver zeigt nach `p.` am Zeilenende eine zweite Meldung mit leerem Namen

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Der ergänzte Name bekommt die Stelle hinter dem letzten gelesenen Token, die Folgemeldung mit leerem Namen entfällt. Prüfung: Gruppe `protocol` (`.`, `?.`, `::` und `discard p.` vor fünf Fortsetzungen).
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-2.3 („Meldungen in Zeilen, die die Erholung ergänzt hat, entfallen“); `Parser.cres`, `recovering`: `repairTo` ist die Zeile des letzten gelesenen Tokens, der ergänzte Name bekommt aber die Stelle des nächsten Tokens, also die folgende Zeile.
- Programm: `    p.` ⏎ `    return 1;` (Zustand jeder Vervollständigung nach dem Punkt).
- Erwartet: nur `Expected name, found 'return'`.
- Beobachtet: dazu `[R-7.1] P has no field ` (leerer Name) bzw. nach `P::` `[R-7.27] P:: is not a static value`, in allen 42 geprüften Fällen mit `.`, `?.` und `::` vor `}`, `return`, `if`, `i32 k` und Leerzeilen.

<a id="pb-357"></a>
#### PB-357 Dokumentsymbole verschwinden bei jedem Syntaxfehler

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Dokumentsymbole kommen bei Syntaxfehlern aus dem Baum der Fehlererholung (`LspOutline.cres`, T-2.6). Prüfung: Gruppe `shown`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Lücke
- Regel/Stelle: T-2.6 („sie kommen aus dem Syntaxbaum des aktuellen Texts“), T-2.9; `LanguageServer.cres:3193-3208` (`symbols`) parst ohne Fehlererholung und liefert bei `SyntaxError` eine leere Liste.
- Beobachtet: Fehlt ein Semikolon, ist die Gliederung leer (vorher `A` mit `x`, `f` und `B`); der Text nennt diesen Fall nicht, und die Erholung aus T-2.9 stünde zur Verfügung.

<a id="pb-358"></a>
#### PB-358 Fehlererholung des Sprachservers: dieselbe Meldung doppelt

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Eine Meldung erscheint einmal je Stelle, auch wenn die Erholung sie zweimal erreicht (T-2.9). Prüfung: Gruppe `protocol`; `check_recovery` läuft weiter über alle Konformitätstests.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler (nur `crescc lsp` bzw. `CRES_RECOVER=1 crescc ast`)
- Regel/Stelle: T-2.9
- Programm (Zeilenumbruch vor `own`):
```
class A { void m() { throw
own (
```
- Erwartet: Jede Meldung einmal.
- Beobachtet: `3:0 Expected type, found end of file`, `2:0 Expected expression, found 'own'`, `3:0 Expected type, found end of file`. In 6500 veränderten Zufallsprogrammen fünfmal; kein Hänger, kein Absturz, erster Fehler immer wie ohne Erholung.

<a id="pb-359"></a>
#### PB-359 Hervorhebung in VS Code kennt andere Zahlen und Zeichen als die Sprache

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Die Grammatik der VS-Code-Erweiterung färbt genau die Zahlen, Zeichen und Escapes, die der Lexer annimmt, und `handle` hinter `extern(…)`. Prüfung: Gruppe `grammar` in `lsp_checks.py`, die die Muster der Grammatik anwendet.
- Schwere: **niedrig** · Betrifft: VS Code
- Art: Ungenauigkeit
- Regel/Stelle: `editors/vscode/syntaxes/cres.tmLanguage.json` („numbers“, „strings“) gegen Outline Kap. 2 („Es gibt keine Typ-Suffixe“, kein `0b`, `\uXXXX` mit vier Hexziffern)
- Programm (im Editor ansehen): `i32 a = 0b101; i32 b = 1i32; char c = '\u00E9'; string s = "\u00E9";`
- Erwartet: Der Editor färbt genau die Zahlen und Zeichen, die der Lexer annimmt.
- Beobachtet: `1i32`, `0xFFi8`, `1.5f64`, `0b101` und `1e10` gelten als Zahl; das gültige `'\u00E9'` wird nicht als Zeichenliteral erkannt, und in Strings wird bei `\u00E9` nur `\u` als Escape gefärbt. `handle` nach `extern(…)` ist nicht gefärbt.

### I5 Debugger

<a id="pb-360"></a>
#### PB-360 Debugger: `next` und `stepIn` überspringen alle weiteren Durchläufe einer Schleife mit einzeiligem Rumpf

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Ein Schritt hält auch, wenn die Anweisung, bei der er begann, im selben Aufruf noch einmal läuft; weitere Anweisungen derselben Zeile überspringt er weiter (T-5.5). Prüfung: `dap_checks.py`, Gruppe `steps` (`for`, `while`, `do`, `for` über Werte, alles auf einer Zeile; mit `next`, `stepIn`, `stepOut`).
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-5.5 („`stepIn` hält an der nächsten Anweisung, `next` an der nächsten Anweisung desselben oder eines äußeren Aufrufs“); `cres-compiler/interp/src/compiler/interp/Debug.cres`, `onStmt`: ein Schritt hält nur, wenn sich Zeile, Datei oder Tiefe ändert (`newPos`, `line != d.stepLine`).
- Programm:
```
i32 main(string[] args) {
    i32 s = 0;
    for (i32 i = 0; i < 3; i++) {
        s += i;
    }
    while (s < 6) {
        s++;
    }
    return s;
}
```
- Erwartet: `next` ab Zeile 2 hält auf 4 für jeden Durchlauf (dreimal), ebenso auf 7.
- Beobachtet: Halte 2, 3, 4, 6, 7, danach hinter der Schleife; die Durchläufe 2 und 3 laufen ungesehen durch. Mit zwei Zeilen im Rumpf hält jeder Durchlauf; ein Haltepunkt auf Zeile 4 hält dreimal.

<a id="pb-361"></a>
#### PB-361 Debugger: das Programm liest nicht den Inhalt von `input`

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Das Programm liest die Bytes der Datei `input` unverändert, `Console::read` zählt Bytes und wirft bei negativer Zahl. In der Ausgabe kommt ein Zeichen an, sobald seine Bytes vollständig sind (T-5.2). Prüfung: Gruppe `streams` vergleicht Ausgabe, Fehlerausgabe und Exit-Code mit `crescc run --interp` und derselben Eingabe.
- Schwere: **mittel** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-5.2 („Das Programm liest den Inhalt der Datei `input`“), R-13.21 („`Console::read(count)` (ergänzt in M20) liest genau `count` Bytes … Ein negatives `count` wirft `ArgumentException`“); `Debug.cres`, `read` (zählt Zeichen, `count <= 0` → `""`) und `serve` (`replace("\r\n", "\n").split("\n")`).
- Programm: Kopfzeile mit Länge, Leerzeile, `Console::read(n)` (das in R-13.21 genannte Muster eines Protokolls), Eingabe `30\r\n\r\n{"name":"Jörg","ort":"Köln"}WEITER\r\n`.
- Erwartet: wie `cresi run`: `Rumpf [{"name":"Jörg","ort":"Köln"}]`, `Rest [WEITER]`, bei `read(-1)` die `ArgumentException`.
- Beobachtet: im Debugger `Rumpf [{"name":"Jörg","ort":"Köln"}WE]`, `Rest [ITER]`, `read(-1)` liefert `""`. Dazu verschwindet jedes CR vor LF, und einer Datei ohne Zeilenende am Schluss wird eines angehängt (`"a"` → `read(1)` liefert `a`, dann `\n`), auch für `Console::input()`. In der Ausgabe werden Zeichen, deren Bytes in zwei `writeBytes` geschrieben werden, zu `�`.

<a id="pb-362"></a>
#### PB-362 Debugger: Bedingungen mit `null` lassen sich nicht auswerten

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Scheitert die Prüfung mit den Typen der Werte, wird sie mit der vereinbarten Nullbarkeit und dann mit den vereinbarten Typen wiederholt (T-5.4); die Variablentabelle eines Rahmens kennt dafür jetzt den vereinbarten Typ. Prüfung: Gruppe `values` (`==`, `!=`, `??`, `?.`, `as`, in Lambda und generischer Methode).
- Schwere: **mittel** · Betrifft: crescc
- Art: Lücke
- Regel/Stelle: T-5.4 („lesend geliehen und mit dem Typ, den ihr Wert zur Laufzeit hat“) mit T-5.3; `Debug.cres`, `tyOf`.
- Programm: `string? voll = "da"; string? leer = null;`, angehalten dahinter.
- Beobachtet: `leer == null` und `leer != null` → `[R-6.3] null == null is always true`; `voll == null` und `voll != null` → `[R-6.3] string is non-nullable, so its comparison with null is constant`; `voll ?? "x"` → R-6.18, `voll?.length` → R-6.16, `leer?.length` → `[R-7.1] null has no field length`, `(b as Ab)?.x` → `[R-4.23] Ab is not a subtype of Ab`. Kein Vergleich einer Variablen mit `null` ist je auswertbar; ein Haltepunkt mit der Bedingung `x == null` hält deshalb jedes Mal und meldet einen Fehler. Aus dem Quelltext kopierte Ausdrücke scheitern je nach Wert.
- Hinweis: Der Laufzeittyp selbst ist entschieden (Implementierungsplan, Zeile 1091, Abweichung von Zeile 1047 mit „deklarierten Typen ohne Verengung“). Befund ist nur die Folge, die dort und in T-5.4 nicht steht: Kein Vergleich mit `null` lässt sich auswerten.
- Vorschlag: den deklarierten Typ der Variablen verwenden (die Tabelle des Rahmens kennt ihn) oder R-6.3/R-6.16/R-6.18/R-4.23 bei der Auswertung aussetzen; mindestens in T-5.4 nennen.

<a id="pb-363"></a>
#### PB-363 Debugger: eine Kette als ganzer Ausdruck wird mit falscher Meldung abgelehnt

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Der Ausdruck wird als Ganzes umgeschrieben, auch mit einem Alias für `Seq`; `Desugar.cres` ist unverändert. Prüfung: Gruppe `values`.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-5.4; `Debug.cres`, `evaluate`: `Desugar::chains(mut n)` schreibt nur Kinder der Wurzel um.
- Beobachtet: `v.seq().sum()`, `v.seq().map((i32 e) => e * 2).sum()`, `v.seq().count()`, `Seq::range(0, 3).sum()` → `[R-13.109] A chain is not a value: seq() must be followed by stages and a terminal operation …`; `(v.seq().sum())`, `v.seq().sum() + 0`, `$"{v.seq().sum()}"` ergeben 60.

<a id="pb-364"></a>
#### PB-364 Debugger: Haltepunkte, die nie oder anders halten, ohne dass es jemand erfährt

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Haltepunkte ohne Anweisung, in fremden Dateien oder mit ungültigem `hitCondition` sind `verified: false` mit Grund, vor `launch` gesetzte werden per Ereignis `breakpoint` bestätigt. `hitCondition` kennt `==`, `>`, `>=`, `<`, `<=` und `%`, mehrere Haltepunkte einer Zeile wirken einzeln, eine Bedingung ohne `bool` wird gemeldet, Platzhalter in Logmeldungen lesen sich wie in `$"…"` (T-5.3). Prüfung: Gruppe `breakpoints`; `dap-fuzz` benutzt alle Formen.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Lücke
- Regel/Stelle: T-5.3; `Debug.cres`, `setBreakpoints` (`verified` immer `true`), `index` (eine Nummer je Zeile), `hit`, `logText`.
- Beobachtet:
  - Zeilen ohne Anweisung (Kommentar, `} else {`, `case 1:`, zweite Zeile einer Anweisung, Zeile 9999) und Dateien, die nicht zum Programm gehören, werden mit `verified: true` bestätigt und halten nie;
  - eine Bedingung ohne Typ `bool` (`i`, `"a"`, `null`, `k`) hält nie und wird nicht gemeldet (ein Fehler in der Bedingung sonst schon);
  - `hitCondition` `> 3`, `>=3`, `%2`, `abc`, `-1` wird still als „keine Bedingung“ gelesen und hält jedes Mal;
  - von zwei Haltepunkten derselben Zeile (Bedingungen `i == 2` und `i == 4`) wirkt nur der letzte;
  - in Logmeldungen endet `{Ausdruck}` am ersten `}`: `{"}"}` und `{$"{i}"}` ergeben Syntaxfehler, `{{` lässt sich nicht schreiben.

<a id="pb-365"></a>
#### PB-365 Debugger: Bedingung in tiefer Rekursion quadratisch, Rahmen ab 10.000 leer

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Eine Bedingung und eine Logmeldung lesen nur den obersten Rahmen, und die Rahmennummern haben keine Grenze mehr. Prüfung: Gruppe `deep` (11.002 Rahmen, 11.001 Logmeldungen; verglichen wird die Dauer oben und unten, keine feste Zeit).
- Schwere: **niedrig** · Betrifft: crescc
- Art: Implementierungsfehler
- Regel/Stelle: T-5.3, T-5.6, R-12.10 (10.000 verschachtelte Aufrufe); `Debug.cres`, `hit` bildet je Treffer den ganzen Stapel mit allen Variablen (`snapshot`), Rahmennummer `tid * 10000 + i`.
- Beobachtet: Haltepunkt mit `n == 1` in `tief(n)`: Tiefe 3.000 → 3,5 s, Tiefe 11.000 → 55 s (ohne Bedingung 0,3 s); auf einem ausgelasteten Rechner 25 s und über 100 s. Bei 11.002 Rahmen zeigen die Rahmen 10.000 bis 11.001 keine Variablen, `evaluate` antwortet `Unknown frame`.

<a id="pb-366"></a>
#### PB-366 Debugger: nicht belegte Zahlvariable zeigt 0

- **Stand 24.12.2026: behoben, eingecheckt als c321671b.** Eine Zahl, der noch nichts zugewiesen ist, zeigt `not initialized`; der Interpreter führt dafür nur im Debugger ein Register je solcher Variable (T-5.6). Prüfung: Gruppe `values`, auch für Variablen im Rumpf einer Schleife.
- Schwere: **niedrig** · Betrifft: crescc
- Art: Ungenauigkeit
- Regel/Stelle: T-5.6 (der Fall fehlt), `Debug.cres`, `display` kennt „not initialized“.
- Beobachtet: `i32 uninit;` vor der ersten Zuweisung erscheint als `uninit = 0`, auch `evaluate uninit` liefert `0`, obwohl die Prüfung das Lesen vor der Zuweisung ablehnt (R-4.46).

## Teil J – Spezifikation: Lücken, Ungenauigkeiten, Widersprüche

Befunde zum Text ohne eigenen Fehler in einer Umsetzung. Zeilenangaben gelten für die deutsche Fassung, wenn nichts anderes dabeisteht.

### J1 Offene Fragen und Widersprüche

<a id="pb-367"></a>
#### PB-367 Die Operatortabelle in Kapitel „Gerüst“, Abschnitt 3.2, ist zerstört

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Die Operatortabelle im Gerüst, Abschnitt 3.2, ist in beiden Sprachen nach `Cres.g4` wiederhergestellt, mit allen Stufen von 1 bis 15 und der Assoziativität.
- Schwere: **mittel** · Betrifft: Spezifikation
- Art: beschädigter Text (deutsch und englisch)
- Stelle: `Cres Specification Outline.de.md:109–126` und `Cres Specification Outline.md:109–126`. In den Stufen 1, 5 und 7 bis 14 stehen Verweise auf Kapitel statt der Operatoren: Eine automatische Verlinkung hat offenbar die Ziffern der Spalte „Stufe“ als Kapitelnummern gelesen. Die englische Fassung hat zusätzlich „Right right“ und „left-hand left“ in der Spalte Assoziativität.
- Folge: Der Vorrang der Operatoren ist damit nur noch aus `Cres.g4` ablesbar. Es ist die einzige Tabelle dazu.
- Vorschlag: Aus `Cres.g4` wiederherstellen (1 Lambda, 2 `?:`, 3 `??`, 4 `||`, 5 `&&`, 6 `|`, 7 `^`, 8 `&`, 9 `== !=`, 10 `< > <= >=`, 10a `as`, 11 `<< >>`, 12 `+ -`, 13 `* / %`, 14 Präfix `! ~ - ++ --`, 15 Postfix; `Cres.g4:223–246`).

<a id="pb-368"></a>
#### PB-368 R-8.19 widerspricht sich: Ergebnis `shared T` als `mut`-Argument und an `ref mut`

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-8.19 nennt jetzt getrennt, was gilt: Ein Ergebnis `ref mut T` ist ein `mut`-Argument und lässt sich mit `ref mut` binden, auch ein Ort darunter. Unter einem Ergebnis `shared T` ist nur ein Ort im Objekt ein `mut`-Argument, nicht das Ergebnis selbst, und `ref mut` bindet dort nicht. So rechnen beide Prüfer; am Code war nichts zu ändern.
- Schwere: **mittel** · Betrifft: Spezifikation
- Art: Widerspruch
- Regel/Stelle: R-8.19, `Cres Statements and Expressions.de.md`:82 („Anders als ein Ziel lässt sich ein Ergebnis `ref mut T` **oder `shared T`** als `mut`-Argument übergeben und mit `ref mut` binden, auch ein Ort darunter“) gegen denselben Regeltext Z. 89 („… sind als `mut`-Argument ein Fehler …, auch wenn der Aufruf einen `shared`-Wert liefert“), Z. 87 (nur `ref mut T`), Kapitel 5 Tabelle 3.1 (`Cres Ownership Core Calculus.de.md`:87 „mit `ref mut` nicht“), Z. 321 („`ref mut` bindet dort nicht“) und Designentscheidungen Z. 542 („Wörtlich nach R-8.19 sind jetzt auch … ein `shared`-Wertergebnis als `mut`-Argument Fehler“). Beide Sprachen.
- Programm:
```
class Box { public: i64 id = 1; }
class H { public: shared Box b; constructor() { this.b = new Box(); } shared Box both() { return this.b; } }
class U { public: static void f(mut Box x) { x.id = 9; } static void inc(mut i64 x) { x += 1; } }
i32 main(string[] args) {
    H h = new H();
    U::f(mut h.both());               // a1: abgelehnt, R-5.9/R-8.19
    U::inc(mut h.both().id);          // a2: angenommen, schreibt
    ref mut Box x = mut h.both();     // a3: abgelehnt, R-5.17
    ref mut i64 y = mut h.both().id;  // a4: abgelehnt, R-5.17
    return 0;
}
```
- Erwartet: Der Regeltext sagt an einer Stelle, was gilt. Nach Z. 82 wären a1 bis a4 gültig.
- Beobachtet: cresc, crescc, cresi übereinstimmend: a1, a3, a4 abgelehnt, a2 angenommen. Die Umsetzungen folgen Z. 89 und Kapitel 5.
- Vorschlag: In Z. 82 „oder `shared T`“ streichen und den Ort darunter gesondert nennen (als `mut`-Argument ja, mit `ref mut` nein). Der Satz „Für Parameter gilt je nach Art: Welche Wurzeln …“ (siehe PB-414) steht in derselben Zeile.

<a id="pb-369"></a>
#### PB-369 V-8, V-2, Katalog R-5.13/c und INV-1 sagen noch, dass Objekte hinter einem `shared`-Feld unter einem lesenden Borrow veränderbar bleiben

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** V-8 und V-2 (Kapitel 5), die Aussage R-5.13/c und INV-1 im Aussagenkatalog sagen jetzt dasselbe wie F-10: Unter einem lesenden Borrow ist der Pfad durch ein `shared`-Feld nur lesbar; veränderbar bleibt das Objekt über andere Halter und über eine Kopie des Verweises. Der Eintrag in den Designentscheidungen verweist auf F-10. Tests: Kapitel 5, `n395` (`this`), `n396` (Parameter), `n397` (Schleifenvariable), Laufzeit `l180` (Kopie).
- Schwere: **mittel** · Betrifft: Spezifikation
- Art: Widerspruch (überholte Fassung nach F-10)
- Regel/Stelle: `Cres Ownership Core Calculus.de.md`:30 (V-8 „Über ein `shared`-Feld erreichte Objekte bleiben veränderbar“) und Z. 24 (V-2: `this.next.name()` wird zu `shared Node t = this.next; t.name();`, danach wäre auch eine `mut`-Methode erlaubt); `Cres Design Decisions.de.md`:288 (V-8 [E], nicht als geändert gekennzeichnet); `Cres Rule Catalog.de.md`:175 (R-5.13/c) und Z. 539 (INV-1: „Ausnahme nur `shared`-Verweise auf dem Pfad (R-5.24/f, V-8)“). Dagegen F-10 (`Cres Design Decisions.de.md`:568), Kapitel 5 Z. 319, Tabelle 3.1 Z. 93 („Feld: wie `p`“), Katalog R-5.24/t (Z. 228). Ausdrücklich steht das Verbot nur für Ergebnisse `ref T`, `ref`-Variablen, lokale Slices und (R-8.18) `const`; für Parameter ohne `mut`, `this` in einer Methode ohne `mut` und Schleifenvariablen ohne `mut` ergibt es sich nur aus „wie `p`“ in Tabelle 3.1.
- Programm:
```
class Leaf { public: i64 n = 0; void bump() mut { this.n += 1; } }
class Foo { public: shared Leaf leaf; constructor() { this.leaf = new Leaf(); }
    void go() { this.leaf.bump(); }                          // abgelehnt, R-5.10
    void ok() { shared Leaf x = this.leaf; x.bump(); } }     // angenommen
```
- Erwartet: V-8 und der Katalog sagen dasselbe wie F-10: Unter jedem lesenden Borrow ist der Pfad durch das `shared`-Feld nur lesbar; schreibbar ist eine Kopie des Verweises (und das Objekt über andere Halter).
- Beobachtet: alle drei Umsetzungen lehnen `p.leaf.bump()` über Parameter, `this`, `ref`-Variable und Schleifenvariable mit R-5.10 ab und nehmen die Kopie an. INV-1 nennt als Ausnahme genau das, was R-5.24/t verbietet.
- Vorschlag: V-8 umformulieren („bleiben über andere Halter und über eine Kopie des Verweises veränderbar“), V-2 um „nur lesend“ bzw. den Modus des Trägers ergänzen, Katalog R-5.13/c und die Ausnahme in INV-1 anpassen, Designentscheidungen Z. 288 mit Verweis auf F-10 versehen.

<a id="pb-370"></a>
#### PB-370 Ein Borrow auf einen Vektor mit geteilten Elementen lässt sich als Variable und als Ergebnis nicht schreiben

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Nach `ref` und `ref mut` darf vor einem Vektor oder festen Array `shared` oder `weak` stehen (`ref shared B[] x = v;`, ebenso als Ergebnistyp); es ist die Form der Elemente (R-5.17, R-5.23, R-8.16, Gerüst 3.1 Nr. 17). Geändert sind `Cres.g4`, der erzeugte ANTLR-Parser und beide Parser; die Prüfer kannten den Typ schon. Vor anderen Typen bleibt es ein Syntaxfehler. Tests: Kapitel 5, Laufzeit `l179`, `n392` bis `n394`; Grammatik `neg/162`, `neg/163`, Lesarten `087`, `088`.
- Schwere: **mittel** · Betrifft: Spezifikation
- Art: Lücke
- Regel: Gerüst 3.1 Nr. 17 (`Cres Specification Outline.de.md:85`), R-4.31, R-5.17
- Programm:
```
class B { public: i64 n = 1; }
i32 main(string[] args) { shared B[] v = [new B()]; ref shared B[] x = v; print(x.length.toString()); return 0; }
```
- Beobachtet: `[Syntax] Expected type, found 'shared'`; `ref B[] x = v` ist `[R-4.31] shared B[] is incompatible with B[]`. Dasselbe beim Ergebnistyp `ref shared B[]`. Als Parameter (`shared B[] v`), in `Slice<shared B>`, `Map<i64, shared B>` und Tupeln geht der Typ.
- Folge: Ein Vektor geteilter Objekte in einem Feld lässt sich weder mit `ref` halten noch aus einer Methode leihen, nur über Umwege als Slice.
- Frage: Nach `ref` ein `shared` zulassen, wenn ein Vektortyp folgt?

<a id="pb-371"></a>
#### PB-371 Speichermangel: drei Stellen verlangen den Programmfehler `OutOfMemoryError` mit Exit 2; den Namen gibt es in keiner Umsetzung

- **Stand 24.12.2026: behoben, eingecheckt als 4e591c3d.** Fehlt Speicher, endet das Programm in allen drei Umsetzungen sofort mit `OutOfMemoryError: Not enough memory` und Exit-Code 2, ohne aufzuräumen. `cresc` hat dafür einen eigenen Verteiler. Puffer von Strömen wachsen mit ihrem Inhalt. R-12.10, R-9.14, R-13.138. Tests: Kapitel 12 `l49`, Kapitel 13 `l273`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch Regel gegen Umsetzung
- Regel/Stelle: R-9.2 (`Cres Exceptions.de.md`:34 „Stacküberlauf, fehlender Speicher … `StackOverflowError`, `OutOfMemoryError`“), V-9.1 (`Cres Design Decisions.de.md`:664, „jede Art von Programmfehler hat einen festen Namen …, `OutOfMemoryError`“), R-12.10 (`Cres Execution Model.de.md`:66 „fehlender Speicher [ist ein] Programmfehler: … Exit-Code 2“). Ursache: `cres-compiler/runtime/cres_rt.c`:204–207 `mem_oom` schreibt „Internal error: out of memory“ und endet mit 3; in `cresc`, `cresi` und der C-Laufzeit kommt die Zeichenfolge `OutOfMemoryError` nicht vor.
- Programm:
```
i32 main(string[] args) {
    i64[] v = [];
    v.reserve(1099511627776);
    print("weiter " + v.length.toString());
    return 0;
}
```
- Erwartet: nach R-12.10 Meldung `OutOfMemoryError`, Exit 2 (oder die Reservierung bleibt ohne Wirkung).
- Beobachtet: nativ „Internal error: out of memory“, Exit 3; `cresc` und `cresi` übergehen die Reservierung und geben „weiter 0“ aus. Den Einzelfall `reserve` hat PB-203, die Kanalkapazität PB-260; hier geht es um den Namen und den Exit-Code, die an drei Stellen festgelegt, aber nirgends umgesetzt sind.
- Vorschlag/Frage: `mem_oom` auf „OutOfMemoryError: …“ mit Exit 2 umstellen (dafür braucht es keinen Speicher), oder R-9.2/R-12.10 auf „Exit-Code 3, interner Fehler“ ändern.
- Dazu: `new BufferedReader(r, 1000000000000)` ergibt nativ `Internal error: out of memory` (Exit 3), cresc bricht mit `memory allocation of 40000000000000 bytes failed` und Exit-Code 3221226505 ab. Bei der Größe `i64::MAX` gibt es drei Ergebnisse: cresc `Internal interpreter error: capacity overflow`, cresi `ArgumentException: reserve: ungültige Kapazität`, nativ `Internal error: out of memory`.

<a id="pb-372"></a>
#### PB-372 R-9.10: Was heißt „ein `throw` direkt im `finally`-Block“?

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-9.10 sagt jetzt, dass ein `throw` im ganzen `finally`-Block ein Fehler ist, auch in einem inneren `try`, dessen `catch` es finge; eine Exception aus einem Aufruf darf dort gefangen werden. Die Meldung beider Prüfer heißt „throw is not allowed in a finally block“. Tests: Kapitel 9, `n33`, Laufzeit `l27`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: ungenaue Regel, falsche Meldung
- Programm:
```
i32 main(string[] args) {
    try { print("a"); } finally { try { throw new Exception("x"); } catch (Exception e) { print("c"); } }
    return 0;
}
```
- Beobachtet: `[R-9.10] throw would exit a finally block`, obwohl das innere `catch` die Exception fängt. Steht das `throw` in einer gerufenen Methode, ist dasselbe erlaubt.
- Frage: Ist ein `throw` erlaubt, das ein `catch` innerhalb desselben `finally`-Blocks sicher fängt? Wenn nicht, die Regel als „auch nicht in einem inneren `try`“ formulieren und die Meldung anpassen.

<a id="pb-373"></a>
#### PB-373 R-7.17 schweigt zu Vektor- und Tupelliteralen, `[]`, `shared` und `weak`

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-7.17 ordnet Array- und Tupel-Literale, `[]`, Vektor zu `Slice` und `null` ein, R-7.16 nennt `shared` und `weak` neben `own` und `mut`. Beide Prüfer vergleichen Varianten jetzt auch unter `?` ohne die Form (`f(Foo? x)` neben `f(weak Foo? x)` war bisher erlaubt und dann bei jedem Aufruf mehrdeutig). Tests: Kapitel 7, `n160`, `n161`, Laufzeit `l51`. Offen bleibt das elementweise Anpassen von Literalen in der Rangliste (PB-060, anderes Paket).
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke
- Regel: R-7.17 (Rangliste) nennt nur Zahlliterale; R-7.16 nennt als Unterschied, der nicht genügt, nur `own`/`mut`. `f(shared A x)` neben `f(A x)` wird als „declared more than once“ abgelehnt, ohne dass die Regel es sagt. Zu den Literalen siehe PB-060.

<a id="pb-374"></a>
#### PB-374 Kapitel 6, Abschnitt 3.3: Es fehlen `try`, Endlosschleifen und der Stand nach `switch`

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Kapitel 6, Abschnitt 3.3, nennt Endlosschleifen (nur mit dem Literal `true` oder ohne Bedingung, ohne verlassendes `break`), `try` und den Stand nach `switch`. Tests: Kapitel 6, `a09`, `n57`, `n58`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke (die Umsetzungen sind sich einig)
- Stelle: `Cres Null Safety.de.md:53–57`. Die Liste „endet nicht normal“ nennt weder `while (true)` und `for (;;)` ohne `break` noch ein `try`, dessen Zweige alle nicht normal enden; beide Prüfer behandeln sie so. Für `switch` steht nirgends, dass danach der Schnitt der Stände aller Zweige gilt.

<a id="pb-375"></a>
#### PB-375 Tupel mit NaN: `==` ist `false`, `<=` ist `true`

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-4.50 beschreibt das Verhalten: Mit NaN in einem Tupel ist `t == t` falsch, `t <= t` und `t >= t` sind wahr, weil die Ordnung `compareTo` folgt. Test: Kapitel 4, Laufzeit `l63`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch in der Regel
- Regel: R-4.50 (`==` elementweise mit `==`, `<=` aus `compareTo` nach R-13.7)
- Programm:
```
i32 main(string[] args) {
    f64 z = 0.0; (f64, i32) n = (z / z, 1);
    print($"{n == n} {n <= n} {n.0 <= n.0}");
    return 0;
}
```
- Beobachtet: `false true false` in allen Umsetzungen.
- Frage: Bei Tupeln hinnehmen und nennen, oder `<`/`<=` elementweise wie bei Zahlen?

<a id="pb-376"></a>
#### PB-376 Die Freigabereihenfolge der Teile von Vektor, Tupel, Enum, `Map` und Lambda ist nicht festgelegt

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** V-7 legt die Reihenfolge für Tupel, Enum-Daten, erfasste Werte, Vektoren und feste Arrays fest, R-13.17, R-13.18, R-13.32, R-13.120, R-13.121 und R-13.123 die der Sammlungen, jeweils so, wie alle Laufzeiten rechnen. Tests: Kapitel 5, Laufzeit `l181`; Kapitel 13, Laufzeit `l236`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke (alle Umsetzungen gleich)
- Regel: V-7, V-14 und R-12.11 regeln lokale Variablen, Felder und Zwischenwerte; für Teile eines Werts gibt es nur R-13.32 (`Deque`, von vorn nach hinten).
- Programm:
```
class D { public: string n; constructor(string n) { this.n = n; } destructor() { print("~" + n); } }
enum E { V(D a, D b), W }
i32 main(string[] args) {
    { D[] v = [new D("v1"), new D("v2"), new D("v3")]; }
    { (D, D) t = (new D("t1"), new D("t2")); }
    { E e = E::V(new D("e1"), new D("e2")); }
    return 0;
}
```
- Beobachtet: `~v1 ~v2 ~v3 ~t2 ~t1 ~e2 ~e1`. Vorwärts gehen Vektor, festes Array, `clear()` und `SortedMap`, rückwärts Tupel, Enum-Daten, erfasste Werte eines `own`-Lambdas und `Map` am Lebensende; `Map.clear()` geht dagegen vorwärts.
- Frage: So festschreiben? Beobachtbar ist die Reihenfolge, sobald ein Destruktor etwas ausgibt (R-12.4).

<a id="pb-377"></a>
#### PB-377 R-7.10 sagt nicht, dass Feldinitialisierer auch vor dem Rumpf von `copy` laufen

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-7.10 sagt jetzt, dass die Feldinitialisierer auch vor dem Rumpf von `copy` laufen, mit ihren Nebenwirkungen. Test: Kapitel 7, Laufzeit `l52`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke (alle Umsetzungen gleich)
- Programm:
```
class A { public: i32 n = U::zaehl(); constructor() { } copy(A o) { print("n ist " + n.toString()); n = o.n; } }
class U { public: static i32 zaehl() { print("init"); return 7; } }
i32 main(string[] args) { A a = new A(); A b = copy(a); return 0; }
```
- Beobachtet: `init`, `init`, `n ist 7`. Wer nur R-7.10 liest, rechnet nicht mit der zweiten Auswertung und ihren Nebenwirkungen.

<a id="pb-378"></a>
#### PB-378 Eine private Methode erfüllt eine Mixin-Anforderung und ist damit von außen aufrufbar

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-7.20 verlangt, dass die Methode, die eine Anforderung erfüllt, `public` ist; beide Prüfer melden eine eigene private oder geschützte und eine geerbte nicht öffentliche. Compiler, Standardbibliothek und `bench` waren nicht betroffen. Tests: Kapitel 7, `n153`, `n154`.
  - Dabei fiel ein schwerer Fehler auf (siehe „Neu gefunden“, 1): Die Form der Parameter wurde nicht verglichen.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke (alle Umsetzungen gleich)
- Regel: R-7.20 verlangt nur „genau die Signatur“, R-7.2 regelt Sichtbarkeit.
- Programm:
```
mixin M { string m(); }
class C { import M; private: string m() { return "privat"; } }
class U { public: static string f(M x) { return x.m(); } }
i32 main(string[] args) { print(U::f(new C())); return 0; }
```
- Beobachtet: `privat`.
- Frage: Muss die erfüllende Methode öffentlich sein? Üblich ist das (C#, Java, Rust).

<a id="pb-379"></a>
#### PB-379 Lücke: `override` an einer Methode, die nur eine Mixin-Anforderung erfüllt

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-7.20 legt fest: `override` ist an einer Methode, die nur eine Anforderung erfüllt, erlaubt, aber nicht nötig. Pflicht ist es, wenn eine abstrakte Basisklasse die Anforderung offen gelassen hat. Beide Prüfer verhielten sich schon so. Test: Kapitel 7, Laufzeit `l50`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke
- Regel/Stelle: R-7.13 (`Cres Classes and Generics.de.md`:51 „Eine Methode, die eine **geerbte** überschreibt oder eine abstrakte implementiert, trägt `override`“), R-7.20 (:93, erfüllt „von einer Methode der Klasse“), R-7.21 (:95, `override` beim Konflikt zweier Fassungen). Ob eine Klassenmethode, die eine Anforderung (Methode ohne Rumpf) erfüllt, `override` tragen darf oder muss, steht nirgends. Das Beispiel in Kapitel 7 schreibt es ohne.
- Programm:
```
mixin Named { string name(); }
class A { import Named; public: string name() { return "a"; } }             // angenommen
class B { import Named; public: override string name() { return "b"; } }    // auch angenommen
```
- Beobachtet: beide Schreibweisen werden angenommen und verhalten sich gleich.
- Vorschlag: „`override` ist erlaubt, aber nicht nötig“ in R-7.20 ergänzen oder ablehnen.

<a id="pb-380"></a>
#### PB-380 Lücke: Kein Kapitel zählt die eingebauten Funktionen auf, und R-11.8 sagt nicht, wo sie in der Namenssuche stehen

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-11.8 hat eine siebte Stufe mit allen eingebauten Funktionen (`print`, `assert`, `fail`, `same`, `replace`, `take`) und sagt, dass eine Variable oder ein Member gleichen Namens sie ganz verdeckt. Tests: Kapitel 11, `n36`, Laufzeit `l06`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke
- Regel/Stelle: R-11.8 (`Cres Packages and Projects.de.md`:27–33) und `Cres Design Decisions.de.md`:644 nennen lokale Namen → Member → Typ-Parameter → eigenes Paket → `using` → `cres.core`. `print`, `assert`, `fail`, `same`, `replace`, `take` kommen darin nicht vor. Vollständig aufgezählt sind sie nur in `Cres Design Decisions.de.md`:258; in den Kapiteln stehen sie verstreut (R-13.21 `print`, R-9.19 `fail`, V-4.5/R-4.24 `same`, V-3 `replace`/`take`, R-6.10 `assert`).
- Programm:
```
class A { public:
    void print(i64 n) { }
    void run() { print("x"); }      // abgelehnt: R-4.22, die eigene Methode verdeckt print(string)
}
```
- Beobachtet: alle Umsetzungen einig: Eine eigene oder geerbte Methode oder eine lokale Variable gleichen Namens verdeckt die eingebaute Funktion vollständig, auch mit anderer Signatur. Damit stehen sie hinter `cres.core`.
- Vorschlag: in R-11.8 eine letzte Stufe „eingebaute Funktionen“ mit der vollständigen Liste ergänzen.

<a id="pb-381"></a>
#### PB-381 Lücke: Was „erfüllt `Hashable`/`Equatable`/`Comparable` von selbst“ für Grundtypen, `string`, Enums und Tupel außerhalb einer Schranke bedeutet

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-13.8 sagt an einer Stelle, was „erfüllt von selbst“ bedeutet: Der Typ genügt einer Schranke, der Wert hat die Methoden nicht, und nur Werte primitiver Typen und von `string` werden in den Mixin-Typ umgewandelt. R-4.22 und R-4.42 verweisen darauf; der falsche Satz im Umsetzungsplan ist berichtigt. Tests: Kapitel 13, Laufzeit `l235`, `n145` bis `n147`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke im Regeltext, dazu Widerspruch Umsetzungsplan gegen Umsetzungen
- Regel/Stelle: R-13.6 bis R-13.8 (`Cres Standard Library.de.md`:65, 77, 87), R-4.42 und R-4.50 (`Cres Types.de.md`:231, 213) sagen, diese Typen „erfüllen“ die Mixins „von selbst“. R-4.22 (:160–166) zählt die Untertypen auf und kennt nur Klassen und Mixins. `Cres Implementation Plan.de.md`:3789 (en gleich): „Die Methoden `equals`, `compareTo` und `hash` lassen sich an einem Tupel auch direkt rufen, wie an Grundtypen.“
- Programm:
```
i64 n = 5; (i64, string) t = (1, "x");
discard "a".hash();        // R-7.1 "string has no method hash"; ebenso n.hash(), n.compareTo(7), t.equals(t), e.equals(E::B)
Hashable h = "a";          // angenommen, auch aus i64, bool; Comparable<string> c = "a"; Equatable<i64> d = n; ebenso
Hashable i = t;            // R-4.34 "(i64, string) is incompatible with Hashable"
Hashable j = E::B;         // R-4.22 "E is incompatible with Hashable" (Enum ohne Daten)
U::h(t);                   // mit static i64 h<T : Hashable>(T x): angenommen
```
- Erwartet: eine Regel, die festlegt, ob „erfüllt von selbst“ nur als Schranke gilt oder auch (a) den direkten Aufruf und (b) die Umwandlung in den Mixin-Typ einschließt, für alle vier Arten gleich.
- Beobachtet: beide Compiler gleich. (a) Der direkte Aufruf ist für alle vier Arten ein Fehler, entgegen dem Plan. (b) Die Umwandlung in den Mixin-Typ geht für Grundtypen und `string`, für Tupel und Enums ohne Daten nicht. Angenommene Fälle laufen in allen Umsetzungen gleich.
- Folge: `i64 hash() { return this.name.hash(); }` ist nicht schreibbar; es geht nur über `Hashable h = this.name; return h.hash();` oder eine generische Hilfe. Die Kapitel sagen das nicht.
- Vorschlag/Frage: In R-4.50 oder R-13.8 festlegen; den Satz im Plan berichtigen. Frage: Sollen Tupel und Enums ohne Daten wie Grundtypen in den Mixin-Typ umwandelbar sein?

<a id="pb-382"></a>
#### PB-382 Verhalten, das der Text nicht festlegt (alle Umsetzungen gleich)

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Beschrieben sind der leere Text in `contains`, `indexOf`, `replace` und den Verwandten (R-13.13), die volle Unicode-Abbildung von `toUpper` und `toLower` und ihr erstes Zeichen bei `char` (R-13.12, R-13.13), `padLeft` und `padRight` mit langem Text und negativer Breite (R-13.15) und die Meldung bei einem ungültigen Cursor einer `Deque` (R-13.32). Test: Kapitel 13, Laufzeit `l237`.
  - Der Fall `addAll` mit werfendem `hash` oder `equals` kann nicht eintreten: `Set.addAll` verlangt einen kopierbaren Elementtyp, und kein kopierbarer Typ hat ein eigenes `hash` oder `equals` (`shared Key` erfüllt `Hashable` nicht, R-7.26); `T[].addAll` ruft keines von beiden auf. Dort war nichts zu ändern.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke
- `s.contains("")`, `s.indexOf("")`, `s.replace("", x)`: nicht beschrieben; Umsetzung: gefunden am Anfang, `"abc".replace("", "-")` = `-a-b-c-`.
- `Fmt::padLeft`/`padRight` mit längerem Text oder negativer Breite: nur in R-13.115 für Formatangaben beschrieben.
- `string.toUpper()`/`toLower()`: volle Unicode-Abbildung (`ß` → `SS`, `İ` → zwei Codepunkte), Schluss-Sigma: nicht beschrieben.
- `Set.addAll` und `T[].addAll`, wenn `hash`/`equals` mitten im Lauf wirft: die bis dahin eingefügten Elemente bleiben; nicht beschrieben, anders als bei `retain`/`dedup`.
- `Deque.at` mit ungültigem Cursor: `IndexError` nennt den inneren Index eines der beiden Vektoren (Cursor 2 von 2 → „Index 1 is outside 0..1“).
- Programme (vollständig, geprüft; Ausgabe `true 0 -a-b-c-`, `[abcdef] [abc]`, `STRASSE` bzw. `IndexError: Index 1 is outside 0..1`):
```
using cres.fmt.Fmt;
i32 main(string[] args) {
    print("abc".contains("").toString() + " " + ("abc".indexOf("") ?? -1).toString() + " " + "abc".replace("", "-"));
    print("[" + Fmt::padLeft("abcdef", 3) + "] [" + Fmt::padLeft("abc", -4) + "]");
    print("straße".toUpper());
    return 0;
}
```
```
using cres.collections.Deque;
i32 main(string[] args) { Deque<i64> d = new Deque<i64>(); d.pushBack(1); d.pushFront(2); print(d.at(2).toString()); return 0; }
```

<a id="pb-383"></a>
#### PB-383 Fehlende oder überholte Angaben zu `Entry`, `Deque`, `Iter::map`/`flatMap`, `Map<ui64, V>.at` und `hash()` an Grundwerten

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Ergänzt sind der Konstruktor von `Entry`, die Richtung der Iteration einer `Deque` nach `pushFront`, `map<T, U>` und `flatMap<T, U>`, die Mehrdeutigkeit von `m.at(5)` bei `Map<ui64, V>` und der Hinweis, zum Lesen `get` statt `at` zu nehmen (R-13.17, R-13.32, R-13.42). Zu `hash()` an Grundwerten siehe PB-381.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke
- Stellen und Beobachtung (Quelltext und Proben):
  - R-13.17 (:243): `Entry<K, V>` ohne den öffentlichen Konstruktor `constructor(own K key, own V value)`, den Programme aufrufen können.
  - R-13.32 (:665): „Die Iteration (…) läuft von vorne nach hinten in Einfügereihenfolge“ – falsch, sobald `pushFront` vorkommt (`pushBack(1); pushFront(2);` liefert 2, 1).
  - R-13.42 (:585 ff.): `map<T>`/`flatMap<T>` bilden nur `shared T` auf `shared T` ab; nach R-13.104 und im Quelltext gibt es `map<T, U>` und `flatMap<T, U>`.
  - R-13.17: Bei `Map<ui64, V>` ist `m.at(5)` mit einem Literal mehrdeutig (Fehler R-7.17: `at(K)` und `at(i64 cursor)`); der Text nennt nur `K = string` und `K = i64`.
  - R-13.6 bis R-13.8: Zahltypen, `char`, `bool`, `string` und Enums ohne Daten „erfüllen“ `Equatable`, `Comparable` und `Hashable`, aber der direkte Aufruf `a.compareTo(b)`, `a.equals(b)`, `a.less(b)`, `a.hash()` ist ein Fehler (R-7.1 „i64 has no method hash“). Der Text sagt das nicht; der Umsetzungsplan (:3851) hält es nur für Tupel fest. Folge: Ein `hash()` einer Klasse mit Textfeldern braucht einen generischen Umweg (`static i64 h<T : Hashable>(T x) { return x.hash(); }`), den kein Beispiel zeigt.
  - R-13.17 (:233): `at(K key)` ist `mut` und liefert `ref mut V`; deshalb sind zwei Zugriffe in einer Anweisung (`m.at("a") + m.at("b")`) ein Fehler (R-5.24: „m is borrowed mutably and cannot be read here“). Das folgt aus V-4, überrascht aber bei der naheliegendsten Benutzung; ein Hinweis auf `get` fehlt.
- Programme (vollständig, geprüft):
```
using cres.collections.Deque;   // liefert 2,1 statt „Einfügereihenfolge"
i32 main(string[] args) { Deque<i64> d = new Deque<i64>(); d.pushBack(1); d.pushFront(2); print(d.seq().map((i64 x) => x.toString()).join(",")); return 0; }
```
```
using cres.collections.Map;     // [R-7.17] The call to at is ambiguous
i32 main(string[] args) { Map<ui64, i64> m = new Map<ui64, i64>(); m.put(5, 1); print(m.at(5).toString()); return 0; }
```
```
// [R-7.1] i64 has no method hash; string has no method equals
i32 main(string[] args) { i64 a = 5; string s = "x"; print(a.hash().toString()); print(s.equals("x").toString()); return 0; }
```
```
using cres.collections.Map;     // [R-5.24] m is borrowed mutably and cannot be read here
i32 main(string[] args) { Map<string, i64> m = new Map<string, i64>(); m.put("a", 1); m.put("b", 2); print((m.at("a") + m.at("b")).toString()); return 0; }
```
- Zu `hash()` und `equals` an Grundwerten siehe auch PB-381.

<a id="pb-384"></a>
#### PB-384 Deutsche Fassung hinter der englischen: vier Stellen

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Die vier englischen Zusätze stehen jetzt auch im Deutschen (R-13.82 zu SNI und IP-Adressen, R-15.17 zum Interpreter `cresi`, „Cres: Run File“, R-13.1 ohne Abschnittsnummern, die veralten).
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch (Deutsch gegen Englisch, hier ist die englische aktueller)
- Regel/Stelle:
  1. R-13.82, `Cres Standard Library.de.md`:1168 „`host` dient als Servername (SNI)“; Englisch: „is sent as the server name (SNI) **unless it is an IP address**“. Der Code tut das Englische: `cres-compiler/runtime/cres_tls.h`:713–717 (bei einer IP-Adresse kein `SSL_CTRL_SET_TLSEXT_HOSTNAME`).
  2. R-15.17, `Cres C Interop.de.md`:149: Im Englischen steht zusätzlich „the interpreter in `crescc` loads it at run time and calls through `Native::callC` (R-13.95, Tools T-4.4)“; im Deutschen wird nur der Interpreter von `cresc` genannt.
  3. `Cres Tools.de.md`:156 „Der Befehl **Cres: Run File** führt `crescc run` für die Datei oder das Projekt in einem Terminal aus“; Englisch: „for the file, or for the project **when a `cres.yaml` lies above it**“ (so auch `editors/vscode/extension.js`:123–127).
  4. R-13.1, `Cres Standard Library.de.md`:30 „Ausbau-Bibliotheken in Abschnitt 10 bis **17**“, Englisch „10 to **18**“ (beide überholt, siehe PB-404).
- Erwartet: gleicher Inhalt.
- Beobachtet: gefunden beim Lesen nebeneinander und am Quelltext bestätigt (1 und 3).
- Vorschlag: die englischen Zusätze ins Deutsche übernehmen.

<a id="pb-385"></a>
#### PB-385 Beispiele, die nach den Regeln nicht gültig sind

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Alle fünf Beispiele sind gültig oder werden mit der genannten Regel abgelehnt. Die Beispiele aus Kapitel 9 und 10 sind jetzt Tests: Kapitel 9, Laufzeit `l28`; Kapitel 10, Laufzeit `l20`, `n56`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch (Beispiel gegen Regel), beide Sprachen
- Stellen (alle Umsetzungen gleich):
  1. `Cres Exceptions.de.md`:105–131 (§8, das einzige vollständige Beispiel des Kapitels): `return parse(f.readAll());` an einem `File` → R-7.1 „File has no method readAll“. Mit `f.readAllText()` läuft es wie beschrieben.
  2. `Cres Lambdas.de.md`:74–101 (§5): `list.forEach(…)` an einem Vektor → R-7.1, Vektoren haben kein `forEach` (R-13.16); mit `list.seq().forEach(…)` läuft die lesende Fassung; für `list.forEach((mut Foo f) => f.bump())` bleibt `for (mut Foo f : mut list)`. Ebenso die Tabelle in §1, Z. 17 „`list.forEach(…)`, `sort(…)`“.
  3. `Cres Lambdas.de.md`:39: `sort(mut list, (Foo a, Foo b) => a.x < list.length)` als Beispiel für einen Borrow-Fehler. Eine freie Funktion `sort` gibt es nicht (R-8.16/R-11.8), die Methode heißt `sortBy` und erwartet `i32` statt `bool`; das Beispiel scheitert also schon am Namen.
  4. `T : Comparable` ohne Typargument: `Cres Specification Outline.de.md`:77 (`T max<T : Comparable>(T a, T b)`), `Cres Types.de.md`:46, `Cres Design Decisions.de.md`:127 (`class SortedList<T : Comparable & Printable>`) und :130 → R-7.23 „Comparable expects 1 type arguments, got 0“. Richtig ist `T : Comparable<T>` (R-13.7).
  5. `for (x : a)` / `for (x : c)` ohne Typ: `Cres Design Decisions.de.md`:93 und :357 → Syntaxfehler; der Kopf verlangt einen Typ oder `var` (R-8.23).
- Erwartet: Beispiele der Kapitel werden angenommen (oder mit der genannten Regel abgelehnt).
- Vorschlag: Beispiele berichtigen; die vollständigen Beispiele der Kapitel zusätzlich als akzeptierte Tests führen, damit sie nicht wieder veralten (die Beispiele in Kapitel 6 §7, 7 §7, 13 §30, 15 §8 und 16 §8/§9 sind gültig und laufen).

<a id="pb-386"></a>
#### PB-386 Die Auslöser von `ThreadError` in R-9.2 und V-16.7 sind unvollständig

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-9.2 nennt alle Auslöser von `ThreadError` mit ihren Regeln und alle von `NativeError`; V-16.7 verweist darauf.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch (Tabelle gegen Regeln)
- Regel/Stelle: R-9.2 (`Cres Exceptions.de.md`:36) und V-16.7 (`Cres Threads.de.md`:19) zählen abschließend auf: zweites `join`, Warten auf sich selbst, nicht abgeholte Ausnahme, Verklemmung, Kapazität unter 1, nicht startbarer Thread. Es fehlen:
  - R-16.25 (:184) Pool mit weniger als einem Worker, R-16.28 (:190) `limit` unter 1 am Bereich,
  - R-16.26 (:186) und R-16.35 (:232) `wait()`/`waitWithin` aus einer Aufgabe desselben Pools, R-16.27 (:188) Freigabe des Pools in einer eigenen Aufgabe,
  - R-16.34 (:230) `waitWithin` nach `join()`, R-16.37 (:248) `Select.wait()` ohne Kanal,
  - R-16.43 (:309) erneutes Anfordern einer gehaltenen Sperre.
- Beobachtet: `cres-compiler/runtime/cres_rt.c` löst `ThreadError` an 18 Stellen aus (Z. 8903 bis 10090), alle durch eine Regel aus Kapitel 16 gedeckt.
- Vorschlag: in R-9.2 „und die weiteren Fälle von Kapitel 16 (R-16.25 bis R-16.28, R-16.34, R-16.35, R-16.37, R-16.43)“.
- Dazu die Zeile „C-Anbindung“ derselben Tabelle: Sie nennt nur Umwandlung, fehlende Bibliothek und fehlendes Symbol; `NativeError` melden auch Rückrufe (Exception, Aufruf nach `release` oder von einem fremden Thread, R-15.26 bis R-15.28), ein leeres `Parcel` (R-13.94) und `NativeLibrary` mit unbekanntem Namen (R-13.97).

<a id="pb-387"></a>
#### PB-387 R-16.6 zählt die Abbruchstellen auf, ohne das Warten auf das Netz; R-13.79 beruft sich dafür auf R-16.6

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-16.6 nennt `Child.waitWithin` und das Warten auf das Netz (R-13.79) als Abbruchstellen und sagt, was die Freigabe eines `Child` dabei tut.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch
- Regel/Stelle: R-16.6 (`Cres Threads.de.md`:98) nennt Methodenaufruf, Schleifendurchlauf, `join()`, Freigabe, `Thread::scope`, `ThreadPool.wait()`, `send`, `receive`, `sleep`, Methoden mit Zeitgrenze, `Select.wait()`, `Child.wait()` und Sperren. R-13.79 (`Cres Standard Library.de.md`:1128): „Jedes Warten [in `connect`, `accept`, Lesen, Schreiben, `receive`] ist eine Abbruchstelle (R-16.6)“, ebenso R-13.142 (:1130). In R-16.6 kommen `connect`, `accept` und das Lesen/Schreiben einer Verbindung nicht vor. Beide Sprachen.
- Beobachtet: nur Text; das Verhalten beim Abbruch im Netz wurde hier nicht geprüft.
- Vorschlag: in R-16.6 „oder beim Warten auf das Netz (R-13.79)“ ergänzen (das Lesen von Eingabe und C-Aufrufe regelt R-16.6 schon gesondert).
- Es fehlen außerdem `Child.waitWithin` (R-13.69) und die Freigabe eines `Child`.

<a id="pb-388"></a>
#### PB-388 R-8.26 und R-8.27 nennen `fail` nicht, R-9.19 beruft sich auf sie

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-8.26 und R-8.27 verweisen auf die eine Liste in Kapitel 6, Abschnitt 3.3 („endet nicht normal“); `fail` und Endlosschleifen zählen damit auch dem Wortlaut nach. Test: Kapitel 6, `a09`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch
- Regel/Stelle: R-8.26 (`Cres Statements and Expressions.de.md`:129) „jeder Weg durch den Rumpf endet mit `return` **oder `throw`**; sonst ist das ein Fehler“; R-8.27 (:131) zählt „`return`, `throw`, `break`, `continue` und daraus zusammengesetzte“ auf. R-9.19 (`Cres Exceptions.de.md`:101), Kapitel 6 §3.3 und `Cres Design Decisions.de.md`:379 sagen, `fail` zähle für beide wie `throw`.
- Programm:
```
class U { public: static i32 f(i32 n) { if (n > 0) { return n; } fail("x"); } }     // angenommen
i32 main(string[] args) { fail("x"); print("nie"); return 0; }                        // Warnung R-8.27 am print
```
- Beobachtet: beide Compiler folgen R-9.19. Nach dem Wortlaut von R-8.26 wäre `f` ein Fehler.
- Vorschlag: in R-8.26 auf Kapitel 6 §3.3 verweisen („kein Weg durch den Rumpf endet normal“) statt eine eigene Liste zu führen. Zu den Endlosschleifen (siehe PB-374) der gemessene Stand: `while (true)`, `for (;;)` und `do … while (true)` ohne `break` zählen als „endet nicht normal“ (R-8.26 erfüllt, Anweisung dahinter gibt die Warnung R-8.27), aber nur mit dem Literal `true`, nicht mit einer Konstante `T = true`.

<a id="pb-389"></a>
#### PB-389 Kleine Widersprüche und überholte Sätze in den Kapiteln (Sammelbefund)

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Alle 13 Punkte sind berichtigt. Bei Punkt 3 gilt jetzt V-15.12 (jede Datei in und unter dem Ordner einer C-Quelle; R-11.29 ist angepasst) und bei Punkt 4 für R-15.27 (ein Rückruf auf einem fremden Thread endet ohne Aufräumen; R-9.14 nennt die Ausnahme). Zu Punkt 13: `TlsConfig.trustedPem()` gibt es nicht mehr, `Tls::check` ist privat; `TextReader::over` ist von außen nicht aufrufbar und nach R-13.2 kein Teil der Schnittstelle.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch/Ungenauigkeit, jeweils beide Sprachen; Zeilen in der `.de.md`
  1. **V-6** (`Cres Ownership Core Calculus.de.md`:28; `Cres Design Decisions.de.md`:286 „`weak` entsteht **nur aus `shared`**“) gegen V-13 (:35) und R-4.41 (`Cres Types.de.md`:227) „nur aus `shared` **oder `weak`**“.
  2. **R-8.23** (`Cres Statements and Expressions.de.md`:107 und `Cres Design Decisions.de.md`:357) nennt das Mixin `Iterable<T>`; R-13.9 deklariert `Iterable<T, C>`. In der Liste der Quellen einer `for`-Schleife fehlt die Kette, die Kapitel 13 §30 (Z. 1326) nennt und alle Umsetzungen annehmen.
  3. **V-15.12** (`Cres C Interop.de.md`:24: in die Prüfsumme gehen „jede Datei **unter** den Ordnern … in denen eine Quelle liegt“) gegen **R-11.29** (`Cres Packages and Projects.de.md`:107: „jede weitere Datei **in** einem Ordner, in dem eine Quelle liegt, und jede Datei in und unter den Ordnern aus `include`“). `cres-compiler/front/src/compiler/project/Project.cres`:84–112 nimmt beim Quellordner nur die Dateien direkt darin (`filesBelow(d, false, …)`). Folge: Eine geänderte Datei in einem Unterordner einer C-Quelle ändert die Prüfsumme nach V-15.12, nach R-11.29 und Umsetzung nicht.
  4. **R-15.27** (`Cres C Interop.de.md`:238): Ein Rückruf auf einem fremden Thread endet „sofort mit Exit-Code 2 …, **ohne dass Destruktoren laufen**“, obwohl R-9.14 bei jedem Programmfehler das Aufräumen verlangt; R-9.14 nennt keine Ausnahme.
  5. **R-16.23** (`Cres Threads.de.md`:159) spricht von „beide Compiler“ und „der Interpreter `cresc`“, ohne `cresi` (seit M32 die Referenz nach R-12.3).
  6. **T-4.6** (`Cres Tools.de.md`:130) „Der Interpreter ist langsamer als `cresc`; der gemessene Faktor steht im Implementierungsplan (M21)“. Seit M24 ist kein Messprogramm mehr langsamer als mit `cresc run` (Umsetzungsplan Z. 1223).
  7. **V-4.5** (`Cres Types.de.md`:20), **R-4.42** (:231) und `Cres Design Decisions.de.md`:303 zählen auf, was von selbst `Equatable` ist, ohne Tupel; nach R-4.50 und R-13.6/R-13.7 gehören Tupel aus vergleichbaren Teilen dazu.
  8. **Kernkalkül §10**: Z. 629 „Am Kalkül war nichts zu korrigieren“ gegen Z. 651 „Der Beweis fand zwei Lücken im Kalkül (F-14 und F-15)“; Z. 588/589 „10 Programme … 24 Programme“ gegen Z. 649 „14 angenommene und 29 abgelehnte“ (im Ordner `fr-model/tests` sind es 14 und 29).
  9. **Kapitel 11** Z. 99 „**Bis es den Dienst** für das zentrale Verzeichnis **gibt**, ist ein Verzeichnis ein Ordner im Dateisystem“; seit M18 nehmen `registry` und `CRES_REGISTRY` auch eine Adresse im Netz (§5b, R-11.32 bis R-11.38).
  10. **Outline** Z. 10 „Zu jeder Regel gehören Testprogramme …: mindestens eines, das akzeptiert, und eines, das abgelehnt werden muss“ gegen R-14.6 („wo es sinnvoll ist in einem akzeptierten und einem abgelehnten“); 470 Regeln, davon viele nur mit Laufzeittest.
  11. **R-12.5** (`Cres Execution Model.de.md`:36 ff., „unterscheiden dürfen sie sich **nur** in diesen Punkten“) nennt R-13.44 nicht: `Env::executablePath()` liefert im Debugmodus den Interpreter, im Releasemodus das Programm (`Cres Standard Library.de.md`:764).
  12. Englisch: „**an** Cres …“ statt „a Cres …“ in C Interop Z. 5, Threads Z. 5, Standard Library Z. 609, 673.
  13. Öffentliche, aber nicht beschriebene Hilfen der Standardbibliothek: `TextReader::over(FileLines)` (`cresc/std/cres/io/Io.cres`:98, der Parametertyp ist nicht exportiert, also von außen nicht aufrufbar), `TlsConfig.trustedPem()` (`cresc/std/cres/tls/Tls.cres`:71), `Tls::check(TlsConfig)` (:98).
- Vorschlag: einzeln berichtigen; bei 3 und 4 ist zu entscheiden, welche Seite gilt.

<a id="pb-390"></a>
#### PB-390 Designentscheidungen, die überholt sind, ohne so gekennzeichnet zu sein

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Der Kopf der Designentscheidungen sagt, dass das Dokument ein Verlauf ist und im Widerspruch das Kapitel gilt. Alle in der Tabelle genannten Einträge tragen einen Hinweis „(Überholt durch …)“ oder „(Präzisiert …)“, und es heißt wieder „früher R++“.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch (`Cres Design Decisions.de.md`, Zeilen gelten auch für die englische Fassung). Das Dokument kennzeichnet Überholtes nur an wenigen Stellen („Aufgehoben durch M25“, Z. 162; „vorher `Foo& f`“, Z. 46); die folgenden Punkte stehen als gültige [E]/[A] da:

| Zeile | Sagt | Gilt heute |
|---|---|---|
| 5 | „Stand: 21.11.2026 … was entschieden ist und was noch offen ist“ | Einträge bis 22.12.2026; einen Eintrag mit [O] (offen, Z. 7) gibt es nicht mehr |
| 45 | `own` steht nur an Parametern und Lambdas | PB-288 |
| 68, 152 | jedes Objekt gehört zu genau einem Thread, Übergabe nur per `own` | M25: `Mutex`, `RwLock`, atomare Werte (Kapitel 16 §8); nur Z. 162 ist als aufgehoben gekennzeichnet |
| 74 | „einen Elementzugriff wie `t.0` gibt es nicht“ | R-4.49 (M50), `t.0` als Ort (M54) |
| 93, 357 | `for (x : a)` ohne Typ; Mixin `Iterable<T>` | R-8.23, R-13.9 (`Iterable<T, C>`), PB-385 |
| 127, 130 | `T : Comparable` ohne Typargument | R-7.23, PB-385 |
| 153 | C-Anbindung „zurückgestellt, bis der Sprachkern steht“ | Kapitel 15 seit M10, zwei Zeilen darunter entschieden |
| 156 | „keine Callbacks“ | M35, R-15.24 bis R-15.28 |
| 161 | `Thread::spawn` liefert `own Thread<T>` | V-16.1: `Thread` und `Task<T>` |
| 190 | `cres.http` als Teil der Standardbibliothek (auch 468, 471) | V-13.84: ausgelagert nach `creslib.http` |
| 268 | links von `=` „nur ein Name, Feld-, Indexzugriff oder Tupel“ | dazu Tupelelemente (R-8.19, M54) |
| 286 | `weak` nur aus `shared` | V-13, R-4.41 (PB-389) |
| 288 | V-8 | F-10 (PB-369) |
| 292 | Initialisierer von `ref`: „Variable, Feld- oder Indexzugriff“ | auch Ergebnisse, Orte unter Ergebnissen, `?.`, `as`, Tupelelemente (V-4, Z. 543, F-8, F-11, F-16) |
| 303 | `Equatable` von selbst: ohne Tupel | R-4.50 (PB-389) |
| 423, 424, 426 | `shuffle`, `reverse` über `remove`/`insert`, quadratisch | V-13.73, Z. 477 (PB-405) |
| 428 | transzendente Funktionen „folgen später“ | Z. 436, 440 (R-13.37, R-13.41) |
| 432 | „Mtime und gepuffertes Lesen folgen später“ | R-13.52 (`File::modified`, M13), `TextReader`, M61 |
| 433 | `Deque`: „Operationen am Anfang sind linear“ | R-13.32: zwei Vektoren, amortisiert konstant |
| 441 | `Iter`: „Lazy-Operationen“ | Z. 483, R-13.104: sofortige Auswertung |
| 461 | „Byteströme sind zurückgestellt“ | M61, R-13.128 ff. |
| 475 | `appendInt`, `appendFloat` „sind Cres-Quelltext über `toString()`“ | Z. 488 (V-13.83): eingebaut |
| 476 | `isEmpty`/`lastIndexOf` nur an `T[]` | Z. 486 (V-13.81) |
| 479 | `keys()`, `values()`, `toVector()`, `addAll` zurückgestellt | Z. 484 (V-13.80) |
| 483 | „Träge Iteratoren bleiben zurückgestellt“ | §24b (M39, Ketten) |
| 485 | „Schranke `Copyable` … späterer Meilenstein“ | Z. 496 (R-7.29, M38) |
| 647 | „Version 1 ist einfach-threaded …, eine Thread-Bibliothek kommt später“ | Kapitel 16 (M11, M12, M25) |
- Dazu Z. 713: „README und Designentscheidungen erwähnen „früher **Cres**““ (de und en); gemeint ist „früher **R++**“ (vom Umbenennen miterfasst, vgl. `Cres Renaming.de.md`:44 und `README.md`:7).
- Vorschlag: überholte Einträge mit „(überholt durch …)“ versehen; Z. 5 auf „Dieses Dokument ist ein Verlauf; bei Widerspruch gilt das Kapitel“ ändern. Dann genügt ein Satz, statt alle Zeilen einzeln zu pflegen.

<a id="pb-391"></a>
#### PB-391 `partitionPoint` auf `T[]` und `Slice<T>` ist benutzbar, steht aber in keinem Kapitel der Bibliothek

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** `partitionPoint` steht mit Signatur, Voraussetzung und Verhalten bei nicht geteilter Folge in R-13.16. Test: Kapitel 13, Laufzeit `l237`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke
- Regel/Stelle: nur erwähnt in Kapitel 5 (Zeile 350) und in den Entscheidungen (Zeile 547); in R-13.16/R-13.99/R-13.100 fehlt die Methode (Signatur, Verhalten bei nicht geteilter Folge). Auf `T[N]` gibt es sie nicht (R-7.1).
- Programm: (läuft in allen Umsetzungen, Ergebnis `2`)
```
i32 main(string[] args) { i64[] v = [1, 2, 5]; print(v.partitionPoint((i64 x) => x < 3).toString()); return 0; }
```
- Umsetzung: `Checker.cres:8655`, `body.rs:5687`, `Builtins.cres:330`, `CGen.cres:11505`; der Sprachserver bietet sie an (`LspFeatures.cres:1116`). Von den 62 eingebauten Methodennamen des Prüfers ist es der einzige ohne Beschreibung.
- Programm: `i64[] v = [1, 2, 3, 5, 8]; print(v.partitionPoint((i64 x) => x < 4).toString());`
- Beobachtet: in allen Umsetzungen angenommen, Ergebnis `3`.
- Vorschlag: in R-13.16 aufnehmen („Anzahl der Elemente am Anfang, für die `pred` wahr ist; verlangt, dass alle wahren vor den falschen stehen“) oder als Hilfe von `Vectors::lowerBound` kennzeichnen und nicht öffentlich machen.

<a id="pb-392"></a>
#### PB-392 Netz und TLS: Die Signaturen im Text lassen `nodiscard` weg

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Die Codeblöcke von R-13.70 und R-13.80 nennen `nodiscard` überall dort, wo der Quelltext es hat.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch
- Regel/Stelle: R-13.70, Cres Standard Library.de.md:1026–1108, R-13.80, :1136–1162; Quelltext `cresc/std/cres/net/Net.cres:214–622`, `cresc/std/cres/tls/Tls.cres`
- Beobachtet: Im Quelltext tragen `nodiscard`: `isV4`, `isLoopback`, `toString`, `port`, `localAddress`, `peerAddress`, `read`, `readWithin`, `readLine`, `readLineWithin`, `readAll`, `atEnd`, `readTimeout`. In den Codeblöcken der Regeln
  fehlt es überall, während die Codeblöcke von Abschnitt 24 und 33 es nennen.
- Folge: Wer nach dem Text `discard s.readLine();` schreibt, bekommt einen Fehler (R-8.15); nach dem Text wäre es gerade verlangt (R-8.13).

<a id="pb-393"></a>
#### PB-393 Öffentliche Member, die keine Regel nennt

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Ein Programm kann den privaten Schlüssel eines `TlsConfig` nicht mehr auslesen: `certPem()`, `keyPem()` und `trustedPem()` sind durch eine Methode ersetzt, deren Parametertyp nur die Bibliothek kennt. `Tls::check` und `TcpWriter::CLOSED` sind nicht mehr öffentlich, der Konstruktor von `Datagram` ist beschrieben (R-13.70, R-13.81). Für alles andere gilt der neue Satz in R-13.2: Was Kapitel 13 nicht nennt, gehört nicht zur Schnittstelle. Test: Kapitel 13, `n148`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Lücke
- Regel/Stelle: R-13.70, R-13.80, R-13.140; `cresc/std/cres/tls/Tls.cres` (`trustedPem`, `certPem`, `keyPem`, `check`), `cresc/std/cres/net/Net.cres:562, 603`, `cresc/std/cres/io/Io.cres:98`
- Beobachtet: `TlsConfig.trustedPem()`, `certPem()` und `keyPem()` sind öffentlich und geben den privaten Schlüssel als Text heraus; `Tls::check`, `TcpWriter::CLOSED`, der Konstruktor von `Datagram` und `TextReader::over` sind ebenfalls
  öffentlich. Alle bis auf `over` lassen sich aus einem Programm benutzen.
- Vorschlag/Frage: privat machen oder beschreiben; vor allem `keyPem()`.

### J2 Englische Fassung

<a id="pb-394"></a>
#### PB-394 Englische Fassung: Regeln mit umgekehrter oder falscher Aussage

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Alle Stellen der Tabelle sind berichtigt. Dazu ist jede Regel der betroffenen Kapitel neben der deutschen Fassung neu gelesen und, wo nötig, neu geschrieben, auch in den Kapiteln 14 bis 16, im Aussagenkatalog, in den Werkzeugen und in den Designentscheidungen. R-1.1 sagt jetzt, dass bei Abweichungen die deutsche Fassung gilt.
- Schwere: **mittel** · Betrifft: Spezifikation
- Art: Widerspruch (Deutsch gegen Englisch). Alle Zeilennummern gelten für beide Sprachen (gleiche Zeilenzahl); Zitat aus `Cres <Kapitel>.md`, dahinter der Sinn der deutschen Fassung. Die Umsetzungen folgen überall der deutschen.
- Betroffen sind nur Texte bis etwa 23.11.2026 (maschinell übersetzt); C Interop, Threads, Tools, Rule Catalog und die späteren Abschnitte (Standard Library ab §18, Design Decisions ab §24a) sind sauber.

| Stelle | Englisch | Gemeint (Deutsch) |
|---|---|---|
| Types 223, R-4.39 | „`T??` There is no such thing as primitive types (`i32?`), tuples (`(i32, string)?`), arrays … and ownership forms“ | `T??` gibt es nicht; nullbare Grundtypen, Tupel, Arrays und Besitzformen **gibt es** |
| Types 231, R-4.42 | „A type parameter `T` is not applicable to any type `void`, even primitive types“ | `T` steht für jeden Typ außer `void`, **auch** für primitive |
| Types 17, V-4.2 | „`>>` Slides arithmetic, otherwise logic for signed types“ | arithmetisch bei vorzeichenbehafteten, sonst logisch |
| Types 70 | „0 to 2n-1“ (Hochstellung verloren) | 0 bis 2ⁿ − 1 |
| Types 110, R-4.11 | „tie to the straight mantissa“ | bei Gleichstand zur **geraden** Mantisse |
| Types 168, R-4.23 | „the object that identifies `e`“ | das Objekt, das `e` bezeichnet |
| Types 175, R-4.24 | „only if the class of `a` the library mixin `Equatable<T>` can be imported and `b` converted into `T`“ | nur wenn die Klasse das Mixin **importiert** und `b` umwandelbar ist |
| Types 140, R-4.18 | „Strings are implicitly divided“ (ebenso Standard Library 528, Design Decisions 441, 696) | implizit **geteilt** (shared) |
| Types 195, R-4.31 | „element types that are not shifted“, „(reading; variable with `mut`)“ | nicht verschoben (moved); mit `mut` veränderbar |
| Outline 80 | „expressions such as `i32[2 + 2]` If a name is a constant, check a later step.“ | solche Ausdrücke sind **nicht erlaubt**; ob ein Name eine Konstante ist, prüft ein späterer Schritt |
| Ownership 15 | „A `shared` object can show several variables“ | mehrere Variablen können auf das Objekt zeigen |
| Ownership 27, V-5 | „A move **must** be in only one branch of a `if`“ | **darf** in nur einem Zweig stehen |
| Ownership 35, V-13 | „FCres `demote share e` The surface of the surface of the lake is the same as that of the surface of the lake.“ | `demote share e` entspricht an der Oberfläche dem Umweg über eine `shared`-Variable |
| Ownership 387 | „`†` marks a **shared** object“ (ebenso 485, 615) | markiert ein **freigegebenes** Objekt |
| Ownership 451, Satz 5.1 | „No object is used after **sharing**“ | nach der **Freigabe** |
| Classes 50, R-7.13 | „An overwritten method remains overwritten“ | bleibt überschreib**bar** |
| Classes 61–65, R-7.16 | Satz „Nicht erlaubt sind Varianten, die sich nur“ fehlt; es folgt nur „- in the return type; or - in ownership or borrow marking“ | die Aufzählung nennt das **Verbotene**, liest sich jetzt als erlaubt |
| Design Decisions 333 | „Variants may differ not only in return type or only in ownership and borrow markings; a static and an instance method may not be the same“ | dieselbe Regel, ebenfalls ohne das Verbot |
| Statements 25, R-8.3 | „evaluates `b` only if `a` `null` is true; `x?.…` skippes the rest of the chain if `x` `null` is false“ | `b` nur, wenn `a` `null` ist; Rest übersprungen, wenn `x` `null` **ist** |
| Statements 125, R-8.25 | „`break` terminates the innermost surrounding loop or the innermost surrounding loop `switch`“ | … oder das innerste umgebende `switch` |
| Exceptions 66, R-9.6 | „at least one `catch` or one or more `finally`“ | mindestens ein `catch` oder **ein** `finally` |
| Exceptions 83, R-9.12 | „leaving an exception to a destructor is a program error“ | verlässt eine Exception einen Destruktor, ist das ein Programmfehler |
| Exceptions 85, R-9.13 (ebenso Design Decisions 375, Ownership 36) | „If a constructor is thrown“ | **wirft** ein Konstruktor |
| Exceptions 89, R-9.14 | „If a program error is cleared up as in R-9.11: …“ | bei einem Programmfehler **wird** wie in R-9.11 aufgeräumt |
| Exceptions 97, R-9.17 | „shall be attributed only if it was before `try`“ | gilt als **zugewiesen** nur, wenn sie es vor dem `try` war |
| Packages 67, R-11.14 | Überschrift „(Maintenance)“, „in the file which: `main` A library does not have any `main`.“ | in der Datei, die `main` (in `cres.yaml`) nennt |
| Packages 153, R-11.24 | „An unset symbol is **wrong**“ | hat den Wert **falsch** (false) |
| Packages 151, R-11.23 | „first character is after void `#`“ | erstes Zeichen nach **Leerraum** |
| Execution Model 44 | „Leave to implementation“ | der Implementierung überlassen |
| Standard Library 301 | „`error` The output and the exit code determine the calling program.“ | `error` enthält die Meldung; Ausgabe und Exit-Code bestimmt **das aufrufende Programm** |
| Standard Library 371 (ebenso Design Decisions 421) | „counts modulo 264“ | modulo 2⁶⁴ |
| Standard Library 400 | „is equal in `0` to `bound − 1`“, „Expect a maximum of two trains“ | gleich**verteilt**; erwartet höchstens zwei **Züge** (Ziehungen) |
| Standard Library 495 | `round`: „next integer“ | nächst**liegende** ganze Zahl (nearest) |
| Standard Library 624 | „`IOException` for spelling errors“ | bei **Schreib**fehler (write error) |
| Standard Library 626 | „Names from after to (an existing to be replaced)“ | benennt `from` nach `to` **um** |
| Standard Library 714 | „and throws it `JsonParseException`“ | und wirft **sonst** `JsonParseException` |
| Standard Library 758, 760 | „Working list“, „Expenditure“ | Arbeitsverzeichnis, Ausgaben (output) |
| Standard Library 759 | „it ends with a signal (POSIX), `128` plus the signal number“ | **endet er durch** ein Signal, 128 plus Nummer |
| Standard Library 766, R-13.45 | Überschrift „(Remove the list)“, „If `path` there is no directory“ | Verzeichnis entfernen; ist `path` kein Verzeichnis |
| Conformance Tests 78, 82 | „accepted programs translate them“, „the rule number of an error specifies the implementation in its message“ | die Implementierung übersetzt sie; die Implementierung gibt die Regelnummer an |
| Conformance Tests 18 | „Injured R-6.2“ | verletzt R-6.2 |
| Introduction 49, 55, 57, 59 | „A list of `cres.yaml` and source folders“; „A message which requires the specification“; „An injury detected at runtime“; „Expenditure, written files“ | Verzeichnis; Meldung, die die Spezifikation verlangt; Verletzung; Ausgaben |
| Outline 191, Design Decisions 699 | „by **removing** the C code generator“ | durch **Ausbau** (Weiterentwicklung) des Codegenerators |
| Design Decisions 137 | „`cast<Color>(n)` flips when no value fits“ | **wirft** (throws) |
| Design Decisions 209 | „Types from the dependencies of a library can only use a project if it enters them itself“ | ein Projekt kann diese Typen nur nutzen, wenn … |
| Design Decisions 218 | „`export` A guy is only visible in his own project“ | **ohne** `export` ist ein Typ nur im eigenen Projekt sichtbar |
| Design Decisions 250 | „`const` applies low“ | gilt **tief** (deep) |
| Design Decisions 284 | „Borrows to return parameters remains forbidden. Nuclear calculus“ | Borrows auf Parameter zurückzugeben bleibt verboten; Kernkalkül |
| Design Decisions 308 | „rounds to the next value“ | zum nächstliegenden Wert |
| Design Decisions 354 | „`continue` always applies the loop“ | gilt immer der Schleife |
| Design Decisions 691 | „working directory that they may describe“ | das sie **beschreiben** (hineinschreiben) dürfen |
- Erwartet: beide Fassungen sagen dasselbe.
- Beobachtet: siehe Tabelle. Gegenprobe an den Umsetzungen: `i32?`, `(i32, string)?`, `i64[]?` erlaubt, `T??` nicht; Typ-Parameter mit `i64`; Überladung nur im Rückgabetyp oder nur in der Besitzform abgelehnt (R-7.16); engere Sichtbarkeit abgelehnt (R-7.13); Member vor dem ersten Label `private`; Feld verdeckbar; überschriebene Methode weiter überschreibbar; Rundung zur geraden Mantisse; `>>` arithmetisch bei `i32`, logisch bei `ui32`. Alles wie im deutschen Text.
- Vorschlag/Frage: die alten englischen Abschnitte aus dem heutigen deutschen Text neu übersetzen (nicht stellenweise flicken; die Listen von PB-395 und PB-396 betreffen dieselben Absätze). Außerdem fehlt in allen Dokumenten der Satz, welche Fassung bei Abweichung gilt; die Datei ohne Zusatz ist die englische, und nur F-7 im Katalog sagt nebenbei „Das Modell folgt der deutschen“.

<a id="pb-395"></a>
#### PB-395 Englische Fassung: normative Sätze fehlen

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Alle fehlenden Sätze sind ergänzt. `spec_check.py` vergleicht jetzt je Abschnitt die Zahl der Absätze und je Absatz ungefähr die Zahl der Sätze und die Länge; auf die alte Fassung angewandt meldet die Prüfung 55 Absätze, auf die heutige keinen. Eine einzelne fehlende kurze Aussage in einem langen Absatz findet sie nicht.
- Schwere: **mittel** · Betrifft: Spezifikation
- Art: Lücke (nur Englisch)
- Regel/Stelle (Zeile in beiden Dateien; der deutsche Satz fehlt im Englischen ganz):
  - **Outline** 43 „Es gibt keine Typ-Suffixe“; 71 „Beliebige Ausdrücke sind nicht erlaubt“ (case-Marken); 77 „Beim Aufruf werden keine Typargumente geschrieben“.
  - **Types** 49 „Für die Typregeln dieses Kapitels zählt nur der Typ ohne Besitzform …“; 110 R-4.11 „Zu große Werte werden ±∞. Diese Umwandlungen werfen nie“; 185 R-4.28 „Enums mit Daten vergleicht man mit `switch`“ (übrig bleibt „`switch`.“); 239 R-4.45 „ist nur … erlaubt“.
  - **Ownership** 25 V-3 „Aus einem Feld kann nicht herausbewegt werden“; 36 V-14 „Während der Destruktoren ist das Objekt vollständig; virtuelle Aufrufe gehen an die Klasse des Objekts“; 183 „Aus Feldern wird nie verschoben“; 402 „Bei Wurzeln anderer Art findet keine Prüfung statt“; 463 „Das ausführbare Modell (Abschnitt 10) prüft I-1, I-2, I-4 und I-5 nach jeder Anweisung“; 479 „Wegen I-5 kann der Zähler während des Loans nicht auf 0 fallen“; 535 „verhindern doppelte Freigaben“ (übrig: „drop flags `⊥` If an exception …“); 539 „Für die Sicherheit ändert sich nichts“.
  - **Null Safety** 149 V-6.1 „Für Felder, Elemente und Aufrufe zählt ihr Typ“.
  - **Classes** 11 R-7.1 „Feldnamen sind innerhalb der Klasse und ihrer Basisklassen eindeutig“; 13 „Member vor dem ersten Label sind `private`“ (übrig „`private`.“); 39 „Verlässt eine Exception einen Destruktor, endet das Programm“ (übrig „V-11).“); 52 R-7.13 „Die Sichtbarkeit darf nicht enger werden (`public` bleibt `public`)“; 97 R-7.22 „Mixin-Methoden mit“ (übrig „`virtual` can be overwritten into subclasses“); 115 R-7.26 „Im Interpreter bleiben Typargumente zur Laufzeit erhalten, im Release wird pro Typargument eigener Code erzeugt“.
  - **Statements** 13 und 78 „Felder dürfen verdeckt werden“; 23 R-8.2 „Bei einem Methodenaufruf wird zuerst der Empfänger ausgewertet, dann die Argumente, dann wird die Methode aufgerufen“; 42 R-8.6 „Klammern ändern nur die Gruppierung, nicht die Reihenfolge“ (übrig „R-8.2.“).
  - **Exceptions** 78 R-9.11 „Beim Verlassen jedes Blocks und jeder Methode“.
  - **Lambdas** 50 R-10.10; 66 „Ein Aufruf liest den Funktionswert nur und ist über jeden Borrow möglich“.
  - **Packages** 41 „Member werden nicht einzeln exportiert“.
  - **Execution Model** 64 „Ausgaben werden vor dem Ende vollständig geschrieben“.
  - **Standard Library** 36 R-13.4 „Wo es eine bequeme Alternative gibt, liefert …“; 44 „Dazu kommen:“; 116 „Reihenfolge und Duplikate bleiben erhalten“; 117 „Beim Iterieren erscheinen die Schlüssel in der Reihenfolge ihres ersten Auftretens“; 283 „Auch eine zuvor fehlende Zieldatei entsteht erst dabei“; 301 „Bei einem Argumentfehler enthält `error` die Meldung“; 303 „Intervalle unter einer Millisekunde ergeben“ (übrig „`0`.“); 318 „Die normativen Festlegungen zum Ausbau stehen in …“; 343 „Offen bleibt der Pull-Parser“; 382 „ist erlaubt“; 435 „Bei mehreren gleichen Treffern wird eine Position geliefert“; 445 „Bei einem leeren Slice liefern beide“ (übrig „`0`“); 499 „Ist x NaN, bleibt das Ergebnis NaN“; 525 „hängt s n-mal aneinander“; 629 „Fehler beim Öffnen oder Lesen werfen“; 673 „Liefert einen Borrow auf den Wert zum Schlüssel“; 724 „Bei unerwartetem Eingabeende zeigt die Position unmittelbar hinter das letzte Zeichen“; 761 „Was der Aufrufer vorher ausgegeben hat, steht vor der Ausgabe des Prozesses“.
  - **Design Decisions** 42 „Shared wird nie implizit abgeleitet“; 50 „Unmarkierte Methoden lesen nur“; 74 „Ein Tupel besitzt seine Elemente“; 78 „Die Projektdatei nennt die Sourcedatei, die“; 88 „Veränderbar als Parameter“; 89 „Deshalb braucht es keine Lifetimes“; 91 „Grenzen außerhalb des Arrays werfen eine Exception“; 130 „Lässt sich ein Typ-Parameter nicht ableiten, ist das ein Compilerfehler“; 143 „Keine Capture-Liste“; 224 Datum; 234, 263, 282 („Im Quelltext schreibt man weiterhin“), 296, 353 („Gebundene Daten sind Borrows“), 369 („So verzweigen Debug und Release nie unterschiedlich“), 386, 391 („Außer als Argument darf es nur geklammert direkt aufgerufen werden“), 423, 428, 663, 678, 697.
- Erwartet: jeder Satz der deutschen Regel steht auch in der englischen.
- Beobachtet: die Sätze fehlen, oft bleibt ein Rest (ein einzelnes Codestück mit Punkt), weil die Übersetzung an Codestücken geteilt wurde. Der maschinelle Vergleich findet das nicht, weil die Codestücke gleich sind; gefunden beim Lesen und über das Längenverhältnis der Absätze.
- Vorschlag: mit PB-394 zusammen neu übersetzen; danach das Verhältnis der Satzzahl je Absatz als Prüfung in `spec_check.py` aufnehmen.

<a id="pb-396"></a>
#### PB-396 Englische Fassung: zerstörte Sätze und falsche Fachwörter

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Die genannten Zeilen und alle gleichartigen sind berichtigt, mit einheitlichen Fachwörtern (assignment, body, release, shared, moved, registry, null, range).
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Ungenauigkeit (nur Englisch, Sinn erratbar)
- Stelle, Auswahl mit Wortlaut: Types 43 „Tulips“ (Tupel), 45 „Zero types“, 221 „Nullistic types“, 223 „(Education)“, 227 „(Slight)“, 229 „Type 12 parameters“, 272 „R-4.40 Zero“; Outline 68 „Printing statements“, 158 „printout statement“ (Ausdrucksanweisung), 69/142 „Allocation target“ (Zuweisungsziel), 70/143 „hull“, „clamped“ (Rumpf, geklammert), 73 „**`else`** It is the nearest `if`“, 138 „Zero call“; Classes 28 „(End of production)“, 67 „(Dissolution)“, 113 „Primitive Types `new()` not.“; Statements 27/82 „(Allocation)“, 40 „(Species)“, 64 „Printing statements“, 121 „Tied data“, 144 „Areas“; Exceptions 23 „Species … Mode mode“, 30 „Commitment“, 33/89 „Abortion“; Null Safety 135 „Comparison with zero“, 139 „assertive“; Lambdas 113 „R-10.5 Tortoise“; Packages 15 „Packet names“, 89 „(Dissolution)“, 95 „your own icons“; Execution Model 40 „Invoice modulo 2n“, 41 „Moving width“, 59 „(End date)“; Standard Library 111 „Methodology“, 287 „(Lists and paths)“, 291 „back strokes“, 310 „Lexa“, 373 „Excise `seed`“, 507 „(Text text)“, 575 „Arcu rod sinus“, 639 „(Dequeque)“, 728 „(Letters)“; Design Decisions 46 „Loanable is marked …“, 99 „Classes and heredity“, 123 „Type 10 parameters“, 153 „C-link (FFI): reset until the voice core stands“, 249 „calculated at maturity“, 252 „legible“, 287 „Sharing order“, 358 „result of an appeal“, 367/384/417/639 „Decide on“, 372, 696 „divided values“.
- Weitere betroffene Zeilen: Introduction 52, 53, 75; Outline 60, 75, 79, 87, 93; Types 33, 87, 102, 128, 136, 166, 181, 183, 199, 209, 215, 235, 247; Ownership 5, 28, 29, 31, 34, 78, 108, 185, 214, 274, 376, 404, 431, 439, 449, 453, 455, 497, 499, 524, 533, 570, 590, 604, 607; Null Safety 7, 78, 140; Classes 9, 22, 33, 55, 57, 74, 76, 89, 91, 103; Statements 14, 48, 56, 72, 115, 120, 127, 129; Exceptions 7, 13, 68, 72, 74, 101; Lambdas 104; Packages 5 (Datum 11.11.2026 statt 21.11.2026), 7, 13, 25, 53/83 (`besitzer.name` unübersetzt); Execution Model 7, 51, 66; Standard Library 20, 26, 40, 77, 140, 143, 157, 172, 219, 256, 264, 393, 440, 461, 463, 469, 528, 595, 609, 625, 633, 663, 677, 716, 756, 762; Conformance Tests „(assumed on …)“ durchgehend, 119; Design Decisions 47, 61, 65, 104 (`[E]` fehlt), 118, 210, 214, 219, 227, 229, 265, 266, 319, 322, 337, 342, 349, 360, 361, 374, 378, 379, 389, 392, 394, 409, 412, 424, 427, 434, 436, 437, 439, 440, 642, 645, 653, 677, 681, 689, 698.
- Beobachtet: durchgehend dieselben Fehler: Ausdruck → „printing/print-out“, Zuweisung → „allocation“, Rumpf → „hull“, Auflösung → „dissolution“, Freigabe → „sharing“, geteilt → „divided“, verschoben → „shifted“, Verzeichnis → „list“, Typ → „guy“, Null → „zero“, Bereich → „area“; Leerstellen vor Klammern („()V-13.1)“).
- Vorschlag: Glossar festlegen (assignment, body, resolution, release/drop, shared, moved, directory, null, range) und die alten Abschnitte neu übersetzen (mit PB-394/PB-395).

<a id="pb-397"></a>
#### PB-397 Englische Fassung: fehlende Sätze und beschädigter Text

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Die fehlenden und beschädigten Sätze der Standardbibliothek sind berichtigt; der Zusatz zu IP-Adressen steht auch im Deutschen (PB-384).
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Widerspruch zur deutschen Fassung
- Regel/Stelle: `Cres Standard Library.md`
  - fehlende Sätze: :283 (eine fehlende Zieldatei entsteht erst mit `commit()`), :318 (wo die normativen Festlegungen stehen), :629 (Satz über Fehler abgebrochen: „`IOException` with the affected path.“), :724 (Stelle bei unerwartetem
    Eingabeende), :761 (`call`: frühere Ausgabe steht vor der des Prozesses)
  - :371 „modulo 264“ statt 2⁶⁴
  - beschädigt oder unverständlich: :40, :77, :469, :762 („()V-13.1)“, „tosses `run` one of the following“), :728 (Überschrift „Letters“ für „Schreiben“), :758 („Working list“), :760 („Expenditure“)
  - :1168 „sent as the server name (SNI) unless it is an IP address“: Der Zusatz fehlt in der deutschen Fassung.

### J3 Überholte und redaktionelle Stellen

<a id="pb-398"></a>
#### PB-398 V-4.8 sagt, Tupel hätten kein `==`, R-4.50 gibt ihnen eines

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** V-4.8 nennt Tupel nicht mehr und verweist auf R-4.50.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch
- Stelle: `Cres Types.de.md:23` gegen `:213`; R-4.33 verweist für Arrays noch auf V-4.8. V-4.8 stammt vom November und wurde mit den Tupelvergleichen nicht nachgezogen.
- Vorschlag: „Tupel“ in V-4.8 streichen und auf R-4.50 verweisen.

<a id="pb-399"></a>
#### PB-399 Kernkalkül 1.2: „Borrows … nie zurückgegeben werden“

- **Stand 23.12.2026: behoben mit [PB-012](#pb-012), eingecheckt als 7ee07de.** Der Absatz nennt jetzt die Rückgabe von Borrows, die von `this` ausgehen, und den Loan auf den Empfänger.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch
- Stelle: `Cres Ownership Core Calculus.de.md:14` gegen V-4, R-5.23, R-5.24: Methoden können `ref T` und `ref mut T` liefern, und die Schleife „Loans statt Lifetimes“ stützt sich auf die alte Aussage.

<a id="pb-400"></a>
#### PB-400 Kernkalkül 10.4: „mit `shared` bleibt er offen“

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Kernkalkül 10.2 bis 10.5 sagen, dass Satz 5.1 auch mit `shared` bewiesen ist, nennen die heutigen Zahlen und keine Schreibweise `Foo&` mehr. Für 10.4 lief `fr-model/compare.py` neu: 41 handgeschriebene und 4488 von 5000 zufälligen Programmen übersetzbar, alle gleich beurteilt.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch
- Stelle: `Cres Ownership Core Calculus.de.md:633` gegen Abschnitt 6.2 und 10.6, wo Satz 5.1 seit M57 auch mit `shared` in Lean bewiesen ist. In 10.2 und 10.5 stehen Zahlen aus älteren Läufen und die abgeschaffte Schreibweise `Foo&` (`:641`).

<a id="pb-401"></a>
#### PB-401 R-12.1 und R-12.2 beschreiben Modi und einen gemeinsamen Zwischencode, die es so nicht gibt

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-12.1 bis R-12.3 trennen Modus und Umsetzung; verlangt ist das gleiche beobachtbare Verhalten, keine gemeinsame Zwischenrepräsentation.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch zur Umsetzung
- Stelle: `Cres Execution Model.de.md:18–20`. „Beide Modi arbeiten mit derselben Zwischenrepräsentation“: `CGen` und `VmLower` übersetzen getrennt aus dem geprüften Syntaxbaum. Native Debug-Bauten und interpretierte Release-Läufe kommen in R-12.1 nicht vor, obwohl beide unterstützt sind und getestet werden.
- Vorschlag: „Modus“ (Debug/Release) von „Umsetzung“ (nativ, `cresi`, `cresc`) trennen und die Gleichheit des beobachtbaren Verhaltens als die eigentliche Regel formulieren.

<a id="pb-402"></a>
#### PB-402 R-11.22 (vorgebaute Zwischenrepräsentation) ist nicht umgesetzt und widerspricht R-11.33

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-11.22 ist als Ausblick gekennzeichnet, der in Version 1 nicht umgesetzt ist, und widerspricht R-11.33 nicht mehr.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch
- Stelle: `Cres Packages and Projects.de.md:95` gegen `:128` (das Protokoll liefert nur Quelldateien) und gegen die Designentscheidungen (`:241`, „Nicht in M18: … vorgebaute Zwischenrepräsentationen“).
- Vorschlag: R-11.22 streichen oder als Ausblick kennzeichnen.

<a id="pb-403"></a>
#### PB-403 R-6.10 (`assert`) hat keinen Test, der abgelehnt werden muss

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Tests: Kapitel 6, `n59` (`assert(c || x != null)` verengt nichts) und `n60`. Dass `assert` in beiden Modi verengt, steht in R-6.10 und folgt daraus, dass es in beiden ausgewertet wird.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Testlücke. In der Testtabelle von Kapitel 6 steht zu R-6.10 kein `n…`-Fall, etwa dass `assert(x != null, …)` im Release-Bau nicht verengt, falls das so gewollt ist, oder dass `assert(c || x != null)` nichts verengt.

<a id="pb-404"></a>
#### PB-404 Kapitel 13: Geltungsbereich, Stand und Abschnittsnummern überholt

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Der Kopf von Kapitel 13, R-13.1, V-13.1, V-13.11, R-13.3 und die Abschnitte 8 und 9 sind auf dem heutigen Stand. R-13.37 und R-13.41 stehen jetzt im Abschnitt zu `Math`, R-13.42 bei `Iter`, R-13.96 bei den Verzeichnissen; die Nummern sind geblieben. Alle übrigen Punkte sind berichtigt.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch/Ungenauigkeit
- Stelle (`Cres Standard Library.de.md`, beide Sprachen):
  1. Z. 7: „**Normativ** sind … die Ausbau-Pakete in den Abschnitten 10 bis 18. Die übrigen Schnittstellen sind ein Arbeitsstand: Die Bibliotheken unter `cres` bleiben bis zum Abschluss der Selbstübersetzung auf Version 0.x“. Danach wären die Abschnitte 19 bis 33 (Threads, Zeit, Netz, TLS, Ketten, sortierte Sammlungen, Byteströme; 88 der 134 Regeln R-13.x) nicht normativ. Die Selbstübersetzung ist seit dem 23.11.2026 abgeschlossen (Umsetzungsplan Z. 397).
  2. Z. 30 (R-13.1) und Z. 318: „Abschnitt 10 bis 17“; V-13.1 (Z. 15) zählt sechs Bibliotheken auf, es sind 18 Pakete (`collections, core, encoding, env, fmt, hash, io, iter, json, math, native, net, process, random, sync, text, time, tls`).
  3. Z. 332: „Version 1 ist einfach-threaded“ gegen Kapitel 16; Z. 349: Roadmap führt „HTTP/1.1-Client und -Server (Abschnitt 27, **festgelegt**, M18)“ unter `cres.net`; Abschnitt 27 (Z. 1176) sagt, das Paket sei ausgelagert (bei `cres.regex`, Z. 342, ist es vermerkt).
  4. V-13.11 (Z. 25): „Transzendente Funktionen (`pow`, `exp`, `log`, `sin`, `cos`) folgen später“ gegen R-13.37/R-13.41.
  5. Regeln im falschen Abschnitt: R-13.37 und R-13.38 (`Math`, Z. 461–463) in Abschnitt 11 „Vektor-Algorithmen“, R-13.41 (`Math`, Z. 555) und R-13.42 (`Iter`, Z. 582) in Abschnitt 13 „Text-Hilfen“, R-13.96 (`Dir::createNew`, Z. 1227) in Abschnitt 28 „cres.native“.
  6. Schreibweise: `Math.pow(…)`, `Vectors.count`, `Vectors.any` (Z. 461–465) statt `::` (mit `.` ist der Aufruf ein Fehler: R-8.16 „Math is not defined here“). „Dispatch in `stdlib.rs`“ in Regeltexten (Z. 461, 580) nennt eine Datei des Rust-Compilers.
  7. Z. 553: „ein leerer delimiter **oder `limit < 1`** ist … ein Programmfehler“ bei `substringBefore`/`substringAfter`, die keinen Parameter `limit` haben. Z. 5 „**Die** Abschnitt 26 legt“. Z. 605 „**Porte:** Rust `Iterator` …“.
- Vorschlag: Z. 7 durch „Alle Abschnitte ab 1 sind normativ, ausgenommen 8 und 9“ ersetzen, Abschnitt 9 auf offene Punkte kürzen, die genannten Regeln in ihren Abschnitt verschieben (Nummern bleiben).
- Weitere Stellen: R-13.3 (:35) nennt die Methoden an eingebauten Typen „in den Abschnitten 2 bis 4 aufgeführt“; sie stehen in 3 und 29. Ende von Abschnitt 12 (:501) „mit R-13.37 festgelegt (Abschnitt 12)“, R-13.37 steht in Abschnitt 11. R-13.10 (:131): Der Satz „Auch eine Kette kann als `c` stehen“ steht am Ende des Absatzes zu `for (mut T x : mut c)`, gilt aber nur für `for` ohne `mut` (R-13.113).

<a id="pb-405"></a>
#### PB-405 R-13.25, R-13.27 und V-13.10 beschreiben `shuffle` und `reverse` noch über `remove`/`insert`

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-13.25, R-13.27 und V-13.10 beschreiben den Tausch über `swap`, R-13.2 und V-13.9 die Version der Pakete ohne Bezug auf die Selbstübersetzung.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch (überholte Fassung)
- Regel/Stelle: `Cres Standard Library.de.md`:406 (R-13.25 „Der Tausch geschieht über Herausnehmen und Einsetzen (`remove`/`insert`, R-13.16), **nicht über einen Tausch zweier Indizes**“), :457 (R-13.27 „`reverse` nimmt deshalb alle Elemente aus dem Vektor und setzt sie wieder ein“), :24 (V-13.10, quadratische Laufzeit) gegen R-13.100 (:1259 ff.) und V-13.73 (`Cres Design Decisions.de.md`:477 „`Vectors::reverse` und `Random.shuffle` verwenden `swap`“). Umsetzung: `cresc/std/cres/collections/Vectors.cres`:103–111 und `cresc/std/cres/random/Random.cres`:88–93 rufen `v.swap(i, j)`. In den Designentscheidungen stehen Z. 423, 424, 426 (alt, [E]) neben Z. 477 (neu) ohne Hinweis.
- Erwartet: der Regeltext beschreibt das Verfahren, das gilt.
- Beobachtet: sichtbar ist der Unterschied nur an der Laufzeit (linear statt quadratisch) und daran, dass kein Element den Vektor verlässt; die Ergebnisse sind gleich.
- Vorschlag: Absätze Z. 406 und 457 auf `swap` umschreiben, Z. 423/424/426 der Designentscheidungen mit „geändert durch V-13.73“ versehen.
- Ebenso R-13.2 (:33) und V-13.9 (:23): Sie knüpfen die Versionen 0.x und die freie Änderbarkeit der Schnittstellen an „bis ein in Cres geschriebener Compiler sich selbst übersetzt“. Das ist geschehen; welche Version die Bibliotheken jetzt haben und ob Schnittstellen noch ohne neue Hauptversion geändert werden dürfen, steht nirgends.

<a id="pb-406"></a>
#### PB-406 R-13.42: Signaturen von `Iter.map` und `Iter.flatMap` überholt; `take` mehrdeutig

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Die Signaturen von `Iter::map` und `Iter::flatMap` stimmen mit der Bibliothek überein, `take` liefert „höchstens die ersten `n`“, bei negativem `n` keines, und die übrigen Namen (`Iterable<T, C>`, `fold`) sind berichtigt. Test: Kapitel 13, Laufzeit `l237`.
- Schwere: **niedrig** · Betrifft: Spezifikation
- Art: Widerspruch
- Regel/Stelle: `Cres Standard Library.de.md`:587 `static shared T[] map<T>(Slice<shared T> source, Func<shared T, shared T> f);` und :590 `flatMap<T>(…)` gegen R-13.104 (:1287 ff.: zweiter Typparameter `map<T, U>`, `flatMap<T, U>`) und `cresc/std/cres/iter/Iter.cres`. Der Codeblock in R-13.42 trägt keinen Hinweis. Von 443 dokumentierten Klassenköpfen, Feldern, Konstruktoren und Methoden der Codeblöcke sind dies die einzigen Abweichungen von der Bibliothek.
- Dazu die Beschreibung von `take(source, n)`: „(n übersteigt die Länge nicht)“ liest sich als Vorbedingung; die Umsetzung kürzt still: `take(5)` bei Länge 2 liefert 2 Elemente, `take(-1)` keines.
- Vorschlag: Signaturen angleichen; „höchstens die ersten `n` Elemente; ein negatives `n` zählt als 0“.
- Weitere Namen, die es so nicht gibt: R-13.110 (:1336) „weder `begin` noch `done` noch `at` einer `Sequence` aufgerufen“ (gemeint ist `Iterable`); R-13.112 (:1373) `fold(A acc, Func<own A, T, A> step)` gegen R-13.9 `fold<A>(own A acc, …)`; R-8.23 (`Cres Statements and Expressions.de.md:107`) und `Cres Design Decisions.de.md:357` „Bibliotheks-Mixin `Iterable<T>`“, es hat zwei Typ-Parameter (`Iterable<T, C>`).

<a id="pb-407"></a>
#### PB-407 R-13.41: Beschreibungen von `toDegrees` und `toRadians` vertauscht

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** `toDegrees`, `toRadians` und `atan2` sind richtig beschrieben, im Kapitel und in den Kommentaren von `Math.cres`.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Ungenauigkeit
- Stelle: `Cres Standard Library.de.md`:577 „`toDegrees(x)` | Umrechnung **Grad → Radiant**: `x * 180 / PI`“, :578 „`toRadians(x)` | Umrechnung **Radiant → Grad**: `x * PI / 180`“ (ebenso Englisch). Die Formeln stimmen, die Richtungen sind vertauscht.
- Beobachtet: `Math::toDegrees(Math::PI)` = 180 in allen Umsetzungen.
- Dazu Z. 575: „Arkustangensinus“ für `atan2` (gemeint: Arkustangens von `y/x` im richtigen Quadranten).
- Dieselbe Vertauschung steht in den Kommentaren von `cresc/std/cres/math/Math.cres:84` und `:89`.

<a id="pb-408"></a>
#### PB-408 Abschnitt 9 beschreibt verzögerte Iteratoren als Adapterobjekte und führt HTTP weiter unter `cres.net`

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Abschnitt 9 beschreibt Ketten nach R-13.109, HTTP steht bei der externen Bibliothek, und die überholten Sätze zu Threads und Änderungszeit sind entfallen.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Widerspruch
- Stellen: Tabelle „Übersetzungsregeln“ (:327) „Lazy Iteratoren … | Adapter über dem Cursor-Protokoll `Iterable<T, C>`; sie halten einen Borrow auf die Quelle, Lebensdauer = Block (R-5.17)“; dagegen R-13.109 „Eine Kette ist kein Wert“ und die Umschreibung in Schleifen (`Cres Design Decisions.de.md`, M39). Roadmap (:350) „HTTP/1.1-Client und -Server (Abschnitt 27, **festgelegt**, M18)“ – Abschnitt 27 (:1178) verweist seit 8.12.2026 auf die externe Bibliothek `creslib.http`; bei `cres.regex` ist die Tabelle nachgezogen, hier nicht.
- Ebenso überholt: :332 „Version 1 ist einfach-threaded“ (Threads gibt es seit M11); :635 „Die Änderungszeit folgt mit `cres.time`“ und :892 „Damit schließt sich die in Abschnitt 14 genannte Lücke“.

<a id="pb-409"></a>
#### PB-409 R-13.140 widerspricht R-13.146

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-13.140 nennt `TextReader::detect` (R-13.146).
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Widerspruch
- Regel/Stelle: Cres Standard Library.de.md:1550 („Ein `TextReader` entsteht nur über `File::openTextReader` und `TextReader::of`“) gegen :1562 (`TextReader::detect`)
- Vorschlag: `TextReader::detect` ergänzen.

<a id="pb-410"></a>
#### PB-410 Angaben, die R-13.20 und R-13.21 fehlen

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Nach R-13.20 steht, was `Dir::create` mit fehlenden und vorhandenen Verzeichnissen tut, und eine Tabelle der Randfälle von `join`, `fileName`, `extension` und `parent`; R-13.21 sagt, welche Methode einen Zeilenumbruch schreibt. Test: Kapitel 13, Laufzeit `l238`. `Dir::create` auf eine vorhandene Datei ist eine `IOException`, in allen Umsetzungen (PB-218).
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Lücke
- Regel/Stelle: Cres Standard Library.de.md:287, :295
- Beobachtet: Was `Dir::create` tut (legt fehlende Verzeichnisse darüber mit an, ein vorhandenes ist kein Fehler), steht nur mittelbar in R-13.96. `Path::join`, `fileName`, `extension` und `parent` haben keine Beschreibung ihrer Randfälle
  (leerer Teil, absoluter zweiter Teil, Trenner am Ende, `.bashrc`); siehe PB-213. Dass `Console::error(text)` einen Zeilenumbruch anhängt, `Console::write` aber nicht, sagt R-13.21 nicht.

<a id="pb-411"></a>
#### PB-411 Texte: veraltete Zahlen, Lücken und Reste

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Das Gerüst nennt keine Zahlen mehr, die veralten, alle drei gemeldeten Mehrdeutigkeiten (Lesart `086`), `handle`, die erlaubten Zeichen in Namen und Zahlen, Kommentare und Zeilenenden. Der Kopf von `Cres.g4` ist berichtigt. R-1.1 und R-1.5 nennen Kapitel 2 und 3 normativ und die Meldung `[Syntax]`. `own` in Typen (PB-288), BOM (PB-294) und `t.0.1` (PB-287) sind Sache des Parser-Pakets.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- `Cres Specification Outline.de.md`, 3.4: „18 positive Dateien, 127 negative Tests, 80 Lesarten, 258 Konformitätstests“; `cres-grammar/test-report.de.txt` (28.11.2026) sagt 132 und 81; im Verzeichnis liegen heute 23, 161 und 85. Der abgelegte Bericht ist älter als `Cres.g4` (15.12.2026).
- 3.3: Einleitung nennt zwei von ANTLR gemeldete Mehrdeutigkeiten, die letzte Zeile der Tabelle nennt ihre „einzige gemeldete Mehrdeutigkeit“; tatsächlich gibt es eine dritte (`a as B<c> > d`).
- `Cres.g4`, Kopf: „Entwurf 0.15“; Zeilen 22–26 beschreiben noch `&` in Typargumenten, `return &e;` und `ref T&`, die es seit der Umstellung auf `mut` nicht mehr gibt; Zeile 9 (`own`): PB-288.
- Outline Kap. 2: `handle` fehlt neben `main` und `where` als Wort, das nur an einer Stelle ein Schlüsselwort ist (V-15.1). Nicht gesagt sind: Buchstaben sind nur `A`–`Z` und `a`–`z`; führende Nullen sind erlaubt und dezimal (`0777` ist 777); mehrere `_` hintereinander sind erlaubt (`1__0`), `0X1F` ist es nicht; Kommentare sind nicht schachtelbar; was ein Zeilenende ist; BOM (PB-294); die Ausnahme für `t.0.1` (PB-287).
- Englische Fassung, Outline Kap. 2: Der Satz „Es gibt keine Typ-Suffixe.“ fehlt; „it must be clamped as an operand“ (3.1 Nr. 3) heißt „must be put in parentheses“, „Areas“ (Nr. 14) heißt „Ranges“, „Printing statements“ (Nr. 1) „Expression statements“.
- Kapitel 2 und 3 (Outline) haben keine Regelnummern. Nach R-1.1 sind sie damit informativ, normativ ist nur `Cres.g4`, das für Escapes, Platzhalter und Formatangaben auf „Kapitel 2“ verweist. R-1.5 verlangt in jeder Ablehnung die Regelnummer; Syntaxfehler melden `[Syntax]`. Vorschlag: Regeln R-2.x und R-3.x vergeben oder die Ausnahme in R-1.5 nennen.
- Outline 3.1 Nr. 4 („Case-Marken … Literale (auch negativ)“) und die Grammatik: siehe PB-278 und PB-286.

<a id="pb-412"></a>
#### PB-412 R-4.53: fehlendes Komma verdreht den Satz

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Das Komma steht, auch in der Aussage R-4.53/d.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Stelle: `Cres Types.de.md:55`: „ein geliehenes Argument für einen Parameter `X` eine Schleife über ein Element und …“; gemeint ist „… für einen Parameter `X`, eine Schleife über ein Element und …“.

<a id="pb-413"></a>
#### PB-413 Veraltete Kopfzeilen und Statusabsätze

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Die Kapitel tragen keine Stand- und Entwurfszeilen mehr und verweisen auf das Gerüst; Angaben zur Umsetzung stehen im Implementierungsplan. Einleitung, Ausführungsmodell und Gerüst sind nachgezogen.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Stelle: `Cres Types.de.md:5` („Stand: 21.11.2026, Entwurf 0.3“) und die Köpfe der meisten anderen Kapitel; `Cres Introduction.de.md:75` („Es gibt noch keine Implementierung; die Konformitätstests sind deshalb bisher nur auf Syntax geprüft“); dort nennt Abschnitt 2 die Kapitel 15 und 16 nicht. `Cres Execution Model.de.md:76` („Solange es keine Implementierung gibt …“), die Tabelle darunter kennt nur l01 bis l07.
- Dazu das Gerüst selbst: Die Kapiteltabelle nennt alte Regelbereiche (etwa R-4.1 bis R-4.48, V-4.0 bis V-4.11), und „Nächste Schritte“ beschreibt Erledigtes.
- Vorschlag: Statusangaben an einer Stelle führen (Implementierungsplan) und in den Kapiteln streichen.

<a id="pb-414"></a>
#### PB-414 R-8.19: ein eingeschobener Satz zerreißt die Aufzählung

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** In R-8.19 steht der eingeschobene Satz vor der Einleitung der Liste.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Stelle: `Cres Statements and Expressions.de.md:82`: „Für Parameter gilt je nach Art: Welche Wurzeln und Schritte ein Ziel haben kann …, fasst die Tabelle in Kapitel 5 … zusammen (M59).“ Der erste Halbsatz leitete die folgende Liste (lesend, `mut`, `own`) ein.

<a id="pb-415"></a>
#### PB-415 R-8.7: „sonst wird eine Exception geworfen“ bei Bereichsgrenzen

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-8.7 nennt für Bereichsgrenzen den Programmfehler `IndexError` (R-9.2).
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Widerspruch im selben Absatz
- Stelle: `Cres Statements and Expressions.de.md:44`, letzter Satz: „Es muss `0 ≤ i ≤ j ≤ length` gelten, sonst wird eine Exception geworfen.“ Für einen Index nennt derselbe Absatz richtig den Programmfehler `IndexError` (R-9.2).
- Beobachtet: `v[2..1]` endet in allen Umsetzungen mit `IndexError: Range 2..1 is outside 0..3` und Exit-Code 2; `catch (Exception e)` fängt es nicht.
- Vorschlag: „sonst ist das ein Programmfehler (`IndexError`)“.

<a id="pb-416"></a>
#### PB-416 Nummern, Verweise, Testköpfe (Sammelbefund)

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Punkte 1 bis 8 sind in den Dokumenten berichtigt, 9, 10 und 13 in den Testköpfen; `CommandLineParser` und `ElapsedTimer` gehören jetzt zu R-13.22. Zu 11 und 12: R-14.2 erlaubt mehr als zwei Ziffern und gleiche Nummern, eindeutig ist der ganze Name; umbenannt ist kein Test. `spec_check.py` findet jetzt auch Testnamen ohne Endung, die es nicht gibt.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Ungenauigkeit
- Nummern:
  1. **R-15.23** gibt es nicht, ohne Hinweis; `Cres C Interop.de.md`:301 spricht von „R-15.19 bis R-15.29“.
  2. **V-13.13 bis V-13.36** sind nirgends definiert oder als unbenutzt erklärt; **V-13.37 bis V-13.101** stehen nur in den Designentscheidungen, während Kapitel 13 §0 „die ergänzenden Festlegungen“ mit V-13.12 enden lässt.
  3. **F-22 bis F-24** stehen nur in `Cres Design Decisions.de.md`:622–624; der Katalog §4 (`Cres Rule Catalog.de.md`:549 ff.) endet mit F-21, obwohl Aussagen des Katalogs F-22 bis F-24 nennen.
  4. **M63** fehlt in der Meilensteintabelle des Umsetzungsplans (endet mit M62), der Abschnitt steht (Z. 5517 ff.).
  5. Reihenfolge: V-4.13 vor V-4.12 (`Cres Types.de.md`:27/28), V-14.2 hinter V-14.6 (`Cres Conformance Tests.de.md`:18). Outline ohne Abschnitt 4.
- Verweise:
  6. Englisch: Die Überschrift `Cres Design Decisions.md`:222 heißt „Central directory for libraries“ ohne „13b.“; die Verweise „Section 13b“ (Design Decisions 207, 211; Standard Library 30; Packages 7) finden sie nicht.
  7. `Cres Rule Catalog.de.md`:129, 150, 174, 184, 186 (en gleich): „(Abschnitt 7)“, „(Abschnitt 3.2)“, „(Abschnitt 8)“ meinen Abschnitte von Kapitel 5; im Katalog, der selbst Abschnitte hat, fehlt „Kapitel 5“.
  8. `Cres Design Decisions.de.md`:427 nennt den Test `n08_vectors_ohne_comparable`; er heißt `n08_vectors_without_comparable`. Alle anderen genannten Tests gibt es.
- Tests (von 1697 geprüft):
  9. `conformance/ch08_statements/runtime/l16_switch_escaped_string_label.cres` nennt **R-3.6**; Kapitel 3 hat keine Regeln.
  10. `conformance/ch13_standard_library/runtime/l13_command_line_parser.cres` hat keine Zeile `// Regel:`, weil `CommandLineParser` und `ElapsedTimer` (`Cres Standard Library.de.md`:299–303) keine Regelnummer haben.
  11. Doppelte Testnummern: ch05 `n318` (`n318_as_of_shared_tuple_element_mut_argument`, `n318_enum_value_is_not_a_static_place`); ch13 `l36`, `l100` bis `l107`.
  12. R-14.2 (`Cres Conformance Tests.de.md`:37) verlangt eine **zweistellige** Nummer im Dateinamen; 513 Tests haben drei Stellen.
  13. R-14.3 (erste Zeile des Kopfes): elf Tests weichen ab (ch05 `a09_shared_results`, `a10_downcast_borrows`, `a11_bind_under_result`; ch13 `a20_stream_types`, `a21_text_charsets`, `n08` bis `n12`; ch16 `a05_stream_generic_transferable`). `ch08_statements/rejected/n343_payload_binding_in_switch_over_int.cres` erwartet „je ein Fehler an den beiden Mustern“, R-14.4 kennt nur „genau ein Fehler“ mit einer markierten Zeile je Fehler.
- Kein Befund: R-13.53 bis R-13.57 und R-13.86 bis R-13.93 fehlen mit Hinweis (ausgelagert).

<a id="pb-417"></a>
#### PB-417 Aussagenkatalog: überholte Hinweise

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Alle Punkte sind berichtigt. Neu sind die Aussagen R-8.2/b und R-8.2/c (Empfänger vor Argumenten; dieselbe Reihenfolge für Moves und Leihen) mit dem Test `l172` in Kapitel 8.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Ungenauigkeit
- Stelle (`Cres Rule Catalog.de.md`, en gleich):
  1. Z. 300 „R-8.8/c steht nur in der deutschen Fassung (F-7)“; nach Z. 561 ist das seit M55 erledigt, und `Cres Statements and Expressions.md`:46 enthält den Satz.
  2. Z. 549 (Einleitung von §4) endet bei F-21 (siehe PB-416, Punkt 3). Kopf „Stand: 17.12.2026“ bei Einträgen bis 22.12.2026.
  3. R-4.49/w (Z. 65: „Ein Element … eines Aufrufs, der einen Wert liefert, ist weder Ziel noch `mut`-Argument“) ohne die Ausnahme des Kapitels für geteilte Werte (`Cres Types.de.md`, R-4.53 „Ein geteilter Wert als Ergebnis eines Aufrufs … ist Träger eines Orts“): `h.get().1 = 7;` mit `shared (B, i64) get()` ist gültig und schreibt, mit `shared (i64, i64)` abgelehnt.
  4. Der zweite Satz von R-8.2 („zuerst der Empfänger, dann die Argumente“) hat keine Aussage; die Aussagen zu R-8.2 decken nur den ersten.
  5. R-5.13/c und INV-1: siehe PB-369. R-4.53/d (Z. 110) übernimmt das fehlende Komma aus R-4.53. R-5.10/c benutzt `move`, das es an der Oberfläche nicht gibt. INV-4 im Englischen „sentence 5.3“ statt „Theorem 5.3“.

<a id="pb-418"></a>
#### PB-418 Testtabellen nennen vorhandene Tests nicht

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Die Tabellen von Kapitel 15 und 16 nennen alle 60 und 104 Tests, der Kopf von `l58_generic_base_transfer` die richtigen Regeln.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Kapitel 16, Abschnitt 11: Es fehlen 11 der 98 Tests: `l42_pool_capture_string`, `l43_pool_worker_yields`, `l56_map_shared_readers`, `l57_thread_body_in_parentheses`, `l58_generic_base_transfer`, `l59_map_views_readers`,
  `l60_string_methods_first_in_threads`, `l61_cancel_at_loop_end`, `l62_generic_new_in_threads`, `n27_shared_thread`, `n28_shared_atomic`.
- Kapitel 15, Abschnitt 10: Es fehlen 8 der 60 Tests: `l11_invalid_utf8`, `l12_nul_in_string`, `l28_same_symbol_two_libraries`, `l29_symbol_named_like_local`, `l30_optional_library_threads`, `n28_extern_base_class`,
  `n29_shared_extern_class`, `n30_lock_without_native`.
- Beides gilt für die deutsche und die englische Fassung. Umgekehrt gibt es jeden genannten Test. `l58_generic_base_transfer` nennt im Kopf R-16.5/R-16.6, prüft aber R-16.7/R-16.9.

<a id="pb-419"></a>
#### PB-419 Kleine Unstimmigkeiten in Kapitel 15 und seinen Verweisen

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-15.16 sagt, dass Aufrufe von C nicht gegeneinander gesperrt werden und das Programm eine Bibliothek schützt, die das braucht. R-11.21 und R-11.31 nennen die C-Dateien, die Regeln stehen in der Reihenfolge ihrer Nummern, die Lücke bei 23 und der Name des Gerüsts sind berichtigt.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Die Regelnummer R-15.23 fehlt ohne Hinweis; R-15.29 steht in Abschnitt 2 zwischen R-15.6 und R-15.7, R-15.18 in Abschnitt 4 vor R-15.17.
- Abschnitt 9 sagt, R-11.21 nenne die C-Dateien nach R-15.20. In Kapitel 11 steht davon weder in R-11.21 noch in R-11.31 etwas („Kopiert werden `cres.yaml` und die Quelldateien, die der Compiler lädt“); nur R-11.29 nennt sie. Die Umsetzung veröffentlicht sie.
- R-15.17 hat in der englischen Fassung einen Absatz über den Interpreter in `crescc` (`Native::callC`, R-13.95, T-4.4), der in der deutschen fehlt.
- R-15.16 sagt nichts dazu, dass eine C-Funktion aus mehreren Threads zugleich gerufen werden kann, obwohl R-16.23 C-Aufrufe aus jedem Thread erlaubt und dafür auf R-15.16 verweist: Wer sorgt dafür, dass die Bibliothek threadsicher ist?
- Kapitel 16 nennt das Rahmendokument „Cres Spezifikationsübersicht“, Kapitel 15 „Cres Spezifikationsgerüst“; die Datei heißt `Cres Specification Outline.de.md`.

<a id="pb-420"></a>
#### PB-420 Kapitel 11: Bestandsliste und Exportregel sind unvollständig

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-11.1 und R-11.10 nennen `extern`-Klassen und Handles, und die Tabelle in Abschnitt 8 nennt alle Tests des Kapitels.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Ungenauigkeit
- Regel/Stelle: `Cres Packages and Projects.de.md`, R-11.1, R-11.10, Abschnitt 8 (Zeilen 180-202).
- Beobachtet:
  - R-11.1 und R-11.10 zählen auf, was eine Datei enthält und was `export` tragen darf, ohne `extern`-Klassen und Handles; beide Compiler nehmen `export extern("tiny") class T` und `export extern("tiny") handle H(weg);` nach der Grammatik in Kapitel 15 an, und ohne `export` ist beides in einem anderen Projekt nicht benutzbar;
  - die Tabelle in Abschnitt 8 nennt 22 vorhandene Tests nicht (a03, a04, l01, l05, n05–n13, n26–n34);
  - sie nennt `n01_using_conflict.cres` und `n02_alias_shadowed.cres`; beide sind Verzeichnisse ohne Endung.

<a id="pb-421"></a>
#### PB-421 Kapitel 14 beschreibt den Stand vom November

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Kapitel 14 nennt keine Testzahlen mehr (die Werkzeuge geben sie aus), R-14.1 nennt `conformance/tls/`, R-14.2 bis R-14.4 beschreiben Namen und Köpfe, wie sie sind, und R-16.23 steht nicht mehr unter den Regeln ohne Test.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Ungenauigkeit
- Regel/Stelle: `Cres Conformance Tests.de.md`, R-14.1 bis R-14.3, Abschnitte 4 und 5.
- Beobachtet:
  - 1697 Tests statt der genannten 332; Tabelle „Stand vom 21.11.2026“: Kapitel 5 hat 289 abgelehnte Programme, Kapitel 8 hat 249, Kapitel 13 hat 20 akzeptierte, 115 abgelehnte und 190 Laufzeittests (Tabelle: 26+25, 22, 5/7/9); Kapitel 15 (30 abgelehnt, 30 Laufzeit) und 16 (5/30/63) fehlen;
  - Regeln je Kapitel: Kapitel 4 nennt 47 statt 53, Kapitel 11 25 statt 38, Kapitel 13 20 statt 134;
  - R-14.2 verlangt eine „zweistellige Nummer“, 513 Namen haben drei Stellen;
  - R-14.3 legt die erste Zeile fest; zehn akzeptierte Tests weichen ab (fünfmal „muss angenommen werden“, viermal „muss übersetzt werden und eine Warnung erzeugen“, einmal „muss fehlerfrei übersetzt werden“);
  - `conformance/tls/` kommt in R-14.1 nicht vor;
  - Abschnitt 5 führt R-16.23 als „ohne eigenen Test“, ein Laufzeittest nennt sie.

<a id="pb-422"></a>
#### PB-422 README und Werkzeugkapitel: veraltete und fehlende Angaben

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** Kapitel Werkzeuge und alle READMEs sind auf dem heutigen Stand (`crescc cache`, `--check-access`, Register-Maschine, Sprachserver, `native-tls`, `spec_check.py`, `variants.py`), die Umgebungsvariablen stehen in den Werkzeugen, und `Cargo.toml` nennt `cresi` als Referenz.
- Schwere: **redaktionell** · Betrifft: Spezifikation
- Art: Ungenauigkeit
- Regel/Stelle und Beobachtung:
  - `Cres Tools.de.md:130` (T-4.6): „Der Interpreter ist langsamer als `cresc`; der gemessene Faktor steht im Implementierungsplan (M21)“ – seit M24 ist er bei keinem Programm langsamer als `cresc run` (`Cres Implementation Plan.de.md:1223`);
  - `cres-compiler/README.de.md` (die englische Fassung hat Zeile 5, 27 und 28 schon berichtigt, die übrigen nicht): Zeilen 5 und 7 beschreiben den Compiler als „wird Schritt für Schritt … geschrieben“, „Stand 22.11.2026“; Zeile 24 „als `shared Ty` geteilt“ (seit M27 Nummern in einer Typtabelle, `Ty.cres:38`); Zeilen 27 und 28 mit übrig gebliebenem `;`; Zeile 32 ohne `LspFeatures.cres`; Zeile 33 ohne `cache` und `dap`; Zeile 77 „folgt der Debug-Semantik“ und „Generics werden nicht vervielfältigt“ (seit M8 beide Modi, seit M34 Spezialisierungen); Zeile 100 `crescc test` ohne `--interp`; Zeile 165 „`crescc lsp` prüft nach jeder Änderung das ganze Projekt neu“ (T-2.10: seit M26 inkrementell);
  - `README.md` (Wurzel): die Tabelle der Befehle nennt `crescc cache info|clean` und `--check-access` nicht (Zeilen 246-265); Zeile 328 verweist für den Interpreter auf den Bytecode aus M22, den M24 ersetzt hat;
  - Umgebungsvariablen ohne Beschreibung in den Kapiteln oder READMEs: `CRESC_NUR_PRUEFEN`, `CRES_STACKCHECK`, `CRES_GEN_TIMINGS`, `CRES_LSP_TIMINGS` (die drei letzten nur im Implementierungsplan).
- Dazu die READMEs:
  1. `README.md:292` „Build it with Rust and Cargo (no third-party crates)“; `cresc/crates/cres-interp/Cargo.toml` hängt von `libffi`, `libloading` und `native-tls` ab, `cresc/crates/cres-sema/Cargo.toml` von `native-tls`.
  2. `cresc/README.de.md` und `.md`, Zeile 28, nennen `libloading` und `libffi`, nicht `native-tls`; im Kopf steht „Stand: Meilensteine M1 … M5“.
  3. `cres-grammar/README.de.md`: Die Tabelle der Werkzeuge nennt `tools/spec_check.py` und `tools/variants.py` nicht.
  4. `cresc/crates/cres-interp/Cargo.toml`: „Debug-Interpreter (Referenzimplementierung, R-12.3)“; Referenz ist seit M21/M32 `cresi`.

## 5. Ursachen, die sich gemeinsam beheben lassen

Die Vorschläge sind aus dem Vergleich der Befunde entstanden und nicht erprobt.

- **Fehlertyp ohne Meldung ist ein interner Fehler.** Endet eine Prüfung ohne Meldung, obwohl ein Ausdruck den Fehlertyp trägt, sollte der Compiler abbrechen statt Code zu erzeugen. Das hätte [PB-013](#pb-013), [PB-017](#pb-017), [PB-048](#pb-048) und [PB-019](#pb-019) sofort gezeigt. Dazu eine Prüfung aller abgeleiteten Typen mit denselben Regeln wie für hingeschriebene ([PB-014](#pb-014), [PB-015](#pb-015), [PB-016](#pb-016)).
- **Eine einzige Funktion für „welche Orte leiht dieser Ausdruck“.** Heute behandeln Argumente, Empfänger, Schleifen, Ketten, `switch` und Vergleiche Auswahlen und Lambdas je für sich ([PB-001](#pb-001), [PB-002](#pb-002), [PB-003](#pb-003), [PB-004](#pb-004), [PB-010](#pb-010)).
- **Eingebaute Operationen, die Cres-Code rufen,** sollten ihre Operanden wie die Argumente eines Methodenaufrufs sperren ([PB-096](#pb-096), [PB-094](#pb-094), [PB-095](#pb-095), [PB-005](#pb-005)).
- **Welche Methode eine andere überschreibt oder eine Anforderung erfüllt,** sollte der Prüfer einmal bestimmen und festhalten. Heute suchen Prüfer, CGen, VmLower und Laufzeit jeweils selbst nach Name und Parameterzahl ([PB-052](#pb-052), [PB-053](#pb-053), [PB-058](#pb-058), [PB-059](#pb-059)).
- **CGen: Ob ein Operand vor dem nächsten Aufruf in eine Variable muss,** entscheidet an mehreren Stellen der erzeugte C-Text (Literal, Klammer, `?`). Sicherer ist die Entscheidung am Ausdruck selbst ([PB-114](#pb-114), [PB-115](#pb-115), [PB-116](#pb-116), [PB-117](#pb-117), [PB-006](#pb-006)).
- **VmLower: Zellen und Bindungen** (`ref`, `case`, erfasste Variablen) sollten an einer Stelle angelegt und aufgelöst werden ([PB-145](#pb-145), [PB-146](#pb-146), [PB-147](#pb-147), [PB-150](#pb-150)). Für Argumente genügt eine Regel: Ein Register, das ein späteres Argument noch ändern kann, wird kopiert ([PB-148](#pb-148), [PB-149](#pb-149), [PB-158](#pb-158), [PB-159](#pb-159), [PB-160](#pb-160), [PB-156](#pb-156)).
- **Ausgewertete eigene Werte bis zur Übergabe als Zwischenwerte führen,** in allen drei Laufzeiten gleich ([PB-090](#pb-090), [PB-099](#pb-099), [PB-098](#pb-098), [PB-109](#pb-109)).
- **C-Laufzeit unter Windows:** Die Dateifunktionen prüfen `fclose` und `ferror` nicht und löschen vor dem Umbenennen. `MoveFileExW` mit Ersetzen und eine gemeinsame Funktion für „schreiben, prüfen, schließen“ decken [PB-207](#pb-207) bis [PB-211](#pb-211) ab.

**Tests, die diese Befunde gefunden hätten.** Die gezielten Programme haben weniger gefunden als erzeugte Reihen. Lohnend als feste Profile neben `combos.py` und den Fuzzern:

- Quelle × Senke × Typ: Ein Wert kommt aus einer von rund 50 Quellen, geht in eine von rund 40 Senken, danach ändert sich die Quelle. Verglichen werden die Umsetzungen und ASan ([PB-124](#pb-124), [PB-049](#pb-049), [PB-145](#pb-145), [PB-174](#pb-174), [PB-175](#pb-175)).
- Jede Stelle eines Ausdrucks, an der eine spätere Stelle Operand, Index, Ziel oder Funktionswert ändert ([PB-114](#pb-114), [PB-117](#pb-117), [PB-148](#pb-148), [PB-154](#pb-154), [PB-159](#pb-159)).
- Generischer Code mit jedem Typargument gegen denselben Code mit eingesetztem Typ ([PB-120](#pb-120), [PB-121](#pb-121), [PB-153](#pb-153), [PB-126](#pb-126)).
- Freigabe: Jedes Objekt meldet seinen Destruktor, dazu Exceptions, `break`, `return` und `finally` an zufälligen Stellen ([PB-091](#pb-091), [PB-093](#pb-093), [PB-090](#pb-090)).
- `combos.py` um Auswahlen, `switch`-Gegenstände und Lambda-Argumente, `mutate_checker` um A1 und A4 erweitern.

## 6. Geprüft, ohne Befund

Damit in der nächsten Prüfung nichts doppelt geschieht: Diese Bereiche waren unauffällig, abgesehen von den genannten Befunden. „Gleich“ heißt, dass `cresc`, `cresi` und nativ im Debug- und im Releasemodus dieselbe Ausgabe und denselben Exit-Code liefern.

**Zahlen und Text**

- Alle Operatoren, Vergleiche, Schiebungen und `cast` über alle Paare von Zahltypen mit Randwerten gegen ein Modell in Python: rund 590.000 Ergebnisse je Modus in `cresc`, `cresi` und nativ, dazu rund 100.000 Fälle nur für die Befehle von `cresi`. Abweichungen nur [PB-123](#pb-123), [PB-144](#pb-144), [PB-169](#pb-169), [PB-186](#pb-186) und [PB-189](#pb-189).
- Automatische Weitung an 46 Stellen, `++`, `--` und `op=` an 16 Arten von Orten: rund 90.000 Fälle.
- Alle Operationen von `string` und `StringView` gegen Python, strenges UTF-8, Eigenschaften und Groß- und Kleinschreibung über alle Codepunkte, alle Formatangaben.

**Prüfer und Sprache**

- Rund 1.200 Beispiele zu jeder Produktion von `Cres.g4`, 15.000 erzeugte Sätze und 45.000 Veränderungen: Beide Parser stimmen überein, mit ANTLR bis auf [PB-284](#pb-284), [PB-279](#pb-279), [PB-286](#pb-286) und [PB-280](#pb-280).
- 57 Typen × rund 70 Verwendungen (Deklaration, Feld, Element, Argument, Lambda, Kette, Kopie, Verschieben): Beide Prüfer urteilen gleich, Ausgabe in allen Läufen gleich.
- Flussanalyse: rund 4.000 erzeugte Methoden mit `if`, Schleifen, `try`, `switch`, Verschieben und Verengen; nur die Befunde in A4.
- Kontrollfluss, unterdrückte Exceptions, Auswahl unter Überladungen, sichere Aufrufe, Vorrang und Auswertungsreihenfolge: rund 1.900 zufällige Ausdrücke gegen Python, rund 9.500 mit Nebenwirkungen gegen `cresc`.

**Lebensdauer**

- Freigabe eigener Objekte: 25 Quellen × 54 Senken × 8 Wege aus dem Block (rund 10.300 Fälle), rund 3.200 Zufallsprogramme mit Protokoll aller Destruktoren, davon rund 1.100 mit ASan.
- Erfassen in Lambdas: 18 Typen × 20 Formen × Lesen und Ändern; 15 Typen × 23 Arten von Variablen.
- Sperren hinter `shared`, `switch`-Leihe nach F-24 (370 Programme), Sperren nach jedem Ausgang aus Schleife, `switch` und `try`.
- Tiefe Strukturen: 600.000 Ebenen über Vektoren, Tupel, Enum-Daten und Funktionswerte; Speicherbedarf über 200.000 Durchläufe gleich (Ausnahmen [PB-168](#pb-168) und [PB-167](#pb-167)).

**Bibliothek**

- `Map`, `Set`, `SortedMap`, `SortedSet`, `Deque`, `PriorityQueue` gegen Modelle (12.000 Schritte je Reihe), Exceptions beim k-ten Aufruf jedes Rückrufs in 60 Operationen, alle Kettenstufen über 21 bis 34 Arten von Quellen.
- JSON (3.508 Dokumente), Base64, Hex, UTF-16, SHA-256 (6.680 Fälle), Kalender, ISO 8601 und `Duration` (5.880 Fälle), IP-Adressen (4.072 Fälle), Ströme (9.800 Fälle).
- Dateien über 4 GB, Prozesse mit Sonderzeichen in Argumenten, TCP, UDP und TLS samt halb geschlossenen Verbindungen und Zeitgrenzen.

**Threads und C**

- Kanäle, `Select`, `Mutex`, `RwLock`, `ThreadPool`, `Task`, Bereiche: Verklemmungen werden gemeldet, Lasttests ergeben genaue Summen, Abbruch an zufälligen Stellen in über 1.000 Läufen ohne weiteren Befund außer [PB-133](#pb-133) und [PB-104](#pb-104).
- C-Typen an ihren Grenzen, Texte mit Umlauten, NULL und U+0000, Handles, Rückrufe und Fehler darin.

**Linux** (WSL, Ubuntu 24.04, gcc 13.3, nur native Programme)

- 178 Programme zur Laufzeit und 280 zur Ein- und Ausgabe mit ASan, UBSan und LeakSanitizer oder ThreadSanitizer: Meldungen nur zu genannten Befunden.

**Werkzeuge**

- Formatierer: rund 5.000 Dateien, der zweite Lauf ändert nichts, der Syntaxbaum bleibt gleich.
- Sprachserver: 2.254 zufällige Änderungen, inkrementelles und volles Ergebnis stimmen überein.
- Debugger: Haltepunkte, Bedingungen, rund 105 Ausdrücke, Threads und Exceptions.
- `run --bytecode` gegen den gewöhnlichen Weg: 640 Zufallsprogramme.
- Pakete, `cres.lock`, Verzeichnis im Netz samt Pfadausbruch, Bau-Cache.

**Spezifikation**

- Deutsche und englische Fassung aller 18 Dokumente nebeneinander gelesen; Überschriften, Tabellen, Codeblöcke, Regelnummern und Verweise zusätzlich maschinell verglichen.
- 443 Signaturen der Standardbibliothek gegen den Quelltext, alle Regelverweise der 1.697 Tests.
- `spec_check.py`: keine Meldung (470 Regeln, 258 Aussagen).

**Geprüft und bewusst nicht als Befund aufgenommen**

- Eine Methode einer Unterklasse mit dem Namen einer privaten oder nicht virtuellen Basismethode ist ein Fehler. So steht es in R-7.13.
- Alle Orte hinter demselben `shared`-Verweis überlappen sich für den Prüfer, auch verschiedene Felder.
- MSVC braucht für sehr lange Ausdrücke und Funktionen Minuten (400 Summanden 56 s, 600 verkettete Texte 68 s). Der erzeugte Code ist richtig.

## 7. Nicht geprüft

- macOS und ARM64; `cresc` und `cresi` unter Linux (Aussagen dazu stammen aus dem Quelltext).
- Nativer Bau mit `clang` nur für einzelne Funktionen.
- Mehr als 300 gleichzeitige Threads, echter Speichermangel, Folgen mit mehr als 2³¹ Elementen (außer [PB-132](#pb-132)).
- `publish` mit symbolischen Verknüpfungen und Weiterleitungen auf fremde Rechner, der Zertifikatsspeicher des Systems, fremde Rechnernamen.
- Die VS-Code-Erweiterung wurde nur gelesen, nicht bedient.
- Der Lean-Teil und die Bibliotheken `creslib.*` waren nicht Gegenstand. Von `creslib.regex`, `creslib.compress` und `creslib.http` liefen nur die vorhandenen Tests in `cresi`.

## 8. Vorgehen und Nachstellen

**Vorgehen.** Die Kapitel und der Quelltext der Prüfer, der Codeerzeugung, der Laufzeiten und der Werkzeuge wurden gelesen, in elf Teilgebiete aufgeteilt. Zu jedem Verdacht entstand ein kleines Programm, das durch beide Prüfer und durch `cresc`, `cresi` (auch mit `--check-invariants --check-access`) und nativ lief, jeweils mit und ohne `--release`, bei Speicherfragen auch mit ASan. Dazu kamen die erzeugten Reihen aus Abschnitt 6. Verworfene Verdachtsfälle stehen nicht hier. Alle Läufe benutzten eine Kopie der gebauten Werkzeuge außerhalb des Projektordners, unter Windows 11 mit MSVC (Visual Studio 18).

**Einzelne Datei.** Programm als `x.cres` speichern, dann im Projektordner:

```powershell
cres-compiler\build\crescc.exe diagnose x.cres
```

```powershell
cres-compiler\build\crescc.exe run x.cres
```

```powershell
cres-compiler\build\cresi.exe run --check-invariants --check-access x.cres
```

```powershell
cresc\target\release\cresc.exe run x.cres
```

Mit `--release` hinter `run` gilt der Releasemodus. `crescc diagnose` endet auch bei Fehlern mit Exit-Code 0. Vor dem Vergleich `cresc` neu bauen; ein altes Programm in `target` rechnet nach alten Regeln.

**Mit AddressSanitizer** (aus einer Eingabeaufforderung mit MSVC-Umgebung):

```powershell
$env:CRES_SANITIZE = "address"; cres-compiler\build\crescc.exe build --release -o x.exe x.cres; .\x.exe
```

**Projekt mit C-Quelle.** Wo nur `src/main.cres` und `native/demo.c` abgedruckt sind, gehört diese `cres.yaml` dazu:

```yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
native: true
nativeLibraries:
  - name: demo
    sources: [native/demo.c]
```

und an den Anfang von `native/demo.c`:

```c
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <windows.h>
```

**Gegenstellen in Python.** Wo ein zweiter Prozess nötig ist, steht er als Python-Programm beim Befund. Mit `python -u` starten, wenn seine Ausgabe weitergeleitet wird, sonst erscheint die Portnummer nicht.

**Wettläufe** ([PB-129](#pb-129), [PB-250](#pb-250), [PB-133](#pb-133), [PB-104](#pb-104), [PB-130](#pb-130), [PB-240](#pb-240) bis [PB-241](#pb-241), [PB-233](#pb-233)) zeigen sich nur in einem Teil der Läufe. Die Häufigkeit steht beim Befund; zum Nachstellen das Programm in einer Schleife starten.

## 9. Beim Beheben gefunden

Diese Befunde stammen nicht aus der Tiefenprüfung; die Zahlen in Abschnitt 2 enthalten sie nicht.

<a id="pb-423"></a>
#### PB-423 `replace`, `take`, `++` und `--` im Index eines Arguments oder einer Schleifenquelle prüfen die Sperre nicht

- **Stand 23.12.2026: behoben, eingecheckt als 64586c6.** Gefunden beim Beheben von A1; in d615ec2 genauso.
  - Methodenaufrufe und Schleifen sperrten die Wurzeln aller Argumente und Quellen vor dem Auswerten; der Merker, der im Argument die Prüfungen abschaltete, ist mit den frühen Sperren entfallen. Jetzt sperrt jedes Argument, sobald sein Wert feststeht, von links nach rechts (Kapitel 5, „Sperren für Bereiche“; §24m; Aussage R-5.17/n). Ruft ein Index etwas auf, bleibt das Objekt des Orts vor `[` lesend gesperrt. Geändert sind nur die drei Laufzeiten (`CGen.cres`, `cres_rt.h`; `Vm`, `VmExec`, `VmLower`, `ByteRuntime`; `cres-interp/src/lib.rs`), nicht die Prüfer.
  - Zwei Tests erwarteten den `BorrowError` der alten Reihenfolge und zeigen jetzt die neue: ch05 `l25`, `l26`.
  - Tests: ch05 `l150` bis `l157`; `combos.py --locks` mit einer zweiten Hälfte `lw/…` (1.712 Fälle: 22 Verwendungen, 10 Operationen im Index, 8 Halter); Fehlerkatalog `both-argument-index-unchecked`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei Umsetzungen gleich); Zugriff nach der Freigabe
- Regel/Stelle: V-2, Kapitel 5 „Sperren für Pfade durch `shared`-Verweise“ (wer an einen Ort hinter einem `shared`-Verweis schreibt, verlangt ein freies Objekt). Ursache: Ist die Wurzel eines Arguments oder einer Schleifenquelle schon für den Aufruf gesperrt, prüft beim Auswerten dieses Arguments kein Zugriff mehr eine Sperre, auch nicht im Index und an einer anderen Wurzel (`f.binding` in `CGen.checkPlace`, `binding` in `check_place` von `cres-interp/src/lib.rs`, ebenso `VmLower`). Eingebaute Vektormethoden (`k.v.remove(0)`) und `mut`-Argumente prüfen dort richtig.
- Programm:
```
class P { public: string s; constructor(string s) { this.s = s; } destructor() { print("~" + s); } }
class K { public: P p = new P("k" + 1.toString()); }
class H { public: P[] vs = [new P("h" + 1.toString())]; }
class U { public:
    static void show(P p) { print("show " + p.s); }
    static i64 zero(own P p) { return 0; }
    static void f(P held, shared K k, shared H h) {
        U::show(h.vs[U::zero(replace(mut k.p, new P("neu")))]);
        print("held " + held.s);
    }
}
i32 main(string[] args) { shared K k = new K(); shared H h = new H(); U::f(k.p, k, h); return 0; }
```
- Erwartet: `BorrowError: The shared object is locked for reading`, wie bei `i64 z = U::zero(replace(mut k.p, new P("neu")));` als eigener Anweisung.
- Beobachtet: `~k1`, `show h1`, danach cresc `InternalError: Arithmetik auf diesen Werten`, `cresi --check-access` „read of a field of a freed object“, nativ Absturz (debug und release), AddressSanitizer `heap-use-after-free`.
- Weitere Formen, gleiches Bild: `take(mut k.q)` statt `replace`, die Schleifenquelle `for (P x : h.vs[U::zero(replace(mut k.p, …))..1])`; mit `k.n++` ändert sich still ein lesend gesperrtes Objekt.
- Vorschlag: Nur für die eigene Wurzel des Arguments die Prüfung auslassen (`U::show(h.vs[h.n++])` bleibt damit erlaubt), für jede andere prüfen. Danach die Form in `combos.py --locks` aufnehmen.

<a id="pb-424"></a>
#### PB-424 Ein weiterer Pfad mit eigener Wurzel im Index eines Arguments oder einer Schleifenquelle ist nicht gesperrt

- **Stand 23.12.2026: behoben, eingecheckt als 9cb3353.** Jede Wurzel sperrt für sich (`hold_roots` in `cres-interp/src/lib.rs`, `beginLock` in `CGen.cres`, ebenso `VmLower.cres`). Aussage R-5.17/m. Tests: ch05 `l138` bis `l142`.
- Schwere: **schwer** · Betrifft: alle
- Art: Implementierungsfehler (alle drei Umsetzungen gleich); Zugriff nach der Freigabe
- Regel/Stelle: V-2, Kapitel 5 „Sperren für Pfade durch `shared`-Verweise“. Gleiche Ursache wie PB-423: War die Wurzel des Arguments gesperrt, sperrte kein Pfad darin mehr.
- Programm (Ausschnitt, ganz in `l138`): `U::show(h.vs[k.ix[U::index(k)..2][0]]);` mit zwei geteilten Objekten `h` und `k`; `U::index` ersetzt den Vektor `k.ix`, aus dem der Bereich gerade gebildet wird.
- Erwartet: `BorrowError`, wie bei `i64 z = k.ix[U::index(k)..2][0];`.
- Beobachtet: alle Umsetzungen `IndexError: Range 0..2 is outside 0..0`, weil der Bereich aus dem schon freigegebenen Vektor gebildet wird; AddressSanitizer `heap-use-after-free` in `rt_slice`. Ebenso mit `mut` vor dem Argument (`l139`) und in den Grenzen einer Schleifenquelle (`l142`).

<a id="pb-425"></a>
#### PB-425 Eine Borrow-Methode darf einen Borrow hinter einem `shared`-Verweis zurückgeben

- **Stand 23.12.2026: behoben mit [PB-012](#pb-012), eingecheckt als 7ee07de.** Gefunden beim Vorbereiten von PB-012; in 9cb3353 genauso. Beide Prüfer lehnen jeden Borrow hinter einem `shared`-Verweis ab (R-5.23 mit V-2, Aussage R-5.23/i), auch über eine Variable, eine Schleife oder einen Aufruf. Tests: ch05 `n347` bis `n352` und `n362`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Implementierungsfehler (beide Prüfer gleich); Zugriff nach der Freigabe
- Regel/Stelle: R-5.23 mit V-2 (das Objekt hinter einem `shared`-Feld gehört nicht zu `this`); `returnStmt` in `Checker.cres`, `return_stmt` in `body.rs`. Abgelehnt wird nur `return this.h;` mit einem `shared`-Feld `h`.
- Programm:
```
class P { public: string s; constructor(string s) { this.s = s; } }
class K { public: P p = new P("k" + 1.toString()); void set(i64 i) mut { p = new P("k" + i.toString()); } }
class A { public: shared K h; constructor(shared K h) { this.h = h; } ref P behind() { return this.h.p; } }
i32 main(string[] args) {
    shared K k = new K();
    A a = new A(k);
    ref P x = a.behind();
    k.set(2);
    print(x.s);
    return 0;
}
```
- Erwartet: `return this.h.p;` abgelehnt (R-5.23, V-2).
- Beobachtet: angenommen; `x.s` liest danach ein freigegebenes Objekt (`cresi` mit Zugriffsprüfung und AddressSanitizer melden es). Ebenso `return h.p;`, `return hs[0].p;` und `ref K f() { return h; }`.

<a id="pb-426"></a>
#### PB-426 Ein `own`-Lambda im Rumpf eines gewöhnlichen Lambdas nimmt eine Variable der Methode mit: Beim zweiten Aufruf ist sie leer

- **Stand 24.12.2026: behoben, eingecheckt als 0dec68e9.** Erfasst ein `own`-Lambda im Rumpf eines anderen Lambdas eine Variable, die dieses nur erfasst, und müsste es sie verschieben, ist das jetzt derselbe Fehler wie ein direkter Move: R-10.7 im normalen Lambda, R-10.11 im `own`-Lambda, jeweils mit R-10.8. Kopierbare und geteilte Werte und Variablen des äußeren Lambdas bleiben erlaubt. Tests: Kapitel 10, `n53`, `n54`, Laufzeit `l12`.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Prüferfehler (beide); gefunden beim Beheben von A2, in 7ee07de genauso
- Regel/Stelle: R-10.7 (ein gewöhnliches Lambda leiht, was es erfasst; ein direktes Verschieben lehnen beide Prüfer ab: „A regular lambda borrows v and cannot move it“), R-10.8. Das `own`-Lambda erfasst per Wert und verschiebt `v` aus dem Rumpf des äußeren Lambdas, das beliebig oft laufen kann. Steht dasselbe in einer Schleife, melden beide Prüfer es richtig (R-5.3, R-10.8).
- Programm:
```
class T { public: static own R ap<R>(Func<i32, R> f) { discard f(1); return f(2); } }
i32 main(string[] args) {
    i32[] v = [1, 2, 3];
    var g = T::ap((i32 a) => own (i32 z) => v[0] + z);
    print(g(5).toString());
    return 0;
}
```
- Erwartet: Fehler R-10.7 (mit R-10.8) am inneren Lambda.
- Beobachtet: beide Prüfer nehmen an. cresc: `InternalError: v ist nicht verfügbar`, cresi: `InternalError: Variable ist nicht verfügbar`, nativ und mit AddressSanitizer: `InternalError: Index auf diesem Wert`, jeweils Exit-Code 2. Auch eine Verwendung von `v` nach dem Aufruf wird angenommen.
- Vorschlag: Beim Erfassen durch ein `own`-Lambda prüfen, ob die Variable zu einem äußeren gewöhnlichen Lambda gehört, wie bei `consume`.

<a id="pb-427"></a>
#### PB-427 Eine Stufe hebt die Verengung einer Variable auf, die eine frühere Stufe benutzt: gültige Kette abgelehnt, Meldung am Kettenanfang

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Die spät typisierte Hilfsvariable bekommt ihren Typ bei jedem Durchlauf der Schleife neu. Test l244.
- Schwere: **niedrig** · Betrifft: Prüfer
- Art: Prüferfehler (beide); gefunden beim Beheben von A2, in 7ee07de genauso
- Regel/Stelle: R-6.13, R-13.110. Die spät typisierte Hilfsvariable der Kette bekommt ihren Typ im ersten Durchlauf der Analyse, in dem `n` noch zu `i64` verengt ist; im zweiten ist `n` wieder `i64?`.
- Programm:
```
i32 main(string[] args) {
    i64[] xs = [1, 2, 3];
    i64? n = 5;
    var r = xs.seq().map((i64 x) => n).filter((i64? y) => { n = null; return true; }).toVector();
    print(r.length.toString());
    return 0;
}
```
- Erwartet: angenommen, oder eine Meldung am Lambda, die den Grund nennt.
- Beobachtet: beide Prüfer melden „[R-6.1, R-6.11] i64? is incompatible with i64“ an `xs`.
- Vorschlag: Den Typ der Hilfsvariable erst festlegen, wenn die Verengungen der Schleife feststehen.

<a id="pb-428"></a>
#### PB-428 `cresc` als Debug-Bau bricht bei einer Datei mit vielen Ketten ab

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Wie 170.
- Schwere: **niedrig** · Betrifft: cresc
- Art: Überlauf in der Umschreibung der Ketten; gefunden beim Beheben von A2, in 7ee07de genauso
- Regel/Stelle: `cresc/crates/cres-syntax/src/desugar.rs:3828` (ebenso 2621 und 3862): `SPAN_SYNTH * (self.synth % 0xFFFF + 1)` mit `SPAN_SYNTH = 1 << 20` passt nur bis zur Nummer 4.095 in `u32`.
- Programm: 79-mal die Zeile `s += xs.seq().map((i64 x) => x + 1).filter((i64 x) => x > 1).count();` in einer Methode.
- Erwartet: `cresc check` prüft das Programm.
- Beobachtet: Der Debug-Bau endet mit „attempt to multiply with overflow“; die CI und die Werkzeuge benutzen ihn. Der Release-Bau rechnet modulo 2³² weiter, und jeder 4.096. Knoten bekommt die Stelle des Quelltexts. Mit bis zu 800 Ketten stimmte dort die Ausgabe von `cresc run` mit der von `cresi` überein.
- Vorschlag: `% 0xFFF` statt `% 0xFFFF`. Danach kann in `combos.py` die kleinere Dateigröße für `--inferred` entfallen (`per_file`).

<a id="pb-429"></a>
#### PB-429 Kein Text sagt, welchen Elementtyp ein Array-Literal ohne Kontext hat

- **Stand 24.12.2026: behoben, eingecheckt als 5479f309.** R-4.32 legt fest, dass ohne Kontext das erste Element den Elementtyp bestimmt. Tests: Kapitel 4, Laufzeit `l62`, `n112`, `n113`.
- Schwere: **niedrig** · Betrifft: Regel
- Art: Lücke in der Spezifikation; gefunden beim Beheben von A2
- Regel/Stelle: R-4.32 („hat den Typ, den der Kontext verlangt“), R-8.10, R-4.48. Ohne Kontext nehmen beide Prüfer den Typ des ersten Elements und wandeln die übrigen in ihn um.
- Beobachtet, in beiden Prüfern gleich: `var a = [n, null];` mit `i64? n` und `[new A("a"), new B("b")]` mit `B : A` sind erlaubt; `[null, n]` (R-4.40), `[new B("b"), new A("a")]` (R-4.22), `[cast<i8>(1), 7000000000]` und `[1, 2.5]` (R-4.7) sind Fehler.
- Frage: So festschreiben, oder den gemeinsamen Typ aller Elemente nehmen wie bei `? :` (R-8.9)? Dann wären auch die letzten vier erlaubt, soweit es einen gemeinsamen Typ gibt. Empfehlung: festschreiben. Es ist einfach, der Programmierer sieht am ersten Element, was gilt, und kein Programm ändert sich.

<a id="pb-430"></a>
#### PB-430 Zu einem Fehler auf einer Seite von `b ? null : x` kommt eine zweite, irreführende Meldung

- **Stand 24.12.2026: behoben, eingecheckt als 5625756c.** Ist eine Seite von `?:` fehlerhaft, ist es auch die Auswahl; die zweite Meldung zu `null` entfällt. Tests n400, n157.
- Schwere: **niedrig** · Betrifft: Meldung
- Art: Folgefehler (beide); gefunden beim Beheben von A2, in 7ee07de genauso
- Regel/Stelle: R-8.9, R-4.40. Ist eine Seite der Auswahl fehlerhaft, bekommt die Auswahl den Typ `null` statt des Fehlertyps, und ohne Kontext meldet die Deklaration `null` noch einmal.
- Programm:
```
i32 main(string[] args) {
    bool b = args.length > 0;
    var q = b ? null : x;
    return 0;
}
```
- Erwartet: eine Meldung, R-8.16 an `x`.
- Beobachtet: beide Prüfer melden dazu „[R-4.40] null requires a nullable type from context“ am Anfang der Auswahl. Am meisten stört das bei Ketten: `first`, `last`, `find`, `min`, `max`, `minBy` und `maxBy` werden in eine solche Auswahl umgeschrieben. Bei `var r = v.seq().map((i64 x) => []).first();` steht die zweite Meldung deshalb am Anfang der Kette, wo gar kein `null` steht.
- Vorschlag: Ist eine Seite der Fehlertyp, ist es auch die Auswahl.

<a id="pb-431"></a>
#### PB-431 Ein Index hinter einer Auswahl darf die Variable ersetzen, an der der Pfad beginnt: Zugriff nach der Freigabe

- **Stand 24.12.2026: behoben, eingecheckt zusammen mit diesem Eintrag.** Beide Prüfer leihen beide Seiten einer Auswahl lesend, solange der Index dahinter ausgewertet wird (`indexType` in `Checker.cres`, `index_type` in `body.rs`): beim Lesen, als Ziel, mit `++`, als `mut`-Argument und bei `replace` und `take`. Die Meldung ist dieselbe wie bei einer Zuweisung (R-8.4, im Lambda R-10.7 mit R-8.4). Nicht geliehen ist ein `string` vor `[` und ein Pfad, der an der Variable selbst beginnt.
  - R-8.4 ergänzt (Kapitel 8 und Tabelle der Wurzeln in Kapitel 5), Aussagen R-8.4/n und /q.
  - Tests: ch08 `n367` bis `n380` und `l139`, ch05 `l165` (geteiltes Objekt, das ein anderer Halter ändert: `BorrowError` zur Laufzeit, wie vorher).
  - `combos.py --loans` hat dazu die Form `(g ?? h).f` und fünf Verwendungen mit einem Index (lesen, zuweisen, `++`, `mut`-Argument, `replace`), 774 Fälle mehr; davon nahm jeder Prüfer vorher 106 zu Unrecht an. `--locks` hat 104 Fälle mehr.
  - Abgelehnt werden jetzt auch `(c ? x : y).ns[x.redo()]`, `(c ? x : y).ns[x.k++]` und Änderungen an der nicht gewählten Seite, wie bei einer Zuweisung. Kein vorhandener Test, kein `combos.py`-Fall, der Compiler, die Standardbibliothek und die Bibliotheken bekommen keine neue Meldung.
- Schwere: **schwer** · Betrifft: Prüfer
- Art: Fehler in beiden Prüfern; Speicherfehler in allen Umsetzungen; gefunden am 24.12.2026 beim Ausarbeiten des Plans zu den Zuweisungszielen, Stand 0769920
- Regel/Stelle: R-8.4 („Beginnt das Ziel an … einer Auswahl …, bleibt [es] geliehen“) gilt dort nur für die rechte Seite einer Zuweisung; für den Index sagt der Text nichts. Ursache: `lendChoice` (`Checker.cres:2991`) wird nur aus `assign` gerufen (`:4574`), nicht aus `indexExpr` (`:5663`); ebenso `lend_choice` in `body.rs:1434` und `:2711`. Zur Laufzeit wird eine Auswahl nach dem Index nicht neu bestimmt, sondern behalten.
- Programm:
```
class X { public: i64[] ns; constructor(i64 a) { ns = [a, a + 1, a + 2]; } }
class H { public: static i64 zero(own X x) { return 1; } }
i32 main(string[] args) {
    X x = new X(10);
    X y = new X(20);
    bool c = args.length < 5;
    print($"{(c ? x : y).ns[H::zero(replace(mut x, new X(30)))]}");
    return 0;
}
```
- Erwartet: Ablehnung wie bei `(c ? x : y).ns[0] = H::zero(replace(mut x, new X(30)));` (R-8.4) und `f((c ? x : y).ns[0..H::zero(replace(mut x, new X(30)))])` (R-5.17).
- Beobachtet: beide Prüfer nehmen es an; cresc und cresi `InternalError: Index auf diesem Wert`, nativ Zugriffsverletzung.
- Weitere Formen, gleiches Bild: `H::eat(x)` als Index (verschiebt `x`), ein Lambda im Index, das `x` neu belegt, `(q ?? x).ns[…]`, geschachtelte Auswahl, als Ziel `(c ? x : y).ns[…] = 5` und mit `++`; `(c ? v : w)[H::zero(replace(mut v, [7]))]` meldet einen Index außerhalb von 0..0 statt eines Werts. Richtig sind ein Pfad, der an der Variable selbst beginnt, ein `string` vor `[`, Methodenaufrufe, Vergleiche und Schleifen auf einer Auswahl.
- Vorschlag: In `indexExpr` die Seiten der Auswahl lesend leihen, solange der Index ausgewertet wird. Mit dem Prototyp erprobt: Damit sind alle genannten Formen Fehler, und an 11.280 Urteilen von `combos.py`, allen Tests, dem Compiler und fünf Bibliotheken ändert sich nichts. Abgelehnt wird dann auch `(c ? x : y).ns[x.redo()]`, wenn `redo` nur `x.ns` ersetzt; heute läuft das, bei einer Zuweisung ist es schon jetzt ein Fehler.

### Beim Beheben der restlichen Befunde (24.12.2026)

Alle diese Fehler sind behoben, wo nichts anderes steht. Gefunden haben sie Nachbarformen der Befunde, die Tabellen und Zufallsprogramme der Werkzeuge und die Durchsicht beim Zusammenführen.

**Prüfer**

- **Normales Lambda an einem Parameter, der es behält (R-10.16); schwer, beide Prüfer.** `b.setHandler(() => w[1])` mit `own Func<i64> f` wurde angenommen. Der spätere Aufruf las eine Variable, die es nicht mehr gab (`cresc`: interner Fehler, nativ: freigegebener Speicher). Dasselbe an Konstruktoren, `push`, Parametern mit `shared` und Funktionswerten. Gefunden mit `combos.py --inferred`. Tests: Kapitel 10 `n57` bis `n63`, Laufzeit `l21`.
- **Besitzform beim Überschreiben (R-7.13, R-7.20); schwer, beide Prüfer.** `override void f(shared A x)` über `virtual void f(A x)` wurde angenommen, ebenso bei Anforderungen eines Mixins. Ein Aufruf über die Basisklasse machte aus einem geliehenen Objekt einen Halter; nativ las das Programm danach freigegebenen Speicher. Tests: Kapitel 7 `n155`, `n156`.
- **`for (shared K x : ks)` über eigene Elemente (R-5.3, V-9, R-8.23); schwer, beide Prüfer.** Wer `x` im Rumpf behielt, teilte ein Objekt, das dem Vektor gehörte. Ebenso Teile einer Zerlegung, `shared T x` über `T[]` in generischem Code, ein eigenes `Iterable` und Parameter von Lambdas in Ketten. Tests: Kapitel 8 `n392` bis `n395`, Laufzeit `l171`; Kapitel 13 `n140`, `n141`.
- **Eigene Fassung einer Mixin-Methode mit Rumpf (R-7.21); schwer, beide Prüfer.** Sie durfte einen anderen Rückgabetyp haben als das Mixin; ein Aufruf über den Mixin-Typ bekam dann einen Wert des falschen Typs. Auch Formen, Sichtbarkeit und `nodiscard` prüfte dort niemand. Jetzt ist es dieselbe Prüfung wie bei geerbten Methoden. Tests: Kapitel 7 `n107` bis `n110`, `n157` bis `n159`; Kapitel 8 `n396`, `n398`, `n399`.
- **Mehrere Importe eines generischen Mixins (R-7.20 bis R-7.22); mittel, beide Prüfer.** Es lief immer die Fassung des ersten Imports; ein zweiter Import machte eine Überschreibung der Basisklasse rückgängig; eine Mixin-Methode neben einer geerbten gleichen Namens wurde still bevorzugt. Tests: Kapitel 7 `n106`, Laufzeit `l31`, `l32`.
- **Durch Typargumente gleiche Methoden (R-7.17); mittel, beide Prüfer.** In `class A<K> { string f(K x); string f(i64 x); }` nahmen beide Prüfer mit `K = i64` still die zuerst deklarierte. Gefunden mit `variants.py order`. Tests: Kapitel 7 `n120`, Laufzeit `l41`.
- **Auflösung und Ableitung (R-4.24, R-7.17, R-7.28); mittel, beide Prüfer.** Die Ableitung von Typargumenten hing von der Reihenfolge der Importe ab; ein Lambda trug seine Parametertypen nicht bei; im Rumpf einer generischen Klasse nahm ein Parameter vom Typ `T` in der Rangfolge jeden Typ an; `f([1, 3000000000])` wählte `f(i32[])`; `a == 7` bei `Equatable<i8>` wurde abgelehnt. Tests: Kapitel 7 `n92`, Laufzeit `l35`, `l39`, `l40`.
- **`own T` mit `T = shared Foo` (R-7.13); mittel, beide Prüfer.** Eine Methode mit `own T x` ließ sich dann nicht überschreiben und nicht erfüllen, oder ein Aufruf über das Mixin erreichte still dessen Rumpf. Test: Kapitel 7, Laufzeit `l53`.
- **Strengere Schranken an der überschreibenden Methode (R-7.13, R-7.20, R-16.14); mittel, beide Prüfer.** Sie wurden nicht gemeldet. Test: Kapitel 16 `n35`.
- **Klasse, die von `Map<i64, V>` ableitet; mittel, beide Prüfer.** Sie ließ sich nicht mit `for` durchlaufen.
- **`weak` vor einem Enum, das weiter unten steht (R-4.41); mittel, `cresc`.** Fälschlich abgelehnt. Tests: Kapitel 4 `a11`, `n111`.
- **Wert einer statischen Konstante (R-7.3); redaktionell.** Die Regel sagte nicht, welche Ausdrücke darin stehen dürfen; die Prüfer waren sich einig. Tests: Kapitel 7 `n162`, `n163`, Laufzeit `l54`.

**Laufzeiten**

- **Argumente eines Aufrufs von C, der nicht mehr beginnt (R-9.11, R-16.6); mittel, `cresi` und `cresc`.** Endete das Programm wegen eines Programmfehlers in einem anderen Thread gerade vor dem Aufruf, wurden die `own`-Argumente nicht freigegeben. Gefunden beim Zusammenführen.
- **`cresi` überschrieb den Puffer der Argumente, wenn beim Aufruf ein Destruktor lief; schwer, `cresi`.** Test: Kapitel 5, Laufzeit `l170`.
- **`mut` und zweite Namen (R-5.9, R-8.16); mittel, `cresi`.** `mut` an eine Methode hinter einem Typ-Parameter wirkte nicht am Ort; ein Lambda schrieb eine erfasste `case`-Bindung und einen zweiten Namen (`ref mut`) nicht zurück; `ref mut T r = mut s` mit `shared T` band eine Kopie. Tests: Kapitel 5, Laufzeit `l171`, `l172`; Kapitel 10, Laufzeit `l13`.
- **Tupelziele und Werte, die in Registern liegen; schwer, nativ.** Nach `(this.a, x) = …` las der Code den alten Wert des Felds aus einer Variable, ebenso eine Schleife ohne Aufrufe, die ihre Felder nur über Tupelziele schrieb. Tests: Kapitel 5, Laufzeit `l145`; Kapitel 8, Laufzeit `l177`.
- **`replace` an einer Variable, deren Objekt gesperrt ist (V-1); mittel, nativ und `cresi`.** `replace(mut b, …)` warf einen falschen `BorrowError`. Test: Kapitel 5, Laufzeit `l174`.
- **`mut shared i64` und `mut shared string`; mittel, `cresc` und nativ.** Der Endwert ging verloren. Test: Kapitel 5, Laufzeit `l168`.
- **`n?.g(x)` mit einem Feld vom Funktionstyp (R-6.16); mittel, alle.** Bei `null` entstand ein interner Fehler, `cresi` und nativ werteten vorher die Argumente aus. Test: Kapitel 6, Laufzeit `l09`.
- **`print` und Ströme unter Linux und macOS; mittel, nativ und `cresi`.** Texte, die zwei Threads zugleich an denselben Prozess schrieben, gerieten ineinander. Ein Programm ohne Standardausgabe schrieb mit `print` in die erste Datei, die es öffnete. Test: Kapitel 13, Laufzeit `l260`.
- **`Dir::removeAll("verweis/")` leerte das Ziel des Verweises; schwer, Linux.** Ebenso ersetzte `File::moveFile("neu", "datei/")` unter Windows die Datei; beides wie die Befunde zu Dateien behoben.
- **Rechte von Dateien aus `SaveFile` (R-13.19); mittel, Linux und macOS.** Nativ verlor eine vorhandene Datei bei `commit()` ihre Rechte; eine neue bekam in allen drei Umsetzungen `0600` statt der üblichen. Test: Kapitel 13, Laufzeit `l232`.
- **Freigabefunktion eines Handles (R-15.10, R-15.27, V-15.6); mittel, nativ.** Der erzeugte Code rief sie, ohne vorher die Ausgaben zu leeren, und beendete das Programm, wenn C darin einen Rückruf rief oder freigab. Tests: Kapitel 15, Laufzeit `l62`, `l63`.
- **Gescheitertes `copy` eines Vektors (R-9.11); mittel, `cresi` und nativ.** Die schon fertigen Kopien endeten von vorn statt in umgekehrter Reihenfolge. Tests: Kapitel 7, Laufzeit `l48`, `l59`.
- **Viele wartende Threads; niedrig, `cresc`.** Jede Abgabe der Sperre weckte alle Wartenden; 300 Threads brauchten 28 Sekunden statt 0,7. Test: Kapitel 16, Laufzeit `l88`.
- **Was eine Methode einem `mut`-Parameter zuweist (R-5.9, R-8.19); schwer, nativ unter Windows.** Nach `static void set(mut i64? x) { x = null; }` und `U::set(mut y)` las der Aufrufer im Releasemodus, vereinzelt auch im Debugmodus, den alten Wert von `y`. Die Adresse der Variablen ging als Zahl durch ein SSE-Register; der Optimierer von MSVC sah deshalb nicht, dass sie die Methode verlässt. Gefunden mit `combos.py --operands`. Test: Kapitel 5, Laufzeit `l198`.
- **Text in einem Element eines Tupels als `mut`-Argument (R-8.19); niedrig, nativ.** Der neue Text ersetzte den alten, ohne ihn freizugeben: ein Leck je Aufruf, seit M54. Gefunden mit LeakSanitizer unter Linux. Tests: Kapitel 8, Laufzeit `l160`, `l162`.
- **Erster Vergleich zweier Zahltypen in zwei Threads zugleich (R-4.12); mittel, nativ.** Die Tabelle der gemeinsamen Zahltypen entstand beim ersten Gebrauch und ohne Sperre. Ein zweiter Thread konnte sie lesen, bevor sie gefüllt war. Gefunden mit ThreadSanitizer. Test: Kapitel 16, Laufzeit `l69`.
- **Zwischenwerte in den Zielen einer Tupelzuweisung (R-9.11); niedrig, `cresi`.** Scheiterte ein Ziel, endeten sie nach den Teilen ohne Ziel statt davor. Gefunden mit `combos.py --aborts`. Test: Kapitel 9, Laufzeit `l50`.
- **`shared T` als `T` verliehen, generischer Code (R-5.7, R-8.23, V-1); schwer, nativ und `cresc`.** Das Objekt war nicht gesperrt: nativ bei `ref mut T r = mut v[0]`, `f(mut v[0])`, `for (mut T x : mut v)` und Schleifen über eine eigene Klasse mit `Iterable`, in `cresc` bei jeder Schleife, dazu überall, wenn das Typargument selbst `shared` ist. Gefunden mit `fuzz_mut.py` und danach mit einer Tabelle, die jetzt zu `combos.py --shared` gehört. Tests: Kapitel 5, Laufzeit `l199` bis `l203`; Kapitel 8, Laufzeit `l186`, `l187`, `l190`.
- **Dasselbe mit einem Tupel wie `(Box, i64)` für `T` (R-4.53, R-8.19); schwer, nativ und `cresc`.** Nativ stürzte das Programm ab, in `cresc` ging der Schreibzugriff verloren. Test: Kapitel 8, Laufzeit `l188`.
- **`for (mut Shape x : mut v)` über geteilte Enum-Werte (R-8.23); mittel, `cresi`.** Schon das Lesen von `x` warf einen falschen `BorrowError`, in `cresc` fehlte die Sperre. Test: Kapitel 8, Laufzeit `l189`.
- **`for` über mehr als 2³¹ Elemente (R-8.23); niedrig, nativ.** Der Zähler der Schleife hatte 32 Bit, und `for (mut T x : mut v[a..b])` hinter dieser Grenze lief gar nicht. Gefunden bei der Tempomessung. Kein Konformitätstest, weil er 2,2 GB Speicher braucht.

**Werkzeuge**

- **Debugger (T-5.4, T-5.6); mittel.** Ein Vektor hatte den Typ seines ersten Elements: `shapes[1].area()` rief die Methode der falschen Klasse. Hilfsvariablen umgeschriebener Ketten standen in der Liste der Variablen.
- **Sprachserver (T-2.10, T-2.12); mittel.** Nach einer Eingabe an anderer Stelle galten alte Urteile über eine statische Konstante weiter. Verweise und Umbenennen von `toString` trafen Stellen in `$"{x}"`, an denen der Name nicht steht.
- **TLS-Client (R-13.82); mittel, Windows, alle drei Umsetzungen.** Fragte ein Server nach einem Client-Zertifikat, auch nur freiwillig, scheiterte der Handshake (`SEC_I_INCOMPLETE_CREDENTIALS`). Der Client antwortet jetzt, dass er keines hat. Geprüft in `check.py native` gegen OpenSSL mit TLS 1.2 und 1.3.
- **TLS 1.3 im Server (R-13.82); mittel, `cresc` unter Linux.** Der Server lehnte einen Client ab, der auf TLS 1.3 besteht: `native-tls` schaltet es mit OpenSSL für Server ab. `cresc` nutzt OpenSSL jetzt direkt. Gefunden in der CI mit `check.py cli` am 25.12.2026.
- **Umbenennen (T-2.14); niedrig.** Seit der Server den Grund einer Ablehnung nennt, brauchte er doppelt so lange. Gefunden in der CI mit `lsp-fuzz` am 25.12.2026; jetzt prüft er nur noch dann zweimal, wenn seit dem Öffnen etwas geändert wurde.
- **Pfade in Meldungen; niedrig, `cresc`.** Hinter einem Verweis oder einem kurzen Namen von Windows standen sie mit vollem Pfad statt mit dem im Projekt. Gefunden in der CI mit `check.py cli` am 25.12.2026.
- **`crescc publish` (R-11.29); niedrig, Linux und macOS.** Bei einer Quelldatei mit `\` im Namen nannte die Meldung das falsche Paket statt des unzulässigen Namens.
- **Fehlererholung des Parsers (T-2.9); niedrig.** Bei einem Klammerfehler in geschachtelten `try`-Blöcken verdoppelte jede Ebene die Zeit; bei 20 Ebenen stand der Sprachserver mehr als sechs Sekunden. Gefunden mit `fuzz_mut.py`. Geprüft in `check.py lsp`.
- **Meldungen.** Stand ein Aufruf in einem anderen, nannte die Meldung über eine verschobene Variable manchmal zusätzlich R-5.10, je nach Prüfer.

**Kleineres, offen:**

- Bibliothek `cres_sql` (Stand 0ad83ee): `cres.yaml` nennt unter `nativeLibraries` die Brücke `cressql_postgres` nicht, die `Postgres.cres` braucht. Alle vier Tests scheitern deshalb mit jedem Compiler.
- Bibliothek `cres_gui`: Der Test `t08_styles` endet mit Exit-Code 1, mit d615ec2 genauso.
- Steht eine Kette mitten in einem Ausdruck und verschiebt ihre Quelle eine Variable (`print(S::mk(q).seq().count().toString());`), melden beide Prüfer R-10.7. Am Anfang einer Anweisung ist dasselbe erlaubt. Die Ursache ist das Lambda, in das die Umschreibung die Kette dort setzt.
- `shared T` mit `T = shared Box` ist für beide Prüfer der Typ `shared shared Box`, nicht `shared Box`. Einzelne Werte passen trotzdem, Vektoren und Funktionstypen nicht: `ref shared Box[] r = c.all();` ist mit `ref shared T[] all()` in `C<shared Box>` ein Fehler (R-4.31). Ebenso ist `shared T` mit `T = Box?` ein anderer Typ als `shared Box?`. Die Spezifikation sagt dazu nichts.
- Ist ein geteilter Vektor schreibend gesperrt, prüfen `q[0]` und `q.contains(5)` das nicht, `q.length`, `q.push(1)` und eine Schleife über `q` schon (V-1). Das ist in allen drei Umsetzungen so, auch schon vorher. Freigegebenen Speicher liest dabei niemand; der Leser sieht aber einen Zustand, den der schreibende Borrow für sich allein haben sollte.
- Geschachtelte Schleifen, von denen jede ihre eigene Verengung aufhebt, verdoppeln die Prüfzeit weiter je Ebene (siehe [PB-082](#pb-082)). In den vorhandenen Programmen kommt es nicht vor.

**Kleineres, erledigt am 24.12.2026:**

- Der Eintrag im Fehlerkatalog, den V-14.11 noch verlangte, gehört zu [PB-143](#pb-143) (hier stand zuerst PB-207): Die Ausgabe blieb richtig, nur die Laufzeit verdoppelte sich je Operand. `fuzz_lang.py` erzeugt jetzt lange Operandenketten, und der Eintrag steht im Katalog.
- `crescc fmt` nannte bei einem Lesefehler den Pfad zweimal.
- In der CI war im Teil `variants-cresc` die Variante `order` von ch04 `a10_weak_type_parameter` rot (R-4.41). ch13 `l187_read_timeout_per_wait` war unter `windows-2025` nur einmal gescheitert.
- `mutants-asan`, `faults`, `codegen-mutants` und `checker-mutants` stießen nachts an die Zeitgrenze von 40 Minuten; die Teile sind aufgeteilt.
- `cresc test` über alle Tests brauchte rund 10 GB Arbeitsspeicher, etwa 6 MB je Test. Jetzt gibt `cresc` jedes Programm nach seinem Lauf frei.
