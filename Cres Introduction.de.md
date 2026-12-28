# Cres Einleitung (Kapitel 1)

[English](Cres%20Introduction.md)

Dieses Dokument ist Kapitel 1 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es beschreibt, wofür Cres gedacht ist, wie die Spezifikation aufgebaut ist, welche Begriffe sie verwendet und was Konformität bedeutet.

## 1. Was Cres ist

Cres ist eine objektorientierte, statisch typisierte Sprache mit einer Syntax nahe an C, C++, Java und C#, aber einfacher. Sie verfolgt drei Ziele:

1. **Bestimmte Fehlerklassen sind formal ausgeschlossen.** Ein übersetztes Programm greift nie auf freigegebenen Speicher zu, gibt nichts doppelt frei, dereferenziert nie `null`, liest keine uninitialisierten Werte und verwendet keine ungültigen Iteratoren. Möglich macht das ein Besitzmodell mit `own`, `shared`, `weak` und Borrows, das ohne Lifetime-Annotationen auskommt (Kapitel 5), und Typverengung für nullbare Werte (Kapitel 6). Was sich nicht zur Übersetzungszeit prüfen lässt (Index, Überlauf im Debugmodus, Konflikte bei `shared`-Objekten), endet kontrolliert als Programmfehler (Kapitel 9).
2. **Kurze Entwicklungszyklen und schnelle Programme.** Ein Interpreter führt Programme ohne Übersetzung nach C aus, der Compiler übersetzt sie nativ. Beides geht im Debugmodus, der mehr Fehler zur Laufzeit meldet, und im Releasemodus. Beide Modi zeigen dasselbe beobachtbare Verhalten bis auf eine kleine, festgelegte Liste von Unterschieden (Kapitel 12).
3. **Wenig Überraschungen.** Es gibt kein undefiniertes Verhalten, keine Makros, keine Headerdateien, keine implizite Kopie von Objekten und keine impliziten Umwandlungen, die Werte verändern.

## 2. Aufbau der Spezifikation

| Kap. | Thema | Dokument |
|---|---|---|
| 1 | Einleitung | „Cres Einleitung“ (dieses Dokument) |
| 2 | Lexikalische Struktur | „Cres Spezifikationsgerüst“, Abschnitt 2 |
| 3 | Grammatik | „Cres Spezifikationsgerüst“, Abschnitt 3, und `cres-grammar/Cres.g4` (normativ) |
| 4 | Typen | „Cres Typen“ |
| 5 | Ownership und Borrowing | „Cres Ownership-Kernkalkül“ |
| 6 | Null-Sicherheit | „Cres Null-Sicherheit“ |
| 7 | Klassen, Mixins, Typ-Parameter | „Cres Klassen und Generics“ |
| 8 | Anweisungen und Ausdrücke | „Cres Anweisungen und Ausdrücke“ |
| 9 | Exceptions | „Cres Exceptions“ |
| 10 | Lambdas | „Cres Lambdas“ |
| 11 | Pakete und Projekte | „Cres Pakete und Projekte“ |
| 12 | Ausführungsmodell | „Cres Ausführungsmodell“ |
| 13 | Standardbibliothek | „Cres Standardbibliothek“ |
| 14 | Konformitätstests | „Cres Konformitätstests“ |
| 15 | C-Anbindung | „Cres C-Anbindung“ |
| 16 | Threads | „Cres Threads“ |

Die Entscheidungen, auf denen die Kapitel beruhen, stehen mit Datum und Status im Dokument „Cres Designentscheidungen“. Kapitel 5 ist zusätzlich als ausführbares Modell in `fr-model/` umgesetzt. Die Werkzeuge (Formatierer, Sprachserver, Interpreter, Debugger) beschreibt das Dokument „Cres Werkzeuge“ mit den Regeln `T-x.y`; der „Cres Aussagenkatalog“ zerlegt einige lange Regeln in einzelne prüfbare Aussagen.

## 3. Konventionen

**R-1.1 (Normativ und informativ).** Normativ sind die nummerierten Regeln `R-x.y`, die Grammatik `Cres.g4`, die Kapitel 2 und 3 (Abschnitte 2 und 3 des Spezifikationsgerüsts) und die Tabellen, auf die eine Regel verweist. Beispiele, Begründungen, Überblickstabellen und Anmerkungen sind informativ. Die Spezifikation gibt es auf Deutsch und auf Englisch, beide Fassungen sagen dasselbe. Weichen sie voneinander ab, ist das ein Fehler der Spezifikation; bis er behoben ist, gilt die deutsche Fassung.

**R-1.2 (Regelnummern).** Jede normative Regel trägt eine Nummer `R-<Kapitel>.<laufende Nummer>`. Nummern werden nicht neu vergeben; entfällt eine Regel, bleibt ihre Nummer frei.

