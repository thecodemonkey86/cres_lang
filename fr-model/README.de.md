# FCres – ausführbares Modell des Ownership-Kernkalküls

[English](README.md)

Typprüfer und Interpreter für die Kernsprache FCres aus „Cres Ownership-Kernkalkül“ (Kapitel 5 der Spezifikation). Das Modell setzt die Regeln R-5.1 bis R-5.25 und die Auswertungsregeln aus Abschnitt 5 möglichst wörtlich um, damit man sie an Programmen ausprobieren und die Sätze 5.1 bis 5.3 mit Zufallstests prüfen kann. Es ist kein Compiler für Cres und ersetzt keinen Beweis.

Voraussetzung: Python 3.10 oder neuer, keine weiteren Pakete. Alle Befehle laufen in diesem Verzeichnis.

```
py -X utf8 run_tests.py                          # handgeschriebene Testprogramme
py -X utf8 fuzz.py 2000 --size 1.0               # Zufallstest mit 2000 Programmen
py -X utf8 fuzz.py 600 --disable-rule loans      # Gegenprobe mit abgeschalteter Regel
py -X utf8 compare.py 5000                     # Vergleich mit crescc (vorher Bootstrap ausführen)
py -X utf8 compare.py 300 --disable-rule loans # Gegenprobe: dann muss es Abweichungen geben
py -X utf8 compare.py 2000 --run        # zusätzlich Ausführung mit crescc run --interp --check-invariants vergleichen
```

## Inhalt

| Pfad | Zweck |
|---|---|
| `fcres/ast.py` | Abstrakte Syntax (Abschnitt 3.1) und Rückübersetzung in Text |
| `fcres/parser.py` | Parser für die Textform |
| `fcres/checker.py` | Typprüfer: Orte, Loans, Regeln R-5.1 bis R-5.25 |
| `fcres/interp.py` | Interpreter: Heap, Drop-Flags, Sperren, Freigabe; Prüfung der Invarianten I-1, I-2, I-4, I-5 |
| `fcres/gen.py` | Zufallsgenerator für Programme |
| `run_tests.py` | Testlauf für `tests/` |
| `fuzz.py` | Zufallstest für die Sätze 5.1 bis 5.3 |
| `tests/accepted/*.fr` | Programme, die angenommen werden und ein bestimmtes Ergebnis liefern müssen |
| `tests/rejected/*.fr` | Programme, die mit einer bestimmten Regel in einer bestimmten Zeile abgelehnt werden müssen |
| [Testbericht](test-report.de.txt) · [English](test-report.txt) | Ausgabe eines frühen Laufs von `run_tests.py` und `fuzz.py` (22.11.2026) |
| `fcres/to_cres.py` | Übersetzung von FCres in Cres (Kapitel 5, Abschnitt 7, rückwärts) |
| `compare.py` | Vergleich mit `crescc`: gleiches Urteil für übersetzte Programme |
| `places/` | Referenzmodell für Orte, Schreibrecht und Leihen; `cres-compiler/combos.py` leitet daraus die Urteile der Entscheidungstabellen ab (V-14.8) |
| `transfer/` | Referenzmodell für die Übertragbarkeit (R-16.7 bis R-16.10, M68), siehe unten |
| `calls/` | Referenzmodell für die Auflösung überladener Methoden und die Ableitung der Typargumente (R-4.44, R-7.16, R-7.17, R-7.28, R-10.18, M69), siehe unten |
| `library/` | Referenzmodell für die reinen Funktionen der Standardbibliothek (Kapitel 13, M70), siehe unten |
| [Vergleichsbericht](comparison-report.de.txt) · [English](comparison-report.txt) | Ausgabe des ersten Vergleichs (21.11.2026, noch gegen `cresc`) |

## Übertragbarkeit (`transfer/`)

