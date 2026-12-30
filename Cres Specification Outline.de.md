# Cres Spezifikationsgerüst

[English](Cres%20Specification%20Outline.md)

Dieses Dokument ist die Übersicht der Sprachspezifikation und enthält die Kapitel 2 (Lexikalische Struktur) und 3 (Grammatik); alle anderen Kapitel sind eigene Dokumente. Die Grammatik liegt als ausführbare ANTLR4-Datei [`cres-grammar/Cres.g4`](cres-grammar/Cres.g4) vor und ist mit einem Testlauf geprüft (siehe Abschnitt 3.4). Warum etwas so festgelegt ist, steht in den [„Cres Designentscheidungen“](Cres%20Design%20Decisions.de.md).

## Konventionen

- Jede normative Regel bekommt eine Nummer der Form `R-<Kapitel>.<laufende Nummer>`, z. B. `R-5.3`.
- Zu jeder Regel gehören Testprogramme in der Konformitäts-Testsuite: wo es sinnvoll ist, eines, das angenommen, und eines, das abgelehnt werden muss, sonst ein Laufzeittest (Kapitel 14, R-14.6).
- Der Compiler meldet Verstöße als **Fehler** (keine Übersetzung). Wo die Spezifikation es verlangt, meldet er außerdem **Warnungen**; sie verhindern die Übersetzung nicht (Kapitel 8, R-8.1).
- Die Grammatik steht in ANTLR4-Notation: `:` Definition, `|` Alternative, `?` optional, `*` beliebig oft, `+` mindestens einmal, `'...'` Terminal.

## Kapitelübersicht

| Nr. | Kapitel | Inhalt | Regeln |
|---|---|---|---|
| 1 | [Einleitung](Cres%20Introduction.de.md) | Ziele, Begriffe, Konformität | `R-1.n` |
| 2 | Lexikalische Struktur | Zeichen, Bezeichner, Keywords, Literale, Kommentare | Abschnitt 2 dieses Dokuments |
| 3 | Grammatik | Kontextfreie Syntax | Abschnitt 3 dieses Dokuments und `Cres.g4` |
| 4 | [Typen](Cres%20Types.de.md) | Basistypen, Klassen-, Array-, Tupel-, Funktions-, nullbare Typen, geteilte Werte | `R-4.n` |
| 5 | [Ownership und Borrowing](Cres%20Ownership%20Core%20Calculus.de.md) | Besitzformen, Move, Borrow, Exklusivität; als Kernkalkül mit Inferenzregeln, dazu ein ausführbares Modell in `fr-model/` und Beweise in Lean | `R-5.n` |
| 6 | [Null-Sicherheit](Cres%20Null%20Safety.de.md) | Nullbare Typen, Prüfung, Typverengung | `R-6.n` |
| 7 | [Klassen, Mixins, Typ-Parameter](Cres%20Classes%20and%20Generics.de.md) | Member, Vererbung, Import, Constraints | `R-7.n` |
| 8 | [Anweisungen und Ausdrücke](Cres%20Statements%20and%20Expressions.de.md) | Semantik, Auswertungsreihenfolge, Operatoren | `R-8.n` |
| 9 | [Exceptions](Cres%20Exceptions.de.md) | Werfen, Fangen, Unwinding, Programmfehler | `R-9.n` |
| 10 | [Lambdas](Cres%20Lambdas.de.md) | Erfassen per Borrow und per Wert, Funktionstypen | `R-10.n` |
| 11 | [Pakete und Projekte](Cres%20Packages%20and%20Projects.de.md) | `package`, `using`, `export`, Projektdatei, Abhängigkeiten, zentrales Verzeichnis, bedingte Kompilierung | `R-11.n` |
| 12 | [Ausführungsmodell](Cres%20Execution%20Model.de.md) | Debug- und Releasemodus, zulässige Unterschiede, Start und Ende eines Programms | `R-12.n` |
| 13 | [Standardbibliothek](Cres%20Standard%20Library.de.md) | `string`, Arrays, Exceptions und `Func`; Sammlungen, Ketten, Mathematik, Text, Dateien, Prozesse, Zeit, Netz, TLS | `R-13.n` |
| 14 | [Konformitätstests](Cres%20Conformance%20Tests.de.md) | Aufbau der Testsuite, Zuordnung zu Regeln | `R-14.n` |
| 15 | [C-Anbindung](Cres%20C%20Interop.de.md) | `extern`-Klassen, Handles, Typen über die Grenze, Rückrufe, Sicherheitsgrenze | `R-15.n` |
| 16 | [Threads](Cres%20Threads.de.md) | `cres.sync`: Threads, Bereiche, Übergabe zwischen Threads, Kanäle, Reihenfolge, Thread-Pools, Zeitgrenzen, geteilter Zustand | `R-16.n` |

