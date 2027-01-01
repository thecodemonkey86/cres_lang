# Cres Aussagenkatalog

[English](Cres%20Rule%20Catalog.md)

Der Katalog zerlegt die Regeln über Orte, Schreibrechte, Ziele von Zuweisungen und die Auswertungsreihenfolge in einzelne **Aussagen**, jede mit einer Kennung `R-x.y/a`, `/b`, … in der Reihenfolge, in der die Bestimmungen in der Regel stehen (nach `/z` folgen `/aa`, `/ab`, …). Zweck: Ein Konformitätstest nennt in seinem Kopf nicht nur die Regel, sondern die Aussage, die er prüft (`// Aussage: R-4.49/c`), und die Spalte „Pflichten“ sagt, welche Art von Test es für eine Aussage mindestens geben muss. So wird sichtbar, welche Teile einer langen Regel kein Test berührt.

Normativ bleiben die Kapitel. Der Katalog legt nichts fest, was nicht in ihnen steht (V-14.7); weicht eine Aussage vom Kapitel ab, gilt das Kapitel, und die Aussage ist zu berichtigen. Wo die Kapitel unklar oder widersprüchlich sind, sagt das Abschnitt 4, statt es hier zu entscheiden; die Entscheidung steht dann im Kapitel und in den Entwurfsentscheidungen.

Pflichten: `angenommen` (ein angenommener Test nennt die Aussage), `abgelehnt` (ein abgelehnter Test), `Laufzeit` (ein Laufzeittest), `keine: <Grund>` (kein eigener Test nötig oder möglich). Mehrere sind durch Komma getrennt.

Das Referenzmodell `fr-model/places/model.py` leitet die Urteile der Kombinationstests (`cres-compiler/combos.py`) aus diesen Aussagen ab und nennt zu jedem Urteil die Aussagen, denen es folgt. Für die Übertragbarkeit (R-16.7 bis R-16.10) tut das `fr-model/transfer/model.py` (M68), für Überladung und Ableitung `fr-model/calls/model.py` (M69).

## 1. Aussagen

### R-4.22 Untertypen (Teil über Argumente)

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-4.22/a | Ein Wert vom Typ `C` passt an einen Parameter vom Typ `D`, wenn `C <: D` gilt, auch über mehrere Stufen und über ein importiertes Mixin. | abgelehnt, Laufzeit |
| R-4.22/b | Ein Wert eines primitiven Typs oder ein `string` passt an `Equatable<T>`, `Comparable<T>` und `Hashable`, soweit sein Typ das Mixin erfüllt; ein `i32` passt nicht an `Equatable<i64>`. | abgelehnt, Laufzeit |
| R-4.22/c | Ein Zahlliteral zählt dabei mit seinem Standardtyp: `1` passt nicht an `Equatable<i64>`, `3000000000` schon. | abgelehnt, Laufzeit |

### R-4.23 Downcast

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-4.23/a | `e as C` prüft zur Laufzeit, ob das Objekt, das `e` bezeichnet, den Typ `C` mit dessen Typargumenten oder einen Untertyp davon hat. | Laufzeit |
| R-4.23/b | `C` ist ein Klassen- oder Mixin-Typ ohne `?` und echter Untertyp des statischen Typs von `e`; sonst ist der Ausdruck ein Fehler. | angenommen, abgelehnt |
| R-4.23/c | Ist `e` ein Ort, ist das Ergebnis ein Borrow vom Typ `C?`; es gilt für Kapitel 5 als Borrow auf `e`. | angenommen, abgelehnt |
| R-4.23/d | Hat `e` den Typ `shared D`, ist das Ergebnis `shared C?`; ein ausdrücklich `shared`-Ziel oder `var` erhöht den Zähler. | Laufzeit |
| R-4.23/e | `ref C? c = s as C;` mit `shared` `s` leiht das Objekt und sperrt es. | Laufzeit |
| R-4.23/f | `C? c = s as C;` mit `shared` `s` ist ein Fehler, weil `shared` nie `own` wird (V-9). | abgelehnt |
| R-4.23/g | Passt der Typ nicht, ist das Ergebnis `null`; `as` wirft nie. | Laufzeit |
| R-4.23/h | Ist `e` nicht `shared`, steht das Ergebnis an keiner Stelle, die ihren Wert besitzt: weder in einer Variablen `C?` noch mit `var`, in einer Zuweisung, als `own`-Argument, in `return`, als Ergebnis eines Lambdas, als Element eines Literals oder in einem Ziel `shared C?`. | abgelehnt |
| R-4.23/i | R-4.23/h gilt auch, wenn `e` kein Ort ist (`make() as C`). | abgelehnt |
| R-4.23/j | Erlaubt sind `ref`, ein geliehener Parameter `C?`, der Vergleich mit `null` und `?.`. | angenommen |
| R-4.23/k | Vor `C` steht keine Besitzform: `own`, `shared` und `weak` hinter `as` sind Fehler (`own` entschieden am 23.12.2026). | abgelehnt |
| R-4.23/l | Eine Auswahl ist nur dann `shared` im Sinn von R-4.23/d und R-4.23/h, wenn jeder Zweig geteilt ist: `shared C? x = (b ? a : s) as C;` mit eigenem `a` und geteiltem `s` ist ein Fehler, ebenso mit einem neuen Objekt im Zweig. Als gewöhnliches Argument, mit `?.` und im Vergleich mit `null` ist der Downcast erlaubt (F-43). | abgelehnt, Laufzeit |

### R-4.41 weak (Teil über kopierbare Typen)

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-4.41/a | `weak` vor einem ausgeschriebenen kopierbaren Typ ist ein Fehler: vor einem Grundtyp, vor einem Tupel aus kopierbaren Teilen (auch mit einem `shared`-Teil) und vor einem Enum ohne Daten (F-23). | abgelehnt |
| R-4.41/b | Nennt der Typ einen Typ-Parameter, ist `weak` kein Fehler; vor einem Tupel mit einem nicht kopierbaren Teil, einem Funktionstyp und einem Enum mit Daten ist es erlaubt. | angenommen |
| R-4.41/c | Über `weak T` hält der Verweis eine Kopie, wenn der Typ nach dem Einsetzen aller Typargumente kopierbar ist, und `lock()` liefert sie immer. | Laufzeit |
| R-4.41/d | `weak X` an einem geteilten Wert verweist auf ihn: `lock()` liefert ihn, solange ein Halter lebt, danach `null`. | Laufzeit |
| R-4.41/e | Ein Vergleich mit `==` oder einem Ordnungsoperator verlangt vorher `lock()`; mit `null` lässt sich ein nullbarer `weak`-Verweis vergleichen (24.12.2026). | abgelehnt, Laufzeit |
| R-4.41/f | Jeder Zweig einer Auswahl an einem `weak`-Ziel ist `shared`, `weak` oder `null`: `weak C? w = b ? a : s;` mit eigenem `a` und geteiltem `s` ist ein Fehler, ebenso mit einem neuen Objekt im Zweig, mit `??` und an jedem anderen Ziel, das einen Wert behält (F-45). | abgelehnt, Laufzeit |
| R-4.41/g | Ein `weak`-Wert entsteht nur aus `shared` oder `weak`, auch an einem Parameter: Ein eigenes Objekt, ein neues und ein neuer Funktionswert (`own () => 1`) sind dort ein Fehler. | abgelehnt |

### R-4.44 Ableitung

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-4.44/a | Typargumente einer generischen Methode kommen nur aus den Argumenten, nie aus dem Ziel des Ergebnisses. | abgelehnt |
| R-4.44/b | Die Reihenfolge der Argumente ändert weder das Urteil noch `T`. | Laufzeit |
| R-4.44/c | Stufe 1: Steht `T` im Parametertyp unter einem anderen Typ (`T[]`, `Box<T>`, `(T, i32)`, `Func<T>`), nennt ein Argument mit eigenem Typ den Typ, der dort steht; ebenso die Parametertypen eines Lambdas. `T?` und `shared T` zählen nicht dazu. | Laufzeit |
| R-4.44/d | Stufe 2: An solchen Stellen nennt ein Array- oder Tupel-Literal den Typ aus seinem Typ ohne Kontext und ein Lambda seinen Rückgabetyp, wenn für `T` nicht nur Zahlliterale darin stehen. Ein Lambda mit Blockrumpf zählt immer hier. | Laufzeit |
| R-4.44/e | Stufe 3: Ein Argument für `T`, `T?` oder `shared T`, das kein Zahlliteral ist, nennt seinen Typ, ein Array- oder Tupel-Literal seinen Typ als Ganzes. | Laufzeit |
| R-4.44/f | Nennt auf Stufe 3 kein anderes Argument einen Typ, nennt ihn der Funktionstyp eines Lambdas. | Laufzeit |
| R-4.44/g | Stufe 4: Die Zahlliterale legen `T` zusammen fest, auch die in Literalen, als Ergebnis eines Ausdrucksrumpfs und in einer Auswahl, die nur aus Zahlliteralen kommen kann: `f64` mit einem Gleitkommaliteral, sonst `i64`, wenn eine Zahl nicht in `i32` passt, sonst `i32`. | Laufzeit |
| R-4.44/h | Die erste Stufe, auf der ein Argument `T` nennt, legt ihn fest; spätere zählen nicht mehr. | Laufzeit |
| R-4.44/i | Nennen zwei Argumente auf derselben Stufe verschiedene Typen, ist das ein Fehler. | abgelehnt |
| R-4.44/j | Steht `T` fest, werden die übrigen Argumente übergeben wie bei jedem Aufruf: Zahlliterale passen sich an, Werte werden umgewandelt, und was nicht passt, ist ein Fehler. | abgelehnt, Laufzeit |
| R-4.44/k | Ein Argument ohne eigenen Typ (`null`, `[]`, `(n, null)`) nennt keinen Typ. Nennt kein Argument einen, ist das ein Fehler. | abgelehnt, Laufzeit |
| R-4.44/l | An `Equatable<T>` und `Comparable<T>` nennt auf Stufe 1 auch ein Wert eines primitiven Typs oder ein `string` seinen Typ, wenn er an das Mixin passt, ein Zahlliteral oder eine Auswahl aus Zahlliteralen den Typ, den sie ohne Zusammenhang haben. | abgelehnt, Laufzeit |
| R-4.44/m | Von einem Tupel-Literal zählt an einem Tupeltyp jedes Element für sich, auch in einem Array-Literal und als Ergebnis eines Lambdas, Zahlliterale auf Stufe 4, andere auf Stufe 2. Nennen zwei Elemente verschiedene Typen, ist das ein Fehler. | abgelehnt, Laufzeit |
| R-4.44/n | Ein Wert, dessen Typ ein Typ-Parameter ist, nennt an einem Mixin auf Stufe 1, was die Mixins seiner Schranken dort sagen, auch aus einer `where`-Klausel. Sagen sie Verschiedenes, nennt er nichts. | abgelehnt, Laufzeit |

### R-4.49 Elementzugriff

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-4.49/a | `t.i` mit einer Ganzzahl `i` ohne Endung, ohne führende Null und ohne `_`, `0 ≤ i < n`, ist das Element `i` eines Tupels `t` vom Typ `(T₁, …, Tₙ)` und hat den Typ `Tᵢ₊₁`. | angenommen, abgelehnt |
| R-4.49/b | Das Element ist ein Ort wie ein Feld `x.f` (Kapitel 5, M54). | angenommen |
| R-4.49/c | Gelesen ist das Element bei Grundtypen und `string` eine Kopie. | Laufzeit |
| R-4.49/d | Gelesen ist das Element sonst ein Borrow mit derselben Leihe wie `t`. | angenommen, abgelehnt |
| R-4.49/e | Das Schreibrecht des Elements folgt dem von `t` (R-8.19). | angenommen, abgelehnt |
| R-4.49/f | Schreibbar ist `t`, wenn es eine eigene lokale Variable, ein `mut`-Parameter, eine `ref mut`-Bindung, eine Schleifenvariable mit `mut`, ein Feld über ein veränderliches `this` oder Objekt, ein Element `v[k]` eines veränderlichen Vektors oder wieder ein Element `u.j` eines schreibbaren Tupels ist. | Laufzeit |
| R-4.49/g | Ist `t` schreibbar, sind `t.i = e;`, `t.i += e;`, `t.i++`, `f(mut t.i)` und `ref mut T r = mut t.i;` erlaubt. | Laufzeit |
| R-4.49/h | Über ein Objekt im Tupel sind dann auch `t.i.f = e;` und der Aufruf einer `mut`-Methode `t.i.m()` erlaubt. | Laufzeit |
| R-4.49/i | Sonst sind diese Formen Fehler mit der Regel, die das Schreibrecht nimmt, wie bei einem Feld. | abgelehnt |
| R-4.49/j | Eine `const`-Variable und eine statische Konstante sind mit ihren Elementen unveränderlich (R-8.18); hält die Variable selbst einen geteilten Wert, gilt R-8.18/g. | abgelehnt |
| R-4.49/k | Auch die Felder eines Objekts in einem Element einer `const`-Variable sind nicht schreibbar, so wenig wie die eines Objekts in der Variable selbst (`const` gilt tief, F-1), auch wenn das Element ein `shared`-Verweis ist; hält die Variable selbst einen geteilten Wert, gilt R-8.18/g. | abgelehnt |
| R-4.49/l | Die Zuweisung an ein Element mit Besitz gibt den alten Wert frei. | Laufzeit |
| R-4.49/m | Aus `t.i` wird nicht verschoben, auch nicht aus einem eigenen Tupel. | abgelehnt |
| R-4.49/n | Dafür gibt es das Zerlegen (R-4.36) und wie bei Feldern `replace(mut t.i, neu)` und bei einem nullbaren Element `take(mut t.i)` (V-3). | Laufzeit |
| R-4.49/o | Ein Borrow auf `t.i` ist eine Leihe auf den Pfad `t.i`: Er sperrt `t` und `t.i`, nicht `t.j`. | angenommen, abgelehnt |
| R-4.49/p | Eine Kopie eines kopierbaren Tupels ist unabhängig (R-5.26): Nach `b = a; b.0 = 9;` ist `a.0` unverändert. | Laufzeit |
| R-4.49/q | `t?.i` ist kein Zuweisungsziel. | abgelehnt |
| R-4.49/r | Ein Aufruf bleibt kein Zuweisungsziel, ein Tupelelement darunter ist aber eines wie ein Feld: `m.at(k).0 = e;`, `+=` und `++` schreiben in das Element, wenn das Ergebnis `ref mut T` ist (F-9). | Laufzeit |
| R-4.49/s | Der Weg ist `ref mut (i64, i64) p = mut m.at(k); p.0 = e;`. | Laufzeit |
| R-4.49/t | Ein Element eines Ergebnisses `ref T` oder `ref mut T` lässt sich binden wie das Ergebnis selbst. | angenommen, Laufzeit |
| R-4.49/u | Ein Element eines Ergebnisses `ref mut T` lässt sich als `mut`-Argument übergeben (`inc(mut m.at(k).0)`). | Laufzeit |
| R-4.49/v | Die Leihe dieser Bindung oder dieses Arguments ist die auf den Empfänger (R-5.24). | abgelehnt |
| R-4.49/w | Ein Element eines Tupelliterals oder eines Aufrufs, der einen Wert liefert, ist weder Ziel noch `mut`-Argument (R-8.19), außer der Wert ist geteilt (R-4.53/f). | abgelehnt |
| R-4.49/x | Eine Variable vom Tupeltyp ist erst zugewiesen, wenn sie als Ganzes zugewiesen ist (R-4.46). | abgelehnt |
| R-4.49/y | Wie ein Feld wird ein Element nicht verengt (R-6.4). | abgelehnt |
| R-4.49/z | `t?.i` an einem `(T₁, …, Tₙ)?` liefert `Tᵢ₊₁?`. | angenommen |
| R-4.49/aa | Ein Index außerhalb ist ein Fehler beim Übersetzen. | abgelehnt |
| R-4.49/ab | Einen berechneten Index gibt es nicht. | abgelehnt |
| R-4.49/ac | Eine Ziffernfolge hinter `.` oder `?.` ist eine Ganzzahl, auch nach Leerraum oder einem Kommentar: `t.0.1` und `t. 0.1` sind Element 1 von Element 0. | angenommen |
| R-4.49/ad | Andere Typen als Tupel haben keinen Elementzugriff, auch `Entry` nicht. | abgelehnt |
| R-4.49/ae | Hinter `.` und `?.` ist ein Exponent ein Fehler: `t.0.1e5` (24.12.2026). | abgelehnt |
| R-4.49/af | `t.i(…)` ruft einen Funktionswert im Element auf wie in einem Feld (R-10.17; 24.12.2026). | Laufzeit |

Entscheidung: Entwurfsentscheidungen §24e (Tupel als Orte, M54), präzisiert am 15. und 16.12.2026; R-4.49/k und /r geändert am 17.12.2026 (§24f).

### R-4.51 Slices nur als Parameter und lokale Variable

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-4.51/a | Eine Slice ist ein Borrow und wird nicht Teil eines anderen Werts. | keine: Grundsatz; geprüft über R-4.51/b bis /e |
| R-4.51/b | `Slice<T>` und `Slice<T>?` sind Typen von Parametern (auch eines Lambdas und in `Func<Slice<T>, R>`) und von lokalen Variablen. | angenommen |
| R-4.51/c | An jeder anderen Stelle sind sie ein Fehler: als Element eines Vektors, eines festen Arrays, eines Tupels oder einer Slice, als Feld, als Daten einer Enum-Variante, als Typargument, mit `shared` oder `weak` und als Rückgabetyp, auch `ref Slice<T>`. | abgelehnt |
| R-4.51/d | Dasselbe gilt bei hergeleitetem Typ, gleich wie tief die Slice darin steht: `var t = (v[0..1], 1);`, `var q = [v[0..1]];`, `f(v[0..1])` und `f((v[0..1], 1))` mit `f<T>(T x)` und ein Lambda, das eine Slice oder ein Tupel mit einer Slice liefert. | abgelehnt |
| R-4.51/e | Die Stücke von `chunked` und `windowed` sind Slices, solange die Kette läuft; sie sind kein Ergebnis der Kette, auch nicht über `first()`, `minBy`, `toVector()` oder `groupBy` und nicht in einem Tupel, das `map` liefert. | abgelehnt |
| R-4.51/f | Eine lokale Variable vom Typ `Slice<T>` oder `Slice<T>?` ist die lesende Leihe `borrow s = &ro v`, auch mit `var`, mit `const`, als Bereich einer anderen Slice und als Parameter `own Slice<T>`. | angenommen |
| R-4.51/g | Über eine lokale Slice ist nichts schreibbar: kein Element und kein Feld darunter als Ziel, keine `mut`-Methode, kein `mut`-Argument (auch nicht die Slice oder ein Bereich davon), kein `replace` oder `take`, kein `ref mut` und kein `for (mut …)`, auch bei `shared`-Elementen. | abgelehnt |
| R-4.51/h | Eine lokale Slice wird nur in ihrer Deklaration gesetzt; eine spätere Zuweisung ist ein Fehler, auch die erste nach `Slice<T> s;`. | abgelehnt |
| R-4.51/i | Geschrieben wird über die Quelle, wenn der Block der Slice geendet hat, direkt über einen Bereich (`v[0..2][0] = e;`) oder über einen Parameter `mut Slice<T>`; eine schreibbare lokale Slice gibt es nicht. | Laufzeit |
| R-4.51/j | Eine nullbare lokale Slice leiht ihre Quelle ebenfalls bis zum Blockende. | abgelehnt |
| R-4.51/k | Die Quelle eines gebundenen Bereichs lebt bis zum Blockende wie die einer `ref`-Variable; sie beginnt an einer Variablen, an `this`, an einer statischen Konstante oder an einem bindbaren Ergebnis `ref T`. | angenommen |
| R-4.51/l | Ein Bereich eines Zwischenwerts als lokale Slice ist ein Fehler; als Argument oder als Quelle einer Schleife bleibt er erlaubt; ein ganzer Vektor, der für `s` umgewandelt wird, gehört `s`. | angenommen, abgelehnt |
| R-4.51/m | Bei `(b ? v : w)[a..b]` und `(v ?? w)[a..b]` werden beide möglichen Quellen geliehen, auch für die Dauer eines Aufrufs. | abgelehnt |
| R-4.51/n | Ein `own`-Lambda erfasst keine lokale Slice (R-10.9). | abgelehnt |

R-4.51/f bis /n stehen in Kapitel 5, Abschnitt „Lokale Slices“. Entscheidung: §24e (15.12.2026).

### R-4.52 und R-4.53 Geteilte Werte

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-4.52/a | Vor einem kopierbaren Typ ändert `shared` nichts: Zuweisung, Übergabe, Feld und Element kopieren den Wert, auch bei `T?` und Tupeln aus kopierbaren Teilen (F-22). | Laufzeit |
| R-4.52/b | `same` zweier solcher Werte ist `false`. | Laufzeit |
| R-4.52/c | Das gilt auch für das Schreibrecht eines Orts: Unter einer `const`-Variable, einem gewöhnlichen Parameter, einer Schleifenvariable ohne `mut`, einer von einem `own`-Lambda erfassten Variable und einem Wertergebnis ist ein Element nicht schreibbar, auch wenn der Typ `shared` vor einem kopierbaren Tupel ist; eine `case`-Bindung ist wie ohne `shared` ein eigener Wert (R-8.24/i). | abgelehnt |
| R-4.52/d | Ebenso für die Leihen: Ein Borrow auf `t.i` sperrt `t.j` nicht; wo das Element ohne `shared` ein Ort ist, schreibt die Zuweisung in ihn. | Laufzeit |
| R-4.52/e | Nennt der Typ einen Typ-Parameter, darf allgemeiner Code mit einem Ort nur, was mit und ohne geteilten Wert erlaubt ist: Schreiben in ein Element verlangt das Schreibrecht ohne `shared`, ein Borrow auf ein Element sperrt alle. | abgelehnt |
| R-4.52/f | Eine `mut`-Methode an einem Wert vom Typ `shared T` ist in allgemeinem Code erlaubt, auch über einen Parameter, eine `const`-Variable und eine Schleifenvariable; jeder Halter sieht die Änderung. | Laufzeit |
| R-4.53/a | Ein eigenes Tupel mit einem nicht kopierbaren Teil, ein Funktionswert und ein Enum mit Daten werden an einem Ziel vom Typ `shared X` ein geteilter Wert; alle Halter sehen denselben Wert, und `same` ist `true`. | Laufzeit |
| R-4.53/b | Eine Zuweisung an ein Element `t.i` ist über jeden Halter sichtbar. | Laufzeit |
| R-4.53/c | Der Wert wird freigegeben, wenn der letzte Halter geht, seine Teile genau einmal. | Laufzeit |
| R-4.53/d | `ref` auf ein Element, eine Schleife über ein Element und eine Schleife über geteilte Werte mit einer Variable vom Typ darunter sperren den geteilten Wert lesend; Schreiben in dieser Zeit endet mit `BorrowError`. | Laufzeit |
| R-4.53/e | `ref mut` auf ein Element sperrt ihn schreibend; ein Zugriff in dieser Zeit endet mit `BorrowError`. | Laufzeit |
| R-4.53/f | Ein geteilter Wert als Ergebnis eines Aufrufs oder als Element eines Vektors ist Träger eines Orts: Die Zuweisung an sein Element schreibt für alle Halter. | Laufzeit |
| R-4.53/g | Ein geteilter Funktionswert wird über jeden Halter aufgerufen; ein Lambda-Ausdruck für einen Parameter `shared Func<…>` wird ein geteilter Funktionswert. | Laufzeit |
| R-4.53/h | Ein geteiltes Enum wird im `switch` gelesen, ohne es zu verschieben. | Laufzeit |
| R-4.53/i | Ein geteiltes Tupel wird in `for ((A a, B b) : v)` zerlegt, ohne es zu verschieben. | Laufzeit |
| R-4.53/j | Die nicht kopierbaren Teile eines geteilten Tupels lassen sich nicht herausnehmen. | abgelehnt |
| R-4.53/k | `==`, `hash` und `compareTo` eines geteilten Tupels vergleichen die Elemente, auch in allgemeinem Code; die Identität fragt `same`. Ein geteilter Wert erfüllt die Schranken `Equatable`, `Hashable` und `Comparable`, wenn sein Inhalt sie erfüllt (24.12.2026). | Laufzeit |
| R-4.53/l | `copy(s)` liefert einen eigenen Wert mit kopiertem Inhalt. | Laufzeit |
| R-4.53/m | In allgemeinem Code mit `shared T` entscheidet das Typargument, ob ein geteilter Wert entsteht, auch in einer statischen Methode der Klasse und in einem `own`-Lambda. | Laufzeit |

### R-5.3 Verschieben

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-5.3/a | Verschoben wird nur eine verfügbare Variable mit dem Speichertyp `own C` oder `shared C`. | angenommen, abgelehnt |
| R-5.3/b | Das Verschieben verlangt `erlaubt_L(mut, x)`: Auf `x` besteht keine Leihe. | abgelehnt |
| R-5.3/c | `ref C`, `mut C` und `this` haben keinen Speichertyp und werden nicht verschoben. | abgelehnt |
| R-5.3/d | Aus Feldern wird nicht verschoben; dafür gibt es `replace` und `take` (V-3). | abgelehnt |
| R-5.3/e | Aus einem Vektor wird nur über `mut`-Methoden wie `pop()` und `remove(i)` herausgenommen, die `own T` liefern (Kapitel 5, Abschnitt 7). | abgelehnt |
| R-5.3/f | Aus einer statischen Konstante und ihren Teilen wird nicht verschoben (R-7.3, R-8.18); `copy` liefert einen eigenen Wert, `ref` und ein Parameter ohne `own` leihen sie. | abgelehnt, Laufzeit |

### R-5.7 Ersetzen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-5.7/a | `replace(mut p.f, e)` setzt das Feld auf den neuen Wert und liefert den alten. | Laufzeit |
| R-5.7/b | `replace` verlangt `schreibbar(p.f)` und `erlaubt_L(mut, p.f)`. | abgelehnt |
| R-5.7/c | Nach den Aufrufen und Indizes des Orts wird `e` geprüft, dann der Ort selbst: `replace(mut x.f, f(x))` ist ein Fehler, wenn der Parameter von `f` mit `own` deklariert ist (im Kalkül `replace(x.f, f(move x))`). | abgelehnt |
| R-5.7/d | `take(mut x.f)` gibt es nur für nullbare Felder; es bedeutet `replace(mut x.f, null)`. | Laufzeit, abgelehnt |
| R-5.7/e | Seit M54 gilt dasselbe für Tupelelemente: `replace(mut t.i, neu)` und `take(mut t.i)` (V-3). | Laufzeit |
| R-5.7/f | `replace` und `take` nehmen jeden Ort, der `mut`-Argument sein darf und dessen Wert ersetzt werden darf: Variable, Feld, Element, Tupelelement, einen Borrow oder ein Ergebnis `ref mut T` mit kopierbarem Typ (R-5.26); nicht das Objekt hinter einem `mut`-Parameter, einer `ref mut`-Bindung, einer Schleifenvariable mit `mut` oder einem Ergebnis `ref mut T` (V-3, F-4). | Laufzeit, abgelehnt |
| R-5.7/g | Ein Ausdruck mit `?.` ist kein Ort für `replace` und `take`, wie für ein `mut`-Argument (R-6.16): `take(mut a?.f)` und `replace(mut a?.f, e)` sind Fehler, auch unter Klammern, einem Element oder hinter `as` (M59). | abgelehnt |

### R-5.9 Borrow-Argument

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-5.9/a | Ein Borrow-Argument `&κ p` verlangt einen Objektort `p` und `erlaubt_L(κ, p)`. | abgelehnt |
| R-5.9/b | Ein veränderbares Borrow-Argument verlangt `schreibbar(p)`. | abgelehnt |
| R-5.9/c | Die Leihe bleibt bis zum Ende des Aufrufs in der Leihmenge. | abgelehnt |
| R-5.9/d | Das Argument `x` zu einem Parameter `Foo` ist `&ro x`, das Argument `mut x` zu einem Parameter `mut Foo` ist `&mut x` (Kapitel 5, Abschnitt 7). | angenommen |
| R-5.9/e | Ein Argument, das kein Ort ist, leiht jeden Ort, von dem sein Wert kommen kann: beide Seiten von `b ? x : y` und `x ?? y`, bei einem Pfad hinter `(x as C)` den Ort `x`. Dasselbe gilt für Empfänger und Quellen von Schleifen. | abgelehnt, Laufzeit |
| R-5.9/f | Ein Argument mit primitivem Typ oder `string`, auch nullbar, ist eine Kopie und leiht nichts. | Laufzeit |
| R-5.9/g | Die beiden Argumente von `same` sind geliehen; das erste, während das zweite ausgewertet wird. | abgelehnt, Laufzeit |
| R-5.9/h | `replace` und `take` verlangen `mut` an ihrem ersten Argument; an jedem anderen Argument einer eingebauten Funktion ist `mut` ein Fehler. | abgelehnt |
| R-5.9/i | Der Ort eines `mut`-Arguments mit kopierbarem Typ hat genau den Typ des Parameters, auch in `?` und in der Besitzform; bei einem anderen Typ darf der Typ am Ort enger sein (Unterklasse, ohne `?`, `shared P` für `mut P`). | abgelehnt, angenommen |
| R-5.9/j | `mut shared P` leiht den Ort des Verweises und sperrt das Objekt nicht; `mut P` leiht das Objekt dahinter und sperrt es (V-1). | Laufzeit |
| R-5.9/k | Eine verengte Variable passt mit ihrem engen und mit ihrem vereinbarten Typ zu `mut`; mit dem vereinbarten endet ihre Verengung (R-6.11). | Laufzeit, abgelehnt |

### R-5.10 Aufruf

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-5.10/a | Empfänger und Argumente werden von links nach rechts geprüft; jeder Borrow bleibt bis zum Ende des Aufrufs in der Leihmenge. | abgelehnt |
| R-5.10/b | Der Aufruf einer `mut`-Methode verlangt `erlaubt_L(mut, p)` und `schreibbar(p)` für den Empfänger `p`. | abgelehnt |
| R-5.10/c | Ausgeschlossen sind damit `p.m(mut p.f)` für eine `mut`-Methode `m`, `f(mut a, a)`, `f(mut a, mut a)` und `f(a, a)`, wenn einer der beiden Parameter mit `own` deklariert ist (im Kalkül `f(move a, a)` und `f(a, move a)`); `swap(mut p.links, mut p.rechts)` ist erlaubt. | angenommen, abgelehnt |
| R-5.10/d | Als Wert liefert nur eine Methode mit Speichertyp ihr Ergebnis; ein Borrow-Ergebnis wird nur über R-5.24 benutzt (Bemerkung nach R-5.24). | angenommen |
| R-5.10/e | Ein Vergleich von Objekten (`==`, `!=`, Ordnung) leiht den linken Operanden wie einen Empfänger und den rechten wie ein Argument, auch in einem Tupel, das nicht kopierbar ist. | abgelehnt, Laufzeit |
| R-5.10/f | Ein kopierbarer linker Operand steht fest, sobald er ausgewertet ist: Verglichen wird der Wert, den er da hatte. | Laufzeit |
| R-5.10/g | Ein Funktionswert ist während seines Aufrufs geliehen wie ein Empfänger, schon solange die Argumente ausgewertet werden (R-10.17). | abgelehnt, Laufzeit |

### R-5.12 Zuweisung an eine Variable

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-5.12/a | `x = e;` verlangt, dass `x` einen Speichertyp hat und `e` diesen Typ; eine Borrow-Variable (`ref C`, `mut C`) wird nicht neu zugewiesen, das Objekt hinter ihr nicht ersetzt. | abgelehnt |
| R-5.12/b | Die Zuweisung verlangt `erlaubt_L(mut, x)`. | abgelehnt |
| R-5.12/c | Eine verschobene Variable darf zugewiesen werden und ist danach wieder verfügbar; `x = f(x)` mit einem `own`-Parameter ist erlaubt (im Kalkül `x = f(move x)`). | angenommen |

### R-5.13 Zuweisung an ein Feld

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-5.13/a | `p.f = e;` bedeutet `replace(p.f, e)` und gibt den alten Wert frei; es verlangt also `schreibbar(p.f)` und `erlaubt_L(mut, p.f)`. | Laufzeit, abgelehnt |
| R-5.13/b | `schreibbar(p)` gilt, wenn die Wurzel von `p` nicht den Typ `ref C` hat (Kapitel 5, Abschnitt 3.2). | abgelehnt |
| R-5.13/c | Ein lesender Borrow schützt alles, was über `own`-Kanten erreichbar ist. Auch ein Pfad durch ein `shared`-Feld ist darunter nur lesbar; das Objekt dahinter bleibt über andere Halter und über eine Kopie des Verweises veränderbar (V-8, F-10). | abgelehnt |

### R-5.17 Borrow mit Block

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-5.17/a | `borrow x = &κ p { … }` verlangt einen Objektort `p` und `erlaubt_L(κ, p)`. | abgelehnt |
| R-5.17/b | Ein veränderbarer Borrow verlangt `schreibbar(p)`. | abgelehnt |
| R-5.17/c | Während des Blocks ist jeder Zugriff auf `p` verboten, der der Leihe widerspricht: bei `&mut` jeder, bei `&ro` jedes Schreiben und Verschieben, auch über Anfänge von `p`. | abgelehnt |
| R-5.17/d | `ref Foo f = p;` ist `borrow f = &ro p`, `ref mut Foo g = mut p;` ist `borrow g = &mut p`, jeweils bis zum Ende des Blocks (Kapitel 5, Abschnitt 7). | angenommen |
| R-5.17/e | Der Initialisierer einer `ref`-Bindung ist ein Ort (Variable, Feld, statische Konstante oder Indexzugriff); eine `ref`-Deklaration gibt es nur für lokale Variablen. | abgelehnt |
| R-5.17/f | Ein benannter Borrow gilt bis zum Blockende, nicht bis zur letzten Verwendung (Kapitel 5, Abschnitt 8). | abgelehnt |
| R-5.17/g | Geht ein Pfad durch `shared`-Felder, -Elemente oder -Ergebnisse, hält der Compiler den letzten `shared`-Verweis in einer eigenen Variablen; das Objekt dahinter wird mit derselben Art und Dauer gesperrt wie unter einer `shared`-Variablen und bleibt so lange am Leben. | Laufzeit |
| R-5.17/h | Wer an einen Ort hinter einem `shared`-Verweis schreibt (Zuweisung, auch als Tupelziel, `++`, `replace`, `take`, eine eingebaute Methode, die einen Vektor ändert), verlangt ein freies Objekt; das Lesen eines Werts ohne Borrow prüft die Sperre nicht. | Laufzeit |
| R-5.17/i | `ref` ohne `mut` darf einen Pfad mit `?.` binden (`ref Item? x = b?.item;`); die Variable ist dann ein Borrow oder `null`, wie nach `as` (F-11). | angenommen |
| R-5.17/j | Eine statische Konstante und ihre Elemente sind Orte zum lesenden Binden (`ref i64 b = K::SC;`, F-8), auch ein Element mit Index (`ref i64 b = K::SIZES[0];`, M59). | Laufzeit |
| R-5.17/k | Eine lesende Bindung durch `?.` oder `as` leiht den Ort, an dem der Pfad beginnt, bis zum Blockende: unter einem Ergebnis `ref T` den Empfänger (R-5.24/k), sonst den Ort unter dem `as` (R-4.23/c). Beginnt der Pfad an einem Zwischenwert, ist die Bindung ein Fehler (R-5.24/m), außer es liegt ein Wert vom Typ `shared T` auf dem Pfad (R-5.17/g; für eine Auswahl R-5.17/q); das gilt ohne `?.` und `as` ebenso (F-16). | angenommen, abgelehnt, Laufzeit |
| R-5.17/l | Auch die Operanden eines Vergleichs von Objekten, die Quelle von `copy`, ein aufgerufener Funktionswert und das Argument einer eingebauten Methode, die Code des Programms aufruft, sperren das `shared`-Objekt, in dem sie liegen, lesend, bis die Operation endet, auch durch eine Exception. | Laufzeit |
| R-5.17/m | Indizes und Grenzen laufen, bevor der Ort bestimmt wird; das `shared`-Objekt davor ist solange frei, auch das eines weiteren Pfads in einem Index oder in Grenzen. Gesperrt ist danach das Objekt, aus dem der Wert kommt. Nur ein Anfang, der schon feststeht (ein Ergebnis `ref T` oder `ref mut T`, eine Auswahl), bleibt währenddessen lesend gesperrt (F-30). | Laufzeit |
| R-5.17/n | Ein Argument, ein Empfänger und die Quelle einer Schleife sperren ihr `shared`-Objekt, sobald ihr Wert feststeht, Argumente also von links nach rechts. Schreiben und Lesen in ihrem Index und ihren Grenzen prüfen die Sperren wie in jedem anderen Ausdruck. | Laufzeit |
| R-5.17/o | Der Ort von `ref mut T x = mut p;` hat mit einem kopierbaren `T` genau den Typ `T` (R-5.9/i). | abgelehnt |
| R-5.17/p | Eine Auswahl (`b ? x : y`, `x ?? y`) sperrt zur Laufzeit nur die Quelle, aus der ihr Wert kommt; der andere Zweig hält und sperrt nichts. Beim Übersetzen sind beide Seiten geliehen (F-28). | abgelehnt, Laufzeit |
| R-5.17/q | Eine Auswahl ist nur dann ein Wert vom Typ `shared T` im Sinn von R-5.17/k und R-5.24/m, wenn jeder Zweig geteilt oder `null` ist. Sonst ist die Bindung eines Orts darunter ein Fehler (`ref string[] r = (c ? a : s).items;` mit eigenem `a` und geteiltem `s`), denn das Objekt von `a` hält kein Verweis, außer unter ihr liegt ein geteilter Wert auf dem Pfad (`(c ? a : s).k.items` mit einem `shared`-Feld `k`; F-35). | abgelehnt, Laufzeit |
| R-5.17/r | Eine eingebaute Methode eines Vektors, Arrays, Bereichs, Grundtyps oder von `string`, die keinen Code des Programms aufruft (`string::join`, `string::fromUtf8`, `addAll`), sperrt einen ganzen Vektor als Argument nicht. Steht im Pfad des Arguments ein Bereich, sperrt er sein `shared`-Objekt auch dort lesend, bis die Methode endet (F-46). | Laufzeit |

R-5.17/e steht in Kapitel 8 (R-8.16; Entwurfsentscheidungen §17, „Benannte lokale Borrows“); R-5.17/g, /h, /l und /m in Kapitel 5, Abschnitt „Sperren für Pfade durch `shared`-Verweise“ (§24e, 16.12.2026; /l und /m §24m, 23.12.2026), R-5.17/n im Abschnitt „Sperren für Bereiche“ (§24m, 23.12.2026); R-5.17/m geändert und R-5.17/p ergänzt am 24.12.2026 (§24n); R-5.17/q ergänzt am 28.12.2026 (§24r), R-5.17/r am 29.12.2026 (§24w).

### R-5.23 Borrow-Methode

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-5.23/a | Eine Borrow-Methode gibt einen Borrow zurück, der von `this` ausgeht, etwa einen Ort `q` mit der Wurzel `this`. | angenommen, abgelehnt |
| R-5.23/b | Die Klasse von `q` ist ein Untertyp der Klasse des Ergebnisses. | abgelehnt |
| R-5.23/c | Ein veränderbarer Borrow als Ergebnis (`ref mut T`) verlangt eine `mut`-Methode. | abgelehnt |
| R-5.23/d | `return mut q;` steht nur in einer Methode mit dem Ergebnis `ref mut T`; sonst ist es ein Fehler (M54). | abgelehnt |
| R-5.23/e | Ein Borrow auf einen Parameter wird nicht zurückgegeben. | abgelehnt |
| R-5.23/f | Eine Variable, die einen solchen Borrow hält, darf zurückgegeben werden, ebenso ein Ort unter ihr: `ref`-Variable, Schleifenvariable, Teil einer Zerlegung, Daten einer Variante im `case`, Element einer lokalen Slice, Element einer Kette vor dem ersten `map` (V-13.6). | Laufzeit, abgelehnt |
| R-5.23/g | Ebenso ein Ergebnis `ref T`, dessen Empfänger von `this` ausgeht, und ein Ort darunter (V-13.6). | Laufzeit, abgelehnt |
| R-5.23/h | Eine Auswahl `b ? x : y` oder `x ?? y` geht von `this` aus, wenn beide Seiten es tun; `null` ist bei einem Ergebnis `ref T?` erlaubt, außer in einer statischen Methode. | Laufzeit, abgelehnt |
| R-5.23/i | Hinter einem `shared`-Verweis geht kein Borrow mehr von `this` aus, auch der Verweis selbst nicht (V-2). | abgelehnt |
| R-5.23/j | `return mut e;` verlangt für `e`, was ein `mut`-Argument verlangt: keine Auswahl, kein `null`, keine lesende Bindung. Eine veränderbare Variable mit kopierbarem Typ gibt ihren Ort zurück, keine Kopie, und der Ort hat genau den Typ des Ergebnisses (R-5.9/i). | Laufzeit, abgelehnt |
| R-5.23/k | Eine `case`-Bindung, die der Zweig setzt, ist ein eigener Wert des Zweigs und geht nicht mehr von `this` aus; das Objekt hinter einem `shared`-Verweis der Bindung zu ändern, auch mit `for (mut …)`, setzt sie nicht; für `return mut` ist eine `case`-Bindung nie ein Ort (R-8.24). | Laufzeit, abgelehnt |

R-5.23/a und /f bis /k stehen in Kapitel 5, Abschnitt 4.4 („Woher ein zurückgegebener Borrow kommt“, §24m, 23.12.2026), R-5.9/i bis /k und R-5.17/o im Abschnitt „Der Typ am Ort“ (24.12.2026).

### R-5.24 Borrow-Aufruf und Schreibrecht eines Ergebnisses

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-5.24/a | `ref T x = p.m(…);` bindet das Ergebnis; die Leihe gilt dem Empfänger `p` im Modus der Methode bis zum Blockende. | angenommen, abgelehnt |
| R-5.24/b | Ungebunden gilt die Leihe auf den Empfänger bis zum Ende der Anweisung (V-4). | abgelehnt |
| R-5.24/c | Ein Borrow-Ergebnis ist kein Wert mit Speichertyp und wird nicht verschoben. | abgelehnt |
| R-5.24/d | Unter einem Ergebnis `ref T` ist nichts schreibbar: keine `mut`-Methode (R-5.10), kein Feld und kein Element als Ziel (R-5.13), kein `mut`-Argument (R-5.9), kein `replace` oder `take` (R-5.7), kein `ref mut` und kein `for (mut …)` (R-5.17). | abgelehnt |
| R-5.24/e | R-5.24/d gilt auch durch Felder, Elemente, `?.`, `(…)`, `as` und für jeden Zweig von `b ? x : y` und `x ?? y`. | abgelehnt |
| R-5.24/f | Ein `shared`-Verweis auf dem Pfad beginnt einen eigenen Ort, wie bei Variablen (V-2), auch wenn das Ergebnis `ref T` selbst der Verweis ist (`T` steht für `shared C`); dessen Platz bleibt nur lesbar (F-33). | angenommen |
| R-5.24/g | Unter einem Ergebnis `ref mut T` und unter einem Ergebnis vom Typ `shared T` ist alles schreibbar, was unter einer Variablen dieser Art schreibbar wäre. | Laufzeit |
| R-5.24/h | Der Aufruf selbst ist kein Zuweisungsziel (R-8.19); ein Tupelelement darunter ist eines wie ein Feld (F-9). | abgelehnt, Laufzeit |
| R-5.24/i | `ref` bindet ein Ergebnis `ref T` oder `ref mut T`, `ref mut` nur ein Ergebnis `ref mut T` (F-6) oder das Objekt hinter einem Ergebnis `ref T`, bei dem `T` für `shared C` steht (F-33), jeweils auch jeden Ort darunter aus Feldern, Elementen und Tupelelementen, auch hinter einem weiteren solchen Ergebnis. | angenommen, Laufzeit |
| R-5.24/j | Das ist dasselbe, wie das Ergebnis zu binden und dann den Ort darunter; ein `?.` auf dem Pfad macht ihn zu keinem Ort für `ref mut`. | abgelehnt |
| R-5.24/k | Die Leihe einer solchen Bindung gilt dem Empfänger bis zum Blockende; ist er ein `shared`-Objekt, wird seine Sperre ab der Bindung so lange gehalten. | Laufzeit, abgelehnt |
| R-5.24/l | Geht der Borrow von einem Zwischenwert aus (`ref B x = k.other().get();`), ist die Bindung ein Fehler: Der Zwischenwert ist am Ende der Anweisung freigegeben (V-7). | abgelehnt |
| R-5.24/m | Ebenso ist die Bindung eines Orts unter einem Zwischenwert ein Fehler (`ref i64 w = Box::make().ns[0];`), außer eine lesende Bindung, auf deren Pfad ein Wert vom Typ `shared T` liegt, etwa ein Ergebnis vom Typ `shared T` (`ref i64 w = s.both().id;`; für eine Auswahl R-5.17/q): Sie hält den letzten Verweis bis zum Blockende (R-5.17/g, F-16). `ref mut` bindet dort nicht. | abgelehnt, Laufzeit |
| R-5.24/n | Steht unter dem Ergebnis ein `shared`-Verweis auf dem Pfad, sperrt die Bindung auch das Objekt dahinter bis zum Blockende und hält es am Leben. | Laufzeit |
| R-5.24/o | Ein Bereich als `mut`-Argument (`f(mut v[0..2])`) leiht `v` veränderbar, solange der Aufruf läuft, und verlangt ein schreibbares `v`. | abgelehnt |
| R-5.24/p | Die Argumente eines direkt aufgerufenen Lambdas folgen denselben Regeln wie die einer Methode (R-10.17). | abgelehnt |
| R-5.24/q | Ein Ergebnis `ref mut T` mit kopierbarem Typ ist der Ort, keine Kopie; es kann gebunden, als `mut`-Argument übergeben, mit `replace` und `take` ersetzt oder Element von `for (mut …)` über `MutIterable` sein. | Laufzeit |
| R-5.24/r | Der Ort lebt so lange wie die Leihe auf den Empfänger; währenddessen kann der Empfänger weder wachsen noch schrumpfen. | abgelehnt |
| R-5.24/s | Ein Ergebnis `ref T` mit Grundtyp oder `string` bleibt eine Kopie. | Laufzeit |
| R-5.24/t | Direkt über ein Ergebnis `ref T` und über eine `ref`-Variable bleibt auch das Objekt hinter einem `shared`-Feld nur lesbar (`s.peek().leaf.bump();`); schreibbar ist eine Kopie des Verweises (F-10). | abgelehnt |

R-5.24/d bis /p stehen in Kapitel 5, Abschnitt „Schreibrecht eines Ergebnisses“ (15. und 16.12.2026, §24e), R-5.24/q bis /s im Abschnitt „Primitive Borrows“ (§24c).

### R-6.16 Sicherer Zugriff `?.` (Teil über Elemente und Bereiche)

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-6.16/a | Ein Element und ein Bereich hinter `?.` gehören zum Rest der Kette: `p?.v[i]` hat den Typ `T?`, `p?.v[a..b]` den Typ `Slice<T>?`, und danach geht die Kette weiter (`p?.items[0].n`). Das `?.` deckt nur `p` ab: Ein nullbarer Behälter und ein nullbares Element brauchen ein eigenes `?.` (F-34). | angenommen, abgelehnt, Laufzeit |
| R-6.16/b | Bei `null` laufen weder der Index noch eine Grenze noch, was danach steht. Eine Klammer beendet die Kette: `(p?.v)[i]` ist ein Fehler. | abgelehnt, Laufzeit |
| R-6.16/c | Der Wert vor `?.` steht fest, bevor ein Index oder eine Grenze dahinter läuft, und ist bis dahin lesend geliehen: Ändert der Index die Variable, ist das ein Fehler, ändert er das `shared`-Objekt, `BorrowError`. | abgelehnt, Laufzeit |

### R-6.17 Typ von `?.` (Teil über das Verschieben)

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-6.17/a | Ein `own`-Feld über `?.` ergibt einen Borrow `ref F?` und wird nicht verschoben: eine besitzende Variable, ein Ergebnis oder ein Zweig von `??` mit besitzendem Ziel ist ein Fehler (`Item? y = b?.item;`), auch hinter `as` und an einem Zwischenwert; `ref` bindet ihn (gefunden von `fuzz_mut.py` nach M59). | abgelehnt |
| R-6.17/b | Dasselbe gilt für ein eigenes Element hinter `?.` (`Item? y = b?.items[0];`; F-34). | abgelehnt |

### R-7.4 this

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-7.4/a | In Methoden, Konstruktoren, Destruktoren und `copy` bezeichnet `this` das aktuelle Objekt; statische Methoden haben kein `this`. | angenommen, abgelehnt |
| R-7.4/b | In einer Methode ohne `mut` ist `this` ein lesender Borrow. | abgelehnt |
| R-7.4/c | In einer `mut`-Methode, im Konstruktor, im Destruktor und in `copy` ist `this` ein veränderbarer Borrow. | Laufzeit |

### R-7.6 Ablauf der Erzeugung

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-7.6/a | Zuerst laufen die Feldinitialisierer der Klasse in Deklarationsreihenfolge, dann der Rumpf bis zum Ende der Anweisung auf seiner obersten Ebene, nach der jedes nicht nullbare Feld der Klasse gesetzt ist, dann der Basiskonstruktor, dann der Rest des Rumpfs. | angenommen, Laufzeit |
| R-7.6/b | Haben nach den Initialisierern schon alle Felder einen Wert, läuft der Basiskonstruktor vor der ersten Anweisung; ohne `: base(…)` läuft der parameterlose. | angenommen, Laufzeit |
| R-7.6/c | Die Argumente von `: base(…)` werden erst ausgewertet, wenn der Basiskonstruktor läuft; sie lesen Parameter und eigene Felder. | angenommen, Laufzeit |
| R-7.6/d | Die Variablen des Rumpfs sehen sie nicht. | abgelehnt |
| R-7.6/e | Während der Basiskonstruktor läuft, ist kein eigenes Feld geliehen, auch nicht an ein Argument; ein `string` aus einem Feld ist ein Wert und bleibt derselbe, wenn eine virtuelle Methode das Feld ändert. | abgelehnt, Laufzeit |
| R-7.6/f | Auch der ohne `: base(…)` gerufene Basiskonstruktor muss sichtbar sein (R-7.2). | abgelehnt |

### R-7.7 Vollständige Initialisierung

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-7.7/a | An jedem Ausgang des Konstruktors, am Ende und an jedem `return`, ist jedes nicht nullbare Feld ohne Initialisierer gesetzt; eine gleichnamige lokale Variable setzt das Feld nicht. | abgelehnt |
| R-7.7/b | Ein Weg, der mit `throw` oder `fail` endet, braucht nichts zu setzen. | Laufzeit |
| R-7.7/c | Ein `finally`-Block um ein `return` herum läuft noch vor dem Ende: Was er setzt, gilt an diesem `return` als gesetzt. | abgelehnt, Laufzeit |
| R-7.7/d | Ein Feld setzen auch ein Tupelziel, jeder Zweig von `switch`, `try` mit jedem `catch` und eine Zuweisung vor `break` in `while (true)`. | Laufzeit |
| R-7.7/e | In einem Feldinitialisierer sind nur die Felder der eigenen Klasse gesetzt, die weiter oben stehen und selbst einen haben; ein anderes Feld, ein Methodenaufruf auf `this` und `this` selbst sind ein Fehler (R-7.3). | angenommen, abgelehnt |
| R-7.7/f | Bevor der Basiskonstruktor gelaufen ist, auch in den Argumenten von `: base(…)`, ist ein geerbtes Feld weder lesbar noch schreibbar, und `this` ist nur der Zugang zu den eigenen Feldern. | abgelehnt |
| R-7.7/g | Ein `return` vor dem Basiskonstruktor ist ein Fehler. | abgelehnt |

### R-7.10 Kopierdeklaration (Teil über die Reihenfolge)

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-7.10/a | Eine Kopierdeklaration läuft nach denselben Schritten wie ein Konstruktor (R-7.6); an die Stelle des Basiskonstruktors tritt das `copy` der Basisklasse mit demselben `other`. | Laufzeit |

### R-7.16 Überladene Methoden

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-7.16/a | Methoden und Konstruktoren einer Klasse dürfen gleich heißen, wenn sich ihre Parameterlisten in der Zahl oder den Typen der Parameter unterscheiden. | angenommen |
| R-7.16/b | Varianten, die sich nur im Rückgabetyp unterscheiden, sind ein Fehler. | abgelehnt |
| R-7.16/c | Varianten, die sich nur in Besitzform oder Borrow-Markierung der Parameter unterscheiden (`own`, `mut`, `shared`, `weak`, auch `shared Foo?` neben `Foo?`), sind ein Fehler. | abgelehnt |
| R-7.16/d | Innerhalb eines Typs zählt die Form: `f(Foo[] x)` und `f(shared Foo[] x)` sind zwei Varianten. | Laufzeit |
| R-7.16/e | Eine statische und eine Instanzmethode dürfen nicht gleich heißen, auch wenn die andere geerbt oder abstrakt ist oder aus einem Mixin kommt. | abgelehnt |
| R-7.16/f | Die Regel gilt auch für die Methoden und Anforderungen eines Mixins untereinander. | abgelehnt |
| R-7.16/g | Geerbte und importierte Methoden zählen bei der Auflösung mit. | Laufzeit |
| R-7.16/h | Varianten, die sich nur in Namen, Reihenfolge, Zahl oder Schranken ihrer Typ-Parameter unterscheiden, sind ein Fehler, auch zwischen einer Klasse und ihrer Basisklasse (R-7.13) und bei Mixins (R-7.21). | abgelehnt |

### R-7.17 Auflösung

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-7.17/a | In Frage kommen alle sichtbaren Varianten mit dem Namen und der passenden Anzahl von Argumenten; passt keine, ist der Aufruf ein Fehler. | abgelehnt, Laufzeit |
| R-7.17/b | Rang 0 – genau: gleicher Typ, ein Literal mit seinem Standardtyp, Vektor oder Array an einer `Slice` mit demselben Elementtyp, `null` an einem nullbaren Typ, ein passendes Lambda. | Laufzeit |
| R-7.17/c | Rang 1 – Zahlanpassung: Ein Literal passt in einen anderen Zahltyp, oder ein Wert wird nach R-4.6 umgewandelt. | Laufzeit |
| R-7.17/d | Rang 2 – Upcast: Klasse an Basisklasse oder Mixin; Wert eines primitiven Typs oder `string` an `Equatable<T>`, `Comparable<T>` oder `Hashable`. | Laufzeit |
| R-7.17/e | Rang 3 – nullbar: `T` an `T?`, auch wenn dazu eine andere Umwandlung kommt. | Laufzeit |
| R-7.17/f | Bei gleichem Rang ist der speziellere Parametertyp besser: der, der sich automatisch in den anderen umwandeln lässt. Verglichen wird nach dem Einsetzen der Typargumente; gleiche Typen entscheiden nichts, und Vektoren und Tupel werden nicht nach ihren Teilen verglichen. | Laufzeit |
| R-7.17/g | Gewählt wird die Variante, die verglichen mit jeder anderen bei keinem Argument schlechter und bei mindestens einem besser ist. | Laufzeit |
| R-7.17/h | Bei Gleichstand gewinnt eine nicht-generische Variante gegen eine generische. Gleichstand heißt, dass keine der beiden bei einem Argument besser ist. | Laufzeit |
| R-7.17/i | Gibt es keine solche Variante, ist der Aufruf mehrdeutig und ein Fehler. | abgelehnt |
| R-7.17/j | Eine generische Variante, deren Typargumente sich nicht ableiten lassen, nicht erlaubt sind (eine Slice) oder eine Schranke nicht erfüllen, scheidet vor dem Vergleich aus, solange eine andere passt; sonst wird das Typargument oder die Schranke gemeldet und, wenn sich `T` nicht ableiten lässt, dass keine Variante passt. | abgelehnt, Laufzeit |
| R-7.17/k | `mut` steht am Argument genau dann, wenn der Parameter es verlangt; eine Variante, bei der das nicht stimmt, scheidet aus. | Laufzeit |
| R-7.17/l | An einen Parameter mit `own`, `shared` oder `weak` muss das Argument seinen Wert abgeben können, bei einer Auswahl jeder Zweig; ein normales Lambda kann es nie. Sonst scheidet die Variante aus. | Laufzeit |
| R-7.17/m | Bleibt wegen der Markierungen keine übrig, zählen alle wieder mit, und die Meldung nennt, was am Aufruf fehlt. | abgelehnt |
| R-7.17/n | Die Reihenfolge, in der die Varianten deklariert sind, ändert nichts. | Laufzeit |
| R-7.17/o | Ein Array- oder Tupel-Literal hat den schlechtesten Rang seiner Elemente, beliebig tief; `[]` passt genau. Passt ein Element nicht, passt das Literal nicht. | abgelehnt, Laufzeit |
| R-7.17/p | Bei `? :`, `??` und Klammern zählt zuerst der Typ des ganzen Ausdrucks ohne Zusammenhang, sonst der schlechteste Rang der Enden, bei `??` links ohne das `?` und ohne `null`. Passt ein Ende nicht, passt das Argument nicht. | abgelehnt, Laufzeit |
| R-7.17/q | Ein Lambda passt nur zu einem Funktionstyp mit genau seinen Parametertypen, in dessen Rückgabetyp sich sein Ergebnis umwandeln lässt; zwischen Funktionstypen gibt es keinen Rang. | abgelehnt, Laufzeit |
| R-7.17/r | Im Rumpf einer generischen Klasse passt zu einem Parameter vom Typ-Parameter `T` nur ein Wert vom Typ `T`. An die Mixins seiner Schranken passt ein solcher Wert mit Rang 2. | Laufzeit |
| R-7.17/s | Machen erst die Typargumente zwei Methoden einer generischen Klasse gleich, meint ein Aufruf die, die keine Anforderung eines Mixins erfüllt; sonst ist er mehrdeutig. | abgelehnt, Laufzeit |
| R-7.17/t | Ebenso scheidet eine Variante aus, deren `where`-Klausel der Empfänger nicht erfüllt. | abgelehnt, Laufzeit |
| R-7.17/u | Ein nullbarer Wert passt an einen anderen nullbaren Typ mit dem Rang, den die Umwandlung ohne das `?` hat. | Laufzeit |
| R-7.17/v | Die Auflösung hängt nur von den Köpfen ab: Eine Pflicht, die erst aus einem Rumpf entsteht (R-16.14), lässt keine Variante ausscheiden. | abgelehnt |
| R-7.17/w | Eine statische Methode verdeckt eine geerbte statische mit gleicher Parameterliste (R-7.16); ein Aufruf über die Unterklasse meint nur ihre eigene, auch wenn sich Markierungen oder Typ-Parameter unterscheiden. | abgelehnt, Laufzeit |

### R-7.26 Instanziierung (Teil über Aufrufe)

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-7.26/a | Beim Aufruf einer generischen Methode müssen die abgeleiteten Typargumente die Schranken ihrer Typ-Parameter erfüllen. | abgelehnt, Laufzeit |
| R-7.26/b | Beim Aufruf einer Methode mit `where`-Klausel müssen die Typargumente des Empfängers ihre Schranken erfüllen. | abgelehnt |

### R-7.28 Generische Methoden

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-7.28/a | Wo `shared` oder `weak` in einem Teil des Argumenttyps steht, gehört es zum abgeleiteten Typ: `shared P[]` für `T[]` ergibt `T = shared P`. | Laufzeit |
| R-7.28/b | Übernimmt der Parameter den Wert (`own T`, `own T?`), gehört `shared` zum abgeleiteten Typ: Ein `shared P` ergibt `T = shared P`. | Laufzeit |
| R-7.28/c | Ein nur geliehenes Argument vom Typ `shared P` nennt für den Parameter `T` den Typ `P`, neben einem anderen, das auf derselben Stufe `shared P` nennt, ebenfalls `shared P`. | Laufzeit |
| R-7.28/d | Importiert die Klasse des Arguments das Mixin des Parameters mit mehreren Typargumenten, nennt es einen Typ nur, wo sie alle denselben ergeben; die Reihenfolge der Importe zählt nicht. | abgelehnt, Laufzeit |
| R-7.28/e | Ein Lambda nennt seine Parametertypen und, wo ein Typ-Parameter im Rückgabetyp des Funktionsparameters steht, seinen Rückgabetyp. | Laufzeit |
| R-7.28/f | Ist der Parameter selbst vom Typ `T`, ist `T` der ganze Funktionstyp des Lambdas. | Laufzeit |
| R-7.28/g | `void` wird nie als Typargument abgeleitet. | abgelehnt |
| R-7.28/h | An `shared T` und `weak T` steht die Form am Parameter, auch unter `?`: `shared P` nennt `P`, `shared P?` nennt `P?`. An `weak T` passt kein Wert, der `null` sein kann; `weak T?` nimmt ihn. | abgelehnt, Laufzeit |
| R-7.28/i | Steht `T` für `shared P`, nimmt ein Parameter `T` auch ein eigenes Objekt: Es wird verschoben und geteilt. Ein nur geliehenes ist ein Fehler. | abgelehnt, Laufzeit |

### R-8.2 Von links nach rechts

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-8.2/a | Teilausdrücke werden von links nach rechts ausgewertet: die Operanden zweistelliger Operatoren, die Argumente eines Aufrufs, die Elemente von Array- und Tupel-Literalen und die Argumente von `new`. | Laufzeit |
| R-8.2/b | Bei einem Methodenaufruf wird zuerst der Empfänger ausgewertet, dann folgen die Argumente, dann der Aufruf selbst. | Laufzeit |
| R-8.2/c | In derselben Reihenfolge prüft der Compiler Verschieben und Leihen, auch wenn ein Tupel-Literal links seine Elementtypen von der rechten Seite nimmt. | abgelehnt |

### R-8.4 Zuweisung: Ziele und Reihenfolge

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-8.4/a | Bei `ziel = e;` laufen zuerst von links nach rechts der Aufruf oder die Auswahl am Anfang des Ziels, jeder Index und jede Grenze, jeweils einmal, dann `e`; danach wird der Ort bestimmt und geschrieben (in `a[i()].f = g();` also `i()`, dann `g()`). | Laufzeit |
| R-8.4/b | Bei `(a, b) = e;` wird zuerst `e` vollständig ausgewertet, dann werden die Ziele von links nach rechts zugewiesen. | Laufzeit |
| R-8.4/c | Die Teilausdrücke eines Ziels (Empfänger und Index) werden erst unmittelbar vor seinem Schreiben ausgewertet, nach `e` und nach den Zuweisungen an die Ziele davor: Mit `i32 i = 0;` schreibt `(i, a[i]) = (1, 42);` nach `a[1]`. | Laufzeit |
| R-8.4/d | `(a, b) = (b, a);` vertauscht die Werte, bei `own`-Werten mit zwei Moves. | Laufzeit |
| R-8.4/e | Ein Tupelziel steht nur links von `=`; `(a, b) += e;` ist ein Fehler. | abgelehnt |
| R-8.4/f | Ein Tupel-Literal auf der rechten Seite übernimmt die Elementtypen der Ziele: `(a, b) = (1, 2);` gilt für zwei `i8`. | angenommen |
| R-8.4/g | Dieselbe Variable oder derselbe Feldpfad kommt in einem Tupelziel nur einmal vor, auch nicht in zwei inneren Tupeln; `(x, x) = e;` ist ein Fehler. | abgelehnt |
| R-8.4/h | Elemente mit Index wie in `(a[i], a[j]) = (a[j], a[i]);` bleiben erlaubt und werden von links nach rechts zugewiesen. | Laufzeit |
| R-8.4/i | Ein Tupelelement darf Ziel sein: `(t.0, t.1) = (t.1, t.0);` vertauscht. | Laufzeit |
| R-8.4/j | Für Elementpfade gilt dasselbe wie für Feldpfade: Derselbe Pfad kommt nur einmal vor, und ein Pfad und sein Anfang (`(t, t.0) = e;`, `(t.0, t.0.1) = e;`) stehen nicht zusammen in einem Tupelziel. | abgelehnt |
| R-8.4/k | Bei `ziel = e;` wird der Ort erst nach `e` geprüft: Fehlt das Element, wird `IndexError` geworfen, ist sein Objekt gesperrt, `BorrowError`; `e` ist dann gelaufen, und sein Wert wird freigegeben. | Laufzeit |
| R-8.4/l | Der Wert geht an den Ort, den das Ziel nach `e` bezeichnet, also in den Behälter, der dann dort steht; nichts im Ziel läuft noch einmal. | Laufzeit |
| R-8.4/m | Eine Verbundzuweisung liest das Ziel vor `e`, rechnet mit diesem Wert und schreibt an den Ort, den das Ziel nach `e` bezeichnet (R-8.20). | Laufzeit |
| R-8.4/n | Beginnt das Ziel an einem Aufrufergebnis oder an einer Auswahl (`?:`, `??`), bleibt sein Anfang geliehen, bis `e` feststeht: Ändert `e` ihn, ist das bei eigenen Werten ein Fehler und bei einem `shared`-Objekt `BorrowError`. Ebenso während eines Index oder einer Grenze in jedem Pfad (R-8.4/q). | abgelehnt, Laufzeit |
| R-8.4/o | Verschiebt `e` die Variable, unter der das Ziel liegt, ist das Ziel nicht mehr gültig (R-5.3), auch bei `op=`. | abgelehnt |
| R-8.4/p | Setzt `e` diese Variable, während sie verengt ist, auf einen nullbaren Wert, in einem Lambda (R-6.13) oder mit `take` oder `replace` (R-6.11), ist das ein Fehler. | abgelehnt |
| R-8.4/q | Bei `a[i]` und `a[i..j]`, gelesen oder geschrieben, laufen Index und Grenzen, bevor der Behälter `a` bestimmt wird, für eigene und geteilte Objekte gleich; ein `string` ist ein Wert, wird vor dem Index gelesen und bleibt der alte. Beginnt ein anderer Behälter an einem Aufrufergebnis oder an einer Auswahl, bleibt sein Anfang geliehen, bis Index und Grenzen feststehen, wie bei R-8.4/n. | abgelehnt, Laufzeit |
| R-8.4/r | Verschiebt ein Index oder eine Grenze die Variable, aus der gelesen wird, oder hebt sie ihre Verengung auf, in einem Lambda oder mit `take` oder `replace`, ist das ein Fehler. | abgelehnt |
| R-8.4/s | Das Ziel einer Zuweisung leiht und sperrt nichts, während die rechte Seite läuft, außer an seinem Anfang nach R-8.4/t; erst beim Schreiben muss das Objekt frei sein. | Laufzeit |
| R-8.4/t | Beginnt das Ziel an einem Ergebnis `ref mut T` oder an einer Auswahl, ist das Objekt dort bis dahin lesend gesperrt. | Laufzeit |
| R-8.4/u | Ersetzt die rechte Seite einen `shared`-Verweis auf dem Pfad des Ziels, wird das alte Objekt frei, sobald sein letzter Verweis verschwindet, nicht erst am Ende der Anweisung (F-29). | Laufzeit |
| R-8.4/v | Ob eine Variable in den Teilausdrücken eines Tupelziels zugewiesen, verfügbar und verengt ist, richtet sich nach dem Zustand nach `e` und nach den Zuweisungen an die Ziele davor: `(s, a[s.length]) = (null, 1);` ist auch bei verengtem `s` ein Fehler. | abgelehnt, Laufzeit |
| R-8.4/w | In einem geschachtelten Tupelziel wie `((x, y), z) = e;` gilt die Reihenfolge von links nach rechts über alle Ebenen (24.12.2026). | Laufzeit |
| R-8.4/x | `replace(mut ziel, e)` wertet wie `ziel = e;` zuerst die Aufrufe und Indizes des Ziels aus, einmal, dann `e`, bestimmt danach den Ort und tauscht; der alte Wert ist der, der dann am Ort steht. `take(mut ziel)` wertet das Ziel ebenso einmal aus. | Laufzeit |
| R-8.4/y | Alle Aufrufe, Indizes und Grenzen eines Pfads laufen, bevor ein Teil davon geprüft wird: `v[9].ns[a / b]` meldet bei `b == 0` die Division und nicht das fehlende Element. | Laufzeit |
| R-8.4/z | Ein Bereich mitten im Pfad (`x.ns[0..2][i()]`) ist beim Übersetzen ab seinen Grenzen geliehen: Ändert ein Index dahinter die Quelle eines eigenen Werts, ist das ein Fehler. | abgelehnt |

Entscheidungen: §21 (R-8.4 präzisiert am 8. und 14.12.2026) und §24e (16.12.2026); der Anfang vor einem Index (R-8.4/n und /q) ergänzt am 24.12.2026; „erst rechnen, dann den Ort bestimmen“ (R-8.4/a, /k bis /n, /q bis /u und /x bis /z) §24n (24.12.2026). R-8.4/s bis /u stehen in Kapitel 5, Abschnitt „Ziele von Zuweisungen“.

### R-8.8 `++` und `--`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-8.8/a | `++` und `--` gibt es für Ganzzahlen; ihr Operand ist eine Variable, ein Feld oder ein Element. | abgelehnt |
| R-8.8/b | `i++` liefert den alten, `++i` den neuen Wert; beide dürfen in Ausdrücken stehen. | Laufzeit |
| R-8.8/c | Der Operand wird nur einmal ausgewertet. | Laufzeit |
| R-8.8/d | Für den Überlauf gilt R-4.14. | Laufzeit |
| R-8.8/e | Für den Operanden gelten dieselben Einschränkungen wie für ein Zuweisungsziel (R-8.19, F-3). | abgelehnt |
| R-8.8/f | Eine nullbare Variable ist Operand nur, solange sie verengt ist (R-6.23), und bleibt es danach (R-6.11). | abgelehnt, Laufzeit |

### R-8.18 const

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-8.18/a | Eine `const`-Variable wird bei der Deklaration gesetzt und danach nie wieder zugewiesen. | abgelehnt |
| R-8.18/b | `const` gilt tief: Über eine `const`-Variable werden keine `mut`-Methoden aufgerufen (Ausnahme: /g). | abgelehnt |
| R-8.18/c | Über eine `const`-Variable werden keine Felder gesetzt (Ausnahme: /g). | abgelehnt |
| R-8.18/d | Eine statische Konstante ist an jeder Stelle konstant: `K::SIZES[0] = 4;`, `K::SIZES.push(4);` und `f(mut K::LIMIT)` sind Fehler, ebenso in der Klasse und ihren Unterklassen unter dem einfachen Namen (`LIMIT = 8;`, `LIMIT++;`; 30.12.2026). | abgelehnt |
| R-8.18/e | Das gilt auch über Elemente und Felder darunter: `t.v = 7;`, `t.0.v = 7;` und `t.v.bump();` sind Fehler (F-1), auch durch einen `shared`-Verweis in einem Element oder Feld; die Ausnahme /g gilt nur für die Variable selbst. | abgelehnt |
| R-8.18/f | Aus einer `const`-Variable darf verschoben werden; der neue Besitzer bestimmt, ob das Objekt veränderbar ist (F-5). | Laufzeit |
| R-8.18/g | Bei einer `const`-Variable, die ein geteiltes Objekt oder einen geteilten Wert hält, ist nur der Verweis konstant: Er wird nicht neu zugewiesen, das Objekt dahinter bleibt veränderbar (V-8). | Laufzeit, abgelehnt |
| R-8.18/h | `const i32 x;` ohne Initialisierer ist ein Fehler, auch im Kopf von `for` (24.12.2026). | abgelehnt |

Entscheidungen: §14 (`const` gilt tief), §24e (Elemente einer `const`-Variable), §24f (F-1, F-5; 17.12.2026), §24l (`const shared`; 22.12.2026).

### R-8.19 Zuweisungen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-8.19/a | Zuweisungen sind Anweisungen und stehen sonst nur im Kopf einer `for`-Schleife. | abgelehnt |
| R-8.19/b | Ziel ist eine Variable, ein Feld, ein Element eines Arrays oder Vektors, ein Tupelelement oder ein Tupel aus Zielen, auch geschachtelt. | Laufzeit |
| R-8.19/c | Ein Ort über `?.` ist kein Ziel (R-6.16), auch nicht mit einem Element oder Bereich dahinter; er ist auch kein `mut`-Argument und lässt sich nicht mit `ref mut` binden. | abgelehnt |
| R-8.19/d | Der Wert wird nach Kapitel 4 umgewandelt; für Besitz gilt Kapitel 5. | angenommen |
| R-8.19/e | Eine Zuweisung an einen String-Index ist ein Fehler. | abgelehnt |
| R-8.19/f | Eine Zuweisung an eine `const`-Variable ist ein Fehler. | abgelehnt |
| R-8.19/g | Eine Zuweisung an einen gewöhnlichen Parameter ist ein Fehler. | abgelehnt |
| R-8.19/h | Eine Zuweisung an eine `ref`-Variable ohne `mut` ist ein Fehler. | abgelehnt |
| R-8.19/i | Eine Zuweisung an eine Schleifenvariable ohne `mut` ist ein Fehler. | abgelehnt |
| R-8.19/j | Eine Zuweisung an eine lokale Slice nach ihrer Deklaration ist ein Fehler. | abgelehnt |
| R-8.19/k | Eine Zuweisung an einen Aufruf ist ein Fehler. | abgelehnt |
| R-8.19/l | Ein gewöhnlicher Parameter (ohne `mut` und `own`) ist nur lesbar, auch ein primitiver. | abgelehnt |
| R-8.19/m | Ein `mut`-Parameter mit kopierbarem Typ (R-5.26) ist schreibbar, und jede Zuweisung wirkt am Ort des Aufrufers. | Laufzeit |
| R-8.19/n | Der Aufrufer sieht den zuletzt zugewiesenen Wert auf jedem Weg aus dem Aufruf, auch nach einem `return` mitten im Rumpf und nach einer Exception. | Laufzeit |
| R-8.19/o | Ein `mut`-Parameter mit einem Typ, der nicht kopierbar ist (Objekt, Vektor, Array, Funktionswert, Enum mit Daten, Tupel mit einem solchen Teil), auch nullbar (`T?`, F-2), ändert das Objekt über seine Felder und `mut`-Methoden; das Objekt selbst lässt sich nicht ersetzen, auch nicht durch `null` (R-5.12). | Laufzeit, abgelehnt |
| R-8.19/p | Ein `own`-Parameter ist schreibbar und gehört der Methode. | angenommen |
| R-8.19/q | Das Argument zu einem `mut`-Parameter ist ein schreibbarer Ort: eine Variable, ein Feld, ein Element oder ein Aufruf mit dem Ergebnis `ref mut T`, zu einem Parameter `mut C` auch ein Aufruf mit dem Ergebnis `ref T`, bei dem `T` für `shared C` steht (F-33). | Laufzeit, abgelehnt |
| R-8.19/r | Zu einem Parameter `mut Slice<T>` darf auch ein Bereich einer schreibbaren Quelle stehen; er leiht die Quelle für die Dauer des Aufrufs veränderbar. | Laufzeit |
| R-8.19/s | Für primitive Orte gelten dieselben Regeln für überlappende Borrows wie für Objektorte (R-5.10). | abgelehnt |
| R-8.19/t | Liegt der Ort eines `mut`-Arguments in einem `shared`-Objekt, ist dieses für den Aufruf schreibend gesperrt. | Laufzeit |
| R-8.19/u | Ein Zwischenwert ist kein Ort: Ein Literal, ein Rechenausdruck, `new C()` und ein Aufruf, dessen Ergebnis weder `ref T` noch `ref mut T` ist, sind als `mut`-Argument ein Fehler, auch wenn der Aufruf einen `shared`-Wert liefert. | abgelehnt |
| R-8.19/v | Ein Ziel, das nur aus Elementen und Indizes unter einem Zwischenwert besteht, ist ein Fehler (`(1, 2).0 = 5;`, `[1, 2][0] = 5;`), weil die Zuweisung verloren ginge. | abgelehnt |
| R-8.19/w | Das Objekt in einem Zwischenwert ist ein Ort: `new B().bump();` und `make().id = 5;` bleiben erlaubt. | angenommen |
| R-8.19/x | Unter einem Ergebnis `ref T` ist nichts schreibbar (Kapitel 5, „Schreibrecht eines Ergebnisses“). | abgelehnt |
| R-8.19/y | Eine Schleifenvariable ohne `mut` ist nur lesbar, auch bei einem Grundtyp und auch in `for (T x : mut c)`: `x = v;`, `x++` und `f(mut x)` sind Fehler. | abgelehnt |
| R-8.19/z | In `for (mut T x : mut c)` ist `x` schreibbar, und jede Zuweisung wirkt am Element, auf jedem Weg aus dem Durchlauf. | Laufzeit |
| R-8.19/aa | `ref mut T x = mut ort;` ist schreibbar: `x = v;`, `x += v;`, `x++` und `f(mut x)` ändern den Ort, auch wenn der Block mit einer Exception endet. | Laufzeit |
| R-8.19/ab | `ref T x = ort;` bleibt nur lesbar. | abgelehnt |
| R-8.19/ac | Mit einem Typ, der nicht kopierbar ist, auch nullbar (`T?`, F-2), ändert eine `ref mut`-Variable das Objekt über seine Felder und `mut`-Methoden; ersetzen lässt es sich nicht, auch nicht durch `null` (R-5.12). | Laufzeit, abgelehnt |
| R-8.19/ad | Ein Aufruf ist kein Zuweisungsziel, auch nicht mit dem Ergebnis `ref mut T`: `counts.at(key) += 1;` ist ein Fehler. | abgelehnt |
| R-8.19/ae | Der Ort wird zuerst gebunden (`ref mut i64 n = mut counts.at(key); n += 1;`) oder als `mut`-Argument übergeben (`inc(mut counts.at(key))`). | Laufzeit |
| R-8.19/af | In generischem Code gilt R-8.19/m für `mut T x` mit jedem kopierbaren Typargument: Was `f(mut x)` ändert, steht danach am Ort des Aufrufers. | Laufzeit |
| R-8.19/ag | Eine Schleifenvariable über eine Kette und der Name eines Teils sind nur lesbar, auch wenn sie den Wert besitzen; verschieben lassen sie sich (R-13.113, R-13.116). | abgelehnt, Laufzeit |
| R-8.19/ah | `mut shared P x` ist der Ort des Verweises: `x = e;` und `replace(mut x, e)` ersetzen den Verweis des Aufrufers und nicht das Objekt. | Laufzeit |
| R-8.19/ai | Das Ergebnis von `as` ist ein Borrow oder `null` und kein Ort für `replace` und `take`. | abgelehnt |
| R-8.19/aj | Ein Tupelelement unter einer Auswahl ist nur dann ein Ziel, ein `mut`-Argument und ein Ort für `replace`, wenn jeder Zweig geteilt ist; die Änderung trifft dann das gewählte Tupel. `(c ? u : w).1 = 7;` mit eigenem `u` und geteiltem `w` ist ein Fehler, `(c ? u : w).0.n = 7;` nicht (F-44). | abgelehnt, Laufzeit |

Entscheidungen: §21 (R-8.19 präzisiert am 8.12.2026), §24c (primitive Orte, M40), §24e (Tupel als Orte und Zwischenwerte, 15.12.2026).

### R-8.20 Verbundzuweisung

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-8.20/a | `x op= e;` bedeutet `x = x op e;`, wobei die Teilausdrücke von `x` nur einmal ausgewertet werden. | Laufzeit |
| R-8.20/b | Das Ergebnis von `x op e` muss sich automatisch in den Typ von `x` umwandeln lassen. | abgelehnt |
| R-8.20/c | Eine nullbare Variable `x` muss verengt sein (R-6.23); danach ist sie es wieder, auch wenn `e` die Verengung aufhebt (R-6.11). | abgelehnt, Laufzeit |

### R-8.23 for-each (Teile über Orte)

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-8.23/a | `c` wird für die ganze Schleife lesend geliehen; `x` ist ein lesender Borrow auf das Element (Grundwerte und Strings: eine Kopie) und nur lesbar. | abgelehnt |
| R-8.23/b | Mit `for (mut T x : mut c)` sind Sammlung und Element veränderbar geliehen. | Laufzeit |
| R-8.23/c | Mit einem kopierbaren Typ als `T` ist `x` der Ort des Elements: Jede Zuweisung an `x` wirkt am Element, auf jedem Weg aus dem Durchlauf. | Laufzeit |
| R-8.23/d | Über einen `string` ist `for (mut char ch : mut s)` ein Fehler: Seine Zeichen sind keine Orte. | abgelehnt |
| R-8.23/e | Während der Schleife kann `c` nicht wachsen oder schrumpfen. | abgelehnt |
| R-8.23/f | Bei der Zerlegung mit `mut` über ein festes Array, einen Vektor oder eine Slice aus Tupeln ist ein Teil mit `mut` der Ort seines Elements (kopierbarer Typ) oder ein `ref mut`-Borrow; Teile ohne `mut` bleiben lesend. | Laufzeit, abgelehnt |
| R-8.23/g | `mut` vor einem Teil verlangt `mut` vor der Quelle. | abgelehnt |
| R-8.23/h | Über eine Kette, über Einträge, über eine Klasse mit `Iterable` oder `MutIterable` und in einem zerlegenden Lambda-Parameter ist `mut` ein Fehler. | abgelehnt |
| R-8.23/i | `for (mut T x : c)` ohne `mut` vor der Quelle ist ein Fehler. | abgelehnt |
| R-8.23/j | Über Elemente einer Sammlung von einem nicht kopierbaren Typ `T` ist eine Schleifenvariable und ein Teil einer Zerlegung mit dem Typ `shared T` ein Fehler; über Elemente vom Typ `shared T` hält eine Schleifenvariable dieses Typs einen eigenen Verweis. | Laufzeit, abgelehnt |
| R-8.23/k | In `for (mut T x : mut c)` ist `T` bei einem kopierbaren Elementtyp genau dieser Typ (R-5.9/i). | abgelehnt |
| R-8.23/l | `own` vor `T` oder vor einem Teil der Zerlegung ist ein Fehler (entschieden am 23.12.2026). | abgelehnt |
| R-8.23/m | Ein Teil einer Zerlegung vom Typ `shared T` über einem Element dieses Typs hält einen eigenen Verweis und sperrt nichts, auch über eine Kette; ein Teil `T x` leiht das Objekt und sperrt es für den Durchlauf lesend. | Laufzeit, abgelehnt |

Nur die Teile von R-8.23 über Orte; die Quellen der Schleife und die Zerlegung ohne `mut` stehen im Kapitel.

### R-8.24 switch (Teil über Bindungen, Leihe des Gegenstands und Konstanten)

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-8.24/a | Ein Zweig, dessen Marken mindestens einen Borrow binden, leiht den Gegenstand lesend bis zum Ende des Zweigs, wie `ref` (R-5.17/d): Zuweisen, Verschieben, `replace`, ein `mut`-Argument und eine Methode mit `mut` auf den Gegenstand oder einen Anfang davon sind dort ein Fehler. | abgelehnt |
| R-8.24/b | Die Leihe gilt bis zum Ende des Zweigs, nicht bis zur letzten Verwendung einer Bindung (R-5.17/f). | abgelehnt |
| R-8.24/c | Ein Zweig ohne Bindung oder nur mit Kopien (primitive Werte und `string`) leiht nichts: Er darf den Gegenstand verändern, auch wenn ein anderer Zweig desselben `switch` einen Borrow bindet. Die Kopie behält dabei ihren Wert. | Laufzeit |
| R-8.24/d | Liegt der Gegenstand in einem geteilten Objekt (unter einer `shared`-Variable oder hinter einem `shared`-Verweis auf dem Pfad, R-5.17/g), ist es für den Zweig lesend gesperrt: Schreiben über einen anderen Halter ist ein `BorrowError`. Die Sperre endet mit dem Zweig auf jedem Weg. | Laufzeit |
| R-8.24/e | Ist der Gegenstand kein Ort, lebt sein Wert bis zum Ende des `switch`; die Bindungen bleiben so lange gültig. | Laufzeit |
| R-8.24/f | Derselbe Name steht nicht zweimal in einer Marke. | abgelehnt |
| R-8.24/g | Eine Konstante ist eine Marke, wenn ihr vereinbarter Typ sich von selbst in den Typ des `switch` umwandelt; ob ihr Wert hineinpasst, zählt nicht. | Laufzeit, abgelehnt |
| R-8.24/h | Ist der Gegenstand eine Auswahl (`b ? x : y`, `x ?? y`) oder ein Ergebnis `ref T` auf einer Auswahl, gilt R-8.24/a beim Übersetzen für beide Seiten; zur Laufzeit ist nur das Objekt gesperrt, aus dem der Gegenstand kommt (F-28). | abgelehnt, Laufzeit |
| R-8.24/i | Eine Bindung mit kopierbarem Typ darf der Zweig setzen, auch in einem Element, als `mut`-Argument, mit `ref mut`, `replace` und `take`; der Wert des Enums bleibt, wie er ist. Eine Bindung jedes anderen Typs ist kein Ziel. | Laufzeit, abgelehnt |
| R-8.24/j | Ein Minuszeichen steht in einer Marke nur vor einer Zahl, nicht vor einem Zeichen oder String (24.12.2026). | Laufzeit, abgelehnt |
| R-8.24/k | Ein Interpolationsliteral ist keine Marke, auch nicht ohne Platzhalter (24.12.2026). | abgelehnt |

Nur diese Teile von R-8.24; doppelte Marken, Vollständigkeit und gleiche Bindungen mehrerer Marken stehen im Kapitel. Entscheidungen: §24k (F-24, 22.12.2026), §24l (22.12.2026).

### R-8.27 Unerreichbarer Code

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-8.27/a | Eine Anweisung direkt nach einer, die nicht normal endet, ist unerreichbar; der Compiler meldet eine Warnung und übersetzt das Programm. | angenommen |
| R-8.27/b | In unerreichbarem Code prüft der Compiler Namen und Typen, nicht die Regeln für Besitz und Leihen (F-13). | angenommen |

Entscheidung: §24f (F-13, 17.12.2026).

### R-9.13 Konstruktoren und Exceptions

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-9.13/a | Wirft ein Konstruktor oder eine Kopierdeklaration, laufen die Destruktoren der Basisklassen, deren Konstruktor fertig war; der Destruktor der Klasse selbst läuft nicht. | Laufzeit |
| R-9.13/b | Danach werden alle schon gesetzten Felder freigegeben, die der Unterklassen zuerst, auch wenn der Basiskonstruktor wirft. | Laufzeit |

### R-10.18 Überladen mit Lambdas

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-10.18/a | Ein Lambda passt mit Rang 0, wenn es nach R-10.14 zum Parametertyp passt; sonst kommt die Variante nicht in Frage. | abgelehnt, Laufzeit |
| R-10.18/b | Varianten mit gleichen Parametertypen des Funktionstyps unterscheiden sich daran, in welchen Rückgabetyp sich das Ergebnis umwandeln lässt. | Laufzeit |
| R-10.18/c | Passt das Lambda zu mehreren, ist der Aufruf mehrdeutig. | abgelehnt |
| R-10.18/d | Ein Fehler im Rumpf, der bei jeder Variante bleibt, wird als solcher gemeldet, nicht als Fehler in der Wahl. | abgelehnt |
| R-10.18/e | Leitet eine Variante einen Typ-Parameter aus dem Rückgabetyp ab, passt ein Lambda mit Rückgabewert nicht zu einem Funktionstyp mit `void` und umgekehrt. | Laufzeit |

### R-13.1 Aufbau

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.1/a | Die Bibliothek besteht aus den Paketen `cres.core`, `cres.text`, `cres.fmt`, `cres.collections`, `cres.io`, `cres.env`, `cres.encoding`, `cres.hash`, `cres.iter`, `cres.json`, `cres.math`, `cres.native`, `cres.net`, `cres.process`, `cres.random`, `cres.sync`, `cres.time` und `cres.tls`. Ein Typ daraus lässt sich mit `using` einbinden, ohne dass ein Eintrag in `cres.yaml` nötig ist. | angenommen |
| R-13.1/b | Die Typen von `cres.core` sind ohne `using` sichtbar: die Exceptions, die Mixins `Equatable`, `Comparable`, `Hashable`, `Iterable`, `MutIterable` und `SortedIterable`, die Schranke `Copyable` und `Seq`. | Laufzeit |
| R-13.1/c | Der Besitzer `cres` ist reserviert: Kein anderes Projekt kann Pakete unter diesem Namen veröffentlichen. | keine: Ein Test aus einer Datei hat keinen Besitzer und veröffentlicht nichts; den reservierten Namen prüft R-11.17 |
| R-13.1/d | Von einer Klasse der Bibliothek, die nur statische Member hat (`Env`, `Dir`, `Process`, `Math`), gibt es keine Objekte: `new` ist ein Fehler. Als Typ lässt sich der Name verwenden, eine Variable `Math? m` kann aber nur `null` enthalten. | abgelehnt, Laufzeit |
| R-13.1/e | Von einer Klasse der Bibliothek, die nur statische Member hat, lässt sich nicht ableiten. | abgelehnt |

### R-13.2 Version

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.2/a | Die Pakete unter `cres` werden mit dem Compiler ausgeliefert und tragen dessen Version. | keine: Eigenschaft der Auslieferung, die ein Programm nicht beobachten kann |
| R-13.2/b | Solange die Version des Compilers mit 0 beginnt, dürfen sich die Schnittstellen der Bibliothek ohne neue Hauptversion ändern. | keine: Regel für spätere Versionen; ein Programm sieht nur eine |
| R-13.2/c | Zur Schnittstelle der Bibliothek gehört, was diese Spezifikation nennt. Ein anderes `public`-Member im Quelltext der Bibliothek kann jederzeit entfallen. | keine: Sie sagt, was später entfallen darf; welche Member es gibt, prüfen deren eigene Regeln |

### R-13.3 Methoden an eingebauten Typen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.3/a | Jeder Zahltyp, `byte`, `char`, `bool` und `string` hat eingebaute Methoden, die man am Wert aufruft (`n.toString()`). Der Wert darf eine Variable, ein Literal, ein Feld, ein Element, ein Ergebnis oder ein geklammerter Ausdruck sein. | Laufzeit |
| R-13.3/b | Statische Member eines eingebauten Typs stehen hinter `::` am Typ: Methoden wie `i32::parse(s)` und `string::join(sep, parts)`, Konstanten wie `i64::MAX` und `f64::NAN`. | Laufzeit |
| R-13.3/c | Andere Member, als die Abschnitte 3 und 29 für den Typ nennen, hat ein eingebauter Typ nicht: `n.isLetter()` mit einem `i64` und `byte::MAX` sind Fehler. | abgelehnt |
| R-13.3/d | Die eingebauten Methoden gehören zum Wert des Typs selbst. An einem Wert vom Typ `i64?`, der nicht auf `null` geprüft ist, und an einem Wert vom Typ-Parameter `T` ohne passende Schranke ist `x.toString()` ein Fehler. | abgelehnt |

### R-13.4 Fehler

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.4/a | Ungültige Eingaben, die ein Programm erwarten muss, melden die Bibliotheken mit einer Exception, die sich fangen lässt: Text, der keine Zahl ist (auch der leere), mit `FormatException`, eine fehlende Datei mit `IOException`. | Laufzeit |
| R-13.4/b | Gibt es eine Variante, deren Name mit `try` beginnt (`i64::tryParse`), liefert sie in denselben Fällen `null` statt der Exception und sonst denselben Wert. | Laufzeit |
| R-13.4/c | Ein Index kleiner als 0, gleich der Länge oder darüber ist in beiden Modi der Programmfehler `IndexError`. Kein `catch` fängt ihn, und das Programm endet mit Exit-Code 2. | Laufzeit |
| R-13.4/d | `at` mit einem Schlüssel, den die Map nicht enthält, ist ein Programmfehler: Kein `catch` fängt ihn, und das Programm endet mit Exit-Code 2. | Laufzeit |
| R-13.4/e | Der Programmfehler bei einem fehlenden Schlüssel heißt `IndexError`, bei `Map` wie bei `SortedMap`. | Laufzeit |
| R-13.4/f | Eine Methode ohne `try` im Namen liefert für ungültigen Text nur dann `null` oder ein Feld `error`, wenn ihre eigene Regel es sagt, so `IpAddress::parse` und `CommandLineParser.parse`. | Laufzeit |
| R-13.4/g | Ein unerlaubter Zahlenwert als Argument ist eine `ArgumentException`, wo die Regel der Funktion es sagt, etwa bei `Fmt::fixed(x, -1)`. Sonst ist er ein Programmfehler. | Laufzeit |

### R-13.5 Exceptions

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.5/a | `cres.core` enthält `FormatException`, `IOException` und `ArgumentException`, jede direkt von `Exception` abgeleitet. `catch (Exception e)` fängt alle drei, ein `catch` mit einer von ihnen keine der beiden anderen. | Laufzeit |
| R-13.5/b | `FormatException` meldet ungültigen Text beim Einlesen, etwa bei `i64::parse`. | Laufzeit |
| R-13.5/c | `IOException` meldet Fehler bei Dateien und Verzeichnissen. Ihr Feld `path` enthält den betroffenen Pfad, und `message` nennt ihn; der übrige Wortlaut ist offen. | Laufzeit |
| R-13.5/d | `ArgumentException` meldet ein ungültiges Argument, das kein Programmfehler ist, etwa eine Basis außerhalb von 2 bis 36. Sie lässt sich fangen. | Laufzeit |
| R-13.5/e | Die drei Klassen haben die Felder `message`, `cause` und `suppressed` von `Exception`. | Laufzeit |
| R-13.5/f | Programme können die drei Klassen werfen und von ihnen ableiten. `FormatException` und `ArgumentException` haben den Konstruktor `(string message)`, `IOException` hat `(string message, string path)`; einen mit `cause` gibt es nicht. (F-85, offen) | Laufzeit |

### R-13.6 Equatable

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.6/a | `Equatable<T>` ist ein Mixin mit der Anforderung `bool equals(T other)`. Eine Klasse, die es importiert und die Anforderung nicht erfüllt, ist ein Fehler. | abgelehnt, Laufzeit |
| R-13.6/b | Das Ergebnis von `equals` ist `nodiscard`, auch wenn die Klasse den Zusatz nicht wiederholt: `discard a.equals(b);` ist ein Fehler. | abgelehnt |
| R-13.6/c | `a == b` ist `a.equals(b)`, und `a != b` ist das Gegenteil davon. Je Vergleich läuft `equals` einmal, mit dem linken Operanden als Empfänger und dem rechten als Argument. Beide sind dabei gesperrt: Ändert `equals` eines der Objekte über einen anderen Verweis, ist das der Programmfehler `BorrowError`. | Laufzeit |
| R-13.6/d | Kann ein Operand `null` sein, ist `a == b` ein Fehler. Erlaubt ist nur der Vergleich mit `null`, und der ruft `equals` nicht auf. | abgelehnt |
| R-13.6/e | `==` und `!=` gehen auch an einem Wert, dessen statischer Typ selbst ein Mixin ist, das `Equatable<T>` ist oder importiert. (F-86, offen) | Laufzeit |
| R-13.6/f | Importiert eine Klasse `Equatable` mit mehreren Typargumenten, ruft generischer Code mit `T : Equatable<T>` die Fassung zu seinem `T` auf, über `a.equals(b)` wie über `a == b`. | Laufzeit |
| R-13.6/g | Auch `contains` und `indexOf` eines Vektors, `Set`, `Map`, `Vectors::equals` und `==` von Tupeln rufen die Fassung auf, die `Equatable<T>` für den Elementtyp `T` erfüllt, nie eine zu einem anderen Typargument. | Laufzeit |
| R-13.6/h | Für `compareTo`, `less` und `hash` gilt dasselbe: Generischer Code und die Bibliothek (`sort`, `SortedSet`, `Set`) rufen die Fassung auf, die `Comparable<T>` bzw. `Hashable` erfüllt, nicht die zu einem anderen Typargument und keine gleichnamige Überladung. | Laufzeit |
| R-13.6/i | Primitive Typen, `string`, Enums ohne Daten und Tupel, deren Elemente `Equatable` erfüllen, erfüllen `Equatable` von selbst und sind gleich, wenn ihr Wert gleich ist. Strings vergleichen ihre Skalarwerte ohne Normalisierung, `-0.0` ist gleich `0.0`, und ein Tupel mit NaN ist sich mit `==` selbst nicht gleich. | Laufzeit |
| R-13.6/j | `equals` von `f32` und `f64` ist der Vergleich nach IEEE 754 wie `==`: Zwei NaN sind nicht gleich, auch in generischem Code und in `Vectors::equals`. (F-86, offen) | Laufzeit |
| R-13.6/k | Kein anderer Typ erfüllt `Equatable` von selbst: ein Vektor, ein Funktionswert, ein Enum mit Daten, eine Klasse ohne den Import und `weak X` nicht, ebenso wenig ein Tupel mit einem solchen Element. Als Typargument für `T : Equatable<T>` sind sie ein Fehler. | abgelehnt |
| R-13.6/l | Erfüllt `X` `Equatable`, erfüllt `shared X` es auch. Verglichen wird das Objekt und nicht der Verweis: Zwei verschiedene Objekte mit gleichem Inhalt sind in `Set<shared X>` ein Element. | Laufzeit |

### R-13.7 Comparable

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.7/a | `Comparable<T>` importiert `Equatable<T>` und verlangt zusätzlich `i32 compareTo(T other)`. Fehlt der Klasse `equals` oder `compareTo`, ist der Import ein Fehler; erfüllt sie beides, gehen auch `==` und die Schranke `Equatable<T>`. | abgelehnt, Laufzeit |
| R-13.7/b | `compareTo` ist `nodiscard`, `less` nicht: `discard a.compareTo(b);` ist ein Fehler, `discard a.less(b);` nicht. Ein Aufruf von `less` als Anweisung ohne `discard` ist ein Fehler. | abgelehnt, Laufzeit |
| R-13.7/c | `less` kommt mit Rumpf aus dem Mixin und ist genau dann wahr, wenn `compareTo` kleiner als 0 ist. Eine Klasse darf es mit `override` ersetzen; die Operatoren rufen auch dann `compareTo` auf. | Laufzeit |
| R-13.7/d | An einer Klasse mit `Comparable` ruft jeder der Operatoren `<`, `<=`, `>` und `>=` einmal `compareTo` auf und vergleicht das Ergebnis mit 0. Nur das Vorzeichen zählt, auch bei `i32::MIN` und `i32::MAX`. | Laufzeit |
| R-13.7/e | Bei allen vier Operatoren ist der linke Operand der Empfänger und der rechte das Argument, auch bei `>` und `>=`. Beide sind nur geliehen und danach weiter nutzbar. | Laufzeit |
| R-13.7/f | Zahltypen, `char`, `string`, `byte` und Tupel, deren Elemente `Comparable` erfüllen, erfüllen `Comparable` von selbst. Zahlen und `byte` ordnen nach ihrem Wert, `char` und `string` nach Skalarwerten (ein Anfangsstück steht vor dem längeren Text), Tupel lexikographisch von links. | Laufzeit |
| R-13.7/g | `bool`, Enums, Tupel mit einem solchen Element und Klassen, die nur `Equatable` importieren, erfüllen `Comparable` nicht. Als Typargument für `T : Comparable<T>` sind sie ein Fehler. | abgelehnt |
| R-13.7/h | `compareTo` und `less` von `f32` und `f64` stellen NaN hinter alle Zahlen, auch hinter `Infinity`. Zwei NaN gelten als gleich, ebenso `-0.0` und `0.0`. | Laufzeit |
| R-13.7/i | Die Operatoren `<`, `<=`, `>` und `>=` an Werten vom Typ `f32` und `f64` folgen IEEE 754: Mit einem NaN auf einer oder beiden Seiten sind sie falsch. | Laufzeit |
| R-13.7/j | Bei Tupeln folgen die Operatoren `compareTo`, auch mit NaN darin: Für ein Tupel `t` mit NaN ist `t == t` falsch, `t <= t` und `t >= t` sind wahr, `t < t` ist falsch. | Laufzeit |
| R-13.7/k | `sorted`, `sortedDescending` und `sortedBy` ordnen nach `compareTo` der Elemente bzw. Schlüssel, nicht nach `less` oder den Operatoren. NaN steht aufsteigend hinten und absteigend vorn. | Laufzeit |
| R-13.7/l | An einem Wert vom Typ `T` mit `T : Comparable<T>` sind `<`, `<=`, `>` und `>=` erlaubt und heißen dasselbe wie mit dem eingesetzten Typ: Bei einer Klasse rufen sie `compareTo` auf, mit `T = f64` vergleichen sie nach IEEE, `NaN <= NaN` ist also falsch, und für ein Tupel gilt R-4.50. `compareTo` ordnet NaN trotzdem hinter alle Zahlen. (F-86, offen) | Laufzeit |
| R-13.7/m | Die vier Operatoren gehen auch an einem Wert, dessen statischer Typ selbst ein Mixin ist, das `Comparable<T>` ist oder importiert; an `Comparable<f64>` vergleichen sie nach IEEE. (F-86, offen) | Laufzeit |
| R-13.7/n | Für eingebaute Typen und Tupel liefert `compareTo` genau −1, 0 oder 1. (F-86, offen) | Laufzeit |

### R-13.8 Hashable

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.8/a | `Hashable` ist ein Mixin mit der Anforderung `i64 hash()`. Eine Klasse, die es importiert und die Anforderung nicht erfüllt, ist ein Fehler. | abgelehnt, Laufzeit |
| R-13.8/b | Das Ergebnis von `hash` ist `nodiscard`: `discard p.hash();` ist ein Fehler. | abgelehnt |
| R-13.8/c | Gleiche Werte eines eingebauten Typs haben gleiche Hashwerte, gleich wie sie entstanden sind, auch ein zusammengesetzter `string` und ein Tupel. | Laufzeit |
| R-13.8/d | Eine eigene Klasse muss für Objekte, die `equals` gleich nennt, denselben Hashwert liefern. | keine: Pflicht des Programms; was ein Verstoß bewirkt, sagt R-13.17, und dort ist das Ergebnis offen |
| R-13.8/e | Alle NaN eines Typs `f32` oder `f64` haben denselben Hashwert, auch errechnete und negative. `-0.0` und `0.0` haben denselben, beides auch als Element eines Tupels. | Laufzeit |
| R-13.8/f | Primitive Typen, `string`, Enums ohne Daten und Tupel, deren Elemente `Hashable` erfüllen, erfüllen `Hashable` von selbst. | Laufzeit |
| R-13.8/g | Ein Vektor, ein Funktionswert, ein Tupel mit einem solchen Element und eine Klasse ohne den Import erfüllen `Hashable` nicht, auch wenn die Klasse eine passende Methode `hash` hat. Als Typargument für `T : Hashable` sind sie ein Fehler. | abgelehnt |
| R-13.8/h | Fragt ein Programm denselben eingebauten Wert in einem Lauf mehrmals nach seinem Hashwert, ist die Antwort jedes Mal dieselbe. | Laufzeit |
| R-13.8/i | Ob Hashwerte zwischen zwei Läufen gleich sind, ist offen; ein Programm darf sich nicht darauf verlassen. | keine: ausdrücklich offengelassen |
| R-13.8/j | Im generischen Rumpf lassen sich `equals`, `compareTo`, `less` und `hash` an einem Wert vom Typ `T` aufrufen, soweit die Schranke sie nennt, auch wenn `T` für einen Grundtyp, `string` oder ein Tupel steht. | Laufzeit |
| R-13.8/k | Außerhalb eines generischen Rumpfs haben Werte dieser Typen die vier Methoden nicht: `s.hash()` mit einem `string` und `n.compareTo(7)` mit einem `i64` sind Fehler. | abgelehnt |
| R-13.8/l | Ein Wert eines primitiven Typs oder von `string` wird in den Mixin-Typ `Equatable<T>`, `Comparable<T>` oder `Hashable` umgewandelt und hat dort dessen Methoden. `Hashable h = name; return h.hash();` liefert denselben Hashwert wie im generischen Rumpf. | Laufzeit |
| R-13.8/m | Ein Tupel oder ein Enum ohne Daten wird nicht in den Mixin-Typ umgewandelt: `Hashable h = t;` mit einem Tupel `t` ist ein Fehler. | abgelehnt |
| R-13.8/n | Umgewandelt wird nur in ein Mixin, das der Typ erfüllt; `Comparable<bool>` ist also ein Fehler. Ein Zahlliteral zählt mit seinem Standardtyp: `Equatable<i32> e = 1;` ist erlaubt, `Equatable<i64> e = 1;` ein Fehler. | abgelehnt, Laufzeit |
| R-13.8/o | Im generischen Rumpf wird ein Wert vom Typ `T` mit `T : Equatable<T>` in den Mixin-Typ umgewandelt, auch wenn `T` für ein Tupel oder ein Enum ohne Daten steht. (F-86, offen) | Laufzeit |
| R-13.8/p | `Copyable` ist eine Schranke ohne Methoden und ohne `using` sichtbar. Primitive Typen, `string`, Enums ohne Daten, `shared T`, `weak T` sowie `T?` und Tupel aus solchen Typen erfüllen sie. | Laufzeit |
| R-13.8/q | `import Copyable;` ist ein Fehler, ebenso `Copyable` als Typ einer Variable. Eine Klasse erfüllt `Copyable` nicht, auch wenn alle ihre Felder kopierbar sind. | abgelehnt |

### R-13.9 Iterable

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.9/a | `Iterable<T, C>` verlangt `C begin()`, `bool done(C cursor)`, `C next(C cursor)` und `ref T at(C cursor)`. Fehlt der Klasse eine davon, ist der Import ein Fehler. | abgelehnt, Laufzeit |
| R-13.9/b | Der Cursor-Typ `C` darf jeder gewöhnliche Typ sein: eine Zahl, ein Tupel, ein nullbarer Typ oder eine Klasse, auch eine nicht kopierbare. Ein Programm darf einen Cursor speichern und das Protokoll selbst führen. | Laufzeit |
| R-13.9/c | Ein Cursor ist kein Borrow: `Iterable<T, Slice<T>>` ist ein Fehler. | abgelehnt |
| R-13.9/d | Ein `shared`-Knoten als Cursor nennt nur einen Platz in der Sammlung; `at` muss den Borrow trotzdem von `this` aus bilden und darf kein Feld des Knotens liefern. | Laufzeit |
| R-13.9/e | `at` liefert einen Borrow auf das Element der Sammlung und keine Kopie eines Objekts. Ein errechneter Wert (`return c * c;`) ist ein Fehler, weil er nicht von `this` ausgeht. | abgelehnt, Laufzeit |
| R-13.9/f | An jeder Klasse mit `Iterable` beginnt `c.seq()` eine Kette über die Elemente in Cursor-Reihenfolge. Hat die Klasse eine eigene Methode `seq()`, ist es ein gewöhnlicher Aufruf. | Laufzeit |
| R-13.9/g | `SortedIterable<T, C, K>` verlangt zusätzlich zu `Iterable<T, C>` die Methode `C seek(K key)`. Sie liefert den Cursor des ersten Elements, dessen Schlüssel nicht kleiner als `key` ist, und einen Cursor mit `done`, wenn es keines gibt; NaN steht hinter allen Zahlen. | abgelehnt, Laufzeit |
| R-13.9/h | An einer Klasse mit `SortedIterable` beginnt `c.seqFrom(k)` eine Kette beim Cursor `c.seek(k)`. `begin` läuft dabei nicht. | Laufzeit |
| R-13.9/i | `MutIterable<T, C>` importiert `Iterable<T, C>` und verlangt zusätzlich `ref mut T atMut(C cursor) mut`. Eine Klasse damit genügt auch der Schranke `Iterable<T, C>`; ohne `atMut` ist der Import ein Fehler. | abgelehnt, Laufzeit |
| R-13.9/j | `begin`, `done` und `next` sind `nodiscard`: `discard c.begin();` ist ein Fehler. | abgelehnt |
| R-13.9/k | `any`, `all`, `fold`, `mapNotNull` und `countBy` kommen mit Rumpf aus dem Mixin und rufen ihr Lambda in der Reihenfolge der Cursor auf. Das Lambda leiht das Element nur lesend; eine Zuweisung an seinen Parameter ist ein Fehler. | abgelehnt, Laufzeit |
| R-13.9/l | `any(p)` ist wahr, wenn `p` für ein Element wahr ist, und ruft `p` nach dem ersten Treffer nicht mehr auf. Ohne Treffer und über eine leere Sammlung ist es falsch. | Laufzeit |
| R-13.9/m | `all(p)` ist falsch, wenn `p` für ein Element falsch ist, und ruft `p` danach nicht mehr auf. Ohne Gegenbeispiel und über eine leere Sammlung ist es wahr. | Laufzeit |
| R-13.9/n | `fold(acc, step)` ruft `step(acc, element)` je Element auf; das Ergebnis ist der nächste Akkumulator und am Ende das Ergebnis von `fold`. Über eine leere Sammlung ist es der Startwert. Der Akkumulator darf einen anderen Typ haben als das Element, auch einen nicht kopierbaren. | Laufzeit |
| R-13.9/o | `mapNotNull(f)` ruft `f` einmal je Element auf und liefert die Ergebnisse außer `null` in ihrer Reihenfolge und mit Duplikaten. Liefert `f` nie `null`, sind es alle; liefert es immer `null` oder ist die Sammlung leer, ist der Vektor leer. | Laufzeit |
| R-13.9/p | `countBy(f)` ruft `f` einmal je Element auf und liefert eine `Map` mit der Anzahl je Schlüssel, in der Reihenfolge des ersten Auftretens; über eine leere Sammlung ist sie leer. Alle NaN sind ein Schlüssel, ebenso `-0.0` und `0.0`. | Laufzeit |
| R-13.9/q | Das Lambda von `fold` übernimmt den Akkumulator: Sein erster Parameter braucht `own`. `(i64 acc, i64 x) => acc + x` ist ein Fehler, anders als in einer Kette. | abgelehnt |
| R-13.9/r | Die Sammlung ist für den ganzen Aufruf geliehen. Ein Lambda, das sie ändert, ist ein Fehler; ändert es eine geteilte Sammlung über einen anderen Verweis, ist das der Programmfehler `BorrowError`. | abgelehnt, Laufzeit |
| R-13.9/s | Wirft das Lambda, geht die Exception an den Aufrufer, und der Akkumulator von `fold` wird genau einmal freigegeben. Danach ist die Sammlung nicht mehr geliehen. | Laufzeit |
| R-13.9/t | Eine Klasse darf eine der fünf Methoden mit `override` ersetzen; die Fassung gilt auch hinter dem Mixin-Typ. Ohne `override` ist eine Methode mit gleichem Namen und gleicher Parameterliste ein Fehler, mit anderen Parametern ist sie eine Überladung. | abgelehnt, Laufzeit |
| R-13.9/u | Das Ergebnis der fünf Methoden muss benutzt werden: Ein Aufruf als Anweisung ist ein Fehler (R-8.13), und weil sie `nodiscard` sind, auch `discard` davor (R-8.15). (F-90, offen) | abgelehnt |
| R-13.9/v | Der Schlüsseltyp von `countBy` muss `Hashable` und `Equatable<K>` erfüllen; ein anderer ist ein Fehler. | abgelehnt |
| R-13.9/w | `any`, `all`, `fold`, `mapNotNull` und `countBy` rufen `begin`, `done`, `at` und `next` so auf wie `for (T x : this)`; nach dem ersten Treffer von `any` und dem ersten Gegenbeispiel von `all` läuft `next` nicht mehr. (F-88, offen) | Laufzeit |
| R-13.9/x | `Set<T>` ist als `Iterable<T, i64>` iterierbar. (F-90, offen) | Laufzeit |
| R-13.9/y | Der Cursor von `Map`, `Set`, `Deque` und `PriorityQueue` ist die Stelle ab 0 in der Reihenfolge des Durchlaufs, der von `SortedMap` und `SortedSet` ist nicht zugesagt. `at` mit einem Cursor, an dem kein Element steht, ist der Programmfehler `IndexError`; was `done` und `next` mit einem fremden Cursor tun, ist nicht zugesagt. (F-89, offen) | Laufzeit |

### R-13.10 for-each über Iterable

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.10/a | `for (T x : c) S` ruft einmal `begin` auf und dann je Durchlauf `done`, `at`, `S` und `next`, jedes einmal und in dieser Folge. `continue` läuft über `next`, `break` nicht. Der Cursor gehört der Schleife: `next` ersetzt ihn, und am Ende wird er freigegeben. | Laufzeit |
| R-13.10/b | Über eine leere Sammlung laufen nur `begin` und einmal `done`; `at`, `next` und `S` laufen nicht. | Laufzeit |
| R-13.10/c | Die Quelle `c` wird genau einmal ausgewertet, vor dem ersten Durchlauf. | Laufzeit |
| R-13.10/d | `c` darf den Typ `Iterable<T, C>` haben, den eines Mixins oder einer Klasse, die es importiert oder erbt, oder den eines Typ-Parameters mit dieser Schranke. Auch eine Kette ist erlaubt. | Laufzeit |
| R-13.10/e | Eine Klasse, die die vier Methoden hat, `Iterable` aber nicht importiert, ist keine Quelle. Ein Wert, der `null` sein kann, ist erst nach einer Prüfung eine. | abgelehnt |
| R-13.10/f | `x` ist ohne `mut` nur lesbar: Eine Zuweisung an `x` ist ein Fehler, auch bei einem Grundtyp. | abgelehnt |
| R-13.10/g | `x` darf einen weiteren Zahltyp haben als das Element und hält dann den umgewandelten Wert; mit `mut` ist das ein Fehler. Über Elementen vom Typ `shared T` hält `shared T x` einen eigenen Verweis, über Elementen vom Typ `T` ist es ein Fehler. | abgelehnt, Laufzeit |
| R-13.10/h | `for (mut T x : mut c) S` verlangt `MutIterable<T, C>` und ruft `atMut` statt `at` auf, sonst in derselben Folge. Über eine Klasse, die nur `Iterable` importiert, etwa `Deque`, ist es ein Fehler, ebenso `mut` an einem Teil einer Zerlegung. | abgelehnt, Laufzeit |
| R-13.10/i | `mut` vor der Variablen verlangt auch `mut` vor der Quelle: `for (mut T x : c)` ist ein Fehler. | abgelehnt |
| R-13.10/j | Mit einem kopierbaren Typ `T` ist `x` der Ort, den `atMut` liefert: `=`, `+=`, `++` und `f(mut x)` ändern das Element, auch in generischem Code. Das gilt auf jedem Weg aus dem Durchlauf, auch bei `continue`, `break`, `return` und einer Exception. | Laufzeit |
| R-13.10/k | Mit einem nicht kopierbaren Typ `T` ist `x` ein veränderbarer Borrow: Felder und `mut`-Methoden wirken am Objekt in der Sammlung. Ersetzen lässt sich das Objekt über `x` nicht. | abgelehnt, Laufzeit |
| R-13.10/l | Die Schleife ruft die Methoden auf, die `Iterable<T, C>` bzw. `MutIterable<T, C>` erfüllen, keine gleichnamigen Überladungen. Das gilt auch in einer `Map<i64, V>`, wo `m.at(k)` mit einem `i64` den Schlüssel meint. | Laufzeit |
| R-13.10/m | `break`, `continue` und `return` wirken wie in jeder Schleife, auch in geschachtelten Schleifen über dieselbe Sammlung. Nach dem Ende der Schleife, auch durch eine Exception, ist `c` nicht mehr geliehen. | Laufzeit |
| R-13.10/n | Während der Schleife ist eine `mut`-Methode an `c` ein Fehler, ebenso eine Zuweisung an `c`. | abgelehnt |
| R-13.10/o | Ist `c` geteilt und ändert der Rumpf das Objekt über einen anderen Verweis, ist das in beiden Modi der Programmfehler `BorrowError`. Lesen über den anderen Verweis ist erlaubt, Ändern nach der Schleife auch. | Laufzeit |
| R-13.10/p | `for (T x : mut c) S` verlangt `MutIterable<T, C>`, leiht `c` veränderbar und ruft `atMut`; `x` bleibt lesend. Hat eine Klasse nur `Iterable`, ist `mut` vor ihr ein Fehler an der Quelle (R-8.23). (Vorschlag zu F-95) | keine: offen, F-95 |
| R-13.10/q | `c` darf auch ein Zwischenwert oder eine Auswahl sein. Ein Zwischenwert lebt bis zum Ende der Schleife und wird danach freigegeben. | Laufzeit |

### R-13.11 Zahlen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.11/a | `N::MIN` und `N::MAX` sind der kleinste und der größte Wert jedes Zahltyps `N`. Bei `f32` und `f64` sind es der kleinste und der größte endliche Wert, und `N::MIN` ist `-N::MAX`. | Laufzeit |
| R-13.11/b | `n.toString()` ist bei Ganzzahltypen die Dezimaldarstellung: ein `-` vor negativen Werten, keine führenden Nullen, `0` für null. | Laufzeit |
| R-13.11/c | `N::tryParse(s)` liefert für jeden Text, den `parse` liest, denselben Wert und für jeden anderen `null` statt einer Exception. | Laufzeit |
| R-13.11/d | `n.abs()` ist der Betrag. An `N::MIN` ist er bei vorzeichenlosen Typen 0 und bei Gleitkomma `N::MAX`; von unendlichen Werten ist er `Infinity`, von NaN NaN. | Laufzeit |
| R-13.11/e | `N::MIN.abs()` ist für `i8`, `i16`, `i32` und `i64` ein Überlauf: im Debugmodus ein `OverflowError`, im Releasemodus ist das Ergebnis `N::MIN` (R-4.14). | Laufzeit |
| R-13.11/f | Der Betrag von `-0.0` ist `0.0`, ohne Vorzeichen. (F-81, offen) | Laufzeit |
| R-13.11/g | `a.min(b)` und `a.max(b)` sind das Minimum und das Maximum der beiden Werte nach `<`, auch mit unendlichen Werten. Ein Argument eines schmaleren Zahltyps wird nach R-4.6 umgewandelt. | Laufzeit |
| R-13.11/h | `N::parse(s)` liest bei Ganzzahltypen ein optionales `-` und danach Dezimalziffern oder `0x` mit Hexziffern; führende Nullen ändern nichts, und `-0` ist auch bei einem vorzeichenlosen Typ 0. Ein Wert, der nicht in `N` passt, auch in Hexziffern, wirft `FormatException`. | Laufzeit |
| R-13.11/i | `parse` liest den ganzen Text. Der leere Text, Leerzeichen davor, dahinter oder darin, ein `+`, `_`, ein NUL-Zeichen, `0X`, andere Dezimalziffern von Unicode und jeder Rest hinter der Zahl ergeben eine `FormatException`. | Laufzeit |
| R-13.11/j | Bei `f32` und `f64` liest `parse` auch Ganzzahl- und Hextext, Gleitkommaliterale mit Ziffern auf beiden Seiten des Punkts und optionalem Exponenten und genau die Texte `NaN`, `Infinity` und `-Infinity`. `1e10`, `1.`, `.5` und `nan` sind keine gültigen Zahlen. | Laufzeit |
| R-13.11/k | Vor `NaN` und `Infinity` nimmt `parse` nur das `-` aus `-Infinity` an: `-NaN` und `--Infinity` sind keine gültigen Zahlen. (F-81, offen) | Laufzeit |
| R-13.11/l | Gleitkomma-Text wird mit jeder Ziffer und direkt in `N` zur nächsten darstellbaren Zahl gerundet, genau in der Mitte zu der mit gerader Mantisse; ein zu kleiner Wert wird 0. Ein Wert, der danach nicht endlich ist, passt nicht und wirft `FormatException`. | Laufzeit |
| R-13.11/m | Bei `f32` und `f64` liest `parse` ein `-` vor null als −0, auch vor Ganzzahl- und Hextext: `f64::parse("-0")` ist −0, anders als das Literal `-0` (R-4.7). (F-81, offen) | Laufzeit |
| R-13.11/n | Die `message` der `FormatException` von `parse` enthält den ganzen Text `s`. | Laufzeit |
| R-13.11/o | Was die `message` der `FormatException` außer dem Text `s` enthält, ist nicht festgelegt. (F-84, offen) | keine: Der Wortlaut ist offengelassen |
| R-13.11/p | `toString` einer Gleitkommazahl nimmt unter allen Dezimalzahlen, die `parse` in `N` zu ihr rundet, die mit den wenigsten Ziffern, von mehreren die nächste und von zwei gleich nahen die mit gerader letzter Ziffer. `f32` und `f64` haben deshalb für denselben Wert verschiedene Texte. | Laufzeit |
| R-13.11/q | Der Text einer Gleitkommazahl hat keinen Exponenten, sondern alle Nullen, mindestens eine Ziffer vor dem Punkt und einen Punkt nur vor Ziffern (`2.0` ist `"2"`). −0 ist `"-0"`; dazu kommen `"Infinity"`, `"-Infinity"` und `"NaN"`. | Laufzeit |
| R-13.11/r | `toString()` an `byte` ist die Dezimaldarstellung seines Werts von 0 bis 255. | Laufzeit |
| R-13.11/s | An Gleitkommatypen sind `a.min(b)` und `a.max(b)` NaN, sobald einer der beiden Werte NaN ist, gleich auf welcher Seite. | Laufzeit |
| R-13.11/t | Sind beide Werte gleich, auch `0.0` und `-0.0`, liefern `a.min(b)` und `a.max(b)` den Empfänger `a`. `min()` und `max()` einer Kette rechnen ebenso: NaN setzt sich durch, von gleichen Elementen bleibt das erste (R-13.112). | Laufzeit |
| R-13.11/u | `tryAdd`, `trySub` und `tryMul` jedes Ganzzahltyps liefern das mathematische Ergebnis, wenn es von `N::MIN` bis `N::MAX` liegt, beide Grenzen eingeschlossen, sonst `null`. Das gilt in beiden Modi, auch bei einer negativen Differenz ohne Vorzeichen und bei `N::MIN` mal −1. | Laufzeit |

### R-13.12 char

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.12/a | `isLetter`, `isDigit`, `isWhitespace`, `isUpper` und `isLower` sind genau für die Zeichen mit der Eigenschaft `Alphabetic`, Nd, `White_Space`, `Uppercase` bzw. `Lowercase` wahr. Ein NUL-Zeichen hat keine davon. | Laufzeit |
| R-13.12/b | Die Eigenschaften sind die von Unicode 16.0: Ein Zeichen, das mit 16.0 kam, hat seine Eigenschaften, eines, das erst danach kam, hat keine. | Laufzeit |
| R-13.12/c | `c.toUpper()` und `c.toLower()` liefern genau ein Zeichen nach der einfachen Abbildung von Unicode, auch wenn die volle Abbildung mehrere ergibt: `'\u{1F80}'.toUpper()` ist `'\u{1F88}'`. | Laufzeit |
| R-13.12/d | Ein Zeichen ohne einfache Abbildung bleibt, wie es ist: `'ß'.toUpper()` ist `'ß'`. | Laufzeit |
| R-13.12/e | Auch die Abbildungen von `toUpper` und `toLower` an `char` sind die von Unicode 16.0. | Laufzeit |
| R-13.12/f | `c.toString()` ist der Text aus genau diesem Zeichen, auch bei NUL und bei einem Zeichen über U+FFFF. | Laufzeit |
| R-13.12/g | `b.toString()` an `bool` ist `"true"` oder `"false"`. | Laufzeit |

### R-13.13 string

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.13/a | `substring(start, end)` liefert die Zeichen (Skalarwerte) von `start` bis vor `end`; mit `start` gleich `end`, auch bei `length`, ist das Ergebnis leer. | Laufzeit |
| R-13.13/b | `substring` verlangt `0 ≤ start ≤ end ≤ length`; alles andere ist ein `IndexError`. (F-83, offen) | Laufzeit |
| R-13.13/c | `indexOf(part)` liefert die Stelle des ersten Vorkommens, gezählt in Zeichen, oder `null`. Mit `start` zählt nur ein Vorkommen, das dort oder später beginnt, und das Ergebnis zählt weiter vom Anfang. | Laufzeit |
| R-13.13/d | Ein `start` außerhalb von `0..length` ist bei `indexOf` ein `IndexError`, auch wenn der leere Text gesucht wird; `length` selbst ist erlaubt. | Laufzeit |
| R-13.13/e | `startsWith`, `endsWith` und `contains` sagen, ob der Text am Anfang, am Ende bzw. irgendwo vorkommt; ein Text, der länger als der String ist, kommt nicht vor. | Laufzeit |
| R-13.13/f | `split(sep)` teilt an jedem Vorkommen von `sep`, von links nach rechts und ohne Überlappung. Leere Teile bleiben erhalten, ohne Vorkommen ist das Ergebnis ein Teil mit dem ganzen Text. (F-83, offen) | Laufzeit |
| R-13.13/g | `trim()` lässt am Anfang und am Ende genau die Zeichen weg, für die `isWhitespace()` wahr ist, auch U+00A0, aber nicht U+200B; Leerraum in der Mitte bleibt. | Laufzeit |
| R-13.13/h | `toUpper()` und `toLower()` rechnen mit der vollen Abbildung von Unicode, die Länge kann sich also ändern: `"straße".toUpper()` ist `"STRASSE"`. | Laufzeit |
| R-13.13/i | `toLower()` macht aus einem `Σ` hinter einem Buchstaben mit Groß- und Kleinform am Ende eines Worts `ς`, vor einem weiteren solchen Buchstaben `σ`. | Laufzeit |
| R-13.13/j | Ob `toLower()` aus einem `Σ` ein `ς` macht, entscheidet in jedem Fall die Bedingung Final_Sigma von Unicode: Ein `Σ` ohne einen Buchstaben mit Groß- und Kleinform davor wird `σ`, eines zwischen einem solchen und einer Ziffer `ς`; Zeichen wie `'` dazwischen zählen nicht. (F-77, offen) | Laufzeit |
| R-13.13/k | Die Abbildungen von `toUpper()` und `toLower()` an `string` sind die von Unicode 16.0 und hängen nicht von der Sprache des Systems ab. (F-77, offen) | Laufzeit |
| R-13.13/l | `replace(old, new)` ersetzt jedes Vorkommen von links nach rechts und ohne Überlappung; was eingesetzt ist, wird nicht wieder durchsucht. Ohne Vorkommen bleibt der Text gleich. | Laufzeit |
| R-13.13/m | `bytes()` liefert die Bytes der UTF-8-Darstellung als eigenen Vektor; eine Änderung daran ändert den String nicht. | Laufzeit |
| R-13.13/n | `string::fromUtf8(b)` liefert den Text zu den Bytes, eine BOM bleibt als Zeichen U+FEFF erhalten. Ungültiges UTF-8 wirft `FormatException`: ein einzelnes Folgebyte, eine abgeschnittene oder überlange Folge, ein Surrogat und ein Wert über U+10FFFF. | Laufzeit |
| R-13.13/o | Die `message` der `FormatException` von `string::fromUtf8` ist nicht festgelegt. (F-84, offen) | keine: Der Wortlaut ist offengelassen |
| R-13.13/p | `string::join(sep, parts)` verbindet die Teile in ihrer Reihenfolge und setzt `sep` nur zwischen je zwei Teile; ohne Teile ist das Ergebnis `""`. (F-83, offen) | Laufzeit |
| R-13.13/q | `toString()` an `string` liefert den String selbst. | Laufzeit |
| R-13.13/r | Der leere Text kommt an jeder Stelle vor, auch im leeren String: `contains("")`, `startsWith("")` und `endsWith("")` sind wahr, `indexOf("")` ist 0 und `indexOf("", start)` ist `start`, auch bei `length`. | Laufzeit |
| R-13.13/s | `replace("", new)` setzt `new` vor jedes Zeichen und ans Ende: `"abc".replace("", "-")` ist `"-a-b-c-"`, `"".replace("", "x")` ist `"x"`. | Laufzeit |
| R-13.13/t | `string` erfüllt `Equatable`, `Comparable` und `Hashable` von selbst: Gleich ist gleicher Inhalt, geordnet wird lexikografisch nach Skalarwerten, und gleiche Texte haben gleiche Hashwerte. | Laufzeit |

### R-13.14 StringBuilder

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.14/a | `new StringBuilder()` beginnt leer, und `length()` ist die Zahl der Zeichen (Skalarwerte), die er bisher enthält. | Laufzeit |
| R-13.14/b | `append(s)` hängt den Text `s` ans Ende, `appendChar(c)` das Zeichen `c`; der leere Text ändert nichts, ein NUL-Zeichen zählt wie jedes andere. | Laufzeit |
| R-13.14/c | `appendLine(s)` hängt `s` und dahinter einen Zeilenumbruch an. | Laufzeit |
| R-13.14/d | Der Zeilenumbruch von `appendLine` ist auf jedem System ein einzelnes LF. (F-83, offen) | Laufzeit |
| R-13.14/e | `clear()` leert den `StringBuilder`; danach ist `length()` 0, und er lässt sich weiter benutzen. | Laufzeit |
| R-13.14/f | `toString()` liefert den Inhalt bis dahin und ändert ihn nicht; was danach angehängt wird, ändert den gelieferten String nicht. | Laufzeit |
| R-13.14/g | `length()` und `toString()` sind `nodiscard`: `discard b.length();` ist ein Fehler (R-8.15). | abgelehnt |
| R-13.14/h | `append`, `appendChar`, `appendLine` und `clear` sind `mut`-Methoden und an einem nur lesend geliehenen `StringBuilder` ein Fehler (R-5.10). | abgelehnt |
| R-13.14/i | Eine Klasse kann von `StringBuilder`, `Map` und `Set` ableiten, auch mittelbar; statische Konstanten, Methoden, Konstruktoren und Importe sind erlaubt. Ein `copy` kann sie nicht haben, weil die Basisklasse keines hat (R-7.10). | abgelehnt, Laufzeit |
| R-13.14/j | Eine Klasse, die unmittelbar oder mittelbar von `StringBuilder`, `Map` oder `Set` ableitet, hat keine eigenen Felder; ein Feld ist ein Fehler. | abgelehnt |
| R-13.14/k | Eine Klasse, die von `StringBuilder`, `Map` oder `Set` ableitet, darf einen Destruktor haben; er läuft vor der Freigabe des Inhalts (R-7.9). (F-96, offen) | Laufzeit |

### R-13.15 cres.fmt

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.15/a | `Fmt::padLeft(s, width)` und `Fmt::padRight(s, width)` füllen `s` mit Leerzeichen auf `width` Zeichen (Skalarwerte) auf. Ein Text, der schon so lang oder länger ist, bleibt unverändert, auch bei 0 und bei negativem `width`. | Laufzeit |
| R-13.15/b | `Fmt::padLeft` setzt die Leerzeichen vor den Text, `Fmt::padRight` dahinter. | Laufzeit |
| R-13.15/c | `Fmt::hex(n)` schreibt `n` hexadezimal und ohne Präfix; ein negativer Wert jedes Ganzzahltyps steht im Zweierkomplement mit 64 Bit. | Laufzeit |
| R-13.15/d | Werte von `ui8`, `ui16` und `ui32` nehmen die Fassung von `hex` für `ui32`. Ein Literal von 0 bis 2147483647 nimmt ebenfalls sie, ein größeres bis 9223372036854775807 und ein negatives die für `i64`, ein noch größeres die für `ui64`. Ein größeres Literal, ein Gleitkommawert, ein `char` und ein `byte` passen zu keiner Fassung und sind ein Fehler (R-7.17). | abgelehnt, Laufzeit |
| R-13.15/e | `Fmt::hex` schreibt Kleinbuchstaben und keine führenden Nullen; 0 ist `"0"`. | Laufzeit |
| R-13.15/f | `Fmt::fixed(x, digits)` schreibt den genauen Wert von `x` mit genau `digits` Nachkommastellen, ohne Obergrenze, und mit 0 ohne Punkt. Gerundet wird zur nächsten Zahl, genau in der Mitte zur geraden Ziffer. | Laufzeit |
| R-13.15/g | Bei `Fmt::fixed` bleibt das Vorzeichen auch vor null stehen, bei −0 und bei einem negativen Wert, der zu null gerundet wird (`"-0.00"`). NaN und unendliche Werte stehen wie bei `toString`, ohne Nachkommastellen. | Laufzeit |
| R-13.15/h | Ein negatives `digits` wirft bei `Fmt::fixed` eine `ArgumentException`, auch wenn `x` NaN ist. | Laufzeit |
| R-13.15/i | Die `message` der `ArgumentException` von `Fmt::fixed` ist nicht festgelegt. (F-84, offen) | keine: Der Wortlaut ist offengelassen |
| R-13.15/j | `Fmt::padZero(digits, width)` füllt einen Text, der mit einer Dezimalziffer beginnt, links mit Nullen auf `width` Zeichen auf; steht davor ein `-` oder `+`, kommen die Nullen dahinter. | Laufzeit |
| R-13.15/k | `Fmt::padZero` füllt `NaN`, `Infinity` und den leeren Text, die nicht mit einer Ziffer beginnen, links mit Leerzeichen auf. | Laufzeit |
| R-13.15/l | Folgt hinter einem Vorzeichen keine Ziffer, stehen die Leerzeichen von `Fmt::padZero` vor dem Vorzeichen: `Fmt::padZero("-Infinity", 12)` ist `"   -Infinity"`. (F-82, offen) | Laufzeit |
| R-13.15/m | Als Ziffer zählt bei `Fmt::padZero` auch eine Hexziffer: `Fmt::padZero("ff", 4)` ist `"00ff"`. (Vorschlag zu F-82) | keine: offen, F-82 |
| R-13.15/n | Ein Text, der schon `width` Zeichen hat oder länger ist, bleibt bei `Fmt::padZero` unverändert, auch bei negativem `width`. (F-82, offen) | Laufzeit |
| R-13.15/o | `Fmt::forceSign(digits)` setzt `+` vor jeden Text, der nicht mit `-` beginnt, auch vor `0`, `Infinity`, den leeren Text und einen Text, der schon mit `+` beginnt. `NaN` und ein Text mit `-` am Anfang bleiben unverändert. | Laufzeit |

### R-13.16 Vektoren

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.16/a | `push(x)` hängt `x` am Ende an, `insert(i, x)` fügt es vor dem `i`-ten Element ein. Für `insert` sind auch 0 und `length` erlaubt; `length` fügt am Ende ein. Beide übernehmen `x` (`own T`). | Laufzeit |
| R-13.16/b | `pop()` entfernt das letzte, `remove(i)` das `i`-te Element und liefert es als `own T`. Die Elemente hinter einer Lücke rücken auf. | Laufzeit |
| R-13.16/c | `clear()` gibt alle Elemente von vorn nach hinten frei, auch die übrigen, wenn ein Destruktor scheitert (V-7, R-9.14). Danach ist der Vektor leer; an einem leeren Vektor tut es nichts. | Laufzeit |
| R-13.16/d | Der Vektor ist schon leer, wenn der erste Destruktor läuft, den `clear()` ruft; was ein Destruktor über einen anderen Verweis anfügt, bleibt erhalten. (F-91, offen) | Laufzeit |
| R-13.16/e | `first()` und `last()` leihen das erste bzw. letzte Element und liefern bei einem leeren Vektor `null`. Ist `T` nullbar, sieht ein Element `null` genauso aus (R-6.20); ein Grundwert wird kopiert. | Laufzeit |
| R-13.16/f | `contains(x)` ist wahr, wenn ein Element gleich `x` ist; `indexOf(x)` liefert die Stelle des ersten gleichen Elements oder `null`. `indexOf(x, start)` sucht ab der Stelle `start`, das Ergebnis zählt weiter vom Anfang des Vektors. | Laufzeit |
| R-13.16/g | `start` darf von 0 bis `length` gehen; bei `length` ist das Ergebnis `null`. Jeder andere Wert ist ein Programmfehler (`IndexError`). | Laufzeit |
| R-13.16/h | `contains` und `indexOf` verlangen `T : Equatable<T>`; sonst ist der Aufruf ein Fehler (R-7.26). `shared P` erfüllt die Schranke, wenn `P` sie erfüllt, und verglichen wird mit `equals`, nicht nach der Identität (R-4.42). | abgelehnt, Laufzeit |
| R-13.16/i | Wie oft und an welchem Element `contains`, `indexOf` und `lastIndexOf` `equals` rufen, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |
| R-13.16/j | `sort()` ordnet aufsteigend nach `compareTo` und stabil: Gleiche Elemente behalten ihre Reihenfolge. Es verlangt `T : Comparable<T>`; sonst ist der Aufruf ein Fehler (R-7.26), etwa bei `bool`. | abgelehnt, Laufzeit |
| R-13.16/k | Bei `f32` und `f64` stellt `sort()` NaN hinter alle Zahlen, auch hinter `INFINITY`. Zwei NaN gelten als gleich, ebenso `-0.0` und `0.0`; sie behalten also ihre Reihenfolge. | Laufzeit |
| R-13.16/l | `sortBy(cmp)` ordnet stabil nach `cmp`. Ein Vektor mit höchstens einem Element ruft `cmp` nicht. | Laufzeit |
| R-13.16/m | `partitionPoint(pred)` liefert die Zahl der Elemente am Anfang, für die `pred` wahr ist, von 0 bis `length`, auch an `Slice<T>`. Stehen diese Elemente vor allen anderen, ruft es `pred` nur für logarithmisch viele auf. | Laufzeit |
| R-13.16/n | `partitionPoint` gibt es an Vektoren und Slices, nicht an festen Arrays. Für welche Elemente es `pred` ruft, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, F-90, offen) | abgelehnt, Laufzeit |
| R-13.16/o | Stehen die Elemente, für die `pred` wahr ist, nicht vor allen anderen, ist das Ergebnis von `partitionPoint` irgendeine Zahl von 0 bis `length`. Ein Programmfehler ist das nicht. | Laufzeit |
| R-13.16/p | `remove(i)` mit `i` außerhalb von 0 bis `length - 1`, also immer bei einem leeren Vektor, und `insert(i, x)` mit `i` außerhalb von `0..length` sind Programmfehler (`IndexError`, R-9.2). `insert` gibt den übergebenen Wert dabei frei. | Laufzeit |
| R-13.16/q | `pop()` auf einem leeren Vektor ist ein Programmfehler mit dem Namen `IndexError`. (F-89, offen) | Laufzeit |
| R-13.16/r | Ein Parameter `T x` einer eingebauten Methode ist bei `T = shared P` ein eigener Verweis und endet mit dem Aufruf, nicht erst mit der Anweisung. Das gilt auch für `contains`, `get`, `at` und `remove` von `Map` und `Set`. | Laufzeit |
| R-13.16/s | Ruft eine Methode `equals`, `compareTo` oder ihr Funktionsargument, sind der Vektor und das Argument bis zu ihrem Ende geliehen, bei `sort` und `sortBy` der Vektor veränderbar. Ein Zugriff, der dem widerspricht, ist ein Fehler beim Übersetzen (R-5.10), über einen anderen `shared`-Halter ein `BorrowError`. | abgelehnt, Laufzeit |
| R-13.16/t | Sind die Elemente Verweise `shared K`, sind während `equals`, `compareTo` und `hash` die beteiligten Objekte lesend gesperrt, in Vektoren, in allen Sammlungen und in Ketten. Wer eines davon darin ändert, erhält einen `BorrowError`. | Laufzeit |
| R-13.16/u | `sort` und `sortBy` mischen Läufe der Länge 1, dann 2, 4 usw., jeweils von links nach rechts. Jeder Vergleich hat das nächste Element des linken Laufs als Empfänger von `compareTo` bzw. erstes Argument von `cmp` und das nächste des rechten als anderes. Das rechte wird nur bei einem Ergebnis über null genommen. | Laufzeit |
| R-13.16/v | Sortieren braucht Zeit proportional zu `n log n`. | keine: Kosten misst kein Konformitätstest |
| R-13.16/w | Wirft ein Vergleich in `sort` oder `sortBy` eine Ausnahme, behält der Vektor seine bisherige Reihenfolge, auch wenn schon Läufe gemischt sind. | Laufzeit |
| R-13.16/x | Endet ein Vergleich in `sort` oder `sortBy` mit einem Programmfehler, sehen `finally`-Blöcke und Destruktoren den Vektor in seiner bisherigen Reihenfolge. (F-91, offen) | Laufzeit |
| R-13.16/y | `lastIndexOf` vergleicht Gleitkommazahlen wie `contains` und `indexOf` nach IEEE: NaN findet es nie, `-0.0` und `0.0` sind gleich. Das gilt auch an `Slice<T>` und `T[N]` (R-13.106). (F-86, offen) | Laufzeit |

### R-13.17 Map

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.17/a | Der Schlüsseltyp `K` erfüllt `Hashable & Equatable<K>`; sonst ist der Typ `Map<K, V>` ein Fehler (R-7.26). Für `V` gibt es keine Schranke. | abgelehnt |
| R-13.17/b | `Map<K, V>` ist ein `Iterable<Entry<K, V>, i64>`: `for` liefert je Eintrag einen `Entry` mit den öffentlichen Feldern `key` und `value`. `new Entry<K, V>(key, value)` legt einen eigenen an. | Laufzeit |
| R-13.17/c | `new Map<K, V>()` ist leer. `length()` ist die Zahl der Einträge, `contains(key)` sagt, ob es einen mit diesem Schlüssel gibt. | Laufzeit |
| R-13.17/d | `get(key)` leiht den Wert zum Schlüssel lesend und liefert `null`, wenn er fehlt. Ist `V` nullbar, sieht ein Wert `null` genauso aus (R-6.20). | Laufzeit |
| R-13.17/e | `at(key)` liefert einen veränderbaren Borrow auf den Wert: Änderungen darüber stehen danach in der Map. | Laufzeit |
| R-13.17/f | Fehlt der Schlüssel, ist `at(key)` ein Programmfehler mit dem Namen `IndexError` (R-13.120). | Laufzeit |
| R-13.17/g | `put(key, value)` legt einen neuen Eintrag an oder ersetzt den Wert eines vorhandenen Schlüssels; der alte Wert wird dabei freigegeben. | Laufzeit |
| R-13.17/h | Bei einem vorhandenen Schlüssel behält `put` den Schlüssel der Map. Zuerst wird der alte Wert freigegeben, dann der übergebene Schlüssel. (F-91, offen) | Laufzeit |
| R-13.17/i | `remove(key)` entfernt den Eintrag und liefert seinen Wert als `V?`. Fehlt der Schlüssel, ist das Ergebnis `null`, und die Map bleibt, wie sie ist. | Laufzeit |
| R-13.17/j | `remove(key)` gibt den Schlüssel des Eintrags frei, bevor es den Wert liefert. (F-91, offen) | Laufzeit |
| R-13.17/k | Einträge werden in Einfügereihenfolge durchlaufen. `put` mit einem vorhandenen Schlüssel behält dessen Position; ein entfernter und neu eingefügter Schlüssel steht am Ende. | Laufzeit |
| R-13.17/l | Am Ende der Lebenszeit der Map werden die Einträge von hinten nach vorn freigegeben, bei `clear()` von vorn nach hinten. In jedem Eintrag geht der Wert vor dem Schlüssel. | Laufzeit |
| R-13.17/m | Nach `clear()` ist die Map leer und lässt sich weiter benutzen; an einer leeren Map tut es nichts. | Laufzeit |
| R-13.17/n | Wirft `hash` oder `equals` in `put` eine Ausnahme, wird zuerst der übergebene Wert und dann der übergebene Schlüssel freigegeben. | Laufzeit |
| R-13.17/o | Eine Klasse, die von `Map` ableitet, auch mittelbar, hat keine eigenen Felder; eines zu deklarieren ist ein Fehler (R-13.14). Konstanten, Methoden, Konstruktoren und Importe sind erlaubt. | abgelehnt, Laufzeit |
| R-13.17/p | Eine Klasse, die von `Map` ableitet, darf einen Destruktor haben. Er läuft, bevor die Einträge freigegeben werden, auch in einer Basisklasse, wenn der Konstruktor der Unterklasse wirft. (F-96, offen) | Laufzeit |
| R-13.17/q | Wirft der Konstruktor einer Klasse, die von `Map` ableitet, werden die schon eingefügten Einträge wie am Ende der Lebenszeit freigegeben: von hinten nach vorn, der Wert vor dem Schlüssel. | Laufzeit |
| R-13.17/r | `get`, `at(key)`, `contains` und `put` brauchen im Mittel konstante Zeit; `remove` verschiebt dazu im Mittel höchstens O(√n) Einträge im Speicher. | keine: Kosten misst kein Konformitätstest |
| R-13.17/s | `contains`, `get`, `at(key)`, `put`, `remove` und `getOrPut` rufen `hash` je Aufruf einmal, für den übergebenen Schlüssel. Danach rufen sie `equals` nur für Schlüssel mit demselben Hashwert, in der Reihenfolge der Einträge, und beides geschieht vor jeder Änderung. | Laufzeit |
| R-13.17/t | Ob `equals` am Schlüssel in der Map oder am übergebenen gerufen wird und wie oft, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |
| R-13.17/u | Wirft `hash`, `equals` oder die Factory von `getOrPut` eine Ausnahme, bleibt die Map, wie sie war, und ein schon übergebenes eigenes Argument wird freigegeben. | Laufzeit |
| R-13.17/v | Endet `hash`, `equals` oder die Factory von `getOrPut` mit einem Programmfehler, sehen `finally`-Blöcke und Destruktoren die Map, wie sie vor dem Aufruf war. (F-91, offen) | Laufzeit |
| R-13.17/w | Ändert sich der Hashwert eines Schlüssels in der Map oder ist `equals` keine Gleichheit, ist das kein Programmfehler: Jede Operation endet, und jeder Eintrag wird genau einmal freigegeben. Welche Schlüssel gefunden werden, ist dann unbestimmt. | Laufzeit |
| R-13.17/x | Zwei Schlüssel sind gleich, wenn `equals` es sagt. Für `f32` und `f64`, auch in einem Tupel, gilt die Ordnung von `compareTo`: Alle NaN sind ein Schlüssel, ebenso `-0.0` und `0.0`. | Laufzeit |
| R-13.17/y | Eine Klasse mit einem Gleitkommafeld entscheidet in ihrem `equals` selbst, welche Schlüssel gleich sind. `contains` und `indexOf` eines Vektors vergleichen nach IEEE: NaN finden sie nie, auch nicht in einem Tupel, und `-0.0` ist gleich `0.0`. | Laufzeit |
| R-13.17/z | `Maps::from(entries)` liefert eine neue Map mit den Paaren in ihrer Reihenfolge. Ein späteres Paar mit gleichem Schlüssel ersetzt den Wert, die Position bleibt die des ersten. Die Typargumente folgen aus dem Argument; nennt es keine, wie `[]`, ist der Aufruf ein Fehler (R-4.44). | abgelehnt, Laufzeit |
| R-13.17/aa | Wirft `hash` oder `equals` in `Maps::from`, endet zuerst das Paar, an dem es geschah, dann die halbfertige Map, zuletzt die noch nicht eingefügten Paare von hinten nach vorn. (F-91, offen) | Laufzeit |
| R-13.17/ab | Welches `at` ein Aufruf meint, entscheidet der Typ des Arguments (R-7.17), nicht, ob die Map veränderlich ist: Bei `Map<string, V>` liefert `m.at(c)` mit einem Cursor `c` den Eintrag, auch an einer veränderlichen Map. | Laufzeit |
| R-13.17/ac | Der Cursor einer `Map` ist die Stelle des Eintrags in der Einfügereihenfolge, ab 0. `at` mit einem Cursor außerhalb von 0 bis `length() - 1` ist ein Programmfehler (`IndexError`). (F-89, offen) | Laufzeit |
| R-13.17/ad | Ist `K` selbst `i64`, meint `m.at(x)` den Schlüssel und verlangt eine veränderliche Map; an einer nur lesend geliehenen ist der Aufruf ein Fehler (R-5.10). | abgelehnt, Laufzeit |
| R-13.17/ae | Ist `K` einer der Typen `ui64`, `f32` und `f64`, passt ein Ganzzahlliteral zum Schlüssel und zum Cursor, und `m.at(5)` ist mehrdeutig, also ein Fehler (R-7.17). Mit einer Variablen vom Typ `K` oder mit `cast<ui64>(5)` ist der Schlüssel gemeint. | abgelehnt, Laufzeit |
| R-13.17/af | Ist `K` einer der Typen `i8`, `i16`, `i32`, `ui8`, `ui16` und `ui32`, meint `m.at(5)` mit einem Literal den Schlüssel: Bei `i32` passt es genau, bei den übrigen ist `K` der speziellere Typ (R-7.17). | Laufzeit |
| R-13.17/ag | `at(key)` leiht die Map veränderbar, bis die Anweisung endet: Zwei Zugriffe mit `at(key)` in einer Anweisung sind ein Fehler (R-5.24). Zwei Zugriffe mit `get` sind erlaubt. | abgelehnt, Laufzeit |

### R-13.18 Set

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.18/a | Der Elementtyp `T` erfüllt `Hashable & Equatable<T>`; sonst ist der Typ `Set<T>` ein Fehler (R-7.26). | abgelehnt |
| R-13.18/b | `new Set<T>()` ist leer. `add(x)` nimmt ein neues Element auf, `remove(x)` entfernt das gleiche, `clear()` alle; `contains(x)` sagt, ob ein gleiches enthalten ist, `length()` liefert die Anzahl. | Laufzeit |
| R-13.18/c | `add`, `remove` und `clear` liefern nichts (`void`), `contains` liefert `bool` und `length` `i64`. `remove` eines Elements, das fehlt, ändert nichts. (F-90, offen) | Laufzeit |
| R-13.18/d | Eine Menge wird in Einfügereihenfolge durchlaufen; ein entferntes und neu aufgenommenes Element steht am Ende. | Laufzeit |
| R-13.18/e | `Set<T>` ist ein `Iterable<T, i64>`. Der Cursor ist die Stelle in der Einfügereihenfolge, ab 0; `at` mit einem Cursor außerhalb von 0 bis `length() - 1` ist ein Programmfehler (`IndexError`). (F-89, F-90, offen) | Laufzeit |
| R-13.18/f | Am Ende der Lebenszeit der Menge werden die Elemente von hinten nach vorn freigegeben, mit `clear()` von vorn nach hinten. | Laufzeit |
| R-13.18/g | Enthält die Menge schon ein gleiches Element, bleibt bei `add` das vorhandene an seinem Platz, und das übergebene wird sofort freigegeben. | Laufzeit |
| R-13.18/h | `Sets::from(items)` liefert eine neue Menge mit den Elementen in ihrer Reihenfolge; von gleichen bleibt das erste, die späteren werden freigegeben. Das Typargument folgt aus dem Argument. | Laufzeit |
| R-13.18/i | Wirft `hash` oder `equals` in `Sets::from`, endet zuerst das Element, an dem es geschah, dann die halbfertige Menge, zuletzt die noch nicht aufgenommenen Elemente von hinten nach vorn. (F-91, offen) | Laufzeit |
| R-13.18/j | Eine Klasse, die von `Set` ableitet, auch mittelbar, hat keine eigenen Felder; eines zu deklarieren ist ein Fehler (R-13.14). Methoden und Konstanten sind erlaubt. | abgelehnt, Laufzeit |
| R-13.18/k | Eine Klasse, die von `Set` ableitet, darf einen Destruktor haben. Er läuft, bevor die Elemente freigegeben werden. (F-96, offen) | Laufzeit |
| R-13.18/l | `Set<T>` erfüllt `Equatable<Set<T>>`: `a == b` ist genau dann wahr, wenn beide dieselben Elemente enthalten, unabhängig von der Einfügereihenfolge. Zwei leere Mengen sind gleich. | Laufzeit |
| R-13.18/m | `a.intersect(b)` enthält die Elemente aus `a`, die auch in `b` sind, `a.subtract(b)` die, die in `b` fehlen, beide in der Reihenfolge von `a`. `a.unite(b)` enthält alle aus `a`, danach die zusätzlichen aus `b` in deren Reihenfolge. | Laufzeit |
| R-13.18/n | `intersect`, `unite` und `subtract` lassen beide Operanden, wie sie sind, und das Ergebnis ändert sich unabhängig von ihnen. Bei gleichen Elementen aus beiden Operanden hält das Ergebnis den Eintrag aus `a`. | Laufzeit |
| R-13.18/o | `intersect`, `unite` und `subtract` verlangen `T : Copyable`; an einer Menge eigener Objekte sind sie ein Fehler (R-7.26). | abgelehnt |
| R-13.18/p | Mehrere Mengen können dasselbe geteilte Objekt enthalten, auch in einem Tupel. Es wird erst freigegeben, wenn der letzte Eintrag entfernt ist und kein anderer Verweis es hält. | Laufzeit |
| R-13.18/q | `contains` und `add` brauchen im Mittel konstante Zeit; `remove` verschiebt dazu im Mittel höchstens O(√n) Elemente im Speicher. | keine: Kosten misst kein Konformitätstest |
| R-13.18/r | `contains`, `add` und `remove` rufen `hash` je Aufruf einmal, nur für das übergebene Element. | Laufzeit |
| R-13.18/s | Ob und in welcher Reihenfolge `==`, `intersect`, `unite` und `subtract` `hash` und `equals` rufen, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |
| R-13.18/t | Wirft `hash` oder `equals`, bleibt die Menge, wie sie war, und das übergebene Element wird freigegeben. Gleichheit ist die der Schlüssel von `Map`: Eine Menge hält höchstens ein NaN und nur eines von `-0.0` und `0.0`. | Laufzeit |
| R-13.18/u | Wirft `hash` oder `equals` mitten in `addAll` (R-13.105), bleiben die bis dahin aufgenommenen Elemente in der Menge. (F-91, offen) | Laufzeit |

### R-13.26 Vectors, Suchen und Vergleichen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.26/a | `binarySearch`, `lowerBound`, `upperBound` und `compare` verlangen `T : Comparable<T>`, `sortOrder` verlangt `K : Comparable<K>`, `equals` verlangt `T : Equatable<T>`. Ein Aufruf mit einem Typ, der die Schranke nicht erfüllt, ist ein Fehler (R-7.26). Die Prädikate von `findIndex` und `findLastIndex`, `sortOrderWith` und `permute` kommen ohne Schranke aus. | abgelehnt |
| R-13.26/b | `Vectors::binarySearch(s, x)` liefert in einem aufsteigend sortierten Slice die Position eines Elements, das mit `x` gleich vergleicht, und `null`, wenn es keines gibt. Ein leerer Slice ergibt `null`. Die Position zählt ab dem Anfang des übergebenen Slice. | Laufzeit |
| R-13.26/c | Vergleichen mehrere Elemente gleich mit `x`, liefert `binarySearch` die Position von einem davon. Von welchem, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5); den ersten Treffer liefert `lowerBound`. (F-93, offen) | Laufzeit |
| R-13.26/d | Ist der Slice nicht aufsteigend sortiert, ist das kein Programmfehler: `lowerBound` und `upperBound` liefern irgendeine Zahl von 0 bis `s.length`, `binarySearch` die Position irgendeines Treffers oder `null`. (F-93, offen) | Laufzeit |
| R-13.26/e | `Vectors::lowerBound(s, x)` liefert den ersten Index, an dem `s[i].compareTo(x) >= 0` gilt, und `s.length`, wenn es keinen gibt. Das Element ist der Empfänger, `x` das Argument. | Laufzeit |
| R-13.26/f | `Vectors::upperBound(s, x)` liefert den ersten Index, an dem `s[i].compareTo(x) > 0` gilt, und `s.length`, wenn es keinen gibt. Das Element ist der Empfänger, `x` das Argument. | Laufzeit |
| R-13.26/g | `Vectors::findIndex(s, predicate)` prüft die Elemente in aufsteigender Reihenfolge und liefert den kleinsten Index, für dessen Element das Prädikat `true` ist, sonst `null`. | Laufzeit |
| R-13.26/h | `Vectors::findLastIndex(s, predicate)` prüft die Elemente in absteigender Reihenfolge und liefert den größten Index, für dessen Element das Prädikat `true` ist, sonst `null`. | Laufzeit |
| R-13.26/i | `Vectors::equals(a, b)` ist genau dann `true`, wenn beide Slices gleich lang sind und an jeder Stelle gleiche Elemente nach `equals` haben. Zwei leere Slices sind gleich. | Laufzeit |
| R-13.26/j | Bei `f32` und `f64` vergleicht `Vectors::equals` nach IEEE: Ein NaN ist keinem Element gleich, auch nicht einem NaN, und `-0.0` ist gleich `0.0`. Ein Vektor mit einem NaN ist also nicht gleich sich selbst. (F-86, offen) | Laufzeit |
| R-13.26/k | Wie oft `Vectors::equals` `equals` ruft, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |
| R-13.26/l | `Vectors::compare(a, b)` liefert das Ergebnis von `a.compareTo(b)`, bei einer eigenen Klasse unverändert. Bei Grundtypen, `string` und Tupeln ist es negativ, 0 oder positiv nach R-13.7: NaN steht hinter allen Zahlen, zwei NaN sind gleich, `-0.0` ist gleich `0.0`. | Laufzeit |
| R-13.26/m | Für `binarySearch`, `lowerBound` und `upperBound` zählt `compareTo` (R-13.7): In einem Slice von `f64` wird ein NaN hinter allen Zahlen gefunden, und `-0.0` trifft ein `0.0`. | Laufzeit |
| R-13.26/n | Bei Typen, die `Comparable` von selbst erfüllen (Zahltypen, `char`, `string`, `byte`, Tupel daraus), liefert `Vectors::compare` genau −1, 0 oder 1. (F-86, offen) | Laufzeit |
| R-13.26/o | `Vectors::sortOrder(keys, false)` liefert die Stellen 0 bis n − 1 in der Reihenfolge eines stabilen aufsteigenden Sortierens nach `keys`, von hinten: Aufeinanderfolgende `pop()` liefern zuerst die Stelle des kleinsten Schlüssels, bei gleichen Schlüsseln die kleinere Stelle zuerst. Sortiert wird nach `compareTo`, NaN steht also am Ende der Folge. Ein leerer Slice ergibt einen leeren Vektor. | Laufzeit |
| R-13.26/p | Mit `descending = true` liefern aufeinanderfolgende `pop()` zuerst die Stelle des größten Schlüssels. Auch dann kommt bei gleichen Schlüsseln die kleinere Stelle zuerst. | Laufzeit |
| R-13.26/q | `Vectors::sortOrderWith(n, cmp, descending)` liefert dieselbe Art von Vektor wie `sortOrder`, geordnet nach `cmp`, das zwei Stellen von 0 bis n − 1 bekommt, auf- und absteigend stabil. `n = 0` ergibt einen leeren Vektor. | Laufzeit |
| R-13.26/r | Ein negatives `n` zählt bei `sortOrderWith` als 0: Das Ergebnis ist ein leerer Vektor, und `cmp` wird nicht gerufen. (F-93, offen) | Laufzeit |
| R-13.26/s | Die Aufrufe von `compareTo` und `cmp` in `sortOrder` und `sortOrderWith` sind nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). Auch absteigend ist jedes Ergebnis von `cmp` gültig, auch `i32::MIN`. (F-87, offen) | Laufzeit |
| R-13.26/t | `Vectors::permute(mut v, order)` ordnet `v` an Ort und Stelle um: Danach ist `v[i]` das frühere `v[order[i]]`. Dabei wird kein Element freigegeben. Ein leerer Vektor mit leerer `order` bleibt leer. | Laufzeit |
| R-13.26/u | Ist `order` keine Permutation von 0 bis `v.length` − 1, ist `permute` ein Programmfehler (`FailError`): bei einer doppelten, einer negativen oder einer zu großen Stelle und bei einer anderen Länge als der von `v`. Der Fehler kommt, bevor sich `v` ändert. | Laufzeit |
| R-13.26/v | `lowerBound` und `upperBound` zählen ab dem Anfang des übergebenen Slice; bei einem leeren liefern beide 0. Die mit `x` gleich vergleichenden Elemente sind genau die von `lowerBound(s, x)` bis vor `upperBound(s, x)`; fehlt `x`, liefern beide dieselbe Einfügestelle. | Laufzeit |
| R-13.26/w | Zahl und Reihenfolge der Aufrufe von `compareTo` in `binarySearch`, `lowerBound` und `upperBound` sind nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |
| R-13.26/x | `lowerBound` und `upperBound` brauchen logarithmisch viele Vergleiche. | keine: Kosten misst kein Konformitätstest |
| R-13.26/y | `findIndex` und `findLastIndex` rufen das Prädikat genau einmal je besuchtem Element und enden beim ersten `true`. Die Indizes zählen ab dem Anfang des übergebenen Slice. Bei einem leeren Slice ist das Ergebnis `null`, ohne dass das Prädikat läuft. | Laufzeit |

### R-13.27 Veränderbare Algorithmen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.27/a | `Vectors::reverse(mut v)` kehrt die Reihenfolge der Elemente an Ort und Stelle um. Ein leerer Vektor und einer mit einem Element bleiben unverändert. | Laufzeit |
| R-13.27/b | `Vectors::retain(mut v, keep)` behält genau die Elemente, für die `keep` `true` liefert, in ihrer Reihenfolge; die Länge ist danach deren Anzahl. `keep` läuft einmal je Element, von vorn nach hinten, bei einem leeren Vektor nie. | Laufzeit |
| R-13.27/c | `Vectors::dedup(mut v)` lässt von jeder Gruppe aufeinanderfolgender gleicher Elemente eines übrig. Gleiche Elemente, zwischen denen ein anderes steht, bleiben erhalten. | Laufzeit |
| R-13.27/d | `dedup` vergleicht jedes Element ab dem zweiten mit dem letzten behaltenen; sind sie gleich, wird das aktuelle verworfen, es bleibt also das erste einer Gruppe. Welches der beiden der Empfänger von `equals` ist, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-93, offen) | Laufzeit |
| R-13.27/e | Aufeinanderfolgende NaN sind für `dedup` keine Duplikate, weil `equals` bei `f32` und `f64` nach IEEE vergleicht; `-0.0` und `0.0` sind welche. (F-86, offen) | Laufzeit |
| R-13.27/f | `retain` gibt ein verworfenes Element sofort frei, noch vor dem nächsten Aufruf von `keep`. | Laufzeit |
| R-13.27/g | `dedup` gibt ein verworfenes Element sofort frei, noch vor dem nächsten Aufruf von `equals`. | Laufzeit |
| R-13.27/h | `reverse`, `retain` und `dedup` arbeiten mit jedem Elementtyp, auch mit Objekten, die der Vektor allein besitzt. Umkehren und Zusammenrücken geben kein behaltenes Element frei. | Laufzeit |
| R-13.27/i | `reverse`, `retain` und `dedup` brauchen Zeit proportional zur Länge. | keine: Kosten misst kein Konformitätstest |
| R-13.27/j | Wirft `keep` in `retain` eine Ausnahme, enthält der Vektor danach die bis dahin behaltenen Elemente, das aktuelle und alle noch nicht besuchten, in ihrer bisherigen Reihenfolge. Die schon verworfenen sind freigegeben. | Laufzeit |
| R-13.27/k | Wirft `equals` in `dedup` eine Ausnahme, enthält der Vektor danach die bis dahin behaltenen Elemente, das aktuelle und alle noch nicht besuchten, in ihrer bisherigen Reihenfolge. Die schon verworfenen sind freigegeben. | Laufzeit |
| R-13.27/l | `retain` und `dedup` nehmen nur einen Vektor `mut T[]`. Ein Abschnitt (`mut v[a..b]`) oder ein festes Array an dieser Stelle ist ein Fehler (R-4.31). | abgelehnt |
| R-13.27/m | Auch `reverse` und `permute` nehmen nur einen Vektor `mut T[]`, obwohl sie keine Länge ändern: Ein Abschnitt oder ein festes Array ist ein Fehler (R-4.31). | abgelehnt |
| R-13.27/n | `dedup` verlangt `T : Equatable<T>`; ein Aufruf mit einem Elementtyp, der das nicht erfüllt, ist ein Fehler (R-7.26). `reverse` und `retain` haben keine Schranke. | abgelehnt |

### R-13.28 Math, Konstanten und Runden

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.28/a | `Math` hat nur statische Member. `new Math()` und eine davon abgeleitete Klasse sind Fehler (R-13.1). | abgelehnt |
| R-13.28/b | `Math::PI` und `Math::E` sind Konstanten vom Typ `f64` mit den `f64`-Werten, die π und e am nächsten kommen; ihre Texte sind `3.141592653589793` und `2.718281828459045`. | Laufzeit |
| R-13.28/c | `sqrt`, `floor`, `ceil`, `trunc` und `round` nehmen ein `f64` und liefern ein `f64`. Ein Argument vom Typ `i32` oder `f32` wird umgewandelt, eines vom Typ `i64` ist ein Fehler (R-4.6). | abgelehnt, Laufzeit |
| R-13.28/d | `sqrt(x)` ist die nach IEEE 754 korrekt gerundete Quadratwurzel, auch für `f64::MAX` und den kleinsten positiven Wert. | Laufzeit |
| R-13.28/e | `sqrt(x)` ist NaN für jedes endliche `x < 0`. Die Wurzel von −0 ist −0, von 0 ist sie 0, von +∞ ist sie +∞ und von NaN ist sie NaN. | Laufzeit |
| R-13.28/f | `sqrt(-∞)` ist NaN; der Satz, dass ±∞ ±∞ bleibt, meint nur die vier Rundungsfunktionen. | Laufzeit |
| R-13.28/g | `floor(x)` ist die größte ganze Zahl, die nicht größer ist als `x`, also −3 für −2.5. | Laufzeit |
| R-13.28/h | `ceil(x)` ist die kleinste ganze Zahl, die nicht kleiner ist als `x`, also −2 für −2.5. | Laufzeit |
| R-13.28/i | `trunc(x)` ist der ganzzahlige Anteil von `x` Richtung null: 2 für 2.6 und −2 für −2.6. | Laufzeit |
| R-13.28/j | `round(x)` ist die nächstliegende ganze Zahl; genau in der Mitte wird von null weg gerundet (0.5 wird 1, 2.5 wird 3, −2.5 wird −3). | Laufzeit |
| R-13.28/k | `floor`, `ceil`, `trunc` und `round` liefern auch am Rand des Genauen den exakten Wert: `round(0.49999999999999994)` ist 0, `round(2251799813685249.5)` ist 2251799813685250, und ein Wert, der schon ganz ist, bleibt, auch `f64::MAX` und `f64::MIN`. | Laufzeit |
| R-13.28/l | Für `floor`, `ceil`, `trunc` und `round` bleibt NaN NaN, ±∞ bleibt ±∞, und ±0 bleibt ±0 mit seinem Vorzeichen. | Laufzeit |
| R-13.28/m | Ein negativer Wert, den `ceil`, `trunc` oder `round` zu null rundet, ergibt −0; ein positiver Wert, den `floor`, `trunc` oder `round` zu null rundet, ergibt 0. | Laufzeit |
| R-13.28/n | Die Funktionen von `cres.math` in Abschnitt 12 liefern im Debug- und im Releasemodus dasselbe; für `powInt` und `gcd` (R-13.101) gilt bei Überlauf R-4.14. | Laufzeit |

### R-13.29 clamp

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.29/a | `clamp(x, lo, hi)` mit `lo <= hi` liefert `lo` für `x < lo`, `hi` für `x > hi` und sonst `x`. Das gilt auch für ±∞ als `x` oder Grenze und für `lo == hi`. | Laufzeit |
| R-13.29/b | 0 und −0 gelten als gleich: `clamp(-0.0, 0.0, 1.0)` liefert `x`, also −0, und ein Aufruf mit `lo` 0 und `hi` −0 ist gültig und liefert die Grenze mit ihrem Vorzeichen. | Laufzeit |
| R-13.29/c | Ist `lo` größer als `hi`, ist der Aufruf in beiden Modi ein Programmfehler (`FailError`). | Laufzeit |
| R-13.29/d | Ist `lo` oder `hi` NaN, ist der Aufruf ein Programmfehler (`FailError`), auch wenn `x` NaN ist. | Laufzeit |
| R-13.29/e | Ist nur `x` NaN, ist das Ergebnis NaN. | Laufzeit |
| R-13.29/f | Die Meldung nennt `FailError`; ihr übriger Wortlaut ist nicht festgelegt. (F-84, offen) | keine: Der Wortlaut ist offen, also kann ihn kein Test widerlegen |

### R-13.30 Text

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.30/a | `lines(s)` teilt `s` an jedem `\n`; ein `\r` unmittelbar vor diesem `\n` entfällt, von mehreren nur das letzte. | Laufzeit |
| R-13.30/b | Kein anderes Zeichen trennt Zeilen: Ein `\r` ohne folgendes `\n`, auch am Ende, sowie U+0085, U+2028, U+000C und `\0` bleiben in der Zeile stehen. | Laufzeit |
| R-13.30/c | `lines` behält leere Zeilen; ein `\n` am Ende von `s` erzeugt keine weitere. `"\n"` ergibt also eine leere Zeile, `"\n\n"` zwei. | Laufzeit |
| R-13.30/d | `lines("")` ist ein leerer Vektor. | Laufzeit |
| R-13.30/e | `removePrefix(s, prefix)` liefert `s` ohne `prefix` am Anfang, einmal entfernt; beginnt `s` nicht mit `prefix` oder ist `prefix` leer, ist das Ergebnis `s`. | Laufzeit |
| R-13.30/f | `removeSuffix(s, suffix)` liefert `s` ohne `suffix` am Ende, einmal entfernt; endet `s` nicht mit `suffix` oder ist `suffix` leer, ist das Ergebnis `s`. | Laufzeit |
| R-13.30/g | `repeat(s, n)` hängt `s` `n`-mal aneinander; mit `n` gleich 0 ist das Ergebnis `""`, mit leerem `s` für jedes `n >= 0`, auch `i64::MAX`. | Laufzeit |
| R-13.30/h | `repeat(s, n)` mit nicht leerem `s` und `n < 0` ist in beiden Modi ein Programmfehler (`FailError`). | Laufzeit |
| R-13.30/i | `repeat("", n)` mit `n < 0` ist ebenfalls ein Programmfehler (`FailError`). (F-79, offen) | Laufzeit |
| R-13.30/j | `splitLimit(s, sep, limit)` teilt `s` von links an `sep` in höchstens `limit` Teile; der letzte Teil enthält den Rest mit allen weiteren `sep`. | Laufzeit |
| R-13.30/k | `splitLimit` mit `limit` gleich 1 und nicht leerem `sep` liefert `[s]`. Gibt es weniger Teile als `limit`, liefert es alle, auch mit `limit` gleich `i64::MAX`. | Laufzeit |
| R-13.30/l | `splitLimit` behält leere Teile am Anfang, in der Mitte und am Ende; für `s` gleich `""` ist das Ergebnis ein Vektor mit einem leeren Teil. | Laufzeit |
| R-13.30/m | `splitLimit` mit `limit < 1` und `splitLimit` mit leerem `sep` und `limit` größer als 1 sind in beiden Modi ein Programmfehler (`FailError`). | Laufzeit |
| R-13.30/n | `splitLimit` mit leerem `sep` ist auch mit `limit` gleich 1 ein Programmfehler (`FailError`). (F-79, offen) | Laufzeit |
| R-13.30/o | `lines` und `splitLimit` liefern bei jedem Aufruf einen neuen Vektor: Was das Programm an einem Ergebnis ändert, sieht ein zweiter Aufruf mit denselben Argumenten nicht. | Laufzeit |

### R-13.32 Deque

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.32/a | `new Deque<T>()` ist leer. `length()` ist die Anzahl der Elemente, `isEmpty()` sagt, ob sie 0 ist; nach `clear()` ist die Deque leer und lässt sich weiter benutzen. | Laufzeit |
| R-13.32/b | `pushBack(x)` hängt `x` hinten an, `pushFront(x)` vorne. Die Iteration läuft von vorn nach hinten: Was `pushFront` eingefügt hat, kommt vor den älteren Elementen. | Laufzeit |
| R-13.32/c | `popBack()` entfernt und liefert das hintere, `popFront()` das vordere Element, gleich von welcher Seite die Elemente kamen. | Laufzeit |
| R-13.32/d | `popBack()` und `popFront()` auf einer leeren Deque sind ein Programmfehler (`IndexError`). | Laufzeit |
| R-13.32/e | `front()` und `back()` leihen das vordere bzw. hintere Element und liefern bei einer leeren Deque `null`. Ist `T` nullbar, sieht ein Element `null` genauso aus (R-6.20). | Laufzeit |
| R-13.32/f | `clear()` und das Ende der Deque geben die Elemente von vorn nach hinten frei, gleich von welcher Seite sie kamen. | Laufzeit |
| R-13.32/g | `Deque<T>` ist ein `Iterable<T, i64>`: Sie passt an einen Parameter dieses Typs, und `for` und die Methoden des Mixins laufen von vorn nach hinten. | Laufzeit |
| R-13.32/h | Die Elemente werden verschoben: `Deque` geht für jeden Elementtyp, auch für eigene Objekte, und `popBack` und `popFront` übergeben den Besitz dem Aufrufer. | Laufzeit |
| R-13.32/i | Der Cursor ist der Index von vorn, ab 0; nach `pushFront` steht das neue Element an der Stelle 0. `at` mit einem Cursor außerhalb von 0 bis `length() - 1` ist ein Programmfehler (`IndexError`). | Laufzeit |
| R-13.32/j | `at` mit einem Cursor außerhalb von 0 bis `length() - 1` ist ein Programmfehler (`IndexError`); welche Zahl die Meldung nennt, ist nicht festgelegt. (F-84, offen) | Laufzeit |
| R-13.32/k | `done` und `next` nehmen nur Cursor, die `begin` oder `next` geliefert hat; was sie mit anderen Werten tun, ist nicht zugesagt. (F-89, offen) | Laufzeit |
| R-13.32/l | `pushFront`, `popFront`, `pushBack` und `popBack` brauchen im Mittel über viele Aufrufe konstante Zeit. | keine: Kosten misst kein Konformitätstest |

### R-13.33 getOrPut

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.33/a | Ist der Schlüssel vorhanden, liefert `getOrPut(key, factory)` einen Borrow auf seinen Wert und ruft `factory` nicht, auch wenn der Wert `null` ist. | Laufzeit |
| R-13.33/b | Fehlt der Schlüssel, ruft `getOrPut` die Factory einmal, setzt ihren Wert unter dem Schlüssel ein und liefert einen Borrow darauf. Der neue Eintrag steht am Ende der Einfügereihenfolge (R-13.17). | Laufzeit |
| R-13.33/c | Das Ergebnis ist ein veränderbarer Borrow: Änderungen über `ref mut`, als `mut`-Argument oder mit einer `mut`-Methode stehen danach in der Map. Ein Ziel einer Zuweisung ist der Aufruf selbst nicht (R-8.19). | abgelehnt, Laufzeit |
| R-13.33/d | `getOrPut` geht auch mit eigenen Objekten als Schlüssel: Ein neuer Schlüssel geht in die Map. Ist schon ein gleicher da, bleibt dieser, und der übergebene wird mit dem Aufruf freigegeben. | Laufzeit |
| R-13.33/e | `getOrPut` ist eine `mut`-Methode: An einer nur lesend geliehenen Map ist der Aufruf ein Fehler (R-5.10), ebenso eine Factory, die die Map liest. Liest sie die Map über einen anderen `shared`-Halter, ist das ein `BorrowError`. | abgelehnt, Laufzeit |

### R-13.37 Transzendente Funktionen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.37/a | `Math::pow(x, y)`, `Math::exp(x)`, `Math::log(x)`, `Math::sin(x)`, `Math::cos(x)` und `Math::tan(x)` nehmen `f64` und liefern als `f64` einen Näherungswert von `x` hoch `y`, e hoch `x`, dem natürlichen Logarithmus sowie Sinus, Kosinus und Tangens von `x` in Radiant. | Laufzeit |
| R-13.37/b | Die Ergebnisse dürfen sich zwischen Plattformen unterscheiden und sind nicht bitgleich. | keine: Eine Erlaubnis, die kein Programm widerlegen kann |
| R-13.37/c | Auf einer Plattform liefert derselbe Aufruf mit denselben Argumenten immer denselben Wert. | Laufzeit |
| R-13.37/d | Auf einer Plattform rechnen der Debug- und der Releasemodus gleich. | keine: Der Wert hängt von der Plattform ab, also kann ihn kein Test nennen; die Modi vergleicht ein Werkzeug |
| R-13.37/e | Die Sonderfälle folgen Anhang F der C-Norm: `pow(x, 0)` und `pow(1, y)` sind 1, auch mit NaN, `log(0)` ist −∞, `log(x)` mit `x < 0` und `sin`, `cos`, `tan` von ±∞ sind NaN. Ein Überlauf ergibt ±∞, und keine der Funktionen wirft oder löst einen Programmfehler aus. (F-78, offen) | Laufzeit |
| R-13.37/f | Wie genau ein Ergebnis ist, das nicht unter R-13.37/e fällt, ist nicht zugesagt. (F-78, offen) | keine: Kein Programm kann es prüfen |

### R-13.38 Zählen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.38/a | `Vectors::count(s, x)` liefert, wie viele Elemente des Slice nach `equals` gleich `x` sind. Ein leerer Slice und ein Wert, der nicht vorkommt, ergeben 0. | Laufzeit |
| R-13.38/b | `count` verlangt `T : Equatable<T>`; ein Aufruf mit einem Typ, der das nicht erfüllt, ist ein Fehler (R-7.26). | abgelehnt |
| R-13.38/c | `count` vergleicht `f32` und `f64` nach IEEE: Die Zahl der Vorkommen von NaN ist immer 0, und `-0.0` zählt als `0.0`. (F-86, offen) | Laufzeit |
| R-13.38/d | Wie `count` `equals` ruft, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |

### R-13.39 Prädikate

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.39/a | `Vectors::any(s, predicate)` ist `true`, wenn das Prädikat für mindestens ein Element wahr ist. Es prüft die Elemente von vorn und endet beim ersten, für das es wahr ist. | Laufzeit |
| R-13.39/b | `Vectors::all(s, predicate)` ist `true`, wenn das Prädikat für jedes Element wahr ist. Es prüft die Elemente von vorn und endet beim ersten, für das es falsch ist. | Laufzeit |
| R-13.39/c | `Vectors::none(s, predicate)` ist `true`, wenn das Prädikat für kein Element wahr ist. Es prüft die Elemente von vorn und endet beim ersten, für das es wahr ist. | Laufzeit |
| R-13.39/d | Für einen leeren Slice liefert `any` `false`, `all` `true` und `none` `true`, gleich welches Prädikat. | Laufzeit |

### R-13.40 Text-Hilfen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.40/a | `isBlank(s)` ist wahr, wenn `s` leer ist oder nur aus Leerraum wie bei `trim()` besteht, auch aus U+00A0; sonst ist es falsch, auch für U+200B und `\0`. | Laufzeit |
| R-13.40/b | `substringBefore(s, delimiter)` liefert den Teil von `s` vor dem ersten Vorkommen von `delimiter`; fehlt `delimiter`, ist das Ergebnis `s`. | Laufzeit |
| R-13.40/c | `substringAfter(s, delimiter)` liefert den Teil von `s` nach dem ersten Vorkommen von `delimiter`; fehlt `delimiter`, ist das Ergebnis `""`. | Laufzeit |
| R-13.40/d | `capitalize(s)` mit einem Buchstaben am Anfang liefert ihn groß und alle weiteren Buchstaben klein; `capitalize("")` ist `""`. | Laufzeit |
| R-13.40/e | `capitalize` ändert am Anfang nur das erste Zeichen: Ist es kein Buchstabe, bleibt es, und der Rest wird klein (`"1ABC"` wird `"1abc"`). (F-77, offen) | Laufzeit |
| R-13.40/f | `capitalize` wandelt das erste Zeichen wie `toUpper()` von `string` um, mit der vollen Abbildung und nicht in die Titelform: `"ßa"` wird `"SSa"`. (F-77, offen) | Laufzeit |
| R-13.40/g | `capitalize` macht den Rest für sich allein klein, ohne Blick auf das erste Zeichen: `"ΑΣ"` wird `"Ασ"`, `"ΑΒΣ"` wird `"Αβς"`. (F-77, offen) | Laufzeit |
| R-13.40/h | `toUpperCase(s)` und `toLowerCase(s)` wandeln jeden Buchstaben mit einer Abbildung auf ein Zeichen in seine große bzw. kleine Form um; alle anderen Zeichen bleiben, und `""` bleibt leer. | Laufzeit |
| R-13.40/i | `toUpperCase(s)` ist `s.toUpper()` und `toLowerCase(s)` ist `s.toLower()`, mit der vollen Abbildung (R-13.13): `toUpperCase("straße")` ist `"STRASSE"`. (F-77, offen) | Laufzeit |
| R-13.40/j | `substringBefore` und `substringAfter` mit leerem `delimiter` sind in beiden Modi ein Programmfehler (`FailError`). | Laufzeit |

### R-13.41 Math-Ergänzungen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.41/a | `log10(x)` ist der Logarithmus zur Basis 10: rund 3 für 1000 und rund −2 für 0.01. | Laufzeit |
| R-13.41/b | `hypot(x, y)` ist die Wurzel aus `x² + y²`, gleich welches Vorzeichen die Argumente haben. | Laufzeit |
| R-13.41/c | `hypot` läuft in den Zwischenwerten nicht über: `hypot(1.0e200, 1.0e200)` ist endlich. Ist ein Argument ±∞, ist das Ergebnis +∞, auch neben NaN. (F-78, offen) | Laufzeit |
| R-13.41/d | `atan2(y, x)` nimmt zuerst `y` und dann `x` und liefert den Winkel des Punkts (`x`, `y`) zur x-Achse in Radiant, zwischen −π und π und im richtigen Quadranten. | Laufzeit |
| R-13.41/e | Auf der y-Achse (`x` gleich 0) ist `atan2(y, x)` rund π/2 für `y > 0` und rund −π/2 für `y < 0`. | Laufzeit |
| R-13.41/f | `atan2` folgt mit ±0, ±∞ und NaN IEEE 754, Abschnitt 9.2: `atan2(0.0, 0.0)` ist 0, `atan2(0.0, -1.0)` ist rund π und `atan2(-0.0, -1.0)` rund −π. (F-78, offen) | Laufzeit |
| R-13.41/g | `sinh(x)`, `cosh(x)` und `tanh(x)` sind Sinus, Kosinus und Tangens hyperbolicus von `x`. | Laufzeit |
| R-13.41/h | Die Sonderfälle von `log10`, `sinh`, `cosh` und `tanh` folgen Anhang F der C-Norm: `log10(0)` ist −∞, `log10(x)` mit `x < 0` ist NaN, `tanh(±∞)` ist ±1, und ein Überlauf ergibt ±∞. Keine der Funktionen wirft oder löst einen Programmfehler aus. (F-78, offen) | Laufzeit |
| R-13.41/i | `toDegrees(x)` ist genau der Wert von `x * 180 / PI`, von links nach rechts in `f64` gerechnet, auf jeder Plattform. | Laufzeit |
| R-13.41/j | `toRadians(x)` ist genau der Wert von `x * PI / 180`, von links nach rechts in `f64` gerechnet, auf jeder Plattform. | Laufzeit |
| R-13.41/k | Für `toDegrees` und `toRadians` gilt die Formel auch am Rand: NaN bleibt NaN, ±∞ bleibt ±∞, ±0 bleibt ±0, und läuft das Produkt über, ist das Ergebnis ±∞. | Laufzeit |
| R-13.41/l | Die Ergebnisse von `log10`, `hypot`, `atan2`, `sinh`, `cosh` und `tanh` dürfen sich zwischen Plattformen unterscheiden und sind nicht bitgleich. | keine: Eine Erlaubnis, die kein Programm widerlegen kann |

### R-13.42 Iter: Hilfen mit sofortiger Auswertung

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.42/a | Die Ergebnisse von `filter`, `take` und `chain` teilen die Elemente mit der Quelle: Es sind dieselben Objekte (`same`), und sie leben weiter, wenn die Quelle endet. | Laufzeit |
| R-13.42/b | Die Quelle ist `Slice<shared T>`. Ein Vektor, der seine Objekte allein besitzt (`Box[]`), ist keine Quelle; der Aufruf ist ein Fehler (R-4.31). | abgelehnt |
| R-13.42/c | `map`, `filter`, `take`, `flatMap` und `chain` liefern immer einen neuen Vektor, auch wenn er alle Elemente der Quelle enthält: Eine spätere Änderung des einen ändert den anderen nicht. Die Lambdas laufen während des Aufrufs, nicht erst beim Lesen des Ergebnisses. | Laufzeit |
| R-13.42/d | Vor Grundwerten und `string` bedeutet `shared` nichts: Ein `i64[]` oder `string[]` ist eine Quelle für `Slice<shared T>`, und das Ergebnis enthält die Werte. | Laufzeit |
| R-13.42/e | Auch vor den anderen kopierbaren Typen (R-5.26), also Tupeln, `T?` und Enums ohne Daten, ändert `shared` nichts: Ein `(i64, string)[]` ist eine Quelle für `Slice<shared T>`. | Laufzeit |
| R-13.42/f | Ein Lambda `(i64 x) => x + 1` passt an `Func<shared i64, shared i64>`, denn `shared` ändert vor einem kopierbaren Typ nichts. Ein Funktionswert vom Typ `Func<i64, i64>` passt nicht: Die beiden Funktionstypen sind verschieden (R-4.43, R-10.14). | abgelehnt, Laufzeit |
| R-13.42/g | `Iter::map(source, f)` liefert zu jedem Element der Quelle das Ergebnis von `f`, in derselben Reihenfolge und Anzahl; der Typ des Ergebnisses darf ein anderer sein. Eine leere Quelle ergibt einen leeren Vektor. | Laufzeit |
| R-13.42/h | `Iter::filter(source, p)` liefert die Elemente, für die `p` wahr ist, in ihrer Reihenfolge, einen leeren Vektor, wenn es keines gibt. | Laufzeit |
| R-13.42/i | `Iter::take(source, n)` liefert die ersten `n` Elemente, alle, wenn die Quelle weniger hat (auch bei `i64::MAX`), und keines bei `n = 0` und negativem `n`. | Laufzeit |
| R-13.42/j | `Iter::flatMap(source, f)` hängt die Vektoren `shared U[]`, die `f` zu den Elementen liefert, in der Reihenfolge der Quelle aneinander. Ein leerer Vektor trägt nichts bei. | Laufzeit |
| R-13.42/k | `Iter::chain(source, second)` liefert die Elemente von `source`, danach die von `second`. Jede der beiden Quellen darf leer sein. | Laufzeit |
| R-13.42/l | `map`, `filter` und `flatMap` rufen `f` bzw. `p` genau einmal je Element, in der Reihenfolge der Quelle. (F-88, offen) | Laufzeit |

### R-13.58 Base64

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.58/a | `EncodingException` ist eine `FormatException` mit dem öffentlichen Feld `position` vom Typ `i64`; ihr Konstruktor nimmt die Meldung und die Position. | Laufzeit |
| R-13.58/b | `Base64::encode` liefert das Standardalphabet von RFC 4648 (mit `+` und `/`) und füllt die letzte Gruppe mit `=` auf vier Zeichen auf; ohne Bytes ist das Ergebnis `""`. | Laufzeit |
| R-13.58/c | `Base64::encodeUrl` liefert das URL-Alphabet, mit `-` und `_` statt `+` und `/`. | Laufzeit |
| R-13.58/d | `Base64::encodeUrl` füllt nicht auf: Ein Byte ergibt zwei Zeichen, zwei Bytes ergeben drei. | Laufzeit |
| R-13.58/e | `Base64::decode` liefert aus dem Ergebnis von `encode` und `Base64::decodeUrl` aus dem von `encodeUrl` dieselben Bytes zurück, aus `""` einen leeren Vektor. | Laufzeit |
| R-13.58/f | `Base64::decode` lehnt mit einer Exception ab, was `encode` nicht erzeugt: Leerraum und Zeilenumbrüche, `-` und `_`, jedes andere fremde Zeichen, eine fehlende, unvollständige oder überzählige Auffüllung, `=` in der Mitte und Text hinter der Auffüllung. | Laufzeit |
| R-13.58/g | `Base64::decodeUrl` lehnt mit einer Exception Leerraum, `+` und `/`, jedes andere fremde Zeichen, `=` in der Mitte und eine letzte Gruppe aus nur einem Zeichen ab. | Laufzeit |
| R-13.58/h | Beide Decoder lehnen eine letzte Gruppe ab, deren überzählige Bits nicht null sind (`"Zh=="`, `"Zm9="`, bei `decodeUrl` auch `"Zh"`). | Laufzeit |
| R-13.58/i | `Base64::decodeUrl` nimmt einen Text ohne Auffüllung und mit vollständiger Auffüllung an: `"Zg"` und `"Zg=="` ergeben dasselbe Byte. | Laufzeit |
| R-13.58/j | `Base64::decodeUrl` lehnt jede andere Zahl von `=` ab: `"Zg="` und `"Zm9v="` sind eine `EncodingException`. (F-76, offen) | Laufzeit |
| R-13.58/k | Die Exception beider Decoder ist eine `EncodingException`. `position` ist die Stelle des fremden Zeichens, des falsch stehenden `=` oder des Zeichens mit den überzähligen Bits; bei einer unvollständigen letzten Gruppe ist sie `text.length`, auch wenn deren letztes Zeichen überzählige Bits trägt. Sonst gilt bei mehreren Fehlern die kleinste Stelle. (F-76, offen) | Laufzeit |
| R-13.58/l | Der Wortlaut von `message` einer `EncodingException` aus der Bibliothek ist nicht festgelegt. (F-84, offen) | keine: Der Wortlaut ist offen, also kann ihn kein Test widerlegen |

### R-13.59 Hex

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.59/a | `Hex::encode` liefert je Byte genau zwei Hex-Ziffern, die höhere zuerst und mit kleinen Buchstaben; ohne Bytes ist das Ergebnis `""`. | Laufzeit |
| R-13.59/b | `Hex::decode` liest je zwei Hex-Ziffern als ein Byte und nimmt große und kleine Buchstaben an, auch gemischt; aus `""` wird ein leerer Vektor. | Laufzeit |
| R-13.59/c | Enthält der Text ein Zeichen, das keine Hex-Ziffer ist, wirft `Hex::decode` eine `EncodingException`, deren `position` die Stelle dieses Zeichens ist, bei mehreren die des ersten. Das gilt auch, wenn die Zahl der Zeichen ungerade ist: `"00g"` meldet 2. | Laufzeit |
| R-13.59/d | Hex-Ziffern sind nur `0` bis `9`, `a` bis `f` und `A` bis `F`: Leerraum, ein `x` wie in `0x00`, `\0` und Ziffern außerhalb von ASCII werden abgelehnt. | Laufzeit |
| R-13.59/e | Sind alle Zeichen Hex-Ziffern und ist ihre Zahl ungerade, wirft `Hex::decode` eine `EncodingException` mit `text.length` als `position`: `"abc"` meldet 3. | Laufzeit |
| R-13.59/f | `Hex::encode` liefert `string` und `Hex::decode` liefert `byte[]`; keine der beiden Methoden ist `nodiscard`. (F-90, offen) | angenommen |

### R-13.60 UTF-16

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.60/a | `Utf16::encode(text, bigEndian)` liefert je Code-Einheit von `text` zwei Bytes, mit `true` das hohe zuerst, mit `false` das niedrige. Ein Zeichen über U+FFFF ergibt zwei Einheiten, das hohe Surrogat zuerst. | Laufzeit |
| R-13.60/b | `Utf16::decode(data, bigEndian)` liest Bytes in derselben Reihenfolge als Text zurück; ohne Bytes ist das Ergebnis `""`. | Laufzeit |
| R-13.60/c | `Utf16::units(text)` liefert die Code-Einheiten von `text` als `ui16[]`, und `Utf16::fromUnits` liefert aus ihnen den Text zurück. | Laufzeit |
| R-13.60/d | `Utf16::decode` wirft bei einer ungeraden Zahl von Bytes, `decode` und `fromUnits` werfen bei einem hohen Surrogat ohne folgendes tiefes und bei einem einzelnen tiefen Surrogat eine `EncodingException`. | Laufzeit |
| R-13.60/e | Bei einem Surrogat ohne Partner ist `position` die Stelle seiner Einheit, bei `fromUnits` gezählt in Einheiten, bei `decode` in Bytes: `[0x41, 0xDC00]` meldet 1, dieselben Einheiten als Bytes melden 2. | Laufzeit |
| R-13.60/f | Bei einer ungeraden Zahl von Bytes ist `position` die Stelle des letzten Bytes, wenn es davor keinen Fehler gibt. (F-76, offen) | Laufzeit |
| R-13.60/g | Enthält die Eingabe von `decode` oder `fromUnits` mehrere Fehler, gilt der mit der kleinsten `position`. (F-76, offen) | Laufzeit |
| R-13.60/h | `Utf16` schreibt keine BOM und entfernt keine: Am Anfang der Eingabe ist sie das Zeichen U+FEFF. | Laufzeit |
| R-13.60/i | `Utf16::encode` liefert `byte[]`, `Utf16::decode` und `Utf16::fromUnits` liefern `string`; keine Methode von `Utf16` ist `nodiscard`. (F-90, offen) | angenommen |

### R-13.61 Sichten

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.61/a | `Iter::chunked(source, size)` zerlegt die Quelle in aufeinanderfolgende Stücke aus `size` Elementen; nur das letzte darf kürzer sein. Ist `size` mindestens so groß wie die Länge, gibt es ein Stück mit allen Elementen; eine leere Quelle ergibt keines. | Laufzeit |
| R-13.61/b | `Iter::windowed(source, size, step)` liefert die Fenster aus genau `size` Elementen, die bei 0, `step`, 2 · `step`, … beginnen und ganz in der Quelle liegen. `step` darf größer als `size` sein; eine Quelle kürzer als `size` ergibt keines. Auch `i64::MAX` ist für beide erlaubt und läuft nicht über. | Laufzeit |
| R-13.61/c | `Iter::zip(first, second)` liefert die Paare der Elemente am selben Index, so viele, wie die kürzere Quelle Elemente hat, gleich welche der beiden es ist. Ist eine leer, ist das Ergebnis leer. | Laufzeit |
| R-13.61/d | Stücke, Fenster und Paare teilen die Elemente mit der Quelle (`shared T`): Es sind dieselben Objekte, auch wenn eines in mehreren Fenstern steht. | Laufzeit |
| R-13.61/e | Auch bei kopierbaren Elementtypen haben die Ergebnisse den Typ mit `shared`: `i64[][] c = Iter::chunked(n, 2);` und `(i64, string)[] z = Iter::zip(n, w);` sind Fehler (R-4.31). | abgelehnt |
| R-13.61/f | Ein `size` oder `step` unter 1 ist in `chunked` und `windowed` ein Programmfehler (`FailError`), auch wenn die Quelle leer oder kürzer als `size` ist. | Laufzeit |

### R-13.98 string, StringView, StringBuilder

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.98/a | `string.lastIndexOf(part)` liefert die Stelle des letzten Vorkommens von `part`, gezählt in Zeichen, und `null`, wenn es keines gibt. Der leere Text wird bei `length` gefunden, im leeren Text also bei 0. | Laufzeit |
| R-13.98/b | `string.lastIndexOf(part, start)` liefert das letzte Vorkommen, das bei oder vor `start` beginnt; es darf hinter `start` enden. Gibt es keines, ist das Ergebnis `null`; der leere Text wird bei `start` gefunden. | Laufzeit |
| R-13.98/c | Bei `string.lastIndexOf(part, start)` sind alle `start` von 0 bis einschließlich `length` erlaubt. Jeder andere Wert ist ein `IndexError`, auch wenn `part` leer ist oder nicht vorkommt. | Laufzeit |
| R-13.98/d | `string.trimStart()` lässt den Leerraum am Anfang weg, `string.trimEnd()` den am Ende; das jeweils andere Ende bleibt. Leerraum ist derselbe wie bei `trim()`: jedes Zeichen mit `isWhitespace()`, auch U+00A0, aber nicht U+200B. | Laufzeit |
| R-13.98/e | `string.isEmpty()` ist genau dann wahr, wenn `length` 0 ist; ein Text aus einem Leerzeichen oder einem NUL-Zeichen ist nicht leer. | Laufzeit |
| R-13.98/f | `string.chars()` liefert die Zeichen des Texts in ihrer Reihenfolge als neuen `char[]`, ein Element je Zeichen. Eine Änderung am Vektor ändert den Text nicht. | Laufzeit |
| R-13.98/g | `string.equalsIgnoreCase(other)` ist genau dann wahr, wenn beide Texte gleich viele Zeichen haben und je zwei Zeichen an derselben Stelle nach `char.toLower()` gleich sind. Es gilt die einfache Abbildung, ohne Sprachregeln und ohne Normalisierung: `ß` ist nicht `SS`, `Σ` nicht `ς`, das Kelvin-Zeichen U+212A aber `k`. | Laufzeit |
| R-13.98/h | `string.compareIgnoreCase(other)` liefert −1, 0 oder 1 nach dem ersten Paar von Zeichen, das sich nach `toLower()` unterscheidet, verglichen nach ihrem Skalarwert. Ist der eine Text ein Anfangsstück des anderen, ist er kleiner. | Laufzeit |
| R-13.98/i | `StringView.isEmpty()` ist genau dann wahr, wenn die Sicht kein Zeichen hat. `StringView.contains(part)` ist genau dann wahr, wenn `part` ganz in der Sicht vorkommt; Text davor und dahinter zählt nicht, und der leere Text kommt immer vor. | Laufzeit |
| R-13.98/j | `StringView.indexOf(part, start)` sucht in der Sicht ab der Stelle `start` und liefert die Stelle des ersten Vorkommens oder `null`. `start` und das Ergebnis zählen vom Anfang der Sicht; der leere Text wird bei `start` gefunden. | Laufzeit |
| R-13.98/k | Bei `StringView.indexOf(part, start)` ist `start` außerhalb von 0 bis einschließlich der Länge der Sicht ein `IndexError`, auch wenn der Quelltext dort noch Zeichen hat. | Laufzeit |
| R-13.98/l | `StringView.lastIndexOf(part)` liefert die Stelle des letzten Vorkommens in der Sicht, gezählt von ihrem Anfang, oder `null`. Der leere Text wird bei der Länge der Sicht gefunden. | Laufzeit |
| R-13.98/m | `StringView.trimStart()` lässt den Leerraum am Anfang der Sicht weg, denselben wie `string.trimStart()`; das Ende bleibt. | Laufzeit |
| R-13.98/n | Das Ergebnis von `StringView.trimStart()` ist eine `StringView` auf denselben Quelltext, wie bei `trim()` und `trimEnd()` (R-13.148). (F-90, offen) | Laufzeit |
| R-13.98/o | `StringBuilder.isEmpty()` ist genau dann wahr, wenn `length()` 0 ist: am Anfang, nach dem Anhängen nur leerer Texte und nach `truncate(0)` oder `clear()`. | Laufzeit |
| R-13.98/p | `StringBuilder.appendInt(n)` und `appendFloat(x)` hängen den Text von `n.toString()` bzw. `x.toString()` ans Ende an; was schon da ist, bleibt (Einzelheiten in R-13.108). | Laufzeit |
| R-13.98/q | `appendInt` und `appendFloat` sind `mut`-Methoden wie `append`: Über einen lesenden Borrow ist der Aufruf ein Fehler nach R-5.10. (F-90, offen) | abgelehnt |
| R-13.98/r | `StringBuilder.truncate(length)` behält die ersten `length` Zeichen und entfernt den Rest; gezählt werden Zeichen, nicht Bytes. Mit `length()` ändert es nichts, mit 0 bleibt der leere Text, und danach lässt sich weiter anhängen. | Laufzeit |
| R-13.98/s | `StringBuilder.truncate(length)` mit einem `length` unter 0 oder über `length()` ist ein `IndexError`. | Laufzeit |
| R-13.98/t | `StringBuilder.truncate` ist eine `mut`-Methode: Über einen lesenden Borrow ist der Aufruf ein Fehler nach R-5.10. | abgelehnt |
| R-13.98/u | `StringBuilder.isEmpty()` ist `nodiscard` wie `length()` und `toString()`: `discard b.isEmpty();` ist ein Fehler nach R-8.15. (F-90, offen) | abgelehnt |

### R-13.99 Vektoren

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.99/a | `T[].isEmpty()` ist genau dann wahr, wenn `length` 0 ist, und geht für jeden Elementtyp. | Laufzeit |
| R-13.99/b | `T[].lastIndexOf(x)` liefert die Stelle des letzten Elements, das gleich `x` ist, und `null`, wenn keines gleich ist, auch am leeren Vektor. Gleich heißt wie bei `indexOf`: nach `equals` des Elementtyps, bei `shared P` nach `equals` von `P` und nicht nach der Identität. | Laufzeit |
| R-13.99/c | `T[].lastIndexOf` verlangt `T : Equatable<T>`: Erfüllt der Elementtyp die Schranke nicht, ist der Aufruf ein Fehler nach R-7.26. | abgelehnt |
| R-13.99/d | Wie oft und an welchem Element `lastIndexOf` `equals` ruft, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |
| R-13.99/e | Bei `f32` und `f64` vergleicht `lastIndexOf` nach IEEE 754 wie `==`, `contains` und `indexOf` (R-13.17): Ein NaN wird nie gefunden, und `0.0` findet `-0.0`. (F-86, offen) | Laufzeit |
| R-13.99/f | `T[].append(other)` verschiebt alle Elemente von `other` in ihrer Reihenfolge ans Ende des Empfängers, auch in einen leeren Vektor und aus einem leeren. Es geht für jeden Elementtyp, auch für eigene Objekte und Vektoren. | Laufzeit |
| R-13.99/g | `append` übernimmt `other` (`own T[]`): Eine übergebene Variable ist danach verschoben, und sie zu lesen ist ein Fehler nach R-5.3. Ebenso ist es ein Fehler, den Empfänger selbst zu übergeben. | abgelehnt |
| R-13.99/h | `T[].reserve(capacity)` ändert weder Länge noch Elemente, gleich ob `capacity` 0, kleiner oder größer als die Länge ist. Mehr, als der Rechner hergibt, bleibt ohne Wirkung und ist kein Programmfehler. | Laufzeit |
| R-13.99/i | `T[].reserve` mit einem negativen `capacity` wirft eine `ArgumentException`; der Vektor bleibt, wie er war. | Laufzeit |
| R-13.99/j | `T[].swap(i, j)` tauscht die Elemente an `i` und `j`, für jeden Elementtyp und in jeder Reihenfolge der beiden Stellen. Mit `i == j` ändert es nichts. | Laufzeit |
| R-13.99/k | `T[].swap(i, j)` ist ein `IndexError`, wenn `i` oder `j` unter 0 oder nicht unter `length` liegt, auch wenn beide gleich sind. | Laufzeit |
| R-13.99/l | `append`, `reserve` und `swap` sind `mut`-Methoden: Über einen lesenden Borrow ist der Aufruf ein Fehler nach R-5.10. | abgelehnt |
| R-13.99/m | Ein Vektor hat keine Methode `slice`: `v.slice(0, 1)` ist ein Fehler nach R-7.1. Einen Abschnitt schreibt man `v[a..b]` (R-4.30). | abgelehnt |

### R-13.100 Elemente kopieren; Vectors

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.100/a | `T[].addAll(other)` hängt Kopien der Elemente von `other` in ihrer Reihenfolge an; `other` ist ein Vektor, ein Abschnitt oder ein festes Array und bleibt unverändert. Es geht für jeden kopierbaren Elementtyp: Grundwerte, `string`, `T?`, kopierbare Tupel und `shared`-Elemente. | Laufzeit |
| R-13.100/b | Bei `shared`-Elementen ist die Kopie der Verweis: Nach `addAll` teilen beide Vektoren dieselben Objekte. | Laufzeit |
| R-13.100/c | Ist der Elementtyp nicht kopierbar, etwa eine eigene Klasse oder ein Vektor, ist `addAll` ein Fehler nach R-7.26. | abgelehnt |
| R-13.100/d | In einem generischen Rumpf ist `addAll` an einem `T[]` nur erlaubt, wenn `T` die Schranke `Copyable` trägt, aus der Klasse oder aus einer `where`-Klausel; sonst ist der Aufruf ein Fehler nach R-7.26. | abgelehnt, Laufzeit |
| R-13.100/e | `other` darf weder der Empfänger selbst noch ein Abschnitt von ihm sein: `v.addAll(v[0..1])` ist ein Fehler nach R-5.10. Ist ein Abschnitt erst zur Laufzeit einer des Empfängers, über einen zweiten `shared`-Verweis auf dasselbe Objekt, ist der Aufruf ein `BorrowError` (Kapitel 5). | abgelehnt, Laufzeit |
| R-13.100/f | `T[].addAll` ist eine `mut`-Methode: Über einen lesenden Borrow ist der Aufruf ein Fehler nach R-5.10. | abgelehnt |
| R-13.100/g | Ist `other` zur Laufzeit derselbe Vektor wie der Empfänger, erreicht über einen zweiten `shared`-Verweis, hängt `addAll` die Elemente an, die der Vektor vor dem Aufruf hatte. (F-92, offen) | Laufzeit |
| R-13.100/h | `Vectors::minIndex(s)` und `Vectors::maxIndex(s)` liefern die Stelle des kleinsten bzw. größten Elements nach `compareTo`, gezählt vom Anfang von `s`. Bei Gleichstand ist es die kleinste Stelle, für einen leeren Abschnitt `null`; die Elemente müssen nicht kopierbar sein. | Laufzeit |
| R-13.100/i | `Vectors::minIndex` und `Vectors::maxIndex` verlangen `T : Comparable<T>`; sonst ist der Aufruf ein Fehler nach R-7.26. | abgelehnt |
| R-13.100/j | Auch mit NaN folgen `minIndex` und `maxIndex` der Ordnung von `compareTo` (R-13.7): NaN ist größer als jede Zahl, und `-0.0` und `0.0` sind gleich. (F-86, offen) | Laufzeit |
| R-13.100/k | `Vectors::sumInt(s)` liefert die Summe der Elemente, für einen leeren Abschnitt 0. | Laufzeit |
| R-13.100/l | Passt die Summe nicht in `i64`, ist das bei `Vectors::sumInt` im Debugmodus ein `OverflowError`; im Releasemodus rechnet es modulo 2⁶⁴. | Laufzeit |
| R-13.100/m | `Vectors::sumInt` addiert von links nach rechts, und jede einzelne Addition folgt R-4.14: Auch eine Zwischensumme außerhalb von `i64` ist im Debugmodus ein `OverflowError`. (F-94, offen) | Laufzeit |
| R-13.100/n | `Vectors::sumFloat(s)` addiert die Elemente von links nach rechts und rundet nach jeder Addition; für einen leeren Abschnitt ist das Ergebnis 0. | Laufzeit |
| R-13.100/o | Die Summe von `Vectors::sumFloat` beginnt mit `0.0`: Über lauter `-0.0` ist sie `0.0` und nicht `-0.0`. (F-94, offen) | Laufzeit |
| R-13.100/p | `Vectors::reverse(v)` kehrt die Reihenfolge um (R-13.27), und `Random.shuffle(v)` liefert für einen Startwert genau die Reihenfolge aus R-13.25; beide gehen für jeden Elementtyp. | Laufzeit |
| R-13.100/q | `Random.shuffle` braucht Zeit proportional zur Länge des Vektors. | keine: Kosten misst kein Konformitätstest |

### R-13.101 Zahlen, char, Fmt, Math

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.101/a | An `f32` und `f64` ist `isNaN()` nur für NaN wahr, `isInfinite()` nur für plus und minus unendlich und `isFinite()` für jeden anderen Wert, auch für `-0.0` und `N::MAX`. Für jeden Wert ist genau eines von ihnen wahr. | Laufzeit |
| R-13.101/b | `f32` und `f64` haben die Konstanten `NAN`, `INFINITY` und `NEGATIVE_INFINITY` mit den Texten `NaN`, `Infinity` und `-Infinity`. | Laufzeit |
| R-13.101/c | `N::EPSILON` ist der Abstand von 1 zum nächstgrößeren Wert von `N`: 2⁻⁵² bei `f64` und 2⁻²³ bei `f32`. | Laufzeit |
| R-13.101/d | `N::parse(s, radix)` liest jeder Ganzzahltyp `N` zur Basis `radix`, mit `a` bis `z` und `A` bis `Z` für die Ziffern ab 10. Erlaubt ist ein `-` davor und sind Nullen am Anfang; der ganze Bereich von `N` lässt sich lesen. | Laufzeit |
| R-13.101/e | `N::parse(s, radix)` wirft eine `FormatException` bei leerem Text, `-` allein, einem `+`, einem Präfix wie `0x`, Leerraum, `_`, einer Ziffer, die es zur Basis nicht gibt, und einem Wert außerhalb von `N`. Zur Basis 36 ist `x` in `0x10` eine Ziffer und kein Präfix. | Laufzeit |
| R-13.101/f | `N::tryParse(s, radix)` liefert, was `parse(s, radix)` liefert, und `null`, wo `parse` eine `FormatException` wirft. | Laufzeit |
| R-13.101/g | `n.toString(radix)` liefert den Wert zur Basis `radix` ohne Nullen am Anfang und ohne Präfix, Ziffern ab 10 als Kleinbuchstaben. Negative Werte beginnen mit `-`, auch `N::MIN`; 0 ist `0`. | Laufzeit |
| R-13.101/h | `popCount()`, `leadingZeros()` und `trailingZeros()` zählen in der Breite des Typs, negative Werte im Zweierkomplement: die gesetzten Bits, die Nullbits über dem höchsten und die unter dem niedrigsten gesetzten. Für 0 liefern die beiden letzten die Breite; das Ergebnis ist ein `i32`. | Laufzeit |
| R-13.101/i | `n.sign()` liefert −1, 0 oder 1 im Typ von `n`, bei einem vorzeichenlosen Typ also 0 oder 1. | Laufzeit |
| R-13.101/j | `N::parse(s, radix)` und `n.toString(radix)` nehmen jede Basis von 2 bis 36. Jede andere, auch 0 und eine negative, wirft eine `ArgumentException`. | Laufzeit |
| R-13.101/k | Auch `N::tryParse(s, radix)` wirft bei einer Basis außerhalb von 2 bis 36 eine `ArgumentException`; `null` gibt es nur statt der `FormatException`. (F-80, offen) | Laufzeit |
| R-13.101/l | `c.digitValue(radix)` liefert für `0` bis `9` den Wert der Ziffer, wenn er kleiner als `radix` ist, sonst `null`. Auch ein Zeichen, das weder Ziffer noch Buchstabe ist, ergibt `null`. | Laufzeit |
| R-13.101/m | Ziffern ab 10 sind für `digitValue` wie für `parse(s, radix)` nur die Buchstaben `a` bis `z` und `A` bis `Z`. Jedes andere Zeichen, auch eine Dezimalziffer oder ein Buchstabe außerhalb von ASCII, ergibt `null`. (F-80, offen) | Laufzeit |
| R-13.101/n | `digitValue` mit einer Basis außerhalb von 2 bis 36 wirft eine `ArgumentException`, auch wenn das Zeichen keine Ziffer ist. (F-80, offen) | Laufzeit |
| R-13.101/o | `Fmt::padLeft(s, width, fill)` und `Fmt::padRight(s, width, fill)` füllen links bzw. rechts mit `fill` auf `width` Zeichen auf. Ein Text, der schon so lang ist, bleibt unverändert, auch bei negativem `width` (R-13.15). | Laufzeit |
| R-13.101/p | `Math::powInt(x, exponent)` liefert `x` hoch `exponent`; mit Exponent 0 ist es 1, auch für `powInt(0, 0)`. Passt das Ergebnis in `i64`, gibt es keinen Überlauf: `powInt(-2, 63)` ist `i64::MIN`. | Laufzeit |
| R-13.101/q | `Math::powInt` mit einem negativen Exponenten ist ein `FailError`, auch für die Basis 1. | Laufzeit |
| R-13.101/r | Passt das Ergebnis von `Math::powInt` nicht in `i64`, ist das im Debugmodus ein `OverflowError`; im Releasemodus ist es das Ergebnis modulo 2⁶⁴. | Laufzeit |
| R-13.101/s | `Math::gcd(a, b)` liefert den größten gemeinsamen Teiler, für jedes Vorzeichen von `a` und `b` nicht negativ. `gcd(a, 0)` und `gcd(0, a)` sind der Betrag von `a`, und `gcd(0, 0)` ist 0; auch `i64::MIN` ist als Argument erlaubt, wenn das Ergebnis passt. | Laufzeit |
| R-13.101/t | `gcd(i64::MIN, 0)`, `gcd(0, i64::MIN)` und `gcd(i64::MIN, i64::MIN)` sind im Debugmodus ein `OverflowError`; im Releasemodus ist das Ergebnis −2⁶³. | Laufzeit |

### R-13.102 Map und Set

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.102/a | `Map.isEmpty()` ist genau dann wahr, wenn `length()` 0 ist: für eine neue Map, nach `clear()` und nachdem der letzte Eintrag entfernt ist. | Laufzeit |
| R-13.102/b | `Set.isEmpty()` ist genau dann wahr, wenn `length()` 0 ist: für eine neue Menge und nach `clear()`, nicht, solange sie ein Element hat. | Laufzeit |
| R-13.102/c | `Map.isEmpty()` und `Set.isEmpty()` sind `nodiscard` wie `length()`: `discard m.isEmpty();` ist ein Fehler nach R-8.15. (F-90, offen) | abgelehnt |
| R-13.102/d | Eine Klasse, die von `Map`, `Set` oder `StringBuilder` ableitet und selbst eine Methode `nodiscard bool isEmpty()` deklariert, ist ein Fehler nach R-7.13, auch wenn sie vor diesem Abschnitt gültig war. | abgelehnt |

### R-13.103 Umgebung und Dateien

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.103/a | `Env::currentDir()` liefert das Arbeitsverzeichnis als absoluten Pfad mit `/` als Trenner: dasselbe wie `Path::absolute("")`, und ein relativer Pfad nennt darunter dieselbe Datei. | Laufzeit |
| R-13.103/b | Gibt es das Arbeitsverzeichnis nicht mehr, wirft `Env::currentDir()` eine `IOException`. (Vorschlag zu F-98) | keine: offen, F-98 |
| R-13.103/c | Ist der Name des Arbeitsverzeichnisses kein Text, enthält das Ergebnis von `Env::currentDir()` U+FFFD, wo er keiner ist, wie bei `Path::absolute` (R-13.20). (F-98, offen) | keine: Keine Funktion der Bibliothek legt ein Verzeichnis an, dessen Name kein Text ist |
| R-13.103/d | `Env::tempDir()` liefert unter Windows den Wert von `TEMP` oder `TMP`, wenn eine von beiden gesetzt ist, unter Linux und macOS den von `TMPDIR`. Es liest die Variable beim Aufruf, sieht also, was `Env::set` gesetzt hat. | Laufzeit |
| R-13.103/e | Ist keine dieser Variablen gesetzt, liefert `Env::tempDir()` unter Windows `C:/Windows/Temp` und sonst `/tmp`. | Laufzeit |
| R-13.103/f | Sind unter Windows `TEMP` und `TMP` gesetzt, gilt `TEMP`. (F-98, offen) | Laufzeit |
| R-13.103/g | `Env::tempDir()` ist immer absolut und mit `/` geschrieben: Ein relativer Wert der Variable wird wie mit `Path::absolute` aufgelöst, und eine leere Variable zählt als fehlende. (Vorschlag zu F-98) | keine: offen, F-98 |
| R-13.103/h | `Env::set(name, value)` setzt eine Variable des laufenden Prozesses; `get` liefert danach `value`, und ein zweites `set` ersetzt ihn. | Laufzeit |
| R-13.103/i | `Env::unset(name)` entfernt die Variable; danach liefert `get` `null`, und sie fehlt in `vars()`. Eine Variable, die es nicht gibt, ist kein Fehler. | Laufzeit |
| R-13.103/j | `Env::vars()` liefert alle Variablen mit ihren Werten als `Map`, die nach Namen aufsteigend durchlaufen wird, auch die mit `Env::set` gesetzten, gleich in welcher Reihenfolge. | Laufzeit |
| R-13.103/k | Die Ordnung der Namen in `vars()` ist auf jedem System die von `<` auf `string` (R-4.20), auch unter Windows, wo die Schreibung nicht zählt. (F-97, offen) | Laufzeit |
| R-13.103/l | Die versteckten Variablen von Windows, deren Name mit `=` beginnt (`=C:`), fehlen in `vars()`. (F-97, offen) | Laufzeit |
| R-13.103/m | `set` und `unset` wirken auf jeden danach gestarteten Kindprozess: Er sieht eine gesetzte Variable und nicht mehr eine entfernte. | Laufzeit |
| R-13.103/n | `Env::set` und `Env::unset` werfen eine `ArgumentException`, wenn der Name leer ist oder ein `=` oder ein NUL-Zeichen enthält, gleich an welcher Stelle; die Umgebung bleibt, wie sie war. | Laufzeit |
| R-13.103/o | `Env::get` wirft bei einem leeren Namen und einem mit `=` nicht, sondern liefert `null`, auch wenn es unter Windows eine versteckte Variable dieses Namens gibt (`=C:`). (Vorschlag zu F-97) | keine: offen, F-97 |
| R-13.103/p | `Env::set` wirft auch bei einem NUL-Zeichen im Wert eine `ArgumentException`. (F-97, offen) | Laufzeit |
| R-13.103/q | `set`, `unset`, `get` und `vars` dürfen mehrere Threads zugleich rufen; jeder Aufruf wirkt als Ganzes. | Laufzeit |
| R-13.103/r | C-Bibliotheken, die die Umgebung selbst lesen, sind durch die Sperre nicht geschützt. | keine: Der Satz sagt nur, was die Laufzeit nicht schützt |
| R-13.103/s | Unter Windows finden `get`, `set` und `unset` eine Variable in jeder Groß- und Kleinschreibung, und `set` behält die Schreibweise einer vorhandenen. Unter Linux und macOS sind Namen in anderer Schreibung andere Variablen. | Laufzeit |
| R-13.103/t | Die `Map` aus `vars()` enthält den Namen in der Schreibweise der Variable und findet ihn nur so, auch unter Windows. | Laufzeit |
| R-13.103/u | `File::readText(path)` und `File::readBytes(path)` liefern den ganzen Inhalt einer Datei, auch einer leeren, wie `open` mit `readAllText` bzw. `readAllBytes`. Eine fehlende Datei, ein Verzeichnis, der leere Pfad und einer mit NUL-Zeichen sind eine `IOException` mit dem Pfad, ungültiges UTF-8 bei `readText` eine `FormatException`, bei `readBytes` kein Fehler. | Laufzeit |
| R-13.103/v | `Dir::remove(path)` entfernt genau das leere Verzeichnis `path`; die Verzeichnisse darüber bleiben, auch wenn sie dadurch leer werden. | Laufzeit |
| R-13.103/w | `Dir::remove` wirft eine `IOException` bei einem Verzeichnis mit Inhalt, auch wenn darin nur ein leeres Verzeichnis liegt, bei einer Datei, bei einem Verweis, auch auf ein leeres Verzeichnis, und bei einem fehlenden Pfad, auch dem leeren und einem mit NUL-Zeichen. Dabei ändert es nichts. | Laufzeit |
| R-13.103/x | Auch mit einem Trenner hinter dem Verweis wirft `Dir::remove` eine `IOException`; Verweis und Ziel bleiben, wie bei `removeAll` (R-13.45). | Laufzeit |
| R-13.103/y | `Path::stem(p)` liefert `fileName(p)` ohne seine letzte Endung: `b.tar` für `a/b.tar.gz`. Hat der Name keine Endung nach `extension`, bleibt er ganz, auch `.bashrc`; endet `p` mit einem Trenner, ist das Ergebnis leer. | Laufzeit |
| R-13.103/z | Steht der letzte Punkt am Ende des Namens, ist die Endung leer und `stem` der ganze Name: `a.` für `a.` und `..` für `..`. (F-99, offen) | Laufzeit |
| R-13.103/aa | `Path::isAbsolute(p)` arbeitet rein textuell und auf jedem System gleich: `/x`, `//server/share` und `C:/x` sind absolut, auch mit Rückstrichen; `x`, `./x`, `C:x` und der leere Pfad sind es nicht. | Laufzeit |
| R-13.103/ab | Absolut ist genau ein Pfad, der mit einem Trenner beginnt oder mit einem Buchstaben `A` bis `Z` oder `a` bis `z`, einem Doppelpunkt und einem Trenner; `1:/x` und `ä:/x` sind es nicht. (Vorschlag zu F-99) | keine: offen, F-99 |

### R-13.104 Iter

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.104/a | Die Methoden von `Iter` werten beim Aufruf aus und liefern einen neuen Vektor, der die Objekte mit der Quelle teilt; die Quelle bleibt unverändert. | Laufzeit |
| R-13.104/b | `Iter::map(source, f)` liefert die Ergebnisse von `f` in der Reihenfolge der Quelle als `shared U[]`; `U` darf ein anderer Typ sein als `T`. | Laufzeit |
| R-13.104/c | `Iter::flatMap(source, f)` hängt die Vektoren aneinander, die `f` liefert, in der Reihenfolge der Quelle; ein leerer trägt nichts bei, und `U` darf ein anderer Typ sein als `T`. | Laufzeit |
| R-13.104/d | `Iter::skip(source, n)` liefert alles nach den ersten `n` Elementen: alle bei `n` gleich 0 oder negativ, keines, wenn `n` die Länge erreicht oder übersteigt. | Laufzeit |
| R-13.104/e | `Iter::skipWhile(source, p)` liefert die Elemente ab dem ersten, für das `p` `false` liefert, dieses eingeschlossen, auch die späteren, für die `p` wieder wahr ist. Ist `p` für alle wahr, ist das Ergebnis leer. | Laufzeit |
| R-13.104/f | `Iter::takeWhile(source, p)` liefert alle Elemente, wenn `p` für keines `false` liefert, auch bei einer leeren Quelle. | Laufzeit |
| R-13.104/g | `Iter::takeWhile(source, p)` liefert die Elemente vor dem ersten, für das `p` `false` liefert; dieses gehört nicht dazu. (F-88, offen) | Laufzeit |
| R-13.104/h | `Iter::sumInt(source, f)` und `Iter::sumFloat(source, f)` liefern die Summe von `f` über die Elemente als `i64` bzw. `f64`, von links nach rechts addiert; eine leere Quelle ergibt 0. | Laufzeit |
| R-13.104/i | Passt eine Addition in `Iter::sumInt` nicht in `i64`, gilt R-4.14: im Debugmodus ein `OverflowError`, im Releasemodus wird modulo 2⁶⁴ gerechnet. | Laufzeit |
| R-13.104/j | `Iter::minBy(source, key)` und `Iter::maxBy(source, key)` liefern das Element mit dem kleinsten bzw. größten Schlüssel nach `compareTo`, bei Gleichstand das erste, und `null` für eine leere Quelle. Es ist das Objekt aus der Quelle, keine Kopie. | Laufzeit |
| R-13.104/k | Der Schlüssel von `minBy` und `maxBy` erfüllt `Comparable`; sonst, etwa bei `bool`, ist der Aufruf ein Fehler nach R-7.26. | abgelehnt |
| R-13.104/l | Ist ein Schlüssel von `minBy` oder `maxBy` NaN, gilt die Ordnung von `compareTo` (R-13.7): NaN ist größer als jede Zahl. (F-86, offen) | Laufzeit |
| R-13.104/m | `Iter::sortedBy(source, cmp)` liefert einen neuen Vektor, aufsteigend nach `cmp` sortiert; Elemente, für die `cmp` 0 liefert, behalten ihre Reihenfolge. Die Quelle behält ihre. | Laufzeit |
| R-13.104/n | `Iter::groupBy(source, key)` liefert eine `Map` vom Schlüssel zum Vektor seiner Elemente. Die Schlüssel stehen in der Reihenfolge ihres ersten Auftretens, die Elemente in der der Quelle; eine leere Quelle ergibt eine leere `Map`. Gleich sind Schlüssel wie in jeder `Map` (R-13.17), alle NaN sind also einer. | Laufzeit |
| R-13.104/o | Der Schlüssel von `groupBy` erfüllt die Schranken von `Map`, `Hashable` und `Equatable` (R-13.17); sonst ist der Aufruf ein Fehler nach R-7.26. | abgelehnt |
| R-13.104/p | `minBy`, `maxBy` und `groupBy` rufen `key` je Element genau einmal in der Reihenfolge der Quelle; `takeWhile` und `skipWhile` rufen `p` nach dem ersten `false` nicht mehr, und `sortedBy` ruft `cmp` wie `sortBy` (R-13.16). (F-88, offen) | Laufzeit |

### R-13.105 Schlüssel, Werte und Elemente als Vektor

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.105/a | `Map.keys()` liefert Kopien der Schlüssel als neuen `K[]` in der Reihenfolge des Einfügens, für eine leere Map einen leeren. Ein `put` mit einem vorhandenen Schlüssel ändert seine Stelle nicht. | Laufzeit |
| R-13.105/b | `Map.values()` liefert Kopien der Werte als neuen `V[]` in der Reihenfolge von `keys()`. Bei `shared`-Werten teilt der Vektor die Objekte mit der Map. | Laufzeit |
| R-13.105/c | `Set.toVector()` liefert Kopien der Elemente als neuen `T[]` in der Reihenfolge des Einfügens, für eine leere Menge einen leeren. | Laufzeit |
| R-13.105/d | `Set.addAll(other)` nimmt Kopien der Elemente von `other` auf, die noch fehlen, in ihrer Reihenfolge; gleiche Elemente in `other` zählen einmal, auch NaN (R-13.18). Ein Element, das schon in der Menge ist, bleibt mit seinem Objekt an seinem Platz; `other` bleibt unverändert. | Laufzeit |
| R-13.105/e | Liegen die Menge und `other` im selben `shared`-Objekt, ist `Set.addAll` ein `BorrowError`: Es sperrt seine Argumente wie eine Methode des Programms (Kapitel 5). | Laufzeit |
| R-13.105/f | Die Ergebnisse von `keys`, `values` und `toVector` sind unabhängig: Änderungen am Vektor ändern die Sammlung nicht und spätere Änderungen an der Sammlung den Vektor nicht. | Laufzeit |
| R-13.105/g | `keys` verlangt einen kopierbaren Schlüsseltyp, `values` einen kopierbaren Werttyp, `toVector` und `Set.addAll` einen kopierbaren Elementtyp. Mit einem anderen, etwa einer eigenen Klasse, ist der Aufruf ein Fehler nach R-7.26. | abgelehnt |
| R-13.105/h | In einem generischen Rumpf sind diese Aufrufe nur erlaubt, wenn der Typ-Parameter `Copyable` trägt, von der Klasse oder aus einer eigenen `where`-Klausel der Methode; sonst sind sie ein Fehler nach R-7.26. | abgelehnt, Laufzeit |
| R-13.105/i | `Set.addAll` ist eine `mut`-Methode: Über einen lesenden Borrow ist der Aufruf ein Fehler nach R-5.10. | abgelehnt |
| R-13.105/j | Wirft `hash` oder `equals` während `Set.addAll`, bleiben die schon aufgenommenen Elemente in der Menge, wie nach einem `add` je Element. (F-91, offen) | Laufzeit |

### R-13.106 Abschnitte und feste Arrays

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.106/a | `isEmpty()` an `Slice<T>` und `T[N]` ist genau dann wahr, wenn `length` 0 ist, also für einen leeren Abschnitt eines vollen Vektors und für ein festes Array der Größe 0. | Laufzeit |
| R-13.106/b | `lastIndexOf(x)` an `Slice<T>` sucht nur im Abschnitt und zählt die Stelle von seinem Anfang; `null` heißt, dass kein Element darin gleich ist, auch wenn es außerhalb eines gibt. | Laufzeit |
| R-13.106/c | `lastIndexOf(x)` an `T[N]` liefert die Stelle des letzten gleichen Elements oder `null` wie an `T[]`. | Laufzeit |
| R-13.106/d | `lastIndexOf` an `Slice<T>` und `T[N]` verlangt `T : Equatable<T>`; sonst ist der Aufruf ein Fehler nach R-7.26. | abgelehnt |
| R-13.106/e | `append`, `reserve`, `swap` und `addAll` gibt es nur an `T[]` (R-13.99, R-13.100): An `Slice<T>`, auch einem `mut`-Parameter, und an `T[N]` ist der Aufruf ein Fehler. | abgelehnt |

### R-13.107 Umgebung und Zeichensatz

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.107/a | Namen und Werte dürfen auf jedem System jedes Zeichen außer NUL enthalten, auch außerhalb der BMP, Leerraum an den Enden, Zeilenumbrüche und im Wert `=`. `get` und `vars` liefern sie unverändert und ohne Normalisierung. | Laufzeit |
| R-13.107/b | Der leere Text ist ein Wert: Nach `Env::set(name, "")` gibt es die Variable, `get` liefert `""` und nicht `null`, und `vars()` enthält sie. | Laufzeit |
| R-13.107/c | Ein danach gestarteter Kindprozess liest Namen und Wert unverändert, auch mit Zeichen außerhalb von ASCII. | Laufzeit |
| R-13.107/d | Unter Windows sehen C-Bibliotheken, die `getenv` rufen, weiterhin die Sicht in der ANSI-Codeseite. | keine: Der Satz beschreibt, was Code außerhalb von Cres sieht; das entscheidet die ANSI-Codeseite |
| R-13.107/e | Unter Windows nimmt `Env::set` Namen und Werte von je höchstens 32.767 UTF-16-Einheiten; ein Zeichen außerhalb der BMP zählt zwei. Darüber wirft es eine `ArgumentException`, und eine vorhandene Variable behält ihren Wert; unter Linux und macOS gilt diese Grenze nicht. | Laufzeit |
| R-13.107/f | `Env::get` mit einem Namen, der unter Windows zu lang ist, liefert `null` und wirft nicht. | Laufzeit |
| R-13.107/g | `Env::get` mit einem NUL-Zeichen im Namen liefert `null` und wirft nicht; es findet auch nicht die Variable, deren Name vor dem NUL steht. (F-97, offen) | Laufzeit |
| R-13.107/h | `Env::unset` mit einem Namen, der unter Windows zu lang ist, tut nichts, wie bei einer fehlenden Variable. (F-97, offen) | Laufzeit |
| R-13.107/i | Hat ein anderes Programm einen Wert gesetzt, der kein Text ist, enthält er U+FFFD, wo er keiner ist; eine Variable, deren Name kein Text ist, fehlt in `vars()`. | keine: Ein Testprogramm lässt sich nicht mit einer Umgebung starten, die kein Text ist |

### R-13.108 Zahlen anhängen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.108/a | `StringBuilder.appendInt(n)` hängt genau den Text von `n.toString()` an, auch für 0, negative Werte, `i64::MIN` und `i64::MAX`. Ein Wert eines kleineren Ganzzahltyps wird vorher nach `i64` umgewandelt (R-4.6); ein `ui64` ist ein Fehler. | abgelehnt, Laufzeit |
| R-13.108/b | `StringBuilder.appendFloat(x)` hängt genau den Text von `x.toString()` an: ohne Exponenten, `2` für `2.0`, `-0` für `-0.0`, dazu `NaN`, `Infinity` und `-Infinity`. Ein `f32` wird vorher nach `f64` umgewandelt (R-4.6), der Text ist der des `f64`. | Laufzeit |
| R-13.108/c | `appendInt` und `appendFloat` legen keinen Zwischenstring an. | keine: Den Speicherbedarf misst kein Konformitätstest |

### R-13.109 Ketten

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.109/a | Eine Kette beginnt mit `seq()` ohne Argumente, mit `seqFrom(k)` auf einer Quelle mit `SortedIterable` beim ersten Element, dessen Schlüssel nicht kleiner als `k` ist, oder mit `Seq::range(from, to)` und `Seq::range(from, to, step)`, auch ausgeschrieben als `cres.core.Seq::range`. Klammern um ein Stück der Kette ändern nichts. | Laufzeit |
| R-13.109/b | Quelle ist alles, was `for` ohne `mut` durchlaufen kann: ein Vektor, ein Abschnitt, ein festes Array, eine `Map` (Einträge), ein `Set`, ein `string` (ein Zeichen je Unicode-Skalarwert) und eine Klasse mit `Iterable<T, C>`, auch leer. Eine andere Quelle und eine nullbare (R-6.2) sind ein Fehler, ebenso `seqFrom` auf einer Quelle ohne `SortedIterable` (R-13.125). | abgelehnt, Laufzeit |
| R-13.109/c | Die Quelle darf auch ein Feld, ein Element, ein Abschnitt oder ein Ergebnis `ref T` unter einem Zwischenwert oder einer Auswahl sein, vor jeder Stufe. | Laufzeit |
| R-13.109/d | Eine Kette ist kein Wert: Sie in einer Variable zu speichern (auch mit `var`), sie einer Methode zu übergeben, sie zurückzugeben, sie als Zweig von `?:` zu schreiben und sie ohne Endoperation als Anweisung zu schreiben sind Fehler. | abgelehnt |
| R-13.109/e | Ohne Endoperation steht eine Kette nur als Empfänger einer Stufe oder Endoperation, als Quelle von `for`, als Argument von `concat` und `zip` und als Rumpf des Lambdas von `flatMap`. | Laufzeit |
| R-13.109/f | `x.seq()` beginnt genau dann eine Kette, wenn der statische Typ von `x` keine Methode `seq` ohne Parameter hat (deklariert, geerbt oder bei einem Typ-Parameter aus seinen Schranken) und kein Feld `seq` mit einem Funktionstyp ohne Parameter. Sonst ist es ein gewöhnlicher Aufruf, was auch immer ihm folgt; seine Sichtbarkeit wird geprüft wie sonst (R-7.2). Eine Methode `seq` mit Parametern zählt nicht. | abgelehnt, Laufzeit |
| R-13.109/g | `x.seqFrom(k)` ist ein gewöhnlicher Aufruf, wenn der statische Typ von `x` eine eigene Methode `seqFrom` mit einem Parameter hat. | Laufzeit |
| R-13.109/h | `x.seqFrom(k)` ist auch dann ein gewöhnlicher Aufruf, wenn der statische Typ von `x` ein Feld `seqFrom` mit einem Funktionstyp mit einem Parameter hat; R-13.125 gilt dafür nicht. | Laufzeit |
| R-13.109/i | Auch ein Feld `seq` oder `seqFrom` mit einem nullbaren Funktionstyp zählt: Der Aufruf ist gewöhnlich und ohne Verengung ein Fehler (R-6.2). (F-100, offen) | abgelehnt |
| R-13.109/j | `Seq::range` beginnt genau dann eine Kette, wenn `Seq` zu `cres.core.Seq` aufgelöst wird; mit einer eigenen Klasse `Seq` ist es ein gewöhnlicher Aufruf, und `cres.core.Seq::range` beginnt weiter eine Kette. | Laufzeit |
| R-13.109/k | Auch unter einem anderen Namen aus `using S = cres.core.Seq;` beginnt `S::range` eine Kette. (F-100, offen) | Laufzeit |
| R-13.109/l | Ein Glied einer Kette, das keine Stufe oder Endoperation ist, und eines mit einer falschen Zahl von Argumenten sind Fehler an diesem Glied. | abgelehnt |
| R-13.109/m | Hinter `?.` hat eine Kette mit Endoperation den Typ `R?` ihres Ergebnisses `R` (bei `void` ist sie nur eine Anweisung). Ist der Empfänger `null`, ist das Ergebnis `null`, und weder die Quelle noch ein Argument einer Stufe wird ausgewertet. | Laufzeit |
| R-13.109/n | Hinter `?.` ist eine Kette ohne Endoperation ein Fehler, auch als Quelle von `for`, `flatMap`, `concat` und `zip`. | abgelehnt |

### R-13.110 Auswertung

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.110/a | In einer Kette ohne sammelnde Stufe durchläuft jedes Element alle Stufen und die Endoperation, bevor das nächste gelesen wird. Eine Stufe ruft ihr Lambda nur für Elemente, die sie erreichen, bei einer leeren Quelle also nie. | Laufzeit |
| R-13.110/b | Mit sammelnden Stufen (R-13.118) gilt das je Abschnitt: Jedes Element durchläuft alle Stufen bis zur nächsten sammelnden, bevor das nächste gelesen wird. | Laufzeit |
| R-13.110/c | Nach dem `n`-ten Element von `take(n)` und sobald `any`, `first` oder `find` entschieden ist, wird kein weiteres Element aus der Quelle davor gelesen, und kein Lambda davor läuft noch einmal. | Laufzeit |
| R-13.110/d | Früh enden nur `any` (beim ersten wahren `p`), `all` und `none` (beim ersten Gegenbeispiel), `first` und `find`; jede andere Endoperation liest jedes Element, auch `min` und `max` nach einem NaN. (F-102, offen) | Laufzeit |
| R-13.110/e | Nach dem ersten Element, für das `takeWhile` sein `p` falsch findet, wird kein weiteres Element aus der Quelle davor gelesen, und `p` wird nicht mehr gerufen. (F-102, offen) | Laufzeit |
| R-13.110/f | `take`, `takeWhile` und `zip` beenden nur das Lesen der Quellen vor ihnen; ein späteres `concat` liefert danach seine Elemente. (F-102, offen) | Laufzeit |
| R-13.110/g | Die Quelle der Kette und die von `concat` und `zip` werden genau einmal ausgewertet, alle vor dem ersten Element, auch wenn die Kette kein Element aus ihnen liest (`take(0)`, ein leerer Bereich). | Laufzeit |
| R-13.110/h | Nach der Quelle werden die Argumente der Stufen und der Endoperation in der Reihenfolge des Textes ausgewertet, jedes einmal; die Quelle von `concat` und `zip` mit den Argumenten ihrer eigenen Stufen steht dabei an der Stelle dieser Stufe. | Laufzeit |
| R-13.110/i | Erst nach allen Argumenten wird das erste Element gelesen, auch hinter einer sammelnden Stufe: Ein `take(n)` liest den Wert, den `n` vor der Kette hatte, auch wenn ein Lambda davor `n` ändert. | Laufzeit |
| R-13.110/j | Mit `take(0)` wird die Quelle ausgewertet, aber keine der Methoden `begin`, `done` und `at` aus `Iterable` gerufen. Steht davor eine sammelnde Stufe, liest diese trotzdem alles, was sie erreicht. | Laufzeit |
| R-13.110/k | Dasselbe gilt für `take(n)` mit jedem `n` unter 0. (F-103, offen) | Laufzeit |
| R-13.110/l | Eine Kette liest eine Klasse mit `Iterable` wie `for` (R-13.10): `begin` einmal vor dem ersten Element, dann je Element `done` und `at` je einmal und `next` erst, wenn ein weiteres Element gebraucht wird. (F-103, offen) | Laufzeit |
| R-13.110/m | Die Quelle der Kette, die von `concat` und `zip` und ein Funktionswert als Argument einer Stufe sind ab ihrer Auswertung bis zum Ende der Kette geliehen, bei einer Auswahl beide Seiten. Sie in einem Lambda oder im Schleifenrumpf zu ändern ist ein Fehler. | abgelehnt |
| R-13.110/n | Auch in einem Argument rechts von ihr die Quelle zu ändern ist ein Fehler (`v.seq().take(grow(mut v))`), ebenso in `k` von `seqFrom(k)` (R-13.122). | abgelehnt |
| R-13.110/o | Liegt die Quelle in einem `shared`-Objekt, ist es bis zum Ende der Kette lesend gesperrt wie in einer Schleife; es über einen anderen Verweis zu ändern ist ein Programmfehler (`BorrowError`). | Laufzeit |
| R-13.110/p | Ein `string` als Quelle ist bis zum Ende der Kette geliehen wie jede andere Quelle: Seine Variable in einem Lambda oder im Schleifenrumpf neu zu setzen ist ein Fehler. (F-101, offen) | abgelehnt |
| R-13.110/q | Auch ein Funktionswert als Argument der Endoperation ist bis zum Ende der Kette geliehen. (F-101, offen) | abgelehnt |
| R-13.110/r | Die innere Quelle von `flatMap` ist ab ihrer Auswertung bis zum Ende der inneren Kette geliehen. (F-101, offen) | abgelehnt |
| R-13.110/s | Was ein Lambda einer Kette erfasst, leiht es nur für seinen eigenen Aufruf: Ein anderes Lambda derselben Kette und ein späteres Argument dürfen es ändern, und gelesen wird der laufende Wert. Verschiebt ein späteres Argument eine erfasste Variable, ist das Lambda, das sie benutzt, ein Fehler (R-5.3). (F-101, offen) | abgelehnt, Laufzeit |
| R-13.110/t | Ein Zwischenwert, unter dem die Quelle liegt, lebt mindestens bis zum Ende der Kette, auch über die ganze Schleife von `for`. Liegt die innere Quelle von `flatMap` unter einem, endet er mit der inneren Kette, vor dem nächsten äußeren Element. | Laufzeit |
| R-13.110/u | Den Zwischenwert unter der Quelle gibt die Kette an ihrem Ende frei, nicht erst die Anweisung: `new Store().items.seq().count() + g()` gibt ihn vor `g()` frei. Für andere Zwischenwerte der Anweisung gilt V-7. (F-104, offen) | Laufzeit |
| R-13.110/v | Ein Funktionswert als Argument einer Stufe oder Endoperation wird je Element, das sie erreicht, genau einmal gerufen, wie ein Lambda. | Laufzeit |
| R-13.110/w | Der Parameter eines Lambdas leiht das Element, und sperrt ein `shared`-Objekt darin, nur bis zum Ende des Rumpfs des Lambdas, gleich ob der Rumpf ein Ausdruck oder ein Block ist. (F-106, offen) | Laufzeit |
| R-13.110/x | Ein Lambda einer Kette kann nichts verschieben, was es erfasst (R-10.7). | abgelehnt |
| R-13.110/y | Wirft ein Lambda, endet die Kette, und die Elemente, die sie besitzt, werden freigegeben, bevor ein `catch` läuft. Ein `throw` in einem Lambda gehört nicht zu einem `finally`-Block um die Kette und ist dort erlaubt. | Laufzeit |
| R-13.110/z | Hebt der Rumpf eines Lambdas die Verengung einer Variable auf, gilt sie weder hinter der Kette noch am Anfang dieses Rumpfs. | abgelehnt |
| R-13.110/aa | Eine Verengung, die ein Lambda einer Kette aufhebt, gilt in keinem Lambda derselben Kette, auch nicht in einem früheren. (F-101, offen) | abgelehnt |
| R-13.110/ab | `Seq::range(from, to, step)` liefert `from`, `from + step`, … als `i64`, solange der Wert kleiner als `to` ist; `step` ist ohne Angabe 1. Mit `from >= to` oder `step <= 0` ist der Bereich leer. Läge der nächste Wert jenseits von `i64`, endet der Bereich ohne Überlauf. | Laufzeit |
| R-13.110/ac | Der Rumpf des Lambdas von `flatMap`, also die innere Quelle und danach die Argumente der inneren Stufen, wird je Element, das `flatMap` erreicht, genau einmal ausgewertet, bevor das erste innere Element gelesen wird. | Laufzeit |
| R-13.110/ad | Ein `take`, `skip`, `takeWhile` oder `skipWhile` der inneren Kette beginnt für jedes äußere Element neu. | Laufzeit |
| R-13.110/ae | Auch jede andere Stufe der inneren Kette beginnt für jedes äußere Element neu: `enumerate` zählt wieder ab 0, `distinct` und `distinctBy` beginnen mit einer leeren Menge, und `zip` liest seine rechte Seite von vorn. (F-102, offen) | Laufzeit |
| R-13.110/af | Nach einem erfüllten `take` hinter `flatMap` oder `concat` oder einer entschiedenen Endoperation wird weder ein weiteres inneres noch ein weiteres äußeres Element gelesen, und die Quelle von `concat` wird nicht mehr durchlaufen. | Laufzeit |
| R-13.110/ag | `zip` liest je Element, das es erreicht, das nächste Element der rechten Seite und führt es durch deren Stufen; die Lambdas der rechten Seite laufen nur für gelesene Elemente. Endet die rechte Seite, auch durch ihr `take` oder `takeWhile`, wird das schon gelesene Element der Kette verworfen und freigegeben, und keine Seite wird weiter gelesen. | Laufzeit |

### R-13.111 Stufen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.111/a | `filter(p)` behält in ihrer Reihenfolge die Elemente, für die `p` wahr ist, auch keines oder alle. `p` liefert `bool`; `bool?` ist ein Fehler. | abgelehnt, Laufzeit |
| R-13.111/b | `map(f)` ersetzt jedes Element durch `f(element)`. Ein `f`, das nichts (R-4.45), nur `null` (R-4.40) oder eine Slice (R-4.51) liefert oder ein geliehenes, nicht kopierbares Element zurückgibt (R-5.3), ist ein Fehler. | abgelehnt, Laufzeit |
| R-13.111/c | `mapNotNull(f)` ersetzt jedes Element durch `f(element)` und lässt `null`-Ergebnisse weg; danach hat das Element den Typ `U`. Liefert `f` ein `U`, das nie `null` ist, wirkt es wie `map`. | Laufzeit |
| R-13.111/d | `take(n)` liefert die ersten `n` Elemente, bei `n <= 0` keines und bei einem `n` ab der Länge alle. | Laufzeit |
| R-13.111/e | `skip(n)` liefert alle Elemente außer den ersten `n`; ein `n` unter 0 zählt als 0, und ab der Länge bleibt keines. Die Lambdas davor laufen auch für übersprungene Elemente. | Laufzeit |
| R-13.111/f | `takeWhile(p)` liefert die Elemente bis vor das erste, für das `p` falsch ist, `skipWhile(p)` die Elemente ab diesem. Ist `p` schon beim ersten falsch, liefert `takeWhile` keines und `skipWhile` alle; ist `p` nie falsch, ist es umgekehrt. | Laufzeit |
| R-13.111/g | `skipWhile` ruft `p` nach dem ersten Element, für das es falsch ist, nicht mehr. (F-102, offen) | Laufzeit |
| R-13.111/h | `flatMap(f)` ersetzt jedes Element durch die Elemente von `f(element)` in ihrer Reihenfolge; eine leere innere Quelle liefert nichts. | Laufzeit |
| R-13.111/i | `concat(q)` liefert nach allen bisherigen Elementen die von `q`, auch wenn eine Seite leer ist oder beide dieselbe Quelle haben. Die Stufen davor gelten nur für den ersten Teil, die danach für beide. | Laufzeit |
| R-13.111/j | `enumerate()` stellt einen Teil vom Typ `i64` vor die Teile des Elements: seine Stelle ab 0 unter den Elementen, die `enumerate` erreichen. Ein Element, das eine frühere Stufe verwirft, zählt nicht; mehrmals angewendet kommt jedes Mal ein Teil dazu. | Laufzeit |
| R-13.111/k | `zip(q)` hängt an die Teile des Elements die des nächsten Elements von `q`; beide Seiten dürfen verschiedene Typen haben. Es liefert so viele Elemente wie die kürzere Seite, mit einer leeren Seite keines. | Laufzeit |
| R-13.111/l | `unpack()` macht aus einem Element mit einem Teil vom Typ `(T₁, …, Tₙ)` mit 2 bis 9 Elementen dessen n Teile, aus einem `Entry<K, V>` einer `Map`, einer `SortedMap` oder einer Klasse mit `Iterable<Entry<K, V>, C>` Schlüssel und Wert. Ein Element mit mehreren Teilen, ein anderer Typ, ein nullbares Tupel und ein Tupel mit mehr als 9 Elementen sind Fehler an `unpack` (R-13.126). | abgelehnt, Laufzeit |
| R-13.111/m | `unpack()` nimmt ein `Entry<K, V>` aus jeder Quelle, auch aus einem Vektor oder nach einem `map`. | Laufzeit |
| R-13.111/n | `distinct()` lässt jedes Element weg, das einem früheren gleicht, und behält das erste. Das Element hat einen Teil, erfüllt `Hashable & Equatable<T>` und ist kopierbar; sonst ist es ein Fehler. | abgelehnt, Laufzeit |
| R-13.111/o | Gleich sind Elemente für `distinct` und Schlüssel für `distinctBy` wie in einem `Set` (R-13.18): Alle NaN sind gleich, ebenso `-0.0` und `0.0`. | Laufzeit |
| R-13.111/p | `distinctBy(key)` lässt jedes Element weg, dessen Schlüssel dem eines früheren gleicht; `key` läuft je Element, das die Stufe erreicht, genau einmal. Der Schlüssel erfüllt `Hashable & Equatable<K>`, das Element selbst muss es nicht und darf auch nicht kopierbar sein. Werfen `key`, `hash` oder `equals`, endet die Kette. | Laufzeit |
| R-13.111/q | `sorted()` ordnet die Elemente aufsteigend, `sortedDescending()` absteigend nach `compareTo`; beide sind stabil, gleiche Elemente behalten ihre Reihenfolge. Bei `f32` und `f64` steht NaN hinter allen Zahlen (absteigend davor), und `-0.0` und `0.0` sind gleich. | Laufzeit |
| R-13.111/r | `sortedBy(key)` und `sortedByDescending(key)` ordnen nach `key(element)`, beide stabil, auch absteigend. `key` läuft je Element genau einmal, in der Reihenfolge der Kette und bevor das erste Element die Stufe verlässt. Bei mehreren Teilen hat `key` einen Parameter je Teil. | Laufzeit |
| R-13.111/s | `thenBy(key)` und `thenByDescending(key)` ordnen Elemente mit gleichen früheren Schlüsseln nach `key(element)`, stabil; `key` läuft je Element genau einmal, nach den früheren Schlüsseln desselben Elements. Sie stehen nur direkt nach `sortedBy`, `sortedByDescending`, `thenBy` oder `thenByDescending`; sonst ist es ein Fehler an `thenBy` (R-13.127). | abgelehnt, Laufzeit |
| R-13.111/t | `sortedWith(cmp)` ordnet die Elemente nach dem Vorzeichen von `cmp`, stabil; die Größe des Ergebnisses zählt nicht, auch nicht bei `i32::MIN` und `i32::MAX`. | Laufzeit |
| R-13.111/u | Mit welchen Argumenten und wie oft die sortierenden Stufen `compareTo` und `cmp` rufen, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |
| R-13.111/v | `reversed()` liefert die Elemente in umgekehrter Reihenfolge, bei beliebig vielen Teilen. Ein Borrow auf ein Element einer inneren Quelle von `flatMap` oder nach `concat`, das sich nicht kopieren lässt, ist ein Fehler an der Stufe, wie bei jeder sammelnden (R-13.118). | abgelehnt, Laufzeit |
| R-13.111/w | Werfen `key`, `cmp` oder `compareTo` in einer sammelnden Stufe, werden alle abgelegten Elemente je einmal freigegeben, und kein Element erreicht eine spätere Stufe (R-13.118). | Laufzeit |
| R-13.111/x | `chunked(size)` liefert aufeinanderfolgende Stücke aus `size` Elementen als `Slice<T>`, das letzte womöglich kürzer, mit einem `size` ab der Länge eines und bei einer leeren Kette keines. Ein `size` unter 1 ist ein Programmfehler (`FailError`) gleich nach seiner Auswertung, auch bei einer leeren Kette (R-13.119). Ein Stück kann die Kette nicht verlassen (R-4.51). | abgelehnt, Laufzeit |
| R-13.111/y | `windowed(size, step)` liefert nur volle Fenster aus `size` Elementen als `Slice<T>`, je `step` Elemente versetzt; `step` ist ohne Angabe 1 und darf größer als `size` sein. Mit weniger als `size` Elementen gibt es keines. Ein `size` oder `step` unter 1 ist ein Programmfehler (`FailError`) gleich nach seiner Auswertung (R-13.119). | Laufzeit |
| R-13.111/z | Vor dem ersten `map` ist das Element ein lesender Borrow auf das Element der Quelle: Ein nicht kopierbares lässt sich nicht herausgeben (R-5.3). Nach `map` und `mapNotNull` ist es ein eigener Wert und lässt sich verschieben. | abgelehnt, Laufzeit |
| R-13.111/aa | Die Zeichen eines `string` und die Werte von `Seq::range` gibt eine Endoperation als Kopien heraus. Eine Methode mit Ergebnis `ref T` darf ein Zeichen einer `string`-Quelle zurückgeben, die von `this` ausgeht. (F-109, offen) | Laufzeit |
| R-13.111/ab | Nach `flatMap` ist das Element das der inneren Kette: ein lesender Borrow auf das Element der inneren Quelle, nach einem `map` in der inneren Kette ein eigener Wert. | abgelehnt, Laufzeit |
| R-13.111/ac | Nach `concat` ist das Element ein eigener Wert, wenn beide Seiten eigene Werte liefern, sonst ein lesender Borrow. Ein eigener Wert einer Seite wird dann am Ende seines Durchlaufs freigegeben. | abgelehnt, Laufzeit |
| R-13.111/ad | Bei mehreren Teilen entscheidet `concat` das je Teil: Ein Teil ist ein eigener Wert, wenn er es auf beiden Seiten ist. (F-108, offen) | abgelehnt, Laufzeit |
| R-13.111/ae | Der Teil aus `enumerate` ist ein eigener Wert. Die Teile aus `zip` sind von derselben Art wie das Element von `q`, nach einem `map` in `q` also eigene Werte. | Laufzeit |
| R-13.111/af | Nach `unpack` ist jeder Teil ein lesender Borrow auf das Tupel oder den Eintrag und lässt sich nicht herausgeben, wenn er nicht kopierbar ist. War das Tupel ein eigener Wert, wird es am Ende des Durchlaufs einmal freigegeben (R-13.126). | abgelehnt, Laufzeit |
| R-13.111/ag | `distinct`, `distinctBy` und die sammelnden Stufen ändern die Art eines Teils nicht: Ein eigener Wert bleibt einer und lässt sich danach verschieben, ein Borrow auf die Quelle bleibt ein Borrow. Nur eine Kopie ist nach einer sammelnden Stufe ein eigener Wert. | abgelehnt, Laufzeit |
| R-13.111/ah | Ein Parameter, der das Element aufnimmt, darf jeden Typ haben, in den es sich als Argument umwandeln lässt: einen breiteren Zahlentyp, `T?`, eine Basisklasse oder ein Mixin, auch bei anderen Funktionswerten, bei `sortedBy` und `sortedWith`. Das Element behält seinen Typ. Der erste Parameter von `fold` darf ohne `own` stehen und bestimmt den Typ des Akkumulators. | Laufzeit |
| R-13.111/ai | Passt der Typ eines Parameters nicht, ist das ein Fehler am Argument. | abgelehnt |
| R-13.111/aj | Ein Parameter `own T` eines Lambdas nimmt ein eigenes Element an jeder Stelle außer in `flatMap`, wo er ein Fehler ist (R-13.114); wird das Element danach noch gebraucht (etwa nach `filter`), ist das der Fehler R-5.3. Ein Parameter `shared T` ist an einem eigenen Objekt ein Fehler. (F-107, offen) | abgelehnt, Laufzeit |
| R-13.111/ak | Ein eigener Wert, den ein späteres `map` ersetzt, `flatMap` verbraucht oder `filter`, `takeWhile` und `skip` verwerfen, wird am Ende des Durchlaufs seines Elements freigegeben. (F-104, offen) | Laufzeit |
| R-13.111/al | Mehrere eigene Teile eines Elements werden rückwärts freigegeben, der letzte Teil zuerst. (F-104, offen) | Laufzeit |
| R-13.111/am | Die Schlüssel von `sortedBy` und `thenBy` werden mit dem Ende der Kette freigegeben, in der Reihenfolge, in der sie ankamen, die von `distinctBy` dann mit ihrer Menge. (F-105, offen) | Laufzeit |
| R-13.111/an | Erfüllt das Element oder der Schlüssel nicht, was eine Stufe verlangt, steht an dieser Stufe ein Fehler je verletzter Schranke; für den Schlüssel von `thenBy` ist das `thenBy`. | abgelehnt |

### R-13.112 Endoperationen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.112/a | `count()` liefert die Anzahl der Elemente als `i64`; bei einer leeren Kette ist das 0. Wie jedes Ergebnis einer Endoperation darf es nicht unbenutzt bleiben (R-8.13). | abgelehnt, Laufzeit |
| R-13.112/b | `any(p)` ist wahr, wenn `p` für mindestens ein Element wahr ist, `all(p)`, wenn für jedes, und `none(p)`, wenn für keines. Für eine leere Kette ist `any` falsch, `all` und `none` sind wahr. | Laufzeit |
| R-13.112/c | `forEach(f)` ruft `f` einmal je Element in der Reihenfolge der Kette und liefert keinen Wert. Ein Lambda, das einen Wert liefert, oder eines mit einem Parameter `mut` passt nicht und ist ein Fehler (R-10.14). | abgelehnt, Laufzeit |
| R-13.112/d | `fold(acc, step)` ersetzt den Akkumulator je Element, in der Reihenfolge der Kette, durch `step(acc, element)` und liefert den letzten. Ohne Element liefert es `acc` selbst, auch einen Wert, der sich nur verschieben lässt. | Laufzeit |
| R-13.112/e | Der erste Parameter des Lambdas von `fold` darf ohne `own` stehen; der Akkumulator ist dann im Lambda nur lesbar geliehen. | Laufzeit |
| R-13.112/f | `sum()` liefert die Summe im Elementtyp, 0 bei einer leeren Kette. Passt die Summe nicht in diesen Typ, gilt R-4.14: im Debugmodus ein `OverflowError`, im Releasemodus der Wert modulo 2ⁿ. Ist ein Gleitkommaelement NaN, ist die Summe NaN. | Laufzeit |
| R-13.112/g | `sum()` rechnet `0 + e₁ + e₂ + …` in der Reihenfolge der Kette, jede Addition im Elementtyp. Ein Überlauf in einem Zwischenwert ist deshalb einer nach R-4.14, auch wenn die ganze Summe passte, und die Summe aus lauter `-0.0` ist `0.0`. (Vorschlag zu F-94) | keine: offen, F-94 |
| R-13.112/h | `min()` und `max()` liefern das kleinste und das größte Element nach `<` und `>`, bei `string` nach Skalarwerten, und `null` bei einer leeren Kette. Von gleichen Elementen liefern beide das erste, auch von `0.0` und `-0.0`. | Laufzeit |
| R-13.112/i | `min()` und `max()` liefern NaN, sobald ein Gleitkommaelement NaN ist, gleich ob es am Anfang, in der Mitte oder am Ende steht. | Laufzeit |
| R-13.112/j | `min()` und `max()` lesen auch nach dem ersten NaN alle Elemente; vor dem Ende der Kette enden nur `any`, `all`, `none`, `first` und `find`. (F-102, offen) | Laufzeit |
| R-13.112/k | `minBy(key)` und `maxBy(key)` rufen `key` je Element genau einmal und liefern das Element mit dem kleinsten bzw. größten Schlüssel nach `compareTo`, von gleichen Schlüsseln das erste und `null` bei einer leeren Kette. Das ist dasselbe Element wie bei `sortedBy(key).first()` bzw. `sortedByDescending(key).first()`. NaN-Schlüssel stehen hinter allen Zahlen. | Laufzeit |
| R-13.112/l | `minBy` und `maxBy` geben den unterlegenen Schlüssel und das unterlegene eigene Element frei, bevor das nächste Element gelesen wird: unterliegt das neue, erst den Schlüssel, unterliegt das bisher beste, erst das Element. Den letzten Schlüssel gibt das Ende der Kette frei. Wie sie `compareTo` rufen, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-105, offen) | Laufzeit |
| R-13.112/m | `first()` liefert das erste Element, `last()` das letzte und `find(p)` das erste, für das `p` wahr ist; gibt es keines, ist das Ergebnis `null`. Bei einem nullbaren Elementtyp bleibt der Typ `T?`, und ein gefundenes `null` ist von einem fehlenden Element nicht zu unterscheiden. | Laufzeit |
| R-13.112/n | `toVector()` liefert einen neuen Vektor `T[]` mit allen Elementen in der Reihenfolge der Kette, bei einer leeren Kette einen leeren. | Laufzeit |
| R-13.112/o | `partition(p)` ruft `p` je Element einmal und liefert ein Tupel aus zwei Vektoren: zuerst die Elemente, für die `p` wahr ist, dann die anderen, beide in der Reihenfolge der Kette. Eine Seite ohne Element ist ein leerer Vektor. | Laufzeit |
| R-13.112/p | `toSet()` liefert ein `Set<T>` mit den Elementen in der Reihenfolge der Kette; von gleichen Elementen (nach R-13.18, also auch zwei NaN) bleibt das erste. Ein `using` für `Set` ist nicht nötig. | Laufzeit |
| R-13.112/q | `join(sep)` verbindet `string`-Elemente in der Reihenfolge der Kette und setzt `sep` nur zwischen zwei Elemente. Ein einzelnes Element bleibt ohne Trenner, eine leere Kette ergibt den leeren Text. | Laufzeit |
| R-13.112/r | `toMap()` an zwei Teilen (Schlüssel, Wert) und `toMap(key, value)` an einem Teil liefern eine `Map<K, V>`; beide Lambdas laufen je Element einmal, `key` zuerst. Ein gleicher Schlüssel ersetzt den Wert, und die Schlüssel stehen in der Reihenfolge ihres ersten Auftretens. Ein `using` für `Map` ist nicht nötig. | Laufzeit |
| R-13.112/s | Von zwei gleichen Schlüsseln bleibt bei `toMap`, `groupBy` und `countBy` der erste in der Map; der spätere wird freigegeben. (F-88, offen) | Laufzeit |
| R-13.112/t | `toSortedSet()` liefert ein `SortedSet<T>` mit den Elementen aufsteigend nach `compareTo` (NaN hinter allen Zahlen); von gleichen Elementen bleibt das erste. Ein `using` ist nicht nötig. | Laufzeit |
| R-13.112/u | `toSortedMap()` an zwei Teilen und `toSortedMap(key, value)` an einem Teil liefern eine `SortedMap<K, V>` aufsteigend nach `compareTo` der Schlüssel. Ein gleicher Schlüssel ersetzt den Wert, der Schlüssel des ersten bleibt. Ein `using` ist nicht nötig. | Laufzeit |
| R-13.112/v | `groupBy(key)` liefert eine `Map<K, T[]>` mit den Elementen, `groupBy(key, value)` eine `Map<K, V[]>` mit den Werten `value(element)`, in Gruppen nach `key`. Die Schlüssel stehen in der Reihenfolge ihres ersten Auftretens, jede Gruppe in der der Kette; `key` läuft je Element einmal und vor `value`. Eine leere Kette ergibt eine leere Map. | Laufzeit |
| R-13.112/w | `countBy(key)` liefert eine `Map<K, i64>` mit der Zahl der Elemente je Schlüssel, die Schlüssel in der Reihenfolge ihres ersten Auftretens. Das Element wird nicht kopiert, es darf also ein nicht kopierbares der Quelle sein. | Laufzeit |
| R-13.112/x | Wie oft und wann `toSet`, `toMap`, `groupBy` und `countBy` `hash` und `equals` rufen, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |
| R-13.112/y | Die Schranken gelten nach R-7.26, sonst ist der Aufruf ein Fehler: `Comparable<K>` für den Schlüssel von `minBy`, `maxBy` und `toSortedMap` und für das Element von `toSortedSet`, `Hashable & Equatable` für das Element von `toSet` und den Schlüssel von `toMap`, `groupBy` und `countBy`. | abgelehnt |
| R-13.112/z | Eine Operation, die ein Element herausgibt, kopiert es, wenn es ein Borrow auf die Quelle ist: Die Quelle bleibt unverändert, und die Kopie eines Elements `shared T` ist ein weiterer Verweis auf dasselbe Objekt. | Laufzeit |
| R-13.112/aa | Gibt eine Operation ein geliehenes Element heraus, das nicht kopierbar ist (ein Objekt einer Klasse, ein Vektor, ein `Entry`), ist das ein Fehler nach R-5.3. | abgelehnt |
| R-13.112/ab | Von `groupBy`, `toMap` und `toSortedMap` geben nur `groupBy(key)`, `toMap()` und `toSortedMap()` das Element heraus. Die Fassungen mit `value` lesen es nur und gehen auch an geliehenen, nicht kopierbaren Elementen. | Laufzeit |
| R-13.112/ac | Nach `map` ist das Element ein eigener Wert und wird in das Ergebnis verschoben, auch wenn es nicht kopierbar ist. Ein eigenes Element, das nicht herausgegeben wird, wird genau einmal freigegeben, auch wenn ein Lambda wirft. | Laufzeit |
| R-13.112/ad | `sum` verlangt Zahlen, `min` und `max` Zahlen oder `string`, `join` `string`-Elemente. Jeder andere Elementtyp (auch `byte`, `char`, ein Tupel und ein nullbarer Typ) ist ein Fehler an der Endoperation. | abgelehnt |
| R-13.112/ae | An einem Element mit n ≥ 2 Teilen liefern `first`, `last`, `find`, `minBy` und `maxBy` ein Tupel `(T₁, …, Tₙ)?` und `toVector` einen Vektor `(T₁, …, Tₙ)[]`. Jeder Teil wird dafür einzeln kopiert (Borrow) oder verschoben (eigener Wert). | Laufzeit |

### R-13.113 for über eine Kette

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.113/a | `for (T x : kette) S` führt `S` je Element der Kette einmal aus, in ihrer Reihenfolge, bei einer leeren Kette nie. `T` darf ein breiterer Zahltyp als der des Elements sein. | Laufzeit |
| R-13.113/b | Vor dem ersten `map` ist `x` ein lesender Borrow auf das Element der Quelle und lässt sich nicht verschieben; `shared T x` über ein solches Element vom Typ `T` ist ein Fehler. Direkt nach einem `map` besitzt `x` das Element für einen Durchlauf: Es lässt sich verschieben oder als `shared T x` übernehmen, sonst wird es am Ende des Durchlaufs freigegeben, auch nach `break` und einer Exception. | abgelehnt, Laufzeit |
| R-13.113/c | Ob `x` das Element besitzt, richtet sich nach der Art des Elements am Ende der Kette (R-13.111), nicht danach, ob irgendwo ein `map` steht: Nach `concat` mit einer geliehenen Seite, `flatMap` über eine Quelle und `unpack` ist `x` wieder ein Borrow. | abgelehnt, Laufzeit |
| R-13.113/d | `x` ist nur lesbar, auch wenn es das Element besitzt, ebenso jeder Name einer Zerlegung: Eine Zuweisung, `++` und `mut x` sind Fehler (R-8.19). | abgelehnt |
| R-13.113/e | `break`, `continue` und `return` in `S` wirken auf diese Schleife, auch nach `flatMap` und `concat`: `break` beendet die ganze Kette, `continue` geht zum nächsten Element, auch innerhalb der inneren Kette. | Laufzeit |
| R-13.113/f | `mut` vor der Schleifenvariable über eine Kette ist ein Fehler, `own` ein Syntaxfehler (R-8.23). | abgelehnt |
| R-13.113/g | Auch `mut` nur vor der Kette (`for (T x : mut v.seq())`) ist ein Fehler. (F-108, offen) | abgelehnt |
| R-13.113/h | Über ein Element mit n ≥ 2 Teilen zerlegt `for ((T₁ x₁, …, Tₙ xₙ) : kette) S` das Element: `xᵢ` bindet den Teil i wie `x`, als Borrow, Kopie oder eigener Wert für einen Durchlauf. Jedes `Tᵢ` darf `var` sein. | Laufzeit |
| R-13.113/i | Ein Name vom Typ `shared D`, geschrieben oder über `var`, hält einen eigenen Verweis und sperrt nichts, ebenso ein Parameter dieses Typs im Lambda einer Stufe oder Endoperation: Das Objekt lässt sich im Durchlauf über einen anderen Verweis ändern. Ein Name `D` über einem Element vom Typ `shared D` sperrt das Objekt für den Durchlauf lesend; es zu ändern ist ein `BorrowError` (R-8.23). | Laufzeit |
| R-13.113/j | Hat das Element n ≥ 2 Teile, hat die Zerlegung genau n Namen; eine andere Zahl und eine einzelne Variable sind Fehler an `for` (R-13.116). | abgelehnt |
| R-13.113/k | Hat das Element einen Teil vom Typ `Entry<K, V>` oder einem Tupeltyp, zerlegt es `for` nach R-8.23 mit zwei Namen oder einem Namen je Tupelelement. | Laufzeit |
| R-13.113/l | In jeder Zerlegung von `for` darf `Tᵢ` ein breiterer Typ sein als der Teil, wie bei einer einzelnen Schleifenvariable, auch über Tupeln und Einträgen. Die Zerlegung `(T₁ x₁, …) = t;` wandelt dagegen nicht um (R-4.34). (F-108, offen) | abgelehnt, Laufzeit |
| R-13.113/m | Zwischenwerte in den Argumenten der Stufen im Kopf von `for` werden vor dem ersten Durchlauf freigegeben; nur die, unter denen eine Quelle liegt, leben bis zum Ende der Schleife. (F-104, offen) | Laufzeit |

### R-13.114 Argumente von `flatMap` und `concat`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.114/a | Das Argument von `flatMap` ist ein normales Lambda mit einem Ausdruck als Rumpf; ein Lambda mit Blockrumpf, ein `own`-Lambda und ein anderer Funktionswert sind Fehler. | abgelehnt |
| R-13.114/b | Der Rumpf des Lambdas und das Argument von `concat` sind eine Quelle, auch ein Zwischenwert wie `s.split(",")`, oder eine Kette ohne Endoperation, auch `Seq::range`. | Laufzeit |
| R-13.114/c | Lässt sich der Rumpf oder das Argument nicht durchlaufen, gilt derselbe Fehler wie für `for` darüber (R-8.23). | abgelehnt |
| R-13.114/d | Beide Seiten von `concat` haben denselben Elementtyp, ohne Umwandlung: `i64` und `i32` oder `Box` und `Box?` sind ein Fehler an `concat`, auch wenn die Stufen danach mit beiden Typen gültig wären. | abgelehnt |
| R-13.114/e | Die linke Seite gibt einem Array-Literal als Argument von `concat` keinen Elementtyp vor: Neben `i64[] v` ist `v.seq().concat([2, 3])` ein Fehler an `concat`, denn das Literal ist ein `i32[]`, und `concat([])` ein Fehler nach R-4.32. | abgelehnt, Laufzeit |
| R-13.114/f | Bei mehrteiligen Elementen hat das Lambda von `flatMap` einen Parameter je Teil. Beide Seiten von `concat` haben dann gleich viele Teile mit jeweils gleichem Typ; verschieden viele sind ein Fehler an `concat`. | abgelehnt, Laufzeit |
| R-13.114/g | Eine sammelnde Stufe im Lambda von `flatMap` oder im Argument von `concat` ist ein Fehler an dieser Stufe (R-13.118). | abgelehnt |
| R-13.114/h | Die Besitzform zählt beim Vergleich der Elementtypen nicht: `Item[]` und `shared Item[]` lassen sich verbinden. Das Element ist dann ein lesender Borrow auf `Item`; es einem geteilten oder besitzenden Ziel zu geben ist ein Fehler (R-5.3). (F-111, offen) | abgelehnt, Laufzeit |

### R-13.115 Formatangaben

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.115/a | Das erste einzelne `:` außerhalb von Klammern beginnt in einem Platzhalter die Formatangabe aus `-`, `+`, `0`, Breite, `.n` und `x` in dieser Reihenfolge, jeder Teil wahlweise. Eine leere Angabe, ein unbekanntes Zeichen und eine andere Reihenfolge sind ein Fehler an der Formatangabe. | abgelehnt |
| R-13.115/b | Eine Breite `w` füllt den Text links mit Leerzeichen auf `w` Zeichen (Skalarwerte) auf; längerer Text bleibt ungekürzt. Sie ist bei jedem Typ erlaubt, der nach R-8.29 in einem Platzhalter stehen darf; ein Wert vom Typ `T?` bleibt auch mit einer Angabe ein Fehler. | abgelehnt, Laufzeit |
| R-13.115/c | Die Breite liegt zwischen 1 und 999 und hat keine führende Null; jede andere ist ein Fehler. | abgelehnt, Laufzeit |
| R-13.115/d | `-` füllt rechts statt links auf, bei jedem Typ aus R-8.29. Ohne Breite ist es ein Fehler. | abgelehnt, Laufzeit |
| R-13.115/e | `0` füllt eine Zahl, deren Text mit einer Dezimalziffer beginnt, links mit Nullen auf, hinter einem Vorzeichen. Ohne Breite und zusammen mit `-` ist es ein Fehler. | abgelehnt, Laufzeit |
| R-13.115/f | `0` füllt auch einen Hextext mit Nullen auf, der mit einem Buchstaben beginnt: `{n:04x}` mit 255 ergibt `00ff`, mit −255 und der Breite 5 `-00ff`. (Vorschlag zu F-82) | keine: offen, F-82 |
| R-13.115/g | Mit `0` werden `NaN` und die unendlichen Werte links mit Leerzeichen aufgefüllt, vor einem Vorzeichen. (F-82, offen) | Laufzeit |
| R-13.115/h | `+` setzt `+` vor eine Zahl, deren Text nicht mit `-` beginnt, auch vor `0`; −0 behält sein `-`, und `NaN` bleibt ohne Vorzeichen. Zusammen mit `x` ist es ein Fehler. | abgelehnt, Laufzeit |
| R-13.115/i | `.n` schreibt `n` Nachkommastellen wie `Fmt::fixed`, mit 0 ohne Punkt. `n` hat eine bis drei Dezimalziffern, auch mit führenden Nullen (`.007`); keine oder mehr Ziffern und `x` daneben sind ein Fehler. | abgelehnt, Laufzeit |
| R-13.115/j | `x` schreibt eine Ganzzahl hexadezimal mit Kleinbuchstaben und ohne Präfix, eine negative als `-` und Betrag, auch `N::MIN`. Neben `+` und `.n` ist es ein Fehler. | abgelehnt, Laufzeit |
| R-13.115/k | Zuerst entsteht der Text (`toString()`, `.n` oder `x`), dann wirkt `+`, zuletzt das Auffüllen: `{n:+05}` mit 42 ergibt `+0042`. | Laufzeit |
| R-13.115/l | Eine `0` am Anfang (hinter `-` und `+`) ist das Auffüllen und nie ein Teil der Breite: `{n:03}` mit 7 ergibt `007`, `{n:00}` und `{n:003}` sind Fehler. | abgelehnt, Laufzeit |
| R-13.115/m | Eine Angabe an einem Typ, für den sie nicht erlaubt ist, ist ein Fehler: `0` und `+` gibt es nur an Zahlen (nicht an `byte`), `.n` nur an Gleitkommatypen und `x` nur an Ganzzahltypen. | abgelehnt |
| R-13.115/n | Breite und Stellenzahl sind Literale; ein Name oder ein Ausdruck an ihrer Stelle ist ein Fehler. | abgelehnt |

### R-13.116 Mehrteilige Elemente

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.116/a | Ein Element hat einen oder mehrere Teile, ohne Obergrenze. Jeder Teil ist für sich ein lesender Borrow oder ein eigener Wert: Neben der eigenen Stelle aus `enumerate` bleibt das Objekt der Quelle ein Borrow auf dasselbe Objekt. | Laufzeit |
| R-13.116/b | Die eigenen Teile eines Elements und die Elemente, die `map` ersetzt hat, enden am Ende des Durchlaufs, der zuletzt entstandene Wert zuerst und jeder genau einmal. (F-104, offen) | Laufzeit |
| R-13.116/c | Der Name eines Teils ist nur lesbar, im Lambda und in der Zerlegung von `for`, auch bei einem eigenen Wert; eine Zuweisung an ihn ist ein Fehler (R-8.19). | abgelehnt |
| R-13.116/d | Im Rumpf von `for` lässt sich ein Teil, der ein eigener Wert ist, verschieben (R-13.113), obwohl sein Name nur lesbar ist; im Lambda einer Stufe oder Endoperation nicht. | Laufzeit |
| R-13.116/e | An n Teilen hat ein Lambda von `filter`, `map`, `mapNotNull`, `takeWhile`, `skipWhile`, `flatMap`, `distinctBy`, `sortedBy`, `sortedByDescending`, `thenBy`, `thenByDescending`, `any`, `all`, `none`, `find`, `minBy`, `maxBy`, `groupBy(key, value)`, `countBy` und `forEach` genau n Parameter in der Reihenfolge der Teile. Ein Parameter, der ein Tupel zerlegt (R-10.19), zählt als einer. | Laufzeit |
| R-13.116/f | An n Teilen hat das Lambda von `fold` n + 1 Parameter: zuerst den Akkumulator, dann die Teile in ihrer Reihenfolge. | Laufzeit |
| R-13.116/g | Ein Funktionswert, der kein Lambda im Text ist (etwa eine Variable vom Typ `Func<T₁, …, Tₙ, R>`), wird mit den n Teilen als Argumenten gerufen, bei `fold` mit dem Akkumulator davor. | Laufzeit |
| R-13.116/h | `take`, `skip`, `enumerate`, `zip`, `concat`, `reversed`, `sortedBy`, `sortedByDescending`, `thenBy`, `thenByDescending`, `count`, `first`, `last`, `minBy`, `maxBy`, `groupBy(key, value)`, `countBy` und `toVector` gehen bei jeder Zahl von Teilen und behalten alle Teile; `enumerate` setzt einen davor, `zip` hängt die der rechten Seite an. | Laufzeit |
| R-13.116/i | `sum`, `min`, `max`, `join`, `toSet`, `toSortedSet`, `distinct`, `sorted`, `sortedDescending`, `sortedWith`, `chunked`, `windowed`, `unpack`, `partition`, `groupBy(key)`, `toMap(key, value)` und `toSortedMap(key, value)` verlangen einen Teil; an mehreren sind sie ein Fehler an dieser Operation. | abgelehnt |
| R-13.116/j | `toMap()` und `toSortedMap()` verlangen genau zwei Teile; an einem Teil, auch vom Typ eines Paars, und an drei Teilen sind sie ein Fehler an dieser Operation. | abgelehnt |
| R-13.116/k | Nach `map` und `mapNotNull` hat das Element einen Teil, nach `flatMap` so viele wie ein Element der inneren Quelle oder Kette, nach `unpack` so viele, wie das Tupel Elemente hat, und zwei bei einem `Entry`. | Laufzeit |
| R-13.116/l | Jede Stufe der inneren Kette von `flatMap` beginnt für jedes äußere Element neu: `enumerate` zählt wieder ab 0, und `distinct` und `distinctBy` vergessen, was sie gesehen haben. (F-102, offen) | Laufzeit |
| R-13.116/m | Ein Lambda mit einer anderen Zahl von Parametern an einem Element mit mehreren Teilen ist ein Fehler an seiner Stufe oder Endoperation, bei `fold` auch eines ohne einen der Teile. | abgelehnt |
| R-13.116/n | Über ein Element mit mehreren Teilen sind eine Zerlegung mit einer anderen Zahl von Namen und `for (T x : kette)` mit nur einem Namen Fehler an `for`. | abgelehnt |
| R-13.116/o | Hat das Element einen Teil vom Tupeltyp oder `Entry`, zählt `for` mit mehreren Namen die Elemente dieses Tupels bzw. Schlüssel und Wert (R-8.23), nicht den einen Teil. | Laufzeit |

### R-13.117 Argument von `zip`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.117/a | Das Argument von `zip` ist eine Quelle, auch ein Zwischenwert, oder eine Kette ohne Endoperation, deren Stufen nur `filter`, `map`, `mapNotNull`, `take`, `skip`, `takeWhile`, `skipWhile` und `enumerate` sind, auch mit `seqFrom(k)` oder `Seq::range` als Anfang. | Laufzeit |
| R-13.117/b | `flatMap`, `concat`, `zip`, `distinct`, `distinctBy` und die sammelnden Stufen (R-13.118) im Argument sind Fehler an `zip`. | abgelehnt |
| R-13.117/c | Auch `unpack` im Argument ist ein Fehler an `zip`. | abgelehnt |
| R-13.117/d | Ein Ausdruck mit Endoperation ist ein Wert und als Quelle erlaubt, wenn er sich durchlaufen lässt (`toVector()`). Ein Ausdruck, der sich nicht durchlaufen lässt, ist ein Fehler an `zip`, auch ein Ergebnis wie das von `count()`. | abgelehnt, Laufzeit |
| R-13.117/e | Die Quelle des Arguments bleibt bis zum Ende der Kette geliehen; sie im Rumpf von `for` oder in einem Lambda zu ändern ist ein Fehler. | abgelehnt |

### R-13.118 Sammelnde Stufen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.118/a | `sorted`, `sortedDescending`, `sortedBy`, `sortedByDescending`, `sortedWith`, `reversed`, `chunked` und `windowed` lesen jedes Element, das sie erreicht, bevor das erste sie verlässt, auch wenn dahinter `take(0)` steht. Ein `take` davor begrenzt, was sie erreicht. | Laufzeit |
| R-13.118/b | `thenBy` und `thenByDescending` gehören zur sortierenden Stufe davor: Alle Schlüssel eines Elements werden in der Reihenfolge des Textes berechnet, bevor das nächste Element gelesen wird. | Laufzeit |
| R-13.118/c | Die Ordnung vergleicht die Schlüssel nacheinander, jeden in seiner Richtung, und der erste Unterschied entscheidet. Elemente mit lauter gleichen Schlüsseln behalten ihre Reihenfolge, auch absteigend. | Laufzeit |
| R-13.118/d | Jede sammelnde Stufe trennt zwei Abschnitte; ein Abschnitt läuft ganz, mit seinen Lambdas und Schlüsseln, bevor das erste Element des nächsten gelesen wird. Die Argumente aller Stufen, auch der späteren, laufen vor dem ersten Element der Kette. | Laufzeit |
| R-13.118/e | Für welche Paare die sortierenden Stufen `cmp` und `compareTo` rufen, auch absteigend und mit `thenBy`, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). Sie tun es, bevor das erste Element die Stufe verlässt. (F-87, offen) | Laufzeit |
| R-13.118/f | Eine sammelnde Stufe legt einen eigenen Wert durch Verschieben ab, auch einen nicht kopierbaren und einen `Slice<T>` aus `chunked`, und einen Grundwert, ein `string`, ein Zeichen, eine Stelle aus `enumerate` und eine Zahl aus `Seq::range` als Kopie. | Laufzeit |
| R-13.118/g | Einen lesenden Borrow auf ein Element der Quelle der Kette oder der Quelle von `zip` legt sie als seine Stelle ab; danach ist er derselbe Borrow auf dasselbe Objekt. Das Element braucht dafür nicht kopierbar zu sein. | Laufzeit |
| R-13.118/h | Bei einer Quelle mit `Iterable` behält eine sammelnde Stufe nur den Cursor und ruft `at` erneut, wenn sie das Element braucht. Wie oft, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-103, offen) | Laufzeit |
| R-13.118/i | Ist der Cursor-Typ einer Quelle mit `Iterable<T, C>` nicht kopierbar, ist eine Stufe, die ein Element als Stelle ablegt, ein Fehler an dieser Stufe. (F-103, offen) | abgelehnt |
| R-13.118/j | Jeder andere Borrow, auf ein Element einer inneren Quelle von `flatMap` oder nach `concat`, wird kopiert und überlebt deshalb einen Zwischenwert als innere Quelle. Lässt sich das Element nicht kopieren, ist das ein Fehler an der Stufe. | abgelehnt, Laufzeit |
| R-13.118/k | Die Quelle bleibt auch hinter einer sammelnden Stufe bis zum Ende der Kette geliehen; sie im Rumpf von `for` oder in einem späteren Lambda zu ändern ist ein Fehler, auch wenn die Elemente kopiert sind. | abgelehnt |
| R-13.118/l | Eigene Elemente, die die späteren Stufen nicht mehr erreichen (nach `take`, `break` oder einer entschiedenen Endoperation), werden mit der Ablage am Ende der Kette freigegeben, jedes genau einmal. | Laufzeit |
| R-13.118/m | Was in der Ablage einer sortierenden Stufe übrig ist, wird von hinten nach vorn in der sortierten Reihenfolge freigegeben, in jeder anderen Ablage und nach einer Ausnahme in der Reihenfolge der Ankunft. Hat ein Element mehrere eigene Teile, liegt jeder in seiner eigenen Ablage, und die des letzten Teils geht zuerst. (F-105, offen) | Laufzeit |
| R-13.118/n | Die Schlüssel von `sortedBy` und `thenBy` enden mit der Kette, die der letzten Stufe zuerst, jeweils in der Reihenfolge, in der sie ankamen. (F-105, offen) | Laufzeit |
| R-13.118/o | Eine Ausnahme in einem Schlüssel, in `cmp` oder in `compareTo` gibt jedes eigene Element genau einmal frei, das laufende und die abgelegten, und kein Element erreicht eine spätere Stufe. | Laufzeit |
| R-13.118/p | Eine sammelnde Stufe der Kette, die das Lambda von `flatMap` liefert oder die als Argument von `concat` oder `zip` steht, ist ein Fehler. | abgelehnt |
| R-13.118/q | Endet der Ausdruck im Lambda von `flatMap` oder im Argument von `concat` oder `zip` mit einer Endoperation (`w.seq().sorted().toVector()`), ist er eine gewöhnliche Quelle und darf sammelnde Stufen enthalten. | Laufzeit |

### R-13.119 `chunked` und `windowed`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.119/a | Jedes Stück und jedes Fenster ist ein `Slice<T>` aufeinanderfolgender gelesener Elemente in ihrer Reihenfolge. Als Slice ist es kein Ergebnis der Kette: `first()`, `minBy`, `toVector()` und ein `map`, das es liefert, sind Fehler nach R-4.51. | abgelehnt, Laufzeit |
| R-13.119/b | Direkt nach `seq()` über einem Vektor, einem Ausschnitt oder einem festen Array sind sie Slices der Quelle: Ihre Elemente sind die der Quelle selbst und dürfen nicht kopierbar sein. | Laufzeit |
| R-13.119/c | Sonst (über `string`, `Set`, `Seq::range`, einer Klasse mit `Iterable` oder nach einer anderen Stufe) sind sie Slices einer eigenen Ablage: Eigene Werte werden hineinverschoben, auch nicht kopierbare, und jeder wird genau einmal freigegeben; andere Elemente werden kopiert. | Laufzeit |
| R-13.119/d | Ist ein geliehenes Element nicht kopierbar und steht `chunked` oder `windowed` nicht direkt nach `seq()` über einem Vektor, Ausschnitt oder festen Array (etwa nach `filter` oder über einer `Map`), ist das ein Fehler an der Stufe. (F-109, offen) | abgelehnt |
| R-13.119/e | Ein nicht kopierbarer Borrow auf ein Element einer inneren Quelle von `flatMap` oder nach `concat` ist vor `chunked` und `windowed` ein Fehler an der Stufe, wie vor jeder sammelnden Stufe. | abgelehnt |
| R-13.119/f | `chunked(size)` ergibt aus n Elementen ⌈n / size⌉ Stücke: Jedes hat `size` Elemente, nur das letzte womöglich weniger. Ist `size` mindestens n, bis `i64::MAX`, ist es ein Stück, und eine leere Kette ergibt keines. | Laufzeit |
| R-13.119/g | `windowed(size, step)` ergibt für n ≥ `size` ⌊(n − size) / step⌋ + 1 Fenster aus je `size` Elementen, jedes um `step` versetzt, und sonst keines; `step` ist ohne Angabe 1. Ist `step` größer als `size`, kommen die Elemente dazwischen in keinem Fenster vor; mit `i64::MAX` bleibt es bei einem. | Laufzeit |
| R-13.119/h | `size` und `step` werden je einmal ausgewertet, in der Reihenfolge des Textes und vor dem ersten Element, auch bei einer leeren Kette. | Laufzeit |
| R-13.119/i | Ein Wert von `size` oder `step` unter 1 ist gleich nach seiner Auswertung ein Programmfehler (`FailError`), auch bei einer leeren Kette: Kein Element wird gelesen, und kein späteres Argument läuft, bei einem falschen `size` auch `step` nicht. | Laufzeit |
| R-13.119/j | Die eigene Ablage hält alle Elemente bis zum Ende der Kette und gibt sie dann von vorn nach hinten frei, auch die Elemente schon gelieferter Stücke. (F-105, offen) | Laufzeit |
| R-13.119/k | `chunked` und `windowed` dürfen auf `chunked` und `windowed` folgen: Die Ablage einer Kette darf Slices enthalten, anders als ein Vektor (R-4.51). Hinschreiben lässt sich der Typ eines solchen Stücks nicht, nur `for (var s : …)`. (F-109, offen) | abgelehnt, Laufzeit |
| R-13.119/l | Eine Methode mit Ergebnis `ref T` darf ein Element eines Stücks zurückgeben, wenn das Stück eine Slice der Quelle ist und die Quelle von `this` ausgeht; aus einer eigenen Ablage ist das ein Fehler (R-5.23). (F-109, offen) | abgelehnt, Laufzeit |

### R-13.120 `SortedMap`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.120/a | `SortedMap<K, V>` verlangt `K : Comparable<K>`; ein Schlüsseltyp, der das nicht erfüllt, ist ein Fehler (R-7.26). Für `V` gibt es keine Schranke. | abgelehnt |
| R-13.120/b | Eine `SortedMap` liefert beim Durchlaufen ihre Einträge `Entry<K, V>` aufsteigend nach den Schlüsseln, gleich in welcher Reihenfolge sie eingefügt wurden. In `for` lässt sich der Eintrag in Schlüssel und Wert zerlegen. | Laufzeit |
| R-13.120/c | Zwei Schlüssel sind gleich, wenn `compareTo` 0 liefert; `equals` wird nicht gefragt. Bei `f32` und `f64` sind `-0.0` und `0.0` derselbe Schlüssel, und alle NaN sind ein Schlüssel hinter allen Zahlen. | Laufzeit |
| R-13.120/d | `length()` liefert die Zahl der Einträge, `isEmpty()`, ob es keine gibt, `contains(k)`, ob es einen Schlüssel gleich `k` gibt. Alle drei sind `nodiscard`: `discard` darauf ist ein Fehler (R-8.15). | abgelehnt, Laufzeit |
| R-13.120/e | `get(k)` liefert einen Borrow auf den Wert des Schlüssels, der gleich `k` ist, und `null`, wenn es keinen gibt. | Laufzeit |
| R-13.120/f | `at(k)` liefert einen veränderbaren Borrow auf den Wert: Eine Zuweisung an die gebundene `ref mut`-Variable ändert den Wert in der Map. | Laufzeit |
| R-13.120/g | `at(k)` mit einem Schlüssel, den es nicht gibt, ist ein Programmfehler (`IndexError`). | Laufzeit |
| R-13.120/h | `put(k, v)` fügt den Eintrag an seiner Stelle ein. Gibt es einen gleichen Schlüssel, wird dessen Wert ersetzt und der alte sofort freigegeben; der vorhandene Schlüssel bleibt, der neue wird freigegeben, und die Länge ändert sich nicht. | Laufzeit |
| R-13.120/i | Ersetzt `put` einen Wert, wird zuerst der alte Wert freigegeben, dann der neue Schlüssel. (F-91, offen) | Laufzeit |
| R-13.120/j | `getOrPut(k, f)` liefert einen veränderbaren Borrow auf den Wert zu `k`. Fehlt der Schlüssel, wird `f()` einmal aufgerufen und ihr Ergebnis eingefügt; sonst läuft `f` nicht. | Laufzeit |
| R-13.120/k | Wirft die Factory in `getOrPut`, bleibt die Map, wie sie war, und der übergebene Schlüssel wird freigegeben. (F-91, offen) | Laufzeit |
| R-13.120/l | `remove(k)` entfernt den Eintrag mit dem gleichen Schlüssel, gibt dessen Schlüssel frei und liefert den Wert als eigenen. Gibt es keinen, ist das Ergebnis `null`, und die Map bleibt, wie sie ist. | Laufzeit |
| R-13.120/m | `first()` und `last()` liefern einen Borrow auf den Eintrag mit dem kleinsten bzw. größten Schlüssel, `null` bei leerer Map. | Laufzeit |
| R-13.120/n | `floor(k)` liefert den Eintrag mit dem größten Schlüssel, der höchstens `k` ist, `ceiling(k)` den mit dem kleinsten, der mindestens `k` ist. Gibt es `k`, ist es in beiden Fällen dieser Eintrag; gibt es keinen solchen Eintrag, ist es `null`. | Laufzeit |
| R-13.120/o | `lower(k)` liefert den Eintrag mit dem größten Schlüssel unter `k`, `higher(k)` den mit dem kleinsten über `k`, also nie den mit `k` selbst. Gibt es keinen solchen Eintrag, ist es `null`. | Laufzeit |
| R-13.120/p | `popFirst()` und `popLast()` entfernen den Eintrag mit dem kleinsten bzw. größten Schlüssel und liefern ihn als eigenen; er wird erst mit seiner Variablen freigegeben. Bei leerer Map ist das Ergebnis `null`. | Laufzeit |
| R-13.120/q | `SortedMaps::from(entries)` liefert eine neue Map mit den Paaren, eingefügt in ihrer Reihenfolge wie mit `put`: Von gleichen Schlüsseln bleibt der erste, mit dem Wert des letzten Paars. Schlüssel und Werte werden verschoben; ein leerer Vektor ergibt eine leere Map. | Laufzeit |
| R-13.120/r | Das Ende der Map und `clear()` geben die Einträge in aufsteigender Reihenfolge der Schlüssel frei, je Eintrag zuerst den Wert, dann den Schlüssel. Nach `clear()` ist die Map leer und weiter benutzbar. | Laufzeit |
| R-13.120/s | Für `K = i64` meint `m.at(x)` den Schlüssel; über einen Typ-Parameter mit der Schranke `SortedIterable` erreicht man das `at` des Cursors, das den Eintrag liefert. Bei einem anderen `K` wählt der Typ des Arguments: Ein `i64` ist ein Cursor, und ein Zahlliteral ist bei einem anderen Zahltyp wie `ui64` mehrdeutig (R-7.17). | abgelehnt, Laufzeit |
| R-13.120/t | Der Wert eines Cursors von `SortedMap` und `SortedSet` ist nicht zugesagt, nur die Folge von `begin`, `next`, `seek` und `done`. Ein Cursor, an dem kein Element steht, ist in `at` ein Programmfehler (`IndexError`). (F-89, offen) | Laufzeit |
| R-13.120/u | Zahl, Reihenfolge und Empfänger der Aufrufe von `compareTo` in `SortedMap`, `SortedSet` und `PriorityQueue` sind nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |

### R-13.121 `SortedSet`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.121/a | `SortedSet<T>` verlangt `T : Comparable<T>`; ein Elementtyp, der das nicht erfüllt, ist ein Fehler (R-7.26). | abgelehnt |
| R-13.121/b | Eine `SortedSet` hält jedes Element einmal und liefert sie beim Durchlaufen aufsteigend nach `compareTo`. Bei `f32` und `f64` sind `-0.0` und `0.0` ein Element, und alle NaN sind eines hinter allen Zahlen. | Laufzeit |
| R-13.121/c | `new SortedSet<T>()` liefert eine leere Menge. | Laufzeit |
| R-13.121/d | `add(x)` fügt `x` ein. Enthält die Menge schon ein gleiches Element, bleibt das vorhandene, und das neue wird sofort freigegeben, noch vor der nächsten Anweisung. | Laufzeit |
| R-13.121/e | `add`, `remove` und `clear` haben den Ergebnistyp `void`. `remove(x)` entfernt das gleiche Element und gibt es frei; gibt es keines, ändert sich nichts. `contains`, `length` und `isEmpty` sind `nodiscard` wie bei `SortedMap`. (F-90, offen) | Laufzeit |
| R-13.121/f | `contains(x)` sagt, ob es ein Element gleich `x` gibt, `length()` liefert die Zahl der Elemente und `isEmpty()`, ob es keine gibt. | Laufzeit |
| R-13.121/g | `clear()` entfernt alle Elemente; danach ist die Menge leer und weiter benutzbar. | Laufzeit |
| R-13.121/h | `first`, `last`, `floor`, `ceiling`, `lower` und `higher` liefern wie bei `SortedMap` das kleinste, das größte, das größte höchstens gleiche, das kleinste mindestens gleiche, das nächstkleinere und das nächstgrößere Element, hier als `ref T?`. Gibt es keines, ist das Ergebnis `null`. | Laufzeit |
| R-13.121/i | `popFirst()` und `popLast()` entfernen das kleinste bzw. größte Element und liefern es als eigenes, `null` bei leerer Menge. | Laufzeit |
| R-13.121/j | `SortedSets::from(items)` liefert eine neue Menge mit den Elementen aus `items`, jedes gleiche nur einmal. Ein leerer Vektor ergibt eine leere Menge. | Laufzeit |
| R-13.121/k | `SortedSets::from` fügt die Elemente in ihrer Reihenfolge ein: Von gleichen bleibt das erste, die späteren werden sofort freigegeben. (F-91, offen) | Laufzeit |
| R-13.121/l | `a == b` ist genau dann wahr, wenn beide Mengen gleich lang sind und zu jedem Element der einen ein nach `compareTo` gleiches in der anderen gehört, gleich in welcher Reihenfolge sie eingefügt wurden; `a != b` ist das Gegenteil. Zwei leere Mengen sind gleich, zwei Mengen mit je einem NaN auch. | Laufzeit |
| R-13.121/m | `a.intersect(b)`, `a.unite(b)` und `a.subtract(b)` liefern neue sortierte Mengen: die Elemente in beiden, in einer von beiden, in `a` und nicht in `b`. Von gleichen Elementen enthält das Ergebnis das aus `a`. Beide Operanden bleiben unverändert. | Laufzeit |
| R-13.121/n | `intersect`, `unite` und `subtract` verlangen `T : Copyable`. Auf einer Menge, die ihre Objekte allein besitzt, ist der Aufruf ein Fehler (R-7.30); die Menge selbst bleibt erlaubt. | abgelehnt |
| R-13.121/o | Das Ende der Menge und `clear()` geben die Elemente in aufsteigender Reihenfolge frei, nicht in der des Einfügens. | Laufzeit |

### R-13.122 `SortedIterable` und `seqFrom`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.122/a | `SortedIterable<T, C, K>` ist ein Mixin in `cres.core`, ohne `using` sichtbar; es importiert `Iterable<T, C>` und verlangt `nodiscard C seek(K key)`. Eine Klasse des Programms darf es importieren; fehlt ihr `seek`, ist das ein Fehler (R-7.20). `SortedMap` und `SortedSet` importieren es und erfüllen es als Schranke. | abgelehnt, Laufzeit |
| R-13.122/b | `seek` ist `nodiscard`: `discard s.seek(k)` ist ein Fehler (R-8.15). | abgelehnt |
| R-13.122/c | `seek(k)` von `SortedMap` und `SortedSet` liefert den Cursor des ersten Elements, dessen Schlüssel nicht kleiner als `k` ist, also auch den von `k` selbst. Gibt es keines, ist `done` für den Cursor wahr. | Laufzeit |
| R-13.122/d | `c.seqFrom(k)` beginnt eine Kette wie `c.seq()`, aber beim Cursor `c.seek(k)`; `begin` wird nicht gerufen. Sie liefert alle Elemente von dort bis zum Ende, keines, wenn alle Schlüssel kleiner als `k` sind oder die Sammlung leer ist. | Laufzeit |
| R-13.122/e | Hat die Klasse mehrere passende Methoden `seek`, wählt `c.seqFrom(k)` wie ein Aufruf `c.seek(k)` im Programm (R-7.17). Ist er mehrdeutig, ist das ein Fehler an `seqFrom`. (F-110, offen) | Laufzeit |
| R-13.122/f | Hinter `seqFrom(k)` gelten alle Stufen und Endoperationen wie hinter `seq()`, auch die sammelnden. Die Kette darf Quelle von `for` und rechte Seite von `zip` sein. | Laufzeit |
| R-13.122/g | Bei `c.seqFrom(k)` wird zuerst `c` ausgewertet, dann `k`, und gleich danach läuft `seek(k)`, vor den Argumenten der Stufen. Jedes davon geschieht genau einmal, auch bei `take(0)`, das kein Element liest. | Laufzeit |
| R-13.122/h | Die Quelle ist von ihrer Auswertung bis zum Ende der Kette geliehen. Sie im Ausdruck für `k` zu ändern ist ein Fehler (R-5.17). | abgelehnt |
| R-13.122/i | `c.seqFrom(lo).takeWhile(p)` liefert den Abschnitt von `lo` bis vor das erste Element, für das `p` falsch ist. | Laufzeit |
| R-13.122/j | Ein Abschnitt mit `seqFrom` und `takeWhile` braucht die Zeit von `seek` und einen Schritt je geliefertem Element. | keine: Kosten misst kein Konformitätstest |

### R-13.123 `PriorityQueue`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.123/a | `PriorityQueue<T>` verlangt `T : Comparable<T>`; ein Elementtyp, der das nicht erfüllt, ist ein Fehler (R-7.26). | abgelehnt |
| R-13.123/b | Eine mit `new PriorityQueue<T>()` erzeugte Warteschlange liefert mit `pop()` immer das kleinste vorhandene Element nach `compareTo`, eine mit `new PriorityQueue<T>(true)` erzeugte das größte. NaN steht dabei hinter allen Zahlen. | Laufzeit |
| R-13.123/c | `new PriorityQueue<T>(false)` verhält sich wie `new PriorityQueue<T>()`. (F-90, offen) | Laufzeit |
| R-13.123/d | `push(x)` stellt `x` ein, auch wenn es schon ein gleiches Element gibt. `pop()` entfernt das nächste Element und liefert es als eigenes; `push` und `pop` dürfen sich beliebig abwechseln. | Laufzeit |
| R-13.123/e | `push` und `clear` haben den Ergebnistyp `void`; `length` und `isEmpty` sind `nodiscard`, `peek` mit seinem Borrow nicht: `discard q.peek();` ist erlaubt. (F-90, offen) | angenommen |
| R-13.123/f | `pop()` auf einer leeren Warteschlange ist ein Programmfehler (`IndexError`). | Laufzeit |
| R-13.123/g | `peek()` liefert einen Borrow auf das Element, das `pop()` als nächstes liefert, ohne es zu entfernen, und `null` bei leerer Warteschlange. `length()` und `isEmpty()` nennen die Zahl der Elemente; `clear()` leert die Warteschlange. | Laufzeit |
| R-13.123/h | In welcher Reihenfolge Elemente gleichen Rangs herauskommen, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |
| R-13.123/i | Eine `PriorityQueue` ist iterierbar und liefert dabei jedes Element genau einmal, ohne es zu entfernen. Die Reihenfolge ist die innere des Heaps. | Laufzeit |
| R-13.123/j | Die innere Reihenfolge, in der die Warteschlange durchlaufen wird, ist nicht zugesagt, aber in allen Laufzeiten gleich (R-12.5). (F-87, offen) | Laufzeit |
| R-13.123/k | Das Ende der Warteschlange und `clear()` geben die Elemente in derselben Reihenfolge frei, in der ein Durchlauf unmittelbar davor sie liefert. | Laufzeit |

### R-13.124 Zusagen rund um den Vergleich

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.124/a | Wirft `compareTo` während `put`, `getOrPut`, `add` oder `push`, bleibt die Sammlung, wie sie war, weil die Vergleiche vor jeder Änderung geschehen. Das schon übergebene eigene Argument wird freigegeben, bevor ein `catch` des Aufrufers läuft; die Factory von `getOrPut` läuft nicht. | Laufzeit |
| R-13.124/b | Wirft `compareTo` während `remove`, `pop`, `floor`, `ceiling`, `lower`, `higher` oder `seek`, erreicht die Ausnahme den Aufrufer, und die Sammlung enthält danach dieselben Elemente wie vorher. | Laufzeit |
| R-13.124/c | Dasselbe gilt für alle anderen Operationen, die vergleichen: `get`, `at`, `contains`, `==`, `intersect`, `unite` und `subtract`. Ein angefangenes Ergebnis wird freigegeben. (F-91, offen) | Laufzeit |
| R-13.124/d | Wirft `compareTo` während `SortedMaps::from` oder `SortedSets::from`, werden alle übergebenen Elemente genau einmal freigegeben, die schon eingefügten und die übrigen, bevor ein `catch` des Aufrufers läuft. | Laufzeit |
| R-13.124/e | Dabei wird zuerst das laufende Element freigegeben, dann die Teilsammlung in ihrer Reihenfolge, zuletzt die noch nicht eingefügten Elemente von hinten nach vorn (R-13.17). (F-91, offen) | Laufzeit |
| R-13.124/f | Ist `compareTo` keine Ordnung (nicht transitiv, mit wechselnden Antworten oder nie 0), ist das kein Programmfehler. Jede Operation endet, und jedes Element wird genau einmal freigegeben. | Laufzeit |
| R-13.124/g | Ist `compareTo` keine Ordnung, sind die Reihenfolge, die gefundenen Elemente und die Anzahl der Einträge nicht zugesagt. Bei gleichen Antworten von `compareTo` sind sie in allen Laufzeiten gleich. (F-87, offen) | Laufzeit |
| R-13.124/h | `compareTo` kann die Sammlung nicht ändern. Erreicht es sie über einen `shared`-Verweis auf ihren Halter, ist eine Änderung während einer Operation ein `BorrowError`, und Lesen während einer nur lesenden Operation ist erlaubt. | Laufzeit |

### R-13.125 `seqFrom` ohne `SortedIterable`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.125/a | `x.seqFrom(k)` ist ein Fehler an `seqFrom`, wenn der statische Typ von `x` weder `SortedIterable` noch eine eigene Methode `seqFrom` mit einem Parameter hat. Das trifft Vektoren, Abschnitte, `Map`, `Set` und `string`, eine Klasse, die nur `Iterable` importiert, auch wenn sie eine Methode `seek` hat, und eine, deren Methode `seqFrom` eine andere Zahl von Parametern hat. | abgelehnt |
| R-13.125/b | Hat der statische Typ von `x` eine eigene oder geerbte Methode `seqFrom` mit einem Parameter, ist `x.seqFrom(k)` ein gewöhnlicher Aufruf dieser Methode und beginnt keine Kette. Das gilt auch, wenn die Klasse `SortedIterable` importiert; `seek` läuft dann nicht. | Laufzeit |
| R-13.125/c | Hat der statische Typ ein Feld `seqFrom` mit einem Funktionstyp mit einem Parameter, ist `x.seqFrom(k)` der Aufruf dieses Funktionswerts und kein Fehler (R-13.109). | Laufzeit |
| R-13.125/d | `get`, `contains`, die Nachbarn, `seek`, `put`, `add`, `remove`, `push` und `pop` vergleichen O(log n)-mal; ein Schritt des Cursors, `first`, `last` und `popLast` brauchen konstante Zeit. `put`, `add` und `remove` verschieben höchstens 512 Einträge und die Verweise von O(n / 256) Blöcken. | keine: Kosten misst kein Konformitätstest |

### R-13.126 `unpack`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.126/a | `unpack()` macht aus einem Teil vom Typ `(T₁, …, Tₙ)` mit 2 ≤ n ≤ 9 die Teile `T₁, …, Tₙ` und aus einem `Entry<K, V>` (aus `Map`, `SortedMap` oder einer Klasse mit `Iterable`) die Teile `K` und `V`. Ein Element, das selbst ein Tupel ist, bleibt ein Teil; auch ein geteiltes Tupel wird zerlegt (R-4.53). | Laufzeit |
| R-13.126/b | Jeder Teil ist ein lesender Borrow auf das Element des Tupels bzw. auf Schlüssel oder Wert des Eintrags: Nichts wird verschoben oder kopiert, und ein nicht kopierbares Objekt darin ist dasselbe Objekt. | Laufzeit |
| R-13.126/c | Eine Methode mit Ergebnis `ref T` darf einen Teil zurückgeben, der ein Borrow auf ein Element der Quelle ist, auch einen Grundwert und einen `string`. (F-109, offen) | Laufzeit |
| R-13.126/d | War der Teil vor `unpack` ein eigener Wert, lebt das Tupel bzw. der Eintrag, bis das Element die Kette durchlaufen hat, auch hinter einem späteren `map`, und wird dann genau einmal freigegeben, bevor das nächste Element gelesen wird. | Laufzeit |
| R-13.126/e | Eine Endoperation, die die Teile herausgibt, kopiert sie, auch aus einem eigenen Tupel; die Quelle bleibt ganz. Ist ein Teil nicht kopierbar, ist das ein Fehler nach R-5.3. | abgelehnt, Laufzeit |
| R-13.126/f | Eine sammelnde Stufe nach `unpack` legt Kopien der Teile ab, auch wenn das Tupel in der Quelle liegt. Ist ein Teil nicht kopierbar, ist das ein Fehler an der sammelnden Stufe. | abgelehnt, Laufzeit |
| R-13.126/g | Fehler an `unpack` sind ein Element mit mehreren Teilen, ein Teil eines anderen Typs, auch ein nullbares Tupel, und ein Tupel mit mehr als 9 Elementen. | abgelehnt |
| R-13.126/h | `unpack` zerlegt auch einen geteilten Eintrag (`shared Entry<K, V>`), der für den Durchlauf lesend gesperrt ist; ein Objekt einer Unterklasse von `Entry<K, V>` nicht. (F-109, offen) | abgelehnt, Laufzeit |
| R-13.126/i | `unpack` im Argument von `zip` ist ein Fehler an `zip`, denn R-13.117 erlaubt dort nur die genannten Stufen. | abgelehnt |

### R-13.127 `thenBy`

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.127/a | `thenBy(key)` und `thenByDescending(key)` stehen direkt nach `sortedBy`, nach `sortedByDescending` und nach einem anderen `thenBy` oder `thenByDescending`, beliebig oft und in jeder Mischung der Richtungen. Klammern um die Kette davor ändern daran nichts. | Laufzeit |
| R-13.127/b | Sie erweitern die Ordnung um einen weiteren Schlüssel: Er ordnet, aufsteigend bzw. absteigend, nur Elemente, deren frühere Schlüssel nach `compareTo` gleich sind, auch zwei NaN oder `0.0` und `-0.0`. An mehreren Teilen hat sein Lambda einen Parameter je Teil. | Laufzeit |
| R-13.127/c | An jeder anderen Stelle, am Anfang einer Kette, nach `sorted`, `sortedDescending`, `sortedWith`, `reversed` oder einer anderen Stufe wie `filter`, auch wenn weiter vorn `sortedBy` steht, sind `thenBy` und `thenByDescending` ein Fehler an dieser Stufe. | abgelehnt |

### R-13.142 Lesegrenze einer Verbindung

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.142/a | Eine Verbindung entsteht ohne Lesegrenze: `readTimeout()` ist `null`, und jedes Lesen wartet ohne Ende. `setReadTimeout(null)` stellt das wieder her. | Laufzeit |
| R-13.142/b | Mit einer Lesegrenze wirft jedes Lesen ohne eigene Zeitangabe (`readInto` und die Hilfen des Mixins, `read`, `readLine`, `readAll`) eine `TimeoutException` mit dem Ziel der Verbindung als `path`, wenn es länger als die Grenze auf Bytes der Gegenseite wartet; sie ist eine `NetException`. | Laufzeit |
| R-13.142/c | Die Grenze gilt je Warten, nicht für den ganzen Aufruf. | Laufzeit |
| R-13.142/d | Nach der Ausnahme ist kein Byte verloren: Eine unvollständige Zeile bleibt im Leser, und was `readAll` gelesen hat, kommt beim nächsten Lesen mit. | Laufzeit |
| R-13.142/e | `readWithin` und `readLineWithin` behalten ihre eigene Zeit und liefern `null`. | Laufzeit |
| R-13.142/f | Die Grenze gehört zum Leseende: `takeReader()` nimmt sie mit. | Laufzeit |
| R-13.142/g | Über TLS setzt die Sitzung fort, auch wenn die Grenze mitten in einem Datensatz abläuft. | Laufzeit |
| R-13.142/h | Eine Dauer von null oder darunter wirft eine `ArgumentException`. | Laufzeit |
| R-13.142/i | `setReadTimeout` verlangt `mut`, und sein Argument ist eine `Duration` oder `null`. | abgelehnt |

Entscheidung: §24j (F-20, 21.12.2026).

### R-13.143 Zeichensätze

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.143/a | `Charset` ist ein Enum ohne Daten mit genau den sechs Varianten `Utf8`, `Utf16Le`, `Utf16Be`, `Latin1`, `Windows1252` und `Ascii`, in dieser Reihenfolge. Weitere Zeichensätze und die Codepages des Systems gibt es nicht. | Laufzeit |
| R-13.143/b | `Utf8` ist UTF-8 nach RFC 3629. `decode` lehnt überlange Formen, kodierte Surrogate, Werte über U+10FFFF, abgeschnittene Folgen und einzelne Folgebytes mit einer `EncodingException` ab. | Laufzeit |
| R-13.143/c | `Utf16Le` und `Utf16Be` sind UTF-16 mit dem niedrigen bzw. dem hohen Byte jeder Einheit zuerst und lesen und schreiben dieselben Bytes wie `Utf16` mit `false` bzw. `true`. | Laufzeit |
| R-13.143/d | In `Latin1` ist jedes Byte mit dem Wert `v` das Zeichen mit dem Codepunkt `v`, auch 0x80 bis 0x9F; darstellbar sind genau U+0000 bis U+00FF. | Laufzeit |
| R-13.143/e | `Windows1252` liest und schreibt 0x00 bis 0x7F und 0xA0 bis 0xFF wie `Latin1` und die übrigen Bytes nach der Tabelle von Windows-1252, 0x80 also als `€`. | Laufzeit |
| R-13.143/f | In `Windows1252` bedeuten die Bytes 0x81, 0x8D, 0x8F, 0x90 und 0x9D nichts, und die Zeichen U+0080 bis U+009F sind nicht darstellbar; beides ist eine `EncodingException`. | Laufzeit |
| R-13.143/g | `Ascii` kennt genau die Bytes 0x00 bis 0x7F und die Zeichen mit demselben Codepunkt; ein Byte ab 0x80 und ein Zeichen ab U+0080 sind eine `EncodingException`. | Laufzeit |
| R-13.143/h | Bedeutet ein Byte oder eine Folge nichts, wirft `decode` eine `EncodingException` und ersetzt nichts. `position` ist die Stelle des ersten betroffenen Bytes in `data`, bei einer Folge also die ihres ersten Bytes. | Laufzeit |
| R-13.143/i | Auch eine ungerade Zahl von Bytes und ein einzelnes Surrogat in UTF-16 sind in `decode` eine `EncodingException`; beim Surrogat ist `position` die Stelle seines ersten Bytes. | Laufzeit |
| R-13.143/j | Ist die Zahl der Bytes in UTF-16 ungerade und gibt es davor keinen Fehler, ist `position` die Stelle des letzten Bytes. (F-76, offen) | Laufzeit |
| R-13.143/k | Stellt der Zeichensatz ein Zeichen nicht dar, wirft `encode` eine `EncodingException` und ersetzt nichts. `position` ist die Stelle des Zeichens in `text`, gezählt in Zeichen. | Laufzeit |
| R-13.143/l | Sind in `encode` mehrere Zeichen nicht darstellbar, ist `position` die Stelle des ersten. (F-76, offen) | Laufzeit |
| R-13.143/m | Für jeden Text, den `encode` annimmt, liefert `decode` ihn aus dessen Ergebnis zurück, und für alle Bytes, die `decode` annimmt, liefert `encode` sie aus dessen Ergebnis zurück. | Laufzeit |
| R-13.143/n | In `Utf8`, `Utf16Le` und `Utf16Be` nimmt `encode` jeden Text an, auch `\0`, Zeichen über U+FFFF und U+10FFFF. | Laufzeit |

### R-13.144 BOM

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.144/a | `Charsets::detect(head)` liefert `Utf8`, wenn `head` mit `EF BB BF` beginnt, `Utf16Le` für `FF FE` und `Utf16Be` für `FE FF`, gleich was danach kommt. | Laufzeit |
| R-13.144/b | Sonst liefert `detect` `null`: für leere und zu kurze Eingaben, für andere Bytes und für eine BOM, die nicht am Anfang steht. | Laufzeit |
| R-13.144/c | `Charsets::bom(charset)` liefert für `Utf8`, `Utf16Le` und `Utf16Be` die Bytes, die `detect` erkennt, und für `Latin1`, `Windows1252` und `Ascii` einen leeren Vektor. | Laufzeit |
| R-13.144/d | In `Utf8`, `Utf16Le` und `Utf16Be` liest `Charsets::decode` die BOM des Zeichensatzes als das Zeichen U+FEFF, und `Charsets::encode` schreibt keine von sich aus; U+FEFF im Text ergibt ihre Bytes. | Laufzeit |
| R-13.144/e | In `Latin1` und `Windows1252` sind die Bytes einer BOM gewöhnliche Bytes, in `Ascii` ungültige. U+FEFF ist in keinem der drei darstellbar. | Laufzeit |
| R-13.144/f | `detect` erkennt UTF-32 nicht: `FF FE 00 00` ergibt `Utf16Le` und `00 00 FE FF` ergibt `null`. | Laufzeit |

### R-13.145 Hüllen und Ausnahmen

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.145/a | Wirft `readInto` des inneren Stroms, ist ein `BufferedReader` danach in dem Zustand vor dem Aufruf; weiteres Lesen liefert jedes Byte genau einmal. | Laufzeit |
| R-13.145/b | Dasselbe gilt für einen `TextReader` über einem Strom, mit und ohne Zeichensatz und mit `detect`, für `readLine` und `readAll`. | Laufzeit |
| R-13.145/c | `copyTo` hat geschrieben, was es gelesen hat; ein zweiter Aufruf kopiert den Rest. | Laufzeit |
| R-13.145/d | Bei `readFully` stehen die gelesenen Bytes in `buf`, ihre Zahl geht verloren; was `readToEnd` und `skip` gelesen haben, ist verbraucht. | Laufzeit |

Entscheidung: §24j (V-13.94, 21.12.2026).

### R-13.146 Text in einem Zeichensatz

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.146/a | Zeilen trennt LF in der Einheit des Zeichensatzes; in UTF-16 trennt ein Byte 0x0A an der falschen Stelle einer Einheit nicht. | Laufzeit |
| R-13.146/b | Ungültige Bytes werfen eine `EncodingException` mit der Stelle ab dem Anfang des Stroms; nach `readLine` ist die Zeile verbraucht, die nächste kommt. | Laufzeit |
| R-13.146/c | `of` mit Zeichensatz behandelt eine BOM nicht; `detect` liest sie, bestimmt damit den Zeichensatz und lässt sie weg, ohne BOM liest es UTF-8. | Laufzeit |
| R-13.146/d | `TextReader::of(inner)` und `File::openTextReader` bleiben bei UTF-8 und der `FormatException`. | Laufzeit |
| R-13.146/e | Der Zeichensatz ist ein `Charset`, kein Text. | abgelehnt |
| R-13.146/f | `readAll` hat nach ungültigen Bytes nichts verbraucht: Ein weiteres `readAll` wirft wieder, und `readLine` liefert die Zeilen davor und danach. | Laufzeit |
| R-13.146/g | `detect` liest für die BOM nur nach, solange die ersten Bytes noch ihr Anfang sein können: Eine vollständige erste Zeile kommt ohne weiteres Lesen. | Laufzeit |
| R-13.146/h | Eine BOM, die der Strom in mehreren Stücken liefert, wird erkannt; ein Strom, der mit dem Anfang einer BOM endet oder ihn anders fortsetzt, ist UTF-8. | Laufzeit |

Entscheidung: §24j (F-21, 21.12.2026).

### R-13.148 StringView

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-13.148/a | `new StringView(text)` erzeugt eine Sicht auf den String. Sie behält ihren Inhalt, auch wenn die Variable neu belegt wird oder endet; das gilt auch für jede Sicht, die aus ihr entsteht. | Laufzeit |
| R-13.148/b | `length()`, `charAt(i)`, `indexOf(part)` und `slice(start, end)` zählen Unicode-Skalarwerte vom Anfang der Sicht an; das Ende eines Bereichs ist exklusiv. `indexOf` liefert ohne Vorkommen `null` und für den leeren Text 0. | Laufzeit |
| R-13.148/c | `charAt` mit einem Index außerhalb von 0 bis vor `length()` und `slice` mit einem Bereich, der vor 0 beginnt oder hinter `length()` endet, sind ein `IndexError`, auch wenn der Quelltext dort Zeichen hat. | Laufzeit |
| R-13.148/d | `slice(start, end)` mit `start` größer als `end` ist ein `IndexError`. (F-83, offen) | Laufzeit |
| R-13.148/e | `slice`, `trim()`, `trimEnd()` und `split(sep)` liefern wieder Sichten, mit denselben Methoden und mit Stellen, die in jeder bei 0 beginnen. | Laufzeit |
| R-13.148/f | Diese Sichten benutzen den Speicher des Quelltexts und kopieren ihn nicht. | keine: Gemeinsamer Speicher ist im Programm nicht beobachtbar |
| R-13.148/g | `trim()` und `trimEnd()` lassen denselben Leerraum weg wie `trim()` bei `string` (R-13.13), `trimEnd()` nur am Ende. | Laufzeit |
| R-13.148/h | `split(sep)` an einer Sicht behält leere Teile, am Rand und zwischen zwei Trennern; ohne Treffer, auch an der leeren Sicht, ist das Ergebnis ein Teil. | Laufzeit |
| R-13.148/i | Der leere Trenner trifft bei `split` vor jedem Zeichen und am Ende: `"äb".split("")` ergibt `["", "ä", "b", ""]`, `"".split("")` ergibt `["", ""]`. Das gilt an `StringView` und an `string`. | Laufzeit |
| R-13.148/j | `startsWith` und `endsWith` prüfen nur den Ausschnitt: Zeichen des Quelltexts davor und dahinter zählen nicht. Der leere Text ist immer Anfang und Ende. | Laufzeit |
| R-13.148/k | `toString()` liefert den Inhalt der Sicht als eigenen String, der die Sicht überlebt. | Laufzeit |
| R-13.148/l | `splitOnce(sep)` liefert die Sichten vor und nach dem ersten Treffer als Paar; weitere Trenner bleiben im rechten Teil. | Laufzeit |
| R-13.148/m | Ohne Treffer ist das Ergebnis von `splitOnce` `null`. Ein Treffer am Ende ergibt eine leere rechte, ein Treffer am Anfang eine leere linke Sicht. | Laufzeit |
| R-13.148/n | Mit dem leeren Trenner trifft `splitOnce` am Anfang: Links steht die leere Sicht, rechts der ganze Text, auch an der leeren Sicht. | Laufzeit |
| R-13.148/o | Die Argumente `part` und `sep` und die von `startsWith` und `endsWith` haben den Typ `string`; die Ergebnisse sind `i64`, `char`, `i64?`, `StringView`, `StringView[]`, `bool`, `string` und `(StringView, StringView)?`. Jede Methode ist `nodiscard`. (F-90, offen) | abgelehnt, Laufzeit |

### R-16.7 Übertragbare Typen (Mixin-Typen, `Map` und `Set`)

| Aussage | Inhalt | Pflichten |
|---|---|---|
| R-16.7/a | Ein Mixin-Typ ist übertragbar, wenn jede Klasse im Programm, die das Mixin importiert, übertragbar ist: Ein `own`-Wert vom Mixin-Typ geht mit `spawnWith` und durch einen Kanal in einen anderen Thread. | Laufzeit |
| R-16.7/b | Hat eine importierende Klasse ein Feld vom Mixin-Typ selbst (`own ByteReader inner`), gilt der größte Fixpunkt: Das Feld macht weder die Klasse noch den Mixin-Typ unübertragbar (F-19). | Laufzeit |
| R-16.7/c | Eine importierende Klasse, auch eine, die das Mixin über ein anderes importiert, mit einem Feld mit einem nicht übertragbaren Typ (`weak`, `shared` vor einem nicht kopierbaren Typ) macht den Mixin-Typ im ganzen Programm nicht übertragbar; die Meldung (R-7.26) nennt die Klasse. | abgelehnt |
| R-16.7/d | Ein Typparameter mit der Schranke `M & Transferable` ist übertragbar, auch wenn der Mixin-Typ `M` es im Programm nicht ist. | angenommen |
| R-16.7/e | `Map<K, V>` und `Set<T>` sind genau dann übertragbar, wenn ihre Typargumente es sind, auch als Feld einer Klasse. `SortedMap`, `SortedSet` und `StringBuilder` sind Klassen wie andere. | angenommen, abgelehnt |
| R-16.7/f | Eine Unterklasse zählt mit den Typargumenten, unter denen ihr Basistyp der geprüfte Typ ist, eine importierende Klasse ebenso mit denen ihres Mixins; kann er es nicht sein, zählt sie nicht. `Base<shared i32>` und `Base<i32>` sind dabei verschiedene Typen (R-4.43). | angenommen, abgelehnt |
| R-16.7/g | Ein Typ-Parameter der Klasse, den der geprüfte Typ nicht festlegt, gilt wie im Rumpf: ohne `Transferable` als nicht übertragbar, auch wenn eine Methode ihn mit `where` einschränkt oder eine Schranke eines anderen Typ-Parameters ihn nennt (`U : Of<V>`). | abgelehnt |
| R-16.7/h | `shared` vor einem kopierbaren Typ ändert nichts, auch nach dem Einsetzen von Typargumenten (`shared T` mit `T = i32`); vor jedem anderen Typ macht es ihn nicht übertragbar (F-49). | angenommen, abgelehnt, Laufzeit |
| R-16.7/i | `U?` ist mit `U = X` und mit `U = X?` der Typ `X?` (R-6.20): Die Klasse zählt mit beiden Belegungen. | angenommen, abgelehnt, Laufzeit |
| R-16.7/j | Eine Belegung, die eine Schranke nicht erfüllt, zählt nicht; nur `Transferable` schließt nichts aus, auch nicht, was daraus folgt: Mit `T : Transferable` ist `Base<T>` auch ein `Child<U : Need> : Base<shared U>` (F-55, F-56). | angenommen, abgelehnt, Laufzeit |
| R-16.7/k | Typargumente zählen in jeder Tiefe. Nur wenn sie in den eigenen Feldern oder Unterklassen einer Klasse ohne Ende wachsen, genügt der obere Teil des Typs; der Rest muss mit allen seinen Teilen übertragbar sein, auch wenn kein Feld ihn benutzt. Bleibt die Antwort damit offen, gilt der Typ als nicht übertragbar. | angenommen, abgelehnt |
| R-16.7/l | In generischem Code zählt eine Klasse mit jedem dort erlaubten Typargument. Was über `T` bekannt ist, gilt auch für die Teile des Typs, für den `T` steht (`U` in `U?`), nicht für Typargumente einer Klasse (`U` in `List<U>`). | angenommen, abgelehnt |
| R-16.7/m | Eine Klasse oder ein Enum, das sich selbst enthält, auch über andere Klassen, ist übertragbar, solange nichts anderes dagegen spricht (größter Fixpunkt). | angenommen |
| R-16.7/n | Zählt eine Klasse, gelten ihre Schranken auch für die Typen ihrer Felder: Steht in `Child<U : Need>` ein Feld `Plain<U>`, zählt dafür keine Unterklasse von `Plain<i32>`, wenn `i32` die Schranke nicht erfüllt. | angenommen |
| R-16.7/o | Legt der geprüfte Typ einen Typ-Parameter einer Klasse fest, zählt für ihn nur, was dort steht, nicht seine eigene Schranke `Transferable` und nicht die Reihenfolge der Typargumente: Mit `Child<U : Transferable> : Base<U?>` ist `Base<T>` nur mit `T : Transferable` übertragbar. Legt umgekehrt der Kopf fest, wofür `T` steht, zählt dieser Typ (F-56). | angenommen, abgelehnt |
| R-16.10/a | Eine generische Ausnahmeklasse wird an ihrer Definition geprüft wie generischer Code: Ein Feld vom Typ `T?` verlangt `T : Transferable`, gleich mit welchen Typargumenten das Programm sie benutzt. | angenommen, abgelehnt |

Entscheidung: §24i (F-19, 20.12.2026); R-16.7/e: §24m; R-16.7/f bis /h: §24y; R-16.7/i bis /l: §24z; R-16.7/m, /n und R-16.10/a: §24aa; R-16.7/o und der Zusatz in /j: §24ab.

## 2. Entscheidungstabellen

### 2.1 Orte und Schreibrechte

Die Kombinationstests (`cres-compiler/combos.py`) erzeugen aus fünf Dimensionen kleine Fälle; jeder Fall ist eine Klasse mit einer statischen Methode `run()`. Die Kennung eines Falls ist `Wurzel/Zugriff/Operation/Element/Wirkung`. Die Werte der Dimension Zugriff sind die Schritte eines Zugriffspfads (Kapitel 5, Abschnitt 3.1; seit M59 alle Schritte und die Auswahl).

| Dimension | Wert | Bedeutung |
|---|---|---|
| Wurzel | `local` | eigene lokale Variable `T t` |
| Wurzel | `const_local` | lokale `const`-Variable |
| Wurzel | `static_const` | statische Konstante `CN::SC` |
| Wurzel | `param_ro` | Parameter ohne `mut` (`T x`) |
| Wurzel | `param_mut` | `mut`-Parameter (`mut T x`) |
| Wurzel | `ref_bind` | `ref`-Bindung `ref T x = t;` |
| Wurzel | `refmut_bind` | `ref mut`-Bindung `ref mut T x = mut t;` |
| Wurzel | `loop_ro` | Schleifenvariable ohne `mut` (`for (T x : v)`) |
| Wurzel | `loop_mut` | Schleifenvariable mit `mut` (`for (mut T x : mut v)`) |
| Wurzel | `field_this_ro` | Feld `this.t` in einer Methode ohne `mut` |
| Wurzel | `field_this_mut` | Feld `this.t` in einer `mut`-Methode |
| Wurzel | `field_obj` | Feld `h.t` eines eigenen Objekts |
| Wurzel | `field_ref_obj` | Feld `g.t` über einen lesenden Borrow `ref CN g = h;` |
| Wurzel | `vec_elem` | Element `v[0]` eines eigenen Vektors |
| Wurzel | `map_at` | Wert einer `Map` über `m.at(1)` |
| Wurzel | `call_ref` | Ergebnis `ref T` eines Aufrufs (`h.view()`) |
| Wurzel | `call_refmut` | Ergebnis `ref mut T` eines Aufrufs (`h.at()`) |
| Wurzel | `call_value` | Wertergebnis eines Aufrufs (`h.get()`) |
| Wurzel | `literal` | Tupelliteral |
| Wurzel | `shared_field` | Feld `s.t` eines `shared`-Objekts |
| Zugriff | `self` | die Wurzel selbst ist der Ort (`R`) |
| Zugriff | `elem` | Tupelelement `R.0` |
| Zugriff | `paren` | geklammert `(R).0` |
| Zugriff | `nested` | geschachtelt `R.0.0` |
| Zugriff | `field` | Feld eines Objekts im Element `R.0.v` |
| Zugriff | `safe` | Tupelelement über `?.` (`R?.0`, `R` nullbar; M59) |
| Zugriff | `safefield` | Feld über `?.` (`R?.v`, `R` ein nullbares Objekt; M59) |
| Zugriff | `safeindex` | Element eines Vektors hinter `?.` (`R?.0[0]`, `R` nullbar; F-34) |
| Zugriff | `as` | Feld hinter `as` (`(R as X)?.v`; M59) |
| Zugriff | `index` | Element `R[0]` eines Vektors (M59) |
| Zugriff | `range` | Element eines Bereichs `R[0..2][0]` (M59) |
| Zugriff | `choice` | Tupelelement einer Auswahl `(c ? R : R).0` (M59) |
| Zugriff | `shared` | Feld eines `shared`-Objekts im Element `R.0.v` (M59) |
| Operation | `read` | lesen |
| Operation | `assign` | `P = e;` |
| Operation | `compound` | `P += e;` |
| Operation | `incdec` | `P++;` |
| Operation | `mut_arg` | `mut`-Argument `inc(mut P)` |
| Operation | `ref_bind` | `ref E b = P;` |
| Operation | `refmut_bind` | `ref mut E b = mut P;` und Schreiben über `b` |
| Operation | `mut_method` | Aufruf einer `mut`-Methode `P.bump()` |
| Operation | `tuple_target` | Tupelziel `(P, w) = (e, f);` |
| Operation | `replace` | `replace(mut P, e)` |
| Operation | `take` | `take(mut P)` |
| Operation | `move` | Verschieben `Box o = P;` (hinter `?.` und `as`: `Box? o = P;`) |
| Operation | `bind_write` | `ref E b = P;`, danach wird die Wurzel neu belegt (M59) |
| Operation | `loop` | Quelle einer Schleife `for (i64 x : P)` (M59) |
| Operation | `loop_mut` | Quelle einer Schleife mit `mut` (`for (mut i64 x : mut P)`; M59) |
| Operation | `range_bind` | Quelle eines gebundenen Bereichs `Slice<i64> s = P[0..1];` (M59) |
| Operation | `range_mut` | Bereich als `mut`-Argument `incAll(mut P[0..2])` (M59) |
| Element | `i64` | Grundtyp `i64` |
| Element | `f64` | Grundtyp `f64` |
| Element | `string` | `string` |
| Element | `obj` | eigenes Objekt `Box` |
| Element | `nobj` | nullbares Objekt `Box?` |
| Element | `vec` | Vektor `i64[]` (Quelle einer Schleife oder eines Bereichs; M59) |
| Element | `ni64` | nullbarer Grundtyp `i64?` (kopierbar; mit den sechs folgenden nur das Schreibrecht des ganzen Werts, 24.12.2026) |
| Element | `enum` | Enum ohne Daten `Color` (kopierbar) |
| Element | `sbox` | Verweis `shared Box` (kopierbar) |
| Element | `pair` | Tupel `(i64, string)` (kopierbar) |
| Element | `func` | Funktionswert `Func<i64>` |
| Element | `data` | Enum mit Daten `Blob` |
| Element | `btup` | Tupel mit eigenem Teil `(Box, i64)` |
| Wirkung | `none` | keine |
| Wirkung | `index` | Index mit Wirkung `v[k++]` |
| Wirkung | `rhs_same` | rechte Seite ändert denselben Ort (`P = P++ + 1;`, `P += P++;`) |
| Wirkung | `rhs_sibling` | rechte Seite ändert einen Nachbarort (`P = S++;`, `P += S++;`) |

Von Hand geprüfte Kerntabelle (Element `i64`, keine weiteren Borrow-Konflikte). ✓ heißt angenommen, ✗ abgelehnt mit der genannten Regel (und den Aussagen in Klammern). Hinter jeder Zelle steht der Fall, der sie prüft.

| Ort | Lesen | Zuweisung | `mut`-Argument | `ref mut`-Bindung |
|---|---|---|---|---|
| eigene Variable `t.0` | ✓ `local/elem/read/i64/none` | ✓ `local/elem/assign/i64/none` | ✓ `local/elem/mut_arg/i64/none` | ✓ `local/elem/refmut_bind/i64/none` |
| `const`-Variable `t.0` | ✓ `const_local/elem/read/i64/none` | ✗ R-8.18 (R-8.18/a, R-4.49/j) `const_local/elem/assign/i64/none` | ✗ R-8.18 (R-4.49/j, R-4.49/i) `const_local/elem/mut_arg/i64/none` | ✗ R-8.18 (R-4.49/j, R-4.49/i) `const_local/elem/refmut_bind/i64/none` |
| lesender Borrow `r.0` (`ref`-Bindung) | ✓ `ref_bind/elem/read/i64/none` | ✗ R-8.19 (R-8.19/h, R-8.19/ab, R-4.49/i) `ref_bind/elem/assign/i64/none` | ✗ R-8.19 (R-8.19/ab, R-5.9/b) `ref_bind/elem/mut_arg/i64/none` | ✗ R-5.17 (R-8.19/ab, R-5.17/b) `ref_bind/elem/refmut_bind/i64/none` |
| schreibender Borrow `r.0` (`ref mut`-Bindung) | ✓ `refmut_bind/elem/read/i64/none` | ✓ `refmut_bind/elem/assign/i64/none` | ✓ `refmut_bind/elem/mut_arg/i64/none` | ✓ `refmut_bind/elem/refmut_bind/i64/none` |
| lesender Aufruf `get().0` (Ergebnis `ref T`) | ✓ `call_ref/elem/read/i64/none` | ✗ R-5.24 (R-5.24/d, R-5.24/e) `call_ref/elem/assign/i64/none` | ✗ R-5.24 (R-5.24/d, R-5.24/e) `call_ref/elem/mut_arg/i64/none` | ✗ R-5.24 (R-5.24/d, R-5.24/e) `call_ref/elem/refmut_bind/i64/none` |
| veränderbarer Aufruf `m.at(k).0` (`Map.at`, Ergebnis `ref mut T`) | ✓ `map_at/elem/read/i64/none` | ✓ `map_at/elem/assign/i64/none` | ✓ `map_at/elem/mut_arg/i64/none` | ✓ `map_at/elem/refmut_bind/i64/none` |
| Literal `(1, 2).0` | ✓ `literal/elem/read/i64/none` | ✗ R-8.19 (R-8.19/v, R-4.49/w) `literal/elem/assign/i64/none` | ✗ R-8.19 (R-8.19/u, R-4.49/w) `literal/elem/mut_arg/i64/none` | ✗ R-5.24 (R-5.24/m) `literal/elem/refmut_bind/i64/none` |

Die vollständige Tabelle aller zulässigen Fälle mit dem Urteil des Modells schreibt `python -X utf8 cres-compiler/combos.py --table DATEI`.

### 2.2 Werte für einen anderen Thread

`combos.py --transfer` (M68) prüft R-16.7 bis R-16.10. Ein Fall ist ein geprüfter Typ `Base<…>`, eine Klasse `Kid` darunter und eine Stelle, an der ein Wert in einen anderen Thread geht. Die Kennung ist `Beziehung/Kopf/Schranke/Feld/Argument/Passung/Verwendung`; verglichen werden Urteil, Regel und die Klasse, die die Meldung nennt.

| Dimension | Wert | Bedeutung |
|---|---|---|
| Beziehung | `sub` | `Kid` ist eine Unterklasse von `Base` |
| Beziehung | `sub2` | `Kid` ist eine Unterklasse von `Mid`, und `Mid<W>` eine von `Base<W>` |
| Beziehung | `imp` | `Kid` importiert das Mixin `Base` |
| Beziehung | `self` | wie `imp`, dazu ein Feld `own Base<…>? inner` (F-19) |
| Kopf | `u`, `nullable`, `vector`, `list`, `pair`, `shared` | `Base<U>`, `Base<U?>`, `Base<U[]>`, `Base<List<U>>`, `Base<(U, V)>`, `Base<shared U>` |
| Kopf | `twice` | `Base<U, U>`: ein Typ-Parameter an zwei Stellen |
| Kopf | `fixed`, `other` | `Base<X>` mit dem Typ des Arguments, `Base<Y>` mit einem anderen |
| Kopf | `none` | `Base` hat keinen Typ-Parameter |
| Schranke | `none`, `transferable`, `copyable`, `new` | keine, `Transferable`, `Copyable`, `new()` an `U` |
| Schranke | `need`, `comparable` | ein Mixin, das nur eine Klasse importiert; `Comparable<U>` |
| Schranke | `of` | `Of<V>`: nennt den zweiten Typ-Parameter |
| Feld | `none`, `shared`, `weak`, `value`, `sharedu` | keines, `shared Box?`, `weak Box?`, `U?`, `shared U?` |
| Feld | `both` | `shared Box?`, und auch `Base` selbst hat ein solches Feld; die Meldung nennt dann keine Klasse |
| Feld | `inner` | `W<U>?`; nur die Unterklasse von `W<i32?>` hat ein Feld `shared Box?` |
| Feld | `grow`, `growbase` | `Node<U>?` und `Base<…>?`, deren Typargumente ohne Ende wachsen |
| Argument | `i32`, `i32n`, `yes`, `arg`, `self` | `i32`, `i32?`, eine Klasse mit und eine ohne die Schranke, eine Klasse mit einem Feld vom geprüften Typ |
| Argument | `deep` | `i32` mit neunmal `[]` |
| Argument | `t`, `tt` | der Typ-Parameter `T` der prüfenden Klasse, ohne und mit `Transferable` |
| Passung | `same`, `plain` | der Kopf mit dem Argument für `U`; `Base<…>` mit dem Argument selbst |
| Verwendung | `inside` | in einem Vektor aus Arrays aus `X?` (`X?[3][]`) als Typargument für `T : Transferable`: R-7.26, und die Meldung nennt die Klasse trotzdem |
| Verwendung | `bound`, `with`, `channel` | Typargument für `T : Transferable`, Eingabe von `spawnWith`, Element eines Kanals: R-7.26 |
| Verwendung | `spawn` | erfasst in `Thread::spawn`: R-16.9 |
| Verwendung | `exception` | Feld einer Ausnahmeklasse: R-16.10 |

Das Modell setzt für jeden offenen Typ-Parameter geschlossene Typen ein, statt wie die Prüfer mit offenen zu rechnen; seine Urteile ergeben sich so aus der Bestimmung in R-16.7 und nicht aus dem Verfahren der Prüfer. 120 über alle Werte verteilte Fälle hat vor dem ersten Lauf ein Leser beurteilt, der nur die Kapitel 4, 6, 7 und 16 und diesen Katalog kannte (`fr-model/transfer/crosscheck.txt`): 113 Urteile stimmen überein, sechs betreffen den Rest endlos wachsender Typen (R-16.7/k, danach präzisiert), eines die Frage F-56. Seit ihrer Entscheidung (§24ab) wird der geprüfte Typ mit einer Schranke `T : Transferable` auch dann abgelehnt, wenn eine Klasse nur mit einem nicht übertragbaren `T` zählt. Zufällige Programme gegen dasselbe Modell vergleicht `fr-model/transfer/compare.py`.

### 2.3 Auflösung und Ableitung

`combos.py --calls` (M69) prüft R-4.44, R-7.17, R-7.28 und R-10.18. Ein Fall ist ein Aufruf mit seinen Argumenten und den Varianten, die er meinen kann. Die Kennung ist `Aufruf/Argumente/Varianten`: `static/i8,lit/T.T+i64.i64` ist `f(b, 1)` mit `f<T>(T, T)` und `f(i64, i64)`. Verglichen werden Urteil, gewählte Variante, `T` und die Art des Fehlers, die beiden Reihenfolgen der Varianten und die der Argumente, und in den Laufzeiten, was in der Methode ankommt.

| Dimension | Wert | Bedeutung |
|---|---|---|
| Aufruf | `static`, `method`, `ctor`, `base` | statische Methode, Instanzmethode, Konstruktor mit `new` und mit `base(…)` |
| Aufruf | `mixin`, `asmixin` | Methode mit Rumpf aus einem Mixin, über die Klasse und über den Mixin-Typ gerufen |
| Aufruf | `inherited`, `imported`, `hidden` | die erste Variante ist geerbt, importiert oder von außen nicht sichtbar |
| Aufruf | `above` | die erste Variante ist eine statische Methode der Basisklasse, die übrigen stehen in der Unterklasse |
| Aufruf | `where`, `holds` | die erste Variante hat eine `where`-Klausel, die der Empfänger nicht erfüllt oder erfüllt |
| Aufruf | `body`, `bound`, `given` | `T` gehört zur Klasse: Aufruf im Rumpf von `K<T>` und `K<T : Comparable<T>>`, auch von Methoden mit einem eigenen `U`; Aufruf über `K<i64>` |
| Argument | 67 Werte | Variablen, Zahlliterale, `null`, `[]`, Array- und Tupel-Literale, Auswahlen, Lambdas, Klassen mit einem oder zwei Mixins |
| Argument | 20 Werte mit `p-`, `l-`, `f-` | Tupel- und Array-Literale und Lambdas mit `null` oder einem zweiten Typ in einem ihrer Teile |
| Argument | 19 Werte mit `h-` | was ein Argument abgeben kann: eigene, geliehene, neue, geteilte und schwache Objekte, `mut`, Auswahlen, Lambdas |
| Parametertyp | 70 Werte | Grundtypen, Klassen, Mixins, nullbare Typen, Vektoren, Slices, Tupel, Funktionstypen und dieselben mit `T`, auch mit mehreren `T` ineinander und mit `U` neben dem `T` der Klasse; `Tneed`, `Tcmp` und `Tnew` haben eine Schranke |
| Markierung | `mut:`, `own:`, `shared:`, `weak:` | vor dem Parametertyp |

Vollständig sind ein Argument gegen eine und gegen zwei Varianten, mit und ohne Markierungen, zwei Argumente an einer generischen Variante, die Literale mit mehreren Teilen an Parametertypen mit mehreren `T` und die Fälle mit dem `T` der Klasse. Drei Varianten, zwei Argumente mit mehreren Varianten und die übrigen Aufrufe sind Stichproben mit festem Startwert. Das Modell (`fr-model/calls/model.py`) rechnet mit Termen und kennt keinen Prüfer. 150 verteilte Fälle hat vor dem Vergleich ein Leser beurteilt, der nur die Kapitel 4 bis 8, 10 und 13 kannte (`fr-model/calls/crosscheck.txt`): Alle Urteile und Ziele stimmen überein, in fünf Fällen heißt nur der Grund anders. Seine Fragen stehen als F-57 bis F-69 in Abschnitt 4; die Entscheidungen vom 1.1.2027 ändern keinen dieser 150 Fälle. Nach den Entscheidungen hat ein zweiter Leser 120 weitere Fälle nur aus dem neuen Text beurteilt, 70 davon mit geänderter Antwort: Auch hier stimmen alle Urteile und Ziele überein, in sieben Fällen nennt er einen anderen Grund.

## 3. Invarianten

| Invariante | Inhalt | Prüfungen |
|---|---|---|
| INV-1 | Ein lesender Borrow erzeugt kein Schreibrecht: Unter einem Parameter ohne `mut`, einer `ref`-Bindung, einer Schleifenvariable ohne `mut`, `this` in einer Methode ohne `mut` und einem Ergebnis `ref T` ist kein Ort schreibbar, auch nicht über Elemente, Felder und `shared`-Verweise auf dem Pfad (in den Kombinationen seit M59 der Zugriff `shared`); schreibbar ist erst eine Kopie eines solchen Verweises (V-8). Gestützt durch R-5.13/b, R-5.13/c, R-5.24/d, R-5.24/t, R-4.49/e, R-4.49/i, R-8.19/l, R-8.19/y, R-8.19/ab. | `combos.py`, `fr-model/places/test_model.py`, `crescc test`, `cresc test` |
| INV-2 | Ein Zugriff (Tupelelement, Feld) erweitert die Rechte seines Ursprungs nicht: Was über `R.0`, `R.0.0` oder `R.0.v` erlaubt ist, verlangt ein Schreibrecht an `R` oder ein Objekt in einem Zwischenwert. Gestützt durch R-4.49/e, R-4.49/k, R-8.18/e und R-8.19/w (seit der Entscheidung zu F-1). | `combos.py`, `fr-model/places/test_model.py` |
| INV-3 | Ein Zwischenwert (Literal, Aufruf mit Wertergebnis) und seine Elemente sind kein schreibbarer Ort: kein Ziel, kein `mut`-Argument, keine Bindung; nur ein Objekt darin ist ein Ort. Gestützt durch R-8.19/u, R-8.19/v, R-8.19/w, R-4.49/w, R-5.24/l, R-5.24/m. | `combos.py`, `fr-model/places/test_model.py`, `crescc test`, `cresc test` |
| INV-4 | Ein unzulässiges Schreiben wird beim Übersetzen abgelehnt, mit einem Fehler in der Zeile der Operation; zur Laufzeit wird nur über `shared`-Wurzeln geprüft (V-1, Satz 5.3). Gestützt durch R-8.1 und die Sätze 5.1 bis 5.3. | `combos.py`, `fuzz_mut.py`, `crescc test`, `cresc test` |
| INV-5 | Ein gültiges Programm verursacht keinen inneren Fehler des Compilers; jedes Programm endet mit einem Urteil nach R-8.1. Nicht ausdrücklich festgelegt; folgt aus R-8.1 (Verstöße sind Fehler, ein Programm ohne Fehler wird übersetzt) und R-12.6. | `fuzz_lang.py`, `fuzz_mut.py`, `combos.py` |
| INV-6 | Gruppierende Klammern ändern die Bedeutung nicht (V-14.6, R-5.24/e): `(R).0` hat dasselbe Urteil und dieselbe Ausgabe wie `R.0`. Ausnahmen nach V-14.6: Klammern um den Aufgerufenen eines Aufrufs, um eine Kette mit `?.` und um ein Zahlliteral nach einem Minus. | `variants.py parens`, `combos.py`, `fr-model/places/test_model.py` |
| INV-7 | Die drei Laufzeiten (`cresc run`, `cresi`, natives Programm) verhalten sich in beiden Modi gleich, bis auf die Unterschiede von R-12.5. Gestützt durch R-14.7, R-12.2 bis R-12.5. | `combos.py`, `compare_c.py`, `crescc test`, `cresc test` |
| INV-8 | Verdichtung, Spezialisierung und der Release-Modus erhalten das Verhalten. Die Kapitel kennen Verdichtung und Spezialisierung nicht; gestützt nur mittelbar durch R-12.4 und R-12.5, weil sie nicht zu den erlaubten Unterschieden gehören. | `combos.py`, `compare_c.py`, `crescc test` |
| INV-9 | Ausdrücke mit Wirkung folgen der Reihenfolge von R-8.4 und Kapitel 12: Aufrufe und Indizes des Ziels vor der rechten Seite, sein Ort danach, Verbundzuweisung mit dem alten Wert, Tupelziel nach der rechten Seite, jeder Teilausdruck genau einmal. Gestützt durch R-8.2/a, R-8.4/a bis /c, R-8.4/m, R-8.8/c, R-8.20/a und R-12.6. | `combos.py`, `fr-model/places/test_model.py`, `crescc test`, `cresc test` |
| INV-10 | Jeder angenommene Aufruf hat genau ein Ziel. Gestützt durch R-7.17/g, R-7.17/i. `crescc` prüft es nach jeder fehlerfreien Prüfung und bricht sonst mit einem inneren Fehler ab (R-1.5). | `combos.py`, `crescc test` |

## 4. Fragen an die Spezifikation

F-1 bis F-13 sind am 17.12.2026 entschieden (Entwurfsentscheidungen §24f), F-14 und F-15 am 18.12.2026 (§24g); die Kapitel sind angepasst. F-16 am 20.12.2026 (§24h), F-17 bis F-19 am 20.12.2026 (§24i), F-20 und F-21 am 21.12.2026 (§24j). F-22 bis F-24 sind am 22.12.2026 entschieden (§24k), F-25 bis F-27 am 24.12.2026 (§24o). F-28 bis F-32 sind am 24.12.2026 entschieden (§24n); die Umsetzung steht aus (M65). F-33 und F-34 sind am 27.12.2026 entschieden (§24p, §24q). F-35 ist am 28.12.2026 entschieden (§24r), F-36 bis F-42 (§24t), F-43 und F-44 (§24u) am selben Tag, F-45 (§24v), F-46 (§24w) und F-47 (§24x) am 29.12.2026. F-48 bis F-54 (§24y) und F-55 (§24z) sind am 30.12.2026 entschieden, F-56 am 31.12.2026 (§24ab). F-57 bis F-70 sind am 1.1.2027 entschieden (§24ad). F-71 bis F-75 sind am selben Tag entschieden (§24ae). F-112, F-113, F-115 und F-116 (§24ag), F-114 (§24af) und F-117 (§24ah) sind am selben Tag entschieden. F-76 bis F-111 (M70) sowie F-118 und F-119 (M69) sind offen.

| Frage | Fall/Aussage | Klasse | Frage | Vorschlag | Entscheidung |
|---|---|---|---|---|---|
| F-1 | R-4.49/k gegen R-8.18/b, R-8.18/c; Fälle `const_local/field/*` mit schreibender Operation und `const_local/{elem,paren,nested}/{mut_method,mut_arg,refmut_bind}/{obj,nobj}` (Modell: offen) | widersprüchlich festgelegt | R-8.18 sagt, `const` gelte tief, über die Variable würden keine Felder gesetzt und keine `mut`-Methoden aufgerufen. R-4.49 sagt, die Felder eines Objekts in einem Element einer `const`-Variable „bleiben schreibbar wie die eines Objekts in der Variable selbst“, §24e „so schreibbar wie“. Die Felder eines Objekts in der Variable selbst sind nach R-8.18/c gerade nicht schreibbar. Ist `t.0.v = 7;` (und `t.0.bump()`, `inc(mut t.0)` mit Objekt) bei `const (HI, i64) t` erlaubt? | R-4.49 an R-8.18 angleichen: „Die Felder eines Objekts in einem Element einer `const`-Variable sind so wenig schreibbar wie die eines Objekts in der Variable selbst (R-8.18: `const` gilt tief).“ Soll es anders sein, muss R-8.18 die Ausnahme selbst nennen. | Übernommen: `const` gilt tief, auch für Felder eines Objekts in einem Element (R-4.49/k, R-8.18/e). Beide Prüfer nahmen dabei auch `t.v = 7;` über ein Feld einer `const`-Variable an; behoben. |
| F-2 | `*/*/refmut_bind/nobj/*` (Modell: Fehler in der Zeile `b = null;`); `*/*/assign/nobj/*` und `take` mit `self` unter `param_mut`, `refmut_bind`, `loop_mut`, `map_at`, `call_refmut` (Modell: Fehler); R-8.19/o, R-8.19/ac, R-5.12/a | nicht festgelegt | R-8.19/o und R-8.19/ac verbieten, das Objekt hinter einem `mut`-Parameter oder einer `ref mut`-Variable „mit Objekttyp“ zu ersetzen; Kapitel 5 begründet es mit den Untertypen (über einen `mut`-Borrow werden nur Felder gesetzt, nie das ganze Objekt ersetzt). Die Kapitel sagen nicht ausdrücklich, dass ein nullbarer Objekttyp `Box?` ein Objekttyp in diesem Sinn ist; das Modell nimmt es an, weil die Begründung genauso gilt. Damit ist `b = null;` nach `ref mut Box? b = mut P;` in jedem Fall ein Fehler, und die Fälle `refmut_bind/nobj` prüfen nur diese Zeile. (Die Hilfsmethode `U::incN` in `combos.py` ersetzt das Objekt seit dem 16.12.2026 nicht mehr.) | In R-8.19 „Objekttyp, auch nullbar (`T?`)“ schreiben. In `combos.py` die Schreibzeile von `refmut_bind` für `nobj` als `if (b != null) { b.n += 100; }` fassen, damit die Fälle wieder den Ort `P` prüfen. | Übernommen: R-8.19/o und R-8.19/ac nennen „auch nullbar“; `combos.py` schreibt über `b` mit `if (b != null) { b.n += 100; }`. |
| F-3 | `map_at`, `call_refmut` mit `incdec` auf `R.0`; `S++` unter einem Aufruf oder Zwischenwert bei `rhs_sibling`; R-8.8/a, R-5.24/h, R-4.49/r, R-8.19/v (Modell: Fehler) | nicht festgelegt | R-8.8 erlaubt als Operand von `++` „ein Element“, und R-4.49/g zählt `t.i++` zu den Schreibformen. R-5.24/h, R-4.49/r und R-8.19/v sprechen aber nur von „Zuweisungszielen“ bzw. „Zielen“. Ist `m.at(1).0++` oder `h.get().1++` ein Fehler? Das Modell behandelt den Operand von `++`/`--` wie ein Zuweisungsziel (R-8.12 nennt beide nebeneinander, R-4.46 behandelt `x++` wie `x += 1`). | In R-8.8 ergänzen: „Für den Operanden gelten dieselben Einschränkungen wie für ein Zuweisungsziel (R-8.19).“ | Übernommen (R-8.8/e). |
| F-4 | `replace`/`take` mit einer Variablen, einem Vektorelement, einem Borrow mit Grundtyp oder einem Ergebnis `ref mut T` als Argument (`replace(mut t, 7)`, `take(mut v[0])`, `replace(mut h.at(), 7)`); R-5.7, V-3, R-8.19/q (Modell: erlaubt, außer das Objekt hinter einem Borrow) | nicht festgelegt | V-3 und R-5.7 nennen nur Felder und seit M54 Tupelelemente. R-8.13 nennt `replace` und `take` eingebaute Funktionen, deren Argument `mut` ist, und R-8.19/q sagt, was ein `mut`-Argument sein darf. Gilt `replace` für jeden Ort, der `mut`-Argument sein darf? | In R-5.7 (bzw. V-3) festhalten: „`replace` und `take` nehmen jeden Ort, der `mut`-Argument sein darf und dessen Wert ersetzt werden darf: Variable, Feld, Element, Tupelelement, einen Borrow oder ein Ergebnis `ref mut T` mit Grundtyp oder `string`; nicht das Objekt hinter einem `mut`-Parameter, einer `ref mut`-Bindung, einer Schleifenvariable mit `mut` oder einem Ergebnis `ref mut T`.“ Stand M55: Beide Prüfer lehnen jetzt ab, das Objekt hinter einem Borrow mit `replace` oder `take` zu ersetzen (R-8.19/o, R-8.19/ac; Tests `n142`–`n146` in Kapitel 5); vorher nahmen sie es an, und das Objekt hatte danach zwei Besitzer. Offen bleibt der Rest der Frage. | Übernommen (V-3, R-5.7/f); seit dem 24.12.2026 für jeden kopierbaren Typ statt nur für Grundtyp und `string`. |
| F-5 | `const_local/self/move/obj/none` (Modell: angenommen) | nicht festgelegt | Darf aus einer `const`-Variable verschoben werden (`const Box t = …; Box o = t;`)? R-8.18 verbietet nur Neuzuweisung, `mut`-Methoden und Feldschreiben; danach wäre das Objekt über `o` veränderbar. | Ausdrücklich erlauben: „Verschieben aus einer `const`-Variable ist erlaubt; der neue Besitzer bestimmt die Veränderbarkeit.“ Oder ausdrücklich verbieten, wenn `const` den Wert für die ganze Lebensdauer schützen soll. | Erlaubt (R-8.18/f). |
| F-6 | `map_at/*/ref_bind/*`, `call_refmut/*/ref_bind/*`; R-5.24/i (Modell: erlaubt) | nicht festgelegt | R-5.24/i: „`ref` und `ref mut` binden ein Ergebnis `ref T` bzw. `ref mut T`“. Darf `ref` ein Ergebnis `ref mut T` lesend binden (`ref i64 b = m.at(1);`)? Das „bzw.“ lässt sich als Zuordnung lesen. | „`ref` bindet ein Ergebnis `ref T` oder `ref mut T`, `ref mut` nur ein Ergebnis `ref mut T`; die Leihe auf den Empfänger hat den Modus der Methode.“ | Übernommen (R-5.24/i). |
| F-7 | R-8.8/c | widersprüchlich festgelegt | Die deutsche Fassung von R-8.8 sagt „Der Operand wird nur einmal ausgewertet“, die englische nicht. Das Modell folgt der deutschen (`v[k++]++` erhöht `k` einmal). | Den Satz in die englische Fassung übernehmen. Stand M55: erledigt, der Satz steht jetzt auch in der englischen Fassung. | Erledigt in M55. |
| F-8 | `static_const/*/ref_bind/*`; R-5.17/e, R-4.51/k (Modell: erlaubt) | nicht festgelegt | §17 sagt, der Initialisierer einer `ref`-Bindung sei „ein Ort (Variable, Feld oder Indexzugriff)“. Ist eine statische Konstante (`ref i64 b = K::SC;`) ein solcher Ort? „Lokale Slices“ nennt sie als Quelle eines Bereichs. | In R-8.16 oder Kapitel 5 Abschnitt 7: „Der Initialisierer von `ref` ist eine Variable, ein Feld, eine statische Konstante, ein Element oder ein bindbares Ergebnis (R-5.24).“ Stand M55: Beide Compiler lehnen ab (kein Ort); das Modell urteilt bis zur Entscheidung „offen“. | Übernommen (R-8.16, R-5.17/j); beide Prüfer angepasst. |
| F-9 | `map_at/elem/assign/*` gegen R-8.4 (`k.all()[0] = e;`); R-5.24/h | festgelegt, aber vermutlich unerwünscht | Unter einem Ergebnis `ref mut T` ist ein Vektorelement Zuweisungsziel (`k.all()[0] = e;` steht in R-8.4 als gültiges Ziel), ein Tupelelement nicht (`m.at(k).0 = e;`), obwohl beide nach R-4.49/b „ein Ort wie ein Feld“ sind und ein Feld darunter Ziel ist (`m.at(k).0.v = e;`). Die Begründung in §24c („ein Ausdruck, der wie ein Wert aussieht, ändert nichts“) trifft beide gleich. | Entweder Tupelelemente unter `ref mut T` als Ziel zulassen wie Felder und Vektorelemente, oder die Ausnahme in R-5.24/h begründen. Das Modell folgt dem Text (Fehler). | Tupelelemente unter `ref mut T` sind Ziele (R-4.49/r, R-5.24/h); beide Prüfer angepasst. |
| F-10 | R-5.24/f, V-8; `a12_shared_field_under_ref_result.cres` | nicht festgelegt | Darf man über ein `shared`-Feld unter einem Ergebnis `ref T` oder unter einer `ref`-Variable schreiben (`s.peek().leaf.bump();`, `r.leaf.bump();`)? V-2 (ein Pfad über `shared` wird zur lokalen Kopie) und V-8 (Objekte hinter einem `shared`-Feld bleiben veränderbar) sprechen dafür; „Lokale Slices“ (eine Kopie des Verweises ist ein eigener Ort) auch. Beide Prüfer lehnen es ab (R-5.10, R-5.13, R-5.9); der Test nimmt den Umweg `shared Leaf x = s.peek().leaf;`. | Entweder in Kapitel 5 Abschnitt „Schreibrecht eines Ergebnisses“ festhalten, dass `κ = ro` auch durch `shared`-Felder gilt, oder V-8 dort ausdrücklich anwenden und beide Prüfer anpassen. | Erste Möglichkeit: Das Lesen gilt auch durch `shared`-Felder (R-5.24/t); der Weg ist die Kopie des Verweises. |
| F-11 | R-5.17/e, R-5.24/j; `ref Item? x = b?.item;` | widersprüchlich festgelegt | R-5.17/e verlangt für eine `ref`-Bindung einen Ort, R-5.24/j sagt, mit `?.` sei der Pfad kein Ort. Beide Prüfer nehmen die lesende Bindung über `?.` trotzdem an (`ref mut` lehnen sie ab, n160). | Entweder die lesende Bindung über `?.` wie bei `as` (R-4.23/j) ausdrücklich erlauben (das Ergebnis ist ein Borrow oder `null`), oder sie in beiden Prüfern ablehnen. | Die lesende Bindung über `?.` ist erlaubt (R-5.17/i). |
| F-12 | R-8.4/u; Nacharbeit B-1 | festgelegt, aber nicht umgesetzt | „Die Objekte auf dem Pfad des Ziels bleiben bis zum Ende der Anweisung am Leben.“ Ersetzt die rechte Seite über einen zweiten Verweis das `shared`-Objekt, durch das das Ziel geht (`k.inner.ns[0] = Util::swap(j);`), geben alle drei Laufzeiten das alte Objekt sofort frei, nicht am Ende der Anweisung. Der Wert geht richtig in das neue (R-8.4/l). | Die Laufzeiten halten die Objekte auf dem Pfad bis zum Ende der Anweisung (Nacharbeit B-1), oder die Aussage wird auf „bis die rechte Seite ausgewertet ist“ abgeschwächt. | R-8.4/u bleibt; alle drei Laufzeiten halten die Objekte jetzt bis zum Ende der Anweisung (B-1 umgesetzt). Zurückgenommen mit F-29 (24.12.2026): Das alte Objekt wird frei, sobald sein letzter Verweis verschwindet. |
| F-13 | R-8.27, R-5.3; beim Durchsehen der Mutanten von `consume` | nicht festgelegt | Gelten die Regeln für Besitz und Leihen in unerreichbarem Code? `ref Box r = a; return 1; Box b = r;` meldet in beiden Prüfern nur die Warnung R-8.27; die Flussanalyse prüft unerreichbare Anweisungen nicht auf Besitz, wohl aber auf Typen. R-8.27 sagt nur, dass das Programm übersetzt wird. | Festhalten, dass unerreichbarer Code nur auf Typen geprüft wird (dann ein angenommener Test mit `WARNUNG`), oder dass alle Regeln gelten. | Nur Namen und Typen werden geprüft (R-8.27/b). |
| F-14 | R-5.25, E-Zerlegen, I-1; gefunden beim Beweis von Satz 5.1 in Lean (M56) | widersprüchlich festgelegt | R-5.25 erlaubt das Zerlegen von `y : own C`, wenn `C` und seine Basisklassen keinen Destruktor haben. Hält `y` ein Objekt einer Unterklasse, verliert E-Zerlegen deren Felder, und ihr Destruktor läuft nie; Satz 5.1 (I-1) gilt dann nicht. | Freigabe bis `C`: erst die Destruktoren der Unterklassen, dann deren Felder rückwärts; oder Zerlegen nur ohne Unterklassen von `C`. | Freigabe bis `C` (E-Zerlegen, V-15, Test `l85`; 18.12.2026). |
| F-15 | R-5.22, Kalkül Abschnitt 3.1; gefunden beim Beweis von Satz 5.1 in Lean (M56) | nicht festgelegt | Abschnitt 3.1 setzt eine wohlgeformte Klassentabelle stillschweigend voraus. Welche Bedingungen gehören dazu (Zyklen, unbekannte Basisklassen, geerbte Felder erneut deklariert, unbekannte Klassen in Typen)? | Die Bedingungen ausdrücklich nennen und unter R-5.22 melden. | Wie vorgeschlagen (Kalkül 3.1, Tests `n26` bis `n29`; 18.12.2026). |
| F-16 | R-5.24/m, R-5.17/g, R-5.17/k; Tests `l34` und `n131`; aufgefallen beim Planen von M59 | nicht einheitlich festgelegt | Eine lesende `ref`-Bindung eines Orts unter einem Ergebnis vom Typ `shared T` ist mit `?.` oder `as` auf dem Pfad erlaubt (R-5.17/g, `l34`, `l113`) und ohne sie ein Fehler (R-5.24/m, `n131`), obwohl die Laufzeit in beiden Fällen den letzten `shared`-Verweis bis zum Blockende hält und sperrt. Soll die Bindung ohne `?.` ebenfalls erlaubt sein, oder die mit `?.` ebenfalls verboten? | Beide erlauben (R-5.24/m nennt dann nur andere Zwischenwerte); die Laufzeit tut es schon. Oder beide verbieten, dann ist `l34` abgelehnt. | Beide erlaubt (20.12.2026, §24h): Die lesende Bindung durch einen Wert vom Typ `shared T` ist auch ohne `?.` und `as` erlaubt (R-5.24/m, Tests `l115`, `l116`); `ref mut` bleibt ein Fehler (`n131`). |
| F-17 | M61, `BufferedWriter`, `TextWriter`; V-11, V-13.61; aufgefallen beim Planen von M61 | nicht festgelegt | Was tut der Destruktor eines gepufferten Schreibers mit Bytes, die noch im Puffer sind? Eine Ausnahme im Destruktor beendet das Programm (V-11). | (a) ausschreiben, ein Fehler geht ohne Ausnahme verloren; (b) ausschreiben, ein Fehler beendet das Programm; (c) Programmfehler, wenn außerhalb einer Abwicklung noch Bytes im Puffer sind. | (a) (20.12.2026, §24i): Der Destruktor schreibt aus, ein Fehler geht ohne Ausnahme verloren; `flush()` wirft. |
| F-18 | M61, `ByteWriter.writeBytes`; R-13.65, R-13.75, V-13.61; aufgefallen beim Planen von M61 | nicht festgelegt | `write` auf eine geschlossene Verbindung oder an einen Prozess, der seine Eingabe geschlossen hat, liefert `false` ohne Ausnahme. Soll `writeBytes` aus `ByteWriter`, das `void` liefert, dasselbe still tun oder werfen? | Werfen (`NetException` bzw. `IOException`), weil generischer Code sonst nichts bemerkt; oder still nichts tun wie `write`. | Werfen (20.12.2026, §24i); `write`, `writeText` und `writeLine` liefern weiter `false`. |
| F-19 | R-16.7; M61, `BufferedReader` mit Feld `own ByteReader`; aufgefallen beim Planen von M61 | nicht festgelegt | Ein Mixin-Typ ist übertragbar, wenn jede importierende Klasse es ist; eine Klasse ist übertragbar, wenn ihre Feldtypen es sind. Hat eine importierende Klasse ein Feld vom Typ des Mixins, hängt die Antwort von sich selbst ab. | Größter Fixpunkt: übertragbar, solange keine importierende Klasse aus einem anderen Grund nicht übertragbar ist; oder kleinster: nicht übertragbar. | Größter Fixpunkt (20.12.2026, §24i). |
| F-20 | M62; R-13.76, R-13.128, Abschnitt 33 („Zeitgrenzen im Mixin“); aufgefallen beim Planen von M62 | nicht festgelegt | `readWithin` und `readLineWithin` gibt es nur an TCP; `readInto` wartet ohne Grenze, und mit ihm jede Hülle über einer Verbindung (Puffer, Text, ein entpackender Leser, HTTP). Wie bekommt allgemeiner Code über `ByteReader` eine Zeitgrenze? | (a) eine einstellbare Lesegrenze am Ende (`setReadTimeout` an `TcpStream` und `TcpReader`), nach deren Ablauf jedes Lesen ohne eigene Zeitangabe eine `TimeoutException` wirft, ohne ein Byte zu verlieren; (b) keine neue Grenze, HTTP liest den Körper über eine eigene Klasse mit `readWithin`; (c) ein eigenes Mixin mit `readIntoWithin`, auch für Prozesse und Konsole. | (a) (21.12.2026, §24j); Prozesse und Konsole bleiben ohne Grenze. |
| F-21 | M62; R-13.31, R-13.60, R-13.140, R-13.141; aufgefallen beim Planen von M62 | nicht festgelegt | Text über Strömen ist UTF-8. Welche Zeichensätze lesen und schreiben `TextReader` und `TextWriter` außerdem, und was geschieht mit Bytes und Zeichen, die es im Zeichensatz nicht gibt? | (a) eine feste Menge in Cres-Quelltext (UTF-8, UTF-16 LE und BE, Latin-1, Windows-1252, ASCII), streng mit `EncodingException`; (b) dazu die Codepages des Systems über eingebaute Funktionen; (c) nur UTF-16 und Latin-1. | (a) (21.12.2026, §24j). |
| F-22 | R-4.52, R-5.26; aufgefallen beim Planen von M63 | nicht festgelegt | Was bedeutet `shared` vor einem kopierbaren Tupel oder `T?`: ein eigenes Objekt mit Zähler und Sperre oder nur eine Kopie? | (a) wie heute eine Kopie, nach den Teilen des Tupels; (b) eine Identität für jedes Tupel unter `shared`. | (a) (22.12.2026, §24k): Vor einem kopierbaren Typ ändert `shared` nichts (R-4.52). |
| F-23 | R-4.41; aufgefallen beim Planen von M63 | nicht festgelegt | Was bedeutet `weak` vor einem kopierbaren Typ? `lock()` lieferte dort in allen Laufzeiten `null`. | (a) ein Fehler, wo der Typ ausgeschrieben ist, und eine Kopie über `weak T` in allgemeinem Code; (b) überall eine Kopie; (c) überall ein Fehler. | (a) (22.12.2026, §24k; R-4.41/a bis R-4.41/c). |
| F-24 | R-8.24, R-5.17; aufgefallen bei der Arbeit an M63 | nicht festgelegt | Leiht ein `case`-Zweig, der einen Borrow auf die Daten der Variante bindet, den Gegenstand des `switch`? Beide Prüfer nahmen `switch (s) { case Named(b): s = Shape::Dot; print(b.n); }` an, und `b` zeigte danach auf ein freigegebenes Objekt. | (a) Leihe bis zum Ende des Zweigs, der bindet; (b) Leihe in jedem Zweig; (c) Leihe bis zur letzten Verwendung einer Bindung. | (a) (22.12.2026, §24k; R-8.24/a bis R-8.24/d). |
| F-28 | R-8.24/h; Kapitel 5, „Sperren für Bereiche“ und „Sperren für Pfade durch `shared`-Verweise“; aufgefallen beim Planen von M65 | nicht einheitlich festgelegt | Welche Quelle sperrt eine Auswahl zur Laufzeit? Bei `f((c ? h : k).p, …)` und `f(c ? g.h.p : g.k.p, …)` ist nur das gewählte Objekt gesperrt, bei `f(c ? h.p : k.p, …)`, bei `(c ? v : w)[a..b]` und bei `switch (c ? h.s : k.s)` sind es beide. | (a) überall nur die gewählte, beim Übersetzen bleiben beide geliehen; (b) überall beide. | Entschieden am 24.12.2026: (a) (§24n). Umgesetzt mit M65 (26.12.2026). |
| F-29 | R-8.4/a, R-8.4/k bis R-8.4/m, R-8.4/u, R-8.20; E-Ersetzen in Kapitel 5; aufgefallen beim Planen von M65 | festgelegt, aber vermutlich unerwünscht | Wann wird das Ziel einer Zuweisung bestimmt? R-8.4 prüft es vor der rechten Seite und bestimmt es danach mit denselben Indizes noch einmal; das Kalkül bestimmt es einmal, nach dem Wert. | (a) einmal, nach dem Wert, wobei Aufrufe und Indizes des Ziels weiter vor der rechten Seite laufen, auch bei `op=`, `replace` und `take`; (b) einmal, vor dem Wert, und geschützt, bis er feststeht; (c) zweimal wie bisher. | Entschieden am 24.12.2026: (a) (§24n). Das nimmt R-8.4/k und R-8.4/u (F-12) zurück. Umgesetzt mit M65 (26.12.2026). |
| F-30 | R-8.4/q, R-5.17/m; Kapitel 5, „Sperren für Pfade durch `shared`-Verweise“; aufgefallen beim Planen von M65 | nicht einheitlich festgelegt | Wann wird der Behälter vor `[` bestimmt, und was ist bis dahin geschützt? Ein eigener wird nach einem Index, der etwas aufruft, neu bestimmt, ein geteilter ist solange gesperrt: `p.toks[p.advance()]` läuft mit eigenem `p` und wirft `BorrowError` mit `shared P p`. Die Quelle eines Bereichs ist schon geliehen, während die Grenzen laufen: `f(x.ns[0..x.fresh()])` ist ein Fehler. | (a) einmal, nach dem Index und nach den Grenzen, für eigene und geteilte Objekte gleich; (b) nur nach dem Index, Bereiche wie bisher; (c) vor dem Index, und auch bei eigenen Objekten solange geschützt. | Entschieden am 24.12.2026: (a) (§24n). Umgesetzt mit M65 (26.12.2026). |
| F-31 | R-13.110, R-13.122 gegen R-8.2; aufgefallen beim Planen von M65 | festgelegt, aber vermutlich unerwünscht | In welcher Reihenfolge laufen die Quelle und die Argumente einer Kette? `src().seq().take(limit()).sum()` ruft zuerst `limit`, dann `src`; sonst wird von links nach rechts ausgewertet. `v.seq().take(H::grow(mut v))` ändert deshalb die Quelle, die links davon steht. | (a) zuerst die Quelle, dann die Argumente in Textreihenfolge, die Quelle von `concat` und `zip` an der Stelle ihrer Stufe; (b) wie bisher. | Entschieden am 24.12.2026: (a) (§24n); ein Argument, das eine Quelle links davon ändert, ist dann ein Fehler (R-5.17). Umgesetzt mit M65 (26.12.2026). |
| F-32 | R-13.118, R-13.119; aufgefallen beim Planen von M65 | festgelegt, aber vermutlich unerwünscht | Wann laufen die Argumente hinter einer sammelnden Stufe? Bisher erst nach dem Abschnitt davor: In `v.seq().filter((i64 x) => { n++; return x > 1; }).sorted().take(n)` liest `take` die Zahl der gelesenen Elemente, ohne `sorted` den Stand vor der Kette. | (a) alle Argumente der Kette vor dem ersten Element; (b) je Abschnitt wie bisher. | Entschieden am 24.12.2026: (a) (§24n). Umgesetzt mit M65 (26.12.2026). |
| F-33 | R-5.24/f gegen R-5.24/i und R-8.19/q; Fälle `rs/{get,turn,first,chain}/{direct,paren}/-/{argobj,bindmut,fbindmut}/*` von `combos.py --results` (Modell: offen); aufgefallen beim Erweitern von `combos.py` | nicht festgelegt | Mit `Holder<shared Box> h` ist `h.get()` (Ergebnis `ref T`) ein lesender Borrow auf den Platz des Verweises; das Objekt dahinter ist ein eigener Ort (R-5.24/f), also sind `h.get().bump();` und `h.get().n = 5;` erlaubt. Gilt das auch für `f(mut h.get())` mit einem Parameter `mut Box`, für `ref mut Box b = mut h.get();` und für `ref mut i64 w = mut h.get().n;`? R-8.19/q und R-5.24/i nennen dort nur Ergebnisse `ref mut T`. | (a) Erlauben wie unter einer `shared`-Variable; R-8.19/q und R-5.24/i nennen dann auch ein Ergebnis `ref T` mit `T = shared C`. (b) Verbieten; der Weg ist eine Kopie des Verweises (`shared Box b = h.get();`). Stand 27.12.2026: Beide Prüfer nehmen alle drei Formen an, und jede Laufzeit ändert das Objekt. | Entschieden am 27.12.2026: (a) (§24p). An den Prüfern ändert sich nichts. |
| F-34 | R-6.16; aufgefallen bei der Quelle einer Kette hinter `as` | nicht festgelegt | Gehört ein Index hinter `?.` zum Rest der Kette? R-6.16 nennt als Rest Felder und Aufrufe (`a?.b.c(f())`), von `[` sagt sie nichts. Beide Compiler lehnten `p?.v[i]` mit R-6.2 ab, weil sie `p?.v` davor als ganzen Ausdruck vom Typ `T[]?` lasen; `p?.v.at(i)` an einer eigenen Klasse war erlaubt. | (a) Ja: `p?.v[i]` hat den Typ `T?`, `p?.v[a..b]` den Typ `Slice<T>?`, und bei `null` laufen Index und Grenzen nicht. (b) Nein: `[` beendet die Kette, und der Weg ist eine verengte Variable. | Entschieden am 27.12.2026: (a) (§24q). |
| F-35 | R-5.17/k, R-5.24/m und F-16 gegen R-8.9; aufgefallen beim Beheben der Auswahl mit einem eigenen und einem geteilten Zweig | nicht festgelegt | Eine Auswahl hat den Typ `shared T`, sobald ein Zweig geteilt ist (R-8.9). Ist sie damit ein „Wert vom Typ `shared T`“, unter dem `ref` einen Ort binden darf? Beide Prüfer nahmen `ref string[] r = (c ? a : s).items;` mit eigenem `a` und geteiltem `s` an, ebenso `(c ? new Box() : s).items` und `(n ?? a).items` mit `shared Box? n`. Kommt der Wert aus dem eigenen Zweig, hält ihn kein Verweis, und `r` liest danach ein freigegebenes Objekt. | (a) Ein Fehler wie mit zwei eigenen Zweigen. (b) Erlauben und `a` bis zum Blockende leihen; ein neues Objekt im Zweig bleibt ein Fehler. | Entschieden am 28.12.2026: (a) (§24r). Beide Prüfer sind angepasst (R-5.17/q, Tests `n440` bis `n448`, `l254`). |
| F-36 | R-4.44; Review des Stands 5fdcb7f5 (CRES-016) | widersprüchlich festgelegt | Welchen Typ bekommt `T` in `f<T>(T a, T b)`, wenn nur Zahlliterale es nennen und sie für sich verschiedene Typen hätten? Die Reihenfolge der Argumente spielt nach R-4.44 keine Rolle; trotzdem war `f(2147483648, 1)` erlaubt und `f(1, 2147483648)` ein Fehler. | (a) Den weitesten Typ, und Zahlen in Array-Literalen zählen mit; (b) ein Fehler wie bei zwei Variablen; (c) das erste Literal entscheidet wie in `[1, 2147483648]`. | Entschieden am 28.12.2026: (a) (§24t). |
| F-37 | R-4.44; `l18_overload_resolution.cres`; dasselbe Review (CRES-020) | festgelegt, aber vermutlich unerwünscht | Darf ein Argument für `T` umgewandelt werden, wenn ein anderes `T` als `T[]`, `Box<T>` oder in einem Funktionstyp festlegt (`f(v, n)` mit `f<T>(T[] v, T x)`, `i64[] v` und `i32 n`)? R-4.44 verbot jede Umwandlung zwischen den Argumenten, beide Compiler erlaubten diese. | (a) Ja, so festschreiben; (b) nein, die Typen müssen gleich sein. | Entschieden am 28.12.2026: (a) (§24t). |
| F-38 | R-8.16, R-8.21, R-8.22; dasselbe Review (CRES-022) | nicht festgelegt | Was gilt für eine Deklaration, die allein den Zweig oder den Schleifenrumpf bildet (`if (c) i32 x = 1;`)? Die Regel nannte nur das Ende des umgebenden Blocks. | (a) Zweig und Rumpf gelten als eigener Block (so war es umgesetzt); (b) verbieten. | Entschieden am 28.12.2026: (b) (§24t). |
| F-39 | R-13.115; dasselbe Review (CRES-033) | nicht festgelegt | Darf die Breite einer Formatangabe mit einer Null beginnen (`{n:00}`, `{n:003}`)? | (a) Nein, sie reicht von 1 bis 999; (b) ja, die erste Null ist immer das Auffüllen, danach folgen beliebige Ziffern. | Entschieden am 28.12.2026: (a) (§24t). |
| F-40 | R-11.23, R-11.24; dasselbe Review (CRES-034) | nicht festgelegt | Welche Namen darf eine Bedingung von `#if` enthalten, und wo endet das Wort einer Direktive? Jedes Schlüsselwort galt als nicht gesetztes Symbol (`#if true` war falsch), und `#if_debug` hieß `#if _debug`. | (a) `true` und `false` haben ihren Wert, jedes andere Schlüsselwort ist ein Fehler; (b) jedes Schlüsselwort ist ein Fehler; (c) wie bisher. In (a) und (b) reicht das Wort so weit wie ein Bezeichner. | Entschieden am 28.12.2026: (a) (§24t). |
| F-41 | R-13.13, R-13.98, `Text::isBlank`; dasselbe Review (CRES-035) | nicht festgelegt | Welche Zeichen sind Leerraum für `trim`, `trimStart`, `trimEnd` und `isBlank`? | (a) Die 25, für die `char.isWhitespace()` wahr ist (so war es umgesetzt); (b) die vier aus Kapitel 2. | Entschieden am 28.12.2026: (a) (§24t). |
| F-42 | Kapitel 13, Abschnitt 4; R-1.1; dasselbe Review (CRES-036) | nicht festgelegt | Drei Absätze zu `StringView` trugen keine Regelnummer und waren deshalb nicht verbindlich. Wo sollen sie stehen? | (a) In einer eigenen Regel; (b) in R-13.13. | Entschieden am 28.12.2026: (a) als R-13.148 (§24t). |
| F-43 | R-4.23/d und R-4.23/h gegen R-8.9; aufgefallen beim Beheben der Auswahl mit einem eigenen und einem geteilten Zweig | nicht festgelegt | Eine Auswahl hat den Typ `shared T`, sobald ein Zweig geteilt ist (R-8.9). Gibt `as` sie deshalb weiter? Beide Prüfer nahmen `shared Der? r = (c ? a : s) as Der;` mit eigenem `a` und geteiltem `s` an, ohne `a` zu verschieben. Kommt der Wert aus `a`, zählt ihn kein Verweis, und `r` liest danach ein freigegebenes Objekt. | (a) Ein Fehler wie `shared Der? r = a as Der;`. (b) `a` geht in `r` über; passt der Typ nicht, wird das Objekt freigegeben. | Entschieden am 28.12.2026: (a) (§24u). Beide Prüfer sind angepasst (R-4.23/l, Tests `n450` bis `n462`, `l256`). |
| F-44 | R-8.19 gegen R-8.9; dabei aufgefallen | nicht festgelegt | Ist ein Tupelelement unter einer Auswahl mit einem eigenen und einem geteilten Zweig ein Ziel? Mit zwei eigenen Tupeln ist `(c ? u : v).1 = 7;` ein Fehler, mit zwei geteilten nicht. Mit eigenem `u` und geteiltem `w` nahmen beide Prüfer `(c ? u : w).1 = 7;` an; fiel die Wahl auf `u`, ging die Zuweisung ohne Meldung verloren. | (a) Ein Fehler, sobald ein Zweig eigen ist. (b) Unter einer Auswahl nie ein Ziel. (c) Die Zuweisung trifft das gewählte Tupel, dann auch mit zwei eigenen. | Entschieden am 28.12.2026: (a) (§24u). Beide Prüfer sind angepasst (R-8.19/aj, Tests `n463` bis `n471`, `l257` bis `l259`). |
| F-45 | R-4.41 und V-13 gegen R-8.9; aufgefallen bei den Prüfungen zu F-43 und F-44 | nicht festgelegt | Eine Auswahl hat den Typ `shared T`, sobald ein Zweig geteilt ist (R-8.9). Passt sie deshalb an ein `weak`-Ziel? Beide Prüfer nahmen `weak Box? w = c ? a : s;` mit eigenem `a` und geteiltem `s` an und verschoben `a`. Kam der Wert aus `a`, lieferte `w.lock()` immer `null`, obwohl `w` das Objekt noch hielt. `weak Box? w = a;` ist ein Fehler. | (a) Ein Fehler wie `weak Box? w = a;`. (b) Erlaubt; `w` ist dann sofort tot. | Entschieden am 29.12.2026: (a) (§24v). Beide Prüfer sind angepasst (R-4.41/f, Tests `n472` bis `n485`, `l262`). |
| F-46 | R-5.17, zwei Stellen in Kapitel 5: „Sperren für Bereiche“ gegen „Sperren für Pfade durch `shared`-Verweise“; aufgefallen beim Lauf aller Mutanten | widersprüchlich festgelegt | Sperrt ein Bereich als Argument einer eingebauten Methode, die nichts aufruft, sein Objekt? Nach der einen Stelle sperrt jedes Argument für die Dauer des Aufrufs, nach der anderen sperren solche Methoden nichts. In `cresc`, `cresi` und nativ sperrt `string::join(",", h.k.parts[0..2])` das Objekt, `string::join(",", h.k.parts)` nicht. | (a) Dabei bleibt es, und der Text sagt es. (b) Auch der ganze Vektor sperrt. (c) Auch der Bereich sperrt nicht. | Entschieden am 29.12.2026: (a) (§24w). Kein Programm verhält sich dadurch anders (R-5.17/r, Tests `l221`, `l224`). |
| F-47 | R-14.2; Nachprüfung des Reviews am Stand 4ac003a7 (CRES-044) | nicht festgelegt | Gehört zwischen Nummer und Beschreibung eines Testnamens ein Unterstrich? R-14.2 nannte ihn nicht und zeigte ihn nur im Beispiel; alle Werkzeuge lehnten `l01probe.cres` ab. | (a) Ja, und die Beschreibung ist nicht leer; (b) nein, die Werkzeuge nehmen auch `l01probe.cres` an. | Entschieden am 29.12.2026: (a) (§24x). |
| F-48 | R-7.17 gegen R-4.22; Review am Stand eac5363d (CRES-048) | nicht festgelegt | Welchen Rang hat ein Wert eines primitiven Typs oder ein `string` an einem Parameter vom Typ `Equatable<T>`, `Comparable<T>` oder `Hashable`, und passt ein Zahlliteral? Die Tabelle nannte nur Klassen. | (a) Rang 2, ein Literal zählt mit seinem Standardtyp; (b) ein eigener Rang hinter dem Upcast. | Entschieden am 30.12.2026: (a) (§24y). |
| F-49 | R-16.7 gegen R-4.52; dasselbe Review (CRES-054) | widersprüchlich festgelegt | Macht `shared` vor einem kopierbaren Typ einen Wert unübertragbar? R-4.52 sagt, es ändere nichts, R-16.7 zählte jedes `shared`. Eine Klasse mit einem Feld `shared i32` war gesperrt, eine Variable dieses Typs nicht. | (a) Nein, es zählt der Typ dahinter; (b) ja, überall. | Entschieden am 30.12.2026: (a) (§24y). |
| F-50 | R-13.116 gegen R-13.114; dasselbe Review (CRES-056) | widersprüchlich festgelegt | Wie viele Teile hat ein Element nach `flatMap`? Der Text sagte einen, alle Laufzeiten nahmen die der inneren Kette. | (a) So viele wie die innere Kette; (b) einen, mehrteilige innere Ketten sind ein Fehler. | Entschieden am 30.12.2026: (a) (§24y). |
| F-51 | R-13.111; dasselbe Review (CRES-058) | nicht festgelegt | Was liefert `skip(n)` an einer Kette mit `n` unter 0? | (a) Alle Elemente, wie `Iter::skip`; (b) `ArgumentException`. | Entschieden am 30.12.2026: (a) (§24y). |
| F-52 | R-13.59; dasselbe Review (CRES-059) | nicht festgelegt | Welche Position meldet `Hex::decode` bei ungerader Länge und einem ungültigen Zeichen? | (a) Das erste ungültige Zeichen, das Ende nur ohne ein solches; (b) immer das Ende. | Entschieden am 30.12.2026: (a) (§24y). |
| F-53 | R-13.60, V-13.51; dasselbe Review (CRES-060) | nicht festgelegt | In welcher Einheit zählt die Position einer `EncodingException` bei `Utf16::fromUnits`? | (a) In `ui16`-Einheiten, bei `decode` in Bytes; (b) überall in Bytes. | Entschieden am 30.12.2026: (a) (§24y). |
| F-54 | R-13.138; dasselbe Review (CRES-062) | nicht festgelegt | Geht eine Eingabe, die den leeren Puffer eines `BufferedWriter` genau füllt, am Puffer vorbei? | (a) Nein, sie bleibt bis zum nächsten Ausschreiben darin; (b) ja. | Entschieden am 30.12.2026: (a) (§24y). |
| F-55 | R-16.7 gegen R-7.26 und R-16.8; aufgefallen bei der Gegenprobe zu demselben Review | nicht festgelegt | Eine Unterklasse zählt nicht, wenn ihre Typargumente eine Schranke nicht erfüllen. Gilt das auch für die Schranke `Transferable`? Mit `class Child<U : Transferable> : Base<U>`, die ein Feld mit `shared` hat, und `class Item { Base<Item>? other; }` wäre `Item` dann genau dann übertragbar, wenn es `Item` nicht ist. | (a) Nein, `Transferable` schließt keine Klasse aus; (b) ja, und ein Widerspruch macht den Typ unübertragbar. | Entschieden am 30.12.2026: (a) (§24z). |
| F-56 | R-16.8 und R-16.7 mit F-55; Fall `sub2/other/new/shared/tt/same/channel` und alle Fälle mit dem Argument `tt`, die das Modell damals nur mit der Lesart `any` ablehnte; aufgefallen bei der Gegenlesung zu M68 und im Zufallsvergleich (Startwerte 13697 und 15727 der Art `generic`) | nicht festgelegt | Zählt die Schranke `Transferable`, wenn es um andere Typen geht? *In der prüfenden Methode:* Mit `class Kid : Base<shared Box>`, die ein Feld mit `shared` hat, und `void f<T : Transferable>(Base<T> x)` ist `Base<T>` nur dann nicht übertragbar, wenn `T` für `shared Box` stehen kann. Ein Aufruf mit diesem Typargument ist nach R-7.26 ein Fehler; beide Prüfer lehnen `Base<T>` in `f` trotzdem ab. *An der Klasse darunter:* Mit `class Kid<U : Transferable> : Base<U?>` und einem Feld `U?` lehnen beide `Base<shared Box?>` ab (F-55), nehmen `Base<T>` ohne Schranke an `T` aber an, obwohl `T` für `shared Box?` stehen kann. Bei zwei Typargumenten hängt es von der Reihenfolge ab: Mit `class Kid<U : Transferable> : Base<U?, U?>` ist `Base<T, T?>` erlaubt und `Base<T?, T>` nicht. | (a) Ja: Es zählen nur Typen, die übertragbar sein können; mehr generischer Code ist erlaubt. (b) Nein, `Transferable` schließt nirgends etwas aus; die Prüfer lehnen dann auch `Base<T>` und `Base<T, T?>` aus dem zweiten Beispiel ab. (c) Es bleibt, wie es ist. | Entschieden am 31.12.2026: (b) (§24ab). Unsicher war nichts davon: Einen Wert der Klasse `Kid<shared Box>` mit verletzter Schranke gibt es nicht (R-7.26). |
| F-57 | R-7.17, R-4.40, R-4.22, R-4.6; Fälle `static/i32q/i64q`, `static/circleq/shapeq` | nicht festgelegt | Passt ein nullbarer Wert an einen anderen nullbaren Typ? R-4.40 nennt nur `T` an `T?`. Mit `f(Shape? x)` und einer Variable `Circle? c` ist `f(c)` heute erlaubt, ebenso `i32?` an `i64?` und `i32[]?` an `Slice<i32>?`. Als Rang zählt die Umwandlung unter dem `?` (`i32?` an `i64?`: 1). Mit `f(Circle? x)` und `f(Shape? x)` wählen `f(new Circle())` und `f(null)` die erste Variante, weil `Circle?` als spezieller gilt. | (a) Ja, wie heute: Ist `S` in `T` umwandelbar, dann auch `S?` in `T?`, mit demselben Rang. (b) Nur bei Objekten, nicht bei Zahlen. (c) Nein. Vorschlag: (a). | Entschieden am 1.1.2027: (a) (§24ad). |
| F-58 | R-7.17, R-4.44, R-4.51; Fall `static/empty/Tv+s32` | nicht festgelegt | Scheidet eine generische Variante aus, deren `T` sich nicht ableiten lässt, wenn eine andere passt? R-7.17 sagt das nur für unerfüllte Schranken. Heute ja: Mit `f<T>(T[] x)` und `f(Slice<i32> x)` wählt `f([])` die zweite. Lässt sich `T` ableiten, ist aber kein erlaubtes Typargument, scheidet die Variante heute nicht aus: Mit `f<T>(T x)` und `f(Slice<i32>? x)` ist `f(v[0..1])` der Fehler R-4.51. | (a) Beides scheidet aus. (b) Wie heute. (c) Beides ist ein Fehler. Vorschlag: (a); eine Variante ohne gültiges `T` kann der Aufruf nicht meinen. | Entschieden am 1.1.2027: (a) (§24ad). |
| F-59 | R-4.44 (Stufen 3 und 4), R-7.17, R-8.9; Fall `static/i64,cond/T.T` | nicht festgelegt | Zählt eine Auswahl aus Zahlliteralen beim Ableiten wie ein Zahlliteral? Mit `f<T>(T x, T y)` und `i8 b` sind `f(b, 1)`, `f(b, (1))` und `f(b, -1)` heute erlaubt, `f(b, yes ? 1 : 2)` ist ein Fehler: Die Auswahl nennt `i32` auf Stufe 3. Mit `f(i8 x, i8 y)` ist derselbe Aufruf erlaubt, und als Element (`yes ? [1] : [2, 3]` für `T[]`) zählen die Zahlen wie Literale. | (a) Ja, eine Auswahl nur aus Zahlliteralen zählt auf Stufe 4. (b) Nein, wie heute. Vorschlag: (a). | Entschieden am 1.1.2027: (a) (§24ad). |
| F-60 | R-4.44 (Stufe 1), R-4.22, R-13.8; Fall `static/i32/Teq` | nicht festgelegt | Nennt ein Wert eines primitiven Typs `T` für `Equatable<T>` oder `Comparable<T>`? Mit `f<T>(Equatable<T> x)` ist `f(n)` mit `i32 n` heute der Fehler R-4.44, obwohl `n` an `Equatable<i32>` passt. Eine Klasse, die `Equatable<Foo>` importiert, nennt `Foo`. Mit `f<T>(Equatable<T> x, T y)` ist `f(1, b)` mit `i8 b` ein Fehler, weil nur `b` zählt. | (a) Ja, auf Stufe 1, ein Zahlliteral mit seinem Standardtyp. (b) Nein, wie heute. Vorschlag: (a). | Entschieden am 1.1.2027: (a) (§24ad). |
| F-61 | R-7.28 gegen R-4.44, R-4.41, R-4.52, R-6.20; Fälle `static/h-sharedq/shared:T`, `static/h-sharedq/weak:T` | widersprüchlich festgelegt | Was nennt ein geteiltes Argument? (1) R-7.28: Ein geliehenes `shared Circle` nennt `Circle`, „wenn kein anderes Argument `T` festlegt“. R-4.44: Zwei Argumente auf Stufe 3 mit verschiedenen Typen sind ein Fehler. Mit `f<T>(T x, T y)` ist `f(s, e)` mit `shared Circle s` und `Shape e` heute ein Fehler. (2) An `shared T` und `weak T` nennt `shared Circle` heute `Circle`, `shared Circle?` aber `shared Circle?`; `f<T>(weak T x)` lehnt es deshalb ab. Kein Satz sagt etwas zu beidem. (3) Auch, dass `Circle?` für `T?` den Typ `Circle` nennt, steht nirgends. | (a) R-4.44 gilt, und die Form des Parameters nimmt die gleiche des Arguments auf, auch unter `?`: `shared Circle?` nennt an `shared T` und `weak T` den Typ `Circle?`. (b) Wie heute, im Text ergänzt. Vorschlag: (a). `f<T>(weak T x)` bleibt mit `shared Circle?` dann ein Fehler, denn `weak (Circle?)` ist kein Typ für einen Wert, der `null` sein kann. | Entschieden am 1.1.2027: (a) (§24ad). |
| F-62 | R-4.44 (Stufe 2), R-4.35, R-4.40; Fälle `static/pairll/Tpp`, `static/pairbl/Tpp`, `static/pairnull/Tpq` | nicht festgelegt | Welches Element eines Tupel-Literals nennt `T`? Heute das erste mit einem Typ: Mit `f<T>((T, T) x)` und `i64 l` ist `f((l, 1))` erlaubt, `f((1, l))` aber ein Fehler, weil `1` schon `i32` nennt; `f((l, b))` mit `i8 b` ist erlaubt, `f((b, l))` nicht. Nach dem Text zählt der Typ des ganzen Literals ohne Kontext. Dann wären `f((l, b))` und mit `f<T>((T, string?) x)` auch `f((l, null))` Fehler; beide sind heute erlaubt. | (a) Jedes Element zählt wie ein eigenes Argument: `f((1, l))` ergibt `i64`, `f((l, b))` und `f((b, l))` sind Fehler (zwei Typen auf einer Stufe). (b) Wie heute. Vorschlag: (a); die Reihenfolge zählt dann auch hier nicht. | Entschieden am 1.1.2027: (a) (§24ad). |
| F-63 | R-7.17; Fälle `static/lit,lit/T.hash+hash.i32`, `static/lit,lit/hash.i32+eq32.i64` | nicht festgelegt | Was ist ein Gleichstand? (1) Mit `f<T>(T x, Hashable y)` und `f(Hashable x, i32 y)` ist bei `f(1, 2)` jede Variante an einer Stelle besser. Heute ist das kein Gleichstand, der Aufruf also mehrdeutig. (2) Mit `f(Hashable x, i32 y)` und `f(Equatable<i32> x, i64 y)` haben bei `f(1, 1)` beide im ersten Argument Rang 2, und keiner der Typen ist spezieller. Heute zählt das als gleich gut, und die erste Variante gewinnt durch das zweite Argument. | (a) Beides wie heute: Gleichstand heißt, dass keine der beiden Varianten bei einem Argument besser ist. (b) Bei (1) gewinnt die nicht-generische. (c) Bei (2) ist der Aufruf mehrdeutig. Vorschlag: (a). | Entschieden am 1.1.2027: (a) (§24ad). |
| F-64 | R-7.17; Fälle `static/list/T+Tv`, `static/circleq/T+Tq` | nicht festgelegt | Wann ist ein Parametertyp spezieller? (1) Sind die Typen nach dem Einsetzen von `T` gleich, entscheidet heute nichts: Mit `f<T>(T x)` und `f<T>(T[] x)` ist `f([1, 2])` mehrdeutig, ebenso `T` neben `T?` mit einem nullbaren Wert. (2) Vektoren und Tupel werden nicht nach ihren Teilen verglichen: Mit `f(i32[] x)` und `f(i64[] x)` ist `f([b])` mit `i8 b` mehrdeutig, obwohl bei `f(i32 x)` und `f(i64 x)` `f(b)` die erste wählt. | (a) Beides wie heute, mit einem Beispiel im Text. (b) Bei (1) gewinnt das genauere Muster (`T[]` vor `T`). (c) Bei (2) zählen die Teile. Vorschlag: (a); (b) und (c) lassen sich später ergänzen, ohne ein gültiges Programm zu ändern. | Entschieden am 1.1.2027: (a) (§24ad). |
| F-65 | R-7.17 (Rang 0 und zusammengesetzte Argumente), Festlegung vom 24.12.2026 zu R-7.17; Fall `static/listn/v64+a64` | widersprüchlich festgelegt | Welchen Rang hat ein Array-Literal, dessen Typ ohne Kontext schon der Parametertyp ist, dessen Elemente aber umgewandelt werden? `[l, n]` mit `i64 l` und `i32 n` hat den Typ `i64[]`. Nach Rang 0 („gleicher Typ“, „Literal mit seinem Standardtyp“) passt es genau an `i64[]`, nach dem Absatz über zusammengesetzte Argumente hat es den schlechtesten Rang seiner Elemente, also 1. Heute gilt das zweite: Mit `f(i64[] x)` und `f(i64[2] x)` ist `f([l, n])` mehrdeutig. | (a) Der schlechteste Rang der Elemente, wie heute. (b) Rang 0. Vorschlag: (a), mit einem Satz im Text, dass für Literale nur ihre Elemente zählen. | Entschieden am 1.1.2027: (a) (§24ad). |
| F-66 | R-4.44, R-4.52, V-9; Fall `static/h-vecshared,h-own/Tv.T` | nicht festgelegt | Darf ein eigenes Objekt an einen Parameter `T`, wenn `T` für `shared Circle` steht? Mit `f<T>(T[] x, T y)`, `shared Circle[] v` und `Circle c` ist `f(v, c)` heute erlaubt: `T` ist `shared Circle`, und `c` wird dabei zu einem geteilten Wert, also verschoben. V-9 verlangt, dass das Ziel „ausdrücklich“ `shared` ist, R-4.52 lässt das Typargument entscheiden. | (a) Ja, wie heute. (b) Nein, das Argument muss schon `shared` sein. Vorschlag: (a); `List<shared Circle>` verhält sich mit `add(T x)` genauso. | Entschieden am 1.1.2027: (a) (§24ad). |
| F-67 | R-7.17, R-7.26, R-7.30 | nicht festgelegt | Scheidet eine Variante aus, deren `where`-Klausel der Empfänger nicht erfüllt? Mit `class Q<T> { void f(i32 x) where T : Copyable { } void f(i64 x) { } }` und `Q<Circle> q` wählt `q.f(1)` heute die erste Variante und meldet R-7.26, obwohl die zweite passt. Für die Schranken eigener Typ-Parameter einer Methode sagt R-7.17, dass die Variante ausscheidet. | (a) Ja, wie bei den eigenen Schranken. (b) Nein, wie heute. Vorschlag: (a). | Entschieden am 1.1.2027: (a) (§24ad). |
| F-68 | R-7.24, R-4.42, R-4.22, R-13.8; Fall `bound/tx/Teq` | nicht festgelegt | Passt ein Wert vom Typ-Parameter `T` an die Mixins seiner Schranken? In `class R<T : Comparable<T>>` sind mit `T x` heute `a(x)` für `a(Comparable<T> x)` und `b(x)` für `b(Equatable<T> x)` erlaubt, `h(x)` für `h(Hashable x)` nicht. R-7.24 zählt die Umwandlung nicht unter dem Erlaubten auf, R-4.42 nennt `T` einen Untertyp seiner Schranken. R-13.8 wandelt ein Tupel nicht in `Equatable<…>` um; über generischen Code geht es. | (a) Ja, wie heute, mit Rang 2. (b) Nein. Vorschlag: (a), in R-7.24 ergänzt. | Entschieden am 1.1.2027: (a) (§24ad). |
| F-69 | R-7.16, R-7.13, R-4.52 | nicht festgelegt | Wann sind zwei Parameterlisten gleich, wenn Typ-Parameter oder Vererbung im Spiel sind? Heute: (1) Namen und Schranken der Typ-Parameter unterscheiden nicht: `f<T>(T x)` neben `f<U>(U x)` oder `f<T : Comparable<T>>(T x)` ist ein Fehler. (2) Ihre Anzahl unterscheidet: `f<T>(T x)` neben `f<T, U>(T x)` ist erlaubt, obwohl sich `U` nie ableiten lässt. (3) `f<T, U>(T x, U y)` neben `f<A, B>(B x, A y)` ist erlaubt, und jeder Aufruf ist mehrdeutig. (4) `f(i64[] x)` neben `f(shared i64[] x)` ist erlaubt, obwohl `shared` vor `i64` nichts ändert. (5) `f(own Circle x)` in einer Unterklasse neben dem geerbten `f(Circle x)` meldet R-7.13 statt R-7.16. | (a) Gleich sind Listen, die sich nur in Namen, Reihenfolge, Zahl und Schranken der Typ-Parameter unterscheiden; (4) bleibt erlaubt (R-4.43). (b) Wie heute. Vorschlag: (a), denn die Varianten aus (2) und (3) ruft kein Programm. | Entschieden am 1.1.2027: (a) (§24ad). |
| F-70 | R-7.17, R-6.18 | nicht festgelegt | Ist `null` links von `??` ein Ende der Auswahl? Mit `one(ui64 x)` allein ist `one((b ? 1 : null) ?? 2)` erlaubt, denn jedes Ende passt sich an. Mit `n(ui64 x)` und `n(string x)` passt `n((b ? 1 : null) ?? 2)` heute zu keiner Variante: Die Auswahl hat ohne Zusammenhang den Typ `i32`, also zählen die Enden, und `null` passt nicht zu `ui64`. R-7.17 sagt nur, dass links das `?` nicht zählt. | (a) `null` zählt dort nicht, denn es ist nie der Wert von `??`; `n` wählt `ui64`. (b) Wie heute. Vorschlag: (a). | Entschieden am 1.1.2027: (a) (§24ad). |
| F-71 | R-7.17, R-16.14; nach F-58 | nicht festgelegt | Scheidet eine generische Variante aus, deren Typ-Parameter Elementtyp eines Kanals wird, wenn `T` nullbar abgeleitet ist? Mit `f<T>(T x)`, dessen Rumpf `Channel<T>::open(1)` ruft, und `f(i64? x)` wählt `f(q)` mit `i32? q` heute die erste Variante und meldet R-16.14. F-58 nennt nur Typargumente, die schon ihr Typ verbietet; die Pflicht aus R-16.14 entsteht erst aus den Rümpfen. | (a) Nein, wie heute: Die Auflösung hängt nur von den Köpfen ab. (b) Ja. Vorschlag: (a), denn mit (b) änderte ein Rumpf, welche Variante ein Aufruf meint. | Entschieden am 1.1.2027: (a) (§24ae). |
| F-72 | R-6.18, R-4.40; Fall `static/elsenull/T` ohne die Auswahl | nicht festgelegt | Was ist `null ?? 2` ohne Ziel? R-6.18 verlangt links einen Typ `T?`, `null` hat nach R-4.40 aber keinen. `var x = null ?? 2;` ist heute erlaubt und hat den Typ `i32?`; `ui64 x = null ?? 2;` ist der Fehler R-6.1. | (a) Ein Fehler: `null` links von `??` hat keinen Typ. (b) Der Typ von `b`. (c) Wie heute. Vorschlag: (a), denn der Ausdruck ist immer `b`. | Entschieden am 1.1.2027: (a) (§24ae). |
| F-73 | R-4.44 (Stufe 1), R-7.24; nach F-60 | nicht festgelegt | Nennt im Rumpf von `class K<T : Comparable<T>>` ein Wert vom Typ `T` den Typ `U` für `g<U>(Comparable<U> x)`? Er passt an `Comparable<T>` (F-68), eine Klasse und seit F-60 auch eine Zahl nennen dort ihren Typ. Heute ist `g(x)` der Fehler R-4.44. | (a) Ja, `U = T`. (b) Nein, wie heute. Vorschlag: (a). | Entschieden am 1.1.2027: (a) (§24ae). |
| F-74 | R-6.18 gegen R-8.9; Fall `static/elseobj/shape` | widersprüchlich festgelegt | Darf der Ersatzwert von `??` eine Basisklasse haben? Mit `Circle? c` und `Shape e` passt `e` weder zu `Circle` noch zu `Circle?`; nach R-6.18 ist `c ?? e` also ein Fehler. Derselbe Satz sagt „wie bei `?:`“, und `yes ? c : e` hat nach R-8.9 den Typ `Shape`. Beide Prüfer nehmen `c ?? e` mit dem Typ `Shape` an; bei Zahlen (`i8? q`, `q ?? 300`) ist es ein Fehler. | (a) Erlaubt, mit dem Typ der Basisklasse, im Text ergänzt. (b) Ein Fehler. Vorschlag: (a), wie heute. | Entschieden am 1.1.2027: (a) (§24ae). |
| F-75 | R-7.13, R-7.16, R-7.17; nach F-69 | nicht festgelegt | Was gilt für statische Methoden gleicher Parameterliste in einer Klasse und ihrer Basisklasse? Heute verdeckt die der Unterklasse die geerbte, wenn die Listen auch in den Markierungen gleich sind. Steht nur `own` dazwischen (`f(own Circle x)` neben `f(Circle x)`) oder eine andere Reihenfolge der Typ-Parameter, sind beide sichtbar, und ein Aufruf ist mehrdeutig. R-7.13 sagt nur, dass statische Methoden nie virtuell sind. | (a) Gleiche Listen nach R-7.16 verdecken, auch in diesen Fällen. (b) Sie sind ein Fehler an der Deklaration. (c) Wie heute. Vorschlag: (a). | Entschieden am 1.1.2027: (a) (§24ae). |
| F-76 | R-13.58, R-13.59, R-13.60, R-13.143 | nicht festgelegt | Welche `position` trägt die `EncodingException` eines ungültigen Textes, und welcher von mehreren Fehlern wird gemeldet? Heute ist es bei `Base64` die Stelle des ersten Zeichens, das nicht passt: ein fremdes Zeichen, ein überzähliges `=` oder Zeichen hinter der Auffüllung (`QQ==QQ==`: 4, `QUJD=`: 4, `====`: 0), bei gesetzten Restbits das letzte Zeichen vor der Auffüllung (`QR==`: 1), bei fehlender Auffüllung die Länge (`QQ`: 2, `QQ=`: 3), auch wenn zugleich Restbits gesetzt sind (`QR`: 2). `decodeUrl` nimmt keine oder die genau passende Auffüllung. In UTF-16 zählt bei einer ungeraden Zahl von Bytes das letzte Byte. Sonst wird überall der erste Fehler in der Reihenfolge der Eingabe gemeldet. | (a) Wie heute, im Text ergänzt. (b) Die Stelle offenlassen. Vorschlag: (a); `position` ist eine Angabe für Programme. | Offen seit dem 1.1.2027. |
| F-77 | R-13.13, R-13.40 | nicht festgelegt | Wie wird ein Σ klein, und was ist der „erste Buchstabe“ von `capitalize`? Heute gilt die Bedingung Final_Sigma von Unicode: `Σ` allein wird `σ`, hinter einem Buchstaben mit Groß- und Kleinform am Wortende `ς`, auch in `ΑΣ1`. `capitalize` setzt das erste Zeichen groß, auch wenn es kein Buchstabe ist, mit der vollen Abbildung (`ßA` wird `SSa`, `ǆ` wird `Ǆ`), und den Rest für sich allein klein (`ΑΣ` wird `Ασ`). | (a) Wie heute. (b) `capitalize` sucht den ersten Buchstaben und behält den Zusammenhang des Worts (`ΑΣ` wird `Ας`). Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-78 | R-13.37, R-13.41 | nicht festgelegt | Was liefern `exp`, `log`, `pow`, die Winkelfunktionen und `hypot` an NaN, ±0, ±∞ und außerhalb ihres Definitionsbereichs? Das Kapitel nennt nichts davon. Heute sind es die Werte von IEC 60559 (Anhang F von C): `pow(1, NaN)` und `pow(NaN, 0)` sind 1, `log(0)` ist −∞, `log(-1)` und `sin(∞)` sind NaN, `atan2(0, -1)` ist π, `atan2(-0.0, -1)` ist −π, `hypot` läuft im Zwischenwert nicht über, und `hypot(∞, NaN)` ist ∞. | (a) Diese Werte festlegen und die Genauigkeit der übrigen ausdrücklich offenlassen (die letzten Stellen hängen von der C-Bibliothek ab). (b) Alles offenlassen. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-79 | R-13.30 | widersprüchlich festgelegt | Was geht vor, wenn ein Argument verboten ist und das Ergebnis trotzdem feststünde? `repeat("", -1)` ist nach einem Satz ein Programmfehler, nach dem nächsten `""`; ebenso `splitLimit(s, "", 1)` mit leerem Trenner. Heute ist beides ein `FailError`. | (a) Der Programmfehler geht vor, wie heute. (b) Das Ergebnis. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-80 | R-13.101 | widersprüchlich festgelegt | Was tun `tryParse`, `digitValue` und `toString` mit einer Basis außerhalb von 2 bis 36, und welche Zeichen sind Ziffern? Nach der Tabelle liefert `tryParse` `null` statt der Ausnahme, nach dem Absatz danach wirft jeder andere Wert der Basis eine `ArgumentException`. Heute werfen alle drei. Ziffern sind nur `0` bis `9`, `a` bis `z` und `A` bis `Z`. | (a) Wie heute: `null` ersetzt nur die `FormatException`; eine falsche Basis ist ein Fehler des Programms. (b) `tryParse` und `digitValue` liefern `null`. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-81 | R-13.11 | nicht festgelegt | Welches Vorzeichen hat die Null, und liest `parse` `-NaN`? Heute ist `(-0.0).abs()` 0, `min` und `max` liefern bei `0.0` und `-0.0` den Empfänger, `f64::parse` liest `-0`, `-0x0` und einen zu kleinen negativen Wert (`-1.0e-400`) als −0 (wie `toString` es schreibt, anders als das Literal `-0`), und `-NaN`, `--Infinity` und `+5` sind keine Zahlen; `-Infinity` ist eine. | (a) Wie heute. (b) `min` und `max` ordnen −0 vor 0. Vorschlag: (a), denn beide sind gleich (R-13.7). | Offen seit dem 1.1.2027. |
| F-82 | R-13.15, R-13.115 | widersprüchlich festgelegt | Womit füllt `{n:04x}` auf, wenn der Hextext mit einem Buchstaben beginnt? Nach R-13.115 mit Nullen, nach der dort genannten Funktion `Fmt::padZero` mit Leerzeichen, weil `f` keine Ziffer ist. Heute gibt `$"{255:04x}"` zwei Leerzeichen und `ff` aus, `$"{16:04x}"` aber `0010`. Leerzeichen stehen heute vor dem Vorzeichen (`-Infinity` auf 12: drei Leerzeichen davor), und eine zu kleine oder negative Breite ändert nichts. | (a) Mit Leerzeichen werden nur `NaN`, `Infinity` und `-Infinity` aufgefüllt; `{255:04x}` ist `00ff`, `{-255:05x}` ist `-00ff`. Das ändert die Ausgabe. (b) Wie heute. Vorschlag: (a), der Rest wie heute. | Offen seit dem 1.1.2027. |
| F-83 | R-13.13, R-13.14, R-13.148 | nicht festgelegt | Was liefern `split`, `join`, `substring` und `appendLine` an ihren Rändern? Heute behält `split` leere Teile (`",a,".split(",")` hat drei, `"".split(",")` einen), `join` ohne Teile ist `""`, `substring` mit `start < 0`, `end > length` oder `start > end` ist ein `IndexError`, und `appendLine` hängt auf jedem System ein LF an. | (a) Wie heute. (b) Andere Werte. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-84 | R-13.5, R-13.11, R-13.29, R-13.32, R-13.58 | nicht festgelegt | Gehört der Wortlaut von `message` und der Meldung eines Programmfehlers zum festgelegten Verhalten? R-12.6 legt das beobachtbare Verhalten bis auf R-12.5 fest, und eine Meldung ist beobachtbar. Heute stimmen die Texte in allen Laufzeiten überein, stehen aber nirgends. | (a) Der Wortlaut ist nicht zugesagt, auch keine Zahl darin (etwa die Stelle in der Meldung zu einem ungültigen `Deque`-Cursor); zugesagt sind die Klasse der Ausnahme und ihre Felder. R-12.5 nennt das. (b) Jeden Text festlegen. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-85 | R-13.5 | nicht festgelegt | Welche Konstruktoren haben `FormatException`, `ArgumentException` und `IOException`? Programme werfen sie und leiten von ihnen ab, aber kein Kapitel nennt sie. Heute sind es `(string message)`, bei `IOException` `(string message, string path)`; eine Fassung mit `cause` gibt es nicht. | (a) Wie heute, als Deklaration im Text. (b) Dazu eine Fassung mit `cause`. Vorschlag: (a); neue Methoden gehören nicht zu M70. | Offen seit dem 1.1.2027. |
| F-86 | R-13.6, R-13.7, R-13.8, R-13.26, R-13.38, R-13.99, R-13.100, R-13.104, R-7.24 | widersprüchlich festgelegt | Wie vergleicht allgemeiner Code, und was ist mit NaN? R-7.24 zählt für `T : Comparable<T>` nur `==` und `!=` auf, R-13.7 auch `<`, `<=`, `>`, `>=`. Heute sind alle sechs erlaubt, auch an einem Wert vom Typ eines Mixins, das `Equatable` oder `Comparable` importiert. Mit `T = f64` vergleichen die Operatoren und `equals` nach IEEE (`NaN <= NaN` und `NaN == NaN` sind falsch, `0.0` gleicht `-0.0`; für ein Tupel gilt R-4.50), auch an einem Wert vom Typ `Comparable<f64>`, ebenso `Vectors::equals`, `count`, `dedup`, `contains`, `indexOf` und `lastIndexOf`; `compareTo` und `less` ordnen NaN hinter alle Zahlen, ebenso `minIndex`, `maxIndex`, `minBy` und `maxBy`. `compareTo` eines Grundtyps, eines `string` und eines Tupels liefert −1, 0 oder 1. | (a) Wie heute. (b) Im allgemeinen Code gilt für die Operatoren die Ordnung von `compareTo`. Vorschlag: (a), damit ein Ausdruck mit `T = f64` dasselbe heißt wie mit `f64`. | Offen seit dem 1.1.2027. |
| F-87 | R-12.5, R-12.6, R-13.16, R-13.17, R-13.18, R-13.26, R-13.104, R-13.111, R-13.118, R-13.123 | nicht festgelegt | Wie oft, in welcher Reihenfolge und mit wem als Empfänger ruft die Bibliothek `hash`, `equals`, `compareTo`, das `cmp` eines Sortierens und das Prädikat von `partitionPoint`? Ein Programm kann es beobachten, R-12.6 verlangt also eine Festlegung. R-13.16 und R-13.123 sagen für `sort` und `PriorityQueue`, dass es in allen Implementierungen gleich ist, für die übrigen Methoden fehlt es. Heute ist es überall gleich, weil alle denselben Quelltext ausführen (so berechnet `distinctBy` den Hash eines neuen Schlüssels zweimal). | (a) Ein Satz für alle: Zahl, Reihenfolge und Empfänger dieser Aufrufe und die davon abhängige innere Reihenfolge von `PriorityQueue` sind in allen Implementierungen und beiden Modi gleich, gehören aber nicht zur Schnittstelle und dürfen sich mit einer Fassung der Bibliothek ändern; R-12.5 nennt es. (b) Jede Folge einzeln festlegen. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-88 | R-13.9, R-13.42, R-13.104, R-13.105, R-13.112 | nicht festgelegt | Wie oft und in welcher Reihenfolge rufen `any`, `all`, `fold`, `mapNotNull` und `countBy` an `Iterable`, die Hilfen in `Iter` und die Endoperationen mit Schlüssel ihre Lambdas? Heute läuft jede wie eine `for`-Schleife über die Quelle: das Lambda einmal je Element in der Reihenfolge der Quelle, `any` und `all` enden mit der Entscheidung, `takeWhile` mit dem ersten Element, für das `p` falsch ist (es gehört nicht dazu). `groupBy`, `countBy` und `toMap` rufen je Element erst `key`, dann `value`; von gleichen Schlüsseln bleibt der erste. | (a) Wie heute. (b) Offenlassen. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-89 | R-13.9, R-13.16, R-13.17, R-13.18, R-13.32, R-13.120, R-13.121, R-13.123 | nicht festgelegt | Was bedeutet der Cursor einer Sammlung, und was tut ein fremder? Nur `Deque` sagt es. Heute ist er bei `Map`, `Set`, `Deque` und `PriorityQueue` die Stelle im Durchlauf ab 0; `SortedMap` und `SortedSet` packen Block und Stelle hinein (`seek` hinter dem letzten Element liefert 4294967296). `at` mit einem Cursor ohne Element ist überall ein `IndexError`, `done` und `next` prüfen nichts. Ebenso sind `pop` an einem leeren Vektor und `insert` und `remove` außerhalb ein `IndexError`. | (a) Der Wert ist nur bei `Map`, `Set`, `Deque` und `PriorityQueue` zugesagt (Stelle ab 0); bei den sortierten Sammlungen nicht. `at` ohne Element ist ein `IndexError`; was `done` und `next` mit einem fremden Cursor liefern, ist nicht zugesagt. (b) Überall die Stelle ab 0. Vorschlag: (a), denn (b) kostet die sortierten Sammlungen bei jedem Schritt eine Suche. | Offen seit dem 1.1.2027. |
| F-90 | R-13.18, R-13.59, R-13.60, R-13.98, R-13.99, R-13.102, R-13.121, R-13.123, R-13.148 | nicht festgelegt | Welche Deklarationen haben die Methoden, die das Kapitel nur mit Namen nennt (`Set`, `SortedSet`, `PriorityQueue`, `Hex`, `Utf16`, `StringView`, `isEmpty`, `appendInt`, `appendFloat`)? Heute liefern `add`, `remove` und `push` nichts, `remove` eines fehlenden Elements ändert nichts, `Set<T>` importiert `Iterable<T, i64>`, `PriorityQueue(false)` ist wie der Konstruktor ohne Argument, lesende Methoden der Sammlungen, die keinen Borrow liefern (`peek` also nicht), und alle der `StringView` sind `nodiscard`, ebenso `any`, `all`, `fold`, `mapNotNull` und `countBy` aus `Iterable`. Nicht `nodiscard` sind die Methoden von `Hex`, `Utf16`, `Fmt`, der Zahlen, von `char` und `string` (bis auf `parse`, R-8.15). Außerdem liefern `StringView.trimStart()` und `trimEnd()` Sichten, und `appendInt` und `appendFloat` sind `mut`. `partitionPoint` gibt es an Vektoren und Slices, nicht an festen Arrays. | (a) Wie heute, als Deklarationen im Text. (b) `Set.add` und `remove` liefern `bool`. Vorschlag: (a); neue Ergebnisse gehören nicht zu M70. | Offen seit dem 1.1.2027. |
| F-91 | R-13.16, R-13.17, R-13.18, R-13.105, R-13.120, R-13.121, R-13.124 | nicht festgelegt | In welcher Reihenfolge geben die Sammlungen frei, und was bleibt nach einer Ausnahme? Heute: `put` auf einen vorhandenen Schlüssel gibt erst den alten Wert, dann den neuen Schlüssel frei, der alte Schlüssel bleibt; `remove` gibt den Schlüssel im Aufruf frei; ein Vektor ist schon leer, wenn bei `clear()` der erste Destruktor läuft; `addAll` wirkt je Element (wirft das zweite, bleibt das erste). Wirft `hash`, `equals` oder `compareTo` in einem `from`, gehen erst das laufende Element, dann die Teilsammlung, dann der Rest von hinten nach vorn. `from` fügt in der Reihenfolge von `items` ein. Wirft die Factory von `getOrPut`, bleibt auch eine `SortedMap`, wie sie war. | (a) Wie heute, für alle Sammlungen gleich. (b) Die Reihenfolge nach einer Ausnahme offenlassen. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-92 | R-13.100, R-5.10 | widersprüchlich festgelegt | Was tut `v.addAll(w)`, wenn `w` derselbe Vektor ist, erreicht über einen zweiten `shared`-Verweis? R-13.100 nennt es verboten, nach Kapitel 5 sperrt eine eingebaute Methode ohne Lambda nichts. Heute verdoppelt es den Inhalt (`1, 2` wird `1, 2, 1, 2`). | (a) Wie heute: Angehängt werden die Elemente, die der Vektor vor dem Aufruf hatte; direkt (`v.addAll(v)`) bleibt es ein Fehler beim Übersetzen. (b) Ein `BorrowError`. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-93 | R-13.26, R-13.27 | nicht festgelegt | Was liefern die Suchen bei mehreren Treffern und auf einem unsortierten Slice, was bleibt bei `dedup`, und was tut `sortOrderWith` mit negativem `n`? Heute liefert `binarySearch([1, 1, 1, 1], 1)` die Stelle 2; auf einem unsortierten Slice liefern alle irgendeine Stelle oder `null`, ohne Programmfehler; `dedup` vergleicht mit dem letzten behaltenen Element, und von jeder Gruppe bleibt das erste; `sortOrderWith(-1, …)` liefert einen leeren Vektor. | (a) Wie heute: Welche Stelle `binarySearch` bei mehreren Treffern und alle drei Suchen auf einem unsortierten Slice liefern, ist nicht zugesagt, aber überall gleich (wie F-87). (b) `binarySearch` liefert den ersten Treffer. Vorschlag: (a); den ersten liefert `lowerBound`. | Offen seit dem 1.1.2027. |
| F-94 | R-13.100, R-13.104, R-13.112 | widersprüchlich festgelegt | Womit beginnt eine Summe, und wie wird addiert? `Vectors::sumFloat` und `Iter::sumFloat` beginnen heute mit 0, `sum()` einer Kette mit dem ersten Element: `[-0.0]` ergibt dort `0`, hier `-0`. Alle addieren von vorn im Elementtyp, jede Addition nach R-4.14: `[100, 100, -100]` als `i8` ist im Debugmodus ein `OverflowError`, im Releasemodus 100. | (a) Alle rechnen `0 + e₁ + e₂ + …`; `sum()` von `[-0.0]` ist damit `0`. Das ändert einen Randfall. (b) Wie heute. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-95 | R-13.10, R-8.23 | nicht festgelegt | Was verlangt `for (T x : mut c)` mit `mut` nur vor der Quelle, wenn `c` eine Klasse ist? Heute nehmen beide Prüfer jede Klasse mit `Iterable` an (`Deque`, `Map`, `Set` und eigene), und jede Laufzeit endet mit `InternalError: the class is not iterable`. Mit `MutIterable` läuft die Schleife und ruft `atMut`. | (a) `mut` vor der Quelle verlangt `MutIterable`, sonst ist es der Fehler R-8.23 an der Quelle; `x` bleibt lesend. (b) `Iterable` genügt; `c` ist veränderbar geliehen, gelesen wird mit `at`. Vorschlag: (a), denn in (b) hätte `mut` keine Wirkung. | Offen seit dem 1.1.2027. |
| F-96 | R-13.14, R-13.17, R-13.18, R-13.148 | widersprüchlich festgelegt | Was darf eine Klasse haben, die von einer Klasse der Bibliothek ableitet? R-13.14 zählt für `StringBuilder`, `Map` und `Set` einen Destruktor nicht unter dem Erlaubten auf, R-13.17 setzt ihn voraus. Heute ist er erlaubt und läuft vor der Freigabe der Einträge. Erlaubte Konstanten sind nur `static const`; ein `const`-Feld ohne `static` ist ein Feld und damit ein Fehler. Von `StringView` darf man ableiten, auch mit eigenen Feldern. | (a) Wie heute. (b) Ein Destruktor ist ein Fehler. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-97 | R-13.103, R-13.107 | widersprüchlich festgelegt | Was tun `Env::get`, `set`, `unset` und `vars` mit Namen und Werten, die das System nicht kennt? Heute liefert `get` für einen leeren Namen und einen mit NUL `null`, findet aber unter Windows die versteckte Variable `=C:`, wenn es sie gibt (etwa nach einem Start aus `cmd`), obwohl `vars` sie weglässt und `set` und `unset` einen Namen mit `=` ablehnen. `set` wirft eine `ArgumentException` auch für ein NUL im Wert; `unset` mit einem zu langen Namen tut unter Windows nichts. `vars` sortiert mit `<`, auch wo das System die Schreibung nicht unterscheidet. | (a) Ein Name mit `=` ist auch für `get` eine fehlende Variable, wie für `vars`; der Rest wie heute. Das ändert `get("=C:")`. (b) Alles wie heute. (c) `get` wirft ebenfalls. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-98 | R-13.20, R-13.103 | widersprüchlich festgelegt | Was liefern `tempDir()` und `currentDir()`, wenn die Umgebung nicht passt? Heute nimmt `tempDir()` unter Windows `TEMP`, sonst `TMP`, und löst den Wert gegen das Arbeitsverzeichnis auf. Ist `TEMP` aber leer, liefert es `C:/Windows/Temp`, auch wenn `TMP` gesetzt ist. Gibt es das Arbeitsverzeichnis nicht mehr (nur unter Linux und macOS möglich), liefern `currentDir()` und `Path::absolute` mit einem relativen Pfad ohne Meldung einen falschen Pfad. Ein Name, der kein Text ist, enthält U+FFFD. | (a) Eine leere Variable zählt als fehlende, auch `TEMP` vor `TMP`; ohne Arbeitsverzeichnis werfen `currentDir()` und `Path::absolute` eine `IOException`; sonst wie heute. Das ändert beide Fälle. (b) Wie heute. Vorschlag: (a), denn ein falscher Pfad kann in `Dir::removeAll` landen. | Offen seit dem 1.1.2027. |
| F-99 | R-13.20, R-13.103 | nicht festgelegt | Welche Zeichen sind ein Laufwerk, und was ist der Stamm von `a.`? `Path::isAbsolute` beschreibt nur Beispiele. Heute ist jeder Buchstabe von Unicode ein Laufwerk (`ä:/x` ist absolut), eine Ziffer nicht. `stem("a.")` ist `a.`, weil die Erweiterung leer ist. | (a) Ein Laufwerk ist ein Buchstabe `A` bis `Z` oder `a` bis `z`; `stem` ist der Dateiname, wenn `extension` leer ist. Das ändert `isAbsolute("ä:/x")`. (b) Wie heute. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-100 | R-13.109, R-11.7, R-10.17 | nicht festgelegt | Beginnt `S::range(0, 3)` nach `using S = cres.core.Seq;` eine Kette, und zählt ein nullbares Feld `Func<R>? seq` als Feld mit einem Funktionstyp? Heute beides ja: `S::range` beginnt eine Kette, und `x.seq()` mit dem nullbaren Feld ist ein Aufruf des Felds, ohne Prüfung also der Fehler R-6.2. | (a) Wie heute. (b) Ein nullbares Feld zählt nicht. Vorschlag: (a), denn sonst hieße `x.seq()` nach einer Verengung etwas anderes. | Offen seit dem 1.1.2027. |
| F-101 | R-13.110, R-10.7, R-6.13, R-5.3 | nicht festgelegt | Was leiht eine Kette, und wie lange? Der Text nennt die Quellen von Kette, `concat` und `zip` und einen Funktionswert als Argument einer Stufe. Heute gilt außerdem: Die innere Quelle von `flatMap` ist bis zum Ende der inneren Kette geliehen, ein `string` als Quelle wie jede andere, ein Funktionswert auch als Argument der Endoperation. Was ein Lambda erfasst, leiht es nur für seinen eigenen Aufruf: `filter((i64 x) => { n++; … }).map((i64 x) => x + n)` ist erlaubt und liest den laufenden Wert. Verschiebt ein späteres Argument eine erfasste Variable oder hebt ein anderes Lambda eine Verengung auf, ist das Lambda, das sie benutzt, ein Fehler (R-5.3, R-6.2). | (a) Wie heute. (b) Jedes Lambda leiht bis zum Ende der Kette, was es erfasst; das Zählen in einer Stufe und Lesen in der nächsten wäre ein Fehler. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-102 | R-13.110, R-13.111, R-13.112, R-13.122 | widersprüchlich festgelegt | Welche Stufen und Endoperationen hören früh auf, und was endet dann? Der Text nennt `take` und eine offene Liste. Heute enden nur `any`, `all`, `none`, `first` und `find` früh, `min` und `max` lesen auch nach einem NaN weiter. `take`, `takeWhile` und `zip` lesen ihre Quelle nicht weiter, ein `concat` dahinter läuft trotzdem (`[1, 2, 3].seq().take(2).concat([9])` hat drei Elemente). `skipWhile` ruft `p` nach dem ersten `false` nicht mehr. In der inneren Kette von `flatMap` beginnt jede Stufe für jedes äußere Element neu, auch `enumerate`, `distinct` und `zip`. | (a) Wie heute. (b) Nach `take` endet die ganze Kette. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-103 | R-13.110, R-13.118, R-13.9 | nicht festgelegt | Wann ruft eine Kette `begin`, `done`, `at` und `next` einer Quelle mit `Iterable`? Heute wie die Schleife aus R-13.10, `at` einmal je Element, auch wenn `count()` oder `skip` es nicht brauchen. Nach dem letzten Element von `take(n)`, `takeWhile` und einer entschiedenen Endoperation folgt weder `next` noch `done`; mit `take(n)` und `n <= 0` keiner der vier. `zip` beginnt erst rechts, dann links, liest je Element erst links, dann rechts, und geht erst rechts, dann links weiter. Eine sammelnde Stufe legt nur den Cursor ab und ruft `at` danach wieder auf, beim Vergleichen auch mehrmals. Ist der Cursor nicht kopierbar, ist das ein Fehler an der Stufe (heute mit der Meldung zu R-5.3). | (a) Wie heute; wie oft eine sammelnde Stufe `at` ruft, ist wie in F-87 nicht zugesagt. (b) `at` genau einmal je Element, auch dort. Vorschlag: (a), denn (b) hielte Borrows über fremde Aufrufe hinweg. | Offen seit dem 1.1.2027. |
| F-104 | R-13.110, R-13.111, R-13.116, R-12.11, V-7 | widersprüchlich festgelegt | Wann endet ein Zwischenwert einer Kette? V-7 sagt: mit der Anweisung; R-13.110: mit der Kette. Heute endet der Wert, unter dem die Quelle liegt, mit der Kette (`new Store().items.seq().count() + g()` gibt ihn vor `g()` frei), der Zwischenwert eines Arguments (`take(new Lim(2).n)`) vor dem ersten Element. Ein eigenes Element, das `map` ersetzt, `filter` verwirft oder `flatMap` verbraucht, endet mit seinem Durchlauf, mehrere eigene Werte eines Durchlaufs in umgekehrter Reihenfolge, auch die Teile eines Elements. | (a) Wie heute, als Ausnahme in V-7 und R-12.11 genannt. (b) Alles bis zum Ende der Anweisung. Vorschlag: (a), denn die Quelle ist auch nur so lange geliehen. | Offen seit dem 1.1.2027. |
| F-105 | R-13.111, R-13.112, R-13.118, R-13.119 | nicht festgelegt | Wann und in welcher Reihenfolge gibt eine Kette frei, was sie aufhebt: die Schlüssel von `sortedBy`, `thenBy`, `distinctBy`, `minBy` und `maxBy`, die Ablage einer sammelnden Stufe? Heute mit dem Ende der Kette. Die Schlüssel gehen in der Reihenfolge, in der sie ankamen, die von `thenBy` vor denen von `sortedBy`, die von `distinctBy` wie ein `Set`; `minBy` und `maxBy` geben den unterlegenen Schlüssel sofort frei, vor dem Element, wenn das neue unterliegt, sonst danach. Was in der Ablage übrig ist, geht bei den sortierenden Stufen von hinten nach vorn in der sortierten Reihenfolge, sonst und nach einer Ausnahme in der Reihenfolge der Ankunft, von mehrteiligen Elementen erst alle letzten Teile. `chunked` und `windowed` behalten eigene Werte bis zum Ende der Kette. | (a) Wie heute. (b) Nur das Ende der Kette zusagen, die Reihenfolge untereinander offenlassen. Vorschlag: (a), damit R-12.6 ohne Ausnahme bleibt. | Offen seit dem 1.1.2027. |
| F-106 | R-13.110, R-5.17 | nicht festgelegt | Wie lange sperrt das eingesetzte Lambda einer Stufe ein `shared`-Element? R-13.110 bindet den Parameter als `ref T p = element;`, und eine solche Bindung gilt sonst bis zum Blockende. Heute endet sie mit dem Rumpf des Lambdas: Nach `filter((D d) => d.ok)` darf `forEach((shared D e) => { e.bump(); })` das Objekt ändern, in beiden Schreibweisen des Lambdas. | (a) Wie heute. (b) Bis zum Ende des Durchlaufs. Vorschlag: (a), denn das Einsetzen soll nicht zu sehen sein. | Offen seit dem 1.1.2027. |
| F-107 | R-13.111, R-10.14, V-9 | nicht festgelegt | Darf ein Parameter eines Stufenlambdas `own T` oder `shared T` sein, wenn das Element ein eigener Wert ist? Heute nimmt `own T` das Element an jeder Stelle außer in `flatMap`, wo es ein Fehler nach R-13.114 ist; wird es danach noch gebraucht (`filter((own Box b) => eat(b)).toVector()`), ist das der Fehler R-5.3. `shared T` ist ein Fehler, solange das Element ein eigenes Objekt ist, obwohl `for (shared T x : kette)` es annimmt. | (a) Wie heute; geteilt wird mit `own` und einer Zuweisung an ein geteiltes Ziel oder mit `map`. (b) `shared T` ist an der letzten Verwendung ebenfalls erlaubt. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-108 | R-13.111, R-13.113, R-13.116 | nicht festgelegt | Drei Fragen zu Elementen mit mehreren Teilen und zu `mut`. Entscheidet `concat` je Teil, ob er ein eigener Wert ist? Heute ja. Darf ein Name der Zerlegung einen breiteren Typ haben als der Teil (`for ((i64 i, i64 x) : v.seq().enumerate())` über `i32[] v`)? Heute ja, auch in `for` über Tupeln und Einträgen (`for ((i64 a, i64 b) : t)` über `(i32, i32)[] t`), obwohl R-4.34 beim Zerlegen eines Tupels keine Umwandlung erlaubt; `(i64 a, i64 b) = t[0];` ist ein Fehler. Ist `mut` vor der Kette ein Fehler, auch wenn die Schleifenvariable kein `mut` hat? Heute ja (R-13.113), ebenso `concat(mut w)` (R-13.109). | (a) Wie heute; R-4.34 und R-8.23 sagen, dass es nur in `for` gilt. (b) Die Zerlegung wandelt nicht um, auch in `for` nicht. Vorschlag: (a), denn jeder Teil wird einzeln gebunden wie eine Schleifenvariable. | Offen seit dem 1.1.2027. |
| F-109 | R-13.118, R-13.119, R-13.126, R-4.51, R-5.23 | widersprüchlich festgelegt | Vier Fragen zu `chunked` und `unpack`. Legt `chunked` hinter einer anderen Stufe ein nicht kopierbares Element ab? R-13.118 sagt ja (als Stelle), R-13.119 nein; heute ein Fehler an der Stufe. Darf `chunked` auf `chunked` folgen, obwohl R-4.51 eine Slice als Element verbietet? Heute ja. Darf eine Borrow-Methode einen Teil aus `unpack()` oder ein Element eines Stücks direkt hinter `seq()` zurückgeben? Heute ja, auch einen Grundwert, einen `string` und das Zeichen eines `string`. Zerlegt `unpack` einen geteilten Eintrag? Heute ja, ein Objekt einer Unterklasse von `Entry` nicht (R-13.126). | (a) Wie heute; R-4.51 nennt die Ablage einer Kette als Ausnahme. (b) `chunked` hinter `chunked` ist ein Fehler. Vorschlag: (a); die Slices leben so lange wie die Kette. | Offen seit dem 1.1.2027. |
| F-110 | R-13.122, R-7.17 | nicht festgelegt | Welche Methode nimmt `c.seqFrom(k)`, wenn eine Klasse `SortedIterable` mit zwei Schlüsseltypen importiert oder `seek` überlädt? Heute wird `seek(k)` aufgelöst wie ein geschriebener Aufruf (R-7.17). | (a) Wie heute. (b) Ein Fehler an `seqFrom`. Vorschlag: (a). | Offen seit dem 1.1.2027. |
| F-111 | R-13.114, R-4.34, R-4.52 | nicht festgelegt | Ist der Elementtyp für `concat` derselbe, wenn eine Seite `Item` und die andere `shared Item` liefert? R-13.114 verlangt denselben Typ „ohne Umwandlung“ und sagt nicht, ob die Besitzform dazugehört. Heute nehmen beide Prüfer `items.seq().concat(others)` mit `Item[]` und `shared Item[]` an, ebenso `i64[]` mit `shared i64[]`: Das Element ist danach ein lesender Borrow auf `Item`, und es einem `shared Item` zu geben ist der Fehler R-5.3. `Item` und `Item?` sind verschieden. | (a) Wie heute, im Text ergänzt: Die Besitzform zählt nicht. (b) Verschiedene Besitzformen sind ein Fehler an `concat`. Vorschlag: (a), denn zum Lesen sind beide gleich, und jede andere Verwendung wird an ihrer Stelle gemeldet. | Offen seit dem 1.1.2027. |
| F-112 | R-4.44 (Stufe 2), R-4.40; nach F-62; Fälle `static/l-pnulln/Tvp`, `static/f-pnulln/Tfpv` | nicht festgelegt | Nennt ein Tupel-Literal ohne eigenen Typ etwas, wenn es in einem Array-Literal steht oder das Ergebnis eines Lambdas ist? Mit `i64 l` hat `[(l, null)]` ohne Zusammenhang keinen Typ (R-4.40), und nach R-4.44 nennt ein Argument ohne eigenen Typ keinen. Dass die Elemente von `(l, null)` trotzdem einzeln zählen, sagt der Text nur für ein Tupel-Literal, das selbst das Argument ist. Beide Prüfer nehmen `f([(l, null)])` mit `f<T>((T, T[]?)[] x)` und `f(() => (l, null))` mit `f<T>(Func<(T, T[]?)> x)` an, mit `T = i64`. | (a) Ja, wie heute: An einem Tupeltyp zählen die Elemente einzeln, wo immer das Literal steht. (b) Nein. Vorschlag: (a), denn `f((l, null))` und `f([(1, null)])` sind erlaubt. | Entschieden am 1.1.2027: (a) (§24ag). |
| F-113 | R-7.20, R-7.2, R-7.14; aus einem Mutanten von `methods_with` | nicht festgelegt | Was gilt in einer abstrakten Klasse, wenn eine nicht öffentliche Methode dieselbe Signatur hat wie die Anforderung eines Mixins? Nach R-7.20 ist die Methode, die eine Anforderung erfüllt, `public`. In einer konkreten Klasse ist es deshalb ein Fehler. Mit `mixin Named { i32 f(); }` und `abstract class Base { abstract i32 f(); }` nehmen beide Prüfer `abstract class K : Base { import Named; }` an, ebenso eine abstrakte Klasse mit einer eigenen privaten `abstract i32 f();`. Der Aufruf `k.f()` von außen ist dann R-7.2, weil er `Base::f` meint; über `Named` geht er. Dabei gilt eine offene Anforderung nach R-7.20 als abstrakte Methode der Klasse, und Mixin-Methoden sind immer `public` (R-7.2). | (a) Ein Fehler an der Klasse wie in einer konkreten: Die nicht öffentliche Methode erfüllt die Anforderung nicht und darf nicht neben ihr stehen. (b) Erlaubt, und `k.f()` meint die Anforderung; `base.f()` in einer Unterklasse bleibt die Fassung von `Base`. (c) Wie heute. Vorschlag: (a), denn den Widerspruch löst nur eine öffentliche Methode, und die kann auch in `K` stehen. | Entschieden am 1.1.2027: (a) (§24ag). |
| F-114 | R-14.5, V-14.4; aus den TLS-Tests, die unter Last stehen blieben | festgelegt, Änderung vorgeschlagen | Soll auch ein Laufzeittest ohne `Höchstdauer` eine Grenze haben? Nach R-14.5 gibt es ohne diese Zeile keine. Ein Programm, das hängt, hält dann den ganzen Testlauf auf, und niemand erfährt, welcher Test es ist. Die Netz- und TLS-Tests, die auf eine Gegenseite warten, haben seit dem 1.1.2027 eine `Höchstdauer`; die übrigen Tests mit Threads, Kanälen, Sperren und Prozessen meist nicht. | (a) Ja, ohne Angabe 600 s; der Testläufer beendet das Programm und nennt den Test. `Höchstdauer` kann auch eine längere Zeit erlauben. (b) Nein, wie heute; jeder Test, der warten kann, bekommt die Zeile. Vorschlag: (a), denn die Zeile fehlt immer dort, wo niemand mit einem Hänger rechnet. | Entschieden am 1.1.2027: (a) (§24af). |
| F-115 | R-7.20, R-7.16, R-7.14; aus den Nachbarfällen zu F-113 | nicht festgelegt | Was gilt in einer abstrakten Klasse, wenn eine Methode sich von einer offenen Anforderung nur im Rückgabetyp, im `mut` des Empfängers, in Besitzform oder Borrow-Markierung eines Parameters oder in Zahl oder Schranken der Typ-Parameter unterscheidet? In einer konkreten Klasse ist die Anforderung dann nicht erfüllt (R-7.20), und zwei eigene solche Methoden verbietet R-7.16. Mit `mixin Named { i32 f(); }` nehmen beide Prüfer `abstract class A { import Named; public: abstract string f(); }` an, ebenso wenn `f` geerbt ist oder ein zweites Mixin `string f();` verlangt. `a.f()` meint dann die Methode der Klasse, bei zwei Mixins die des ersten. Keine Unterklasse kann beide erfüllen. | (a) Ein Fehler an der Klasse, bei einer eigenen Methode dort, sonst am Import. (b) Wie heute: Der Fehler zeigt sich erst an der ersten konkreten Unterklasse. Vorschlag: (a), denn die Klasse ist nie zu gebrauchen, und der Fehler liegt an ihr. | Entschieden am 1.1.2027: (a) (§24ag). |
| F-116 | R-7.18, R-7.20, R-7.2, R-7.14; aus den Nachbarfällen zu F-113 | nicht festgelegt | Was gilt in einer abstrakten Klasse, wenn die Basisklasse eine nicht öffentliche abstrakte Methode hat und ein Mixin eine mit derselben Signatur und einem Rumpf, ohne dass ein Mixin sie verlangt? Mit `mixin Body { i32 f() { return 1; } }` und `abstract class Base { abstract i32 f(); }` nehmen beide Prüfer `abstract class G : Base { import Body; }` an. `g.f()` ist von außen R-7.2, weil es `Base::f` meint, obwohl Mixin-Methoden immer `public` sind (R-7.18). In einer konkreten Klasse ist es ein Fehler (R-7.14), denn der Rumpf des Mixins ersetzt `Base::f` nicht. | (a) Ein Fehler am Import wie in F-113. (b) Wie heute. Vorschlag: (a), weil `g.f()` sonst die Methode verdeckt, die jeder aufrufen darf. | Entschieden am 1.1.2027: (a) (§24ag). |
| F-117 | R-7.13, R-7.14, R-7.16, R-7.20; aus den Nachbarfällen zu F-115 und F-116 | nicht festgelegt | In zwei weiteren Fällen kann keine Klasse beiden Methoden genügen. (1) Eine abstrakte Klasse erbt eine abstrakte Methode und importiert eine mit gleicher Parameterliste und Rumpf, aber anderer Signatur: `abstract class K : Base { import Body; }` mit `abstract string f();` in `Base` und `i32 f() { return 1; }` in `Body`. Jede konkrete Unterklasse muss `Base::f` überschreiben, und ihre Fassung passt nicht zu `Body::f` (R-7.13). (2) Ein Mixin importiert eine Methode und hat oder importiert daneben eine mit gleicher Parameterliste und anderer Signatur: `mixin M { import Named; string f(); }` mit `i32 f();` in `Named`. R-7.16 verbietet das für die Methoden eines Mixins untereinander, nennt importierte aber nicht. Jede Klasse, die `M` importiert, ist ein Fehler. Beide Prüfer nehmen `K` und `M` an. | (a) Ein Fehler an `K` und an `M`, bei einer eigenen Methode dort, sonst am Import, bei zweien am späteren. (b) Wie heute: Der Fehler zeigt sich erst an der Unterklasse und an der Klasse, die `M` importiert. Vorschlag: (a), aus demselben Grund wie in F-115. | Entschieden am 1.1.2027: (a) (§24ah). |
| F-118 | R-7.20, R-7.13, R-7.16; aus den Nachbarfällen zu F-117 | nicht festgelegt | Was gilt, wenn erst die Typargumente der Basisklasse zwei geerbte Methoden gleich machen und die abstrakte Klasse selbst nichts beiträgt? (1) `abstract class K<T> { import Named<T>; public: abstract string f(i32 x); }` mit `i32 f(T x);` in `Named<T>` ist erlaubt, `abstract class L : K<i32> { }` erbt dann zwei Methoden `f(i32 x)` mit anderem Rückgabetyp. Nach R-7.20 dürfen sie nicht nebeneinander stehen, aber die Regel nennt als Stelle nur die eigene Methode und den Import, und `L` hat keines von beiden. (2) `abstract class S : B<i32> { }` mit `abstract string f(T x);` und `abstract i32 f(i32 x);` in `B<T>`: Hier ist kein Mixin beteiligt, und keine Regel nennt den Fall. In beiden Fällen kann keine Unterklasse genügen. Beide Prüfer nehmen `L` und `S` an. | (a) Ein Fehler am Kopf von `L` und `S`, aber nur dort, wo die Typargumente die Methoden erst gleich machen. (b) Wie heute: Der Fehler zeigt sich an der ersten konkreten Unterklasse. Vorschlag: (a), aus demselben Grund wie in F-115 und F-117. | Offen seit dem 1.1.2027. Die Prüfer verhalten sich wie (b). |
| F-119 | R-7.13, R-7.21, R-7.22, R-7.14; aus der Tabelle zu F-117 | nicht festgelegt | Darf eine Unterklasse überschreiben, wenn sie eine öffentliche abstrakte Methode und daneben eine Mixin-Methode mit derselben Signatur und einem Rumpf ohne `virtual` erbt? Mit `mixin Body { i32 f() { return 1; } }`, `abstract class Base { public: abstract i32 f(); }` und `abstract class K : Base { import Body; }` ersetzt der Rumpf die abstrakte Methode nicht (R-7.14). Eine konkrete Unterklasse von `K` muss `f` also überschreiben, darf es nach R-7.22 aber nur, wenn die Mixin-Methode `virtual` ist. Beide Prüfer erlauben es (`l84`), lehnen es aber mit R-7.13 ab, sobald zwischen `Base` und `K` eine leere abstrakte Klasse steht. | (a) Erlaubt, gleich wie weit oben die abstrakte Methode steht: `k.f()` meint sie, und wer sie überschreibt, ersetzt auch den Rumpf, der hinter ihr steht. (b) Nicht erlaubt: Ein Fehler an der Unterklasse und schon an `K`, wenn `K` nicht selbst überschreibt und die Mixin-Methode nicht `virtual` ist. Vorschlag: (a), weil sich dann nur die Fälle ändern, die heute wegen der leeren Klasse abgelehnt werden. | Offen seit dem 1.1.2027. Die Prüfer verhalten sich je nach Zwischenklasse wie (a) oder wie (b). |

## 5. Festlegungen an einer Stelle

Jede dieser Festlegungen steht in genau einer Regel, der normativen. Die anderen Stellen nennen höchstens die Folge für ihren Fall und verweisen auf sie (M70, Q06). `spec_check.py` prüft in beiden Sprachen, dass jede genannte Stelle ihre normative Regel nennt. Wer eine weitere doppelte Festlegung findet, wählt die normative Regel, kürzt die anderen Stellen und trägt sie hier ein.

| Festlegung | Normative Regel | Stellen, die darauf verweisen |
|---|---|---|
| `shared` vor einem kopierbaren Typ ändert nichts | R-4.52 | R-4.31, R-4.43, R-5.26, R-7.3, R-7.28, R-8.18, R-8.23, R-13.42, R-16.7 |
| Welche Typen kopierbar sind | R-5.26 | R-4.52, R-7.29, R-13.8, R-13.111 |
| Überlauf ganzer Zahlen in beiden Modi | R-4.14 | R-8.8, R-12.7, R-13.11, R-13.23, R-13.47, R-13.100, R-13.101, R-13.112, R-16.44 |
| Ordnung der Gleitkommazahlen mit NaN und `-0.0` | R-13.7 | R-4.50, R-13.16, R-13.17, R-13.111 |
| Gleiche Schlüssel und Elemente in Sammlungen mit Hashwerten | R-13.17 | R-13.8, R-13.9, R-13.18 |
| Gleiche Elemente einer Menge, auch für `distinct` und `toSet` | R-13.18 | R-13.111, R-13.112 |
| Stabiles Sortieren | R-13.16 | R-13.26, R-13.104, R-13.111 |
| Leerraum am Rand eines Textes | R-13.13 | R-13.40, R-13.148 |
| Dauer und Art der Leihe einer Quelle während eines Durchlaufs | R-13.10 | R-13.109, R-13.110, R-13.117 |