Welche Werte in einen anderen Thread gehen dürfen, entscheidet R-16.7. Die Prüfer rechnen dabei mit offenen Typ-Parametern und an einigen Stellen mit Näherungen, die nur zu viel ablehnen (Entwurfsentscheidungen §24z). Das Modell geht einen anderen Weg: Es setzt für jeden offenen Typ-Parameter geschlossene Typen ein, bildet alle Klassen, die dann zum geprüften Typ gehören, und sucht darin einen Wert, der nicht übertragbar ist. Findet es keinen, darf ein Prüfer den Typ annehmen; nennt es einen, muss er ihn ablehnen. Jedes Nein nennt den Weg dorthin.

```
py -X utf8 transfer/test_model.py                         # Modell gegen feste Fälle, die Gegenlesung und eine erschöpfende Suche
py -X utf8 transfer/compare.py --count 1000               # Zufallsprogramme jeder Art gegen cresc und crescc
py -X utf8 transfer/compare.py --kind generic --show 5      # ein Programm mit den Urteilen des Modells
py -X utf8 ../cres-compiler/combos.py --transfer          # Entscheidungstabelle (Aussagenkatalog 2.2)
```

| Pfad | Zweck |
|---|---|
| `transfer/terms.py` | Typen, Klassen und Programme; Ausgabe als Cres-Quelltext |
| `transfer/model.py` | das Modell; oben steht, welcher Satz aus R-16.7 in welcher Funktion steckt |
| `transfer/table.py` | Dimensionen und Fälle der Entscheidungstabelle |
| `transfer/programs.py` | Zufallsgeneratoren: `closed` (geschlossene Typen), `generic` (Prüfung in generischem Code), `growing` (Typargumente, die ohne Ende wachsen) |
| `transfer/compare.py` | Vergleich mit den Prüfern, mit `--lean` auch mit der Prüfung in Lean (M71); Endcode 1 bei einer Abweichung |
| `transfer/to_json.py` | die Programme für `transfer-lean` |
| `transfer/test_model.py`, `transfer/crosscheck.txt` | Prüfung des Modells; 120 Urteile eines Lesers, der nur die Kapitel kannte |

`compare.py` unterscheidet, was es findet. Eine Abweichung ist ein Typ, den ein Prüfer annimmt und das Modell nicht, oder einer, den er ohne benannten Grund ablehnt. Gezählt, aber keine Abweichung ist eine Ablehnung, die auf einer Näherung aus §24z beruht. `open` heißt, dass das Modell selbst keine Antwort hat, weil ein Typ zu schnell wächst. Antwortet ein Prüfer nicht innerhalb von `--limit` Sekunden, ist das eine Abweichung.

## Auflösung und Typableitung (`calls/`)

Welche Variante ein Aufruf meint und welche Typargumente er hat, entscheiden R-7.17, R-4.44, R-7.28 und R-10.18. Das Modell folgt diesen Regeln Satz für Satz: Es leitet `T` je Variante ab, gibt jedem Argument einen Rang, streicht Varianten ohne gültiges Typargument, mit unerfüllter Schranke, `where`-Klausel oder Markierung und sucht die beste. Die Reihenfolge der Varianten und der Argumente kommt darin nicht vor. Die Antwort ist die Variante mit dem Typ für `T` oder ein Grund, warum es keine gibt (`none`, `ambiguous`, `infer`, `type`, `bound`, `marker`).

```
py -X utf8 calls/test_model.py                            # Modell gegen die Gegenlesung, die Beispiele der Kapitel, alle Reihenfolgen und den Katalog
py -X utf8 ../cres-compiler/combos.py --calls             # Entscheidungstabelle (Aussagenkatalog 2.3)
py -X utf8 ../cres-compiler/combos.py --calls --show static/i8,v32/T.Tv
```

| Pfad | Zweck |
|---|---|
| `calls/table.py` | Argumente, Parametertypen, Aufrufarten und Fälle der Entscheidungstabelle; ihr Programmtext und ihre Ausgabe |
| `calls/model.py` | das Modell; an jeder Stelle steht die Aussage, der sie folgt. `READINGS` nennt die offenen Fragen mit der anderen Lesart (zurzeit keine; F-57 bis F-75 und F-112 sind entschieden) |
| `calls/test_model.py`, `calls/crosscheck.txt` | Prüfung des Modells; 270 Urteile von zwei Lesern, die nur die Kapitel kannten |