Dazu gehören vier Dokumente ohne Kapitelnummer: [„Cres Werkzeuge“](Cres%20Tools.de.md) mit den Regeln `T-x.y`, der [„Cres Aussagenkatalog“](Cres%20Rule%20Catalog.de.md) mit einzelnen Aussagen `R-x.y/a` und Invarianten `INV-n`, die [„Cres Designentscheidungen“](Cres%20Design%20Decisions.de.md) mit den Vorschlägen `V-x.y` und Fragen `F-n` und der [„Cres Implementierungsplan“](Cres%20Implementation%20Plan.de.md) mit den Meilensteinen und dem Stand der Umsetzung.

## 2. Lexikalische Struktur

- Quelltext ist UTF-8. Eine Byte-Reihenfolge-Marke (BOM, U+FEFF) am Anfang der Datei wird überlesen (ergänzt am 24.12.2026).
- Leerraum sind Leerzeichen, Tabulator, CR und LF. Jedes andere Leerzeichen von Unicode, auch ein geschütztes, ist außerhalb von Kommentaren und Literalen ein Syntaxfehler (ergänzt am 24.12.2026).
- Kommentare: `// bis Zeilenende` und `/* ... */`. Blockkommentare lassen sich nicht schachteln, das erste `*/` beendet sie. Eine Zeile endet mit LF oder CR LF. Ein einzelnes CR beendet einen `//`-Kommentar, zählt aber nicht als Zeilenende (ergänzt am 24.12.2026).
- Bezeichner: Buchstabe oder `_`, gefolgt von Buchstaben, Ziffern oder `_`. Buchstaben sind hier nur `A` bis `Z` und `a` bis `z`; andere stehen nur in Kommentaren sowie in Zeichen- und String-Literalen.
- Gleitkommazahlen brauchen eine Ziffer vor und nach dem Punkt (`0.5`, nicht `.5`). Optional folgt ein Exponent: `e` oder `E`, wahlweise ein Vorzeichen `+` oder `-`, dann Ziffern (`1.0e10`, `1.0e+10`, `2.5E-3`). Ohne Punkt gibt es keinen Exponenten: `1e10` ist ein Syntaxfehler. Nach `.` oder `?.` ist eine Ziffernfolge immer eine Ganzzahl, auch wenn Leerraum oder ein Kommentar dazwischen steht: `t.0.1` und `t. 0.1` sind je zwei Elementzugriffe (R-4.49). Einen Exponenten gibt es dort nicht: `t.0.1e5` ist ein Syntaxfehler (präzisiert am 24.12.2026).
- Ganzzahlen dezimal oder hexadezimal mit dem Präfix `0x` (`0xFF`, nicht `0XFF`). Führende Nullen sind erlaubt und ändern nichts: `0777` ist 777.
- Escape-Folgen in String- und Zeichenliteralen: `\n`, `\t`, `\r`, `\0`, `\\`, `\"`, `\'`, `\u` mit genau vier Hexziffern (`\u00E9`) und `\u{…}` mit einer bis sechs Hexziffern (`\u{1F600}`). Der Codepunkt ist höchstens `10FFFF` und kein Surrogat (`D800` bis `DFFF`). Jede andere Folge nach `\`, auch `\` vor einem Zeilenumbruch, ist ein Syntaxfehler.
- Ziffern dürfen mit `_` getrennt werden (`1_000_000`, `0xFF_FF`), auch mit mehreren hintereinander (`1__0`), aber nicht am Anfang oder Ende einer Ziffernfolge. Es gibt keine Typ-Suffixe.
- `..` ist ein eigenes Token für Bereiche. `1..3` wird als `1`, `..`, `3` gelesen, nicht als Gleitkommazahl.
- Es gibt keine Tokens `<<` und `>>`. Schiebeoperatoren bestehen aus zwei aufeinanderfolgenden `<` bzw. `>`, damit `List<List<i32>>` lesbar bleibt.
- Interpolationsliterale (M44): `$"…"` ist ein String-Literal mit Platzhaltern in `{…}`, etwa `$"{name}: {n:5}"`. `{{` und `}}` stehen für eine einzelne Klammer, gleich was danach folgt: `{{` beginnt nie einen Platzhalter, und `$"{{" + x + $"}}"` sind zwei Literale (präzisiert am 24.12.2026). Die übrigen Escapes sind die gewöhnlicher Literale; ein Zeilenumbruch im Literal ist ein Syntaxfehler, auch nach `\`. Ein Platzhalter enthält einen Ausdruck, darin auch Zeichen, Strings und weitere Interpolationsliterale; Klammern `()`, `[]` und `{}` werden gezählt, der Platzhalter endet an der passenden `}`. Ein einzelnes `:` (nicht Teil von `::`) außerhalb von Klammern beginnt eine Formatangabe (Kapitel 13, R-13.115); ein Bedingungsausdruck `a ? b : c` steht deshalb in Klammern, sonst ist er ein Syntaxfehler. Ein leerer Platzhalter, ein Kommentar in einem Platzhalter und ein einzelnes `}` außerhalb eines Platzhalters sind Syntaxfehler (Kommentar ergänzt am 24.12.2026). `$""` und Literale ohne Platzhalter sind erlaubt. Die Bedeutung regelt Kapitel 8, R-8.29.

Reservierte Wörter:

```
abstract as base bool break byte case cast catch char class const
constructor continue copy default destructor discard do else enum export extern f32 f64 false
finally for i8 i16 i32 i64 if import mixin mut new nodiscard null override own package
private protected public ref return shared static string switch this throw
true try ui8 ui16 ui32 ui64 using var virtual void weak while
```

`main` ist nicht reserviert und darf auch als Name verwendet werden. Ebenso `where` und `handle`: `where` ist nur nach der Parameterliste einer Methode ein Schlüsselwort (R-7.30), `handle` nur nach `extern("…")` (V-15.1).

Bedingte Kompilierung: Eine Zeile, deren erstes Zeichen nach Leerraum ein `#` ist, ist eine Direktive (`#if Bedingung`, `#elif Bedingung`, `#else`, `#endif`), auch in einem Blockkommentar. Bedingungen bestehen aus Symbolen, `true`, `false`, `!`, `&&`, `||` und Klammern; `&&` bindet stärker als `||`. Direktiven werden vor dem Parsen ausgewertet; die Zeilen inaktiver Zweige werden übersprungen und nicht geprüft, außer den Direktiven darin. Jede andere Direktive ist ein Fehler, auch `#define`. Einzelheiten regelt Kapitel 11, R-11.23 bis R-11.25.

