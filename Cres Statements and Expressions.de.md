# Cres Anweisungen und Ausdrücke (Kapitel 8)

[English](Cres%20Statements%20and%20Expressions.md)

Stand: 21.11.2026, Entwurf 0.1. Dieses Dokument füllt Kapitel 8 des „Cres Spezifikationsgerüsts“. Es regelt die Bedeutung von Ausdrücken und Anweisungen, die Auswertungsreihenfolge und die Kontrollstrukturen. Die Syntax steht in der Grammatik (Gerüst, Kapitel 3); die Typregeln der Operatoren in Kapitel 4; Besitz und Borrows in Kapitel 5; Null-Prüfungen in Kapitel 6; Methodenauswahl beim Überladen in Kapitel 7; Exceptions in Kapitel 9; Lambdas in Kapitel 10.

Alle Festlegungen sind entschieden (siehe „Cres Designentscheidungen“, Abschnitte 11 und 21). Dazu gehören zwei kleine Ergänzungen aus dem Ausformulieren (Abschnitt 0), die ebenfalls angenommen sind. Jede normative Regel trägt eine Nummer `R-8.n`. Die Konformitätstests liegen in `conformance/ch08_statements/`.

## 0. Ergänzungen beim Ausformulieren (angenommen am 21.11.2026)