## Standardbibliothek (`library/`)

Was aus Kapitel 13 nur von seinen Argumenten abhängt (M70): die Methoden der Zahlen, von `char` und `string`, `Math`, `Text`, `Fmt`, `Base64`, `Hex`, `Utf16` und die Zeichensätze; dazu Pfade als Text, die Befehlszeile, die Folge von `Random`, JSON mit seinen Fehlerstellen, SHA-256, `Duration`, `SystemTime` und `DateTime`, die Leser, Schreiber und Puffer über Strömen im Speicher und die Adressen von `cres.net`. Das Modell ist in Python nach dem Wortlaut der Regeln geschrieben, ohne einen Blick in die Umsetzung. Wo Python selbst eine Norm kennt (Unicode, IEEE 754, RFC 4648, JSON, Kalender, IP-Adressen), dient sie als zweite Meinung. Die transzendenten Funktionen fehlen mit Begründung, weil ihre letzten Stellen von der Plattform abhängen (R-13.37).

```
py -X utf8 library/test_model.py                          # Modell gegen Beispiele der Kapitel, Python und Rechengesetze
py -X utf8 library/compare.py --count 1000                # Zufallswerte gegen cresc, cresi und native Programme in beiden Modi
py -X utf8 library/compare.py --only Base64 --impls cresc # nur diese Funktionen
```

| Pfad | Zweck |
|---|---|
| `library/model.py` | das Modell, erster Teil: Zahlen, Texte und Kodierungen; an jeder Funktion steht ihre Regel |
| `library/data.py` | zweiter Teil: Pfade, Befehlszeile, Zufall, JSON, Hash, Zeit, Ströme und Adressen |
| `library/table.py` | je Funktion Regel, Arten der Argumente, Art des Ergebnisses, der Ausdruck in Cres und die Funktion des Modells; `Draw` zieht die Argumente, Ränder bevorzugt |
| `library/compare.py` | Vergleich mit den Laufzeiten; Programmfehler laufen einzeln und müssen mit ihrem Namen enden |
| `library/test_model.py` | Prüfung des Modells und der Vollständigkeit: Jede Funktion dieser Klassen steht in der Tabelle oder mit Grund in `LEFT_OUT` |

## Textform

Wie in Abschnitt 3.1 des Kalküls. Ein Programm besteht aus Klassen und einem Block `main { … }`. Methoden mit Rückgabetyp `ref C` oder `mut C` liefern einen Borrow (`return &ro this.f;`); ihr Ergebnis wird mit `borrow x = p.m(…) { … }` gebunden (R-5.23, R-5.24).

```
class A {
    int v;
    int get() ro { return copy this.v; }
    int inc() mut { this.v = copy this.v + 1; return 0; }
    destructor() { print(copy this.v); }
}
main {
    own A a = new A(1);
    shared A s = share new A(2);
    weak A w = demote copy s;
    upgrade t = w { print(t.get()); } else { print(0); }
    borrow x = &mut a { x.inc(); }
}
```

Erweiterungen gegenüber dem Kalkül, nur für Tests: `print(e);` und die int-Operatoren `+`, `-`, `<`. Methoden geben immer einen Wert zurück (`return 0;` für „void“).

## Testprogramme

Die erste Kommentarzeile `// erwartet:` legt das Ergebnis fest:

- `// erwartet: Ausgabe 1 2 3` – die Folge der `print`-Ausgaben, einschließlich der Ausgaben von Destruktoren
- `// erwartet: BorrowError` – das Programm endet mit einem Sperrkonflikt (V-1)
- `// erwartet: Fehler R-5.9 …` – die Typprüfung lehnt mit dieser Regel in der Zeile ab, die `// FEHLER` trägt
- `// ohne Typprüfung: Fehlerzustand` (zusätzlich bei abgelehnten Programmen) – das Programm wird trotz Ablehnung ausgeführt und muss dann wirklich in einen Fehlerzustand laufen (bzw. mit `BorrowError` enden). Das belegt, dass die Regel einen echten Fehler verhindert und nicht nur ein harmloses Programm ablehnt.