## 3. Grammatik

Normativ sind die Grammatik `Cres.g4` und dieses Kapitel (R-1.1). Der Abschnitt hält fest, was über die Designentscheidungen hinaus beim Umsetzen festgelegt wurde.

### 3.1 Festlegungen aus der Umsetzung

1. **Ausdrucksanweisungen.** Als Anweisung sind nur drei Formen erlaubt: Zuweisung, `++`/`--` und ein Ausdruck, der mit einem Aufruf endet. `a + b;`, `foo;` und `new Foo();` sind Fehler. Zuweisungen gibt es nur als Anweisung und im `for`-Kopf, nicht innerhalb von Ausdrücken (`x = y = 0;` ist ein Syntaxfehler); `++`/`--` dürfen auch in Ausdrücken stehen.
2. **Zuweisungsziel.** Links von `=` steht ein Name, ein Zugriff auf ein Feld (`a.f`), ein Element (`v[i]`) oder ein Tupelelement (`t.0`) oder ein Tupel aus Zielen, auch geschachtelt (`((x, y), z) = e;`), kein Rechenausdruck (Kapitel 8, R-8.19).
3. **Lambdas.** Ein Lambda steht auf Ausdrucksebene; sein Rumpf reicht bis zum Ende des umgebenden Ausdrucks. Als Operand oder für einen direkten Aufruf muss es geklammert werden: `((i32 a) => a)(3)`.
4. **Case-Marken.** Erlaubt sind Literale, Namen von Konstanten oder Enum-Varianten und Varianten mit Bindungen wie `Circle(r)`. Ein Minuszeichen steht nur vor einer Zahl (`case -1:`), und ein Interpolationsliteral ist keine Marke, auch nicht ohne Platzhalter (präzisiert am 24.12.2026). Beliebige Ausdrücke sind nicht erlaubt.
5. **Eine Variable pro Deklaration.** `i32 a, b;` gibt es nicht. Mehrere Variablen werden per Tupel-Deklaration eingeführt, auch im `for`-Kopf: `for ((i32 i, i32 j) = (0, n); i < j; i++, j--)`.
6. **`else`** gehört zum nächstgelegenen `if`.
7. **Enums** dürfen nach der letzten Variante ein Komma haben.
8. **Kopie.** `copy(a)` ist ein eigener Ausdruck; `a.copy()` ist ein Fehler.
9. **Statischer Zugriff mit `::`.** Statische Methoden, Konstanten und Enum-Varianten werden mit `::` angesprochen: `Math::max(a, b)`, `Shape::PI`, `Color::Red`, `List<Foo>::create()`, `my.pkg.Registry<Foo>::count()`. Typargumente stehen in Ausdrücken nur direkt vor `::`; `x = List<Foo>(a);` bleibt ein Vergleich. Auch Case-Marken und Array-Größen qualifizieren mit `::` (`case Color::Blue:`, `i32[Limits::N]`); `case Color.Blue:` und `byte[Buffers.SIZE]` sind Syntaxfehler.
10. **Generische Methoden** tragen ihre Typ-Parameter nach dem Namen: `T max<T : Comparable<T>>(T a, T b)`. Beim Aufruf werden keine Typargumente geschrieben.
11. **Mehrere Constraints** werden mit `&` verbunden; ein Komma trennt Typ-Parameter: `<T : A, B>` deklariert `T` mit Constraint `A` und einen zweiten Parameter `B`.
12. **`void` als Typargument** ist syntaktisch überall erlaubt; dass es nur an letzter Stelle von `Func` stehen darf, prüft ein späterer Schritt.
13. **Feste Arrays.** Die Größe in `T[...]` ist ein Ganzzahl-Literal oder ein Name; Ausdrücke wie `i32[2 + 2]` sind nicht erlaubt. Ob ein Name eine Konstante ist, prüft ein späterer Schritt. Deshalb ist `List[Foo] x;` syntaktisch ein festes Array.
14. **Bereiche** stehen nur in Indexklammern: `a[1..3]`, `a[..3]`, `a[1..]`, `a[..]`. `x = 1..3;` ist ein Fehler.
15. **Slices** haben keine eigene Syntax; `Slice<T>` ist ein gewöhnlicher generischer Typ.
16. **`export`** steht vor `class`, `mixin`, `enum` oder `extern` (Kapitel 15), bei abstrakten Klassen vor `abstract`: `export abstract class Shape`. An Methoden, Feldern, `main` und `using` ist es nicht erlaubt.