**R-1.3 (Notation).** Syntax steht in ANTLR4-Notation (`:` Definition, `|` Alternative, `?` optional, `*` beliebig oft, `+` mindestens einmal, `'…'` Terminal). Kapitel 5 verwendet zusätzlich Inferenzregeln: Über dem Strich stehen die Voraussetzungen, darunter die Folgerung.

## 4. Begriffe

| Begriff | Bedeutung |
|---|---|
| Programm | Ein Projekt vom Typ `executable` mit allen Bibliotheken, die es verwendet |
| Projekt | Ein Verzeichnis mit `cres.yaml` und Quellordnern (Kapitel 11) |
| Bibliothek | Ein Projekt vom Typ `library`; seine exportierten Typen sind in anderen Projekten nutzbar |
| Paket | Eine Gruppe von Typen, deren Name dem Verzeichnis im Quellordner entspricht |
| Implementierung | Ein Werkzeug, das Cres-Programme prüft und im Debug- und/oder Releasemodus ausführt |
| Debugmodus, Releasemodus | Die beiden Ausführungsarten (Kapitel 12) |
| Fehler | Ein Verstoß gegen eine Regel, den die Implementierung vor der Ausführung meldet; das Programm wird nicht übersetzt |
| Warnung | Eine Meldung, die die Spezifikation verlangt, die aber die Übersetzung nicht verhindert (Kapitel 8, R-8.1) |
| Exception | Ein zur Laufzeit geworfenes, fangbares Objekt (Kapitel 9) |
| Programmfehler | Eine zur Laufzeit erkannte Verletzung (Index, Überlauf im Debug, `fail` …), die nicht gefangen werden kann und das Programm nach dem Aufräumen beendet (Kapitel 9) |
| Besitz, Borrow, Loan | Wer ein Objekt freigibt, wer es vorübergehend nutzt und welche Zugriffe dabei gesperrt sind (Kapitel 5) |
| beobachtbares Verhalten | Ausgaben, geschriebene Dateien, gelesene Eingabe, Exit-Code und ob das Programm endet (Kapitel 12, R-12.4) |

## 5. Konformität

**R-1.4 (Konformes Programm).** Ein Programm ist konform, wenn es gegen keine Regel der Spezifikation verstößt. Für ein konformes Programm legt die Spezifikation das beobachtbare Verhalten fest, bis auf die zulässigen Unterschiede zwischen den Modi (R-12.5); mit mehreren Threads können mehrere Verhalten erlaubt sein (R-12.6; präzisiert am 28.12.2026).

**R-1.5 (Konforme Implementierung).** Eine Implementierung ist konform, wenn sie
- jedes konforme Programm übersetzt und mit dem festgelegten Verhalten ausführt,
- jedes nicht konforme Programm mit mindestens einem Fehler ablehnt und dabei die Regelnummer nennt; verstößt es gegen Kapitel 2 oder 3, steht dort `[Syntax]` statt einer Regelnummer,
- die verlangten Warnungen meldet und
- im Debug- und im Releasemodus arbeitet (Kapitel 12, R-12.1) und die Konformitäts-Testsuite in beiden besteht (Kapitel 14, R-14.7).

Eine Implementierung mit nur einem Modus ist danach nicht konform; was sie von sich sagen darf, legt R-14.7 fest (präzisiert am 28.12.2026).

Verstößt eine Datei gegen Kapitel 2 oder 3 oder lässt sie sich nicht lesen (R-11.1), fehlen ihre Deklarationen. Die Implementierung meldet dann nur die Syntaxfehler aller Dateien und die Fehler beim Laden der Projekte (Kapitel 11), nicht aber, dass etwas unbekannt sei oder `main` fehle (ergänzt am 24.12.2026). Der Sprachserver prüft weiter, soweit er trotz des Fehlers einen Syntaxbaum hat (Werkzeuge, T-2.9).

**R-1.6 (Grenzen der Implementierung).** Eine Implementierung darf Grenzen haben (Größe des Speichers, Tiefe der Aufrufe), muss aber die Mindestwerte aus Kapitel 12 erfüllen. Überschreitet ein Programm eine Grenze, ist das ein Programmfehler und kein undefiniertes Verhalten.

## 6. Stand

Die Kapitel beschreiben, was gilt. Was davon wann umgesetzt wurde, Messwerte und offene Arbeiten stehen im „Cres Implementierungsplan“, die Gründe und ihr Datum in den „Cres Designentscheidungen“. Es gibt drei Implementierungen: den Compiler `crescc` und den Interpreter `cresi`, beide in Cres geschrieben, und unabhängig davon `cresc` in Rust. Die Sätze zur Speichersicherheit aus Kapitel 5 sind in Lean bewiesen (Kapitel 5, Abschnitt 10).