Akzeptierte Programme laufen mit Invariantenprüfung nach jeder Anweisung. Ein Fehlerzustand im Sinne von Satz 5.1 ist immer ein Fehlschlag, ebenso ein Objekt, das am Ende übrig bleibt, obwohl nie etwas geteilt wurde.

## Zufallstest

`fuzz.py` erzeugt Programme mit einer festen Klassentabelle und zufälligen Methodenrümpfen, Destruktoren und Hauptprogrammen. Der Generator achtet grob auf Moves und Borrows, verstößt aber absichtlich in etwa jedem zehnten Fall dagegen. Jedes Programm wird geprüft und ausgeführt:

- **Angenommene Programme** dürfen nie in einen Fehlerzustand laufen und keine Invariante verletzen (Satz 5.1). Sie dürfen nur dann mit `BorrowError` enden, wenn ein Objekt geteilt wurde (Satz 5.3). Ohne geteilte Objekte darf am Ende nichts übrig bleiben. Jeder Verstoß wird mit Programmtext in `fuzz-findings/` abgelegt.
- **Abgelehnte Programme** werden trotzdem ausgeführt. Gezählt wird, wie viele davon tatsächlich in einen Fehlerzustand laufen; das zeigt, dass die Regeln echte Fehler abfangen.
- „Budget“ heißt, das Programm hat sein Schrittbudget aufgebraucht (Endlosrekursion über zufällige Methoden). Das zählt wie Nichtterminierung und ist zulässig.

Mit `--disable-rule NAME` wird eine Regel des Typprüfers abgeschaltet. Dann müssen Verstöße auftreten; sonst erreicht der Zufallstest die Regel nicht.

| Name | Abgeschaltet |
|---|---|
| `loans` | `erlaubt_L` (alle Loan-Prüfungen) |
| `move` | Zustand ○ nach einem Move |
| `join` | Vereinigung der Zweige in R-5.15 |
| `loop` | Bedingung `Γ₁ ⊒ Γ` in R-5.16 |
| `write-permission` | `schreibbar`: ref-Wurzeln gelten als schreibbar |
| `receiver-loan` | R-5.24 trägt keinen Loan auf den Empfänger eines Borrow-Aufrufs ein |
| `shared-overlap` | Überlappung ganzer shared-Wurzeln (nur Präfix) |

## Vergleich mit nativem Code

`cres-compiler/compare_c.py --fr N` führt auch die FCres-Programme aus, die `crescc` annimmt: nativ gegen `crescc run --interp` oder mit `--interp` den Interpreter gegen `cresc run`, im Debug- und im Releasemodus. Vorher führt das Modell jedes Programm aus (mit höchstens 10.000 verschachtelten Aufrufen und 1.000.000 Schritten) und ordnet es einer Klasse zu:

| Klasse | Bedeutung | Verglichen |
|---|---|---|
| endet (`ends`) | das Modell endet normal | die beiden Implementierungen miteinander und mit der Ausgabe des Modells |
| `BorrowError` | das Modell endet mit `BorrowError` | die beiden Implementierungen miteinander; beide enden mit Exit-Code 2 und `BorrowError`; rekursiert das Aufräumen danach über die garantierte Tiefe hinaus (das Modell räumt nicht auf), mit `StackOverflowError` und wie in der nächsten Klasse |
| tiefer als garantiert (`deeper than 10000 calls`) | das Programm geht über die Tiefe hinaus, die R-12.10 garantiert | vollständig im Debugmodus und mit `--interp`; nativ im Releasemodus nur Exit-Code 2 und `StackOverflowError` |
| ohne Treibstoff (`out of fuel`) | dem Modell gehen die Schritte aus | die beiden Implementierungen miteinander |
| Fehler des Modells (`model error`) | das Modell bleibt stecken oder verletzt eine Invariante | als Befund gemeldet |