17. **Benannte Borrows** werden mit `ref` deklariert: `ref Foo f = list[0];` (lesend) und `ref mut Foo g = mut x.child;` (veränderbar, `mut` vor Typ und Initialisierer). Nach `ref` und `ref mut` steht `shared` oder `weak` nur vor einem Vektor oder festen Array und gehört dann zu den Elementen: `ref shared Foo[] v = x.items;`. Ohne Initialisierer, mit jeder anderen Besitzform, mit `var`, als Feld, als Parameter und im `for`-Kopf ist `ref` ein Syntaxfehler. Ob der Initialisierer einen Borrow liefert, prüft ein späterer Schritt (R-5.17).

18. **Downcast mit `as`.** `e as T` ist ein zweistelliger Ausdruck, der stärker bindet als Vergleiche und schwächer als Schiebeoperatoren: `s as Circle != null` ist `(s as Circle) != null`, `a + b as Foo` ist `(a + b) as Foo`.
19. **Enum-Werte.** Eine Variante trägt entweder Daten oder einen Wert aus einem Ganzzahlliteral, auch negativ: `enum Level { Low = 1, Mid, High = 10 }`. Ausdrücke und Konstantennamen als Wert sind Syntaxfehler.

20. **Constraint `new()`.** Ein Constraint ist ein Typname oder `new()` ohne Parameter: `class Pool<T : Comparable<T> & new()>`.
21. **Mixins** enthalten Methoden, Anforderungen und `import`-Anweisungen, aber keine Felder, Konstruktoren und Sichtbarkeits-Labels.