| Nr. | Festlegung |
|---|---|
| V-8.1 | Eine lokale Variable darf keine andere sichtbare lokale Variable oder einen Parameter verdecken (wie in C#). Felder dürfen verdeckt werden; man erreicht sie dann mit `this.name`. |
| V-8.2 | `nodiscard` gehört zur Signatur: Eine überschreibende Methode oder eine Mixin-Methode, die eine Anforderung erfüllt, muss `nodiscard` übernehmen, wenn die überschriebene Methode bzw. die Anforderung es trägt. `nodiscard` an einer `void`-Methode ist ein Fehler. |
| V-8.3 | (angenommen am 21.11.2026) Eine Klassenmethode, die eine `nodiscard`-Anforderung eines Mixins erfüllt (`i64 hash()` für `Hashable`), muss `nodiscard` nicht wiederholen; ihr Ergebnis ist trotzdem `nodiscard`. Für überschreibende Methoden bleibt V-8.2: Dort muss `nodiscard` dastehen. |

## 1. Diagnosen

**R-8.1 (Fehler und Warnungen).** Ein Compiler meldet Verstöße gegen die Spezifikation als **Fehler**; ein Programm mit Fehlern wird nicht übersetzt. Zusätzlich gibt es **Warnungen**: Sie müssen gemeldet werden, verhindern die Übersetzung aber nicht. Die Spezifikation legt fest, wo eine Warnung Pflicht ist; in Version 1 nur bei unerreichbarem Code (R-8.27).

## 2. Auswertungsreihenfolge

**R-8.2 (Links nach rechts).** Teilausdrücke werden von links nach rechts ausgewertet: die Operanden zweistelliger Operatoren, die Argumente eines Aufrufs, die Elemente von Array- und Tupel-Literalen und die Argumente von `new`. Bei einem Methodenaufruf wird zuerst der Empfänger ausgewertet, dann die Argumente, dann wird die Methode aufgerufen.

**R-8.3 (Kurzschluss).** `a && b` wertet `b` nur aus, wenn `a` wahr ist; `a || b` nur, wenn `a` falsch ist. `c ? a : b` wertet genau einen der beiden Zweige aus. `a ?? b` wertet `b` nur aus, wenn `a` `null` ist; bei `x?.…` wird der Rest der Kette übersprungen, wenn `x` `null` ist (Kapitel 6).

**R-8.4 (Zuweisung).** Bei `ziel = e;` werden zuerst die Teilausdrücke des Ziels ausgewertet (in `a[i()].f = g();` also `a`, dann `i()`), dann `e`, dann wird zugewiesen. Bei `(a, b) = e;` ist die Reihenfolge umgekehrt: Zuerst wird `e` vollständig ausgewertet, dann werden die Ziele von links nach rechts zugewiesen. Die Teilausdrücke eines Ziels (Empfänger und Index) werden erst unmittelbar vor seinem Schreiben ausgewertet, also nach `e` und nach den Zuweisungen an die Ziele davor: Mit `i32 i = 0;` schreibt `(i, a[i]) = (1, 42);` nach `a[1]`. Auch ob eine Variable dort zugewiesen, verfügbar und verengt ist (R-4.46, R-5.3, R-6.11), richtet sich nach diesem Zeitpunkt: `(s, a[s.length]) = (null, 1);` ist auch unter `if (s != null)` ein Fehler. `(a, b) = (b, a);` vertauscht deshalb die Werte, bei `own`-Werten mit zwei Moves. Ein Tupelziel steht nur links von `=`; ein zusammengesetzter Operator wie in `(a, b) += e;` ist ein Fehler. Ein Tupel-Literal auf der rechten Seite übernimmt die Elementtypen der Ziele (R-4.35), sodass `(a, b) = (1, 2);` für zwei `i8` gilt. Dieselbe Variable oder derselbe Feldpfad darf in einem Tupelziel nur einmal vorkommen (`(x, x) = e;` ist ein Fehler); Elemente mit Index wie in `(a[i], a[j]) = (a[j], a[i]);` bleiben erlaubt und werden von links nach rechts zugewiesen. Ein Tupelelement darf Ziel sein (R-4.49, M54): `(t.0, t.1) = (t.1, t.0);` vertauscht. Für Elementpfade gilt dasselbe wie für Feldpfade: Derselbe Pfad kommt nur einmal vor, und ein Pfad und sein Anfang (`(t, t.0) = e;`, `(t.0, t.0.1) = e;`) stehen nicht zusammen in einem Tupelziel.

Ruft `e` etwas auf, kann es den Behälter ersetzen oder leeren, in dem das Ziel liegt (entschieden am 16.12.2026). Deshalb gilt bei `ziel = e;` und `ziel op= e;`:

- Vor `e` werden die Aufrufe und Indizes des Ziels ausgewertet, und der Ort wird geprüft: Fehlt das Element schon dann, wird `IndexError` geworfen, und `e` läuft nicht.
- Nach `e` wird der Ort mit denselben Werten neu bestimmt, ohne etwas noch einmal auszuwerten. Der Wert geht in den Behälter, der jetzt dort steht; gibt es das Element nicht mehr, wird `IndexError` geworfen. `k.ns[0] = k.nextId();` ist damit erlaubt, auch wenn `nextId` den Vektor `k.ns` ersetzt. Eine Verbundzuweisung rechnet mit dem Wert, den das Ziel vor `e` hatte (R-8.20).
- Beginnt das Ziel an einem Aufrufergebnis (`k.all()[0] = e;`) oder an einer Auswahl (`(b ? x : y).ns[0] = e;`, `(x ?? y).n = e;`), lässt sich sein Anfang nicht neu bestimmen. Er bleibt geliehen, bis `e` feststeht: Ändert `e` ihn, ist das bei eigenen Werten ein Fehler und bei einem `shared`-Objekt `BorrowError` (Kapitel 5).
- Verschiebt `e` die Variable, unter der das Ziel liegt, ist das Ziel nicht mehr gültig (R-5.3), auch bei `op=`. Ebenso ist es ein Fehler, wenn ein Lambda in `e` dieser Variable einen nullbaren Wert zuweist, während sie verengt ist (R-6.13).

Ebenso wird bei `a[i]`, gelesen oder geschrieben, der Behälter `a` nach einem Index, der etwas aufruft, neu bestimmt; ein `string` ist ein Wert und bleibt der alte. Verschiebt der Index die Variable, aus der gelesen wird, ist das ein Fehler (R-5.3), ebenso, wenn ein Lambda im Index ihre Verengung aufhebt (R-6.13). In Programmen, deren Aufrufe das Ziel nicht ändern, ist davon nichts zu sehen.

## 3. Ausdrücke

**R-8.5 (Arten).** Ausdrücke sind Literale, Namen, Feldzugriffe, Elementzugriffe auf Tupel (`t.0`, Kapitel 4, R-4.49), Methodenaufrufe, statische Zugriffe mit `::`, Indexzugriffe, Operatoren nach Kapitel 4, `? :`, `??`, `?.`, `as`, `cast`, `copy`, `new`, Array- und Tupel-Literale und Lambdas. Zuweisungen sind **keine** Ausdrücke (R-8.19).

**R-8.6 (Vorrang).** Vorrang und Assoziativität der Operatoren stehen in der Tabelle des Gerüsts (Abschnitt 3.2). Klammern ändern nur die Gruppierung, nicht die Reihenfolge aus R-8.2.

**R-8.7 (Indexzugriff und Bereiche).** `a[i]` ist für feste Arrays, Vektoren, Slices und Strings definiert (Strings: Kapitel 4, R-4.19); ein Index außerhalb des Bereichs ist ein Programmfehler (`IndexError`, R-9.2). Bereiche `a[i..j]`, `a[..j]`, `a[i..]`, `a[..]` gibt es nur für feste Arrays, Vektoren und Slices; sie liefern ein `Slice<T>` als Borrow (Kapitel 5). Auf Strings gibt es keine Bereiche; Teilstrings liefert die Standardbibliothek. Für die Grenzen `i` und `j` gilt dieselbe Typregel wie für einen Index: Sie müssen sich automatisch in `i64` umwandeln lassen (R-4.6); `ui64` verlangt deshalb `cast`. Es muss `0 ≤ i ≤ j ≤ length` gelten, sonst wird eine Exception geworfen.

**R-8.8 (`++` und `--`).** `++` und `--` gibt es für Ganzzahlen; ihr Operand ist eine Variable, ein Feld oder ein Element. Sie dürfen auch in Ausdrücken stehen: `i++` liefert den alten, `++i` den neuen Wert. Der Operand wird nur einmal ausgewertet. Für den Operanden gelten dieselben Einschränkungen wie für ein Zuweisungsziel (R-8.19; präzisiert am 17.12.2026). Überlauf nach Kapitel 4, R-4.14.

**R-8.9 (Bedingungsausdruck).** In `c ? a : b` ist `c` vom Typ `bool`. Der Ausdruck hat
- bei Zahltypen den gemeinsamen Typ von `a` und `b` (R-4.12),
- sonst den Typ eines Zweigs, in den der andere automatisch umgewandelt wird (`Circle` und `Shape` ergibt `Shape`; `Foo` und `null` ergibt `Foo?`).

Gibt es keinen solchen Typ, ist der Ausdruck ein Fehler; eine gemeinsame Basisklasse wird nicht gesucht.

Ist einer der Zweige `shared`, ist es auch das Ganze, gleich in welcher Reihenfolge sie stehen (präzisiert am 16.12.2026): Mit `shared Foo s` sind `c ? s : new Foo()` und `c ? new Foo() : s` vom Typ `shared Foo`. Ein Ziel vom Typ `Foo` kann einen solchen Wert nicht aufnehmen (V-9, Kapitel 5 „Geteilte Werte und besitzende Ziele“).

**R-8.10 (Literale).** Array-Literale `[a, b]` und Tupel-Literale `(a, b)` übernehmen ihren Typ aus dem Kontext (Kapitel 4, R-4.32 und R-4.35). Die Elemente werden nach R-8.2 ausgewertet; `own`-Werte werden hineinverschoben.

**R-8.11 (Weitere Ausdrücke).** `cast`: Kapitel 4, Abschnitt 3; `as`: Kapitel 4, R-4.23; `copy` und `new`: Kapitel 7; `?.` und `??`: Kapitel 6; Lambdas: Kapitel 10.

**R-8.29 (Interpolationsliterale).** Ein Interpolationsliteral `$"…"` (Kapitel 2) hat den Typ `string`: der Text des Literals mit dem Text jedes Platzhalters an seiner Stelle. Die Platzhalter werden von links nach rechts und jeder genau einmal ausgewertet (R-8.2). Ihr Wert wird nur gelesen; nichts wird verschoben, und ein Zwischenwert wird wie in jedem Ausdruck am Ende der Anweisung freigegeben (Zwischenwerte einer Anweisung in umgekehrter Reihenfolge ihres Entstehens, auch in der Bedingung von `if`, `while`, `for`, `do` und `?:` und nach `base(…)`; V-7, M54). Erlaubt sind `string`, Ganzzahl- und Gleitkommatypen, `char`, `bool` sowie Klassen- und Mixin-Typen mit einer öffentlichen Methode `toString()` ohne Parameter mit Ergebnis `string`; der Text des Platzhalters ist das Ergebnis von `toString()` (Kapitel 13, R-13.11 bis R-13.13). Ein Platzhalter mit einem Typ `T?` ist ein Fehler (zuerst auf `null` prüfen oder `??` benutzen), ebenso einer mit einem anderen Typ (Vektor, Tupel, Funktionswert, Enum, Typ-Parameter); der Fehler wird am Ausdruck des Platzhalters gemeldet. Wirft ein Platzhalter, entsteht kein String. Eine Formatangabe nach `:` regelt Kapitel 13, R-13.115. Die Verkettung mit `+` bleibt auf Strings beschränkt (Kapitel 4, R-4.20); eine Implementierung darf eine Kette `a + b + …` über Strings in einem Schritt verketten, wenn Reihenfolge und Ergebnis dieselben bleiben.

## 4. Anweisungen

### 4.1 Ausdrucksanweisungen

**R-8.12 (Erlaubte Formen).** Als Ausdrucksanweisung stehen nur ein Aufruf (auch `x?.m()`), `++`/`--` und eine Zuweisung (R-8.19). `a + b;`, `x;` und `new Foo();` sind Fehler.

**R-8.13 (Unbenutzte Ergebnisse).** Liefert ein Aufruf als Anweisung einen Wert (Rückgabetyp nicht `void`), ist das ein Fehler. Das gilt auch für eingebaute Funktionen wie `replace` und `take`. Für `++`/`--` als Anweisung gilt die Regel nicht.

**R-8.14 (`discard`).** `discard e;` wertet `e` aus und verwirft das Ergebnis; ein `own`-Wert wird dabei freigegeben (Kapitel 5). `e` ist ein Aufruf mit einem Rückgabetyp außer `void`; sonst ist `discard` ein Fehler.

**R-8.15 (`nodiscard`).** Eine Methode mit dem Zusatz `nodiscard` (`nodiscard i32 parse(string s)`) hat ein Ergebnis, das immer verwendet werden muss: `discard parse(s);` ist ein Fehler. `nodiscard` steht vor `static`, `virtual`, `override` und `abstract` und ist auch an Mixin-Anforderungen erlaubt. Für Überschreiben und `void` siehe V-8.2.

### 4.2 Deklarationen und Zuweisungen

**R-8.16 (Lokale Variablen).** Eine Deklaration führt genau eine Variable ein (`T x = e;`, `const T x = e;`, `var x = e;`, `ref T x = p;`) oder mehrere per Tupel (`(T₁ a, T₂ b) = e;`). Ihr Gültigkeitsbereich reicht von der Deklaration bis zum Ende des umgebenden Blocks. Vor dem ersten Lesen muss sie auf jedem Weg zugewiesen sein (Kapitel 4, R-4.46). Der Initialisierer von `ref T x = p;` ist ein Ort: eine Variable, ein Feld, eine statische Konstante, ein Element oder ein Ergebnis `ref T` oder `ref mut T`, das sich binden lässt, auch ein Ort darunter (Kapitel 5, R-5.24); `ref mut` verlangt einen schreibbaren Ort. `ref` ohne `mut` darf auch einen Pfad mit `?.` binden (`ref Item? x = b?.item;`): Die Variable ist dann ein Borrow oder `null`, wie nach `as` (Kapitel 4, R-4.23). Eine solche Bindung durch `?.` oder `as` leiht den Ort, an dem der Pfad beginnt, bis zum Blockende, wie jede andere `ref`-Bindung: unter einem Ergebnis `ref T` den Empfänger (R-5.24), sonst den Ort unter dem `as`; beginnt der Pfad an einem Zwischenwert (`ref Item? x = make()?.item;`), ist die Bindung ein Fehler, außer es liegt ein Wert vom Typ `shared T` auf dem Pfad: Dann ist das Objekt hinter dem letzten solchen Verweis bis zum Blockende gesperrt und bleibt am Leben (`ref Item[]? r = w.lock()?.items;`, Kapitel 5, „Sperren für Pfade durch `shared`-Verweise“). Präzisiert am 19.12.2026. Statische Konstante und `?.` entschieden am 17.12.2026.

**R-8.17 (Verdecken, V-8.1).** Eine lokale Variable darf keine andere sichtbare lokale Variable und keinen Parameter verdecken; auch in einem inneren Block nicht. Felder dürfen verdeckt werden.

**R-8.18 (const).** Eine `const`-Variable wird bei der Deklaration gesetzt und danach nie wieder zugewiesen. `const` gilt tief: Über sie dürfen keine `mut`-Methoden aufgerufen und keine Felder gesetzt werden, auch nicht über Elemente und Felder darunter (`t.v = 7;`, `t.0.v = 7;` und `t.v.bump();` sind Fehler; präzisiert am 17.12.2026). Aus einer `const`-Variable darf verschoben werden (`Box o = t;`); der neue Besitzer bestimmt, ob das Objekt veränderbar ist (entschieden am 17.12.2026). Eine statische Konstante ist an jeder Stelle konstant: `K::SIZES[0] = 4;`, `K::SIZES.push(4);` und `f(mut K::LIMIT)` sind Fehler.

**R-8.19 (Zuweisungen).** Zuweisungen sind Anweisungen und stehen sonst nur im Kopf einer `for`-Schleife. Ziel ist eine Variable, ein Feld, ein Element eines Arrays oder Vektors, ein Tupelelement (R-4.49, M54) oder ein Tupel aus Zielen; ein Ort über `?.` ist keines (R-6.16). Der Wert wird nach Kapitel 4 umgewandelt; für Besitz gilt Kapitel 5. Eine Zuweisung an einen String-Index, eine `const`-Variable, einen gewöhnlichen Parameter, eine `ref`-Variable ohne `mut`, eine Schleifenvariable ohne `mut`, eine lokale Slice nach ihrer Deklaration (Kapitel 5, „Lokale Slices“) oder einen Aufruf ist ein Fehler. Ein Tupelelement unter einem Aufruf ist dagegen ein Ziel wie ein Feld darunter (`m.at(k).0 = e;` mit dem Ergebnis `ref mut T`; entschieden am 17.12.2026). Anders als ein Ziel lässt sich ein Ergebnis `ref mut T` oder `shared T` als `mut`-Argument übergeben und mit `ref mut` binden, auch ein Ort darunter, und ein Feld eines Objekts darin ist schreibbar, außer unter `ref T` (Kapitel 5 „Schreibrecht eines Ergebnisses“, Entscheidung 24e). Für Parameter gilt je nach Art: Welche Wurzeln und Schritte ein Ziel haben kann und was sie vom Schreibrecht behalten, fasst die Tabelle in Kapitel 5, Abschnitt 3.1 zusammen (M59).
- Ein gewöhnlicher Parameter (ohne `mut` und `own`) ist nur lesbar, auch ein primitiver.
- Ein `mut`-Parameter mit primitivem Typ oder `string` ist schreibbar, und jede Zuweisung wirkt am Ort des Aufrufers (Kapitel 5, „Primitive Borrows“): Nach `void set(mut i32 n) { n = 7; }` und `set(mut x);` ist `x` gleich 7. Der Aufrufer sieht den zuletzt zugewiesenen Wert auf jedem Weg aus dem Aufruf, auch nach einem `return` mitten im Rumpf und nach einer Exception. Ein `mut`-Parameter mit Objekttyp, auch nullbar (`T?`), ändert das Objekt über seine Felder und `mut`-Methoden; das Objekt selbst lässt sich nicht ersetzen, auch nicht durch `null` (R-5.12; „auch nullbar“ präzisiert am 17.12.2026).
- Ein `own`-Parameter ist schreibbar und gehört der Methode.

Das Argument zu einem `mut`-Parameter ist ein schreibbarer Ort: eine Variable, ein Feld, ein Element oder ein Aufruf mit dem Ergebnis `ref mut T` (Kapitel 5, „Primitive Borrows“). Zu einem Parameter `mut Slice<T>` darf auch ein Bereich einer schreibbaren Quelle stehen (`fill(mut v[3..5])`, R-8.7); er leiht die Quelle für die Dauer des Aufrufs veränderbar. Für primitive Orte gelten dieselben Regeln für überlappende Borrows wie für Objektorte (R-5.10); liegt der Ort in einem `shared`-Objekt, ist es für den Aufruf schreibend gesperrt (Kapitel 5, „Sperren für `mut`-Argumente mit Grundtyp“).

Ein Zwischenwert ist kein Ort (präzisiert am 15.12.2026): Ein Literal, ein Rechenausdruck, `new C()` und ein Aufruf, dessen Ergebnis weder `ref T` noch `ref mut T` ist, sind als `mut`-Argument ein Fehler (`inc(mut 5)`, `inc(mut x + 1)`, `inc(mut k.size())`), auch wenn der Aufruf einen `shared`-Wert liefert; und ein Ziel, das nur aus Elementen und Indizes unter einem Zwischenwert besteht, ist ein Fehler (`(1, 2).0 = 5;`, `[1, 2][0] = 5;`), weil die Zuweisung verloren ginge. Das Objekt in einem Zwischenwert ist ein Ort: `new B().bump();` und `make().id = 5;` bleiben erlaubt. Unter einem Ergebnis `ref T` ist nichts schreibbar (Kapitel 5, „Schreibrecht eines Ergebnisses“).

Für Borrow-Variablen mit primitivem Typ oder `string` gilt dasselbe wie für `mut`-Parameter (seit M40):
- Eine Schleifenvariable ohne `mut` ist nur lesbar, auch bei einem primitiven Typ und auch in `for (T x : mut c)`: `x = v;`, `x++` und `f(mut x)` sind Fehler. In `for (mut T x : mut c)` ist `x` schreibbar, und jede Zuweisung wirkt am Element, auf jedem Weg aus dem Durchlauf (`continue`, `break`, `return`, Exception; R-8.23).
- `ref mut T x = mut ort;` ist schreibbar: `x = v;`, `x += v;`, `x++` und `f(mut x)` ändern den Ort, auch wenn der Block mit einer Exception endet. `ref T x = ort;` bleibt nur lesbar. Mit einem Objekttyp, auch nullbar (`T?`), ändert eine `ref mut`-Variable das Objekt über seine Felder und `mut`-Methoden; ersetzen lässt es sich nicht, auch nicht durch `null` (R-5.12).
- Ein Aufruf ist kein Zuweisungsziel, auch nicht mit dem Ergebnis `ref mut T`: `counts.at(key) += 1;` ist ein Fehler. Der Ort wird zuerst gebunden (`ref mut i64 n = mut counts.at(key); n += 1;`) oder als `mut`-Argument übergeben (`inc(mut counts.at(key))`).

**R-8.20 (Verbundzuweisung).** `x op= e;` mit `op` aus `+ - * / %` bedeutet `x = x op e;`, wobei die Teilausdrücke von `x` nur einmal ausgewertet werden. Das Ergebnis von `x op e` muss automatisch in den Typ von `x` umgewandelt werden können: Bei `i8 x` ist `x += 1;` erlaubt (das Literal passt sich an), `x += n;` mit `n : i32` ist ein Fehler.

### 4.3 Verzweigungen und Schleifen

**R-8.21 (if).** Die Bedingung hat den Typ `bool`. `else` gehört zum nächstgelegenen `if`.

**R-8.22 (while, do, for).** Die Bedingungen haben den Typ `bool`. Bei `do S while (c);` läuft `S` mindestens einmal. In `for (init; c; update) S` wird `init` einmal ausgeführt; vor jedem Durchlauf wird `c` geprüft (fehlt `c`, gilt es als wahr); nach jedem Durchlauf und bei `continue` läuft `update`. Variablen aus `init` gelten nur in der Schleife.

**R-8.23 (for-each).** `for (T x : c) S` läuft über
- feste Arrays, Vektoren und Slices (Elemente in Indexreihenfolge),
- Strings (Zeichen als `char`) und
- jede Klasse, die das Bibliotheks-Mixin `Iterable<T>` importiert (Form von `Iterable`: Kapitel 13).

`c` wird für die ganze Schleife lesend geliehen, `x` ist ein lesender Borrow auf das Element (primitive Werte und Strings: eine Kopie) und nur lesbar (R-8.19). Mit `for (mut T x : mut c)` sind Sammlung und Element veränderbar geliehen; `for (mut T x : c)` ohne `mut` vor der Quelle ist ein Fehler (präzisiert in M55); mit einem primitiven Typ oder `string` als `T` ist `x` der Ort des Elements: Jede Zuweisung an `x` (auch `x++`, `x += v` und `f(mut x)`) wirkt am Element, und das auf jedem Weg aus dem Durchlauf, auch nach `continue`, `break`, `return` und einer Exception, wie bei einem `mut`-Parameter (R-8.19). Über einen `string` ist `for (mut char ch : mut s)` ein Fehler: Seine Zeichen sind keine Orte. Während der Schleife kann `c` nicht wachsen oder schrumpfen (Kapitel 5, Satz 5.2).

Die Zerlegung `for ((T₁ x₁, …, Tₙ xₙ) : c) S` mit n ≥ 2 (M45) gibt es nur, wenn `c` eine Kette ist, deren Element mehrere Teile hat (Kapitel 13, R-13.113, R-13.116), oder mit genau zwei Namen (M46), wenn das Element von `c` ein `Entry<K, V>` ist (M47): eine `Map<K, V>`, eine `SortedMap<K, V>` (Kapitel 13, R-13.120), eine Klasse mit `Iterable<Entry<K, V>, C>` oder eine Kette, deren Element ein `Entry<K, V>` ist (ein Teil): `for ((K k, V v) : m) S` bindet `k` an den Schlüssel und `v` an den Wert jedes Eintrags, als `ref` auf den Eintrag (ein Grundtyp als Kopie); jeder Typ darf `var` sein. Mit n Namen (M49) gibt es sie auch, wenn das Element von `c` den Tupeltyp `(T₁, …, Tₙ)` hat: ein festes Array, ein Vektor oder ein Slice aus Tupeln, eine Klasse mit `Iterable`, deren Element ein Tupel ist, oder eine Kette, deren Element ein Teil vom Tupeltyp ist. `xᵢ` bindet an das i-te Element des Tupels, wie Schlüssel und Wert eines Eintrags als `ref` (ein Grundtyp und `string` als Kopie, R-4.35); das Tupel bleibt in der Sammlung, die wie oben für die Schleife geliehen ist. Über jede andere Quelle, über ein nullbares Element, mit einer anderen Zahl von Namen, als das Tupel Elemente hat, und mit anderen als zwei Namen über Einträgen ist sie ein Fehler. Ein Teil ohne Namen und geschachtelte Klammern sind Syntaxfehler.

Die Zerlegung mit `mut` (M54): `for ((mut T₁ x₁, T₂ x₂) : mut c) S` über ein festes Array, einen Vektor oder einen Slice aus Tupeln bindet einen Teil mit `mut` an den Ort seines Elements, bei einem Grundtyp oder `string` wie `for (mut T x : mut c)` (jede Zuweisung wirkt am Element, auf jedem Weg aus dem Durchlauf), sonst als `ref mut`-Borrow. Teile ohne `mut` bleiben lesend. `mut` vor einem Teil verlangt `mut` vor der Quelle; `mut` vor der Quelle ohne einen Teil mit `mut` leiht die Sammlung veränderbar wie `for (T x : mut c)`. Über eine Kette, über Einträge (`Entry<K, V>`), über eine Klasse mit `Iterable` oder `MutIterable` und in einem zerlegenden Lambda-Parameter (R-10.19) ist `mut` ein Fehler.

**R-8.24 (switch).** `switch (e)` ist erlaubt für Ganzzahlen, `char`, `string` und Enums.
- Jeder `case` nennt eine oder mehrere Marken: Literale, Konstanten oder Enum-Varianten, auch mit Bindungen (`case Shape::Circle(r):`). Ein Name als Marke ist eine Variante des Enums, über das geschaltet wird, sonst eine Konstante: eine lokale `const`-Variable oder ein `static const`-Feld einer Klasse (`case limit:`, `case Config::limit:`), deren Initialisierer ein Literal ist und deren Wert zum Typ des `switch` passt. Jeder andere Name ist ein Fehler.
- Doppelte Marken sind ein Fehler. Verglichen wird der Wert: `0` und `-0`, `7` und `0x7` sowie eine Konstante und ein Literal gleichen Werts sind dieselbe Marke.
- Ein `switch` hat höchstens einen `default`-Zweig; ein zweiter ist ein Fehler.
- Es gibt keinen Fallthrough: Nach dem letzten Befehl eines `case` endet das `switch`.
- Ohne `default` muss ein `switch` über ein Enum alle Varianten nennen; über andere Typen ist `default` Pflicht.
- Gebundene Daten sind lesende Borrows auf die Daten der Variante; primitive Werte werden kopiert. Eine Bindung, die ein Borrow ist, ist kein Ziel einer Zuweisung (wie eine `ref`-Variable, R-8.19; präzisiert in M55); eine Kopie eines Grundwerts darf gesetzt werden.
- Nennt ein `case` mehrere Marken mit Bindungen, müssen alle Marken dieselben Namen mit denselben Typen binden (`case Shape::Circle(r), Shape::Ball(r):`); im Rumpf gibt es genau diese Namen. Eine Marke ohne Bindung neben einer mit Bindung, verschiedene Namen oder verschiedene Typen sind ein Fehler; ebenso derselbe Name zweimal in einer Marke.

**R-8.25 (break und continue).** `break` beendet die innerste umgebende Schleife oder das innerste umgebende `switch`, je nachdem, was näher liegt. `continue` setzt die innerste umgebende Schleife fort, auch aus einem `switch` heraus. Sprungmarken (`break outer;`) gibt es in Version 1 nicht. `break` und `continue` außerhalb einer Schleife bzw. eines `switch` sind Fehler.

### 4.4 Rückkehr und Erreichbarkeit

**R-8.26 (return).** In einer `void`-Methode steht `return` ohne Wert und ist am Ende nicht nötig. In einer Methode mit Rückgabetyp `R` steht `return e;` mit `e` umwandelbar in `R`, und jeder Weg durch den Rumpf endet mit `return` oder `throw`; sonst ist das ein Fehler. Vor der Rückkehr werden die lokalen Variablen freigegeben (Kapitel 5).

**R-8.27 (Unerreichbarer Code).** Eine Anweisung, die direkt auf eine Anweisung folgt, die nicht normal endet (Kapitel 6, Abschnitt 3.3: `return`, `throw`, `break`, `continue` und daraus zusammengesetzte), ist unerreichbar. Der Compiler meldet dafür eine **Warnung** (R-8.1) und übersetzt das Programm. In unerreichbarem Code prüft er Namen und Typen wie sonst, die Regeln für Besitz und Leihen (Kapitel 5) aber nicht: Der Code läuft nie (entschieden am 17.12.2026).

**R-8.28 (throw, try).** Exceptions regelt Kapitel 9.

## 5. Konformitätstests

Die Testprogramme liegen in `conformance/ch08_statements/`; geprüft werden sie mit `crescc test` und als Gegenprobe `cresc test`. Programme mit `// WARNUNG` müssen übersetzt werden und an dieser Stelle eine Warnung erzeugen.

| Regeln | Akzeptiert | Abgelehnt |
|---|---|---|
| R-8.2 – R-8.4, R-8.8 Auswertung, `++` | `a01_evaluation.cres`; Laufzeit `l43_string_operand_kept_across_call.cres` | `n01_increment_float.cres` |
| R-8.4, R-8.20 Ziel nach einem Aufruf | Laufzeit `l36_target_after_replaced_container.cres`, `l37_target_after_cleared_container.cres`, `l38_target_checked_before_value.cres`, `l39_index_replaces_container.cres`, `l40_target_checked_before_failing_value.cres`, `l41_target_checked_before_element_read.cres`; Kapitel 5: `l58_shared_target_cleared_by_value.cres`, `l64_target_result_locked.cres`, `l65_target_choice_locked.cres` | `n71_conditional_target_changed.cres`, `n72_coalesce_target_changed.cres`; Kapitel 5: `n126_compound_target_moved.cres`, `n127_base_moved_by_index.cres` |
| R-8.9 Bedingungsausdruck | `a01_evaluation.cres`; Laufzeit `l34_assigned_value_takes_target_type.cres`, `l35_assigned_value_to_wider_kind.cres` | `n02_no_common_type.cres`; Kapitel 5: `n108_shared_branch_to_variable.cres`, `n113_own_field_in_shared_conditional.cres` |
| R-8.7 Bereiche | `a01_evaluation.cres` | `n03_range_on_string.cres` |
| R-8.13 – R-8.15 Ergebnisse, `discard`, `nodiscard` | `a03_discard.cres` | `n04_unused_result.cres`, `n05_discard_nodiscard.cres`, `n06_discard_void.cres`, `n07_nodiscard_void.cres`, `n08_override_without_nodiscard.cres` |
| R-8.17 – R-8.20 Deklaration, Zuweisung | `a01_evaluation.cres`; Laufzeit `l08_mut_primitive_parameters.cres`, `l09_mut_parameter_exception.cres`, `l42_base_mut_argument_written_back.cres`, `l14_ref_mut_places.cres`, `l33_compound_assign_element_places.cres` | `n09_shadowing.cres`, `n10_assign_to_const.cres`, `n11_compound_assignment_narrows.cres`, `n30_assign_to_loop_variable.cres`, `n31_increment_loop_variable_without_mut.cres`, `n32_mut_argument_from_loop_variable.cres`, `n33_assign_to_ref_variable.cres`, `n34_call_as_assignment_target.cres`; Kapitel 5: `n63_local_slice_reassigned.cres`, `n64_local_slice_set_after_declaration.cres`, `n65_local_slice_in_tuple_target.cres` |
| R-8.4, R-8.19 Tupelziele | Laufzeit `l11_tuple_target_types.cres`, `l31_tuple_target_elements.cres` | `n23_tuple_target_compound_operator.cres`, `n24_tuple_target_twice.cres`, `n56_tuple_target_element_twice.cres`, `n57_tuple_target_element_overlap.cres` |
| R-5.9, R-8.18, R-8.19 Zwischenwerte und statische Konstanten | Kapitel 5, Laufzeit `l09_write_through_results.cres` | `n63_mut_argument_literal.cres`, `n64_mut_argument_expression.cres`, `n65_mut_argument_value_result.cres`, `n66_mut_argument_static_const.cres`, `n67_static_const_vector_element.cres`, `n68_static_const_vector_push.cres`, `n69_vector_literal_element_assigned.cres`, `n70_direct_lambda_literal_argument.cres` |
| R-8.23 for-each | `a02_control_flow.cres`; Laufzeit `l13_mut_loop_write_through.cres`, `l24_for_parts_tuples.cres`, `l32_for_parts_mut.cres` | `n12_foreach_over_non_iterable.cres`, `n35_change_collection_in_loop.cres`, `n36_mut_loop_over_string.cres`, `n49_for_parts_tuple_names.cres`, `n50_for_parts_tuple_change.cres`, `n51_for_parts_tuple_move.cres`, `n52_for_parts_tuple_nullable.cres`, `n58_for_parts_mut_without_mut_source.cres`, `n59_for_parts_mut_over_chain.cres`, `n60_for_parts_mut_over_map.cres`, `n61_for_parts_mut_over_iterable.cres`, `n62_for_parts_part_without_mut.cres` |
| R-8.24, R-8.25 switch, break | `a02_control_flow.cres`; Laufzeit `l10_case_constants.cres`, `l17_case_labels_share_binding.cres` | `n38_case_labels_bind_different_names.cres`, `n39_case_labels_bind_different_types.cres`, `n13_duplicate_label.cres`, `n14_missing_default.cres`, `n15_non_exhaustive_enum.cres`, `n16_break_outside_loop.cres`, `n25_second_default.cres`, `n26_case_label_not_constant.cres`, `n27_duplicate_label_by_value.cres`, `n28_constant_label_duplicates_literal.cres` |
| R-8.26 return | `a04_return.cres` | `n17_missing_return.cres` |
| R-8.27 unerreichbarer Code | `a05_warning.cres` | – |
| R-8.29 Interpolationsliterale | Laufzeit `l18_interpolation.cres`, `l19_interpolation_order.cres` | `n40_placeholder_nullable.cres`, `n41_placeholder_vector.cres`, `n42_placeholder_tuple.cres`, `n43_placeholder_enum.cres`, `n44_placeholder_type_parameter.cres`, `n45_placeholder_class_without_tostring.cres` |