Warum die dritte Klasse schwächer verglichen wird: Der Zufallsgenerator erzeugt oft endlose Rekursion. R-12.10 garantiert 10.000 verschachtelte Aufrufe und überlässt die Tiefe des Überlaufs der Implementierung. Die Interpreter und nativer Code im Debugmodus zählen Aufrufe bis 12.000; nativer Code im Releasemodus misst den Stapel und hält erst an, wenn er voll ist (M31). Die Ausgabe vor dem `StackOverflowError` und beim Aufräumen hängt von dieser Tiefe ab; die Spezifikation lässt sie offen. Endende Programme bleiben weit unter der Grenze (höchstens wenige Aufrufe); eines, das nach mehr als 1.000 Aufrufen endet, wird mit `NOTE` gemeldet.

## Lean 4

`lean/` enthält FCres ein zweites Mal, als Lean-4-Definitionen allein aus dem Kalkül (`FCres/Syntax.lean`, `Typing.lean`, `Check.lean`, `Semantics.lean`), und die Beweise unter `FCres/Proof/` (M56). Lean 4.37.1 kommt über `elan` (`lean-toolchain`); Mathlib wird nicht gebraucht.

- `lake build` in `lean/` baut beide Bibliotheken mit allen Beweisen und die Programme `fcres-lean` (`check` und `run` für Programme in JSON-Form, `fcres/to_json.py`) und `transfer-lean`.
- `python check_proofs.py` in `lean/` zeigt die Axiome der Hauptsätze (nur `propext`, `Quot.sound`, `Classical.choice`) und die `sorry` je Datei; seit M57 (Stufe C, `shared`) gibt es keins mehr, und jedes `sorry` ist ein Befund.
- `py -X utf8 compare_lean.py [N]` vergleicht das Urteil von `fcres-lean check` mit `checker.py` und die Auswertung von `fcres-lean run` mit `interp.py`, für die Testprogramme und N Zufallsprogramme; mit `--cres N` auch das Urteil von crescc und cresc. Abweichungen landen in `lean-findings/` (nicht eingecheckt).
- `py -X utf8 lean/mutants.py --build` baut die Gegenproben aus Abschnitt 10.3 des Kalküls: für sieben Regeln je eine geschwächte Typregel, ein Programm, das sie annimmt, und der Beweis, dass es stecken bleibt; die Kopie `Overlap` mit allen Beweisen, für die Satz 5.1 ohne die Überlappung ganzer `shared`-Wurzeln gilt; und zwei Kopien der Semantik ohne eine Laufzeitprüfung (`NoLock`, `NoRc`), unter denen ein wohlgetyptes Programm stecken bleibt. Für die Übertragbarkeit (Abschnitt 11.5) kommen vier geschwächte Prüfungen dazu, für die je ein Satz nachweislich nicht gilt.

Was bewiesen ist, steht im Kalkül, Abschnitt 6.2; die Vergleiche in Abschnitt 10.6.

`lean/Transfer/` enthält die Übertragbarkeit (R-16.7, M71) als Relation (`Relation.lean`), als Prüfung (`Check.lean`) und mit den Beweisen, dass beides zusammenpasst; `Examples.lean` zeigt zu jedem Satz ein Programm, `Judge.lean` sagt, was das Urteil von `transfer-lean` bedeutet (Kalkül, Abschnitt 11). `py -X utf8 compare_lean.py COUNT --transfer` vergleicht es auf je COUNT Zufallsprogrammen jeder Art mit `transfer/model.py` und beiden Prüfern, mit `--impl none` ohne die Prüfer, mit `--table` auch auf der Entscheidungstabelle.

## Grenzen

- Kein `null`, keine Exceptions, kein `try`; ein `BorrowError` beendet das Programm.
- Keine Vektoren, Slices, Lambdas und Strings; sie werden in Abschnitt 7 des Kalküls auf die Kernsprache abgebildet, sind hier aber nicht umgesetzt.
- Zufallstests finden Fehler, beweisen aber keine Korrektheit. Bewiesen ist Satz 5.1 in Lean, seit M57 auch für Programme mit `shared` (Abschnitt „Lean 4“).