22. **`discard`** steht vor einem Ausdruck als eigene Anweisung: `discard list.pop();`.
23. **`nodiscard`** steht vor `static`, `virtual`, `override` oder `abstract` einer Methode und vor Mixin-Anforderungen, nicht an Feldern und Konstruktoren.

24. **try** hat mindestens ein `catch` oder ein `finally`; `finally` steht nach allen `catch`.

25. **`mut` in Typargumenten** ist syntaktisch überall erlaubt (`Func<mut Foo, void>`); dass es nur an Parametern von `Func` stehen darf, prüft ein späterer Schritt.

26. **Borrow-Rückgabe.** Ein Rückgabetyp kann `ref T` oder `ref mut T` sein (`ref V? get(K key)`, `ref mut V at(K key) mut`); `return mut e;` liefert einen veränderbaren Borrow.
27. **Statische Member primitiver Typen** werden wie bei Klassen mit `::` angesprochen: `i32::MAX`, `i32::parse(s)`, `string::join(sep, parts)`.

28. **using** nennt einen Typ (`using a.b.C;`) oder vergibt einen anderen Namen (`using X = a.b.C;`); `using a.b.*;` ist ein Syntaxfehler.

29. **`own` in Typen** steht, wo ein Wert besessen wird: an Parametern, Rückgabetypen, Feldern, Variablen, den Daten einer Enum-Variante, den Teilen eines Tupeltyps und Typargumenten. Vor einem kopierbaren Typ ändert es am Wert nichts (R-4.2). Vor einer Schleifenvariable, hinter `ref` und `as`, in `cast<…>`, neben `mut` und vor einem Teil eines zerlegenden Lambda-Parameters ist es ein Syntaxfehler (entschieden am 23.12.2026).

### 3.2 Operatoren

Vorrang von schwach nach stark bindend:

| Stufe | Operatoren | Assoziativität |
|---|---|---|
| 1 | Lambda `=>` | – |
| 2 | `? :` | rechts |
| 3 | `??` | rechts |
| 4 | `\|\|` | links |
| 5 | `&&` | links |
| 6 | `\|` | links |
| 7 | `^` | links |
| 8 | `&` | links |
| 9 | `==` `!=` | links |
| 10 | `<` `>` `<=` `>=` | links |
| 10a | `as` | links |
| 11 | `<<` `>>` | links |
| 12 | `+` `-` | links |
| 13 | `*` `/` `%` | links |
| 14 | Präfix: `!` `~` `-` `++` `--` | rechts |
| 15 | Postfix: `.` `?.` `()` `[]` `++` `--` | links |

### 3.3 Geprüfte Lesarten

Die im Entwurf vermuteten Mehrdeutigkeiten sind wie folgt aufgelöst. Echte Mehrdeutigkeiten meldet ANTLR nur für die drei Zeilen, bei denen es in der letzten Spalte steht.

| Eingabe | Lesart | Grund |
|---|---|---|
| `a < b > c;` | Deklaration von `c` mit Typ `a<b>` | Ein Vergleich ist keine gültige Anweisung |
| `x = a < b > (c);` | Vergleich | In Ausdrücken gibt es keine Typargumente |
| `List<List<Foo>> x = ...;` | Deklaration | Kein eigenes Token `>>` |
| `Foo? f = flag ? a : b;` | Deklaration mit Bedingungsausdruck | `Foo? f` ist kein Ausdruck |
| `a?.b();` | Aufruf mit Null-Prüfung | `?.` ist ein eigenes Token; `.5` ist kein Literal |
| `(i32 a, i32 b) = f();` | Tupel-Deklaration | Typ gefolgt von Name |
| `(Box<Foo> a, Box<Bar> b) = f();` | Tupel-Deklaration | Typ gefolgt von Name; ANTLR meldet die Lesart als Zuweisung an ein Tupel aus Vergleichen als Mehrdeutigkeit, die Deklaration geht vor |
| `(i32, i32) t = f();` | Variable mit Tupel-Typ | |
| `(a, b) = f();` | Zuweisung an vorhandene Variablen | |
| `f((i32 x) => x + 1, y);` | Lambda mit Rumpf `x + 1`, dann zweites Argument | Lambda auf Ausdrucksebene |
| `List<Foo>::create();` | Statischer Aufruf | Nach `>` folgt `::`, das kann kein Vergleich sein |
| `x = flag ? Color::Red : Color::Blue;` | Bedingungsausdruck mit zwei statischen Zugriffen | `::` ist ein eigenes Token und wird nie als zwei `:` gelesen |
| `x = a < b > c.d();` | Vergleich | Nach `>` folgt kein `.` |
| `x = max < a > (b);` | Vergleich | Typargumente werden beim Aufruf nicht geschrieben |
| `x = a as B<c> > d;` | Vergleich von `a as B<c>` mit `d` | Hinter `as` steht ein Typ, seine Typargumente gehen vor; ANTLR meldet die Lesart `(a as B) < (c >> d)` als Mehrdeutigkeit |
| `x = null == s as C ? $"{n}" : "b";` | Bedingungsausdruck | Folgt auf `?` hinter dem Typ ein Ausdruck, gehört es nicht zum Typ; auch ein Interpolationsliteral beginnt einen |
| `a[N] b;` | Deklaration eines festen Arrays | Name nach dem Typ |
| `a[N] = b;` | Zuweisung an ein Element | `=` nach der Klammer |
| `if (a) if (b) f(); else g();` | `else` gehört zum inneren `if` | `else` gehört zum nächstgelegenen `if` (3.1, Nr. 6); ANTLR meldet die Lesart mit dem äußeren `if` als Mehrdeutigkeit |

### 3.4 Testlauf

Der Testlauf `cres-grammar/tools/run_tests.py` liest die Dateien in `cres-grammar/tests` (positive, negative und Lesarten) und alle Konformitätstests mit dem ANTLR-Parser und prüft die Regelabdeckung (Kapitel 14, R-14.6). Er läuft in der CI und muss ohne Fehler und ohne unerwartete Mehrdeutigkeit enden. Erzeugt wurde der Parser mit antlr-ng 1.0.10 (Python-Ziel); mit dem Java-Werkzeug von ANTLR ist die Grammatik nicht getestet. Dieselben Konformitätstests lesen `crescc` und `cresc` mit ihren eigenen Parsern; `cres-grammar/tools/difftest.py` vergleicht `crescc ast` und ANTLR an veränderten Programmen.

Regeln, die die Grammatik nicht ausdrückt und die ein späterer Prüfschritt übernehmen muss:

- Eine Ausdrucksanweisung ohne Zuweisung muss mit Aufruf, `++` oder `--` enden (im Testlauf bereits geprüft).
- `discard` nur vor einem Aufruf; ein Interpolationsliteral ist keiner (Kapitel 8, R-8.14).
- Der Inhalt eines Platzhalters in einem Interpolationsliteral ist ein Ausdruck, dahinter höchstens eine Formatangabe (Abschnitt 2).
- `var` und `const` nur mit Initialisierung.
- Kein zweites `?` hinter einem nullbaren Typ, auch nicht mit Leerraum oder Kommentar dazwischen (`T? ?`; Kapitel 4, R-4.39).
- Kein `mut` vor den Daten einer Enum-Variante (Kapitel 4, R-4.29).
- `void` als Typargument nur an letzter Stelle von `Func`.
- Paketname passt zum Verzeichnis der Datei.
- Größe eines festen Arrays ist eine Konstante, die zur Compilezeit feststeht.
- `Slice<T>` nie als Feldtyp.
- Öffentliche Member exportierter Typen verwenden in ihrer Signatur nur exportierte Typen.
- Pakete einer Bibliothek beginnen mit dem Bibliotheksnamen.
- Höchstens ein `main` im Programm.
- Der Initialisierer einer `ref`-Deklaration liefert einen Borrow (R-5.17): Er ist ein Ort oder ein Aufruf mit dem Ergebnis `ref T`, kein eigener Zwischenwert.
- Vor `::` steht ein Typ; vor `.` ein Wert oder ein Paketname. `Foo.create()` für eine statische Methode ist deshalb erst bei der Namensauflösung ein Fehler, weil `foo.create()` syntaktisch gleich aussieht.

### 3.5 Befunde

Alle beim Testen aufgefallenen Punkte sind entschieden (siehe „Cres Designentscheidungen“, Abschnitt 16). Bewusst in Kauf genommen ist, dass `a > > b` mit Leerzeichen als Schiebeoperator akzeptiert wird.
